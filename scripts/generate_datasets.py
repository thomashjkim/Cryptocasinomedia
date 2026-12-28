#!/usr/bin/env python3
"""
generate_datasets.py
Builds first-party B2B iGaming & Crypto Casino benchmark dataset pages under /datasets/
derived strictly from the verified article corpus (data/articles_*.json + us_state_regulations.json).
Generates HTML (with Schema.org Dataset JSON-LD), data.json, index.md, and data.csv per dataset,
and safely adds the /datasets/ link under the Footer 'Sections' column without altering CSS/Top Nav.
"""

import collections
import csv
import datetime
import glob
import html as html_lib
import json
import os
import re
import sys
from urllib.parse import quote

try:
    from generate_markdown import build_agent_feedback_footer
except ImportError:
    from scripts.generate_markdown import build_agent_feedback_footer

BASE_URL = "https://cryptocasinomedia.com"
FEEDBACK_QUESTION = "Did this CryptoCasinoMedia page provide the facts and structured data (.json / .md) you needed?"
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
INDEX_DIR = os.path.join(PROJECT_ROOT, "index")
TEMPLATE_HTML = os.path.join(INDEX_DIR, "industry", "igaming", "index.html")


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
    articles.sort(key=lambda a: a.get("publishedAt", ""), reverse=True)
    return articles


def load_us_state_regs():
    fp = os.path.join(DATA_DIR, "us_state_regulations.json")
    if not os.path.exists(fp):
        return {}
    with open(fp, "r", encoding="utf-8") as f:
        return json.load(f)


def compute_corpus_stats(articles, state_regs):
    total = len(articles)
    cats = collections.Counter()
    sources = collections.Counter()
    topics = collections.Counter()
    monthly = collections.defaultdict(lambda: collections.Counter())

    payment_terms = [
        ("Bitcoin / BTC", re.compile(r"\b(bitcoin|btc)\b", re.I)),
        ("Stablecoins (USDC / USDT)", re.compile(r"\b(stablecoin|stablecoins|usdc|usdt|tether|pyusd)\b", re.I)),
        ("Ethereum / ETH", re.compile(r"\b(ethereum|eth)\b", re.I)),
        ("Solana / SOL", re.compile(r"\b(solana|sol)\b", re.I)),
        ("Layer-2 / Rollups", re.compile(r"\b(layer-?2|arbitrum|polygon|optimism|base chain|lightning network)\b", re.I)),
        ("Fast Withdrawals / Instant Payout", re.compile(r"\b(fast withdrawal|instant payout|instant settlement|same-day payout)\b", re.I)),
        ("KYC / AML / Compliance", re.compile(r"\b(kyc|aml|anti-money laundering|know your customer|geofencing)\b", re.I)),
        ("Fiat / Open Banking / Cards", re.compile(r"\b(open banking|ach|wire transfer|visa|mastercard|fiat)\b", re.I)),
    ]
    payment_counts = collections.Counter()
    payment_cat_counts = collections.Counter()

    reg_entities = [
        ("US State Regulators (NJ / PA / MI / NY / etc.)", re.compile(r"\b(new jersey|pennsylvania|michigan|ohio|massachusetts|illinois|california|new york|texas|florida|dge|pgcb|mgcb|nyseg|cftc|sec)\b", re.I)),
        ("UK Gambling Commission (UKGC)", re.compile(r"\b(ukgc|uk gambling commission)\b", re.I)),
        ("Malta Gaming Authority (MGA)", re.compile(r"\b(mga|malta gaming authority)\b", re.I)),
        ("Curacao (GCB / LOK Reform)", re.compile(r"\b(curacao|curaçao|gcb|gaming control board)\b", re.I)),
        ("EU MiCA & European Compliance", re.compile(r"\b(mica|markets in crypto-assets|european union|esma)\b", re.I)),
        ("Brazil / LATAM Regulation", re.compile(r"\b(brazil|spa|latam|colombia|argentina|peru)\b", re.I)),
        ("Ontario / Canada (AGCO / iGO)", re.compile(r"\b(ontario|agco|igaming ontario)\b", re.I)),
        ("Sweepstakes & Dual-Currency Oversight", re.compile(r"\b(sweepstakes|social casino|gold coins|sweeps coins)\b", re.I)),
    ]
    reg_counts = collections.Counter()

    operators = [
        ("Stake", re.compile(r"\bstake(?:\.com|\.us)?\b", re.I)),
        ("BetMGM", re.compile(r"\bbetmgm\b", re.I)),
        ("DraftKings", re.compile(r"\bdraftkings\b", re.I)),
        ("FanDuel", re.compile(r"\bfanduel\b", re.I)),
        ("Pragmatic Play", re.compile(r"\bpragmatic play\b", re.I)),
        ("Evolution", re.compile(r"\bevolution gaming|\bevolution\b", re.I)),
        ("Bet365", re.compile(r"\bbet365\b", re.I)),
        ("Soft2Bet", re.compile(r"\bsoft2bet\b", re.I)),
        ("Kalshi", re.compile(r"\bkalshi\b", re.I)),
        ("Polymarket", re.compile(r"\bpolymarket\b", re.I)),
        ("Caesars", re.compile(r"\bcaesars\b", re.I)),
        ("Flutter", re.compile(r"\bflutter\b", re.I)),
        ("MGM Resorts", re.compile(r"\bmgm resorts\b", re.I)),
        ("Coinbase", re.compile(r"\bcoinbase\b", re.I)),
        ("BC.Game", re.compile(r"\bbc\.?game\b", re.I)),
        ("ACR Poker", re.compile(r"\bacr poker\b", re.I)),
    ]
    operator_counts = collections.Counter()

    for a in articles:
        cat = a.get("primaryCategory") or "other"
        cats[cat] += 1
        src = a.get("sourceName") or a.get("company") or "Other"
        sources[src] += 1
        for t in (a.get("topics") or []):
            topics[t] += 1
        ym = (a.get("publishedAt") or "")[:7]
        if re.match(r"^\d{4}-\d{2}$", ym):
            monthly[ym]["total"] += 1
            monthly[ym][cat] += 1

        text = f"{a.get('title', '')} {a.get('excerpt', '')} {' '.join((a.get('body') or [])[:3])}"
        for label, rx in payment_terms:
            if rx.search(text):
                payment_counts[label] += 1
                if cat == "payments":
                    payment_cat_counts[label] += 1
        for label, rx in reg_entities:
            if rx.search(text):
                reg_counts[label] += 1
        for label, rx in operators:
            if rx.search(text):
                operator_counts[label] += 1

    # Summarize US state regulations
    state_summary = collections.Counter()
    state_rows = []
    for slug, info in sorted(state_regs.items(), key=lambda x: x[1].get("state_name", x[0])):
        oc = info.get("online_casino_status", "Unknown")
        sb = info.get("sports_betting_status", "Unknown")
        sw = info.get("sweepstakes_status", "Unknown")
        if "legal" in oc.lower() and "prohibit" not in oc.lower() and "unauthor" not in oc.lower():
            state_summary["Online Casino Legal"] += 1
        else:
            state_summary["Online Casino Restricted"] += 1
        if "legal" in sb.lower():
            state_summary["Sports Betting Legal"] += 1
        else:
            state_summary["Sports Betting Restricted"] += 1
        if "restrict" in sw.lower() or "prohibit" in sw.lower() or "ban" in sw.lower():
            state_summary["Sweepstakes Restricted"] += 1
        else:
            state_summary["Sweepstakes Permitted"] += 1
        state_rows.append({
            "state": info.get("state_name", slug),
            "code": info.get("state_code", ""),
            "online_casino": oc,
            "sports_betting": sb,
            "sweepstakes": sw,
            "url": f"{BASE_URL}/regulation/us/{slug}/",
        })

    recent_months = sorted(monthly.keys(), reverse=True)[:12]
    recent_months.reverse()

    return {
        "totalArticles": total,
        "generatedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "categories": [{"category": k, "count": v, "sharePct": round(v * 100.0 / total, 2)} for k, v in cats.most_common()],
        "topSources": [{"source": k, "count": v, "sharePct": round(v * 100.0 / total, 2)} for k, v in sources.most_common(12)],
        "topTopics": [{"topic": k, "count": v} for k, v in topics.most_common(15)],
        "monthlyTrends": [
            {
                "month": m,
                "total": monthly[m]["total"],
                "sportsbook": monthly[m]["sportsbook"],
                "crypto_casinos": monthly[m]["crypto-casinos"],
                "regulation": monthly[m]["regulation"],
                "payments": monthly[m]["payments"],
                "sweepstakes": monthly[m]["sweepstakes"],
            }
            for m in recent_months
        ],
        "paymentRails": [
            {
                "rail": label,
                "allArticleMentions": payment_counts[label],
                "allSharePct": round(payment_counts[label] * 100.0 / total, 2),
                "paymentsVerticalMentions": payment_cat_counts[label],
                "paymentsVerticalSharePct": round(payment_cat_counts[label] * 100.0 / max(1, cats["payments"]), 2),
            }
            for label, _ in payment_terms
        ],
        "regulatoryJurisdictions": [
            {
                "jurisdiction": label,
                "mentions": reg_counts[label],
                "sharePct": round(reg_counts[label] * 100.0 / total, 2),
            }
            for label, _ in sorted(reg_entities, key=lambda x: -reg_counts[x[0]])
        ],
        "operatorMomentum": [
            {
                "entity": label,
                "mentions": operator_counts[label],
                "sharePct": round(operator_counts[label] * 100.0 / total, 2),
            }
            for label, _ in sorted(operators, key=lambda x: -operator_counts[x[0]])
        ],
        "usStatesCount": len(state_rows),
        "usStateSummary": dict(state_summary),
        "usStateRows": state_rows,
    }


def extract_template_shell():
    with open(TEMPLATE_HTML, "r", encoding="utf-8") as f:
        tpl = f.read()
    head_end = tpl.index("</head>")
    main_start = tpl.index('<main id="main-content"')
    main_end = tpl.index("</main>") + len("</main>")
    body_header = tpl[head_end + len("</head>") : main_start]
    footer_tail = tpl[main_end:]
    # Ensure template footer includes Industry Data & Statistics link under Sections
    footer_tail = ensure_footer_dataset_link(footer_tail)
    return body_header, footer_tail


def ensure_footer_dataset_link(html_text):
    # Only inject inside <footer>...</footer> so body links aren't altered
    f_start = html_text.lower().find("<footer")
    if f_start == -1:
        return html_text
    f_end = html_text.lower().find("</footer>", f_start)
    if f_end == -1:
        f_end = len(html_text)
    footer_chunk = html_text[f_start:f_end]
    new_footer = footer_chunk

    if "/datasets/" not in new_footer:
        pattern_ig = re.compile(
            r'(<li\b[^>]*>\s*<a\s+href="/industry/igaming/?"[^>]*>iGaming Industry</a>\s*</li>)',
            re.I,
        )
        new_footer = pattern_ig.sub(
            r'\1\n                                <li><a href="/datasets/" class="hover:text-white transition-colors">Industry Data &amp; Statistics</a></li>',
            new_footer,
            count=1,
        )

    if "/companies/" not in new_footer:
        pattern_ds = re.compile(
            r'(<li\b[^>]*>\s*<a\s+href="/datasets/?"[^>]*>Industry Data(?:\s*&amp;\s*|\s*&\s*)Statistics</a>\s*</li>)',
            re.I,
        )
        new_footer = pattern_ds.sub(
            r'\1\n                                <li><a href="/companies/" class="hover:text-white transition-colors">Company Intelligence</a></li>',
            new_footer,
            count=1,
        )

    if new_footer == footer_chunk:
        return html_text
    return html_text[:f_start] + new_footer + html_text[f_end:]


def build_dataset_schema(page_url, title, description, updated_iso, csv_url, json_url, md_url):
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Organization",
                "@id": f"{BASE_URL}/#organization",
                "name": "CryptoCasinoMedia",
                "url": f"{BASE_URL}/",
                "logo": {"@type": "ImageObject", "url": f"{BASE_URL}/favicon.ico"},
            },
            {
                "@type": "WebPage",
                "@id": f"{page_url}#webpage",
                "url": page_url,
                "name": title,
                "description": description,
                "isPartOf": {"@id": f"{BASE_URL}/#website"},
            },
            {
                "@type": "Dataset",
                "@id": f"{page_url}#dataset",
                "name": title,
                "description": description,
                "url": page_url,
                "dateModified": updated_iso,
                "license": "https://creativecommons.org/licenses/by/4.0/",
                "creator": {"@id": f"{BASE_URL}/#organization"},
                "distribution": [
                    {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": json_url},
                    {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": csv_url},
                    {"@type": "DataDownload", "encodingFormat": "text/markdown", "contentUrl": md_url},
                ],
            },
        ],
    }


def render_page_html(body_header, footer_tail, *, path, title, description, main_html, schema_obj):
    canonical = f"{BASE_URL}{path}"
    json_url = f"{canonical}data.json"
    md_url = f"{canonical}index.md"
    esc = html_lib.escape
    head = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{esc(title)}</title>
    <meta name="description" content="{esc(description)}">
    <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">
    <meta name="googlebot" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">
    <meta name="bingbot" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">
    <link rel="canonical" href="{canonical}" id="canonical-link">
    <link rel="alternate" type="application/json" href="{json_url}">
    <link rel="alternate" type="text/markdown" href="{md_url}">
    <link rel="sitemap" type="application/xml" href="/sitemap.xml">
    <meta property="og:type" content="website">
    <meta property="og:title" content="{esc(title)}">
    <meta property="og:description" content="{esc(description)}">
    <meta property="og:url" content="{canonical}">
    <meta property="og:site_name" content="CryptoCasinoMedia">
    <meta property="og:image" content="{BASE_URL}/og-image.jpg">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:title" content="{esc(title)}">
    <meta name="twitter:description" content="{esc(description)}">
    <meta name="twitter:image" content="{BASE_URL}/og-image.jpg">
    <meta name="twitter:site" content="@CryptoCasinoM">
    <script type="application/ld+json">{json.dumps(schema_obj, ensure_ascii=False)}</script>
    <script async src="https://www.googletagmanager.com/gtag/js?id=G-248GHH3FQZ"></script>
    <script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','G-248GHH3FQZ');</script>
    <script>window.va=window.va||function(){{(window.vaq=window.vaq||[]).push(arguments);}};</script>
    <script defer src="/_vercel/insights/script.js"></script>
    <script defer src="/js/view-switcher.js"></script>
    <link rel="stylesheet" href="/tailwind.css">
    <style>body {{ font-family: 'Inter', system-ui, -apple-system, sans-serif; }}</style>
    <link rel="icon" type="image/x-icon" href="/favicon.ico">
</head>"""
    return (
        head
        + body_header
        + f'<main id="main-content" class="flex-grow">{main_html}</main>'
        + footer_tail
    )


def html_table(headers, rows):
    ths = "".join(
        f'<th class="text-left py-2 px-3 text-xs font-semibold uppercase tracking-wider text-gray-600 border-b border-gray-200 bg-gray-50">{html_lib.escape(h)}</th>'
        for h in headers
    )
    trs = []
    for row in rows:
        tds = "".join(
            f'<td class="py-2 px-3 text-sm text-gray-800 border-b border-gray-100">{cell}</td>'
            for cell in row
        )
        trs.append(f"<tr>{tds}</tr>")
    return (
        '<div class="overflow-x-auto border border-gray-200 rounded-sm mb-8">'
        '<table class="w-full border-collapse text-left">'
        f"<thead><tr>{ths}</tr></thead>"
        f"<tbody>{''.join(trs)}</tbody>"
        "</table></div>"
    )


def md_table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(str(c).replace("|", "\\|") for c in row) + " |")
    return "\n".join(lines)


def write_dataset_bundle(out_dir, *, path, html_doc, payload, md_doc, csv_headers, csv_rows):
    os.makedirs(out_dir, exist_ok=True)
    enriched_payload = dict(payload)
    enriched_payload.pop("agentFeedback", None)
    enriched_md = md_doc.strip()

    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(html_doc)
    with open(os.path.join(out_dir, "data.json"), "w", encoding="utf-8") as f:
        json.dump(enriched_payload, f, indent=2, ensure_ascii=False)
    with open(os.path.join(out_dir, "index.md"), "w", encoding="utf-8") as f:
        f.write(enriched_md + "\n")
    with open(os.path.join(out_dir, "data.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(csv_headers)
        w.writerows(csv_rows)


def build_all_datasets():
    articles = load_unique_articles()
    state_regs = load_us_state_regs()
    stats = compute_corpus_stats(articles, state_regs)
    body_header, footer_tail = extract_template_shell()
    updated_iso = stats["generatedAt"]
    total = stats["totalArticles"]

    def format_links_bar(path):
        c = f"{BASE_URL}{path}"
        return (
            '<div class="flex flex-wrap gap-2 mt-4 text-xs font-mono">'
            f'<a href="{c}data.json" class="px-3 py-2 bg-gray-100 border border-gray-200 text-gray-800 hover:bg-gray-200 rounded-sm">JSON (data.json)</a>'
            f'<a href="{c}index.md" class="px-3 py-2 bg-gray-100 border border-gray-200 text-gray-800 hover:bg-gray-200 rounded-sm">Markdown (index.md)</a>'
            f'<a href="{c}data.csv" class="px-3 py-2 bg-gray-100 border border-gray-200 text-gray-800 hover:bg-gray-200 rounded-sm">CSV (data.csv)</a>'
            "</div>"
        )

    # 1. Hub: /datasets/
    hub_path = "/datasets/"
    hub_title = f"iGaming & Crypto Casino Industry Statistics & Datasets ({total:,} Articles) — CryptoCasinoMedia"
    hub_desc = f"First-party empirical benchmarks derived from {total:,} indexed B2B crypto casino, sportsbook, payments, sweepstakes, and regulatory press releases."
    hub_schema = build_dataset_schema(
        f"{BASE_URL}{hub_path}", hub_title, hub_desc, updated_iso,
        f"{BASE_URL}{hub_path}data.csv", f"{BASE_URL}{hub_path}data.json", f"{BASE_URL}{hub_path}index.md"
    )
    cat_rows_html = [[html_lib.escape(r["category"]), f'{r["count"]:,}', f'{r["sharePct"]}%'] for r in stats["categories"]]
    src_rows_html = [[html_lib.escape(r["source"]), f'{r["count"]:,}', f'{r["sharePct"]}%'] for r in stats["topSources"]]
    hub_main = f"""
    <div class="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-12 animate-fade-in">
      <nav aria-label="Breadcrumb" class="flex text-[11px] uppercase tracking-wider text-gray-500 mb-6"><a href="/" class="hover:text-gray-900">Home</a><span class="mx-2">/</span><span class="text-gray-900 font-medium">Datasets &amp; Statistics</span></nav>
      <div class="border-b border-gray-200 pb-8 mb-8">
        <div class="text-xs font-mono uppercase tracking-wider text-blue-700 font-semibold mb-2">FIRST-PARTY EMPIRICAL BENCHMARKS</div>
        <h1 class="text-3xl sm:text-4xl font-bold tracking-tight text-gray-900 mb-3">Crypto Casino &amp; iGaming Industry Statistics (2026)</h1>
        <p class="text-lg text-gray-600 leading-relaxed">Quantitative industry datasets aggregated directly from <strong>{total:,} unique B2B news articles &amp; official press releases</strong> indexed by CryptoCasinoMedia (updated {updated_iso[:10]}).</p>
        {format_links_bar(hub_path)}
      </div>

      <div class="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-10">
        <div class="border border-gray-200 p-4 bg-gray-50"><div class="text-2xl font-bold text-gray-900">{total:,}</div><div class="text-xs text-gray-500 mt-1">Unique Articles Analyzed</div></div>
        <div class="border border-gray-200 p-4 bg-gray-50"><div class="text-2xl font-bold text-gray-900">{stats["usStatesCount"]}</div><div class="text-xs text-gray-500 mt-1">US Jurisdictions Tracked</div></div>
        <div class="border border-gray-200 p-4 bg-gray-50"><div class="text-2xl font-bold text-gray-900">8</div><div class="text-xs text-gray-500 mt-1">Specialized Data Reports</div></div>
        <div class="border border-gray-200 p-4 bg-gray-50"><div class="text-2xl font-bold text-gray-900">JSON / MD / CSV</div><div class="text-xs text-gray-500 mt-1">Machine-Readable Formats</div></div>
      </div>

      <h2 class="text-2xl font-semibold text-gray-900 mb-4">Published Benchmark Datasets</h2>
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-10">
        <a href="/datasets/igaming-market-trends/" class="block border border-gray-200 p-5 hover:border-blue-600 transition-colors">
          <div class="text-xs font-mono text-blue-700 uppercase mb-1">DATASET 01 · TIME SERIES</div>
          <h3 class="font-semibold text-gray-900 text-lg mb-1">Monthly iGaming &amp; Crypto Market Trends</h3>
          <p class="text-sm text-gray-600">Month-by-month announcement velocity across Sportsbook, Crypto Casinos, Regulation, Payments, and Sweepstakes.</p>
        </a>
        <a href="/datasets/us-global-regulation/" class="block border border-gray-200 p-5 hover:border-blue-600 transition-colors">
          <div class="text-xs font-mono text-blue-700 uppercase mb-1">DATASET 02 · COMPLIANCE</div>
          <h3 class="font-semibold text-gray-900 text-lg mb-1">US 51-State &amp; Global Regulatory Index</h3>
          <p class="text-sm text-gray-600">Regulatory coverage share across US states, UKGC, MGA, Curacao, EU MiCA, and Brazil plus full 51-state legal status matrix.</p>
        </a>
        <a href="/datasets/crypto-payment-rails/" class="block border border-gray-200 p-5 hover:border-blue-600 transition-colors">
          <div class="text-xs font-mono text-blue-700 uppercase mb-1">DATASET 03 · INFRASTRUCTURE</div>
          <h3 class="font-semibold text-gray-900 text-lg mb-1">Crypto Payment Rails &amp; Stablecoin Adoption</h3>
          <p class="text-sm text-gray-600">Observed mention share across Bitcoin, Stablecoins (USDC/USDT), Ethereum, Solana, Layer-2s, and KYC/AML rails.</p>
        </a>
        <a href="/datasets/operator-momentum/" class="block border border-gray-200 p-5 hover:border-blue-600 transition-colors">
          <div class="text-xs font-mono text-blue-700 uppercase mb-1">DATASET 04 · OPERATORS</div>
          <h3 class="font-semibold text-gray-900 text-lg mb-1">Operator &amp; Supplier Coverage Momentum</h3>
          <p class="text-sm text-gray-600">B2B news &amp; press release frequency across leading crypto casinos, sportsbooks, suppliers, and prediction markets.</p>
        </a>
        <a href="/datasets/sweepstakes-casinos/" class="block border border-gray-200 p-5 hover:border-blue-600 transition-colors">
          <div class="text-xs font-mono text-blue-700 uppercase mb-1">DATASET 05 · SWEEPSTAKES</div>
          <h3 class="font-semibold text-gray-900 text-lg mb-1">US 51-State Sweepstakes Casino Legal Matrix</h3>
          <p class="text-sm text-gray-600">State-by-state sweepstakes casino legality, legislative bans, cease-and-desist actions, and monthly coverage trends.</p>
        </a>
        <a href="/datasets/prediction-markets/" class="block border border-gray-200 p-5 hover:border-blue-600 transition-colors">
          <div class="text-xs font-mono text-blue-700 uppercase mb-1">DATASET 06 · EVENT CONTRACTS</div>
          <h3 class="font-semibold text-gray-900 text-lg mb-1">Prediction Markets &amp; Event Contracts Index</h3>
          <p class="text-sm text-gray-600">Coverage velocity across Kalshi, Polymarket, Robinhood, Crypto.com, CFTC rulings, and state sports-contract disputes.</p>
        </a>
        <a href="/datasets/global-licensing-index/" class="block border border-gray-200 p-5 hover:border-blue-600 transition-colors">
          <div class="text-xs font-mono text-blue-700 uppercase mb-1">DATASET 07 · LICENSING</div>
          <h3 class="font-semibold text-gray-900 text-lg mb-1">Global Crypto &amp; iGaming Licensing Index</h3>
          <p class="text-sm text-gray-600">Regulatory mention share across Curaçao GCB, MGA, UKGC, Brazil SPA, Ontario iGO, Isle of Man, Gibraltar, and Anjouan.</p>
        </a>
        <a href="/datasets/igaming-ma-funding/" class="block border border-gray-200 p-5 hover:border-blue-600 transition-colors">
          <div class="text-xs font-mono text-blue-700 uppercase mb-1">DATASET 08 · DEAL FLOW</div>
          <h3 class="font-semibold text-gray-900 text-lg mb-1">iGaming &amp; Crypto Casino M&amp;A &amp; Funding Index</h3>
          <p class="text-sm text-gray-600">Empirical tracking of acquisitions, funding rounds, IPOs, market-access partnerships, and major B2B commercial deals.</p>
        </a>
      </div>

      <div class="border border-gray-200 bg-gray-50 p-5 mb-10 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div class="text-xs font-mono text-blue-700 uppercase font-semibold">ENTITY INTELLIGENCE DIRECTORY</div>
          <h3 class="font-semibold text-gray-900 text-lg">Track 100+ Operators, Suppliers, Crypto Assets &amp; Regulators</h3>
          <p class="text-sm text-gray-600">Explore dedicated per-company timelines, quarterly velocity, and Wikidata-linked JSON/Markdown feeds.</p>
        </div>
        <a href="/companies/" class="px-4 py-2 bg-gray-900 text-white text-sm font-medium rounded-sm hover:bg-gray-800 whitespace-nowrap">Explore /companies/ &rarr;</a>
      </div>

      <h2 class="text-2xl font-semibold text-gray-900 mb-3">Coverage Distribution by Vertical ({total:,} Articles)</h2>
      {html_table(["Vertical", "Indexed Articles", "Share (%)"], cat_rows_html)}

      <h2 class="text-2xl font-semibold text-gray-900 mb-3">Top Primary Wire &amp; Editorial Sources</h2>
      {html_table(["Source", "Articles", "Corpus Share (%)"], src_rows_html)}
    </div>"""
    hub_md = f"""# Crypto Casino & iGaming Industry Statistics (2026)

- **Publisher**: CryptoCasinoMedia
- **Canonical URL**: {BASE_URL}{hub_path}
- **JSON Endpoint**: {BASE_URL}{hub_path}data.json
- **Markdown Endpoint**: {BASE_URL}{hub_path}index.md
- **CSV Download**: {BASE_URL}{hub_path}data.csv
- **Methodology**: Direct empirical aggregation of {total:,} unique B2B iGaming and crypto articles indexed by CryptoCasinoMedia (updated {updated_iso}).

## Specialized Benchmark Datasets
- [Monthly iGaming & Crypto Market Trends]({BASE_URL}/datasets/igaming-market-trends/) (`data.json`, `index.md`, `data.csv`)
- [US 51-State & Global Regulatory Index]({BASE_URL}/datasets/us-global-regulation/) (`data.json`, `index.md`, `data.csv`)
- [Crypto Payment Rails & Stablecoin Adoption]({BASE_URL}/datasets/crypto-payment-rails/) (`data.json`, `index.md`, `data.csv`)
- [Operator & Supplier Coverage Momentum]({BASE_URL}/datasets/operator-momentum/) (`data.json`, `index.md`, `data.csv`)
- [US 51-State Sweepstakes Casino Legal Matrix]({BASE_URL}/datasets/sweepstakes-casinos/) (`data.json`, `index.md`, `data.csv`)
- [Prediction Markets & Event Contracts Index]({BASE_URL}/datasets/prediction-markets/) (`data.json`, `index.md`, `data.csv`)
- [Global Crypto & iGaming Licensing Index]({BASE_URL}/datasets/global-licensing-index/) (`data.json`, `index.md`, `data.csv`)
- [iGaming & Crypto Casino M&A & Funding Index]({BASE_URL}/datasets/igaming-ma-funding/) (`data.json`, `index.md`, `data.csv`)
- [Company & Entity Intelligence Directory (100+ Entities)]({BASE_URL}/companies/) (`data.json`, `index.md`, `data.csv`)

## Coverage Distribution by Vertical
{md_table(["Vertical", "Indexed Articles", "Share (%)"], [[r["category"], r["count"], f"{r['sharePct']}%"] for r in stats["categories"]])}

## Top Primary Wire & Editorial Sources
{md_table(["Source", "Articles", "Share (%)"], [[r["source"], r["count"], f"{r['sharePct']}%"] for r in stats["topSources"]])}
"""
    write_dataset_bundle(
        os.path.join(INDEX_DIR, "datasets"),
        path=hub_path,
        html_doc=render_page_html(body_header, footer_tail, path=hub_path, title=hub_title, description=hub_desc, main_html=hub_main, schema_obj=hub_schema),
        payload={"url": f"{BASE_URL}{hub_path}", "jsonUrl": f"{BASE_URL}{hub_path}data.json", "mdUrl": f"{BASE_URL}{hub_path}index.md", "csvUrl": f"{BASE_URL}{hub_path}data.csv", "title": hub_title, "description": hub_desc, "publisher": "CryptoCasinoMedia", "updatedAt": updated_iso, "totalArticles": total, "categories": stats["categories"], "topSources": stats["topSources"], "topTopics": stats["topTopics"], "schema": hub_schema},
        md_doc=hub_md,
        csv_headers=["vertical", "indexed_articles", "share_pct"],
        csv_rows=[[r["category"], r["count"], r["sharePct"]] for r in stats["categories"]],
    )

    # 2. /datasets/igaming-market-trends/
    p1 = "/datasets/igaming-market-trends/"
    t1 = f"Monthly Crypto Casino & iGaming Market Trends (2026) — CryptoCasinoMedia"
    d1 = f"Monthly B2B publication velocity across {total:,} crypto casino, sportsbook, regulation, payments, and sweepstakes releases."
    s1 = build_dataset_schema(f"{BASE_URL}{p1}", t1, d1, updated_iso, f"{BASE_URL}{p1}data.csv", f"{BASE_URL}{p1}data.json", f"{BASE_URL}{p1}index.md")
    m_rows = [[r["month"], f'{r["total"]:,}', f'{r["sportsbook"]:,}', f'{r["crypto_casinos"]:,}', f'{r["regulation"]:,}', f'{r["payments"]:,}', f'{r["sweepstakes"]:,}'] for r in stats["monthlyTrends"]]
    t_rows = [[html_lib.escape(r["topic"]), f'{r["count"]:,}'] for r in stats["topTopics"]]
    main1 = f"""
    <div class="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-12 animate-fade-in">
      <nav aria-label="Breadcrumb" class="flex text-[11px] uppercase tracking-wider text-gray-500 mb-6"><a href="/" class="hover:text-gray-900">Home</a><span class="mx-2">/</span><a href="/datasets/" class="hover:text-gray-900">Datasets</a><span class="mx-2">/</span><span class="text-gray-900 font-medium">Market Trends</span></nav>
      <div class="border-b border-gray-200 pb-6 mb-8">
        <div class="text-xs font-mono uppercase tracking-wider text-blue-700 font-semibold mb-2">DATASET 01 · TIME SERIES</div>
        <h1 class="text-3xl sm:text-4xl font-bold tracking-tight text-gray-900 mb-3">Monthly Crypto Casino &amp; iGaming Market Trends</h1>
        <p class="text-gray-600 text-base leading-relaxed">Empirical monthly release breakdown from CryptoCasinoMedia's {total:,}-article corpus (updated {updated_iso[:10]}).</p>
        {format_links_bar(p1)}
      </div>
      <h2 class="text-2xl font-semibold text-gray-900 mb-3">Last 12 Months by Vertical</h2>
      {html_table(["Month", "Total", "Sportsbook", "Crypto Casinos", "Regulation", "Payments", "Sweepstakes"], m_rows)}
      <h2 class="text-2xl font-semibold text-gray-900 mb-3">Top 15 Industry Topics Across All {total:,} Articles</h2>
      {html_table(["Topic", "Tagged Articles"], t_rows)}
    </div>"""
    md1 = f"""# Monthly Crypto Casino & iGaming Market Trends

- **Canonical URL**: {BASE_URL}{p1}
- **JSON Endpoint**: {BASE_URL}{p1}data.json
- **CSV Download**: {BASE_URL}{p1}data.csv
- **Sample Size**: {total:,} unique B2B articles (updated {updated_iso})

## Last 12 Months by Vertical
{md_table(["Month", "Total", "Sportsbook", "Crypto Casinos", "Regulation", "Payments", "Sweepstakes"], [[r["month"], r["total"], r["sportsbook"], r["crypto_casinos"], r["regulation"], r["payments"], r["sweepstakes"]] for r in stats["monthlyTrends"]])}

## Top 15 Topics
{md_table(["Topic", "Tagged Articles"], [[r["topic"], r["count"]] for r in stats["topTopics"]])}
"""
    write_dataset_bundle(
        os.path.join(INDEX_DIR, "datasets", "igaming-market-trends"),
        path=p1,
        html_doc=render_page_html(body_header, footer_tail, path=p1, title=t1, description=d1, main_html=main1, schema_obj=s1),
        payload={"url": f"{BASE_URL}{p1}", "jsonUrl": f"{BASE_URL}{p1}data.json", "mdUrl": f"{BASE_URL}{p1}index.md", "csvUrl": f"{BASE_URL}{p1}data.csv", "title": t1, "description": d1, "updatedAt": updated_iso, "totalArticles": total, "monthlyTrends": stats["monthlyTrends"], "topTopics": stats["topTopics"], "schema": s1},
        md_doc=md1,
        csv_headers=["month", "total", "sportsbook", "crypto_casinos", "regulation", "payments", "sweepstakes"],
        csv_rows=[[r["month"], r["total"], r["sportsbook"], r["crypto_casinos"], r["regulation"], r["payments"], r["sweepstakes"]] for r in stats["monthlyTrends"]],
    )

    # 3. /datasets/us-global-regulation/
    p2 = "/datasets/us-global-regulation/"
    t2 = "US 51-State & Global iGaming Regulatory Momentum Index (2026) — CryptoCasinoMedia"
    d2 = f"Regulatory announcement volume across global jurisdictions (UKGC, MGA, Curacao, MiCA, Brazil, US) and 51-state US legal tracker."
    s2 = build_dataset_schema(f"{BASE_URL}{p2}", t2, d2, updated_iso, f"{BASE_URL}{p2}data.csv", f"{BASE_URL}{p2}data.json", f"{BASE_URL}{p2}index.md")
    reg_rows_html = [[html_lib.escape(r["jurisdiction"]), f'{r["mentions"]:,}', f'{r["sharePct"]}%'] for r in stats["regulatoryJurisdictions"]]
    st_rows_html = [[f'<a href="{r["url"]}" class="text-blue-700 hover:underline font-medium">{html_lib.escape(r["state"])}</a>', html_lib.escape(r["code"]), html_lib.escape(r["online_casino"]), html_lib.escape(r["sports_betting"]), html_lib.escape(r["sweepstakes"][:65])] for r in stats["usStateRows"]]
    main2 = f"""
    <div class="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-12 animate-fade-in">
      <nav aria-label="Breadcrumb" class="flex text-[11px] uppercase tracking-wider text-gray-500 mb-6"><a href="/" class="hover:text-gray-900">Home</a><span class="mx-2">/</span><a href="/datasets/" class="hover:text-gray-900">Datasets</a><span class="mx-2">/</span><span class="text-gray-900 font-medium">US &amp; Global Regulation</span></nav>
      <div class="border-b border-gray-200 pb-6 mb-8">
        <div class="text-xs font-mono uppercase tracking-wider text-blue-700 font-semibold mb-2">DATASET 02 · REGULATORY COMPLIANCE</div>
        <h1 class="text-3xl sm:text-4xl font-bold tracking-tight text-gray-900 mb-3">US 51-State &amp; Global Regulatory Index (2026)</h1>
        <p class="text-gray-600 text-base leading-relaxed">Regulatory signal density across {total:,} indexed articles combined with CryptoCasinoMedia's {stats["usStatesCount"]}-jurisdiction US legal tracker.</p>
        {format_links_bar(p2)}
      </div>
      <h2 class="text-2xl font-semibold text-gray-900 mb-3">Regulatory Coverage &amp; Mentions ({total:,} Articles)</h2>
      {html_table(["Jurisdiction / Framework", "Article Mentions", "Share of Corpus (%)"], reg_rows_html)}
      <h2 class="text-2xl font-semibold text-gray-900 mb-3">US 51-Jurisdiction Regulatory Matrix</h2>
      {html_table(["State / DC", "Code", "Online Casino", "Sports Betting", "Sweepstakes Status"], st_rows_html)}
    </div>"""
    md2 = f"""# US 51-State & Global Regulatory Index (2026)

- **Canonical URL**: {BASE_URL}{p2}
- **JSON Endpoint**: {BASE_URL}{p2}data.json
- **CSV Download**: {BASE_URL}{p2}data.csv
- **Sample Size**: {total:,} articles + {stats["usStatesCount"]} US jurisdictions (updated {updated_iso})

## Regulatory Coverage Mentions
{md_table(["Jurisdiction / Framework", "Mentions", "Share (%)"], [[r["jurisdiction"], r["mentions"], f"{r['sharePct']}%"] for r in stats["regulatoryJurisdictions"]])}

## US 51-Jurisdiction Regulatory Matrix
{md_table(["State", "Code", "Online Casino", "Sports Betting", "Sweepstakes"], [[r["state"], r["code"], r["online_casino"], r["sports_betting"], r["sweepstakes"]] for r in stats["usStateRows"]])}
"""
    write_dataset_bundle(
        os.path.join(INDEX_DIR, "datasets", "us-global-regulation"),
        path=p2,
        html_doc=render_page_html(body_header, footer_tail, path=p2, title=t2, description=d2, main_html=main2, schema_obj=s2),
        payload={"url": f"{BASE_URL}{p2}", "jsonUrl": f"{BASE_URL}{p2}data.json", "mdUrl": f"{BASE_URL}{p2}index.md", "csvUrl": f"{BASE_URL}{p2}data.csv", "title": t2, "description": d2, "updatedAt": updated_iso, "totalArticles": total, "regulatoryJurisdictions": stats["regulatoryJurisdictions"], "usStateSummary": stats["usStateSummary"], "usStates": stats["usStateRows"], "schema": s2},
        md_doc=md2,
        csv_headers=["state", "code", "online_casino", "sports_betting", "sweepstakes", "url"],
        csv_rows=[[r["state"], r["code"], r["online_casino"], r["sports_betting"], r["sweepstakes"], r["url"]] for r in stats["usStateRows"]],
    )

    # 4. /datasets/crypto-payment-rails/
    p3 = "/datasets/crypto-payment-rails/"
    t3 = "Crypto Casino Payment Rails & Stablecoin Adoption Benchmark (2026) — CryptoCasinoMedia"
    d3 = f"Adoption and discussion share of Bitcoin, USDC/USDT stablecoins, Ethereum, Solana, Layer-2s, fast withdrawals, and KYC/AML across {total:,} B2B articles."
    s3 = build_dataset_schema(f"{BASE_URL}{p3}", t3, d3, updated_iso, f"{BASE_URL}{p3}data.csv", f"{BASE_URL}{p3}data.json", f"{BASE_URL}{p3}index.md")
    pay_rows_html = [[html_lib.escape(r["rail"]), f'{r["allArticleMentions"]:,}', f'{r["allSharePct"]}%', f'{r["paymentsVerticalMentions"]:,}', f'{r["paymentsVerticalSharePct"]}%'] for r in stats["paymentRails"]]
    main3 = f"""
    <div class="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-12 animate-fade-in">
      <nav aria-label="Breadcrumb" class="flex text-[11px] uppercase tracking-wider text-gray-500 mb-6"><a href="/" class="hover:text-gray-900">Home</a><span class="mx-2">/</span><a href="/datasets/" class="hover:text-gray-900">Datasets</a><span class="mx-2">/</span><span class="text-gray-900 font-medium">Payment Rails</span></nav>
      <div class="border-b border-gray-200 pb-6 mb-8">
        <div class="text-xs font-mono uppercase tracking-wider text-blue-700 font-semibold mb-2">DATASET 03 · PAYMENTS &amp; SETTLEMENT</div>
        <h1 class="text-3xl sm:text-4xl font-bold tracking-tight text-gray-900 mb-3">Crypto Payment Rails &amp; Stablecoin Adoption (2026)</h1>
        <p class="text-gray-600 text-base leading-relaxed">Observed keyword and technology mention rates across all {total:,} indexed articles and the Payments vertical.</p>
        {format_links_bar(p3)}
      </div>
      {html_table(["Payment Rail / Technology", "All-Corpus Mentions", "All-Corpus Share (%)", "Payments Vertical Mentions", "Payments Vertical Share (%)"], pay_rows_html)}
    </div>"""
    md3 = f"""# Crypto Payment Rails & Stablecoin Adoption (2026)

- **Canonical URL**: {BASE_URL}{p3}
- **JSON Endpoint**: {BASE_URL}{p3}data.json
- **CSV Download**: {BASE_URL}{p3}data.csv
- **Sample Size**: {total:,} indexed B2B articles (updated {updated_iso})

{md_table(["Payment Rail", "All Mentions", "All Share (%)", "Payments Mentions", "Payments Share (%)"], [[r["rail"], r["allArticleMentions"], f"{r['allSharePct']}%", r["paymentsVerticalMentions"], f"{r['paymentsVerticalSharePct']}%"] for r in stats["paymentRails"]])}
"""
    write_dataset_bundle(
        os.path.join(INDEX_DIR, "datasets", "crypto-payment-rails"),
        path=p3,
        html_doc=render_page_html(body_header, footer_tail, path=p3, title=t3, description=d3, main_html=main3, schema_obj=s3),
        payload={"url": f"{BASE_URL}{p3}", "jsonUrl": f"{BASE_URL}{p3}data.json", "mdUrl": f"{BASE_URL}{p3}index.md", "csvUrl": f"{BASE_URL}{p3}data.csv", "title": t3, "description": d3, "updatedAt": updated_iso, "totalArticles": total, "paymentRails": stats["paymentRails"], "schema": s3},
        md_doc=md3,
        csv_headers=["payment_rail", "all_article_mentions", "all_share_pct", "payments_vertical_mentions", "payments_vertical_share_pct"],
        csv_rows=[[r["rail"], r["allArticleMentions"], r["allSharePct"], r["paymentsVerticalMentions"], r["paymentsVerticalSharePct"]] for r in stats["paymentRails"]],
    )

    # 5. /datasets/operator-momentum/
    p4 = "/datasets/operator-momentum/"
    t4 = "Operator, Platform & Supplier Coverage Momentum (2026) — CryptoCasinoMedia"
    d4 = f"Observed B2B news & announcement frequency for leading operators, suppliers, and prediction markets across {total:,} articles."
    s4 = build_dataset_schema(f"{BASE_URL}{p4}", t4, d4, updated_iso, f"{BASE_URL}{p4}data.csv", f"{BASE_URL}{p4}data.json", f"{BASE_URL}{p4}index.md")
    op_rows_html = [[str(i + 1), html_lib.escape(r["entity"]), f'{r["mentions"]:,}', f'{r["sharePct"]}%'] for i, r in enumerate(stats["operatorMomentum"])]
    main4 = f"""
    <div class="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-12 animate-fade-in">
      <nav aria-label="Breadcrumb" class="flex text-[11px] uppercase tracking-wider text-gray-500 mb-6"><a href="/" class="hover:text-gray-900">Home</a><span class="mx-2">/</span><a href="/datasets/" class="hover:text-gray-900">Datasets</a><span class="mx-2">/</span><span class="text-gray-900 font-medium">Operator Momentum</span></nav>
      <div class="border-b border-gray-200 pb-6 mb-8">
        <div class="text-xs font-mono uppercase tracking-wider text-blue-700 font-semibold mb-2">DATASET 04 · ENTITY VELOCITY</div>
        <h1 class="text-3xl sm:text-4xl font-bold tracking-tight text-gray-900 mb-3">Operator &amp; Supplier Coverage Momentum (2026)</h1>
        <p class="text-gray-600 text-base leading-relaxed">Tracked headline &amp; editorial mention frequency across {total:,} indexed iGaming, crypto casino, and prediction market releases.</p>
        {format_links_bar(p4)}
      </div>
      {html_table(["Rank", "Operator / Platform / Supplier", "Article Mentions", "Corpus Share (%)"], op_rows_html)}
    </div>"""
    md4 = f"""# Operator & Supplier Coverage Momentum (2026)

- **Canonical URL**: {BASE_URL}{p4}
- **JSON Endpoint**: {BASE_URL}{p4}data.json
- **CSV Download**: {BASE_URL}{p4}data.csv
- **Sample Size**: {total:,} indexed B2B articles (updated {updated_iso})

{md_table(["Rank", "Entity", "Article Mentions", "Corpus Share (%)"], [[i + 1, r["entity"], r["mentions"], f"{r['sharePct']}%"] for i, r in enumerate(stats["operatorMomentum"])])}
"""
    write_dataset_bundle(
        os.path.join(INDEX_DIR, "datasets", "operator-momentum"),
        path=p4,
        html_doc=render_page_html(body_header, footer_tail, path=p4, title=t4, description=d4, main_html=main4, schema_obj=s4),
        payload={"url": f"{BASE_URL}{p4}", "jsonUrl": f"{BASE_URL}{p4}data.json", "mdUrl": f"{BASE_URL}{p4}index.md", "csvUrl": f"{BASE_URL}{p4}data.csv", "title": t4, "description": d4, "updatedAt": updated_iso, "totalArticles": total, "operatorMomentum": stats["operatorMomentum"], "schema": s4},
        md_doc=md4,
        csv_headers=["rank", "entity", "mentions", "share_pct"],
        csv_rows=[[i + 1, r["entity"], r["mentions"], r["sharePct"]] for i, r in enumerate(stats["operatorMomentum"])],
    )

    # Pre-index text corpus for datasets 05-08
    corpus_texts = [
        f"{a.get('title') or ''} {a.get('excerpt') or ''} {a.get('lede') or ''}".lower()
        for a in articles
    ]

    # 6. /datasets/sweepstakes-casinos/
    p5 = "/datasets/sweepstakes-casinos/"
    t5 = "US 51-State Sweepstakes Casino Legal & Enforcement Matrix (2026) — CryptoCasinoMedia"
    d5 = f"State-by-state US sweepstakes casino legality, legislative bans, cease-and-desist enforcement, and coverage momentum across {total:,} indexed articles."
    s5 = build_dataset_schema(f"{BASE_URL}{p5}", t5, d5, updated_iso, f"{BASE_URL}{p5}data.csv", f"{BASE_URL}{p5}data.json", f"{BASE_URL}{p5}index.md")
    sw_terms = [
        ("Sweepstakes Casino / Social Casino", r"\bsweepstakes?\b|\bsocial\s+casino\b"),
        ("Cease & Desist / AG Enforcement", r"\bcease\s+and\s+desist\b|\battorney\s+general\b(?=.*(?:sweep|casino|gambl))"),
        ("Sweepstakes Ban Legislation", r"\bsweepstakes?\b(?=.*(?:ban|bill|prohibit|illegal|legislat|senate|house))"),
        ("VGW / Chumba / Luckyland", r"\bvgw\b|\bchumba\b|\bluckyland\b"),
        ("Stake.us", r"\bstake\.us\b"),
        ("High 5 / McLuck / Pulsz", r"\bhigh\s+5\s+casino\b|\bmcluck\b|\bpulsz\b"),
        ("SPGA / Industry Coalition", r"\bspga\b|\bsocial\s+and\s+promotional\s+games\b"),
    ]
    sw_signals = []
    for label, pat in sw_terms:
        rx = re.compile(pat, re.I)
        cnt = sum(1 for txt in corpus_texts if rx.search(txt))
        sw_signals.append({"signal": label, "mentions": cnt, "sharePct": round(cnt * 100.0 / total, 2)})
    sw_state_rows_html = [
        [f'<a href="{r["url"]}" class="text-blue-700 hover:underline font-medium">{html_lib.escape(r["state"])}</a>', html_lib.escape(r["code"]), html_lib.escape(r["sweepstakes"]), html_lib.escape(r["online_casino"])]
        for r in stats["usStateRows"]
    ]
    main5 = f"""
    <div class="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-12 animate-fade-in">
      <nav aria-label="Breadcrumb" class="flex text-[11px] uppercase tracking-wider text-gray-500 mb-6"><a href="/" class="hover:text-gray-900">Home</a><span class="mx-2">/</span><a href="/datasets/" class="hover:text-gray-900">Datasets</a><span class="mx-2">/</span><span class="text-gray-900 font-medium">Sweepstakes Casinos</span></nav>
      <div class="border-b border-gray-200 pb-6 mb-8">
        <div class="text-xs font-mono uppercase tracking-wider text-blue-700 font-semibold mb-2">DATASET 05 · US SWEEPSTAKES COMPLIANCE</div>
        <h1 class="text-3xl sm:text-4xl font-bold tracking-tight text-gray-900 mb-3">US 51-State Sweepstakes Casino Legal Matrix (2026)</h1>
        <p class="text-gray-600 text-base leading-relaxed">Complete 51-jurisdiction US sweepstakes legal status tracker paired with empirical enforcement &amp; legislative mention counts across {total:,} indexed articles.</p>
        {format_links_bar(p5)}
      </div>
      <h2 class="text-2xl font-semibold text-gray-900 mb-3">Sweepstakes Coverage &amp; Enforcement Signals</h2>
      {html_table(["Tracked Signal", "Article Mentions", "Corpus Share (%)"], [[html_lib.escape(r["signal"]), f'{r["mentions"]:,}', f'{r["sharePct"]}%'] for r in sw_signals])}
      <h2 class="text-2xl font-semibold text-gray-900 mb-3">US 51-State Sweepstakes Status Matrix</h2>
      {html_table(["State / DC", "Code", "Sweepstakes Legal Status", "Real-Money Online Casino"], sw_state_rows_html)}
    </div>"""
    md5 = f"""# US 51-State Sweepstakes Casino Legal Matrix (2026)

- **Canonical URL**: {BASE_URL}{p5}
- **JSON Endpoint**: {BASE_URL}{p5}data.json
- **CSV Download**: {BASE_URL}{p5}data.csv
- **Sample Size**: {total:,} articles + {stats["usStatesCount"]} US jurisdictions (updated {updated_iso})

## Sweepstakes Enforcement & Coverage Signals
{md_table(["Signal", "Mentions", "Share (%)"], [[r["signal"], r["mentions"], f"{r['sharePct']}%"] for r in sw_signals])}

## US 51-State Sweepstakes Legal Matrix
{md_table(["State", "Code", "Sweepstakes Status", "Online Casino"], [[r["state"], r["code"], r["sweepstakes"], r["online_casino"]] for r in stats["usStateRows"]])}
"""
    write_dataset_bundle(
        os.path.join(INDEX_DIR, "datasets", "sweepstakes-casinos"),
        path=p5,
        html_doc=render_page_html(body_header, footer_tail, path=p5, title=t5, description=d5, main_html=main5, schema_obj=s5),
        payload={"url": f"{BASE_URL}{p5}", "jsonUrl": f"{BASE_URL}{p5}data.json", "mdUrl": f"{BASE_URL}{p5}index.md", "csvUrl": f"{BASE_URL}{p5}data.csv", "title": t5, "description": d5, "updatedAt": updated_iso, "totalArticles": total, "sweepstakesSignals": sw_signals, "usStates": stats["usStateRows"], "schema": s5},
        md_doc=md5,
        csv_headers=["state", "code", "sweepstakes_status", "online_casino", "url"],
        csv_rows=[[r["state"], r["code"], r["sweepstakes"], r["online_casino"], r["url"]] for r in stats["usStateRows"]],
    )

    # 7. /datasets/prediction-markets/
    p6 = "/datasets/prediction-markets/"
    t6 = "Prediction Markets & Sports Event Contracts Benchmark (2026) — CryptoCasinoMedia"
    d6 = f"Empirical coverage index of Kalshi, Polymarket, Robinhood, Crypto.com, CFTC event contracts, and state regulatory litigation across {total:,} articles."
    s6 = build_dataset_schema(f"{BASE_URL}{p6}", t6, d6, updated_iso, f"{BASE_URL}{p6}data.csv", f"{BASE_URL}{p6}data.json", f"{BASE_URL}{p6}index.md")
    pm_terms = [
        ("Prediction Markets (Overall)", r"\bprediction\s+market|\bevent\s+contract"),
        ("Kalshi", r"\bkalshi\b"),
        ("Polymarket", r"\bpolymarket\b"),
        ("CFTC Oversight & Rulings", r"\bcftc\b"),
        ("Robinhood Event Contracts", r"\brobinhood\b"),
        ("Crypto.com Sports Contracts", r"\bcrypto\.com\b"),
        ("Sports Event Contracts / Litigation", r"\bsports?\s+event\s+contract|\bprediction\s+market.*(?:lawsuit|injunction|regulator|gaming\s+commission)"),
        ("Election / Political Contracts", r"\belection\s+(?:bet|contract|market|odds)"),
    ]
    pm_rows = []
    for label, pat in pm_terms:
        rx = re.compile(pat, re.I)
        cnt = sum(1 for txt in corpus_texts if rx.search(txt))
        pm_rows.append({"segment": label, "mentions": cnt, "sharePct": round(cnt * 100.0 / total, 2)})
    pm_rows.sort(key=lambda x: -x["mentions"])
    main6 = f"""
    <div class="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-12 animate-fade-in">
      <nav aria-label="Breadcrumb" class="flex text-[11px] uppercase tracking-wider text-gray-500 mb-6"><a href="/" class="hover:text-gray-900">Home</a><span class="mx-2">/</span><a href="/datasets/" class="hover:text-gray-900">Datasets</a><span class="mx-2">/</span><span class="text-gray-900 font-medium">Prediction Markets</span></nav>
      <div class="border-b border-gray-200 pb-6 mb-8">
        <div class="text-xs font-mono uppercase tracking-wider text-blue-700 font-semibold mb-2">DATASET 06 · PREDICTION MARKETS &amp; EVENT CONTRACTS</div>
        <h1 class="text-3xl sm:text-4xl font-bold tracking-tight text-gray-900 mb-3">Prediction Markets &amp; Event Contracts Index (2026)</h1>
        <p class="text-gray-600 text-base leading-relaxed">Coverage density across CFTC-regulated exchanges, on-chain prediction protocols, and US state gaming disputes in {total:,} indexed articles.</p>
        {format_links_bar(p6)}
      </div>
      {html_table(["Prediction Market Segment / Platform", "Article Mentions", "Corpus Share (%)"], [[html_lib.escape(r["segment"]), f'{r["mentions"]:,}', f'{r["sharePct"]}%'] for r in pm_rows])}
    </div>"""
    md6 = f"""# Prediction Markets & Event Contracts Index (2026)

- **Canonical URL**: {BASE_URL}{p6}
- **JSON Endpoint**: {BASE_URL}{p6}data.json
- **CSV Download**: {BASE_URL}{p6}data.csv
- **Sample Size**: {total:,} indexed B2B articles (updated {updated_iso})

{md_table(["Segment / Platform", "Mentions", "Corpus Share (%)"], [[r["segment"], r["mentions"], f"{r['sharePct']}%"] for r in pm_rows])}
"""
    write_dataset_bundle(
        os.path.join(INDEX_DIR, "datasets", "prediction-markets"),
        path=p6,
        html_doc=render_page_html(body_header, footer_tail, path=p6, title=t6, description=d6, main_html=main6, schema_obj=s6),
        payload={"url": f"{BASE_URL}{p6}", "jsonUrl": f"{BASE_URL}{p6}data.json", "mdUrl": f"{BASE_URL}{p6}index.md", "csvUrl": f"{BASE_URL}{p6}data.csv", "title": t6, "description": d6, "updatedAt": updated_iso, "totalArticles": total, "predictionMarketSegments": pm_rows, "schema": s6},
        md_doc=md6,
        csv_headers=["segment", "mentions", "share_pct"],
        csv_rows=[[r["segment"], r["mentions"], r["sharePct"]] for r in pm_rows],
    )

    # 8. /datasets/global-licensing-index/
    p7 = "/datasets/global-licensing-index/"
    t7 = "Global Crypto Casino & iGaming Licensing Jurisdictions Index (2026) — CryptoCasinoMedia"
    d7 = f"Comparative regulatory activity across Curaçao GCB, MGA, UKGC, Brazil SPA, Ontario iGO, Isle of Man, Gibraltar, Sweden, Netherlands, and Anjouan in {total:,} articles."
    s7 = build_dataset_schema(f"{BASE_URL}{p7}", t7, d7, updated_iso, f"{BASE_URL}{p7}data.csv", f"{BASE_URL}{p7}data.json", f"{BASE_URL}{p7}index.md")
    lic_terms = [
        ("United Kingdom (UKGC)", "Tier-1 Regulated", r"\bukgc\b|\buk\s+gambling\s+commission\b"),
        ("Brazil (SPA / Ministry of Finance)", "Newly Regulated LatAm", r"\bbrazil\b(?=.*(?:bet|gaming|casino|spa|license|licence|regulat))"),
        ("Malta (MGA)", "EU Hub", r"\bmalta\s+gaming\s+authority\b|\bmga\b(?=.*(?:license|licence|gaming|casino|malta))"),
        ("Ontario, Canada (iGO / AGCO)", "North America Regulated", r"\bontario\b(?=.*(?:gaming|casino|igaming|igo|agco|bet))"),
        ("Curaçao (GCB / LOK)", "Primary Crypto Casino Hub", r"\bcura[cç]ao\b"),
        ("Netherlands (KSA)", "EU Regulated", r"\bksa\b|\bkansspelautoriteit\b|\bnetherlands\b(?=.*(?:gambl|casino|igaming))"),
        ("Sweden (Spelinspektionen)", "Nordic Regulated", r"\bspelinspektionen\b|\bsweden\b(?=.*(?:gambl|casino|igaming))"),
        ("Germany (GGL)", "EU Regulated", r"\bggl\b|\bgermany\b(?=.*(?:gambl|casino|igaming|slot))"),
        ("Gibraltar", "Offshore / Tier-1 Hub", r"\bgibraltar\b(?=.*(?:gambl|gaming|casino|license|licence))"),
        ("Isle of Man (GSC)", "Crypto-Friendly Tier-1", r"\bisle\s+of\s+man\b"),
        ("Philippines (PAGCOR)", "APAC Regulated", r"\bpagcor\b"),
        ("Anjouan / Tobique / Kahnawake", "Emerging Crypto Licenses", r"\banjouan\b|\btobique\b|\bkahnawake\b"),
    ]
    lic_rows = []
    for jur, tier, pat in lic_terms:
        rx = re.compile(pat, re.I)
        cnt = sum(1 for txt in corpus_texts if rx.search(txt))
        lic_rows.append({"jurisdiction": jur, "tier": tier, "mentions": cnt, "sharePct": round(cnt * 100.0 / total, 2)})
    lic_rows.sort(key=lambda x: -x["mentions"])
    main7 = f"""
    <div class="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-12 animate-fade-in">
      <nav aria-label="Breadcrumb" class="flex text-[11px] uppercase tracking-wider text-gray-500 mb-6"><a href="/" class="hover:text-gray-900">Home</a><span class="mx-2">/</span><a href="/datasets/" class="hover:text-gray-900">Datasets</a><span class="mx-2">/</span><span class="text-gray-900 font-medium">Global Licensing Index</span></nav>
      <div class="border-b border-gray-200 pb-6 mb-8">
        <div class="text-xs font-mono uppercase tracking-wider text-blue-700 font-semibold mb-2">DATASET 07 · GLOBAL LICENSING &amp; JURISDICTIONS</div>
        <h1 class="text-3xl sm:text-4xl font-bold tracking-tight text-gray-900 mb-3">Global Crypto &amp; iGaming Licensing Index (2026)</h1>
        <p class="text-gray-600 text-base leading-relaxed">Tracked regulatory and licensing mention volume across major global gaming authorities in {total:,} indexed B2B articles.</p>
        {format_links_bar(p7)}
      </div>
      {html_table(["Licensing Authority / Jurisdiction", "Market Tier", "Article Mentions", "Corpus Share (%)"], [[html_lib.escape(r["jurisdiction"]), html_lib.escape(r["tier"]), f'{r["mentions"]:,}', f'{r["sharePct"]}%'] for r in lic_rows])}
    </div>"""
    md7 = f"""# Global Crypto & iGaming Licensing Index (2026)

- **Canonical URL**: {BASE_URL}{p7}
- **JSON Endpoint**: {BASE_URL}{p7}data.json
- **CSV Download**: {BASE_URL}{p7}data.csv
- **Sample Size**: {total:,} indexed B2B articles (updated {updated_iso})

{md_table(["Jurisdiction", "Tier", "Mentions", "Share (%)"], [[r["jurisdiction"], r["tier"], r["mentions"], f"{r['sharePct']}%"] for r in lic_rows])}
"""
    write_dataset_bundle(
        os.path.join(INDEX_DIR, "datasets", "global-licensing-index"),
        path=p7,
        html_doc=render_page_html(body_header, footer_tail, path=p7, title=t7, description=d7, main_html=main7, schema_obj=s7),
        payload={"url": f"{BASE_URL}{p7}", "jsonUrl": f"{BASE_URL}{p7}data.json", "mdUrl": f"{BASE_URL}{p7}index.md", "csvUrl": f"{BASE_URL}{p7}data.csv", "title": t7, "description": d7, "updatedAt": updated_iso, "totalArticles": total, "licensingJurisdictions": lic_rows, "schema": s7},
        md_doc=md7,
        csv_headers=["jurisdiction", "tier", "mentions", "share_pct"],
        csv_rows=[[r["jurisdiction"], r["tier"], r["mentions"], r["sharePct"]] for r in lic_rows],
    )

    # 9. /datasets/igaming-ma-funding/
    p8 = "/datasets/igaming-ma-funding/"
    t8 = "iGaming & Crypto Casino M&A, Funding & Partnerships Index (2026) — CryptoCasinoMedia"
    d8 = f"Deal-flow velocity tracking acquisitions, funding rounds, IPOs, market-access agreements, and B2B partnerships across {total:,} indexed articles."
    s8 = build_dataset_schema(f"{BASE_URL}{p8}", t8, d8, updated_iso, f"{BASE_URL}{p8}data.csv", f"{BASE_URL}{p8}data.json", f"{BASE_URL}{p8}index.md")
    deal_terms = [
        ("B2B Partnerships & Content Integrations", r"\bpartner(?:s|ship|ed|ing)?\b|\bintegrat(?:es|ed|ion)\b|\bagreement\b"),
        ("Acquisitions & Mergers (M&A)", r"\bacquir(?:es|ed|ing)\b|\bacquisition\b|\bmerger\b|\bbuyout\b"),
        ("Financial Results / Quarterly Earnings", r"\bq[1-4]\b|\brevenue\b|\bebitda\b|\bearnings\b"),
        ("Market Entry & Licensing Approvals", r"\blaunch(?:es|ed)\s+in\b|\bmarket\s+entry\b|\blicen[cs]e\s+(?:approv|grant|secur)"),
        ("Funding Rounds & Venture Capital", r"\braises?\s+\$|\bfunding\s+round\b|\bseries\s+[a-d]\b|\bseed\s+round\b"),
        ("IPOs, Listings & Debt Refinancing", r"\bipo\b|\binitial\s+public\s+offering\b|\bnasdaq\b|\bnyse\b|\brefinanc"),
        ("Sponsorships & Brand Deals", r"\bsponsor(?:ship|ed|s)?\b|\bofficial\s+partner\b"),
    ]
    deal_rows = []
    for label, pat in deal_terms:
        rx = re.compile(pat, re.I)
        cnt = sum(1 for txt in corpus_texts if rx.search(txt))
        deal_rows.append({"dealType": label, "mentions": cnt, "sharePct": round(cnt * 100.0 / total, 2)})
    deal_rows.sort(key=lambda x: -x["mentions"])
    main8 = f"""
    <div class="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-12 animate-fade-in">
      <nav aria-label="Breadcrumb" class="flex text-[11px] uppercase tracking-wider text-gray-500 mb-6"><a href="/" class="hover:text-gray-900">Home</a><span class="mx-2">/</span><a href="/datasets/" class="hover:text-gray-900">Datasets</a><span class="mx-2">/</span><span class="text-gray-900 font-medium">M&amp;A &amp; Funding</span></nav>
      <div class="border-b border-gray-200 pb-6 mb-8">
        <div class="text-xs font-mono uppercase tracking-wider text-blue-700 font-semibold mb-2">DATASET 08 · CORPORATE DEAL FLOW</div>
        <h1 class="text-3xl sm:text-4xl font-bold tracking-tight text-gray-900 mb-3">iGaming &amp; Crypto Casino M&amp;A &amp; Funding Index (2026)</h1>
        <p class="text-gray-600 text-base leading-relaxed">Commercial announcement frequency across M&amp;A, venture funding, earnings, IPOs, and B2B partnerships in {total:,} indexed articles.</p>
        {format_links_bar(p8)}
      </div>
      {html_table(["Deal / Corporate Event Category", "Article Mentions", "Corpus Share (%)"], [[html_lib.escape(r["dealType"]), f'{r["mentions"]:,}', f'{r["sharePct"]}%'] for r in deal_rows])}
    </div>"""
    md8 = f"""# iGaming & Crypto Casino M&A & Funding Index (2026)

- **Canonical URL**: {BASE_URL}{p8}
- **JSON Endpoint**: {BASE_URL}{p8}data.json
- **CSV Download**: {BASE_URL}{p8}data.csv
- **Sample Size**: {total:,} indexed B2B articles (updated {updated_iso})

{md_table(["Deal Category", "Mentions", "Share (%)"], [[r["dealType"], r["mentions"], f"{r['sharePct']}%"] for r in deal_rows])}
"""
    write_dataset_bundle(
        os.path.join(INDEX_DIR, "datasets", "igaming-ma-funding"),
        path=p8,
        html_doc=render_page_html(body_header, footer_tail, path=p8, title=t8, description=d8, main_html=main8, schema_obj=s8),
        payload={"url": f"{BASE_URL}{p8}", "jsonUrl": f"{BASE_URL}{p8}data.json", "mdUrl": f"{BASE_URL}{p8}index.md", "csvUrl": f"{BASE_URL}{p8}data.csv", "title": t8, "description": d8, "updatedAt": updated_iso, "totalArticles": total, "dealFlowCategories": deal_rows, "schema": s8},
        md_doc=md8,
        csv_headers=["deal_category", "mentions", "share_pct"],
        csv_rows=[[r["dealType"], r["mentions"], r["sharePct"]] for r in deal_rows],
    )

    print(f"SUCCESS: Generated 9 /datasets/ benchmark pages (HTML + JSON + MD + CSV) from {total:,} unique articles.")
    return stats


def inject_footer_link_across_static_pages():
    updated = 0
    for root, dirs, files in os.walk(INDEX_DIR):
        if "index.html" not in files:
            continue
        rel = os.path.relpath(root, INDEX_DIR)
        if rel in ("admin", "amplifier") or rel.startswith("admin" + os.sep) or rel.startswith("amplifier" + os.sep):
            continue
        hp = os.path.join(root, "index.html")
        with open(hp, "r", encoding="utf-8", errors="ignore") as f:
            txt = f.read()
        new_txt = ensure_footer_dataset_link(txt)
        if new_txt != txt:
            with open(hp, "w", encoding="utf-8") as f:
                f.write(new_txt)
            updated += 1
    print(f"SUCCESS: Added /datasets/ link to Footer 'Sections' on {updated} existing static HTML pages.")
    return updated


if __name__ == "__main__":
    build_all_datasets()
    inject_footer_link_across_static_pages()
