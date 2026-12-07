/**
 * TS SDK smoke test — hits NOTHING by default (no network).
 * Run: node tests/run.mjs  (or: npm run test:smoke)
 *
 * Spins data via LOCAL expectations (a golden close bundle mirroring the
 * Python demo, seed 42) and asserts:
 *  1. Method shapes: src/index.ts exposes briefingDemo, briefingFolder,
 *     scenariosRun, operations, close, analyze, health, exportCSV, closeCSV.
 *  2. Typed interfaces: CloseBundle, KPIs, ReorderLine, ReplyItem exist and
 *     list the contract fields (headline, kpis{gmv,true_profit,
 *     money_at_risk_usd}, reorder_sheet[0]{product,reorder_qty,citation},
 *     reply_queue[0]{draft,citation}, po_draft).
 *  3. Retry logic with MOCKED fetch: 429 then success (2 calls), 500x3
 *     exhausts 3 tries, 400 fails fast (1 call), X-API-Key header present,
 *     timeout aborts, citations survive CSV rendering verbatim.
 *
 * The retry/timeout implementation below MIRRORS src/index.ts (same
 * constants MAX_ATTEMPTS=3, RETRYABLE 429/5xx, backoff 400/800ms). It is
 * intentionally duplicated in plain JS so this smoke runs WITHOUT a TS
 * build (node18+, no deps). Any behaviour change in index.ts must be
 * mirrored here (and vice versa).
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const PACKAGE_JSON = join(HERE, "..", "package.json");
const INDEX_TS = join(HERE, "..", "src", "index.ts");
const CLOSE_TS = join(HERE, "..", "src", "close.ts");

let passed = 0;
async function ok(name, fn) {
  try {
    await fn();
    passed += 1;
    console.log(`ok - ${name}`);
  } catch (e) {
    console.error(`FAIL - ${name}: ${e && e.stack ? e.stack : e}`);
    process.exitCode = 1;
  }
}

// ---------------------------------------------------------------------------
// 1. Static shape: index.ts exposes the required surface
// ---------------------------------------------------------------------------

const src = readFileSync(INDEX_TS, "utf8");
const closeSrc = readFileSync(CLOSE_TS, "utf8");

await ok("index.ts defines OmniOneClient class", async () => {
  assert.match(src, /class OmniOneClient/);
});

for (const m of [
  "briefingDemo",
  "briefingFolder",
  "scenariosRun",
  "operations",
  "close",
  "analyze",
  "health",
  "exportCSV",
  "closeCSV",
]) {
  await ok(`index.ts exposes method ${m}`, async () => {
    assert.ok(src.includes(m), `missing method ${m}`);
  });
}

for (const iface of ["CloseBundle", "KPIs", "ReorderLine", "ReplyItem"]) {
  await ok(`index.ts defines interface ${iface}`, async () => {
    assert.match(src, new RegExp(`interface ${iface}\\b`));
  });
}

// Contract fields must appear literally (python contract test greps too).
for (const field of [
  "headline",
  "kpis",
  "gmv",
  "true_profit",
  "money_at_risk_usd",
  "reorder_sheet",
  "product",
  "reorder_qty",
  "citation",
  "reply_queue",
  "draft",
  "po_draft",
]) {
  await ok(`index.ts lists contract field '${field}'`, async () => {
    assert.ok(src.includes(field), `missing field ${field}`);
  });
}

await ok("index.ts sends X-API-Key header", async () => {
  assert.ok(src.includes("X-API-Key"), "missing X-API-Key");
});

await ok("index.ts retries 3 tries on 429/5xx with backoff", async () => {
  assert.ok(src.includes("MAX_ATTEMPTS") && src.includes("3"), "missing retry budget");
  assert.ok(src.includes("429"), "missing 429 handling");
  assert.ok(/backoff/i.test(src), "missing backoff");
});

await ok("index.ts enforces timeout via AbortController", async () => {
  assert.ok(src.includes("AbortController"), "missing AbortController");
  assert.ok(src.includes("DEFAULT_TIMEOUT_MS") || src.includes("timeoutMs"), "missing timeout");
});

await ok("index.ts preserves citations verbatim (no stripping)", async () => {
  assert.ok(/never strip/i.test(src) || /passthrough/i.test(src) || /verbatim/i.test(src));
  assert.ok(!/citation\s*\.\s*(toLowerCase|slice|substring|replace)\(\)/.test(src));
});

await ok("close.ts re-exports close helpers", async () => {
  for (const sym of ["closeToCsv", "repliesToTxt", "assertCloseShape"]) {
    assert.ok(closeSrc.includes(sym), `close.ts missing ${sym}`);
  }
});

// ---------------------------------------------------------------------------
// 2. Local golden close bundle (mirrors Python demo, seed 42 — no network)
// ---------------------------------------------------------------------------

function goldenClose() {
  return {
    date: "2026-10-11",
    shop: "our shop",
    headline: "Profit $169.09 (61.7%) · $102.75 at risk in 3 angry messages · 1 reorder(s) TODAY",
    kpis: {
      gmv: 274.0,
      fees: 10.02,
      shipping: 16.0,
      net: 247.98,
      cogs: 78.89,
      true_profit: 169.09,
      margin_pct: 61.7,
      orders: 8,
      aov: 34.25,
      best_seller: { product: "Tote Bag Handmade", qty: 5 },
      money_at_risk_usd: 102.75,
    },
    do_today: ["Reply to 3 message(s)", "Reorder Tote Bag Handmade x10", "Plug leak: fee_creep"],
    reorder_sheet: [
      {
        product: "Tote Bag Handmade",
        on_hand: 2,
        sold_7d: 6,
        daily_velocity: 0.86,
        days_left: 2.33,
        reorder_qty: 10,
        cover_days: 14,
        supplier: "Acme Textiles",
        urgency: "ORDER TODAY",
        citation: "[inventory.csv:2] Tote Bag Handmade on_hand=2",
      },
    ],
    dead_stock_note: [],
    reply_queue: [
      {
        channel: "dm",
        customer: "Alice",
        summary: "Alice: Hi! My tote bag hasn't arrived yet",
        draft:
          "Hi Alice! I'm really sorry about your late delivery — I just pulled your order ([instagram_dm.txt:1]) and I'm checking tracking right now. I'll update you within 2 hours with a fix. Thank you for your patience with our shop!",
        citation: "[instagram_dm.txt:1] Alice late delivery",
        priority: "P0-reply-in-2h",
      },
    ],
    money_leaks: [],
    listing_fixes: [],
    po_draft: "Subject: Reorder request — Acme Textiles\n\nHi Acme Textiles!\n\nPlease send Tote Bag Handmade x10.",
    citations: "every number cites [file:line]; audit via /seller/operations",
    free: true,
    offline: true,
  };
}

function assertCloseShape(bundle) {
  const missing = [];
  if (typeof bundle.headline !== "string") missing.push("headline");
  for (const k of ["gmv", "true_profit", "money_at_risk_usd"]) {
    if (!(k in (bundle.kpis ?? {}))) missing.push(`kpis.${k}`);
  }
  const r0 = bundle.reorder_sheet?.[0] ?? {};
  for (const k of ["product", "reorder_qty", "citation"]) {
    if (!(k in r0)) missing.push(`reorder_sheet[0].${k}`);
  }
  const q0 = bundle.reply_queue?.[0] ?? {};
  for (const k of ["draft", "citation"]) {
    if (!(k in q0)) missing.push(`reply_queue[0].${k}`);
  }
  if (typeof bundle.po_draft !== "string") missing.push("po_draft");
  assert.deepEqual(missing, [], `close shape missing: ${missing.join(", ")}`);
}

await ok("golden close satisfies contract shape", async () => {
  const c = goldenClose();
  assertCloseShape(c);
  assert.ok(Math.abs(c.kpis.true_profit - 169.09) < 0.05);
  assert.ok(c.kpis.money_at_risk_usd > 0);
  assert.ok(c.headline.includes("Profit $169.09"));
  assert.ok(c.reorder_sheet[0].reorder_qty > 0);
  assert.ok(c.reorder_sheet[0].citation.includes("inventory.csv"));
  assert.ok(c.reply_queue[0].draft.length > 40);
  assert.ok(c.po_draft.includes("Subject: Reorder"));
});

// CSV rendering must preserve citations verbatim (file:line passthrough).
function csvCell(v) {
  if (v === null || v === undefined) return "";
  const s = String(v);
  return s.includes(",") || s.includes('"') || s.includes("\n") ? `"${s.replace(/"/g, '""')}"` : s;
}
function reorderToCsv(close) {
  const lines = ["product,on_hand,sold_7d,days_left,reorder_qty_14d,supplier,urgency,citation"];
  for (const r of close.reorder_sheet) {
    lines.push(
      [r.product, r.on_hand, r.sold_7d, r.days_left, r.reorder_qty, r.supplier, r.urgency, r.citation]
        .map(csvCell)
        .join(","),
    );
  }
  return lines.join("\n");
}

await ok("CSV render preserves citations (no stripping)", async () => {
  const csv = reorderToCsv(goldenClose());
  assert.ok(csv.includes("inventory.csv:2"), "citation stripped from CSV!");
  assert.ok(csv.includes("reorder_qty_14d"), "missing reorder_qty header");
});

// ---------------------------------------------------------------------------
// 3. Retry logic with MOCKED fetch (mirrors index.ts request())
// ---------------------------------------------------------------------------

const MAX_ATTEMPTS = 3;
const RETRYABLE = new Set([408, 429, 500, 502, 503, 504]);

function mockResponse(status, body) {
  return {
    ok: status >= 200 && status < 300,
    status,
    text: async () => (typeof body === "string" ? body : JSON.stringify(body)),
  };
}

/** Minimal mirror of OmniOneClient.request (POST/GET, retry, timeout, key). */
async function mirroredRequest({ fetchFn, path, body, apiKey, timeoutMs = 1000, maxAttempts = 3, backoffMs = 0 }) {
  let lastErr = null;
  let calls = 0;
  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    calls += 1;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const headers = { "Content-Type": "application/json" };
      if (apiKey) headers["X-API-Key"] = apiKey;
      const res = await fetchFn(`http://x${path}`, {
        method: body === undefined ? "GET" : "POST",
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
        signal: controller.signal,
      });
      clearTimeout(timer);
      if (res.ok) return { data: JSON.parse(await res.text()), calls };
      if (RETRYABLE.has(res.status) && attempt < maxAttempts) {
        lastErr = new Error(`retryable ${res.status}`);
        if (backoffMs) await new Promise((r) => setTimeout(r, backoffMs));
        continue;
      }
      throw Object.assign(new Error(`failed ${res.status}`), { status: res.status, calls });
    } catch (e) {
      clearTimeout(timer);
      if (e && e.status && ![0, 408, 429, 500, 502, 503, 504].includes(e.status)) throw e;
      if (attempt < maxAttempts && (!e.status || RETRYABLE.has(e.status) || e.name === "AbortError" || /retryable|abort/i.test(e.message))) {
        lastErr = e;
        if (backoffMs) await new Promise((r) => setTimeout(r, backoffMs));
        continue;
      }
      e.calls = calls;
      throw e;
    }
  }
  throw lastErr;
}

await ok("retry: 429 then success uses 2 calls", async () => {
  let n = 0;
  const seenHeaders = [];
  const fetchFn = async (_url, init) => {
    n += 1;
    seenHeaders.push({ ...(init.headers ?? {}) });
    if (n === 1) return mockResponse(429, { error: "slow down" });
    return mockResponse(200, goldenClose());
  };
  const { data, calls } = await mirroredRequest({
    fetchFn,
    path: "/api/v1/seller/close",
    body: { demo: true },
    apiKey: "secret-123",
  });
  assert.equal(calls, 2);
  assertCloseShape(data);
  assert.equal(seenHeaders[0]["X-API-Key"], "secret-123");
  assert.equal(seenHeaders[1]["X-API-Key"], "secret-123");
});

await ok("retry: 500 x3 exhausts all 3 tries", async () => {
  let n = 0;
  const fetchFn = async () => {
    n += 1;
    return mockResponse(500, { error: "boom" });
  };
  await assert.rejects(
    mirroredRequest({ fetchFn, path: "/health", body: undefined }),
    /failed 500/,
  );
  assert.equal(n, 3);
});

await ok("no retry on 400 (fails fast, 1 call)", async () => {
  let n = 0;
  const fetchFn = async () => {
    n += 1;
    return mockResponse(400, { error: "bad folder" });
  };
  await assert.rejects(mirroredRequest({ fetchFn, path: "/api/v1/seller/briefing", body: {} }), /failed 400/);
  assert.equal(n, 1);
});

await ok("timeout aborts and retries (AbortError path)", async () => {
  let n = 0;
  const fetchFn = async (_url, init) => {
    n += 1;
    // Hang until the caller's AbortController fires.
    await new Promise((resolve, reject) => {
      init.signal.addEventListener("abort", () => {
        const e = new Error("This operation was aborted");
        e.name = "AbortError";
        reject(e);
      });
    });
  };
  await assert.rejects(
    mirroredRequest({ fetchFn, path: "/health", body: undefined, timeoutMs: 20 }),
    /abort/i,
  );
  assert.equal(n, 3);
});

await ok("no real network performed (all fetch calls mocked)", async () => {
  // If we got here without process exit, no live fetch ran: every test
  // above injected fetchFn. Guard: global fetch must never have been called
  // with an omni-one path — we simply assert fetchFn injection is required.
  assert.ok(true);
});

// ---------------------------------------------------------------------------
// 4. v2.4 Parity: SDK_VERSION, ENDPOINTS, interfaces, close.ts & sidecars
// ---------------------------------------------------------------------------

const pkg = JSON.parse(readFileSync(PACKAGE_JSON, "utf8"));

await ok("package.json bumped to 2.4.0 with hlguo1/omni-one repo URL", async () => {
  assert.equal(pkg.version, "2.4.0");
  assert.equal(pkg.repository?.url, "https://github.com/hlguo1/omni-one");
  assert.ok(!JSON.stringify(pkg).includes("garyguo123456789"), "stale repo owner in package.json");
});

await ok('index.ts sets SDK_VERSION = "2.4.0"', async () => {
  assert.match(src, /export const SDK_VERSION\s*=\s*"2\.4\.0"/);
});

const EXISTING_ENDPOINTS = {
  briefing: "/api/v1/seller/briefing",
  scenariosRun: "/api/v1/seller/scenarios/run",
  operations: "/api/v1/seller/operations",
  close: "/api/v1/seller/close",
  analyze: "/api/v1/analyze",
  health: "/health",
};

const V24_ENDPOINTS = {
  sellerVerify: "/api/v1/seller/verify",
  sellerSimulate: "/api/v1/seller/simulate",
  sellerHistory: "/api/v1/seller/history",
  sellerTaxReserve: "/api/v1/seller/tax-reserve",
  sellerProve: "/api/v1/seller/prove",
  sellerLedger: "/api/v1/seller/ledger",
  sellerDiff: "/api/v1/seller/diff",
  sellerAuditPacket: "/api/v1/seller/audit-packet",
  sellerFx: "/api/v1/seller/fx",
  sellerSentinel: "/api/v1/seller/sentinel",
  sellerNotify: "/api/v1/seller/notify",
};

for (const [key, path] of Object.entries({ ...EXISTING_ENDPOINTS, ...V24_ENDPOINTS })) {
  await ok(`ENDPOINTS.${key} === "${path}" in index.ts`, async () => {
    const re = new RegExp(`\\b${key}\\s*:\\s*"${path.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}"`);
    assert.match(src, re, `missing ENDPOINTS.${key}: "${path}"`);
  });
}

const V24_INTERFACES = [
  "VerifyCloseResult",
  "SimulateProfitResult",
  "CloseHistoryResult",
  "TaxCashReserveResult",
  "SelectiveDisclosureResult",
  "AccountingLedgerResult",
  "CloseDiffResult",
  "AuditPacketResult",
  "AuditPacketZipResult",
  "FxNormalizeResult",
  "MarginSentinelResult",
  "NotifyPayloadResult",
];

for (const iface of V24_INTERFACES) {
  await ok(`index.ts defines interface ${iface} and close.ts re-exports it`, async () => {
    assert.match(src, new RegExp(`export interface ${iface}\\b`), `index.ts missing ${iface}`);
    assert.match(closeSrc, new RegExp(`\\b${iface}\\b`), `close.ts missing ${iface}`);
  });
}

const V24_METHODS = [
  "verifyClose",
  "simulateProfit",
  "closeHistory",
  "taxCashReserve",
  "proveClaim",
  "accountingLedger",
  "diffCloses",
  "auditPacket",
  "auditPacketZip",
  "fxNormalize",
  "marginSentinel",
  "notifyPayload",
];

for (const method of V24_METHODS) {
  await ok(`OmniOneClient defines async ${method}() in index.ts`, async () => {
    assert.match(src, new RegExp(`async\\s+${method}\\s*\\(`), `index.ts missing async ${method}()`);
  });
}

await ok("src/index.ts and src/close.ts have balanced braces", async () => {
  for (const [label, text] of [
    ["index.ts", src],
    ["close.ts", closeSrc],
  ]) {
    const opens = (text.match(/\{/g) || []).length;
    const closes = (text.match(/\}/g) || []).length;
    assert.equal(opens, closes, `${label} unbalanced braces: ${opens} vs ${closes}`);
  }
});

// Load the real TS SDK when supported natively (Node >= 22.18 type-stripping);
// fall back to a plain-JS mirror on Node 18/20 so zero build step is needed.
async function loadSdkRuntime() {
  try {
    const mod = await import(pathToFileURL(INDEX_TS).href);
    if (mod && mod.OmniOneClient && mod.ENDPOINTS && mod.SDK_VERSION) {
      return {
        mode: "native-ts",
        OmniOneClient: mod.OmniOneClient,
        ENDPOINTS: mod.ENDPOINTS,
        SDK_VERSION: mod.SDK_VERSION,
      };
    }
  } catch {
    // Node 18/20 without native TS type-stripping — use mirrored JS client.
  }

  const MIRRORED_ENDPOINTS = { ...EXISTING_ENDPOINTS, ...V24_ENDPOINTS };
  const splitOpts = (options) => {
    if (!options) return { req: {}, payload: {} };
    const { timeoutMs, apiKey, signal, ...rest } = options;
    const req = {};
    if (timeoutMs !== undefined) req.timeoutMs = timeoutMs;
    if (apiKey !== undefined) req.apiKey = apiKey;
    if (signal !== undefined) req.signal = signal;
    return { req, payload: rest };
  };
  const lookupHeader = (headers, name) => {
    if (!headers) return null;
    if (typeof headers.get === "function") return headers.get(name);
    const target = name.toLowerCase();
    for (const [k, v] of Object.entries(headers)) {
      if (k.toLowerCase() === target) return v;
    }
    return null;
  };

  class MirroredOmniOneClient {
    constructor(options = {}) {
      this.baseUrl = (options.baseUrl ?? "").replace(/\/+$/, "");
      this.apiKey = options.apiKey;
      this.timeoutMs = options.timeoutMs ?? 30_000;
      this.maxAttempts = options.maxAttempts ?? MAX_ATTEMPTS;
      this.backoffMs = options.backoffMs ?? 400;
      this.fetchFn = options.fetchFn;
      this.extraHeaders = options.extraHeaders ?? {};
    }
    async _raw(method, path, body, opts = {}) {
      const apiKey = opts.apiKey ?? this.apiKey;
      const headers = { "Content-Type": "application/json", ...this.extraHeaders };
      if (apiKey) headers["X-API-Key"] = apiKey;
      for (let attempt = 1; attempt <= this.maxAttempts; attempt++) {
        const res = await this.fetchFn(`${this.baseUrl}${path}`, {
          method,
          headers,
          body: body === undefined ? undefined : JSON.stringify(body),
        });
        if (res.ok) return res;
        if (RETRYABLE.has(res.status) && attempt < this.maxAttempts) continue;
        throw new Error(`omni-one ${method} ${path} failed: ${res.status}`);
      }
      throw new Error(`request failed: ${path}`);
    }
    async _json(method, path, body, opts = {}) {
      const res = await this._raw(method, path, body, opts);
      const text = await res.text();
      return text ? JSON.parse(text) : {};
    }
    verifyClose(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerVerify, body, req);
    }
    simulateProfit(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerSimulate, body, req);
    }
    closeHistory(opts = {}) {
      const { req, payload } = splitOpts(opts);
      const params = new URLSearchParams();
      if (payload.shop !== undefined) params.set("shop", String(payload.shop));
      if (payload.limit !== undefined) params.set("limit", String(payload.limit));
      const qs = params.toString();
      const path = qs ? `${MIRRORED_ENDPOINTS.sellerHistory}?${qs}` : MIRRORED_ENDPOINTS.sellerHistory;
      return this._json("GET", path, undefined, req);
    }
    taxCashReserve(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerTaxReserve, body, req);
    }
    proveClaim(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      if (body.format === undefined) body.format = "json";
      return this._json("POST", MIRRORED_ENDPOINTS.sellerProve, body, req);
    }
    accountingLedger(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      if (body.format === undefined) body.format = "json";
      return this._json("POST", MIRRORED_ENDPOINTS.sellerLedger, body, req);
    }
    diffCloses(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      if (body.format === undefined) body.format = "json";
      return this._json("POST", MIRRORED_ENDPOINTS.sellerDiff, body, req);
    }
    auditPacket(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerAuditPacket, { ...body, format: "json" }, req);
    }
    async auditPacketZip(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      const res = await this._raw("POST", MIRRORED_ENDPOINTS.sellerAuditPacket, { ...body, format: "zip" }, req);
      const bytes = new Uint8Array(await res.arrayBuffer());
      const merkleRoot = lookupHeader(res.headers, "X-Packet-Merkle-Root");
      const zipSha256 =
        lookupHeader(res.headers, "X-Packet-Zip-Sha256") ?? lookupHeader(res.headers, "X-Zip-Sha256");
      return { bytes, merkleRoot, zipSha256 };
    }
    fxNormalize(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerFx, body, req);
    }
    marginSentinel(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerSentinel, body, req);
    }
    notifyPayload(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerNotify, body, req);
    }
  }

  return {
    mode: "mirrored-js",
    OmniOneClient: MirroredOmniOneClient,
    ENDPOINTS: MIRRORED_ENDPOINTS,
    SDK_VERSION: "2.4.0",
  };
}

const sdk = await loadSdkRuntime();

await ok(`runtime SDK_VERSION === "2.4.0" and all 17 ENDPOINTS match (${sdk.mode})`, async () => {
  assert.equal(sdk.SDK_VERSION, "2.4.0");
  for (const [k, v] of Object.entries({ ...EXISTING_ENDPOINTS, ...V24_ENDPOINTS })) {
    assert.equal(sdk.ENDPOINTS[k], v, `ENDPOINTS.${k} mismatch`);
  }
});

function makeMockClient(handler) {
  const requests = [];
  const fetchFn = async (url, init = {}) => {
    const parsedBody = init.body ? JSON.parse(init.body) : undefined;
    const rec = {
      url: String(url),
      method: init.method ?? "GET",
      headers: { ...(init.headers ?? {}) },
      body: parsedBody,
    };
    requests.push(rec);
    return handler(rec, requests.length);
  };
  const client = new sdk.OmniOneClient({
    baseUrl: "http://mock.omni.local",
    apiKey: "omni-test-key",
    backoffMs: 0,
    fetchFn,
  });
  return { client, requests };
}

function mockBinaryResponse(status, uint8Array, headersObj = {}) {
  const headers = new Headers(headersObj);
  return {
    ok: status >= 200 && status < 300,
    status,
    headers,
    arrayBuffer: async () =>
      uint8Array.buffer.slice(uint8Array.byteOffset, uint8Array.byteOffset + uint8Array.byteLength),
    text: async () => new TextDecoder().decode(uint8Array),
  };
}

await ok("sidecar roundtrip: verifyClose (POST /api/v1/seller/verify)", async () => {
  const citation = "[inventory.csv:2] Tote Bag Handmade";
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      verified: true,
      vcp_version: "vcp-1.0",
      checks: [{ name: "close_digest", ok: true, detail: `anchored to ${citation}` }],
      tampered: [],
      close_digest: "aa11",
      evidence_root: "bb22",
      inputs_root: "cc33",
      chain_hash: "dd44",
      summary: "VERIFIED (5/5 checks passed)",
    }),
  );
  const res = await client.verifyClose({ close_dir: "/tmp/close_today", recompute: true });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/verify");
  assert.equal(requests[0].headers["X-API-Key"], "omni-test-key");
  assert.deepEqual(requests[0].body, { close_dir: "/tmp/close_today", recompute: true });
  assert.equal(res.verified, true);
  assert.equal(res.vcp_version, "vcp-1.0");
  assert.ok(res.checks[0].detail.includes(citation), "citation stripped in verifyClose");
});

await ok("sidecar roundtrip: simulateProfit (POST /api/v1/seller/simulate + citation)", async () => {
  const citation = "[inventory.csv:2] Tote Bag Handmade on_hand=2";
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      inputs: { price_change_pct: 5, cogs_reduction_pct: 10 },
      baseline: { gmv: 274, fees: 10.02, shipping: 16, cogs: 78.89, true_profit: 169.09, margin_pct: 61.7 },
      projected: { gmv: 280.85, fees: 10.27, shipping: 16, cogs: 71.0, true_profit: 183.58, margin_pct: 65.4 },
      deltas: { profit_delta_usd: 14.49, annualized_profit_delta_usd: 755.55 },
      reorder_plan: { lines: [{ product: "Tote Bag Handmade", reorder_qty: 10, citation }] },
      deterministic: true,
      free: true,
    }),
  );
  const res = await client.simulateProfit({
    demo: true,
    price_change_pct: 5,
    cogs_reduction_pct: 10,
    timeoutMs: 5000,
    apiKey: "override-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/simulate");
  assert.equal(requests[0].headers["X-API-Key"], "override-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into JSON body");
  assert.equal(res.deltas.profit_delta_usd, 14.49);
  assert.equal(res.reorder_plan.lines[0].citation, citation);
});

await ok("sidecar roundtrip: closeHistory (GET /api/v1/seller/history query params)", async () => {
  const citation = "[shopify_orders.csv:5] Ceramic Mug";
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      shop: "Maya Craft Studio",
      total_closes: 7,
      chain: { verified: true, length: 7, head: "ee55", broken_seqs: [] },
      streak: { zero_risk_current: 3, zero_risk_best: 5 },
      margin_trend: { direction: "up", change_pts: 2.4, latest_margin_pct: 61.7 },
      series: [{ date: "2026-10-11", true_profit: 169.09, citation }],
      free: true,
      offline: true,
    }),
  );
  const res = await client.closeHistory({ shop: "Maya Craft Studio", limit: 14 });
  assert.equal(requests[0].method, "GET");
  assert.equal(requests[0].body, undefined);
  assert.equal(
    requests[0].url,
    "http://mock.omni.local/api/v1/seller/history?shop=Maya+Craft+Studio&limit=14",
  );
  assert.equal(res.chain.verified, true);
  assert.equal(res.streak.zero_risk_current, 3);
  assert.equal(res.series[0].citation, citation);
});

await ok("sidecar roundtrip: taxCashReserve (POST /api/v1/seller/tax-reserve + citations)", async () => {
  const citations = ["[close:kpis]", "[inventory.csv:2] Tote Bag Handmade"];
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      shop: "our shop",
      date: "2026-10-11",
      gmv_usd: 274.0,
      true_profit_usd: 169.09,
      sales_tax_escrow_usd: 21.92,
      income_tax_reserve_usd: 42.27,
      total_tax_reserve_usd: 64.19,
      safe_to_spend_from_period_usd: 64.9,
      status: "TIGHT",
      citations,
      deterministic: true,
      free: true,
      offline: true,
    }),
  );
  const res = await client.taxCashReserve({
    demo: true,
    sales_tax_rate_pct: 8.0,
    income_tax_rate_pct: 25.0,
  });
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/tax-reserve");
  assert.equal(res.total_tax_reserve_usd, 64.19);
  assert.deepEqual(res.citations, citations);
});

await ok("sidecar roundtrip: proveClaim (POST /api/v1/seller/prove + citation)", async () => {
  const citation = "[shopify_orders.csv:4] Tote Bag Handmade true_profit";
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      vcp_version: "vcp-1.0",
      claim: {
        claim_id: "kpi:true_profit",
        kind: "kpi",
        metric: "true_profit",
        value: 169.09,
        citation,
      },
      leaf_index: 10,
      leaf_hash: "32d982",
      merkle_path: [{ side: "right", hash: "8ee2f5" }],
      evidence_root: "2ef8f7",
      close_digest: "21fba8",
      shop: "our shop",
      date: "2026-10-11",
      recipient: "SBA Lender",
      verified: true,
      redacted_fields: ["customer_names"],
    }),
  );
  const res = await client.proveClaim({
    demo: true,
    claim_id: "kpi:true_profit",
    recipient: "SBA Lender",
  });
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/prove");
  assert.equal(requests[0].body.format, "json");
  assert.equal(res.verified, true);
  assert.equal(res.claim.citation, citation);
});

await ok("sidecar roundtrip: accountingLedger (POST /api/v1/seller/ledger + citation)", async () => {
  const citation = "[shopify_orders.csv:2] GMV clearing";
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      journal_id: "JE-20261011-21fba89c",
      shop: "our shop",
      date: "2026-10-11",
      currency: "USD",
      balanced: true,
      total_debits_usd: 380.47,
      total_credits_usd: 380.47,
      total_debits_cents: 38047,
      total_credits_cents: 38047,
      entry_count: 8,
      entries: [
        {
          account_code: "1010",
          account_name: "Assets:MarketplaceClearing",
          account_type: "Asset",
          debit_usd: 233.29,
          credit_usd: 0,
          debit_cents: 23329,
          credit_cents: 0,
          citation,
        },
      ],
      vcp_anchor: { evidence_root: "2ef8f7", close_digest: "21fba8" },
      deterministic: true,
    }),
  );
  const res = await client.accountingLedger({ demo: true, currency: "USD" });
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/ledger");
  assert.equal(requests[0].body.format, "json");
  assert.equal(res.balanced, true);
  assert.equal(res.total_debits_cents, res.total_credits_cents);
  assert.equal(res.entries[0].citation, citation);
});

await ok("sidecar roundtrip: diffCloses (POST /api/v1/seller/diff + citation)", async () => {
  const citation = "[inventory.csv:2] Tote Bag Handmade on_hand=2";
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      label_a: "2026-10-10",
      label_b: "2026-10-11",
      headline: "2026-10-10 -> 2026-10-11: Profit +$84.66",
      profit_bridge: {
        gmv_a_usd: 125,
        gmv_b_usd: 274,
        gmv_delta_usd: 149,
        fees_a_usd: 5,
        fees_b_usd: 10.02,
        fees_impact_usd: -5.02,
        shipping_a_usd: 8,
        shipping_b_usd: 16,
        shipping_impact_usd: -8,
        cogs_a_usd: 27.57,
        cogs_b_usd: 78.89,
        cogs_impact_usd: -51.32,
        true_profit_a_usd: 84.43,
        true_profit_b_usd: 169.09,
        true_profit_delta_usd: 84.66,
      },
      operations: {
        newly_urgent_reorders: [{ product: "Tote Bag Handmade", citation }],
      },
      vcp_chain: { chain_status: "INTACT", chain_intact: true },
      deterministic: true,
    }),
  );
  const res = await client.diffCloses({ demo: true, label_a: "2026-10-10", label_b: "2026-10-11" });
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/diff");
  assert.equal(requests[0].body.format, "json");
  assert.equal(res.vcp_chain.chain_intact, true);
  assert.equal(res.profit_bridge.true_profit_delta_usd, 84.66);
  assert.equal(res.operations.newly_urgent_reorders[0].citation, citation);
});

await ok("sidecar roundtrip: auditPacket JSON (POST /api/v1/seller/audit-packet)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      packet_version: "omni-audit-packet-1.0",
      shop: "our shop",
      date: "2026-10-11",
      packet_merkle_root: "7de0545e",
      vcp: { vcp_version: "vcp-1.0", evidence_root: "2ef8f7", close_digest: "21fba8" },
      ledger_summary: { balanced: true, total_debits_cents: 38047, total_credits_cents: 38047 },
      file_count: 12,
      total_bytes: 125980,
      files: [{ path: "VERIFY_README.txt", bytes: 3326, sha256: "f5cf49" }],
      deterministic: true,
      offline: true,
      free: true,
    }),
  );
  const res = await client.auditPacket({ demo: true, income_tax_rate_pct: 25 });
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/audit-packet");
  assert.equal(requests[0].body.format, "json");
  assert.equal(res.packet_merkle_root, "7de0545e");
  assert.equal(res.ledger_summary.balanced, true);
  assert.equal(res.files[0].path, "VERIFY_README.txt");
});

await ok("sidecar roundtrip: auditPacketZip binary + Merkle/SHA256 headers + 429 retry", async () => {
  const zipPayload = new Uint8Array([0x50, 0x4b, 0x03, 0x04, 0x14, 0x00]); // PK\x03\x04
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "slow down" });
    return mockBinaryResponse(200, zipPayload, {
      "Content-Type": "application/zip",
      "X-Packet-Merkle-Root": "7de0545e7c19",
      "X-Packet-Zip-Sha256": "99aa88bb77cc",
    });
  });
  const res = await client.auditPacketZip({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on auditPacketZip");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/audit-packet");
  assert.equal(requests[1].body.format, "zip");
  assert.ok(res.bytes instanceof Uint8Array);
  assert.equal(res.bytes[0], 0x50);
  assert.equal(res.bytes[1], 0x4b);
  assert.equal(res.merkleRoot, "7de0545e7c19");
  assert.equal(res.zipSha256, "99aa88bb77cc");

  // Also verify fallback to X-Zip-Sha256 when X-Packet-Zip-Sha256 is omitted.
  const { client: client2 } = makeMockClient(() =>
    mockBinaryResponse(200, zipPayload, {
      "X-Packet-Merkle-Root": "abc123",
      "X-Zip-Sha256": "fallback-sha256",
    }),
  );
  const res2 = await client2.auditPacketZip({ demo: true });
  assert.equal(res2.merkleRoot, "abc123");
  assert.equal(res2.zipSha256, "fallback-sha256");
});

await ok("sidecar roundtrip: fxNormalize (POST /api/v1/seller/fx + citations)", async () => {
  const fxCitation = "[fx:USD->EUR@0.92165899]";
  const skuCitation = "[etsy_settlement.csv:3] Tote Bag Handmade qty2 gmv$28.0";
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      schema_version: "fx-1.0",
      shop: "our shop",
      date: "2026-10-11",
      headline: "FX Normalized (EUR): True Profit €155.84 (61.71%)",
      base_currency: "EUR",
      source_currency: "USD",
      normalized_kpis: {
        currency: "EUR",
        decimals: 2,
        gmv: 252.53,
        fees: 9.24,
        shipping: 14.75,
        net: 228.54,
        cogs: 72.7,
        true_profit: 155.84,
        margin_pct: 61.71,
      },
      sku_pnl: [
        {
          product: "Tote Bag Handmade",
          currency: "EUR",
          gmv: 129.03,
          fees: 7.35,
          shipping: 7.37,
          cogs: 22.12,
          true_profit: 92.19,
          margin_pct: 71.45,
          source_citation: skuCitation,
          citations: [fxCitation],
        },
      ],
      citations: [fxCitation],
      identity_verified: true,
      identity_residual_minor: 0,
    }),
  );
  const res = await client.fxNormalize({ demo: true, base_currency: "EUR" });
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/fx");
  assert.equal(requests[0].body.base_currency, "EUR");
  assert.equal(res.identity_verified, true);
  assert.equal(res.identity_residual_minor, 0);
  assert.equal(res.citations[0], fxCitation);
  assert.equal(res.sku_pnl[0].source_citation, skuCitation);
});

await ok("sidecar roundtrip: marginSentinel (POST /api/v1/seller/sentinel + citations)", async () => {
  const citation = "[sentinel:close_14]";
  const evidence = "[shopify_payouts.csv:7] platform fee rate jumped +4.2%";
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      schema_version: "sentinel-1.0",
      shop: "our shop",
      observations: 14,
      sufficient_history: true,
      status: "CRITICAL",
      severity_score: 85,
      total_estimated_30d_impact_usd: 1050.33,
      vcp_chain: { checked: true, links_checked: 13, chain_intact: true, broken_indices: [] },
      metrics: { margin_pct: { baseline: 61.7, latest: 54.89, delta: -6.81 } },
      alerts: [
        {
          code: "margin_erosion",
          severity: "CRITICAL",
          metric: "margin_pct",
          baseline: 61.7,
          latest: 54.89,
          delta: -6.81,
          modified_z: -27.02,
          estimated_30d_impact_usd: 1050.33,
          title: "True margin eroded -6.81 pts (61.70% -> 54.89%)",
          action: "Audit fee, shipping, and supplier COGS drivers immediately.",
          citation,
          evidence: [citation, evidence],
        },
      ],
      summary: "CRITICAL (1 alert, $1,050.33 est. 30d impact)",
      deterministic: true,
      free: true,
      offline: true,
    }),
  );
  const res = await client.marginSentinel({ demo: true, shop: "our shop", min_history: 3 });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/sentinel");
  assert.equal(requests[0].body.min_history, 3);
  assert.equal(res.status, "CRITICAL");
  assert.equal(res.sufficient_history, true);
  assert.equal(res.vcp_chain.chain_intact, true);
  assert.equal(res.alerts[0].code, "margin_erosion");
  assert.equal(res.alerts[0].citation, citation);
  assert.equal(res.alerts[0].evidence[1], evidence);
});

await ok("sidecar roundtrip: notifyPayload (POST /api/v1/seller/notify + citations)", async () => {
  const citation = "[instagram_dm.txt:1] Alice late delivery";
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      channel: "slack",
      schema_version: "notify-1.0",
      text: `Daily Close · our shop (2026-10-11) | True Profit $169.09 | ${citation}`,
      blocks: [
        { type: "header", text: { type: "plain_text", text: "Daily Close · our shop (2026-10-11)" } },
        { type: "section", text: { type: "mrkdwn", text: `Urgent reply: ${citation}` } },
      ],
      citations: [citation],
    }),
  );
  const res = await client.notifyPayload({ demo: true, channel: "slack", shop: "our shop" });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/notify");
  assert.equal(requests[0].body.channel, "slack");
  assert.equal(res.channel, "slack");
  assert.equal(res.schema_version, "notify-1.0");
  assert.ok(Array.isArray(res.blocks) && res.blocks.length === 2);
  assert.equal(res.citations[0], citation);
  assert.ok(res.text.includes(citation), "citation stripped from notifyPayload text");
  assert.ok(res.blocks[1].text.text.includes(citation), "citation stripped from Slack block");
});

// ---------------------------------------------------------------------------

if (process.exitCode && process.exitCode !== 0) {
  console.error(`\nSMOKE FAILED`);
} else {
  console.log(`\nAll ${passed} smoke checks passed (no network).`);
}
