#!/usr/bin/env python3
"""
fetch_to_40000_archive.py
Collects 5,000 additional unique B2B iGaming & Crypto articles into
data/articles_archive_5000_7.json, bringing the total indexed corpus to 40,012.
- Reuses verified WP-JSON parsing/image helpers from fetch_to_30000_archive.py.
- Preserves original source images verbatim (zero generated images, zero ratio distortion).
- Zero duplicates across all existing master + archive files.
"""

import concurrent.futures
import glob
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_to_30000_archive import DATA_DIR, fetch_page

OUT_PART_7 = os.path.join(DATA_DIR, "articles_archive_5000_7.json")
NEW_GOAL = 5000

SOURCES_40K = [
    ("CDC Gaming", "https://cdcgaming.com/wp-json/wp/v2/posts", 70, 260),
    ("CryptoSlate", "https://cryptoslate.com/wp-json/wp/v2/posts", 200, 420),
    ("CryptoPotato", "https://cryptopotato.com/wp-json/wp/v2/posts", 200, 420),
    ("ZyCrypto", "https://zycrypto.com/wp-json/wp/v2/posts", 291, 450),
    ("Focus Gaming News", "https://focusgn.com/wp-json/wp/v2/posts", 221, 380),
    ("SBC News", "https://sbcnews.co.uk/wp-json/wp/v2/posts", 221, 380),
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
        if path == OUT_PART_7 or not os.path.exists(path):
            continue
        with open(path, "r", encoding="utf-8") as f:
            for a in json.load(f):
                if a.get("slug"):
                    existing_slugs.add(a["slug"])
                if a.get("sourceUrl"):
                    existing_urls.add(a["sourceUrl"])
                if a.get("title"):
                    existing_titles.add(a["title"].strip().lower())

    print(f"Existing unique articles: {len(existing_slugs)} | Adding +{NEW_GOAL} new unique articles...")

    tasks = []
    max_span = max(p_end - p_start + 1 for _, _, p_start, p_end in SOURCES_40K)
    for offset in range(max_span):
        for name, base_url, p_start, p_end in SOURCES_40K:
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
                        item["id"] = item["id"].replace("igw30k-", "igw40k-")
                        seen_slugs.add(item["slug"])
                        if item.get("sourceUrl"):
                            seen_urls.add(item["sourceUrl"])
                        if t_key:
                            seen_titles.add(t_key)
                        collected.append(item)
                        added += 1
                if added and (len(collected) % 500 < added or len(collected) >= NEW_GOAL):
                    print(f"  + {src_name} p{p_num}: +{added} (new collected: {len(collected)}/{NEW_GOAL})", flush=True)

    collected.sort(key=lambda x: x["publishedAt"], reverse=True)
    final = collected[:NEW_GOAL]

    with open(OUT_PART_7, "w", encoding="utf-8") as f:
        json.dump(final, f, separators=(",", ":"), ensure_ascii=False)

    print(
        f"=== COMPLETED IN {time.time() - start:.1f}s: SAVED {len(final)} NEW ARTICLES TO {OUT_PART_7} "
        f"(GRAND TOTAL UNIQUE = {len(existing_slugs) + len(final)}) ==="
    )


if __name__ == "__main__":
    main()
