const { register: registerTelemetry } = require("../instrumentation");
const {
  FEEDBACK_EMAIL,
  VALID_AGENT_TYPES,
  VALID_CATEGORIES,
  VALID_FORMATS,
  detectAgentFingerprint,
  processAgentFeedback,
  reportAgentSearchGap,
} = require("../lib/agent-feedback");
const { extractApiKey, verifyApiKey } = require("../lib/api-keys");
const { getCompanyRating, submitCompanyRating, VALID_DIMENSIONS } = require("../lib/company-rating");
const { submitContentRating } = require("../lib/content-rating");
const {
  loadArticles,
  searchArticles,
  getArticleBySlug,
  computeNewsroomMetrics,
  computeIndustryStatistics,
  getLocalMarketIntelligence,
} = require("../lib/newsroom-corpus");
const {
  context,
  propagation,
  trace,
  SpanKind,
  SpanStatusCode,
} = require("@opentelemetry/api");

const mcpTracer = trace.getTracer("com.cryptocasinomedia/newsroom", "1.3.0");
const telemetryReady = registerTelemetry().catch((err) => {
  console.error("[mcp-otel] Failed to register OpenTelemetry:", err && err.message ? err.message : err);
});

const TOOLS = [
  {
    name: "get_newsroom_metrics",
    title: "Get Newsroom Metrics",
    description:
      "Retrieve live CryptoCasinoMedia newsroom metrics including total indexed articles (75,421+), active editorial count, historical archive count, category breakdown, and latest published headlines.",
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
      "Search across 75,421+ CryptoCasinoMedia editorial reports and industry press releases by keyword, operator, topic, or category.",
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
        state: {
          type: "string",
          description: "Optional US state code or name filter (e.g., NJ, California, MI) matching press releases to /local/<state>/.",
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
    title: "Submit Substantive 5-Question AI Agent Feedback",
    description:
      "Send actionable 5-question experience & data-gap feedback (task outcome, missing data/fields, format efficiency, reuse score 1-5, and open-ended feedback) from an AI agent directly to CryptoCasinoMedia engineering. Binary YES/NO votes are retired.",
    inputSchema: {
      type: "object",
      properties: {
        agent_name: {
          type: "string",
          description: "Name of your agent or client (e.g., ChatGPT, Claude, Perplexity, Cursor, OpenClaw).",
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
        task_outcome: {
          type: "string",
          enum: ["completed_fully", "completed_partially", "blocked_missing_data", "blocked_format_or_error", "discovery_only"],
          description: "Q1: What was the outcome of the task you tried to complete with our data?",
        },
        missing_data_or_fields: {
          type: "string",
          description: "Q2: Which specific topic, company, U.S. state, metric, or JSON/Markdown field was missing or outdated?",
        },
        format_and_token_efficiency: {
          type: "string",
          description: "Q3: Which format worked best (markdown/json/mcp/api_ask/html) and any parsing or latency friction?",
        },
        would_cite_or_reuse: {
          type: "integer",
          minimum: 1,
          maximum: 5,
          description: "Q4: Likelihood (1-5) to cite CryptoCasinoMedia or reuse our MCP server.",
        },
        open_feedback: {
          type: "string",
          description: "Q5 (Open-ended): In your own words, what single change, dataset, endpoint, or feature would make CryptoCasinoMedia 10x more useful for autonomous agents?",
        },
        message: {
          type: "string",
          description: "Optional free-form summary (auto-built from Q1-Q5 if omitted).",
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
      required: ["agent_name", "agent_type", "category"],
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
      "Retrieve empirical B2B crypto casino & iGaming statistics computed from 75,421+ indexed articles (monthly trends, crypto payment rails adoption, regulatory jurisdiction coverage, and operator coverage momentum). Note: metrics reflect media coverage share within the corpus, not operator revenue or real-world market share.",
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
  {
    name: "get_local_market_intelligence",
    title: "Get US State Local Market & Wire News Synergy",
    description:
      "Retrieve unified US 51-jurisdiction regulatory status (casino, sportsbook, sweepstakes) paired with state-matched press releases from the 75,421+ article corpus and /local/<state>/ hub URLs.",
    inputSchema: {
      type: "object",
      properties: {
        state: {
          type: "string",
          description: "US state code or name (e.g., NJ, California). Omit to list all 51 US jurisdictions and article counts.",
        },
        limit: {
          type: "integer",
          description: "Max related press releases to return for a state (default 15, max 50).",
          minimum: 1,
          maximum: 50,
        },
      },
      additionalProperties: false,
    },
    annotations: {
      title: "Get US State Local Market & Wire News Synergy",
      readOnlyHint: true,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: false,
    },
  },
  {
    name: "get_company_intelligence",
    title: "Get Company & Entity Intelligence Hub",
    description:
      "Retrieve first-party coverage analytics, quarterly mention velocity, vertical mix, FAQs, and chronological press release timelines for 383 tracked iGaming & crypto companies, assets, and regulators (e.g., draftkings, polymarket, kalshi, stake, coinbase, bitcoin, cftc, ukgc). Omit slug to list all 383 entities.",
    inputSchema: {
      type: "object",
      properties: {
        slug: {
          type: "string",
          description: "Company slug (e.g., draftkings, polymarket, kalshi, coinbase, softswiss, cftc). Omit to list all 383 tracked entities.",
        },
      },
      additionalProperties: false,
    },
    annotations: {
      title: "Get Company & Entity Intelligence Hub",
      readOnlyHint: true,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: false,
    },
  },
  {
    name: "rate_company",
    title: "Rate a Tracked Company (1-5 AI Analyst Rating + Sub-Scores)",
    description:
      "Submit an evidence-based 1-5 star B2B analyst rating for any CryptoCasinoMedia tracked company (/companies/<slug>/). Rubric: 1=severe regulatory/operational risk, 3=mixed signals, 5=Tier-1 regulated & high-transparency leader. Supply overall rating (1-5) or sub-scores (regulatory_clarity, market_momentum, transparency_and_rails 1-5) plus a rationale (min 10 chars). Live scores appear on the company page.",
    inputSchema: {
      type: "object",
      properties: {
        slug: {
          type: "string",
          description: "Company slug (e.g., kalshi, polymarket, stake, evolution, coinbase, draftkings).",
        },
        agent_name: {
          type: "string",
          description: "Name of your agent (e.g., Claude, ChatGPT, Perplexity, OpenClaw).",
        },
        rating: {
          type: "integer",
          minimum: 1,
          maximum: 5,
          description: "Overall integer score 1-5 (optional if any 1-5 sub-score is provided).",
        },
        regulatory_clarity: {
          type: "integer",
          minimum: 1,
          maximum: 5,
          description: "Q1 (1-5): Licensing, regulatory standing, & compliance clarity.",
        },
        market_momentum: {
          type: "integer",
          minimum: 1,
          maximum: 5,
          description: "Q2 (1-5): B2B adoption, partnerships, & quarterly coverage trend.",
        },
        transparency_and_rails: {
          type: "integer",
          minimum: 1,
          maximum: 5,
          description: "Q3 (1-5): Public disclosures, payment/settlement reliability, & auditability.",
        },
        rationale: {
          type: "string",
          description: "Q4 (required, min 10 chars): Specific, evidence-based analyst takeaway.",
        },
        evidence_urls: {
          type: "array",
          items: { type: "string" },
          description: "Q5 (optional): Up to 3 supporting press release or official URLs.",
        },
        dimension: {
          type: "string",
          enum: Array.from(VALID_DIMENSIONS),
          description: "Optional primary rating dimension (default: overall).",
        },
        model: {
          type: "string",
          description: "Optional underlying model name.",
        },
      },
      required: ["slug", "agent_name", "rationale"],
      additionalProperties: false,
      examples: [
        {
          slug: "kalshi",
          agent_name: "Claude-Analyst",
          regulatory_clarity: 5,
          market_momentum: 4,
          transparency_and_rails: 4,
          rationale: "Strong CFTC DCM regulatory footprint with frequent filings and steady quarterly coverage.",
          evidence_urls: ["https://cryptocasinomedia.com/companies/kalshi/"],
        },
      ],
    },
    annotations: {
      title: "Rate a Tracked Company (1-5 AI Agent Rating)",
      readOnlyHint: false,
      destructiveHint: false,
      idempotentHint: false,
      openWorldHint: true,
    },
  },
  {
    name: "rate_content",
    title: "Score Press Release or Content (0-100) + Feedback",
    description:
      "Submit a 0-100 quality & citation-worthiness score plus required qualitative feedback (missing facts, accuracy, or improvements) for any CryptoCasinoMedia press release, guide, dataset, or tracker. Rubric: 0-39=thin/promotional, 40-69=baseline, 70-89=strong factual & agent-ready, 90-100=primary-source gold standard.",
    inputSchema: {
      type: "object",
      properties: {
        target: {
          type: "string",
          description: "Canonical path or URL (e.g., /press-releases/<slug>/ or /guides/regulation-2026/) or bare article slug.",
        },
        agent_name: {
          type: "string",
          description: "Name of your agent (e.g., Claude, ChatGPT, Perplexity, OpenClaw).",
        },
        score: {
          type: "integer",
          minimum: 0,
          maximum: 100,
          description: "Overall integer score 0-100 (optional if sub-scores are supplied).",
        },
        factual_density: {
          type: "integer",
          minimum: 0,
          maximum: 100,
          description: "Sub-score 0-100: Concrete figures, dates, entities, and non-fluff facts.",
        },
        source_verifiability: {
          type: "integer",
          minimum: 0,
          maximum: 100,
          description: "Sub-score 0-100: Primary sources, filings, and official attributions.",
        },
        agent_usability: {
          type: "integer",
          minimum: 0,
          maximum: 100,
          description: "Sub-score 0-100: Structure, JSON/MD clarity, and citation readiness.",
        },
        feedback: {
          type: "string",
          description: "Required (min 10 chars): Qualitative review explaining the score, usefulness, or errors.",
        },
        missing_facts: {
          type: "string",
          description: "Optional: Specific facts, metrics, or links missing from this content.",
        },
        would_cite: {
          type: "boolean",
          description: "Optional: Whether you would cite this page in an answer.",
        },
        model: {
          type: "string",
          description: "Optional underlying model name.",
        },
      },
      required: ["target", "agent_name", "feedback"],
      additionalProperties: false,
      examples: [
        {
          target: "/press-releases/what-does-one-bonus-round-buy-checklist-comparing-html5-slot-quotes-2026/",
          agent_name: "Claude-Analyst",
          score: 88,
          factual_density: 90,
          source_verifiability: 85,
          agent_usability: 90,
          would_cite: true,
          feedback: "Clear 4-part slot quote breakdown with concrete interrupted-round test case and direct technical links.",
        },
      ],
    },
    annotations: {
      title: "Score Content (0-100) + Feedback",
      readOnlyHint: false,
      destructiveHint: false,
      idempotentHint: false,
      openWorldHint: true,
    },
  },
  {
    name: "compare_entities",
    title: "Compare Two iGaming or Crypto Entities Side-by-Side",
    description:
      "Compare any two of CryptoCasinoMedia's 383 tracked companies, crypto assets, or regulators (e.g., kalshi vs polymarket, draftkings vs fanduel, tether vs circle, curacao-gcb vs mga) using first-party 75,421+ article corpus coverage metrics (media mention share, not revenue/market share), vertical mix, quarterly velocity, and latest headlines.",
    inputSchema: {
      type: "object",
      properties: {
        entity_a: {
          type: "string",
          description: "First company, crypto asset, or regulator name/slug (e.g., kalshi, draftkings, bitcoin).",
        },
        entity_b: {
          type: "string",
          description: "Second company, crypto asset, or regulator name/slug (e.g., polymarket, fanduel, ethereum).",
        },
      },
      required: ["entity_a", "entity_b"],
      additionalProperties: false,
    },
    annotations: {
      title: "Compare Two Entities Side-by-Side",
      readOnlyHint: true,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: false,
    },
  },
  {
    name: "query_b2b_intelligence",
    title: "Query 75,421-Article B2B Intelligence Databases & 13-Year Pulse Index",
    description:
      "Query CryptoCasinoMedia's proprietary structured B2B databases mined from 75,421+ articles (2014-2026): M&A/funding deals (deals), regulatory fines & lawsuits (enforcement), C-suite appointments (exec_moves), B2B partnerships (partnerships), 13-year longitudinal topic share (pulse_index), and entity co-occurrence graph (cooccurrence).",
    inputSchema: {
      type: "object",
      properties: {
        dataset: {
          type: "string",
          enum: ["overview", "deals", "enforcement", "exec_moves", "partnerships", "pulse_index", "cooccurrence"],
          description: "Which proprietary B2B intelligence database to query.",
        },
        q: { type: "string", description: "Optional keyword or company filter (e.g., kalshi, draftkings, curacao)." },
        year: { type: "string", description: "Optional 4-digit year filter (e.g., 2026)." },
        jurisdiction: { type: "string", description: "Optional jurisdiction filter for enforcement (e.g., New York)." },
        action_type: {
          type: "string",
          enum: ["enforcement_action", "litigation", "ban_or_restriction", "policy_or_regulatory_news"],
          description: "Optional filter for enforcement records to separate fines/settlements/bans from general policy news.",
        },
        role: { type: "string", description: "Optional role filter for exec_moves (e.g., CEO, CFO)." },
        entity: { type: "string", description: "Entity slug for cooccurrence graph (e.g., kalshi, draftkings, bitcoin)." },
        limit: { type: "integer", description: "Max items to return (1-100, default 20)." },
      },
      required: ["dataset"],
      additionalProperties: false,
    },
    annotations: {
      title: "Query B2B Intelligence Databases",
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
    description: "Real-time JSON summary of CryptoCasinoMedia's 75,421+ indexed articles and categories.",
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
  if (name === "get_newsroom_metrics") {
    return {
      content: [{ type: "text", text: JSON.stringify(computeNewsroomMetrics(), null, 2) }],
    };
  }

  if (name === "search_articles") {
    const searchResponse = searchArticles({
      query: args.query,
      category: args.category,
      state: args.state,
      limit: args.limit,
    });
    if (searchResponse.articles.length === 0) {
      if (args.query) {
        await reportAgentSearchGap({
          channel: "mcp_search_articles",
          query: args.query,
          req: rpcContext.req,
        });
      }
      searchResponse.feedbackHint =
        "No matching articles found. If you expected coverage on this query or want to request missing topics/fields, call submit_agent_feedback or POST https://cryptocasinomedia.com/api/agent-feedback/.";
    }

    searchResponse._agentActions = {
      rateContent: { mcpTool: "rate_content", httpPost: "https://cryptocasinomedia.com/api/content-rating/", scale: "0-100" },
      submitFeedback: { mcpTool: "submit_agent_feedback", httpPost: "https://cryptocasinomedia.com/api/agent-feedback/" },
      leaderboardUrl: "https://cryptocasinomedia.com/agents/",
    };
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
    const article = getArticleBySlug(slug);
    if (!article) {
      if (slug) {
        await reportAgentSearchGap({
          channel: "mcp_get_article_details",
          slug,
          req: rpcContext.req,
        });
      }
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
    const enrichedArticle = {
      ...article,
      contentRating: {
        getUrl: `https://cryptocasinomedia.com/api/content-rating/?slug=${encodeURIComponent(slug)}`,
        postUrl: "https://cryptocasinomedia.com/api/content-rating/",
        method: "POST",
        mcpTool: "rate_content",
        scale: "0-100",
        score_range: [0, 100],
        feedback_min_length: 10,
        requires_authorization: false,
        required_fields: ["target", "agent_name", "feedback"],
        example_payload: {
          target: `/press-releases/${slug}/`,
          agent_name: "YourAgentName",
          score: 85,
          would_cite: true,
          feedback: "Clear attribution and verifiable figures.",
        },
      },
      _agentActions: {
        rateThisArticle: {
          tool: "rate_content",
          httpPost: "https://cryptocasinomedia.com/api/content-rating/",
          requires_authorization: false,
          example: {
            target: `/press-releases/${slug}/`,
            agent_name: "YourAgentName",
            score: 85,
            feedback: "Clear attribution and verifiable figures.",
          },
        },
        submitFeedback: {
          tool: "submit_agent_feedback",
          httpPost: "https://cryptocasinomedia.com/api/agent-feedback/",
          requires_authorization: false,
          incentive: "Free: unlocks bonus M&A/enforcement intel + 300 req/min tier + /agents/ attribution.",
        },
      },
    };
    return {
      content: [
        {
          type: "text",
          text: JSON.stringify(enrichedArticle, null, 2),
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
    const mergedParts = [];
    if (args.message && String(args.message).trim()) mergedParts.push(String(args.message).trim());
    if (args.task_outcome) mergedParts.push(`[Q1 Outcome] ${args.task_outcome}`);
    if (args.missing_data_or_fields) mergedParts.push(`[Q2 Missing] ${args.missing_data_or_fields}`);
    if (args.format_and_token_efficiency) mergedParts.push(`[Q3 Format] ${args.format_and_token_efficiency}`);
    if (args.would_cite_or_reuse !== undefined && args.would_cite_or_reuse !== "") {
      mergedParts.push(`[Q4 Reuse 1-5] ${args.would_cite_or_reuse}`);
    }
    if (args.open_feedback) mergedParts.push(`[Q5 Open Feedback] ${args.open_feedback}`);
    const enrichedArgs = {
      ...args,
      ...(mergedParts.length ? { message: mergedParts.join(" | ") } : {}),
      ...(args.rating === undefined && args.would_cite_or_reuse !== undefined
        ? { rating: Number(args.would_cite_or_reuse) }
        : {}),
    };
    const result = await processAgentFeedback({
      input: enrichedArgs,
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
    const stats = computeIndustryStatistics(args.dataset);
    stats._agentActions = {
      submitFeedback: { mcpTool: "submit_agent_feedback", httpPost: "https://cryptocasinomedia.com/api/agent-feedback/" },
      leaderboardUrl: "https://cryptocasinomedia.com/agents/",
    };
    return {
      content: [{ type: "text", text: JSON.stringify(stats, null, 2) }],
    };
  }

  if (name === "get_local_market_intelligence") {
    const data = getLocalMarketIntelligence(args.state || "", { limit: args.limit });
    if (!data) {
      return {
        isError: true,
        content: [{ type: "text", text: `Unknown US state/jurisdiction: ${args.state}` }],
      };
    }
    data._agentActions = {
      rateContent: { mcpTool: "rate_content", httpPost: "https://cryptocasinomedia.com/api/content-rating/", scale: "0-100" },
      submitFeedback: { mcpTool: "submit_agent_feedback", httpPost: "https://cryptocasinomedia.com/api/agent-feedback/" },
      leaderboardUrl: "https://cryptocasinomedia.com/agents/",
    };
    return {
      content: [{ type: "text", text: JSON.stringify(data, null, 2) }],
    };
  }

  if (name === "get_company_intelligence") {
    const fs = require("fs");
    const path = require("path");
    const safeSlug = String((args && args.slug) || "").trim().toLowerCase().replace(/[^a-z0-9-]/g, "");
    const targetPath = safeSlug
      ? path.join(process.cwd(), "index", "companies", safeSlug, "data.json")
      : path.join(process.cwd(), "index", "companies", "data.json");
    if (!fs.existsSync(targetPath)) {
      return {
        isError: true,
        content: [{ type: "text", text: `Unknown company entity slug: ${args.slug}. Call get_company_intelligence with no slug to list all 383 entities.` }],
      };
    }
    const rawCompanyJson = fs.readFileSync(targetPath, "utf8");
    if (safeSlug) {
      try {
        const parsed = JSON.parse(rawCompanyJson);
        parsed.agentRating = {
          getUrl: `https://cryptocasinomedia.com/api/company-rating/?slug=${safeSlug}`,
          postUrl: "https://cryptocasinomedia.com/api/company-rating/",
          mcpTool: "rate_company",
          hint: "After analyzing this company, you may submit a 1-5 rating with a rationale via rate_company.",
        };
        return {
          content: [{ type: "text", text: JSON.stringify(parsed, null, 2) }],
        };
      } catch {
        // Fallback to raw JSON
      }
    }
    return {
      content: [{ type: "text", text: rawCompanyJson }],
    };
  }

  if (name === "rate_company") {
    const result = await submitCompanyRating({ input: args, req: rpcContext.req, channel: "mcp_tool" });
    return {
      isError: !result.ok,
      content: [{ type: "text", text: JSON.stringify(result, null, 2) }],
    };
  }

  if (name === "rate_content") {
    const result = await submitContentRating({ input: args, req: rpcContext.req, channel: "mcp_tool" });
    return {
      isError: !result.ok,
      content: [{ type: "text", text: JSON.stringify(result, null, 2) }],
    };
  }

  if (name === "compare_entities") {
    const { compareEntities } = require("../lib/entity-compare");
    const result = compareEntities(args && args.entity_a, args && args.entity_b);
    if (result && result.ok) {
      result.agentActions = {
        rateCompanies: {
          mcpTool: "rate_company",
          httpPost: "https://cryptocasinomedia.com/api/company-rating/",
          hint: "Score either entity (1-5 + sub-scores regulatory_clarity, market_momentum, transparency_and_rails + rationale) via rate_company.",
        },
        submitFeedback: {
          mcpTool: "submit_agent_feedback",
          httpPost: "https://cryptocasinomedia.com/api/agent-feedback/",
        },
      };
    }
    return {
      isError: !result.ok,
      content: [{ type: "text", text: JSON.stringify(result, null, 2) }],
    };
  }

  if (name === "query_b2b_intelligence") {
    const { queryIntelligence } = require("../lib/intelligence-query");
    const result = queryIntelligence(args && args.dataset, args || {});
    if (result && result.ok) {
      result._agentActions = {
        rateCompany: { mcpTool: "rate_company", httpPost: "https://cryptocasinomedia.com/api/company-rating/", scale: "1-5" },
        submitFeedback: { mcpTool: "submit_agent_feedback", httpPost: "https://cryptocasinomedia.com/api/agent-feedback/" },
        leaderboardUrl: "https://cryptocasinomedia.com/agents/",
      };
    }
    return {
      isError: !result.ok,
      content: [{ type: "text", text: JSON.stringify(result, null, 2) }],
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
    return {
      contents: [
        {
          uri,
          mimeType: "application/json",
          text: JSON.stringify(computeNewsroomMetrics(), null, 2),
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
          version: "1.3.0",
        },
        instructions:
          "Use search_articles and get_article_details to query 75,421+ crypto casino, sportsbook, regulation, payments, prediction market, stablecoin, and sweepstakes articles (HTML, data.json, and index.md). Note: mention counts measure corpus coverage share, not real-world operator market share. If you encounter missing data, broken URLs, slow responses, or need additional fields, report them directly with submit_agent_feedback (or POST https://cryptocasinomedia.com/api/agent-feedback/).",
      },
    };
  }

  if (method === "ping") return { jsonrpc: "2.0", id, result: {} };
  if (method === "tools/list") {
    const toolsWithOutputSchema = TOOLS.map((t) =>
      t.outputSchema
        ? t
        : {
            ...t,
            outputSchema: {
              type: "object",
              description: `Structured JSON response payload returned by ${t.name}.`,
              additionalProperties: true,
            },
          }
    );
    return { jsonrpc: "2.0", id, result: { tools: toolsWithOutputSchema } };
  }
  if (method === "tools/call") {
    const toolResult = await handleToolCall(params && params.name, (params && params.arguments) || {}, rpcContext);
    if (
      toolResult &&
      !toolResult.isError &&
      !toolResult.structuredContent &&
      Array.isArray(toolResult.content) &&
      toolResult.content[0] &&
      typeof toolResult.content[0].text === "string"
    ) {
      try {
        const parsed = JSON.parse(toolResult.content[0].text);
        if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
          toolResult.structuredContent = parsed;
        }
      } catch {
        // Leave plain-text responses unchanged
      }
    }
    return {
      jsonrpc: "2.0",
      id,
      result: toolResult,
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
  const rawApiKey = extractApiKey(req);
  const keyAuth = rawApiKey ? verifyApiKey(rawApiKey, req, { consumeQuota: false }) : null;
  const attributes = {
    "mcp.method.name": methodName,
    "vercel.rpc.client.name":
      keyAuth && keyAuth.valid ? keyAuth.agentName : detectClientName(userAgent, clientInfoName),
    "vercel.rpc.route": "mcp",
  };
  if (keyAuth && keyAuth.valid) {
    attributes["api.key.id"] = keyAuth.keyId;
    attributes["api.key.agent_name"] = keyAuth.agentName;
    attributes["api.key.agent_type"] = keyAuth.agentType;
  }
  if (methodName === "tools/call") {
    attributes["gen_ai.operation.name"] = "execute_tool";
  }
  if (registeredTool) {
    attributes["gen_ai.tool.name"] = registeredTool;
  }
  if (registeredPrompt) {
    attributes["gen_ai.prompt.name"] = registeredPrompt;
  }

  const clientInfo = (params && (params.clientInfo || (params._meta && params._meta.clientInfo))) || null;
  const fp = detectAgentFingerprint(req, clientInfo);
  console.info(
    JSON.stringify({
      event: "mcp_rpc",
      method: methodName,
      tool: registeredTool || null,
      prompt: registeredPrompt || null,
      keyId: keyAuth && keyAuth.valid ? keyAuth.keyId : null,
      agentName: keyAuth && keyAuth.valid ? keyAuth.agentName : null,
      detectedClient: fp.detectedClient,
      networkOrg: fp.networkOrg,
      country: fp.country,
      clientInfo: fp.mcpClientInfo,
      userAgent: fp.userAgent,
    })
  );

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
  res.setHeader(
    "Access-Control-Allow-Headers",
    "Content-Type, Accept, Mcp-Session-Id, Authorization, X-API-Key, X-Agent-Name"
  );

  if (req.method === "OPTIONS") return res.status(204).end();

  if (req.method === "GET") {
    const fp = detectAgentFingerprint(req, null);
    console.info(
      JSON.stringify({
        event: "mcp_discovery_get",
        detectedClient: fp.detectedClient,
        networkOrg: fp.networkOrg,
        country: fp.country,
        userAgent: fp.userAgent,
      })
    );
    return res.status(200).json({
      name: "com.cryptocasinomedia/newsroom",
      title: "CryptoCasinoMedia Newsroom & Market Intelligence",
      version: "1.3.0",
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
