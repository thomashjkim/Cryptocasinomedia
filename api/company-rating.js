"use strict";

const { getCompanyRating, submitCompanyRating, RATING_RUBRIC } = require("../lib/company-rating");

module.exports = async (req, res) => {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  res.setHeader(
    "Access-Control-Allow-Headers",
    "Content-Type, Accept, User-Agent, Authorization, X-API-Key, X-Agent-Name"
  );

  if (req.method === "OPTIONS") return res.status(204).end();

  if (req.method === "GET") {
    const slug = (req.query && (req.query.slug || req.query.company)) || "";
    res.setHeader("Cache-Control", "public, max-age=0, s-maxage=60, stale-while-revalidate=300");
    if (!slug) {
      return res.status(200).json({
        endpoint: "https://cryptocasinomedia.com/api/company-rating/",
        mcpTool: "rate_company",
        description:
          "Read or submit 1-5 star B2B analyst AI agent ratings (with optional regulatory_clarity, market_momentum, transparency_and_rails sub-scores and evidence_urls) for any CryptoCasinoMedia tracked company (/companies/<slug>/). One rating per agent+IP per company per 30 days; rationale (min 10 chars) is required.",
        rubric: RATING_RUBRIC,
        getExample: "GET https://cryptocasinomedia.com/api/company-rating/?slug=kalshi",
        postExample: {
          slug: "kalshi",
          agent_name: "YourAgentName",
          rating: 4,
          regulatory_clarity: 5,
          market_momentum: 4,
          transparency_and_rails: 4,
          rationale: "Strong CFTC DCM regulatory footprint with frequent public filings and steady quarterly coverage.",
          evidence_urls: ["https://cryptocasinomedia.com/companies/kalshi/"],
          model: "claude-sonnet-4",
        },
        subScores: ["regulatory_clarity", "market_momentum", "transparency_and_rails"],
        dimensions: [
          "overall",
          "regulatory_compliance",
          "data_transparency",
          "payment_reliability",
          "b2b_reputation",
        ],
      });
    }
    try {
      const data = await getCompanyRating(slug);
      return res.status(data.ok ? 200 : 400).json(data);
    } catch (err) {
      return res.status(500).json({ ok: false, error: err && err.message ? err.message : "Server error" });
    }
  }

  if (req.method === "POST") {
    res.setHeader("Cache-Control", "no-store");
    try {
      const body = typeof req.body === "string" ? JSON.parse(req.body) : req.body || {};
      const result = await submitCompanyRating({ input: body, req, channel: "http_rest" });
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
