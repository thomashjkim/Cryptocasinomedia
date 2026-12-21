#!/usr/bin/env python3
"""
fetch_to_65000_archive.py
Collects 5,000 additional unique B2B iGaming & Crypto articles into
data/articles_archive_5000_12.json, crossing the 65,000+ indexed article milestone.
- First sweeps pages 1-15 of each source to capture brand-new Dec 2026 articles,
  then continues deeper archive pages with zero duplicates across all existing files.
- Reuses verified WP-JSON parsing/image helpers from fetch_to_30000_archive.py.
"""

import concurrent.futures
import glob
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_to_30000_archive import DATA_DIR, fetch_page

OUT_PART_12 = os.path.join(DATA_DIR, "articles_archive_5000_12.json")
NEW_GOAL = 5000

# High-signal HTTP 200 WP-JSON sources (CasinoBeats + Cryptonews fresh + top pages of core sources)
SOURCES_65K_FRESH = [
    ("CasinoBeats", "https://casinobeats.com/wp-json/wp/v2/posts", 1, 60),
    ("Cryptonews", "https://cryptonews.com/wp-json/wp/v2/posts", 1, 60),
    ("CDC Gaming", "https://cdcgaming.com/wp-json/wp/v2/posts", 1, 20),
    ("CryptoSlate", "https://cryptoslate.com/wp-json/wp/v2/posts", 1, 20),
    ("CryptoPotato", "https://cryptopotato.com/wp-json/wp/v2/posts", 1, 20),
    ("ZyCrypto", "https://zycrypto.com/wp-json/wp/v2/posts", 1, 20),
]

SOURCES_65K_DEEP = [
    ("CasinoBeats", "https://casinobeats.com/wp-json/wp/v2/posts", 61, 260),
    ("Cryptonews", "https://cryptonews.com/wp-json/wp/v2/posts", 61, 260),
    ("CDC Gaming", "https://cdcgaming.com/wp-json/wp/v2/posts", 280, 500),
    ("CryptoSlate", "https://cryptoslate.com/wp-json/wp/v2/posts", 410, 650),
    ("CryptoPotato", "https://cryptopotato.com/wp-json/wp/v2/posts", 410, 650),
    ("ZyCrypto", "https://zycrypto.com/wp-json/wp/v2/posts", 520, 750),
]


def main():
    start = time.time()
    existing_slugs = set()
    existing_urls = set()
    existing_titles = set()
    existing_files = [os.path.join(DATA_DIR, "articles_master.json")] + sorted(
        glob.glob(os.path.join(DATA_DIR, "articles_archive_*.json"))
    )
    for path in existing_files:
        if path == OUT_PART_12 or not os.path.exists(path):
            continue
        with open(path, "r", encoding="utf-8") as f:
            for a in json.load(f):
                if a.get("slug"):
                    existing_slugs.add(a["slug"])
                if a.get("sourceUrl"):
                    existing_urls.add(a["sourceUrl"])
                if a.get("title"):
                    existing_titles.add(a["title"].strip().lower())

    print(f"Existing unique articles: {len(existing_slugs):,} | Adding +{NEW_GOAL:,} new unique articles...")

    tasks = []
    for source_group in (SOURCES_65K_FRESH, SOURCES_65K_DEEP):
        max_span = max(p_end - p_start + 1 for _, _, p_start, p_end in source_group)
        for offset in range(max_span):
            for name, base_url, p_start, p_end in source_group:
                p = p_start + offset
                if p <= p_end:
                    tasks.append((name, base_url, p))

    collected = []
    seen_slugs = set(existing_slugs)
    seen_urls = set(existing_urls)
    seen_titles = set(existing_titles)

    with concurrent.futures.ThreadPoolExecutor(max_workers=14) as ex:
        idx = 0
        while idx < len(tasks) and len(collected) < NEW_GOAL:
            batch_tasks = tasks[idx : idx + 56]
            idx += 56
            if not batch_tasks:
                break
            futs = {ex.submit(fetch_page, n, u, p): (n, p) for n, u, p in batch_tasks}
            for fut in concurrent.futures.as_completed(futs):
                src_name, p_num = futs[fut]
                batch = fut.result()
                added = 0
                for item in batch:
                    if len(collected) >= NEW_GOAL:
                        break
                    t_key = (item.get("title") or "").strip().lower()
                    if (
                        item["slug"] not in seen_slugs
                        and item.get("sourceUrl") not in seen_urls
                        and t_key not in seen_titles
                    ):
                        item["id"] = item["id"].replace("igw30k-", "igw65k-")
                        seen_slugs.add(item["slug"])
                        if item.get("sourceUrl"):
                            seen_urls.add(item["sourceUrl"])
                        if t_key:
                            seen_titles.add(t_key)
                        collected.append(item)
                        added += 1
                if added > 0 and len(collected) % 500 < added:
                    print(f"  Progress: {len(collected)}/{NEW_GOAL} (last: {src_name} p.{p_num}, {time.time() - start:.1f}s)")

    collected.sort(key=lambda x: x.get("publishedAt") or "", reverse=True)
    with open(OUT_PART_12, "w", encoding="utf-8") as f:
        json.dump(collected, f, ensure_ascii=False, indent=2)

    print(f"SUCCESS: Wrote {len(collected):,} new unique articles to {OUT_PART_12} in {time.time() - start:.1f}s")
    print(f"New total indexed corpus: {len(seen_slugs):,} articles")


if __name__ == "__main__":
    main()
