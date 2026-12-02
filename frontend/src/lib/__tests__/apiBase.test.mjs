import test from "node:test";
import assert from "node:assert/strict";

import {
  DEFAULT_API_URL,
  DEFAULT_WS_URL,
  resolveApiBaseUrl,
  resolveWsBaseUrl,
} from "../api.ts";

test("resolveApiBaseUrl handles same-origin, explicit empty string, explicit URL, and default", () => {
  assert.equal(resolveApiBaseUrl("same-origin"), "");
  assert.equal(resolveApiBaseUrl("  SAME-ORIGIN  "), "");
  assert.equal(resolveApiBaseUrl(""), "");
  assert.equal(resolveApiBaseUrl("   "), "");
  assert.equal(resolveApiBaseUrl("https://twinscan.example.com"), "https://twinscan.example.com");
  assert.equal(resolveApiBaseUrl("https://twinscan.example.com///"), "https://twinscan.example.com");
  assert.equal(resolveApiBaseUrl("http://localhost:8000"), "http://localhost:8000");
  assert.equal(resolveApiBaseUrl(undefined), DEFAULT_API_URL);
  assert.equal(resolveApiBaseUrl(undefined), "http://localhost:8000");
});

test("resolveWsBaseUrl handles same-origin browser/SSR, explicit URL, and default", () => {
  assert.equal(resolveWsBaseUrl(undefined), DEFAULT_WS_URL);
  assert.equal(resolveWsBaseUrl(undefined), "ws://localhost:8000");
  assert.equal(resolveWsBaseUrl("wss://ws.example.com/"), "wss://ws.example.com");

  // Browser https -> wss, http -> ws
  assert.equal(
    resolveWsBaseUrl("same-origin", { protocol: "https:", host: "twinscan-web.up.railway.app" }),
    "wss://twinscan-web.up.railway.app"
  );
  assert.equal(
    resolveWsBaseUrl("", { protocol: "http:", host: "localhost:3000" }),
    "ws://localhost:3000"
  );

  // SSR safety when window / location is unavailable
  assert.equal(resolveWsBaseUrl("same-origin", null), "");
  assert.equal(resolveWsBaseUrl("same-origin"), "");
});
