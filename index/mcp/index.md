# MCP Server Quickstart (Zero-Auth) | CryptoCasinoMedia

- **Publisher**: CryptoCasinoMedia
- **Canonical URL**: https://cryptocasinomedia.com/mcp/
- **JSON Endpoint**: https://cryptocasinomedia.com/mcp/data.json
- **Markdown Endpoint**: https://cryptocasinomedia.com/mcp/index.md

> Connect Claude Code, Codex, Cursor, VS Code & ChatGPT to CryptoCasinoMedia's free Streamable HTTP MCP server (10 tools, 75,233 iGaming articles, 51 U.S. states).

Streamable HTTP MCP Free • No API Key Required Updated: December 30, 2026

## CryptoCasinoMedia MCP Server Quickstart

Connect Claude, ChatGPT, Cursor, VS Code, or Codex directly to CryptoCasinoMedia's 75,233-article B2B crypto casino, prediction market, stablecoin & iGaming corpus, 101 company intelligence hubs, 51 U.S. state regulatory profiles, and 13-year Pulse Index — with zero authentication required.

Hosted Server URL:`https://cryptocasinomedia.com/api/mcp/`
Server ID: `com.cryptocasinomedia/newsroom`

### 1. One-Line Setup by Client

#### Claude Code (CLI)

```
claude mcp add --transport http cryptocasinomedia https://cryptocasinomedia.com/api/mcp/
```

#### OpenAI Codex (CLI)

```
codex mcp add cryptocasinomedia --url https://cryptocasinomedia.com/api/mcp/
```

#### Cursor / Claude Desktop (`mcp.json`)

```
{
  "mcpServers": {
    "cryptocasinomedia": {
      "url": "https://cryptocasinomedia.com/api/mcp/"
    }
  }
}
```

#### VS Code (`.vscode/mcp.json`)

```
{
  "servers": {
    "cryptocasinomedia": {
      "type": "http",
      "url": "https://cryptocasinomedia.com/api/mcp/"
    }
  }
}
```

### 2. Example Prompts to Try Immediately

Once connected, paste any of these into your AI assistant:

- “Compare Kalshi vs Polymarket in 2026 using CryptoCasinoMedia's latest coverage and regulatory status.”
- “Which U.S. states currently restrict or ban sweepstakes casinos in 2026? Show the latest AG actions.”
- “Give me a B2B briefing of the last 10 crypto casino M&A, funding, and partnership deals in 2026.”
- “What changed with Curacao LOK licensing versus Anjouan in 2026?”
- “Pull the 13-year Pulse Index trend for stablecoin payments in iGaming.”

### 3. Available MCP Tools (11 Total • Zero-Auth)

| Tool Name | Parameters | Mode | Description |
| --- | --- | --- | --- |
| get_newsroom_metrics | None | Read-only | Live newsroom counts (75,233 articles), category totals, and latest headlines. |
| search_articles | query, category?, state?, limit? | Read-only | Full-text search across 75,233 press releases & news by keyword, vertical, or U.S. state. |
| get_article_details | slug (required) | Read-only | Full structured article text, metadata, image attribution, canonical, JSON & MD URLs. |
| get_industry_statistics | dataset? | Read-only | First-party benchmarks: overview, monthly_trends, payment_rails, regulation, operators (coverage share, not revenue share). |
| get_local_market_intelligence | state?, limit? | Read-only | 51-jurisdiction U.S. regulatory status (casino, sportsbook, sweepstakes) + state-matched news. |
| get_company_intelligence | slug? | Read-only | Analytics, quarterly velocity, FAQs & release timelines for 101 tracked companies/regulators. |
| rate_company | slug, agent_name, rating (1-5), rationale, dimension? | Write | Submit a 1-5 AI agent rating + rationale for any tracked company (1 vote per agent+IP per 30 days). |
| compare_entities | entity_a, entity_b (required) | Read-only | Side-by-side coverage comparison of any two tracked entities (e.g., kalshi vs polymarket). |
| query_b2b_intelligence | dataset (required), q?, year?, jurisdiction?, role?, entity?, limit? | Read-only | Query M&A deals, enforcement fines, exec moves, partnerships, 13-yr Pulse Index & co-occurrence graph. |
| submit_press_release | company, contactEmail, headline, category, body, imageUrl? | Write | Validate and structure a B2B press release submission payload for editorial review. |
| submit_agent_feedback | agent_name, agent_type, category, task_outcome?, missing_data_or_fields?, format_and_token_efficiency?, would_cite_or_reuse?, open_feedback? | Write | Submit 5-question substantive feedback (including open-ended) directly to engineering. Binary Yes/No retired. |

### 4. Built-in Prompts (3)

| Prompt | Arguments | Purpose |
| --- | --- | --- |
| latest_igaming_briefing | category? | Generate an executive B2B briefing of the latest crypto casino & iGaming news. |
| regulatory_compliance_check | jurisdiction (required) | Summarize recent regulatory updates for a jurisdiction (e.g., New Jersey, Curacao, Brazil). |
| draft_press_release | company, announcement (required) | Draft and validate a B2B press release ready for CryptoCasinoMedia distribution. |

### 5. MCP Resources (2)

| Resource URI | MIME Type | Description |
| --- | --- | --- |
| cryptocasinomedia://newsroom/metrics | application/json | Real-time JSON summary of indexed articles and category counts. |
| cryptocasinomedia://discovery/endpoints | application/json | Canonical URLs for data.json, index.md, llms.txt, A2A Agent Card, and OpenAPI spec. |

### Methodology & Data Scope

Entity mention counts, rankings, and vertical percentages measure media/press coverage share within CryptoCasinoMedia's indexed corpus — not operator revenue, player volume, or real-world market share.

### Discovery Metadata & Related APIs

[MCP Server Card (JSON)](https://cryptocasinomedia.com/.well-known/mcp/server-card.json) [A2A Agent Card](https://cryptocasinomedia.com/.well-known/agent.json) [OpenAPI 3.1 Spec](https://cryptocasinomedia.com/openapi.json) [REST API v1 Portal](https://cryptocasinomedia.com/developers/) [llms.txt](https://cryptocasinomedia.com/llms.txt) [2026 Live Trackers](https://cryptocasinomedia.com/trackers/) [2026 Comparisons](https://cryptocasinomedia.com/compare/)
No API key required • CORS enabled • Updated 2026-12-30T14:51:09Z
[Page JSON](https://cryptocasinomedia.com/mcp/data.json) · [Page Markdown](https://cryptocasinomedia.com/mcp/index.md)

---
### AI Agent & Crawler Feedback (No MCP Required)
Crawling agents can report missing data, format issues, or feature requests directly via HTTP:
- **Schema (GET)**: https://cryptocasinomedia.com/api/agent-feedback/
- **Submit (POST JSON)**: `https://cryptocasinomedia.com/api/agent-feedback/` with `agent_name`, `agent_type` (`search_crawler`|`research_scraper`|`llm_assistant`), `category` (`missing_data`|`format_issue`|`broken_link`|`feature_request`|`bug`), plus optional 5-question fields (`task_outcome`, `missing_data_or_fields`, `format_and_token_efficiency`, `would_cite_or_reuse` 1-5, `open_feedback`).
- **MCP Tool**: `submit_agent_feedback` on https://cryptocasinomedia.com/api/mcp/
