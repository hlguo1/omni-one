# ADR-0015: B2B Wholesale AR Aging (ASC 326 CECL) & Promo / Discount-Stacking Margin Auditor Architecture

- **Status:** Accepted (Omni-One v3.4)
- **Date:** 2026-12-07
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0001](./0001-zero-llm-arithmetic.md), [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md), [ADR-0005](./0005-self-verifying-audit-packets.md), [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md), [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md), [ADR-0012](./0012-recurring-revenue-and-economic-nexus.md), [ADR-0013](./0013-payout-reconciliation-and-chargeback-shield.md), [ADR-0014](./0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md)

---

## Status

**Accepted (Omni-One v3.4)** — Establishes two pure deterministic commercial-credit and promotional-margin sidecar engines — **B2B Wholesale AR Aging & ASC 326 CECL Credit-Risk Monitor (`ar_aging-1.0`)** and **Promo, Coupon & Discount-Stacking Margin Auditor (`promo-1.0`)** — engineered with exact integer-cent `Decimal` arithmetic (`0c` bucket, account, CECL allowance, discount, and P&L conservation drift), deterministic monotonic aging-tier ASC 326 CECL reserve schedules, hard credit-limit hold enforcement, exact rational `fractions.Fraction` Hamilton Largest-Remainder stacked-code apportionment, negative-margin bleed and leaked VIP/staff code detection, zero LLM arithmetic, zero external runtime dependencies, and full parity across all nine v3.4 ecosystem delivery surfaces:

1. **MCP v3.4 Surface (`48 tools · 27 URIs · 4 prompts`):** `src/omni_one/mcp_server.py` -> `src/omni_one/mcp/` (`tools.py`, `resources.py`, `prompts.py`).
2. **CLI Surface (`ar-aging`, `promo-audit`):** `src/omni_one/cli.py` -> `src/omni_one/cli_commands/sidecars.py`.
3. **REST API Surface:** `src/omni_one/api/ops.py` -> `src/omni_one/api/routes/seller_sidecars.py` (`POST /api/v1/seller/ar-aging`, `POST /api/v1/seller/promo-audit`).
4. **Python SDK Surface:** `src/omni_one/client.py` -> `src/omni_one/sdk/` (bit-for-bit local + HTTP parity).
5. **TypeScript SDK (`@omni-one/sdk-ts` v3.4.0):** `sdks/ts/package.json`, `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` (`35` endpoints, `auditArAging()`, `auditPromoMargins()`, 9 strongly typed interfaces, zero runtime dependencies, `238` offline smoke checks).
6. **30-Engine Benchmark Suite:** `benchmarks/bench_suite.py` & `docs/BENCHMARKS.md` (deterministic latency, throughput, and exact conservation invariants across all 30 Seller OS engines).
7. **~3,000 Algebraic Property Proofs:** `tests/unit/test_property_invariants*.py` (seedable stdlib-only algebraic conservation, Hamilton apportionment, CECL monotonicity, and credit-hold property proofs).
8. **Root `ARCHITECTURE.md` & OSS Governance:** `ARCHITECTURE.md`, `CONTRIBUTING.md`, `SECURITY.md`, and `.github/` community & CI governance standards.
9. **Showcase Edition 3.4:** `web/index.html` (offline-capable interactive Showcase highlighting v3.4 B2B Wholesale AR Aging / CECL Credit Control and Promo Stacking Margin Auditing).

---

## Context

By v3.3, Omni-One's Quad-Facade Seller OS ([ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md) through [ADR-0014](./0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md)) delivered tied-out GAAP 3-statement financial packages, multi-warehouse inventory rebalancing, multi-processor payout reconciliation, Visa VAMP / Mastercard ECP chargeback defense, recurring MRR waterfalls, and 51-jurisdiction economic nexus compliance. Yet omnichannel brands scaling into **B2B wholesale retail distribution** (Net-30 / Net-45 / Net-60 stockists, Faire/direct purchase orders) and **high-velocity promotional commerce** (Shopify/WooCommerce discount codes, influencer drops, VIP retention offers, staff perks) continued to lose substantial cash and contribution margin through two unmonitored operational blind spots:

1. **B2B Wholesale AR Aging Drift, Non-Compliant Bad-Debt Guesses & Unenforced Credit Limits:**
   - When sellers extend Net-30/Net-60 trade credit to retail stockists, Accounts Receivable rapidly becomes the single largest working-capital asset on the Balance Sheet ([ADR-0014](./0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md)).
   - Ad-hoc AR aging spreadsheets fail in three compounding ways:
     1. *Floating-point bucket and sub-ledger drift:* Invoices split across `Current`, `1–30`, `31–60`, `61–90`, and `90+` days-past-due buckets silently disagree with customer sub-ledger totals or the Balance Sheet AR control line when partial payments, credit memos, or float rounding drift by cents.
     2. *Un-auditable bad-debt reserves under FASB ASC 326 (CECL):* Under US GAAP ASC 326 (*Current Expected Credit Losses*), companies must record lifetime expected credit losses prospectively using a defensible aging-tier loss-rate matrix — not wait until a buyer declares bankruptcy and write off an invoice ad hoc. Guessing a flat reserve percentage or letting an LLM summarize "delinquency risk" violates GAAP auditability and breaks `Net Realizable AR == Open AR - CECL Allowance`.
     3. *Soft warnings instead of hard credit holds:* Without deterministic credit-limit enforcement, fulfillment teams continue shipping fresh Net-30 POs to accounts already exceeding their approved credit ceiling (`open_ar > credit_limit`) or carrying 90+ day delinquent balances, multiplying uncollectible exposure.

2. **Discount Stacking, Negative-Margin Bleed & Leaked VIP / Staff Coupon Codes:**
   - DTC brands run overlapping promotional calendars (`WELCOME15`, `VIP35`, influencer codes, bundle markdowns, and internal `STAFF50` employee perks). Browser coupon extensions automatically scrape and inject restricted VIP/staff codes at checkout, and misconfigured cart rules allow multi-code stacking (`STAFF50 + VIP35 + WELCOME15`).
   - Naive marketing analytics tools fail CFO margin governance in three critical ways:
     1. *Double-counted or lost pennies across stacked promo codes:* When two or three codes stack on a single checkout order, attributing the full order discount to every code inflates total reported discounts (`sum(code_discounts) > actual_discounts`), whereas naive independent float splitting (`total_discount / k` rounded independently) leaks or creates orphan pennies (`$64.00 / 3 = $21.33 x 3 = $63.99`, dropping `$0.01`).
     2. *Gross-sales vanity vs. post-promo negative-margin bleed:* Reporting "promo-driven GMV" ignores COGS, marketplace/payment fees, and outbound shipping. A 50%-off code or 3-code stack regularly drives order contribution profit strictly below zero (`gross - discount - cogs - fees - shipping < 0`), meaning the merchant pays cash out of pocket to ship every order.
     3. *Unnoticed VIP / staff code leaks:* Internal employee or private VIP codes leaked to public coupon aggregators rack up dozens of unauthorized redemptions before manual finance reviews notice margin compression at month-end.

---

## Decision

Omni-One v3.4 introduces two pure, stdlib-only deterministic sidecar engines governed by [ADR-0001](./0001-zero-llm-arithmetic.md) (Zero-LLM Arithmetic), [ADR-0002](./0002-pure-sidecar-contract-stability.md) (Pure-Sidecar Isolation), and [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md) (Exact Integer Minor Units & Rational Hamilton Apportionment), exposed uniformly across the Quad-Facade architecture (MCP v3.4, CLI, REST API, Python SDK), `@omni-one/sdk-ts` v3.4.0 (`35` endpoints), 30-engine benchmarks, ~3,000 algebraic property proofs, root `ARCHITECTURE.md` / OSS governance, and Showcase Edition 3.4.

```text
  B2B Wholesale Open Invoices + Account Credit Limits            Order Ledger + Promo Rules + Stacked Coupon Codes
  (As-of Date, Due Dates, Net Terms, CECL Tier Matrix)           (Gross Sales, Discounts, COGS, Fees, Shipping, Types)
                         │                                                               │
                         ▼  Decimal(str(x)) + ROUND_HALF_UP                              ▼  fractions.Fraction Hamilton Method
  ┌────────────────────────────────────────────────────────┐    ┌─────────────────────────────────────────────────────────┐
  │  B2B Wholesale AR Aging & ASC 326 CECL Monitor         │    │  Promo, Coupon & Discount-Stacking Margin Auditor       │
  │  (src/omni_one/packs/ar_aging.py)                      │    │  (src/omni_one/packs/promo_auditor.py)                  │
  │  ├── Schema: ar_aging-1.0                              │    │  ├── Schema: promo-1.0                                  │
  │  ├── Exact 5-Tier Integer-Cent Aging Buckets:          │    │  ├── Exact Hamilton Largest-Remainder Apportionment     │
  │  │   CURRENT | 1-30 | 31-60 | 61-90 | OVER_90 DPD      │    │  │   Across Multi-Code Stacked Orders (0c residual):      │
  │  ├── Unconditional AR Conservation (0c drift):         │    │  │   sum(code_shares) == order_discount (quota-fair)    │
  │  │   sum(buckets) == sum(accounts) == total_open_ar    │    │  ├── Exact Discount & P&L Conservation (0c drift):      │
  │  │   ar_conservation_verified: True                    │    │  │   discount_conservation_verified: True (0c resid.)   │
  │  ├── Deterministic Monotonic ASC 326 CECL Schedule:    │    │  │   profit_conservation_verified: True (0c resid.)     │
  │  │   0.5% | 2.0% | 8.0% | 25.0% | 65.0%                │    │  │   net_profit = gross - discount - cogs - ship - fee  │
  │  │   allowance_conservation_verified: True             │    │  ├── Negative-Margin Bleed & Cap-Breach Catching:       │
  │  │   net_realizable_ar == total_open_ar - bad_debt     │    │  │   Flags orders/codes with net_profit_cents < 0       │
  │  ├── Hard Credit-Shield Enforcement Gate:              │    │  ├── Leaked VIP / Staff & Stacking-Abuse Detection:     │
  │  │   CREDIT_HOLD / OVER_LIMIT / PAST_DUE_STOP          │    │  │   LEAKED_CODE_SPIKE, STACKING_ABUSE, REVOKE_LEAKED   │
  │  └── Prioritized Collections Queue + [ar:row] Cites    │    │  └── Prioritized Action Queue + [orders:row] Citations  │
  └──────────────────────────┬─────────────────────────────┘    └───────────────────────────┬─────────────────────────────┘
                             │                                                              │
                             └──────────────────────────────┬───────────────────────────────┘
                                                            ▼
              ┌────────────────────────────────────────────────────────────────────────────────────────┐
              │                     Full v3.4 Quad-Facade & 9-Surface Ecosystem Parity                 │
              │  • MCP v3.4 (48 tools · 27 URIs · 4 prompts)    • @omni-one/sdk-ts v3.4.0 (35 EP)      │
              │  • CLI (`omni-one ar-aging`, `promo-audit`)     • 30-Engine Benchmarks                 │
              │  • REST API (`/seller/ar-aging`, `/promo-audit`)• ~3,000 Algebraic Property Proofs     │
              │  • Python SDK (local + HTTP bit-for-bit parity) • ARCHITECTURE.md + OSS Governance     │
              │  • Showcase Edition 3.4 (`web/index.html`)                                             │
              └────────────────────────────────────────────────────────────────────────────────────────┘
```

### 1. B2B Wholesale AR Aging & ASC 326 CECL Credit-Risk Monitoring (`ar_aging-1.0`)

Every wholesale invoice, partial payment, credit limit, and CECL loss rate in `src/omni_one/packs/ar_aging.py` executes strictly in signed integer cents ($\mathbb{Z}$) parsed via `Decimal(str(x))` (`ROUND_HALF_UP`, rejecting `bool`, `NaN`, and `±Inf`):

- **Exact Integer-Cent Bucket & Account Conservation (`ar_conservation_verified: True`):**
  Every open invoice with `open_cents > 0` is deterministically assigned to exactly one mutually exclusive aging bucket by exact calendar days past due (`dpd = (as_of_date - due_date).days`):
  - `CURRENT` (`dpd <= 0`), `DAYS_1_30` (`1 <= dpd <= 30`), `DAYS_31_60` (`31 <= dpd <= 60`), `DAYS_61_90` (`61 <= dpd <= 90`), `DAYS_OVER_90` (`dpd > 90`).
  - Before returning, the engine unconditionally asserts exact sub-ledger and control-total conservation with `0c` drift:
    $$\sum_{b \in \text{buckets}} \text{amount\_cents}_b \;\equiv\; \sum_{a \in \text{accounts}} \text{open\_ar\_cents}_a \;\equiv\; \text{total\_open\_ar\_cents}$$
    $$\text{current\_ar\_cents} + \text{past\_due\_cents} \;\equiv\; \text{total\_open\_ar\_cents}$$
    $$\forall a \in \text{accounts}:\; \sum_{b} \text{aging\_buckets\_cents}_{a,b} \;\equiv\; \text{open\_ar\_cents}_a, \quad \text{available\_credit}_a \equiv \text{credit\_limit}_a - \text{open\_ar}_a$$
  - Why must bucket and account sums tie out unconditionally to `0c`? Because the AR aging schedule is the supporting sub-ledger behind the Balance Sheet `accounts_receivable` control account ([ADR-0014](./0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md)). Even a single penny of un-bucketed or double-counted AR breaks financial statement tie-out during CPA audit or asset-backed lending (ABL) borrowing-base certification.

- **Deterministic Aging-Tier ASC 326 CECL Allowances (`allowance_conservation_verified: True`):**
  Under FASB ASC 326 (CECL), credit-loss reserves follow a deterministic, strictly monotonic aging-tier loss-rate schedule (`CECL_RESERVE_RATES_PCT`): `CURRENT = 0.5%`, `DAYS_1_30 = 2.0%`, `DAYS_31_60 = 8.0%`, `DAYS_61_90 = 25.0%`, `DAYS_OVER_90 = 65.0%`. Exact integer-cent allowances are conserved identically across buckets and Net Realizable AR:
  $$\sum_{b \in \text{buckets}} \text{cecl\_allowance\_cents}_b \;\equiv\; \text{bad\_debt\_allowance\_cents}$$
  $$\text{net\_realizable\_ar\_cents} \;\equiv\; \text{total\_open\_ar\_cents} - \text{bad\_debt\_allowance\_cents}$$
  In the seed-42 wholesale demo (`$51,800.00` open AR across `10` open invoices and `6` accounts, `43.34%` past due), the deterministic CECL reserve is `$4,852.75` (`9.37%` effective rate) yielding `$46,947.25` Net Realizable AR (`0c` drift), alongside the exact `2/10 NET 30` early-pay implied APR benchmark (`(2/98) * (360/20) = 36.73%`). Why deterministic aging-tier CECL rates rather than opaque ML/LLM risk scores? Auditors and commercial lenders require reproducible, inspectable reserve schedules where every cent of expected credit loss traces directly to open invoice aging buckets and verbatim `[ar:row]` citations.

- **Hard Credit-Limit & Delinquency Enforcement (`credit_shield_hold`, `blocked_account_count`):**
  Each wholesale account carries an explicit `credit_limit_cents`. Any account exceeding its approved credit limit (`open_ar_cents > credit_limit_cents` -> `OVER_LIMIT`, `over_limit_cents > 0`), carrying `61–90d` past-due balances (`PAST_DUE_STOP`), or carrying `>90d` delinquent invoices (`CREDIT_HOLD`, e.g., `108` days past due) immediately triggers `credit_shield_hold: True`, appends to `credit_holds`, and rises to the top of `collections_queue` (`FINAL_DEMAND_HOLD` -> `FIRM_NOTICE` -> `FRIENDLY_REMINDER`). Unlike advisory risk labels, a deterministic boolean credit-shield gate integrates cleanly with fulfillment ERP/WMS checks to halt outgoing shipments until past-due cash clears.

- **Safe Liquidity Ratios & Verbatim Citations:**
  `dso_days` and `credit_utilization_pct` safely emit `None` (`null` in JSON) whenever denominators (credit sales or credit limits) are zero or non-positive — never `NaN` or `Infinity` — while every invoice and `collections_queue` item retains verbatim `[ar:row]` / `[file:line]` citations.

### 2. Promo, Coupon & Discount-Stacking Margin Auditing (`promo-1.0`)

Every discounted order, promo code, and multi-code stacked checkout in `src/omni_one/packs/promo_auditor.py` executes in exact integer cents ($\mathbb{Z}$) and exact rationals ($\mathbb{Q}$ via `fractions.Fraction`), extending the platform-wide apportionment architecture established in [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md):

- **Exact Rational Hamilton Largest-Remainder Apportionment Across Stacked Codes (`discount_conservation_verified: True`):**
  When an order applies $k \ge 2$ stacked promo codes $(c_0, \dots, c_{k-1})$ with total realized order discount $D \in \mathbb{Z}_{\ge 0}$ cents (and similarly net revenue, net profit, and excess discount above cap):
  1. Compute exact rational quotas $q_i = \frac{D \cdot W_i}{\sum_{j=0}^{k-1} W_j} \in \mathbb{Q}$ using Python stdlib `fractions.Fraction`.
  2. Assign integer floors $f_i = \lfloor q_i \rfloor$ and exact fractional remainders $r_i = q_i - f_i \in [0, 1)$.
  3. Distribute the exact remaining penny count $L = D - \sum_{i=0}^{k-1} f_i \in \{0, \dots, k-1\}$ by sorting candidates deterministically by `(-r_i, code_i)` and adding `+1c` to the top $L$ codes.
  - **Concrete Seed-42 Example (`ORD-Q4-1011`, stacked `BUNDLE20 + WELCOME15`):** A `$41.65` (`4165c`) stacked discount on a `$119.00` order splits into exact integer shares `BUNDLE20: 2083c` + `WELCOME15: 2082c = 4165c` (`0c` residual), while its `-$8.19` (`-819c`) negative net profit splits into `-410c + -409c = -819c` (`0c` residual), satisfying exact conservation ($\sum_i a_i \equiv D$) and quota-rule fairness ($\lfloor q_i \rfloor \le a_i \le \lceil q_i \rceil$, max equal-weight spread $\le 1\text{ cent}$).
  - Across the entire order ledger, `discount_conservation_verified: True` (`discount_conservation_residual_cents === 0`) asserts unconditionally:
    $$\sum_{c \in \text{by\_code}} \text{discount\_cents}_c \;\equiv\; \text{total\_promo\_discount\_cents}$$
  - Why Hamilton Largest-Remainder instead of double-counting or last-code plugs? Double-counting breaks CFO P&L roll-ups (`sum(code discounts) != GL contra-revenue`), while naive independent rounding leaks pennies on every odd-cent or `1/3` stacked split and last-code plugs arbitrarily bias whichever code sorts last.

- **Exact Post-Promo P&L Conservation (`profit_conservation_verified: True`) & Negative-Margin Bleed Detection:**
  Every order and the full report enforce exact integer-cent contribution accounting (`profit_conservation_residual_cents === 0`):
  $$\text{net\_revenue\_cents} = \text{gross\_price\_cents} - \text{discount\_cents}$$
  $$\text{net\_profit\_cents} = \text{net\_revenue\_cents} - \text{cogs\_cents} - \text{shipping\_cents} - \text{fee\_cents}$$
  Whenever `net_profit_cents < 0`, the engine records exact `negative_margin_bleed_cents = -net_profit_cents`, flags `NEGATIVE_MARGIN_BLEED` on orders and codes, and computes exact excess discount above `max_discount_cap_pct` (`excess_discount_above_cap_cents`) and annualized `projected_30d_margin_saved_cents`. In the seed-42 demo (`19` orders, `15` promo / `3` stacked), `FALL10` generates healthy `+47.79%` margin (`+$146.23`), whereas leaked `VIP40` (`-15.56%` margin, `-$88.23` bleed) and stacked `BUNDLE20+WELCOME15` (`-10.76%` margin, `-$25.52` bleed) account for `$113.75` of negative-margin bleed and `$763.93` in projected 30-day recoverable margin.

- **Deterministic Leaked VIP / Staff Code & Stacking-Abuse Detection:**
  Restricted codes (`is_restricted: True`, e.g., `VIP40` / `STAFF*`) exceeding `leak_usage_threshold` (default `5` orders) trigger `LEAKED_CODE_SPIKE` and surface as `priority: 1` `REVOKE_LEAKED_CODE` actions ahead of `DISABLE_STACKING` (`STACKING_ABUSE`) and `CAP_DISCOUNT` (`BELOW_MARGIN_FLOOR`) in `action_queue`. Every code row, stacked combination, and remediation item preserves verbatim `[orders:row]` evidence citations.

### 3. Full Quad-Facade & Ecosystem Parity Across All 9 v3.4 Surfaces

Following [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md), [ADR-0012](./0012-recurring-revenue-and-economic-nexus.md), [ADR-0013](./0013-payout-reconciliation-and-chargeback-shield.md), and [ADR-0014](./0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md), v3.4 ships full cross-surface parity while keeping all thin facade boundaries intact and v1.0–v3.3 golden contracts untouched:

| Surface | Modules / Entrypoints | v3.4 Parity Addition |
|---|---|---|
| **MCP v3.4 (`48 tools · 27 URIs · 4 prompts`)** | `src/omni_one/mcp_server.py` -> `src/omni_one/mcp/{tools,resources,prompts}.py` | B2B AR Aging / ASC 326 CECL & Promo Margin Auditor MCP tools and read-only URI resources (`48` tools, `27` URIs, `4` prompts total) |
| **CLI (`ar-aging`, `promo-audit`)** | `src/omni_one/cli.py` -> `src/omni_one/cli_commands/sidecars.py` | Deterministic JSON / Markdown / Terminal commands `omni-one ar-aging` and `omni-one promo-audit` |
| **REST API** | `src/omni_one/api/ops.py` -> `src/omni_one/api/routes/seller_sidecars.py` | `POST /api/v1/seller/ar-aging` & `POST /api/v1/seller/promo-audit` |
| **Python SDK** | `src/omni_one/client.py` -> `src/omni_one/sdk/` | Local + HTTP bit-for-bit parity methods for B2B AR aging / CECL and promo margin auditing |
| **TypeScript SDK (`@omni-one/sdk-ts` v3.4.0)** | `sdks/ts/package.json`, `sdks/ts/src/{index,close}.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` | Zero-dependency fetch client: `SDK_VERSION = "3.4.0"`, `35` `ENDPOINTS` (`sellerArAging`, `sellerPromoAudit`), 9 strongly typed interfaces (`ArAgingRequest`, `ArAgingBucket`, `ArAccountRiskRow`, `ArCollectionAction`, `ArAgingReport`, `PromoAuditRequest`, `PromoCodeAuditRow`, `PromoActionItem`, `PromoAuditReport`), `auditArAging()`, `auditPromoMargins()` (`238` offline smoke checks) |
| **30-Engine Benchmarks** | `benchmarks/bench_suite.py`, `docs/BENCHMARKS.md` | Expanded deterministic micro-benchmark coverage across all 30 Seller OS engines including `ar_aging` and `promo_auditor` |
| **~3,000 Algebraic Property Proofs** | `tests/unit/test_property_invariants*.py` | Seedable property proofs asserting AR bucket/account conservation, CECL monotonicity & reserve tie-out, hard credit-hold gates, Hamilton stacked-code 0c residual, and post-promo P&L conservation across ~3,000 trials |
| **Root `ARCHITECTURE.md` & OSS Governance** | `ARCHITECTURE.md`, `CONTRIBUTING.md`, `SECURITY.md`, `.github/` | Canonical root architecture blueprint, open-source contributor & security governance standards |
| **Showcase Edition 3.4** | `web/index.html` | Upgraded Showcase Edition 3.4 featuring interactive B2B Wholesale AR Aging / CECL and Promo Stacking Margin Auditor workflows |

### Architecture Comparison Summary

| Criterion | Cloud AR / Promo SaaS (Tesorio / Gaviti / Voucherify) | Spreadsheets / Ad-Hoc Marketing Reports | **Pure Local-First Exact-Decimal Engines + 9-Surface Parity (Chosen)** |
|---|---|---|---|
| Cost & data sovereignty | `$400–$2,500+/mo` SaaS + cloud customer/order upload | Free, high formula-drift & blind-spot risk | **`$0`, 100% local/offline, stdlib-only, zero external deps** |
| AR Aging & ASC 326 CECL accuracy | Opaque credit scores; manual GL reconciliation | Float drift between buckets, sub-ledger & BS; ad-hoc write-offs | **Asserted `0c` bucket/account conservation (`ar_conservation_verified: True`), deterministic CECL (`allowance_conservation_verified: True`) & hard credit holds** |
| Stacked promo attribution & bleed | Double-counted attribution or gross-GMV vanity metrics | Float rounding drift (`$41.64 != $41.65`); misses leaked VIP/staff codes | **Exact `Fraction` Hamilton Largest-Remainder (`0c` residual), `discount_conservation_verified: True`, `profit_conservation_verified: True`, instant leak/bleed flags** |
| Cross-surface delivery parity | Siloed browser dashboards | Static CSV exports | **Single deterministic contract across MCP v3.4 (`48 tools · 27 URIs · 4 prompts`), CLI, REST, Python SDK, `@omni-one/sdk-ts` v3.4 (`35 EP`), 30-Engine Benchmarks, ~3,000 Proofs, `ARCHITECTURE.md` & Showcase 3.4** |

---

## Consequences

### Positive
- **Audit-ready B2B wholesale receivables & ASC 326 CECL compliance:** Wholesale sellers and CPAs produce sub-ledger-reconciled 5-tier AR aging schedules (`ar_conservation_verified: True`), monotonic aging-tier ASC 326 CECL credit-loss allowances (`allowance_conservation_verified: True`, `$4,852.75` on `$51,800.00` open AR -> `$46,947.25` Net Realizable AR in seed-42), explicit `36.73%` `2/10 NET 30` early-pay APR benchmarks, and hard credit-shield holds (`CREDIT_HOLD` / `OVER_LIMIT` / `PAST_DUE_STOP`) before delinquent shipments compound bad debt.
- **Zero-penny-drift stacked-promo governance:** Commerce operators attribute multi-code stacked discounts and net profits with mathematical perfection (`discount_conservation_residual_cents === 0`, `profit_conservation_residual_cents === 0`, quota-rule fairness via Hamilton Largest-Remainder), tie every promo code directly to post-discount net profit (`profit_conservation_verified: True`), and stop negative-margin bleed (`$113.75` across 9 orders, `$763.93` projected 30d savings in seed-42) and leaked internal VIP/staff codes (`REVOKE_LEAKED_CODE`) immediately with verbatim `[orders:row]` citations.
- **Complete 9-surface v3.4 ecosystem & OSS maturity:** AI agents (MCP v3.4 `48 tools · 27 URIs · 4 prompts`), CLI operators (`ar-aging`, `promo-audit`), backend services (REST API + Python SDK), TypeScript/browser consumers (`@omni-one/sdk-ts` v3.4.0 with `35` endpoints and zero runtime dependencies), 30-engine benchmark gates, ~3,000 algebraic property proofs, root `ARCHITECTURE.md` / OSS governance, and Showcase Edition 3.4 all enforce one unified contract.
- **Zero regression on prior contracts:** Both v3.4 engines ship strictly as additive pure sidecars ([ADR-0002](./0002-pure-sidecar-contract-stability.md)); golden v1.0–v3.3 Daily Close KPIs (`GMV $274.00`, `true_profit $169.09`), VCP v1 digests, and the frozen generated OpenAPI 1.1.0 snapshot (`sdks/gen/`) remain bit-for-bit untouched.

### Trade-offs & Mitigations
- **Aging-tier CECL matrices simplify macroeconomic PD/LGD modeling:** Large public banks model ASC 326 lifetime losses using multi-factor macroeconomic transition matrices, whereas deterministic aging-tier loss-rate schedules apply fixed percentages per aging bucket (`0.5% / 2.0% / 8.0% / 25.0% / 65.0%`). *Mitigation:* FASB ASC 326 explicitly sanctions loss-rate aging matrices for trade accounts receivable; keeping deterministic aging-tier schedules guarantees exact integer-cent conservation and full audit reproducibility across every run.
- **Hard credit holds require explicit account credit limits:** Accounts without configured credit limits cannot trigger an `OVER_LIMIT` hold automatically (though `PAST_DUE_STOP` 61–90d and `CREDIT_HOLD` >90d delinquency rules still enforce shipment stops). *Mitigation:* Surface `credit_utilization_pct: null` cleanly (never `NaN`/`Infinity`) when `credit_limit_cents <= 0` so credit managers configure explicit limits per wholesale buyer.
- **Equal-weight Hamilton apportionment on stacked orders without per-code checkout metadata:** When a marketplace export provides only the combined order-level discount and the list of applied codes without per-code discount weights, equal-weight Hamilton apportionment divides realized order metrics symmetrically across the sorted stacked codes (e.g., `4165c -> 2083c + 2082c`, deterministic alphabetical tie-break). *Mitigation:* Exact rational `Fraction` Hamilton apportionment guarantees `0c` conservation residual and strict quota-rule fairness (`<= 1c` spread across equal-weight stacked codes) without last-code plug bias.

---

## Verification

| Invariant | Source Location | Enforcing Tests / Checks |
|---|---|---|
| Exact integer-cent B2B AR bucket & account conservation (`ar_conservation_verified: True`, `0c` drift), deterministic monotonic ASC 326 CECL allowance conservation (`allowance_conservation_verified: True`, `0.5%..65.0%`), hard credit-shield holds (`CREDIT_HOLD`/`OVER_LIMIT`/`PAST_DUE_STOP`), `2/10 NET 30` `36.73%` APR & verbatim `[ar:row]` citations | `src/omni_one/packs/ar_aging.py`, `sdks/ts/src/index.ts` | `tests/unit/test_ar_aging.py`, `tests/unit/test_property_invariants*.py`, `node sdks/ts/tests/run.mjs` |
| Exact rational Hamilton Largest-Remainder stacked-code apportionment (`discount_conservation_verified: True`, `discount_conservation_residual_cents === 0`), exact post-promo P&L conservation (`profit_conservation_verified: True`, `profit_conservation_residual_cents === 0`), negative-margin bleed & leaked VIP/staff code detection & verbatim `[orders:row]` citations | `src/omni_one/packs/promo_auditor.py`, `sdks/ts/src/index.ts` | `tests/unit/test_promo_auditor.py`, `tests/unit/test_property_invariants*.py`, `node sdks/ts/tests/run.mjs` |
| `@omni-one/sdk-ts` v3.4.0 parity (`SDK_VERSION === "3.4.0"`, `35` endpoints, 9 new v3.4 interfaces in `index.ts` & `close.ts`, zero runtime deps, `auditArAging()`, `auditPromoMargins()`, 429 retry, 400 fail-fast, native TS import) | `sdks/ts/package.json`, `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` | `node --check sdks/ts/src/index.ts && node --check sdks/ts/src/close.ts`, `node sdks/ts/tests/run.mjs`, `pytest tests/unit/test_sdk_contract.py` |
| Generated OpenAPI 1.1.0 snapshot & TS generated client stability (untouched) | `sdks/gen/openapi_snapshot.json`, `sdks/gen/typescript/client_generated.ts` | `node sdks/gen/typescript/tests/contract.mjs`, `python3 sdks/gen/regen.py` |
| Full 9-surface parity (MCP v3.4 `48 tools · 27 URIs · 4 prompts`, CLI `ar-aging` & `promo-audit`, REST API, Python SDK, 30-engine benchmarks, ~3,000 algebraic property proofs, root `ARCHITECTURE.md` / OSS governance, Showcase Edition 3.4) | `src/omni_one/mcp/`, `src/omni_one/cli_commands/`, `src/omni_one/api/routes/`, `src/omni_one/sdk/`, `benchmarks/bench_suite.py`, `ARCHITECTURE.md`, `web/index.html` | Python MCP/API/CLI/SDK/property suites, `benchmarks/bench_suite.py` |
| ADR-0015 index & relative Markdown link integrity | `docs/adr/0015-b2b-ar-aging-and-promo-margin-auditor.md`, `docs/adr/README.md` | `python3 scripts/check_docs_links.py` |

```bash
node --check sdks/ts/src/index.ts && node --check sdks/ts/src/close.ts
node sdks/ts/tests/run.mjs
node sdks/gen/typescript/tests/contract.mjs
python3 sdks/gen/regen.py
python3 scripts/check_docs_links.py
PYTHONPATH=src python3 -m pytest tests/unit/test_sdk_contract.py -v
```
