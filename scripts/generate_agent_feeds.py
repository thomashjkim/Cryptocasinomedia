#!/usr/bin/env python3
"""
Generates Agent-First bulk RAG & syndication feeds (0 HTML modified):
1. index/feed.json                — JSON Feed 1.1 (latest 100 articles)
2. index/data/latest.jsonl        — NDJSON/JSONL bulk RAG stream (latest 1,000 articles)
3. index/data/knowledge-graph.json — Unified Knowledge Graph (101 companies + 51 US states + 9 datasets + 17 guides)
"""

import datetime
import json
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
INDEX_DIR = os.path.join(PROJECT_ROOT, "index")
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
OUT_DATA_DIR = os.path.join(INDEX_DIR, "data")
sys.path.insert(0, SCRIPT_DIR)

from generate_datasets import BASE_URL, load_unique_articles, load_us_state_regs


def main():
    os.makedirs(OUT_DATA_DIR, exist_ok=True)
    updated_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    articles = load_unique_articles()
    articles.sort(key=lambda a: a.get("publishedAt") or "", reverse=True)
    state_regs = load_us_state_regs()

    # 1. JSON Feed 1.1 (index/feed.json — latest 100 articles)
    feed_items = []
    for a in articles[:100]:
        slug = a.get("slug") or ""
        if not slug:
            continue
        url = f"{BASE_URL}/press-releases/{slug}/"
        body_list = a.get("body") or []
        content_text = "\n\n".join(str(p).strip() for p in body_list if str(p).strip()) if isinstance(body_list, list) else str(body_list)
        item = {
            "id": a.get("id") or url,
            "url": url,
            "title": a.get("title") or slug,
            "summary": a.get("excerpt") or a.get("lede") or "",
            "content_text": content_text[:4000],
            "date_published": a.get("publishedAt") or updated_iso,
            "tags": [t for t in ([a.get("primaryCategory")] + list(a.get("topics") or [])) if t],
            "authors": [{"name": a.get("sourceName") or "CryptoCasinoMedia"}],
            "_ccm": {
                "json_url": f"{url}data.json",
                "markdown_url": f"{url}index.md",
                "category": a.get("primaryCategory") or "press-releases",
                "region": a.get("region") or "Global",
            },
        }
        img = a.get("imageUrl") or a.get("thumbnailUrl")
        if img:
            item["image"] = img
        feed_items.append(item)

    json_feed = {
        "version": "https://jsonfeed.org/version/1.1",
        "title": "CryptoCasinoMedia — B2B Crypto Casino & iGaming Wire",
        "home_page_url": f"{BASE_URL}/",
        "feed_url": f"{BASE_URL}/feed.json",
        "description": f"Machine-readable JSON Feed 1.1 of the latest B2B crypto casino, sportsbook, payments, sweepstakes, and regulatory intelligence ({len(articles):,} total indexed articles).",
        "language": "en-US",
        "authors": [{"name": "CryptoCasinoMedia", "url": f"{BASE_URL}/"}],
        "items": feed_items,
    }
    with open(os.path.join(INDEX_DIR, "feed.json"), "w", encoding="utf-8") as f:
        json.dump(json_feed, f, indent=2, ensure_ascii=False)

    # 2. NDJSON / JSONL Bulk RAG Stream (index/data/latest.jsonl — latest 1,000 articles)
    jsonl_path = os.path.join(OUT_DATA_DIR, "latest.jsonl")
    jsonl_count = 0
    with open(jsonl_path, "w", encoding="utf-8") as f:
        for a in articles[:1000]:
            slug = a.get("slug") or ""
            if not slug:
                continue
            url = f"{BASE_URL}/press-releases/{slug}/"
            body_list = a.get("body") or []
            body_text = "\n\n".join(str(p).strip() for p in body_list if str(p).strip()) if isinstance(body_list, list) else str(body_list)
            rec = {
                "id": a.get("id") or slug,
                "slug": slug,
                "title": a.get("title") or "",
                "publishedAt": a.get("publishedAt") or "",
                "category": a.get("primaryCategory") or "press-releases",
                "topics": a.get("topics") or [],
                "region": a.get("region") or "Global",
                "sourceName": a.get("sourceName") or "CryptoCasinoMedia",
                "excerpt": a.get("excerpt") or a.get("lede") or "",
                "text": body_text[:3000],
                "url": url,
                "jsonUrl": f"{url}data.json",
                "mdUrl": f"{url}index.md",
            }
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            jsonl_count += 1

    # 3. Unified Knowledge Graph (index/data/knowledge-graph.json)
    comp_idx_path = os.path.join(DATA_DIR, "company_entities_index.json")
    companies = []
    if os.path.exists(comp_idx_path):
        companies = json.load(open(comp_idx_path, "r", encoding="utf-8")).get("entities", [])

    datasets_list = [
        {"slug": "igaming-market-trends", "title": "Monthly iGaming & Crypto Market Trends", "url": f"{BASE_URL}/datasets/igaming-market-trends/", "jsonUrl": f"{BASE_URL}/datasets/igaming-market-trends/data.json", "csvUrl": f"{BASE_URL}/datasets/igaming-market-trends/data.csv"},
        {"slug": "us-global-regulation", "title": "US 51-State & Global Regulatory Index", "url": f"{BASE_URL}/datasets/us-global-regulation/", "jsonUrl": f"{BASE_URL}/datasets/us-global-regulation/data.json", "csvUrl": f"{BASE_URL}/datasets/us-global-regulation/data.csv"},
        {"slug": "crypto-payment-rails", "title": "Crypto Payment Rails & Stablecoin Adoption", "url": f"{BASE_URL}/datasets/crypto-payment-rails/", "jsonUrl": f"{BASE_URL}/datasets/crypto-payment-rails/data.json", "csvUrl": f"{BASE_URL}/datasets/crypto-payment-rails/data.csv"},
        {"slug": "operator-momentum", "title": "Operator & Supplier Coverage Momentum", "url": f"{BASE_URL}/datasets/operator-momentum/", "jsonUrl": f"{BASE_URL}/datasets/operator-momentum/data.json", "csvUrl": f"{BASE_URL}/datasets/operator-momentum/data.csv"},
        {"slug": "sweepstakes-casinos", "title": "US 51-State Sweepstakes Casino Legal Matrix", "url": f"{BASE_URL}/datasets/sweepstakes-casinos/", "jsonUrl": f"{BASE_URL}/datasets/sweepstakes-casinos/data.json", "csvUrl": f"{BASE_URL}/datasets/sweepstakes-casinos/data.csv"},
        {"slug": "prediction-markets", "title": "Prediction Markets & Event Contracts Index", "url": f"{BASE_URL}/datasets/prediction-markets/", "jsonUrl": f"{BASE_URL}/datasets/prediction-markets/data.json", "csvUrl": f"{BASE_URL}/datasets/prediction-markets/data.csv"},
        {"slug": "global-licensing-index", "title": "Global Crypto & iGaming Licensing Index", "url": f"{BASE_URL}/datasets/global-licensing-index/", "jsonUrl": f"{BASE_URL}/datasets/global-licensing-index/data.json", "csvUrl": f"{BASE_URL}/datasets/global-licensing-index/data.csv"},
        {"slug": "igaming-ma-funding", "title": "iGaming & Crypto Casino M&A & Funding Index", "url": f"{BASE_URL}/datasets/igaming-ma-funding/", "jsonUrl": f"{BASE_URL}/datasets/igaming-ma-funding/data.json", "csvUrl": f"{BASE_URL}/datasets/igaming-ma-funding/data.csv"},
    ]

    guides_list = []
    guides_root = os.path.join(INDEX_DIR, "guides")
    if os.path.isdir(guides_root):
        for gslug in sorted(os.listdir(guides_root)):
            gjson = os.path.join(guides_root, gslug, "data.json")
            if os.path.exists(gjson):
                try:
                    gd = json.load(open(gjson, "r", encoding="utf-8"))
                    guides_list.append({
                        "slug": gslug,
                        "title": gd.get("title") or gslug,
                        "description": gd.get("description") or "",
                        "url": f"{BASE_URL}/guides/{gslug}/",
                        "jsonUrl": f"{BASE_URL}/guides/{gslug}/data.json",
                        "mdUrl": f"{BASE_URL}/guides/{gslug}/index.md",
                    })
                except Exception:
                    pass

    us_states = []
    for k, v in sorted(state_regs.items()):
        us_states.append({
            "slug": k,
            "state": v.get("state") or k.replace("-", " ").title(),
            "code": v.get("code") or "",
            "onlineCasino": v.get("online_casino") or "",
            "sportsBetting": v.get("sports_betting") or "",
            "sweepstakes": v.get("sweepstakes") or "",
            "url": f"{BASE_URL}/local/{k}/",
            "jsonUrl": f"{BASE_URL}/local/{k}/data.json",
        })

    kg = {
        "name": "CryptoCasinoMedia Unified Knowledge Graph",
        "url": f"{BASE_URL}/data/knowledge-graph.json",
        "updatedAt": updated_iso,
        "corpusStats": {
            "totalIndexedArticles": len(articles),
            "trackedEntities": len(companies),
            "usJurisdictions": len(us_states),
            "benchmarkDatasets": len(datasets_list),
            "evergreenGuides": len(guides_list),
        },
        "endpoints": {
            "jsonFeed": f"{BASE_URL}/feed.json",
            "latestJsonl": f"{BASE_URL}/data/latest.jsonl",
            "mcp": f"{BASE_URL}/api/mcp/",
            "restApi": f"{BASE_URL}/api/v1/",
            "compareApi": f"{BASE_URL}/api/v1/compare/?a=kalshi&b=polymarket",
            "nlwebAsk": f"{BASE_URL}/api/ask/?query=Kalshi+vs+Polymarket",
        },
        "entities": [
            {
                "slug": c["slug"],
                "name": c["name"],
                "role": c["role"],
                "mentionCount": c["mentionCount"],
                "corpusSharePct": c["corpusSharePct"],
                "primaryCategory": c["primaryCategory"],
                "officialUrl": c.get("officialUrl"),
                "sameAs": c.get("sameAs") or [],
                "url": c["hubUrl"],
                "jsonUrl": c["hubJsonUrl"],
            }
            for c in companies
        ],
        "datasets": datasets_list,
        "guides": guides_list,
        "usStates": us_states,
    }
    kg_path = os.path.join(OUT_DATA_DIR, "knowledge-graph.json")
    with open(kg_path, "w", encoding="utf-8") as f:
        json.dump(kg, f, indent=2, ensure_ascii=False)

    print(
        f"SUCCESS: Generated /feed.json ({len(feed_items)} items), /data/latest.jsonl ({jsonl_count} lines), "
        f"/data/knowledge-graph.json ({len(companies)} entities, {len(us_states)} states, {len(datasets_list)} datasets, {len(guides_list)} guides)"
    )


if __name__ == "__main__":
    main()
