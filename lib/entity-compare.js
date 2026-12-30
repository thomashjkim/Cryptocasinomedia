"use strict";

const fs = require("fs");
const path = require("path");

const BASE_URL = "https://cryptocasinomedia.com";
let cachedIndex = null;
let cachedKG = null;

function loadCompanyIndex() {
  if (cachedIndex) return cachedIndex;
  try {
    const p = path.join(process.cwd(), "data", "company_entities_index.json");
    cachedIndex = JSON.parse(fs.readFileSync(p, "utf8"));
  } catch {
    cachedIndex = { totalCorpusArticles: 45016, totalTrackedEntities: 0, entities: [] };
  }
  return cachedIndex;
}

function loadKnowledgeGraph() {
  if (cachedKG) return cachedKG;
  try {
    const p = path.join(process.cwd(), "index", "data", "knowledge-graph.json");
    cachedKG = JSON.parse(fs.readFileSync(p, "utf8"));
  } catch {
    cachedKG = { entities: [], datasets: [], guides: [], usStates: [] };
  }
  return cachedKG;
}

function resolveEntitySlug(query) {
  const q = String(query || "").trim().toLowerCase();
  if (!q) return null;
  const idx = loadCompanyIndex();
  const entities = idx.entities || [];
  const exact = entities.find((e) => e.slug === q || e.name.toLowerCase() === q);
  if (exact) return exact.slug;
  const normalized = q.replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
  const byNorm = entities.find((e) => e.slug === normalized);
  if (byNorm) return byNorm.slug;
  const partial = entities.find(
    (e) =>
      e.slug.includes(normalized) ||
      e.name.toLowerCase().includes(q) ||
      (e.pattern && new RegExp(e.pattern, "i").test(q))
  );
  return partial ? partial.slug : null;
}

function readEntityDossier(slug) {
  const safe = String(slug || "").replace(/[^a-z0-9-]/g, "");
  if (!safe) return null;
  const p = path.join(process.cwd(), "index", "companies", safe, "data.json");
  if (!fs.existsSync(p)) return null;
  try {
    return JSON.parse(fs.readFileSync(p, "utf8"));
  } catch {
    return null;
  }
}

function compareEntities(entityAQuery, entityBQuery) {
  const slugA = resolveEntitySlug(entityAQuery);
  const slugB = resolveEntitySlug(entityBQuery);
  if (!slugA || !slugB) {
    const idx = loadCompanyIndex();
    return {
      ok: false,
      error: `Could not resolve entity: ${!slugA ? entityAQuery : ""}${!slugA && !slugB ? " and " : ""}${!slugB ? entityBQuery : ""}`,
      availableEntitiesSample: (idx.entities || []).slice(0, 20).map((e) => e.slug),
      directoryUrl: `${BASE_URL}/companies/`,
    };
  }
  const dA = readEntityDossier(slugA);
  const dB = readEntityDossier(slugB);
  if (!dA || !dB) {
    return { ok: false, error: "Entity dossier file not found on disk." };
  }

  const cA = dA.mentionCount || 0;
  const cB = dB.mentionCount || 0;
  const totalCorpus = dA.totalCorpusArticles || dB.totalCorpusArticles || 45016;
  const shareA = dA.corpusSharePct || 0;
  const shareB = dB.corpusSharePct || 0;
  const vertA = dA.primaryCategory || "general";
  const vertB = dB.primaryCategory || "general";
  const leader = cA >= cB ? dA.entity.name : dB.entity.name;
  const ratio = cA > 0 && cB > 0 ? Number((Math.max(cA, cB) / Math.min(cA, cB)).toFixed(2)) : null;

  const sortRecentQuarters = (arr) =>
    [...(Array.isArray(arr) ? arr : [])]
      .sort((a, b) => String(b.quarter || "").localeCompare(String(a.quarter || "")))
      .slice(0, 4);

  const summary =
    `${dA.entity.name} (${dA.entity.role}) has ${cA.toLocaleString()} indexed mentions (${shareA}% of ${totalCorpus.toLocaleString()} articles, primary vertical: ${vertA}) vs. ` +
    `${dB.entity.name} (${dB.entity.role}) with ${cB.toLocaleString()} mentions (${shareB}%, primary vertical: ${vertB}). ` +
    `${leader} leads in CryptoCasinoMedia B2B coverage${ratio ? ` by ${ratio}x` : ""}.`;

  return {
    ok: true,
    comparisonSummary: summary,
    corpusTotalArticles: totalCorpus,
    methodologyNote:
      "mentionCount/mentions measure unique articles matching the entity in title+excerpt (identical to get_company_intelligence). quarterlyVelocity lists the 4 most recent quarters sorted newest-first.",
    entities: [
      {
        slug: dA.entity.slug,
        name: dA.entity.name,
        role: dA.entity.role,
        officialUrl: dA.entity.officialUrl,
        sameAs: dA.entity.sameAs || [],
        hubUrl: dA.url,
        jsonUrl: dA.jsonUrl,
        mentions: cA,
        mentionCount: cA,
        corpusSharePct: shareA,
        primaryVertical: vertA,
        latestCoverageDate: (dA.dateRange && dA.dateRange.latest) || null,
        categoryBreakdown: (dA.categoryBreakdown || []).slice(0, 5),
        quarterlyVelocity: sortRecentQuarters(dA.quarterlyVelocity),
        recentHeadlines: (dA.recentArticles || []).slice(0, 5).map((r) => ({
          title: r.title,
          publishedAt: r.publishedAt,
          url: r.url,
          jsonUrl: r.jsonUrl,
        })),
      },
      {
        slug: dB.entity.slug,
        name: dB.entity.name,
        role: dB.entity.role,
        officialUrl: dB.entity.officialUrl,
        sameAs: dB.entity.sameAs || [],
        hubUrl: dB.url,
        jsonUrl: dB.jsonUrl,
        mentions: cB,
        mentionCount: cB,
        corpusSharePct: shareB,
        primaryVertical: vertB,
        latestCoverageDate: (dB.dateRange && dB.dateRange.latest) || null,
        categoryBreakdown: (dB.categoryBreakdown || []).slice(0, 5),
        quarterlyVelocity: sortRecentQuarters(dB.quarterlyVelocity),
        recentHeadlines: (dB.recentArticles || []).slice(0, 5).map((r) => ({
          title: r.title,
          publishedAt: r.publishedAt,
          url: r.url,
          jsonUrl: r.jsonUrl,
        })),
      },
    ],
    coverageLeader: leader,
    coverageRatio: ratio,
  };
}

function searchKnowledgeGraph(query) {
  const q = String(query || "").trim().toLowerCase();
  const kg = loadKnowledgeGraph();
  const tokens = q.split(/[^a-z0-9]+/).filter((t) => t.length >= 2 && !["vs", "and", "the", "for", "how", "what", "are", "is", "in", "of", "to"].includes(t));

  // Detect A vs B comparison pattern
  let comparison = null;
  const vsMatch = q.match(/^(.+?)\s+(?:vs\.?|versus|compared\s+to|or)\s+(.+?)(?:\?|$)/i);
  if (vsMatch) {
    const cmp = compareEntities(vsMatch[1].trim(), vsMatch[2].trim());
    if (cmp.ok) comparison = cmp;
  }

  const matchedEntities = [];
  for (const e of kg.entities || []) {
    const hay = `${e.slug} ${e.name} ${e.role}`.toLowerCase();
    if (q.includes(e.name.toLowerCase()) || q.includes(e.slug) || tokens.some((t) => t.length >= 3 && hay.includes(t))) {
      matchedEntities.push(e);
    }
  }
  matchedEntities.sort((a, b) => (b.mentionCount || 0) - (a.mentionCount || 0));

  const matchedDatasets = (kg.datasets || []).filter((d) => {
    const hay = `${d.slug} ${d.title}`.toLowerCase();
    return tokens.some((t) => hay.includes(t));
  });

  const matchedGuides = (kg.guides || []).filter((g) => {
    const hay = `${g.slug} ${g.title} ${g.description}`.toLowerCase();
    return tokens.filter((t) => hay.includes(t)).length >= Math.min(2, Math.max(1, tokens.length));
  });

  return {
    comparison,
    matchedEntities: matchedEntities.slice(0, 5),
    matchedDatasets: matchedDatasets.slice(0, 4),
    matchedGuides: matchedGuides.slice(0, 4),
  };
}

module.exports = {
  loadCompanyIndex,
  loadKnowledgeGraph,
  resolveEntitySlug,
  compareEntities,
  searchKnowledgeGraph,
};
