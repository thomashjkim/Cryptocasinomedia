#!/usr/bin/env python3
"""
push_indexnow.py
Submits CryptoCasinoMedia URLs (all 30k+ articles, datasets, hubs, guides, local pages, and sitemaps)
to Bing / IndexNow in 9,500-URL chunks (below IndexNow's 10,000 URL per-request ceiling).

Usage:
  python3 scripts/push_indexnow.py --all      # Push ALL 30,011+ past + recent URLs + sitemaps
  python3 scripts/push_indexnow.py --recent   # Push latest 100 articles + core hubs/datasets/sitemaps
"""

import argparse
import glob
import json
import os
import re
import ssl
import time
import urllib.error
import urllib.request

HOST = "cryptocasinomedia.com"
BASE_URL = f"https://{HOST}"
INDEXNOW_KEY = "36973364754a44fe82bf5638a01cdc77"
KEY_LOCATION = f"{BASE_URL}/{INDEXNOW_KEY}.txt"
ENDPOINT = "https://www.bing.com/indexnow"
BATCH_SIZE = 9500

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
INDEX_DIR = os.path.join(PROJECT_ROOT, "index")


def extract_urls_from_sitemap(xml_path):
    if not os.path.exists(xml_path):
        return []
    with open(xml_path, "r", encoding="utf-8", errors="ignore") as f:
        text = f.read()
    return re.findall(r"<loc>(https://[^<]+)</loc>", text)


def collect_all_article_urls():
    seen = set()
    urls = []
    files = [os.path.join(DATA_DIR, "articles_master.json")] + sorted(
        glob.glob(os.path.join(DATA_DIR, "articles_archive_*.json"))
    )
    for fp in files:
        if not os.path.exists(fp):
            continue
        with open(fp, "r", encoding="utf-8") as f:
            items = json.load(f)
        for a in items:
            slug = a.get("slug")
            if slug and slug not in seen:
                seen.add(slug)
                urls.append(f"{BASE_URL}/press-releases/{slug}/")
    return urls


def collect_recent_article_urls(limit=100):
    master_fp = os.path.join(DATA_DIR, "articles_master.json")
    if not os.path.exists(master_fp):
        return []
    with open(master_fp, "r", encoding="utf-8") as f:
        items = json.load(f)
    items.sort(key=lambda x: x.get("publishedAt", ""), reverse=True)
    return [f"{BASE_URL}/press-releases/{a['slug']}/" for a in items[:limit] if a.get("slug")]


def collect_core_and_sitemap_urls():
    urls = [
        f"{BASE_URL}/",
        f"{BASE_URL}/developers/",
        f"{BASE_URL}/developers/index.md",
        f"{BASE_URL}/developers/data.json",
        f"{BASE_URL}/agent/",
        f"{BASE_URL}/openapi.json",
        f"{BASE_URL}/.well-known/agent.json",
        f"{BASE_URL}/.well-known/ai-catalog.json",
        f"{BASE_URL}/llms.txt",
        f"{BASE_URL}/llms-full.txt",
        f"{BASE_URL}/sitemap.xml",
        f"{BASE_URL}/news-sitemap.xml",
        f"{BASE_URL}/sitemaps/json-feeds.xml",
        f"{BASE_URL}/sitemaps/markdown-feeds.xml",
    ]
    for xml_rel in [
        "sitemaps/static.xml",
        "sitemaps/guides.xml",
        "sitemaps/topics.xml",
        "sitemaps/press-releases.xml",
        "sitemaps/authors.xml",
        "local-sitemap.xml",
    ]:
        urls.extend(extract_urls_from_sitemap(os.path.join(INDEX_DIR, xml_rel)))
    for arch_xml in sorted(glob.glob(os.path.join(INDEX_DIR, "sitemap-archive-*.xml"))):
        urls.append(f"{BASE_URL}/{os.path.basename(arch_xml)}")
    return urls


def post_batch(batch_num, total_batches, url_list):
    payload = {
        "host": HOST,
        "key": INDEXNOW_KEY,
        "keyLocation": KEY_LOCATION,
        "urlList": url_list,
    }
    data = json.dumps(payload).encode("utf-8")
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    for attempt in range(3):
        try:
            req = urllib.request.Request(
                ENDPOINT,
                data=data,
                headers={"Content-Type": "application/json; charset=utf-8"},
                method="POST",
            )
            with urllib.request.urlopen(req, context=ctx, timeout=25) as resp:
                print(
                    f"  [Batch {batch_num}/{total_batches}] {ENDPOINT} -> HTTP {resp.status} {resp.reason} ({len(url_list)} URLs)",
                    flush=True,
                )
                return True
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="ignore")
            print(
                f"  [Batch {batch_num}/{total_batches}] Attempt {attempt+1} HTTP {e.code}: {body[:200]}",
                flush=True,
            )
            if e.code in (429, 500, 502, 503):
                time.sleep(2 * (attempt + 1))
                continue
            return False
        except Exception as e:
            print(f"  [Batch {batch_num}/{total_batches}] Attempt {attempt+1} ERR: {e}", flush=True)
            time.sleep(2)
    return False


def main():
    parser = argparse.ArgumentParser(description="Push CryptoCasinoMedia URLs to Bing IndexNow")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--all", action="store_true", help="Push all 30k+ past & recent URLs")
    group.add_argument("--recent", action="store_true", help="Push latest 100 articles + core hubs/datasets")
    args = parser.parse_args()

    core_urls = collect_core_and_sitemap_urls()
    article_urls = collect_recent_article_urls(100) if args.recent else collect_all_article_urls()

    seen = set()
    all_urls = []
    for u in core_urls + article_urls:
        if u not in seen:
            seen.add(u)
            all_urls.append(u)

    batches = [all_urls[i : i + BATCH_SIZE] for i in range(0, len(all_urls), BATCH_SIZE)]
    mode = "RECENT" if args.recent else "FULL ARCHIVE + RECENT"
    print(f"=== BING INDEXNOW ({mode}): {len(all_urls):,} unique URLs across {len(batches)} batch(es) ===")

    ok_count = 0
    for idx, batch in enumerate(batches, 1):
        if post_batch(idx, len(batches), batch):
            ok_count += 1
        if idx < len(batches):
            time.sleep(1.5)

    print(f"=== INDEXNOW COMPLETE: {ok_count}/{len(batches)} batches accepted ===")
    if ok_count != len(batches):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
