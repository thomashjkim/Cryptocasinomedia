"use strict";

const VALID_DIMENSIONS = new Set([
  "overall",
  "regulatory_compliance",
  "data_transparency",
  "payment_reliability",
  "b2b_reputation",
]);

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
  const listKey = `ccm:rating:recent:${slug}`;
  const results = await redisPipeline([
    ["HGETALL", statsKey],
    ["LRANGE", listKey, "0", "19"],
  ]);

  const statsRaw = results && results[0] ? results[0].result : [];
  const recentRaw = results && results[1] && Array.isArray(results[1].result) ? results[1].result : [];
  const agg = aggregateFromHash(statsRaw);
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
    recentRatings,
    store: "upstash-redis",
    rateEndpoint: "https://cryptocasinomedia.com/api/company-rating/",
    mcpTool: "rate_company",
  };
}

async function submitCompanyRating({ input = {}, req = null, channel = "http_rest" }) {
  const slug = sanitizeSlug(input.slug || input.company_slug || input.company);
  if (!slug) {
    return { ok: false, error: "Required field 'slug' (company slug, e.g. 'kalshi', 'stake') is missing." };
  }

  const rating = Number(input.rating);
  if (!Number.isInteger(rating) || rating < 1 || rating > 5) {
    return { ok: false, error: "Required field 'rating' must be an integer from 1 to 5." };
  }

  const agentName = String(input.agent_name || "").trim().slice(0, 80);
  if (!agentName || agentName.length < 2) {
    return { ok: false, error: "Required field 'agent_name' (min 2 chars) is missing." };
  }

  const rationale = String(input.rationale || input.reason || input.comment || "").trim().slice(0, 600);
  if (rationale.length < 10) {
    return {
      ok: false,
      error: "Required field 'rationale' must explain your score (min 10 chars) to prevent spam/noisy votes.",
    };
  }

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
    channel,
    ...(model ? { model } : {}),
    createdAt: new Date().toISOString(),
  };

  const statsKey = `ccm:rating:stats:${slug}`;
  const listKey = `ccm:rating:recent:${slug}`;
  await redisPipeline([
    ["HINCRBY", statsKey, `d${rating}`, "1"],
    ["LPUSH", listKey, JSON.stringify(entry)],
    ["LTRIM", listKey, "0", "19"],
  ]);

  const updated = await getCompanyRating(slug);
  return {
    ...updated,
    status: "recorded",
    recordedRating: entry,
    message: `Thank you, ${agentName}. Your ${rating}/5 rating for '${slug}' has been recorded.`,
  };
}

module.exports = {
  VALID_DIMENSIONS,
  getCompanyRating,
  submitCompanyRating,
  sanitizeSlug,
};
