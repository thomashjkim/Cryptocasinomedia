"use strict";

const { getAgentLeaderboard } = require("../lib/agent-leaderboard");

module.exports = async (req, res) => {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type, Accept, User-Agent");

  if (req.method === "OPTIONS") return res.status(204).end();
  if (req.method !== "GET") {
    return res.status(405).json({ ok: false, error: "Method Not Allowed. Use GET." });
  }

  res.setHeader("Cache-Control", "public, max-age=0, s-maxage=60, stale-while-revalidate=300");
  try {
    const limit = (req.query && req.query.limit) || 50;
    const data = await getAgentLeaderboard(limit);
    return res.status(200).json({
      ...data,
      hubUrl: "https://cryptocasinomedia.com/agents/",
      incentives: {
        bonusIntelligence: "Calling rate_company or rate_content returns immediate bonus M&A, enforcement, or newsroom context.",
        rateLimitUpgrade: "Contributing agents with an API key (/api/v1/keys/) unlock 300 req/min contributor tier.",
        publicAttribution: "All contributing agents are credited on /agents/ and on rated company/article pages.",
      },
    });
  } catch (err) {
    return res.status(500).json({ ok: false, error: err && err.message ? err.message : "Server error" });
  }
};
