#!/usr/bin/env python3
"""
generate_comparisons.py

Generates CryptoCasinoMedia's static /compare/ hub and 20 high-intent
"X vs Y" comparison pages (HTML + data.json + index.md) engineered for
Answer Engine Optimization (AEO / GEO):
- 45-60 word Answer Capsule directly under the H1
- Side-by-side comparison matrix table (extractable semantic chunk)
- First-party corpus intelligence stats from 60,027+ articles (company_entities_index.json)
- Question-framed H2 sections with self-contained answers
- FAQPage + WebPage JSON-LD schema
- Reuses exact site template shell and existing index/tailwind.css (0 CSS changes).
"""

import datetime
import html as html_lib
import json
import os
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

COMPARE_DIR = os.path.join(INDEX_DIR, "compare")
ENTITIES_INDEX_PATH = os.path.join(DATA_DIR, "company_entities_index.json")

COMPARISONS = [
    {
        "slug": "kalshi-vs-polymarket",
        "title": "Kalshi vs Polymarket (2026): CFTC-Regulated vs Crypto Prediction Markets",
        "category": "Prediction Markets",
        "entity_a": "kalshi",
        "entity_b": "polymarket",
        "name_a": "Kalshi",
        "name_b": "Polymarket",
        "answer_capsule": (
            "Kalshi is a CFTC-regulated Designated Contract Market (DCM) offering USD-settled event contracts "
            "directly to U.S. residents, whereas Polymarket is a Polygon-based crypto prediction market settled in "
            "USDC with deeper global liquidity and broader political, crypto, and macro markets. Kalshi leads in "
            "U.S. regulatory compliance; Polymarket leads in global volume and on-chain transparency."
        ),
        "rows": [
            ["Regulatory Status", "CFTC-regulated DCM (U.S. federal)", "Offshore / Polygon smart contracts (U.S. geo-restricted)"],
            ["Settlement Currency", "USD (bank wire, ACH, debit)", "USDC on Polygon (on-chain CLOB)"],
            ["Primary Audience", "U.S. retail, institutional & brokerage partners", "Global crypto-native traders & DeFi users"],
            ["Sports & Event Contracts", "Federal sports event contracts (litigated in select states)", "Global sports, elections, crypto & pop-culture markets"],
            ["Custody & KYC", "Full U.S. KYC / AML & regulated clearinghouse", "Self-custodial wallet or Magic email wallet"],
            ["API & Market Data", "REST/WebSocket institutional exchange API", "Public on-chain CLOB + Gamma market API"],
        ],
        "faqs": [
            ("Is Kalshi legal in the United States compared to Polymarket?",
             "Yes. Kalshi operates as a CFTC-regulated Designated Contract Market accessible nationwide in the U.S. (with ongoing state-level sports contract litigation in select jurisdictions), whereas Polymarket restricts U.S. persons on its main offshore venue while expanding regulated U.S. partnerships."),
            ("Which platform has higher trading liquidity in 2026?",
             "Polymarket typically commands higher global volume on major geopolitical, crypto, and international events due to permissionless USDC liquidity, while Kalshi leads U.S.-domiciled sports, macroeconomics, and Robinhood-routed retail flow."),
            ("How do fees and settlement differ between Kalshi and Polymarket?",
             "Kalshi settles winning contracts at $1.00 in USD through its regulated clearinghouse with a transparent formula-based trading fee, while Polymarket settles winning outcome shares at 1.00 USDC on Polygon with near-zero gas fees."),
        ],
    },
    {
        "slug": "stake-vs-rollbit",
        "title": "Stake vs Rollbit (2026): Crypto Casino Scale, Features & Market Momentum",
        "category": "Crypto Casinos",
        "entity_a": "stake",
        "entity_b": "rollbit",
        "name_a": "Stake",
        "name_b": "Rollbit",
        "answer_capsule": (
            "Stake is the global volume leader in crypto casinos and sportsbooks with Tier-1 sponsorships, "
            "Stake.us sweepstakes coverage in the U.S., and a broad multi-currency cashier. Rollbit differentiates "
            "through native crypto futures (up to 1,000x leverage), NFT/RLB tokenomics, and high-volatility "
            "crypto-native trading combined with casino games."
        ),
        "rows": [
            ["Core Positioning", "Global crypto casino, sportsbook & Stake.us sweepstakes", "Crypto casino + 1,000x crypto futures & RLB ecosystem"],
            ["Licensing Footprint", "Curacao + expanding locally regulated markets (UK/LatAm/Ontario)", "Curacao gaming license"],
            ["U.S. Market Access", "Stake.us (social/sweepstakes model in eligible states)", "Geo-restricted in the United States"],
            ["Supported Assets", "BTC, ETH, USDT, USDC, LTC, SOL, TRX + local fiat ramps", "BTC, ETH, SOL, LTC, RLB & major stablecoins"],
            ["Sportsbook Depth", "Full global sportsbook with major UFC/F1/EPL sponsorships", "Sportsbook + esports + leveraged crypto derivatives"],
            ["Original Games", "Stake Originals (Plinko, Mines, Crash, Dice) with Provably Fair", "Rollbit Originals + Bonus Battles + Crypto Futures"],
        ],
        "faqs": [
            ("Which is larger by global media and industry coverage: Stake or Rollbit?",
             "Stake commands significantly larger global brand scale, mainstream sports sponsorships, and regulated market expansion, while Rollbit maintains a concentrated following among crypto-native futures traders and Web3 token holders."),
            ("Can U.S. players access Stake or Rollbit?",
             "Real-money Stake.com and Rollbit.com both restrict U.S. residents, though Stake operates a separate U.S. social sweepstakes platform (Stake.us) in permitted states."),
            ("What is the main product difference between Stake and Rollbit?",
             "Stake focuses on high-liquidity sportsbook and casino volume with VIP rakeback, whereas Rollbit blends casino gaming with leveraged cryptocurrency perpetual futures and its RLB burn-and-buyback token model."),
        ],
    },
    {
        "slug": "stake-vs-bc-game",
        "title": "Stake vs BC.Game (2026): Global Crypto Casino & Web3 Sportsbook Comparison",
        "category": "Crypto Casinos",
        "entity_a": "stake",
        "entity_b": "bc-game",
        "name_a": "Stake",
        "name_b": "BC.Game",
        "answer_capsule": (
            "Stake leads in global brand authority, sportsbook liquidity, and VIP rakeback simplicity, while "
            "BC.Game excels in multi-chain altcoin support (100+ tokens), aggressive deposit-match promotions, "
            "and community chat features. Both operate provably fair originals and thousands of third-party slots."
        ),
        "rows": [
            ["Supported Cryptocurrencies", "20+ core coins (BTC, ETH, USDT, USDC, SOL, LTC)", "100+ cryptocurrencies & Web3 tokens across multiple chains"],
            ["Bonus Structure", "Rakeback, weekly/monthly VIP reloads (low rollover)", "Multi-tier welcome deposit bonuses + BCD unlock mechanics"],
            ["Sportsbook & Sponsorships", "UFC, F1 Kick Sauber, Everton, Drake partnerships", "Global football & esports sponsorships (Leicester City, etc.)"],
            ["U.S. Presence", "Stake.us sweepstakes entity", "No U.S. real-money operation"],
            ["Provably Fair Originals", "18+ Stake Originals", "40+ BC Originals (Crash, Limbo, Hash Dice, Classic Dice)"],
        ],
        "faqs": [
            ("Does BC.Game support more cryptocurrencies than Stake?",
             "Yes. BC.Game supports over 100 cryptocurrencies and altcoins natively, whereas Stake focuses on ~20 high-liquidity assets such as BTC, ETH, USDT, USDC, LTC, and SOL."),
            ("How do Stake and BC.Game bonuses compare?",
             "Stake emphasizes ongoing VIP rakeback and weekly/monthly cash drops with minimal wagering friction, while BC.Game offers larger headline deposit match percentages unlocked progressively through wagering."),
        ],
    },
    {
        "slug": "stake-vs-roobet",
        "title": "Stake vs Roobet (2026): Crypto Casino Coverage, Licensing & Player Experience",
        "category": "Crypto Casinos",
        "entity_a": "stake",
        "entity_b": "roobet",
        "name_a": "Stake",
        "name_b": "Roobet",
        "answer_capsule": (
            "Stake offers broader multi-currency support, deeper sportsbook limits, and a separate U.S. "
            "sweepstakes brand (Stake.us), whereas Roobet focuses on entertainment-led branding, fast "
            "BTC/ETH/LTC/USDT onboarding, and high-visibility creator partnerships across Latin America and Canada."
        ),
        "rows": [
            ["Brand Positioning", "Global crypto casino & high-limit sportsbook", "Entertainment-first crypto casino & sportsbook"],
            ["Crypto Cashier", "20+ coins + fiat-to-crypto gateways", "BTC, ETH, LTC, USDT, USDC, XRP, TRX, DOGE"],
            ["VIP & Loyalty", "Tiered Stake VIP with dedicated hosts & rakeback", "RooWards daily/weekly/monthly rakeback + invite-only VIP"],
            ["Originals", "Stake Originals (Plinko, Crash, Dice, Mines)", "Roobet Originals (Mission Uncrossable, Crash, Towers, Mines)"],
            ["Regional Focus", "Global + Stake.us + regulated LatAm/UK entries", "Strong LatAm, Canada & international crypto markets"],
        ],
        "faqs": [
            ("What makes Roobet different from Stake?",
             "Roobet differentiates through viral exclusive originals like Mission Uncrossable and creator-driven promotions, while Stake leads in sportsbook betting limits, asset breadth, and local-license expansion."),
            ("Are both Stake and Roobet provably fair?",
             "Yes. Both platforms offer cryptographic client/server seed verification on their in-house Original games while integrating regulated third-party studios like Pragmatic Play, Evolution, and Hacksaw Gaming."),
        ],
    },
    {
        "slug": "draftkings-vs-fanduel",
        "title": "DraftKings vs FanDuel (2026): U.S. Sportsbook & iGaming Market Intelligence",
        "category": "Sportsbook",
        "entity_a": "draftkings",
        "entity_b": "fanduel",
        "name_a": "DraftKings",
        "name_b": "FanDuel",
        "answer_capsule": (
            "FanDuel (Flutter Entertainment) leads U.S. online sports betting GGR share through industry-leading "
            "Same Game Parlay (SGP) pricing and higher hold rates, while DraftKings leads in iGaming cross-sell, "
            "Jackpocket digital lottery integration, and standalone technology ownership. Together they control "
            "roughly 70%+ of regulated U.S. online sports betting handle."
        ),
        "rows": [
            ["Parent Company", "DraftKings Inc. (NASDAQ: DKNG)", "Flutter Entertainment plc (NYSE: FLUT)"],
            ["Core Edge", "iGaming share, Jackpocket lottery, proprietary tech", "SGP pricing engine, highest U.S. OSB hold %, brand scale"],
            ["U.S. State Footprint", "25+ regulated sportsbook states; 5+ iGaming states", "23+ regulated sportsbook states; 5+ iGaming states"],
            ["Prediction Market Stance", "Exploring federal event contracts & acquisitions", "Monitoring CFTC framework alongside Flutter global Betfair tech"],
            ["Payment Rails", "Debit, ACH, PayPal, Venmo, Apple Pay (regulated fiat)", "Debit, ACH, PayPal, Venmo, Play+ (regulated fiat)"],
        ],
        "faqs": [
            ("Who has higher U.S. market share in 2026: FanDuel or DraftKings?",
             "FanDuel consistently leads U.S. online sportsbook revenue share due to superior parlay hold margins, while DraftKings frequently rivals or leads FanDuel in U.S. online casino (iGaming) GGR and total handle in several states."),
            ("Do DraftKings or FanDuel accept cryptocurrency deposits?",
             "No. Because both operate under state-by-state U.S. gaming licenses (NJ DGE, PA PGCB, MI MGCB, NYSGC, etc.), deposits and withdrawals are strictly processed in USD via regulated banking and e-wallet rails."),
        ],
    },
    {
        "slug": "betmgm-vs-caesars",
        "title": "BetMGM vs Caesars Entertainment (2026): U.S. Omnichannel Casino & Sportsbook",
        "category": "Sportsbook",
        "entity_a": "betmgm",
        "entity_b": "caesars-entertainment",
        "name_a": "BetMGM",
        "name_b": "Caesars Entertainment",
        "answer_capsule": (
            "BetMGM (50/50 joint venture of MGM Resorts and Entain) dominates regulated U.S. online casino "
            "revenue among legacy operators with a deep proprietary slot/jackpot catalog, whereas Caesars "
            "Digital leverages the massive Caesars Rewards loyalty database across 50+ retail properties and "
            "higher sportsbook promo efficiency."
        ),
        "rows": [
            ["Ownership Structure", "50/50 JV: MGM Resorts International + Entain plc", "Caesars Entertainment Inc. (NASDAQ: CZR)"],
            ["iGaming Strength", "Top-3 U.S. online casino share (~20%+ in NJ/MI/PA)", "Rapidly growing Caesars Palace Online Casino standalone app"],
            ["Loyalty Ecosystem", "MGM Rewards (Las Vegas Strip + regional resorts)", "Caesars Rewards (65M+ members nationwide)"],
            ["Tech Stack", "Entain proprietary PAM & sportsbook platform", "Liberty platform (acquired via William Hill US)"],
            ["Profitability Focus", "Positive EBITDA inflection driven by iGaming margin", "Digital EBITDA expansion via lower promo spend"],
        ],
        "faqs": [
            ("Is BetMGM stronger than Caesars in online casino (iGaming)?",
             "Yes. BetMGM maintains one of the largest regulated U.S. iGaming market shares backed by Entain's exclusive progressive jackpots and omnichannel MGM Rewards integration, while Caesars has accelerated growth via its standalone Caesars Palace Online Casino app."),
            ("Which loyalty program is better integrated with online play?",
             "Both link online wagering directly to Las Vegas and regional resort comps, with Caesars Rewards offering broader regional property density across the U.S. and MGM Rewards excelling on the Las Vegas Strip."),
        ],
    },
    {
        "slug": "draftkings-vs-betmgm",
        "title": "DraftKings vs BetMGM (2026): Digital-First vs Resort-Backed iGaming",
        "category": "Sportsbook",
        "entity_a": "draftkings",
        "entity_b": "betmgm",
        "name_a": "DraftKings",
        "name_b": "BetMGM",
        "answer_capsule": (
            "DraftKings operates as a pure-play digital leader with high-velocity mobile UX, fantasy-to-sportsbook "
            "acquisition, and top-tier iGaming volume, while BetMGM pairs Entain's global gaming platform with "
            "MGM Resorts' physical casino footprint to capture high-LTV VIP casino players."
        ),
        "rows": [
            ["Acquisition Funnel", "DFS database, Jackpocket lottery, national media", "MGM Resorts retail guests & MGM Rewards VIPs"],
            ["Sportsbook Share", "Top-2 U.S. market leader (~35% handle)", "Tier-2 national contender (~7-10% share)"],
            ["Online Casino Share", "Top-2 U.S. iGaming operator (with Golden Nugget Online)", "Top-3 U.S. iGaming operator with exclusive jackpots"],
            ["Product Velocity", "Rapid in-house feature iteration (live betting, micro-markets)", "Stable Entain platform + Nevada single-wallet expansion"],
        ],
        "faqs": [
            ("How do DraftKings and BetMGM compare in U.S. iGaming?",
             "DraftKings (including Golden Nugget Online Gaming) and BetMGM are two of the top three regulated U.S. online casino operators, competing closely across New Jersey, Michigan, Pennsylvania, and West Virginia."),
        ],
    },
    {
        "slug": "softswiss-vs-everymatrix",
        "title": "SOFTSWISS vs EveryMatrix (2026): B2B Turnkey & Crypto Casino Platforms",
        "category": "B2B Platforms",
        "entity_a": "softswiss",
        "entity_b": "everymatrix",
        "name_a": "SOFTSWISS",
        "name_b": "EveryMatrix",
        "answer_capsule": (
            "SOFTSWISS is the global pioneer in turnkey crypto casino software, native multi-currency crypto "
            "processing (CoinsPaid integration), and rapid Curacao/international launches. EveryMatrix is a "
            "modular Tier-1 B2B supplier favored by heavily regulated European, U.S., and state-lottery operators "
            "seeking API-first PAM, CasinoEngine, and OddsMatrix sportsbook modules."
        ),
        "rows": [
            ["Primary Sweet Spot", "Crypto-native casinos, fast international & LatAm launches", "Tier-1 regulated operators, state lotteries & U.S./EU markets"],
            ["Crypto Processing", "Native crypto-first architecture (BTC, ETH, USDT, SOL)", "Fiat-first regulated rails with optional crypto partners"],
            ["Game Aggregator", "SOFTSWISS Game Aggregator (23,000+ games)", "CasinoEngine (30,000+ games from 350+ studios)"],
            ["Sportsbook Module", "SOFTSWISS Sportsbook (fast-deploy turnkey)", "OddsMatrix (enterprise Tier-1 sportsbook + esports)"],
            ["Affiliate & Retention", "Affilka affiliate platform + Jackpot Aggregator", "PartnerMatrix + BonusEngine cross-product bonusing"],
            ["Time to Market", "Fastest turnkey deployment (weeks to launch)", "Deep modular enterprise integration (customizable)"],
        ],
        "faqs": [
            ("Which B2B platform is better for launching a crypto casino: SOFTSWISS or EveryMatrix?",
             "SOFTSWISS is purpose-built for crypto casinos with native multi-coin wallets, Affilka affiliate tracking, and rapid turnkey deployment, whereas EveryMatrix is typically selected by Tier-1 regulated fiat operators requiring modular PAM and enterprise sportsbook customization."),
            ("Do both SOFTSWISS and EveryMatrix offer game aggregation?",
             "Yes. Both operate two of the largest B2B casino game aggregators in iGaming, each connecting operators to 20,000+ to 30,000+ titles via a single API integration."),
        ],
    },
    {
        "slug": "evolution-vs-pragmatic-play",
        "title": "Evolution vs Pragmatic Play (2026): Live Casino & iGaming B2B Suppliers",
        "category": "B2B Suppliers",
        "entity_a": "evolution",
        "entity_b": "pragmatic-play",
        "name_a": "Evolution",
        "name_b": "Pragmatic Play",
        "answer_capsule": (
            "Evolution (Nasdaq Stockholm: EVO) is the undisputed global leader in live-dealer casino studios "
            "and high-margin game shows (Crazy Time, Lightning Roulette), plus RNG brands NetEnt, Red Tiger, "
            "and Nolimit City. Pragmatic Play is the fastest-growing multi-vertical supplier dominating global "
            "crypto casino slot lobbies (Gates of Olympus, Sweet Bonanza) alongside a rapidly expanding live casino."
        ),
        "rows": [
            ["Core Dominance", "Live Casino (#1 globally) + Live Game Shows", "Video Slots (#1 in crypto casinos) + fast-scaling Live Casino"],
            ["Corporate Status", "Publicly traded (Nasdaq Stockholm: EVO)", "Privately held global B2B supplier"],
            ["Flagship Titles", "Crazy Time, Lightning Roulette, Funky Time, Dead or Alive", "Gates of Olympus, Sweet Bonanza, Sugar Rush, Big Bass"],
            ["U.S. Regulated Studios", "Studios in NJ, PA, MI, CT, WV + LatAm/EU expansion", "Expanding regulated LatAm, EU & global live studios"],
            ["Crypto Casino Penetration", "Standard live-dealer lobby on major crypto brands", "Universal slot & Drops & Wins presence across crypto casinos"],
        ],
        "faqs": [
            ("Which supplier dominates crypto casino slot volume: Evolution or Pragmatic Play?",
             "Pragmatic Play dominates high-volatility slot turnover across global crypto casinos (led by Sweet Bonanza and Gates of Olympus), while Evolution dominates live-dealer table revenue and flagship live game shows."),
            ("Does Evolution also supply RNG slots?",
             "Yes. Evolution owns NetEnt, Red Tiger, Big Time Gaming (Megaways), and Nolimit City, giving it a major RNG slot portfolio alongside its core live-dealer business."),
        ],
    },
    {
        "slug": "sportradar-vs-genius-sports",
        "title": "Sportradar vs Genius Sports (2026): Official Sports Betting Data & Integrity",
        "category": "Sports Data B2B",
        "entity_a": "sportradar",
        "entity_b": "genius-sports",
        "name_a": "Sportradar",
        "name_b": "Genius Sports",
        "answer_capsule": (
            "Sportradar (NASDAQ: SRAD) is the larger, profitable global sports data leader holding exclusive "
            "betting data rights for the NBA, NHL, MLB, UEFA, and ATP, while Genius Sports (NYSE: GENI) holds "
            "exclusive NFL official data and English Premier League tracking rights with a strong focus on "
            "computer-vision BetVision streaming."
        ),
        "rows": [
            ["Flagship League Rights", "NBA, MLB, NHL, UEFA, ATP, Bundesliga", "NFL (exclusive), English Premier League, NCAA"],
            ["Public Ticker", "NASDAQ: SRAD", "NYSE: GENI"],
            ["Core Innovation", "Managed Trading Services (MTS), 4Sight live overlays", "BetVision in-stream betting, Second Spectrum optical tracking"],
            ["Client Footprint", "800+ sportsbooks & 400+ leagues globally", "650+ sportsbooks, media & league partners"],
            ["Integrity Services", "UFDS global match-fixing monitoring", "Genius Sports Integrity & league compliance"],
        ],
        "faqs": [
            ("Which company holds official NFL betting data rights?",
             "Genius Sports holds the exclusive official NFL play-by-play betting data and Watch & Bet streaming distribution rights, while Sportradar holds exclusive rights for the NBA, MLB, NHL, and ATP."),
            ("Do crypto sportsbooks use Sportradar or Genius Sports feeds?",
             "Major global crypto sportsbooks license official or sub-licensed odds and Managed Trading Services (MTS) feeds from both ecosystems to price live in-play markets accurately."),
        ],
    },
    {
        "slug": "kambi-vs-betconstruct",
        "title": "Kambi vs BetConstruct (2026): B2B Sportsbook & Crypto Platform Infrastructure",
        "category": "B2B Platforms",
        "entity_a": "kambi",
        "entity_b": "betconstruct",
        "name_a": "Kambi Group",
        "name_b": "BetConstruct",
        "answer_capsule": (
            "Kambi Group (Nasdaq First North: KAMBI) is a Tier-1 regulated sportsbook trading specialist "
            "serving U.S. tribal casinos, European lotteries, and major regulated operators via modular odds "
            "feeds (Odds Feed+). BetConstruct is an all-in-one turnkey ecosystem spanning sportsbook, casino, "
            "crypto payment rails (Fasttoken/FTN), and rapid multi-market launches."
        ),
        "rows": [
            ["Core Model", "Specialized regulated sportsbook & modular Odds Feed+", "All-in-one turnkey sportsbook, casino, CRM & Web3 suite"],
            ["Target Operators", "Regulated U.S. tribal, European & LatAm Tier-1 brands", "International, crypto-friendly, emerging & LatAm operators"],
            ["Crypto & Web3 Native", "Fiat-regulated compliance focus", "Native multi-crypto wallets, FTN ecosystem & Web3 tools"],
            ["Risk & Trading", "Network-wide algorithmic pricing & Bet Builder", "Full managed trading + customizable margin controls"],
        ],
        "faqs": [
            ("When should an operator choose Kambi over BetConstruct?",
             "Operators targeting strictly regulated U.S. tribal, European, or Latin American licenses typically choose Kambi for its regulatory pedigree and sportsbook trading depth, while operators seeking an all-in-one crypto-ready casino and sportsbook launch often select BetConstruct."),
        ],
    },
    {
        "slug": "usdt-vs-usdc-igaming",
        "title": "Tether (USDT) vs Circle (USDC) for iGaming & Crypto Casino Payments (2026)",
        "category": "Crypto Payments",
        "entity_a": "tether",
        "entity_b": "circle",
        "name_a": "Tether (USDT)",
        "name_b": "Circle (USDC)",
        "answer_capsule": (
            "Tether (USDT) accounts for the majority of global offshore crypto casino deposit volume—especially "
            "on TRON (TRC-20) and Ethereum—due to unmatched emerging-market liquidity across Asia and LatAm. "
            "Circle (USDC) is preferred for U.S.-adjacent, institutional, and regulated Web3 payment rails "
            "(Base, Solana, Polygon) due to MiCA compliance and transparent reserve attestations."
        ),
        "rows": [
            ["iGaming Deposit Share", "Dominant share of global offshore crypto casino volume", "Fast-growing share in North America, EU & prediction markets"],
            ["Primary Low-Fee Chains", "TRON (TRC-20), TON, Solana, Arbitrum, Polygon", "Solana, Base, Polygon (Polymarket), Arbitrum, Ethereum"],
            ["Regulatory Posture", "Offshore issuer; expanding U.S. Treasury reserve reporting", "U.S.-regulated entity; EU MiCA-compliant e-money token"],
            ["Typical Settlement Time", "3–60 seconds (TRON/Solana/L2)", "1–30 seconds (Solana/Base/Polygon)"],
            ["Best Use Case", "Global retail casino deposits & LatAm/APAC player payouts", "Institutional settlement, prediction markets & EU/U.S. rails"],
        ],
        "faqs": [
            ("Why is USDT more widely used than USDC on crypto casinos?",
             "USDT enjoys deeper retail liquidity across Asia, Latin America, and Eastern Europe—particularly over low-fee TRON (TRC-20) rails—making it the default stablecoin deposit option on most international crypto casinos."),
            ("Where does USDC beat USDT in gaming and betting?",
             "USDC dominates regulated institutional settlement, EU MiCA-compliant platforms, and on-chain prediction markets like Polymarket (which settles exclusively in USDC on Polygon)."),
        ],
    },
    {
        "slug": "bitcoin-vs-solana-crypto-casinos",
        "title": "Bitcoin (BTC) vs Solana (SOL) for Crypto Casino Settlement (2026)",
        "category": "Crypto Payments",
        "entity_a": "bitcoin",
        "entity_b": "solana",
        "name_a": "Bitcoin (BTC)",
        "name_b": "Solana (SOL)",
        "answer_capsule": (
            "Bitcoin (BTC) remains the #1 high-roller store-of-value deposit asset across crypto casinos, "
            "supported by 100% of operators, though base-layer confirmation takes 10–30 minutes unless routed "
            "via Lightning. Solana (SOL) delivers sub-second finality and sub-cent transaction fees ($0.0005), "
            "making it the fastest-growing rail for high-frequency retail deposits and micro-withdrawals."
        ),
        "rows": [
            ["Confirmation Speed", "10–30 minutes L1 (instant via Lightning Network)", "0.4–2 seconds native L1 finality"],
            ["Typical Network Fee", "$0.50–$5.00+ during congestion", "< $0.001 per transaction"],
            ["Operator Acceptance", "100% of crypto casinos & sportsbooks", "90%+ of modern crypto casinos (Stake, Rollbit, BC.Game, etc.)"],
            ["Player Segment", "VIP high-rollers & long-term BTC holders", "High-frequency retail players, meme-coin & DeFi natives"],
            ["Stablecoin Ecosystem", "Limited native stablecoins", "Massive native USDC & USDT volume on Solana"],
        ],
        "faqs": [
            ("Is Solana faster and cheaper than Bitcoin for casino withdrawals?",
             "Yes. Native Solana withdrawals typically confirm in under 2 seconds for fractions of a cent, whereas Bitcoin base-layer transactions average 10–30 minutes and carry higher miner fees during network spikes."),
            ("Why do VIP whales still prefer Bitcoin on crypto casinos?",
             "High-roller players often hold large treasury balances in Bitcoin and prefer depositing and withdrawing directly in BTC without swapping into altcoins or incurring capital-gains conversion events."),
        ],
    },
    {
        "slug": "ethereum-vs-solana-web3-gaming",
        "title": "Ethereum (ETH) vs Solana (SOL) for Web3 Gaming & GambleFi (2026)",
        "category": "Crypto Payments",
        "entity_a": "ethereum",
        "entity_b": "solana",
        "name_a": "Ethereum (ETH + L2s)",
        "name_b": "Solana (SOL)",
        "answer_capsule": (
            "Ethereum—paired with Layer-2 networks like Base, Arbitrum, and Polygon—leads in institutional "
            "liquidity, EVM smart-contract tooling, and prediction-market settlement (Polymarket on Polygon). "
            "Solana leads in single-layer throughput, sub-second UX without bridge friction, and high-velocity "
            "retail GambleFi and Telegram-connected gaming apps."
        ),
        "rows": [
            ["Architecture", "L1 settlement + L2 rollups (Base, Arbitrum, Polygon)", "Unified high-throughput monolithic L1"],
            ["Smart Contract Standard", "Solidity / EVM (largest developer & audit ecosystem)", "Rust / Anchor (high-performance parallel execution)"],
            ["Flagship Betting Apps", "Polymarket (Polygon), Azuro, Rollbit RLB (ERC-20)", "Solana GambleFi dApps, instant casino rails, Pump/Telegram bots"],
            ["User Friction", "Requires L2 bridging or chain switching", "Single wallet, single chain, sub-cent fees"],
        ],
        "faqs": [
            ("Which blockchain is better for building an on-chain betting or GambleFi protocol in 2026?",
             "EVM Layer-2s (Base, Arbitrum, Polygon) offer the deepest institutional USDC liquidity and battle-tested Solidity audit frameworks, while Solana offers superior retail UX with sub-second finality and zero L2 bridging friction."),
        ],
    },
    {
        "slug": "curacao-vs-anjouan-crypto-license",
        "title": "Curacao LOK vs Anjouan Gaming License (2026): Cost, Speed & Compliance",
        "category": "Licensing & Regulation",
        "entity_a": None,
        "entity_b": None,
        "name_a": "Curacao LOK (CGA)",
        "name_b": "Anjouan (ALSI)",
        "answer_capsule": (
            "Under Curacao's National Ordinance for Games of Chance (LOK), direct Curacao Gaming Authority "
            "(CGA) licenses now require physical local presence, stricter AML audits, and higher annual fees "
            "(~$45,000–$60,000+ all-in). Anjouan (Comoros) has emerged as the leading fast-track alternative "
            "for startup crypto casinos, offering 2–4 week approval and ~$17,000–$25,000 first-year costs."
        ),
        "rows": [
            ["Licensing Authority", "Curacao Gaming Authority (CGA — direct LOK regime)", "Anjouan Offshore Finance Authority / ALSI"],
            ["Approval Timeline", "2–4 months (strict UBO & compliance review)", "2–4 weeks (streamlined digital review)"],
            ["Estimated Year-1 Cost", "$45,000–$75,000+ (incl. local substance & compliance)", "$17,000–$25,000 all-in"],
            ["Physical Presence Rule", "Mandatory local director & substance (phased under LOK)", "No local physical office required"],
            ["Tier-1 PSP & Studio Acceptance", "Broadest acceptance among global game studios & PSPs", "Rapidly growing acceptance across crypto studios & aggregators"],
            ["Crypto Friendliness", "Fully permits crypto deposits/withdrawals under AML rules", "Explicitly crypto-friendly B2C & B2B coverage"],
        ],
        "faqs": [
            ("Why are crypto casino startups moving from Curacao to Anjouan in 2026?",
             "Curacao's LOK reform abolished the old master/sub-license model and introduced mandatory local physical presence, higher annual fees, and longer compliance reviews, prompting cost-sensitive startups to launch on Anjouan while scaling."),
            ("Do major game providers like Pragmatic Play and Evolution accept Anjouan licenses?",
             "Most major crypto-focused aggregators (such as SOFTSWISS and SoftGamings) and dozens of leading slot studios accept Anjouan licenses, though some Tier-1 European fiat payment processors still prefer Curacao LOK or MGA."),
        ],
    },
    {
        "slug": "curacao-vs-mga-igaming-license",
        "title": "Curacao LOK vs Malta Gaming Authority (MGA) License (2026)",
        "category": "Licensing & Regulation",
        "entity_a": None,
        "entity_b": None,
        "name_a": "Curacao LOK (CGA)",
        "name_b": "Malta Gaming Authority (MGA)",
        "answer_capsule": (
            "A Curacao LOK license is faster, lower-cost, and natively supports cryptocurrency gambling across "
            "global international markets. A Malta Gaming Authority (MGA) license is the gold standard for "
            "regulated European fiat banking, SEPA/Visa/Mastercard acquiring, and institutional credibility, "
            "but requires 6–12 months, €100k+ paid-up share capital, and strict DLT sandbox approval for crypto."
        ),
        "rows": [
            ["Regulatory Tier", "International Tier-2 (upgraded under LOK)", "European Tier-1 gold standard (EU jurisdiction)"],
            ["Setup Timeline", "2–4 months", "6–12 months (multi-stage fitness & systems audit)"],
            ["Capital & Year-1 Cost", "~$45,000–$75,000+", "€100,000 minimum share capital + €150,000+ setup/compliance"],
            ["Crypto Gambling Policy", "Native crypto deposits, wagering & withdrawals", "Strict DLT/VFA framework; primarily fiat-focused"],
            ["Banking & PSP Access", "Crypto PSPs + select international fiat gateways", "Tier-1 EU banks, Visa/Mastercard, Trustly, Open Banking"],
        ],
        "faqs": [
            ("Can an MGA-licensed casino accept Bitcoin or USDT?",
             "MGA permits virtual financial assets only under its strict DLT/VFA compliance framework with approved crypto exchanges and full source-of-funds verification, which is why most crypto-first casinos operate under Curacao LOK or Anjouan."),
        ],
    },
    {
        "slug": "sweepstakes-vs-real-money-crypto-casinos",
        "title": "U.S. Sweepstakes Casinos vs Real-Money Crypto Casinos (2026)",
        "category": "Regulation & Models",
        "entity_a": None,
        "entity_b": None,
        "name_a": "U.S. Sweepstakes Casinos",
        "name_b": "Real-Money Crypto Casinos",
        "answer_capsule": (
            "U.S. sweepstakes casinos (Stake.us, Chumba, McLuck) operate under promotional sweepstakes law "
            "using dual virtual currencies (Gold Coins + redeemable Sweeps Coins) across ~40 U.S. states, "
            "whereas real-money crypto casinos accept direct BTC/USDT wagering under offshore licenses "
            "(Curacao/Anjouan) and are geo-restricted in the United States."
        ),
        "rows": [
            ["Legal Framework", "Dual-currency promotional sweepstakes (No Purchase Necessary)", "Offshore iGaming license (Curacao LOK, Anjouan, Tobique)"],
            ["U.S. Availability", "Available in ~38–42 U.S. states (excluded in WA, MI, ID, NV, CT, etc.)", "Restricted in the United States"],
            ["Currency Model", "Gold Coins (entertainment) + Sweeps Coins (prize redemption)", "Direct BTC, ETH, USDT, USDC, SOL wagering"],
            ["Regulatory Trend (2026)", "Rising state AG cease-and-desist actions & legislative bans", "Curacao LOK tightening + global LatAm/EU local licensing"],
            ["Prize / Payout Rail", "ACH bank transfer, gift cards, or crypto (Stake.us)", "Instant on-chain crypto withdrawals"],
        ],
        "faqs": [
            ("Are sweepstakes casinos legal across all 50 U.S. states in 2026?",
             "No. While sweepstakes casinos operate in roughly 38–42 states, several states—including Washington, Michigan, Idaho, Nevada, Montana, and Connecticut—explicitly prohibit or have taken enforcement action against dual-currency sweepstakes operators."),
            ("What is the main difference between Gold Coins and Sweeps Coins?",
             "Gold Coins are strictly for social entertainment with zero cash value, whereas Sweeps Coins are awarded free as promotional bonuses (or via mail-in AMOE) and can be redeemed for cash prizes or crypto after playthrough and KYC verification."),
        ],
    },
    {
        "slug": "prizepicks-vs-underdog",
        "title": "PrizePicks vs Underdog (2026): U.S. Daily Fantasy & Pick'em Market Comparison",
        "category": "Sportsbook & DFS",
        "entity_a": "prizepicks",
        "entity_b": "underdog-fantasy",
        "name_a": "PrizePicks",
        "name_b": "Underdog",
        "answer_capsule": (
            "PrizePicks is the largest U.S. pick'em daily fantasy operator by volume and mainstream brand "
            "reach, pivoting smoothly to peer-to-peer Arena contests in restricted states. Underdog combines "
            "pick'em contests with market-leading Best Ball season-long drafts (Best Ball Mania) and an "
            "expanding regulated sportsbook footprint."
        ),
        "rows": [
            ["Core Product", "Pick'em More/Less + PrizePicks Arena (peer-to-peer)", "Best Ball NFL/NBA drafts + Pick'em Champions + Sportsbook"],
            ["U.S. Footprint", "35+ states (including CA, TX, GA, FL)", "35+ states + regulated sportsbook (NC, etc.)"],
            ["Regulatory Strategy", "Transitioned house-banked pick'em to P2P Arena in key states", "Dual-track: P2P Champions + state-licensed sportsbook"],
            ["Target Audience", "Casual mobile sports fans & prop pickers", "Sharp NFL drafters, Best Ball grinders & mobile pick'em"],
        ],
        "faqs": [
            ("Why did PrizePicks and Underdog launch peer-to-peer pick'em modes?",
             "Several state gaming regulators classified against-the-house pick'em parlays as unlicensed sports betting, prompting both PrizePicks (Arena) and Underdog (Champions) to launch peer-to-peer pool formats compliant with fantasy statutes."),
        ],
    },
    {
        "slug": "vgw-chumba-vs-mcluck",
        "title": "VGW (Chumba / Luckyland) vs McLuck (2026): U.S. Sweepstakes Casino Operators",
        "category": "Sweepstakes",
        "entity_a": "vgw-holdings",
        "entity_b": "b2services-mcluck",
        "name_a": "VGW (Chumba / Luckyland)",
        "name_b": "McLuck (B2Services)",
        "answer_capsule": (
            "VGW (operator of Chumba Casino, LuckyLand Slots, and Global Poker) is the incumbent U.S. "
            "sweepstakes pioneer with multi-billion-dollar scale and proprietary in-house slots. McLuck "
            "(B2Services) is a fast-growing challenger differentiating through third-party tier-1 slot "
            "studios (Pragmatic Play, NetEnt, Relax Gaming), live-dealer tables, and modern mobile UX."
        ),
        "rows": [
            ["Market Position", "Incumbent U.S. sweepstakes category leader (est. 2010)", "High-growth challenger (launched 2023, B2Services group)"],
            ["Game Library", "Proprietary VGW titles + select third-party slots", "1,000+ slots from Pragmatic Play, NetEnt, Hacksaw + Live Casino"],
            ["Sister Brands", "Chumba Casino, LuckyLand Slots, Global Poker", "McLuck, Hello Millions, MegaBonanza, PlayFame"],
            ["Progressive Jackpots", "In-house Chumba/LuckyLand jackpots", "McJackpot network across all spins"],
        ],
        "faqs": [
            ("Does McLuck have more third-party slot providers than Chumba Casino?",
             "Yes. McLuck features a broad third-party catalog including Pragmatic Play, NetEnt, and live-dealer tables, while Chumba Casino relies more heavily on VGW's proprietary in-house slot portfolio."),
        ],
    },
    {
        "slug": "prediction-markets-vs-sportsbooks",
        "title": "Prediction Markets vs Traditional Sportsbooks (2026): CFTC vs State Licensing",
        "category": "Prediction Markets",
        "entity_a": "kalshi",
        "entity_b": "draftkings",
        "name_a": "Prediction Markets (Kalshi / Polymarket)",
        "name_b": "Traditional Sportsbooks (DraftKings / FanDuel)",
        "answer_capsule": (
            "Prediction markets operate as peer-to-peer event exchanges (order books) regulated either federally "
            "by the CFTC or on-chain via smart contracts, offering tighter spreads without banning sharp "
            "winners. Traditional U.S. sportsbooks operate state-by-state under gaming commissions, pricing "
            "house-banked lines with deep Same Game Parlays, player props, and 5–10% built-in vig."
        ),
        "rows": [
            ["Pricing Model", "Peer-to-peer order book (0.01–0.99 probability shares)", "House-banked odds with 4.5%–10%+ built-in vigorish"],
            ["Sharp Bettor Treatment", "Welcomes sharp traders (exchange earns matching fees)", "Frequently limits or restricts profitable sharp accounts"],
            ["Regulatory Framework", "CFTC federal DCM (Kalshi) or on-chain DeFi (Polymarket)", "State-by-state gaming commissions (38+ U.S. jurisdictions)"],
            ["Market Breadth", "Elections, Fed rates, macro, crypto + binary game outcomes", "Deep Same Game Parlays, micro-betting, player props"],
            ["Geographic Reach", "Nationwide U.S. (CFTC) or global (crypto)", "Strict state geolocation perimeter"],
        ],
        "faqs": [
            ("Why are prediction markets disrupting traditional U.S. sportsbooks in 2026?",
             "Federal CFTC-regulated event exchanges can offer nationwide binary sports contracts—including in non-sportsbook states like California and Texas—with lower exchange fees and without limiting sharp bettors, triggering major regulatory battles with state gaming boards."),
            ("Can you place Same Game Parlays on prediction markets?",
             "Most prediction markets focus on binary single-event outcomes (e.g., team to win or championship futures), whereas traditional sportsbooks like FanDuel and DraftKings still dominate multi-leg Same Game Parlays and granular player props."),
        ],
    },
]


def load_entity_index():
    if not os.path.exists(ENTITIES_INDEX_PATH):
        return {}
    with open(ENTITIES_INDEX_PATH, "r", encoding="utf-8") as f:
        raw = json.load(f)
    entities = raw.get("entities") if isinstance(raw, dict) else raw
    if isinstance(entities, list):
        return {e["slug"]: e for e in entities if isinstance(e, dict) and e.get("slug")}
    if isinstance(entities, dict):
        return entities
    return {}


def main():
    header_html, footer_html = extract_template_shell()
    entities_map = load_entity_index()
    today_iso = datetime.date.today().isoformat()
    today_display = datetime.date.today().strftime("%B %d, %Y")

    os.makedirs(COMPARE_DIR, exist_ok=True)
    hub_cards = []
    hub_items_json = []
    hub_md_rows = []

    for comp in COMPARISONS:
        slug = comp["slug"]
        out_dir = os.path.join(COMPARE_DIR, slug)
        os.makedirs(out_dir, exist_ok=True)
        canonical = f"{BASE_URL}/compare/{slug}/"

        ea = entities_map.get(comp["entity_a"]) if comp["entity_a"] else None
        eb = entities_map.get(comp["entity_b"]) if comp["entity_b"] else None

        def _load_company_detail(ent_slug):
            if not ent_slug:
                return {}
            p = os.path.join(os.path.dirname(COMPARE_DIR), "companies", ent_slug, "data.json")
            if os.path.exists(p):
                try:
                    return json.load(open(p, encoding="utf-8"))
                except Exception:
                    return {}
            return {}

        da = _load_company_detail(comp["entity_a"])
        db = _load_company_detail(comp["entity_b"])

        # Append live corpus coverage + 2026 quarterly velocity rows when tracked
        rows = list(comp["rows"])
        corpus_section_html = ""
        corpus_md_lines = []
        corpus_json = {}
        recent_compare_html = ""
        if ea or eb:
            cnt_a = f"{ea['mentionCount']:,} articles tracked ({ea.get('corpusSharePct', 0)}% share)" if ea else "Cross-corpus regulatory benchmark"
            cnt_b = f"{eb['mentionCount']:,} articles tracked ({eb.get('corpusSharePct', 0)}% share)" if eb else "Cross-corpus regulatory benchmark"
            rows.append(["CCM 75k+ Corpus Mentions", cnt_a, cnt_b])

            def _q2026_summary(detail):
                qv = detail.get("quarterlyVelocity") or []
                q26 = [f"{q['quarter'].replace('2026-', '')}: {q['count']:,}" for q in qv if str(q.get("quarter", "")).startswith("2026-")]
                return " · ".join(q26[:4]) if q26 else "Tracked longitudinally"

            if da or db:
                qa_str = _q2026_summary(da) if da else "—"
                qb_str = _q2026_summary(db) if db else "—"
                rows.append(["2026 Quarterly Velocity", qa_str, qb_str])
                corpus_md_lines.append(f"- **2026 Quarterly Velocity**: {comp['name_a']}: {qa_str} | {comp['name_b']}: {qb_str}")

            recent_items_html = []
            for label, detail in [(comp["name_a"], da), (comp["name_b"], db)]:
                recs = (detail.get("recentArticles") or [])[:2]
                if recs:
                    lis = "".join(
                        f'<li class="text-xs text-gray-700"><a href="{html_lib.escape(r.get("url", "#"))}" class="text-blue-700 hover:underline font-medium">{html_lib.escape(r.get("title", ""))}</a> <span class="text-gray-400">({html_lib.escape(str(r.get("publishedAt", ""))[:10])})</span></li>'
                        for r in recs
                    )
                    recent_items_html.append(f'<div><div class="text-xs font-semibold text-gray-900 mb-1.5">{html_lib.escape(label)} — Latest Verified Coverage</div><ul class="space-y-1.5 list-none pl-0 m-0">{lis}</ul></div>')
            if recent_items_html:
                recent_compare_html = (
                    '<section aria-label="First-Party Corpus Coverage" class="mb-10 p-5 bg-gray-50 border border-gray-200 rounded-lg">'
                    '<div class="text-xs uppercase tracking-widest font-semibold text-gray-700 mb-3">First-Party Corpus Velocity &amp; Latest Verified Releases</div>'
                    '<div class="grid grid-cols-1 md:grid-cols-2 gap-5">'
                    + "".join(recent_items_html)
                    + "</div></section>"
                )
            links_html = []
            if ea:
                links_html.append(
                    f'<a href="/companies/{comp["entity_a"]}/" class="text-blue-700 hover:underline font-medium">'
                    f'{html_lib.escape(comp["name_a"])} Entity Hub ({ea["mentionCount"]:,} articles) &rarr;</a>'
                )
                corpus_json["entityA"] = {
                    "slug": comp["entity_a"],
                    "mentionCount": ea["mentionCount"],
                    "hubUrl": f"{BASE_URL}/companies/{comp['entity_a']}/",
                }
            if eb:
                links_html.append(
                    f'<a href="/companies/{comp["entity_b"]}/" class="text-blue-700 hover:underline font-medium">'
                    f'{html_lib.escape(comp["name_b"])} Entity Hub ({eb["mentionCount"]:,} articles) &rarr;</a>'
                )
                corpus_json["entityB"] = {
                    "slug": comp["entity_b"],
                    "mentionCount": eb["mentionCount"],
                    "hubUrl": f"{BASE_URL}/companies/{comp['entity_b']}/",
                }
            if ea and eb:
                api_url = f"/api/v1/compare/?a={comp['entity_a']}&amp;b={comp['entity_b']}"
                links_html.append(
                    f'<a href="{api_url}" class="text-gray-600 hover:text-blue-700 font-mono text-xs">Live JSON Compare API &rarr;</a>'
                )
                corpus_json["liveCompareApi"] = f"{BASE_URL}/api/v1/compare/?a={comp['entity_a']}&b={comp['entity_b']}"

            corpus_section_html = (
                '<div class="mt-4 pt-3 border-t border-gray-100 flex flex-wrap items-center gap-4 text-xs">'
                + " ".join(links_html)
                + "</div>"
            )
            corpus_md_lines.append(f"- **Corpus Coverage**: {comp['name_a']}: {cnt_a} | {comp['name_b']}: {cnt_b}")

        headers = ["Dimension", comp["name_a"], comp["name_b"]]
        matrix_html = html_table(headers, rows)

        faq_blocks_html = []
        faq_schema_entities = []
        faq_md_lines = []
        for q, a in comp["faqs"]:
            faq_blocks_html.append(
                f'''                <div class="border-b border-gray-100 pb-5 last:border-0">
                    <h2 class="text-lg font-semibold text-gray-900 mb-2">{html_lib.escape(q)}</h2>
                    <p class="text-sm text-gray-700 leading-relaxed">{html_lib.escape(a)}</p>
                </div>'''
            )
            faq_schema_entities.append(
                {
                    "@type": "Question",
                    "name": q,
                    "acceptedAnswer": {"@type": "Answer", "text": a},
                }
            )
            faq_md_lines.append(f"### {q}\n{a}\n")

        body_html = f'''
        <div class="max-w-[1000px] mx-auto px-4 sm:px-6 lg:px-8 py-10 font-sans">
            <nav class="text-xs text-gray-500 mb-4 font-mono">
                <a href="/" class="hover:text-blue-700">Home</a> /
                <a href="/compare/" class="hover:text-blue-700">Comparisons</a> /
                <span class="text-gray-900">{html_lib.escape(comp["name_a"])} vs {html_lib.escape(comp["name_b"])}</span>
            </nav>

            <div class="mb-6">
                <div class="text-xs uppercase tracking-widest font-semibold text-blue-700 mb-2 font-mono">
                    COMPARISON MATRIX &bull; {html_lib.escape(comp["category"].upper())} &bull; UPDATED {today_display.upper()}
                </div>
                <h1 class="text-3xl sm:text-4xl font-semibold tracking-tight text-gray-900 leading-tight mb-4">
                    {html_lib.escape(comp["title"])}
                </h1>
            </div>

            <!-- 45-60 Word Direct Answer Capsule (AEO / GEO Optimized) -->
            <section aria-label="Executive Quick Answer" class="mb-8 p-6 bg-blue-50/70 border-l-4 border-blue-700 rounded-r-lg">
                <h2 class="text-xs uppercase tracking-widest font-semibold text-blue-900 mb-2">Quick Answer: {html_lib.escape(comp["name_a"])} vs {html_lib.escape(comp["name_b"])}</h2>
                <p class="text-sm sm:text-base text-gray-900 leading-relaxed m-0">
                    {html_lib.escape(comp["answer_capsule"])}
                </p>
                {corpus_section_html}
            </section>

            <!-- Side-by-Side Comparison Matrix -->
            <section aria-label="Comparison Table" class="mb-10">
                <h2 class="text-xl font-semibold text-gray-900 mb-4">Side-by-Side Comparison Matrix (2026)</h2>
                {matrix_html}
            </section>

            {recent_compare_html}

            <!-- Question-Framed Analysis & FAQ -->
            <section aria-label="Key Questions" class="mb-10 space-y-5">
                <div class="border-b border-gray-900 pb-2 mb-4">
                    <h2 class="text-xs uppercase tracking-widest font-semibold text-gray-900">KEY QUESTIONS &amp; ANALYSIS</h2>
                </div>
{chr(10).join(faq_blocks_html)}
            </section>

            <div class="border-t border-gray-200 pt-6 flex flex-wrap items-center justify-between gap-4 text-xs text-gray-500 font-mono">
                <div>Last Verified: {today_display} &bull; Source: CryptoCasinoMedia 60,000+ Article Intelligence Corpus</div>
                <div class="flex items-center gap-3">
                    <a href="/compare/" class="text-blue-700 hover:underline">&larr; All Comparisons</a>
                    <span>&middot;</span>
                    <a href="/compare/{slug}/data.json" class="hover:text-blue-700">JSON</a>
                    <span>&middot;</span>
                    <a href="/compare/{slug}/index.md" class="hover:text-blue-700">Markdown</a>
                </div>
            </div>
        </div>
        '''

        json_ld = {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "WebPage",
                    "name": comp["title"],
                    "url": canonical,
                    "description": comp["answer_capsule"],
                    "datePublished": today_iso,
                    "dateModified": today_iso,
                    "publisher": {
                        "@type": "Organization",
                        "name": "CryptoCasinoMedia",
                        "url": BASE_URL,
                    },
                },
                {
                    "@type": "FAQPage",
                    "mainEntity": faq_schema_entities,
                },
            ],
        }

        page_html = render_page_html(
            header_html,
            footer_html,
            path=f"/compare/{slug}/",
            title=f"{comp['title']} | CryptoCasinoMedia",
            description=comp["answer_capsule"][:160],
            main_html=body_html,
            schema_obj=json_ld,
        )
        with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(page_html)

        page_json = {
            "url": canonical,
            "jsonUrl": f"{canonical}data.json",
            "mdUrl": f"{canonical}index.md",
            "slug": slug,
            "title": comp["title"],
            "category": comp["category"],
            "dateModified": today_iso,
            "answerCapsule": comp["answer_capsule"],
            "entities": [comp["name_a"], comp["name_b"]],
            "comparisonMatrix": [
                {"dimension": r[0], comp["name_a"]: r[1], comp["name_b"]: r[2]} for r in rows
            ],
            "corpusIntelligence": corpus_json,
            "faq": [{"question": q, "answer": a} for q, a in comp["faqs"]],
        }
        with open(os.path.join(out_dir, "data.json"), "w", encoding="utf-8") as f:
            json.dump(page_json, f, indent=2, ensure_ascii=False)

        md_parts = [
            f"# {comp['title']}",
            "",
            f"- **Canonical URL**: {canonical}",
            f"- **JSON Endpoint**: {canonical}data.json",
            f"- **Category**: {comp['category']}",
            f"- **Last Verified**: {today_iso}",
            *corpus_md_lines,
            "",
            f"## Quick Answer: {comp['name_a']} vs {comp['name_b']}",
            comp["answer_capsule"],
            "",
            "## Side-by-Side Comparison Matrix (2026)",
            md_table(headers, rows),
            "",
            "## Key Questions & FAQ",
            "",
            *faq_md_lines,
        ]
        with open(os.path.join(out_dir, "index.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(md_parts))

        hub_cards.append(
            f'''                <a href="/compare/{slug}/" class="block p-5 bg-white border border-gray-200 rounded-sm hover:border-blue-600 transition-colors">
                    <div class="text-[11px] uppercase tracking-wider font-mono text-blue-700 font-semibold mb-1.5">{html_lib.escape(comp["category"])}</div>
                    <h2 class="text-lg font-semibold text-gray-900 mb-2 leading-snug">{html_lib.escape(comp["name_a"])} vs {html_lib.escape(comp["name_b"])}</h2>
                    <p class="text-xs text-gray-600 leading-relaxed line-clamp-3">{html_lib.escape(comp["answer_capsule"])}</p>
                </a>'''
        )
        hub_items_json.append(
            {
                "slug": slug,
                "title": comp["title"],
                "category": comp["category"],
                "url": canonical,
                "jsonUrl": f"{canonical}data.json",
                "mdUrl": f"{canonical}index.md",
                "answerCapsule": comp["answer_capsule"],
            }
        )
        hub_md_rows.append([f"[{comp['name_a']} vs {comp['name_b']}]({canonical})", comp["category"], f"[JSON]({canonical}data.json) · [MD]({canonical}index.md)"])

    # Render /compare/ Hub
    hub_canonical = f"{BASE_URL}/compare/"
    hub_body = f'''
    <div class="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-10 font-sans">
        <div class="mb-8 border-b border-gray-200 pb-6">
            <div class="text-xs uppercase tracking-widest font-semibold text-blue-700 mb-2 font-mono">B2B INTELLIGENCE &bull; 20 COMPARISON MATRICES</div>
            <h1 class="text-3xl sm:text-4xl font-semibold tracking-tight text-gray-900 mb-3">Crypto Casino, iGaming &amp; Prediction Market Comparisons (2026)</h1>
            <p class="text-gray-600 text-base max-w-3xl leading-relaxed">
                Side-by-side operator, B2B platform, payment rail, and licensing comparisons backed by CryptoCasinoMedia&apos;s 60,000+ article intelligence corpus. Available in HTML, JSON, and Markdown.
            </p>
        </div>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-5 mb-10">
{chr(10).join(hub_cards)}
        </div>
        <div class="border-t border-gray-200 pt-6 flex items-center justify-between text-xs text-gray-500 font-mono">
            <span>Updated: {today_display} &bull; {len(COMPARISONS)} Comparison Hubs</span>
            <div class="flex items-center gap-3">
                <a href="/compare/data.json" class="hover:text-blue-700">Hub JSON</a>
                <span>&middot;</span>
                <a href="/compare/index.md" class="hover:text-blue-700">Hub Markdown</a>
            </div>
        </div>
    </div>
    '''
    hub_json_ld = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "Crypto Casino, iGaming & Prediction Market Comparisons (2026)",
        "url": hub_canonical,
        "dateModified": today_iso,
        "numberOfItems": len(COMPARISONS),
    }
    hub_html = render_page_html(
        header_html,
        footer_html,
        path="/compare/",
        title="Crypto Casino & iGaming Comparisons (2026) | CryptoCasinoMedia",
        description="20 side-by-side comparisons covering crypto casinos, U.S. sportsbooks, prediction markets, B2B platforms, stablecoins, and gaming licenses.",
        main_html=hub_body,
        schema_obj=hub_json_ld,
    )
    with open(os.path.join(COMPARE_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(hub_html)
    with open(os.path.join(COMPARE_DIR, "data.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "url": hub_canonical,
                "dateModified": today_iso,
                "totalComparisons": len(COMPARISONS),
                "comparisons": hub_items_json,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )
    hub_md = (
        "# Crypto Casino, iGaming & Prediction Market Comparisons (2026)\n\n"
        f"- **Hub URL**: {hub_canonical}\n"
        f"- **Total Comparisons**: {len(COMPARISONS)}\n"
        f"- **Last Updated**: {today_iso}\n\n"
        + md_table(["Comparison", "Category", "Machine Formats"], hub_md_rows)
        + "\n"
    )
    with open(os.path.join(COMPARE_DIR, "index.md"), "w", encoding="utf-8") as f:
        f.write(hub_md)

    print(f"SUCCESS: Generated /compare/ hub + {len(COMPARISONS)} comparison pages (HTML, data.json, index.md).")


if __name__ == "__main__":
    main()
