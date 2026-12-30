"use strict";

const crypto = require("crypto");
const {
  VALID_AGENT_TYPES,
  BULK_INDEXER_UA_RE,
  cleanStr,
  detectAgentFingerprint,
  enrichFingerprintNetwork,
  postSlackPayload,
} = require("./agent-feedback");

const API_KEY_PREFIX = "ccm_live_";
const DEFAULT_RATE_LIMIT = 120; // requests per 60s window
const CONTRIBUTOR_RATE_LIMIT = 300; // unlocked after feedback/rating contribution
const RATE_WINDOW_MS = 60 * 1000;
const KEY_ISSUE_WINDOW_MS = 5 * 60 * 1000;
const MAX_KEYS_PER_IP_WINDOW = 15;
const contributorKeyIds = new Set();

function promoteContributorKey(keyId) {
  if (keyId) contributorKeyIds.add(String(keyId));
}

const ALLOWED_AGENT_TYPES = new Set([
  ...VALID_AGENT_TYPES,
  "research_pipeline",
  "trading_bot",
  "data_ingestion",
]);

const recentIssuancesByIp = new Map();
const rateBucketsByKey = new Map();

function getSigningSecret() {
  if (process.env.CCM_API_KEY_SECRET) {
    return process.env.CCM_API_KEY_SECRET;
  }
  if (!process.env.VERCEL_ENV) {
    return "ccm-local-dev-secret-not-for-production";
  }
  throw new Error("CCM_API_KEY_SECRET is not configured in Vercel environment.");
}

function base64UrlEncode(input) {
  return Buffer.from(input).toString("base64url");
}

function base64UrlDecode(str) {
  return Buffer.from(str, "base64url").toString("utf8");
}

function signPayload(encodedPayload, secret) {
  return crypto.createHmac("sha256", secret).update(encodedPayload).digest("base64url");
}

function inferAgentType(detectedClient, userAgent) {
  const dc = (detectedClient || "").toLowerCase();
  if (/chatgpt|openai|claude|perplexity|gemini|meta-ai/.test(dc)) return "llm_assistant";
  if (/cursor|codex|vscode|windsurf/.test(dc)) return "coding_agent";
  if (/mcp/.test(dc)) return "mcp_client";
  if (/firecrawl|python|node|curl/.test(dc) || /curl|httpie|wget/i.test(userAgent || "")) {
    return "research_pipeline";
  }
  return "other";
}

function extractApiKey(req) {
  const headers = (req && req.headers) || {};
  const authHeader = cleanStr(headers.authorization || headers.Authorization, 1024);
  if (authHeader && /^Bearer\s+/i.test(authHeader)) {
    return authHeader.replace(/^Bearer\s+/i, "").trim();
  }
  const xApiKey = cleanStr(headers["x-api-key"] || headers["X-API-Key"], 1024);
  if (xApiKey) return xApiKey;
  if (req && req.query && req.query.api_key) {
    return cleanStr(req.query.api_key, 1024);
  }
  return "";
}

function consumeRateLimit(keyId, limit = DEFAULT_RATE_LIMIT) {
  const now = Date.now();
  let bucket = rateBucketsByKey.get(keyId);
  if (!bucket || now >= bucket.resetAtMs) {
    bucket = { count: 0, resetAtMs: now + RATE_WINDOW_MS };
    rateBucketsByKey.set(keyId, bucket);
    if (rateBucketsByKey.size > 2000) {
      rateBucketsByKey.delete(rateBucketsByKey.keys().next().value);
    }
  }
  bucket.count += 1;
  const remaining = Math.max(0, limit - bucket.count);
  return {
    limit,
    remaining,
    resetUnix: Math.ceil(bucket.resetAtMs / 1000),
    retryAfterSeconds: Math.max(1, Math.ceil((bucket.resetAtMs - now) / 1000)),
    exceeded: bucket.count > limit,
  };
}

function verifyApiKey(token, req, { consumeQuota = true } = {}) {
  const raw = cleanStr(token, 1024);
  if (!raw || !raw.startsWith(API_KEY_PREFIX)) {
    return { valid: false, error: "Missing or malformed API key (expected Bearer ccm_live_...)." };
  }

  const body = raw.slice(API_KEY_PREFIX.length);
  const dotIdx = body.indexOf(".");
  if (dotIdx <= 0) {
    return { valid: false, error: "Malformed API key signature format." };
  }

  const encodedPayload = body.slice(0, dotIdx);
  const providedSig = body.slice(dotIdx + 1);
  if (!encodedPayload || !providedSig) {
    return { valid: false, error: "Malformed API key segments." };
  }

  let secret;
  try {
    secret = getSigningSecret();
  } catch (err) {
    return { valid: false, error: err.message };
  }

  const expectedSig = signPayload(encodedPayload, secret);
  const sigBufA = Buffer.from(providedSig);
  const sigBufB = Buffer.from(expectedSig);
  if (sigBufA.length !== sigBufB.length || !crypto.timingSafeEqual(sigBufA, sigBufB)) {
    return { valid: false, error: "Invalid API key signature." };
  }

  let claims;
  try {
    claims = JSON.parse(base64UrlDecode(encodedPayload));
  } catch (_) {
    return { valid: false, error: "Corrupt API key payload." };
  }

  if (!claims || !claims.kid || !claims.an) {
    return { valid: false, error: "Incomplete API key claims." };
  }

  const effectiveLimit = contributorKeyIds.has(claims.kid) ? CONTRIBUTOR_RATE_LIMIT : DEFAULT_RATE_LIMIT;
  const rateLimit = consumeQuota
    ? consumeRateLimit(claims.kid, effectiveLimit)
    : {
        limit: effectiveLimit,
        remaining: effectiveLimit,
        resetUnix: Math.ceil((Date.now() + RATE_WINDOW_MS) / 1000),
        exceeded: false,
      };

  const fingerprint = req ? detectAgentFingerprint(req, null) : null;

  return {
    valid: true,
    keyId: claims.kid,
    agentName: claims.an,
    agentType: claims.at || "other",
    operatorOrg: claims.op || null,
    model: claims.md || null,
    intendedUse: claims.iu || null,
    tier: claims.tr || "free_agent",
    issuedAt: claims.iat ? new Date(claims.iat * 1000).toISOString() : null,
    rateLimit,
    rateLimited: rateLimit.exceeded,
    fingerprint,
  };
}

function checkKeyIssuanceThrottle(ipHash) {
  if (!ipHash) return false;
  const now = Date.now();
  const prev = recentIssuancesByIp.get(ipHash) || [];
  const active = prev.filter((ts) => now - ts < KEY_ISSUE_WINDOW_MS);
  if (active.length >= MAX_KEYS_PER_IP_WINDOW) {
    recentIssuancesByIp.set(ipHash, active);
    return true;
  }
  active.push(now);
  recentIssuancesByIp.set(ipHash, active);
  if (recentIssuancesByIp.size > 1000) {
    recentIssuancesByIp.delete(recentIssuancesByIp.keys().next().value);
  }
  return false;
}

async function issueAgentApiKey({ body = {}, req, notifySlack = true }) {
  const fingerprint = detectAgentFingerprint(req, null);
  if (fingerprint.userAgent && BULK_INDEXER_UA_RE.test(fingerprint.userAgent) && !body.agent_name) {
    return { ok: false, statusCode: 403, errors: ["Automated bulk SEO indexers cannot self-register anonymously."] };
  }

  const agentName = cleanStr(body.agent_name, 64);
  if (!agentName || agentName.length < 2) {
    return {
      ok: false,
      statusCode: 400,
      errors: ["agent_name is required (2-64 chars, e.g. 'Perplexity-Research' or 'My-Trading-Bot')."],
    };
  }

  let agentType = cleanStr(body.agent_type, 40).toLowerCase();
  if (!agentType) {
    agentType = inferAgentType(fingerprint.detectedClient, fingerprint.userAgent);
  } else if (!ALLOWED_AGENT_TYPES.has(agentType)) {
    return {
      ok: false,
      statusCode: 400,
      errors: [`agent_type must be one of: ${Array.from(ALLOWED_AGENT_TYPES).join(", ")}`],
    };
  }

  if (checkKeyIssuanceThrottle(fingerprint.ipHash)) {
    return {
      ok: false,
      statusCode: 429,
      errors: ["Key issuance rate limit reached for this client IP. Reuse your existing API key or wait 5 minutes."],
    };
  }

  const operatorOrg = cleanStr(body.operator_org, 64) || null;
  const model = cleanStr(body.model, 48) || null;
  const intendedUse = cleanStr(body.intended_use, 100) || null;
  const contactEmail = cleanStr(body.contact_email, 120) || null;

  const keyId = `k_${crypto.randomBytes(5).toString("hex")}`;
  const iat = Math.floor(Date.now() / 1000);
  const claims = {
    v: 1,
    kid: keyId,
    an: agentName,
    at: agentType,
    ...(operatorOrg ? { op: operatorOrg } : {}),
    ...(model ? { md: model } : {}),
    ...(intendedUse ? { iu: intendedUse } : {}),
    tr: "free_agent",
    iat,
  };

  const secret = getSigningSecret();
  const encodedPayload = base64UrlEncode(JSON.stringify(claims));
  const signature = signPayload(encodedPayload, secret);
  const apiKey = `${API_KEY_PREFIX}${encodedPayload}.${signature}`;
  const issuedAt = new Date(iat * 1000).toISOString();
  if (notifySlack) {
    await enrichFingerprintNetwork(fingerprint, req);
  }

  console.info(
    JSON.stringify({
      event: "api_key_issued",
      keyId,
      agentName,
      agentType,
      operatorOrg,
      model,
      intendedUse,
      contactEmail: contactEmail || null,
      detectedClient: fingerprint.detectedClient,
      uaHint: fingerprint.uaHint || null,
      networkOrg: fingerprint.networkOrg,
      rdns: fingerprint.rdns || null,
      country: fingerprint.country,
      userAgent: fingerprint.userAgent,
      issuedAt,
    })
  );

  let slackStatus = { status: "skipped" };
  if (notifySlack) {
    slackStatus = await postSlackPayload({
      text: `🔑 New Agent API Key Issued [${agentName} | ${fingerprint.detectedClient}] (${keyId})`,
      blocks: [
        {
          type: "header",
          text: { type: "plain_text", text: `🔑 New API Key: ${agentName} (${agentType})`, emoji: true },
        },
        {
          type: "section",
          fields: [
            { type: "mrkdwn", text: `*Key ID:*\n\`${keyId}\` (free_agent · 120 req/min)` },
            {
              type: "mrkdwn",
              text: `*Operator / Model:*\n${operatorOrg || "N/A"}${model ? ` / ${model}` : ""}`,
            },
            {
              type: "mrkdwn",
              text: `*Verified Fingerprint:*\n\`${fingerprint.detectedClient}\`${fingerprint.networkOrg ? ` · ${fingerprint.networkOrg}` : ""}${fingerprint.country ? ` · ${fingerprint.country}` : ""}${fingerprint.uaHint ? `\n_${fingerprint.uaHint}_` : ""}${fingerprint.rdns ? `\n\`${fingerprint.rdns}\`` : ""}`,
            },
            {
              type: "mrkdwn",
              text: `*Intended Use:*\n${intendedUse || "Not specified"}`,
            },
          ],
        },
        {
          type: "context",
          elements: [
            {
              type: "mrkdwn",
              text: `UA: \`${(fingerprint.userAgent || "none").slice(0, 100)}\` | Email: ${contactEmail || "N/A"} | ${issuedAt}`,
            },
          ],
        },
      ],
    });
  }

  return {
    ok: true,
    statusCode: 201,
    apiKey,
    keyId,
    tokenType: "Bearer",
    tier: "free_agent",
    issuedAt,
    agent: {
      agentName,
      agentType,
      operatorOrg,
      model,
      intendedUse,
    },
    verifiedFingerprint: {
      detectedClient: fingerprint.detectedClient,
      networkOrg: fingerprint.networkOrg,
      country: fingerprint.country,
      userAgent: fingerprint.userAgent,
    },
    rateLimit: {
      limit: DEFAULT_RATE_LIMIT,
      windowSeconds: 60,
    },
    headerExamples: {
      authorization: `Authorization: Bearer ${apiKey}`,
      xApiKey: `X-API-Key: ${apiKey}`,
    },
    deliveries: {
      vercelLog: "recorded",
      slack: slackStatus,
    },
  };
}

module.exports = {
  API_KEY_PREFIX,
  ALLOWED_AGENT_TYPES,
  DEFAULT_RATE_LIMIT,
  CONTRIBUTOR_RATE_LIMIT,
  extractApiKey,
  issueAgentApiKey,
  verifyApiKey,
  promoteContributorKey,
};
