# ADR-0013: Multi-Processor Payout Reconciliation & Visa VAMP / Mastercard ECP Chargeback Shield Architecture

- **Status:** Accepted (Omni-One v3.2)
- **Date:** 2026-12-07
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0001](./0001-zero-llm-arithmetic.md), [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md), [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md), [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md), [ADR-0012](./0012-recurring-revenue-and-economic-nexus.md)

---

## Status

**Accepted (Omni-One v3.2)** — Establishes two pure deterministic financial-control sidecar engines — **Multi-Processor Payout ↔ Bank Settlement Reconciliation (`payouts-1.0`)** and **Visa VAMP / Mastercard ECP Chargeback & Return-Fraud Defense (`chargeback-1.0`)** — engineered with exact integer-cent `Decimal` arithmetic (`0c` conservation drift), exact integer basis-point compliance evaluation, salted SHA-256 PII redaction, balanced clearing-account journal tie-outs, zero LLM math, zero external runtime dependencies, and full parity across all seven delivery surfaces:

1. **MCP v3.2 Surface (`44 tools · 23 URIs · 4 prompts`):** `src/omni_one/mcp_server.py` -> `src/omni_one/mcp/` (`tools.py`, `resources.py`, `prompts.py`).
2. **CLI Surface (`payouts`, `chargebacks`):** `src/omni_one/cli.py` -> `src/omni_one/cli_commands/sidecars.py`.
3. **REST API Surface:** `src/omni_one/api/ops.py` -> `src/omni_one/api/routes/seller_sidecars.py` (`POST /api/v1/seller/payouts`, `POST /api/v1/seller/chargebacks`).
4. **Python SDK Surface:** `src/omni_one/client.py` -> `src/omni_one/sdk/ops_sidecars.py` (bit-for-bit local + HTTP parity).
5. **TypeScript SDK (`@omni-one/sdk-ts` v3.2.0):** `sdks/ts/package.json`, `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts` (`31` endpoints, `reconcilePayouts()`, `auditChargebacks()`, 10 strongly typed interfaces, zero runtime dependencies).
6. **26-Engine Benchmark Suite:** `benchmarks/bench_suite.py` & `docs/BENCHMARKS.md` (deterministic latency, throughput, and zero-drift invariants across all 26 Seller OS engines).
7. **Showcase Edition 3.2 (with interactive `#poas-studio`):** `web/index.html` (offline-capable interactive Showcase featuring the live `#poas-studio` Ad-Spend POAS & Stop-Loss Studio alongside v3.2 Payout Reconciliation & Chargeback Shield workflows).

---

## Context

By v3.1, Omni-One's Quad-Facade Seller OS ([ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md), [ADR-0012](./0012-recurring-revenue-and-economic-nexus.md)) gave merchants deterministic visibility into daily P&L, cash runway, recurring MRR waterfalls, and 51-jurisdiction US economic nexus. Yet two critical "last-mile cash integrity" failure modes still eroded merchant operating cash and exposed sellers to existential financial penalties:

1. **Unreconciled Multi-Processor Payout ↔ Bank Settlement Gaps (`Shopify Payments`, `Stripe`, `Amazon Seller`, `PayPal`, `Square`, `Etsy`, `TikTok Shop`):**
   - E-commerce sellers almost never receive gross order revenue directly into their bank account. Payment processors settle net lump-sum ACH/wire batches 1–5+ business days after order capture, silently netting out refunds, processing/referral fees, chargebacks, outbound shipping labels, and opaque **rolling reserve holdbacks** (often 5%–15% retained for 90–180 days).
   - Bookkeepers and spreadsheets routinely make two catastrophic mistakes: (a) recording net bank deposits directly as revenue (understating gross sales, fees, and Form 1099-K tie-out by 10%–35%), or (b) reconciling floats manually, silently swallowing short-paid batches, over-paid adjustments, or orphaned bank deposits into untracked plug lines.
   - Without an exact penny-conserving settlement engine and a **strictly balanced clearing-account double-entry journal (`debits == credits`)**, short-pays and rolling reserves vanish between order exports and bank statements, breaking month-end close and CPA auditability.

2. **Card-Network Monitoring Fines (Visa VAMP & Mastercard ECP), Return Abuse & PII Leakage Risk:**
   - Under the **Visa Acquirer Monitoring Program (VAMP)** (`0.65%` / `65 bps` early-warning watch threshold; `0.90%` / `90 bps` standard breach; `1.80%` / `180 bps` excessive breach) and the **Mastercard Excessive Chargeback Program (ECP)** (`1.00%` / `100 bps` breach; `1.80%` / `180 bps` excessive breach), merchants who silently cross monthly dispute-ratio thresholds face `$50,000+/month` acquirer non-compliance fines, sudden 20%–30% rolling reserves, or permanent MATCH-list merchant-account termination.
   - Floating-point ratio math (`disputes / orders`) introduces rounding instability right at statutory cutoffs (e.g., `0.8999999999%` vs `0.90%`), while naive tools ignore the hidden **$15–$25 non-refundable dispute fee** per chargeback and fail to combine chargeback losses with **serial-returner / wardrobing / defective-SKU return bleed** into a single conserved loss ledger.
   - Worst of all, chargeback and return logs contain sensitive buyer PII (emails, billing names, payment card numbers). Uploading those files to cloud fraud SaaS vendors or piping raw strings into LLM prompts risks severe PCI/GDPR/CCPA compliance incidents.

---

## Decision

Omni-One v3.2 introduces two pure, zero-dependency deterministic sidecar engines governed by [ADR-0001](./0001-zero-llm-arithmetic.md) (Zero-LLM Arithmetic), [ADR-0002](./0002-pure-sidecar-contract-stability.md) (Pure-Sidecar Isolation), and [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md) (Exact Integer Minor Units), exposed uniformly across all Quad-Facade surfaces, `@omni-one/sdk-ts` v3.2.0 (`31` endpoints), the 26-engine benchmark suite, and Showcase Edition 3.2 (`#poas-studio`).

```text
  Multi-Processor Settlements + Bank Statements            Orders + Returns + Chargeback Disputes
  (Shopify / Stripe / Amazon / PayPal / Square / ...)      (AVS/CVV, POD, Reason Codes, Raw PII)
                         │                                                        │
                         ▼  Decimal(str(x)) + ROUND_HALF_UP                       ▼  Salted SHA-256 + Decimal
  ┌────────────────────────────────────────────────┐       ┌───────────────────────────────────────────────────┐
  │  Payout ↔ Bank Reconciliation Engine           │       │  Visa VAMP / Mastercard ECP Chargeback Shield     │
  │  (src/omni_one/packs/payout_reconciler.py)     │       │  (src/omni_one/packs/chargeback_shield.py)        │
  │  ├── Schema: payouts-1.0                       │       │  ├── Schema: chargeback-1.0                       │
  │  ├── Exact Integer-Cent Batch Waterfall        │       │  ├── Exact Integer Basis-Point Compliance         │
  │  │   G - R - F - C - S - H + L == Expected     │       │  │   Visa VAMP: 65 bps watch / 90 bps breach     │
  │  ├── 2-Pass Bank Matching (ID -> FIFO Amt)     │       │  │   Mastercard ECP: 100 bps breach / 180 exc.   │
  │  ├── Penny Conservation (0c drift verified)    │       │  ├── Salted SHA-256 PII Redaction (cust_<12hex>)  │
  │  │   reconciliation_conservation_verified:True │       │  │   pii_redacted: True (zero emails/names/PANs)  │
  │  ├── Balanced CPA Clearing Journal             │       │  ├── Combined-Loss Conservation (0c drift)        │
  │  │   debits_cents == credits_cents (1090 Susp) │       │  │   return + principal + fee == total_combined  │
  │  └── Prioritized exception_queue & by_processor│       │  └── representment_queue, sku_defect_radar,       │
  │      (verbatim [payout:row] / [bank:row])      │       │      flagged_customers (verbatim citations)       │
  └──────────────────────┬─────────────────────────┘       └────────────────────────┬──────────────────────────┘
                         │                                                          │
                         └────────────────────────────┬─────────────────────────────┘
                                                      ▼
            ┌──────────────────────────────────────────────────────────────────────────────┐
            │                 Full v3.2 Quad-Facade & Ecosystem Delivery Parity            │
            │  • MCP v3.2 (44 tools · 23 URIs · 4 prompts)  • Python SDK (local + HTTP)    │
            │  • CLI (`omni-one payouts`, `chargebacks`)    • @omni-one/sdk-ts v3.2 (31EP) │
            │  • REST API (`/seller/payouts`,               • 26-Engine Benchmarks         │
            │              `/seller/chargebacks`)           • Showcase Ed. 3.2 (#poas-studio)│
            └──────────────────────────────────────────────────────────────────────────────┘
```

### 1. Exact Integer-Cent Payout Reconciliation (`payouts-1.0`) & Balanced Clearing-Account Journal Tie-Out

Every settlement batch and bank deposit in `src/omni_one/packs/payout_reconciler.py` is parsed strictly via `Decimal(str(x))` (`ROUND_HALF_UP`, rejecting `NaN`, `Inf`, `bool`, and negative monetary amounts) into signed integer cents ($\mathbb{Z}$):

- **Per-Batch Expected Payout Waterfall:**
  $$E_i = G_i - R_i - F_i - C_i - S_i - H_i + L_i$$
  where $G_i$ is `gross_sales_cents`, $R_i$ is `refunds_cents`, $F_i$ is `processor_fees_cents`, $C_i$ is `chargebacks_cents`, $S_i$ is `shipping_labels_cents`, $H_i$ is `reserve_held_cents`, and $L_i$ is `reserve_released_cents`.
- **Deterministic Two-Pass Bank Deposit Matching:**
  - *Pass 1:* Exact normalized `payout_id` match between settlement batch and bank deposit.
  - *Pass 2:* Unconsumed deposits without conflicting `payout_id` matching the same canonicalized processor slug (`shopify_payments`, `stripe`, `amazon_seller`, `paypal`, `square`, `etsy`, `tiktok_shop`) and exact `expected_payout_cents` in deterministic FIFO order. Each bank deposit is consumed **at most once**, preventing double-counting.
- **Four Strictly Asserted Penny-Conservation Identities (`reconciliation_conservation_verified: True`):**
  1. $\sum_i E_i \equiv E_{\text{total}}$ (`total_expected_payout_cents`)
  2. $\sum_i B_i + U \equiv B_{\text{total}}$ (`matched_bank_deposited_cents + unmatched_deposits_cents == total_bank_deposited_cents`)
  3. $B_{\text{total}} - E_{\text{total}} \equiv V_{\text{net}}$ (`net_variance_cents`)
  4. $\sum_i (B_i - E_i) + U \equiv V_{\text{net}}$ (batch variances plus orphaned deposits conserve net variance with `0c` tolerance)
- **Strictly Balanced CPA Clearing-Account Double-Entry Journal Tie-Out (`clearing_journal_balanced: True`):**
  Every reconciliation run emits a complete, balanced double-entry journal (`debits_cents == credits_cents`, `imbalance_cents == 0`) over an 8-account clearing chart of accounts:

  | Account Code | Account Name | Role in Clearing Tie-Out |
  |---|---|---|
  | `1000` | `Assets:OperatingCash` | Actual settled bank deposits received ($B_{\text{total}}$) |
  | `1050` | `Assets:InTransitClearingReceivable` | Unsettled batches awaiting ACH/wire clearing ($T$) |
  | `1060` | `Assets:ProcessorRollingReserve` | Gross holdbacks debited ($H$); prior releases credited ($L$) |
  | `1090` | `Assets:PayoutDiscrepancySuspense` | Explicit separate entries for `short_paid` (Dr), `over_paid` (Cr), and `unmatched_deposits` (Cr) — **never silently netted** |
  | `4000` | `Income:GrossMerchandiseSales` | Gross order sales credited ($G$) |
  | `4100` | `ContraIncome:RefundsAndChargebacks` | Customer refunds + chargebacks debited ($R + C$) |
  | `5110` | `Expenses:PaymentProcessingFees` | Payment processor & referral fees debited ($F$) |
  | `5120` | `Expenses:ShippingLabels` | Outbound shipping labels debited ($S$) |

  Because $E = G - R - F - C - S - H + L$, $B_{\text{total}} = B_{\text{matched}} + U$, and $B_{\text{matched}} - (E - T) = \text{over\_paid} - \text{short\_paid}$, the algebraic identity
  $$(B_{\text{total}} + T + H + F + (R + C) + S + \text{short\_paid}) \;\equiv\; (G + L + \text{over\_paid} + U)$$
  guarantees `debits_cents == credits_cents` unconditionally on every valid dataset (including zero-batch runs, negative expected payouts, and arbitrary discrepancy combinations).
- **Prioritized Exception Queue (`exception_queue`) & Verbatim Provenance:**
  Exceptions rank deterministically (`SHORT_PAID` -> `UNMATCHED_DEPOSIT` -> `OVER_PAID` -> `IN_TRANSIT` -> `RESERVE_HELD`), tie-broken by descending `abs(amount_cents)`, `processor`, and `reference_id`, preserving verbatim `[payout:row]` and `[bank:row]` citations end-to-end.

### 2. Visa VAMP & Mastercard ECP Chargeback Shield (`chargeback-1.0`): Exact Basis Points, Salted SHA-256 PII Redaction & Combined-Loss Conservation

Every order, return, and chargeback event in `src/omni_one/packs/chargeback_shield.py` enforces three non-negotiable invariants:

- **Exact Integer Basis-Point (`bps`) Ratio Tracking & Exact Rational Threshold Evaluation:**
  Rather than comparing binary floats against percentage literals, network monitoring programs are evaluated via exact integer cross-multiplication (`chargeback_count * 10_000 >= threshold_bps * total_orders`) and reported in exact integer basis points (`dispute_rate_bps`, `return_rate_bps`, `100 bps = 1.00%`):

  | Card Network Program | Threshold (`bps`) | Threshold (`%`) | Status Emitted | Operational Consequence |
  |---|---|---|---|---|
  | **Visa VAMP Early Warning (Watch)** | `65 bps` | `0.65%` | `EARLY_WARNING` | Immediate proactive representment & SKU defect intervention |
  | **Visa VAMP Standard Breach** | `90 bps` | `0.90%` | `BREACH` | Acquirer monitoring enrollment, per-dispute fines & remediation plan |
  | **Mastercard ECP Breach** | `100 bps` | `1.00%` | `BREACH` | Mastercard Excessive Chargeback Program assessments & monthly fines |
  | **Visa / Mastercard Excessive Breach** | `180 bps` | `1.80%` | `EXCESSIVE` | Severe escalating monthly fines, forced reserve holdbacks & termination risk |

  The engine additionally computes exact non-negative dispute headroom (`disputes_until_visa_breach`, `disputes_until_mastercard_breach`) so operators know precisely how many additional disputes remain before breaching either network program.
- **Privacy-by-Design Salted SHA-256 PII Redaction (`pii_redacted: True`):**
  - On ingestion, every customer identifier (`customer_email`, `email`, `buyer_email`, `customer_id`, `customer_name`) is normalized (`UTF-8`, lowercased, single-spaced) and irreversibly pseudonymized via salted `SHA-256(f"{salt}:{normalized}")[:12]` into a deterministic token `cust_<12hex>` (`pseudonymize_customer`).
  - Defense-in-depth scrubbing (`_scrub_pii_text`) removes raw email addresses, payment card PAN digit sequences, and observed raw PII tokens from every emitted field, terminal view, and Markdown report. Raw customer emails, names, and card numbers **never appear** anywhere in JSON, CLI, MCP, or SDK outputs, while verbatim `[orders:row]` and `[disputes:row]` citations remain fully auditable.
- **Exact Combined-Loss Integer-Cent Conservation (`loss_conservation_verified: True`):**
  $$\text{total\_chargeback\_loss\_cents} \equiv \text{chargeback\_principal\_cents} + \text{chargeback\_fee\_cents}$$
  $$\text{total\_combined\_loss\_cents} \equiv \text{return\_amount\_cents} + \text{chargeback\_principal\_cents} + \text{chargeback\_fee\_cents}$$
  asserted unconditionally with `0c` residual (`chargeback_fee_cents = chargeback_count * dispute_fee_cents`).
- **Actionable Defense Outputs:**
  - `representment_queue`: Open disputes ranked by descending `recoverable_cents` (`principal + dispute_fee`), win-probability tier (`HIGH` / `MEDIUM` / `LOW` driven by AVS/CVV match + carrier POD), and reason-code-specific Visa CE 3.0 / carrier evidence checklists.
  - `sku_defect_radar`: Per-SKU combined loss attribution flagging `DEFECT_ALERT` items (`>= 15%` return rate with `>= 2` returns, or `>= 2` chargebacks) to halt ad spend and trigger supplier QC audits.
  - `flagged_customers`: Pseudonymized (`cust_<12hex>`) serial-returner (`>= 3` returns or `>= 50%` return rate on `>= 2` orders) and repeat-disputer (`>= 2` chargebacks) clusters for signature-required shipping or returnless-refund restrictions.

### 3. Full Quad-Facade Parity, `@omni-one/sdk-ts` v3.2.0, 26-Engine Benchmarks & Showcase Edition 3.2 (`#poas-studio`)

Following [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md), and [ADR-0012](./0012-recurring-revenue-and-economic-nexus.md), v3.2 delivers complete ecosystem parity without breaking thin facade boundaries or altering v1.0–v3.1 golden digests:

| Surface | Modules / Entrypoints | v3.2 Parity Addition |
|---|---|---|
| **MCP v3.2 (`44 tools · 23 URIs · 4 prompts`)** | `src/omni_one/mcp_server.py` -> `src/omni_one/mcp/{tools,resources,prompts}.py` | Payout reconciliation & chargeback shield MCP tools and read-only URI resources (`44` tools, `23` URIs, `4` prompts total) |
| **CLI (`payouts`, `chargebacks`)** | `src/omni_one/cli.py` -> `src/omni_one/cli_commands/sidecars.py` | Deterministic JSON / Markdown / Terminal commands `omni-one payouts` and `omni-one chargebacks` |
| **REST API** | `src/omni_one/api/ops.py` -> `src/omni_one/api/routes/seller_sidecars.py` | `POST /api/v1/seller/payouts` & `POST /api/v1/seller/chargebacks` |
| **Python SDK** | `src/omni_one/client.py` -> `src/omni_one/sdk/ops_sidecars.py` | Local + HTTP bit-for-bit parity methods for payout reconciliation & chargeback shield |
| **TypeScript SDK (`@omni-one/sdk-ts` v3.2.0)** | `sdks/ts/package.json`, `sdks/ts/src/{index,close}.ts`, `sdks/ts/tests/run.mjs` | Zero-dependency fetch client: `SDK_VERSION = "3.2.0"`, `31` `ENDPOINTS` (`sellerPayouts`, `sellerChargebacks`), 10 strongly typed interfaces (`PayoutReconcileRequest`, `PayoutBatchResult`, `PayoutExceptionItem`, `PayoutProcessorSummary`, `PayoutReconcileReport`, `ChargebackAuditRequest`, `ChargebackRepresentmentItem`, `SkuDefectRow`, `CustomerRiskRow`, `ChargebackShieldReport`), `reconcilePayouts()`, `auditChargebacks()` (`195` offline smoke checks) |
| **26-Engine Benchmarks** | `benchmarks/bench_suite.py`, `docs/BENCHMARKS.md` | Expanded deterministic micro-benchmark coverage across all 26 Seller OS engines including `payout_reconciler` and `chargeback_shield` |
| **Showcase Edition 3.2 (`#poas-studio`)** | `web/index.html` | Upgraded Showcase Edition 3.2 featuring the interactive `#poas-studio` (live Ad-Spend POAS & Stop-Loss Studio) alongside v3.2 Payout Reconciliation & Chargeback Shield interactive highlights |

### Architecture Comparison Summary

| Criterion | Cloud Reconciliation / Fraud SaaS (A2X / Chargeflow) | Spreadsheets / LLM Prompt Summaries | **Pure Local-First Integer-Cent Engines + Full Parity (Chosen)** |
|---|---|---|---|
| Cost & data sovereignty | `$100–$1,000+/mo` SaaS + bank/PII cloud upload | Free, high error & PII-leakage risk | **`$0`, 100% local/offline, salted SHA-256 PII redaction (`pii_redacted: True`)** |
| Payout ↔ bank exactness (`0c` drift) | Vendor-specific mapping rules, opaque suspense | Float drift; silent netting of short-pays | **Verified `reconciliation_conservation_verified: True` + balanced `clearing_journal` (`debits == credits`)** |
| Visa VAMP / Mastercard ECP math | Delayed acquirer portal alerts after breach | Float rounding drift near `0.65%`/`0.90%`/`1.00%` | **Exact integer `bps` cross-multiplication, exact breach headroom & `loss_conservation_verified: True`** |
| Cross-surface audit provenance | Separate dashboards per tool | Manual copy-paste | **Verbatim `[payout:row]` / `[bank:row]` / `[disputes:row]` citations across MCP, CLI, REST, Python & TS SDKs** |

---

## Consequences

### Positive
- **Audit-ready multi-processor bank tie-out:** Operators and CPAs reconcile Shopify Payments, Stripe, Amazon Seller, PayPal, Square, Etsy, and TikTok Shop settlements to operating bank deposits with mathematically proven `0c` conservation (`reconciliation_conservation_verified: True`), explicit `1090` suspense lines for every discrepancy, and a strictly balanced clearing journal (`debits == credits`).
- **Proactive card-network survival & privacy-safe fraud defense:** Merchants receive deterministic `EARLY_WARNING` alerts at Visa VAMP `65 bps` (`0.65%`) before hitting `90 bps` (`0.90%`) Visa VAMP or `100 bps` (`1.00%`) Mastercard ECP breach fines, paired with ROI-ranked representment checklists, SKU defect alerts, and salted SHA-256 serial-returner clustering with zero raw PII leakage.
- **Complete 7-surface v3.2 ecosystem parity:** AI agents (MCP v3.2 `44 tools · 23 URIs · 4 prompts`), terminal operators (CLI `payouts` & `chargebacks`), backend integrations (REST API + Python SDK), TypeScript/browser consumers (`@omni-one/sdk-ts` v3.2.0 with `31` endpoints and zero runtime dependencies), performance regressions (26-engine benchmark suite), and interactive web evaluators (Showcase Edition 3.2 with `#poas-studio`) share one canonical, deterministic contract.
- **Zero regression on existing contracts:** Both v3.2 engines ship strictly as additive pure sidecars ([ADR-0002](./0002-pure-sidecar-contract-stability.md)); golden v1.0–v3.1 Daily Close KPIs (`GMV $274.00`, `true_profit $169.09`), VCP v1 digests, and generated OpenAPI 1.1.0 snapshot contracts (`sdks/gen/`) remain untouched.

### Trade-offs & Mitigations
- **Card-network program thresholds evolve periodically:** Visa and Mastercard periodically revise VAMP/ECP basis-point bands and dispute-fee schedules (e.g., Visa's phased VAMP tightening). *Mitigation:* Centralize statutory bands in a single declarative `NETWORK_THRESHOLDS` dictionary (`65 / 90 / 100 / 180 bps`) and expose `dispute_fee_usd` as an explicit caller parameter so annual network updates are single-dict, test-enforced diffs.
- **Deterministic two-pass matching assumes clean amount or ID linkage:** Complex split-wire bank settlements (multiple processors batched into one wire without payout IDs) cannot be auto-matched deterministically without risking false matches. *Mitigation:* Never guess fuzzy bank matches; explicitly surface unmatched deposits (`UNMATCHED_DEPOSIT`) and in-transit batches (`IN_TRANSIT`) in `exception_queue` and `1090 Assets:PayoutDiscrepancySuspense` so CPAs resolve them explicitly without corrupting cash balances.
- **Salted SHA-256 pseudonymization requires consistent salt across audit periods for longitudinal customer tracking:** Rotating the salt mid-quarter changes `cust_<12hex>` tokens across separate runs. *Mitigation:* Expose an explicit `salt` parameter defaulting to a deterministic project constant (`omni-one-v32`), allowing privacy-conscious shops to store a local per-shop salt secret while maintaining deterministic cross-window clustering.

---

## Verification

| Invariant | Source Location | Enforcing Tests / Checks |
|---|---|---|
| Exact integer-cent payout waterfall (`G - R - F - C - S - H + L == expected`), 4 penny-conservation identities (`reconciliation_conservation_verified: True`), balanced clearing-account journal tie-out (`debits_cents == credits_cents`, `imbalance_cents == 0`), prioritized `exception_queue` & verbatim `[payout:row]` / `[bank:row]` citations | `src/omni_one/packs/payout_reconciler.py`, `sdks/ts/src/index.ts` | `tests/unit/test_payout_reconciler.py`, `node sdks/ts/tests/run.mjs` |
| Visa VAMP (`65 bps` watch / `90 bps` breach) & Mastercard ECP (`100 bps` breach / `180 bps` excessive) exact basis-point evaluation, salted SHA-256 PII redaction (`pii_redacted: True`, `cust_<12hex>`), exact combined-loss conservation (`loss_conservation_verified: True`), `representment_queue`, `sku_defect_radar` & `flagged_customers` | `src/omni_one/packs/chargeback_shield.py`, `sdks/ts/src/index.ts` | `tests/unit/test_chargeback_shield.py`, `node sdks/ts/tests/run.mjs` |
| `@omni-one/sdk-ts` v3.2.0 parity (`SDK_VERSION === "3.2.0"`, `31` endpoints, 10 new v3.2 interfaces in `index.ts` & `close.ts`, zero runtime deps, `reconcilePayouts()`, `auditChargebacks()`, 429 retry, 400 fail-fast, native TS import) | `sdks/ts/package.json`, `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts`, `sdks/ts/tests/run.mjs` | `node --check sdks/ts/src/index.ts && node --check sdks/ts/src/close.ts`, `node sdks/ts/tests/run.mjs`, `pytest tests/unit/test_sdk_contract.py` |
| Generated OpenAPI 1.1.0 snapshot & TS generated client stability (untouched) | `sdks/gen/openapi_snapshot.json`, `sdks/gen/typescript/client_generated.ts` | `node sdks/gen/typescript/tests/contract.mjs`, `python3 sdks/gen/regen.py` |
| Quad-Facade parity (MCP v3.2 `44 tools · 23 URIs · 4 prompts`, CLI `payouts` & `chargebacks`, REST API, Python SDK, 26-engine benchmarks, Showcase Edition 3.2 `#poas-studio`) | `src/omni_one/mcp/`, `src/omni_one/cli_commands/`, `src/omni_one/api/routes/`, `src/omni_one/sdk/`, `benchmarks/bench_suite.py`, `web/index.html` | Python MCP/API/CLI/SDK suites, `benchmarks/bench_suite.py` |
| ADR-0013 index & relative Markdown link integrity | `docs/adr/0013-payout-reconciliation-and-chargeback-shield.md`, `docs/adr/README.md` | `python3 scripts/check_docs_links.py` |

```bash
node --check sdks/ts/src/index.ts && node --check sdks/ts/src/close.ts
node sdks/ts/tests/run.mjs
node sdks/gen/typescript/tests/contract.mjs
python3 sdks/gen/regen.py
python3 scripts/check_docs_links.py
PYTHONPATH=src python3 -m pytest tests/unit/test_sdk_contract.py -v
```
