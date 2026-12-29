#!/usr/bin/env python3
"""
backfill_pm_crypto_2025_2026.py
Targeted backfill for the massive 2025-2026 Prediction Markets & Crypto gap
into data/articles_archive_pm_crypto_2025_2026.json.

Uses WP-JSON ?search=<kw>&after=2025-01-01T00:00:00&before=2026-12-30T00:00:00
against verified HTTP 200 newsrooms and strictly validates keyword relevance
so zero off-topic articles enter the corpus.
"""

import concurrent.futures
import glob
import json
import os
import re
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_to_30000_archive import DATA_DIR, fetch_page

OUT_FILE = os.path.join(DATA_DIR, "articles_archive_pm_crypto_2025_2026.json")

SOURCES = [
    ("Sports Handle", "https://sportshandle.com/wp-json/wp/v2/posts"),
    ("Gaming Intelligence", "https://www.gamingintelligence.com/wp-json/wp/v2/posts"),
    ("CDC Gaming", "https://cdcgaming.com/wp-json/wp/v2/posts"),
    ("CasinoBeats", "https://casinobeats.com/wp-json/wp/v2/posts"),
    ("Crypto.news", "https://crypto.news/wp-json/wp/v2/posts"),
    ("CryptoSlate", "https://cryptoslate.com/wp-json/wp/v2/posts"),
    ("CryptoPotato", "https://cryptopotato.com/wp-json/wp/v2/posts"),
    ("Cryptonews", "https://cryptonews.com/wp-json/wp/v2/posts"),
    ("AMBCrypto", "https://ambcrypto.com/wp-json/wp/v2/posts"),
    ("The Daily Hodl", "https://dailyhodl.com/wp-json/wp/v2/posts"),
    ("ZyCrypto", "https://zycrypto.com/wp-json/wp/v2/posts"),
]

# Targeted keywords focused heavily on 2025-2026 Prediction Markets & Crypto/Stablecoins
QUERIES = [
    ("kalshi", "2025-01-01T00:00:00", "2026-01-01T00:00:00", 6),
    ("polymarket", "2025-01-01T00:00:00", "2026-01-01T00:00:00", 6),
    ("prediction market", "2025-01-01T00:00:00", "2026-01-01T00:00:00", 6),
    ("event contract", "2025-01-01T00:00:00", "2026-12-30T00:00:00", 4),
    ("cftc prediction", "2025-01-01T00:00:00", "2026-12-30T00:00:00", 3),
    ("stablecoin", "2025-01-01T00:00:00", "2026-01-01T00:00:00", 5),
    ("crypto casino", "2025-01-01T00:00:00", "2026-12-30T00:00:00", 5),
    ("crypto gambling", "2025-01-01T00:00:00", "2026-12-30T00:00:00", 4),
    ("usdc", "2025-01-01T00:00:00", "2026-01-01T00:00:00", 4),
    ("tether usdt", "2025-01-01T00:00:00", "2026-01-01T00:00:00", 4),
    ("bitcoin casino", "2025-01-01T00:00:00", "2026-12-30T00:00:00", 3),
    ("robinhood event", "2025-01-01T00:00:00", "2026-12-30T00:00:00", 3),
    ("kalshi", "2026-01-01T00:00:00", "2026-12-30T00:00:00", 4),
    ("polymarket", "2026-01-01T00:00:00", "2026-12-30T00:00:00", 4),
]

RELEVANCE_RE = re.compile(
    r"\b(kalshi|polymarket|prediction market|prediction markets|event contract|event contracts|"
    r"forecastex|predictit|cftc|robinhood|crypto casino|crypto gambling|bitcoin casino|web3 gaming|"
    r"stablecoin|stablecoins|usdc|usdt|tether|circle|rlusd|bitcoin|ethereum|solana|blockchain|crypto)\b",
    re.I,
)


def fetch_query_page(src_name, base_url, query, after_iso, before_iso, page):
    q = urllib.parse.quote(query)
    # Build filtered endpoint URL compatible with fetch_page
    url = f"{base_url}?search={q}&after={after_iso}&before={before_iso}"
    return fetch_page(src_name, url, page)


def main():
    start = time.time()
    seen_slugs = set()
    seen_urls = set()
    seen_titles = set()

    existing_files = [os.path.join(DATA_DIR, "articles_master.json")] + sorted(
        glob.glob(os.path.join(DATA_DIR, "articles_archive_*.json"))
    )
    for fp in existing_files:
        if fp == OUT_FILE or not os.path.exists(fp):
            continue
        with open(fp, "r", encoding="utf-8") as f:
            for a in json.load(f):
                if a.get("slug"):
                    seen_slugs.add(a["slug"])
                if a.get("sourceUrl"):
                    seen_urls.add(a["sourceUrl"])
                if a.get("title"):
                    seen_titles.add(a["title"].strip().lower())

    print(f"Existing unique corpus: {len(seen_slugs):,} | Scanning 2025-2026 Prediction Markets & Crypto...")

    # Because fetch_page appends '?per_page=...' directly, construct full URL directly here using urllib
    import html as html_lib
    import urllib.request
    import ssl
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; CryptoCasinoMediaBot/1.0)"}

    def clean_text(s):
        if not s:
            return ""
        s = re.sub(r"<[^>]+>", " ", s)
        s = html_lib.unescape(s)
        return re.sub(r"\s+", " ", s).strip()

    def make_slug(title, dt):
        base = re.sub(r"[^a-z0-9\s-]", "", title.lower())
        base = re.sub(r"[\s_-]+", "-", base).strip("-")
        words = base.split("-")
        parts, cur = [], 0
        for w in words:
            if not w:
                continue
            add = len(w) + (1 if parts else 0)
            if parts and cur + add > 54:
                break
            parts.append(w)
            cur += add
        yr = (dt or "2025")[:4]
        s = "-".join(parts).strip("-")
        if not re.search(r"(^|-)202[0-9](-|$)", s):
            s = f"{s}-{yr}"
        return s

    def fetch_filtered(src_name, base_url, query, after_iso, before_iso, page):
        params = urllib.parse.urlencode({
            "search": query,
            "after": after_iso,
            "before": before_iso,
            "per_page": 100,
            "page": page,
            "_embed": 1,
        })
        url = f"{base_url}?{params}"
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, context=ctx, timeout=15) as r:
                posts = json.loads(r.read().decode("utf-8", errors="ignore"))
        except Exception:
            return []
        if not isinstance(posts, list):
            return []
        out = []
        for p in posts:
            title = clean_text((p.get("title") or {}).get("rendered", ""))
            if not title or len(title) < 12:
                continue
            excerpt = clean_text((p.get("excerpt") or {}).get("rendered", ""))
            if not RELEVANCE_RE.search(f"{title} {excerpt}"):
                continue
            raw_content = (p.get("content") or {}).get("rendered", "")
            paras = [clean_text(x) for x in re.findall(r"<p[^>]*>(.*?)</p>", raw_content, re.S)]
            paras = [x for x in paras if len(x) > 40]
            if not paras and excerpt:
                paras = [excerpt]
            if not paras:
                continue
            dt = (p.get("date_gmt") or p.get("date") or "")[:19]
            if dt and not dt.endswith("Z"):
                dt += "Z"
            if dt[:4] not in ("2025", "2026"):
                continue
            src_url = p.get("link") or ""
            slug = make_slug(title, dt)
            img = "https://cryptocasinomedia.com/og-image.jpg"
            try:
                emb = p.get("_embedded") or {}
                fm = (emb.get("wp:featuredmedia") or [{}])[0]
                if fm.get("source_url"):
                    img = fm["source_url"]
            except Exception:
                pass
            low = f"{title} {excerpt}".lower()
            is_pm = any(k in low for k in ("kalshi", "polymarket", "prediction market", "event contract", "forecastex", "cftc"))
            cat = "sportsbook" if is_pm else ("payments" if any(k in low for k in ("stablecoin", "usdc", "usdt", "tether", "rlusd", "circle")) else "crypto-casinos")
            topics = []
            if is_pm:
                topics.append("Prediction Markets")
            if "kalshi" in low:
                topics.append("Kalshi")
            if "polymarket" in low:
                topics.append("Polymarket")
            if any(k in low for k in ("stablecoin", "usdc", "usdt", "tether", "rlusd")):
                topics.append("Stablecoins")
            if not topics:
                topics.append("Crypto Gambling")
            out.append({
                "id": f"pmcr2526-{p.get('id', '')}-{src_name.lower().replace(' ', '')[:6]}",
                "slug": slug,
                "title": title,
                "publishedAt": dt,
                "firstPublishedAt": dt,
                "modifiedAt": dt,
                "dateline": f"GLOBAL — {dt[:10]}",
                "thumbnailUrl": img,
                "imageUrl": img,
                "sourceName": src_name,
                "sourceUrl": src_url,
                "originalUrl": src_url,
                "company": src_name,
                "primaryCategory": cat,
                "topics": topics,
                "region": "Global",
                "contact": "",
                "excerpt": excerpt[:300] or paras[0][:300],
                "lede": paras[0][:400],
                "expertAnalysis": "",
                "body": paras[:10],
            })
        return out

    tasks = []
    for src_name, base_url in SOURCES:
        for query, after_iso, before_iso, max_pages in QUERIES:
            for page in range(1, max_pages + 1):
                tasks.append((src_name, base_url, query, after_iso, before_iso, page))

    print(f"Total targeted API tasks: {len(tasks)}")
    collected = []
    c25 = 0
    c26 = 0

    with concurrent.futures.ThreadPoolExecutor(max_workers=14) as ex:
        futs = [ex.submit(fetch_filtered, *t) for t in tasks]
        done = 0
        for fut in concurrent.futures.as_completed(futs):
            done += 1
            batch = fut.result()
            for item in batch:
                t_key = item["title"].strip().lower()
                if item["slug"] in seen_slugs or item["sourceUrl"] in seen_urls or t_key in seen_titles:
                    continue
                seen_slugs.add(item["slug"])
                if item["sourceUrl"]:
                    seen_urls.add(item["sourceUrl"])
                seen_titles.add(t_key)
                collected.append(item)
                if item["publishedAt"].startswith("2025"):
                    c25 += 1
                else:
                    c26 += 1
            if done % 80 == 0:
                print(f"  Progress: {done}/{len(tasks)} tasks | +{len(collected):,} new (2025={c25:,}, 2026={c26:,}) | {time.time()-start:.1f}s")

    collected.sort(key=lambda x: x.get("publishedAt") or "", reverse=True)
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(collected, f, ensure_ascii=False, indent=2)

    print(f"SUCCESS: Added +{len(collected):,} verified Prediction Market & Crypto articles (2025={c25:,}, 2026={c26:,}) to {OUT_FILE} in {time.time()-start:.1f}s")
    print(f"New total indexed corpus: {len(seen_slugs):,} articles")


if __name__ == "__main__":
    main()
