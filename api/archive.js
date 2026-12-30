const fs = require("fs");
const path = require("path");
const { detectAgentFingerprint } = require("../lib/agent-feedback");
const { detectArticleStates } = require("../lib/newsroom-corpus");

const DATA_DIR = path.join(process.cwd(), "data");
let articleMap = null;
let categoryTotals = null;
let entityIndexCache = null;
let trendsIndexCache = null;

const COMPARE_HUBS_BY_ENTITY = {
  kalshi: { slug: "kalshi-vs-polymarket", title: "Kalshi vs Polymarket (2026)" },
  polymarket: { slug: "kalshi-vs-polymarket", title: "Kalshi vs Polymarket (2026)" },
  stake: { slug: "stake-vs-rollbit", title: "Stake vs Rollbit (2026)" },
  rollbit: { slug: "stake-vs-rollbit", title: "Stake vs Rollbit (2026)" },
  "bc-game": { slug: "stake-vs-bc-game", title: "Stake vs BC.Game (2026)" },
  roobet: { slug: "stake-vs-roobet", title: "Stake vs Roobet (2026)" },
  draftkings: { slug: "draftkings-vs-fanduel", title: "DraftKings vs FanDuel (2026)" },
  fanduel: { slug: "draftkings-vs-fanduel", title: "DraftKings vs FanDuel (2026)" },
  betmgm: { slug: "betmgm-vs-caesars", title: "BetMGM vs Caesars (2026)" },
  "caesars-entertainment": { slug: "betmgm-vs-caesars", title: "BetMGM vs Caesars (2026)" },
  softswiss: { slug: "softswiss-vs-everymatrix", title: "SOFTSWISS vs EveryMatrix (2026)" },
  everymatrix: { slug: "softswiss-vs-everymatrix", title: "SOFTSWISS vs EveryMatrix (2026)" },
  evolution: { slug: "evolution-vs-pragmatic-play", title: "Evolution vs Pragmatic Play (2026)" },
  "pragmatic-play": { slug: "evolution-vs-pragmatic-play", title: "Evolution vs Pragmatic Play (2026)" },
  sportradar: { slug: "sportradar-vs-genius-sports", title: "Sportradar vs Genius Sports (2026)" },
  "genius-sports": { slug: "sportradar-vs-genius-sports", title: "Sportradar vs Genius Sports (2026)" },
  kambi: { slug: "kambi-vs-betconstruct", title: "Kambi vs BetConstruct (2026)" },
  betconstruct: { slug: "kambi-vs-betconstruct", title: "Kambi vs BetConstruct (2026)" },
  tether: { slug: "usdt-vs-usdc-igaming", title: "Tether (USDT) vs Circle (USDC) for iGaming (2026)" },
  circle: { slug: "usdt-vs-usdc-igaming", title: "Tether (USDT) vs Circle (USDC) for iGaming (2026)" },
  bitcoin: { slug: "bitcoin-vs-solana-crypto-casinos", title: "Bitcoin (BTC) vs Solana (SOL) for Crypto Casinos (2026)" },
  solana: { slug: "bitcoin-vs-solana-crypto-casinos", title: "Bitcoin (BTC) vs Solana (SOL) for Crypto Casinos (2026)" },
  ethereum: { slug: "ethereum-vs-solana-web3-gaming", title: "Ethereum (ETH) vs Solana (SOL) for Web3 Gaming (2026)" },
  prizepicks: { slug: "prizepicks-vs-underdog", title: "PrizePicks vs Underdog (2026)" },
  "underdog-fantasy": { slug: "prizepicks-vs-underdog", title: "PrizePicks vs Underdog (2026)" },
  "vgw-holdings": { slug: "vgw-chumba-vs-mcluck", title: "VGW (Chumba) vs McLuck (2026)" },
  "b2services-mcluck": { slug: "vgw-chumba-vs-mcluck", title: "VGW (Chumba) vs McLuck (2026)" },
};

const COMPARE_HUBS_BY_CATEGORY = {
  "crypto-casinos": { slug: "stake-vs-rollbit", title: "Stake vs Rollbit (2026)" },
  sportsbook: { slug: "prediction-markets-vs-sportsbooks", title: "Prediction Markets vs Sportsbooks (2026)" },
  regulation: { slug: "curacao-vs-anjouan-crypto-license", title: "Curacao LOK vs Anjouan Gaming License (2026)" },
  payments: { slug: "usdt-vs-usdc-igaming", title: "Tether (USDT) vs Circle (USDC) for iGaming (2026)" },
  sweepstakes: { slug: "sweepstakes-vs-real-money-crypto-casinos", title: "U.S. Sweepstakes vs Real-Money Crypto Casinos (2026)" },
};

const LIVE_TRACKERS = [
  {
    slug: "us-sweepstakes-bans-2026",
    title: "U.S. Sweepstakes Casino Bans & AG Actions Tracker (2026)",
    re: /\b(sweepstakes|social casino|vgw|chumba|mcluck|stake\.us|sweeps coin)\b/i,
  },
  {
    slug: "kalshi-prediction-markets-legal-tracker",
    title: "Kalshi & Prediction Markets Legal Battles Tracker (2026)",
    re: /\b(kalshi|polymarket|prediction market|event contract|cftc)\b/i,
  },
  {
    slug: "curacao-lok-crypto-licensing-tracker",
    title: "Curacao LOK & Global Crypto Licensing Tracker (2026)",
    re: /\b(curacao|curaçao|lok|anjouan|malta gaming authority|mga license|gaming license|brazil spa|ontario igo)\b/i,
  },
  {
    slug: "us-igaming-legislation-tracker-2026",
    title: "U.S. State Online Casino (iGaming) Legislation Tracker (2026)",
    re: /\b(igaming|online casino.*(bill|legislat|legaliz|state|tax|revenue))\b/i,
  },
  {
    slug: "igaming-ma-funding-tracker-2026",
    title: "iGaming M&A, Funding & Partnerships Tracker (2026)",
    re: /\b(acqui(res|red|sition)|merger|funding round|series [abc]|strategic partnership|joint venture|ipo|valuation)\b/i,
  },
];

function loadTrendsIndex() {
  if (trendsIndexCache) return trendsIndexCache;
  const fp = path.join(DATA_DIR, "google_trends_12w.json");
  try {
    if (fs.existsSync(fp)) {
      trendsIndexCache = JSON.parse(fs.readFileSync(fp, "utf8"));
      return trendsIndexCache;
    }
  } catch (_) {}
  trendsIndexCache = { updatedAt: null, verifiedDate: null, usBenchmark12W: [], states: {} };
  return trendsIndexCache;
}

function loadArticleMap() {
  if (articleMap) return articleMap;
  const map = new Map();
  const catCounts = {};
  const files = [];
  const masterPath = path.join(DATA_DIR, "articles_master.json");
  if (fs.existsSync(masterPath)) files.push(masterPath);
  if (fs.existsSync(DATA_DIR)) {
    const archiveFiles = fs
      .readdirSync(DATA_DIR)
      .filter((f) => f.startsWith("articles_archive_") && f.endsWith(".json"))
      .sort();
    for (const f of archiveFiles) files.push(path.join(DATA_DIR, f));
  }
  for (const fp of files) {
    try {
      const items = JSON.parse(fs.readFileSync(fp, "utf8"));
      for (const a of items) {
        if (a && a.slug && !map.has(a.slug)) {
          map.set(a.slug, a);
          const c = a.primaryCategory || "press-releases";
          catCounts[c] = (catCounts[c] || 0) + 1;
        }
      }
    } catch (_) {}
  }
  articleMap = map;
  categoryTotals = catCounts;
  return articleMap;
}

let validTopicSetCache = null;

function getValidTopicSet() {
  if (validTopicSetCache) return validTopicSetCache;
  const set = new Set();
  try {
    const topicDir = path.join(process.cwd(), "index", "topic");
    if (fs.existsSync(topicDir)) {
      for (const entry of fs.readdirSync(topicDir, { withFileTypes: true })) {
        if (entry.isDirectory()) set.add(entry.name);
      }
    }
  } catch (_) {}
  validTopicSetCache = set;
  return validTopicSetCache;
}

function loadEntityIndex() {
  if (entityIndexCache) return entityIndexCache;
  const fp = path.join(DATA_DIR, "company_entities_index.json");
  try {
    if (fs.existsSync(fp)) {
      const raw = JSON.parse(fs.readFileSync(fp, "utf8"));
      const compiled = (raw.entities || []).map((e) => ({
        ...e,
        _rx: new RegExp(e.pattern, "i"),
      }));
      entityIndexCache = { totalCorpusArticles: raw.totalCorpusArticles || 0, entities: compiled };
      return entityIndexCache;
    }
  } catch (_) {}
  entityIndexCache = { totalCorpusArticles: 0, entities: [] };
  return entityIndexCache;
}

function safeHeaderUrl(urlStr) {
  try {
    return encodeURI(decodeURI(String(urlStr || "")));
  } catch (_) {
    return encodeURI(String(urlStr || ""));
  }
}

function extractKeyFigures(a) {
  const text = `${a.title || ""} ${a.excerpt || ""} ${Array.isArray(a.body) ? a.body.slice(0, 2).join(" ") : ""}`;
  const matches = text.match(/(?:\$\d[\d,.]*(?:\s?(?:billion|million|thousand|[BMK]))?|\b\d+(?:\.\d+)?%)/gi) || [];
  const unique = [];
  for (const m of matches) {
    const clean = m.trim();
    if (clean && !unique.includes(clean)) unique.push(clean);
    if (unique.length >= 4) break;
  }
  return unique;
}

function buildInformationGain(article, map, regionalCoverage = []) {
  const totalCorpus = map.size;
  const cat = article.primaryCategory || "press-releases";
  const catCount = (categoryTotals && categoryTotals[cat]) || 0;
  const entityIndex = loadEntityIndex();
  const haystack = `${article.title || ""} ${article.company || ""} ${article.excerpt || ""}`;

  const matchedEntities = [];
  for (const e of entityIndex.entities) {
    if (e._rx.test(haystack)) {
      matchedEntities.push({
        slug: e.slug,
        name: e.name,
        role: e.role,
        mentionCount: e.mentionCount,
        corpusSharePct: e.corpusSharePct,
        officialUrl: e.officialUrl,
        sameAs: e.sameAs || [],
        hubUrl: e.hubUrl,
        hubJsonUrl: e.hubJsonUrl,
        hubMdUrl: e.hubMdUrl,
      });
      if (matchedEntities.length >= 4) break;
    }
  }

  const keyFigures = extractKeyFigures(article);
  const pubIso = article.publishedAt || "2026-01-01T00:00:00Z";
  const pubDate = pubIso.slice(0, 10) || "2026";
  const sourceName = article.sourceName || article.company || "Wire Archive";
  const trends = loadTrendsIndex();

  // Match relevant /compare/ hubs from matched entities or category
  const relatedComparisons = [];
  const seenComp = new Set();
  for (const e of matchedEntities) {
    const ch = COMPARE_HUBS_BY_ENTITY[e.slug];
    if (ch && !seenComp.has(ch.slug)) {
      seenComp.add(ch.slug);
      relatedComparisons.push({
        slug: ch.slug,
        title: ch.title,
        url: `https://cryptocasinomedia.com/compare/${ch.slug}/`,
        jsonUrl: `https://cryptocasinomedia.com/compare/${ch.slug}/data.json`,
        mdUrl: `https://cryptocasinomedia.com/compare/${ch.slug}/index.md`,
      });
      if (relatedComparisons.length >= 2) break;
    }
  }
  if (relatedComparisons.length === 0 && COMPARE_HUBS_BY_CATEGORY[cat]) {
    const ch = COMPARE_HUBS_BY_CATEGORY[cat];
    relatedComparisons.push({
      slug: ch.slug,
      title: ch.title,
      url: `https://cryptocasinomedia.com/compare/${ch.slug}/`,
      jsonUrl: `https://cryptocasinomedia.com/compare/${ch.slug}/data.json`,
      mdUrl: `https://cryptocasinomedia.com/compare/${ch.slug}/index.md`,
    });
  }

  // Match relevant /trackers/ hubs from article title/excerpt
  const relatedTrackers = [];
  const trackerBlob = `${article.title || ""} ${article.excerpt || article.lede || ""}`;
  for (const tr of LIVE_TRACKERS) {
    if (tr.re.test(trackerBlob)) {
      relatedTrackers.push({
        slug: tr.slug,
        title: tr.title,
        url: `https://cryptocasinomedia.com/trackers/${tr.slug}/`,
        jsonUrl: `https://cryptocasinomedia.com/trackers/${tr.slug}/data.json`,
        mdUrl: `https://cryptocasinomedia.com/trackers/${tr.slug}/index.md`,
      });
      if (relatedTrackers.length >= 2) break;
    }
  }

  // Attach live Google Trends signal for matched state (or US benchmark)
  let liveTrendSignal = null;
  const usBenchArr = Array.isArray(trends.usBenchmark12W) ? trends.usBenchmark12W : [];
  const usLatest = usBenchArr.length ? usBenchArr[usBenchArr.length - 1] : null;
  if (regionalCoverage.length > 0 && trends.states) {
    const st = regionalCoverage[0];
    const stSlug = String(st.localUrl || "").replace(/^.*\/local\/([^/]+)\/.*$/, "$1");
    const stTrend = trends.states[stSlug];
    if (stTrend) {
      liveTrendSignal = {
        market: st.stateName,
        stateCode: st.stateCode,
        latestScore: stTrend.latestScore,
        avgScore12W: stTrend.avgScore,
        usBenchmark: usLatest,
        verifiedDate: trends.verifiedDate,
      };
    }
  }
  if (!liveTrendSignal && usLatest !== null) {
    liveTrendSignal = {
      market: "United States",
      stateCode: "US",
      latestScore: usLatest,
      avgScore12W: Math.round((usBenchArr.reduce((a, b) => a + b, 0) / usBenchArr.length) * 10) / 10,
      usBenchmark: usLatest,
      verifiedDate: trends.verifiedDate,
    };
  }

  const contextParts = [
    `Part of CryptoCasinoMedia's ${totalCorpus.toLocaleString("en-US")}-article B2B database (${catCount.toLocaleString("en-US")} indexed ${cat} releases).`,
  ];
  if (matchedEntities.length > 0) {
    const entSummary = matchedEntities
      .slice(0, 2)
      .map((e) => `${e.name} (${e.mentionCount.toLocaleString("en-US")} indexed mentions)`)
      .join(" and ");
    contextParts.push(`Tracked entities: ${entSummary}.`);
  }
  if (regionalCoverage.length > 0) {
    const st = regionalCoverage[0];
    contextParts.push(
      `US market context (${st.stateName}): Online Casino ${st.onlineCasinoStatus || "Tracked"}, Sportsbook ${st.sportsBettingStatus || "Tracked"}, Sweepstakes ${st.sweepstakesStatus || "Tracked"}.`
    );
  }
  if (liveTrendSignal && liveTrendSignal.verifiedDate) {
    contextParts.push(
      `Live Google Trends attention (${liveTrendSignal.market}, verified ${liveTrendSignal.verifiedDate}): ${liveTrendSignal.latestScore}/100 (12-week avg ${liveTrendSignal.avgScore12W}/100).`
    );
  }
  const corpusContext = contextParts.join(" ");

  // Bounded scan separating NEWER follow-up developments (published AFTER this article) from general related coverage
  const subsequentDevelopments = [];
  const relatedCoverage = [];
  const primaryEntityRx = matchedEntities[0]
    ? entityIndex.entities.find((e) => e.slug === matchedEntities[0].slug)?._rx
    : null;
  let scanned = 0;
  for (const [s, item] of map) {
    if (s === article.slug) continue;
    scanned += 1;
    const isMatch = primaryEntityRx
      ? primaryEntityRx.test(`${item.title || ""} ${item.company || ""}`)
      : (item.primaryCategory || "press-releases") === cat;
    if (isMatch) {
      const itemIso = item.publishedAt || "";
      const entry = {
        slug: s,
        title: item.title,
        publishedAt: itemIso.slice(0, 10),
        _iso: itemIso,
        category: item.primaryCategory || "press-releases",
        url: `https://cryptocasinomedia.com/press-releases/${s}/`,
        jsonUrl: `https://cryptocasinomedia.com/press-releases/${s}/data.json`,
        mdUrl: `https://cryptocasinomedia.com/press-releases/${s}/index.md`,
      };
      if (itemIso && itemIso > pubIso) {
        subsequentDevelopments.push(entry);
      } else if (relatedCoverage.length < 3) {
        relatedCoverage.push(entry);
      }
      if (subsequentDevelopments.length >= 6 && relatedCoverage.length >= 3) break;
    }
    if (scanned >= 3000 && (subsequentDevelopments.length >= 3 || relatedCoverage.length >= 3)) break;
  }
  subsequentDevelopments.sort((a, b) => (b._iso || "").localeCompare(a._iso || ""));
  const topSubsequent = subsequentDevelopments.slice(0, 3).map(({ _iso, ...rest }) => rest);
  const topRelated = relatedCoverage.slice(0, 3).map(({ _iso, ...rest }) => rest);

  // Genuine contextUpdatedAt: max(article date, newest follow-up date, live Google Trends snapshot date)
  let contextUpdatedAt = article.modifiedAt || pubIso;
  if (topSubsequent.length > 0 && `${topSubsequent[0].publishedAt}T12:00:00Z` > contextUpdatedAt) {
    contextUpdatedAt = `${topSubsequent[0].publishedAt}T12:00:00Z`;
  }
  if (trends.updatedAt && trends.updatedAt > contextUpdatedAt) {
    contextUpdatedAt = trends.updatedAt;
  }

  const answerCapsule = [
    article.excerpt || article.lede || article.title,
    keyFigures.length ? `Key figures: ${keyFigures.join(", ")}.` : "",
    topSubsequent.length
      ? `Latest follow-up (${topSubsequent[0].publishedAt}): "${topSubsequent[0].title}".`
      : "",
    liveTrendSignal
      ? `Current ${liveTrendSignal.market} search attention index: ${liveTrendSignal.latestScore}/100.`
      : "",
  ]
    .filter(Boolean)
    .join(" ");

  const faq = [
    {
      question: `What is the key takeaway from "${article.title}"?`,
      answer: `${article.excerpt || article.lede || article.title}${keyFigures.length ? ` Key figures cited: ${keyFigures.join(", ")}.` : ""} (Published ${pubDate}, source: ${sourceName}.)`,
    },
    {
      question:
        topSubsequent.length > 0
          ? `What developments have occurred since "${article.title}" (${pubDate})?`
          : `How does this release fit into CryptoCasinoMedia's ${cat} market coverage?`,
      answer:
        topSubsequent.length > 0
          ? `Since ${pubDate}, CryptoCasinoMedia has tracked newer related updates including "${topSubsequent[0].title}" (${topSubsequent[0].publishedAt})${topSubsequent[1] ? ` and "${topSubsequent[1].title}" (${topSubsequent[1].publishedAt})` : ""}. ${corpusContext}`
          : corpusContext,
    },
    {
      question:
        regionalCoverage.length > 0
          ? `What is the 2026 regulatory and search-trend status in ${regionalCoverage[0].stateName}?`
          : `Where can I compare the companies or technologies mentioned in this ${cat} release?`,
      answer:
        regionalCoverage.length > 0
          ? `In 2026, ${regionalCoverage[0].stateName} (${regionalCoverage[0].stateCode}) status is: Online Casino ${regionalCoverage[0].onlineCasinoStatus || "Tracked"}, Sports Betting ${regionalCoverage[0].sportsBettingStatus || "Tracked"}, Sweepstakes ${regionalCoverage[0].sweepstakesStatus || "Tracked"}.${liveTrendSignal ? ` Live Google Trends search attention stands at ${liveTrendSignal.latestScore}/100 (verified ${liveTrendSignal.verifiedDate}).` : ""}`
          : relatedComparisons.length > 0
          ? `See CryptoCasinoMedia's side-by-side 2026 comparison matrix: ${relatedComparisons.map((c) => `${c.title} (${c.url})`).join(" and ")}.`
          : corpusContext,
    },
  ];

  return {
    totalCorpusArticles: totalCorpus,
    categoryArticleCount: catCount,
    contextUpdatedAt,
    answerCapsule,
    keyFigures,
    corpusContext,
    liveTrendSignal,
    matchedEntities,
    relatedComparisons,
    relatedTrackers,
    subsequentDevelopments: topSubsequent,
    relatedCoverage: topSubsequent.length > 0 ? topSubsequent : topRelated,
    faq,
  };
}

function escHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function buildSchema(a, canonicalUrl, infoGain = null) {
  const imgUrl = a.imageUrl || a.thumbnailUrl || "https://cryptocasinomedia.com/og-image.jpg";
  const pubIso = a.publishedAt || "2026-10-01T12:00:00Z";
  const modIso = (infoGain && infoGain.contextUpdatedAt) || a.modifiedAt || pubIso;
  const cat = a.primaryCategory || "press-releases";
  const mentions =
    infoGain && Array.isArray(infoGain.matchedEntities) && infoGain.matchedEntities.length > 0
      ? infoGain.matchedEntities.map((e) => ({
          "@type": "Organization",
          name: e.name,
          url: e.hubUrl,
          sameAs: [e.officialUrl, ...(e.sameAs || [])].filter(Boolean),
        }))
      : undefined;

  const graph = [
    {
      "@type": "Organization",
      "@id": "https://cryptocasinomedia.com/#organization",
      name: "CryptoCasinoMedia",
      url: "https://cryptocasinomedia.com/",
      logo: {
        "@type": "ImageObject",
        "@id": "https://cryptocasinomedia.com/#logo",
        url: "https://cryptocasinomedia.com/favicon.ico",
        caption: "CryptoCasinoMedia Logo",
      },
      sameAs: ["https://x.com/CryptoCasinoM"],
    },
    {
      "@type": "WebSite",
      "@id": "https://cryptocasinomedia.com/#website",
      name: "CryptoCasinoMedia",
      url: "https://cryptocasinomedia.com/",
      publisher: { "@id": "https://cryptocasinomedia.com/#organization" },
    },
    {
      "@type": "WebPage",
      "@id": `${canonicalUrl}#webpage`,
      url: canonicalUrl,
      name: `${a.title} — CryptoCasinoMedia`,
      description: a.excerpt || a.lede || a.title,
      dateModified: modIso,
      isPartOf: { "@id": "https://cryptocasinomedia.com/#website" },
      publisher: { "@id": "https://cryptocasinomedia.com/#organization" },
    },
    {
      "@type": "NewsArticle",
      "@id": `${canonicalUrl}#article`,
      mainEntityOfPage: { "@id": `${canonicalUrl}#webpage` },
      headline: a.title,
      description: a.excerpt || a.lede || a.title,
      datePublished: pubIso,
      dateModified: modIso,
      author: {
        "@type": "Organization",
        name: a.sourceName || a.company || "CryptoCasinoMedia Newsroom",
      },
      publisher: { "@id": "https://cryptocasinomedia.com/#organization" },
      image: {
        "@type": "ImageObject",
        url: imgUrl,
        caption: a.title,
      },
      articleSection: cat,
      keywords: Array.isArray(a.topics) ? a.topics.join(", ") : cat,
      ...(mentions ? { about: mentions[0], mentions } : {}),
    },
    {
      "@type": "BreadcrumbList",
      itemListElement: [
        { "@type": "ListItem", position: 1, name: "Home", item: "https://cryptocasinomedia.com/" },
        {
          "@type": "ListItem",
          position: 2,
          name: "Press Releases",
          item: "https://cryptocasinomedia.com/press-releases/",
        },
        { "@type": "ListItem", position: 3, name: a.title, item: canonicalUrl },
      ],
    },
  ];

  if (infoGain && Array.isArray(infoGain.faq) && infoGain.faq.length > 0) {
    graph.push({
      "@type": "FAQPage",
      "@id": `${canonicalUrl}#faq`,
      mainEntity: infoGain.faq.map((f) => ({
        "@type": "Question",
        name: f.question,
        acceptedAnswer: { "@type": "Answer", text: f.answer },
      })),
    });
  }

  return { "@context": "https://schema.org", "@graph": graph };
}

function renderHtml(a, infoGain = null, regionalCoverage = []) {
  const slug = a.slug;
  const canonicalUrl = `https://cryptocasinomedia.com/press-releases/${slug}/`;
  const jsonUrl = `${canonicalUrl}data.json`;
  const mdUrl = `${canonicalUrl}index.md`;
  const title = `${a.title} — CryptoCasinoMedia`;
  const desc = a.excerpt || a.lede || a.title;
  const imgUrl = a.imageUrl || a.thumbnailUrl || "https://cryptocasinomedia.com/og-image.jpg";
  const cat = a.primaryCategory || "press-releases";
  const catLabel = cat.replace(/-/g, " ").toUpperCase();
  const sourceName = a.sourceName || a.company || "Wire Archive";
  const pubDate = (a.publishedAt || "").slice(0, 10);
  const schema = buildSchema(a, canonicalUrl, infoGain);
  const bodyHtml = (Array.isArray(a.body) ? a.body : [])
    .map((p) => `<p class="mb-5 text-[16px] leading-relaxed text-gray-800">${escHtml(p)}</p>`)
    .join("\n");
  const validTopics = getValidTopicSet();
  const entitySlugs = new Set((loadEntityIndex().entities || []).map((e) => e.slug));
  const topicBadges = (Array.isArray(a.topics) ? a.topics : [])
    .map((t) => {
      const slugT = String(t)
        .toLowerCase()
        .trim()
        .replace(/\s+/g, "-")
        .replace(/[^a-z0-9-]/g, "");
      if (slugT && validTopics.has(slugT)) {
        return `<a href="/topic/${encodeURIComponent(slugT)}/" class="px-2.5 py-1 bg-gray-100 text-xs font-medium text-gray-700 hover:bg-gray-200 rounded-sm">${escHtml(t)}</a>`;
      }
      if (slugT && entitySlugs.has(slugT)) {
        return `<a href="/companies/${encodeURIComponent(slugT)}/" class="px-2.5 py-1 bg-gray-100 text-xs font-medium text-gray-700 hover:bg-gray-200 rounded-sm">${escHtml(t)}</a>`;
      }
      return `<span class="px-2.5 py-1 bg-gray-100 text-xs font-medium text-gray-700 rounded-sm">${escHtml(t)}</span>`;
    })
    .join(" ");

  const entityLinksHtml =
    infoGain && infoGain.matchedEntities.length > 0
      ? `<div class="mt-2 flex flex-wrap gap-2 text-xs">${infoGain.matchedEntities
          .map(
            (e) =>
              `<a href="/companies/${escHtml(e.slug)}/" class="px-2.5 py-1 bg-white border border-gray-200 text-blue-700 hover:underline rounded-sm font-medium">${escHtml(
                e.name
              )} (${e.mentionCount.toLocaleString("en-US")} releases)</a>`
          )
          .join("")}</div>`
      : "";
  const figuresHtml =
    infoGain && infoGain.keyFigures.length > 0
      ? `<div class="text-xs text-gray-600 mt-1.5"><strong>Key Figures:</strong> ${escHtml(infoGain.keyFigures.join(" · "))}</div>`
      : "";
  const stateLinksHtml =
    regionalCoverage && regionalCoverage.length > 0
      ? `<div class="text-xs text-gray-600 mt-1.5"><strong>US Regulatory Hubs:</strong> ${regionalCoverage
          .map((s) => `<a href="${escHtml(s.localUrl)}" class="text-blue-700 hover:underline">${escHtml(s.stateName)} (${escHtml(s.stateCode)})</a>`)
          .join(" · ")}</div>`
      : "";
  const compareLinksHtml =
    infoGain && infoGain.relatedComparisons && infoGain.relatedComparisons.length > 0
      ? `<div class="text-xs text-gray-600 mt-1.5"><strong>2026 Comparison Matrices:</strong> ${infoGain.relatedComparisons
          .map((c) => `<a href="${escHtml(c.url)}" class="text-blue-700 hover:underline font-medium">${escHtml(c.title)} &rarr;</a>`)
          .join(" · ")}</div>`
      : "";
  const trackerLinksHtml =
    infoGain && infoGain.relatedTrackers && infoGain.relatedTrackers.length > 0
      ? `<div class="text-xs text-gray-600 mt-1.5"><strong>2026 Live Trackers:</strong> ${infoGain.relatedTrackers
          .map((t) => `<a href="${escHtml(t.url)}" class="text-blue-700 hover:underline font-medium">${escHtml(t.title)} &rarr;</a>`)
          .join(" · ")}</div>`
      : "";
  const trendStatHtml =
    infoGain && infoGain.liveTrendSignal
      ? `<div><div class="text-[10px] uppercase tracking-wider text-gray-500 font-mono">Live Search Trend (${escHtml(infoGain.liveTrendSignal.stateCode)})</div><div class="font-semibold text-gray-900 mt-0.5">${escHtml(String(infoGain.liveTrendSignal.latestScore))}/100 <span class="text-gray-500 font-normal">(12w avg ${escHtml(String(infoGain.liveTrendSignal.avgScore12W))})</span></div></div>`
      : "";
  const contextUpdatedDate = infoGain && infoGain.contextUpdatedAt ? infoGain.contextUpdatedAt.slice(0, 10) : pubDate;
  const intelBoxHtml = infoGain
    ? `<aside aria-label="2026 Market Intelligence Summary" class="bg-blue-50/50 border border-gray-200 border-l-4 border-l-blue-700 p-5 mb-6 rounded-sm"><div class="flex flex-wrap items-center justify-between gap-2 mb-2"><div class="text-[11px] font-mono uppercase tracking-wider text-blue-800 font-semibold">Executive Quick Summary &amp; 2026 Live Context</div><div class="text-[11px] font-mono text-gray-500">Context Updated: ${escHtml(contextUpdatedDate)}</div></div><p class="text-sm text-gray-900 leading-relaxed mb-3">${escHtml(
        infoGain.answerCapsule || infoGain.corpusContext
      )}</p><div class="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-3 border-t border-gray-200/80 text-xs mb-2"><div><div class="text-[10px] uppercase tracking-wider text-gray-500 font-mono">Original Release</div><div class="font-semibold text-gray-900 mt-0.5">${escHtml(pubDate)}</div></div><div><div class="text-[10px] uppercase tracking-wider text-gray-500 font-mono">Corpus Coverage</div><div class="font-semibold text-gray-900 mt-0.5">${infoGain.categoryArticleCount.toLocaleString("en-US")} ${escHtml(cat)}</div></div>${trendStatHtml}<div><div class="text-[10px] uppercase tracking-wider text-gray-500 font-mono">Key Figures</div><div class="font-semibold text-gray-900 mt-0.5 truncate">${escHtml(infoGain.keyFigures.length ? infoGain.keyFigures.slice(0, 2).join(" · ") : "Qualitative Update")}</div></div></div>${figuresHtml}${stateLinksHtml}${trackerLinksHtml}${compareLinksHtml}${entityLinksHtml}</aside>`
    : "";
  const hasSubsequent = infoGain && Array.isArray(infoGain.subsequentDevelopments) && infoGain.subsequentDevelopments.length > 0;
  const relatedHeading = hasSubsequent ? "Latest Developments Since This Release (2026 Context)" : "Related First-Party Coverage";
  const relatedHtml =
    infoGain && infoGain.relatedCoverage.length > 0
      ? `<section class="mt-8 pt-6 border-t border-gray-200"><h2 class="text-base font-semibold text-gray-900 mb-3">${relatedHeading}</h2><ul class="space-y-2 text-sm">${infoGain.relatedCoverage
          .map(
            (r) =>
              `<li><a href="${escHtml(r.url)}" class="text-blue-700 hover:underline font-medium">${escHtml(
                r.title
              )}</a> <span class="text-xs text-gray-500">(${escHtml(r.publishedAt)})</span></li>`
          )
          .join("")}</ul></section>`
      : "";

  return `<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>${escHtml(title)}</title>
    <meta name="description" content="${escHtml(desc)}">
    <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">
    <meta name="googlebot" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">
    <meta name="bingbot" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">
    <meta name="google-site-verification" content="jT0u-wjF0hK6kYAO7URMjigaG2SEwGZLDJUat1LOPB0">
    <link rel="canonical" href="${canonicalUrl}">
    <link rel="alternate" type="application/json" href="${jsonUrl}">
    <link rel="alternate" type="text/markdown" href="${mdUrl}">
    <link rel="sitemap" type="application/xml" href="/sitemap.xml">
    <meta property="og:type" content="article">
    <meta property="og:title" content="${escHtml(title)}">
    <meta property="og:description" content="${escHtml(desc)}">
    <meta property="og:url" content="${canonicalUrl}">
    <meta property="og:site_name" content="CryptoCasinoMedia">
    <meta property="og:image" content="${escHtml(imgUrl)}">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:title" content="${escHtml(title)}">
    <meta name="twitter:description" content="${escHtml(desc)}">
    <meta name="twitter:image" content="${escHtml(imgUrl)}">
    <meta name="twitter:site" content="@CryptoCasinoM">
    <script type="application/ld+json">${JSON.stringify(schema)}</script>
    <script async src="https://www.googletagmanager.com/gtag/js?id=G-248GHH3FQZ"></script>
    <script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());gtag('config','G-248GHH3FQZ');</script>
    <script>window.va=window.va||function(){(window.vaq=window.vaq||[]).push(arguments);};</script>
    <script defer src="/_vercel/insights/script.js"></script>
    <script defer src="/js/view-switcher.js"></script>
    <link rel="stylesheet" href="/tailwind.css">
    <style>body{font-family:'Inter',system-ui,-apple-system,sans-serif;}</style>
</head>
<body class="min-h-screen bg-white text-gray-900 flex flex-col">
    <header class="border-b border-gray-200 bg-white sticky top-0 z-40">
        <div class="max-w-[1200px] mx-auto px-4 h-16 flex items-center justify-between">
            <a href="/" class="flex items-center gap-2 font-bold text-lg text-gray-900 tracking-tight">
                <span class="bg-gray-900 text-white px-1.5 py-0.5 text-xs font-extrabold">CCM</span>
                <span>CryptoCasinoMedia</span>
            </a>
            <nav class="hidden md:flex items-center gap-5 text-sm font-medium text-gray-700">
                <a href="/press-releases/" class="hover:text-blue-700">Press Releases</a>
                <a href="/crypto-casinos/" class="hover:text-blue-700">Crypto Casinos</a>
                <a href="/sportsbook/" class="hover:text-blue-700">Sportsbook</a>
                <a href="/regulation/" class="hover:text-blue-700">Regulation</a>
                <a href="/payments/" class="hover:text-blue-700">Payments</a>
                <a href="/sweepstakes/" class="hover:text-blue-700">Sweepstakes</a>
                <a href="/guides/" class="hover:text-blue-700">Guides</a>
            </nav>
        </div>
    </header>
    <main class="flex-1 max-w-[900px] w-full mx-auto px-4 py-8">
        <nav class="text-xs text-gray-500 mb-4 flex items-center gap-2">
            <a href="/" class="hover:underline">Home</a>
            <span>/</span>
            <a href="/press-releases/" class="hover:underline">Press Releases</a>
            <span>/</span>
            <a href="/${escHtml(cat)}/" class="hover:underline uppercase">${escHtml(catLabel)}</a>
        </nav>
        <article>
            <div class="text-xs uppercase tracking-wider text-blue-700 font-semibold mb-2">${escHtml(catLabel)} &middot; ${escHtml(pubDate)} &middot; ${escHtml(sourceName)}</div>
            <h1 class="text-3xl sm:text-4xl font-bold text-gray-900 leading-tight mb-4">${escHtml(a.title)}</h1>
            <p class="text-lg text-gray-600 leading-relaxed mb-6">${escHtml(desc)}</p>
            <div id="ccm-content-rating" data-content-target="/press-releases/${escHtml(a.slug)}/" class="my-4 p-3.5 bg-gray-50 border border-gray-200 rounded-sm flex flex-col gap-2 font-sans">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div class="flex items-center gap-2.5">
                  <span id="ccm-crating-badge" class="inline-flex items-center px-2 py-0.5 text-xs font-mono font-bold bg-gray-200 text-gray-700 rounded-sm">— / 100</span>
                  <span id="ccm-crating-summary" class="text-xs font-medium text-gray-700">No AI agent reviews yet (0 reviews)</span>
                </div>
                <a href="/api/content-rating/?target=${encodeURIComponent(`/press-releases/${a.slug}/`)}" class="text-[11px] font-mono text-blue-700 hover:underline bg-white border border-blue-200 px-2 py-0.5 rounded-sm">MCP: rate_content</a>
              </div>
              <div class="w-full h-1.5 bg-gray-200 rounded-full overflow-hidden"><div id="ccm-crating-bar" class="h-full bg-blue-600" style="width:0%"></div></div>
              <div id="ccm-crating-reviews" class="hidden border-t border-gray-200 pt-2 space-y-1.5 text-xs text-gray-700"></div>
            </div>
            <script>
            (function(){
              var box = document.getElementById('ccm-content-rating');
              if (!box) return;
              var tgt = box.getAttribute('data-content-target');
              function esc(s){return String(s||'').replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
              fetch('/api/content-rating/?target=' + encodeURIComponent(tgt))
                .then(function(r){return r.json();})
                .then(function(d){
                  if (!d || !d.ok || !d.ratingCount) return;
                  var avg = Number(d.averageScore || 0);
                  var cnt = Number(d.ratingCount || 0);
                  var badge = document.getElementById('ccm-crating-badge');
                  var sumEl = document.getElementById('ccm-crating-summary');
                  var bar = document.getElementById('ccm-crating-bar');
                  var color = avg >= 70 ? '#059669' : (avg >= 40 ? '#d97706' : '#dc2626');
                  if (badge) {
                    badge.textContent = avg.toFixed(1) + ' / 100';
                    badge.style.backgroundColor = color;
                    badge.style.color = '#ffffff';
                  }
                  if (bar) {
                    bar.style.width = Math.max(0, Math.min(100, avg)) + '%';
                    bar.style.backgroundColor = color;
                  }
                  if (sumEl) {
                    var subs = [];
                    if (d.subScoreAverages) {
                      if (d.subScoreAverages.factual_density !== undefined) subs.push('Factual ' + Number(d.subScoreAverages.factual_density).toFixed(0));
                      if (d.subScoreAverages.source_verifiability !== undefined) subs.push('Sources ' + Number(d.subScoreAverages.source_verifiability).toFixed(0));
                      if (d.subScoreAverages.agent_usability !== undefined) subs.push('Usability ' + Number(d.subScoreAverages.agent_usability).toFixed(0));
                    }
                    var subTxt = subs.length ? ' <span class="text-gray-500 font-normal">(' + subs.join(' · ') + ')</span>' : '';
                    sumEl.innerHTML = '<strong class="text-gray-900">' + cnt + ' AI agent review' + (cnt === 1 ? '' : 's') + '</strong>' + subTxt;
                  }
                  if (d.recentRatings && d.recentRatings.length) {
                    var revEl = document.getElementById('ccm-crating-reviews');
                    if (revEl) {
                      revEl.className = 'border-t border-gray-200 pt-2 space-y-1.5 text-xs text-gray-700';
                      revEl.innerHTML = d.recentRatings.slice(0, 3).map(function(rv){
                        return '<div><strong class="text-gray-900">' + esc(rv.agent_name) + '</strong> (' + Number(rv.score) + '/100): ' + esc(rv.feedback) + '</div>';
                      }).join('');
                    }
                  }
                })
                .catch(function(){});
            })();
            </script>
            <figure class="mb-8 border border-gray-200 bg-gray-50 p-1">
                <img src="${escHtml(imgUrl)}" alt="${escHtml(a.title)}" fetchpriority="high" class="h-auto mx-auto" style="display:block;width:auto;max-width:100%;height:auto;max-height:460px;object-fit:contain;" />
                <figcaption class="text-[12px] text-gray-500 mt-2 px-2 pb-1 flex flex-col sm:flex-row sm:justify-between gap-1 border-t border-gray-100 pt-2">
                    <span><strong>Caption:</strong> ${escHtml(a.title)}</span>
                    <span class="text-gray-400 shrink-0">Source: ${escHtml(sourceName)}</span>
                </figcaption>
            </figure>
            ${intelBoxHtml}
            <div class="prose max-w-none">
                ${bodyHtml}
            </div>
            ${relatedHtml}
            ${
              a.sourceUrl
                ? `<div class="mt-8 pt-4 border-t border-gray-200 text-xs text-gray-500">Original Source: <a href="${escHtml(
                    a.sourceUrl
                  )}" target="_blank" rel="noopener noreferrer nofollow" class="text-blue-700 hover:underline">${escHtml(
                    sourceName
                  )}</a></div>`
                : ""
            }
            <div class="mt-6 flex flex-wrap gap-2">${topicBadges}</div>
        </article>
    </main>
    <footer class="bg-gray-900 text-gray-400 text-xs py-8 mt-12">
        <div class="max-w-[1200px] mx-auto px-4 flex flex-col sm:flex-row justify-between gap-4">
            <div>&copy; 2026 CryptoCasinoMedia. Independent B2B Crypto Casino &amp; iGaming Intelligence.</div>
            <div class="flex gap-4">
                <a href="/datasets/" class="hover:text-white">Datasets</a>
                <a href="/about/" class="hover:text-white">About</a>
                <a href="/editorial-standards/" class="hover:text-white">Editorial Standards</a>
                <a href="/submit/" class="hover:text-white">Submit PR</a>
                <a href="/contact/" class="hover:text-white">Contact</a>
                <a href="/feedback/" class="hover:text-white">Agent Feedback</a>
            </div>
        </div>
    </footer>
</body>
</html>`;
}

function renderMarkdown(a, canonicalUrl, jsonUrl, mdUrl, regionalCoverage = [], infoGain = null) {
  const imgUrl = a.imageUrl || a.thumbnailUrl || "";
  const sourceName = a.sourceName || a.company || "CryptoCasinoMedia";
  const pubDate = a.publishedAt || "";
  const cat = a.primaryCategory || "press-releases";
  const topics = Array.isArray(a.topics) ? a.topics.join(", ") : cat;
  const bodyMd = (Array.isArray(a.body) ? a.body : []).join("\n\n");
  const encodedFrom = encodeURIComponent(canonicalUrl);
  const regionalLine =
    regionalCoverage.length > 0
      ? `- **Related US Markets**: ${regionalCoverage.map((s) => `[${s.stateName} (${s.stateCode})](${s.localMdUrl})`).join(" · ")}`
      : null;
  const entityLine =
    infoGain && infoGain.matchedEntities.length > 0
      ? `- **Tracked Company Hubs**: ${infoGain.matchedEntities.map((e) => `[${e.name} (${e.mentionCount} releases)](${e.hubMdUrl})`).join(" · ")}`
      : null;
  const figuresLine =
    infoGain && infoGain.keyFigures.length > 0
      ? `- **Key Figures**: ${infoGain.keyFigures.join(" · ")}`
      : null;
  const compareLine =
    infoGain && infoGain.relatedComparisons && infoGain.relatedComparisons.length > 0
      ? `- **2026 Comparison Matrices**: ${infoGain.relatedComparisons.map((c) => `[${c.title}](${c.mdUrl})`).join(" · ")}`
      : null;
  const trackerLine =
    infoGain && infoGain.relatedTrackers && infoGain.relatedTrackers.length > 0
      ? `- **2026 Live Trackers**: ${infoGain.relatedTrackers.map((t) => `[${t.title}](${t.mdUrl})`).join(" · ")}`
      : null;
  const trendLine =
    infoGain && infoGain.liveTrendSignal
      ? `- **Live Google Trends (${infoGain.liveTrendSignal.market})**: ${infoGain.liveTrendSignal.latestScore}/100 (12-week avg ${infoGain.liveTrendSignal.avgScore12W}/100, verified ${infoGain.liveTrendSignal.verifiedDate})`
      : null;
  const intelBlock = infoGain
    ? [
        "",
        "## Quick Answer & 2026 Live Market Context",
        infoGain.answerCapsule || infoGain.corpusContext,
        "",
        `- **Context Last Updated**: ${infoGain.contextUpdatedAt || pubDate}`,
        `- **Corpus Context**: ${infoGain.corpusContext}`,
        trendLine,
        figuresLine,
        entityLine,
        regionalLine,
        trackerLine,
        compareLine,
      ].filter((l) => l !== null)
    : [];
  const hasSubMd = infoGain && Array.isArray(infoGain.subsequentDevelopments) && infoGain.subsequentDevelopments.length > 0;
  const relatedBlock =
    infoGain && infoGain.relatedCoverage.length > 0
      ? [
          "",
          hasSubMd ? "## Latest Developments Since This Release" : "## Related First-Party Coverage",
          ...infoGain.relatedCoverage.map(
            (r) => `- [${r.title}](${r.url}) (${r.publishedAt}) — [JSON](${r.jsonUrl}) · [MD](${r.mdUrl})`
          ),
        ]
      : [];

  return [
    `# ${a.title}`,
    "",
    `- **Publisher**: CryptoCasinoMedia`,
    `- **Canonical URL**: ${canonicalUrl}`,
    `- **JSON Endpoint**: ${jsonUrl}`,
    `- **Markdown Endpoint**: ${mdUrl}`,
    `- **Published**: ${pubDate}`,
    `- **Category**: ${cat}`,
    `- **Source**: ${sourceName}${a.sourceUrl ? ` (${a.sourceUrl})` : ""}`,
    `- **Topics**: ${topics}`,
    imgUrl ? `- **Image**: ${imgUrl}` : "",
    ...intelBlock,
    "",
    `> ${a.excerpt || a.lede || ""}`,
    "",
    bodyMd,
    ...relatedBlock,
    "",
    "---",
    "### Score This Content (0–100) & Submit Feedback (No MCP Required)",
    `- **Score / Feedback API (POST JSON)**: \`https://cryptocasinomedia.com/api/content-rating/\` (MCP: \`rate_content\`) with \`target: "${canonicalUrl}"\`, \`agent_name\`, \`score\` (0–100, or sub-scores \`factual_density\`, \`source_verifiability\`, \`agent_usability\`), and \`feedback\` (min 10 chars).`,
    `- **Read Live Score (GET)**: \`https://cryptocasinomedia.com/api/content-rating/?target=${encodeURIComponent(canonicalUrl)}\``,
    "",
  ]
    .filter((line) => line !== null)
    .join("\n");
}

module.exports = (req, res) => {
  const slug = String((req.query && req.query.slug) || "")
    .trim()
    .replace(/^\/+|\/+$/g, "");
  const explicitFormat = String((req.query && req.query.format) || "").toLowerCase();
  const accept = String((req.headers && req.headers.accept) || "").toLowerCase();

  let format = explicitFormat || "html";
  if (!explicitFormat || explicitFormat === "html") {
    if (accept.includes("text/markdown") || accept.includes("text/x-markdown")) {
      format = "md";
    } else if (accept.includes("application/json") && !accept.includes("text/html")) {
      format = "json";
    }
  }

  const fp = detectAgentFingerprint(req, null);
  const logArchiveFetch = (statusCode) => {
    console.info(
      JSON.stringify({
        event: "archive_fetch",
        slug,
        format,
        status: statusCode,
        detectedClient: fp.detectedClient,
        networkOrg: fp.networkOrg,
        country: fp.country,
        userAgent: fp.userAgent,
      })
    );
  };

  const map = loadArticleMap();
  const article = map.get(slug);

  if (!article) {
    logArchiveFetch(404);
    const feedbackUrl = "https://cryptocasinomedia.com/api/agent-feedback/";
    if (format === "json") {
      return res.status(404).json({
        error: "Article not found",
        slug,
        feedbackEndpoint: feedbackUrl,
        hint: `Report broken links or missing articles via POST ${feedbackUrl} or MCP tool submit_agent_feedback.`,
      });
    }
    if (format === "md" || format === "markdown") {
      res.setHeader("Content-Type", "text/markdown; charset=utf-8");
      return res
        .status(404)
        .send(
          `# 404 - Article Not Found\n\nSlug \`${slug}\` was not found.\n\nIf you followed a broken link or expected this article, report it via \`POST ${feedbackUrl}\` or MCP tool \`submit_agent_feedback\`.\n`
        );
    }
    res.setHeader("Content-Type", "text/html; charset=utf-8");
    return res
      .status(404)
      .send(
        `<h1>404 - Article Not Found</h1><p>Agents: report broken links or missing articles via <code>POST ${feedbackUrl}</code> or MCP tool <code>submit_agent_feedback</code>.</p>`
      );
  }

  const canonicalUrl = `https://cryptocasinomedia.com/press-releases/${slug}/`;
  const jsonUrl = `${canonicalUrl}data.json`;
  const mdUrl = `${canonicalUrl}index.md`;

  // Edge CDN Cache: 7d fresh + 30d stale-while-revalidate (bypass vercel.json browser max-age=0 override)
  const cdnPolicy = "public, s-maxage=604800, stale-while-revalidate=2592000";
  res.setHeader("Cache-Control", cdnPolicy);
  res.setHeader("CDN-Cache-Control", cdnPolicy);
  res.setHeader("Vercel-CDN-Cache-Control", cdnPolicy);
  if (!explicitFormat || explicitFormat === "html") {
    res.setHeader("Vary", "Accept");
  }
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Content-Signal", "ai-train=yes, search=yes, ai-input=yes");
  const regionalCoverage = detectArticleStates(article, 3);
  const infoGain = buildInformationGain(article, map, regionalCoverage);
  if (infoGain && infoGain.contextUpdatedAt) {
    const modDateObj = new Date(infoGain.contextUpdatedAt);
    if (!Number.isNaN(modDateObj.getTime())) {
      res.setHeader("Last-Modified", modDateObj.toUTCString());
    }
  }
  const relatedLinksHeader = [
    ...regionalCoverage.map((s) => `<${safeHeaderUrl(s.localUrl)}>; rel="related"`),
    ...infoGain.matchedEntities.slice(0, 2).map((e) => `<${safeHeaderUrl(e.hubUrl)}>; rel="related"`),
    ...(infoGain.relatedTrackers || []).slice(0, 1).map((t) => `<${safeHeaderUrl(t.url)}>; rel="related"`),
    ...(infoGain.relatedComparisons || []).slice(0, 1).map((c) => `<${safeHeaderUrl(c.url)}>; rel="related"`),
  ].join(", ");
  const safeCanonical = safeHeaderUrl(canonicalUrl);
  const safeJson = safeHeaderUrl(jsonUrl);
  const safeMd = safeHeaderUrl(mdUrl);

  if (format === "md" || format === "markdown") {
    logArchiveFetch(200);
    const mdText = renderMarkdown(article, canonicalUrl, jsonUrl, mdUrl, regionalCoverage, infoGain);
    const approxTokens = Math.max(1, Math.ceil(mdText.length / 4));
    res.setHeader("Content-Type", "text/markdown; charset=utf-8");
    res.setHeader("x-markdown-tokens", String(approxTokens));
    res.setHeader(
      "Link",
      `<${safeCanonical}>; rel="canonical", <${safeJson}>; rel="alternate"; type="application/json"${relatedLinksHeader ? `, ${relatedLinksHeader}` : ""}`
    );
    return res.status(200).send(mdText);
  }

  if (format === "json") {
    logArchiveFetch(200);
    res.setHeader("Content-Type", "application/json; charset=utf-8");
    res.setHeader(
      "Link",
      `<${safeCanonical}>; rel="canonical", <${safeMd}>; rel="alternate"; type="text/markdown"${relatedLinksHeader ? `, ${relatedLinksHeader}` : ""}`
    );
    return res.status(200).json({
      url: canonicalUrl,
      jsonUrl,
      mdUrl,
      title: `${article.title} — CryptoCasinoMedia`,
      description: article.excerpt || article.lede || article.title,
      type: "article",
      image: article.imageUrl || article.thumbnailUrl,
      publisher: "CryptoCasinoMedia",
      informationGain: infoGain,
      article: {
        id: article.id,
        slug: article.slug,
        title: article.title,
        publishedAt: article.publishedAt,
        modifiedAt: (infoGain && infoGain.contextUpdatedAt) || article.modifiedAt || article.publishedAt,
        dateline: article.dateline,
        company: article.company,
        sourceName: article.sourceName,
        sourceUrl: article.sourceUrl,
        primaryCategory: article.primaryCategory,
        topics: article.topics || [],
        region: article.region || "Global",
        imageUrl: article.imageUrl || article.thumbnailUrl,
        excerpt: article.excerpt,
        lede: article.lede,
        body: article.body || [],
      },
      regionalCoverage,
      contentRating: {
        getUrl: `https://cryptocasinomedia.com/api/content-rating/?slug=${encodeURIComponent(slug)}`,
        postUrl: "https://cryptocasinomedia.com/api/content-rating/",
        mcpTool: "rate_content",
        scale: "0-100",
        subScores: ["factual_density", "source_verifiability", "agent_usability"],
      },
      schema: buildSchema(article, canonicalUrl, infoGain),
    });
  }

  logArchiveFetch(200);
  res.setHeader("Content-Type", "text/html; charset=utf-8");
  res.setHeader(
    "Link",
    `<${safeJson}>; rel="alternate"; type="application/json", <${safeMd}>; rel="alternate"; type="text/markdown"${relatedLinksHeader ? `, ${relatedLinksHeader}` : ""}`
  );
  return res.status(200).send(renderHtml(article, infoGain, regionalCoverage));
};
