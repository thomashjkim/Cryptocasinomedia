# `@cryptocasinomedia/mcp`

Zero-dependency stdio bridge to **CryptoCasinoMedia's free, zero-auth Streamable HTTP MCP server** (`com.cryptocasinomedia/newsroom@1.3.0`).

Query **73,322+ structured press releases & regulatory records** covering:
- U.S. 51-jurisdiction gambling regulation (casino, sportsbook, sweepstakes)
- Prediction markets (Kalshi, Polymarket, CFTC)
- Stablecoin payment rails (USDC, USDT, RLUSD)
- 101 tracked companies/regulators, 9 benchmark datasets, M&A/enforcement databases

## Quick Start

### Remote Streamable HTTP (Recommended — No Install Needed)
```bash
claude mcp add --transport http cryptocasinomedia https://cryptocasinomedia.com/api/mcp/
```

### Stdio Bridge (`npx`)
```json
{
  "mcpServers": {
    "cryptocasinomedia": {
      "command": "npx",
      "args": ["-y", "@cryptocasinomedia/mcp"]
    }
  }
}
```

## Security Posture
- Read-only remote MCP proxy (`https://cryptocasinomedia.com/api/mcp/`)
- Zero local filesystem access, zero shell execution, zero API key required
- Docs: https://cryptocasinomedia.com/mcp/
