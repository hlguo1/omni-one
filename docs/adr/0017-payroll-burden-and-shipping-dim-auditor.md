# ADR-0017: Employer Payroll Burden (Wage-Cap & Marginal Commissions) & Parcel Shipping Carrier DIM-Weight / GSR Auditor Architecture

- **Status:** Accepted (Omni-One v3.6)
- **Date:** 2026-12-07
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0001](./0001-zero-llm-arithmetic.md), [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md), [ADR-0005](./0005-self-verifying-audit-packets.md), [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md), [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md), [ADR-0012](./0012-recurring-revenue-and-economic-nexus.md), [ADR-0013](./0013-payout-reconciliation-and-chargeback-shield.md), [ADR-0014](./0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md), [ADR-0015](./0015-b2b-ar-aging-and-promo-margin-auditor.md), [ADR-0016](./0016-fpa-budget-variance-and-supplier-scorecard.md)

---

## Status

**Accepted (Omni-One v3.6)** — Establishes two pure deterministic labor-economics and parcel-logistics auditing sidecar engines — **Employer Payroll Burden, Marginal-Bracket Commissions & Balanced Accrual Journal (`payroll-1.0`)** and **Parcel Shipping Carrier DIM-Weight & Guaranteed Service Refund (GSR) Invoice Auditor (`shipping-1.0`)** — engineered with exact integer-cent `Decimal` arithmetic (`0c` conservation drift), exact statutory wage-cap employer tax math (`$168,600` Social Security OASDI / `$7,000` FUTA+SUTA), cliff-free piecewise marginal-bracket commissions with refund clawback, exact `ROUND_CEILING` dimensional-weight math (`ceil(L * W * H / 139)`), non-overlapping shipping recovery bounds (`claimable_refund + optimization_savings <= billed`), zero LLM arithmetic, zero external runtime dependencies, and full parity across all eight v3.6 ecosystem delivery surfaces:

1. **MCP v3.6 Surface (`52 tools · 31 URIs · 4 prompts`):** `src/omni_one/mcp_server.py` -> `src/omni_one/mcp/` (`tools.py`, `resources.py`, `prompts.py`).
2. **CLI Surface (`payroll`, `shipping-audit`):** `src/omni_one/cli.py` -> `src/omni_one/cli_commands/sidecars.py`.
3. **REST API Surface:** `src/omni_one/api/ops.py` -> `src/omni_one/api/routes/seller_sidecars.py` (`POST /api/v1/seller/payroll`, `POST /api/v1/seller/shipping-audit`).
4. **Python SDK Surface:** `src/omni_one/client.py` -> `src/omni_one/sdk/` (bit-for-bit local + HTTP parity).
5. **TypeScript SDK (`@omni-one/sdk-ts` v3.6.0):** `sdks/ts/package.json`, `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` (`39` endpoints, `auditPayrollBurden()`, `auditShippingInvoices()`, 7 strongly typed interfaces, zero runtime dependencies, `282` offline smoke checks).
6. **34-Engine Benchmark Suite:** `benchmarks/bench_suite.py` & `docs/BENCHMARKS.md` (deterministic latency, throughput, and exact conservation invariants across all 34 Seller OS engines).
7. **3,564+ Algebraic Property Proofs:** `tests/unit/test_property_invariants*.py` (seedable stdlib-only algebraic conservation proofs covering statutory wage-cap employer taxes, cliff-free marginal-bracket commissions, balanced payroll accrual journals, `ROUND_CEILING` DIM-weight math, and non-overlapping carrier recovery caps).
8. **Showcase Edition 3.6 — 4th Live Zero-CDN Browser Studio (`#vcp-studio` + `#nexus-studio` + `#runway-studio` + `#poas-studio`):** `web/index.html` (offline-capable zero-CDN interactive Showcase featuring our 4th live zero-CDN browser studio — the **Live RFC-6962 Cryptographic Tamper & Merkle Proof Playground (`#vcp-studio`)** — right alongside `#nexus-studio`, `#runway-studio`, and `#poas-studio`).

---

## Context

By v3.5, Omni-One's Quad-Facade Seller OS ([ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md) through [ADR-0016](./0016-fpa-budget-variance-and-supplier-scorecard.md)) crossed the 50 MCP Tools Milestone with GAAP 3-statement tie-outs, multi-warehouse rebalancing, B2B AR aging / ASC 326 CECL reserves, Hamilton promo auditing, FP&A budget variance / Price-Volume bridges, and 100-point supplier OTIF scorecards. Yet for growing e-commerce and omnichannel brands, the two largest controllable operating cost lines outside COGS — **payroll & sales compensation** and **outbound parcel freight** — remain plagued by quiet cash leaks and spreadsheet errors:

1. **Understated Fully-Loaded Payroll, Broken Wage-Cap Math, Commission Cliff Jumps & Unbalanced Accruals:**
   - Operators budget hires off base salary alone, overlooking `16%–25%` of mandatory employer burden (FICA Social Security, Medicare, FUTA/SUTA, Workers' Compensation, and employer benefits matching), while three mathematical bugs recur in manual payroll sheets:
     1. *Ignoring statutory YTD wage caps (`$168,600` SS / `$7,000` FUTA):* Applying a flat `7.65%` FICA or `3.4%` unemployment rate year-round overstates Q3/Q4 tax accruals on senior hires past `$168,600` Social Security OASDI or employees past `$7,000` FUTA/SUTA — distorting cash forecasts and breaking GL tax-liability reconciliation.
     2. *Commission cliff jumps & missing refund clawbacks:* Retroactive "cliff-rate" commission tables (paying `8%` on *all* dollars the moment a rep crosses `$25,000`) create discontinuous multi-thousand-dollar windfalls from a single `$1` sale and incentivize end-of-month channel stuffing, while failing to deduct refunded orders pays commission on uncollected revenue.
     3. *Unbalanced month-end payroll accrual journals:* Manual spreadsheets rarely tie per-employee gross pay, employer taxes, benefits, direct/indirect labor splits, and department roll-ups into a strictly balanced double-entry accrual journal (`DR == CR`, `0c` imbalance) suitable for immediate GL posting.

2. **Silent Parcel Carrier Overcharges, Float-Drifting DIM-Weight Math & Double-Counted "Recovery" Claims:**
   - Outbound UPS, FedEx, USPS, and DHL invoices silently drain `3%–8%` of GMV through late Guaranteed Service Refund (GSR) deliveries, duplicate tracking lines, erroneous Residential / Address Correction surcharges on commercial addresses, oversized cartons triggering Dimensional-Weight (DIM) penalties, and sub-2 lb parcels routed on expensive ground services. Ad-hoc parcel audit scripts fail in three predictable ways:
     1. *Incorrect DIM-weight rounding:* Carrier tariffs mandate exact ceiling rounding (`ceil(L * W * H / 139)` — *any* fractional pound rounds UP to the next integer pound). Using binary floats (`(L * W * H) / 139`) with round-nearest or floor misclassifies parcels like `16 x 12 x 8` (`1536 / 139 = 11.0503... -> 12 lb`, never `11 lb`), invalidating carrier weight disputes.
     2. *Double-counting refunds and packaging savings (`recoverable > billed`):* When a `$48.50` overnight shipment is delivered late (100% GSR refundable) *and* shipped in an oversized box, naive calculators add `$48.50` GSR refund + `$12.00` carton optimization = `$60.50` "recoverable" on a `$48.50` invoice — eroding CFO trust in the audit.
     3. *Unactionable summaries without carrier claim deadlines:* GSR windows close in **15 calendar days** on UPS and FedEx; without prioritized, ready-to-file dispute tickets citing the exact tracking number, deadline guidance, and `[ship:row]` invoice line, refundable cash expires unclaimed.

---

## Decision

Omni-One v3.6 introduces two pure, stdlib-only deterministic sidecar engines governed by [ADR-0001](./0001-zero-llm-arithmetic.md) (Zero-LLM Arithmetic), [ADR-0002](./0002-pure-sidecar-contract-stability.md) (Pure-Sidecar Isolation), and [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md) (Exact Integer Minor Units), delivered with full Quad-Facade parity across MCP v3.6 (`52 tools · 31 URIs · 4 prompts`), CLI (`payroll`, `shipping-audit`), REST API, Python SDK, `@omni-one/sdk-ts` v3.6.0 (`39 endpoints`), 34-engine benchmarks, 3,564+ algebraic property proofs, and Showcase Edition 3.6 featuring our **4th live zero-CDN browser studio — the Live RFC-6962 Cryptographic Tamper & Merkle Proof Playground (`#vcp-studio`)**.

```text
  Payroll Roster + YTD Wages + Sales & Refund Clawbacks          Parcel Carrier Invoices (UPS / FedEx / USPS / DHL)
  (Base, OT, Prior YTD, Benefits, Direct/Indirect Flag)          (L x W x H, Actual Wt, Billed, Late Min, Surcharges)
                         │                                                                │
                         ▼  Decimal(str(x)) + ROUND_HALF_UP                               ▼  Decimal + ROUND_CEILING (L*W*H/139)
  ┌────────────────────────────────────────────────────────┐    ┌─────────────────────────────────────────────────────────┐
  │  Employer Payroll Burden & Marginal Commissions Engine │    │  Parcel Carrier DIM-Weight & GSR Invoice Auditor        │
  │  (src/omni_one/packs/payroll_burden.py)                │    │  (src/omni_one/packs/shipping_auditor.py)               │
  │  ├── Schema: payroll-1.0                               │    │  ├── Schema: shipping-1.0                               │
  │  ├── Exact Wage-Cap Employer Taxes (ROUND_HALF_UP):    │    │  ├── Exact Rational ROUND_CEILING DIM Weight:           │
  │  │   • FICA SS 6.2% capped @ $168,600 (16,860,000c)    │    │  │   dim_wt = ceil(L * W * H / 139)                     │
  │  │   • Medicare 1.45% uncapped; WC 1.2% uncapped       │    │  │   billable = max(ceil(actual_wt), dim_wt)            │
  │  │   • FUTA+SUTA 3.4% capped @ $7,000 (700,000c)       │    │  ├── Non-Overlapping Recovery Bounds (0c drift):        │
  │  ├── Cliff-Free Marginal Commissions + Clawbacks:      │    │  │   claimable_refund <= billed                         │
  │  │   $0-$25k @ 5% | $25k-$75k @ 8% | $75k+ @ 12%       │    │  │   opt_savings <= billed - claimable_refund           │
  │  ├── 0c Conservation (`payroll_conservation_verified`) │    │  │   claimable + opt_savings == recoverable <= billed   │
  │  │   direct + indirect == depts == fully_loaded        │    │  │   (`shipping_conservation_verified: True`)           │
  │  └── Balanced Double-Entry Accrual Journal             │    │  └── Ready-to-File `carrier_claim_tickets` +            │
  │      (`journal_balanced: True`, DR == CR, 0c drift)    │    │      `packaging_rate_actions` + `[ship:row]` Citations  │
  └──────────────────────────┬─────────────────────────────┘    └───────────────────────────┬─────────────────────────────┘
                             │                                                              │
                             └──────────────────────────────┬───────────────────────────────┘
                                                            ▼
               ┌────────────────────────────────────────────────────────────────────────────────────────┐
               │           Full v3.6 Quad-Facade & 8-Surface Parity + 4th Zero-CDN Studio               │
               │  • MCP v3.6 (52 tools · 31 URIs · 4 prompts)    • @omni-one/sdk-ts v3.6.0 (39 EP)      │
               │  • CLI (`omni-one payroll`, `shipping-audit`)   • 34-Engine Benchmarks                 │
               │  • REST (`/seller/payroll`, `/shipping-audit`)  • 3,564+ Algebraic Property Proofs     │
               │  • Python SDK (local + HTTP bit-for-bit parity) • Showcase 3.6 (#vcp-studio +          │
               │                                                   #nexus-studio + #runway + #poas)     │
               └────────────────────────────────────────────────────────────────────────────────────────┘
```

### 1. Employer Payroll Burden & Marginal-Bracket Commissions (`payroll-1.0`)

Every wage, overtime dollar, gross sales credit, refund clawback, YTD cumulative wage balance, employer payroll tax, and benefits match in `src/omni_one/packs/payroll_burden.py` executes strictly in signed integer cents ($\mathbb{Z}$) parsed via `Decimal(str(x))` (`ROUND_HALF_UP`, rejecting `bool`, `NaN`, `±Inf`, negative inputs, and invalid containers). Before returning, the engine enforces four coupled mathematical invariants:

1. **Exact Integer-Cent Statutory Wage-Cap Employer Tax Math (`$168,600` SS / `$7,000` FUTA):**
   - For each employee $i$ with prior YTD wages $Y_i \ge 0$ and current period gross pay $G_i \ge 0$:
     $$\text{ss\_taxable}_i = \max\!\big(0,\;\min(G_i,\;\max(0,\;16{,}860{,}000 - Y_i))\big)$$
     $$\text{futa\_taxable}_i = \max\!\big(0,\;\min(G_i,\;\max(0,\;700{,}000 - Y_i))\big)$$
     $$\text{fica\_ss}_i = \text{round\_half\_up}(\text{ss\_taxable}_i \times 0.062), \qquad \text{fica\_medicare}_i = \text{round\_half\_up}(G_i \times 0.0145)$$
     $$\text{futa\_suta}_i = \text{round\_half\_up}(\text{futa\_taxable}_i \times 0.034), \qquad \text{workers\_comp}_i = \text{round\_half\_up}(G_i \times 0.012)$$
   - Whenever an employee crosses or sits above a statutory cap, the engine emits an explicit, `[payroll:row]`-cited `tax_cap_events` record (`PARTIAL_CAP` or `FULLY_EXEMPT_OVER_CAP`) quantifying exact cap-exempt wages and `cap_tax_savings_cents`. Why enforce exact integer-cent wage caps? In the seed-42 demo (`2026-11`), `EMP-001` (`Elena Vance`, `$164,000.00` prior YTD + `$9,500.00` current gross) hits a `PARTIAL_CAP` on Social Security (`$4,600.00` taxable, `$4,900.00` exempt, saving `$303.80` in SS tax), while `EMP-006` (`Jordan Kim`, `$5,800.00` prior YTD + `$2,200.00` gross) hits a `PARTIAL_CAP` on FUTA+SUTA (`$1,200.00` taxable, saving `$34.00`).

2. **Continuous Piecewise Marginal-Bracket Commissions Without Cliff Jumps (`calculate_marginal_commission_cents`):**
   - Sales commissions are evaluated strictly over post-clawback net commissionable sales $S_{\text{net}, i} = \max(0,\; S_{\text{gross}, i} - R_i)$ across sorted, non-overlapping marginal brackets (default `$0–$25,000 @ 5.0%`, `$25,000–$75,000 @ 8.0%`, `$75,000+ @ 12.0%`):
     $$C(S) = \sum_{k} \text{round\_half\_up}\!\Big(\max\big(0,\;\min(S, u_k) - l_k\big) \cdot r_k\Big)$$
   - Because each tier applies only to the incremental slice within $[l_k, u_k)$, $C(S)$ is monotonically non-decreasing and Lipschitz-continuous across every bracket boundary — an extra `$0.01` of sales at `$25,000.00` increases commission by at most `$0.01 \cdot r_{\max}$, **eliminating cliff jumps completely**. Refund clawback savings conserve exactly:
     $$\text{clawback\_saved\_commission}_i \;\equiv\; C(S_{\text{gross}, i}) - C(S_{\text{net}, i}) \ge 0$$
   - In the seed-42 demo, `EMP-002` (`Marcus Chen`, `$62,000` gross sales `- $4,500` refund clawback `= $57,500` net) earns `$1,250.00` (`5%` on `$25k`) `+ $2,600.00` (`8%` on `$32.5k`) `= $3,850.00` net commission (saving `$360.00` via clawback, avoiding the `$4,600.00` cliff distortion), and `EMP-003` (`Priya Nair`, `$31,000 - $1,000 = $30,000` net) earns `$1,650.00` (`$80.00` clawback saved) — totaling `$5,500.00` net commissions and `$440.00` clawback savings.

3. **Exact `0c` Multi-Axis Payroll Conservation (`payroll_conservation_verified: True`):**
   - Every employee satisfies `base_pay + overtime_pay + net_commission == gross_pay`, `fica_ss + fica_medicare + futa_suta + workers_comp == employer_taxes`, `employer_taxes + benefits_match == employer_burden`, and `gross_pay + employer_burden == fully_loaded`.
   - Across the full roster, the engine asserts unconditional `0c` conservation along **employees, departments, and direct/indirect labor**:
     $$\sum_i G_i \equiv \text{total\_gross\_pay}, \qquad \sum_i B_i \equiv \text{total\_employer\_burden}$$
     $$\sum_i (G_i + B_i) \equiv \text{total\_fully\_loaded} \equiv \text{direct\_labor} + \text{indirect\_labor} \equiv \sum_{d \in \text{departments}} \text{fully\_loaded}_d$$
   - In the seed-42 demo (`6` employees, `5.50` FTE, `LABOR_RATIO_ALERT`), `Gross $36,552.00 + Employer Burden $5,991.86 (16.39%) = Fully Loaded $42,543.86` (`Direct Labor $9,911.15 + Indirect Labor $32,632.71 = $42,543.86`, `Payroll % Rev = 28.75%`, `LER = 9.33x`), with every employee anchored to `[payroll:2]`–`[payroll:7]`.

4. **Balanced Double-Entry Payroll Accrual Journal (`accrual_journal`, `journal_balanced: True`):**
   - Emits a CPA-ready 5-line accrual journal directly tied to portfolio integer cents (`0c` imbalance):
     - **Debits (`$42,543.86`):** `6100` Wages & Overtime (`$31,052.00`) + `6110` Sales Commissions (`$5,500.00`) + `6120` Employer Payroll Taxes & Benefits (`$5,991.86`).
     - **Credits (`$42,543.86`):** `2100` Accrued Payroll Payable (`$36,552.00`) + `2110` Employer Tax & Benefits Payable (`$5,991.86`).
   - Asserts `debits_cents == credits_cents == total_fully_loaded_cents` and `imbalance_cents == 0` before returning.

### 2. Parcel Shipping Carrier DIM-Weight & GSR Invoice Auditor (`shipping-1.0`)

Every carrier invoice line across UPS, FedEx, USPS, and DHL in `src/omni_one/packs/shipping_auditor.py` executes strictly in exact `Decimal` integer cents (`ROUND_HALF_UP`) and exact `ROUND_CEILING` / rational `Fraction` dimensional-weight math, unconditionally enforcing three invariants:

1. **Exact `ROUND_CEILING` DIM-Weight Math (`ceil(L * W * H / 139)`):**
   - For carton dimensions $(L, W, H)$ in inches, actual scale weight $W_{\text{act}}$ in pounds, and divisor $D$ (default `139` cubic inches/lb):
     $$W_{\text{dim}} = \left\lceil \frac{L \cdot W \cdot H}{D} \right\rceil_{\text{ROUND\_CEILING}}, \qquad W_{\text{billable}} = \max\!\big(\lceil W_{\text{act}} \rceil,\; W_{\text{dim}}\big)$$
     $$\text{dim\_penalty\_lbs} = \max(0,\; W_{\text{dim}} - \lceil W_{\text{act}} \rceil)$$
   - Computing the volume ratio via exact rational / `Decimal` ceiling avoids IEEE-754 representation bugs at exact integer boundaries (e.g., `139 / 139 = 1.0000000000000002` falsely ceiling to `2 lb` in naive floats) while faithfully matching carrier tariffs on fractional excesses (e.g., `SHP-1007`: `16 x 12 x 8 = 1536`, `1536 / 139 = 11.0503... -> 12 lb` vs. `1.8 lb` actual -> `+10 lb` air penalty; `SHP-1008`: `20 x 14 x 8 = 2240`, `2240 / 139 = 16.1151... -> 17 lb` vs. `3.0 lb` actual -> `+14 lb` air penalty).

2. **Strict Non-Overlapping Recovery Caps & Conservation (`shipping_conservation_verified: True`):**
   - Every shipment separates immediate **carrier claimable refunds** (`DUPLICATE_CHARGE` 100%, `GSR_LATE_DELIVERY` 100%, `SURCHARGE_DISPUTE` capped at billed) from forward **recurring optimization savings** (`DIM_WEIGHT_TRAP` carton rightsizing vs. `RATE_SHOP_OVERPAY` carrier switching) and enforces strict non-overlap on post-refund net spend:
     $$0 \le R_j \le B_j, \qquad N_j = B_j - R_j$$
     $$O_j = \min\!\big(\max(\text{dim\_savings}_j,\;\text{rate\_savings}_j),\; N_j\big)$$
     $$R_j + O_j \;\equiv\; \text{recoverable}_j \;\le\; B_j$$
   - Choosing at most one recurring lever on post-refund net spend guarantees that neither a single shipment, nor any carrier rollup, nor the total portfolio can ever claim more savings than the carrier actually billed (`shipping_conservation_verified: True`, `shipping_conservation_residual_cents === 0`):
     $$\sum_j B_j \equiv \sum_c B_c \equiv \text{total\_billed}, \qquad \sum_j R_j + \sum_j O_j \equiv \text{total\_recoverable} \le \text{total\_billed}$$
     $$\text{net\_optimized\_spend} \;\equiv\; \text{total\_billed} - \text{total\_recoverable}$$

3. **Ready-to-File Carrier Claim Tickets & Prioritized Optimization Queue (`[ship:row]` Citations):**
   - Emits prioritized `carrier_claim_tickets` containing exact tracking numbers, carrier-specific filing deadlines (`15` days for UPS/FedEx GSR, `60` days for FedEx surcharge disputes, `180` days for UPS duplicate/accessorial disputes), copy-paste `dispute_copy`, and verbatim `[ship:row]` invoice citations — alongside prioritized `packaging_rate_actions` for DIM carton rightsizing and carrier rate-shopping.
   - In the seed-42 demo (`16` shipments across `4` carriers — `FedEx`, `UPS`, `DHL`, `USPS`; `RECOVERY_ALERT`), `$537.00` billed breaks down cleanly with `0c` drift into:
     - **Immediate Claimable Refunds (`$149.60`, 5 tickets):** `GSR_LATE_DELIVERY` `$102.70` (`SHP-1002` FedEx `$54.20` `[ship:2]`, `SHP-1001` UPS `$48.50` `[ship:1]`), `SURCHARGE_DISPUTE` `$28.15` (`SHP-1005` FedEx `$22.50` `[ship:5]`, `SHP-1004` UPS `$5.65` `[ship:4]`), and `DUPLICATE_CHARGE` `$18.75` (`SHP-1003` UPS `$18.75` `[ship:3]`).
     - **Non-Overlapping Optimization Savings (`$55.50`, 5 actions):** `DIM_WEIGHT_TRAP` `$42.00` (`SHP-1008` DHL `$23.50` `[ship:8]`, `SHP-1007` FedEx `$10.25` `[ship:7]`, `SHP-1006` UPS `$8.25` `[ship:6]`) and `RATE_SHOP_OVERPAY` `$13.50` (`SHP-1010` FedEx→USPS `$7.10` `[ship:10]`, `SHP-1009` UPS→USPS `$6.40` `[ship:9]`).
     - **Total Recoverable:** `$149.60 + $55.50 = $205.10` (`38.19%` of `$537.00` billed), yielding `$331.90` net optimized spend (`0c` drift).

### 3. Full Quad-Facade & 8-Surface Parity — Plus Our 4th Live Zero-CDN Studio (`#vcp-studio`)

Following [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md) through [ADR-0016](./0016-fpa-budget-variance-and-supplier-scorecard.md), v3.6 delivers full cross-surface parity while launching our **4th live zero-CDN interactive browser studio** in Showcase Edition 3.6 — the **Live RFC-6962 Cryptographic Tamper & Merkle Proof Playground (`#vcp-studio`)** alongside `#nexus-studio`, `#runway-studio`, and `#poas-studio`.

Why add `#vcp-studio` directly inside `web/index.html`? Third-party reviewers (CPAs, SBA underwriters, auditors, and open-source engineers) often ask whether VCP v1 Merkle commitments ([ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md)) are real cryptography or marketing badges. Running pure-JS / Web Crypto FIPS 180-4 SHA-256 with RFC-6962 `0x00` leaf / `0x01` internal node domain separation directly in a zero-CDN static page lets any visitor inspect a live Daily Close Merkle tree, generate an `O(log N)` selective-disclosure inclusion proof for a single KPI, flip a single penny in any claim leaf, and watch the cryptographic verification badge fail deterministically in milliseconds — offline, `$0`, and with zero external network calls.

| Surface | Modules / Entrypoints | v3.6 Parity Addition |
|---|---|---|
| **MCP v3.6 (`52 tools · 31 URIs · 4 prompts`)** | `src/omni_one/mcp_server.py` -> `src/omni_one/mcp/{tools,resources,prompts}.py` | Employer Payroll Burden (`payroll-1.0`) & Parcel Shipping DIM/GSR Auditor (`shipping-1.0`) MCP tools and read-only URI resources (`52 tools · 31 URIs · 4 prompts`) |
| **CLI (`payroll`, `shipping-audit`)** | `src/omni_one/cli.py` -> `src/omni_one/cli_commands/sidecars.py` | Deterministic JSON / Markdown / Terminal commands `omni-one payroll` and `omni-one shipping-audit` |
| **REST API** | `src/omni_one/api/ops.py` -> `src/omni_one/api/routes/seller_sidecars.py` | `POST /api/v1/seller/payroll` & `POST /api/v1/seller/shipping-audit` |
| **Python SDK** | `src/omni_one/client.py` -> `src/omni_one/sdk/` | Local + HTTP bit-for-bit parity methods for payroll burden and shipping invoice auditing |
| **TypeScript SDK (`@omni-one/sdk-ts` v3.6.0)** | `sdks/ts/package.json`, `sdks/ts/src/{index,close}.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` | Zero-dependency fetch client: `SDK_VERSION = "3.6.0"`, `39` `ENDPOINTS` (`sellerPayroll`, `sellerShippingAudit`), 7 strongly typed interfaces (`PayrollBurdenRequest`, `EmployeePayrollRow`, `PayrollBurdenReport`, `ShippingAuditRequest`, `ShippingClaimTicket`, `ShippingCarrierSummary`, `ShippingAuditReport`), `auditPayrollBurden()`, `auditShippingInvoices()` (`282` offline smoke checks) |
| **34-Engine Benchmarks** | `benchmarks/bench_suite.py`, `docs/BENCHMARKS.md` | Expanded deterministic micro-benchmark coverage across all 34 Seller OS engines including `payroll_burden` and `shipping_auditor` |
| **3,564+ Algebraic Property Proofs** | `tests/unit/test_property_invariants*.py` | Seedable property proofs asserting `$168,600` SS / `$7,000` FUTA wage-cap bounds, cliff-free commission monotonicity, `0c` payroll conservation & balanced accrual journals, exact `ROUND_CEILING` DIM-weight math, and non-overlapping shipping recovery bounds across 3,564+ trials |
| **Showcase Edition 3.6 (`#vcp-studio`)** | `web/index.html` | Launches our **4th live zero-CDN browser studio** — **Live RFC-6962 Cryptographic Tamper & Merkle Proof Playground (`#vcp-studio`)** alongside `#nexus-studio`, `#runway-studio`, and `#poas-studio` — plus v3.6 Payroll Burden & Shipping DIM/GSR Auditor documentation |

### Architecture Comparison Summary

| Criterion | Cloud Payroll / Parcel Audit SaaS (Gusto Analytics / Share a Refund / 71lbs) | Spreadsheets / Ad-Hoc Scripts | **Pure Local-First Exact-Decimal Engines + 8-Surface Parity (Chosen)** |
|---|---|---|---|
| Cost & data sovereignty | `$200–$1,500/mo` SaaS or `35%–50%` contingency cut of every carrier refund + PII/carrier login upload | Free, high cap/cliff/rounding bug risk | **`$0` (100% of refunds kept by seller), 100% local/offline, stdlib-only, zero external deps** |
| Payroll burden, wage caps & commissions | Opaque black-box rates; separate commission spreadsheets | Flat tax rates past `$168,600`/`$7,000` caps; retroactive cliff jumps; unbalanced journals | **Exact integer-cent `$168,600` SS / `$7,000` FUTA caps, continuous marginal brackets + clawback, `payroll_conservation_verified: True` (`0c` drift), balanced double-entry accrual journal (`journal_balanced: True`)** |
| Parcel DIM-weight & GSR auditing | Takes `35%–50%` of recovered refunds; hides carton-rightsizing math | Float DIM rounding errors; double-counts refund + optimization (`recoverable > billed`) | **Exact `ROUND_CEILING` `ceil(L*W*H/139)`, asserted non-overlapping cap (`claimable + opt_savings <= billed`, `shipping_conservation_verified: True`), ready-to-file claim tickets with deadlines & `[ship:row]` citations** |
| Cross-surface & browser delivery | Cloud portals only | Static CSVs | **Single deterministic contract across MCP v3.6 (`52 tools · 31 URIs · 4 prompts`), CLI, REST, Python SDK, `@omni-one/sdk-ts` v3.6 (`39 EP`), 34-Engine Benchmarks, 3,564+ Proofs & Showcase 3.6 (`#vcp-studio`, `#nexus-studio`, `#runway-studio`, `#poas-studio`)** |

---

## Consequences

### Positive
- **Audit-proof fully-loaded payroll & balanced GL accruals:** Finance teams compute exact employer burden (`16.39%` effective burden on `$36,552.00` gross -> `$42,543.86` fully loaded in seed-42), respect statutory `$168,600` FICA SS and `$7,000` FUTA+SUTA caps to the cent, eliminate retroactive commission cliffs while deducting refund clawbacks (`$440.00` saved), and post a strictly balanced 5-line accrual journal (`$42,543.86` DR == CR, `0c` imbalance) with verbatim `[payroll:row]` citations.
- **Keep 100% of parcel carrier refunds with zero double-counting:** Fulfillment and AP teams recover `$149.60` in immediate UPS/FedEx GSR late-delivery, duplicate-charge, and surcharge disputes via ready-to-file `carrier_claim_tickets` before 15-day windows expire, plus `$55.50` in non-overlapping DIM-carton rightsizing and carrier rate-shopping (`$205.10` total recoverable `<= $537.00` billed, `0c` drift) — keeping 100% of recovered cash instead of paying a `35%–50%` SaaS contingency cut.
- **Live cryptographic verification in the browser (`#vcp-studio`):** Adding the 4th live zero-CDN studio (`#vcp-studio`) alongside `#nexus-studio`, `#runway-studio`, and `#poas-studio` turns RFC-6962 tamper detection and `O(log N)` selective disclosure into a 10-second hands-on demonstration for CPAs, lenders, and engineers with zero external scripts.
- **Zero regression on prior contracts:** Both v3.6 engines ship strictly as additive pure sidecars ([ADR-0002](./0002-pure-sidecar-contract-stability.md)); golden v1.0–v3.5 Daily Close KPIs (`GMV $274.00`, `true_profit $169.09`), VCP v1 digests, and the frozen generated OpenAPI 1.1.0 snapshot (`sdks/gen/`) remain bit-for-bit untouched.

### Trade-offs & Mitigations
- **Combined FUTA + SUTA default rate (`3.4%` up to `$7,000`):** Individual US states vary SUTA rates (`0.5%–10%+`) and taxable wage bases (`$7,000` to `$68,500+`). *Mitigation:* `payroll_burden.py` exposes `tax_defaults` overrides so employers can supply their exact state SUTA experience rate and wage base while preserving identical exact integer-cent wage-cap conservation and `tax_cap_events` auditability.
- **Single recurring optimization lever (`max(dim_savings, rate_savings)`) per shipment:** In theory, shrinking a carton *and* switching carriers simultaneously could yield compound savings on a single parcel. *Mitigation:* Selecting the single highest non-overlapping recurring lever capped by `net_after_refund_cents` guarantees conservative, defensible CFO projections where `claimable_refund + optimization_savings <= billed` unconditionally holds (`0c` double-counting risk); both raw `dim_savings_cents` and `rate_savings_cents` remain visible on every `audited_shipments` row.
- **Uniform default DIM divisor (`139`):** Negotiated enterprise UPS/FedEx contracts occasionally secure a custom divisor (e.g., `166` or `194`). *Mitigation:* `dim_divisor` is an explicit request parameter (default `139`, strictly validated `> 0`) echoed in `ShippingAuditReport.dim_divisor` and on every audited shipment row so custom negotiated divisors evaluate with the exact same `ROUND_CEILING` rational math.

---

## Verification

| Invariant | Source Location | Enforcing Tests / Checks |
|---|---|---|
| Exact integer-cent `$168,600` SS / `$7,000` FUTA wage-cap employer taxes, cliff-free marginal-bracket commissions + refund clawback, exact `0c` conservation (`payroll_conservation_verified`), balanced 5-line accrual journal (`journal_balanced`, DR == CR, `imbalance_cents === 0`) & verbatim `[payroll:row]` citations | `src/omni_one/packs/payroll_burden.py`, `sdks/ts/src/index.ts` | `tests/unit/test_payroll_burden.py`, `tests/unit/test_property_invariants*.py`, `node sdks/ts/tests/run.mjs` |
| Exact `ROUND_CEILING` DIM-weight math (`ceil(L*W*H/139)`), strict non-overlapping recovery cap (`claimable_refund + optimization_savings <= billed`, `shipping_conservation_verified: True`, `0c` residual), ready-to-file `carrier_claim_tickets` & verbatim `[ship:row]` citations | `src/omni_one/packs/shipping_auditor.py`, `sdks/ts/src/index.ts` | `tests/unit/test_shipping_auditor.py`, `tests/unit/test_property_invariants*.py`, `node sdks/ts/tests/run.mjs` |
| `@omni-one/sdk-ts` v3.6.0 parity (`SDK_VERSION === "3.6.0"`, `39` endpoints, 7 new v3.6 interfaces in `index.ts` & `close.ts`, zero runtime deps, `auditPayrollBurden()`, `auditShippingInvoices()`, 429 retry, 400 fail-fast, native TS import) | `sdks/ts/package.json`, `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` | `node --check sdks/ts/src/index.ts && node --check sdks/ts/src/close.ts`, `node sdks/ts/tests/run.mjs`, `pytest tests/unit/test_sdk_contract.py` |
| Generated OpenAPI 1.1.0 snapshot & TS generated client stability (untouched) | `sdks/gen/openapi_snapshot.json`, `sdks/gen/typescript/client_generated.ts` | `node sdks/gen/typescript/tests/contract.mjs`, `python3 sdks/gen/regen.py` |
| Full 8-surface parity (MCP v3.6 `52 tools · 31 URIs · 4 prompts`, CLI `payroll` & `shipping-audit`, REST API, Python SDK, 34-engine benchmarks, 3,564+ algebraic property proofs, Showcase Edition 3.6 with 4th live zero-CDN studio `#vcp-studio` alongside `#nexus-studio`, `#runway-studio`, `#poas-studio`) | `src/omni_one/mcp/`, `src/omni_one/cli_commands/`, `src/omni_one/api/routes/`, `src/omni_one/sdk/`, `benchmarks/bench_suite.py`, `web/index.html` | Python MCP/API/CLI/SDK/property suites, `benchmarks/bench_suite.py` |
| ADR-0017 index & relative Markdown link integrity | `docs/adr/0017-payroll-burden-and-shipping-dim-auditor.md`, `docs/adr/README.md` | `python3 scripts/check_docs_links.py` |

```bash
node --check sdks/ts/src/index.ts && node --check sdks/ts/src/close.ts
node sdks/ts/tests/run.mjs
node sdks/gen/typescript/tests/contract.mjs
python3 sdks/gen/regen.py
python3 scripts/check_docs_links.py
PYTHONPATH=src python3 -m pytest tests/unit/test_sdk_contract.py -v
```
