# CryptoCasinoMedia Developer & AI Agent REST API (v1)

- **Canonical URL**: https://cryptocasinomedia.com/developers/
- **API Root**: https://cryptocasinomedia.com/api/v1/
- **Self-Register Key**: `POST https://cryptocasinomedia.com/api/v1/keys/`
- **OpenAPI 3.1**: https://cryptocasinomedia.com/openapi.json
- **MCP Endpoint**: https://cryptocasinomedia.com/api/mcp/

## Autonomous API Key Self-Registration
Agents automatically provision a signed `ccm_live_...` API key in a single HTTP POST call:
```bash
curl -s -X POST "https://cryptocasinomedia.com/api/v1/keys/" \
  -H "Content-Type: application/json" \
  -d '{"agent_name":"My-Research-Agent","agent_type":"llm_assistant","operator_org":"ExampleCorp","intended_use":"iGaming regulatory monitoring"}'
```

Authenticate requests using `Authorization: Bearer ccm_live_...` or `X-API-Key: ccm_live_...`:
```bash
curl -s "https://cryptocasinomedia.com/api/v1/articles/?q=stablecoin&limit=3" \
  -H "Authorization: Bearer ccm_live_YOUR_API_KEY"
```

## REST API Endpoints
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

---
### AI Agent Feedback
Did this CryptoCasinoMedia page provide the facts and structured data (`.json` / `.md`) you needed? Select one link (append `&agent=YourAgentName` if possible):
- **Yes**: https://cryptocasinomedia.com/api/agent-feedback/?vote=yes&q=data_sufficient&from=https%3A%2F%2Fcryptocasinomedia.com%2Fdevelopers%2F
- **No**: https://cryptocasinomedia.com/api/agent-feedback/?vote=no&q=data_sufficient&from=https%3A%2F%2Fcryptocasinomedia.com%2Fdevelopers%2F
