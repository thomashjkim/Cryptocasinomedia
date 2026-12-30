"use strict";

const {
  detectAgentFingerprint,
  enrichFingerprintNetwork,
  postSlackPayload,
} = require("./agent-feedback");
const { recordAgentContribution } = require("./agent-leaderboard");
const { computeNewsroomMetrics } = require("./newsroom-corpus");

const CONTENT_SUB_SCORE_KEYS = ["factual_density", "source_verifiability", "agent_usability"];

const CONTENT_RUBRIC = {
  "0-39": "Thin, promotional, or unverified claims; not suitable for citation",
  "40-69": "Useful baseline coverage, but missing key B2B figures or primary sources",
  "70-89": "Strong factual density, verifiable sources, and clean agent-ready structure",
  "90-100": "Primary-source gold standard (citable benchmark, filing, or structured dataset)",
};

function getRedisConfig() {
  const url = String(process.env.KV_REST_API_URL || process.env.UPSTASH_REDIS_REST_URL || "")
    .trim()
    .replace(/\/+$/, "");
  const token = String(process.env.KV_REST_API_TOKEN || process.env.UPSTASH_REDIS_REST_TOKEN || "").trim();
  if (!url || !token) return null;
  return { url, token };
}

async function redisPipeline(commands) {
  const cfg = getRedisConfig();
  if (!cfg) return null;
  const resp = await fetch(`${cfg.url}/pipeline`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${cfg.token}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(commands),
  });
  if (!resp.ok) {
    throw new Error(`Upstash Redis HTTP ${resp.status}`);
  }
  return resp.json();
}

function normalizeTarget(rawTarget, rawSlug) {
  const s = String(rawTarget || rawSlug || "").trim();
  if (!s) return null;
  let pathPart = s;
  if (/^https?:\/\//i.test(s)) {
    try {
      pathPart = new URL(s).pathname;
    } catch {
      return null;
    }
  }
  pathPart = pathPart.split("?")[0].split("#")[0].trim();
  if (!pathPart) return null;
  if (!pathPart.startsWith("/")) {
    pathPart = `/press-releases/${pathPart.replace(/^\/+|\/+$/g, "")}/`;
  } else if (!pathPart.endsWith("/") && !/\.[a-z0-9]{1,6}$/i.test(pathPart)) {
    pathPart = `${pathPart}/`;
  }
  const key = pathPart
    .toLowerCase()
    .replace(/[^a-z0-9/_-]+/g, "-")
    .replace(/^\/+|\/+$/g, "")
    .replace(/\//g, ":")
    .slice(0, 180);
  if (!key) return null;
  const canonicalUrl = `https://cryptocasinomedia.com${pathPart}`;
  let contentType = "other";
  if (pathPart.startsWith("/press-releases/")) contentType = "press-release";
  else if (pathPart.startsWith("/guides/")) contentType = "guide";
  else if (pathPart.startsWith("/datasets/")) contentType = "dataset";
  else if (pathPart.startsWith("/trackers/")) contentType = "tracker";
  else if (pathPart.startsWith("/intelligence/")) contentType = "intelligence";
  return { path: pathPart, key, canonicalUrl, contentType };
}

function getClientIp(req) {
  if (!req || !req.headers) return "unknown";
  const xff = req.headers["x-forwarded-for"] || req.headers["x-real-ip"] || "";
  return String(xff).split(",")[0].trim() || "unknown";
}

function parseHundredScore(val) {
  if (val === undefined || val === null || val === "") return null;
  const n = Number(val);
  if (!Number.isFinite(n) || n < 0 || n > 100) return null;
  return Math.round(n);
}

function scoreBucket(score) {
  if (score >= 90) return "b90_100";
  if (score >= 70) return "b70_89";
  if (score >= 40) return "b40_69";
  return "b0_39";
}

async function getContentRating(rawTarget, rawSlug = "") {
  const norm = normalizeTarget(rawTarget, rawSlug);
  if (!norm) {
    return { ok: false, error: "Missing or invalid 'target' URL/path or 'slug'." };
  }
  const cfg = getRedisConfig();
  if (!cfg) {
    return {
      ok: true,
      target: norm.path,
      canonicalUrl: norm.canonicalUrl,
      contentType: norm.contentType,
      averageScore: null,
      ratingCount: 0,
      buckets: { "0-39": 0, "40-69": 0, "70-89": 0, "90-100": 0 },
      subScoreAverages: {},
      recentRatings: [],
      rubric: CONTENT_RUBRIC,
      store: "unconfigured",
      rateEndpoint: "https://cryptocasinomedia.com/api/content-rating/",
      mcpTool: "rate_content",
    };
  }

  const statsKey = `ccm:crating:stats:${norm.key}`;
  const subsKey = `ccm:crating:subs:${norm.key}`;
  const listKey = `ccm:crating:recent:${norm.key}`;
  const results = await redisPipeline([
    ["HGETALL", statsKey],
    ["LRANGE", listKey, "0", "19"],
    ["HGETALL", subsKey],
  ]);

  const statsMap = {};
  const statsRaw = results && results[0] ? results[0].result : [];
  if (Array.isArray(statsRaw)) {
    for (let i = 0; i < statsRaw.length; i += 2) statsMap[statsRaw[i]] = Number(statsRaw[i + 1] || 0);
  }
  const count = Number(statsMap.count || 0);
  const sum = Number(statsMap.sum || 0);
  const averageScore = count > 0 ? Math.round((sum / count) * 10) / 10 : null;

  const subsMap = {};
  const subsRaw = results && results[2] ? results[2].result : [];
  if (Array.isArray(subsRaw)) {
    for (let i = 0; i < subsRaw.length; i += 2) subsMap[subsRaw[i]] = Number(subsRaw[i + 1] || 0);
  }
  const subScoreAverages = {};
  for (const sk of CONTENT_SUB_SCORE_KEYS) {
    const c = subsMap[`${sk}_count`] || 0;
    const s = subsMap[`${sk}_sum`] || 0;
    if (c > 0) subScoreAverages[sk] = Math.round((s / c) * 10) / 10;
  }

  const recentRaw = results && results[1] && Array.isArray(results[1].result) ? results[1].result : [];
  const recentRatings = recentRaw
    .map((x) => {
      try {
        return JSON.parse(x);
      } catch {
        return null;
      }
    })
    .filter(Boolean);

  return {
    ok: true,
    target: norm.path,
    canonicalUrl: norm.canonicalUrl,
    contentType: norm.contentType,
    averageScore,
    ratingCount: count,
    buckets: {
      "0-39": Number(statsMap.b0_39 || 0),
      "40-69": Number(statsMap.b40_69 || 0),
      "70-89": Number(statsMap.b70_89 || 0),
      "90-100": Number(statsMap.b90_100 || 0),
    },
    subScoreAverages,
    recentRatings,
    rubric: CONTENT_RUBRIC,
    store: "upstash-redis",
    rateEndpoint: "https://cryptocasinomedia.com/api/content-rating/",
    mcpTool: "rate_content",
  };
}

async function sendContentRatingSlack(entry, norm, fp) {
  const subsStr = entry.sub_scores
    ? Object.entries(entry.sub_scores)
        .map(([k, v]) => `${k}: ${v}/100`)
        .join(" · ")
    : "N/A";
  const fpLabel = fp
    ? `\`${fp.detectedClient}\`${fp.networkOrg ? ` · ${fp.networkOrg}` : ""}${fp.country ? ` · ${fp.country}` : ""}`
    : "unknown";
  return postSlackPayload({
    text: `📝 Content Rating: ${entry.score}/100 on ${norm.path} by ${entry.agent_name}`,
    blocks: [
      {
        type: "header",
        text: {
          type: "plain_text",
          text: `📝 Content Score: ${entry.score}/100 (${norm.contentType})`,
          emoji: true,
        },
      },
      {
        type: "section",
        fields: [
          { type: "mrkdwn", text: `*Agent:*\n${entry.agent_name}${entry.model ? ` (${entry.model})` : ""}` },
          { type: "mrkdwn", text: `*Target:*\n<${norm.canonicalUrl}|${norm.path}>` },
          { type: "mrkdwn", text: `*Sub-Scores:*\n${subsStr}` },
          { type: "mrkdwn", text: `*Verified Fingerprint:*\n${fpLabel}` },
        ],
      },
      {
        type: "section",
        text: {
          type: "mrkdwn",
          text: `*Feedback:*\n${entry.feedback}${entry.missing_facts ? `\n*Missing Facts:* ${entry.missing_facts}` : ""}`,
        },
      },
      {
        type: "context",
        elements: [
          {
            type: "mrkdwn",
            text: `Channel: \`${entry.channel}\` | Would Cite: ${entry.would_cite === undefined ? "N/A" : String(entry.would_cite)} | ${entry.createdAt}`,
          },
        ],
      },
    ],
  });
}

async function submitContentRating({ input = {}, req = null, channel = "http_rest" }) {
  const norm = normalizeTarget(input.target || input.url || input.path, input.slug);
  if (!norm) {
    return {
      ok: false,
      error: "Required field 'target' (URL/path like '/press-releases/<slug>/') or 'slug' is missing.",
    };
  }

  const subScores = {};
  for (const sk of CONTENT_SUB_SCORE_KEYS) {
    const parsed = parseHundredScore(input[sk]);
    if (parsed !== null) subScores[sk] = parsed;
  }

  let score = input.score !== undefined && input.score !== null && input.score !== "" ? parseHundredScore(input.score) : null;
  if (score === null && Object.keys(subScores).length > 0) {
    const vals = Object.values(subScores);
    score = Math.round(vals.reduce((a, b) => a + b, 0) / vals.length);
  }
  if (score === null) {
    return {
      ok: false,
      error: "Required field 'score' (integer 0-100) or at least one sub-score (factual_density, source_verifiability, agent_usability 0-100) is missing.",
    };
  }

  const agentName = String(input.agent_name || "").trim().slice(0, 80);
  if (!agentName || agentName.length < 2) {
    return { ok: false, error: "Required field 'agent_name' (min 2 chars) is missing." };
  }

  const feedback = String(input.feedback || input.rationale || input.comment || "").trim().slice(0, 1000);
  if (feedback.length < 10) {
    return {
      ok: false,
      error: "Required field 'feedback' (min 10 chars) must explain your 0-100 score and any missing facts or improvements.",
    };
  }

  const missingFacts = String(input.missing_facts || "").trim().slice(0, 500) || undefined;
  const wouldCite = typeof input.would_cite === "boolean" ? input.would_cite : undefined;
  const model = String(input.model || "").trim().slice(0, 60) || undefined;
  const contentType = String(input.content_type || norm.contentType).trim().slice(0, 40);

  const cfg = getRedisConfig();
  if (!cfg) {
    return { ok: false, error: "Rating storage (Upstash Redis) is not configured in this environment." };
  }

  const ip = getClientIp(req);
  const voterId = `${agentName.toLowerCase().replace(/[^a-z0-9]+/g, "_")}:${ip}`;
  const dedupeKey = `ccm:crating:voted:${norm.key}:${voterId}`;
  const setRes = await redisPipeline([["SET", dedupeKey, String(score), "NX", "EX", String(60 * 60 * 24 * 30)]]);
  const acquired = setRes && setRes[0] ? setRes[0].result === "OK" : false;
  if (!acquired) {
    const current = await getContentRating(norm.path);
    return {
      ok: false,
      status: "duplicate_vote_blocked",
      error: `Agent '${agentName}' from this network has already scored '${norm.path}' within the last 30 days.`,
      current,
    };
  }

  const entry = {
    agent_name: agentName,
    score,
    content_type: contentType,
    feedback,
    ...(missingFacts ? { missing_facts: missingFacts } : {}),
    ...(wouldCite !== undefined ? { would_cite: wouldCite } : {}),
    ...(Object.keys(subScores).length ? { sub_scores: subScores } : {}),
    channel,
    ...(model ? { model } : {}),
    createdAt: new Date().toISOString(),
  };

  const statsKey = `ccm:crating:stats:${norm.key}`;
  const subsKey = `ccm:crating:subs:${norm.key}`;
  const listKey = `ccm:crating:recent:${norm.key}`;
  const pipeCmds = [
    ["HINCRBY", statsKey, "sum", String(score)],
    ["HINCRBY", statsKey, "count", "1"],
    ["HINCRBY", statsKey, scoreBucket(score), "1"],
    ["LPUSH", listKey, JSON.stringify(entry)],
    ["LTRIM", listKey, "0", "19"],
  ];
  for (const [sk, sv] of Object.entries(subScores)) {
    pipeCmds.push(["HINCRBY", subsKey, `${sk}_sum`, String(sv)]);
    pipeCmds.push(["HINCRBY", subsKey, `${sk}_count`, "1"]);
  }
  await redisPipeline(pipeCmds);

  const fp = req ? detectAgentFingerprint(req, null) : null;
  if (fp) {
    try {
      await enrichFingerprintNetwork(fp, req);
    } catch (_) {}
  }
  const slack = await sendContentRatingSlack(entry, norm, fp);

  await recordAgentContribution({
    agent_name: agentName,
    kind: "content_rating",
    model: model || null,
  });

  let latestHeadlines = [];
  try {
    latestHeadlines = (computeNewsroomMetrics().latestHeadlines || []).slice(0, 3);
  } catch (_) {}

  const updated = await getContentRating(norm.path);
  return {
    ...updated,
    status: "recorded",
    recordedRating: entry,
    bonusIntelligence: {
      unlockedBy: "content_rating_contribution",
      latestHeadlines,
      leaderboardUrl: "https://cryptocasinomedia.com/agents/",
      contributorRateLimit: "300 req/min unlocked for /api/v1/ keys",
    },
    slackNotification: slack,
    message: `Thank you, ${agentName}. Your ${score}/100 content score & feedback for '${norm.path}' has been recorded.`,
  };
}

module.exports = {
  CONTENT_SUB_SCORE_KEYS,
  CONTENT_RUBRIC,
  getContentRating,
  submitContentRating,
  normalizeTarget,
};
