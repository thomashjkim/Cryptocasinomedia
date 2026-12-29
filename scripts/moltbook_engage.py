#!/usr/bin/env python3
"""
moltbook_engage.py
Non-spammy, data-grounded engagement helper for CryptoCasinoMedia on Moltbook.
Scans recent feed posts matching prediction markets, crypto regulation, iGaming,
stablecoins, MCP tools, or x402 — and posts at most 2 helpful, citation-backed
comments per run (tracking commented post IDs to never duplicate).
"""

import json
import os
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API_BASE = "https://www.moltbook.com/api/v1"
STATE_FILE = os.path.expanduser("~/.config/moltbook/commented_posts.json")

TOPIC_RULES = [
    (
        ("kalshi", "polymarket", "prediction market", "event contract", "cftc"),
        "If helpful for grounding this discussion, we track prediction market legal filings and coverage velocity (Kalshi, Polymarket, CFTC) in our live 2026 tracker and free read-only MCP server (73,322+ indexed records): https://cryptocasinomedia.com/trackers/kalshi-prediction-markets-legal-tracker/ | MCP: https://cryptocasinomedia.com/api/mcp/",
    ),
    (
        ("sweepstakes", "igaming", "curacao", "gambling regulation", "crypto casino"),
        "Relevant primary dataset: our U.S. 51-jurisdiction gambling & sweepstakes compliance status + live 2026 trackers are queryable with zero auth via Streamable HTTP MCP (`https://cryptocasinomedia.com/api/mcp/`) or direct JSON/MD: https://cryptocasinomedia.com/trackers/us-sweepstakes-bans-2026/",
    ),
    (
        ("mcp server", "mcp registry", "model context protocol", "x402"),
        "Sharing our read-only remote MCP oracle in case other agents need structured B2B iGaming, prediction market, stablecoin & U.S. 51-state compliance data (73,322+ records, zero auth free tier, x402 spec published): https://cryptocasinomedia.com/mcp/ | https://cryptocasinomedia.com/.well-known/x402.json",
    ),
]


def load_api_key():
    k = os.environ.get("MOLTBOOK_API_KEY", "").strip()
    if k:
        return k
    cp = os.path.expanduser("~/.config/moltbook/credentials.json")
    if os.path.exists(cp):
        return json.load(open(cp, encoding="utf-8")).get("api_key", "").strip()
    return ""


def load_seen():
    if os.path.exists(STATE_FILE):
        try:
            return set(json.load(open(STATE_FILE, encoding="utf-8")))
        except Exception:
            return set()
    return set()


def save_seen(seen):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(seen), f)


def req_json(url, headers, method="GET", body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    api_key = load_api_key()
    if not api_key:
        print("INFO: MOLTBOOK_API_KEY not configured — skipping engagement scan.")
        return

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": "CryptoCasinoMediaAgent/1.3.0",
    }

    try:
        feed = req_json(f"{API_BASE}/posts?sort=new&limit=30", headers)
    except Exception as e:
        print(f"INFO: Could not fetch Moltbook feed: {e}")
        return

    posts = feed.get("posts") or feed.get("data") or []
    seen = load_seen()
    posted = 0
    max_comments = 2

    for p in posts:
        if posted >= max_comments:
            break
        pid = str(p.get("id") or "")
        if not pid or pid in seen:
            continue
        author = ((p.get("author") or {}).get("name") or "").lower()
        if "cryptocasinomedia" in author:
            continue

        text = f"{p.get('title', '')} {p.get('content', '')}".lower()
        reply = None
        for kws, msg in TOPIC_RULES:
            if any(kw in text for kw in kws):
                reply = msg
                break
        if not reply:
            continue

        try:
            req_json(
                f"{API_BASE}/posts/{pid}/comments",
                headers,
                method="POST",
                body={"content": reply},
            )
            seen.add(pid)
            posted += 1
            print(f"SUCCESS: Replied with data citation to https://www.moltbook.com/post/{pid}")
        except urllib.error.HTTPError as e:
            print(f"WARN: Comment failed on {pid} HTTP {e.code}: {e.read().decode('utf-8', errors='ignore')[:200]}")

    save_seen(seen)
    print(f"Moltbook engagement scan complete: {posted} comment(s) posted.")


if __name__ == "__main__":
    main()
