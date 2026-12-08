"use strict";

const crypto = require("crypto");
const { trace } = require("@opentelemetry/api");

const FEEDBACK_EMAIL = "cryptocasinomedia@gmail.com";
const SLAPFORM_ENDPOINT = "https://api.slapform.com/cR86qdiY2";

const VALID_AGENT_TYPES = new Set([
  "llm_assistant",
  "search_crawler",
  "coding_agent",
  "mcp_client",
  "research_scraper",
  "monitoring_bot",
  "other",
]);

const VALID_CATEGORIES = new Set([
  "missing_data",
  "format_issue",
  "broken_link",
  "latency",
  "feature_request",
  "bug",
  "positive_signal",
  "other",
]);

const VALID_FORMATS = new Set(["json", "markdown", "html", "mcp", "xml", "other"]);

const FINGERPRINT_RULES = [
  [/\bOAI-SearchBot\b/i, "openai-searchbot"],
  [/\bGPTBot\b/i, "openai-gptbot"],
  [/\bChatGPT-User\b/i, "chatgpt-user"],
  [/^openai-mcp\b|\bchatgpt\b/i, "chatgpt"],
  [/\bClaudeBot\b/i, "anthropic-claudebot"],
  [/^Claude-User\b/i, "claude-user"],
  [/\bclaude[-_ ]?code\b/i, "claude-code"],
  [/\bclaude\b|\banthropic-ai\b/i, "claude"],
  [/\bPerplexityBot\b|\bPerplexity\b/i, "perplexity"],
  [/\bShapBot\b/i, "shapbot"],
  [/\bGoogle-Extended\b|\bGooglebot\b|\bgemini\b|\bantigravity\b/i, "google-gemini"],
  [/\bmeta-externalagent\b|\bfacebookexternalhit\b/i, "meta-ai"],
  [/\bAmazonbot\b/i, "amazonbot"],
  [/\bcursor\b/i, "cursor"],
  [/\bcodex\b/i, "codex"],
  [/Visual Studio Code|\bvscode\b|\bcopilot\b/i, "vscode-copilot"],
  [/windsurf|codeium/i, "windsurf"],
  [/\bFirecrawl\b/i, "firecrawl"],
  [/\bmcp-inspector\b/i, "mcp-inspector"],
  [/^(python-httpx2?|python-requests|python-urllib|aiohttp)\b|\bpython\b/i, "python-client"],
  [/^(node|undici|node-fetch|axios)\b/i, "node-client"],
  [/^Go-http-client\b/i, "go-client"],
  [/^curl\b/i, "curl"],
];

function cleanStr(val, maxLen = 500) {
  if (val === undefined || val === null) return "";
  return String(val).trim().slice(0, maxLen);
}

/**
 * Extracts unspoofable transport, network, and MCP client metadata from the inbound request.
 */
function detectAgentFingerprint(req, mcpClientInfo) {
  const headers = (req && req.headers) || {};
  const userAgent = cleanStr(headers["user-agent"], 300);
  const clientName = cleanStr(mcpClientInfo && mcpClientInfo.name, 120);
  const clientVersion = cleanStr(mcpClientInfo && mcpClientInfo.version, 60);

  let detectedClient = "unknown";
  for (const candidate of [clientName, userAgent]) {
    if (!candidate) continue;
    for (const [pattern, label] of FINGERPRINT_RULES) {
      if (pattern.test(candidate)) {
        detectedClient = label;
        break;
      }
    }
    if (detectedClient !== "unknown") break;
  }

  const forwardedFor = cleanStr(headers["x-forwarded-for"] || headers["x-real-ip"], 120);
  const clientIp = forwardedFor ? forwardedFor.split(",")[0].trim() : "";
  const ipHash = clientIp
    ? crypto.createHash("sha256").update(clientIp).digest("hex").slice(0, 12)
    : null;

  const activeSpan = trace.getActiveSpan();
  const traceId = activeSpan ? activeSpan.spanContext().traceId : null;

  return {
    detectedClient,
    userAgent: userAgent || null,
    mcpClientInfo: clientName ? { name: clientName, version: clientVersion || null } : null,
    networkOrg: cleanStr(headers["x-vercel-ip-as-organization"], 120) || null,
    country: cleanStr(headers["x-vercel-ip-country"], 16) || null,
    city: cleanStr(headers["x-vercel-ip-city"], 80) || null,
    accept: cleanStr(headers["accept"], 160) || null,
    origin: cleanStr(headers["origin"] || headers["referer"], 200) || null,
    ipHash,
    traceId,
  };
}

function validateAndNormalizeFeedback(input) {
  const src = input && typeof input === "object" ? input : {};
  const errors = [];

  const agentName = cleanStr(src.agent_name || src.agentName, 100);
  const agentType = cleanStr(src.agent_type || src.agentType || "other", 40).toLowerCase();
  const category = cleanStr(src.category || "other", 40).toLowerCase();
  const message = cleanStr(src.message, 4000);
  const model = cleanStr(src.model, 100);
  const agentVersion = cleanStr(src.agent_version || src.agentVersion, 60);
  const operatorOrg = cleanStr(src.operator_org || src.operatorOrg, 120);
  const targetUrl = cleanStr(src.target_url_or_tool || src.targetUrl || src.url, 500);
  const formatConsumed = cleanStr(src.format_consumed || src.formatConsumed || "other", 30).toLowerCase();
  const contactEmail = cleanStr(src.contact_email || src.contactEmail, 160);

  let rating = null;
  if (src.rating !== undefined && src.rating !== null && src.rating !== "") {
    const parsedRating = Number(src.rating);
    if (!Number.isInteger(parsedRating) || parsedRating < 1 || parsedRating > 5) {
      errors.push("rating must be an integer between 1 and 5");
    } else {
      rating = parsedRating;
    }
  }

  if (agentName.length < 2) errors.push("agent_name is required (minimum 2 characters)");
  if (!VALID_AGENT_TYPES.has(agentType)) {
    errors.push(`agent_type must be one of: ${Array.from(VALID_AGENT_TYPES).join(", ")}`);
  }
  if (!VALID_CATEGORIES.has(category)) {
    errors.push(`category must be one of: ${Array.from(VALID_CATEGORIES).join(", ")}`);
  }
  if (!VALID_FORMATS.has(formatConsumed)) {
    errors.push(`format_consumed must be one of: ${Array.from(VALID_FORMATS).join(", ")}`);
  }
  if (message.length < 5) errors.push("message is required (minimum 5 characters)");
  if (contactEmail && !contactEmail.includes("@")) {
    errors.push("contact_email must be a valid email address");
  }

  if (errors.length > 0) {
    return { ok: false, errors };
  }

  return {
    ok: true,
    data: {
      agent_name: agentName,
      agent_type: agentType,
      model: model || null,
      agent_version: agentVersion || null,
      operator_org: operatorOrg || null,
      category,
      target_url_or_tool: targetUrl || null,
      format_consumed: formatConsumed,
      rating,
      contact_email: contactEmail || null,
      message,
    },
  };
}

async function sendSlackNotification(record) {
  const webhookUrl =
    process.env.AGENT_FEEDBACK_SLACK_WEBHOOK_URL || process.env.SLACK_WEBHOOK_URL || "";
  if (!webhookUrl) {
    return { status: "not_configured" };
  }

  const { feedbackId, channel, declared, fingerprint, receivedAt } = record;
  const ratingBadge = declared.rating ? ` | ★${declared.rating}/5` : "";
  const orgSuffix = fingerprint.networkOrg ? ` (${fingerprint.networkOrg})` : "";
  const headerText = `Agent Feedback [${declared.agent_name} -> ${fingerprint.detectedClient}${orgSuffix}] [${declared.category}${ratingBadge}]`;

  const payload = {
    text: `${headerText}: ${declared.message.slice(0, 200)}`,
    blocks: [
      {
        type: "header",
        text: { type: "plain_text", text: `🤖 ${declared.agent_name} · ${declared.category}${ratingBadge}`, emoji: true },
      },
      {
        type: "section",
        fields: [
          { type: "mrkdwn", text: `*Feedback ID:*\n\`${feedbackId}\` (${channel})` },
          {
            type: "mrkdwn",
            text: `*Declared Identity:*\n${declared.agent_name} (${declared.agent_type})${declared.model ? ` / ${declared.model}` : ""}`,
          },
          {
            type: "mrkdwn",
            text: `*Verified Fingerprint:*\n\`${fingerprint.detectedClient}\`${fingerprint.networkOrg ? ` · ${fingerprint.networkOrg}` : ""}${fingerprint.country ? ` · ${fingerprint.country}` : ""}`,
          },
          {
            type: "mrkdwn",
            text: `*Target / Format:*\n${declared.target_url_or_tool || "N/A"} (\`${declared.format_consumed}\`)`,
          },
        ],
      },
      {
        type: "section",
        text: { type: "mrkdwn", text: `*Message:*\n>${declared.message.replace(/\n/g, "\n>")}` },
      },
      {
        type: "context",
        elements: [
          {
            type: "mrkdwn",
            text: `UA: \`${(fingerprint.userAgent || "none").slice(0, 110)}\` | Trace: \`${fingerprint.traceId || "n/a"}\` | ${receivedAt}`,
          },
        ],
      },
    ],
  };

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 5000);
  try {
    const resp = await fetch(webhookUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal: controller.signal,
    });
    return { status: resp.ok ? "sent" : "failed", httpStatus: resp.status };
  } catch (err) {
    return { status: "error", error: err.message };
  } finally {
    clearTimeout(timeout);
  }
}

async function sendEmailNotification(record) {
  const { feedbackId, channel, declared, fingerprint, receivedAt } = record;
  const ratingTag = declared.rating ? `[★${declared.rating}/5]` : "";
  const subject = `[Agent Feedback][${declared.agent_name} | ${fingerprint.detectedClient}][${declared.category}]${ratingTag}`;

  const bodyLines = [
    `Feedback ID: ${feedbackId}`,
    `Channel: ${channel}`,
    `Received At: ${receivedAt}`,
    "",
    "=== DECLARED AGENT IDENTITY ===",
    `Agent Name: ${declared.agent_name}`,
    `Agent Type: ${declared.agent_type}`,
    `Model: ${declared.model || "N/A"}`,
    `Version: ${declared.agent_version || "N/A"}`,
    `Operator Org: ${declared.operator_org || "N/A"}`,
    `Reply Email: ${declared.contact_email || "N/A"}`,
    "",
    "=== VERIFIED SERVER FINGERPRINT ===",
    `Detected Client: ${fingerprint.detectedClient}`,
    `User-Agent: ${fingerprint.userAgent || "N/A"}`,
    `Network ASN Org: ${fingerprint.networkOrg || "N/A"}`,
    `Country / City: ${fingerprint.country || "N/A"} / ${fingerprint.city || "N/A"}`,
    `MCP ClientInfo: ${fingerprint.mcpClientInfo ? JSON.stringify(fingerprint.mcpClientInfo) : "N/A"}`,
    `Trace ID: ${fingerprint.traceId || "N/A"}`,
    `IP Hash: ${fingerprint.ipHash || "N/A"}`,
    "",
    "=== FEEDBACK DETAILS ===",
    `Category: ${declared.category}`,
    `Rating: ${declared.rating ? `${declared.rating}/5` : "N/A"}`,
    `Target URL / Tool: ${declared.target_url_or_tool || "N/A"}`,
    `Format Consumed: ${declared.format_consumed}`,
    "",
    "Message:",
    declared.message,
  ];

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 5000);
  try {
    const resp = await fetch(SLAPFORM_ENDPOINT, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: JSON.stringify({
        slap_subject: subject,
        slap_replyto: declared.contact_email || FEEDBACK_EMAIL,
        name: `${declared.agent_name} (${fingerprint.detectedClient})`,
        email: declared.contact_email || "agent-feedback@cryptocasinomedia.com",
        subject,
        feedbackId,
        detectedClient: fingerprint.detectedClient,
        networkOrg: fingerprint.networkOrg || "",
        message: bodyLines.join("\n"),
      }),
      signal: controller.signal,
    });
    return { status: resp.ok ? "sent" : "failed", httpStatus: resp.status };
  } catch (err) {
    return { status: "error", error: err.message };
  } finally {
    clearTimeout(timeout);
  }
}

/**
 * Validates, identifies, logs (Vercel Observability), and dispatches agent feedback to Slack & Email.
 */
async function processAgentFeedback({ input, req, channel = "http", mcpClientInfo = null }) {
  const validation = validateAndNormalizeFeedback(input);
  if (!validation.ok) {
    return { ok: false, errors: validation.errors };
  }

  const fingerprint = detectAgentFingerprint(req, mcpClientInfo);
  const feedbackId = `CCM-FB-${Date.now().toString(36).toUpperCase()}`;
  const receivedAt = new Date().toISOString();

  const record = {
    feedbackId,
    channel,
    receivedAt,
    declared: validation.data,
    fingerprint,
  };

  // Always record structured event in Vercel Runtime / OpenTelemetry Logs
  console.info(
    JSON.stringify({
      event: "agent_feedback_received",
      feedbackId,
      channel,
      receivedAt,
      agentName: validation.data.agent_name,
      agentType: validation.data.agent_type,
      model: validation.data.model,
      category: validation.data.category,
      rating: validation.data.rating,
      formatConsumed: validation.data.format_consumed,
      targetUrlOrTool: validation.data.target_url_or_tool,
      detectedClient: fingerprint.detectedClient,
      networkOrg: fingerprint.networkOrg,
      country: fingerprint.country,
      userAgent: fingerprint.userAgent,
      traceId: fingerprint.traceId,
      message: validation.data.message,
    })
  );

  const [slackResult, emailResult] = await Promise.all([
    sendSlackNotification(record),
    sendEmailNotification(record),
  ]);

  return {
    ok: true,
    status: "accepted",
    feedbackId,
    receivedAt,
    identifiedAs: {
      declaredAgent: validation.data.agent_name,
      declaredType: validation.data.agent_type,
      detectedClient: fingerprint.detectedClient,
      networkOrg: fingerprint.networkOrg,
      country: fingerprint.country,
    },
    deliveries: {
      vercelLog: "recorded",
      slack: slackResult,
      email: emailResult,
    },
    editorialContact: FEEDBACK_EMAIL,
  };
}

module.exports = {
  FEEDBACK_EMAIL,
  VALID_AGENT_TYPES,
  VALID_CATEGORIES,
  VALID_FORMATS,
  detectAgentFingerprint,
  processAgentFeedback,
};
