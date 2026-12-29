#!/usr/bin/env python3
"""
generate_changes_feed.py
Builds a lightweight, agent-friendly change/diff feed so polling trading,
compliance, and research agents can fetch ONLY recent updates without
re-scanning the full 73,322+ article corpus:
  - index/data/changes.jsonl (one JSON object per event)
  - index/data/changes.json  (structured wrapper with corpus metadata)
"""

import datetime
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from sync_all_counts import compute_corpus_count

OUT_DIR = os.path.join(ROOT, "index/data")
OUT_JSONL = os.path.join(OUT_DIR, "changes.jsonl")
OUT_JSON = os.path.join(OUT_DIR, "changes.json")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    corpus_count = compute_corpus_count()
    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    master_path = os.path.join(ROOT, "data/articles_master.json")
    master = json.load(open(master_path, encoding="utf-8"))
    master_sorted = sorted(
        master,
        key=lambda a: a.get("modifiedAt") or a.get("firstPublishedAt") or a.get("publishedAt") or "",
        reverse=True,
    )

    events = []
    for a in master_sorted[:100]:
        slug = a.get("slug", "")
        if not slug:
            continue
        ts = a.get("modifiedAt") or a.get("firstPublishedAt") or a.get("publishedAt") or now_iso
        events.append({
            "event": "article_upsert",
            "timestamp": ts,
            "slug": slug,
            "title": a.get("title", ""),
            "category": a.get("primaryCategory", "press-releases"),
            "sourceName": a.get("sourceName") or a.get("company") or "CryptoCasinoMedia",
            "region": a.get("region") or "Global",
            "topics": (a.get("topics") or [])[:8],
            "htmlUrl": f"https://cryptocasinomedia.com/press-releases/{slug}/",
            "jsonUrl": f"https://cryptocasinomedia.com/press-releases/{slug}/data.json",
            "mdUrl": f"https://cryptocasinomedia.com/press-releases/{slug}/index.md",
        })

    # Prepend latest tracker refresh event
    trackers_path = os.path.join(ROOT, "index/trackers/data.json")
    if os.path.exists(trackers_path):
        td = json.load(open(trackers_path, encoding="utf-8"))
        for t in td.get("trackers", []):
            events.append({
                "event": "tracker_sync",
                "timestamp": now_iso,
                "slug": t.get("slug", ""),
                "title": t.get("title") or t.get("name") or t.get("slug", ""),
                "matchedReleases": t.get("matchedCount") or t.get("articleCount") or t.get("count"),
                "htmlUrl": f"https://cryptocasinomedia.com/trackers/{t.get('slug')}/",
                "jsonUrl": f"https://cryptocasinomedia.com/trackers/{t.get('slug')}/data.json",
                "mdUrl": f"https://cryptocasinomedia.com/trackers/{t.get('slug')}/index.md",
            })

    events.sort(key=lambda e: e.get("timestamp", ""), reverse=True)

    with open(OUT_JSONL, "w", encoding="utf-8") as f:
        for e in events:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")

    wrapper = {
        "publisher": "CryptoCasinoMedia",
        "feed": "changes-diff",
        "generatedAt": now_iso,
        "corpusCount": corpus_count,
        "eventCount": len(events),
        "jsonlUrl": "https://cryptocasinomedia.com/data/changes.jsonl",
        "mcpEndpoint": "https://cryptocasinomedia.com/api/mcp/",
        "events": events,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(wrapper, f, ensure_ascii=False, indent=2)

    print(f"SUCCESS: Generated {OUT_JSONL} & {OUT_JSON} ({len(events)} events, corpus {corpus_count:,}).")


if __name__ == "__main__":
    main()
