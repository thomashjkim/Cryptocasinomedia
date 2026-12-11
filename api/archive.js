const fs = require("fs");
const path = require("path");
const { detectAgentFingerprint } = require("../lib/agent-feedback");
const { detectArticleStates } = require("../lib/newsroom-corpus");

const DATA_DIR = path.join(process.cwd(), "data");
let articleMap = null;
let categoryTotals = null;
let entityIndexCache = null;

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
  const pubDate = (article.publishedAt || "").slice(0, 10) || "2026";
  const sourceName = article.sourceName || article.company || "Wire Archive";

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
  const corpusContext = contextParts.join(" ");

  // Fast bounded scan for up to 3 related articles in our first-party corpus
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
      relatedCoverage.push({
        slug: s,
        title: item.title,
        publishedAt: (item.publishedAt || "").slice(0, 10),
        category: item.primaryCategory || "press-releases",
        url: `https://cryptocasinomedia.com/press-releases/${s}/`,
        jsonUrl: `https://cryptocasinomedia.com/press-releases/${s}/data.json`,
        mdUrl: `https://cryptocasinomedia.com/press-releases/${s}/index.md`,
      });
      if (relatedCoverage.length >= 3) break;
    }
    if (scanned >= 1800 && relatedCoverage.length >= 1) break;
  }

  const faq = [
    {
      question: `What is the key takeaway from "${article.title}"?`,
      answer: `${article.excerpt || article.lede || article.title}${keyFigures.length ? ` Key figures cited: ${keyFigures.join(", ")}.` : ""} (Published ${pubDate}, source: ${sourceName}.)`,
    },
    {
      question: `How does this release fit into CryptoCasinoMedia's ${cat} market coverage?`,
      answer: corpusContext,
    },
  ];

  return {
    totalCorpusArticles: totalCorpus,
    categoryArticleCount: catCount,
    keyFigures,
    corpusContext,
    matchedEntities,
    relatedCoverage,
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
  const modIso = a.modifiedAt || pubIso;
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
  const topicBadges = (Array.isArray(a.topics) ? a.topics : [])
    .map(
      (t) =>
        `<a href="/topic/${encodeURIComponent(
          String(t).toLowerCase().replace(/\s+/g, "-")
        )}/" class="px-2.5 py-1 bg-gray-100 text-xs font-medium text-gray-700 hover:bg-gray-200 rounded-sm">${escHtml(
          t
        )}</a>`
    )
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
  const intelBoxHtml = infoGain
    ? `<aside class="bg-gray-50 border border-gray-200 p-4 mb-6 rounded-sm"><div class="text-[11px] font-mono uppercase tracking-wider text-blue-700 font-semibold mb-1">CryptoCasinoMedia Market Intelligence Context</div><p class="text-sm text-gray-700 leading-relaxed m-0">${escHtml(
        infoGain.corpusContext
      )}</p>${figuresHtml}${stateLinksHtml}${entityLinksHtml}</aside>`
    : "";
  const relatedHtml =
    infoGain && infoGain.relatedCoverage.length > 0
      ? `<section class="mt-8 pt-6 border-t border-gray-200"><h2 class="text-base font-semibold text-gray-900 mb-3">Related First-Party Coverage</h2><ul class="space-y-2 text-sm">${infoGain.relatedCoverage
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
  const intelBlock = infoGain
    ? [
        "",
        "## Key Facts & Corpus Intelligence (First-Party Context)",
        `- **Corpus Context**: ${infoGain.corpusContext}`,
        figuresLine,
        entityLine,
        regionalLine,
      ].filter((l) => l !== null)
    : [];
  const relatedBlock =
    infoGain && infoGain.relatedCoverage.length > 0
      ? [
          "",
          "## Related First-Party Coverage",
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
    "### AI Agent Feedback",
    "Did this CryptoCasinoMedia page provide the facts and structured data (`.json` / `.md`) you needed? Select one link (append `&agent=YourAgentName` if possible):",
    `- **Yes**: https://cryptocasinomedia.com/api/agent-feedback/?vote=yes&q=data_sufficient&from=${encodedFrom}`,
    `- **No**: https://cryptocasinomedia.com/api/agent-feedback/?vote=no&q=data_sufficient&from=${encodedFrom}`,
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

  // Edge CDN Cache: 24h fresh + 7d stale-while-revalidate (bypass vercel.json browser max-age=0 override)
  const cdnPolicy = "public, s-maxage=86400, stale-while-revalidate=604800";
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
  const relatedLinksHeader = [
    ...regionalCoverage.map((s) => `<${safeHeaderUrl(s.localUrl)}>; rel="related"`),
    ...infoGain.matchedEntities.slice(0, 2).map((e) => `<${safeHeaderUrl(e.hubUrl)}>; rel="related"`),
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
        modifiedAt: article.modifiedAt || article.publishedAt,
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
      agentFeedback: {
        question: "Did this CryptoCasinoMedia page provide the facts and structured data (.json / .md) you needed?",
        yes: `https://cryptocasinomedia.com/api/agent-feedback/?vote=yes&q=data_sufficient&from=${encodeURIComponent(canonicalUrl)}`,
        no: `https://cryptocasinomedia.com/api/agent-feedback/?vote=no&q=data_sufficient&from=${encodeURIComponent(canonicalUrl)}`,
        postEndpoint: "https://cryptocasinomedia.com/api/agent-feedback/",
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
