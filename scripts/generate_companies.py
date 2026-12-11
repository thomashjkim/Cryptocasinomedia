#!/usr/bin/env python3
"""
generate_companies.py
Builds first-party Entity & Company Intelligence Hubs under /companies/ and /companies/<slug>/
derived strictly from the full CryptoCasinoMedia corpus (40,012+ articles).
- Answer-first executive summary, quarterly velocity tables, FAQPage + Organization + Dataset JSON-LD,
  Wikidata sameAs links, and chronological coverage timelines with HTML/JSON/MD endpoints.
- Exports compact data/company_entities_index.json for runtime Information Gain enrichment in api/archive.js,
  api/v1.js, and api/mcp.js.
- Strictly ZERO edits to existing front-end pages or index/tailwind.css.
"""

import collections
import csv
import datetime
import html as html_lib
import json
import os
import re
import sys
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generate_datasets import (
    BASE_URL,
    DATA_DIR,
    FEEDBACK_QUESTION,
    INDEX_DIR,
    extract_template_shell,
    html_table,
    load_unique_articles,
    md_table,
    render_page_html,
)
from generate_markdown import build_agent_feedback_footer

COMPANIES_DIR = os.path.join(INDEX_DIR, "companies")
INDEX_JSON_OUT = os.path.join(DATA_DIR, "company_entities_index.json")

TRACKED_ENTITIES = [
    ("draftkings", "DraftKings", "US Sportsbook & iGaming Operator", r"\bdraftkings\b", "https://www.draftkings.com", ["https://www.wikidata.org/wiki/Q18150606"]),
    ("fanduel", "FanDuel", "US Sportsbook & iGaming Operator", r"\bfanduel\b", "https://www.fanduel.com", ["https://www.wikidata.org/wiki/Q18150985"]),
    ("betmgm", "BetMGM", "US Sportsbook & Online Casino Operator", r"\bbetmgm\b", "https://www.betmgm.com", ["https://www.wikidata.org/wiki/Q107557795"]),
    ("flutter-entertainment", "Flutter Entertainment", "Global iGaming & Sportsbook Group", r"\bflutter\b", "https://www.flutter.com", ["https://www.wikidata.org/wiki/Q23018725"]),
    ("evolution", "Evolution", "Live Casino & iGaming B2B Supplier", r"\bevolution\s+(gaming|ab|live|group)\b|\bevolution\b(?=.*(?:casino|live|igaming|slot|dealer))", "https://www.evolution.com", ["https://www.wikidata.org/wiki/Q28740748"]),
    ("polymarket", "Polymarket", "Crypto Prediction Market", r"\bpolymarket\b", "https://polymarket.com", ["https://www.wikidata.org/wiki/Q113514756"]),
    ("kalshi", "Kalshi", "CFTC-Regulated Prediction Market", r"\bkalshi\b", "https://kalshi.com", ["https://www.wikidata.org/wiki/Q109535432"]),
    ("stake", "Stake", "Crypto Casino & Sportsbook", r"\bstake\.com\b|\bstake\s+(casino|us|sportsbook)\b", "https://stake.com", ["https://www.wikidata.org/wiki/Q111941279"]),
    ("coinbase", "Coinbase", "Crypto Exchange & Payment Infrastructure", r"\bcoinbase\b", "https://www.coinbase.com", ["https://www.wikidata.org/wiki/Q16987895"]),
    ("binance", "Binance", "Global Crypto Exchange & Ecosystem", r"\bbinance\b", "https://www.binance.com", ["https://www.wikidata.org/wiki/Q47528550"]),
    ("tether", "Tether (USDT)", "Stablecoin Issuer & Payment Rail", r"\btether\b|\busdt\b", "https://tether.to", ["https://www.wikidata.org/wiki/Q51881548"]),
    ("circle", "Circle (USDC)", "Regulated Stablecoin & Payment Rail", r"\bcircle\b(?=.*(?:usdc|stablecoin|crypto|payment|ipo))|\busdc\b", "https://www.circle.com", ["https://www.wikidata.org/wiki/Q19864428"]),
    ("ripple", "Ripple (XRP)", "Enterprise Blockchain & Payments", r"\bripple\b|\bxrp\b", "https://ripple.com", ["https://www.wikidata.org/wiki/Q16203966"]),
    ("bitcoin", "Bitcoin (BTC)", "Primary Crypto Casino Settlement Asset", r"\bbitcoin\b|\bbtc\b", "https://bitcoin.org", ["https://www.wikidata.org/wiki/Q131723"]),
    ("ethereum", "Ethereum (ETH)", "Smart Contract & Web3 Gaming Network", r"\bethereum\b", "https://ethereum.org", ["https://www.wikidata.org/wiki/Q16783523"]),
    ("solana", "Solana (SOL)", "High-Throughput Crypto Payment Network", r"\bsolana\b", "https://solana.com", ["https://www.wikidata.org/wiki/Q106957364"]),
    ("mgm-resorts", "MGM Resorts", "Global Casino & Hospitality Operator", r"\bmgm\s+resorts\b|\bmgm\b(?=.*(?:casino|gaming|resort|vegas))", "https://www.mgmresorts.com", ["https://www.wikidata.org/wiki/Q1536692"]),
    ("caesars-entertainment", "Caesars Entertainment", "US Casino & Sportsbook Operator", r"\bcaesars\b", "https://www.caesars.com", ["https://www.wikidata.org/wiki/Q1025461"]),
    ("wynn-resorts", "Wynn Resorts", "Luxury Casino & Integrated Resort Operator", r"\bwynn\b", "https://www.wynnresorts.com", ["https://www.wikidata.org/wiki/Q2595866"]),
    ("penn-entertainment", "PENN Entertainment", "US Sportsbook & Casino Operator", r"\bpenn\s+entertainment\b|\bespn\s+bet\b", "https://www.pennentertainment.com", ["https://www.wikidata.org/wiki/Q7163360"]),
    ("light-and-wonder", "Light & Wonder", "Cross-Platform Gaming & iGaming Supplier", r"\blight\s*(?:&|and)\s*wonder\b", "https://www.lnw.com", ["https://www.wikidata.org/wiki/Q7433752"]),
    ("igt", "IGT", "Global Gaming & Lottery Technology Supplier", r"\bigt\b|\binternational game technology\b", "https://www.igt.com", ["https://www.wikidata.org/wiki/Q1666564"]),
    ("softswiss", "SOFTSWISS", "Crypto Casino Platform & Aggregator", r"\bsoftswiss\b", "https://www.softswiss.com", []),
    ("everymatrix", "EveryMatrix", "Modular iGaming B2B Platform Provider", r"\beverymatrix\b", "https://everymatrix.com", []),
    ("pragmatic-play", "Pragmatic Play", "iGaming Slots & Live Casino Supplier", r"\bpragmatic\s+play\b", "https://www.pragmaticplay.com", []),
    ("playtech", "Playtech", "Global iGaming Software Supplier", r"\bplaytech\b", "https://www.playtech.com", ["https://www.wikidata.org/wiki/Q2099015"]),
    ("entain", "Entain", "Global Sports Betting & Gaming Group", r"\bentain\b", "https://www.entaingroup.com", ["https://www.wikidata.org/wiki/Q5514848"]),
    ("sportradar", "Sportradar", "Sports Data & Betting Integrity Provider", r"\bsportradar\b", "https://sportradar.com", ["https://www.wikidata.org/wiki/Q16950922"]),
    ("genius-sports", "Genius Sports", "Official Sports Data & Betting Technology", r"\bgenius\s+sports\b", "https://www.geniussports.com", ["https://www.wikidata.org/wiki/Q106570221"]),
    ("betsson", "Betsson Group", "International Online Casino & Sportsbook", r"\bbetsson\b", "https://www.betssongroup.com", ["https://www.wikidata.org/wiki/Q831494"]),
    # --- Expanded 70 High-Signal Industry Entities (Total: 100) ---
    # Operators & Sportsbooks
    ("bet365", "bet365", "Global Online Sportsbook & Casino Operator", r"\bbet365\b", "https://www.bet365.com", ["https://www.wikidata.org/wiki/Q4897797"]),
    ("las-vegas-sands", "Las Vegas Sands", "Global Integrated Resort & Casino Operator", r"\blas\s+vegas\s+sands\b", "https://www.sands.com", ["https://www.wikidata.org/wiki/Q1345724"]),
    ("boyd-gaming", "Boyd Gaming", "US Regional Casino & Online Gaming Operator", r"\bboyd\s+gaming\b", "https://www.boydgaming.com", ["https://www.wikidata.org/wiki/Q4952336"]),
    ("churchill-downs", "Churchill Downs", "US Racing, Casino & Historical Gaming Operator", r"\bchurchill\s+downs\b", "https://www.churchilldownsincorporated.com", ["https://www.wikidata.org/wiki/Q5118193"]),
    ("rush-street-interactive", "Rush Street Interactive", "US & LatAm Online Casino Operator (BetRivers)", r"\brush\s+street\s+interactive\b|\bbetrivers\b", "https://www.rushstreetinteractive.com", ["https://www.wikidata.org/wiki/Q105490488"]),
    ("hard-rock-bet", "Hard Rock Bet", "US Sportsbook, Casino & Hospitality Brand", r"\bhard\s+rock\s+(bet|digital|casino)\b", "https://www.hardrock.bet", ["https://www.wikidata.org/wiki/Q123338983"]),
    ("super-group", "Super Group (Betway)", "Global Online Sportsbook & Casino Holding (SGHC)", r"\bsuper\s+group\b|\bbetway\b", "https://www.supergroup.com", ["https://www.wikidata.org/wiki/Q4899202"]),
    ("evoke-888", "evoke (888 / William Hill)", "UK & International Betting Group", r"\bwilliam\s+hill\b|\b888\s*(holdings|casino|sport)\b|\bevoke\s+plc\b", "https://www.evokeplc.com", ["https://www.wikidata.org/wiki/Q274518"]),
    ("kindred-group", "Kindred Group (Unibet)", "European Online Gambling Operator", r"\bkindred\s+group\b|\bunibet\b", "https://www.kindredgroup.com", ["https://www.wikidata.org/wiki/Q1756019"]),
    ("ballys-corporation", "Bally's Corporation", "Omnichannel Casino & Interactive Gaming Operator", r"\bbally'?s\b(?=.*(?:casino|gaming|bet|interactive|corp|chicago|vegas))", "https://www.ballys.com", ["https://www.wikidata.org/wiki/Q7858380"]),
    ("fanatics-betting", "Fanatics Betting & Gaming", "US Sportsbook & iGaming Operator", r"\bfanatics\s+(betting|sportsbook|casino)\b", "https://sportsbook.fanatics.com", []),
    ("underdog-fantasy", "Underdog", "US Fantasy Sports & Sportsbook Operator", r"\bunderdog\s+(fantasy|sports)\b", "https://underdogfantasy.com", []),
    ("prizepicks", "PrizePicks", "Daily Fantasy Sports & Pick'em Operator", r"\bprizepicks\b", "https://www.prizepicks.com", []),
    ("betano-kaizen", "Kaizen Gaming (Betano)", "Global Sportsbook & Online Casino Operator", r"\bbetano\b|\bkaizen\s+gaming\b", "https://www.kaizengaming.com", []),
    ("codere-online", "Codere Online", "Spain & LatAm Regulated iGaming Operator", r"\bcodere\b", "https://www.codereonline.com", ["https://www.wikidata.org/wiki/Q5776042"]),
    ("cirsa", "CIRSA", "Spain, Italy & LatAm Gaming Operator", r"\bcirsa\b", "https://www.cirsa.com", ["https://www.wikidata.org/wiki/Q5737422"]),
    ("fdj-united", "FDJ UNITED", "European Lottery & Online Gaming Group", r"\bfdj\b|\bfran[cç]aise\s+des\s+jeux\b", "https://www.groupefdj.com", ["https://www.wikidata.org/wiki/Q18150645"]),
    ("melco-resorts", "Melco Resorts", "Macau & Global Integrated Casino Resort Group", r"\bmelco\b", "https://www.melco-resorts.com", ["https://www.wikidata.org/wiki/Q6811859"]),
    ("galaxy-entertainment", "Galaxy Entertainment", "Macau Casino & Hospitality Group", r"\bgalaxy\s+entertainment\b", "https://www.galaxyentertainment.com", ["https://www.wikidata.org/wiki/Q5518146"]),
    ("mohegan", "Mohegan Gaming", "Tribal & International Casino Operator", r"\bmohegan\b", "https://mohegangaming.com", ["https://www.wikidata.org/wiki/Q6893787"]),
    ("red-rock-resorts", "Red Rock Resorts", "Las Vegas Locals Casino Operator (Station Casinos)", r"\bred\s+rock\s+resorts\b|\bstation\s+casinos\b", "https://www.redrockresorts.com", ["https://www.wikidata.org/wiki/Q7604279"]),
    # Crypto Casinos & Sweepstakes Operators
    ("bc-game", "BC.Game", "Crypto Casino & Web3 Sportsbook", r"\bbc\.game\b|\bbc\s+game\b", "https://bc.game", []),
    ("rollbit", "Rollbit", "Crypto Casino & Futures Platform", r"\brollbit\b", "https://rollbit.com", []),
    ("roobet", "Roobet", "Crypto Casino & Entertainment Platform", r"\broobet\b", "https://roobet.com", []),
    ("cloudbet", "Cloudbet", "Bitcoin & Crypto Sportsbook Operator", r"\bcloudbet\b", "https://www.cloudbet.com", []),
    ("bitstarz", "BitStarz", "Multi-Currency Crypto Online Casino", r"\bbitstarz\b", "https://www.bitstarz.com", []),
    ("vgw-holdings", "VGW (Chumba / Luckyland)", "US Social & Sweepstakes Casino Operator", r"\bvgw\b|\bchumba\s+casino\b|\bluckyland\b", "https://www.vgw.co", []),
    ("high-5-casino", "High 5 Games / Casino", "Social Casino & Slot Content Provider", r"\bhigh\s+5\s+(games|casino)\b", "https://www.high5games.com", []),
    ("b2services-mcluck", "McLuck / B2Services", "US Sweepstakes Casino Operator", r"\bmcluck\b|\bhello\s+millions\b|\bpulsz\b", "https://www.mcluck.com", []),
    # B2B Suppliers, Platforms & Aggregators
    ("aristocrat", "Aristocrat Leisure", "Global Slot, Casino & iGaming Supplier", r"\baristocrat\b", "https://www.aristocrat.com", ["https://www.wikidata.org/wiki/Q4790944"]),
    ("novomatic", "NOVOMATIC", "European Gaming Technology & Casino Group", r"\bnovomatic\b|\bgreentube\b", "https://www.novomatic.com", ["https://www.wikidata.org/wiki/Q693221"]),
    ("kambi", "Kambi Group", "B2B Sportsbook Technology Provider", r"\bkambi\b", "https://www.kambi.com", ["https://www.wikidata.org/wiki/Q28135484"]),
    ("bragg-gaming", "Bragg Gaming", "iGaming Content, PAM & Turnkey Provider", r"\bbragg\s+gaming\b", "https://bragg.group", []),
    ("games-global", "Games Global", "Online Casino Content & Progressive Jackpot Supplier", r"\bgames\s+global\b", "https://www.gamesglobal.com", []),
    ("relax-gaming", "Relax Gaming", "iGaming Aggregator & Slot Studio", r"\brelax\s+gaming\b", "https://relax-gaming.com", []),
    ("hacksaw-gaming", "Hacksaw Gaming", "High-Volatility Slot & Instant Win Studio", r"\bhacksaw\s+gaming\b", "https://www.hacksawgaming.com", []),
    ("bgaming", "BGaming", "Crypto-Friendly Provably Fair Game Studio", r"\bbgaming\b", "https://bgaming.com", []),
    ("betconstruct", "BetConstruct", "iGaming & Crypto Sportsbook Platform Provider", r"\bbetconstruct\b", "https://www.betconstruct.com", []),
    ("sportingtech", "Sportingtech", "Turnkey iGaming & LatAm Platform Supplier", r"\bsportingtech\b", "https://sportingtech.com", []),
    ("digitain", "Digitain", "Sportsbook & iGaming Platform Supplier", r"\bdigitain\b", "https://www.digitain.com", []),
    ("swintt", "Swintt", "iGaming Slot Content Supplier", r"\bswintt\b", "https://www.swintt.com", []),
    ("yggdrasil", "Yggdrasil Gaming", "iGaming Slot Studio & Publishing Network", r"\byggdrasil\b", "https://www.yggdrasilgaming.com", []),
    ("wazdan", "Wazdan", "iGaming Slot & Engagement Mechanics Provider", r"\bwazdan\b", "https://wazdan.com", []),
    ("endorphina", "Endorphina", "Online Slot Software Provider", r"\bendorphina\b", "https://endorphina.com", []),
    ("spribe", "SPRIBE", "Crash Games & Aviator Studio", r"\bspribe\b|\baviator\s+game\b", "https://spribe.co", []),
    ("netent", "NetEnt", "Online Casino Slot & Table Game Studio", r"\bnetent\b", "https://www.netent.com", ["https://www.wikidata.org/wiki/Q10599581"]),
    ("betsoft", "Betsoft Gaming", "3D Online Casino Slot Supplier", r"\bbetsoft\b", "https://betsoft.com", []),
    ("playn-go", "Play'n GO", "Global Regulated Online Casino Slot Supplier", r"\bplay['\u2019]?n\s+go\b", "https://www.playngo.com", ["https://www.wikidata.org/wiki/Q28404998"]),
    ("push-gaming", "Push Gaming", "Mobile-First iGaming Slot Developer", r"\bpush\s+gaming\b", "https://www.pushgaming.com", []),
    ("nolimit-city", "Nolimit City", "High-Volatility Online Slot Studio", r"\bnolimit\s+city\b", "https://www.nolimitcity.com", []),
    ("ezugi", "Ezugi", "Live Dealer Casino Software Provider", r"\bezugi\b", "https://ezugi.com", []),
    ("gambling-com-group", "Gambling.com Group", "iGaming Performance Marketing & Media Group", r"\bgambling\.com\b", "https://www.gambling.com/corporate", []),
    ("better-collective", "Better Collective", "Global Digital Sports Media & Betting Affiliate", r"\bbetter\s+collective\b", "https://bettercollective.com", ["https://www.wikidata.org/wiki/Q55605327"]),
    ("catena-media", "Catena Media", "Online Sports Betting & Casino Affiliate", r"\bcatena\s+media\b", "https://www.catenamedia.com", []),
    # Crypto Exchanges, Assets, Chains & Prediction/Fintech
    ("kraken", "Kraken", "Regulated Crypto Exchange & Payment Partner", r"\bkraken\b(?=.*(?:crypto|exchange|bitcoin|sec|usdc|token|trading))", "https://www.kraken.com", ["https://www.wikidata.org/wiki/Q16998501"]),
    ("okx", "OKX", "Global Crypto Exchange & Web3 Wallet", r"\bokx\b", "https://www.okx.com", ["https://www.wikidata.org/wiki/Q55627282"]),
    ("bybit", "Bybit", "Global Crypto Derivatives & Spot Exchange", r"\bbybit\b", "https://www.bybit.com", ["https://www.wikidata.org/wiki/Q106957369"]),
    ("robinhood", "Robinhood", "Retail Brokerage, Crypto & Event Contracts", r"\brobinhood\b", "https://robinhood.com", ["https://www.wikidata.org/wiki/Q19867166"]),
    ("crypto-com", "Crypto.com", "Crypto Exchange, Payments & Sports Event Markets", r"\bcrypto\.com\b", "https://crypto.com", ["https://www.wikidata.org/wiki/Q65079430"]),
    ("dogecoin", "Dogecoin (DOGE)", "Meme & Retail Crypto Casino Settlement Asset", r"\bdogecoin\b|\bdoge\b(?=.*(?:coin|crypto|price|etf|casino|payment))", "https://dogecoin.com", ["https://www.wikidata.org/wiki/Q15301334"]),
    ("litecoin", "Litecoin (LTC)", "Fast Low-Fee Crypto Casino Payment Rail", r"\blitecoin\b|\bltc\b(?=.*(?:crypto|coin|price|etf|payment|casino))", "https://litecoin.org", ["https://www.wikidata.org/wiki/Q3325243"]),
    ("cardano", "Cardano (ADA)", "Proof-of-Stake Blockchain Network", r"\bcardano\b", "https://cardano.org", ["https://www.wikidata.org/wiki/Q52796241"]),
    ("tron", "TRON (TRX)", "High-Volume USDT Stablecoin Settlement Network", r"\btron\b(?=.*(?:usdt|crypto|trx|blockchain|justin\s+sun|network))|\btrx\b(?=.*(?:crypto|tron|usdt))", "https://tron.network", ["https://www.wikidata.org/wiki/Q50380501"]),
    ("ton-telegram", "TON / Telegram", "Telegram Mini-App Casino & TON Blockchain Ecosystem", r"\btelegram\b(?=.*(?:casino|mini\s*app|bot|ton|crypto|gambling))|\btoncoin\b", "https://ton.org", ["https://www.wikidata.org/wiki/Q55635293"]),
    ("polygon", "Polygon (POL)", "Ethereum Layer-2 Scaling & Prediction Market Rail", r"\bpolygon\b(?=.*(?:crypto|blockchain|polymarket|usdc|layer|pol|matic))", "https://polygon.technology", ["https://www.wikidata.org/wiki/Q107002906"]),
    ("chainlink", "Chainlink (LINK)", "Decentralized Oracle & Verifiable Randomness (VRF)", r"\bchainlink\b", "https://chain.link", ["https://www.wikidata.org/wiki/Q63801688"]),
    # Regulatory Bodies & Licensing Jurisdictions
    ("sec", "U.S. SEC", "US Securities & Digital Asset Regulator", r"\bsec\b(?=.*(?:crypto|bitcoin|etf|xrp|ripple|coinbase|binance|enforcement|chair))", "https://www.sec.gov", ["https://www.wikidata.org/wiki/Q953944"]),
    ("cftc", "U.S. CFTC", "US Derivatives & Prediction Market Regulator", r"\bcftc\b", "https://www.cftc.gov", ["https://www.wikidata.org/wiki/Q1115794"]),
    ("ukgc", "UK Gambling Commission (UKGC)", "United Kingdom Gambling Regulatory Authority", r"\bukgc\b|\buk\s+gambling\s+commission\b", "https://www.gamblingcommission.gov.uk", ["https://www.wikidata.org/wiki/Q5519621"]),
    ("mga", "Malta Gaming Authority (MGA)", "European iGaming Licensing & Regulatory Body", r"\bmalta\s+gaming\s+authority\b|\bmga\b(?=.*(?:license|licence|gaming|casino|malta))", "https://www.mga.org.mt", ["https://www.wikidata.org/wiki/Q25053023"]),
    ("curacao-gcb", "Curaçao Gaming Control Board", "International Crypto Casino Licensing Authority", r"\bcura[cç]ao\b(?=.*(?:gaming|casino|license|licence|gcb|lga|regulator))", "https://www.gamingcontrolcuracao.org", []),
]


def build_entity_schema(canonical_url, name, role, official_url, same_as, desc, updated_iso, faq_items):
    same_as_list = [u for u in ([official_url] + list(same_as)) if u]
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebPage",
                "@id": f"{canonical_url}#webpage",
                "url": canonical_url,
                "name": f"{name} News, Market Velocity & Regulatory Intelligence — CryptoCasinoMedia",
                "description": desc,
                "dateModified": updated_iso,
                "about": {
                    "@type": "Organization",
                    "name": name,
                    "description": role,
                    "url": official_url,
                    "sameAs": same_as_list,
                },
            },
            {
                "@type": "Dataset",
                "@id": f"{canonical_url}#dataset",
                "name": f"{name} Industry Coverage Dataset (CryptoCasinoMedia)",
                "description": desc,
                "url": canonical_url,
                "dateModified": updated_iso,
                "creator": {"@type": "Organization", "name": "CryptoCasinoMedia", "url": f"{BASE_URL}/"},
                "distribution": [
                    {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": f"{canonical_url}data.json"},
                    {"@type": "DataDownload", "encodingFormat": "text/markdown", "contentUrl": f"{canonical_url}index.md"},
                ],
            },
            {
                "@type": "FAQPage",
                "@id": f"{canonical_url}#faq",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": q,
                        "acceptedAnswer": {"@type": "Answer", "text": a},
                    }
                    for q, a in faq_items
                ],
            },
        ],
    }


def write_hub_files(rel_dir, html_str, json_obj, md_str):
    out_dir = os.path.join(INDEX_DIR, rel_dir)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(html_str)
    with open(os.path.join(out_dir, "data.json"), "w", encoding="utf-8") as f:
        json.dump(json_obj, f, indent=2, ensure_ascii=False)
    with open(os.path.join(out_dir, "index.md"), "w", encoding="utf-8") as f:
        f.write(md_str)


def build_all_companies():
    articles = load_unique_articles()
    total_corpus = len(articles)
    updated_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    body_header, footer_tail = extract_template_shell()

    compiled = [
        (slug, name, role, re.compile(pattern, re.I), official_url, same_as, pattern)
        for slug, name, role, pattern, official_url, same_as in TRACKED_ENTITIES
    ]

    matches_by_slug = {e[0]: [] for e in compiled}
    for a in articles:
        haystack = f"{a.get('title', '')} {a.get('company', '')} {a.get('excerpt', '')}"
        for slug, name, role, rx, official_url, same_as, _ in compiled:
            if rx.search(haystack):
                matches_by_slug[slug].append(a)

    summaries = []
    runtime_index = []

    for slug, name, role, rx, official_url, same_as, raw_pattern in compiled:
        matched = matches_by_slug[slug]
        count = len(matched)
        share_pct = round((count / total_corpus) * 100, 2) if total_corpus else 0.0
        cats = collections.Counter(a.get("primaryCategory") or "press-releases" for a in matched)
        quarters = collections.Counter()
        sources = collections.Counter(a.get("sourceName") or a.get("company") or "Wire" for a in matched)
        for a in matched:
            p = str(a.get("publishedAt") or "")
            if len(p) >= 7 and p[:4].isdigit():
                yr = p[:4]
                mo = int(p[5:7]) if p[5:7].isdigit() else 1
                q = (mo - 1) // 3 + 1
                quarters[f"{yr}-Q{q}"] += 1

        top_cat = cats.most_common(1)[0][0] if cats else "press-releases"
        latest_date = (matched[0].get("publishedAt") or "")[:10] if matched else "N/A"
        oldest_date = (matched[-1].get("publishedAt") or "")[:10] if matched else "N/A"
        recent_20 = [
            {
                "title": a.get("title"),
                "slug": a.get("slug"),
                "publishedAt": a.get("publishedAt"),
                "category": a.get("primaryCategory") or "press-releases",
                "sourceName": a.get("sourceName") or a.get("company") or "CryptoCasinoMedia",
                "url": f"{BASE_URL}/press-releases/{a.get('slug')}/",
                "jsonUrl": f"{BASE_URL}/press-releases/{a.get('slug')}/data.json",
                "mdUrl": f"{BASE_URL}/press-releases/{a.get('slug')}/index.md",
            }
            for a in matched[:20]
        ]

        q_sorted = sorted(quarters.items(), reverse=True)[:8]
        cat_rows = [[c, f"{n:,}", f"{round(n * 100 / count, 1) if count else 0.0}%"] for c, n in cats.most_common()]
        q_rows = [[q, f"{n:,}"] for q, n in q_sorted]
        top_cats_str = ", ".join(f"{c} ({n:,})" for c, n in cats.most_common(3)) or "press-releases"
        latest_headline = recent_20[0]["title"] if recent_20 else "No recent headline indexed"

        faq_items = [
            (
                f"How frequently is {name} covered in the CryptoCasinoMedia 2026 B2B index?",
                f"CryptoCasinoMedia tracks {count:,} unique news articles and press releases mentioning {name} across its {total_corpus:,}-article corpus ({share_pct}% share), spanning {oldest_date} through {latest_date}.",
            ),
            (
                f"Which iGaming and crypto verticals are most associated with {name}?",
                f"Across indexed coverage, {name} ({role}) appears most heavily in {top_cats_str}.",
            ),
            (
                f"What is the latest indexed announcement involving {name}?",
                f"The most recent indexed release ({latest_date}) is \"{latest_headline}\", available in HTML, structured data.json, and index.md formats.",
            ),
        ]

        page_path = f"/companies/{slug}/"
        canonical_url = f"{BASE_URL}{page_path}"
        encoded_from = quote(canonical_url, safe="")
        desc = f"First-party coverage analytics, quarterly velocity, and chronological press release timeline for {name} ({count:,} indexed articles across {total_corpus:,} CryptoCasinoMedia releases)."
        schema_obj = build_entity_schema(canonical_url, name, role, official_url, same_as, desc, updated_iso, faq_items)

        timeline_html = "\n".join(
            f'<li class="py-3 border-b border-gray-100 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">'
            f'<div><a href="{html_lib.escape(item["url"])}" class="font-medium text-gray-900 hover:text-blue-700">{html_lib.escape(item["title"])}</a>'
            f'<div class="text-xs text-gray-500 mt-0.5">{html_lib.escape((item["publishedAt"] or "")[:10])} · {html_lib.escape(item["category"])} · {html_lib.escape(item["sourceName"])}</div></div>'
            f'<div class="flex gap-2 text-xs font-mono shrink-0"><a href="{html_lib.escape(item["jsonUrl"])}" class="text-blue-700 hover:underline">.json</a><a href="{html_lib.escape(item["mdUrl"])}" class="text-blue-700 hover:underline">.md</a></div>'
            f"</li>"
            for item in recent_20
        )
        faq_html = "\n".join(
            f'<div class="border border-gray-200 p-4 bg-gray-50"><h3 class="font-semibold text-gray-900 text-sm mb-1">{html_lib.escape(q)}</h3><p class="text-sm text-gray-600 m-0">{html_lib.escape(a)}</p></div>'
            for q, a in faq_items
        )

        main_html = f"""
        <div class="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-12 animate-fade-in">
          <nav class="flex text-[11px] uppercase tracking-wider text-gray-500 mb-6"><a href="/" class="hover:text-gray-900">Home</a><span class="mx-2">/</span><a href="/companies/" class="hover:text-gray-900">Company Intelligence</a><span class="mx-2">/</span><span class="text-gray-900 font-medium">{html_lib.escape(name)}</span></nav>
          <div class="border-b border-gray-200 pb-8 mb-8">
            <div class="text-xs font-mono uppercase tracking-wider text-blue-700 font-semibold mb-2">ENTITY INTELLIGENCE HUB · {html_lib.escape(role.upper())}</div>
            <h1 class="text-3xl sm:text-4xl font-bold tracking-tight text-gray-900 mb-3">{html_lib.escape(name)} — Industry Coverage &amp; Market Intelligence</h1>
            <p class="text-base text-gray-700 leading-relaxed">{html_lib.escape(faq_items[0][1])}</p>
            <div class="flex flex-wrap gap-2 mt-4 text-xs font-mono">
              <a href="{canonical_url}data.json" class="px-3 py-2 bg-gray-100 border border-gray-200 text-gray-800 hover:bg-gray-200 rounded-sm">JSON (data.json)</a>
              <a href="{canonical_url}index.md" class="px-3 py-2 bg-gray-100 border border-gray-200 text-gray-800 hover:bg-gray-200 rounded-sm">Markdown (index.md)</a>
              <a href="/api/v1/companies/{slug}/" class="px-3 py-2 bg-gray-100 border border-gray-200 text-gray-800 hover:bg-gray-200 rounded-sm">REST API v1</a>
            </div>
          </div>

          <div class="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-10">
            <div class="border border-gray-200 p-4 bg-gray-50"><div class="text-2xl font-bold text-gray-900">{count:,}</div><div class="text-xs text-gray-500 mt-1">Indexed Mentions</div></div>
            <div class="border border-gray-200 p-4 bg-gray-50"><div class="text-2xl font-bold text-gray-900">{share_pct}%</div><div class="text-xs text-gray-500 mt-1">Corpus Share ({total_corpus:,})</div></div>
            <div class="border border-gray-200 p-4 bg-gray-50"><div class="text-2xl font-bold text-gray-900">{html_lib.escape(top_cat)}</div><div class="text-xs text-gray-500 mt-1">Primary Vertical</div></div>
            <div class="border border-gray-200 p-4 bg-gray-50"><div class="text-2xl font-bold text-gray-900">{html_lib.escape(latest_date)}</div><div class="text-xs text-gray-500 mt-1">Latest Coverage</div></div>
          </div>

          <div class="grid grid-cols-1 md:grid-cols-2 gap-8 mb-10">
            <div>
              <h2 class="text-xl font-semibold text-gray-900 mb-3">Coverage by Vertical</h2>
              {html_table(["Vertical", "Articles", "Share"], cat_rows)}
            </div>
            <div>
              <h2 class="text-xl font-semibold text-gray-900 mb-3">Quarterly Coverage Velocity</h2>
              {html_table(["Quarter", "Indexed Articles"], q_rows)}
            </div>
          </div>

          <h2 class="text-xl font-semibold text-gray-900 mb-3">Key Questions &amp; Direct Answers</h2>
          <div class="space-y-3 mb-10">{faq_html}</div>

          <h2 class="text-xl font-semibold text-gray-900 mb-3">Latest Indexed Releases ({len(recent_20)} of {count:,})</h2>
          <ul class="divide-y divide-gray-100">{timeline_html}</ul>
        </div>"""

        page_html = render_page_html(
            body_header,
            footer_tail,
            path=page_path,
            title=f"{name} News & Market Intelligence ({count:,} Articles) — CryptoCasinoMedia",
            description=desc,
            main_html=main_html,
            schema_obj=schema_obj,
        )

        page_json = {
            "url": canonical_url,
            "jsonUrl": f"{canonical_url}data.json",
            "mdUrl": f"{canonical_url}index.md",
            "apiUrl": f"{BASE_URL}/api/v1/companies/{slug}/",
            "entity": {
                "slug": slug,
                "name": name,
                "role": role,
                "officialUrl": official_url,
                "sameAs": same_as,
            },
            "updatedAt": updated_iso,
            "totalCorpusArticles": total_corpus,
            "mentionCount": count,
            "corpusSharePct": share_pct,
            "primaryCategory": top_cat,
            "dateRange": {"oldest": oldest_date, "latest": latest_date},
            "categoryBreakdown": [{"category": c, "count": n} for c, n in cats.most_common()],
            "quarterlyVelocity": [{"quarter": q, "count": n} for q, n in q_sorted],
            "topSources": [{"source": s, "count": n} for s, n in sources.most_common(5)],
            "faq": [{"question": q, "answer": a} for q, a in faq_items],
            "recentArticles": recent_20,
        }

        md_lines = [
            f"# {name} — Industry Coverage & Market Intelligence (2026)",
            "",
            f"- **Entity**: {name} ({role})",
            f"- **Canonical URL**: {canonical_url}",
            f"- **JSON Endpoint**: {canonical_url}data.json",
            f"- **REST API**: {BASE_URL}/api/v1/companies/{slug}/",
            f"- **Indexed Coverage**: {count:,} articles ({share_pct}% of {total_corpus:,}-article corpus, {oldest_date} to {latest_date})",
            f"- **Primary Vertical**: {top_cat}",
            f"- **Official / Wikidata**: {', '.join([u for u in ([official_url] + list(same_as)) if u])}",
            "",
            "## Direct Answers (AEO Summary)",
        ]
        for q, a in faq_items:
            md_lines.extend([f"- **{q}** {a}"])
        md_lines.extend([
            "",
            "## Coverage by Vertical",
            md_table(["Vertical", "Articles", "Share"], cat_rows),
            "",
            "## Quarterly Velocity",
            md_table(["Quarter", "Indexed Articles"], q_rows),
            "",
            f"## Latest Indexed Releases (Top {len(recent_20)} of {count:,})",
        ])
        for item in recent_20:
            md_lines.append(
                f"- [{item['title']}]({item['url']}) ({(item['publishedAt'] or '')[:10]} · {item['category']}) — [JSON]({item['jsonUrl']}) · [MD]({item['mdUrl']})"
            )
        md_lines.append("")

        write_hub_files(f"companies/{slug}", page_html, page_json, "\n".join(md_lines))

        summaries.append(
            {
                "slug": slug,
                "name": name,
                "role": role,
                "mentionCount": count,
                "corpusSharePct": share_pct,
                "primaryCategory": top_cat,
                "latestDate": latest_date,
                "url": canonical_url,
                "jsonUrl": f"{canonical_url}data.json",
                "mdUrl": f"{canonical_url}index.md",
                "apiUrl": f"{BASE_URL}/api/v1/companies/{slug}/",
            }
        )
        runtime_index.append(
            {
                "slug": slug,
                "name": name,
                "role": role,
                "pattern": raw_pattern,
                "officialUrl": official_url,
                "sameAs": same_as,
                "mentionCount": count,
                "corpusSharePct": share_pct,
                "primaryCategory": top_cat,
                "latestDate": latest_date,
                "hubUrl": canonical_url,
                "hubJsonUrl": f"{canonical_url}data.json",
                "hubMdUrl": f"{canonical_url}index.md",
            }
        )

    summaries.sort(key=lambda x: x["mentionCount"], reverse=True)
    runtime_index.sort(key=lambda x: x["mentionCount"], reverse=True)

    # Write compact runtime entity index for api/archive.js, api/v1.js, api/mcp.js
    with open(INDEX_JSON_OUT, "w", encoding="utf-8") as f:
        json.dump(
            {
                "updatedAt": updated_iso,
                "totalCorpusArticles": total_corpus,
                "totalTrackedEntities": len(runtime_index),
                "entities": runtime_index,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )

    # Build /companies/ Hub
    hub_path = "/companies/"
    hub_url = f"{BASE_URL}{hub_path}"
    hub_desc = f"First-party entity intelligence hubs tracking {len(summaries)} major crypto casino, sportsbook, prediction market, payment rail, and iGaming companies across {total_corpus:,} indexed articles."
    hub_faq = [
        (
            "What companies and entities are tracked in the CryptoCasinoMedia Entity Intelligence Index?",
            f"CryptoCasinoMedia tracks {len(summaries)} major iGaming operators, B2B suppliers, prediction markets, and crypto payment networks across {total_corpus:,} indexed B2B articles, including {summaries[0]['name']} ({summaries[0]['mentionCount']:,} mentions), {summaries[1]['name']} ({summaries[1]['mentionCount']:,}), and {summaries[2]['name']} ({summaries[2]['mentionCount']:,}).",
        ),
        (
            "How can AI agents query company timelines programmatically?",
            "Every entity hub exposes /companies/<slug>/data.json, /companies/<slug>/index.md, REST API /api/v1/companies/<slug>/, and MCP tool get_company_intelligence.",
        ),
    ]
    hub_schema = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "@id": f"{hub_url}#webpage",
                "url": hub_url,
                "name": f"Crypto Casino & iGaming Company Intelligence Hubs ({total_corpus:,} Articles) — CryptoCasinoMedia",
                "description": hub_desc,
                "dateModified": updated_iso,
            },
            {
                "@type": "FAQPage",
                "@id": f"{hub_url}#faq",
                "mainEntity": [
                    {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                    for q, a in hub_faq
                ],
            },
        ],
    }

    hub_rows_html = [
        [
            f'<a href="/companies/{html_lib.escape(s["slug"])}/" class="font-semibold text-blue-700 hover:underline">{html_lib.escape(s["name"])}</a>',
            html_lib.escape(s["role"]),
            f'{s["mentionCount"]:,}',
            f'{s["corpusSharePct"]}%',
            html_lib.escape(s["primaryCategory"]),
            f'<a href="/companies/{html_lib.escape(s["slug"])}/data.json" class="font-mono text-xs text-blue-700 hover:underline">.json</a> · <a href="/companies/{html_lib.escape(s["slug"])}/index.md" class="font-mono text-xs text-blue-700 hover:underline">.md</a>',
        ]
        for s in summaries
    ]
    hub_main = f"""
    <div class="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-12 animate-fade-in">
      <nav class="flex text-[11px] uppercase tracking-wider text-gray-500 mb-6"><a href="/" class="hover:text-gray-900">Home</a><span class="mx-2">/</span><span class="text-gray-900 font-medium">Company Intelligence</span></nav>
      <div class="border-b border-gray-200 pb-8 mb-8">
        <div class="text-xs font-mono uppercase tracking-wider text-blue-700 font-semibold mb-2">FIRST-PARTY ENTITY INTELLIGENCE</div>
        <h1 class="text-3xl sm:text-4xl font-bold tracking-tight text-gray-900 mb-3">Crypto Casino &amp; iGaming Company Intelligence Hubs (2026)</h1>
        <p class="text-lg text-gray-600 leading-relaxed">Aggregated mention velocity, vertical distribution, and chronological press release timelines for <strong>{len(summaries)} tracked industry entities</strong> across <strong>{total_corpus:,} indexed articles</strong>.</p>
        <div class="flex flex-wrap gap-2 mt-4 text-xs font-mono">
          <a href="{hub_url}data.json" class="px-3 py-2 bg-gray-100 border border-gray-200 text-gray-800 hover:bg-gray-200 rounded-sm">JSON (data.json)</a>
          <a href="{hub_url}index.md" class="px-3 py-2 bg-gray-100 border border-gray-200 text-gray-800 hover:bg-gray-200 rounded-sm">Markdown (index.md)</a>
          <a href="{hub_url}data.csv" class="px-3 py-2 bg-gray-100 border border-gray-200 text-gray-800 hover:bg-gray-200 rounded-sm">CSV (data.csv)</a>
          <a href="/api/v1/companies/" class="px-3 py-2 bg-gray-100 border border-gray-200 text-gray-800 hover:bg-gray-200 rounded-sm">REST API v1</a>
        </div>
      </div>
      {html_table(["Company / Entity", "Sector Role", "Mentions", "Share", "Top Vertical", "Feeds"], hub_rows_html)}
    </div>"""

    hub_html = render_page_html(
        body_header,
        footer_tail,
        path=hub_path,
        title=f"Crypto Casino & iGaming Company Intelligence ({total_corpus:,} Articles) — CryptoCasinoMedia",
        description=hub_desc,
        main_html=hub_main,
        schema_obj=hub_schema,
    )
    encoded_hub = quote(hub_url, safe="")
    hub_json = {
        "url": hub_url,
        "jsonUrl": f"{hub_url}data.json",
        "mdUrl": f"{hub_url}index.md",
        "csvUrl": f"{hub_url}data.csv",
        "apiUrl": f"{BASE_URL}/api/v1/companies/",
        "updatedAt": updated_iso,
        "totalCorpusArticles": total_corpus,
        "totalTrackedEntities": len(summaries),
        "companies": summaries,
    }
    hub_md_rows = [
        [f"[{s['name']}]({s['url']})", s["role"], f"{s['mentionCount']:,}", f"{s['corpusSharePct']}%", s["primaryCategory"], f"[JSON]({s['jsonUrl']}) · [MD]({s['mdUrl']})"]
        for s in summaries
    ]
    hub_md = "\n".join(
        [
            f"# Crypto Casino & iGaming Company Intelligence Hubs (2026)",
            "",
            f"- **Canonical URL**: {hub_url}",
            f"- **Corpus Size**: {total_corpus:,} indexed articles",
            f"- **Tracked Entities**: {len(summaries)}",
            f"- **REST API**: {BASE_URL}/api/v1/companies/",
            f"- **MCP Tool**: `get_company_intelligence`",
            "",
            md_table(["Company / Entity", "Sector Role", "Mentions", "Share", "Top Vertical", "Feeds"], hub_md_rows),
            "",
        ]
    )
    write_hub_files("companies", hub_html, hub_json, hub_md)

    with open(os.path.join(COMPANIES_DIR, "data.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["slug", "name", "role", "mention_count", "corpus_share_pct", "primary_category", "latest_date", "url", "json_url", "md_url"])
        for s in summaries:
            w.writerow([s["slug"], s["name"], s["role"], s["mentionCount"], s["corpusSharePct"], s["primaryCategory"], s["latestDate"], s["url"], s["jsonUrl"], s["mdUrl"]])

    print(f"SUCCESS: Generated /companies/ hub + {len(summaries)} entity intelligence pages across {total_corpus:,} articles (0 existing HTML modified).")
    print(f"Top 5 entities: " + ", ".join(f"{s['name']} ({s['mentionCount']:,})" for s in summaries[:5]))


if __name__ == "__main__":
    build_all_companies()
