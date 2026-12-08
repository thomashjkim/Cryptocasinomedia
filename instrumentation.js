"use strict";

const OTEL_REGISTERED_SYMBOL = Symbol.for("cryptocasinomedia.otel.registered");
const REDACTED_REQUEST_ATTRIBUTES = ["http.user_agent", "http.referer"];

let registrationPromise = null;

/**
 * Strips unbounded request header attributes that @vercel/otel attaches to root spans.
 * Client identification is recorded separately via the fixed `vercel.rpc.client.name` vocabulary.
 */
class RedactRequestHeadersSpanProcessor {
  onStart(span) {
    if (span && span.attributes) {
      for (const key of REDACTED_REQUEST_ATTRIBUTES) {
        delete span.attributes[key];
      }
    }
  }

  onEnd() {}

  forceFlush() {
    return Promise.resolve();
  }

  shutdown() {
    return Promise.resolve();
  }
}

/**
 * Registers OpenTelemetry once per runtime using dynamic import of @vercel/otel
 * (which is ESM-only) and AlwaysOn sampling so Vercel collects every MCP span.
 */
async function register() {
  if (globalThis[OTEL_REGISTERED_SYMBOL]) {
    return;
  }
  if (!registrationPromise) {
    registrationPromise = (async () => {
      if (globalThis[OTEL_REGISTERED_SYMBOL]) {
        return;
      }
      const { registerOTel } = await import("@vercel/otel");
      globalThis[OTEL_REGISTERED_SYMBOL] = true;
      registerOTel({
        serviceName: process.env.VERCEL_PROJECT_NAME || "cryptocasinomedia",
        traceSampler: "always_on",
        spanProcessors: [new RedactRequestHeadersSpanProcessor(), "auto"],
      });
    })().catch((err) => {
      registrationPromise = null;
      throw err;
    });
  }
  return registrationPromise;
}

register().catch(() => {});

module.exports = {
  register,
  RedactRequestHeadersSpanProcessor,
};
