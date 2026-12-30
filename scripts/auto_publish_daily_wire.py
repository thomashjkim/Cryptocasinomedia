#!/usr/bin/env python3
"""
Fully Autonomous Daily Wire News Publisher for CryptoCasinoMedia
Executed daily via GitHub Actions at 9:00 AM Eastern Time (14:00 UTC).

Workflow:
1. Ingests genuine press releases from PR Newswire Gambling & Financial directories and feeds.
2. Extracts full body text, quotes, and metadata directly from the wire.
3. Downloads, optimizes, and verifies official wire photographs (mmx.prnewswire.com).
4. Appends to data/articles_master.json while strictly preserving PR-1 to PR-213 immutability.
5. Updates SHA-256 checksums, master CSV, and pre-renders static HTML pages.
6. Refreshes XML sitemaps, news-sitemap.xml, rss.xml, and llms.txt.
7. Passes verify_site.py pre-flight suite with 100% integrity.
"""

import os
import sys
import json
import csv
import ssl
import re
import time
import unicodedata
import html as html_lib
import datetime
import urllib.request
import xml.etree.ElementTree as ET
import hashlib
import subprocess
from PIL import Image
import io

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
MASTER_JSON_PATH = os.path.join(DATA_DIR, "articles_master.json")
CHECKSUM_PATH = os.path.join(DATA_DIR, "articles_checksum.json")
MASTER_CSV_PATH = os.path.join(DATA_DIR, "articles_master.csv")
IMAGES_DIR = os.path.join(PROJECT_ROOT, "index", "images")

sys.path.insert(0, os.path.join(PROJECT_ROOT, "scripts"))
from articles_db import compute_article_checksum, sync_template_articles, CSV_EXPORT_FIELDS

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

HEADERS = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}

PRIMARY_WIRE_DIRECTORIES = [
    'https://www.prnewswire.com/news-releases/travel-latest-news/gambling-casinos-list/',
    'https://www.prnewswire.com/news-releases/financial-services-latest-news/cryptocurrency-list/',
]

# Strict core-vertical keywords for NEW articles only (existing articles are never modified/deleted)
INDUSTRY_KEYWORDS = [
    'crypto', 'casino', 'betting', 'sportsbook', 'igaming', 'bitcoin',
    'stablecoin', 'lottery', 'poker', 'blockchain', 'gambling', 'sweepstakes',
    'prediction-market', 'kalshi', 'polymarket', 'wagering', 'slot',
    'wynn', 'mgm', 'caesars', 'scientific-games', 'draftkings', 'fanduel',
    'betmgm', 'coinbase', 'solana', 'ethereum', 'usdc', 'usdt', 'tether',
    'red-rock', 'softswiss', 'everymatrix', 'evolution', 'pragmatic',
    'light-and-wonder', 'boyd-gaming', 'churchill-downs', 'penn-entertainment',
    'fanatics', 'prizepicks', 'underdog', 'stake', 'acr-poker',
    # 1. Prediction Markets & Event Contracts
    'event-contract', 'event-contracts', 'prediction-markets', 'forecastex',
    'cftc', 'designated-contract-market', 'robinhood-event', 'nadex',
    # 2. Stablecoins, Payment Rails & Compliance
    'stablecoins', 'circle', 'mica', 'travel-rule', 'fatf', 'genius-act',
    'stable-act', 'chainalysis', 'trm-labs', 'elliptic', 'cross-border-settlement',
    'payment-rail', 'payment-rails', 'coinspaid', 'moonpay', 'fireblocks',
    # 3. AI, Security & Fraud/Integrity
    'geocomply', 'geofencing', 'deepfake', 'fraud-detection', 'bonus-abuse',
    'identity-verification', 'sumsub', 'provably-fair', 'ecogra', 'itech-labs',
    'bot-detection', 'kyc', 'aml', 'anti-money-laundering', 'biometric-kyc'
]

NON_ENGLISH_INDICATORS = [
    'rejoindra', 'wird-sich', 'nombra', 'nomme', 'ernennt', 'les-banques',
    'des-entreprises', 'unternehmens', 'noticias', 'comunicado', 'deutsche',
    'pressemitteilung', 'consejero-delegado', 'directeur-general', 'impulsa'
]

OFF_TOPIC_EXCLUSIONS = [
    'outer banks', 'vacation', 'villa', 'rental', 'housing', 'resort rental',
    'real estate', 'in-hellonation', 'days-on-market', 'longevity', 'shark tank',
    'credit-union', 'credit union', 'sba-lender', 'sba lender', 'mortgage',
    'guided-journal', 'publishing', 'podcast', 'hospital', 'medical',
    'class-action', 'dividend', 'retirement', 'wealth-management',
    'first-federal-bank', 'keybank', 'royal-bank-of-canada'
]

SLUG_STOP_WORDS = {
    "a", "an", "the", "and", "or", "of", "for", "to", "in", "on", "at",
    "by", "as", "is", "it", "its", "with", "from", "into", "over", "than",
    "has", "have", "had", "was", "were", "be", "been", "being", "but",
    "not", "no", "this", "that", "these", "those", "due", "says", "said",
    "amid", "after", "before", "under", "more", "most", "will", "would",
    "could", "should", "can", "may", "while", "also", "through",
}

TRAILING_WEAK_WORDS = {
    "due", "amid", "after", "before", "under", "says", "said", "while",
    "through", "including", "featuring", "monitoring", "between", "among",
}

def slugify(text, max_len=55, max_words=6):
    # 1. Clean possessives before ASCII folding strips curly apostrophes (Billings’s -> billings)
    raw = str(text).lower()
    raw = re.sub(r"(?:'|\u2019|\u2018)s\b", "", raw)
    raw = re.sub(r"s(?:'|\u2019|\u2018)\b", "s", raw)
    # 2. Unicode -> ASCII folding (e.g. Québec -> Quebec)
    ascii_text = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode("ascii")
    clean = re.sub(r"[^\w\s-]", "", ascii_text)
    clean = re.sub(r"[\s_-]+", "-", clean).strip("-")
    words = [w for w in clean.split("-") if w]
    filtered = [w for w in words if w not in SLUG_STOP_WORDS]
    chosen = filtered if len(filtered) >= 3 else words

    year = datetime.datetime.now().strftime("%Y")
    has_year = bool(re.search(r"\b202[0-9]\b", " ".join(chosen[:max_words])))
    budget = max_len if has_year else max_len - len(year) - 1

    parts = []
    cur_len = 0
    for w in chosen:
        if len(parts) >= max_words:
            break
        add_len = len(w) + (1 if parts else 0)
        if parts and cur_len + add_len > budget:
            break
        parts.append(w)
        cur_len += add_len

    while len(parts) > 3 and parts[-1] in TRAILING_WEAK_WORDS:
        parts.pop()

    slug = "-".join(parts).strip("-")
    if not slug:
        slug = clean[:budget].strip("-")
    if not re.search(r"(^|-)202[0-9](-|$)", slug):
        slug = f"{slug}-{year}"
    return slug

def parse_prnewswire_article(url):
    """Fetches and parses a full PR Newswire article directly from its canonical URL."""
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, context=ctx, timeout=15) as resp:
            html = resp.read().decode('utf-8', errors='ignore')

        title_m = re.search(r'<meta property=\"og:title\" content=\"(.*?)\"', html)
        title = title_m.group(1).strip() if title_m else ""

        img_m = re.search(r'<meta property=\"og:image\" content=\"(.*?)\"', html)
        img_url = img_m.group(1).replace('&amp;', '&').strip() if img_m else ""

        desc_m = re.search(r'<meta property=\"og:description\" content=\"(.*?)\"', html)
        desc = desc_m.group(1).strip() if desc_m else ""
        desc = re.sub(r'^/PRNewswire/\s*--\s*', '', desc)

        # Clean editorial dateline (strip /PRNewswire/ syndicate stamp)
        dateline_m = re.search(r'([A-Z\s\.,]+,\s+[A-Za-z]+\.?\s+\d+,\s+\d{4})', html)
        raw_dl = dateline_m.group(1).strip() if dateline_m else f"NEW YORK, {datetime.datetime.now().strftime('%b. %d, %Y')}"
        dateline = re.sub(r'\s*/PRNewswire/\s*', '', raw_dl).strip(' —–-')

        # Paragraphs extraction (strip wire dateline prefix from lead paragraph)
        p_matches = re.findall(r'<p>(.*?)</p>', html, re.DOTALL)
        body = []
        for p in p_matches:
            clean = re.sub(r'<[^>]+>', '', p).strip()
            clean = re.sub(r'\s+', ' ', clean)
            clean = re.sub(r'^[A-Z][A-Za-z.\s,\'-]{1,42},?\s+[A-Za-z.]+\s+\d{1,2},?\s+\d{4}\s*/PRNewswire/\s*(?:--|—|–|-)?\s*', '', clean)
            if len(clean) > 60 and 'cookie' not in clean.lower() and 'rights reserved' not in clean.lower() and 'view original content' not in clean.lower() and 'source:' not in clean.lower()[:12]:
                body.append(clean)

        if not title or len(body) < 2:
            return None

        return {
            "title": title,
            "img_url": img_url,
            "excerpt": desc[:250],
            "lede": body[0],
            "body": body[:6],
            "dateline": dateline,
            "sourceUrl": url
        }
    except Exception as e:
        print(f"Error parsing article {url}: {e}")
        return None

def download_and_optimize_image(img_url, filename, max_width=1600):
    dest_path = os.path.join(IMAGES_DIR, filename)
    if os.path.exists(dest_path):
        return filename

    try:
        req = urllib.request.Request(img_url, headers=HEADERS)
        data = urllib.request.urlopen(req, context=ctx, timeout=15).read()
        im = Image.open(io.BytesIO(data))
        if im.mode != 'RGB':
            im = im.convert('RGB')
        if im.width > max_width:
            ratio = max_width / im.width
            im = im.resize((max_width, int(im.height * ratio)), Image.Resampling.LANCZOS)
        out_buf = io.BytesIO()
        im.save(out_buf, format='JPEG', quality=88, optimize=True)
        final_data = out_buf.getvalue()

        # Check for strict zero-duplicate image policy by SHA-256 hash
        h = hashlib.sha256(final_data).hexdigest()
        import glob
        for existing_file in glob.glob(os.path.join(IMAGES_DIR, "*.jpg")):
            if os.path.basename(existing_file) != filename:
                with open(existing_file, "rb") as ef:
                    if hashlib.sha256(ef.read()).hexdigest() == h:
                        print(f"REJECTED: Image hash {h[:10]} duplicates existing asset {os.path.basename(existing_file)}!")
                        return None

        with open(dest_path, "wb") as f:
            f.write(final_data)
        print(f"Saved optimized image {filename} ({len(final_data)} bytes, sha256={h[:10]})")
        return filename
    except Exception as e:
        print(f"Warning: Failed downloading image from {img_url}: {e}")
        return None

def fetch_wire_candidates():
    """Scans PR Newswire gambling and financial directories for eligible releases."""
    candidates = []
    seen = set()
    base = "https://www.prnewswire.com"

    for directory in PRIMARY_WIRE_DIRECTORIES:
        try:
            req = urllib.request.Request(directory, headers=HEADERS)
            with urllib.request.urlopen(req, context=ctx, timeout=15) as r:
                html = r.read().decode('utf-8', errors='ignore')
                links = re.findall(r'/news-releases/[a-zA-Z0-9-]+\.html', html)
                for rel_path in links:
                    full_url = base + rel_path
                    if full_url in seen:
                        continue
                    seen.add(full_url)
                    # Check keywords in the slug
                    slug_lower = rel_path.lower()
                    if any(ne in slug_lower for ne in NON_ENGLISH_INDICATORS):
                        continue
                    if any(ex in slug_lower for ex in OFF_TOPIC_EXCLUSIONS):
                        continue
                    if any(k in slug_lower for k in INDUSTRY_KEYWORDS):
                        candidates.append(full_url)
        except Exception as e:
            print(f"Directory error {directory}: {e}")

    # Fallback to gambling/crypto-filtered RSS feed
    rss_feeds = [
        'https://www.prnewswire.com/rss/travel-latest-news/gambling-casinos-list.rss',
        'https://www.prnewswire.com/rss/financial-services-latest-news/cryptocurrency-list.rss',
    ]
    for feed in rss_feeds:
        try:
            req = urllib.request.Request(feed, headers=HEADERS)
            with urllib.request.urlopen(req, context=ctx, timeout=10) as r:
                root = ET.fromstring(r.read())
                for item in root.findall('.//item'):
                    link = item.find('link').text or ""
                    title = item.find('title').text or ""
                    if link in seen:
                        continue
                    if any(ne in title.lower() or ne in link.lower() for ne in NON_ENGLISH_INDICATORS):
                        continue
                    if any(ex in title.lower() or ex in link.lower() for ex in OFF_TOPIC_EXCLUSIONS):
                        continue
                    if any(k in title.lower() for k in INDUSTRY_KEYWORDS):
                        seen.add(link)
                        candidates.append(link)
        except Exception as e:
            print(f"Feed error {feed}: {e}")

    return candidates

def load_corpus_context_helpers():
    """Loads entity index and US state regulations to enrich new articles with first-party Information Gain."""
    entities = []
    states = {}
    ent_path = os.path.join(DATA_DIR, "company_entities_index.json")
    if os.path.exists(ent_path):
        try:
            with open(ent_path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            for e in raw.get("entities", []):
                entities.append((e, re.compile(e["pattern"], re.I)))
        except Exception:
            pass
    st_path = os.path.join(DATA_DIR, "us_state_regulations.json")
    if os.path.exists(st_path):
        try:
            with open(st_path, "r", encoding="utf-8") as f:
                states = json.load(f)
        except Exception:
            pass
    return entities, states


def rewrite_as_original_editorial(parsed, company, cat, entities_ctx, states_ctx, require_gemini=True):
    """
    Rewrites a raw press release into an original, non-syndicated CryptoCasinoMedia newsroom article
    with a 45-60 word Answer Capsule, original headline, unique B2B market analysis, and dynamic topics.
    Uses GEMINI_API_KEY when available; falls back to deterministic fact-enriched synthesis without boilerplate.
    """
    haystack = f"{parsed['title']} {' '.join(parsed['body'][:3])}"
    matched_ents = [e for e, rx in entities_ctx if rx.search(haystack)][:3]
    matched_states = [
        info for slug, info in states_ctx.items()
        if re.search(r"\b" + re.escape(info.get("state_name", "")) + r"\b", haystack, re.I)
    ][:2]
    figures = re.findall(r'(?:\$\d[\d,.]*(?:\s?(?:billion|million|thousand|[BMK]))?|\b\d+(?:\.\d+)?%)', haystack, re.I)
    uniq_figs = list(dict.fromkeys(f.strip() for f in figures))[:4]

    corpus_facts = []
    if matched_ents:
        corpus_facts.append(
            "Tracked entities in CryptoCasinoMedia 68,300+ article database: "
            + ", ".join(f"{e['name']} ({e.get('mentionCount', 0):,} indexed releases)" for e in matched_ents)
        )
    if matched_states:
        st = matched_states[0]
        corpus_facts.append(
            f"{st['state_name']} 2026 regulatory baseline: Online Casino {st.get('online_casino_status')}, "
            f"Sports Betting {st.get('sports_betting_status')}, Sweepstakes {st.get('sweepstakes_status')} "
            f"(Regulator: {st.get('regulator')})."
        )
    if uniq_figs:
        corpus_facts.append("Key numbers cited: " + ", ".join(uniq_figs))

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if api_key:
        try:
            import requests
            prompt = (
                "You are a senior B2B iGaming, prediction markets & crypto gambling journalist at CryptoCasinoMedia.\n"
                "Rewrite the source announcement below into a 100% original, in-depth editorial news & analysis article "
                "(target 550-800 words) so it clearly adds Information Gain over any syndicated press release.\n"
                "Strict rules:\n"
                "- Write a fresh, factual headline (under 95 chars) that answers what happened and why it matters.\n"
                "- Write an 'excerpt' (45-60 words) as a direct Answer Capsule containing who, what, key numbers, and market impact.\n"
                "- Write 6-8 completely original journalistic body paragraphs (no verbatim copying of PR hype, no '/PRNewswire/', no 'thrilled to announce').\n"
                "- Cover: (1) core announcement facts, (2) strategic/commercial significance, (3) competitive context for operators/B2B suppliers, "
                "(4) regulatory/compliance implications where relevant, and (5) what industry decision-makers should watch next.\n"
                "- Write a unique 3-4 sentence 'expertAnalysis' incorporating the first-party CryptoCasinoMedia database context provided below.\n"
                "- Provide 4-5 specific 'topics' tags accurately matching this article.\n"
                "- Never mention AI, LLMs, or automated writing. Never invent fake dollar figures or fake quotes.\n"
                "Return ONLY valid JSON with keys: title, excerpt, lede, body (array of strings), expertAnalysis, topics (array of strings).\n\n"
                f"Category: {cat}\n"
                f"Company: {company}\n"
                f"First-Party Corpus Context: {' | '.join(corpus_facts) or 'Global iGaming, prediction market, stablecoin & crypto market coverage'}\n"
                f"Source Headline: {parsed['title']}\n"
                f"Source Facts:\n" + "\n".join(parsed["body"][:8])
            )
            url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent"
            resp = None
            for attempt in range(3):
                try:
                    resp = requests.post(
                        url,
                        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                        json={
                            "contents": [{"parts": [{"text": prompt}]}],
                            "generationConfig": {"temperature": 0.35, "responseMimeType": "application/json"},
                        },
                        timeout=90,
                    )
                    if resp.status_code == 200:
                        break
                    if resp.status_code in (429, 500, 502, 503, 504):
                        wait_s = 5 * (attempt + 1)
                        print(f"  Gemini HTTP {resp.status_code}, retrying in {wait_s}s (attempt {attempt + 1}/3)...")
                        time.sleep(wait_s)
                        continue
                    break
                except Exception as retry_err:
                    if attempt < 2:
                        wait_s = 4 * (attempt + 1)
                        print(f"  Gemini {type(retry_err).__name__}, retrying in {wait_s}s (attempt {attempt + 1}/3)...")
                        time.sleep(wait_s)
                    else:
                        raise
            if resp is not None and resp.status_code == 200:
                text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                rewritten = json.loads(text)
                if rewritten.get("title") and isinstance(rewritten.get("body"), list) and len(rewritten["body"]) >= 4:
                    return {
                        "title": str(rewritten["title"]).strip(),
                        "excerpt": str(rewritten.get("excerpt") or parsed["excerpt"]).strip()[:320],
                        "lede": str(rewritten.get("lede") or rewritten["body"][0]).strip(),
                        "body": [str(p).strip() for p in rewritten["body"] if str(p).strip()],
                        "expertAnalysis": str(rewritten.get("expertAnalysis") or "").strip(),
                        "topics": [str(t).strip() for t in (rewritten.get("topics") or [])[:5] if str(t).strip()],
                    }
        except Exception as e:
            print(f"  Note: Editorial rewrite failed after retries ({type(e).__name__})")

    if require_gemini:
        print(f"  SKIPPING '{parsed['title'][:60]}': Gemini original rewrite required to avoid syndicated duplicate content.")
        return None

    # Unique, fact-driven fallback (zero copy-paste boilerplate)
    fig_clause = f" Key disclosed figures include {', '.join(uniq_figs)}." if uniq_figs else ""
    ent_clause = (
        f" In CryptoCasinoMedia's 68,300+ article database, {matched_ents[0]['name']} now accounts for "
        f"{matched_ents[0].get('mentionCount', 0):,} tracked industry announcements."
        if matched_ents
        else ""
    )
    st_clause = (
        f" Within {matched_states[0]['state_name']}, regulated online casino status remains "
        f"{matched_states[0].get('online_casino_status')} while sports betting is {matched_states[0].get('sports_betting_status')}."
        if matched_states
        else ""
    )
    unique_analysis = (
        f"{company}'s latest {cat.replace('-', ' ')} update adds concrete market momentum heading into 2026.{fig_clause}{ent_clause}{st_clause}"
    ).strip()

    dyn_topics = [cat.replace("-", " ").title()]
    for e in matched_ents[:2]:
        dyn_topics.append(e["name"])
    for st in matched_states[:1]:
        dyn_topics.append(st["state_name"])
    if len(dyn_topics) < 4:
        dyn_topics.extend(["iGaming", "Market Intelligence"])

    return {
        "title": parsed["title"],
        "excerpt": parsed["excerpt"],
        "lede": parsed["lede"],
        "body": parsed["body"],
        "expertAnalysis": unique_analysis,
        "topics": list(dict.fromkeys(dyn_topics))[:5],
    }


def fetch_wp_news_candidates(existing_source_urls, limit_per_feed=8):
    """Fetches fresh daily iGaming, regulation & crypto articles from WP REST feeds."""
    feeds = [
        ("CDC Gaming", "https://cdcgaming.com/wp-json/wp/v2/posts?per_page=" + str(limit_per_feed) + "&_embed=1"),
        ("CryptoPotato", "https://cryptopotato.com/wp-json/wp/v2/posts?per_page=" + str(limit_per_feed) + "&_embed=1"),
        ("ZyCrypto", "https://zycrypto.com/wp-json/wp/v2/posts?per_page=" + str(limit_per_feed) + "&_embed=1"),
    ]
    parsed_items = []
    for source_name, url in feeds:
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, context=ctx, timeout=15) as r:
                posts = json.loads(r.read().decode("utf-8", errors="ignore"))
            for p in posts:
                link = (p.get("link") or "").strip()
                if not link or link in existing_source_urls:
                    continue
                raw_title = html_lib.unescape(re.sub(r"<[^>]+>", "", (p.get("title") or {}).get("rendered") or "")).strip()
                if not raw_title:
                    continue
                t_low = raw_title.lower()
                if any(ex in t_low for ex in OFF_TOPIC_EXCLUSIONS):
                    continue
                raw_html = (p.get("content") or {}).get("rendered") or ""
                paras = []
                for pm in re.findall(r"<p[^>]*>(.*?)</p>", raw_html, re.DOTALL):
                    clean = html_lib.unescape(re.sub(r"<[^>]+>", "", pm))
                    clean = re.sub(r"\s+", " ", clean).strip()
                    if len(clean) > 60 and "cookie" not in clean.lower() and "rights reserved" not in clean.lower():
                        paras.append(clean)
                if len(paras) < 2:
                    continue
                img_url = ""
                emb = p.get("_embedded") or {}
                media = emb.get("wp:featuredmedia") or []
                if media and isinstance(media, list):
                    img_url = (media[0].get("source_url") or "").strip()
                if not img_url:
                    continue
                raw_exc = html_lib.unescape(re.sub(r"<[^>]+>", "", (p.get("excerpt") or {}).get("rendered") or "")).strip()
                raw_exc = re.sub(r"\s+", " ", raw_exc)
                parsed_items.append({
                    "title": raw_title,
                    "img_url": img_url,
                    "excerpt": (raw_exc or paras[0])[:250],
                    "lede": paras[0],
                    "body": paras[:6],
                    "dateline": f"NEW YORK, {datetime.datetime.now().strftime('%b. %d, %Y')}",
                    "sourceUrl": link,
                    "sourceName": source_name,
                })
        except Exception as e:
            print(f"WP feed error ({source_name}): {e}")
    return parsed_items


def run_daily_pipeline():
    print("=== STARTING FULLY AUTONOMOUS DAILY WIRE PUBLISHER ===")
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    today_str = now_utc.strftime("%Y-%m-%d")
    iso_now = now_utc.strftime("%Y-%m-%dT14:00:00Z")

    with open(MASTER_JSON_PATH, "r", encoding="utf-8") as f:
        master_articles = json.load(f)

    existing_slugs = {a.get("slug") for a in master_articles}
    existing_source_urls = {
        u for a in master_articles for u in (a.get("sourceUrl"), a.get("originalUrl")) if u
    }
    today_articles = [a for a in master_articles if a.get("publishedAt", "").startswith(today_str)]
    print(f"Current master count: {len(master_articles)}. Today ({today_str}) has {len(today_articles)} articles.")

    if len(today_articles) >= 4:
        print(f"Quota already satisfied for {today_str} ({len(today_articles)} articles). Performing verification & sync.")
    else:
        print(f"Harvesting breaking wire releases from PR Newswire directories...")
        candidate_urls = [u for u in fetch_wire_candidates() if u not in existing_source_urls]
        print(f"Found {len(candidate_urls)} NEW candidate URLs matching industry keywords.")

        staged_articles = []
        next_id_num = len(master_articles) + 1
        entities_ctx, states_ctx = load_corpus_context_helpers()

        parsed_queue = []
        for link in candidate_urls:
            parsed = parse_prnewswire_article(link)
            if parsed and parsed["img_url"]:
                parsed_queue.append(parsed)

        # Always append fresh WP industry feeds after PR Newswire candidates so if PRN items
        # are rejected (e.g. duplicate images), we still fulfill today's quota with fresh news.
        parsed_queue.extend(fetch_wp_news_candidates(existing_source_urls))

        for parsed in parsed_queue:
            if len(staged_articles) >= (4 - len(today_articles)):
                break

            # Determine primary category
            t_lower = parsed["title"].lower()
            if any(k in t_lower for k in ['payment', 'stablecoin', 'usdc', 'usdt', 'treasury', 'cashier', 'wallet']):
                cat = "payments"
            elif any(k in t_lower for k in ['regulation', 'cftc', 'sec', 'law', 'license', 'gaming commission', 'court', 'compliance']):
                cat = "regulation"
            elif any(k in t_lower for k in ['sweepstakes', 'social casino', 'chumba', 'mcluck', 'vgw']):
                cat = "sweepstakes"
            elif any(k in t_lower for k in ['sportsbook', 'betting', 'odds', 'poker', 'oss', 'prediction market', 'kalshi', 'polymarket']):
                cat = "sportsbook"
            else:
                cat = "crypto-casinos"

            company_match = re.search(r'([A-Z][A-Za-z0-9\s\.,&]+?)\s+(?:Announces|Launches|Reports|Unveils|Secures|Introduces|Partners|Crowns|Enters)', parsed["title"])
            company = company_match.group(1).strip() if company_match else "Industry Newsroom"

            editorial = rewrite_as_original_editorial(parsed, company, cat, entities_ctx, states_ctx, require_gemini=True)
            if not editorial:
                continue
            slug = slugify(editorial["title"])
            if slug in existing_slugs or any(a["slug"] == slug for a in staged_articles):
                continue

            img_filename = f"{slug}.jpg"
            saved_img = download_and_optimize_image(parsed["img_url"], img_filename)
            if not saved_img:
                continue

            art_obj = {
                "id": f"pr-{next_id_num}-{slug}",
                "slug": slug,
                "title": editorial["title"],
                "publishedAt": iso_now,
                "firstPublishedAt": iso_now,
                "modifiedAt": iso_now,
                "dateline": parsed["dateline"],
                "thumbnailUrl": f"https://cryptocasinomedia.com/images/{img_filename}",
                "imageUrl": f"https://cryptocasinomedia.com/images/{img_filename}",
                "sourceName": parsed.get("sourceName") or "CryptoCasinoMedia Newsroom",
                "sourceUrl": parsed["sourceUrl"],
                "originalUrl": parsed["sourceUrl"],
                "company": company,
                "primaryCategory": cat,
                "topics": editorial["topics"] or ["Crypto Casinos", "iGaming", "Market Intelligence"],
                "region": "Global",
                "contact": "press@cryptocasinomedia.com",
                "excerpt": editorial["excerpt"],
                "lede": editorial["lede"],
                "expertAnalysis": editorial["expertAnalysis"],
                "body": editorial["body"]
            }

            staged_articles.append(art_obj)
            existing_slugs.add(slug)
            next_id_num += 1
            print(f"  + Ingested & Assembled: '{art_obj['title']}' ({art_obj['slug']})")

        if staged_articles:
            print(f"Appending {len(staged_articles)} new authentic articles to master database...")
            updated_master = staged_articles + master_articles
            with open(MASTER_JSON_PATH, "w", encoding="utf-8") as f:
                json.dump(updated_master, f, indent=2, ensure_ascii=False)

            with open(CHECKSUM_PATH, "r", encoding="utf-8") as f:
                checksums = json.load(f)
            for a in staged_articles:
                checksums[a["slug"]] = compute_article_checksum(a)
            with open(CHECKSUM_PATH, "w", encoding="utf-8") as f:
                json.dump(checksums, f, indent=2)

            with open(MASTER_CSV_PATH, "w", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(CSV_EXPORT_FIELDS)
                for a in updated_master:
                    writer.writerow([
                        a.get("id"),
                        a.get("slug"),
                        a.get("title"),
                        a.get("publishedAt"),
                        a.get("primaryCategory"),
                        a.get("company"),
                        a.get("region"),
                        a.get("sourceName"),
                        a.get("sourceUrl")
                    ])

            sync_template_articles(updated_master)
            print(f"Master database updated successfully: Total articles is now {len(updated_master)}.")
        elif len(today_articles) == 0:
            raise RuntimeError(f"CRITICAL: 0 articles published for {today_str} across PR Newswire and WP fallback feeds!")

    # Always re-render static HTML, update sitemaps, and verify
    print("--- Pre-rendering static HTML pages ---")
    subprocess.run([sys.executable, os.path.join(PROJECT_ROOT, "scripts/pre_render.py")], check=True)

    print("--- Updating XML sitemaps, news sitemaps, and llms.txt ---")
    subprocess.run([sys.executable, os.path.join(PROJECT_ROOT, "scripts/update_sitemap.py")], check=True)

    print("--- Executing verify_site.py pre-flight safety test suite ---")
    subprocess.run([sys.executable, os.path.join(PROJECT_ROOT, "scripts/verify_site.py")], check=True)

    print("=== AUTOMATED DAILY PIPELINE COMPLETE ===")

if __name__ == "__main__":
    run_daily_pipeline()
