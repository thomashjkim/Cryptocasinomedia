#!/usr/bin/env python3
"""
sync_all_counts.py
Single Source of Truth synchronizer for CryptoCasinoMedia.
Computes the exact unique article corpus count (data/articles_master.json +
data/articles_archive_*.json) and automatically updates:
  - api/mcp.js
  - server.json
  - index/.well-known/**/*.json
  - index/mcp/ (via scripts/generate_mcp_docs.py)
"""

import glob
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")


def compute_corpus_count():
    slugs = set()
    files = [os.path.join(DATA_DIR, "articles_master.json")] + sorted(
        glob.glob(os.path.join(DATA_DIR, "articles_archive_*.json"))
    )
    for fp in files:
        if not os.path.exists(fp):
            continue
        with open(fp, "r", encoding="utf-8") as f:
            for item in json.load(f):
                s = item.get("slug")
                if s:
                    slugs.add(s)
    return len(slugs)


def sync_file(path, count_formatted):
    if not os.path.exists(path):
        return False
    orig = open(path, "r", encoding="utf-8").read()
    # Replace any 5- or 6-digit corpus count pattern followed by '+' or '-Article' or ' articles'/' press releases'/' indexed'/' records'/' structured'
    updated = re.sub(
        r"\b\d{2,3},\d{3}(?=\+|-Article| articles| press releases| indexed| records| structured)",
        count_formatted,
        orig,
    )
    if updated != orig:
        with open(path, "w", encoding="utf-8") as f:
            f.write(updated)
        return True
    return False


def main():
    count = compute_corpus_count()
    fmt = f"{count:,}"
    print(f"Computed exact unique corpus count: {fmt}")

    targets = [
        os.path.join(ROOT, "api/mcp.js"),
        os.path.join(ROOT, "server.json"),
    ] + sorted(glob.glob(os.path.join(ROOT, "index/.well-known/**/*.json"), recursive=True))

    changed = []
    for t in targets:
        if sync_file(t, fmt):
            changed.append(os.path.relpath(t, ROOT))

    if changed:
        print(f"Synced {len(changed)} file(s): {', '.join(changed)}")
    else:
        print("All MCP/discovery files already match exact corpus count.")

    mcp_gen = os.path.join(ROOT, "scripts/generate_mcp_docs.py")
    if os.path.exists(mcp_gen):
        r = subprocess.run([sys.executable, mcp_gen], cwd=ROOT, capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stderr, file=sys.stderr)
            sys.exit(r.returncode)
        print(r.stdout.strip())


if __name__ == "__main__":
    main()
