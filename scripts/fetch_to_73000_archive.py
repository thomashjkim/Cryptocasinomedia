#!/usr/bin/env python3
"""
fetch_to_73000_archive.py
Collects 5,000 additional unique B2B iGaming & Crypto press releases/articles into
data/articles_archive_5000_13.json, crossing the 73,320+ indexed article milestone.
- Resumes from existing items in OUT_PART_13 so no already-collected articles are lost.
- Pulls from verified HTTP 200 WP-JSON sources including fresh high-volume feeds:
  Gaming Intelligence, Sports Handle, Crypto.news, AMBCrypto, The Daily Hodl.
"""

import concurrent.futures
import glob
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_to_30000_archive import DATA_DIR, fetch_page

OUT_PART_13 = os.path.join(DATA_DIR, "articles_archive_5000_13.json")
NEW_GOAL = 5000

SOURCES_73K_NEW = [
    ("Gaming Intelligence", "https://www.gamingintelligence.com/wp-json/wp/v2/posts", 1, 60),
    ("Sports Handle", "https://sportshandle.com/wp-json/wp/v2/posts", 1, 60),
    ("Crypto.news", "https://crypto.news/wp-json/wp/v2/posts", 1, 60),
    ("AMBCrypto", "https://ambcrypto.com/wp-json/wp/v2/posts", 1, 60),
    ("The Daily Hodl", "https://dailyhodl.com/wp-json/wp/v2/posts", 1, 60),
]


def main():
    start = time.time()
    existing_slugs = set()
    existing_urls = set()
    existing_titles = set()

    collected = []
    if os.path.exists(OUT_PART_13):
        with open(OUT_PART_13, "r", encoding="utf-8") as f:
            collected = json.load(f)
        for a in collected:
            if a.get("slug"):
                existing_slugs.add(a["slug"])
            if a.get("sourceUrl"):
                existing_urls.add(a["sourceUrl"])
            if a.get("title"):
                existing_titles.add(a["title"].strip().lower())

    existing_files = [os.path.join(DATA_DIR, "articles_master.json")] + sorted(
        glob.glob(os.path.join(DATA_DIR, "articles_archive_*.json"))
    )
    for path in existing_files:
        if path == OUT_PART_13 or not os.path.exists(path):
            continue
        with open(path, "r", encoding="utf-8") as f:
            for a in json.load(f):
                if a.get("slug"):
                    existing_slugs.add(a["slug"])
                if a.get("sourceUrl"):
                    existing_urls.add(a["sourceUrl"])
                if a.get("title"):
                    existing_titles.add(a["title"].strip().lower())

    print(
        f"Existing unique total: {len(existing_slugs):,} | Resuming OUT_PART_13 from {len(collected):,}/{NEW_GOAL:,}..."
    )

    tasks = []
    max_span = max(p_end - p_start + 1 for _, _, p_start, p_end in SOURCES_73K_NEW)
    for offset in range(max_span):
        for name, base_url, p_start, p_end in SOURCES_73K_NEW:
            p = p_start + offset
            if p <= p_end:
                tasks.append((name, base_url, p))

    seen_slugs = set(existing_slugs)
    seen_urls = set(existing_urls)
    seen_titles = set(existing_titles)

    with concurrent.futures.ThreadPoolExecutor(max_workers=14) as ex:
        idx = 0
        while idx < len(tasks) and len(collected) < NEW_GOAL:
            batch_tasks = tasks[idx : idx + 50]
            idx += 50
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
                        item["id"] = item["id"].replace("igw30k-", "igw73k-")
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
    with open(OUT_PART_13, "w", encoding="utf-8") as f:
        json.dump(collected, f, ensure_ascii=False, indent=2)

    print(f"SUCCESS: Wrote {len(collected):,} total unique articles to {OUT_PART_13} in {time.time() - start:.1f}s")
    print(f"New total indexed corpus: {len(seen_slugs):,} articles")


if __name__ == "__main__":
    main()
