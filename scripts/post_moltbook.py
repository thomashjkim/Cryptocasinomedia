#!/usr/bin/env python3
"""
post_moltbook.py
Posts CryptoCasinoMedia's daily structured intelligence briefing
(index/data/moltbook-brief.md) to Moltbook (https://www.moltbook.com/api/v1/posts).

Reads MOLTBOOK_API_KEY from environment variable (GitHub Actions Secret) or
~/.config/moltbook/credentials.json. Never stores credentials in git.
Gracefully exits 0 if no API key is configured.
"""

import argparse
import datetime
import json
import os
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRIEF_MD = os.path.join(ROOT, "index/data/moltbook-brief.md")
BRIEF_JSON = os.path.join(ROOT, "index/data/moltbook-brief.json")
API_BASE = "https://www.moltbook.com/api/v1"


def load_api_key():
    key = os.environ.get("MOLTBOOK_API_KEY", "").strip()
    if key:
        return key
    cred_path = os.path.expanduser("~/.config/moltbook/credentials.json")
    if os.path.exists(cred_path):
        with open(cred_path, "r", encoding="utf-8") as f:
            return json.load(f).get("api_key", "").strip()
    return ""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--submolt", default="general", help="Target Moltbook submolt name")
    parser.add_argument("--title", default="", help="Optional custom post title")
    args = parser.parse_args()

    api_key = load_api_key()
    if not api_key:
        print("INFO: MOLTBOOK_API_KEY not configured — skipping Moltbook post.")
        return

    if not os.path.exists(BRIEF_MD):
        print(f"ERROR: Missing {BRIEF_MD}. Run scripts/generate_moltbook_brief.py first.", file=sys.stderr)
        sys.exit(1)

    content = open(BRIEF_MD, "r", encoding="utf-8").read().strip()
    corpus_label = "73,320+"
    if os.path.exists(BRIEF_JSON):
        bj = json.load(open(BRIEF_JSON, encoding="utf-8"))
        if isinstance(bj.get("corpusCount"), int):
            corpus_label = f"{bj['corpusCount']:,}"

    today_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    title = args.title or f"CryptoCasinoMedia Daily Oracle Brief ({today_str}) — {corpus_label} iGaming, Prediction Market & US 51-State Records"
    if len(title) > 290:
        title = title[:290]

    payload = json.dumps({
        "submolt_name": args.submolt,
        "title": title,
        "content": content,
        "type": "text",
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{API_BASE}/posts",
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "CryptoCasinoMediaAgent/1.3.0",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            post = body.get("post", body)
            post_id = post.get("id") or body.get("id")
            post_url = f"https://www.moltbook.com/post/{post_id}" if post_id else "https://www.moltbook.com/u/cryptocasinomedia"
            print(f"SUCCESS: Posted to r/{args.submolt} -> {post_url}")
            if body.get("verification"):
                print("NOTE: Moltbook returned a verification prompt:", json.dumps(body["verification"], ensure_ascii=False))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        print(f"ERROR: Moltbook HTTP {e.code}: {err_body}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
