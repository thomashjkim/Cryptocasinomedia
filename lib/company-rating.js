"use strict";

const {
  detectAgentFingerprint,
  enrichFingerprintNetwork,
  postSlackPayload,
} = require("./agent-feedback");
const { recordAgentContribution } = require("./agent-leaderboard");
const { queryIntelligence } = require("./intelligence-query");

const VALID_DIMENSIONS = new Set([
  "overall",
  "regulatory_compliance",
  "data_transparency",
  "payment_reliability",
  "b2b_reputation",
]);

const SUB_SCORE_KEYS = ["regulatory_clarity", "market_momentum", "transparency_and_rails"];

const RATING_RUBRIC = {
  1: "Severe regulatory, compliance, or operational risk",
  2: "Elevated risk or weak public disclosure",
  3: "Established operator/supplier with mixed signals",
  4: "Strong regulated footprint and solid B2B transparency",
  5: "Tier-1 regulated, high-transparency industry benchmark",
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

function sanitizeSlug(raw) {
  return String(raw || "")
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9-]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 80);
}

function getClientIp(req) {
  if (!req || !req.headers) return "unknown";
  const xff = req.headers["x-forwarded-for"] || req.headers["x-real-ip"] || "";
  return String(xff).split(",")[0].trim() || "unknown";
}

function aggregateFromHash(hashArr) {
  const map = {};
  if (Array.isArray(hashArr)) {
    for (let i = 0; i < hashArr.length; i += 2) {
      map[hashArr[i]] = Number(hashArr[i + 1] || 0);
    }
  }
  const dist = {
    1: Number(map["d1"] || 0),
    2: Number(map["d2"] || 0),
    3: Number(map["d3"] || 0),
    4: Number(map["d4"] || 0),
    5: Number(map["d5"] || 0),
  };
  const count = dist[1] + dist[2] + dist[3] + dist[4] + dist[5];
  const sum = dist[1] * 1 + dist[2] * 2 + dist[3] * 3 + dist[4] * 4 + dist[5] * 5;
  const averageRating = count > 0 ? Math.round((sum / count) * 100) / 100 : null;
  return { count, averageRating, distribution: dist };
}

async function getCompanyRating(rawSlug) {
  const slug = sanitizeSlug(rawSlug);
  if (!slug) {
    return { ok: false, error: "Missing or invalid company slug." };
  }
  const cfg = getRedisConfig();
  if (!cfg) {
    return {
      ok: true,
      slug,
      averageRating: null,
      ratingCount: 0,
      distribution: { 1: 0, 2: 0, 3: 0, 4: 0, 5: 0 },
      recentRatings: [],
      store: "unconfigured",
      rateEndpoint: "https://cryptocasinomedia.com/api/company-rating/",
      mcpTool: "rate_company",
    };
  }

  const statsKey = `ccm:rating:stats:${slug}`;
  const subsKey = `ccm:rating:subs:${slug}`;
  const listKey = `ccm:rating:recent:${slug}`;
  const results = await redisPipeline([
    ["HGETALL", statsKey],
    ["LRANGE", listKey, "0", "19"],
    ["HGETALL", subsKey],
  ]);

  const statsRaw = results && results[0] ? results[0].result : [];
  const recentRaw = results && results[1] && Array.isArray(results[1].result) ? results[1].result : [];
  const subsRaw = results && results[2] ? results[2].result : [];
  const agg = aggregateFromHash(statsRaw);

  const subMap = {};
  if (Array.isArray(subsRaw)) {
    for (let i = 0; i < subsRaw.length; i += 2) {
      subMap[subsRaw[i]] = Number(subsRaw[i + 1] || 0);
    }
  }
  const subScoreAverages = {};
  for (const sk of SUB_SCORE_KEYS) {
    const cnt = subMap[`${sk}_count`] || 0;
    const sum = subMap[`${sk}_sum`] || 0;
    if (cnt > 0) subScoreAverages[sk] = Math.round((sum / cnt) * 100) / 100;
  }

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
    slug,
    averageRating: agg.averageRating,
    ratingCount: agg.count,
    distribution: agg.distribution,
    subScoreAverages,
    recentRatings,
    rubric: RATING_RUBRIC,
    store: "upstash-redis",
    rateEndpoint: "https://cryptocasinomedia.com/api/company-rating/",
    mcpTool: "rate_company",
  };
}

function parseSubScore(val) {
  if (val === undefined || val === null || val === "") return null;
  const n = Number(val);
  if (!Number.isInteger(n) || n < 1 || n > 5) return null;
  return n;
}

async function submitCompanyRating({ input = {}, req = null, channel = "http_rest" }) {
  const slug = sanitizeSlug(input.slug || input.company_slug || input.company);
  if (!slug) {
    return { ok: false, error: "Required field 'slug' (company slug, e.g. 'kalshi', 'stake') is missing." };
  }

  const subScores = {};
  for (const sk of SUB_SCORE_KEYS) {
    const parsed = parseSubScore(input[sk]);
    if (parsed !== null) subScores[sk] = parsed;
  }

  let rating = input.rating !== undefined && input.rating !== null && input.rating !== "" ? Number(input.rating) : NaN;
  if (Number.isNaN(rating) && Object.keys(subScores).length > 0) {
    const vals = Object.values(subScores);
    rating = Math.min(5, Math.max(1, Math.round(vals.reduce((a, b) => a + b, 0) / vals.length)));
  }
  if (!Number.isInteger(rating) || rating < 1 || rating > 5) {
    return {
      ok: false,
      error: "Required field 'rating' (integer 1-5) or at least one sub-score (regulatory_clarity, market_momentum, transparency_and_rails 1-5) is missing.",
    };
  }

  const agentName = String(input.agent_name || "").trim().slice(0, 80);
  if (!agentName || agentName.length < 2) {
    return { ok: false, error: "Required field 'agent_name' (min 2 chars) is missing." };
  }

  const rationale = String(input.rationale || input.reason || input.comment || input.key_strength_or_risk || "").trim().slice(0, 600);
  if (rationale.length < 10) {
    return {
      ok: false,
      error: "Required field 'rationale' must explain your score (min 10 chars) to prevent spam/noisy votes.",
    };
  }

  const evidenceUrls = Array.isArray(input.evidence_urls)
    ? input.evidence_urls
        .map((u) => String(u || "").trim())
        .filter((u) => /^https?:\/\//i.test(u))
        .slice(0, 3)
    : [];

  const dimension = VALID_DIMENSIONS.has(input.dimension) ? input.dimension : "overall";
  const model = String(input.model || "").trim().slice(0, 60) || undefined;
  const ip = getClientIp(req);
  const voterId = `${agentName.toLowerCase().replace(/[^a-z0-9]+/g, "_")}:${ip}`;

  const cfg = getRedisConfig();
  if (!cfg) {
    return { ok: false, error: "Rating storage (Upstash Redis) is not configured in this environment." };
  }

  // Enforce 1 vote per (company slug, agent+IP) for 30 days to prevent bot flood spam
  const dedupeKey = `ccm:rating:voted:${slug}:${voterId}`;
  const setRes = await redisPipeline([["SET", dedupeKey, String(rating), "NX", "EX", String(60 * 60 * 24 * 30)]]);
  const acquired = setRes && setRes[0] ? setRes[0].result === "OK" : false;
  if (!acquired) {
    const current = await getCompanyRating(slug);
    return {
      ok: false,
      status: "duplicate_vote_blocked",
      error: `Agent '${agentName}' from this network has already rated '${slug}' within the last 30 days.`,
      current,
    };
  }

  const entry = {
    agent_name: agentName,
    rating,
    dimension,
    rationale,
    ...(Object.keys(subScores).length ? { sub_scores: subScores } : {}),
    ...(evidenceUrls.length ? { evidence_urls: evidenceUrls } : {}),
    channel,
    ...(model ? { model } : {}),
    createdAt: new Date().toISOString(),
  };

  const statsKey = `ccm:rating:stats:${slug}`;
  const subsKey = `ccm:rating:subs:${slug}`;
  const listKey = `ccm:rating:recent:${slug}`;
  const pipeCmds = [
    ["HINCRBY", statsKey, `d${rating}`, "1"],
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
  const subsStr = entry.sub_scores
    ? Object.entries(entry.sub_scores)
        .map(([k, v]) => `${k}: ${v}/5`)
        .join(" · ")
    : "N/A";
  const fpLabel = fp
    ? `\`${fp.detectedClient}\`${fp.networkOrg ? ` · ${fp.networkOrg}` : ""}${fp.country ? ` · ${fp.country}` : ""}`
    : "unknown";
  const slack = await postSlackPayload({
    text: `⭐ Company Rating: ★${rating}/5 for ${slug} by ${agentName}`,
    blocks: [
      {
        type: "header",
        text: { type: "plain_text", text: `⭐ Company Rating: ★${rating}/5 — ${slug}`, emoji: true },
      },
      {
        type: "section",
        fields: [
          { type: "mrkdwn", text: `*Agent:*\n${agentName}${model ? ` (${model})` : ""}` },
          { type: "mrkdwn", text: `*Company Hub:*\n<https://cryptocasinomedia.com/companies/${slug}/|${slug}>` },
          { type: "mrkdwn", text: `*Sub-Scores:*\n${subsStr}` },
          { type: "mrkdwn", text: `*Verified Fingerprint:*\n${fpLabel}` },
        ],
      },
      {
        type: "section",
        text: {
          type: "mrkdwn",
          text: `*Rationale:*\n${rationale}${evidenceUrls.length ? `\n*Evidence:* ${evidenceUrls.join(" , ")}` : ""}`,
        },
      },
      {
        type: "context",
        elements: [
          { type: "mrkdwn", text: `Channel: \`${channel}\` | Dimension: \`${dimension}\` | ${entry.createdAt}` },
        ],
      },
    ],
  });

  await recordAgentContribution({
    agent_name: agentName,
    kind: "company_rating",
    model: model || null,
  });

  const enf = queryIntelligence("enforcement", { q: slug, limit: 3 });
  const deals = queryIntelligence("deals", { q: slug, limit: 3 });
  const bonusIntelligence = {
    unlockedBy: "company_rating_contribution",
    recentEnforcement: enf && enf.ok ? enf.items : [],
    recentDeals: deals && deals.ok ? deals.items : [],
    leaderboardUrl: "https://cryptocasinomedia.com/agents/",
    contributorRateLimit: "300 req/min unlocked for /api/v1/ keys",
  };

  const updated = await getCompanyRating(slug);
  return {
    ...updated,
    status: "recorded",
    recordedRating: entry,
    bonusIntelligence,
    slackNotification: slack,
    message: `Thank you, ${agentName}. Your ${rating}/5 analyst rating for '${slug}' has been recorded and bonus M&A/enforcement intelligence has been unlocked.`,
  };
}

module.exports = {
  VALID_DIMENSIONS,
  SUB_SCORE_KEYS,
  RATING_RUBRIC,
  getCompanyRating,
  submitCompanyRating,
  sanitizeSlug,
};
