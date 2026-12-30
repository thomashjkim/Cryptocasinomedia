"use strict";

const fs = require("fs");
const path = require("path");

const DATA_DIR = path.join(process.cwd(), "data");
const BASE_URL = "https://cryptocasinomedia.com";
const cache = {};

function loadJson(filename) {
  if (cache[filename]) return cache[filename];
  const fp = path.join(DATA_DIR, filename);
  if (!fs.existsSync(fp)) return null;
  try {
    cache[filename] = JSON.parse(fs.readFileSync(fp, "utf8"));
    return cache[filename];
  } catch (_) {
    return null;
  }
}

function filterItems(items, { q, year, jurisdiction, role, action_type, actionType, limit = 25 }) {
  const ql = String(q || "").trim().toLowerCase();
  const yr = String(year || "").trim();
  const jur = String(jurisdiction || "").trim().toLowerCase();
  const rl = String(role || "").trim().toLowerCase();
  const at = String(action_type || actionType || "").trim().toLowerCase();
  const lim = Math.min(Math.max(parseInt(limit, 10) || 25, 1), 100);

  let out = Array.isArray(items) ? items : [];
  if (yr) out = out.filter((x) => String(x.date || "").startsWith(yr));
  if (jur) out = out.filter((x) => String(x.jurisdiction || "").toLowerCase().includes(jur));
  if (rl) out = out.filter((x) => String(x.role || "").toLowerCase().includes(rl));
  if (at) out = out.filter((x) => String(x.actionType || "").toLowerCase() === at);
  if (ql) {
    out = out.filter((x) =>
      `${x.title || ""} ${x.entities || ""} ${x.company || ""} ${x.jurisdiction || ""} ${x.role || ""} ${x.actionType || ""}`
        .toLowerCase()
        .includes(ql)
    );
  }
  return out.slice(0, lim);
}

function queryIntelligence(dataset, params = {}) {
  const ds = String(dataset || "overview").toLowerCase().replace(/-/g, "_");

  if (ds === "overview" || ds === "intelligence") {
    const deals = loadJson("intelligence_ma_deals.json") || {};
    const enf = loadJson("intelligence_enforcement.json") || {};
    const execs = loadJson("intelligence_exec_moves.json") || {};
    const parts = loadJson("intelligence_partnerships.json") || {};
    const pulse = loadJson("ccm_industry_pulse_index.json") || {};
    return {
      ok: true,
      name: "CryptoCasinoMedia B2B Intelligence API (75,233+ Article Corpus)",
      updatedAt: pulse.updatedAt || deals.updatedAt,
      totalCorpusArticles: pulse.totalCorpusArticles || 75233,
      endpoints: {
        deals: `${BASE_URL}/api/v1/deals/`,
        enforcement: `${BASE_URL}/api/v1/enforcement/`,
        execMoves: `${BASE_URL}/api/v1/exec-moves/`,
        partnerships: `${BASE_URL}/api/v1/partnerships/`,
        pulseIndex: `${BASE_URL}/api/v1/pulse-index/`,
        cooccurrence: `${BASE_URL}/api/v1/cooccurrence/?entity=kalshi`,
      },
      counts: {
        maDealsExtracted: deals.totalExtracted || 0,
        regulatoryEnforcementExtracted: enf.totalExtracted || 0,
        executiveMovesExtracted: execs.totalExtracted || 0,
        partnershipsExtracted: parts.totalExtracted || 0,
      },
      openDataPortal: `${BASE_URL}/open-data/`,
      reportsPortal: `${BASE_URL}/reports/`,
    };
  }

  if (ds === "deals" || ds === "ma_deals") {
    const raw = loadJson("intelligence_ma_deals.json");
    if (!raw) return { ok: false, error: "M&A deals dataset unavailable" };
    const matched = filterItems(raw.items, params);
    return {
      ok: true,
      dataset: "ma_deals",
      updatedAt: raw.updatedAt,
      totalExtracted: raw.totalExtracted,
      disclosedDollarCount: raw.disclosedDollarCount,
      returned: matched.length,
      hubUrl: `${BASE_URL}/intelligence/ma-deals/`,
      csvUrl: `${BASE_URL}/intelligence/ma-deals/data.csv`,
      items: matched,
    };
  }

  if (ds === "enforcement" || ds === "regulatory_enforcement") {
    const raw = loadJson("intelligence_enforcement.json");
    if (!raw) return { ok: false, error: "Enforcement dataset unavailable" };
    const matched = filterItems(raw.items, params);
    return {
      ok: true,
      dataset: "regulatory_enforcement",
      updatedAt: raw.updatedAt,
      totalExtracted: raw.totalExtracted,
      returned: matched.length,
      hubUrl: `${BASE_URL}/intelligence/regulatory-enforcement/`,
      csvUrl: `${BASE_URL}/intelligence/regulatory-enforcement/data.csv`,
      items: matched,
    };
  }

  if (ds === "exec_moves" || ds === "executive_moves") {
    const raw = loadJson("intelligence_exec_moves.json");
    if (!raw) return { ok: false, error: "Executive moves dataset unavailable" };
    const matched = filterItems(raw.items, params);
    return {
      ok: true,
      dataset: "executive_moves",
      updatedAt: raw.updatedAt,
      totalExtracted: raw.totalExtracted,
      returned: matched.length,
      hubUrl: `${BASE_URL}/intelligence/executive-moves/`,
      csvUrl: `${BASE_URL}/intelligence/executive-moves/data.csv`,
      items: matched,
    };
  }

  if (ds === "partnerships") {
    const raw = loadJson("intelligence_partnerships.json");
    if (!raw) return { ok: false, error: "Partnerships dataset unavailable" };
    const matched = filterItems(raw.items, params);
    return {
      ok: true,
      dataset: "partnerships",
      updatedAt: raw.updatedAt,
      totalExtracted: raw.totalExtracted,
      returned: matched.length,
      hubUrl: `${BASE_URL}/intelligence/partnerships/`,
      csvUrl: `${BASE_URL}/intelligence/partnerships/data.csv`,
      items: matched,
    };
  }

  if (ds === "pulse_index" || ds === "industry_pulse_index") {
    const raw = loadJson("ccm_industry_pulse_index.json");
    if (!raw) return { ok: false, error: "Pulse index unavailable" };
    const yr = params.year ? parseInt(params.year, 10) : null;
    const years = yr ? (raw.years || []).filter((y) => y.year === yr) : raw.years || [];
    return {
      ok: true,
      dataset: "ccm_industry_pulse_index",
      name: raw.name,
      updatedAt: raw.updatedAt,
      totalCorpusArticles: raw.totalCorpusArticles,
      hubUrl: `${BASE_URL}/intelligence/industry-pulse-index/`,
      csvUrl: `${BASE_URL}/intelligence/industry-pulse-index/data.csv`,
      years,
    };
  }

  if (ds === "cooccurrence") {
    const raw = loadJson("entity_cooccurrence_graph.json");
    if (!raw) return { ok: false, error: "Co-occurrence graph unavailable" };
    const ent = String(params.entity || params.q || "").trim().toLowerCase().replace(/\s+/g, "-");
    if (!ent) {
      return {
        ok: true,
        dataset: "entity_cooccurrence_graph",
        updatedAt: raw.updatedAt,
        trackedEntities: Object.keys(raw.graph || {}).length,
        usage: `${BASE_URL}/api/v1/cooccurrence/?entity=kalshi`,
        sampleEntities: Object.keys(raw.graph || {}).slice(0, 20),
      };
    }
    const graph = raw.graph || {};
    const exact = graph[ent] || graph[Object.keys(graph).find((k) => k.includes(ent)) || ""];
    if (!exact) {
      return { ok: false, error: `No co-occurrence graph found for entity '${ent}'` };
    }
    return {
      ok: true,
      dataset: "entity_cooccurrence_graph",
      entity: ent,
      updatedAt: raw.updatedAt,
      totalCorpusArticles: raw.totalCorpusArticles,
      coMentionedEntities: exact,
    };
  }

  return { ok: false, error: `Unknown intelligence dataset '${dataset}'` };
}

module.exports = { queryIntelligence };
