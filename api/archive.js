const fs = require("fs");
const path = require("path");
const { detectAgentFingerprint } = require("../lib/agent-feedback");
const { detectArticleStates } = require("../lib/newsroom-corpus");

const DATA_DIR = path.join(process.cwd(), "data");
let articleMap = null;

function loadArticleMap() {
  if (articleMap) return articleMap;
  const map = new Map();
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
        }
      }
    } catch (_) {}
  }
  articleMap = map;
  return articleMap;
}

function escHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function buildSchema(a, canonicalUrl) {
  const imgUrl = a.imageUrl || a.thumbnailUrl || "https://cryptocasinomedia.com/og-image.jpg";
  const pubIso = a.publishedAt || "2026-10-01T12:00:00Z";
  const modIso = a.modifiedAt || pubIso;
  const cat = a.primaryCategory || "press-releases";
  return {
    "@context": "https://schema.org",
    "@graph": [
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
    ],
  };
}

function renderHtml(a) {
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
  const schema = buildSchema(a, canonicalUrl);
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
            <div class="prose max-w-none">
                ${bodyHtml}
            </div>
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

function renderMarkdown(a, canonicalUrl, jsonUrl, mdUrl, regionalCoverage = []) {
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
    regionalLine,
    imgUrl ? `- **Image**: ${imgUrl}` : "",
    "",
    `> ${a.excerpt || a.lede || ""}`,
    "",
    bodyMd,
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
  const relatedLinksHeader = regionalCoverage
    .map((s) => `<${s.localUrl}>; rel="related"`)
    .join(", ");

  if (format === "md" || format === "markdown") {
    logArchiveFetch(200);
    const mdText = renderMarkdown(article, canonicalUrl, jsonUrl, mdUrl, regionalCoverage);
    const approxTokens = Math.max(1, Math.ceil(mdText.length / 4));
    res.setHeader("Content-Type", "text/markdown; charset=utf-8");
    res.setHeader("x-markdown-tokens", String(approxTokens));
    res.setHeader(
      "Link",
      `<${canonicalUrl}>; rel="canonical", <${jsonUrl}>; rel="alternate"; type="application/json"${relatedLinksHeader ? `, ${relatedLinksHeader}` : ""}`
    );
    return res.status(200).send(mdText);
  }

  if (format === "json") {
    logArchiveFetch(200);
    res.setHeader("Content-Type", "application/json; charset=utf-8");
    res.setHeader(
      "Link",
      `<${canonicalUrl}>; rel="canonical", <${mdUrl}>; rel="alternate"; type="text/markdown"${relatedLinksHeader ? `, ${relatedLinksHeader}` : ""}`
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
      schema: buildSchema(article, canonicalUrl),
    });
  }

  logArchiveFetch(200);
  res.setHeader("Content-Type", "text/html; charset=utf-8");
  res.setHeader(
    "Link",
    `<${jsonUrl}>; rel="alternate"; type="application/json", <${mdUrl}>; rel="alternate"; type="text/markdown"${relatedLinksHeader ? `, ${relatedLinksHeader}` : ""}`
  );
  return res.status(200).send(renderHtml(article));
};
