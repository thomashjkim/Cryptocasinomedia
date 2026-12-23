#!/usr/bin/env python3
"""
brain_orchestrator.py

Autonomous multi-agent orchestrator for CryptoCasinoMedia ("Living Brain").
Zero Slack dependency. Runs automatically after daily_wire_publish.yml collects new wire items:

  1. Analyst Agent: Rebuilds /companies/, /trackers/, /compare/, /datasets/, /mcp/,
     agent feeds (feed.json, latest.jsonl, knowledge-graph.json), sitemaps, and llms.txt.
     Computes 7-day vs prior 30-day velocity & surging entities from the live corpus.
  2. MCP & Discovery Sync Agent: Synchronizes the EXACT live corpus count across
     api/mcp.js, .well-known/mcp/server-card.json, .well-known/ai-catalog.json,
     .well-known/agent.json, and server.json (single source of truth, zero drift).
  3. Auditor Agent: Runs scripts/ci_health_check.py before committing.
  4. Distribution Agent: Submits ONLY clean, high-value HTML URLs (never .md/.json bulk)
     to Bing IndexNow.
  5. Memory / State Writer: Publishes live Brain status to /brain/{index.html,data.json,index.md}
     for both human review and external AI agents.
"""

import collections
import datetime
import glob
import html as html_lib
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
INDEX_DIR = os.path.join(ROOT, "index")
BRAIN_DIR = os.path.join(INDEX_DIR, "brain")
BASE_URL = "https://cryptocasinomedia.com"

sys.path.insert(0, os.path.join(ROOT, "scripts"))
from generate_datasets import extract_template_shell, html_table, md_table, render_page_html


def load_unique_corpus():
    seen = {}
    for fp in sorted(glob.glob(os.path.join(DATA_DIR, "articles_*.json"))):
        if fp.endswith("articles_checksum.json"):
            continue
        try:
            data = json.load(open(fp, encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, dict):
            data = data.get("articles", [])
        if not isinstance(data, list):
            continue
        for a in data:
            slug = a.get("slug")
            if slug and slug not in seen:
                seen[slug] = a
    arr = list(seen.values())
    arr.sort(key=lambda x: str(x.get("publishedAt") or ""), reverse=True)
    return arr


def sync_ssot_counts(total_count):
    label = f"{total_count:,}+"
    updated_files = []

    # 1. api/mcp.js — replace any stale or previous corpus count pattern (XX,XXX+)
    mcp_path = os.path.join(ROOT, "api", "mcp.js")
    if os.path.exists(mcp_path):
        src = open(mcp_path, encoding="utf-8").read()
        new_src = re.sub(r"\b\d{2},\d{3}\+(?=\s+(?:articles|indexed|CryptoCasinoMedia|editorial|crypto|B2B))", label, src)
        new_src = re.sub(r"\(\d{2},\d{3}\+\)", f"({label})", new_src)
        new_src = re.sub(r"Query \d{2},\d{3}-Article", f"Query {total_count:,}-Article", new_src)
        new_src = re.sub(r"mined from \d{2},\d{3}\+ articles", f"mined from {label} articles", new_src)
        new_src = re.sub(r"from the \d{2},\d{3}\+ article corpus", f"from the {label} article corpus", new_src)
        new_src = re.sub(r"first-party \d{2},\d{3}\+ article corpus", f"first-party {label} article corpus", new_src)
        if new_src != src:
            with open(mcp_path, "w", encoding="utf-8") as f:
                f.write(new_src)
            updated_files.append("api/mcp.js")

    # 2. .well-known JSON discovery files
    wk_files = [
        "index/.well-known/mcp/server-card.json",
        "index/.well-known/ai-catalog.json",
        "index/.well-known/agent.json",
    ]
    for rel in wk_files:
        p = os.path.join(ROOT, rel)
        if not os.path.exists(p):
            continue
        src = open(p, encoding="utf-8").read()
        new_src = re.sub(r"\b\d{2},\d{3}\+(?=\s+(?:Articles|articles|structured|indexed))", label, src)
        if new_src != src:
            json.loads(new_src)  # validate before writing
            with open(p, "w", encoding="utf-8") as f:
                f.write(new_src)
            updated_files.append(rel)

    # 3. server.json (enforce <=100 char description)
    srv_path = os.path.join(ROOT, "server.json")
    if os.path.exists(srv_path):
        srv = json.load(open(srv_path, encoding="utf-8"))
        new_desc = f"Search {label} crypto casino, prediction market, stablecoin & US state iGaming records via MCP."
        if len(new_desc) <= 100 and srv.get("description") != new_desc:
            srv["description"] = new_desc
            with open(srv_path, "w", encoding="utf-8") as f:
                json.dump(srv, f, indent=2, ensure_ascii=False)
                f.write("\n")
            updated_files.append("server.json")

    return updated_files


def run_step(label, cmd):
    t0 = time.time()
    print(f"\n[BRAIN] {label}: {' '.join(cmd)}")
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    dur = round(time.time() - t0, 1)
    if r.returncode != 0:
        print(f"  [ERROR] {label} failed ({dur}s):\n{r.stderr[-800:] or r.stdout[-800:]}")
        return {"agent": label, "status": "FAIL", "durationSec": dur, "note": (r.stderr or r.stdout).strip()[-240:]}
    last_line = next((ln.strip() for ln in reversed(r.stdout.splitlines()) if ln.strip()), "OK")
    print(f"  [OK] {label} ({dur}s) — {last_line}")
    return {"agent": label, "status": "PASS", "durationSec": dur, "note": last_line[:240]}


def compute_signals(articles, now_utc):
    d7 = (now_utc - datetime.timedelta(days=7)).strftime("%Y-%m-%d")
    d37 = (now_utc - datetime.timedelta(days=37)).strftime("%Y-%m-%d")
    cats_7d = collections.Counter()
    cats_all = collections.Counter()
    count_7d = 0
    count_prev30 = 0
    for a in articles:
        cat = a.get("primaryCategory") or "press-releases"
        cats_all[cat] += 1
        pub = str(a.get("publishedAt") or "")[:10]
        if pub >= d7:
            count_7d += 1
            cats_7d[cat] += 1
        elif d37 <= pub < d7:
            count_prev30 += 1

    # Top entities by mention count & QoQ momentum from company_entities_index.json
    ent_path = os.path.join(DATA_DIR, "company_entities_index.json")
    top_entities = []
    if os.path.exists(ent_path):
        try:
            ents = json.load(open(ent_path, encoding="utf-8")).get("entities", [])
            ents_sorted = sorted(ents, key=lambda x: -(x.get("mentionCount") or 0))
            for e in ents_sorted[:8]:
                top_entities.append({
                    "name": e.get("name"),
                    "slug": e.get("slug"),
                    "mentions": e.get("mentionCount", 0),
                    "sharePct": e.get("corpusSharePct", 0),
                    "url": e.get("hubUrl") or f"{BASE_URL}/companies/{e.get('slug')}/",
                })
        except Exception:
            pass

    # Latest AEO citation scorecard snapshot
    aeo = {"citationRatePct": None, "checks": 0, "generatedAt": None}
    aeo_path = os.path.join(DATA_DIR, "aeo_citation_report.json")
    if os.path.exists(aeo_path):
        try:
            d = json.load(open(aeo_path, encoding="utf-8"))
            summary = d.get("summary") or {}
            aeo = {
                "citationRatePct": summary.get("citation_rate_pct", d.get("citationRatePct")),
                "checks": summary.get("total_checks", d.get("totalChecks", 0)),
                "generatedAt": d.get("generated_at") or d.get("generatedAt"),
            }
        except Exception:
            pass

    latest_headlines = [
        {
            "date": str(a.get("publishedAt") or "")[:10],
            "title": str(a.get("title") or ""),
            "category": str(a.get("primaryCategory") or "press-releases"),
            "url": f"{BASE_URL}/press-releases/{a.get('slug')}/",
        }
        for a in articles[:8]
    ]

    return {
        "articlesLast7Days": count_7d,
        "articlesPrev30Days": count_prev30,
        "categoryTotals": dict(cats_all.most_common()),
        "categoryLast7Days": dict(cats_7d.most_common()),
        "topEntities": top_entities,
        "aeoScorecard": aeo,
        "latestHeadlines": latest_headlines,
    }


def push_clean_indexnow():
    key = None
    for p in glob.glob(os.path.join(INDEX_DIR, "*.txt")):
        bn = os.path.basename(p)[:-4]
        if len(bn) == 32 and all(c in "0123456789abcdef" for c in bn.lower()):
            key = bn
            break
    if not key:
        return {"agent": "Distribution (Clean IndexNow)", "status": "SKIP", "durationSec": 0, "note": "No IndexNow key file"}

    urls = [
        f"{BASE_URL}/",
        f"{BASE_URL}/brain/",
        f"{BASE_URL}/mcp/",
        f"{BASE_URL}/submit/",
        f"{BASE_URL}/guides/best-crypto-casino-press-release-distribution-2026/",
        f"{BASE_URL}/trackers/",
        f"{BASE_URL}/trackers/us-sweepstakes-bans-2026/",
        f"{BASE_URL}/trackers/kalshi-prediction-markets-legal-tracker/",
        f"{BASE_URL}/trackers/curacao-lok-crypto-licensing-tracker/",
        f"{BASE_URL}/trackers/us-igaming-legislation-tracker-2026/",
        f"{BASE_URL}/trackers/igaming-ma-funding-tracker-2026/",
        f"{BASE_URL}/compare/",
        f"{BASE_URL}/companies/",
        f"{BASE_URL}/companies/kalshi/",
        f"{BASE_URL}/companies/stake/",
        f"{BASE_URL}/companies/polymarket/",
        f"{BASE_URL}/companies/draftkings/",
    ]
    t0 = time.time()
    try:
        payload = json.dumps({
            "host": "cryptocasinomedia.com",
            "key": key,
            "keyLocation": f"{BASE_URL}/{key}.txt",
            "urlList": urls,
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://api.indexnow.org/indexnow",
            data=payload,
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            return {
                "agent": "Distribution (Clean IndexNow)",
                "status": "PASS",
                "durationSec": round(time.time() - t0, 1),
                "note": f"HTTP {r.status} — submitted {len(urls)} clean HTML URLs",
            }
    except Exception as e:
        return {
            "agent": "Distribution (Clean IndexNow)",
            "status": "WARN",
            "durationSec": round(time.time() - t0, 1),
            "note": f"IndexNow error: {e}",
        }


def write_brain_pages(state):
    os.makedirs(BRAIN_DIR, exist_ok=True)
    header_html, footer_html = extract_template_shell()
    canonical = f"{BASE_URL}/brain/"
    agent_rows = [[a["agent"], a["status"], f"{a['durationSec']}s", a["note"][:100]] for a in state["agentRuns"]]
    ent_rows = [[e["name"], f"{e['mentions']:,}", f"{e['sharePct']}%"] for e in state["signals"]["topEntities"]]

    headlines_html = "\n".join(
        f'<li class="py-2.5 border-b border-gray-100 last:border-0 text-sm flex flex-col sm:flex-row sm:items-baseline sm:justify-between gap-1">'
        f'<div><span class="text-[11px] font-mono text-blue-700 bg-blue-50 px-2 py-0.5 rounded-sm mr-2">{html_lib.escape(h["date"])}</span>'
        f'<a href="{html_lib.escape(h["url"])}" class="font-medium text-gray-900 hover:text-blue-700">{html_lib.escape(h["title"])}</a></div>'
        f'<span class="text-xs font-mono text-gray-500 shrink-0">{html_lib.escape(h["category"])}</span></li>'
        for h in state["signals"]["latestHeadlines"]
    )

    body_html = f'''
    <div class="max-w-[1100px] mx-auto px-4 sm:px-6 lg:px-8 py-10 font-sans">
        <nav aria-label="Breadcrumb" class="text-xs font-mono text-gray-500 mb-5 flex items-center gap-2">
            <a href="/" class="hover:text-blue-700">Home</a>
            <span>/</span>
            <span class="text-gray-900">Autonomous Brain Status</span>
        </nav>
        <header class="mb-8 border-b border-gray-200 pb-6">
            <div class="flex flex-wrap items-center justify-between gap-2 mb-2">
                <span class="text-xs uppercase tracking-widest font-semibold text-blue-700 font-mono">AUTONOMOUS MULTI-AGENT PIPELINE &bull; {html_lib.escape(state["overallStatus"])}</span>
                <span class="text-xs font-mono text-gray-500">Last Cycle: {html_lib.escape(state["updatedAt"])}</span>
            </div>
            <h1 class="text-3xl sm:text-4xl font-semibold tracking-tight text-gray-900 mb-3">CryptoCasinoMedia Living Brain</h1>
            <p class="text-base text-gray-600 max-w-3xl leading-relaxed">
                Live operational state of CryptoCasinoMedia&apos;s autonomous multi-agent intelligence loop — collecting breaking wire developments, synchronizing 101 company hubs, 5 live trackers, 20 comparison matrices, 9 datasets, MCP v1.3.0 discovery metadata, and verifying code/SEO integrity on every cycle.
            </p>
        </header>

        <section class="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-8">
            <div class="bg-white border border-gray-200 p-4 rounded-sm"><div class="text-[11px] font-mono uppercase text-gray-500">Indexed Corpus</div><div class="text-2xl font-bold text-gray-900 mt-1">{state["totalCorpusArticles"]:,}</div></div>
            <div class="bg-white border border-gray-200 p-4 rounded-sm"><div class="text-[11px] font-mono uppercase text-gray-500">New (Last 7 Days)</div><div class="text-2xl font-bold text-gray-900 mt-1">{state["signals"]["articlesLast7Days"]:,}</div></div>
            <div class="bg-white border border-gray-200 p-4 rounded-sm"><div class="text-[11px] font-mono uppercase text-gray-500">Active Agents</div><div class="text-2xl font-bold text-gray-900 mt-1">{len(state["agentRuns"])}</div></div>
            <div class="bg-white border border-gray-200 p-4 rounded-sm"><div class="text-[11px] font-mono uppercase text-gray-500">Health Check</div><div class="text-2xl font-bold text-gray-900 mt-1">{html_lib.escape(state["overallStatus"])}</div></div>
        </section>

        <section class="mb-10">
            <h2 class="text-xl font-semibold text-gray-900 mb-3">Agent Execution Log (Latest Cycle)</h2>
            {html_table(["Agent Step", "Status", "Duration", "Summary"], agent_rows)}
        </section>

        <section class="mb-10 grid grid-cols-1 md:grid-cols-2 gap-8">
            <div>
                <h2 class="text-xl font-semibold text-gray-900 mb-3">Top Tracked Entities (Coverage Share)</h2>
                {html_table(["Entity", "Mentions", "Corpus Share"], ent_rows)}
            </div>
            <div>
                <h2 class="text-xl font-semibold text-gray-900 mb-3">Latest Indexed Headlines</h2>
                <div class="bg-white border border-gray-200 rounded-sm px-4 py-1"><ul class="m-0 p-0 list-none">{headlines_html}</ul></div>
            </div>
        </section>

        <div class="border-t border-gray-200 pt-6 flex flex-wrap items-center justify-between gap-3 text-xs text-gray-500 font-mono">
            <span>Zero manual intervention &bull; Single Source of Truth enforced</span>
            <div class="flex items-center gap-3">
                <a href="/brain/data.json" class="hover:text-blue-700">Brain JSON</a>
                <span>&middot;</span>
                <a href="/brain/index.md" class="hover:text-blue-700">Brain Markdown</a>
                <span>&middot;</span>
                <a href="/mcp/" class="hover:text-blue-700">MCP Server</a>
            </div>
        </div>
    </div>
    '''

    schema_obj = {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": "CryptoCasinoMedia Living Brain — Autonomous Agent Status",
        "url": canonical,
        "dateModified": state["updatedAt"],
        "publisher": {"@type": "Organization", "name": "CryptoCasinoMedia", "url": f"{BASE_URL}/"},
    }
    html_out = render_page_html(
        header_html,
        footer_html,
        path="/brain/",
        title="CryptoCasinoMedia Living Brain | Autonomous Agent Status",
        description=f"Live status of CryptoCasinoMedia's autonomous multi-agent intelligence pipeline across {state['totalCorpusArticles']:,} articles.",
        main_html=body_html,
        schema_obj=schema_obj,
    )
    with open(os.path.join(BRAIN_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(html_out)
    with open(os.path.join(BRAIN_DIR, "data.json"), "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)

    md_lines = [
        "# CryptoCasinoMedia Living Brain (Autonomous Agent Status)",
        "",
        f"- **Status**: {state['overallStatus']}",
        f"- **Last Cycle**: {state['updatedAt']}",
        f"- **Total Indexed Corpus**: {state['totalCorpusArticles']:,} articles",
        f"- **Articles (Last 7 Days)**: {state['signals']['articlesLast7Days']:,}",
        f"- **JSON Endpoint**: {canonical}data.json",
        f"- **MCP Server**: {BASE_URL}/api/mcp/",
        "",
        "## Agent Execution Log",
        md_table(["Agent Step", "Status", "Duration", "Summary"], agent_rows),
        "",
        "## Top Tracked Entities",
        md_table(["Entity", "Mentions", "Corpus Share"], ent_rows),
        "",
        "## Latest Headlines",
        *[f"- **{h['date']}** — [{h['title']}]({h['url']}) ({h['category']})" for h in state["signals"]["latestHeadlines"]],
        "",
    ]
    with open(os.path.join(BRAIN_DIR, "index.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines))


def main():
    skip_indexnow = "--skip-indexnow" in sys.argv
    fast_mode = "--fast" in sys.argv  # skips slow full-corpus rebuilds during quick verification
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    updated_iso = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    print("=== CRYPTOCASINOMEDIA LIVING BRAIN ORCHESTRATOR ===")
    articles = load_unique_corpus()
    total_corpus = len(articles)
    print(f"Loaded {total_corpus:,} unique corpus articles.")

    agent_runs = []

    # Step 1: Analyst Agent (downstream intelligence & hub sync)
    if not fast_mode:
        for label, script in [
            ("Analyst: Trackers", "scripts/generate_trackers.py"),
            ("Analyst: Companies", "scripts/generate_companies.py"),
            ("Analyst: Local 51-State", "scripts/link_local_corpus.py"),
            ("Analyst: Comparisons", "scripts/generate_comparisons.py"),
            ("Analyst: Datasets", "scripts/generate_datasets.py"),
            ("Analyst: Agent Feeds", "scripts/generate_agent_feeds.py"),
        ]:
            agent_runs.append(run_step(label, [sys.executable, script]))

    # Step 2: MCP & SSOT Discovery Sync Agent
    t0 = time.time()
    synced = sync_ssot_counts(total_corpus)
    agent_runs.append({
        "agent": "MCP & SSOT Sync",
        "status": "PASS",
        "durationSec": round(time.time() - t0, 1),
        "note": f"Synced {total_corpus:,}+ across: {', '.join(synced) if synced else 'already up-to-date'}",
    })
    agent_runs.append(run_step("MCP Docs (/mcp/)", [sys.executable, "scripts/generate_mcp_docs.py"]))
    agent_runs.append(run_step("Agent Broadcast (MCP/NLWeb/WebSub)", [sys.executable, "scripts/agent_broadcast.py"]))
    agent_runs.append(run_step("Growth & Sales Agent", [sys.executable, "scripts/growth_agent.py"]))
    agent_runs.append(run_step("Sitemap & llms.txt", [sys.executable, "scripts/update_sitemap.py"]))

    # Step 3: Auditor Agent (fail-fast code/SEO/SSOT guard)
    audit_res = run_step("Auditor: CI Health Check", [sys.executable, "scripts/ci_health_check.py"])
    agent_runs.append(audit_res)

    # Step 4: Distribution Agent (clean HTML-only IndexNow)
    if not skip_indexnow and audit_res["status"] == "PASS":
        agent_runs.append(push_clean_indexnow())
    else:
        agent_runs.append({
            "agent": "Distribution (Clean IndexNow)",
            "status": "SKIP",
            "durationSec": 0,
            "note": "Skipped (--skip-indexnow)" if skip_indexnow else "Skipped due to audit failure",
        })

    # Step 5: Compute signals & write live /brain/ state
    signals = compute_signals(articles, now_utc)
    has_fail = any(a["status"] == "FAIL" for a in agent_runs)
    state = {
        "url": f"{BASE_URL}/brain/",
        "jsonUrl": f"{BASE_URL}/brain/data.json",
        "mdUrl": f"{BASE_URL}/brain/index.md",
        "updatedAt": updated_iso,
        "overallStatus": "FAIL" if has_fail else "HEALTHY",
        "totalCorpusArticles": total_corpus,
        "ssotFilesUpdated": synced,
        "agentRuns": agent_runs,
        "signals": signals,
    }
    write_brain_pages(state)
    print(f"\n[BRAIN] Wrote /brain/ (HTML, data.json, index.md) — status: {state['overallStatus']}")

    if has_fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
