#!/usr/bin/env python3
"""
build_intelligence_products.py

Mines CryptoCasinoMedia's 65,037-article corpus (2014-2026) into 5 proprietary
first-party B2B data products (HTML + data.json + index.md + CSV + compact API JSON):
  1. /intelligence/ + 4 Structured B2B Event Databases:
       - /intelligence/ma-deals/
       - /intelligence/regulatory-enforcement/
       - /intelligence/executive-moves/
       - /intelligence/partnerships/
  2. /intelligence/industry-pulse-index/ (13-Year 2014-2026 Longitudinal Index + SVG Charts)
  3. Entity Co-Occurrence Relationship Graph injected into all 101 /companies/<slug>/ pages
  4. /reports/ + State of Crypto Gambling & iGaming 2026 Annual & Q4 2026 Reports
  5. /open-data/ + open-data/ CC-BY-4.0 HuggingFace/Kaggle-ready Research Dataset Bundle

Zero modifications to existing Home/Top-Nav/CSS layout.
"""

import collections
import csv
import datetime
import glob
import html as html_lib
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generate_datasets import (
    BASE_URL,
    DATA_DIR,
    INDEX_DIR,
    extract_template_shell,
    md_table,
    render_page_html,
)


def html_table(headers, rows, raw_cols=None):
    raw_set = set(raw_cols or ())
    ths = "".join(
        f'<th class="py-2 px-3 text-left text-[11px] font-mono uppercase tracking-wider text-gray-600">{html_lib.escape(str(h))}</th>'
        for h in headers
    )
    trs = []
    for r in rows:
        tds = []
        for idx, cell in enumerate(r):
            val = str(cell) if idx in raw_set else html_lib.escape(str(cell))
            tds.append(f'<td class="py-2 px-3 text-xs text-gray-800 align-top">{val}</td>')
        trs.append(f'<tr class="hover:bg-gray-50/80 transition-colors">{"".join(tds)}</tr>')
    return (
        '<div class="overflow-x-auto border border-gray-200 rounded-sm bg-white">'
        '<table class="w-full text-left border-collapse">'
        f'<thead class="bg-gray-50 border-b border-gray-200"><tr>{ths}</tr></thead>'
        f'<tbody class="divide-y divide-gray-100">{"".join(trs)}</tbody>'
        "</table></div>"
    )

INTEL_DIR = os.path.join(INDEX_DIR, "intelligence")
REPORTS_DIR = os.path.join(INDEX_DIR, "reports")
OPEN_DATA_WEB_DIR = os.path.join(INDEX_DIR, "open-data")
OPEN_DATA_REPO_DIR = os.path.join(os.path.dirname(DATA_DIR), "open-data")
COMPANIES_DIR = os.path.join(INDEX_DIR, "companies")

COOCC_START = "<!-- COOCCURRENCE_START -->"
COOCC_END = "<!-- COOCCURRENCE_END -->"

# Compiled regex patterns for structured event extraction
DOLLAR_RX = re.compile(
    r"\$(\d[\d,.]*)\s*(billion|million|thousand|bn|mn|b|m|k)?\b",
    re.I,
)
DISGORGEMENT_RX = re.compile(
    r"(?:disgorg(?:e|ement|ed)|forfeit(?:ed|s|ing)?)\s+(?:of\s+|more\s+than\s+|over\s+|roughly\s+|about\s+)?\$(\d[\d,.]*)\s*(billion|million|thousand|bn|mn|b|m|k)?\b",
    re.I,
)
BAN_TERM_RX = re.compile(
    r"\b(?:(permanent(?:ly)?|lifetime|life)\s+(?:trading\s+)?ban(?:ned)?|banned\s+for\s+life|(\d+|one|two|three|four|five|ten)[- ]year\s+(?:trading\s+)?ban)\b",
    re.I,
)
WORD_NUMS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ten": 10}
ENFORCEMENT_ACTION_RX = re.compile(
    r"\b(?:fine[ds]?|penalt(?:y|ies)|settlement|settled|cease[- ]and[- ]desist|ordered\s+to\s+pay|disgorgement|revok(?:es|ed)|sanction(?:s|ed)?|trading\s+ban|permanently\s+bans?|enforcement\s+action)\b",
    re.I,
)
LITIGATION_RX = re.compile(r"\b(?:lawsuit|sues|sued|injunction|subpoena|indicted|charged|pleads\s+guilty|class\s+action)\b", re.I)
MA_RX = re.compile(
    r"\b(?:acquir(?:es|ed|ing)|acquisition|merger|merges|funding|raises|raised|series\s+[a-d]|"
    r"investment|ipo|spac|buyout|stake\s+in|takes\s+over|valuation)\b",
    re.I,
)
ENFORCEMENT_RX = re.compile(
    r"\b(?:fine[ds]?|penalt(?:y|ies)|enforcement|cease[- ]and[- ]desist|subpoena|lawsuit|sues|sued|"
    r"injunction|settlement|crackdown|ban(?:s|ned|ning)?|revok(?:es|ed)|sanction|regulator|cftc|ukgc|mga|nysgc|dge|pgcb|mgcb)\b",
    re.I,
)
EXEC_RX = re.compile(
    r"\b(?:appoints|appointed|names|named|hires|hired|promotes|promoted|joins\s+as|steps\s+down|resigns|exits)\b"
    r".{0,60}\b(?:ceo|cfo|cto|coo|cco|cmo|chief\s+\w+\s+officer|president|chairman|managing\s+director|head\s+of|vp|vice\s+president)\b|"
    r"\b(?:ceo|cfo|cto|coo|cco|chief\s+\w+\s+officer)\b.{0,50}\b(?:appointed|named|joins|steps\s+down|resigns|exits|promoted)\b",
    re.I,
)
ROLE_RX = re.compile(
    r"\b(CEO|CFO|CTO|COO|CCO|CMO|Chief\s+[A-Z][a-z]+\s+Officer|President|Chairman|Managing\s+Director|Head\s+of\s+[A-Z][a-z]+)\b",
    re.I,
)
PARTNERSHIP_RX = re.compile(
    r"\b(?:partners\s+with|partnership|teams\s+up|expands\s+into|signs\s+(?:multi-?year|content|distribution|sponsorship|strategic)?\s*deal|"
    r"integrates|launches\s+(?:in|with|on)|enters\s+(?:regulated|market|ontario|brazil|us|uk))\b",
    re.I,
)

# 13-year longitudinal topic detectors
PULSE_TOPICS = {
    "bitcoin": re.compile(r"\b(?:bitcoin|btc)\b", re.I),
    "stablecoins": re.compile(r"\b(?:stablecoin|usdt|tether|usdc|circle)\b", re.I),
    "ethereum": re.compile(r"\b(?:ethereum|eth|polygon|arbitrum|base\s+chain)\b", re.I),
    "solana": re.compile(r"\b(?:solana|\bsol\b)\b", re.I),
    "sportsbook": re.compile(r"\b(?:sportsbook|sports\s+betting|wagering|parlay|odds)\b", re.I),
    "crypto_casinos": re.compile(r"\b(?:crypto\s+casino|bitcoin\s+casino|web3\s+gaming|provably\s+fair|gamblefi)\b", re.I),
    "prediction_markets": re.compile(r"\b(?:prediction\s+market|kalshi|polymarket|event\s+contract)\b", re.I),
    "sweepstakes": re.compile(r"\b(?:sweepstakes|social\s+casino|sweeps\s+coin|chumba|stake\.us|mcluck)\b", re.I),
    "regulation_enforcement": ENFORCEMENT_RX,
}


def _to_usd(num_s, unit):
    try:
        val = float(str(num_s).replace(",", ""))
    except ValueError:
        return None
    u = (unit or "").lower()
    if u in ("billion", "bn", "b"):
        return val * 1_000_000_000.0
    if u in ("million", "mn", "m"):
        return val * 1_000_000.0
    if u in ("thousand", "k"):
        return val * 1_000.0
    # Plain dollar amount (e.g. $65,000 or $107,539) — require >= 1000 to ignore $5/$10 promos
    return val if val >= 1000.0 else None


def _fmt_usd_label(usd_val):
    if not usd_val or usd_val <= 0:
        return ""
    if usd_val >= 1_000_000_000:
        return f"${usd_val / 1_000_000_000:g}B"
    if usd_val >= 1_000_000:
        return f"${usd_val / 1_000_000:g}M"
    if usd_val >= 1_000:
        k = usd_val / 1_000
        return f"${k:g}K" if abs(k - round(k)) < 0.05 else f"${int(round(usd_val)):,}"
    return f"${usd_val:g}"


def parse_dollar_usd_millions(text):
    """Extract the largest dollar amount (B, M, K, or plain >= $1,000) in USD millions."""
    best_usd = 0.0
    for num_s, unit in DOLLAR_RX.findall(text):
        usd = _to_usd(num_s, unit)
        if usd and best_usd < usd < 500_000_000_000.0:  # sanity cap ($500B)
            best_usd = usd
    if best_usd <= 0:
        return 0.0, ""
    return round(best_usd / 1_000_000.0, 4), _fmt_usd_label(best_usd)


def parse_enforcement_details(title, excerpt):
    """Extract structured penalty fields (civilPenaltyUsd, disgorgementUsd, banTerm, actionType)."""
    text = f"{title} {excerpt}"
    disgorgement_usd = None
    m_dis = DISGORGEMENT_RX.search(text)
    if m_dis:
        disgorgement_usd = _to_usd(m_dis.group(1), m_dis.group(2))
        if disgorgement_usd is not None:
            disgorgement_usd = int(round(disgorgement_usd))

    ban_term = None
    m_ban = BAN_TERM_RX.search(text)
    if m_ban:
        if m_ban.group(1):
            ban_term = "permanent"
        elif m_ban.group(2):
            raw = m_ban.group(2).lower()
            yrs = int(raw) if raw.isdigit() else WORD_NUMS.get(raw)
            ban_term = f"{yrs}_years" if yrs else raw

    if ENFORCEMENT_ACTION_RX.search(title):
        action_type = "enforcement_action"
    elif LITIGATION_RX.search(title):
        action_type = "litigation"
    elif re.search(r"\b(?:bans?|banned|banning|crackdown)\b", title, re.I):
        action_type = "ban_or_restriction"
    else:
        action_type = "policy_or_regulatory_news"

    fine_usd = None
    m_fine = re.search(
        r"(?:fine[ds]?|penalt(?:y|ies)|ordered\s+to\s+pay|to\s+pay)\s+(?:[^$]{0,50})\$(\d[\d,.]*)\s*(billion|million|thousand|bn|mn|b|m|k)?\b",
        text,
        re.I,
    )
    if m_fine:
        val = _to_usd(m_fine.group(1), m_fine.group(2))
        if val is not None:
            fine_usd = int(round(val))

    return {
        "actionType": action_type,
        "civilPenaltyUsd": fine_usd,
        "disgorgementUsd": disgorgement_usd,
        "tradingBanTerm": ban_term,
    }


def load_all_unique_articles():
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


def load_entities():
    fp = os.path.join(DATA_DIR, "company_entities_index.json")
    with open(fp, "r", encoding="utf-8") as f:
        raw = json.load(f)
    ents = []
    for e in raw.get("entities", []):
        ents.append((e, re.compile(e["pattern"], re.I)))
    return ents


def load_states():
    fp = os.path.join(DATA_DIR, "us_state_regulations.json")
    with open(fp, "r", encoding="utf-8") as f:
        raw = json.load(f)
    rules = []
    for slug, info in raw.items():
        name = info.get("state_name", slug)
        code = info.get("state_code", "")
        if code == "WA":
            rx = re.compile(r"\bWashington(?!,?\s*D\.?C\.?)\b", re.I)
        elif code == "DC":
            rx = re.compile(r"\b(?:District of Columbia|Washington,?\s*D\.?C\.?)\b", re.I)
        else:
            rx = re.compile(r"\b" + re.escape(name) + r"\b", re.I)
        rules.append((slug, code, name, info, rx))
    return rules


def write_csv(path, headers, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(headers)
        for r in rows:
            w.writerow(r)


def render_svg_multi_line(years, series_dict, title_text):
    """Render a clean inline SVG chart for 13-year (2014-2026) percentage trends."""
    if not years:
        return ""
    w, h = 640, 210
    x0, x1 = 42.0, 620.0
    y0, y1 = 22.0, 175.0
    max_val = max(
        (max(vals) for vals in series_dict.values() if vals),
        default=10.0,
    )
    y_max = max(10.0, ((int(max_val) // 10) + 1) * 10.0)
    n = len(years)
    xs = [x0 + (i * (x1 - x0) / max(n - 1, 1)) for i in range(n)]

    def yc(v):
        return round(y1 - (float(v) / y_max) * (y1 - y0), 1)

    grid = []
    for step in range(5):
        val = y_max * step / 4.0
        yy = yc(val)
        grid.append(
            f'<line x1="{x0}" y1="{yy}" x2="{x1}" y2="{yy}" stroke="#e2e8f0" stroke-width="1" />'
            f'<text x="{x0 - 6}" y="{yy + 3}" text-anchor="end" font-size="10" fill="#64748b" font-family="Inter">{val:.0f}%</text>'
        )

    palette = ["#1d4ed8", "#059669", "#d97706", "#7c3aed", "#dc2626"]
    lines = []
    legend = []
    for idx, (label, vals) in enumerate(series_dict.items()):
        color = palette[idx % len(palette)]
        pts = " ".join(f"{xs[i]:.1f},{yc(vals[i])}" for i in range(n))
        lines.append(f'<polyline fill="none" stroke="{color}" stroke-width="2.4" points="{pts}" />')
        lines.append(
            f'<circle cx="{xs[-1]:.1f}" cy="{yc(vals[-1])}" r="3.5" fill="{color}" stroke="#ffffff" stroke-width="1.5" />'
        )
        legend.append(
            f'<span class="inline-flex items-center gap-1.5 text-xs text-gray-700 font-medium">'
            f'<span style="display:inline-block;width:10px;height:3px;background:{color};"></span>'
            f"{html_lib.escape(label)} ({vals[-1]}%)</span>"
        )

    x_labels = "".join(
        f'<text x="{xs[i]:.1f}" y="196" text-anchor="middle" font-size="10" fill="#64748b" font-family="Inter">{years[i]}</text>'
        for i in range(n)
    )

    return (
        f'<div class="border border-gray-200 rounded-sm p-5 bg-white mb-6">'
        f'<div class="flex flex-wrap items-center justify-between gap-2 mb-3">'
        f'<h3 class="text-sm font-semibold text-gray-900">{html_lib.escape(title_text)}</h3>'
        f'<div class="flex flex-wrap items-center gap-3">{"".join(legend)}</div>'
        f"</div>"
        f'<div class="w-full overflow-x-auto">'
        f'<svg viewBox="0 0 {w} {h}" class="w-full h-auto min-w-[520px]">'
        f'{"".join(grid)}{"".join(lines)}{x_labels}</svg></div></div>'
    )


def save_static_bundle(out_dir, header_html, footer_html, *, path, title, description, body_html, schema_obj, json_obj, md_text, csv_headers=None, csv_rows=None):
    os.makedirs(out_dir, exist_ok=True)
    page_html = render_page_html(
        header_html,
        footer_html,
        path=path,
        title=title,
        description=description[:160],
        main_html=body_html,
        schema_obj=schema_obj,
    )
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(page_html)
    with open(os.path.join(out_dir, "data.json"), "w", encoding="utf-8") as f:
        json.dump(json_obj, f, indent=2, ensure_ascii=False)
    with open(os.path.join(out_dir, "index.md"), "w", encoding="utf-8") as f:
        f.write(md_text)
    if csv_headers and csv_rows is not None:
        write_csv(os.path.join(out_dir, "data.csv"), csv_headers, csv_rows)


def main():
    header_html, footer_html = extract_template_shell()
    today_iso = datetime.date.today().isoformat()
    today_display = datetime.date.today().strftime("%B %d, %Y")

    print("[1/6] Loading 65,037-article corpus, 101 entities, and 51 US states...")
    articles = load_all_unique_articles()
    entities = load_entities()
    states = load_states()
    total_corpus = len(articles)
    print(f"      Loaded {total_corpus:,} unique articles.")

    # Single-pass mining structures
    ma_deals = []
    enforcement_logs = []
    exec_moves = []
    partnerships = []

    year_totals = collections.Counter()
    year_topic_counts = collections.defaultdict(lambda: collections.Counter())
    cooccurrence = collections.defaultdict(lambda: collections.Counter())
    entity_2026_counts = collections.Counter()
    state_2026_counts = collections.Counter()
    q2026_counts = collections.Counter()
    articles_2026_total = 0
    articles_2026_q4 = []

    print("[2/6] Mining structured events, 13-year Pulse Index, Co-occurrence Graph & 2026 Reports...")
    for a in articles:
        slug = a.get("slug") or ""
        title = str(a.get("title") or "").strip()
        excerpt = str(a.get("excerpt") or a.get("lede") or "").strip()
        pub_iso = str(a.get("publishedAt") or "")
        pub_date = pub_iso[:10]
        year = pub_date[:4] if len(pub_date) >= 4 and pub_date[:4].isdigit() else None
        cat = a.get("primaryCategory") or "press-releases"
        source = a.get("sourceName") or a.get("company") or "CryptoCasinoMedia Wire"
        url = f"{BASE_URL}/press-releases/{slug}/"
        text = f"{title} {excerpt}"

        # Match tracked entities (used for co-occurrence + event tagging)
        matched_ent_slugs = []
        matched_ent_names = []
        for e, rx in entities:
            if rx.search(text):
                matched_ent_slugs.append(e["slug"])
                matched_ent_names.append(e["name"])
                if len(matched_ent_slugs) >= 5:
                    break

        if len(matched_ent_slugs) >= 2:
            for i in range(len(matched_ent_slugs)):
                for j in range(i + 1, len(matched_ent_slugs)):
                    u, v = matched_ent_slugs[i], matched_ent_slugs[j]
                    cooccurrence[u][v] += 1
                    cooccurrence[v][u] += 1

        # Longitudinal 2014-2026 index
        if year and 2014 <= int(year) <= 2026:
            year_totals[year] += 1
            for t_key, t_rx in PULSE_TOPICS.items():
                if t_rx.search(text):
                    year_topic_counts[year][t_key] += 1

        # 2026 Annual & Q4 metrics
        if year == "2026":
            articles_2026_total += 1
            m_str = pub_date[5:7]
            if m_str.isdigit():
                q_num = (int(m_str) - 1) // 3 + 1
                q2026_counts[f"Q{q_num} 2026"] += 1
                if q_num == 4:
                    articles_2026_q4.append((pub_date, title, cat, url, matched_ent_names[:2]))
            for en in matched_ent_names:
                entity_2026_counts[en] += 1
            for _, st_code, st_name, _, st_rx in states:
                if st_rx.search(title):
                    state_2026_counts[f"{st_name} ({st_code})"] += 1
                    break

        usd_m, usd_str = parse_dollar_usd_millions(text)
        ent_label = ", ".join(matched_ent_names[:2]) if matched_ent_names else source

        # 1a. M&A & Funding Deals
        if MA_RX.search(title):
            ma_deals.append(
                {
                    "date": pub_date,
                    "title": title,
                    "entities": ent_label,
                    "amountUsdM": usd_m,
                    "amountLabel": usd_str or "Undisclosed",
                    "category": cat,
                    "url": url,
                    "slug": slug,
                }
            )

        # 1b. Regulatory Fines, Bans, Licensing & Lawsuits
        if ENFORCEMENT_RX.search(title):
            st_hit = "Global / Multi-Jurisdiction"
            for _, st_code, st_name, _, st_rx in states:
                if st_rx.search(title):
                    st_hit = f"{st_name} ({st_code})"
                    break
            details = parse_enforcement_details(title, excerpt)
            enforcement_logs.append(
                {
                    "date": pub_date,
                    "title": title,
                    "jurisdiction": st_hit,
                    "entities": ent_label,
                    "amountUsdM": usd_m,
                    "amountLabel": usd_str or "—",
                    "actionType": details["actionType"],
                    "civilPenaltyUsd": details["civilPenaltyUsd"],
                    "disgorgementUsd": details["disgorgementUsd"],
                    "tradingBanTerm": details["tradingBanTerm"],
                    "category": cat,
                    "url": url,
                    "slug": slug,
                }
            )

        # 1c. Executive Moves
        if EXEC_RX.search(title):
            role_m = ROLE_RX.search(title)
            role_str = role_m.group(1) if role_m else "Executive Leadership"
            exec_moves.append(
                {
                    "date": pub_date,
                    "title": title,
                    "role": role_str,
                    "company": ent_label,
                    "category": cat,
                    "url": url,
                    "slug": slug,
                }
            )

        # 1d. B2B Partnerships & Market Entries
        if PARTNERSHIP_RX.search(title):
            partnerships.append(
                {
                    "date": pub_date,
                    "title": title,
                    "entities": ent_label,
                    "category": cat,
                    "url": url,
                    "slug": slug,
                }
            )

    print(
        f"      Extracted: M&A={len(ma_deals):,}, Enforcement={len(enforcement_logs):,}, "
        f"ExecMoves={len(exec_moves):,}, Partnerships={len(partnerships):,}, 2026={articles_2026_total:,}"
    )

    # Save compact API JSON stores in data/ (capped cleanly for fast serverless cold-start)
    with open(os.path.join(DATA_DIR, "intelligence_ma_deals.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "updatedAt": today_iso,
                "totalExtracted": len(ma_deals),
                "disclosedDollarCount": sum(1 for d in ma_deals if d["amountUsdM"] > 0),
                "items": ma_deals[:500],
            },
            f,
            indent=2,
            ensure_ascii=False,
        )
    with open(os.path.join(DATA_DIR, "intelligence_enforcement.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "updatedAt": today_iso,
                "totalExtracted": len(enforcement_logs),
                "actionTypeCounts": dict(collections.Counter(x.get("actionType") for x in enforcement_logs)),
                "items": enforcement_logs[:2500],
            },
            f,
            indent=2,
            ensure_ascii=False,
        )
    with open(os.path.join(DATA_DIR, "intelligence_exec_moves.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "updatedAt": today_iso,
                "totalExtracted": len(exec_moves),
                "items": exec_moves[:500],
            },
            f,
            indent=2,
            ensure_ascii=False,
        )
    with open(os.path.join(DATA_DIR, "intelligence_partnerships.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "updatedAt": today_iso,
                "totalExtracted": len(partnerships),
                "items": partnerships[:500],
            },
            f,
            indent=2,
            ensure_ascii=False,
        )

    # =========================================================================
    # PRODUCT 1: 4 B2B EVENT DATABASES + /intelligence/ HUB
    # =========================================================================
    print("[3/6] Generating /intelligence/ hub and 4 B2B Event Database pages...")

    # 1a. M&A & Funding Deals
    disclosed_deals = sorted([d for d in ma_deals if d["amountUsdM"] > 0], key=lambda x: (-x["amountUsdM"], x["date"]))
    ma_top_rows = [
        [d["date"], d["entities"], d["amountLabel"], f'<a href="{d["url"]}" class="text-blue-700 hover:underline">{html_lib.escape(d["title"])}</a>']
        for d in ma_deals[:80]
    ]
    ma_largest_rows = [
        [d["date"], d["entities"], d["amountLabel"], f'<a href="{d["url"]}" class="text-blue-700 hover:underline">{html_lib.escape(d["title"])}</a>']
        for d in disclosed_deals[:25]
    ]
    ma_capsule = (
        f"CryptoCasinoMedia's M&A and Funding Deal Tracker extracts {len(ma_deals):,} acquisitions, mergers, "
        f"IPOs, and venture funding rounds across {total_corpus:,} indexed iGaming and crypto articles (2014–2026), "
        f"including {len(disclosed_deals):,} transactions with disclosed dollar valuations."
    )
    ma_body = f'''
    <div class="max-w-[1100px] mx-auto px-4 sm:px-6 lg:px-8 py-10 font-sans">
        <nav class="text-xs text-gray-500 mb-4 font-mono"><a href="/" class="hover:text-blue-700">Home</a> / <a href="/intelligence/" class="hover:text-blue-700">Intelligence</a> / <span class="text-gray-900">M&amp;A &amp; Funding Deals</span></nav>
        <div class="text-xs uppercase tracking-widest font-semibold text-blue-700 mb-2 font-mono">PROPRIETARY B2B DATABASE &bull; UPDATED {today_display.upper()}</div>
        <h1 class="text-3xl sm:text-4xl font-semibold tracking-tight text-gray-900 mb-4">iGaming &amp; Crypto Casino M&amp;A and Funding Deal Database (2014–2026)</h1>
        <section class="mb-8 p-6 bg-blue-50/70 border-l-4 border-blue-700 rounded-r-lg">
            <h2 class="text-xs uppercase tracking-widest font-semibold text-blue-900 mb-2">Executive Summary</h2>
            <p class="text-sm sm:text-base text-gray-900 leading-relaxed m-0">{html_lib.escape(ma_capsule)}</p>
            <div class="mt-3 flex flex-wrap gap-3 text-xs font-mono">
                <a href="/intelligence/ma-deals/data.csv" class="text-blue-700 hover:underline">Download CSV &darr;</a>
                <a href="/intelligence/ma-deals/data.json" class="text-blue-700 hover:underline">JSON Feed</a>
                <a href="/api/v1/deals/" class="text-blue-700 hover:underline">REST API: /api/v1/deals/</a>
            </div>
        </section>
        <section class="mb-10">
            <h2 class="text-xl font-semibold text-gray-900 mb-3">Largest Disclosed Deals &amp; Funding Rounds (Top 25)</h2>
            {html_table(["Date", "Entities", "Disclosed Value", "Transaction Headline"], ma_largest_rows, raw_cols={3})}
        </section>
        <section class="mb-10">
            <h2 class="text-xl font-semibold text-gray-900 mb-3">Latest M&amp;A, Funding &amp; Strategic Deals (Most Recent 80)</h2>
            {html_table(["Date", "Entities", "Value", "Headline"], ma_top_rows, raw_cols={3})}
        </section>
    </div>'''
    save_static_bundle(
        os.path.join(INTEL_DIR, "ma-deals"),
        header_html,
        footer_html,
        path="/intelligence/ma-deals/",
        title="iGaming & Crypto M&A and Funding Deal Database (2014–2026) | CryptoCasinoMedia",
        description=ma_capsule,
        body_html=ma_body,
        schema_obj={
            "@context": "https://schema.org",
            "@type": "Dataset",
            "name": "iGaming & Crypto Casino M&A and Funding Deal Database (2014-2026)",
            "description": ma_capsule,
            "url": f"{BASE_URL}/intelligence/ma-deals/",
            "dateModified": today_iso,
            "license": "https://creativecommons.org/licenses/by/4.0/",
            "creator": {"@type": "Organization", "name": "CryptoCasinoMedia", "url": BASE_URL},
        },
        json_obj={"url": f"{BASE_URL}/intelligence/ma-deals/", "updatedAt": today_iso, "totalExtracted": len(ma_deals), "disclosedDollarCount": len(disclosed_deals), "largestDeals": disclosed_deals[:25], "latestDeals": ma_deals[:150]},
        md_text=f"# iGaming & Crypto M&A and Funding Deal Database (2014–2026)\n\n{ma_capsule}\n\n- **CSV**: {BASE_URL}/intelligence/ma-deals/data.csv\n- **REST API**: `{BASE_URL}/api/v1/deals/`\n\n## Top 25 Largest Disclosed Transactions\n" + md_table(["Date", "Entities", "Value", "Headline"], [[d["date"], d["entities"], d["amountLabel"], f"[{d['title']}]({d['url']})"] for d in disclosed_deals[:25]]) + "\n",
        csv_headers=["date", "entities", "amount_usd_m", "amount_label", "category", "title", "url"],
        csv_rows=[[d["date"], d["entities"], d["amountUsdM"], d["amountLabel"], d["category"], d["title"], d["url"]] for d in ma_deals[:1000]],
    )

    # 1b. Regulatory Enforcement & Lawsuits Log
    enf_rows = [
        [e["date"], e["jurisdiction"], e["entities"], e["amountLabel"], f'<a href="{e["url"]}" class="text-blue-700 hover:underline">{html_lib.escape(e["title"])}</a>']
        for e in enforcement_logs[:100]
    ]
    enf_capsule = (
        f"CryptoCasinoMedia's Regulatory Enforcement & Litigation Log tracks {len(enforcement_logs):,} fines, "
        f"cease-and-desist orders, license actions, CFTC disputes, and gambling lawsuits extracted from "
        f"{total_corpus:,} industry articles across U.S. states and global gaming authorities."
    )
    enf_body = f'''
    <div class="max-w-[1100px] mx-auto px-4 sm:px-6 lg:px-8 py-10 font-sans">
        <nav class="text-xs text-gray-500 mb-4 font-mono"><a href="/" class="hover:text-blue-700">Home</a> / <a href="/intelligence/" class="hover:text-blue-700">Intelligence</a> / <span class="text-gray-900">Regulatory Enforcement</span></nav>
        <div class="text-xs uppercase tracking-widest font-semibold text-blue-700 mb-2 font-mono">PROPRIETARY B2B DATABASE &bull; UPDATED {today_display.upper()}</div>
        <h1 class="text-3xl sm:text-4xl font-semibold tracking-tight text-gray-900 mb-4">iGaming &amp; Crypto Regulatory Fines, Bans &amp; Lawsuits Log (2014–2026)</h1>
        <section class="mb-8 p-6 bg-blue-50/70 border-l-4 border-blue-700 rounded-r-lg">
            <h2 class="text-xs uppercase tracking-widest font-semibold text-blue-900 mb-2">Executive Summary</h2>
            <p class="text-sm sm:text-base text-gray-900 leading-relaxed m-0">{html_lib.escape(enf_capsule)}</p>
            <div class="mt-3 flex flex-wrap gap-3 text-xs font-mono">
                <a href="/intelligence/regulatory-enforcement/data.csv" class="text-blue-700 hover:underline">Download CSV &darr;</a>
                <a href="/intelligence/regulatory-enforcement/data.json" class="text-blue-700 hover:underline">JSON Feed</a>
                <a href="/api/v1/enforcement/" class="text-blue-700 hover:underline">REST API: /api/v1/enforcement/</a>
            </div>
        </section>
        <section class="mb-10">
            <h2 class="text-xl font-semibold text-gray-900 mb-3">Latest Enforcement Actions, Fines &amp; Court Filings (Most Recent 100)</h2>
            {html_table(["Date", "Jurisdiction", "Entities", "Fine / Amount", "Headline"], enf_rows, raw_cols={4})}
        </section>
    </div>'''
    save_static_bundle(
        os.path.join(INTEL_DIR, "regulatory-enforcement"),
        header_html,
        footer_html,
        path="/intelligence/regulatory-enforcement/",
        title="iGaming & Crypto Regulatory Fines, Bans & Lawsuits Log (2014–2026) | CryptoCasinoMedia",
        description=enf_capsule,
        body_html=enf_body,
        schema_obj={
            "@context": "https://schema.org",
            "@type": "Dataset",
            "name": "iGaming & Crypto Regulatory Fines, Bans & Lawsuits Log (2014-2026)",
            "description": enf_capsule,
            "url": f"{BASE_URL}/intelligence/regulatory-enforcement/",
            "dateModified": today_iso,
            "license": "https://creativecommons.org/licenses/by/4.0/",
            "creator": {"@type": "Organization", "name": "CryptoCasinoMedia", "url": BASE_URL},
        },
        json_obj={"url": f"{BASE_URL}/intelligence/regulatory-enforcement/", "updatedAt": today_iso, "totalExtracted": len(enforcement_logs), "items": enforcement_logs[:150]},
        md_text=f"# iGaming & Crypto Regulatory Fines, Bans & Lawsuits Log (2014–2026)\n\n{enf_capsule}\n\n- **CSV**: {BASE_URL}/intelligence/regulatory-enforcement/data.csv\n- **REST API**: `{BASE_URL}/api/v1/enforcement/`\n\n## Latest 40 Enforcement & Litigation Events\n" + md_table(["Date", "Jurisdiction", "Entities", "Amount", "Headline"], [[e["date"], e["jurisdiction"], e["entities"], e["amountLabel"], f"[{e['title']}]({e['url']})"] for e in enforcement_logs[:40]]) + "\n",
        csv_headers=["date", "jurisdiction", "entities", "amount_usd_m", "amount_label", "category", "title", "url"],
        csv_rows=[[e["date"], e["jurisdiction"], e["entities"], e["amountUsdM"], e["amountLabel"], e["category"], e["title"], e["url"]] for e in enforcement_logs[:1000]],
    )

    # 1c. Executive Moves Directory
    exec_rows = [
        [x["date"], x["role"], x["company"], f'<a href="{x["url"]}" class="text-blue-700 hover:underline">{html_lib.escape(x["title"])}</a>']
        for x in exec_moves[:100]
    ]
    exec_capsule = (
        f"CryptoCasinoMedia's Executive Moves Directory tracks {len(exec_moves):,} C-suite appointments, "
        f"CEO/CFO/CTO transitions, and leadership promotions across global iGaming operators, B2B suppliers, "
        f"and crypto gaming companies mined from {total_corpus:,} industry articles."
    )
    exec_body = f'''
    <div class="max-w-[1100px] mx-auto px-4 sm:px-6 lg:px-8 py-10 font-sans">
        <nav class="text-xs text-gray-500 mb-4 font-mono"><a href="/" class="hover:text-blue-700">Home</a> / <a href="/intelligence/" class="hover:text-blue-700">Intelligence</a> / <span class="text-gray-900">Executive Moves</span></nav>
        <div class="text-xs uppercase tracking-widest font-semibold text-blue-700 mb-2 font-mono">PROPRIETARY B2B DATABASE &bull; UPDATED {today_display.upper()}</div>
        <h1 class="text-3xl sm:text-4xl font-semibold tracking-tight text-gray-900 mb-4">iGaming &amp; Crypto C-Suite Executive Moves Directory (2014–2026)</h1>
        <section class="mb-8 p-6 bg-blue-50/70 border-l-4 border-blue-700 rounded-r-lg">
            <h2 class="text-xs uppercase tracking-widest font-semibold text-blue-900 mb-2">Executive Summary</h2>
            <p class="text-sm sm:text-base text-gray-900 leading-relaxed m-0">{html_lib.escape(exec_capsule)}</p>
            <div class="mt-3 flex flex-wrap gap-3 text-xs font-mono">
                <a href="/intelligence/executive-moves/data.csv" class="text-blue-700 hover:underline">Download CSV &darr;</a>
                <a href="/intelligence/executive-moves/data.json" class="text-blue-700 hover:underline">JSON Feed</a>
                <a href="/api/v1/exec-moves/" class="text-blue-700 hover:underline">REST API: /api/v1/exec-moves/</a>
            </div>
        </section>
        <section class="mb-10">
            <h2 class="text-xl font-semibold text-gray-900 mb-3">Latest C-Suite Appointments &amp; Leadership Changes (Most Recent 100)</h2>
            {html_table(["Date", "Role", "Company / Entity", "Announcement"], exec_rows, raw_cols={3})}
        </section>
    </div>'''
    save_static_bundle(
        os.path.join(INTEL_DIR, "executive-moves"),
        header_html,
        footer_html,
        path="/intelligence/executive-moves/",
        title="iGaming & Crypto C-Suite Executive Moves Directory (2014–2026) | CryptoCasinoMedia",
        description=exec_capsule,
        body_html=exec_body,
        schema_obj={
            "@context": "https://schema.org",
            "@type": "Dataset",
            "name": "iGaming & Crypto C-Suite Executive Moves Directory (2014-2026)",
            "description": exec_capsule,
            "url": f"{BASE_URL}/intelligence/executive-moves/",
            "dateModified": today_iso,
            "license": "https://creativecommons.org/licenses/by/4.0/",
            "creator": {"@type": "Organization", "name": "CryptoCasinoMedia", "url": BASE_URL},
        },
        json_obj={"url": f"{BASE_URL}/intelligence/executive-moves/", "updatedAt": today_iso, "totalExtracted": len(exec_moves), "items": exec_moves[:150]},
        md_text=f"# iGaming & Crypto C-Suite Executive Moves Directory (2014–2026)\n\n{exec_capsule}\n\n- **CSV**: {BASE_URL}/intelligence/executive-moves/data.csv\n- **REST API**: `{BASE_URL}/api/v1/exec-moves/`\n\n## Latest 40 Leadership Appointments\n" + md_table(["Date", "Role", "Company", "Announcement"], [[x["date"], x["role"], x["company"], f"[{x['title']}]({x['url']})"] for x in exec_moves[:40]]) + "\n",
        csv_headers=["date", "role", "company", "category", "title", "url"],
        csv_rows=[[x["date"], x["role"], x["company"], x["category"], x["title"], x["url"]] for x in exec_moves[:1000]],
    )

    # 1d. B2B Partnerships & Market Entries Matrix
    part_rows = [
        [p["date"], p["entities"], p["category"], f'<a href="{p["url"]}" class="text-blue-700 hover:underline">{html_lib.escape(p["title"])}</a>']
        for p in partnerships[:100]
    ]
    part_capsule = (
        f"CryptoCasinoMedia's B2B Partnerships & Market Entry Matrix indexes {len(partnerships):,} operator-supplier "
        f"integrations, content distribution agreements, sponsorships, and regulated market launches across {total_corpus:,} articles."
    )
    part_body = f'''
    <div class="max-w-[1100px] mx-auto px-4 sm:px-6 lg:px-8 py-10 font-sans">
        <nav class="text-xs text-gray-500 mb-4 font-mono"><a href="/" class="hover:text-blue-700">Home</a> / <a href="/intelligence/" class="hover:text-blue-700">Intelligence</a> / <span class="text-gray-900">B2B Partnerships</span></nav>
        <div class="text-xs uppercase tracking-widest font-semibold text-blue-700 mb-2 font-mono">PROPRIETARY B2B DATABASE &bull; UPDATED {today_display.upper()}</div>
        <h1 class="text-3xl sm:text-4xl font-semibold tracking-tight text-gray-900 mb-4">iGaming &amp; Crypto B2B Partnerships &amp; Market Entry Matrix (2014–2026)</h1>
        <section class="mb-8 p-6 bg-blue-50/70 border-l-4 border-blue-700 rounded-r-lg">
            <h2 class="text-xs uppercase tracking-widest font-semibold text-blue-900 mb-2">Executive Summary</h2>
            <p class="text-sm sm:text-base text-gray-900 leading-relaxed m-0">{html_lib.escape(part_capsule)}</p>
            <div class="mt-3 flex flex-wrap gap-3 text-xs font-mono">
                <a href="/intelligence/partnerships/data.csv" class="text-blue-700 hover:underline">Download CSV &darr;</a>
                <a href="/intelligence/partnerships/data.json" class="text-blue-700 hover:underline">JSON Feed</a>
            </div>
        </section>
        <section class="mb-10">
            <h2 class="text-xl font-semibold text-gray-900 mb-3">Latest B2B Partnerships, Integrations &amp; Market Launches (Most Recent 100)</h2>
            {html_table(["Date", "Entities", "Vertical", "Announcement"], part_rows, raw_cols={3})}
        </section>
    </div>'''
    save_static_bundle(
        os.path.join(INTEL_DIR, "partnerships"),
        header_html,
        footer_html,
        path="/intelligence/partnerships/",
        title="iGaming & Crypto B2B Partnerships & Market Entry Matrix (2014–2026) | CryptoCasinoMedia",
        description=part_capsule,
        body_html=part_body,
        schema_obj={
            "@context": "https://schema.org",
            "@type": "Dataset",
            "name": "iGaming & Crypto B2B Partnerships & Market Entry Matrix (2014-2026)",
            "description": part_capsule,
            "url": f"{BASE_URL}/intelligence/partnerships/",
            "dateModified": today_iso,
            "license": "https://creativecommons.org/licenses/by/4.0/",
            "creator": {"@type": "Organization", "name": "CryptoCasinoMedia", "url": BASE_URL},
        },
        json_obj={"url": f"{BASE_URL}/intelligence/partnerships/", "updatedAt": today_iso, "totalExtracted": len(partnerships), "items": partnerships[:150]},
        md_text=f"# iGaming & Crypto B2B Partnerships & Market Entry Matrix (2014–2026)\n\n{part_capsule}\n\n- **CSV**: {BASE_URL}/intelligence/partnerships/data.csv\n\n## Latest 40 Partnerships & Launches\n" + md_table(["Date", "Entities", "Vertical", "Announcement"], [[p["date"], p["entities"], p["category"], f"[{p['title']}]({p['url']})"] for p in partnerships[:40]]) + "\n",
        csv_headers=["date", "entities", "category", "title", "url"],
        csv_rows=[[p["date"], p["entities"], p["category"], p["title"], p["url"]] for p in partnerships[:1000]],
    )

    # =========================================================================
    # PRODUCT 2: 13-YEAR LONGITUDINAL "CCM INDUSTRY PULSE INDEX" (2014-2026)
    # =========================================================================
    print("[4/6] Generating 13-Year CCM Industry Pulse Index (2014-2026)...")
    years_sorted = sorted(year_totals.keys())
    pulse_rows_json = []
    pulse_csv_rows = []
    series_payments = {"Bitcoin (BTC)": [], "Stablecoins (USDT/USDC)": [], "Ethereum": [], "Solana": []}
    series_verticals = {"Sportsbook": [], "Crypto Casinos": [], "Prediction Markets": [], "Sweepstakes": [], "Regulation/Enforcement": []}

    for y in years_sorted:
        tot = max(year_totals[y], 1)
        tc = year_topic_counts[y]
        pcts = {k: round((tc[k] / tot) * 100.0, 2) for k in PULSE_TOPICS}
        series_payments["Bitcoin (BTC)"].append(pcts["bitcoin"])
        series_payments["Stablecoins (USDT/USDC)"].append(pcts["stablecoins"])
        series_payments["Ethereum"].append(pcts["ethereum"])
        series_payments["Solana"].append(pcts["solana"])
        series_verticals["Sportsbook"].append(pcts["sportsbook"])
        series_verticals["Crypto Casinos"].append(pcts["crypto_casinos"])
        series_verticals["Prediction Markets"].append(pcts["prediction_markets"])
        series_verticals["Sweepstakes"].append(pcts["sweepstakes"])
        series_verticals["Regulation/Enforcement"].append(pcts["regulation_enforcement"])
        row_obj = {"year": int(y), "articlesIndexed": tot, "sharePct": pcts, "counts": {k: tc[k] for k in PULSE_TOPICS}}
        pulse_rows_json.append(row_obj)
        pulse_csv_rows.append([
            y, tot, pcts["bitcoin"], pcts["stablecoins"], pcts["ethereum"], pcts["solana"],
            pcts["sportsbook"], pcts["crypto_casinos"], pcts["prediction_markets"], pcts["sweepstakes"], pcts["regulation_enforcement"]
        ])

    pulse_api_path = os.path.join(DATA_DIR, "ccm_industry_pulse_index.json")
    with open(pulse_api_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "name": "CCM Industry Pulse Index (2014-2026)",
                "updatedAt": today_iso,
                "totalCorpusArticles": total_corpus,
                "years": pulse_rows_json,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )

    p2026 = pulse_rows_json[-1]["sharePct"] if pulse_rows_json else {}
    pulse_capsule = (
        f"The CCM Industry Pulse Index measures 13-year longitudinal topic share (2014–2026) across "
        f"{total_corpus:,} B2B iGaming and crypto articles. In 2026 ({articles_2026_total:,} articles indexed), "
        f"prediction markets reached {p2026.get('prediction_markets', 0)}% share of voice, stablecoins "
        f"{p2026.get('stablecoins', 0)}%, and regulatory/enforcement coverage {p2026.get('regulation_enforcement', 0)}%."
    )
    svg_payments = render_svg_multi_line(years_sorted, series_payments, "Crypto Payment Rails Share of Voice (2014–2026)")
    svg_verticals = render_svg_multi_line(years_sorted, series_verticals, "iGaming Verticals & Regulation Share of Voice (2014–2026)")
    pulse_table_rows = [
        [
            str(r["year"]),
            f"{r['articlesIndexed']:,}",
            f"{r['sharePct']['bitcoin']}%",
            f"{r['sharePct']['stablecoins']}%",
            f"{r['sharePct']['solana']}%",
            f"{r['sharePct']['sportsbook']}%",
            f"{r['sharePct']['prediction_markets']}%",
            f"{r['sharePct']['sweepstakes']}%",
            f"{r['sharePct']['regulation_enforcement']}%",
        ]
        for r in reversed(pulse_rows_json)
    ]
    pulse_body = f'''
    <div class="max-w-[1100px] mx-auto px-4 sm:px-6 lg:px-8 py-10 font-sans">
        <nav class="text-xs text-gray-500 mb-4 font-mono"><a href="/" class="hover:text-blue-700">Home</a> / <a href="/intelligence/" class="hover:text-blue-700">Intelligence</a> / <span class="text-gray-900">CCM Industry Pulse Index</span></nav>
        <div class="text-xs uppercase tracking-widest font-semibold text-blue-700 mb-2 font-mono">13-YEAR LONGITUDINAL BENCHMARK &bull; {total_corpus:,} ARTICLES</div>
        <h1 class="text-3xl sm:text-4xl font-semibold tracking-tight text-gray-900 mb-4">CCM Industry Pulse Index (2014–2026): 13-Year Crypto Gambling &amp; iGaming Share of Voice</h1>
        <section class="mb-8 p-6 bg-blue-50/70 border-l-4 border-blue-700 rounded-r-lg">
            <h2 class="text-xs uppercase tracking-widest font-semibold text-blue-900 mb-2">Key Findings (2014–2026)</h2>
            <p class="text-sm sm:text-base text-gray-900 leading-relaxed m-0">{html_lib.escape(pulse_capsule)}</p>
            <div class="mt-3 flex flex-wrap gap-3 text-xs font-mono">
                <a href="/intelligence/industry-pulse-index/data.csv" class="text-blue-700 hover:underline">Download 13-Year CSV &darr;</a>
                <a href="/intelligence/industry-pulse-index/data.json" class="text-blue-700 hover:underline">JSON Feed</a>
                <a href="/api/v1/pulse-index/" class="text-blue-700 hover:underline">REST API: /api/v1/pulse-index/</a>
            </div>
        </section>
        {svg_payments}
        {svg_verticals}
        <section class="mb-10">
            <h2 class="text-xl font-semibold text-gray-900 mb-3">Annual Topic Share Breakdown (2014–2026)</h2>
            {html_table(["Year", "Articles", "BTC %", "Stablecoins %", "Solana %", "Sportsbook %", "Prediction Mkts %", "Sweepstakes %", "Regulation %"], pulse_table_rows)}
        </section>
    </div>'''
    save_static_bundle(
        os.path.join(INTEL_DIR, "industry-pulse-index"),
        header_html,
        footer_html,
        path="/intelligence/industry-pulse-index/",
        title="CCM Industry Pulse Index (2014–2026): 13-Year Crypto & iGaming Benchmark | CryptoCasinoMedia",
        description=pulse_capsule,
        body_html=pulse_body,
        schema_obj={
            "@context": "https://schema.org",
            "@type": "Dataset",
            "name": "CCM Industry Pulse Index (2014-2026)",
            "description": pulse_capsule,
            "temporalCoverage": "2014/2026",
            "url": f"{BASE_URL}/intelligence/industry-pulse-index/",
            "dateModified": today_iso,
            "license": "https://creativecommons.org/licenses/by/4.0/",
            "creator": {"@type": "Organization", "name": "CryptoCasinoMedia", "url": BASE_URL},
        },
        json_obj={"url": f"{BASE_URL}/intelligence/industry-pulse-index/", "updatedAt": today_iso, "totalCorpusArticles": total_corpus, "years": pulse_rows_json},
        md_text=f"# CCM Industry Pulse Index (2014–2026)\n\n{pulse_capsule}\n\n- **CSV**: {BASE_URL}/intelligence/industry-pulse-index/data.csv\n- **REST API**: `{BASE_URL}/api/v1/pulse-index/`\n\n" + md_table(["Year", "Articles", "BTC %", "Stablecoins %", "Solana %", "Sportsbook %", "Prediction Mkts %", "Sweepstakes %", "Regulation %"], pulse_table_rows) + "\n",
        csv_headers=["year", "articles_indexed", "bitcoin_pct", "stablecoins_pct", "ethereum_pct", "solana_pct", "sportsbook_pct", "crypto_casinos_pct", "prediction_markets_pct", "sweepstakes_pct", "regulation_enforcement_pct"],
        csv_rows=pulse_csv_rows,
    )

    # /intelligence/ Master Hub
    intel_cards = [
        ("M&A & Funding Deal Database", f"{len(ma_deals):,} Deals Extracted", "/intelligence/ma-deals/", ma_capsule),
        ("Regulatory Fines, Bans & Lawsuits Log", f"{len(enforcement_logs):,} Actions Logged", "/intelligence/regulatory-enforcement/", enf_capsule),
        ("C-Suite Executive Moves Directory", f"{len(exec_moves):,} Leadership Moves", "/intelligence/executive-moves/", exec_capsule),
        ("B2B Partnerships & Market Entry Matrix", f"{len(partnerships):,} Deals & Launches", "/intelligence/partnerships/", part_capsule),
        ("CCM Industry Pulse Index (2014–2026)", f"13-Year Longitudinal Index", "/intelligence/industry-pulse-index/", pulse_capsule),
        ("2026 Annual & Q4 Research Reports", f"{articles_2026_total:,} Articles Analyzed", "/reports/", "State of Crypto Gambling & iGaming 2026 Annual & Q4 Quarterly Reports."),
    ]
    intel_hub_body = f'''
    <div class="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-10 font-sans">
        <div class="mb-8 border-b border-gray-200 pb-6">
            <div class="text-xs uppercase tracking-widest font-semibold text-blue-700 mb-2 font-mono">PROPRIETARY 65,037-ARTICLE INTELLIGENCE SUITE</div>
            <h1 class="text-3xl sm:text-4xl font-semibold tracking-tight text-gray-900 mb-3">CryptoCasinoMedia B2B Intelligence Databases &amp; Industry Index</h1>
            <p class="text-gray-600 text-base max-w-3xl leading-relaxed">
                Structured first-party databases mined directly from CryptoCasinoMedia&apos;s 13-year, {total_corpus:,}-article iGaming and crypto gambling archive. Available in HTML, CSV, JSON, Markdown, REST API, and MCP.
            </p>
        </div>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-5 mb-10">
            {"".join(f'<a href="{u}" class="block p-6 bg-white border border-gray-200 rounded-sm hover:border-blue-600 transition-colors"><div class="text-[11px] uppercase tracking-wider font-mono text-blue-700 font-semibold mb-1.5">{html_lib.escape(badge)}</div><h2 class="text-xl font-semibold text-gray-900 mb-2">{html_lib.escape(t)}</h2><p class="text-xs text-gray-600 leading-relaxed">{html_lib.escape(desc)}</p></a>' for t, badge, u, desc in intel_cards)}
        </div>
        <div class="border-t border-gray-200 pt-6 flex flex-wrap items-center justify-between gap-4 text-xs text-gray-500 font-mono">
            <span>Updated: {today_display} &bull; Open License: CC-BY-4.0</span>
            <div class="flex items-center gap-3">
                <a href="/open-data/" class="text-blue-700 hover:underline">Open Research Data Bundle &rarr;</a>
                <span>&middot;</span>
                <a href="/api/v1/intelligence/" class="hover:text-blue-700">REST API</a>
            </div>
        </div>
    </div>'''
    save_static_bundle(
        INTEL_DIR,
        header_html,
        footer_html,
        path="/intelligence/",
        title="B2B iGaming & Crypto Intelligence Databases (65,000+ Articles) | CryptoCasinoMedia",
        description=f"Structured M&A deals, regulatory enforcement logs, C-suite executive moves, B2B partnerships, and 13-year Industry Pulse Index mined from {total_corpus:,} articles.",
        body_html=intel_hub_body,
        schema_obj={"@context": "https://schema.org", "@type": "DataCatalog", "name": "CryptoCasinoMedia B2B Intelligence Databases", "url": f"{BASE_URL}/intelligence/", "dateModified": today_iso},
        json_obj={"url": f"{BASE_URL}/intelligence/", "updatedAt": today_iso, "totalCorpusArticles": total_corpus, "databases": [{"title": t, "badge": b, "url": f"{BASE_URL}{u}"} for t, b, u, _ in intel_cards]},
        md_text="# CryptoCasinoMedia B2B Intelligence Databases\n\n" + "\n".join(f"- [{t}]({BASE_URL}{u}) — {b}" for t, b, u, _ in intel_cards) + "\n",
    )

    # =========================================================================
    # PRODUCT 3: ENTITY CO-OCCURRENCE GRAPH -> 101 /companies/<slug>/ PAGES
    # =========================================================================
    print("[5/6] Writing Entity Co-Occurrence Graph and enriching 101 /companies/ pages...")
    ent_by_slug = {e["slug"]: e for e, _ in entities}
    coocc_export = {}
    comp_html_enriched = 0
    for slug, counter in cooccurrence.items():
        top_pairs = [
            {
                "slug": other,
                "name": ent_by_slug[other]["name"],
                "role": ent_by_slug[other].get("role", ""),
                "coMentions": cnt,
                "hubUrl": f"{BASE_URL}/companies/{other}/",
            }
            for other, cnt in counter.most_common(10)
            if other in ent_by_slug
        ]
        coocc_export[slug] = top_pairs

        # Inject into /companies/<slug>/data.json, index.md, index.html
        c_dir = os.path.join(COMPANIES_DIR, slug)
        if not os.path.isdir(c_dir) or not top_pairs:
            continue
        c_json = os.path.join(c_dir, "data.json")
        if os.path.exists(c_json):
            with open(c_json, "r", encoding="utf-8") as f:
                cd = json.load(f)
            cd["coMentionedEntities"] = top_pairs
            with open(c_json, "w", encoding="utf-8") as f:
                json.dump(cd, f, indent=2, ensure_ascii=False)

        c_md = os.path.join(c_dir, "index.md")
        if os.path.exists(c_md):
            with open(c_md, "r", encoding="utf-8") as f:
                md_c = f.read()
            md_section = (
                f"{COOCC_START}\n## Top Co-Mentioned Partners, Competitors & Ecosystem Entities ({total_corpus:,}-Article Corpus)\n"
                + md_table(["Entity", "Role", "Co-Mentions", "Hub"], [[p["name"], p["role"], str(p["coMentions"]), f"[Hub]({p['hubUrl']})"] for p in top_pairs])
                + f"\n{COOCC_END}"
            )
            if COOCC_START in md_c and COOCC_END in md_c:
                md_c = re.sub(re.escape(COOCC_START) + r".*?" + re.escape(COOCC_END), lambda _: md_section, md_c, flags=re.S)
            else:
                md_c = md_c.rstrip() + "\n\n" + md_section + "\n"
            with open(c_md, "w", encoding="utf-8") as f:
                f.write(md_c)

        c_html = os.path.join(c_dir, "index.html")
        if os.path.exists(c_html):
            with open(c_html, "r", encoding="utf-8") as f:
                hc = f.read()
            rows_h = [
                [f'<a href="/companies/{p["slug"]}/" class="text-blue-700 hover:underline font-medium">{html_lib.escape(p["name"])}</a>', html_lib.escape(p["role"]), f"{p['coMentions']:,}"]
                for p in top_pairs
            ]
            html_block = (
                f"{COOCC_START}\n"
                f'<section aria-label="Co-Mentioned Entities" class="mt-8 mb-8">'
                f'<h2 class="text-xl font-semibold text-gray-900 mb-3">Top Co-Mentioned Partners, Competitors &amp; Ecosystem Entities ({total_corpus:,}-Article Corpus)</h2>'
                f'{html_table(["Entity", "Sector / Role", "Shared Articles"], rows_h, raw_cols={0})}'
                f"</section>\n{COOCC_END}"
            )
            if COOCC_START in hc and COOCC_END in hc:
                hc = re.sub(re.escape(COOCC_START) + r".*?" + re.escape(COOCC_END), lambda _: html_block, hc, flags=re.S)
                comp_html_enriched += 1
            elif "</main>" in hc:
                hc = hc.replace("</main>", f'<div class="max-w-[1100px] mx-auto px-4 sm:px-6 lg:px-8">{html_block}</div>\n</main>', 1)
                comp_html_enriched += 1
            with open(c_html, "w", encoding="utf-8") as f:
                f.write(hc)

    with open(os.path.join(DATA_DIR, "entity_cooccurrence_graph.json"), "w", encoding="utf-8") as f:
        json.dump({"updatedAt": today_iso, "totalCorpusArticles": total_corpus, "graph": coocc_export}, f, indent=2, ensure_ascii=False)
    print(f"      Enriched {comp_html_enriched} /companies/ HTML pages with Co-Occurrence Relationship Graph.")

    # =========================================================================
    # PRODUCT 4: STATE OF CRYPTO GAMBLING & IGAMING 2026 ANNUAL & Q4 REPORTS
    # =========================================================================
    print("[6/6] Generating 2026 Annual & Q4 Research Reports + /open-data/ Bundle...")
    top20_ents_2026 = entity_2026_counts.most_common(20)
    top15_states_2026 = state_2026_counts.most_common(15)
    deals_2026 = [d for d in disclosed_deals if d["date"].startswith("2026")][:15]

    rep_capsule = (
        f"CryptoCasinoMedia's State of Crypto Gambling & iGaming 2026 Annual Report synthesizes {articles_2026_total:,} "
        f"verified industry announcements published in 2026 (within our {total_corpus:,}-article longitudinal archive). "
        f"Top covered entities include {', '.join(e for e, _ in top20_ents_2026[:5])}, with {len([d for d in ma_deals if d['date'].startswith('2026')]):,} "
        f"M&A/funding events and {len([e for e in enforcement_logs if e['date'].startswith('2026')]):,} regulatory actions logged in 2026."
    )
    rep_body = f'''
    <div class="max-w-[1100px] mx-auto px-4 sm:px-6 lg:px-8 py-10 font-sans">
        <nav class="text-xs text-gray-500 mb-4 font-mono"><a href="/" class="hover:text-blue-700">Home</a> / <a href="/reports/" class="hover:text-blue-700">Reports</a> / <span class="text-gray-900">2026 Annual Report</span></nav>
        <div class="text-xs uppercase tracking-widest font-semibold text-blue-700 mb-2 font-mono">ORIGINAL RESEARCH REPORT &bull; {articles_2026_total:,} ARTICLES ANALYZED</div>
        <h1 class="text-3xl sm:text-4xl font-semibold tracking-tight text-gray-900 mb-4">State of Crypto Gambling &amp; iGaming: 2026 Annual Intelligence Report</h1>
        <section class="mb-8 p-6 bg-blue-50/70 border-l-4 border-blue-700 rounded-r-lg">
            <h2 class="text-xs uppercase tracking-widest font-semibold text-blue-900 mb-2">Executive Findings</h2>
            <p class="text-sm sm:text-base text-gray-900 leading-relaxed m-0">{html_lib.escape(rep_capsule)}</p>
        </section>
        <section class="mb-8">
            <h2 class="text-xl font-semibold text-gray-900 mb-3">2026 Quarterly Coverage Volume</h2>
            {html_table(["Quarter", "Indexed Articles"], [[q, f"{q2026_counts.get(q, 0):,}"] for q in ["Q1 2026", "Q2 2026", "Q3 2026", "Q4 2026"]])}
        </section>
        <section class="mb-8">
            <h2 class="text-xl font-semibold text-gray-900 mb-3">Top 20 Most-Covered Companies &amp; Assets in 2026</h2>
            {html_table(["Rank", "Entity", "2026 Mentions"], [[str(i), e, f"{c:,}"] for i, (e, c) in enumerate(top20_ents_2026, 1)])}
        </section>
        <section class="mb-8">
            <h2 class="text-xl font-semibold text-gray-900 mb-3">Top 15 U.S. States by 2026 Regulatory &amp; Market News Volume</h2>
            {html_table(["Rank", "State", "2026 Articles"], [[str(i), s, f"{c:,}"] for i, (s, c) in enumerate(top15_states_2026, 1)])}
        </section>
        <section class="mb-8">
            <h2 class="text-xl font-semibold text-gray-900 mb-3">Largest Disclosed 2026 Deals &amp; Funding Rounds</h2>
            {html_table(["Date", "Entities", "Value", "Headline"], [[d["date"], d["entities"], d["amountLabel"], f'<a href="{d["url"]}" class="text-blue-700 hover:underline">{html_lib.escape(d["title"])}</a>'] for d in deals_2026], raw_cols={3})}
        </section>
    </div>'''
    save_static_bundle(
        os.path.join(REPORTS_DIR, "state-of-crypto-gambling-2026"),
        header_html,
        footer_html,
        path="/reports/state-of-crypto-gambling-2026/",
        title="State of Crypto Gambling & iGaming: 2026 Annual Report | CryptoCasinoMedia",
        description=rep_capsule,
        body_html=rep_body,
        schema_obj={"@context": "https://schema.org", "@type": "Report", "name": "State of Crypto Gambling & iGaming: 2026 Annual Report", "description": rep_capsule, "url": f"{BASE_URL}/reports/state-of-crypto-gambling-2026/", "dateModified": today_iso, "author": {"@type": "Organization", "name": "CryptoCasinoMedia", "url": BASE_URL}},
        json_obj={"url": f"{BASE_URL}/reports/state-of-crypto-gambling-2026/", "updatedAt": today_iso, "articles2026": articles_2026_total, "quarterly": dict(q2026_counts), "top20Entities": [{"entity": e, "mentions2026": c} for e, c in top20_ents_2026], "top15States": [{"state": s, "articles2026": c} for s, c in top15_states_2026], "largest2026Deals": deals_2026},
        md_text=f"# State of Crypto Gambling & iGaming: 2026 Annual Report\n\n{rep_capsule}\n\n## Top 20 Entities in 2026\n" + md_table(["Rank", "Entity", "2026 Mentions"], [[str(i), e, f"{c:,}"] for i, (e, c) in enumerate(top20_ents_2026, 1)]) + "\n",
    )

    # Q4 2026 Quarterly Report
    q4_cnt = len(articles_2026_q4)
    q4_capsule = (
        f"CryptoCasinoMedia's Q4 2026 Crypto Gambling & iGaming Quarterly Briefing analyzes {q4_cnt:,} articles "
        f"published between October 1 and December 21, 2026, highlighting prediction-market regulatory battles, "
        f"stablecoin settlement milestones, and year-end M&A activity."
    )
    q4_body = f'''
    <div class="max-w-[1100px] mx-auto px-4 sm:px-6 lg:px-8 py-10 font-sans">
        <nav class="text-xs text-gray-500 mb-4 font-mono"><a href="/" class="hover:text-blue-700">Home</a> / <a href="/reports/" class="hover:text-blue-700">Reports</a> / <span class="text-gray-900">Q4 2026 Briefing</span></nav>
        <div class="text-xs uppercase tracking-widest font-semibold text-blue-700 mb-2 font-mono">QUARTERLY BRIEFING &bull; {q4_cnt:,} Q4 ARTICLES</div>
        <h1 class="text-3xl sm:text-4xl font-semibold tracking-tight text-gray-900 mb-4">State of Crypto Gambling &amp; iGaming: Q4 2026 Quarterly Briefing</h1>
        <section class="mb-8 p-6 bg-blue-50/70 border-l-4 border-blue-700 rounded-r-lg">
            <h2 class="text-xs uppercase tracking-widest font-semibold text-blue-900 mb-2">Quarter Highlights</h2>
            <p class="text-sm sm:text-base text-gray-900 leading-relaxed m-0">{html_lib.escape(q4_capsule)}</p>
        </section>
        <section class="mb-8">
            <h2 class="text-xl font-semibold text-gray-900 mb-3">Latest Q4 2026 Market &amp; Wire Releases (Top 50)</h2>
            {html_table(["Date", "Category", "Headline"], [[d, c, f'<a href="{u}" class="text-blue-700 hover:underline">{html_lib.escape(t)}</a>'] for d, t, c, u, _ in articles_2026_q4[:50]], raw_cols={2})}
        </section>
    </div>'''
    save_static_bundle(
        os.path.join(REPORTS_DIR, "state-of-crypto-gambling-2026-q4"),
        header_html,
        footer_html,
        path="/reports/state-of-crypto-gambling-2026-q4/",
        title="State of Crypto Gambling & iGaming: Q4 2026 Briefing | CryptoCasinoMedia",
        description=q4_capsule,
        body_html=q4_body,
        schema_obj={"@context": "https://schema.org", "@type": "Report", "name": "State of Crypto Gambling & iGaming: Q4 2026 Quarterly Briefing", "description": q4_capsule, "url": f"{BASE_URL}/reports/state-of-crypto-gambling-2026-q4/", "dateModified": today_iso},
        json_obj={"url": f"{BASE_URL}/reports/state-of-crypto-gambling-2026-q4/", "updatedAt": today_iso, "q4ArticlesCount": q4_cnt, "latestItems": [{"date": d, "category": c, "title": t, "url": u} for d, t, c, u, _ in articles_2026_q4[:100]]},
        md_text=f"# State of Crypto Gambling & iGaming: Q4 2026 Quarterly Briefing\n\n{q4_capsule}\n\n" + md_table(["Date", "Category", "Headline"], [[d, c, f"[{t}]({u})"] for d, t, c, u, _ in articles_2026_q4[:40]]) + "\n",
    )

    # /reports/ Hub
    reports_hub_body = f'''
    <div class="max-w-[1100px] mx-auto px-4 sm:px-6 lg:px-8 py-10 font-sans">
        <div class="text-xs uppercase tracking-widest font-semibold text-blue-700 mb-2 font-mono">ORIGINAL RESEARCH &bull; {total_corpus:,}-ARTICLE CORPUS</div>
        <h1 class="text-3xl sm:text-4xl font-semibold tracking-tight text-gray-900 mb-4">CryptoCasinoMedia Research Reports (2026)</h1>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-5 mt-6">
            <a href="/reports/state-of-crypto-gambling-2026/" class="block p-6 bg-white border border-gray-200 rounded-sm hover:border-blue-600"><div class="text-xs font-mono text-blue-700 font-semibold mb-1">ANNUAL REPORT &bull; {articles_2026_total:,} ARTICLES</div><h2 class="text-xl font-semibold text-gray-900 mb-2">State of Crypto Gambling &amp; iGaming: 2026 Annual Report</h2><p class="text-xs text-gray-600">{html_lib.escape(rep_capsule)}</p></a>
            <a href="/reports/state-of-crypto-gambling-2026-q4/" class="block p-6 bg-white border border-gray-200 rounded-sm hover:border-blue-600"><div class="text-xs font-mono text-blue-700 font-semibold mb-1">QUARTERLY BRIEFING &bull; {q4_cnt:,} ARTICLES</div><h2 class="text-xl font-semibold text-gray-900 mb-2">State of Crypto Gambling &amp; iGaming: Q4 2026 Briefing</h2><p class="text-xs text-gray-600">{html_lib.escape(q4_capsule)}</p></a>
        </div>
    </div>'''
    save_static_bundle(
        REPORTS_DIR,
        header_html,
        footer_html,
        path="/reports/",
        title="Crypto Gambling & iGaming Research Reports (2026) | CryptoCasinoMedia",
        description="Original annual and quarterly B2B research reports synthesized from CryptoCasinoMedia's 65,000+ article archive.",
        body_html=reports_hub_body,
        schema_obj={"@context": "https://schema.org", "@type": "CollectionPage", "name": "CryptoCasinoMedia Research Reports", "url": f"{BASE_URL}/reports/", "dateModified": today_iso},
        json_obj={"url": f"{BASE_URL}/reports/", "updatedAt": today_iso, "reports": [f"{BASE_URL}/reports/state-of-crypto-gambling-2026/", f"{BASE_URL}/reports/state-of-crypto-gambling-2026-q4/"]},
        md_text=f"# CryptoCasinoMedia Research Reports\n\n- [2026 Annual Report]({BASE_URL}/reports/state-of-crypto-gambling-2026/)\n- [Q4 2026 Quarterly Briefing]({BASE_URL}/reports/state-of-crypto-gambling-2026-q4/)\n",
    )

    # =========================================================================
    # PRODUCT 5: OPEN RESEARCH DATASET BUNDLE (open-data/ + /open-data/)
    # =========================================================================
    os.makedirs(OPEN_DATA_REPO_DIR, exist_ok=True)
    os.makedirs(OPEN_DATA_WEB_DIR, exist_ok=True)
    exports = [
        ("ccm_industry_pulse_index_2014_2026.csv", os.path.join(INTEL_DIR, "industry-pulse-index", "data.csv")),
        ("ccm_ma_deals.csv", os.path.join(INTEL_DIR, "ma-deals", "data.csv")),
        ("ccm_regulatory_enforcement.csv", os.path.join(INTEL_DIR, "regulatory-enforcement", "data.csv")),
        ("ccm_executive_moves.csv", os.path.join(INTEL_DIR, "executive-moves", "data.csv")),
        ("ccm_partnerships.csv", os.path.join(INTEL_DIR, "partnerships", "data.csv")),
        ("ccm_entity_cooccurrence_graph.json", os.path.join(DATA_DIR, "entity_cooccurrence_graph.json")),
        ("ccm_google_trends_12w.json", os.path.join(DATA_DIR, "google_trends_12w.json")),
    ]
    for fname, src in exports:
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(OPEN_DATA_REPO_DIR, fname))
            shutil.copy2(src, os.path.join(OPEN_DATA_WEB_DIR, fname))

    dataset_card = f"""---
license: cc-by-4.0
task_categories:
  - tabular-classification
  - text-retrieval
language:
  - en
tags:
  - igaming
  - crypto-casino
  - prediction-markets
  - sweepstakes
  - market-intelligence
  - finance
pretty_name: CryptoCasinoMedia 13-Year iGaming & Crypto Gambling Intelligence Dataset (2014-2026)
---

# CryptoCasinoMedia Open Research Dataset (2014–2026)

- **Publisher**: [CryptoCasinoMedia]({BASE_URL})
- **Corpus Size**: {total_corpus:,} indexed B2B iGaming, crypto casino, sportsbook, prediction market, and regulatory articles (2014–2026)
- **License**: CC-BY-4.0 (Attribution required: `Source: CryptoCasinoMedia (https://cryptocasinomedia.com)`)
- **Last Updated**: {today_iso}

## Included Files (Ready for HuggingFace Datasets, Kaggle & Academic Research)
| File | Description | Live Endpoint |
| --- | --- | --- |
| `ccm_industry_pulse_index_2014_2026.csv` | 13-year longitudinal share of voice across payment rails & verticals | {BASE_URL}/open-data/ccm_industry_pulse_index_2014_2026.csv |
| `ccm_ma_deals.csv` | {len(ma_deals):,} extracted M&A, funding & IPO transactions | {BASE_URL}/open-data/ccm_ma_deals.csv |
| `ccm_regulatory_enforcement.csv` | {len(enforcement_logs):,} regulatory fines, bans & litigation events | {BASE_URL}/open-data/ccm_regulatory_enforcement.csv |
| `ccm_executive_moves.csv` | {len(exec_moves):,} C-suite executive appointments & moves | {BASE_URL}/open-data/ccm_executive_moves.csv |
| `ccm_partnerships.csv` | {len(partnerships):,} B2B partnerships & market launches | {BASE_URL}/open-data/ccm_partnerships.csv |
| `ccm_entity_cooccurrence_graph.json` | 101-company co-occurrence relationship graph | {BASE_URL}/open-data/ccm_entity_cooccurrence_graph.json |
| `ccm_google_trends_12w.json` | Weekly 51-state live Google Trends search attention snapshot | {BASE_URL}/open-data/ccm_google_trends_12w.json |

## Citation
```bibtex
@dataset{{cryptocasinomedia_2026_intelligence,
  author       = {{CryptoCasinoMedia Research}},
  title        = {{CryptoCasinoMedia 13-Year iGaming and Crypto Gambling Intelligence Dataset (2014-2026)}},
  year         = {{2026}},
  publisher    = {{CryptoCasinoMedia}},
  url          = {{https://cryptocasinomedia.com/open-data/}}
}}
```
"""
    with open(os.path.join(OPEN_DATA_REPO_DIR, "README.md"), "w", encoding="utf-8") as f:
        f.write(dataset_card)
    with open(os.path.join(OPEN_DATA_WEB_DIR, "dataset_card.md"), "w", encoding="utf-8") as f:
        f.write(dataset_card)

    open_rows = [
        [fname, f'<a href="/open-data/{fname}" class="text-blue-700 hover:underline font-mono">Download &darr;</a>']
        for fname, _ in exports
    ]
    open_body = f'''
    <div class="max-w-[1000px] mx-auto px-4 sm:px-6 lg:px-8 py-10 font-sans">
        <div class="text-xs uppercase tracking-widest font-semibold text-blue-700 mb-2 font-mono">OPEN RESEARCH DATA &bull; CC-BY-4.0 &bull; {total_corpus:,} ARTICLES</div>
        <h1 class="text-3xl sm:text-4xl font-semibold tracking-tight text-gray-900 mb-4">CryptoCasinoMedia Open Research Datasets (HuggingFace / Kaggle Ready)</h1>
        <p class="text-sm sm:text-base text-gray-700 leading-relaxed mb-6">
            Download clean, structured CSV and JSON aggregate datasets derived from CryptoCasinoMedia&apos;s 13-year, {total_corpus:,}-article B2B iGaming and crypto gambling corpus. Free for researchers, journalists, analysts, and AI pipelines under CC-BY-4.0 with attribution to <strong>cryptocasinomedia.com</strong>.
        </p>
        {html_table(["Dataset File", "Direct Download"], open_rows, raw_cols={1})}
        <div class="mt-6 text-xs font-mono text-gray-500">
            Dataset Card: <a href="/open-data/dataset_card.md" class="text-blue-700 hover:underline">/open-data/dataset_card.md</a> &middot;
            REST API: <a href="/api/v1/intelligence/" class="text-blue-700 hover:underline">/api/v1/intelligence/</a>
        </div>
    </div>'''
    save_static_bundle(
        OPEN_DATA_WEB_DIR,
        header_html,
        footer_html,
        path="/open-data/",
        title="Open Research Datasets (CSV/JSON) — CryptoCasinoMedia",
        description=f"Free CC-BY-4.0 CSV and JSON research datasets mined from {total_corpus:,} iGaming and crypto gambling articles (2014-2026).",
        body_html=open_body,
        schema_obj={"@context": "https://schema.org", "@type": "DataCatalog", "name": "CryptoCasinoMedia Open Research Datasets", "url": f"{BASE_URL}/open-data/", "license": "https://creativecommons.org/licenses/by/4.0/", "dateModified": today_iso},
        json_obj={"url": f"{BASE_URL}/open-data/", "license": "CC-BY-4.0", "updatedAt": today_iso, "files": [f"{BASE_URL}/open-data/{fn}" for fn, _ in exports]},
        md_text=dataset_card,
    )

    print("SUCCESS: Built ALL 5 data products (/intelligence/*, 13-yr Pulse Index, 101 /companies/ Co-occurrence, /reports/*, /open-data/).")


if __name__ == "__main__":
    main()
