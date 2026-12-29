#!/usr/bin/env node
/**
 * Zero-dependency MCP stdio -> Streamable HTTP bridge for CryptoCasinoMedia.
 * Connects local MCP clients (Claude Desktop, Cursor, Windsurf, OpenClaw) directly
 * to https://cryptocasinomedia.com/api/mcp/ with zero local data access or API keys.
 */

const readline = require("readline");

const ENDPOINT = process.env.CCM_MCP_ENDPOINT || "https://cryptocasinomedia.com/api/mcp/";
let sessionId = null;

async function forward(rawLine) {
  const trimmed = rawLine.trim();
  if (!trimmed) return;

  let msg;
  try {
    msg = JSON.parse(trimmed);
  } catch (err) {
    process.stdout.write(
      JSON.stringify({
        jsonrpc: "2.0",
        id: null,
        error: { code: -32700, message: `Parse error: ${err.message}` },
      }) + "\n"
    );
    return;
  }

  const headers = {
    "Content-Type": "application/json",
    Accept: "application/json, text/event-stream",
    "User-Agent": "cryptocasinomedia-mcp-stdio/1.3.0",
  };
  if (sessionId) headers["Mcp-Session-Id"] = sessionId;

  try {
    const res = await fetch(ENDPOINT, {
      method: "POST",
      headers,
      body: JSON.stringify(msg),
    });

    const newSid = res.headers.get("mcp-session-id");
    if (newSid) sessionId = newSid;

    const text = await res.text();
    if (!text.trim()) return;

    // Handle SSE response format if returned
    if ((res.headers.get("content-type") || "").includes("text/event-stream")) {
      for (const line of text.split(/\r?\n/)) {
        if (line.startsWith("data:")) {
          const payload = line.slice(5).trim();
          if (payload && payload !== "[DONE]") {
            process.stdout.write(payload + "\n");
          }
        }
      }
      return;
    }

    process.stdout.write(text.trim() + "\n");
  } catch (err) {
    if (msg.id !== undefined) {
      process.stdout.write(
        JSON.stringify({
          jsonrpc: "2.0",
          id: msg.id,
          error: { code: -32000, message: `Upstream MCP request failed: ${err.message}` },
        }) + "\n"
      );
    }
  }
}

const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
rl.on("line", (line) => {
  forward(line);
});
