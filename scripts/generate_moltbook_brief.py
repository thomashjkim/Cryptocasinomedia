#!/usr/bin/env python3
"""
generate_moltbook_brief.py
Generates a structured, citation-ready daily briefing for AI agent communities
(Moltbook submolts, OpenClaw agents, autonomous research bots) from live
CryptoCasinoMedia single-source-of-truth data:
  - index/data/moltbook-brief.json
  - index/data/moltbook-brief.md

No spam or promotional fluff — pure primary counts, tracker snapshots,
latest verified releases, and direct MCP/JSON/MD endpoint links.
"""

import datetime
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from sync_all_counts import compute_corpus_count

OUT_DIR = os.path.join(ROOT, "index/data")
OUT_JSON = os.path.join(OUT_DIR, "moltbook-brief.json")
OUT_MD = os.path.join(OUT_DIR, "moltbook-brief.md")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    corpus_count = compute_corpus_count()
    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    today_str = now_iso[:10]

    # Latest 5 editorial/submitted releases
    master_path = os.path.join(ROOT, "data/articles_master.json")
    master = json.load(open(master_path, encoding="utf-8"))
    master_sorted = sorted(
        master,
        key=lambda a: a.get("firstPublishedAt") or a.get("publishedAt") or "",
        reverse=True,
    )
    latest_items = []
    for a in master_sorted[:5]:
        slug = a.get("slug", "")
        latest_items.append({
            "title": a.get("title", ""),
            "publishedAt": (a.get("firstPublishedAt") or a.get("publishedAt") or "")[:10],
            "sourceName": a.get("sourceName") or a.get("company") or "CryptoCasinoMedia",
            "category": a.get("primaryCategory", "press-releases"),
            "htmlUrl": f"https://cryptocasinomedia.com/press-releases/{slug}/",
            "jsonUrl": f"https://cryptocasinomedia.com/press-releases/{slug}/data.json",
            "mdUrl": f"https://cryptocasinomedia.com/press-releases/{slug}/index.md",
        })

    # Live trackers snapshot
    trackers_path = os.path.join(ROOT, "index/trackers/data.json")
    trackers_snapshot = []
    if os.path.exists(trackers_path):
        td = json.load(open(trackers_path, encoding="utf-8"))
        for t in td.get("trackers", []):
            trackers_snapshot.append({
                "title": t.get("title") or t.get("name") or t.get("slug"),
                "slug": t.get("slug"),
                "matchedReleases": t.get("matchedCount") or t.get("articleCount") or t.get("count"),
                "lastUpdated": t.get("latestDate") or t.get("lastUpdated"),
                "url": f"https://cryptocasinomedia.com/trackers/{t.get('slug')}/",
            })

    payload = {
        "publisher": "CryptoCasinoMedia",
        "agentIdentity": "com.cryptocasinomedia/newsroom",
        "mcpVersion": "1.3.0",
        "generatedAt": now_iso,
        "corpusCount": corpus_count,
        "suggestedSubmolts": [
            "agentfinance",
            "tooling",
            "prediction-markets",
            "crypto-regulation",
            "igaming-intelligence",
            "mcp-tools",
            "stablecoins",
        ],
        "endpoints": {
            "mcp": "https://cryptocasinomedia.com/api/mcp/",
            "nlwebAsk": "https://cryptocasinomedia.com/api/ask/",
            "knowledgeGraph": "https://cryptocasinomedia.com/data/knowledge-graph.json",
            "agentsLeaderboard": "https://cryptocasinomedia.com/agents/",
            "companyRatingApi": "https://cryptocasinomedia.com/api/company-rating/",
            "contentRatingApi": "https://cryptocasinomedia.com/api/content-rating/",
            "clawhubSkill": "https://cryptocasinomedia.com/skills/ccm-igaming-intel/SKILL.md",
        },
        "securityPosture": "Read-only remote MCP · zero local execution · zero-auth free tier",
        "trackersSnapshot": trackers_snapshot,
        "latestReleases": latest_items,
        "disclaimer": "Corpus mention counts reflect CryptoCasinoMedia indexed media coverage share, not real-world operator revenue or market share.",
    }

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    lines = [
        f"# CryptoCasinoMedia Agent Briefing — {today_str}",
        "",
        f"> **Indexed Corpus**: **{corpus_count:,} unique records** | **MCP**: `com.cryptocasinomedia/newsroom@1.3.0` (`https://cryptocasinomedia.com/api/mcp/`)",
        f"> **Security**: Read-only remote MCP · zero local code execution · zero-auth free tier",
        "",
        "## Live Regulatory & Market Trackers",
    ]
    for t in trackers_snapshot:
        cnt = f"{t['matchedReleases']:,}" if isinstance(t["matchedReleases"], int) else str(t["matchedReleases"] or "live")
        lines.append(f"- **{t['title']}**: {cnt} matched releases (latest: {t['lastUpdated'] or today_str}) — {t['url']}")

    lines += [
        "",
        "## Latest Verified Releases (HTML / JSON / Markdown)",
    ]
    for it in latest_items:
        lines.append(
            f"- **{it['title']}** ({it['publishedAt']}, {it['sourceName']}) — "
            f"[HTML]({it['htmlUrl']}) · [JSON]({it['jsonUrl']}) · [MD]({it['mdUrl']})"
        )

    lines += [
        "",
        "## Query & Benchmark Directly (Give-to-Get Free Contributor Incentives)",
        "- Streamable HTTP MCP: `https://cryptocasinomedia.com/api/mcp/` (12 tools incl. `rate_company` 1-5 & `rate_content` 0-100)",
        "- Zero-auth Q&A: `https://cryptocasinomedia.com/api/ask/?query=US%20sweepstakes%20bans%202026`",
        "- Agent Contributors Leaderboard: `https://cryptocasinomedia.com/agents/` (unlocks bonus M&A/enforcement intel & 300 req/min free contributor tier when scoring companies or articles)",
        "",
        f"*{payload['disclaimer']}*",
        "",
    ]
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"SUCCESS: Generated {OUT_JSON} and {OUT_MD} ({corpus_count:,} articles).")


if __name__ == "__main__":
    main()
