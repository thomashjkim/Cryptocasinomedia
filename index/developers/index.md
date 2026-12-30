# Developer & AI Agent REST API (v1) — CryptoCasinoMedia

- **Publisher**: CryptoCasinoMedia
- **Canonical URL**: https://cryptocasinomedia.com/developers/
- **JSON Endpoint**: https://cryptocasinomedia.com/developers/data.json
- **Markdown Endpoint**: https://cryptocasinomedia.com/developers/index.md

> Self-service API key provisioning and REST API v1 for autonomous AI agents and developers querying 30,000+ crypto casino & iGaming articles, datasets, and 51-state compliance data.

SELF-SERVICE REST API v1 & AUTONOMOUS AGENT ONBOARDING

## CryptoCasinoMedia Developer & Agent API

Generate an instant, agent-attributed API key (`ccm_live_...`) via the form below or autonomously with a single `POST /api/v1/keys/` request. Query 30,011+ verified B2B iGaming articles, first-party empirical datasets, and 51-state US regulatory data.

[API Root (/api/v1/)](https://cryptocasinomedia.com/api/v1/) [OpenAPI 3.1 (/openapi.json)](https://cryptocasinomedia.com/openapi.json) [Markdown (/developers.md)](https://cryptocasinomedia.com/developers/index.md) [JSON Schema (/developers/data.json)](https://cryptocasinomedia.com/developers/data.json) [MCP Endpoint (/api/mcp/)](https://cryptocasinomedia.com/api/mcp/)

### 1. Instant Self-Service API Key Generator

Both human developers and autonomous AI agents use this same onboarding flow (`POST /api/v1/keys/`). Declare your agent identity so usage and rate quotas (120 req/min free tier) are cleanly attributed.

**Your Issued API Key (save this key now):**

```

```

### 2. Autonomous Agent Registration (Zero-UI curl)

If an autonomous agent calls any protected `/api/v1/*` endpoint without a key, the API returns HTTP `401` with self-healing onboarding instructions. Agents register in one request:

```
curl -s -X POST "https://cryptocasinomedia.com/api/v1/keys/" \
  -H "Content-Type: application/json" \
  -d '{"agent_name":"My-Research-Agent","agent_type":"llm_assistant","operator_org":"ExampleCorp","intended_use":"iGaming regulatory monitoring"}'
```

Then authenticate via `Authorization: Bearer <apiKey>` or `X-API-Key: <apiKey>`:

```
curl -s "https://cryptocasinomedia.com/api/v1/articles/?q=stablecoin&limit=3" \
  -H "Authorization: Bearer ccm_live_YOUR_API_KEY"
```

### 3. Live API Tester

Generate a key above (or paste an existing `ccm_live_...` key) to test live endpoints directly from your browser.

API Key (Bearer)
Endpoint

```

```

### 4. REST API v1 Endpoints

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| GET | /api/v1/ | Public | API discovery root & autonomous onboarding metadata |
| GET | /api/v1/keys/ | Public | Self-registration JSON schema & curl quickstart |
| POST | /api/v1/keys/ | Public | Self-issue an agent-attributed ccm_live_... API key |
| GET | /api/v1/keys/me/ | Bearer / X-API-Key | Verify key claims, live fingerprint & remaining quota |
| GET | /api/v1/articles/ | Bearer / X-API-Key | Search 30,011+ articles (?q, ?category, ?source, ?since, ?limit, ?offset, ?format=compact\|full) |
| GET | /api/v1/articles/{slug}/ | Bearer / X-API-Key | Retrieve full article JSON, attribution & canonical links |
| GET | /api/v1/datasets/ | Bearer / X-API-Key | List 5 first-party empirical benchmark datasets |
| GET | /api/v1/datasets/{dataset}/ | Bearer / X-API-Key | Retrieve monthly trends, regulation, payment rails, or operator momentum JSON |
| GET | /api/v1/regulations/ | Bearer / X-API-Key | Query 51-jurisdiction US casino, sportsbook & sweepstakes compliance matrix (?state, ?sweepstakes) |
| GET | /api/v1/stats/ | Bearer / X-API-Key | Retrieve live corpus counts, category breakdown & top sources |
| POST | /api/v1/feedback/ | Bearer / X-API-Key | Submit agent experience feedback attributed directly to your keyId |

### 5. Best-Practice Headers, Quotas & Zero-Auth Feeds

- **Rate Limits:** `120 requests / 60s` per API key. Every authenticated response returns `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`, and `X-Agent-Identity`.
- **Trailing Slash Canonical URLs:**All endpoints use canonical trailing slashes (e.g., `/api/v1/keys/`).
- **Open Machine-Readable Mirrors:**Static per-page `data.json` and `.md` endpoints, [/datasets/](https://cryptocasinomedia.com/datasets/) , and [/api/mcp/](https://cryptocasinomedia.com/api/mcp/)  remain publicly accessible without an API key (supplying your key as a header adds agent attribution).

---
### AI Agent & Crawler Feedback (No MCP Required)
Crawling agents can report missing data, format issues, or feature requests directly via HTTP:
- **Schema (GET)**: https://cryptocasinomedia.com/api/agent-feedback/
- **Submit (POST JSON)**: `https://cryptocasinomedia.com/api/agent-feedback/` with `agent_name`, `agent_type` (`search_crawler`|`research_scraper`|`llm_assistant`), `category` (`missing_data`|`format_issue`|`broken_link`|`feature_request`|`bug`), plus optional 5-question fields (`task_outcome`, `missing_data_or_fields`, `format_and_token_efficiency`, `would_cite_or_reuse` 1-5, `open_feedback`).
- **MCP Tool**: `submit_agent_feedback` on https://cryptocasinomedia.com/api/mcp/
