#!/usr/bin/env python3
"""
ci_health_check.py

Fast (<3s) pre-flight integrity verifier for CryptoCasinoMedia.
Prevents the exact regression classes seen in production:
  1. Python syntax errors / missing branches in core generators & publishers
  2. JS syntax errors in api/*.js, lib/*.js, and middleware.js
  3. Invalid JSON in vercel.json, package.json, and .well-known/*.json
  4. Single Source of Truth drift (stale hardcoded article counts in MCP / .well-known / llms.txt)
  5. robots.txt regressions (missing Content-Signal under User-agent: *, accidental AI bot blocks,
     or re-adding 68k JSON/MD feed sitemaps to Googlebot's robots.txt)
  6. Critical vercel.json rewrite/redirect guards
"""

import glob
import json
import os
import py_compile
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ERRORS = []
WARNINGS = []


def err(msg):
    ERRORS.append(msg)
    print(f"  [FAIL] {msg}")


def ok(msg):
    print(f"  [PASS] {msg}")


def warn(msg):
    WARNINGS.append(msg)
    print(f"  [WARN] {msg}")


def check_python_syntax():
    print("\n1. Python Syntax Check")
    scripts = [
        "scripts/pre_render.py",
        "scripts/auto_publish_daily_wire.py",
        "scripts/generate_trackers.py",
        "scripts/generate_mcp_docs.py",
        "scripts/generate_companies.py",
        "scripts/generate_comparisons.py",
        "scripts/generate_datasets.py",
        "scripts/generate_agent_feeds.py",
        "scripts/link_local_corpus.py",
        "scripts/update_sitemap.py",
        "scripts/backfill_3topics_1y.py",
        "scripts/brain_orchestrator.py",
        "scripts/agent_broadcast.py",
        "scripts/growth_agent.py",
        "scripts/generate_pr_distribution_guide.py",
    ]
    checked = 0
    for rel in scripts:
        p = os.path.join(ROOT, rel)
        if not os.path.exists(p):
            continue
        try:
            py_compile.compile(p, doraise=True)
            checked += 1
        except py_compile.PyCompileError as e:
            err(f"{rel}: {e}")
    # Also guard pre_render.py author_schema regression (missing else:)
    pr_path = os.path.join(ROOT, "scripts/pre_render.py")
    if os.path.exists(pr_path):
        src = open(pr_path, encoding="utf-8").read()
        if "if is_third_party:" in src and '"author": author_schema' in src:
            # Verify there's an else branch before article_schema
            m = re.search(
                r"if is_third_party:\s+author_schema\s*=.*?else:\s+author_schema\s*=",
                src,
                re.S,
            )
            if not m:
                err("scripts/pre_render.py: missing `else:` branch for `author_schema` (NameError regression)")
            else:
                ok("scripts/pre_render.py `author_schema` if/else guard verified")
    ok(f"{checked} Python scripts compiled cleanly")


def check_js_syntax():
    print("\n2. JavaScript Syntax Check")
    files = sorted(
        glob.glob(os.path.join(ROOT, "api/*.js"))
        + glob.glob(os.path.join(ROOT, "lib/*.js"))
        + ([os.path.join(ROOT, "middleware.js")] if os.path.exists(os.path.join(ROOT, "middleware.js")) else [])
    )
    checked = 0
    for fp in files:
        rel = os.path.relpath(fp, ROOT)
        if rel == "middleware.js":
            # Vercel Edge Middleware uses ES module syntax even when package.json is commonjs
            src = open(fp, encoding="utf-8").read()
            r = subprocess.run(["node", "--input-type=module", "-c"], input=src, capture_output=True, text=True)
        else:
            r = subprocess.run(["node", "-c", fp], capture_output=True, text=True)
        if r.returncode != 0:
            err(f"{rel}: {r.stderr.strip()}")
        else:
            checked += 1
    ok(f"{checked} JS files passed `node -c`")


def check_json_files():
    print("\n3. JSON Schema & Config Validation")
    targets = [
        "vercel.json",
        "package.json",
        "index/.well-known/mcp/server-card.json",
        "index/.well-known/ai-catalog.json",
        "index/.well-known/agent.json",
        "index/.well-known/agent-skills/index.json",
        "index/mcp/data.json",
        "index/trackers/data.json",
        "index/brain/data.json",
        "server.json",
    ]
    checked = 0
    for rel in targets:
        p = os.path.join(ROOT, rel)
        if not os.path.exists(p):
            warn(f"Missing optional JSON: {rel}")
            continue
        try:
            json.load(open(p, encoding="utf-8"))
            checked += 1
        except Exception as e:
            err(f"{rel}: invalid JSON ({e})")
    ok(f"{checked} JSON config/discovery files parsed cleanly")


def check_vercel_guards():
    print("\n4. vercel.json Critical Routing Guards")
    p = os.path.join(ROOT, "vercel.json")
    cfg = json.load(open(p, encoding="utf-8"))
    redirects = cfg.get("redirects", [])
    rewrites = cfg.get("rewrites", [])
    headers = cfg.get("headers", [])

    if any(r.get("source") == "/script%3E/" and r.get("destination") == "/" for r in redirects):
        ok("/script%3E/ -> / permanent redirect intact")
    else:
        err("vercel.json: missing /script%3E/ -> / redirect")

    if any(r.get("source") == "/press-releases/:slug/" and "/api/archive" in r.get("destination", "") for r in rewrites):
        ok("/press-releases/:slug/ -> /api/archive rewrite intact")
    else:
        err("vercel.json: missing /press-releases/:slug/ archive rewrite")

    global_link = ""
    for h in headers:
        if h.get("source") == "/(.*)":
            for kv in h.get("headers", []):
                if kv.get("key", "").lower() == "link":
                    global_link = kv.get("value", "")
    if "/llms.txt" in global_link and "/sitemap.xml" in global_link:
        ok("Global Link header includes /llms.txt and /sitemap.xml")
    else:
        err("vercel.json: global Link header missing /llms.txt or /sitemap.xml")


def check_robots_txt():
    print("\n5. robots.txt AI & SEO Guards")
    p = os.path.join(ROOT, "index/robots.txt")
    if not os.path.exists(p):
        err("index/robots.txt missing")
        return
    text = open(p, encoding="utf-8").read()
    if re.search(r"User-agent:\s*\*\s+(?:Disallow:[^\n]*\n|Allow:[^\n]*\n)*Content-Signal:\s*", text):
        ok("Content-Signal placed directly under User-agent: *")
    else:
        err("index/robots.txt: Content-Signal missing under User-agent: *")

    if "sitemaps/json-feeds.xml" in text or "sitemaps/markdown-feeds.xml" in text:
        err("index/robots.txt: bulk JSON/MD feed sitemaps should not be listed in robots.txt")
    else:
        ok("robots.txt excludes bulk JSON/MD sitemaps (Googlebot crawl budget protected)")

    if "User-agent: Googlebot" not in text or "Disallow: /*/data.json" not in text or "Disallow: /*/index.md" not in text:
        err("index/robots.txt: Googlebot crawl-budget disallow for /*/data.json & /*/index.md missing")
    else:
        ok("robots.txt separates Googlebot (HTML focus) from AI bots (.json/.md open)")

    for bot in ["GPTBot", "OAI-SearchBot", "ClaudeBot", "PerplexityBot"]:
        m = re.search(rf"User-agent:\s*{bot}\s*\n\s*Disallow:\s*/\s*$", text, re.M)
        if m:
            err(f"index/robots.txt: accidentally blocking {bot}")
    ok("Major AI bots remain allowed in robots.txt")


def check_single_source_of_truth():
    print("\n6. Single Source of Truth (Exact Dynamic Corpus Count Check)")
    slugs = set()
    data_files = [os.path.join(ROOT, "data/articles_master.json")] + sorted(
        glob.glob(os.path.join(ROOT, "data/articles_archive_*.json"))
    )
    for fp in data_files:
        if not os.path.exists(fp):
            continue
        with open(fp, "r", encoding="utf-8") as f:
            for item in json.load(f):
                if item.get("slug"):
                    slugs.add(item["slug"])
    true_count = len(slugs)
    true_fmt = f"{true_count:,}"

    # Verify index/mcp/data.json exact match
    mcp_data_path = os.path.join(ROOT, "index/mcp/data.json")
    if os.path.exists(mcp_data_path):
        md = json.load(open(mcp_data_path, encoding="utf-8"))
        if md.get("totalCorpusArticles") != true_count:
            err(
                f"index/mcp/data.json: totalCorpusArticles={md.get('totalCorpusArticles')} != true corpus {true_count} (run scripts/sync_all_counts.py)"
            )

    # Verify MCP server & .well-known discovery files contain the exact current count
    ssot_files = [
        "api/mcp.js",
        "server.json",
        "index/.well-known/mcp/server-card.json",
        "index/.well-known/ai-catalog.json",
        "index/.well-known/agent.json",
    ]
    for rel in ssot_files:
        p = os.path.join(ROOT, rel)
        if not os.path.exists(p):
            continue
        content = open(p, encoding="utf-8").read()
        if true_fmt not in content:
            err(f"{rel}: missing current corpus count {true_fmt} (run scripts/sync_all_counts.py)")
    if not any("run scripts/sync_all_counts.py" in e for e in ERRORS):
        ok(f"Exact SSOT count {true_fmt} verified across MCP, server.json, .well-known & /mcp/")
    return true_count


def check_data_and_template_invariants():
    print("\n7. Data & Template Invariants")
    # 7a. Company entities index: >= 300 entities, zero 0-mention, zero double-escaped regexes
    comp_idx_path = os.path.join(ROOT, "data/company_entities_index.json")
    if not os.path.exists(comp_idx_path):
        err("data/company_entities_index.json missing")
    else:
        comp_idx = json.load(open(comp_idx_path, encoding="utf-8"))
        ents = comp_idx.get("entities", [])
        zeros = [e["slug"] for e in ents if int(e.get("mentionCount") or 0) == 0]
        dbl_bs = [e["slug"] for e in ents if "\\\\b" in str(e.get("pattern") or "")]
        if len(ents) < 300:
            err(f"data/company_entities_index.json has only {len(ents)} entities (expected >= 300)")
        elif zeros:
            err(f"data/company_entities_index.json has {len(zeros)} zero-mention entities: {zeros[:5]}")
        elif dbl_bs:
            err(f"data/company_entities_index.json has {len(dbl_bs)} double-escaped regexes: {dbl_bs[:5]}")
        else:
            ok(f"{len(ents)} tracked entities verified (0 zero-mention, 0 double-escaped regexes)")

    # 7b. generate_companies.py embeds #ccm-agent-rating & no double-escaped \\b
    gc_path = os.path.join(ROOT, "scripts/generate_companies.py")
    if os.path.exists(gc_path):
        gc_src = open(gc_path, encoding="utf-8").read()
        if 'id="ccm-agent-rating"' not in gc_src:
            err("scripts/generate_companies.py missing embedded #ccm-agent-rating widget")
        elif any('r"' in ln and "\\\\b" in ln for ln in gc_src.splitlines()):
            err("scripts/generate_companies.py contains double-escaped \\\\b in raw regex string")
        else:
            ok("scripts/generate_companies.py embeds #ccm-agent-rating & clean regexes")

    # 7c. Every /companies/*/index.html has #ccm-agent-rating and no skip-link
    comp_htmls = glob.glob(os.path.join(ROOT, "index/companies/*/index.html"))
    missing_rating = []
    has_skiplink = []
    for hp in comp_htmls:
        txt = open(hp, encoding="utf-8").read()
        if "ccm-agent-rating" not in txt:
            missing_rating.append(os.path.basename(os.path.dirname(hp)))
        if "skip-link" in txt:
            has_skiplink.append(os.path.basename(os.path.dirname(hp)))
    if missing_rating:
        err(f"{len(missing_rating)} company HTML pages missing #ccm-agent-rating: {missing_rating[:5]}")
    elif has_skiplink:
        err(f"{len(has_skiplink)} company HTML pages contain forbidden skip-link: {has_skiplink[:5]}")
    else:
        ok(f"All {len(comp_htmls)} company HTML pages have #ccm-agent-rating and 0 skip-links")

    # 7d. Enforcement dataset invariants (CFTC Santos/Perez + actionType + dollar labels)
    enf_path = os.path.join(ROOT, "data/intelligence_enforcement.json")
    if os.path.exists(enf_path):
        enf = json.load(open(enf_path, encoding="utf-8"))
        items = enf.get("items", [])
        santos_priced = [x for x in items if "santos" in x.get("title", "").lower() and x.get("amountLabel") not in (None, "", "—")]
        if len(items) < 1000:
            err(f"data/intelligence_enforcement.json has only {len(items)} items (expected >= 1000)")
        elif not items[0].get("actionType"):
            err("data/intelligence_enforcement.json missing actionType classification")
        elif not santos_priced:
            err("data/intelligence_enforcement.json missing priced CFTC Santos record (e.g. $35K)")
        else:
            ok(f"Enforcement dataset verified ({len(items)} items, actionType + priced CFTC records intact)")

    # 7e. No retired ?vote=yes/no links in index/**/*.md or index/**/*.json
    stale_votes = []
    for ext in ("*.md", "*.json"):
        for fp in glob.glob(os.path.join(ROOT, "index", "**", ext), recursive=True):
            try:
                if "vote=yes" in open(fp, encoding="utf-8", errors="ignore").read():
                    stale_votes.append(os.path.relpath(fp, ROOT))
            except Exception:
                pass
    if stale_votes:
        err(f"Found retired vote=yes/no links in: {stale_votes[:5]}")
    else:
        ok("Zero retired vote=yes/no links in index/ Markdown & JSON files")

    # 7f. Zero //topic/ double-slash links & zero 404 /topic/ links in press-releases
    valid_topics = set(
        d for d in os.listdir(os.path.join(ROOT, "index/topic")) if os.path.isdir(os.path.join(ROOT, "index/topic", d))
    )
    dbl_slash = []
    broken_topic = []
    for hp in glob.glob(os.path.join(ROOT, "index/press-releases/*/index.html")):
        txt = open(hp, encoding="utf-8", errors="ignore").read()
        if "//topic/" in txt:
            dbl_slash.append(os.path.basename(os.path.dirname(hp)))
        for m in re.findall(r'href="/topic/([^/"#?]+)/?"', txt):
            if m not in valid_topics:
                broken_topic.append(f"{os.path.basename(os.path.dirname(hp))}->{m}")
    if dbl_slash:
        err(f"Found //topic/ double-slash links in {len(dbl_slash)} pages: {dbl_slash[:5]}")
    elif broken_topic:
        err(f"Found {len(broken_topic)} 404 /topic/ links in press releases: {broken_topic[:5]}")
    else:
        ok("Zero //topic/ double-slash links and zero 404 /topic/ links in press releases")

    # 7g. Zero public noindex pages (only /admin/ and /amplifier/ may have noindex)
    pub_noindex = []
    for hp in glob.glob(os.path.join(ROOT, "index/**/*.html"), recursive=True):
        rel = os.path.relpath(hp, os.path.join(ROOT, "index"))
        if rel.startswith("admin/") or rel.startswith("amplifier/"):
            continue
        if "noindex" in open(hp, encoding="utf-8", errors="ignore").read():
            pub_noindex.append(rel)
    if pub_noindex:
        err(f"Found public pages with noindex: {pub_noindex[:5]}")
    else:
        ok("Zero public pages have noindex (only private /admin/ and /amplifier/)")

    # 7h. Content rating UI widget present in press-releases
    missing_crating = []
    for hp in glob.glob(os.path.join(ROOT, "index/press-releases/*/index.html")):
        if "ccm-content-rating" not in open(hp, encoding="utf-8", errors="ignore").read():
            missing_crating.append(os.path.basename(os.path.dirname(hp)))
    if missing_crating:
        err(f"{len(missing_crating)} press release HTML pages missing #ccm-content-rating: {missing_crating[:5]}")
    else:
        ok("All static press release HTML pages embed #ccm-content-rating (0-100 score + review count)")

    # 7i. All static press-release data.json & index.md include contentRating + agentFeedback
    missing_pr_json = []
    missing_pr_md = []
    for dp in glob.glob(os.path.join(ROOT, "index/press-releases/*/data.json")):
        slug_d = os.path.basename(os.path.dirname(dp))
        try:
            dj = json.load(open(dp, encoding="utf-8"))
            if "contentRating" not in dj or "agentFeedback" not in dj:
                missing_pr_json.append(slug_d)
        except Exception:
            missing_pr_json.append(slug_d)
        mp = os.path.join(os.path.dirname(dp), "index.md")
        if os.path.exists(mp):
            mt = open(mp, encoding="utf-8", errors="ignore").read()
            if "api/content-rating/" not in mt or "api/agent-feedback/" not in mt:
                missing_pr_md.append(slug_d)
    if missing_pr_json:
        err(f"{len(missing_pr_json)} press release data.json missing contentRating/agentFeedback: {missing_pr_json[:5]}")
    elif missing_pr_md:
        err(f"{len(missing_pr_md)} press release index.md missing content-rating/agent-feedback: {missing_pr_md[:5]}")
    else:
        ok("All static press release data.json & index.md include contentRating + agentFeedback")

    # 7j. Strict prohibition of AI-generation terms across index/**/*.html (mirrors verify_site.py [5/5])
    ai_term_re = re.compile(
        r"(ai[- ]generated|generated by ai|generated with ai|ai[- ]written|written by ai|"
        r"ai[- ]created|created by ai|ai[- ]assisted|assisted by ai|machine[- ]generated|ai content policy)",
        re.I,
    )
    ai_hits = []
    for p in glob.glob(os.path.join(ROOT, "index", "**", "*.html"), recursive=True):
        txt = open(p, encoding="utf-8", errors="ignore").read()
        m = ai_term_re.search(txt)
        if m:
            ai_hits.append((os.path.relpath(p, ROOT), m.group(0)))
    if ai_hits:
        err(f"Forbidden AI-generation terms in {len(ai_hits)} HTML file(s): {ai_hits[:5]}")
    else:
        ok("Zero forbidden AI-generation terms across all index/**/*.html")


def check_runtime_api_smoke(true_count):
    print("\n8. Live Node.js API & MCP Runtime Smoke Tests")
    js_test = r"""
const assert = require("assert");
const mcpHandler = require("./api/mcp");
const v1Handler = require("./api/v1");
const fbHandler = require("./api/agent-feedback");
const ratingHandler = require("./api/company-rating");
const contentRatingHandler = require("./api/content-rating");
const agentsHandler = require("./api/agents");

function mockRes() {
  const headers = {};
  let statusCode = 200;
  let body = null;
  return {
    setHeader: (k, v) => { headers[k.toLowerCase()] = v; },
    status: (c) => { statusCode = c; return { json: (d) => { body = d; }, end: () => {} }; },
    getResult: () => ({ statusCode, headers, body }),
  };
}

(async () => {
  const expectedCount = Number(process.env.CCM_TRUE_COUNT);

  // 1. MCP resources/read
  const r1 = mockRes();
  await mcpHandler({ method: "POST", headers: {}, body: { jsonrpc: "2.0", id: 1, method: "resources/read", params: { uri: "cryptocasinomedia://newsroom/metrics" } } }, r1);
  assert.strictEqual(r1.getResult().statusCode, 200);
  const metrics = JSON.parse(r1.getResult().body.result.contents[0].text);
  assert.strictEqual(metrics.totalArticles, expectedCount, "MCP metrics totalArticles mismatch");

  // 2. MCP compare_entities vs get_company_intelligence quarterlyVelocity consistency
  const r2a = mockRes();
  await mcpHandler({ method: "POST", headers: {}, body: { jsonrpc: "2.0", id: 2, method: "tools/call", params: { name: "compare_entities", arguments: { entity_a: "kalshi", entity_b: "polymarket" } } } }, r2a);
  const cmp = JSON.parse(r2a.getResult().body.result.content[0].text);
  assert.strictEqual(cmp.ok, true);
  assert.ok(String(cmp.entities[0].quarterlyVelocity[0].quarter).startsWith("2026-"), "compare_entities quarterlyVelocity stale");

  const r2b = mockRes();
  await mcpHandler({ method: "POST", headers: {}, body: { jsonrpc: "2.0", id: 3, method: "tools/call", params: { name: "get_company_intelligence", arguments: { slug: "kalshi" } } } }, r2b);
  const comp = JSON.parse(r2b.getResult().body.result.content[0].text);
  assert.strictEqual(cmp.entities[0].quarterlyVelocity[0].quarter, comp.quarterlyVelocity[0].quarter);
  assert.strictEqual(cmp.entities[0].quarterlyVelocity[0].count, comp.quarterlyVelocity[0].count);

  // 3. MCP get_industry_statistics operators metricDefinition
  const r3 = mockRes();
  await mcpHandler({ method: "POST", headers: {}, body: { jsonrpc: "2.0", id: 4, method: "tools/call", params: { name: "get_industry_statistics", arguments: { dataset: "operators" } } } }, r3);
  const stats = JSON.parse(r3.getResult().body.result.content[0].text);
  assert.ok(stats.metricDefinition && stats.operatorCoverageMentions && stats.operatorCoverageMentionsLeadBody);

  // 4. MCP query_b2b_intelligence enforcement + action_type
  const r4 = mockRes();
  await mcpHandler({ method: "POST", headers: {}, body: { jsonrpc: "2.0", id: 5, method: "tools/call", params: { name: "query_b2b_intelligence", arguments: { dataset: "enforcement", q: "santos", action_type: "enforcement_action" } } } }, r4);
  const enf = JSON.parse(r4.getResult().body.result.content[0].text);
  assert.strictEqual(enf.ok, true);
  assert.ok(enf.returned >= 1, "enforcement santos query returned 0");

  // 5. v1 discovery + agent-feedback + company-rating
  const r5 = mockRes();
  await v1Handler({ method: "GET", url: "/api/v1/", headers: {} }, r5);
  assert.strictEqual(r5.getResult().statusCode, 200);

  const r6 = mockRes();
  await fbHandler({ method: "GET", headers: {}, query: {} }, r6);
  assert.strictEqual(r6.getResult().statusCode, 200);
  assert.strictEqual(r6.getResult().body.surveyVersion, "2.0");

  const r7 = mockRes();
  await ratingHandler({ method: "GET", headers: {}, query: {} }, r7);
  assert.strictEqual(r7.getResult().statusCode, 200);
  assert.strictEqual(r7.getResult().body.mcpTool, "rate_company");

  const r8 = mockRes();
  await contentRatingHandler({ method: "GET", headers: {}, query: {} }, r8);
  assert.strictEqual(r8.getResult().statusCode, 200);
  assert.strictEqual(r8.getResult().body.mcpTool, "rate_content");

  const r9 = mockRes();
  await agentsHandler({ method: "GET", headers: {}, query: {} }, r9);
  assert.strictEqual(r9.getResult().statusCode, 200);
  assert.strictEqual(r9.getResult().body.ok, true);

  // 6. Archive HTML renders common homepage header, SVG logo, utility bar, search, and footer
  const archiveHandler = require("./api/archive");
  let archiveHtml = "";
  let archiveStatus = 200;
  const r10 = {
    setHeader: () => {},
    status: (c) => {
      archiveStatus = c;
      return {
        send: (d) => { archiveHtml = String(d); },
        json: (d) => { archiveHtml = JSON.stringify(d); },
        end: () => {},
      };
    },
  };
  await archiveHandler({ method: "GET", headers: {}, query: { slug: "ripple-became-a-bank-in-2026-yet-xrp-lost-its-1", format: "html" } }, r10);
  assert.strictEqual(archiveStatus, 200, "archive article status != 200");
  assert.ok(archiveHtml.includes('id="utility-top-bar"'), "archive HTML missing utility-top-bar");
  assert.ok(archiveHtml.includes('id="primary-nav"'), "archive HTML missing primary-nav");
  assert.ok(archiveHtml.includes('id="footer"'), "archive HTML missing footer");
  assert.ok(archiveHtml.includes('<svg width="28" height="28"'), "archive HTML missing SVG CCM logo");
  assert.ok(archiveHtml.includes('id="search-input"'), "archive HTML missing search input");
  assert.ok(!archiveHtml.includes("bg-gray-900 text-white px-1.5"), "archive HTML still has fake CCM box logo");
  assert.ok(!archiveHtml.includes("skip-link"), "archive HTML has skip-link");
})().catch((e) => { console.error(e); process.exit(1); });
"""
    env = dict(os.environ, CCM_TRUE_COUNT=str(true_count))
    r = subprocess.run(["node", "-e", js_test], cwd=ROOT, env=env, capture_output=True, text=True)
    if r.returncode != 0:
        err(f"Runtime API/MCP smoke test failed: {(r.stderr or r.stdout).strip()}")
    else:
        ok("All 7 live Node.js API & MCP runtime smoke tests passed")


def check_common_header_consistency():
    print("\n9. Common Header / Nav / Logo Consistency")
    from pathlib import Path
    root_path = Path(ROOT)
    vj = json.loads((root_path / "vercel.json").read_text(encoding="utf-8"))
    inc = vj.get("functions", {}).get("api/archive.js", {}).get("includeFiles", "")
    if "index/index.html" not in inc:
        err("vercel.json api/archive.js includeFiles missing index/index.html")
    else:
        ok("vercel.json api/archive.js includeFiles includes index/index.html")

    archive_js = (root_path / "api" / "archive.js").read_text(encoding="utf-8")
    if "bg-gray-900 text-white px-1.5" in archive_js:
        err("api/archive.js still contains stripped-down fake CCM box logo")
    else:
        ok("api/archive.js uses common index/index.html header/footer shell")

    bad_hdr = []
    for p in (root_path / "index").rglob("*.html"):
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if "bg-gray-900 text-white px-1.5" in txt or "CCM</span>" in txt:
            bad_hdr.append((str(p.relative_to(root_path)), "fake_ccm_logo"))
        elif "<header" in txt and ('id="primary-nav"' not in txt or 'id="utility-top-bar"' not in txt):
            bad_hdr.append((str(p.relative_to(root_path)), "missing_common_nav_or_util"))
    if bad_hdr:
        err(f"{len(bad_hdr)} HTML page(s) have non-standard header/nav (e.g. {bad_hdr[:5]})")
    else:
        ok("All HTML pages under index/ use the exact common #utility-top-bar and #primary-nav")


def main():
    print("=== CryptoCasinoMedia CI Health Check ===")
    check_python_syntax()
    check_js_syntax()
    check_json_files()
    check_vercel_guards()
    check_robots_txt()
    true_count = check_single_source_of_truth()
    check_data_and_template_invariants()
    check_runtime_api_smoke(true_count)
    check_common_header_consistency()
    print(f"\nSummary: {len(ERRORS)} error(s), {len(WARNINGS)} warning(s)")
    if ERRORS:
        sys.exit(1)
    print("ALL CHECKS PASSED.")


if __name__ == "__main__":
    main()
