#!/usr/bin/env python3
"""
backfill_3topics_1y.py

Backfills missing genuine articles from the past 1 year (2025-12-22 to 2026-12-22)
across 3 strategic B2B verticals:
  1. Prediction Markets & Event Contracts (Kalshi, Polymarket, CFTC, event contracts)
  2. Stablecoins, Payment Rails & Compliance (USDT, USDC, MiCA, Chainalysis, travel rule)
  3. AI, Security & Fraud/Integrity (AML, KYC, fraud, deepfake, GeoComply)

- Preserves exact original publishedAt timestamps so entries interleave chronologically.
- Preserves exact original source URLs and original images verbatim.
- Deduplicates strictly against ALL existing data/articles_*.json files (slug, sourceUrl, title).
- Writes into data/articles_archive_3topics_1y.json.
"""

import concurrent.futures
import glob
import json
import os
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_to_30000_archive import (
    DATA_DIR,
    HEADERS,
    FORBIDDEN_AI_RE,
    categorize,
    extract_image,
    extract_paragraphs,
    slugify,
    strip_html,
)

OUT_FILE = os.path.join(DATA_DIR, "articles_archive_3topics_1y.json")
AFTER_ISO = "2025-12-22T00:00:00"
BEFORE_ISO = "2026-12-22T23:59:59"

SOURCES = [
    ("CDC Gaming", "https://cdcgaming.com/wp-json/wp/v2/posts"),
    ("CryptoSlate", "https://cryptoslate.com/wp-json/wp/v2/posts"),
    ("CryptoPotato", "https://cryptopotato.com/wp-json/wp/v2/posts"),
    ("ZyCrypto", "https://zycrypto.com/wp-json/wp/v2/posts"),
]

# (topic_tag, search_query, max_pages_per_source)
SEARCH_PLAN = [
    # 1. Prediction Markets & Event Contracts
    ("Prediction Markets", "kalshi", 8),
    ("Prediction Markets", "polymarket", 6),
    ("Prediction Markets", "prediction market", 10),
    ("Prediction Markets", "event contract", 5),
    # 2. Stablecoins, Payment Rails & Compliance
    ("Stablecoins & Rails", "stablecoin", 10),
    ("Stablecoins & Rails", "usdc", 7),
    ("Stablecoins & Rails", "usdt", 8),
    ("Stablecoins & Rails", "mica", 5),
    ("Stablecoins & Rails", "chainalysis", 3),
    ("Stablecoins & Rails", "travel rule", 2),
    # 3. AI, Security & Fraud/Integrity
    ("AI Security & Fraud", "aml", 4),
    ("AI Security & Fraud", "kyc", 5),
    ("AI Security & Fraud", "fraud", 6),
    ("AI Security & Fraud", "deepfake", 2),
    ("AI Security & Fraud", "geocomply", 2),
]

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE


def parse_post(src_name, topic_tag, post):
    link = post.get("link") or ""
    title_raw = (post.get("title") or {}).get("rendered", "")
    title = strip_html(title_raw)
    if not title or len(title) < 12 or not link:
        return None
    pub = str(post.get("date_gmt") or post.get("date") or "")
    if not pub:
        return None
    if not pub.endswith("Z"):
        pub = pub[:19] + "Z"
    pub_day = pub[:10]
    if not ("2025-12-22" <= pub_day <= "2026-12-22"):
        return None

    content_html = (post.get("content") or {}).get("rendered", "")
    excerpt_html = (post.get("excerpt") or {}).get("rendered", "")
    excerpt = strip_html(excerpt_html)[:260].strip()
    paras = extract_paragraphs(content_html)
    if not paras:
        if len(excerpt) >= 40:
            paras = [excerpt]
        else:
            return None
    body_text = " ".join(paras)
    if FORBIDDEN_AI_RE.search(f"{title} {excerpt} {body_text}"):
        return None

    img = extract_image(post)
    if not img:
        return None

    year = pub[:4] or "2026"
    slug = slugify(title, year)
    if not slug:
        return None

    cat, base_topics = categorize(title, excerpt, body_text)
    if topic_tag == "Prediction Markets":
        cat = "sportsbook" if cat == "crypto-casinos" else cat
        topics = list(dict.fromkeys(["Prediction Markets", "Event Contracts"] + base_topics))[:4]
    elif topic_tag == "Stablecoins & Rails":
        cat = "payments"
        topics = list(dict.fromkeys(["Stablecoins", "Payment Rails", "Compliance"] + base_topics))[:4]
    else:
        cat = "regulation" if cat == "crypto-casinos" else cat
        topics = list(dict.fromkeys(["AI Security", "Fraud Detection", "Integrity"] + base_topics))[:4]

    return {
        "id": f"igw1y-{slug[:24]}",
        "slug": slug,
        "title": title,
        "primaryCategory": cat,
        "topics": topics,
        "publishedAt": pub,
        "modifiedAt": pub,
        "excerpt": excerpt or paras[0][:240],
        "lede": paras[0][:240],
        "body": paras,
        "sourceName": src_name,
        "sourceUrl": link,
        "company": src_name,
        "imageUrl": img,
        "thumbnailUrl": img,
        "isArchive": True,
        "isSyndicated": True,
        "verticalExpansion": topic_tag,
    }


def fetch_search_page(src_name, base_url, topic_tag, query, page):
    url = (
        f"{base_url}?search={urllib.parse.quote(query)}"
        f"&after={AFTER_ISO}&before={BEFORE_ISO}"
        f"&per_page=100&page={page}&_embed=1"
    )
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, context=ctx, timeout=18) as r:
            posts = json.loads(r.read().decode("utf-8", errors="ignore"))
            if not isinstance(posts, list):
                return []
            out = []
            for p in posts:
                item = parse_post(src_name, topic_tag, p)
                if item:
                    out.append(item)
            return out
    except Exception:
        return []


def main():
    t0 = time.time()
    seen_slugs = set()
    seen_urls = set()
    seen_titles = set()

    existing_files = [os.path.join(DATA_DIR, "articles_master.json")] + sorted(
        glob.glob(os.path.join(DATA_DIR, "articles_archive_*.json"))
    )
    for fp in existing_files:
        if os.path.abspath(fp) == os.path.abspath(OUT_FILE) or not os.path.exists(fp):
            continue
        with open(fp, "r", encoding="utf-8") as f:
            for a in json.load(f):
                if a.get("slug"):
                    seen_slugs.add(a["slug"])
                if a.get("sourceUrl"):
                    seen_urls.add(a["sourceUrl"])
                if a.get("title"):
                    seen_titles.add(a["title"].strip().lower())

    print(f"Existing unique corpus: {len(seen_slugs):,} slugs | Starting 1-year 3-vertical backfill...")

    tasks = []
    for topic_tag, query, max_pages in SEARCH_PLAN:
        for src_name, base_url in SOURCES:
            # Skip mismatched source/query combos to keep high relevance & speed
            if src_name == "CDC Gaming" and query in ("usdc", "usdt", "chainalysis", "travel rule"):
                continue
            for page in range(1, max_pages + 1):
                tasks.append((src_name, base_url, topic_tag, query, page))

    print(f"Total API page tasks: {len(tasks)}")
    collected = []
    by_topic = {"Prediction Markets": 0, "Stablecoins & Rails": 0, "AI Security & Fraud": 0}
    by_month = {}

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        futs = [ex.submit(fetch_search_page, *t) for t in tasks]
        done = 0
        for fut in concurrent.futures.as_completed(futs):
            done += 1
            batch = fut.result()
            for item in batch:
                tk = item["title"].strip().lower()
                if (
                    item["slug"] in seen_slugs
                    or item["sourceUrl"] in seen_urls
                    or tk in seen_titles
                ):
                    continue
                seen_slugs.add(item["slug"])
                seen_urls.add(item["sourceUrl"])
                seen_titles.add(tk)
                collected.append(item)
                by_topic[item["verticalExpansion"]] += 1
                ym = item["publishedAt"][:7]
                by_month[ym] = by_month.get(ym, 0) + 1
            if done % 30 == 0 or done == len(tasks):
                print(f"  Progress: {done}/{len(tasks)} tasks | New unique collected: {len(collected):,} ({by_topic})")

    collected.sort(key=lambda x: x["publishedAt"], reverse=True)
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(collected, f, ensure_ascii=False)

    print(f"\nSUCCESS in {time.time()-t0:.1f}s: Saved {len(collected):,} new unique articles to {OUT_FILE}")
    print("By vertical:", by_topic)
    print("By month:", dict(sorted(by_month.items())))


if __name__ == "__main__":
    main()
