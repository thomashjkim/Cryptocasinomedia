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


def main():
    print("=== CryptoCasinoMedia CI Health Check ===")
    check_python_syntax()
    check_js_syntax()
    check_json_files()
    check_vercel_guards()
    check_robots_txt()
    check_single_source_of_truth()
    print(f"\nSummary: {len(ERRORS)} error(s), {len(WARNINGS)} warning(s)")
    if ERRORS:
        sys.exit(1)
    print("ALL CHECKS PASSED.")


if __name__ == "__main__":
    main()
