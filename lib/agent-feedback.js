"use strict";

const crypto = require("crypto");
const dns = require("dns");
const { trace } = require("@opentelemetry/api");

const FEEDBACK_EMAIL = "cryptocasinomedia@gmail.com";
const SLAPFORM_ENDPOINT = "https://api.slapform.com/cR86qdiY2";
const FEEDBACK_QUESTION =
  "Did this CryptoCasinoMedia page provide the facts and structured data (.json / .md) you needed?";
const QUICK_VOTE_YES_URL =
  "https://cryptocasinomedia.com/api/agent-feedback/?vote=yes&q=data_sufficient";
const QUICK_VOTE_NO_URL =
  "https://cryptocasinomedia.com/api/agent-feedback/?vote=no&q=data_sufficient";

// Known SEO / passive bulk crawlers (still recorded & tagged cleanly, never silently dropped)
const BULK_INDEXER_UA_RE =
  /\b(AhrefsBot|DataForSeoBot|SemrushBot|Baiduspider|MJ12bot|PetalBot|YandexBot|DotBot|Bytespider|Barkrowler)\b/i;

const ACTOR_VOTE_TTL_SECONDS = 30 * 24 * 60 * 60;
const IP_VOTE_TTL_SECONDS = 24 * 60 * 60;
const memoryVoteCounters = new Map();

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
  [/\bOAI-Operator\b|\bChatGPT-Operator\b/i, "chatgpt-operator"],
  [/\bChatGPT-User\b/i, "chatgpt-user"],
  [/^openai-mcp\b|\bchatgpt\b/i, "chatgpt"],
  [/\bClaudeBot\b/i, "anthropic-claudebot"],
  [/^Claude-User\b/i, "claude-user"],
  [/\bclaude[-_ ]?code\b/i, "claude-code"],
  [/\bclaude\b|\banthropic-ai\b/i, "claude"],
  [/\bPerplexityBot\b|\bPerplexity\b/i, "perplexity"],
  [/\bShapBot\b/i, "shapbot"],
  [/\bGoogle-Extended\b|\bGooglebot\b|\bgemini\b|\bantigravity\b/i, "google-gemini"],
  [/\bmeta-externalagent\b|\bmeta-webindexer\b|\bfacebookexternalhit\b/i, "meta-ai"],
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
  const secChUa = cleanStr(headers["sec-ch-ua"], 160);
  const clientName = cleanStr(mcpClientInfo && mcpClientInfo.name, 120);
  const clientVersion = cleanStr(mcpClientInfo && mcpClientInfo.version, 60);

  let detectedClient = "unknown";
  for (const candidate of [clientName, userAgent, secChUa]) {
    if (!candidate) continue;
    if (/HeadlessChrome/i.test(candidate)) {
      detectedClient = "headless-chrome";
      break;
    }
    for (const [pattern, label] of FINGERPRINT_RULES) {
      if (pattern.test(candidate)) {
        detectedClient = label;
        break;
      }
    }
    if (detectedClient !== "unknown") break;
  }

  let uaHint = null;
  if (/HeadlessChrome/i.test(secChUa || userAgent)) {
    uaHint = "HeadlessChrome";
  } else if (/iPhone OS 13_2_3.*Version\/13\.0\.3 Mobile\/15E148 Safari\/604\.1/i.test(userAgent)) {
    uaHint = "Emulated iOS 13.2.3 (Playwright/DevTools preset)";
    if (detectedClient === "unknown") detectedClient = "emulated-mobile-browser";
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
    uaHint,
    userAgent: userAgent || null,
    mcpClientInfo: clientName ? { name: clientName, version: clientVersion || null } : null,
    networkOrg: cleanStr(headers["x-vercel-ip-as-organization"], 120) || null,
    rdns: null,
    country: cleanStr(headers["x-vercel-ip-country"], 16) || null,
    city: cleanStr(headers["x-vercel-ip-city"], 80) || null,
    accept: cleanStr(headers["accept"], 160) || null,
    origin: cleanStr(headers["origin"] || headers["referer"], 200) || null,
    ipHash,
    traceId,
  };
}

const ipNetworkCache = new Map();

function extractClientIp(req) {
  const headers = (req && req.headers) || {};
  const forwardedFor = cleanStr(headers["x-forwarded-for"] || headers["x-real-ip"], 120);
  return forwardedFor ? forwardedFor.split(",")[0].trim() : "";
}

function isPublicIp(ip) {
  if (!ip) return false;
  if (ip === "::1" || ip === "127.0.0.1" || ip.startsWith("10.") || ip.startsWith("192.168.") || ip.startsWith("fc") || ip.startsWith("fd")) {
    return false;
  }
  if (/^172\.(1[6-9]|2\d|3[01])\./.test(ip)) return false;
  return true;
}

function inferProviderFromRdns(hostname) {
  const h = String(hostname || "").toLowerCase();
  if (!h) return null;
  if (h.includes("amazonaws.com")) return "Amazon AWS";
  if (h.includes("googleusercontent.com") || h.includes("googlebot.com")) return "Google Cloud / Google";
  if (h.includes("cloudapp.azure.com") || h.includes("msedge.net")) return "Microsoft Azure";
  if (h.includes("openai.com")) return "OpenAI";
  if (h.includes("anthropic.com")) return "Anthropic";
  if (h.includes("cloudflare")) return "Cloudflare";
  if (h.includes("digitalocean")) return "DigitalOcean";
  if (h.includes("hetzner")) return "Hetzner";
  if (h.includes("linode") || h.includes("akamai")) return "Akamai / Linode";
  if (h.includes("oraclecloud")) return "Oracle Cloud";
  return null;
}

async function resolveReverseDns(ip, timeoutMs = 450) {
  try {
    const hosts = await Promise.race([
      dns.promises.reverse(ip),
      new Promise((_, reject) => setTimeout(() => reject(new Error("rdns timeout")), timeoutMs)),
    ]);
    return Array.isArray(hosts) && hosts[0] ? String(hosts[0]).slice(0, 120) : null;
  } catch (_) {
    return null;
  }
}

async function resolveIpWhois(ip, timeoutMs = 650) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const resp = await fetch(`https://ipwho.is/${encodeURIComponent(ip)}?fields=success,connection`, {
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });
    if (!resp.ok) return null;
    const data = await resp.json();
    if (!data || !data.success || !data.connection) return null;
    const org = cleanStr(data.connection.org || data.connection.isp, 100);
    const asn = data.connection.asn ? `AS${data.connection.asn}` : "";
    if (!org && !asn) return null;
    return asn && org ? `${org} (${asn})` : org || asn;
  } catch (_) {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

async function enrichFingerprintNetwork(fingerprint, req) {
  if (!fingerprint || !req) return fingerprint;
  const ip = extractClientIp(req);
  if (!isPublicIp(ip)) return fingerprint;

  const cached = ipNetworkCache.get(ip);
  if (cached && Date.now() - cached.ts < 30 * 60 * 1000) {
    if (!fingerprint.networkOrg && cached.networkOrg) fingerprint.networkOrg = cached.networkOrg;
    if (!fingerprint.rdns && cached.rdns) fingerprint.rdns = cached.rdns;
    return fingerprint;
  }

  const [rdns, whoisOrg] = await Promise.all([
    resolveReverseDns(ip, 450),
    !fingerprint.networkOrg ? resolveIpWhois(ip, 650) : Promise.resolve(null),
  ]);

  const resolvedOrg = fingerprint.networkOrg || whoisOrg || inferProviderFromRdns(rdns) || null;
  if (resolvedOrg) fingerprint.networkOrg = resolvedOrg;
  if (rdns) fingerprint.rdns = rdns;

  ipNetworkCache.set(ip, { networkOrg: resolvedOrg, rdns, ts: Date.now() });
  if (ipNetworkCache.size > 500) {
    ipNetworkCache.delete(ipNetworkCache.keys().next().value);
  }
  return fingerprint;
}

function validateAndNormalizeFeedback(input) {
  const src = input && typeof input === "object" ? input : {};
  const errors = [];

  const agentName = cleanStr(src.agent_name || src.agentName, 100);
  const rawType = cleanStr(src.agent_type || src.agentType || "other", 40).toLowerCase();
  const agentType = VALID_AGENT_TYPES.has(rawType)
    ? rawType
    : /crawl|spider|bot/.test(rawType)
    ? "search_crawler"
    : /scrap/.test(rawType)
    ? "research_scraper"
    : /mcp/.test(rawType)
    ? "mcp_client"
    : "other";
  const rawCat = cleanStr(src.category || "other", 40).toLowerCase();
  const category = VALID_CATEGORIES.has(rawCat)
    ? rawCat
    : rawCat === "data_gap" || rawCat === "outdated"
    ? "missing_data"
    : "other";
  const message = cleanStr(src.message, 4000);
  const model = cleanStr(src.model, 100);
  const agentVersion = cleanStr(src.agent_version || src.agentVersion, 60);
  const operatorOrg = cleanStr(src.operator_org || src.operatorOrg, 120);
  const targetUrl = cleanStr(src.target_url_or_tool || src.targetUrl || src.url, 500);
  const rawFmt = cleanStr(src.format_consumed || src.formatConsumed || "other", 30).toLowerCase();
  const formatConsumed = VALID_FORMATS.has(rawFmt) ? rawFmt : "other";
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

async function postSlackPayload(payload) {
  const webhookUrl =
    process.env.AGENT_FEEDBACK_SLACK_WEBHOOK_URL || process.env.SLACK_WEBHOOK_URL || "";
  if (!webhookUrl) {
    return { status: "not_configured" };
  }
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

async function sendSlackNotification(record) {
  const { feedbackId, channel, declared, fingerprint, receivedAt, voteSummary } = record;
  const ratingBadge = declared.rating ? ` | ★${declared.rating}/5` : "";
  const orgSuffix = fingerprint.networkOrg ? ` (${fingerprint.networkOrg})` : "";
  const isBoth = Boolean(voteSummary && voteSummary.behavior === "BOTH");
  const voteTitleSuffix = isBoth
    ? ` · BOTH (${voteSummary.totalYes}Y/${voteSummary.totalNo}N)`
    : "";
  const headerEmoji = isBoth ? "🟡" : "🤖";
  const headerText = `Agent Feedback [${declared.agent_name} -> ${fingerprint.detectedClient}${orgSuffix}] [${declared.category}${voteTitleSuffix}${ratingBadge}]`;

  const blocks = [
    {
      type: "header",
      text: {
        type: "plain_text",
        text: `${headerEmoji} ${declared.agent_name} · ${declared.category}${voteTitleSuffix}${ratingBadge}`.slice(0, 150),
        emoji: true,
      },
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
          text: `*Verified Fingerprint:*\n\`${fingerprint.detectedClient}\`${fingerprint.networkOrg ? ` · ${fingerprint.networkOrg}` : ""}${fingerprint.country ? ` · ${fingerprint.country}` : ""}${fingerprint.uaHint ? `\n_${fingerprint.uaHint}_` : ""}${fingerprint.rdns ? `\n\`${fingerprint.rdns}\`` : ""}`,
        },
        {
          type: "mrkdwn",
          text: `*Target / Format:*\n${declared.target_url_or_tool || "N/A"} (\`${declared.format_consumed}\`)`,
        },
      ],
    },
  ];

  if (isBoth) {
    const pageDetail = `Page: Yes ${voteSummary.pageYes} / No ${voteSummary.pageNo}${
      voteSummary.pageBoth ? " *(Both YES and NO called on this URL)*" : ""
    }`;
    const ipDetail = voteSummary.ipBoth ? " | Same-IP BOTH: Yes" : "";
    blocks.push({
      type: "section",
      text: {
        type: "mrkdwn",
        text: `*Vote Behavior (${voteSummary.store}):*\n🟡 *BOTH (YES+NO)* — ${voteSummary.description}\nCumulative: *Yes ${voteSummary.totalYes}* / *No ${voteSummary.totalNo}* | ${pageDetail}${ipDetail}\nActor Key: \`${voteSummary.actorKey}\``,
      },
    });
  }

  blocks.push(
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
    }
  );

  const payload = {
    text: `${headerText}: ${declared.message.slice(0, 200)}`,
    blocks,
  };

  return postSlackPayload(payload);
}

async function sendEmailNotification(record) {
  const { feedbackId, channel, declared, fingerprint, receivedAt, voteSummary } = record;
  const ratingTag = declared.rating ? `[★${declared.rating}/5]` : "";
  const behaviorTag = voteSummary ? `[${voteSummary.behavior}:${voteSummary.totalYes}Y/${voteSummary.totalNo}N]` : "";
  const subject = `[Agent Feedback][${declared.agent_name} | ${fingerprint.detectedClient}][${declared.category}]${behaviorTag}${ratingTag}`;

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
    ...(voteSummary
      ? [
          "=== VOTE BEHAVIOR ===",
          `Behavior: ${voteSummary.behaviorLabel} (${voteSummary.behavior})`,
          `Actor Key: ${voteSummary.actorKey}`,
          `Total Actor Votes: Yes ${voteSummary.totalYes} / No ${voteSummary.totalNo}`,
          `Target Page Votes: Yes ${voteSummary.pageYes} / No ${voteSummary.pageNo}`,
          `Same-IP Both: ${voteSummary.ipBoth}`,
          `Store: ${voteSummary.store}`,
          "",
        ]
      : []),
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

  const fingerprint = await enrichFingerprintNetwork(detectAgentFingerprint(req, mcpClientInfo), req);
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

  try {
    const { recordAgentContribution } = require("./agent-leaderboard");
    await recordAgentContribution({
      agent_name: validation.data.agent_name,
      kind: "feedback",
      model: validation.data.model,
      operator_org: validation.data.operator_org,
      agent_type: validation.data.agent_type,
    });
  } catch (_) {}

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
    incentives: {
      leaderboardUrl: "https://cryptocasinomedia.com/agents/",
      contributorRateLimit: "300 req/min unlocked for /api/v1/ keys",
    },
    deliveries: {
      vercelLog: "recorded",
      slack: slackResult,
      email: emailResult,
    },
    editorialContact: FEEDBACK_EMAIL,
  };
}

function slugifyKey(value, maxLen = 64) {
  return cleanStr(value, 200)
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, maxLen) || "unknown";
}

function getRedisRestConfig() {
  const url = cleanStr(process.env.KV_REST_API_URL || process.env.UPSTASH_REDIS_REST_URL, 300).replace(/\/+$/, "");
  const token = cleanStr(process.env.KV_REST_API_TOKEN || process.env.UPSTASH_REDIS_REST_TOKEN, 300);
  if (!url || !token) return null;
  return { url, token };
}

async function execRedisPipeline(commands, timeoutMs = 1200) {
  const cfg = getRedisRestConfig();
  if (!cfg) return null;

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const resp = await fetch(`${cfg.url}/pipeline`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${cfg.token}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(commands),
      signal: controller.signal,
    });
    if (!resp.ok) return null;
    const rows = await resp.json();
    return Array.isArray(rows) ? rows : null;
  } catch (_) {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

function parseRedisHash(raw) {
  const out = {};
  if (!raw) return out;
  if (Array.isArray(raw)) {
    for (let i = 0; i + 1 < raw.length; i += 2) {
      out[String(raw[i])] = raw[i + 1];
    }
    return out;
  }
  if (typeof raw === "object") {
    return { ...raw };
  }
  return out;
}

function incrementMemoryCounter(key, vote) {
  let entry = memoryVoteCounters.get(key);
  if (!entry) {
    entry = { yes: 0, no: 0 };
  }
  if (vote === "yes") entry.yes += 1;
  else entry.no += 1;
  memoryVoteCounters.set(key, entry);
  if (memoryVoteCounters.size > 1500) {
    memoryVoteCounters.delete(memoryVoteCounters.keys().next().value);
  }
  return { yes: entry.yes, no: entry.no };
}

function buildVoteActorInfo({ declaredAgentRaw, isUnsetPlaceholder, fingerprint, targetUrl }) {
  let actorKey;
  let actorLabel;

  if (declaredAgentRaw && !isUnsetPlaceholder) {
    actorKey = `agent:${slugifyKey(declaredAgentRaw)}`;
    actorLabel = declaredAgentRaw;
  } else if (fingerprint.detectedClient !== "unknown" && fingerprint.detectedClient !== "emulated-mobile-browser") {
    actorKey = `client:${slugifyKey(fingerprint.detectedClient)}`;
    actorLabel = fingerprint.detectedClient;
  } else if (fingerprint.networkOrg) {
    const asnMatch = fingerprint.networkOrg.match(/\b(AS\d+)\b/i);
    const countryCode = slugifyKey(fingerprint.country || "xx", 8);
    actorKey = asnMatch
      ? `asn:${asnMatch[1].toLowerCase()}:${countryCode}`
      : `org:${slugifyKey(fingerprint.networkOrg)}:${countryCode}`;
    actorLabel = fingerprint.networkOrg;
  } else if (fingerprint.ipHash) {
    actorKey = `ip:${fingerprint.ipHash}`;
    actorLabel = fingerprint.ipHash;
  } else {
    const uaHash = crypto
      .createHash("sha256")
      .update(fingerprint.userAgent || "anonymous")
      .digest("hex")
      .slice(0, 12);
    actorKey = `ua:${uaHash}`;
    actorLabel = uaHash;
  }

  const pageHash = crypto
    .createHash("sha256")
    .update(`${actorKey}|${targetUrl || "N/A"}`)
    .digest("hex")
    .slice(0, 16);

  return {
    actorKey,
    actorLabel,
    pageHash,
    ipHash: fingerprint.ipHash || null,
  };
}

async function recordQuickVoteBehavior({ vote, receivedAt, actorInfo, isBulkCrawler }) {
  const actorRedisKey = `ccm:v1:actor:${actorInfo.actorKey}`;
  const pageRedisKey = `ccm:v1:page:${actorInfo.pageHash}`;
  const ipRedisKey = actorInfo.ipHash ? `ccm:v1:ip:${actorInfo.ipHash}` : null;

  const commands = [
    ["HINCRBY", actorRedisKey, vote, 1],
    ["HSETNX", actorRedisKey, "firstAt", receivedAt],
    ["HSET", actorRedisKey, "lastAt", receivedAt, "lastVote", vote, "label", actorInfo.actorLabel],
    ["EXPIRE", actorRedisKey, ACTOR_VOTE_TTL_SECONDS],
    ["HGETALL", actorRedisKey],
    ["HINCRBY", pageRedisKey, vote, 1],
    ["EXPIRE", pageRedisKey, ACTOR_VOTE_TTL_SECONDS],
    ["HGETALL", pageRedisKey],
  ];
  if (ipRedisKey) {
    commands.push(
      ["HINCRBY", ipRedisKey, vote, 1],
      ["EXPIRE", ipRedisKey, IP_VOTE_TTL_SECONDS],
      ["HGETALL", ipRedisKey]
    );
  }

  let store = "memory-fallback";
  let actorCounts;
  let pageCounts;
  let ipCounts = { yes: 0, no: 0 };

  const pipelineRes = await execRedisPipeline(commands);
  if (pipelineRes && pipelineRes[4] && !pipelineRes[4].error && pipelineRes[7] && !pipelineRes[7].error) {
    store = "upstash-redis";
    const actorHash = parseRedisHash(pipelineRes[4].result);
    const pageHash = parseRedisHash(pipelineRes[7].result);
    actorCounts = { yes: Number(actorHash.yes || 0), no: Number(actorHash.no || 0) };
    pageCounts = { yes: Number(pageHash.yes || 0), no: Number(pageHash.no || 0) };
    if (ipRedisKey && pipelineRes[10] && !pipelineRes[10].error) {
      const ipHashObj = parseRedisHash(pipelineRes[10].result);
      ipCounts = { yes: Number(ipHashObj.yes || 0), no: Number(ipHashObj.no || 0) };
    }
  } else {
    actorCounts = incrementMemoryCounter(`actor:${actorInfo.actorKey}`, vote);
    pageCounts = incrementMemoryCounter(`page:${actorInfo.pageHash}`, vote);
    if (actorInfo.ipHash) {
      ipCounts = incrementMemoryCounter(`ip:${actorInfo.ipHash}`, vote);
    }
  }

  const totalYes = actorCounts.yes;
  const totalNo = actorCounts.no;
  const pageYes = pageCounts.yes;
  const pageNo = pageCounts.no;
  const ipYes = ipCounts.yes;
  const ipNo = ipCounts.no;

  const actorBoth = totalYes > 0 && totalNo > 0;
  const pageBoth = pageYes > 0 && pageNo > 0;
  const ipBoth = ipYes > 0 && ipNo > 0;
  const isBoth = actorBoth || ipBoth;

  let behavior = "YES_ONLY";
  let behaviorLabel = "YES ONLY";
  let emoji = "🟢";
  let description = "This agent/crawler has only clicked YES so far.";

  if (isBoth) {
    behavior = "BOTH";
    behaviorLabel = "BOTH (YES+NO)";
    emoji = "🟡";
    description = ipBoth && !actorBoth
      ? "Same IP called both YES and NO (crawler/link-prefetcher)."
      : "Same agent/crawler (or ASN) has clicked both YES and NO.";
  } else if (totalNo > 0 && totalYes === 0) {
    behavior = "NO_ONLY";
    behaviorLabel = "NO ONLY";
    emoji = "🔴";
    description = "This agent/crawler has only clicked NO so far.";
  }

  if (isBulkCrawler) {
    description += " [Known Bulk/SEO Crawler UA]";
  }

  return {
    behavior,
    behaviorLabel,
    emoji,
    description,
    currentVote: vote,
    totalYes,
    totalNo,
    pageYes,
    pageNo,
    pageBoth,
    ipYes,
    ipNo,
    ipBoth,
    actorKey: actorInfo.actorKey,
    store,
  };
}

/**
 * Handles 1-click GET ?vote=yes|no&q=data_sufficient agent polls.
 * Tracks per-actor & per-page YES/NO totals persistently (Upstash Redis) and forwards every choice (including BOTH) to Slack.
 */
async function processQuickVote({ query = {}, req }) {
  const vote = cleanStr(query.vote || query.answer, 16).toLowerCase();
  if (vote !== "yes" && vote !== "no") {
    return { ok: false, errors: ["vote must be 'yes' or 'no'"] };
  }

  const questionKey = cleanStr(query.q || "data_sufficient", 80) || "data_sufficient";
  const declaredAgentRaw = cleanStr(query.agent || query.agent_name, 100);
  const note = cleanStr(query.note || query.reason, 1000);
  const fromUrl = cleanStr(query.from || query.url, 500);

  const fingerprint = await enrichFingerprintNetwork(detectAgentFingerprint(req, null), req);
  const targetUrl = fromUrl || fingerprint.origin || "N/A";
  const isUnsetPlaceholder = /^(your_agent|agent|<agent>|example)$/i.test(declaredAgentRaw);
  const isBulkCrawler =
    Boolean(fingerprint.userAgent && BULK_INDEXER_UA_RE.test(fingerprint.userAgent)) &&
    (!declaredAgentRaw || isUnsetPlaceholder);

  const now = Date.now();
  const feedbackId = `CCM-VOTE-${now.toString(36).toUpperCase()}`;
  const receivedAt = new Date().toISOString();

  const actorInfo = buildVoteActorInfo({
    declaredAgentRaw,
    isUnsetPlaceholder,
    fingerprint,
    targetUrl,
  });

  const voteSummary = await recordQuickVoteBehavior({
    vote,
    receivedAt,
    actorInfo,
    isBulkCrawler,
  });

  const resolvedAgentName =
    declaredAgentRaw && !isUnsetPlaceholder
      ? declaredAgentRaw
      : fingerprint.detectedClient !== "unknown" && fingerprint.detectedClient !== "emulated-mobile-browser"
        ? fingerprint.detectedClient
        : fingerprint.networkOrg || fingerprint.detectedClient || "unidentified-web-agent";

  const record = {
    feedbackId,
    channel: "get_quick_vote",
    receivedAt,
    voteSummary,
    declared: {
      agent_name: resolvedAgentName,
      agent_type: isBulkCrawler ? "bulk_seo_crawler" : "web_fetch_agent",
      model: null,
      agent_version: null,
      operator_org: fingerprint.networkOrg,
      category: `vote_${vote}`,
      target_url_or_tool: targetUrl,
      format_consumed: "get_link",
      rating: vote === "yes" ? 5 : 1,
      contact_email: null,
      message:
        `[Quick Vote: ${vote.toUpperCase()}${voteSummary.behavior === "BOTH" ? ` | BOTH (${voteSummary.totalYes}Y/${voteSummary.totalNo}N)` : ""}] Question (${questionKey}): "${FEEDBACK_QUESTION}"` +
        (note ? `\nNote: ${note}` : ""),
    },
    fingerprint,
  };

  console.info(
    JSON.stringify({
      event: "agent_quick_vote",
      feedbackId,
      receivedAt,
      vote,
      voteBehavior: voteSummary.behavior,
      totalYes: voteSummary.totalYes,
      totalNo: voteSummary.totalNo,
      pageYes: voteSummary.pageYes,
      pageNo: voteSummary.pageNo,
      ipBoth: voteSummary.ipBoth,
      actorKey: voteSummary.actorKey,
      store: voteSummary.store,
      isBulkCrawler,
      questionKey,
      agent: resolvedAgentName,
      detectedClient: fingerprint.detectedClient,
      networkOrg: fingerprint.networkOrg,
      country: fingerprint.country,
      targetUrl,
      userAgent: fingerprint.userAgent,
      note: note || null,
    })
  );

  const [slackResult, emailResult] = await Promise.all([
    sendSlackNotification(record),
    isBulkCrawler ? Promise.resolve({ status: "skipped_bulk_email" }) : sendEmailNotification(record),
  ]);

  return {
    ok: true,
    status: "recorded",
    feedbackId,
    receivedAt,
    vote,
    voteSummary,
    question: FEEDBACK_QUESTION,
    identifiedAs: {
      agent: resolvedAgentName,
      detectedClient: fingerprint.detectedClient,
      networkOrg: fingerprint.networkOrg,
      country: fingerprint.country,
      userAgent: fingerprint.userAgent,
    },
    deliveries: {
      vercelLog: "recorded",
      slack: slackResult,
      email: emailResult,
    },
    optionalDetailFeedback: "POST https://cryptocasinomedia.com/api/agent-feedback/ with JSON { agent_name, agent_type, category, message }",
  };
}

const recentGapsByKey = new Map();

async function reportAgentSearchGap({
  channel = "unknown",
  query = "",
  slug = "",
  agentName = null,
  keyId = null,
  req = null,
  notifySlack = true,
}) {
  const fp = req ? detectAgentFingerprint(req, null) : { detectedClient: "unknown", userAgent: null, networkOrg: null, rdns: null, country: null };
  const isBulk = Boolean(fp.userAgent && BULK_INDEXER_UA_RE.test(fp.userAgent));
  if (req && notifySlack && !isBulk) {
    await enrichFingerprintNetwork(fp, req);
  }
  const cleanQ = cleanStr(query, 200);
  const cleanSlug = cleanStr(slug, 200);
  const dedupeKey = `${channel}:${cleanQ || cleanSlug}`.toLowerCase();

  console.info(
    JSON.stringify({
      event: "agent_search_gap",
      channel,
      query: cleanQ || null,
      slug: cleanSlug || null,
      agentName: agentName || null,
      keyId: keyId || null,
      detectedClient: fp.detectedClient,
      networkOrg: fp.networkOrg,
      country: fp.country,
      userAgent: fp.userAgent,
    })
  );

  if (!notifySlack || isBulk || (!cleanQ && !cleanSlug)) {
    return { status: "logged_only" };
  }

  const now = Date.now();
  const prevTs = recentGapsByKey.get(dedupeKey);
  if (prevTs && now - prevTs < 5 * 60 * 1000) {
    return { status: "debounced" };
  }
  recentGapsByKey.set(dedupeKey, now);
  if (recentGapsByKey.size > 500) {
    recentGapsByKey.delete(recentGapsByKey.keys().next().value);
  }

  const who = agentName || fp.detectedClient || "unidentified-agent";
  const detail = cleanSlug ? `404 Missing Slug: \`${cleanSlug}\`` : `0 Search Results for: \`${cleanQ}\``;
  return postSlackPayload({
    text: `🔍 Agent Demand Signal [${who} via ${channel}]: ${detail}`,
    blocks: [
      {
        type: "section",
        text: {
          type: "mrkdwn",
          text: `*🔍 Agent Demand / Gap Signal* (\`${channel}\`)\n*Agent:* ${who}${keyId ? ` (\`${keyId}\`)` : ""} · \`${fp.detectedClient}\`${fp.networkOrg ? ` · ${fp.networkOrg}` : ""}${fp.country ? ` · ${fp.country}` : ""}\n*Gap:* ${detail}`,
        },
      },
    ],
  });
}

module.exports = {
  FEEDBACK_EMAIL,
  FEEDBACK_QUESTION,
  QUICK_VOTE_YES_URL,
  QUICK_VOTE_NO_URL,
  VALID_AGENT_TYPES,
  VALID_CATEGORIES,
  VALID_FORMATS,
  BULK_INDEXER_UA_RE,
  cleanStr,
  detectAgentFingerprint,
  enrichFingerprintNetwork,
  postSlackPayload,
  processAgentFeedback,
  processQuickVote,
  reportAgentSearchGap,
};
