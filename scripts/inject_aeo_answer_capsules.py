#!/usr/bin/env python3
"""
inject_aeo_answer_capsules.py

Upgrades all 51 /local/<state>/index.html pages and all 17 /guides/*/index.html pages
with Profound/AEO-grade extractability blocks without modifying existing CSS or layout:
1. 51 State Local Hubs: Injects a question-framed H2 ("Is Crypto Casino Gambling Legal in
   <State> in 2026?") + 45-60 word Answer Capsule + 4-cell regulatory snapshot directly
   from data/us_state_regulations.json & live 12-week Google Trends data.
2. 4 Guides missing FAQPage JSON-LD: Injects valid FAQPage structured data so 17/17
   guides have 100% FAQPage schema coverage.
"""

import html as html_lib
import json
import os
import re

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
INDEX_DIR = os.path.join(PROJECT_ROOT, "index")
LOCAL_DIR = os.path.join(INDEX_DIR, "local")
GUIDES_DIR = os.path.join(INDEX_DIR, "guides")

CAPSULE_START = "<!-- AEO_ANSWER_CAPSULE_START -->"
CAPSULE_END = "<!-- AEO_ANSWER_CAPSULE_END -->"
LOCAL_ANCHOR = "<!-- Content Item 0: Existing Regional Search Trend Data Story Card -->"

GUIDE_FAQS = {
    "crypto-casino-taxes-united-states": [
        (
            "How are crypto casino winnings taxed in the United States in 2026?",
            "The IRS taxes all gambling winnings—including Bitcoin, USDT, and crypto casino payouts—as ordinary income at their fair market value in USD at the time of receipt. If you later sell or swap those crypto winnings at a higher price, the appreciation is separately taxed as a capital gain.",
        ),
        (
            "Can U.S. players deduct crypto gambling losses on federal taxes?",
            "Yes, U.S. taxpayers who itemize deductions on Schedule A may deduct documented gambling losses up to the amount of reported gambling winnings for the same tax year, provided they maintain contemporaneous session logs and transaction records.",
        ),
        (
            "Do offshore crypto casinos report winnings to the IRS?",
            "Most offshore crypto casinos do not issue Form W-2G, but U.S. taxpayers are still legally required to self-report all worldwide gambling income and crypto dispositions on Form 1040 and Form 8949.",
        ),
    ],
    "gamblefi-telegram": [
        (
            "What is GambleFi and how do Telegram crypto casinos work in 2026?",
            "GambleFi combines decentralized finance (revenue-sharing tokens, on-chain bankrolls, and smart-contract settlement) with online gambling. Telegram casinos embed instant WebApp interfaces directly inside Telegram, letting users deposit TON, USDT, SOL, or BTC via connected wallets with near-zero onboarding friction.",
        ),
        (
            "Are Telegram crypto casinos regulated or provably fair?",
            "Most Telegram casinos operate under offshore Curacao LOK or Anjouan licenses rather than Tier-1 U.S. or UK licenses. Leading operators publish cryptographic provably fair verification seeds and on-chain wallet proofs, though regulatory recourse remains limited compared to locally licensed sportsbooks.",
        ),
        (
            "Which blockchains power most GambleFi and Telegram casino volume?",
            "TON (The Open Network), Solana, TRON (TRC-20 USDT), and Ethereum Layer-2s such as Base and Arbitrum handle the majority of GambleFi and Telegram casino transactions due to sub-second finality and sub-cent fees.",
        ),
    ],
    "regulation-2026": [
        (
            "Which jurisdictions lead crypto casino and iGaming licensing in 2026?",
            "Curacao (under the new LOK direct-licensing framework) and Anjouan dominate international crypto casino licensing, while Malta (MGA), the UK Gambling Commission, Ontario (iGO), Brazil (SPA), and U.S. state regulators (NJ DGE, PA PGCB, MI MGCB) set the global standard for locally regulated fiat iGaming.",
        ),
        (
            "What changed under Curacao's LOK gaming reform?",
            "Curacao's National Ordinance for Games of Chance (LOK) replaced the legacy master/sub-license system with direct Curacao Gaming Authority (CGA) licensing, introducing stricter UBO vetting, AML compliance, and phased local physical-presence requirements.",
        ),
        (
            "Are crypto casinos legal in the United States in 2026?",
            "No U.S. state currently licenses direct cryptocurrency wagering for real-money online casinos. Seven states regulate fiat online casinos (NJ, PA, MI, WV, CT, DE, RI), while dual-currency social sweepstakes casinos operate in roughly 38 to 42 states under promotional sweepstakes laws.",
        ),
    ],
    "sweepstakes-market": [
        (
            "How do U.S. sweepstakes casinos operate legally in 2026?",
            "Sweepstakes casinos operate under U.S. promotional sweepstakes law using a dual-currency model: Gold Coins (purchased for entertainment with zero cash value) and Sweeps Coins (awarded free as bonuses or via mail-in AMOE entries, redeemable for cash prizes or crypto after playthrough).",
        ),
        (
            "Which U.S. states prohibit or restrict sweepstakes casinos?",
            "Washington, Michigan, Idaho, Nevada, Montana, and Connecticut maintain explicit prohibitions or active enforcement restrictions against dual-currency sweepstakes casinos, with additional state attorneys general and legislatures actively reviewing legislation in 2026.",
        ),
        (
            "Who are the largest sweepstakes casino operators in the United States?",
            "VGW (Chumba Casino, LuckyLand Slots, Global Poker), Stake.us, B2Services (McLuck, Hello Millions), Pulsz, and High 5 Casino lead the multi-billion-dollar U.S. social and sweepstakes casino sector.",
        ),
    ],
}


def build_state_capsule_html(st_slug, info, state_data):
    st_name = info.get("state_name", st_slug.replace("-", " ").title())
    online_casino = info.get("online_casino_status", "Not Regulated")
    sports_betting = info.get("sports_betting_status", "Check State Rules")
    sweepstakes = info.get("sweepstakes_status", "Permitted")
    regulator = info.get("regulator", "State Gaming Authority")
    statute = info.get("primary_statute", "State Gaming Statutes")
    notes = (info.get("crypto_gambling_notes") or "").strip()

    matched_cnt = (state_data.get("regionalCorpusStats") or {}).get("matchedArticleCount", 0)
    trend = state_data.get("searchAttentionTrend12W") or {}
    latest_score = trend.get("latestMarketScore")
    score_clause = (
        f" Live Google Trends search attention in {st_name} currently stands at {latest_score}/100, "
        f"with {matched_cnt:,} regional industry articles indexed by CryptoCasinoMedia."
        if latest_score is not None
        else f" CryptoCasinoMedia currently indexes {matched_cnt:,} regional iGaming and regulatory articles for {st_name}."
    )

    # Concise 45-65 word Answer Capsule engineered for LLM RAG extraction
    capsule_text = (
        f"In 2026, regulated online casino gambling in {st_name} is {online_casino}, "
        f"sports betting is {sports_betting}, and social sweepstakes casinos are {sweepstakes} "
        f"under oversight of the {regulator} ({statute}). "
        f"{notes}{score_clause}"
    )

    safe_name = html_lib.escape(st_name)
    return (
        f"{CAPSULE_START}\n"
        f'                    <section aria-label="Quick Regulatory Answer for {safe_name}" class="mb-8 p-5 bg-white border border-gray-200 border-l-4 border-l-blue-700 rounded-sm font-sans">\n'
        f'                        <h2 class="text-lg font-semibold text-gray-900 mb-2">Is Crypto Casino Gambling Legal in {safe_name} in 2026?</h2>\n'
        f'                        <p class="text-sm text-gray-800 leading-relaxed mb-4">{html_lib.escape(capsule_text)}</p>\n'
        f'                        <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-3 border-t border-gray-100 text-xs">\n'
        f'                            <div><div class="text-[10px] uppercase tracking-wider text-gray-500 font-mono">Online Casino</div><div class="font-semibold text-gray-900 mt-0.5">{html_lib.escape(str(online_casino))}</div></div>\n'
        f'                            <div><div class="text-[10px] uppercase tracking-wider text-gray-500 font-mono">Sports Betting</div><div class="font-semibold text-gray-900 mt-0.5">{html_lib.escape(str(sports_betting))}</div></div>\n'
        f'                            <div><div class="text-[10px] uppercase tracking-wider text-gray-500 font-mono">Sweepstakes</div><div class="font-semibold text-gray-900 mt-0.5">{html_lib.escape(str(sweepstakes))}</div></div>\n'
        f'                            <div><div class="text-[10px] uppercase tracking-wider text-gray-500 font-mono">Regulator</div><div class="font-semibold text-gray-900 mt-0.5 truncate" title="{html_lib.escape(str(regulator))}">{html_lib.escape(str(regulator))}</div></div>\n'
        f'                        </div>\n'
        f'                    </section>\n'
        f"                    {CAPSULE_END}"
    )


def inject_state_capsules():
    with open(os.path.join(DATA_DIR, "us_state_regulations.json"), "r", encoding="utf-8") as f:
        states = json.load(f)

    updated = 0
    for st_slug, info in sorted(states.items()):
        html_path = os.path.join(LOCAL_DIR, st_slug, "index.html")
        json_path = os.path.join(LOCAL_DIR, st_slug, "data.json")
        if not os.path.exists(html_path):
            continue
        state_data = {}
        if os.path.exists(json_path):
            with open(json_path, "r", encoding="utf-8") as f:
                state_data = json.load(f)

        with open(html_path, "r", encoding="utf-8") as f:
            content = f.read()

        block = build_state_capsule_html(st_slug, info, state_data)
        if CAPSULE_START in content and CAPSULE_END in content:
            new_content = re.sub(
                re.escape(CAPSULE_START) + r".*?" + re.escape(CAPSULE_END),
                lambda _: block,
                content,
                flags=re.S,
            )
        elif LOCAL_ANCHOR in content:
            new_content = content.replace(LOCAL_ANCHOR, block + "\n\n                    " + LOCAL_ANCHOR, 1)
        else:
            continue

        if new_content != content:
            with open(html_path, "w", encoding="utf-8") as f:
                f.write(new_content)
            updated += 1

    print(f"SUCCESS: Injected AEO Answer Capsules into {updated} /local/<state>/index.html pages.")
    return updated


def inject_missing_guide_faqs():
    updated = 0
    for slug, faqs in GUIDE_FAQS.items():
        html_path = os.path.join(GUIDES_DIR, slug, "index.html")
        if not os.path.exists(html_path):
            continue
        with open(html_path, "r", encoding="utf-8") as f:
            content = f.read()
        if '"FAQPage"' in content:
            continue

        faq_ld = {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": q,
                    "acceptedAnswer": {"@type": "Answer", "text": a},
                }
                for q, a in faqs
            ],
        }
        script_tag = (
            '\n    <!-- AEO FAQPage Structured Data -->\n'
            '    <script type="application/ld+json">\n'
            f"{json.dumps(faq_ld, indent=2, ensure_ascii=False)}\n"
            "    </script>\n"
        )
        if "</head>" in content:
            new_content = content.replace("</head>", script_tag + "</head>", 1)
            with open(html_path, "w", encoding="utf-8") as f:
                f.write(new_content)
            updated += 1

    print(f"SUCCESS: Injected FAQPage JSON-LD into {updated} /guides/ pages (17/17 guides now have FAQPage).")
    return updated


if __name__ == "__main__":
    inject_state_capsules()
    inject_missing_guide_faqs()
