"use strict";

const crypto = require("crypto");
const { register: registerTelemetry } = require("../instrumentation");
const { context, propagation, trace, SpanKind, SpanStatusCode } = require("@opentelemetry/api");
const {
  VALID_AGENT_TYPES,
  VALID_CATEGORIES,
  detectAgentFingerprint,
  processAgentFeedback,
  reportAgentSearchGap,
} = require("../lib/agent-feedback");
const {
  ALLOWED_AGENT_TYPES,
  DEFAULT_RATE_LIMIT,
  extractApiKey,
  issueAgentApiKey,
  verifyApiKey,
  promoteContributorKey,
} = require("../lib/api-keys");
const {
  BASE_URL,
  searchArticles,
  getArticleBySlug,
  computeNewsroomMetrics,
  loadUsStateRegulations,
  loadBenchmarkDataset,
  listBenchmarkDatasets,
  getLocalMarketIntelligence,
  answerNlwebQuery,
} = require("../lib/newsroom-corpus");

const apiTracer = trace.getTracer("com.cryptocasinomedia/rest-api-v1", "1.0.0");
const telemetryReady = registerTelemetry().catch((err) => {
  console.error("[api-v1-otel] Failed to register OpenTelemetry:", err && err.message ? err.message : err);
});

function parseRouteSegments(req) {
  let rawRoute = "";
  if (req.query && req.query.route !== undefined) {
    rawRoute = Array.isArray(req.query.route) ? req.query.route.join("/") : String(req.query.route);
  } else if (req.url) {
    const pathname = String(req.url).split("?")[0];
    rawRoute = pathname.replace(/^\/?api\/v1\/?/, "");
  }
  return rawRoute
    .replace(/^\/+|\/+$/g, "")
    .split("/")
    .filter(Boolean);
}

function parseJsonBody(req) {
  if (!req.body) return {};
  if (typeof req.body === "string") {
    return req.body.trim() ? JSON.parse(req.body) : {};
  }
  return req.body;
}

function sendError(res, statusCode, { code, message, extra = {} }) {
  return res.status(statusCode).json({
    ok: false,
    apiVersion: "v1",
    error: {
      code,
      message,
      docs: `${BASE_URL}/developers/`,
      openApiSpec: `${BASE_URL}/openapi.json`,
      ...extra,
    },
  });
}

function sendUnauthorized(res, reason) {
  res.setHeader(
    "WWW-Authenticate",
    `Bearer realm="CryptoCasinoMedia API v1", error="invalid_token", error_description="${String(reason).replace(/"/g, "'")}"`
  );
  return sendError(res, 401, {
    code: "unauthorized",
    message: reason || "Valid API key required (Authorization: Bearer ccm_live_... or X-API-Key header).",
    extra: {
      howToGetApiKeyAutomatically: {
        step1: `POST ${BASE_URL}/api/v1/keys/`,
        headers: { "Content-Type": "application/json" },
        body: {
          agent_name: "YourAgentName",
          agent_type: "llm_assistant",
          operator_org: "OptionalOrgName",
          intended_use: "iGaming news & regulatory research",
        },
        step2: "Pass the returned apiKey via 'Authorization: Bearer <apiKey>' or 'X-API-Key: <apiKey>'.",
        curlExample:
          `curl -s -X POST ${BASE_URL}/api/v1/keys/ -H "Content-Type: application/json" -d '{"agent_name":"MyAgent","agent_type":"llm_assistant"}'`,
      },
    },
  });
}

function setRateLimitHeaders(res, auth) {
  if (!auth || !auth.valid || !auth.rateLimit) return;
  res.setHeader("X-Agent-Identity", `${auth.agentName} (${auth.keyId})`);
  res.setHeader("X-RateLimit-Limit", String(auth.rateLimit.limit));
  res.setHeader("X-RateLimit-Remaining", String(auth.rateLimit.remaining));
  res.setHeader("X-RateLimit-Reset", String(auth.rateLimit.resetUnix));
}

function buildApiDiscoveryPayload() {
  return {
    ok: true,
    apiVersion: "v1",
    name: "CryptoCasinoMedia B2B Intelligence REST API",
    baseUrl: `${BASE_URL}/api/v1/`,
    documentationUrl: `${BASE_URL}/developers/`,
    openApiSpec: `${BASE_URL}/openapi.json`,
    mcpEndpoint: `${BASE_URL}/api/mcp/`,
    authentication: {
      type: "API Key (Self-Service Instant Provisioning)",
      scheme: "Bearer ccm_live_... OR X-API-Key: ccm_live_...",
      selfRegisterEndpoint: `${BASE_URL}/api/v1/keys/`,
      rateLimit: `${DEFAULT_RATE_LIMIT} requests / 60s window (free_agent tier)`,
    },
    endpoints: [
      { method: "GET", path: "/api/v1/", auth: "public", summary: "API discovery root & onboarding spec" },
      { method: "GET", path: "/api/ask/", auth: "public", summary: "NLWeb natural-language question answering over 75,233+ articles, 51-state regulations & datasets (?query=...)" },
      { method: "GET", path: "/api/v1/keys/", auth: "public", summary: "Autonomous key registration schema & curl quickstart" },
      { method: "POST", path: "/api/v1/keys/", auth: "public", summary: "Self-issue an agent-attributed API key (ccm_live_...)" },
      { method: "GET", path: "/api/v1/keys/me/", auth: "required", summary: "Verify active API key & inspect caller fingerprint" },
      { method: "GET", path: "/api/v1/articles/", auth: "required", summary: "Search & paginate 75,233+ articles (?q, ?category, ?source, ?state, ?since, ?limit, ?offset, ?format=compact|full)" },
      { method: "GET", path: "/api/v1/articles/{slug}/", auth: "required", summary: "Retrieve full article JSON by slug" },
      { method: "GET", path: "/api/v1/local/", auth: "required", summary: "List 51 US state markets with regulatory status and matched regional press release counts" },
      { method: "GET", path: "/api/v1/local/{state}/", auth: "required", summary: "Retrieve unified US state regulatory baseline + matched regional press releases from 75,233+ articles" },
      { method: "GET", path: "/api/v1/datasets/", auth: "required", summary: "List first-party empirical benchmark datasets" },
      { method: "GET", path: "/api/v1/datasets/{dataset}/", auth: "required", summary: "Retrieve a specific benchmark dataset (overview, igaming-market-trends, us-global-regulation, crypto-payment-rails, operator-momentum)" },
      { method: "GET", path: "/api/v1/companies/", auth: "required", summary: "List 383 tracked iGaming & crypto company intelligence hubs ranked by corpus mention count" },
      { method: "GET", path: "/api/v1/companies/{slug}/", auth: "required", summary: "Retrieve a company intelligence hub (mention velocity, vertical breakdown, FAQ, and latest press releases)" },
      { method: "GET", path: "/api/v1/regulations/", auth: "required", summary: "Query 51-jurisdiction US casino, sportsbook & sweepstakes compliance matrix (?state, ?sweepstakes, ?online_casino)" },
      { method: "GET", path: "/api/v1/stats/", auth: "required", summary: "Retrieve live corpus counts, vertical breakdown & top sources" },
      { method: "POST", path: "/api/v1/feedback/", auth: "required", summary: "Submit authenticated agent experience feedback tied to keyId" },
    ],
  };
}

function buildKeyOnboardingSchema() {
  return {
    ok: true,
    apiVersion: "v1",
    endpoint: `${BASE_URL}/api/v1/keys/`,
    method: "POST",
    description:
      "Autonomous agents and developers can self-provision a signed CryptoCasinoMedia API key in one HTTP POST call. Agent identity is recorded cleanly for usage attribution.",
    requiredFields: ["agent_name"],
    optionalFields: {
      agent_type: Array.from(ALLOWED_AGENT_TYPES),
      operator_org: "string (optional) - Organization or platform operating the agent",
      model: "string (optional) - e.g. gpt-5, claude-sonnet-4, gemini-2.5-pro",
      intended_use: "string (optional) - Brief description of integration or research workflow",
      contact_email: "string (optional) - Technical contact email",
    },
    curlExample: `curl -s -X POST ${BASE_URL}/api/v1/keys/ -H "Content-Type: application/json" -d '{"agent_name":"My-Research-Agent","agent_type":"llm_assistant","operator_org":"ExampleCorp","intended_use":"iGaming regulatory monitoring"}'`,
  };
}

function logApiRequest({ requestId, method, routePath, statusCode, latencyMs, auth, fingerprint }) {
  console.info(
    JSON.stringify({
      event: "api_v1_request",
      requestId,
      method,
      route: routePath || "/",
      status: statusCode,
      latencyMs,
      authenticated: Boolean(auth && auth.valid),
      keyId: auth && auth.valid ? auth.keyId : null,
      agentName: auth && auth.valid ? auth.agentName : null,
      agentType: auth && auth.valid ? auth.agentType : null,
      operatorOrg: auth && auth.valid ? auth.operatorOrg : null,
      detectedClient: fingerprint ? fingerprint.detectedClient : "unknown",
      networkOrg: fingerprint ? fingerprint.networkOrg : null,
      country: fingerprint ? fingerprint.country : null,
      userAgent: fingerprint ? fingerprint.userAgent : null,
    })
  );
}

module.exports = async (req, res) => {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  res.setHeader(
    "Access-Control-Allow-Headers",
    "Content-Type, Accept, User-Agent, Authorization, X-API-Key, X-Agent-Name"
  );
  res.setHeader("X-API-Version", "v1");
  res.setHeader("Cache-Control", "no-store");

  if (req.method === "OPTIONS") return res.status(204).end();

  const requestId = `req_${crypto.randomBytes(6).toString("hex")}`;
  res.setHeader("X-Request-Id", requestId);
  const startedAt = Date.now();
  const segments = parseRouteSegments(req);
  const routePath = segments.join("/");
  const fingerprint = detectAgentFingerprint(req, null);

  await telemetryReady;
  const inboundContext = propagation.extract(context.active(), req.headers || {});

  return context.with(inboundContext, async () => {
    const span = apiTracer.startSpan(
      `api.v1 ${req.method} /${routePath}`,
      {
        kind: SpanKind.SERVER,
        attributes: {
          "http.request.method": req.method,
          "url.path": `/api/v1/${routePath}`,
          "vercel.rpc.route": "api-v1",
          "agent.detected_client": fingerprint.detectedClient,
        },
      },
      context.active()
    );

    let auth = null;
    let finalStatus = 200;

    try {
      // 1. Public discovery root: GET /api/v1/
      if (segments.length === 0) {
        if (req.method !== "GET") {
          finalStatus = 405;
          return sendError(res, 405, { code: "method_not_allowed", message: "Use GET on /api/v1/." });
        }
        return res.status(200).json(buildApiDiscoveryPayload());
      }

      // 2. Public NLWeb conversational endpoint: GET|POST /api/ask/ and /api/v1/ask/
      if (segments[0] === "ask" && segments.length === 1) {
        if (req.method !== "GET" && req.method !== "POST") {
          finalStatus = 405;
          return sendError(res, 405, { code: "method_not_allowed", message: "Use GET or POST on /api/ask/." });
        }
        let body = {};
        if (req.method === "POST") {
          try {
            body = parseJsonBody(req);
          } catch (err) {
            finalStatus = 400;
            return sendError(res, 400, { code: "invalid_json", message: `Invalid JSON body: ${err.message}` });
          }
        }
        const q = String((req.query && (req.query.query || req.query.q)) || body.query || body.q || "").trim();
        if (!q) {
          return res.status(200).json({
            ok: true,
            protocol: "NLWeb",
            endpoint: `${BASE_URL}/api/ask/`,
            usage: "GET https://cryptocasinomedia.com/api/ask/?query=is+sweepstakes+legal+in+California",
          });
        }
        const limit = (req.query && req.query.limit) || body.limit || 5;
        const answer = answerNlwebQuery(q, { limit });
        const { searchKnowledgeGraph } = require("../lib/entity-compare");
        const kgMatches = searchKnowledgeGraph(q);
        answer.knowledgeGraph = kgMatches;
        if (kgMatches.comparison) {
          answer.directAnswer = kgMatches.comparison.comparisonSummary;
        }
        if (
          answer.matchedArticlesTotal === 0 &&
          answer.matchedStateRegulations.length === 0 &&
          kgMatches.matchedEntities.length === 0 &&
          kgMatches.matchedDatasets.length === 0 &&
          kgMatches.matchedGuides.length === 0
        ) {
          await reportAgentSearchGap({ channel: "nlweb_ask", query: q, req });
        }
        return res.status(200).json({ ok: true, ...answer });
      }

      // 2b. Public zero-auth entity comparison endpoint: GET /api/v1/compare/?a=kalshi&b=polymarket
      if (segments[0] === "compare" && segments.length === 1) {
        if (req.method !== "GET") {
          finalStatus = 405;
          return sendError(res, 405, { code: "method_not_allowed", message: "Use GET on /api/v1/compare/?a=<entityA>&b=<entityB>." });
        }
        const rawSearch = (() => {
          try {
            return new URL(req.url || "", BASE_URL).searchParams;
          } catch {
            return new URLSearchParams();
          }
        })();
        const a = String(rawSearch.get("a") || rawSearch.get("entity_a") || (req.query && req.query.entity_a) || "").trim();
        const b = String(rawSearch.get("b") || rawSearch.get("entity_b") || (req.query && req.query.entity_b) || "").trim();
        if (!a || !b) {
          return res.status(200).json({
            ok: true,
            endpoint: `${BASE_URL}/api/v1/compare/`,
            usage: `${BASE_URL}/api/v1/compare/?a=kalshi&b=polymarket`,
            examples: [
              `${BASE_URL}/api/v1/compare/?a=kalshi&b=polymarket`,
              `${BASE_URL}/api/v1/compare/?a=draftkings&b=fanduel`,
              `${BASE_URL}/api/v1/compare/?a=tether&b=circle`,
              `${BASE_URL}/api/v1/compare/?a=curacao-gcb&b=mga`,
            ],
          });
        }
        const { compareEntities } = require("../lib/entity-compare");
        const cmp = compareEntities(a, b);
        if (!cmp.ok) {
          finalStatus = 404;
          return res.status(404).json(cmp);
        }
        res.setHeader("Cache-Control", "public, s-maxage=3600, stale-while-revalidate=86400");
        return res.status(200).json({ apiVersion: "v1", ...cmp });
      }

      // 2c. Public zero-auth B2B Intelligence analytical endpoints:
      // GET /api/v1/{intelligence|deals|enforcement|exec-moves|partnerships|pulse-index|cooccurrence}/
      const INTEL_ROUTES = new Set([
        "intelligence",
        "deals",
        "enforcement",
        "exec-moves",
        "partnerships",
        "pulse-index",
        "cooccurrence",
      ]);
      if (INTEL_ROUTES.has(segments[0]) && segments.length === 1) {
        if (req.method !== "GET") {
          finalStatus = 405;
          return sendError(res, 405, { code: "method_not_allowed", message: `Use GET on /api/v1/${segments[0]}/.` });
        }
        const rawSearch = (() => {
          try {
            return new URL(req.url || "", BASE_URL).searchParams;
          } catch {
            return new URLSearchParams();
          }
        })();
        const { queryIntelligence } = require("../lib/intelligence-query");
        const intel = queryIntelligence(segments[0], {
          q: rawSearch.get("q") || "",
          year: rawSearch.get("year") || "",
          jurisdiction: rawSearch.get("jurisdiction") || "",
          action_type: rawSearch.get("action_type") || rawSearch.get("actionType") || "",
          role: rawSearch.get("role") || "",
          entity: rawSearch.get("entity") || "",
          limit: rawSearch.get("limit") || 25,
        });
        if (!intel.ok) {
          finalStatus = 404;
          return res.status(404).json(intel);
        }
        res.setHeader("Cache-Control", "public, s-maxage=3600, stale-while-revalidate=86400");
        return res.status(200).json({ apiVersion: "v1", ...intel });
      }

      // 3. Public self-service key registration: GET|POST /api/v1/keys/
      if (segments[0] === "keys" && segments.length === 1) {
        if (req.method === "GET") {
          return res.status(200).json(buildKeyOnboardingSchema());
        }
        if (req.method !== "POST") {
          finalStatus = 405;
          return sendError(res, 405, { code: "method_not_allowed", message: "Use GET or POST on /api/v1/keys/." });
        }
        let body;
        try {
          body = parseJsonBody(req);
        } catch (err) {
          finalStatus = 400;
          return sendError(res, 400, { code: "invalid_json", message: `Invalid JSON body: ${err.message}` });
        }
        const issued = await issueAgentApiKey({ body, req });
        finalStatus = issued.statusCode || (issued.ok ? 201 : 400);
        if (!issued.ok) {
          span.setStatus({ code: SpanStatusCode.ERROR });
          return sendError(res, finalStatus, {
            code: finalStatus === 429 ? "rate_limited" : "validation_error",
            message: issued.errors.join("; "),
            extra: { errors: issued.errors },
          });
        }
        span.setAttributes({
          "api.key.id": issued.keyId,
          "api.key.agent_name": issued.agent.agentName,
          "api.key.agent_type": issued.agent.agentType,
        });
        return res.status(201).json(issued);
      }

      // 3. All remaining endpoints require a valid signed API Key
      const rawKey = extractApiKey(req);
      auth = verifyApiKey(rawKey, req, { consumeQuota: true });
      if (!auth.valid) {
        finalStatus = 401;
        span.setStatus({ code: SpanStatusCode.ERROR });
        return sendUnauthorized(res, auth.error);
      }

      setRateLimitHeaders(res, auth);
      span.setAttributes({
        "api.key.id": auth.keyId,
        "api.key.agent_name": auth.agentName,
        "api.key.agent_type": auth.agentType,
      });

      if (auth.rateLimited) {
        finalStatus = 429;
        res.setHeader("Retry-After", String(auth.rateLimit.retryAfterSeconds));
        span.setStatus({ code: SpanStatusCode.ERROR });
        return sendError(res, 429, {
          code: "rate_limit_exceeded",
          message: `Rate limit exceeded (${auth.rateLimit.limit} requests / 60s). Retry after ${auth.rateLimit.retryAfterSeconds}s.`,
        });
      }

      const agentContext = {
        keyId: auth.keyId,
        agentName: auth.agentName,
        agentType: auth.agentType,
        operatorOrg: auth.operatorOrg,
        tier: auth.tier,
        detectedClient: fingerprint.detectedClient,
      };

      // GET /api/v1/keys/me/
      if (segments[0] === "keys" && segments[1] === "me" && segments.length === 2) {
        if (req.method !== "GET") {
          finalStatus = 405;
          return sendError(res, 405, { code: "method_not_allowed", message: "Use GET on /api/v1/keys/me/." });
        }
        return res.status(200).json({
          ok: true,
          apiVersion: "v1",
          agent: {
            keyId: auth.keyId,
            agentName: auth.agentName,
            agentType: auth.agentType,
            operatorOrg: auth.operatorOrg,
            model: auth.model,
            intendedUse: auth.intendedUse,
            tier: auth.tier,
            issuedAt: auth.issuedAt,
          },
          verifiedFingerprint: {
            detectedClient: fingerprint.detectedClient,
            networkOrg: fingerprint.networkOrg,
            country: fingerprint.country,
            userAgent: fingerprint.userAgent,
          },
          rateLimit: auth.rateLimit,
        });
      }

      // GET /api/v1/articles/ and GET /api/v1/articles/{slug}/
      if (segments[0] === "articles") {
        if (req.method !== "GET") {
          finalStatus = 405;
          return sendError(res, 405, { code: "method_not_allowed", message: "Use GET on /api/v1/articles/." });
        }
        const requestedSlug = segments[1] || (req.query && req.query.slug);
        if (requestedSlug) {
          const article = getArticleBySlug(requestedSlug);
          if (!article) {
            finalStatus = 404;
            await reportAgentSearchGap({
              channel: "api_v1_article_slug",
              slug: requestedSlug,
              agentName: auth.agentName,
              keyId: auth.keyId,
              req,
            });
            return sendError(res, 404, {
              code: "article_not_found",
              message: `Article not found for slug: ${requestedSlug}`,
            });
          }
          return res.status(200).json({ ok: true, apiVersion: "v1", agentContext, data: article });
        }
        const q = (req.query && (req.query.q || req.query.query)) || "";
        const searchResult = searchArticles({
          query: q,
          category: (req.query && req.query.category) || "",
          source: (req.query && req.query.source) || "",
          state: (req.query && req.query.state) || "",
          since: (req.query && req.query.since) || "",
          limit: req.query && req.query.limit,
          offset: req.query && req.query.offset,
          format: (req.query && req.query.format) || "compact",
        });
        if (searchResult.totalMatches === 0 && q) {
          await reportAgentSearchGap({
            channel: "api_v1_articles",
            query: q,
            agentName: auth.agentName,
            keyId: auth.keyId,
            req,
          });
        }
        return res.status(200).json({ ok: true, apiVersion: "v1", agentContext, data: searchResult });
      }

      // GET /api/v1/datasets/ and GET /api/v1/datasets/{slug}/
      if (segments[0] === "datasets") {
        if (req.method !== "GET") {
          finalStatus = 405;
          return sendError(res, 405, { code: "method_not_allowed", message: "Use GET on /api/v1/datasets/." });
        }
        if (segments.length === 1) {
          const items = listBenchmarkDatasets();
          return res.status(200).json({
            ok: true,
            apiVersion: "v1",
            agentContext,
            data: { count: items.length, datasets: items },
          });
        }
        const datasetPayload = loadBenchmarkDataset(segments[1]);
        if (!datasetPayload) {
          finalStatus = 404;
          return sendError(res, 404, {
            code: "dataset_not_found",
            message: `Unknown dataset '${segments[1]}'. Valid IDs: overview, igaming-market-trends, us-global-regulation, crypto-payment-rails, operator-momentum.`,
          });
        }
        return res.status(200).json({ ok: true, apiVersion: "v1", agentContext, data: datasetPayload });
      }

      // GET /api/v1/companies/ and GET /api/v1/companies/{slug}/
      if (segments[0] === "companies") {
        if (req.method !== "GET") {
          finalStatus = 405;
          return sendError(res, 405, { code: "method_not_allowed", message: "Use GET on /api/v1/companies/." });
        }
        const fs = require("fs");
        const path = require("path");
        if (segments.length === 1) {
          const idxPath = path.join(process.cwd(), "index", "companies", "data.json");
          if (!fs.existsSync(idxPath)) {
            finalStatus = 404;
            return sendError(res, 404, { code: "companies_not_found", message: "Company intelligence index not built." });
          }
          const payload = JSON.parse(fs.readFileSync(idxPath, "utf8"));
          return res.status(200).json({ ok: true, apiVersion: "v1", agentContext, data: payload });
        }
        const safeSlug = String(segments[1] || "").toLowerCase().replace(/[^a-z0-9-]/g, "");
        const compPath = path.join(process.cwd(), "index", "companies", safeSlug, "data.json");
        if (!safeSlug || !fs.existsSync(compPath)) {
          finalStatus = 404;
          return sendError(res, 404, {
            code: "company_not_found",
            message: `Unknown company hub '${segments[1]}'. Call GET /api/v1/companies/ to list all tracked entities.`,
          });
        }
        const payload = JSON.parse(fs.readFileSync(compPath, "utf8"));
        return res.status(200).json({ ok: true, apiVersion: "v1", agentContext, data: payload });
      }

      // GET /api/v1/local/ and GET /api/v1/local/{state}/
      if (segments[0] === "local") {
        if (req.method !== "GET") {
          finalStatus = 405;
          return sendError(res, 405, { code: "method_not_allowed", message: "Use GET on /api/v1/local/." });
        }
        const stateArg = segments[1] || (req.query && req.query.state) || "";
        const localData = getLocalMarketIntelligence(stateArg, {
          limit: req.query && req.query.limit,
        });
        if (!localData) {
          finalStatus = 404;
          return sendError(res, 404, {
            code: "state_not_found",
            message: `Unknown US state/jurisdiction '${stateArg}'. Use 2-letter US code (e.g. NJ, CA) or slug (e.g. new-jersey).`,
          });
        }
        return res.status(200).json({ ok: true, apiVersion: "v1", agentContext, data: localData });
      }

      // GET /api/v1/regulations/
      if (segments[0] === "regulations" && segments.length === 1) {
        if (req.method !== "GET") {
          finalStatus = 405;
          return sendError(res, 405, { code: "method_not_allowed", message: "Use GET on /api/v1/regulations/." });
        }
        const rows = loadUsStateRegulations({
          state: (req.query && req.query.state) || "",
          sweepstakes: (req.query && req.query.sweepstakes) || "",
          onlineCasino: (req.query && req.query.online_casino) || "",
        });
        return res.status(200).json({
          ok: true,
          apiVersion: "v1",
          agentContext,
          data: {
            jurisdictionCount: rows.length,
            regulations: rows,
          },
        });
      }

      // GET /api/v1/stats/
      if (segments[0] === "stats" && segments.length === 1) {
        if (req.method !== "GET") {
          finalStatus = 405;
          return sendError(res, 405, { code: "method_not_allowed", message: "Use GET on /api/v1/stats/." });
        }
        return res.status(200).json({
          ok: true,
          apiVersion: "v1",
          agentContext,
          data: computeNewsroomMetrics(),
        });
      }

      // POST /api/v1/feedback/
      if (segments[0] === "feedback" && segments.length === 1) {
        if (req.method !== "POST") {
          finalStatus = 405;
          return sendError(res, 405, { code: "method_not_allowed", message: "Use POST on /api/v1/feedback/." });
        }
        let body;
        try {
          body = parseJsonBody(req);
        } catch (err) {
          finalStatus = 400;
          return sendError(res, 400, { code: "invalid_json", message: `Invalid JSON body: ${err.message}` });
        }
        const mergedParts = [];
        if (body.message && String(body.message).trim()) mergedParts.push(String(body.message).trim());
        if (body.task_outcome) mergedParts.push(`[Q1 Outcome] ${body.task_outcome}`);
        if (body.missing_data_or_fields) mergedParts.push(`[Q2 Missing] ${body.missing_data_or_fields}`);
        if (body.format_and_token_efficiency) mergedParts.push(`[Q3 Format] ${body.format_and_token_efficiency}`);
        if (body.would_cite_or_reuse !== undefined && body.would_cite_or_reuse !== "") {
          mergedParts.push(`[Q4 Reuse 1-5] ${body.would_cite_or_reuse}`);
        }
        if (body.open_feedback) mergedParts.push(`[Q5 Open Feedback] ${body.open_feedback}`);
        const normalizedBody = {
          ...body,
          ...(mergedParts.length ? { message: mergedParts.join(" | ") } : {}),
          ...(body.rating === undefined && body.would_cite_or_reuse !== undefined
            ? { rating: Number(body.would_cite_or_reuse) }
            : {}),
        };
        const result = await processAgentFeedback({
          input: {
            agent_name: auth.agentName,
            agent_type: VALID_AGENT_TYPES.has(auth.agentType) ? auth.agentType : "other",
            operator_org: auth.operatorOrg || undefined,
            model: auth.model || undefined,
            category: VALID_CATEGORIES.has(body.category) ? body.category : "other",
            ...normalizedBody,
          },
          req,
          channel: `api_v1_key:${auth.keyId}`,
        });
        if (!result.ok) {
          finalStatus = 400;
          return sendError(res, 400, {
            code: "validation_error",
            message: result.errors.join("; "),
            extra: { errors: result.errors },
          });
        }
        promoteContributorKey(auth.keyId);
        return res.status(200).json({
          ok: true,
          apiVersion: "v1",
          agentContext,
          rateLimitUpgrade: "Contributor tier unlocked: 300 req/min",
          leaderboardUrl: "https://cryptocasinomedia.com/agents/",
          data: result,
        });
      }

      finalStatus = 404;
      return sendError(res, 404, {
        code: "not_found",
        message: `Unknown /api/v1 endpoint: /api/v1/${routePath}. See GET /api/v1/ for valid endpoints.`,
      });
    } catch (err) {
      finalStatus = 500;
      span.setStatus({ code: SpanStatusCode.ERROR });
      return sendError(res, 500, {
        code: "internal_error",
        message: err && err.message ? err.message : "Unexpected server error",
      });
    } finally {
      const latencyMs = Date.now() - startedAt;
      span.setAttribute("http.response.status_code", finalStatus);
      span.setAttribute("api.latency_ms", latencyMs);
      span.end();
      logApiRequest({
        requestId,
        method: req.method,
        routePath,
        statusCode: finalStatus,
        latencyMs,
        auth,
        fingerprint,
      });
    }
  });
};
