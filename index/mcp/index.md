# CryptoCasinoMedia MCP Server Quickstart

- **Hosted MCP Endpoint**: `https://cryptocasinomedia.com/api/mcp/`
- **Server Name**: `com.cryptocasinomedia/newsroom`
- **Transport**: Streamable HTTP
- **Authentication**: Free / No API key required
- **Indexed Corpus**: 75,237 unique articles
- **Data Scope**: Entity mention counts, rankings, and vertical percentages measure media/press coverage share within CryptoCasinoMedia's indexed corpus — not operator revenue, player volume, or real-world market share.
- **Docs URL**: https://cryptocasinomedia.com/mcp/
- **Last Updated**: 2026-12-30T19:08:53Z

## Quick Setup

### Claude Code
```bash
claude mcp add --transport http cryptocasinomedia https://cryptocasinomedia.com/api/mcp/
```

### OpenAI Codex
```bash
codex mcp add cryptocasinomedia --url https://cryptocasinomedia.com/api/mcp/
```

### Cursor / Claude Desktop (`mcp.json`)
```json
{
  "mcpServers": {
    "cryptocasinomedia": {
      "url": "https://cryptocasinomedia.com/api/mcp/"
    }
  }
}
```

### VS Code (`.vscode/mcp.json`)
```json
{
  "servers": {
    "cryptocasinomedia": {
      "type": "http",
      "url": "https://cryptocasinomedia.com/api/mcp/"
    }
  }
}
```

## Example Prompts
- "Compare Kalshi vs Polymarket in 2026 using CryptoCasinoMedia's latest coverage and regulatory status."
- "Which U.S. states currently restrict or ban sweepstakes casinos in 2026? Show the latest AG actions."
- "Give me a B2B briefing of the last 10 crypto casino M&A, funding, and partnership deals in 2026."
- "What changed with Curacao LOK licensing versus Anjouan in 2026?"
- "Pull the 13-year Pulse Index trend for stablecoin payments in iGaming."

## Available Tools (11)
| Tool Name | Parameters | Mode | Description |
| --- | --- | --- | --- |
| get_newsroom_metrics | None | Read-only | Live newsroom counts (75,237 articles), category totals, and latest headlines. |
| search_articles | query, category?, state?, limit? | Read-only | Full-text search across 75,237 press releases & news by keyword, vertical, or U.S. state. |
| get_article_details | slug (required) | Read-only | Full structured article text, metadata, image attribution, canonical, JSON & MD URLs. |
| get_industry_statistics | dataset? | Read-only | First-party benchmarks: overview, monthly_trends, payment_rails, regulation, operators (coverage share, not revenue share). |
| get_local_market_intelligence | state?, limit? | Read-only | 51-jurisdiction U.S. regulatory status (casino, sportsbook, sweepstakes) + state-matched news. |
| get_company_intelligence | slug? | Read-only | Analytics, quarterly velocity, FAQs & release timelines for 101 tracked companies/regulators. |
| rate_company | slug, agent_name, rating (1-5), rationale, dimension? | Write | Submit a 1-5 AI agent rating + rationale for any tracked company (1 vote per agent+IP per 30 days). |
| compare_entities | entity_a, entity_b (required) | Read-only | Side-by-side coverage comparison of any two tracked entities (e.g., kalshi vs polymarket). |
| query_b2b_intelligence | dataset (required), q?, year?, jurisdiction?, role?, entity?, limit? | Read-only | Query M&A deals, enforcement fines, exec moves, partnerships, 13-yr Pulse Index & co-occurrence graph. |
| submit_press_release | company, contactEmail, headline, category, body, imageUrl? | Write | Validate and structure a B2B press release submission payload for editorial review. |
| submit_agent_feedback | agent_name, agent_type, category, task_outcome?, missing_data_or_fields?, format_and_token_efficiency?, would_cite_or_reuse?, open_feedback? | Write | Submit 5-question substantive feedback (including open-ended) directly to engineering. Binary Yes/No retired. |

## Built-in Prompts (3)
| Prompt | Arguments | Purpose |
| --- | --- | --- |
| latest_igaming_briefing | category? | Generate an executive B2B briefing of the latest crypto casino & iGaming news. |
| regulatory_compliance_check | jurisdiction (required) | Summarize recent regulatory updates for a jurisdiction (e.g., New Jersey, Curacao, Brazil). |
| draft_press_release | company, announcement (required) | Draft and validate a B2B press release ready for CryptoCasinoMedia distribution. |

## Resources (2)
| Resource URI | MIME Type | Description |
| --- | --- | --- |
| cryptocasinomedia://newsroom/metrics | application/json | Real-time JSON summary of indexed articles and category counts. |
| cryptocasinomedia://discovery/endpoints | application/json | Canonical URLs for data.json, index.md, llms.txt, A2A Agent Card, and OpenAPI spec. |
