# @omni-one/sdk-ts — Omni-One TypeScript SDK (v2.4)

Fetch-based, zero-dependency client for the Omni-One Seller OS API (`v2.4.0`). Works on **node18+** and **browsers**. $0, offline-friendly, citation-preserving.

Mirrors the Python SDK (`src/omni_one/client.py`) and FastAPI v2.0–v2.4 sidecars: same methods, same close shape, same golden KPIs, same verbatim `[file:line]` citations.

Repository: <https://github.com/hlguo1/omni-one>

## Install

```bash
npm install @omni-one/sdk-ts
# dev (this repo):
#   cd sdks/ts && npm install && npm run build
```

Requires Node >= 18 (global `fetch`). No runtime dependencies.

## Quickstart

```ts
import { OmniOneClient } from "@omni-one/sdk-ts";

const client = new OmniOneClient({ baseUrl: "http://localhost:5003" });

// Health
console.log(await client.health()); // { status: "alive", ... }

// Demo briefing (golden: GMV 274.00 / true_profit 169.09)
const briefing = await client.briefingDemo();
console.log(briefing.kpis);

// Daily close (profit, reorder+PO, reply drafts, leaks — all cited file:line)
const close = await client.close({ demo: true });
console.log(close.headline); // "Profit $169.09 ..."
console.log(close.kpis.true_profit); // 169.09
console.log(close.kpis.money_at_risk_usd); // > 0
console.log(close.reorder_sheet[0]); // { product, reorder_qty, citation: "inventory.csv:2", ... }
console.log(close.reply_queue[0].draft); // copy-paste reply (>40 chars)
console.log(close.po_draft.slice(0, 60)); // "Subject: Reorder ..."
```

With an API key:

```ts
const authed = new OmniOneClient({ baseUrl, apiKey: process.env.OMNI_ONE_API_KEY });
// sends `X-API-Key: ...` on every request
```

## v2.0–v2.4 Sidecar Examples

### VCP Verification & Selective-Disclosure Proof (`verifyClose`, `proveClaim`)

```ts
import { OmniOneClient } from "@omni-one/sdk-ts";

const client = OmniOneClient.local();

// Verify a Daily Close + VCP v1 proof receipt
const verify = await client.verifyClose({ close_dir: "/path/to/close_today", recompute: true });
console.log(verify.verified, verify.evidence_root, verify.summary);

// Issue a zero-PII Merkle inclusion proof for a single KPI (e.g. for an SBA lender)
const proofCard = await client.proveClaim({
  demo: true,
  claim_id: "kpi:true_profit",
  recipient: "SBA Lender",
});
console.log(proofCard.verified, proofCard.claim?.value, proofCard.claim?.citation);
```

### What-If Simulator, History & Tax Reserve Vault (`simulateProfit`, `closeHistory`, `taxCashReserve`)

```ts
// Counterfactual profit recovery + working-capital reorder plan
const sim = await client.simulateProfit({
  demo: true,
  price_change_pct: 5,
  cogs_reduction_pct: 10,
  cash_budget_usd: 250,
});
console.log(sim.deltas.profit_delta_usd, sim.projected.margin_pct);

// Longitudinal close memory, margin trend & zero-risk streak
const history = await client.closeHistory({ shop: "our shop", limit: 30 });
console.log(history.chain.verified, history.streak.zero_risk_current);

// Deterministic sales/income tax escrow & Safe-to-Spend cash
const tax = await client.taxCashReserve({
  demo: true,
  sales_tax_rate_pct: 8.25,
  income_tax_rate_pct: 25,
});
console.log(tax.total_tax_reserve_usd, tax.safe_to_spend_from_period_usd, tax.citations);
```

### Double-Entry Ledger, Close Diff & CPA Audit Packet (`accountingLedger`, `diffCloses`, `auditPacket`, `auditPacketZip`)

```ts
// Penny-exact balanced double-entry general ledger journal
const ledger = await client.accountingLedger({ demo: true, currency: "USD" });
console.log(ledger.balanced, ledger.total_debits_cents === ledger.total_credits_cents);

// Cryptographic Close Diff (profit variance bridge + VCP hash chain audit)
const diff = await client.diffCloses({ demo: true, label_a: "Yesterday", label_b: "Today" });
console.log(diff.headline, diff.profit_bridge.true_profit_delta_usd, diff.vcp_chain?.chain_intact);

// Self-verifying CPA Audit Packet (JSON metadata or deterministic .zip archive)
const packet = await client.auditPacket({ demo: true, income_tax_rate_pct: 25 });
console.log(packet.packet_merkle_root, packet.file_count, packet.ledger_summary.balanced);

const { bytes, merkleRoot, zipSha256 } = await client.auditPacketZip({ demo: true });
console.log(bytes.byteLength, merkleRoot, zipSha256);
```

### Multi-Currency FX, Margin Sentinel & Notification Payloads (`fxNormalize`, `marginSentinel`, `notifyPayload`)

```ts
// Multi-currency FX normalization with exact minor-unit math & shock sensitivity
const fx = await client.fxNormalize({ demo: true, base_currency: "EUR" });
console.log(fx.normalized_kpis.true_profit, fx.identity_verified, fx.citations);

// Margin Sentinel MAD/IQR drift & VCP chain guardrail analysis (citations preserved verbatim)
const sentinel = await client.marginSentinel({
  demo: true,
  shop: "our shop",
  min_history: 3,
});
console.log(sentinel.status, sentinel.severity_score, sentinel.alerts);

// Deterministic notification payload builder (slack | discord | teams | email)
const notify = await client.notifyPayload({
  demo: true,
  channel: "slack",
  shop: "our shop",
});
console.log(notify.channel, notify.text, notify.blocks);
```

## API Surface

### Core Seller OS

| Method | Endpoint | Returns |
|---|---|---|
| `briefingDemo({seed})` | `POST /api/v1/seller/briefing` | `BriefingBundle` |
| `briefingFolder(folder, {seed})` | `POST /api/v1/seller/briefing` | `BriefingBundle` |
| `scenariosRun({demo, folder, seed})` | `POST /api/v1/seller/scenarios/run` | `ScenariosResult` |
| `operations({seed})` | `POST /api/v1/seller/operations` | `OperationsResult` |
| `close({demo, folder, seed, shop})` | `POST /api/v1/seller/close` | `CloseBundle` (shape-validated) |
| `analyze(records)` | `POST /api/v1/analyze` | `AnalyzeResult` |
| `health()` | `GET /health` | `HealthResult` |
| `exportCSV({demo, folder, seed})` | briefing + local CSV render | `string` (CSV) |
| `closeCSV({demo, folder, seed, shop})` | close + local renders | `CloseCSVBundle` |

### v2.0–v2.4 Sidecars

| Method | Endpoint | Returns |
|---|---|---|
| `verifyClose(payload)` | `POST /api/v1/seller/verify` | `VerifyCloseResult` |
| `simulateProfit(payload)` | `POST /api/v1/seller/simulate` | `SimulateProfitResult` |
| `closeHistory({shop, limit})` | `GET /api/v1/seller/history` | `CloseHistoryResult` |
| `taxCashReserve(payload)` | `POST /api/v1/seller/tax-reserve` | `TaxCashReserveResult` |
| `proveClaim(payload)` | `POST /api/v1/seller/prove` | `SelectiveDisclosureResult` |
| `accountingLedger(payload)` | `POST /api/v1/seller/ledger` | `AccountingLedgerResult` |
| `diffCloses(payload)` | `POST /api/v1/seller/diff` | `CloseDiffResult` |
| `auditPacket(payload)` | `POST /api/v1/seller/audit-packet` | `AuditPacketResult` |
| `auditPacketZip(payload)` | `POST /api/v1/seller/audit-packet` (`format: "zip"`) | `AuditPacketZipResult` (`{ bytes, merkleRoot, zipSha256 }`) |
| `fxNormalize(payload)` | `POST /api/v1/seller/fx` | `FxNormalizeResult` |
| `marginSentinel(payload)` | `POST /api/v1/seller/sentinel` | `MarginSentinelResult` |
| `notifyPayload(payload)` | `POST /api/v1/seller/notify` | `NotifyPayloadResult` |

Typed interfaces: `CloseBundle`, `KPIs`, `ReorderLine`, `ReplyItem`, `MoneyLeak`, `BriefingBundle`, `ScenariosResult`, `OperationsResult`, `AnalyzeResult`, `HealthResult`, `VerifyCloseResult`, `SimulateProfitResult`, `CloseHistoryResult`, `TaxCashReserveResult`, `SelectiveDisclosureResult`, `AccountingLedgerResult`, `CloseDiffResult`, `AuditPacketResult`, `AuditPacketZipResult`, `FxNormalizeResult`, `MarginSentinelResult`, `NotifyPayloadResult` (plus typed request option interfaces for every method).

Close & sidecar types subpath:

```ts
import { closeToCsv, repliesToTxt } from "@omni-one/sdk-ts/close";
import type { CloseBundle, MarginSentinelResult, NotifyPayloadResult } from "@omni-one/sdk-ts/close";
```

## Reliability

- **Retry with backoff**: 3 tries on 429 / 408 / 5xx + network errors. Backoff 400ms → 800ms + jitter. Other 4xx fail fast with the server message.
- **Timeout**: per-attempt `AbortController` timeout (default 30s, `timeoutMs` option, per-call `RequestOptions.timeoutMs`). Surfaced as `OmniOneTimeoutError`.
- **Auth**: `apiKey` option (or per-call override) sends `X-API-Key` on every request.
- **Errors**: `OmniOneError` (`.status`, `.path`, `.attempts`), `OmniOneTimeoutError`, `OmniOneRateLimitError`.

## Citations (file:line passthrough)

Every `citation` / `citations` / `evidence` / `draft` / `po_draft` string passes through **verbatim** — never stripped, lowercased, or truncated. CSV helpers (`briefingToCsv`, `closeToCsv`, `reorderToCsv`, `repliesToTxt`) copy citations cell-for-cell so accountants can audit any dollar back to `file:line` (e.g. `inventory.csv:2`).

## ESM + CJS

Dual `exports` (`import` → `dist/esm`, `require` → `dist/cjs`). Build with `npm run build` (needs `typescript` dev dep). The source has no node-only imports, so bundlers + browsers work.

## Smoke test (no network)

```bash
node tests/run.mjs
# spins local expectations only; asserts method shapes, v2.4 endpoints,
# sidecar mock-HTTP roundtrips, citation preservation, and retry logic
```

See `tests/run.mjs` and `../../examples/sdk_ts_demo.mjs`.
