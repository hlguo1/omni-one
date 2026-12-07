# ADR-0016: FP&A Operating Budget Variance (Price/Volume & Rolling Reforecast) & Supplier OTIF / Cost-Creep Scorecard Architecture

- **Status:** Accepted (Omni-One v3.5)
- **Date:** 2026-12-07
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0001](./0001-zero-llm-arithmetic.md), [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md), [ADR-0005](./0005-self-verifying-audit-packets.md), [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md), [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md), [ADR-0012](./0012-recurring-revenue-and-economic-nexus.md), [ADR-0013](./0013-payout-reconciliation-and-chargeback-shield.md), [ADR-0014](./0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md), [ADR-0015](./0015-b2b-ar-aging-and-promo-margin-auditor.md)

---

## Status

**Accepted (Omni-One v3.5)** — Establishes two pure deterministic FP&A and procurement-governance sidecar engines — **FP&A Operating Budget-vs-Actuals, Price/Volume Decomposition & Rolling Full-Year Reforecast (`budget-1.0`)** and **Supplier Performance Scorecard (OTIF, Fill Rate, Defects) & Unit Cost-Creep Auditor (`supplier-1.0`)** — engineered with exact integer-cent `Decimal` arithmetic (`0c` variance, Price/Volume, reforecast, spend, cost-creep, and defect-loss conservation drift), exact 100-point weighted integer supplier scoring (`35 + 20 + 25 + 20 = 100`), zero LLM arithmetic, zero external runtime dependencies, and full parity across all eight v3.5 ecosystem delivery surfaces — hitting the landmark **50 MCP Tools Milestone**:

1. **MCP v3.5 Surface — 50 MCP Tools Milestone (`50 tools · 29 URIs · 4 prompts`):** `src/omni_one/mcp_server.py` -> `src/omni_one/mcp/` (`tools.py`, `resources.py`, `prompts.py`).
2. **CLI Surface (`budget-variance`, `suppliers`):** `src/omni_one/cli.py` -> `src/omni_one/cli_commands/sidecars.py`.
3. **REST API Surface:** `src/omni_one/api/ops.py` -> `src/omni_one/api/routes/seller_sidecars.py` (`POST /api/v1/seller/budget-variance`, `POST /api/v1/seller/suppliers`).
4. **Python SDK Surface:** `src/omni_one/client.py` -> `src/omni_one/sdk/` (bit-for-bit local + HTTP parity).
5. **TypeScript SDK (`@omni-one/sdk-ts` v3.5.0):** `sdks/ts/package.json`, `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` (`37` endpoints, `analyzeBudgetVariance()`, `auditSuppliers()`, 8 strongly typed interfaces, zero runtime dependencies, `260` offline smoke checks).
6. **32-Engine Benchmark Suite:** `benchmarks/bench_suite.py` & `docs/BENCHMARKS.md` (deterministic latency, throughput, and exact conservation invariants across all 32 Seller OS engines).
7. **3,284+ Algebraic Property Proofs:** `tests/unit/test_property_invariants*.py` (seedable stdlib-only algebraic conservation proofs covering 3-way FP&A closure, 100-pt supplier scoring bounds, and zero-penny cost-creep/defect-loss conservation).
8. **Showcase Edition 3.5 (`#nexus-studio` + `#runway-studio` + `#poas-studio`):** `web/index.html` (offline-capable zero-CDN interactive Showcase featuring our 3rd live zero-CDN browser studio — `#nexus-studio` alongside `#runway-studio` and `#poas-studio` — plus v3.5 FP&A Budget Variance & Supplier Scorecard capabilities).

---

## Context

By v3.4, Omni-One's Quad-Facade Seller OS ([ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md) through [ADR-0015](./0015-b2b-ar-aging-and-promo-margin-auditor.md)) delivered GAAP 3-statement tie-outs, multi-warehouse rebalancing, B2B wholesale AR aging / ASC 326 CECL reserves, Hamilton-apportioned promo margin auditing, payout reconciliation, chargeback defense, MRR waterfalls, and 51-jurisdiction economic nexus compliance. Yet finance leaders and operations directors running annual operating plans and multi-vendor supply chains still hit two high-stakes blind spots every monthly and quarterly close:

1. **Operating Plan Blind Spots, Float-Drifting Price/Volume Bridges & Un-Reconciled Rolling Reforecasts:**
   - Operators compare YTD actual P&L against their annual operating plan in fragile spreadsheets, where three failure modes recur at every board and lender review:
     1. *Sign-flip confusion & broken Net Income bridges:* Expense overruns (`actual > budget`) are positive raw numbers (`+$44,460.00` on Paid Marketing) yet *unfavorable* to Net Income (`-$44,460.00`). Ad-hoc spreadsheets routinely sum unsigned or inconsistently signed line variances, causing line-by-line variance explanations to disagree with the bottom-line Net Income variance.
     2. *Conflating unit-volume demand with discounting/price erosion:* A `+$64,850.00` YTD revenue beat looks like pure growth until decomposed into SKU-level Volume Variance vs. Price Variance. Computing average prices in binary floating point (`rev / units`) introduces rounding drift so `sum(volume_var) + sum(price_var) != total_revenue_variance`, hiding deep promotional price erosion (`-$58,150.00`) masked by strong volume (`+$123,000.00`).
     3. *Disconnected full-year reforecasts:* Updating Q1–Q3 actuals without mechanically tying `YTD Actual + Remaining Budget == Full-Year Reforecast` causes the rolling full-year Net Income projection to drift from the board-approved operating budget by unexplained plug adjustments.

2. **Silent Supplier Unit Cost-Creep, Chronic OTIF Failures & Subjective Vendor Grading:**
   - Growing product brands buy across multiple contract manufacturers, packaging houses, and component vendors. Over 12 months, margin erodes quietly inside Accounts Payable and receiving docks through three compounding leaks:
     1. *Silent invoice unit-cost creep:* A vendor bills `$6.45` instead of the `$5.90` contracted rate across thousands of ceramic mugs (`+856 bps`), or pads surcharges incrementally on every PO. Because each invoice looks "close enough," AP pays it without issuing a price-variance debit memo, silently compressing gross margin.
     2. *Unquantified defect losses & chronic late/short deliveries:* Receiving teams track damaged units or late shipments informally, separating quality defects (`6.65%` defect rate) and late/short POs (`0%` OTIF, `+8.3d` lead-time slip) from the actual cash lost (`defect_qty * actual_unit_cost`) and working-capital disruption.
     3. *Opaque vendor scorecards:* Ad-hoc weighted averages or LLM-generated "supplier health summaries" produce arbitrary scores that cannot be decomposed back to auditable PO receipts, fail to conserve across pillars, and fail to tie recoverable dollars (`overcharge + defect_loss`) back to specific `[po:row]` evidence for rebate negotiations.

---

## Decision

Omni-One v3.5 introduces two pure, stdlib-only deterministic sidecar engines governed by [ADR-0001](./0001-zero-llm-arithmetic.md) (Zero-LLM Arithmetic), [ADR-0002](./0002-pure-sidecar-contract-stability.md) (Pure-Sidecar Isolation), and [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md) (Exact Integer Minor Units), exposed uniformly across the Quad-Facade architecture (hitting the **50 MCP Tools Milestone**), `@omni-one/sdk-ts` v3.5.0 (`37` endpoints), 32-engine benchmarks, 3,284+ algebraic property proofs, and Showcase Edition 3.5 featuring our 3rd live zero-CDN browser studio (`#nexus-studio` alongside `#runway-studio` and `#poas-studio`).

```text
  Operating Budget Plan + YTD Actuals + SKU Price/Vol            PO Receipts + Contract Unit Costs + Lead/Defect Logs
  (Lines: REVENUE/EXPENSE, Remaining Plan, SKU Units)            (Ordered/Received/Defective Qty, Promised/Actual Days)
                         │                                                               │
                         ▼  Decimal(str(x)) + ROUND_HALF_UP                              ▼  Decimal(str(x)) + ROUND_HALF_UP
  ┌────────────────────────────────────────────────────────┐    ┌─────────────────────────────────────────────────────────┐
  │  FP&A Operating Budget Variance & Reforecast Engine    │    │  Supplier OTIF Scorecard & Cost-Creep Auditor           │
  │  (src/omni_one/packs/budget_variance.py)               │    │  (src/omni_one/packs/supplier_scorecard.py)             │
  │  ├── Schema: budget-1.0                                │    │  ├── Schema: supplier-1.0                               │
  │  ├── 3-Way Exact Integer-Cent Conservation (0c drift): │    │  ├── 100-Pt Component Score Conservation:               │
  │  │   1. variance_conservation_verified: True           │    │  │   otif(35) + fill_rate(20) + quality(25)             │
  │  │      sum(net_income_impact) == net_income_variance  │    │  │   + cost_discipline(20) == 100 max                   │
  │  │   2. pv_conservation_verified: True                 │    │  │   sum(component_pts) == score in [0..100]            │
  │  │      vol_var + price_var == sku_rev_variance        │    │  │   score_conservation_verified: True                  │
  │  │   3. reforecast_conservation_verified: True         │    │  ├── Exact Dollar Creep & Defect-Loss Conservation:     │
  │  │      ytd_actual + remaining == fy_reforecast        │    │  │   creep_conservation_verified: True (0c residual)    │
  │  │      fy_reforecast_ni - fy_budget_ni == ni_variance │    │  │   actual - contract == net_creep == over - savings   │
  │  └── Material Drivers Queue + [bva:row]/[pv:row] Cites │    │  │   total_overcharge + defect_loss == recoverable      │
  │                                                        │    │  └── Prioritized Action Queue + [po:row] Citations      │
  └──────────────────────────┬─────────────────────────────┘    └───────────────────────────┬─────────────────────────────┘
                             │                                                              │
                             └──────────────────────────────┬───────────────────────────────┘
                                                            ▼
              ┌────────────────────────────────────────────────────────────────────────────────────────┐
              │           Full v3.5 Quad-Facade & 8-Surface Parity — 50 MCP Tools Milestone            │
              │  • MCP v3.5 (50 tools · 29 URIs · 4 prompts)    • @omni-one/sdk-ts v3.5.0 (37 EP)      │
              │  • CLI (`omni-one budget-variance`, `suppliers`)• 32-Engine Benchmarks                 │
              │  • REST (`/seller/budget-variance`, `/suppliers`)• 3,284+ Algebraic Property Proofs    │
              │  • Python SDK (local + HTTP bit-for-bit parity) • Showcase 3.5 (#nexus-studio +        │
              │                                                   #runway-studio + #poas-studio)       │
              └────────────────────────────────────────────────────────────────────────────────────────┘
```

### 1. FP&A Operating Budget-vs-Actuals & Price/Volume Decomposition (`budget-1.0`)

Every operating budget line, YTD actual, remaining plan allocation, and SKU price/volume record in `src/omni_one/packs/budget_variance.py` executes strictly in signed integer cents ($\mathbb{Z}$) parsed via `Decimal(str(x))` (`ROUND_HALF_UP`, rejecting `bool`, `NaN`, `±Inf`, negative quantities/prices/budgets/actuals, and invalid line kinds). Before returning, the engine unconditionally asserts **exact 3-way integer-cent conservation (`0c` drift)**:

1. **Operating Line & Net Income Variance Conservation (`variance_conservation_verified: True`):**
   - Each line $i \in \{1, \dots, n\}$ declares an explicit accounting `kind` (`"REVENUE"` or `"EXPENSE"` across `REVENUE`, `COGS`, `OPEX`, `BELOW_LINE`):
     $$\text{raw\_variance\_cents}_i = \text{ytd\_actual\_cents}_i - \text{ytd\_budget\_cents}_i$$
     $$\text{net\_income\_impact\_cents}_i = \begin{cases} +\text{raw\_variance\_cents}_i & \text{if } \text{kind}_i = \text{REVENUE} \\ -\text{raw\_variance\_cents}_i & \text{if } \text{kind}_i = \text{EXPENSE} \end{cases}$$
   - Sign convention is unambiguous and audit-proof: positive `net_income_impact_cents` is always `"FAVORABLE"`, negative is always `"UNFAVORABLE"`, zero is `"ON_BUDGET"`.
   - Exact closure over the entire P&L is asserted unconditionally:
     $$\text{ytd\_budget\_net\_income} = \text{ytd\_budget\_revenue} - \text{ytd\_budget\_expense}$$
     $$\text{ytd\_actual\_net\_income} = \text{ytd\_actual\_revenue} - \text{ytd\_actual\_expense}$$
     $$\sum_{i=1}^{n} \text{net\_income\_impact\_cents}_i \;\equiv\; \text{ytd\_actual\_net\_income} - \text{ytd\_budget\_net\_income} \;\equiv\; \text{net\_income\_variance\_cents}$$
   - Why enforce exact line-to-Net-Income conservation? Without an explicit signed bridge invariant, board variance decks routinely suffer from omitted below-the-line tax/interest lines or double-counted subtotals that break reconciliation against the GAAP Income Statement ([ADR-0014](./0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md)).

2. **Exact Integer-Cent SKU Price/Volume Decomposition Conservation (`pv_conservation_verified: True`):**
   - For every SKU $s$ with integer unit counts $(Q_{b,s}, Q_{a,s})$ and exact integer-cent unit prices $(P_{b,s}, P_{a,s})$:
     $$\text{budget\_rev\_cents}_s = Q_{b,s} \cdot P_{b,s}, \qquad \text{actual\_rev\_cents}_s = Q_{a,s} \cdot P_{a,s}$$
     $$\Delta_{\text{vol}, s} = (Q_{a,s} - Q_{b,s}) \cdot P_{b,s}, \qquad \Delta_{\text{price}, s} = (P_{a,s} - P_{b,s}) \cdot Q_{a,s}$$
   - Because all four factors are exact integers in $\mathbb{Z}$, the classical FP&A 2-factor decomposition telescopes algebraically with **zero rounding residual** for every SKU and across the full catalog:
     $$\Delta_{\text{vol}, s} + \Delta_{\text{price}, s} = Q_{a,s} P_{b,s} - Q_{b,s} P_{b,s} + Q_{a,s} P_{a,s} - Q_{a,s} P_{b,s} \;\equiv\; Q_{a,s} P_{a,s} - Q_{b,s} P_{b,s} \;\equiv\; \text{total\_variance\_cents}_s$$
     $$\sum_s \Delta_{\text{vol}, s} + \sum_s \Delta_{\text{price}, s} \;\equiv\; \text{total\_sku\_pv\_variance\_cents}$$
   - Why exact integer-cent P/V algebra? In the seed-42 operating plan (`2026-YTD-Q3`), top-line revenue beat budget by `+$64,850.00` (`$1,264,850.00` vs `$1,200,000.00`), yet exact P/V decomposition proves that strong unit volume (`+$123,000.00`) was eroded by `-$58,150.00` of negative price variance (`SKU-HOODIE-M` down `-$26,600.00` on price and `SKU-TOTE-BLK` down `-$22,200.00` on price) — tying out to `+$64,850.00` with `0c` drift!

3. **Full-Year Rolling Reforecast Conservation (`reforecast_conservation_verified: True`):**
   - For every operating line $i$ and for total Revenue, Expenses, and Net Income, the rolling full-year forecast (`YTD Actual + Remaining Budget`) must conserve unconditionally against the original full-year operating plan (`YTD Budget + Remaining Budget`):
     $$\text{full\_year\_budget\_cents}_i = \text{ytd\_budget\_cents}_i + \text{remaining\_budget\_cents}_i$$
     $$\text{full\_year\_reforecast\_cents}_i = \text{ytd\_actual\_cents}_i + \text{remaining\_budget\_cents}_i$$
     $$\text{ytd\_actual\_net\_income} + \text{remaining\_budget\_net\_income} \;\equiv\; \text{full\_year\_reforecast\_net\_income}$$
     $$\text{full\_year\_reforecast\_net\_income} - \text{full\_year\_budget\_net\_income} \;\equiv\; \text{net\_income\_variance\_cents}$$
   - In the seed-42 demo (`completed_months: 9`, `8` lines, `4` SKUs, `6` material drivers flagged at `>= 5.0%` materiality), YTD Net Income of `$100,859.60` (`7.97%` margin) trails the `$116,280.00` budget (`9.69%` margin) by `-$15,420.40` (`-13.26%`, driven by `+$44,460.00` Paid Marketing overrun and `+$36,000.00` COGS overrun), mechanically rolling forward to a Full-Year Reforecast Net Income of `$154,971.60` (`$100,859.60` YTD actual + `$54,112.00` remaining budget) versus `$170,392.00` original FY budget (`-$15,420.40` variance, `0c` drift), with every line and SKU anchored to verbatim `[bva:row]` and `[pv:row]` citations.

### 2. Supplier OTIF Performance Scorecards & Unit Cost-Creep Auditing (`supplier-1.0`)

Every purchase order receipt, contracted unit price, invoiced actual unit price, lead-time commitment, and defect count in `src/omni_one/packs/supplier_scorecard.py` executes strictly in exact `Decimal` integer cents ($\mathbb{Z}$) and deterministic integer score points, unconditionally enforcing two complementary conservation laws:

1. **Exact 100-Point Component Score Conservation (`score_conservation_verified: True`):**
   - Supplier performance is decomposed into four transparent, bounded integer pillars whose maximum weights sum strictly to `100` (`SCORE_WEIGHTS = {"otif": 35, "fill_rate": 20, "quality": 25, "cost_discipline": 20}`):
     - **`otif_pts` (`0..35`):** $\text{round\_half\_up}((\text{otif\_pct} / 100) \times 35)$, where a PO is `otif` iff `actual_lead_days <= promised_lead_days` (`on_time`) AND `received_qty >= ordered_qty` (`in_full`).
     - **`fill_rate_pts` (`0..20`):** $\text{round\_half\_up}((\min(100, \text{fill\_rate\_pct}) / 100) \times 20)$.
     - **`quality_pts` (`0..25`):** $\max(0, \text{round\_half\_up}(25 \times (1 - \text{defect\_rate\_pct} / 10)))$ (linearly hits `0` at `>= 10%` defect rate).
     - **`cost_discipline_pts` (`0..20`):** $\max(0, \text{round\_half\_up}(20 \times (1 - \max(0, \text{cost\_creep\_bps}) / 1000)))$ (linearly hits `0` at `>= +1000 bps` / `+10%` silent unit cost creep).
   - Before returning, the engine asserts exact component-to-composite conservation for every supplier $k$:
     $$\text{otif\_pts}_k + \text{fill\_rate\_pts}_k + \text{quality\_pts}_k + \text{cost\_discipline\_pts}_k \;\equiv\; \text{score}_k \in [0, 100]$$
     $$\sum_{p \in \text{SCORE\_WEIGHTS}} w_p \;\equiv\; 100$$
   - Scores map deterministically to auditable letter grades (`A >= 90`, `B >= 80`, `C >= 70`, `D >= 60`, `F < 60`) and actionable verdicts (`DUAL_SOURCE_URGENT`, `NEGOTIATE_REBATE`, `AUDIT_QUALITY`, `MONITOR`, `PREFERRED_PARTNER`). Why enforce exact integer 100-point component conservation? Procurement teams presenting scorecards in QBRs need zero-ambiguity math where every point lost on a vendor's score ties cleanly to an objective SLA breach (OTIF, fill rate, defect rate, or unit-price creep) rather than a black-box heuristic.

2. **Exact Integer-Cent Unit Cost-Creep & Defect-Loss Conservation (`creep_conservation_verified: True`):**
   - For every PO receipt $j$, the engine computes exact integer-cent spend, price creep, overcharges, savings, and defect losses:
     $$\text{contract\_total}_j = \text{received\_qty}_j \cdot \text{contract\_unit\_cost}_j, \qquad \text{actual\_total}_j = \text{received\_qty}_j \cdot \text{actual\_unit\_cost}_j$$
     $$\text{cost\_creep}_j = \text{actual\_total}_j - \text{contract\_total}_j, \qquad \text{overcharge}_j = \max(0, \text{cost\_creep}_j), \qquad \text{savings}_j = \max(0, -\text{cost\_creep}_j)$$
     $$\text{defect\_loss}_j = \text{defect\_qty}_j \cdot \text{actual\_unit\_cost}_j, \qquad \text{recoverable}_j = \text{overcharge}_j + \text{defect\_loss}_j$$
   - Before returning, the engine asserts exact sub-ledger to portfolio conservation with `creep_conservation_residual_cents === 0`:
     $$\sum_k \text{total\_contract\_spend}_k \equiv \text{total\_contract\_spend}, \qquad \sum_k \text{total\_actual\_spend}_k \equiv \text{total\_actual\_spend}$$
     $$\sum_k \text{net\_cost\_creep}_k \equiv \text{total\_net\_cost\_creep} \equiv \text{total\_actual\_spend} - \text{total\_contract\_spend}$$
     $$\sum_k \text{total\_overcharge}_k + \sum_k \text{total\_defect\_loss}_k \equiv \text{total\_recoverable\_cents}$$
   - In the seed-42 procurement audit (`14` POs across `4` suppliers, `SUPPLY_RISK_ALERT`), actual spend of `$49,038.50` exceeds contracted spend of `$47,882.00` by `+$1,156.50` (`+242 bps`), combined with `$988.90` in defective-unit losses (`162` defective units) for exactly `$2,145.40` in recoverable vendor claims (`0c` drift):
     - `SUP-APEX-CERAMICS` (`Apex Ceramics Ltd.`): `35 + 20 + 24 + 3 = 82` (Grade `B`, `NEGOTIATE_REBATE`) — `+856 bps` silent unit cost creep (`$1,098.00` overcharge + `$66.30` defect loss = `$1,164.30` recoverable across `[po:5]`–`[po:8]`).
     - `SUP-NOVA-ROAST` (`Nova Specialty Roasters`): `35 + 20 + 8 + 20 = 83` (Grade `B`, `AUDIT_QUALITY`) — `6.65%` defect rate exceeding the `2.0%` ceiling (`103` defective units, `$825.80` RMA credit across `[po:12]`–`[po:14]`).
     - `SUP-VALLEY-PACK` (`Valley Packaging Inc.`): `0 + 16 + 23 + 18 = 57` (Grade `F`, `DUAL_SOURCE_URGENT`) — `0.0%` OTIF, `81.0%` fill rate (`1,140` short units), `+8.33d` avg lead-time slip (`$58.50` overcharge + `$80.10` defect loss = `$138.60` across `[po:9]`–`[po:11]`).
     - `SUP-PACIFIC-TEXTILES` (`Pacific Textiles Co.`): `35 + 20 + 25 + 20 = 100` (Grade `A`, `PREFERRED_PARTNER`) — `100%` OTIF, `0c` creep (`[po:1]`–`[po:4]`).

### 3. Full Quad-Facade & 8-Surface Parity — Hitting the 50 MCP Tools Milestone

Following [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md) through [ADR-0015](./0015-b2b-ar-aging-and-promo-margin-auditor.md), v3.5 ships full cross-surface parity while hitting the **50 MCP Tools Milestone** and launching our **3rd live zero-CDN interactive browser studio (`#nexus-studio`)** in Showcase Edition 3.5:

| Surface | Modules / Entrypoints | v3.5 Parity Addition |
|---|---|---|
| **MCP v3.5 — 50 MCP Tools Milestone (`50 tools · 29 URIs · 4 prompts`)** | `src/omni_one/mcp_server.py` -> `src/omni_one/mcp/{tools,resources,prompts}.py` | FP&A Budget Variance (`budget-1.0`) & Supplier OTIF Scorecard (`supplier-1.0`) MCP tools and read-only URI resources, crossing the **50 tools · 29 URIs · 4 prompts** milestone |
| **CLI (`budget-variance`, `suppliers`)** | `src/omni_one/cli.py` -> `src/omni_one/cli_commands/sidecars.py` | Deterministic JSON / Markdown / Terminal commands `omni-one budget-variance` and `omni-one suppliers` |
| **REST API** | `src/omni_one/api/ops.py` -> `src/omni_one/api/routes/seller_sidecars.py` | `POST /api/v1/seller/budget-variance` & `POST /api/v1/seller/suppliers` |
| **Python SDK** | `src/omni_one/client.py` -> `src/omni_one/sdk/` | Local + HTTP bit-for-bit parity methods for FP&A budget variance and supplier OTIF/cost-creep auditing |
| **TypeScript SDK (`@omni-one/sdk-ts` v3.5.0)** | `sdks/ts/package.json`, `sdks/ts/src/{index,close}.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` | Zero-dependency fetch client: `SDK_VERSION = "3.5.0"`, `37` `ENDPOINTS` (`sellerBudgetVariance`, `sellerSuppliers`), 8 strongly typed interfaces (`BudgetVarianceRequest`, `BudgetLineVariance`, `SkuPriceVolumeRow`, `BudgetVarianceReport`, `SupplierScorecardRequest`, `SupplierScoreRow`, `SupplierActionItem`, `SupplierScorecardReport`), `analyzeBudgetVariance()`, `auditSuppliers()` (`260` offline smoke checks) |
| **32-Engine Benchmarks** | `benchmarks/bench_suite.py`, `docs/BENCHMARKS.md` | Expanded deterministic micro-benchmark coverage across all 32 Seller OS engines including `budget_variance` and `supplier_scorecard` |
| **3,284+ Algebraic Property Proofs** | `tests/unit/test_property_invariants*.py` | Seedable property proofs asserting 3-way FP&A conservation (`variance`, `pv`, `reforecast`), 100-pt supplier score conservation (`score_conservation_verified`), and 0c creep/defect-loss conservation (`creep_conservation_verified`) across 3,284+ trials |
| **Showcase Edition 3.5 (`#nexus-studio`)** | `web/index.html` | Launches our **3rd live zero-CDN browser studio** — interactive 51-Jurisdiction US Economic Nexus Studio (`#nexus-studio`) right alongside `#runway-studio` and `#poas-studio` — plus v3.5 FP&A Budget Variance & Supplier Scorecard documentation |

### Architecture Comparison Summary

| Criterion | Cloud FP&A / Procurement SaaS (Mosaic / Pigment / Coupa) | Spreadsheets / Ad-Hoc Vendor Scorecards | **Pure Local-First Exact-Decimal Engines + 8-Surface Parity (Chosen)** |
|---|---|---|---|
| Cost & data sovereignty | `$1,500–$5,000+/mo` SaaS + cloud GL/PO upload | Free, high sign-flip & formula-drift risk | **`$0`, 100% local/offline, stdlib-only, zero external deps** |
| FP&A Budget Variance & P/V accuracy | Opaque rollups; manual reforecast exports | Sign-flip errors on expense lines; float drift in P/V splits | **Asserted 3-way `0c` conservation (`variance_conservation_verified`, `pv_conservation_verified`, `reforecast_conservation_verified`) + `[bva:row]`/`[pv:row]` citations** |
| Supplier OTIF & Cost-Creep governance | Disconnected ERP/AP reports; misses gradual bps creep | Subjective grades; defect losses untied to invoice spend | **Exact 100-pt conserved scoring (`35+20+25+20=100`, `score_conservation_verified: True`) + exact `0c` spend/creep/defect conservation (`creep_conservation_verified: True`) + `[po:row]` citations** |
| Cross-surface & browser delivery | Cloud-only web dashboards | Static spreadsheets | **Single deterministic contract across MCP v3.5 (`50 tools · 29 URIs · 4 prompts`), CLI, REST, Python SDK, `@omni-one/sdk-ts` v3.5 (`37 EP`), 32-Engine Benchmarks, 3,284+ Proofs & Showcase 3.5 (`#nexus-studio`, `#runway-studio`, `#poas-studio`)** |

---

## Consequences

### Positive
- **Audit-proof FP&A variance governance with zero rounding drift:** CFOs and operators reconcile operating budgets against actuals with guaranteed 3-way integer-cent mathematical closure (`variance_conservation_verified: True`, `pv_conservation_verified: True`, `reforecast_conservation_verified: True`), immediately separating unit-volume growth (`+$123,000.00`) from pricing/discount erosion (`-$58,150.00`) and rolling YTD performance (`-$15,420.40` NI variance) cleanly into Full-Year Reforecast (`$154,971.60` vs `$170,392.00` plan) with verbatim `[bva:row]` and `[pv:row]` citations.
- **Objective, recoverable supplier accountability:** Supply-chain and AP teams audit every vendor on a strictly conserved 100-point scale (`35` OTIF + `20` fill rate + `25` quality + `20` cost discipline, `score_conservation_verified: True`) and tie every penny of silent unit cost-creep (`$1,156.50` / `+242 bps`) and defective-unit loss (`$988.90`) directly to `$2,145.40` in prioritized, `[po:row]`-cited rebate and RMA claims (`creep_conservation_verified: True`, `0c` residual).
- **50 MCP Tools Milestone & 3rd Live Zero-CDN Browser Studio:** Reaching **50 MCP tools · 29 URIs · 4 prompts**, `37` typed `@omni-one/sdk-ts` v3.5.0 endpoints (`260` offline checks), 32-engine benchmarks, 3,284+ algebraic property proofs, and Showcase Edition 3.5 (`#nexus-studio` alongside `#runway-studio` and `#poas-studio`) cements Omni-One as a complete, verifiable, local-first Seller OS.
- **Zero regression on prior contracts:** Both v3.5 engines ship strictly as additive pure sidecars ([ADR-0002](./0002-pure-sidecar-contract-stability.md)); golden v1.0–v3.4 Daily Close KPIs (`GMV $274.00`, `true_profit $169.09`), VCP v1 digests, and the frozen generated OpenAPI 1.1.0 snapshot (`sdks/gen/`) remain bit-for-bit untouched.

### Trade-offs & Mitigations
- **2-factor vs. 3-factor Price/Volume decomposition convention:** The 2-factor FP&A identity assigns the price-volume cross term `(P_a - P_b)(Q_a - Q_b)` into `price_variance_cents = (P_a - P_b) * Q_a` while `volume_variance_cents = (Q_a - Q_b) * P_b` (standard GAAP/FP&A convention used by operating CFOs). *Mitigation:* Exact integer-cent algebra guarantees `volume_variance_cents + price_variance_cents === actual_rev_cents - budget_rev_cents` (`0c` drift), and raw `budget_units`, `actual_units`, `budget_price_cents`, and `actual_price_cents` are preserved on every `SkuPriceVolumeRow` for analysts who also wish to inspect the interaction term separately.
- **Rolling reforecast assumes remaining months execute at original remaining budget:** `full_year_reforecast = ytd_actual + remaining_budget` treats YTD variances as realized performance without extrapolating temporary spikes linearly across future peak/trough quarters. *Mitigation:* Keeping the baseline reforecast strictly additive guarantees `full_year_reforecast_ni - full_year_budget_ni === net_income_variance_cents` (`0c` drift) and gives CFOs an exact, assumption-free anchor before layering discretionary Q4 re-plans.
- **Fixed 100-point supplier weights (`35 / 20 / 25 / 20`):** Different industries occasionally weight quality or cost differently (e.g., food/beverage vs. corrugated packaging). *Mitigation:* Exposing all four raw integer pillar scores (`otif_pts`, `fill_rate_pts`, `quality_pts`, `cost_discipline_pts`), raw rates (`otif_pct`, `fill_rate_pct`, `defect_rate_pct`, `cost_creep_bps`), and threshold overrides (`creep_alert_bps`, `otif_floor_pct`, `defect_ceiling_pct`) ensures full audit transparency while enforcing exact `sum == 100` score conservation.

---

## Verification

| Invariant | Source Location | Enforcing Tests / Checks |
|---|---|---|
| Exact 3-way integer-cent FP&A conservation (`variance_conservation_verified`, `pv_conservation_verified`, `reforecast_conservation_verified`, `0c` drift), signed `REVENUE`/`EXPENSE` Net Income impact, SKU Price/Volume decomposition & verbatim `[bva:row]`/`[pv:row]` citations | `src/omni_one/packs/budget_variance.py`, `sdks/ts/src/index.ts` | `tests/unit/test_budget_variance.py`, `tests/unit/test_property_invariants*.py`, `node sdks/ts/tests/run.mjs` |
| Exact 100-pt supplier component score conservation (`score_conservation_verified: True`, `35+20+25+20=100`), exact dollar spend/cost-creep/defect-loss conservation (`creep_conservation_verified: True`, `0c` residual), letter grades & verdicts (`DUAL_SOURCE_URGENT`/`NEGOTIATE_REBATE`/`AUDIT_QUALITY`/`PREFERRED_PARTNER`) & verbatim `[po:row]` citations | `src/omni_one/packs/supplier_scorecard.py`, `sdks/ts/src/index.ts` | `tests/unit/test_supplier_scorecard.py`, `tests/unit/test_property_invariants*.py`, `node sdks/ts/tests/run.mjs` |
| `@omni-one/sdk-ts` v3.5.0 parity (`SDK_VERSION === "3.5.0"`, `37` endpoints, 8 new v3.5 interfaces in `index.ts` & `close.ts`, zero runtime deps, `analyzeBudgetVariance()`, `auditSuppliers()`, 429 retry, 400 fail-fast, native TS import) | `sdks/ts/package.json`, `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` | `node --check sdks/ts/src/index.ts && node --check sdks/ts/src/close.ts`, `node sdks/ts/tests/run.mjs`, `pytest tests/unit/test_sdk_contract.py` |
| Generated OpenAPI 1.1.0 snapshot & TS generated client stability (untouched) | `sdks/gen/openapi_snapshot.json`, `sdks/gen/typescript/client_generated.ts` | `node sdks/gen/typescript/tests/contract.mjs`, `python3 sdks/gen/regen.py` |
| Full 8-surface parity & 50 MCP Tools Milestone (MCP v3.5 `50 tools · 29 URIs · 4 prompts`, CLI `budget-variance` & `suppliers`, REST API, Python SDK, 32-engine benchmarks, 3,284+ algebraic property proofs, Showcase Edition 3.5 with `#nexus-studio`, `#runway-studio`, `#poas-studio`) | `src/omni_one/mcp/`, `src/omni_one/cli_commands/`, `src/omni_one/api/routes/`, `src/omni_one/sdk/`, `benchmarks/bench_suite.py`, `web/index.html` | Python MCP/API/CLI/SDK/property suites, `benchmarks/bench_suite.py` |
| ADR-0016 index & relative Markdown link integrity | `docs/adr/0016-fpa-budget-variance-and-supplier-scorecard.md`, `docs/adr/README.md` | `python3 scripts/check_docs_links.py` |

```bash
node --check sdks/ts/src/index.ts && node --check sdks/ts/src/close.ts
node sdks/ts/tests/run.mjs
node sdks/gen/typescript/tests/contract.mjs
python3 sdks/gen/regen.py
python3 scripts/check_docs_links.py
PYTHONPATH=src python3 -m pytest tests/unit/test_sdk_contract.py -v
```
