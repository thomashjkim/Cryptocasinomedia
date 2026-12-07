(function () {
  if (typeof window === "undefined" || typeof document === "undefined") return;

  var pathname = window.location.pathname || "/";
  if (pathname.indexOf("/admin") === 0 || pathname.indexOf("/amplifier") === 0) {
    return;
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

    var isNarrowMain =
      mainEl.classList.contains("max-w-[900px]") ||
      !!mainEl.querySelector(".max-w-\\[900px\\]");
    var maxWidthPx = isNarrowMain ? "900px" : "1200px";

    if (!document.getElementById("ccm-view-switcher-styles")) {
      var styleEl = document.createElement("style");
      styleEl.id = "ccm-view-switcher-styles";
      styleEl.textContent = [
        "#ccm-view-bar {",
        "  max-width: " + maxWidthPx + ";",
        "  margin: 0 auto;",
        "  padding: 10px 16px 2px;",
        "  display: flex;",
        "  align-items: center;",
        "  justify-content: flex-end;",
        "  gap: 8px;",
        "  box-sizing: border-box;",
        "  width: 100%;",
        "}",
        "@media (min-width: 640px) {",
        "  #ccm-view-bar { padding: 10px 24px 2px; }",
        "}",
        "@media (min-width: 1024px) {",
        "  #ccm-view-bar { padding: 10px 32px 2px; }",
        "}",
        ".ccm-pill-group {",
        "  display: inline-flex;",
        "  align-items: center;",
        "  padding: 2px;",
        "  border-radius: 9999px;",
        "  background: #f1f5f9;",
        "  border: 1px solid #e2e8f0;",
        "  gap: 2px;",
        "  font-family: Inter, system-ui, -apple-system, sans-serif;",
        "}",
        ".ccm-pill-btn {",
        "  appearance: none;",
        "  -webkit-appearance: none;",
        "  border: 1.5px solid transparent;",
        "  background: transparent;",
        "  color: #64748b;",
        "  font-size: 11px;",
        "  font-weight: 500;",
        "  line-height: 1;",
        "  padding: 5px 10px;",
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
        "  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.06);",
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
        "@media (min-width: 640px) {",
        "  #ccm-machine-view { padding: 12px 24px 40px; }",
        "}",
        "@media (min-width: 1024px) {",
        "  #ccm-machine-view { padding: 12px 32px 48px; }",
        "}",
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
    bar.innerHTML =
      '<div class="ccm-pill-group" role="tablist" aria-label="View format">' +
      '<button type="button" id="ccm-btn-human" class="ccm-pill-btn is-active" role="tab" aria-selected="true">Human</button>' +
      '<button type="button" id="ccm-btn-machine" class="ccm-pill-btn" role="tab" aria-selected="false">Machine</button>' +
      "</div>";

    var machineEl = document.createElement("section");
    machineEl.id = "ccm-machine-view";
    machineEl.setAttribute("aria-label", "Machine-readable JSON view");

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
    humanViewBtn.textContent = "Human View";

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

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
