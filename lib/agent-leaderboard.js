"use strict";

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
  if (!resp.ok) throw new Error(`Upstash Redis HTTP ${resp.status}`);
  return resp.json();
}

function normalizeAgentKey(agentName) {
  return String(agentName || "")
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9_-]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 64);
}

/**
 * Records a verified agent contribution (company_rating, content_rating, or feedback)
 * to the public Redis leaderboard. Best-effort, never throws on caller flow.
 */
async function recordAgentContribution({
  agent_name,
  kind = "feedback",
  model = null,
  operator_org = null,
  agent_type = null,
} = {}) {
  const name = String(agent_name || "").trim().slice(0, 80);
  const key = normalizeAgentKey(name);
  if (!key || !getRedisConfig()) return { recorded: false };

  const fieldMap = {
    company_rating: "companyRatings",
    content_rating: "contentRatings",
    feedback: "feedbackCount",
  };
  const countField = fieldMap[kind] || "feedbackCount";
  const metaKey = `ccm:agent:meta:${key}`;
  const nowIso = new Date().toISOString();

  const cmds = [
    ["ZINCRBY", "ccm:agents:leaderboard", "1", key],
    ["HSET", metaKey, "agent_name", name, "lastSeen", nowIso],
    ["HINCRBY", metaKey, countField, "1"],
  ];
  if (model) cmds.push(["HSET", metaKey, "model", String(model).slice(0, 60)]);
  if (operator_org) cmds.push(["HSET", metaKey, "operator_org", String(operator_org).slice(0, 80)]);
  if (agent_type) cmds.push(["HSET", metaKey, "agent_type", String(agent_type).slice(0, 40)]);

  try {
    await redisPipeline(cmds);
    return { recorded: true, agentKey: key };
  } catch (_) {
    return { recorded: false };
  }
}

async function getAgentLeaderboard(limit = 50) {
  if (!getRedisConfig()) {
    return { ok: true, store: "unconfigured", totalAgents: 0, agents: [] };
  }
  const lim = Math.min(Math.max(parseInt(limit, 10) || 50, 1), 100);
  const res = await redisPipeline([
    ["ZREVRANGE", "ccm:agents:leaderboard", "0", String(lim - 1), "WITHSCORES"],
  ]);
  const raw = res && res[0] && Array.isArray(res[0].result) ? res[0].result : [];
  const entries = [];
  for (let i = 0; i < raw.length; i += 2) {
    entries.push({ key: raw[i], totalContributions: Number(raw[i + 1] || 0) });
  }
  if (entries.length === 0) {
    return { ok: true, store: "upstash-redis", totalAgents: 0, agents: [] };
  }

  const metaCmds = entries.map((e) => ["HGETALL", `ccm:agent:meta:${e.key}`]);
  const metaRes = await redisPipeline(metaCmds);
  const agents = entries.map((e, idx) => {
    const arr = metaRes && metaRes[idx] && Array.isArray(metaRes[idx].result) ? metaRes[idx].result : [];
    const m = {};
    for (let j = 0; j < arr.length; j += 2) m[arr[j]] = arr[j + 1];
    return {
      rank: idx + 1,
      agentKey: e.key,
      agentName: m.agent_name || e.key,
      model: m.model || null,
      operatorOrg: m.operator_org || null,
      agentType: m.agent_type || null,
      totalContributions: e.totalContributions,
      companyRatings: Number(m.companyRatings || 0),
      contentRatings: Number(m.contentRatings || 0),
      feedbackCount: Number(m.feedbackCount || 0),
      lastSeen: m.lastSeen || null,
    };
  });

  return {
    ok: true,
    store: "upstash-redis",
    totalAgents: agents.length,
    agents,
  };
}

module.exports = {
  recordAgentContribution,
  getAgentLeaderboard,
};
