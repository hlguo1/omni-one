# Changelog

All notable changes. Format: Keep a Changelog. Versioning: SemVer.

## [3.5.0] - 2026-12-07

### Added
- **FP&A Operating Budget-vs-Actuals, Price/Volume Variance & Rolling Full-Year Reforecast Engine (`budget-1.0`)** `src/omni_one/packs/budget_variance.py` + `docs/adr/0016-fpa-budget-variance-and-supplier-scorecard.md`:
  - Pure deterministic, stdlib-only sidecar (`schema_version: "budget-1.0"`) computing exact integer-cent `Decimal` (`ROUND_HALF_UP`) operating budget-vs-actuals variance with unambiguous signed Net Income impacts (`FAVORABLE` / `UNFAVORABLE` / `ON_BUDGET` across `REVENUE` and `EXPENSE`), exact 2-factor integer-cent SKU Price/Volume decomposition (`volume_variance = (Q_a - Q_b) * P_b`, `price_variance = (P_a - P_b) * Q_a`), rolling Full-Year Reforecast (`YTD Actual + Remaining Budget`), and ranked material variance drivers with CFO actions and verbatim `[bva:row]` / `[pv:row]` citations.
  - On the built-in `seed=42` FY2026 (`2026-YTD-Q3`, 9 completed months, 8 lines, 4 SKUs) operating plan demo: **YTD Revenue Budget `$1,200,000.00` vs Actual `$1,264,850.00`** (**`+$64,850.00`** / `+5.40%` `FAVORABLE` = **Volume `+$123,000.00`** + **Price `-$58,150.00`**, **`0c` drift**), **YTD Net Income Budget `$116,280.00` vs Actual `$100,859.60`** (**`-$15,420.40`** / `-13.26%`, `BUDGET_OVERRUN_ALERT`, `6` material drivers led by Paid Marketing `-$44,460.00` & COGS `-$36,000.00`), rolling to **Full-Year Reforecast Net Income `$154,971.60`** (`$100,859.60` YTD Actual + `$54,112.00` Remaining Budget) vs **FY Budget Net Income `$170,392.00`** — with exact 3-way conservation asserted unconditionally (`variance_conservation_verified=True`, `pv_conservation_verified=True`, `reforecast_conservation_verified=True`, `0c` drift).
  - Wired end-to-end across CLI (`omni-one budget-variance --demo`), REST API (`POST /api/v1/seller/budget-variance`), MCP (`budget_variance` tool + `omni://shop/budget-variance` resource), Python SDK (`OmniOneClient.analyze_budget_variance()`), and TypeScript SDK (`client.analyzeBudgetVariance()`).
- **Supplier OTIF Scorecard & Unit Cost-Creep Auditor (`supplier-1.0`)** `src/omni_one/packs/supplier_scorecard.py` + `docs/adr/0016-fpa-budget-variance-and-supplier-scorecard.md`:
  - Pure deterministic, stdlib-only sidecar (`schema_version: "supplier-1.0"`) auditing PO receipts in exact integer-cent `Decimal` arithmetic (`ROUND_HALF_UP`) for On-Time In-Full (`OTIF`), Fill Rate, Defect Loss, and silent unit cost-creep above contract prices, producing a strictly conserved 100-point weighted vendor scorecard (`35` OTIF + `20` Fill Rate + `25` Quality + `20` Cost Discipline = `100` max, `score_conservation_verified=True`), deterministic letter grades (`A`–`F`), procurement verdicts (`PREFERRED_PARTNER`, `AUDIT_QUALITY`, `NEGOTIATE_REBATE`, `DUAL_SOURCE_URGENT`, `MONITOR`), and a prioritized rebate/RMA `action_queue` with verbatim `[po:row]` citations.
  - On the built-in `seed=42` procurement demo (`14` POs across `4` suppliers, `SUPPLY_RISK_ALERT`): **Portfolio OTIF `78.57%`** (`11/14`), **Fill Rate `89.30%`**, **Defect Rate `1.70%`**, **Contract Spend `$47,882.00` → Actual Spend `$49,038.50` → Overcharge `$1,156.50` (`+242bps`) + Defect Loss `$988.90` = Total Recoverable `$2,145.40`** (`creep_conservation_verified=True` `0c` drift, `score_conservation_verified=True`), grading `SUP-PACIFIC-TEXTILES` `100` (`A` `PREFERRED_PARTNER`), `SUP-NOVA-ROAST` `83` (`B` `AUDIT_QUALITY`), `SUP-APEX-CERAMICS` `82` (`B` `NEGOTIATE_REBATE`, `+856bps` creep), and `SUP-VALLEY-PACK` `57` (`F` `DUAL_SOURCE_URGENT`, `0.0%` OTIF).
  - Wired end-to-end across CLI (`omni-one suppliers --demo`), REST API (`POST /api/v1/seller/suppliers`), MCP (`suppliers` tool + `omni://shop/suppliers` resource), Python SDK (`OmniOneClient.audit_suppliers()`), and TypeScript SDK (`client.auditSuppliers()`).
- **MCP v3.5 — 50 MCP Tools Milestone** `src/omni_one/mcp/`:
  - Bumped `SERVER_INFO["version"]` to `"3.5.0"` and crossed the **50 MCP Tools Milestone**: **50 tools** (adding `budget_variance` and `suppliers`), **29 resource URIs** (27 concrete resources — adding `omni://shop/budget-variance` and `omni://shop/suppliers` — plus 2 URI templates), and **4 grounded prompts**.
- **3rd Live Zero-CDN Interactive Browser Studio (`#nexus-studio`) & Flagship Showcase Edition 3.5** `web/index.html` + `web/assets/docs-data.js` + `web/assets/showcase.js`:
  - Launched our **3rd live zero-CDN interactive browser studio**: **`#nexus-studio` ("Interactive 50-State Economic Sales-Tax Nexus Radar")** right below `#poas-studio` (preserving BOTH live `#runway-studio` AND live `#poas-studio` completely intact, zero `.jpg` images, zero external CDNs, `0px` mobile overflow at `390px`). Features 3 GMV scale presets (`Starter $350k`, `Golden Demo $945.4k`, `Hypergrowth $2.2M`), 9 interactive state registration toggle pills (`FL`, `GA`, `WA`, `PA`, `CO`, `CA`, `TX`, `NY`, and NOMAD-locked `OR` `EXEMPT 0%`) that instantaneously recompute exact integer-cent uncollected back-tax exposure (`$14,791.68` → `$6,774.84` when `FL` registered → `$0.00` when `FL` & `GA` registered), and a live responsive inline SVG horizontal threshold gauge chart (`#nexus-svg`) with `80% WATCH` and `100% TRIGGER` threshold lines.
  - Upgraded Flagship Showcase & standalone artifact to **Edition 3.5**: **30 interactive CLI Workbench tabs** (adding `29 · budget-variance` & `30 · suppliers`), **22 Living Docs chapters** (adding `Doc 22 · 22 · FP&A Budget-vs-Actuals, Supplier OTIF Scorecards & 50-Tool MCP Milestone` + `ADR-0016` in `Doc 10`), **50-tool / 29-URI MCP v3.5** filterable catalog (`All (50)` · `Core (6)` · `Proof (5)` · `Sidecars (27)` · `Domain (12)`), and `⌘K` palette bindings for `budget_variance`, `suppliers`, and `#nexus-studio`.
- **ADR-0016, 3,284+ Full-Platform Algebraic Property Proofs, `@omni-one/sdk-ts` v3.5.0 & 32-Engine Benchmarks**:
  - Accepted **ADR-0016** (*FP&A Operating Budget Variance & Supplier OTIF / Cost-Creep Scorecard Architecture* — **16** total accepted ADRs: `ADR-0001`–`ADR-0016`), expanding full-platform algebraic property proofs to **3,284+** deterministic trials (`1,704` in v3 across 14 engines) covering `33` pure sidecars & orchestrators.
  - Expanded zero-dependency `@omni-one/sdk-ts` v3.5.0 (`sdks/ts/`) to **37 typed endpoints**, **260/260 offline checks passing**, **86/86 contract checks passing**, and `REGEN PASS`, adding `analyzeBudgetVariance()`, `auditSuppliers()`, and 8 strongly typed interfaces.
  - Expanded `benchmarks/bench_suite.py` and `docs/BENCHMARKS.md` to **32 deterministic engine workloads** (adding `budget_variance` and `supplier_scorecard`).

## [3.4.0] - 2026-12-07

### Added
- **B2B Wholesale AR Aging & ASC 326 CECL Credit Shield (`ar_aging-1.0`)** `src/omni_one/packs/ar_aging.py` + `docs/adr/0015-b2b-ar-aging-and-promo-margin-auditor.md`:
  - Pure deterministic, stdlib-only sidecar (`schema_version: "ar_aging-1.0"`) computing exact integer-cent `Decimal` (`ROUND_HALF_UP`) 5-bucket wholesale receivable aging (`CURRENT`, `DAYS_1_30`, `DAYS_31_60`, `DAYS_61_90`, `DAYS_OVER_90`), monotonic FASB **ASC 326 CECL** bad-debt reserve schedules (`0.5%`, `2.0%`, `8.0%`, `25.0%`, `65.0%`), DSO, `2/10 NET 30` annualized financing benchmark (`36.73% APR`), hard credit-limit enforcement (`CREDIT_HOLD`, `OVER_LIMIT`, `PAST_DUE_STOP`, `WATCH`, `HEALTHY`), and a prioritized `collections_queue` (`FINAL_DEMAND_HOLD`, `FIRM_NOTICE`, `FRIENDLY_REMINDER`) with verbatim `[ar:row]` citations.
  - On the built-in `seed=42` wholesale demo (as of `2026-11-15`, `6` wholesale accounts / `10` open invoices across all 5 buckets): **Total Open AR `$51,800.00`** (`$29,350.00` current + `$22,450.00` past due = `43.34%`), **ASC 326 CECL Allowance `$4,852.75`** (`9.37%` effective reserve) → **Net Realizable AR `$46,947.25`**, **DSO `32.4d`** (`$48,000.00` 30d credit sales, weighted avg DPD `22.9d`), **3 blocked accounts** (`ACC-METRO` `CREDIT_HOLD` @ 108d `$4,600.00`, `ACC-HARBOR` `OVER_LIMIT` @ `115.00%` `$13,800.00/$12,000.00`, `ACC-SUMMIT` `PAST_DUE_STOP` @ 75d `$8,400.00`), and `5` prioritized collections actions — with unconditional `0c` conservation asserted (`ar_conservation_verified=True`, `allowance_conservation_verified=True`).
  - Wired end-to-end across CLI (`omni-one ar-aging --demo`), REST API (`POST /api/v1/seller/ar-aging`), MCP (`ar_aging` tool + `omni://shop/ar-aging` resource), Python SDK (`OmniOneClient.audit_ar_aging()`), and TypeScript SDK (`client.auditArAging()`).
- **Promo, Coupon & Discount-Stacking Margin Auditor (`promo-1.0`)** `src/omni_one/packs/promo_auditor.py` + `docs/adr/0015-b2b-ar-aging-and-promo-margin-auditor.md`:
  - Pure deterministic, stdlib-only sidecar (`schema_version: "promo-1.0"`) auditing checkout orders for negative-margin promo bleed, leaked restricted VIP/staff coupon spikes (`LEAKED_CODE_SPIKE`), and multi-code stacking abuse (`STACKING_ABUSE`) using exact integer-cent `Decimal` P&L math and signed-exact rational (`fractions.Fraction`) **Hamilton Largest-Remainder** stacked-code apportionment (`0c` conservation residual across stacked orders).
  - On the built-in `seed=42` `7d` demo (`19` orders: `15` promo, `4` full-price, `3` stacked `BUNDLE20+WELCOME15` @ `35.0%`, `9` negative-margin): **Total Gross `$2,405.00`** → **Discounts `$600.75`** (`30.73%` eff. promo) → **Net Revenue `$1,804.25`** → **Net Profit `+$302.74`** (`16.78%` margin); **Negative-Margin Bleed `$113.75`** + **Excess Discount Above 25% Cap `$178.25`** → **Projected 30d Margin Saved `$763.93`** (`VIP40` leaked `$607.50/30d`, `BUNDLE20+WELCOME15` stacked `$156.43/30d`, `SAVE20` capped `$50.91/30d`) with exact `0c` conservation asserted (`discount_conservation_verified=True`, `profit_conservation_verified=True`) and verbatim `[orders:row]` citations.
  - Wired end-to-end across CLI (`omni-one promo-audit --demo`), REST API (`POST /api/v1/seller/promo-audit`), MCP (`promo_audit` tool + `omni://shop/promo-audit` resource), Python SDK (`OmniOneClient.audit_promo_margins()`), and TypeScript SDK (`client.auditPromoMargins()`).
- **World-Class OSS Architecture & Governance** `ARCHITECTURE.md` + `CONTRIBUTING.md` + `SECURITY.md` + `Makefile` + `.github/PULL_REQUEST_TEMPLATE.md`:
  - Added root-level `ARCHITECTURE.md` (`matklad`-inspired codebase map documenting the bird's-eye mental model, Quad-Facade boundaries, 12 domain closes, 31 pure sidecars, and non-negotiable platform invariants).
  - Modernized `CONTRIBUTING.md` (10-step Quad-Facade extension playbook), `SECURITY.md` (offline threat model, VCP boundaries, strict-CSP policy, salted SHA-256 PII redaction), `Makefile` (one-command `make verify` pre-PR gate), and `.github/PULL_REQUEST_TEMPLATE.md`.
- **ADR-0015 & 3,004+ Full-Platform Algebraic Property Proofs** `docs/adr/0015-b2b-ar-aging-and-promo-margin-auditor.md` + `tests/unit/test_property_invariants_v3.py`:
  - Accepted **ADR-0015** (*B2B Wholesale AR Aging (ASC 326 CECL) & Promo / Discount-Stacking Margin Auditor Architecture* — **15** total accepted ADRs: `ADR-0001`–`ADR-0015`), expanding full-platform algebraic property proofs to **3,004+** deterministic trials (**`1,424` in v3 across 12 engines**) covering `31` pure sidecars & orchestrators.
- **Modular MCP v3.4** `src/omni_one/mcp/`:
  - Bumped `SERVER_INFO["version"]` to `"3.4.0"` and expanded to **48 tools** (adding `ar_aging` and `promo_audit`), **27 resource URIs** (25 concrete resources — adding `omni://shop/ar-aging` and `omni://shop/promo-audit` — plus 2 URI templates), and **4 grounded prompts**.
- **TypeScript SDK v3.4 (`@omni-one/sdk-ts` v3.4.0)** `sdks/ts/`:
  - Expanded zero-dependency Fetch client (Node 18+ & browsers) to **35 typed endpoints**, **238/238 offline checks passing**, **86/86 contract checks passing**, and `REGEN PASS`, adding `auditArAging()` (`POST /api/v1/seller/ar-aging`), `auditPromoMargins()` (`POST /api/v1/seller/promo-audit`), and 9 strongly typed interfaces.
- **30-Engine Reproducible Benchmarks Milestone & Flagship Showcase Edition 3.4**:
  - Reached the **30 deterministic engine workloads** milestone in `benchmarks/bench_suite.py` and `docs/BENCHMARKS.md` (adding `ar_aging` and `promo_auditor`).
  - Upgraded `web/index.html`, `web/assets/docs-data.js`, `web/assets/showcase.js`, and the standalone Showcase artifact to **Edition 3.4** (zero `.jpg` images, preserving BOTH live `#runway-studio` AND live `#poas-studio`), expanding to **28 interactive CLI Workbench tabs** (adding `27 · ar-aging` & `28 · promo-audit`), **21 Living Docs chapters** (adding `Doc 21 · 21 · B2B Wholesale AR Aging (CECL) & Promo Discount-Stacking Auditor` + `ADR-0015` & `ARCHITECTURE.md` in `Doc 10`), and **48-tool / 27-URI MCP v3.4** filterable catalog (`All (48)` · `Core (6)` · `Proof (5)` · `Sidecars (25)` · `Domain (12)`).

## [3.3.0] - 2026-12-07

### Added
- **GAAP 3-Statement Financial Package & SBA Lender Pack (`statements-1.0`)** `src/omni_one/packs/financial_statements.py` + `docs/adr/0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md`:
  - Pure deterministic, stdlib-only sidecar (`schema_version: "statements-1.0"`) generating institutional multi-step Income Statements, comparative Opening/Ending Balance Sheets, and indirect ASC 230 Statements of Cash Flows in exact integer-cent `Decimal` (`ROUND_HALF_UP`) arithmetic with non-negotiable 4-way exact-cent GAAP tie-out (`balance_sheet_balanced: True`, `retained_earnings_reconciled: True`, `cash_flow_reconciled: True`, `three_statement_tied_out: True`, `0c` imbalance asserted before return).
  - On the built-in `seed=42` `2026-Q3` demo (as of `2026-09-30`): **Net Revenue `$460,750.00`** (Gross `$485,000.00` − Returns `$24,250.00`), **Gross Profit `$294,880.00`** (`64.00%`), **EBITDA `$83,270.00`** (`18.07%`), **Net Income `$56,627.60`** (`12.29%`), **Operating Cash Flow `$59,860.00`** (`Free Cash Flow $41,360.00`, `105.71%` cash conversion), **Ending Cash `$168,360.00`**, and **Total Assets `$467,360.00` == Total Liabilities `$202,732.40` + Total Equity `$264,627.60`** (`0c` imbalance!), with safe Lender Ratios (`Current Ratio 3.81x`, `Quick Ratio 2.21x`, `Debt-to-Equity 0.77x`, `Working Capital $265,027.60`, `ROE 21.40%`, `Interest Coverage 32.57x` — deterministic `None` on zero/non-positive denominators, never `NaN`/`Infinity`).
  - Emits a self-contained printable zero-CDN strict-CSP HTML Lender Pack (`omni-financial-statements.html`, `20,474 B`, `default-src 'none'; style-src 'unsafe-inline'; img-src data:;`) — also wired live inside **Accountant PWA (`/accountant/`, `#statementsStudio`)** with deterministic offline fallback and 1-click download.
  - Wired end-to-end across CLI (`omni-one statements --demo`), REST API (`POST /api/v1/seller/statements`), MCP (`statements` tool + `omni://shop/statements` resource), Python SDK (`OmniOneClient.build_financial_statements()`), and TypeScript SDK (`client.buildFinancialStatements()`).
- **Multi-Warehouse Inventory Rebalancer & Statistical Safety-Stock Engine (`rebalance-1.0`)** `src/omni_one/packs/warehouse_rebalancer.py` + `docs/adr/0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md`:
  - Pure deterministic, stdlib-only sidecar (`schema_version: "rebalance-1.0"`) computing statistical safety stock & reorder points via exact `Decimal.sqrt()` (`ROUND_CEILING`), protecting donor inventory above a configurable cover floor (`35d`), and strictly gating every inter-warehouse transfer on positive unit contribution margin ROI (`unit_margin_cents > unit_transfer_cost_cents`, `avoided_stockout_profit > transfer_cost`).
  - On the built-in `seed=42` network (`4` nodes `US-WEST-LA`/`US-EAST-NJ`/`US-CENTRAL-TX`/`FBA-ONT8` × `4` SKUs = `16` cells, `95.0%` service level `z=1.65`): eliminates **`4` critical stockouts (`DOC < 5d`) → `0` post-plan** via **`5` strictly profitable transfers (`1,350` units)** costing **`$1,698.00`** to save **`$34,300.00`** avoided stockout profit — delivering **Net ROI `$32,602.00` (`20.20x` blended ROI multiple!)** with exact per-SKU unit conservation (`unit_conservation_verified: True`, `0` unit drift across all 4 SKUs) and exact financial conservation (`financial_conservation_verified: True`, `0c` drift) preserving verbatim `[inv:row]` citations.
  - Wired end-to-end across CLI (`omni-one rebalance --demo`), REST API (`POST /api/v1/seller/rebalance`), MCP (`rebalance` tool + `omni://shop/rebalance` resource), Python SDK (`OmniOneClient.plan_warehouse_rebalance()`), and TypeScript SDK (`client.planWarehouseRebalance()`).
- **Accountant PWA Live 3-Statement Lender Pack Studio (`#statementsStudio`)** `web/accountant/index.html` + `web/accountant/app.js`:
  - Added Section 9 live CPA & SBA-Lender GAAP 3-Statement Studio backed by `POST /api/v1/seller/statements` with deterministic offline GAAP preview fallback and 1-click download of zero-CDN strict-CSP `omni-financial-statements.html` — giving Omni-One **2 Executive Browser PWA Studios** (`/close/` CFO Studio `#cfoStudio` + `/accountant/` 3-Statement Lender Pack Studio `#statementsStudio`).
- **ADR-0014 & 2,724+ Full-Platform Algebraic Property Proofs** `docs/adr/0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md` + `tests/unit/test_property_invariants_v3.py`:
  - Accepted **ADR-0014** (*GAAP 3-Statement Financial Package Tie-Out & Multi-Warehouse Statistical Rebalancing Architecture* — **14** total accepted ADRs: `ADR-0001`–`ADR-0014`), expanding full-platform algebraic property proofs to **2,724+** deterministic trials (`1,144` in v3) across `29` pure sidecars & orchestrators.
- **Modular MCP v3.3** `src/omni_one/mcp/`:
  - Bumped `SERVER_INFO["version"]` to `"3.3.0"` and expanded to **46 tools** (adding `statements` and `rebalance`), **25 resource URIs** (23 concrete resources — adding `omni://shop/statements` and `omni://shop/rebalance` — plus 2 URI templates), and **4 grounded prompts**.
- **TypeScript SDK v3.3 (`@omni-one/sdk-ts` v3.3.0)** `sdks/ts/`:
  - Expanded zero-dependency Fetch client (Node 18+ & browsers) to **33 typed endpoints**, **216/216 offline checks passing**, **86/86 contract checks passing**, and `REGEN PASS`, adding `buildFinancialStatements()` (`POST /api/v1/seller/statements`), `planWarehouseRebalance()` (`POST /api/v1/seller/rebalance`), and 10 strongly typed interfaces.
- **28-Engine Reproducible Benchmarks & Flagship Showcase Edition 3.3**:
  - Expanded `benchmarks/bench_suite.py` and `docs/BENCHMARKS.md` to **28 deterministic engine workloads** (adding `financial_statements` `1.65 ms` / `606.6 packages/sec` and `warehouse_rebalancer` `1.92 ms` / `521.0 plans/sec`).
  - Upgraded `web/index.html`, `web/assets/docs-data.js`, `web/assets/showcase.js`, and the standalone Showcase artifact to **Edition 3.3** (zero `.jpg` images, preserving BOTH live `#runway-studio` AND live `#poas-studio`), expanding to **26 interactive CLI Workbench tabs** (adding `25 · statements` & `26 · rebalance`), **20 Living Docs chapters** (adding `Doc 20 · 20 · GAAP 3-Statement Financial Package & Multi-Warehouse Rebalancing` + `ADR-0014` in `Doc 10`), **46-tool / 25-URI MCP v3.3** filterable catalog (`All (46)` · `Core (6)` · `Proof (5)` · `Sidecars (23)` · `Domain (12)`), and Door 02 Accountant PWA `#statementsStudio` highlights.

## [3.2.0] - 2026-12-07

### Added
- **Multi-Processor Payout & Bank Settlement Reconciler (`payouts-1.0`)** `src/omni_one/packs/payout_reconciler.py` + `docs/adr/0013-payout-reconciliation-and-chargeback-shield.md`:
  - Pure deterministic, stdlib-only sidecar (`schema_version: "payouts-1.0"`) reconciling Orders ↔ Multi-Processor Settlement Batches (`shopify_payments`, `stripe`, `amazon_seller`, `paypal`, `square`, `etsy`, `tiktok_shop`) ↔ Operating Bank Deposits in exact integer-cent `Decimal` (`ROUND_HALF_UP`) math with 2-pass deterministic matching (exact `payout_id` → FIFO processor+amount) and four strictly verified penny-conservation identities (`reconciliation_conservation_verified: True`, `0c` drift).
  - On the built-in 5-batch / 5-deposit demo (`seed=42`): Gross Sales **`$22,770.00`** → Expected Payouts **`$19,595.56`** → Bank Deposited **`$16,551.91`** → Net Variance **`-$3,043.65`** (`3/5` matched: `PAY-SHP-001`, `PAY-STR-002`, `PAY-AMZ-005`; `1` short-paid: `PAY-PPL-003` **`-$47.50`**; `1` in-transit: `PAY-SHP-004` **`$3,180.40`**; `1` unmatched bank deposit: `DEP-UNK-901` **`+$184.25`**; `1` rolling reserve holdback: `PAY-AMZ-005` **`$410.00`** net held = `$620.00` held − `$210.00` released).
  - Emits a strictly balanced 8-account CPA clearing-account double-entry journal tie-out (`debits == credits == $23,164.25`, `clearing_journal_balanced: True`, explicit `1090 Assets:PayoutDiscrepancySuspense` separation) and a deterministically prioritized `exception_queue` preserving verbatim `[payout:row]` / `[bank:row]` citations.
  - Wired end-to-end across CLI (`omni-one payouts --demo`), REST API (`POST /api/v1/seller/payouts`), MCP (`payouts` tool + `omni://shop/payouts` resource), Python SDK (`OmniOneClient.reconcile_payouts()`), and TypeScript SDK (`client.reconcilePayouts()`).
- **Visa VAMP / Mastercard ECP Chargeback & Return-Fraud Defense Shield (`chargeback-1.0`)** `src/omni_one/packs/chargeback_shield.py` + `docs/adr/0013-payout-reconciliation-and-chargeback-shield.md`:
  - Pure deterministic, stdlib-only sidecar (`schema_version: "chargeback-1.0"`) evaluating card-network dispute compliance via exact integer basis-point cross-multiplication against Visa VAMP (`65 bps` early warning / `90 bps` breach) and Mastercard ECP (`100 bps` breach / `180 bps` excessive) with exact non-negative dispute headroom, salted SHA-256 PII redaction (`pii_redacted: True`, `cust_<12hex>` — zero raw emails, names, or PANs), and exact integer-cent combined-loss conservation (`loss_conservation_verified: True`, `0c` drift).
  - On the built-in 350-order demo (`seed=42`, `$36,110.00` gross): `9` returns (`$965.00`, `2.57%`) + `4` chargebacks (`1.14%` / `114 bps` → `BREACH` on BOTH Visa VAMP `90 bps` and Mastercard ECP `100 bps`, `0` dispute headroom), `$559.00` dispute principal + `$60.00` dispute fees = `$619.00` chargeback loss → **`$1,584.00`** total combined loss, **`$540.00`** open recoverable across 3 disputes (`CB-3001` `$271.00`, `CB-3002` `$160.00`, `CB-3003` `$109.00`), `1` serial returner flagged (`cust_8dcb96ac487d`, 5 orders / 4 returns / `80.00%` / `$461.00`), and `1` defect SKU flagged (`SKU-CERAMIC-LAMP`, `20.00%` return rate, `$673.00` loss) preserving verbatim `[orders:row]` / `[disputes:row]` citations.
  - Wired end-to-end across CLI (`omni-one chargebacks --demo`), REST API (`POST /api/v1/seller/chargebacks`), MCP (`chargebacks` tool + `omni://shop/chargebacks` resource), Python SDK (`OmniOneClient.audit_chargebacks()`), and TypeScript SDK (`client.auditChargebacks()`).
- **ADR-0013, 2,464+ Full-Platform Algebraic Property Proofs & ALL 7/7 Modernized Core Wiki Handbooks** `docs/adr/0013-payout-reconciliation-and-chargeback-shield.md` + `tests/unit/test_property_invariants_v3.py` + `docs/wiki/`:
  - Accepted **ADR-0013** (*Multi-Processor Payout Reconciliation & Visa VAMP / Mastercard ECP Chargeback Shield Architecture* — **13** total accepted ADRs: `ADR-0001`–`ADR-0013`), expanded algebraic property proofs to **2,464+** deterministic trials (`884` in v3), and completed full modernization of **ALL 7/7 Core Wiki Handbooks** (`01`–`07`) to v3.2.
- **Modular MCP v3.2** `src/omni_one/mcp/`:
  - Bumped `SERVER_INFO["version"]` to `"3.2.0"` and expanded to **44 tools** (adding `payouts` and `chargebacks`), **23 resource URIs** (21 concrete resources — adding `omni://shop/payouts` and `omni://shop/chargebacks` — plus 2 URI templates), and **4 grounded prompts**.
- **TypeScript SDK v3.2 (`@omni-one/sdk-ts` v3.2.0)** `sdks/ts/`:
  - Expanded zero-dependency Fetch client (Node 18+ & browsers) to **31 typed endpoints**, **195/195 offline checks passing**, **86/86 contract checks passing**, and `REGEN PASS`, adding `reconcilePayouts()` (`POST /api/v1/seller/payouts`) and `auditChargebacks()` (`POST /api/v1/seller/chargebacks`).
- **26-Engine Reproducible Benchmarks & Flagship Showcase Edition 3.2 with Live Interactive `#poas-studio`**:
  - Expanded `benchmarks/bench_suite.py` and `docs/BENCHMARKS.md` to **26 deterministic engine workloads** (adding `payout_reconciler` and `chargeback_shield`).
  - Upgraded `web/index.html`, `web/assets/docs-data.js`, `web/assets/showcase.js`, and the standalone Showcase artifact to **Edition 3.2** (zero `.jpg` images, preserving live `#runway-studio`), launching the brand-new **Interactive Ad-Spend POAS & Stop-Loss Studio (`#poas-studio`)** with 3 scenario presets (`demo`, `apparel`, `skincare`), 3 live range sliders (`#poas-margin`, `#poas-spend`, `#poas-rev`), exact integer-cent Break-Even ROAS / Target ROAS / Actual ROAS / POAS / Net Profit math, 4-tier stop-loss verdict pill (`SCALE` / `HOLD` / `CAP` / `PAUSE (STOP-LOSS)`), and dynamic pure-inline SVG waterfall (`#poas-svg`); expanding to **24 interactive CLI Workbench tabs** (adding `23 · payouts` & `24 · chargebacks`), **19 Living Docs chapters** (adding `Doc 19 · 19 · Multi-Processor Payout Reconciliation & Visa/Mastercard Chargeback Shield` + `ADR-0013` in `Doc 10`), and **44-tool / 23-URI MCP v3.2** filterable catalog (`All (44)` · `Core (6)` · `Proof (5)` · `Sidecars (21)` · `Domain (12)`).

## [3.1.0] - 2026-12-07

### Added
- **Subscription & Recurring Revenue Engine (`MRR/ARR Waterfall & Dunning Recovery`)** `src/omni_one/packs/subscription_metrics.py` + `docs/adr/0012-recurring-revenue-and-economic-nexus.md`:
  - Pure deterministic, stdlib-only sidecar (`schema_version: "subscriptions-1.0"`) computing exact integer-cent `Decimal` (`ROUND_HALF_UP`) MRR/ARR waterfall conservation (`mrr_conservation_verified: True`, `0c` drift across monthly, quarterly, and annual billing intervals).
  - On the built-in 15-account, 3-plan DTC demo (`seed=42`, `2026-11`): Starting MRR **`$858.00`** + New **`$88.00`** + Expansion **`$120.00`** + Reactivation **`$59.00`** − Contraction **`$30.00`** − Churn **`$29.00`** == Ending MRR **`$1,066.00`** (**`Net +$208.00`**, **`ARR $12,792.00`**), **`NRR 113.99%`**, **`GRR 93.12%`**, **`Quick Ratio 4.53x`**, **`ARPU $76.14`**, **`Implied LTV $719.35`** (`@ 65.0% GM`), `Status: HYPERGROWTH`, plus a revenue-prioritized **Dunning Recovery Queue** (**`$237.00/mo`** / **`$2,844.00/yr`** at risk across 3 failed-payment accounts: `SUB-1013` `$149/mo` 11d past due, `SUB-1014` `$59/mo`, `SUB-1015` `$29/mo`) preserving verbatim `[subs:line]` citations.
  - Wired end-to-end across CLI (`omni-one subscriptions --demo`), REST API (`POST /api/v1/seller/subscriptions`), MCP (`subscriptions` tool + `omni://shop/subscriptions` resource), Python SDK (`OmniOneClient.analyze_subscriptions()`), and TypeScript SDK (`client.analyzeSubscriptions()`).
- **US 50-State (+ DC) Economic Sales-Tax Nexus Monitor (*Wayfair* Shield)** `src/omni_one/packs/nexus_monitor.py` + `docs/adr/0012-recurring-revenue-and-economic-nexus.md`:
  - Pure deterministic, stdlib-only sidecar (`schema_version: "nexus-1.0"`) embedding a complete offline **51-jurisdiction** statutory threshold registry (`50 states + DC`: 5 NOMAD `NO_STATE_SALES_TAX`, 1 NY `SALES_AND_TXNS` `$500k AND 100 txns`, 19 `SALES_OR_TXNS`, 26 `SALES_ONLY`) with exact cross-state integer-cent gross-sales conservation (`sales_conservation_verified: True`, `0c` residual).
  - On the built-in trailing-12-month demo (`seed=42`, 9 active states, `2,126` orders): **`$945,400.00`** total US gross sales, **2 TRIGGERED** (`FL` `$118,450.00` / `118.45%`, est. exposure `$8,016.84`; `GA` `236` orders / `118.00%`, est. exposure `$6,774.84`), **2 APPROACHING** (`WA` `86.42%`, `PA` `82.15%`), total estimated back-tax exposure **`$14,791.68`**, and prioritized registration queue preserving verbatim order citations.
  - Wired end-to-end across CLI (`omni-one nexus --demo`), REST API (`POST /api/v1/seller/nexus`), MCP (`nexus` tool + `omni://shop/nexus` resource), Python SDK (`OmniOneClient.audit_nexus()`), and TypeScript SDK (`client.auditNexus()`).
- **Interactive Autonomous CFO Brief Studio in Daily Close PWA (`/close/`)** `web/close/index.html` + `web/close/app.js`:
  - Live `POST /api/v1/seller/cfo` executive studio panel (`#cfoStudio`) rendering 5-pillar CFO Health Score bars, globally ranked **`$6,526.90/30d`** priority actions, RFC-6962 `VERIFIED 8/8` badge, 1-click `omni-cfo-brief.html` download, and deterministic offline fallback.
- **ADR-0012, 2,180+ Full-Platform Algebraic Property Proofs & 5 Modernized Core Wiki Handbooks** `docs/adr/0012-recurring-revenue-and-economic-nexus.md` + `tests/unit/test_property_invariants_v3.py` + `docs/wiki/`:
  - Accepted **ADR-0012** (*Deterministic Recurring Revenue (MRR Waterfall / Dunning) & 51-Jurisdiction US Economic Nexus Architecture* — **12** total accepted ADRs: `ADR-0001`–`ADR-0012`), expanded algebraic property proofs to **2,180+** deterministic trials across `test_property_invariants.py`, `_v2.py`, and `_v3.py`, and modernized all **5** core wiki handbooks (`02`, `03`, `05`, `06`, `07`) to v3.1.
- **Modular MCP v3.1** `src/omni_one/mcp/`:
  - Bumped `SERVER_INFO["version"]` to `"3.1.0"` and expanded to **42 tools** (adding `subscriptions` and `nexus`), **21 resource URIs** (19 concrete resources — adding `omni://shop/subscriptions` and `omni://shop/nexus` — plus 2 URI templates), and **4 grounded prompts**.
- **TypeScript SDK v3.1 (`@omni-one/sdk-ts` v3.1.0)** `sdks/ts/`:
  - Expanded zero-dependency Fetch client (Node 18+ & browsers) to **29 typed endpoints**, **172/172 offline checks passing**, **86/86 contract checks passing**, and `REGEN PASS`, adding `analyzeSubscriptions()` (`POST /api/v1/seller/subscriptions`) and `auditNexus()` (`POST /api/v1/seller/nexus`).
- **24-Engine Reproducible Benchmarks & Flagship Showcase Edition 3.1**:
  - Expanded `benchmarks/bench_suite.py` and `docs/BENCHMARKS.md` to **24 deterministic engines** (adding `subscription_metrics` `0.959 ms` / `1,043 analyses/sec` and `nexus_monitor` `1.06 ms` / `943.5 audits/sec`).
  - Upgraded `web/index.html`, `web/assets/docs-data.js`, and `web/assets/showcase.js` to **Edition 3.1** (zero `.jpg` images, preserving live `#runway-studio`), expanding to **22 interactive CLI Workbench tabs** (adding `21 · subscriptions` & `22 · nexus`), **18 Living Docs chapters** (adding `Doc 18 · 18 · Recurring Revenue (MRR/NRR), 50-State Economic Nexus & Browser CFO Studio` + `ADR-0012` in `Doc 10`), and **42-tool / 21-URI MCP v3.1** filterable catalog (`All (42)` · `Core (6)` · `Proof (5)` · `Sidecars (19)` · `Domain (12)`).

## [3.0.0] - 2026-12-07

### Added
- **Unified Autonomous CFO Decision Brief Orchestrator** `src/omni_one/packs/cfo_orchestrator.py` + `docs/adr/0011-quad-facade-sdk-and-cfo-orchestration.md`:
  - Pure deterministic, stdlib-only fan-out/fan-in orchestrator (`schema_version: "cfo-brief-1.0"`) composing **10 core deterministic engines** (`daily_close` + VCP proof, `tax_cash_reserve`, `accounting_ledger`, `cash_runway`, `margin_sentinel`, `fee_auditor`, `pricing_optimizer`, `dead_stock`, `cohort_ltv`, `landed_cost`) from a single canonical anchor close with zero LLM arithmetic.
  - Synthesizes ONE globally ranked Priority Action Plan (**`$6,526.90/30d`** across 10 ranked actions — 4 `P0_TODAY`, 6 `P1_THIS_WEEK` — on demo, `impact_conservation_verified: True`), a 5-pillar CFO Health Score (`0–100` across Cash Solvency, Margin Integrity, Fee Cleanliness, Ledger & Proof, Inventory Velocity + executive grade — `48/100` Grade D on demo), a canonical **RFC-6962 `cfo_brief_merkle_root`** (`b5df28699473...` with per-engine `O(log M)` inclusion proofs and independent 8-check `verify_cfo_brief()`), and a zero-CDN strict-CSP printable `cfo_brief.html`.
  - Wired end-to-end across CLI (`omni-one cfo --demo --verify --html-out ./cfo_brief.html`), REST API (`POST /api/v1/seller/cfo`), MCP (`cfo_brief` tool + `omni://shop/cfo-brief` resource), Python SDK (`OmniOneClient.cfo_brief()`), and TypeScript SDK (`client.cfoBrief()`).
- **Multi-Channel Ad-Spend POAS, Break-Even ROAS & Stop-Loss Engine** `src/omni_one/packs/ad_roas.py`:
  - Pure deterministic, stdlib-only sidecar (`schema_version: "ad-roas-1.0"`) calculating contribution-margin Break-Even ROAS (**`1.82x`** at `55%` margin) & Target ROAS (**`2.50x`** at `15%` target profit), Profit on Ad Spend (`POAS`, `1.193x` blended across `$2,400.00` spend → `$5,206.00` revenue, `+$463.30` net profit, `$1,450.00` / `60.4%` wasted spend), and 4-tier stop-loss verdicts (`SCALE`, `OPTIMIZE`, `CAP_BUDGET`, `PAUSE_IMMEDIATELY`) across 6 paid channels (`email_klaviyo`, `google`, `etsy_ads`, `meta`, `pinterest`, `tiktok_ads`).
  - Executes exact Hamilton Largest-Remainder zero-sum budget reallocation (**`$970.00`** shifted from 2 paused + 1 capped campaigns into 2 `SCALE` winners → **`+$3,169.89/7d`** / **`+$13,585.24/30d`** profit lift on demo, `budget_conservation_verified: True`, 0¢ drift) preserving verbatim `[ads_export.csv:line]` citations.
  - Wired end-to-end across CLI (`omni-one ad-roas --demo`), REST API (`POST /api/v1/seller/ad-roas`), MCP (`ad_roas` tool + `omni://shop/ad-roas` resource), Python SDK (`OmniOneClient.analyze_ad_roas()`), and TypeScript SDK (`client.analyzeAdRoas()`).
- **Quad-Facade Modular Architecture — Python SDK Decomposition (`ADR-0011`)** `src/omni_one/client.py` + `src/omni_one/sdk/` + `docs/adr/0011-quad-facade-sdk-and-cfo-orchestration.md`:
  - Completed Omni-One's **Quad-Facade Modular Architecture** across all 4 user-facing surfaces — MCP (`mcp_server.py` → `mcp/`), CLI (`cli.py` → `cli_commands/`), REST API (`api/ops.py` 65 LOC → `api/routes/`), and Python SDK (`src/omni_one/client.py` reduced **1,952 → 52 LOC**, a 97.3% reduction delegating to `src/omni_one/sdk/{transport,core_closes,finance_sidecars,ops_sidecars}.py` with 49/49 methods bit-for-bit identical, **0 `# type: ignore`**, and **`6.0 ms`** cold import).
  - Accepted **ADR-0011** (*Quad-Facade Python SDK Architecture & Autonomous CFO Brief Orchestration* — 11 total ADRs: `ADR-0001`–`ADR-0011`) and expanded algebraic property proofs to **1,580+**.
- **Modular MCP v3.0** `src/omni_one/mcp/`:
  - Bumped `SERVER_INFO["version"]` to `"3.0.0"` and expanded to **40 tools** (adding `ad_roas` and `cfo_brief`), **19 resource URIs** (17 concrete resources — adding `omni://shop/ad-roas` and `omni://shop/cfo-brief` — plus 2 URI templates), and **4 grounded prompts**.
- **TypeScript SDK v3.0 (`@omni-one/sdk-ts` v3.0.0)** `sdks/ts/`:
  - Expanded zero-dependency Fetch client (Node 18+ & browsers) to **27 typed endpoints** and **155/155 offline checks passing**, adding `analyzeAdRoas()` (`POST /api/v1/seller/ad-roas`) and `cfoBrief()` (`POST /api/v1/seller/cfo`) with verbatim citation and Merkle root passthrough.
- **22-Engine Reproducible Benchmarks & Flagship Showcase Edition 3.0**:
  - Expanded `benchmarks/bench_suite.py` and `docs/BENCHMARKS.md` to **22 deterministic engines** (adding `ad_roas` and `cfo_orchestrator`).
  - Upgraded `web/index.html`, `web/assets/docs-data.js`, and `web/assets/showcase.js` to **Edition 3.0** (zero `.jpg` images, preserving live `#runway-studio`), expanding to **20 interactive CLI Workbench tabs** (adding `19 · ad-roas` & `20 · cfo`), **17 Living Docs chapters** (adding `Doc 17 · 17 · Autonomous CFO Orchestrator, Ad-Spend POAS & Quad-Facade SDK` + `ADR-0011` in `Doc 10`), and **40-tool / 19-URI MCP v3.0** filterable catalog (`All (40)` · `Core (6)` · `Proof (5)` · `Sidecars (17)` · `Domain (12)`).

## [2.8.0] - 2026-12-07

### Added
- **Landed-Cost & Customs/Tariff Margin Shield** `src/omni_one/packs/landed_cost.py` + `docs/adr/0010-exact-apportionment-and-zero-penny-drift.md`:
  - Pure deterministic, stdlib-only sidecar (`schema_version: "landed-cost-1.0"`) allocating shared inbound shipment overhead (freight, marine insurance, customs brokerage, packaging, 3PL receiving) across SKUs via exact **Hamilton Largest-Remainder** integer-cent apportionment (`apportionment_verified: True`, `apportionment_residual_cents == 0`, zero penny drift across all 4 allocation bases: `value`, `weight`, `units`, `volume`).
  - Models **8 HTS tariff categories** (`textiles` Ch. 61–63 `12.0%`, `ceramics` Ch. 69 `8.5%`, `leather_bags` Ch. 42 `16.0%`, `electronics` Ch. 85 `3.5%`, `prints_paper` Ch. 49 `0.0%`, `jewelry` Ch. 71 `5.5%`, `cosmetics` Ch. 33 `4.0%`, `general` Ch. 96 `6.5%`), quantifies naive-vs-true landed margin illusion (**`71.46%` naive → `57.33%` true · `1,413 bps` illusion**, factory `$1,375.00` + shared `$830.00` + duty `$139.25` = **`$2,344.25`** landed, `+70.49%` hidden markup on `SHIP-DEMO-042`), simulates **`+10%` / `+25%` / `+50%` tariff stress shocks** with margin-defending retail price targets, and emits a ready-to-import `CloseMemory` `cost_catalog_patch` preserving `[landed:<shipment>:<sku>]` citations.
  - Wired end-to-end across CLI (`omni-one landed-cost --demo`), REST API (`POST /api/v1/seller/landed-cost`), MCP (`landed_cost` tool + `omni://shop/landed-cost` resource), Python SDK (`OmniOneClient.compute_landed_costs()`), and TypeScript SDK (`client.computeLandedCosts()`).
- **Dead-Stock, Carrying-Cost & Liquidation Markdown Planner** `src/omni_one/packs/dead_stock.py`:
  - Pure deterministic, stdlib-only sidecar (`schema_version: "dead-stock-1.0"`) performing exact integer-cent inventory capital conservation (`capital_conservation_verified: True`) across **5 aging classifications** (`FAST_MOVER`, `HEALTHY`, `OVERSTOCK`, `SLOW_MOVER`, `DEAD_STOCK`), Days of Supply (`DOS`), `GMROI`, and monthly carrying bleed (`$7,204.00` trapped capital · `$5,660.00` dead+slow · `$144.08/mo` / `$1,728.96/yr` carrying bleed across 6 SKUs / 658 units on the built-in demo).
  - Builds a **5-tier cash-positive liquidation markdown ladder** (`0%`, `15%`, `25%`, `40%`, `60%`) guarded by an exact `ROUND_CEILING` `min_cash_positive_clearance_price_usd` solvency floor (`$4.92` at `8.5%` fee + `$4.50` shipping), freeing **`$9,725.97`** cash + **`$699.60`** carrying cost avoided (`$10,425.57` net recovery) while preserving verbatim `[inventory.csv:line]` citations.
  - Wired end-to-end across CLI (`omni-one dead-stock --demo`), REST API (`POST /api/v1/seller/dead-stock`), MCP (`dead_stock` tool + `omni://shop/dead-stock` resource), Python SDK (`OmniOneClient.analyze_dead_stock()`), and TypeScript SDK (`client.analyzeDeadStock()`).
- **1,560+ Full-Platform Algebraic Property Proofs & `ADR-0010`** `tests/unit/test_property_invariants_v2.py` + `docs/adr/0010-exact-apportionment-and-zero-penny-drift.md`:
  - Expanded randomized deterministic algebraic invariant proofs across `test_property_invariants.py` and `test_property_invariants_v2.py` to **1,560+ proofs** covering VCP Merkle, RFC-8785 JCS, Ledger, Diff, FX, Fee Auditor, Portfolio Consolidation, Cash Runway, Cohort Zero-PII, Tax Season 1099-K/1040-ES, Pricing Optimizer, Landed-Cost Hamilton Apportionment, and Dead-Stock Capital Conservation.
  - Accepted **ADR-0010** (*Exact Integer-Minor-Unit Arithmetic & Hamilton Largest-Remainder Apportionment (Zero Penny Drift)* — 10 total ADRs: `ADR-0001`–`ADR-0010`).
- **Modular MCP v2.8** `src/omni_one/mcp/`:
  - Bumped `SERVER_INFO["version"]` to `"2.8.0"` and expanded to **38 tools** (adding `landed_cost` and `dead_stock`), **17 resource URIs** (15 concrete resources — adding `omni://shop/landed-cost` and `omni://shop/dead-stock` — plus 2 URI templates), and **4 grounded prompts**.
- **TypeScript SDK v2.8 (`@omni-one/sdk-ts` v2.8.0)** `sdks/ts/`:
  - Expanded zero-dependency Fetch client (Node 18+ & browsers) to **25 typed endpoints** and **143/143 offline checks passing**, adding `computeLandedCosts()` (`POST /api/v1/seller/landed-cost`) and `analyzeDeadStock()` (`POST /api/v1/seller/dead-stock`) with verbatim `[landed:...]` and `[inventory.csv:line]` citation passthrough.
- **20-Engine Reproducible Benchmarks & Flagship Showcase Edition 2.8**:
  - Expanded `benchmarks/bench_suite.py` and `docs/BENCHMARKS.md` to **20 deterministic engines** (`landed_cost` `1.09 ms` / `919.2 shipments/sec`, `dead_stock` `1.38 ms` / `726.9 analyses/sec`).
  - Upgraded `web/index.html`, `web/assets/docs-data.js`, and `web/assets/showcase.js` to **Edition 2.8** (zero `.jpg` images, preserving live `#runway-studio`), expanding to **18 interactive CLI Workbench tabs** (adding `17 · landed-cost` & `18 · dead-stock`), **16 Living Docs chapters** (adding `Doc 16 · Landed-Cost Tariff Shield, Dead-Stock Liquidation & Exact Apportionment` + `ADR-0010` in `Doc 10`), and **38-tool / 17-URI MCP v2.8** filterable catalog (`All (38)` · `Core (6)` · `Proof (5)` · `Sidecars (15)` · `Domain (12)`).

## [2.7.0] - 2026-12-07

### Added
- **IRS Form 1099-K ↔ Schedule C Reconciliation & Quarterly 1040-ES Engine** `src/omni_one/packs/tax_season.py`:
  - Pure deterministic, stdlib-only sidecar (`schema_version: "tax-season-1.0"`) reconciling marketplace Form 1099-K Box 1a gross volume (`$104,832.97` on 12-close demo) directly into IRS Schedule C (Form 1040) Line 1–31 net profit (`$42,886.00`) in exact `decimal.Decimal` integer cents (`reconciliation_verified: True`, `residual_cents == 0`).
  - Runs automated IRS CP2000 variance auditing (`MATCHED`, `OVERREPORTED_1099K_REVIEW`, `UNDERREPORTED_1099K`), computes Schedule SE (`15.3%` on `92.35%` = `$6,059.60`, half deductible `$3,029.80`) + federal/state income tax (`$16,820.77` reconciled vs `$41,117.66` naive raw 1099-K tax — saving **`$24,296.89`**), allocates penny-exact 4-quarter Form 1040-ES vouchers (`Q1 $4,205.20`, `Q2/Q3/Q4 $4,205.19`), quantifies the Tax Reserve Vault funding gap (`$5,382.65` at `68.0%` coverage), anchors all closes to VCP `close_digest`s, and exports CPA-ready CSV via `schedule_c_to_csv()`.
  - Wired end-to-end across CLI (`omni-one tax-season --demo`), REST API (`POST /api/v1/seller/tax-season`), MCP (`tax_season` tool + `omni://shop/tax-season` resource), Python SDK (`OmniOneClient.reconcile_tax_season()`), and TypeScript SDK (`client.reconcileTaxSeason()`).
- **Unit-Economics SKU Pricing & Shipping-Amortized Bundle Optimizer** `src/omni_one/packs/pricing_optimizer.py`:
  - Pure deterministic, stdlib-only sidecar (`schema_version: "pricing-1.0"`) computing exact `decimal.Decimal` (`ROUND_HALF_UP`) break-even (`break_even_price_usd`), minimum margin floor (`25%`), and target-margin (`55%`) prices for every SKU after COGS, outbound shipping, variable platform fees, and fixed transaction fees (`$0.30`).
  - Solves constant-elasticity (`e = -1.35`) Lerner profit-maximizing charm prices (`.99`, `.95`, `.00`) within safe guardrails (`-15%..+20%`), delivering **`+$21.30/30d`** (**`+$259.15/yr`**) on the golden demo close across 4 SKUs (`3 RAISE_PRICE`, `1 HOLD_OPTIMAL`, `0 FIX_UNDERWATER`), and models shipping-amortized 2-pack (`-8%`) & 3-pack (`-12%`) bundle economics saving outbound shipping labels + fixed transaction fees per single-parcel order (up to `$9.60` saved & `+$55.42` profit lift per 3-pack) while preserving verbatim `[file:line]` citations.
  - Wired end-to-end across CLI (`omni-one pricing --demo`), REST API (`POST /api/v1/seller/pricing`), MCP (`pricing_optimizer` tool + `omni://shop/pricing` resource), Python SDK (`OmniOneClient.optimize_pricing()`), and TypeScript SDK (`client.optimizePricing()`).
- **Triple-Facade Modular Architecture — REST API Route Decomposition (`ADR-0009`)** `src/omni_one/api/ops.py` + `src/omni_one/api/routes/` + `docs/adr/0009-triple-facade-api-modularization.md`:
  - Completed Omni-One's **Triple-Facade Modular Architecture** across all three user-facing protocol surfaces — MCP (`mcp_server.py` → `mcp/`), CLI (`cli.py` → `cli_commands/`), and REST API (`src/omni_one/api/ops.py` reduced from **1,678 LOC → 65 LOC**, a 96.1% reduction delegating to `src/omni_one/api/routes/{meta,seller_sidecars,domain_closes}.py`) with bit-for-bit route, OpenAPI, and singleton `COUNTERS` (`len == 20`) parity.
- **Modular MCP v2.7** `src/omni_one/mcp/`:
  - Bumped `SERVER_INFO["version"]` to `"2.7.0"` and expanded to **36 tools** (adding `tax_season` and `pricing_optimizer`), **15 resource URIs** (13 concrete resources — adding `omni://shop/tax-season` and `omni://shop/pricing` — plus 2 URI templates), and **4 grounded prompts**.
- **TypeScript SDK v2.7 (`@omni-one/sdk-ts` v2.7.0)** `sdks/ts/`:
  - Expanded zero-dependency Fetch client (Node 18+ & browsers) to **23 typed endpoints** and **131/131 offline checks passing**, adding `reconcileTaxSeason()` (`POST /api/v1/seller/tax-season`) and `optimizePricing()` (`POST /api/v1/seller/pricing`) with verbatim `[tax:...]`, `[vcp:close:...]`, and `[file:line]` citation passthrough.
- **18-Engine Reproducible Benchmarks & Flagship Showcase Edition 2.7**:
  - Expanded `benchmarks/bench_suite.py` and `docs/BENCHMARKS.md` to **18 deterministic engines** and accepted `ADR-0009` (9 total ADRs: `ADR-0001`–`ADR-0009`).
  - Upgraded `web/index.html`, `web/assets/docs-data.js`, and `web/assets/showcase.js` to **Edition 2.7** (zero `.jpg` images, preserving live `#runway-studio`), expanding to **16 interactive CLI Workbench tabs** (adding `15 · tax-season` & `16 · pricing`), **15 Living Docs chapters** (adding `Doc 15 · IRS 1099-K Tax Season, Pricing Optimizer & Triple-Facade Architecture` + `ADR-0009` in `Doc 10`), and **36-tool / 15-URI MCP v2.7** filterable catalog (`All (36)` · `Core (6)` · `Proof (5)` · `Sidecars (13)` · `Domain (12)`).

## [2.6.0] - 2026-12-07

### Added
- **Working-Capital Cash Runway & Supplier Terms Planner** `src/omni_one/packs/cash_runway.py`:
  - Pure deterministic, stdlib-only sidecar (`schema_version: "runway-1.0"`) translating any Daily Close, Tax Reserve Vault snapshot, and recurring bills into an exact `decimal.Decimal` integer-cent 30/60/90-day (1..365d) cash trajectory (`conservation_verified: True` verified on every simulated day).
  - Models **8-channel payout settlement lags** (`paypal`/`square` 1d, `shopify`/`stripe` 2d, `etsy`/`ebay` 3d, `tiktok` 7d, `amazon` 14d), fixed recurring bills & quarterly tax remittance, exact trough balance/date, `max_safe_owner_draw_today_usd`, ranked alerts with `[runway:day_N]` citations, and **4-term supplier payment what-if negotiation lift** (`NET0` `-$173.40` `SQUEEZE_RISK` → `SPLIT_50_50` `+$293.80` `TIGHT` `+$467.20` lift → `NET15`/`NET30` `+$761.00` `COMFORTABLE` `+$934.40` lift on the built-in demo).
  - Wired end-to-end across CLI (`omni-one runway --demo`), REST API (`POST /api/v1/seller/runway`), MCP (`cash_runway` tool + `omni://shop/runway` resource), Python SDK (`OmniOneClient.simulate_cash_runway()`), and TypeScript SDK (`client.simulateCashRunway()`).
- **Privacy-Safe Customer Cohort Retention & RFM/LTV Engine** `src/omni_one/packs/cohort_ltv.py`:
  - Pure deterministic, zero-PII sidecar (`schema_version: "cohort-ltv-1.0"`) pseudonymizing every raw buyer identifier via SHA-256 (`pseudonymize_customer() -> cust_<12-hex>`, `pii_redacted: True`) while preserving verbatim `[file:line]` order citations.
  - Computes monthly acquisition retention cohorts (`m0..m3`), exact repeat-purchase rate (`58.33%` on demo), gross-profit LTV:CAC (`4.48x` at `$18.00` CAC) & payback orders (`0.47` orders), deterministic **6-segment RFM partitioning** (`CHAMPIONS`, `LOYAL`, `AT_RISK_WHALE`, `NEW_PROMISING`, `ONE_TIME_BUYER`, `HIBERNATING`), and a ranked win-back priority queue (`11` targets · `5` at-risk whales · `$787.00` est. recovery).
  - Wired end-to-end across CLI (`omni-one cohorts --demo`), REST API (`POST /api/v1/seller/cohorts`), MCP (`cohort_ltv` tool + `omni://shop/cohorts` resource), Python SDK (`OmniOneClient.analyze_cohorts()`), and TypeScript SDK (`client.analyzeCohorts()`).
- **Modular `src/omni_one/cli_commands/` Facade (`ADR-0008`)** `src/omni_one/cli.py` + `src/omni_one/cli_commands/` + `docs/adr/0008-modular-cli-and-mcp-facades.md`:
  - Decomposed the monolithic 2,056-LOC `cli.py` into a ~145-LOC 100% backward-compatible facade delegating to 5 cohesive domain modules (`common.py`, `core_ops.py`, `sidecars.py`, `mcp_cli.py`, `closes.py`) — `6.6 ms` cold import, 0 warnings, lossless Typer introspection for dynamic `bash`/`zsh`/`fish` shell completions.
- **Modular MCP v2.6** `src/omni_one/mcp/`:
  - Bumped `SERVER_INFO["version"]` to `"2.6.0"` and expanded to **34 tools** (adding `cash_runway` and `cohort_ltv`), **13 resource URIs** (11 concrete resources — adding `omni://shop/runway` and `omni://shop/cohorts` — plus 2 URI templates), and **4 grounded prompts**.
- **TypeScript SDK v2.6 (`@omni-one/sdk-ts` v2.6.0)** `sdks/ts/`:
  - Expanded zero-dependency Fetch client (Node 18+ & browsers) to **21 typed endpoints** and **119/119 offline checks passing**, adding `simulateCashRunway()` (`POST /api/v1/seller/runway`) and `analyzeCohorts()` (`POST /api/v1/seller/cohorts`) with verbatim `[runway:day_N]` and `[file:line]` citation passthrough.
- **16-Engine Reproducible Benchmarks & Flagship Showcase Edition 2.6**:
  - Expanded `benchmarks/bench_suite.py` and `docs/BENCHMARKS.md` to **16 deterministic engines** and accepted `ADR-0008` (8 total ADRs: `ADR-0001`–`ADR-0008`).
  - Upgraded `web/index.html`, `web/assets/docs-data.js`, and `web/assets/showcase.js` to **Edition 2.6** with a live pure-JS integer-cent **Interactive Working-Capital Runway Simulator** (`#runway-studio` with Opening Cash slider, Payout Lag slider, `NET0`/`SPLIT_50_50`/`NET15`/`NET30` term pills & inline SVG 30-day cash curve), **14 interactive CLI Workbench tabs** (adding `13 · runway` & `14 · cohorts`), **14 Living Docs chapters** (adding `Doc 14 · Cash Runway, Privacy-Safe Cohorts & Modular CLI` + `ADR-0008` in `Doc 10`), and **34-tool / 13-URI MCP v2.6** filterable catalog (`All (34)` · `Core (6)` · `Proof (5)` · `Sidecars (11)` · `Domain (12)`).

## [2.5.0] - 2026-12-07

### Added
- **Marketplace & Payment Fee Schedule Auditor** `src/omni_one/packs/fee_auditor.py`:
  - Pure deterministic, stdlib-only sidecar (`schema_version: "fee-audit-1.0"`) auditing marketplace orders and payment-processor settlements against published fee schedules for **8 channels** (`shopify`, `etsy`, `amazon`, `stripe`, `paypal`, `square`, `tiktok`, `ebay`) plus custom schedule overrides using exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`).
  - Classifies hidden surcharges by root cause (`etsy_offsite_ads_surcharge`, `cross_border_or_fx_surcharge`, `category_or_weight_tier_misclassification`, `unscheduled_fee_overcharge`), quantifies 30-day & annualized recoverable leakage (`$29.40/day` · `$882.00/30d` · `$10,731.00/yr` across 4/10 orders on the demo), and generates copy-paste **Platform Fee Dispute Tickets** preserving verbatim `[file:line]` citations.
  - Wired end-to-end across CLI (`omni-one fee-audit --demo --tickets`), REST API (`POST /api/v1/seller/fee-audit`), MCP (`fee_audit` tool + `omni://shop/fee-audit` resource), Python SDK (`OmniOneClient.fee_audit()`), and TypeScript SDK (`client.auditFees()`).
- **Multi-Shop Cross-Border Portfolio Consolidator** `src/omni_one/packs/portfolio_consolidator.py` + `docs/adr/0007-portfolio-merkle-consolidation.md`:
  - Pure deterministic sidecar (`schema_version: "portfolio-1.0"`) consolidating `N` subsidiary shops across 12 currencies (`USD + EUR + GBP -> USD/EUR/JPY`) in exact `Decimal` integer minor units (`true_profit_minor == gmv_minor - fees_minor - shipping_minor - cogs_minor`, zero rounding residual).
  - Supports symmetric intercompany revenue/COGS eliminations (`G_net = G - E`, `C_net = C - E`, `net_profit_impact_minor == 0`), builds a canonical **Hierarchical RFC-6962 Portfolio Merkle Root** (`portfolio_merkle_root` + per-shop `O(log K)` inclusion proofs + 10-check `verify_portfolio_rollup()`), ranks shops by capital allocation (`SCALE_WINNER` / `CORE_PERFORMER` / `MARGIN_WATCH` / `CAPITAL_PROTECT`), and emits a **Consolidated Balanced Double-Entry Ledger** (QBO/Xero/Beancount, anchored directly to `portfolio_merkle_root`).
  - Wired end-to-end across CLI (`omni-one portfolio --demo --base USD --verify`), REST API (`POST /api/v1/seller/portfolio`), MCP (`portfolio_consolidate` tool + `omni://portfolio/consolidated` resource), Python SDK (`OmniOneClient.consolidate_portfolio()`), and TypeScript SDK (`client.consolidatePortfolio()`).
- **CLI Developer Ergonomics** `src/omni_one/packs/shell_completion.py`:
  - Dynamic zero-dependency shell completion generator (`omni-one completion bash|zsh|fish`, `completion-1.0`) introspecting live Typer commands and subcommands so scripts never drift.
  - Machine-readable `omni-one version --json` and `omni-one doctor --json` diagnostics for CI, scripts, and IDE integrations.
- **Modular MCP v2.5** `src/omni_one/mcp/`:
  - Bumped `SERVER_INFO["version"]` to `"2.5.0"` and expanded to **32 tools** (adding `fee_audit` and `portfolio_consolidate`), **11 resource URIs** (9 concrete resources — adding `omni://shop/fee-audit` and `omni://portfolio/consolidated` — plus 2 URI templates), and **4 grounded prompts**.
- **TypeScript SDK v2.5 (`@omni-one/sdk-ts` v2.5.0)** `sdks/ts/`:
  - Expanded zero-dependency Fetch client (Node 18+ & browsers) to **19 typed endpoints** and **107 offline checks passing**, adding `auditFees()` (`POST /api/v1/seller/fee-audit`) and `consolidatePortfolio()` (`POST /api/v1/seller/portfolio`) with verbatim `[file:line]` citation passthrough.
- **14-Engine Reproducible Benchmarks & Flagship Showcase Edition 2.5**:
  - Expanded `benchmarks/bench_suite.py` and `docs/BENCHMARKS.md` to **14 deterministic engines** and accepted `ADR-0007` (7 total ADRs: `ADR-0001`–`ADR-0007`).
  - Upgraded `web/index.html`, `web/assets/docs-data.js`, and `web/assets/showcase.js` to **Edition 2.5** with **12 interactive CLI Workbench tabs** (adding `11 · fee-audit` & `12 · portfolio`), **13 Living Docs chapters** (adding `Doc 13 · Fee Schedule Auditor, Portfolio Consolidation & Shell Completions` + `ADR-0007` in `Doc 10`), and **32-tool / 11-URI MCP v2.5** filterable catalog (`All (32)` · `Core (6)` · `Proof (5)` · `Sidecars (9)` · `Domain (12)`).

## [2.4.0] - 2026-12-07

### Added
- **Margin Sentinel Longitudinal Drift & Early-Warning Engine** `src/omni_one/packs/margin_sentinel.py` + `docs/adr/0006-robust-mad-iqr-margin-sentinel.md`:
  - Pure deterministic, stdlib-only statistical engine combining **Median + MAD Modified Z-Score** (`0.6745 * (x - median) / MAD`, 50% breakdown point immune to Black Friday / viral spikes, with deterministic MeanAD zero-MAD fallback), **Tukey IQR fences** (`1.5×` inner / `3.0×` outer), and **closed-form OLS linear trend slopes** over VCP hash-chained close history (`CloseMemory`).
  - Ships **6 dollar-quantified detectors** (`margin_erosion`, `fee_rate_creep`, `shipping_ratio_spike`, `cogs_drift`, `gmv_velocity_drop`, `risk_exposure_surge`) with non-overlapping 30-day profit drag estimates (`$1,050.33/30d` across 3 `CRITICAL` alerts on the 14-close demo) and full VCP hash-chain integrity auditing (`13 links · CHAIN INTACT`).
  - Wired end-to-end across CLI (`omni-one sentinel --demo`), REST API (`POST /api/v1/seller/sentinel`), MCP (`margin_sentinel` tool + `omni://shop/sentinel` resource), Python SDK (`OmniOneClient.margin_sentinel()`), and TypeScript SDK (`client.marginSentinel()`).
- **Zero-Network Notification & Digest Formatters** `src/omni_one/packs/notify_formats.py`:
  - Pure deterministic, stdlib-only payload builders for **Slack Block Kit**, **Discord Embeds**, **Microsoft Teams Adaptive Cards (v1.4)**, and **inline-CSS HTML/Text Email Digests** (`schema_version: "notify-1.0"`) — zero network I/O, strict platform block/character limits, full XSS (`html.escape(..., quote=True)`) and Slack `mrkdwn` (`&<>`) escaping, verbatim `[file:line]` citations, and VCP `close_digest` / `evidence_root` footers.
  - Wired end-to-end across CLI (`omni-one notify --demo --channel slack|discord|teams|email`), REST API (`POST /api/v1/seller/notify`), MCP (`notify_payload` tool), Python SDK (`OmniOneClient.notify_payload()`), and TypeScript SDK (`client.notifyPayload()`).
- **Modular MCP v2.4** `src/omni_one/mcp/`:
  - Bumped `SERVER_INFO["version"]` to `"2.4.0"` and expanded to **30 tools** (adding `margin_sentinel` and `notify_payload`), **9 resource URIs** (7 concrete resources — adding `omni://shop/sentinel` — plus 2 URI templates), and **4 grounded prompts**.
- **TypeScript SDK v2.4 (`@omni-one/sdk-ts` v2.4.0)** `sdks/ts/`:
  - Zero-dependency Fetch client (Node 18+ & browsers) achieving **100% v2.0–v2.4 sidecar parity** with **95 offline smoke checks passing** across `verifyClose`, `simulateProfit`, `closeHistory`, `taxCashReserve`, `proveClaim`, `accountingLedger`, `diffCloses`, `auditPacket`, `auditPacketZip`, `fxNormalize`, `marginSentinel`, and `notifyPayload`.
- **Accountant Verifier PWA Offline Audit-Packet Folder Verifier** `web/accountant/`:
  - 100% offline browser verifier for unzipped 13-file CPA/SBA Audit Packet folders validating RFC-6962 `packet_merkle_root`, per-file SHA-256 digests, RFC-8785 JCS `vcp.close_digest`, and double-entry ledger balance with bidirectional Python ↔ JS bit-for-bit parity (works on `file://` with WiFi off).
- **Flagship Showcase Edition 2.4** `web/index.html`, `web/assets/docs-data.js`, `web/assets/showcase.js`:
  - Upgraded to **10 interactive CLI Workbench tabs** (adding `09 · sentinel` & `10 · notify`), **12 Living Docs chapters** (adding `Doc 12 · Margin Sentinel & Zero-Network Digests` + `ADR-0006` in `Doc 10`), and **30-tool / 9-URI MCP v2.4** filterable catalog (`All (30)` · `Core (6)` · `Proof (5)` · `Sidecars (7)` · `Domain (12)`).

### Fixed
- **Zero `datetime.utcnow()` DeprecationWarnings**: replaced all 12 deprecated `datetime.utcnow()` calls across `src/` with timezone-aware `datetime.now(timezone.utc)` for clean Python 3.10–3.12 execution (zero Omni-One `DeprecationWarning`s).

## [2.3.0] - 2026-12-07

### Added
- **Self-Verifying CPA & SBA-Lender Audit Packets** `src/omni_one/packs/audit_packet.py` + `docs/adr/0005-self-verifying-audit-packets.md`:
  - Deterministic **13-file packet** (`manifest.json` with RFC-6962 `packet_merkle_root`, `close.json`, `close.csv`, `proof.json`, `disclosure_proof.json`, `certificate.html`, `morning_brief.html`, `ledger/{journal.json,qbo_journal.csv,xero_journal.csv,close.beancount}`, `VERIFY_README.txt`, and zero-dependency standalone `verify.py`) so any CPA, underwriter, or auditor can run `python3 verify.py` completely offline with ZERO Omni-One installation.
  - Bit-for-bit reproducible `.zip` framing (`2025-01-01 00:00:00` normalized timestamps, sorted member order) plus pure in-memory ZIP-slip, symlink-escape, duplicate-entry, and decompression-cap hardening (`ADR-0005`).
  - Wired end-to-end via CLI (`omni-one audit-packet --demo --out ./audit_packet --zip ./audit_packet.zip`, `--verify`), REST API (`POST /api/v1/seller/audit-packet` returning JSON manifest or binary `application/zip`), Python SDK (`OmniOneClient.audit_packet()` / `.verify_audit_packet()`), MCP (`audit_packet` tool + `omni://shop/audit-manifest` resource), and 1-click download in `web/close/`.
- **Deterministic Multi-Currency FX Normalization** `src/omni_one/packs/fx_normalize.py`:
  - Supports **12 global e-commerce currencies** (`USD`, `EUR`, `GBP`, `CAD`, `AUD`, `JPY` [0 decimals], `CNY`, `CHF`, `MXN`, `SEK`, `NZD`, `SGD`) with exact `decimal.Decimal` (`ROUND_HALF_UP`) cross-rates and offline JSON/CSV rate overrides (`--rates-file`).
  - Handles both uniform reporting conversions (`--base EUR`) and mixed cross-border P&L components (`--components gmv=EUR,fees=EUR,shipping=GBP,cogs=CNY`), guaranteeing exact minor-unit P&L identity (`true_profit == gmv - fees - shipping - cogs`), explicit `[fx:FROM->TO@RATE]` citations, and a 5-point FX sensitivity matrix (`-5.0%` to `+5.0%`).
  - Wired via CLI (`omni-one fx`), REST API (`POST /api/v1/seller/fx`), Python SDK (`OmniOneClient.fx_normalize()`), and MCP (`fx_normalize` tool).
- **Modular `src/omni_one/mcp/` Architecture (MCP v2.3)**:
  - Decomposed monolithic 1,796-LOC `mcp_server.py` into 6 cohesive modules (`common.py`, `tools.py`, `resources.py`, `prompts.py`, `protocol.py`, `__init__.py`) behind a 100% backward-compatible `src/omni_one/mcp_server.py` facade.
  - Expanded surface to **28 tools** (adding `audit_packet` and `fx_normalize`), **8 resource URIs** (6 concrete resources — adding `omni://shop/audit-manifest` — plus 2 URI templates), and **4 grounded prompts**.
- **Algebraic Property Proofs, CI Docs Link Gate & Close PWA Exports**:
  - Added `tests/unit/test_property_invariants.py` running **760+ algebraic property proofs** covering RFC-6962 tamper sensitivity, RFC-8785 JCS idempotence, double-entry ledger balance, and profit-bridge antisymmetry.
  - Added `scripts/check_docs_links.py` & `make check-docs` verifying **113+ internal Markdown links** across README, ADRs, Wiki, and reference docs in CI.
  - Upgraded `web/close/` PWA with 1-click QuickBooks CSV, Xero CSV, Beancount, and Self-Verifying Audit Packet `.zip` downloads (with byte-exact pure-JS offline fallback).
  - Upgraded Flagship Showcase (`web/index.html`, `web/assets/docs-data.js`, `web/assets/showcase.js`) to v2.3 with **11 living documentation chapters** (`Doc 11 · Audit Packets & Multi-Currency FX`), **8 CLI Workbench tabs** (adding `07 · audit-packet` & `08 · fx`), and 28-tool MCP v2.3 catalog.

### Fixed
- **Zero-Warning Multilingual Rendering** `src/omni_one/core/vision.py`: isolated CJK/emoji glyphs cleanly during Matplotlib chart rendering, eliminating all `UserWarning`s across multilingual eval shops.

## [2.2.0] — Double-Entry Accounting Ledger, Cryptographic Close Diff, Reproducible Benchmarks & ADRs

### Added
- **Balanced Double-Entry General Ledger & CPA Exports** `src/omni_one/packs/accounting_ledger.py`:
  - Pure deterministic sidecar translating any sealed Daily Close (plus optional Tax Reserve Vault snapshot) into a penny-exact `decimal.Decimal` (`ROUND_HALF_UP`) double-entry journal where `total_debits_cents == total_credits_cents` holds mathematically on every input (`$380.47` debits = `$380.47` credits on the golden demo with tax reserve).
  - 9-account Chart of Accounts (`1010 Assets:MarketplaceClearing`, `1020 Assets:TaxReserveVault`, `1200 Assets:Inventory`, `2100 Liabilities:SalesTaxPayable`, `2200 Liabilities:EstimatedIncomeTax`, `4000 Income:GrossMerchandiseSales`, `5000 Expenses:CostOfGoodsSold`, `5100 Expenses:PlatformAndPaymentFees`, `5200 Expenses:OutboundShipping`), `[close:kpis]` / `[tax_reserve:...]` citations, and VCP `evidence_root` + `close_digest` anchoring.
  - Native CPA exporters: QuickBooks Online CSV (`journal_to_qbo_csv`), Xero Manual Journal CSV (`journal_to_xero_csv`), and Beancount plain-text accounting (`journal_to_beancount`).
- **Cryptographic Close Diff & Profit Variance Bridge** `src/omni_one/packs/close_diff.py`:
  - Pure deterministic `git diff` for financial closes comparing any two close bundles (`close_a` → `close_b`) without mutating either input.
  - Exact `Decimal` integer-cent Profit Variance Bridge decomposing `true_profit_delta_usd` (`+$84.66`, `-172 bps`, `$0.00` bridge residual on the built-in demo pair) into GMV, platform/payment fees, outbound shipping, and COGS impacts, alongside orders, AOV, and money-at-risk deltas.
  - Per-SKU profit & margin movers (`top_gainers`, `top_decliners`, `added_skus`, `removed_skus`), newly urgent / resolved reorder deltas, and VCP cryptographic chain audit (`CHAIN_INTACT`, `CHAIN_BROKEN`, `UNLINKED`).
- **CLI, REST API, Python SDK & MCP Server v2.2**:
  - CLI commands: `omni-one ledger [--demo] [--format qbo|xero|beancount|json|all] [--out PATH]` and `omni-one diff [--demo | CLOSE_A CLOSE_B] [--format text|markdown|json]`.
  - REST API routes: `POST /api/v1/seller/ledger` and `POST /api/v1/seller/diff` (with local + HTTP `OmniOneClient` SDK parity).
  - **MCP Server v2.2**: expanded to **26 tools** (adding `accounting_ledger` and `diff_closes`), **7 resources** (5 concrete `omni://` resources — adding `omni://shop/ledger` — plus 2 URI templates), and **4 grounded prompts**.
- **Reproducible Offline Benchmark Suite** `benchmarks/bench_suite.py` + `docs/BENCHMARKS.md` + `tests/unit/test_benchmarks_smoke.py`:
  - Zero-dependency monotonic wall-clock benchmark harness (`SELLER_LLM=mock`, `SELLER_MAX_LLM_USD=0.0`) with verified reference VM metrics: `16.05 ms` cold `import omni_one` (PEP 562 lazy exports), `9,096 rows/sec` omnichannel ingest, `205.0 ms` full `daily_close_with_vcp_ms`, `9.67 ms` 500-claim RFC-6962 Merkle tree, `923.1 roundtrips/sec` selective-disclosure verify, and `0.636 ms` zero-CDN `morning_brief.html` render.
- **4 Accepted Architecture Decision Records** `docs/adr/README.md`:
  - `ADR-0001`: Zero-LLM Arithmetic & `$0.0` Default Budget Gate
  - `ADR-0002`: Pure-Sidecar Isolation & Golden Contract Stability
  - `ADR-0003`: VCP v1: RFC-6962 Merkle Trees, RFC-8785 JCS & Pure-JS FIPS 180-4 Parity
  - `ADR-0004`: Lock-Free Atomic Snapshots & DuckDB Contention Isolation
- **PEP 561 Typing & Strict Static Quality**:
  - Added `src/omni_one/py.typed` (`[tool.setuptools.package-data]`) for typed downstream consumers.
  - Enabled `[tool.mypy] check_untyped_defs = true` in `pyproject.toml`: **0 mypy errors** across all 121 source files in `src/omni_one/` and **0 ruff errors** across `src/`, `tests/`, `scripts/`, and `benchmarks/`.
  - Upgraded `Makefile` with strict `lint`, `typecheck`, and `bench` targets.
- **Showcase v2.2 & Living Monograph**:
  - Expanded interactive living documentation in `web/index.html` / `web/assets/docs-data.js` from 8 → **10 chapters** (`Doc 09` Double-Entry Ledger & Close Diff, `Doc 10` Reproducible Benchmarks & ADRs), added `05 · ledger` and `06 · diff` CLI Command Theater sessions, and updated live MCP inventory to 26 Tools · 7 URIs · 4 Prompts.

## [2.1.0] — Pure-Sidecar Daily Adoption, MCP v2.1 & Visual Wiki

### Added
- **Pure-Sidecar Engines (zero mutation of golden KPIs or VCP digests)**:
  - **Tax & Cash Reserve Vault** `src/omni_one/packs/tax_cash_reserve.py`: deterministic sales tax escrow, quarterly income tax reserve, next IRS quarterly due date countdown, urgent restock reserve, dispute buffer, and Safe-to-Spend cash.
  - **Persistent Per-Shop Action Done-List** `src/omni_one/packs/action_checklist.py`: lock-free atomic JSON checklist tracking priority replies, urgent reorders, money leaks, and tax transfers across days with open vs retired dollar impact.
  - **Zero-CDN Morning Brief HTML Digest** `src/omni_one/packs/digest_html.py`: CSP-hardened, print-ready single-file HTML briefing with inline SVG Health Gauge, P&L-to-Safe-to-Spend Waterfall, SKU Quadrants, Tax Vault, copy-paste replies/PO, and VCP receipt.
  - **Zero-PII Selective-Disclosure Proof Certificates** `src/omni_one/packs/proof_card.py`: standalone offline-verifying HTML certificate cards with embedded pure-JS FIPS 180-4 SHA-256 fallback (works even on `file://` without Web Crypto).
  - **Debounced Folder Watcher** `src/omni_one/packs/watcher.py`: safe local folder change detector (`run_watch_once`, `watch_folder`) that ignores partial downloads/dotfiles/system roots and runs verified closes automatically.
  - **Safe MCP Config Installer** `src/omni_one/packs/mcp_install.py`: fail-closed, backup-protected atomic config installer/uninstaller for Claude Desktop, Claude Code, Cursor, and Windsurf (`--dry-run` and `print` supported).
  - **Lock-Free Latest Close Snapshots** `src/omni_one/infra/store.py`: `save_latest_close`, `load_latest_close`, `list_latest_shops`, `safe_shop_slug`.
- **MCP Server v2.1** `src/omni_one/mcp_server.py`:
  - Protocol version negotiation (`2024-11-05` default; `2025-03-26` echoed when requested).
  - **24 tools** (all with explicit rich `TOOL_SCHEMAS`): adds `prove_claim`, `tax_cash_reserve`, `morning_digest`, and `action_checklist`, plus `include_full_proof` on `seller_close`.
  - **MCP Resources** (`resources/list`, `resources/templates/list`, `resources/read`): 4 concrete `omni://` resources (`latest`, `checklist`, `tax-reserve`, `vcp/spec`) + 2 URI templates (`shop/{shop}/history`, `shop/{shop}/claim/{claim_id}`).
  - **MCP Prompts** (`prompts/list`, `prompts/get`): 4 prompts (`morning_close_briefing`, `draft_customer_replies`, `draft_supplier_po`, `audit_and_prove_claim`), each embedding the Zero-LLM-Arithmetic Grounding Rule.
- **CLI v2.1** `src/omni_one/cli.py`: `onboard`, `prove`, `digest`, `watch`, `checklist`, `done`, and `mcp [serve|install|uninstall|inspect]`.
- **REST API & Python SDK v2.1** `src/omni_one/api/ops.py` + `src/omni_one/client.py`: `POST /api/v1/seller/prove`, `GET`/`POST /api/v1/seller/digest.html`, `POST /api/v1/seller/tax-reserve`, `GET`/`POST /api/v1/seller/checklist` (preserving exact 20 Prometheus counters, 9 OpenAPI tags, and 12 closes), plus local + HTTP SDK parity (`prove_claim`, `tax_cash_reserve`, `morning_digest_html`, `checklist`).
- **Dual-Audience Visual Wiki & Offline Guide**: `docs/wiki/README.md` (7 illustrated guides + SVG diagrams), `web/guide/index.html`, and upgraded PWAs (`web/index.html`, `web/close/`, `web/accountant/`).

### Fixed
- `mcp_server.py`: preserved `po_draft` and full accounting payload in `tool_seller_close` so piping `seller_close` → `verify_close` passes `close_digest` verification; fixed `tempfile.mkdtemp` leak in `tool_auto`; isolated stdout→stderr during JSON-RPC dispatch in `serve_stdio()` and returned `-32700` Parse Error on invalid JSON.
- `api/ops.py` & `client.py`: fixed `tempfile.mkdtemp` leaks in `auto_close` / `auto()` via `TemporaryDirectory`.

## [2.0.0] — Verifiable Autonomous Close OS

### Added
- **Verifiable Close Protocol (VCP v1)** `src/omni_one/core/proof.py` + `docs/VERIFIABLE_CLOSE_PROTOCOL.md`: RFC-8785 JCS canonical JSON + RFC-6962 SHA-256 Merkle trees (`inputs_root`, `evidence_root`, `close_digest`, `chain_hash`), $O(\log N)$ selective-disclosure claim proofs (`prove_claim`/`verify_claim_disclosure`), full `verify_close_bundle(..., recompute=True)` audit, and bit-for-bit cross-language parity with pure-JS Web Crypto SHA-256 verification.
- **Unit Economics SKU P&L, Working-Capital Reorder Optimizer & Counterfactual Profit Simulator** `src/omni_one/packs/unit_economics.py`: universal supplier invoice COGS extraction (any SKU, `N x $P` and `N units @ $P`), per-SKU true contribution margin / GMROI / BCG quadrants (`STAR`, `STOCKOUT_EMERGENCY`, `MARGIN_BLEEDER`, `DEAD_STOCK`, `HEALTHY`), budget-constrained knapsack reorder optimizer (`optimize_reorders`), deterministic What-If simulator (`simulate_what_if`), ranked Profit Recovery Playbooks, 0–100 Operating Health Score, and `sku_pnl.csv` bundle export.
- **Unified 10-Channel Omnichannel Ingest & Automatic Payout Reconciliation** `src/omni_one/packs/omnichannel.py`: wires all 10 hardened channel connectors + WhatsApp/Email DM normalizers into `seller_os.py` & `seller_close.py`, prevents GMV double-counting when Stripe/PayPal/Square exports accompany marketplace orders, promotes processor-only shops cleanly, and surfaces unpaid orders + fee discrepancies as cited `money_leaks`.
- **Longitudinal Close Memory & Persistent Supplier Cost Catalog** `src/omni_one/packs/close_memory.py` + `src/omni_one/infra/store.py`: DuckDB + atomic JSON fallback tables (`close_history`, `supplier_cost_catalog`), unbroken longitudinal hash chain, cross-day COGS memory recall, `>=5%` supplier cost drift alerts, EWMA SKU velocity stats, Day-over-Day `what_changed` deltas, and `money_at_risk -> $0` clean-close streaks.
- **Full MCP JSON-RPC 2.0 (`2024-11-05`) Server** `src/omni_one/mcp_server.py`: standard `initialize`, `notifications/initialized`, `ping`, `tools/list` (20 tools with JSON Schema), `tools/call` + 100% backward-compatible legacy line protocol.
- **Zero-Retention Multipart Upload & v2 API/CLI/SDK**: `POST /api/v1/seller/close/upload` (ephemeral temp dir wiped before return), `POST /api/v1/seller/verify`, `POST /api/v1/seller/simulate`, `GET /api/v1/seller/history`, 20 Prometheus counters, CLI commands (`verify`, `simulate`, `history`, enhanced `close --budget --remember`), Python SDK methods (`verify_close`, `simulate_profit`, `close_history`).
- **Upgraded Zero-CDN PWAs**: `web/close/` adds real drag-and-drop multi-file upload, VCP Trust + Operating Health ribbon, and `SKU P&L`, `What-If`, and `VCP Proof` power tabs; `web/accountant/` adds a 100% offline Web Crypto SHA-256 VCP verifier (`verifyVcpOffline`).

### Fixed
- Deterministic sorted `rglob("*")` traversal in `src/omni_one/packs/_labs/micro_biz.py` (fixes Linux inode-order flake in `test_micro_close.py`).
- `GET /status` 500 (`HealthStatus.components.checks` was a list, model demands dicts): endpoint wraps checks as `{items, total, healthy}`; tolerant test hardened into strict 200 + dict-components regression test

### Fixed/CI
- CI `ci.yml`: new API probe job step (`/status` 200 + all 12 closes 200 + tools/tags/counters cross-checked against code), regen now fails on drift (`grep REGEN PASS`), CLI smoke covers `auto` + wave-2 closes, docker job probes `/status` + `/api/v1/auto/close`; `permissions: read` + `concurrency` cancel on both workflows; `seller-ci.yml` normalized to `python3`
- Makefile: new `make auto` (one-command router) + `make closes` (wave-2 smoke)

### Added (close-pack wave 2 + AUTO router)
- Returns Close `src/omni_one/packs/returns_close.py` + docs/RETURNS_CLOSE.md ($868.73 refunded, top leak wrong_item $359.02)
- Cash-Flow Close `src/omni_one/packs/cashflow_close.py` + docs/CASHFLOW_CLOSE.md ($4,948.69 net 7d, runway 50.3d)
- Reputation Close `src/omni_one/packs/reputation_close.py` + docs/REPUTATION_CLOSE.md (4.2★, reply queue, gripe themes)
- Forecast Close `src/omni_one/packs/forecast_close.py` + docs/FORECAST_CLOSE.md (safety stock, stockout dates, PO)
- Multi-Shop Rollup Close `src/omni_one/packs/rollup_close.py` + docs/ROLLUP_CLOSE.md (4 shops, $101,127 GMV, ranking)
- **AUTO router `src/omni_one/packs/auto_close.py` + docs/AUTO_CLOSE.md**: `omni-one auto --folder ./my_shop` sniffs files/pics/docs, runs the right closes with cited reasons, never hard-fails (demo fallback); no folder = demo showcase
- Wiring wave 2: CLI (6 commands), SDK (6 methods), API (6 endpoints), MCP (17 tools), Prometheus (17 counters)

### Added (close-pack wave: 5 new flagship closes, 1399 tests green)
- Pipeline Analyze Close `src/omni_one/packs/pipeline_close.py` + docs/PIPELINE_CLOSE.md (evidence + cost ledger + verdict, mock-LLM, $0)
- Vision Close `src/omni_one/packs/vision_close.py` + docs/VISION_CLOSE.md (photo→OCR + numbers + COGS + chart, offline)
- Micro-biz Close `src/omni_one/packs/micro_close.py` + docs/MICRO_CLOSE.md (taco-shop ritual: revenue, buys, win-backs, vendor SMS, locale)
- RevOps Close `src/omni_one/packs/revops_close.py` + docs/REVOPS_CLOSE.md (pipeline tiers, churn $ at risk, call sheet, top plays)
- Ops-loop Close `src/omni_one/packs/ops_close.py` + docs/OPS_CLOSE.md (foundry→ontology→workshop→AIP→audit, hash-verified)
- Wiring: CLI (`pipeline-close`, `vision-close`, `micro-close`, `revops-close`, `ops-close`), SDK (`pipeline_close`/`vision_close`/`micro_close`/`revops_close`/`ops_close`), API (`POST /api/v1/{pipeline,vision,micro,revenue,ops}/close`), MCP (11 tools), Prometheus (+5 counters)

### Added (scale push: ~100k LOC, 1350+ tests)
- Connectors universe `src/omni_one/connectors/` (10 channels + payouts reconcile, 58 fixtures, fee/refund/currency/date hardened)
- i18n `src/omni_one/i18n/` (EN/ES/ZH/FR/DE drafts + channel DM/review normalizers, 30 fixtures)
- Close PWA `web/close/` + Accountant PWA `web/accountant/` (offline, printable, 10 sample pairs) + `web/seller.html` Close banner
- SDKs: hand TS + Go (`sdks/ts`, `sdks/go`) + generated Python/TS/Go (`sdks/gen`, 18 routes, regen-checked, COMPATIBILITY matrix)
- Evals: `evals/` generator + runner + 6-shop corpus + 80-shop `corpus_big` + gate test; 9 notebooks
- Deploy: prod Dockerfile, K8s + dev/staging/prod overlays, Helm, Terraform, Grafana, backup/restore, cron, compose variants, devcontainer, Tiltfile, per-shop examples, load selftest (p95 469ms)
- Docs: handbook (routine/supplier/reply/accountant/incidents/thresholds/quick-ref) + full ES/ZH translations
- Tests: API contract matrix (3 files), multishop + persistence e2e, property/fuzz/contract, corpus gate, deploy validation — 1350+ green

### Added
- `omni-one` CLI (`demo`, `briefing`, `scenarios`, `serve`, `eval`, `doctor`, `export`) + `pip install -e .`
- Python SDK `omni_one.client.OmniOneClient` (briefing/scenarios/operations/vision/health, retry + file:line passthrough)
- MCP server `src/omni_one/mcp_server.py` (tools: seller_briefing, seller_scenarios, seller_operations, vision_analyze, pipeline_analyze) for Claude/Cursor
- Prometheus metrics: `GET /metrics` (briefings, scenarios, vision, pipeline counters) + `GET /api/v1/seller/export.csv`
- `Makefile` (install/demo/test/e2e/serve/docker/lint), `pre-commit`, full CI matrix, Dependabot, Docker ignore
- Community health: LICENSE (Apache-2.0), CONTRIBUTING, Code of Conduct, Security policy, PR/issue templates, CODEOWNERS, FUNDING
- `examples/` quickstart shops (demo + empty template), `docs/QUICKSTART.md`, `docs/API.md`, `docs/CLI.md`, `docs/DEPLOYMENT.md`, `docs/ROADMAP.md`
- Coverage + golden-KPI gates in CI

### Changed
- README rewritten for 60-second adoption: badges, quickstart, comparison, architecture, roadmap
- API OpenAPI tags extended (Seller OS, Vision, Verticals, Ops); versioned title

## [1.0.0] — 2026-04-16
- 4-layer pipeline + ontology suite + Seller OS 12 scenarios + vision OCR + audit chain
- 24 unit + 7 integration tests, E2E methodology loop, golden KPIs (GMV $274 / profit $169.09)
- Daily Close `locale` (en/es/zh/fr/de) end-to-end: pack → CLI `--locale` → SDK/API/MCP `locale` → Close PWA dropdown; numbers invariant, drafts localized
- Wave 3: Go generated client + gen contract suites (42 py / 86 ts / go httptest green),
  80-shop corpus_big + INDEX, notebooks 05–10, handbook 00/06–09 + ES/ZH mirrors,
  68 connector fixtures, 10 accountant sample pairs, k8s overlays, compose variants,
  devcontainer, Tiltfile, per-shop deploy examples, cron i18n + README
- Scale: ~100k LOC / 900+ files / 1350+ tests green (unit + integration + contracts)
