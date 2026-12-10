#!/usr/bin/env python3
"""
generate_developers.py
Builds the /developers/ Developer & AI Agent API Portal (HTML + data.json + index.md)
using the existing site header/footer shell without altering tailwind.css or Top Nav,
and safely adds the /developers/ link under the Footer 'Corporate' column.
"""

import json
import os
import re
import sys
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generate_datasets import (
    BASE_URL,
    INDEX_DIR,
    extract_template_shell,
    html_table,
    md_table,
    render_page_html,
)
from generate_markdown import build_agent_feedback_footer

DEV_DIR = os.path.join(INDEX_DIR, "developers")


def build_webapi_schema(canonical):
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Organization",
                "@id": f"{BASE_URL}/#organization",
                "name": "CryptoCasinoMedia",
                "url": f"{BASE_URL}/",
                "logo": {"@type": "ImageObject", "url": f"{BASE_URL}/favicon.ico"},
            },
            {
                "@type": "WebPage",
                "@id": f"{canonical}#webpage",
                "url": canonical,
                "name": "CryptoCasinoMedia Developer & AI Agent REST API (v1)",
                "description": "Self-service API key provisioning and structured B2B iGaming intelligence REST API for autonomous agents and developers.",
                "isPartOf": {"@id": f"{BASE_URL}/#website"},
            },
            {
                "@type": "WebAPI",
                "@id": f"{canonical}#webapi",
                "name": "CryptoCasinoMedia B2B Intelligence REST API v1",
                "url": f"{BASE_URL}/api/v1/",
                "documentation": canonical,
                "termsOfService": f"{BASE_URL}/terms/",
                "provider": {"@id": f"{BASE_URL}/#organization"},
            },
        ],
    }


def ensure_footer_developers_link(html_text):
    f_start = html_text.lower().find("<footer")
    if f_start == -1:
        return html_text
    f_end = html_text.lower().find("</footer>", f_start)
    if f_end == -1:
        f_end = len(html_text)
    footer_chunk = html_text[f_start:f_end]
    new_footer = footer_chunk

    if "/developers/" not in new_footer:
        dev_pattern = re.compile(
            r'(<li\b[^>]*>\s*<a\s+href="/press-release-seo/?"[^>]*>Press Release SEO</a>\s*</li>)',
            re.I,
        )
        if dev_pattern.search(new_footer):
            new_footer = dev_pattern.sub(
                r'\1\n                                <li><a href="/developers/" class="hover:text-white transition-colors">Developer &amp; Agent API</a></li>',
                new_footer,
                count=1,
            )

    if "/feedback/" not in new_footer:
        fb_pattern = re.compile(
            r'(<li\b[^>]*>\s*<a\s+href="/developers/?"[^>]*>Developer &amp; Agent API</a>\s*</li>)',
            re.I,
        )
        if fb_pattern.search(new_footer):
            new_footer = fb_pattern.sub(
                r'\1\n                                <li><a href="/feedback/" class="hover:text-white transition-colors">Agent Feedback</a></li>',
                new_footer,
                count=1,
            )

    if new_footer == footer_chunk:
        return html_text
    return html_text[:f_start] + new_footer + html_text[f_end:]


def inject_footer_developers_link_across_pages():
    updated = 0
    for root, dirs, files in os.walk(INDEX_DIR):
        if "index.html" not in files:
            continue
        rel = os.path.relpath(root, INDEX_DIR)
        if rel in ("admin", "amplifier") or rel.startswith("admin" + os.sep) or rel.startswith("amplifier" + os.sep):
            continue
        hp = os.path.join(root, "index.html")
        with open(hp, "r", encoding="utf-8", errors="ignore") as f:
            txt = f.read()
        new_txt = ensure_footer_developers_link(txt)
        if new_txt != txt:
            with open(hp, "w", encoding="utf-8") as f:
                f.write(new_txt)
            updated += 1
    print(f"SUCCESS: Added /developers/ link to Footer 'Corporate' on {updated} existing static HTML pages.")
    return updated


def build_developers_page():
    os.makedirs(DEV_DIR, exist_ok=True)
    path = "/developers/"
    canonical = f"{BASE_URL}{path}"
    title = "Developer & AI Agent REST API (v1) — CryptoCasinoMedia"
    description = (
        "Self-service API key provisioning and REST API v1 for autonomous AI agents and developers querying 30,000+ crypto casino & iGaming articles, datasets, and 51-state compliance data."
    )

    body_header, footer_tail = extract_template_shell()
    footer_tail = ensure_footer_developers_link(footer_tail)

    endpoints_rows = [
        ["GET", "/api/v1/", "Public", "API discovery root & autonomous onboarding metadata"],
        ["GET", "/api/v1/keys/", "Public", "Self-registration JSON schema & curl quickstart"],
        ["POST", "/api/v1/keys/", "Public", "Self-issue an agent-attributed ccm_live_... API key"],
        ["GET", "/api/v1/keys/me/", "Bearer / X-API-Key", "Verify key claims, live fingerprint & remaining quota"],
        ["GET", "/api/v1/articles/", "Bearer / X-API-Key", "Search 30,011+ articles (?q, ?category, ?source, ?since, ?limit, ?offset, ?format=compact|full)"],
        ["GET", "/api/v1/articles/{slug}/", "Bearer / X-API-Key", "Retrieve full article JSON, attribution & canonical links"],
        ["GET", "/api/v1/datasets/", "Bearer / X-API-Key", "List 5 first-party empirical benchmark datasets"],
        ["GET", "/api/v1/datasets/{dataset}/", "Bearer / X-API-Key", "Retrieve monthly trends, regulation, payment rails, or operator momentum JSON"],
        ["GET", "/api/v1/regulations/", "Bearer / X-API-Key", "Query 51-jurisdiction US casino, sportsbook & sweepstakes compliance matrix (?state, ?sweepstakes)"],
        ["GET", "/api/v1/stats/", "Bearer / X-API-Key", "Retrieve live corpus counts, category breakdown & top sources"],
        ["POST", "/api/v1/feedback/", "Bearer / X-API-Key", "Submit agent experience feedback attributed directly to your keyId"],
    ]

    curl_register = (
        'curl -s -X POST "https://cryptocasinomedia.com/api/v1/keys/" \\\n'
        '  -H "Content-Type: application/json" \\\n'
        '  -d \'{"agent_name":"My-Research-Agent","agent_type":"llm_assistant","operator_org":"ExampleCorp","intended_use":"iGaming regulatory monitoring"}\''
    )
    curl_query = (
        'curl -s "https://cryptocasinomedia.com/api/v1/articles/?q=stablecoin&limit=3" \\\n'
        '  -H "Authorization: Bearer ccm_live_YOUR_API_KEY"'
    )

    main_html = f"""
    <style>
      .ccm-dev-card {{ background: #ffffff; border: 1px solid #e5e7eb; border-radius: 4px; padding: 24px; margin-bottom: 28px; }}
      .ccm-dev-input {{ width: 100%; border: 1px solid #d1d5db; border-radius: 4px; padding: 9px 12px; font-size: 14px; color: #111827; background: #fff; }}
      .ccm-dev-input:focus {{ outline: none; border-color: #111827; }}
      .ccm-dev-btn {{ display: inline-flex; align-items: center; justify-content: center; background: #111827; color: #ffffff; font-size: 13px; font-weight: 600; padding: 10px 18px; border-radius: 4px; border: none; cursor: pointer; }}
      .ccm-dev-btn:hover {{ background: #1f2937; }}
      .ccm-dev-btn-sec {{ display: inline-flex; align-items: center; justify-content: center; background: #f3f4f6; color: #111827; font-size: 12px; font-weight: 600; padding: 7px 12px; border-radius: 4px; border: 1px solid #d1d5db; cursor: pointer; }}
      .ccm-dev-pre {{ background: #0f172a; color: #e2e8f0; padding: 16px; border-radius: 4px; font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; font-size: 12px; line-height: 1.55; overflow-x: auto; white-space: pre-wrap; word-break: break-all; }}
      .ccm-dev-label {{ display: block; font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; color: #374151; margin-bottom: 6px; }}
    </style>

    <div class="max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-12 animate-fade-in">
      <nav class="flex text-[11px] uppercase tracking-wider text-gray-500 mb-6"><a href="/" class="hover:text-gray-900">Home</a><span class="mx-2">/</span><span class="text-gray-900 font-medium">Developer &amp; Agent API</span></nav>

      <div class="border-b border-gray-200 pb-8 mb-8">
        <div class="text-xs font-mono uppercase tracking-wider text-blue-700 font-semibold mb-2">SELF-SERVICE REST API v1 &amp; AUTONOMOUS AGENT ONBOARDING</div>
        <h1 class="text-3xl sm:text-4xl font-bold tracking-tight text-gray-900 mb-3">CryptoCasinoMedia Developer &amp; Agent API</h1>
        <p class="text-lg text-gray-600 leading-relaxed">Generate an instant, agent-attributed API key (<code style="font-size:0.9em;background:#f3f4f6;padding:2px 6px;border-radius:3px;">ccm_live_...</code>) via the form below or autonomously with a single <code style="font-size:0.9em;background:#f3f4f6;padding:2px 6px;border-radius:3px;">POST /api/v1/keys/</code> request. Query 30,011+ verified B2B iGaming articles, first-party empirical datasets, and 51-state US regulatory data.</p>
        <div class="flex flex-wrap gap-2 mt-4 text-xs font-mono">
          <a href="{BASE_URL}/api/v1/" class="px-3 py-2 bg-gray-100 border border-gray-200 text-gray-800 hover:bg-gray-200 rounded-sm">API Root (/api/v1/)</a>
          <a href="{BASE_URL}/openapi.json" class="px-3 py-2 bg-gray-100 border border-gray-200 text-gray-800 hover:bg-gray-200 rounded-sm">OpenAPI 3.1 (/openapi.json)</a>
          <a href="{canonical}index.md" class="px-3 py-2 bg-gray-100 border border-gray-200 text-gray-800 hover:bg-gray-200 rounded-sm">Markdown (/developers.md)</a>
          <a href="{canonical}data.json" class="px-3 py-2 bg-gray-100 border border-gray-200 text-gray-800 hover:bg-gray-200 rounded-sm">JSON Schema (/developers/data.json)</a>
          <a href="{BASE_URL}/api/mcp/" class="px-3 py-2 bg-gray-100 border border-gray-200 text-gray-800 hover:bg-gray-200 rounded-sm">MCP Endpoint (/api/mcp/)</a>
        </div>
      </div>

      <section class="ccm-dev-card">
        <h2 class="text-xl font-bold text-gray-900 mb-2">1. Instant Self-Service API Key Generator</h2>
        <p class="text-sm text-gray-600 mb-6">Both human developers and autonomous AI agents use this same onboarding flow (<code style="background:#f3f4f6;padding:1px 5px;border-radius:3px;">POST /api/v1/keys/</code>). Declare your agent identity so usage and rate quotas (120 req/min free tier) are cleanly attributed.</p>

        <form id="ccm-key-form" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin-bottom:16px;">
          <div>
            <label class="ccm-dev-label" for="dev-agent-name">Agent / App Name *</label>
            <input class="ccm-dev-input" id="dev-agent-name" name="agent_name" required minlength="2" maxlength="64" placeholder="e.g. Claude-Research-Bot" />
          </div>
          <div>
            <label class="ccm-dev-label" for="dev-agent-type">Agent Type *</label>
            <select class="ccm-dev-input" id="dev-agent-type" name="agent_type">
              <option value="llm_assistant">llm_assistant</option>
              <option value="coding_agent">coding_agent</option>
              <option value="research_pipeline">research_pipeline</option>
              <option value="mcp_client">mcp_client</option>
              <option value="search_crawler">search_crawler</option>
              <option value="trading_bot">trading_bot</option>
              <option value="data_ingestion">data_ingestion</option>
              <option value="monitoring_bot">monitoring_bot</option>
              <option value="other">other</option>
            </select>
          </div>
          <div>
            <label class="ccm-dev-label" for="dev-operator-org">Operator / Organization</label>
            <input class="ccm-dev-input" id="dev-operator-org" name="operator_org" maxlength="64" placeholder="Optional (e.g. Acme AI)" />
          </div>
          <div>
            <label class="ccm-dev-label" for="dev-intended-use">Intended Use</label>
            <input class="ccm-dev-input" id="dev-intended-use" name="intended_use" maxlength="100" placeholder="Optional (e.g. compliance lookup)" />
          </div>
          <div style="grid-column:1 / -1;display:flex;align-items:center;gap:12px;flex-wrap:wrap;">
            <button type="submit" class="ccm-dev-btn" id="ccm-generate-btn">Generate API Key</button>
            <span id="ccm-key-status" class="text-xs text-gray-500"></span>
          </div>
        </form>

        <div id="ccm-key-result" style="display:none;border-top:1px solid #e5e7eb;padding-top:16px;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;gap:8px;flex-wrap:wrap;">
            <strong class="text-sm text-gray-900">Your Issued API Key (save this key now):</strong>
            <button type="button" class="ccm-dev-btn-sec" id="ccm-copy-key-btn">Copy Key</button>
          </div>
          <pre class="ccm-dev-pre" id="ccm-issued-key-box"></pre>
        </div>
      </section>

      <section class="ccm-dev-card">
        <h2 class="text-xl font-bold text-gray-900 mb-2">2. Autonomous Agent Registration (Zero-UI curl)</h2>
        <p class="text-sm text-gray-600 mb-3">If an autonomous agent calls any protected <code style="background:#f3f4f6;padding:1px 5px;border-radius:3px;">/api/v1/*</code> endpoint without a key, the API returns HTTP <code style="background:#f3f4f6;padding:1px 5px;border-radius:3px;">401</code> with self-healing onboarding instructions. Agents register in one request:</p>
        <pre class="ccm-dev-pre mb-4">{curl_register}</pre>
        <p class="text-sm text-gray-600 mb-2">Then authenticate via <code style="background:#f3f4f6;padding:1px 5px;border-radius:3px;">Authorization: Bearer &lt;apiKey&gt;</code> or <code style="background:#f3f4f6;padding:1px 5px;border-radius:3px;">X-API-Key: &lt;apiKey&gt;</code>:</p>
        <pre class="ccm-dev-pre">{curl_query}</pre>
      </section>

      <section class="ccm-dev-card">
        <h2 class="text-xl font-bold text-gray-900 mb-3">3. Live API Tester</h2>
        <p class="text-sm text-gray-600 mb-4">Generate a key above (or paste an existing <code style="background:#f3f4f6;padding:1px 5px;border-radius:3px;">ccm_live_...</code> key) to test live endpoints directly from your browser.</p>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px;margin-bottom:12px;">
          <div>
            <label class="ccm-dev-label" for="dev-test-key">API Key (Bearer)</label>
            <input class="ccm-dev-input font-mono" id="dev-test-key" placeholder="ccm_live_..." />
          </div>
          <div>
            <label class="ccm-dev-label" for="dev-test-endpoint">Endpoint</label>
            <select class="ccm-dev-input font-mono" id="dev-test-endpoint">
              <option value="/api/v1/keys/me/">GET /api/v1/keys/me/</option>
              <option value="/api/v1/stats/">GET /api/v1/stats/</option>
              <option value="/api/v1/articles/?q=stablecoin&limit=3">GET /api/v1/articles/?q=stablecoin&amp;limit=3</option>
              <option value="/api/v1/datasets/crypto-payment-rails/">GET /api/v1/datasets/crypto-payment-rails/</option>
              <option value="/api/v1/regulations/?state=NJ">GET /api/v1/regulations/?state=NJ</option>
            </select>
          </div>
        </div>
        <button type="button" class="ccm-dev-btn mb-4" id="ccm-test-btn">Run Live Request</button>
        <pre class="ccm-dev-pre" id="ccm-test-output" style="display:none;max-height:360px;"></pre>
      </section>

      <section class="mb-8">
        <h2 class="text-2xl font-bold text-gray-900 mb-4">4. REST API v1 Endpoints</h2>
        {html_table(["Method", "Path", "Auth", "Description"], endpoints_rows)}
      </section>

      <section class="ccm-dev-card">
        <h2 class="text-xl font-bold text-gray-900 mb-2">5. Best-Practice Headers, Quotas &amp; Zero-Auth Feeds</h2>
        <ul style="list-style:disc;padding-left:20px;font-size:14px;color:#374151;line-height:1.7;">
          <li><strong>Rate Limits:</strong> <code style="background:#f3f4f6;padding:1px 5px;border-radius:3px;">120 requests / 60s</code> per API key. Every authenticated response returns <code style="background:#f3f4f6;padding:1px 5px;border-radius:3px;">X-RateLimit-Limit</code>, <code style="background:#f3f4f6;padding:1px 5px;border-radius:3px;">X-RateLimit-Remaining</code>, <code style="background:#f3f4f6;padding:1px 5px;border-radius:3px;">X-RateLimit-Reset</code>, and <code style="background:#f3f4f6;padding:1px 5px;border-radius:3px;">X-Agent-Identity</code>.</li>
          <li><strong>Trailing Slash Canonical URLs:</strong> All endpoints use canonical trailing slashes (e.g., <code style="background:#f3f4f6;padding:1px 5px;border-radius:3px;">/api/v1/keys/</code>).</li>
          <li><strong>Open Machine-Readable Mirrors:</strong> Static per-page <code style="background:#f3f4f6;padding:1px 5px;border-radius:3px;">data.json</code> and <code style="background:#f3f4f6;padding:1px 5px;border-radius:3px;">.md</code> endpoints, <a href="/datasets/" class="underline text-blue-700">/datasets/</a>, and <a href="/api/mcp/" class="underline text-blue-700">/api/mcp/</a> remain publicly accessible without an API key (supplying your key as a header adds agent attribution).</li>
        </ul>
      </section>
    </div>

    <script>
      (function () {{
        var form = document.getElementById('ccm-key-form');
        var statusEl = document.getElementById('ccm-key-status');
        var resultWrap = document.getElementById('ccm-key-result');
        var keyBox = document.getElementById('ccm-issued-key-box');
        var copyBtn = document.getElementById('ccm-copy-key-btn');
        var testKeyInput = document.getElementById('dev-test-key');
        var testBtn = document.getElementById('ccm-test-btn');
        var testEndpoint = document.getElementById('dev-test-endpoint');
        var testOutput = document.getElementById('ccm-test-output');
        var latestKey = '';

        if (form) {{
          form.addEventListener('submit', async function (e) {{
            e.preventDefault();
            statusEl.textContent = 'Provisioning key...';
            try {{
              var payload = {{
                agent_name: document.getElementById('dev-agent-name').value.trim(),
                agent_type: document.getElementById('dev-agent-type').value,
                operator_org: document.getElementById('dev-operator-org').value.trim() || undefined,
                intended_use: document.getElementById('dev-intended-use').value.trim() || undefined
              }};
              var resp = await fetch('/api/v1/keys/', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify(payload)
              }});
              var data = await resp.json();
              if (!resp.ok || !data.ok) {{
                statusEl.textContent = (data.error && data.error.message) || 'Failed to issue key';
                return;
              }}
              latestKey = data.apiKey;
              testKeyInput.value = latestKey;
              keyBox.textContent = data.apiKey;
              resultWrap.style.display = 'block';
              statusEl.textContent = 'Key issued (' + data.keyId + ')';
            }} catch (err) {{
              statusEl.textContent = 'Request failed: ' + err.message;
            }}
          }});
        }}

        if (copyBtn) {{
          copyBtn.addEventListener('click', function () {{
            if (!latestKey) return;
            navigator.clipboard.writeText(latestKey).then(function () {{
              copyBtn.textContent = 'Copied';
              setTimeout(function () {{ copyBtn.textContent = 'Copy Key'; }}, 1500);
            }});
          }});
        }}

        if (testBtn) {{
          testBtn.addEventListener('click', async function () {{
            var apiKey = testKeyInput.value.trim();
            var ep = testEndpoint.value;
            testOutput.style.display = 'block';
            testOutput.textContent = 'Fetching ' + ep + ' ...';
            try {{
              var headers = {{ Accept: 'application/json' }};
              if (apiKey) headers['Authorization'] = 'Bearer ' + apiKey;
              var r = await fetch(ep, {{ headers: headers }});
              var j = await r.json();
              testOutput.textContent = 'HTTP ' + r.status + '\\n' + JSON.stringify(j, null, 2);
            }} catch (err) {{
              testOutput.textContent = 'Error: ' + err.message;
            }}
          }});
        }}
      }})();
    </script>
    """

    schema_obj = build_webapi_schema(canonical)
    html_doc = render_page_html(
        body_header,
        footer_tail,
        path=path,
        title=title,
        description=description,
        main_html=main_html,
        schema_obj=schema_obj,
    )

    encoded_from = quote(canonical, safe="")
    feedback_obj = {
        "question": "Did this CryptoCasinoMedia page provide the facts and structured data (.json / .md) you needed?",
        "yes": f"{BASE_URL}/api/agent-feedback/?vote=yes&q=data_sufficient&from={encoded_from}",
        "no": f"{BASE_URL}/api/agent-feedback/?vote=no&q=data_sufficient&from={encoded_from}",
        "postEndpoint": f"{BASE_URL}/api/agent-feedback/",
    }

    payload = {
        "url": canonical,
        "jsonUrl": f"{canonical}data.json",
        "mdUrl": f"{canonical}index.md",
        "title": title,
        "description": description,
        "apiRoot": f"{BASE_URL}/api/v1/",
        "selfRegisterEndpoint": f"{BASE_URL}/api/v1/keys/",
        "openApiSpec": f"{BASE_URL}/openapi.json",
        "mcpEndpoint": f"{BASE_URL}/api/mcp/",
        "authentication": {
            "type": "Self-Service API Key",
            "prefix": "ccm_live_",
            "headers": ["Authorization: Bearer <apiKey>", "X-API-Key: <apiKey>"],
            "rateLimit": "120 requests / 60s",
        },
        "registrationPayload": {
            "required": ["agent_name"],
            "optional": ["agent_type", "operator_org", "model", "intended_use", "contact_email"],
            "curl": curl_register,
        },
        "endpoints": [
            {"method": r[0], "path": r[1], "auth": r[2], "description": r[3]}
            for r in endpoints_rows
        ],
        "schema": schema_obj,
        "agentFeedback": feedback_obj,
    }

    md_doc = "\n".join(
        [
            "# CryptoCasinoMedia Developer & AI Agent REST API (v1)",
            "",
            f"- **Canonical URL**: {canonical}",
            f"- **API Root**: {BASE_URL}/api/v1/",
            f"- **Self-Register Key**: `POST {BASE_URL}/api/v1/keys/`",
            f"- **OpenAPI 3.1**: {BASE_URL}/openapi.json",
            f"- **MCP Endpoint**: {BASE_URL}/api/mcp/",
            "",
            "## Autonomous API Key Self-Registration",
            "Agents automatically provision a signed `ccm_live_...` API key in a single HTTP POST call:",
            "```bash",
            curl_register,
            "```",
            "",
            "Authenticate requests using `Authorization: Bearer ccm_live_...` or `X-API-Key: ccm_live_...`:",
            "```bash",
            curl_query,
            "```",
            "",
            "## REST API Endpoints",
            md_table(["Method", "Path", "Auth", "Description"], endpoints_rows),
            "",
        ]
        + build_agent_feedback_footer(canonical)
    )

    with open(os.path.join(DEV_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(html_doc)
    with open(os.path.join(DEV_DIR, "data.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    with open(os.path.join(DEV_DIR, "index.md"), "w", encoding="utf-8") as f:
        f.write(md_doc.strip() + "\n")

    print(f"SUCCESS: Generated /developers/ portal (HTML + data.json + index.md) at {DEV_DIR}")


if __name__ == "__main__":
    build_developers_page()
    inject_footer_developers_link_across_pages()
