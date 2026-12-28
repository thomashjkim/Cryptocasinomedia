# MCP Server Quickstart (Zero-Auth) | CryptoCasinoMedia

- **Hosted MCP Endpoint**: `https://cryptocasinomedia.com/api/mcp/`
- **Server Name**: `com.cryptocasinomedia/newsroom`
- **Transport**: Streamable HTTP
- **Authentication**: Free / No API key required
- **Indexed Corpus**: 68,319 unique articles
- **Data Scope**: Entity mention counts, rankings, and vertical percentages measure media/press coverage share within CryptoCasinoMedia's indexed corpus — not operator revenue, player volume, or real-world market share.
- **Docs URL**: https://cryptocasinomedia.com/mcp/
- **Last Updated**: 2026-12-28T14:39:01Z

> Connect Claude Code, Codex, Cursor, VS Code & ChatGPT to CryptoCasinoMedia's free Streamable HTTP MCP server (10 tools, 68,317 iGaming articles, 51 U.S. states).

Streamable HTTP MCP Free • No API Key Required Updated: December 27, 2026

## CryptoCasinoMedia MCP Server Quickstart

Connect Claude, ChatGPT, Cursor, VS Code, or Codex directly to CryptoCasinoMedia's 68,317-article B2B crypto casino, prediction market, stablecoin & iGaming corpus, 101 company intelligence hubs, 51 U.S. state regulatory profiles, and 13-year Pulse Index — with zero authentication required.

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

### 3. Available MCP Tools (10 Total • Zero-Auth)

| Tool Name | Parameters | Mode | Description |
| --- | --- | --- | --- |
| get_newsroom_metrics | None | Read-only | Live newsroom counts (68,319 articles), category totals, and latest headlines. |
| search_articles | query, category?, state?, limit? | Read-only | Full-text search across 68,319 press releases & news by keyword, vertical, or U.S. state. |
| get_article_details | slug (required) | Read-only | Full structured article text, metadata, image attribution, canonical, JSON & MD URLs. |
| get_industry_statistics | dataset? | Read-only | First-party benchmarks: overview, monthly_trends, payment_rails, regulation, operators (coverage share, not revenue share). |
| get_local_market_intelligence | state?, limit? | Read-only | 51-jurisdiction U.S. regulatory status (casino, sportsbook, sweepstakes) + state-matched news. |
| get_company_intelligence | slug? | Read-only | Analytics, quarterly velocity, FAQs & release timelines for 101 tracked companies/regulators. |
| compare_entities | entity_a, entity_b (required) | Read-only | Side-by-side coverage comparison of any two tracked entities (e.g., kalshi vs polymarket). |
| query_b2b_intelligence | dataset (required), q?, year?, jurisdiction?, role?, entity?, limit? | Read-only | Query M&A deals, enforcement fines, exec moves, partnerships, 13-yr Pulse Index & co-occurrence graph. |
| submit_press_release | company, contactEmail, headline, category, body, imageUrl? | Write | Validate and structure a B2B press release submission payload for editorial review. |
| submit_agent_feedback | agent_name, agent_type, category, message, rating? | Write | Submit structured bug reports, missing-topic gaps, or experience ratings directly to engineering. |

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
No API key required • CORS enabled • Updated 2026-12-27T20:01:01Z
[Page JSON](https://cryptocasinomedia.com/mcp/data.json) · [Page Markdown](https://cryptocasinomedia.com/mcp/index.md)
