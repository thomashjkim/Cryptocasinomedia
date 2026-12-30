"use strict";

const fs = require("fs");
const path = require("path");

const BASE_URL = "https://cryptocasinomedia.com";
const DATA_DIR = path.join(process.cwd(), "data");
const DATASETS_DIR = path.join(process.cwd(), "index", "datasets");

let cachedArticles = null;
let cachedStateRegs = null;

function loadArticles() {
  if (cachedArticles) return cachedArticles;
  const masterPath = path.join(DATA_DIR, "articles_master.json");

  let master = [];
  const archive = [];
  if (fs.existsSync(masterPath)) {
    master = JSON.parse(fs.readFileSync(masterPath, "utf8"));
  }
  const seen = new Set(master.map((a) => a.slug));
  if (fs.existsSync(DATA_DIR)) {
    const archiveFiles = fs
      .readdirSync(DATA_DIR)
      .filter((f) => f.startsWith("articles_archive_") && f.endsWith(".json"))
      .sort();
    for (const file of archiveFiles) {
      const items = JSON.parse(fs.readFileSync(path.join(DATA_DIR, file), "utf8"));
      for (const item of items) {
        if (item.slug && !seen.has(item.slug)) {
          seen.add(item.slug);
          archive.push(item);
        }
      }
    }
  }

  const all = [...master, ...archive];
  all.sort((a, b) => new Date(b.publishedAt || 0) - new Date(a.publishedAt || 0));
  cachedArticles = { master, archive, all };
  return cachedArticles;
}

function summarizeArticle(a, { includeFullBody = false } = {}) {
  const slug = a.slug;
  const canonicalUrl = `${BASE_URL}/press-releases/${slug}/`;
  const summary = {
    title: a.title,
    slug,
    publishedAt: a.publishedAt,
    category: a.primaryCategory || null,
    sections: Array.isArray(a.sections) ? a.sections : undefined,
    company: a.company || null,
    sourceName: a.sourceName || null,
    excerpt: a.excerpt || null,
    imageUrl: a.imageUrl || (a.image && a.image.url) || null,
    url: canonicalUrl,
    jsonUrl: `${canonicalUrl}data.json`,
    mdUrl: `${canonicalUrl}index.md`,
  };
  if (includeFullBody) {
    return {
      ...a,
      ...summary,
    };
  }
  return summary;
}

function searchArticles({
  query = "",
  category = "",
  source = "",
  state = "",
  since = "",
  limit = 10,
  offset = 0,
  format = "compact",
} = {}) {
  const { all } = loadArticles();
  const q = String(query || "").trim().toLowerCase();
  const cat = String(category || "").trim().toLowerCase();
  const src = String(source || "").trim().toLowerCase();
  const st = String(state || "").trim();
  const sinceDate = since ? new Date(since) : null;
  const validSince = sinceDate && !Number.isNaN(sinceDate.getTime()) ? sinceDate.getTime() : null;

  const safeLimit = Math.min(Math.max(parseInt(limit, 10) || 10, 1), 50);
  const safeOffset = Math.max(parseInt(offset, 10) || 0, 0);

  let results = all;
  let matchedStateMeta = null;
  if (st) {
    const stateMatch = resolveStateRule(st);
    if (!stateMatch) {
      return {
        query: q || null,
        category: cat || null,
        source: src || null,
        state: st,
        since: validSince !== null ? new Date(validSince).toISOString() : null,
        totalMatches: 0,
        limit: safeLimit,
        offset: safeOffset,
        returned: 0,
        hasMore: false,
        nextOffset: null,
        articles: [],
      };
    }
    matchedStateMeta = {
      stateCode: stateMatch.state_code,
      stateName: stateMatch.state_name,
      localUrl: `${BASE_URL}/local/${stateMatch.slug}/`,
    };
    const { bySlug } = getStateArticleIndex();
    const list = bySlug.get(stateMatch.slug) || [];
    results = list.map((entry) => entry.article);
  }
  if (cat) {
    results = results.filter(
      (a) =>
        (a.primaryCategory || "").toLowerCase() === cat ||
        (Array.isArray(a.sections) && a.sections.some((s) => String(s).toLowerCase() === cat))
    );
  }
  if (src) {
    results = results.filter(
      (a) =>
        (a.sourceName || "").toLowerCase().includes(src) ||
        (a.company || "").toLowerCase().includes(src)
    );
  }
  if (validSince !== null) {
    results = results.filter((a) => new Date(a.publishedAt || 0).getTime() >= validSince);
  }
  if (q) {
    const rawTokens = q
      .split(/\s+/)
      .map((t) => t.replace(/[^a-z0-9-]/g, ""))
      .filter((t) => t.length >= 2);
    const stemToken = (t) => (t.length > 4 && t.endsWith("s") ? t.slice(0, -1) : t);
    const tokens = rawTokens.map(stemToken);

    const scored = [];
    for (const a of results) {
      const titleLower = String(a.title || "").toLowerCase();
      const hay = [
        a.title,
        a.excerpt,
        a.company,
        a.sourceName,
        ...(Array.isArray(a.topics) ? a.topics : []),
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();

      if (hay.includes(q)) {
        scored.push({ a, score: 100 });
        continue;
      }
      if (tokens.length > 1) {
        let matched = 0;
        let titleHits = 0;
        for (const tok of tokens) {
          if (hay.includes(tok)) {
            matched += 1;
            if (titleLower.includes(tok)) titleHits += 1;
          }
        }
        if (matched === tokens.length) {
          scored.push({ a, score: 50 + titleHits * 10 });
        } else if (tokens.length >= 2 && matched >= Math.max(2, tokens.length - 1)) {
          scored.push({ a, score: 20 + matched * 5 + titleHits * 5 });
        }
      }
    }
    if (scored.length === 0 && tokens.length >= 2) {
      const generic = new Set(["program", "casino", "casinos", "news", "update", "report", "2024", "2025", "2026"]);
      const specific = tokens.filter((t) => !generic.has(t));
      const fallbackTokens = specific.length > 0 ? specific : tokens;
      for (const a of results) {
        const hay = [
          a.title,
          a.excerpt,
          a.lede,
          a.company,
          a.sourceName,
          ...(Array.isArray(a.topics) ? a.topics : []),
        ]
          .filter(Boolean)
          .join(" ")
          .toLowerCase();
        let hits = 0;
        for (const tok of fallbackTokens) {
          if (hay.includes(tok)) hits += 1;
        }
        if (hits > 0) scored.push({ a, score: 10 * hits });
      }
    }
    scored.sort((x, y) => {
      if (y.score !== x.score) return y.score - x.score;
      return String(y.a.publishedAt || "").localeCompare(String(x.a.publishedAt || ""));
    });
    results = scored.map((s) => s.a);
  }

  const totalMatches = results.length;
  const sliced = results.slice(safeOffset, safeOffset + safeLimit);
  const includeFullBody = String(format).toLowerCase() === "full";
  return {
    query: q || null,
    category: cat || null,
    source: src || null,
    ...(matchedStateMeta ? { state: matchedStateMeta } : {}),
    since: validSince !== null ? new Date(validSince).toISOString() : null,
    totalMatches,
    limit: safeLimit,
    offset: safeOffset,
    returned: sliced.length,
    hasMore: safeOffset + sliced.length < totalMatches,
    nextOffset: safeOffset + sliced.length < totalMatches ? safeOffset + sliced.length : null,
    articles: sliced.map((a) => summarizeArticle(a, { includeFullBody })),
  };
}

function getArticleBySlug(slug) {
  const cleanSlug = String(slug || "").trim().replace(/^\/+|\/+$/g, "");
  if (!cleanSlug) return null;
  const { all } = loadArticles();
  const article = all.find((a) => a.slug === cleanSlug);
  if (!article) return null;
  return summarizeArticle(article, { includeFullBody: true });
}

function computeNewsroomMetrics() {
  const { master, archive, all } = loadArticles();
  const categoryCounts = {};
  const sourceCounts = {};
  for (const a of all) {
    const cat = a.primaryCategory || "uncategorized";
    categoryCounts[cat] = (categoryCounts[cat] || 0) + 1;
    const src = a.sourceName || a.company || "Other";
    sourceCounts[src] = (sourceCounts[src] || 0) + 1;
  }
  const topSources = Object.entries(sourceCounts)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 10)
    .map(([source, count]) => ({ source, count }));

  return {
    publisher: "CryptoCasinoMedia",
    website: BASE_URL,
    mcpRegistryName: "com.cryptocasinomedia/newsroom",
    totalArticles: all.length,
    activeEditorialArticles: master.length,
    historicalWireArchiveArticles: archive.length,
    categoryBreakdown: categoryCounts,
    topSources,
    discovery: {
      restApiRoot: `${BASE_URL}/api/v1/`,
      selfRegisterKey: `${BASE_URL}/api/v1/keys/`,
      developerPortal: `${BASE_URL}/developers/`,
      a2aAgentCard: `${BASE_URL}/.well-known/agent.json`,
      openApiSpec: `${BASE_URL}/openapi.json`,
      jsonFeedsSitemap: `${BASE_URL}/sitemaps/json-feeds.xml`,
      markdownFeedsSitemap: `${BASE_URL}/sitemaps/markdown-feeds.xml`,
      feedbackEndpoint: `${BASE_URL}/api/agent-feedback/`,
      llmsTxt: `${BASE_URL}/llms.txt`,
    },
    latestHeadlines: all.slice(0, 5).map((a) => ({
      title: a.title,
      slug: a.slug,
      publishedAt: a.publishedAt,
      category: a.primaryCategory,
      url: `${BASE_URL}/press-releases/${a.slug}/`,
      jsonUrl: `${BASE_URL}/press-releases/${a.slug}/data.json`,
      mdUrl: `${BASE_URL}/press-releases/${a.slug}/index.md`,
    })),
  };
}

function computeIndustryStatistics(dataset = "overview") {
  const { all } = loadArticles();
  const total = all.length;
  const ds = String(dataset || "overview").toLowerCase();
  const catCounts = {};
  const srcCounts = {};
  const monthly = {};

  const paymentRules = [
    ["Bitcoin / BTC", /\b(bitcoin|btc)\b/i],
    ["Stablecoins (USDC / USDT)", /\b(stablecoin|stablecoins|usdc|usdt|tether|pyusd)\b/i],
    ["Ethereum / ETH", /\b(ethereum|eth)\b/i],
    ["Solana / SOL", /\b(solana|sol)\b/i],
    ["Layer-2 / Rollups", /\b(layer-?2|arbitrum|polygon|optimism|base chain|lightning network)\b/i],
    ["KYC / AML / Compliance", /\b(kyc|aml|anti-money laundering|know your customer|geofencing)\b/i],
  ];
  const regRules = [
    ["US State Regulators", /\b(new jersey|pennsylvania|michigan|ohio|massachusetts|illinois|california|new york|cftc|sec)\b/i],
    ["UK Gambling Commission (UKGC)", /\b(ukgc|uk gambling commission)\b/i],
    ["Malta Gaming Authority (MGA)", /\b(mga|malta gaming authority)\b/i],
    ["Curacao (GCB / LOK)", /\b(curacao|curaçao|gcb|gaming control board)\b/i],
    ["EU MiCA & European Compliance", /\b(mica|markets in crypto-assets|european union|esma)\b/i],
    ["Brazil / LATAM", /\b(brazil|spa|latam|colombia|argentina|peru)\b/i],
    ["Sweepstakes & Dual-Currency", /\b(sweepstakes|social casino|gold coins|sweeps coins)\b/i],
  ];
  const opRules = [
    ["Stake", /\bstake(?:\.com|\.us)?\b/i],
    ["BetMGM", /\bbetmgm\b/i],
    ["DraftKings", /\bdraftkings\b/i],
    ["FanDuel", /\bfanduel\b/i],
    ["Pragmatic Play", /\bpragmatic play\b/i],
    ["Evolution", /\bevolution gaming|\bevolution\b/i],
    ["Soft2Bet", /\bsoft2bet\b/i],
    ["Kalshi", /\bkalshi\b/i],
    ["Polymarket", /\bpolymarket\b/i],
    ["Bet365", /\bbet365\b/i],
  ];

  const paymentCounts = Object.fromEntries(paymentRules.map(([k]) => [k, 0]));
  const regCounts = Object.fromEntries(regRules.map(([k]) => [k, 0]));
  const opCounts = Object.fromEntries(opRules.map(([k]) => [k, 0]));
  const opLeadBodyCounts = Object.fromEntries(opRules.map(([k]) => [k, 0]));

  for (const a of all) {
    const cat = a.primaryCategory || "other";
    catCounts[cat] = (catCounts[cat] || 0) + 1;
    const src = a.sourceName || a.company || "Other";
    srcCounts[src] = (srcCounts[src] || 0) + 1;
    const ym = String(a.publishedAt || "").slice(0, 7);
    if (/^\d{4}-\d{2}$/.test(ym)) {
      if (!monthly[ym]) monthly[ym] = { total: 0 };
      monthly[ym].total += 1;
      monthly[ym][cat] = (monthly[ym][cat] || 0) + 1;
    }
    if (ds !== "overview" && ds !== "monthly_trends") {
      const headlineExcerpt = `${a.title || ""} ${a.excerpt || ""}`;
      const txt = `${headlineExcerpt} ${Array.isArray(a.body) ? a.body.slice(0, 3).join(" ") : ""}`;
      if (ds === "payment_rails") {
        for (const [k, rx] of paymentRules) if (rx.test(txt)) paymentCounts[k] += 1;
      } else if (ds === "regulation") {
        for (const [k, rx] of regRules) if (rx.test(txt)) regCounts[k] += 1;
      } else if (ds === "operators") {
        for (const [k, rx] of opRules) {
          if (rx.test(headlineExcerpt)) opCounts[k] += 1;
          if (rx.test(txt)) opLeadBodyCounts[k] += 1;
        }
      }
    }
  }

  const recentMonths = Object.keys(monthly).sort().slice(-12);
  const baseMeta = {
    publisher: "CryptoCasinoMedia",
    dataset: ds,
    totalArticlesAnalyzed: total,
    datasetUrls: {
      hub: `${BASE_URL}/datasets/`,
      monthlyTrends: `${BASE_URL}/datasets/igaming-market-trends/`,
      regulation: `${BASE_URL}/datasets/us-global-regulation/`,
      paymentRails: `${BASE_URL}/datasets/crypto-payment-rails/`,
      operators: `${BASE_URL}/datasets/operator-momentum/`,
    },
  };

  let dataPayload = {};
  if (ds === "monthly_trends") {
    dataPayload = { monthlyTrends: recentMonths.map((m) => ({ month: m, ...monthly[m] })) };
  } else if (ds === "payment_rails") {
    dataPayload = { paymentRailsMentions: paymentCounts };
  } else if (ds === "regulation") {
    dataPayload = { regulatoryJurisdictionMentions: regCounts };
  } else if (ds === "operators") {
    dataPayload = {
      operatorCoverageMentions: opCounts,
      operatorCoverageMentionsLeadBody: opLeadBodyCounts,
      metricDefinition:
        "operatorCoverageMentions counts unique articles matching in title+excerpt (aligned with get_company_intelligence and compare_entities). operatorCoverageMentionsLeadBody counts title+excerpt+first 3 body paragraphs.",
    };
  } else {
    dataPayload = {
      verticalShares: Object.entries(catCounts)
        .sort((a, b) => b[1] - a[1])
        .map(([category, count]) => ({
          category,
          count,
          sharePct: Number(((count * 100) / total).toFixed(2)),
        })),
      topSources: Object.entries(srcCounts)
        .sort((a, b) => b[1] - a[1])
        .slice(0, 10)
        .map(([source, count]) => ({ source, count })),
    };
  }

  return { ...baseMeta, ...dataPayload };
}

function loadUsStateRegulations({ state = "", sweepstakes = "", onlineCasino = "" } = {}) {
  if (!cachedStateRegs) {
    const regPath = path.join(DATA_DIR, "us_state_regulations.json");
    if (fs.existsSync(regPath)) {
      const raw = JSON.parse(fs.readFileSync(regPath, "utf8"));
      cachedStateRegs = Object.values(raw).sort((a, b) =>
        String(a.state_name || "").localeCompare(String(b.state_name || ""))
      );
    } else {
      cachedStateRegs = [];
    }
  }

  let rows = cachedStateRegs;
  const st = String(state || "").trim().toLowerCase();
  const sw = String(sweepstakes || "").trim().toLowerCase();
  const oc = String(onlineCasino || "").trim().toLowerCase();

  if (st) {
    rows = rows.filter(
      (r) =>
        String(r.state_code || "").toLowerCase() === st ||
        String(r.slug || "").toLowerCase() === st ||
        String(r.state_name || "").toLowerCase().includes(st)
    );
  }
  if (sw) {
    rows = rows.filter((r) => String(r.sweepstakes_status || "").toLowerCase().includes(sw));
  }
  if (oc) {
    rows = rows.filter((r) => String(r.online_casino_status || "").toLowerCase().includes(oc));
  }

  return rows.map((r) => ({
    ...r,
    guideUrl: `${BASE_URL}/sweepstakes/${r.slug}/`,
    jsonUrl: `${BASE_URL}/sweepstakes/${r.slug}/data.json`,
    mdUrl: `${BASE_URL}/sweepstakes/${r.slug}/index.md`,
  }));
}

const DATASET_SLUGS = new Map([
  ["overview", ""],
  ["igaming-market-trends", "igaming-market-trends"],
  ["us-global-regulation", "us-global-regulation"],
  ["crypto-payment-rails", "crypto-payment-rails"],
  ["operator-momentum", "operator-momentum"],
]);

function loadBenchmarkDataset(slug = "overview") {
  const key = String(slug || "overview").trim().toLowerCase().replace(/^\/+|\/+$/g, "");
  if (!DATASET_SLUGS.has(key)) return null;
  const sub = DATASET_SLUGS.get(key);
  const filePath = sub
    ? path.join(DATASETS_DIR, sub, "data.json")
    : path.join(DATASETS_DIR, "data.json");
  if (fs.existsSync(filePath)) {
    return JSON.parse(fs.readFileSync(filePath, "utf8"));
  }
  const fallbackMap = {
    overview: "overview",
    "igaming-market-trends": "monthly_trends",
    "us-global-regulation": "regulation",
    "crypto-payment-rails": "payment_rails",
    "operator-momentum": "operators",
  };
  return computeIndustryStatistics(fallbackMap[key] || "overview");
}

function listBenchmarkDatasets() {
  return [
    {
      id: "overview",
      title: "iGaming & Crypto Casino Industry Overview",
      apiEndpoint: `${BASE_URL}/api/v1/datasets/overview/`,
      publicJsonUrl: `${BASE_URL}/datasets/data.json`,
      publicHtmlUrl: `${BASE_URL}/datasets/`,
    },
    {
      id: "igaming-market-trends",
      title: "Monthly Publication Volume & Vertical Mix",
      apiEndpoint: `${BASE_URL}/api/v1/datasets/igaming-market-trends/`,
      publicJsonUrl: `${BASE_URL}/datasets/igaming-market-trends/data.json`,
      publicHtmlUrl: `${BASE_URL}/datasets/igaming-market-trends/`,
    },
    {
      id: "us-global-regulation",
      title: "US 51-Jurisdiction & Global Regulatory Momentum",
      apiEndpoint: `${BASE_URL}/api/v1/datasets/us-global-regulation/`,
      publicJsonUrl: `${BASE_URL}/datasets/us-global-regulation/data.json`,
      publicHtmlUrl: `${BASE_URL}/datasets/us-global-regulation/`,
    },
    {
      id: "crypto-payment-rails",
      title: "Crypto Payment Rails & Stablecoin Adoption",
      apiEndpoint: `${BASE_URL}/api/v1/datasets/crypto-payment-rails/`,
      publicJsonUrl: `${BASE_URL}/datasets/crypto-payment-rails/data.json`,
      publicHtmlUrl: `${BASE_URL}/datasets/crypto-payment-rails/`,
    },
    {
      id: "operator-momentum",
      title: "Operator, Platform & Supplier Coverage Momentum",
      apiEndpoint: `${BASE_URL}/api/v1/datasets/operator-momentum/`,
      publicJsonUrl: `${BASE_URL}/datasets/operator-momentum/data.json`,
      publicHtmlUrl: `${BASE_URL}/datasets/operator-momentum/`,
    },
  ];
}

const STATE_REGULATOR_RX = {
  NJ: /\b(?:NJ\s*DGE|New Jersey Division of Gaming Enforcement)\b/i,
  MI: /\b(?:MGCB|Michigan Gaming Control Board)\b/i,
  PA: /\b(?:PGCB|Pennsylvania Gaming Control Board)\b/i,
  CA: /\b(?:CGCC|California Gambling Control Commission)\b/i,
  NY: /\b(?:NYSGC|New York State Gaming Commission)\b/i,
  NV: /\b(?:Nevada Gaming Control Board|Nevada Gaming Commission)\b/i,
  IL: /\b(?:Illinois Gaming Board)\b/i,
  MA: /\b(?:Massachusetts Gaming Commission)\b/i,
  IN: /\b(?:Indiana Gaming Commission)\b/i,
  OH: /\b(?:Ohio Casino Control Commission)\b/i,
  VA: /\b(?:Virginia Lottery)\b/i,
  CT: /\b(?:Connecticut Department of Consumer Protection)\b/i,
  CO: /\b(?:Colorado Division of Gaming)\b/i,
  AZ: /\b(?:Arizona Department of Gaming)\b/i,
};

const WIRE_DATELINE_RE =
  /^(?:[A-Z][A-Za-z.\s,'-]{1,42},?\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z.]*\s+\d{1,2}(?:,\s*\d{4})?\s*(?:\/[A-Za-z0-9\s-]+\/|—|–|--|-)\s*|[A-Z][A-Z\s.,'-]{2,36}\s*(?:—|–|--)\s*)/;

let cachedStateRules = null;
let cachedStateArticleIndex = null;

function stripWireDateline(text) {
  return String(text || "").replace(WIRE_DATELINE_RE, "").trim();
}

function getStateRules() {
  if (cachedStateRules) return cachedStateRules;
  const regs = loadUsStateRegulations();
  cachedStateRules = regs.map((r) => {
    const escaped = String(r.state_name || "").replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    let nameRx;
    if (r.state_code === "WA") {
      nameRx = /\bWashington(?!,?\s*D\.?C\.?)\b/i;
    } else if (r.state_code === "DC") {
      nameRx = /\b(?:District of Columbia|Washington,?\s*D\.?C\.?)\b/i;
    } else {
      nameRx = new RegExp(`\\b${escaped}\\b`, "i");
    }
    return {
      ...r,
      nameRx,
      regRx: STATE_REGULATOR_RX[r.state_code] || null,
      minScore: r.state_code === "NY" ? 3 : 2,
    };
  });
  return cachedStateRules;
}

function resolveStateRule(query) {
  const q = String(query || "").trim().toLowerCase();
  if (!q) return null;
  const rules = getStateRules();
  return (
    rules.find(
      (r) =>
        String(r.state_code || "").toLowerCase() === q ||
        String(r.slug || "").toLowerCase() === q ||
        String(r.state_name || "").toLowerCase() === q
    ) ||
    rules.find((r) => String(r.state_name || "").toLowerCase().includes(q)) ||
    null
  );
}

function scoreArticleForState(article, rule) {
  const title = String(article.title || "");
  const excerpt = String(article.excerpt || article.lede || "");
  const topics = Array.isArray(article.topics) ? article.topics.join(" ") : "";
  const bodyArr = Array.isArray(article.body) ? article.body.slice(0, 6) : [];
  const cleanedBody = bodyArr.map((p, idx) => (idx === 0 ? stripWireDateline(p) : String(p || ""))).join(" ");

  let score = 0;
  if (rule.nameRx.test(title)) score += 6;
  if (rule.nameRx.test(excerpt) || rule.nameRx.test(topics)) score += 3;
  if (rule.regRx && (rule.regRx.test(title) || rule.regRx.test(excerpt) || rule.regRx.test(cleanedBody))) {
    score += 4;
  }
  if (rule.nameRx.test(cleanedBody)) score += 2;
  return score;
}

function getStateArticleIndex() {
  if (cachedStateArticleIndex) return cachedStateArticleIndex;
  const rules = getStateRules();
  const { all } = loadArticles();
  const bySlug = new Map(rules.map((r) => [r.slug, []]));

  for (const a of all) {
    const title = String(a.title || "");
    const excerpt = String(a.excerpt || a.lede || "");
    const topics = Array.isArray(a.topics) ? a.topics.join(" ") : "";
    const bodyArr = Array.isArray(a.body) ? a.body.slice(0, 6) : [];
    const cleanedBody = bodyArr.map((p, idx) => (idx === 0 ? stripWireDateline(p) : String(p || ""))).join(" ");

    for (const rule of rules) {
      let score = 0;
      if (rule.nameRx.test(title)) score += 6;
      if (rule.nameRx.test(excerpt) || rule.nameRx.test(topics)) score += 3;
      if (rule.regRx && (rule.regRx.test(title) || rule.regRx.test(excerpt) || rule.regRx.test(cleanedBody))) {
        score += 4;
      }
      if (rule.nameRx.test(cleanedBody)) score += 2;

      if (score >= rule.minScore) {
        bySlug.get(rule.slug).push({ score, article: a });
      }
    }
  }

  for (const [slug, arr] of bySlug.entries()) {
    arr.sort(
      (x, y) =>
        y.score - x.score ||
        new Date(y.article.publishedAt || 0) - new Date(x.article.publishedAt || 0)
    );
  }

  cachedStateArticleIndex = { bySlug };
  return cachedStateArticleIndex;
}

function detectArticleStates(article, maxStates = 3) {
  if (!article) return [];
  const rules = getStateRules();
  const matches = [];
  for (const rule of rules) {
    const score = scoreArticleForState(article, rule);
    if (score >= rule.minScore) {
      matches.push({
        stateCode: rule.state_code,
        stateName: rule.state_name,
        slug: rule.slug,
        score,
        localUrl: `${BASE_URL}/local/${rule.slug}/`,
        localJsonUrl: `${BASE_URL}/local/${rule.slug}/data.json`,
        localMdUrl: `${BASE_URL}/local/${rule.slug}/index.md`,
        sweepstakesUrl: `${BASE_URL}/sweepstakes/${rule.slug}/`,
      });
    }
  }
  matches.sort((a, b) => b.score - a.score);
  return matches.slice(0, maxStates);
}

function getLocalMarketIntelligence(stateQuery = "", { limit = 15 } = {}) {
  const { bySlug } = getStateArticleIndex();
  const rules = getStateRules();
  const safeLimit = Math.min(Math.max(parseInt(limit, 10) || 15, 1), 50);

  if (!String(stateQuery || "").trim()) {
    const markets = rules.map((r) => {
      const entries = bySlug.get(r.slug) || [];
      return {
        stateCode: r.state_code,
        stateName: r.state_name,
        slug: r.slug,
        onlineCasinoStatus: r.online_casino_status,
        sportsBettingStatus: r.sports_betting_status,
        sweepstakesStatus: r.sweepstakes_status,
        matchedArticleCount: entries.length,
        latestPublishedAt: entries[0] ? entries[0].article.publishedAt : null,
        localUrl: `${BASE_URL}/local/${r.slug}/`,
        localJsonUrl: `${BASE_URL}/local/${r.slug}/data.json`,
        localMdUrl: `${BASE_URL}/local/${r.slug}/index.md`,
        sweepstakesUrl: `${BASE_URL}/sweepstakes/${r.slug}/`,
        apiUrl: `${BASE_URL}/api/v1/local/${r.slug}/`,
      };
    });
    return {
      totalJurisdictions: markets.length,
      localHubUrl: `${BASE_URL}/local/`,
      localHubJsonUrl: `${BASE_URL}/local/data.json`,
      localHubMdUrl: `${BASE_URL}/local/index.md`,
      markets,
    };
  }

  const rule = resolveStateRule(stateQuery);
  if (!rule) return null;
  const entries = bySlug.get(rule.slug) || [];
  const categoryBreakdown = {};
  for (const e of entries) {
    const cat = e.article.primaryCategory || "other";
    categoryBreakdown[cat] = (categoryBreakdown[cat] || 0) + 1;
  }

  return {
    state: {
      stateCode: rule.state_code,
      stateName: rule.state_name,
      slug: rule.slug,
      onlineCasinoStatus: rule.online_casino_status,
      sportsBettingStatus: rule.sports_betting_status,
      sweepstakesStatus: rule.sweepstakes_status,
      cryptoGamblingNotes: rule.crypto_gambling_notes,
      regulator: rule.regulator,
      primaryStatute: rule.primary_statute,
      lastVerified: rule.last_verified,
    },
    regionalCorpusStats: {
      matchedArticleCount: entries.length,
      categoryBreakdown,
      latestPublishedAt: entries[0] ? entries[0].article.publishedAt : null,
    },
    relatedPressReleases: entries.slice(0, safeLimit).map((e) => ({
      relevanceScore: e.score,
      ...summarizeArticle(e.article),
    })),
    endpoints: {
      localHtmlUrl: `${BASE_URL}/local/${rule.slug}/`,
      localJsonUrl: `${BASE_URL}/local/${rule.slug}/data.json`,
      localMdUrl: `${BASE_URL}/local/${rule.slug}/index.md`,
      sweepstakesUrl: `${BASE_URL}/sweepstakes/${rule.slug}/`,
      articlesApiFilterUrl: `${BASE_URL}/api/v1/articles/?state=${rule.state_code}`,
    },
  };
}

const NLWEB_STOPWORDS = new Set([
  "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for", "from",
  "how", "i", "in", "is", "it", "legal", "of", "on", "or", "recent", "status", "tell",
  "the", "to", "what", "when", "where", "which", "who", "why", "with", "me", "about",
]);

function answerNlwebQuery(rawQuery, { limit = 5 } = {}) {
  const q = String(rawQuery || "").trim();
  const safeLimit = Math.min(Math.max(parseInt(limit, 10) || 5, 1), 20);
  const allRegs = loadUsStateRegulations();
  const qLower = q.toLowerCase();

  // Match any US state mentioned in natural-language query
  const matchedStates = allRegs.filter((r) => {
    const name = String(r.state_name || "").toLowerCase();
    const code = String(r.state_code || "").toLowerCase();
    return (name && qLower.includes(name)) || (code && new RegExp(`\\b${code}\\b`, "i").test(q));
  });

  // Search articles: exact phrase first, then keyword intersection fallback, then state-matched corpus synergy
  let articleSearch = searchArticles({ query: q, limit: safeLimit });
  if (articleSearch.totalMatches === 0 && matchedStates.length === 1) {
    const localIntel = getLocalMarketIntelligence(matchedStates[0].state_code, { limit: safeLimit });
    if (localIntel && localIntel.relatedPressReleases.length > 0) {
      articleSearch = {
        query: q,
        stateSynergy: matchedStates[0].state_code,
        totalMatches: localIntel.regionalCorpusStats.matchedArticleCount,
        returned: localIntel.relatedPressReleases.length,
        articles: localIntel.relatedPressReleases,
      };
    }
  }
  if (articleSearch.totalMatches === 0 && q) {
    const keywords = qLower
      .replace(/[^a-z0-9\s-]/g, " ")
      .split(/\s+/)
      .filter((w) => w.length >= 3 && !NLWEB_STOPWORDS.has(w));
    if (keywords.length > 0) {
      const { all } = loadArticles();
      const scored = [];
      for (const a of all) {
        const hay = [a.title, a.excerpt, a.company, a.sourceName, ...(Array.isArray(a.topics) ? a.topics : [])]
          .filter(Boolean)
          .join(" ")
          .toLowerCase();
        let hits = 0;
        for (const kw of keywords) {
          if (hay.includes(kw)) hits += 1;
        }
        if (hits > 0) scored.push({ hits, a });
      }
      scored.sort((x, y) => y.hits - x.hits);
      articleSearch = {
        query: q,
        keywordsUsed: keywords,
        totalMatches: scored.length,
        returned: Math.min(scored.length, safeLimit),
        articles: scored.slice(0, safeLimit).map((x) => summarizeArticle(x.a)),
      };
    }
  }

  const wantsStats = /\b(stat|stats|benchmark|dataset|share|adoption|percent|trend|market size)\b/i.test(q);
  const overviewStats = wantsStats ? loadBenchmarkDataset("overview") : null;
  const localMarketHubs = matchedStates.slice(0, 3).map((s) => ({
    stateCode: s.state_code,
    stateName: s.state_name,
    localUrl: `${BASE_URL}/local/${s.slug}/`,
    localJsonUrl: `${BASE_URL}/local/${s.slug}/data.json`,
    localMdUrl: `${BASE_URL}/local/${s.slug}/index.md`,
    sweepstakesUrl: s.guideUrl,
  }));

  return {
    "@context": "https://schema.org",
    "@type": "Answer",
    protocol: "NLWeb",
    query: q,
    publisher: "CryptoCasinoMedia",
    matchedStateRegulations: matchedStates.slice(0, 5),
    localMarketHubs,
    matchedArticlesTotal: articleSearch.totalMatches,
    articles: articleSearch.articles,
    ...(overviewStats ? { industryBenchmarks: overviewStats } : {}),
    citations: [
      ...matchedStates.slice(0, 3).map((s) => ({ title: `${s.state_name} Local Market Hub`, url: `${BASE_URL}/local/${s.slug}/`, mdUrl: `${BASE_URL}/local/${s.slug}/index.md`, jsonUrl: `${BASE_URL}/local/${s.slug}/data.json` })),
      ...matchedStates.slice(0, 3).map((s) => ({ title: `${s.state_name} Sweepstakes & iGaming Status`, url: s.guideUrl })),
      ...articleSearch.articles.slice(0, safeLimit).map((a) => ({ title: a.title, url: a.url, mdUrl: a.mdUrl, jsonUrl: a.jsonUrl })),
    ],
    endpoints: {
      restApiRoot: `${BASE_URL}/api/v1/`,
      localMarketsApi: `${BASE_URL}/api/v1/local/`,
      selfRegisterKey: `${BASE_URL}/api/v1/keys/`,
      mcpServer: `${BASE_URL}/api/mcp/`,
      datasetsHub: `${BASE_URL}/datasets/`,
    },
  };
}

module.exports = {
  BASE_URL,
  DATASET_SLUGS,
  loadArticles,
  summarizeArticle,
  searchArticles,
  getArticleBySlug,
  computeNewsroomMetrics,
  computeIndustryStatistics,
  loadUsStateRegulations,
  loadBenchmarkDataset,
  listBenchmarkDatasets,
  detectArticleStates,
  getLocalMarketIntelligence,
  answerNlwebQuery,
};
