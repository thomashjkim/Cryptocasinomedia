#!/usr/bin/env python3
"""
1. Generates 10 high-density evergreen 2026 B2B Guides under /guides/<slug>/
   (HTML + Article/FAQPage JSON-LD + data.json + index.md) and appends their
   cards cleanly to /guides/index.html (idempotent, matching existing design).
2. Enriches the 5 main vertical category hubs (/crypto-casinos/, /sportsbook/,
   /payments/, /sweepstakes/, /regulation/) in data.json and index.md ONLY
   (zero HTML modifications to category hub front-ends) with first-party
   40,000+ corpus intelligence, tracked /companies/ links, /datasets/ links,
   and top 25 latest vertical releases.
"""

import datetime
import html as html_lib
import json
import os
import re
import sys
from collections import Counter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
INDEX_DIR = os.path.join(PROJECT_ROOT, "index")
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
sys.path.insert(0, SCRIPT_DIR)

from generate_datasets import (
    BASE_URL,
    extract_template_shell,
    html_table,
    load_unique_articles,
    load_us_state_regs,
    md_table,
    render_page_html,
)

GUIDES_DIR = os.path.join(INDEX_DIR, "guides")


def build_guide_schema(canonical_url, title, desc, updated_iso, faq_items):
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Article",
                "@id": f"{canonical_url}#article",
                "headline": title,
                "description": desc,
                "url": canonical_url,
                "datePublished": "2026-12-11T15:00:00Z",
                "dateModified": updated_iso,
                "author": {
                    "@type": "Organization",
                    "name": "CryptoCasinoMedia Research Desk",
                    "url": f"{BASE_URL}/authors/cryptocasinomedia-research/",
                },
                "publisher": {
                    "@type": "Organization",
                    "name": "CryptoCasinoMedia",
                    "url": f"{BASE_URL}/",
                    "logo": {"@type": "ImageObject", "url": f"{BASE_URL}/favicon.ico"},
                },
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


def get_new_guides_spec(total_corpus, state_count):
    return [
        {
            "slug": "us-sweepstakes-casino-legal-states-2026",
            "badge": "US Compliance Guide",
            "title": "US Sweepstakes Casino Legal States & Ban Tracker Guide (2026)",
            "short_desc": "51-jurisdiction US sweepstakes casino legality breakdown, state AG cease-and-desist actions, and dual-currency compliance.",
            "summary": f"As of late 2026, dual-currency sweepstakes casinos operate across the majority of US jurisdictions under promotional sweepstakes statutes, while states including Washington, Michigan, Idaho, Montana, Connecticut, and New York have enacted strict bans or active AG enforcement. CryptoCasinoMedia tracks all {state_count} US jurisdictions alongside {total_corpus:,} indexed industry releases.",
            "table_title": "US Sweepstakes Regulatory Tiers (2026)",
            "table_headers": ["Regulatory Tier", "Representative States", "Operator Compliance Posture"],
            "table_rows": [
                ["Explicitly Restricted / Banned", "WA, MI, ID, MT, CT, NY", "Geofenced out by major operators (VGW, Stake.us, High 5)"],
                ["Active Legislative / AG Scrutiny", "CA, NJ, MD, LA, NV, DE", "Heightened AMOE auditing, age-21 KYC, and legal review"],
                ["Permissible Under Sweepstakes Law", "TX, FL, OH, IL, GA, NC & others", "Dual-currency GC/SC model with free AMOE entry & 1x–3x playthrough"],
            ],
            "sections": [
                ("Dual-Currency Mechanics & Legal Foundation", "US sweepstakes casinos separate entertainment play (Gold Coins, non-redeemable) from promotional prize play (Sweeps Coins, redeemable for cash or crypto after playthrough). Compliance rests on eliminating the 'consideration' prong of illegal gambling via a bona fide Alternate Method of Entry (AMOE)."),
                ("2026 Enforcement Wave & Operator Responses", "State gaming regulators and Attorneys General have increasingly targeted unlicensed operators and payment processors. Leading platforms such as VGW (Chumba/Luckyland) and Stake.us maintain dynamic state-level geofencing, strict 21+ KYC verification, and transparent prize-redemption terms."),
            ],
            "links": [
                ("/datasets/sweepstakes-casinos/", "US 51-State Sweepstakes Legal Matrix Dataset"),
                ("/local/", "US 51-State Local Compliance Directory"),
                ("/companies/vgw-holdings/", "VGW Holdings Coverage Dossier"),
                ("/companies/stake/", "Stake Coverage Dossier"),
            ],
            "faq": [
                ("Where are sweepstakes casinos legal in the US in 2026?", "Sweepstakes casinos remain accessible in roughly 38–42 US states under promotional sweepstakes laws, while states such as Washington, Michigan, Idaho, Montana, and Connecticut prohibit or block them."),
                ("What is the difference between Gold Coins and Sweeps Coins?", "Gold Coins (GC) are purchased purely for social gameplay with zero monetary value, whereas Sweeps Coins (SC) are awarded as promotional bonuses or via free mail-in AMOE and can be redeemed for prizes."),
            ],
        },
        {
            "slug": "prediction-markets-kalshi-vs-polymarket-2026",
            "badge": "Prediction Markets",
            "title": "Kalshi vs. Polymarket: Prediction Markets & CFTC Regulation Guide (2026)",
            "short_desc": "Head-to-head B2B comparison of CFTC-regulated event contracts (Kalshi) vs. on-chain USDC markets (Polymarket) and sportsbook impact.",
            "summary": "Prediction markets became the fastest-growing vertical adjacent to US sportsbooks in 2025–2026. Kalshi operates as a CFTC-regulated Designated Contract Market (DCM) with fiat USD settlement nationwide, while Polymarket leads global on-chain volume using Polygon and USDC. Both face ongoing federal-vs-state jurisdictional disputes over sports event contracts.",
            "table_title": "Kalshi vs. Polymarket Architecture & Regulatory Comparison",
            "table_headers": ["Dimension", "Kalshi", "Polymarket"],
            "table_rows": [
                ["Regulatory Status", "CFTC-regulated DCM (US Federal)", "On-chain decentralized protocol (USDC / Polygon); US access restricted / evolving"],
                ["Settlement Rail", "USD (ACH, Wire, Debit, Crypto rails)", "USDC stablecoin on Polygon L2"],
                ["Distribution Partners", "Robinhood, retail brokerages, direct app", "Web3 wallets, API aggregators, media embeds"],
                ["Core Dispute in 2026", "State gaming commissions challenging sports event contracts", "Global licensing & US re-entry compliance frameworks"],
            ],
            "sections": [
                ("Why Sportsbooks Watch Event Contracts Closely", "Unlike state-licensed sportsbooks (DraftKings, FanDuel, BetMGM) that pay 15%–51% state GGR taxes and obtain per-state licenses, federally regulated event-contract exchanges operate under CFTC oversight. This structural difference has triggered federal litigation across Nevada, New Jersey, Maryland, and Massachusetts."),
                ("Liquidity, Pricing & Institutional Adoption", "Order-book pricing in prediction markets eliminates traditional sportsbook vig on liquid contracts, attracting institutional market makers and quantitative liquidity providers."),
            ],
            "links": [
                ("/datasets/prediction-markets/", "Prediction Markets & Event Contracts Dataset"),
                ("/companies/kalshi/", "Kalshi Coverage Intelligence Hub"),
                ("/companies/polymarket/", "Polymarket Coverage Intelligence Hub"),
                ("/companies/cftc/", "U.S. CFTC Regulatory Dossier"),
            ],
            "faq": [
                ("How does Kalshi differ from Polymarket?", "Kalshi is a US federally regulated CFTC exchange settling in USD, while Polymarket is a blockchain-based prediction market settling in USDC on Polygon."),
                ("Are sports event contracts regulated like sportsbooks?", "That is the central legal battle of 2026: CFTC-regulated exchanges argue federal preemption under the Commodity Exchange Act, while state gaming regulators assert state gambling authority."),
            ],
        },
        {
            "slug": "crypto-casino-licenses-curacao-mga-anjouan-2026",
            "badge": "Global Licensing",
            "title": "Crypto Casino Licenses Compared: Curaçao GCB vs. MGA vs. UKGC vs. Anjouan (2026)",
            "short_desc": "B2B comparison of licensing timelines, crypto-settlement permissibility, capital requirements, and PSP banking access in 2026.",
            "summary": "Choosing a gaming license in 2026 determines which payment rails, game studios, and geographies a crypto casino can access. Curaçao's LOK/GCB reform modernized direct licensing; Malta (MGA) and Isle of Man offer Tier-1 credibility with strict crypto controls; Anjouan and Tobique serve early-stage operators seeking fast time-to-market.",
            "table_title": "Major Crypto & iGaming Licensing Jurisdictions (2026)",
            "table_headers": ["Jurisdiction", "Crypto Native Support", "Typical Timeline", "Market Tier & Credibility"],
            "table_rows": [
                ["Curaçao (GCB / LOK)", "High (direct BTC/USDT/USDC)", "2–4 months", "Primary global crypto casino hub"],
                ["Malta (MGA)", "Controlled (DLT/VFA sandbox)", "6–12 months", "Tier-1 EU B2B & B2C gold standard"],
                ["UK (UKGC)", "Fiat-only direct (strict AML)", "6–12+ months", "Tier-1 regulated UK market"],
                ["Isle of Man (GSC)", "High (regulated crypto framework)", "3–6 months", "Tier-1 crypto-friendly hub"],
                ["Anjouan / Tobique", "High (crypto-native)", "3–6 weeks", "Emerging fast-launch offshore license"],
            ],
            "sections": [
                ("Curaçao LOK Transition & Compliance Upgrades", "Curaçao replaced its legacy master-sublicense structure with direct B2C and B2B licenses issued by the Curaçao Gaming Control Board (GCB), introducing formal AML audits, local substance requirements, and player dispute resolution."),
                ("Matching License Tier to Game Suppliers & PSPs", "Tier-1 live-dealer and slot studios (Evolution, Pragmatic Play, Play'n GO) and fiat-to-crypto on-ramps increasingly require direct GCB, MGA, or local national licenses (such as Brazil SPA or Ontario iGO)."),
            ],
            "links": [
                ("/datasets/global-licensing-index/", "Global Crypto & iGaming Licensing Dataset"),
                ("/companies/curacao-gcb/", "Curaçao GCB Regulatory Hub"),
                ("/companies/mga/", "Malta Gaming Authority Hub"),
                ("/companies/ukgc/", "UK Gambling Commission Hub"),
            ],
            "faq": [
                ("Which license is most common for crypto casinos in 2026?", "The Curaçao Gaming Control Board (GCB) direct license under the LOK framework remains the most widely held license among international crypto casinos, alongside Isle of Man and Anjouan."),
                ("Can MGA-licensed casinos accept cryptocurrency?", "Yes, under MGA's DLT/Virtual Financial Assets framework, provided operators meet strict source-of-funds, custody, and licensed VFA exchange compliance rules."),
            ],
        },
        {
            "slug": "crypto-casino-payment-rails-btc-usdt-usdc-2026",
            "badge": "Payments & Rails",
            "title": "Crypto Casino Payment Rails: BTC vs. USDT vs. USDC vs. Solana Guide (2026)",
            "short_desc": "Settlement latency, network fees, chargeback elimination, and stablecoin treasury workflows for B2B crypto casino cashiers.",
            "summary": "In 2026, stablecoins (USDT on TRON/Ethereum and USDC on Solana/Base/Polygon) account for the fastest-growing share of crypto casino deposits and withdrawals because they remove price volatility while settling in seconds for under $0.05 on Layer-2 and high-throughput chains.",
            "table_title": "Crypto Casino Settlement Rail Comparison (2026)",
            "table_headers": ["Asset / Network", "Median Finality", "Typical Fee", "Primary B2B Use Case"],
            "table_rows": [
                ["Bitcoin (BTC / Lightning)", "10–30 min (L1) / <2s (LN)", "$0.50–$5 (L1) / <$0.01 (LN)", "High-roller VIP deposits & brand trust"],
                ["USDT (TRON TRC-20)", "3–60 seconds", "$0.50–$1.50", "Global emerging-market liquidity leader"],
                ["USDC (Solana / Base / Polygon)", "1–5 seconds", "<$0.01", "Regulated institutional & Web3 cashier rail"],
                ["Ethereum (ETH / Arbitrum)", "2–15 seconds (L2)", "<$0.05 (L2)", "DeFi / GambleFi smart-contract settlement"],
            ],
            "sections": [
                ("Hot/Cold Wallet Treasury & Automated Sweeping", "Enterprise crypto cashiers isolate player deposit addresses, auto-sweep liquidity into MPC custody vaults, and maintain hot-wallet float caps to process instant withdrawals without exposing operator reserves."),
                ("On-Chain KYT (Know Your Transaction) Screening", "Modern compliance stacks integrate real-time blockchain analytics (Chainalysis, TRM Labs, Elliptic) directly into deposit/withdrawal webhooks to block sanctioned addresses and mixer flows automatically."),
            ],
            "links": [
                ("/datasets/crypto-payment-rails/", "Crypto Payment Rails & Stablecoin Dataset"),
                ("/companies/tether/", "Tether (USDT) Coverage Hub"),
                ("/companies/circle/", "Circle (USDC) Coverage Hub"),
                ("/companies/solana/", "Solana (SOL) Coverage Hub"),
            ],
            "faq": [
                ("Why are stablecoins dominating crypto casino cashiers in 2026?", "USDT and USDC eliminate player and operator volatility risk while enabling near-instant, zero-chargeback cross-border settlement."),
                ("Which blockchain has the lowest fees for casino withdrawals?", "Solana, Base, Arbitrum, and Polygon routinely settle USDC/USDT withdrawals in under 5 seconds for less than $0.01."),
            ],
        },
        {
            "slug": "provably-fair-crypto-casino-architecture-2026",
            "badge": "Technical Architecture",
            "title": "Provably Fair Architecture, Chainlink VRF & RTP Verification Guide (2026)",
            "short_desc": "How HMAC-SHA256 commit-reveal schemes, Chainlink VRF on-chain randomness, and independent RTP audits power crypto casino trust.",
            "summary": "Provably fair gaming lets players cryptographically verify every bet outcome after the round ends using a hashed Server Seed (committed before play), a player-controlled Client Seed, and an incrementing Nonce—supplemented in 2026 by on-chain verifiable randomness (Chainlink VRF) for smart-contract casinos.",
            "table_title": "Fairness Verification Models in Crypto iGaming",
            "table_headers": ["Model", "Verification Mechanism", "Best Fit", "Audit Overhead"],
            "table_rows": [
                ["HMAC-SHA256 Commit-Reveal", "Pre-committed Server Seed hash + Client Seed + Nonce", "Crash, Dice, Plinko, Mines, Originals", "Instant client-side verification"],
                ["On-Chain VRF (Chainlink VRF)", "Cryptographic proof verified by smart contract", "Fully on-chain Web3 / DeFi casinos", "Per-round gas / oracle fee"],
                ["Certified RNG Lab (GLI / iTech Labs)", "Third-party source-code & statistical RTP certification", "Regulated slots & live dealer studios", "Periodic lab recertification"],
            ],
            "sections": [
                ("How Commit-Reveal Prevents Outcome Manipulation", "Before a player places a wager, the casino publishes SHA-256(ServerSeed). Because SHA-256 is one-way and collision-resistant, the operator cannot alter the Server Seed after seeing the player's bet size or Client Seed. Once the player rotates seeds, the raw Server Seed is revealed for independent verification."),
                ("Combining Provably Fair Originals with Certified Slots", "Leading crypto casinos pair 98%–99% RTP provably fair in-house games (Dice, Crash, Plinko) with GLI/eCOGRA-certified third-party slots and live-dealer tables from Evolution, Pragmatic Play, and Hacksaw Gaming."),
            ],
            "links": [
                ("/companies/chainlink/", "Chainlink (LINK) Coverage Hub"),
                ("/companies/spribe/", "SPRIBE (Aviator) Coverage Hub"),
                ("/companies/bgaming/", "BGaming Provably Fair Hub"),
                ("/crypto-casinos/", "Crypto Casinos Vertical Hub"),
            ],
            "faq": [
                ("Can a casino cheat a provably fair game?", "Not if the Server Seed hash is committed before the bet and the player can set their own Client Seed—any post-bet alteration would break the SHA-256 hash match."),
                ("Do traditional online slots use provably fair seeds?", "Most third-party video slots use certified server-side RNGs audited by GLI, BMM, or iTech Labs rather than per-spin commit-reveal seeds."),
            ],
        },
        {
            "slug": "crypto-sportsbook-liquidity-odds-apis-2026",
            "badge": "Sportsbook Tech",
            "title": "Crypto Sportsbook Infrastructure, Odds Feeds & Risk Management Guide (2026)",
            "short_desc": "How modern crypto sportsbooks source official data feeds (Sportradar, Genius Sports), manage sharp action, and settle in-play bets.",
            "summary": "Running a profitable crypto sportsbook requires sub-second official odds feeds, automated sharp-bettor profiling, and multi-currency liability hedging. Top B2B providers such as Kambi, Sportradar, Genius Sports, and EveryMatrix supply turnkey pricing and risk engines that integrate directly with crypto wallets.",
            "table_title": "Sportsbook Data & Turnkey Provider Landscape (2026)",
            "table_headers": ["Layer", "Leading B2B Providers", "Core Function"],
            "table_rows": [
                ["Official League Data & Integrity", "Sportradar, Genius Sports", "Ultra-low-latency official scores, tracking & integrity monitoring"],
                ["Turnkey Sportsbook Engines", "Kambi, EveryMatrix (OddsMatrix), Digitain, BetConstruct", "Pre-match/in-play pricing, bet builder, cash-out & risk trading"],
                ["Crypto Wallet & Risk Layer", "SOFTSWISS Sportsbook, custom MPC cashiers", "Instant BTC/USDT bet settlement & automated limit scaling"],
            ],
            "sections": [
                ("Managing Sharp Action & Latency Arbitrage", "Because crypto sportsbooks often offer higher limits and faster onboarding, automated bet-delay timers, real-time line movement synced to pinnacle/exchange liquidity, and dynamic stake factoring are essential to protect hold percentages."),
                ("Micro-Betting, Same-Game Parlays & Esports", "In-play micro-markets and esports (CS2, Dota 2, League of Legends) drive disproportionately high turnover among crypto-native bettors compared to legacy fiat sportsbooks."),
            ],
            "links": [
                ("/companies/sportradar/", "Sportradar Intelligence Hub"),
                ("/companies/genius-sports/", "Genius Sports Intelligence Hub"),
                ("/companies/kambi/", "Kambi Group Intelligence Hub"),
                ("/sportsbook/", "Sportsbook Vertical Hub"),
            ],
            "faq": [
                ("How do crypto sportsbooks get live odds?", "Most license managed trading and official data feeds from B2B providers like Sportradar, Genius Sports, Kambi, or EveryMatrix rather than building pricing models from scratch."),
                ("Why is esports volume higher on crypto sportsbooks?", "Crypto-native demographics overlap heavily with global esports audiences, and instant 24/7 digital-asset settlement fits fast-paced live esports markets."),
            ],
        },
        {
            "slug": "igaming-kyc-aml-travel-rule-compliance-2026",
            "badge": "Compliance & AML",
            "title": "Crypto Casino KYC, AML, MiCA & FATF Travel Rule Compliance Guide (2026)",
            "short_desc": "Risk-based KYC tiers, EU MiCA stablecoin rules, FATF Travel Rule thresholds, and automated on-chain sanctions screening.",
            "summary": "Global regulators converged in 2026 on risk-based KYC/AML standards for crypto gambling: tiered identity verification triggered by cumulative withdrawal thresholds, real-time on-chain KYT screening, EU MiCA-compliant stablecoin custody, and FATF Travel Rule messaging for VASP-to-VASP transfers.",
            "table_title": "Tiered Risk-Based KYC/AML Framework (2026 Standard)",
            "table_headers": ["Compliance Tier", "Trigger Threshold", "Verification Controls"],
            "table_rows": [
                ["Tier 0 (Wallet / Registration)", "Account creation / micro deposits", "IP geolocation, sanctions list & on-chain KYT wallet screening"],
                ["Tier 1 (Standard KYC)", "Cumulative withdrawals (~$2,000+ equivalent)", "Government ID, liveness selfie & PEP/sanctions check"],
                ["Tier 2 (Enhanced Due Diligence)", "High-value VIPs or risk alerts ($10,000+)", "Source of Funds (SoF), Source of Wealth (SoW) & manual MLRO review"],
            ],
            "sections": [
                ("EU MiCA Impact on European Crypto Payments", "Under the European Union's Markets in Crypto-Assets (MiCA) regime, European VASPs and payment processors must use authorized Electronic Money Token (EMT) issuers and licensed CASPs, increasing USDC and EUR-pegged stablecoin adoption across regulated EU operators."),
                ("Balancing Frictionless UX with Regulatory Survival", "Automated biometric KYC (Sumsub, Veriff, Onfido) now completes Tier-1 verification in under 60 seconds, allowing operators to maintain high conversion while protecting banking and licensing relationships."),
            ],
            "links": [
                ("/datasets/us-global-regulation/", "US 51-State & Global Regulatory Index"),
                ("/companies/sec/", "U.S. SEC Regulatory Hub"),
                ("/companies/ukgc/", "UKGC Compliance Hub"),
                ("/regulation/", "Regulation Vertical Hub"),
            ],
            "faq": [
                ("Does the FATF Travel Rule apply to crypto casinos?", "When crypto casinos interact with regulated VASPs/exchanges above jurisdiction thresholds (often €1,000 or $3,000), originator and beneficiary Travel Rule data exchange increasingly applies."),
                ("What is KYT in crypto gambling?", "Know Your Transaction (KYT) is real-time blockchain analytics that scores incoming and outgoing crypto transfers for exposure to sanctioned wallets, hacks, darknet markets, or mixers."),
            ],
        },
        {
            "slug": "brazil-spa-ontario-regulated-igaming-entry-2026",
            "badge": "Regulated Markets",
            "title": "Regulated Market Entry Guide: Brazil SPA & Ontario iGO Licensing (2026)",
            "short_desc": "Tax structures, Pix payment mandates, local entity rules, and B2B supplier certification for Brazil and Ontario.",
            "summary": "Brazil (regulated by the Ministry of Finance's SPA) and Ontario, Canada (regulated by AGCO and iGaming Ontario) represent the two highest-growth newly regulated iGaming markets in the Americas. Both enforce strict local payment, responsible gambling, and technical certification standards.",
            "table_title": "Brazil SPA vs. Ontario iGO Market Comparison (2026)",
            "table_headers": ["Parameter", "Brazil (SPA / Law 14.790)", "Ontario (AGCO / iGO)"],
            "table_rows": [
                ["Regulator", "Secretariat of Prizes and Bets (SPA)", "AGCO & iGaming Ontario (iGO)"],
                ["Primary Payment Rail", "Pix (mandatory local instant rail; crypto/credit restricted)", "Interac e-Transfer, cards, regulated e-wallets"],
                ["Tax / Revenue Share", "12% GGR tax + federal/corporate levies + license fee", "~20% gross gaming revenue share"],
                ["Local Presence", "Mandatory Brazilian subsidiary & .bet.br domain", "AGCO registration + iGO operating agreement"],
            ],
            "sections": [
                ("Brazil's .bet.br Transition & Enforcement", "Brazil's SPA enforces domain blocking of unlicensed operators via ANATEL and prohibits credit cards and direct crypto deposits on licensed .bet.br platforms, making instant Pix integration and local KYC mandatory."),
                ("Ontario's Open Competitive Model", "Ontario's open licensing model hosts 45+ regulated operators (including DraftKings, FanDuel, BetMGM, bet365, and BetRivers), providing a proven blueprint for other Canadian provinces such as Alberta."),
            ],
            "links": [
                ("/datasets/global-licensing-index/", "Global Licensing Jurisdictions Dataset"),
                ("/companies/flutter-entertainment/", "Flutter Entertainment Hub"),
                ("/companies/betano-kaizen/", "Kaizen Gaming (Betano) Hub"),
                ("/companies/rush-street-interactive/", "Rush Street Interactive Hub"),
            ],
            "faq": [
                ("Can licensed Brazilian betting sites accept cryptocurrency?", "Under Brazil's SPA regulations, licensed .bet.br operators must use authorized local financial institutions and Pix; direct cryptocurrency deposits are prohibited."),
                ("How many operators are licensed in Ontario?", "Ontario maintains an open market with over 45 registered commercial operators operating dozens of regulated sportsbook and online casino sites."),
            ],
        },
        {
            "slug": "igaming-turnkey-platforms-softswiss-everymatrix-2026",
            "badge": "B2B Platforms",
            "title": "B2B Crypto Casino Turnkey Platforms: SOFTSWISS vs. EveryMatrix vs. BetConstruct (2026)",
            "short_desc": "Architectural comparison of PAM systems, game aggregators, crypto cashiers, and enterprise scalability for B2B operators.",
            "summary": "Launching or migrating an enterprise crypto casino or regulated sportsbook hinges on the Player Account Management (PAM) platform and game aggregator. SOFTSWISS leads in crypto-native turnkey speed, EveryMatrix excels in modular Tier-1 regulated APIs, and BetConstruct offers broad omnichannel and LatAm/EMEA coverage.",
            "table_title": "B2B iGaming Platform & Aggregator Comparison (2026)",
            "table_headers": ["Provider", "Core Strength", "Game Aggregation", "Ideal Operator Profile"],
            "table_rows": [
                ["SOFTSWISS", "Crypto-native PAM, built-in crypto processing & fast launch", "20,000+ titles via Game Aggregator", "Crypto-first international casinos & multi-brand groups"],
                ["EveryMatrix", "Modular PAM (GamMatrix), CasinoEngine & OddsMatrix", "25,000+ titles across regulated markets", "Tier-1 regulated & multi-jurisdiction operators"],
                ["BetConstruct", "Full-suite sportsbook, casino, retail & crypto tools", "10,000+ titles + proprietary live studio", "Emerging markets, omnichannel & LatAm/EMEA brands"],
                ["Bragg / Sportingtech", "Managed turnkey + proprietary RGS content", "10,000+ localized titles", "Fast-scaling LatAm & regulated European entrants"],
            ],
            "sections": [
                ("White-Label vs. Turnkey vs. Modular API Stack", "White-label setups share infrastructure and licensing for rapid launch (4–8 weeks) at higher revenue-share costs; turnkey and modular API stacks give operators full database ownership, custom front-ends, and direct licensing control."),
                ("Critical B2B Selection Criteria in 2026", "Operators evaluate PAMs on multi-currency wallet precision (satoshi/wei accounting), bonus-abuse prevention, real-time BI webhooks, and uptime SLAs during peak sporting events."),
            ],
            "links": [
                ("/companies/softswiss/", "SOFTSWISS Intelligence Hub"),
                ("/companies/everymatrix/", "EveryMatrix Intelligence Hub"),
                ("/companies/betconstruct/", "BetConstruct Intelligence Hub"),
                ("/companies/bragg-gaming/", "Bragg Gaming Intelligence Hub"),
            ],
            "faq": [
                ("What is the difference between a white-label and turnkey crypto casino?", "White-label bundles the platform provider's license and payment setup for speed, while turnkey gives the operator its own license, direct PSP contracts, and full control over brand and player data."),
                ("Which platform is best known for crypto-native casinos?", "SOFTSWISS is widely recognized as the pioneer of crypto-native casino turnkey infrastructure and game aggregation."),
            ],
        },
        {
            "slug": "crypto-casino-affiliate-geo-aeo-distribution-2026",
            "badge": "GEO & PR Strategy",
            "title": "B2B iGaming Press Release Distribution, SEO & AI Citation (GEO/AEO) Guide (2026)",
            "short_desc": "How crypto casinos, suppliers, and fintechs earn citations in ChatGPT, Claude, Perplexity, and Google AI Overviews.",
            "summary": "In 2026, B2B iGaming visibility requires optimizing for both traditional search engines and generative AI answer engines (GEO/AEO). Structured JSON-LD entities, machine-readable Markdown/JSON feeds, empirical first-party benchmarks, and authoritative press release distribution dramatically increase AI crawler ingestion and citation probability.",
            "table_title": "Traditional SEO vs. 2026 AI Citation (GEO/AEO) Signals",
            "table_headers": ["Optimization Layer", "Legacy SEO Focus", "2026 GEO / AEO Requirement"],
            "table_rows": [
                ["Content Format", "HTML pages only", "Triple-format delivery: HTML + data.json + clean index.md"],
                ["Structured Data", "Basic Article meta tags", "NewsArticle + Organization (Wikidata sameAs) + Dataset + FAQPage"],
                ["Discovery Protocols", "XML Sitemap only", "Split Sitemaps + llms.txt + MCP Server + REST API + IndexNow"],
                ["Citation Trigger", "Keyword density", "Answer-First facts, original quantitative tables & entity hubs"],
            ],
            "sections": [
                ("Why AI Crawlers Prefer Machine-Readable Newsrooms", "Empirical server telemetry shows AI crawlers (ClaudeBot, GPTBot, OAI-SearchBot, Meta-ExternalAgent) adopt clean Markdown and JSON feeds at over 50% of total traffic while cutting bandwidth overhead by more than 80%."),
                ("Structuring B2B Press Releases for Maximum Citation", "High-performing iGaming press releases lead with concrete numbers (licensing jurisdiction, GGR/funding figures, launch dates, partner entities), avoid vague promotional fluff, and distribute through AI-indexed industry wires."),
            ],
            "links": [
                ("/submit/", "Submit a B2B Press Release"),
                ("/developers/", "Developer & AI Agent API Portal"),
                ("/datasets/", "CryptoCasinoMedia First-Party Datasets"),
                ("/companies/", "100+ Tracked Company Intelligence Hubs"),
            ],
            "faq": [
                ("What is GEO/AEO for iGaming brands?", "Generative Engine Optimization (GEO) and Answer Engine Optimization (AEO) structure brand facts, press releases, and data tables so LLMs like ChatGPT, Claude, and Perplexity cite them accurately."),
                ("How can an iGaming company get indexed faster by AI crawlers?", "Publish structured announcements on AI-native B2B wires that expose clean Markdown, JSON feeds, Wikidata-linked JSON-LD, llms.txt, and IndexNow instant submission."),
            ],
        },
    ]


def generate_new_guides(articles, state_regs):
    body_header, footer_tail = extract_template_shell()
    updated_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    total_corpus = len(articles)
    state_count = len(state_regs)
    guides = get_new_guides_spec(total_corpus, state_count)

    for g in guides:
        slug = g["slug"]
        path = f"/guides/{slug}/"
        canonical = f"{BASE_URL}{path}"
        out_dir = os.path.join(GUIDES_DIR, slug)
        os.makedirs(out_dir, exist_ok=True)
        esc = html_lib.escape
        schema_obj = build_guide_schema(canonical, g["title"], g["short_desc"], updated_iso, g["faq"])

        sec_html = "".join(
            f'<section class="mb-8"><h2 class="text-2xl font-semibold text-gray-900 mb-3">{esc(h)}</h2>'
            f'<p class="text-gray-700 leading-relaxed text-base">{esc(p)}</p></section>'
            for h, p in g["sections"]
        )
        faq_html = "".join(
            f'<div class="border-b border-gray-200 py-4"><h3 class="font-semibold text-gray-900 mb-1">{esc(q)}</h3>'
            f'<p class="text-sm text-gray-700 leading-relaxed">{esc(a)}</p></div>'
            for q, a in g["faq"]
        )
        links_html = "".join(
            f'<a href="{href}" class="inline-flex items-center px-3 py-2 bg-gray-100 border border-gray-200 text-xs font-medium text-gray-900 hover:border-blue-600 rounded-sm">{esc(label)} &rarr;</a>'
            for href, label in g["links"]
        )

        main_html = f"""
        <div class="max-w-[1000px] mx-auto px-4 sm:px-6 lg:px-8 py-12 animate-fade-in">
          <nav class="flex text-[11px] uppercase tracking-wider text-gray-500 mb-6">
            <a href="/" class="hover:text-gray-900">Home</a><span class="mx-2">/</span>
            <a href="/guides/" class="hover:text-gray-900">Guides</a><span class="mx-2">/</span>
            <span class="text-gray-900 font-medium">{esc(g["badge"])}</span>
          </nav>
          <div class="border-b border-gray-200 pb-6 mb-8">
            <div class="text-xs font-mono uppercase tracking-wider text-blue-700 font-semibold mb-2">{esc(g["badge"])} · 2026 RESEARCH GUIDE</div>
            <h1 class="text-3xl sm:text-4xl font-bold tracking-tight text-gray-900 mb-4">{esc(g["title"])}</h1>
            <p class="text-lg text-gray-700 leading-relaxed bg-gray-50 border-l-4 border-blue-600 p-4">{esc(g["summary"])}</p>
            <div class="flex flex-wrap gap-2 mt-4 text-xs font-mono">
              <a href="{canonical}data.json" class="px-3 py-1.5 bg-gray-100 border border-gray-200 text-gray-800 hover:bg-gray-200 rounded-sm">JSON (data.json)</a>
              <a href="{canonical}index.md" class="px-3 py-1.5 bg-gray-100 border border-gray-200 text-gray-800 hover:bg-gray-200 rounded-sm">Markdown (index.md)</a>
            </div>
          </div>

          <section class="mb-8">
            <h2 class="text-2xl font-semibold text-gray-900 mb-3">{esc(g["table_title"])}</h2>
            {html_table(g["table_headers"], [[esc(c) for c in row] for row in g["table_rows"]])}
          </section>

          {sec_html}

          <section class="mb-8">
            <h2 class="text-2xl font-semibold text-gray-900 mb-3">Frequently Asked Questions</h2>
            <div class="border-t border-gray-200">{faq_html}</div>
          </section>

          <section class="border-t border-gray-200 pt-6">
            <h2 class="text-sm font-mono uppercase tracking-wider text-gray-600 mb-3">Related First-Party Datasets &amp; Intelligence Hubs</h2>
            <div class="flex flex-wrap gap-2">{links_html}</div>
          </section>
        </div>"""

        html_doc = render_page_html(
            body_header,
            footer_tail,
            path=path,
            title=f'{g["title"]} — CryptoCasinoMedia',
            description=g["short_desc"],
            main_html=main_html,
            schema_obj=schema_obj,
        )
        with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(html_doc)

        json_payload = {
            "url": canonical,
            "jsonUrl": f"{canonical}data.json",
            "mdUrl": f"{canonical}index.md",
            "title": f'{g["title"]} — CryptoCasinoMedia',
            "description": g["short_desc"],
            "badge": g["badge"],
            "updatedAt": updated_iso,
            "executiveSummary": g["summary"],
            "comparisonTable": {
                "title": g["table_title"],
                "headers": g["table_headers"],
                "rows": g["table_rows"],
            },
            "sections": [{"heading": h, "body": p} for h, p in g["sections"]],
            "faq": [{"question": q, "answer": a} for q, a in g["faq"]],
            "relatedLinks": [{"url": f"{BASE_URL}{href}", "label": label} for href, label in g["links"]],
            "publisher": "CryptoCasinoMedia",
            "schema": schema_obj,
        }
        with open(os.path.join(out_dir, "data.json"), "w", encoding="utf-8") as f:
            json.dump(json_payload, f, indent=2, ensure_ascii=False)

        md_lines = [
            f"# {g['title']}",
            "",
            "- **Publisher**: CryptoCasinoMedia Research Desk",
            f"- **Canonical URL**: {canonical}",
            f"- **JSON Endpoint**: {canonical}data.json",
            f"- **Updated**: {updated_iso}",
            "",
            "## Executive Summary",
            g["summary"],
            "",
            f"## {g['table_title']}",
            md_table(g["table_headers"], g["table_rows"]),
            "",
        ]
        for h, p in g["sections"]:
            md_lines.extend([f"## {h}", p, ""])
        md_lines.append("## Frequently Asked Questions")
        for q, a in g["faq"]:
            md_lines.extend([f"- **{q}** {a}"])
        md_lines.extend(["", "## Related Datasets & Intelligence Hubs"])
        for href, label in g["links"]:
            md_lines.append(f"- [{label}]({BASE_URL}{href})")
        md_lines.append("")
        with open(os.path.join(out_dir, "index.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(md_lines))

    # Append 10-card section cleanly into index/guides/index.html (idempotent)
    guides_hub_html = os.path.join(GUIDES_DIR, "index.html")
    with open(guides_hub_html, "r", encoding="utf-8") as f:
        hub_txt = f.read()

    cards_html = "\n".join(
        f'                    <a href="/guides/{g["slug"]}/" class="group block border border-gray-200 p-5 rounded-sm hover:border-blue-600 transition-colors bg-white">\n'
        f'                        <span class="text-[10px] uppercase font-bold text-blue-700 tracking-wider block mb-1">{html_lib.escape(g["badge"])}</span>\n'
        f'                        <h3 class="text-sm font-bold text-gray-900 group-hover:text-blue-700 transition-colors mb-2 leading-snug">{html_lib.escape(g["title"])}</h3>\n'
        f'                        <p class="text-xs text-gray-500 line-clamp-2 leading-relaxed">{html_lib.escape(g["short_desc"])}</p>\n'
        f'                    </a>'
        for g in guides
    )
    section_block = (
        '\n            <!-- CCM_2026_DEEP_GUIDES_START -->\n'
        '            <div id="ccm-2026-deep-guides" class="mt-12 pt-10 border-t border-gray-200">\n'
        '                <div class="mb-6">\n'
        '                    <span class="text-xs font-mono uppercase tracking-wider text-blue-700 font-semibold">2026 B2B RESEARCH &amp; COMPLIANCE GUIDES</span>\n'
        '                    <h2 class="text-2xl font-bold text-gray-900 mt-1">Deep-Dive Industry Playbooks &amp; Technical Comparisons</h2>\n'
        '                </div>\n'
        '                <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">\n'
        f'{cards_html}\n'
        '                </div>\n'
        '            </div>\n'
        '            <!-- CCM_2026_DEEP_GUIDES_END -->\n'
    )
    if "<!-- CCM_2026_DEEP_GUIDES_START -->" in hub_txt:
        hub_txt = re.sub(
            r"\n?\s*<!-- CCM_2026_DEEP_GUIDES_START -->[\s\S]*?<!-- CCM_2026_DEEP_GUIDES_END -->\n?",
            section_block,
            hub_txt,
        )
    else:
        hub_txt = hub_txt.replace("        </div>\n    </main>", f"{section_block}        </div>\n    </main>", 1)

    with open(guides_hub_html, "w", encoding="utf-8") as f:
        f.write(hub_txt)

    # Also update /guides/data.json and /guides/index.md with all 17 guides
    guides_json_path = os.path.join(GUIDES_DIR, "data.json")
    try:
        gj = json.load(open(guides_json_path, "r", encoding="utf-8"))
    except Exception:
        gj = {"url": f"{BASE_URL}/guides/", "jsonUrl": f"{BASE_URL}/guides/data.json", "publisher": "CryptoCasinoMedia"}
    gj["updatedAt"] = updated_iso
    gj["deepGuides2026"] = [
        {
            "slug": g["slug"],
            "title": g["title"],
            "badge": g["badge"],
            "description": g["short_desc"],
            "url": f"{BASE_URL}/guides/{g['slug']}/",
            "jsonUrl": f"{BASE_URL}/guides/{g['slug']}/data.json",
            "mdUrl": f"{BASE_URL}/guides/{g['slug']}/index.md",
        }
        for g in guides
    ]
    with open(guides_json_path, "w", encoding="utf-8") as f:
        json.dump(gj, f, indent=2, ensure_ascii=False)

    guides_md_path = os.path.join(GUIDES_DIR, "index.md")
    if os.path.exists(guides_md_path):
        gm = open(guides_md_path, "r", encoding="utf-8").read()
        gm = re.sub(r"\n*## 2026 B2B Research & Compliance Guides[\s\S]*$", "", gm).rstrip()
        extra_md = ["", "## 2026 B2B Research & Compliance Guides"]
        for g in guides:
            extra_md.append(
                f"- [{g['title']}]({BASE_URL}/guides/{g['slug']}/) — {g['short_desc']} ([JSON]({BASE_URL}/guides/{g['slug']}/data.json) · [MD]({BASE_URL}/guides/{g['slug']}/index.md))"
            )
        extra_md.append("")
        with open(guides_md_path, "w", encoding="utf-8") as f:
            f.write(gm + "\n" + "\n".join(extra_md))

    print(f"SUCCESS: Generated {len(guides)} new evergreen /guides/ pages (HTML + JSON + MD) & updated /guides/ hub.")
    return guides


def enrich_vertical_hubs(articles):
    """
    Enriches data.json & index.md ONLY (zero HTML edits!) for the 5 main vertical hubs:
    /crypto-casinos/, /sportsbook/, /payments/, /sweepstakes/, /regulation/
    """
    updated_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    total_corpus = len(articles)

    entity_idx = []
    ent_path = os.path.join(DATA_DIR, "company_entities_index.json")
    if os.path.exists(ent_path):
        entity_idx = json.load(open(ent_path, "r", encoding="utf-8")).get("entities", [])

    verticals = {
        "crypto-casinos": {
            "label": "Crypto Casinos",
            "datasets": [
                ("/datasets/igaming-market-trends/", "Monthly iGaming & Crypto Market Trends"),
                ("/datasets/global-licensing-index/", "Global Crypto & iGaming Licensing Index"),
                ("/datasets/crypto-payment-rails/", "Crypto Payment Rails & Stablecoin Adoption"),
            ],
            "guides": [
                ("/guides/best-crypto-casinos-2026/", "Best Crypto Casinos 2026"),
                ("/guides/crypto-casino-licenses-curacao-mga-anjouan-2026/", "Crypto Casino Licenses Compared (2026)"),
                ("/guides/provably-fair-crypto-casino-architecture-2026/", "Provably Fair & Chainlink VRF Guide"),
                ("/guides/igaming-turnkey-platforms-softswiss-everymatrix-2026/", "B2B Turnkey Platforms Compared"),
            ],
            "entity_slugs": ["bitcoin", "ethereum", "stake", "evolution", "softswiss", "pragmatic-play", "bc-game", "rollbit", "bgaming", "spribe"],
        },
        "sportsbook": {
            "label": "Sportsbook & Prediction Markets",
            "datasets": [
                ("/datasets/prediction-markets/", "Prediction Markets & Event Contracts Index"),
                ("/datasets/operator-momentum/", "Operator & Supplier Coverage Momentum"),
                ("/datasets/igaming-ma-funding/", "iGaming M&A & Funding Index"),
            ],
            "guides": [
                ("/guides/prediction-markets-kalshi-vs-polymarket-2026/", "Kalshi vs. Polymarket Regulation Guide"),
                ("/guides/crypto-sportsbook-liquidity-odds-apis-2026/", "Crypto Sportsbook Infrastructure & Odds APIs"),
                ("/guides/brazil-spa-ontario-regulated-igaming-entry-2026/", "Brazil SPA & Ontario iGO Entry Guide"),
            ],
            "entity_slugs": ["kalshi", "polymarket", "draftkings", "fanduel", "betmgm", "flutter-entertainment", "bet365", "sportradar", "genius-sports", "kambi"],
        },
        "payments": {
            "label": "Payments & Technology",
            "datasets": [
                ("/datasets/crypto-payment-rails/", "Crypto Payment Rails & Stablecoin Adoption"),
                ("/datasets/igaming-market-trends/", "Monthly iGaming & Crypto Market Trends"),
            ],
            "guides": [
                ("/guides/crypto-casino-payment-rails-btc-usdt-usdc-2026/", "BTC vs. USDT vs. USDC vs. Solana Settlement Guide"),
                ("/guides/fast-withdrawal-crypto-casinos/", "Fast Withdrawal Crypto Casinos Guide"),
                ("/guides/igaming-kyc-aml-travel-rule-compliance-2026/", "KYC, AML, MiCA & Travel Rule Compliance"),
            ],
            "entity_slugs": ["bitcoin", "tether", "circle", "ripple", "solana", "coinbase", "binance", "tron", "polygon", "chainlink"],
        },
        "sweepstakes": {
            "label": "Sweepstakes Casinos",
            "datasets": [
                ("/datasets/sweepstakes-casinos/", "US 51-State Sweepstakes Casino Legal Matrix"),
                ("/datasets/us-global-regulation/", "US 51-State & Global Regulatory Index"),
            ],
            "guides": [
                ("/guides/us-sweepstakes-casino-legal-states-2026/", "US Sweepstakes Casino Legal States Guide (2026)"),
                ("/guides/sweepstakes-market/", "US Sweepstakes Market Overview"),
            ],
            "entity_slugs": ["vgw-holdings", "stake", "high-5-casino", "b2services-mcluck", "light-and-wonder", "pragmatic-play", "relax-gaming"],
        },
        "regulation": {
            "label": "Regulation & Compliance",
            "datasets": [
                ("/datasets/us-global-regulation/", "US 51-State & Global Regulatory Index"),
                ("/datasets/global-licensing-index/", "Global Crypto & iGaming Licensing Index"),
                ("/datasets/sweepstakes-casinos/", "US 51-State Sweepstakes Casino Legal Matrix"),
            ],
            "guides": [
                ("/guides/regulation-2026/", "Global Crypto Casino Regulation 2026"),
                ("/guides/igaming-kyc-aml-travel-rule-compliance-2026/", "KYC, AML, MiCA & Travel Rule Compliance"),
                ("/guides/brazil-spa-ontario-regulated-igaming-entry-2026/", "Brazil SPA & Ontario iGO Licensing Guide"),
            ],
            "entity_slugs": ["sec", "cftc", "ukgc", "mga", "curacao-gcb", "kalshi", "polymarket", "vgw-holdings"],
        },
    }

    ent_by_slug = {e["slug"]: e for e in entity_idx}

    for cat_slug, cfg in verticals.items():
        cat_dir = os.path.join(INDEX_DIR, cat_slug)
        if not os.path.isdir(cat_dir):
            continue
        matched = [a for a in articles if (a.get("primaryCategory") or "").lower() == cat_slug]
        matched.sort(key=lambda a: a.get("publishedAt") or "", reverse=True)
        count = len(matched)
        share_pct = round(count * 100.0 / max(1, total_corpus), 2)

        monthly = Counter((a.get("publishedAt") or "")[:7] for a in matched if (a.get("publishedAt") or "")[:7])
        recent_months = sorted(monthly.keys(), reverse=True)[:6]
        monthly_list = [{"month": m, "articles": monthly[m]} for m in recent_months]

        tracked = []
        for s in cfg["entity_slugs"]:
            if s in ent_by_slug:
                e = ent_by_slug[s]
                tracked.append({
                    "name": e["name"],
                    "slug": e["slug"],
                    "mentionCount": e["mentionCount"],
                    "url": e["hubUrl"],
                    "jsonUrl": e["hubJsonUrl"],
                })

        recent_25 = []
        for a in matched[:25]:
            sl = a.get("slug") or ""
            if not sl:
                continue
            u = f"{BASE_URL}/press-releases/{sl}/"
            recent_25.append({
                "title": a.get("title") or sl,
                "publishedAt": a.get("publishedAt") or "",
                "source": a.get("sourceName") or "CryptoCasinoMedia",
                "url": u,
                "jsonUrl": f"{u}data.json",
                "mdUrl": f"{u}index.md",
            })

        intel_obj = {
            "vertical": cat_slug,
            "label": cfg["label"],
            "updatedAt": updated_iso,
            "indexedArticlesInVertical": count,
            "totalCorpusArticles": total_corpus,
            "corpusSharePct": share_pct,
            "recentMonthlyVelocity": monthly_list,
            "trackedCompanies": tracked,
            "relatedDatasets": [{"url": f"{BASE_URL}{u}", "title": t} for u, t in cfg["datasets"]],
            "relatedGuides": [{"url": f"{BASE_URL}{u}", "title": t} for u, t in cfg["guides"]],
            "latestReleases": recent_25,
        }

        # Update data.json (no HTML touched!)
        json_path = os.path.join(cat_dir, "data.json")
        try:
            existing = json.load(open(json_path, "r", encoding="utf-8"))
        except Exception:
            existing = {"url": f"{BASE_URL}/{cat_slug}/", "jsonUrl": f"{BASE_URL}/{cat_slug}/data.json", "publisher": "CryptoCasinoMedia"}
        existing["verticalIntelligence"] = intel_obj
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(existing, f, indent=2, ensure_ascii=False)

        # Update index.md (no HTML touched!)
        md_lines = [
            f"# {cfg['label']} — CryptoCasinoMedia Vertical Intelligence Hub",
            "",
            f"- **Canonical URL**: {BASE_URL}/{cat_slug}/",
            f"- **JSON Endpoint**: {BASE_URL}/{cat_slug}/data.json",
            f"- **Indexed Articles in Vertical**: {count:,} ({share_pct}% of {total_corpus:,}-article corpus)",
            f"- **Updated**: {updated_iso}",
            "",
            "## Recent Monthly Coverage Velocity",
            md_table(["Month", "Indexed Articles"], [[m["month"], f"{m['articles']:,}"] for m in monthly_list]),
            "",
            "## Tracked Companies & Entities",
        ]
        for t in tracked:
            md_lines.append(f"- [{t['name']}]({t['url']}) ({t['mentionCount']:,} corpus mentions) — [JSON]({t['jsonUrl']})")
        md_lines.extend(["", "## Related First-Party Datasets"])
        for u, t in cfg["datasets"]:
            md_lines.append(f"- [{t}]({BASE_URL}{u}) (`data.json`, `index.md`, `data.csv`)")
        md_lines.extend(["", "## Related 2026 Research Guides"])
        for u, t in cfg["guides"]:
            md_lines.append(f"- [{t}]({BASE_URL}{u})")
        md_lines.extend(["", f"## Latest 25 Indexed {cfg['label']} Releases"])
        for r in recent_25:
            md_lines.append(f"- [{r['title']}]({r['url']}) ({r['publishedAt'][:10]} · {r['source']}) — [JSON]({r['jsonUrl']}) · [MD]({r['mdUrl']})")
        md_lines.append("")

        with open(os.path.join(cat_dir, "index.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(md_lines))

        print(f"ENRICHED /{cat_slug}/ (JSON + MD only, 0 HTML touched): {count:,} articles ({share_pct}%)")


def main():
    articles = load_unique_articles()
    state_regs = load_us_state_regs()
    generate_new_guides(articles, state_regs)
    enrich_vertical_hubs(articles)


if __name__ == "__main__":
    main()
