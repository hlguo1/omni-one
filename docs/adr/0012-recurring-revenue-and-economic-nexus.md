# ADR-0012: Deterministic Recurring Revenue (MRR Waterfall / Dunning) & 51-Jurisdiction US Economic Nexus Architecture

- **Status:** Accepted (Omni-One v3.1)
- **Date:** 2026-12-07
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0001](./0001-zero-llm-arithmetic.md), [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md), [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md), [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md)

---

## Status

**Accepted (Omni-One v3.1)** — Establishes two pure deterministic financial sidecar engines — **Recurring Revenue MRR Waterfall & Dunning Recovery** and **51-Jurisdiction US Sales Tax Economic Nexus Audit** — engineered with exact integer-cent `Decimal` arithmetic (`0c` conservation drift), zero LLM math, zero runtime cloud dependencies, and full parity across all six user-facing surfaces:

1. **MCP v3.1 Surface (`42 tools · 21 URIs`):** `src/omni_one/mcp_server.py` -> `src/omni_one/mcp/` (`tools.py`, `resources.py`).
2. **CLI Surface:** `src/omni_one/cli.py` -> `src/omni_one/cli_commands/sidecars.py`.
3. **REST API Surface:** `src/omni_one/api/ops.py` -> `src/omni_one/api/routes/seller_sidecars.py` (`POST /api/v1/seller/subscriptions`, `POST /api/v1/seller/nexus`).
4. **Python SDK Surface:** `src/omni_one/client.py` -> `src/omni_one/sdk/ops_sidecars.py` (bit-for-bit local + HTTP parity).
5. **TypeScript SDK (`@omni-one/sdk-ts` v3.1.0):** `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts` (`29` endpoints, `analyzeSubscriptions()`, `auditNexus()`, zero runtime dependencies).
6. **Browser Daily Close PWA CFO Studio:** `web/close/index.html`, `web/close/app.js` (offline-capable interactive CFO Studio).

---

## Context

By v3.0, Omni-One's Quad-Facade Seller OS ([ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md)) gave e-commerce operators audit-grade control over single-purchase P&L, cash runway, cohort LTV, Form 1099-K / Schedule C reconciliation, landed-cost apportionment, dead-stock liquidation, ad-spend POAS, and Merkle-sealed CFO briefs. Two high-severity silent profit leaks remained unaddressed for scaling DTC merchants:

1. **Silent Recurring Revenue Leaks & Float MRR Waterfall Drift (Recharge, Skio, Stripe Billing, Shopify Subscriptions):**
   - Modern DTC brands increasingly rely on subscribe-and-save coffee, supplements, cosmetics, pet food, and membership boxes billed across mixed monthly, quarterly, and annual intervals via Recharge, Skio, or Stripe Billing.
   - Naive spreadsheet exports and IEEE-754 floating-point dashboards normalize annual/quarterly subscriptions by dividing floats (`price / 12`), accumulating silent penny drift so that `starting_mrr + new + expansion + reactivation - contraction - churned != ending_mrr`. Any reconciliation mismatch fails investor diligence, lender underwriting, and month-end accounting close.
   - Worse, most subscription dashboards lump **involuntary failed-payment churn** (expired cards, soft bank declines, insufficient funds) together with voluntary cancellations. Without a deterministic, dollar-prioritized **dunning recovery queue**, operators miss their highest-ROI cash rescue lever — recovering past-due recurring subscribers before retry windows expire.
   - Ad-hoc retention formulas frequently miscompute Gross Revenue Retention (`GRR`) and Net Revenue Retention (`NRR`), allowing broken dashboards to emit `GRR > 100%` or `NRR < GRR`, violating fundamental subscription accounting identities.

2. **Catastrophic Retrospective Multi-State Sales Tax Exposure (*South Dakota v. Wayfair, Inc.*, 585 U.S. 162 (2018)):**
   - Following *South Dakota v. Wayfair*, remote US e-commerce sellers incur legally binding sales-tax collection obligations across **51 independent statutory jurisdictions** (`50 US states + District of Columbia`) purely from economic activity — even with zero physical warehouses or employees in those states.
   - State statutes fall into four incompatible rule regimes: dollar-only thresholds (`SALES_ONLY`), disjunctive dollar-or-transaction thresholds (`SALES_OR_TXNS`), New York's unique conjunctive dollar-**and**-transaction threshold (`SALES_AND_TXNS`: `$500,000` **and** `100` transactions), and the five states with no statewide general sales tax (`NO_STATE_SALES_TAX`: `AK`, `DE`, `MT`, `NH`, `OR`).
   - Fast-growing sellers routinely cross a `$100,000` or `200`-order state threshold silently mid-year without registering. When a state department of revenue audits 2–4 years later, uncollected sales tax cannot be retroactively collected from past buyers: it is assessed **directly against seller net profit** (plus 25%–50% penalties and statutory interest), frequently wiping out an entire year's free cash flow.
   - Existing SaaS nexus monitors charge recurring monthly subscriptions and require shipping full customer order ledgers to third-party clouds, conflicting with Omni-One's `$0`, local-first, offline, zero-PII-leakage architecture.

---

## Decision

Omni-One v3.1 introduces two pure, zero-dependency deterministic sidecar engines governed by [ADR-0001](./0001-zero-llm-arithmetic.md) (Zero-LLM Arithmetic), [ADR-0002](./0002-pure-sidecar-contract-stability.md) (Pure-Sidecar Isolation), and [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md) (Exact Integer Minor Units), exposed uniformly across all Quad-Facade surfaces, `@omni-one/sdk-ts` v3.1.0, and the Browser Daily Close PWA CFO Studio.

```text
  Subscription Exports (Recharge / Skio / Stripe)        Multi-State Order Exports (Shopify / Etsy / Amazon)
                         │                                                      │
                         ▼  Decimal(str(x)) + ROUND_HALF_UP                     ▼  Decimal(str(x)) + ROUND_HALF_UP
  ┌──────────────────────────────────────────────┐       ┌──────────────────────────────────────────────────┐
  │  Recurring Revenue & Dunning Engine          │       │  51-Jurisdiction US Economic Nexus Engine        │
  │  (src/omni_one/packs/subscription_metrics.py)│       │  (src/omni_one/packs/nexus_monitor.py)           │
  │  ├── Exact Integer-Cent MRR Waterfall        │       │  ├── Static 51-Jurisdiction Registry (50 + DC)   │
  │  │   starting + new + exp + react            │       │  │   SALES_ONLY | SALES_OR_TXNS                  │
  │  │   - contr - churn == ending (0c drift)    │       │  │   SALES_AND_TXNS (NY) | NO_STATE_SALES_TAX    │
  │  ├── Retention Bounds:                       │       │  ├── Cross-State Gross Sales Conservation        │
  │  │   0 <= GRR <= 100, GRR <= NRR, QuickRatio │       │  │   sum(states[*].gross_sales_cents) == total   │
  │  ├── Per-Plan Breakdown (by_plan)            │       │  ├── Partition: registered | triggered |         │
  │  └── Prioritized Dunning Recovery Queue      │       │  │   approaching | exempt | below_threshold      │
  │      (verbatim [file:line] citations)        │       │  └── Conservative Back-Tax Exposure & Reg Queue  │
  └──────────────────────┬───────────────────────┘       └────────────────────────┬─────────────────────────┘
                         │                                                        │
                         └───────────────────────────┬────────────────────────────┘
                                                     ▼
           ┌────────────────────────────────────────────────────────────────────────────┐
           │                 Full v3.1 Multi-Surface Delivery Parity                    │
           │  • MCP v3.1 (42 tools · 21 URIs)       • Python SDK (local + HTTP parity)  │
           │  • CLI (omni-one subscriptions/nexus)  • @omni-one/sdk-ts v3.1.0 (29 EPs)  │
           │  • REST API (/seller/subscriptions,    • Browser Daily Close PWA           │
           │              /seller/nexus)              CFO Studio (web/close/)           │
           └────────────────────────────────────────────────────────────────────────────┘
```

### 1. Exact Integer-Cent `Decimal` MRR Waterfall & Prioritized Dunning Recovery Queue

Every recurring-revenue computation executes in exact signed integer cents ($\mathbb{Z}$) after parsing raw amounts via `Decimal(str(value))` with `ROUND_HALF_UP` (never binary floats):

- **Exact MRR Waterfall Conservation Identity (`mrr_conservation_verified: True`):**
  $$\text{ending\_mrr\_cents} \equiv \text{starting\_mrr\_cents} + \text{new\_mrr\_cents} + \text{expansion\_mrr\_cents} + \text{reactivation\_mrr\_cents} - \text{contraction\_mrr\_cents} - \text{churned\_mrr\_cents}$$
  - Annualized Recurring Revenue derives identically in integer cents: $\text{arr\_cents} = 12 \times \text{ending\_mrr\_cents}$.
  - Multi-interval subscriptions (e.g., quarterly `/ 3`, annual `/ 12`) are normalized once via `Decimal` (`ROUND_HALF_UP`) into canonical integer-cent MRR before waterfall aggregation so every component sums identically with `0c` residual.
- **Mathematically Bounded Retention & Growth Velocity Metrics:**
  - **Gross Revenue Retention (`grr_pct`):** Measures retained starting cohort revenue excluding expansion:
    $$\text{GRR} = \operatorname{clamp}_{[0, 100]}\!\left(\frac{\text{starting} - \text{contraction} - \text{churned}}{\text{starting}} \times 100\right)$$
    guaranteeing $0 \le \text{grr\_pct} \le 100$ unconditionally.
  - **Net Revenue Retention (`nrr_pct`):** Measures retained starting cohort revenue including expansion:
    $$\text{NRR} = \frac{\text{starting} + \text{expansion} - \text{contraction} - \text{churned}}{\text{starting}} \times 100$$
    Since $\text{expansion\_mrr\_cents} \ge 0$, the invariant $\text{grr\_pct} \le \text{nrr\_pct}$ holds unconditionally across every valid dataset.
  - **SaaS/DTC Quick Ratio (`quick_ratio`):** Computes $\frac{\text{new} + \text{expansion} + \text{reactivation}}{\text{contraction} + \text{churned}}$ (returning `null` / explicit sentinel when contraction + churn equals `0`, avoiding division-by-zero exceptions or `Infinity` JSON serialization bugs).
- **Prioritized Dunning Recovery Queue (`dunning_recovery_queue`):**
  - Isolates past-due / failed-payment subscriptions from voluntary cancellations, scores expected recoverable MRR in exact integer cents, and sorts items deterministically in descending revenue-at-risk / recovery priority order.
  - Preserves verbatim source citations (e.g., `[subscriptions.csv:14]`) and pseudonymizes subscriber identifiers (`pii_redacted`) so sensitive customer billing info never leaks into audit exports or LLM prompts.
- **Per-Plan Conservation (`by_plan`):** Partitions active subscribers and ending MRR across subscription plans so plan totals reconcile identically to portfolio `ending_mrr_cents`.

### 2. Complete Deterministic 51-Jurisdiction US Statutory Economic Nexus Registry

The economic nexus engine embeds a complete, declarative, offline **51-jurisdiction US statutory threshold registry** (`50 states + DC`, asserting `jurisdiction_count == 51`) with zero external API calls:

| Statutory Rule Type | Trigger Predicate | Representative Jurisdictions |
|---|---|---|
| `SALES_ONLY` | $\text{gross\_sales\_cents} \ge T_{\text{sales}}$ | `CA` (`$500k`), `TX` (`$500k`), `FL` (`$100k`), `WA` (`$100k`), `PA` (`$100k`), `CO` (`$100k`), and other states that repealed transaction-count legs |
| `SALES_OR_TXNS` | $\text{gross\_sales\_cents} \ge T_{\text{sales}} \;\lor\; \text{order\_count} \ge T_{\text{txns}}$ | Disjunctive Wayfair jurisdictions retaining dual thresholds (e.g., `$100k` or `200` transactions such as `GA`, `IL`, `MD`, `NC`, `NJ`, `VA`, `DC`) |
| `SALES_AND_TXNS` | $\text{gross\_sales\_cents} \ge T_{\text{sales}} \;\land\; \text{order\_count} \ge T_{\text{txns}}$ | **`NY` (New York)** — uniquely requires **both** `$500,000` gross sales **and** `100` transactions |
| `NO_STATE_SALES_TAX` | Never triggers statewide sales tax (`$0` state exposure) | **`AK`, `DE`, `MT`, `NH`, `OR`** (`exempt_states`; Alaska carries an explicit local-municipality remote-seller advisory note) |

Four deterministic invariants govern every `NexusAuditReport`:

1. **Exact Cross-State Gross Sales Conservation (`sales_conservation_verified: True`):**
   $$\sum_{s \in \text{states}} \text{gross\_sales\_cents}_s \equiv \text{total\_gross\_sales\_cents}, \qquad \sum_{s \in \text{states}} \text{order\_count}_s \equiv \text{total\_orders}$$
   All state dollar totals are accumulated in exact integer cents (`Decimal(str(x))`, `ROUND_HALF_UP`), guaranteeing `0c` cross-state reconciliation drift.
2. **Disjoint Actionable State Classification:**
   - Already-registered jurisdictions (`registered_states`) report `$0.00` uncollected exposure.
   - No-state-sales-tax jurisdictions (`exempt_states`: `AK`, `DE`, `MT`, `NH`, `OR`) never appear in `triggered_states` or `approaching_states` and always carry `0` cents of statewide back-tax exposure.
   - Unregistered jurisdictions crossing their statutory predicate enter `triggered_states`; unregistered jurisdictions within the configurable approaching warning band (default `>= 80%` of sales or transaction threshold) enter `approaching_states` so operators can register *before* retrospective liability begins.
3. **Conservative Back-Tax Exposure Estimation:**
   - For each unregistered `triggered_states` entry, the engine computes a conservative integer-cent back-tax liability estimate using published state + average-local combined tax rates applied to unregistered taxable/excess sales, sums them with exact conservation into `total_estimated_exposure_cents`, and emits an explicit non-legal-advice disclaimer for CPA / SALT counsel review.
4. **Prioritized Registration Queue (`registration_queue`):**
   - Ranks `TRIGGERED` states ahead of `APPROACHING` states, breaking ties deterministically by descending `estimated_exposure_cents`, descending `gross_sales_cents`, and alphabetical `state_code`, preserving verbatim order citations (e.g., `[orders_2026.csv:19]`).

### 3. Full Quad-Facade Parity, `@omni-one/sdk-ts` v3.1.0 & Browser Daily Close PWA CFO Studio

Following [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), and [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md), both v3.1 engines integrate cleanly into existing modular packages without bloating thin top-level facades or altering v1.0–v3.0 golden close digests:

| Surface | Modules / Entrypoints | v3.1 Parity Addition |
|---|---|---|
| **MCP v3.1 (`42 tools · 21 URIs`)** | `src/omni_one/mcp_server.py` -> `src/omni_one/mcp/{tools,resources}.py` | Recurring revenue & US economic nexus MCP tools and read-only URI resources (`42` tools, `21` URIs total) |
| **CLI** | `src/omni_one/cli.py` -> `src/omni_one/cli_commands/sidecars.py` | Deterministic JSON / Markdown / Terminal commands for subscription MRR waterfall and 51-state nexus audit |
| **REST API** | `src/omni_one/api/ops.py` -> `src/omni_one/api/routes/seller_sidecars.py` | `POST /api/v1/seller/subscriptions` & `POST /api/v1/seller/nexus` |
| **Python SDK** | `src/omni_one/client.py` -> `src/omni_one/sdk/ops_sidecars.py` | Local + HTTP bit-for-bit parity client methods |
| **TypeScript SDK (`v3.1.0`)** | `sdks/ts/package.json`, `sdks/ts/src/{index,close}.ts`, `sdks/ts/tests/run.mjs` | Zero-dependency fetch client: `SDK_VERSION = "3.1.0"`, `29` `ENDPOINTS` (`sellerSubscriptions`, `sellerNexus`), 8 strongly typed interfaces, `analyzeSubscriptions()`, `auditNexus()` |
| **Browser Daily Close PWA CFO Studio** | `web/close/index.html`, `web/close/app.js` | Offline-first interactive CFO Studio bringing executive CFO health, Recurring Revenue waterfall/dunning, and Economic Nexus compliance into the local browser PWA |

### Architecture Comparison Summary

| Criterion | Third-Party Cloud SaaS (ProfitWell/Avalara) | Ad-Hoc Spreadsheets / LLM Prompt Math | **Pure Local-First Integer-Cent Engines + Full Surface Parity (Chosen)** |
|---|---|---|---|
| Cost & data sovereignty | Paid SaaS + full order/subscriber upload | Free, high error rate | **`$0`, 100% local/offline, zero external network calls** |
| MRR waterfall exactness (`0c` drift) | Opaque black-box definitions | Prone to IEEE-754 float drift & `GRR > 100%` | **Verified `mrr_conservation_verified: True`, `0 <= GRR <= 100`, `GRR <= NRR`** |
| US statutory nexus coverage | Cloud lookup only | Incomplete / stale spreadsheets | **Complete declarative 51-jurisdiction registry (`50 states + DC`), exact `sales_conservation_verified: True`** |
| Verbatim audit provenance | Summarized dashboards | Manual copy-paste | **Verbatim `[file:line]` citations preserved end-to-end across MCP, CLI, REST, Python & TS SDKs** |

---

## Consequences

### Positive
- **Zero-penny-drift recurring revenue accounting:** DTC subscription operators get CPA- and investor-ready MRR waterfalls, bounded GRR/NRR/Quick Ratio metrics, and an immediate dollar-ranked dunning recovery queue with zero float noise and zero LLM arithmetic.
- **Proactive Wayfair compliance protection:** Multi-state US sellers receive early warning (`approaching_states`) before crossing statutory thresholds and quantified, prioritized registration queues (`triggered_states`, `registration_queue`) when exposure already exists — all without uploading customer order PII to third-party tax clouds.
- **Complete 6-surface ecosystem parity:** AI agents (MCP v3.1 `42 tools · 21 URIs`), terminal workflows (CLI), server integrations (REST API + Python SDK), TypeScript/browser apps (`@omni-one/sdk-ts` v3.1.0 with `29` endpoints and zero runtime dependencies), and non-technical operators (Browser Daily Close PWA CFO Studio) share one canonical schema and exact mathematical contract.
- **Zero regression on existing contracts:** Both engines ship strictly as additive pure sidecars ([ADR-0002](./0002-pure-sidecar-contract-stability.md)); golden v1.0–v3.0 Daily Close KPIs (`GMV $274.00`, `true_profit $169.09`), VCP v1 digests, and generated OpenAPI 1.1.0 snapshot contracts (`sdks/gen/`) remain untouched.

### Trade-offs & Mitigations
- **Statutory sales-tax thresholds evolve by state legislation:** State legislatures periodically repeal 200-transaction legs or revise dollar thresholds, and local municipal rules (notably Alaska's ARSSTC remote-seller framework and Colorado home-rule cities) add nuance beyond statewide rates. *Mitigation:* Store all 51 jurisdictions in a single declarative, human-auditable registry table with explicit rule types (`SALES_ONLY`, `SALES_OR_TXNS`, `SALES_AND_TXNS`, `NO_STATE_SALES_TAX`), emit explicit non-legal-advice CPA disclaimers on every report, and enforce registry completeness (`len == 51`) in unit tests so annual statutory refreshes are one-file diff reviews.
- **Dunning recovery probabilities are estimates, not bank guarantees:** Expected recovery dollars depend on retry timing, issuer decline codes, and customer card-updater adoption. *Mitigation:* Report both exact contractual past-due `mrr_cents` and clearly labeled deterministic expected-recovery estimates with transparent, overridable recovery assumptions.
- **Expanding surface area across 6 clients:** Maintaining schema parity across MCP, CLI, REST, Python SDK, TypeScript SDK, and PWA adds synchronization discipline. *Mitigation:* Enforce automated offline contract suites on every surface (`sdks/ts/tests/run.mjs`, `sdks/gen/typescript/tests/contract.mjs`, `sdks/gen/regen.py`, and Python unit/property suites) as mandatory verification gates.

---

## Verification

| Invariant | Source Location | Enforcing Tests / Checks |
|---|---|---|
| Exact integer-cent MRR waterfall (`starting + new + expansion + reactivation - contraction - churned == ending`), `0 <= GRR <= 100`, `GRR <= NRR`, prioritized dunning queue | `src/omni_one/packs/subscription_metrics.py`, `sdks/ts/src/index.ts` | `tests/unit/test_subscription_metrics.py`, `node sdks/ts/tests/run.mjs` |
| Complete 51-jurisdiction US statutory registry (`50 states + DC`, NY `SALES_AND_TXNS`, AK/DE/MT/NH/OR `NO_STATE_SALES_TAX`), exact cross-state sales conservation (`sales_conservation_verified: True`), exposure & registration queue | `src/omni_one/packs/nexus_monitor.py`, `sdks/ts/src/index.ts` | `tests/unit/test_nexus_monitor.py`, `node sdks/ts/tests/run.mjs` |
| `@omni-one/sdk-ts` v3.1.0 parity (`SDK_VERSION === "3.1.0"`, `29` endpoints, zero runtime deps, `analyzeSubscriptions()`, `auditNexus()`, retry/400/citation passthrough) | `sdks/ts/package.json`, `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts`, `sdks/ts/tests/run.mjs` | `node sdks/ts/tests/run.mjs` |
| Generated OpenAPI 1.1.0 snapshot & TS generated client stability (untouched) | `sdks/gen/openapi_snapshot.json`, `sdks/gen/typescript/client_generated.ts` | `node sdks/gen/typescript/tests/contract.mjs`, `python3 sdks/gen/regen.py` |
| Quad-Facade parity (MCP v3.1 `42 tools · 21 URIs`, CLI, REST, Python SDK, Browser PWA CFO Studio) | `src/omni_one/mcp/`, `src/omni_one/cli_commands/`, `src/omni_one/api/routes/`, `src/omni_one/sdk/`, `web/close/` | Python MCP/API/CLI/SDK suites, `web/close/tests_smoke.py` |
| ADR-0012 index & relative Markdown link integrity | `docs/adr/0012-recurring-revenue-and-economic-nexus.md`, `docs/adr/README.md` | `python3 scripts/check_docs_links.py` |

```bash
node sdks/ts/tests/run.mjs
node sdks/gen/typescript/tests/contract.mjs
python3 sdks/gen/regen.py
python3 scripts/check_docs_links.py
```
