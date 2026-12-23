#!/usr/bin/env python3
"""
growth_agent.py

Autonomous PR, Marketing & Sales Preparation Agent for CryptoCasinoMedia.
- Never sends unapproved spam emails automatically (protects Gmail/domain reputation).
- Automatically scans the latest high-intent B2B news & M&A/funding/partnership releases
  from the 68,316+ corpus to build a daily, ready-to-send outreach queue signed "Dan".
- Generates daily LinkedIn, X/Twitter, and Reddit/Community distribution drafts grounded
  in live CryptoCasinoMedia data (/trackers/, /compare/, /guides/, /mcp/).

Outputs (private repo files — NOT public HTML):
  - data/growth_queue.json
  - data/growth_brief.md
"""

import datetime
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
OUT_JSON = os.path.join(DATA_DIR, "growth_queue.json")
OUT_MD = os.path.join(DATA_DIR, "growth_brief.md")
BASE_URL = "https://cryptocasinomedia.com"

HIGH_INTENT_RE = re.compile(
    r"\b(launch(es|ed)?|partner(s|ship)?|integrat(es|ion)|acquir(es|ed)|raises? \$|"
    r"series [abc]|funding|licens(e|ed|ing)|expands? into|appoints?|names?|agreement)\b",
    re.I,
)
SKIP_SOURCES = {"DailyCoin", "CryptoPotato", "ZyCrypto", "CryptoSlate", "CDC Gaming", "SBC News", "CasinoBeats", "Focus Gaming News"}


def load_recent_articles(limit=400):
    seen = {}
    for fp in sorted(glob.glob(os.path.join(DATA_DIR, "articles_*.json"))):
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
            if slug and slug not in seen:
                seen[slug] = a
    arr = list(seen.values())
    arr.sort(key=lambda x: str(x.get("publishedAt") or ""), reverse=True)
    return arr[:limit], len(seen)


def extract_leads(recent_articles, max_leads=8):
    leads = []
    seen_companies = set()
    for a in recent_articles:
        title = str(a.get("title") or "").strip()
        if not title or not HIGH_INTENT_RE.search(title):
            continue
        company = str(a.get("company") or "").strip()
        if not company or company in SKIP_SOURCES or len(company) < 3 or len(company) > 55:
            # Try extracting company from title prefix before action verb
            m = re.match(r"^([A-Z][A-Za-z0-9.&'’ -]{2,38}?)\s+(?:launches|partners|integrates|acquires|raises|expands|announces|signs|secures|names|appoints)\b", title)
            if m:
                company = m.group(1).strip()
            else:
                continue
        ckey = company.lower()
        if ckey in seen_companies:
            continue
        seen_companies.add(ckey)

        pub = str(a.get("publishedAt") or "")[:10]
        slug = a.get("slug") or ""
        article_url = f"{BASE_URL}/press-releases/{slug}/"
        contact = str(a.get("contact") or "").strip()
        email_draft = (
            f"Subject: Featuring {company}'s latest news on CryptoCasinoMedia (HTML + JSON + MCP)\n\n"
            f"Hi {company} Team,\n\n"
            f"We recently indexed your announcement (\"{title}\") on CryptoCasinoMedia:\n"
            f"{article_url}\n\n"
            f"Every release on CryptoCasinoMedia is published in HTML, structured JSON, and Markdown "
            f"and exposed via our official MCP server (com.cryptocasinomedia/newsroom) so AI search "
            f"agents and B2B researchers can discover it directly.\n\n"
            f"If you have upcoming launches, partnerships, or licensing news, feel free to reply directly "
            f"with your release text and a 16:9 image — we currently accept complimentary B2B submissions.\n\n"
            f"Best regards,\n"
            f"Dan\n"
            f"CryptoCasinoMedia\n"
            f"{BASE_URL}"
        )
        leads.append({
            "company": company,
            "date": pub,
            "headline": title,
            "articleUrl": article_url,
            "category": str(a.get("primaryCategory") or "press-releases"),
            "contactHint": contact if "@" in contact else "Find PR/Marketing email on company site",
            "emailDraft": email_draft,
        })
        if len(leads) >= max_leads:
            break
    return leads


def build_social_drafts(total_corpus, recent_articles, today_date):
    top_cat = "iGaming & prediction markets"
    if recent_articles:
        headline_1 = str(recent_articles[0].get("title") or "")
        url_1 = f"{BASE_URL}/press-releases/{recent_articles[0].get('slug')}/"
    else:
        headline_1 = "2026 U.S. sweepstakes & prediction market shifts"
        url_1 = f"{BASE_URL}/trackers/"

    linkedin_post = (
        f"Tracking {total_corpus:,}+ B2B crypto casino, prediction market & iGaming releases in real time — "
        f"here's what stands out as of {today_date}:\n\n"
        f"1. Prediction markets (Kalshi / Polymarket) continue driving the heaviest regulatory & federal-vs-state news volume.\n"
        f"2. U.S. sweepstakes bans & AG enforcement actions are tracked live state-by-state: {BASE_URL}/trackers/us-sweepstakes-bans-2026/\n"
        f"3. Most legacy PR wires still reject gambling releases — we published a 2026 channel comparison (free + paid): "
        f"{BASE_URL}/guides/best-crypto-casino-press-release-distribution-2026/\n\n"
        f"Latest indexed development:\n→ {headline_1}\n{url_1}\n\n"
        f"All datasets are open in HTML, JSON, Markdown & via our free official MCP server: {BASE_URL}/mcp/\n\n"
        f"#iGaming #PredictionMarkets #CryptoPayments #RegTech #B2B"
    )

    x_thread = [
        f"1/ We just synced {total_corpus:,}+ B2B crypto casino, prediction market, stablecoin & iGaming releases into our live tracker & MCP server.\n\nKey 2026 hubs (free HTML + JSON + MD):",
        f"2/ → U.S. Sweepstakes Bans Tracker: {BASE_URL}/trackers/us-sweepstakes-bans-2026/\n→ Kalshi Legal Battles Tracker: {BASE_URL}/trackers/kalshi-prediction-markets-legal-tracker/\n→ 2026 PR Wire Comparison: {BASE_URL}/guides/best-crypto-casino-press-release-distribution-2026/",
        f"3/ AI devs & researchers can plug directly into our zero-auth MCP server (`com.cryptocasinomedia/newsroom` v1.3.0):\n{BASE_URL}/mcp/\n\nLatest wire: {headline_1}",
    ]

    reddit_post = {
        "suggestedSubreddits": ["r/PredictionMarkets", "r/iGaming", "r/CryptoCurrency"],
        "title": "2026 Comparison: Which PR Wires Actually Accept Crypto Casino & iGaming Releases (Without Getting Rejected)",
        "body": (
            f"Compiled a quick 2026 reference table comparing legacy wires vs gambling-friendly options "
            f"(openPR, PR.com, CryptoPRWire, PlayNewswire, Chainwire, direct trade press, and CryptoCasinoMedia).\n\n"
            f"Key takeaway: PR Newswire / Business Wire / EIN frequently filter out remote gambling terms post-checkout. "
            f"Full side-by-side table (also available as JSON/MD): {BASE_URL}/guides/best-crypto-casino-press-release-distribution-2026/"
        ),
    }

    return {
        "linkedinPost": linkedin_post,
        "xThread": x_thread,
        "redditPost": reddit_post,
    }


def main():
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    today_iso = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    today_date = now_utc.strftime("%Y-%m-%d")

    recent_articles, total_corpus = load_recent_articles(limit=400)
    leads = extract_leads(recent_articles, max_leads=8)
    social = build_social_drafts(total_corpus, recent_articles, today_date)

    queue = {
        "generatedAt": today_iso,
        "totalCorpusArticles": total_corpus,
        "senderName": "Dan",
        "leadCount": len(leads),
        "outreachLeads": leads,
        "socialDrafts": social,
        "safetyNote": "Draft-only autonomous queue. Review before sending to protect email sender reputation.",
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(queue, f, indent=2, ensure_ascii=False)

    md = [
        f"# Daily Growth, PR & Sales Queue ({today_date})",
        "",
        f"- **Generated At**: {today_iso}",
        f"- **Corpus Size**: {total_corpus:,} unique articles",
        f"- **Ready-to-Send Leads**: {len(leads)}",
        "- **Signature**: `Dan`",
        "",
        "## 1. Ready-to-Paste LinkedIn Post",
        "```text",
        social["linkedinPost"],
        "```",
        "",
        "## 2. Ready-to-Paste X / Twitter Thread",
        *[f"**Tweet {i+1}:**\n```text\n{t}\n```\n" for i, t in enumerate(social["xThread"])],
        "## 3. Ready-to-Paste Reddit Post",
        f"- **Subreddits**: {', '.join(social['redditPost']['suggestedSubreddits'])}",
        f"- **Title**: {social['redditPost']['title']}",
        "```text",
        social["redditPost"]["body"],
        "```",
        "",
        f"## 4. High-Intent B2B Outreach Leads ({len(leads)})",
        "",
    ]
    for i, lead in enumerate(leads, 1):
        md.extend([
            f"### {i}. {lead['company']} ({lead['date']} · {lead['category']})",
            f"- **News**: [{lead['headline']}]({lead['articleUrl']})",
            f"- **Contact Hint**: {lead['contactHint']}",
            "```text",
            lead["emailDraft"],
            "```",
            "",
        ])

    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(md))

    print(f"SUCCESS: Growth Agent generated {len(leads)} B2B outreach drafts + LinkedIn/X/Reddit posts -> {OUT_MD}")


if __name__ == "__main__":
    main()
