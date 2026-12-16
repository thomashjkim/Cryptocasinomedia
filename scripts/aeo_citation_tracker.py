#!/usr/bin/env python3
"""
aeo_citation_tracker.py  ("Mini Profound")

Measures real-world AI Answer Engine citation share for cryptocasinomedia.com
across 30 high-intent crypto casino, iGaming, prediction market, sweepstakes,
and regulatory prompts.

Multi-Engine Support:
  1. Google Gemini (gemini-2.5-flash + Google Search Grounding) -> uses GEMINI_API_KEY
  2. Perplexity (sonar)                                         -> uses PERPLEXITY_API_KEY (optional)
  3. OpenAI Web Search (gpt-4o-mini-search-preview)             -> uses OPENAI_API_KEY (optional)

Outputs:
  - data/aeo_citation_report.json (machine-readable history + per-prompt citations)
  - data/aeo_citation_report.md   (human-readable executive AEO scorecard)
"""

import collections
from datetime import datetime, timezone
import json
import os
import re
import sys
import time
from urllib.parse import urlparse
import requests

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
REPORT_JSON = os.path.join(DATA_DIR, "aeo_citation_report.json")
REPORT_MD = os.path.join(DATA_DIR, "aeo_citation_report.md")
TARGET_DOMAIN = "cryptocasinomedia.com"

PROMPT_LIBRARY = [
    # Brand & Media Discovery
    ("brand", "What is CryptoCasinoMedia and what datasets or APIs does it provide?"),
    ("brand", "Best B2B news wire and press release distribution sites for crypto casinos in 2026"),
    ("brand", "Where can AI agents get structured JSON or MCP data for iGaming and crypto casino news?"),
    # Prediction Markets
    ("prediction_markets", "Kalshi vs Polymarket 2026: differences in regulation, settlement, and U.S. legality"),
    ("prediction_markets", "Are prediction markets like Kalshi legal for sports contracts in U.S. states in 2026?"),
    ("prediction_markets", "Prediction markets vs traditional U.S. sportsbooks in 2026"),
    # Crypto Casino Operators & Comparisons
    ("comparisons", "Stake vs Rollbit 2026: which crypto casino is larger and how do features compare?"),
    ("comparisons", "Stake vs BC.Game 2026: crypto support, bonuses, and sportsbook comparison"),
    ("comparisons", "DraftKings vs FanDuel 2026 U.S. sportsbook and iGaming market share"),
    ("comparisons", "BetMGM vs Caesars Entertainment U.S. online casino comparison 2026"),
    ("comparisons", "SOFTSWISS vs EveryMatrix for launching an online crypto casino in 2026"),
    ("comparisons", "Evolution vs Pragmatic Play B2B live casino and slot market comparison 2026"),
    ("comparisons", "Sportradar vs Genius Sports official sports betting data rights 2026"),
    # Crypto Payments & Rails
    ("payments", "USDT vs USDC for crypto casino and iGaming payments in 2026"),
    ("payments", "Bitcoin vs Solana for fast crypto casino withdrawals and settlement fees 2026"),
    ("payments", "What percentage of crypto casino deposits use stablecoins like USDT and USDC in 2026?"),
    ("payments", "Ethereum Layer 2 vs Solana for Web3 gaming and GambleFi applications 2026"),
    # Global Licensing & Regulation
    ("licensing", "Curacao LOK vs Anjouan gaming license 2026: cost, timeline, and crypto rules"),
    ("licensing", "Curacao LOK vs Malta Gaming Authority MGA license for crypto casinos 2026"),
    ("licensing", "What changed under Curacao LOK gaming license regulations in 2026?"),
    ("licensing", "Brazil SPA and Ontario iGO regulated iGaming market entry requirements 2026"),
    # U.S. State Local Legality & Taxes
    ("us_local", "Is crypto casino gambling legal in New York in 2026?"),
    ("us_local", "Is crypto casino gambling legal in California in 2026?"),
    ("us_local", "Is crypto casino gambling legal in Texas in 2026?"),
    ("us_local", "Is crypto casino gambling legal in New Jersey in 2026?"),
    ("us_local", "How are crypto casino winnings taxed in the United States in 2026?"),
    # Sweepstakes & DFS
    ("sweepstakes", "Which U.S. states allow or ban sweepstakes casinos in 2026?"),
    ("sweepstakes", "U.S. sweepstakes casinos vs real-money crypto casinos 2026"),
    ("sweepstakes", "VGW Chumba Casino vs McLuck sweepstakes casino comparison 2026"),
    ("sweepstakes", "PrizePicks vs Underdog daily fantasy pick'em comparison 2026"),
]


def extract_domain(url):
    try:
        host = urlparse(url).netloc.lower()
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return ""


def resolve_gemini_model(api_key):
    """Auto-select the newest working Gemini Flash model with Google Search grounding."""
    override = os.environ.get("GEMINI_MODEL", "").strip()
    if override:
        return override
    candidates = [
        "gemini-3.5-flash",
        "gemini-3.0-flash",
        "gemini-flash-latest",
        "gemini-2.5-flash",
        "gemini-2.0-flash",
    ]
    try:
        r = requests.get(
            "https://generativelanguage.googleapis.com/v1beta/models",
            headers={"x-goog-api-key": api_key},
            timeout=15,
        )
        if r.status_code == 200:
            avail = [
                m.get("name", "").replace("models/", "")
                for m in r.json().get("models", [])
                if "generateContent" in (m.get("supportedGenerationMethods") or [])
                and "flash" in m.get("name", "")
                and "lite" not in m.get("name", "")
                and "tts" not in m.get("name", "")
                and "image" not in m.get("name", "")
                and "audio" not in m.get("name", "")
            ]
            for m in sorted(avail, reverse=True):
                if m not in candidates:
                    candidates.append(m)
    except Exception:
        pass

    for model in candidates:
        try:
            probe = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                json={
                    "contents": [{"parts": [{"text": "Reply OK"}]}],
                    "tools": [{"google_search": {}}],
                    "generationConfig": {"maxOutputTokens": 16},
                },
                timeout=20,
            )
            if probe.status_code == 200:
                return model
        except Exception:
            continue
    return "gemini-flash-latest"


_CACHED_GEMINI_MODEL = None


def query_gemini_grounded(prompt, api_key):
    global _CACHED_GEMINI_MODEL
    if not _CACHED_GEMINI_MODEL:
        _CACHED_GEMINI_MODEL = resolve_gemini_model(api_key)
        print(f"  Using Gemini model: {_CACHED_GEMINI_MODEL}")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{_CACHED_GEMINI_MODEL}:generateContent"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "tools": [{"google_search": {}}],
        "generationConfig": {"temperature": 0.1, "maxOutputTokens": 600},
    }
    r = requests.post(
        url,
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json=payload,
        timeout=45,
    )
    r.raise_for_status()
    data = r.json()
    cand = (data.get("candidates") or [{}])[0]
    parts = (cand.get("content") or {}).get("parts") or []
    answer_text = "\n".join(p.get("text", "") for p in parts if p.get("text"))
    gm = cand.get("groundingMetadata") or {}
    chunks = gm.get("groundingChunks") or []
    cited_urls = []
    cited_domains = []
    for ch in chunks:
        web = ch.get("web") or {}
        u = web.get("uri") or ""
        t = (web.get("title") or "").lower()
        if u:
            cited_urls.append(u)
            dom = extract_domain(u)
            # Gemini grounding redirect URLs often put the real domain in title
            if "vertexaisearch.cloud.google.com" in dom and "." in t and " " not in t:
                dom = t[4:] if t.startswith("www.") else t
            if dom:
                cited_domains.append(dom)
    mentioned = TARGET_DOMAIN in answer_text.lower() or "cryptocasinomedia" in answer_text.lower()
    cited = any(TARGET_DOMAIN in d or TARGET_DOMAIN in u.lower() for d, u in zip(cited_domains, cited_urls))
    return {
        "engine": "gemini_search_grounding",
        "cited": cited,
        "mentioned": mentioned,
        "citedDomains": sorted(set(cited_domains)),
        "citedUrls": cited_urls[:10],
        "snippet": answer_text[:280].replace("\n", " "),
    }


def query_perplexity(prompt, api_key):
    r = requests.post(
        "https://api.perplexity.ai/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": "sonar",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
        },
        timeout=45,
    )
    r.raise_for_status()
    data = r.json()
    answer_text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    cited_urls = data.get("citations") or []
    cited_domains = [extract_domain(u) for u in cited_urls if extract_domain(u)]
    mentioned = TARGET_DOMAIN in answer_text.lower() or "cryptocasinomedia" in answer_text.lower()
    cited = any(TARGET_DOMAIN in u.lower() for u in cited_urls)
    return {
        "engine": "perplexity_sonar",
        "cited": cited,
        "mentioned": mentioned,
        "citedDomains": sorted(set(cited_domains)),
        "citedUrls": cited_urls[:10],
        "snippet": answer_text[:280].replace("\n", " "),
    }


def query_openai_search(prompt, api_key):
    r = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": "gpt-4o-mini-search-preview",
            "messages": [{"role": "user", "content": prompt}],
        },
        timeout=45,
    )
    r.raise_for_status()
    data = r.json()
    msg = (data.get("choices") or [{}])[0].get("message") or {}
    answer_text = msg.get("content") or ""
    ann = msg.get("annotations") or []
    cited_urls = []
    for a in ann:
        uc = a.get("url_citation") or {}
        if uc.get("url"):
            cited_urls.append(uc["url"])
    if not cited_urls:
        cited_urls = re.findall(r"https?://[^\s)\]>\"']+", answer_text)
    cited_domains = [extract_domain(u) for u in cited_urls if extract_domain(u)]
    mentioned = TARGET_DOMAIN in answer_text.lower() or "cryptocasinomedia" in answer_text.lower()
    cited = any(TARGET_DOMAIN in u.lower() for u in cited_urls)
    return {
        "engine": "openai_search",
        "cited": cited,
        "mentioned": mentioned,
        "citedDomains": sorted(set(cited_domains)),
        "citedUrls": cited_urls[:10],
        "snippet": answer_text[:280].replace("\n", " "),
    }


def main():
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    pplx_key = os.environ.get("PERPLEXITY_API_KEY", "").strip()
    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()

    engines = []
    if gemini_key:
        engines.append(("gemini", query_gemini_grounded, gemini_key))
    if pplx_key:
        engines.append(("perplexity", query_perplexity, pplx_key))
    if openai_key:
        engines.append(("openai", query_openai_search, openai_key))

    if not engines:
        print("ERROR: No AI API key found. Set GEMINI_API_KEY, PERPLEXITY_API_KEY, or OPENAI_API_KEY.")
        return 1

    print(f"Running Mini-Profound AEO Citation Tracker across {len(PROMPT_LIBRARY)} prompts x {len(engines)} engine(s): {[e[0] for e in engines]}")
    run_ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    results = []
    domain_counter = collections.Counter()
    cited_count = 0
    mentioned_count = 0
    total_checks = 0

    for idx, (cat, prompt) in enumerate(PROMPT_LIBRARY, 1):
        prompt_entry = {"index": idx, "category": cat, "prompt": prompt, "engines": []}
        for eng_name, fn, key in engines:
            try:
                res = fn(prompt, key)
                total_checks += 1
                if res["cited"]:
                    cited_count += 1
                if res["mentioned"]:
                    mentioned_count += 1
                for dom in res["citedDomains"]:
                    domain_counter[dom] += 1
                prompt_entry["engines"].append(res)
                status = "CITED" if res["cited"] else ("MENTIONED" if res["mentioned"] else "MISS")
                print(f"  [{idx:02d}/{len(PROMPT_LIBRARY)}] ({eng_name}) {status:9s} | {prompt[:62]}")
            except Exception as e:
                safe_err = re.sub(r"(key=|AIza)[A-Za-z0-9_\-]+", "REDACTED", str(e))
                prompt_entry["engines"].append({"engine": eng_name, "error": safe_err, "cited": False, "mentioned": False, "citedDomains": []})
                print(f"  [{idx:02d}/{len(PROMPT_LIBRARY)}] ({eng_name}) ERROR     | {safe_err}")
            time.sleep(0.8)
        results.append(prompt_entry)

    citation_rate = round((cited_count / total_checks) * 100, 1) if total_checks else 0.0
    mention_rate = round((mentioned_count / total_checks) * 100, 1) if total_checks else 0.0
    top_domains = [{"domain": d, "citations": c} for d, c in domain_counter.most_common(25)]
    missed_prompts = [
        {"category": r["category"], "prompt": r["prompt"], "topCited": (r["engines"][0].get("citedDomains") or [])[:4]}
        for r in results
        if not any(e.get("cited") for e in r["engines"])
    ]

    # Preserve historical trend points across weekly runs
    history = []
    if os.path.exists(REPORT_JSON):
        try:
            with open(REPORT_JSON, "r", encoding="utf-8") as f:
                prev = json.load(f)
            history = prev.get("history") or []
        except Exception:
            history = []
    history.append(
        {
            "timestamp": run_ts,
            "engines": [e[0] for e in engines],
            "totalChecks": total_checks,
            "citedCount": cited_count,
            "citationRatePct": citation_rate,
            "mentionRatePct": mention_rate,
        }
    )

    report = {
        "targetDomain": TARGET_DOMAIN,
        "generatedAt": run_ts,
        "enginesUsed": [e[0] for e in engines],
        "summary": {
            "totalPrompts": len(PROMPT_LIBRARY),
            "totalEngineChecks": total_checks,
            "citedCount": cited_count,
            "mentionedCount": mentioned_count,
            "citationRatePct": citation_rate,
            "mentionRatePct": mention_rate,
        },
        "topCitedDomains": top_domains,
        "missedPromptsCount": len(missed_prompts),
        "missedPrompts": missed_prompts,
        "history": history[-52:],
        "prompts": results,
    }
    with open(REPORT_JSON, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    # Render Markdown executive scorecard
    md_lines = [
        "# CryptoCasinoMedia AEO Citation Scorecard (Mini Profound)",
        "",
        f"- **Generated At**: {run_ts}",
        f"- **Engines**: {', '.join(e[0] for e in engines)}",
        f"- **Citation Rate**: **{citation_rate}%** ({cited_count}/{total_checks} checks)",
        f"- **Brand Mention Rate**: **{mention_rate}%** ({mentioned_count}/{total_checks} checks)",
        "",
        "## Top 15 Cited Domains (Share of Voice)",
        "| Rank | Domain | Citations |",
        "| --- | --- | ---: |",
    ]
    for i, item in enumerate(top_domains[:15], 1):
        mark = " **(US)**" if item["domain"] == TARGET_DOMAIN else ""
        md_lines.append(f"| {i} | `{item['domain']}`{mark} | {item['citations']} |")

    md_lines += [
        "",
        "## Prompt-by-Prompt Citation Matrix",
        "| # | Category | Prompt | Cited? | Mentioned? | Top Cited Domains |",
        "| ---: | --- | --- | :---: | :---: | --- |",
    ]
    for r in results:
        any_cited = "YES" if any(e.get("cited") for e in r["engines"]) else "no"
        any_ment = "YES" if any(e.get("mentioned") for e in r["engines"]) else "no"
        doms = ", ".join(sorted({d for e in r["engines"] for d in e.get("citedDomains", [])})[:4])
        md_lines.append(f"| {r['index']} | {r['category']} | {r['prompt']} | {any_cited} | {any_ment} | {doms} |")

    with open(REPORT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines) + "\n")

    print(f"\nSUCCESS: Citation Rate = {citation_rate}% ({cited_count}/{total_checks}), Mention Rate = {mention_rate}%")
    print(f"Saved: {REPORT_JSON} and {REPORT_MD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
