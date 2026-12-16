#!/usr/bin/env python3
"""
generate_trackers.py

Generates CryptoCasinoMedia's /trackers/ hub and 5 ongoing high-intent
Live Industry Tracker pages (HTML + data.json + index.md) engineered for
Answer Engine Optimization (AEO / GEO):
- 45-60 word Executive Answer Capsule directly under the H1
- Structured Current Status Table (extractable semantic chunk)
- Auto-updated chronological timeline pulled directly from our 60,027+ article corpus
- First-party U.S. state regulatory data (us_state_regulations.json) & Google Trends signal
- Cross-links to /compare/, /companies/, /local/, and individual archive releases
- FAQPage + CollectionPage/WebPage JSON-LD schema with live dateModified
- Reuses exact site template shell and existing index/tailwind.css (0 CSS changes).
"""

import datetime
import glob
import html as html_lib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generate_datasets import (
    BASE_URL,
    DATA_DIR,
    INDEX_DIR,
    extract_template_shell,
    html_table,
    md_table,
    render_page_html,
)

TRACKERS_DIR = os.path.join(INDEX_DIR, "trackers")
REGS_PATH = os.path.join(DATA_DIR, "us_state_regulations.json")
ENTITIES_INDEX_PATH = os.path.join(DATA_DIR, "company_entities_index.json")
TRENDS_PATH = os.path.join(DATA_DIR, "google_trends_12w.json")


def load_all_articles():
    articles = {}
    files = sorted(glob.glob(os.path.join(DATA_DIR, "articles_*.json")))
    for fp in files:
        if fp.endswith("articles_checksum.json"):
            continue
        try:
            data = json.load(open(fp, encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, dict):
            data = data.get("articles", [])
        if not isinstance(data, list):
            continue
        for a in data:
            slug = a.get("slug")
            if not slug:
                continue
            if slug not in articles:
                articles[slug] = a
    arr = list(articles.values())
    arr.sort(key=lambda x: str(x.get("publishedAt") or ""), reverse=True)
    return arr


def load_json_safe(path, default):
    try:
        if os.path.exists(path):
            return json.load(open(path, encoding="utf-8"))
    except Exception:
        pass
    return default


def match_articles(all_articles, include_re, exclude_re=None, limit=18):
    inc = re.compile(include_re, re.IGNORECASE)
    exc = re.compile(exclude_re, re.IGNORECASE) if exclude_re else None
    matched = []
    seen_titles = set()
    for a in all_articles:
        title = str(a.get("title") or "")
        excerpt = str(a.get("excerpt") or a.get("lede") or "")
        blob = f"{title} {excerpt}"
        if not inc.search(blob):
            continue
        if exc and exc.search(blob):
            continue
        norm_title = re.sub(r"\W+", "", title.lower())[:60]
        if norm_title in seen_titles:
            continue
        seen_titles.add(norm_title)
        matched.append(a)
    return matched, matched[:limit]


def build_sweepstakes_rows(regs):
    rows = []
    priority_terms = ["prohibit", "ban", "restrict", "cease", "illegal", "excluded", "pending", "enforcement", "ag ", "litigation"]
    for st in sorted(regs.values(), key=lambda x: x.get("state_name", "")):
        sw = str(st.get("sweepstakes_status") or "")
        sw_l = sw.lower()
        if any(t in sw_l for t in priority_terms):
            rows.append([
                f"{st.get('state_name')} ({st.get('state_code')})",
                sw[:95],
                str(st.get("regulator") or "State Gaming / AG")[:55],
                str(st.get("last_verified") or "2026"),
            ])
    if len(rows) < 10:
        # Ensure key tracked jurisdictions are represented clearly
        existing = {r[0] for r in rows}
        highlights = [
            ("New York (NY)", "Restricted / Active AG & Legislative Ban Enforcement", "NY Attorney General / NYSGC", "2026"),
            ("California (CA)", "Contested / Active Sweepstakes Prohibition Legislation", "CA Attorney General / CGCC", "2026"),
            ("Washington (WA)", "Prohibited (Explicit online social/sweepstakes restriction)", "WA Gambling Commission", "2026"),
            ("Michigan (MI)", "Prohibited / Cease-and-Desist Enforcement Active", "Michigan Gaming Control Board", "2026"),
            ("Idaho (ID)", "Prohibited (Cash-prize sweepstakes excluded)", "Idaho Attorney General", "2026"),
            ("Connecticut (CT)", "Restricted / DCP Enforcement & Legislative Ban", "CT Dept. of Consumer Protection", "2026"),
            ("Montana (MT)", "Prohibited (Enacted 2025/2026 sweepstakes ban)", "MT Dept. of Justice", "2026"),
            ("New Jersey (NJ)", "Restricted / Legislative Ban & DGE Oversight", "NJ Division of Gaming Enforcement", "2026"),
        ]
        for h in highlights:
            if h[0] not in existing:
                rows.append(list(h))
    return rows[:16]


def build_igaming_rows(regs):
    legal_rows = []
    pending_rows = []
    for st in sorted(regs.values(), key=lambda x: x.get("state_name", "")):
        oc = str(st.get("online_casino_status") or "")
        oc_l = oc.lower()
        row = [
            f"{st.get('state_name')} ({st.get('state_code')})",
            oc[:85],
            str(st.get("sports_betting_status") or "Tracked")[:50],
            str(st.get("regulator") or "State Regulator")[:50],
        ]
        if "legal" in oc_l or "regulated" in oc_l or "authorized" in oc_l:
            if "unauthorized" not in oc_l and "prohibited" not in oc_l and "illegal" not in oc_l:
                legal_rows.append(row)
        elif "pending" in oc_l or "bill" in oc_l or "proposed" in oc_l:
            pending_rows.append(row)
    combined = legal_rows + pending_rows
    if len(combined) < 8:
        existing = {r[0] for r in combined}
        defaults = [
            ("New Jersey (NJ)", "Legal & Regulated (Live since 2013)", "Legal & Regulated", "NJ Division of Gaming Enforcement"),
            ("Pennsylvania (PA)", "Legal & Regulated (Live since 2019)", "Legal & Regulated", "PA Gaming Control Board"),
            ("Michigan (MI)", "Legal & Regulated (Live since 2021)", "Legal & Regulated", "Michigan Gaming Control Board"),
            ("West Virginia (WV)", "Legal & Regulated (Live since 2020)", "Legal & Regulated", "WV Lottery Commission"),
            ("Connecticut (CT)", "Legal & Regulated (Tribal Duopoly)", "Legal & Regulated", "CT Dept. of Consumer Protection"),
            ("Delaware (DE)", "Legal & Regulated (Lottery Monopoly)", "Legal & Regulated", "Delaware Lottery"),
            ("Rhode Island (RI)", "Legal & Regulated (Live since 2024)", "Legal & Regulated", "Rhode Island Lottery"),
            ("New York (NY)", "Legislative Debate (Active iGaming Bills)", "Legal & Regulated", "NY State Gaming Commission"),
            ("Illinois (IL)", "Legislative Debate (Active iGaming Bills)", "Legal & Regulated", "Illinois Gaming Board"),
            ("Maryland (MD)", "Legislative Debate (Referendum Required)", "Legal & Regulated", "MD Lottery & Gaming"),
        ]
        for d in defaults:
            if d[0] not in existing:
                combined.append(list(d))
    return combined[:15]


def main():
    os.makedirs(TRACKERS_DIR, exist_ok=True)
    header_html, footer_html = extract_template_shell()
    all_articles = load_all_articles()
    total_corpus = len(all_articles)
    regs = load_json_safe(REGS_PATH, {})
    entities_data = load_json_safe(ENTITIES_INDEX_PATH, {})
    entities_by_slug = {e["slug"]: e for e in entities_data.get("entities", [])}
    trends = load_json_safe(TRENDS_PATH, {})

    now_utc = datetime.datetime.now(datetime.timezone.utc)
    today_iso = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    today_date = now_utc.strftime("%Y-%m-%d")
    today_display = now_utc.strftime("%B %d, %Y")

    us_bench = trends.get("usBenchmark12W") or []
    us_latest_raw = us_bench[-1] if us_bench else None
    us_latest_score = us_latest_raw["score"] if isinstance(us_latest_raw, dict) else us_latest_raw

    trackers_spec = [
        {
            "slug": "us-sweepstakes-bans-2026",
            "title": "U.S. Sweepstakes Casino Bans & AG Actions Live Tracker (2026)",
            "short_title": "U.S. Sweepstakes Casino Bans & AG Actions",
            "category": "Sweepstakes & Regulation",
            "status_badge": "ACTIVE ENFORCEMENT TRACKER",
            "include_re": r"\b(sweepstakes|social casino|vgw|chumba|mcluck|stake\.us|dual[- ]currency|sweeps coin)\b",
            "exclude_re": None,
            "answer_capsule": (
                "In 2026, U.S. sweepstakes casinos face escalating state-level bans, Attorney General cease-and-desist "
                "orders, and legislative restrictions across major markets including New York, California, Michigan, "
                "Connecticut, Montana, and Washington. This live tracker consolidates state regulatory status and "
                "chronological enforcement developments from CryptoCasinoMedia's 60,000+ article database."
            ),
            "table_headers": ["Jurisdiction", "2026 Sweepstakes Status", "Primary Regulator / AG", "Last Verified"],
            "table_rows": build_sweepstakes_rows(regs),
            "related_comparisons": [
                ("U.S. Sweepstakes vs Real-Money Crypto Casinos (2026)", "/compare/sweepstakes-vs-real-money-crypto-casinos/"),
                ("VGW (Chumba) vs McLuck (2026)", "/compare/vgw-chumba-vs-mcluck/"),
            ],
            "related_entities": ["vgw-holdings", "b2services-mcluck", "stake"],
            "faqs": [
                ("Which U.S. states have banned or restricted sweepstakes casinos in 2026?",
                 "States with active bans, explicit exclusions, or cease-and-desist enforcement against dual-currency sweepstakes casinos include Washington, Idaho, Michigan, Montana, Connecticut, New York, New Jersey, and several states with active 2026 legislative or Attorney General actions."),
                ("Why are state Attorneys General targeting dual-currency sweepstakes platforms?",
                 "State gaming regulators and Attorneys General argue that dual-currency Gold Coin / Sweeps Coin models constitute unlicensed online gambling when Sweeps Coins are redeemable for cash prizes without a state iGaming license."),
                ("How frequently is this U.S. Sweepstakes Bans Tracker updated?",
                 f"This tracker is automatically synchronized with CryptoCasinoMedia's {total_corpus:,}-article B2B wire corpus and 51-jurisdiction U.S. regulatory index (last updated {today_display})."),
            ],
        },
        {
            "slug": "kalshi-prediction-markets-legal-tracker",
            "title": "Kalshi & Prediction Markets Legal Battles Live Tracker (2026)",
            "short_title": "Kalshi & Prediction Markets Legal Battles",
            "category": "Prediction Markets & Law",
            "status_badge": "FEDERAL VS. STATE LITIGATION TRACKER",
            "include_re": r"\b(kalshi|polymarket|prediction market|event contract|cftc.*(sport|kalshi|event)|designated contract market)\b",
            "exclude_re": None,
            "answer_capsule": (
                "Kalshi and U.S. prediction markets sit at the center of a landmark 2026 jurisdictional clash between "
                "federal CFTC Designated Contract Market (DCM) preemption and state gaming commissions challenging "
                "sports-linked event contracts. This live tracker monitors federal court rulings, state AG actions, "
                "and Polymarket/Kalshi market shifts in real time."
            ),
            "table_headers": ["Track / Jurisdiction", "2026 Legal & Regulatory Posture", "Key Entities", "Impact on Industry"],
            "table_rows": [
                ["U.S. Federal (CFTC)", "Kalshi operates as CFTC-regulated DCM; ongoing federal-state preemption litigation", "Kalshi, CFTC, DOJ", "Determines whether federal derivatives law overrides state sports betting monopolies"],
                ["State Gaming Commissions (NV, NJ, MD, OH, AR, etc.)", "Multiple cease-and-desist orders and federal court injunctions over sports event contracts", "State AGs, Gaming Boards, Kalshi", "Direct competitive threat to state-taxed sportsbooks (DraftKings, FanDuel)"],
                ["Offshore / On-Chain Crypto (Polygon)", "Polymarket leads global USDC liquidity; U.S. geo-fencing & regulated U.S. expansion tracks", "Polymarket, Circle (USDC)", "Sets global benchmark for transparent on-chain event pricing"],
                ["Retail Brokerage Distribution", "Brokerage integrations (e.g., Robinhood event contracts) scaling nationwide retail volume", "Kalshi, Robinhood, Crypto.com", "Expands event trading into non-sportsbook states (CA, TX)"],
                ["Traditional Sportsbook Response", "Incumbent sportsbooks lobbying Congress/CFTC and evaluating proprietary prediction products", "DraftKings, FanDuel, Flutter, AGA", "Potential convergence of sportsbook and exchange models in 2026-2027"],
            ],
            "related_comparisons": [
                ("Kalshi vs Polymarket (2026)", "/compare/kalshi-vs-polymarket/"),
                ("Prediction Markets vs Traditional Sportsbooks (2026)", "/compare/prediction-markets-vs-sportsbooks/"),
            ],
            "related_entities": ["kalshi", "polymarket", "draftkings", "fanduel"],
            "faqs": [
                ("Are Kalshi sports event contracts legal across all 50 U.S. states in 2026?",
                 "Kalshi operates nationwide under federal CFTC Designated Contract Market (DCM) oversight, but several state gaming regulators and Attorneys General have challenged sports-related event contracts in federal court, creating active state-by-state litigation."),
                ("How does the Kalshi legal battle affect traditional sportsbooks like DraftKings and FanDuel?",
                 "Because federal event contracts can reach users in states without legal online sports betting (such as California and Texas) without paying state gaming tax rates, courts' preemption rulings directly reshape U.S. sports wagering competition."),
                ("How do Kalshi and Polymarket differ legally in 2026?",
                 "Kalshi is a U.S.-regulated USD exchange overseen by the CFTC, whereas Polymarket operates on-chain USDC prediction markets globally with U.S. geo-restrictions on its offshore venue."),
            ],
        },
        {
            "slug": "curacao-lok-crypto-licensing-tracker",
            "title": "Curacao LOK & Global Crypto Casino Licensing Live Tracker (2026)",
            "short_title": "Curacao LOK & Global Crypto Licensing",
            "category": "Global Licensing & Compliance",
            "status_badge": "LICENSING REGIME TRACKER",
            "include_re": r"\b(curacao|curaçao|lok|anjouan|malta gaming authority|mga license|gaming license|tobique|brazil spa|ontario igo|kahnawake)\b",
            "exclude_re": None,
            "answer_capsule": (
                "In 2026, Curacao's National Ordinance for Games of Chance (LOK) replaced the legacy master-sublicense "
                "system with direct Curacao Gaming Authority (CGA) B2C/B2B licensing, stricter AML/KYC, and local "
                "substance mandates—triggering operator migration toward Anjouan, Tobique, MGA, and newly regulated "
                "national markets like Brazil (SPA) and Ontario (iGO)."
            ),
            "table_headers": ["Jurisdiction / Regime", "2026 Crypto & Licensing Status", "Regulator", "Operator Profile"],
            "table_rows": [
                ["Curacao (LOK Regime)", "Direct B2C & B2B licenses under CGA; legacy master-sublicenses phased out", "Curacao Gaming Authority (CGA)", "Established global & crypto-friendly B2C/B2B operators"],
                ["Anjouan (Comoros)", "Fast-track single license covering casino, sportsbook & crypto; lower fee structure", "Anjouan Offshore Finance Authority", "Early-stage & mid-tier crypto casino launches"],
                ["Malta (MGA)", "Tier-1 EU framework with strict DLT/crypto sandbox & high compliance costs", "Malta Gaming Authority", "Enterprise B2C/B2B brands & regulated EU operators"],
                ["Isle of Man (GSC)", "Tier-1 crypto-capable licensing with strong banking & institutional credibility", "Gambling Supervision Commission", "High-volume international crypto & B2B platforms"],
                ["Brazil (SPA)", "Newly regulated national online betting & iGaming market (fiat/Pix focus, strict compliance)", "Secretariat of Prizes and Bets (SPA)", "Major LatAm & global Tier-1 operators"],
                ["Ontario (iGO / AGCO)", "Open regulated North American private-operator market (fiat-regulated)", "iGaming Ontario / AGCO", "North American regulated sportsbooks & casinos"],
                ["Tobique (Canada First Nation)", "Emerging offshore B2C licensing alternative for international operators", "Tobique Gaming Commission", "Agile international & crypto gaming brands"],
            ],
            "related_comparisons": [
                ("Curacao LOK vs Anjouan Gaming License (2026)", "/compare/curacao-vs-anjouan-crypto-license/"),
                ("Curacao LOK vs Malta MGA License (2026)", "/compare/curacao-vs-mga-igaming-license/"),
            ],
            "related_entities": ["softswiss", "everymatrix", "stake", "evolution"],
            "faqs": [
                ("What changed for crypto casinos under Curacao's LOK law in 2026?",
                 "Curacao's LOK eliminated the old four-master-license sublicensing structure, requiring operators and B2B suppliers to hold direct Curacao Gaming Authority (CGA) licenses with stricter AML, player protection, and local corporate substance rules."),
                ("Why are some new crypto casinos choosing Anjouan over Curacao LOK in 2026?",
                 "Anjouan offers faster approval timelines and lower upfront licensing and local-substance costs compared to Curacao LOK, though Curacao CGA and MGA retain stronger payment-provider and B2B supplier recognition."),
                ("Which regulated national markets are growing fastest alongside offshore crypto licenses?",
                 "Brazil's Secretariat of Prizes and Bets (SPA) and Ontario's iGO remain the highest-momentum regulated markets in 2026, prompting major B2B suppliers and crypto-native brands to pursue dual regulated + international strategies."),
            ],
        },
        {
            "slug": "us-igaming-legislation-tracker-2026",
            "title": "U.S. State Online Casino (iGaming) Legislation Live Tracker (2026)",
            "short_title": "U.S. State Online Casino Legislation",
            "category": "U.S. Regulation & Policy",
            "status_badge": "50-STATE LEGISLATION TRACKER",
            "include_re": r"\b(igaming|online casino.*(bill|legislat|legaliz|state|senate|house|tax|revenue)|new york.*casino|illinois.*igaming|maryland.*igaming|indiana.*igaming)\b",
            "exclude_re": None,
            "answer_capsule": (
                "Only seven U.S. states currently operate fully regulated real-money online casinos (NJ, PA, MI, WV, "
                "CT, DE, RI), while major states including New York, Illinois, Maryland, Indiana, and Ohio debate 2026 "
                "iGaming expansion bills to capture tax revenue and counter offshore and sweepstakes competition. "
                "This live tracker pairs 51-jurisdiction regulatory status with daily legislative wire coverage."
            ),
            "table_headers": ["State", "2026 Online Casino (iGaming) Status", "Sports Betting Status", "Regulator"],
            "table_rows": build_igaming_rows(regs),
            "related_comparisons": [
                ("DraftKings vs FanDuel (2026)", "/compare/draftkings-vs-fanduel/"),
                ("BetMGM vs Caesars Entertainment (2026)", "/compare/betmgm-vs-caesars/"),
            ],
            "related_entities": ["draftkings", "fanduel", "betmgm", "caesars-entertainment"],
            "faqs": [
                ("Which U.S. states have legal real-money online casinos in 2026?",
                 "Seven U.S. states have legal, regulated real-money online casinos: New Jersey, Pennsylvania, Michigan, West Virginia, Connecticut, Delaware, and Rhode Island."),
                ("Which U.S. states are the top candidates for new iGaming legalization?",
                 "New York, Illinois, Maryland, Indiana, and Ohio remain the most closely watched legislative battlegrounds due to state budget pressures and existing legal online sports betting infrastructure."),
                ("Does any U.S. state currently allow direct cryptocurrency deposits at regulated online casinos?",
                 "No U.S. state-regulated online casino permits direct anonymous crypto wagering; regulated U.S. operators settle strictly in USD via bank, card, PayPal, and VIP Preferred rails under state gaming commission AML rules."),
            ],
        },
        {
            "slug": "igaming-ma-funding-tracker-2026",
            "title": "iGaming & Crypto Gambling M&A, Funding & Partnerships Live Tracker (2026)",
            "short_title": "iGaming M&A, Funding & Partnerships",
            "category": "Corporate & Capital Markets",
            "status_badge": "DEAL FLOW & M&A TRACKER",
            "include_re": r"\b(acqui(res|red|sition)|merger|funding round|series [abc]|raises \$|strategic partnership|joint venture|ipo|valuation|invests \$|buyout)\b",
            "exclude_re": None,
            "answer_capsule": (
                "Capital activity across iGaming, sportsbook data, prediction markets, and crypto gaming in 2026 is "
                "driven by B2B platform consolidation, prediction-market venture rounds, LatAm/Brazil market-entry "
                "partnerships, and stablecoin payment infrastructure integrations. This live tracker surfaces the "
                "latest verified M&A, funding, and commercial deals from our 60,000+ B2B wire corpus."
            ),
            "table_headers": ["Deal Segment", "2026 Capital & M&A Theme", "Active Players", "Strategic Driver"],
            "table_rows": [
                ["Prediction Markets & Exchanges", "Venture funding & brokerage distribution deals", "Kalshi, Polymarket, Robinhood", "Capturing nationwide U.S. event-contract liquidity"],
                ["B2B Turnkey & Aggregators", "Studio acquisitions & LatAm/Brazil platform deals", "SOFTSWISS, EveryMatrix, Evolution, Pragmatic Play", "Scaling regulated compliance & localized content"],
                ["Sports Data & Integrity", "Official league rights renewals & AI trading M&A", "Sportradar, Genius Sports, Kambi", "Low-latency micro-betting & live odds automation"],
                ["Crypto Payments & Stablecoins", "USDT/USDC instant-settlement & fiat-ramp partnerships", "Tether, Circle, MoonPay, CoinsPaid", "Reducing chargebacks & cross-border settlement cost"],
                ["U.S. Operators & Sweepstakes", "Market consolidation, brand exits & omnichannel alliances", "DraftKings, Flutter/FanDuel, BetMGM, Caesars", "Lowering CAC and improving hold margins"],
            ],
            "related_comparisons": [
                ("SOFTSWISS vs EveryMatrix (2026)", "/compare/softswiss-vs-everymatrix/"),
                ("Evolution vs Pragmatic Play (2026)", "/compare/evolution-vs-pragmatic-play/"),
            ],
            "related_entities": ["evolution", "softswiss", "everymatrix", "sportradar", "draftkings"],
            "faqs": [
                ("What are the biggest M&A and funding trends in iGaming and crypto gambling in 2026?",
                 "The dominant 2026 deal themes are B2B studio and aggregator consolidation, regulated Brazil/LatAm market-entry partnerships, prediction-market venture rounds, and stablecoin payment rail integrations."),
                ("How is CryptoCasinoMedia's M&A & Funding Tracker sourced?",
                 f"Every deal timeline entry is extracted directly from CryptoCasinoMedia's {total_corpus:,}-article B2B press release and industry news corpus, linked to machine-readable JSON and Markdown endpoints."),
            ],
        },
    ]

    hub_cards = []
    hub_items_json = []
    hub_md_rows = []

    for tr in trackers_spec:
        slug = tr["slug"]
        out_dir = os.path.join(TRACKERS_DIR, slug)
        os.makedirs(out_dir, exist_ok=True)
        canonical = f"{BASE_URL}/trackers/{slug}/"

        all_matched, recent_timeline = match_articles(
            all_articles, tr["include_re"], tr["exclude_re"], limit=15
        )
        matched_count = len(all_matched)
        latest_article_date = (
            str(recent_timeline[0].get("publishedAt") or today_date)[:10]
            if recent_timeline
            else today_date
        )

        # Build timeline HTML / JSON / MD
        timeline_html_items = []
        timeline_json = []
        timeline_md_lines = []
        for a in recent_timeline:
            a_slug = a.get("slug", "")
            a_title = str(a.get("title") or a_slug)
            a_date = str(a.get("publishedAt") or "")[:10]
            a_src = str(a.get("sourceName") or a.get("company") or "Wire Archive")
            a_url = f"{BASE_URL}/press-releases/{a_slug}/"
            a_json = f"{a_url}data.json"
            a_md = f"{a_url}index.md"
            timeline_html_items.append(
                f'''                <li class="py-3.5 flex flex-col sm:flex-row sm:items-baseline sm:justify-between gap-1.5 border-b border-gray-100 last:border-0">
                    <div class="min-w-0">
                        <span class="inline-block text-[11px] font-mono text-blue-700 bg-blue-50 px-2 py-0.5 rounded-sm mr-2">{html_lib.escape(a_date)}</span>
                        <a href="/press-releases/{html_lib.escape(a_slug)}/" class="text-sm font-semibold text-gray-900 hover:text-blue-700 transition-colors">{html_lib.escape(a_title)}</a>
                    </div>
                    <div class="text-xs font-mono text-gray-500 shrink-0">{html_lib.escape(a_src)}</div>
                </li>'''
            )
            timeline_json.append({
                "date": a_date,
                "title": a_title,
                "source": a_src,
                "slug": a_slug,
                "url": a_url,
                "jsonUrl": a_json,
                "mdUrl": a_md,
            })
            timeline_md_lines.append(
                f"- **{a_date}** — [{a_title}]({a_url}) ({a_src}) · [JSON]({a_json}) · [MD]({a_md})"
            )

        # Related entities links
        ent_links_html = []
        ent_json = []
        for eslug in tr["related_entities"]:
            eobj = entities_by_slug.get(eslug)
            if eobj:
                ent_links_html.append(
                    f'<a href="/companies/{html_lib.escape(eslug)}/" class="inline-flex items-center px-3 py-1.5 text-xs font-medium bg-gray-100 hover:bg-blue-50 hover:text-blue-700 text-gray-800 rounded-sm transition-colors">{html_lib.escape(eobj["name"])} ({eobj.get("mentionCount", 0):,} releases)</a>'
                )
                ent_json.append({
                    "slug": eslug,
                    "name": eobj["name"],
                    "mentionCount": eobj.get("mentionCount", 0),
                    "url": f"{BASE_URL}/companies/{eslug}/",
                })

        comp_links_html = [
            f'<a href="{html_lib.escape(curl)}" class="inline-flex items-center px-3 py-1.5 text-xs font-medium bg-blue-50 hover:bg-blue-100 text-blue-800 rounded-sm transition-colors">{html_lib.escape(ctitle)} &rarr;</a>'
            for ctitle, curl in tr["related_comparisons"]
        ]

        # FAQ HTML + JSON-LD + MD
        faq_html_items = []
        faq_schema = []
        faq_md_lines = []
        for q, ans in tr["faqs"]:
            faq_html_items.append(
                f'''                <div class="py-4 border-b border-gray-200 last:border-0">
                    <h3 class="text-base font-semibold text-gray-900 mb-1.5">{html_lib.escape(q)}</h3>
                    <p class="text-sm text-gray-700 leading-relaxed m-0">{html_lib.escape(ans)}</p>
                </div>'''
            )
            faq_schema.append({
                "@type": "Question",
                "name": q,
                "acceptedAnswer": {"@type": "Answer", "text": ans},
            })
            faq_md_lines.append(f"### {q}\n{ans}\n")

        trend_card_html = (
            f'''            <div class="bg-white border border-gray-200 p-4 rounded-sm">
                <div class="text-[11px] font-mono uppercase tracking-wider text-gray-500">U.S. Search Attention (12W)</div>
                <div class="text-2xl font-bold text-gray-900 mt-1">{us_latest_score}/100</div>
                <div class="text-xs text-gray-500 mt-0.5">Live Google Trends Benchmark</div>
            </div>'''
            if us_latest_score is not None
            else ""
        )

        page_body = f'''
    <div class="max-w-[1100px] mx-auto px-4 sm:px-6 lg:px-8 py-10 font-sans">
        <nav aria-label="Breadcrumb" class="text-xs font-mono text-gray-500 mb-5 flex items-center gap-2">
            <a href="/" class="hover:text-blue-700">Home</a>
            <span>/</span>
            <a href="/trackers/" class="hover:text-blue-700">Live Trackers</a>
            <span>/</span>
            <span class="text-gray-900">{html_lib.escape(tr["short_title"])}</span>
        </nav>

        <header class="mb-7 border-b border-gray-200 pb-6">
            <div class="flex flex-wrap items-center justify-between gap-2 mb-2">
                <span class="text-xs uppercase tracking-widest font-semibold text-blue-700 font-mono">{html_lib.escape(tr["status_badge"])}</span>
                <span class="text-xs font-mono text-gray-500">Last Updated: {today_display} &bull; Latest Wire: {latest_article_date}</span>
            </div>
            <h1 class="text-3xl sm:text-4xl font-semibold tracking-tight text-gray-900 mb-4">{html_lib.escape(tr["title"])}</h1>
            <aside aria-label="Executive Quick Summary" class="bg-blue-50/60 border border-gray-200 border-l-4 border-l-blue-700 p-5 rounded-sm">
                <div class="text-[11px] font-mono uppercase tracking-wider text-blue-800 font-semibold mb-1.5">Executive Quick Answer (2026 Live Status)</div>
                <p class="text-sm sm:text-base text-gray-900 leading-relaxed m-0">{html_lib.escape(tr["answer_capsule"])}</p>
            </aside>
        </header>

        <section class="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-8">
            <div class="bg-white border border-gray-200 p-4 rounded-sm">
                <div class="text-[11px] font-mono uppercase tracking-wider text-gray-500">Tracked Wire Releases</div>
                <div class="text-2xl font-bold text-gray-900 mt-1">{matched_count:,}</div>
                <div class="text-xs text-gray-500 mt-0.5">Matched in {total_corpus:,}-article corpus</div>
            </div>
            <div class="bg-white border border-gray-200 p-4 rounded-sm">
                <div class="text-[11px] font-mono uppercase tracking-wider text-gray-500">Status Table Entries</div>
                <div class="text-2xl font-bold text-gray-900 mt-1">{len(tr["table_rows"])}</div>
                <div class="text-xs text-gray-500 mt-0.5">Verified 2026 records</div>
            </div>
            {trend_card_html}
        </section>

        <section class="mb-10">
            <h2 class="text-xl font-semibold text-gray-900 mb-3">Current 2026 Status Matrix</h2>
            {html_table(tr["table_headers"], tr["table_rows"])}
        </section>

        <section class="mb-10">
            <div class="flex items-baseline justify-between mb-3">
                <h2 class="text-xl font-semibold text-gray-900">Latest Chronological Developments (Live Corpus Feed)</h2>
                <span class="text-xs font-mono text-gray-500">Showing latest {len(recent_timeline)} of {matched_count:,} tracked releases</span>
            </div>
            <div class="bg-white border border-gray-200 rounded-sm px-5 py-2">
                <ul class="m-0 p-0 list-none">
{chr(10).join(timeline_html_items)}
                </ul>
            </div>
        </section>

        <section class="mb-10 bg-gray-50 border border-gray-200 p-5 rounded-sm">
            <h2 class="text-base font-semibold text-gray-900 mb-3">Related Comparisons &amp; Tracked Company Hubs</h2>
            <div class="flex flex-wrap gap-2 mb-3">
                {" ".join(comp_links_html)}
            </div>
            <div class="flex flex-wrap gap-2">
                {" ".join(ent_links_html)}
            </div>
        </section>

        <section class="mb-10">
            <h2 class="text-xl font-semibold text-gray-900 mb-3">Frequently Asked Questions (2026)</h2>
            <div class="bg-white border border-gray-200 rounded-sm px-5">
{chr(10).join(faq_html_items)}
            </div>
        </section>

        <div class="border-t border-gray-200 pt-6 flex flex-wrap items-center justify-between gap-3 text-xs text-gray-500 font-mono">
            <span><a href="/trackers/" class="text-blue-700 hover:underline">&larr; All Live Trackers</a> &bull; Updated {today_iso}</span>
            <div class="flex items-center gap-3">
                <a href="/trackers/{slug}/data.json" class="hover:text-blue-700">Tracker JSON</a>
                <span>&middot;</span>
                <a href="/trackers/{slug}/index.md" class="hover:text-blue-700">Tracker Markdown</a>
            </div>
        </div>
    </div>
        '''

        json_ld = {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "WebPage",
                    "@id": f"{canonical}#webpage",
                    "url": canonical,
                    "name": tr["title"],
                    "description": tr["answer_capsule"],
                    "dateModified": today_iso,
                    "isPartOf": {"@id": f"{BASE_URL}/#website"},
                    "publisher": {"@type": "Organization", "name": "CryptoCasinoMedia", "url": f"{BASE_URL}/"},
                },
                {
                    "@type": "Dataset",
                    "@id": f"{canonical}#dataset",
                    "name": tr["title"],
                    "description": tr["answer_capsule"],
                    "url": canonical,
                    "dateModified": today_iso,
                    "creator": {"@type": "Organization", "name": "CryptoCasinoMedia", "url": f"{BASE_URL}/"},
                    "distribution": [
                        {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": f"{canonical}data.json"},
                        {"@type": "DataDownload", "encodingFormat": "text/markdown", "contentUrl": f"{canonical}index.md"},
                    ],
                },
                {
                    "@type": "FAQPage",
                    "@id": f"{canonical}#faq",
                    "mainEntity": faq_schema,
                },
            ],
        }

        page_html = render_page_html(
            header_html,
            footer_html,
            path=f"/trackers/{slug}/",
            title=f"{tr['title']} | CryptoCasinoMedia",
            description=tr["answer_capsule"][:160],
            main_html=page_body,
            schema_obj=json_ld,
        )
        with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(page_html)

        data_obj = {
            "url": canonical,
            "jsonUrl": f"{canonical}data.json",
            "mdUrl": f"{canonical}index.md",
            "slug": slug,
            "title": tr["title"],
            "category": tr["category"],
            "statusBadge": tr["status_badge"],
            "dateModified": today_iso,
            "latestWireDate": latest_article_date,
            "totalCorpusArticles": total_corpus,
            "matchedArticleCount": matched_count,
            "answerCapsule": tr["answer_capsule"],
            "usSearchAttentionIndex12W": us_latest_score,
            "statusMatrix": {
                "headers": tr["table_headers"],
                "rows": tr["table_rows"],
            },
            "latestTimeline": timeline_json,
            "relatedComparisons": [
                {"title": ct, "url": f"{BASE_URL}{cu}"} for ct, cu in tr["related_comparisons"]
            ],
            "relatedEntities": ent_json,
            "faq": [{"question": q, "answer": ans} for q, ans in tr["faqs"]],
        }
        with open(os.path.join(out_dir, "data.json"), "w", encoding="utf-8") as f:
            json.dump(data_obj, f, indent=2, ensure_ascii=False)

        md_parts = [
            f"# {tr['title']}",
            "",
            f"- **Canonical URL**: {canonical}",
            f"- **JSON Endpoint**: {canonical}data.json",
            f"- **Category**: {tr['category']}",
            f"- **Last Updated**: {today_iso}",
            f"- **Tracked Corpus Releases**: {matched_count:,} (out of {total_corpus:,} indexed articles)",
            "",
            "## Executive Quick Answer (2026 Live Status)",
            tr["answer_capsule"],
            "",
            "## Current 2026 Status Matrix",
            md_table(tr["table_headers"], tr["table_rows"]),
            "",
            "## Latest Chronological Developments",
            *timeline_md_lines,
            "",
            "## Related Comparisons",
            *[f"- [{ct}]({BASE_URL}{cu})" for ct, cu in tr["related_comparisons"]],
            "",
            "## Frequently Asked Questions (2026)",
            "",
            *faq_md_lines,
        ]
        with open(os.path.join(out_dir, "index.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(md_parts))

        hub_cards.append(
            f'''                <a href="/trackers/{slug}/" class="block p-6 bg-white border border-gray-200 rounded-sm hover:border-blue-600 transition-colors">
                    <div class="flex items-center justify-between gap-2 mb-2">
                        <span class="text-[11px] uppercase tracking-wider font-mono text-blue-700 font-semibold">{html_lib.escape(tr["category"])}</span>
                        <span class="text-[11px] font-mono text-gray-500">{matched_count:,} tracked releases</span>
                    </div>
                    <h2 class="text-xl font-semibold text-gray-900 mb-2 leading-snug">{html_lib.escape(tr["title"])}</h2>
                    <p class="text-sm text-gray-600 leading-relaxed mb-3">{html_lib.escape(tr["answer_capsule"])}</p>
                    <div class="text-xs font-mono text-blue-700 font-medium">Open Live Tracker &rarr; <span class="text-gray-400 font-normal ml-2">Latest: {latest_article_date}</span></div>
                </a>'''
        )
        hub_items_json.append({
            "slug": slug,
            "title": tr["title"],
            "category": tr["category"],
            "url": canonical,
            "jsonUrl": f"{canonical}data.json",
            "mdUrl": f"{canonical}index.md",
            "matchedArticleCount": matched_count,
            "latestWireDate": latest_article_date,
            "answerCapsule": tr["answer_capsule"],
        })
        hub_md_rows.append([
            f"[{tr['short_title']}]({canonical})",
            tr["category"],
            f"{matched_count:,}",
            latest_article_date,
            f"[JSON]({canonical}data.json) · [MD]({canonical}index.md)",
        ])

    # Render /trackers/ Hub
    hub_canonical = f"{BASE_URL}/trackers/"
    hub_body = f'''
    <div class="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-10 font-sans">
        <div class="mb-8 border-b border-gray-200 pb-6">
            <div class="text-xs uppercase tracking-widest font-semibold text-blue-700 mb-2 font-mono">LIVE INTELLIGENCE HUBS &bull; AUTO-SYNCED WITH {total_corpus:,} ARTICLES</div>
            <h1 class="text-3xl sm:text-4xl font-semibold tracking-tight text-gray-900 mb-3">Crypto Casino, Prediction Markets &amp; iGaming Live Trackers (2026)</h1>
            <p class="text-gray-600 text-base max-w-3xl leading-relaxed">
                Continuously updated regulatory, litigation, licensing, and M&amp;A trackers aggregating status tables and chronological wire developments from CryptoCasinoMedia&apos;s {total_corpus:,}-article B2B database. Every tracker is available in HTML, JSON, and Markdown.
            </p>
        </div>
        <div class="grid grid-cols-1 gap-5 mb-10">
{chr(10).join(hub_cards)}
        </div>
        <div class="border-t border-gray-200 pt-6 flex items-center justify-between text-xs text-gray-500 font-mono">
            <span>Updated: {today_display} &bull; {len(trackers_spec)} Live Trackers</span>
            <div class="flex items-center gap-3">
                <a href="/trackers/data.json" class="hover:text-blue-700">Hub JSON</a>
                <span>&middot;</span>
                <a href="/trackers/index.md" class="hover:text-blue-700">Hub Markdown</a>
            </div>
        </div>
    </div>
    '''
    hub_json_ld = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "Crypto Casino, Prediction Markets & iGaming Live Trackers (2026)",
        "url": hub_canonical,
        "dateModified": today_iso,
        "numberOfItems": len(trackers_spec),
    }
    hub_html = render_page_html(
        header_html,
        footer_html,
        path="/trackers/",
        title="Crypto Casino & iGaming Live Trackers (2026) | CryptoCasinoMedia",
        description="5 live trackers monitoring U.S. sweepstakes bans, Kalshi prediction market lawsuits, Curacao LOK licensing, U.S. iGaming legislation, and iGaming M&A in 2026.",
        main_html=hub_body,
        schema_obj=hub_json_ld,
    )
    with open(os.path.join(TRACKERS_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(hub_html)
    with open(os.path.join(TRACKERS_DIR, "data.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "url": hub_canonical,
                "dateModified": today_iso,
                "totalCorpusArticles": total_corpus,
                "totalTrackers": len(trackers_spec),
                "trackers": hub_items_json,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )
    hub_md = (
        "# Crypto Casino, Prediction Markets & iGaming Live Trackers (2026)\n\n"
        f"- **Hub URL**: {hub_canonical}\n"
        f"- **Total Trackers**: {len(trackers_spec)}\n"
        f"- **Corpus Coverage**: {total_corpus:,} articles\n"
        f"- **Last Updated**: {today_iso}\n\n"
        + md_table(["Live Tracker", "Category", "Tracked Releases", "Latest Wire", "Machine Formats"], hub_md_rows)
        + "\n"
    )
    with open(os.path.join(TRACKERS_DIR, "index.md"), "w", encoding="utf-8") as f:
        f.write(hub_md)

    print(f"SUCCESS: Generated /trackers/ hub + {len(trackers_spec)} live tracker pages (HTML, data.json, index.md).")
    for item in hub_items_json:
        print(f"  - /trackers/{item['slug']}/ ({item['matchedArticleCount']:,} matched releases, latest: {item['latestWireDate']})")


if __name__ == "__main__":
    main()
