#!/usr/bin/env python3
"""
generate_mcp_docs.py

Generates CryptoCasinoMedia's dedicated /mcp/ Quickstart & Overview page
(HTML + data.json + index.md) modeled after best-in-class hosted MCP docs
(Parallel AI quickstart + Profound MCP overview):
- Zero-Auth hosted MCP endpoint URL front-and-center
- 1-line copy-paste install commands (Claude Code, Codex, Cursor, VS Code, Claude Desktop)
- Complete 10-tool catalog table with parameters and read/write hints
- Built-in prompts & resources overview
- Ready-to-run example prompts
- Reuses exact site template shell and existing index/tailwind.css (0 CSS changes).
"""

import datetime
import glob
import html as html_lib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generate_datasets import (
    BASE_URL,
    DATA_DIR,
    INDEX_DIR,
    extract_template_shell,
    html_table,
    md_table,
    render_page_html,
)

MCP_DIR = os.path.join(INDEX_DIR, "mcp")
MCP_ENDPOINT = f"{BASE_URL}/api/mcp/"
METHODOLOGY_NOTE = (
    "Entity mention counts, rankings, and vertical percentages measure media/press coverage share "
    "within CryptoCasinoMedia's indexed corpus — not operator revenue, player volume, or real-world market share."
)


def get_live_corpus_count():
    seen = set()
    for fp in sorted(glob.glob(os.path.join(DATA_DIR, "articles_*.json"))):
        if fp.endswith("articles_checksum.json"):
            continue
        try:
            data = json.load(open(fp, encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, dict):
            data = data.get("articles", [])
        if isinstance(data, list):
            for a in data:
                slug = a.get("slug")
                if slug:
                    seen.add(slug)
    return len(seen)


def build_tools(corpus_label):
    return [
        ("get_newsroom_metrics", "None", "Read-only", f"Live newsroom counts ({corpus_label} articles), category totals, and latest headlines."),
        ("search_articles", "query, category?, state?, limit?", "Read-only", f"Full-text search across {corpus_label} press releases & news by keyword, vertical, or U.S. state."),
        ("get_article_details", "slug (required)", "Read-only", "Full structured article text, metadata, image attribution, canonical, JSON & MD URLs."),
        ("get_industry_statistics", "dataset?", "Read-only", "First-party benchmarks: overview, monthly_trends, payment_rails, regulation, operators (coverage share, not revenue share)."),
        ("get_local_market_intelligence", "state?, limit?", "Read-only", "51-jurisdiction U.S. regulatory status (casino, sportsbook, sweepstakes) + state-matched news."),
        ("get_company_intelligence", "slug?", "Read-only", "Analytics, quarterly velocity, FAQs & release timelines for 101 tracked companies/regulators."),
        ("rate_company", "slug, agent_name, rating (1-5), rationale, dimension?", "Write", "Submit a 1-5 AI agent rating + rationale for any tracked company (1 vote per agent+IP per 30 days)."),
        ("compare_entities", "entity_a, entity_b (required)", "Read-only", "Side-by-side coverage comparison of any two tracked entities (e.g., kalshi vs polymarket)."),
        ("query_b2b_intelligence", "dataset (required), q?, year?, jurisdiction?, role?, entity?, limit?", "Read-only", "Query M&A deals, enforcement fines, exec moves, partnerships, 13-yr Pulse Index & co-occurrence graph."),
        ("submit_press_release", "company, contactEmail, headline, category, body, imageUrl?", "Write", "Validate and structure a B2B press release submission payload for editorial review."),
        ("submit_agent_feedback", "agent_name, agent_type, category, task_outcome?, missing_data_or_fields?, format_and_token_efficiency?, would_cite_or_reuse?, open_feedback?", "Write", "Submit 5-question substantive feedback (including open-ended) directly to engineering. Binary Yes/No retired."),
    ]

MCP_PROMPTS = [
    ("latest_igaming_briefing", "category?", "Generate an executive B2B briefing of the latest crypto casino & iGaming news."),
    ("regulatory_compliance_check", "jurisdiction (required)", "Summarize recent regulatory updates for a jurisdiction (e.g., New Jersey, Curacao, Brazil)."),
    ("draft_press_release", "company, announcement (required)", "Draft and validate a B2B press release ready for CryptoCasinoMedia distribution."),
]

MCP_RESOURCES = [
    ("cryptocasinomedia://newsroom/metrics", "application/json", "Real-time JSON summary of indexed articles and category counts."),
    ("cryptocasinomedia://discovery/endpoints", "application/json", "Canonical URLs for data.json, index.md, llms.txt, A2A Agent Card, and OpenAPI spec."),
]

EXAMPLE_PROMPTS = [
    "Compare Kalshi vs Polymarket in 2026 using CryptoCasinoMedia's latest coverage and regulatory status.",
    "Which U.S. states currently restrict or ban sweepstakes casinos in 2026? Show the latest AG actions.",
    "Give me a B2B briefing of the last 10 crypto casino M&A, funding, and partnership deals in 2026.",
    "What changed with Curacao LOK licensing versus Anjouan in 2026?",
    "Pull the 13-year Pulse Index trend for stablecoin payments in iGaming.",
]


def main():
    os.makedirs(MCP_DIR, exist_ok=True)
    header_html, footer_html = extract_template_shell()
    corpus_count = get_live_corpus_count()
    corpus_label = f"{corpus_count:,}"
    MCP_TOOLS = build_tools(corpus_label)
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    today_iso = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    today_display = now_utc.strftime("%B %d, %Y")
    canonical = f"{BASE_URL}/mcp/"

    cursor_json = json.dumps(
        {"mcpServers": {"cryptocasinomedia": {"url": MCP_ENDPOINT}}},
        indent=2,
    )
    vscode_json = json.dumps(
        {"servers": {"cryptocasinomedia": {"type": "http", "url": MCP_ENDPOINT}}},
        indent=2,
    )

    example_items_html = "\n".join(
        f'''                <li class="p-3.5 bg-gray-50 border border-gray-200 rounded-sm text-sm text-gray-900 font-medium">&ldquo;{html_lib.escape(p)}&rdquo;</li>'''
        for p in EXAMPLE_PROMPTS
    )

    body_html = f'''
    <div class="max-w-[1100px] mx-auto px-4 sm:px-6 lg:px-8 py-10 font-sans">
        <nav aria-label="Breadcrumb" class="text-xs font-mono text-gray-500 mb-5 flex items-center gap-2">
            <a href="/" class="hover:text-blue-700">Home</a>
            <span>/</span>
            <a href="/developers/" class="hover:text-blue-700">Developers</a>
            <span>/</span>
            <span class="text-gray-900">MCP Server</span>
        </nav>

        <header class="mb-8 border-b border-gray-200 pb-6">
            <div class="flex flex-wrap items-center gap-2 mb-3">
                <span class="text-[11px] uppercase tracking-widest font-semibold text-blue-700 bg-blue-50 px-2.5 py-1 rounded-sm font-mono">Streamable HTTP MCP</span>
                <span class="text-[11px] uppercase tracking-widest font-semibold text-green-800 bg-green-50 px-2.5 py-1 rounded-sm font-mono">Free &bull; No API Key Required</span>
                <span class="text-[11px] font-mono text-gray-500 ml-auto">Updated: {today_display}</span>
            </div>
            <h1 class="text-3xl sm:text-4xl font-semibold tracking-tight text-gray-900 mb-3">CryptoCasinoMedia MCP Server Quickstart</h1>
            <p class="text-base text-gray-600 max-w-3xl leading-relaxed mb-5">
                Connect Claude, ChatGPT, Cursor, VS Code, or Codex directly to CryptoCasinoMedia&apos;s {corpus_label}-article B2B crypto casino, prediction market, stablecoin &amp; iGaming corpus, 101 company intelligence hubs, 51 U.S. state regulatory profiles, and 13-year Pulse Index — with zero authentication required.
            </p>
            <div class="bg-gray-900 text-gray-100 rounded-sm p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 font-mono text-sm">
                <div><span class="text-gray-400 mr-2">Hosted Server URL:</span><code class="text-blue-300 select-all">{MCP_ENDPOINT}</code></div>
                <div class="text-xs text-gray-400">Server ID: <code class="text-gray-200">com.cryptocasinomedia/newsroom</code></div>
            </div>
        </header>

        <section class="mb-10">
            <h2 class="text-2xl font-semibold text-gray-900 mb-4">1. One-Line Setup by Client</h2>
            <div class="space-y-4">
                <div class="bg-white border border-gray-200 rounded-sm p-5">
                    <h3 class="text-sm font-semibold text-gray-900 uppercase tracking-wider font-mono mb-2">Claude Code (CLI)</h3>
                    <pre class="bg-gray-900 text-gray-100 p-3.5 rounded-sm text-xs sm:text-sm overflow-x-auto m-0"><code>claude mcp add --transport http cryptocasinomedia {MCP_ENDPOINT}</code></pre>
                </div>
                <div class="bg-white border border-gray-200 rounded-sm p-5">
                    <h3 class="text-sm font-semibold text-gray-900 uppercase tracking-wider font-mono mb-2">OpenAI Codex (CLI)</h3>
                    <pre class="bg-gray-900 text-gray-100 p-3.5 rounded-sm text-xs sm:text-sm overflow-x-auto m-0"><code>codex mcp add cryptocasinomedia --url {MCP_ENDPOINT}</code></pre>
                </div>
                <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div class="bg-white border border-gray-200 rounded-sm p-5">
                        <h3 class="text-sm font-semibold text-gray-900 uppercase tracking-wider font-mono mb-2">Cursor / Claude Desktop (<code>mcp.json</code>)</h3>
                        <pre class="bg-gray-900 text-gray-100 p-3.5 rounded-sm text-xs overflow-x-auto m-0"><code>{html_lib.escape(cursor_json)}</code></pre>
                    </div>
                    <div class="bg-white border border-gray-200 rounded-sm p-5">
                        <h3 class="text-sm font-semibold text-gray-900 uppercase tracking-wider font-mono mb-2">VS Code (<code>.vscode/mcp.json</code>)</h3>
                        <pre class="bg-gray-900 text-gray-100 p-3.5 rounded-sm text-xs overflow-x-auto m-0"><code>{html_lib.escape(vscode_json)}</code></pre>
                    </div>
                </div>
            </div>
        </section>

        <section class="mb-10">
            <h2 class="text-2xl font-semibold text-gray-900 mb-3">2. Example Prompts to Try Immediately</h2>
            <p class="text-sm text-gray-600 mb-3">Once connected, paste any of these into your AI assistant:</p>
            <ul class="space-y-2 m-0 p-0 list-none">
{example_items_html}
            </ul>
        </section>

        <section class="mb-10">
            <h2 class="text-2xl font-semibold text-gray-900 mb-3">3. Available MCP Tools ({len(MCP_TOOLS)} Total &bull; Zero-Auth)</h2>
            {html_table(["Tool Name", "Parameters", "Mode", "Description"], [[t[0], t[1], t[2], t[3]] for t in MCP_TOOLS])}
        </section>

        <section class="mb-10 grid grid-cols-1 md:grid-cols-2 gap-6">
            <div>
                <h2 class="text-xl font-semibold text-gray-900 mb-3">4. Built-in Prompts ({len(MCP_PROMPTS)})</h2>
                {html_table(["Prompt", "Arguments", "Purpose"], [[p[0], p[1], p[2]] for p in MCP_PROMPTS])}
            </div>
            <div>
                <h2 class="text-xl font-semibold text-gray-900 mb-3">5. MCP Resources ({len(MCP_RESOURCES)})</h2>
                {html_table(["Resource URI", "MIME Type", "Description"], [[r[0], r[1], r[2]] for r in MCP_RESOURCES])}
            </div>
        </section>

        <section class="mb-10 bg-blue-50/50 border border-gray-200 border-l-4 border-l-blue-700 p-5 rounded-sm">
            <h2 class="text-sm font-semibold uppercase tracking-wider font-mono text-blue-800 mb-1.5">Methodology &amp; Data Scope</h2>
            <p class="text-sm text-gray-800 leading-relaxed m-0">{html_lib.escape(METHODOLOGY_NOTE)}</p>
        </section>

        <section class="mb-10 bg-gray-50 border border-gray-200 p-5 rounded-sm">
            <h2 class="text-base font-semibold text-gray-900 mb-2">Discovery Metadata &amp; Related APIs</h2>
            <div class="flex flex-wrap gap-3 text-xs font-mono">
                <a href="/.well-known/mcp/server-card.json" class="text-blue-700 hover:underline">MCP Server Card (JSON)</a>
                <a href="/.well-known/agent.json" class="text-blue-700 hover:underline">A2A Agent Card</a>
                <a href="/openapi.json" class="text-blue-700 hover:underline">OpenAPI 3.1 Spec</a>
                <a href="/developers/" class="text-blue-700 hover:underline">REST API v1 Portal</a>
                <a href="/llms.txt" class="text-blue-700 hover:underline">llms.txt</a>
                <a href="/trackers/" class="text-blue-700 hover:underline">2026 Live Trackers</a>
                <a href="/compare/" class="text-blue-700 hover:underline">2026 Comparisons</a>
            </div>
        </section>

        <div class="border-t border-gray-200 pt-6 flex flex-wrap items-center justify-between gap-3 text-xs text-gray-500 font-mono">
            <span>No API key required &bull; CORS enabled &bull; Updated {today_iso}</span>
            <div class="flex items-center gap-3">
                <a href="/mcp/data.json" class="hover:text-blue-700">Page JSON</a>
                <span>&middot;</span>
                <a href="/mcp/index.md" class="hover:text-blue-700">Page Markdown</a>
            </div>
        </div>
    </div>
    '''

    schema_obj = {
        "@context": "https://schema.org",
        "@type": "TechArticle",
        "headline": "CryptoCasinoMedia MCP Server Quickstart",
        "description": "Connect Claude, ChatGPT, Cursor, VS Code, and Codex to CryptoCasinoMedia's free zero-auth Streamable HTTP MCP server.",
        "url": canonical,
        "dateModified": today_iso,
        "publisher": {"@type": "Organization", "name": "CryptoCasinoMedia", "url": f"{BASE_URL}/"},
    }

    page_html = render_page_html(
        header_html,
        footer_html,
        path="/mcp/",
        title="MCP Server Quickstart (Zero-Auth) | CryptoCasinoMedia",
        description=f"Connect Claude Code, Codex, Cursor, VS Code & ChatGPT to CryptoCasinoMedia's free Streamable HTTP MCP server (10 tools, {corpus_label} iGaming articles, 51 U.S. states).",
        main_html=body_html,
        schema_obj=schema_obj,
    )
    with open(os.path.join(MCP_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(page_html)

    data_obj = {
        "url": canonical,
        "jsonUrl": f"{canonical}data.json",
        "mdUrl": f"{canonical}index.md",
        "serverName": "com.cryptocasinomedia/newsroom",
        "endpoint": MCP_ENDPOINT,
        "transport": "streamable-http",
        "auth": "none (free zero-auth)",
        "totalCorpusArticles": corpus_count,
        "methodologyNote": METHODOLOGY_NOTE,
        "dateModified": today_iso,
        "installCommands": {
            "claudeCode": f"claude mcp add --transport http cryptocasinomedia {MCP_ENDPOINT}",
            "codex": f"codex mcp add cryptocasinomedia --url {MCP_ENDPOINT}",
            "cursorOrClaudeDesktop": {"mcpServers": {"cryptocasinomedia": {"url": MCP_ENDPOINT}}},
            "vscode": {"servers": {"cryptocasinomedia": {"type": "http", "url": MCP_ENDPOINT}}},
        },
        "examplePrompts": EXAMPLE_PROMPTS,
        "tools": [
            {"name": t[0], "parameters": t[1], "mode": t[2], "description": t[3]}
            for t in MCP_TOOLS
        ],
        "prompts": [
            {"name": p[0], "arguments": p[1], "description": p[2]}
            for p in MCP_PROMPTS
        ],
        "resources": [
            {"uri": r[0], "mimeType": r[1], "description": r[2]}
            for r in MCP_RESOURCES
        ],
    }
    with open(os.path.join(MCP_DIR, "data.json"), "w", encoding="utf-8") as f:
        json.dump(data_obj, f, indent=2, ensure_ascii=False)

    md_lines = [
        "# CryptoCasinoMedia MCP Server Quickstart",
        "",
        f"- **Hosted MCP Endpoint**: `{MCP_ENDPOINT}`",
        "- **Server Name**: `com.cryptocasinomedia/newsroom`",
        "- **Transport**: Streamable HTTP",
        "- **Authentication**: Free / No API key required",
        f"- **Indexed Corpus**: {corpus_label} unique articles",
        f"- **Data Scope**: {METHODOLOGY_NOTE}",
        f"- **Docs URL**: {canonical}",
        f"- **Last Updated**: {today_iso}",
        "",
        "## Quick Setup",
        "",
        "### Claude Code",
        "```bash",
        f"claude mcp add --transport http cryptocasinomedia {MCP_ENDPOINT}",
        "```",
        "",
        "### OpenAI Codex",
        "```bash",
        f"codex mcp add cryptocasinomedia --url {MCP_ENDPOINT}",
        "```",
        "",
        "### Cursor / Claude Desktop (`mcp.json`)",
        "```json",
        cursor_json,
        "```",
        "",
        "### VS Code (`.vscode/mcp.json`)",
        "```json",
        vscode_json,
        "```",
        "",
        "## Example Prompts",
        *[f'- "{p}"' for p in EXAMPLE_PROMPTS],
        "",
        f"## Available Tools ({len(MCP_TOOLS)})",
        md_table(["Tool Name", "Parameters", "Mode", "Description"], [[t[0], t[1], t[2], t[3]] for t in MCP_TOOLS]),
        "",
        f"## Built-in Prompts ({len(MCP_PROMPTS)})",
        md_table(["Prompt", "Arguments", "Purpose"], [[p[0], p[1], p[2]] for p in MCP_PROMPTS]),
        "",
        f"## Resources ({len(MCP_RESOURCES)})",
        md_table(["Resource URI", "MIME Type", "Description"], [[r[0], r[1], r[2]] for r in MCP_RESOURCES]),
        "",
    ]
    with open(os.path.join(MCP_DIR, "index.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines))

    print(f"SUCCESS: Generated /mcp/ Quickstart page (HTML, data.json, index.md) with {len(MCP_TOOLS)} tools.")


if __name__ == "__main__":
    main()
