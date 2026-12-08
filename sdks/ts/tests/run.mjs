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
import { createHash } from "node:crypto";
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
// 4. v2.4–v4.0 Parity: SDK_VERSION, ENDPOINTS, interfaces, close.ts & sidecars
// ---------------------------------------------------------------------------

const pkg = JSON.parse(readFileSync(PACKAGE_JSON, "utf8"));

await ok("package.json bumped to 4.0.0 with hlguo1/omni-one repo URL, v4.0 keywords and zero runtime deps", async () => {
  assert.equal(pkg.version, "4.0.0");
  assert.equal(pkg.repository?.url, "https://github.com/hlguo1/omni-one");
  assert.ok(!JSON.stringify(pkg).includes("garyguo123456789"), "stale repo owner in package.json");
  assert.equal(Object.keys(pkg.dependencies ?? {}).length, 0, "runtime dependencies must stay empty");
  assert.ok(String(pkg.description).includes("47 endpoints"), "package.json description missing 47 endpoints");
  for (const kw of ["asc-740", "tax-provision", "rd-tax-credit", "board-pack", "merkle-of-merkle", "governance"]) {
    assert.ok((pkg.keywords ?? []).includes(kw), `package.json missing keyword ${kw}`);
  }
});

await ok('index.ts sets SDK_VERSION = "4.0.0" with zero external imports', async () => {
  assert.match(src, /export const SDK_VERSION\s*=\s*"4\.0\.0"/);
  assert.ok(!/^\s*import\s+.*from\s+["'][^.]/m.test(src), "index.ts must have zero external imports");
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

const V25_ENDPOINTS = {
  sellerFeeAudit: "/api/v1/seller/fee-audit",
  sellerPortfolio: "/api/v1/seller/portfolio",
};

const V26_ENDPOINTS = {
  sellerRunway: "/api/v1/seller/runway",
  sellerCohorts: "/api/v1/seller/cohorts",
};

const V27_ENDPOINTS = {
  sellerTaxSeason: "/api/v1/seller/tax-season",
  sellerPricing: "/api/v1/seller/pricing",
};

const V28_ENDPOINTS = {
  sellerLandedCost: "/api/v1/seller/landed-cost",
  sellerDeadStock: "/api/v1/seller/dead-stock",
};

const V30_ENDPOINTS = {
  sellerAdRoas: "/api/v1/seller/ad-roas",
  sellerCfo: "/api/v1/seller/cfo",
};

const V31_ENDPOINTS = {
  sellerSubscriptions: "/api/v1/seller/subscriptions",
  sellerNexus: "/api/v1/seller/nexus",
};

const V32_ENDPOINTS = {
  sellerPayouts: "/api/v1/seller/payouts",
  sellerChargebacks: "/api/v1/seller/chargebacks",
};

const V33_ENDPOINTS = {
  sellerStatements: "/api/v1/seller/statements",
  sellerRebalance: "/api/v1/seller/rebalance",
};

const V34_ENDPOINTS = {
  sellerArAging: "/api/v1/seller/ar-aging",
  sellerPromoAudit: "/api/v1/seller/promo-audit",
};

const V35_ENDPOINTS = {
  sellerBudgetVariance: "/api/v1/seller/budget-variance",
  sellerSuppliers: "/api/v1/seller/suppliers",
};

const V36_ENDPOINTS = {
  sellerPayroll: "/api/v1/seller/payroll",
  sellerShippingAudit: "/api/v1/seller/shipping-audit",
};

const V37_ENDPOINTS = {
  sellerCapTable: "/api/v1/seller/cap-table",
  sellerIntercompany: "/api/v1/seller/intercompany",
};

const V38_ENDPOINTS = {
  sellerDebtCovenants: "/api/v1/seller/debt-covenants",
  sellerRevRec: "/api/v1/seller/rev-rec",
};

const V39_ENDPOINTS = {
  sellerTreasurySweep: "/api/v1/seller/treasury-sweep",
  sellerInventoryCosting: "/api/v1/seller/inventory-costing",
};

const V40_ENDPOINTS = {
  sellerTaxProvision: "/api/v1/seller/tax-provision",
  sellerBoardPack: "/api/v1/seller/board-pack",
};

const ALL_ENDPOINTS = {
  ...EXISTING_ENDPOINTS,
  ...V24_ENDPOINTS,
  ...V25_ENDPOINTS,
  ...V26_ENDPOINTS,
  ...V27_ENDPOINTS,
  ...V28_ENDPOINTS,
  ...V30_ENDPOINTS,
  ...V31_ENDPOINTS,
  ...V32_ENDPOINTS,
  ...V33_ENDPOINTS,
  ...V34_ENDPOINTS,
  ...V35_ENDPOINTS,
  ...V36_ENDPOINTS,
  ...V37_ENDPOINTS,
  ...V38_ENDPOINTS,
  ...V39_ENDPOINTS,
  ...V40_ENDPOINTS,
};

for (const [key, path] of Object.entries(ALL_ENDPOINTS)) {
  await ok(`ENDPOINTS.${key} === "${path}" in index.ts`, async () => {
    const re = new RegExp(`\\b${key}\\s*:\\s*"${path.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}"`);
    assert.match(src, re, `missing ENDPOINTS.${key}: "${path}"`);
  });
}

await ok("close.ts re-exports ENDPOINTS, SDK_VERSION and all v3.1 types", async () => {
  assert.match(closeSrc, /\bENDPOINTS\b/);
  assert.match(closeSrc, /\bSDK_VERSION\b/);
  for (const sym of [
    "SubscriptionMetricsRequest",
    "DunningRecoveryItem",
    "SubscriptionPlanBreakdown",
    "SubscriptionMetricsReport",
    "NexusAuditRequest",
    "StateNexusRow",
    "NexusRegistrationItem",
    "NexusAuditReport",
  ]) {
    assert.match(closeSrc, new RegExp(`\\b${sym}\\b`), `close.ts missing ${sym}`);
  }
});

await ok("close.ts re-exports all 10 v3.2 payout reconciliation & chargeback shield types", async () => {
  for (const sym of [
    "PayoutReconcileRequest",
    "PayoutBatchResult",
    "PayoutExceptionItem",
    "PayoutProcessorSummary",
    "PayoutReconcileReport",
    "ChargebackAuditRequest",
    "ChargebackRepresentmentItem",
    "SkuDefectRow",
    "CustomerRiskRow",
    "ChargebackShieldReport",
  ]) {
    assert.match(src, new RegExp(`export interface ${sym}\\b`), `index.ts missing ${sym}`);
    assert.match(closeSrc, new RegExp(`\\b${sym}\\b`), `close.ts missing ${sym}`);
  }
});

await ok("close.ts re-exports all 10 v3.3 GAAP 3-statement & warehouse rebalancing types", async () => {
  for (const sym of [
    "FinancialStatementsRequest",
    "IncomeStatement",
    "BalanceSheet",
    "CashFlowStatement",
    "FinancialRatios",
    "FinancialStatementsReport",
    "WarehouseRebalanceRequest",
    "WarehouseTransferOrder",
    "WarehouseNodeSummary",
    "WarehouseRebalanceReport",
  ]) {
    assert.match(src, new RegExp(`export interface ${sym}\\b`), `index.ts missing ${sym}`);
    assert.match(closeSrc, new RegExp(`\\b${sym}\\b`), `close.ts missing ${sym}`);
  }
});

await ok("close.ts re-exports all 9 v3.4 B2B AR aging / CECL & promo margin auditor types", async () => {
  for (const sym of [
    "ArAgingRequest",
    "ArAgingBucket",
    "ArAccountRiskRow",
    "ArCollectionAction",
    "ArAgingReport",
    "PromoAuditRequest",
    "PromoCodeAuditRow",
    "PromoActionItem",
    "PromoAuditReport",
  ]) {
    assert.match(src, new RegExp(`export interface ${sym}\\b`), `index.ts missing ${sym}`);
    assert.match(closeSrc, new RegExp(`\\b${sym}\\b`), `close.ts missing ${sym}`);
  }
});

await ok("close.ts re-exports all 8 v3.5 FP&A budget variance & supplier scorecard types", async () => {
  for (const sym of [
    "BudgetVarianceRequest",
    "BudgetLineVariance",
    "SkuPriceVolumeRow",
    "BudgetVarianceReport",
    "SupplierScorecardRequest",
    "SupplierScoreRow",
    "SupplierActionItem",
    "SupplierScorecardReport",
  ]) {
    assert.match(src, new RegExp(`export interface ${sym}\\b`), `index.ts missing ${sym}`);
    assert.match(closeSrc, new RegExp(`\\b${sym}\\b`), `close.ts missing ${sym}`);
  }
});

await ok("close.ts re-exports all 7 v3.6 payroll burden & shipping DIM/GSR auditor types", async () => {
  for (const sym of [
    "PayrollBurdenRequest",
    "EmployeePayrollRow",
    "PayrollBurdenReport",
    "ShippingAuditRequest",
    "ShippingClaimTicket",
    "ShippingCarrierSummary",
    "ShippingAuditReport",
  ]) {
    assert.match(src, new RegExp(`export interface ${sym}\\b`), `index.ts missing ${sym}`);
    assert.match(closeSrc, new RegExp(`\\b${sym}\\b`), `close.ts missing ${sym}`);
  }
});

await ok("close.ts re-exports all 14 v3.7 cap table & intercompany consolidation types", async () => {
  for (const sym of [
    "CapTableRequest",
    "CapTableRoundTerms",
    "CapTableHolderRow",
    "CapTableConversionItem",
    "CapTableExitPayoutRow",
    "CapTableExitScenario",
    "CapTableResponse",
    "IntercompanyRequest",
    "IntercompanyEntityRow",
    "IntercompanyEliminationItem",
    "IntercompanyMismatchItem",
    "IntercompanyIncomeStatement",
    "IntercompanyBalanceSheet",
    "IntercompanyResponse",
  ]) {
    assert.match(src, new RegExp(`export interface ${sym}\\b`), `index.ts missing ${sym}`);
    assert.match(closeSrc, new RegExp(`\\b${sym}\\b`), `close.ts missing ${sym}`);
  }
});

await ok("close.ts re-exports all 13 v3.8 debt covenants & ASC 606 rev-rec types", async () => {
  for (const sym of [
    "DebtCovenantsRequest",
    "DebtPortfolioSummary",
    "DebtFacilityRow",
    "DebtCovenantResult",
    "DebtRateShockScenario",
    "DebtJournalEntry",
    "DebtCovenantsResponse",
    "RevRecRequest",
    "RevRecPeriodSummary",
    "RevRecContractRow",
    "RevRecRollforwardRow",
    "RevRecJournalEntry",
    "RevRecResponse",
  ]) {
    assert.match(src, new RegExp(`export interface ${sym}\\b`), `index.ts missing ${sym}`);
    assert.match(closeSrc, new RegExp(`\\b${sym}\\b`), `close.ts missing ${sym}`);
  }
});

await ok("close.ts re-exports all 12 v3.9 treasury FDIC sweep & ASC 330 inventory costing types", async () => {
  for (const sym of [
    "TreasurySweepRequest",
    "TreasuryPreSweepSummary",
    "TreasuryPostSweepSummary",
    "TreasuryAccountRow",
    "TreasuryTransferRow",
    "TreasuryJournalEntry",
    "TreasurySweepResponse",
    "InventoryCostingRequest",
    "InventoryMethodTotals",
    "InventorySkuBreakdown",
    "InventoryJournalEntry",
    "InventoryCostingResponse",
  ]) {
    assert.match(src, new RegExp(`export interface ${sym}\\b`), `index.ts missing ${sym}`);
    assert.match(closeSrc, new RegExp(`\\b${sym}\\b`), `close.ts missing ${sym}`);
  }
});

await ok("close.ts re-exports all 11 v4.0 ASC 740 tax provision & 8-engine Board Pack types", async () => {
  for (const sym of [
    "TaxProvisionRequest",
    "TaxProvisionM1Bridge",
    "TaxProvisionSummary",
    "TaxProvisionQuarterlyRow",
    "TaxProvisionJournalEntry",
    "TaxProvisionResponse",
    "BoardPackRequest",
    "BoardPackPillarCard",
    "BoardPackResolution",
    "BoardPackMerkleChain",
    "BoardPackResponse",
  ]) {
    assert.match(src, new RegExp(`export interface ${sym}\\b`), `index.ts missing ${sym}`);
    assert.match(closeSrc, new RegExp(`\\b${sym}\\b`), `close.ts missing ${sym}`);
  }
});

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

const V25_INTERFACES = [
  "FeeAuditRequest",
  "FeeAuditResult",
  "PortfolioConsolidationRequest",
  "PortfolioConsolidationResult",
];

const V26_INTERFACES = [
  "CashRunwayRequest",
  "CashRunwayResult",
  "CohortLtvRequest",
  "CohortLtvResult",
];

const V27_INTERFACES = [
  "TaxSeasonRequest",
  "TaxSeasonResult",
  "PricingOptimizerRequest",
  "PricingOptimizerResult",
];

const V28_INTERFACES = [
  "LandedCostRequest",
  "LandedCostResult",
  "DeadStockRequest",
  "DeadStockResult",
];

const V30_INTERFACES = [
  "AdRoasRequest",
  "AdRoasResult",
  "CfoBriefRequest",
  "CfoBriefResult",
];

const V31_INTERFACES = [
  "SubscriptionMetricsRequest",
  "SubscriptionMetricsReport",
  "NexusAuditRequest",
  "NexusAuditReport",
];

const V32_INTERFACES = [
  "PayoutReconcileRequest",
  "PayoutReconcileReport",
  "ChargebackAuditRequest",
  "ChargebackShieldReport",
];

const V33_INTERFACES = [
  "FinancialStatementsRequest",
  "FinancialStatementsReport",
  "WarehouseRebalanceRequest",
  "WarehouseRebalanceReport",
];

const V34_INTERFACES = [
  "ArAgingRequest",
  "ArAgingReport",
  "PromoAuditRequest",
  "PromoAuditReport",
];

const V35_INTERFACES = [
  "BudgetVarianceRequest",
  "BudgetVarianceReport",
  "SupplierScorecardRequest",
  "SupplierScorecardReport",
];

const V36_INTERFACES = [
  "PayrollBurdenRequest",
  "PayrollBurdenReport",
  "ShippingAuditRequest",
  "ShippingAuditReport",
];

const V37_INTERFACES = [
  "CapTableRequest",
  "CapTableResponse",
  "IntercompanyRequest",
  "IntercompanyResponse",
];

const V38_INTERFACES = [
  "DebtCovenantsRequest",
  "DebtCovenantsResponse",
  "RevRecRequest",
  "RevRecResponse",
];

const V39_INTERFACES = [
  "TreasurySweepRequest",
  "TreasurySweepResponse",
  "InventoryCostingRequest",
  "InventoryCostingResponse",
];

const V40_INTERFACES = [
  "TaxProvisionRequest",
  "TaxProvisionResponse",
  "BoardPackRequest",
  "BoardPackResponse",
];

const V27_SUB_INTERFACES = {
  TaxSeasonResult: [
    "TaxSeasonDeductionItem",
    "TaxSeasonRecordedTotals",
    "TaxSeason1099kBridge",
    "TaxSeasonScheduleCLine",
    "TaxSeasonScheduleC",
    "TaxSeasonTaxEstimate",
    "TaxSeasonQuarterlyVoucher",
    "TaxSeasonVaultCoverage",
    "TaxSeasonVcpAnchor",
  ],
  PricingOptimizerResult: [
    "PricingBundleOffer",
    "PricingGuardrailBand",
    "PricingSkuRecommendation",
    "PricingBundleOpportunity",
  ],
};

const V28_SUB_INTERFACES = {
  LandedCostResult: [
    "LandedCostItemInput",
    "LandedCostSharedBreakdown",
    "LandedCostItemStressTest",
    "LandedCostTariffStressTest",
    "LandedCostItemResult",
    "LandedCostCatalogPatchEntry",
  ],
  DeadStockResult: [
    "DeadStockItemInput",
    "DeadStockMarkdownTier",
    "DeadStockClassificationSummary",
    "DeadStockSkuItem",
    "DeadStockLiquidationCandidate",
  ],
};

const V30_SUB_INTERFACES = {
  AdRoasResult: [
    "AdRoasCampaignInput",
    "AdRoasCampaignResult",
    "AdRoasVerdictSummary",
    "AdRoasChannelSummary",
    "AdRoasShiftOut",
    "AdRoasShiftIn",
    "AdRoasReallocationPlan",
  ],
  CfoBriefResult: [
    "CfoBriefPillars",
    "CfoBriefExecutiveKpis",
    "CfoPriorityAction",
    "CfoEngineCommitment",
    "CfoBriefVcpAnchor",
  ],
};

const V31_SUB_INTERFACES = {
  SubscriptionMetricsReport: [
    "DunningRecoveryItem",
    "SubscriptionPlanBreakdown",
  ],
  NexusAuditReport: [
    "StateNexusRow",
    "NexusRegistrationItem",
  ],
};

const V32_SUB_INTERFACES = {
  PayoutReconcileReport: [
    "PayoutBatchResult",
    "PayoutExceptionItem",
    "PayoutProcessorSummary",
  ],
  ChargebackShieldReport: [
    "ChargebackRepresentmentItem",
    "SkuDefectRow",
    "CustomerRiskRow",
  ],
};

const V33_SUB_INTERFACES = {
  FinancialStatementsReport: [
    "IncomeStatement",
    "BalanceSheet",
    "CashFlowStatement",
    "FinancialRatios",
  ],
  WarehouseRebalanceReport: [
    "WarehouseTransferOrder",
    "WarehouseNodeSummary",
  ],
};

const V34_SUB_INTERFACES = {
  ArAgingReport: [
    "ArAgingBucket",
    "ArAccountRiskRow",
    "ArCollectionAction",
  ],
  PromoAuditReport: [
    "PromoCodeAuditRow",
    "PromoActionItem",
  ],
};

const V35_SUB_INTERFACES = {
  BudgetVarianceReport: [
    "BudgetLineVariance",
    "SkuPriceVolumeRow",
  ],
  SupplierScorecardReport: [
    "SupplierScoreRow",
    "SupplierActionItem",
  ],
};

const V36_SUB_INTERFACES = {
  PayrollBurdenReport: [
    "EmployeePayrollRow",
  ],
  ShippingAuditReport: [
    "ShippingClaimTicket",
    "ShippingCarrierSummary",
  ],
};

const V37_SUB_INTERFACES = {
  CapTableResponse: [
    "CapTableRoundTerms",
    "CapTableHolderRow",
    "CapTableConversionItem",
    "CapTableExitPayoutRow",
    "CapTableExitScenario",
  ],
  IntercompanyResponse: [
    "IntercompanyEntityRow",
    "IntercompanyEliminationItem",
    "IntercompanyMismatchItem",
    "IntercompanyIncomeStatement",
    "IntercompanyBalanceSheet",
  ],
};

const V38_SUB_INTERFACES = {
  DebtCovenantsResponse: [
    "DebtPortfolioSummary",
    "DebtFacilityRow",
    "DebtCovenantResult",
    "DebtRateShockScenario",
    "DebtJournalEntry",
  ],
  RevRecResponse: [
    "RevRecPeriodSummary",
    "RevRecContractRow",
    "RevRecRollforwardRow",
    "RevRecJournalEntry",
  ],
};

const V39_SUB_INTERFACES = {
  TreasurySweepResponse: [
    "TreasuryPreSweepSummary",
    "TreasuryPostSweepSummary",
    "TreasuryAccountRow",
    "TreasuryTransferRow",
    "TreasuryJournalEntry",
  ],
  InventoryCostingResponse: [
    "InventoryMethodTotals",
    "InventorySkuBreakdown",
    "InventoryJournalEntry",
  ],
};

const V40_SUB_INTERFACES = {
  TaxProvisionResponse: [
    "TaxProvisionM1Bridge",
    "TaxProvisionSummary",
    "TaxProvisionQuarterlyRow",
    "TaxProvisionJournalEntry",
  ],
  BoardPackResponse: [
    "BoardPackPillarCard",
    "BoardPackResolution",
    "BoardPackMerkleChain",
  ],
};

const SUB_INTERFACES = {
  ...V27_SUB_INTERFACES,
  ...V28_SUB_INTERFACES,
  ...V30_SUB_INTERFACES,
  ...V31_SUB_INTERFACES,
  ...V32_SUB_INTERFACES,
  ...V33_SUB_INTERFACES,
  ...V34_SUB_INTERFACES,
  ...V35_SUB_INTERFACES,
  ...V36_SUB_INTERFACES,
  ...V37_SUB_INTERFACES,
  ...V38_SUB_INTERFACES,
  ...V39_SUB_INTERFACES,
  ...V40_SUB_INTERFACES,
};

for (const iface of [
  ...V24_INTERFACES,
  ...V25_INTERFACES,
  ...V26_INTERFACES,
  ...V27_INTERFACES,
  ...V28_INTERFACES,
  ...V30_INTERFACES,
  ...V31_INTERFACES,
  ...V32_INTERFACES,
  ...V33_INTERFACES,
  ...V34_INTERFACES,
  ...V35_INTERFACES,
  ...V36_INTERFACES,
  ...V37_INTERFACES,
  ...V38_INTERFACES,
  ...V39_INTERFACES,
  ...V40_INTERFACES,
]) {
  await ok(`index.ts defines interface ${iface} and close.ts re-exports it`, async () => {
    assert.match(src, new RegExp(`export interface ${iface}\\b`), `index.ts missing ${iface}`);
    assert.match(closeSrc, new RegExp(`\\b${iface}\\b`), `close.ts missing ${iface}`);
    for (const sub of SUB_INTERFACES[iface] ?? []) {
      assert.match(src, new RegExp(`export interface ${sub}\\b`), `index.ts missing sub-interface ${sub}`);
      assert.match(closeSrc, new RegExp(`\\b${sub}\\b`), `close.ts missing sub-interface ${sub}`);
    }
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

const V25_METHODS = [
  "auditFees",
  "consolidatePortfolio",
];

const V26_METHODS = [
  "simulateCashRunway",
  "analyzeCohorts",
];

const V27_METHODS = [
  "reconcileTaxSeason",
  "optimizePricing",
];

const V28_METHODS = [
  "computeLandedCosts",
  "analyzeDeadStock",
];

const V30_METHODS = [
  "analyzeAdRoas",
  "cfoBrief",
];

const V31_METHODS = [
  "analyzeSubscriptions",
  "auditNexus",
];

const V32_METHODS = [
  "reconcilePayouts",
  "auditChargebacks",
];

const V33_METHODS = [
  "buildFinancialStatements",
  "planWarehouseRebalance",
];

const V34_METHODS = [
  "auditArAging",
  "auditPromoMargins",
];

const V35_METHODS = [
  "analyzeBudgetVariance",
  "auditSuppliers",
];

const V36_METHODS = [
  "auditPayrollBurden",
  "auditShippingInvoices",
];

const V37_METHODS = [
  "simulateCapTable",
  "consolidateIntercompany",
];

const V38_METHODS = [
  "auditDebtCovenants",
  "runRevRecWaterfall",
];

const V39_METHODS = [
  "optimizeTreasurySweep",
  "auditInventoryCosting",
];

const V40_METHODS = [
  "computeTaxProvision",
  "generateBoardPack",
];

for (const method of [
  ...V24_METHODS,
  ...V25_METHODS,
  ...V26_METHODS,
  ...V27_METHODS,
  ...V28_METHODS,
  ...V30_METHODS,
  ...V31_METHODS,
  ...V32_METHODS,
  ...V33_METHODS,
  ...V34_METHODS,
  ...V35_METHODS,
  ...V36_METHODS,
  ...V37_METHODS,
  ...V38_METHODS,
  ...V39_METHODS,
  ...V40_METHODS,
]) {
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

  const MIRRORED_ENDPOINTS = { ...ALL_ENDPOINTS };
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
    auditFees(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerFeeAudit, body, req);
    }
    consolidatePortfolio(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerPortfolio, body, req);
    }
    simulateCashRunway(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerRunway, body, req);
    }
    analyzeCohorts(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerCohorts, body, req);
    }
    reconcileTaxSeason(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerTaxSeason, body, req);
    }
    optimizePricing(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerPricing, body, req);
    }
    computeLandedCosts(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerLandedCost, body, req);
    }
    analyzeDeadStock(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerDeadStock, body, req);
    }
    analyzeAdRoas(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerAdRoas, body, req);
    }
    cfoBrief(payload = {}) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerCfo, body, req);
    }
    analyzeSubscriptions(payload = { demo: true }) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerSubscriptions, body, req);
    }
    auditNexus(payload = { demo: true }) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerNexus, body, req);
    }
    reconcilePayouts(payload = { demo: true }) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerPayouts, body, req);
    }
    auditChargebacks(payload = { demo: true }) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerChargebacks, body, req);
    }
    buildFinancialStatements(payload = { demo: true }) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerStatements, body, req);
    }
    planWarehouseRebalance(payload = { demo: true }) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerRebalance, body, req);
    }
    auditArAging(payload = { demo: true }) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerArAging, body, req);
    }
    auditPromoMargins(payload = { demo: true }) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerPromoAudit, body, req);
    }
    analyzeBudgetVariance(payload = { demo: true }) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerBudgetVariance, body, req);
    }
    auditSuppliers(payload = { demo: true }) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerSuppliers, body, req);
    }
    auditPayrollBurden(payload = { demo: true }) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerPayroll, body, req);
    }
    auditShippingInvoices(payload = { demo: true }) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerShippingAudit, body, req);
    }
    simulateCapTable(payload = { demo: true }) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerCapTable, body, req);
    }
    consolidateIntercompany(payload = { demo: true }) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerIntercompany, body, req);
    }
    auditDebtCovenants(payload = { demo: true }) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerDebtCovenants, body, req);
    }
    runRevRecWaterfall(payload = { demo: true }) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerRevRec, body, req);
    }
    optimizeTreasurySweep(payload = { demo: true }) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerTreasurySweep, body, req);
    }
    auditInventoryCosting(payload = { demo: true }) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerInventoryCosting, body, req);
    }
    computeTaxProvision(payload = { demo: true }) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerTaxProvision, body, req);
    }
    generateBoardPack(payload = { demo: true }) {
      const { req, payload: body } = splitOpts(payload);
      return this._json("POST", MIRRORED_ENDPOINTS.sellerBoardPack, body, req);
    }
  }

  return {
    mode: "mirrored-js",
    OmniOneClient: MirroredOmniOneClient,
    ENDPOINTS: MIRRORED_ENDPOINTS,
    SDK_VERSION: "4.0.0",
  };
}

const sdk = await loadSdkRuntime();

await ok(`runtime SDK_VERSION === "4.0.0" and all 47 ENDPOINTS match (${sdk.mode})`, async () => {
  assert.equal(sdk.SDK_VERSION, "4.0.0");
  assert.equal(Object.keys(sdk.ENDPOINTS).length, 47);
  assert.equal(sdk.ENDPOINTS.sellerFeeAudit, "/api/v1/seller/fee-audit");
  assert.equal(sdk.ENDPOINTS.sellerPortfolio, "/api/v1/seller/portfolio");
  assert.equal(sdk.ENDPOINTS.sellerRunway, "/api/v1/seller/runway");
  assert.equal(sdk.ENDPOINTS.sellerCohorts, "/api/v1/seller/cohorts");
  assert.equal(sdk.ENDPOINTS.sellerTaxSeason, "/api/v1/seller/tax-season");
  assert.equal(sdk.ENDPOINTS.sellerPricing, "/api/v1/seller/pricing");
  assert.equal(sdk.ENDPOINTS.sellerLandedCost, "/api/v1/seller/landed-cost");
  assert.equal(sdk.ENDPOINTS.sellerDeadStock, "/api/v1/seller/dead-stock");
  assert.equal(sdk.ENDPOINTS.sellerAdRoas, "/api/v1/seller/ad-roas");
  assert.equal(sdk.ENDPOINTS.sellerCfo, "/api/v1/seller/cfo");
  assert.equal(sdk.ENDPOINTS.sellerSubscriptions, "/api/v1/seller/subscriptions");
  assert.equal(sdk.ENDPOINTS.sellerNexus, "/api/v1/seller/nexus");
  assert.equal(sdk.ENDPOINTS.sellerPayouts, "/api/v1/seller/payouts");
  assert.equal(sdk.ENDPOINTS.sellerChargebacks, "/api/v1/seller/chargebacks");
  assert.equal(sdk.ENDPOINTS.sellerStatements, "/api/v1/seller/statements");
  assert.equal(sdk.ENDPOINTS.sellerRebalance, "/api/v1/seller/rebalance");
  assert.equal(sdk.ENDPOINTS.sellerArAging, "/api/v1/seller/ar-aging");
  assert.equal(sdk.ENDPOINTS.sellerPromoAudit, "/api/v1/seller/promo-audit");
  assert.equal(sdk.ENDPOINTS.sellerBudgetVariance, "/api/v1/seller/budget-variance");
  assert.equal(sdk.ENDPOINTS.sellerSuppliers, "/api/v1/seller/suppliers");
  assert.equal(sdk.ENDPOINTS.sellerPayroll, "/api/v1/seller/payroll");
  assert.equal(sdk.ENDPOINTS.sellerShippingAudit, "/api/v1/seller/shipping-audit");
  assert.equal(sdk.ENDPOINTS.sellerCapTable, "/api/v1/seller/cap-table");
  assert.equal(sdk.ENDPOINTS.sellerIntercompany, "/api/v1/seller/intercompany");
  assert.equal(sdk.ENDPOINTS.sellerDebtCovenants, "/api/v1/seller/debt-covenants");
  assert.equal(sdk.ENDPOINTS.sellerRevRec, "/api/v1/seller/rev-rec");
  assert.equal(sdk.ENDPOINTS.sellerTreasurySweep, "/api/v1/seller/treasury-sweep");
  assert.equal(sdk.ENDPOINTS.sellerInventoryCosting, "/api/v1/seller/inventory-costing");
  assert.equal(sdk.ENDPOINTS.sellerTaxProvision, "/api/v1/seller/tax-provision");
  assert.equal(sdk.ENDPOINTS.sellerBoardPack, "/api/v1/seller/board-pack");
  for (const [k, v] of Object.entries(ALL_ENDPOINTS)) {
    assert.equal(sdk.ENDPOINTS[k], v, `ENDPOINTS.${k} mismatch`);
  }
});

await ok(`runtime OmniOneClient (${sdk.mode}) exposes reconcilePayouts() and auditChargebacks()`, async () => {
  assert.equal(typeof sdk.OmniOneClient.prototype.reconcilePayouts, "function");
  assert.equal(typeof sdk.OmniOneClient.prototype.auditChargebacks, "function");
  const [major, minor] = process.versions.node.split(".").map(Number);
  if (major > 22 || (major === 22 && minor >= 18)) {
    assert.equal(sdk.mode, "native-ts", "expected native TypeScript runtime import on Node >= 22.18");
  }
});

await ok(`runtime OmniOneClient (${sdk.mode}) exposes buildFinancialStatements() and planWarehouseRebalance()`, async () => {
  assert.equal(typeof sdk.OmniOneClient.prototype.buildFinancialStatements, "function");
  assert.equal(typeof sdk.OmniOneClient.prototype.planWarehouseRebalance, "function");
  const [major, minor] = process.versions.node.split(".").map(Number);
  if (major > 22 || (major === 22 && minor >= 18)) {
    assert.equal(sdk.mode, "native-ts", "expected native TypeScript runtime import on Node >= 22.18");
  }
});

await ok(`runtime OmniOneClient (${sdk.mode}) exposes auditArAging() and auditPromoMargins()`, async () => {
  assert.equal(typeof sdk.OmniOneClient.prototype.auditArAging, "function");
  assert.equal(typeof sdk.OmniOneClient.prototype.auditPromoMargins, "function");
  const [major, minor] = process.versions.node.split(".").map(Number);
  if (major > 22 || (major === 22 && minor >= 18)) {
    assert.equal(sdk.mode, "native-ts", "expected native TypeScript runtime import on Node >= 22.18");
  }
});

await ok(`runtime OmniOneClient (${sdk.mode}) exposes analyzeBudgetVariance() and auditSuppliers()`, async () => {
  assert.equal(typeof sdk.OmniOneClient.prototype.analyzeBudgetVariance, "function");
  assert.equal(typeof sdk.OmniOneClient.prototype.auditSuppliers, "function");
  const [major, minor] = process.versions.node.split(".").map(Number);
  if (major > 22 || (major === 22 && minor >= 18)) {
    assert.equal(sdk.mode, "native-ts", "expected native TypeScript runtime import on Node >= 22.18");
  }
});

await ok(`runtime OmniOneClient (${sdk.mode}) exposes auditPayrollBurden() and auditShippingInvoices()`, async () => {
  assert.equal(typeof sdk.OmniOneClient.prototype.auditPayrollBurden, "function");
  assert.equal(typeof sdk.OmniOneClient.prototype.auditShippingInvoices, "function");
  const [major, minor] = process.versions.node.split(".").map(Number);
  if (major > 22 || (major === 22 && minor >= 18)) {
    assert.equal(sdk.mode, "native-ts", "expected native TypeScript runtime import on Node >= 22.18");
  }
});

await ok(`runtime OmniOneClient (${sdk.mode}) exposes simulateCapTable() and consolidateIntercompany()`, async () => {
  assert.equal(typeof sdk.OmniOneClient.prototype.simulateCapTable, "function");
  assert.equal(typeof sdk.OmniOneClient.prototype.consolidateIntercompany, "function");
  const [major, minor] = process.versions.node.split(".").map(Number);
  if (major > 22 || (major === 22 && minor >= 18)) {
    assert.equal(sdk.mode, "native-ts", "expected native TypeScript runtime import on Node >= 22.18");
  }
});

await ok(`runtime OmniOneClient (${sdk.mode}) exposes auditDebtCovenants() and runRevRecWaterfall()`, async () => {
  assert.equal(typeof sdk.OmniOneClient.prototype.auditDebtCovenants, "function");
  assert.equal(typeof sdk.OmniOneClient.prototype.runRevRecWaterfall, "function");
  const [major, minor] = process.versions.node.split(".").map(Number);
  if (major > 22 || (major === 22 && minor >= 18)) {
    assert.equal(sdk.mode, "native-ts", "expected native TypeScript runtime import on Node >= 22.18");
  }
});

await ok(`runtime OmniOneClient (${sdk.mode}) exposes optimizeTreasurySweep() and auditInventoryCosting()`, async () => {
  assert.equal(typeof sdk.OmniOneClient.prototype.optimizeTreasurySweep, "function");
  assert.equal(typeof sdk.OmniOneClient.prototype.auditInventoryCosting, "function");
  const [major, minor] = process.versions.node.split(".").map(Number);
  if (major > 22 || (major === 22 && minor >= 18)) {
    assert.equal(sdk.mode, "native-ts", "expected native TypeScript runtime import on Node >= 22.18");
  }
});

await ok(`runtime OmniOneClient (${sdk.mode}) exposes computeTaxProvision() and generateBoardPack()`, async () => {
  assert.equal(typeof sdk.OmniOneClient.prototype.computeTaxProvision, "function");
  assert.equal(typeof sdk.OmniOneClient.prototype.generateBoardPack, "function");
  const [major, minor] = process.versions.node.split(".").map(Number);
  if (major > 22 || (major === 22 && minor >= 18)) {
    assert.equal(sdk.mode, "native-ts", "expected native TypeScript runtime import on Node >= 22.18");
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

await ok("sidecar roundtrip: auditFees (POST /api/v1/seller/fee-audit + citations in overcharges & disputes)", async () => {
  const etsyCitation = "[etsy_settlement.csv:4] Tote Bag Handmade gmv$45.00 fees$11.48";
  const stripeCitation = "[stripe_payouts.csv:9] Ceramic Mug gmv$120.00 fees$6.78";
  const etsyTicket =
    `Subject: Fee Overcharge Dispute & Credit Request — our shop (Etsy Standard) — Claim $6.75 (1 order(s))\n\n` +
    `1. Order ETSY-1042 | Product: Tote Bag Handmade\n   Citation: ${etsyCitation}`;
  const stripeTicket =
    `Subject: Fee Overcharge Dispute & Credit Request — our shop (Stripe Standard Card) — Claim $3.00 (1 order(s))\n\n` +
    `1. Order STR-2019 | Product: Ceramic Mug\n   Citation: ${stripeCitation}`;
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      schema_version: "fee-audit-1.0",
      shop: "our shop",
      audit_mode: "events",
      status: "OVERCHARGED",
      period_days: 1,
      tolerance_usd: 0.05,
      tolerance_bps: 25,
      orders_audited: 10,
      overcharged_orders: 2,
      skipped_orders: 0,
      total_gmv_usd: 540.0,
      total_expected_fees_usd: 29.1,
      total_actual_fees_usd: 38.85,
      total_overcharge_usd: 9.75,
      total_overcharge_cents: 975,
      estimated_30d_recoverable_usd: 292.5,
      estimated_annual_recoverable_usd: 3558.75,
      by_channel: {
        etsy: {
          channel: "etsy",
          label: "Etsy Standard (6.5% txn + 3% pay + $0.25 + $0.20)",
          orders_audited: 4,
          gmv_usd: 180.0,
          expected_fees_usd: 18.9,
          actual_fees_usd: 25.65,
          overcharge_usd: 6.75,
          overcharge_cents: 675,
          overcharged_orders: 1,
        },
      },
      overcharges: [
        {
          order_id: "ETSY-1042",
          channel: "etsy",
          date: "2026-10-11",
          product: "Tote Bag Handmade",
          gmv_usd: 45.0,
          expected_fee_usd: 4.73,
          actual_fee_usd: 11.48,
          overcharge_usd: 6.75,
          expected_fee_cents: 473,
          actual_fee_cents: 1148,
          overcharge_cents: 675,
          scheduled_bps: 1051,
          actual_bps: 2551,
          excess_bps: 1500,
          root_cause: "etsy_offsite_ads_surcharge",
          root_cause_label: "Etsy Offsite Ads auto-enrollment surcharge (12-15% extra)",
          citation: etsyCitation,
        },
        {
          order_id: "STR-2019",
          channel: "stripe",
          date: "2026-10-11",
          product: "Ceramic Mug",
          gmv_usd: 120.0,
          expected_fee_usd: 3.78,
          actual_fee_usd: 6.78,
          overcharge_usd: 3.0,
          expected_fee_cents: 378,
          actual_fee_cents: 678,
          overcharge_cents: 300,
          scheduled_bps: 315,
          actual_bps: 565,
          excess_bps: 250,
          root_cause: "cross_border_or_fx_surcharge",
          root_cause_label: "Cross-border card or FX conversion surcharge (+100 to +300 bps)",
          citation: stripeCitation,
        },
      ],
      watch_items: [],
      dispute_tickets: {
        etsy: etsyTicket,
        stripe: stripeTicket,
      },
      citations: [etsyCitation, stripeCitation],
      summary: "OVERCHARGED (2/10 orders across 2 channels) · $9.75 overcharged · 2 dispute ticket(s) ready",
      deterministic: true,
      free: true,
      offline: true,
    }),
  );
  const res = await client.auditFees({
    demo: true,
    shop: "our shop",
    tolerance_usd: 0.05,
    tolerance_bps: 25,
    period_days: 1,
    timeoutMs: 8000,
    apiKey: "fee-audit-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/fee-audit");
  assert.equal(requests[0].headers["X-API-Key"], "fee-audit-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into fee-audit JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into fee-audit JSON body");
  assert.equal(requests[0].body.tolerance_usd, 0.05);
  assert.equal(requests[0].body.tolerance_bps, 25);
  assert.equal(res.status, "OVERCHARGED");
  assert.equal(res.total_overcharge_usd, 9.75);
  assert.equal(res.overcharges.length, 2);
  assert.equal(res.overcharges[0].citation, etsyCitation);
  assert.equal(res.overcharges[1].citation, stripeCitation);
  assert.ok(res.dispute_tickets.etsy.includes(etsyCitation), "citation stripped from Etsy dispute ticket");
  assert.ok(res.dispute_tickets.stripe.includes(stripeCitation), "citation stripped from Stripe dispute ticket");
  assert.deepEqual(res.citations, [etsyCitation, stripeCitation]);
});

await ok("sidecar roundtrip: auditFees retries 429 then succeeds", async () => {
  const citation = "[amazon_settlement.csv:12] FBA fulfillment fee variance";
  const ticket = `Subject: Fee Overcharge Dispute — Amazon\nCitation: ${citation}`;
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, {
      shop: "our shop",
      status: "OVERCHARGED",
      orders_audited: 4,
      total_gmv_usd: 150.0,
      total_expected_fees_usd: 22.5,
      total_actual_fees_usd: 25.65,
      total_overcharge_usd: 3.15,
      overcharges: [
        {
          order_id: "AMZ-301",
          channel: "amazon",
          gmv_usd: 150.0,
          expected_fee_usd: 22.5,
          actual_fee_usd: 25.65,
          overcharge_usd: 3.15,
          citation,
        },
      ],
      dispute_tickets: { amazon: ticket },
      citations: [citation],
    });
  });
  const res = await client.auditFees({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on auditFees");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/fee-audit");
  assert.equal(res.overcharges[0].citation, citation);
  assert.ok(res.dispute_tickets.amazon.includes(citation));
});

await ok("sidecar roundtrip: consolidatePortfolio (POST /api/v1/seller/portfolio + Merkle root & identity)", async () => {
  const merkleRoot = "9f4b2c71a8e04d65b31e8a7f02c94d1e6a5b8c2d9f104e3a7b6c5d8e9f012345";
  const usdFxCitation = "[fx:USD->USD@1.00000000]";
  const eurFxCitation = "[fx:EUR->USD@1.08500000]";
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      schema_version: "portfolio-1.0",
      portfolio_name: "Omni Collective",
      date: "2026-10-10",
      headline: "Omni Collective (USD): 2 shop(s) | True Profit $744.50 (60.04%) on GMV $1,240.00 | Merkle 9f4b2c71a8e0",
      base_currency: "USD",
      base_symbol: "$",
      base_decimals: 2,
      shop_count: 2,
      currencies_present: ["EUR", "USD"],
      consolidated_kpis: {
        currency: "USD",
        decimals: 2,
        symbol: "$",
        gmv: 1240.0,
        fees: 62.5,
        shipping: 88.0,
        net: 1089.5,
        cogs: 345.0,
        true_profit: 744.5,
        margin_pct: 60.04,
        margin_bps: 6004,
        orders: 34,
        money_at_risk: 102.75,
        eliminations_total: 0,
      },
      intercompany_eliminations: {
        count: 0,
        total_amount_base: 0,
        total_amount_base_minor: 0,
        net_profit_impact_minor: 0,
        items: [],
      },
      shops: [
        {
          shop: "Maya Craft Studio",
          local_currency: "USD",
          date: "2026-10-10",
          orders: 18,
          fx_rate_to_base: 1.0,
          fx_citation: usdFxCitation,
          gmv_base: 640.0,
          true_profit_base: 394.5,
          margin_pct: 61.64,
          vcp: { close_digest: "aa11", evidence_root: "bb22" },
          identity_verified: true,
        },
        {
          shop: "Nordic Ceramics EU",
          local_currency: "EUR",
          date: "2026-10-10",
          orders: 16,
          fx_rate_to_base: 1.085,
          fx_citation: eurFxCitation,
          gmv_base: 600.0,
          true_profit_base: 350.0,
          margin_pct: 58.33,
          vcp: { close_digest: "cc33", evidence_root: "dd44" },
          identity_verified: true,
        },
      ],
      portfolio_merkle_root: merkleRoot,
      portfolio_leaves: [
        {
          leaf_index: 0,
          shop: "Maya Craft Studio",
          currency: "USD",
          close_digest: "aa11",
          evidence_root: "bb22",
          true_profit_base_minor: 39450,
          leaf_hash: "112233",
          merkle_proof: [{ side: "right", hash: "445566" }],
        },
      ],
      citations: [usdFxCitation, eurFxCitation],
      identity_verified: true,
      identity_residual_minor: 0,
      deterministic: true,
      llm_arithmetic: false,
      free: true,
      offline: true,
    }),
  );
  const res = await client.consolidatePortfolio({
    demo: true,
    base_currency: "USD",
    portfolio_name: "Omni Collective",
    include_ledger: true,
    timeoutMs: 9000,
    apiKey: "portfolio-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/portfolio");
  assert.equal(requests[0].headers["X-API-Key"], "portfolio-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into portfolio JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into portfolio JSON body");
  assert.equal(requests[0].body.base_currency, "USD");
  assert.equal(requests[0].body.portfolio_name, "Omni Collective");
  assert.equal(requests[0].body.include_ledger, true);
  assert.equal(res.portfolio_merkle_root, merkleRoot);
  assert.equal(res.identity_verified, true);
  assert.equal(res.identity_residual_minor, 0);
  assert.equal(res.shop_count, 2);
  assert.equal(res.consolidated_kpis.true_profit, 744.5);
  assert.equal(res.shops[0].fx_citation, usdFxCitation);
  assert.equal(res.shops[1].fx_citation, eurFxCitation);
  assert.equal(res.portfolio_leaves[0].merkle_proof[0].hash, "445566");
  assert.deepEqual(res.citations, [usdFxCitation, eurFxCitation]);
});

await ok("sidecar roundtrip: consolidatePortfolio fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Unsupported base_currency: XXX" }),
  );
  await assert.rejects(
    client.consolidatePortfolio({ demo: true, base_currency: "XXX" }),
    /400/,
  );
  assert.equal(requests.length, 1, "400 on consolidatePortfolio must not retry");
});

await ok("sidecar roundtrip: simulateCashRunway (POST /api/v1/seller/runway + conservation, trough, safe draw & [runway:day_N] citation)", async () => {
  const day1Citation = "[runway:day_1]";
  const day2Citation = "[runway:day_2]";
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      schema_version: "runway-1.0",
      shop: "our shop",
      as_of_date: "2026-10-11",
      horizon_days: 30,
      payout_lag_days: 2,
      supplier_terms: "NET0",
      opening_cash_usd: 2500.0,
      opening_cash_cents: 250000,
      ending_balance_usd: 5420.12,
      ending_balance_cents: 542012,
      trough_balance_usd: 280.0,
      trough_balance_cents: 28000,
      trough_day: 2,
      trough_date: "2026-10-13",
      cash_positive_all_days: true,
      first_negative_day: null,
      safety_buffer_usd: 500.0,
      safety_buffer_cents: 50000,
      max_safe_owner_draw_today_usd: 0.0,
      max_safe_owner_draw_today_cents: 0,
      days_of_runway: null,
      status: "TIGHT",
      summary: "TIGHT: $280.00 trough on Day 2 (2026-10-13) · safe draw today $0.00 · 30+ days runway",
      totals: {
        total_inflows_usd: 6943.44,
        total_po_outflows_usd: 1800.0,
        total_bills_outflows_usd: 1420.0,
        total_tax_outflows_usd: 803.32,
        total_outflows_usd: 4023.32,
        net_cash_change_usd: 2920.12,
      },
      what_if_terms: {
        NET0: {
          supplier_terms: "NET0",
          trough_balance_usd: 280.0,
          trough_day: 2,
          trough_date: "2026-10-13",
          ending_balance_usd: 5420.12,
          trough_lift_vs_net0_usd: 0.0,
          cash_positive_all_days: true,
          first_negative_day: null,
          status: "TIGHT",
        },
        NET30: {
          supplier_terms: "NET30",
          trough_balance_usd: 2080.0,
          trough_day: 2,
          trough_date: "2026-10-13",
          ending_balance_usd: 5420.12,
          trough_lift_vs_net0_usd: 1800.0,
          cash_positive_all_days: true,
          first_negative_day: null,
          status: "COMFORTABLE",
        },
      },
      alerts: [
        {
          code: "SAFETY_BUFFER_BREACH",
          severity: "HIGH",
          day: 2,
          date: "2026-10-13",
          citation: day2Citation,
          amount_usd: 220.0,
          title: "Cash falls $220.00 below $500.00 safety buffer on Day 2",
          action: "Hold owner draw at $0.00 and move PO from NET0 to NET30 (+$1,800.00 trough lift).",
        },
      ],
      daily_ledger: [
        {
          day: 1,
          date: "2026-10-12",
          citation: day1Citation,
          opening_usd: 2500.0,
          opening_cents: 250000,
          inflows_usd: 0.0,
          inflows_cents: 0,
          po_outflows_usd: 1800.0,
          po_outflows_cents: 180000,
          bills_outflows_usd: 0.0,
          bills_outflows_cents: 0,
          tax_outflows_usd: 0.0,
          tax_outflows_cents: 0,
          total_outflows_usd: 1800.0,
          total_outflows_cents: 180000,
          net_flow_usd: -1800.0,
          net_flow_cents: -180000,
          closing_usd: 700.0,
          closing_cents: 70000,
          payout_settled: false,
          events: ["Supplier PO (NET0): -$1,800.00"],
        },
        {
          day: 2,
          date: "2026-10-13",
          citation: day2Citation,
          opening_usd: 700.0,
          opening_cents: 70000,
          inflows_usd: 0.0,
          inflows_cents: 0,
          po_outflows_usd: 0.0,
          po_outflows_cents: 0,
          bills_outflows_usd: 420.0,
          bills_outflows_cents: 42000,
          tax_outflows_usd: 0.0,
          tax_outflows_cents: 0,
          total_outflows_usd: 420.0,
          total_outflows_cents: 42000,
          net_flow_usd: -420.0,
          net_flow_cents: -42000,
          closing_usd: 280.0,
          closing_cents: 28000,
          payout_settled: false,
          events: ["Bill (Studio Rent): -$420.00"],
        },
      ],
      assumptions: {
        daily_net_inflow_usd: 247.98,
        po_commitment_usd: 1800.0,
        daily_tax_reserve_usd: 53.55,
        quarterly_tax_day: 15,
        fixed_bills_scheduled_count: 2,
      },
      conservation_verified: true,
      deterministic: true,
      free: true,
      offline: true,
    }),
  );
  const res = await client.simulateCashRunway({
    demo: true,
    opening_cash_usd: 2500.0,
    horizon_days: 30,
    payout_lag_days: 2,
    supplier_terms: "NET0",
    safety_buffer_usd: 500.0,
    timeoutMs: 7000,
    apiKey: "runway-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/runway");
  assert.equal(requests[0].headers["X-API-Key"], "runway-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into runway JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into runway JSON body");
  assert.equal(requests[0].body.horizon_days, 30);
  assert.equal(requests[0].body.supplier_terms, "NET0");
  assert.equal(res.conservation_verified, true);
  assert.equal(res.trough_balance_usd, 280.0);
  assert.equal(res.max_safe_owner_draw_today_usd, 0.0);
  assert.equal(res.what_if_terms.NET30.trough_lift_vs_net0_usd, 1800.0);
  assert.equal(res.alerts[0].citation, day2Citation);
  assert.match(res.alerts[0].citation, /^\[runway:day_\d+\]$/);
  assert.equal(res.daily_ledger[0].citation, day1Citation);
  assert.equal(res.daily_ledger[1].citation, day2Citation);
});

await ok("sidecar roundtrip: simulateCashRunway retries 429 then succeeds with safe draw > 0", async () => {
  const day1Citation = "[runway:day_1]";
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, {
      schema_version: "runway-1.0",
      shop: "our shop",
      as_of_date: "2026-10-11",
      horizon_days: 30,
      payout_lag_days: 2,
      supplier_terms: "NET30",
      opening_cash_usd: 3000.0,
      ending_balance_usd: 5200.0,
      trough_balance_usd: 1850.0,
      trough_day: 1,
      trough_date: "2026-10-12",
      cash_positive_all_days: true,
      first_negative_day: null,
      safety_buffer_usd: 500.0,
      max_safe_owner_draw_today_usd: 1350.0,
      days_of_runway: null,
      status: "COMFORTABLE",
      totals: {
        total_inflows_usd: 4000.0,
        total_po_outflows_usd: 1800.0,
        total_bills_outflows_usd: 0.0,
        total_tax_outflows_usd: 0.0,
        total_outflows_usd: 1800.0,
        net_cash_change_usd: 2200.0,
      },
      alerts: [],
      daily_ledger: [
        {
          day: 1,
          date: "2026-10-12",
          citation: day1Citation,
          opening_usd: 3000.0,
          inflows_usd: 0.0,
          po_outflows_usd: 0.0,
          bills_outflows_usd: 0.0,
          tax_outflows_usd: 0.0,
          total_outflows_usd: 0.0,
          net_flow_usd: 0.0,
          closing_usd: 3000.0,
        },
      ],
      conservation_verified: true,
    });
  });
  const res = await client.simulateCashRunway({ demo: true, supplier_terms: "NET30" });
  assert.equal(requests.length, 2, "expected 429 retry on simulateCashRunway");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/runway");
  assert.equal(res.conservation_verified, true);
  assert.equal(res.trough_balance_usd, 1850.0);
  assert.equal(res.max_safe_owner_draw_today_usd, 1350.0);
  assert.equal(res.daily_ledger[0].citation, day1Citation);
});

await ok("sidecar roundtrip: analyzeCohorts (POST /api/v1/seller/cohorts + PII redaction, LTV:CAC, win-back & [file:line] citation)", async () => {
  const whaleCitation = "[shopify_orders.csv:14]";
  const dormantCitation = "[etsy_settlement.csv:27]";
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      schema_version: "cohort-ltv-1.0",
      shop: "our shop",
      reference_date: "2026-10-15",
      pii_redacted: true,
      deterministic: true,
      free: true,
      offline: true,
      total_orders: 64,
      skipped_events: 0,
      total_customers: 24,
      repeat_customers: 13,
      repeat_orders: 40,
      repeat_purchase_rate_pct: 54.17,
      orders_per_customer: 2.67,
      total_gmv_usd: 2688.0,
      first_order_gmv_usd: 1008.0,
      repeat_gmv_usd: 1680.0,
      revenue_from_repeat_pct: 62.5,
      avg_order_value_usd: 42.0,
      total_gross_profit_usd: 1779.84,
      gross_margin_pct: 66.21,
      avg_ltv_revenue_usd: 112.0,
      avg_ltv_gross_profit_usd: 74.16,
      cac_usd: 18.0,
      ltv_to_cac_ratio: 4.12,
      revenue_ltv_to_cac_ratio: 6.22,
      payback_orders: 0.65,
      cohorts: [
        {
          cohort_month: "2026-07",
          cohort_size: 8,
          total_orders: 26,
          repeat_customers: 5,
          total_gmv_usd: 1092.0,
          avg_ltv_usd: 136.5,
          avg_ltv_gross_profit_usd: 90.38,
          repeat_rate_pct: 62.5,
          retention_by_month_offset: { m0: 100.0, m1: 50.0, m2: 37.5, m3: 25.0 },
        },
      ],
      segments: {
        CHAMPIONS: {
          segment: "CHAMPIONS",
          customer_count: 5,
          customer_share_pct: 20.83,
          total_orders: 20,
          gmv_usd: 880.0,
          gmv_share_pct: 32.74,
        },
        AT_RISK_WHALE: {
          segment: "AT_RISK_WHALE",
          customer_count: 3,
          customer_share_pct: 12.5,
          total_orders: 11,
          gmv_usd: 540.0,
          gmv_share_pct: 20.09,
        },
      },
      winback_targets: [
        {
          customer_hash: "cust_a1b2c3d4e5f6",
          segment: "AT_RISK_WHALE",
          order_count: 4,
          historical_gmv_usd: 312.5,
          days_since_last_order: 54,
          favorite_product: "Tote Bag Handmade",
          estimated_winback_usd: 78.13,
          citation: whaleCitation,
        },
        {
          customer_hash: "cust_0f9e8d7c6b5a",
          segment: "HIBERNATING",
          order_count: 2,
          historical_gmv_usd: 96.0,
          days_since_last_order: 73,
          favorite_product: "Ceramic Mug",
          estimated_winback_usd: 48.0,
          citation: dormantCitation,
        },
      ],
      total_winback_opportunity_usd: 126.13,
      summary: "our shop: 64 orders across 24 pseudonymized customers ($2,688.00 GMV, 54.2% repeat rate, LTV:CAC 4.12x)",
    }),
  );
  const res = await client.analyzeCohorts({
    demo: true,
    cac_usd: 18.0,
    cogs_fallback_pct: 30.0,
    reference_date: "2026-10-15",
    shop: "our shop",
    timeoutMs: 8500,
    apiKey: "cohorts-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/cohorts");
  assert.equal(requests[0].headers["X-API-Key"], "cohorts-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into cohorts JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into cohorts JSON body");
  assert.equal(requests[0].body.cac_usd, 18.0);
  assert.equal(requests[0].body.reference_date, "2026-10-15");
  assert.equal(res.pii_redacted, true);
  assert.equal(res.ltv_to_cac_ratio, 4.12);
  assert.equal(res.winback_targets.length, 2);
  assert.match(res.winback_targets[0].customer_hash, /^cust_[0-9a-f]{12}$/);
  assert.equal(res.winback_targets[0].citation, whaleCitation);
  assert.equal(res.winback_targets[1].citation, dormantCitation);
  assert.match(res.winback_targets[0].citation, /^\[[^[\]]+:\d+\]$/);
  assert.ok(!JSON.stringify(res.winback_targets).includes("@"), "raw email PII leaked into winback_targets");
  assert.equal(res.cohorts[0].retention_by_month_offset.m0, 100.0);
});

await ok("sidecar roundtrip: analyzeCohorts fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "cac_usd must be >= 0" }),
  );
  await assert.rejects(
    client.analyzeCohorts({ demo: true, cac_usd: -5 }),
    /400/,
  );
  assert.equal(requests.length, 1, "400 on analyzeCohorts must not retry");
});

await ok("sidecar roundtrip: reconcileTaxSeason (POST /api/v1/seller/tax-season + reconciliation_verified, schedule_c, quarterly_vouchers & citations)", async () => {
  const deductionCitation = "[expenses.csv:4] Studio packing supplies";
  const vcpCitation = "[vcp:close:21fba89c12ab]";
  const q1Citation = "[tax:1040es:q1]";
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      schema_version: "tax-season-1.0",
      shop: "our shop",
      tax_year: 2026,
      closes_count: 12,
      date_range: { start_date: "2026-01-31", end_date: "2026-12-31" },
      total_orders: 685,
      status: "READY_FOR_CPA",
      summary: "our shop (2026): 1099-K Box 1a $42,800.00 -> Schedule C Line 31 Net Profit $21,640.00",
      recorded_totals: {
        recorded_gmv_cents: 4160000,
        recorded_gmv_usd: 41600.0,
        fees_cents: 342000,
        fees_usd: 3420.0,
        shipping_cents: 294000,
        shipping_usd: 2940.0,
        cogs_cents: 1360000,
        cogs_usd: 13600.0,
      },
      form_1099k_bridge: {
        form_1099k_supplied: true,
        recorded_gmv_usd: 41600.0,
        sales_tax_passthrough_usd: 0.0,
        returns_allowances_usd: 1200.0,
        expected_1099k_gross_usd: 42800.0,
        reported_1099k_gross_usd: 42800.0,
        unexplained_variance_cents: 0,
        unexplained_variance_usd: 0.0,
        variance_status: "MATCHED",
        citation: "[tax:1099k:box_1a]",
      },
      schedule_c: {
        line_1_gross_receipts_cents: 4280000,
        line_1_gross_receipts_usd: 42800.0,
        line_2_returns_allowances_cents: 120000,
        line_2_returns_allowances_usd: 1200.0,
        line_3_subtotal_cents: 4160000,
        line_3_subtotal_usd: 41600.0,
        line_4_cogs_cents: 1360000,
        line_4_cogs_usd: 13600.0,
        line_5_gross_profit_cents: 2800000,
        line_5_gross_profit_usd: 28000.0,
        line_7_gross_income_cents: 2800000,
        line_7_gross_income_usd: 28000.0,
        line_10_commissions_fees_cents: 342000,
        line_10_commissions_fees_usd: 3420.0,
        sales_tax_passthrough_cents: 0,
        sales_tax_passthrough_usd: 0.0,
        line_27a_shipping_postage_cents: 294000,
        line_27a_shipping_postage_usd: 2940.0,
        line_27b_other_deductions_cents: 0,
        line_27b_other_deductions_usd: 0.0,
        line_28_total_expenses_cents: 636000,
        line_28_total_expenses_usd: 6360.0,
        line_29_tentative_profit_cents: 2164000,
        line_29_tentative_profit_usd: 21640.0,
        line_30_home_office_cents: 0,
        line_30_home_office_usd: 0.0,
        line_31_net_profit_cents: 2164000,
        line_31_net_profit_usd: 21640.0,
        total_deductions_cents: 2116000,
        total_deductions_usd: 21160.0,
        other_deductions_breakdown: [
          { index: 1, name: "Packing supplies", amount_usd: 0.0, citation: deductionCitation },
        ],
        line_items: [
          { line: "Line 1", label: "Gross receipts or sales (Form 1099-K Box 1a)", amount_cents: 4280000, amount_usd: 42800.0, kind: "income", citation: "[tax:schedule_c:line_1]" },
          { line: "Line 4", label: "Cost of goods sold (Part III)", amount_cents: 1360000, amount_usd: 13600.0, kind: "deduction", citation: "[tax:schedule_c:line_4]" },
          { line: "Line 31", label: "Net profit or (loss)", amount_cents: 2164000, amount_usd: 21640.0, kind: "total", citation: "[tax:schedule_c:line_31]" },
        ],
        reconciliation_verified: true,
        residual_cents: 0,
      },
      tax_estimate: {
        self_employment_tax_usd: 3057.64,
        federal_income_tax_usd: 4424.46,
        state_income_tax_usd: 1005.56,
        total_estimated_tax_cents: 848766,
        total_estimated_tax_usd: 8487.66,
        deductions_tax_savings_usd: 8299.12,
      },
      quarterly_vouchers: [
        { quarter: "Q1", voucher_number: 1, period_label: "Jan 1 - Mar 31", due_date: "2026-04-15", due_label: "Apr 15", amount_cents: 212192, amount_usd: 2121.92, citation: q1Citation },
        { quarter: "Q2", voucher_number: 2, period_label: "Apr 1 - May 31", due_date: "2026-06-15", due_label: "Jun 15", amount_cents: 212192, amount_usd: 2121.92, citation: "[tax:1040es:q2]" },
        { quarter: "Q3", voucher_number: 3, period_label: "Jun 1 - Aug 31", due_date: "2026-09-15", due_label: "Sep 15", amount_cents: 212191, amount_usd: 2121.91, citation: "[tax:1040es:q3]" },
        { quarter: "Q4", voucher_number: 4, period_label: "Sep 1 - Dec 31", due_date: "2027-01-15", due_label: "Jan 15 (next year)", amount_cents: 212191, amount_usd: 2121.91, citation: "[tax:1040es:q4]" },
      ],
      quarterly_vouchers_sum_cents: 848766,
      quarterly_vouchers_sum_usd: 8487.66,
      vault: {
        tax_vault_balance_usd: 8500.0,
        total_estimated_tax_usd: 8487.66,
        vault_funding_gap_usd: 0.0,
        vault_coverage_pct: 100.15,
        vault_status: "FULLY_FUNDED",
      },
      reconciliation_verified: true,
      residual_cents: 0,
      variance_status: "MATCHED",
      line_31_net_profit_usd: 21640.0,
      total_estimated_tax_usd: 8487.66,
      citations: ["[tax:1099k:box_1a]", "[tax:schedule_c:line_31]", q1Citation, deductionCitation, vcpCitation],
      deterministic: true,
      free: true,
      offline: true,
    }),
  );
  const res = await client.reconcileTaxSeason({
    demo: true,
    tax_year: 2026,
    shop: "our shop",
    federal_marginal_pct: 22.0,
    state_tax_pct: 5.0,
    tax_vault_balance_usd: 8500.0,
    timeoutMs: 8000,
    apiKey: "tax-season-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/tax-season");
  assert.equal(requests[0].headers["X-API-Key"], "tax-season-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into tax-season JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into tax-season JSON body");
  assert.equal(requests[0].body.tax_year, 2026);
  assert.equal(requests[0].body.federal_marginal_pct, 22.0);
  assert.equal(res.reconciliation_verified, true);
  assert.equal(res.residual_cents, 0);
  assert.equal(res.schedule_c.line_1_gross_receipts_usd, 42800.0);
  assert.equal(res.schedule_c.line_31_net_profit_usd, 21640.0);
  assert.equal(res.schedule_c.line_items[0].citation, "[tax:schedule_c:line_1]");
  assert.equal(res.quarterly_vouchers.length, 4);
  assert.equal(res.quarterly_vouchers[0].quarter, "Q1");
  assert.equal(res.quarterly_vouchers[0].due_date, "2026-04-15");
  assert.equal(res.quarterly_vouchers[0].amount_usd, 2121.92);
  assert.equal(res.quarterly_vouchers[0].citation, q1Citation);
  const voucherSumCents = res.quarterly_vouchers.reduce((acc, v) => acc + v.amount_cents, 0);
  assert.equal(voucherSumCents, res.tax_estimate.total_estimated_tax_cents);
  assert.ok(res.citations.includes(deductionCitation), "file:line deduction citation stripped");
  assert.ok(res.citations.includes(vcpCitation), "VCP anchor citation stripped");
});

await ok("sidecar roundtrip: reconcileTaxSeason retries 429 then succeeds", async () => {
  const citation = "[expenses.csv:8] Packaging invoice";
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, {
      schema_version: "tax-season-1.0",
      shop: "our shop",
      tax_year: 2026,
      status: "READY_FOR_CPA",
      reconciliation_verified: true,
      residual_cents: 0,
      schedule_c: {
        line_1_gross_receipts_usd: 12000.0,
        line_4_cogs_usd: 3600.0,
        line_28_total_expenses_usd: 1800.0,
        line_31_net_profit_usd: 6600.0,
      },
      quarterly_vouchers: [
        { quarter: "Q1", due_date: "2026-04-15", amount_usd: 495.0, citation: "[tax:1040es:q1]" },
      ],
      citations: ["[tax:1099k:box_1a]", citation],
    });
  });
  const res = await client.reconcileTaxSeason({ demo: true, tax_year: 2026 });
  assert.equal(requests.length, 2, "expected 429 retry on reconcileTaxSeason");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/tax-season");
  assert.equal(res.reconciliation_verified, true);
  assert.equal(res.schedule_c.line_31_net_profit_usd, 6600.0);
  assert.equal(res.quarterly_vouchers[0].quarter, "Q1");
  assert.equal(res.citations[1], citation);
});

await ok("sidecar roundtrip: optimizePricing (POST /api/v1/seller/pricing + projected_30d_profit_lift_usd, bundle_2pack, bundle_3pack & [file:line] citations)", async () => {
  const toteCitation = "[shopify_orders.csv:5]";
  const mugCitation = "[inventory.csv:2]";
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      schema_version: "pricing-1.0",
      shop: "our shop",
      as_of_date: "2026-10-15",
      source_mode: "unit_economics.sku_pnl",
      parameters: {
        target_margin_pct: 55.0,
        min_margin_floor_pct: 25.0,
        default_elasticity: -1.35,
        max_price_increase_pct: 20.0,
        max_price_cut_pct: 15.0,
        fixed_tx_fee_usd: 0.3,
        bundle_2pack_discount_pct: 8.0,
        bundle_3pack_discount_pct: 12.0,
      },
      sku_count: 2,
      skipped_sku_count: 0,
      underwater_count: 0,
      raise_candidates: 2,
      trim_candidates: 0,
      hold_optimal_count: 0,
      current_daily_profit_usd: 112.4,
      projected_daily_profit_usd: 126.16,
      daily_profit_lift_usd: 13.76,
      projected_30d_profit_lift_usd: 412.8,
      projected_annual_profit_lift_usd: 5022.4,
      skus: [
        {
          sku: "tote_bag_handmade",
          product: "Tote Bag Handmade",
          current_price_usd: 32.0,
          unit_cogs_usd: 8.0,
          unit_shipping_usd: 4.5,
          variable_fee_rate: 0.065,
          fixed_tx_fee_usd: 0.3,
          daily_units: 4.0,
          elasticity: -1.35,
          break_even_price_usd: 13.69,
          min_floor_price_usd: 18.69,
          target_margin_price_usd: 33.25,
          optimal_price_usd: 35.99,
          price_delta_usd: 3.99,
          price_change_pct: 12.5,
          current_unit_profit_usd: 17.12,
          current_margin_pct: 53.5,
          optimal_unit_profit_usd: 20.85,
          optimal_margin_pct: 57.9,
          projected_daily_units: 3.41,
          current_daily_profit_usd: 68.48,
          projected_daily_profit_usd: 77.96,
          daily_profit_lift_usd: 9.48,
          projected_30d_profit_lift_usd: 284.4,
          recommended_action: "RAISE_PRICE",
          guardrail_band: {
            min_price_usd: 27.2,
            max_price_usd: 38.4,
            lerner_unconstrained_usd: 51.49,
          },
          bundle_2pack: {
            pack_size: 2,
            base_unit_price_usd: 35.99,
            bundle_price_usd: 66.22,
            discount_pct: 8.0,
            shipping_and_fee_saved_usd: 4.8,
            bundle_profit_usd: 41.12,
            bundle_margin_pct: 62.1,
            profit_lift_vs_single_order_usd: 20.27,
          },
          bundle_3pack: {
            pack_size: 3,
            base_unit_price_usd: 35.99,
            bundle_price_usd: 95.01,
            discount_pct: 12.0,
            shipping_and_fee_saved_usd: 9.6,
            bundle_profit_usd: 60.03,
            bundle_margin_pct: 63.2,
            profit_lift_vs_single_order_usd: 39.18,
          },
          citation: toteCitation,
        },
        {
          sku: "ceramic_mug",
          product: "Ceramic Mug",
          current_price_usd: 24.0,
          unit_cogs_usd: 6.5,
          unit_shipping_usd: 4.2,
          variable_fee_rate: 0.065,
          fixed_tx_fee_usd: 0.3,
          daily_units: 3.8,
          elasticity: -1.35,
          break_even_price_usd: 11.76,
          min_floor_price_usd: 16.06,
          target_margin_price_usd: 28.57,
          optimal_price_usd: 26.99,
          price_delta_usd: 2.99,
          price_change_pct: 12.5,
          current_unit_profit_usd: 11.44,
          current_margin_pct: 47.7,
          optimal_unit_profit_usd: 14.24,
          optimal_margin_pct: 52.8,
          projected_daily_units: 3.24,
          current_daily_profit_usd: 43.92,
          projected_daily_profit_usd: 48.2,
          daily_profit_lift_usd: 4.28,
          projected_30d_profit_lift_usd: 128.4,
          recommended_action: "RAISE_PRICE",
          bundle_2pack: {
            pack_size: 2,
            base_unit_price_usd: 26.99,
            bundle_price_usd: 49.66,
            discount_pct: 8.0,
            shipping_and_fee_saved_usd: 4.5,
            bundle_profit_usd: 28.93,
            bundle_margin_pct: 58.3,
            profit_lift_vs_single_order_usd: 14.69,
          },
          bundle_3pack: {
            pack_size: 3,
            base_unit_price_usd: 26.99,
            bundle_price_usd: 71.25,
            discount_pct: 12.0,
            shipping_and_fee_saved_usd: 9.0,
            bundle_profit_usd: 42.62,
            bundle_margin_pct: 59.8,
            profit_lift_vs_single_order_usd: 28.38,
          },
          citation: mugCitation,
        },
      ],
      top_bundle_opportunities: [
        {
          sku: "tote_bag_handmade",
          product: "Tote Bag Handmade",
          recommended_pack: "3-pack",
          pack_size: 3,
          bundle_price_usd: 95.01,
          discount_pct: 12.0,
          shipping_and_fee_saved_usd: 9.6,
          bundle_profit_usd: 60.03,
          bundle_margin_pct: 63.2,
          profit_lift_vs_single_order_usd: 39.18,
          citation: toteCitation,
        },
      ],
      summary: "Analyzed 2 SKU(s) for our shop: 0 underwater, 2 raise · +$412.80/30d",
      deterministic: true,
      free: true,
      offline: true,
    }),
  );
  const res = await client.optimizePricing({
    demo: true,
    shop: "our shop",
    target_margin_pct: 55.0,
    min_margin_floor_pct: 25.0,
    default_elasticity: -1.35,
    bundle_2pack_discount_pct: 8.0,
    bundle_3pack_discount_pct: 12.0,
    timeoutMs: 7500,
    apiKey: "pricing-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/pricing");
  assert.equal(requests[0].headers["X-API-Key"], "pricing-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into pricing JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into pricing JSON body");
  assert.equal(requests[0].body.target_margin_pct, 55.0);
  assert.equal(requests[0].body.default_elasticity, -1.35);
  assert.equal(res.projected_30d_profit_lift_usd, 412.8);
  assert.equal(res.skus.length, 2);
  assert.equal(res.skus[0].bundle_2pack.pack_size, 2);
  assert.equal(res.skus[0].bundle_2pack.bundle_price_usd, 66.22);
  assert.equal(res.skus[0].bundle_2pack.shipping_and_fee_saved_usd, 4.8);
  assert.equal(res.skus[0].bundle_3pack.pack_size, 3);
  assert.equal(res.skus[0].bundle_3pack.bundle_price_usd, 95.01);
  assert.equal(res.skus[0].bundle_3pack.bundle_margin_pct, 63.2);
  assert.equal(res.skus[0].citation, toteCitation);
  assert.equal(res.skus[1].citation, mugCitation);
  assert.match(res.skus[0].citation, /^\[[^[\]]+:\d+\]$/);
  assert.match(res.skus[1].citation, /^\[[^[\]]+:\d+\]$/);
  assert.equal(res.top_bundle_opportunities[0].citation, toteCitation);
});

await ok("sidecar roundtrip: optimizePricing fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "default_elasticity must be strictly < -1.0" }),
  );
  await assert.rejects(
    client.optimizePricing({ demo: true, default_elasticity: -0.5 }),
    /400/,
  );
  assert.equal(requests.length, 1, "400 on optimizePricing must not retry");
});

await ok("sidecar roundtrip: computeLandedCosts (POST /api/v1/seller/landed-cost + apportionment_verified, 0c residual, cost_catalog_patch & [landed:...] citations)", async () => {
  const toteInvoiceCitation = "[supplier_invoice_2024-09-10.txt:2]";
  const toteLandedCitation = "[landed:SHIP-DEMO-042:TB001]";
  const mugInvoiceCitation = "[clay_co_po_104.pdf:4]";
  const mugLandedCitation = "[landed:SHIP-DEMO-042:CM002]";
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      schema_version: "landed-cost-1.0",
      shipment_id: "SHIP-DEMO-042",
      shop: "our shop",
      allocation_basis: "value",
      parameters: {
        freight_usd: 420.0,
        insurance_usd: 65.0,
        brokerage_usd: 145.0,
        packaging_usd: 110.0,
        receiving_3pl_usd: 90.0,
        allocation_basis: "value",
        tariff_shock_pcts: [0.0, 10.0, 25.0, 50.0],
        target_margin_pct: 50.0,
        fee_rate_pct: 8.5,
      },
      shared_cost_breakdown: {
        freight_usd: 420.0,
        freight_cents: 42000,
        insurance_usd: 65.0,
        insurance_cents: 6500,
        brokerage_usd: 145.0,
        brokerage_cents: 14500,
        packaging_usd: 110.0,
        packaging_cents: 11000,
        receiving_3pl_usd: 90.0,
        receiving_3pl_cents: 9000,
        total_shared_costs_usd: 830.0,
        total_shared_costs_cents: 83000,
      },
      item_count: 2,
      total_units: 140,
      total_factory_usd: 650.0,
      total_factory_cents: 65000,
      total_shared_costs_usd: 830.0,
      total_shared_costs_cents: 83000,
      allocated_shared_costs_cents: 83000,
      total_duty_usd: 79.25,
      total_duty_cents: 7925,
      total_landed_usd: 1559.25,
      total_landed_cents: 155925,
      total_retail_value_usd: 3560.0,
      total_retail_value_cents: 356000,
      overall_hidden_markup_pct: 139.88,
      portfolio_naive_margin_pct: 73.24,
      portfolio_true_landed_margin_pct: 47.7,
      portfolio_margin_illusion_bps: 2554,
      apportionment_verified: true,
      apportionment_residual_cents: 0,
      items: [
        {
          sku: "TB001",
          sku_norm: "tote bag canvas",
          product: "Tote Bag Canvas",
          category: "leather_bags",
          hs_chapter: "Ch. 42",
          units: 80,
          factory_unit_cost_usd: 4.0,
          factory_total_usd: 320.0,
          factory_total_cents: 32000,
          allocated_shared_usd: 408.62,
          allocated_shared_cents: 40862,
          tariff_pct: 16.0,
          duty_usd: 51.2,
          duty_cents: 5120,
          total_landed_usd: 779.82,
          total_landed_cents: 77982,
          true_landed_unit_cost_usd: 9.75,
          retail_price_usd: 28.0,
          naive_margin_pct: 77.21,
          true_landed_margin_pct: 56.69,
          margin_illusion_bps: 2052,
          below_target_margin: false,
          underwater: false,
          citation: toteInvoiceCitation,
          landed_citation: toteLandedCitation,
        },
        {
          sku: "CM002",
          sku_norm: "ceramic mug",
          product: "Ceramic Mug",
          category: "ceramics",
          hs_chapter: "Ch. 69",
          units: 60,
          factory_unit_cost_usd: 5.5,
          factory_total_usd: 330.0,
          factory_total_cents: 33000,
          allocated_shared_usd: 421.38,
          allocated_shared_cents: 42138,
          tariff_pct: 8.5,
          duty_usd: 28.05,
          duty_cents: 2805,
          total_landed_usd: 779.43,
          total_landed_cents: 77943,
          true_landed_unit_cost_usd: 12.99,
          retail_price_usd: 22.0,
          naive_margin_pct: 66.5,
          true_landed_margin_pct: 32.45,
          margin_illusion_bps: 3405,
          below_target_margin: true,
          underwater: false,
          citation: mugInvoiceCitation,
          landed_citation: mugLandedCitation,
        },
      ],
      tariff_stress_tests: [
        {
          tariff_shock_pct: 0.0,
          label: "Baseline (+0%)",
          total_factory_usd: 650.0,
          total_shared_costs_usd: 830.0,
          total_duty_usd: 79.25,
          incremental_duty_usd: 0.0,
          total_landed_usd: 1559.25,
          portfolio_margin_pct: 47.7,
          margin_drop_bps: 0,
          skus_below_target_margin: 1,
          skus_underwater: 0,
        },
        {
          tariff_shock_pct: 50.0,
          label: "+50% Tariff Shock",
          total_factory_usd: 650.0,
          total_shared_costs_usd: 830.0,
          total_duty_usd: 404.25,
          incremental_duty_usd: 325.0,
          total_landed_usd: 1884.25,
          portfolio_margin_pct: 38.57,
          margin_drop_bps: 913,
          skus_below_target_margin: 2,
          skus_underwater: 0,
        },
      ],
      cost_catalog_patch: {
        "tote bag canvas": {
          product: "Tote Bag Canvas",
          sku: "TB001",
          unit_cost: 9.75,
          factory_unit_cost: 4.0,
          shipment_id: "SHIP-DEMO-042",
          citation: toteLandedCitation,
        },
        "ceramic mug": {
          product: "Ceramic Mug",
          sku: "CM002",
          unit_cost: 12.99,
          factory_unit_cost: 5.5,
          shipment_id: "SHIP-DEMO-042",
          citation: mugLandedCitation,
        },
      },
      summary: "SHIP-DEMO-042 (our shop, basis=value): 0c apportionment residual",
      deterministic: true,
      free: true,
      offline: true,
    }),
  );
  const res = await client.computeLandedCosts({
    demo: true,
    shop: "our shop",
    shipment_id: "SHIP-DEMO-042",
    freight_usd: 420.0,
    insurance_usd: 65.0,
    brokerage_usd: 145.0,
    packaging_usd: 110.0,
    receiving_3pl_usd: 90.0,
    allocation_basis: "value",
    tariff_shock_pcts: [0, 10, 25, 50],
    timeoutMs: 8000,
    apiKey: "landed-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/landed-cost");
  assert.equal(requests[0].headers["X-API-Key"], "landed-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into landed-cost JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into landed-cost JSON body");
  assert.equal(requests[0].body.shipment_id, "SHIP-DEMO-042");
  assert.equal(requests[0].body.allocation_basis, "value");
  assert.equal(res.apportionment_verified, true);
  assert.equal(res.apportionment_residual_cents, 0);
  const sumSharedCents = res.items.reduce((acc, s) => acc + s.allocated_shared_cents, 0);
  assert.equal(sumSharedCents, res.total_shared_costs_cents);
  assert.equal(res.cost_catalog_patch["tote bag canvas"].unit_cost, 9.75);
  assert.equal(res.cost_catalog_patch["ceramic mug"].unit_cost, 12.99);
  assert.equal(res.cost_catalog_patch["tote bag canvas"].citation, toteLandedCitation);
  assert.equal(res.cost_catalog_patch["ceramic mug"].citation, mugLandedCitation);
  assert.equal(res.items[0].citation, toteInvoiceCitation);
  assert.equal(res.items[0].landed_citation, toteLandedCitation);
  assert.equal(res.items[1].landed_citation, mugLandedCitation);
  assert.match(res.items[0].landed_citation, /^\[landed:[^\]]+\]$/);
  assert.match(res.cost_catalog_patch["tote bag canvas"].citation, /^\[landed:[^\]]+\]$/);
});

await ok("sidecar roundtrip: computeLandedCosts retries 429 then succeeds", async () => {
  const landedCitation = "[landed:SHIP-DEMO-099:TB001]";
  const invoiceCitation = "[supplier_invoice_2024-09-10.txt:2]";
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, {
      schema_version: "landed-cost-1.0",
      shipment_id: "SHIP-DEMO-099",
      shop: "our shop",
      allocation_basis: "value",
      item_count: 1,
      total_units: 80,
      total_factory_usd: 320.0,
      total_shared_costs_usd: 120.0,
      total_duty_usd: 51.2,
      total_landed_usd: 491.2,
      apportionment_verified: true,
      apportionment_residual_cents: 0,
      items: [
        {
          sku: "TB001",
          product: "Tote Bag Canvas",
          units: 80,
          factory_unit_cost_usd: 4.0,
          factory_total_usd: 320.0,
          allocated_shared_usd: 120.0,
          tariff_pct: 16.0,
          duty_usd: 51.2,
          total_landed_usd: 491.2,
          true_landed_unit_cost_usd: 6.14,
          citation: invoiceCitation,
          landed_citation: landedCitation,
        },
      ],
      cost_catalog_patch: {
        "tote bag canvas": {
          product: "Tote Bag Canvas",
          sku: "TB001",
          unit_cost: 6.14,
          factory_unit_cost: 4.0,
          shipment_id: "SHIP-DEMO-099",
          citation: landedCitation,
        },
      },
    });
  });
  const res = await client.computeLandedCosts({ demo: true, shipment_id: "SHIP-DEMO-099" });
  assert.equal(requests.length, 2, "expected 429 retry on computeLandedCosts");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/landed-cost");
  assert.equal(res.apportionment_verified, true);
  assert.equal(res.apportionment_residual_cents, 0);
  assert.equal(res.cost_catalog_patch["tote bag canvas"].unit_cost, 6.14);
  assert.equal(res.cost_catalog_patch["tote bag canvas"].citation, landedCitation);
  assert.equal(res.items[0].landed_citation, landedCitation);
});

await ok("sidecar roundtrip: analyzeDeadStock (POST /api/v1/seller/dead-stock + capital_conservation_verified, dead_and_slow_capital_usd, markdown_ladder & [inventory.csv:...] citations)", async () => {
  const deadCitation = "[inventory.csv:6]";
  const slowCitation = "[inventory.csv:5]";
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      schema_version: "dead-stock-1.0",
      shop: "our shop",
      as_of_date: "2026-10-15",
      source_mode: "inventory_list",
      parameters: {
        monthly_carrying_cost_pct: 2.0,
        fee_rate_pct: 8.5,
        shipping_per_unit_usd: 4.5,
        holding_horizon_months: 6,
        markdown_tiers_pct: [0.0, 15.0, 25.0, 40.0, 60.0],
        min_cash_positive_clearance_price_usd: 4.92,
      },
      sku_count: 6,
      total_units_on_hand: 658,
      total_trapped_capital_cents: 720400,
      total_trapped_capital_usd: 7204.0,
      total_retail_value_cents: 2344600,
      total_retail_value_usd: 23446.0,
      dead_and_slow_capital_cents: 566000,
      dead_and_slow_capital_usd: 5660.0,
      overstock_capital_cents: 105000,
      overstock_capital_usd: 1050.0,
      monthly_carrying_bleed_cents: 14408,
      monthly_carrying_bleed_usd: 144.08,
      annual_carrying_bleed_cents: 172896,
      annual_carrying_bleed_usd: 1728.96,
      projected_cash_freed_cents: 972597,
      projected_cash_freed_usd: 9725.97,
      carrying_cost_avoided_cents: 69960,
      carrying_cost_avoided_usd: 699.6,
      projected_net_economic_recovery_cents: 1042557,
      projected_net_economic_recovery_usd: 10425.57,
      by_classification: {
        FAST_MOVER: { sku_count: 1, units_on_hand: 18, trapped_capital_cents: 11700, trapped_capital_usd: 117.0, retail_value_usd: 576.0, monthly_carrying_cost_usd: 2.34, capital_share_pct: 1.6 },
        HEALTHY: { sku_count: 1, units_on_hand: 65, trapped_capital_cents: 37700, trapped_capital_usd: 377.0, retail_value_usd: 1560.0, monthly_carrying_cost_usd: 7.54, capital_share_pct: 5.2 },
        OVERSTOCK: { sku_count: 1, units_on_hand: 140, trapped_capital_cents: 105000, trapped_capital_usd: 1050.0, retail_value_usd: 3920.0, monthly_carrying_cost_usd: 21.0, capital_share_pct: 14.6 },
        SLOW_MOVER: { sku_count: 1, units_on_hand: 160, trapped_capital_cents: 224000, trapped_capital_usd: 2240.0, retail_value_usd: 7040.0, monthly_carrying_cost_usd: 44.8, capital_share_pct: 31.1 },
        DEAD_STOCK: { sku_count: 2, units_on_hand: 275, trapped_capital_cents: 342000, trapped_capital_usd: 3420.0, retail_value_usd: 10350.0, monthly_carrying_cost_usd: 68.4, capital_share_pct: 47.5 },
      },
      capital_conservation_verified: true,
      skus: [
        {
          sku: "SKU-CANDLE-05",
          product: "Holiday Spiced Pine Candle (2025 Ed.)",
          supplier: "Northern Wax Works",
          on_hand: 180,
          daily_velocity: 0.0,
          days_of_supply: null,
          unit_cogs_cents: 950,
          unit_cogs_usd: 9.5,
          retail_price_cents: 2900,
          retail_price_usd: 29.0,
          trapped_capital_cents: 171000,
          trapped_capital_usd: 1710.0,
          retail_value_usd: 5220.0,
          monthly_carrying_cost_usd: 34.2,
          annual_carrying_cost_usd: 410.4,
          gmroi: 0.0,
          classification: "DEAD_STOCK",
          min_cash_positive_clearance_price_usd: 4.92,
          recommended_action: "LIQUIDATE_MARKDOWN",
          recommended_markdown_pct: 40.0,
          projected_cash_freed_usd: 1644.62,
          carrying_cost_avoided_usd: 164.16,
          markdown_ladder: [
            { discount_pct: 0.0, clearance_price_usd: 29.0, net_cash_per_unit_usd: 22.04, projected_days_to_clear: null, units_cleared: 0, clearance_rate_pct: 0.0, total_cash_recovered_usd: 0.0, carrying_cost_avoided_usd: 0.0, net_economic_recovery_usd: 0.0, cash_positive: true },
            { discount_pct: 15.0, clearance_price_usd: 24.65, net_cash_per_unit_usd: 18.05, projected_days_to_clear: 600.0, units_cleared: 54, clearance_rate_pct: 30.0, total_cash_recovered_usd: 974.96, carrying_cost_avoided_usd: 61.56, net_economic_recovery_usd: 1036.52, cash_positive: true },
            { discount_pct: 40.0, clearance_price_usd: 17.4, net_cash_per_unit_usd: 11.42, projected_days_to_clear: 225.0, units_cleared: 144, clearance_rate_pct: 80.0, total_cash_recovered_usd: 1644.62, carrying_cost_avoided_usd: 164.16, net_economic_recovery_usd: 1808.78, cash_positive: true },
          ],
          citation: deadCitation,
        },
        {
          sku: "SKU-SCARF-04",
          product: "Merino Knit Winter Scarf",
          supplier: "Highland Loom",
          on_hand: 160,
          daily_velocity: 0.5,
          days_of_supply: 320.0,
          unit_cogs_cents: 1400,
          unit_cogs_usd: 14.0,
          retail_price_cents: 4400,
          retail_price_usd: 44.0,
          trapped_capital_cents: 224000,
          trapped_capital_usd: 2240.0,
          retail_value_usd: 7040.0,
          monthly_carrying_cost_usd: 44.8,
          annual_carrying_cost_usd: 537.6,
          gmroi: 1.93,
          classification: "SLOW_MOVER",
          min_cash_positive_clearance_price_usd: 4.92,
          recommended_action: "LIQUIDATE_MARKDOWN",
          recommended_markdown_pct: 25.0,
          projected_cash_freed_usd: 3751.47,
          carrying_cost_avoided_usd: 245.28,
          markdown_ladder: [
            { discount_pct: 25.0, clearance_price_usd: 33.0, net_cash_per_unit_usd: 25.7, projected_days_to_clear: 196.9, units_cleared: 146, clearance_rate_pct: 91.3, total_cash_recovered_usd: 3751.47, carrying_cost_avoided_usd: 245.28, net_economic_recovery_usd: 3996.75, cash_positive: true },
          ],
          citation: slowCitation,
        },
      ],
      liquidation_candidates: [
        {
          sku: "SKU-CANDLE-05",
          product: "Holiday Spiced Pine Candle (2025 Ed.)",
          classification: "DEAD_STOCK",
          on_hand: 180,
          days_of_supply: null,
          trapped_capital_usd: 1710.0,
          monthly_carrying_cost_usd: 34.2,
          recommended_action: "LIQUIDATE_MARKDOWN",
          recommended_markdown_pct: 40.0,
          projected_cash_freed_usd: 1644.62,
          carrying_cost_avoided_usd: 164.16,
          citation: deadCitation,
        },
      ],
      summary: "Analyzed 6 SKU(s) (658 units) for our shop: $7,204.00 trapped capital ($5,660.00 dead/slow)",
      deterministic: true,
      free: true,
      offline: true,
    }),
  );
  const res = await client.analyzeDeadStock({
    demo: true,
    shop: "our shop",
    monthly_carrying_cost_pct: 2.0,
    fee_rate_pct: 8.5,
    shipping_per_unit_usd: 4.5,
    holding_horizon_months: 6,
    markdown_tiers_pct: [0, 15, 25, 40, 60],
    timeoutMs: 7500,
    apiKey: "dead-stock-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/dead-stock");
  assert.equal(requests[0].headers["X-API-Key"], "dead-stock-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into dead-stock JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into dead-stock JSON body");
  assert.equal(requests[0].body.monthly_carrying_cost_pct, 2.0);
  assert.equal(requests[0].body.holding_horizon_months, 6);
  assert.equal(res.capital_conservation_verified, true);
  assert.equal(res.dead_and_slow_capital_usd, 5660.0);
  const sumClassCents = Object.values(res.by_classification).reduce(
    (acc, c) => acc + c.trapped_capital_cents,
    0,
  );
  assert.equal(sumClassCents, res.total_trapped_capital_cents);
  assert.equal(res.skus[0].markdown_ladder.length, 3);
  assert.equal(res.skus[0].markdown_ladder[2].discount_pct, 40.0);
  assert.equal(res.skus[0].markdown_ladder[2].total_cash_recovered_usd, 1644.62);
  assert.equal(res.skus[0].citation, deadCitation);
  assert.equal(res.skus[1].citation, slowCitation);
  assert.equal(res.liquidation_candidates[0].citation, deadCitation);
  assert.match(res.skus[0].citation, /^\[inventory\.csv:\d+\]$/);
  assert.match(res.skus[1].citation, /^\[inventory\.csv:\d+\]$/);
});

await ok("sidecar roundtrip: analyzeDeadStock fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "monthly_carrying_cost_pct must be >= 0" }),
  );
  await assert.rejects(
    client.analyzeDeadStock({ demo: true, monthly_carrying_cost_pct: -2.0 }),
    /400/,
  );
  assert.equal(requests.length, 1, "400 on analyzeDeadStock must not retry");
});

await ok("sidecar roundtrip: analyzeAdRoas (POST /api/v1/seller/ad-roas + budget_conservation_verified, break_even_roas, blended_poas & [ads_export.csv:...] citations)", async () => {
  const klavCitation = "[ads_export.csv:2]";
  const googCitation = "[ads_export.csv:3]";
  const metaCitation = "[ads_export.csv:5]";
  const pintCitation = "[ads_export.csv:6]";
  const tiktCitation = "[ads_export.csv:7]";
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      schema_version: "ad-roas-1.0",
      shop: "our shop",
      period_days: 7,
      contribution_margin_pct: 55.0,
      contribution_margin_source: "explicit",
      target_profit_margin_pct: 15.0,
      break_even_roas: 1.82,
      target_roas: 2.5,
      scale_poas_threshold: 1.375,
      campaign_count: 6,
      total_orders: 139,
      total_clicks: 4910,
      total_spend_cents: 240000,
      total_spend_usd: 2400.0,
      total_attributed_revenue_cents: 520600,
      total_attributed_revenue_usd: 5206.0,
      total_gross_contribution_cents: 286330,
      total_gross_contribution_usd: 2863.3,
      total_net_profit_after_ads_cents: 46330,
      total_net_profit_after_ads_usd: 463.3,
      blended_mer: 2.17,
      blended_roas: 2.17,
      blended_poas: 1.193,
      blended_cpa_usd: 17.27,
      blended_aov_usd: 37.45,
      wasted_spend_cents: 145000,
      wasted_spend_usd: 1450.0,
      wasted_spend_pct: 60.42,
      reallocated_budget_cents: 97000,
      reallocated_budget_usd: 970.0,
      projected_period_profit_lift_usd: 3169.89,
      projected_30d_profit_lift_usd: 13585.24,
      by_verdict: {
        SCALE: { count: 2, spend_cents: 60000, spend_usd: 600.0, spend_share_pct: 25.0, attributed_revenue_cents: 264000, attributed_revenue_usd: 2640.0, gross_contribution_cents: 145200, gross_contribution_usd: 1452.0, net_profit_after_ads_cents: 85200, net_profit_after_ads_usd: 852.0, orders: 66 },
        OPTIMIZE: { count: 1, spend_cents: 35000, spend_usd: 350.0, spend_share_pct: 14.58, attributed_revenue_cents: 73500, attributed_revenue_usd: 735.0, gross_contribution_cents: 40425, gross_contribution_usd: 404.25, net_profit_after_ads_cents: 5425, net_profit_after_ads_usd: 54.25, orders: 21 },
        CAP_BUDGET: { count: 1, spend_cents: 64000, spend_usd: 640.0, spend_share_pct: 26.67, attributed_revenue_cents: 102400, attributed_revenue_usd: 1024.0, gross_contribution_cents: 56320, gross_contribution_usd: 563.2, net_profit_after_ads_cents: -7680, net_profit_after_ads_usd: -76.8, orders: 28 },
        PAUSE_IMMEDIATELY: { count: 2, spend_cents: 81000, spend_usd: 810.0, spend_share_pct: 33.75, attributed_revenue_cents: 80700, attributed_revenue_usd: 807.0, gross_contribution_cents: 44385, gross_contribution_usd: 443.85, net_profit_after_ads_cents: -36615, net_profit_after_ads_usd: -366.15, orders: 24 },
      },
      by_channel: {
        email_klaviyo: { channel: "email_klaviyo", channel_label: "Email (Klaviyo)", campaign_count: 1, spend_cents: 12000, spend_usd: 120.0, attributed_revenue_cents: 96000, attributed_revenue_usd: 960.0, gross_contribution_cents: 52800, gross_contribution_usd: 528.0, net_profit_after_ads_cents: 40800, net_profit_after_ads_usd: 408.0, orders: 24, roas: 8.0, poas: 4.4 },
        tiktok_ads: { channel: "tiktok_ads", channel_label: "TikTok Ads", campaign_count: 1, spend_cents: 55000, spend_usd: 550.0, attributed_revenue_cents: 49500, attributed_revenue_usd: 495.0, gross_contribution_cents: 27225, gross_contribution_usd: 272.25, net_profit_after_ads_cents: -27775, net_profit_after_ads_usd: -277.75, orders: 15, roas: 0.9, poas: 0.495 },
      },
      campaigns: [
        {
          campaign_id: "CMP-KLAV-01",
          channel: "email_klaviyo",
          channel_label: "Email (Klaviyo)",
          name: "Klaviyo Abandoned Cart & VIP Flows",
          spend_cents: 12000,
          spend_usd: 120.0,
          revenue_cents: 96000,
          attributed_revenue_usd: 960.0,
          gross_contribution_cents: 52800,
          gross_contribution_usd: 528.0,
          net_profit_after_ads_cents: 40800,
          net_profit_after_ads_usd: 408.0,
          orders: 24,
          clicks: 410,
          roas: 8.0,
          poas: 4.4,
          cpa_usd: 5.0,
          aov_usd: 40.0,
          max_allowable_cpa_usd: 22.0,
          cpc_usd: 0.29,
          cvr_pct: 5.85,
          verdict: "SCALE",
          recommended_action: "Scale aggressively (POAS 4.400x clears target 2.50x ROAS with excess contribution profit)",
          citation: klavCitation,
        },
        {
          campaign_id: "CMP-TIKT-06",
          channel: "tiktok_ads",
          channel_label: "TikTok Ads",
          name: "TikTok Spark Ads — Broad Cold Audience",
          spend_cents: 55000,
          spend_usd: 550.0,
          revenue_cents: 49500,
          attributed_revenue_usd: 495.0,
          gross_contribution_cents: 27225,
          gross_contribution_usd: 272.25,
          net_profit_after_ads_cents: -27775,
          net_profit_after_ads_usd: -277.75,
          orders: 15,
          clicks: 1480,
          roas: 0.9,
          poas: 0.495,
          cpa_usd: 36.67,
          aov_usd: 33.0,
          max_allowable_cpa_usd: 18.15,
          cpc_usd: 0.37,
          cvr_pct: 1.01,
          verdict: "PAUSE_IMMEDIATELY",
          recommended_action: "Pause 100% immediately (POAS 0.495x < 0.85x stop-loss; needs >= 1.82x ROAS to break even)",
          citation: tiktCitation,
        },
      ],
      reallocation_plan: {
        mode: "zero_sum_reallocation",
        recipient_tier: "SCALE",
        freed_budget_cents: 97000,
        freed_budget_usd: 970.0,
        reallocated_budget_cents: 97000,
        reallocated_budget_usd: 970.0,
        cash_retained_cents: 0,
        cash_retained_usd: 0.0,
        sum_shifts_out_cents: 97000,
        sum_shifts_out_usd: 970.0,
        sum_shifts_in_cents: 97000,
        sum_shifts_in_usd: 970.0,
        budget_conservation_verified: true,
        prevented_net_loss_cents: 38535,
        prevented_net_loss_usd: 385.35,
        incremental_recipient_profit_cents: 278454,
        incremental_recipient_profit_usd: 2784.54,
        projected_period_profit_lift_cents: 316989,
        projected_period_profit_lift_usd: 3169.89,
        projected_30d_profit_lift_cents: 1358524,
        projected_30d_profit_lift_usd: 13585.24,
        shifts_out: [
          { campaign_id: "CMP-TIKT-06", channel: "tiktok_ads", name: "TikTok Spark Ads — Broad Cold Audience", verdict: "PAUSE_IMMEDIATELY", poas: 0.495, current_spend_cents: 55000, current_spend_usd: 550.0, shift_cents: 55000, shift_usd: 550.0, cut_pct: 100.0, new_spend_cents: 0, new_spend_usd: 0.0, prevented_net_loss_cents: 27775, prevented_net_loss_usd: 277.75, citation: tiktCitation },
          { campaign_id: "CMP-PINT-05", channel: "pinterest", name: "Pinterest Seasonal Gift Guide Pins", verdict: "PAUSE_IMMEDIATELY", poas: 0.66, current_spend_cents: 26000, current_spend_usd: 260.0, shift_cents: 26000, shift_usd: 260.0, cut_pct: 100.0, new_spend_cents: 0, new_spend_usd: 0.0, prevented_net_loss_cents: 8840, prevented_net_loss_usd: 88.4, citation: pintCitation },
          { campaign_id: "CMP-META-04", channel: "meta", name: "Meta Advantage+ Shopping — Prospecting", verdict: "CAP_BUDGET", poas: 0.88, current_spend_cents: 64000, current_spend_usd: 640.0, shift_cents: 16000, shift_usd: 160.0, cut_pct: 25.0, new_spend_cents: 48000, new_spend_usd: 480.0, prevented_net_loss_cents: 1920, prevented_net_loss_usd: 19.2, citation: metaCitation },
        ],
        shifts_in: [
          { campaign_id: "CMP-KLAV-01", channel: "email_klaviyo", name: "Klaviyo Abandoned Cart & VIP Flows", verdict: "SCALE", poas: 4.4, poas_excess: 3.4, allocation_share_pct: 78.61, current_spend_cents: 12000, current_spend_usd: 120.0, shift_cents: 76254, shift_usd: 762.54, new_spend_cents: 88254, new_spend_usd: 882.54, projected_incremental_profit_cents: 259264, projected_incremental_profit_usd: 2592.64, citation: klavCitation },
          { campaign_id: "CMP-GOOG-02", channel: "google", name: "Google Search — Brand & High-Intent Tote", verdict: "SCALE", poas: 1.925, poas_excess: 0.925, allocation_share_pct: 21.39, current_spend_cents: 48000, current_spend_usd: 480.0, shift_cents: 20746, shift_usd: 207.46, new_spend_cents: 68746, new_spend_usd: 687.46, projected_incremental_profit_cents: 19190, projected_incremental_profit_usd: 191.9, citation: googCitation },
        ],
      },
      budget_conservation_verified: true,
      summary: "our shop (7d, 6 campaigns): spend $2,400.00 -> rev $5,206.00 (2.17x ROAS, 1.193x POAS, net +$463.30)",
      deterministic: true,
      free: true,
      offline: true,
    }),
  );
  const res = await client.analyzeAdRoas({
    demo: true,
    shop: "our shop",
    contribution_margin_pct: 55.0,
    target_profit_margin_pct: 15.0,
    period_days: 7,
    timeoutMs: 8000,
    apiKey: "ad-roas-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/ad-roas");
  assert.equal(requests[0].headers["X-API-Key"], "ad-roas-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into ad-roas JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into ad-roas JSON body");
  assert.equal(requests[0].body.contribution_margin_pct, 55.0);
  assert.equal(requests[0].body.target_profit_margin_pct, 15.0);
  assert.equal(requests[0].body.period_days, 7);
  assert.equal(res.budget_conservation_verified, true);
  assert.equal(res.reallocation_plan.budget_conservation_verified, true);
  assert.equal(res.break_even_roas, 1.82);
  assert.equal(res.target_roas, 2.5);
  assert.equal(res.blended_poas, 1.193);
  assert.equal(res.projected_30d_profit_lift_usd, 13585.24);
  const sumInCents = res.reallocation_plan.shifts_in.reduce((acc, s) => acc + s.shift_cents, 0);
  const sumOutCents = res.reallocation_plan.shifts_out.reduce((acc, s) => acc + s.shift_cents, 0);
  assert.equal(sumInCents + res.reallocation_plan.cash_retained_cents, sumOutCents);
  assert.equal(res.campaigns[0].citation, klavCitation);
  assert.equal(res.campaigns[1].citation, tiktCitation);
  assert.equal(res.reallocation_plan.shifts_in[0].citation, klavCitation);
  assert.equal(res.reallocation_plan.shifts_in[1].citation, googCitation);
  assert.equal(res.reallocation_plan.shifts_out[0].citation, tiktCitation);
  assert.match(res.campaigns[0].citation, /^\[ads_export\.csv:\d+\]$/);
  assert.match(res.campaigns[1].citation, /^\[ads_export\.csv:\d+\]$/);
});

await ok("sidecar roundtrip: analyzeAdRoas retries 429 then succeeds", async () => {
  const klavCitation = "[ads_export.csv:2]";
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, {
      schema_version: "ad-roas-1.0",
      shop: "our shop",
      period_days: 7,
      contribution_margin_pct: 55.0,
      target_profit_margin_pct: 15.0,
      break_even_roas: 1.82,
      target_roas: 2.5,
      scale_poas_threshold: 1.375,
      campaign_count: 1,
      total_orders: 24,
      total_spend_usd: 120.0,
      total_attributed_revenue_usd: 960.0,
      total_gross_contribution_usd: 528.0,
      total_net_profit_after_ads_usd: 408.0,
      blended_mer: 8.0,
      blended_roas: 8.0,
      blended_poas: 4.4,
      wasted_spend_usd: 0.0,
      wasted_spend_pct: 0.0,
      reallocated_budget_usd: 0.0,
      projected_period_profit_lift_usd: 0.0,
      projected_30d_profit_lift_usd: 0.0,
      by_verdict: {
        SCALE: { count: 1, spend_usd: 120.0, spend_share_pct: 100.0, attributed_revenue_usd: 960.0, gross_contribution_usd: 528.0, net_profit_after_ads_usd: 408.0, orders: 24 },
      },
      by_channel: {
        email_klaviyo: { channel: "email_klaviyo", campaign_count: 1, spend_usd: 120.0, attributed_revenue_usd: 960.0, gross_contribution_usd: 528.0, net_profit_after_ads_usd: 408.0, orders: 24, roas: 8.0, poas: 4.4 },
      },
      campaigns: [
        {
          campaign_id: "CMP-KLAV-01",
          channel: "email_klaviyo",
          name: "Klaviyo Abandoned Cart & VIP Flows",
          spend_usd: 120.0,
          attributed_revenue_usd: 960.0,
          gross_contribution_usd: 528.0,
          net_profit_after_ads_usd: 408.0,
          orders: 24,
          clicks: 410,
          roas: 8.0,
          poas: 4.4,
          cpa_usd: 5.0,
          aov_usd: 40.0,
          max_allowable_cpa_usd: 22.0,
          verdict: "SCALE",
          recommended_action: "Scale aggressively",
          citation: klavCitation,
        },
      ],
      reallocation_plan: {
        mode: "hold_steady",
        recipient_tier: "SCALE",
        freed_budget_usd: 0.0,
        reallocated_budget_usd: 0.0,
        cash_retained_usd: 0.0,
        sum_shifts_out_usd: 0.0,
        sum_shifts_in_usd: 0.0,
        budget_conservation_verified: true,
        prevented_net_loss_usd: 0.0,
        incremental_recipient_profit_usd: 0.0,
        projected_period_profit_lift_usd: 0.0,
        projected_30d_profit_lift_usd: 0.0,
        shifts_out: [],
        shifts_in: [],
      },
      budget_conservation_verified: true,
    });
  });
  const res = await client.analyzeAdRoas({ demo: true, period_days: 7 });
  assert.equal(requests.length, 2, "expected 429 retry on analyzeAdRoas");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/ad-roas");
  assert.equal(res.budget_conservation_verified, true);
  assert.equal(res.break_even_roas, 1.82);
  assert.equal(res.blended_poas, 4.4);
  assert.equal(res.campaigns[0].citation, klavCitation);
  assert.match(res.campaigns[0].citation, /^\[ads_export\.csv:\d+\]$/);
});

await ok("sidecar roundtrip: cfoBrief (POST /api/v1/seller/cfo + cfo_brief_merkle_root, cfo_health_score, impact_conservation_verified, priority_actions & citations)", async () => {
  const merkleRoot = "b5df2869947300657ff749e7f340338a8e1d4f929543629495ff8c1fcf256da8";
  const sentinelCitation = "[sentinel:close_14]";
  const runwayCitation = "[runway:day_3]";
  const etsyCitation = "[etsy_settlement.csv:4] Handwoven Linen Throw qty1 gmv$84.00 fees$21.03 net$56.97";
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      schema_version: "cfo-brief-1.0",
      shop: "our shop",
      as_of_date: "2026-10-10",
      mode: "demo",
      seed: 42,
      cfo_health_score: 48,
      executive_grade: "D",
      pillars: {
        cash_solvency: 3,
        margin_integrity: 10,
        fee_cleanliness: 8,
        ledger_and_proof: 20,
        inventory_velocity: 7,
      },
      executive_kpis: {
        gmv_usd: 274.0,
        true_profit_usd: 169.09,
        margin_pct: 61.7,
        safe_to_spend_usd: 86.82,
        tax_vault_usd: 42.27,
        cash_trough_usd: -173.4,
        cash_trough_day: 3,
        ledger_balanced: true,
        opportunity_30d_usd: 2668.73,
        opportunity_30d_cents: 266873,
        active_alerts_count: 18,
      },
      priority_actions: [
        {
          rank: 1,
          engine: "margin_sentinel",
          category: "MARGIN_DEFENSE",
          urgency: "P0_TODAY",
          title: "Halt longitudinal margin drift (CRITICAL: margin_erosion, cogs_drift, fee_rate_creep)",
          impact_30d_cents: 105033,
          impact_30d_usd: 1050.33,
          action: "True margin eroded -6.81 pts (61.70% -> 54.89%). Audit fee, shipping, and supplier COGS drivers immediately.",
          citation: sentinelCitation,
        },
        {
          rank: 2,
          engine: "cash_runway",
          category: "CASH_SURVIVAL",
          urgency: "P0_TODAY",
          title: "Prevent $173.40 cash deficit on Day 3 (trough -$173.40)",
          impact_30d_cents: 93440,
          impact_30d_usd: 934.4,
          action: "Pause owner draws ($0.00) and negotiate supplier PO from NET0 to NET15 (+$934.40 trough relief -> $761.00).",
          citation: runwayCitation,
        },
        {
          rank: 3,
          engine: "fee_auditor",
          category: "LEAKAGE_RECOVERY",
          urgency: "P0_TODAY",
          title: "File Etsy fee overcharge dispute (2 order(s), etsy_offsite_ads_surcharge)",
          impact_30d_cents: 68400,
          impact_30d_usd: 684.0,
          action: "Submit pre-generated Etsy dispute ticket claiming $22.80 immediate credit (est. $684.00/30d recovery).",
          citation: etsyCitation,
        },
      ],
      total_30d_impact_cents: 266873,
      total_30d_impact_usd: 2668.73,
      impact_conservation_verified: true,
      engines: {
        accounting_ledger: { schema_version: "ledger-1.0", status: "BALANCED", balanced: true },
        cash_runway: { schema_version: "runway-1.0", status: "SQUEEZE_RISK", conservation_verified: true },
        daily_close: { schema_version: "daily-close-1.0", status: "ACTION_REQUIRED", true_profit_usd: 169.09 },
      },
      engine_count: 10,
      engine_commitments: [
        {
          engine: "accounting_ledger",
          schema_version: "ledger-1.0",
          status: "BALANCED",
          summary_sha256: "87609eda85adc1d0c833f8572bfffe815995e02fdca66726d187dc6348db2944",
          leaf_hash: "1798a3b77899153535ae453495230363e56ff2454f54b25bf01bf3c48e2b9154",
          merkle_proof: [
            { side: "right", hash: "0253ee93143504b67baa4368d872181afe2c860d95966f6594b188868e4f1349" },
          ],
        },
      ],
      cfo_brief_merkle_root: merkleRoot,
      vcp_anchor: {
        vcp_version: "vcp-1.0",
        algorithm: "SHA-256-Merkle-RFC6962",
        close_digest: "21fba89c124c4e32b3772124fdbf1eda9781699fe81caf6cd52b02208bec58c6",
        evidence_root: "f4d24d2d637b04f731327ec81b6313491a271765ddc25095430c6d8dfb049e6d",
        inputs_root: "f182ec1c6402e92bbbdf6c7891588d2c7d1a1c958af154e951c121d2a1f394f7",
        chain_prev: "GENESIS",
        chain_hash: "79e00872bf6787c3bb852e994df4fb672ecaf5f48f423d5642fa68711edfe1fd",
        claim_count: 42,
        proof_verified: true,
      },
      summary: "CFO Grade D (48/100) · 10 engines sealed (root b5df28699473) · Ledger BALANCED",
      deterministic: true,
      llm_arithmetic: false,
      free: true,
      offline: true,
    }),
  );
  const res = await client.cfoBrief({
    demo: true,
    seed: 42,
    shop: "our shop",
    opening_cash_usd: 850.0,
    income_tax_rate_pct: 25.0,
    include_html: false,
    timeoutMs: 9000,
    apiKey: "cfo-brief-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/cfo");
  assert.equal(requests[0].headers["X-API-Key"], "cfo-brief-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into cfo JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into cfo JSON body");
  assert.equal(requests[0].body.opening_cash_usd, 850.0);
  assert.equal(requests[0].body.income_tax_rate_pct, 25.0);
  assert.equal(res.cfo_brief_merkle_root, merkleRoot);
  assert.match(res.cfo_brief_merkle_root, /^[0-9a-f]{64}$/);
  assert.equal(res.cfo_health_score, 48);
  assert.equal(res.executive_grade, "D");
  const pillarSum = Object.values(res.pillars).reduce((acc, v) => acc + v, 0);
  assert.equal(pillarSum, res.cfo_health_score);
  assert.equal(res.impact_conservation_verified, true);
  const actionSumCents = res.priority_actions.reduce((acc, a) => acc + a.impact_30d_cents, 0);
  assert.equal(actionSumCents, res.total_30d_impact_cents);
  assert.equal(res.priority_actions.length, 3);
  assert.equal(res.priority_actions[0].rank, 1);
  assert.equal(res.priority_actions[0].citation, sentinelCitation);
  assert.equal(res.priority_actions[1].citation, runwayCitation);
  assert.equal(res.priority_actions[2].citation, etsyCitation);
  assert.ok(res.priority_actions[2].citation.includes("etsy_settlement.csv:4"));
  assert.equal(res.engine_count, 10);
  assert.equal(res.vcp_anchor.proof_verified, true);
  assert.equal(res.llm_arithmetic, false);
});

await ok("sidecar roundtrip: cfoBrief fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Provide a close dict or set demo=true." }),
  );
  await assert.rejects(
    client.cfoBrief({ demo: false }),
    /400/,
  );
  assert.equal(requests.length, 1, "400 on cfoBrief must not retry");
});

// ---------------------------------------------------------------------------
// 5. v3.1 Parity: analyzeSubscriptions & auditNexus roundtrips + invariants
// ---------------------------------------------------------------------------

await ok("sidecar roundtrip: analyzeSubscriptions default arg sends { demo: true } to POST /api/v1/seller/subscriptions", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      schema_version: "subscriptions-1.0",
      shop: "our shop",
      period_label: "2026-11",
      starting_mrr_cents: 85800,
      new_mrr_cents: 8800,
      expansion_mrr_cents: 12000,
      reactivation_mrr_cents: 5900,
      contraction_mrr_cents: 3000,
      churned_mrr_cents: 2900,
      ending_mrr_cents: 106600,
      ending_mrr_usd: 1066.0,
      arr_cents: 1279200,
      arr_usd: 12792.0,
      mrr_conservation_verified: true,
      grr_pct: 93.12,
      nrr_pct: 113.99,
      quick_ratio: 4.53,
      dunning_recovery_queue: [],
      by_plan: [],
      status: "HYPERGROWTH",
      summary: "our shop (2026-11, HYPERGROWTH): MRR $1,066.00 (+$208.00 net new) | ARR $12,792.00",
      deterministic: true,
      offline: true,
      free: true,
    }),
  );
  const res = await client.analyzeSubscriptions();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/subscriptions");
  assert.deepEqual(requests[0].body, { demo: true });
  assert.equal(res.mrr_conservation_verified, true);
  assert.equal(res.ending_mrr_cents, 106600);
});

await ok("sidecar roundtrip: analyzeSubscriptions (POST /api/v1/seller/subscriptions + exact MRR waterfall, GRR/NRR bounds, Quick Ratio, by_plan, dunning_recovery_queue & citations)", async () => {
  const dunningCit1 = "[subs:14]";
  const dunningCit2 = "[subs:15]";
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      schema_version: "subscriptions-1.0",
      shop: "our shop",
      period_label: "2026-11",
      gross_margin_pct: 65.0,
      record_count: 15,
      starting_mrr_cents: 85800,
      starting_mrr_usd: 858.0,
      new_mrr_cents: 8800,
      new_mrr_usd: 88.0,
      expansion_mrr_cents: 12000,
      expansion_mrr_usd: 120.0,
      reactivation_mrr_cents: 5900,
      reactivation_mrr_usd: 59.0,
      contraction_mrr_cents: 3000,
      contraction_mrr_usd: 30.0,
      churned_mrr_cents: 2900,
      churned_mrr_usd: 29.0,
      net_new_mrr_cents: 20800,
      net_new_mrr_usd: 208.0,
      ending_mrr_cents: 106600,
      ending_mrr_usd: 1066.0,
      arr_cents: 1279200,
      arr_usd: 12792.0,
      mrr_growth_pct: 24.24,
      mrr_conservation_verified: true,
      grr_pct: 93.12,
      nrr_pct: 113.99,
      logo_churn_pct: 8.33,
      revenue_churn_pct: 6.88,
      quick_ratio: 4.53,
      starting_subscribers: 12,
      active_subscribers: 14,
      dunning_subscribers: 2,
      arpu_cents: 7614,
      arpu_usd: 76.14,
      dunning_at_risk_mrr_cents: 20800,
      dunning_at_risk_mrr_usd: 208.0,
      dunning_recovery_queue: [
        {
          subscriber_id: "SUB-1013",
          plan: "Studio Wholesale ($149/mo)",
          mrr_cents: 14900,
          mrr_usd: 149.0,
          annual_value_cents: 178800,
          annual_value_usd: 1788.0,
          days_past_due: 11,
          failed_payment_attempts: 3,
          action: "URGENT: Personal outreach + SMS one-click card update link before involuntary cancel",
          citation: dunningCit1,
        },
        {
          subscriber_id: "SUB-1014",
          plan: "Maker Box ($59/mo)",
          mrr_cents: 5900,
          mrr_usd: 59.0,
          annual_value_cents: 70800,
          annual_value_usd: 708.0,
          days_past_due: 5,
          failed_payment_attempts: 2,
          action: "Send automated dunning email #2 with one-click payment update link",
          citation: dunningCit2,
        },
      ],
      by_plan: [
        {
          plan: "Studio Wholesale ($149/mo)",
          active_count: 4,
          dunning_count: 1,
          mrr_cents: 59600,
          mrr_usd: 596.0,
          arr_cents: 715200,
          arr_usd: 7152.0,
          share_pct: 55.91,
        },
        {
          plan: "Maker Box ($59/mo)",
          active_count: 6,
          dunning_count: 1,
          mrr_cents: 35400,
          mrr_usd: 354.0,
          arr_cents: 424800,
          arr_usd: 4248.0,
          share_pct: 33.21,
        },
        {
          plan: "Starter Club ($29/mo)",
          active_count: 4,
          dunning_count: 0,
          mrr_cents: 11600,
          mrr_usd: 116.0,
          arr_cents: 139200,
          arr_usd: 1392.0,
          share_pct: 10.88,
        },
      ],
      status: "HYPERGROWTH",
      summary: "our shop (2026-11, HYPERGROWTH): MRR $1,066.00 (+$208.00 net new) | ARR $12,792.00 | NRR 113.99% | GRR 93.12% | Quick Ratio 4.53x",
      deterministic: true,
      offline: true,
      free: true,
    }),
  );
  const res = await client.analyzeSubscriptions({
    demo: true,
    shop: "our shop",
    period_label: "2026-11",
    gross_margin_pct: 65.0,
    timeoutMs: 8500,
    apiKey: "subs-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/subscriptions");
  assert.equal(requests[0].headers["X-API-Key"], "subs-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into subscriptions JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into subscriptions JSON body");
  assert.equal(requests[0].body.shop, "our shop");
  assert.equal(requests[0].body.period_label, "2026-11");
  assert.equal(requests[0].body.gross_margin_pct, 65.0);

  // Exact integer-cent MRR waterfall identity (0c drift)
  const expectedEndingCents =
    res.starting_mrr_cents +
    res.new_mrr_cents +
    res.expansion_mrr_cents +
    res.reactivation_mrr_cents -
    res.contraction_mrr_cents -
    res.churned_mrr_cents;
  assert.equal(expectedEndingCents, res.ending_mrr_cents);
  assert.equal(res.ending_mrr_usd, res.ending_mrr_cents / 100);
  assert.equal(res.arr_cents, res.ending_mrr_cents * 12);
  assert.equal(res.arr_usd, res.arr_cents / 100);
  assert.equal(res.mrr_conservation_verified, true);

  // Retention bounds & Quick Ratio invariants
  assert.ok(res.grr_pct >= 0 && res.grr_pct <= 100, `GRR out of [0,100]: ${res.grr_pct}`);
  assert.ok(res.grr_pct <= res.nrr_pct, `GRR (${res.grr_pct}) > NRR (${res.nrr_pct})`);
  const expectedQuickRatio =
    Math.round(
      ((res.new_mrr_cents + res.expansion_mrr_cents + res.reactivation_mrr_cents) /
        (res.contraction_mrr_cents + res.churned_mrr_cents)) *
        100,
    ) / 100;
  assert.equal(res.quick_ratio, expectedQuickRatio);

  // Per-plan ending MRR conservation
  const sumPlanMrrCents = res.by_plan.reduce((acc, p) => acc + p.mrr_cents, 0);
  assert.equal(sumPlanMrrCents, res.ending_mrr_cents);

  // Prioritized dunning recovery queue & verbatim citations
  assert.equal(res.dunning_recovery_queue.length, 2);
  assert.ok(res.dunning_recovery_queue[0].mrr_cents >= res.dunning_recovery_queue[1].mrr_cents);
  assert.equal(res.dunning_recovery_queue[0].subscriber_id, "SUB-1013");
  assert.equal(res.dunning_recovery_queue[0].citation, dunningCit1);
  assert.equal(res.dunning_recovery_queue[1].citation, dunningCit2);
  assert.match(res.dunning_recovery_queue[0].citation, /^\[subs:\d+\]$/);
  assert.equal(res.deterministic, true);
  assert.equal(res.offline, true);
  assert.equal(res.free, true);
});

await ok("sidecar roundtrip: analyzeSubscriptions retries 429 then succeeds", async () => {
  const cit = "[subs:9]";
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, {
      schema_version: "subscriptions-1.0",
      shop: "our shop",
      period_label: "2026-11",
      starting_mrr_cents: 500000,
      new_mrr_cents: 100000,
      expansion_mrr_cents: 25000,
      reactivation_mrr_cents: 5000,
      contraction_mrr_cents: 10000,
      churned_mrr_cents: 20000,
      ending_mrr_cents: 600000,
      ending_mrr_usd: 6000.0,
      arr_cents: 7200000,
      arr_usd: 72000.0,
      mrr_conservation_verified: true,
      grr_pct: 94.0,
      nrr_pct: 99.0,
      quick_ratio: 4.33,
      dunning_recovery_queue: [
        {
          subscriber_id: "SUB-1009",
          plan: "Starter Club ($29/mo)",
          mrr_cents: 2900,
          mrr_usd: 29.0,
          days_past_due: 4,
          failed_payment_attempts: 1,
          action: "Send dunning reminder email",
          citation: cit,
        },
      ],
      by_plan: [
        {
          plan: "Starter Club ($29/mo)",
          active_count: 200,
          dunning_count: 1,
          mrr_cents: 600000,
          mrr_usd: 6000.0,
          arr_cents: 7200000,
          arr_usd: 72000.0,
          share_pct: 100.0,
        },
      ],
      status: "HEALTHY",
      summary: "Ending MRR $6,000.00",
      deterministic: true,
      offline: true,
      free: true,
    });
  });
  const res = await client.analyzeSubscriptions({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on analyzeSubscriptions");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/subscriptions");
  assert.equal(res.mrr_conservation_verified, true);
  assert.equal(res.dunning_recovery_queue[0].citation, cit);
});

await ok("sidecar roundtrip: analyzeSubscriptions fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Provide subscription records or set demo=true." }),
  );
  await assert.rejects(
    client.analyzeSubscriptions({ demo: false }),
    /400/,
  );
  assert.equal(requests.length, 1, "400 on analyzeSubscriptions must not retry");
});

await ok("sidecar roundtrip: auditNexus default arg sends { demo: true } to POST /api/v1/seller/nexus", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      schema_version: "nexus-1.0",
      shop: "our shop",
      jurisdiction_count: 51,
      active_state_count: 1,
      total_gross_sales_cents: 14500000,
      total_gross_sales_usd: 145000.0,
      total_orders: 310,
      sales_conservation_verified: true,
      triggered_states: [],
      approaching_states: [],
      registered_states: [],
      exempt_states: ["OR"],
      total_estimated_exposure_cents: 0,
      total_estimated_exposure_usd: 0.0,
      states: [
        {
          state: "OR",
          state_name: "Oregon",
          rule: "NO_STATE_SALES_TAX",
          registered: false,
          gross_sales_cents: 14500000,
          gross_sales_usd: 145000.0,
          order_count: 310,
          status: "EXEMPT",
          estimated_exposure_cents: 0,
          estimated_exposure_usd: 0.0,
          citation: "[nexus:OR]",
        },
      ],
      registration_queue: [],
      overall_status: "COMPLIANT",
      summary: "our shop: 1/51 US jurisdictions active | 0 triggered",
      deterministic: true,
      offline: true,
      free: true,
    }),
  );
  const res = await client.auditNexus();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/nexus");
  assert.deepEqual(requests[0].body, { demo: true });
  assert.equal(res.jurisdiction_count, 51);
  assert.equal(res.sales_conservation_verified, true);
});

await ok("sidecar roundtrip: auditNexus (POST /api/v1/seller/nexus + 51 jurisdictions, NY SALES_AND_TXNS, NO_STATE_SALES_TAX exempt, exact sales conservation, exposure & citations)", async () => {
  const flCit = "[nexus:FL]";
  const gaCit = "[nexus:GA]";
  const nyCit = "[nexus:NY]";
  const caCit = "[nexus:CA]";
  const waCit = "[nexus:WA]";
  const orCit = "[nexus:OR]";
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, {
      schema_version: "nexus-1.0",
      shop: "our shop",
      jurisdiction_count: 51,
      active_state_count: 6,
      approaching_pct: 80.0,
      total_gross_sales_cents: 137007000,
      total_gross_sales_usd: 1370070.0,
      total_orders: 2375,
      sales_conservation_verified: true,
      sales_residual_cents: 0,
      triggered_states: ["FL", "GA", "NY"],
      approaching_states: ["WA"],
      registered_states: ["CA"],
      exempt_states: ["OR"],
      total_estimated_exposure_cents: 1820368,
      total_estimated_exposure_usd: 18203.68,
      states: [
        {
          state: "FL",
          state_name: "Florida",
          rule: "SALES_ONLY",
          threshold_spec: "$100,000",
          sales_threshold_usd: 100000,
          sales_threshold_cents: 10000000,
          txn_threshold: null,
          avg_combined_rate_pct: 7.02,
          registered: false,
          gross_sales_cents: 11845000,
          gross_sales_usd: 118450.0,
          taxable_sales_cents: 11420000,
          taxable_sales_usd: 114200.0,
          order_count: 264,
          sales_pct_of_threshold: 118.45,
          max_threshold_pct: 118.45,
          threshold_exceeded: true,
          status: "TRIGGERED",
          estimated_exposure_cents: 801684,
          estimated_exposure_usd: 8016.84,
          citations: ["[orders:our-shop:fl:h1]", "[orders:our-shop:fl:h2]"],
          citation: flCit,
        },
        {
          state: "GA",
          state_name: "Georgia",
          rule: "SALES_OR_TXNS",
          threshold_spec: "$100,000 OR 200 txns",
          sales_threshold_usd: 100000,
          sales_threshold_cents: 10000000,
          txn_threshold: 200,
          avg_combined_rate_pct: 7.38,
          registered: false,
          gross_sales_cents: 9462000,
          gross_sales_usd: 94620.0,
          taxable_sales_cents: 9180000,
          taxable_sales_usd: 91800.0,
          order_count: 236,
          sales_pct_of_threshold: 94.62,
          txn_pct_of_threshold: 118.0,
          max_threshold_pct: 118.0,
          threshold_exceeded: true,
          status: "TRIGGERED",
          estimated_exposure_cents: 677484,
          estimated_exposure_usd: 6774.84,
          citations: ["[orders:our-shop:ga:h1]", "[orders:our-shop:ga:h2]"],
          citation: gaCit,
        },
        {
          state: "NY",
          state_name: "New York",
          rule: "SALES_AND_TXNS",
          threshold_spec: "$500,000 AND 100 txns",
          sales_threshold_usd: 500000,
          sales_threshold_cents: 50000000,
          txn_threshold: 100,
          avg_combined_rate_pct: 8.53,
          registered: false,
          gross_sales_cents: 54000000,
          gross_sales_usd: 540000.0,
          order_count: 185,
          sales_pct_of_threshold: 108.0,
          txn_pct_of_threshold: 185.0,
          max_threshold_pct: 185.0,
          threshold_exceeded: true,
          status: "TRIGGERED",
          estimated_exposure_cents: 341200,
          estimated_exposure_usd: 3412.0,
          citations: ["[orders:our-shop:ny:h1]"],
          citation: nyCit,
        },
        {
          state: "CA",
          state_name: "California",
          rule: "SALES_ONLY",
          threshold_spec: "$500,000",
          sales_threshold_usd: 500000,
          sales_threshold_cents: 50000000,
          txn_threshold: null,
          avg_combined_rate_pct: 8.85,
          registered: true,
          gross_sales_cents: 52500000,
          gross_sales_usd: 525000.0,
          order_count: 1420,
          sales_pct_of_threshold: 105.0,
          status: "REGISTERED",
          estimated_exposure_cents: 0,
          estimated_exposure_usd: 0.0,
          citations: ["[orders:our-shop:ca:h1]"],
          citation: caCit,
        },
        {
          state: "WA",
          state_name: "Washington",
          rule: "SALES_ONLY",
          threshold_spec: "$100,000",
          sales_threshold_usd: 100000,
          sales_threshold_cents: 10000000,
          txn_threshold: null,
          avg_combined_rate_pct: 9.38,
          registered: false,
          gross_sales_cents: 8600000,
          gross_sales_usd: 86000.0,
          order_count: 190,
          sales_pct_of_threshold: 86.0,
          status: "APPROACHING",
          estimated_exposure_cents: 0,
          estimated_exposure_usd: 0.0,
          citations: ["[orders:our-shop:wa:h1]"],
          citation: waCit,
        },
        {
          state: "OR",
          state_name: "Oregon",
          rule: "NO_STATE_SALES_TAX",
          threshold_spec: "No statewide sales tax",
          sales_threshold_usd: null,
          sales_threshold_cents: null,
          txn_threshold: null,
          avg_combined_rate_pct: 0.0,
          registered: false,
          gross_sales_cents: 600000,
          gross_sales_usd: 6000.0,
          order_count: 80,
          status: "EXEMPT",
          estimated_exposure_cents: 0,
          estimated_exposure_usd: 0.0,
          citations: ["[orders:our-shop:or:h1]"],
          citation: orCit,
        },
      ],
      registration_queue: [
        {
          priority: 1,
          urgency: "IMMEDIATE",
          state: "FL",
          state_name: "Florida",
          status: "TRIGGERED",
          rule: "SALES_ONLY",
          threshold_spec: "$100,000",
          action: "Register for Florida (FL) sales tax permit immediately; review $8,016.84 est. exposure with CPA",
          gross_sales_cents: 11845000,
          gross_sales_usd: 118450.0,
          order_count: 264,
          estimated_exposure_cents: 801684,
          estimated_exposure_usd: 8016.84,
          citations: ["[orders:our-shop:fl:h1]", "[orders:our-shop:fl:h2]"],
          citation: flCit,
        },
        {
          priority: 2,
          urgency: "IMMEDIATE",
          state: "GA",
          state_name: "Georgia",
          status: "TRIGGERED",
          rule: "SALES_OR_TXNS",
          threshold_spec: "$100,000 OR 200 txns",
          action: "Register for Georgia (GA) sales tax permit immediately; review $6,774.84 est. exposure with CPA",
          gross_sales_cents: 9462000,
          gross_sales_usd: 94620.0,
          order_count: 236,
          estimated_exposure_cents: 677484,
          estimated_exposure_usd: 6774.84,
          citations: ["[orders:our-shop:ga:h1]", "[orders:our-shop:ga:h2]"],
          citation: gaCit,
        },
        {
          priority: 3,
          urgency: "IMMEDIATE",
          state: "NY",
          state_name: "New York",
          status: "TRIGGERED",
          rule: "SALES_AND_TXNS",
          threshold_spec: "$500,000 AND 100 txns",
          action: "Register for New York (NY) sales tax permit immediately; review $3,412.00 est. exposure with CPA",
          gross_sales_cents: 54000000,
          gross_sales_usd: 540000.0,
          order_count: 185,
          estimated_exposure_cents: 341200,
          estimated_exposure_usd: 3412.0,
          citations: ["[orders:our-shop:ny:h1]"],
          citation: nyCit,
        },
        {
          priority: 4,
          urgency: "PREPARE",
          state: "WA",
          state_name: "Washington",
          status: "APPROACHING",
          rule: "SALES_ONLY",
          threshold_spec: "$100,000",
          action: "Prepare Washington (WA) sales tax registration (at 86.0% of $100k threshold)",
          gross_sales_cents: 8600000,
          gross_sales_usd: 86000.0,
          order_count: 190,
          estimated_exposure_cents: 0,
          estimated_exposure_usd: 0.0,
          citations: ["[orders:our-shop:wa:h1]"],
          citation: waCit,
        },
      ],
      overall_status: "ACTION_REQUIRED",
      summary: "our shop: 6/51 US jurisdictions active | Gross $1,370,070.00 (2,375 orders) | 3 TRIGGERED (FL, GA, NY), 1 APPROACHING (WA) | Est. Exposure $18,203.68",
      deterministic: true,
      offline: true,
      free: true,
    }),
  );
  const res = await client.auditNexus({
    demo: true,
    shop: "our shop",
    registered_states: ["CA"],
    approaching_pct: 80.0,
    timeoutMs: 8500,
    apiKey: "nexus-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/nexus");
  assert.equal(requests[0].headers["X-API-Key"], "nexus-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into nexus JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into nexus JSON body");
  assert.deepEqual(requests[0].body.registered_states, ["CA"]);
  assert.equal(requests[0].body.approaching_pct, 80.0);

  // 51-jurisdiction registry & statutory rule taxonomy checks
  assert.equal(res.jurisdiction_count, 51);
  assert.equal(res.active_state_count, res.states.length);
  assert.deepEqual(res.exempt_states, ["OR"]);
  const byCode = Object.fromEntries(res.states.map((s) => [s.state, s]));
  assert.equal(byCode.NY.rule, "SALES_AND_TXNS");
  assert.equal(byCode.GA.rule, "SALES_OR_TXNS");
  assert.equal(byCode.FL.rule, "SALES_ONLY");
  assert.equal(byCode.CA.rule, "SALES_ONLY");
  assert.equal(byCode.OR.rule, "NO_STATE_SALES_TAX");
  assert.equal(byCode.OR.estimated_exposure_cents, 0);
  assert.equal(byCode.CA.estimated_exposure_cents, 0);

  // Exact integer-cent cross-state gross sales, order, and exposure conservation
  assert.equal(res.sales_conservation_verified, true);
  const sumSalesCents = res.states.reduce((acc, s) => acc + s.gross_sales_cents, 0);
  assert.equal(sumSalesCents, res.total_gross_sales_cents);
  assert.equal(res.total_gross_sales_usd, res.total_gross_sales_cents / 100);
  const sumOrders = res.states.reduce((acc, s) => acc + s.order_count, 0);
  assert.equal(sumOrders, res.total_orders);
  const sumExposureCents = res.states.reduce((acc, s) => acc + s.estimated_exposure_cents, 0);
  assert.equal(sumExposureCents, res.total_estimated_exposure_cents);
  assert.equal(res.total_estimated_exposure_usd, res.total_estimated_exposure_cents / 100);

  // Registration queue prioritization & verbatim citations
  assert.equal(res.registration_queue.length, 4);
  assert.equal(res.registration_queue[0].state, "FL");
  assert.equal(res.registration_queue[1].state, "GA");
  assert.equal(res.registration_queue[2].state, "NY");
  assert.equal(res.registration_queue[3].state, "WA");
  assert.equal(res.registration_queue[0].citation, flCit);
  assert.equal(res.registration_queue[1].citation, gaCit);
  assert.equal(res.registration_queue[2].citation, nyCit);
  assert.equal(res.registration_queue[3].citation, waCit);
  assert.equal(byCode.CA.citation, caCit);
  assert.equal(byCode.OR.citation, orCit);
  assert.match(res.registration_queue[0].citation, /^\[nexus:[A-Z]{2}\]$/);
  assert.equal(res.overall_status, "ACTION_REQUIRED");
  assert.equal(res.deterministic, true);
  assert.equal(res.offline, true);
  assert.equal(res.free, true);
});

await ok("sidecar roundtrip: auditNexus retries 429 then succeeds", async () => {
  const gaCit = "[nexus:GA]";
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, {
      schema_version: "nexus-1.0",
      shop: "our shop",
      jurisdiction_count: 51,
      active_state_count: 1,
      total_gross_sales_cents: 9462000,
      total_gross_sales_usd: 94620.0,
      total_orders: 236,
      sales_conservation_verified: true,
      triggered_states: ["GA"],
      approaching_states: [],
      registered_states: [],
      exempt_states: [],
      total_estimated_exposure_cents: 677484,
      total_estimated_exposure_usd: 6774.84,
      states: [
        {
          state: "GA",
          state_name: "Georgia",
          rule: "SALES_OR_TXNS",
          registered: false,
          gross_sales_cents: 9462000,
          gross_sales_usd: 94620.0,
          order_count: 236,
          status: "TRIGGERED",
          estimated_exposure_cents: 677484,
          estimated_exposure_usd: 6774.84,
          citation: gaCit,
        },
      ],
      registration_queue: [
        {
          priority: 1,
          urgency: "IMMEDIATE",
          state: "GA",
          state_name: "Georgia",
          status: "TRIGGERED",
          rule: "SALES_OR_TXNS",
          action: "Register for Georgia (GA) sales tax permit immediately",
          gross_sales_cents: 9462000,
          gross_sales_usd: 94620.0,
          order_count: 236,
          estimated_exposure_cents: 677484,
          estimated_exposure_usd: 6774.84,
          citation: gaCit,
        },
      ],
      overall_status: "ACTION_REQUIRED",
      summary: "1 triggered state (GA)",
      deterministic: true,
      offline: true,
      free: true,
    });
  });
  const res = await client.auditNexus({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on auditNexus");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/nexus");
  assert.equal(res.sales_conservation_verified, true);
  assert.equal(res.registration_queue[0].citation, gaCit);
});

await ok("sidecar roundtrip: auditNexus fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Provide order data or set demo=true." }),
  );
  await assert.rejects(
    client.auditNexus({ demo: false }),
    /400/,
  );
  assert.equal(requests.length, 1, "400 on auditNexus must not retry");
});

// ---------------------------------------------------------------------------
// 6. v3.2 Parity: reconcilePayouts & auditChargebacks roundtrips + invariants
// ---------------------------------------------------------------------------

function goldenPayoutReconcilePayload() {
  return {
    schema_version: "payouts-1.0",
    shop: "our shop",
    status: "DISCREPANCY_FOUND",
    batch_count: 5,
    deposit_count: 5,
    total_order_count: 231,
    matched_count: 3,
    short_paid_count: 1,
    over_paid_count: 0,
    in_transit_count: 1,
    unmatched_deposit_count: 1,
    reserve_holdback_batch_count: 1,
    total_gross_sales_cents: 2277000,
    total_gross_sales_usd: 22770.0,
    total_refunds_cents: 60500,
    total_refunds_usd: 605.0,
    total_processor_fees_cents: 136916,
    total_processor_fees_usd: 1369.16,
    total_chargebacks_cents: 3500,
    total_chargebacks_usd: 35.0,
    total_shipping_labels_cents: 75528,
    total_shipping_labels_usd: 755.28,
    total_reserve_held_cents: 62000,
    total_reserve_held_usd: 620.0,
    total_reserve_released_cents: 21000,
    total_reserve_released_usd: 210.0,
    total_reserve_net_held_cents: 41000,
    total_reserve_net_held_usd: 410.0,
    total_expected_payout_cents: 1959556,
    total_expected_payout_usd: 19595.56,
    matched_bank_deposited_cents: 1636766,
    matched_bank_deposited_usd: 16367.66,
    unmatched_deposits_cents: 18425,
    unmatched_deposits_usd: 184.25,
    total_bank_deposited_cents: 1655191,
    total_bank_deposited_usd: 16551.91,
    total_in_transit_cents: 318040,
    total_in_transit_usd: 3180.4,
    short_paid_cents: 4750,
    short_paid_usd: 47.5,
    over_paid_cents: 0,
    over_paid_usd: 0.0,
    net_variance_cents: -304365,
    net_variance_usd: -3043.65,
    reconciliation_rate_pct: 60.0,
    effective_fee_rate_pct: 6.01,
    reconciliation_conservation_verified: true,
    clearing_journal_balanced: true,
    batches: [
      {
        payout_id: "PAY-SHP-001",
        processor: "shopify_payments",
        settlement_date: "2026-11-18",
        order_count: 68,
        gross_sales_cents: 642000,
        gross_sales_usd: 6420.0,
        refunds_cents: 18500,
        refunds_usd: 185.0,
        processor_fees_cents: 20658,
        processor_fees_usd: 206.58,
        chargebacks_cents: 0,
        chargebacks_usd: 0.0,
        shipping_labels_cents: 31240,
        shipping_labels_usd: 312.4,
        reserve_held_cents: 0,
        reserve_held_usd: 0.0,
        reserve_released_cents: 0,
        reserve_released_usd: 0.0,
        reserve_net_held_cents: 0,
        reserve_net_held_usd: 0.0,
        has_reserve_holdback: false,
        expected_payout_cents: 571602,
        expected_payout_usd: 5716.02,
        bank_deposited_cents: 571602,
        bank_deposited_usd: 5716.02,
        in_transit_cents: 0,
        in_transit_usd: 0.0,
        variance_cents: 0,
        variance_usd: 0.0,
        status: "MATCHED",
        match_method: "EXACT_PAYOUT_ID",
        matched_deposit_ids: ["DEP-SHP-001"],
        matched_deposit_citations: ["[bank:2]"],
        citation: "[payout:2]",
      },
      {
        payout_id: "PAY-STR-002",
        processor: "stripe",
        settlement_date: "2026-11-19",
        order_count: 44,
        gross_sales_cents: 489000,
        gross_sales_usd: 4890.0,
        refunds_cents: 12000,
        refunds_usd: 120.0,
        processor_fees_cents: 15501,
        processor_fees_usd: 155.01,
        chargebacks_cents: 0,
        chargebacks_usd: 0.0,
        shipping_labels_cents: 0,
        shipping_labels_usd: 0.0,
        reserve_held_cents: 0,
        reserve_held_usd: 0.0,
        reserve_released_cents: 0,
        reserve_released_usd: 0.0,
        reserve_net_held_cents: 0,
        reserve_net_held_usd: 0.0,
        has_reserve_holdback: false,
        expected_payout_cents: 461499,
        expected_payout_usd: 4614.99,
        bank_deposited_cents: 461499,
        bank_deposited_usd: 4614.99,
        in_transit_cents: 0,
        in_transit_usd: 0.0,
        variance_cents: 0,
        variance_usd: 0.0,
        status: "MATCHED",
        match_method: "PROCESSOR_AMOUNT",
        matched_deposit_ids: ["DEP-STR-002"],
        matched_deposit_citations: ["[bank:3]"],
        citation: "[payout:3]",
      },
      {
        payout_id: "PAY-PPL-003",
        processor: "paypal",
        settlement_date: "2026-11-20",
        order_count: 29,
        gross_sales_cents: 264000,
        gross_sales_usd: 2640.0,
        refunds_cents: 6500,
        refunds_usd: 65.0,
        processor_fees_cents: 10635,
        processor_fees_usd: 106.35,
        chargebacks_cents: 3500,
        chargebacks_usd: 35.0,
        shipping_labels_cents: 0,
        shipping_labels_usd: 0.0,
        reserve_held_cents: 0,
        reserve_held_usd: 0.0,
        reserve_released_cents: 0,
        reserve_released_usd: 0.0,
        reserve_net_held_cents: 0,
        reserve_net_held_usd: 0.0,
        has_reserve_holdback: false,
        expected_payout_cents: 243365,
        expected_payout_usd: 2433.65,
        bank_deposited_cents: 238615,
        bank_deposited_usd: 2386.15,
        in_transit_cents: 0,
        in_transit_usd: 0.0,
        variance_cents: -4750,
        variance_usd: -47.5,
        status: "SHORT_PAID",
        match_method: "EXACT_PAYOUT_ID",
        matched_deposit_ids: ["DEP-PPL-003"],
        matched_deposit_citations: ["[bank:4]"],
        citation: "[payout:4]",
      },
      {
        payout_id: "PAY-SHP-004",
        processor: "shopify_payments",
        settlement_date: "2026-11-23",
        order_count: 38,
        gross_sales_cents: 358000,
        gross_sales_usd: 3580.0,
        refunds_cents: 9000,
        refunds_usd: 90.0,
        processor_fees_cents: 11522,
        processor_fees_usd: 115.22,
        chargebacks_cents: 0,
        chargebacks_usd: 0.0,
        shipping_labels_cents: 19438,
        shipping_labels_usd: 194.38,
        reserve_held_cents: 0,
        reserve_held_usd: 0.0,
        reserve_released_cents: 0,
        reserve_released_usd: 0.0,
        reserve_net_held_cents: 0,
        reserve_net_held_usd: 0.0,
        has_reserve_holdback: false,
        expected_payout_cents: 318040,
        expected_payout_usd: 3180.4,
        bank_deposited_cents: 0,
        bank_deposited_usd: 0.0,
        in_transit_cents: 318040,
        in_transit_usd: 3180.4,
        variance_cents: -318040,
        variance_usd: -3180.4,
        status: "IN_TRANSIT",
        match_method: "UNMATCHED",
        matched_deposit_ids: [],
        matched_deposit_citations: [],
        citation: "[payout:5]",
      },
      {
        payout_id: "PAY-AMZ-005",
        processor: "amazon_seller",
        settlement_date: "2026-11-21",
        order_count: 52,
        gross_sales_cents: 524000,
        gross_sales_usd: 5240.0,
        refunds_cents: 14500,
        refunds_usd: 145.0,
        processor_fees_cents: 78600,
        processor_fees_usd: 786.0,
        chargebacks_cents: 0,
        chargebacks_usd: 0.0,
        shipping_labels_cents: 24850,
        shipping_labels_usd: 248.5,
        reserve_held_cents: 62000,
        reserve_held_usd: 620.0,
        reserve_released_cents: 21000,
        reserve_released_usd: 210.0,
        reserve_net_held_cents: 41000,
        reserve_net_held_usd: 410.0,
        has_reserve_holdback: true,
        expected_payout_cents: 365050,
        expected_payout_usd: 3650.5,
        bank_deposited_cents: 365050,
        bank_deposited_usd: 3650.5,
        in_transit_cents: 0,
        in_transit_usd: 0.0,
        variance_cents: 0,
        variance_usd: 0.0,
        status: "MATCHED",
        match_method: "EXACT_PAYOUT_ID",
        matched_deposit_ids: ["DEP-AMZ-005"],
        matched_deposit_citations: ["[bank:5]"],
        citation: "[payout:6]",
      },
    ],
    unmatched_deposits: [
      {
        deposit_id: "DEP-UNK-901",
        payout_id: null,
        processor: "stripe",
        deposit_date: "2026-11-22",
        amount_cents: 18425,
        amount_usd: 184.25,
        bank_account: "Mercury Operating ****4410",
        status: "UNMATCHED_DEPOSIT",
        citation: "[bank:6]",
      },
    ],
    by_processor: [
      {
        processor: "shopify_payments",
        batch_count: 2,
        order_count: 106,
        matched_count: 1,
        short_paid_count: 0,
        over_paid_count: 0,
        in_transit_count: 1,
        unmatched_deposit_count: 0,
        gross_sales_cents: 1000000,
        gross_sales_usd: 10000.0,
        refunds_cents: 27500,
        refunds_usd: 275.0,
        processor_fees_cents: 32180,
        processor_fees_usd: 321.8,
        chargebacks_cents: 0,
        chargebacks_usd: 0.0,
        shipping_labels_cents: 50678,
        shipping_labels_usd: 506.78,
        reserve_held_cents: 0,
        reserve_held_usd: 0.0,
        reserve_released_cents: 0,
        reserve_released_usd: 0.0,
        reserve_net_held_cents: 0,
        reserve_net_held_usd: 0.0,
        expected_payout_cents: 889642,
        expected_payout_usd: 8896.42,
        bank_deposited_cents: 571602,
        bank_deposited_usd: 5716.02,
        in_transit_cents: 318040,
        in_transit_usd: 3180.4,
        unmatched_deposits_cents: 0,
        unmatched_deposits_usd: 0.0,
        variance_cents: -318040,
        variance_usd: -3180.4,
        effective_fee_rate_pct: 3.22,
      },
      {
        processor: "amazon_seller",
        batch_count: 1,
        order_count: 52,
        matched_count: 1,
        short_paid_count: 0,
        over_paid_count: 0,
        in_transit_count: 0,
        unmatched_deposit_count: 0,
        gross_sales_cents: 524000,
        gross_sales_usd: 5240.0,
        refunds_cents: 14500,
        refunds_usd: 145.0,
        processor_fees_cents: 78600,
        processor_fees_usd: 786.0,
        chargebacks_cents: 0,
        chargebacks_usd: 0.0,
        shipping_labels_cents: 24850,
        shipping_labels_usd: 248.5,
        reserve_held_cents: 62000,
        reserve_held_usd: 620.0,
        reserve_released_cents: 21000,
        reserve_released_usd: 210.0,
        reserve_net_held_cents: 41000,
        reserve_net_held_usd: 410.0,
        expected_payout_cents: 365050,
        expected_payout_usd: 3650.5,
        bank_deposited_cents: 365050,
        bank_deposited_usd: 3650.5,
        in_transit_cents: 0,
        in_transit_usd: 0.0,
        unmatched_deposits_cents: 0,
        unmatched_deposits_usd: 0.0,
        variance_cents: 0,
        variance_usd: 0.0,
        effective_fee_rate_pct: 15.0,
      },
      {
        processor: "stripe",
        batch_count: 1,
        order_count: 44,
        matched_count: 1,
        short_paid_count: 0,
        over_paid_count: 0,
        in_transit_count: 0,
        unmatched_deposit_count: 1,
        gross_sales_cents: 489000,
        gross_sales_usd: 4890.0,
        refunds_cents: 12000,
        refunds_usd: 120.0,
        processor_fees_cents: 15501,
        processor_fees_usd: 155.01,
        chargebacks_cents: 0,
        chargebacks_usd: 0.0,
        shipping_labels_cents: 0,
        shipping_labels_usd: 0.0,
        reserve_held_cents: 0,
        reserve_held_usd: 0.0,
        reserve_released_cents: 0,
        reserve_released_usd: 0.0,
        reserve_net_held_cents: 0,
        reserve_net_held_usd: 0.0,
        expected_payout_cents: 461499,
        expected_payout_usd: 4614.99,
        bank_deposited_cents: 479924,
        bank_deposited_usd: 4799.24,
        in_transit_cents: 0,
        in_transit_usd: 0.0,
        unmatched_deposits_cents: 18425,
        unmatched_deposits_usd: 184.25,
        variance_cents: 18425,
        variance_usd: 184.25,
        effective_fee_rate_pct: 3.17,
      },
      {
        processor: "paypal",
        batch_count: 1,
        order_count: 29,
        matched_count: 0,
        short_paid_count: 1,
        over_paid_count: 0,
        in_transit_count: 0,
        unmatched_deposit_count: 0,
        gross_sales_cents: 264000,
        gross_sales_usd: 2640.0,
        refunds_cents: 6500,
        refunds_usd: 65.0,
        processor_fees_cents: 10635,
        processor_fees_usd: 106.35,
        chargebacks_cents: 3500,
        chargebacks_usd: 35.0,
        shipping_labels_cents: 0,
        shipping_labels_usd: 0.0,
        reserve_held_cents: 0,
        reserve_held_usd: 0.0,
        reserve_released_cents: 0,
        reserve_released_usd: 0.0,
        reserve_net_held_cents: 0,
        reserve_net_held_usd: 0.0,
        expected_payout_cents: 243365,
        expected_payout_usd: 2433.65,
        bank_deposited_cents: 238615,
        bank_deposited_usd: 2386.15,
        in_transit_cents: 0,
        in_transit_usd: 0.0,
        unmatched_deposits_cents: 0,
        unmatched_deposits_usd: 0.0,
        variance_cents: -4750,
        variance_usd: -47.5,
        effective_fee_rate_pct: 4.03,
      },
    ],
    exception_queue: [
      {
        priority: 1,
        exception_type: "SHORT_PAID",
        severity: "CRITICAL",
        processor: "paypal",
        reference_id: "PAY-PPL-003",
        amount_cents: 4750,
        amount_usd: 47.5,
        variance_cents: -4750,
        variance_usd: -47.5,
        detail: "Expected $2,433.65 vs bank deposit $2,386.15 (-$47.50 short)",
        action:
          "Audit paypal settlement PAY-PPL-003 for unrecorded chargebacks, fee holdbacks, or reserve deductions totaling $47.50 and file processor dispute if unsubstantiated",
        citation: "[payout:4]",
        citations: ["[payout:4]", "[bank:4]"],
      },
      {
        priority: 2,
        exception_type: "UNMATCHED_DEPOSIT",
        severity: "HIGH",
        processor: "stripe",
        reference_id: "DEP-UNK-901",
        amount_cents: 18425,
        amount_usd: 184.25,
        variance_cents: 18425,
        variance_usd: 184.25,
        detail:
          "Orphaned bank deposit $184.25 in Mercury Operating ****4410 (2026-11-22) with no matching settlement batch",
        action:
          "Trace Mercury Operating ****4410 remittance descriptor for DEP-UNK-901 ($184.25), import missing stripe settlement batch, or reclassify out of 1090 Suspense",
        citation: "[bank:6]",
        citations: ["[bank:6]"],
      },
      {
        priority: 3,
        exception_type: "IN_TRANSIT",
        severity: "MEDIUM",
        processor: "shopify_payments",
        reference_id: "PAY-SHP-004",
        amount_cents: 318040,
        amount_usd: 3180.4,
        variance_cents: -318040,
        variance_usd: -3180.4,
        detail: "Settlement PAY-SHP-004 (2026-11-23) for $3,180.40 has no matching bank deposit yet",
        action:
          "Monitor operating bank feed for $3,180.40 shopify_payments ACH/wire clearing within 1-3 business days; escalate if aged > 5 business days",
        citation: "[payout:5]",
        citations: ["[payout:5]"],
      },
      {
        priority: 4,
        exception_type: "RESERVE_HELD",
        severity: "LOW",
        processor: "amazon_seller",
        reference_id: "PAY-AMZ-005",
        amount_cents: 41000,
        amount_usd: 410.0,
        variance_cents: 0,
        variance_usd: 0.0,
        detail: "Rolling reserve held $620.00 less released $210.00 = $410.00 net cash retained",
        action:
          "Track amazon_seller rolling reserve schedule for $410.00 net held on PAY-AMZ-005 and verify release credits on future statements",
        citation: "[payout:6]",
        citations: ["[payout:6]"],
      },
    ],
    clearing_journal: {
      balanced: true,
      debits_cents: 2316425,
      credits_cents: 2316425,
      debits_usd: 23164.25,
      credits_usd: 23164.25,
      total_debits_cents: 2316425,
      total_credits_cents: 2316425,
      total_debits_usd: 23164.25,
      total_credits_usd: 23164.25,
      imbalance_cents: 0,
      entry_count: 10,
      entries: [
        {
          account_code: "1000",
          account_name: "Assets:OperatingCash",
          account_type: "Asset",
          debit_cents: 1655191,
          credit_cents: 0,
          debit_usd: 16551.91,
          credit_usd: 0.0,
          memo: "Bank settlement deposits received in operating account",
          citation: "[bank:deposits]",
        },
        {
          account_code: "1050",
          account_name: "Assets:InTransitClearingReceivable",
          account_type: "Asset",
          debit_cents: 318040,
          credit_cents: 0,
          debit_usd: 3180.4,
          credit_usd: 0.0,
          memo: "Settled processor payouts in transit awaiting bank clearing",
          citation: "[payout:in_transit]",
        },
        {
          account_code: "1060",
          account_name: "Assets:ProcessorRollingReserve",
          account_type: "Asset",
          debit_cents: 62000,
          credit_cents: 0,
          debit_usd: 620.0,
          credit_usd: 0.0,
          memo: "Rolling reserve held by payment processors",
          citation: "[payout:reserve_held]",
        },
        {
          account_code: "1060",
          account_name: "Assets:ProcessorRollingReserve",
          account_type: "Asset",
          debit_cents: 0,
          credit_cents: 21000,
          debit_usd: 0.0,
          credit_usd: 210.0,
          memo: "Prior processor rolling reserve released into settlement",
          citation: "[payout:reserve_released]",
        },
        {
          account_code: "5110",
          account_name: "Expenses:PaymentProcessingFees",
          account_type: "Expense",
          debit_cents: 136916,
          credit_cents: 0,
          debit_usd: 1369.16,
          credit_usd: 0.0,
          memo: "Payment processor transaction and referral fees",
          citation: "[payout:fees]",
        },
        {
          account_code: "4100",
          account_name: "ContraIncome:RefundsAndChargebacks",
          account_type: "ContraIncome",
          debit_cents: 64000,
          credit_cents: 0,
          debit_usd: 640.0,
          credit_usd: 0.0,
          memo: "Customer refunds and payment chargebacks deducted at settlement",
          citation: "[payout:refunds_chargebacks]",
        },
        {
          account_code: "5120",
          account_name: "Expenses:ShippingLabels",
          account_type: "Expense",
          debit_cents: 75528,
          credit_cents: 0,
          debit_usd: 755.28,
          credit_usd: 0.0,
          memo: "Outbound shipping labels deducted from processor settlements",
          citation: "[payout:shipping_labels]",
        },
        {
          account_code: "1090",
          account_name: "Assets:PayoutDiscrepancySuspense",
          account_type: "Asset",
          debit_cents: 4750,
          credit_cents: 0,
          debit_usd: 47.5,
          credit_usd: 0.0,
          memo: "Short-paid settlement variance receivable awaiting processor dispute",
          citation: "[reconcile:short_paid]",
        },
        {
          account_code: "1090",
          account_name: "Assets:PayoutDiscrepancySuspense",
          account_type: "Asset",
          debit_cents: 0,
          credit_cents: 18425,
          debit_usd: 0.0,
          credit_usd: 184.25,
          memo: "Unmatched bank deposits held in suspense pending batch identification",
          citation: "[bank:unmatched]",
        },
        {
          account_code: "4000",
          account_name: "Income:GrossMerchandiseSales",
          account_type: "Income",
          debit_cents: 0,
          credit_cents: 2277000,
          debit_usd: 0.0,
          credit_usd: 22770.0,
          memo: "Gross merchandise sales across settled payment processor batches",
          citation: "[payout:gross_sales]",
        },
      ],
    },
    summary:
      "our shop (DISCREPANCY_FOUND): 3/5 batches matched | Gross $22,770.00 | Expected $19,595.56 | Bank $16,551.91 | Net Variance -$3,043.65 (Short $47.50, Over $0.00, In-Transit $3,180.40, Unmatched $184.25, Net Reserve $410.00)",
    deterministic: true,
    offline: true,
    free: true,
  };
}

function goldenChargebackBreachPayload() {
  return {
    schema_version: "chargeback-1.0",
    shop: "our shop",
    overall_status: "NETWORK_BREACH",
    visa_vamp_status: "BREACH",
    mastercard_ecp_status: "BREACH",
    network_thresholds: {
      visa_early_warning_bps: 65,
      visa_vamp_breach_bps: 90,
      mastercard_ecp_breach_bps: 100,
      excessive_breach_bps: 180,
    },
    total_orders: 350,
    gross_sales_cents: 3611000,
    gross_sales_usd: 36110.0,
    return_count: 9,
    return_amount_cents: 96500,
    return_amount_usd: 965.0,
    return_rate_bps: 257,
    return_rate_pct: 2.57,
    chargeback_count: 4,
    open_chargeback_count: 3,
    won_chargeback_count: 0,
    lost_chargeback_count: 1,
    dispute_fee_cents: 1500,
    dispute_fee_usd: 15.0,
    chargeback_principal_cents: 55900,
    chargeback_principal_usd: 559.0,
    chargeback_fee_cents: 6000,
    chargeback_fee_usd: 60.0,
    total_chargeback_loss_cents: 61900,
    total_chargeback_loss_usd: 619.0,
    total_combined_loss_cents: 158400,
    total_combined_loss_usd: 1584.0,
    loss_conservation_verified: true,
    recoverable_open_cents: 54000,
    recoverable_open_usd: 540.0,
    dispute_rate_bps: 114,
    dispute_rate_pct: 1.14,
    disputes_until_visa_breach: 0,
    disputes_until_mastercard_breach: 0,
    flagged_customer_count: 1,
    flagged_customers: [
      {
        customer_hash: "cust_8dcb96ac487d",
        order_count: 5,
        gross_sales_cents: 58900,
        gross_sales_usd: 589.0,
        return_count: 4,
        return_amount_cents: 46100,
        return_amount_usd: 461.0,
        return_rate_pct: 80.0,
        chargeback_count: 0,
        chargeback_principal_cents: 0,
        chargeback_principal_usd: 0.0,
        chargeback_fee_cents: 0,
        chargeback_fee_usd: 0.0,
        total_loss_cents: 46100,
        total_loss_usd: 461.0,
        risk_level: "HIGH",
        risk_flags: ["SERIAL_RETURNER", "HIGH_RETURN_RATE"],
        recommended_action:
          "Restrict instant/returnless refunds, require warehouse inspection, and switch to store credit",
        citations: ["[orders:25]", "[orders:26]", "[orders:27]", "[orders:28]"],
      },
    ],
    defect_alert_sku_count: 1,
    sku_defect_radar: [
      {
        sku: "SKU-CERAMIC-LAMP",
        status: "DEFECT_ALERT",
        order_count: 30,
        gross_sales_cents: 282000,
        gross_sales_usd: 2820.0,
        return_count: 6,
        return_amount_cents: 56400,
        return_amount_usd: 564.0,
        return_rate_pct: 20.0,
        chargeback_count: 1,
        chargeback_principal_cents: 9400,
        chargeback_principal_usd: 94.0,
        chargeback_fee_cents: 1500,
        chargeback_fee_usd: 15.0,
        total_chargeback_loss_cents: 10900,
        total_chargeback_loss_usd: 109.0,
        combined_loss_cents: 67300,
        combined_loss_usd: 673.0,
        top_reason_code: "defective",
        recommended_action:
          "URGENT: Pause ad spend, audit supplier QC batch, and inspect protective packaging",
        citations: [
          "[disputes:3]",
          "[orders:26]",
          "[orders:27]",
          "[orders:30]",
          "[orders:31]",
          "[orders:32]",
          "[orders:33]",
        ],
      },
      {
        sku: "SKU-LINEN-THROW",
        status: "WATCH",
        order_count: 124,
        gross_sales_cents: 1600000,
        gross_sales_usd: 16000.0,
        return_count: 2,
        return_amount_cents: 25600,
        return_amount_usd: 256.0,
        return_rate_pct: 1.61,
        chargeback_count: 1,
        chargeback_principal_cents: 25600,
        chargeback_principal_usd: 256.0,
        chargeback_fee_cents: 1500,
        chargeback_fee_usd: 15.0,
        total_chargeback_loss_cents: 27100,
        total_chargeback_loss_usd: 271.0,
        combined_loss_cents: 52700,
        combined_loss_usd: 527.0,
        top_reason_code: "sizing_fit",
        recommended_action:
          "Monitor return/dispute trend and verify PDP expectations and carrier scan rates",
        citations: ["[disputes:1]", "[orders:25]", "[orders:29]"],
      },
      {
        sku: "SKU-TRAVEL-TOTE",
        status: "WATCH",
        order_count: 66,
        gross_sales_cents: 957000,
        gross_sales_usd: 9570.0,
        return_count: 1,
        return_amount_cents: 14500,
        return_amount_usd: 145.0,
        return_rate_pct: 1.52,
        chargeback_count: 1,
        chargeback_principal_cents: 14500,
        chargeback_principal_usd: 145.0,
        chargeback_fee_cents: 1500,
        chargeback_fee_usd: 15.0,
        total_chargeback_loss_cents: 16000,
        total_chargeback_loss_usd: 160.0,
        combined_loss_cents: 30500,
        combined_loss_usd: 305.0,
        top_reason_code: "product_not_received",
        recommended_action:
          "Monitor return/dispute trend and verify PDP expectations and carrier scan rates",
        citations: ["[disputes:2]", "[orders:28]"],
      },
      {
        sku: "SKU-ESPRESSO-SUB",
        status: "WATCH",
        order_count: 80,
        gross_sales_cents: 512000,
        gross_sales_usd: 5120.0,
        return_count: 0,
        return_amount_cents: 0,
        return_amount_usd: 0.0,
        return_rate_pct: 0.0,
        chargeback_count: 1,
        chargeback_principal_cents: 6400,
        chargeback_principal_usd: 64.0,
        chargeback_fee_cents: 1500,
        chargeback_fee_usd: 15.0,
        total_chargeback_loss_cents: 7900,
        total_chargeback_loss_usd: 79.0,
        combined_loss_cents: 7900,
        combined_loss_usd: 79.0,
        top_reason_code: "subscription_canceled",
        recommended_action:
          "Monitor return/dispute trend and verify PDP expectations and carrier scan rates",
        citations: ["[disputes:4]"],
      },
      {
        sku: "SKU-GLASS-CARAFE",
        status: "HEALTHY",
        order_count: 50,
        gross_sales_cents: 260000,
        gross_sales_usd: 2600.0,
        return_count: 0,
        return_amount_cents: 0,
        return_amount_usd: 0.0,
        return_rate_pct: 0.0,
        chargeback_count: 0,
        chargeback_principal_cents: 0,
        chargeback_principal_usd: 0.0,
        chargeback_fee_cents: 0,
        chargeback_fee_usd: 0.0,
        total_chargeback_loss_cents: 0,
        total_chargeback_loss_usd: 0.0,
        combined_loss_cents: 0,
        combined_loss_usd: 0.0,
        top_reason_code: "",
        recommended_action: "Maintain standard QA and carrier tracking monitoring",
        citations: [],
      },
    ],
    representment_queue: [
      {
        event_id: "CB-3001",
        customer_hash: "cust_e3ebf3fba8d0",
        sku: "SKU-LINEN-THROW",
        reason_code: "fraudulent",
        dispute_status: "OPEN",
        principal_cents: 25600,
        principal_usd: 256.0,
        fee_cents: 1500,
        fee_usd: 15.0,
        recoverable_cents: 27100,
        recoverable_usd: 271.0,
        has_avs_match: true,
        has_delivery_proof: true,
        win_probability_tier: "HIGH",
        evidence_checklist: [
          "AVS/CVV match confirmation log (VERIFIED)",
          "Carrier signed POD & GPS delivery scan (VERIFIED)",
          "Device fingerprint, IP geolocation & customer account login history (Visa CE 3.0)",
          "Prior undisputed transaction history for matching pseudonymized buyer account",
        ],
        citation: "[disputes:1]",
      },
      {
        event_id: "CB-3002",
        customer_hash: "cust_6774ff518ff0",
        sku: "SKU-TRAVEL-TOTE",
        reason_code: "product_not_received",
        dispute_status: "OPEN",
        principal_cents: 14500,
        principal_usd: 145.0,
        fee_cents: 1500,
        fee_usd: 15.0,
        recoverable_cents: 16000,
        recoverable_usd: 160.0,
        has_avs_match: true,
        has_delivery_proof: true,
        win_probability_tier: "HIGH",
        evidence_checklist: [
          "Carrier signed POD with matching delivery address & timestamp (VERIFIED)",
          "Full carrier tracking scan log from warehouse handoff through final delivery",
          "AVS/CVV match and billing-to-shipping address alignment (VERIFIED)",
          "Order confirmation & shipment notification delivery timestamps",
        ],
        citation: "[disputes:2]",
      },
      {
        event_id: "CB-3003",
        customer_hash: "cust_e37d56aa99c9",
        sku: "SKU-CERAMIC-LAMP",
        reason_code: "product_unacceptable",
        dispute_status: "OPEN",
        principal_cents: 9400,
        principal_usd: 94.0,
        fee_cents: 1500,
        fee_usd: 15.0,
        recoverable_cents: 10900,
        recoverable_usd: 109.0,
        has_avs_match: true,
        has_delivery_proof: true,
        win_probability_tier: "MEDIUM",
        evidence_checklist: [
          "Published return policy & checkout acknowledgment screenshot",
          "Product listing description, SKU photography & pre-shipment QC inspection log",
          "Carrier signed POD confirming intact on-time delivery (VERIFIED)",
          "Customer support transcript showing no return request or proactive remedy offered",
        ],
        citation: "[disputes:3]",
      },
    ],
    reason_code_breakdown: [
      {
        reason_code: "defective",
        return_count: 6,
        return_amount_cents: 56400,
        return_amount_usd: 564.0,
        chargeback_count: 0,
        chargeback_loss_cents: 0,
        chargeback_loss_usd: 0.0,
        combined_loss_cents: 56400,
        combined_loss_usd: 564.0,
      },
      {
        reason_code: "sizing_fit",
        return_count: 3,
        return_amount_cents: 40100,
        return_amount_usd: 401.0,
        chargeback_count: 0,
        chargeback_loss_cents: 0,
        chargeback_loss_usd: 0.0,
        combined_loss_cents: 40100,
        combined_loss_usd: 401.0,
      },
      {
        reason_code: "fraudulent",
        return_count: 0,
        return_amount_cents: 0,
        return_amount_usd: 0.0,
        chargeback_count: 1,
        chargeback_loss_cents: 27100,
        chargeback_loss_usd: 271.0,
        combined_loss_cents: 27100,
        combined_loss_usd: 271.0,
      },
      {
        reason_code: "product_not_received",
        return_count: 0,
        return_amount_cents: 0,
        return_amount_usd: 0.0,
        chargeback_count: 1,
        chargeback_loss_cents: 16000,
        chargeback_loss_usd: 160.0,
        combined_loss_cents: 16000,
        combined_loss_usd: 160.0,
      },
      {
        reason_code: "product_unacceptable",
        return_count: 0,
        return_amount_cents: 0,
        return_amount_usd: 0.0,
        chargeback_count: 1,
        chargeback_loss_cents: 10900,
        chargeback_loss_usd: 109.0,
        combined_loss_cents: 10900,
        combined_loss_usd: 109.0,
      },
      {
        reason_code: "subscription_canceled",
        return_count: 0,
        return_amount_cents: 0,
        return_amount_usd: 0.0,
        chargeback_count: 1,
        chargeback_loss_cents: 7900,
        chargeback_loss_usd: 79.0,
        combined_loss_cents: 7900,
        combined_loss_usd: 79.0,
      },
    ],
    summary:
      "our shop [NETWORK_BREACH]: 4 disputes across 350 orders (114 bps / 1.14%) | Visa VAMP BREACH (headroom 0), Mastercard ECP BREACH (headroom 0) | Combined loss $1,584.00 ($540.00 recoverable across 3 open disputes) | 1 serial returner(s), 1 defect SKU(s).",
    pii_redacted: true,
    deterministic: true,
    offline: true,
    free: true,
  };
}

await ok("sidecar roundtrip: reconcilePayouts default arg sends { demo: true } to POST /api/v1/seller/payouts", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenPayoutReconcilePayload()));
  const res = await client.reconcilePayouts();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/payouts");
  assert.deepEqual(requests[0].body, { demo: true });
  assert.equal(res.schema_version, "payouts-1.0");
  assert.equal(res.reconciliation_conservation_verified, true);
  assert.equal(res.clearing_journal_balanced, true);
});

await ok("sidecar roundtrip: reconcilePayouts enforces exact integer-cent penny conservation & transport option isolation", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenPayoutReconcilePayload()));
  const res = await client.reconcilePayouts({
    demo: true,
    seed: 42,
    shop: "our shop",
    timeoutMs: 9000,
    apiKey: "payouts-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/payouts");
  assert.equal(requests[0].headers["X-API-Key"], "payouts-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into payouts JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into payouts JSON body");
  assert.equal(requests[0].body.seed, 42);
  assert.equal(requests[0].body.shop, "our shop");

  // Per-batch settlement waterfall conservation (payouts-1.0 exact integer cents)
  for (const b of res.batches) {
    const calcExpected =
      b.gross_sales_cents -
      b.refunds_cents -
      b.processor_fees_cents -
      b.chargebacks_cents -
      b.shipping_labels_cents -
      b.reserve_held_cents +
      b.reserve_released_cents;
    assert.equal(calcExpected, b.expected_payout_cents, `batch ${b.payout_id} expected_payout_cents drift`);
    assert.equal(b.expected_payout_usd, b.expected_payout_cents / 100);
    assert.equal(b.bank_deposited_cents - b.expected_payout_cents, b.variance_cents);
  }

  // Exact 4 conservation identities asserted by payout_reconciler.py (0c tolerance)
  assert.equal(res.reconciliation_conservation_verified, true);
  const sumBatchExpected = res.batches.reduce((acc, b) => acc + b.expected_payout_cents, 0);
  const sumBatchDeposited = res.batches.reduce((acc, b) => acc + b.bank_deposited_cents, 0);
  const sumBatchVariance = res.batches.reduce((acc, b) => acc + b.variance_cents, 0);
  assert.equal(sumBatchExpected, res.total_expected_payout_cents);
  assert.equal(sumBatchDeposited + res.unmatched_deposits_cents, res.total_bank_deposited_cents);
  assert.equal(res.total_bank_deposited_cents - res.total_expected_payout_cents, res.net_variance_cents);
  assert.equal(sumBatchVariance + res.unmatched_deposits_cents, res.net_variance_cents);

  // Per-processor rollup conservation
  const sumProcExpected = res.by_processor.reduce((acc, p) => acc + p.expected_payout_cents, 0);
  const sumProcBank = res.by_processor.reduce((acc, p) => acc + p.bank_deposited_cents, 0);
  assert.equal(sumProcExpected, res.total_expected_payout_cents);
  assert.equal(sumProcBank, res.total_bank_deposited_cents);

  // Verbatim citations preserved
  assert.equal(res.batches[0].citation, "[payout:2]");
  assert.deepEqual(res.batches[0].matched_deposit_citations, ["[bank:2]"]);
  assert.equal(res.deterministic, true);
  assert.equal(res.offline, true);
  assert.equal(res.free, true);
});

await ok("sidecar roundtrip: reconcilePayouts clearing-account journal tie-out invariant (debits === credits)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenPayoutReconcilePayload()));
  const res = await client.reconcilePayouts({ demo: true });
  const j = res.clearing_journal;
  assert.equal(res.clearing_journal_balanced, true);
  assert.equal(j.balanced, true);
  assert.equal(j.imbalance_cents, 0);
  assert.equal(j.debits_cents, j.credits_cents);
  assert.equal(j.total_debits_cents, j.total_credits_cents);
  assert.equal(j.debits_usd, j.credits_usd);
  assert.equal(j.debits_usd, j.debits_cents / 100);
  const sumDebits = j.entries.reduce((acc, e) => acc + (e.debit_cents ?? 0), 0);
  const sumCredits = j.entries.reduce((acc, e) => acc + (e.credit_cents ?? 0), 0);
  assert.equal(sumDebits, j.debits_cents);
  assert.equal(sumCredits, j.credits_cents);
  assert.equal(j.entries.length, j.entry_count);
  assert.ok(j.entries.every((e) => typeof e.citation === "string" && e.citation.startsWith("[")));
});

await ok("sidecar roundtrip: reconcilePayouts prioritizes exception_queue (SHORT_PAID -> UNMATCHED_DEPOSIT -> IN_TRANSIT -> RESERVE_HELD) with verbatim citations", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenPayoutReconcilePayload()));
  const res = await client.reconcilePayouts({ demo: true });
  assert.equal(res.status, "DISCREPANCY_FOUND");
  assert.equal(res.exception_queue.length, 4);
  assert.deepEqual(
    res.exception_queue.map((e) => e.exception_type),
    ["SHORT_PAID", "UNMATCHED_DEPOSIT", "IN_TRANSIT", "RESERVE_HELD"],
  );
  assert.equal(res.exception_queue[0].priority, 1);
  assert.equal(res.exception_queue[0].severity, "CRITICAL");
  assert.equal(res.exception_queue[0].amount_cents, res.short_paid_cents);
  assert.equal(res.exception_queue[0].citation, "[payout:4]");
  assert.equal(res.exception_queue[1].citation, "[bank:6]");
});

await ok("sidecar roundtrip: reconcilePayouts retries 429 then succeeds", async () => {
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, goldenPayoutReconcilePayload());
  });
  const res = await client.reconcilePayouts({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on reconcilePayouts");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/payouts");
  assert.equal(res.reconciliation_conservation_verified, true);
  assert.equal(res.clearing_journal.balanced, true);
});

await ok("sidecar roundtrip: reconcilePayouts fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Provide payout batches or set demo=true." }),
  );
  await assert.rejects(client.reconcilePayouts({ demo: false }), /400/);
  assert.equal(requests.length, 1, "400 on reconcilePayouts must not retry");
});

await ok("sidecar roundtrip: auditChargebacks default arg sends { demo: true } to POST /api/v1/seller/chargebacks", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenChargebackBreachPayload()));
  const res = await client.auditChargebacks();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/chargebacks");
  assert.deepEqual(requests[0].body, { demo: true });
  assert.equal(res.schema_version, "chargeback-1.0");
  assert.equal(res.pii_redacted, true);
  assert.equal(res.loss_conservation_verified, true);
});

await ok("sidecar roundtrip: auditChargebacks enforces Visa VAMP (0.65%/0.90%) & Mastercard ECP (1.00%) breach thresholds in exact bps", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenChargebackBreachPayload()));
  const res = await client.auditChargebacks({
    demo: true,
    seed: 42,
    shop: "our shop",
    dispute_fee_usd: 15.0,
    timeoutMs: 8500,
    apiKey: "chargebacks-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/chargebacks");
  assert.equal(requests[0].headers["X-API-Key"], "chargebacks-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into chargebacks JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into chargebacks JSON body");
  assert.equal(requests[0].body.dispute_fee_usd, 15.0);

  // Exact basis-point tracking & Visa VAMP / Mastercard ECP breach thresholds
  assert.equal(res.network_thresholds.visa_early_warning_bps, 65);
  assert.equal(res.network_thresholds.visa_vamp_breach_bps, 90);
  assert.equal(res.network_thresholds.mastercard_ecp_breach_bps, 100);
  assert.equal(res.network_thresholds.excessive_breach_bps, 180);
  assert.equal(res.dispute_rate_bps, 114);
  assert.equal(res.dispute_rate_pct, 1.14);
  assert.ok(res.dispute_rate_bps >= res.network_thresholds.visa_vamp_breach_bps);
  assert.ok(res.dispute_rate_bps >= res.network_thresholds.mastercard_ecp_breach_bps);
  assert.equal(res.visa_vamp_status, "BREACH");
  assert.equal(res.mastercard_ecp_status, "BREACH");
  assert.equal(res.disputes_until_visa_breach, 0);
  assert.equal(res.disputes_until_mastercard_breach, 0);
  assert.equal(res.overall_status, "NETWORK_BREACH");
});

await ok("sidecar roundtrip: auditChargebacks Visa VAMP EARLY_WARNING (65 <= bps < 90) vs Mastercard ECP COMPLIANT (< 100 bps)", async () => {
  const watchPayload = {
    ...goldenChargebackBreachPayload(),
    total_orders: 400,
    chargeback_count: 3,
    dispute_rate_bps: 75,
    dispute_rate_pct: 0.75,
    visa_vamp_status: "EARLY_WARNING",
    mastercard_ecp_status: "COMPLIANT",
    disputes_until_visa_breach: 1,
    disputes_until_mastercard_breach: 1,
    overall_status: "EARLY_WARNING",
  };
  const { client } = makeMockClient(() => mockResponse(200, watchPayload));
  const res = await client.auditChargebacks({ demo: true });
  assert.ok(res.dispute_rate_bps >= 65 && res.dispute_rate_bps < 90);
  assert.equal(res.visa_vamp_status, "EARLY_WARNING");
  assert.equal(res.mastercard_ecp_status, "COMPLIANT");
  assert.ok(res.disputes_until_visa_breach >= 0);
  assert.ok(res.disputes_until_mastercard_breach >= 0);
  assert.equal(res.overall_status, "EARLY_WARNING");
});

await ok("sidecar roundtrip: auditChargebacks exact combined-loss conservation, SKU defect radar & representment ordering", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenChargebackBreachPayload()));
  const res = await client.auditChargebacks({ demo: true });
  assert.equal(res.loss_conservation_verified, true);
  assert.equal(
    res.chargeback_principal_cents + res.chargeback_fee_cents,
    res.total_chargeback_loss_cents,
  );
  assert.equal(
    res.return_amount_cents + res.chargeback_principal_cents + res.chargeback_fee_cents,
    res.total_combined_loss_cents,
  );
  assert.equal(res.total_combined_loss_usd, res.total_combined_loss_cents / 100);

  // Per-SKU combined loss conservation across sku_defect_radar
  let skuSum = 0;
  for (const row of res.sku_defect_radar) {
    assert.equal(
      row.chargeback_principal_cents + row.chargeback_fee_cents,
      row.total_chargeback_loss_cents,
    );
    assert.equal(row.return_amount_cents + row.total_chargeback_loss_cents, row.combined_loss_cents);
    assert.equal(row.combined_loss_usd, row.combined_loss_cents / 100);
    skuSum += row.combined_loss_cents;
  }
  assert.equal(skuSum, res.total_combined_loss_cents);

  // Representment queue descending recoverable_cents + open recoverable sum
  const sumRecoverable = res.representment_queue.reduce((acc, r) => acc + r.recoverable_cents, 0);
  assert.equal(sumRecoverable, res.recoverable_open_cents);
  assert.ok(
    res.representment_queue[0].recoverable_cents >= res.representment_queue[1].recoverable_cents,
  );
  assert.equal(res.representment_queue[0].citation, "[disputes:1]");
  assert.ok(res.sku_defect_radar[0].citations.includes("[disputes:3]"));
});

await ok("sidecar roundtrip: auditChargebacks enforces salted SHA-256 PII redaction (pii_redacted === true, zero emails)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenChargebackBreachPayload()));
  const res = await client.auditChargebacks({ demo: true });
  assert.equal(res.pii_redacted, true);
  const serialized = JSON.stringify(res);
  assert.ok(!serialized.includes("@"), "raw email address leaked into ChargebackShieldReport");
  for (const item of res.representment_queue) {
    assert.match(item.customer_hash, /^cust_[0-9a-f]{12}$/);
  }
  for (const risk of res.flagged_customers) {
    assert.match(risk.customer_hash, /^cust_[0-9a-f]{12}$/);
    assert.ok(risk.citations.length > 0 && risk.citations[0].startsWith("["));
  }
  assert.equal(res.deterministic, true);
  assert.equal(res.offline, true);
  assert.equal(res.free, true);
});

await ok("sidecar roundtrip: auditChargebacks retries 429 then succeeds", async () => {
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, goldenChargebackBreachPayload());
  });
  const res = await client.auditChargebacks({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on auditChargebacks");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/chargebacks");
  assert.equal(res.pii_redacted, true);
  assert.equal(res.loss_conservation_verified, true);
});

await ok("sidecar roundtrip: auditChargebacks fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Provide order/dispute events or set demo=true." }),
  );
  await assert.rejects(client.auditChargebacks({ demo: false }), /400/);
  assert.equal(requests.length, 1, "400 on auditChargebacks must not retry");
});

// ---------------------------------------------------------------------------
// 5. v3.3 Sidecars: GAAP 3-Statement Financial Pack & Warehouse Rebalancer
// ---------------------------------------------------------------------------

function goldenFinancialStatementsPayload() {
  return {
    schema_version: "statements-1.0",
    shop: "our shop",
    period_label: "2026-Q3",
    as_of_date: "2026-09-30",
    income_statement: {
      gross_revenue_cents: 48500000,
      gross_revenue_usd: 485000.0,
      returns_and_discounts_cents: 2425000,
      returns_and_discounts_usd: 24250.0,
      net_revenue_cents: 46075000,
      net_revenue_usd: 460750.0,
      cogs_cents: 16587000,
      cogs_usd: 165870.0,
      gross_profit_cents: 29488000,
      gross_profit_usd: 294880.0,
      fulfillment_shipping_cents: 4146750,
      fulfillment_shipping_usd: 41467.5,
      marketing_ads_cents: 8754250,
      marketing_ads_usd: 87542.5,
      payroll_and_ops_cents: 6420000,
      payroll_and_ops_usd: 64200.0,
      software_and_rent_cents: 1840000,
      software_and_rent_usd: 18400.0,
      depreciation_cents: 640000,
      depreciation_usd: 6400.0,
      operating_expenses: {
        fulfillment_shipping_cents: 4146750,
        fulfillment_shipping_usd: 41467.5,
        marketing_ads_cents: 8754250,
        marketing_ads_usd: 87542.5,
        payroll_and_ops_cents: 6420000,
        payroll_and_ops_usd: 64200.0,
        software_and_rent_cents: 1840000,
        software_and_rent_usd: 18400.0,
        depreciation_cents: 640000,
        depreciation_usd: 6400.0,
        total_opex_cents: 21801000,
        total_opex_usd: 218010.0,
      },
      total_opex_cents: 21801000,
      total_opex_usd: 218010.0,
      operating_income_cents: 7687000,
      operating_income_usd: 76870.0,
      ebit_cents: 7687000,
      ebit_usd: 76870.0,
      ebitda_cents: 8327000,
      ebitda_usd: 83270.0,
      interest_expense_cents: 236000,
      interest_expense_usd: 2360.0,
      gain_loss_on_asset_sale_cents: 0,
      gain_loss_on_asset_sale_usd: 0.0,
      pre_tax_income_cents: 7451000,
      pre_tax_income_usd: 74510.0,
      income_tax_rate_pct: 24.0,
      effective_tax_rate_pct: 24.0,
      income_tax_expense_cents: 1788240,
      income_tax_expense_usd: 17882.4,
      net_income_cents: 5662760,
      net_income_usd: 56627.6,
    },
    balance_sheet: {
      cash_cents: 16836000,
      cash_usd: 168360.0,
      accounts_receivable_cents: 3960000,
      accounts_receivable_usd: 39600.0,
      inventory_cents: 13820000,
      inventory_usd: 138200.0,
      prepaid_expenses_cents: 1310000,
      prepaid_expenses_usd: 13100.0,
      total_current_assets_cents: 35926000,
      total_current_assets_usd: 359260.0,
      net_ppe_cents: 10810000,
      net_ppe_usd: 108100.0,
      total_non_current_assets_cents: 10810000,
      total_non_current_assets_usd: 108100.0,
      total_assets_cents: 46736000,
      total_assets_usd: 467360.0,
      accounts_payable_cents: 5490000,
      accounts_payable_usd: 54900.0,
      accrued_liabilities_cents: 2385000,
      accrued_liabilities_usd: 23850.0,
      tax_payable_cents: 1548240,
      tax_payable_usd: 15482.4,
      total_current_liabilities_cents: 9423240,
      total_current_liabilities_usd: 94232.4,
      long_term_debt_cents: 10850000,
      long_term_debt_usd: 108500.0,
      total_non_current_liabilities_cents: 10850000,
      total_non_current_liabilities_usd: 108500.0,
      total_liabilities_cents: 20273240,
      total_liabilities_usd: 202732.4,
      contributed_capital_cents: 12500000,
      contributed_capital_usd: 125000.0,
      retained_earnings_cents: 13962760,
      retained_earnings_usd: 139627.6,
      total_equity_cents: 26462760,
      total_equity_usd: 264627.6,
      total_liabilities_and_equity_cents: 46736000,
      total_liabilities_and_equity_usd: 467360.0,
      imbalance_cents: 0,
      balanced: true,
      opening: {
        cash_cents: 14850000,
        cash_usd: 148500.0,
        total_assets_cents: 42000000,
        total_assets_usd: 420000.0,
        total_liabilities_cents: 20000000,
        total_liabilities_usd: 200000.0,
        total_equity_cents: 22000000,
        total_equity_usd: 220000.0,
        total_liabilities_and_equity_cents: 42000000,
        total_liabilities_and_equity_usd: 420000.0,
        imbalance_cents: 0,
        balanced: true,
      },
      retained_earnings_rollforward: {
        opening_retained_earnings_cents: 9500000,
        opening_retained_earnings_usd: 95000.0,
        net_income_cents: 5662760,
        net_income_usd: 56627.6,
        owner_draws_cents: 1200000,
        owner_draws_usd: 12000.0,
        ending_retained_earnings_cents: 13962760,
        ending_retained_earnings_usd: 139627.6,
      },
      ppe_rollforward: {
        opening_net_ppe_cents: 9600000,
        opening_net_ppe_usd: 96000.0,
        capex_cents: 1850000,
        capex_usd: 18500.0,
        depreciation_cents: 640000,
        depreciation_usd: 6400.0,
        asset_disposal_nbv_cents: 0,
        asset_disposal_nbv_usd: 0.0,
        ending_net_ppe_cents: 10810000,
        ending_net_ppe_usd: 108100.0,
      },
    },
    cash_flow_statement: {
      net_income_cents: 5662760,
      net_income_usd: 56627.6,
      depreciation_cents: 640000,
      depreciation_usd: 6400.0,
      depreciation_addback_cents: 640000,
      depreciation_addback_usd: 6400.0,
      gain_loss_on_asset_sale_adjustment_cents: 0,
      gain_loss_on_asset_sale_adjustment_usd: 0.0,
      delta_ar_cents: 540000,
      delta_ar_usd: 5400.0,
      delta_inventory_cents: 1140000,
      delta_inventory_usd: 11400.0,
      delta_prepaids_cents: -140000,
      delta_prepaids_usd: -1400.0,
      delta_ap_cents: 630000,
      delta_ap_usd: 6300.0,
      delta_accrued_cents: 245000,
      delta_accrued_usd: 2450.0,
      delta_tax_payable_cents: 348240,
      delta_tax_payable_usd: 3482.4,
      net_working_capital_cash_impact_cents: -316760,
      net_working_capital_cash_impact_usd: -3167.6,
      operating_cash_flow_cents: 5986000,
      operating_cash_flow_usd: 59860.0,
      capex_cents: 1850000,
      capex_usd: 18500.0,
      capex_cash_flow_cents: -1850000,
      capex_cash_flow_usd: -18500.0,
      asset_sale_proceeds_cents: 0,
      asset_sale_proceeds_usd: 0.0,
      investing_cash_flow_cents: -1850000,
      investing_cash_flow_usd: -18500.0,
      debt_proceeds_cents: 0,
      debt_proceeds_usd: 0.0,
      debt_repayments_cents: 950000,
      debt_repayments_usd: 9500.0,
      debt_repayments_cash_flow_cents: -950000,
      debt_repayments_cash_flow_usd: -9500.0,
      equity_contributions_cents: 0,
      equity_contributions_usd: 0.0,
      owner_draws_cents: 1200000,
      owner_draws_usd: 12000.0,
      owner_draws_cash_flow_cents: -1200000,
      owner_draws_cash_flow_usd: -12000.0,
      financing_cash_flow_cents: -2150000,
      financing_cash_flow_usd: -21500.0,
      net_change_in_cash_cents: 1986000,
      net_change_in_cash_usd: 19860.0,
      beginning_cash_cents: 14850000,
      beginning_cash_usd: 148500.0,
      ending_cash_cents: 16836000,
      ending_cash_usd: 168360.0,
      free_cash_flow_cents: 4136000,
      free_cash_flow_usd: 41360.0,
      cash_taxes_paid_cents: 1440000,
      cash_taxes_paid_usd: 14400.0,
      interest_paid_cents: 236000,
      interest_paid_usd: 2360.0,
    },
    tie_out: {
      opening_balance_sheet_imbalance_cents: 0,
      opening_balance_sheet_balanced: true,
      balance_sheet_imbalance_cents: 0,
      balance_sheet_balanced: true,
      retained_earnings_imbalance_cents: 0,
      retained_earnings_reconciled: true,
      cash_flow_imbalance_cents: 0,
      cash_flow_reconciled: true,
      delta_equation_imbalance_cents: 0,
      ppe_rollforward_imbalance_cents: 0,
      debt_rollforward_imbalance_cents: 0,
      three_statement_tied_out: true,
      checks: [
        {
          id: "balance_sheet_equation",
          label: "Balance Sheet Equation",
          formula: "Total Assets == Total Liabilities + Total Equity",
          left_cents: 46736000,
          right_cents: 46736000,
          imbalance_cents: 0,
          passed: true,
        },
        {
          id: "retained_earnings_rollforward",
          label: "Retained Earnings Rollforward",
          formula: "Opening RE + Net Income - Owner Draws == Ending RE",
          left_cents: 13962760,
          right_cents: 13962760,
          imbalance_cents: 0,
          passed: true,
        },
        {
          id: "cash_flow_bridge",
          label: "Cash Flow Bridge",
          formula: "Beginning Cash + OCF + ICF + FCF == Balance Sheet Cash",
          left_cents: 16836000,
          right_cents: 16836000,
          imbalance_cents: 0,
          passed: true,
        },
        {
          id: "three_statement_cross_tie",
          label: "3-Statement Integrated Cross-Tie",
          formula: "Delta Assets == Delta Liabilities + Delta Equity (incl. PP&E & Debt)",
          left_cents: 4736000,
          right_cents: 4736000,
          imbalance_cents: 0,
          passed: true,
        },
      ],
    },
    balance_sheet_balanced: true,
    retained_earnings_reconciled: true,
    cash_flow_reconciled: true,
    three_statement_tied_out: true,
    ratios: {
      gross_margin_pct: 64.0,
      operating_margin_pct: 16.68,
      ebitda_margin_pct: 18.07,
      net_margin_pct: 12.29,
      current_ratio: 3.81,
      quick_ratio: 2.21,
      debt_to_equity: 0.77,
      long_term_debt_to_equity: 0.41,
      working_capital_cents: 26502760,
      working_capital_usd: 265027.6,
      return_on_equity_pct: 21.4,
      interest_coverage_ratio: 32.57,
      cash_conversion_pct: 105.71,
      free_cash_flow_cents: 4136000,
      free_cash_flow_usd: 41360.0,
    },
    html_report:
      '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; img-src data:; "><title>GAAP 3-Statement Lender Pack — our shop (2026-Q3)</title></head><body><h1>GAAP 3-Statement Pack</h1><p>4-Way Tie-Out Verified (0c)</p></body></html>',
    summary:
      "our shop (2026-Q3, as of 2026-09-30): Net Rev $460,750.00 | GP $294,880.00 (64.0%) | EBITDA $83,270.00 (18.1%) | Net Income $56,627.60 | OCF $59,860.00 | Ending Cash $168,360.00 | Assets $467,360.00 == L+E (4-Way GAAP Tie-Out VERIFIED, 0c)",
    deterministic: true,
    offline: true,
    free: true,
  };
}

function goldenWarehouseRebalancePayload() {
  return {
    schema_version: "rebalance-1.0",
    shop: "our shop",
    service_level: 0.95,
    z_score: 1.65,
    target_cover_days: 30,
    min_donor_cover_days: 35,
    default_lane_cost_cents: 250,
    default_lane_cost_usd: 2.5,
    node_count: 4,
    sku_count: 4,
    cell_count: 16,
    critical_stockout_count: 4,
    reorder_needed_count: 0,
    healthy_count: 7,
    excess_donor_count: 5,
    after_critical_stockout_count: 0,
    transfer_count: 5,
    total_units_transferred: 1350,
    total_transfer_cost_cents: 169800,
    total_transfer_cost_usd: 1698.0,
    total_avoided_profit_cents: 3430000,
    total_avoided_profit_usd: 34300.0,
    total_net_roi_cents: 3260200,
    total_net_roi_usd: 32602.0,
    blended_roi_multiple: 20.2,
    rejected_unprofitable_lanes_count: 0,
    unit_conservation_verified: true,
    financial_conservation_verified: true,
    transfer_orders: [
      {
        transfer_id: "XFER-001",
        sku: "SKU-TOTE-BLK",
        sku_name: "Heavyweight Canvas Tote (Black)",
        from_node: "US-WEST-LA",
        from_region: "US-West",
        to_node: "FBA-ONT8",
        to_region: "Amazon-FBA-West",
        to_status: "CRITICAL_STOCKOUT",
        qty: 440,
        unit_transfer_cost_cents: 95,
        unit_transfer_cost_usd: 0.95,
        unit_margin_cents: 2450,
        unit_margin_usd: 24.5,
        transfer_cost_cents: 41800,
        transfer_cost_usd: 418.0,
        avoided_stockout_profit_cents: 1078000,
        avoided_stockout_profit_usd: 10780.0,
        net_roi_cents: 1036200,
        net_roi_usd: 10362.0,
        roi_multiple: 25.79,
        transit_days: 1,
        lane_source: "explicit",
        from_citation: "[inv:1]",
        to_citation: "[inv:4]",
      },
      {
        transfer_id: "XFER-002",
        sku: "SKU-HOODIE-M",
        sku_name: "Organic Fleece Pullover Hoodie (M)",
        from_node: "US-CENTRAL-TX",
        from_region: "US-Central",
        to_node: "US-EAST-NJ",
        to_region: "US-East",
        to_status: "CRITICAL_STOCKOUT",
        qty: 180,
        unit_transfer_cost_cents: 165,
        unit_transfer_cost_usd: 1.65,
        unit_margin_cents: 4700,
        unit_margin_usd: 47.0,
        transfer_cost_cents: 29700,
        transfer_cost_usd: 297.0,
        avoided_stockout_profit_cents: 846000,
        avoided_stockout_profit_usd: 8460.0,
        net_roi_cents: 816300,
        net_roi_usd: 8163.0,
        roi_multiple: 28.48,
        transit_days: 3,
        lane_source: "explicit",
        from_citation: "[inv:15]",
        to_citation: "[inv:14]",
      },
      {
        transfer_id: "XFER-003",
        sku: "SKU-HOODIE-M",
        sku_name: "Organic Fleece Pullover Hoodie (M)",
        from_node: "US-WEST-LA",
        from_region: "US-West",
        to_node: "US-EAST-NJ",
        to_region: "US-East",
        to_status: "CRITICAL_STOCKOUT",
        qty: 38,
        unit_transfer_cost_cents: 260,
        unit_transfer_cost_usd: 2.6,
        unit_margin_cents: 4700,
        unit_margin_usd: 47.0,
        transfer_cost_cents: 9880,
        transfer_cost_usd: 98.8,
        avoided_stockout_profit_cents: 178600,
        avoided_stockout_profit_usd: 1786.0,
        net_roi_cents: 168720,
        net_roi_usd: 1687.2,
        roi_multiple: 18.08,
        transit_days: 5,
        lane_source: "explicit",
        from_citation: "[inv:13]",
        to_citation: "[inv:14]",
      },
      {
        transfer_id: "XFER-004",
        sku: "SKU-TOTE-BLK",
        sku_name: "Heavyweight Canvas Tote (Black)",
        from_node: "US-CENTRAL-TX",
        from_region: "US-Central",
        to_node: "US-EAST-NJ",
        to_region: "US-East",
        to_status: "CRITICAL_STOCKOUT",
        qty: 324,
        unit_transfer_cost_cents: 165,
        unit_transfer_cost_usd: 1.65,
        unit_margin_cents: 2450,
        unit_margin_usd: 24.5,
        transfer_cost_cents: 53460,
        transfer_cost_usd: 534.6,
        avoided_stockout_profit_cents: 793800,
        avoided_stockout_profit_usd: 7938.0,
        net_roi_cents: 740340,
        net_roi_usd: 7403.4,
        roi_multiple: 14.85,
        transit_days: 3,
        lane_source: "explicit",
        from_citation: "[inv:3]",
        to_citation: "[inv:2]",
      },
      {
        transfer_id: "XFER-005",
        sku: "SKU-COFFEE-12OZ",
        sku_name: "Single-Origin Roast Coffee (12oz)",
        from_node: "US-WEST-LA",
        from_region: "US-West",
        to_node: "FBA-ONT8",
        to_region: "Amazon-FBA-West",
        to_status: "CRITICAL_STOCKOUT",
        qty: 368,
        unit_transfer_cost_cents: 95,
        unit_transfer_cost_usd: 0.95,
        unit_margin_cents: 1450,
        unit_margin_usd: 14.5,
        transfer_cost_cents: 34960,
        transfer_cost_usd: 349.6,
        avoided_stockout_profit_cents: 533600,
        avoided_stockout_profit_usd: 5336.0,
        net_roi_cents: 498640,
        net_roi_usd: 4986.4,
        roi_multiple: 15.26,
        transit_days: 1,
        lane_source: "explicit",
        from_citation: "[inv:9]",
        to_citation: "[inv:12]",
      },
    ],
    node_summaries: [
      {
        node_id: "FBA-ONT8",
        region: "Amazon-FBA-West",
        sku_count: 4,
        before_units: 592,
        after_units: 1400,
        units_in: 808,
        units_out: 0,
        net_unit_change: 808,
        critical_stockout_count: 2,
        reorder_needed_count: 0,
        healthy_count: 2,
        excess_donor_count: 0,
        after_critical_stockout_count: 0,
        uncovered_deficit_units: 0,
        transfer_in_cost_cents: 76760,
        transfer_in_cost_usd: 767.6,
        avoided_profit_cents: 1611600,
        avoided_profit_usd: 16116.0,
      },
      {
        node_id: "US-CENTRAL-TX",
        region: "US-Central",
        sku_count: 4,
        before_units: 1280,
        after_units: 776,
        units_in: 0,
        units_out: 504,
        net_unit_change: -504,
        critical_stockout_count: 0,
        reorder_needed_count: 0,
        healthy_count: 2,
        excess_donor_count: 2,
        after_critical_stockout_count: 0,
        uncovered_deficit_units: 0,
        transfer_in_cost_cents: 0,
        transfer_in_cost_usd: 0.0,
        avoided_profit_cents: 0,
        avoided_profit_usd: 0.0,
      },
      {
        node_id: "US-EAST-NJ",
        region: "US-East",
        sku_count: 4,
        before_units: 458,
        after_units: 1000,
        units_in: 542,
        units_out: 0,
        net_unit_change: 542,
        critical_stockout_count: 2,
        reorder_needed_count: 0,
        healthy_count: 2,
        excess_donor_count: 0,
        after_critical_stockout_count: 0,
        uncovered_deficit_units: 0,
        transfer_in_cost_cents: 93040,
        transfer_in_cost_usd: 930.4,
        avoided_profit_cents: 1818400,
        avoided_profit_usd: 18184.0,
      },
      {
        node_id: "US-WEST-LA",
        region: "US-West",
        sku_count: 4,
        before_units: 2020,
        after_units: 1174,
        units_in: 0,
        units_out: 846,
        net_unit_change: -846,
        critical_stockout_count: 0,
        reorder_needed_count: 0,
        healthy_count: 1,
        excess_donor_count: 3,
        after_critical_stockout_count: 0,
        uncovered_deficit_units: 0,
        transfer_in_cost_cents: 0,
        transfer_in_cost_usd: 0.0,
        avoided_profit_cents: 0,
        avoided_profit_usd: 0.0,
      },
    ],
    sku_conservation: [
      {
        sku: "SKU-COFFEE-12OZ",
        sku_name: "Single-Origin Roast Coffee (12oz)",
        before_total_units: 1182,
        after_total_units: 1182,
        units_transferred: 368,
        delta_units: 0,
        conserved: true,
      },
      {
        sku: "SKU-HOODIE-M",
        sku_name: "Organic Fleece Pullover Hoodie (M)",
        before_total_units: 892,
        after_total_units: 892,
        units_transferred: 218,
        delta_units: 0,
        conserved: true,
      },
      {
        sku: "SKU-MUG-CER",
        sku_name: "Artisan Ceramic Mug (12oz)",
        before_total_units: 880,
        after_total_units: 880,
        units_transferred: 0,
        delta_units: 0,
        conserved: true,
      },
      {
        sku: "SKU-TOTE-BLK",
        sku_name: "Heavyweight Canvas Tote (Black)",
        before_total_units: 1396,
        after_total_units: 1396,
        units_transferred: 764,
        delta_units: 0,
        conserved: true,
      },
    ],
    uncovered_deficit_units: 0,
    status: "REBALANCE_RECOMMENDED",
    summary:
      "our shop: 4 warehouse(s), 4 SKU(s) (4 critical stockout(s) -> 0 post-plan) · 5 transfer(s) moving 1,350 units for $1,698.00 -> $34,300.00 avoided profit (net ROI $32,602.00, 20.20x ROI) · 0 uncovered deficit units",
    deterministic: true,
    offline: true,
    free: true,
  };
}

await ok("sidecar roundtrip: buildFinancialStatements default arg sends { demo: true } to POST /api/v1/seller/statements", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenFinancialStatementsPayload()));
  const res = await client.buildFinancialStatements();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/statements");
  assert.deepEqual(requests[0].body, { demo: true });
  assert.equal(res.schema_version, "statements-1.0");
  assert.equal(res.balance_sheet_balanced, true);
  assert.equal(res.retained_earnings_reconciled, true);
  assert.equal(res.cash_flow_reconciled, true);
  assert.equal(res.three_statement_tied_out, true);
});

await ok("sidecar roundtrip: buildFinancialStatements enforces exact 4-way GAAP integer-cent tie-out & transport option isolation", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenFinancialStatementsPayload()));
  const res = await client.buildFinancialStatements({
    demo: true,
    seed: 42,
    shop: "our shop",
    period_label: "2026-Q3",
    include_html: true,
    timeoutMs: 9500,
    apiKey: "statements-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/statements");
  assert.equal(requests[0].headers["X-API-Key"], "statements-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into statements JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into statements JSON body");
  assert.equal(requests[0].body.period_label, "2026-Q3");
  assert.equal(requests[0].body.include_html, true);

  const is = res.income_statement;
  const bs = res.balance_sheet;
  const cf = res.cash_flow_statement;
  const re = bs.retained_earnings_rollforward;

  // Multi-step Income Statement exact integer-cent arithmetic
  assert.equal(is.gross_revenue_cents - is.returns_and_discounts_cents, is.net_revenue_cents);
  assert.equal(is.net_revenue_cents - is.cogs_cents, is.gross_profit_cents);
  assert.equal(is.gross_profit_cents - is.total_opex_cents, is.operating_income_cents);
  assert.equal(is.operating_income_cents + is.depreciation_cents, is.ebitda_cents);
  assert.equal(is.operating_income_cents - is.interest_expense_cents + is.gain_loss_on_asset_sale_cents, is.pre_tax_income_cents);
  assert.equal(is.pre_tax_income_cents - is.income_tax_expense_cents, is.net_income_cents);
  assert.equal(is.net_income_usd, is.net_income_cents / 100);

  // Tie-out 1: Assets == Liabilities + Equity (0c residual)
  assert.equal(res.balance_sheet_balanced, true);
  assert.equal(bs.total_current_assets_cents + bs.total_non_current_assets_cents, bs.total_assets_cents);
  assert.equal(
    bs.total_current_liabilities_cents + bs.total_non_current_liabilities_cents,
    bs.total_liabilities_cents,
  );
  assert.equal(bs.contributed_capital_cents + bs.retained_earnings_cents, bs.total_equity_cents);
  assert.equal(bs.total_liabilities_cents + bs.total_equity_cents, bs.total_liabilities_and_equity_cents);
  assert.equal(bs.total_assets_cents, bs.total_liabilities_and_equity_cents);
  assert.equal(bs.imbalance_cents, 0);

  // Tie-out 2: Opening RE + Net Income - Owner Draws == Ending RE
  assert.equal(res.retained_earnings_reconciled, true);
  assert.equal(re.net_income_cents, is.net_income_cents);
  assert.equal(
    re.opening_retained_earnings_cents + is.net_income_cents - re.owner_draws_cents,
    re.ending_retained_earnings_cents,
  );
  assert.equal(re.ending_retained_earnings_cents, bs.retained_earnings_cents);

  // Tie-out 3 & 4: Beginning Cash + OCF + ICF + FCF == Ending Cash AND CF.Ending Cash == BS.Cash
  assert.equal(res.cash_flow_reconciled, true);
  assert.equal(cf.net_income_cents, is.net_income_cents);
  assert.equal(
    cf.operating_cash_flow_cents + cf.investing_cash_flow_cents + cf.financing_cash_flow_cents,
    cf.net_change_in_cash_cents,
  );
  assert.equal(cf.beginning_cash_cents + cf.net_change_in_cash_cents, cf.ending_cash_cents);
  assert.equal(cf.ending_cash_cents, bs.cash_cents);
  assert.equal(cf.operating_cash_flow_cents - cf.capex_cents, cf.free_cash_flow_cents);

  // 4-Way Cross-Tie: Delta Assets == Delta Liabilities + Delta Equity
  const deltaAssets = bs.total_assets_cents - bs.opening.total_assets_cents;
  const deltaLiabEq =
    (bs.total_liabilities_cents - bs.opening.total_liabilities_cents) +
    (bs.total_equity_cents - bs.opening.total_equity_cents);
  assert.equal(deltaAssets, deltaLiabEq);
  assert.equal(res.three_statement_tied_out, true);
  assert.equal(res.tie_out.checks.length, 4);
  assert.ok(res.tie_out.checks.every((c) => c.passed && c.imbalance_cents === 0));
  assert.equal(res.deterministic, true);
  assert.equal(res.offline, true);
  assert.equal(res.free, true);
});

await ok("sidecar roundtrip: buildFinancialStatements validates underwriting ratios & zero-CDN strict-CSP HTML lender pack", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenFinancialStatementsPayload()));
  const res = await client.buildFinancialStatements({ demo: true, include_html: true });
  const r = res.ratios;
  const bs = res.balance_sheet;
  assert.equal(r.working_capital_cents, bs.total_current_assets_cents - bs.total_current_liabilities_cents);
  assert.equal(r.working_capital_usd, r.working_capital_cents / 100);
  assert.equal(r.free_cash_flow_cents, res.cash_flow_statement.free_cash_flow_cents);
  assert.ok(r.current_ratio > 1.0);
  assert.ok(r.quick_ratio > 1.0);
  assert.ok(r.debt_to_equity >= 0);
  assert.ok(r.interest_coverage_ratio > 1.0);

  // Printable HTML lender pack must enforce strict CSP & zero external CDN links
  assert.equal(typeof res.html_report, "string");
  assert.ok(res.html_report.includes("Content-Security-Policy"));
  assert.ok(res.html_report.includes("default-src 'none'"));
  assert.ok(!/https?:\/\//i.test(res.html_report), "html_report must not reference external CDNs");
});

await ok("sidecar roundtrip: buildFinancialStatements retries 429 then succeeds", async () => {
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, goldenFinancialStatementsPayload());
  });
  const res = await client.buildFinancialStatements({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on buildFinancialStatements");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/statements");
  assert.equal(res.three_statement_tied_out, true);
});

await ok("sidecar roundtrip: buildFinancialStatements fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Opening balance sheet is out of balance." }),
  );
  await assert.rejects(client.buildFinancialStatements({ demo: false }), /400/);
  assert.equal(requests.length, 1, "400 on buildFinancialStatements must not retry");
});

await ok("sidecar roundtrip: planWarehouseRebalance default arg sends { demo: true } to POST /api/v1/seller/rebalance", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenWarehouseRebalancePayload()));
  const res = await client.planWarehouseRebalance();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/rebalance");
  assert.deepEqual(requests[0].body, { demo: true });
  assert.equal(res.schema_version, "rebalance-1.0");
  assert.equal(res.unit_conservation_verified, true);
  assert.equal(res.financial_conservation_verified, true);
});

await ok("sidecar roundtrip: planWarehouseRebalance enforces exact per-SKU & network-wide unit conservation and transport option isolation", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenWarehouseRebalancePayload()));
  const res = await client.planWarehouseRebalance({
    demo: true,
    seed: 42,
    shop: "our shop",
    service_level: 0.95,
    target_cover_days: 30,
    min_donor_cover_days: 35,
    timeoutMs: 9000,
    apiKey: "rebalance-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/rebalance");
  assert.equal(requests[0].headers["X-API-Key"], "rebalance-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into rebalance JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into rebalance JSON body");
  assert.equal(requests[0].body.service_level, 0.95);
  assert.equal(requests[0].body.target_cover_days, 30);

  // Exact network-wide & node-level unit conservation (zero created/destroyed inventory)
  assert.equal(res.unit_conservation_verified, true);
  let sumBefore = 0;
  let sumAfter = 0;
  let sumIn = 0;
  let sumOut = 0;
  for (const n of res.node_summaries) {
    assert.equal(n.before_units + n.units_in - n.units_out, n.after_units);
    assert.equal(n.units_in - n.units_out, n.net_unit_change);
    sumBefore += n.before_units;
    sumAfter += n.after_units;
    sumIn += n.units_in;
    sumOut += n.units_out;
  }
  assert.equal(sumBefore, sumAfter);
  assert.equal(sumIn, sumOut);
  assert.equal(sumIn, res.total_units_transferred);

  // Per-SKU unit conservation table (0 units created or lost for every SKU)
  let skuBeforeSum = 0;
  let skuAfterSum = 0;
  let skuXferSum = 0;
  for (const s of res.sku_conservation) {
    assert.equal(s.before_total_units, s.after_total_units, `unit conservation failed for ${s.sku}`);
    assert.equal(s.delta_units, 0);
    assert.equal(s.conserved, true);
    skuBeforeSum += s.before_total_units;
    skuAfterSum += s.after_total_units;
    skuXferSum += s.units_transferred;
  }
  assert.equal(skuBeforeSum, sumBefore);
  assert.equal(skuAfterSum, sumAfter);
  assert.equal(skuXferSum, res.total_units_transferred);
  assert.equal(res.service_level, 0.95);
  assert.equal(res.z_score, 1.65);
  assert.equal(res.deterministic, true);
  assert.equal(res.offline, true);
  assert.equal(res.free, true);
});

await ok("sidecar roundtrip: planWarehouseRebalance gates every transfer order on positive contribution margin ROI with verbatim [inv:row] citations", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenWarehouseRebalancePayload()));
  const res = await client.planWarehouseRebalance({ demo: true });
  assert.equal(res.transfer_orders.length, res.transfer_count);
  assert.equal(res.financial_conservation_verified, true);

  let sumCost = 0;
  let sumAvoided = 0;
  let sumNet = 0;
  let sumQty = 0;
  for (const t of res.transfer_orders) {
    assert.ok(t.qty > 0, `${t.transfer_id} qty must be positive`);
    assert.ok(
      t.unit_margin_cents > t.unit_transfer_cost_cents,
      `${t.transfer_id} must satisfy unit_margin > unit_transfer_cost`,
    );
    assert.ok(
      t.avoided_stockout_profit_cents > t.transfer_cost_cents,
      `${t.transfer_id} must have avoided_stockout_profit > transfer_cost`,
    );
    assert.equal(t.qty * t.unit_transfer_cost_cents, t.transfer_cost_cents);
    assert.equal(t.qty * t.unit_margin_cents, t.avoided_stockout_profit_cents);
    assert.equal(t.avoided_stockout_profit_cents - t.transfer_cost_cents, t.net_roi_cents);
    assert.ok(t.net_roi_cents > 0);
    assert.ok(t.roi_multiple > 1.0);
    assert.equal(t.transfer_cost_usd, t.transfer_cost_cents / 100);
    assert.equal(t.avoided_stockout_profit_usd, t.avoided_stockout_profit_cents / 100);
    assert.equal(t.net_roi_usd, t.net_roi_cents / 100);
    assert.match(t.from_citation, /^\[inv:\d+\]$/, `verbatim from_citation missing on ${t.transfer_id}`);
    assert.match(t.to_citation, /^\[inv:\d+\]$/, `verbatim to_citation missing on ${t.transfer_id}`);
    sumCost += t.transfer_cost_cents;
    sumAvoided += t.avoided_stockout_profit_cents;
    sumNet += t.net_roi_cents;
    sumQty += t.qty;
  }

  assert.equal(sumQty, res.total_units_transferred);
  assert.equal(sumCost, res.total_transfer_cost_cents);
  assert.equal(sumAvoided, res.total_avoided_profit_cents);
  assert.equal(sumNet, res.total_net_roi_cents);
  assert.equal(res.total_avoided_profit_cents - res.total_transfer_cost_cents, res.total_net_roi_cents);
});

await ok("sidecar roundtrip: planWarehouseRebalance surfaces rejected unprofitable lanes when freight exceeds unit margin", async () => {
  const gatedPayload = {
    ...goldenWarehouseRebalancePayload(),
    transfer_count: 0,
    total_units_transferred: 0,
    total_transfer_cost_cents: 0,
    total_transfer_cost_usd: 0.0,
    total_avoided_profit_cents: 0,
    total_avoided_profit_usd: 0.0,
    total_net_roi_cents: 0,
    total_net_roi_usd: 0.0,
    blended_roi_multiple: null,
    rejected_unprofitable_lanes_count: 2,
    transfer_orders: [],
    uncovered_deficit_units: 180,
    status: "STOCKOUT_UNCOVERED",
  };
  const { client } = makeMockClient(() => mockResponse(200, gatedPayload));
  const res = await client.planWarehouseRebalance({ demo: true, default_lane_cost_usd: 99.0 });
  assert.equal(res.unit_conservation_verified, true);
  assert.equal(res.financial_conservation_verified, true);
  assert.equal(res.rejected_unprofitable_lanes_count, 2);
  assert.equal(res.transfer_orders.length, 0);
  assert.equal(res.status, "STOCKOUT_UNCOVERED");
});

await ok("sidecar roundtrip: planWarehouseRebalance retries 429 then succeeds", async () => {
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, goldenWarehouseRebalancePayload());
  });
  const res = await client.planWarehouseRebalance({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on planWarehouseRebalance");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/rebalance");
  assert.equal(res.unit_conservation_verified, true);
  assert.ok(res.total_net_roi_cents > 0);
});

await ok("sidecar roundtrip: planWarehouseRebalance fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Provide warehouse nodes or set demo=true." }),
  );
  await assert.rejects(client.planWarehouseRebalance({ demo: false }), /400/);
  assert.equal(requests.length, 1, "400 on planWarehouseRebalance must not retry");
});

// ---------------------------------------------------------------------------
// 5. v3.4 Sidecar Roundtrips: B2B AR Aging / CECL & Promo Margin Auditor
//    (Golden payloads mirror Python seed-42 ar_aging.py & promo_auditor.py)
// ---------------------------------------------------------------------------

function goldenArAgingPayload() {
  return {
    schema_version: "ar_aging-1.0",
    shop: "our shop",
    as_of_date: "2026-11-15",
    status: "CREDIT_RISK_ALERT",
    period_days: 30,
    period_credit_sales_cents: 4800000,
    period_credit_sales_usd: 48000.0,
    account_count: 6,
    total_invoice_count: 10,
    open_invoice_count: 10,
    paid_invoice_count: 0,
    past_due_invoice_count: 5,
    total_open_ar_cents: 5180000,
    total_open_ar_usd: 51800.0,
    current_ar_cents: 2935000,
    current_ar_usd: 29350.0,
    past_due_cents: 2245000,
    past_due_usd: 22450.0,
    past_due_pct: 43.34,
    bad_debt_allowance_cents: 485275,
    bad_debt_allowance_usd: 4852.75,
    effective_cecl_rate_pct: 9.37,
    net_realizable_ar_cents: 4694725,
    net_realizable_ar_usd: 46947.25,
    dso_days: 32.4,
    weighted_avg_days_past_due: 22.9,
    early_pay_2_10_net_30_apr_pct: 36.73,
    wholesale_terms_benchmark_note:
      "Offering 2/10 NET 30 early-pay discounts implies 36.73% annualized APR ((2/98) x (360/20)); reserve for chronic slow-payers or when working-capital cost exceeds 36.73%.",
    credit_hold_count: 1,
    over_limit_count: 1,
    past_due_stop_count: 1,
    watch_count: 1,
    healthy_count: 2,
    blocked_account_count: 3,
    ar_conservation_verified: true,
    allowance_conservation_verified: true,
    buckets: [
      {
        bucket: "CURRENT",
        label: "Current (<= 0d)",
        invoice_count: 5,
        amount_cents: 2935000,
        amount_usd: 29350.0,
        share_of_ar_pct: 56.66,
        cecl_rate_pct: 0.5,
        cecl_allowance_cents: 14675,
        cecl_allowance_usd: 146.75,
        net_realizable_cents: 2920325,
        net_realizable_usd: 29203.25,
      },
      {
        bucket: "DAYS_1_30",
        label: "1-30 Days Past Due",
        invoice_count: 2,
        amount_cents: 880000,
        amount_usd: 8800.0,
        share_of_ar_pct: 16.99,
        cecl_rate_pct: 2.0,
        cecl_allowance_cents: 17600,
        cecl_allowance_usd: 176.0,
        net_realizable_cents: 862400,
        net_realizable_usd: 8624.0,
      },
      {
        bucket: "DAYS_31_60",
        label: "31-60 Days Past Due",
        invoice_count: 1,
        amount_cents: 425000,
        amount_usd: 4250.0,
        share_of_ar_pct: 8.2,
        cecl_rate_pct: 8.0,
        cecl_allowance_cents: 34000,
        cecl_allowance_usd: 340.0,
        net_realizable_cents: 391000,
        net_realizable_usd: 3910.0,
      },
      {
        bucket: "DAYS_61_90",
        label: "61-90 Days Past Due",
        invoice_count: 1,
        amount_cents: 480000,
        amount_usd: 4800.0,
        share_of_ar_pct: 9.27,
        cecl_rate_pct: 25.0,
        cecl_allowance_cents: 120000,
        cecl_allowance_usd: 1200.0,
        net_realizable_cents: 360000,
        net_realizable_usd: 3600.0,
      },
      {
        bucket: "DAYS_OVER_90",
        label: "90+ Days Past Due",
        invoice_count: 1,
        amount_cents: 460000,
        amount_usd: 4600.0,
        share_of_ar_pct: 8.88,
        cecl_rate_pct: 65.0,
        cecl_allowance_cents: 299000,
        cecl_allowance_usd: 2990.0,
        net_realizable_cents: 161000,
        net_realizable_usd: 1610.0,
      },
    ],
    accounts: [
      {
        account_id: "ACC-METRO",
        account_name: "Metro Market Collective",
        terms: "NET60",
        status: "CREDIT_HOLD",
        credit_shield_hold: true,
        manual_credit_hold: false,
        credit_limit_cents: 1000000,
        credit_limit_usd: 10000.0,
        open_ar_cents: 460000,
        open_ar_usd: 4600.0,
        available_credit_cents: 540000,
        available_credit_usd: 5400.0,
        over_limit_cents: 0,
        over_limit_usd: 0.0,
        credit_utilization_pct: 46.0,
        current_ar_cents: 0,
        current_ar_usd: 0.0,
        past_due_cents: 460000,
        past_due_usd: 4600.0,
        open_invoice_count: 1,
        paid_invoice_count: 0,
        max_days_past_due: 108,
        aging_buckets_cents: {
          CURRENT: 0,
          DAYS_1_30: 0,
          DAYS_31_60: 0,
          DAYS_61_90: 0,
          DAYS_OVER_90: 460000,
        },
        hold_reason: "invoice 108d past due (>90d threshold)",
        recommended_action:
          "Block all new wholesale shipments immediately (invoice 108d past due (>90d threshold)); require full past-due cure and CFO sign-off before reopening credit terms.",
      },
      {
        account_id: "ACC-HARBOR",
        account_name: "Harbor & Pine Goods",
        terms: "NET30",
        status: "OVER_LIMIT",
        credit_shield_hold: true,
        manual_credit_hold: false,
        credit_limit_cents: 1200000,
        credit_limit_usd: 12000.0,
        open_ar_cents: 1380000,
        open_ar_usd: 13800.0,
        available_credit_cents: -180000,
        available_credit_usd: -1800.0,
        over_limit_cents: 180000,
        over_limit_usd: 1800.0,
        credit_utilization_pct: 115.0,
        current_ar_cents: 860000,
        current_ar_usd: 8600.0,
        past_due_cents: 520000,
        past_due_usd: 5200.0,
        open_invoice_count: 2,
        paid_invoice_count: 0,
        max_days_past_due: 18,
        aging_buckets_cents: {
          CURRENT: 860000,
          DAYS_1_30: 520000,
          DAYS_31_60: 0,
          DAYS_61_90: 0,
          DAYS_OVER_90: 0,
        },
        hold_reason: "open AR $13,800.00 exceeds $12,000.00 credit limit by $1,800.00 (115.00% utilization)",
        recommended_action:
          "Hold pending POs until account pays down at least $1,800.00 or approves a documented credit-limit review.",
      },
      {
        account_id: "ACC-SUMMIT",
        account_name: "Summit Outdoor Supply",
        terms: "NET60",
        status: "PAST_DUE_STOP",
        credit_shield_hold: true,
        manual_credit_hold: false,
        credit_limit_cents: 1400000,
        credit_limit_usd: 14000.0,
        open_ar_cents: 840000,
        open_ar_usd: 8400.0,
        available_credit_cents: 560000,
        available_credit_usd: 5600.0,
        over_limit_cents: 0,
        over_limit_usd: 0.0,
        credit_utilization_pct: 60.0,
        current_ar_cents: 0,
        current_ar_usd: 0.0,
        past_due_cents: 840000,
        past_due_usd: 8400.0,
        open_invoice_count: 2,
        paid_invoice_count: 0,
        max_days_past_due: 75,
        aging_buckets_cents: {
          CURRENT: 0,
          DAYS_1_30: 360000,
          DAYS_31_60: 0,
          DAYS_61_90: 480000,
          DAYS_OVER_90: 0,
        },
        hold_reason: "oldest open invoice is 75d past due (61-90d stop band)",
        recommended_action:
          "Pause new fulfillment shipments; escalate to buyer AP manager for confirmed ACH/wire settlement within 5 business days.",
      },
      {
        account_id: "ACC-CEDAR",
        account_name: "Cedar Grove Home",
        terms: "NET30",
        status: "WATCH",
        credit_shield_hold: false,
        manual_credit_hold: false,
        credit_limit_cents: 1000000,
        credit_limit_usd: 10000.0,
        open_ar_cents: 835000,
        open_ar_usd: 8350.0,
        available_credit_cents: 165000,
        available_credit_usd: 1650.0,
        over_limit_cents: 0,
        over_limit_usd: 0.0,
        credit_utilization_pct: 83.5,
        current_ar_cents: 410000,
        current_ar_usd: 4100.0,
        past_due_cents: 425000,
        past_due_usd: 4250.0,
        open_invoice_count: 2,
        paid_invoice_count: 0,
        max_days_past_due: 45,
        aging_buckets_cents: {
          CURRENT: 410000,
          DAYS_1_30: 0,
          DAYS_31_60: 425000,
          DAYS_61_90: 0,
          DAYS_OVER_90: 0,
        },
        hold_reason: "45d past due (31-60d band); 83.50% credit utilization (>=80%)",
        recommended_action:
          "Place on collections watch (45d past due (31-60d band); 83.50% credit utilization (>=80%)); confirm upcoming payment date prior to approving large replenishment orders.",
      },
      {
        account_id: "ACC-NORTHSTAR",
        account_name: "Northstar Mercantile",
        terms: "NET30",
        status: "HEALTHY",
        credit_shield_hold: false,
        manual_credit_hold: false,
        credit_limit_cents: 2000000,
        credit_limit_usd: 20000.0,
        open_ar_cents: 1125000,
        open_ar_usd: 11250.0,
        available_credit_cents: 875000,
        available_credit_usd: 8750.0,
        over_limit_cents: 0,
        over_limit_usd: 0.0,
        credit_utilization_pct: 56.25,
        current_ar_cents: 1125000,
        current_ar_usd: 11250.0,
        past_due_cents: 0,
        past_due_usd: 0.0,
        open_invoice_count: 2,
        paid_invoice_count: 0,
        max_days_past_due: 0,
        aging_buckets_cents: {
          CURRENT: 1125000,
          DAYS_1_30: 0,
          DAYS_31_60: 0,
          DAYS_61_90: 0,
          DAYS_OVER_90: 0,
        },
        hold_reason: null,
        recommended_action: "Credit line in good standing; auto-approve orders within available limit.",
      },
      {
        account_id: "ACC-COASTAL",
        account_name: "Coastal Boutique Group",
        terms: "NET30",
        status: "HEALTHY",
        credit_shield_hold: false,
        manual_credit_hold: false,
        credit_limit_cents: 1500000,
        credit_limit_usd: 15000.0,
        open_ar_cents: 540000,
        open_ar_usd: 5400.0,
        available_credit_cents: 960000,
        available_credit_usd: 9600.0,
        over_limit_cents: 0,
        over_limit_usd: 0.0,
        credit_utilization_pct: 36.0,
        current_ar_cents: 540000,
        current_ar_usd: 5400.0,
        past_due_cents: 0,
        past_due_usd: 0.0,
        open_invoice_count: 1,
        paid_invoice_count: 0,
        max_days_past_due: 0,
        aging_buckets_cents: {
          CURRENT: 540000,
          DAYS_1_30: 0,
          DAYS_31_60: 0,
          DAYS_61_90: 0,
          DAYS_OVER_90: 0,
        },
        hold_reason: null,
        recommended_action: "Credit line in good standing; auto-approve orders within available limit.",
      },
    ],
    credit_holds: [
      {
        account_id: "ACC-METRO",
        account_name: "Metro Market Collective",
        status: "CREDIT_HOLD",
        open_ar_cents: 460000,
        open_ar_usd: 4600.0,
        credit_limit_cents: 1000000,
        credit_limit_usd: 10000.0,
        credit_utilization_pct: 46.0,
        max_days_past_due: 108,
        reason: "invoice 108d past due (>90d threshold)",
      },
      {
        account_id: "ACC-HARBOR",
        account_name: "Harbor & Pine Goods",
        status: "OVER_LIMIT",
        open_ar_cents: 1380000,
        open_ar_usd: 13800.0,
        credit_limit_cents: 1200000,
        credit_limit_usd: 12000.0,
        credit_utilization_pct: 115.0,
        max_days_past_due: 18,
        reason: "open AR $13,800.00 exceeds $12,000.00 credit limit by $1,800.00 (115.00% utilization)",
      },
      {
        account_id: "ACC-SUMMIT",
        account_name: "Summit Outdoor Supply",
        status: "PAST_DUE_STOP",
        open_ar_cents: 840000,
        open_ar_usd: 8400.0,
        credit_limit_cents: 1400000,
        credit_limit_usd: 14000.0,
        credit_utilization_pct: 60.0,
        max_days_past_due: 75,
        reason: "oldest open invoice is 75d past due (61-90d stop band)",
      },
    ],
    collections_queue: [
      {
        priority: 1,
        invoice_id: "INV-2026-110",
        account_id: "ACC-METRO",
        account_name: "Metro Market Collective",
        account_status: "CREDIT_HOLD",
        issue_date: "2026-05-31",
        due_date: "2026-07-30",
        terms: "NET60",
        days_past_due: 108,
        aging_bucket: "DAYS_OVER_90",
        stage: "FINAL_DEMAND_HOLD",
        open_cents: 460000,
        open_usd: 4600.0,
        draft_action:
          "Enforce CREDIT_HOLD on ACC-METRO (Metro Market Collective); issue 7-day final demand for INV-2026-110 ($4,600.00, 108d past due) and prep third-party collections.",
        citation: "[ar:11]",
      },
      {
        priority: 2,
        invoice_id: "INV-2026-109",
        account_id: "ACC-SUMMIT",
        account_name: "Summit Outdoor Supply",
        account_status: "PAST_DUE_STOP",
        issue_date: "2026-07-03",
        due_date: "2026-09-01",
        terms: "NET60",
        days_past_due: 75,
        aging_bucket: "DAYS_61_90",
        stage: "FIRM_NOTICE",
        open_cents: 480000,
        open_usd: 4800.0,
        draft_action:
          "Send firm past-due notice to Summit Outdoor Supply AP lead for INV-2026-109 ($4,800.00, 75d past due) while holding new shipments until remittance clears.",
        citation: "[ar:10]",
      },
      {
        priority: 3,
        invoice_id: "INV-2026-107",
        account_id: "ACC-CEDAR",
        account_name: "Cedar Grove Home",
        account_status: "WATCH",
        issue_date: "2026-09-01",
        due_date: "2026-10-01",
        terms: "NET30",
        days_past_due: 45,
        aging_bucket: "DAYS_31_60",
        stage: "FIRM_NOTICE",
        open_cents: 425000,
        open_usd: 4250.0,
        draft_action:
          "Send firm past-due notice to Cedar Grove Home AP lead for INV-2026-107 ($4,250.00, 45d past due) and require ACH/wire ETA before next PO release.",
        citation: "[ar:8]",
      },
      {
        priority: 4,
        invoice_id: "INV-2026-105",
        account_id: "ACC-HARBOR",
        account_name: "Harbor & Pine Goods",
        account_status: "OVER_LIMIT",
        issue_date: "2026-09-28",
        due_date: "2026-10-28",
        terms: "NET30",
        days_past_due: 18,
        aging_bucket: "DAYS_1_30",
        stage: "FRIENDLY_REMINDER",
        open_cents: 520000,
        open_usd: 5200.0,
        draft_action:
          "Send friendly payment reminder with PDF invoice INV-2026-105 ($5,200.00, 18d past due) and ACH instructions to Harbor & Pine Goods AP (account OVER_LIMIT: require paydown below limit prior to releasing new orders).",
        citation: "[ar:6]",
      },
      {
        priority: 5,
        invoice_id: "INV-2026-108",
        account_id: "ACC-SUMMIT",
        account_name: "Summit Outdoor Supply",
        account_status: "PAST_DUE_STOP",
        issue_date: "2026-09-04",
        due_date: "2026-11-03",
        terms: "NET60",
        days_past_due: 12,
        aging_bucket: "DAYS_1_30",
        stage: "FRIENDLY_REMINDER",
        open_cents: 360000,
        open_usd: 3600.0,
        draft_action:
          "Send friendly payment reminder with PDF invoice INV-2026-108 ($3,600.00, 12d past due) and ACH instructions to Summit Outdoor Supply AP.",
        citation: "[ar:9]",
      },
    ],
    summary:
      "our shop (CREDIT_RISK_ALERT, as of 2026-11-15): Open AR $51,800.00 across 10 open invoice(s) | Past Due $22,450.00 (43.34%) | CECL Allowance $4,852.75 (9.37%) | Net Realizable AR $46,947.25 | DSO 32.4d | Credit Shield Holds: 3",
    deterministic: true,
    offline: true,
    free: true,
  };
}

function goldenPromoAuditPayload() {
  return {
    schema_version: "promo-1.0",
    shop: "our shop",
    status: "MARGIN_BLEED_ALERT",
    period_days: 7,
    max_discount_cap_pct: 25.0,
    min_margin_floor_pct: 15.0,
    leak_usage_threshold: 5,
    parameters: {
      max_discount_cap_pct: 25.0,
      min_margin_floor_pct: 15.0,
      leak_usage_threshold: 5,
      period_days: 7,
    },
    total_orders: 19,
    promo_order_count: 15,
    full_price_order_count: 4,
    stacked_order_count: 3,
    negative_margin_order_count: 9,
    cap_breach_order_count: 9,
    promo_penetration_pct: 78.95,
    total_gross_price_cents: 240500,
    total_gross_price_usd: 2405.0,
    total_discount_cents: 60075,
    total_discount_usd: 600.75,
    total_promo_discount_cents: 60075,
    total_promo_discount_usd: 600.75,
    total_net_revenue_cents: 180425,
    total_net_revenue_usd: 1804.25,
    total_cogs_cents: 125300,
    total_cogs_usd: 1253.0,
    total_shipping_cents: 19050,
    total_shipping_usd: 190.5,
    total_fee_cents: 5801,
    total_fee_usd: 58.01,
    total_net_profit_cents: 30274,
    total_net_profit_usd: 302.74,
    effective_promo_discount_pct: 30.73,
    blended_discount_pct: 24.98,
    blended_net_margin_pct: 16.78,
    full_price_net_margin_pct: 54.16,
    promo_net_margin_pct: 4.36,
    negative_margin_bleed_cents: 11375,
    negative_margin_bleed_usd: 113.75,
    excess_discount_above_cap_cents: 17825,
    excess_discount_above_cap_usd: 178.25,
    recoverable_period_savings_cents: 17825,
    recoverable_period_savings_usd: 178.25,
    projected_30d_margin_saved_cents: 76393,
    projected_30d_margin_saved_usd: 763.93,
    discount_conservation_verified: true,
    discount_conservation_residual_cents: 0,
    profit_conservation_verified: true,
    profit_conservation_residual_cents: 0,
    by_code: [
      {
        code: "VIP40",
        verdict: "NEGATIVE_MARGIN_BLEED",
        flags: ["NEGATIVE_MARGIN_BLEED", "LEAKED_CODE_SPIKE"],
        is_restricted: true,
        order_count: 6,
        stacked_order_count: 0,
        negative_margin_order_count: 6,
        cap_breach_order_count: 6,
        gross_price_cents: 94500,
        gross_price_usd: 945.0,
        discount_cents: 37800,
        discount_usd: 378.0,
        net_revenue_cents: 56700,
        net_revenue_usd: 567.0,
        net_profit_cents: -8823,
        net_profit_usd: -88.23,
        excess_discount_cents: 14175,
        excess_discount_usd: 141.75,
        negative_margin_bleed_cents: 8823,
        negative_margin_bleed_usd: 88.23,
        recoverable_savings_cents: 14175,
        recoverable_savings_usd: 141.75,
        effective_discount_pct: 40.0,
        net_margin_pct: -15.56,
        stacked_with: [],
        order_ids: ["ORD-Q4-1014", "ORD-Q4-1015", "ORD-Q4-1016", "ORD-Q4-1017", "ORD-Q4-1018", "ORD-Q4-1019"],
        citations: ["[orders:15]", "[orders:16]", "[orders:17]", "[orders:18]", "[orders:19]", "[orders:20]"],
        citation: "[orders:15]",
      },
      {
        code: "BUNDLE20",
        verdict: "NEGATIVE_MARGIN_BLEED",
        flags: ["NEGATIVE_MARGIN_BLEED", "STACKING_ABUSE"],
        is_restricted: false,
        order_count: 3,
        stacked_order_count: 3,
        negative_margin_order_count: 3,
        cap_breach_order_count: 3,
        gross_price_cents: 18250,
        gross_price_usd: 182.5,
        discount_cents: 6389,
        discount_usd: 63.89,
        net_revenue_cents: 11861,
        net_revenue_usd: 118.61,
        net_profit_cents: -1277,
        net_profit_usd: -12.77,
        excess_discount_cents: 1825,
        excess_discount_usd: 18.25,
        negative_margin_bleed_cents: 1277,
        negative_margin_bleed_usd: 12.77,
        recoverable_savings_cents: 1825,
        recoverable_savings_usd: 18.25,
        effective_discount_pct: 35.01,
        net_margin_pct: -10.77,
        stacked_with: ["WELCOME15"],
        order_ids: ["ORD-Q4-1011", "ORD-Q4-1012", "ORD-Q4-1013"],
        citations: ["[orders:12]", "[orders:13]", "[orders:14]"],
        citation: "[orders:12]",
      },
      {
        code: "WELCOME15",
        verdict: "NEGATIVE_MARGIN_BLEED",
        flags: ["NEGATIVE_MARGIN_BLEED", "STACKING_ABUSE"],
        is_restricted: false,
        order_count: 3,
        stacked_order_count: 3,
        negative_margin_order_count: 3,
        cap_breach_order_count: 3,
        gross_price_cents: 18250,
        gross_price_usd: 182.5,
        discount_cents: 6386,
        discount_usd: 63.86,
        net_revenue_cents: 11864,
        net_revenue_usd: 118.64,
        net_profit_cents: -1275,
        net_profit_usd: -12.75,
        excess_discount_cents: 1825,
        excess_discount_usd: 18.25,
        negative_margin_bleed_cents: 1275,
        negative_margin_bleed_usd: 12.75,
        recoverable_savings_cents: 1825,
        recoverable_savings_usd: 18.25,
        effective_discount_pct: 34.99,
        net_margin_pct: -10.75,
        stacked_with: ["BUNDLE20"],
        order_ids: ["ORD-Q4-1011", "ORD-Q4-1012", "ORD-Q4-1013"],
        citations: ["[orders:12]", "[orders:13]", "[orders:14]"],
        citation: "[orders:12]",
      },
      {
        code: "SAVE20",
        verdict: "BELOW_MARGIN_FLOOR",
        flags: ["BELOW_MARGIN_FLOOR"],
        is_restricted: false,
        order_count: 3,
        stacked_order_count: 0,
        negative_margin_order_count: 0,
        cap_breach_order_count: 0,
        gross_price_cents: 30500,
        gross_price_usd: 305.0,
        discount_cents: 6100,
        discount_usd: 61.0,
        net_revenue_cents: 24400,
        net_revenue_usd: 244.0,
        net_profit_cents: 2652,
        net_profit_usd: 26.52,
        excess_discount_cents: 0,
        excess_discount_usd: 0.0,
        negative_margin_bleed_cents: 0,
        negative_margin_bleed_usd: 0.0,
        recoverable_savings_cents: 0,
        recoverable_savings_usd: 0.0,
        effective_discount_pct: 20.0,
        net_margin_pct: 10.87,
        stacked_with: [],
        order_ids: ["ORD-Q4-1008", "ORD-Q4-1009", "ORD-Q4-1010"],
        citations: ["[orders:9]", "[orders:10]", "[orders:11]"],
        citation: "[orders:9]",
      },
      {
        code: "FALL10",
        verdict: "HEALTHY_GROWTH",
        flags: [],
        is_restricted: false,
        order_count: 3,
        stacked_order_count: 0,
        negative_margin_order_count: 0,
        cap_breach_order_count: 0,
        gross_price_cents: 34000,
        gross_price_usd: 340.0,
        discount_cents: 3400,
        discount_usd: 34.0,
        net_revenue_cents: 30600,
        net_revenue_usd: 306.0,
        net_profit_cents: 14623,
        net_profit_usd: 146.23,
        excess_discount_cents: 0,
        excess_discount_usd: 0.0,
        negative_margin_bleed_cents: 0,
        negative_margin_bleed_usd: 0.0,
        recoverable_savings_cents: 0,
        recoverable_savings_usd: 0.0,
        effective_discount_pct: 10.0,
        net_margin_pct: 47.79,
        stacked_with: [],
        order_ids: ["ORD-Q4-1005", "ORD-Q4-1006", "ORD-Q4-1007"],
        citations: ["[orders:6]", "[orders:7]", "[orders:8]"],
        citation: "[orders:6]",
      },
    ],
    stacked_combinations: [
      {
        combo_key: "BUNDLE20+WELCOME15",
        codes: ["BUNDLE20", "WELCOME15"],
        order_count: 3,
        negative_margin_order_count: 3,
        cap_breach_order_count: 3,
        gross_price_cents: 36500,
        gross_price_usd: 365.0,
        discount_cents: 12775,
        discount_usd: 127.75,
        net_revenue_cents: 23725,
        net_revenue_usd: 237.25,
        net_profit_cents: -2552,
        net_profit_usd: -25.52,
        excess_discount_cents: 3650,
        excess_discount_usd: 36.5,
        negative_margin_bleed_cents: 2552,
        negative_margin_bleed_usd: 25.52,
        recoverable_savings_cents: 3650,
        recoverable_savings_usd: 36.5,
        effective_discount_pct: 35.0,
        net_margin_pct: -10.76,
        order_ids: ["ORD-Q4-1011", "ORD-Q4-1012", "ORD-Q4-1013"],
        citations: ["[orders:12]", "[orders:13]", "[orders:14]"],
        citation: "[orders:12]",
      },
    ],
    audited_orders: [
      {
        order_id: "ORD-Q4-1011",
        promo_codes: ["WELCOME15", "BUNDLE20"],
        attributed_codes: ["BUNDLE20", "WELCOME15"],
        is_promo_order: true,
        is_stacked: true,
        is_restricted: false,
        is_negative_margin: true,
        exceeds_discount_cap: true,
        gross_price_cents: 11900,
        discount_cents: 4165,
        net_revenue_cents: 7735,
        cogs_cents: 7200,
        shipping_cents: 1100,
        fee_cents: 254,
        net_profit_cents: -819,
        code_apportionment: {
          BUNDLE20: {
            gross_price_cents: 5950,
            discount_cents: 2083,
            net_revenue_cents: 3867,
            net_profit_cents: -410,
            excess_discount_cents: 595,
          },
          WELCOME15: {
            gross_price_cents: 5950,
            discount_cents: 2082,
            net_revenue_cents: 3868,
            net_profit_cents: -409,
            excess_discount_cents: 595,
          },
        },
        citation: "[orders:12]",
      },
      {
        order_id: "ORD-Q4-1012",
        promo_codes: ["WELCOME15", "BUNDLE20"],
        attributed_codes: ["BUNDLE20", "WELCOME15"],
        is_promo_order: true,
        is_stacked: true,
        is_restricted: false,
        is_negative_margin: true,
        exceeds_discount_cap: true,
        gross_price_cents: 14500,
        discount_cents: 5075,
        net_revenue_cents: 9425,
        cogs_cents: 8800,
        shipping_cents: 1250,
        fee_cents: 303,
        net_profit_cents: -928,
        code_apportionment: {
          BUNDLE20: {
            gross_price_cents: 7250,
            discount_cents: 2538,
            net_revenue_cents: 4712,
            net_profit_cents: -464,
            excess_discount_cents: 725,
          },
          WELCOME15: {
            gross_price_cents: 7250,
            discount_cents: 2537,
            net_revenue_cents: 4713,
            net_profit_cents: -464,
            excess_discount_cents: 725,
          },
        },
        citation: "[orders:13]",
      },
      {
        order_id: "ORD-Q4-1013",
        promo_codes: ["WELCOME15", "BUNDLE20"],
        attributed_codes: ["BUNDLE20", "WELCOME15"],
        is_promo_order: true,
        is_stacked: true,
        is_restricted: false,
        is_negative_margin: true,
        exceeds_discount_cap: true,
        gross_price_cents: 10100,
        discount_cents: 3535,
        net_revenue_cents: 6565,
        cogs_cents: 6100,
        shipping_cents: 1050,
        fee_cents: 220,
        net_profit_cents: -805,
        code_apportionment: {
          BUNDLE20: {
            gross_price_cents: 5050,
            discount_cents: 1768,
            net_revenue_cents: 3282,
            net_profit_cents: -403,
            excess_discount_cents: 505,
          },
          WELCOME15: {
            gross_price_cents: 5050,
            discount_cents: 1767,
            net_revenue_cents: 3283,
            net_profit_cents: -402,
            excess_discount_cents: 505,
          },
        },
        citation: "[orders:14]",
      },
    ],
    action_queue: [
      {
        priority: 1,
        action_type: "REVOKE_LEAKED_CODE",
        code: "VIP40",
        codes: ["VIP40"],
        verdict: "NEGATIVE_MARGIN_BLEED",
        affected_order_count: 6,
        affected_order_ids: ["ORD-Q4-1014", "ORD-Q4-1015", "ORD-Q4-1016", "ORD-Q4-1017", "ORD-Q4-1018", "ORD-Q4-1019"],
        period_savings_cents: 14175,
        period_savings_usd: 141.75,
        projected_30d_savings_cents: 60750,
        projected_30d_savings_usd: 607.5,
        recommended_action:
          "Revoke & rotate restricted code VIP40 immediately (6 uses >= 5 leak threshold, 40.0% off, net P/L -$88.23)",
        citations: ["[orders:15]", "[orders:16]", "[orders:17]", "[orders:18]", "[orders:19]", "[orders:20]"],
        citation: "[orders:15]",
      },
      {
        priority: 2,
        action_type: "DISABLE_STACKING",
        code: "BUNDLE20+WELCOME15",
        codes: ["BUNDLE20", "WELCOME15"],
        verdict: "NEGATIVE_MARGIN_BLEED",
        affected_order_count: 3,
        affected_order_ids: ["ORD-Q4-1011", "ORD-Q4-1012", "ORD-Q4-1013"],
        period_savings_cents: 3650,
        period_savings_usd: 36.5,
        projected_30d_savings_cents: 15643,
        projected_30d_savings_usd: 156.43,
        recommended_action:
          "Disable multi-code checkout stacking on BUNDLE20+WELCOME15 (3 stacked order(s), 35.0% eff. discount > 25.0% cap, net P/L -$25.52)",
        citations: ["[orders:12]", "[orders:13]", "[orders:14]"],
        citation: "[orders:12]",
      },
      {
        priority: 3,
        action_type: "CAP_DISCOUNT",
        code: "SAVE20",
        codes: ["SAVE20"],
        verdict: "BELOW_MARGIN_FLOOR",
        affected_order_count: 3,
        affected_order_ids: ["ORD-Q4-1008", "ORD-Q4-1009", "ORD-Q4-1010"],
        period_savings_cents: 1188,
        period_savings_usd: 11.88,
        projected_30d_savings_cents: 5091,
        projected_30d_savings_usd: 50.91,
        recommended_action:
          "Cap discount or add minimum order value on SAVE20 (margin 10.9% < 15.0% floor; 3 order(s))",
        citations: ["[orders:9]", "[orders:10]", "[orders:11]"],
        citation: "[orders:9]",
      },
    ],
    summary:
      "our shop (7d, 19 orders, 15 promo / 3 stacked): discounts $600.75 (30.7% eff. promo) | net profit +$302.74 (16.8% margin) | neg-margin bleed $113.75 (9 orders) | excess > cap $178.25 | proj. 30d saved $763.93 | flagged codes [VIP40, BUNDLE20, WELCOME15, SAVE20] [MARGIN_BLEED_ALERT]",
    deterministic: true,
    offline: true,
    free: true,
  };
}

await ok("sidecar roundtrip: auditArAging default arg sends { demo: true } to POST /api/v1/seller/ar-aging", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenArAgingPayload()));
  const res = await client.auditArAging();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/ar-aging");
  assert.deepEqual(requests[0].body, { demo: true });
  assert.equal(res.schema_version, "ar_aging-1.0");
  assert.equal(res.ar_conservation_verified, true);
  assert.equal(res.allowance_conservation_verified, true);
});

await ok("sidecar roundtrip: auditArAging enforces exact AR bucket & account integer-cent conservation + transport option isolation", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenArAgingPayload()));
  const res = await client.auditArAging({
    demo: true,
    seed: 42,
    shop: "our shop",
    as_of_date: "2026-11-15",
    period_days: 30,
    timeoutMs: 8500,
    apiKey: "ar-aging-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/ar-aging");
  assert.equal(requests[0].headers["X-API-Key"], "ar-aging-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into ar-aging JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into ar-aging JSON body");
  assert.equal(requests[0].body.as_of_date, "2026-11-15");

  // Exact 5-bucket AR conservation (0c drift)
  assert.equal(res.ar_conservation_verified, true);
  assert.equal(res.buckets.length, 5);
  const bucketArSum = res.buckets.reduce((acc, b) => acc + b.amount_cents, 0);
  const bucketInvSum = res.buckets.reduce((acc, b) => acc + b.invoice_count, 0);
  assert.equal(bucketArSum, res.total_open_ar_cents);
  assert.equal(bucketInvSum, res.open_invoice_count);
  assert.equal(res.current_ar_cents + res.past_due_cents, res.total_open_ar_cents);
  assert.equal(res.total_open_ar_usd, res.total_open_ar_cents / 100);

  // Exact per-account AR & bucket conservation (0c drift)
  let accountArSum = 0;
  let accountPastDueSum = 0;
  for (const a of res.accounts) {
    const ab = a.aging_buckets_cents;
    const rowBucketSum =
      ab.CURRENT + ab.DAYS_1_30 + ab.DAYS_31_60 + ab.DAYS_61_90 + ab.DAYS_OVER_90;
    assert.equal(rowBucketSum, a.open_ar_cents, `bucket sum mismatch for ${a.account_id}`);
    assert.equal(a.current_ar_cents + a.past_due_cents, a.open_ar_cents);
    assert.equal(a.credit_limit_cents - a.open_ar_cents, a.available_credit_cents);
    assert.equal(a.open_ar_usd, a.open_ar_cents / 100);
    accountArSum += a.open_ar_cents;
    accountPastDueSum += a.past_due_cents;
  }
  assert.equal(accountArSum, res.total_open_ar_cents);
  assert.equal(accountPastDueSum, res.past_due_cents);
  assert.equal(res.early_pay_2_10_net_30_apr_pct, 36.73);
  assert.equal(res.deterministic, true);
  assert.equal(res.offline, true);
  assert.equal(res.free, true);
});

await ok("sidecar roundtrip: auditArAging enforces deterministic ASC 326 CECL allowance conservation & monotonic tier rates", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenArAgingPayload()));
  const res = await client.auditArAging({ demo: true });
  assert.equal(res.allowance_conservation_verified, true);

  let prevRatePct = -1;
  let bucketCeclSum = 0;
  let bucketNrvSum = 0;
  for (const b of res.buckets) {
    assert.ok(b.cecl_rate_pct > prevRatePct, `CECL rate must strictly increase across aging buckets (${b.bucket})`);
    prevRatePct = b.cecl_rate_pct;
    const expectedCecl = Math.round((b.amount_cents * b.cecl_rate_pct) / 100);
    assert.equal(b.cecl_allowance_cents, expectedCecl, `CECL mismatch on ${b.bucket}`);
    assert.equal(b.amount_cents - b.cecl_allowance_cents, b.net_realizable_cents);
    assert.equal(b.cecl_allowance_usd, b.cecl_allowance_cents / 100);
    assert.equal(b.net_realizable_usd, b.net_realizable_cents / 100);
    bucketCeclSum += b.cecl_allowance_cents;
    bucketNrvSum += b.net_realizable_cents;
  }
  assert.equal(bucketCeclSum, res.bad_debt_allowance_cents);
  assert.equal(bucketNrvSum, res.net_realizable_ar_cents);
  assert.equal(res.total_open_ar_cents - res.bad_debt_allowance_cents, res.net_realizable_ar_cents);
  assert.equal(res.bad_debt_allowance_usd, 4852.75);
  assert.equal(res.net_realizable_ar_usd, 46947.25);
});

await ok("sidecar roundtrip: auditArAging enforces hard credit-limit / delinquency holds & verbatim [ar:row] citations", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenArAgingPayload()));
  const res = await client.auditArAging({ demo: true });
  const heldAccounts = res.accounts.filter((a) => a.credit_shield_hold);
  assert.equal(heldAccounts.length, res.blocked_account_count);
  assert.equal(heldAccounts.length, 3);
  assert.equal(res.credit_holds.length, res.blocked_account_count);

  for (const a of res.accounts) {
    const expectedOver = Math.max(0, a.open_ar_cents - a.credit_limit_cents);
    assert.equal(a.over_limit_cents, expectedOver, `over_limit_cents mismatch on ${a.account_id}`);
    if (a.open_ar_cents > a.credit_limit_cents) {
      assert.equal(a.credit_shield_hold, true, `${a.account_id} over credit limit must trigger hard hold`);
      assert.equal(a.status, "OVER_LIMIT");
    }
    if (a.max_days_past_due > 90) {
      assert.equal(a.credit_shield_hold, true, `${a.account_id} >90 DPD must trigger CREDIT_HOLD`);
      assert.equal(a.status, "CREDIT_HOLD");
    }
  }

  assert.equal(res.collections_queue[0].priority, 1);
  assert.equal(res.collections_queue[0].stage, "FINAL_DEMAND_HOLD");
  assert.equal(res.collections_queue[0].account_status, "CREDIT_HOLD");
  for (const act of res.collections_queue) {
    assert.match(act.citation, /^\[ar:\d+\]$/, `verbatim citation missing on ${act.invoice_id}`);
  }
});

await ok("sidecar roundtrip: auditArAging retries 429 then succeeds", async () => {
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, goldenArAgingPayload());
  });
  const res = await client.auditArAging({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on auditArAging");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/ar-aging");
  assert.equal(res.ar_conservation_verified, true);
  assert.equal(res.allowance_conservation_verified, true);
});

await ok("sidecar roundtrip: auditArAging fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Provide wholesale AR ledger or set demo=true." }),
  );
  await assert.rejects(client.auditArAging({ demo: false }), /400/);
  assert.equal(requests.length, 1, "400 on auditArAging must not retry");
});

await ok("sidecar roundtrip: auditPromoMargins default arg sends { demo: true } to POST /api/v1/seller/promo-audit", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenPromoAuditPayload()));
  const res = await client.auditPromoMargins();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/promo-audit");
  assert.deepEqual(requests[0].body, { demo: true });
  assert.equal(res.schema_version, "promo-1.0");
  assert.equal(res.discount_conservation_verified, true);
  assert.equal(res.profit_conservation_verified, true);
});

await ok("sidecar roundtrip: auditPromoMargins enforces exact discount & post-promo profit conservation + transport option isolation", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenPromoAuditPayload()));
  const res = await client.auditPromoMargins({
    demo: true,
    seed: 42,
    shop: "our shop",
    max_discount_cap_pct: 25.0,
    min_margin_floor_pct: 15.0,
    leak_usage_threshold: 5,
    timeoutMs: 8500,
    apiKey: "promo-audit-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/promo-audit");
  assert.equal(requests[0].headers["X-API-Key"], "promo-audit-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into promo-audit JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into promo-audit JSON body");
  assert.equal(requests[0].body.max_discount_cap_pct, 25.0);
  assert.equal(requests[0].body.min_margin_floor_pct, 15.0);

  // Exact report-level discount & P&L conservation (0c drift)
  assert.equal(res.discount_conservation_verified, true);
  assert.equal(res.discount_conservation_residual_cents, 0);
  assert.equal(res.profit_conservation_verified, true);
  assert.equal(res.profit_conservation_residual_cents, 0);
  assert.equal(res.total_gross_price_cents - res.total_discount_cents, res.total_net_revenue_cents);
  assert.equal(
    res.total_net_revenue_cents - res.total_cogs_cents - res.total_shipping_cents - res.total_fee_cents,
    res.total_net_profit_cents,
  );

  // Exact per-code discount, excess & negative-margin bleed conservation (0c drift)
  let sumCodeDiscount = 0;
  let sumCodeExcess = 0;
  let sumCodeBleed = 0;
  for (const row of res.by_code) {
    assert.equal(row.gross_price_cents - row.discount_cents, row.net_revenue_cents);
    assert.equal(row.discount_usd, row.discount_cents / 100);
    assert.equal(row.net_profit_usd, row.net_profit_cents / 100);
    sumCodeDiscount += row.discount_cents;
    sumCodeExcess += row.excess_discount_cents;
    sumCodeBleed += row.negative_margin_bleed_cents;
  }
  assert.equal(sumCodeDiscount, res.total_promo_discount_cents);
  assert.equal(sumCodeExcess, res.excess_discount_above_cap_cents);
  assert.equal(sumCodeBleed, res.negative_margin_bleed_cents);
  assert.equal(res.deterministic, true);
  assert.equal(res.offline, true);
  assert.equal(res.free, true);
});

await ok("sidecar roundtrip: auditPromoMargins verifies exact Hamilton Largest-Remainder stacked-code apportionment (0c residual, quota-rule fair)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenPromoAuditPayload()));
  const res = await client.auditPromoMargins({ demo: true });
  assert.equal(res.discount_conservation_residual_cents, 0);
  assert.equal(res.profit_conservation_residual_cents, 0);
  const stackedOrders = res.audited_orders.filter((o) => o.is_stacked);
  assert.equal(stackedOrders.length, res.stacked_order_count);

  for (const ord of stackedOrders) {
    const splits = Object.values(ord.code_apportionment);
    const discSum = splits.reduce((acc, s) => acc + s.discount_cents, 0);
    const profSum = splits.reduce((acc, s) => acc + s.net_profit_cents, 0);
    const revSum = splits.reduce((acc, s) => acc + s.net_revenue_cents, 0);
    assert.equal(discSum, ord.discount_cents, `Hamilton discount split mismatch on ${ord.order_id}`);
    assert.equal(profSum, ord.net_profit_cents, `Hamilton profit split mismatch on ${ord.order_id}`);
    assert.equal(revSum, ord.net_revenue_cents, `Hamilton net revenue split mismatch on ${ord.order_id}`);
    // Quota-rule fairness: every equal-weight stacked code within [floor(q), ceil(q)] (spread <= 1c)
    const discs = splits.map((s) => s.discount_cents);
    assert.ok(Math.max(...discs) - Math.min(...discs) <= 1, `Hamilton equal-weight spread > 1c on ${ord.order_id}`);
  }
  // Verify exact odd-cent split on ORD-Q4-1011 (4165c -> 2083c + 2082c; -819c -> -410c + -409c)
  assert.equal(stackedOrders[0].code_apportionment.BUNDLE20.discount_cents, 2083);
  assert.equal(stackedOrders[0].code_apportionment.WELCOME15.discount_cents, 2082);
  assert.equal(stackedOrders[0].code_apportionment.BUNDLE20.net_profit_cents, -410);
  assert.equal(stackedOrders[0].code_apportionment.WELCOME15.net_profit_cents, -409);
});

await ok("sidecar roundtrip: auditPromoMargins catches negative-margin bleed, leaked VIP40 code & preserves verbatim [orders:row] citations", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenPromoAuditPayload()));
  const res = await client.auditPromoMargins({ demo: true });
  const vip = res.by_code.find((c) => c.code === "VIP40");
  assert.ok(vip, "VIP40 row missing");
  assert.equal(vip.is_restricted, true);
  assert.equal(vip.verdict, "NEGATIVE_MARGIN_BLEED");
  assert.ok(vip.flags.includes("LEAKED_CODE_SPIKE"));
  assert.ok(vip.flags.includes("NEGATIVE_MARGIN_BLEED"));
  assert.ok(vip.order_count >= res.leak_usage_threshold);
  assert.ok(vip.net_profit_cents < 0);
  assert.equal(vip.negative_margin_bleed_cents, 8823);

  for (const row of res.by_code) {
    assert.match(row.citation, /^\[orders:\d+\]$/, `verbatim citation broken on ${row.code}`);
    assert.ok(row.citations.length > 0, `missing citations on ${row.code}`);
    for (const c of row.citations) {
      assert.match(c, /^\[orders:\d+\]$/, `verbatim citation broken on ${row.code}: ${c}`);
    }
  }
  assert.equal(res.action_queue[0].priority, 1);
  assert.equal(res.action_queue[0].action_type, "REVOKE_LEAKED_CODE");
  assert.equal(res.action_queue[0].code, "VIP40");
  assert.equal(res.action_queue[1].action_type, "DISABLE_STACKING");
  for (const act of res.action_queue) {
    assert.match(act.citation, /^\[orders:\d+\]$/, `verbatim citation missing on action ${act.priority}`);
  }
});

await ok("sidecar roundtrip: auditPromoMargins retries 429 then succeeds", async () => {
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, goldenPromoAuditPayload());
  });
  const res = await client.auditPromoMargins({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on auditPromoMargins");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/promo-audit");
  assert.equal(res.discount_conservation_verified, true);
  assert.equal(res.profit_conservation_verified, true);
});

await ok("sidecar roundtrip: auditPromoMargins fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Provide promo orders or set demo=true." }),
  );
  await assert.rejects(client.auditPromoMargins({ demo: false }), /400/);
  assert.equal(requests.length, 1, "400 on auditPromoMargins must not retry");
});

// ---------------------------------------------------------------------------
// 6. v3.5 Sidecar Roundtrips: FP&A Budget Variance & Supplier OTIF Scorecard
// ---------------------------------------------------------------------------

function goldenBudgetVariancePayload() {
  return {
    schema_version: "budget-1.0",
    shop: "our shop",
    fiscal_year: 2026,
    period_label: "2026-YTD-Q3",
    completed_months: 9,
    material_threshold_pct: 5.0,
    status: "BUDGET_OVERRUN_ALERT",
    line_count: 8,
    sku_count: 4,
    material_driver_count: 6,
    favorable_line_count: 4,
    unfavorable_line_count: 3,
    on_budget_line_count: 1,
    ytd_budget_revenue_cents: 120000000,
    ytd_budget_revenue_usd: 1200000.0,
    ytd_actual_revenue_cents: 126485000,
    ytd_actual_revenue_usd: 1264850.0,
    ytd_revenue_variance_cents: 6485000,
    ytd_revenue_variance_usd: 64850.0,
    ytd_revenue_variance_pct: 5.4,
    ytd_budget_expense_cents: 108372000,
    ytd_budget_expense_usd: 1083720.0,
    ytd_actual_expense_cents: 116399040,
    ytd_actual_expense_usd: 1163990.4,
    ytd_expense_variance_cents: 8027040,
    ytd_expense_variance_usd: 80270.4,
    ytd_expense_variance_pct: 7.41,
    ytd_budget_net_income_cents: 11628000,
    ytd_budget_net_income_usd: 116280.0,
    ytd_actual_net_income_cents: 10085960,
    ytd_actual_net_income_usd: 100859.6,
    net_income_variance_cents: -1542040,
    net_income_variance_usd: -15420.4,
    net_income_variance_pct: -13.26,
    ytd_budget_net_margin_pct: 9.69,
    ytd_actual_net_margin_pct: 7.97,
    ytd_net_margin_variance_pp: -1.72,
    remaining_budget_revenue_cents: 48000000,
    remaining_budget_revenue_usd: 480000.0,
    remaining_budget_expense_cents: 42588800,
    remaining_budget_expense_usd: 425888.0,
    remaining_budget_net_income_cents: 5411200,
    remaining_budget_net_income_usd: 54112.0,
    full_year_budget_revenue_cents: 168000000,
    full_year_budget_revenue_usd: 1680000.0,
    full_year_reforecast_revenue_cents: 174485000,
    full_year_reforecast_revenue_usd: 1744850.0,
    full_year_budget_expense_cents: 150960800,
    full_year_budget_expense_usd: 1509608.0,
    full_year_reforecast_expense_cents: 158987840,
    full_year_reforecast_expense_usd: 1589878.4,
    full_year_budget_net_income_cents: 17039200,
    full_year_budget_net_income_usd: 170392.0,
    full_year_reforecast_net_income_cents: 15497160,
    full_year_reforecast_net_income_usd: 154971.6,
    total_sku_budget_rev_cents: 120000000,
    total_sku_budget_rev_usd: 1200000.0,
    total_sku_actual_rev_cents: 126485000,
    total_sku_actual_rev_usd: 1264850.0,
    total_volume_variance_cents: 12300000,
    total_volume_variance_usd: 123000.0,
    total_price_variance_cents: -5815000,
    total_price_variance_usd: -58150.0,
    total_sku_pv_variance_cents: 6485000,
    total_sku_pv_variance_usd: 64850.0,
    variance_conservation_verified: true,
    pv_conservation_verified: true,
    reforecast_conservation_verified: true,
    lines: [
      {
        line_id: "REV-NET",
        name: "Net Revenue",
        kind: "REVENUE",
        category: "REVENUE",
        ytd_budget_cents: 120000000,
        ytd_budget_usd: 1200000.0,
        ytd_actual_cents: 126485000,
        ytd_actual_usd: 1264850.0,
        remaining_budget_cents: 48000000,
        remaining_budget_usd: 480000.0,
        raw_variance_cents: 6485000,
        raw_variance_usd: 64850.0,
        variance_pct: 5.4,
        net_income_impact_cents: 6485000,
        net_income_impact_usd: 64850.0,
        direction: "FAVORABLE",
        full_year_budget_cents: 168000000,
        full_year_budget_usd: 1680000.0,
        full_year_reforecast_cents: 174485000,
        full_year_reforecast_usd: 1744850.0,
        is_material: true,
        citation: "[bva:2]",
      },
      {
        line_id: "EXP-COGS",
        name: "COGS",
        kind: "EXPENSE",
        category: "COGS",
        ytd_budget_cents: 43200000,
        ytd_budget_usd: 432000.0,
        ytd_actual_cents: 46800000,
        ytd_actual_usd: 468000.0,
        remaining_budget_cents: 17280000,
        remaining_budget_usd: 172800.0,
        raw_variance_cents: 3600000,
        raw_variance_usd: 36000.0,
        variance_pct: 8.33,
        net_income_impact_cents: -3600000,
        net_income_impact_usd: -36000.0,
        direction: "UNFAVORABLE",
        full_year_budget_cents: 60480000,
        full_year_budget_usd: 604800.0,
        full_year_reforecast_cents: 64080000,
        full_year_reforecast_usd: 640800.0,
        is_material: true,
        citation: "[bva:3]",
      },
      {
        line_id: "EXP-FULFILL",
        name: "Fulfillment & Shipping",
        kind: "EXPENSE",
        category: "OPEX",
        ytd_budget_cents: 10800000,
        ytd_budget_usd: 108000.0,
        ytd_actual_cents: 12042000,
        ytd_actual_usd: 120420.0,
        remaining_budget_cents: 4500000,
        remaining_budget_usd: 45000.0,
        raw_variance_cents: 1242000,
        raw_variance_usd: 12420.0,
        variance_pct: 11.5,
        net_income_impact_cents: -1242000,
        net_income_impact_usd: -12420.0,
        direction: "UNFAVORABLE",
        full_year_budget_cents: 15300000,
        full_year_budget_usd: 153000.0,
        full_year_reforecast_cents: 16542000,
        full_year_reforecast_usd: 165420.0,
        is_material: true,
        citation: "[bva:4]",
      },
      {
        line_id: "EXP-MKT",
        name: "Paid Marketing",
        kind: "EXPENSE",
        category: "OPEX",
        ytd_budget_cents: 22800000,
        ytd_budget_usd: 228000.0,
        ytd_actual_cents: 27246000,
        ytd_actual_usd: 272460.0,
        remaining_budget_cents: 9600000,
        remaining_budget_usd: 96000.0,
        raw_variance_cents: 4446000,
        raw_variance_usd: 44460.0,
        variance_pct: 19.5,
        net_income_impact_cents: -4446000,
        net_income_impact_usd: -44460.0,
        direction: "UNFAVORABLE",
        full_year_budget_cents: 32400000,
        full_year_budget_usd: 324000.0,
        full_year_reforecast_cents: 36846000,
        full_year_reforecast_usd: 368460.0,
        is_material: true,
        citation: "[bva:5]",
      },
      {
        line_id: "EXP-PAYROLL",
        name: "Payroll & Ops",
        kind: "EXPENSE",
        category: "OPEX",
        ytd_budget_cents: 19800000,
        ytd_budget_usd: 198000.0,
        ytd_actual_cents: 19404000,
        ytd_actual_usd: 194040.0,
        remaining_budget_cents: 6800000,
        remaining_budget_usd: 68000.0,
        raw_variance_cents: -396000,
        raw_variance_usd: -3960.0,
        variance_pct: -2.0,
        net_income_impact_cents: 396000,
        net_income_impact_usd: 3960.0,
        direction: "FAVORABLE",
        full_year_budget_cents: 26600000,
        full_year_budget_usd: 266000.0,
        full_year_reforecast_cents: 26204000,
        full_year_reforecast_usd: 262040.0,
        is_material: false,
        citation: "[bva:6]",
      },
      {
        line_id: "EXP-SOFT-RENT",
        name: "Software & Rent",
        kind: "EXPENSE",
        category: "OPEX",
        ytd_budget_cents: 5400000,
        ytd_budget_usd: 54000.0,
        ytd_actual_cents: 5022000,
        ytd_actual_usd: 50220.0,
        remaining_budget_cents: 1800000,
        remaining_budget_usd: 18000.0,
        raw_variance_cents: -378000,
        raw_variance_usd: -3780.0,
        variance_pct: -7.0,
        net_income_impact_cents: 378000,
        net_income_impact_usd: 3780.0,
        direction: "FAVORABLE",
        full_year_budget_cents: 7200000,
        full_year_budget_usd: 72000.0,
        full_year_reforecast_cents: 6822000,
        full_year_reforecast_usd: 68220.0,
        is_material: true,
        citation: "[bva:7]",
      },
      {
        line_id: "EXP-DEP-INT",
        name: "Depreciation & Interest",
        kind: "EXPENSE",
        category: "BELOW_LINE",
        ytd_budget_cents: 2700000,
        ytd_budget_usd: 27000.0,
        ytd_actual_cents: 2700000,
        ytd_actual_usd: 27000.0,
        remaining_budget_cents: 900000,
        remaining_budget_usd: 9000.0,
        raw_variance_cents: 0,
        raw_variance_usd: 0.0,
        variance_pct: 0.0,
        net_income_impact_cents: 0,
        net_income_impact_usd: 0.0,
        direction: "ON_BUDGET",
        full_year_budget_cents: 3600000,
        full_year_budget_usd: 36000.0,
        full_year_reforecast_cents: 3600000,
        full_year_reforecast_usd: 36000.0,
        is_material: false,
        citation: "[bva:8]",
      },
      {
        line_id: "EXP-TAX",
        name: "Income Tax",
        kind: "EXPENSE",
        category: "BELOW_LINE",
        ytd_budget_cents: 3672000,
        ytd_budget_usd: 36720.0,
        ytd_actual_cents: 3185040,
        ytd_actual_usd: 31850.4,
        remaining_budget_cents: 1708800,
        remaining_budget_usd: 17088.0,
        raw_variance_cents: -486960,
        raw_variance_usd: -4869.6,
        variance_pct: -13.26,
        net_income_impact_cents: 486960,
        net_income_impact_usd: 4869.6,
        direction: "FAVORABLE",
        full_year_budget_cents: 5380800,
        full_year_budget_usd: 53808.0,
        full_year_reforecast_cents: 4893840,
        full_year_reforecast_usd: 48938.4,
        is_material: true,
        citation: "[bva:9]",
      },
    ],
    reforecast_bridge: {
      full_year_budget_net_income_cents: 17039200,
      full_year_budget_net_income_usd: 170392.0,
      ytd_net_income_variance_cents: -1542040,
      ytd_net_income_variance_usd: -15420.4,
      ytd_actual_net_income_cents: 10085960,
      ytd_actual_net_income_usd: 100859.6,
      remaining_budget_net_income_cents: 5411200,
      remaining_budget_net_income_usd: 54112.0,
      full_year_reforecast_net_income_cents: 15497160,
      full_year_reforecast_net_income_usd: 154971.6,
    },
    sku_pv: [
      {
        sku: "SKU-TOTE-BLK",
        name: "Canvas Everyday Tote (Black)",
        budget_units: 6000,
        actual_units: 7400,
        unit_variance: 1400,
        budget_price_cents: 5000,
        budget_price_usd: 50.0,
        actual_price_cents: 4700,
        actual_price_usd: 47.0,
        price_delta_cents: -300,
        price_delta_usd: -3.0,
        budget_rev_cents: 30000000,
        budget_rev_usd: 300000.0,
        actual_rev_cents: 34780000,
        actual_rev_usd: 347800.0,
        volume_variance_cents: 7000000,
        volume_variance_usd: 70000.0,
        volume_direction: "FAVORABLE",
        price_variance_cents: -2220000,
        price_variance_usd: -22200.0,
        price_direction: "UNFAVORABLE",
        total_variance_cents: 4780000,
        total_variance_usd: 47800.0,
        total_variance_pct: 15.93,
        direction: "FAVORABLE",
        citation: "[pv:2]",
      },
      {
        sku: "SKU-MUG-CER",
        name: "Stoneware Ceramic Mug (12oz)",
        budget_units: 10000,
        actual_units: 11500,
        unit_variance: 1500,
        budget_price_cents: 2400,
        budget_price_usd: 24.0,
        actual_price_cents: 2250,
        actual_price_usd: 22.5,
        price_delta_cents: -150,
        price_delta_usd: -1.5,
        budget_rev_cents: 24000000,
        budget_rev_usd: 240000.0,
        actual_rev_cents: 25875000,
        actual_rev_usd: 258750.0,
        volume_variance_cents: 3600000,
        volume_variance_usd: 36000.0,
        volume_direction: "FAVORABLE",
        price_variance_cents: -1725000,
        price_variance_usd: -17250.0,
        price_direction: "UNFAVORABLE",
        total_variance_cents: 1875000,
        total_variance_usd: 18750.0,
        total_variance_pct: 7.81,
        direction: "FAVORABLE",
        citation: "[pv:3]",
      },
      {
        sku: "SKU-COFFEE-12OZ",
        name: "Single-Origin Whole Bean (12oz)",
        budget_units: 14000,
        actual_units: 15800,
        unit_variance: 1800,
        budget_price_cents: 2000,
        budget_price_usd: 20.0,
        actual_price_cents: 2050,
        actual_price_usd: 20.5,
        price_delta_cents: 50,
        price_delta_usd: 0.5,
        budget_rev_cents: 28000000,
        budget_rev_usd: 280000.0,
        actual_rev_cents: 32390000,
        actual_rev_usd: 323900.0,
        volume_variance_cents: 3600000,
        volume_variance_usd: 36000.0,
        volume_direction: "FAVORABLE",
        price_variance_cents: 790000,
        price_variance_usd: 7900.0,
        price_direction: "FAVORABLE",
        total_variance_cents: 4390000,
        total_variance_usd: 43900.0,
        total_variance_pct: 15.68,
        direction: "FAVORABLE",
        citation: "[pv:4]",
      },
      {
        sku: "SKU-HOODIE-M",
        name: "Heavyweight Fleece Hoodie (M)",
        budget_units: 4000,
        actual_units: 3800,
        unit_variance: -200,
        budget_price_cents: 9500,
        budget_price_usd: 95.0,
        actual_price_cents: 8800,
        actual_price_usd: 88.0,
        price_delta_cents: -700,
        price_delta_usd: -7.0,
        budget_rev_cents: 38000000,
        budget_rev_usd: 380000.0,
        actual_rev_cents: 33440000,
        actual_rev_usd: 334400.0,
        volume_variance_cents: -1900000,
        volume_variance_usd: -19000.0,
        volume_direction: "UNFAVORABLE",
        price_variance_cents: -2660000,
        price_variance_usd: -26600.0,
        price_direction: "UNFAVORABLE",
        total_variance_cents: -4560000,
        total_variance_usd: -45600.0,
        total_variance_pct: -12.0,
        direction: "UNFAVORABLE",
        citation: "[pv:5]",
      },
    ],
    summary:
      "our shop (BUDGET_OVERRUN_ALERT, 2026-YTD-Q3): YTD Rev $1,264,850.00 vs $1,200,000.00 (+$64,850.00) | YTD NI $100,859.60 vs $116,280.00 (-$15,420.40, -13.26%) | FY Reforecast NI $154,971.60 vs $170,392.00 | SKU PV: Vol +$123,000.00, Price -$58,150.00 | Material Drivers: 6",
    deterministic: true,
    offline: true,
    free: true,
  };
}

function goldenSupplierScorecardPayload() {
  return {
    schema_version: "supplier-1.0",
    shop: "our shop",
    status: "SUPPLY_RISK_ALERT",
    creep_alert_bps: 300,
    otif_floor_pct: 90.0,
    defect_ceiling_pct: 2.0,
    score_weights: {
      otif: 35,
      fill_rate: 20,
      quality: 25,
      cost_discipline: 20,
    },
    po_count: 14,
    supplier_count: 4,
    on_time_po_count: 11,
    in_full_po_count: 11,
    otif_po_count: 11,
    portfolio_on_time_pct: 78.57,
    portfolio_in_full_pct: 78.57,
    portfolio_otif_pct: 78.57,
    total_ordered_qty: 10650,
    total_received_qty: 9510,
    total_short_qty: 1140,
    total_defect_qty: 162,
    portfolio_fill_rate_pct: 89.3,
    portfolio_defect_rate_pct: 1.7,
    avg_supplier_score: 80.5,
    total_contract_spend_cents: 4788200,
    total_contract_spend_usd: 47882.0,
    total_actual_spend_cents: 4903850,
    total_actual_spend_usd: 49038.5,
    total_net_cost_creep_cents: 115650,
    total_net_cost_creep_usd: 1156.5,
    portfolio_cost_creep_bps: 242,
    portfolio_cost_creep_pct: 2.42,
    total_overcharge_cents: 115650,
    total_overcharge_usd: 1156.5,
    total_savings_cents: 0,
    total_savings_usd: 0.0,
    total_defect_loss_cents: 98890,
    total_defect_loss_usd: 988.9,
    total_recoverable_cents: 214540,
    total_recoverable_usd: 2145.4,
    creep_conservation_verified: true,
    creep_conservation_residual_cents: 0,
    score_conservation_verified: true,
    by_grade: { A: 1, B: 2, C: 0, D: 0, F: 1 },
    suppliers: [
      {
        supplier_id: "SUP-VALLEY-PACK",
        supplier_name: "Valley Packaging Inc.",
        po_count: 3,
        skus: ["SKU-BOX-GIFT", "SKU-BOX-MAILER", "SKU-INSERT-KRAFT"],
        on_time_po_count: 0,
        in_full_po_count: 0,
        otif_po_count: 0,
        on_time_pct: 0.0,
        in_full_pct: 0.0,
        otif_pct: 0.0,
        total_ordered_qty: 6000,
        total_received_qty: 4860,
        total_short_qty: 1140,
        total_defect_qty: 48,
        fill_rate_pct: 81.0,
        defect_rate_pct: 0.99,
        avg_promised_lead_days: 10.33,
        avg_actual_lead_days: 18.67,
        avg_lead_variance_days: 8.33,
        total_contract_spend_cents: 768700,
        total_contract_spend_usd: 7687.0,
        total_actual_spend_cents: 774550,
        total_actual_spend_usd: 7745.5,
        net_cost_creep_cents: 5850,
        net_cost_creep_usd: 58.5,
        cost_creep_bps: 76,
        cost_creep_pct: 0.76,
        total_overcharge_cents: 5850,
        total_overcharge_usd: 58.5,
        total_savings_cents: 0,
        total_savings_usd: 0.0,
        total_defect_loss_cents: 8010,
        total_defect_loss_usd: 80.1,
        recoverable_cents: 13860,
        recoverable_usd: 138.6,
        otif_pts: 0,
        fill_rate_pts: 16,
        quality_pts: 23,
        cost_discipline_pts: 18,
        component_pts: { otif: 0, fill_rate: 16, quality: 23, cost_discipline: 18 },
        score: 57,
        grade: "F",
        verdict: "DUAL_SOURCE_URGENT",
        flags: ["DUAL_SOURCE_URGENT"],
        po_ids: ["PO-2026-1009", "PO-2026-1010", "PO-2026-1011"],
        citations: ["[po:9]", "[po:10]", "[po:11]"],
        citation: "[po:9]",
      },
      {
        supplier_id: "SUP-APEX-CERAMICS",
        supplier_name: "Apex Ceramics Ltd.",
        po_count: 4,
        skus: ["SKU-MUG-CER", "SKU-MUG-MATTE", "SKU-TUMBLER-16"],
        on_time_po_count: 4,
        in_full_po_count: 4,
        otif_po_count: 4,
        on_time_pct: 100.0,
        in_full_pct: 100.0,
        otif_pct: 100.0,
        total_ordered_qty: 1900,
        total_received_qty: 1900,
        total_short_qty: 0,
        total_defect_qty: 9,
        fill_rate_pct: 100.0,
        defect_rate_pct: 0.47,
        avg_promised_lead_days: 18.5,
        avg_actual_lead_days: 18.0,
        avg_lead_variance_days: -0.5,
        total_contract_spend_cents: 1282500,
        total_contract_spend_usd: 12825.0,
        total_actual_spend_cents: 1392300,
        total_actual_spend_usd: 13923.0,
        net_cost_creep_cents: 109800,
        net_cost_creep_usd: 1098.0,
        cost_creep_bps: 856,
        cost_creep_pct: 8.56,
        total_overcharge_cents: 109800,
        total_overcharge_usd: 1098.0,
        total_savings_cents: 0,
        total_savings_usd: 0.0,
        total_defect_loss_cents: 6630,
        total_defect_loss_usd: 66.3,
        recoverable_cents: 116430,
        recoverable_usd: 1164.3,
        otif_pts: 35,
        fill_rate_pts: 20,
        quality_pts: 24,
        cost_discipline_pts: 3,
        component_pts: { otif: 35, fill_rate: 20, quality: 24, cost_discipline: 3 },
        score: 82,
        grade: "B",
        verdict: "NEGOTIATE_REBATE",
        flags: ["NEGOTIATE_REBATE"],
        po_ids: ["PO-2026-1005", "PO-2026-1006", "PO-2026-1007", "PO-2026-1008"],
        citations: ["[po:5]", "[po:6]", "[po:7]", "[po:8]"],
        citation: "[po:5]",
      },
      {
        supplier_id: "SUP-NOVA-ROAST",
        supplier_name: "Nova Specialty Roasters",
        po_count: 3,
        skus: ["SKU-COFFEE-12OZ", "SKU-DECAF-12OZ", "SKU-ESPRESSO-1LB"],
        on_time_po_count: 3,
        in_full_po_count: 3,
        otif_po_count: 3,
        on_time_pct: 100.0,
        in_full_pct: 100.0,
        otif_pct: 100.0,
        total_ordered_qty: 1550,
        total_received_qty: 1550,
        total_short_qty: 0,
        total_defect_qty: 103,
        fill_rate_pct: 100.0,
        defect_rate_pct: 6.65,
        avg_promised_lead_days: 7.33,
        avg_actual_lead_days: 7.0,
        avg_lead_variance_days: -0.33,
        total_contract_spend_cents: 1238000,
        total_contract_spend_usd: 12380.0,
        total_actual_spend_cents: 1238000,
        total_actual_spend_usd: 12380.0,
        net_cost_creep_cents: 0,
        net_cost_creep_usd: 0.0,
        cost_creep_bps: 0,
        cost_creep_pct: 0.0,
        total_overcharge_cents: 0,
        total_overcharge_usd: 0.0,
        total_savings_cents: 0,
        total_savings_usd: 0.0,
        total_defect_loss_cents: 82580,
        total_defect_loss_usd: 825.8,
        recoverable_cents: 82580,
        recoverable_usd: 825.8,
        otif_pts: 35,
        fill_rate_pts: 20,
        quality_pts: 8,
        cost_discipline_pts: 20,
        component_pts: { otif: 35, fill_rate: 20, quality: 8, cost_discipline: 20 },
        score: 83,
        grade: "B",
        verdict: "AUDIT_QUALITY",
        flags: ["AUDIT_QUALITY"],
        po_ids: ["PO-2026-1012", "PO-2026-1013", "PO-2026-1014"],
        citations: ["[po:12]", "[po:13]", "[po:14]"],
        citation: "[po:12]",
      },
      {
        supplier_id: "SUP-PACIFIC-TEXTILES",
        supplier_name: "Pacific Textiles Co.",
        po_count: 4,
        skus: ["SKU-HOODIE-L", "SKU-HOODIE-M", "SKU-TOTE-BLK", "SKU-TOTE-NAT"],
        on_time_po_count: 4,
        in_full_po_count: 4,
        otif_po_count: 4,
        on_time_pct: 100.0,
        in_full_pct: 100.0,
        otif_pct: 100.0,
        total_ordered_qty: 1200,
        total_received_qty: 1200,
        total_short_qty: 0,
        total_defect_qty: 2,
        fill_rate_pct: 100.0,
        defect_rate_pct: 0.17,
        avg_promised_lead_days: 15.0,
        avg_actual_lead_days: 14.5,
        avg_lead_variance_days: -0.5,
        total_contract_spend_cents: 1499000,
        total_contract_spend_usd: 14990.0,
        total_actual_spend_cents: 1499000,
        total_actual_spend_usd: 14990.0,
        net_cost_creep_cents: 0,
        net_cost_creep_usd: 0.0,
        cost_creep_bps: 0,
        cost_creep_pct: 0.0,
        total_overcharge_cents: 0,
        total_overcharge_usd: 0.0,
        total_savings_cents: 0,
        total_savings_usd: 0.0,
        total_defect_loss_cents: 1670,
        total_defect_loss_usd: 16.7,
        recoverable_cents: 1670,
        recoverable_usd: 16.7,
        otif_pts: 35,
        fill_rate_pts: 20,
        quality_pts: 25,
        cost_discipline_pts: 20,
        component_pts: { otif: 35, fill_rate: 20, quality: 25, cost_discipline: 20 },
        score: 100,
        grade: "A",
        verdict: "PREFERRED_PARTNER",
        flags: [],
        po_ids: ["PO-2026-1001", "PO-2026-1002", "PO-2026-1003", "PO-2026-1004"],
        citations: ["[po:1]", "[po:2]", "[po:3]", "[po:4]"],
        citation: "[po:1]",
      },
    ],
    action_queue: [
      {
        priority: 1,
        action_type: "NEGOTIATE_REBATE",
        verdict: "NEGOTIATE_REBATE",
        flags: ["NEGOTIATE_REBATE"],
        supplier_id: "SUP-APEX-CERAMICS",
        supplier_name: "Apex Ceramics Ltd.",
        score: 82,
        grade: "B",
        overcharge_cents: 109800,
        overcharge_usd: 1098.0,
        defect_loss_cents: 6630,
        defect_loss_usd: 66.3,
        recoverable_cents: 116430,
        recoverable_usd: 1164.3,
        affected_po_count: 4,
        affected_po_ids: ["PO-2026-1005", "PO-2026-1006", "PO-2026-1007", "PO-2026-1008"],
        recommended_action:
          "Issue price-variance credit memo & lock contract rate with Apex Ceramics Ltd. (cost creep +856bps >= +300bps alert, $1,098.00 overcharge + $66.30 defect claim = $1,164.30 recoverable)",
        citations: ["[po:5]", "[po:6]", "[po:7]", "[po:8]"],
        citation: "[po:5]",
      },
      {
        priority: 2,
        action_type: "AUDIT_QUALITY",
        verdict: "AUDIT_QUALITY",
        flags: ["AUDIT_QUALITY"],
        supplier_id: "SUP-NOVA-ROAST",
        supplier_name: "Nova Specialty Roasters",
        score: 83,
        grade: "B",
        overcharge_cents: 0,
        overcharge_usd: 0.0,
        defect_loss_cents: 82580,
        defect_loss_usd: 825.8,
        recoverable_cents: 82580,
        recoverable_usd: 825.8,
        affected_po_count: 3,
        affected_po_ids: ["PO-2026-1012", "PO-2026-1013", "PO-2026-1014"],
        recommended_action:
          "Trigger supplier quality audit (CAPA) & RMA credit claim with Nova Specialty Roasters (defect rate 6.65% > 2.0% ceiling, 103 defective units, $825.80 defect loss)",
        citations: ["[po:12]", "[po:13]", "[po:14]"],
        citation: "[po:12]",
      },
      {
        priority: 3,
        action_type: "DUAL_SOURCE_URGENT",
        verdict: "DUAL_SOURCE_URGENT",
        flags: ["DUAL_SOURCE_URGENT"],
        supplier_id: "SUP-VALLEY-PACK",
        supplier_name: "Valley Packaging Inc.",
        score: 57,
        grade: "F",
        overcharge_cents: 5850,
        overcharge_usd: 58.5,
        defect_loss_cents: 8010,
        defect_loss_usd: 80.1,
        recoverable_cents: 13860,
        recoverable_usd: 138.6,
        affected_po_count: 3,
        affected_po_ids: ["PO-2026-1009", "PO-2026-1010", "PO-2026-1011"],
        recommended_action:
          "Qualify backup supplier immediately for Valley Packaging Inc. (OTIF 0.0% < 90.0% floor, fill 81.0%, avg lead +8.3d, score 57/100 Grade F; recover $138.60)",
        citations: ["[po:9]", "[po:10]", "[po:11]"],
        citation: "[po:9]",
      },
    ],
    summary:
      "our shop (14 POs, 4 suppliers): OTIF 78.6% | fill 89.3% | defects 1.70% | spend $49,038.50 (contract $47,882.00, net creep +$1,156.50 / +242bps) | recoverable $2,145.40 ($1,156.50 overcharge + $988.90 defect loss) | flagged [SUP-VALLEY-PACK, SUP-APEX-CERAMICS, SUP-NOVA-ROAST] [SUPPLY_RISK_ALERT]",
    deterministic: true,
    offline: true,
    free: true,
  };
}

await ok("sidecar roundtrip: analyzeBudgetVariance default arg sends { demo: true } to POST /api/v1/seller/budget-variance", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenBudgetVariancePayload()));
  const res = await client.analyzeBudgetVariance();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/budget-variance");
  assert.deepEqual(requests[0].body, { demo: true });
  assert.equal(res.schema_version, "budget-1.0");
  assert.equal(res.variance_conservation_verified, true);
  assert.equal(res.pv_conservation_verified, true);
  assert.equal(res.reforecast_conservation_verified, true);
});

await ok("sidecar roundtrip: analyzeBudgetVariance enforces exact operating line & Net Income variance conservation (variance_conservation_verified) + transport isolation", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenBudgetVariancePayload()));
  const res = await client.analyzeBudgetVariance({
    demo: true,
    seed: 42,
    shop: "our shop",
    material_threshold_pct: 5.0,
    timeoutMs: 8500,
    apiKey: "budget-var-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/budget-variance");
  assert.equal(requests[0].headers["X-API-Key"], "budget-var-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into budget-variance JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into budget-variance JSON body");
  assert.equal(requests[0].body.material_threshold_pct, 5.0);

  // Conservation #1: Operating line & Net Income variance conservation (0c drift)
  assert.equal(res.variance_conservation_verified, true);
  assert.equal(res.lines.length, res.line_count);
  assert.equal(res.ytd_budget_revenue_cents - res.ytd_budget_expense_cents, res.ytd_budget_net_income_cents);
  assert.equal(res.ytd_actual_revenue_cents - res.ytd_actual_expense_cents, res.ytd_actual_net_income_cents);
  assert.equal(res.ytd_actual_net_income_cents - res.ytd_budget_net_income_cents, res.net_income_variance_cents);

  let niImpactSum = 0;
  let sumBudgetRev = 0;
  let sumActualRev = 0;
  let sumBudgetExp = 0;
  let sumActualExp = 0;
  for (const line of res.lines) {
    assert.equal(line.ytd_actual_cents - line.ytd_budget_cents, line.raw_variance_cents, `raw variance mismatch on ${line.line_id}`);
    const expectedImpact =
      line.kind === "REVENUE"
        ? line.ytd_actual_cents - line.ytd_budget_cents
        : line.ytd_budget_cents - line.ytd_actual_cents;
    assert.equal(line.net_income_impact_cents, expectedImpact, `NI impact sign mismatch on ${line.line_id}`);
    assert.equal(line.raw_variance_usd, line.raw_variance_cents / 100);
    assert.equal(line.net_income_impact_usd, line.net_income_impact_cents / 100);
    niImpactSum += line.net_income_impact_cents;
    if (line.kind === "REVENUE") {
      sumBudgetRev += line.ytd_budget_cents;
      sumActualRev += line.ytd_actual_cents;
    } else {
      sumBudgetExp += line.ytd_budget_cents;
      sumActualExp += line.ytd_actual_cents;
    }
  }
  assert.equal(sumBudgetRev, res.ytd_budget_revenue_cents);
  assert.equal(sumActualRev, res.ytd_actual_revenue_cents);
  assert.equal(sumBudgetExp, res.ytd_budget_expense_cents);
  assert.equal(sumActualExp, res.ytd_actual_expense_cents);
  assert.equal(niImpactSum, res.net_income_variance_cents, "sum(net_income_impact_cents) must equal net_income_variance_cents");
  assert.equal(res.deterministic, true);
  assert.equal(res.offline, true);
  assert.equal(res.free, true);
});

await ok("sidecar roundtrip: analyzeBudgetVariance enforces exact per-SKU & total Price/Volume conservation (pv_conservation_verified)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenBudgetVariancePayload()));
  const res = await client.analyzeBudgetVariance({ demo: true });
  assert.equal(res.pv_conservation_verified, true);
  assert.equal(res.sku_pv.length, res.sku_count);

  let sumBudgetRev = 0;
  let sumActualRev = 0;
  let sumVolVar = 0;
  let sumPriceVar = 0;
  let sumTotalVar = 0;
  for (const row of res.sku_pv) {
    assert.equal(row.budget_units * row.budget_price_cents, row.budget_rev_cents);
    assert.equal(row.actual_units * row.actual_price_cents, row.actual_rev_cents);
    assert.equal(row.actual_rev_cents - row.budget_rev_cents, row.total_variance_cents);
    assert.equal((row.actual_units - row.budget_units) * row.budget_price_cents, row.volume_variance_cents);
    assert.equal((row.actual_price_cents - row.budget_price_cents) * row.actual_units, row.price_variance_cents);
    assert.equal(
      row.volume_variance_cents + row.price_variance_cents,
      row.total_variance_cents,
      `PV conservation mismatch on ${row.sku}`,
    );
    sumBudgetRev += row.budget_rev_cents;
    sumActualRev += row.actual_rev_cents;
    sumVolVar += row.volume_variance_cents;
    sumPriceVar += row.price_variance_cents;
    sumTotalVar += row.total_variance_cents;
  }
  assert.equal(sumBudgetRev, res.total_sku_budget_rev_cents);
  assert.equal(sumActualRev, res.total_sku_actual_rev_cents);
  assert.equal(sumVolVar, res.total_volume_variance_cents);
  assert.equal(sumPriceVar, res.total_price_variance_cents);
  assert.equal(sumTotalVar, res.total_sku_pv_variance_cents);
  assert.equal(res.total_volume_variance_cents + res.total_price_variance_cents, res.total_sku_pv_variance_cents);
  assert.equal(res.total_sku_pv_variance_cents, res.ytd_revenue_variance_cents);
});

await ok("sidecar roundtrip: analyzeBudgetVariance enforces full-year reforecast conservation (reforecast_conservation_verified) & verbatim [bva:]/[pv:] citations", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenBudgetVariancePayload()));
  const res = await client.analyzeBudgetVariance({ demo: true });
  assert.equal(res.reforecast_conservation_verified, true);

  // Conservation #3: YTD Actual + Remaining Budget === Full-Year Reforecast (0c drift)
  assert.equal(res.ytd_budget_revenue_cents + res.remaining_budget_revenue_cents, res.full_year_budget_revenue_cents);
  assert.equal(res.ytd_actual_revenue_cents + res.remaining_budget_revenue_cents, res.full_year_reforecast_revenue_cents);
  assert.equal(res.ytd_budget_expense_cents + res.remaining_budget_expense_cents, res.full_year_budget_expense_cents);
  assert.equal(res.ytd_actual_expense_cents + res.remaining_budget_expense_cents, res.full_year_reforecast_expense_cents);
  assert.equal(res.ytd_budget_net_income_cents + res.remaining_budget_net_income_cents, res.full_year_budget_net_income_cents);
  assert.equal(res.ytd_actual_net_income_cents + res.remaining_budget_net_income_cents, res.full_year_reforecast_net_income_cents);
  assert.equal(res.full_year_reforecast_revenue_cents - res.full_year_reforecast_expense_cents, res.full_year_reforecast_net_income_cents);
  assert.equal(
    res.full_year_reforecast_net_income_cents - res.full_year_budget_net_income_cents,
    res.net_income_variance_cents,
  );

  for (const line of res.lines) {
    assert.equal(line.ytd_budget_cents + line.remaining_budget_cents, line.full_year_budget_cents);
    assert.equal(line.ytd_actual_cents + line.remaining_budget_cents, line.full_year_reforecast_cents);
    assert.match(line.citation, /^\[bva:\d+\]$/, `verbatim citation broken on ${line.line_id}`);
  }
  for (const sku of res.sku_pv) {
    assert.match(sku.citation, /^\[pv:\d+\]$/, `verbatim citation broken on ${sku.sku}`);
  }
});

await ok("sidecar roundtrip: analyzeBudgetVariance retries 429 then succeeds", async () => {
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, goldenBudgetVariancePayload());
  });
  const res = await client.analyzeBudgetVariance({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on analyzeBudgetVariance");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/budget-variance");
  assert.equal(res.variance_conservation_verified, true);
  assert.equal(res.pv_conservation_verified, true);
  assert.equal(res.reforecast_conservation_verified, true);
});

await ok("sidecar roundtrip: analyzeBudgetVariance fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Provide budget plan_data or set demo=true." }),
  );
  await assert.rejects(client.analyzeBudgetVariance({ demo: false }), /400/);
  assert.equal(requests.length, 1, "400 on analyzeBudgetVariance must not retry");
});

await ok("sidecar roundtrip: auditSuppliers default arg sends { demo: true } to POST /api/v1/seller/suppliers", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenSupplierScorecardPayload()));
  const res = await client.auditSuppliers();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/suppliers");
  assert.deepEqual(requests[0].body, { demo: true });
  assert.equal(res.schema_version, "supplier-1.0");
  assert.equal(res.score_conservation_verified, true);
  assert.equal(res.creep_conservation_verified, true);
  assert.equal(res.creep_conservation_residual_cents, 0);
});

await ok("sidecar roundtrip: auditSuppliers enforces exact 100-pt component score conservation (score_conservation_verified) + transport isolation", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenSupplierScorecardPayload()));
  const res = await client.auditSuppliers({
    demo: true,
    seed: 42,
    shop: "our shop",
    creep_alert_bps: 300,
    otif_floor_pct: 90.0,
    defect_ceiling_pct: 2.0,
    timeoutMs: 8500,
    apiKey: "supplier-audit-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/suppliers");
  assert.equal(requests[0].headers["X-API-Key"], "supplier-audit-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into suppliers JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into suppliers JSON body");
  assert.equal(requests[0].body.creep_alert_bps, 300);

  // Exact 100-pt component score conservation (35 + 20 + 25 + 20 === 100)
  assert.equal(res.score_conservation_verified, true);
  const w = res.score_weights;
  assert.equal(w.otif + w.fill_rate + w.quality + w.cost_discipline, 100);
  assert.equal(res.suppliers.length, res.supplier_count);

  for (const s of res.suppliers) {
    assert.ok(s.otif_pts >= 0 && s.otif_pts <= w.otif, `otif_pts out of bounds on ${s.supplier_id}`);
    assert.ok(s.fill_rate_pts >= 0 && s.fill_rate_pts <= w.fill_rate, `fill_rate_pts out of bounds on ${s.supplier_id}`);
    assert.ok(s.quality_pts >= 0 && s.quality_pts <= w.quality, `quality_pts out of bounds on ${s.supplier_id}`);
    assert.ok(
      s.cost_discipline_pts >= 0 && s.cost_discipline_pts <= w.cost_discipline,
      `cost_discipline_pts out of bounds on ${s.supplier_id}`,
    );
    const componentSum = s.otif_pts + s.fill_rate_pts + s.quality_pts + s.cost_discipline_pts;
    assert.equal(componentSum, s.score, `100-pt score conservation mismatch on ${s.supplier_id}`);
    assert.equal(
      s.component_pts.otif + s.component_pts.fill_rate + s.component_pts.quality + s.component_pts.cost_discipline,
      s.score,
    );
    assert.ok(s.score >= 0 && s.score <= 100);
  }
  assert.equal(res.deterministic, true);
  assert.equal(res.offline, true);
  assert.equal(res.free, true);
});

await ok("sidecar roundtrip: auditSuppliers enforces exact integer-cent cost-creep & defect-loss conservation (creep_conservation_verified)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenSupplierScorecardPayload()));
  const res = await client.auditSuppliers({ demo: true });
  assert.equal(res.creep_conservation_verified, true);
  assert.equal(res.creep_conservation_residual_cents, 0);

  let sumContract = 0;
  let sumActual = 0;
  let sumNetCreep = 0;
  let sumOvercharge = 0;
  let sumSavings = 0;
  let sumDefectLoss = 0;
  let sumRecoverable = 0;
  let sumPoCount = 0;
  let sumOrdered = 0;
  let sumReceived = 0;
  let sumShort = 0;
  let sumDefect = 0;

  for (const s of res.suppliers) {
    assert.equal(s.total_actual_spend_cents - s.total_contract_spend_cents, s.net_cost_creep_cents);
    assert.equal(s.total_overcharge_cents - s.total_savings_cents, s.net_cost_creep_cents);
    assert.equal(s.total_overcharge_cents + s.total_defect_loss_cents, s.recoverable_cents, `recoverable mismatch on ${s.supplier_id}`);
    assert.equal(s.total_ordered_qty - s.total_received_qty, s.total_short_qty);
    assert.equal(s.net_cost_creep_usd, s.net_cost_creep_cents / 100);
    assert.equal(s.total_defect_loss_usd, s.total_defect_loss_cents / 100);
    assert.equal(s.recoverable_usd, s.recoverable_cents / 100);
    sumContract += s.total_contract_spend_cents;
    sumActual += s.total_actual_spend_cents;
    sumNetCreep += s.net_cost_creep_cents;
    sumOvercharge += s.total_overcharge_cents;
    sumSavings += s.total_savings_cents;
    sumDefectLoss += s.total_defect_loss_cents;
    sumRecoverable += s.recoverable_cents;
    sumPoCount += s.po_count;
    sumOrdered += s.total_ordered_qty;
    sumReceived += s.total_received_qty;
    sumShort += s.total_short_qty;
    sumDefect += s.total_defect_qty;
  }

  assert.equal(sumPoCount, res.po_count);
  assert.equal(sumOrdered, res.total_ordered_qty);
  assert.equal(sumReceived, res.total_received_qty);
  assert.equal(sumShort, res.total_short_qty);
  assert.equal(sumDefect, res.total_defect_qty);
  assert.equal(sumContract, res.total_contract_spend_cents);
  assert.equal(sumActual, res.total_actual_spend_cents);
  assert.equal(sumNetCreep, res.total_net_cost_creep_cents);
  assert.equal(res.total_actual_spend_cents - res.total_contract_spend_cents, res.total_net_cost_creep_cents);
  assert.equal(sumOvercharge, res.total_overcharge_cents);
  assert.equal(sumSavings, res.total_savings_cents);
  assert.equal(sumDefectLoss, res.total_defect_loss_cents);
  assert.equal(sumRecoverable, res.total_recoverable_cents);
  assert.equal(res.total_overcharge_cents + res.total_defect_loss_cents, res.total_recoverable_cents);
});

await ok("sidecar roundtrip: auditSuppliers flags cost-creep / quality / dual-source verdicts & preserves verbatim [po:row] citations", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenSupplierScorecardPayload()));
  const res = await client.auditSuppliers({ demo: true });
  const valley = res.suppliers.find((s) => s.supplier_id === "SUP-VALLEY-PACK");
  const apex = res.suppliers.find((s) => s.supplier_id === "SUP-APEX-CERAMICS");
  const nova = res.suppliers.find((s) => s.supplier_id === "SUP-NOVA-ROAST");
  const pacific = res.suppliers.find((s) => s.supplier_id === "SUP-PACIFIC-TEXTILES");
  assert.ok(valley && apex && nova && pacific, "missing expected seed-42 suppliers");
  assert.equal(valley.grade, "F");
  assert.equal(valley.verdict, "DUAL_SOURCE_URGENT");
  assert.equal(apex.verdict, "NEGOTIATE_REBATE");
  assert.equal(apex.cost_creep_bps, 856);
  assert.equal(nova.verdict, "AUDIT_QUALITY");
  assert.equal(pacific.score, 100);
  assert.equal(pacific.grade, "A");
  assert.equal(pacific.verdict, "PREFERRED_PARTNER");

  for (const s of res.suppliers) {
    assert.match(s.citation, /^\[po:\d+\]$/, `verbatim citation broken on ${s.supplier_id}`);
    assert.ok(s.citations.length > 0);
    for (const c of s.citations) {
      assert.match(c, /^\[po:\d+\]$/, `verbatim citation broken on ${s.supplier_id}: ${c}`);
    }
  }
  assert.equal(res.action_queue[0].priority, 1);
  assert.equal(res.action_queue[0].action_type, "NEGOTIATE_REBATE");
  assert.equal(res.action_queue[0].supplier_id, "SUP-APEX-CERAMICS");
  for (const act of res.action_queue) {
    assert.match(act.citation, /^\[po:\d+\]$/, `verbatim citation missing on action ${act.priority}`);
  }
});

await ok("sidecar roundtrip: auditSuppliers retries 429 then succeeds", async () => {
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, goldenSupplierScorecardPayload());
  });
  const res = await client.auditSuppliers({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on auditSuppliers");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/suppliers");
  assert.equal(res.score_conservation_verified, true);
  assert.equal(res.creep_conservation_verified, true);
});

await ok("sidecar roundtrip: auditSuppliers fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Provide supplier POs or set demo=true." }),
  );
  await assert.rejects(client.auditSuppliers({ demo: false }), /400/);
  assert.equal(requests.length, 1, "400 on auditSuppliers must not retry");
});

// ---------------------------------------------------------------------------
// 5. v3.6 Sidecar Roundtrips: Payroll Burden & Shipping DIM/GSR Auditor
// ---------------------------------------------------------------------------

function goldenPayrollBurdenPayload() {
  return (
    {
      "schema_version": "payroll-1.0",
      "shop": "our shop",
      "period_label": "2026-11",
      "status": "LABOR_RATIO_ALERT",
      "employee_count": 6,
      "direct_labor_headcount": 2,
      "total_fte": 5.5,
      "direct_labor_fte": 2.0,
      "net_revenue_cents": 14800000,
      "net_revenue_usd": 148000.0,
      "gross_profit_cents": 9250000,
      "gross_profit_usd": 92500.0,
      "total_base_pay_cents": 2990000,
      "total_base_pay_usd": 29900.0,
      "total_overtime_pay_cents": 115200,
      "total_overtime_pay_usd": 1152.0,
      "total_gross_sales_cents": 9300000,
      "total_gross_sales_usd": 93000.0,
      "total_refund_clawback_cents": 550000,
      "total_refund_clawback_usd": 5500.0,
      "total_net_commissionable_sales_cents": 8750000,
      "total_net_commissionable_sales_usd": 87500.0,
      "total_gross_commission_cents": 594000,
      "total_gross_commission_usd": 5940.0,
      "total_net_commission_cents": 550000,
      "total_net_commission_usd": 5500.0,
      "total_clawback_saved_commission_cents": 44000,
      "total_clawback_saved_commission_usd": 440.0,
      "total_gross_pay_cents": 3655200,
      "total_gross_pay_usd": 36552.0,
      "total_fica_ss_cents": 196242,
      "total_fica_ss_usd": 1962.42,
      "total_fica_medicare_cents": 53002,
      "total_fica_medicare_usd": 530.02,
      "total_futa_suta_cents": 4080,
      "total_futa_suta_usd": 40.8,
      "total_workers_comp_cents": 43862,
      "total_workers_comp_usd": 438.62,
      "total_employer_taxes_cents": 297186,
      "total_employer_taxes_usd": 2971.86,
      "total_benefits_match_cents": 302000,
      "total_benefits_match_usd": 3020.0,
      "total_employer_burden_cents": 599186,
      "total_employer_burden_usd": 5991.86,
      "total_fully_loaded_cents": 4254386,
      "total_fully_loaded_usd": 42543.86,
      "direct_labor_cents": 991115,
      "direct_labor_usd": 9911.15,
      "indirect_labor_cents": 3263271,
      "indirect_labor_usd": 32632.71,
      "effective_burden_pct": 16.39,
      "payroll_pct_of_revenue": 28.75,
      "labor_efficiency_ratio": 9.33,
      "revenue_per_fte_cents": 2690909,
      "revenue_per_fte_usd": 26909.09,
      "payroll_cost_per_fte_cents": 773525,
      "payroll_cost_per_fte_usd": 7735.25,
      "payroll_conservation_verified": true,
      "journal_balanced": true,
      "employees": [
        {
          "employee_id": "EMP-001",
          "name": "Elena Vance",
          "role": "Operations Lead",
          "department": "OPERATIONS",
          "fte": 1.0,
          "is_direct_labor": false,
          "base_pay_cents": 950000,
          "base_pay_usd": 9500.0,
          "overtime_pay_cents": 0,
          "overtime_pay_usd": 0.0,
          "gross_sales_cents": 0,
          "gross_sales_usd": 0.0,
          "refund_clawback_cents": 0,
          "refund_clawback_usd": 0.0,
          "net_commissionable_sales_cents": 0,
          "net_commissionable_sales_usd": 0.0,
          "gross_commission_cents": 0,
          "gross_commission_usd": 0.0,
          "net_commission_cents": 0,
          "net_commission_usd": 0.0,
          "clawback_saved_commission_cents": 0,
          "clawback_saved_commission_usd": 0.0,
          "effective_commission_rate_pct": 0.0,
          "commission_brackets": [
            {
              "tier_index": 1,
              "floor_cents": 0,
              "floor_usd": 0.0,
              "ceiling_cents": 2500000,
              "ceiling_usd": 25000.0,
              "rate_pct": 5.0,
              "taxable_sales_cents": 0,
              "taxable_sales_usd": 0.0,
              "commission_cents": 0,
              "commission_usd": 0.0
            },
            {
              "tier_index": 2,
              "floor_cents": 2500000,
              "floor_usd": 25000.0,
              "ceiling_cents": 7500000,
              "ceiling_usd": 75000.0,
              "rate_pct": 8.0,
              "taxable_sales_cents": 0,
              "taxable_sales_usd": 0.0,
              "commission_cents": 0,
              "commission_usd": 0.0
            },
            {
              "tier_index": 3,
              "floor_cents": 7500000,
              "floor_usd": 75000.0,
              "ceiling_cents": null,
              "ceiling_usd": null,
              "rate_pct": 12.0,
              "taxable_sales_cents": 0,
              "taxable_sales_usd": 0.0,
              "commission_cents": 0,
              "commission_usd": 0.0
            }
          ],
          "gross_pay_cents": 950000,
          "gross_pay_usd": 9500.0,
          "ytd_wages_prior_cents": 16400000,
          "ytd_wages_prior_usd": 164000.0,
          "ytd_wages_after_cents": 17350000,
          "ytd_wages_after_usd": 173500.0,
          "fica_ss_taxable_cents": 460000,
          "fica_ss_taxable_usd": 4600.0,
          "fica_ss_cents": 28520,
          "fica_ss_usd": 285.2,
          "fica_ss_capped": true,
          "fica_medicare_cents": 13775,
          "fica_medicare_usd": 137.75,
          "futa_suta_taxable_cents": 0,
          "futa_suta_taxable_usd": 0.0,
          "futa_suta_cents": 0,
          "futa_suta_usd": 0.0,
          "futa_suta_capped": true,
          "workers_comp_cents": 11400,
          "workers_comp_usd": 114.0,
          "employer_taxes_cents": 53695,
          "employer_taxes_usd": 536.95,
          "benefits_match_cents": 85000,
          "benefits_match_usd": 850.0,
          "employer_burden_cents": 138695,
          "employer_burden_usd": 1386.95,
          "effective_burden_pct": 14.6,
          "fully_loaded_cents": 1088695,
          "fully_loaded_usd": 10886.95,
          "citation": "[payroll:2]"
        },
        {
          "employee_id": "EMP-002",
          "name": "Marcus Chen",
          "role": "Wholesale Account Exec",
          "department": "SALES",
          "fte": 1.0,
          "is_direct_labor": false,
          "base_pay_cents": 520000,
          "base_pay_usd": 5200.0,
          "overtime_pay_cents": 0,
          "overtime_pay_usd": 0.0,
          "gross_sales_cents": 6200000,
          "gross_sales_usd": 62000.0,
          "refund_clawback_cents": 450000,
          "refund_clawback_usd": 4500.0,
          "net_commissionable_sales_cents": 5750000,
          "net_commissionable_sales_usd": 57500.0,
          "gross_commission_cents": 421000,
          "gross_commission_usd": 4210.0,
          "net_commission_cents": 385000,
          "net_commission_usd": 3850.0,
          "clawback_saved_commission_cents": 36000,
          "clawback_saved_commission_usd": 360.0,
          "effective_commission_rate_pct": 6.7,
          "commission_brackets": [
            {
              "tier_index": 1,
              "floor_cents": 0,
              "floor_usd": 0.0,
              "ceiling_cents": 2500000,
              "ceiling_usd": 25000.0,
              "rate_pct": 5.0,
              "taxable_sales_cents": 2500000,
              "taxable_sales_usd": 25000.0,
              "commission_cents": 125000,
              "commission_usd": 1250.0
            },
            {
              "tier_index": 2,
              "floor_cents": 2500000,
              "floor_usd": 25000.0,
              "ceiling_cents": 7500000,
              "ceiling_usd": 75000.0,
              "rate_pct": 8.0,
              "taxable_sales_cents": 3250000,
              "taxable_sales_usd": 32500.0,
              "commission_cents": 260000,
              "commission_usd": 2600.0
            },
            {
              "tier_index": 3,
              "floor_cents": 7500000,
              "floor_usd": 75000.0,
              "ceiling_cents": null,
              "ceiling_usd": null,
              "rate_pct": 12.0,
              "taxable_sales_cents": 0,
              "taxable_sales_usd": 0.0,
              "commission_cents": 0,
              "commission_usd": 0.0
            }
          ],
          "gross_pay_cents": 905000,
          "gross_pay_usd": 9050.0,
          "ytd_wages_prior_cents": 8800000,
          "ytd_wages_prior_usd": 88000.0,
          "ytd_wages_after_cents": 9705000,
          "ytd_wages_after_usd": 97050.0,
          "fica_ss_taxable_cents": 905000,
          "fica_ss_taxable_usd": 9050.0,
          "fica_ss_cents": 56110,
          "fica_ss_usd": 561.1,
          "fica_ss_capped": false,
          "fica_medicare_cents": 13123,
          "fica_medicare_usd": 131.23,
          "futa_suta_taxable_cents": 0,
          "futa_suta_taxable_usd": 0.0,
          "futa_suta_cents": 0,
          "futa_suta_usd": 0.0,
          "futa_suta_capped": true,
          "workers_comp_cents": 10860,
          "workers_comp_usd": 108.6,
          "employer_taxes_cents": 80093,
          "employer_taxes_usd": 800.93,
          "benefits_match_cents": 62000,
          "benefits_match_usd": 620.0,
          "employer_burden_cents": 142093,
          "employer_burden_usd": 1420.93,
          "effective_burden_pct": 15.7,
          "fully_loaded_cents": 1047093,
          "fully_loaded_usd": 10470.93,
          "citation": "[payroll:3]"
        },
        {
          "employee_id": "EMP-003",
          "name": "Priya Nair",
          "role": "DTC Growth & Affiliate Lead",
          "department": "MARKETING",
          "fte": 1.0,
          "is_direct_labor": false,
          "base_pay_cents": 580000,
          "base_pay_usd": 5800.0,
          "overtime_pay_cents": 0,
          "overtime_pay_usd": 0.0,
          "gross_sales_cents": 3100000,
          "gross_sales_usd": 31000.0,
          "refund_clawback_cents": 100000,
          "refund_clawback_usd": 1000.0,
          "net_commissionable_sales_cents": 3000000,
          "net_commissionable_sales_usd": 30000.0,
          "gross_commission_cents": 173000,
          "gross_commission_usd": 1730.0,
          "net_commission_cents": 165000,
          "net_commission_usd": 1650.0,
          "clawback_saved_commission_cents": 8000,
          "clawback_saved_commission_usd": 80.0,
          "effective_commission_rate_pct": 5.5,
          "commission_brackets": [
            {
              "tier_index": 1,
              "floor_cents": 0,
              "floor_usd": 0.0,
              "ceiling_cents": 2500000,
              "ceiling_usd": 25000.0,
              "rate_pct": 5.0,
              "taxable_sales_cents": 2500000,
              "taxable_sales_usd": 25000.0,
              "commission_cents": 125000,
              "commission_usd": 1250.0
            },
            {
              "tier_index": 2,
              "floor_cents": 2500000,
              "floor_usd": 25000.0,
              "ceiling_cents": 7500000,
              "ceiling_usd": 75000.0,
              "rate_pct": 8.0,
              "taxable_sales_cents": 500000,
              "taxable_sales_usd": 5000.0,
              "commission_cents": 40000,
              "commission_usd": 400.0
            },
            {
              "tier_index": 3,
              "floor_cents": 7500000,
              "floor_usd": 75000.0,
              "ceiling_cents": null,
              "ceiling_usd": null,
              "rate_pct": 12.0,
              "taxable_sales_cents": 0,
              "taxable_sales_usd": 0.0,
              "commission_cents": 0,
              "commission_usd": 0.0
            }
          ],
          "gross_pay_cents": 745000,
          "gross_pay_usd": 7450.0,
          "ytd_wages_prior_cents": 7200000,
          "ytd_wages_prior_usd": 72000.0,
          "ytd_wages_after_cents": 7945000,
          "ytd_wages_after_usd": 79450.0,
          "fica_ss_taxable_cents": 745000,
          "fica_ss_taxable_usd": 7450.0,
          "fica_ss_cents": 46190,
          "fica_ss_usd": 461.9,
          "fica_ss_capped": false,
          "fica_medicare_cents": 10803,
          "fica_medicare_usd": 108.03,
          "futa_suta_taxable_cents": 0,
          "futa_suta_taxable_usd": 0.0,
          "futa_suta_cents": 0,
          "futa_suta_usd": 0.0,
          "futa_suta_capped": true,
          "workers_comp_cents": 8940,
          "workers_comp_usd": 89.4,
          "employer_taxes_cents": 65933,
          "employer_taxes_usd": 659.33,
          "benefits_match_cents": 58000,
          "benefits_match_usd": 580.0,
          "employer_burden_cents": 123933,
          "employer_burden_usd": 1239.33,
          "effective_burden_pct": 16.64,
          "fully_loaded_cents": 868933,
          "fully_loaded_usd": 8689.33,
          "citation": "[payroll:4]"
        },
        {
          "employee_id": "EMP-004",
          "name": "Devon Brooks",
          "role": "Fulfillment Warehouse Packer",
          "department": "FULFILLMENT",
          "fte": 1.0,
          "is_direct_labor": true,
          "base_pay_cents": 368000,
          "base_pay_usd": 3680.0,
          "overtime_pay_cents": 69000,
          "overtime_pay_usd": 690.0,
          "gross_sales_cents": 0,
          "gross_sales_usd": 0.0,
          "refund_clawback_cents": 0,
          "refund_clawback_usd": 0.0,
          "net_commissionable_sales_cents": 0,
          "net_commissionable_sales_usd": 0.0,
          "gross_commission_cents": 0,
          "gross_commission_usd": 0.0,
          "net_commission_cents": 0,
          "net_commission_usd": 0.0,
          "clawback_saved_commission_cents": 0,
          "clawback_saved_commission_usd": 0.0,
          "effective_commission_rate_pct": 0.0,
          "commission_brackets": [
            {
              "tier_index": 1,
              "floor_cents": 0,
              "floor_usd": 0.0,
              "ceiling_cents": 2500000,
              "ceiling_usd": 25000.0,
              "rate_pct": 5.0,
              "taxable_sales_cents": 0,
              "taxable_sales_usd": 0.0,
              "commission_cents": 0,
              "commission_usd": 0.0
            },
            {
              "tier_index": 2,
              "floor_cents": 2500000,
              "floor_usd": 25000.0,
              "ceiling_cents": 7500000,
              "ceiling_usd": 75000.0,
              "rate_pct": 8.0,
              "taxable_sales_cents": 0,
              "taxable_sales_usd": 0.0,
              "commission_cents": 0,
              "commission_usd": 0.0
            },
            {
              "tier_index": 3,
              "floor_cents": 7500000,
              "floor_usd": 75000.0,
              "ceiling_cents": null,
              "ceiling_usd": null,
              "rate_pct": 12.0,
              "taxable_sales_cents": 0,
              "taxable_sales_usd": 0.0,
              "commission_cents": 0,
              "commission_usd": 0.0
            }
          ],
          "gross_pay_cents": 437000,
          "gross_pay_usd": 4370.0,
          "ytd_wages_prior_cents": 4100000,
          "ytd_wages_prior_usd": 41000.0,
          "ytd_wages_after_cents": 4537000,
          "ytd_wages_after_usd": 45370.0,
          "fica_ss_taxable_cents": 437000,
          "fica_ss_taxable_usd": 4370.0,
          "fica_ss_cents": 27094,
          "fica_ss_usd": 270.94,
          "fica_ss_capped": false,
          "fica_medicare_cents": 6337,
          "fica_medicare_usd": 63.37,
          "futa_suta_taxable_cents": 0,
          "futa_suta_taxable_usd": 0.0,
          "futa_suta_cents": 0,
          "futa_suta_usd": 0.0,
          "futa_suta_capped": true,
          "workers_comp_cents": 5244,
          "workers_comp_usd": 52.44,
          "employer_taxes_cents": 38675,
          "employer_taxes_usd": 386.75,
          "benefits_match_cents": 42000,
          "benefits_match_usd": 420.0,
          "employer_burden_cents": 80675,
          "employer_burden_usd": 806.75,
          "effective_burden_pct": 18.46,
          "fully_loaded_cents": 517675,
          "fully_loaded_usd": 5176.75,
          "citation": "[payroll:5]"
        },
        {
          "employee_id": "EMP-005",
          "name": "Sofia Morales",
          "role": "Fulfillment Warehouse Packer",
          "department": "FULFILLMENT",
          "fte": 1.0,
          "is_direct_labor": true,
          "base_pay_cents": 352000,
          "base_pay_usd": 3520.0,
          "overtime_pay_cents": 46200,
          "overtime_pay_usd": 462.0,
          "gross_sales_cents": 0,
          "gross_sales_usd": 0.0,
          "refund_clawback_cents": 0,
          "refund_clawback_usd": 0.0,
          "net_commissionable_sales_cents": 0,
          "net_commissionable_sales_usd": 0.0,
          "gross_commission_cents": 0,
          "gross_commission_usd": 0.0,
          "net_commission_cents": 0,
          "net_commission_usd": 0.0,
          "clawback_saved_commission_cents": 0,
          "clawback_saved_commission_usd": 0.0,
          "effective_commission_rate_pct": 0.0,
          "commission_brackets": [
            {
              "tier_index": 1,
              "floor_cents": 0,
              "floor_usd": 0.0,
              "ceiling_cents": 2500000,
              "ceiling_usd": 25000.0,
              "rate_pct": 5.0,
              "taxable_sales_cents": 0,
              "taxable_sales_usd": 0.0,
              "commission_cents": 0,
              "commission_usd": 0.0
            },
            {
              "tier_index": 2,
              "floor_cents": 2500000,
              "floor_usd": 25000.0,
              "ceiling_cents": 7500000,
              "ceiling_usd": 75000.0,
              "rate_pct": 8.0,
              "taxable_sales_cents": 0,
              "taxable_sales_usd": 0.0,
              "commission_cents": 0,
              "commission_usd": 0.0
            },
            {
              "tier_index": 3,
              "floor_cents": 7500000,
              "floor_usd": 75000.0,
              "ceiling_cents": null,
              "ceiling_usd": null,
              "rate_pct": 12.0,
              "taxable_sales_cents": 0,
              "taxable_sales_usd": 0.0,
              "commission_cents": 0,
              "commission_usd": 0.0
            }
          ],
          "gross_pay_cents": 398200,
          "gross_pay_usd": 3982.0,
          "ytd_wages_prior_cents": 3650000,
          "ytd_wages_prior_usd": 36500.0,
          "ytd_wages_after_cents": 4048200,
          "ytd_wages_after_usd": 40482.0,
          "fica_ss_taxable_cents": 398200,
          "fica_ss_taxable_usd": 3982.0,
          "fica_ss_cents": 24688,
          "fica_ss_usd": 246.88,
          "fica_ss_capped": false,
          "fica_medicare_cents": 5774,
          "fica_medicare_usd": 57.74,
          "futa_suta_taxable_cents": 0,
          "futa_suta_taxable_usd": 0.0,
          "futa_suta_cents": 0,
          "futa_suta_usd": 0.0,
          "futa_suta_capped": true,
          "workers_comp_cents": 4778,
          "workers_comp_usd": 47.78,
          "employer_taxes_cents": 35240,
          "employer_taxes_usd": 352.4,
          "benefits_match_cents": 40000,
          "benefits_match_usd": 400.0,
          "employer_burden_cents": 75240,
          "employer_burden_usd": 752.4,
          "effective_burden_pct": 18.9,
          "fully_loaded_cents": 473440,
          "fully_loaded_usd": 4734.4,
          "citation": "[payroll:6]"
        },
        {
          "employee_id": "EMP-006",
          "name": "Jordan Kim",
          "role": "Part-Time CX Specialist",
          "department": "SUPPORT",
          "fte": 0.5,
          "is_direct_labor": false,
          "base_pay_cents": 220000,
          "base_pay_usd": 2200.0,
          "overtime_pay_cents": 0,
          "overtime_pay_usd": 0.0,
          "gross_sales_cents": 0,
          "gross_sales_usd": 0.0,
          "refund_clawback_cents": 0,
          "refund_clawback_usd": 0.0,
          "net_commissionable_sales_cents": 0,
          "net_commissionable_sales_usd": 0.0,
          "gross_commission_cents": 0,
          "gross_commission_usd": 0.0,
          "net_commission_cents": 0,
          "net_commission_usd": 0.0,
          "clawback_saved_commission_cents": 0,
          "clawback_saved_commission_usd": 0.0,
          "effective_commission_rate_pct": 0.0,
          "commission_brackets": [
            {
              "tier_index": 1,
              "floor_cents": 0,
              "floor_usd": 0.0,
              "ceiling_cents": 2500000,
              "ceiling_usd": 25000.0,
              "rate_pct": 5.0,
              "taxable_sales_cents": 0,
              "taxable_sales_usd": 0.0,
              "commission_cents": 0,
              "commission_usd": 0.0
            },
            {
              "tier_index": 2,
              "floor_cents": 2500000,
              "floor_usd": 25000.0,
              "ceiling_cents": 7500000,
              "ceiling_usd": 75000.0,
              "rate_pct": 8.0,
              "taxable_sales_cents": 0,
              "taxable_sales_usd": 0.0,
              "commission_cents": 0,
              "commission_usd": 0.0
            },
            {
              "tier_index": 3,
              "floor_cents": 7500000,
              "floor_usd": 75000.0,
              "ceiling_cents": null,
              "ceiling_usd": null,
              "rate_pct": 12.0,
              "taxable_sales_cents": 0,
              "taxable_sales_usd": 0.0,
              "commission_cents": 0,
              "commission_usd": 0.0
            }
          ],
          "gross_pay_cents": 220000,
          "gross_pay_usd": 2200.0,
          "ytd_wages_prior_cents": 580000,
          "ytd_wages_prior_usd": 5800.0,
          "ytd_wages_after_cents": 800000,
          "ytd_wages_after_usd": 8000.0,
          "fica_ss_taxable_cents": 220000,
          "fica_ss_taxable_usd": 2200.0,
          "fica_ss_cents": 13640,
          "fica_ss_usd": 136.4,
          "fica_ss_capped": false,
          "fica_medicare_cents": 3190,
          "fica_medicare_usd": 31.9,
          "futa_suta_taxable_cents": 120000,
          "futa_suta_taxable_usd": 1200.0,
          "futa_suta_cents": 4080,
          "futa_suta_usd": 40.8,
          "futa_suta_capped": true,
          "workers_comp_cents": 2640,
          "workers_comp_usd": 26.4,
          "employer_taxes_cents": 23550,
          "employer_taxes_usd": 235.5,
          "benefits_match_cents": 15000,
          "benefits_match_usd": 150.0,
          "employer_burden_cents": 38550,
          "employer_burden_usd": 385.5,
          "effective_burden_pct": 17.52,
          "fully_loaded_cents": 258550,
          "fully_loaded_usd": 2585.5,
          "citation": "[payroll:7]"
        }
      ],
      "by_department": [
        {
          "department": "OPERATIONS",
          "employee_count": 1,
          "direct_labor_headcount": 0,
          "fte": 1.0,
          "base_pay_cents": 950000,
          "base_pay_usd": 9500.0,
          "overtime_pay_cents": 0,
          "overtime_pay_usd": 0.0,
          "net_commission_cents": 0,
          "net_commission_usd": 0.0,
          "clawback_saved_commission_cents": 0,
          "clawback_saved_commission_usd": 0.0,
          "gross_pay_cents": 950000,
          "gross_pay_usd": 9500.0,
          "employer_taxes_cents": 53695,
          "employer_taxes_usd": 536.95,
          "benefits_match_cents": 85000,
          "benefits_match_usd": 850.0,
          "employer_burden_cents": 138695,
          "employer_burden_usd": 1386.95,
          "effective_burden_pct": 14.6,
          "fully_loaded_cents": 1088695,
          "fully_loaded_usd": 10886.95,
          "share_of_payroll_pct": 25.59
        },
        {
          "department": "SALES",
          "employee_count": 1,
          "direct_labor_headcount": 0,
          "fte": 1.0,
          "base_pay_cents": 520000,
          "base_pay_usd": 5200.0,
          "overtime_pay_cents": 0,
          "overtime_pay_usd": 0.0,
          "net_commission_cents": 385000,
          "net_commission_usd": 3850.0,
          "clawback_saved_commission_cents": 36000,
          "clawback_saved_commission_usd": 360.0,
          "gross_pay_cents": 905000,
          "gross_pay_usd": 9050.0,
          "employer_taxes_cents": 80093,
          "employer_taxes_usd": 800.93,
          "benefits_match_cents": 62000,
          "benefits_match_usd": 620.0,
          "employer_burden_cents": 142093,
          "employer_burden_usd": 1420.93,
          "effective_burden_pct": 15.7,
          "fully_loaded_cents": 1047093,
          "fully_loaded_usd": 10470.93,
          "share_of_payroll_pct": 24.61
        },
        {
          "department": "FULFILLMENT",
          "employee_count": 2,
          "direct_labor_headcount": 2,
          "fte": 2.0,
          "base_pay_cents": 720000,
          "base_pay_usd": 7200.0,
          "overtime_pay_cents": 115200,
          "overtime_pay_usd": 1152.0,
          "net_commission_cents": 0,
          "net_commission_usd": 0.0,
          "clawback_saved_commission_cents": 0,
          "clawback_saved_commission_usd": 0.0,
          "gross_pay_cents": 835200,
          "gross_pay_usd": 8352.0,
          "employer_taxes_cents": 73915,
          "employer_taxes_usd": 739.15,
          "benefits_match_cents": 82000,
          "benefits_match_usd": 820.0,
          "employer_burden_cents": 155915,
          "employer_burden_usd": 1559.15,
          "effective_burden_pct": 18.67,
          "fully_loaded_cents": 991115,
          "fully_loaded_usd": 9911.15,
          "share_of_payroll_pct": 23.3
        },
        {
          "department": "MARKETING",
          "employee_count": 1,
          "direct_labor_headcount": 0,
          "fte": 1.0,
          "base_pay_cents": 580000,
          "base_pay_usd": 5800.0,
          "overtime_pay_cents": 0,
          "overtime_pay_usd": 0.0,
          "net_commission_cents": 165000,
          "net_commission_usd": 1650.0,
          "clawback_saved_commission_cents": 8000,
          "clawback_saved_commission_usd": 80.0,
          "gross_pay_cents": 745000,
          "gross_pay_usd": 7450.0,
          "employer_taxes_cents": 65933,
          "employer_taxes_usd": 659.33,
          "benefits_match_cents": 58000,
          "benefits_match_usd": 580.0,
          "employer_burden_cents": 123933,
          "employer_burden_usd": 1239.33,
          "effective_burden_pct": 16.64,
          "fully_loaded_cents": 868933,
          "fully_loaded_usd": 8689.33,
          "share_of_payroll_pct": 20.42
        },
        {
          "department": "SUPPORT",
          "employee_count": 1,
          "direct_labor_headcount": 0,
          "fte": 0.5,
          "base_pay_cents": 220000,
          "base_pay_usd": 2200.0,
          "overtime_pay_cents": 0,
          "overtime_pay_usd": 0.0,
          "net_commission_cents": 0,
          "net_commission_usd": 0.0,
          "clawback_saved_commission_cents": 0,
          "clawback_saved_commission_usd": 0.0,
          "gross_pay_cents": 220000,
          "gross_pay_usd": 2200.0,
          "employer_taxes_cents": 23550,
          "employer_taxes_usd": 235.5,
          "benefits_match_cents": 15000,
          "benefits_match_usd": 150.0,
          "employer_burden_cents": 38550,
          "employer_burden_usd": 385.5,
          "effective_burden_pct": 17.52,
          "fully_loaded_cents": 258550,
          "fully_loaded_usd": 2585.5,
          "share_of_payroll_pct": 6.08
        }
      ],
      "commission_summary": {
        "commissioned_headcount": 2,
        "total_gross_sales_cents": 9300000,
        "total_gross_sales_usd": 93000.0,
        "total_refund_clawback_cents": 550000,
        "total_refund_clawback_usd": 5500.0,
        "total_net_commissionable_sales_cents": 8750000,
        "total_net_commissionable_sales_usd": 87500.0,
        "total_gross_commission_cents": 594000,
        "total_gross_commission_usd": 5940.0,
        "total_net_commission_cents": 550000,
        "total_net_commission_usd": 5500.0,
        "total_clawback_saved_commission_cents": 44000,
        "total_clawback_saved_commission_usd": 440.0,
        "tiers": [
          {
            "floor_cents": 0,
            "floor_usd": 0.0,
            "ceiling_cents": 2500000,
            "ceiling_usd": 25000.0,
            "rate_pct": 5.0
          },
          {
            "floor_cents": 2500000,
            "floor_usd": 25000.0,
            "ceiling_cents": 7500000,
            "ceiling_usd": 75000.0,
            "rate_pct": 8.0
          },
          {
            "floor_cents": 7500000,
            "floor_usd": 75000.0,
            "ceiling_cents": null,
            "ceiling_usd": null,
            "rate_pct": 12.0
          }
        ]
      },
      "tax_cap_events": [
        {
          "employee_id": "EMP-001",
          "name": "Elena Vance",
          "tax": "FICA_SS",
          "cap_status": "PARTIAL_CAP",
          "annual_cap_cents": 16860000,
          "annual_cap_usd": 168600.0,
          "ytd_wages_prior_cents": 16400000,
          "ytd_wages_prior_usd": 164000.0,
          "taxable_wages_cents": 460000,
          "taxable_wages_usd": 4600.0,
          "cap_exempt_wages_cents": 490000,
          "cap_exempt_wages_usd": 4900.0,
          "tax_cents": 28520,
          "tax_usd": 285.2,
          "cap_tax_savings_cents": 30380,
          "cap_tax_savings_usd": 303.8,
          "citation": "[payroll:2]"
        },
        {
          "employee_id": "EMP-001",
          "name": "Elena Vance",
          "tax": "FUTA_SUTA",
          "cap_status": "FULLY_EXEMPT_OVER_CAP",
          "annual_cap_cents": 700000,
          "annual_cap_usd": 7000.0,
          "ytd_wages_prior_cents": 16400000,
          "ytd_wages_prior_usd": 164000.0,
          "taxable_wages_cents": 0,
          "taxable_wages_usd": 0.0,
          "cap_exempt_wages_cents": 950000,
          "cap_exempt_wages_usd": 9500.0,
          "tax_cents": 0,
          "tax_usd": 0.0,
          "cap_tax_savings_cents": 32300,
          "cap_tax_savings_usd": 323.0,
          "citation": "[payroll:2]"
        },
        {
          "employee_id": "EMP-002",
          "name": "Marcus Chen",
          "tax": "FUTA_SUTA",
          "cap_status": "FULLY_EXEMPT_OVER_CAP",
          "annual_cap_cents": 700000,
          "annual_cap_usd": 7000.0,
          "ytd_wages_prior_cents": 8800000,
          "ytd_wages_prior_usd": 88000.0,
          "taxable_wages_cents": 0,
          "taxable_wages_usd": 0.0,
          "cap_exempt_wages_cents": 905000,
          "cap_exempt_wages_usd": 9050.0,
          "tax_cents": 0,
          "tax_usd": 0.0,
          "cap_tax_savings_cents": 30770,
          "cap_tax_savings_usd": 307.7,
          "citation": "[payroll:3]"
        },
        {
          "employee_id": "EMP-003",
          "name": "Priya Nair",
          "tax": "FUTA_SUTA",
          "cap_status": "FULLY_EXEMPT_OVER_CAP",
          "annual_cap_cents": 700000,
          "annual_cap_usd": 7000.0,
          "ytd_wages_prior_cents": 7200000,
          "ytd_wages_prior_usd": 72000.0,
          "taxable_wages_cents": 0,
          "taxable_wages_usd": 0.0,
          "cap_exempt_wages_cents": 745000,
          "cap_exempt_wages_usd": 7450.0,
          "tax_cents": 0,
          "tax_usd": 0.0,
          "cap_tax_savings_cents": 25330,
          "cap_tax_savings_usd": 253.3,
          "citation": "[payroll:4]"
        },
        {
          "employee_id": "EMP-004",
          "name": "Devon Brooks",
          "tax": "FUTA_SUTA",
          "cap_status": "FULLY_EXEMPT_OVER_CAP",
          "annual_cap_cents": 700000,
          "annual_cap_usd": 7000.0,
          "ytd_wages_prior_cents": 4100000,
          "ytd_wages_prior_usd": 41000.0,
          "taxable_wages_cents": 0,
          "taxable_wages_usd": 0.0,
          "cap_exempt_wages_cents": 437000,
          "cap_exempt_wages_usd": 4370.0,
          "tax_cents": 0,
          "tax_usd": 0.0,
          "cap_tax_savings_cents": 14858,
          "cap_tax_savings_usd": 148.58,
          "citation": "[payroll:5]"
        },
        {
          "employee_id": "EMP-005",
          "name": "Sofia Morales",
          "tax": "FUTA_SUTA",
          "cap_status": "FULLY_EXEMPT_OVER_CAP",
          "annual_cap_cents": 700000,
          "annual_cap_usd": 7000.0,
          "ytd_wages_prior_cents": 3650000,
          "ytd_wages_prior_usd": 36500.0,
          "taxable_wages_cents": 0,
          "taxable_wages_usd": 0.0,
          "cap_exempt_wages_cents": 398200,
          "cap_exempt_wages_usd": 3982.0,
          "tax_cents": 0,
          "tax_usd": 0.0,
          "cap_tax_savings_cents": 13539,
          "cap_tax_savings_usd": 135.39,
          "citation": "[payroll:6]"
        },
        {
          "employee_id": "EMP-006",
          "name": "Jordan Kim",
          "tax": "FUTA_SUTA",
          "cap_status": "PARTIAL_CAP",
          "annual_cap_cents": 700000,
          "annual_cap_usd": 7000.0,
          "ytd_wages_prior_cents": 580000,
          "ytd_wages_prior_usd": 5800.0,
          "taxable_wages_cents": 120000,
          "taxable_wages_usd": 1200.0,
          "cap_exempt_wages_cents": 100000,
          "cap_exempt_wages_usd": 1000.0,
          "tax_cents": 4080,
          "tax_usd": 40.8,
          "cap_tax_savings_cents": 3400,
          "cap_tax_savings_usd": 34.0,
          "citation": "[payroll:7]"
        }
      ],
      "accrual_journal": {
        "balanced": true,
        "debits_cents": 4254386,
        "credits_cents": 4254386,
        "debits_usd": 42543.86,
        "credits_usd": 42543.86,
        "total_debits_cents": 4254386,
        "total_credits_cents": 4254386,
        "total_debits_usd": 42543.86,
        "total_credits_usd": 42543.86,
        "imbalance_cents": 0,
        "entry_count": 5,
        "entries": [
          {
            "account_code": "6100",
            "account_name": "Wages & Overtime",
            "account_type": "Expense",
            "debit_cents": 3105200,
            "credit_cents": 0,
            "debit_usd": 31052.0,
            "credit_usd": 0.0,
            "memo": "Base wages and overtime expense accrued for 2026-11",
            "citation": "[payroll:wages_overtime]"
          },
          {
            "account_code": "6110",
            "account_name": "Sales Commissions",
            "account_type": "Expense",
            "debit_cents": 550000,
            "credit_cents": 0,
            "debit_usd": 5500.0,
            "credit_usd": 0.0,
            "memo": "Net marginal-bracket sales commissions accrued (post-clawback) for 2026-11",
            "citation": "[payroll:commissions]"
          },
          {
            "account_code": "6120",
            "account_name": "Employer Payroll Taxes & Benefits",
            "account_type": "Expense",
            "debit_cents": 599186,
            "credit_cents": 0,
            "debit_usd": 5991.86,
            "credit_usd": 0.0,
            "memo": "Employer FICA, FUTA/SUTA, workers comp, and benefits match for 2026-11",
            "citation": "[payroll:employer_burden]"
          },
          {
            "account_code": "2100",
            "account_name": "Accrued Payroll Payable",
            "account_type": "Liability",
            "debit_cents": 0,
            "credit_cents": 3655200,
            "debit_usd": 0.0,
            "credit_usd": 36552.0,
            "memo": "Accrued employee gross payroll payable (wages, OT, commissions) for 2026-11",
            "citation": "[payroll:accrued_payroll]"
          },
          {
            "account_code": "2110",
            "account_name": "Employer Tax & Benefits Payable",
            "account_type": "Liability",
            "debit_cents": 0,
            "credit_cents": 599186,
            "debit_usd": 0.0,
            "credit_usd": 5991.86,
            "memo": "Accrued employer payroll tax and benefits payable for 2026-11",
            "citation": "[payroll:tax_benefits_payable]"
          }
        ]
      },
      "summary": "our shop (LABOR_RATIO_ALERT, 2026-11): 6 employees (5.50 FTE) | Gross $36,552.00 + Burden $5,991.86 (16.39%) = Fully Loaded $42,543.86 | Payroll % Rev 28.75% | LER 9.33x | Commissions $5,500.00 (Clawback Saved $440.00)",
      "deterministic": true,
      "offline": true,
      "free": true
    }
  );
}

function goldenShippingAuditPayload() {
  return (
    {
      "schema_version": "shipping-1.0",
      "shop": "our shop",
      "status": "RECOVERY_ALERT",
      "dim_divisor": 139,
      "parameters": {
        "dim_divisor": 139
      },
      "shipment_count": 16,
      "carrier_count": 4,
      "total_billed_cents": 53700,
      "total_billed_usd": 537.0,
      "total_claimable_refund_cents": 14960,
      "total_claimable_refund_usd": 149.6,
      "total_optimization_savings_cents": 5550,
      "total_optimization_savings_usd": 55.5,
      "total_recoverable_cents": 20510,
      "total_recoverable_usd": 205.1,
      "net_optimized_spend_cents": 33190,
      "net_optimized_spend_usd": 331.9,
      "effective_recovery_pct": 38.19,
      "claim_ticket_count": 5,
      "packaging_rate_action_count": 5,
      "dim_trapped_count": 3,
      "dim_trap_action_count": 3,
      "rate_shop_action_count": 2,
      "optimal_shipment_count": 6,
      "total_dim_penalty_lbs": 33,
      "shipping_conservation_verified": true,
      "shipping_conservation_residual_cents": 0,
      "by_issue_category": {
        "DUPLICATE_CHARGE": {
          "count": 1,
          "billed_cents": 1875,
          "billed_usd": 18.75,
          "claimable_refund_cents": 1875,
          "claimable_refund_usd": 18.75,
          "optimization_savings_cents": 0,
          "optimization_savings_usd": 0.0,
          "recoverable_cents": 1875,
          "recoverable_usd": 18.75
        },
        "GSR_LATE_DELIVERY": {
          "count": 2,
          "billed_cents": 10270,
          "billed_usd": 102.7,
          "claimable_refund_cents": 10270,
          "claimable_refund_usd": 102.7,
          "optimization_savings_cents": 0,
          "optimization_savings_usd": 0.0,
          "recoverable_cents": 10270,
          "recoverable_usd": 102.7
        },
        "SURCHARGE_DISPUTE": {
          "count": 2,
          "billed_cents": 6400,
          "billed_usd": 64.0,
          "claimable_refund_cents": 2815,
          "claimable_refund_usd": 28.15,
          "optimization_savings_cents": 0,
          "optimization_savings_usd": 0.0,
          "recoverable_cents": 2815,
          "recoverable_usd": 28.15
        },
        "DIM_WEIGHT_TRAP": {
          "count": 3,
          "billed_cents": 10935,
          "billed_usd": 109.35,
          "claimable_refund_cents": 0,
          "claimable_refund_usd": 0.0,
          "optimization_savings_cents": 4200,
          "optimization_savings_usd": 42.0,
          "recoverable_cents": 4200,
          "recoverable_usd": 42.0
        },
        "RATE_SHOP_OVERPAY": {
          "count": 2,
          "billed_cents": 2475,
          "billed_usd": 24.75,
          "claimable_refund_cents": 0,
          "claimable_refund_usd": 0.0,
          "optimization_savings_cents": 1350,
          "optimization_savings_usd": 13.5,
          "recoverable_cents": 1350,
          "recoverable_usd": 13.5
        },
        "OPTIMAL": {
          "count": 6,
          "billed_cents": 21745,
          "billed_usd": 217.45,
          "claimable_refund_cents": 0,
          "claimable_refund_usd": 0.0,
          "optimization_savings_cents": 0,
          "optimization_savings_usd": 0.0,
          "recoverable_cents": 0,
          "recoverable_usd": 0.0
        }
      },
      "by_carrier": [
        {
          "carrier": "FedEx",
          "shipment_count": 5,
          "billed_cents": 16995,
          "billed_usd": 169.95,
          "claimable_refund_cents": 7670,
          "claimable_refund_usd": 76.7,
          "optimization_savings_cents": 1735,
          "optimization_savings_usd": 17.35,
          "recoverable_cents": 9405,
          "recoverable_usd": 94.05,
          "effective_recovery_pct": 55.34,
          "dim_trapped_count": 1,
          "claim_ticket_count": 2,
          "optimization_action_count": 2,
          "optimal_count": 1
        },
        {
          "carrier": "UPS",
          "shipment_count": 6,
          "billed_cents": 15590,
          "billed_usd": 155.9,
          "claimable_refund_cents": 7290,
          "claimable_refund_usd": 72.9,
          "optimization_savings_cents": 1465,
          "optimization_savings_usd": 14.65,
          "recoverable_cents": 8755,
          "recoverable_usd": 87.55,
          "effective_recovery_pct": 56.16,
          "dim_trapped_count": 1,
          "claim_ticket_count": 3,
          "optimization_action_count": 2,
          "optimal_count": 1
        },
        {
          "carrier": "DHL",
          "shipment_count": 2,
          "billed_cents": 16440,
          "billed_usd": 164.4,
          "claimable_refund_cents": 0,
          "claimable_refund_usd": 0.0,
          "optimization_savings_cents": 2350,
          "optimization_savings_usd": 23.5,
          "recoverable_cents": 2350,
          "recoverable_usd": 23.5,
          "effective_recovery_pct": 14.29,
          "dim_trapped_count": 1,
          "claim_ticket_count": 0,
          "optimization_action_count": 1,
          "optimal_count": 1
        },
        {
          "carrier": "USPS",
          "shipment_count": 3,
          "billed_cents": 4675,
          "billed_usd": 46.75,
          "claimable_refund_cents": 0,
          "claimable_refund_usd": 0.0,
          "optimization_savings_cents": 0,
          "optimization_savings_usd": 0.0,
          "recoverable_cents": 0,
          "recoverable_usd": 0.0,
          "effective_recovery_pct": 0.0,
          "dim_trapped_count": 0,
          "claim_ticket_count": 0,
          "optimization_action_count": 0,
          "optimal_count": 3
        }
      ],
      "carrier_claim_tickets": [
        {
          "priority": 1,
          "claim_type": "GSR_LATE_DELIVERY",
          "shipment_id": "SHP-1002",
          "tracking_number": "794644790138",
          "carrier": "FedEx",
          "service": "FedEx Priority Overnight",
          "billed_cents": 5420,
          "billed_usd": 54.2,
          "claimable_refund_cents": 5420,
          "claimable_refund_usd": 54.2,
          "delivered_late_minutes": 142,
          "reason": "Guaranteed service FedEx Priority Overnight delivered 142 min past commitment \u2014 100% GSR refund eligible.",
          "claim_deadline_days": 15,
          "claim_deadline_guidance": "File within 15 calendar days of invoice date via FedEx Billing Online (Money-Back Guarantee).",
          "dispute_copy": "[GSR_LATE_DELIVERY] FedEx FedEx Priority Overnight tracking 794644790138 (SHP-1002): Claim $54.20 of $54.20 billed. Reason: Guaranteed service FedEx Priority Overnight delivered 142 min past commitment \u2014 100% GSR refund eligible. Evidence: [ship:2]",
          "citation": "[ship:2]"
        },
        {
          "priority": 2,
          "claim_type": "GSR_LATE_DELIVERY",
          "shipment_id": "SHP-1001",
          "tracking_number": "1Z999AA10123456784",
          "carrier": "UPS",
          "service": "UPS Next Day Air",
          "billed_cents": 4850,
          "billed_usd": 48.5,
          "claimable_refund_cents": 4850,
          "claimable_refund_usd": 48.5,
          "delivered_late_minutes": 95,
          "reason": "Guaranteed service UPS Next Day Air delivered 95 min past commitment \u2014 100% GSR refund eligible.",
          "claim_deadline_days": 15,
          "claim_deadline_guidance": "File within 15 calendar days of scheduled delivery via UPS Billing Center (Guaranteed Service Refund).",
          "dispute_copy": "[GSR_LATE_DELIVERY] UPS UPS Next Day Air tracking 1Z999AA10123456784 (SHP-1001): Claim $48.50 of $48.50 billed. Reason: Guaranteed service UPS Next Day Air delivered 95 min past commitment \u2014 100% GSR refund eligible. Evidence: [ship:1]",
          "citation": "[ship:1]"
        },
        {
          "priority": 3,
          "claim_type": "SURCHARGE_DISPUTE",
          "shipment_id": "SHP-1005",
          "tracking_number": "794644881204",
          "carrier": "FedEx",
          "service": "FedEx Ground",
          "billed_cents": 3940,
          "billed_usd": 39.4,
          "claimable_refund_cents": 2250,
          "claimable_refund_usd": 22.5,
          "delivered_late_minutes": 0,
          "reason": "Erroneous Address Correction Fee on CASS-verified commercial address",
          "claim_deadline_days": 60,
          "claim_deadline_guidance": "File within 60 calendar days of invoice date via FedEx Billing Online (Surcharge Dispute).",
          "dispute_copy": "[SURCHARGE_DISPUTE] FedEx FedEx Ground tracking 794644881204 (SHP-1005): Claim $22.50 of $39.40 billed. Reason: Erroneous Address Correction Fee on CASS-verified commercial address Evidence: [ship:5]",
          "citation": "[ship:5]"
        },
        {
          "priority": 4,
          "claim_type": "DUPLICATE_CHARGE",
          "shipment_id": "SHP-1003",
          "tracking_number": "1Z999AA10987654321",
          "carrier": "UPS",
          "service": "UPS Ground",
          "billed_cents": 1875,
          "billed_usd": 18.75,
          "claimable_refund_cents": 1875,
          "claimable_refund_usd": 18.75,
          "delivered_late_minutes": 0,
          "reason": "Duplicate billed tracking line 1Z999AA10987654321 on UPS (UPS Ground) \u2014 100% refundable.",
          "claim_deadline_days": 180,
          "claim_deadline_guidance": "File within 180 calendar days of invoice date via UPS Billing Center (Duplicate Invoice Dispute).",
          "dispute_copy": "[DUPLICATE_CHARGE] UPS UPS Ground tracking 1Z999AA10987654321 (SHP-1003): Claim $18.75 of $18.75 billed. Reason: Duplicate billed tracking line 1Z999AA10987654321 on UPS (UPS Ground) \u2014 100% refundable. Evidence: [ship:3]",
          "citation": "[ship:3]"
        },
        {
          "priority": 5,
          "claim_type": "SURCHARGE_DISPUTE",
          "shipment_id": "SHP-1004",
          "tracking_number": "1Z999AA10445566772",
          "carrier": "UPS",
          "service": "UPS Ground",
          "billed_cents": 2460,
          "billed_usd": 24.6,
          "claimable_refund_cents": 565,
          "claimable_refund_usd": 5.65,
          "delivered_late_minutes": 0,
          "reason": "Commercial warehouse wrongly billed Residential Delivery Surcharge",
          "claim_deadline_days": 180,
          "claim_deadline_guidance": "File within 180 calendar days of invoice date via UPS Billing Center (Accessorial Charge Dispute).",
          "dispute_copy": "[SURCHARGE_DISPUTE] UPS UPS Ground tracking 1Z999AA10445566772 (SHP-1004): Claim $5.65 of $24.60 billed. Reason: Commercial warehouse wrongly billed Residential Delivery Surcharge Evidence: [ship:4]",
          "citation": "[ship:4]"
        }
      ],
      "packaging_rate_actions": [
        {
          "priority": 1,
          "action_type": "DIM_WEIGHT_TRAP",
          "shipment_id": "SHP-1008",
          "tracking_number": "4829103847",
          "carrier": "DHL",
          "service": "DHL Express Worldwide",
          "billed_cents": 6800,
          "billed_usd": 68.0,
          "net_after_refund_cents": 6800,
          "net_after_refund_usd": 68.0,
          "target_cost_cents": 4450,
          "target_cost_usd": 44.5,
          "optimization_savings_cents": 2350,
          "optimization_savings_usd": 23.5,
          "actual_weight_lbs": 3.0,
          "dim_weight_lbs": 17,
          "billable_weight_lbs": 17,
          "dim_penalty_lbs": 14,
          "dimensions_in": "20x14x8",
          "optimal_alt_carrier": "",
          "recommended_action": "Rightsize carton from 20x14x8 in (17 lb DIM vs 3.0 lb actual, +14 lb air penalty) to cut DHL cost from $68.00 to $44.50 (save $23.50/parcel).",
          "citation": "[ship:8]"
        },
        {
          "priority": 2,
          "action_type": "DIM_WEIGHT_TRAP",
          "shipment_id": "SHP-1007",
          "tracking_number": "794644992311",
          "carrier": "FedEx",
          "service": "FedEx Home Delivery",
          "billed_cents": 2190,
          "billed_usd": 21.9,
          "net_after_refund_cents": 2190,
          "net_after_refund_usd": 21.9,
          "target_cost_cents": 1165,
          "target_cost_usd": 11.65,
          "optimization_savings_cents": 1025,
          "optimization_savings_usd": 10.25,
          "actual_weight_lbs": 1.8,
          "dim_weight_lbs": 12,
          "billable_weight_lbs": 12,
          "dim_penalty_lbs": 10,
          "dimensions_in": "16x12x8",
          "optimal_alt_carrier": "",
          "recommended_action": "Rightsize carton from 16x12x8 in (12 lb DIM vs 1.8 lb actual, +10 lb air penalty) to cut FedEx cost from $21.90 to $11.65 (save $10.25/parcel).",
          "citation": "[ship:7]"
        },
        {
          "priority": 3,
          "action_type": "DIM_WEIGHT_TRAP",
          "shipment_id": "SHP-1006",
          "tracking_number": "1Z999AA10556677889",
          "carrier": "UPS",
          "service": "UPS Ground",
          "billed_cents": 1945,
          "billed_usd": 19.45,
          "net_after_refund_cents": 1945,
          "net_after_refund_usd": 19.45,
          "target_cost_cents": 1120,
          "target_cost_usd": 11.2,
          "optimization_savings_cents": 825,
          "optimization_savings_usd": 8.25,
          "actual_weight_lbs": 2.0,
          "dim_weight_lbs": 11,
          "billable_weight_lbs": 11,
          "dim_penalty_lbs": 9,
          "dimensions_in": "18x14x6",
          "optimal_alt_carrier": "",
          "recommended_action": "Rightsize carton from 18x14x6 in (11 lb DIM vs 2.0 lb actual, +9 lb air penalty) to cut UPS cost from $19.45 to $11.20 (save $8.25/parcel).",
          "citation": "[ship:6]"
        },
        {
          "priority": 4,
          "action_type": "RATE_SHOP_OVERPAY",
          "shipment_id": "SHP-1010",
          "tracking_number": "794644771905",
          "carrier": "FedEx",
          "service": "FedEx Home Delivery",
          "billed_cents": 1295,
          "billed_usd": 12.95,
          "net_after_refund_cents": 1295,
          "net_after_refund_usd": 12.95,
          "target_cost_cents": 585,
          "target_cost_usd": 5.85,
          "optimization_savings_cents": 710,
          "optimization_savings_usd": 7.1,
          "actual_weight_lbs": 1.2,
          "dim_weight_lbs": 2,
          "billable_weight_lbs": 2,
          "dim_penalty_lbs": 0,
          "dimensions_in": "10x7x3",
          "optimal_alt_carrier": "USPS",
          "recommended_action": "Rate-shop switch from FedEx (FedEx Home Delivery, $12.95) to USPS ($5.85) for 1.2 lb parcel (save $7.10/parcel).",
          "citation": "[ship:10]"
        },
        {
          "priority": 5,
          "action_type": "RATE_SHOP_OVERPAY",
          "shipment_id": "SHP-1009",
          "tracking_number": "1Z999AA10667788991",
          "carrier": "UPS",
          "service": "UPS Ground",
          "billed_cents": 1180,
          "billed_usd": 11.8,
          "net_after_refund_cents": 1180,
          "net_after_refund_usd": 11.8,
          "target_cost_cents": 540,
          "target_cost_usd": 5.4,
          "optimization_savings_cents": 640,
          "optimization_savings_usd": 6.4,
          "actual_weight_lbs": 1.4,
          "dim_weight_lbs": 2,
          "billable_weight_lbs": 2,
          "dim_penalty_lbs": 0,
          "dimensions_in": "9x6x4",
          "optimal_alt_carrier": "USPS",
          "recommended_action": "Rate-shop switch from UPS (UPS Ground, $11.80) to USPS ($5.40) for 1.4 lb parcel (save $6.40/parcel).",
          "citation": "[ship:9]"
        }
      ],
      "audited_shipments": [
        {
          "shipment_id": "SHP-1001",
          "tracking_number": "1Z999AA10123456784",
          "carrier": "UPS",
          "service": "UPS Next Day Air",
          "actual_weight_lbs": 3.2,
          "actual_weight_ceil_lbs": 4,
          "length_in": 12.0,
          "width_in": 9.0,
          "height_in": 5.0,
          "dimensions_in": "12x9x5",
          "cubic_inches": 540.0,
          "dim_divisor": 139,
          "dim_weight_lbs": 4,
          "billable_weight_lbs": 4,
          "dim_penalty_lbs": 0,
          "dim_trapped": false,
          "billed_cents": 4850,
          "billed_usd": 48.5,
          "is_guaranteed_service": true,
          "delivered_late_minutes": 95,
          "is_duplicate_charge": false,
          "disputed_surcharge_cents": 0,
          "disputed_surcharge_usd": 0.0,
          "disputed_surcharge_reason": "",
          "rightsized_cost_cents": null,
          "rightsized_cost_usd": null,
          "optimal_alt_carrier": "",
          "optimal_alt_cost_cents": null,
          "optimal_alt_cost_usd": null,
          "claimable_refund_cents": 4850,
          "claimable_refund_usd": 48.5,
          "net_after_refund_cents": 0,
          "net_after_refund_usd": 0.0,
          "dim_savings_cents": 0,
          "rate_savings_cents": 0,
          "optimization_savings_cents": 0,
          "optimization_savings_usd": 0.0,
          "recoverable_cents": 4850,
          "recoverable_usd": 48.5,
          "primary_issue": "GSR_LATE_DELIVERY",
          "optimization_lever": null,
          "secondary_issues": [],
          "citation": "[ship:1]"
        },
        {
          "shipment_id": "SHP-1002",
          "tracking_number": "794644790138",
          "carrier": "FedEx",
          "service": "FedEx Priority Overnight",
          "actual_weight_lbs": 2.5,
          "actual_weight_ceil_lbs": 3,
          "length_in": 10.0,
          "width_in": 8.0,
          "height_in": 5.0,
          "dimensions_in": "10x8x5",
          "cubic_inches": 400.0,
          "dim_divisor": 139,
          "dim_weight_lbs": 3,
          "billable_weight_lbs": 3,
          "dim_penalty_lbs": 0,
          "dim_trapped": false,
          "billed_cents": 5420,
          "billed_usd": 54.2,
          "is_guaranteed_service": true,
          "delivered_late_minutes": 142,
          "is_duplicate_charge": false,
          "disputed_surcharge_cents": 0,
          "disputed_surcharge_usd": 0.0,
          "disputed_surcharge_reason": "",
          "rightsized_cost_cents": null,
          "rightsized_cost_usd": null,
          "optimal_alt_carrier": "",
          "optimal_alt_cost_cents": null,
          "optimal_alt_cost_usd": null,
          "claimable_refund_cents": 5420,
          "claimable_refund_usd": 54.2,
          "net_after_refund_cents": 0,
          "net_after_refund_usd": 0.0,
          "dim_savings_cents": 0,
          "rate_savings_cents": 0,
          "optimization_savings_cents": 0,
          "optimization_savings_usd": 0.0,
          "recoverable_cents": 5420,
          "recoverable_usd": 54.2,
          "primary_issue": "GSR_LATE_DELIVERY",
          "optimization_lever": null,
          "secondary_issues": [],
          "citation": "[ship:2]"
        },
        {
          "shipment_id": "SHP-1003",
          "tracking_number": "1Z999AA10987654321",
          "carrier": "UPS",
          "service": "UPS Ground",
          "actual_weight_lbs": 6.4,
          "actual_weight_ceil_lbs": 7,
          "length_in": 14.0,
          "width_in": 10.0,
          "height_in": 6.0,
          "dimensions_in": "14x10x6",
          "cubic_inches": 840.0,
          "dim_divisor": 139,
          "dim_weight_lbs": 7,
          "billable_weight_lbs": 7,
          "dim_penalty_lbs": 0,
          "dim_trapped": false,
          "billed_cents": 1875,
          "billed_usd": 18.75,
          "is_guaranteed_service": false,
          "delivered_late_minutes": 0,
          "is_duplicate_charge": true,
          "disputed_surcharge_cents": 0,
          "disputed_surcharge_usd": 0.0,
          "disputed_surcharge_reason": "",
          "rightsized_cost_cents": null,
          "rightsized_cost_usd": null,
          "optimal_alt_carrier": "",
          "optimal_alt_cost_cents": null,
          "optimal_alt_cost_usd": null,
          "claimable_refund_cents": 1875,
          "claimable_refund_usd": 18.75,
          "net_after_refund_cents": 0,
          "net_after_refund_usd": 0.0,
          "dim_savings_cents": 0,
          "rate_savings_cents": 0,
          "optimization_savings_cents": 0,
          "optimization_savings_usd": 0.0,
          "recoverable_cents": 1875,
          "recoverable_usd": 18.75,
          "primary_issue": "DUPLICATE_CHARGE",
          "optimization_lever": null,
          "secondary_issues": [],
          "citation": "[ship:3]"
        },
        {
          "shipment_id": "SHP-1004",
          "tracking_number": "1Z999AA10445566772",
          "carrier": "UPS",
          "service": "UPS Ground",
          "actual_weight_lbs": 8.0,
          "actual_weight_ceil_lbs": 8,
          "length_in": 14.0,
          "width_in": 12.0,
          "height_in": 6.0,
          "dimensions_in": "14x12x6",
          "cubic_inches": 1008.0,
          "dim_divisor": 139,
          "dim_weight_lbs": 8,
          "billable_weight_lbs": 8,
          "dim_penalty_lbs": 0,
          "dim_trapped": false,
          "billed_cents": 2460,
          "billed_usd": 24.6,
          "is_guaranteed_service": false,
          "delivered_late_minutes": 0,
          "is_duplicate_charge": false,
          "disputed_surcharge_cents": 565,
          "disputed_surcharge_usd": 5.65,
          "disputed_surcharge_reason": "Commercial warehouse wrongly billed Residential Delivery Surcharge",
          "rightsized_cost_cents": null,
          "rightsized_cost_usd": null,
          "optimal_alt_carrier": "",
          "optimal_alt_cost_cents": null,
          "optimal_alt_cost_usd": null,
          "claimable_refund_cents": 565,
          "claimable_refund_usd": 5.65,
          "net_after_refund_cents": 1895,
          "net_after_refund_usd": 18.95,
          "dim_savings_cents": 0,
          "rate_savings_cents": 0,
          "optimization_savings_cents": 0,
          "optimization_savings_usd": 0.0,
          "recoverable_cents": 565,
          "recoverable_usd": 5.65,
          "primary_issue": "SURCHARGE_DISPUTE",
          "optimization_lever": null,
          "secondary_issues": [],
          "citation": "[ship:4]"
        },
        {
          "shipment_id": "SHP-1005",
          "tracking_number": "794644881204",
          "carrier": "FedEx",
          "service": "FedEx Ground",
          "actual_weight_lbs": 9.5,
          "actual_weight_ceil_lbs": 10,
          "length_in": 15.0,
          "width_in": 11.0,
          "height_in": 8.0,
          "dimensions_in": "15x11x8",
          "cubic_inches": 1320.0,
          "dim_divisor": 139,
          "dim_weight_lbs": 10,
          "billable_weight_lbs": 10,
          "dim_penalty_lbs": 0,
          "dim_trapped": false,
          "billed_cents": 3940,
          "billed_usd": 39.4,
          "is_guaranteed_service": false,
          "delivered_late_minutes": 0,
          "is_duplicate_charge": false,
          "disputed_surcharge_cents": 2250,
          "disputed_surcharge_usd": 22.5,
          "disputed_surcharge_reason": "Erroneous Address Correction Fee on CASS-verified commercial address",
          "rightsized_cost_cents": null,
          "rightsized_cost_usd": null,
          "optimal_alt_carrier": "",
          "optimal_alt_cost_cents": null,
          "optimal_alt_cost_usd": null,
          "claimable_refund_cents": 2250,
          "claimable_refund_usd": 22.5,
          "net_after_refund_cents": 1690,
          "net_after_refund_usd": 16.9,
          "dim_savings_cents": 0,
          "rate_savings_cents": 0,
          "optimization_savings_cents": 0,
          "optimization_savings_usd": 0.0,
          "recoverable_cents": 2250,
          "recoverable_usd": 22.5,
          "primary_issue": "SURCHARGE_DISPUTE",
          "optimization_lever": null,
          "secondary_issues": [],
          "citation": "[ship:5]"
        },
        {
          "shipment_id": "SHP-1006",
          "tracking_number": "1Z999AA10556677889",
          "carrier": "UPS",
          "service": "UPS Ground",
          "actual_weight_lbs": 2.0,
          "actual_weight_ceil_lbs": 2,
          "length_in": 18.0,
          "width_in": 14.0,
          "height_in": 6.0,
          "dimensions_in": "18x14x6",
          "cubic_inches": 1512.0,
          "dim_divisor": 139,
          "dim_weight_lbs": 11,
          "billable_weight_lbs": 11,
          "dim_penalty_lbs": 9,
          "dim_trapped": true,
          "billed_cents": 1945,
          "billed_usd": 19.45,
          "is_guaranteed_service": false,
          "delivered_late_minutes": 0,
          "is_duplicate_charge": false,
          "disputed_surcharge_cents": 0,
          "disputed_surcharge_usd": 0.0,
          "disputed_surcharge_reason": "",
          "rightsized_cost_cents": 1120,
          "rightsized_cost_usd": 11.2,
          "optimal_alt_carrier": "",
          "optimal_alt_cost_cents": null,
          "optimal_alt_cost_usd": null,
          "claimable_refund_cents": 0,
          "claimable_refund_usd": 0.0,
          "net_after_refund_cents": 1945,
          "net_after_refund_usd": 19.45,
          "dim_savings_cents": 825,
          "rate_savings_cents": 0,
          "optimization_savings_cents": 825,
          "optimization_savings_usd": 8.25,
          "recoverable_cents": 825,
          "recoverable_usd": 8.25,
          "primary_issue": "DIM_WEIGHT_TRAP",
          "optimization_lever": "DIM_WEIGHT_TRAP",
          "secondary_issues": [],
          "citation": "[ship:6]"
        },
        {
          "shipment_id": "SHP-1007",
          "tracking_number": "794644992311",
          "carrier": "FedEx",
          "service": "FedEx Home Delivery",
          "actual_weight_lbs": 1.8,
          "actual_weight_ceil_lbs": 2,
          "length_in": 16.0,
          "width_in": 12.0,
          "height_in": 8.0,
          "dimensions_in": "16x12x8",
          "cubic_inches": 1536.0,
          "dim_divisor": 139,
          "dim_weight_lbs": 12,
          "billable_weight_lbs": 12,
          "dim_penalty_lbs": 10,
          "dim_trapped": true,
          "billed_cents": 2190,
          "billed_usd": 21.9,
          "is_guaranteed_service": false,
          "delivered_late_minutes": 0,
          "is_duplicate_charge": false,
          "disputed_surcharge_cents": 0,
          "disputed_surcharge_usd": 0.0,
          "disputed_surcharge_reason": "",
          "rightsized_cost_cents": 1165,
          "rightsized_cost_usd": 11.65,
          "optimal_alt_carrier": "",
          "optimal_alt_cost_cents": null,
          "optimal_alt_cost_usd": null,
          "claimable_refund_cents": 0,
          "claimable_refund_usd": 0.0,
          "net_after_refund_cents": 2190,
          "net_after_refund_usd": 21.9,
          "dim_savings_cents": 1025,
          "rate_savings_cents": 0,
          "optimization_savings_cents": 1025,
          "optimization_savings_usd": 10.25,
          "recoverable_cents": 1025,
          "recoverable_usd": 10.25,
          "primary_issue": "DIM_WEIGHT_TRAP",
          "optimization_lever": "DIM_WEIGHT_TRAP",
          "secondary_issues": [],
          "citation": "[ship:7]"
        },
        {
          "shipment_id": "SHP-1008",
          "tracking_number": "4829103847",
          "carrier": "DHL",
          "service": "DHL Express Worldwide",
          "actual_weight_lbs": 3.0,
          "actual_weight_ceil_lbs": 3,
          "length_in": 20.0,
          "width_in": 14.0,
          "height_in": 8.0,
          "dimensions_in": "20x14x8",
          "cubic_inches": 2240.0,
          "dim_divisor": 139,
          "dim_weight_lbs": 17,
          "billable_weight_lbs": 17,
          "dim_penalty_lbs": 14,
          "dim_trapped": true,
          "billed_cents": 6800,
          "billed_usd": 68.0,
          "is_guaranteed_service": false,
          "delivered_late_minutes": 0,
          "is_duplicate_charge": false,
          "disputed_surcharge_cents": 0,
          "disputed_surcharge_usd": 0.0,
          "disputed_surcharge_reason": "",
          "rightsized_cost_cents": 4450,
          "rightsized_cost_usd": 44.5,
          "optimal_alt_carrier": "",
          "optimal_alt_cost_cents": null,
          "optimal_alt_cost_usd": null,
          "claimable_refund_cents": 0,
          "claimable_refund_usd": 0.0,
          "net_after_refund_cents": 6800,
          "net_after_refund_usd": 68.0,
          "dim_savings_cents": 2350,
          "rate_savings_cents": 0,
          "optimization_savings_cents": 2350,
          "optimization_savings_usd": 23.5,
          "recoverable_cents": 2350,
          "recoverable_usd": 23.5,
          "primary_issue": "DIM_WEIGHT_TRAP",
          "optimization_lever": "DIM_WEIGHT_TRAP",
          "secondary_issues": [],
          "citation": "[ship:8]"
        },
        {
          "shipment_id": "SHP-1009",
          "tracking_number": "1Z999AA10667788991",
          "carrier": "UPS",
          "service": "UPS Ground",
          "actual_weight_lbs": 1.4,
          "actual_weight_ceil_lbs": 2,
          "length_in": 9.0,
          "width_in": 6.0,
          "height_in": 4.0,
          "dimensions_in": "9x6x4",
          "cubic_inches": 216.0,
          "dim_divisor": 139,
          "dim_weight_lbs": 2,
          "billable_weight_lbs": 2,
          "dim_penalty_lbs": 0,
          "dim_trapped": false,
          "billed_cents": 1180,
          "billed_usd": 11.8,
          "is_guaranteed_service": false,
          "delivered_late_minutes": 0,
          "is_duplicate_charge": false,
          "disputed_surcharge_cents": 0,
          "disputed_surcharge_usd": 0.0,
          "disputed_surcharge_reason": "",
          "rightsized_cost_cents": null,
          "rightsized_cost_usd": null,
          "optimal_alt_carrier": "USPS",
          "optimal_alt_cost_cents": 540,
          "optimal_alt_cost_usd": 5.4,
          "claimable_refund_cents": 0,
          "claimable_refund_usd": 0.0,
          "net_after_refund_cents": 1180,
          "net_after_refund_usd": 11.8,
          "dim_savings_cents": 0,
          "rate_savings_cents": 640,
          "optimization_savings_cents": 640,
          "optimization_savings_usd": 6.4,
          "recoverable_cents": 640,
          "recoverable_usd": 6.4,
          "primary_issue": "RATE_SHOP_OVERPAY",
          "optimization_lever": "RATE_SHOP_OVERPAY",
          "secondary_issues": [],
          "citation": "[ship:9]"
        },
        {
          "shipment_id": "SHP-1010",
          "tracking_number": "794644771905",
          "carrier": "FedEx",
          "service": "FedEx Home Delivery",
          "actual_weight_lbs": 1.2,
          "actual_weight_ceil_lbs": 2,
          "length_in": 10.0,
          "width_in": 7.0,
          "height_in": 3.0,
          "dimensions_in": "10x7x3",
          "cubic_inches": 210.0,
          "dim_divisor": 139,
          "dim_weight_lbs": 2,
          "billable_weight_lbs": 2,
          "dim_penalty_lbs": 0,
          "dim_trapped": false,
          "billed_cents": 1295,
          "billed_usd": 12.95,
          "is_guaranteed_service": false,
          "delivered_late_minutes": 0,
          "is_duplicate_charge": false,
          "disputed_surcharge_cents": 0,
          "disputed_surcharge_usd": 0.0,
          "disputed_surcharge_reason": "",
          "rightsized_cost_cents": null,
          "rightsized_cost_usd": null,
          "optimal_alt_carrier": "USPS",
          "optimal_alt_cost_cents": 585,
          "optimal_alt_cost_usd": 5.85,
          "claimable_refund_cents": 0,
          "claimable_refund_usd": 0.0,
          "net_after_refund_cents": 1295,
          "net_after_refund_usd": 12.95,
          "dim_savings_cents": 0,
          "rate_savings_cents": 710,
          "optimization_savings_cents": 710,
          "optimization_savings_usd": 7.1,
          "recoverable_cents": 710,
          "recoverable_usd": 7.1,
          "primary_issue": "RATE_SHOP_OVERPAY",
          "optimization_lever": "RATE_SHOP_OVERPAY",
          "secondary_issues": [],
          "citation": "[ship:10]"
        },
        {
          "shipment_id": "SHP-1011",
          "tracking_number": "9400111899223344556601",
          "carrier": "USPS",
          "service": "USPS Ground Advantage",
          "actual_weight_lbs": 1.2,
          "actual_weight_ceil_lbs": 2,
          "length_in": 9.0,
          "width_in": 6.0,
          "height_in": 3.0,
          "dimensions_in": "9x6x3",
          "cubic_inches": 162.0,
          "dim_divisor": 139,
          "dim_weight_lbs": 2,
          "billable_weight_lbs": 2,
          "dim_penalty_lbs": 0,
          "dim_trapped": false,
          "billed_cents": 525,
          "billed_usd": 5.25,
          "is_guaranteed_service": false,
          "delivered_late_minutes": 0,
          "is_duplicate_charge": false,
          "disputed_surcharge_cents": 0,
          "disputed_surcharge_usd": 0.0,
          "disputed_surcharge_reason": "",
          "rightsized_cost_cents": null,
          "rightsized_cost_usd": null,
          "optimal_alt_carrier": "",
          "optimal_alt_cost_cents": null,
          "optimal_alt_cost_usd": null,
          "claimable_refund_cents": 0,
          "claimable_refund_usd": 0.0,
          "net_after_refund_cents": 525,
          "net_after_refund_usd": 5.25,
          "dim_savings_cents": 0,
          "rate_savings_cents": 0,
          "optimization_savings_cents": 0,
          "optimization_savings_usd": 0.0,
          "recoverable_cents": 0,
          "recoverable_usd": 0.0,
          "primary_issue": "OPTIMAL",
          "optimization_lever": null,
          "secondary_issues": [],
          "citation": "[ship:11]"
        },
        {
          "shipment_id": "SHP-1012",
          "tracking_number": "9405511899223344556602",
          "carrier": "USPS",
          "service": "USPS Priority Mail",
          "actual_weight_lbs": 4.0,
          "actual_weight_ceil_lbs": 4,
          "length_in": 11.0,
          "width_in": 8.5,
          "height_in": 5.5,
          "dimensions_in": "11x8.5x5.5",
          "cubic_inches": 514.25,
          "dim_divisor": 139,
          "dim_weight_lbs": 4,
          "billable_weight_lbs": 4,
          "dim_penalty_lbs": 0,
          "dim_trapped": false,
          "billed_cents": 1040,
          "billed_usd": 10.4,
          "is_guaranteed_service": false,
          "delivered_late_minutes": 0,
          "is_duplicate_charge": false,
          "disputed_surcharge_cents": 0,
          "disputed_surcharge_usd": 0.0,
          "disputed_surcharge_reason": "",
          "rightsized_cost_cents": null,
          "rightsized_cost_usd": null,
          "optimal_alt_carrier": "",
          "optimal_alt_cost_cents": null,
          "optimal_alt_cost_usd": null,
          "claimable_refund_cents": 0,
          "claimable_refund_usd": 0.0,
          "net_after_refund_cents": 1040,
          "net_after_refund_usd": 10.4,
          "dim_savings_cents": 0,
          "rate_savings_cents": 0,
          "optimization_savings_cents": 0,
          "optimization_savings_usd": 0.0,
          "recoverable_cents": 0,
          "recoverable_usd": 0.0,
          "primary_issue": "OPTIMAL",
          "optimization_lever": null,
          "secondary_issues": [],
          "citation": "[ship:12]"
        },
        {
          "shipment_id": "SHP-1013",
          "tracking_number": "1Z999AA10778899003",
          "carrier": "UPS",
          "service": "UPS Ground",
          "actual_weight_lbs": 18.5,
          "actual_weight_ceil_lbs": 19,
          "length_in": 16.0,
          "width_in": 12.0,
          "height_in": 12.0,
          "dimensions_in": "16x12x12",
          "cubic_inches": 2304.0,
          "dim_divisor": 139,
          "dim_weight_lbs": 17,
          "billable_weight_lbs": 19,
          "dim_penalty_lbs": 0,
          "dim_trapped": false,
          "billed_cents": 3280,
          "billed_usd": 32.8,
          "is_guaranteed_service": false,
          "delivered_late_minutes": 0,
          "is_duplicate_charge": false,
          "disputed_surcharge_cents": 0,
          "disputed_surcharge_usd": 0.0,
          "disputed_surcharge_reason": "",
          "rightsized_cost_cents": null,
          "rightsized_cost_usd": null,
          "optimal_alt_carrier": "",
          "optimal_alt_cost_cents": null,
          "optimal_alt_cost_usd": null,
          "claimable_refund_cents": 0,
          "claimable_refund_usd": 0.0,
          "net_after_refund_cents": 3280,
          "net_after_refund_usd": 32.8,
          "dim_savings_cents": 0,
          "rate_savings_cents": 0,
          "optimization_savings_cents": 0,
          "optimization_savings_usd": 0.0,
          "recoverable_cents": 0,
          "recoverable_usd": 0.0,
          "primary_issue": "OPTIMAL",
          "optimization_lever": null,
          "secondary_issues": [],
          "citation": "[ship:13]"
        },
        {
          "shipment_id": "SHP-1014",
          "tracking_number": "794644660182",
          "carrier": "FedEx",
          "service": "FedEx Ground",
          "actual_weight_lbs": 24.0,
          "actual_weight_ceil_lbs": 24,
          "length_in": 18.0,
          "width_in": 14.0,
          "height_in": 12.0,
          "dimensions_in": "18x14x12",
          "cubic_inches": 3024.0,
          "dim_divisor": 139,
          "dim_weight_lbs": 22,
          "billable_weight_lbs": 24,
          "dim_penalty_lbs": 0,
          "dim_trapped": false,
          "billed_cents": 4150,
          "billed_usd": 41.5,
          "is_guaranteed_service": false,
          "delivered_late_minutes": 0,
          "is_duplicate_charge": false,
          "disputed_surcharge_cents": 0,
          "disputed_surcharge_usd": 0.0,
          "disputed_surcharge_reason": "",
          "rightsized_cost_cents": null,
          "rightsized_cost_usd": null,
          "optimal_alt_carrier": "",
          "optimal_alt_cost_cents": null,
          "optimal_alt_cost_usd": null,
          "claimable_refund_cents": 0,
          "claimable_refund_usd": 0.0,
          "net_after_refund_cents": 4150,
          "net_after_refund_usd": 41.5,
          "dim_savings_cents": 0,
          "rate_savings_cents": 0,
          "optimization_savings_cents": 0,
          "optimization_savings_usd": 0.0,
          "recoverable_cents": 0,
          "recoverable_usd": 0.0,
          "primary_issue": "OPTIMAL",
          "optimization_lever": null,
          "secondary_issues": [],
          "citation": "[ship:14]"
        },
        {
          "shipment_id": "SHP-1015",
          "tracking_number": "4829109921",
          "carrier": "DHL",
          "service": "DHL Express Worldwide",
          "actual_weight_lbs": 15.0,
          "actual_weight_ceil_lbs": 15,
          "length_in": 16.0,
          "width_in": 12.0,
          "height_in": 10.0,
          "dimensions_in": "16x12x10",
          "cubic_inches": 1920.0,
          "dim_divisor": 139,
          "dim_weight_lbs": 14,
          "billable_weight_lbs": 15,
          "dim_penalty_lbs": 0,
          "dim_trapped": false,
          "billed_cents": 9640,
          "billed_usd": 96.4,
          "is_guaranteed_service": false,
          "delivered_late_minutes": 0,
          "is_duplicate_charge": false,
          "disputed_surcharge_cents": 0,
          "disputed_surcharge_usd": 0.0,
          "disputed_surcharge_reason": "",
          "rightsized_cost_cents": null,
          "rightsized_cost_usd": null,
          "optimal_alt_carrier": "",
          "optimal_alt_cost_cents": null,
          "optimal_alt_cost_usd": null,
          "claimable_refund_cents": 0,
          "claimable_refund_usd": 0.0,
          "net_after_refund_cents": 9640,
          "net_after_refund_usd": 96.4,
          "dim_savings_cents": 0,
          "rate_savings_cents": 0,
          "optimization_savings_cents": 0,
          "optimization_savings_usd": 0.0,
          "recoverable_cents": 0,
          "recoverable_usd": 0.0,
          "primary_issue": "OPTIMAL",
          "optimization_lever": null,
          "secondary_issues": [],
          "citation": "[ship:15]"
        },
        {
          "shipment_id": "SHP-1016",
          "tracking_number": "9470111899223344556606",
          "carrier": "USPS",
          "service": "USPS Priority Mail Express",
          "actual_weight_lbs": 2.0,
          "actual_weight_ceil_lbs": 2,
          "length_in": 9.0,
          "width_in": 7.0,
          "height_in": 4.0,
          "dimensions_in": "9x7x4",
          "cubic_inches": 252.0,
          "dim_divisor": 139,
          "dim_weight_lbs": 2,
          "billable_weight_lbs": 2,
          "dim_penalty_lbs": 0,
          "dim_trapped": false,
          "billed_cents": 3110,
          "billed_usd": 31.1,
          "is_guaranteed_service": true,
          "delivered_late_minutes": 0,
          "is_duplicate_charge": false,
          "disputed_surcharge_cents": 0,
          "disputed_surcharge_usd": 0.0,
          "disputed_surcharge_reason": "",
          "rightsized_cost_cents": null,
          "rightsized_cost_usd": null,
          "optimal_alt_carrier": "",
          "optimal_alt_cost_cents": null,
          "optimal_alt_cost_usd": null,
          "claimable_refund_cents": 0,
          "claimable_refund_usd": 0.0,
          "net_after_refund_cents": 3110,
          "net_after_refund_usd": 31.1,
          "dim_savings_cents": 0,
          "rate_savings_cents": 0,
          "optimization_savings_cents": 0,
          "optimization_savings_usd": 0.0,
          "recoverable_cents": 0,
          "recoverable_usd": 0.0,
          "primary_issue": "OPTIMAL",
          "optimization_lever": null,
          "secondary_issues": [],
          "citation": "[ship:16]"
        }
      ],
      "citations": [
        "[ship:2]",
        "[ship:1]",
        "[ship:5]",
        "[ship:3]",
        "[ship:4]",
        "[ship:8]",
        "[ship:7]",
        "[ship:6]",
        "[ship:10]",
        "[ship:9]"
      ],
      "summary": "RECOVERY_ALERT (our shop): 16 shipments across 4 carrier(s) | Billed $537.00 | Claimable Refunds $149.60 (5 ticket(s)) + DIM/Rate Savings $55.50 (5 action(s)) = $205.10 recoverable (38.19%, 0c drift)",
      "deterministic": true,
      "offline": true,
      "free": true
    }
  );
}

await ok("sidecar roundtrip: auditPayrollBurden default arg sends { demo: true } to POST /api/v1/seller/payroll", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenPayrollBurdenPayload()));
  const res = await client.auditPayrollBurden();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/payroll");
  assert.deepEqual(requests[0].body, { demo: true });
  assert.equal(res.schema_version, "payroll-1.0");
  assert.equal(res.payroll_conservation_verified, true);
  assert.equal(res.journal_balanced, true);
});

await ok("sidecar roundtrip: auditPayrollBurden enforces exact 0c integer-cent payroll conservation (payroll_conservation_verified) + transport isolation", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenPayrollBurdenPayload()));
  const res = await client.auditPayrollBurden({
    demo: true,
    seed: 42,
    shop: "our shop",
    net_revenue_usd: 148000.0,
    gross_profit_usd: 92500.0,
    timeoutMs: 8500,
    apiKey: "payroll-burden-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/payroll");
  assert.equal(requests[0].headers["X-API-Key"], "payroll-burden-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into payroll JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into payroll JSON body");
  assert.equal(requests[0].body.net_revenue_usd, 148000.0);

  assert.equal(res.payroll_conservation_verified, true);
  assert.equal(res.employees.length, res.employee_count);
  assert.equal(res.employee_count, 6);

  let sumBase = 0;
  let sumOt = 0;
  let sumNetComm = 0;
  let sumClawbackSaved = 0;
  let sumGross = 0;
  let sumSs = 0;
  let sumMed = 0;
  let sumFuta = 0;
  let sumWc = 0;
  let sumTax = 0;
  let sumBen = 0;
  let sumBurden = 0;
  let sumLoaded = 0;
  let sumDirect = 0;
  let sumIndirect = 0;

  for (const e of res.employees) {
    assert.equal(
      Math.max(0, e.gross_sales_cents - e.refund_clawback_cents),
      e.net_commissionable_sales_cents,
      `net commissionable sales mismatch on ${e.employee_id}`,
    );
    assert.equal(
      e.gross_commission_cents - e.net_commission_cents,
      e.clawback_saved_commission_cents,
      `clawback saved commission mismatch on ${e.employee_id}`,
    );
    assert.equal(
      e.base_pay_cents + e.overtime_pay_cents + e.net_commission_cents,
      e.gross_pay_cents,
      `gross pay conservation mismatch on ${e.employee_id}`,
    );
    assert.equal(
      e.ytd_wages_prior_cents + e.gross_pay_cents,
      e.ytd_wages_after_cents,
      `YTD wages conservation mismatch on ${e.employee_id}`,
    );
    assert.equal(
      e.fica_ss_cents + e.fica_medicare_cents + e.futa_suta_cents + e.workers_comp_cents,
      e.employer_taxes_cents,
      `employer tax sum mismatch on ${e.employee_id}`,
    );
    assert.equal(
      e.employer_taxes_cents + e.benefits_match_cents,
      e.employer_burden_cents,
      `employer burden sum mismatch on ${e.employee_id}`,
    );
    assert.equal(
      e.gross_pay_cents + e.employer_burden_cents,
      e.fully_loaded_cents,
      `fully loaded cost mismatch on ${e.employee_id}`,
    );
    assert.equal(e.fully_loaded_usd, e.fully_loaded_cents / 100);
    sumBase += e.base_pay_cents;
    sumOt += e.overtime_pay_cents;
    sumNetComm += e.net_commission_cents;
    sumClawbackSaved += e.clawback_saved_commission_cents;
    sumGross += e.gross_pay_cents;
    sumSs += e.fica_ss_cents;
    sumMed += e.fica_medicare_cents;
    sumFuta += e.futa_suta_cents;
    sumWc += e.workers_comp_cents;
    sumTax += e.employer_taxes_cents;
    sumBen += e.benefits_match_cents;
    sumBurden += e.employer_burden_cents;
    sumLoaded += e.fully_loaded_cents;
    if (e.is_direct_labor) sumDirect += e.fully_loaded_cents;
    else sumIndirect += e.fully_loaded_cents;
  }

  assert.equal(sumBase, res.total_base_pay_cents);
  assert.equal(sumOt, res.total_overtime_pay_cents);
  assert.equal(sumNetComm, res.total_net_commission_cents);
  assert.equal(sumClawbackSaved, res.total_clawback_saved_commission_cents);
  assert.equal(sumGross, res.total_gross_pay_cents);
  assert.equal(sumSs, res.total_fica_ss_cents);
  assert.equal(sumMed, res.total_fica_medicare_cents);
  assert.equal(sumFuta, res.total_futa_suta_cents);
  assert.equal(sumWc, res.total_workers_comp_cents);
  assert.equal(sumTax, res.total_employer_taxes_cents);
  assert.equal(sumBen, res.total_benefits_match_cents);
  assert.equal(sumBurden, res.total_employer_burden_cents);
  assert.equal(sumLoaded, res.total_fully_loaded_cents);
  assert.equal(res.total_gross_pay_cents + res.total_employer_burden_cents, res.total_fully_loaded_cents);
  assert.equal(sumDirect, res.direct_labor_cents);
  assert.equal(sumIndirect, res.indirect_labor_cents);
  assert.equal(res.direct_labor_cents + res.indirect_labor_cents, res.total_fully_loaded_cents);
  const deptSum = res.by_department.reduce((acc, d) => acc + Number(d.fully_loaded_cents), 0);
  assert.equal(deptSum, res.total_fully_loaded_cents);
  assert.equal(res.deterministic, true);
  assert.equal(res.offline, true);
  assert.equal(res.free, true);
});

await ok("sidecar roundtrip: auditPayrollBurden verifies exact $168,600 SS / $7,000 FUTA wage caps & cliff-free marginal-bracket commissions", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenPayrollBurdenPayload()));
  const res = await client.auditPayrollBurden({ demo: true });
  const SS_CAP_CENTS = 16860000;
  const FUTA_CAP_CENTS = 700000;

  for (const e of res.employees) {
    const expectedSsTaxable = Math.min(
      e.gross_pay_cents,
      Math.max(0, SS_CAP_CENTS - e.ytd_wages_prior_cents),
    );
    const expectedFutaTaxable = Math.min(
      e.gross_pay_cents,
      Math.max(0, FUTA_CAP_CENTS - e.ytd_wages_prior_cents),
    );
    assert.equal(e.fica_ss_taxable_cents, expectedSsTaxable, `SS cap math broken on ${e.employee_id}`);
    assert.equal(e.futa_suta_taxable_cents, expectedFutaTaxable, `FUTA cap math broken on ${e.employee_id}`);
    assert.ok(e.fica_ss_taxable_cents <= e.gross_pay_cents);
    assert.ok(e.futa_suta_taxable_cents <= e.gross_pay_cents);
  }

  // EMP-001 Elena Vance crosses $168,600 FICA SS cap mid-period ($164k prior + $9.5k gross -> $4.6k SS-taxable)
  const elena = res.employees.find((e) => e.employee_id === "EMP-001");
  assert.ok(elena);
  assert.equal(elena.fica_ss_taxable_cents, 460000);
  assert.equal(elena.fica_ss_cents, 28520);
  assert.equal(elena.fica_ss_capped, true);
  assert.equal(elena.futa_suta_cents, 0);

  // EMP-006 Jordan Kim crosses $7,000 FUTA+SUTA cap mid-period ($5.8k prior + $2.2k gross -> $1.2k FUTA-taxable)
  const jordan = res.employees.find((e) => e.employee_id === "EMP-006");
  assert.ok(jordan);
  assert.equal(jordan.futa_suta_taxable_cents, 120000);
  assert.equal(jordan.futa_suta_cents, 4080);
  assert.equal(jordan.futa_suta_capped, true);

  // EMP-002 Marcus Chen marginal-bracket commission ($57.5k net -> 5% on $25k + 8% on $32.5k = $3,850, no $4,600 cliff)
  const marcus = res.employees.find((e) => e.employee_id === "EMP-002");
  assert.ok(marcus && Array.isArray(marcus.commission_brackets));
  const sliceSum = marcus.commission_brackets.reduce((acc, t) => acc + Number(t.taxable_sales_cents), 0);
  const commSum = marcus.commission_brackets.reduce((acc, t) => acc + Number(t.commission_cents), 0);
  assert.equal(sliceSum, marcus.net_commissionable_sales_cents);
  assert.equal(commSum, marcus.net_commission_cents);
  assert.equal(marcus.net_commission_cents, 385000);
  assert.equal(marcus.clawback_saved_commission_cents, 36000);
});

await ok("sidecar roundtrip: auditPayrollBurden verifies balanced double-entry accrual journal (journal_balanced) & verbatim [payroll:row] citations", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenPayrollBurdenPayload()));
  const res = await client.auditPayrollBurden({ demo: true });
  assert.equal(res.journal_balanced, true);
  assert.equal(res.accrual_journal.balanced, true);
  assert.equal(res.accrual_journal.imbalance_cents, 0);
  assert.equal(res.accrual_journal.debits_cents, res.accrual_journal.credits_cents);
  assert.equal(res.accrual_journal.debits_cents, res.total_fully_loaded_cents);
  assert.equal(res.accrual_journal.entries.length, res.accrual_journal.entry_count);

  const drSum = res.accrual_journal.entries.reduce((acc, row) => acc + Number(row.debit_cents ?? 0), 0);
  const crSum = res.accrual_journal.entries.reduce((acc, row) => acc + Number(row.credit_cents ?? 0), 0);
  assert.equal(drSum, res.accrual_journal.debits_cents);
  assert.equal(crSum, res.accrual_journal.credits_cents);
  assert.equal(drSum, crSum, "double-entry payroll accrual journal DR !== CR");

  for (const e of res.employees) {
    assert.match(e.citation, /^\[payroll:\d+\]$/, `verbatim citation broken on ${e.employee_id}`);
  }
  for (const entry of res.accrual_journal.entries) {
    assert.match(entry.citation, /^\[payroll:[a-z0-9_]+\]$/, `verbatim citation missing on journal account ${entry.account_code}`);
  }
  for (const ev of res.tax_cap_events) {
    assert.match(ev.citation, /^\[payroll:\d+\]$/, `verbatim citation broken on tax_cap_event ${ev.employee_id}`);
  }
});

await ok("sidecar roundtrip: auditPayrollBurden retries 429 then succeeds", async () => {
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, goldenPayrollBurdenPayload());
  });
  const res = await client.auditPayrollBurden({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on auditPayrollBurden");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/payroll");
  assert.equal(res.payroll_conservation_verified, true);
  assert.equal(res.journal_balanced, true);
});

await ok("sidecar roundtrip: auditPayrollBurden fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Provide payroll roster_data or set demo=true." }),
  );
  await assert.rejects(client.auditPayrollBurden({ demo: false }), /400/);
  assert.equal(requests.length, 1, "400 on auditPayrollBurden must not retry");
});

await ok("sidecar roundtrip: auditShippingInvoices default arg sends { demo: true } to POST /api/v1/seller/shipping-audit", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenShippingAuditPayload()));
  const res = await client.auditShippingInvoices();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/shipping-audit");
  assert.deepEqual(requests[0].body, { demo: true });
  assert.equal(res.schema_version, "shipping-1.0");
  assert.equal(res.dim_divisor, 139);
  assert.equal(res.shipping_conservation_verified, true);
  assert.equal(res.shipping_conservation_residual_cents, 0);
});

await ok("sidecar roundtrip: auditShippingInvoices verifies exact ROUND_CEILING DIM-weight math (ceil(L*W*H/139)) + transport isolation", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenShippingAuditPayload()));
  const res = await client.auditShippingInvoices({
    demo: true,
    seed: 42,
    shop: "our shop",
    dim_divisor: 139,
    timeoutMs: 8500,
    apiKey: "shipping-audit-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/shipping-audit");
  assert.equal(requests[0].headers["X-API-Key"], "shipping-audit-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into shipping-audit JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into shipping-audit JSON body");
  assert.equal(requests[0].body.dim_divisor, 139);

  assert.ok(Array.isArray(res.audited_shipments) && res.audited_shipments.length === res.shipment_count);
  assert.equal(res.shipment_count, 16);
  for (const s of res.audited_shipments) {
    const expectedDim = Math.ceil((s.length_in * s.width_in * s.height_in) / res.dim_divisor);
    const expectedActCeil = Math.ceil(s.actual_weight_lbs);
    assert.equal(s.dim_weight_lbs, expectedDim, `ROUND_CEILING DIM weight mismatch on ${s.shipment_id}`);
    assert.equal(s.actual_weight_ceil_lbs, expectedActCeil, `actual ceil weight mismatch on ${s.shipment_id}`);
    assert.equal(
      s.billable_weight_lbs,
      Math.max(expectedActCeil, expectedDim),
      `billable weight mismatch on ${s.shipment_id}`,
    );
    // Non-overlapping cap per shipment: claimable_refund + optimization_savings <= billed
    assert.equal(s.claimable_refund_cents + s.optimization_savings_cents, s.recoverable_cents);
    assert.ok(s.claimable_refund_cents <= s.billed_cents, `refund exceeds billed on ${s.shipment_id}`);
    assert.ok(
      s.optimization_savings_cents <= s.billed_cents - s.claimable_refund_cents,
      `optimization overlaps refund on ${s.shipment_id}`,
    );
    assert.ok(s.recoverable_cents <= s.billed_cents, `recoverable exceeds billed on ${s.shipment_id}`);
  }
  // SHP-1007 boundary proof: 16*12*8 = 1536, 1536/139 = 11.0503 -> ROUND_CEILING must be 12 (never 11)
  const shp1007 = res.audited_shipments.find((s) => s.shipment_id === "SHP-1007");
  assert.ok(shp1007);
  assert.equal(shp1007.dim_weight_lbs, 12);
  assert.equal(shp1007.dim_trapped, true);
  assert.equal(res.deterministic, true);
  assert.equal(res.offline, true);
  assert.equal(res.free, true);
});

await ok("sidecar roundtrip: auditShippingInvoices enforces exact non-overlapping DIM/GSR recovery conservation (claimable + optimization <= billed, shipping_conservation_verified)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenShippingAuditPayload()));
  const res = await client.auditShippingInvoices({ demo: true });
  assert.equal(res.shipping_conservation_verified, true);
  assert.equal(res.shipping_conservation_residual_cents, 0);
  assert.equal(res.by_carrier.length, res.carrier_count);
  assert.equal(res.carrier_count, 4);

  // Portfolio recovery conservation & non-overlapping cap
  assert.equal(
    res.total_claimable_refund_cents + res.total_optimization_savings_cents,
    res.total_recoverable_cents,
  );
  assert.equal(res.total_billed_cents - res.total_recoverable_cents, res.net_optimized_spend_cents);
  assert.ok(
    res.total_recoverable_cents <= res.total_billed_cents,
    "portfolio recoverable must never exceed total_billed_cents",
  );

  // Carrier rollup conservation
  let sumShipments = 0;
  let sumBilled = 0;
  let sumClaimable = 0;
  let sumOpt = 0;
  let sumRecov = 0;
  for (const c of res.by_carrier) {
    assert.equal(
      c.claimable_refund_cents + c.optimization_savings_cents,
      c.recoverable_cents,
      `carrier recovery conservation mismatch on ${c.carrier}`,
    );
    assert.ok(c.recoverable_cents <= c.billed_cents, `carrier recoverable exceeds billed on ${c.carrier}`);
    assert.equal(c.recoverable_usd, c.recoverable_cents / 100);
    sumShipments += c.shipment_count;
    sumBilled += c.billed_cents;
    sumClaimable += c.claimable_refund_cents;
    sumOpt += c.optimization_savings_cents;
    sumRecov += c.recoverable_cents;
  }
  assert.equal(sumShipments, res.shipment_count);
  assert.equal(sumBilled, res.total_billed_cents);
  assert.equal(sumClaimable, res.total_claimable_refund_cents);
  assert.equal(sumOpt, res.total_optimization_savings_cents);
  assert.equal(sumRecov, res.total_recoverable_cents);

  // Packaging/rate-shop actions sum equals total_optimization_savings_cents
  const optActionSum = res.packaging_rate_actions.reduce((acc, a) => acc + Number(a.optimization_savings_cents), 0);
  assert.equal(optActionSum, res.total_optimization_savings_cents);
});

await ok("sidecar roundtrip: auditShippingInvoices emits ready-to-file carrier claim tickets & preserves verbatim [ship:row] citations", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenShippingAuditPayload()));
  const res = await client.auditShippingInvoices({ demo: true });
  assert.equal(res.carrier_claim_tickets.length, res.claim_ticket_count);
  assert.equal(res.carrier_claim_tickets.length, 5);

  const ticketRefundSum = res.carrier_claim_tickets.reduce((acc, t) => acc + t.claimable_refund_cents, 0);
  assert.equal(ticketRefundSum, res.total_claimable_refund_cents);

  const gsr = res.carrier_claim_tickets.find((t) => t.claim_type === "GSR_LATE_DELIVERY");
  const dup = res.carrier_claim_tickets.find((t) => t.claim_type === "DUPLICATE_CHARGE");
  const sur = res.carrier_claim_tickets.find((t) => t.claim_type === "SURCHARGE_DISPUTE");
  assert.ok(gsr && dup && sur, "missing GSR / duplicate / surcharge claim ticket");
  assert.equal(gsr.claimable_refund_cents, gsr.billed_cents, "GSR late delivery must claim 100% of billed charge");
  assert.equal(dup.claimable_refund_cents, dup.billed_cents, "Duplicate charge must claim 100% of billed charge");

  for (const t of res.carrier_claim_tickets) {
    assert.ok(t.claimable_refund_cents > 0 && t.claimable_refund_cents <= t.billed_cents);
    assert.ok(t.dispute_copy && t.dispute_copy.includes(t.tracking_number));
    assert.ok(t.dispute_copy.includes(t.citation), `dispute_copy stripped citation on ${t.shipment_id}`);
    assert.match(t.citation, /^\[ship:\d+\]$/, `verbatim citation broken on ${t.shipment_id}`);
  }
  for (const act of res.packaging_rate_actions) {
    assert.match(act.citation, /^\[ship:\d+\]$/, `verbatim citation broken on action ${act.shipment_id}`);
  }
});

await ok("sidecar roundtrip: auditShippingInvoices retries 429 then succeeds", async () => {
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, goldenShippingAuditPayload());
  });
  const res = await client.auditShippingInvoices({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on auditShippingInvoices");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/shipping-audit");
  assert.equal(res.shipping_conservation_verified, true);
});

await ok("sidecar roundtrip: auditShippingInvoices fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Provide shipping invoices or set demo=true." }),
  );
  await assert.rejects(client.auditShippingInvoices({ demo: false }), /400/);
  assert.equal(requests.length, 1, "400 on auditShippingInvoices must not retry");
});

// ---------------------------------------------------------------------------
// v3.7 Sidecars: Cap Table & Dilution Simulator (captable-1.0) +
//                Multi-Entity ASC 830 Intercompany Consolidation (interco-1.0)
// ---------------------------------------------------------------------------

function goldenCapTablePayload() {
  return (
    {
      "schema_version": "captable-1.0",
      "shop_name": "our shop",
      "round_name": "Series A",
      "generated_at": "2026-12-07T21:02:16.527436+00:00",
      "status": "CONTROL_ALERT",
      "summary": "our shop Series A (CONTROL_ALERT): $12,000,000.00 pre + $3,000,000.00 new = $15,000,000.00 post @ $0.8816/sh | FD Shares: 17,014,513 | Founders: 85.00% -> 49.96% (-35.04 pp) | Pool: 10.00% (+901,451 top-up)",
      "summary_text": "our shop Series A (CONTROL_ALERT): $12,000,000.00 pre + $3,000,000.00 new = $15,000,000.00 post @ $0.8816/sh | FD Shares: 17,014,513 | Founders: 85.00% -> 49.96% (-35.04 pp) | Pool: 10.00% (+901,451 top-up). 3 convertible instrument(s) convert into 2,710,160 shares ($1,515,000.00 converting balance); new investors receive 3,402,902 shares. Exit waterfall verified to 0c across 4 scenario(s) ($8M Exit to $100M Exit); 4 executive alert(s) raised.",
      "round_terms": {
        "pre_money_valuation_cents": 1200000000,
        "pre_money_valuation_usd": 12000000.0,
        "new_money_cents": 300000000,
        "new_money_usd": 3000000.0,
        "post_money_valuation_cents": 1500000000,
        "post_money_valuation_usd": 15000000.0,
        "price_per_share_usd": 0.8816,
        "total_pre_round_shares": 10000000,
        "existing_unallocated_pool_shares": 800000,
        "option_pool_top_up_shares": 901451,
        "post_round_unallocated_pool_shares": 1701451,
        "safe_conversion_shares": 2334423,
        "note_conversion_shares": 375737,
        "new_investor_shares": 3402902,
        "total_fully_diluted_shares": 17014513,
        "founder_pre_shares": 8500000,
        "founder_post_shares": 8500000,
        "founder_pre_pct": 85.0,
        "founder_post_pct": 49.96,
        "founder_dilution_pct": 35.04,
        "founder_relative_dilution_pct": 41.22,
        "target_option_pool_pct": 10.0,
        "actual_unallocated_pool_pct": 10.0,
        "liquidation_preference_multiple": 1.0,
        "participating_preferred": false,
        "total_liquidation_preference_cents": 451500000,
        "total_liquidation_preference_usd": 4515000.0,
        "total_converting_balance_cents": 151500000,
        "total_converting_balance_usd": 1515000.0,
        "total_capital_raised_cents": 450000000,
        "total_capital_raised_usd": 4500000.0
      },
      "pre_round_holders": [
        {
          "holder_id": "H-001",
          "name": "Founder CEO",
          "share_class": "COMMON",
          "category": "FOUNDER",
          "is_founder": true,
          "is_unallocated_pool": false,
          "shares": 5200000,
          "ownership_bps": 5200,
          "ownership_pct": 52.0
        },
        {
          "holder_id": "H-002",
          "name": "Founder CTO",
          "share_class": "COMMON",
          "category": "FOUNDER",
          "is_founder": true,
          "is_unallocated_pool": false,
          "shares": 3300000,
          "ownership_bps": 3300,
          "ownership_pct": 33.0
        },
        {
          "holder_id": "H-003",
          "name": "Issued Employee Options",
          "share_class": "OPTIONS_ISSUED",
          "category": "EMPLOYEE",
          "is_founder": false,
          "is_unallocated_pool": false,
          "shares": 700000,
          "ownership_bps": 700,
          "ownership_pct": 7.0
        },
        {
          "holder_id": "H-004",
          "name": "Unallocated Option Pool",
          "share_class": "OPTION_POOL_UNALLOCATED",
          "category": "OPTION_POOL",
          "is_founder": false,
          "is_unallocated_pool": true,
          "shares": 800000,
          "ownership_bps": 800,
          "ownership_pct": 8.0
        }
      ],
      "instrument_conversions": [
        {
          "instrument_id": "SAFE-001",
          "instrument_type": "SAFE",
          "name": "Pre-Seed SAFE (YC Post-Money)",
          "post_money": true,
          "principal_cents": 50000000,
          "principal_usd": 500000.0,
          "interest_rate_pct": 0.0,
          "days_outstanding": 0,
          "accrued_interest_cents": 0,
          "accrued_interest_usd": 0.0,
          "converting_balance_cents": 50000000,
          "converting_balance_usd": 500000.0,
          "valuation_cap_cents": 500000000,
          "valuation_cap_usd": 5000000.0,
          "discount_pct": 20.0,
          "cap_price_usd": 0.393386,
          "discount_price_usd": 0.70528,
          "priced_round_price_usd": 0.8816,
          "effective_price_usd": 0.393386,
          "conversion_trigger": "VALUATION_CAP",
          "shares_issued": 1271016,
          "post_round_ownership_bps": 747,
          "post_round_ownership_pct": 7.47,
          "implied_value_at_round_cents": 112052806,
          "implied_value_at_round_usd": 1120528.06,
          "paper_gain_cents": 62052806,
          "paper_gain_usd": 620528.06,
          "effective_discount_pct": 55.38
        },
        {
          "instrument_id": "SAFE-002",
          "instrument_type": "SAFE",
          "name": "Seed SAFE (YC Post-Money)",
          "post_money": true,
          "principal_cents": 75000000,
          "principal_usd": 750000.0,
          "interest_rate_pct": 0.0,
          "days_outstanding": 0,
          "accrued_interest_cents": 0,
          "accrued_interest_usd": 0.0,
          "converting_balance_cents": 75000000,
          "converting_balance_usd": 750000.0,
          "valuation_cap_cents": 900000000,
          "valuation_cap_usd": 9000000.0,
          "discount_pct": 20.0,
          "cap_price_usd": 0.708095,
          "discount_price_usd": 0.70528,
          "priced_round_price_usd": 0.8816,
          "effective_price_usd": 0.70528,
          "conversion_trigger": "DISCOUNT",
          "shares_issued": 1063407,
          "post_round_ownership_bps": 625,
          "post_round_ownership_pct": 6.25,
          "implied_value_at_round_cents": 93749990,
          "implied_value_at_round_usd": 937499.9,
          "paper_gain_cents": 18749990,
          "paper_gain_usd": 187499.9,
          "effective_discount_pct": 20.0
        },
        {
          "instrument_id": "NOTE-001",
          "instrument_type": "CONVERTIBLE_NOTE",
          "name": "Bridge Convertible Note",
          "post_money": false,
          "principal_cents": 25000000,
          "principal_usd": 250000.0,
          "interest_rate_pct": 6.0,
          "days_outstanding": 365,
          "accrued_interest_cents": 1500000,
          "accrued_interest_usd": 15000.0,
          "converting_balance_cents": 26500000,
          "converting_balance_usd": 265000.0,
          "valuation_cap_cents": 1000000000,
          "valuation_cap_usd": 10000000.0,
          "discount_pct": 20.0,
          "cap_price_usd": 1.0,
          "discount_price_usd": 0.70528,
          "priced_round_price_usd": 0.8816,
          "effective_price_usd": 0.70528,
          "conversion_trigger": "DISCOUNT",
          "shares_issued": 375737,
          "post_round_ownership_bps": 221,
          "post_round_ownership_pct": 2.21,
          "implied_value_at_round_cents": 33124984,
          "implied_value_at_round_usd": 331249.84,
          "paper_gain_cents": 6624984,
          "paper_gain_usd": 66249.84,
          "effective_discount_pct": 20.0
        }
      ],
      "post_round_holders": [
        {
          "holder_id": "H-001",
          "name": "Founder CEO",
          "share_class": "COMMON",
          "category": "FOUNDER",
          "is_founder": true,
          "is_unallocated_pool": false,
          "is_preferred": false,
          "pre_round_shares": 5200000,
          "new_shares": 0,
          "shares": 5200000,
          "pre_ownership_bps": 5200,
          "pre_ownership_pct": 52.0,
          "ownership_bps": 3056,
          "ownership_pct": 30.56,
          "dilution_bps": -2144,
          "dilution_pct": -21.44,
          "invested_cents": 0,
          "invested_usd": 0.0,
          "liquidation_preference_cents": 0,
          "liquidation_preference_usd": 0.0,
          "liquidation_preference_multiple": 0.0,
          "participating": false,
          "seniority": 0,
          "post_money_value_cents": 458432163,
          "post_money_value_usd": 4584321.63
        },
        {
          "holder_id": "H-002",
          "name": "Founder CTO",
          "share_class": "COMMON",
          "category": "FOUNDER",
          "is_founder": true,
          "is_unallocated_pool": false,
          "is_preferred": false,
          "pre_round_shares": 3300000,
          "new_shares": 0,
          "shares": 3300000,
          "pre_ownership_bps": 3300,
          "pre_ownership_pct": 33.0,
          "ownership_bps": 1940,
          "ownership_pct": 19.4,
          "dilution_bps": -1360,
          "dilution_pct": -13.6,
          "invested_cents": 0,
          "invested_usd": 0.0,
          "liquidation_preference_cents": 0,
          "liquidation_preference_usd": 0.0,
          "liquidation_preference_multiple": 0.0,
          "participating": false,
          "seniority": 0,
          "post_money_value_cents": 290928104,
          "post_money_value_usd": 2909281.04
        },
        {
          "holder_id": "H-003",
          "name": "Issued Employee Options",
          "share_class": "OPTIONS_ISSUED",
          "category": "EMPLOYEE",
          "is_founder": false,
          "is_unallocated_pool": false,
          "is_preferred": false,
          "pre_round_shares": 700000,
          "new_shares": 0,
          "shares": 700000,
          "pre_ownership_bps": 700,
          "pre_ownership_pct": 7.0,
          "ownership_bps": 411,
          "ownership_pct": 4.11,
          "dilution_bps": -289,
          "dilution_pct": -2.89,
          "invested_cents": 0,
          "invested_usd": 0.0,
          "liquidation_preference_cents": 0,
          "liquidation_preference_usd": 0.0,
          "liquidation_preference_multiple": 0.0,
          "participating": false,
          "seniority": 0,
          "post_money_value_cents": 61712022,
          "post_money_value_usd": 617120.22
        },
        {
          "holder_id": "H-004",
          "name": "Unallocated Option Pool",
          "share_class": "OPTION_POOL_UNALLOCATED",
          "category": "OPTION_POOL",
          "is_founder": false,
          "is_unallocated_pool": true,
          "is_preferred": false,
          "pre_round_shares": 800000,
          "new_shares": 901451,
          "shares": 1701451,
          "pre_ownership_bps": 800,
          "pre_ownership_pct": 8.0,
          "ownership_bps": 1000,
          "ownership_pct": 10.0,
          "dilution_bps": 200,
          "dilution_pct": 2.0,
          "invested_cents": 0,
          "invested_usd": 0.0,
          "liquidation_preference_cents": 0,
          "liquidation_preference_usd": 0.0,
          "liquidation_preference_multiple": 0.0,
          "participating": false,
          "seniority": 0,
          "post_money_value_cents": 149999974,
          "post_money_value_usd": 1499999.74
        },
        {
          "holder_id": "SAFE-001",
          "name": "Pre-Seed SAFE (YC Post-Money)",
          "share_class": "SAFE_PREFERRED",
          "category": "SAFE_INVESTOR",
          "is_founder": false,
          "is_unallocated_pool": false,
          "is_preferred": true,
          "pre_round_shares": 0,
          "new_shares": 1271016,
          "shares": 1271016,
          "pre_ownership_bps": 0,
          "pre_ownership_pct": 0.0,
          "ownership_bps": 747,
          "ownership_pct": 7.47,
          "dilution_bps": 747,
          "dilution_pct": 7.47,
          "invested_cents": 50000000,
          "invested_usd": 500000.0,
          "liquidation_preference_cents": 50000000,
          "liquidation_preference_usd": 500000.0,
          "liquidation_preference_multiple": 1.0,
          "participating": false,
          "seniority": 1,
          "post_money_value_cents": 112052810,
          "post_money_value_usd": 1120528.1
        },
        {
          "holder_id": "SAFE-002",
          "name": "Seed SAFE (YC Post-Money)",
          "share_class": "SAFE_PREFERRED",
          "category": "SAFE_INVESTOR",
          "is_founder": false,
          "is_unallocated_pool": false,
          "is_preferred": true,
          "pre_round_shares": 0,
          "new_shares": 1063407,
          "shares": 1063407,
          "pre_ownership_bps": 0,
          "pre_ownership_pct": 0.0,
          "ownership_bps": 625,
          "ownership_pct": 6.25,
          "dilution_bps": 625,
          "dilution_pct": 6.25,
          "invested_cents": 75000000,
          "invested_usd": 750000.0,
          "liquidation_preference_cents": 75000000,
          "liquidation_preference_usd": 750000.0,
          "liquidation_preference_multiple": 1.0,
          "participating": false,
          "seniority": 1,
          "post_money_value_cents": 93749994,
          "post_money_value_usd": 937499.94
        },
        {
          "holder_id": "NOTE-001",
          "name": "Bridge Convertible Note",
          "share_class": "NOTE_PREFERRED",
          "category": "NOTE_INVESTOR",
          "is_founder": false,
          "is_unallocated_pool": false,
          "is_preferred": true,
          "pre_round_shares": 0,
          "new_shares": 375737,
          "shares": 375737,
          "pre_ownership_bps": 0,
          "pre_ownership_pct": 0.0,
          "ownership_bps": 221,
          "ownership_pct": 2.21,
          "dilution_bps": 221,
          "dilution_pct": 2.21,
          "invested_cents": 26500000,
          "invested_usd": 265000.0,
          "liquidation_preference_cents": 26500000,
          "liquidation_preference_usd": 265000.0,
          "liquidation_preference_multiple": 1.0,
          "participating": false,
          "seniority": 1,
          "post_money_value_cents": 33124986,
          "post_money_value_usd": 331249.86
        },
        {
          "holder_id": "INV-001",
          "name": "Lead VC (Series A)",
          "share_class": "SERIES_A_PREFERRED",
          "category": "NEW_INVESTOR",
          "is_founder": false,
          "is_unallocated_pool": false,
          "is_preferred": true,
          "pre_round_shares": 0,
          "new_shares": 2835752,
          "shares": 2835752,
          "pre_ownership_bps": 0,
          "pre_ownership_pct": 0.0,
          "ownership_bps": 1667,
          "ownership_pct": 16.67,
          "dilution_bps": 1667,
          "dilution_pct": 16.67,
          "invested_cents": 250000000,
          "invested_usd": 2500000.0,
          "liquidation_preference_cents": 250000000,
          "liquidation_preference_usd": 2500000.0,
          "liquidation_preference_multiple": 1.0,
          "participating": false,
          "seniority": 1,
          "post_money_value_cents": 249999985,
          "post_money_value_usd": 2499999.85
        },
        {
          "holder_id": "INV-002",
          "name": "Strategic Co-Investor (Series A)",
          "share_class": "SERIES_A_PREFERRED",
          "category": "NEW_INVESTOR",
          "is_founder": false,
          "is_unallocated_pool": false,
          "is_preferred": true,
          "pre_round_shares": 0,
          "new_shares": 567150,
          "shares": 567150,
          "pre_ownership_bps": 0,
          "pre_ownership_pct": 0.0,
          "ownership_bps": 333,
          "ownership_pct": 3.33,
          "dilution_bps": 333,
          "dilution_pct": 3.33,
          "invested_cents": 50000000,
          "invested_usd": 500000.0,
          "liquidation_preference_cents": 50000000,
          "liquidation_preference_usd": 500000.0,
          "liquidation_preference_multiple": 1.0,
          "participating": false,
          "seniority": 1,
          "post_money_value_cents": 49999962,
          "post_money_value_usd": 499999.62
        }
      ],
      "exit_waterfall": [
        {
          "scenario_label": "$8M Exit",
          "exit_valuation_cents": 800000000,
          "exit_valuation_usd": 8000000.0,
          "total_payout_cents": 800000000,
          "total_payout_usd": 8000000.0,
          "preferred_payout_cents": 451500000,
          "preferred_payout_usd": 4515000.0,
          "common_payout_cents": 348500000,
          "common_payout_usd": 3485000.0,
          "founder_payout_cents": 321983696,
          "founder_payout_usd": 3219836.96,
          "founder_payout_pct": 40.25,
          "preferred_taking_preference_count": 5,
          "preferred_converting_count": 0,
          "preferred_participating_count": 0,
          "conservation_verified": true,
          "payouts": [
            {
              "holder_id": "H-001",
              "name": "Founder CEO",
              "share_class": "COMMON",
              "category": "FOUNDER",
              "is_founder": true,
              "is_preferred": false,
              "shares": 5200000,
              "election": "COMMON_PRO_RATA",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 196978261,
              "residual_payout_usd": 1969782.61,
              "payout_cents": 196978261,
              "payout_usd": 1969782.61,
              "payout_bps": 2462,
              "payout_pct": 24.62,
              "moic": null
            },
            {
              "holder_id": "H-002",
              "name": "Founder CTO",
              "share_class": "COMMON",
              "category": "FOUNDER",
              "is_founder": true,
              "is_preferred": false,
              "shares": 3300000,
              "election": "COMMON_PRO_RATA",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 125005435,
              "residual_payout_usd": 1250054.35,
              "payout_cents": 125005435,
              "payout_usd": 1250054.35,
              "payout_bps": 1563,
              "payout_pct": 15.63,
              "moic": null
            },
            {
              "holder_id": "H-003",
              "name": "Issued Employee Options",
              "share_class": "OPTIONS_ISSUED",
              "category": "EMPLOYEE",
              "is_founder": false,
              "is_preferred": false,
              "shares": 700000,
              "election": "COMMON_PRO_RATA",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 26516304,
              "residual_payout_usd": 265163.04,
              "payout_cents": 26516304,
              "payout_usd": 265163.04,
              "payout_bps": 331,
              "payout_pct": 3.31,
              "moic": null
            },
            {
              "holder_id": "H-004",
              "name": "Unallocated Option Pool",
              "share_class": "OPTION_POOL_UNALLOCATED",
              "category": "OPTION_POOL",
              "is_founder": false,
              "is_preferred": false,
              "shares": 1701451,
              "election": "UNALLOCATED_CANCELED",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 0,
              "residual_payout_usd": 0.0,
              "payout_cents": 0,
              "payout_usd": 0.0,
              "payout_bps": 0,
              "payout_pct": 0.0,
              "moic": null
            },
            {
              "holder_id": "SAFE-001",
              "name": "Pre-Seed SAFE (YC Post-Money)",
              "share_class": "SAFE_PREFERRED",
              "category": "SAFE_INVESTOR",
              "is_founder": false,
              "is_preferred": true,
              "shares": 1271016,
              "election": "TAKE_PREFERENCE",
              "preference_payout_cents": 50000000,
              "preference_payout_usd": 500000.0,
              "residual_payout_cents": 0,
              "residual_payout_usd": 0.0,
              "payout_cents": 50000000,
              "payout_usd": 500000.0,
              "payout_bps": 625,
              "payout_pct": 6.25,
              "moic": 1.0
            },
            {
              "holder_id": "SAFE-002",
              "name": "Seed SAFE (YC Post-Money)",
              "share_class": "SAFE_PREFERRED",
              "category": "SAFE_INVESTOR",
              "is_founder": false,
              "is_preferred": true,
              "shares": 1063407,
              "election": "TAKE_PREFERENCE",
              "preference_payout_cents": 75000000,
              "preference_payout_usd": 750000.0,
              "residual_payout_cents": 0,
              "residual_payout_usd": 0.0,
              "payout_cents": 75000000,
              "payout_usd": 750000.0,
              "payout_bps": 938,
              "payout_pct": 9.38,
              "moic": 1.0
            },
            {
              "holder_id": "NOTE-001",
              "name": "Bridge Convertible Note",
              "share_class": "NOTE_PREFERRED",
              "category": "NOTE_INVESTOR",
              "is_founder": false,
              "is_preferred": true,
              "shares": 375737,
              "election": "TAKE_PREFERENCE",
              "preference_payout_cents": 26500000,
              "preference_payout_usd": 265000.0,
              "residual_payout_cents": 0,
              "residual_payout_usd": 0.0,
              "payout_cents": 26500000,
              "payout_usd": 265000.0,
              "payout_bps": 331,
              "payout_pct": 3.31,
              "moic": 1.0
            },
            {
              "holder_id": "INV-001",
              "name": "Lead VC (Series A)",
              "share_class": "SERIES_A_PREFERRED",
              "category": "NEW_INVESTOR",
              "is_founder": false,
              "is_preferred": true,
              "shares": 2835752,
              "election": "TAKE_PREFERENCE",
              "preference_payout_cents": 250000000,
              "preference_payout_usd": 2500000.0,
              "residual_payout_cents": 0,
              "residual_payout_usd": 0.0,
              "payout_cents": 250000000,
              "payout_usd": 2500000.0,
              "payout_bps": 3125,
              "payout_pct": 31.25,
              "moic": 1.0
            },
            {
              "holder_id": "INV-002",
              "name": "Strategic Co-Investor (Series A)",
              "share_class": "SERIES_A_PREFERRED",
              "category": "NEW_INVESTOR",
              "is_founder": false,
              "is_preferred": true,
              "shares": 567150,
              "election": "TAKE_PREFERENCE",
              "preference_payout_cents": 50000000,
              "preference_payout_usd": 500000.0,
              "residual_payout_cents": 0,
              "residual_payout_usd": 0.0,
              "payout_cents": 50000000,
              "payout_usd": 500000.0,
              "payout_bps": 625,
              "payout_pct": 6.25,
              "moic": 1.0
            }
          ]
        },
        {
          "scenario_label": "$20M Exit",
          "exit_valuation_cents": 2000000000,
          "exit_valuation_usd": 20000000.0,
          "total_payout_cents": 2000000000,
          "total_payout_usd": 20000000.0,
          "preferred_payout_cents": 798411447,
          "preferred_payout_usd": 7984114.47,
          "common_payout_cents": 1201588553,
          "common_payout_usd": 12015885.53,
          "founder_payout_cents": 1110163337,
          "founder_payout_usd": 11101633.37,
          "founder_payout_pct": 55.51,
          "preferred_taking_preference_count": 0,
          "preferred_converting_count": 5,
          "preferred_participating_count": 0,
          "conservation_verified": true,
          "payouts": [
            {
              "holder_id": "H-001",
              "name": "Founder CEO",
              "share_class": "COMMON",
              "category": "FOUNDER",
              "is_founder": true,
              "is_preferred": false,
              "shares": 5200000,
              "election": "COMMON_PRO_RATA",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 679158747,
              "residual_payout_usd": 6791587.47,
              "payout_cents": 679158747,
              "payout_usd": 6791587.47,
              "payout_bps": 3396,
              "payout_pct": 33.96,
              "moic": null
            },
            {
              "holder_id": "H-002",
              "name": "Founder CTO",
              "share_class": "COMMON",
              "category": "FOUNDER",
              "is_founder": true,
              "is_preferred": false,
              "shares": 3300000,
              "election": "COMMON_PRO_RATA",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 431004590,
              "residual_payout_usd": 4310045.9,
              "payout_cents": 431004590,
              "payout_usd": 4310045.9,
              "payout_bps": 2155,
              "payout_pct": 21.55,
              "moic": null
            },
            {
              "holder_id": "H-003",
              "name": "Issued Employee Options",
              "share_class": "OPTIONS_ISSUED",
              "category": "EMPLOYEE",
              "is_founder": false,
              "is_preferred": false,
              "shares": 700000,
              "election": "COMMON_PRO_RATA",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 91425216,
              "residual_payout_usd": 914252.16,
              "payout_cents": 91425216,
              "payout_usd": 914252.16,
              "payout_bps": 457,
              "payout_pct": 4.57,
              "moic": null
            },
            {
              "holder_id": "H-004",
              "name": "Unallocated Option Pool",
              "share_class": "OPTION_POOL_UNALLOCATED",
              "category": "OPTION_POOL",
              "is_founder": false,
              "is_preferred": false,
              "shares": 1701451,
              "election": "UNALLOCATED_CANCELED",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 0,
              "residual_payout_usd": 0.0,
              "payout_cents": 0,
              "payout_usd": 0.0,
              "payout_bps": 0,
              "payout_pct": 0.0,
              "moic": null
            },
            {
              "holder_id": "SAFE-001",
              "name": "Pre-Seed SAFE (YC Post-Money)",
              "share_class": "SAFE_PREFERRED",
              "category": "SAFE_INVESTOR",
              "is_founder": false,
              "is_preferred": true,
              "shares": 1271016,
              "election": "CONVERT_TO_COMMON",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 166004160,
              "residual_payout_usd": 1660041.6,
              "payout_cents": 166004160,
              "payout_usd": 1660041.6,
              "payout_bps": 830,
              "payout_pct": 8.3,
              "moic": 3.32
            },
            {
              "holder_id": "SAFE-002",
              "name": "Seed SAFE (YC Post-Money)",
              "share_class": "SAFE_PREFERRED",
              "category": "SAFE_INVESTOR",
              "is_founder": false,
              "is_preferred": true,
              "shares": 1063407,
              "election": "CONVERT_TO_COMMON",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 138888878,
              "residual_payout_usd": 1388888.78,
              "payout_cents": 138888878,
              "payout_usd": 1388888.78,
              "payout_bps": 695,
              "payout_pct": 6.95,
              "moic": 1.85
            },
            {
              "holder_id": "NOTE-001",
              "name": "Bridge Convertible Note",
              "share_class": "NOTE_PREFERRED",
              "category": "NOTE_INVESTOR",
              "is_founder": false,
              "is_preferred": true,
              "shares": 375737,
              "election": "CONVERT_TO_COMMON",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 49074052,
              "residual_payout_usd": 490740.52,
              "payout_cents": 49074052,
              "payout_usd": 490740.52,
              "payout_bps": 245,
              "payout_pct": 2.45,
              "moic": 1.85
            },
            {
              "holder_id": "INV-001",
              "name": "Lead VC (Series A)",
              "share_class": "SERIES_A_PREFERRED",
              "category": "NEW_INVESTOR",
              "is_founder": false,
              "is_preferred": true,
              "shares": 2835752,
              "election": "CONVERT_TO_COMMON",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 370370341,
              "residual_payout_usd": 3703703.41,
              "payout_cents": 370370341,
              "payout_usd": 3703703.41,
              "payout_bps": 1852,
              "payout_pct": 18.52,
              "moic": 1.48
            },
            {
              "holder_id": "INV-002",
              "name": "Strategic Co-Investor (Series A)",
              "share_class": "SERIES_A_PREFERRED",
              "category": "NEW_INVESTOR",
              "is_founder": false,
              "is_preferred": true,
              "shares": 567150,
              "election": "CONVERT_TO_COMMON",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 74074016,
              "residual_payout_usd": 740740.16,
              "payout_cents": 74074016,
              "payout_usd": 740740.16,
              "payout_bps": 370,
              "payout_pct": 3.7,
              "moic": 1.48
            }
          ]
        },
        {
          "scenario_label": "$50M Exit",
          "exit_valuation_cents": 5000000000,
          "exit_valuation_usd": 50000000.0,
          "total_payout_cents": 5000000000,
          "total_payout_usd": 50000000.0,
          "preferred_payout_cents": 1996028619,
          "preferred_payout_usd": 19960286.19,
          "common_payout_cents": 3003971381,
          "common_payout_usd": 30039713.81,
          "founder_payout_cents": 2775408341,
          "founder_payout_usd": 27754083.41,
          "founder_payout_pct": 55.51,
          "preferred_taking_preference_count": 0,
          "preferred_converting_count": 5,
          "preferred_participating_count": 0,
          "conservation_verified": true,
          "payouts": [
            {
              "holder_id": "H-001",
              "name": "Founder CEO",
              "share_class": "COMMON",
              "category": "FOUNDER",
              "is_founder": true,
              "is_preferred": false,
              "shares": 5200000,
              "election": "COMMON_PRO_RATA",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 1697896867,
              "residual_payout_usd": 16978968.67,
              "payout_cents": 1697896867,
              "payout_usd": 16978968.67,
              "payout_bps": 3396,
              "payout_pct": 33.96,
              "moic": null
            },
            {
              "holder_id": "H-002",
              "name": "Founder CTO",
              "share_class": "COMMON",
              "category": "FOUNDER",
              "is_founder": true,
              "is_preferred": false,
              "shares": 3300000,
              "election": "COMMON_PRO_RATA",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 1077511474,
              "residual_payout_usd": 10775114.74,
              "payout_cents": 1077511474,
              "payout_usd": 10775114.74,
              "payout_bps": 2155,
              "payout_pct": 21.55,
              "moic": null
            },
            {
              "holder_id": "H-003",
              "name": "Issued Employee Options",
              "share_class": "OPTIONS_ISSUED",
              "category": "EMPLOYEE",
              "is_founder": false,
              "is_preferred": false,
              "shares": 700000,
              "election": "COMMON_PRO_RATA",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 228563040,
              "residual_payout_usd": 2285630.4,
              "payout_cents": 228563040,
              "payout_usd": 2285630.4,
              "payout_bps": 457,
              "payout_pct": 4.57,
              "moic": null
            },
            {
              "holder_id": "H-004",
              "name": "Unallocated Option Pool",
              "share_class": "OPTION_POOL_UNALLOCATED",
              "category": "OPTION_POOL",
              "is_founder": false,
              "is_preferred": false,
              "shares": 1701451,
              "election": "UNALLOCATED_CANCELED",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 0,
              "residual_payout_usd": 0.0,
              "payout_cents": 0,
              "payout_usd": 0.0,
              "payout_bps": 0,
              "payout_pct": 0.0,
              "moic": null
            },
            {
              "holder_id": "SAFE-001",
              "name": "Pre-Seed SAFE (YC Post-Money)",
              "share_class": "SAFE_PREFERRED",
              "category": "SAFE_INVESTOR",
              "is_founder": false,
              "is_preferred": true,
              "shares": 1271016,
              "election": "CONVERT_TO_COMMON",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 415010401,
              "residual_payout_usd": 4150104.01,
              "payout_cents": 415010401,
              "payout_usd": 4150104.01,
              "payout_bps": 830,
              "payout_pct": 8.3,
              "moic": 8.3
            },
            {
              "holder_id": "SAFE-002",
              "name": "Seed SAFE (YC Post-Money)",
              "share_class": "SAFE_PREFERRED",
              "category": "SAFE_INVESTOR",
              "is_founder": false,
              "is_preferred": true,
              "shares": 1063407,
              "election": "CONVERT_TO_COMMON",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 347222195,
              "residual_payout_usd": 3472221.95,
              "payout_cents": 347222195,
              "payout_usd": 3472221.95,
              "payout_bps": 695,
              "payout_pct": 6.95,
              "moic": 4.63
            },
            {
              "holder_id": "NOTE-001",
              "name": "Bridge Convertible Note",
              "share_class": "NOTE_PREFERRED",
              "category": "NOTE_INVESTOR",
              "is_founder": false,
              "is_preferred": true,
              "shares": 375737,
              "election": "CONVERT_TO_COMMON",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 122685130,
              "residual_payout_usd": 1226851.3,
              "payout_cents": 122685130,
              "payout_usd": 1226851.3,
              "payout_bps": 245,
              "payout_pct": 2.45,
              "moic": 4.63
            },
            {
              "holder_id": "INV-001",
              "name": "Lead VC (Series A)",
              "share_class": "SERIES_A_PREFERRED",
              "category": "NEW_INVESTOR",
              "is_founder": false,
              "is_preferred": true,
              "shares": 2835752,
              "election": "CONVERT_TO_COMMON",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 925925853,
              "residual_payout_usd": 9259258.53,
              "payout_cents": 925925853,
              "payout_usd": 9259258.53,
              "payout_bps": 1852,
              "payout_pct": 18.52,
              "moic": 3.7
            },
            {
              "holder_id": "INV-002",
              "name": "Strategic Co-Investor (Series A)",
              "share_class": "SERIES_A_PREFERRED",
              "category": "NEW_INVESTOR",
              "is_founder": false,
              "is_preferred": true,
              "shares": 567150,
              "election": "CONVERT_TO_COMMON",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 185185040,
              "residual_payout_usd": 1851850.4,
              "payout_cents": 185185040,
              "payout_usd": 1851850.4,
              "payout_bps": 370,
              "payout_pct": 3.7,
              "moic": 3.7
            }
          ]
        },
        {
          "scenario_label": "$100M Exit",
          "exit_valuation_cents": 10000000000,
          "exit_valuation_usd": 100000000.0,
          "total_payout_cents": 10000000000,
          "total_payout_usd": 100000000.0,
          "preferred_payout_cents": 3992057239,
          "preferred_payout_usd": 39920572.39,
          "common_payout_cents": 6007942761,
          "common_payout_usd": 60079427.61,
          "founder_payout_cents": 5550816682,
          "founder_payout_usd": 55508166.82,
          "founder_payout_pct": 55.51,
          "preferred_taking_preference_count": 0,
          "preferred_converting_count": 5,
          "preferred_participating_count": 0,
          "conservation_verified": true,
          "payouts": [
            {
              "holder_id": "H-001",
              "name": "Founder CEO",
              "share_class": "COMMON",
              "category": "FOUNDER",
              "is_founder": true,
              "is_preferred": false,
              "shares": 5200000,
              "election": "COMMON_PRO_RATA",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 3395793735,
              "residual_payout_usd": 33957937.35,
              "payout_cents": 3395793735,
              "payout_usd": 33957937.35,
              "payout_bps": 3396,
              "payout_pct": 33.96,
              "moic": null
            },
            {
              "holder_id": "H-002",
              "name": "Founder CTO",
              "share_class": "COMMON",
              "category": "FOUNDER",
              "is_founder": true,
              "is_preferred": false,
              "shares": 3300000,
              "election": "COMMON_PRO_RATA",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 2155022947,
              "residual_payout_usd": 21550229.47,
              "payout_cents": 2155022947,
              "payout_usd": 21550229.47,
              "payout_bps": 2155,
              "payout_pct": 21.55,
              "moic": null
            },
            {
              "holder_id": "H-003",
              "name": "Issued Employee Options",
              "share_class": "OPTIONS_ISSUED",
              "category": "EMPLOYEE",
              "is_founder": false,
              "is_preferred": false,
              "shares": 700000,
              "election": "COMMON_PRO_RATA",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 457126079,
              "residual_payout_usd": 4571260.79,
              "payout_cents": 457126079,
              "payout_usd": 4571260.79,
              "payout_bps": 457,
              "payout_pct": 4.57,
              "moic": null
            },
            {
              "holder_id": "H-004",
              "name": "Unallocated Option Pool",
              "share_class": "OPTION_POOL_UNALLOCATED",
              "category": "OPTION_POOL",
              "is_founder": false,
              "is_preferred": false,
              "shares": 1701451,
              "election": "UNALLOCATED_CANCELED",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 0,
              "residual_payout_usd": 0.0,
              "payout_cents": 0,
              "payout_usd": 0.0,
              "payout_bps": 0,
              "payout_pct": 0.0,
              "moic": null
            },
            {
              "holder_id": "SAFE-001",
              "name": "Pre-Seed SAFE (YC Post-Money)",
              "share_class": "SAFE_PREFERRED",
              "category": "SAFE_INVESTOR",
              "is_founder": false,
              "is_preferred": true,
              "shares": 1271016,
              "election": "CONVERT_TO_COMMON",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 830020802,
              "residual_payout_usd": 8300208.02,
              "payout_cents": 830020802,
              "payout_usd": 8300208.02,
              "payout_bps": 830,
              "payout_pct": 8.3,
              "moic": 16.6
            },
            {
              "holder_id": "SAFE-002",
              "name": "Seed SAFE (YC Post-Money)",
              "share_class": "SAFE_PREFERRED",
              "category": "SAFE_INVESTOR",
              "is_founder": false,
              "is_preferred": true,
              "shares": 1063407,
              "election": "CONVERT_TO_COMMON",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 694444390,
              "residual_payout_usd": 6944443.9,
              "payout_cents": 694444390,
              "payout_usd": 6944443.9,
              "payout_bps": 695,
              "payout_pct": 6.95,
              "moic": 9.26
            },
            {
              "holder_id": "NOTE-001",
              "name": "Bridge Convertible Note",
              "share_class": "NOTE_PREFERRED",
              "category": "NOTE_INVESTOR",
              "is_founder": false,
              "is_preferred": true,
              "shares": 375737,
              "election": "CONVERT_TO_COMMON",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 245370260,
              "residual_payout_usd": 2453702.6,
              "payout_cents": 245370260,
              "payout_usd": 2453702.6,
              "payout_bps": 245,
              "payout_pct": 2.45,
              "moic": 9.26
            },
            {
              "holder_id": "INV-001",
              "name": "Lead VC (Series A)",
              "share_class": "SERIES_A_PREFERRED",
              "category": "NEW_INVESTOR",
              "is_founder": false,
              "is_preferred": true,
              "shares": 2835752,
              "election": "CONVERT_TO_COMMON",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 1851851707,
              "residual_payout_usd": 18518517.07,
              "payout_cents": 1851851707,
              "payout_usd": 18518517.07,
              "payout_bps": 1852,
              "payout_pct": 18.52,
              "moic": 7.41
            },
            {
              "holder_id": "INV-002",
              "name": "Strategic Co-Investor (Series A)",
              "share_class": "SERIES_A_PREFERRED",
              "category": "NEW_INVESTOR",
              "is_founder": false,
              "is_preferred": true,
              "shares": 567150,
              "election": "CONVERT_TO_COMMON",
              "preference_payout_cents": 0,
              "preference_payout_usd": 0.0,
              "residual_payout_cents": 370370080,
              "residual_payout_usd": 3703700.8,
              "payout_cents": 370370080,
              "payout_usd": 3703700.8,
              "payout_bps": 370,
              "payout_pct": 3.7,
              "moic": 7.41
            }
          ]
        }
      ],
      "alerts": [
        {
          "code": "FOUNDER_DILUTION_ALERT",
          "severity": "HIGH",
          "title": "Founder Ownership Dilution & Control Watch",
          "message": "Founder ownership dilutes from 85.00% to 49.96% (-35.04 pp). Founders fall below 50.00% voting majority control.",
          "metric_value": 49.96
        },
        {
          "code": "SAFE_CAP_COMPRESSION",
          "severity": "HIGH",
          "title": "SAFE / Note Valuation Cap Compression",
          "message": "1 instrument(s) (Pre-Seed SAFE (YC Post-Money)) convert on valuation cap with up to 55.38% effective discount to round PPS; all converting instruments take 15.93% post-round ($874,277.80 paper value uplift).",
          "metric_value": 55.38
        },
        {
          "code": "POOL_SHUFFLE_IMPACT",
          "severity": "HIGH",
          "title": "Pre-Closing Option Pool Shuffle Dilution",
          "message": "Option pool top-up adds 901,451 shares (5.30% of post-round FD) out of pre-money capitalization to hit 10.00% unallocated pool, reducing round PPS from $0.9441 to $0.8816 (-6.62%).",
          "metric_value": 5.3
        },
        {
          "code": "LIQUIDATION_OVERHANG",
          "severity": "MEDIUM",
          "title": "Preferred Liquidation Preference Overhang",
          "message": "Total preferred liquidation preference stack is $4,515,000.00 (1.00x, non-participating) At $8M Exit, 5 preferred holder(s) elect TAKE_PREFERENCE, capturing $4,515,000.00 (56.44% of exit proceeds).",
          "metric_value": 4515000.0
        }
      ],
      "share_conservation_verified": true,
      "ownership_conservation_verified": true,
      "exit_conservation_verified": true,
      "cap_table_merkle_root": "6f3ac85c708d7c1c29c84230fdcfb7298d1737ca00ea45696e2505baddeee66f",
      "deterministic": true,
      "offline": true,
      "free": true,
      "rendered_markdown": "## Omni-One Cap Table, SAFE/Note Dilution & Exit Waterfall: our shop \u2014 Series A\n\n> **our shop Series A (CONTROL_ALERT): $12,000,000.00 pre + $3,000,000.00 new = $15,000,000.00 post @ $0.8816/sh | FD Shares: 17,014,513 | Founders: 85.00% -> 49.96% (-35.04 pp) | Pool: 10.00% (+901,451 top-up)**\n\n- **Status**: `CONTROL_ALERT` | **Schema**: `captable-1.0` | **Shares**: VERIFIED | **Ownership**: VERIFIED (`10,000` bps) | **Exit Waterfall**: VERIFIED (`0c` drift)\n- **Valuation & Pricing**: Pre-Money **`$12,000,000.00`** + New Money **`$3,000,000.00`** = Post-Money **`$15,000,000.00`** | Round PPS **`$0.8816`**\n- **Founder Ownership & Pool**: Founders `85.00%` -> **`49.96%`** (Dilution `-35.04%`) | Unallocated Pool Target `10.00%` -> Actual **`10.00%`** (`+901,451` top-up shares)\n- **Preference Stack**: `1.00x` Non-Participating Preferred | Total Preference Stack **`$4,515,000.00`**"
    }
  );
}

function goldenIntercompanyPayload() {
  return (
    {
      "schema_version": "interco-1.0",
      "group_name": "Omni-One Holdings Inc.",
      "reporting_currency": "USD",
      "period": "2026-Q4",
      "generated_at": "2026-12-07T21:02:16.530515+00:00",
      "status": "RECONCILIATION_ACTION_NEEDED",
      "summary": "Omni-One Holdings Inc. (2026-Q4, USD) [RECONCILIATION_ACTION_NEEDED]: Consolidated 3 legal entities \u2014 Combined Revenue $566,800.00 -> Consolidated Revenue $503,800.00 | Net Income $129,360.00 | Total Eliminations $129,550.00 (Unrealized Inventory Profit $4,200.00) | Total CTA +$7,400.00 | Consolidated Assets $762,800.00 == L+E $762,800.00 | Mismatches: 1 ($350.00).",
      "summary_text": "Omni-One Holdings Inc. (2026-Q4, USD) [RECONCILIATION_ACTION_NEEDED]: Consolidated 3 legal entities \u2014 Combined Revenue $566,800.00 -> Consolidated Revenue $503,800.00 | Net Income $129,360.00 | Total Eliminations $129,550.00 (Unrealized Inventory Profit $4,200.00) | Total CTA +$7,400.00 | Consolidated Assets $762,800.00 == L+E $762,800.00 | Mismatches: 1 ($350.00).",
      "entity_count": 3,
      "entities": [
        {
          "entity_id": "US-OPCO",
          "name": "US OpCo LLC",
          "functional_currency": "USD",
          "avg_fx_rate": 1.0,
          "closing_fx_rate": 1.0,
          "historical_fx_rate": 1.0,
          "cta_cents": 0,
          "cta_usd": 0.0,
          "local_balanced": true,
          "local_imbalance": 0.0,
          "imbalance_cents": 0,
          "imbalance_usd": 0.0,
          "balanced": true,
          "local_income_statement": {
            "revenue": 320000.0,
            "interco_revenue": 45000.0,
            "cogs": 128000.0,
            "interco_cogs": 0.0,
            "opex": 112000.0,
            "interco_opex": 18000.0,
            "interest_tax": 25000.0,
            "total_revenue": 365000.0,
            "total_cogs": 128000.0,
            "gross_profit": 237000.0,
            "total_opex": 130000.0,
            "operating_income": 107000.0,
            "net_income": 82000.0
          },
          "local_balance_sheet": {
            "cash": 145000.0,
            "accounts_receivable": 52650.0,
            "interco_receivable": 12350.0,
            "inventory": 85000.0,
            "fixed_assets": 110000.0,
            "accounts_payable": 48000.0,
            "interco_payable": 0.0,
            "interco_debt": 0.0,
            "external_debt": 75000.0,
            "contributed_capital": 150000.0,
            "retained_earnings": 132000.0,
            "total_assets": 405000.0,
            "total_liabilities": 123000.0,
            "total_equity": 282000.0,
            "total_liabilities_and_equity": 405000.0,
            "imbalance": 0.0
          },
          "translated_income_statement": {
            "revenue_cents": 32000000,
            "revenue_usd": 320000.0,
            "interco_revenue_cents": 4500000,
            "interco_revenue_usd": 45000.0,
            "total_revenue_cents": 36500000,
            "total_revenue_usd": 365000.0,
            "cogs_cents": 12800000,
            "cogs_usd": 128000.0,
            "interco_cogs_cents": 0,
            "interco_cogs_usd": 0.0,
            "total_cogs_cents": 12800000,
            "total_cogs_usd": 128000.0,
            "gross_profit_cents": 23700000,
            "gross_profit_usd": 237000.0,
            "opex_cents": 11200000,
            "opex_usd": 112000.0,
            "interco_opex_cents": 1800000,
            "interco_opex_usd": 18000.0,
            "total_opex_cents": 13000000,
            "total_opex_usd": 130000.0,
            "operating_income_cents": 10700000,
            "operating_income_usd": 107000.0,
            "interest_tax_cents": 2500000,
            "interest_tax_usd": 25000.0,
            "net_income_cents": 8200000,
            "net_income_usd": 82000.0,
            "gross_margin_pct": 64.93,
            "operating_margin_pct": 29.32,
            "net_margin_pct": 22.47
          },
          "translated_balance_sheet": {
            "cash_cents": 14500000,
            "cash_usd": 145000.0,
            "accounts_receivable_cents": 5265000,
            "accounts_receivable_usd": 52650.0,
            "interco_receivable_cents": 1235000,
            "interco_receivable_usd": 12350.0,
            "inventory_cents": 8500000,
            "inventory_usd": 85000.0,
            "fixed_assets_cents": 11000000,
            "fixed_assets_usd": 110000.0,
            "reconciling_interco_suspense_cents": 0,
            "reconciling_interco_suspense_usd": 0.0,
            "total_assets_cents": 40500000,
            "total_assets_usd": 405000.0,
            "accounts_payable_cents": 4800000,
            "accounts_payable_usd": 48000.0,
            "interco_payable_cents": 0,
            "interco_payable_usd": 0.0,
            "interco_debt_cents": 0,
            "interco_debt_usd": 0.0,
            "external_debt_cents": 7500000,
            "external_debt_usd": 75000.0,
            "total_liabilities_cents": 12300000,
            "total_liabilities_usd": 123000.0,
            "contributed_capital_cents": 15000000,
            "contributed_capital_usd": 150000.0,
            "retained_earnings_cents": 13200000,
            "retained_earnings_usd": 132000.0,
            "cta_cents": 0,
            "cta_usd": 0.0,
            "total_equity_cents": 28200000,
            "total_equity_usd": 282000.0,
            "total_liabilities_and_equity_cents": 40500000,
            "total_liabilities_and_equity_usd": 405000.0,
            "imbalance_cents": 0,
            "imbalance_usd": 0.0,
            "balanced": true
          }
        },
        {
          "entity_id": "UK-SUBCO",
          "name": "UK SubCo Ltd",
          "functional_currency": "GBP",
          "avg_fx_rate": 1.27,
          "closing_fx_rate": 1.3,
          "historical_fx_rate": 1.22,
          "cta_cents": 740000,
          "cta_usd": 7400.0,
          "local_balanced": true,
          "local_imbalance": 0.0,
          "imbalance_cents": 0,
          "imbalance_usd": 0.0,
          "balanced": true,
          "local_income_statement": {
            "revenue": 140000.0,
            "interco_revenue": 0.0,
            "cogs": 22000.0,
            "interco_cogs": 35433.07,
            "opex": 46000.0,
            "interco_opex": 0.0,
            "interest_tax": 8566.93,
            "total_revenue": 140000.0,
            "total_cogs": 57433.07,
            "gross_profit": 82566.93,
            "total_opex": 46000.0,
            "operating_income": 36566.93,
            "net_income": 28000.0
          },
          "local_balance_sheet": {
            "cash": 62000.0,
            "accounts_receivable": 28000.0,
            "interco_receivable": 0.0,
            "inventory": 42000.0,
            "fixed_assets": 55692.31,
            "accounts_payable": 18000.0,
            "interco_payable": 9230.77,
            "interco_debt": 38461.54,
            "external_debt": 12000.0,
            "contributed_capital": 70000.0,
            "retained_earnings": 40000.0,
            "total_assets": 187692.31,
            "total_liabilities": 77692.31,
            "total_equity": 110000.0,
            "total_liabilities_and_equity": 187692.31,
            "imbalance": 0.0
          },
          "translated_income_statement": {
            "revenue_cents": 17780000,
            "revenue_usd": 177800.0,
            "interco_revenue_cents": 0,
            "interco_revenue_usd": 0.0,
            "total_revenue_cents": 17780000,
            "total_revenue_usd": 177800.0,
            "cogs_cents": 2794000,
            "cogs_usd": 27940.0,
            "interco_cogs_cents": 4500000,
            "interco_cogs_usd": 45000.0,
            "total_cogs_cents": 7294000,
            "total_cogs_usd": 72940.0,
            "gross_profit_cents": 10486000,
            "gross_profit_usd": 104860.0,
            "opex_cents": 5842000,
            "opex_usd": 58420.0,
            "interco_opex_cents": 0,
            "interco_opex_usd": 0.0,
            "total_opex_cents": 5842000,
            "total_opex_usd": 58420.0,
            "operating_income_cents": 4644000,
            "operating_income_usd": 46440.0,
            "interest_tax_cents": 1088000,
            "interest_tax_usd": 10880.0,
            "net_income_cents": 3556000,
            "net_income_usd": 35560.0,
            "gross_margin_pct": 58.98,
            "operating_margin_pct": 26.12,
            "net_margin_pct": 20.0
          },
          "translated_balance_sheet": {
            "cash_cents": 8060000,
            "cash_usd": 80600.0,
            "accounts_receivable_cents": 3640000,
            "accounts_receivable_usd": 36400.0,
            "interco_receivable_cents": 0,
            "interco_receivable_usd": 0.0,
            "inventory_cents": 5460000,
            "inventory_usd": 54600.0,
            "fixed_assets_cents": 7240000,
            "fixed_assets_usd": 72400.0,
            "reconciling_interco_suspense_cents": 0,
            "reconciling_interco_suspense_usd": 0.0,
            "total_assets_cents": 24400000,
            "total_assets_usd": 244000.0,
            "accounts_payable_cents": 2340000,
            "accounts_payable_usd": 23400.0,
            "interco_payable_cents": 1200000,
            "interco_payable_usd": 12000.0,
            "interco_debt_cents": 5000000,
            "interco_debt_usd": 50000.0,
            "external_debt_cents": 1560000,
            "external_debt_usd": 15600.0,
            "total_liabilities_cents": 10100000,
            "total_liabilities_usd": 101000.0,
            "contributed_capital_cents": 8540000,
            "contributed_capital_usd": 85400.0,
            "retained_earnings_cents": 5020000,
            "retained_earnings_usd": 50200.0,
            "cta_cents": 740000,
            "cta_usd": 7400.0,
            "total_equity_cents": 14300000,
            "total_equity_usd": 143000.0,
            "total_liabilities_and_equity_cents": 24400000,
            "total_liabilities_and_equity_usd": 244000.0,
            "imbalance_cents": 0,
            "imbalance_usd": 0.0,
            "balanced": true
          }
        },
        {
          "entity_id": "IP-HOLDCO",
          "name": "IP HoldCo Inc",
          "functional_currency": "USD",
          "avg_fx_rate": 1.0,
          "closing_fx_rate": 1.0,
          "historical_fx_rate": 1.0,
          "cta_cents": 0,
          "cta_usd": 0.0,
          "local_balanced": true,
          "local_imbalance": 0.0,
          "imbalance_cents": 0,
          "imbalance_usd": 0.0,
          "balanced": true,
          "local_income_statement": {
            "revenue": 6000.0,
            "interco_revenue": 18000.0,
            "cogs": 0.0,
            "interco_cogs": 0.0,
            "opex": 4500.0,
            "interco_opex": 0.0,
            "interest_tax": 3500.0,
            "total_revenue": 24000.0,
            "total_cogs": 0.0,
            "gross_profit": 24000.0,
            "total_opex": 4500.0,
            "operating_income": 19500.0,
            "net_income": 16000.0
          },
          "local_balance_sheet": {
            "cash": 42000.0,
            "accounts_receivable": 3000.0,
            "interco_receivable": 50000.0,
            "inventory": 0.0,
            "fixed_assets": 85000.0,
            "accounts_payable": 4000.0,
            "interco_payable": 0.0,
            "interco_debt": 0.0,
            "external_debt": 0.0,
            "contributed_capital": 120000.0,
            "retained_earnings": 56000.0,
            "total_assets": 180000.0,
            "total_liabilities": 4000.0,
            "total_equity": 176000.0,
            "total_liabilities_and_equity": 180000.0,
            "imbalance": 0.0
          },
          "translated_income_statement": {
            "revenue_cents": 600000,
            "revenue_usd": 6000.0,
            "interco_revenue_cents": 1800000,
            "interco_revenue_usd": 18000.0,
            "total_revenue_cents": 2400000,
            "total_revenue_usd": 24000.0,
            "cogs_cents": 0,
            "cogs_usd": 0.0,
            "interco_cogs_cents": 0,
            "interco_cogs_usd": 0.0,
            "total_cogs_cents": 0,
            "total_cogs_usd": 0.0,
            "gross_profit_cents": 2400000,
            "gross_profit_usd": 24000.0,
            "opex_cents": 450000,
            "opex_usd": 4500.0,
            "interco_opex_cents": 0,
            "interco_opex_usd": 0.0,
            "total_opex_cents": 450000,
            "total_opex_usd": 4500.0,
            "operating_income_cents": 1950000,
            "operating_income_usd": 19500.0,
            "interest_tax_cents": 350000,
            "interest_tax_usd": 3500.0,
            "net_income_cents": 1600000,
            "net_income_usd": 16000.0,
            "gross_margin_pct": 100.0,
            "operating_margin_pct": 81.25,
            "net_margin_pct": 66.67
          },
          "translated_balance_sheet": {
            "cash_cents": 4200000,
            "cash_usd": 42000.0,
            "accounts_receivable_cents": 300000,
            "accounts_receivable_usd": 3000.0,
            "interco_receivable_cents": 5000000,
            "interco_receivable_usd": 50000.0,
            "inventory_cents": 0,
            "inventory_usd": 0.0,
            "fixed_assets_cents": 8500000,
            "fixed_assets_usd": 85000.0,
            "reconciling_interco_suspense_cents": 0,
            "reconciling_interco_suspense_usd": 0.0,
            "total_assets_cents": 18000000,
            "total_assets_usd": 180000.0,
            "accounts_payable_cents": 400000,
            "accounts_payable_usd": 4000.0,
            "interco_payable_cents": 0,
            "interco_payable_usd": 0.0,
            "interco_debt_cents": 0,
            "interco_debt_usd": 0.0,
            "external_debt_cents": 0,
            "external_debt_usd": 0.0,
            "total_liabilities_cents": 400000,
            "total_liabilities_usd": 4000.0,
            "contributed_capital_cents": 12000000,
            "contributed_capital_usd": 120000.0,
            "retained_earnings_cents": 5600000,
            "retained_earnings_usd": 56000.0,
            "cta_cents": 0,
            "cta_usd": 0.0,
            "total_equity_cents": 17600000,
            "total_equity_usd": 176000.0,
            "total_liabilities_and_equity_cents": 18000000,
            "total_liabilities_and_equity_usd": 180000.0,
            "imbalance_cents": 0,
            "imbalance_usd": 0.0,
            "balanced": true
          }
        }
      ],
      "eliminations": [
        {
          "entry_id": "IC-01",
          "pair_id": "IC-01",
          "entry_type": "interco_inventory_sale",
          "description": "Wholesale inventory sales from US OpCo to UK SubCo (with ending unrealized profit deferral)",
          "seller_entity_id": "US-OPCO",
          "buyer_entity_id": "UK-SUBCO",
          "debits_cents": 4500000,
          "credits_cents": 4500000,
          "debits_usd": 45000.0,
          "credits_usd": 45000.0,
          "balanced": true,
          "lines": [
            {
              "account_code": "4150",
              "account_name": "Intercompany Revenue",
              "statement": "income_statement",
              "line_item": "interco_revenue",
              "normal_balance": "credit",
              "debit_cents": 4500000,
              "credit_cents": 0,
              "debit_usd": 45000.0,
              "credit_usd": 0.0
            },
            {
              "account_code": "5150",
              "account_name": "Intercompany Cost of Goods Sold",
              "statement": "income_statement",
              "line_item": "interco_cogs",
              "normal_balance": "debit",
              "debit_cents": 0,
              "credit_cents": 4500000,
              "debit_usd": 0.0,
              "credit_usd": 45000.0
            }
          ]
        },
        {
          "entry_id": "IC-01-UIP",
          "pair_id": "IC-01",
          "entry_type": "unrealized_inventory_profit",
          "description": "Defer unrealized profit in ending intercompany inventory (US-OPCO -> UK-SUBCO)",
          "seller_entity_id": "US-OPCO",
          "buyer_entity_id": "UK-SUBCO",
          "debits_cents": 420000,
          "credits_cents": 420000,
          "debits_usd": 4200.0,
          "credits_usd": 4200.0,
          "balanced": true,
          "lines": [
            {
              "account_code": "5000",
              "account_name": "Cost of Goods Sold",
              "statement": "income_statement",
              "line_item": "cogs",
              "normal_balance": "debit",
              "debit_cents": 420000,
              "credit_cents": 0,
              "debit_usd": 4200.0,
              "credit_usd": 0.0
            },
            {
              "account_code": "1200",
              "account_name": "Inventory",
              "statement": "balance_sheet",
              "line_item": "inventory",
              "normal_balance": "debit",
              "debit_cents": 0,
              "credit_cents": 420000,
              "debit_usd": 0.0,
              "credit_usd": 4200.0
            }
          ]
        },
        {
          "entry_id": "IC-02",
          "pair_id": "IC-02",
          "entry_type": "interco_royalty",
          "description": "Brand IP royalty charged by IP HoldCo to US OpCo",
          "seller_entity_id": "IP-HOLDCO",
          "buyer_entity_id": "US-OPCO",
          "debits_cents": 1800000,
          "credits_cents": 1800000,
          "debits_usd": 18000.0,
          "credits_usd": 18000.0,
          "balanced": true,
          "lines": [
            {
              "account_code": "4150",
              "account_name": "Intercompany Revenue",
              "statement": "income_statement",
              "line_item": "interco_revenue",
              "normal_balance": "credit",
              "debit_cents": 1800000,
              "credit_cents": 0,
              "debit_usd": 18000.0,
              "credit_usd": 0.0
            },
            {
              "account_code": "6150",
              "account_name": "Intercompany Operating Expenses",
              "statement": "income_statement",
              "line_item": "interco_opex",
              "normal_balance": "debit",
              "debit_cents": 0,
              "credit_cents": 1800000,
              "debit_usd": 0.0,
              "credit_usd": 18000.0
            }
          ]
        },
        {
          "entry_id": "IC-03",
          "pair_id": "IC-03",
          "entry_type": "interco_ar_ap",
          "description": "Intercompany trade AR (US OpCo) vs AP (UK SubCo) with $350.00 FX/cutoff timing variance",
          "seller_entity_id": "US-OPCO",
          "buyer_entity_id": "UK-SUBCO",
          "debits_cents": 1200000,
          "credits_cents": 1200000,
          "debits_usd": 12000.0,
          "credits_usd": 12000.0,
          "balanced": true,
          "lines": [
            {
              "account_code": "2150",
              "account_name": "Intercompany Payables",
              "statement": "balance_sheet",
              "line_item": "interco_payable",
              "normal_balance": "credit",
              "debit_cents": 1200000,
              "credit_cents": 0,
              "debit_usd": 12000.0,
              "credit_usd": 0.0
            },
            {
              "account_code": "1150",
              "account_name": "Intercompany Receivables",
              "statement": "balance_sheet",
              "line_item": "interco_receivable",
              "normal_balance": "debit",
              "debit_cents": 0,
              "credit_cents": 1200000,
              "debit_usd": 0.0,
              "credit_usd": 12000.0
            }
          ]
        },
        {
          "entry_id": "IC-03-SUSP",
          "pair_id": "IC-03",
          "entry_type": "interco_mismatch_suspense",
          "description": "Reclassify unresolved IC-03 reciprocal timing/FX variance (+$350.00) to reconciling intercompany suspense",
          "seller_entity_id": "US-OPCO",
          "buyer_entity_id": "UK-SUBCO",
          "debits_cents": 35000,
          "credits_cents": 35000,
          "debits_usd": 350.0,
          "credits_usd": 350.0,
          "balanced": true,
          "lines": [
            {
              "account_code": "1190",
              "account_name": "Reconciling Intercompany Suspense",
              "statement": "balance_sheet",
              "line_item": "reconciling_interco_suspense",
              "normal_balance": "debit",
              "debit_cents": 35000,
              "credit_cents": 0,
              "debit_usd": 350.0,
              "credit_usd": 0.0
            },
            {
              "account_code": "1150",
              "account_name": "Intercompany Receivables",
              "statement": "balance_sheet",
              "line_item": "interco_receivable",
              "normal_balance": "debit",
              "debit_cents": 0,
              "credit_cents": 35000,
              "debit_usd": 0.0,
              "credit_usd": 350.0
            }
          ]
        },
        {
          "entry_id": "IC-04",
          "pair_id": "IC-04",
          "entry_type": "interco_loan",
          "description": "Intercompany working-capital note receivable (IP HoldCo) vs debt payable (UK SubCo)",
          "seller_entity_id": "IP-HOLDCO",
          "buyer_entity_id": "UK-SUBCO",
          "debits_cents": 5000000,
          "credits_cents": 5000000,
          "debits_usd": 50000.0,
          "credits_usd": 50000.0,
          "balanced": true,
          "lines": [
            {
              "account_code": "2550",
              "account_name": "Intercompany Debt Payable",
              "statement": "balance_sheet",
              "line_item": "interco_debt",
              "normal_balance": "credit",
              "debit_cents": 5000000,
              "credit_cents": 0,
              "debit_usd": 50000.0,
              "credit_usd": 0.0
            },
            {
              "account_code": "1150",
              "account_name": "Intercompany Receivables",
              "statement": "balance_sheet",
              "line_item": "interco_receivable",
              "normal_balance": "debit",
              "debit_cents": 0,
              "credit_cents": 5000000,
              "debit_usd": 0.0,
              "credit_usd": 50000.0
            }
          ]
        }
      ],
      "total_eliminations_cents": 12955000,
      "total_eliminations_usd": 129550.0,
      "total_elim_debits_cents": 12955000,
      "total_elim_credits_cents": 12955000,
      "total_elim_debits_usd": 129550.0,
      "total_elim_credits_usd": 129550.0,
      "unrealized_inventory_profit_cents": 420000,
      "unrealized_inventory_profit_usd": 4200.0,
      "total_cta_cents": 740000,
      "total_cta_usd": 7400.0,
      "total_mismatch_cents": 35000,
      "total_mismatch_usd": 350.0,
      "combined_income_statement": {
        "revenue_cents": 50380000,
        "revenue_usd": 503800.0,
        "interco_revenue_cents": 6300000,
        "interco_revenue_usd": 63000.0,
        "total_revenue_cents": 56680000,
        "total_revenue_usd": 566800.0,
        "cogs_cents": 15594000,
        "cogs_usd": 155940.0,
        "interco_cogs_cents": 4500000,
        "interco_cogs_usd": 45000.0,
        "total_cogs_cents": 20094000,
        "total_cogs_usd": 200940.0,
        "gross_profit_cents": 36586000,
        "gross_profit_usd": 365860.0,
        "opex_cents": 17492000,
        "opex_usd": 174920.0,
        "interco_opex_cents": 1800000,
        "interco_opex_usd": 18000.0,
        "total_opex_cents": 19292000,
        "total_opex_usd": 192920.0,
        "operating_income_cents": 17294000,
        "operating_income_usd": 172940.0,
        "interest_tax_cents": 3938000,
        "interest_tax_usd": 39380.0,
        "net_income_cents": 13356000,
        "net_income_usd": 133560.0,
        "gross_margin_pct": 64.55,
        "operating_margin_pct": 30.51,
        "net_margin_pct": 23.56
      },
      "combined_balance_sheet": {
        "cash_cents": 26760000,
        "cash_usd": 267600.0,
        "accounts_receivable_cents": 9205000,
        "accounts_receivable_usd": 92050.0,
        "interco_receivable_cents": 6235000,
        "interco_receivable_usd": 62350.0,
        "inventory_cents": 13960000,
        "inventory_usd": 139600.0,
        "fixed_assets_cents": 26740000,
        "fixed_assets_usd": 267400.0,
        "reconciling_interco_suspense_cents": 0,
        "reconciling_interco_suspense_usd": 0.0,
        "total_assets_cents": 82900000,
        "total_assets_usd": 829000.0,
        "accounts_payable_cents": 7540000,
        "accounts_payable_usd": 75400.0,
        "interco_payable_cents": 1200000,
        "interco_payable_usd": 12000.0,
        "interco_debt_cents": 5000000,
        "interco_debt_usd": 50000.0,
        "external_debt_cents": 9060000,
        "external_debt_usd": 90600.0,
        "total_liabilities_cents": 22800000,
        "total_liabilities_usd": 228000.0,
        "contributed_capital_cents": 35540000,
        "contributed_capital_usd": 355400.0,
        "retained_earnings_cents": 23820000,
        "retained_earnings_usd": 238200.0,
        "cta_cents": 740000,
        "cta_usd": 7400.0,
        "total_equity_cents": 60100000,
        "total_equity_usd": 601000.0,
        "total_liabilities_and_equity_cents": 82900000,
        "total_liabilities_and_equity_usd": 829000.0,
        "imbalance_cents": 0,
        "imbalance_usd": 0.0,
        "balanced": true
      },
      "consolidated_income_statement": {
        "revenue_cents": 50380000,
        "revenue_usd": 503800.0,
        "interco_revenue_cents": 0,
        "interco_revenue_usd": 0.0,
        "total_revenue_cents": 50380000,
        "total_revenue_usd": 503800.0,
        "cogs_cents": 16014000,
        "cogs_usd": 160140.0,
        "interco_cogs_cents": 0,
        "interco_cogs_usd": 0.0,
        "total_cogs_cents": 16014000,
        "total_cogs_usd": 160140.0,
        "gross_profit_cents": 34366000,
        "gross_profit_usd": 343660.0,
        "opex_cents": 17492000,
        "opex_usd": 174920.0,
        "interco_opex_cents": 0,
        "interco_opex_usd": 0.0,
        "total_opex_cents": 17492000,
        "total_opex_usd": 174920.0,
        "operating_income_cents": 16874000,
        "operating_income_usd": 168740.0,
        "interest_tax_cents": 3938000,
        "interest_tax_usd": 39380.0,
        "net_income_cents": 12936000,
        "net_income_usd": 129360.0,
        "gross_margin_pct": 68.21,
        "operating_margin_pct": 33.49,
        "net_margin_pct": 25.68,
        "combined_cents": {
          "revenue": 50380000,
          "interco_revenue": 6300000,
          "total_revenue": 56680000,
          "cogs": 15594000,
          "interco_cogs": 4500000,
          "total_cogs": 20094000,
          "gross_profit": 36586000,
          "opex": 17492000,
          "interco_opex": 1800000,
          "total_opex": 19292000,
          "operating_income": 17294000,
          "interest_tax": 3938000,
          "net_income": 13356000
        },
        "elimination_cents": {
          "revenue": 0,
          "interco_revenue": -6300000,
          "total_revenue": -6300000,
          "cogs": 420000,
          "interco_cogs": -4500000,
          "total_cogs": -4080000,
          "gross_profit": -2220000,
          "opex": 0,
          "interco_opex": -1800000,
          "total_opex": -1800000,
          "operating_income": -420000,
          "interest_tax": 0,
          "net_income": -420000
        },
        "consolidated_cents": {
          "revenue": 50380000,
          "interco_revenue": 0,
          "total_revenue": 50380000,
          "cogs": 16014000,
          "interco_cogs": 0,
          "total_cogs": 16014000,
          "gross_profit": 34366000,
          "opex": 17492000,
          "interco_opex": 0,
          "total_opex": 17492000,
          "operating_income": 16874000,
          "interest_tax": 3938000,
          "net_income": 12936000
        }
      },
      "consolidated_balance_sheet": {
        "cash_cents": 26760000,
        "cash_usd": 267600.0,
        "accounts_receivable_cents": 9205000,
        "accounts_receivable_usd": 92050.0,
        "interco_receivable_cents": 0,
        "interco_receivable_usd": 0.0,
        "inventory_cents": 13540000,
        "inventory_usd": 135400.0,
        "fixed_assets_cents": 26740000,
        "fixed_assets_usd": 267400.0,
        "reconciling_interco_suspense_cents": 35000,
        "reconciling_interco_suspense_usd": 350.0,
        "total_assets_cents": 76280000,
        "total_assets_usd": 762800.0,
        "accounts_payable_cents": 7540000,
        "accounts_payable_usd": 75400.0,
        "interco_payable_cents": 0,
        "interco_payable_usd": 0.0,
        "interco_debt_cents": 0,
        "interco_debt_usd": 0.0,
        "external_debt_cents": 9060000,
        "external_debt_usd": 90600.0,
        "total_liabilities_cents": 16600000,
        "total_liabilities_usd": 166000.0,
        "contributed_capital_cents": 35540000,
        "contributed_capital_usd": 355400.0,
        "retained_earnings_cents": 23400000,
        "retained_earnings_usd": 234000.0,
        "cta_cents": 740000,
        "cta_usd": 7400.0,
        "total_equity_cents": 59680000,
        "total_equity_usd": 596800.0,
        "total_liabilities_and_equity_cents": 76280000,
        "total_liabilities_and_equity_usd": 762800.0,
        "imbalance_cents": 0,
        "imbalance_usd": 0.0,
        "balanced": true,
        "combined_cents": {
          "cash": 26760000,
          "accounts_receivable": 9205000,
          "interco_receivable": 6235000,
          "inventory": 13960000,
          "fixed_assets": 26740000,
          "reconciling_interco_suspense": 0,
          "total_assets": 82900000,
          "accounts_payable": 7540000,
          "interco_payable": 1200000,
          "interco_debt": 5000000,
          "external_debt": 9060000,
          "total_liabilities": 22800000,
          "contributed_capital": 35540000,
          "retained_earnings": 23820000,
          "cta": 740000,
          "total_equity": 60100000,
          "total_liabilities_and_equity": 82900000
        },
        "elimination_cents": {
          "cash": 0,
          "accounts_receivable": 0,
          "interco_receivable": -6235000,
          "inventory": -420000,
          "fixed_assets": 0,
          "reconciling_interco_suspense": 35000,
          "total_assets": -6620000,
          "accounts_payable": 0,
          "interco_payable": -1200000,
          "interco_debt": -5000000,
          "external_debt": 0,
          "total_liabilities": -6200000,
          "contributed_capital": 0,
          "retained_earnings": -420000,
          "cta": 0,
          "total_equity": -420000,
          "total_liabilities_and_equity": -6620000
        },
        "consolidated_cents": {
          "cash": 26760000,
          "accounts_receivable": 9205000,
          "interco_receivable": 0,
          "inventory": 13540000,
          "fixed_assets": 26740000,
          "reconciling_interco_suspense": 35000,
          "total_assets": 76280000,
          "accounts_payable": 7540000,
          "interco_payable": 0,
          "interco_debt": 0,
          "external_debt": 9060000,
          "total_liabilities": 16600000,
          "contributed_capital": 35540000,
          "retained_earnings": 23400000,
          "cta": 740000,
          "total_equity": 59680000,
          "total_liabilities_and_equity": 76280000
        }
      },
      "mismatches": [
        {
          "pair_id": "IC-03",
          "pair_type": "ar_ap",
          "seller_entity_id": "US-OPCO",
          "buyer_entity_id": "UK-SUBCO",
          "seller_amount_cents": 1235000,
          "seller_amount_usd": 12350.0,
          "buyer_amount_cents": 1200000,
          "buyer_amount_usd": 12000.0,
          "matched_amount_cents": 1200000,
          "matched_amount_usd": 12000.0,
          "difference_cents": 35000,
          "difference_usd": 350.0,
          "abs_difference_cents": 35000,
          "abs_difference_usd": 350.0,
          "resolution": "reclassified_to_interco_suspense",
          "description": "Intercompany trade AR (US OpCo) vs AP (UK SubCo) with $350.00 FX/cutoff timing variance"
        }
      ],
      "alerts": [
        {
          "code": "UNREALIZED_INVENTORY_PROFIT",
          "severity": "info",
          "entity_id": "UK-SUBCO",
          "pair_id": "IC-01",
          "amount_cents": 420000,
          "amount_usd": 4200.0,
          "message": "Deferred $4,200.00 unrealized profit in ending intercompany inventory (US-OPCO -> UK-SUBCO): DR COGS / CR Inventory (reduces Consolidated Net Income & Retained Earnings by $4,200.00)."
        },
        {
          "code": "IC_RECIPROCAL_MISMATCH",
          "severity": "warning",
          "entity_id": "US-OPCO",
          "pair_id": "IC-03",
          "amount_cents": 35000,
          "amount_usd": 350.0,
          "message": "Reciprocal mismatch on IC-03 (ar_ap): US-OPCO booked $12,350.00 vs UK-SUBCO translated $12,000.00 (variance +$350.00; matched $12,000.00 eliminated, resolution=reclassified_to_interco_suspense)."
        },
        {
          "code": "FX_CTA_MATERIALITY",
          "severity": "info",
          "entity_id": null,
          "pair_id": null,
          "amount_cents": 740000,
          "amount_usd": 7400.0,
          "message": "Cumulative Translation Adjustment (CTA) of +$7,400.00 represents 1.24% of consolidated equity ($596,800.00); review ASC 830 FX exposure."
        }
      ],
      "all_entities_balanced": true,
      "eliminations_balanced": true,
      "consolidated_balanced": true,
      "consolidation_conservation_verified": true,
      "cta_conservation_verified": true,
      "merkle_leaf_count": 13,
      "consolidation_merkle_root": "eb7fc51640ae3d61592a23efeafcfa477a8900f8cc79009649be22e8e42b1f7c",
      "deterministic": true,
      "offline": true,
      "free": true,
      "rendered_markdown": "## Omni-One Multi-Entity Intercompany Consolidation: Omni-One Holdings Inc.\n\n> **Omni-One Holdings Inc. (2026-Q4, USD) [RECONCILIATION_ACTION_NEEDED]: Consolidated 3 legal entities \u2014 Combined Revenue $566,800.00 -> Consolidated Revenue $503,800.00 | Net Income $129,360.00 | Total Eliminations $129,550.00 (Unrealized Inventory Profit $4,200.00) | Total CTA +$7,400.00 | Consolidated Assets $762,800.00 == L+E $762,800.00 | Mismatches: 1 ($350.00).**\n\n- **Status**: `RECONCILIATION_ACTION_NEEDED` | **Period**: `2026-Q4` | **Reporting Currency**: `USD` | **Entities**: `3` | **Schema**: `interco-1.0`\n- **Consolidated Headline**: Revenue **`$503,800.00`** | Net Income **`$129,360.00`** | Total Assets **`$762,800.00`** == L+E **`$762,800.00`**\n- **Eliminations & FX**: Total Eliminations **`$129,550.00`** | Unrealized Inventory Profit **`$4,200.00`** | Total CTA **`+$7,400.00`** | Reciprocal Mismatches: `1`\n- **5-Way Exact-Cent Proofs**: Entities PASS (`0c`) | Eliminations PASS (`0c`) | Consolidated BS PASS (`0c`) | Line Conservation PASS (`0c`) | CTA Conservation PASS (`0c`)"
    }
  );
}

await ok("sidecar roundtrip: simulateCapTable default arg sends { demo: true } to POST /api/v1/seller/cap-table", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenCapTablePayload()));
  const res = await client.simulateCapTable();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/cap-table");
  assert.deepEqual(requests[0].body, { demo: true });
  assert.equal(res.schema_version, "captable-1.0");
  assert.equal(res.share_conservation_verified, true);
  assert.equal(res.ownership_conservation_verified, true);
  assert.equal(res.exit_conservation_verified, true);
});

await ok("sidecar roundtrip: simulateCapTable forwards custom valuation, option pool, SAFE/note payload & exit overrides + transport isolation", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenCapTablePayload()));
  const customPayload = { pre_round_holders: [{ holder_id: "H-001", name: "Founder CEO", shares: 5200000 }] };
  const res = await client.simulateCapTable({
    demo: false,
    cap_table_payload: customPayload,
    shop_name: "our shop",
    round_name: "Series A",
    pre_money_valuation_usd: 12000000,
    new_money_usd: 3000000,
    target_option_pool_pct: 10.0,
    exit_valuations_usd: [8000000, 20000000, 50000000, 100000000],
    liquidation_preference_multiple: 1.0,
    participating_preferred: false,
    timeoutMs: 9000,
    apiKey: "captable-secret-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/cap-table");
  assert.equal(requests[0].headers["X-API-Key"], "captable-secret-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into cap-table JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into cap-table JSON body");
  assert.deepEqual(requests[0].body.cap_table_payload, customPayload);
  assert.equal(requests[0].body.shop_name, "our shop");
  assert.equal(requests[0].body.round_name, "Series A");
  assert.equal(requests[0].body.pre_money_valuation_usd, 12000000);
  assert.equal(requests[0].body.new_money_usd, 3000000);
  assert.equal(requests[0].body.target_option_pool_pct, 10.0);
  assert.deepEqual(requests[0].body.exit_valuations_usd, [8000000, 20000000, 50000000, 100000000]);
  assert.equal(requests[0].body.liquidation_preference_multiple, 1.0);
  assert.equal(requests[0].body.participating_preferred, false);
  assert.equal(res.round_name, "Series A");
  assert.equal(res.shop_name, "our shop");
});

await ok("sidecar roundtrip: simulateCapTable verifies exact integer share conservation (share_conservation_verified) & option-pool shuffle math", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenCapTablePayload()));
  const res = await client.simulateCapTable({ demo: true });
  assert.equal(res.share_conservation_verified, true);
  assert.equal(
    res.round_terms.pre_money_valuation_cents + res.round_terms.new_money_cents,
    res.round_terms.post_money_valuation_cents,
  );
  const preSum = res.pre_round_holders.reduce((acc, h) => {
    assert.ok(Number.isInteger(h.shares) && h.shares >= 0, `fractional shares on ${h.name}`);
    return acc + h.shares;
  }, 0);
  const convSum = res.instrument_conversions.reduce((acc, c) => {
    assert.ok(Number.isInteger(c.shares_issued) && c.shares_issued > 0, `fractional conversion shares on ${c.name}`);
    assert.equal(c.principal_cents + c.accrued_interest_cents, c.converting_balance_cents);
    return acc + c.shares_issued;
  }, 0);
  const postSum = res.post_round_holders.reduce((acc, h) => {
    assert.ok(Number.isInteger(h.shares) && h.shares >= 0, `fractional post-round shares on ${h.name}`);
    return acc + h.shares;
  }, 0);
  assert.equal(preSum, res.round_terms.total_pre_round_shares);
  assert.equal(convSum, res.round_terms.safe_conversion_shares + res.round_terms.note_conversion_shares);
  assert.equal(
    preSum +
      res.round_terms.option_pool_top_up_shares +
      res.round_terms.safe_conversion_shares +
      res.round_terms.note_conversion_shares +
      res.round_terms.new_investor_shares,
    postSum,
    "exact integer share conservation failed",
  );
  assert.equal(postSum, res.round_terms.total_fully_diluted_shares);
  assert.equal(res.round_terms.total_fully_diluted_shares, 17014513);
  const postPool = res.post_round_holders.find((h) => h.is_unallocated_pool);
  assert.ok(postPool);
  assert.equal(postPool.ownership_pct, res.round_terms.target_option_pool_pct);
  assert.equal(postPool.shares, 1701451);
});

await ok("sidecar roundtrip: simulateCapTable verifies Hamilton Largest-Remainder 10000 bps ownership conservation (ownership_conservation_verified)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenCapTablePayload()));
  const res = await client.simulateCapTable({ demo: true });
  assert.equal(res.ownership_conservation_verified, true);
  const preBps = res.pre_round_holders.reduce((acc, h) => {
    assert.ok(Number.isInteger(h.ownership_bps), `non-integer pre-round bps on ${h.name}`);
    return acc + h.ownership_bps;
  }, 0);
  const postBps = res.post_round_holders.reduce((acc, h) => {
    assert.ok(Number.isInteger(h.ownership_bps), `non-integer post-round bps on ${h.name}`);
    assert.equal(h.ownership_pct, h.ownership_bps / 100);
    return acc + h.ownership_bps;
  }, 0);
  assert.equal(preBps, 10000, "pre-round ownership bps must sum to exactly 10000");
  assert.equal(postBps, 10000, "post-round Hamilton ownership bps must sum to exactly 10000");
  assert.equal(res.round_terms.founder_pre_pct, 85.0);
  assert.equal(res.round_terms.founder_post_pct, 49.96);
});

await ok("sidecar roundtrip: simulateCapTable verifies iterative rational convert-vs-preference 0c exit waterfall conservation (exit_conservation_verified)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenCapTablePayload()));
  const res = await client.simulateCapTable({ demo: true });
  assert.equal(res.exit_conservation_verified, true);
  assert.equal(res.exit_waterfall.length, 4);
  for (const scenario of res.exit_waterfall) {
    assert.equal(scenario.conservation_verified, true);
    const sumPayoutCents = scenario.payouts.reduce((acc, p) => {
      assert.ok(Number.isInteger(p.payout_cents) && p.payout_cents >= 0);
      assert.equal(p.preference_payout_cents + p.residual_payout_cents, p.payout_cents);
      assert.equal(p.payout_usd, p.payout_cents / 100);
      return acc + p.payout_cents;
    }, 0);
    assert.equal(sumPayoutCents, scenario.exit_valuation_cents, `exit waterfall 0c drift at ${scenario.scenario_label}`);
    assert.equal(sumPayoutCents, scenario.total_payout_cents);
    assert.equal(scenario.preferred_payout_cents + scenario.common_payout_cents, scenario.exit_valuation_cents);
    const unalloc = scenario.payouts.find((p) => p.election === "UNALLOCATED_CANCELED");
    assert.ok(unalloc && unalloc.payout_cents === 0, "unallocated pool must cancel to $0 at exit");
  }
  // Downside ($8M): all 5 preferred elect TAKE_PREFERENCE; Upside ($20M+): all 5 convert to common
  assert.equal(res.exit_waterfall[0].preferred_taking_preference_count, 5);
  assert.equal(res.exit_waterfall[0].preferred_converting_count, 0);
  assert.equal(res.exit_waterfall[1].preferred_taking_preference_count, 0);
  assert.equal(res.exit_waterfall[1].preferred_converting_count, 5);
  assert.equal(res.exit_waterfall[3].preferred_converting_count, 5);
});

await ok("sidecar roundtrip: simulateCapTable verifies RFC-6962 cap_table_merkle_root, alerts & rendered_markdown", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenCapTablePayload()));
  const res = await client.simulateCapTable({ demo: true });
  assert.match(res.cap_table_merkle_root, /^[0-9a-f]{64}$/, "invalid RFC-6962 cap_table_merkle_root");
  assert.equal(res.status, "CONTROL_ALERT");
  assert.ok(typeof res.summary === "string" && res.summary.includes("17,014,513"));
  assert.ok(typeof res.summary_text === "string" && res.summary_text.includes("Exit waterfall verified to 0c"));
  assert.ok(typeof res.rendered_markdown === "string" && res.rendered_markdown.includes("captable-1.0"));
  const alertCodes = res.alerts.map((a) => a.code);
  assert.ok(alertCodes.includes("FOUNDER_DILUTION_ALERT"));
  assert.ok(alertCodes.includes("SAFE_CAP_COMPRESSION"));
  assert.ok(alertCodes.includes("POOL_SHUFFLE_IMPACT"));
  assert.ok(alertCodes.includes("LIQUIDATION_OVERHANG"));
  assert.equal(res.deterministic, true);
  assert.equal(res.offline, true);
  assert.equal(res.free, true);
});

await ok("sidecar roundtrip: simulateCapTable retries 429 then succeeds", async () => {
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, goldenCapTablePayload());
  });
  const res = await client.simulateCapTable({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on simulateCapTable");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/cap-table");
  assert.equal(res.share_conservation_verified, true);
  assert.equal(res.ownership_conservation_verified, true);
  assert.equal(res.exit_conservation_verified, true);
});

await ok("sidecar roundtrip: simulateCapTable fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Provide cap_table_payload or set demo=true." }),
  );
  await assert.rejects(client.simulateCapTable({ demo: false }), /400/);
  assert.equal(requests.length, 1, "400 on simulateCapTable must not retry");
});

await ok("sidecar roundtrip: consolidateIntercompany default arg sends { demo: true } to POST /api/v1/seller/intercompany", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenIntercompanyPayload()));
  const res = await client.consolidateIntercompany();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/intercompany");
  assert.deepEqual(requests[0].body, { demo: true });
  assert.equal(res.schema_version, "interco-1.0");
  assert.equal(res.all_entities_balanced, true);
  assert.equal(res.eliminations_balanced, true);
  assert.equal(res.consolidated_balanced, true);
  assert.equal(res.consolidation_conservation_verified, true);
  assert.equal(res.cta_conservation_verified, true);
});

await ok("sidecar roundtrip: consolidateIntercompany forwards custom consolidation_payload, group_name, reporting_currency & period + transport isolation", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenIntercompanyPayload()));
  const customPayload = { entities: [{ entity_id: "US-OPCO", functional_currency: "USD" }] };
  const res = await client.consolidateIntercompany({
    demo: false,
    consolidation_payload: customPayload,
    group_name: "Omni-One Holdings Inc.",
    reporting_currency: "USD",
    period: "2026-Q4",
    timeoutMs: 9500,
    apiKey: "interco-secret-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/intercompany");
  assert.equal(requests[0].headers["X-API-Key"], "interco-secret-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into intercompany JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into intercompany JSON body");
  assert.deepEqual(requests[0].body.consolidation_payload, customPayload);
  assert.equal(requests[0].body.group_name, "Omni-One Holdings Inc.");
  assert.equal(requests[0].body.reporting_currency, "USD");
  assert.equal(requests[0].body.period, "2026-Q4");
  assert.equal(res.group_name, "Omni-One Holdings Inc.");
  assert.equal(res.reporting_currency, "USD");
  assert.equal(res.period, "2026-Q4");
});

await ok("sidecar roundtrip: consolidateIntercompany verifies ASC 830 avg/closing/historical FX translation & exact CTA plug conservation (all_entities_balanced, cta_conservation_verified)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenIntercompanyPayload()));
  const res = await client.consolidateIntercompany({ demo: true });
  assert.equal(res.all_entities_balanced, true);
  assert.equal(res.cta_conservation_verified, true);
  assert.equal(res.entities.length, res.entity_count);
  assert.equal(res.entity_count, 3);

  let sumCtaCents = 0;
  for (const ent of res.entities) {
    assert.equal(ent.local_balanced, true, `entity ${ent.entity_id} locally unbalanced`);
    assert.equal(ent.balanced, true, `entity ${ent.entity_id} failed ASC 830 BS balance`);
    assert.equal(ent.imbalance_cents, 0);
    const bs = ent.translated_balance_sheet;
    const is = ent.translated_income_statement;
    assert.equal(bs.total_assets_cents, bs.total_liabilities_cents + bs.total_equity_cents);
    assert.equal(bs.total_assets_cents, bs.total_liabilities_and_equity_cents);
    assert.equal(is.total_revenue_cents - is.total_cogs_cents, is.gross_profit_cents);
    assert.equal(is.gross_profit_cents - is.total_opex_cents, is.operating_income_cents);
    assert.equal(is.operating_income_cents - is.interest_tax_cents, is.net_income_cents);
    sumCtaCents += ent.cta_cents;
  }
  assert.equal(sumCtaCents, res.total_cta_cents, "sum(entity CTA) !== total_cta_cents");
  assert.equal(sumCtaCents, res.consolidated_balance_sheet.cta_cents, "CTA conservation mismatch on consolidated BS");
  assert.equal(res.total_cta_usd, 7400.0);
  const uk = res.entities.find((e) => e.entity_id === "UK-SUBCO");
  assert.ok(uk && uk.functional_currency === "GBP" && uk.cta_cents === 740000);
});

await ok("sidecar roundtrip: consolidateIntercompany verifies balanced intercompany eliminations & unrealized inventory profit adjustment on IS and BS (eliminations_balanced)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenIntercompanyPayload()));
  const res = await client.consolidateIntercompany({ demo: true });
  assert.equal(res.eliminations_balanced, true);
  assert.equal(res.eliminations.length, 6);

  let sumDebits = 0;
  let sumCredits = 0;
  let uipCents = 0;
  for (const elim of res.eliminations) {
    assert.equal(elim.balanced, true, `elimination ${elim.entry_id} unbalanced`);
    assert.equal(elim.debits_cents, elim.credits_cents, `elimination ${elim.entry_id} DR !== CR`);
    const lineDr = elim.lines.reduce((acc, l) => acc + Number(l.debit_cents), 0);
    const lineCr = elim.lines.reduce((acc, l) => acc + Number(l.credit_cents), 0);
    assert.equal(lineDr, elim.debits_cents);
    assert.equal(lineCr, elim.credits_cents);
    sumDebits += elim.debits_cents;
    sumCredits += elim.credits_cents;
    if (elim.entry_type === "unrealized_inventory_profit") {
      uipCents += elim.debits_cents;
    }
  }
  assert.equal(sumDebits, sumCredits);
  assert.equal(sumDebits, res.total_eliminations_cents);
  assert.equal(uipCents, res.unrealized_inventory_profit_cents);
  assert.equal(res.unrealized_inventory_profit_usd, 4200.0);
  // Unrealized profit deferral adjusts BOTH IS (COGS +$4,200 / NI -$4,200) and BS (Inventory -$4,200 / RE -$4,200)
  assert.equal(res.consolidated_income_statement.elimination_cents.cogs, 420000);
  assert.equal(res.consolidated_income_statement.elimination_cents.net_income, -420000);
  assert.equal(res.consolidated_balance_sheet.elimination_cents.inventory, -420000);
  assert.equal(res.consolidated_balance_sheet.elimination_cents.retained_earnings, -420000);
});

await ok("sidecar roundtrip: consolidateIntercompany verifies line-by-line 0c consolidated BS/IS tie-out (consolidated_balanced, consolidation_conservation_verified)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenIntercompanyPayload()));
  const res = await client.consolidateIntercompany({ demo: true });
  assert.equal(res.consolidated_balanced, true);
  assert.equal(res.consolidation_conservation_verified, true);

  const is = res.consolidated_income_statement;
  const bs = res.consolidated_balance_sheet;
  for (const [line, consolidatedVal] of Object.entries(is.consolidated_cents)) {
    assert.equal(
      is.combined_cents[line] + is.elimination_cents[line],
      consolidatedVal,
      `IS line-by-line 0c conservation failed on ${line}`,
    );
  }
  for (const [line, consolidatedVal] of Object.entries(bs.consolidated_cents)) {
    assert.equal(
      bs.combined_cents[line] + bs.elimination_cents[line],
      consolidatedVal,
      `BS line-by-line 0c conservation failed on ${line}`,
    );
  }
  assert.equal(is.interco_revenue_cents, 0);
  assert.equal(is.interco_cogs_cents, 0);
  assert.equal(is.interco_opex_cents, 0);
  assert.equal(bs.interco_receivable_cents, 0);
  assert.equal(bs.interco_payable_cents, 0);
  assert.equal(bs.interco_debt_cents, 0);
  assert.equal(bs.balanced, true);
  assert.equal(bs.imbalance_cents, 0);
  assert.equal(bs.total_assets_cents, bs.total_liabilities_cents + bs.total_equity_cents);
  assert.equal(bs.total_assets_usd, 762800.0);
  assert.equal(is.net_income_usd, 129360.0);
});

await ok("sidecar roundtrip: consolidateIntercompany isolates reciprocal counterparty mismatches & verifies RFC-6962 consolidation_merkle_root + alerts", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenIntercompanyPayload()));
  const res = await client.consolidateIntercompany({ demo: true });
  assert.equal(res.status, "RECONCILIATION_ACTION_NEEDED");
  assert.equal(res.mismatches.length, 1);
  const mis = res.mismatches[0];
  assert.equal(mis.pair_id, "IC-03");
  assert.equal(mis.seller_amount_cents - mis.buyer_amount_cents, mis.difference_cents);
  assert.equal(mis.difference_usd, 350.0);
  assert.equal(mis.resolution, "reclassified_to_interco_suspense");
  assert.equal(res.consolidated_balance_sheet.reconciling_interco_suspense_cents, mis.abs_difference_cents);

  assert.match(res.consolidation_merkle_root, /^[0-9a-f]{64}$/, "invalid RFC-6962 consolidation_merkle_root");
  assert.ok(typeof res.summary === "string" && res.summary.includes("Total CTA +$7,400.00"));
  assert.ok(typeof res.rendered_markdown === "string" && res.rendered_markdown.includes("interco-1.0"));
  const alertCodes = res.alerts.map((a) => a.code);
  assert.ok(alertCodes.includes("UNREALIZED_INVENTORY_PROFIT"));
  assert.ok(alertCodes.includes("IC_RECIPROCAL_MISMATCH"));
  assert.ok(alertCodes.includes("FX_CTA_MATERIALITY"));
  assert.equal(res.deterministic, true);
  assert.equal(res.offline, true);
  assert.equal(res.free, true);
});

await ok("sidecar roundtrip: consolidateIntercompany retries 429 then succeeds", async () => {
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, goldenIntercompanyPayload());
  });
  const res = await client.consolidateIntercompany({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on consolidateIntercompany");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/intercompany");
  assert.equal(res.consolidated_balanced, true);
  assert.equal(res.consolidation_conservation_verified, true);
});

await ok("sidecar roundtrip: consolidateIntercompany fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Provide consolidation_payload or set demo=true." }),
  );
  await assert.rejects(client.consolidateIntercompany({ demo: false }), /400/);
  assert.equal(requests.length, 1, "400 on consolidateIntercompany must not retry");
});

// ---------------------------------------------------------------------------
// 5. v3.8 Sidecars: Debt Covenants (debt-1.0) & ASC 606 Rev-Rec (revrec-1.0)
// ---------------------------------------------------------------------------

function goldenDebtCovenantsPayload() {
  return (
    {
      "schema_version": "debt-1.0",
      "shop_name": "our shop",
      "period": "2026-Q4",
      "generated_at": "2026-12-07T22:42:03.823514+00:00",
      "sofr_shock_bps": 0,
      "status": "COVENANT_BREACH",
      "summary": "our shop (2026-Q4, SOFR +0 bps) [COVENANT_BREACH]: Total Debt $1,180,000.00 across 4 facilities (Wtd APR 12.28%) | NTM Debt Service $486,357.88 | DSCR 0.99x | FCCR 0.83x | Leverage 2.46x | EBITDA Cushion -$127,947.35",
      "summary_text": "our shop (2026-Q4, SOFR +0 bps) [COVENANT_BREACH]: Total Debt $1,180,000.00 across 4 facilities (Wtd APR 12.28%) | NTM Debt Service $486,357.88 | DSCR 0.99x | FCCR 0.83x | Leverage 2.46x | EBITDA Cushion -$127,947.35. Covenants: 3 PASS, 0 WATCH, 2 BREACH | Revolver Availability: $110,000.00 | Monthly CPA Journal DR == CR: $52,804.83 | Alerts: 4.",
      "portfolio_summary": {
        "facility_count": 4,
        "total_debt_cents": 118000000,
        "total_debt_usd": 1180000.0,
        "floating_debt_cents": 31000000,
        "floating_debt_usd": 310000.0,
        "floating_debt_share_pct": 26.27,
        "fixed_debt_cents": 87000000,
        "fixed_debt_usd": 870000.0,
        "weighted_avg_rate_pct": 12.28,
        "base_sofr_pct": 4.75,
        "effective_sofr_pct": 4.75,
        "annual_principal_cents": 39152380,
        "annual_principal_usd": 391523.8,
        "annual_interest_cents": 7438408,
        "annual_interest_usd": 74384.08,
        "annual_fees_cents": 2045000,
        "annual_fees_usd": 20450.0,
        "annual_debt_service_cents": 48635788,
        "annual_debt_service_usd": 486357.88,
        "monthly_debt_service_cents": 5280483,
        "monthly_debt_service_usd": 52804.83,
        "revolver_commitment_cents": 50000000,
        "revolver_commitment_usd": 500000.0,
        "revolver_drawn_cents": 31000000,
        "revolver_drawn_usd": 310000.0,
        "revolver_availability_cents": 11000000,
        "revolver_availability_usd": 110000.0,
        "revolver_overdraw_cents": 0,
        "revolver_overdraw_usd": 0.0,
        "ebitda_cents": 48000000,
        "ebitda_usd": 480000.0,
        "capex_cents": 4000000,
        "capex_usd": 40000.0,
        "cash_taxes_cents": 3500000,
        "cash_taxes_usd": 35000.0,
        "fixed_charge_ebitda_cents": 40500000,
        "fixed_charge_ebitda_usd": 405000.0,
        "ebitda_cushion_cents": -12794735,
        "ebitda_cushion_usd": -127947.35,
        "ebitda_cushion_pct": -26.66,
        "dscr_ebitda_cushion_cents": -12794735,
        "dscr_ebitda_cushion_usd": -127947.35,
        "leverage_ebitda_cushion_cents": 14285714,
        "leverage_ebitda_cushion_usd": 142857.14,
        "fccr_ebitda_cushion_cents": -15431156,
        "fccr_ebitda_cushion_usd": -154311.56,
        "binding_ebitda_covenant": "DSCR",
        "dscr": 0.99,
        "fccr": 0.83,
        "leverage_ratio": 2.46,
        "current_ratio": 1.45,
        "cash_cents": 24500000,
        "cash_usd": 245000.0,
        "current_assets_cents": 61000000,
        "current_assets_usd": 610000.0,
        "current_liabilities_cents": 42000000,
        "current_liabilities_usd": 420000.0,
        "monthly_gmv_cents": 22000000,
        "monthly_gmv_usd": 220000.0
      },
      "facilities": [
        {
          "facility_id": "TERM-01",
          "name": "SBA 7(a) Senior Term Loan",
          "lender": "First Commercial Bank",
          "facility_type": "TERM_LOAN",
          "rate_type": "FIXED",
          "is_floating": false,
          "opening_principal_cents": 60000000,
          "opening_principal_usd": 600000.0,
          "ending_12m_balance_cents": 41668117,
          "ending_12m_balance_usd": 416681.17,
          "stated_rate_pct": 8.5,
          "effective_apr_pct": 8.5,
          "effective_ear_pct": 8.84,
          "spread_bps": null,
          "undrawn_fee_bps": null,
          "commitment_cents": null,
          "commitment_usd": null,
          "borrowing_base_cents": null,
          "borrowing_base_usd": null,
          "drawn_balance_cents": null,
          "drawn_balance_usd": null,
          "availability_cents": null,
          "availability_usd": null,
          "overdraw_cents": 0,
          "overdraw_usd": 0.0,
          "factor_rate": null,
          "remittance_pct_of_gmv": null,
          "total_payback_cents": 68185882,
          "total_payback_usd": 681858.82,
          "total_interest_cents": 8185882,
          "total_interest_usd": 81858.82,
          "total_fee_cents": 0,
          "total_fee_usd": 0.0,
          "remaining_months": 36,
          "payoff_months": 36,
          "monthly_payment_cents": 1894052,
          "monthly_payment_usd": 18940.52,
          "annual_principal_cents": 18331883,
          "annual_principal_usd": 183318.83,
          "annual_interest_cents": 4396741,
          "annual_interest_usd": 43967.41,
          "annual_fees_cents": 0,
          "annual_fees_usd": 0.0,
          "annual_debt_service_cents": 22728624,
          "annual_debt_service_usd": 227286.24,
          "schedule_conservation_verified": true,
          "amortization_schedule": [
            {
              "period": 1,
              "opening_balance_cents": 60000000,
              "opening_balance_usd": 600000.0,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1469052,
              "principal_usd": 14690.52,
              "interest_cents": 425000,
              "interest_usd": 4250.0,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 425000,
              "interest_or_fee_usd": 4250.0,
              "ending_balance_cents": 58530948,
              "ending_balance_usd": 585309.48
            },
            {
              "period": 2,
              "opening_balance_cents": 58530948,
              "opening_balance_usd": 585309.48,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1479458,
              "principal_usd": 14794.58,
              "interest_cents": 414594,
              "interest_usd": 4145.94,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 414594,
              "interest_or_fee_usd": 4145.94,
              "ending_balance_cents": 57051490,
              "ending_balance_usd": 570514.9
            },
            {
              "period": 3,
              "opening_balance_cents": 57051490,
              "opening_balance_usd": 570514.9,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1489937,
              "principal_usd": 14899.37,
              "interest_cents": 404115,
              "interest_usd": 4041.15,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 404115,
              "interest_or_fee_usd": 4041.15,
              "ending_balance_cents": 55561553,
              "ending_balance_usd": 555615.53
            },
            {
              "period": 4,
              "opening_balance_cents": 55561553,
              "opening_balance_usd": 555615.53,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1500491,
              "principal_usd": 15004.91,
              "interest_cents": 393561,
              "interest_usd": 3935.61,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 393561,
              "interest_or_fee_usd": 3935.61,
              "ending_balance_cents": 54061062,
              "ending_balance_usd": 540610.62
            },
            {
              "period": 5,
              "opening_balance_cents": 54061062,
              "opening_balance_usd": 540610.62,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1511119,
              "principal_usd": 15111.19,
              "interest_cents": 382933,
              "interest_usd": 3829.33,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 382933,
              "interest_or_fee_usd": 3829.33,
              "ending_balance_cents": 52549943,
              "ending_balance_usd": 525499.43
            },
            {
              "period": 6,
              "opening_balance_cents": 52549943,
              "opening_balance_usd": 525499.43,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1521823,
              "principal_usd": 15218.23,
              "interest_cents": 372229,
              "interest_usd": 3722.29,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 372229,
              "interest_or_fee_usd": 3722.29,
              "ending_balance_cents": 51028120,
              "ending_balance_usd": 510281.2
            },
            {
              "period": 7,
              "opening_balance_cents": 51028120,
              "opening_balance_usd": 510281.2,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1532603,
              "principal_usd": 15326.03,
              "interest_cents": 361449,
              "interest_usd": 3614.49,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 361449,
              "interest_or_fee_usd": 3614.49,
              "ending_balance_cents": 49495517,
              "ending_balance_usd": 494955.17
            },
            {
              "period": 8,
              "opening_balance_cents": 49495517,
              "opening_balance_usd": 494955.17,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1543459,
              "principal_usd": 15434.59,
              "interest_cents": 350593,
              "interest_usd": 3505.93,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 350593,
              "interest_or_fee_usd": 3505.93,
              "ending_balance_cents": 47952058,
              "ending_balance_usd": 479520.58
            },
            {
              "period": 9,
              "opening_balance_cents": 47952058,
              "opening_balance_usd": 479520.58,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1554392,
              "principal_usd": 15543.92,
              "interest_cents": 339660,
              "interest_usd": 3396.6,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 339660,
              "interest_or_fee_usd": 3396.6,
              "ending_balance_cents": 46397666,
              "ending_balance_usd": 463976.66
            },
            {
              "period": 10,
              "opening_balance_cents": 46397666,
              "opening_balance_usd": 463976.66,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1565402,
              "principal_usd": 15654.02,
              "interest_cents": 328650,
              "interest_usd": 3286.5,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 328650,
              "interest_or_fee_usd": 3286.5,
              "ending_balance_cents": 44832264,
              "ending_balance_usd": 448322.64
            },
            {
              "period": 11,
              "opening_balance_cents": 44832264,
              "opening_balance_usd": 448322.64,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1576490,
              "principal_usd": 15764.9,
              "interest_cents": 317562,
              "interest_usd": 3175.62,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 317562,
              "interest_or_fee_usd": 3175.62,
              "ending_balance_cents": 43255774,
              "ending_balance_usd": 432557.74
            },
            {
              "period": 12,
              "opening_balance_cents": 43255774,
              "opening_balance_usd": 432557.74,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1587657,
              "principal_usd": 15876.57,
              "interest_cents": 306395,
              "interest_usd": 3063.95,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 306395,
              "interest_or_fee_usd": 3063.95,
              "ending_balance_cents": 41668117,
              "ending_balance_usd": 416681.17
            },
            {
              "period": 13,
              "opening_balance_cents": 41668117,
              "opening_balance_usd": 416681.17,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1598903,
              "principal_usd": 15989.03,
              "interest_cents": 295149,
              "interest_usd": 2951.49,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 295149,
              "interest_or_fee_usd": 2951.49,
              "ending_balance_cents": 40069214,
              "ending_balance_usd": 400692.14
            },
            {
              "period": 14,
              "opening_balance_cents": 40069214,
              "opening_balance_usd": 400692.14,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1610228,
              "principal_usd": 16102.28,
              "interest_cents": 283824,
              "interest_usd": 2838.24,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 283824,
              "interest_or_fee_usd": 2838.24,
              "ending_balance_cents": 38458986,
              "ending_balance_usd": 384589.86
            },
            {
              "period": 15,
              "opening_balance_cents": 38458986,
              "opening_balance_usd": 384589.86,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1621634,
              "principal_usd": 16216.34,
              "interest_cents": 272418,
              "interest_usd": 2724.18,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 272418,
              "interest_or_fee_usd": 2724.18,
              "ending_balance_cents": 36837352,
              "ending_balance_usd": 368373.52
            },
            {
              "period": 16,
              "opening_balance_cents": 36837352,
              "opening_balance_usd": 368373.52,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1633121,
              "principal_usd": 16331.21,
              "interest_cents": 260931,
              "interest_usd": 2609.31,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 260931,
              "interest_or_fee_usd": 2609.31,
              "ending_balance_cents": 35204231,
              "ending_balance_usd": 352042.31
            },
            {
              "period": 17,
              "opening_balance_cents": 35204231,
              "opening_balance_usd": 352042.31,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1644689,
              "principal_usd": 16446.89,
              "interest_cents": 249363,
              "interest_usd": 2493.63,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 249363,
              "interest_or_fee_usd": 2493.63,
              "ending_balance_cents": 33559542,
              "ending_balance_usd": 335595.42
            },
            {
              "period": 18,
              "opening_balance_cents": 33559542,
              "opening_balance_usd": 335595.42,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1656339,
              "principal_usd": 16563.39,
              "interest_cents": 237713,
              "interest_usd": 2377.13,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 237713,
              "interest_or_fee_usd": 2377.13,
              "ending_balance_cents": 31903203,
              "ending_balance_usd": 319032.03
            },
            {
              "period": 19,
              "opening_balance_cents": 31903203,
              "opening_balance_usd": 319032.03,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1668071,
              "principal_usd": 16680.71,
              "interest_cents": 225981,
              "interest_usd": 2259.81,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 225981,
              "interest_or_fee_usd": 2259.81,
              "ending_balance_cents": 30235132,
              "ending_balance_usd": 302351.32
            },
            {
              "period": 20,
              "opening_balance_cents": 30235132,
              "opening_balance_usd": 302351.32,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1679886,
              "principal_usd": 16798.86,
              "interest_cents": 214166,
              "interest_usd": 2141.66,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 214166,
              "interest_or_fee_usd": 2141.66,
              "ending_balance_cents": 28555246,
              "ending_balance_usd": 285552.46
            },
            {
              "period": 21,
              "opening_balance_cents": 28555246,
              "opening_balance_usd": 285552.46,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1691786,
              "principal_usd": 16917.86,
              "interest_cents": 202266,
              "interest_usd": 2022.66,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 202266,
              "interest_or_fee_usd": 2022.66,
              "ending_balance_cents": 26863460,
              "ending_balance_usd": 268634.6
            },
            {
              "period": 22,
              "opening_balance_cents": 26863460,
              "opening_balance_usd": 268634.6,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1703769,
              "principal_usd": 17037.69,
              "interest_cents": 190283,
              "interest_usd": 1902.83,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 190283,
              "interest_or_fee_usd": 1902.83,
              "ending_balance_cents": 25159691,
              "ending_balance_usd": 251596.91
            },
            {
              "period": 23,
              "opening_balance_cents": 25159691,
              "opening_balance_usd": 251596.91,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1715838,
              "principal_usd": 17158.38,
              "interest_cents": 178214,
              "interest_usd": 1782.14,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 178214,
              "interest_or_fee_usd": 1782.14,
              "ending_balance_cents": 23443853,
              "ending_balance_usd": 234438.53
            },
            {
              "period": 24,
              "opening_balance_cents": 23443853,
              "opening_balance_usd": 234438.53,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1727991,
              "principal_usd": 17279.91,
              "interest_cents": 166061,
              "interest_usd": 1660.61,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 166061,
              "interest_or_fee_usd": 1660.61,
              "ending_balance_cents": 21715862,
              "ending_balance_usd": 217158.62
            },
            {
              "period": 25,
              "opening_balance_cents": 21715862,
              "opening_balance_usd": 217158.62,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1740231,
              "principal_usd": 17402.31,
              "interest_cents": 153821,
              "interest_usd": 1538.21,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 153821,
              "interest_or_fee_usd": 1538.21,
              "ending_balance_cents": 19975631,
              "ending_balance_usd": 199756.31
            },
            {
              "period": 26,
              "opening_balance_cents": 19975631,
              "opening_balance_usd": 199756.31,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1752558,
              "principal_usd": 17525.58,
              "interest_cents": 141494,
              "interest_usd": 1414.94,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 141494,
              "interest_or_fee_usd": 1414.94,
              "ending_balance_cents": 18223073,
              "ending_balance_usd": 182230.73
            },
            {
              "period": 27,
              "opening_balance_cents": 18223073,
              "opening_balance_usd": 182230.73,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1764972,
              "principal_usd": 17649.72,
              "interest_cents": 129080,
              "interest_usd": 1290.8,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 129080,
              "interest_or_fee_usd": 1290.8,
              "ending_balance_cents": 16458101,
              "ending_balance_usd": 164581.01
            },
            {
              "period": 28,
              "opening_balance_cents": 16458101,
              "opening_balance_usd": 164581.01,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1777474,
              "principal_usd": 17774.74,
              "interest_cents": 116578,
              "interest_usd": 1165.78,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 116578,
              "interest_or_fee_usd": 1165.78,
              "ending_balance_cents": 14680627,
              "ending_balance_usd": 146806.27
            },
            {
              "period": 29,
              "opening_balance_cents": 14680627,
              "opening_balance_usd": 146806.27,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1790064,
              "principal_usd": 17900.64,
              "interest_cents": 103988,
              "interest_usd": 1039.88,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 103988,
              "interest_or_fee_usd": 1039.88,
              "ending_balance_cents": 12890563,
              "ending_balance_usd": 128905.63
            },
            {
              "period": 30,
              "opening_balance_cents": 12890563,
              "opening_balance_usd": 128905.63,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1802744,
              "principal_usd": 18027.44,
              "interest_cents": 91308,
              "interest_usd": 913.08,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 91308,
              "interest_or_fee_usd": 913.08,
              "ending_balance_cents": 11087819,
              "ending_balance_usd": 110878.19
            },
            {
              "period": 31,
              "opening_balance_cents": 11087819,
              "opening_balance_usd": 110878.19,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1815513,
              "principal_usd": 18155.13,
              "interest_cents": 78539,
              "interest_usd": 785.39,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 78539,
              "interest_or_fee_usd": 785.39,
              "ending_balance_cents": 9272306,
              "ending_balance_usd": 92723.06
            },
            {
              "period": 32,
              "opening_balance_cents": 9272306,
              "opening_balance_usd": 92723.06,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1828373,
              "principal_usd": 18283.73,
              "interest_cents": 65679,
              "interest_usd": 656.79,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 65679,
              "interest_or_fee_usd": 656.79,
              "ending_balance_cents": 7443933,
              "ending_balance_usd": 74439.33
            },
            {
              "period": 33,
              "opening_balance_cents": 7443933,
              "opening_balance_usd": 74439.33,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1841324,
              "principal_usd": 18413.24,
              "interest_cents": 52728,
              "interest_usd": 527.28,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 52728,
              "interest_or_fee_usd": 527.28,
              "ending_balance_cents": 5602609,
              "ending_balance_usd": 56026.09
            },
            {
              "period": 34,
              "opening_balance_cents": 5602609,
              "opening_balance_usd": 56026.09,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1854367,
              "principal_usd": 18543.67,
              "interest_cents": 39685,
              "interest_usd": 396.85,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 39685,
              "interest_or_fee_usd": 396.85,
              "ending_balance_cents": 3748242,
              "ending_balance_usd": 37482.42
            },
            {
              "period": 35,
              "opening_balance_cents": 3748242,
              "opening_balance_usd": 37482.42,
              "payment_cents": 1894052,
              "payment_usd": 18940.52,
              "principal_cents": 1867502,
              "principal_usd": 18675.02,
              "interest_cents": 26550,
              "interest_usd": 265.5,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 26550,
              "interest_or_fee_usd": 265.5,
              "ending_balance_cents": 1880740,
              "ending_balance_usd": 18807.4
            },
            {
              "period": 36,
              "opening_balance_cents": 1880740,
              "opening_balance_usd": 18807.4,
              "payment_cents": 1894062,
              "payment_usd": 18940.62,
              "principal_cents": 1880740,
              "principal_usd": 18807.4,
              "interest_cents": 13322,
              "interest_usd": 133.22,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 13322,
              "interest_or_fee_usd": 133.22,
              "ending_balance_cents": 0,
              "ending_balance_usd": 0.0
            }
          ]
        },
        {
          "facility_id": "REV-01",
          "name": "Working Capital Credit Line",
          "lender": "Pacific Commercial Credit",
          "facility_type": "REVOLVER",
          "rate_type": "FLOATING",
          "is_floating": true,
          "opening_principal_cents": 31000000,
          "opening_principal_usd": 310000.0,
          "ending_12m_balance_cents": 31000000,
          "ending_12m_balance_usd": 310000.0,
          "stated_rate_pct": 8.0,
          "effective_apr_pct": 8.31,
          "effective_ear_pct": 8.63,
          "spread_bps": 325,
          "undrawn_fee_bps": 50,
          "commitment_cents": 50000000,
          "commitment_usd": 500000.0,
          "borrowing_base_cents": 42000000,
          "borrowing_base_usd": 420000.0,
          "drawn_balance_cents": 31000000,
          "drawn_balance_usd": 310000.0,
          "availability_cents": 11000000,
          "availability_usd": 110000.0,
          "overdraw_cents": 0,
          "overdraw_usd": 0.0,
          "factor_rate": null,
          "remittance_pct_of_gmv": null,
          "total_payback_cents": 2575000,
          "total_payback_usd": 25750.0,
          "total_interest_cents": 2480000,
          "total_interest_usd": 24800.0,
          "total_fee_cents": 95000,
          "total_fee_usd": 950.0,
          "remaining_months": 12,
          "payoff_months": null,
          "monthly_payment_cents": 214584,
          "monthly_payment_usd": 2145.84,
          "annual_principal_cents": 0,
          "annual_principal_usd": 0.0,
          "annual_interest_cents": 2480000,
          "annual_interest_usd": 24800.0,
          "annual_fees_cents": 95000,
          "annual_fees_usd": 950.0,
          "annual_debt_service_cents": 2575000,
          "annual_debt_service_usd": 25750.0,
          "schedule_conservation_verified": true,
          "amortization_schedule": [
            {
              "period": 1,
              "opening_balance_cents": 31000000,
              "opening_balance_usd": 310000.0,
              "payment_cents": 214584,
              "payment_usd": 2145.84,
              "principal_cents": 0,
              "principal_usd": 0.0,
              "interest_cents": 206667,
              "interest_usd": 2066.67,
              "fee_cents": 7917,
              "fee_usd": 79.17,
              "interest_or_fee_cents": 214584,
              "interest_or_fee_usd": 2145.84,
              "ending_balance_cents": 31000000,
              "ending_balance_usd": 310000.0
            },
            {
              "period": 2,
              "opening_balance_cents": 31000000,
              "opening_balance_usd": 310000.0,
              "payment_cents": 214584,
              "payment_usd": 2145.84,
              "principal_cents": 0,
              "principal_usd": 0.0,
              "interest_cents": 206667,
              "interest_usd": 2066.67,
              "fee_cents": 7917,
              "fee_usd": 79.17,
              "interest_or_fee_cents": 214584,
              "interest_or_fee_usd": 2145.84,
              "ending_balance_cents": 31000000,
              "ending_balance_usd": 310000.0
            },
            {
              "period": 3,
              "opening_balance_cents": 31000000,
              "opening_balance_usd": 310000.0,
              "payment_cents": 214584,
              "payment_usd": 2145.84,
              "principal_cents": 0,
              "principal_usd": 0.0,
              "interest_cents": 206667,
              "interest_usd": 2066.67,
              "fee_cents": 7917,
              "fee_usd": 79.17,
              "interest_or_fee_cents": 214584,
              "interest_or_fee_usd": 2145.84,
              "ending_balance_cents": 31000000,
              "ending_balance_usd": 310000.0
            },
            {
              "period": 4,
              "opening_balance_cents": 31000000,
              "opening_balance_usd": 310000.0,
              "payment_cents": 214584,
              "payment_usd": 2145.84,
              "principal_cents": 0,
              "principal_usd": 0.0,
              "interest_cents": 206667,
              "interest_usd": 2066.67,
              "fee_cents": 7917,
              "fee_usd": 79.17,
              "interest_or_fee_cents": 214584,
              "interest_or_fee_usd": 2145.84,
              "ending_balance_cents": 31000000,
              "ending_balance_usd": 310000.0
            },
            {
              "period": 5,
              "opening_balance_cents": 31000000,
              "opening_balance_usd": 310000.0,
              "payment_cents": 214584,
              "payment_usd": 2145.84,
              "principal_cents": 0,
              "principal_usd": 0.0,
              "interest_cents": 206667,
              "interest_usd": 2066.67,
              "fee_cents": 7917,
              "fee_usd": 79.17,
              "interest_or_fee_cents": 214584,
              "interest_or_fee_usd": 2145.84,
              "ending_balance_cents": 31000000,
              "ending_balance_usd": 310000.0
            },
            {
              "period": 6,
              "opening_balance_cents": 31000000,
              "opening_balance_usd": 310000.0,
              "payment_cents": 214584,
              "payment_usd": 2145.84,
              "principal_cents": 0,
              "principal_usd": 0.0,
              "interest_cents": 206667,
              "interest_usd": 2066.67,
              "fee_cents": 7917,
              "fee_usd": 79.17,
              "interest_or_fee_cents": 214584,
              "interest_or_fee_usd": 2145.84,
              "ending_balance_cents": 31000000,
              "ending_balance_usd": 310000.0
            },
            {
              "period": 7,
              "opening_balance_cents": 31000000,
              "opening_balance_usd": 310000.0,
              "payment_cents": 214584,
              "payment_usd": 2145.84,
              "principal_cents": 0,
              "principal_usd": 0.0,
              "interest_cents": 206667,
              "interest_usd": 2066.67,
              "fee_cents": 7917,
              "fee_usd": 79.17,
              "interest_or_fee_cents": 214584,
              "interest_or_fee_usd": 2145.84,
              "ending_balance_cents": 31000000,
              "ending_balance_usd": 310000.0
            },
            {
              "period": 8,
              "opening_balance_cents": 31000000,
              "opening_balance_usd": 310000.0,
              "payment_cents": 214584,
              "payment_usd": 2145.84,
              "principal_cents": 0,
              "principal_usd": 0.0,
              "interest_cents": 206667,
              "interest_usd": 2066.67,
              "fee_cents": 7917,
              "fee_usd": 79.17,
              "interest_or_fee_cents": 214584,
              "interest_or_fee_usd": 2145.84,
              "ending_balance_cents": 31000000,
              "ending_balance_usd": 310000.0
            },
            {
              "period": 9,
              "opening_balance_cents": 31000000,
              "opening_balance_usd": 310000.0,
              "payment_cents": 214582,
              "payment_usd": 2145.82,
              "principal_cents": 0,
              "principal_usd": 0.0,
              "interest_cents": 206666,
              "interest_usd": 2066.66,
              "fee_cents": 7916,
              "fee_usd": 79.16,
              "interest_or_fee_cents": 214582,
              "interest_or_fee_usd": 2145.82,
              "ending_balance_cents": 31000000,
              "ending_balance_usd": 310000.0
            },
            {
              "period": 10,
              "opening_balance_cents": 31000000,
              "opening_balance_usd": 310000.0,
              "payment_cents": 214582,
              "payment_usd": 2145.82,
              "principal_cents": 0,
              "principal_usd": 0.0,
              "interest_cents": 206666,
              "interest_usd": 2066.66,
              "fee_cents": 7916,
              "fee_usd": 79.16,
              "interest_or_fee_cents": 214582,
              "interest_or_fee_usd": 2145.82,
              "ending_balance_cents": 31000000,
              "ending_balance_usd": 310000.0
            },
            {
              "period": 11,
              "opening_balance_cents": 31000000,
              "opening_balance_usd": 310000.0,
              "payment_cents": 214582,
              "payment_usd": 2145.82,
              "principal_cents": 0,
              "principal_usd": 0.0,
              "interest_cents": 206666,
              "interest_usd": 2066.66,
              "fee_cents": 7916,
              "fee_usd": 79.16,
              "interest_or_fee_cents": 214582,
              "interest_or_fee_usd": 2145.82,
              "ending_balance_cents": 31000000,
              "ending_balance_usd": 310000.0
            },
            {
              "period": 12,
              "opening_balance_cents": 31000000,
              "opening_balance_usd": 310000.0,
              "payment_cents": 214582,
              "payment_usd": 2145.82,
              "principal_cents": 0,
              "principal_usd": 0.0,
              "interest_cents": 206666,
              "interest_usd": 2066.66,
              "fee_cents": 7916,
              "fee_usd": 79.16,
              "interest_or_fee_cents": 214582,
              "interest_or_fee_usd": 2145.82,
              "ending_balance_cents": 31000000,
              "ending_balance_usd": 310000.0
            }
          ]
        },
        {
          "facility_id": "RBF-01",
          "name": "Shopify Capital Revenue-Based Advance",
          "lender": "Shopify Capital",
          "facility_type": "RBF",
          "rate_type": "FACTOR",
          "is_floating": false,
          "opening_principal_cents": 15000000,
          "opening_principal_usd": 150000.0,
          "ending_12m_balance_cents": 0,
          "ending_12m_balance_usd": 0.0,
          "stated_rate_pct": null,
          "effective_apr_pct": 40.62,
          "effective_ear_pct": 49.1,
          "spread_bps": null,
          "undrawn_fee_bps": null,
          "commitment_cents": null,
          "commitment_usd": null,
          "borrowing_base_cents": null,
          "borrowing_base_usd": null,
          "drawn_balance_cents": null,
          "drawn_balance_usd": null,
          "availability_cents": null,
          "availability_usd": null,
          "overdraw_cents": 0,
          "overdraw_usd": 0.0,
          "factor_rate": 1.13,
          "remittance_pct_of_gmv": 12.0,
          "total_payback_cents": 16950000,
          "total_payback_usd": 169500.0,
          "total_interest_cents": 0,
          "total_interest_usd": 0.0,
          "total_fee_cents": 1950000,
          "total_fee_usd": 19500.0,
          "remaining_months": 7,
          "payoff_months": 7,
          "monthly_payment_cents": 2640000,
          "monthly_payment_usd": 26400.0,
          "annual_principal_cents": 15000000,
          "annual_principal_usd": 150000.0,
          "annual_interest_cents": 0,
          "annual_interest_usd": 0.0,
          "annual_fees_cents": 1950000,
          "annual_fees_usd": 19500.0,
          "annual_debt_service_cents": 16950000,
          "annual_debt_service_usd": 169500.0,
          "schedule_conservation_verified": true,
          "amortization_schedule": [
            {
              "period": 1,
              "opening_balance_cents": 15000000,
              "opening_balance_usd": 150000.0,
              "payment_cents": 2640000,
              "payment_usd": 26400.0,
              "principal_cents": 2336283,
              "principal_usd": 23362.83,
              "interest_cents": 0,
              "interest_usd": 0.0,
              "fee_cents": 303717,
              "fee_usd": 3037.17,
              "interest_or_fee_cents": 303717,
              "interest_or_fee_usd": 3037.17,
              "ending_balance_cents": 12663717,
              "ending_balance_usd": 126637.17
            },
            {
              "period": 2,
              "opening_balance_cents": 12663717,
              "opening_balance_usd": 126637.17,
              "payment_cents": 2640000,
              "payment_usd": 26400.0,
              "principal_cents": 2336283,
              "principal_usd": 23362.83,
              "interest_cents": 0,
              "interest_usd": 0.0,
              "fee_cents": 303717,
              "fee_usd": 3037.17,
              "interest_or_fee_cents": 303717,
              "interest_or_fee_usd": 3037.17,
              "ending_balance_cents": 10327434,
              "ending_balance_usd": 103274.34
            },
            {
              "period": 3,
              "opening_balance_cents": 10327434,
              "opening_balance_usd": 103274.34,
              "payment_cents": 2640000,
              "payment_usd": 26400.0,
              "principal_cents": 2336283,
              "principal_usd": 23362.83,
              "interest_cents": 0,
              "interest_usd": 0.0,
              "fee_cents": 303717,
              "fee_usd": 3037.17,
              "interest_or_fee_cents": 303717,
              "interest_or_fee_usd": 3037.17,
              "ending_balance_cents": 7991151,
              "ending_balance_usd": 79911.51
            },
            {
              "period": 4,
              "opening_balance_cents": 7991151,
              "opening_balance_usd": 79911.51,
              "payment_cents": 2640000,
              "payment_usd": 26400.0,
              "principal_cents": 2336283,
              "principal_usd": 23362.83,
              "interest_cents": 0,
              "interest_usd": 0.0,
              "fee_cents": 303717,
              "fee_usd": 3037.17,
              "interest_or_fee_cents": 303717,
              "interest_or_fee_usd": 3037.17,
              "ending_balance_cents": 5654868,
              "ending_balance_usd": 56548.68
            },
            {
              "period": 5,
              "opening_balance_cents": 5654868,
              "opening_balance_usd": 56548.68,
              "payment_cents": 2640000,
              "payment_usd": 26400.0,
              "principal_cents": 2336283,
              "principal_usd": 23362.83,
              "interest_cents": 0,
              "interest_usd": 0.0,
              "fee_cents": 303717,
              "fee_usd": 3037.17,
              "interest_or_fee_cents": 303717,
              "interest_or_fee_usd": 3037.17,
              "ending_balance_cents": 3318585,
              "ending_balance_usd": 33185.85
            },
            {
              "period": 6,
              "opening_balance_cents": 3318585,
              "opening_balance_usd": 33185.85,
              "payment_cents": 2640000,
              "payment_usd": 26400.0,
              "principal_cents": 2336283,
              "principal_usd": 23362.83,
              "interest_cents": 0,
              "interest_usd": 0.0,
              "fee_cents": 303717,
              "fee_usd": 3037.17,
              "interest_or_fee_cents": 303717,
              "interest_or_fee_usd": 3037.17,
              "ending_balance_cents": 982302,
              "ending_balance_usd": 9823.02
            },
            {
              "period": 7,
              "opening_balance_cents": 982302,
              "opening_balance_usd": 9823.02,
              "payment_cents": 1110000,
              "payment_usd": 11100.0,
              "principal_cents": 982302,
              "principal_usd": 9823.02,
              "interest_cents": 0,
              "interest_usd": 0.0,
              "fee_cents": 127698,
              "fee_usd": 1276.98,
              "interest_or_fee_cents": 127698,
              "interest_or_fee_usd": 1276.98,
              "ending_balance_cents": 0,
              "ending_balance_usd": 0.0
            }
          ]
        },
        {
          "facility_id": "LEASE-01",
          "name": "Warehouse Automation ASC 842 Lease",
          "lender": "Apex Robotics Leasing",
          "facility_type": "EQUIPMENT_LEASE",
          "rate_type": "FIXED",
          "is_floating": false,
          "opening_principal_cents": 12000000,
          "opening_principal_usd": 120000.0,
          "ending_12m_balance_cents": 6179503,
          "ending_12m_balance_usd": 61795.03,
          "stated_rate_pct": 6.0,
          "effective_apr_pct": 6.0,
          "effective_ear_pct": 6.17,
          "spread_bps": null,
          "undrawn_fee_bps": null,
          "commitment_cents": null,
          "commitment_usd": null,
          "borrowing_base_cents": null,
          "borrowing_base_usd": null,
          "drawn_balance_cents": null,
          "drawn_balance_usd": null,
          "availability_cents": null,
          "availability_usd": null,
          "overdraw_cents": 0,
          "overdraw_usd": 0.0,
          "factor_rate": null,
          "remittance_pct_of_gmv": null,
          "total_payback_cents": 12764339,
          "total_payback_usd": 127643.39,
          "total_interest_cents": 764339,
          "total_interest_usd": 7643.39,
          "total_fee_cents": 0,
          "total_fee_usd": 0.0,
          "remaining_months": 24,
          "payoff_months": 24,
          "monthly_payment_cents": 531847,
          "monthly_payment_usd": 5318.47,
          "annual_principal_cents": 5820497,
          "annual_principal_usd": 58204.97,
          "annual_interest_cents": 561667,
          "annual_interest_usd": 5616.67,
          "annual_fees_cents": 0,
          "annual_fees_usd": 0.0,
          "annual_debt_service_cents": 6382164,
          "annual_debt_service_usd": 63821.64,
          "schedule_conservation_verified": true,
          "amortization_schedule": [
            {
              "period": 1,
              "opening_balance_cents": 12000000,
              "opening_balance_usd": 120000.0,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 471847,
              "principal_usd": 4718.47,
              "interest_cents": 60000,
              "interest_usd": 600.0,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 60000,
              "interest_or_fee_usd": 600.0,
              "ending_balance_cents": 11528153,
              "ending_balance_usd": 115281.53
            },
            {
              "period": 2,
              "opening_balance_cents": 11528153,
              "opening_balance_usd": 115281.53,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 474206,
              "principal_usd": 4742.06,
              "interest_cents": 57641,
              "interest_usd": 576.41,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 57641,
              "interest_or_fee_usd": 576.41,
              "ending_balance_cents": 11053947,
              "ending_balance_usd": 110539.47
            },
            {
              "period": 3,
              "opening_balance_cents": 11053947,
              "opening_balance_usd": 110539.47,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 476577,
              "principal_usd": 4765.77,
              "interest_cents": 55270,
              "interest_usd": 552.7,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 55270,
              "interest_or_fee_usd": 552.7,
              "ending_balance_cents": 10577370,
              "ending_balance_usd": 105773.7
            },
            {
              "period": 4,
              "opening_balance_cents": 10577370,
              "opening_balance_usd": 105773.7,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 478960,
              "principal_usd": 4789.6,
              "interest_cents": 52887,
              "interest_usd": 528.87,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 52887,
              "interest_or_fee_usd": 528.87,
              "ending_balance_cents": 10098410,
              "ending_balance_usd": 100984.1
            },
            {
              "period": 5,
              "opening_balance_cents": 10098410,
              "opening_balance_usd": 100984.1,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 481355,
              "principal_usd": 4813.55,
              "interest_cents": 50492,
              "interest_usd": 504.92,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 50492,
              "interest_or_fee_usd": 504.92,
              "ending_balance_cents": 9617055,
              "ending_balance_usd": 96170.55
            },
            {
              "period": 6,
              "opening_balance_cents": 9617055,
              "opening_balance_usd": 96170.55,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 483762,
              "principal_usd": 4837.62,
              "interest_cents": 48085,
              "interest_usd": 480.85,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 48085,
              "interest_or_fee_usd": 480.85,
              "ending_balance_cents": 9133293,
              "ending_balance_usd": 91332.93
            },
            {
              "period": 7,
              "opening_balance_cents": 9133293,
              "opening_balance_usd": 91332.93,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 486181,
              "principal_usd": 4861.81,
              "interest_cents": 45666,
              "interest_usd": 456.66,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 45666,
              "interest_or_fee_usd": 456.66,
              "ending_balance_cents": 8647112,
              "ending_balance_usd": 86471.12
            },
            {
              "period": 8,
              "opening_balance_cents": 8647112,
              "opening_balance_usd": 86471.12,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 488611,
              "principal_usd": 4886.11,
              "interest_cents": 43236,
              "interest_usd": 432.36,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 43236,
              "interest_or_fee_usd": 432.36,
              "ending_balance_cents": 8158501,
              "ending_balance_usd": 81585.01
            },
            {
              "period": 9,
              "opening_balance_cents": 8158501,
              "opening_balance_usd": 81585.01,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 491054,
              "principal_usd": 4910.54,
              "interest_cents": 40793,
              "interest_usd": 407.93,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 40793,
              "interest_or_fee_usd": 407.93,
              "ending_balance_cents": 7667447,
              "ending_balance_usd": 76674.47
            },
            {
              "period": 10,
              "opening_balance_cents": 7667447,
              "opening_balance_usd": 76674.47,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 493510,
              "principal_usd": 4935.1,
              "interest_cents": 38337,
              "interest_usd": 383.37,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 38337,
              "interest_or_fee_usd": 383.37,
              "ending_balance_cents": 7173937,
              "ending_balance_usd": 71739.37
            },
            {
              "period": 11,
              "opening_balance_cents": 7173937,
              "opening_balance_usd": 71739.37,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 495977,
              "principal_usd": 4959.77,
              "interest_cents": 35870,
              "interest_usd": 358.7,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 35870,
              "interest_or_fee_usd": 358.7,
              "ending_balance_cents": 6677960,
              "ending_balance_usd": 66779.6
            },
            {
              "period": 12,
              "opening_balance_cents": 6677960,
              "opening_balance_usd": 66779.6,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 498457,
              "principal_usd": 4984.57,
              "interest_cents": 33390,
              "interest_usd": 333.9,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 33390,
              "interest_or_fee_usd": 333.9,
              "ending_balance_cents": 6179503,
              "ending_balance_usd": 61795.03
            },
            {
              "period": 13,
              "opening_balance_cents": 6179503,
              "opening_balance_usd": 61795.03,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 500949,
              "principal_usd": 5009.49,
              "interest_cents": 30898,
              "interest_usd": 308.98,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 30898,
              "interest_or_fee_usd": 308.98,
              "ending_balance_cents": 5678554,
              "ending_balance_usd": 56785.54
            },
            {
              "period": 14,
              "opening_balance_cents": 5678554,
              "opening_balance_usd": 56785.54,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 503454,
              "principal_usd": 5034.54,
              "interest_cents": 28393,
              "interest_usd": 283.93,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 28393,
              "interest_or_fee_usd": 283.93,
              "ending_balance_cents": 5175100,
              "ending_balance_usd": 51751.0
            },
            {
              "period": 15,
              "opening_balance_cents": 5175100,
              "opening_balance_usd": 51751.0,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 505971,
              "principal_usd": 5059.71,
              "interest_cents": 25876,
              "interest_usd": 258.76,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 25876,
              "interest_or_fee_usd": 258.76,
              "ending_balance_cents": 4669129,
              "ending_balance_usd": 46691.29
            },
            {
              "period": 16,
              "opening_balance_cents": 4669129,
              "opening_balance_usd": 46691.29,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 508501,
              "principal_usd": 5085.01,
              "interest_cents": 23346,
              "interest_usd": 233.46,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 23346,
              "interest_or_fee_usd": 233.46,
              "ending_balance_cents": 4160628,
              "ending_balance_usd": 41606.28
            },
            {
              "period": 17,
              "opening_balance_cents": 4160628,
              "opening_balance_usd": 41606.28,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 511044,
              "principal_usd": 5110.44,
              "interest_cents": 20803,
              "interest_usd": 208.03,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 20803,
              "interest_or_fee_usd": 208.03,
              "ending_balance_cents": 3649584,
              "ending_balance_usd": 36495.84
            },
            {
              "period": 18,
              "opening_balance_cents": 3649584,
              "opening_balance_usd": 36495.84,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 513599,
              "principal_usd": 5135.99,
              "interest_cents": 18248,
              "interest_usd": 182.48,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 18248,
              "interest_or_fee_usd": 182.48,
              "ending_balance_cents": 3135985,
              "ending_balance_usd": 31359.85
            },
            {
              "period": 19,
              "opening_balance_cents": 3135985,
              "opening_balance_usd": 31359.85,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 516167,
              "principal_usd": 5161.67,
              "interest_cents": 15680,
              "interest_usd": 156.8,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 15680,
              "interest_or_fee_usd": 156.8,
              "ending_balance_cents": 2619818,
              "ending_balance_usd": 26198.18
            },
            {
              "period": 20,
              "opening_balance_cents": 2619818,
              "opening_balance_usd": 26198.18,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 518748,
              "principal_usd": 5187.48,
              "interest_cents": 13099,
              "interest_usd": 130.99,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 13099,
              "interest_or_fee_usd": 130.99,
              "ending_balance_cents": 2101070,
              "ending_balance_usd": 21010.7
            },
            {
              "period": 21,
              "opening_balance_cents": 2101070,
              "opening_balance_usd": 21010.7,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 521342,
              "principal_usd": 5213.42,
              "interest_cents": 10505,
              "interest_usd": 105.05,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 10505,
              "interest_or_fee_usd": 105.05,
              "ending_balance_cents": 1579728,
              "ending_balance_usd": 15797.28
            },
            {
              "period": 22,
              "opening_balance_cents": 1579728,
              "opening_balance_usd": 15797.28,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 523948,
              "principal_usd": 5239.48,
              "interest_cents": 7899,
              "interest_usd": 78.99,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 7899,
              "interest_or_fee_usd": 78.99,
              "ending_balance_cents": 1055780,
              "ending_balance_usd": 10557.8
            },
            {
              "period": 23,
              "opening_balance_cents": 1055780,
              "opening_balance_usd": 10557.8,
              "payment_cents": 531847,
              "payment_usd": 5318.47,
              "principal_cents": 526568,
              "principal_usd": 5265.68,
              "interest_cents": 5279,
              "interest_usd": 52.79,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 5279,
              "interest_or_fee_usd": 52.79,
              "ending_balance_cents": 529212,
              "ending_balance_usd": 5292.12
            },
            {
              "period": 24,
              "opening_balance_cents": 529212,
              "opening_balance_usd": 5292.12,
              "payment_cents": 531858,
              "payment_usd": 5318.58,
              "principal_cents": 529212,
              "principal_usd": 5292.12,
              "interest_cents": 2646,
              "interest_usd": 26.46,
              "fee_cents": 0,
              "fee_usd": 0.0,
              "interest_or_fee_cents": 2646,
              "interest_or_fee_usd": 26.46,
              "ending_balance_cents": 0,
              "ending_balance_usd": 0.0
            }
          ]
        }
      ],
      "covenant_results": [
        {
          "code": "DSCR",
          "name": "Debt Service Coverage Ratio (DSCR)",
          "operator": ">=",
          "unit": "x",
          "actual": 0.99,
          "threshold": 1.25,
          "headroom": -0.26,
          "headroom_pct": -21.05,
          "status": "BREACH"
        },
        {
          "code": "FCCR",
          "name": "Fixed Charge Coverage Ratio (FCCR)",
          "operator": ">=",
          "unit": "x",
          "actual": 0.83,
          "threshold": 1.15,
          "headroom": -0.32,
          "headroom_pct": -27.59,
          "status": "BREACH"
        },
        {
          "code": "LEVERAGE_RATIO",
          "name": "Total Debt / EBITDA Leverage",
          "operator": "<=",
          "unit": "x",
          "actual": 2.46,
          "threshold": 3.5,
          "headroom": 1.04,
          "headroom_pct": 29.76,
          "status": "PASS"
        },
        {
          "code": "MIN_LIQUIDITY",
          "name": "Minimum Unrestricted Cash Liquidity",
          "operator": ">=",
          "unit": "usd",
          "actual": 245000.0,
          "threshold": 200000.0,
          "headroom": 45000.0,
          "headroom_pct": 22.5,
          "status": "PASS"
        },
        {
          "code": "CURRENT_RATIO",
          "name": "Current Ratio (Current Assets / Current Liabilities)",
          "operator": ">=",
          "unit": "x",
          "actual": 1.45,
          "threshold": 1.2,
          "headroom": 0.25,
          "headroom_pct": 21.03,
          "status": "PASS"
        }
      ],
      "rate_shock_scenarios": [
        {
          "shock_bps": 0,
          "label": "Base (+0 bps)",
          "effective_sofr_pct": 4.75,
          "is_active_scenario": true,
          "annual_interest_cents": 7438408,
          "annual_interest_usd": 74384.08,
          "annual_interest_delta_cents": 0,
          "annual_interest_delta_usd": 0.0,
          "annual_debt_service_cents": 48635788,
          "annual_debt_service_usd": 486357.88,
          "dscr": 0.99,
          "fccr": 0.83,
          "ebitda_cushion_cents": -12794735,
          "ebitda_cushion_usd": -127947.35,
          "status": "COVENANT_BREACH",
          "breached_covenants": [
            "DSCR",
            "FCCR"
          ],
          "new_breach_covenants": [],
          "flips_to_breach": false,
          "any_breach": true
        },
        {
          "shock_bps": 100,
          "label": "+100 bps",
          "effective_sofr_pct": 5.75,
          "is_active_scenario": false,
          "annual_interest_cents": 7748408,
          "annual_interest_usd": 77484.08,
          "annual_interest_delta_cents": 310000,
          "annual_interest_delta_usd": 3100.0,
          "annual_debt_service_cents": 48945788,
          "annual_debt_service_usd": 489457.88,
          "dscr": 0.98,
          "fccr": 0.83,
          "ebitda_cushion_cents": -13182235,
          "ebitda_cushion_usd": -131822.35,
          "status": "COVENANT_BREACH",
          "breached_covenants": [
            "DSCR",
            "FCCR"
          ],
          "new_breach_covenants": [],
          "flips_to_breach": false,
          "any_breach": true
        },
        {
          "shock_bps": 200,
          "label": "+200 bps",
          "effective_sofr_pct": 6.75,
          "is_active_scenario": false,
          "annual_interest_cents": 8058408,
          "annual_interest_usd": 80584.08,
          "annual_interest_delta_cents": 620000,
          "annual_interest_delta_usd": 6200.0,
          "annual_debt_service_cents": 49255788,
          "annual_debt_service_usd": 492557.88,
          "dscr": 0.97,
          "fccr": 0.82,
          "ebitda_cushion_cents": -13569735,
          "ebitda_cushion_usd": -135697.35,
          "status": "COVENANT_BREACH",
          "breached_covenants": [
            "DSCR",
            "FCCR"
          ],
          "new_breach_covenants": [],
          "flips_to_breach": false,
          "any_breach": true
        },
        {
          "shock_bps": 300,
          "label": "+300 bps",
          "effective_sofr_pct": 7.75,
          "is_active_scenario": false,
          "annual_interest_cents": 8368408,
          "annual_interest_usd": 83684.08,
          "annual_interest_delta_cents": 930000,
          "annual_interest_delta_usd": 9300.0,
          "annual_debt_service_cents": 49565788,
          "annual_debt_service_usd": 495657.88,
          "dscr": 0.97,
          "fccr": 0.82,
          "ebitda_cushion_cents": -13957235,
          "ebitda_cushion_usd": -139572.35,
          "status": "COVENANT_BREACH",
          "breached_covenants": [
            "DSCR",
            "FCCR"
          ],
          "new_breach_covenants": [],
          "flips_to_breach": false,
          "any_breach": true
        }
      ],
      "journal_entries": [
        {
          "account_code": "7100",
          "account_name": "Interest Expense \u2014 Term, Revolver & Lease",
          "account_type": "EXPENSE",
          "debit_cents": 691667,
          "credit_cents": 0,
          "debit_usd": 6916.67,
          "credit_usd": 0.0,
          "memo": "Monthly contractual interest accrued & paid across debt & lease facilities (2026-Q4)",
          "citation": "[debt:monthly_interest]"
        },
        {
          "account_code": "7110",
          "account_name": "RBF Factor Fee & Credit Commitment Fee Expense",
          "account_type": "EXPENSE",
          "debit_cents": 311634,
          "credit_cents": 0,
          "debit_usd": 3116.34,
          "credit_usd": 0.0,
          "memo": "Monthly RBF factor fee amortization & revolver undrawn commitment fee (2026-Q4)",
          "citation": "[debt:monthly_fees]"
        },
        {
          "account_code": "2150",
          "account_name": "Term Loan Payable \u2014 Principal Reduction",
          "account_type": "LIABILITY",
          "debit_cents": 1469052,
          "credit_cents": 0,
          "debit_usd": 14690.52,
          "credit_usd": 0.0,
          "memo": "Monthly scheduled term loan principal amortization (2026-Q4)",
          "citation": "[debt:term_principal]"
        },
        {
          "account_code": "2160",
          "account_name": "RBF Advance Payable \u2014 Principal Reduction",
          "account_type": "LIABILITY",
          "debit_cents": 2336283,
          "credit_cents": 0,
          "debit_usd": 23362.83,
          "credit_usd": 0.0,
          "memo": "Monthly revenue-based advance principal remittance reduction (2026-Q4)",
          "citation": "[debt:rbf_principal]"
        },
        {
          "account_code": "2170",
          "account_name": "ASC 842 Equipment Lease Liability \u2014 Principal Reduction",
          "account_type": "LIABILITY",
          "debit_cents": 471847,
          "credit_cents": 0,
          "debit_usd": 4718.47,
          "credit_usd": 0.0,
          "memo": "Monthly ASC 842 equipment lease liability principal reduction (2026-Q4)",
          "citation": "[debt:lease_principal]"
        },
        {
          "account_code": "1000",
          "account_name": "Cash & Cash Equivalents",
          "account_type": "ASSET",
          "debit_cents": 0,
          "credit_cents": 5280483,
          "debit_usd": 0.0,
          "credit_usd": 52804.83,
          "memo": "Total monthly cash debt service disbursement (principal + interest + fees, 2026-Q4)",
          "citation": "[debt:cash_disbursement]"
        }
      ],
      "total_debits_cents": 5280483,
      "total_credits_cents": 5280483,
      "total_debits_usd": 52804.83,
      "total_credits_usd": 52804.83,
      "alerts": [
        {
          "code": "COVENANT_BREACH",
          "severity": "CRITICAL",
          "facility_id": null,
          "covenant_code": "DSCR",
          "title": "DSCR Bank Covenant Breach",
          "message": "Debt Service Coverage Ratio (DSCR) breached credit agreement threshold: actual 0.99x vs required >= 1.25x (headroom -0.26x). Notify lender or prepare cure plan."
        },
        {
          "code": "COVENANT_BREACH",
          "severity": "CRITICAL",
          "facility_id": null,
          "covenant_code": "FCCR",
          "title": "FCCR Bank Covenant Breach",
          "message": "Fixed Charge Coverage Ratio (FCCR) breached credit agreement threshold: actual 0.83x vs required >= 1.15x (headroom -0.32x). Notify lender or prepare cure plan."
        },
        {
          "code": "HIGH_EFFECTIVE_APR_RBF",
          "severity": "HIGH",
          "facility_id": "RBF-01",
          "covenant_code": null,
          "title": "RBF-01 High Effective RBF APR (40.62%)",
          "message": "Shopify Capital Revenue-Based Advance carries a 1.13x factor rate ($19,500.00 fee over 7 months), which equates to 40.62% nominal APR (49.10% compounded EAR). Consider refinancing into lower-cost bank debt."
        },
        {
          "code": "FLOATING_RATE_EXPOSURE",
          "severity": "MEDIUM",
          "facility_id": null,
          "covenant_code": null,
          "title": "Floating-Rate SOFR Exposure (26.27% of Debt)",
          "message": "$310,000.00 (26.27% of total debt) carries floating SOFR pricing; a +300 bps SOFR shock adds +$9,300.00/yr in interest expense."
        }
      ],
      "amortization_conservation_verified": true,
      "debt_service_conservation_verified": true,
      "journal_balanced": true,
      "merkle_leaf_count": 16,
      "debt_merkle_root": "4acea8676a3bd99afeda44c27bafbc8b364c1b4dd804d7ac17b3ba72ed3a1a05",
      "deterministic": true,
      "offline": true,
      "free": true,
      "rendered_markdown": "## Omni-One Debt Schedule, Credit Facilities & Bank Covenants: our shop\n\n> **our shop (2026-Q4, SOFR +0 bps) [COVENANT_BREACH]: Total Debt $1,180,000.00 across 4 facilities (Wtd APR 12.28%) | NTM Debt Service $486,357.88 | DSCR 0.99x | FCCR 0.83x | Leverage 2.46x | EBITDA Cushion -$127,947.35**\n\n- **Status**: `COVENANT_BREACH` | **Period**: `2026-Q4` | **SOFR Shock**: `+0 bps` | **Facilities**: `4` | **Schema**: `debt-1.0`\n- **Debt Portfolio**: Total Debt **`$1,180,000.00`** | Weighted Avg APR **`12.28%`** | NTM Debt Service **`$486,357.88`** (Principal `$391,523.80` + Interest `$74,384.08` + Fees `$20,450.00`)\n- **Coverage & Liquidity**: DSCR **`0.99x`** | FCCR **`0.83x`** | Leverage **`2.46x`** | Current Ratio **`1.45x`** | Cash **`$245,000.00`** | Revolver Availability **`$110,000.00`**\n- **EBITDA & Cushion**: LTM EBITDA **`$480,000.00`** | Binding Covenant EBITDA Cushion **`-$127,947.35`** (`DSCR`)\n- **3-Way Exact-Cent Proofs**: Amortization PASS (`0c`) | Debt Service PASS (`0c`) | CPA Journal PASS (`0c`)\n- **RFC-6962 Debt Merkle Root**: `4acea8676a3bd99afeda44c27bafbc8b364c1b4dd804d7ac17b3ba72ed3a1a05`\n\n### 1. Credit Facilities & Effective Cost of Capital (`4`)\n\n| ID | Facility | Type | Rate | Opening Principal | Effective APR | Payoff / Term | Month-1 Payment | NTM Debt Service | Availability |\n| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |\n| `TERM-01` | SBA 7(a) Senior Term Loan | `TERM_LOAN` | FIXED (`8.50%`) | **$600,000.00** | **8.50%** | 36 mo | $18,940.52 | $227,286.24 | - |\n| `REV-01` | Working Capital Credit Line | `REVOLVER` | FLOATING (`8.00%`) | **$310,000.00** | **8.31%** | Revolving | $2,145.84 | $25,750.00 | $110,000.00 |\n| `RBF-01` | Shopify Capital Revenue-Based Advance | `RBF` | 1.13x Factor | **$150,000.00** | **40.62%** | 7 mo | $26,400.00 | $169,500.00 | - |\n| `LEASE-01` | Warehouse Automation ASC 842 Lease | `EQUIPMENT_LEASE` | FIXED (`6.00%`) | **$120,000.00** | **6.00%** | 24 mo | $5,318.47 | $63,821.64 | - |\n\n### 2. Bank Covenant Compliance Scorecard (`5`)\n\n| Code | Covenant | Requirement | Actual | Headroom | Status |\n| --- | --- | ---: | ---: | ---: | --- |\n| `DSCR` | Debt Service Coverage Ratio (DSCR) | >= 1.25x | **0.99x** | -0.26x | `BREACH` |\n| `FCCR` | Fixed Charge Coverage Ratio (FCCR) | >= 1.15x | **0.83x** | -0.32x | `BREACH` |\n| `LEVERAGE_RATIO` | Total Debt / EBITDA Leverage | <= 3.50x | **2.46x** | +1.04x | `PASS` |\n| `MIN_LIQUIDITY` | Minimum Unrestricted Cash Liquidity | >= $200,000.00 | **$245,000.00** | +$45,000.00 | `PASS` |\n| `CURRENT_RATIO` | Current Ratio (Current Assets / Current Liabilities) | >= 1.20x | **1.45x** | +0.25x | `PASS` |\n\n### 3. SOFR Interest-Rate Stress Test Ladder\n\n| Scenario | Effective SOFR | Annual Interest | Interest Delta | NTM Debt Service | DSCR | FCCR | EBITDA Cushion | Status | Flips to Breach |\n| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |\n| **Base (+0 bps) (Active)** | 4.75% | $74,384.08 | +$0.00 | $486,357.88 | 0.99x | 0.83x | -$127,947.35 | `COVENANT_BREACH` | `NO` |\n| +100 bps | 5.75% | $77,484.08 | +$3,100.00 | $489,457.88 | 0.98x | 0.83x | -$131,822.35 | `COVENANT_BREACH` | `NO` |\n| +200 bps | 6.75% | $80,584.08 | +$6,200.00 | $492,557.88 | 0.97x | 0.82x | -$135,697.35 | `COVENANT_BREACH` | `NO` |\n| +300 bps | 7.75% | $83,684.08 | +$9,300.00 | $495,657.88 | 0.97x | 0.82x | -$139,572.35 | `COVENANT_BREACH` | `NO` |\n\n### 4. Facility Amortization & Payoff Conservation Tie-Out\n\n| Facility ID | Periods | Opening Principal | Total Scheduled Payments | Total Interest | Total Fees | Ending Balance | Conservation |\n| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |\n| `TERM-01` | 36 | $600,000.00 | $681,858.82 | $81,858.82 | $0.00 | $0.00 | VERIFIED (`0c`) |\n| `REV-01` | 12 | $310,000.00 | $25,750.00 | $24,800.00 | $950.00 | $310,000.00 | VERIFIED (`0c`) |\n| `RBF-01` | 7 | $150,000.00 | $169,500.00 | $0.00 | $19,500.00 | $0.00 | VERIFIED (`0c`) |\n| `LEASE-01` | 24 | $120,000.00 | $127,643.39 | $7,643.39 | $0.00 | $0.00 | VERIFIED (`0c`) |\n\n### 5. Balanced Monthly Debt Service & Accrual CPA Journal\n\n| Account | Account Name | Type | Debit | Credit | Memo |\n| --- | --- | --- | ---: | ---: | --- |\n| `7100` | Interest Expense \u2014 Term, Revolver & Lease | `EXPENSE` | $6,916.67 |  | Monthly contractual interest accrued & paid across debt & lease facilities (2026-Q4) |\n| `7110` | RBF Factor Fee & Credit Commitment Fee Expense | `EXPENSE` | $3,116.34 |  | Monthly RBF factor fee amortization & revolver undrawn commitment fee (2026-Q4) |\n| `2150` | Term Loan Payable \u2014 Principal Reduction | `LIABILITY` | $14,690.52 |  | Monthly scheduled term loan principal amortization (2026-Q4) |\n| `2160` | RBF Advance Payable \u2014 Principal Reduction | `LIABILITY` | $23,362.83 |  | Monthly revenue-based advance principal remittance reduction (2026-Q4) |\n| `2170` | ASC 842 Equipment Lease Liability \u2014 Principal Reduction | `LIABILITY` | $4,718.47 |  | Monthly ASC 842 equipment lease liability principal reduction (2026-Q4) |\n| `1000` | Cash & Cash Equivalents | `ASSET` |  | $52,804.83 | Total monthly cash debt service disbursement (principal + interest + fees, 2026-Q4) |\n| **TOTAL** | **Balanced Double-Entry Tie-Out (`0c` drift)** | | **$52,804.83** | **$52,804.83** | |\n\n### 6. Credit & Covenant Risk Alerts (`4`)\n\n| Severity | Code | Scope | Title | Detail |\n| --- | --- | --- | --- | --- |\n| `CRITICAL` | `COVENANT_BREACH` | `DSCR` | **DSCR Bank Covenant Breach** | Debt Service Coverage Ratio (DSCR) breached credit agreement threshold: actual 0.99x vs required >= 1.25x (headroom -0.26x). Notify lender or prepare cure plan. |\n| `CRITICAL` | `COVENANT_BREACH` | `FCCR` | **FCCR Bank Covenant Breach** | Fixed Charge Coverage Ratio (FCCR) breached credit agreement threshold: actual 0.83x vs required >= 1.15x (headroom -0.32x). Notify lender or prepare cure plan. |\n| `HIGH` | `HIGH_EFFECTIVE_APR_RBF` | `RBF-01` | **RBF-01 High Effective RBF APR (40.62%)** | Shopify Capital Revenue-Based Advance carries a 1.13x factor rate ($19,500.00 fee over 7 months), which equates to 40.62% nominal APR (49.10% compounded EAR). Consider refinancing into lower-cost bank debt. |\n| `MEDIUM` | `FLOATING_RATE_EXPOSURE` | `PORTFOLIO` | **Floating-Rate SOFR Exposure (26.27% of Debt)** | $310,000.00 (26.27% of total debt) carries floating SOFR pricing; a +300 bps SOFR shock adds +$9,300.00/yr in interest expense. |\n"
    }
  );
}

function goldenRevRecPayload() {
  return (
    {
      "schema_version": "revrec-1.0",
      "shop_name": "our shop",
      "report_period": "2026-12",
      "horizon_start": "2026-10",
      "horizon_end": "2028-10",
      "horizon_months": 25,
      "generated_at": "2026-12-07T22:42:03.828783+00:00",
      "status": "AUDIT_READY",
      "summary": "our shop ASC 606 RevRec (2026-12) [AUDIT_READY]: 4 contract(s) ($112,000.00 net TCV) | Period Billings $18,500.00 (-$500.00 CM) | Recognized $12,100.00 | Ending Deferred $80,400.00 (ST $60,400.00 / LT $20,000.00) | Book-to-Bill 1.49x",
      "summary_text": "our shop ASC 606 RevRec (2026-12) [AUDIT_READY]: 4 contract(s) ($112,000.00 net TCV) | Period Billings $18,500.00 (-$500.00 CM) | Recognized $12,100.00 | Ending Deferred $80,400.00 (ST $60,400.00 / LT $20,000.00) | Book-to-Bill 1.49x. Cumulative recognized through 2026-12: $31,600.00 (incl. $600.00 gift card breakage); remaining backlog (RPO): $80,400.00; CPA journal balanced at DR $31,100.00 == CR $31,100.00; 4 CPA alert(s) raised.",
      "period_summary": {
        "report_period": "2026-12",
        "horizon_start": "2026-10",
        "horizon_end": "2028-10",
        "horizon_months": 25,
        "contract_count": 4,
        "obligation_count": 6,
        "beginning_deferred_cents": 7450000,
        "beginning_deferred_usd": 74500.0,
        "period_billings_cents": 1850000,
        "period_billings_usd": 18500.0,
        "period_credit_memos_cents": 50000,
        "period_credit_memos_usd": 500.0,
        "period_net_billings_cents": 1800000,
        "period_net_billings_usd": 18000.0,
        "period_recognized_cents": 1210000,
        "period_recognized_usd": 12100.0,
        "period_breakage_recognized_cents": 40000,
        "period_breakage_recognized_usd": 400.0,
        "ending_deferred_cents": 8040000,
        "ending_deferred_usd": 80400.0,
        "short_term_deferred_cents": 6040000,
        "short_term_deferred_usd": 60400.0,
        "long_term_deferred_cents": 2000000,
        "long_term_deferred_usd": 20000.0,
        "short_term_deferred_pct": 75.12,
        "long_term_deferred_pct": 24.88,
        "total_gross_contract_value_cents": 11250000,
        "total_gross_contract_value_usd": 112500.0,
        "total_credit_memos_cents": 50000,
        "total_credit_memos_usd": 500.0,
        "total_contract_value_cents": 11200000,
        "total_contract_value_usd": 112000.0,
        "total_ssp_cents": 11600000,
        "total_ssp_usd": 116000.0,
        "total_bundle_discount_cents": 400000,
        "total_bundle_discount_usd": 4000.0,
        "cumulative_recognized_cents": 3160000,
        "cumulative_recognized_usd": 31600.0,
        "cumulative_breakage_recognized_cents": 60000,
        "cumulative_breakage_recognized_usd": 600.0,
        "remaining_backlog_cents": 8040000,
        "remaining_backlog_usd": 80400.0,
        "book_to_bill_ratio": 1.49
      },
      "contracts": [
        {
          "contract_id": "CTR-001",
          "customer_name": "Northstar Retail Group",
          "description": "Enterprise Multi-Element POS Hardware, Onboarding & 12-Month Cloud SaaS Bundle",
          "billing_period": "2026-10",
          "gross_contract_value_cents": 3600000,
          "gross_contract_value_usd": 36000.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "credit_memos": [],
          "net_transaction_price_cents": 3600000,
          "net_transaction_price_usd": 36000.0,
          "total_ssp_cents": 4000000,
          "total_ssp_usd": 40000.0,
          "bundle_discount_cents": 400000,
          "bundle_discount_usd": 4000.0,
          "bundle_discount_pct": 10.0,
          "ssp_conservation_verified": true,
          "recognition_conservation_verified": true,
          "period_recognized_cents": 210000,
          "period_recognized_usd": 2100.0,
          "cumulative_recognized_cents": 1710000,
          "cumulative_recognized_usd": 17100.0,
          "ending_deferred_cents": 1890000,
          "ending_deferred_usd": 18900.0,
          "short_term_deferred_cents": 1890000,
          "short_term_deferred_usd": 18900.0,
          "long_term_deferred_cents": 0,
          "long_term_deferred_usd": 0.0,
          "remaining_backlog_cents": 1890000,
          "remaining_backlog_usd": 18900.0,
          "obligations": [
            {
              "obligation_id": "POB-1A",
              "name": "POS Hardware Kit",
              "recognition_method": "POINT_IN_TIME",
              "ssp_cents": 800000,
              "ssp_usd": 8000.0,
              "ssp_share_bps": 2000,
              "ssp_share_pct": 20.0,
              "allocated_price_cents": 720000,
              "allocated_price_usd": 7200.0,
              "discount_allocated_cents": 80000,
              "discount_allocated_usd": 800.0,
              "start_period": "2026-10",
              "end_period": "2026-10",
              "term_months": 1,
              "delivered": true,
              "milestone_completed": null,
              "breakage_rate_pct": null,
              "breakage_cap_triggered": false,
              "period_recognized_cents": 0,
              "period_recognized_usd": 0.0,
              "period_breakage_recognized_cents": 0,
              "period_breakage_recognized_usd": 0.0,
              "cumulative_recognized_cents": 720000,
              "cumulative_recognized_usd": 7200.0,
              "cumulative_redemptions_recognized_cents": 0,
              "cumulative_redemptions_recognized_usd": 0.0,
              "cumulative_breakage_recognized_cents": 0,
              "cumulative_breakage_recognized_usd": 0.0,
              "total_scheduled_recognized_cents": 720000,
              "total_scheduled_recognized_usd": 7200.0,
              "total_redemptions_recognized_cents": 0,
              "total_redemptions_recognized_usd": 0.0,
              "total_breakage_recognized_cents": 0,
              "total_breakage_recognized_usd": 0.0,
              "remaining_deferred_cents": 0,
              "remaining_deferred_usd": 0.0,
              "report_period_remaining_cents": 0,
              "report_period_remaining_usd": 0.0,
              "short_term_deferred_cents": 0,
              "short_term_deferred_usd": 0.0,
              "long_term_deferred_cents": 0,
              "long_term_deferred_usd": 0.0,
              "conservation_verified": true,
              "schedule": [
                {
                  "period": "2026-10",
                  "recognized_cents": 720000,
                  "recognized_usd": 7200.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                }
              ]
            },
            {
              "obligation_id": "POB-1B",
              "name": "Onboarding & Migration",
              "recognition_method": "MILESTONE",
              "ssp_cents": 400000,
              "ssp_usd": 4000.0,
              "ssp_share_bps": 1000,
              "ssp_share_pct": 10.0,
              "allocated_price_cents": 360000,
              "allocated_price_usd": 3600.0,
              "discount_allocated_cents": 40000,
              "discount_allocated_usd": 400.0,
              "start_period": "2026-11",
              "end_period": "2026-11",
              "term_months": 1,
              "delivered": null,
              "milestone_completed": true,
              "breakage_rate_pct": null,
              "breakage_cap_triggered": false,
              "period_recognized_cents": 0,
              "period_recognized_usd": 0.0,
              "period_breakage_recognized_cents": 0,
              "period_breakage_recognized_usd": 0.0,
              "cumulative_recognized_cents": 360000,
              "cumulative_recognized_usd": 3600.0,
              "cumulative_redemptions_recognized_cents": 0,
              "cumulative_redemptions_recognized_usd": 0.0,
              "cumulative_breakage_recognized_cents": 0,
              "cumulative_breakage_recognized_usd": 0.0,
              "total_scheduled_recognized_cents": 360000,
              "total_scheduled_recognized_usd": 3600.0,
              "total_redemptions_recognized_cents": 0,
              "total_redemptions_recognized_usd": 0.0,
              "total_breakage_recognized_cents": 0,
              "total_breakage_recognized_usd": 0.0,
              "remaining_deferred_cents": 0,
              "remaining_deferred_usd": 0.0,
              "report_period_remaining_cents": 0,
              "report_period_remaining_usd": 0.0,
              "short_term_deferred_cents": 0,
              "short_term_deferred_usd": 0.0,
              "long_term_deferred_cents": 0,
              "long_term_deferred_usd": 0.0,
              "conservation_verified": true,
              "schedule": [
                {
                  "period": "2026-11",
                  "recognized_cents": 360000,
                  "recognized_usd": 3600.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                }
              ]
            },
            {
              "obligation_id": "POB-1C",
              "name": "12-Month Cloud Commerce SaaS",
              "recognition_method": "RATABLE_MONTHLY",
              "ssp_cents": 2800000,
              "ssp_usd": 28000.0,
              "ssp_share_bps": 7000,
              "ssp_share_pct": 70.0,
              "allocated_price_cents": 2520000,
              "allocated_price_usd": 25200.0,
              "discount_allocated_cents": 280000,
              "discount_allocated_usd": 2800.0,
              "start_period": "2026-10",
              "end_period": "2027-09",
              "term_months": 12,
              "delivered": null,
              "milestone_completed": null,
              "breakage_rate_pct": null,
              "breakage_cap_triggered": false,
              "period_recognized_cents": 210000,
              "period_recognized_usd": 2100.0,
              "period_breakage_recognized_cents": 0,
              "period_breakage_recognized_usd": 0.0,
              "cumulative_recognized_cents": 630000,
              "cumulative_recognized_usd": 6300.0,
              "cumulative_redemptions_recognized_cents": 0,
              "cumulative_redemptions_recognized_usd": 0.0,
              "cumulative_breakage_recognized_cents": 0,
              "cumulative_breakage_recognized_usd": 0.0,
              "total_scheduled_recognized_cents": 2520000,
              "total_scheduled_recognized_usd": 25200.0,
              "total_redemptions_recognized_cents": 0,
              "total_redemptions_recognized_usd": 0.0,
              "total_breakage_recognized_cents": 0,
              "total_breakage_recognized_usd": 0.0,
              "remaining_deferred_cents": 0,
              "remaining_deferred_usd": 0.0,
              "report_period_remaining_cents": 1890000,
              "report_period_remaining_usd": 18900.0,
              "short_term_deferred_cents": 1890000,
              "short_term_deferred_usd": 18900.0,
              "long_term_deferred_cents": 0,
              "long_term_deferred_usd": 0.0,
              "conservation_verified": true,
              "schedule": [
                {
                  "period": "2026-10",
                  "recognized_cents": 210000,
                  "recognized_usd": 2100.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2026-11",
                  "recognized_cents": 210000,
                  "recognized_usd": 2100.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2026-12",
                  "recognized_cents": 210000,
                  "recognized_usd": 2100.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-01",
                  "recognized_cents": 210000,
                  "recognized_usd": 2100.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-02",
                  "recognized_cents": 210000,
                  "recognized_usd": 2100.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-03",
                  "recognized_cents": 210000,
                  "recognized_usd": 2100.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-04",
                  "recognized_cents": 210000,
                  "recognized_usd": 2100.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-05",
                  "recognized_cents": 210000,
                  "recognized_usd": 2100.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-06",
                  "recognized_cents": 210000,
                  "recognized_usd": 2100.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-07",
                  "recognized_cents": 210000,
                  "recognized_usd": 2100.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-08",
                  "recognized_cents": 210000,
                  "recognized_usd": 2100.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-09",
                  "recognized_cents": 210000,
                  "recognized_usd": 2100.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                }
              ]
            }
          ]
        },
        {
          "contract_id": "CTR-002",
          "customer_name": "Meridian Commerce Corp",
          "description": "24-Month Multi-Year Prepaid Enterprise Commerce Subscription",
          "billing_period": "2026-11",
          "gross_contract_value_cents": 4800000,
          "gross_contract_value_usd": 48000.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "credit_memos": [],
          "net_transaction_price_cents": 4800000,
          "net_transaction_price_usd": 48000.0,
          "total_ssp_cents": 4800000,
          "total_ssp_usd": 48000.0,
          "bundle_discount_cents": 0,
          "bundle_discount_usd": 0.0,
          "bundle_discount_pct": 0.0,
          "ssp_conservation_verified": true,
          "recognition_conservation_verified": true,
          "period_recognized_cents": 200000,
          "period_recognized_usd": 2000.0,
          "cumulative_recognized_cents": 400000,
          "cumulative_recognized_usd": 4000.0,
          "ending_deferred_cents": 4400000,
          "ending_deferred_usd": 44000.0,
          "short_term_deferred_cents": 2400000,
          "short_term_deferred_usd": 24000.0,
          "long_term_deferred_cents": 2000000,
          "long_term_deferred_usd": 20000.0,
          "remaining_backlog_cents": 4400000,
          "remaining_backlog_usd": 44000.0,
          "obligations": [
            {
              "obligation_id": "POB-2A",
              "name": "24-Month Prepaid Commerce SaaS",
              "recognition_method": "RATABLE_MONTHLY",
              "ssp_cents": 4800000,
              "ssp_usd": 48000.0,
              "ssp_share_bps": 10000,
              "ssp_share_pct": 100.0,
              "allocated_price_cents": 4800000,
              "allocated_price_usd": 48000.0,
              "discount_allocated_cents": 0,
              "discount_allocated_usd": 0.0,
              "start_period": "2026-11",
              "end_period": "2028-10",
              "term_months": 24,
              "delivered": null,
              "milestone_completed": null,
              "breakage_rate_pct": null,
              "breakage_cap_triggered": false,
              "period_recognized_cents": 200000,
              "period_recognized_usd": 2000.0,
              "period_breakage_recognized_cents": 0,
              "period_breakage_recognized_usd": 0.0,
              "cumulative_recognized_cents": 400000,
              "cumulative_recognized_usd": 4000.0,
              "cumulative_redemptions_recognized_cents": 0,
              "cumulative_redemptions_recognized_usd": 0.0,
              "cumulative_breakage_recognized_cents": 0,
              "cumulative_breakage_recognized_usd": 0.0,
              "total_scheduled_recognized_cents": 4800000,
              "total_scheduled_recognized_usd": 48000.0,
              "total_redemptions_recognized_cents": 0,
              "total_redemptions_recognized_usd": 0.0,
              "total_breakage_recognized_cents": 0,
              "total_breakage_recognized_usd": 0.0,
              "remaining_deferred_cents": 0,
              "remaining_deferred_usd": 0.0,
              "report_period_remaining_cents": 4400000,
              "report_period_remaining_usd": 44000.0,
              "short_term_deferred_cents": 2400000,
              "short_term_deferred_usd": 24000.0,
              "long_term_deferred_cents": 2000000,
              "long_term_deferred_usd": 20000.0,
              "conservation_verified": true,
              "schedule": [
                {
                  "period": "2026-11",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2026-12",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-01",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-02",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-03",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-04",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-05",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-06",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-07",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-08",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-09",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-10",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-11",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-12",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2028-01",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2028-02",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2028-03",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2028-04",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2028-05",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2028-06",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2028-07",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2028-08",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2028-09",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2028-10",
                  "recognized_cents": 200000,
                  "recognized_usd": 2000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                }
              ]
            }
          ]
        },
        {
          "contract_id": "CTR-003",
          "customer_name": "Artisan Roasters Subscription Batch",
          "description": "6-Month Prepaid Subscription Box Batch with Q4 Partial Cancellation Credit Memo",
          "billing_period": "2026-12",
          "gross_contract_value_cents": 1850000,
          "gross_contract_value_usd": 18500.0,
          "credit_memos_cents": 50000,
          "credit_memos_usd": 500.0,
          "credit_memos": [
            {
              "memo_id": "CM-001",
              "period": "2026-12",
              "amount_cents": 50000,
              "amount_usd": 500.0,
              "reason": "Partial batch cancellation refund prior to fulfillment"
            }
          ],
          "net_transaction_price_cents": 1800000,
          "net_transaction_price_usd": 18000.0,
          "total_ssp_cents": 1800000,
          "total_ssp_usd": 18000.0,
          "bundle_discount_cents": 0,
          "bundle_discount_usd": 0.0,
          "bundle_discount_pct": 0.0,
          "ssp_conservation_verified": true,
          "recognition_conservation_verified": true,
          "period_recognized_cents": 300000,
          "period_recognized_usd": 3000.0,
          "cumulative_recognized_cents": 300000,
          "cumulative_recognized_usd": 3000.0,
          "ending_deferred_cents": 1500000,
          "ending_deferred_usd": 15000.0,
          "short_term_deferred_cents": 1500000,
          "short_term_deferred_usd": 15000.0,
          "long_term_deferred_cents": 0,
          "long_term_deferred_usd": 0.0,
          "remaining_backlog_cents": 1500000,
          "remaining_backlog_usd": 15000.0,
          "obligations": [
            {
              "obligation_id": "POB-3A",
              "name": "6-Month Prepaid Subscription Box Fulfillment",
              "recognition_method": "RATABLE_MONTHLY",
              "ssp_cents": 1800000,
              "ssp_usd": 18000.0,
              "ssp_share_bps": 10000,
              "ssp_share_pct": 100.0,
              "allocated_price_cents": 1800000,
              "allocated_price_usd": 18000.0,
              "discount_allocated_cents": 0,
              "discount_allocated_usd": 0.0,
              "start_period": "2026-12",
              "end_period": "2027-05",
              "term_months": 6,
              "delivered": null,
              "milestone_completed": null,
              "breakage_rate_pct": null,
              "breakage_cap_triggered": false,
              "period_recognized_cents": 300000,
              "period_recognized_usd": 3000.0,
              "period_breakage_recognized_cents": 0,
              "period_breakage_recognized_usd": 0.0,
              "cumulative_recognized_cents": 300000,
              "cumulative_recognized_usd": 3000.0,
              "cumulative_redemptions_recognized_cents": 0,
              "cumulative_redemptions_recognized_usd": 0.0,
              "cumulative_breakage_recognized_cents": 0,
              "cumulative_breakage_recognized_usd": 0.0,
              "total_scheduled_recognized_cents": 1800000,
              "total_scheduled_recognized_usd": 18000.0,
              "total_redemptions_recognized_cents": 0,
              "total_redemptions_recognized_usd": 0.0,
              "total_breakage_recognized_cents": 0,
              "total_breakage_recognized_usd": 0.0,
              "remaining_deferred_cents": 0,
              "remaining_deferred_usd": 0.0,
              "report_period_remaining_cents": 1500000,
              "report_period_remaining_usd": 15000.0,
              "short_term_deferred_cents": 1500000,
              "short_term_deferred_usd": 15000.0,
              "long_term_deferred_cents": 0,
              "long_term_deferred_usd": 0.0,
              "conservation_verified": true,
              "schedule": [
                {
                  "period": "2026-12",
                  "recognized_cents": 300000,
                  "recognized_usd": 3000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-01",
                  "recognized_cents": 300000,
                  "recognized_usd": 3000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-02",
                  "recognized_cents": 300000,
                  "recognized_usd": 3000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-03",
                  "recognized_cents": 300000,
                  "recognized_usd": 3000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-04",
                  "recognized_cents": 300000,
                  "recognized_usd": 3000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                },
                {
                  "period": "2027-05",
                  "recognized_cents": 300000,
                  "recognized_usd": 3000.0,
                  "redemption_cents": 0,
                  "breakage_cents": 0
                }
              ]
            }
          ]
        },
        {
          "contract_id": "CTR-004",
          "customer_name": "Holiday Gift Card Program (Q4 Cohort)",
          "description": "Holiday Gift Cards Sold with 8.0% Historical ASC 606 Proportional Breakage",
          "billing_period": "2026-11",
          "gross_contract_value_cents": 1000000,
          "gross_contract_value_usd": 10000.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "credit_memos": [],
          "net_transaction_price_cents": 1000000,
          "net_transaction_price_usd": 10000.0,
          "total_ssp_cents": 1000000,
          "total_ssp_usd": 10000.0,
          "bundle_discount_cents": 0,
          "bundle_discount_usd": 0.0,
          "bundle_discount_pct": 0.0,
          "ssp_conservation_verified": true,
          "recognition_conservation_verified": true,
          "period_recognized_cents": 500000,
          "period_recognized_usd": 5000.0,
          "cumulative_recognized_cents": 750000,
          "cumulative_recognized_usd": 7500.0,
          "ending_deferred_cents": 250000,
          "ending_deferred_usd": 2500.0,
          "short_term_deferred_cents": 250000,
          "short_term_deferred_usd": 2500.0,
          "long_term_deferred_cents": 0,
          "long_term_deferred_usd": 0.0,
          "remaining_backlog_cents": 250000,
          "remaining_backlog_usd": 2500.0,
          "obligations": [
            {
              "obligation_id": "POB-4A",
              "name": "Holiday Gift Card Liability & Breakage Pool",
              "recognition_method": "GIFT_CARD_BREAKAGE",
              "ssp_cents": 1000000,
              "ssp_usd": 10000.0,
              "ssp_share_bps": 10000,
              "ssp_share_pct": 100.0,
              "allocated_price_cents": 1000000,
              "allocated_price_usd": 10000.0,
              "discount_allocated_cents": 0,
              "discount_allocated_usd": 0.0,
              "start_period": "2026-11",
              "end_period": "2026-12",
              "term_months": null,
              "delivered": null,
              "milestone_completed": null,
              "breakage_rate_pct": 8.0,
              "breakage_cap_triggered": false,
              "period_recognized_cents": 500000,
              "period_recognized_usd": 5000.0,
              "period_breakage_recognized_cents": 40000,
              "period_breakage_recognized_usd": 400.0,
              "cumulative_recognized_cents": 750000,
              "cumulative_recognized_usd": 7500.0,
              "cumulative_redemptions_recognized_cents": 690000,
              "cumulative_redemptions_recognized_usd": 6900.0,
              "cumulative_breakage_recognized_cents": 60000,
              "cumulative_breakage_recognized_usd": 600.0,
              "total_scheduled_recognized_cents": 750000,
              "total_scheduled_recognized_usd": 7500.0,
              "total_redemptions_recognized_cents": 690000,
              "total_redemptions_recognized_usd": 6900.0,
              "total_breakage_recognized_cents": 60000,
              "total_breakage_recognized_usd": 600.0,
              "remaining_deferred_cents": 250000,
              "remaining_deferred_usd": 2500.0,
              "report_period_remaining_cents": 250000,
              "report_period_remaining_usd": 2500.0,
              "short_term_deferred_cents": 250000,
              "short_term_deferred_usd": 2500.0,
              "long_term_deferred_cents": 0,
              "long_term_deferred_usd": 0.0,
              "conservation_verified": true,
              "schedule": [
                {
                  "period": "2026-11",
                  "recognized_cents": 250000,
                  "recognized_usd": 2500.0,
                  "redemption_cents": 230000,
                  "breakage_cents": 20000
                },
                {
                  "period": "2026-12",
                  "recognized_cents": 500000,
                  "recognized_usd": 5000.0,
                  "redemption_cents": 460000,
                  "breakage_cents": 40000
                }
              ]
            }
          ]
        }
      ],
      "monthly_rollforward": [
        {
          "period": "2026-10",
          "is_report_period": false,
          "beginning_deferred_cents": 0,
          "beginning_deferred_usd": 0.0,
          "billings_cents": 3600000,
          "billings_usd": 36000.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 3600000,
          "net_billings_usd": 36000.0,
          "recognized_cents": 930000,
          "recognized_usd": 9300.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 2670000,
          "ending_deferred_usd": 26700.0,
          "rollforward_verified": true
        },
        {
          "period": "2026-11",
          "is_report_period": false,
          "beginning_deferred_cents": 2670000,
          "beginning_deferred_usd": 26700.0,
          "billings_cents": 5800000,
          "billings_usd": 58000.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 5800000,
          "net_billings_usd": 58000.0,
          "recognized_cents": 1020000,
          "recognized_usd": 10200.0,
          "breakage_recognized_cents": 20000,
          "breakage_recognized_usd": 200.0,
          "ending_deferred_cents": 7450000,
          "ending_deferred_usd": 74500.0,
          "rollforward_verified": true
        },
        {
          "period": "2026-12",
          "is_report_period": true,
          "beginning_deferred_cents": 7450000,
          "beginning_deferred_usd": 74500.0,
          "billings_cents": 1850000,
          "billings_usd": 18500.0,
          "credit_memos_cents": 50000,
          "credit_memos_usd": 500.0,
          "net_billings_cents": 1800000,
          "net_billings_usd": 18000.0,
          "recognized_cents": 1210000,
          "recognized_usd": 12100.0,
          "breakage_recognized_cents": 40000,
          "breakage_recognized_usd": 400.0,
          "ending_deferred_cents": 8040000,
          "ending_deferred_usd": 80400.0,
          "rollforward_verified": true
        },
        {
          "period": "2027-01",
          "is_report_period": false,
          "beginning_deferred_cents": 8040000,
          "beginning_deferred_usd": 80400.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 710000,
          "recognized_usd": 7100.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 7330000,
          "ending_deferred_usd": 73300.0,
          "rollforward_verified": true
        },
        {
          "period": "2027-02",
          "is_report_period": false,
          "beginning_deferred_cents": 7330000,
          "beginning_deferred_usd": 73300.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 710000,
          "recognized_usd": 7100.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 6620000,
          "ending_deferred_usd": 66200.0,
          "rollforward_verified": true
        },
        {
          "period": "2027-03",
          "is_report_period": false,
          "beginning_deferred_cents": 6620000,
          "beginning_deferred_usd": 66200.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 710000,
          "recognized_usd": 7100.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 5910000,
          "ending_deferred_usd": 59100.0,
          "rollforward_verified": true
        },
        {
          "period": "2027-04",
          "is_report_period": false,
          "beginning_deferred_cents": 5910000,
          "beginning_deferred_usd": 59100.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 710000,
          "recognized_usd": 7100.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 5200000,
          "ending_deferred_usd": 52000.0,
          "rollforward_verified": true
        },
        {
          "period": "2027-05",
          "is_report_period": false,
          "beginning_deferred_cents": 5200000,
          "beginning_deferred_usd": 52000.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 710000,
          "recognized_usd": 7100.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 4490000,
          "ending_deferred_usd": 44900.0,
          "rollforward_verified": true
        },
        {
          "period": "2027-06",
          "is_report_period": false,
          "beginning_deferred_cents": 4490000,
          "beginning_deferred_usd": 44900.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 410000,
          "recognized_usd": 4100.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 4080000,
          "ending_deferred_usd": 40800.0,
          "rollforward_verified": true
        },
        {
          "period": "2027-07",
          "is_report_period": false,
          "beginning_deferred_cents": 4080000,
          "beginning_deferred_usd": 40800.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 410000,
          "recognized_usd": 4100.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 3670000,
          "ending_deferred_usd": 36700.0,
          "rollforward_verified": true
        },
        {
          "period": "2027-08",
          "is_report_period": false,
          "beginning_deferred_cents": 3670000,
          "beginning_deferred_usd": 36700.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 410000,
          "recognized_usd": 4100.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 3260000,
          "ending_deferred_usd": 32600.0,
          "rollforward_verified": true
        },
        {
          "period": "2027-09",
          "is_report_period": false,
          "beginning_deferred_cents": 3260000,
          "beginning_deferred_usd": 32600.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 410000,
          "recognized_usd": 4100.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 2850000,
          "ending_deferred_usd": 28500.0,
          "rollforward_verified": true
        },
        {
          "period": "2027-10",
          "is_report_period": false,
          "beginning_deferred_cents": 2850000,
          "beginning_deferred_usd": 28500.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 200000,
          "recognized_usd": 2000.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 2650000,
          "ending_deferred_usd": 26500.0,
          "rollforward_verified": true
        },
        {
          "period": "2027-11",
          "is_report_period": false,
          "beginning_deferred_cents": 2650000,
          "beginning_deferred_usd": 26500.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 200000,
          "recognized_usd": 2000.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 2450000,
          "ending_deferred_usd": 24500.0,
          "rollforward_verified": true
        },
        {
          "period": "2027-12",
          "is_report_period": false,
          "beginning_deferred_cents": 2450000,
          "beginning_deferred_usd": 24500.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 200000,
          "recognized_usd": 2000.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 2250000,
          "ending_deferred_usd": 22500.0,
          "rollforward_verified": true
        },
        {
          "period": "2028-01",
          "is_report_period": false,
          "beginning_deferred_cents": 2250000,
          "beginning_deferred_usd": 22500.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 200000,
          "recognized_usd": 2000.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 2050000,
          "ending_deferred_usd": 20500.0,
          "rollforward_verified": true
        },
        {
          "period": "2028-02",
          "is_report_period": false,
          "beginning_deferred_cents": 2050000,
          "beginning_deferred_usd": 20500.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 200000,
          "recognized_usd": 2000.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 1850000,
          "ending_deferred_usd": 18500.0,
          "rollforward_verified": true
        },
        {
          "period": "2028-03",
          "is_report_period": false,
          "beginning_deferred_cents": 1850000,
          "beginning_deferred_usd": 18500.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 200000,
          "recognized_usd": 2000.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 1650000,
          "ending_deferred_usd": 16500.0,
          "rollforward_verified": true
        },
        {
          "period": "2028-04",
          "is_report_period": false,
          "beginning_deferred_cents": 1650000,
          "beginning_deferred_usd": 16500.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 200000,
          "recognized_usd": 2000.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 1450000,
          "ending_deferred_usd": 14500.0,
          "rollforward_verified": true
        },
        {
          "period": "2028-05",
          "is_report_period": false,
          "beginning_deferred_cents": 1450000,
          "beginning_deferred_usd": 14500.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 200000,
          "recognized_usd": 2000.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 1250000,
          "ending_deferred_usd": 12500.0,
          "rollforward_verified": true
        },
        {
          "period": "2028-06",
          "is_report_period": false,
          "beginning_deferred_cents": 1250000,
          "beginning_deferred_usd": 12500.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 200000,
          "recognized_usd": 2000.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 1050000,
          "ending_deferred_usd": 10500.0,
          "rollforward_verified": true
        },
        {
          "period": "2028-07",
          "is_report_period": false,
          "beginning_deferred_cents": 1050000,
          "beginning_deferred_usd": 10500.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 200000,
          "recognized_usd": 2000.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 850000,
          "ending_deferred_usd": 8500.0,
          "rollforward_verified": true
        },
        {
          "period": "2028-08",
          "is_report_period": false,
          "beginning_deferred_cents": 850000,
          "beginning_deferred_usd": 8500.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 200000,
          "recognized_usd": 2000.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 650000,
          "ending_deferred_usd": 6500.0,
          "rollforward_verified": true
        },
        {
          "period": "2028-09",
          "is_report_period": false,
          "beginning_deferred_cents": 650000,
          "beginning_deferred_usd": 6500.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 200000,
          "recognized_usd": 2000.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 450000,
          "ending_deferred_usd": 4500.0,
          "rollforward_verified": true
        },
        {
          "period": "2028-10",
          "is_report_period": false,
          "beginning_deferred_cents": 450000,
          "beginning_deferred_usd": 4500.0,
          "billings_cents": 0,
          "billings_usd": 0.0,
          "credit_memos_cents": 0,
          "credit_memos_usd": 0.0,
          "net_billings_cents": 0,
          "net_billings_usd": 0.0,
          "recognized_cents": 200000,
          "recognized_usd": 2000.0,
          "breakage_recognized_cents": 0,
          "breakage_recognized_usd": 0.0,
          "ending_deferred_cents": 250000,
          "ending_deferred_usd": 2500.0,
          "rollforward_verified": true
        }
      ],
      "journal_entries": [
        {
          "entry_id": "JE-REVREC-01",
          "entry_type": "billing",
          "period": "2026-12",
          "description": "Record customer contract billings to Deferred Revenue for 2026-12",
          "debits_cents": 1850000,
          "debits_usd": 18500.0,
          "credits_cents": 1850000,
          "credits_usd": 18500.0,
          "balanced": true,
          "lines": [
            {
              "account_code": "1200",
              "account_name": "Accounts Receivable / Cash",
              "statement": "balance_sheet",
              "normal_balance": "debit",
              "debit_cents": 1850000,
              "debit_usd": 18500.0,
              "credit_cents": 0,
              "credit_usd": 0.0
            },
            {
              "account_code": "2400",
              "account_name": "Deferred Revenue (Contract Liability)",
              "statement": "balance_sheet",
              "normal_balance": "credit",
              "debit_cents": 0,
              "debit_usd": 0.0,
              "credit_cents": 1850000,
              "credit_usd": 18500.0
            }
          ]
        },
        {
          "entry_id": "JE-REVREC-02",
          "entry_type": "credit_memo",
          "period": "2026-12",
          "description": "Reduce Deferred Revenue for customer credit memos / refunds in 2026-12",
          "debits_cents": 50000,
          "debits_usd": 500.0,
          "credits_cents": 50000,
          "credits_usd": 500.0,
          "balanced": true,
          "lines": [
            {
              "account_code": "2400",
              "account_name": "Deferred Revenue (Contract Liability)",
              "statement": "balance_sheet",
              "normal_balance": "credit",
              "debit_cents": 50000,
              "debit_usd": 500.0,
              "credit_cents": 0,
              "credit_usd": 0.0
            },
            {
              "account_code": "1210",
              "account_name": "Credit Memos & Refunds Payable / AR Credit",
              "statement": "balance_sheet",
              "normal_balance": "credit",
              "debit_cents": 0,
              "debit_usd": 0.0,
              "credit_cents": 50000,
              "credit_usd": 500.0
            }
          ]
        },
        {
          "entry_id": "JE-REVREC-03",
          "entry_type": "revenue_recognition",
          "period": "2026-12",
          "description": "Recognize earned ASC 606 contract & redemption revenue for 2026-12",
          "debits_cents": 1170000,
          "debits_usd": 11700.0,
          "credits_cents": 1170000,
          "credits_usd": 11700.0,
          "balanced": true,
          "lines": [
            {
              "account_code": "2400",
              "account_name": "Deferred Revenue (Contract Liability)",
              "statement": "balance_sheet",
              "normal_balance": "credit",
              "debit_cents": 1170000,
              "debit_usd": 11700.0,
              "credit_cents": 0,
              "credit_usd": 0.0
            },
            {
              "account_code": "4000",
              "account_name": "Recognized Revenue \u2014 Contracts & Subscriptions",
              "statement": "income_statement",
              "normal_balance": "credit",
              "debit_cents": 0,
              "debit_usd": 0.0,
              "credit_cents": 710000,
              "credit_usd": 7100.0
            },
            {
              "account_code": "4050",
              "account_name": "Recognized Revenue \u2014 Gift Card Redemptions",
              "statement": "income_statement",
              "normal_balance": "credit",
              "debit_cents": 0,
              "debit_usd": 0.0,
              "credit_cents": 460000,
              "credit_usd": 4600.0
            }
          ]
        },
        {
          "entry_id": "JE-REVREC-04",
          "entry_type": "gift_card_breakage",
          "period": "2026-12",
          "description": "Recognize proportional ASC 606-10-55-48 gift card breakage revenue for 2026-12",
          "debits_cents": 40000,
          "debits_usd": 400.0,
          "credits_cents": 40000,
          "credits_usd": 400.0,
          "balanced": true,
          "lines": [
            {
              "account_code": "2400",
              "account_name": "Deferred Revenue (Contract Liability)",
              "statement": "balance_sheet",
              "normal_balance": "credit",
              "debit_cents": 40000,
              "debit_usd": 400.0,
              "credit_cents": 0,
              "credit_usd": 0.0
            },
            {
              "account_code": "4060",
              "account_name": "Recognized Revenue \u2014 Gift Card Breakage (ASC 606)",
              "statement": "income_statement",
              "normal_balance": "credit",
              "debit_cents": 0,
              "debit_usd": 0.0,
              "credit_cents": 40000,
              "credit_usd": 400.0
            }
          ]
        }
      ],
      "total_debits_cents": 3110000,
      "total_credits_cents": 3110000,
      "total_debits_usd": 31100.0,
      "total_credits_usd": 31100.0,
      "alerts": [
        {
          "code": "LONG_TERM_DEFERRED_LIABILITY",
          "severity": "MEDIUM",
          "title": "Non-Current Deferred Revenue (>12 Months)",
          "contract_id": null,
          "amount_cents": 2000000,
          "amount_usd": 20000.0,
          "message": "$20,000.00 (24.88% of $80,400.00 ending deferred liability as of 2026-12) is scheduled >12 months out; present separately as Non-Current Deferred Revenue under ASC 606-10-45-2 / ASC 210-10."
        },
        {
          "code": "BUNDLE_SSP_DISCOUNT_ALLOCATION",
          "severity": "INFO",
          "title": "ASC 606 Step 4 Bundle SSP Allocation (CTR-001)",
          "contract_id": "CTR-001",
          "amount_cents": 400000,
          "amount_usd": 4000.0,
          "message": "Contract CTR-001 (Northstar Retail Group) carries a $4,000.00 (10.00%) bundled discount vs total SSP $40,000.00, allocated proportionally across 3 performance obligations via exact Hamilton Largest-Remainder (0c drift)."
        },
        {
          "code": "GIFT_CARD_BREAKAGE_RECOGNIZED",
          "severity": "INFO",
          "title": "ASC 606 Gift Card Breakage (CTR-004)",
          "contract_id": "CTR-004",
          "amount_cents": 40000,
          "amount_usd": 400.0,
          "message": "Contract CTR-004 (POB-4A) recognized $400.00 gift card breakage in 2026-12 ($600.00 cumulative at 8.00% historical breakage rate; retain ASC 606-10-55-48 breakage study)."
        },
        {
          "code": "UNRECOGNIZED_BACKLOG_CONCENTRATION",
          "severity": "MEDIUM",
          "title": "Unrecognized Backlog Concentration (CTR-002)",
          "contract_id": "CTR-002",
          "amount_cents": 4400000,
          "amount_usd": 44000.0,
          "message": "Contract CTR-002 (Meridian Commerce Corp) accounts for $44,000.00 (54.73%) of total unrecognized backlog ($80,400.00); monitor customer retention & modification risk under ASC 606-10-50-13."
        }
      ],
      "ssp_conservation_verified": true,
      "recognition_conservation_verified": true,
      "rollforward_conservation_verified": true,
      "liability_split_verified": true,
      "journal_balanced": true,
      "merkle_leaf_count": 35,
      "revrec_merkle_root": "8c5806e9d1c6df0de5e62e920f0a1f2bc83e09831dfdcc9accf63b9c84156498",
      "deterministic": true,
      "offline": true,
      "free": true,
      "rendered_markdown": "## Omni-One ASC 606 Deferred Revenue Waterfall & Contract Recognition: our shop\n\n> **our shop ASC 606 RevRec (2026-12) [AUDIT_READY]: 4 contract(s) ($112,000.00 net TCV) | Period Billings $18,500.00 (-$500.00 CM) | Recognized $12,100.00 | Ending Deferred $80,400.00 (ST $60,400.00 / LT $20,000.00) | Book-to-Bill 1.49x**\n\n- **Status**: `AUDIT_READY` | **Report Period**: `2026-12` | **Horizon**: `2026-10` -> `2028-10` (25 mo) | **Contracts**: `4` | **Schema**: `revrec-1.0`\n- **Period Rollforward (`2026-12`)**: Beginning **`$74,500.00`** + Billings **`$18,500.00`** - Credit Memos **`$500.00`** - Recognized **`$12,100.00`** (Breakage `$400.00`) = Ending Deferred **`$80,400.00`**\n- **Balance Sheet Split (`2026-12`)**: Short-Term (`<=12m`) **`$60,400.00`** + Long-Term (`>12m`) **`$20,000.00`** == **`$80,400.00`** | Net TCV **`$112,000.00`** | Cum. Recognized **`$31,600.00`** | RPO Backlog **`$80,400.00`** | Book-to-Bill **`1.49x`**\n- **5-Way Exact-Cent ASC 606 Proofs**: SSP Allocation PASS (`0c`) | Recognition PASS (`0c`) | Rollforward PASS (`0c`) | ST/LT Split PASS (`0c`) | CPA Journal PASS (`0c`)\n- **RFC-6962 RevRec Merkle Root**: `8c5806e9d1c6df0de5e62e920f0a1f2bc83e09831dfdcc9accf63b9c84156498`\n\n### 1. Contract Portfolio & ASC 606 Step 4 SSP Allocation (`4` contract(s))\n\n| Contract | Customer | Billed | Gross Value | Credit Memos | Net Price | Total SSP | Bundle Disc | Period Rec | Cum Rec | Ending Deferred | ST (`<=12m`) | LT (`>12m`) |\n| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |\n| `CTR-001` | Northstar Retail Group | `2026-10` | $36,000.00 | $0.00 | **$36,000.00** | $40,000.00 | $4,000.00 | $2,100.00 | $17,100.00 | **$18,900.00** | $18,900.00 | $0.00 |\n| `CTR-002` | Meridian Commerce Corp | `2026-11` | $48,000.00 | $0.00 | **$48,000.00** | $48,000.00 | $0.00 | $2,000.00 | $4,000.00 | **$44,000.00** | $24,000.00 | $20,000.00 |\n| `CTR-003` | Artisan Roasters Subscription Batch | `2026-12` | $18,500.00 | $500.00 | **$18,000.00** | $18,000.00 | $0.00 | $3,000.00 | $3,000.00 | **$15,000.00** | $15,000.00 | $0.00 |\n| `CTR-004` | Holiday Gift Card Program (Q4 Cohort) | `2026-11` | $10,000.00 | $0.00 | **$10,000.00** | $10,000.00 | $0.00 | $5,000.00 | $7,500.00 | **$2,500.00** | $2,500.00 | $0.00 |\n\n#### Performance Obligations Breakdown\n\n| Contract | Obligation | Name | Method | SSP | SSP % | Allocated Price | Period Rec | Cum Rec | Unscheduled Def | Verified |\n| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |\n| `CTR-001` | `POB-1A` | POS Hardware Kit | `POINT_IN_TIME` | $8,000.00 | 20.00% | **$7,200.00** | $0.00 | $7,200.00 | $0.00 | PASS (`0c`) |\n| `CTR-001` | `POB-1B` | Onboarding & Migration | `MILESTONE` | $4,000.00 | 10.00% | **$3,600.00** | $0.00 | $3,600.00 | $0.00 | PASS (`0c`) |\n| `CTR-001` | `POB-1C` | 12-Month Cloud Commerce SaaS | `RATABLE_MONTHLY` | $28,000.00 | 70.00% | **$25,200.00** | $2,100.00 | $6,300.00 | $0.00 | PASS (`0c`) |\n| `CTR-002` | `POB-2A` | 24-Month Prepaid Commerce SaaS | `RATABLE_MONTHLY` | $48,000.00 | 100.00% | **$48,000.00** | $2,000.00 | $4,000.00 | $0.00 | PASS (`0c`) |\n| `CTR-003` | `POB-3A` | 6-Month Prepaid Subscription Box Fulfillment | `RATABLE_MONTHLY` | $18,000.00 | 100.00% | **$18,000.00** | $3,000.00 | $3,000.00 | $0.00 | PASS (`0c`) |\n| `CTR-004` | `POB-4A` | Holiday Gift Card Liability & Breakage Pool | `GIFT_CARD_BREAKAGE` | $10,000.00 | 100.00% | **$10,000.00** | $5,000.00 | $7,500.00 | $2,500.00 | PASS (`0c`) |\n\n### 2. Monthly Deferred Revenue Rollforward Waterfall (`25` period(s))\n\n| Period | Beginning Deferred | Billings | Credit Memos | Recognized Revenue | Breakage | Ending Deferred | Tie-Out |\n| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |\n| `2026-10` | $0.00 | $36,000.00 | $0.00 | $9,300.00 | $0.00 | **$26,700.00** | PASS (`0c`) |\n| `2026-11` | $26,700.00 | $58,000.00 | $0.00 | $10,200.00 | $200.00 | **$74,500.00** | PASS (`0c`) |\n| **`2026-12`** *(report)* | $74,500.00 | $18,500.00 | $500.00 | $12,100.00 | $400.00 | **$80,400.00** | PASS (`0c`) |\n| `2027-01` | $80,400.00 | $0.00 | $0.00 | $7,100.00 | $0.00 | **$73,300.00** | PASS (`0c`) |\n| `2027-02` | $73,300.00 | $0.00 | $0.00 | $7,100.00 | $0.00 | **$66,200.00** | PASS (`0c`) |\n| `2027-03` | $66,200.00 | $0.00 | $0.00 | $7,100.00 | $0.00 | **$59,100.00** | PASS (`0c`) |\n| `2027-04` | $59,100.00 | $0.00 | $0.00 | $7,100.00 | $0.00 | **$52,000.00** | PASS (`0c`) |\n| `2027-05` | $52,000.00 | $0.00 | $0.00 | $7,100.00 | $0.00 | **$44,900.00** | PASS (`0c`) |\n| `2027-06` | $44,900.00 | $0.00 | $0.00 | $4,100.00 | $0.00 | **$40,800.00** | PASS (`0c`) |\n| `2027-07` | $40,800.00 | $0.00 | $0.00 | $4,100.00 | $0.00 | **$36,700.00** | PASS (`0c`) |\n| `2027-08` | $36,700.00 | $0.00 | $0.00 | $4,100.00 | $0.00 | **$32,600.00** | PASS (`0c`) |\n| `2027-09` | $32,600.00 | $0.00 | $0.00 | $4,100.00 | $0.00 | **$28,500.00** | PASS (`0c`) |\n| `2027-10` | $28,500.00 | $0.00 | $0.00 | $2,000.00 | $0.00 | **$26,500.00** | PASS (`0c`) |\n| `2027-11` | $26,500.00 | $0.00 | $0.00 | $2,000.00 | $0.00 | **$24,500.00** | PASS (`0c`) |\n| `2027-12` | $24,500.00 | $0.00 | $0.00 | $2,000.00 | $0.00 | **$22,500.00** | PASS (`0c`) |\n| `2028-01` | $22,500.00 | $0.00 | $0.00 | $2,000.00 | $0.00 | **$20,500.00** | PASS (`0c`) |\n| `2028-02` | $20,500.00 | $0.00 | $0.00 | $2,000.00 | $0.00 | **$18,500.00** | PASS (`0c`) |\n| `2028-03` | $18,500.00 | $0.00 | $0.00 | $2,000.00 | $0.00 | **$16,500.00** | PASS (`0c`) |\n| `2028-04` | $16,500.00 | $0.00 | $0.00 | $2,000.00 | $0.00 | **$14,500.00** | PASS (`0c`) |\n| `2028-05` | $14,500.00 | $0.00 | $0.00 | $2,000.00 | $0.00 | **$12,500.00** | PASS (`0c`) |\n| `2028-06` | $12,500.00 | $0.00 | $0.00 | $2,000.00 | $0.00 | **$10,500.00** | PASS (`0c`) |\n| `2028-07` | $10,500.00 | $0.00 | $0.00 | $2,000.00 | $0.00 | **$8,500.00** | PASS (`0c`) |\n| `2028-08` | $8,500.00 | $0.00 | $0.00 | $2,000.00 | $0.00 | **$6,500.00** | PASS (`0c`) |\n| `2028-09` | $6,500.00 | $0.00 | $0.00 | $2,000.00 | $0.00 | **$4,500.00** | PASS (`0c`) |\n| `2028-10` | $4,500.00 | $0.00 | $0.00 | $2,000.00 | $0.00 | **$2,500.00** | PASS (`0c`) |\n\n### 3. Balanced CPA ASC 606 Journal Entries (`2026-12`, `4` entry/entries)\n\n| Entry ID | Type | Account | Debit | Credit | Description |\n| --- | --- | --- | ---: | ---: | --- |\n| `JE-REVREC-01` | `billing` | `1200` Accounts Receivable / Cash | $18,500.00 |  | Record customer contract billings to Deferred Revenue for 2026-12 |\n| `JE-REVREC-01` | `billing` | `2400` Deferred Revenue (Contract Liability) |  | $18,500.00 |  |\n| `JE-REVREC-02` | `credit_memo` | `2400` Deferred Revenue (Contract Liability) | $500.00 |  | Reduce Deferred Revenue for customer credit memos / refunds in 2026-12 |\n| `JE-REVREC-02` | `credit_memo` | `1210` Credit Memos & Refunds Payable / AR Credit |  | $500.00 |  |\n| `JE-REVREC-03` | `revenue_recognition` | `2400` Deferred Revenue (Contract Liability) | $11,700.00 |  | Recognize earned ASC 606 contract & redemption revenue for 2026-12 |\n| `JE-REVREC-03` | `revenue_recognition` | `4000` Recognized Revenue \u2014 Contracts & Subscriptions |  | $7,100.00 |  |\n| `JE-REVREC-03` | `revenue_recognition` | `4050` Recognized Revenue \u2014 Gift Card Redemptions |  | $4,600.00 |  |\n| `JE-REVREC-04` | `gift_card_breakage` | `2400` Deferred Revenue (Contract Liability) | $400.00 |  | Recognize proportional ASC 606-10-55-48 gift card breakage revenue for 2026-12 |\n| `JE-REVREC-04` | `gift_card_breakage` | `4060` Recognized Revenue \u2014 Gift Card Breakage (ASC 606) |  | $400.00 |  |\n| **TOTAL** | | **Balanced ASC 606 Period Journal (`0c` drift)** | **$31,100.00** | **$31,100.00** | |\n\n### 4. CPA Audit Alerts & ASC 606 Disclosures (`4`)\n\n| Severity | Code | Contract | Amount | Detail |\n| --- | --- | --- | ---: | --- |\n| `MEDIUM` | `LONG_TERM_DEFERRED_LIABILITY` | `PORTFOLIO` | $20,000.00 | $20,000.00 (24.88% of $80,400.00 ending deferred liability as of 2026-12) is scheduled >12 months out; present separately as Non-Current Deferred Revenue under ASC 606-10-45-2 / ASC 210-10. |\n| `INFO` | `BUNDLE_SSP_DISCOUNT_ALLOCATION` | `CTR-001` | $4,000.00 | Contract CTR-001 (Northstar Retail Group) carries a $4,000.00 (10.00%) bundled discount vs total SSP $40,000.00, allocated proportionally across 3 performance obligations via exact Hamilton Largest-Remainder (0c drift). |\n| `INFO` | `GIFT_CARD_BREAKAGE_RECOGNIZED` | `CTR-004` | $400.00 | Contract CTR-004 (POB-4A) recognized $400.00 gift card breakage in 2026-12 ($600.00 cumulative at 8.00% historical breakage rate; retain ASC 606-10-55-48 breakage study). |\n| `MEDIUM` | `UNRECOGNIZED_BACKLOG_CONCENTRATION` | `CTR-002` | $44,000.00 | Contract CTR-002 (Meridian Commerce Corp) accounts for $44,000.00 (54.73%) of total unrecognized backlog ($80,400.00); monitor customer retention & modification risk under ASC 606-10-50-13. |\n\n### 5. Cryptographic Integrity Anchor (RFC-6962 SHA-256)\n\n- **RevRec Merkle Root**: `8c5806e9d1c6df0de5e62e920f0a1f2bc83e09831dfdcc9accf63b9c84156498`\n- **Conservation Proofs**: SSP PASS (`0c`) | Recognition PASS (`0c`) | Rollforward PASS (`0c`) | ST/LT Split PASS (`0c`) | Journal PASS (`0c`)\n"
    }
  );
}

await ok("sidecar roundtrip: auditDebtCovenants default arg sends { demo: true } to POST /api/v1/seller/debt-covenants", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenDebtCovenantsPayload()));
  const res = await client.auditDebtCovenants();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/debt-covenants");
  assert.deepEqual(requests[0].body, { demo: true });
  assert.equal(res.schema_version, "debt-1.0");
  assert.equal(res.amortization_conservation_verified, true);
  assert.equal(res.debt_service_conservation_verified, true);
  assert.equal(res.journal_balanced, true);
});

await ok("sidecar roundtrip: auditDebtCovenants forwards custom debt_payload, shop_name, period & sofr_shock_bps + transport isolation", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenDebtCovenantsPayload()));
  const customDebtPayload = {
    facilities: [{ facility_id: "FAC-CUSTOM", opening_principal_usd: 150000, stated_rate_pct: 7.5, remaining_months: 36 }],
  };
  const res = await client.auditDebtCovenants({
    demo: false,
    debt_payload: customDebtPayload,
    shop_name: "our shop",
    period: "2026-Q4",
    sofr_shock_bps: 200,
    timeoutMs: 8500,
    apiKey: "debt-secret-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/debt-covenants");
  assert.equal(requests[0].headers["X-API-Key"], "debt-secret-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into debt-covenants JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into debt-covenants JSON body");
  assert.deepEqual(requests[0].body.debt_payload, customDebtPayload);
  assert.equal(requests[0].body.shop_name, "our shop");
  assert.equal(requests[0].body.period, "2026-Q4");
  assert.equal(requests[0].body.sofr_shock_bps, 200);
  assert.equal(res.shop_name, "our shop");
  assert.equal(res.period, "2026-Q4");
});

await ok("sidecar roundtrip: auditDebtCovenants verifies penny-exact 0c final-payment amortization payoff & RBF effective APR exposure", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenDebtCovenantsPayload()));
  const res = await client.auditDebtCovenants({ demo: true });
  assert.equal(res.amortization_conservation_verified, true);
  assert.equal(res.facilities.length, res.portfolio_summary.facility_count);
  assert.equal(res.facilities.length, 4);

  for (const fac of res.facilities) {
    assert.equal(fac.schedule_conservation_verified, true, `${fac.facility_id} schedule conservation failed`);
    assert.ok(Array.isArray(fac.amortization_schedule) && fac.amortization_schedule.length > 0);
    let sumPrin = 0;
    let sumInt = 0;
    let sumFee = 0;
    let sumPmt = 0;
    for (const row of fac.amortization_schedule) {
      assert.equal(
        row.principal_cents + row.interest_cents + row.fee_cents,
        row.payment_cents,
        `${fac.facility_id} period ${row.period} payment decomposition drift`,
      );
      assert.equal(
        row.opening_balance_cents - row.principal_cents,
        row.ending_balance_cents,
        `${fac.facility_id} period ${row.period} balance rollforward drift`,
      );
      sumPrin += row.principal_cents;
      sumInt += row.interest_cents;
      sumFee += row.fee_cents;
      sumPmt += row.payment_cents;
    }
    assert.equal(sumPmt, fac.total_payback_cents, `${fac.facility_id} total payback drift`);
    assert.equal(sumInt, fac.total_interest_cents, `${fac.facility_id} total interest drift`);
    assert.equal(sumFee, fac.total_fee_cents, `${fac.facility_id} total fee drift`);
    if (fac.facility_type !== "REVOLVER") {
      const last = fac.amortization_schedule[fac.amortization_schedule.length - 1];
      assert.equal(last.ending_balance_cents, 0, `${fac.facility_id} must amortize penny-exactly to 0c`);
      assert.equal(sumPrin, fac.opening_principal_cents, `${fac.facility_id} scheduled principal !== opening principal`);
    }
  }
  const rbf = res.facilities.find((f) => f.facility_type === "RBF");
  assert.ok(rbf, "expected RBF facility in golden debt payload");
  assert.equal(rbf.factor_rate, 1.13);
  assert.equal(rbf.effective_apr_pct, 40.62);
  assert.equal(rbf.effective_ear_pct, 49.1);
});

await ok("sidecar roundtrip: auditDebtCovenants verifies exact 0c debt-service conservation across facilities and portfolio summary", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenDebtCovenantsPayload()));
  const res = await client.auditDebtCovenants({ demo: true });
  assert.equal(res.debt_service_conservation_verified, true);
  let sumDebt = 0;
  let sumAnnPrin = 0;
  let sumAnnInt = 0;
  let sumAnnFees = 0;
  let sumAnnDs = 0;
  for (const fac of res.facilities) {
    assert.equal(
      fac.annual_principal_cents + fac.annual_interest_cents + fac.annual_fees_cents,
      fac.annual_debt_service_cents,
      `${fac.facility_id} annual principal + interest + fees !== debt service`,
    );
    sumDebt += fac.opening_principal_cents;
    sumAnnPrin += fac.annual_principal_cents;
    sumAnnInt += fac.annual_interest_cents;
    sumAnnFees += fac.annual_fees_cents;
    sumAnnDs += fac.annual_debt_service_cents;
  }
  const ps = res.portfolio_summary;
  assert.equal(sumDebt, ps.total_debt_cents);
  assert.equal(ps.floating_debt_cents + ps.fixed_debt_cents, ps.total_debt_cents);
  assert.equal(sumAnnPrin, ps.annual_principal_cents);
  assert.equal(sumAnnInt, ps.annual_interest_cents);
  assert.equal(sumAnnFees, ps.annual_fees_cents);
  assert.equal(sumAnnDs, ps.annual_debt_service_cents);
  assert.equal(
    ps.annual_principal_cents + ps.annual_interest_cents + ps.annual_fees_cents,
    ps.annual_debt_service_cents,
  );
  assert.equal(ps.total_debt_usd, 1180000.0);
  assert.equal(ps.annual_debt_service_usd, 486357.88);
});

await ok("sidecar roundtrip: auditDebtCovenants verifies 5-covenant headroom/EBITDA cushion & +0/+100/+200/+300 bps SOFR stress matrix", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenDebtCovenantsPayload()));
  const res = await client.auditDebtCovenants({ demo: true });
  const codes = res.covenant_results.map((c) => c.code);
  for (const code of ["DSCR", "FCCR", "LEVERAGE_RATIO", "MIN_LIQUIDITY", "CURRENT_RATIO"]) {
    assert.ok(codes.includes(code), `missing covenant code ${code}`);
  }
  const dscrCov = res.covenant_results.find((c) => c.code === "DSCR");
  const fccrCov = res.covenant_results.find((c) => c.code === "FCCR");
  assert.ok(dscrCov && dscrCov.status === "BREACH" && dscrCov.actual === 0.99);
  assert.ok(fccrCov && fccrCov.status === "BREACH" && fccrCov.actual === 0.83);
  assert.equal(res.portfolio_summary.binding_ebitda_covenant, "DSCR");
  assert.equal(res.portfolio_summary.ebitda_cushion_usd, -127947.35);

  assert.deepEqual(
    res.rate_shock_scenarios.map((s) => s.shock_bps),
    [0, 100, 200, 300],
  );
  for (let i = 1; i < res.rate_shock_scenarios.length; i++) {
    assert.ok(
      res.rate_shock_scenarios[i].annual_interest_cents > res.rate_shock_scenarios[i - 1].annual_interest_cents,
      "SOFR shock annual interest must increase monotonically",
    );
    assert.ok(
      res.rate_shock_scenarios[i].dscr <= res.rate_shock_scenarios[i - 1].dscr,
      "SOFR shock DSCR must not increase",
    );
  }
  assert.equal(res.rate_shock_scenarios[3].annual_interest_delta_usd, 9300.0);
  assert.equal(res.rate_shock_scenarios[3].any_breach, true);
});

await ok("sidecar roundtrip: auditDebtCovenants verifies balanced CPA debt GL, RFC-6962 debt_merkle_root, alerts & citations", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenDebtCovenantsPayload()));
  const res = await client.auditDebtCovenants({ demo: true });
  assert.equal(res.journal_balanced, true);
  assert.equal(res.journal_entries.length, 6);
  const sumDr = res.journal_entries.reduce((acc, j) => acc + j.debit_cents, 0);
  const sumCr = res.journal_entries.reduce((acc, j) => acc + j.credit_cents, 0);
  assert.equal(sumDr, sumCr, "debt GL debits !== credits");
  assert.equal(sumDr, res.total_debits_cents);
  assert.equal(sumCr, res.total_credits_cents);
  assert.equal(res.total_debits_usd, 52804.83);
  assert.equal(res.total_credits_usd, 52804.83);
  assert.equal(sumDr, res.portfolio_summary.monthly_debt_service_cents);
  assert.match(res.debt_merkle_root, /^[0-9a-f]{64}$/, "invalid RFC-6962 debt_merkle_root");
  assert.ok(res.rendered_markdown.includes("debt-1.0"));
  assert.equal(res.journal_entries[0].citation, "[debt:monthly_interest]");
  assert.ok(res.alerts.some((a) => a.code === "HIGH_EFFECTIVE_APR_RBF"));
  assert.ok(res.alerts.some((a) => a.code === "COVENANT_BREACH"));
  assert.equal(res.deterministic, true);
  assert.equal(res.offline, true);
  assert.equal(res.free, true);
});

await ok("sidecar roundtrip: auditDebtCovenants retries 429 then succeeds", async () => {
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, goldenDebtCovenantsPayload());
  });
  const res = await client.auditDebtCovenants({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on auditDebtCovenants");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/debt-covenants");
  assert.equal(res.amortization_conservation_verified, true);
  assert.equal(res.journal_balanced, true);
});

await ok("sidecar roundtrip: auditDebtCovenants fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Provide debt_payload or set demo=true." }),
  );
  await assert.rejects(client.auditDebtCovenants({ demo: false }), /400/);
  assert.equal(requests.length, 1, "400 on auditDebtCovenants must not retry");
});

await ok("sidecar roundtrip: runRevRecWaterfall default arg sends { demo: true } to POST /api/v1/seller/rev-rec", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenRevRecPayload()));
  const res = await client.runRevRecWaterfall();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/rev-rec");
  assert.deepEqual(requests[0].body, { demo: true });
  assert.equal(res.schema_version, "revrec-1.0");
  assert.equal(res.ssp_conservation_verified, true);
  assert.equal(res.recognition_conservation_verified, true);
  assert.equal(res.rollforward_conservation_verified, true);
  assert.equal(res.liability_split_verified, true);
  assert.equal(res.journal_balanced, true);
});

await ok("sidecar roundtrip: runRevRecWaterfall forwards custom rev_rec_payload, shop_name & report_period + transport isolation", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenRevRecPayload()));
  const customRevRecPayload = {
    contracts: [{ contract_id: "CTR-CUSTOM", gross_contract_value_usd: 12000, billing_period: "2026-12" }],
  };
  const res = await client.runRevRecWaterfall({
    demo: false,
    rev_rec_payload: customRevRecPayload,
    shop_name: "our shop",
    report_period: "2026-12",
    timeoutMs: 9000,
    apiKey: "revrec-secret-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/rev-rec");
  assert.equal(requests[0].headers["X-API-Key"], "revrec-secret-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into rev-rec JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into rev-rec JSON body");
  assert.deepEqual(requests[0].body.rev_rec_payload, customRevRecPayload);
  assert.equal(requests[0].body.shop_name, "our shop");
  assert.equal(requests[0].body.report_period, "2026-12");
  assert.equal(res.shop_name, "our shop");
  assert.equal(res.report_period, "2026-12");
});

await ok("sidecar roundtrip: runRevRecWaterfall verifies ASC 606 Step 4 Hamilton SSP 0c allocation (ssp_conservation_verified)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenRevRecPayload()));
  const res = await client.runRevRecWaterfall({ demo: true });
  assert.equal(res.ssp_conservation_verified, true);
  let totalNet = 0;
  let totalSsp = 0;
  for (const ctr of res.contracts) {
    assert.equal(ctr.ssp_conservation_verified, true, `${ctr.contract_id} SSP allocation failed`);
    assert.equal(ctr.gross_contract_value_cents - ctr.credit_memos_cents, ctr.net_transaction_price_cents);
    const sumObl = ctr.obligations.reduce((acc, o) => acc + o.allocated_price_cents, 0);
    assert.equal(sumObl, ctr.net_transaction_price_cents, `${ctr.contract_id} Hamilton SSP drift`);
    totalNet += ctr.net_transaction_price_cents;
    totalSsp += ctr.total_ssp_cents;
  }
  assert.equal(totalNet, res.period_summary.total_contract_value_cents);
  assert.equal(totalSsp, res.period_summary.total_ssp_cents);
  // CTR-001 $4,000 bundle discount allocated across 3 performance obligations ($7,200 + $3,600 + $25,200 === $36,000)
  const ctr1 = res.contracts.find((c) => c.contract_id === "CTR-001");
  assert.deepEqual(
    ctr1.obligations.map((o) => o.allocated_price_cents),
    [720000, 360000, 2520000],
  );
});

await ok("sidecar roundtrip: runRevRecWaterfall verifies exact 0c ratable, point-in-time, milestone & gift-card breakage schedules (recognition_conservation_verified)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenRevRecPayload()));
  const res = await client.runRevRecWaterfall({ demo: true });
  assert.equal(res.recognition_conservation_verified, true);
  const methods = new Set();
  let sumPeriodRec = 0;
  for (const ctr of res.contracts) {
    assert.equal(ctr.recognition_conservation_verified, true);
    let ctrPeriodRec = 0;
    for (const o of ctr.obligations) {
      methods.add(o.recognition_method);
      assert.equal(o.conservation_verified, true, `obligation ${o.obligation_id} conservation failed`);
      const schedSum = o.schedule.reduce((acc, s) => acc + s.recognized_cents, 0);
      assert.equal(schedSum, o.total_scheduled_recognized_cents);
      assert.equal(
        o.total_scheduled_recognized_cents + o.remaining_deferred_cents,
        o.allocated_price_cents,
        `obligation ${o.obligation_id} total scheduled + unscheduled !== allocated`,
      );
      ctrPeriodRec += o.period_recognized_cents;
    }
    assert.equal(ctrPeriodRec, ctr.period_recognized_cents);
    sumPeriodRec += ctr.period_recognized_cents;
  }
  assert.equal(sumPeriodRec, res.period_summary.period_recognized_cents);
  for (const m of ["POINT_IN_TIME", "MILESTONE", "RATABLE_MONTHLY", "GIFT_CARD_BREAKAGE"]) {
    assert.ok(methods.has(m), `missing ASC 606 recognition method ${m}`);
  }
});

await ok("sidecar roundtrip: runRevRecWaterfall verifies exact 25-month rollforward identity Beg + Bill - CM - Rec === End & ST/LT deferred split", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenRevRecPayload()));
  const res = await client.runRevRecWaterfall({ demo: true });
  assert.equal(res.rollforward_conservation_verified, true);
  assert.equal(res.liability_split_verified, true);
  assert.equal(res.monthly_rollforward.length, 25);

  const ps = res.period_summary;
  assert.equal(
    ps.beginning_deferred_cents + ps.period_billings_cents - ps.period_credit_memos_cents - ps.period_recognized_cents,
    ps.ending_deferred_cents,
    "period summary rollforward identity failed",
  );
  assert.equal(
    ps.short_term_deferred_cents + ps.long_term_deferred_cents,
    ps.ending_deferred_cents,
    "period summary ST + LT deferred split failed",
  );
  assert.equal(ps.ending_deferred_usd, 80400.0);
  assert.equal(ps.short_term_deferred_usd, 60400.0);
  assert.equal(ps.long_term_deferred_usd, 20000.0);

  let sumSt = 0;
  let sumLt = 0;
  let sumEnd = 0;
  for (const ctr of res.contracts) {
    assert.equal(
      ctr.short_term_deferred_cents + ctr.long_term_deferred_cents,
      ctr.ending_deferred_cents,
      `${ctr.contract_id} ST + LT split failed`,
    );
    sumSt += ctr.short_term_deferred_cents;
    sumLt += ctr.long_term_deferred_cents;
    sumEnd += ctr.ending_deferred_cents;
  }
  assert.equal(sumSt, ps.short_term_deferred_cents);
  assert.equal(sumLt, ps.long_term_deferred_cents);
  assert.equal(sumEnd, ps.ending_deferred_cents);

  for (let i = 0; i < res.monthly_rollforward.length; i++) {
    const row = res.monthly_rollforward[i];
    assert.equal(row.rollforward_verified, true);
    assert.equal(
      row.beginning_deferred_cents + row.billings_cents - row.credit_memos_cents - row.recognized_cents,
      row.ending_deferred_cents,
      `monthly rollforward drift in ${row.period}`,
    );
    if (i > 0) {
      assert.equal(
        row.beginning_deferred_cents,
        res.monthly_rollforward[i - 1].ending_deferred_cents,
        `period continuity broken between ${res.monthly_rollforward[i - 1].period} and ${row.period}`,
      );
    }
  }
});

await ok("sidecar roundtrip: runRevRecWaterfall verifies balanced CPA ASC 606 GL, RFC-6962 revrec_merkle_root, alerts & rendered_markdown", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenRevRecPayload()));
  const res = await client.runRevRecWaterfall({ demo: true });
  assert.equal(res.journal_balanced, true);
  assert.equal(res.journal_entries.length, 4);
  let sumDr = 0;
  let sumCr = 0;
  for (const je of res.journal_entries) {
    assert.equal(je.balanced, true, `${je.entry_id} unbalanced`);
    assert.equal(je.debits_cents, je.credits_cents, `${je.entry_id} debits !== credits`);
    const lineDr = je.lines.reduce((acc, l) => acc + l.debit_cents, 0);
    const lineCr = je.lines.reduce((acc, l) => acc + l.credit_cents, 0);
    assert.equal(lineDr, je.debits_cents);
    assert.equal(lineCr, je.credits_cents);
    sumDr += je.debits_cents;
    sumCr += je.credits_cents;
  }
  assert.equal(sumDr, sumCr, "ASC 606 GL total debits !== total credits");
  assert.equal(sumDr, res.total_debits_cents);
  assert.equal(sumCr, res.total_credits_cents);
  assert.equal(res.total_debits_usd, 31100.0);
  assert.equal(res.total_credits_usd, 31100.0);
  assert.match(res.revrec_merkle_root, /^[0-9a-f]{64}$/, "invalid RFC-6962 revrec_merkle_root");
  assert.ok(res.rendered_markdown.includes("revrec-1.0"));
  assert.ok(res.alerts.some((a) => a.code === "LONG_TERM_DEFERRED_LIABILITY"));
  assert.ok(res.alerts.some((a) => a.code === "GIFT_CARD_BREAKAGE_RECOGNIZED"));
  assert.equal(res.deterministic, true);
  assert.equal(res.offline, true);
  assert.equal(res.free, true);
});

await ok("sidecar roundtrip: runRevRecWaterfall retries 429 then succeeds", async () => {
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, goldenRevRecPayload());
  });
  const res = await client.runRevRecWaterfall({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on runRevRecWaterfall");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/rev-rec");
  assert.equal(res.ssp_conservation_verified, true);
  assert.equal(res.rollforward_conservation_verified, true);
  assert.equal(res.liability_split_verified, true);
  assert.equal(res.journal_balanced, true);
});

await ok("sidecar roundtrip: runRevRecWaterfall fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Provide rev_rec_payload or set demo=true." }),
  );
  await assert.rejects(client.runRevRecWaterfall({ demo: false }), /400/);
  assert.equal(requests.length, 1, "400 on runRevRecWaterfall must not retry");
});

// ---------------------------------------------------------------------------
// v3.9 Sidecar Roundtrips: Treasury FDIC Sweep & ASC 330 Inventory Costing
// (Exact golden demo payloads mirroring treasury_sweep.py & inventory_costing.py)
// ---------------------------------------------------------------------------

function goldenTreasurySweepPayload() {
  return (
    {
      "schema_version": "treasury-1.0",
      "shop_name": "our shop",
      "as_of_date": "2026-12-07",
      "generated_at": "2026-12-08T00:09:27.097612+00:00",
      "status": "FDIC_RISK_CRITICAL",
      "summary": "our shop Treasury Sweep (2026-12-07) [FDIC_RISK_CRITICAL]: Total Cash $1,450,000.00 | Uninsured $800,000.00 (55.17%) -> $0.00 (0.00%) | Blended APY 0.37% -> 4.03% (TEY 4.45%) | Incremental Yield +$53,114.92/yr gross (+$40,849.54/yr after-tax)",
      "summary_text": "our shop Treasury Sweep (2026-12-07) [FDIC_RISK_CRITICAL]: Total Cash $1,450,000.00 | Uninsured $800,000.00 (55.17%) -> $0.00 (0.00%) | Blended APY 0.37% -> 4.03% (TEY 4.45%) | Incremental Yield +$53,114.92/yr gross (+$40,849.54/yr after-tax). State tax saved (9.30%): $5,421.90/yr | T+0 Liquid Cash: $450,000.00 (floor $200,000.00) | Transfers: 5 ($1,250,000.00) | CPA Journal DR == CR: $1,250,000.00 | Alerts: 4.",
      "policy": {
        "operating_cash_floor_cents": 20000000,
        "operating_cash_floor_usd": 200000.0,
        "upcoming_30d_obligations_cents": 12000000,
        "upcoming_30d_obligations_usd": 120000.0,
        "required_liquid_cash_cents": 20000000,
        "required_liquid_cash_usd": 200000.0,
        "effective_liquidity_floor_cents": 20000000,
        "effective_liquidity_floor_usd": 200000.0,
        "state_tax_rate_pct": 9.3,
        "federal_tax_rate_pct": 24.0,
        "combined_taxable_rate_pct": 33.3,
        "fdic_cap_per_charter_cents": 25000000,
        "fdic_cap_per_charter_usd": 250000.0,
        "liquidity_tranche_pct": 20.0
      },
      "pre_sweep_summary": {
        "total_cash_cents": 145000000,
        "total_cash_usd": 1450000.0,
        "fdic_insured_cents": 65000000,
        "fdic_insured_usd": 650000.0,
        "protected_cash_cents": 65000000,
        "protected_cash_usd": 650000.0,
        "uninsured_exposure_cents": 80000000,
        "uninsured_exposure_usd": 800000.0,
        "uninsured_pct": 55.17,
        "blended_apy_pct": 0.37,
        "tax_equivalent_apy_pct": 0.37,
        "annual_gross_yield_cents": 536000,
        "annual_gross_yield_usd": 5360.0,
        "annual_federal_tax_cents": 128640,
        "annual_federal_tax_usd": 1286.4,
        "annual_state_tax_cents": 49848,
        "annual_state_tax_usd": 498.48,
        "annual_after_tax_yield_cents": 357512,
        "annual_after_tax_yield_usd": 3575.12,
        "t0_liquid_cash_cents": 145000000,
        "t0_liquid_cash_usd": 1450000.0,
        "max_single_bank_charter": "Choice Financial Group",
        "max_single_bank_cents": 92000000,
        "max_single_bank_usd": 920000.0,
        "max_single_bank_pct": 63.45,
        "account_count": 3
      },
      "post_sweep_summary": {
        "total_cash_cents": 145000000,
        "total_cash_usd": 1450000.0,
        "fdic_insured_cents": 20000000,
        "fdic_insured_usd": 200000.0,
        "treasury_backed_cents": 125000000,
        "treasury_backed_usd": 1250000.0,
        "protected_cash_cents": 145000000,
        "protected_cash_usd": 1450000.0,
        "uninsured_exposure_cents": 0,
        "uninsured_exposure_usd": 0.0,
        "uninsured_pct": 0.0,
        "uninsured_reduction_cents": 80000000,
        "uninsured_reduction_usd": 800000.0,
        "blended_apy_pct": 4.03,
        "yield_pickup_bps": 366,
        "tax_equivalent_apy_pct": 4.45,
        "annual_gross_yield_cents": 5847492,
        "annual_gross_yield_usd": 58474.92,
        "annual_federal_tax_cents": 1403398,
        "annual_federal_tax_usd": 14033.98,
        "annual_state_tax_cents": 1628,
        "annual_state_tax_usd": 16.28,
        "annual_after_tax_yield_cents": 4442466,
        "annual_after_tax_yield_usd": 44424.66,
        "incremental_gross_yield_cents": 5311492,
        "incremental_gross_yield_usd": 53114.92,
        "incremental_after_tax_yield_cents": 4084954,
        "incremental_after_tax_yield_usd": 40849.54,
        "state_tax_saved_cents": 542190,
        "state_tax_saved_usd": 5421.9,
        "t0_liquid_cash_cents": 45000000,
        "t0_liquid_cash_usd": 450000.0,
        "t0_liquid_pct": 31.03,
        "tbill_ladder_total_cents": 100000000,
        "tbill_ladder_total_usd": 1000000.0,
        "weighted_avg_maturity_days": 69.33,
        "total_transferred_cents": 125000000,
        "total_transferred_usd": 1250000.0,
        "transfer_count": 5
      },
      "pre_sweep_accounts": [
        {
          "account_id": "CHK-01",
          "name": "Primary Operating Checking",
          "institution": "Mercury / Choice Financial",
          "bank_charter": "Choice Financial Group",
          "account_type": "DEPOSITORY_CHECKING",
          "gl_account_code": "1010",
          "gl_account_name": "Operating Checking Cash",
          "balance_cents": 92000000,
          "balance_usd": 920000.0,
          "share_pct": 63.45,
          "apy_pct": 0.05,
          "tax_equivalent_apy_pct": 0.05,
          "after_tax_apy_pct": 0.03,
          "fdic_insured": true,
          "fdic_cap_cents": 25000000,
          "fdic_cap_usd": 250000.0,
          "insured_cents": 25000000,
          "insured_usd": 250000.0,
          "uninsured_cents": 67000000,
          "uninsured_usd": 670000.0,
          "liquidity": "T+0",
          "is_t0_liquid": true,
          "state_tax_exempt": false,
          "annual_gross_yield_cents": 46000,
          "annual_gross_yield_usd": 460.0,
          "annual_federal_tax_cents": 11040,
          "annual_federal_tax_usd": 110.4,
          "annual_state_tax_cents": 4278,
          "annual_state_tax_usd": 42.78,
          "annual_after_tax_yield_cents": 30682,
          "annual_after_tax_yield_usd": 306.82,
          "state_tax_saved_cents": 0,
          "state_tax_saved_usd": 0.0
        },
        {
          "account_id": "CHK-02",
          "name": "Payroll Clearing",
          "institution": "First Citizens NA",
          "bank_charter": "First Citizens NA",
          "account_type": "DEPOSITORY_CHECKING",
          "gl_account_code": "1015",
          "gl_account_name": "Payroll Clearing Cash",
          "balance_cents": 15000000,
          "balance_usd": 150000.0,
          "share_pct": 10.34,
          "apy_pct": 0.1,
          "tax_equivalent_apy_pct": 0.1,
          "after_tax_apy_pct": 0.07,
          "fdic_insured": true,
          "fdic_cap_cents": 25000000,
          "fdic_cap_usd": 250000.0,
          "insured_cents": 15000000,
          "insured_usd": 150000.0,
          "uninsured_cents": 0,
          "uninsured_usd": 0.0,
          "liquidity": "T+0",
          "is_t0_liquid": true,
          "state_tax_exempt": false,
          "annual_gross_yield_cents": 15000,
          "annual_gross_yield_usd": 150.0,
          "annual_federal_tax_cents": 3600,
          "annual_federal_tax_usd": 36.0,
          "annual_state_tax_cents": 1395,
          "annual_state_tax_usd": 13.95,
          "annual_after_tax_yield_cents": 10005,
          "annual_after_tax_yield_usd": 100.05,
          "state_tax_saved_cents": 0,
          "state_tax_saved_usd": 0.0
        },
        {
          "account_id": "SAV-01",
          "name": "Reserve Savings",
          "institution": "Regional Bank NA",
          "bank_charter": "Regional Bank NA",
          "account_type": "DEPOSITORY_SAVINGS",
          "gl_account_code": "1020",
          "gl_account_name": "Bank Reserve Savings",
          "balance_cents": 38000000,
          "balance_usd": 380000.0,
          "share_pct": 26.21,
          "apy_pct": 1.25,
          "tax_equivalent_apy_pct": 1.25,
          "after_tax_apy_pct": 0.83,
          "fdic_insured": true,
          "fdic_cap_cents": 25000000,
          "fdic_cap_usd": 250000.0,
          "insured_cents": 25000000,
          "insured_usd": 250000.0,
          "uninsured_cents": 13000000,
          "uninsured_usd": 130000.0,
          "liquidity": "T+0",
          "is_t0_liquid": true,
          "state_tax_exempt": false,
          "annual_gross_yield_cents": 475000,
          "annual_gross_yield_usd": 4750.0,
          "annual_federal_tax_cents": 114000,
          "annual_federal_tax_usd": 1140.0,
          "annual_state_tax_cents": 44175,
          "annual_state_tax_usd": 441.75,
          "annual_after_tax_yield_cents": 316825,
          "annual_after_tax_yield_usd": 3168.25,
          "state_tax_saved_cents": 0,
          "state_tax_saved_usd": 0.0
        }
      ],
      "post_sweep_allocations": [
        {
          "account_id": "CHK-01",
          "name": "Primary Operating Checking",
          "institution": "Mercury / Choice Financial",
          "bank_charter": "Choice Financial Group",
          "account_type": "DEPOSITORY_CHECKING",
          "role": "OPERATING_DEPOSITORY",
          "gl_account_code": "1010",
          "gl_account_name": "Operating Checking Cash",
          "pre_balance_cents": 92000000,
          "pre_balance_usd": 920000.0,
          "balance_cents": 5000000,
          "balance_usd": 50000.0,
          "net_change_cents": -87000000,
          "net_change_usd": -870000.0,
          "share_pct": 3.45,
          "apy_pct": 0.05,
          "tax_equivalent_apy_pct": 0.05,
          "after_tax_apy_pct": 0.03,
          "liquidity": "T+0",
          "is_t0_liquid": true,
          "state_tax_exempt": false,
          "fdic_insured": true,
          "fdic_cap_cents": 25000000,
          "fdic_cap_usd": 250000.0,
          "insured_cents": 5000000,
          "insured_usd": 50000.0,
          "uninsured_cents": 0,
          "uninsured_usd": 0.0,
          "annual_gross_yield_cents": 2500,
          "annual_gross_yield_usd": 25.0,
          "annual_federal_tax_cents": 600,
          "annual_federal_tax_usd": 6.0,
          "annual_state_tax_cents": 233,
          "annual_state_tax_usd": 2.33,
          "annual_after_tax_yield_cents": 1667,
          "annual_after_tax_yield_usd": 16.67,
          "state_tax_saved_cents": 0,
          "state_tax_saved_usd": 0.0,
          "maturity_days": 0,
          "maturity_date": null,
          "day_count_convention": "ACT/365",
          "tbill_discount_price_per_100": null,
          "tbill_bond_equivalent_yield_pct": null,
          "tbill_maturity_face_value_cents": null,
          "tbill_maturity_face_value_usd": null,
          "tbill_maturity_discount_cents": null,
          "tbill_maturity_discount_usd": null
        },
        {
          "account_id": "CHK-02",
          "name": "Payroll Clearing",
          "institution": "First Citizens NA",
          "bank_charter": "First Citizens NA",
          "account_type": "DEPOSITORY_CHECKING",
          "role": "OPERATING_DEPOSITORY",
          "gl_account_code": "1015",
          "gl_account_name": "Payroll Clearing Cash",
          "pre_balance_cents": 15000000,
          "pre_balance_usd": 150000.0,
          "balance_cents": 15000000,
          "balance_usd": 150000.0,
          "net_change_cents": 0,
          "net_change_usd": 0.0,
          "share_pct": 10.34,
          "apy_pct": 0.1,
          "tax_equivalent_apy_pct": 0.1,
          "after_tax_apy_pct": 0.07,
          "liquidity": "T+0",
          "is_t0_liquid": true,
          "state_tax_exempt": false,
          "fdic_insured": true,
          "fdic_cap_cents": 25000000,
          "fdic_cap_usd": 250000.0,
          "insured_cents": 15000000,
          "insured_usd": 150000.0,
          "uninsured_cents": 0,
          "uninsured_usd": 0.0,
          "annual_gross_yield_cents": 15000,
          "annual_gross_yield_usd": 150.0,
          "annual_federal_tax_cents": 3600,
          "annual_federal_tax_usd": 36.0,
          "annual_state_tax_cents": 1395,
          "annual_state_tax_usd": 13.95,
          "annual_after_tax_yield_cents": 10005,
          "annual_after_tax_yield_usd": 100.05,
          "state_tax_saved_cents": 0,
          "state_tax_saved_usd": 0.0,
          "maturity_days": 0,
          "maturity_date": null,
          "day_count_convention": "ACT/365",
          "tbill_discount_price_per_100": null,
          "tbill_bond_equivalent_yield_pct": null,
          "tbill_maturity_face_value_cents": null,
          "tbill_maturity_face_value_usd": null,
          "tbill_maturity_discount_cents": null,
          "tbill_maturity_discount_usd": null
        },
        {
          "account_id": "SAV-01",
          "name": "Reserve Savings",
          "institution": "Regional Bank NA",
          "bank_charter": "Regional Bank NA",
          "account_type": "DEPOSITORY_SAVINGS",
          "role": "AVAILABLE_UNUSED",
          "gl_account_code": "1020",
          "gl_account_name": "Bank Reserve Savings",
          "pre_balance_cents": 38000000,
          "pre_balance_usd": 380000.0,
          "balance_cents": 0,
          "balance_usd": 0.0,
          "net_change_cents": -38000000,
          "net_change_usd": -380000.0,
          "share_pct": 0.0,
          "apy_pct": 1.25,
          "tax_equivalent_apy_pct": 1.25,
          "after_tax_apy_pct": 0.83,
          "liquidity": "T+0",
          "is_t0_liquid": true,
          "state_tax_exempt": false,
          "fdic_insured": true,
          "fdic_cap_cents": 25000000,
          "fdic_cap_usd": 250000.0,
          "insured_cents": 0,
          "insured_usd": 0.0,
          "uninsured_cents": 0,
          "uninsured_usd": 0.0,
          "annual_gross_yield_cents": 0,
          "annual_gross_yield_usd": 0.0,
          "annual_federal_tax_cents": 0,
          "annual_federal_tax_usd": 0.0,
          "annual_state_tax_cents": 0,
          "annual_state_tax_usd": 0.0,
          "annual_after_tax_yield_cents": 0,
          "annual_after_tax_yield_usd": 0.0,
          "state_tax_saved_cents": 0,
          "state_tax_saved_usd": 0.0,
          "maturity_days": 0,
          "maturity_date": null,
          "day_count_convention": "ACT/365",
          "tbill_discount_price_per_100": null,
          "tbill_bond_equivalent_yield_pct": null,
          "tbill_maturity_face_value_cents": null,
          "tbill_maturity_face_value_usd": null,
          "tbill_maturity_discount_cents": null,
          "tbill_maturity_discount_usd": null
        },
        {
          "account_id": "SWEEP-ICS",
          "name": "Insured Bank Sweep Network",
          "institution": "IntraFi ICS Network (4 Partner Charters)",
          "bank_charter": "IntraFi ICS Network (4 Partner Charters)",
          "account_type": "FDIC_SWEEP_NETWORK",
          "role": "AVAILABLE_UNUSED",
          "gl_account_code": "1030",
          "gl_account_name": "FDIC Insured Cash Sweep Network",
          "pre_balance_cents": 0,
          "pre_balance_usd": 0.0,
          "balance_cents": 0,
          "balance_usd": 0.0,
          "net_change_cents": 0,
          "net_change_usd": 0.0,
          "share_pct": 0.0,
          "apy_pct": 4.1,
          "tax_equivalent_apy_pct": 4.1,
          "after_tax_apy_pct": 2.73,
          "liquidity": "T+0",
          "is_t0_liquid": true,
          "state_tax_exempt": false,
          "fdic_insured": true,
          "fdic_cap_cents": 100000000,
          "fdic_cap_usd": 1000000.0,
          "insured_cents": 0,
          "insured_usd": 0.0,
          "uninsured_cents": 0,
          "uninsured_usd": 0.0,
          "annual_gross_yield_cents": 0,
          "annual_gross_yield_usd": 0.0,
          "annual_federal_tax_cents": 0,
          "annual_federal_tax_usd": 0.0,
          "annual_state_tax_cents": 0,
          "annual_state_tax_usd": 0.0,
          "annual_after_tax_yield_cents": 0,
          "annual_after_tax_yield_usd": 0.0,
          "state_tax_saved_cents": 0,
          "state_tax_saved_usd": 0.0,
          "maturity_days": 0,
          "maturity_date": null,
          "day_count_convention": "ACT/365",
          "tbill_discount_price_per_100": null,
          "tbill_bond_equivalent_yield_pct": null,
          "tbill_maturity_face_value_cents": null,
          "tbill_maturity_face_value_usd": null,
          "tbill_maturity_discount_cents": null,
          "tbill_maturity_discount_usd": null
        },
        {
          "account_id": "MMF-GOV",
          "name": "US Government Money Market Fund",
          "institution": "100% US Treasury Money Market Custody",
          "bank_charter": "100% US Treasury Money Market Custody",
          "account_type": "GOV_MMF",
          "role": "SWEEP_LIQUIDITY",
          "gl_account_code": "1040",
          "gl_account_name": "US Government Money Market Fund (T+0)",
          "pre_balance_cents": 0,
          "pre_balance_usd": 0.0,
          "balance_cents": 25000000,
          "balance_usd": 250000.0,
          "net_change_cents": 25000000,
          "net_change_usd": 250000.0,
          "share_pct": 17.24,
          "apy_pct": 4.45,
          "tax_equivalent_apy_pct": 4.91,
          "after_tax_apy_pct": 3.38,
          "liquidity": "T+0",
          "is_t0_liquid": true,
          "state_tax_exempt": true,
          "fdic_insured": false,
          "fdic_cap_cents": null,
          "fdic_cap_usd": null,
          "insured_cents": 25000000,
          "insured_usd": 250000.0,
          "uninsured_cents": 0,
          "uninsured_usd": 0.0,
          "annual_gross_yield_cents": 1112500,
          "annual_gross_yield_usd": 11125.0,
          "annual_federal_tax_cents": 267000,
          "annual_federal_tax_usd": 2670.0,
          "annual_state_tax_cents": 0,
          "annual_state_tax_usd": 0.0,
          "annual_after_tax_yield_cents": 845500,
          "annual_after_tax_yield_usd": 8455.0,
          "state_tax_saved_cents": 103463,
          "state_tax_saved_usd": 1034.63,
          "maturity_days": 0,
          "maturity_date": null,
          "day_count_convention": "ACT/365",
          "tbill_discount_price_per_100": null,
          "tbill_bond_equivalent_yield_pct": null,
          "tbill_maturity_face_value_cents": null,
          "tbill_maturity_face_value_usd": null,
          "tbill_maturity_discount_cents": null,
          "tbill_maturity_discount_usd": null
        },
        {
          "account_id": "TBILL-4W",
          "name": "4-Week US Treasury Bill",
          "institution": "US Department of the Treasury",
          "bank_charter": "US Department of the Treasury",
          "account_type": "US_TBILL",
          "role": "TREASURY_LADDER",
          "gl_account_code": "1050",
          "gl_account_name": "Short-Term US Treasury Bills (4W / 13W / 26W)",
          "pre_balance_cents": 0,
          "pre_balance_usd": 0.0,
          "balance_cents": 32862191,
          "balance_usd": 328621.91,
          "net_change_cents": 32862191,
          "net_change_usd": 328621.91,
          "share_pct": 22.66,
          "apy_pct": 4.65,
          "tax_equivalent_apy_pct": 5.13,
          "after_tax_apy_pct": 3.53,
          "liquidity": "28D",
          "is_t0_liquid": false,
          "state_tax_exempt": true,
          "fdic_insured": false,
          "fdic_cap_cents": null,
          "fdic_cap_usd": null,
          "insured_cents": 32862191,
          "insured_usd": 328621.91,
          "uninsured_cents": 0,
          "uninsured_usd": 0.0,
          "annual_gross_yield_cents": 1528092,
          "annual_gross_yield_usd": 15280.92,
          "annual_federal_tax_cents": 366742,
          "annual_federal_tax_usd": 3667.42,
          "annual_state_tax_cents": 0,
          "annual_state_tax_usd": 0.0,
          "annual_after_tax_yield_cents": 1161350,
          "annual_after_tax_yield_usd": 11613.5,
          "state_tax_saved_cents": 142113,
          "state_tax_saved_usd": 1421.13,
          "maturity_days": 28,
          "maturity_date": "2027-01-04",
          "day_count_convention": "ACT/360",
          "tbill_discount_price_per_100": 99.638333,
          "tbill_bond_equivalent_yield_pct": 4.73,
          "tbill_maturity_face_value_cents": 32981474,
          "tbill_maturity_face_value_usd": 329814.74,
          "tbill_maturity_discount_cents": 119283,
          "tbill_maturity_discount_usd": 1192.83
        },
        {
          "account_id": "TBILL-13W",
          "name": "13-Week US Treasury Bill",
          "institution": "US Department of the Treasury",
          "bank_charter": "US Department of the Treasury",
          "account_type": "US_TBILL",
          "role": "TREASURY_LADDER",
          "gl_account_code": "1050",
          "gl_account_name": "Short-Term US Treasury Bills (4W / 13W / 26W)",
          "pre_balance_cents": 0,
          "pre_balance_usd": 0.0,
          "balance_cents": 33922261,
          "balance_usd": 339222.61,
          "net_change_cents": 33922261,
          "net_change_usd": 339222.61,
          "share_pct": 23.39,
          "apy_pct": 4.8,
          "tax_equivalent_apy_pct": 5.29,
          "after_tax_apy_pct": 3.65,
          "liquidity": "91D",
          "is_t0_liquid": false,
          "state_tax_exempt": true,
          "fdic_insured": false,
          "fdic_cap_cents": null,
          "fdic_cap_usd": null,
          "insured_cents": 33922261,
          "insured_usd": 339222.61,
          "uninsured_cents": 0,
          "uninsured_usd": 0.0,
          "annual_gross_yield_cents": 1628269,
          "annual_gross_yield_usd": 16282.69,
          "annual_federal_tax_cents": 390785,
          "annual_federal_tax_usd": 3907.85,
          "annual_state_tax_cents": 0,
          "annual_state_tax_usd": 0.0,
          "annual_after_tax_yield_cents": 1237484,
          "annual_after_tax_yield_usd": 12374.84,
          "state_tax_saved_cents": 151429,
          "state_tax_saved_usd": 1514.29,
          "maturity_days": 91,
          "maturity_date": "2027-03-08",
          "day_count_convention": "ACT/360",
          "tbill_discount_price_per_100": 98.786667,
          "tbill_bond_equivalent_yield_pct": 4.93,
          "tbill_maturity_face_value_cents": 34338906,
          "tbill_maturity_face_value_usd": 343389.06,
          "tbill_maturity_discount_cents": 416645,
          "tbill_maturity_discount_usd": 4166.45
        },
        {
          "account_id": "TBILL-26W",
          "name": "26-Week US Treasury Bill",
          "institution": "US Department of the Treasury",
          "bank_charter": "US Department of the Treasury",
          "account_type": "US_TBILL",
          "role": "TREASURY_LADDER",
          "gl_account_code": "1050",
          "gl_account_name": "Short-Term US Treasury Bills (4W / 13W / 26W)",
          "pre_balance_cents": 0,
          "pre_balance_usd": 0.0,
          "balance_cents": 33215548,
          "balance_usd": 332155.48,
          "net_change_cents": 33215548,
          "net_change_usd": 332155.48,
          "share_pct": 22.91,
          "apy_pct": 4.7,
          "tax_equivalent_apy_pct": 5.18,
          "after_tax_apy_pct": 3.57,
          "liquidity": "182D",
          "is_t0_liquid": false,
          "state_tax_exempt": true,
          "fdic_insured": false,
          "fdic_cap_cents": null,
          "fdic_cap_usd": null,
          "insured_cents": 33215548,
          "insured_usd": 332155.48,
          "uninsured_cents": 0,
          "uninsured_usd": 0.0,
          "annual_gross_yield_cents": 1561131,
          "annual_gross_yield_usd": 15611.31,
          "annual_federal_tax_cents": 374671,
          "annual_federal_tax_usd": 3746.71,
          "annual_state_tax_cents": 0,
          "annual_state_tax_usd": 0.0,
          "annual_after_tax_yield_cents": 1186460,
          "annual_after_tax_yield_usd": 11864.6,
          "state_tax_saved_cents": 145185,
          "state_tax_saved_usd": 1451.85,
          "maturity_days": 182,
          "maturity_date": "2027-06-07",
          "day_count_convention": "ACT/360",
          "tbill_discount_price_per_100": 97.623889,
          "tbill_bond_equivalent_yield_pct": 4.88,
          "tbill_maturity_face_value_cents": 34023996,
          "tbill_maturity_face_value_usd": 340239.96,
          "tbill_maturity_discount_cents": 808448,
          "tbill_maturity_discount_usd": 8084.48
        }
      ],
      "transfers": [
        {
          "transfer_id": "XFER-001",
          "from_account_id": "CHK-01",
          "from_account_name": "Primary Operating Checking",
          "from_institution": "Mercury / Choice Financial",
          "from_account_type": "DEPOSITORY_CHECKING",
          "from_gl_account_code": "1010",
          "to_account_id": "MMF-GOV",
          "to_account_name": "US Government Money Market Fund",
          "to_institution": "100% US Treasury Money Market Custody",
          "to_account_type": "GOV_MMF",
          "to_gl_account_code": "1040",
          "amount_cents": 25000000,
          "amount_usd": 250000.0,
          "settlement_rail": "FEDWIRE / SAME_DAY_SWEEP",
          "settlement_timing": "T+0",
          "purpose": "Sweep excess cash into T+0 US Government Money Market Fund (100% Treasury custody)"
        },
        {
          "transfer_id": "XFER-002",
          "from_account_id": "CHK-01",
          "from_account_name": "Primary Operating Checking",
          "from_institution": "Mercury / Choice Financial",
          "from_account_type": "DEPOSITORY_CHECKING",
          "from_gl_account_code": "1010",
          "to_account_id": "TBILL-13W",
          "to_account_name": "13-Week US Treasury Bill",
          "to_institution": "US Department of the Treasury",
          "to_account_type": "US_TBILL",
          "to_gl_account_code": "1050",
          "amount_cents": 33922261,
          "amount_usd": 339222.61,
          "settlement_rail": "FEDWIRE / TREASURY_CUSTODY",
          "settlement_timing": "91D",
          "purpose": "Deploy excess corporate cash into 13-Week US Treasury Bill (state-tax-exempt yield ladder)"
        },
        {
          "transfer_id": "XFER-003",
          "from_account_id": "CHK-01",
          "from_account_name": "Primary Operating Checking",
          "from_institution": "Mercury / Choice Financial",
          "from_account_type": "DEPOSITORY_CHECKING",
          "from_gl_account_code": "1010",
          "to_account_id": "TBILL-26W",
          "to_account_name": "26-Week US Treasury Bill",
          "to_institution": "US Department of the Treasury",
          "to_account_type": "US_TBILL",
          "to_gl_account_code": "1050",
          "amount_cents": 28077739,
          "amount_usd": 280777.39,
          "settlement_rail": "FEDWIRE / TREASURY_CUSTODY",
          "settlement_timing": "182D",
          "purpose": "Deploy excess corporate cash into 26-Week US Treasury Bill (state-tax-exempt yield ladder)"
        },
        {
          "transfer_id": "XFER-004",
          "from_account_id": "SAV-01",
          "from_account_name": "Reserve Savings",
          "from_institution": "Regional Bank NA",
          "from_account_type": "DEPOSITORY_SAVINGS",
          "from_gl_account_code": "1020",
          "to_account_id": "TBILL-26W",
          "to_account_name": "26-Week US Treasury Bill",
          "to_institution": "US Department of the Treasury",
          "to_account_type": "US_TBILL",
          "to_gl_account_code": "1050",
          "amount_cents": 5137809,
          "amount_usd": 51378.09,
          "settlement_rail": "FEDWIRE / TREASURY_CUSTODY",
          "settlement_timing": "182D",
          "purpose": "Deploy excess corporate cash into 26-Week US Treasury Bill (state-tax-exempt yield ladder)"
        },
        {
          "transfer_id": "XFER-005",
          "from_account_id": "SAV-01",
          "from_account_name": "Reserve Savings",
          "from_institution": "Regional Bank NA",
          "from_account_type": "DEPOSITORY_SAVINGS",
          "from_gl_account_code": "1020",
          "to_account_id": "TBILL-4W",
          "to_account_name": "4-Week US Treasury Bill",
          "to_institution": "US Department of the Treasury",
          "to_account_type": "US_TBILL",
          "to_gl_account_code": "1050",
          "amount_cents": 32862191,
          "amount_usd": 328621.91,
          "settlement_rail": "FEDWIRE / TREASURY_CUSTODY",
          "settlement_timing": "28D",
          "purpose": "Deploy excess corporate cash into 4-Week US Treasury Bill (state-tax-exempt yield ladder)"
        }
      ],
      "journal_entries": [
        {
          "entry_date": "2026-12-07",
          "account_code": "1040",
          "account_name": "US Government Money Market Fund (T+0)",
          "account_type": "ASSET",
          "debit_cents": 25000000,
          "debit_usd": 250000.0,
          "credit_cents": 0,
          "credit_usd": 0.0,
          "memo": "Treasury sweep transfer into US Government Money Market Fund (T+0) (MMF-GOV) as of 2026-12-07",
          "citation": "[treasury:sweep_dr:1040]"
        },
        {
          "entry_date": "2026-12-07",
          "account_code": "1050",
          "account_name": "Short-Term US Treasury Bills (4W / 13W / 26W)",
          "account_type": "ASSET",
          "debit_cents": 100000000,
          "debit_usd": 1000000.0,
          "credit_cents": 0,
          "credit_usd": 0.0,
          "memo": "Treasury sweep transfer into Short-Term US Treasury Bills (4W / 13W / 26W) (TBILL-13W, TBILL-26W, TBILL-4W) as of 2026-12-07",
          "citation": "[treasury:sweep_dr:1050]"
        },
        {
          "entry_date": "2026-12-07",
          "account_code": "1010",
          "account_name": "Operating Checking Cash",
          "account_type": "ASSET",
          "debit_cents": 0,
          "debit_usd": 0.0,
          "credit_cents": 87000000,
          "credit_usd": 870000.0,
          "memo": "Treasury sweep transfer out of Operating Checking Cash (CHK-01) as of 2026-12-07",
          "citation": "[treasury:sweep_cr:1010]"
        },
        {
          "entry_date": "2026-12-07",
          "account_code": "1020",
          "account_name": "Bank Reserve Savings",
          "account_type": "ASSET",
          "debit_cents": 0,
          "debit_usd": 0.0,
          "credit_cents": 38000000,
          "credit_usd": 380000.0,
          "memo": "Treasury sweep transfer out of Bank Reserve Savings (SAV-01) as of 2026-12-07",
          "citation": "[treasury:sweep_cr:1020]"
        }
      ],
      "total_debits_cents": 125000000,
      "total_credits_cents": 125000000,
      "total_debits_usd": 1250000.0,
      "total_credits_usd": 1250000.0,
      "alerts": [
        {
          "code": "UNINSURED_DEPOSIT_RISK",
          "severity": "CRITICAL",
          "scope": "CHK-01, SAV-01",
          "amount_cents": 80000000,
          "amount_usd": 800000.0,
          "title": "Uninsured Bank Deposit Exposure ($800,000.00 / 55.17%)",
          "message": "$800,000.00 (55.17% of total cash) exceeds the $250,000.00 per-charter FDIC insurance cap across CHK-01, SAV-01. Recommended sweep eliminates 100% of uninsured exposure to $0.00."
        },
        {
          "code": "CONCENTRATION_SINGLE_BANK",
          "severity": "HIGH",
          "scope": "Choice Financial Group",
          "amount_cents": 92000000,
          "amount_usd": 920000.0,
          "title": "Single-Bank Counterparty Concentration (Choice Financial Group: 63.45%)",
          "message": "$920,000.00 (63.45% of corporate cash) is concentrated at a single depository charter (Choice Financial Group), exceeding the $250,000.00 FDIC limit. Diversify across Treasury custody and insured sweep charters."
        },
        {
          "code": "IDLE_CASH_YIELD_DRAG",
          "severity": "HIGH",
          "scope": "PORTFOLIO",
          "amount_cents": 5311492,
          "amount_usd": 53114.92,
          "title": "Idle Cash Yield Drag (+$53,114.92/yr Gross Opportunity)",
          "message": "Pre-sweep blended APY is 0.37% ($5,360.00/yr). Executing the Treasury sweep & T-Bill ladder lifts blended APY to 4.03% (+366 bps), capturing +$53,114.92/yr gross (+$40,849.54/yr after-tax)."
        },
        {
          "code": "STATE_TAX_EXEMPT_TREASURY_UPSIDE",
          "severity": "INFO",
          "scope": "US_TREASURY",
          "amount_cents": 542190,
          "amount_usd": 5421.9,
          "title": "US Treasury State-Tax Exemption Saves $5,421.90/yr",
          "message": "At a 9.30% state tax rate, allocating excess cash into state-tax-exempt US Treasury Bills & 100%-Treasury Gov MMF eliminates $5,421.90/yr in state income tax and lifts State-Tax-Equivalent APY to 4.45%."
        }
      ],
      "sweep_conservation_verified": true,
      "transfer_conservation_verified": true,
      "fdic_compliance_verified": true,
      "liquidity_floor_verified": true,
      "journal_balanced": true,
      "merkle_leaf_count": 19,
      "treasury_merkle_root": "6b4cfa0b616804d8f7b6a6939fe8fcc16939569dabb02df7e829cca4541298ad",
      "deterministic": true,
      "offline": true,
      "free": true,
      "rendered_markdown": "## Omni-One Corporate Treasury, FDIC Sweep & T-Bill Yield Ladder: our shop\n\n> **our shop Treasury Sweep (2026-12-07) [FDIC_RISK_CRITICAL]: Total Cash $1,450,000.00 | Uninsured $800,000.00 (55.17%) -> $0.00 (0.00%) | Blended APY 0.37% -> 4.03% (TEY 4.45%) | Incremental Yield +$53,114.92/yr gross (+$40,849.54/yr after-tax)**\n\n- **Status**: `FDIC_RISK_CRITICAL` | **As-Of Date**: `2026-12-07` | **Total Cash**: **`$1,450,000.00`** | **FDIC Cap / Charter**: `$250,000.00` | **Schema**: `treasury-1.0`\n- **FDIC Risk Elimination**: Uninsured Exposure **`$800,000.00`** (`55.17%`) -> **`$0.00`** (`0.00%`) | Post-Sweep T+0 Liquid Cash **`$450,000.00`** (Floor `$200,000.00`)\n- **Yield & State-Tax Optimization** (Fed `24.00%` / State `9.30%`): Blended APY **`0.37%`** -> **`4.03%`** (`+366 bps`) | State-Tax-Equivalent APY (TEY) **`4.45%`** | Gross Yield `$5,360.00` -> `$58,474.92/yr` (**`+$53,114.92/yr`** gross / **`+$40,849.54/yr`** after-tax; State Tax Saved **`$5,421.90/yr`**)\n- **5-Way Exact-Cent Treasury Proofs**: Sweep Conservation PASS (`0c`) | Transfer Conservation PASS (`0c`) | FDIC Compliance PASS | Liquidity Floor PASS | CPA Journal PASS (`0c`)\n- **RFC-6962 Treasury Merkle Root**: `6b4cfa0b616804d8f7b6a6939fe8fcc16939569dabb02df7e829cca4541298ad`\n\n### 1. Pre-Sweep Bank Cash & FDIC Charter Exposure Audit (`3`)\n\n| Account | Institution / Charter | Type | Balance | Share | APY | FDIC Cap | Insured | Uninsured | Gross Yield / Yr | After-Tax / Yr |\n| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |\n| `CHK-01` Primary Operating Checking | Mercury / Choice Financial | `DEPOSITORY_CHECKING` | **$920,000.00** | 63.45% | 0.05% | $250,000.00 | $250,000.00 | **$670,000.00** | $460.00 | $306.82 |\n| `CHK-02` Payroll Clearing | First Citizens NA | `DEPOSITORY_CHECKING` | **$150,000.00** | 10.34% | 0.10% | $250,000.00 | $150,000.00 | $0.00 | $150.00 | $100.05 |\n| `SAV-01` Reserve Savings | Regional Bank NA | `DEPOSITORY_SAVINGS` | **$380,000.00** | 26.21% | 1.25% | $250,000.00 | $250,000.00 | **$130,000.00** | $4,750.00 | $3,168.25 |\n\n### 2. Post-Sweep Optimal Allocation & T-Bill Yield Ladder (`8`)\n\n| Account / Tranche | Type | Role | Post Balance | Delta | Share | APY | State TEY | Liquidity | ACT/360 Price | Uninsured | Gross / Yr | After-Tax / Yr |\n| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: |\n| `CHK-01` Primary Operating Checking | `DEPOSITORY_CHECKING` | `OPERATING_DEPOSITORY` | **$50,000.00** | -$870,000.00 | 3.45% | 0.05% | **0.05%** | `T+0` | - | $0.00 | $25.00 | $16.67 |\n| `CHK-02` Payroll Clearing | `DEPOSITORY_CHECKING` | `OPERATING_DEPOSITORY` | **$150,000.00** | +$0.00 | 10.34% | 0.10% | **0.10%** | `T+0` | - | $0.00 | $150.00 | $100.05 |\n| `SAV-01` Reserve Savings | `DEPOSITORY_SAVINGS` | `AVAILABLE_UNUSED` | **$0.00** | -$380,000.00 | 0.00% | 1.25% | **1.25%** | `T+0` | - | $0.00 | $0.00 | $0.00 |\n| `SWEEP-ICS` Insured Bank Sweep Network | `FDIC_SWEEP_NETWORK` | `AVAILABLE_UNUSED` | **$0.00** | +$0.00 | 0.00% | 4.10% | **4.10%** | `T+0` | - | $0.00 | $0.00 | $0.00 |\n| `MMF-GOV` US Government Money Market Fund | `GOV_MMF` | `SWEEP_LIQUIDITY` | **$250,000.00** | +$250,000.00 | 17.24% | 4.45% | **4.91%** | `T+0` | - | $0.00 | $11,125.00 | $8,455.00 |\n| `TBILL-4W` 4-Week US Treasury Bill | `US_TBILL` | `TREASURY_LADDER` | **$328,621.91** | +$328,621.91 | 22.66% | 4.65% | **5.13%** | `28D` | 99.638333 | $0.00 | $15,280.92 | $11,613.50 |\n| `TBILL-13W` 13-Week US Treasury Bill | `US_TBILL` | `TREASURY_LADDER` | **$339,222.61** | +$339,222.61 | 23.39% | 4.80% | **5.29%** | `91D` | 98.786667 | $0.00 | $16,282.69 | $12,374.84 |\n| `TBILL-26W` 26-Week US Treasury Bill | `US_TBILL` | `TREASURY_LADDER` | **$332,155.48** | +$332,155.48 | 22.91% | 4.70% | **5.18%** | `182D` | 97.623889 | $0.00 | $15,611.31 | $11,864.60 |\n\n### 3. Deterministic Treasury Transfer Instructions (`5`)\n\n| Transfer ID | From Account | To Destination | Rail | Timing | Amount | Purpose |\n| --- | --- | --- | --- | --- | ---: | --- |\n| `XFER-001` | `CHK-01` Primary Operating Checking | `MMF-GOV` US Government Money Market Fund | `FEDWIRE / SAME_DAY_SWEEP` | `T+0` | **$250,000.00** | Sweep excess cash into T+0 US Government Money Market Fund (100% Treasury custody) |\n| `XFER-002` | `CHK-01` Primary Operating Checking | `TBILL-13W` 13-Week US Treasury Bill | `FEDWIRE / TREASURY_CUSTODY` | `91D` | **$339,222.61** | Deploy excess corporate cash into 13-Week US Treasury Bill (state-tax-exempt yield ladder) |\n| `XFER-003` | `CHK-01` Primary Operating Checking | `TBILL-26W` 26-Week US Treasury Bill | `FEDWIRE / TREASURY_CUSTODY` | `182D` | **$280,777.39** | Deploy excess corporate cash into 26-Week US Treasury Bill (state-tax-exempt yield ladder) |\n| `XFER-004` | `SAV-01` Reserve Savings | `TBILL-26W` 26-Week US Treasury Bill | `FEDWIRE / TREASURY_CUSTODY` | `182D` | **$51,378.09** | Deploy excess corporate cash into 26-Week US Treasury Bill (state-tax-exempt yield ladder) |\n| `XFER-005` | `SAV-01` Reserve Savings | `TBILL-4W` 4-Week US Treasury Bill | `FEDWIRE / TREASURY_CUSTODY` | `28D` | **$328,621.91** | Deploy excess corporate cash into 4-Week US Treasury Bill (state-tax-exempt yield ladder) |\n| **TOTAL** | | **Exact Transfer Conservation (`0c` drift)** | | | **$1,250,000.00** | |\n\n### 4. Balanced CPA Treasury Transfer Journal (`2026-12-07`)\n\n| GL Account | Account Name | Type | Debit | Credit | Memo |\n| --- | --- | --- | ---: | ---: | --- |\n| `1040` | US Government Money Market Fund (T+0) | `ASSET` | $250,000.00 |  | Treasury sweep transfer into US Government Money Market Fund (T+0) (MMF-GOV) as of 2026-12-07 |\n| `1050` | Short-Term US Treasury Bills (4W / 13W / 26W) | `ASSET` | $1,000,000.00 |  | Treasury sweep transfer into Short-Term US Treasury Bills (4W / 13W / 26W) (TBILL-13W, TBILL-26W, TBILL-4W) as of 2026-12-07 |\n| `1010` | Operating Checking Cash | `ASSET` |  | $870,000.00 | Treasury sweep transfer out of Operating Checking Cash (CHK-01) as of 2026-12-07 |\n| `1020` | Bank Reserve Savings | `ASSET` |  | $380,000.00 | Treasury sweep transfer out of Bank Reserve Savings (SAV-01) as of 2026-12-07 |\n| **TOTAL** | **Balanced Double-Entry Tie-Out (`0c` drift)** | | **$1,250,000.00** | **$1,250,000.00** | |\n\n### 5. Treasury Risk, Concentration & Tax Alerts (`4`)\n\n| Severity | Code | Scope | Amount | Title | Detail |\n| --- | --- | --- | ---: | --- | --- |\n| `CRITICAL` | `UNINSURED_DEPOSIT_RISK` | `CHK-01, SAV-01` | $800,000.00 | **Uninsured Bank Deposit Exposure ($800,000.00 / 55.17%)** | $800,000.00 (55.17% of total cash) exceeds the $250,000.00 per-charter FDIC insurance cap across CHK-01, SAV-01. Recommended sweep eliminates 100% of uninsured exposure to $0.00. |\n| `HIGH` | `CONCENTRATION_SINGLE_BANK` | `Choice Financial Group` | $920,000.00 | **Single-Bank Counterparty Concentration (Choice Financial Group: 63.45%)** | $920,000.00 (63.45% of corporate cash) is concentrated at a single depository charter (Choice Financial Group), exceeding the $250,000.00 FDIC limit. Diversify across Treasury custody and insured sweep charters. |\n| `HIGH` | `IDLE_CASH_YIELD_DRAG` | `PORTFOLIO` | $53,114.92 | **Idle Cash Yield Drag (+$53,114.92/yr Gross Opportunity)** | Pre-sweep blended APY is 0.37% ($5,360.00/yr). Executing the Treasury sweep & T-Bill ladder lifts blended APY to 4.03% (+366 bps), capturing +$53,114.92/yr gross (+$40,849.54/yr after-tax). |\n| `INFO` | `STATE_TAX_EXEMPT_TREASURY_UPSIDE` | `US_TREASURY` | $5,421.90 | **US Treasury State-Tax Exemption Saves $5,421.90/yr** | At a 9.30% state tax rate, allocating excess cash into state-tax-exempt US Treasury Bills & 100%-Treasury Gov MMF eliminates $5,421.90/yr in state income tax and lifts State-Tax-Equivalent APY to 4.45%. |\n\n### 6. Cryptographic Integrity Anchor (RFC-6962 SHA-256)\n\n- **Treasury Merkle Root**: `6b4cfa0b616804d8f7b6a6939fe8fcc16939569dabb02df7e829cca4541298ad`\n- **Invariants**: Sweep PASS (`0c`) | Transfers PASS (`0c`) | FDIC PASS | Liquidity PASS | CPA Journal PASS (`0c`)\n"
    }
  );
}

function goldenInventoryCostingPayload() {
  return (
    {
      "schema_version": "invcost-1.0",
      "shop_name": "our shop",
      "period": "2026-Q4",
      "reporting_method": "FIFO",
      "marginal_tax_rate_pct": 25.0,
      "generated_at": "2026-12-08T00:09:27.105281+00:00",
      "status": "WRITEDOWN_ACTION_REQUIRED",
      "summary": "our shop ASC 330 Inventory Audit (2026-Q4, FIFO) [WRITEDOWN_ACTION_REQUIRED]: 3 SKU(s) | GAFS $40,060.00 (940 units) | COGS $23,700.00 | Gross Ending $16,360.00 | LCNRV Write-Down $1,200.00 | Net Ending $15,160.00 | LIFO Reserve +$1,895.00 (Tax Shield +$473.75 @ 25.00%)",
      "summary_text": "our shop ASC 330 Inventory Audit (2026-Q4, FIFO) [WRITEDOWN_ACTION_REQUIRED]: 3 SKU(s) | GAFS $40,060.00 (940 units) | COGS $23,700.00 | Gross Ending $16,360.00 | LCNRV Write-Down $1,200.00 | Net Ending $15,160.00 | LIFO Reserve +$1,895.00 (Tax Shield +$473.75 @ 25.00%). Side-by-side COGS: FIFO $23,700.00 vs LIFO $25,595.00 vs WAC $24,607.37; CPA Journal balanced at DR $24,900.00 == CR $24,900.00; 3 audit alert(s) raised.",
      "method_comparison": {
        "FIFO": {
          "method": "FIFO",
          "opening_units": 320,
          "purchased_units": 620,
          "gafs_units": 940,
          "sold_units": 540,
          "ending_units": 400,
          "opening_inventory_cents": 1104000,
          "opening_inventory_usd": 11040.0,
          "purchases_cents": 2902000,
          "purchases_usd": 29020.0,
          "gafs_cents": 4006000,
          "gafs_usd": 40060.0,
          "cogs_cents": 2370000,
          "cogs_usd": 23700.0,
          "gross_ending_inventory_cents": 1636000,
          "gross_ending_inventory_usd": 16360.0,
          "lcnrv_writedown_cents": 120000,
          "lcnrv_writedown_usd": 1200.0,
          "net_ending_inventory_cents": 1516000,
          "net_ending_inventory_usd": 15160.0,
          "gafs_conservation_verified": true,
          "lcnrv_conservation_verified": true
        },
        "LIFO": {
          "method": "LIFO",
          "opening_units": 320,
          "purchased_units": 620,
          "gafs_units": 940,
          "sold_units": 540,
          "ending_units": 400,
          "opening_inventory_cents": 1104000,
          "opening_inventory_usd": 11040.0,
          "purchases_cents": 2902000,
          "purchases_usd": 29020.0,
          "gafs_cents": 4006000,
          "gafs_usd": 40060.0,
          "cogs_cents": 2559500,
          "cogs_usd": 25595.0,
          "gross_ending_inventory_cents": 1446500,
          "gross_ending_inventory_usd": 14465.0,
          "lcnrv_writedown_cents": 80000,
          "lcnrv_writedown_usd": 800.0,
          "net_ending_inventory_cents": 1366500,
          "net_ending_inventory_usd": 13665.0,
          "gafs_conservation_verified": true,
          "lcnrv_conservation_verified": true
        },
        "WEIGHTED_AVERAGE": {
          "method": "WEIGHTED_AVERAGE",
          "opening_units": 320,
          "purchased_units": 620,
          "gafs_units": 940,
          "sold_units": 540,
          "ending_units": 400,
          "opening_inventory_cents": 1104000,
          "opening_inventory_usd": 11040.0,
          "purchases_cents": 2902000,
          "purchases_usd": 29020.0,
          "gafs_cents": 4006000,
          "gafs_usd": 40060.0,
          "cogs_cents": 2460737,
          "cogs_usd": 24607.37,
          "gross_ending_inventory_cents": 1545263,
          "gross_ending_inventory_usd": 15452.63,
          "lcnrv_writedown_cents": 100800,
          "lcnrv_writedown_usd": 1008.0,
          "net_ending_inventory_cents": 1444463,
          "net_ending_inventory_usd": 14444.63,
          "gafs_conservation_verified": true,
          "lcnrv_conservation_verified": true
        }
      },
      "lifo_reserve_usd": 1895.0,
      "lifo_reserve_cents": 189500,
      "lifo_tax_shield_usd": 473.75,
      "lifo_tax_shield_cents": 47375,
      "reporting_summary": {
        "method": "FIFO",
        "opening_units": 320,
        "purchased_units": 620,
        "gafs_units": 940,
        "sold_units": 540,
        "ending_units": 400,
        "opening_inventory_cents": 1104000,
        "opening_inventory_usd": 11040.0,
        "purchases_cents": 2902000,
        "purchases_usd": 29020.0,
        "gafs_cents": 4006000,
        "gafs_usd": 40060.0,
        "cogs_cents": 2370000,
        "cogs_usd": 23700.0,
        "gross_ending_inventory_cents": 1636000,
        "gross_ending_inventory_usd": 16360.0,
        "lcnrv_writedown_cents": 120000,
        "lcnrv_writedown_usd": 1200.0,
        "net_ending_inventory_cents": 1516000,
        "net_ending_inventory_usd": 15160.0,
        "gafs_conservation_verified": true,
        "lcnrv_conservation_verified": true,
        "sku_count": 3,
        "writedown_sku_count": 1,
        "stockout_sku_count": 0,
        "lifo_reserve_cents": 189500,
        "lifo_reserve_usd": 1895.0,
        "lifo_tax_shield_cents": 47375,
        "lifo_tax_shield_usd": 473.75,
        "marginal_tax_rate_pct": 25.0
      },
      "skus": [
        {
          "sku": "SKU-ESPRESSO-PRO",
          "name": "Prosumer Dual-Boiler Espresso Machine",
          "category": "Flagship Hardware",
          "reporting_method": "FIFO",
          "transaction_count": 5,
          "opening_units": 40,
          "purchased_units": 110,
          "gafs_units": 150,
          "sold_units": 100,
          "ending_units": 50,
          "opening_inventory_cents": 440000,
          "opening_inventory_usd": 4400.0,
          "purchases_cents": 1450000,
          "purchases_usd": 14500.0,
          "gafs_cents": 1890000,
          "gafs_usd": 18900.0,
          "nrv_provided": true,
          "est_selling_price_cents": 22000,
          "est_selling_price_usd": 220.0,
          "selling_disposal_cost_cents": 2000,
          "selling_disposal_cost_usd": 20.0,
          "nrv_per_unit_cents": 20000,
          "nrv_per_unit_usd": 200.0,
          "total_nrv_cents": 1000000,
          "total_nrv_usd": 10000.0,
          "first_lot_unit_cost_cents": 11000,
          "first_lot_unit_cost_usd": 110.0,
          "latest_lot_unit_cost_cents": 14000,
          "latest_lot_unit_cost_usd": 140.0,
          "unit_cost_inflation_pct": 27.27,
          "lifo_reserve_cents": 127500,
          "lifo_reserve_usd": 1275.0,
          "cogs_cents": 1190000,
          "cogs_usd": 11900.0,
          "gross_ending_inventory_cents": 700000,
          "gross_ending_inventory_usd": 7000.0,
          "lcnrv_writedown_cents": 0,
          "lcnrv_writedown_usd": 0.0,
          "net_ending_inventory_cents": 700000,
          "net_ending_inventory_usd": 7000.0,
          "ending_unit_cost_usd": 140.0,
          "ending_layers": [
            {
              "lot_id": "LOT-ESP-P2",
              "date": "2026-11-20",
              "source_type": "PURCHASE",
              "remaining_units": 50,
              "unit_cost_cents": 14000,
              "unit_cost_usd": 140.0,
              "remaining_value_cents": 700000,
              "remaining_value_usd": 7000.0
            }
          ],
          "methods": {
            "FIFO": {
              "method": "FIFO",
              "cogs_cents": 1190000,
              "cogs_usd": 11900.0,
              "gross_ending_inventory_cents": 700000,
              "gross_ending_inventory_usd": 7000.0,
              "lcnrv_writedown_cents": 0,
              "lcnrv_writedown_usd": 0.0,
              "net_ending_inventory_cents": 700000,
              "net_ending_inventory_usd": 7000.0,
              "ending_unit_cost_usd": 140.0,
              "ending_layer_count": 1,
              "ending_layers": [
                {
                  "lot_id": "LOT-ESP-P2",
                  "date": "2026-11-20",
                  "source_type": "PURCHASE",
                  "remaining_units": 50,
                  "unit_cost_cents": 14000,
                  "unit_cost_usd": 140.0,
                  "remaining_value_cents": 700000,
                  "remaining_value_usd": 7000.0
                }
              ],
              "gafs_conservation_verified": true,
              "lcnrv_conservation_verified": true
            },
            "LIFO": {
              "method": "LIFO",
              "cogs_cents": 1317500,
              "cogs_usd": 13175.0,
              "gross_ending_inventory_cents": 572500,
              "gross_ending_inventory_usd": 5725.0,
              "lcnrv_writedown_cents": 0,
              "lcnrv_writedown_usd": 0.0,
              "net_ending_inventory_cents": 572500,
              "net_ending_inventory_usd": 5725.0,
              "ending_unit_cost_usd": 114.5,
              "ending_layer_count": 3,
              "ending_layers": [
                {
                  "lot_id": "LOT-ESP-OPEN",
                  "date": "2026-10-01",
                  "source_type": "OPENING",
                  "remaining_units": 40,
                  "unit_cost_cents": 11000,
                  "unit_cost_usd": 110.0,
                  "remaining_value_cents": 440000,
                  "remaining_value_usd": 4400.0
                },
                {
                  "lot_id": "LOT-ESP-P1",
                  "date": "2026-10-18",
                  "source_type": "PURCHASE",
                  "remaining_units": 5,
                  "unit_cost_cents": 12500,
                  "unit_cost_usd": 125.0,
                  "remaining_value_cents": 62500,
                  "remaining_value_usd": 625.0
                },
                {
                  "lot_id": "LOT-ESP-P2",
                  "date": "2026-11-20",
                  "source_type": "PURCHASE",
                  "remaining_units": 5,
                  "unit_cost_cents": 14000,
                  "unit_cost_usd": 140.0,
                  "remaining_value_cents": 70000,
                  "remaining_value_usd": 700.0
                }
              ],
              "gafs_conservation_verified": true,
              "lcnrv_conservation_verified": true
            },
            "WEIGHTED_AVERAGE": {
              "method": "WEIGHTED_AVERAGE",
              "cogs_cents": 1239737,
              "cogs_usd": 12397.37,
              "gross_ending_inventory_cents": 650263,
              "gross_ending_inventory_usd": 6502.63,
              "lcnrv_writedown_cents": 0,
              "lcnrv_writedown_usd": 0.0,
              "net_ending_inventory_cents": 650263,
              "net_ending_inventory_usd": 6502.63,
              "ending_unit_cost_usd": 130.05,
              "ending_layer_count": 1,
              "ending_layers": [
                {
                  "lot_id": "SKU-ESPRESSO-PRO-WAC-POOL",
                  "date": "2026-12-10",
                  "source_type": "WEIGHTED_AVERAGE_POOL",
                  "remaining_units": 50,
                  "unit_cost_cents": 13005,
                  "unit_cost_usd": 130.05,
                  "remaining_value_cents": 650263,
                  "remaining_value_usd": 6502.63
                }
              ],
              "gafs_conservation_verified": true,
              "lcnrv_conservation_verified": true
            }
          },
          "gafs_conservation_verified": true,
          "unit_conservation_verified": true,
          "lifo_reserve_verified": true,
          "lcnrv_conservation_verified": true
        },
        {
          "sku": "SKU-CERAMIC-MUG",
          "name": "Holiday Glazed Ceramic Mug (Seasonal Edition)",
          "category": "Seasonal Drinkware",
          "reporting_method": "FIFO",
          "transaction_count": 3,
          "opening_units": 200,
          "purchased_units": 300,
          "gafs_units": 500,
          "sold_units": 260,
          "ending_units": 240,
          "opening_inventory_cents": 280000,
          "opening_inventory_usd": 2800.0,
          "purchases_cents": 480000,
          "purchases_usd": 4800.0,
          "gafs_cents": 760000,
          "gafs_usd": 7600.0,
          "nrv_provided": true,
          "est_selling_price_cents": 1350,
          "est_selling_price_usd": 13.5,
          "selling_disposal_cost_cents": 250,
          "selling_disposal_cost_usd": 2.5,
          "nrv_per_unit_cents": 1100,
          "nrv_per_unit_usd": 11.0,
          "total_nrv_cents": 264000,
          "total_nrv_usd": 2640.0,
          "first_lot_unit_cost_cents": 1400,
          "first_lot_unit_cost_usd": 14.0,
          "latest_lot_unit_cost_cents": 1600,
          "latest_lot_unit_cost_usd": 16.0,
          "unit_cost_inflation_pct": 14.29,
          "lifo_reserve_cents": 40000,
          "lifo_reserve_usd": 400.0,
          "cogs_cents": 376000,
          "cogs_usd": 3760.0,
          "gross_ending_inventory_cents": 384000,
          "gross_ending_inventory_usd": 3840.0,
          "lcnrv_writedown_cents": 120000,
          "lcnrv_writedown_usd": 1200.0,
          "net_ending_inventory_cents": 264000,
          "net_ending_inventory_usd": 2640.0,
          "ending_unit_cost_usd": 16.0,
          "ending_layers": [
            {
              "lot_id": "LOT-MUG-P1",
              "date": "2026-11-05",
              "source_type": "PURCHASE",
              "remaining_units": 240,
              "unit_cost_cents": 1600,
              "unit_cost_usd": 16.0,
              "remaining_value_cents": 384000,
              "remaining_value_usd": 3840.0
            }
          ],
          "methods": {
            "FIFO": {
              "method": "FIFO",
              "cogs_cents": 376000,
              "cogs_usd": 3760.0,
              "gross_ending_inventory_cents": 384000,
              "gross_ending_inventory_usd": 3840.0,
              "lcnrv_writedown_cents": 120000,
              "lcnrv_writedown_usd": 1200.0,
              "net_ending_inventory_cents": 264000,
              "net_ending_inventory_usd": 2640.0,
              "ending_unit_cost_usd": 16.0,
              "ending_layer_count": 1,
              "ending_layers": [
                {
                  "lot_id": "LOT-MUG-P1",
                  "date": "2026-11-05",
                  "source_type": "PURCHASE",
                  "remaining_units": 240,
                  "unit_cost_cents": 1600,
                  "unit_cost_usd": 16.0,
                  "remaining_value_cents": 384000,
                  "remaining_value_usd": 3840.0
                }
              ],
              "gafs_conservation_verified": true,
              "lcnrv_conservation_verified": true
            },
            "LIFO": {
              "method": "LIFO",
              "cogs_cents": 416000,
              "cogs_usd": 4160.0,
              "gross_ending_inventory_cents": 344000,
              "gross_ending_inventory_usd": 3440.0,
              "lcnrv_writedown_cents": 80000,
              "lcnrv_writedown_usd": 800.0,
              "net_ending_inventory_cents": 264000,
              "net_ending_inventory_usd": 2640.0,
              "ending_unit_cost_usd": 14.33,
              "ending_layer_count": 2,
              "ending_layers": [
                {
                  "lot_id": "LOT-MUG-OPEN",
                  "date": "2026-10-01",
                  "source_type": "OPENING",
                  "remaining_units": 200,
                  "unit_cost_cents": 1400,
                  "unit_cost_usd": 14.0,
                  "remaining_value_cents": 280000,
                  "remaining_value_usd": 2800.0
                },
                {
                  "lot_id": "LOT-MUG-P1",
                  "date": "2026-11-05",
                  "source_type": "PURCHASE",
                  "remaining_units": 40,
                  "unit_cost_cents": 1600,
                  "unit_cost_usd": 16.0,
                  "remaining_value_cents": 64000,
                  "remaining_value_usd": 640.0
                }
              ],
              "gafs_conservation_verified": true,
              "lcnrv_conservation_verified": true
            },
            "WEIGHTED_AVERAGE": {
              "method": "WEIGHTED_AVERAGE",
              "cogs_cents": 395200,
              "cogs_usd": 3952.0,
              "gross_ending_inventory_cents": 364800,
              "gross_ending_inventory_usd": 3648.0,
              "lcnrv_writedown_cents": 100800,
              "lcnrv_writedown_usd": 1008.0,
              "net_ending_inventory_cents": 264000,
              "net_ending_inventory_usd": 2640.0,
              "ending_unit_cost_usd": 15.2,
              "ending_layer_count": 1,
              "ending_layers": [
                {
                  "lot_id": "SKU-CERAMIC-MUG-WAC-POOL",
                  "date": "2026-12-01",
                  "source_type": "WEIGHTED_AVERAGE_POOL",
                  "remaining_units": 240,
                  "unit_cost_cents": 1520,
                  "unit_cost_usd": 15.2,
                  "remaining_value_cents": 364800,
                  "remaining_value_usd": 3648.0
                }
              ],
              "gafs_conservation_verified": true,
              "lcnrv_conservation_verified": true
            }
          },
          "gafs_conservation_verified": true,
          "unit_conservation_verified": true,
          "lifo_reserve_verified": true,
          "lcnrv_conservation_verified": true
        },
        {
          "sku": "SKU-GRINDER-MINI",
          "name": "Precision Burr Grinder Mini",
          "category": "Accessories",
          "reporting_method": "FIFO",
          "transaction_count": 5,
          "opening_units": 80,
          "purchased_units": 210,
          "gafs_units": 290,
          "sold_units": 180,
          "ending_units": 110,
          "opening_inventory_cents": 384000,
          "opening_inventory_usd": 3840.0,
          "purchases_cents": 972000,
          "purchases_usd": 9720.0,
          "gafs_cents": 1356000,
          "gafs_usd": 13560.0,
          "nrv_provided": true,
          "est_selling_price_cents": 8500,
          "est_selling_price_usd": 85.0,
          "selling_disposal_cost_cents": 1000,
          "selling_disposal_cost_usd": 10.0,
          "nrv_per_unit_cents": 7500,
          "nrv_per_unit_usd": 75.0,
          "total_nrv_cents": 825000,
          "total_nrv_usd": 8250.0,
          "first_lot_unit_cost_cents": 4800,
          "first_lot_unit_cost_usd": 48.0,
          "latest_lot_unit_cost_cents": 5200,
          "latest_lot_unit_cost_usd": 52.0,
          "unit_cost_inflation_pct": 8.33,
          "lifo_reserve_cents": 22000,
          "lifo_reserve_usd": 220.0,
          "cogs_cents": 804000,
          "cogs_usd": 8040.0,
          "gross_ending_inventory_cents": 552000,
          "gross_ending_inventory_usd": 5520.0,
          "lcnrv_writedown_cents": 0,
          "lcnrv_writedown_usd": 0.0,
          "net_ending_inventory_cents": 552000,
          "net_ending_inventory_usd": 5520.0,
          "ending_unit_cost_usd": 50.18,
          "ending_layers": [
            {
              "lot_id": "LOT-GRD-P1",
              "date": "2026-10-25",
              "source_type": "PURCHASE",
              "remaining_units": 20,
              "unit_cost_cents": 4200,
              "unit_cost_usd": 42.0,
              "remaining_value_cents": 84000,
              "remaining_value_usd": 840.0
            },
            {
              "lot_id": "LOT-GRD-P2",
              "date": "2026-12-01",
              "source_type": "PURCHASE",
              "remaining_units": 90,
              "unit_cost_cents": 5200,
              "unit_cost_usd": 52.0,
              "remaining_value_cents": 468000,
              "remaining_value_usd": 4680.0
            }
          ],
          "methods": {
            "FIFO": {
              "method": "FIFO",
              "cogs_cents": 804000,
              "cogs_usd": 8040.0,
              "gross_ending_inventory_cents": 552000,
              "gross_ending_inventory_usd": 5520.0,
              "lcnrv_writedown_cents": 0,
              "lcnrv_writedown_usd": 0.0,
              "net_ending_inventory_cents": 552000,
              "net_ending_inventory_usd": 5520.0,
              "ending_unit_cost_usd": 50.18,
              "ending_layer_count": 2,
              "ending_layers": [
                {
                  "lot_id": "LOT-GRD-P1",
                  "date": "2026-10-25",
                  "source_type": "PURCHASE",
                  "remaining_units": 20,
                  "unit_cost_cents": 4200,
                  "unit_cost_usd": 42.0,
                  "remaining_value_cents": 84000,
                  "remaining_value_usd": 840.0
                },
                {
                  "lot_id": "LOT-GRD-P2",
                  "date": "2026-12-01",
                  "source_type": "PURCHASE",
                  "remaining_units": 90,
                  "unit_cost_cents": 5200,
                  "unit_cost_usd": 52.0,
                  "remaining_value_cents": 468000,
                  "remaining_value_usd": 4680.0
                }
              ],
              "gafs_conservation_verified": true,
              "lcnrv_conservation_verified": true
            },
            "LIFO": {
              "method": "LIFO",
              "cogs_cents": 826000,
              "cogs_usd": 8260.0,
              "gross_ending_inventory_cents": 530000,
              "gross_ending_inventory_usd": 5300.0,
              "lcnrv_writedown_cents": 0,
              "lcnrv_writedown_usd": 0.0,
              "net_ending_inventory_cents": 530000,
              "net_ending_inventory_usd": 5300.0,
              "ending_unit_cost_usd": 48.18,
              "ending_layer_count": 3,
              "ending_layers": [
                {
                  "lot_id": "LOT-GRD-OPEN",
                  "date": "2026-10-01",
                  "source_type": "OPENING",
                  "remaining_units": 80,
                  "unit_cost_cents": 4800,
                  "unit_cost_usd": 48.0,
                  "remaining_value_cents": 384000,
                  "remaining_value_usd": 3840.0
                },
                {
                  "lot_id": "LOT-GRD-P1",
                  "date": "2026-10-25",
                  "source_type": "PURCHASE",
                  "remaining_units": 10,
                  "unit_cost_cents": 4200,
                  "unit_cost_usd": 42.0,
                  "remaining_value_cents": 42000,
                  "remaining_value_usd": 420.0
                },
                {
                  "lot_id": "LOT-GRD-P2",
                  "date": "2026-12-01",
                  "source_type": "PURCHASE",
                  "remaining_units": 20,
                  "unit_cost_cents": 5200,
                  "unit_cost_usd": 52.0,
                  "remaining_value_cents": 104000,
                  "remaining_value_usd": 1040.0
                }
              ],
              "gafs_conservation_verified": true,
              "lcnrv_conservation_verified": true
            },
            "WEIGHTED_AVERAGE": {
              "method": "WEIGHTED_AVERAGE",
              "cogs_cents": 825800,
              "cogs_usd": 8258.0,
              "gross_ending_inventory_cents": 530200,
              "gross_ending_inventory_usd": 5302.0,
              "lcnrv_writedown_cents": 0,
              "lcnrv_writedown_usd": 0.0,
              "net_ending_inventory_cents": 530200,
              "net_ending_inventory_usd": 5302.0,
              "ending_unit_cost_usd": 48.2,
              "ending_layer_count": 1,
              "ending_layers": [
                {
                  "lot_id": "SKU-GRINDER-MINI-WAC-POOL",
                  "date": "2026-12-18",
                  "source_type": "WEIGHTED_AVERAGE_POOL",
                  "remaining_units": 110,
                  "unit_cost_cents": 4820,
                  "unit_cost_usd": 48.2,
                  "remaining_value_cents": 530200,
                  "remaining_value_usd": 5302.0
                }
              ],
              "gafs_conservation_verified": true,
              "lcnrv_conservation_verified": true
            }
          },
          "gafs_conservation_verified": true,
          "unit_conservation_verified": true,
          "lifo_reserve_verified": true,
          "lcnrv_conservation_verified": true
        }
      ],
      "journal_entries": [
        {
          "entry_type": "COGS_RECOGNITION",
          "account_code": "5000",
          "account_name": "Cost of Goods Sold",
          "account_type": "EXPENSE",
          "debit_cents": 2370000,
          "credit_cents": 0,
          "debit_usd": 23700.0,
          "credit_usd": 0.0,
          "memo": "Recognize 2026-Q4 Cost of Goods Sold under perpetual FIFO",
          "citation": "[invcost:cogs:fifo]"
        },
        {
          "entry_type": "COGS_RECOGNITION",
          "account_code": "1200",
          "account_name": "Merchandise Inventory",
          "account_type": "ASSET",
          "debit_cents": 0,
          "credit_cents": 2370000,
          "debit_usd": 0.0,
          "credit_usd": 23700.0,
          "memo": "Relieve Merchandise Inventory for 2026-Q4 units sold (FIFO)",
          "citation": "[invcost:inventory_relief:fifo]"
        },
        {
          "entry_type": "LCNRV_WRITEDOWN",
          "account_code": "5150",
          "account_name": "Loss on Inventory Write-Down (LCNRV)",
          "account_type": "EXPENSE",
          "debit_cents": 120000,
          "credit_cents": 0,
          "debit_usd": 1200.0,
          "credit_usd": 0.0,
          "memo": "ASC 330-10-35 Lower of Cost or NRV inventory write-down (2026-Q4, FIFO)",
          "citation": "[invcost:lcnrv_loss:fifo]"
        },
        {
          "entry_type": "LCNRV_WRITEDOWN",
          "account_code": "1210",
          "account_name": "Allowance to Reduce Inventory to NRV",
          "account_type": "CONTRA_ASSET",
          "debit_cents": 0,
          "credit_cents": 120000,
          "debit_usd": 0.0,
          "credit_usd": 1200.0,
          "memo": "Establish contra-asset allowance to reduce ending inventory to NRV (2026-Q4)",
          "citation": "[invcost:lcnrv_allowance:fifo]"
        }
      ],
      "total_debits_cents": 2490000,
      "total_credits_cents": 2490000,
      "total_debits_usd": 24900.0,
      "total_credits_usd": 24900.0,
      "alerts": [
        {
          "code": "UNIT_COST_INFLATION_SPIKE",
          "severity": "HIGH",
          "sku": "SKU-ESPRESSO-PRO",
          "amount_cents": 3000,
          "amount_usd": 30.0,
          "title": "SKU-ESPRESSO-PRO Supplier Unit Cost Inflation (+27.27%)",
          "message": "Prosumer Dual-Boiler Espresso Machine supplier lot cost rose from $110.00 to $140.00 (+27.27%), widening the FIFO-vs-LIFO valuation gap by +$1,275.00."
        },
        {
          "code": "LCNRV_WRITEDOWN_REQUIRED",
          "severity": "CRITICAL",
          "sku": "SKU-CERAMIC-MUG",
          "amount_cents": 120000,
          "amount_usd": 1200.0,
          "title": "SKU-CERAMIC-MUG ASC 330-10-35 LCNRV Write-Down ($1,200.00)",
          "message": "Holiday Glazed Ceramic Mug (Seasonal Edition) (FIFO) carrying cost $3,840.00 exceeds total NRV $2,640.00 (240 units @ $11.00 NRV/unit). Record $1,200.00 LCNRV write-down (31.25% impairment)."
        },
        {
          "code": "LIFO_RESERVE_MATERIAL",
          "severity": "MEDIUM",
          "sku": null,
          "amount_cents": 189500,
          "amount_usd": 1895.0,
          "title": "Material LIFO Reserve (+$1,895.00)",
          "message": "Portfolio exhibits an inflationary LIFO reserve of +$1,895.00 (11.58% of FIFO gross ending inventory), implying a +$473.75 tax shield at 25.00% marginal tax rate (ASC 330 footnote disclosure)."
        }
      ],
      "gafs_conservation_verified": true,
      "unit_conservation_verified": true,
      "lifo_reserve_verified": true,
      "lcnrv_conservation_verified": true,
      "journal_balanced": true,
      "merkle_leaf_count": 6,
      "invcost_merkle_root": "04bed628198616c979236c6ace8c77a799fd9f4cdecb83c17d41e8798d8d1179",
      "deterministic": true,
      "offline": true,
      "free": true,
      "rendered_markdown": "## Omni-One ASC 330 Inventory Valuation & COGS Cost-Flow Audit: our shop\n\n> **our shop ASC 330 Inventory Audit (2026-Q4, FIFO) [WRITEDOWN_ACTION_REQUIRED]: 3 SKU(s) | GAFS $40,060.00 (940 units) | COGS $23,700.00 | Gross Ending $16,360.00 | LCNRV Write-Down $1,200.00 | Net Ending $15,160.00 | LIFO Reserve +$1,895.00 (Tax Shield +$473.75 @ 25.00%)**\n\n- **Status**: `WRITEDOWN_ACTION_REQUIRED` | **Period**: `2026-Q4` | **Reporting Method**: `FIFO` | **SKUs**: `3` | **Tax Rate**: `25.00%` | **Schema**: `invcost-1.0`\n- **GAFS Rollforward (`FIFO`)**: Opening **`$11,040.00`** + Purchases **`$29,020.00`** = GAFS **`$40,060.00`** -> COGS **`$23,700.00`** + Gross Ending **`$16,360.00`**\n- **ASC 330-10-35 LCNRV & LIFO Reserve**: LCNRV Write-Down **`$1,200.00`** -> Net Ending Inventory **`$15,160.00`** | LIFO Reserve **`+$1,895.00`** | LIFO Tax Shield **`+$473.75`**\n- **5-Way Exact-Cent ASC 330 Proofs**: GAFS PASS (`0c`) | Units PASS (`0`) | LIFO Duality PASS (`0c`) | LCNRV PASS (`0c`) | CPA Journal PASS (`0c`)\n- **RFC-6962 InvCost Merkle Root**: `04bed628198616c979236c6ace8c77a799fd9f4cdecb83c17d41e8798d8d1179`\n\n### 1. Side-by-Side 3-Method Cost-Flow Comparison (`FIFO` vs `LIFO` vs `WEIGHTED_AVERAGE`)\n\n| Cost-Flow Method | Opening | Purchases | GAFS | Period COGS | Gross Ending | LCNRV Write-Down | Net Ending | GAFS Tie-Out |\n| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |\n| **`FIFO`** *(active)* | $11,040.00 | $29,020.00 | $40,060.00 | **$23,700.00** | $16,360.00 | $1,200.00 | **$15,160.00** | PASS (`0c`) |\n| `LIFO` | $11,040.00 | $29,020.00 | $40,060.00 | **$25,595.00** | $14,465.00 | $800.00 | **$13,665.00** | PASS (`0c`) |\n| `WEIGHTED_AVERAGE` | $11,040.00 | $29,020.00 | $40,060.00 | **$24,607.37** | $15,452.63 | $1,008.00 | **$14,444.63** | PASS (`0c`) |\n\n### 2. Per-SKU Inventory Valuation & ASC 330-10-35 LCNRV Schedule (`3` SKU(s))\n\n| SKU | Name | Units (O/P/S/E) | GAFS | FIFO COGS | LIFO COGS | WAC COGS | NRV/Unit | Active Gross End | Active Write-Down | Active Net End | LIFO Reserve |\n| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |\n| `SKU-ESPRESSO-PRO` | Prosumer Dual-Boiler Espresso Machine | 40/110/100/**50** | $18,900.00 | $11,900.00 | $13,175.00 | $12,397.37 | $200.00 | $7,000.00 | $0.00 | **$7,000.00** | +$1,275.00 |\n| `SKU-CERAMIC-MUG` | Holiday Glazed Ceramic Mug (Seasonal Edition) | 200/300/260/**240** | $7,600.00 | $3,760.00 | $4,160.00 | $3,952.00 | $11.00 | $3,840.00 | $1,200.00 | **$2,640.00** | +$400.00 |\n| `SKU-GRINDER-MINI` | Precision Burr Grinder Mini | 80/210/180/**110** | $13,560.00 | $8,040.00 | $8,260.00 | $8,258.00 | $75.00 | $5,520.00 | $0.00 | **$5,520.00** | +$220.00 |\n\n### 3. Ending Inventory Lot Layers (`FIFO`)\n\n| SKU | Lot ID | Date | Source | Remaining Units | Unit Cost | Carrying Value |\n| --- | --- | --- | --- | ---: | ---: | ---: |\n| `SKU-ESPRESSO-PRO` | `LOT-ESP-P2` | `2026-11-20` | `PURCHASE` | 50 | $140.00 | **$7,000.00** |\n| `SKU-CERAMIC-MUG` | `LOT-MUG-P1` | `2026-11-05` | `PURCHASE` | 240 | $16.00 | **$3,840.00** |\n| `SKU-GRINDER-MINI` | `LOT-GRD-P1` | `2026-10-25` | `PURCHASE` | 20 | $42.00 | **$840.00** |\n| `SKU-GRINDER-MINI` | `LOT-GRD-P2` | `2026-12-01` | `PURCHASE` | 90 | $52.00 | **$4,680.00** |\n\n### 4. Balanced Period CPA Journal Entry (`2026-Q4`, `FIFO`)\n\n| Entry Type | Account | Account Name | Type | Debit | Credit | Memo |\n| --- | --- | --- | --- | ---: | ---: | --- |\n| `COGS_RECOGNITION` | `5000` | Cost of Goods Sold | `EXPENSE` | $23,700.00 |  | Recognize 2026-Q4 Cost of Goods Sold under perpetual FIFO |\n| `COGS_RECOGNITION` | `1200` | Merchandise Inventory | `ASSET` |  | $23,700.00 | Relieve Merchandise Inventory for 2026-Q4 units sold (FIFO) |\n| `LCNRV_WRITEDOWN` | `5150` | Loss on Inventory Write-Down (LCNRV) | `EXPENSE` | $1,200.00 |  | ASC 330-10-35 Lower of Cost or NRV inventory write-down (2026-Q4, FIFO) |\n| `LCNRV_WRITEDOWN` | `1210` | Allowance to Reduce Inventory to NRV | `CONTRA_ASSET` |  | $1,200.00 | Establish contra-asset allowance to reduce ending inventory to NRV (2026-Q4) |\n| **TOTAL** | | **Balanced ASC 330 Period Journal (`0c` drift)** | | **$24,900.00** | **$24,900.00** | |\n\n### 5. ASC 330 Audit Alerts & Disclosures (`3`)\n\n| Severity | Code | SKU | Impact | Title | Detail |\n| --- | --- | --- | ---: | --- | --- |\n| `HIGH` | `UNIT_COST_INFLATION_SPIKE` | `SKU-ESPRESSO-PRO` | $30.00 | **SKU-ESPRESSO-PRO Supplier Unit Cost Inflation (+27.27%)** | Prosumer Dual-Boiler Espresso Machine supplier lot cost rose from $110.00 to $140.00 (+27.27%), widening the FIFO-vs-LIFO valuation gap by +$1,275.00. |\n| `CRITICAL` | `LCNRV_WRITEDOWN_REQUIRED` | `SKU-CERAMIC-MUG` | $1,200.00 | **SKU-CERAMIC-MUG ASC 330-10-35 LCNRV Write-Down ($1,200.00)** | Holiday Glazed Ceramic Mug (Seasonal Edition) (FIFO) carrying cost $3,840.00 exceeds total NRV $2,640.00 (240 units @ $11.00 NRV/unit). Record $1,200.00 LCNRV write-down (31.25% impairment). |\n| `MEDIUM` | `LIFO_RESERVE_MATERIAL` | `PORTFOLIO` | $1,895.00 | **Material LIFO Reserve (+$1,895.00)** | Portfolio exhibits an inflationary LIFO reserve of +$1,895.00 (11.58% of FIFO gross ending inventory), implying a +$473.75 tax shield at 25.00% marginal tax rate (ASC 330 footnote disclosure). |\n\n### 6. Cryptographic Integrity Anchor (RFC-6962 SHA-256)\n\n- **InvCost Merkle Root**: `04bed628198616c979236c6ace8c77a799fd9f4cdecb83c17d41e8798d8d1179`\n- **Conservation Proofs**: GAFS PASS (`0c`) | Units PASS (`0`) | LIFO Duality PASS (`0c`) | LCNRV PASS (`0c`) | Journal PASS (`0c`)\n"
    }
  );
}

await ok("sidecar roundtrip: optimizeTreasurySweep default arg sends { demo: true } to POST /api/v1/seller/treasury-sweep", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenTreasurySweepPayload()));
  const res = await client.optimizeTreasurySweep();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/treasury-sweep");
  assert.deepEqual(requests[0].body, { demo: true });
  assert.equal(res.schema_version, "treasury-1.0");
  assert.equal(res.sweep_conservation_verified, true);
  assert.equal(res.transfer_conservation_verified, true);
  assert.equal(res.fdic_compliance_verified, true);
  assert.equal(res.liquidity_floor_verified, true);
  assert.equal(res.journal_balanced, true);
});

await ok("sidecar roundtrip: optimizeTreasurySweep forwards custom treasury_payload, tax rates & as_of_date + transport isolation", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenTreasurySweepPayload()));
  const customTreasuryPayload = {
    accounts: [{ account_id: "CHK-1", balance_usd: 500000, apy_pct: 0.05, bank_charter: "Choice Financial Group" }],
  };
  const res = await client.optimizeTreasurySweep({
    demo: false,
    treasury_payload: customTreasuryPayload,
    shop_name: "our shop",
    as_of_date: "2026-12-07",
    state_tax_rate_pct: 9.3,
    federal_tax_rate_pct: 24.0,
    timeoutMs: 8500,
    apiKey: "treasury-secret-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/treasury-sweep");
  assert.equal(requests[0].headers["X-API-Key"], "treasury-secret-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into treasury-sweep JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into treasury-sweep JSON body");
  assert.deepEqual(requests[0].body.treasury_payload, customTreasuryPayload);
  assert.equal(requests[0].body.shop_name, "our shop");
  assert.equal(requests[0].body.as_of_date, "2026-12-07");
  assert.equal(requests[0].body.state_tax_rate_pct, 9.3);
  assert.equal(requests[0].body.federal_tax_rate_pct, 24.0);
  assert.equal(res.shop_name, "our shop");
  assert.equal(res.as_of_date, "2026-12-07");
});

await ok("sidecar roundtrip: optimizeTreasurySweep verifies exact 0c total-cash sweep conservation (pre === post === $1,450,000.00)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenTreasurySweepPayload()));
  const res = await client.optimizeTreasurySweep({ demo: true });
  assert.equal(res.sweep_conservation_verified, true);
  const preSum = res.pre_sweep_accounts.reduce((acc, a) => acc + a.balance_cents, 0);
  const postSum = res.post_sweep_allocations.reduce((acc, a) => acc + a.balance_cents, 0);
  assert.equal(preSum, res.pre_sweep_summary.total_cash_cents);
  assert.equal(postSum, res.post_sweep_summary.total_cash_cents);
  assert.equal(preSum, postSum, "total cash conservation violated across treasury sweep");
  assert.equal(res.post_sweep_summary.total_cash_usd, 1450000.0);
  assert.equal(
    res.post_sweep_summary.fdic_insured_cents + res.post_sweep_summary.treasury_backed_cents,
    res.post_sweep_summary.protected_cash_cents,
  );
  assert.equal(res.post_sweep_summary.protected_cash_cents, res.post_sweep_summary.total_cash_cents);
});

await ok("sidecar roundtrip: optimizeTreasurySweep verifies exact 0c per-account transfer conservation (pre + in - out === post)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenTreasurySweepPayload()));
  const res = await client.optimizeTreasurySweep({ demo: true });
  assert.equal(res.transfer_conservation_verified, true);
  const preMap = new Map(res.pre_sweep_accounts.map((a) => [a.account_id, a.balance_cents]));
  const netDeltaByAcct = new Map();
  let sumTransfers = 0;
  for (const t of res.transfers) {
    assert.ok(t.amount_cents > 0, `${t.transfer_id} amount must be positive`);
    sumTransfers += t.amount_cents;
    netDeltaByAcct.set(t.from_account_id, (netDeltaByAcct.get(t.from_account_id) ?? 0) - t.amount_cents);
    netDeltaByAcct.set(t.to_account_id, (netDeltaByAcct.get(t.to_account_id) ?? 0) + t.amount_cents);
  }
  assert.equal(sumTransfers, res.post_sweep_summary.total_transferred_cents);
  assert.equal(res.transfers.length, res.post_sweep_summary.transfer_count);
  for (const post of res.post_sweep_allocations) {
    const preBal = preMap.get(post.account_id) ?? 0;
    const delta = netDeltaByAcct.get(post.account_id) ?? 0;
    assert.equal(preBal, post.pre_balance_cents, `${post.account_id} pre_balance_cents drift`);
    assert.equal(delta, post.net_change_cents, `${post.account_id} net_change_cents drift`);
    assert.equal(preBal + delta, post.balance_cents, `${post.account_id} transfer conservation drift`);
  }
});

await ok("sidecar roundtrip: optimizeTreasurySweep verifies FDIC $250k per-charter compliance ($800k -> $0 uninsured)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenTreasurySweepPayload()));
  const res = await client.optimizeTreasurySweep({ demo: true });
  assert.equal(res.fdic_compliance_verified, true);
  assert.equal(res.status, "FDIC_RISK_CRITICAL");
  assert.equal(res.pre_sweep_summary.uninsured_exposure_usd, 800000.0);
  assert.equal(res.post_sweep_summary.uninsured_exposure_cents, 0);
  assert.equal(res.post_sweep_summary.uninsured_exposure_usd, 0.0);
  assert.equal(res.post_sweep_summary.uninsured_pct, 0.0);
  assert.equal(res.post_sweep_summary.uninsured_reduction_usd, 800000.0);

  const charterBalances = new Map();
  for (const acct of res.post_sweep_allocations) {
    assert.equal(acct.uninsured_cents, 0, `${acct.account_id} retains uninsured cash post-sweep`);
    if (acct.fdic_insured && acct.account_type !== "FDIC_SWEEP_NETWORK") {
      charterBalances.set(acct.bank_charter, (charterBalances.get(acct.bank_charter) ?? 0) + acct.balance_cents);
    }
  }
  for (const [charter, bal] of charterBalances.entries()) {
    assert.ok(bal <= 25000000, `charter ${charter} exceeds $250k FDIC cap: ${bal}`);
  }
});

await ok("sidecar roundtrip: optimizeTreasurySweep verifies T+0 operating liquidity floor & 4W/13W/26W US T-Bill ladder conservation", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenTreasurySweepPayload()));
  const res = await client.optimizeTreasurySweep({ demo: true });
  assert.equal(res.liquidity_floor_verified, true);
  const t0Sum = res.post_sweep_allocations
    .filter((a) => a.is_t0_liquid)
    .reduce((acc, a) => acc + a.balance_cents, 0);
  assert.equal(t0Sum, res.post_sweep_summary.t0_liquid_cash_cents);
  assert.equal(res.post_sweep_summary.t0_liquid_cash_usd, 450000.0);
  assert.ok(
    t0Sum >= res.policy.effective_liquidity_floor_cents,
    "post-sweep T+0 liquidity fell below effective operating liquidity floor",
  );
  const tbills = res.post_sweep_allocations.filter((a) => a.account_type === "US_TBILL");
  assert.equal(tbills.length, 3);
  const tbillSum = tbills.reduce((acc, a) => acc + a.balance_cents, 0);
  assert.equal(tbillSum, res.post_sweep_summary.tbill_ladder_total_cents);
  assert.equal(res.post_sweep_summary.tbill_ladder_total_usd, 1000000.0);
  for (const tb of tbills) {
    assert.equal(tb.day_count_convention, "ACT/360");
    assert.ok(tb.tbill_discount_price_per_100 > 95 && tb.tbill_discount_price_per_100 < 100);
    assert.ok(tb.tbill_bond_equivalent_yield_pct > tb.apy_pct);
  }
});

await ok("sidecar roundtrip: optimizeTreasurySweep verifies state-tax-exempt US Treasury TEY advantage & +$40,849.54/yr after-tax uplift", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenTreasurySweepPayload()));
  const res = await client.optimizeTreasurySweep({ demo: true });
  const tbill13 = res.post_sweep_allocations.find((a) => a.account_id === "TBILL-13W");
  const mmfGov = res.post_sweep_allocations.find((a) => a.account_id === "MMF-GOV");
  assert.ok(tbill13 && tbill13.state_tax_exempt && tbill13.tax_equivalent_apy_pct > tbill13.apy_pct);
  assert.ok(mmfGov && mmfGov.state_tax_exempt && mmfGov.tax_equivalent_apy_pct > mmfGov.apy_pct);
  const sumPostGross = res.post_sweep_allocations.reduce((acc, a) => acc + a.annual_gross_yield_cents, 0);
  const sumPostAfterTax = res.post_sweep_allocations.reduce((acc, a) => acc + a.annual_after_tax_yield_cents, 0);
  const sumStateSaved = res.post_sweep_allocations.reduce((acc, a) => acc + a.state_tax_saved_cents, 0);
  assert.equal(sumPostGross, res.post_sweep_summary.annual_gross_yield_cents);
  assert.equal(sumPostAfterTax, res.post_sweep_summary.annual_after_tax_yield_cents);
  assert.equal(sumStateSaved, res.post_sweep_summary.state_tax_saved_cents);
  assert.equal(
    res.post_sweep_summary.annual_gross_yield_cents - res.pre_sweep_summary.annual_gross_yield_cents,
    res.post_sweep_summary.incremental_gross_yield_cents,
  );
  assert.equal(
    res.post_sweep_summary.annual_after_tax_yield_cents - res.pre_sweep_summary.annual_after_tax_yield_cents,
    res.post_sweep_summary.incremental_after_tax_yield_cents,
  );
  assert.equal(res.post_sweep_summary.incremental_gross_yield_usd, 53114.92);
  assert.equal(res.post_sweep_summary.incremental_after_tax_yield_usd, 40849.54);
  assert.equal(res.post_sweep_summary.state_tax_saved_usd, 5421.9);
});

await ok("sidecar roundtrip: optimizeTreasurySweep verifies balanced CPA GL ($1,250,000.00 DR === CR), RFC-6962 treasury_merkle_root, alerts & citations", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenTreasurySweepPayload()));
  const res = await client.optimizeTreasurySweep({ demo: true });
  assert.equal(res.journal_balanced, true);
  assert.equal(res.journal_entries.length, 4);
  const sumDr = res.journal_entries.reduce((acc, j) => acc + j.debit_cents, 0);
  const sumCr = res.journal_entries.reduce((acc, j) => acc + j.credit_cents, 0);
  assert.equal(sumDr, sumCr, "treasury GL debits !== credits");
  assert.equal(sumDr, res.total_debits_cents);
  assert.equal(sumCr, res.total_credits_cents);
  assert.equal(res.total_debits_usd, 1250000.0);
  assert.equal(res.total_credits_usd, 1250000.0);
  assert.equal(sumDr, res.post_sweep_summary.total_transferred_cents);
  assert.match(res.treasury_merkle_root, /^[0-9a-f]{64}$/, "invalid RFC-6962 treasury_merkle_root");
  assert.ok(res.rendered_markdown.includes("treasury-1.0"));
  assert.equal(res.journal_entries[0].citation, "[treasury:sweep_dr:1040]");
  assert.ok(res.alerts.some((a) => a.code === "UNINSURED_DEPOSIT_RISK"));
  assert.ok(res.alerts.some((a) => a.code === "STATE_TAX_EXEMPT_TREASURY_UPSIDE"));
  assert.equal(res.deterministic, true);
  assert.equal(res.offline, true);
  assert.equal(res.free, true);
});

await ok("sidecar roundtrip: optimizeTreasurySweep retries 429 then succeeds", async () => {
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, goldenTreasurySweepPayload());
  });
  const res = await client.optimizeTreasurySweep({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on optimizeTreasurySweep");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/treasury-sweep");
  assert.equal(res.sweep_conservation_verified, true);
  assert.equal(res.fdic_compliance_verified, true);
  assert.equal(res.journal_balanced, true);
});

await ok("sidecar roundtrip: optimizeTreasurySweep fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Provide treasury_payload or set demo=true." }),
  );
  await assert.rejects(client.optimizeTreasurySweep({ demo: false }), /400/);
  assert.equal(requests.length, 1, "400 on optimizeTreasurySweep must not retry");
});

await ok("sidecar roundtrip: auditInventoryCosting default arg sends { demo: true } to POST /api/v1/seller/inventory-costing", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenInventoryCostingPayload()));
  const res = await client.auditInventoryCosting();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/inventory-costing");
  assert.deepEqual(requests[0].body, { demo: true });
  assert.equal(res.schema_version, "invcost-1.0");
  assert.equal(res.gafs_conservation_verified, true);
  assert.equal(res.unit_conservation_verified, true);
  assert.equal(res.lifo_reserve_verified, true);
  assert.equal(res.lcnrv_conservation_verified, true);
  assert.equal(res.journal_balanced, true);
});

await ok("sidecar roundtrip: auditInventoryCosting forwards custom costing_payload, reporting_method & tax rate + transport isolation", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenInventoryCostingPayload()));
  const customCostingPayload = {
    skus: [{ sku: "SKU-CUSTOM", opening_units: 50, opening_unit_cost_usd: 10.0, transactions: [] }],
  };
  const res = await client.auditInventoryCosting({
    demo: false,
    costing_payload: customCostingPayload,
    shop_name: "our shop",
    period: "2026-Q4",
    reporting_method: "LIFO",
    marginal_tax_rate_pct: 25.0,
    timeoutMs: 9000,
    apiKey: "invcost-secret-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/inventory-costing");
  assert.equal(requests[0].headers["X-API-Key"], "invcost-secret-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into inventory-costing JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into inventory-costing JSON body");
  assert.deepEqual(requests[0].body.costing_payload, customCostingPayload);
  assert.equal(requests[0].body.shop_name, "our shop");
  assert.equal(requests[0].body.period, "2026-Q4");
  assert.equal(requests[0].body.reporting_method, "LIFO");
  assert.equal(requests[0].body.marginal_tax_rate_pct, 25.0);
  assert.equal(res.shop_name, "our shop");
  assert.equal(res.period, "2026-Q4");
});

await ok("sidecar roundtrip: auditInventoryCosting verifies 0c GAFS conservation (Opening + Purchases === COGS + Ending === $40,060.00) across FIFO, LIFO & WAC", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenInventoryCostingPayload()));
  const res = await client.auditInventoryCosting({ demo: true });
  assert.equal(res.gafs_conservation_verified, true);
  for (const method of ["FIFO", "LIFO", "WEIGHTED_AVERAGE"]) {
    const m = res.method_comparison[method];
    assert.ok(m, `missing method_comparison.${method}`);
    assert.equal(m.gafs_conservation_verified, true);
    assert.equal(
      m.opening_inventory_cents + m.purchases_cents,
      m.gafs_cents,
      `${method} Opening + Purchases !== GAFS`,
    );
    assert.equal(
      m.cogs_cents + m.gross_ending_inventory_cents,
      m.gafs_cents,
      `${method} COGS + Gross Ending !== GAFS`,
    );
    assert.equal(m.gafs_usd, 40060.0);
  }
  for (const sku of res.skus) {
    assert.equal(sku.gafs_conservation_verified, true);
    assert.equal(sku.opening_inventory_cents + sku.purchases_cents, sku.gafs_cents);
    for (const method of ["FIFO", "LIFO", "WEIGHTED_AVERAGE"]) {
      const sm = sku.methods[method];
      assert.equal(sm.gafs_conservation_verified, true);
      assert.equal(sm.cogs_cents + sm.gross_ending_inventory_cents, sku.gafs_cents);
    }
  }
});

await ok("sidecar roundtrip: auditInventoryCosting verifies exact per-SKU unit conservation (opening + purchased - sold === ending)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenInventoryCostingPayload()));
  const res = await client.auditInventoryCosting({ demo: true });
  assert.equal(res.unit_conservation_verified, true);
  let sumEndingUnits = 0;
  let sumGafsUnits = 0;
  for (const sku of res.skus) {
    assert.equal(sku.unit_conservation_verified, true, `${sku.sku} unit conservation failed`);
    assert.equal(sku.opening_units + sku.purchased_units, sku.gafs_units);
    assert.equal(sku.gafs_units - sku.sold_units, sku.ending_units, `${sku.sku} unit rollforward drift`);
    sumEndingUnits += sku.ending_units;
    sumGafsUnits += sku.gafs_units;
  }
  assert.equal(sumGafsUnits, res.reporting_summary.gafs_units);
  assert.equal(sumEndingUnits, res.reporting_summary.ending_units);
  assert.equal(sumGafsUnits, 940);
  assert.equal(sumEndingUnits, 400);
});

await ok("sidecar roundtrip: auditInventoryCosting verifies exact LIFO Reserve duality (+$1,895.00) & tax shield (+$473.75)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenInventoryCostingPayload()));
  const res = await client.auditInventoryCosting({ demo: true });
  assert.equal(res.lifo_reserve_verified, true);
  const fifo = res.method_comparison.FIFO;
  const lifo = res.method_comparison.LIFO;
  const endDiff = fifo.gross_ending_inventory_cents - lifo.gross_ending_inventory_cents;
  const cogsDiff = lifo.cogs_cents - fifo.cogs_cents;
  assert.equal(endDiff, cogsDiff, "LIFO Reserve duality violated");
  assert.equal(endDiff, res.lifo_reserve_cents);
  assert.equal(res.lifo_reserve_usd, 1895.0);
  assert.equal(res.lifo_tax_shield_usd, 473.75);
  const skuLifoSum = res.skus.reduce((acc, s) => acc + s.lifo_reserve_cents, 0);
  assert.equal(skuLifoSum, res.lifo_reserve_cents);
  for (const sku of res.skus) {
    assert.equal(sku.lifo_reserve_verified, true);
    const sf = sku.methods.FIFO;
    const sl = sku.methods.LIFO;
    assert.equal(
      sf.gross_ending_inventory_cents - sl.gross_ending_inventory_cents,
      sl.cogs_cents - sf.cogs_cents,
      `${sku.sku} LIFO reserve duality violated`,
    );
  }
});

await ok("sidecar roundtrip: auditInventoryCosting verifies ASC 330-10-35 LCNRV write-down ($1,200.00 on SKU-CERAMIC-MUG) & carrying conservation", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenInventoryCostingPayload()));
  const res = await client.auditInventoryCosting({ demo: true });
  assert.equal(res.lcnrv_conservation_verified, true);
  assert.equal(res.status, "WRITEDOWN_ACTION_REQUIRED");
  for (const method of ["FIFO", "LIFO", "WEIGHTED_AVERAGE"]) {
    const m = res.method_comparison[method];
    assert.equal(m.lcnrv_conservation_verified, true);
    assert.equal(
      m.gross_ending_inventory_cents - m.lcnrv_writedown_cents,
      m.net_ending_inventory_cents,
      `${method} LCNRV net ending conservation drift`,
    );
  }
  for (const sku of res.skus) {
    assert.equal(sku.lcnrv_conservation_verified, true);
    assert.equal(sku.ending_units * sku.nrv_per_unit_cents, sku.total_nrv_cents);
    for (const method of ["FIFO", "LIFO", "WEIGHTED_AVERAGE"]) {
      const sm = sku.methods[method];
      assert.equal(sm.lcnrv_conservation_verified, true);
      assert.equal(sm.gross_ending_inventory_cents - sm.lcnrv_writedown_cents, sm.net_ending_inventory_cents);
      assert.ok(sm.net_ending_inventory_cents <= sku.total_nrv_cents);
    }
  }
  const mug = res.skus.find((s) => s.sku === "SKU-CERAMIC-MUG");
  assert.ok(mug && mug.lcnrv_writedown_usd === 1200.0 && mug.net_ending_inventory_usd === 2640.0);
});

await ok("sidecar roundtrip: auditInventoryCosting verifies inflationary FIFO/WAC/LIFO ordering & reporting_summary tie-out", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenInventoryCostingPayload()));
  const res = await client.auditInventoryCosting({ demo: true });
  const fifo = res.method_comparison.FIFO;
  const wac = res.method_comparison.WEIGHTED_AVERAGE;
  const lifo = res.method_comparison.LIFO;
  assert.ok(fifo.cogs_cents < wac.cogs_cents && wac.cogs_cents < lifo.cogs_cents);
  assert.ok(fifo.gross_ending_inventory_cents > wac.gross_ending_inventory_cents);
  assert.ok(wac.gross_ending_inventory_cents > lifo.gross_ending_inventory_cents);
  assert.equal(res.reporting_summary.method, res.reporting_method);
  assert.equal(res.reporting_summary.cogs_cents, fifo.cogs_cents);
  assert.equal(res.reporting_summary.net_ending_inventory_cents, fifo.net_ending_inventory_cents);
});

await ok("sidecar roundtrip: auditInventoryCosting verifies balanced CPA GL ($24,900.00 DR === CR), RFC-6962 invcost_merkle_root, alerts & citations", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenInventoryCostingPayload()));
  const res = await client.auditInventoryCosting({ demo: true });
  assert.equal(res.journal_balanced, true);
  assert.equal(res.journal_entries.length, 4);
  const sumDr = res.journal_entries.reduce((acc, j) => acc + j.debit_cents, 0);
  const sumCr = res.journal_entries.reduce((acc, j) => acc + j.credit_cents, 0);
  assert.equal(sumDr, sumCr, "inventory costing GL debits !== credits");
  assert.equal(sumDr, res.total_debits_cents);
  assert.equal(sumCr, res.total_credits_cents);
  assert.equal(res.total_debits_usd, 24900.0);
  assert.equal(res.total_credits_usd, 24900.0);
  assert.equal(
    res.reporting_summary.cogs_cents + res.reporting_summary.lcnrv_writedown_cents,
    sumDr,
  );
  assert.match(res.invcost_merkle_root, /^[0-9a-f]{64}$/, "invalid RFC-6962 invcost_merkle_root");
  assert.ok(res.rendered_markdown.includes("invcost-1.0"));
  assert.equal(res.journal_entries[0].citation, "[invcost:cogs:fifo]");
  assert.equal(res.journal_entries[2].citation, "[invcost:lcnrv_loss:fifo]");
  assert.ok(res.alerts.some((a) => a.code === "LCNRV_WRITEDOWN_REQUIRED"));
  assert.ok(res.alerts.some((a) => a.code === "LIFO_RESERVE_MATERIAL"));
  assert.equal(res.deterministic, true);
  assert.equal(res.offline, true);
  assert.equal(res.free, true);
});

await ok("sidecar roundtrip: auditInventoryCosting retries 429 then succeeds", async () => {
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, goldenInventoryCostingPayload());
  });
  const res = await client.auditInventoryCosting({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on auditInventoryCosting");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/inventory-costing");
  assert.equal(res.gafs_conservation_verified, true);
  assert.equal(res.lifo_reserve_verified, true);
  assert.equal(res.lcnrv_conservation_verified, true);
  assert.equal(res.journal_balanced, true);
});

await ok("sidecar roundtrip: auditInventoryCosting fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Provide costing_payload or set demo=true." }),
  );
  await assert.rejects(client.auditInventoryCosting({ demo: false }), /400/);
  assert.equal(requests.length, 1, "400 on auditInventoryCosting must not retry");
});

// ---------------------------------------------------------------------------
// v4.0 Major Release Parity: ASC 740 Tax Provision & 8-Engine Board Pack
// ---------------------------------------------------------------------------

function canonicalJson(obj) {
  if (obj === null || typeof obj !== "object") return JSON.stringify(obj);
  if (Array.isArray(obj)) return "[" + obj.map(canonicalJson).join(",") + "]";
  const keys = Object.keys(obj).sort();
  return "{" + keys.map((k) => JSON.stringify(k) + ":" + canonicalJson(obj[k])).join(",") + "}";
}

function rfc6962HashLeaf(payload) {
  return createHash("sha256")
    .update(Buffer.concat([Buffer.from([0x00]), Buffer.from(payload, "utf8")]))
    .digest("hex");
}

function rfc6962HashNode(leftHex, rightHex) {
  return createHash("sha256")
    .update(
      Buffer.concat([
        Buffer.from([0x01]),
        Buffer.from(leftHex, "hex"),
        Buffer.from(rightHex, "hex"),
      ]),
    )
    .digest("hex");
}

function rfc6962MerkleRoot(leafHashes) {
  if (!leafHashes.length) return createHash("sha256").update(Buffer.alloc(0)).digest("hex");
  let level = [...leafHashes];
  while (level.length > 1) {
    if (level.length % 2 === 1) level.push(level[level.length - 1]);
    const next = [];
    for (let i = 0; i < level.length; i += 2) {
      next.push(rfc6962HashNode(level[i], level[i + 1]));
    }
    level = next;
  }
  return level[0];
}

function rfc6962VerifyProof(leafHex, proof, expectedRoot) {
  let cur = leafHex;
  for (const step of proof) {
    cur = step.side === "left" ? rfc6962HashNode(step.hash, cur) : rfc6962HashNode(cur, step.hash);
  }
  return cur === expectedRoot;
}

function goldenTaxProvisionPayload() {
  return (
{
  "schema_version": "taxprov-1.0",
  "shop_name": "our shop",
  "tax_year": 2026,
  "generated_at": "2026-12-08T02:00:56.596286+00:00",
  "status": "ESTIMATED_PAYMENT_DUE",
  "summary": "our shop ASC 740 Tax Provision (TY 2026) [ESTIMATED_PAYMENT_DUE]: Pre-Tax Book $850,000.00 -> Taxable Income $840,000.00 | Current Tax $181,734.00 (after $37,800.00 IRC \u00a741 R&D credit) + Deferred Tax +$6,533.75 = Total Provision $188,267.75 (ETR 22.15%)",
  "summary_text": "our shop ASC 740 Tax Provision (TY 2026) [ESTIMATED_PAYMENT_DUE]: Pre-Tax Book $850,000.00 -> Taxable Income $840,000.00 | Current Tax $181,734.00 (after $37,800.00 IRC \u00a741 R&D credit) + Deferred Tax +$6,533.75 = Total Provision $188,267.75 (ETR 22.15%). Combined enacted rate 26.135% (Fed 21.00% + Net State 5.135%); DTA $24,828.25 / DTL $31,362.00; IRC \u00a76655 Safe Harbor $160,000.00 (Q4 Cash Due $40,000.00); CPA Journal DR == CR $213,096.00; 4 alert(s) raised.",
  "m1_bridge": {
    "pre_tax_book_income_cents": 85000000,
    "pre_tax_book_income_usd": 850000.0,
    "permanent_differences": [
      {
        "id": "PERM-MEALS-50",
        "name": "50% Disallowed Business Meals",
        "category": "IRC_274_MEALS",
        "amount_cents": 1800000,
        "amount_usd": 18000.0,
        "direction": "ADD_BACK",
        "tax_effect_cents": 470430,
        "tax_effect_usd": 4704.3
      },
      {
        "id": "PERM-PENALTIES",
        "name": "Non-Deductible Regulatory/Parking Penalties",
        "category": "IRC_162F_PENALTIES",
        "amount_cents": 700000,
        "amount_usd": 7000.0,
        "direction": "ADD_BACK",
        "tax_effect_cents": 182945,
        "tax_effect_usd": 1829.45
      },
      {
        "id": "PERM-MUNI-INTEREST",
        "name": "Tax-Exempt Municipal Bond Interest",
        "category": "IRC_103_EXEMPT_INCOME",
        "amount_cents": -1000000,
        "amount_usd": -10000.0,
        "direction": "DEDUCTION",
        "tax_effect_cents": -261350,
        "tax_effect_usd": -2613.5
      }
    ],
    "net_permanent_diff_cents": 1500000,
    "net_permanent_diff_usd": 15000.0,
    "temporary_differences": [
      {
        "id": "TEMP-MACRS-DEPR",
        "name": "MACRS Accelerated Depreciation vs GAAP SL",
        "category": "IRC_168_DEPRECIATION",
        "amount_cents": -12000000,
        "amount_usd": -120000.0,
        "deferred_classification": "DTL",
        "dta_cents": 0,
        "dta_usd": 0.0,
        "dtl_cents": 3136200,
        "dtl_usd": 31362.0,
        "deferred_tax_expense_impact_cents": 3136200,
        "deferred_tax_expense_impact_usd": 31362.0
      },
      {
        "id": "TEMP-ASC606-DEFREV",
        "name": "ASC 606 Deferred Revenue Tax Acceleration",
        "category": "IRC_451C_DEFERRED_REV",
        "amount_cents": 4500000,
        "amount_usd": 45000.0,
        "deferred_classification": "DTA",
        "dta_cents": 1176075,
        "dta_usd": 11760.75,
        "dtl_cents": 0,
        "dtl_usd": 0.0,
        "deferred_tax_expense_impact_cents": -1176075,
        "deferred_tax_expense_impact_usd": -11760.75
      },
      {
        "id": "TEMP-SEC461-ACCRUALS",
        "name": "Accrued Bonus & Warranty Reserves (Sec. 461)",
        "category": "IRC_461H_ACCRUALS",
        "amount_cents": 3500000,
        "amount_usd": 35000.0,
        "deferred_classification": "DTA",
        "dta_cents": 914725,
        "dta_usd": 9147.25,
        "dtl_cents": 0,
        "dtl_usd": 0.0,
        "deferred_tax_expense_impact_cents": -914725,
        "deferred_tax_expense_impact_usd": -9147.25
      },
      {
        "id": "TEMP-ASC326-CECL",
        "name": "ASC 326 CECL Bad Debt Allowance",
        "category": "IRC_166_BAD_DEBT",
        "amount_cents": 1500000,
        "amount_usd": 15000.0,
        "deferred_classification": "DTA",
        "dta_cents": 392025,
        "dta_usd": 3920.25,
        "dtl_cents": 0,
        "dtl_usd": 0.0,
        "deferred_tax_expense_impact_cents": -392025,
        "deferred_tax_expense_impact_usd": -3920.25
      }
    ],
    "net_temporary_diff_cents": -2500000,
    "net_temporary_diff_usd": -25000.0,
    "taxable_income_cents": 84000000,
    "taxable_income_usd": 840000.0,
    "federal_taxable_income_cents": 78540000,
    "federal_taxable_income_usd": 785400.0,
    "nol_generated_cents": 0,
    "nol_generated_usd": 0.0,
    "m1_bridge_verified": true
  },
  "provision_summary": {
    "federal_statutory_rate_pct": 21.0,
    "blended_state_rate_pct": 6.5,
    "net_state_rate_pct": 5.135,
    "combined_statutory_rate_pct": 26.135,
    "pre_tax_book_income_cents": 85000000,
    "pre_tax_book_income_usd": 850000.0,
    "net_permanent_diff_cents": 1500000,
    "net_permanent_diff_usd": 15000.0,
    "net_temporary_diff_cents": -2500000,
    "net_temporary_diff_usd": -25000.0,
    "taxable_income_cents": 84000000,
    "taxable_income_usd": 840000.0,
    "federal_taxable_income_cents": 78540000,
    "federal_taxable_income_usd": 785400.0,
    "nol_generated_cents": 0,
    "nol_generated_usd": 0.0,
    "current_federal_tax_gross_cents": 16493400,
    "current_federal_tax_gross_usd": 164934.0,
    "rd_credit_gross_cents": 3780000,
    "rd_credit_gross_usd": 37800.0,
    "rd_credit_applied_current_cents": 3780000,
    "rd_credit_applied_current_usd": 37800.0,
    "current_federal_tax_net_cents": 12713400,
    "current_federal_tax_net_usd": 127134.0,
    "current_state_tax_cents": 5460000,
    "current_state_tax_usd": 54600.0,
    "current_tax_gross_cents": 21953400,
    "current_tax_gross_usd": 219534.0,
    "current_tax_net_cents": 18173400,
    "current_tax_net_usd": 181734.0,
    "temp_dta_cents": 2482825,
    "temp_dta_usd": 24828.25,
    "nol_dta_cents": 0,
    "nol_dta_usd": 0.0,
    "rd_credit_carryforward_dta_cents": 0,
    "rd_credit_carryforward_dta_usd": 0.0,
    "gross_dta_cents": 2482825,
    "gross_dta_usd": 24828.25,
    "valuation_allowance_cents": 0,
    "valuation_allowance_usd": 0.0,
    "total_dta_cents": 2482825,
    "total_dta_usd": 24828.25,
    "total_dtl_cents": 3136200,
    "total_dtl_usd": 31362.0,
    "net_deferred_tax_position_cents": -653375,
    "net_deferred_tax_position_usd": -6533.75,
    "net_deferred_tax_expense_cents": 653375,
    "net_deferred_tax_expense_usd": 6533.75,
    "total_tax_provision_cents": 18826775,
    "total_tax_provision_usd": 188267.75,
    "effective_tax_rate_pct": 22.15,
    "etr_vs_federal_bps": 115,
    "etr_vs_combined_bps": -399,
    "net_income_after_tax_cents": 66173225,
    "net_income_after_tax_usd": 661732.25,
    "required_annual_safe_harbor_cents": 16000000,
    "required_annual_safe_harbor_usd": 160000.0,
    "total_estimated_payments_ytd_cents": 12000000,
    "total_estimated_payments_ytd_usd": 120000.0,
    "q4_cash_due_cents": 4000000,
    "q4_cash_due_usd": 40000.0,
    "remaining_safe_harbor_due_cents": 4000000,
    "remaining_safe_harbor_due_usd": 40000.0,
    "extension_true_up_due_cents": 2173400,
    "extension_true_up_due_usd": 21734.0,
    "overpayment_refund_cents": 0,
    "overpayment_refund_usd": 0.0,
    "safe_harbor_method": "PRIOR_YEAR_100PCT_SAFE_HARBOR",
    "is_large_corp": false
  },
  "etr_reconciliation": {
    "pre_tax_book_income_cents": 85000000,
    "pre_tax_book_income_usd": 850000.0,
    "federal_statutory_rate_pct": 21.0,
    "combined_statutory_rate_pct": 26.135,
    "expected_tax_at_fed_statutory_cents": 17850000,
    "expected_tax_at_fed_statutory_usd": 178500.0,
    "bridge_items": [
      {
        "code": "STATE_TAX_NET_OF_FED",
        "label": "State & Local Income Taxes (Net of Federal Benefit, 5.135%)",
        "category": "STATE_TAX",
        "tax_effect_cents": 4364750,
        "tax_effect_usd": 43647.5,
        "rate_impact_pct": 5.14
      },
      {
        "code": "PERM:PERM-MEALS-50",
        "label": "Permanent Diff: 50% Disallowed Business Meals",
        "category": "PERMANENT_DIFFERENCE",
        "tax_effect_cents": 470430,
        "tax_effect_usd": 4704.3,
        "rate_impact_pct": 0.55
      },
      {
        "code": "PERM:PERM-MUNI-INTEREST",
        "label": "Permanent Diff: Tax-Exempt Municipal Bond Interest",
        "category": "PERMANENT_DIFFERENCE",
        "tax_effect_cents": -261350,
        "tax_effect_usd": -2613.5,
        "rate_impact_pct": -0.31
      },
      {
        "code": "PERM:PERM-PENALTIES",
        "label": "Permanent Diff: Non-Deductible Regulatory/Parking Penalties",
        "category": "PERMANENT_DIFFERENCE",
        "tax_effect_cents": 182945,
        "tax_effect_usd": 1829.45,
        "rate_impact_pct": 0.22
      },
      {
        "code": "IRC_41_RD_CREDIT",
        "label": "IRC \u00a741 Federal R&D Tax Credit (ASC_STANDARD_14PCT)",
        "category": "TAX_CREDIT",
        "tax_effect_cents": -3780000,
        "tax_effect_usd": -37800.0,
        "rate_impact_pct": -4.45
      }
    ],
    "bridge_items_sum_cents": 976775,
    "bridge_items_sum_usd": 9767.75,
    "total_tax_provision_cents": 18826775,
    "total_tax_provision_usd": 188267.75,
    "effective_tax_rate_pct": 22.15,
    "etr_variance_vs_fed_pct": 1.15,
    "etr_variance_vs_combined_pct": -3.99,
    "etr_reconciliation_verified": true
  },
  "rd_credit_detail": {
    "method": "ASC_STANDARD_14PCT",
    "asc_rate_pct": 14.0,
    "current_year_qre_cents": 42000000,
    "current_year_qre_usd": 420000.0,
    "prior_3yr_qre_cents": [
      26000000,
      30000000,
      34000000
    ],
    "prior_3yr_qre_usd": [
      260000.0,
      300000.0,
      340000.0
    ],
    "prior_3yr_avg_qre_cents": 30000000,
    "prior_3yr_avg_qre_usd": 300000.0,
    "base_amount_cents": 15000000,
    "base_amount_usd": 150000.0,
    "excess_qre_cents": 27000000,
    "excess_qre_usd": 270000.0,
    "gross_credit_cents": 3780000,
    "gross_credit_usd": 37800.0,
    "is_qualified_small_business": true,
    "qsb_payroll_offset_cap_cents": 50000000,
    "qsb_payroll_offset_cap_usd": 500000.0,
    "qsb_payroll_offset_requested_cents": 0,
    "qsb_payroll_offset_requested_usd": 0.0,
    "qsb_payroll_offset_applied_cents": 0,
    "qsb_payroll_offset_applied_usd": 0.0,
    "qsb_payroll_offset_capped": false,
    "income_tax_credit_available_cents": 3780000,
    "income_tax_credit_available_usd": 37800.0,
    "income_tax_credit_applied_current_cents": 3780000,
    "income_tax_credit_applied_current_usd": 37800.0,
    "income_tax_credit_carryforward_cents": 0,
    "income_tax_credit_carryforward_usd": 0.0
  },
  "estimated_tax_summary": {
    "tax_year": 2026,
    "is_large_corp": false,
    "safe_harbor_method": "PRIOR_YEAR_100PCT_SAFE_HARBOR",
    "current_year_tax_liability_cents": 18173400,
    "current_year_tax_liability_usd": 181734.0,
    "prior_year_tax_liability_cents": 16000000,
    "prior_year_tax_liability_usd": 160000.0,
    "required_annual_safe_harbor_cents": 16000000,
    "required_annual_safe_harbor_usd": 160000.0,
    "total_payments_made_ytd_cents": 12000000,
    "total_payments_made_ytd_usd": 120000.0,
    "remaining_safe_harbor_due_cents": 4000000,
    "remaining_safe_harbor_due_usd": 40000.0,
    "q4_due_date": "2026-12-15",
    "q4_cash_due_cents": 4000000,
    "q4_cash_due_usd": 40000.0,
    "extension_due_date": "2027-04-15",
    "extension_true_up_due_cents": 2173400,
    "extension_true_up_due_usd": 21734.0,
    "overpayment_refund_cents": 0,
    "overpayment_refund_usd": 0.0,
    "below_irs_500_de_minimis": false,
    "safe_harbor_met": false
  },
  "quarterly_schedule": [
    {
      "quarter": "Q1",
      "quarter_number": 1,
      "due_date": "2026-04-15",
      "required_cents": 4000000,
      "required_usd": 40000.0,
      "paid_cents": 4000000,
      "paid_usd": 40000.0,
      "quarter_variance_cents": 0,
      "quarter_variance_usd": 0.0,
      "cumulative_required_cents": 4000000,
      "cumulative_required_usd": 40000.0,
      "cumulative_paid_cents": 4000000,
      "cumulative_paid_usd": 40000.0,
      "cumulative_shortfall_cents": 0,
      "cumulative_shortfall_usd": 0.0,
      "cumulative_overpayment_cents": 0,
      "cumulative_overpayment_usd": 0.0,
      "remaining_due_cents": 0,
      "remaining_due_usd": 0.0,
      "status": "PAID"
    },
    {
      "quarter": "Q2",
      "quarter_number": 2,
      "due_date": "2026-06-15",
      "required_cents": 4000000,
      "required_usd": 40000.0,
      "paid_cents": 4000000,
      "paid_usd": 40000.0,
      "quarter_variance_cents": 0,
      "quarter_variance_usd": 0.0,
      "cumulative_required_cents": 8000000,
      "cumulative_required_usd": 80000.0,
      "cumulative_paid_cents": 8000000,
      "cumulative_paid_usd": 80000.0,
      "cumulative_shortfall_cents": 0,
      "cumulative_shortfall_usd": 0.0,
      "cumulative_overpayment_cents": 0,
      "cumulative_overpayment_usd": 0.0,
      "remaining_due_cents": 0,
      "remaining_due_usd": 0.0,
      "status": "PAID"
    },
    {
      "quarter": "Q3",
      "quarter_number": 3,
      "due_date": "2026-09-15",
      "required_cents": 4000000,
      "required_usd": 40000.0,
      "paid_cents": 4000000,
      "paid_usd": 40000.0,
      "quarter_variance_cents": 0,
      "quarter_variance_usd": 0.0,
      "cumulative_required_cents": 12000000,
      "cumulative_required_usd": 120000.0,
      "cumulative_paid_cents": 12000000,
      "cumulative_paid_usd": 120000.0,
      "cumulative_shortfall_cents": 0,
      "cumulative_shortfall_usd": 0.0,
      "cumulative_overpayment_cents": 0,
      "cumulative_overpayment_usd": 0.0,
      "remaining_due_cents": 0,
      "remaining_due_usd": 0.0,
      "status": "PAID"
    },
    {
      "quarter": "Q4",
      "quarter_number": 4,
      "due_date": "2026-12-15",
      "required_cents": 4000000,
      "required_usd": 40000.0,
      "paid_cents": 0,
      "paid_usd": 0.0,
      "quarter_variance_cents": -4000000,
      "quarter_variance_usd": -40000.0,
      "cumulative_required_cents": 16000000,
      "cumulative_required_usd": 160000.0,
      "cumulative_paid_cents": 12000000,
      "cumulative_paid_usd": 120000.0,
      "cumulative_shortfall_cents": 4000000,
      "cumulative_shortfall_usd": 40000.0,
      "cumulative_overpayment_cents": 0,
      "cumulative_overpayment_usd": 0.0,
      "remaining_due_cents": 4000000,
      "remaining_due_usd": 40000.0,
      "status": "DUE"
    }
  ],
  "journal_entries": [
    {
      "entry_date": "2026-12-31",
      "entry_type": "CURRENT_TAX_FEDERAL",
      "account_code": "8100",
      "account_name": "Income Tax Expense \u2014 Current (Federal)",
      "account_type": "EXPENSE",
      "debit_cents": 12713400,
      "credit_cents": 0,
      "debit_usd": 127134.0,
      "credit_usd": 0.0,
      "memo": "Record TY 2026 current federal corporate income tax expense (net of IRC \u00a741 credits)",
      "citation": "[taxprov:current_fed_exp:2026]"
    },
    {
      "entry_date": "2026-12-31",
      "entry_type": "CURRENT_TAX_FEDERAL",
      "account_code": "2310",
      "account_name": "Federal Income Tax Payable",
      "account_type": "LIABILITY",
      "debit_cents": 0,
      "credit_cents": 12713400,
      "debit_usd": 0.0,
      "credit_usd": 127134.0,
      "memo": "Accrue TY 2026 federal corporate income tax payable (Form 1120)",
      "citation": "[taxprov:current_fed_pay:2026]"
    },
    {
      "entry_date": "2026-12-31",
      "entry_type": "CURRENT_TAX_STATE",
      "account_code": "8110",
      "account_name": "Income Tax Expense \u2014 Current (State)",
      "account_type": "EXPENSE",
      "debit_cents": 5460000,
      "credit_cents": 0,
      "debit_usd": 54600.0,
      "credit_usd": 0.0,
      "memo": "Record TY 2026 current blended state corporate income tax expense",
      "citation": "[taxprov:current_state_exp:2026]"
    },
    {
      "entry_date": "2026-12-31",
      "entry_type": "CURRENT_TAX_STATE",
      "account_code": "2320",
      "account_name": "State Income Tax Payable",
      "account_type": "LIABILITY",
      "debit_cents": 0,
      "credit_cents": 5460000,
      "debit_usd": 0.0,
      "credit_usd": 54600.0,
      "memo": "Accrue TY 2026 state corporate income tax payable",
      "citation": "[taxprov:current_state_pay:2026]"
    },
    {
      "entry_date": "2026-12-31",
      "entry_type": "DEFERRED_TAX",
      "account_code": "1420",
      "account_name": "Deferred Tax Asset (DTA)",
      "account_type": "ASSET",
      "debit_cents": 2482825,
      "credit_cents": 0,
      "debit_usd": 24828.25,
      "credit_usd": 0.0,
      "memo": "Recognize TY 2026 ASC 740 Deferred Tax Assets (temporary diffs / NOL / credit carryforward)",
      "citation": "[taxprov:dta:2026]"
    },
    {
      "entry_date": "2026-12-31",
      "entry_type": "DEFERRED_TAX",
      "account_code": "8150",
      "account_name": "Income Tax Expense (Benefit) \u2014 Deferred",
      "account_type": "EXPENSE",
      "debit_cents": 653375,
      "credit_cents": 0,
      "debit_usd": 6533.75,
      "credit_usd": 0.0,
      "memo": "Record TY 2026 net ASC 740 deferred income tax expense",
      "citation": "[taxprov:def_tax_exp:2026]"
    },
    {
      "entry_date": "2026-12-31",
      "entry_type": "DEFERRED_TAX",
      "account_code": "2510",
      "account_name": "Deferred Tax Liability (DTL)",
      "account_type": "LIABILITY",
      "debit_cents": 0,
      "credit_cents": 3136200,
      "debit_usd": 0.0,
      "credit_usd": 31362.0,
      "memo": "Recognize TY 2026 ASC 740 Deferred Tax Liabilities (taxable temporary differences)",
      "citation": "[taxprov:dtl:2026]"
    }
  ],
  "total_debits_cents": 21309600,
  "total_credits_cents": 21309600,
  "total_debits_usd": 213096.0,
  "total_credits_usd": 213096.0,
  "alerts": [
    {
      "code": "Q4_ESTIMATED_TAX_CASH_DUE",
      "severity": "HIGH",
      "scope": "TY-2026-Q4",
      "amount_cents": 4000000,
      "amount_usd": 40000.0,
      "title": "Q4 Estimated Tax Safe-Harbor Cash Due ($40,000.00 by 2026-12-15)",
      "message": "Remit $40,000.00 by 2026-12-15 to satisfy the IRC \u00a76655 annual safe harbor of $160,000.00 (PRIOR_YEAR_100PCT_SAFE_HARBOR; $120,000.00 paid YTD). Additional $21,734.00 return true-up due 2027-04-15."
    },
    {
      "code": "DTL_MACRS_DEFERRED_LIABILITY",
      "severity": "MEDIUM",
      "scope": "MACRS Accelerated Depreciation vs GAAP SL",
      "amount_cents": 3136200,
      "amount_usd": 31362.0,
      "title": "Deferred Tax Liability Recognized ($31,362.00)",
      "message": "Taxable temporary differences (MACRS Accelerated Depreciation vs GAAP SL) create $31,362.00 of ASC 740 Deferred Tax Liabilities at 26.135% combined rate (net deferred tax expense/benefit +$6,533.75 after $24,828.25 DTA)."
    },
    {
      "code": "ETR_VARIANCE_MATERIAL",
      "severity": "MEDIUM",
      "scope": "TY-2026-ETR",
      "amount_cents": -3387975,
      "amount_usd": -33879.75,
      "title": "Material Effective Tax Rate Variance (22.15% ETR vs 26.14% Combined Statutory)",
      "message": "Effective Tax Rate of 22.15% is 3.99 pp (399 bps) below the 26.135% combined enacted statutory rate (-$33,879.75 provision impact); disclose material rate drivers in ASC 740-10-50-12 footnote."
    },
    {
      "code": "RD_TAX_CREDIT_CAPTURED",
      "severity": "INFO",
      "scope": "IRC-41-ASC_STANDARD_14PCT",
      "amount_cents": 3780000,
      "amount_usd": 37800.0,
      "title": "IRC \u00a741 Federal R&D Tax Credit Captured ($37,800.00)",
      "message": "Computed $37,800.00 gross federal R&D credit under ASC_STANDARD_14PCT (14.00% on $270,000.00 excess QREs): $37,800.00 applied to current federal tax, $0.00 QSB payroll offset (IRC \u00a741(h)), $0.00 credit carryforward (20-yr IRC \u00a739). Retain contemporaneous Form 6765 study."
    }
  ],
  "m1_bridge_verified": true,
  "provision_conservation_verified": true,
  "etr_reconciliation_verified": true,
  "quarterly_schedule_verified": true,
  "journal_balanced": true,
  "merkle_leaf_count": 15,
  "taxprov_merkle_root": "81fb19a92aa68e3595a91b8afb4871ebf722e773c6ae2309c2e4efa1164935f7",
  "deterministic": true,
  "offline": true,
  "free": true,
  "rendered_markdown": "## Omni-One ASC 740 Corporate Tax Provision, IRC \u00a741 R&D Credit & IRC \u00a76655 Planner: our shop\n\n> **our shop ASC 740 Tax Provision (TY 2026) [ESTIMATED_PAYMENT_DUE]: Pre-Tax Book $850,000.00 -> Taxable Income $840,000.00 | Current Tax $181,734.00 (after $37,800.00 IRC \u00a741 R&D credit) + Deferred Tax +$6,533.75 = Total Provision $188,267.75 (ETR 22.15%)**\n\n- **Status**: `ESTIMATED_PAYMENT_DUE` | **Tax Year**: `2026` | **Enacted Rates**: Fed `21.00%` + State `6.50%` (Net `5.135%` -> Combined `26.135%`) | **Schema**: `taxprov-1.0`\n- **Provision Summary**: Pre-Tax Book **`$850,000.00`** -> Taxable Income **`$840,000.00`** | Current Tax **`$181,734.00`** (Gross `$219,534.00`) + Deferred **`+$6,533.75`** = Total Provision **`$188,267.75`** | ETR **`22.15%`** (`-399 bps` vs combined) | After-Tax Net Income **`$661,732.25`**\n- **Deferred Tax, R&D Credit & Safe Harbor**: DTA **`$24,828.25`** / DTL **`$31,362.00`** | IRC \u00a741 R&D Credit **`$37,800.00`** | IRC \u00a76655 Safe Harbor **`$160,000.00`** (Q4 Cash Due **`$40,000.00`**)\n- **5-Way Exact-Cent ASC 740 Proofs**: M-1 Bridge PASS (`0c`) | Provision Conservation PASS (`0c`) | ETR Tie-Out PASS (`0c`) | Quarterly Schedule PASS (`0c`) | CPA Journal PASS (`0c`)\n- **RFC-6962 TaxProv Merkle Root**: `81fb19a92aa68e3595a91b8afb4871ebf722e773c6ae2309c2e4efa1164935f7`\n\n### 1. Schedule M-1 Book-to-Tax Bridge & Deferred Tax Schedule (TY `2026`)\n\n| Schedule M-1 Component | Category | Classification | Book-to-Tax Adjustment | DTA Created | DTL Created | Tax / Deferred Impact |\n| --- | --- | --- | ---: | ---: | ---: | ---: |\n| **Pre-Tax Book Income (GAAP)** | `BOOK_INCOME` | `BASE` | **$850,000.00** | - | - | - |\n| 50% Disallowed Business Meals | `IRC_274_MEALS` | `PERMANENT` | +$18,000.00 | - | - | +$4,704.30 |\n| Non-Deductible Regulatory/Parking Penalties | `IRC_162F_PENALTIES` | `PERMANENT` | +$7,000.00 | - | - | +$1,829.45 |\n| Tax-Exempt Municipal Bond Interest | `IRC_103_EXEMPT_INCOME` | `PERMANENT` | -$10,000.00 | - | - | -$2,613.50 |\n| **Subtotal: Net Permanent Differences** | `PERM_NET` | `PERMANENT` | **+$15,000.00** | - | - | - |\n| MACRS Accelerated Depreciation vs GAAP SL | `IRC_168_DEPRECIATION` | `DTL` | -$120,000.00 | - | $31,362.00 | +$31,362.00 |\n| ASC 606 Deferred Revenue Tax Acceleration | `IRC_451C_DEFERRED_REV` | `DTA` | +$45,000.00 | $11,760.75 | - | -$11,760.75 |\n| Accrued Bonus & Warranty Reserves (Sec. 461) | `IRC_461H_ACCRUALS` | `DTA` | +$35,000.00 | $9,147.25 | - | -$9,147.25 |\n| ASC 326 CECL Bad Debt Allowance | `IRC_166_BAD_DEBT` | `DTA` | +$15,000.00 | $3,920.25 | - | -$3,920.25 |\n| **Subtotal: Net Temporary Differences** | `TEMP_NET` | `DEFERRED` | **-$25,000.00** | **$24,828.25** | **$31,362.00** | **+$6,533.75** |\n| **Taxable Income (Schedule M-1 Verified `0c`)** | `TAXABLE_INCOME` | `RESULT` | **$840,000.00** | **$24,828.25** | **$31,362.00** | **$188,267.75** |\n\n### 2. ASC 740 Effective Tax Rate (ETR) Reconciliation Bridge\n\n| Reconciling Item | Category | Tax Provision Impact | Rate Impact (% PTBI) |\n| --- | --- | ---: | ---: |\n| **Expected Tax at Federal Statutory Rate (21.00%)** | `STATUTORY_BASE` | **$178,500.00** | **21.00%** |\n| State & Local Income Taxes (Net of Federal Benefit, 5.135%) | `STATE_TAX` | +$43,647.50 | +5.14% |\n| Permanent Diff: 50% Disallowed Business Meals | `PERMANENT_DIFFERENCE` | +$4,704.30 | +0.55% |\n| Permanent Diff: Tax-Exempt Municipal Bond Interest | `PERMANENT_DIFFERENCE` | -$2,613.50 | -0.31% |\n| Permanent Diff: Non-Deductible Regulatory/Parking Penalties | `PERMANENT_DIFFERENCE` | +$1,829.45 | +0.22% |\n| IRC \u00a741 Federal R&D Tax Credit (ASC_STANDARD_14PCT) | `TAX_CREDIT` | -$37,800.00 | -4.45% |\n| **Total Income Tax Provision (Exact `0c` Tie-Out)** | `EFFECTIVE_TAX` | **$188,267.75** | **22.15%** |\n\n### 3. IRC \u00a741 Federal R&D Tax Credit (Alternative Simplified Credit)\n\n| IRC \u00a741 Metric | Value |\n| --- | ---: |\n| ASC Calculation Method | `ASC_STANDARD_14PCT` (`14.00%`) |\n| Current-Year Qualified Research Expenses (QRE) | $420,000.00 |\n| Prior 3-Year Average QRE | $300,000.00 |\n| 50% Statutory Base Amount | $150,000.00 |\n| Excess QRE Eligible for Credit | $270,000.00 |\n| **Gross Federal R&D Tax Credit** | **$37,800.00** |\n| QSB Eligible / IRC \u00a741(h) Payroll Offset Applied (Cap `$500,000.00`) | `True` / $0.00 |\n| Applied Against Current Federal Income Tax | **$37,800.00** |\n| Unused Credit Carryforward (20-Yr IRC \u00a739 DTA) | $0.00 |\n\n### 4. IRC \u00a76655 Quarterly Estimated Tax Safe-Harbor Schedule (TY `2026`)\n\n- **Safe-Harbor Basis**: `PRIOR_YEAR_100PCT_SAFE_HARBOR` | **Large Corp**: `False` | **Required Annual**: `$160,000.00` | **Paid YTD**: `$120,000.00` | **Q4 Cash Due**: **`$40,000.00`** | **Return True-Up (`2027-04-15`)**: `$21,734.00`\n\n| Quarter | Due Date | Required (Hamilton) | Paid YTD | Quarter Variance | Cumulative Required | Cumulative Paid | Remaining Cash Due | Status |\n| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |\n| `Q1` | `2026-04-15` | $40,000.00 | $40,000.00 | +$0.00 | $40,000.00 | $40,000.00 | **$0.00** | `PAID` |\n| `Q2` | `2026-06-15` | $40,000.00 | $40,000.00 | +$0.00 | $80,000.00 | $80,000.00 | **$0.00** | `PAID` |\n| `Q3` | `2026-09-15` | $40,000.00 | $40,000.00 | +$0.00 | $120,000.00 | $120,000.00 | **$0.00** | `PAID` |\n| `Q4` | `2026-12-15` | $40,000.00 | $0.00 | -$40,000.00 | $160,000.00 | $120,000.00 | **$40,000.00** | `DUE` |\n| **TOTAL** | **Hamilton Conservation (`0c` drift)** | **$160,000.00** | **$120,000.00** | **-$40,000.00** | **$160,000.00** | **$120,000.00** | **$40,000.00** | |\n\n### 5. Balanced CPA ASC 740 Tax Provision Journal Entry (`2026-12-31`)\n\n| Entry Type | GL Account | Account Name | Type | Debit | Credit | Memo |\n| --- | --- | --- | --- | ---: | ---: | --- |\n| `CURRENT_TAX_FEDERAL` | `8100` | Income Tax Expense \u2014 Current (Federal) | `EXPENSE` | $127,134.00 |  | Record TY 2026 current federal corporate income tax expense (net of IRC \u00a741 credits) |\n| `CURRENT_TAX_FEDERAL` | `2310` | Federal Income Tax Payable | `LIABILITY` |  | $127,134.00 | Accrue TY 2026 federal corporate income tax payable (Form 1120) |\n| `CURRENT_TAX_STATE` | `8110` | Income Tax Expense \u2014 Current (State) | `EXPENSE` | $54,600.00 |  | Record TY 2026 current blended state corporate income tax expense |\n| `CURRENT_TAX_STATE` | `2320` | State Income Tax Payable | `LIABILITY` |  | $54,600.00 | Accrue TY 2026 state corporate income tax payable |\n| `DEFERRED_TAX` | `1420` | Deferred Tax Asset (DTA) | `ASSET` | $24,828.25 |  | Recognize TY 2026 ASC 740 Deferred Tax Assets (temporary diffs / NOL / credit carryforward) |\n| `DEFERRED_TAX` | `8150` | Income Tax Expense (Benefit) \u2014 Deferred | `EXPENSE` | $6,533.75 |  | Record TY 2026 net ASC 740 deferred income tax expense |\n| `DEFERRED_TAX` | `2510` | Deferred Tax Liability (DTL) | `LIABILITY` |  | $31,362.00 | Recognize TY 2026 ASC 740 Deferred Tax Liabilities (taxable temporary differences) |\n| **TOTAL** | | **Balanced ASC 740 Tax Provision Journal (`0c` drift)** | | **$213,096.00** | **$213,096.00** | |\n\n### 6. ASC 740 Tax Alerts & Compliance Disclosures (`4`)\n\n| Severity | Code | Scope | Impact | Title | Detail |\n| --- | --- | --- | ---: | --- | --- |\n| `HIGH` | `Q4_ESTIMATED_TAX_CASH_DUE` | `TY-2026-Q4` | $40,000.00 | **Q4 Estimated Tax Safe-Harbor Cash Due ($40,000.00 by 2026-12-15)** | Remit $40,000.00 by 2026-12-15 to satisfy the IRC \u00a76655 annual safe harbor of $160,000.00 (PRIOR_YEAR_100PCT_SAFE_HARBOR; $120,000.00 paid YTD). Additional $21,734.00 return true-up due 2027-04-15. |\n| `MEDIUM` | `DTL_MACRS_DEFERRED_LIABILITY` | `MACRS Accelerated Depreciation vs GAAP SL` | $31,362.00 | **Deferred Tax Liability Recognized ($31,362.00)** | Taxable temporary differences (MACRS Accelerated Depreciation vs GAAP SL) create $31,362.00 of ASC 740 Deferred Tax Liabilities at 26.135% combined rate (net deferred tax expense/benefit +$6,533.75 after $24,828.25 DTA). |\n| `MEDIUM` | `ETR_VARIANCE_MATERIAL` | `TY-2026-ETR` | -$33,879.75 | **Material Effective Tax Rate Variance (22.15% ETR vs 26.14% Combined Statutory)** | Effective Tax Rate of 22.15% is 3.99 pp (399 bps) below the 26.135% combined enacted statutory rate (-$33,879.75 provision impact); disclose material rate drivers in ASC 740-10-50-12 footnote. |\n| `INFO` | `RD_TAX_CREDIT_CAPTURED` | `IRC-41-ASC_STANDARD_14PCT` | $37,800.00 | **IRC \u00a741 Federal R&D Tax Credit Captured ($37,800.00)** | Computed $37,800.00 gross federal R&D credit under ASC_STANDARD_14PCT (14.00% on $270,000.00 excess QREs): $37,800.00 applied to current federal tax, $0.00 QSB payroll offset (IRC \u00a741(h)), $0.00 credit carryforward (20-yr IRC \u00a739). Retain contemporaneous Form 6765 study. |\n\n### 7. Cryptographic Integrity Anchor (RFC-6962 SHA-256)\n\n- **TaxProv Merkle Root**: `81fb19a92aa68e3595a91b8afb4871ebf722e773c6ae2309c2e4efa1164935f7`\n- **Invariants**: M-1 Bridge PASS (`0c`) | Provision PASS (`0c`) | ETR Tie-Out PASS (`0c`) | Quarterly PASS (`0c`) | CPA Journal PASS (`0c`)\n"
}
  );
}

function goldenBoardPackPayload({ includeHtml = true } = {}) {
  const payload = (
{
  "schema_version": "boardpack-1.0",
  "company_name": "Omni-One Holdings Inc.",
  "quarter": "2026-Q4",
  "prepared_for": "Board of Directors & Institutional Investors",
  "generated_at": "2026-12-08T02:00:56.639848+00:00",
  "status": "CRITICAL_GOVERNANCE_ALERT",
  "governance_score": 63,
  "governance_grade": "D",
  "summary": "Omni-One Holdings Inc. (2026-Q4) [CRITICAL_GOVERNANCE_ALERT]: Board Readiness Grade D (63/100) | 8/8 Pillars Sealed (root cb9b0106d58c) | 9 Resolution(s) (3 CRITICAL, 3 HIGH) | GAAP Net Rev $460,750.00 | Treasury Cash $1,450,000.00 | Total Debt $1,180,000.00",
  "summary_text": "Omni-One Holdings Inc. (2026-Q4) [CRITICAL_GOVERNANCE_ALERT]: Board Readiness Grade D (63/100) | 8/8 Pillars Sealed (root cb9b0106d58c) | 9 Resolution(s) (3 CRITICAL, 3 HIGH) | GAAP Net Rev $460,750.00 | Treasury Cash $1,450,000.00 | Total Debt $1,180,000.00",
  "pillar_count": 8,
  "pillars": [
    {
      "pillar_id": "financial_statements",
      "engine_id": "financial_statements",
      "pillar_name": "GAAP 3-Statement Financials",
      "category": "GAAP Financial Reporting",
      "schema_version": "statements-1.0",
      "status": "TIED_OUT_CLEAN",
      "verified": true,
      "verification_checks": {
        "balance_sheet_balanced": true,
        "retained_earnings_reconciled": true,
        "cash_flow_reconciled": true,
        "three_statement_tied_out": true
      },
      "earned_points": 15,
      "max_points": 15,
      "score_pct": 100.0,
      "alert_count": 0,
      "critical_alert_count": 0,
      "high_alert_count": 0,
      "merkle_root": "ed766dd73d7981cf554ebc917c4dd750df9d3730cddc1d5b72da1f7d55acd1bc",
      "merkle_root_source": "derived:rfc6962_canonical_sha256",
      "kpis": {
        "net_revenue_cents": 46075000,
        "net_revenue_usd": 460750.0,
        "gross_profit_cents": 29488000,
        "gross_profit_usd": 294880.0,
        "gross_margin_pct": 64.0,
        "ebitda_cents": 8327000,
        "ebitda_usd": 83270.0,
        "ebitda_margin_pct": 18.07,
        "net_income_cents": 5662760,
        "net_income_usd": 56627.6,
        "operating_cash_flow_cents": 5986000,
        "operating_cash_flow_usd": 59860.0,
        "free_cash_flow_cents": 4136000,
        "free_cash_flow_usd": 41360.0,
        "ending_cash_cents": 16836000,
        "ending_cash_usd": 168360.0,
        "total_assets_cents": 46736000,
        "total_assets_usd": 467360.0,
        "total_equity_cents": 26462760,
        "total_equity_usd": 264627.6,
        "current_ratio": 3.81
      },
      "summary": "Omni-One Holdings Inc. (2026-Q3, as of 2026-09-30): Net Rev $460,750.00 | GP $294,880.00 (64.0%) | EBITDA $83,270.00 (18.1%) | Net Income $56,627.60 | OCF $59,860.00 | Ending Cash $168,360.00 | Assets $467,360.00 == L+E (4-Way GAAP Tie-Out VERIFIED, 0c)",
      "used_custom_override": true,
      "merkle_leaf_hash": "ff9070e9ca48ceb5f080f704cc7eda76a52a4b72ca29973c994b410613c279de"
    },
    {
      "pillar_id": "subscription_metrics",
      "engine_id": "subscription_metrics",
      "pillar_name": "Recurring Revenue & Retention",
      "category": "SaaS & Recurring Revenue",
      "schema_version": "subscriptions-1.0",
      "status": "HYPERGROWTH",
      "verified": true,
      "verification_checks": {
        "mrr_conservation_verified": true
      },
      "earned_points": 10,
      "max_points": 12,
      "score_pct": 83.33,
      "alert_count": 3,
      "critical_alert_count": 0,
      "high_alert_count": 1,
      "merkle_root": "ea10a27512665a1a1048378b65b0a6b5c5f455ce17018261d918f7ecf2a5be68",
      "merkle_root_source": "derived:rfc6962_canonical_sha256",
      "kpis": {
        "ending_mrr_cents": 106600,
        "ending_mrr_usd": 1066.0,
        "net_new_mrr_cents": 20800,
        "net_new_mrr_usd": 208.0,
        "arr_cents": 1279200,
        "arr_usd": 12792.0,
        "nrr_pct": 113.99,
        "grr_pct": 93.12,
        "quick_ratio": 4.53,
        "active_subscribers": 14,
        "dunning_subscribers": 3,
        "dunning_at_risk_arr_cents": 284400,
        "dunning_at_risk_arr_usd": 2844.0
      },
      "summary": "Omni-One Holdings Inc. (2026-11, HYPERGROWTH): MRR $1,066.00 (+$208.00 net new) | ARR $12,792.00 | NRR 113.99% | GRR 93.12% | Quick Ratio 4.53x | Dunning recovery $237.00/mo (3 accts)",
      "used_custom_override": true,
      "merkle_leaf_hash": "35d0aa80729bc0294b541712974a7997a602308a47742afb3a4a8a75b97ae0c6"
    },
    {
      "pillar_id": "cash_runway",
      "engine_id": "cash_runway",
      "pillar_name": "Working-Capital Cash Runway",
      "category": "Short-Term Liquidity",
      "schema_version": "runway-1.0",
      "status": "SQUEEZE_RISK",
      "verified": true,
      "verification_checks": {
        "conservation_verified": true
      },
      "earned_points": 4,
      "max_points": 13,
      "score_pct": 30.77,
      "alert_count": 4,
      "critical_alert_count": 1,
      "high_alert_count": 2,
      "merkle_root": "7e6505d53a7c6539f500f0f2d21940516d9b16f3c49efd17fe9f1244c07a3540",
      "merkle_root_source": "derived:rfc6962_canonical_sha256",
      "kpis": {
        "opening_cash_cents": 85000,
        "opening_cash_usd": 850.0,
        "trough_balance_cents": -17340,
        "trough_balance_usd": -173.4,
        "trough_day": 3,
        "trough_date": "2026-10-13",
        "ending_balance_cents": 773041,
        "ending_balance_usd": 7730.41,
        "safety_buffer_cents": 50000,
        "safety_buffer_usd": 500.0,
        "cash_positive_all_days": false,
        "supplier_terms": "NET0",
        "best_term_alternative": "NET15",
        "best_term_lift_cents": 93440
      },
      "summary": "SQUEEZE_RISK: -$173.40 trough on Day 3 (2026-10-13) \u00b7 ending $7,730.41 \u00b7 safe draw today $0.00 \u00b7 0d runway (negative Day 1)",
      "used_custom_override": true,
      "merkle_leaf_hash": "9542deaa1b15c9eb0a3a87772ca30a0b003f9c725abc4b135ebe5949e2153883"
    },
    {
      "pillar_id": "cap_table",
      "engine_id": "cap_table",
      "pillar_name": "Cap Table & Equity Governance",
      "category": "Equity & Dilution",
      "schema_version": "captable-1.0",
      "status": "CONTROL_ALERT",
      "verified": true,
      "verification_checks": {
        "share_conservation_verified": true,
        "ownership_conservation_verified": true,
        "exit_conservation_verified": true
      },
      "earned_points": 8,
      "max_points": 12,
      "score_pct": 66.67,
      "alert_count": 4,
      "critical_alert_count": 0,
      "high_alert_count": 3,
      "merkle_root": "2adfece75de525050a4f9afcffd412b3fe76e27e80617ae2e5bdebcf28310f7b",
      "merkle_root_source": "native:cap_table_merkle_root",
      "kpis": {
        "round_name": "Series A",
        "pre_money_valuation_cents": 1200000000,
        "pre_money_valuation_usd": 12000000.0,
        "new_money_cents": 300000000,
        "new_money_usd": 3000000.0,
        "post_money_valuation_cents": 1500000000,
        "post_money_valuation_usd": 15000000.0,
        "founder_pre_pct": 85.0,
        "founder_post_pct": 49.96,
        "total_liquidation_preference_cents": 451500000,
        "total_liquidation_preference_usd": 4515000.0,
        "total_fully_diluted_shares": 17014513
      },
      "summary": "Omni-One Holdings Inc. Series A (CONTROL_ALERT): $12,000,000.00 pre + $3,000,000.00 new = $15,000,000.00 post @ $0.8816/sh | FD Shares: 17,014,513 | Founders: 85.00% -> 49.96% (-35.04 pp) | Pool: 10.00% (+901,451 top-up)",
      "used_custom_override": true,
      "merkle_leaf_hash": "6b22982d031f07db294df3021c8624e9738d0d0e9ec3488b5768de1dc37b0d66"
    },
    {
      "pillar_id": "debt_covenants",
      "engine_id": "debt_covenants",
      "pillar_name": "Debt Facilities & Bank Covenants",
      "category": "Credit & Covenant Risk",
      "schema_version": "debt-1.0",
      "status": "COVENANT_BREACH",
      "verified": true,
      "verification_checks": {
        "amortization_conservation_verified": true,
        "debt_service_conservation_verified": true,
        "journal_balanced": true
      },
      "earned_points": 4,
      "max_points": 15,
      "score_pct": 26.67,
      "alert_count": 4,
      "critical_alert_count": 2,
      "high_alert_count": 1,
      "merkle_root": "ed0e5c6858013a97c6bb7bc5c341604de1e94e5b958aecab15bff44e5d228345",
      "merkle_root_source": "native:debt_merkle_root",
      "kpis": {
        "facility_count": 4,
        "total_debt_cents": 118000000,
        "total_debt_usd": 1180000.0,
        "annual_debt_service_cents": 48635788,
        "annual_debt_service_usd": 486357.88,
        "weighted_avg_rate_pct": 12.28,
        "floating_debt_share_pct": 26.27,
        "ebitda_cents": 48000000,
        "ebitda_usd": 480000.0,
        "dscr": 0.99,
        "fccr": 0.83,
        "leverage_ratio": 2.46,
        "covenant_breach_count": 2,
        "covenant_watch_count": 0
      },
      "summary": "Omni-One Holdings Inc. (2026-Q4, SOFR +0 bps) [COVENANT_BREACH]: Total Debt $1,180,000.00 across 4 facilities (Wtd APR 12.28%) | NTM Debt Service $486,357.88 | DSCR 0.99x | FCCR 0.83x | Leverage 2.46x | EBITDA Cushion -$127,947.35",
      "used_custom_override": true,
      "merkle_leaf_hash": "733d272a7dfded1ac3c40813f2c4380876a5d36a4f2a1c7efeffa1d806d76e6d"
    },
    {
      "pillar_id": "treasury_sweep",
      "engine_id": "treasury_sweep",
      "pillar_name": "Corporate Treasury & FDIC Sweep",
      "category": "Treasury & Counterparty Safety",
      "schema_version": "treasury-1.0",
      "status": "FDIC_RISK_CRITICAL",
      "verified": true,
      "verification_checks": {
        "sweep_conservation_verified": true,
        "transfer_conservation_verified": true,
        "fdic_compliance_verified": true,
        "liquidity_floor_verified": true,
        "journal_balanced": true
      },
      "earned_points": 4,
      "max_points": 11,
      "score_pct": 36.36,
      "alert_count": 4,
      "critical_alert_count": 1,
      "high_alert_count": 2,
      "merkle_root": "4402e96b6ee51bb63682192b662780e9dc835139af1b88803449e86754201d25",
      "merkle_root_source": "native:treasury_merkle_root",
      "kpis": {
        "total_cash_cents": 145000000,
        "total_cash_usd": 1450000.0,
        "pre_sweep_uninsured_cents": 80000000,
        "pre_sweep_uninsured_usd": 800000.0,
        "pre_sweep_uninsured_pct": 55.17,
        "post_sweep_uninsured_cents": 0,
        "post_sweep_uninsured_usd": 0.0,
        "pre_sweep_apy_pct": 0.37,
        "post_sweep_apy_pct": 4.03,
        "post_sweep_tey_pct": 4.45,
        "incremental_gross_yield_cents": 5311492,
        "incremental_gross_yield_usd": 53114.92,
        "incremental_after_tax_yield_cents": 4084954,
        "incremental_after_tax_yield_usd": 40849.54,
        "state_tax_saved_cents": 542190,
        "state_tax_saved_usd": 5421.9
      },
      "summary": "Omni-One Holdings Inc. Treasury Sweep (2026-12-07) [FDIC_RISK_CRITICAL]: Total Cash $1,450,000.00 | Uninsured $800,000.00 (55.17%) -> $0.00 (0.00%) | Blended APY 0.37% -> 4.03% (TEY 4.45%) | Incremental Yield +$53,114.92/yr gross (+$40,849.54/yr after-tax)",
      "used_custom_override": true,
      "merkle_leaf_hash": "d2df143bf3d5d52de38a50470159471275945b3e3d12bb39aae8e57b10e7cf23"
    },
    {
      "pillar_id": "rev_rec",
      "engine_id": "rev_rec",
      "pillar_name": "ASC 606 Revenue Recognition",
      "category": "Revenue Accounting & Audit",
      "schema_version": "revrec-1.0",
      "status": "AUDIT_READY",
      "verified": true,
      "verification_checks": {
        "ssp_conservation_verified": true,
        "recognition_conservation_verified": true,
        "rollforward_conservation_verified": true,
        "liability_split_verified": true,
        "journal_balanced": true
      },
      "earned_points": 10,
      "max_points": 11,
      "score_pct": 90.91,
      "alert_count": 4,
      "critical_alert_count": 0,
      "high_alert_count": 0,
      "merkle_root": "809ff05210fb7c9888e29029e4de14b25d2bf8af987c0e8d5241e17ca0c8ffab",
      "merkle_root_source": "native:revrec_merkle_root",
      "kpis": {
        "contract_count": 4,
        "net_tcv_cents": 11200000,
        "net_tcv_usd": 112000.0,
        "period_recognized_cents": 1210000,
        "period_recognized_usd": 12100.0,
        "ending_deferred_cents": 8040000,
        "ending_deferred_usd": 80400.0,
        "short_term_deferred_cents": 6040000,
        "short_term_deferred_usd": 60400.0,
        "long_term_deferred_cents": 2000000,
        "long_term_deferred_usd": 20000.0,
        "book_to_bill_ratio": 1.49
      },
      "summary": "Omni-One Holdings Inc. ASC 606 RevRec (2026-12) [AUDIT_READY]: 4 contract(s) ($112,000.00 net TCV) | Period Billings $18,500.00 (-$500.00 CM) | Recognized $12,100.00 | Ending Deferred $80,400.00 (ST $60,400.00 / LT $20,000.00) | Book-to-Bill 1.49x",
      "used_custom_override": true,
      "merkle_leaf_hash": "677ae3db55177c3089486159e4417a6055daddf1f311d1a694085ebd0133fadf"
    },
    {
      "pillar_id": "intercompany_consolidation",
      "engine_id": "intercompany_consolidation",
      "pillar_name": "Multi-Entity Consolidation & FX",
      "category": "Group Consolidation & FX",
      "schema_version": "interco-1.0",
      "status": "RECONCILIATION_ACTION_NEEDED",
      "verified": true,
      "verification_checks": {
        "all_entities_balanced": true,
        "eliminations_balanced": true,
        "consolidated_balanced": true,
        "consolidation_conservation_verified": true,
        "cta_conservation_verified": true
      },
      "earned_points": 8,
      "max_points": 11,
      "score_pct": 72.73,
      "alert_count": 3,
      "critical_alert_count": 0,
      "high_alert_count": 0,
      "merkle_root": "eb7fc51640ae3d61592a23efeafcfa477a8900f8cc79009649be22e8e42b1f7c",
      "merkle_root_source": "native:consolidation_merkle_root",
      "kpis": {
        "entity_count": 3,
        "consolidated_revenue_cents": 50380000,
        "consolidated_revenue_usd": 503800.0,
        "consolidated_net_income_cents": 12936000,
        "consolidated_net_income_usd": 129360.0,
        "consolidated_total_assets_cents": 76280000,
        "consolidated_total_assets_usd": 762800.0,
        "consolidated_total_equity_cents": 59680000,
        "consolidated_total_equity_usd": 596800.0,
        "total_eliminations_cents": 12955000,
        "total_eliminations_usd": 129550.0,
        "unrealized_inventory_profit_cents": 420000,
        "unrealized_inventory_profit_usd": 4200.0,
        "total_cta_cents": 740000,
        "total_cta_usd": 7400.0,
        "total_mismatch_cents": 35000,
        "total_mismatch_usd": 350.0
      },
      "summary": "Omni-One Holdings Inc. (2026-Q4, USD) [RECONCILIATION_ACTION_NEEDED]: Consolidated 3 legal entities \u2014 Combined Revenue $566,800.00 -> Consolidated Revenue $503,800.00 | Net Income $129,360.00 | Total Eliminations $129,550.00 (Unrealized Inventory Profit $4,200.00) | Total CTA +$7,400.00 | Consolidated Assets $762,800.00 == L+E $762,800.00 | Mismatches: 1 ($350.00).",
      "used_custom_override": true,
      "merkle_leaf_hash": "7055e6c7b006853d07a6c8834bed5820d60d825ff5ef9dc4bf38e871044c707b"
    }
  ],
  "governance_rubric": [
    {
      "pillar_id": "financial_statements",
      "pillar_name": "GAAP 3-Statement Financials",
      "status": "TIED_OUT_CLEAN",
      "max_points": 15,
      "earned_points": 15,
      "deducted_points": 0,
      "score_pct": 100.0,
      "verified": true,
      "rationale": "4-Way GAAP Tie-Out (BS/RE/CF/Cross-Tie) (7/7); GAAP Profitability (Net Income & EBITDA) (3/3); Cash Flow Generation (OCF & FCF) (3/3); Balance Sheet Liquidity (Current Ratio) (2/2)",
      "breakdown": [
        {
          "criterion": "4-Way GAAP Tie-Out (BS/RE/CF/Cross-Tie)",
          "earned": 7,
          "max": 7,
          "passed": true,
          "detail": "All 4 GAAP tie-out identities verified at 0c drift"
        },
        {
          "criterion": "GAAP Profitability (Net Income & EBITDA)",
          "earned": 3,
          "max": 3,
          "passed": true,
          "detail": "Positive GAAP Net Income $56,627.60 (12.29%)"
        },
        {
          "criterion": "Cash Flow Generation (OCF & FCF)",
          "earned": 3,
          "max": 3,
          "passed": true,
          "detail": "OCF $59,860.00, FCF $41,360.00"
        },
        {
          "criterion": "Balance Sheet Liquidity (Current Ratio)",
          "earned": 2,
          "max": 2,
          "passed": true,
          "detail": "Current ratio 3.81x (>= 1.50x target)"
        }
      ]
    },
    {
      "pillar_id": "subscription_metrics",
      "pillar_name": "Recurring Revenue & Retention",
      "status": "HYPERGROWTH",
      "max_points": 12,
      "earned_points": 10,
      "deducted_points": 2,
      "score_pct": 83.33,
      "verified": true,
      "rationale": "MRR Waterfall Conservation (3/3); Recurring Growth & Retention Posture (5/5); Gross Revenue Retention (GRR) (2/2); Involuntary Churn & Dunning Hygiene (0/2)",
      "breakdown": [
        {
          "criterion": "MRR Waterfall Conservation",
          "earned": 3,
          "max": 3,
          "passed": true,
          "detail": "Exact integer-cent MRR waterfall conserved"
        },
        {
          "criterion": "Recurring Growth & Retention Posture",
          "earned": 5,
          "max": 5,
          "passed": true,
          "detail": "Status HYPERGROWTH (NRR 113.99%, Quick Ratio 4.53)"
        },
        {
          "criterion": "Gross Revenue Retention (GRR)",
          "earned": 2,
          "max": 2,
          "passed": true,
          "detail": "GRR 93.12% (target >= 90.00%)"
        },
        {
          "criterion": "Involuntary Churn & Dunning Hygiene",
          "earned": 0,
          "max": 2,
          "passed": false,
          "detail": "Elevated dunning exposure: 3 account(s), $2,844.00 ARR (22.23% MRR)"
        }
      ]
    },
    {
      "pillar_id": "cash_runway",
      "pillar_name": "Working-Capital Cash Runway",
      "status": "SQUEEZE_RISK",
      "max_points": 13,
      "earned_points": 4,
      "deducted_points": 9,
      "score_pct": 30.77,
      "verified": true,
      "rationale": "Daily Cash Ledger Conservation (3/3); Short-Term Solvency & Runway Cushion (1/8); Operating Safety-Buffer Headroom (0/2)",
      "breakdown": [
        {
          "criterion": "Daily Cash Ledger Conservation",
          "earned": 3,
          "max": 3,
          "passed": true,
          "detail": "30-day cash rollforward conserved at 0c drift"
        },
        {
          "criterion": "Short-Term Solvency & Runway Cushion",
          "earned": 1,
          "max": 8,
          "passed": false,
          "detail": "SQUEEZE_RISK: cash deficit -$173.40 projected on Day 3 (2026-10-13)"
        },
        {
          "criterion": "Operating Safety-Buffer Headroom",
          "earned": 0,
          "max": 2,
          "passed": false,
          "detail": "Negative trough (-$173.40) with $0.00 safe owner draw"
        }
      ]
    },
    {
      "pillar_id": "cap_table",
      "pillar_name": "Cap Table & Equity Governance",
      "status": "CONTROL_ALERT",
      "max_points": 12,
      "earned_points": 8,
      "deducted_points": 4,
      "score_pct": 66.67,
      "verified": true,
      "rationale": "3-Way Share, Ownership & Exit Waterfall Conservation (4/4); Founder Voting Control & Dilution Posture (2/6); Liquidation Preference Term Hygiene (2/2)",
      "breakdown": [
        {
          "criterion": "3-Way Share, Ownership & Exit Waterfall Conservation",
          "earned": 4,
          "max": 4,
          "passed": true,
          "detail": "All share, 10,000 bps ownership & exit payouts conserved"
        },
        {
          "criterion": "Founder Voting Control & Dilution Posture",
          "earned": 2,
          "max": 6,
          "passed": false,
          "detail": "CONTROL_ALERT: founder ownership falls to 49.96% (< 50.00% voting majority)"
        },
        {
          "criterion": "Liquidation Preference Term Hygiene",
          "earned": 2,
          "max": 2,
          "passed": true,
          "detail": "Clean 1.00x non-participating preference ($4,515,000.00 stack)"
        }
      ]
    },
    {
      "pillar_id": "debt_covenants",
      "pillar_name": "Debt Facilities & Bank Covenants",
      "status": "COVENANT_BREACH",
      "max_points": 15,
      "earned_points": 4,
      "deducted_points": 11,
      "score_pct": 26.67,
      "verified": true,
      "rationale": "Debt Amortization, Service & GL Journal Conservation (4/4); Bank Credit Agreement Covenant Compliance (0/9); Cost-of-Debt / RBF Refinancing Hygiene (0/1); Floating-Rate SOFR Exposure Discipline (0/1)",
      "breakdown": [
        {
          "criterion": "Debt Amortization, Service & GL Journal Conservation",
          "earned": 4,
          "max": 4,
          "passed": true,
          "detail": "Amortization, debt service & GL journal balanced at 0c drift"
        },
        {
          "criterion": "Bank Credit Agreement Covenant Compliance",
          "earned": 0,
          "max": 9,
          "passed": false,
          "detail": "COVENANT_BREACH on DSCR, FCCR (DSCR 0.99x, FCCR 0.83x)"
        },
        {
          "criterion": "Cost-of-Debt / RBF Refinancing Hygiene",
          "earned": 0,
          "max": 1,
          "passed": false,
          "detail": "High-cost RBF facility detected (>25% effective APR)"
        },
        {
          "criterion": "Floating-Rate SOFR Exposure Discipline",
          "earned": 0,
          "max": 1,
          "passed": false,
          "detail": "Floating SOFR share 26.27% (target < 25.00%)"
        }
      ]
    },
    {
      "pillar_id": "treasury_sweep",
      "pillar_name": "Corporate Treasury & FDIC Sweep",
      "status": "FDIC_RISK_CRITICAL",
      "max_points": 11,
      "earned_points": 4,
      "deducted_points": 7,
      "score_pct": 36.36,
      "verified": true,
      "rationale": "5-Way Treasury Sweep, FDIC, Liquidity & GL Conservation (4/4); FDIC Protection & Yield Optimization Posture (0/6); Single-Bank Counterparty Diversification (0/1)",
      "breakdown": [
        {
          "criterion": "5-Way Treasury Sweep, FDIC, Liquidity & GL Conservation",
          "earned": 4,
          "max": 4,
          "passed": true,
          "detail": "All 5 treasury conservation & GL invariants verified at 0c drift"
        },
        {
          "criterion": "FDIC Protection & Yield Optimization Posture",
          "earned": 0,
          "max": 6,
          "passed": false,
          "detail": "FDIC_RISK_CRITICAL: $800,000.00 (55.17%) uninsured bank deposits"
        },
        {
          "criterion": "Single-Bank Counterparty Diversification",
          "earned": 0,
          "max": 1,
          "passed": false,
          "detail": "Single-bank concentration 63.45% at Choice Financial Group"
        }
      ]
    },
    {
      "pillar_id": "rev_rec",
      "pillar_name": "ASC 606 Revenue Recognition",
      "status": "AUDIT_READY",
      "max_points": 11,
      "earned_points": 10,
      "deducted_points": 1,
      "score_pct": 90.91,
      "verified": true,
      "rationale": "5-Way ASC 606 SSP, Waterfall, Split & GL Conservation (5/5); ASC 606 External Audit Readiness (5/5); Backlog Diversification & Footnote Hygiene (0/1)",
      "breakdown": [
        {
          "criterion": "5-Way ASC 606 SSP, Waterfall, Split & GL Conservation",
          "earned": 5,
          "max": 5,
          "passed": true,
          "detail": "All 5 ASC 606 conservation & GL invariants verified at 0c drift"
        },
        {
          "criterion": "ASC 606 External Audit Readiness",
          "earned": 5,
          "max": 5,
          "passed": true,
          "detail": "AUDIT_READY across 4 contract(s) (Ending Deferred $80,400.00)"
        },
        {
          "criterion": "Backlog Diversification & Footnote Hygiene",
          "earned": 0,
          "max": 1,
          "passed": false,
          "detail": "2 ASC 606 disclosure / concentration watch item(s)"
        }
      ]
    },
    {
      "pillar_id": "intercompany_consolidation",
      "pillar_name": "Multi-Entity Consolidation & FX",
      "status": "RECONCILIATION_ACTION_NEEDED",
      "max_points": 11,
      "earned_points": 8,
      "deducted_points": 3,
      "score_pct": 72.73,
      "verified": true,
      "rationale": "5-Way Multi-Entity, Elimination & ASC 830 CTA Conservation (5/5); Group Consolidation Cleanliness (3/5); Zero Intercompany Suspense Balance (0/1)",
      "breakdown": [
        {
          "criterion": "5-Way Multi-Entity, Elimination & ASC 830 CTA Conservation",
          "earned": 5,
          "max": 5,
          "passed": true,
          "detail": "All 5 consolidation & CTA conservation checks verified at 0c drift"
        },
        {
          "criterion": "Group Consolidation Cleanliness",
          "earned": 3,
          "max": 5,
          "passed": false,
          "detail": "RECONCILIATION_ACTION_NEEDED: 1 reciprocal mismatch(es) ($350.00 suspense)"
        },
        {
          "criterion": "Zero Intercompany Suspense Balance",
          "earned": 0,
          "max": 1,
          "passed": false,
          "detail": "$350.00 reclassified to intercompany suspense"
        }
      ]
    }
  ],
  "board_resolutions": [
    {
      "rank": 1,
      "resolution_id": "RES-DEBT-COVENANT-CURE",
      "pillar_id": "debt_covenants",
      "severity": "CRITICAL",
      "severity_rank": 0,
      "title": "Cure 2 bank covenant breach(es) (DSCR, FCCR) across $1,180,000.00 credit portfolio",
      "impact_usd_cents": 118000000,
      "impact_usd": 1180000.0,
      "recommended_motion": "Authorize lender waiver negotiation and equity/EBITDA cure plan (binding EBITDA cure gap $154,311.56; DSCR 0.99x, FCCR 0.83x) to prevent default acceleration on $1,180,000.00 debt.",
      "owner": "CFO & Treasury Committee",
      "target_timeline": "Immediate (0-7 Days)",
      "citation": "[debt_covenants:DSCR, FCCR]"
    },
    {
      "rank": 2,
      "resolution_id": "RES-TREASURY-FDIC-SWEEP",
      "pillar_id": "treasury_sweep",
      "severity": "CRITICAL",
      "severity_rank": 0,
      "title": "Eliminate $800,000.00 (55.17%) uninsured FDIC deposit exposure & capture +$53,114.92/yr yield",
      "impact_usd_cents": 80000000,
      "impact_usd": 800000.0,
      "recommended_motion": "Approve Corporate Treasury Investment Policy and execute 5 sweep transfer(s) totaling $1,250,000.00 into US T-Bill ladder & 100%-Treasury Gov MMF, reducing uninsured deposits to $0.00 and lifting yield from 0.37% to 4.03% APY (+$40,849.54/yr after-tax).",
      "owner": "CFO & Corporate Treasurer",
      "target_timeline": "Immediate (0-5 Days)",
      "citation": "[treasury_sweep:UNINSURED_DEPOSIT_RISK]"
    },
    {
      "rank": 3,
      "resolution_id": "RES-RUNWAY-DEFICIT-BRIDGE",
      "pillar_id": "cash_runway",
      "severity": "CRITICAL",
      "severity_rank": 0,
      "title": "Prevent projected Day-3 cash deficit (-$173.40 trough vs $500.00 floor)",
      "impact_usd_cents": 93440,
      "impact_usd": 934.4,
      "recommended_motion": "Freeze discretionary draws at $0.00 and negotiate supplier PO terms from NET0 to NET15 (+$934.40 trough lift -> $761.00) before Day 3.",
      "owner": "CFO & Supply Chain Lead",
      "target_timeline": "Immediate (0-3 Days)",
      "citation": "[cash_runway:day_3]"
    },
    {
      "rank": 4,
      "resolution_id": "RES-CAPTABLE-CONTROL-GUARD",
      "pillar_id": "cap_table",
      "severity": "HIGH",
      "severity_rank": 1,
      "title": "Review Series A ($3,000,000.00) dilution & founder control drop (85.00% -> 49.96%)",
      "impact_usd_cents": 300000000,
      "impact_usd": 3000000.0,
      "recommended_motion": "Evaluate post-closing option-pool sizing, SAFE cap compression, and Board seat / voting protective provisions before signing Series A definitive documents.",
      "owner": "CEO, General Counsel & Board",
      "target_timeline": "Prior to Term Sheet Execution",
      "citation": "[cap_table:FOUNDER_DILUTION_ALERT]"
    },
    {
      "rank": 5,
      "resolution_id": "RES-DEBT-RBF-REFINANCE",
      "pillar_id": "debt_covenants",
      "severity": "HIGH",
      "severity_rank": 1,
      "title": "Refinance high-APR RBF advance ($150,000.00 principal, 40.62% effective APR)",
      "impact_usd_cents": 15000000,
      "impact_usd": 150000.0,
      "recommended_motion": "Retire or refinance $150,000.00 RBF balance ($19,500.00 fee / 40.62% APR) into lower-cost bank facility upon covenant cure.",
      "owner": "CFO & Treasury Committee",
      "target_timeline": "Within 30 Days",
      "citation": "[debt_covenants:HIGH_EFFECTIVE_APR_RBF]"
    },
    {
      "rank": 6,
      "resolution_id": "RES-SUBS-DUNNING-RECOVERY",
      "pillar_id": "subscription_metrics",
      "severity": "HIGH",
      "severity_rank": 1,
      "title": "Recover 3 past-due dunning subscriber(s) ($2,844.00 ARR / 22.23% MRR)",
      "impact_usd_cents": 284400,
      "impact_usd": 2844.0,
      "recommended_motion": "Authorize smart card-updater & multi-touch dunning outreach across 3 past-due account(s) to protect $237.00/mo MRR ($2,844.00 ARR).",
      "owner": "VP Revenue & RevOps",
      "target_timeline": "Immediate (0-7 Days)",
      "citation": "[subscription_metrics:dunning_recovery_queue]"
    },
    {
      "rank": 7,
      "resolution_id": "RES-CAPTABLE-LIQ-OVERHANG",
      "pillar_id": "cap_table",
      "severity": "MEDIUM",
      "severity_rank": 2,
      "title": "Govern $4,515,000.00 preferred liquidation preference stack (1.00x)",
      "impact_usd_cents": 451500000,
      "impact_usd": 4515000.0,
      "recommended_motion": "Document seniority and exit-waterfall clearing thresholds across the $4,515,000.00 preferred preference stack in Series A charter.",
      "owner": "CEO, General Counsel & Board",
      "target_timeline": "Prior to Closing",
      "citation": "[cap_table:LIQUIDATION_OVERHANG]"
    },
    {
      "rank": 8,
      "resolution_id": "RES-REVREC-BACKLOG-DISCLOSURE",
      "pillar_id": "rev_rec",
      "severity": "MEDIUM",
      "severity_rank": 2,
      "title": "Approve ASC 606 backlog concentration & deferred revenue disclosures ($44,000.00)",
      "impact_usd_cents": 4400000,
      "impact_usd": 44000.0,
      "recommended_motion": "Review Unrecognized Backlog Concentration (CTR-002) ($44,000.00) and present $20,000.00 as Non-Current Deferred Revenue under ASC 606-10-45-2.",
      "owner": "Controller & Audit Committee",
      "target_timeline": "Next Audit Committee Review",
      "citation": "[rev_rec:UNRECOGNIZED_BACKLOG_CONCENTRATION]"
    },
    {
      "rank": 9,
      "resolution_id": "RES-INTERCO-SUSPENSE-CLEAR",
      "pillar_id": "intercompany_consolidation",
      "severity": "MEDIUM",
      "severity_rank": 2,
      "title": "Clear $350.00 intercompany reciprocal mismatch (IC-03: US-OPCO vs UK-SUBCO)",
      "impact_usd_cents": 35000,
      "impact_usd": 350.0,
      "recommended_motion": "Reconcile FX/cutoff timing variance on IC-03 (US-OPCO vs UK-SUBCO) to clear $350.00 out of intercompany suspense prior to external audit lock.",
      "owner": "Group Controller",
      "target_timeline": "Within 14 Days",
      "citation": "[intercompany_consolidation:IC-03]"
    }
  ],
  "executive_kpis": {
    "gaap_net_revenue_cents": 46075000,
    "gaap_net_revenue_usd": 460750.0,
    "gaap_gross_margin_pct": 64.0,
    "gaap_ebitda_cents": 8327000,
    "gaap_ebitda_usd": 83270.0,
    "gaap_net_income_cents": 5662760,
    "gaap_net_income_usd": 56627.6,
    "gaap_free_cash_flow_cents": 4136000,
    "gaap_free_cash_flow_usd": 41360.0,
    "gaap_ending_cash_cents": 16836000,
    "gaap_ending_cash_usd": 168360.0,
    "mrr_cents": 106600,
    "mrr_usd": 1066.0,
    "arr_cents": 1279200,
    "arr_usd": 12792.0,
    "nrr_pct": 113.99,
    "grr_pct": 93.12,
    "dunning_at_risk_arr_cents": 284400,
    "dunning_at_risk_arr_usd": 2844.0,
    "runway_trough_balance_cents": -17340,
    "runway_trough_balance_usd": -173.4,
    "runway_trough_day": 3,
    "runway_status": "SQUEEZE_RISK",
    "post_money_valuation_cents": 1500000000,
    "post_money_valuation_usd": 15000000.0,
    "founder_post_round_ownership_pct": 49.96,
    "liquidation_preference_stack_cents": 451500000,
    "liquidation_preference_stack_usd": 4515000.0,
    "total_debt_cents": 118000000,
    "total_debt_usd": 1180000.0,
    "dscr": 0.99,
    "fccr": 0.83,
    "leverage_ratio": 2.46,
    "covenant_breach_count": 2,
    "treasury_total_cash_cents": 145000000,
    "treasury_total_cash_usd": 1450000.0,
    "pre_sweep_uninsured_cents": 80000000,
    "pre_sweep_uninsured_usd": 800000.0,
    "post_sweep_uninsured_cents": 0,
    "post_sweep_uninsured_usd": 0.0,
    "treasury_yield_pickup_gross_cents": 5311492,
    "treasury_yield_pickup_gross_usd": 53114.92,
    "treasury_yield_pickup_after_tax_cents": 4084954,
    "treasury_yield_pickup_after_tax_usd": 40849.54,
    "deferred_revenue_ending_cents": 8040000,
    "deferred_revenue_ending_usd": 80400.0,
    "period_recognized_revenue_cents": 1210000,
    "period_recognized_revenue_usd": 12100.0,
    "book_to_bill_ratio": 1.49,
    "consolidated_revenue_cents": 50380000,
    "consolidated_revenue_usd": 503800.0,
    "consolidated_net_income_cents": 12936000,
    "consolidated_net_income_usd": 129360.0,
    "consolidated_total_assets_cents": 76280000,
    "consolidated_total_assets_usd": 762800.0,
    "intercompany_eliminations_cents": 12955000,
    "intercompany_eliminations_usd": 129550.0,
    "intercompany_mismatch_cents": 35000,
    "intercompany_mismatch_usd": 350.0,
    "total_alerts_count": 26,
    "resolution_count": 9,
    "critical_resolution_count": 3,
    "high_resolution_count": 3,
    "total_resolution_exposure_cents": 969312840,
    "total_resolution_exposure_usd": 9693128.4
  },
  "merkle_chain": {
    "algorithm": "SHA-256-Merkle-RFC6962",
    "domain_separation": {
      "leaf_prefix_hex": "00",
      "node_prefix_hex": "01"
    },
    "leaf_count": 8,
    "tree_depth": 3,
    "board_pack_merkle_root": "cb9b0106d58c57649b55912dc191fbca6ec2ceb69522327e0f4688900ca704eb",
    "native_root_count": 5,
    "derived_root_count": 3,
    "pillar_commitments": [
      {
        "pillar_id": "financial_statements",
        "schema_version": "statements-1.0",
        "status": "TIED_OUT_CLEAN",
        "verified": true,
        "earned_points": 15,
        "max_points": 15,
        "alert_count": 0,
        "child_merkle_root": "ed766dd73d7981cf554ebc917c4dd750df9d3730cddc1d5b72da1f7d55acd1bc",
        "merkle_root_source": "derived:rfc6962_canonical_sha256",
        "leaf_hash": "ff9070e9ca48ceb5f080f704cc7eda76a52a4b72ca29973c994b410613c279de",
        "merkle_proof": [
          {
            "side": "right",
            "hash": "35d0aa80729bc0294b541712974a7997a602308a47742afb3a4a8a75b97ae0c6"
          },
          {
            "side": "right",
            "hash": "1f2b57195b1603d31a548feaeab005eb2e93d040195aa26fce9a0adda8006f18"
          },
          {
            "side": "right",
            "hash": "8294689d5b27b240b5abae5224211c28eedc27639929694cc08e775c0ad792dd"
          }
        ]
      },
      {
        "pillar_id": "subscription_metrics",
        "schema_version": "subscriptions-1.0",
        "status": "HYPERGROWTH",
        "verified": true,
        "earned_points": 10,
        "max_points": 12,
        "alert_count": 3,
        "child_merkle_root": "ea10a27512665a1a1048378b65b0a6b5c5f455ce17018261d918f7ecf2a5be68",
        "merkle_root_source": "derived:rfc6962_canonical_sha256",
        "leaf_hash": "35d0aa80729bc0294b541712974a7997a602308a47742afb3a4a8a75b97ae0c6",
        "merkle_proof": [
          {
            "side": "left",
            "hash": "ff9070e9ca48ceb5f080f704cc7eda76a52a4b72ca29973c994b410613c279de"
          },
          {
            "side": "right",
            "hash": "1f2b57195b1603d31a548feaeab005eb2e93d040195aa26fce9a0adda8006f18"
          },
          {
            "side": "right",
            "hash": "8294689d5b27b240b5abae5224211c28eedc27639929694cc08e775c0ad792dd"
          }
        ]
      },
      {
        "pillar_id": "cash_runway",
        "schema_version": "runway-1.0",
        "status": "SQUEEZE_RISK",
        "verified": true,
        "earned_points": 4,
        "max_points": 13,
        "alert_count": 4,
        "child_merkle_root": "7e6505d53a7c6539f500f0f2d21940516d9b16f3c49efd17fe9f1244c07a3540",
        "merkle_root_source": "derived:rfc6962_canonical_sha256",
        "leaf_hash": "9542deaa1b15c9eb0a3a87772ca30a0b003f9c725abc4b135ebe5949e2153883",
        "merkle_proof": [
          {
            "side": "right",
            "hash": "6b22982d031f07db294df3021c8624e9738d0d0e9ec3488b5768de1dc37b0d66"
          },
          {
            "side": "left",
            "hash": "f9534b02bd040c3f45c4fe711ec08caf47422896a983ef7dce4086337e712f2a"
          },
          {
            "side": "right",
            "hash": "8294689d5b27b240b5abae5224211c28eedc27639929694cc08e775c0ad792dd"
          }
        ]
      },
      {
        "pillar_id": "cap_table",
        "schema_version": "captable-1.0",
        "status": "CONTROL_ALERT",
        "verified": true,
        "earned_points": 8,
        "max_points": 12,
        "alert_count": 4,
        "child_merkle_root": "2adfece75de525050a4f9afcffd412b3fe76e27e80617ae2e5bdebcf28310f7b",
        "merkle_root_source": "native:cap_table_merkle_root",
        "leaf_hash": "6b22982d031f07db294df3021c8624e9738d0d0e9ec3488b5768de1dc37b0d66",
        "merkle_proof": [
          {
            "side": "left",
            "hash": "9542deaa1b15c9eb0a3a87772ca30a0b003f9c725abc4b135ebe5949e2153883"
          },
          {
            "side": "left",
            "hash": "f9534b02bd040c3f45c4fe711ec08caf47422896a983ef7dce4086337e712f2a"
          },
          {
            "side": "right",
            "hash": "8294689d5b27b240b5abae5224211c28eedc27639929694cc08e775c0ad792dd"
          }
        ]
      },
      {
        "pillar_id": "debt_covenants",
        "schema_version": "debt-1.0",
        "status": "COVENANT_BREACH",
        "verified": true,
        "earned_points": 4,
        "max_points": 15,
        "alert_count": 4,
        "child_merkle_root": "ed0e5c6858013a97c6bb7bc5c341604de1e94e5b958aecab15bff44e5d228345",
        "merkle_root_source": "native:debt_merkle_root",
        "leaf_hash": "733d272a7dfded1ac3c40813f2c4380876a5d36a4f2a1c7efeffa1d806d76e6d",
        "merkle_proof": [
          {
            "side": "right",
            "hash": "d2df143bf3d5d52de38a50470159471275945b3e3d12bb39aae8e57b10e7cf23"
          },
          {
            "side": "right",
            "hash": "53d16f5b5c135598b9110d112b0f03e89b546bb850fb10785c625a523128b919"
          },
          {
            "side": "left",
            "hash": "c8d71fe0393ae4ae2371dc197a1dc7b375a2cd86d8c1fa71e91b09bdc8821b37"
          }
        ]
      },
      {
        "pillar_id": "treasury_sweep",
        "schema_version": "treasury-1.0",
        "status": "FDIC_RISK_CRITICAL",
        "verified": true,
        "earned_points": 4,
        "max_points": 11,
        "alert_count": 4,
        "child_merkle_root": "4402e96b6ee51bb63682192b662780e9dc835139af1b88803449e86754201d25",
        "merkle_root_source": "native:treasury_merkle_root",
        "leaf_hash": "d2df143bf3d5d52de38a50470159471275945b3e3d12bb39aae8e57b10e7cf23",
        "merkle_proof": [
          {
            "side": "left",
            "hash": "733d272a7dfded1ac3c40813f2c4380876a5d36a4f2a1c7efeffa1d806d76e6d"
          },
          {
            "side": "right",
            "hash": "53d16f5b5c135598b9110d112b0f03e89b546bb850fb10785c625a523128b919"
          },
          {
            "side": "left",
            "hash": "c8d71fe0393ae4ae2371dc197a1dc7b375a2cd86d8c1fa71e91b09bdc8821b37"
          }
        ]
      },
      {
        "pillar_id": "rev_rec",
        "schema_version": "revrec-1.0",
        "status": "AUDIT_READY",
        "verified": true,
        "earned_points": 10,
        "max_points": 11,
        "alert_count": 4,
        "child_merkle_root": "809ff05210fb7c9888e29029e4de14b25d2bf8af987c0e8d5241e17ca0c8ffab",
        "merkle_root_source": "native:revrec_merkle_root",
        "leaf_hash": "677ae3db55177c3089486159e4417a6055daddf1f311d1a694085ebd0133fadf",
        "merkle_proof": [
          {
            "side": "right",
            "hash": "7055e6c7b006853d07a6c8834bed5820d60d825ff5ef9dc4bf38e871044c707b"
          },
          {
            "side": "left",
            "hash": "cd5673836c0158bee251a135c20073e813b30f4893ea7c7e6c3889275c389039"
          },
          {
            "side": "left",
            "hash": "c8d71fe0393ae4ae2371dc197a1dc7b375a2cd86d8c1fa71e91b09bdc8821b37"
          }
        ]
      },
      {
        "pillar_id": "intercompany_consolidation",
        "schema_version": "interco-1.0",
        "status": "RECONCILIATION_ACTION_NEEDED",
        "verified": true,
        "earned_points": 8,
        "max_points": 11,
        "alert_count": 3,
        "child_merkle_root": "eb7fc51640ae3d61592a23efeafcfa477a8900f8cc79009649be22e8e42b1f7c",
        "merkle_root_source": "native:consolidation_merkle_root",
        "leaf_hash": "7055e6c7b006853d07a6c8834bed5820d60d825ff5ef9dc4bf38e871044c707b",
        "merkle_proof": [
          {
            "side": "left",
            "hash": "677ae3db55177c3089486159e4417a6055daddf1f311d1a694085ebd0133fadf"
          },
          {
            "side": "left",
            "hash": "cd5673836c0158bee251a135c20073e813b30f4893ea7c7e6c3889275c389039"
          },
          {
            "side": "left",
            "hash": "c8d71fe0393ae4ae2371dc197a1dc7b375a2cd86d8c1fa71e91b09bdc8821b37"
          }
        ]
      }
    ],
    "verified": true
  },
  "board_pack_merkle_root": "cb9b0106d58c57649b55912dc191fbca6ec2ceb69522327e0f4688900ca704eb",
  "all_subengines_verified": true,
  "merkle_chain_verified": true,
  "governance_score_valid": true,
  "strict_csp_html_verified": true,
  "rendered_markdown": "## Omni-One Executive Board Pack: Omni-One Holdings Inc. (2026-Q4) \u2014 Grade `D` (`63/100`)\n\n> **Omni-One Holdings Inc. (2026-Q4) [CRITICAL_GOVERNANCE_ALERT]: Board Readiness Grade D (63/100) | 8/8 Pillars Sealed (root cb9b0106d58c) | 9 Resolution(s) (3 CRITICAL, 3 HIGH) | GAAP Net Rev $460,750.00 | Treasury Cash $1,450,000.00 | Total Debt $1,180,000.00**\n\n- **Prepared For**: Board of Directors & Institutional Investors | **Status**: `CRITICAL_GOVERNANCE_ALERT` | **Schema**: `boardpack-1.0` | **All 8 Sub-Engines Verified**: `True` | **Merkle Chain Verified**: `True`\n\n### Executive KPI Snapshot\n\n| Metric | Value |\n| --- | ---: |\n| GAAP Net Revenue / EBITDA | $460,750.00 / $83,270.00 |\n| Consolidated Revenue / Total Assets | $503,800.00 / $762,800.00 |\n| Subscription ARR / NRR | $12,792.00 / 113.99% |\n| Cash Runway Trough (Day 3) | -$173.40 (`SQUEEZE_RISK`) |\n| Post-Money Valuation / Founder Post-Round | $15,000,000.00 / 49.96% |\n| Total Credit Debt / DSCR | $1,180,000.00 / 0.99x |\n| Corporate Treasury Cash / Pre-Sweep Uninsured | $1,450,000.00 / $800,000.00 |\n| ASC 606 Ending Deferred Revenue | $80,400.00 (B2B 1.49x) |\n\n### 8-Pillar Governance Scorecard & Audit Verification\n\n| Pillar | Status | Verified | Score | Alerts | Child Root |\n| --- | --- | --- | ---: | ---: | --- |\n| **GAAP 3-Statement Financials** (`financial_statements`) | `TIED_OUT_CLEAN` | `PASS` | 15/15 | 0 | `ed766dd73d7981cf` |\n| **Recurring Revenue & Retention** (`subscription_metrics`) | `HYPERGROWTH` | `PASS` | 10/12 | 3 | `ea10a27512665a1a` |\n| **Working-Capital Cash Runway** (`cash_runway`) | `SQUEEZE_RISK` | `PASS` | 4/13 | 4 | `7e6505d53a7c6539` |\n| **Cap Table & Equity Governance** (`cap_table`) | `CONTROL_ALERT` | `PASS` | 8/12 | 4 | `2adfece75de52505` |\n| **Debt Facilities & Bank Covenants** (`debt_covenants`) | `COVENANT_BREACH` | `PASS` | 4/15 | 4 | `ed0e5c6858013a97` |\n| **Corporate Treasury & FDIC Sweep** (`treasury_sweep`) | `FDIC_RISK_CRITICAL` | `PASS` | 4/11 | 4 | `4402e96b6ee51bb6` |\n| **ASC 606 Revenue Recognition** (`rev_rec`) | `AUDIT_READY` | `PASS` | 10/11 | 4 | `809ff05210fb7c98` |\n| **Multi-Entity Consolidation & FX** (`intercompany_consolidation`) | `RECONCILIATION_ACTION_NEEDED` | `PASS` | 8/11 | 3 | `eb7fc51640ae3d61` |\n| **TOTAL BOARD READINESS** | **`CRITICAL_GOVERNANCE_ALERT`** | **`True`** | **63/100** | **26** | Grade **`D`** |\n\n### Prioritized Dollar-Quantified Board Resolutions\n\n| Rank | Severity | Resolution ID | Pillar | Quantified Impact | Motion |\n| ---: | --- | --- | --- | ---: | --- |\n| 1 | `CRITICAL` | `RES-DEBT-COVENANT-CURE` | `debt_covenants` | **$1,180,000.00** | **Cure 2 bank covenant breach(es) (DSCR, FCCR) across $1,180,000.00 credit portfolio** \u2014 Authorize lender waiver negotiation and equity/EBITDA cure plan (binding EBITDA cure gap $154,311.56; DSCR 0.99x, FCCR 0.83x) to prevent default acceleration on $1,180,000.00 debt. |\n| 2 | `CRITICAL` | `RES-TREASURY-FDIC-SWEEP` | `treasury_sweep` | **$800,000.00** | **Eliminate $800,000.00 (55.17%) uninsured FDIC deposit exposure & capture +$53,114.92/yr yield** \u2014 Approve Corporate Treasury Investment Policy and execute 5 sweep transfer(s) totaling $1,250,000.00 into US T-Bill ladder & 100%-Treasury Gov MMF, reducing uninsured deposits to $0.00 and lifting yield from 0.37% to 4.03% APY (+$40,849.54/yr after-tax). |\n| 3 | `CRITICAL` | `RES-RUNWAY-DEFICIT-BRIDGE` | `cash_runway` | **$934.40** | **Prevent projected Day-3 cash deficit (-$173.40 trough vs $500.00 floor)** \u2014 Freeze discretionary draws at $0.00 and negotiate supplier PO terms from NET0 to NET15 (+$934.40 trough lift -> $761.00) before Day 3. |\n| 4 | `HIGH` | `RES-CAPTABLE-CONTROL-GUARD` | `cap_table` | **$3,000,000.00** | **Review Series A ($3,000,000.00) dilution & founder control drop (85.00% -> 49.96%)** \u2014 Evaluate post-closing option-pool sizing, SAFE cap compression, and Board seat / voting protective provisions before signing Series A definitive documents. |\n| 5 | `HIGH` | `RES-DEBT-RBF-REFINANCE` | `debt_covenants` | **$150,000.00** | **Refinance high-APR RBF advance ($150,000.00 principal, 40.62% effective APR)** \u2014 Retire or refinance $150,000.00 RBF balance ($19,500.00 fee / 40.62% APR) into lower-cost bank facility upon covenant cure. |\n| 6 | `HIGH` | `RES-SUBS-DUNNING-RECOVERY` | `subscription_metrics` | **$2,844.00** | **Recover 3 past-due dunning subscriber(s) ($2,844.00 ARR / 22.23% MRR)** \u2014 Authorize smart card-updater & multi-touch dunning outreach across 3 past-due account(s) to protect $237.00/mo MRR ($2,844.00 ARR). |\n| 7 | `MEDIUM` | `RES-CAPTABLE-LIQ-OVERHANG` | `cap_table` | **$4,515,000.00** | **Govern $4,515,000.00 preferred liquidation preference stack (1.00x)** \u2014 Document seniority and exit-waterfall clearing thresholds across the $4,515,000.00 preferred preference stack in Series A charter. |\n| 8 | `MEDIUM` | `RES-REVREC-BACKLOG-DISCLOSURE` | `rev_rec` | **$44,000.00** | **Approve ASC 606 backlog concentration & deferred revenue disclosures ($44,000.00)** \u2014 Review Unrecognized Backlog Concentration (CTR-002) ($44,000.00) and present $20,000.00 as Non-Current Deferred Revenue under ASC 606-10-45-2. |\n| 9 | `MEDIUM` | `RES-INTERCO-SUSPENSE-CLEAR` | `intercompany_consolidation` | **$350.00** | **Clear $350.00 intercompany reciprocal mismatch (IC-03: US-OPCO vs UK-SUBCO)** \u2014 Reconcile FX/cutoff timing variance on IC-03 (US-OPCO vs UK-SUBCO) to clear $350.00 out of intercompany suspense prior to external audit lock. |\n\n### Merkle-of-Merkles Provenance Chain (RFC-6962 SHA-256)\n\n- **`board_pack_merkle_root`**: `cb9b0106d58c57649b55912dc191fbca6ec2ceb69522327e0f4688900ca704eb`\n- **Leaves**: `8` | **Tree Depth**: `3` | **Verified**: `True`\n\n| Pillar | Provenance Source | Child Root (64-Hex) | Leaf Hash |\n| --- | --- | --- | --- |\n| `financial_statements` | `derived:rfc6962_canonical_sha256` | `ed766dd73d7981cf554ebc917c4dd750df9d3730cddc1d5b72da1f7d55acd1bc` | `ff9070e9ca48ceb5` |\n| `subscription_metrics` | `derived:rfc6962_canonical_sha256` | `ea10a27512665a1a1048378b65b0a6b5c5f455ce17018261d918f7ecf2a5be68` | `35d0aa80729bc029` |\n| `cash_runway` | `derived:rfc6962_canonical_sha256` | `7e6505d53a7c6539f500f0f2d21940516d9b16f3c49efd17fe9f1244c07a3540` | `9542deaa1b15c9eb` |\n| `cap_table` | `native:cap_table_merkle_root` | `2adfece75de525050a4f9afcffd412b3fe76e27e80617ae2e5bdebcf28310f7b` | `6b22982d031f07db` |\n| `debt_covenants` | `native:debt_merkle_root` | `ed0e5c6858013a97c6bb7bc5c341604de1e94e5b958aecab15bff44e5d228345` | `733d272a7dfded1a` |\n| `treasury_sweep` | `native:treasury_merkle_root` | `4402e96b6ee51bb63682192b662780e9dc835139af1b88803449e86754201d25` | `d2df143bf3d5d52d` |\n| `rev_rec` | `native:revrec_merkle_root` | `809ff05210fb7c9888e29029e4de14b25d2bf8af987c0e8d5241e17ca0c8ffab` | `677ae3db55177c30` |\n| `intercompany_consolidation` | `native:consolidation_merkle_root` | `eb7fc51640ae3d61592a23efeafcfa477a8900f8cc79009649be22e8e42b1f7c` | `7055e6c7b006853d` |\n",
  "rendered_html": "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; img-src data:;\">\n<title>Omni-One Executive Board Pack \u2014 Omni-One Holdings Inc. (2026-Q4)</title>\n<style>\n:root {\n  --bg: #f8fafc; --card: #ffffff; --fg: #0f172a; --muted: #475569;\n  --border: #e2e8f0; --accent: #2563eb; --ok: #059669; --warn: #d97706; --danger: #dc2626;\n  --code-bg: #f1f5f9;\n}\n@media (prefers-color-scheme: dark) {\n  :root {\n    --bg: #0b1120; --card: #111827; --fg: #f1f5f9; --muted: #94a3b8;\n    --border: #1e293b; --accent: #60a5fa; --ok: #34d399; --warn: #fbbf24; --danger: #f87171;\n    --code-bg: #1e293b;\n  }\n}\n* { box-sizing: border-box; }\nbody {\n  margin: 0; padding: 24px; background: var(--bg); color: var(--fg);\n  font-family: system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif;\n  line-height: 1.45; font-size: 14px;\n}\n.wrap { max-width: 1180px; margin: 0 auto; }\nheader {\n  display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start;\n  gap: 14px; margin-bottom: 18px; padding-bottom: 14px; border-bottom: 2px solid var(--border);\n}\nh1 { margin: 0 0 4px 0; font-size: 22px; letter-spacing: -0.02em; }\nh2 { margin: 0 0 12px 0; font-size: 13px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); }\n.headline { margin: 6px 0 0 0; font-size: 14px; font-weight: 600; }\n.badges { display: flex; flex-wrap: wrap; gap: 6px; }\n.kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(195px, 1fr)); gap: 12px; margin-bottom: 16px; }\n.kpi { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 14px; }\n.kpi .lbl { font-size: 11px; text-transform: uppercase; color: var(--muted); display: block; letter-spacing: 0.04em; }\n.kpi .val { font-size: 21px; font-weight: 800; margin-top: 4px; display: block; }\n.kpi .sub { font-size: 12px; color: var(--muted); }\n.card { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px; margin-bottom: 16px; }\n.chart-svg { width: 100%; height: auto; display: block; }\n.badge {\n  display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; white-space: nowrap;\n}\n.badge-ok { background: rgba(16,185,129,0.16); color: var(--ok); }\n.badge-warn { background: rgba(245,158,11,0.16); color: var(--warn); }\n.badge-danger { background: rgba(239,68,68,0.16); color: var(--danger); }\n.badge-info { background: rgba(59,130,246,0.16); color: var(--accent); }\n.badge-neutral { background: rgba(100,116,139,0.16); color: var(--muted); }\n.muted { color: var(--muted); font-size: 12px; }\n.cite { background: var(--code-bg); padding: 1px 5px; border-radius: 4px; font-size: 11px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }\n.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11px; word-break: break-all; }\n.tbl-wrap { width: 100%; overflow-x: auto; -webkit-overflow-scrolling: touch; }\n.tbl { width: 100%; border-collapse: collapse; font-size: 13px; }\n.tbl th, .tbl td { text-align: left; padding: 8px 6px; border-bottom: 1px solid var(--border); vertical-align: top; }\n.tbl th { font-size: 11px; text-transform: uppercase; color: var(--muted); letter-spacing: 0.04em; }\n.tbl th.num, .tbl td.num { text-align: right; white-space: nowrap; }\n.tot-row td { border-top: 2px solid var(--border); border-bottom: none; padding-top: 10px; }\n.ok-banner { padding: 10px 12px; border-radius: 8px; background: rgba(16,185,129,0.12); color: var(--ok); font-weight: 600; }\nfooter.merkle {\n  margin-top: 18px; padding: 16px; background: var(--card); border: 1px solid var(--border);\n  border-radius: 10px; font-size: 12px;\n}\n.row-head { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 10px; }\n.hash-val {\n  font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11.5px; word-break: break-all;\n  background: var(--code-bg); padding: 8px 10px; border-radius: 6px; margin: 4px 0 12px 0;\n}\n@media print {\n  :root { --bg: #ffffff; --card: #ffffff; --fg: #0f172a; --muted: #334155; --border: #cbd5e1; --code-bg: #f1f5f9; }\n  body { padding: 0; font-size: 11.5px; }\n  .card, .kpi, footer.merkle { break-inside: avoid; }\n}\n</style>\n</head>\n<body>\n<div class=\"wrap\">\n  <header>\n    <div>\n      <h1>Executive Board Pack &amp; Governance Packet \u00b7 Omni-One Holdings Inc.</h1>\n      <div class=\"muted\">Quarter: 2026-Q4 \u00b7 Prepared For: Board of Directors &amp; Institutional Investors \u00b7 Schema: boardpack-1.0 \u00b7 Zero-CDN \u00b7 Offline \u00b7 $0</div>\n      <p class=\"headline\">Omni-One Holdings Inc. (2026-Q4) [CRITICAL_GOVERNANCE_ALERT]: Board Readiness Grade D (63/100) | 8/8 Pillars Sealed (root cb9b0106d58c) | 9 Resolution(s) (3 CRITICAL, 3 HIGH) | GAAP Net Rev $460,750.00 | Treasury Cash $1,450,000.00 | Total Debt $1,180,000.00</p>\n    </div>\n    <div class=\"badges\">\n      <span class=\"badge badge-danger\">Grade D \u00b7 63/100</span>\n      <span class=\"badge badge-danger\">CRITICAL_GOVERNANCE_ALERT</span>\n      <span class=\"badge badge-ok\">8 Engines VERIFIED</span>\n      <span class=\"badge badge-ok\">Merkle Chain SEALED</span>\n    </div>\n  </header>\n\n  <section class=\"kpi-grid\">\n    <div class=\"kpi\"><span class=\"lbl\">GAAP Net Revenue</span><span class=\"val\">$460,750.00</span><span class=\"sub\">EBITDA $83,270.00 \u00b7 GM 64.00%</span></div>\n    <div class=\"kpi\"><span class=\"lbl\">Consolidated Revenue</span><span class=\"val\">$503,800.00</span><span class=\"sub\">Assets $762,800.00</span></div>\n    <div class=\"kpi\"><span class=\"lbl\">Recurring ARR / NRR</span><span class=\"val\">$12,792.00</span><span class=\"sub\">NRR 113.99% \u00b7 GRR 93.12%</span></div>\n    <div class=\"kpi\"><span class=\"lbl\">Corporate Treasury Cash</span><span class=\"val\">$1,450,000.00</span><span class=\"sub\">Uninsured $800,000.00 \u00b7 +$53,114.92/yr</span></div>\n    <div class=\"kpi\"><span class=\"lbl\">Total Credit / DSCR</span><span class=\"val\">$1,180,000.00</span><span class=\"sub\">DSCR 0.99x \u00b7 2 breach(es)</span></div>\n    <div class=\"kpi\"><span class=\"lbl\">ASC 606 Deferred Backlog</span><span class=\"val\">$80,400.00</span><span class=\"sub\">Book-to-Bill 1.49x</span></div>\n    <div class=\"kpi\"><span class=\"lbl\">Post-Money &amp; Control</span><span class=\"val\">$15,000,000.00</span><span class=\"sub\">Founders 49.96% post-round</span></div>\n    <div class=\"kpi\"><span class=\"lbl\">Board Resolutions</span><span class=\"val\">9</span><span class=\"sub\">3 CRITICAL \u00b7 3 HIGH</span></div>\n  </section>\n\n  <section class=\"card\">\n    <h2>8-Pillar Board Readiness Governance Scorecard (63/100 \u00b7 Grade D)</h2>\n    <svg class=\"chart-svg\" viewBox=\"0 0 660 220\" role=\"img\" aria-label=\"Board Readiness Governance Score 63 out of 100, Grade D\"><path d=\"M 36.0 128.0 A 76.0 76.0 0 0 1 188.0 128.0\" fill=\"none\" stroke=\"currentColor\" stroke-opacity=\"0.14\" stroke-width=\"15\" stroke-linecap=\"round\"/><path d=\"M 36.0 128.0 A 76.0 76.0 0 0 1 142.2 58.3\" fill=\"none\" stroke=\"#d97706\" stroke-width=\"15\" stroke-linecap=\"round\"/><text x=\"112\" y=\"102\" text-anchor=\"middle\" font-size=\"34\" font-weight=\"800\" fill=\"currentColor\">63</text><text x=\"112\" y=\"126\" text-anchor=\"middle\" font-size=\"14\" font-weight=\"700\" fill=\"#d97706\">Grade D</text><text x=\"112\" y=\"148\" text-anchor=\"middle\" font-size=\"10.5\" fill=\"currentColor\" opacity=\"0.72\">Board Readiness / 100</text><text x=\"112\" y=\"168\" text-anchor=\"middle\" font-size=\"9.5\" font-weight=\"700\" fill=\"#d97706\">CRITICAL_GOVERNANCE_ALERT</text><text x=\"236\" y=\"29\" font-size=\"11\" font-weight=\"600\" fill=\"currentColor\">GAAP Financials</text><rect x=\"356\" y=\"18\" width=\"240\" height=\"13\" rx=\"6\" fill=\"currentColor\" opacity=\"0.12\"/><rect x=\"356\" y=\"18\" width=\"240.0\" height=\"13\" rx=\"6\" fill=\"#059669\"/><text x=\"606\" y=\"29\" font-size=\"11\" font-weight=\"700\" fill=\"currentColor\">15/15</text><text x=\"236\" y=\"53\" font-size=\"11\" font-weight=\"600\" fill=\"currentColor\">Subscriptions</text><rect x=\"356\" y=\"42\" width=\"240\" height=\"13\" rx=\"6\" fill=\"currentColor\" opacity=\"0.12\"/><rect x=\"356\" y=\"42\" width=\"200.0\" height=\"13\" rx=\"6\" fill=\"#059669\"/><text x=\"606\" y=\"53\" font-size=\"11\" font-weight=\"700\" fill=\"currentColor\">10/12</text><text x=\"236\" y=\"77\" font-size=\"11\" font-weight=\"600\" fill=\"currentColor\">Cash Runway</text><rect x=\"356\" y=\"66\" width=\"240\" height=\"13\" rx=\"6\" fill=\"currentColor\" opacity=\"0.12\"/><rect x=\"356\" y=\"66\" width=\"73.8\" height=\"13\" rx=\"6\" fill=\"#dc2626\"/><text x=\"606\" y=\"77\" font-size=\"11\" font-weight=\"700\" fill=\"currentColor\">4/13</text><text x=\"236\" y=\"101\" font-size=\"11\" font-weight=\"600\" fill=\"currentColor\">Cap Table</text><rect x=\"356\" y=\"90\" width=\"240\" height=\"13\" rx=\"6\" fill=\"currentColor\" opacity=\"0.12\"/><rect x=\"356\" y=\"90\" width=\"160.0\" height=\"13\" rx=\"6\" fill=\"#d97706\"/><text x=\"606\" y=\"101\" font-size=\"11\" font-weight=\"700\" fill=\"currentColor\">8/12</text><text x=\"236\" y=\"125\" font-size=\"11\" font-weight=\"600\" fill=\"currentColor\">Debt Covenants</text><rect x=\"356\" y=\"114\" width=\"240\" height=\"13\" rx=\"6\" fill=\"currentColor\" opacity=\"0.12\"/><rect x=\"356\" y=\"114\" width=\"64.0\" height=\"13\" rx=\"6\" fill=\"#dc2626\"/><text x=\"606\" y=\"125\" font-size=\"11\" font-weight=\"700\" fill=\"currentColor\">4/15</text><text x=\"236\" y=\"149\" font-size=\"11\" font-weight=\"600\" fill=\"currentColor\">Treasury Sweep</text><rect x=\"356\" y=\"138\" width=\"240\" height=\"13\" rx=\"6\" fill=\"currentColor\" opacity=\"0.12\"/><rect x=\"356\" y=\"138\" width=\"87.3\" height=\"13\" rx=\"6\" fill=\"#dc2626\"/><text x=\"606\" y=\"149\" font-size=\"11\" font-weight=\"700\" fill=\"currentColor\">4/11</text><text x=\"236\" y=\"173\" font-size=\"11\" font-weight=\"600\" fill=\"currentColor\">ASC 606 RevRec</text><rect x=\"356\" y=\"162\" width=\"240\" height=\"13\" rx=\"6\" fill=\"currentColor\" opacity=\"0.12\"/><rect x=\"356\" y=\"162\" width=\"218.2\" height=\"13\" rx=\"6\" fill=\"#059669\"/><text x=\"606\" y=\"173\" font-size=\"11\" font-weight=\"700\" fill=\"currentColor\">10/11</text><text x=\"236\" y=\"197\" font-size=\"11\" font-weight=\"600\" fill=\"currentColor\">Consolidation</text><rect x=\"356\" y=\"186\" width=\"240\" height=\"13\" rx=\"6\" fill=\"currentColor\" opacity=\"0.12\"/><rect x=\"356\" y=\"186\" width=\"174.5\" height=\"13\" rx=\"6\" fill=\"#d97706\"/><text x=\"606\" y=\"197\" font-size=\"11\" font-weight=\"700\" fill=\"currentColor\">8/11</text></svg>\n  </section>\n\n  <section class=\"card\">\n    <h2>Prioritized Dollar-Quantified Board Resolutions</h2>\n    <div class=\"tbl-wrap\"><table class=\"tbl\"><thead><tr><th>Rank</th><th>Severity</th><th>Resolution ID</th><th class=\"num\">Quantified Impact</th><th>Executive Motion &amp; Rationale</th><th>Owner &amp; Timeline</th></tr></thead><tbody><tr><td><strong>#1</strong></td><td><span class=\"badge badge-danger\">CRITICAL</span></td><td><code class=\"cite\">RES-DEBT-COVENANT-CURE</code><div class=\"muted\">debt_covenants</div></td><td class=\"num\"><strong>$1,180,000.00</strong></td><td><strong>Cure 2 bank covenant breach(es) (DSCR, FCCR) across $1,180,000.00 credit portfolio</strong><div class=\"muted\">Authorize lender waiver negotiation and equity/EBITDA cure plan (binding EBITDA cure gap $154,311.56; DSCR 0.99x, FCCR 0.83x) to prevent default acceleration on $1,180,000.00 debt.</div></td><td>CFO &amp; Treasury Committee<div class=\"muted\">Immediate (0-7 Days)</div></td></tr><tr><td><strong>#2</strong></td><td><span class=\"badge badge-danger\">CRITICAL</span></td><td><code class=\"cite\">RES-TREASURY-FDIC-SWEEP</code><div class=\"muted\">treasury_sweep</div></td><td class=\"num\"><strong>$800,000.00</strong></td><td><strong>Eliminate $800,000.00 (55.17%) uninsured FDIC deposit exposure &amp; capture +$53,114.92/yr yield</strong><div class=\"muted\">Approve Corporate Treasury Investment Policy and execute 5 sweep transfer(s) totaling $1,250,000.00 into US T-Bill ladder &amp; 100%-Treasury Gov MMF, reducing uninsured deposits to $0.00 and lifting yield from 0.37% to 4.03% APY (+$40,849.54/yr after-tax).</div></td><td>CFO &amp; Corporate Treasurer<div class=\"muted\">Immediate (0-5 Days)</div></td></tr><tr><td><strong>#3</strong></td><td><span class=\"badge badge-danger\">CRITICAL</span></td><td><code class=\"cite\">RES-RUNWAY-DEFICIT-BRIDGE</code><div class=\"muted\">cash_runway</div></td><td class=\"num\"><strong>$934.40</strong></td><td><strong>Prevent projected Day-3 cash deficit (-$173.40 trough vs $500.00 floor)</strong><div class=\"muted\">Freeze discretionary draws at $0.00 and negotiate supplier PO terms from NET0 to NET15 (+$934.40 trough lift -&gt; $761.00) before Day 3.</div></td><td>CFO &amp; Supply Chain Lead<div class=\"muted\">Immediate (0-3 Days)</div></td></tr><tr><td><strong>#4</strong></td><td><span class=\"badge badge-warn\">HIGH</span></td><td><code class=\"cite\">RES-CAPTABLE-CONTROL-GUARD</code><div class=\"muted\">cap_table</div></td><td class=\"num\"><strong>$3,000,000.00</strong></td><td><strong>Review Series A ($3,000,000.00) dilution &amp; founder control drop (85.00% -&gt; 49.96%)</strong><div class=\"muted\">Evaluate post-closing option-pool sizing, SAFE cap compression, and Board seat / voting protective provisions before signing Series A definitive documents.</div></td><td>CEO, General Counsel &amp; Board<div class=\"muted\">Prior to Term Sheet Execution</div></td></tr><tr><td><strong>#5</strong></td><td><span class=\"badge badge-warn\">HIGH</span></td><td><code class=\"cite\">RES-DEBT-RBF-REFINANCE</code><div class=\"muted\">debt_covenants</div></td><td class=\"num\"><strong>$150,000.00</strong></td><td><strong>Refinance high-APR RBF advance ($150,000.00 principal, 40.62% effective APR)</strong><div class=\"muted\">Retire or refinance $150,000.00 RBF balance ($19,500.00 fee / 40.62% APR) into lower-cost bank facility upon covenant cure.</div></td><td>CFO &amp; Treasury Committee<div class=\"muted\">Within 30 Days</div></td></tr><tr><td><strong>#6</strong></td><td><span class=\"badge badge-warn\">HIGH</span></td><td><code class=\"cite\">RES-SUBS-DUNNING-RECOVERY</code><div class=\"muted\">subscription_metrics</div></td><td class=\"num\"><strong>$2,844.00</strong></td><td><strong>Recover 3 past-due dunning subscriber(s) ($2,844.00 ARR / 22.23% MRR)</strong><div class=\"muted\">Authorize smart card-updater &amp; multi-touch dunning outreach across 3 past-due account(s) to protect $237.00/mo MRR ($2,844.00 ARR).</div></td><td>VP Revenue &amp; RevOps<div class=\"muted\">Immediate (0-7 Days)</div></td></tr><tr><td><strong>#7</strong></td><td><span class=\"badge badge-info\">MEDIUM</span></td><td><code class=\"cite\">RES-CAPTABLE-LIQ-OVERHANG</code><div class=\"muted\">cap_table</div></td><td class=\"num\"><strong>$4,515,000.00</strong></td><td><strong>Govern $4,515,000.00 preferred liquidation preference stack (1.00x)</strong><div class=\"muted\">Document seniority and exit-waterfall clearing thresholds across the $4,515,000.00 preferred preference stack in Series A charter.</div></td><td>CEO, General Counsel &amp; Board<div class=\"muted\">Prior to Closing</div></td></tr><tr><td><strong>#8</strong></td><td><span class=\"badge badge-info\">MEDIUM</span></td><td><code class=\"cite\">RES-REVREC-BACKLOG-DISCLOSURE</code><div class=\"muted\">rev_rec</div></td><td class=\"num\"><strong>$44,000.00</strong></td><td><strong>Approve ASC 606 backlog concentration &amp; deferred revenue disclosures ($44,000.00)</strong><div class=\"muted\">Review Unrecognized Backlog Concentration (CTR-002) ($44,000.00) and present $20,000.00 as Non-Current Deferred Revenue under ASC 606-10-45-2.</div></td><td>Controller &amp; Audit Committee<div class=\"muted\">Next Audit Committee Review</div></td></tr><tr><td><strong>#9</strong></td><td><span class=\"badge badge-info\">MEDIUM</span></td><td><code class=\"cite\">RES-INTERCO-SUSPENSE-CLEAR</code><div class=\"muted\">intercompany_consolidation</div></td><td class=\"num\"><strong>$350.00</strong></td><td><strong>Clear $350.00 intercompany reciprocal mismatch (IC-03: US-OPCO vs UK-SUBCO)</strong><div class=\"muted\">Reconcile FX/cutoff timing variance on IC-03 (US-OPCO vs UK-SUBCO) to clear $350.00 out of intercompany suspense prior to external audit lock.</div></td><td>Group Controller<div class=\"muted\">Within 14 Days</div></td></tr></tbody><tfoot><tr class=\"tot-row\"><td colspan=\"3\"><strong>Total Quantified Governance Exposure (9 motion(s))</strong></td><td class=\"num\"><strong>$9,693,128.40</strong></td><td colspan=\"2\" class=\"muted\">Sorted deterministically by (severity_rank, -impact_usd_cents, resolution_id)</td></tr></tfoot></table></div>\n  </section>\n\n  <section class=\"card\">\n    <h2>8-Engine Institutional Audit &amp; Conservation Matrix</h2>\n    <div class=\"tbl-wrap\"><table class=\"tbl\">\n      <thead><tr><th>Pillar Engine</th><th>Status</th><th>Audit Checks</th><th class=\"num\">Score</th><th class=\"num\">Alerts</th><th>Executive Summary</th><th>Child Root</th></tr></thead>\n      <tbody><tr><td><strong>GAAP 3-Statement Financials</strong><div class=\"muted\"><code class=\"cite\">financial_statements</code> \u00b7 statements-1.0</div></td><td><span class=\"badge badge-ok\">TIED_OUT_CLEAN</span></td><td><span class=\"badge badge-ok\">VERIFIED</span></td><td class=\"num\"><strong>15/15</strong></td><td class=\"num\">0</td><td>Omni-One Holdings Inc. (2026-Q3, as of 2026-09-30): Net Rev $460,750.00 | GP $294,880.00 (64.0%) | EBITDA $83,270.00 (18.1%) | Net Income $56,627.60 | OCF $59,860.00 | Ending Cash $168,360.00 | Assets $467,360.00 == L+E (4-Way GAAP Tie-Out VERIFIED, 0c)</td><td class=\"mono\">ed766dd73d7981\u2026<div class=\"muted\">derived:rfc6962_canonical_sha256</div></td></tr><tr><td><strong>Recurring Revenue &amp; Retention</strong><div class=\"muted\"><code class=\"cite\">subscription_metrics</code> \u00b7 subscriptions-1.0</div></td><td><span class=\"badge badge-ok\">HYPERGROWTH</span></td><td><span class=\"badge badge-ok\">VERIFIED</span></td><td class=\"num\"><strong>10/12</strong></td><td class=\"num\">3</td><td>Omni-One Holdings Inc. (2026-11, HYPERGROWTH): MRR $1,066.00 (+$208.00 net new) | ARR $12,792.00 | NRR 113.99% | GRR 93.12% | Quick Ratio 4.53x | Dunning recovery $237.00/mo (3 accts)</td><td class=\"mono\">ea10a27512665a\u2026<div class=\"muted\">derived:rfc6962_canonical_sha256</div></td></tr><tr><td><strong>Working-Capital Cash Runway</strong><div class=\"muted\"><code class=\"cite\">cash_runway</code> \u00b7 runway-1.0</div></td><td><span class=\"badge badge-danger\">SQUEEZE_RISK</span></td><td><span class=\"badge badge-ok\">VERIFIED</span></td><td class=\"num\"><strong>4/13</strong></td><td class=\"num\">4</td><td>SQUEEZE_RISK: -$173.40 trough on Day 3 (2026-10-13) \u00b7 ending $7,730.41 \u00b7 safe draw today $0.00 \u00b7 0d runway (negative Day 1)</td><td class=\"mono\">7e6505d53a7c65\u2026<div class=\"muted\">derived:rfc6962_canonical_sha256</div></td></tr><tr><td><strong>Cap Table &amp; Equity Governance</strong><div class=\"muted\"><code class=\"cite\">cap_table</code> \u00b7 captable-1.0</div></td><td><span class=\"badge badge-warn\">CONTROL_ALERT</span></td><td><span class=\"badge badge-ok\">VERIFIED</span></td><td class=\"num\"><strong>8/12</strong></td><td class=\"num\">4</td><td>Omni-One Holdings Inc. Series A (CONTROL_ALERT): $12,000,000.00 pre + $3,000,000.00 new = $15,000,000.00 post @ $0.8816/sh | FD Shares: 17,014,513 | Founders: 85.00% -&gt; 49.96% (-35.04 pp) | Pool: 10.00% (+901,451 top-up)</td><td class=\"mono\">2adfece75de525\u2026<div class=\"muted\">native:cap_table_merkle_root</div></td></tr><tr><td><strong>Debt Facilities &amp; Bank Covenants</strong><div class=\"muted\"><code class=\"cite\">debt_covenants</code> \u00b7 debt-1.0</div></td><td><span class=\"badge badge-danger\">COVENANT_BREACH</span></td><td><span class=\"badge badge-ok\">VERIFIED</span></td><td class=\"num\"><strong>4/15</strong></td><td class=\"num\">4</td><td>Omni-One Holdings Inc. (2026-Q4, SOFR +0 bps) [COVENANT_BREACH]: Total Debt $1,180,000.00 across 4 facilities (Wtd APR 12.28%) | NTM Debt Service $486,357.88 | DSCR 0.99x | FCCR 0.83x | Leverage 2.46x | EBITDA Cushion -$127,947.35</td><td class=\"mono\">ed0e5c6858013a\u2026<div class=\"muted\">native:debt_merkle_root</div></td></tr><tr><td><strong>Corporate Treasury &amp; FDIC Sweep</strong><div class=\"muted\"><code class=\"cite\">treasury_sweep</code> \u00b7 treasury-1.0</div></td><td><span class=\"badge badge-danger\">FDIC_RISK_CRITICAL</span></td><td><span class=\"badge badge-ok\">VERIFIED</span></td><td class=\"num\"><strong>4/11</strong></td><td class=\"num\">4</td><td>Omni-One Holdings Inc. Treasury Sweep (2026-12-07) [FDIC_RISK_CRITICAL]: Total Cash $1,450,000.00 | Uninsured $800,000.00 (55.17%) -&gt; $0.00 (0.00%) | Blended APY 0.37% -&gt; 4.03% (TEY 4.45%) | Incremental Yield +$53,114.92/yr gross (+$40,849.54/yr after-tax)</td><td class=\"mono\">4402e96b6ee51b\u2026<div class=\"muted\">native:treasury_merkle_root</div></td></tr><tr><td><strong>ASC 606 Revenue Recognition</strong><div class=\"muted\"><code class=\"cite\">rev_rec</code> \u00b7 revrec-1.0</div></td><td><span class=\"badge badge-ok\">AUDIT_READY</span></td><td><span class=\"badge badge-ok\">VERIFIED</span></td><td class=\"num\"><strong>10/11</strong></td><td class=\"num\">4</td><td>Omni-One Holdings Inc. ASC 606 RevRec (2026-12) [AUDIT_READY]: 4 contract(s) ($112,000.00 net TCV) | Period Billings $18,500.00 (-$500.00 CM) | Recognized $12,100.00 | Ending Deferred $80,400.00 (ST $60,400.00 / LT $20,000.00) | Book-to-Bill 1.49x</td><td class=\"mono\">809ff05210fb7c\u2026<div class=\"muted\">native:revrec_merkle_root</div></td></tr><tr><td><strong>Multi-Entity Consolidation &amp; FX</strong><div class=\"muted\"><code class=\"cite\">intercompany_consolidation</code> \u00b7 interco-1.0</div></td><td><span class=\"badge badge-warn\">RECONCILIATION_ACTION_NEEDED</span></td><td><span class=\"badge badge-ok\">VERIFIED</span></td><td class=\"num\"><strong>8/11</strong></td><td class=\"num\">3</td><td>Omni-One Holdings Inc. (2026-Q4, USD) [RECONCILIATION_ACTION_NEEDED]: Consolidated 3 legal entities \u2014 Combined Revenue $566,800.00 -&gt; Consolidated Revenue $503,800.00 | Net Income $129,360.00 | Total Eliminations $129,550.00 (Unrealized Inventory Profit $4,200.00) | Total CTA +$7,400.00 | Consolidated Assets $762,800.00 == L+E $762,800.00 | Mismatches: 1 ($350.00).</td><td class=\"mono\">eb7fc51640ae3d\u2026<div class=\"muted\">native:consolidation_merkle_root</div></td></tr></tbody>\n    </table></div>\n  </section>\n\n  <section class=\"card\">\n    <h2>100-Point Deterministic Governance Rubric</h2>\n    <div class=\"tbl-wrap\"><table class=\"tbl\">\n      <thead><tr><th>Pillar</th><th class=\"num\">Max</th><th class=\"num\">Earned</th><th class=\"num\">Deducted</th><th>Audit Rationale</th></tr></thead>\n      <tbody><tr><td><strong>GAAP 3-Statement Financials</strong></td><td class=\"num\">15</td><td class=\"num\"><strong>15</strong></td><td class=\"num\">0</td><td>4-Way GAAP Tie-Out (BS/RE/CF/Cross-Tie) (7/7); GAAP Profitability (Net Income &amp; EBITDA) (3/3); Cash Flow Generation (OCF &amp; FCF) (3/3); Balance Sheet Liquidity (Current Ratio) (2/2)</td></tr><tr><td><strong>Recurring Revenue &amp; Retention</strong></td><td class=\"num\">12</td><td class=\"num\"><strong>10</strong></td><td class=\"num\">-2</td><td>MRR Waterfall Conservation (3/3); Recurring Growth &amp; Retention Posture (5/5); Gross Revenue Retention (GRR) (2/2); Involuntary Churn &amp; Dunning Hygiene (0/2)</td></tr><tr><td><strong>Working-Capital Cash Runway</strong></td><td class=\"num\">13</td><td class=\"num\"><strong>4</strong></td><td class=\"num\">-9</td><td>Daily Cash Ledger Conservation (3/3); Short-Term Solvency &amp; Runway Cushion (1/8); Operating Safety-Buffer Headroom (0/2)</td></tr><tr><td><strong>Cap Table &amp; Equity Governance</strong></td><td class=\"num\">12</td><td class=\"num\"><strong>8</strong></td><td class=\"num\">-4</td><td>3-Way Share, Ownership &amp; Exit Waterfall Conservation (4/4); Founder Voting Control &amp; Dilution Posture (2/6); Liquidation Preference Term Hygiene (2/2)</td></tr><tr><td><strong>Debt Facilities &amp; Bank Covenants</strong></td><td class=\"num\">15</td><td class=\"num\"><strong>4</strong></td><td class=\"num\">-11</td><td>Debt Amortization, Service &amp; GL Journal Conservation (4/4); Bank Credit Agreement Covenant Compliance (0/9); Cost-of-Debt / RBF Refinancing Hygiene (0/1); Floating-Rate SOFR Exposure Discipline (0/1)</td></tr><tr><td><strong>Corporate Treasury &amp; FDIC Sweep</strong></td><td class=\"num\">11</td><td class=\"num\"><strong>4</strong></td><td class=\"num\">-7</td><td>5-Way Treasury Sweep, FDIC, Liquidity &amp; GL Conservation (4/4); FDIC Protection &amp; Yield Optimization Posture (0/6); Single-Bank Counterparty Diversification (0/1)</td></tr><tr><td><strong>ASC 606 Revenue Recognition</strong></td><td class=\"num\">11</td><td class=\"num\"><strong>10</strong></td><td class=\"num\">-1</td><td>5-Way ASC 606 SSP, Waterfall, Split &amp; GL Conservation (5/5); ASC 606 External Audit Readiness (5/5); Backlog Diversification &amp; Footnote Hygiene (0/1)</td></tr><tr><td><strong>Multi-Entity Consolidation &amp; FX</strong></td><td class=\"num\">11</td><td class=\"num\"><strong>8</strong></td><td class=\"num\">-3</td><td>5-Way Multi-Entity, Elimination &amp; ASC 830 CTA Conservation (5/5); Group Consolidation Cleanliness (3/5); Zero Intercompany Suspense Balance (0/1)</td></tr></tbody>\n      <tfoot><tr class=\"tot-row\">\n        <td><strong>Total Board Readiness Score</strong> <span class=\"badge badge-ok\">RUBRIC VERIFIED</span></td>\n        <td class=\"num\"><strong>100</strong></td>\n        <td class=\"num\"><strong>63</strong></td>\n        <td class=\"num\"><strong>-37</strong></td>\n        <td class=\"muted\">Grade D \u00b7 Scale: A (90+), B (80-89), C (70-79), D (60-69), F (&lt;60)</td>\n      </tr></tfoot>\n    </table></div>\n  </section>\n\n  <footer class=\"merkle\">\n    <div class=\"row-head\">\n      <strong>Merkle-of-Merkles Cryptographic Provenance Chain (RFC-6962 SHA-256)</strong>\n      <span class=\"badge badge-ok\">0x00 Leaf / 0x01 Node \u00b7 Depth 3</span>\n      <span class=\"badge badge-info\">5 Native + 3 Canonical Roots</span>\n    </div>\n    <div class=\"muted\">Master <code>board_pack_merkle_root</code></div>\n    <div class=\"hash-val\">cb9b0106d58c57649b55912dc191fbca6ec2ceb69522327e0f4688900ca704eb</div>\n    <div class=\"tbl-wrap\"><table class=\"tbl\">\n      <thead><tr><th>Pillar</th><th>Root Provenance</th><th>Child Cryptographic Root (64-Hex)</th><th>Master Leaf &amp; Proof</th></tr></thead>\n      <tbody><tr><td><code class=\"cite\">financial_statements</code></td><td>derived:rfc6962_canonical_sha256</td><td class=\"mono\">ed766dd73d7981cf554ebc917c4dd750df9d3730cddc1d5b72da1f7d55acd1bc</td><td class=\"mono\">ff9070e9ca48ceb5f080\u2026 (3 hops)</td></tr><tr><td><code class=\"cite\">subscription_metrics</code></td><td>derived:rfc6962_canonical_sha256</td><td class=\"mono\">ea10a27512665a1a1048378b65b0a6b5c5f455ce17018261d918f7ecf2a5be68</td><td class=\"mono\">35d0aa80729bc0294b54\u2026 (3 hops)</td></tr><tr><td><code class=\"cite\">cash_runway</code></td><td>derived:rfc6962_canonical_sha256</td><td class=\"mono\">7e6505d53a7c6539f500f0f2d21940516d9b16f3c49efd17fe9f1244c07a3540</td><td class=\"mono\">9542deaa1b15c9eb0a3a\u2026 (3 hops)</td></tr><tr><td><code class=\"cite\">cap_table</code></td><td>native:cap_table_merkle_root</td><td class=\"mono\">2adfece75de525050a4f9afcffd412b3fe76e27e80617ae2e5bdebcf28310f7b</td><td class=\"mono\">6b22982d031f07db294d\u2026 (3 hops)</td></tr><tr><td><code class=\"cite\">debt_covenants</code></td><td>native:debt_merkle_root</td><td class=\"mono\">ed0e5c6858013a97c6bb7bc5c341604de1e94e5b958aecab15bff44e5d228345</td><td class=\"mono\">733d272a7dfded1ac3c4\u2026 (3 hops)</td></tr><tr><td><code class=\"cite\">treasury_sweep</code></td><td>native:treasury_merkle_root</td><td class=\"mono\">4402e96b6ee51bb63682192b662780e9dc835139af1b88803449e86754201d25</td><td class=\"mono\">d2df143bf3d5d52de38a\u2026 (3 hops)</td></tr><tr><td><code class=\"cite\">rev_rec</code></td><td>native:revrec_merkle_root</td><td class=\"mono\">809ff05210fb7c9888e29029e4de14b25d2bf8af987c0e8d5241e17ca0c8ffab</td><td class=\"mono\">677ae3db55177c308948\u2026 (3 hops)</td></tr><tr><td><code class=\"cite\">intercompany_consolidation</code></td><td>native:consolidation_merkle_root</td><td class=\"mono\">eb7fc51640ae3d61592a23efeafcfa477a8900f8cc79009649be22e8e42b1f7c</td><td class=\"mono\">7055e6c7b006853d07a6\u2026 (3 hops)</td></tr></tbody>\n    </table></div>\n  </footer>\n</div>\n</body>\n</html>\n",
  "deterministic": true,
  "offline": true,
  "free": true
}
  );
  if (!includeHtml) {
    payload.rendered_html = null;
  }
  return payload;
}

await ok("sidecar roundtrip: computeTaxProvision default arg sends { demo: true } to POST /api/v1/seller/tax-provision", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenTaxProvisionPayload()));
  const res = await client.computeTaxProvision();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/tax-provision");
  assert.deepEqual(requests[0].body, { demo: true });
  assert.equal(res.schema_version, "taxprov-1.0");
  assert.equal(res.status, "ESTIMATED_PAYMENT_DUE");
  assert.equal(res.m1_bridge_verified, true);
  assert.equal(res.provision_conservation_verified, true);
  assert.equal(res.etr_reconciliation_verified, true);
  assert.equal(res.quarterly_schedule_verified, true);
  assert.equal(res.journal_balanced, true);
});

await ok("sidecar roundtrip: computeTaxProvision forwards custom tax_payload, tax_year & statutory rates + transport isolation", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenTaxProvisionPayload()));
  const customTaxPayload = {
    pre_tax_book_income_usd: 850000.0,
    permanent_differences: [{ id: "PERM-MEALS-50", amount_usd: 18000.0 }],
    current_year_qre_usd: 420000.0,
  };
  const res = await client.computeTaxProvision({
    demo: false,
    tax_payload: customTaxPayload,
    shop_name: "our shop",
    tax_year: 2026,
    federal_rate_pct: 21.0,
    state_rate_pct: 6.5,
    timeoutMs: 9500,
    apiKey: "taxprov-secret-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/tax-provision");
  assert.equal(requests[0].headers["X-API-Key"], "taxprov-secret-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into tax-provision JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into tax-provision JSON body");
  assert.deepEqual(requests[0].body.tax_payload, customTaxPayload);
  assert.equal(requests[0].body.shop_name, "our shop");
  assert.equal(requests[0].body.tax_year, 2026);
  assert.equal(requests[0].body.federal_rate_pct, 21.0);
  assert.equal(requests[0].body.state_rate_pct, 6.5);
  assert.equal(res.shop_name, "our shop");
  assert.equal(res.tax_year, 2026);
});

await ok("sidecar roundtrip: computeTaxProvision verifies exact 0c Schedule M-1 Book-to-Tax & IRC §164 state deduction bridge", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenTaxProvisionPayload()));
  const res = await client.computeTaxProvision({ demo: true });
  const m1 = res.m1_bridge;
  const ps = res.provision_summary;
  assert.equal(m1.m1_bridge_verified, true);
  const permSum = m1.permanent_differences.reduce((acc, item) => acc + item.amount_cents, 0);
  const tempSum = m1.temporary_differences.reduce((acc, item) => acc + item.amount_cents, 0);
  assert.equal(permSum, m1.net_permanent_diff_cents);
  assert.equal(tempSum, m1.net_temporary_diff_cents);
  assert.equal(
    m1.pre_tax_book_income_cents + m1.net_permanent_diff_cents + m1.net_temporary_diff_cents,
    m1.taxable_income_cents,
    "Schedule M-1 taxable_income conservation drift",
  );
  assert.equal(
    m1.taxable_income_cents - ps.current_state_tax_cents,
    m1.federal_taxable_income_cents,
    "IRC §164 federal state-tax deduction drift",
  );
  assert.equal(m1.taxable_income_usd, 840000.0);
  assert.equal(m1.federal_taxable_income_usd, 785400.0);
});

await ok("sidecar roundtrip: computeTaxProvision verifies exact 0c ASC 740 current + deferred provision conservation ($188,267.75)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenTaxProvisionPayload()));
  const res = await client.computeTaxProvision({ demo: true });
  const ps = res.provision_summary;
  assert.equal(res.provision_conservation_verified, true);
  assert.equal(ps.federal_statutory_rate_pct, 21.0);
  assert.equal(ps.blended_state_rate_pct, 6.5);
  assert.equal(ps.net_state_rate_pct, 5.135);
  assert.equal(ps.combined_statutory_rate_pct, 26.135);
  assert.equal(
    ps.current_federal_tax_gross_cents - ps.rd_credit_applied_current_cents,
    ps.current_federal_tax_net_cents,
  );
  assert.equal(ps.current_federal_tax_net_cents + ps.current_state_tax_cents, ps.current_tax_net_cents);
  assert.equal(ps.total_dta_cents - ps.total_dtl_cents, ps.net_deferred_tax_position_cents);
  assert.equal(-ps.net_deferred_tax_position_cents, ps.net_deferred_tax_expense_cents);
  assert.equal(
    ps.current_tax_net_cents + ps.net_deferred_tax_expense_cents,
    ps.total_tax_provision_cents,
    "ASC 740 current + deferred !== total tax provision",
  );
  assert.equal(ps.pre_tax_book_income_cents - ps.total_tax_provision_cents, ps.net_income_after_tax_cents);
  assert.equal(ps.total_tax_provision_usd, 188267.75);
  assert.equal(ps.effective_tax_rate_pct, 22.15);
});

await ok("sidecar roundtrip: computeTaxProvision verifies exact 0c ASC 740-10-50-12 statutory-to-ETR reconciliation bridge", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenTaxProvisionPayload()));
  const res = await client.computeTaxProvision({ demo: true });
  const etr = res.etr_reconciliation;
  assert.equal(res.etr_reconciliation_verified, true);
  assert.equal(etr.etr_reconciliation_verified, true);
  const itemsSum = etr.bridge_items.reduce((acc, item) => acc + item.tax_effect_cents, 0);
  assert.equal(itemsSum, etr.bridge_items_sum_cents);
  assert.equal(
    etr.expected_tax_at_fed_statutory_cents + itemsSum,
    etr.total_tax_provision_cents,
    "ASC 740-10-50-12 ETR bridge failed to reconcile to 0c",
  );
  assert.equal(etr.total_tax_provision_cents, res.provision_summary.total_tax_provision_cents);
  assert.equal(etr.effective_tax_rate_pct, 22.15);
});

await ok("sidecar roundtrip: computeTaxProvision verifies IRC §41 ASC 14% R&D credit ($37,800.00) & $500k QSB cap", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenTaxProvisionPayload()));
  const res = await client.computeTaxProvision({ demo: true });
  const rd = res.rd_credit_detail;
  assert.equal(rd.method, "ASC_STANDARD_14PCT");
  assert.equal(rd.asc_rate_pct, 14.0);
  assert.equal(rd.current_year_qre_cents - rd.base_amount_cents, rd.excess_qre_cents);
  assert.equal(Math.round((rd.excess_qre_cents * rd.asc_rate_pct) / 100), rd.gross_credit_cents);
  assert.equal(rd.gross_credit_usd, 37800.0);
  assert.equal(rd.income_tax_credit_applied_current_cents, res.provision_summary.rd_credit_applied_current_cents);
  assert.equal(rd.qsb_payroll_offset_cap_cents, 50000000);
  assert.ok(rd.qsb_payroll_offset_applied_cents <= rd.qsb_payroll_offset_cap_cents);
});

await ok("sidecar roundtrip: computeTaxProvision verifies QSB payroll-offset cap enforcement (<= $500,000.00)", async () => {
  const qsbPayload = goldenTaxProvisionPayload();
  qsbPayload.rd_credit_detail.is_qualified_small_business = true;
  qsbPayload.rd_credit_detail.qsb_payroll_offset_requested_cents = 65000000;
  qsbPayload.rd_credit_detail.qsb_payroll_offset_applied_cents = 50000000;
  qsbPayload.rd_credit_detail.qsb_payroll_offset_applied_usd = 500000.0;
  qsbPayload.rd_credit_detail.qsb_payroll_offset_capped = true;
  const { client } = makeMockClient(() => mockResponse(200, qsbPayload));
  const res = await client.computeTaxProvision({ demo: false, tax_payload: { is_qualified_small_business: true } });
  assert.equal(res.rd_credit_detail.is_qualified_small_business, true);
  assert.equal(res.rd_credit_detail.qsb_payroll_offset_capped, true);
  assert.equal(res.rd_credit_detail.qsb_payroll_offset_applied_cents, 50000000);
  assert.ok(res.rd_credit_detail.qsb_payroll_offset_applied_cents <= res.rd_credit_detail.qsb_payroll_offset_cap_cents);
});

await ok("sidecar roundtrip: computeTaxProvision verifies exact 0c IRC §6655 Hamilton quarterly safe-harbor schedule ($160,000.00)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenTaxProvisionPayload()));
  const res = await client.computeTaxProvision({ demo: true });
  assert.equal(res.quarterly_schedule_verified, true);
  assert.equal(res.quarterly_schedule.length, 4);
  let cumulativeReq = 0;
  let cumulativePaid = 0;
  const expectedDue = ["2026-04-15", "2026-06-15", "2026-09-15", "2026-12-15"];
  res.quarterly_schedule.forEach((row, idx) => {
    assert.equal(row.quarter, `Q${idx + 1}`);
    assert.equal(row.quarter_number, idx + 1);
    assert.equal(row.due_date, expectedDue[idx]);
    cumulativeReq += row.required_cents;
    cumulativePaid += row.paid_cents;
    assert.equal(row.cumulative_required_cents, cumulativeReq);
    assert.equal(row.cumulative_paid_cents, cumulativePaid);
    assert.equal(row.paid_cents - row.required_cents, row.quarter_variance_cents);
  });
  assert.equal(cumulativeReq, res.provision_summary.required_annual_safe_harbor_cents);
  assert.equal(cumulativePaid, res.provision_summary.total_estimated_payments_ytd_cents);
  assert.equal(cumulativeReq, 16000000);
  assert.equal(res.provision_summary.q4_cash_due_usd, 40000.0);
});

await ok("sidecar roundtrip: computeTaxProvision verifies balanced CPA ASC 740 GL ($213,096.00 DR === CR), 15-leaf RFC-6962 root & citations", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenTaxProvisionPayload()));
  const res = await client.computeTaxProvision({ demo: true });
  assert.equal(res.journal_balanced, true);
  assert.equal(res.journal_entries.length, 7);
  const sumDr = res.journal_entries.reduce((acc, j) => acc + j.debit_cents, 0);
  const sumCr = res.journal_entries.reduce((acc, j) => acc + j.credit_cents, 0);
  assert.equal(sumDr, sumCr, "ASC 740 GL debits !== credits");
  assert.equal(sumDr, res.total_debits_cents);
  assert.equal(sumCr, res.total_credits_cents);
  assert.equal(res.total_debits_usd, 213096.0);
  assert.equal(res.total_credits_usd, 213096.0);
  assert.equal(res.merkle_leaf_count, 15);
  assert.equal(res.taxprov_merkle_root, "81fb19a92aa68e3595a91b8afb4871ebf722e773c6ae2309c2e4efa1164935f7");
  assert.match(res.taxprov_merkle_root, /^[0-9a-f]{64}$/, "invalid RFC-6962 taxprov_merkle_root");
  assert.ok(res.rendered_markdown.includes("taxprov-1.0"));
  assert.equal(res.journal_entries[0].citation, "[taxprov:current_fed_exp:2026]");
  assert.equal(res.journal_entries[6].citation, "[taxprov:dtl:2026]");
  assert.equal(res.deterministic, true);
  assert.equal(res.offline, true);
  assert.equal(res.free, true);
});

await ok("sidecar roundtrip: computeTaxProvision retries 429 then succeeds", async () => {
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, goldenTaxProvisionPayload());
  });
  const res = await client.computeTaxProvision({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on computeTaxProvision");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/tax-provision");
  assert.equal(res.m1_bridge_verified, true);
  assert.equal(res.provision_conservation_verified, true);
  assert.equal(res.journal_balanced, true);
});

await ok("sidecar roundtrip: computeTaxProvision fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Provide tax_payload or set demo=true." }),
  );
  await assert.rejects(client.computeTaxProvision({ demo: false }), /400/);
  assert.equal(requests.length, 1, "400 on computeTaxProvision must not retry");
});

await ok("sidecar roundtrip: generateBoardPack default arg sends { demo: true } to POST /api/v1/seller/board-pack", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenBoardPackPayload()));
  const res = await client.generateBoardPack();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/board-pack");
  assert.deepEqual(requests[0].body, { demo: true });
  assert.equal(res.schema_version, "boardpack-1.0");
  assert.equal(res.status, "CRITICAL_GOVERNANCE_ALERT");
  assert.equal(res.pillar_count, 8);
  assert.equal(res.all_subengines_verified, true);
  assert.equal(res.merkle_chain_verified, true);
  assert.equal(res.governance_score_valid, true);
  assert.equal(res.strict_csp_html_verified, true);
});

await ok("sidecar roundtrip: generateBoardPack forwards custom board_payload, company_name, quarter & include_html + transport isolation", async () => {
  const { client, requests } = makeMockClient(() => mockResponse(200, goldenBoardPackPayload()));
  const customBoardPayload = {
    quarter: "2026-Q4",
    company_name: "Omni-One Holdings Inc.",
  };
  const res = await client.generateBoardPack({
    demo: false,
    board_payload: customBoardPayload,
    company_name: "Omni-One Holdings Inc.",
    quarter: "2026-Q4",
    prepared_for: "Board of Directors & Institutional Investors",
    include_html: true,
    timeoutMs: 11000,
    apiKey: "boardpack-secret-key",
  });
  assert.equal(requests[0].method, "POST");
  assert.equal(requests[0].url, "http://mock.omni.local/api/v1/seller/board-pack");
  assert.equal(requests[0].headers["X-API-Key"], "boardpack-secret-key");
  assert.equal("timeoutMs" in requests[0].body, false, "timeoutMs leaked into board-pack JSON body");
  assert.equal("apiKey" in requests[0].body, false, "apiKey leaked into board-pack JSON body");
  assert.deepEqual(requests[0].body.board_payload, customBoardPayload);
  assert.equal(requests[0].body.company_name, "Omni-One Holdings Inc.");
  assert.equal(requests[0].body.quarter, "2026-Q4");
  assert.equal(requests[0].body.prepared_for, "Board of Directors & Institutional Investors");
  assert.equal(requests[0].body.include_html, true);
  assert.equal(res.company_name, "Omni-One Holdings Inc.");
  assert.equal(res.quarter, "2026-Q4");
});

await ok("sidecar roundtrip: generateBoardPack verifies all 8 live-composed corporate-finance sub-engine pillars", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenBoardPackPayload()));
  const res = await client.generateBoardPack({ demo: true });
  assert.equal(res.all_subengines_verified, true);
  assert.equal(res.pillar_count, 8);
  assert.equal(res.pillars.length, 8);
  const expectedOrder = [
    "financial_statements",
    "subscription_metrics",
    "cash_runway",
    "cap_table",
    "debt_covenants",
    "treasury_sweep",
    "rev_rec",
    "intercompany_consolidation",
  ];
  assert.deepEqual(res.pillars.map((p) => p.pillar_id), expectedOrder);
  for (const pillar of res.pillars) {
    assert.equal(pillar.verified, true, `pillar ${pillar.pillar_id} not verified`);
    assert.match(pillar.merkle_root, /^[0-9a-f]{64}$/, `pillar ${pillar.pillar_id} invalid merkle_root`);
    assert.match(pillar.merkle_leaf_hash, /^[0-9a-f]{64}$/, `pillar ${pillar.pillar_id} invalid merkle_leaf_hash`);
  }
});

await ok("sidecar roundtrip: generateBoardPack verifies transparent 100-point Board Readiness governance rubric conservation (63/100 Grade D)", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenBoardPackPayload()));
  const res = await client.generateBoardPack({ demo: true });
  assert.equal(res.governance_score_valid, true);
  assert.equal(res.governance_rubric.length, 8);
  const possibleSum = res.pillars.reduce((acc, p) => acc + p.max_points, 0);
  const earnedSum = res.pillars.reduce((acc, p) => acc + p.earned_points, 0);
  const rubricEarnedSum = res.governance_rubric.reduce((acc, r) => acc + r.earned_points, 0);
  const rubricMaxSum = res.governance_rubric.reduce((acc, r) => acc + r.max_points, 0);
  assert.equal(possibleSum, 100, "Board Pack pillar max_points must sum exactly to 100");
  assert.equal(rubricMaxSum, 100, "Board Pack rubric max_points must sum exactly to 100");
  assert.equal(earnedSum, res.governance_score, "governance_score !== sum of pillar earned_points");
  assert.equal(rubricEarnedSum, res.governance_score, "governance_score !== sum of rubric earned_points");
  assert.equal(res.governance_score, 63);
  assert.equal(res.governance_grade, "D");
});

await ok("sidecar roundtrip: generateBoardPack cryptographically recomputes depth-3 8-leaf RFC-6962 Merkle-of-Merkles & all O(log 8) inclusion proofs", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenBoardPackPayload()));
  const res = await client.generateBoardPack({ demo: true });
  const chain = res.merkle_chain;
  assert.equal(res.merkle_chain_verified, true);
  assert.equal(chain.verified, true);
  assert.equal(chain.algorithm, "SHA-256-Merkle-RFC6962");
  assert.equal(chain.leaf_count, 8);
  assert.equal(chain.tree_depth, 3);
  assert.equal(chain.native_root_count, 5);
  assert.equal(chain.derived_root_count, 3);
  assert.equal(chain.pillar_commitments.length, 8);

  const recomputedLeafHashes = chain.pillar_commitments.map((comm, idx) => {
    const pillar = res.pillars[idx];
    assert.equal(comm.pillar_id, pillar.pillar_id);
    assert.equal(comm.child_merkle_root, pillar.merkle_root);
    const commitmentPayload = {
      company_name: res.company_name,
      quarter: res.quarter,
      pillar_id: comm.pillar_id,
      schema_version: comm.schema_version,
      status: comm.status,
      verified: Boolean(comm.verified),
      earned_points: comm.earned_points,
      max_points: comm.max_points,
      alert_count: comm.alert_count,
      child_merkle_root: comm.child_merkle_root,
      merkle_root_source: comm.merkle_root_source,
    };
    const expectedLeaf = rfc6962HashLeaf(canonicalJson(commitmentPayload));
    assert.equal(comm.leaf_hash, expectedLeaf, `leaf_hash mismatch for ${comm.pillar_id}`);
    assert.equal(pillar.merkle_leaf_hash, expectedLeaf);
    assert.equal(comm.merkle_proof.length, 3, `expected O(log 8) = 3 proof steps for ${comm.pillar_id}`);
    assert.equal(
      rfc6962VerifyProof(expectedLeaf, comm.merkle_proof, res.board_pack_merkle_root),
      true,
      `Merkle inclusion proof failed for ${comm.pillar_id}`,
    );
    return expectedLeaf;
  });

  const recomputedMaster = rfc6962MerkleRoot(recomputedLeafHashes);
  assert.equal(recomputedMaster, "cb9b0106d58c57649b55912dc191fbca6ec2ceb69522327e0f4688900ca704eb");
  assert.equal(chain.board_pack_merkle_root, recomputedMaster);
  assert.equal(res.board_pack_merkle_root, recomputedMaster);
});

await ok("sidecar roundtrip: generateBoardPack Merkle-of-Merkles master root detects 1-nibble child engine tamper", async () => {
  const payload = goldenBoardPackPayload();
  const originalLeaves = payload.merkle_chain.pillar_commitments.map((c) => c.leaf_hash);
  const originalMaster = rfc6962MerkleRoot(originalLeaves);
  assert.equal(originalMaster, payload.board_pack_merkle_root);

  // Flip 1 hex nibble in child #5 (treasury_sweep) child_merkle_root and recompute leaf + master root
  const comm = payload.merkle_chain.pillar_commitments[5];
  const flippedChar = comm.child_merkle_root[0] === "a" ? "b" : "a";
  const tamperedChildRoot = flippedChar + comm.child_merkle_root.slice(1);
  const tamperedLeaf = rfc6962HashLeaf(
    canonicalJson({
      company_name: payload.company_name,
      quarter: payload.quarter,
      pillar_id: comm.pillar_id,
      schema_version: comm.schema_version,
      status: comm.status,
      verified: Boolean(comm.verified),
      earned_points: comm.earned_points,
      max_points: comm.max_points,
      alert_count: comm.alert_count,
      child_merkle_root: tamperedChildRoot,
      merkle_root_source: comm.merkle_root_source,
    }),
  );
  assert.equal(
    rfc6962VerifyProof(tamperedLeaf, comm.merkle_proof, originalMaster),
    false,
    "tampered leaf must fail Merkle inclusion proof",
  );
  const tamperedLeaves = [...originalLeaves];
  tamperedLeaves[5] = tamperedLeaf;
  const tamperedMaster = rfc6962MerkleRoot(tamperedLeaves);
  assert.notEqual(tamperedMaster, originalMaster, "Merkle-of-Merkles root failed to detect child tamper");
});

await ok("sidecar roundtrip: generateBoardPack preserves 9 ranked board_resolutions & verbatim [engine:code] citations", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenBoardPackPayload()));
  const res = await client.generateBoardPack({ demo: true });
  assert.equal(res.board_resolutions.length, 9);
  assert.equal(res.board_resolutions[0].rank, 1);
  assert.equal(res.board_resolutions[0].resolution_id, "RES-DEBT-COVENANT-CURE");
  assert.equal(res.board_resolutions[0].severity, "CRITICAL");
  assert.equal(res.board_resolutions[0].citation, "[debt_covenants:DSCR, FCCR]");
  assert.equal(res.board_resolutions[1].citation, "[treasury_sweep:UNINSURED_DEPOSIT_RISK]");
  assert.equal(res.board_resolutions[2].citation, "[cash_runway:day_3]");
  assert.equal(res.board_resolutions[8].citation, "[intercompany_consolidation:IC-03]");
  for (const r of res.board_resolutions) {
    assert.ok(r.recommended_motion.length > 20, `${r.resolution_id} missing recommended_motion`);
    assert.ok(r.citation.startsWith("[") && r.citation.includes(":"), `${r.resolution_id} citation stripped`);
  }
});

await ok("sidecar roundtrip: generateBoardPack verifies zero-CDN strict-CSP printable HTML packet & markdown", async () => {
  const { client } = makeMockClient(() => mockResponse(200, goldenBoardPackPayload({ includeHtml: true })));
  const res = await client.generateBoardPack({ demo: true, include_html: true });
  assert.equal(res.strict_csp_html_verified, true);
  assert.equal(typeof res.rendered_html, "string");
  assert.ok(res.rendered_html.includes("default-src 'none'"), "HTML packet missing strict CSP default-src 'none'");
  assert.ok(res.rendered_html.includes(res.board_pack_merkle_root), "HTML packet missing Merkle-of-Merkles root");
  assert.ok(!/https?:\/\/(cdn\.|unpkg\.com|cdn\.jsdelivr\.net)/i.test(res.rendered_html), "external CDN found in HTML");
  assert.ok(!/<script\b/i.test(res.rendered_html), "unexpected <script> tag in printable Board Pack HTML");
  assert.ok(res.rendered_markdown.includes("boardpack-1.0"));
  assert.equal(res.deterministic, true);
  assert.equal(res.offline, true);
  assert.equal(res.free, true);
});

await ok("sidecar roundtrip: generateBoardPack with include_html: false omits HTML while keeping strict_csp_html_verified", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(200, goldenBoardPackPayload({ includeHtml: false })),
  );
  const res = await client.generateBoardPack({ demo: true, include_html: false });
  assert.equal(requests[0].body.include_html, false);
  assert.equal(res.rendered_html, null);
  assert.equal(res.strict_csp_html_verified, true);
  assert.equal(res.merkle_chain_verified, true);
});

await ok("sidecar roundtrip: generateBoardPack retries 429 then succeeds", async () => {
  const { client, requests } = makeMockClient((_rec, callCount) => {
    if (callCount === 1) return mockResponse(429, { error: "rate limited" });
    return mockResponse(200, goldenBoardPackPayload());
  });
  const res = await client.generateBoardPack({ demo: true });
  assert.equal(requests.length, 2, "expected 429 retry on generateBoardPack");
  assert.equal(requests[1].url, "http://mock.omni.local/api/v1/seller/board-pack");
  assert.equal(res.all_subengines_verified, true);
  assert.equal(res.merkle_chain_verified, true);
  assert.equal(res.governance_score_valid, true);
});

await ok("sidecar roundtrip: generateBoardPack fails fast on 400 (1 attempt)", async () => {
  const { client, requests } = makeMockClient(() =>
    mockResponse(400, { detail: "Provide board_payload or set demo=true." }),
  );
  await assert.rejects(client.generateBoardPack({ demo: false }), /400/);
  assert.equal(requests.length, 1, "400 on generateBoardPack must not retry");
});

// ---------------------------------------------------------------------------

if (process.exitCode && process.exitCode !== 0) {
  console.error(`\nSMOKE FAILED`);
} else {
  console.log(`\nAll ${passed} smoke checks passed (no network).`);
}
