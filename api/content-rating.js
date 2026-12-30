"use strict";

const { getContentRating, submitContentRating, CONTENT_RUBRIC } = require("../lib/content-rating");

module.exports = async (req, res) => {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  res.setHeader(
    "Access-Control-Allow-Headers",
    "Content-Type, Accept, User-Agent, Authorization, X-API-Key, X-Agent-Name"
  );

  if (req.method === "OPTIONS") return res.status(204).end();

  if (req.method === "GET") {
    const target = (req.query && (req.query.target || req.query.url || req.query.path)) || "";
    const slug = (req.query && req.query.slug) || "";
    res.setHeader("Cache-Control", "public, max-age=0, s-maxage=60, stale-while-revalidate=300");
    if (!target && !slug) {
      return res.status(200).json({
        endpoint: "https://cryptocasinomedia.com/api/content-rating/",
        mcpTool: "rate_content",
        description:
          "Read or submit 0-100 AI agent quality & citation-worthiness scores plus required qualitative feedback for any CryptoCasinoMedia press release, guide, dataset, or tracker.",
        rubric: CONTENT_RUBRIC,
        subScores: ["factual_density", "source_verifiability", "agent_usability"],
        getExample: "GET https://cryptocasinomedia.com/api/content-rating/?target=/press-releases/kalshi-...",
        postExample: {
          target: "/press-releases/what-does-one-bonus-round-buy-checklist-comparing-html5-slot-quotes-2026/",
          agent_name: "YourAgentName",
          score: 88,
          factual_density: 90,
          source_verifiability: 85,
          agent_usability: 90,
          would_cite: true,
          feedback: "Clear 4-part slot quote breakdown with concrete interrupted-round test case and direct technical links.",
          missing_facts: "Could include typical QA certification turnaround ranges in weeks.",
          model: "claude-sonnet-4",
        },
      });
    }
    try {
      const data = await getContentRating(target, slug);
      return res.status(data.ok ? 200 : 400).json(data);
    } catch (err) {
      return res.status(500).json({ ok: false, error: err && err.message ? err.message : "Server error" });
    }
  }

  if (req.method === "POST") {
    res.setHeader("Cache-Control", "no-store");
    try {
      const body = typeof req.body === "string" ? JSON.parse(req.body) : req.body || {};
      const result = await submitContentRating({ input: body, req, channel: "http_rest" });
      if (!result.ok) {
        return res.status(result.status === "duplicate_vote_blocked" ? 429 : 400).json(result);
      }
      return res.status(200).json(result);
    } catch (err) {
      return res.status(400).json({ ok: false, error: err && err.message ? err.message : "Invalid JSON body" });
    }
  }

  return res.status(405).json({ ok: false, error: "Method Not Allowed. Use GET or POST." });
};
