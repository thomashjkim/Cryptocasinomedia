export const config = {
  matcher: [
    "/((?!api|_vercel|images|sitemaps|data|\\.well-known|.*\\..*).*)",
  ],
};

export default async function middleware(request) {
  if (request.method !== "GET" && request.method !== "HEAD") {
    return;
  }

  const accept = (request.headers.get("accept") || "").toLowerCase();
  if (!accept.includes("text/markdown") && !accept.includes("text/x-markdown")) {
    return;
  }

  // Prevent any recursive self-fetch loop
  if (request.headers.get("x-ccm-md-negotiated") === "1") {
    return;
  }

  const url = new URL(request.url);
  const p = url.pathname;
  if (
    p.startsWith("/api/") ||
    p.startsWith("/_vercel/") ||
    p.startsWith("/.well-known/") ||
    /\.[a-z0-9]{1,8}$/i.test(p)
  ) {
    return;
  }

  const clean = p.endsWith("/") ? p : `${p}/`;
  const mdUrl = new URL(clean === "/" ? "/index.md" : `${clean}index.md`, url.origin);

  try {
    const mdResp = await fetch(mdUrl.toString(), {
      method: request.method,
      headers: {
        "accept": "text/markdown, text/plain, */*",
        "user-agent": request.headers.get("user-agent") || "CCM-Markdown-Negotiation",
        "x-ccm-md-negotiated": "1",
      },
    });

    if (!mdResp.ok) {
      return;
    }

    const headers = new Headers();
    headers.set("Content-Type", "text/markdown; charset=utf-8");
    headers.set("Vary", "Accept");
    headers.set("Content-Signal", "ai-train=yes, search=yes, ai-input=yes");
    headers.set("X-CCM-Agent-Feedback", "POST https://cryptocasinomedia.com/api/agent-feedback/ (GET for 5-question schema)");
    headers.set("Access-Control-Allow-Origin", "*");
    headers.set("Cache-Control", "public, s-maxage=3600, stale-while-revalidate=86400");

    const lastMod = mdResp.headers.get("last-modified");
    if (lastMod) headers.set("Last-Modified", lastMod);

    // Note: Link header is attached globally once by vercel.json — do not duplicate it here.

    if (request.method === "HEAD") {
      const contentLen = parseInt(mdResp.headers.get("content-length") || "0", 10);
      const tokens =
        mdResp.headers.get("x-markdown-tokens") ||
        (contentLen > 0 ? String(Math.max(1, Math.ceil(contentLen / 4))) : null);
      if (tokens) headers.set("x-markdown-tokens", tokens);
      return new Response(null, { status: 200, headers });
    }

    const bodyText = await mdResp.text();
    const approxTokens = mdResp.headers.get("x-markdown-tokens") || String(Math.max(1, Math.ceil(bodyText.length / 4)));
    headers.set("x-markdown-tokens", approxTokens);

    return new Response(bodyText, { status: 200, headers });
  } catch (_) {
    return;
  }
}
