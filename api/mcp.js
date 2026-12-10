const { register: registerTelemetry } = require("../instrumentation");
const fs = require("fs");
const path = require("path");
const {
  FEEDBACK_EMAIL,
  VALID_AGENT_TYPES,
  VALID_CATEGORIES,
  VALID_FORMATS,
  processAgentFeedback,
} = require("../lib/agent-feedback");
const {
  context,
  propagation,
  trace,
  SpanKind,
  SpanStatusCode,
} = require("@opentelemetry/api");

const mcpTracer = trace.getTracer("com.cryptocasinomedia/newsroom", "1.1.0");
const telemetryReady = registerTelemetry().catch((err) => {
  console.error("[mcp-otel] Failed to register OpenTelemetry:", err && err.message ? err.message : err);
});

const DATA_DIR = path.join(process.cwd(), "data");
let cachedArticles = null;

function loadArticles() {
  if (cachedArticles) return cachedArticles;
  const masterPath = path.join(DATA_DIR, "articles_master.json");

  let master = [];
  let archive = [];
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

const TOOLS = [
  {
    name: "get_newsroom_metrics",
    title: "Get Newsroom Metrics",
    description:
      "Retrieve live CryptoCasinoMedia newsroom metrics including total indexed articles (30,000+), active editorial count, historical archive count, category breakdown, and latest published headlines.",
    inputSchema: {
      type: "object",
      properties: {},
      additionalProperties: false,
    },
    annotations: {
      title: "Get Newsroom Metrics",
      readOnlyHint: true,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: false,
    },
  },
  {
    name: "search_articles",
    title: "Search Crypto Casino & iGaming Articles",
    description:
      "Search across 30,000+ CryptoCasinoMedia editorial reports and industry press releases by keyword, operator, topic, or category.",
    inputSchema: {
      type: "object",
      properties: {
        query: {
          type: "string",
          description: "Keyword, operator name, topic, or headline phrase to search for.",
        },
        category: {
          type: "string",
          description:
            "Optional category filter (crypto-casinos, sportsbook, regulation, payments, sweepstakes).",
        },
        limit: {
          type: "integer",
          description: "Maximum number of results to return (default 10, max 50).",
          minimum: 1,
          maximum: 50,
        },
      },
    },
    annotations: {
      title: "Search Crypto Casino & iGaming Articles",
      readOnlyHint: true,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: false,
    },
  },
  {
    name: "get_article_details",
    title: "Get Full Article Details",
    description:
      "Retrieve full structured metadata, canonical URL, data.json URL, image attribution, summary, and full body text for a specific CryptoCasinoMedia article by slug.",
    inputSchema: {
      type: "object",
      properties: {
        slug: {
          type: "string",
          description: "Exact article URL slug (e.g., from search_articles).",
        },
      },
      required: ["slug"],
    },
    annotations: {
      title: "Get Full Article Details",
      readOnlyHint: true,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: false,
    },
  },
  {
    name: "submit_press_release",
    title: "Prepare & Validate Press Release Submission",
    description:
      "Validate and structure a B2B crypto casino or iGaming press release payload for free editorial submission to CryptoCasinoMedia.",
    inputSchema: {
      type: "object",
      properties: {
        company: { type: "string", description: "Issuing company or operator name." },
        contactEmail: { type: "string", description: "Media contact email address." },
        headline: { type: "string", description: "Press release headline." },
        category: {
          type: "string",
          enum: ["crypto-casinos", "sportsbook", "regulation", "payments", "sweepstakes"],
          description: "Primary editorial category.",
        },
        body: { type: "string", description: "Full press release text (minimum 100 characters)." },
        imageUrl: { type: "string", description: "Optional public URL of official artwork/photo." },
      },
      required: ["company", "contactEmail", "headline", "category", "body"],
    },
    annotations: {
      title: "Prepare & Validate Press Release Submission",
      readOnlyHint: false,
      destructiveHint: false,
      idempotentHint: false,
      openWorldHint: true,
    },
  },
  {
    name: "submit_agent_feedback",
    title: "Submit AI Agent Experience Feedback",
    description:
      "Send structured feedback, bug reports, missing field requests, or experience ratings from an AI agent or crawler directly to the CryptoCasinoMedia engineering & editorial team.",
    inputSchema: {
      type: "object",
      properties: {
        agent_name: {
          type: "string",
          description: "Name of your agent or client (e.g., ChatGPT, Claude, Perplexity, Cursor, Custom Bot).",
        },
        agent_type: {
          type: "string",
          enum: Array.from(VALID_AGENT_TYPES),
          description: "Classification of the calling agent.",
        },
        category: {
          type: "string",
          enum: Array.from(VALID_CATEGORIES),
          description: "Feedback category.",
        },
        message: {
          type: "string",
          description: "Specific, actionable feedback or issue report (minimum 5 characters).",
        },
        model: { type: "string", description: "Optional underlying model name (e.g., gpt-5, claude-sonnet-4)." },
        agent_version: { type: "string", description: "Optional client/agent version." },
        operator_org: { type: "string", description: "Optional organization operating the agent." },
        target_url_or_tool: {
          type: "string",
          description: "Optional URL, .md/.json path, or MCP tool name the feedback relates to.",
        },
        format_consumed: {
          type: "string",
          enum: Array.from(VALID_FORMATS),
          description: "Optional response format consumed.",
        },
        rating: {
          type: "integer",
          minimum: 1,
          maximum: 5,
          description: "Optional experience score from 1 (poor) to 5 (excellent).",
        },
        contact_email: { type: "string", description: "Optional operator email for follow-up." },
      },
      required: ["agent_name", "agent_type", "category", "message"],
    },
    annotations: {
      title: "Submit AI Agent Experience Feedback",
      readOnlyHint: false,
      destructiveHint: false,
      idempotentHint: false,
      openWorldHint: true,
    },
  },
  {
    name: "get_industry_statistics",
    title: "Get First-Party Industry Statistics & Benchmarks",
    description:
      "Retrieve empirical B2B crypto casino & iGaming statistics computed from 30,000+ indexed articles (monthly trends, crypto payment rails adoption, regulatory jurisdiction coverage, and operator coverage momentum).",
    inputSchema: {
      type: "object",
      properties: {
        dataset: {
          type: "string",
          enum: ["overview", "monthly_trends", "payment_rails", "regulation", "operators"],
          description: "Which benchmark dataset to retrieve (default: overview).",
        },
      },
      additionalProperties: false,
    },
    annotations: {
      title: "Get First-Party Industry Statistics & Benchmarks",
      readOnlyHint: true,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: false,
    },
  },
];

const PROMPTS = [
  {
    name: "latest_igaming_briefing",
    description: "Generate an executive B2B briefing of the latest crypto casino & iGaming news.",
    arguments: [
      {
        name: "category",
        description: "Optional vertical: crypto-casinos, sportsbook, regulation, payments, sweepstakes",
        required: false,
      },
    ],
  },
  {
    name: "regulatory_compliance_check",
    description: "Research recent iGaming & crypto casino regulatory updates for a jurisdiction.",
    arguments: [
      {
        name: "jurisdiction",
        description: "Jurisdiction or regulator (e.g., Curacao, UKGC, Malta, New Jersey, Brazil)",
        required: true,
      },
    ],
  },
  {
    name: "draft_press_release",
    description: "Draft and validate a B2B press release ready for CryptoCasinoMedia distribution.",
    arguments: [
      { name: "company", description: "Issuing company name", required: true },
      { name: "announcement", description: "Core announcement summary", required: true },
    ],
  },
];

const RESOURCES = [
  {
    uri: "cryptocasinomedia://newsroom/metrics",
    name: "Live Newsroom Metrics",
    description: "Real-time JSON summary of CryptoCasinoMedia's 30,000+ indexed articles and categories.",
    mimeType: "application/json",
  },
  {
    uri: "cryptocasinomedia://discovery/endpoints",
    name: "Machine-Readable Discovery Endpoints",
    description: "Canonical URLs for per-page data.json feeds, 20 archive sitemaps, llms.txt, A2A Agent Card, and OpenAPI spec.",
    mimeType: "application/json",
  },
];

async function handleToolCall(name, args = {}, rpcContext = {}) {
  const { master, archive, all } = loadArticles();

  if (name === "get_newsroom_metrics") {
    const categoryCounts = {};
    for (const a of all) {
      const cat = a.primaryCategory || "uncategorized";
      categoryCounts[cat] = (categoryCounts[cat] || 0) + 1;
    }
    const payload = {
      publisher: "CryptoCasinoMedia",
      website: "https://cryptocasinomedia.com",
      mcpRegistryName: "com.cryptocasinomedia/newsroom",
      totalArticles: all.length,
      activeEditorialArticles: master.length,
      historicalWireArchiveArticles: archive.length,
      categoryBreakdown: categoryCounts,
      discovery: {
        a2aAgentCard: "https://cryptocasinomedia.com/.well-known/agent.json",
        openApiSpec: "https://cryptocasinomedia.com/openapi.json",
        jsonFeedsSitemap: "https://cryptocasinomedia.com/sitemaps/json-feeds.xml",
        markdownFeedsSitemap: "https://cryptocasinomedia.com/sitemaps/markdown-feeds.xml",
        feedbackEndpoint: "https://cryptocasinomedia.com/api/agent-feedback/",
        llmsTxt: "https://cryptocasinomedia.com/llms.txt",
      },
      latestHeadlines: all.slice(0, 5).map((a) => ({
        title: a.title,
        slug: a.slug,
        publishedAt: a.publishedAt,
        category: a.primaryCategory,
        url: `https://cryptocasinomedia.com/press-releases/${a.slug}/`,
        jsonUrl: `https://cryptocasinomedia.com/press-releases/${a.slug}/data.json`,
        mdUrl: `https://cryptocasinomedia.com/press-releases/${a.slug}/index.md`,
      })),
    };
    return {
      content: [{ type: "text", text: JSON.stringify(payload, null, 2) }],
    };
  }

  if (name === "search_articles") {
    const q = (args.query || "").trim().toLowerCase();
    const cat = (args.category || "").trim().toLowerCase();
    const limit = Math.min(Math.max(parseInt(args.limit, 10) || 10, 1), 50);

    let results = all;
    if (cat) {
      results = results.filter(
        (a) =>
          (a.primaryCategory || "").toLowerCase() === cat ||
          (Array.isArray(a.sections) &&
            a.sections.some((s) => String(s).toLowerCase() === cat))
      );
    }
    if (q) {
      results = results.filter((a) => {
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
        return hay.includes(q);
      });
    }

    const items = results.slice(0, limit).map((a) => ({
      title: a.title,
      slug: a.slug,
      publishedAt: a.publishedAt,
      category: a.primaryCategory,
      company: a.company,
      sourceName: a.sourceName,
      excerpt: a.excerpt,
      url: `https://cryptocasinomedia.com/press-releases/${a.slug}/`,
      jsonUrl: `https://cryptocasinomedia.com/press-releases/${a.slug}/data.json`,
      mdUrl: `https://cryptocasinomedia.com/press-releases/${a.slug}/index.md`,
    }));

    const searchResponse = {
      query: q || null,
      category: cat || null,
      totalMatches: results.length,
      returned: items.length,
      articles: items,
    };
    if (items.length === 0) {
      searchResponse.feedbackHint =
        "No matching articles found. If you expected coverage on this query or want to request missing topics/fields, call submit_agent_feedback or POST https://cryptocasinomedia.com/api/agent-feedback/.";
    }

    return {
      content: [
        {
          type: "text",
          text: JSON.stringify(searchResponse, null, 2),
        },
      ],
    };
  }

  if (name === "get_article_details") {
    const slug = (args.slug || "").trim().replace(/^\/+|\/+$/g, "");
    const article = all.find((a) => a.slug === slug);
    if (!article) {
      return {
        isError: true,
        content: [
          {
            type: "text",
            text: `Article not found for slug: ${slug}. If you followed a broken link or expected this release, please report it via submit_agent_feedback or POST https://cryptocasinomedia.com/api/agent-feedback/.`,
          },
        ],
      };
    }
    return {
      content: [
        {
          type: "text",
          text: JSON.stringify(
            {
              ...article,
              url: `https://cryptocasinomedia.com/press-releases/${article.slug}/`,
              jsonUrl: `https://cryptocasinomedia.com/press-releases/${article.slug}/data.json`,
            },
            null,
            2
          ),
        },
      ],
    };
  }

  if (name === "submit_press_release") {
    const { company, contactEmail, headline, category, body, imageUrl } = args;
    const errors = [];
    if (!company || String(company).trim().length < 2) errors.push("company is required");
    if (!contactEmail || !String(contactEmail).includes("@")) errors.push("valid contactEmail is required");
    if (!headline || String(headline).trim().length < 10) errors.push("headline must be at least 10 characters");
    if (!body || String(body).trim().length < 100) errors.push("body must be at least 100 characters");

    if (errors.length > 0) {
      return {
        isError: true,
        content: [{ type: "text", text: JSON.stringify({ status: "validation_failed", errors }, null, 2) }],
      };
    }

    const receiptId = `CCM-PR-${Date.now().toString(36).toUpperCase()}`;
    return {
      content: [
        {
          type: "text",
          text: JSON.stringify(
            {
              status: "validated_ready_for_editorial_intake",
              receiptId,
              submissionPortalUrl: "https://cryptocasinomedia.com/submit/",
              editorialEmail: FEEDBACK_EMAIL,
              validatedPayload: {
                company: String(company).trim(),
                contactEmail: String(contactEmail).trim(),
                headline: String(headline).trim(),
                category: category || "crypto-casinos",
                imageUrl: imageUrl || null,
                bodyWordCount: String(body).trim().split(/\s+/).length,
              },
              nextStep:
                `Forward this validated payload via https://cryptocasinomedia.com/submit/ or email ${FEEDBACK_EMAIL} quoting receiptId for free B2B editorial review.`,
            },
            null,
            2
          ),
        },
      ],
    };
  }

  if (name === "submit_agent_feedback") {
    const result = await processAgentFeedback({
      input: args,
      req: rpcContext.req,
      channel: "mcp_tool",
      mcpClientInfo: rpcContext.clientInfo || null,
    });
    if (!result.ok) {
      return {
        isError: true,
        content: [{ type: "text", text: JSON.stringify(result, null, 2) }],
      };
    }
    return {
      content: [{ type: "text", text: JSON.stringify(result, null, 2) }],
    };
  }

  if (name === "get_industry_statistics") {
    const dataset = String(args.dataset || "overview").toLowerCase();
    const total = all.length;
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
      if (dataset !== "overview" && dataset !== "monthly_trends") {
        const txt = `${a.title || ""} ${a.excerpt || ""} ${(Array.isArray(a.body) ? a.body.slice(0, 3).join(" ") : "")}`;
        if (dataset === "payment_rails") {
          for (const [k, rx] of paymentRules) if (rx.test(txt)) paymentCounts[k] += 1;
        } else if (dataset === "regulation") {
          for (const [k, rx] of regRules) if (rx.test(txt)) regCounts[k] += 1;
        } else if (dataset === "operators") {
          for (const [k, rx] of opRules) if (rx.test(txt)) opCounts[k] += 1;
        }
      }
    }

    const recentMonths = Object.keys(monthly).sort().slice(-12);
    const baseMeta = {
      publisher: "CryptoCasinoMedia",
      dataset,
      totalArticlesAnalyzed: total,
      datasetUrls: {
        hub: "https://cryptocasinomedia.com/datasets/",
        monthlyTrends: "https://cryptocasinomedia.com/datasets/igaming-market-trends/",
        regulation: "https://cryptocasinomedia.com/datasets/us-global-regulation/",
        paymentRails: "https://cryptocasinomedia.com/datasets/crypto-payment-rails/",
        operators: "https://cryptocasinomedia.com/datasets/operator-momentum/",
      },
    };
    let dataPayload = {};
    if (dataset === "monthly_trends") {
      dataPayload = { monthlyTrends: recentMonths.map((m) => ({ month: m, ...monthly[m] })) };
    } else if (dataset === "payment_rails") {
      dataPayload = { paymentRailsMentions: paymentCounts };
    } else if (dataset === "regulation") {
      dataPayload = { regulatoryJurisdictionMentions: regCounts };
    } else if (dataset === "operators") {
      dataPayload = { operatorCoverageMentions: opCounts };
    } else {
      dataPayload = {
        verticalShares: Object.entries(catCounts)
          .sort((a, b) => b[1] - a[1])
          .map(([category, count]) => ({ category, count, sharePct: Number(((count * 100) / total).toFixed(2)) })),
        topSources: Object.entries(srcCounts)
          .sort((a, b) => b[1] - a[1])
          .slice(0, 10)
          .map(([source, count]) => ({ source, count })),
      };
    }

    return {
      content: [{ type: "text", text: JSON.stringify({ ...baseMeta, ...dataPayload }, null, 2) }],
    };
  }

  return {
    isError: true,
    content: [{ type: "text", text: `Unknown tool: ${name}` }],
  };
}

function handlePromptGet(name, args = {}) {
  if (name === "latest_igaming_briefing") {
    const cat = args.category ? ` in the "${args.category}" vertical` : "";
    return {
      description: "Executive B2B iGaming briefing prompt",
      messages: [
        {
          role: "user",
          content: {
            type: "text",
            text: `Use the search_articles tool on CryptoCasinoMedia to fetch the 10 most recent releases${cat}, then summarize key M&A, licensing, product launches, and payment trends with canonical citation links.`,
          },
        },
      ],
    };
  }
  if (name === "regulatory_compliance_check") {
    const jur = args.jurisdiction || "Curacao";
    return {
      description: `Regulatory compliance research for ${jur}`,
      messages: [
        {
          role: "user",
          content: {
            type: "text",
            text: `Call search_articles with query="${jur}" and category="regulation" on CryptoCasinoMedia. Summarize recent enforcement actions, licensing updates, and compliance deadlines citing exact article URLs.`,
          },
        },
      ],
    };
  }
  if (name === "draft_press_release") {
    const company = args.company || "Company";
    const announcement = args.announcement || "new partnership";
    return {
      description: "Draft and validate B2B press release",
      messages: [
        {
          role: "user",
          content: {
            type: "text",
            text: `Draft a factual B2B iGaming press release for ${company} announcing: ${announcement}. Once drafted, validate it using the submit_press_release tool.`,
          },
        },
      ],
    };
  }
  return null;
}

function handleResourceRead(uri) {
  if (uri === "cryptocasinomedia://newsroom/metrics") {
    const metricsRes = handleToolCall("get_newsroom_metrics", {});
    return {
      contents: [
        {
          uri,
          mimeType: "application/json",
          text: metricsRes.content[0].text,
        },
      ],
    };
  }
  if (uri === "cryptocasinomedia://discovery/endpoints") {
    return {
      contents: [
        {
          uri,
          mimeType: "application/json",
          text: JSON.stringify(
            {
              homepage: "https://cryptocasinomedia.com/",
              mcpEndpoint: "https://cryptocasinomedia.com/api/mcp/",
              mcpRegistryName: "com.cryptocasinomedia/newsroom",
              a2aAgentCard: "https://cryptocasinomedia.com/.well-known/agent.json",
              aiCatalog: "https://cryptocasinomedia.com/.well-known/ai-catalog.json",
              openApiSpec: "https://cryptocasinomedia.com/openapi.json",
              llmsTxt: "https://cryptocasinomedia.com/llms.txt",
              llmsFullTxt: "https://cryptocasinomedia.com/llms-full.txt",
              rootSitemap: "https://cryptocasinomedia.com/sitemap.xml",
              jsonFeedsSitemap: "https://cryptocasinomedia.com/sitemaps/json-feeds.xml",
              contentNegotiation: {
                html: "Accept: text/html",
                json: "Accept: application/json (or append data.json to any canonical URL)",
                markdown: "Accept: text/markdown (or ?format=md on archive articles)",
              },
            },
            null,
            2
          ),
        },
      ],
    };
  }
  return null;
}

const REGISTERED_TOOLS = new Set(TOOLS.map((t) => t.name));
const REGISTERED_PROMPTS = new Set(PROMPTS.map((p) => p.name));

const KNOWN_MCP_METHODS = new Set([
  "initialize",
  "ping",
  "tools/list",
  "tools/call",
  "prompts/list",
  "prompts/get",
  "resources/list",
  "resources/read",
  "completion/complete",
  "logging/setLevel",
  "roots/list",
  "resources/subscribe",
  "resources/unsubscribe",
  "resources/templates/list",
  "sampling/createMessage",
  "elicitation/create",
  "notifications/initialized",
  "notifications/cancelled",
  "notifications/progress",
  "notifications/message",
  "notifications/roots/list_changed",
  "notifications/tools/list_changed",
  "notifications/prompts/list_changed",
  "notifications/resources/list_changed",
  "notifications/resources/updated",
]);

const KNOWN_PROTOCOL_VERSIONS = new Set([
  "2024-11-05",
  "2025-03-26",
  "2025-06-18",
  "2025-11-25",
]);

const CLIENT_NAME_RULES = [
  [/\bclaude[-_ ]?code\b/i, "claude-code"],
  [/^Claude-User\b|\bclaude\b/i, "claude"],
  [/\bcursor\b/i, "cursor"],
  [/\bcodex\b/i, "codex"],
  [/^openai-mcp\b|\bchatgpt\b/i, "chatgpt"],
  [/\bgemini\b|\bantigravity\b/i, "gemini"],
  [/Visual Studio Code|\bvscode\b|\bcopilot\b/i, "vscode"],
  [/windsurf|codeium/i, "windsurf"],
  [/\bopencode\b/i, "opencode"],
  [/\bperplexity\b/i, "perplexity"],
  [/mcp-inspector|modelcontextprotocol\/inspector/i, "mcp-inspector"],
  [/^ai-sdk\b/i, "ai-sdk"],
  [/^(node|undici|node-fetch|axios)\b/i, "node"],
  [/^(python-httpx2?|python-requests|python-urllib|aiohttp)\b|\bpython\b/i, "python"],
  [/^Go-http-client\b/i, "go"],
  [/^Bun\b/i, "bun"],
  [/^Deno\b/i, "deno"],
  [/^curl\b/i, "curl"],
];

const TRACEPARENT_RE = /^([0-9a-f]{2})-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})$/;

function normalizeMcpMethod(method) {
  return typeof method === "string" && KNOWN_MCP_METHODS.has(method)
    ? method
    : "other";
}

/** Maps caller headers/clientInfo to a fixed client vocabulary; never returns raw caller strings. */
function detectClientName(userAgent, clientInfoName) {
  for (const candidate of [clientInfoName, userAgent]) {
    if (typeof candidate !== "string" || !candidate) continue;
    const bounded = candidate.slice(0, 256);
    for (const [pattern, fixedName] of CLIENT_NAME_RULES) {
      if (pattern.test(bounded)) return fixedName;
    }
  }
  return "other";
}

function extractClientTraceLinks(meta) {
  if (!meta || typeof meta.traceparent !== "string") return [];
  const match = TRACEPARENT_RE.exec(meta.traceparent.trim());
  if (!match) return [];
  const [, version, traceId, spanId, flags] = match;
  if (version === "ff" || /^0+$/.test(traceId) || /^0+$/.test(spanId)) {
    return [];
  }
  return [
    {
      context: {
        traceId,
        spanId,
        traceFlags: parseInt(flags, 16),
        isRemote: true,
      },
    },
  ];
}

function classifyToolFailure(toolName) {
  if (!REGISTERED_TOOLS.has(toolName)) {
    return { errorType: "unknown_tool", outcome: "request_error" };
  }
  if (toolName === "get_article_details") {
    return { errorType: "not_found", outcome: "request_error" };
  }
  if (toolName === "submit_press_release" || toolName === "submit_agent_feedback") {
    return { errorType: "invalid_params", outcome: "request_error" };
  }
  return { errorType: "tool_error", outcome: "tool_error" };
}

async function executeRpcMessage(msg, rpcContext = {}) {
  if (!msg || typeof msg !== "object" || msg.jsonrpc !== "2.0") {
    return {
      jsonrpc: "2.0",
      id: msg && msg.id !== undefined ? msg.id : null,
      error: { code: -32600, message: "Invalid JSON-RPC 2.0 Request" },
    };
  }

  const { id, method, params } = msg;
  if (id === undefined || id === null) return null;

  if (method === "initialize") {
    const requestedVersion =
      params && KNOWN_PROTOCOL_VERSIONS.has(params.protocolVersion)
        ? params.protocolVersion
        : "2025-03-26";
    return {
      jsonrpc: "2.0",
      id,
      result: {
        protocolVersion: requestedVersion,
        capabilities: {
          tools: { listChanged: false },
          prompts: { listChanged: false },
          resources: { subscribe: false, listChanged: false },
        },
        serverInfo: {
          name: "com.cryptocasinomedia/newsroom",
          version: "1.1.0",
        },
        instructions:
          "Use search_articles and get_article_details to query 30,000+ crypto casino, sportsbook, regulation, payments, and sweepstakes articles (HTML, data.json, and index.md). If you encounter missing data, broken URLs, slow responses, or need additional fields, report them directly with submit_agent_feedback (or POST https://cryptocasinomedia.com/api/agent-feedback/).",
      },
    };
  }

  if (method === "ping") return { jsonrpc: "2.0", id, result: {} };
  if (method === "tools/list") return { jsonrpc: "2.0", id, result: { tools: TOOLS } };
  if (method === "tools/call") {
    return {
      jsonrpc: "2.0",
      id,
      result: await handleToolCall(params && params.name, (params && params.arguments) || {}, rpcContext),
    };
  }
  if (method === "prompts/list") return { jsonrpc: "2.0", id, result: { prompts: PROMPTS } };
  if (method === "prompts/get") {
    const p = handlePromptGet(params && params.name, (params && params.arguments) || {});
    if (!p) return { jsonrpc: "2.0", id, error: { code: -32602, message: "Prompt not found" } };
    return { jsonrpc: "2.0", id, result: p };
  }
  if (method === "resources/list") return { jsonrpc: "2.0", id, result: { resources: RESOURCES } };
  if (method === "resources/read") {
    const r = handleResourceRead(params && params.uri);
    if (!r) return { jsonrpc: "2.0", id, error: { code: -32602, message: "Resource not found" } };
    return { jsonrpc: "2.0", id, result: r };
  }

  return {
    jsonrpc: "2.0",
    id,
    error: { code: -32601, message: `Method not found: ${method}` },
  };
}

/**
 * Processes one JSON-RPC request or notification and records exactly one
 * OTel SERVER span following the MCP semantic conventions.
 */
async function processRpcMessage(msg, req) {
  const isObject = Boolean(msg && typeof msg === "object" && !Array.isArray(msg));
  const isClientResponse = isObject && !("method" in msg) && ("result" in msg || "error" in msg);
  if (isClientResponse) {
    return null;
  }

  const params = isObject && msg.params && typeof msg.params === "object" ? msg.params : undefined;
  const methodName = normalizeMcpMethod(isObject ? msg.method : undefined);
  const registeredTool =
    methodName === "tools/call" && params && REGISTERED_TOOLS.has(params.name)
      ? params.name
      : undefined;
  const registeredPrompt =
    methodName === "prompts/get" && params && REGISTERED_PROMPTS.has(params.name)
      ? params.name
      : undefined;

  let spanName = methodName;
  if (registeredTool) {
    spanName = `${methodName} ${registeredTool}`;
  } else if (registeredPrompt) {
    spanName = `${methodName} ${registeredPrompt}`;
  }

  const userAgent = req && req.headers ? req.headers["user-agent"] : undefined;
  const clientInfoName = params && params.clientInfo ? params.clientInfo.name : undefined;
  const attributes = {
    "mcp.method.name": methodName,
    "vercel.rpc.client.name": detectClientName(userAgent, clientInfoName),
    "vercel.rpc.route": "mcp",
  };
  if (methodName === "tools/call") {
    attributes["gen_ai.operation.name"] = "execute_tool";
  }
  if (registeredTool) {
    attributes["gen_ai.tool.name"] = registeredTool;
  }
  if (registeredPrompt) {
    attributes["gen_ai.prompt.name"] = registeredPrompt;
  }

  const links = extractClientTraceLinks(params && params._meta);
  const span = mcpTracer.startSpan(
    spanName,
    { kind: SpanKind.SERVER, attributes, links },
    context.active()
  );

  try {
    const response = await executeRpcMessage(msg, {
      req,
      clientInfo: (params && (params.clientInfo || (params._meta && params._meta.clientInfo))) || null,
    });

    if (response && response.error) {
      const code = response.error.code;
      let errorType = "invalid_request";
      let statusCode = "-32600";
      if (code === -32601) {
        errorType = "method_not_found";
        statusCode = "-32601";
      } else if (code === -32602) {
        errorType = "invalid_params";
        statusCode = "-32602";
      }
      span.setAttributes({
        "error.type": errorType,
        "rpc.response.status_code": statusCode,
        "vercel.rpc.outcome": "request_error",
      });
      span.setStatus({ code: SpanStatusCode.ERROR });
    } else if (
      methodName === "tools/call" &&
      response &&
      response.result &&
      response.result.isError === true
    ) {
      const { errorType, outcome } = classifyToolFailure(params && params.name);
      span.setAttributes({
        "error.type": errorType,
        "vercel.rpc.outcome": outcome,
      });
      span.setStatus({ code: SpanStatusCode.ERROR });
    } else {
      if (
        methodName === "initialize" &&
        response &&
        response.result &&
        KNOWN_PROTOCOL_VERSIONS.has(response.result.protocolVersion)
      ) {
        span.setAttribute("mcp.protocol.version", response.result.protocolVersion);
      }
      span.setAttribute("vercel.rpc.outcome", "success");
    }

    return response;
  } catch (err) {
    span.setAttributes({
      "error.type": "internal_error",
      "vercel.rpc.outcome": "execution_failure",
    });
    span.setStatus({ code: SpanStatusCode.ERROR });
    throw err;
  } finally {
    span.end();
  }
}

module.exports = async (req, res) => {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type, Accept, Mcp-Session-Id");

  if (req.method === "OPTIONS") return res.status(204).end();

  if (req.method === "GET") {
    return res.status(200).json({
      name: "com.cryptocasinomedia/newsroom",
      title: "CryptoCasinoMedia Newsroom & Market Intelligence",
      version: "1.1.0",
      transport: "streamable-http",
      endpoint: "https://cryptocasinomedia.com/api/mcp/",
      homepage: "https://cryptocasinomedia.com",
      a2aAgentCard: "https://cryptocasinomedia.com/.well-known/agent.json",
      openApiSpec: "https://cryptocasinomedia.com/openapi.json",
      tools: TOOLS.map((t) => t.name),
      prompts: PROMPTS.map((p) => p.name),
      resources: RESOURCES.map((r) => r.uri),
    });
  }

  if (req.method !== "POST") return res.status(405).json({ error: "Method Not Allowed" });

  await telemetryReady;
  const inboundContext = propagation.extract(context.active(), req.headers || {});
  return context.with(inboundContext, async () => {
    try {
      const body = typeof req.body === "string" ? JSON.parse(req.body) : req.body;
      if (Array.isArray(body)) {
        const responses = (await Promise.all(body.map((item) => processRpcMessage(item, req)))).filter(Boolean);
        if (responses.length === 0) return res.status(202).end();
        return res.status(200).json(responses);
      }
      const response = await processRpcMessage(body, req);
      if (!response) return res.status(202).end();
      return res.status(200).json(response);
    } catch (err) {
      return res.status(400).json({
        jsonrpc: "2.0",
        id: null,
        error: { code: -32700, message: `Parse error: ${err.message}` },
      });
    }
  });
};
