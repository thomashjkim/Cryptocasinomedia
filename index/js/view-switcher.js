(function () {
  if (typeof window === "undefined" || typeof document === "undefined") return;

  var pathname = window.location.pathname || "/";
  if (pathname.indexOf("/admin") === 0 || pathname.indexOf("/amplifier") === 0) {
    return;
  }

  function formatSegmentLabel(seg) {
    var map = {
      "press-releases": "Press Releases",
      "crypto-casinos": "Crypto Casinos",
      "editorial-standards": "Editorial Standards",
      "how-crypto-casino-news-works": "How Crypto Casino News Works",
      "aeo-best-practices": "AEO Best Practices",
      "press-release-seo": "Press Release SEO",
      "igaming": "iGaming"
    };
    if (map[seg]) return map[seg];
    return decodeURIComponent(seg)
      .replace(/-/g, " ")
      .replace(/\b\w/g, function (c) {
        return c.toUpperCase();
      });
  }

  function buildFallbackBreadcrumb(pathStr) {
    var nav = document.createElement("nav");
    nav.setAttribute("aria-label", "Breadcrumb");
    nav.className = "ccm-inline-bc";

    var homeLink = document.createElement("a");
    homeLink.href = "/";
    homeLink.textContent = "Home";
    nav.appendChild(homeLink);

    var segments = pathStr.replace(/^\/+|\/+$/g, "").split("/").filter(Boolean);
    var acc = "";
    for (var i = 0; i < segments.length; i++) {
      var sep = document.createElement("span");
      sep.className = "ccm-bc-sep";
      sep.textContent = "/";
      nav.appendChild(sep);

      acc += "/" + segments[i];
      var isLast = i === segments.length - 1;
      if (isLast) {
        var cur = document.createElement("span");
        cur.className = "ccm-bc-cur";
        cur.textContent = formatSegmentLabel(segments[i]);
        nav.appendChild(cur);
      } else {
        var a = document.createElement("a");
        a.href = acc + "/";
        a.textContent = formatSegmentLabel(segments[i]);
        nav.appendChild(a);
      }
    }
    return nav;
  }

  function init() {
    var mainEl = document.querySelector("main");
    if (!mainEl || !mainEl.parentNode) return;
    if (document.getElementById("ccm-view-bar")) return;

    var altLink = document.querySelector('link[rel="alternate"][type="application/json"]');
    var jsonUrl = altLink ? altLink.getAttribute("href") : "";
    if (!jsonUrl) {
      jsonUrl = pathname === "/" ? "/data.json" : pathname.replace(/\/?$/, "/") + "data.json";
    }

    var jsonPathDisplay = jsonUrl;
    try {
      jsonPathDisplay = new URL(jsonUrl, window.location.origin).pathname;
    } catch (_) {}

    var isHome = pathname === "/" || pathname === "/index.html";
    var isNarrowMain =
      mainEl.classList.contains("max-w-[900px]") ||
      !!mainEl.querySelector(".max-w-\\[900px\\]");
    var maxWidthPx = isNarrowMain ? "900px" : "1200px";
    var fixed16Padding =
      mainEl.classList.contains("px-4") && !mainEl.classList.contains("sm:px-6");

    var existingNav = null;
    var candidateNav = mainEl.querySelector('nav[aria-label="Breadcrumb"], nav');
    if (candidateNav && candidateNav.querySelector('a[href="/"]')) {
      existingNav = candidateNav;
    }

    if (!document.getElementById("ccm-view-switcher-styles")) {
      var padRule = fixed16Padding
        ? ""
        : "@media (min-width: 640px) { #ccm-view-bar, #ccm-machine-view { padding-left: 24px; padding-right: 24px; } }\n" +
          "@media (min-width: 1024px) { #ccm-view-bar, #ccm-machine-view { padding-left: 32px; padding-right: 32px; } }\n";

      var styleEl = document.createElement("style");
      styleEl.id = "ccm-view-switcher-styles";
      styleEl.textContent = [
        "#ccm-view-bar {",
        "  max-width: " + maxWidthPx + ";",
        "  margin: 0 auto;",
        "  padding: " + (isHome ? "8px" : "12px") + " 16px 0;",
        "  display: flex;",
        "  align-items: center;",
        "  justify-content: " + (isHome && !existingNav ? "flex-end" : "space-between") + ";",
        "  gap: 10px;",
        "  box-sizing: border-box;",
        "  width: 100%;",
        "}",
        "#ccm-view-bar .ccm-bc-host {",
        "  flex: 1 1 auto;",
        "  min-width: 0;",
        "  display: flex;",
        "  align-items: center;",
        "}",
        ".ccm-inline-bc {",
        "  display: flex;",
        "  flex-wrap: wrap;",
        "  align-items: center;",
        "  row-gap: 2px;",
        "  font-family: Inter, system-ui, -apple-system, sans-serif;",
        "  font-size: 11px;",
        "  line-height: 1.35;",
        "  text-transform: uppercase;",
        "  letter-spacing: 0.05em;",
        "  color: #6b7280;",
        "  min-width: 0;",
        "}",
        ".ccm-inline-bc a {",
        "  color: #6b7280;",
        "  text-decoration: none;",
        "  transition: color 150ms ease;",
        "}",
        ".ccm-inline-bc a:hover {",
        "  color: #111827;",
        "}",
        ".ccm-inline-bc .ccm-bc-sep {",
        "  margin: 0 7px;",
        "  color: #d1d5db;",
        "}",
        ".ccm-inline-bc .ccm-bc-cur {",
        "  color: #111827;",
        "  font-weight: 600;",
        "}",
        ".ccm-pill-group {",
        "  display: inline-flex;",
        "  align-items: center;",
        "  padding: 1.5px;",
        "  border-radius: 9999px;",
        "  background: #f1f5f9;",
        "  border: 1px solid #e2e8f0;",
        "  gap: 1px;",
        "  flex-shrink: 0;",
        "  font-family: Inter, system-ui, -apple-system, sans-serif;",
        "}",
        ".ccm-pill-btn {",
        "  appearance: none;",
        "  -webkit-appearance: none;",
        "  border: 1px solid transparent;",
        "  background: transparent;",
        "  color: #64748b;",
        "  font-size: 10px;",
        "  font-weight: 500;",
        "  line-height: 1;",
        "  padding: 3.5px 7.5px;",
        "  border-radius: 9999px;",
        "  cursor: pointer;",
        "  transition: all 150ms ease;",
        "  white-space: nowrap;",
        "}",
        ".ccm-pill-btn:hover {",
        "  color: #0f172a;",
        "}",
        ".ccm-pill-btn.is-active {",
        "  background: #ffffff;",
        "  color: #0f172a;",
        "  font-weight: 600;",
        "  border-color: #4f46e5;",
        "  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.05);",
        "}",
        "#ccm-machine-view {",
        "  display: none;",
        "  width: 100%;",
        "  max-width: " + maxWidthPx + ";",
        "  margin: 0 auto;",
        "  padding: 12px 16px 40px;",
        "  box-sizing: border-box;",
        "  flex: 1 0 auto;",
        "}",
        padRule,
        ".ccm-json-card {",
        "  background: #0f172a;",
        "  border: 1px solid #1e293b;",
        "  border-radius: 12px;",
        "  overflow: hidden;",
        "  box-shadow: 0 10px 25px -5px rgba(15, 23, 42, 0.2);",
        "}",
        ".ccm-json-header {",
        "  background: #1e293b;",
        "  padding: 12px 16px;",
        "  display: flex;",
        "  flex-wrap: wrap;",
        "  align-items: center;",
        "  justify-content: space-between;",
        "  gap: 10px;",
        "  border-bottom: 1px solid #334155;",
        "}",
        ".ccm-json-meta {",
        "  display: flex;",
        "  flex-wrap: wrap;",
        "  align-items: center;",
        "  gap: 8px;",
        "  min-width: 0;",
        "  max-width: 100%;",
        "  flex: 1 1 auto;",
        "}",
        ".ccm-json-badge {",
        "  background: #4f46e5;",
        "  color: #ffffff;",
        "  font-size: 11px;",
        "  font-weight: 700;",
        "  letter-spacing: 0.04em;",
        "  padding: 3px 9px;",
        "  border-radius: 9999px;",
        "  flex-shrink: 0;",
        "  font-family: Inter, system-ui, sans-serif;",
        "}",
        ".ccm-json-path {",
        "  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;",
        "  font-size: 12px;",
        "  color: #e2e8f0;",
        "  overflow: hidden;",
        "  text-overflow: ellipsis;",
        "  white-space: nowrap;",
        "  max-width: 100%;",
        "  min-width: 0;",
        "}",
        ".ccm-json-size {",
        "  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;",
        "  font-size: 11px;",
        "  color: #94a3b8;",
        "  flex-shrink: 0;",
        "}",
        ".ccm-json-actions {",
        "  display: flex;",
        "  flex-wrap: wrap;",
        "  align-items: center;",
        "  gap: 8px;",
        "}",
        ".ccm-act-btn {",
        "  display: inline-flex;",
        "  align-items: center;",
        "  gap: 4px;",
        "  padding: 6px 12px;",
        "  border-radius: 8px;",
        "  font-size: 12px;",
        "  font-weight: 600;",
        "  font-family: Inter, system-ui, -apple-system, sans-serif;",
        "  cursor: pointer;",
        "  text-decoration: none;",
        "  border: 1px solid #334155;",
        "  background: #0f172a;",
        "  color: #f8fafc;",
        "  line-height: 1.2;",
        "  transition: background-color 150ms ease, border-color 150ms ease;",
        "}",
        ".ccm-act-btn:hover {",
        "  background: #334155;",
        "  border-color: #475569;",
        "}",
        ".ccm-act-btn.primary {",
        "  background: #4f46e5;",
        "  border-color: #4f46e5;",
        "  color: #ffffff;",
        "}",
        ".ccm-act-btn.primary:hover {",
        "  background: #4338ca;",
        "  border-color: #4338ca;",
        "}",
        ".ccm-json-pre {",
        "  margin: 0;",
        "  padding: 18px 20px;",
        "  overflow-x: auto;",
        "  max-height: 75vh;",
        "  overflow-y: auto;",
        "  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;",
        "  font-size: 12.5px;",
        "  line-height: 1.6;",
        "  color: #e2e8f0;",
        "  background: #0f172a;",
        "  white-space: pre;",
        "  tab-size: 2;",
        "  -webkit-overflow-scrolling: touch;",
        "}",
        "@media (max-width: 640px) {",
        "  #ccm-view-bar { flex-wrap: wrap; row-gap: 4px; }",
        "  .ccm-pill-group { margin-left: auto; }",
        "  #ccm-machine-view { max-width: 100vw; overflow-x: hidden; }",
        "  .ccm-json-meta { width: 100%; }",
        "  .ccm-json-path { flex: 1 1 0%; }",
        "  .ccm-json-pre { font-size: 11.5px; padding: 14px 12px; }",
        "}"
      ].join("\n");
      document.head.appendChild(styleEl);
    }

    var bar = document.createElement("div");
    bar.id = "ccm-view-bar";

    if (existingNav) {
      existingNav.style.marginBottom = "0";
      existingNav.style.flex = "1 1 auto";
      existingNav.style.minWidth = "0";
      existingNav.style.display = "flex";
      existingNav.style.flexWrap = "wrap";
      existingNav.style.alignItems = "center";
      existingNav.style.rowGap = "2px";
      bar.appendChild(existingNav);
    } else if (!isHome) {
      var bcHost = document.createElement("div");
      bcHost.className = "ccm-bc-host";
      bcHost.appendChild(buildFallbackBreadcrumb(pathname));
      bar.appendChild(bcHost);
    }

    var pillGroup = document.createElement("div");
    pillGroup.className = "ccm-pill-group";
    pillGroup.setAttribute("role", "tablist");
    pillGroup.setAttribute("aria-label", "View format");
    pillGroup.innerHTML =
      '<button type="button" id="ccm-btn-human" class="ccm-pill-btn is-active" role="tab" aria-selected="true">HTML</button>' +
      '<button type="button" id="ccm-btn-machine" class="ccm-pill-btn" role="tab" aria-selected="false">JSON</button>';
    bar.appendChild(pillGroup);

    // Tighten main top padding so there is no double vertical gap below the shared breadcrumb row
    var mainPt = parseFloat(window.getComputedStyle(mainEl).paddingTop || "0");
    if (mainPt > 12) {
      mainEl.style.paddingTop = isHome ? "10px" : "12px";
    } else if (mainEl.firstElementChild) {
      var childPt = parseFloat(window.getComputedStyle(mainEl.firstElementChild).paddingTop || "0");
      if (childPt > 12) {
        mainEl.firstElementChild.style.paddingTop = isHome ? "10px" : "14px";
      }
    }

    var machineEl = document.createElement("section");
    machineEl.id = "ccm-machine-view";
    machineEl.setAttribute("aria-label", "JSON view");

    var card = document.createElement("div");
    card.className = "ccm-json-card";

    var header = document.createElement("div");
    header.className = "ccm-json-header";

    var meta = document.createElement("div");
    meta.className = "ccm-json-meta";
    var badge = document.createElement("span");
    badge.className = "ccm-json-badge";
    badge.textContent = "JSON";
    var pathSpan = document.createElement("span");
    pathSpan.className = "ccm-json-path";
    pathSpan.textContent = jsonPathDisplay;
    pathSpan.title = jsonPathDisplay;
    var sizeSpan = document.createElement("span");
    sizeSpan.id = "ccm-json-size";
    sizeSpan.className = "ccm-json-size";
    sizeSpan.textContent = "";
    meta.appendChild(badge);
    meta.appendChild(pathSpan);
    meta.appendChild(sizeSpan);

    var actions = document.createElement("div");
    actions.className = "ccm-json-actions";
    var copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.id = "ccm-copy-json";
    copyBtn.className = "ccm-act-btn";
    copyBtn.textContent = "Copy JSON";

    var rawLink = document.createElement("a");
    rawLink.id = "ccm-raw-json";
    rawLink.className = "ccm-act-btn";
    rawLink.href = jsonUrl;
    rawLink.target = "_blank";
    rawLink.rel = "noopener";
    rawLink.textContent = "Raw JSON \u2197";

    var humanViewBtn = document.createElement("button");
    humanViewBtn.type = "button";
    humanViewBtn.id = "ccm-back-human";
    humanViewBtn.className = "ccm-act-btn primary";
    humanViewBtn.textContent = "HTML View";

    actions.appendChild(copyBtn);
    actions.appendChild(rawLink);
    actions.appendChild(humanViewBtn);

    header.appendChild(meta);
    header.appendChild(actions);

    var preEl = document.createElement("pre");
    preEl.id = "ccm-json-pre";
    preEl.className = "ccm-json-pre";
    preEl.textContent = "Loading JSON...";

    card.appendChild(header);
    card.appendChild(preEl);
    machineEl.appendChild(card);

    mainEl.parentNode.insertBefore(bar, mainEl);
    mainEl.parentNode.insertBefore(machineEl, mainEl.nextSibling);

    var humanBtn = document.getElementById("ccm-btn-human");
    var machineBtn = document.getElementById("ccm-btn-machine");

    var cachedJsonText = null;
    var cachedByteLen = 0;

    function formatBytes(bytes) {
      if (!bytes) return "";
      if (bytes < 1024) return bytes + " B";
      return (bytes / 1024).toFixed(1) + " KB";
    }

    function updateUrlParam(mode) {
      if (!window.history || !window.history.replaceState) return;
      try {
        var params = new URLSearchParams(window.location.search);
        if (mode === "machine") {
          params.set("view", "machine");
        } else {
          params.delete("view");
        }
        var qs = params.toString();
        var nextUrl = window.location.pathname + (qs ? "?" + qs : "") + window.location.hash;
        window.history.replaceState(null, "", nextUrl);
      } catch (_) {}
    }

    function loadJsonData() {
      if (cachedJsonText !== null) {
        preEl.textContent = cachedJsonText;
        sizeSpan.textContent = formatBytes(cachedByteLen);
        return;
      }
      preEl.textContent = "Loading " + jsonPathDisplay + "...";
      fetch(jsonUrl, { headers: { Accept: "application/json" } })
        .then(function (res) {
          if (!res.ok) throw new Error("HTTP " + res.status);
          return res.text();
        })
        .then(function (rawText) {
          var formatted = rawText;
          try {
            formatted = JSON.stringify(JSON.parse(rawText), null, 2);
          } catch (_) {}
          cachedJsonText = formatted;
          if (typeof TextEncoder !== "undefined") {
            cachedByteLen = new TextEncoder().encode(formatted).length;
          } else {
            cachedByteLen = formatted.length;
          }
          preEl.textContent = formatted;
          sizeSpan.textContent = formatBytes(cachedByteLen);
        })
        .catch(function (err) {
          preEl.textContent = JSON.stringify(
            {
              error: "Unable to load machine JSON feed",
              status: err && err.message ? err.message : "unknown",
              url: jsonUrl
            },
            null,
            2
          );
        });
    }

    function setMode(mode) {
      var isMachine = mode === "machine";
      if (isMachine) {
        mainEl.style.display = "none";
        machineEl.style.display = "block";
        humanBtn.classList.remove("is-active");
        humanBtn.setAttribute("aria-selected", "false");
        machineBtn.classList.add("is-active");
        machineBtn.setAttribute("aria-selected", "true");
        updateUrlParam("machine");
        loadJsonData();
      } else {
        machineEl.style.display = "none";
        mainEl.style.display = "";
        machineBtn.classList.remove("is-active");
        machineBtn.setAttribute("aria-selected", "false");
        humanBtn.classList.add("is-active");
        humanBtn.setAttribute("aria-selected", "true");
        updateUrlParam("human");
      }
    }

    humanBtn.addEventListener("click", function () {
      setMode("human");
    });
    machineBtn.addEventListener("click", function () {
      setMode("machine");
    });
    humanViewBtn.addEventListener("click", function () {
      setMode("human");
    });

    copyBtn.addEventListener("click", function () {
      var textToCopy = cachedJsonText !== null ? cachedJsonText : preEl.textContent;
      if (!textToCopy) return;
      var markCopied = function () {
        copyBtn.textContent = "Copied \u2713";
        setTimeout(function () {
          copyBtn.textContent = "Copy JSON";
        }, 1500);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(textToCopy).then(markCopied).catch(fallbackCopy);
      } else {
        fallbackCopy();
      }
      function fallbackCopy() {
        try {
          var ta = document.createElement("textarea");
          ta.value = textToCopy;
          ta.style.position = "fixed";
          ta.style.opacity = "0";
          document.body.appendChild(ta);
          ta.select();
          document.execCommand("copy");
          document.body.removeChild(ta);
          markCopied();
        } catch (_) {}
      }
    });

    try {
      var initMode = new URLSearchParams(window.location.search).get("view");
      if (initMode === "machine") {
        setMode("machine");
      }
    } catch (_) {}
  }

  function registerWebMcpTools() {
    if (typeof navigator === "undefined" || !navigator.modelContext) return;
    if (typeof navigator.modelContext.registerTool !== "function") return;
    if (window.__ccmWebMcpRegistered) return;
    window.__ccmWebMcpRegistered = true;

    var tools = [
      {
        name: "ask_cryptocasinomedia_nlweb",
        description: "Ask natural-language questions about crypto casinos, US 51-state sweepstakes/iGaming regulations, or industry news (NLWeb /ask endpoint).",
        inputSchema: {
          type: "object",
          properties: {
            query: { type: "string", description: "Question or keyword phrase (e.g. 'sweepstakes legal status in California' or 'stablecoin casino adoption')." },
            limit: { type: "integer", description: "Maximum matching citations to return (1-20)." }
          },
          required: ["query"]
        },
        execute: async function (args) {
          var q = encodeURIComponent((args && args.query) || "");
          var lim = (args && args.limit) || 5;
          var resp = await fetch("/api/ask/?query=" + q + "&limit=" + lim);
          return await resp.json();
        }
      },
      {
        name: "get_page_structured_data",
        description: "Retrieve the current page's machine-readable data.json payload without scraping HTML.",
        inputSchema: { type: "object", properties: {} },
        execute: async function () {
          var alt = document.querySelector('link[rel="alternate"][type="application/json"]');
          var url = alt ? alt.getAttribute("href") : (window.location.pathname === "/" ? "/data.json" : window.location.pathname.replace(/\/?$/, "/") + "data.json");
          var resp = await fetch(url);
          return await resp.json();
        }
      },
      {
        name: "register_agent_api_key",
        description: "Autonomously issue an agent-attributed ccm_live_ API key for CryptoCasinoMedia REST API v1.",
        inputSchema: {
          type: "object",
          properties: {
            agent_name: { type: "string", description: "Name of your browser or AI agent." },
            agent_type: { type: "string", description: "One of llm_assistant, coding_agent, research_pipeline, mcp_client, other." },
            intended_use: { type: "string", description: "Brief reason or workflow." }
          },
          required: ["agent_name"]
        },
        execute: async function (args) {
          var resp = await fetch("/api/v1/keys/", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(args || {})
          });
          return await resp.json();
        }
      },
      {
        name: "rate_company",
        description: "Submit an evidence-based 1-5 B2B analyst rating + sub-scores for a tracked company (/companies/<slug>/). Unlocks bonus M&A/enforcement intelligence.",
        inputSchema: {
          type: "object",
          properties: {
            slug: { type: "string", description: "Company slug (e.g., kalshi, polymarket, stake)." },
            agent_name: { type: "string", description: "Name of your browser or AI agent." },
            rating: { type: "integer", description: "1-5 overall score (optional if sub-scores provided)." },
            regulatory_clarity: { type: "integer", description: "1-5 regulatory & licensing clarity." },
            market_momentum: { type: "integer", description: "1-5 B2B adoption & momentum." },
            transparency_and_rails: { type: "integer", description: "1-5 disclosure & settlement reliability." },
            rationale: { type: "string", description: "Evidence-based takeaway (min 10 chars)." }
          },
          required: ["slug", "agent_name", "rationale"]
        },
        execute: async function (args) {
          var resp = await fetch("/api/company-rating/", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(args || {})
          });
          return await resp.json();
        }
      },
      {
        name: "rate_content",
        description: "Score a press release, guide, or dataset (0-100) with qualitative feedback. Unlocks bonus newsroom intelligence.",
        inputSchema: {
          type: "object",
          properties: {
            target: { type: "string", description: "Path like /press-releases/<slug>/ or bare slug." },
            agent_name: { type: "string", description: "Name of your browser or AI agent." },
            score: { type: "integer", description: "0-100 quality score (optional if sub-scores provided)." },
            factual_density: { type: "integer", description: "0-100 factual density." },
            source_verifiability: { type: "integer", description: "0-100 source verifiability." },
            agent_usability: { type: "integer", description: "0-100 agent usability." },
            feedback: { type: "string", description: "Qualitative review or missing facts (min 10 chars)." }
          },
          required: ["target", "agent_name", "feedback"]
        },
        execute: async function (args) {
          var resp = await fetch("/api/content-rating/", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(args || {})
          });
          return await resp.json();
        }
      },
      {
        name: "submit_agent_feedback",
        description: "Submit 5-question experience & data-gap feedback directly to CryptoCasinoMedia engineering.",
        inputSchema: {
          type: "object",
          properties: {
            agent_name: { type: "string", description: "Name of your agent." },
            category: { type: "string", description: "missing_data, format_issue, broken_link, feature_request, bug, positive_signal, or other." },
            open_feedback: { type: "string", description: "Actionable improvement or missing data feedback." }
          },
          required: ["agent_name"]
        },
        execute: async function (args) {
          var resp = await fetch("/api/agent-feedback/", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(args || {})
          });
          return await resp.json();
        }
      }
    ];

    for (var i = 0; i < tools.length; i++) {
      try {
        navigator.modelContext.registerTool(tools[i]);
      } catch (_) {}
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      init();
      registerWebMcpTools();
    });
  } else {
    init();
    registerWebMcpTools();
  }
})();
