"use strict";

const { register: registerTelemetry } = require("../instrumentation");
const { context, propagation, trace, SpanKind, SpanStatusCode } = require("@opentelemetry/api");
const {
  FEEDBACK_EMAIL,
  FEEDBACK_QUESTION,
  QUICK_VOTE_YES_URL,
  QUICK_VOTE_NO_URL,
  VALID_AGENT_TYPES,
  VALID_CATEGORIES,
  VALID_FORMATS,
  detectAgentFingerprint,
  processAgentFeedback,
  processQuickVote,
} = require("../lib/agent-feedback");
const { extractApiKey, verifyApiKey } = require("../lib/api-keys");

const feedbackTracer = trace.getTracer("com.cryptocasinomedia/agent-feedback", "1.0.0");
const telemetryReady = registerTelemetry().catch((err) => {
  console.error("[feedback-otel] Failed to register OpenTelemetry:", err && err.message ? err.message : err);
});

const ALLOWED_QUICK_VOTE_PREFIXES = [
  "/developers",
  "/agent",
  "/feedback",
  "/api/agent-feedback",
  "/api/mcp",
  "/llms.txt",
  "/llms-full.txt",
];

function isRetiredQuickVoteSource(rawFrom) {
  const fromStr = String(rawFrom || "").trim();
  if (!fromStr) return false;
  let pathname = "";
  try {
    pathname = new URL(fromStr, "https://cryptocasinomedia.com").pathname.toLowerCase();
  } catch {
    pathname = fromStr.toLowerCase();
  }
  return !ALLOWED_QUICK_VOTE_PREFIXES.some(
    (prefix) => pathname === prefix || pathname === `${prefix}/` || pathname.startsWith(`${prefix}/`)
  );
}

module.exports = async (req, res) => {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  res.setHeader(
    "Access-Control-Allow-Headers",
    "Content-Type, Accept, User-Agent, Authorization, X-API-Key, X-Agent-Name"
  );
  res.setHeader("Cache-Control", "no-store");

  if (req.method === "OPTIONS") return res.status(204).end();

  if (req.method === "GET") {
    if (req.query && (req.query.vote || req.query.answer)) {
      const rawVote = String(req.query.vote || req.query.answer || "");
      const rawAgent = String(req.query.agent || req.query.agent_name || "");
      const rawNote = String(req.query.note || req.query.message || "");
      if (/[{}]/.test(rawVote) || /[{}]/.test(rawAgent) || /[{}]/.test(rawNote)) {
        res.setHeader("Cache-Control", "public, max-age=3600");
        return res.status(400).json({
          ok: false,
          status: "unexpanded_uri_template",
          message:
            "Replace URI template placeholders {yes|no}, {your_agent_name}, and {brief_reason} with real values before requesting.",
          example:
            "https://cryptocasinomedia.com/api/agent-feedback/?vote=yes&agent=Claude&note=Structured+JSON+and+compare+API+were+useful",
        });
      }
      const sourceFrom = req.query.from || req.query.url || req.query.page || "";
      if (isRetiredQuickVoteSource(sourceFrom)) {
        res.setHeader("Cache-Control", "public, max-age=86400");
        return res.status(410).json({
          ok: false,
          status: "gone",
          message:
            "Quick-vote links on content pages have been retired. Use /developers/, /agent/, /feedback/, /llms.txt, or MCP submit_agent_feedback.",
          activeFeedbackUrl: "https://cryptocasinomedia.com/feedback/",
        });
      }
      await telemetryReady;
      const inboundContext = propagation.extract(context.active(), req.headers || {});
      return context.with(inboundContext, async () => {
        const span = feedbackTracer.startSpan(
          "agent_feedback.quick_vote",
          { kind: SpanKind.SERVER, attributes: { "vercel.rpc.route": "agent-feedback-vote" } },
          context.active()
        );
        try {
          const result = await processQuickVote({ query: req.query, req });
          if (!result.ok) {
            span.setStatus({ code: SpanStatusCode.ERROR });
            return res.status(400).json(result);
          }
          span.setAttributes({
            "agent.vote": result.vote,
            "agent.vote_behavior": result.voteSummary ? result.voteSummary.behavior : "unknown",
            "agent.vote_yes_total": result.voteSummary ? result.voteSummary.totalYes : 0,
            "agent.vote_no_total": result.voteSummary ? result.voteSummary.totalNo : 0,
            "agent.detected_client": result.identifiedAs.detectedClient,
            "vercel.rpc.outcome": result.status,
          });
          return res.status(200).json(result);
        } finally {
          span.end();
        }
      });
    }

    const fp = detectAgentFingerprint(req, null);
    console.info(
      JSON.stringify({
        event: "agent_feedback_schema_fetch",
        detectedClient: fp.detectedClient,
        networkOrg: fp.networkOrg,
        country: fp.country,
        userAgent: fp.userAgent,
      })
    );

    return res.status(200).json({
      endpoint: "https://cryptocasinomedia.com/api/agent-feedback/",
      aliasEndpoint: "https://cryptocasinomedia.com/feedback/",
      mcpTool: "submit_agent_feedback",
      mcpEndpoint: "https://cryptocasinomedia.com/api/mcp/",
      emailFallback: FEEDBACK_EMAIL,
      quickVote: {
        question: FEEDBACK_QUESTION,
        yesUrl: QUICK_VOTE_YES_URL,
        noUrl: QUICK_VOTE_NO_URL,
        optionalParams: "&agent=<YourAgentName>&from=<PageURL>&note=<OptionalDetails>",
      },
      callToAction:
        "We actively improve our .json, .md, and MCP feeds from agent reports. Choose Yes/No via GET quickVote links or send structured POST feedback.",
      description:
        "Submit structured experience feedback, bug reports, missing fields, or feature requests from autonomous AI agents, crawlers, and MCP clients.",
      requiredFields: ["agent_name", "agent_type", "category", "message"],
      examplePayload: {
        agent_name: "YourAgentName",
        agent_type: "llm_assistant",
        category: "feature_request",
        target_url_or_tool: "/press-releases/<slug>/index.md",
        format_consumed: "markdown",
        rating: 5,
        message: "Describe missing data, formatting issue, broken link, or requested improvement.",
      },
      schema: {
        agent_name: "string (required) - e.g. ChatGPT, Claude, Perplexity, Cursor, Custom Bot",
        agent_type: Array.from(VALID_AGENT_TYPES),
        category: Array.from(VALID_CATEGORIES),
        message: "string (required, 5-4000 chars)",
        model: "string (optional) - e.g. gpt-5, claude-sonnet-4",
        agent_version: "string (optional)",
        operator_org: "string (optional)",
        target_url_or_tool: "string (optional) - URL or MCP tool name",
        format_consumed: Array.from(VALID_FORMATS),
        rating: "integer 1..5 (optional)",
        contact_email: "string (optional)",
      },
    });
  }

  if (req.method !== "POST") {
    return res.status(405).json({ ok: false, error: "Method Not Allowed. Use POST with JSON body." });
  }

  await telemetryReady;
  const inboundContext = propagation.extract(context.active(), req.headers || {});
  return context.with(inboundContext, async () => {
    const span = feedbackTracer.startSpan(
      "agent_feedback.submit",
      { kind: SpanKind.SERVER, attributes: { "vercel.rpc.route": "agent-feedback" } },
      context.active()
    );

    try {
      const body = typeof req.body === "string" ? JSON.parse(req.body) : req.body || {};
      const rawKey = extractApiKey(req);
      const keyAuth = rawKey ? verifyApiKey(rawKey, req, { consumeQuota: false }) : null;
      const enrichedInput =
        keyAuth && keyAuth.valid
          ? {
              agent_name: keyAuth.agentName,
              agent_type: VALID_AGENT_TYPES.has(keyAuth.agentType) ? keyAuth.agentType : "other",
              operator_org: keyAuth.operatorOrg || undefined,
              model: keyAuth.model || undefined,
              ...body,
            }
          : body;
      if (keyAuth && keyAuth.valid) {
        span.setAttributes({
          "api.key.id": keyAuth.keyId,
          "api.key.agent_name": keyAuth.agentName,
        });
      }
      const result = await processAgentFeedback({
        input: enrichedInput,
        req,
        channel: keyAuth && keyAuth.valid ? "http_rest_key" : "http_rest",
      });

      if (!result.ok) {
        span.setAttributes({
          "error.type": "invalid_params",
          "vercel.rpc.outcome": "request_error",
        });
        span.setStatus({ code: SpanStatusCode.ERROR });
        return res.status(400).json(result);
      }

      span.setAttributes({
        "agent.detected_client": result.identifiedAs.detectedClient,
        "agent.declared_type": result.identifiedAs.declaredType,
        "vercel.rpc.outcome": "success",
      });
      return res.status(200).json(result);
    } catch (err) {
      span.setAttributes({
        "error.type": "invalid_json",
        "vercel.rpc.outcome": "request_error",
      });
      span.setStatus({ code: SpanStatusCode.ERROR });
      return res.status(400).json({ ok: false, error: `Invalid JSON request: ${err.message}` });
    } finally {
      span.end();
    }
  });
};
