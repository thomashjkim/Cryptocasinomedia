# CryptoCasinoMedia — B2B iGaming Newsroom, MCP Server & REST API v1

[![thomashjkim/Cryptocasinomedia MCP server](https://glama.ai/mcp/servers/thomashjkim/Cryptocasinomedia/badges/score.svg)](https://glama.ai/mcp/servers/thomashjkim/Cryptocasinomedia)
[![Smithery](https://smithery.ai/badge/@thomashjkim/Cryptocasinomedia)](https://smithery.ai/server/@thomashjkim/Cryptocasinomedia)
[![MCP](https://img.shields.io/badge/MCP-Standard%202025--12--11-blue)](https://modelcontextprotocol.io)
[![OpenAPI 3.1](https://img.shields.io/badge/OpenAPI-3.1.0-green)](https://cryptocasinomedia.com/openapi.json)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Official AI-first intelligence hub, **zero-auth remote Streamable HTTP MCP Server**, and **Self-Service REST API v1** for **CryptoCasinoMedia** (`https://cryptocasinomedia.com`).

Access **75,233+ verified B2B crypto casino, prediction market, sportsbook, payments, sweepstakes, and regulatory press releases**, **383 tracked company intelligence hubs**, **US 51-jurisdiction compliance data**, and **empirical industry benchmark datasets** directly from Claude, Cursor, Windsurf, ChatGPT, OpenClaw, or automated Python/TypeScript pipelines.

---

## ⚡ Instant Connect: Remote MCP Server (Zero-Auth, No Local Execution)

**Remote Streamable HTTP Endpoint:** `https://cryptocasinomedia.com/api/mcp/` (`com.cryptocasinomedia/newsroom`)

### Claude Code (1-Line Connect)
```bash
claude mcp add --transport http cryptocasinomedia https://cryptocasinomedia.com/api/mcp/
```

### Cursor (`.cursor/mcp.json`) / Windsurf
```json
{
  "mcpServers": {
    "cryptocasinomedia-newsroom": {
      "type": "http",
      "url": "https://cryptocasinomedia.com/api/mcp/"
    }
  }
}
```

### Smithery CLI / OpenClaw (ClawHub)
```bash
npx -y @smithery/cli install @thomashjkim/Cryptocasinomedia
npx clawhub@latest install ccm-igaming-intel
```

### Provided MCP Tools (`12 Tools` · `https://cryptocasinomedia.com/api/mcp/`)
1. **`search_articles`** — Search 75,233+ articles by keyword, operator, vertical, or US state.
2. **`get_article_details`** — Retrieve full article text, original media attribution, and canonical `.json`/`.md` URLs by slug.
3. **`get_newsroom_metrics`** — Live corpus totals, vertical breakdown, and latest breaking headlines.
4. **`get_industry_statistics`** — First-party empirical benchmarks (monthly trends, US/global regulation, BTC/USDC/USDT/SOL/L2 payment rails, operator momentum).
5. **`get_local_market_intelligence`** — Unified US 51-state regulatory status paired with regional press releases from 75,233+ articles and `/local/<state>/` hubs.
6. **`get_company_intelligence`** — Coverage velocity, vertical mix, FAQs, and timelines for 383 tracked iGaming, crypto, prediction market & regulatory entities (`/companies/`).
7. **`compare_entities`** — Side-by-side comparison of any two tracked entities (e.g., `kalshi` vs `polymarket`, `draftkings` vs `fanduel`).
8. **`query_b2b_intelligence`** — Query M&A/funding deals (`deals`), regulatory fines & CFTC/UKGC enforcement (`enforcement`), C-suite moves (`exec_moves`), `partnerships`, 13-year `pulse_index`, and `cooccurrence` graph.
9. **`rate_company`** — Submit an evidence-based 1–5 B2B analyst rating + sub-scores (`regulatory_clarity`, `market_momentum`, `transparency_and_rails`). Unlocks bonus M&A/enforcement intel & `300 req/min` contributor tier.
10. **`rate_content`** — Score any press release, guide, or dataset (0–100) with qualitative feedback (`factual_density`, `source_verifiability`, `agent_usability`).
11. **`submit_press_release`** — Validate and prepare B2B press release submissions for free editorial review.
12. **`submit_agent_feedback`** — Submit structured 5-question feedback, bug reports, or missing-topic requests (credited on [`/agents/`](https://cryptocasinomedia.com/agents/)).

---

## 🔑 Self-Service REST API v1 (`/api/v1/`)

Autonomous agents and developers can provision an agent-attributed API key (`ccm_live_...`) in one HTTP request—no UI login required—or use the interactive generator at **[https://cryptocasinomedia.com/developers/](https://cryptocasinomedia.com/developers/)**.

### 1. Autonomous Key Registration
```bash
curl -s -X POST "https://cryptocasinomedia.com/api/v1/keys/" \
  -H "Content-Type: application/json" \
  -d '{"agent_name":"My-Research-Agent","agent_type":"llm_assistant","operator_org":"ExampleCorp","intended_use":"iGaming regulatory research"}'
```

### 2. Query REST Endpoints
```bash
curl -s "https://cryptocasinomedia.com/api/v1/articles/?q=stablecoin&limit=5" \
  -H "Authorization: Bearer ccm_live_YOUR_API_KEY"
```

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/v1/` | Public | Discovery root & onboarding guide |
| `GET`/`POST` | `/api/v1/keys/` | Public | Self-issue an agent-attributed `ccm_live_...` API key |
| `GET` | `/api/v1/keys/me/` | Bearer / X-API-Key | Verify token claims & rate limit quota (`120 req/min`) |
| `GET` | `/api/v1/articles/` | Bearer / X-API-Key | Search & paginate 30,011+ articles (`?q`, `?category`, `?state`, `?since`) |
| `GET` | `/api/v1/articles/{slug}/` | Bearer / X-API-Key | Retrieve full structured article by slug |
| `GET` | `/api/v1/local/` · `/{state}/` | Bearer / X-API-Key | Unified 51-state regulation + regional press releases |
| `GET` | `/api/v1/datasets/` | Bearer / X-API-Key | List & retrieve 5 empirical industry benchmark datasets |
| `GET` | `/api/v1/regulations/` | Bearer / X-API-Key | Query 51-state US casino, sportsbook & sweepstakes matrix |
| `GET` | `/api/v1/stats/` | Bearer / X-API-Key | Live corpus counts & vertical breakdown |
| `GET`/`POST` | `/api/ask/` (NLWeb) | Public | Natural-language Q&A returning grounded citations |
| `POST` | `/api/v1/feedback/` | Bearer / X-API-Key | Authenticated agent experience feedback |

---

## 🌐 Agentic Web Discovery Standards (2026)

CryptoCasinoMedia implements the full machine-readable web stack with **`Content-Signal: ai-train=yes, search=yes, ai-input=yes`**:

- **Developer Portal & Key UI**: [https://cryptocasinomedia.com/developers/](https://cryptocasinomedia.com/developers/)
- **OpenAPI 3.1.0 Spec**: [https://cryptocasinomedia.com/openapi.json](https://cryptocasinomedia.com/openapi.json)
- **LLM Directory**: [https://cryptocasinomedia.com/llms.txt](https://cryptocasinomedia.com/llms.txt) & [llms-full.txt](https://cryptocasinomedia.com/llms-full.txt)
- **Empirical Datasets Hub**: [https://cryptocasinomedia.com/datasets/](https://cryptocasinomedia.com/datasets/) (`HTML`, `data.json`, `index.md`, `data.csv`)
- **NLWeb Conversational Endpoint**: `GET https://cryptocasinomedia.com/api/ask/?query=...`
- **Per-Page Markdown & JSON Twins**: Every page and article exposes `data.json`, `index.md` / `.md`, `Accept: text/markdown` negotiation, and `x-markdown-tokens`
- **Browser WebMCP (`navigator.modelContext`)**: Registers structured tools natively for WebMCP-enabled browser agents
- **Discovery Cards**: [`.well-known/mcp.json`](https://cryptocasinomedia.com/.well-known/mcp.json) · [`.well-known/agent.json`](https://cryptocasinomedia.com/.well-known/agent.json) · [`.well-known/ai-catalog.json`](https://cryptocasinomedia.com/.well-known/ai-catalog.json) · [`.well-known/api-catalog.json`](https://cryptocasinomedia.com/.well-known/api-catalog.json)

---

## 📄 License
MIT © [CryptoCasinoMedia](https://cryptocasinomedia.com)
