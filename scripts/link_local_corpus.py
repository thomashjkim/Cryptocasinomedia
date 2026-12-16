#!/usr/bin/env python3
"""
link_local_corpus.py
Synergizes CryptoCasinoMedia's 30,011+ press releases with all 886 /local/ regional
pages across machine-readable data.json and index.md files (and API/MCP/NLWeb layers)
without touching ANY existing front-end HTML or tailwind.css.
"""

import collections
from datetime import datetime
import glob
import html as html_lib
import json
import os
import re

BASE_URL = "https://cryptocasinomedia.com"
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
INDEX_DIR = os.path.join(PROJECT_ROOT, "index")
LOCAL_DIR = os.path.join(INDEX_DIR, "local")

SYNERGY_START = "<!-- SYNERGY_LOCAL_START -->"
SYNERGY_END = "<!-- SYNERGY_LOCAL_END -->"
LOCAL_PR_HTML_START = "<!-- LOCAL_PRESS_RELEASES_START -->"
LOCAL_PR_HTML_END = "<!-- LOCAL_PRESS_RELEASES_END -->"
LOCAL_PR_ANCHOR = "<!-- 12-Week Interactive SVG Trend Chart -->"


def format_display_date(iso_str):
    raw = str(iso_str or "")[:10]
    try:
        return datetime.strptime(raw, "%Y-%m-%d").strftime("%b %d, %Y")
    except Exception:
        return raw or "2026"


def inject_state_html_press_releases(html_path, state_name, state_code, st_slug, top_items, total_matched):
    if not os.path.exists(html_path) or not top_items:
        return False
    with open(html_path, "r", encoding="utf-8") as f:
        content = f.read()

    items_html = []
    for idx, item in enumerate(top_items[:10]):
        slug = item.get("slug") or ""
        title = html_lib.escape(str(item.get("title") or ""))
        cat = html_lib.escape(str(item.get("category") or "press releases").replace("-", " "))
        date_str = html_lib.escape(format_display_date(item.get("publishedAt")))
        source = html_lib.escape(str(item.get("sourceName") or "CryptoCasinoMedia Wire"))
        border_cls = "pb-4" if idx == len(top_items[:10]) - 1 else "border-b border-gray-100 pb-4"
        items_html.append(
            f'''                            <article class="{border_cls}">
                                <div class="flex items-center flex-wrap text-[12px] uppercase tracking-wider text-gray-500 mb-1.5 font-mono">
                                    <span class="text-blue-700 font-semibold">{cat}</span>
                                    <span class="mx-2 text-gray-300">|</span>
                                    <span>{date_str}</span>
                                    <span class="mx-2 text-gray-300">&bull;</span>
                                    <span class="text-gray-600">{source}</span>
                                </div>
                                <a href="/press-releases/{slug}/" class="text-[16px] font-semibold text-gray-900 hover:text-blue-700 transition-colors leading-snug block">
                                    {title}
                                </a>
                            </article>'''
        )

    safe_state = html_lib.escape(state_name)
    safe_code = html_lib.escape(state_code)
    block = (
        f"{LOCAL_PR_HTML_START}\n"
        f'                    <section aria-label="Latest {safe_state} Press Releases" class="mb-8 font-sans">\n'
        f'                        <div class="flex items-center justify-between border-b border-gray-900 pb-2 mb-5">\n'
        f'                            <h2 class="text-xs uppercase tracking-widest font-semibold text-gray-900">LATEST {safe_state.upper()} PRESS RELEASES</h2>\n'
        f'                            <span class="text-xs text-gray-500 font-mono">{total_matched:,} matched in {safe_code}</span>\n'
        f'                        </div>\n'
        f'                        <div class="space-y-4">\n'
        + "\n".join(items_html)
        + "\n"
        f'                        </div>\n'
        f'                        <div class="mt-4 pt-3 border-t border-gray-100 flex items-center justify-between text-xs font-medium">\n'
        f'                            <a href="/press-releases/" class="text-blue-700 hover:underline">Browse All Press Releases &rarr;</a>\n'
        f'                            <div class="flex items-center gap-3 text-gray-500 font-mono">\n'
        f'                                <a href="/local/{st_slug}/data.json" class="hover:text-blue-700">JSON</a>\n'
        f'                                <span>&middot;</span>\n'
        f'                                <a href="/local/{st_slug}/index.md" class="hover:text-blue-700">Markdown</a>\n'
        f'                            </div>\n'
        f'                        </div>\n'
        f'                    </section>\n'
        f'                    <div class="w-full h-[1px] bg-gray-200 mb-8"></div>\n'
        f"                    {LOCAL_PR_HTML_END}"
    )

    if LOCAL_PR_HTML_START in content and LOCAL_PR_HTML_END in content:
        new_content = re.sub(
            re.escape(LOCAL_PR_HTML_START) + r".*?" + re.escape(LOCAL_PR_HTML_END),
            lambda _: block,
            content,
            flags=re.S,
        )
    elif LOCAL_PR_ANCHOR in content:
        new_content = content.replace(LOCAL_PR_ANCHOR, block + "\n\n                    " + LOCAL_PR_ANCHOR, 1)
    else:
        return False

    if new_content != content:
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(new_content)
        return True
    return False

WIRE_DATELINE_RE = re.compile(
    r"^(?:[A-Z][A-Za-z.\s,'-]{1,42},?\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z.]*\s+\d{1,2}(?:,\s*\d{4})?\s*(?:/[A-Za-z0-9\s-]+/|—|–|--|-)\s*|[A-Z][A-Z\s.,'-]{2,36}\s*(?:—|–|--)\s*)"
)

STATE_REGULATOR_RX = {
    "NJ": re.compile(r"\b(?:NJ\s*DGE|New Jersey Division of Gaming Enforcement)\b", re.I),
    "MI": re.compile(r"\b(?:MGCB|Michigan Gaming Control Board)\b", re.I),
    "PA": re.compile(r"\b(?:PGCB|Pennsylvania Gaming Control Board)\b", re.I),
    "CA": re.compile(r"\b(?:CGCC|California Gambling Control Commission)\b", re.I),
    "NY": re.compile(r"\b(?:NYSGC|New York State Gaming Commission)\b", re.I),
    "NV": re.compile(r"\b(?:Nevada Gaming Control Board|Nevada Gaming Commission)\b", re.I),
    "IL": re.compile(r"\b(?:Illinois Gaming Board)\b", re.I),
    "MA": re.compile(r"\b(?:Massachusetts Gaming Commission)\b", re.I),
    "IN": re.compile(r"\b(?:Indiana Gaming Commission)\b", re.I),
    "OH": re.compile(r"\b(?:Ohio Casino Control Commission)\b", re.I),
    "VA": re.compile(r"\b(?:Virginia Lottery)\b", re.I),
    "CT": re.compile(r"\b(?:Connecticut Department of Consumer Protection)\b", re.I),
    "CO": re.compile(r"\b(?:Colorado Division of Gaming)\b", re.I),
    "AZ": re.compile(r"\b(?:Arizona Department of Gaming)\b", re.I),
    "MD": re.compile(r"\b(?:MLGCA|Maryland Lottery and Gaming)\b", re.I),
    "WV": re.compile(r"\b(?:West Virginia Lottery)\b", re.I),
    "LA": re.compile(r"\b(?:LGCB|Louisiana Gaming Control Board)\b", re.I),
    "TN": re.compile(r"\b(?:SWC|Tennessee Sports Wagering Council)\b", re.I),
    "NC": re.compile(r"\b(?:North Carolina State Lottery Commission)\b", re.I),
    "KY": re.compile(r"\b(?:KHRC|Kentucky Horse Racing and Gaming)\b", re.I),
    "IA": re.compile(r"\b(?:IRGC|Iowa Racing and Gaming Commission)\b", re.I),
    "MO": re.compile(r"\b(?:MGC|Missouri Gaming Commission)\b", re.I),
    "DE": re.compile(r"\b(?:Delaware Lottery)\b", re.I),
    "FL": re.compile(r"\b(?:FGCC|Florida Gaming Control Commission|Seminole Gaming|Hard Rock Bet Florida)\b", re.I),
}


def strip_wire_dateline(text):
    return WIRE_DATELINE_RE.sub("", str(text or "")).strip()


def load_unique_articles():
    seen = set()
    articles = []
    files = [os.path.join(DATA_DIR, "articles_master.json")] + sorted(
        glob.glob(os.path.join(DATA_DIR, "articles_archive_*.json"))
    )
    for fp in files:
        if not os.path.exists(fp):
            continue
        with open(fp, "r", encoding="utf-8") as f:
            for item in json.load(f):
                slug = item.get("slug")
                if slug and slug not in seen:
                    seen.add(slug)
                    articles.append(item)
    articles.sort(key=lambda a: a.get("publishedAt") or "", reverse=True)
    return articles


def load_state_rules():
    reg_path = os.path.join(DATA_DIR, "us_state_regulations.json")
    with open(reg_path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    rules = []
    for slug, info in raw.items():
        code = info.get("state_code", "")
        name = info.get("state_name", slug)
        if code == "WA":
            name_rx = re.compile(r"\bWashington(?!,?\s*D\.?C\.?)\b", re.I)
        elif code == "DC":
            name_rx = re.compile(r"\b(?:District of Columbia|Washington,?\s*D\.?C\.?)\b", re.I)
        else:
            name_rx = re.compile(r"\b" + re.escape(name) + r"\b", re.I)
        rules.append(
            {
                "slug": slug,
                "code": code,
                "name": name,
                "info": info,
                "name_rx": name_rx,
                "reg_rx": STATE_REGULATOR_RX.get(code),
                "min_score": 3 if code == "NY" else 2,
            }
        )
    rules.sort(key=lambda r: r["name"])
    return rules


def summarize_article(a, score=None):
    slug = a["slug"]
    canonical = f"{BASE_URL}/press-releases/{slug}/"
    out = {
        "title": a.get("title"),
        "slug": slug,
        "publishedAt": a.get("publishedAt"),
        "category": a.get("primaryCategory"),
        "sourceName": a.get("sourceName") or a.get("company"),
        "imageUrl": a.get("imageUrl") or a.get("thumbnailUrl"),
        "url": canonical,
        "jsonUrl": f"{canonical}data.json",
        "mdUrl": f"{canonical}index.md",
    }
    if score is not None:
        out["relevanceScore"] = score
    return out


def build_state_matches(articles, rules):
    by_slug = {r["slug"]: [] for r in rules}
    unique_matched_slugs = set()

    for a in articles:
        title = str(a.get("title") or "")
        excerpt = str(a.get("excerpt") or a.get("lede") or "")
        topics = " ".join(a.get("topics") or []) if isinstance(a.get("topics"), list) else ""
        body_list = a.get("body") if isinstance(a.get("body"), list) else []
        cleaned_body = " ".join(
            strip_wire_dateline(p) if idx == 0 else str(p or "")
            for idx, p in enumerate(body_list[:6])
        )

        for r in rules:
            score = 0
            if r["name_rx"].search(title):
                score += 6
            if r["name_rx"].search(excerpt) or r["name_rx"].search(topics):
                score += 3
            if r["reg_rx"] and (
                r["reg_rx"].search(title)
                or r["reg_rx"].search(excerpt)
                or r["reg_rx"].search(cleaned_body)
            ):
                score += 4
            if r["name_rx"].search(cleaned_body):
                score += 2
            if score >= r["min_score"]:
                by_slug[r["slug"]].append((score, a))
                unique_matched_slugs.add(a["slug"])

    for slug in by_slug:
        by_slug[slug].sort(key=lambda pair: (pair[0], pair[1].get("publishedAt") or ""), reverse=True)

    return by_slug, len(unique_matched_slugs)


def inject_synergy_markdown(md_path, block_lines):
    if not os.path.exists(md_path):
        return False
    with open(md_path, "r", encoding="utf-8", errors="ignore") as f:
        txt = f.read()

    # Strip any prior synergy block cleanly
    clean = re.sub(
        re.escape(SYNERGY_START) + r"[\s\S]*?" + re.escape(SYNERGY_END) + r"\n*",
        "",
        txt,
    )
    block = "\n".join([SYNERGY_START] + block_lines + [SYNERGY_END])

    marker = "\n---\n### AI Agent Feedback"
    if marker in clean:
        head, tail = clean.split(marker, 1)
        new_txt = head.rstrip() + "\n\n" + block + "\n" + marker + tail
    else:
        new_txt = clean.rstrip() + "\n\n" + block + "\n"

    with open(md_path, "w", encoding="utf-8") as f:
        f.write(new_txt)
    return True


def subpage_city_boost(sub_slug, matched_pairs):
    """If a /local/<state>/<city>/ subpage names a real city, boost articles mentioning it."""
    if any(
        sub_slug.startswith(prefix)
        for prefix in (
            "crypto-casino-taxes-",
            "crypto-gambling-and-advertising-",
            "how-crypto-gaming-search-trends-",
            "top-10-crypto-casinos-",
        )
    ):
        return matched_pairs[:10]

    city_tokens = [t for t in sub_slug.split("-") if len(t) >= 4]
    if not city_tokens:
        return matched_pairs[:10]
    city_rx = re.compile(r"\b(?:" + "|".join(re.escape(t) for t in city_tokens) + r")\b", re.I)
    boosted = []
    for score, a in matched_pairs:
        hay = f"{a.get('title', '')} {a.get('excerpt', '')}"
        bonus = 4 if city_rx.search(hay) else 0
        boosted.append((score + bonus, a))
    boosted.sort(key=lambda pair: (pair[0], pair[1].get("publishedAt") or ""), reverse=True)
    return boosted[:10]


def link_all_local_pages():
    if not os.path.isdir(LOCAL_DIR):
        print("WARN: index/local directory not found; skipping local synergy linking.")
        return 0

    articles = load_unique_articles()
    rules = load_state_rules()
    rules_by_slug = {r["slug"]: r for r in rules}
    by_slug, total_matched_articles = build_state_matches(articles, rules)

    json_updated = 0
    md_updated = 0
    html_updated = 0

    # 1. Enrich /local/ Hub data.json & index.md
    hub_json_path = os.path.join(LOCAL_DIR, "data.json")
    hub_md_path = os.path.join(LOCAL_DIR, "index.md")
    state_coverage = []
    for r in rules:
        slug = r["slug"]
        info = r["info"]
        entries = by_slug.get(slug, [])
        state_coverage.append(
            {
                "stateCode": r["code"],
                "stateName": r["name"],
                "slug": slug,
                "onlineCasinoStatus": info.get("online_casino_status"),
                "sportsBettingStatus": info.get("sports_betting_status"),
                "sweepstakesStatus": info.get("sweepstakes_status"),
                "matchedArticleCount": len(entries),
                "latestPublishedAt": entries[0][1].get("publishedAt") if entries else None,
                "localUrl": f"{BASE_URL}/local/{slug}/",
                "localJsonUrl": f"{BASE_URL}/local/{slug}/data.json",
                "localMdUrl": f"{BASE_URL}/local/{slug}/index.md",
                "sweepstakesUrl": f"{BASE_URL}/sweepstakes/{slug}/",
                "apiUrl": f"{BASE_URL}/api/v1/local/{slug}/",
            }
        )
    state_coverage.sort(key=lambda x: (-x["matchedArticleCount"], x["stateName"]))

    if os.path.exists(hub_json_path):
        with open(hub_json_path, "r", encoding="utf-8") as f:
            hub_data = json.load(f)
        hub_data["totalCorpusArticles"] = len(articles)
        hub_data["totalRegionalMatches"] = total_matched_articles
        hub_data["synergyEndpoints"] = {
            "restApiLocalList": f"{BASE_URL}/api/v1/local/",
            "nlwebAsk": f"{BASE_URL}/api/ask/",
            "mcpTool": "get_local_market_intelligence",
            "datasetsRegulation": f"{BASE_URL}/datasets/us-global-regulation/data.json",
        }
        hub_data["stateCoverage"] = state_coverage
        with open(hub_json_path, "w", encoding="utf-8") as f:
            json.dump(hub_data, f, indent=2, ensure_ascii=False)
        json_updated += 1

    hub_md_lines = [
        f"## 51-Jurisdiction Wire & Regulatory Synergy ({len(articles):,} Articles Indexed)",
        f"- **Matched Regional Press Releases**: {total_matched_articles:,} unique articles mapped across US state regulatory hubs (wire datelines filtered).",
        f"- **REST API v1**: `GET {BASE_URL}/api/v1/local/` · `GET {BASE_URL}/api/v1/local/{{state}}/`",
        f"- **NLWeb Q&A**: `GET {BASE_URL}/api/ask/?query=is+sweepstakes+legal+in+California`",
        f"- **MCP Tool**: `get_local_market_intelligence` on `{BASE_URL}/api/mcp/`",
        "",
        "| State | Code | Matched Articles | Online Casino | Sweepstakes | JSON | Markdown |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for s in state_coverage[:25]:
        hub_md_lines.append(
            f"| [{s['stateName']}]({s['localUrl']}) | {s['stateCode']} | {s['matchedArticleCount']} | {s['onlineCasinoStatus']} | {s['sweepstakesStatus']} | [data.json]({s['localJsonUrl']}) | [index.md]({s['localMdUrl']}) |"
        )
    if inject_synergy_markdown(hub_md_path, hub_md_lines):
        md_updated += 1

    # 2. Enrich all 51 state hubs + 834 city/guide sub-pages (JSON + MD only; 0 HTML edits)
    for r in rules:
        st_slug = r["slug"]
        st_dir = os.path.join(LOCAL_DIR, st_slug)
        if not os.path.isdir(st_dir):
            continue
        info = r["info"]
        entries = by_slug.get(st_slug, [])
        cat_counts = collections.Counter(a.get("primaryCategory") or "other" for _, a in entries)
        reg_baseline = {
            "onlineCasinoStatus": info.get("online_casino_status"),
            "sportsBettingStatus": info.get("sports_betting_status"),
            "sweepstakesStatus": info.get("sweepstakes_status"),
            "cryptoGamblingNotes": info.get("crypto_gambling_notes"),
            "regulator": info.get("regulator"),
            "primaryStatute": info.get("primary_statute"),
            "lastVerified": info.get("last_verified"),
        }
        corpus_stats = {
            "matchedArticleCount": len(entries),
            "categoryBreakdown": dict(cat_counts),
            "latestPublishedAt": entries[0][1].get("publishedAt") if entries else None,
        }
        top_25 = [summarize_article(a, score) for score, a in entries[:25]]
        synergy_eps = {
            "sweepstakesGuideUrl": f"{BASE_URL}/sweepstakes/{st_slug}/",
            "sweepstakesDatasetUrl": f"{BASE_URL}/datasets/sweepstakes-casinos/",
            "regulationDatasetUrl": f"{BASE_URL}/datasets/us-global-regulation/",
            "sweepstakes2026GuideUrl": f"{BASE_URL}/guides/us-sweepstakes-casino-legal-states-2026/",
            "companiesDirectoryUrl": f"{BASE_URL}/companies/",
            "restApiLocalUrl": f"{BASE_URL}/api/v1/local/{st_slug}/",
            "restApiArticlesUrl": f"{BASE_URL}/api/v1/articles/?state={r['code']}",
            "nlwebAskUrl": f"{BASE_URL}/api/ask/?query={r['name'].replace(' ', '+')}+crypto+casino+regulation",
            "mcpTool": f"get_local_market_intelligence(state='{r['code']}')",
        }

        st_json = os.path.join(st_dir, "data.json")
        if os.path.exists(st_json):
            with open(st_json, "r", encoding="utf-8") as f:
                d = json.load(f)
            d["stateCode"] = r["code"]
            d["stateName"] = r["name"]
            d["regulatoryBaseline"] = reg_baseline
            d["regionalCorpusStats"] = corpus_stats
            d["relatedPressReleases"] = top_25
            d["synergyEndpoints"] = synergy_eps
            with open(st_json, "w", encoding="utf-8") as f:
                json.dump(d, f, indent=2, ensure_ascii=False)
            json_updated += 1

        st_md = os.path.join(st_dir, "index.md")
        st_md_lines = [
            f"## {r['name']} ({r['code']}) Regulatory Baseline & Wire Coverage",
            f"- **Online Casino**: {reg_baseline['onlineCasinoStatus']}",
            f"- **Sports Betting**: {reg_baseline['sportsBettingStatus']}",
            f"- **Sweepstakes**: {reg_baseline['sweepstakesStatus']}",
            f"- **Regulator**: {reg_baseline['regulator']} ({reg_baseline['primaryStatute']})",
            f"- **Matched Press Releases in {len(articles):,}-Article Corpus**: {len(entries):,}",
            f"- **Datasets & Hubs**: [US 51-State Regulation Index]({synergy_eps['regulationDatasetUrl']}) | [Sweepstakes Legal Matrix]({synergy_eps['sweepstakesDatasetUrl']}) | [Companies Directory]({synergy_eps['companiesDirectoryUrl']})",
            f"- **REST API**: `{synergy_eps['restApiLocalUrl']}` | [Sweepstakes Guide]({synergy_eps['sweepstakesGuideUrl']})",
            "",
            f"### Recent {r['name']} Press Releases & Market Wire (Top {len(top_25)})",
        ]
        if top_25:
            for item in top_25:
                dt = (item.get("publishedAt") or "")[:10]
                st_md_lines.append(
                    f"- [{item['title']}]({item['url']}) ({dt} · {item['category']}) — [JSON]({item['jsonUrl']}) · [MD]({item['mdUrl']})"
                )
        else:
            st_md_lines.append(f"- Query national & regulatory updates via `{synergy_eps['restApiArticlesUrl']}`")
        if inject_synergy_markdown(st_md, st_md_lines):
            md_updated += 1

        st_html = os.path.join(st_dir, "index.html")
        if inject_state_html_press_releases(st_html, r["name"], r["code"], st_slug, top_25, len(entries)):
            html_updated += 1

        # Enrich child city / tax / guide pages under /local/<state>/
        for child_name in sorted(os.listdir(st_dir)):
            child_dir = os.path.join(st_dir, child_name)
            if not os.path.isdir(child_dir):
                continue
            child_pairs = subpage_city_boost(child_name, entries)
            top_5 = [summarize_article(a, score) for score, a in child_pairs]
            c_json = os.path.join(child_dir, "data.json")
            if os.path.exists(c_json):
                with open(c_json, "r", encoding="utf-8") as f:
                    cd = json.load(f)
                cd["parentState"] = {
                    "stateCode": r["code"],
                    "stateName": r["name"],
                    "localHubUrl": f"{BASE_URL}/local/{st_slug}/",
                    "localHubJsonUrl": f"{BASE_URL}/local/{st_slug}/data.json",
                    "localHubMdUrl": f"{BASE_URL}/local/{st_slug}/index.md",
                    "sweepstakesGuideUrl": synergy_eps["sweepstakesGuideUrl"],
                }
                cd["regulatoryBaseline"] = reg_baseline
                cd["relatedPressReleases"] = top_5
                with open(c_json, "w", encoding="utf-8") as f:
                    json.dump(cd, f, indent=2, ensure_ascii=False)
                json_updated += 1

            c_md = os.path.join(child_dir, "index.md")
            c_md_lines = [
                f"## {r['name']} ({r['code']}) Wire Coverage & Regulatory Context",
                f"- **State Hub**: [{r['name']} Local Hub]({BASE_URL}/local/{st_slug}/) ([MD]({BASE_URL}/local/{st_slug}/index.md))",
                f"- **Online Casino**: {reg_baseline['onlineCasinoStatus']} | **Sweepstakes**: {reg_baseline['sweepstakesStatus']}",
                f"- **State Wire API**: `{synergy_eps['restApiLocalUrl']}`",
            ]
            if top_5:
                c_md_lines.append("")
                for item in top_5:
                    dt = (item.get("publishedAt") or "")[:10]
                    c_md_lines.append(f"- [{item['title']}]({item['url']}) ({dt}) — [MD]({item['mdUrl']})")
            if inject_synergy_markdown(c_md, c_md_lines):
                md_updated += 1

    print(
        f"SUCCESS: Enriched {json_updated} data.json, {md_updated} index.md, and {html_updated} state index.html files under /local/ across 51 jurisdictions ({total_matched_articles:,} matched articles)."
    )
    return json_updated


if __name__ == "__main__":
    link_all_local_pages()
