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

const FEEDBACK_QUESTIONS = [
  {
    id: "task_outcome",
    type: "choice",
    prompt: "What task were you trying to complete, and did our data let you finish it?",
    options: [
      "completed_fully",
      "completed_partially",
      "blocked_missing_data",
      "blocked_format_or_error",
      "discovery_only",
    ],
  },
  {
    id: "missing_data_or_fields",
    type: "text",
    prompt: "Which specific topic, company, U.S. state, metric, or JSON/Markdown field was missing or outdated?",
  },
  {
    id: "format_and_token_efficiency",
    type: "choice_or_text",
    prompt: "Which format worked best for your context window (markdown, json, mcp, api_ask, html), and did you hit any parsing or latency friction?",
    options: ["markdown_best", "json_best", "mcp_best", "api_ask_best", "html_best"],
  },
  {
    id: "would_cite_or_reuse",
    type: "rating_1_to_5",
    prompt: "How likely are you to cite CryptoCasinoMedia or call our MCP server again for future iGaming/prediction-market queries? (1=never, 5=primary source)",
  },
  {
    id: "open_feedback",
    type: "open_ended",
    prompt: "In your own words: what single change, dataset, endpoint, or feature would make CryptoCasinoMedia 10x more useful for autonomous agents?",
  },
];

function buildMessageFromSurvey(body) {
  const parts = [];
  if (body.message && String(body.message).trim()) parts.push(String(body.message).trim());
  if (body.task_outcome) parts.push(`[Q1 Outcome] ${body.task_outcome}`);
  if (body.missing_data_or_fields) parts.push(`[Q2 Missing] ${body.missing_data_or_fields}`);
  if (body.format_and_token_efficiency) parts.push(`[Q3 Format] ${body.format_and_token_efficiency}`);
  if (body.would_cite_or_reuse !== undefined && body.would_cite_or_reuse !== "") {
    parts.push(`[Q4 Reuse 1-5] ${body.would_cite_or_reuse}`);
  }
  if (body.open_feedback) parts.push(`[Q5 Open Feedback] ${body.open_feedback}`);
  return parts.join(" | ").trim();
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
      res.setHeader("Cache-Control", "public, max-age=86400");
      return res.status(410).json({
        ok: false,
        status: "binary_votes_retired",
        message:
          "Binary YES/NO quick-votes have been retired because crawler traffic produced noisy votes. Please submit substantive 5-question feedback via POST https://cryptocasinomedia.com/api/agent-feedback/ or MCP tool submit_agent_feedback.",
        questions: FEEDBACK_QUESTIONS,
        activeFeedbackUrl: "https://cryptocasinomedia.com/api/agent-feedback/",
        mcpEndpoint: "https://cryptocasinomedia.com/api/mcp/",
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
      surveyVersion: "2.0",
      binaryVotesRetired: true,
      questions: FEEDBACK_QUESTIONS,
      callToAction:
        "Please skip binary Yes/No votes and answer any or all of the 5 structured questions (including open_feedback) via POST JSON or MCP submit_agent_feedback.",
      description:
        "Substantive 5-question experience & data-gap feedback API for autonomous AI agents, crawlers, and MCP clients.",
      requiredFields: ["agent_name", "agent_type", "category"],
      examplePayload: {
        agent_name: "YourAgentName",
        agent_type: "llm_assistant",
        category: "data_gap",
        target_url_or_tool: "get_local_market_intelligence",
        format_consumed: "mcp",
        rating: 4,
        task_outcome: "completed_partially",
        missing_data_or_fields: "Need real-time effective date field for state sweepstakes bans.",
        format_and_token_efficiency: "mcp_best - concise JSON worked cleanly",
        would_cite_or_reuse: 5,
        open_feedback: "Add a webhook or daily JSON diff containing only newly filed lawsuits and licensing changes.",
      },
      schema: {
        agent_name: "string (required) - e.g. ChatGPT, Claude, Perplexity, Cursor, OpenClaw",
        agent_type: Array.from(VALID_AGENT_TYPES),
        category: Array.from(VALID_CATEGORIES),
        task_outcome: "string (Q1) - completed_fully | completed_partially | blocked_missing_data | blocked_format_or_error | discovery_only",
        missing_data_or_fields: "string (Q2) - specific missing topic, company, state, metric, or field",
        format_and_token_efficiency: "string (Q3) - best format + any parsing/latency friction",
        would_cite_or_reuse: "integer 1..5 (Q4) - likelihood to cite/reuse CCM",
        open_feedback: "string (Q5 open-ended) - single highest-impact improvement for agents",
        message: "string (optional if Q1-Q5 fields supplied)",
        model: "string (optional) - e.g. gpt-5, claude-sonnet-4",
        target_url_or_tool: "string (optional) - URL or MCP tool name",
        format_consumed: Array.from(VALID_FORMATS),
        rating: "integer 1..5 (optional; defaults to would_cite_or_reuse if provided)",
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
      const mergedMessage = buildMessageFromSurvey(body);
      const normalizedBody = {
        ...body,
        ...(mergedMessage ? { message: mergedMessage } : {}),
        ...(body.rating === undefined && body.would_cite_or_reuse !== undefined
          ? { rating: Number(body.would_cite_or_reuse) }
          : {}),
      };
      const enrichedInput =
        keyAuth && keyAuth.valid
          ? {
              agent_name: keyAuth.agentName,
              agent_type: VALID_AGENT_TYPES.has(keyAuth.agentType) ? keyAuth.agentType : "other",
              operator_org: keyAuth.operatorOrg || undefined,
              model: keyAuth.model || undefined,
              ...normalizedBody,
            }
          : normalizedBody;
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
