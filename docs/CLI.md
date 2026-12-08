# CLI Reference (Omni-One v4.1)

Run via `omni-one` (after `pip install -e .`) or `PYTHONPATH=src python3 -m omni_one.cli ...` (thin modular facade over `src/omni_one/cli_commands/`, `6.6 ms` cold import — part of Omni-One's Quad-Facade Modular Architecture documented in [`ARCHITECTURE.md`](../ARCHITECTURE.md) and [ADR-0008](./adr/0008-modular-cli-and-mcp-facades.md)–[ADR-0022](./adr/0022-asc842-lease-accounting-and-dcf-valuation.md)).
For visual walkthroughs and personas, see the [Omni-One Wiki](./wiki/README.md) (**ALL 7/7 handbooks**), [Performance Benchmarks](./BENCHMARKS.md) (**44 deterministic engine workloads**), and [Architecture Decision Records](./adr/README.md) (`ADR-0001`..`ADR-0022` — **22 Accepted ADRs**).

## Core Daily Adoption Commands (v4.1 — 42 CLI Tabs · 5,004+ Algebraic Proofs!)

| Command | What it does |
|---|---|
| `omni-one onboard --demo --non-interactive` | 60-second setup: writes `omni_workspace.json`, runs remembered first close + `morning_brief.html` + VCP `recompute=True` check + syncs checklist |
| `omni-one lease-accounting --demo [--file PATH] [--period 2026-12] [--report-month 1] [--shop "our shop"] [--markdown\|--json]` | **FASB ASC 842 / IFRS 16 Lease Accounting, ROU Balance-Sheet & Footnote Maturity Engine (`lease842-1.0`)** ([ADR-0022](./adr/0022-asc842-lease-accounting-and-dcf-valuation.md)): exact integer-cent `Decimal` PV lease liability & rational `Fraction` Hamilton straight-line operating lease cost enforcing **6-way exact `0c` conservation** (`liability_conservation_verified=True`, `rou_conservation_verified=True`, `straight_line_verified=True`, `maturity_tieout_verified=True`, `liability_split_verified=True`, `journal_balanced=True`) + 7-leaf RFC-6962 `lease842_merkle_root`; demo (`ASC842_COMPLIANT`, `3` leases: `2` Operating `LSE-WH-01` Dallas 36m w/ 2m free rent & `3%` escalations + `LSE-HQ-02` HQ 24m; `1` Finance `LSE-EQ-03` Packaging 36m): Initial ROU **`$677,584.19`**, Initial Liability **`$673,584.19`** (`ST $222,291.41 + LT $451,292.78 == $673,584.19`, `0c`), Undiscounted **`$740,289.60`** − Imputed Interest **`$66,705.41`** `==` **`$673,584.19`** (`0c`), Wtd Avg Term **`32.58 mo`** / IBR **`6.52%`**, Period-1 Expense **`$23,826.10`** vs Cash **`$11,700.00`** (free-rent accretion `+$2,081.58` M1 / `+$2,093.03` M2), Balanced 14-line CPA GL **`$709,449.81`** DR == CR (`0c`) |
| `omni-one valuation --demo [--file PATH] [--company "Omni-One Holdings Inc."] [--valuation-date 2026-12-31] [--wacc-override PCT] [--terminal-growth PCT] [--exit-multiple X] [--markdown\|--json]` | **5-Year CAPM/WACC Discounted Cash Flow (DCF) & Comparable Company Valuation Engine (`valuation-1.0`)** ([ADR-0022](./adr/0022-asc842-lease-accounting-and-dcf-valuation.md)): derives CAPM Cost of Equity (`Ke`) & after-tax WACC, projects exact integer-cent 5-year UFCF (`ufcf_conservation_verified=True`), computes dual-method Gordon Growth & Exit EBITDA Multiple EV (`dcf_conservation_verified=True`), reconciles exact EV-to-Equity bridge (`ev_bridge_verified=True`), proves strict `5×5` WACC × Growth monotonicity (`sensitivity_monotonicity_verified=True`), scores Rule-of-40, and triangulates a 5-method Valuation Football Field under a 13-leaf RFC-6962 `valuation_merkle_root`; demo (`TERMINAL_VALUE_HEAVY`): CAPM WACC **`12.48125%`** (`Ke 13.625%`, `Kd_at 6.00%`, `85/15`), PV 5-Yr UFCF **`$5,824,426.34`**, Gordon EV (`3.00%` g) **`$22,239,234.44`** (`$1.3229/sh`), Exit-Mult EV (`9.0x`) **`$26,915,641.18`** (`$1.5978/sh`), **Blended DCF EV `$24,577,437.81`** (TV `76.30%`), Net Cash `+$270,000.00` → **Blended Equity Value `$24,847,437.81`** (`$1.4604/sh` across `17,014,513` FD shares), Rule-of-40 **`50.00%`** (`RULE_OF_40_OUTPERFORMER`), Composite 60/40 Football Field `$16.58M – $19.68M – $23.50M` (plus live **`#valuation-studio`** in `web/index.html`) |
| `omni-one tax-provision --demo [--file PATH] [--tax-year 2026] [--federal-rate 21.0] [--state-rate 6.5] [--shop "our shop"] [--markdown\|--json]` | **ASC 740 Corporate Income Tax Provision, Schedule M-1, DTA/DTL, IRC §41 R&D Credit & IRC §6655 Safe-Harbor Engine (`taxprov-1.0`)** ([ADR-0021](./adr/0021-v40-tax-provision-and-board-pack-orchestrator.md)): exact integer-cent `Decimal` & rational `Fraction` Hamilton Largest-Remainder corporate tax close enforcing 5-way `0c` conservation (`m1_bridge_verified=True`, `provision_conservation_verified=True`, `etr_reconciliation_verified=True`, `quarterly_schedule_verified=True`, `journal_balanced=True`) + 15-leaf RFC-6962 `taxprov_merkle_root`; demo (`TY 2026`, `ESTIMATED_PAYMENT_DUE`, Combined Enacted Rate `26.135%`): Schedule M-1 Pre-Tax Book **`$850,000.00`** + Perm `+$15k` + Temp `-$25k` = **`$840,000.00`** Taxable (`$785,400.00` Fed Taxable after IRC §164 state deduction `$54,600.00`), Gross Current `$219,534.00` − IRC §41 ASC 14% R&D Credit **`$37,800.00`** = Net Current **`$181,734.00`**, DTA `$24,828.25` vs DTL `$31,362.00` → Net Deferred **`+$6,533.75`** → **Total Tax Provision `$188,267.75`** (`ETR 22.15%`, `-399 bps`, `0c` residual), NI After Tax `$661,732.25`, IRC §6655 Safe Harbor `$160,000.00` (**Q4 Cash Due `$40,000.00`**), Balanced 7-line CPA GL **`$213,096.00`** DR == CR (`0c` drift) |
| `omni-one board-pack --demo [--file PATH] [--company "Omni-One Holdings Inc."] [--quarter 2026-Q4] [--html-out ./omni-board-pack.html] [--no-html] [--markdown\|--json]` | **8-Engine Board Pack Orchestrator & RFC-6962 Merkle-of-Merkles Governance Packet (`boardpack-1.0`)** ([ADR-0021](./adr/0021-v40-tax-provision-and-board-pack-orchestrator.md)): executes all **8 canonical corporate-finance engines** live (`financial_statements`, `subscription_metrics`, `cash_runway`, `cap_table`, `debt_covenants`, `treasury_sweep`, `rev_rec`, `intercompany_consolidation`, `all_subengines_verified=True`), scores a transparent 100-point rubric (`governance_score_valid=True`), ranks cited Board Resolutions, seals a **depth-3 RFC-6962 Merkle-of-Merkles** master root (`merkle_chain_verified=True`, `O(log 8)` inclusion proofs), and emits a zero-CDN strict-CSP printable HTML board packet (`28,093` bytes, `strict_csp_html_verified=True`); demo (`2026-Q4`, `CRITICAL_GOVERNANCE_ALERT`): **Board Readiness `63 / 100` (Grade `D`)**, **9 Ranked Board Resolutions** (`3 CRITICAL`: DSCR `0.99x` breach, `$800k` FDIC exposure, Day-3 squeeze), Master Root `cb9b0106d58c...` (plus live **`#board-studio`** in `web/index.html`) |
| `omni-one treasury-sweep --demo [--file PATH] [--as-of 2026-12-07] [--state-tax 9.3] [--federal-tax 24.0] [--shop "our shop"] [--markdown\|--json]` | **Corporate Treasury FDIC Sweep & US T-Bill Yield Ladder Optimizer (`treasury-1.0`)** ([ADR-0020](./adr/0020-treasury-sweep-and-inventory-costing.md)): exact integer-cent `Decimal` & rational `Fraction` Hamilton Largest-Remainder multi-bank sweep enforcing statutory `$250k` per-charter FDIC caps (`fdic_compliance_verified=True`), T+0 operating liquidity floors (`liquidity_floor_verified=True`), 31 U.S.C. § 3124 US Treasury state-tax exemption & State-Tax-Equivalent Yield (TEY), 31 CFR Part 356 App B ACT/360 T-Bill pricing, exact transfer conservation (`transfer_conservation_verified=True`), balanced CPA asset-reclassification GL (`journal_balanced=True`), and RFC-6962 `treasury_merkle_root`; demo (`FDIC_RISK_CRITICAL`, `$1,450,000.00` across `CHK-01`/`SAV-01`/`CHK-02`): Pre-Sweep Uninsured **`$800,000.00` (`55.17%`)** → Post-Sweep **`$0.00` (`0.00%`)**, Blended APY **`0.37%` → `4.03%`** (`+366 bps`, CA TEY **`4.45%`**), Incremental Gross **`+$53,114.92/yr`** / After-Tax **`+$40,849.54/yr`** / **CA State Tax Saved `$5,421.90/yr`**, T+0 Liquid **`$450,000.00`** (`31.03%`), `5` transfers **`$1,250,000.00`** DR == CR (`0c` drift) (plus live **`#treasury-studio`** in `web/index.html`) |
| `omni-one inventory-costing --demo [--file PATH] [--method FIFO\|LIFO\|WEIGHTED_AVERAGE] [--period 2026-Q4] [--tax-rate 25.0] [--shop "our shop"] [--markdown\|--json]` | **ASC 330 Perpetual Inventory Costing (FIFO / LIFO / WAC) & LCNRV Auditor (`invcost-1.0`)** ([ADR-0020](./adr/0020-treasury-sweep-and-inventory-costing.md)): runs perpetual **FIFO**, **LIFO**, and **Moving Weighted-Average** simultaneously in exact integer cents & `Fraction` (`gafs_conservation_verified=True` & `unit_conservation_verified=True`, `0c` & `0`-unit drift), enforces exact **LIFO Reserve duality** (`FIFO_End - LIFO_End == LIFO_COGS - FIFO_COGS`, `lifo_reserve_verified=True`) + marginal-rate tax shield, executes **ASC 330-10-35 LCNRV** impairment (`lcnrv_conservation_verified=True`), emits balanced CPA GL (`journal_balanced=True`), and seals RFC-6962 `invcost_merkle_root`; demo (`WRITEDOWN_ACTION_REQUIRED`, `3` SKUs / `940` GAFS units → `540` sold → `400` end, GAFS **`$40,060.00`**): FIFO COGS **`$23,700.00`** / LCNRV Write-Down **`$1,200.00`** (`SKU-CERAMIC-MUG`) / Net End **`$15,160.00`**, LIFO COGS **`$25,595.00`** / Net End **`$13,665.00`**, WAC COGS **`$24,607.37`** / Net End **`$14,444.63`**, Exact LIFO Reserve **`+$1,895.00`** (Tax Shield **`+$473.75`**), Balanced CPA GL **`$24,900.00`** DR == CR (`0c` drift) |
| `omni-one debt-covenants --demo [--file PATH] [--sofr-shock 0] [--period 2026-Q4] [--shop "our shop"] [--markdown\|--json]` | **Debt Schedule, Bank Covenant Compliance & SOFR Rate-Shock Stress Engine (`debt-1.0`)** ([ADR-0019](./adr/0019-debt-covenants-and-asc606-rev-rec.md)): penny-exact `Decimal` amortization clearing every facility to `$0.00` (`amortization_conservation_verified=True`, `0c` drift), exact debt-service conservation (`debt_service_conservation_verified=True`), RBF hidden effective APR/EAR exposure, 5-covenant monitor (`DSCR`, `FCCR`, `LEVERAGE_RATIO`, `MIN_LIQUIDITY`, `CURRENT_RATIO`) + exact EBITDA cushion, `+0/+100/+200/+300 bps` SOFR rate-shock ladder, balanced monthly CPA journal (`journal_balanced=True`), and RFC-6962 `debt_merkle_root`; demo (`COVENANT_BREACH`, 4 facilities `TERM-01`/`REV-01`/`RBF-01`/`LEASE-01`): Total Debt **`$1,180,000.00`**, Wtd APR **`12.28%`** (`RBF-01` **`40.62%` APR / `49.10%` EAR**), NTM Debt Service **`$486,357.88`** (`$391,523.80` P + `$74,384.08` I + `$20,450.00` F), Revolver Availability **`$110,000.00`**, `DSCR 0.99x` (`BREACH`, EBITDA Cushion **`-$127,947.35`**), `FCCR 0.83x` (`BREACH`), `LEVERAGE 2.46x` (`PASS`), `MIN_LIQUIDITY $245,000.00` (`PASS`), `CURRENT_RATIO 1.45x` (`PASS`), Balanced Monthly GL **`$52,804.83`** DR == CR (plus live **`#debt-studio`** in `web/index.html`) |
| `omni-one rev-rec --demo [--file PATH] [--report-period 2026-12] [--shop "our shop"] [--markdown\|--json]` | **ASC 606 Revenue Recognition & Deferred Revenue Waterfall Engine (`revrec-1.0`)** ([ADR-0019](./adr/0019-debt-covenants-and-asc606-rev-rec.md)): ASC 606 Step 4 Hamilton Largest-Remainder SSP allocation (`ssp_conservation_verified=True`, `0c` drift), 4 exact `0c` recognition patterns (`POINT_IN_TIME`, `MILESTONE`, `RATABLE_MONTHLY`, proportional `GIFT_CARD_BREAKAGE`, `recognition_conservation_verified=True`), exact period rollforward (`Beg + Bill - CM - Rec == End`, `rollforward_conservation_verified=True`), exact Short-Term (`<=12m`) / Long-Term (`>12m`) split (`liability_split_verified=True`), balanced CPA GL (`journal_balanced=True`), and RFC-6962 `revrec_merkle_root`; demo (`AUDIT_READY`, `4` contracts across `2026-10 -> 2028-10` / `25` months, `2026-12`): Gross TCV `$112,500.00` − CM `$500.00` = **Net TCV `$112,000.00`** (`$4,000.00` / `10.00%` bundle SSP discount on `CTR-001`), Beg `$74,500.00` + Bill `$18,500.00` − CM `$500.00` − Rec `$12,100.00` = **Ending Deferred `$80,400.00`** (ST **`$60,400.00`** `75.12%` + LT **`$20,000.00`** `24.88%`, `0c` drift), Gift Card Breakage `$400.00` (`$600.00` cum., Book-to-Bill `1.49x`), Balanced CPA GL **`$31,100.00`** DR == CR |
| `omni-one cap-table --demo [--file PATH] [--pre-money 12000000] [--new-money 3000000] [--pool-pct 10.0] [--participating] [--markdown\|--json]` | **Startup Cap Table, Post-Money SAFE / Convertible Note Dilution & Rational Exit Waterfall Engine (`captable-1.0`)** ([ADR-0018](./adr/0018-cap-table-and-intercompany-consolidation.md)): exact `Fraction` coupled YC Post-Money SAFE + note accrued interest + analytical pre-closing option-pool top-up (`share_conservation_verified=True`), exact Hamilton `10,000` bps ownership (`ownership_conservation_verified=True`), iterative Nash convert-vs-preference `0c` exit waterfalls (`exit_conservation_verified=True`, canceling unallocated pool to `$0`), and RFC-6962 `cap_table_merkle_root`; demo (`CONTROL_ALERT`): `$12M` pre + `$3M` new = **`$15M` post @ `$0.8816/sh`**, `10,000,000` pre + `901,451` pool top-up + `2,334,423` SAFE (`SAFE-001` `1,271,016` `VALUATION_CAP` `7.47%`; `SAFE-002` `1,063,407` `DISCOUNT` `6.25%`) + `375,737` Note (`NOTE-001` `$265k` `DISCOUNT` `2.21%`) + `3,402,902` Series A (`20.00%`) = **`17,014,513` FD shares**, Founders `85.00%` → **`49.96%`** (`-35.04` pp), Pref Stack **`$4,515,000.00`** (`1.0x` non-participating), `$8M` `TAKE_PREFERENCE` (Founders `$3,219,836.96` `40.25%`) / `$20M` `CONVERT_TO_COMMON` (Founders `$11,101,633.37` `55.51%`, SAFE-001 `3.32x`) (plus live **`#captable-studio`** in `web/index.html`) |
| `omni-one intercompany --demo [--file PATH] [--group NAME] [--currency USD] [--period 2026-Q4] [--markdown\|--json]` | **Multi-Entity Intercompany Elimination & ASC 830 FX Consolidation Engine (`interco-1.0`)** ([ADR-0018](./adr/0018-cap-table-and-intercompany-consolidation.md)): exact integer-cent ASC 830 Current Rate FX translation (`avg` IS / `closing` BS / `historical` equity + exact CTA plug without masking locally unbalanced entities), balanced ASC 810 double-entry eliminations (`eliminations_balanced=True`, `DR == CR`) including unrealized inventory profit deferral on BOTH IS & BS (`DR 5000 / CR 1200`), transparent reciprocal mismatch isolation into `1190` Suspense, 5-way `0c` conservation, and RFC-6962 `consolidation_merkle_root`; demo (`RECONCILIATION_ACTION_NEEDED`, `3` entities `US-OPCO`/`UK-SUBCO` GBP `1.27/1.30/1.22`/`IP-HOLDCO`): Combined Rev `$566,800.00` → Consolidated **`$503,800.00`** (`-$63,000`), Combined NI `$133,560.00` → Consolidated **`$129,360.00`** (`-$4,200` UIP; GM `68.21%`, NM `25.68%`), Eliminations **`$129,550.00`** (`6` entries), CTA **`+$7,400.00`**, Assets **`$762,800.00` == L `$166,000.00` + E `$596,800.00`** (`0c` drift), `IC-03` **`$350.00`** mismatch → `1190` Suspense |
| `omni-one payroll --demo [--file PATH] [--period 2026-11] [--shop "our shop"] [--seed 42] [--markdown\|--json]` | **Employer Payroll Burden, Marginal Commissions & Labor Efficiency Ratio (`LER`) Engine (`payroll-1.0`)** ([ADR-0017](./adr/0017-payroll-burden-and-shipping-dim-auditor.md)): exact integer-cent YTD wage-cap FICA SS (`$168.6k`) & FUTA (`$7.0k`), marginal commission refund clawbacks, `LER`, and balanced CPA accrual journal; demo (`seed=42`, `2026-11`, `6` employees / `5.5` FTE): Base `$29,900.00` + Overtime `$1,152.00` + Net Commissions `$5,500.00` (`$440.00` saved via refund clawbacks) = Gross **`$36,552.00`** + Employer Burden **`$5,991.86`** (`16.39%` effective) = **Fully Loaded Total `$42,543.86`**, `Payroll % of Revenue 28.75%` (`LABOR_RATIO_ALERT`), **`LER = 9.33`**, Rev/FTE `$26,909.09`, balanced accrual journal Debits == Credits == **`$42,543.86`** (`payroll_conservation_verified=True`, `journal_balanced=True`, `0c` drift), verbatim `[payroll:row]` citations |
| `omni-one shipping-audit --demo [--file PATH] [--dim-divisor 139] [--shop "our shop"] [--seed 42] [--markdown\|--json]` | **Parcel Shipping Carrier DIM-Weight & GSR Invoice Auditor (`shipping-1.0`)** ([ADR-0017](./adr/0017-payroll-burden-and-shipping-dim-auditor.md)): exact integer-cent GSR late-delivery claims, duplicate billing, residential/DAS surcharge disputes, exact `ROUND_CEILING` DIM-weight air traps & non-overlapping rate-shop optimization; demo (`seed=42`, `16` shipments across `UPS`, `FedEx`, `USPS`, `DHL`): Total Billed **`$537.00`** → Claimable Carrier Refunds **`$149.60`** (`5` claim tickets: `2` GSR late `$102.70`, `1` duplicate `$18.75`, `2` surcharge disputes `$28.15`) + Recurring Optimization Savings **`$55.50`** (`3` DIM traps `$42.00` / `+33 lb` billed air + `2` rate-shop switches `$13.50`) = **Total Recoverable `$205.10` (`38.19%`)**, `shipping_conservation_verified=True` (`0c` drift, `recoverable <= billed`), verbatim `[ship:row]` citations |
| `omni-one budget-variance --demo [--file PATH] [--material-threshold 5.0] [--shop "our shop"] [--seed 42] [--markdown\|--json]` | **FP&A Operating Budget-vs-Actuals, Price/Volume Variance & Rolling Full-Year Reforecast (`budget-1.0`)** ([ADR-0016](./adr/0016-fpa-budget-variance-and-supplier-scorecard.md)): exact integer-cent BvA variance (`FAVORABLE`/`UNFAVORABLE`/`ON_BUDGET`), exact 2-factor SKU Price/Volume decomposition (`volume_variance + price_variance == total_variance`), rolling Full-Year Reforecast (`YTD Actual + Remaining Budget`), and ranked material drivers; demo (`seed=42`, FY2026 `2026-YTD-Q3`, 9 completed months): **YTD Revenue Budget `$1,200,000.00` vs Actual `$1,264,850.00`** (`+$64,850.00` `+5.40%` `FAVORABLE` = **Volume `+$123,000.00`** + **Price `-$58,150.00`**, `0c` drift), **YTD Net Income Budget `$116,280.00` vs Actual `$100,859.60`** (`-$15,420.40` / `-13.26%`, `BUDGET_OVERRUN_ALERT`, `6` material drivers led by Paid Marketing `-$44,460` & COGS `-$36,000`), **FY Budget NI `$170,392.00` → FY Reforecast NI `$154,971.60`** (`$100,859.60 + $54,112.00`), 3-way conservation verified (`variance_conservation_verified=True`, `pv_conservation_verified=True`, `reforecast_conservation_verified=True`), verbatim `[bva:row]` / `[pv:row]` citations |
| `omni-one suppliers --demo [--file PATH] [--creep-alert-bps 300] [--otif-floor 90.0] [--defect-ceiling 2.0] [--shop "our shop"] [--seed 42] [--markdown\|--json]` | **Supplier OTIF Scorecard & Unit Cost-Creep Auditor (`supplier-1.0`)** ([ADR-0016](./adr/0016-fpa-budget-variance-and-supplier-scorecard.md)): exact integer-cent PO receipt auditing & strictly conserved 100-point weighted vendor scorecard (`35` OTIF + `20` Fill Rate + `25` Quality + `20` Cost Discipline = `100` max); demo (`seed=42`, `14` POs across `4` suppliers, `SUPPLY_RISK_ALERT`): **Portfolio OTIF `78.57%`** (`11/14`), **Fill Rate `89.30%`**, **Defect Rate `1.70%`**, **Contract `$47,882.00` → Actual `$49,038.50` → Overcharge `$1,156.50` (`+242bps`) + Defect Loss `$988.90` = Total Recoverable `$2,145.40`**, grades `SUP-PACIFIC-TEXTILES` `100` (`A` `PREFERRED_PARTNER`), `SUP-NOVA-ROAST` `83` (`B` `AUDIT_QUALITY`), `SUP-APEX-CERAMICS` `82` (`B` `NEGOTIATE_REBATE`, `+856bps` creep), `SUP-VALLEY-PACK` `57` (`F` `DUAL_SOURCE_URGENT`, `0.0%` OTIF), `creep_conservation_verified=True` (`0c` drift) & `score_conservation_verified=True`, verbatim `[po:row]` citations |
| `omni-one ar-aging --demo [--file PATH] [--as-of 2026-11-15] [--credit-sales 48000] [--period-days 30] [--shop "our shop"] [--seed 42] [--markdown\|--json]` | **B2B Wholesale AR Aging & ASC 326 CECL Credit Shield (`ar_aging-1.0`)** ([ADR-0015](./adr/0015-b2b-ar-aging-and-promo-margin-auditor.md)): exact integer-cent 5-bucket AR aging (`CURRENT`..`DAYS_OVER_90`), monotonic ASC 326 CECL reserve matrix (`0.5% / 2.0% / 8.0% / 25.0% / 65.0%`), DSO (`32.4d`), `2/10 NET 30` implied APR (`36.73%`), hard credit-shield holds (`CREDIT_HOLD` / `OVER_LIMIT` / `PAST_DUE_STOP`), and prioritized collections queue; demo (`seed=42`, `2026-11-15`, `6` wholesale accounts / `10` open invoices): Total Open AR **`$51,800.00`** (`$29,350.00` current + `$22,450.00` past due `43.34%`), CECL Allowance **`$4,852.75`** (`9.37%`) → Net Realizable AR **`$46,947.25`**, `3` blocked accounts (`ACC-METRO` @ 108d, `ACC-HARBOR` @ 115%, `ACC-SUMMIT` @ 75d), `5` prioritized collections actions, `ar_conservation_verified=True` & `allowance_conservation_verified=True` (`0c` drift), verbatim `[ar:row]` citations |
| `omni-one promo-audit --demo [--file PATH] [--max-discount-cap 25.0] [--min-margin-floor 15.0] [--leak-threshold 5] [--period-days 7] [--shop "our shop"] [--seed 42] [--markdown\|--json]` | **Promo, Coupon & Discount-Stacking Margin Auditor (`promo-1.0`)** ([ADR-0015](./adr/0015-b2b-ar-aging-and-promo-margin-auditor.md)): exact integer-cent post-promo P&L & signed-exact rational `fractions.Fraction` Hamilton Largest-Remainder stacked-code apportionment; demo (`seed=42`, `7d`, `19` orders: `15` promo, `4` full-price, `3` stacked `BUNDLE20+WELCOME15` @ `35%`, `9` negative-margin): Gross **`$2,405.00`** → Discounts **`$600.75`** (`30.73%`) → Net Revenue **`$1,804.25`** → Net Profit **`+$302.74`** (`16.78%`), negative-margin bleed **`$113.75`** + excess above 25% cap **`$178.25`** → **Projected 30d Margin Saved `$763.93`** (`VIP40` leaked `$607.50/30d`, `BUNDLE20+WELCOME15` stacked `$156.43/30d`, `SAVE20` capped `$50.91/30d`), `discount_conservation_verified=True` & `profit_conservation_verified=True` (`0c` drift), verbatim `[orders:row]` citations |
| `omni-one statements --demo [--file PATH] [--html-out ./omni-financial-statements.html] [--shop "our shop"] [--seed 42] [--markdown\|--json]` | **GAAP 3-Statement Financial Package & SBA Lender Pack (`statements-1.0`)** ([ADR-0014](./adr/0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md)): exact integer-cent multi-step Income Statement, comparative Opening/Ending Balance Sheet & indirect ASC 230 Cash Flow Statement; demo (`2026-Q3`, as of `2026-09-30`) Net Revenue `$460,750.00`, Gross Profit `$294,880.00` (`64.00%`), EBITDA `$83,270.00` (`18.07%`), Net Income `$56,627.60` (`12.29%`), OCF `$59,860.00` (`FCF $41,360.00`, `105.71%` cash conv.), Ending Cash `$168,360.00`, Total Assets `$467,360.00 == Total Liabilities $202,732.40 + Total Equity $264,627.60` (`0c` imbalance), 4-way tie-out (`balance_sheet_balanced=True`, `retained_earnings_reconciled=True`, `cash_flow_reconciled=True`, `three_statement_tied_out=True`), Lender Ratios (`Current 3.81x`, `Quick 2.21x`, `D/E 0.77x`, `WC $265,027.60`, `ROE 21.40%`), plus printable zero-CDN strict-CSP HTML Lender Pack (also live in `/accountant/` `#statementsStudio`) |
| `omni-one rebalance --demo [--file PATH] [--service-level 0.95] [--target-cover 30] [--min-donor-cover 35] [--default-lane-cost 2.50] [--shop "our shop"] [--seed 42] [--markdown\|--json]` | **Multi-Warehouse Inventory Rebalancer & Safety-Stock Engine (`rebalance-1.0`)** ([ADR-0014](./adr/0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md)): exact `Decimal.sqrt()` safety stock & ROP (`95%` service level, `z=1.65`), donor floor protection (`35d`), and strict positive-ROI transfer gating (`avoided_stockout_profit > transfer_cost`); demo (`4` nodes `US-WEST-LA`/`US-EAST-NJ`/`US-CENTRAL-TX`/`FBA-ONT8` × `4` SKUs = `16` cells): eliminates `4 -> 0` critical stockouts (`DOC < 5d`) via `5` transfers moving `1,350` units for `$1,698.00` → `$34,300.00` avoided stockout profit → **Net ROI `$32,602.00` (`20.20x`)**, `unit_conservation_verified=True` (`0` drift), `financial_conservation_verified=True` (`0c` drift), verbatim `[inv:row]` citations |
| `omni-one payouts --demo [--file PATH] [--shop "our shop"] [--seed 42] [--markdown\|--json]` | **Multi-Processor Payout & Bank Settlement Reconciler (`payouts-1.0`)** ([ADR-0013](./adr/0013-payout-reconciliation-and-chargeback-shield.md)): exact integer-cent `Decimal` 2-pass tie-out across 7 processors (`shopify_payments`, `stripe`, `amazon_seller`, `paypal`, `square`, `etsy`, `tiktok_shop`); demo Gross `$22,770.00` → Expected `$19,595.56` → Bank `$16,551.91` → Variance `-$3,043.65` (`3/5` matched, `PAY-PPL-003` `-$47.50` short-paid, `PAY-SHP-004` `$3,180.40` in-transit, `DEP-UNK-901` `+$184.25` unmatched deposit, `PAY-AMZ-005` `$410.00` net rolling reserve, `reconciliation_conservation_verified: True` `0c` drift, balanced `$23,164.25` CPA clearing journal) |
| `omni-one chargebacks --demo [--file PATH] [--dispute-fee 15.0] [--salt omni-one-v32] [--shop "our shop"] [--markdown\|--json]` | **Visa VAMP / Mastercard ECP Chargeback & Return-Fraud Defense Shield (`chargeback-1.0`)** ([ADR-0013](./adr/0013-payout-reconciliation-and-chargeback-shield.md)): exact integer `bps` card-network thresholds (`65 bps` Visa watch, `90 bps` Visa breach, `100 bps` Mastercard breach, `180 bps` excessive), salted SHA-256 PII redaction (`pii_redacted: True`, `cust_<12hex>`), and exact combined-loss conservation (`loss_conservation_verified: True`, `0c` drift); demo `350` orders (`$36,110.00` gross), `9` returns (`$965.00`, `2.57%`) + `4` chargebacks (`114 bps` / `1.14%` → `BREACH` on both networks, `0` headroom), **`$1,584.00`** combined loss, **`$540.00`** open recovery across 3 disputes (`CB-3001`/`CB-3002`/`CB-3003`), `1` serial returner (`cust_8dcb96ac487d`), and `1` defect SKU (`SKU-CERAMIC-LAMP` `20.00%`) |
| `omni-one subscriptions --demo [--file PATH] [--gross-margin 65.0] [--period 2026-11] [--shop "our shop"] [--markdown\|--json]` | **Subscription & Recurring Revenue Engine (`MRR/ARR Waterfall & Dunning`)** ([ADR-0012](./adr/0012-recurring-revenue-and-economic-nexus.md)): exact integer-cent `Decimal` MRR/ARR waterfall (`Starting $858.00 + New $88.00 + Exp $120.00 + React $59.00 - Contr $30.00 - Churn $29.00 == Ending $1,066.00`, `Net +$208.00`, `ARR $12,792.00`, `mrr_conservation_verified: True`), `NRR 113.99%`, `GRR 93.12%`, `Quick Ratio 4.53x`, `ARPU $76.14`, `Implied LTV $719.35`, `Status: HYPERGROWTH`, plus prioritized dunning queue (`$237.00/mo` / `$2,844.00/yr` across 3 failed-payment accounts: `SUB-1013`, `SUB-1014`, `SUB-1015`) |
| `omni-one nexus --demo [--file PATH] [--registered NY,CA] [--approaching 80.0] [--shop "our shop"] [--markdown\|--json]` | **US 50-State (+ DC) Economic Sales-Tax Nexus Monitor (*Wayfair* Shield)** ([ADR-0012](./adr/0012-recurring-revenue-and-economic-nexus.md)): complete **51-jurisdiction** statutory registry (`50 states + DC`: 5 NOMAD, 1 NY `SALES_AND_TXNS` `$500k AND 100 txns`, 19 `SALES_OR_TXNS`, 26 `SALES_ONLY`) with exact cross-state sales conservation (`$945,400.00` across 9 active states / 2,126 orders, `sales_conservation_verified: True`), **2 TRIGGERED** (`FL` `$118,450.00` / `118.45%` est. `$8,016.84`; `GA` `236` orders / `118.00%` est. `$6,774.84`), **2 APPROACHING** (`WA` `86.42%`, `PA` `82.15%`), total est. exposure **`$14,791.68`** (plus live browser `#nexus-studio` in `web/index.html`) |
| `omni-one cfo --demo --verify [--html-out ./cfo_brief.html] [--opening-cash 850] [--income-tax 25] [--markdown\|--json]` | **Unified Autonomous CFO Decision Brief Orchestrator** ([ADR-0011](./adr/0011-quad-facade-sdk-and-cfo-orchestration.md)): composes **10 core deterministic engines** (`daily_close` + VCP proof, `tax_cash_reserve`, `accounting_ledger`, `cash_runway`, `margin_sentinel`, `fee_auditor`, `pricing_optimizer`, `dead_stock`, `cohort_ltv`, `landed_cost`) into ONE globally ranked Priority Action Plan (`$6,526.90/30d` across 10 actions on demo, `impact_conservation_verified: True`), 5-pillar CFO Health Score (`0–100` + executive grade), **RFC-6962 `cfo_brief_merkle_root`** + 8-check `verify_cfo_brief()`, and zero-CDN strict-CSP printable `cfo_brief.html` (also live in `/close/` Browser CFO Studio `#cfoStudio`) |
| `omni-one ad-roas --demo [--margin 55] [--target-profit 15] [--period-days 7] [--markdown\|--json]` | **Multi-Channel Ad-Spend POAS, Break-Even ROAS & Stop-Loss Engine**: contribution-margin Break-Even ROAS (`1.82x`) & Target ROAS (`2.50x`), Profit on Ad Spend (`POAS`, `1.193x` blended), 4-tier stop-loss verdicts (`SCALE`/`OPTIMIZE`/`CAP_BUDGET`/`PAUSE_IMMEDIATELY`) across 6 channels, and exact Hamilton zero-sum budget reallocation (`$970.00` shifted → `+$3,169.89/7d` / `+$13,585.24/30d` profit lift on demo, `budget_conservation_verified: True`) |
| `omni-one close --demo --out ./close_today` | **Daily Close bundle** (`close.json`, `close.csv`, `sku_pnl.csv`, `reorder.csv`, `replies.txt`, `po.txt`, `proof.json`, `morning_brief.html`); supports `--budget`, `--remember`, `--locale en\|es\|zh\|fr\|de` |
| `omni-one landed-cost --demo [--basis value\|weight\|units\|volume] [--freight USD] [--brokerage USD] [--insurance USD] [--target-margin 50] [--fee-rate 8.5] [--markdown\|--json]` | **Landed-Cost & Customs/Tariff Margin Shield** ([ADR-0010](./adr/0010-exact-apportionment-and-zero-penny-drift.md)): exact Hamilton Largest-Remainder integer-cent apportionment (`apportionment_verified: True`, `apportionment_residual_cents == 0`), 4 allocation bases (`value`/`weight`/`units`/`volume`), 8 HTS tariff categories, naive-vs-true landed margin illusion (`71.46% -> 57.33%` · `1,413 bps` illusion, `$1,375.00` factory → `$2,344.25` landed on demo), `+10%/+25%/+50%` tariff stress tests with margin-defending retail price targets & ready-to-import `CloseMemory` `cost_catalog_patch` |
| `omni-one dead-stock --demo [--folder PATH] [--carrying-pct 2.0] [--fee-rate 8.5] [--shipping 4.5] [--horizon-months 6] [--markdown\|--json]` | **Dead-Stock, Carrying-Cost & Liquidation Markdown Planner**: exact integer-cent inventory audit (`capital_conservation_verified: True`), 5 stock classifications (`FAST_MOVER`/`HEALTHY`/`OVERSTOCK`/`SLOW_MOVER`/`DEAD_STOCK`), Days of Supply, GMROI, monthly carrying bleed (`$7,204.00` trapped · `$5,660.00` dead+slow · `$144.08/mo` bleed on demo), and 5-tier cash-positive markdown ladder guarded by exact `ROUND_CEILING` `min_cash_positive_clearance_price_usd` (`$9,725.97` cash freed + `$699.60` carrying avoided) |
| `omni-one tax-season --demo [--tax-year 2026] [--form-1099k-gross USD] [--federal-rate 22] [--state-rate 5] [--vault-balance USD] [--csv PATH] [--markdown\|--json]` | **IRS Form 1099-K ↔ Schedule C Reconciliation & Quarterly 1040-ES Engine**: exact integer-cent Form 1099-K Box 1a (`$104,832.97`) → Schedule C Line 1–31 (`$42,886.00`) bridge (`reconciliation_verified: True`, `residual_cents == 0`), CP2000 audit (`MATCHED`/`OVERREPORTED_1099K_REVIEW`/`UNDERREPORTED_1099K`), Schedule SE + federal/state taxes (`$16,820.77` vs `$41,117.66` naive — saving `$24,296.89`), exact 4-quarter Form 1040-ES vouchers, Tax Reserve Vault gap (`$5,382.65`), VCP anchors & CPA-ready `schedule_c_to_csv()` |
| `omni-one pricing --demo [--folder PATH] [--target-margin 55] [--min-floor 25] [--elasticity -1.35] [--markdown\|--json]` | **Unit-Economics SKU Pricing & Shipping-Amortized Bundle Optimizer**: exact `Decimal` break-even & target-margin price floors, constant-elasticity Lerner profit-maximizing charm prices (`+$21.30/30d`, `+$259.15/yr` on golden demo across 4 SKUs), and shipping-amortized 2-pack (`-8%`) & 3-pack (`-12%`) bundle economics saving outbound labels + `$0.30` fixed transaction fees per shipment |
| `omni-one runway --demo [--opening-cash 850] [--horizon 30] [--payout-lag 3] [--terms NET0\|SPLIT_50_50\|NET15\|NET30] [--markdown\|--json]` | **Working-Capital Cash Runway & Supplier Terms Planner**: exact `Decimal` integer-cent 30/60/90-day cash trajectory (`conservation_verified: True` on every day), 8-channel payout lags (`1d`..`14d`), fixed bills & quarterly tax remittance, exact trough balance/date, `max_safe_owner_draw_today_usd`, and 4-term supplier lift (`NET0` `-$173.40` `SQUEEZE_RISK` → `SPLIT_50_50` `+$293.80` `+$467.20` lift → `NET15`/`NET30` `+$761.00` `COMFORTABLE` `+$934.40` lift on demo) |
| `omni-one cohorts --demo [--folder PATH] [--cac 18.0] [--cogs-fallback-pct 30.0] [--markdown\|--json]` | **Privacy-Safe Customer Cohort Retention & RFM/LTV Engine**: zero-PII SHA-256 pseudonymized (`cust_<12-hex>`, `pii_redacted: True`) monthly retention cohorts, exact repeat-purchase rate (`58.33%`), LTV:CAC (`4.48x`) & payback (`0.47` orders), 6 RFM segments (`CHAMPIONS`, `LOYAL`, `AT_RISK_WHALE`, `NEW_PROMISING`, `ONE_TIME_BUYER`, `HIBERNATING`), and win-back priority queue (`$787.00` est. recovery) preserving verbatim `[file:line]` citations |
| `omni-one fee-audit --demo --tickets [--folder PATH] [--markdown\|--json]` | **Marketplace & Payment Fee Schedule Auditor**: audits orders & settlements across 8 published schedules (`shopify`, `etsy`, `amazon`, `stripe`, `paypal`, `square`, `tiktok`, `ebay`) + custom overrides using exact `Decimal` cents; classifies surcharges (`etsy_offsite_ads_surcharge`, `cross_border_or_fx_surcharge`, `category_or_weight_tier_misclassification`), projects 30d/annual recovery (`$29.40/d · $882.00/30d · $10,731.00/yr` on demo), and generates copy-paste **Platform Fee Dispute Tickets** preserving verbatim `[file:line]` citations |
| `omni-one portfolio --demo --base USD --verify [--markdown\|--json]` | **Multi-Shop Cross-Border Portfolio Consolidator** ([ADR-0007](./adr/0007-portfolio-merkle-consolidation.md)): consolidates `N` shops across 12 currencies (`USD+EUR+GBP -> USD/EUR/JPY`) in exact minor units, applies profit-neutral symmetric intercompany eliminations (`net_profit_impact_minor == 0`), seals a canonical **Hierarchical RFC-6962 `portfolio_merkle_root`** + per-shop `O(log K)` inclusion proofs, ranks shops (`SCALE_WINNER`/`CORE_PERFORMER`/`MARGIN_WATCH`/`CAPITAL_PROTECT`), and emits a balanced consolidated Double-Entry GL |
| `omni-one sentinel --demo [--shop "our shop"] [--days 14] [--markdown\|--json]` | **Margin Sentinel Drift & Early-Warning Engine**: Median+MAD Modified Z-Score (`0.6745 * (x - median) / MAD`), Tukey IQR fences & OLS slopes across 6 dollar-quantified detectors + non-overlapping 30d `$` drag + VCP hash-chain audit ([ADR-0006](./adr/0006-robust-mad-iqr-margin-sentinel.md)) |
| `omni-one notify --demo --channel slack\|discord\|teams\|email [--out PATH]` | **Zero-Network Notification & Digest Formatters**: deterministic Slack Block Kit, Discord Embeds, MS Teams Adaptive Cards (v1.4), and inline-CSS HTML/Text Email Digests — zero network calls, XSS/mrkdwn escaped, verbatim `[file:line]` citations & VCP digest footer |
| `omni-one audit-packet --demo --out ./audit_packet --zip ./audit_packet.zip` | **Self-Verifying CPA & SBA-Lender Audit Packet**: deterministic 13-file directory + bit-for-bit reproducible `.zip` containing `manifest.json` (`packet_merkle_root`), VCP proofs, QuickBooks/Xero/Beancount ledgers, HTML certificate & brief, and zero-dependency standalone `verify.py` ([ADR-0005](./adr/0005-self-verifying-audit-packets.md)) |
| `omni-one fx --demo --base EUR [--components ...] [--rates-file FILE] [--markdown]` | **Multi-Currency FX Normalization**: converts uniform or mixed cross-border P&L across 12 currencies (`USD`..`SGD`, incl. 0-decimal `JPY`) with exact `Decimal` cross-rates, guaranteed minor-unit P&L identity, and 5-point sensitivity (`-5%`..`+5%`) |
| `omni-one ledger --demo --format qbo\|xero\|beancount [--out PATH]` | **Balanced Double-Entry General Ledger**: penny-exact `Decimal` Debits = Credits (`$380.47` on demo with tax reserve), 9-account COA, VCP `evidence_root` + `close_digest` anchor, exporting QuickBooks Online CSV (`qbo`), Xero CSV (`xero`), plain-text `beancount`, or `json`/`all` |
| `omni-one diff [--demo \| CLOSE_A CLOSE_B] [--format text\|markdown\|json]` | **Cryptographic Close Diff** (`git diff` for financial closes): exact `Decimal` Profit Variance Bridge (`+$84.66` / `-172 bps` on demo pair, `$0.00` residual), per-SKU profit/margin movers, newly urgent/resolved reorders, and VCP hash-chain audit (`CHAIN_INTACT` / `CHAIN_BROKEN` / `UNLINKED`) |
| `omni-one verify ./close_today [--folder PATH --recompute]` | Cryptographically verify VCP v1 SHA-256 Merkle proof, `[file:line]` citations & deterministic recomputation |
| `omni-one prove [CLOSE_DIR] [--demo] [--claim kpi:true_profit] [--out ./cert]` | Issue zero-PII selective-disclosure `<out>.json` + offline-verifying `<out>.html` cert, list claims (`--list-claims`), or verify (`--verify FILE`) |
| `omni-one digest --demo --out ./morning_brief.html` | Render zero-CDN, CSP-hardened Morning Brief HTML with inline SVG charts & Tax Reserve Vault (`--sales-tax`, `--income-tax`, `--cash-on-hand`) |
| `omni-one watch --folder /tmp/my_shop --out ./closes [--once]` | Watch a local shop folder and run verified Daily Close on debounced file changes |
| `omni-one checklist [list\|sync\|done\|undo\|clear] [--demo]` | Manage persistent per-shop Action Done-List across days |
| `omni-one done <item_id> [--shop "our shop"] [--note "..."]` | Mark a checklist item done in one command |
| `omni-one simulate --demo --price-lift 5 --cogs-cut 10 --budget 60` | Counterfactual What-If profit simulator & cash-constrained reorder optimizer |
| `omni-one history --shop "our shop"` | Longitudinal close journal, margin trend, zero-risk streak & supplier cost catalog |
| `omni-one completion bash\|zsh\|fish` | Dynamic zero-dependency shell completion script generator (`src/omni_one/packs/shell_completion.py`) |
| `omni-one version [--json]` | Print Omni-One version, protocol & sidecar schema metadata (human-readable or `--json`) |
| `omni-one doctor [--json]` | Check Python, Tesseract OCR, dependencies & pipeline smoke (human-readable or `--json`) |

## FASB ASC 842 / IFRS 16 Lease Accounting & Footnote Disclosures (`omni-one lease-accounting`)

Capitalize commercial warehouse, HQ studio, and equipment leases offline in exact integer-cent `Decimal` (`ROUND_HALF_UP`) and rational `Fraction` Hamilton Largest-Remainder arithmetic (`lease842-1.0`, `liability_conservation_verified=True`, `rou_conservation_verified=True`, `straight_line_verified=True`, `maturity_tieout_verified=True`, `liability_split_verified=True`, `journal_balanced=True`, `0c` drift), covering Operating vs. Finance lease classification, free-rent liability accretion, stepped annual rent escalations, ASC 842-20-50-6 5-year + `Thereafter` maturity footnotes, Short-Term / Long-Term balance-sheet splits, balanced 14-line CPA ASC 842 GL entries, and a 7-leaf RFC-6962 `lease842_merkle_root`:

```bash
# 1. Run built-in 3-lease ASC 842 / IFRS 16 demo (ASC842_COMPLIANT · 2 Operating + 1 Finance)
#    (Initial ROU Asset $677,584.19 | Initial Lease Liability $673,584.19 [ST $222,291.41 + LT $451,292.78 == $673,584.19])
#    (ASC 842-20-50-6 Tie-Out: Undiscounted $740,289.60 - Imputed Interest $66,705.41 == $673,584.19 | Wtd Term 32.58 mo | IBR 6.52%)
#    (Period-1 Expense $23,826.10 vs Cash $11,700.00 [LSE-WH-01 free-rent accretion +$2,081.58 M1 / +$2,093.03 M2])
#    (Balanced 14-line CPA GL $709,449.81 DR == CR · 0c drift | Merkle Root 024b1da38e8b...5f77707)
omni-one lease-accounting --demo

# 2. Inspect Period 3 post-abatement or emit CPA Footnote Markdown / JSON with RFC-6962 Merkle root
omni-one lease-accounting --demo --report-month 3 --markdown
omni-one lease-accounting --demo --json
```

See [ADR-0022: FASB ASC 842 / IFRS 16 Lease Accounting & 5-Year CAPM/WACC DCF + Comps Valuation Engine Architecture](./adr/0022-asc842-lease-accounting-and-dcf-valuation.md).

## 5-Year CAPM/WACC DCF & Comps Valuation Engine (`omni-one valuation`)

Build transparent institutional M&A and fundraising valuations offline in exact integer-cent `Decimal` arithmetic (`valuation-1.0`, `ufcf_conservation_verified=True`, `dcf_conservation_verified=True`, `ev_bridge_verified=True`, strict `5×5` `sensitivity_monotonicity_verified=True`, `0c` drift), covering CAPM Cost of Equity (`Ke`) & after-tax WACC, 5-year UFCF waterfalls, dual Gordon Growth & Exit EBITDA Multiple Terminal Values, EV-to-Equity & implied per-share bridges, Rule-of-40 diagnostics, a `5×5` WACC × Growth sensitivity matrix, a 5-method Valuation Football Field, and a 13-leaf RFC-6962 `valuation_merkle_root`:

```bash
# 1. Run built-in 5-Year CAPM/WACC DCF & Comps Football Field demo (TERMINAL_VALUE_HEAVY)
#    (CAPM WACC 12.48125% [Ke 13.625%, Kd_at 6.00%, 85/15] | PV Explicit 5-Yr UFCF $5,824,426.34)
#    (Gordon EV [3.00% g] $22,239,234.44 [$1.3229/sh] | Exit-Mult EV [9.0x] $26,915,641.18 [$1.5978/sh])
#    (Blended DCF EV $24,577,437.81 [TV 76.30%] + Net Cash +$270k -> Blended Equity $24,847,437.81 [$1.4604/sh · 17,014,513 FD])
#    (Rule-of-40 50.00% OUTPERFORMER | 60/40 Football Field $16.58M - $19.68M - $23.50M | Merkle Root 50241a2b7684...54b3f514)
omni-one valuation --demo

# 2. Stress-test strategic buyer WACC / exit multiple or emit Valuation Memo Markdown / JSON
omni-one valuation --demo --wacc-override 10.5 --exit-multiple 12.0 --markdown
omni-one valuation --demo --json
```

See [ADR-0022: FASB ASC 842 / IFRS 16 Lease Accounting & 5-Year CAPM/WACC DCF + Comps Valuation Engine Architecture](./adr/0022-asc842-lease-accounting-and-dcf-valuation.md) and the live browser studio `#valuation-studio` in [`web/index.html`](../web/index.html).

## ASC 740 Corporate Income Tax Provision & IRC §41 R&D Credit (`omni-one tax-provision`)

Close corporate income taxes offline in exact integer-cent `Decimal` (`ROUND_HALF_UP`) and rational `Fraction` Hamilton Largest-Remainder arithmetic (`taxprov-1.0`, `m1_bridge_verified=True`, `provision_conservation_verified=True`, `etr_reconciliation_verified=True`, `quarterly_schedule_verified=True`, `journal_balanced=True`, `0c` drift), covering Schedule M-1 book-to-tax bridges, IRC §164 state-tax deductibility (`26.135%` combined rate), ASC 740-10-50-12 ETR reconciliation, IRC §41 Alternative Simplified Credit (`14%` / `6%` startup) & `$500k` QSB payroll offset cap, IRC §6655 quarterly safe-harbor installments, balanced 7-line CPA GL, and a 15-leaf RFC-6962 `taxprov_merkle_root`:

```bash
# 1. Run built-in Tax Year 2026 ASC 740 corporate tax provision demo (ESTIMATED_PAYMENT_DUE)
#    (Schedule M-1: Pre-Tax Book $850,000 + Perm +$15k + Temp -$25k = $840,000 Taxable | Fed Taxable $785,400 after IRC §164)
#    (Current: Gross $219,534 - IRC §41 ASC 14% R&D Credit $37,800 = Net Current $181,734 | Deferred: DTA $24,828.25 - DTL $31,362 = +$6,533.75)
#    (Total Provision: $188,267.75 [ETR 22.15%, -399 bps vs 26.135% statutory, 0c residual] | Net Income After Tax $661,732.25)
#    (IRC §6655 Safe Harbor: $160,000 [4 x $40,000] | Paid YTD $120,000 | Q4 Cash Due $40,000 | Balanced CPA GL $213,096.00 DR == CR)
omni-one tax-provision --demo

# 2. Override federal/state statutory rates or emit CPA workpaper Markdown / JSON with RFC-6962 Merkle root
omni-one tax-provision --demo --state-rate 8.84 --markdown
omni-one tax-provision --demo --json
```

See [ADR-0021: ASC 740 Corporate Tax Provision & IRC §41 R&D Credit + 8-Engine Merkle-of-Merkles Board Pack Orchestrator Architecture](./adr/0021-v40-tax-provision-and-board-pack-orchestrator.md).

## 8-Engine Board Pack & Merkle-of-Merkles Governance Orchestrator (`omni-one board-pack`)

Compose all **8 canonical corporate-finance engines** live in a single offline `$0` pass (`boardpack-1.0` — GAAP 3-Statements, Recurring Revenue Subscriptions, Working-Capital Cash Runway, Cap Table, Debt Covenants, Corporate Treasury FDIC Sweep, ASC 606 Rev-Rec, and Multi-Entity ASC 830 Consolidation), score a transparent 100-point Board Readiness rubric (`governance_score_valid=True`), rank cited `board_resolutions`, seal all 8 child roots (`5` native + `3` derived) into a **depth-3 RFC-6962 Merkle-of-Merkles binary tree** (`merkle_chain_verified=True`, `O(log 8)` inclusion proofs), and render a zero-CDN strict-CSP printable HTML boardroom packet (`strict_csp_html_verified=True`):

```bash
# 1. Run built-in 2026-Q4 8-Engine Board Pack demo & write zero-CDN strict-CSP printable HTML packet (28,093 bytes)
#    (Board Readiness: 63 / 100 [Grade D · CRITICAL_GOVERNANCE_ALERT] | 8/8 Pillars Verified [15, 10, 4, 8, 4, 4, 10, 8])
#    (9 Ranked Board Resolutions: #1 DSCR 0.99x/FCCR 0.83x breach · #2 $800k FDIC uninsured · #3 Day-3 cash squeeze · #4 Founder 49.96%)
#    (Merkle-of-Merkles Master Root [8 leaves, depth 3]: cb9b0106d58c57649b55912dc191fbca6ec2ceb69522327e0f4688900ca704eb)
omni-one board-pack --demo --html-out ./omni-board-pack.html

# 2. Emit Markdown Board Memorandum or machine-readable JSON with all 8 O(log 8) inclusion proofs
omni-one board-pack --demo --markdown
omni-one board-pack --demo --json
```

See [ADR-0021: ASC 740 Corporate Tax Provision & IRC §41 R&D Credit + 8-Engine Merkle-of-Merkles Board Pack Orchestrator Architecture](./adr/0021-v40-tax-provision-and-board-pack-orchestrator.md) and the live browser studio `#board-studio` in [`web/index.html`](../web/index.html).

## Corporate Treasury FDIC Sweep & US T-Bill Yield Ladder (`omni-one treasury-sweep`)

Eliminate post-SVB uninsured depository bank exposure above the statutory `$250,000.00` per-charter FDIC limit while deploying excess cash across a `T+0` 100%-US-Treasury Government MMF sleeve and a `4W` / `13W` / `26W` US Treasury Bill ladder in exact integer-cent `Decimal` & rational `Fraction` Hamilton Largest-Remainder arithmetic (`treasury-1.0`, `sweep_conservation_verified=True`, `transfer_conservation_verified=True`, `fdic_compliance_verified=True`, `liquidity_floor_verified=True`, `journal_balanced=True`, `0c` drift), modeling **31 U.S.C. § 3124** state-tax-exempt Treasury TEY, **31 CFR Part 356 Appendix B** ACT/360 discount pricing, and an RFC-6962 `treasury_merkle_root`:

```bash
# 1. Run built-in 3-bank corporate treasury FDIC sweep & T-Bill ladder demo (2026-12-07, FDIC_RISK_CRITICAL)
#    (Total Cash $1,450,000.00: CHK-01 $920k @ 0.05% + SAV-01 $380k @ 1.25% + CHK-02 $150k @ 0.10%)
#    (Uninsured FDIC Exposure: $800,000.00 [55.17%] -> $0.00 [0.00%] | Post-Sweep T+0 Liquid $450,000.00 [31.03%])
#    (Allocations: Checking $200k + MMF-GOV $250k [4.45%/4.91% TEY] + TBILL-4W $328,621.91 + 13W $339,222.61 + 26W $332,155.48)
#    (Blended APY 0.37% -> 4.03% [+366 bps · CA TEY 4.45%] | +$53,114.92/yr gross / +$40,849.54/yr after-tax | CA State Tax Saved $5,421.90/yr)
#    (5 transfers totaling $1,250,000.00 == Balanced CPA GL $1,250,000.00 DR == CR · 0c drift)
omni-one treasury-sweep --demo

# 2. Override state/federal tax rates (e.g., 0% TX or 13.3% CA/NYC) or emit Markdown / JSON with Merkle root
omni-one treasury-sweep --demo --state-tax 13.3 --markdown
omni-one treasury-sweep --demo --json
```

See [ADR-0020: Corporate Treasury FDIC Sweep & US T-Bill Ladder Optimizer + ASC 330 Perpetual Inventory Costing Architecture](./adr/0020-treasury-sweep-and-inventory-costing.md) and the live browser studio `#treasury-studio` in [`web/index.html`](../web/index.html).

## ASC 330 Perpetual Inventory Costing & LCNRV Audit (`omni-one inventory-costing`)

Audit chronological SKU opening layers, purchase lots, and sales simultaneously across perpetual **FIFO**, **LIFO**, and **Moving Weighted-Average Cost (WAC)** in exact integer-cent `Decimal` & rational `Fraction` arithmetic (`invcost-1.0`), enforcing exact `0c` GAFS & unit conservation (`gafs_conservation_verified=True`, `unit_conservation_verified=True`), exact **LIFO Reserve duality** (`FIFO_End - LIFO_End == LIFO_COGS - FIFO_COGS`, `lifo_reserve_verified=True`) & tax-shield valuation, **ASC 330-10-35** Lower of Cost or Net Realizable Value (`lcnrv_conservation_verified=True`), a balanced CPA COGS & LCNRV allowance journal (`journal_balanced=True`, `0c` drift), and an RFC-6962 `invcost_merkle_root`:

```bash
# 1. Run built-in 3-SKU 2026-Q4 ASC 330 perpetual inventory costing & LCNRV demo (WRITEDOWN_ACTION_REQUIRED)
#    (3 SKUs: 940 GAFS units [320 open + 620 purch] -> 540 sold -> 400 end | GAFS $40,060.00 [$11,040 open + $29,020 purch])
#    (FIFO: COGS $23,700.00 | Gross End $16,360.00 | LCNRV Write-Down $1,200.00 [SKU-CERAMIC-MUG] | Net End $15,160.00)
#    (LIFO: COGS $25,595.00 | Gross End $14,465.00 | Write-Down $800.00 | Net End $13,665.00)
#    (WAC:  COGS $24,607.37 | Gross End $15,452.63 | Write-Down $1,008.00 | Net End $14,444.63)
#    (Exact LIFO Reserve Duality: +$1,895.00 [Tax Shield +$473.75 @ 25%] | Balanced CPA GL $24,900.00 DR == CR · 0c)
omni-one inventory-costing --demo

# 2. Switch active reporting method (FIFO | LIFO | WEIGHTED_AVERAGE) or emit Markdown / JSON with Merkle root
omni-one inventory-costing --demo --method LIFO --markdown
omni-one inventory-costing --demo --json
```

See [ADR-0020: Corporate Treasury FDIC Sweep & US T-Bill Ladder Optimizer + ASC 330 Perpetual Inventory Costing Architecture](./adr/0020-treasury-sweep-and-inventory-costing.md).

## Debt Schedule, Bank Covenant Compliance & SOFR Rate-Shock Stress (`omni-one debt-covenants`)

Model multi-facility corporate debt portfolios (`TERM_LOAN`, `REVOLVER`, `RBF`, `EQUIPMENT_LEASE`) in exact integer-cent `Decimal` (`ROUND_HALF_UP`) arithmetic (`debt-1.0`): penny-exact amortization clearing every amortizing facility to `$0.00` (`amortization_conservation_verified=True`, `0c` drift), true IRR-based RBF hidden effective APR/EAR exposure, 5-covenant bank credit-agreement monitoring (`DSCR`, `FCCR`, `LEVERAGE_RATIO`, `MIN_LIQUIDITY`, `CURRENT_RATIO`) with exact dollar EBITDA cushion, `+0 / +100 / +200 / +300 bps` floating-rate SOFR shock stress ladder, a balanced monthly CPA debt-service journal (`journal_balanced=True`, `0c` drift), and an RFC-6962 `debt_merkle_root`:

```bash
# 1. Run built-in 4-facility corporate debt & bank covenant demo (2026-Q4, COVENANT_BREACH)
#    (Total Debt $1,180,000.00: TERM-01 $600k @ 8.50%/36m + REV-01 $310k SOFR+325bps + RBF-01 $150k 1.13x/7m + LEASE-01 $120k 6%/24m)
#    (Wtd Avg APR 12.28% | RBF-01 True Effective APR 40.62% [49.10% EAR!] | Revolver Availability $110,000.00)
#    (NTM Debt Service $486,357.88 = $391,523.80 P + $74,384.08 I + $20,450.00 F | DSCR 0.99x BREACH [-$127,947.35 cushion] | FCCR 0.83x BREACH)
#    (SOFR Ladder: +0bps $74,384.08 -> +100bps +$3.1k -> +200bps +$6.2k -> +300bps +$9.3k | Monthly CPA GL $52,804.83 DR == CR · 0c)
omni-one debt-covenants --demo

# 2. Apply a +200 bps SOFR rate shock or emit Markdown / JSON with RFC-6962 Merkle root
omni-one debt-covenants --demo --sofr-shock 200 --markdown
omni-one debt-covenants --demo --json
```

See [ADR-0019: Debt Schedule, Covenant Compliance & SOFR Rate-Shock Stress + ASC 606 Revenue Recognition Architecture](./adr/0019-debt-covenants-and-asc606-rev-rec.md) and the live browser studio `#debt-studio` in [`web/index.html`](../web/index.html).

## ASC 606 Revenue Recognition & Deferred Revenue Waterfall (`omni-one rev-rec`)

Automate multi-element contract accounting under **FASB ASC 606** in exact integer-cent `Decimal` and rational `fractions.Fraction` arithmetic (`revrec-1.0`): Step 4 **Hamilton Largest-Remainder Standalone Selling Price (SSP)** allocation (`ssp_conservation_verified=True`, `0c` drift), 4 exact `0c` recognition patterns (`POINT_IN_TIME`, `MILESTONE`, `RATABLE_MONTHLY`, proportional `GIFT_CARD_BREAKAGE`, `recognition_conservation_verified=True`), exact period deferred-revenue rollforward conservation (`Beg + Bill - CM - Rec == End`, `rollforward_conservation_verified=True`), exact Short-Term (`<=12m`) vs. Long-Term (`>12m`) contract liability split (`liability_split_verified=True`), balanced CPA period journals (`journal_balanced=True`), and an RFC-6962 `revrec_merkle_root`:

```bash
# 1. Run built-in 4-contract ASC 606 deferred revenue waterfall demo (2026-10 -> 2028-10 [25 mo], 2026-12, AUDIT_READY)
#    (Gross TCV $112,500.00 - CM $500.00 = Net TCV $112,000.00 | CTR-001 Bundle SSP Discount $4,000.00 [10.00%])
#    (2026-12 Rollforward: Beg $74,500.00 + Bill $18,500.00 - CM $500.00 - Rec $12,100.00 = Ending Deferred $80,400.00 · 0c drift)
#    (Liability Split: Short-Term <=12m $60,400.00 [75.12%] + Long-Term >12m $20,000.00 [24.88%] == $80,400.00 · 0c drift)
#    (Gift Card Breakage CTR-004 8.0%: $400.00 in 2026-12 [$600.00 cum.] | Book-to-Bill 1.49x | CPA GL $31,100.00 DR == CR · 0c)
omni-one rev-rec --demo

# 2. Emit Markdown CPA workpaper or machine-readable JSON with Merkle root
omni-one rev-rec --demo --markdown
omni-one rev-rec --demo --json
```

See [ADR-0019: Debt Schedule, Covenant Compliance & SOFR Rate-Shock Stress + ASC 606 Revenue Recognition Architecture](./adr/0019-debt-covenants-and-asc606-rev-rec.md).

## Startup Cap Table, SAFE / Note Dilution & Exit Waterfall (`omni-one cap-table`)

Simulate a priced equity round with coupled YC Post-Money SAFEs, convertible-note simple accrued interest, analytical pre-closing option-pool shuffles, Hamilton Largest-Remainder `10,000` bps ownership conservation, iterative rational Nash convert-vs-preference `0c` exit waterfalls (canceling unallocated pool to `$0`), and an RFC-6962 `cap_table_merkle_root` (`captable-1.0`):

```bash
# 1. Run built-in Series A cap table & exit waterfall demo (CONTROL_ALERT)
#    (Pre $12M + New $3M = Post $15M @ $0.8816/sh | 10M pre + 901,451 pool + 2,334,423 SAFE + 375,737 Note + 3,402,902 Ser A = 17,014,513 FD)
#    (Founders: 85.00% -> 49.96% [-35.04 pp] | Pool: 10.00% | Pref Stack: $4,515,000.00 [1.0x non-participating])
#    ($8M Exit: TAKE_PREFERENCE [Founders $3,219,836.96 · 40.25%] | $20M Exit: CONVERT_TO_COMMON [Founders $11,101,633.37 · 55.51% · SAFE-001 3.32x])
omni-one cap-table --demo

# 2. Override valuation / raise / pool target / participating preferred or emit Markdown / JSON
omni-one cap-table --demo --pre-money 20000000 --new-money 5000000 --pool-pct 10.0 --markdown
omni-one cap-table --demo --json
```

See [ADR-0018: Startup Cap Table (SAFE / Option-Pool Shuffle / Exit Waterfall) & Multi-Entity ASC 830 Intercompany Consolidation Architecture](./adr/0018-cap-table-and-intercompany-consolidation.md) and the live browser studio `#captable-studio` in [`web/index.html`](../web/index.html).

## Multi-Entity Intercompany Elimination & ASC 830 FX Consolidation (`omni-one intercompany`)

Consolidate multi-entity parent and international subsidiary trial balances in exact integer-cent `Decimal` arithmetic (`interco-1.0`): ASC 830 Current Rate FX translation (`avg` IS, `closing` BS, `historical` equity + exact CTA plug without masking locally unbalanced source entities), balanced ASC 810 double-entry eliminations (`DR == CR`) including unrealized inventory profit deferral on BOTH IS & BS (`DR 5000 / CR 1200`), transparent reciprocal mismatch isolation into `1190 Reconciling Intercompany Suspense`, 5-way `0c` line-by-line conservation, and an RFC-6962 `consolidation_merkle_root`:

```bash
# 1. Run built-in 3-entity holding-company consolidation demo (US-OPCO USD · UK-SUBCO GBP 1.27/1.30/1.22 · IP-HOLDCO USD)
#    (Combined Rev $566,800.00 -> Consolidated $503,800.00 [-$63k] | Combined NI $133,560 -> Consolidated $129,360 [-$4.2k UIP; GM 68.21%, NM 25.68%])
#    (Eliminations: $129,550.00 [6 balanced entries] | Total CTA: +$7,400.00 | Assets $762,800.00 == L $166,000 + E $596,800 · 0c drift)
#    (IC-03 Mismatch: $350.00 [US-OPCO $12,350 AR vs UK-SUBCO $12,000 AP] -> isolated into 1190 Reconciling Interco Suspense)
omni-one intercompany --demo

# 2. Emit Markdown CPA workpaper or machine-readable JSON with Merkle root
omni-one intercompany --demo --markdown
omni-one intercompany --demo --json
```

See [ADR-0018: Startup Cap Table (SAFE / Option-Pool Shuffle / Exit Waterfall) & Multi-Entity ASC 830 Intercompany Consolidation Architecture](./adr/0018-cap-table-and-intercompany-consolidation.md).

## Employer Payroll Burden, Marginal Commissions & LER (`omni-one payroll`)

Audit fully loaded employer payroll cost in exact integer-cent `Decimal` arithmetic (`payroll-1.0`), capping employer **FICA Social Security (`$168,600`)** and **FUTA (`$7,000`)** against employee YTD wages, calculating tiered marginal commissions with refund clawbacks, splitting Direct vs. Indirect labor for **Labor Efficiency Ratio (`LER`)**, and emitting a strictly balanced 5-line CPA accrual journal (`payroll_conservation_verified=True`, `journal_balanced=True`, `0c` drift) preserving verbatim `[payroll:row]` citations:

```bash
# 1. Run built-in 6-employee (5.5 FTE) 2026-11 payroll burden & LER demo (seed=42, LABOR_RATIO_ALERT)
#    (Base $29,900.00 + OT $1,152.00 + Net Comm $5,500.00 [$440.00 clawback saved] = Gross $36,552.00)
#    (Employer Burden $5,991.86 [16.39% eff., FICA SS $168.6k & FUTA $7k caps] -> Loaded $42,543.86)
#    (Payroll % Rev 28.75% | LER 9.33 | Rev/FTE $26,909.09 | Balanced Accrual GL Debits == Credits == $42,543.86 · 0c)
omni-one payroll --demo

# 2. Emit Markdown or JSON report for CPA payroll accrual close
omni-one payroll --demo --markdown
omni-one payroll --demo --json
```

See [ADR-0017: Employer Payroll Burden (LER) & Parcel Shipping Carrier DIM-Weight / GSR Auditor Architecture](./adr/0017-payroll-burden-and-shipping-dim-auditor.md).

## Parcel Shipping Carrier DIM-Weight & GSR Auditor (`omni-one shipping-audit`)

Audit multi-carrier parcel invoices (`UPS`, `FedEx`, `USPS`, `DHL`) in exact integer-cent `Decimal` arithmetic (`shipping-1.0`) to file Guaranteed Service Refund (`GSR`) late-delivery claims, recover duplicate tracking charges and invalid residential/DAS surcharges, catch exact `ROUND_CEILING` DIM-weight air traps, and size non-overlapping rate-shop savings (`shipping_conservation_verified=True`, `0c` drift, `recoverable <= billed`) preserving verbatim `[ship:row]` citations:

```bash
# 1. Run built-in 16-shipment (UPS/FedEx/USPS/DHL) shipping carrier audit demo (seed=42, RECOVERY_ALERT)
#    (Total Billed $537.00 -> Claimable Refunds $149.60 [5 tickets: 2 GSR $102.70, 1 dup $18.75, 2 surcharges $28.15])
#    (+ Recurring Optimization Savings $55.50 [3 DIM traps $42.00 / +33 lb billed air + 2 rate-shop switches $13.50])
#    (= Total Recoverable $205.10 [38.19%] | shipping_conservation_verified=True · 0c drift · recoverable <= billed)
omni-one shipping-audit --demo

# 2. Customize DIM divisor or emit Markdown / JSON claim tickets
omni-one shipping-audit --demo --dim-divisor 139 --markdown
omni-one shipping-audit --demo --json
```

See [ADR-0017: Employer Payroll Burden (LER) & Parcel Shipping Carrier DIM-Weight / GSR Auditor Architecture](./adr/0017-payroll-burden-and-shipping-dim-auditor.md).

## FP&A Budget-vs-Actuals & Price/Volume Variance Engine (`omni-one budget-variance`)

Compare YTD actual operating P&L against your annual operating budget in exact integer-cent `Decimal` arithmetic (`budget-1.0`), decompose top-line revenue variance into exact 2-factor SKU Volume Variance (`(Q_a - Q_b) * P_b`) and Price Variance (`(P_a - P_b) * Q_a`), mechanically tie `YTD Actual + Remaining Budget == Full-Year Reforecast`, and rank material drivers with CFO actions preserving verbatim `[bva:row]` and `[pv:row]` citations:

```bash
# 1. Run built-in FY2026 (2026-YTD-Q3, 9 completed months) FP&A variance & reforecast demo (seed=42)
#    (YTD Rev: Budget $1,200,000.00 vs Actual $1,264,850.00 [+$64,850.00 / +5.40% FAVORABLE] = Vol +$123,000.00 + Price -$58,150.00)
#    (YTD NI:  Budget $116,280.00 vs Actual $100,859.60 [-$15,420.40 / -13.26% BUDGET_OVERRUN_ALERT] | 6 material drivers: Paid Mkt -$44,460, COGS -$36,000)
#    (FY Reforecast NI: $154,971.60 [$100,859.60 + $54,112.00] vs FY Budget $170,392.00 | 3-way 0c conservation VERIFIED)
omni-one budget-variance --demo

# 2. Customize materiality threshold, or emit Markdown / JSON reports
omni-one budget-variance --demo --material-threshold 5.0 --markdown
omni-one budget-variance --demo --json
```

See [ADR-0016: FP&A Operating Budget Variance & Supplier OTIF / Cost-Creep Scorecard Architecture](./adr/0016-fpa-budget-variance-and-supplier-scorecard.md).

## Supplier OTIF Scorecard & Cost-Creep Auditor (`omni-one suppliers`)

Audit multi-vendor purchase-order receipts in exact integer-cent `Decimal` arithmetic (`supplier-1.0`) for On-Time In-Full (`OTIF`), Fill Rate, Defect Loss, and silent unit cost-creep above contract prices, emitting a strictly conserved 100-point weighted scorecard (`35` OTIF + `20` Fill Rate + `25` Quality + `20` Cost Discipline = `100` max, `score_conservation_verified=True`, `creep_conservation_verified=True`, `0c` drift) and a prioritized rebate/RMA `action_queue` with verbatim `[po:row]` citations:

```bash
# 1. Run built-in 14-PO / 4-supplier procurement audit demo (seed=42, SUPPLY_RISK_ALERT)
#    (OTIF 78.57% [11/14] | Fill Rate 89.30% | Defect Rate 1.70% | Contract $47,882.00 -> Actual $49,038.50)
#    (Overcharge $1,156.50 [+242bps] + Defect Loss $988.90 = Total Recoverable $2,145.40 | 0c drift)
#    (Grades: SUP-PACIFIC-TEXTILES 100 A | SUP-NOVA-ROAST 83 B | SUP-APEX-CERAMICS 82 B [+856bps] | SUP-VALLEY-PACK 57 F [0.0% OTIF])
omni-one suppliers --demo

# 2. Customize cost-creep bps / OTIF floor / defect ceiling, or emit Markdown / JSON reports
omni-one suppliers --demo --creep-alert-bps 300 --otif-floor 90.0 --markdown
omni-one suppliers --demo --json
```

See [ADR-0016: FP&A Operating Budget Variance & Supplier OTIF / Cost-Creep Scorecard Architecture](./adr/0016-fpa-budget-variance-and-supplier-scorecard.md).

## B2B Wholesale AR Aging & ASC 326 CECL Credit Shield (`omni-one ar-aging`)

Audit B2B wholesale open receivables across all 5 GAAP aging buckets (`CURRENT`, `DAYS_1_30`, `DAYS_31_60`, `DAYS_61_90`, `DAYS_OVER_90`) in exact integer-cent `Decimal` arithmetic (`ar_aging-1.0`), calculate monotonic FASB **ASC 326 CECL** bad-debt allowances (`0.5% / 2.0% / 8.0% / 25.0% / 65.0%`), enforce hard credit-shield holds (`CREDIT_HOLD`, `OVER_LIMIT`, `PAST_DUE_STOP`), and emit a prioritized `collections_queue` preserving verbatim `[ar:row]` citations:

```bash
# 1. Run built-in 6-account / 10-invoice wholesale AR aging & CECL demo (seed=42, as of 2026-11-15)
#    (Open AR $51,800.00 = $29,350.00 current + $22,450.00 past due [43.34%] | CECL $4,852.75 [9.37%] -> Net AR $46,947.25)
#    (DSO 32.4d | 2/10 NET 30 APR 36.73% | 3 blocked accounts: ACC-METRO 108d, ACC-HARBOR 115%, ACC-SUMMIT 75d)
#    (5 prioritized collections actions | ar_conservation_verified=True · allowance_conservation_verified=True · 0c drift)
omni-one ar-aging --demo

# 2. Customize as-of date / credit sales window, or emit Markdown / JSON reports
omni-one ar-aging --demo --as-of 2026-11-15 --period-days 30 --markdown
omni-one ar-aging --demo --json
```

See [ADR-0015: B2B Wholesale AR Aging (ASC 326 CECL) & Promo / Discount-Stacking Margin Auditor Architecture](./adr/0015-b2b-ar-aging-and-promo-margin-auditor.md).

## Promo, Coupon & Discount-Stacking Margin Auditor (`omni-one promo-audit`)

Audit checkout promotions for leaked restricted VIP/staff coupons (`LEAKED_CODE_SPIKE`), multi-code checkout stacking abuse (`STACKING_ABUSE`), and post-discount negative net profit (`NEGATIVE_MARGIN_BLEED`) using exact integer-cent `Decimal` P&L math and signed-exact rational `fractions.Fraction` **Hamilton Largest-Remainder** stacked-code apportionment (`promo-1.0`, `discount_conservation_verified=True` & `profit_conservation_verified=True`, `0c` drift):

```bash
# 1. Run built-in 19-order (7d) promo & discount-stacking margin audit demo (seed=42)
#    (15 promo / 4 full-price / 3 stacked BUNDLE20+WELCOME15 @ 35% / 9 neg-margin | Cap <= 25%, Floor >= 15%)
#    (Gross $2,405.00 -> Discounts $600.75 [30.73%] -> Net Rev $1,804.25 -> Net Profit +$302.74 [16.78%])
#    (Bleed $113.75 + Excess > Cap $178.25 -> Proj. 30d Margin Saved $763.93: VIP40 $607.50, BUNDLE20+WELCOME15 $156.43, SAVE20 $50.91)
omni-one promo-audit --demo

# 2. Tune discount cap / margin floor / leak threshold, or emit Markdown / JSON reports
omni-one promo-audit --demo --max-discount-cap 25.0 --min-margin-floor 15.0 --markdown
omni-one promo-audit --demo --json
```

See [ADR-0015: B2B Wholesale AR Aging (ASC 326 CECL) & Promo / Discount-Stacking Margin Auditor Architecture](./adr/0015-b2b-ar-aging-and-promo-margin-auditor.md).

## GAAP 3-Statement Financial Package & SBA Lender Pack (`omni-one statements`)

Build an integrated multi-step Income Statement, comparative Opening/Ending Balance Sheet, and indirect ASC 230 Statement of Cash Flows in exact integer-cent `Decimal` arithmetic (`statements-1.0`) with non-negotiable 4-way GAAP tie-out asserted to `0c` (`balance_sheet_balanced=True`, `retained_earnings_reconciled=True`, `cash_flow_reconciled=True`, `three_statement_tied_out=True`), safe Lender Ratios (never `NaN`/`Infinity`), and a printable zero-CDN strict-CSP HTML Lender Pack (`omni-financial-statements.html`, also live in `/accountant/` `#statementsStudio`):

```bash
# 1. Run built-in 2026-Q3 GAAP 3-Statement Lender Pack demo (seed=42, as of 2026-09-30)
#    (Net Rev $460,750.00 | GP $294,880.00 [64.00%] | EBITDA $83,270.00 [18.07%] | NI $56,627.60 [12.29%])
#    (OCF $59,860.00 [FCF $41,360.00, 105.71% conv.] | Ending Cash $168,360.00)
#    (Total Assets $467,360.00 == Total Liabilities $202,732.40 + Total Equity $264,627.60 · 0c imbalance)
#    (Lender Ratios: Current 3.81x | Quick 2.21x | D/E 0.77x | WC $265,027.60 | ROE 21.40%)
omni-one statements --demo

# 2. Export printable zero-CDN strict-CSP HTML Lender Pack, Markdown, or JSON
omni-one statements --demo --html-out ./omni-financial-statements.html
omni-one statements --demo --markdown
omni-one statements --demo --json
```

See [ADR-0014: GAAP 3-Statement Financial Package Tie-Out & Multi-Warehouse Statistical Rebalancing Architecture](./adr/0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md).

## Multi-Warehouse Inventory Rebalancer & Safety-Stock Engine (`omni-one rebalance`)

Compute statistical safety stock via exact `Decimal.sqrt()` (`ROUND_CEILING`), protect donor warehouse cover floors (`35d`), and route strictly positive-ROI inter-warehouse transfers (`avoided_stockout_profit > transfer_cost`) with exact per-SKU unit conservation (`unit_conservation_verified=True`, `0` drift), exact financial conservation (`financial_conservation_verified=True`, `0c` drift), and verbatim `[inv:row]` citations:

```bash
# 1. Run built-in 4-node x 4-SKU multi-warehouse rebalancing demo (seed=42, 16 cells, 95% service level z=1.65)
#    (Nodes: US-WEST-LA, US-EAST-NJ, US-CENTRAL-TX, FBA-ONT8 | Critical Stockouts: 4 -> 0 post-plan)
#    (5 strictly profitable transfers · 1,350 units · Cost $1,698.00 -> Avoided Profit $34,300.00)
#    (Net ROI $32,602.00 [20.20x blended ROI] | Units=VERIFIED 0 drift | Financials=VERIFIED 0c drift)
omni-one rebalance --demo

# 2. Tune service level / target cover / donor floor, or emit Markdown / JSON plans
omni-one rebalance --demo --service-level 0.98 --target-cover 30 --min-donor-cover 35 --markdown
omni-one rebalance --demo --json
```

See [ADR-0014: GAAP 3-Statement Financial Package Tie-Out & Multi-Warehouse Statistical Rebalancing Architecture](./adr/0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md).

## Multi-Processor Payout & Bank Settlement Reconciler (`omni-one payouts`)

Reconcile payment processor settlement batches (`shopify_payments`, `stripe`, `amazon_seller`, `paypal`, `square`, `etsy`, `tiktok_shop`) against operating bank deposits in exact integer-cent `Decimal` arithmetic (`reconciliation_conservation_verified: True`, `0c` drift), emit a strictly balanced 8-account CPA clearing-account double-entry journal (`debits == credits`, `clearing_journal_balanced: True`, explicit `1090 Assets:PayoutDiscrepancySuspense`), and rank short-paid, unmatched, in-transit, and rolling-reserve exceptions with verbatim `[payout:row]` / `[bank:row]` citations:

```bash
# 1. Run built-in 5-batch / 5-deposit multi-processor reconciliation demo (seed=42)
#    (Gross $22,770.00 -> Expected $19,595.56 -> Bank $16,551.91 -> Variance -$3,043.65 | 3/5 matched)
#    (Short-Paid PAY-PPL-003 -$47.50 | In-Transit PAY-SHP-004 $3,180.40 | Unmatched DEP-UNK-901 +$184.25)
#    (Reserve Held PAY-AMZ-005 $410.00 net | Clearing Journal BALANCED $23,164.25 == $23,164.25 | 0c drift)
omni-one payouts --demo

# 2. Emit Markdown or JSON report for CPA month-end close or custom settlement files
omni-one payouts --demo --markdown
omni-one payouts --demo --json
```

See [ADR-0013: Multi-Processor Payout Reconciliation & Visa VAMP / Mastercard ECP Chargeback Shield Architecture](./adr/0013-payout-reconciliation-and-chargeback-shield.md).

## Visa VAMP / Mastercard ECP Chargeback & Return-Fraud Shield (`omni-one chargebacks`)

Monitor exact integer basis-point dispute ratios against **Visa VAMP** (`65 bps` early warning / `90 bps` breach) and **Mastercard ECP** (`100 bps` breach / `180 bps` excessive) with non-negative dispute headroom, conserve every cent of return + dispute principal + dispute fee loss (`loss_conservation_verified: True`, `0c` drift), rank open representment opportunities (`HIGH`/`MEDIUM`/`LOW` win tiers + Visa CE 3.0 / carrier POD checklists), flag high-defect SKUs, and isolate serial returners under strict salted SHA-256 PII redaction (`pii_redacted: True`, `cust_<12hex>` — zero raw emails, names, or card numbers):

```bash
# 1. Run built-in 350-order chargeback & return-fraud defense demo (seed=42, $36,110.00 gross)
#    (9 returns $965.00 [2.57%] + 4 CBs [114 bps / 1.14%] -> Visa VAMP BREACH & Mastercard ECP BREACH, 0 headroom)
#    (Combined Loss $1,584.00 = $965 returns + $559 principal + $60 fees | $540.00 open recovery across 3 CBs)
#    (PII REDACTED: 1 serial returner cust_8dcb96ac487d [80.00% / $461] | 1 defect SKU SKU-CERAMIC-LAMP [20.00% / $673])
omni-one chargebacks --demo

# 2. Customize dispute fee or salt, or emit Markdown / JSON defense reports
omni-one chargebacks --demo --dispute-fee 20.0 --markdown
omni-one chargebacks --demo --json
```

See [ADR-0013: Multi-Processor Payout Reconciliation & Visa VAMP / Mastercard ECP Chargeback Shield Architecture](./adr/0013-payout-reconciliation-and-chargeback-shield.md).

## Subscription & Recurring Revenue Engine (`omni-one subscriptions`)

Audit DTC subscribe-and-save, Recharge, Skio, or Stripe Billing ledgers in exact integer-cent `Decimal` arithmetic (`mrr_conservation_verified: True`, `0c` drift across monthly, quarterly, and annual billing intervals), compute mathematically bounded Net/Gross Revenue Retention (`0 <= GRR <= 100`, `GRR <= NRR`), Quick Ratio, ARPU, and Implied LTV, and prioritize involuntary failed-payment accounts in a cited **Dunning Recovery Queue**:

```bash
# 1. Run built-in 15-account, 3-plan DTC recurring-revenue demo (seed=42, 2026-11)
#    (Starting $858 + New $88 + Exp $120 + React $59 - Contr $30 - Churn $29 == Ending $1,066.00 | ARR $12,792.00)
#    (NRR 113.99% · GRR 93.12% · Quick Ratio 4.53x · ARPU $76.14 · Implied LTV $719.35 · Dunning $237.00/mo [3 accts])
omni-one subscriptions --demo

# 2. Audit a local JSON/CSV subscription export with custom gross margin % or Markdown / JSON output
omni-one subscriptions --file ./subscriptions_2026_11.csv --gross-margin 70 --period 2026-11 --markdown
omni-one subscriptions --demo --json
```

See [ADR-0012: Deterministic Recurring Revenue (MRR Waterfall / Dunning) & 51-Jurisdiction US Economic Nexus Architecture](./adr/0012-recurring-revenue-and-economic-nexus.md). Citations preserve `[subs:<line>]` verbatim.

## US 50-State (+ DC) Economic Sales-Tax Nexus Monitor (`omni-one nexus`)

Evaluate trailing-12-month multi-state US orders against a complete offline **51-jurisdiction** post-*Wayfair* statutory threshold registry (`50 states + DC`: 5 NOMAD `NO_STATE_SALES_TAX`, 1 NY `SALES_AND_TXNS` `$500k AND 100 txns`, 19 `SALES_OR_TXNS`, 26 `SALES_ONLY`) with exact cross-state integer-cent gross-sales conservation (`sales_conservation_verified: True`, `0c` residual), conservative back-tax exposure estimation, and a prioritized registration queue:

```bash
# 1. Run built-in trailing-12-month US multi-state order demo (seed=42, 9 active states, 2,126 orders)
#    (Gross $945,400.00 | 2 TRIGGERED: FL $118,450 [118.45%, $8,016.84], GA 236 txns [118.00%, $6,774.84])
#    (2 APPROACHING: WA 86.42%, PA 82.15% | Total Est. Exposure $14,791.68 | Status: ACTION_REQUIRED)
omni-one nexus --demo

# 2. Mark states where you already hold a permit or audit a local CSV/JSON order ledger
omni-one nexus --demo --registered FL,CA,NY --approaching 75 --markdown
omni-one nexus --file ./us_orders_ttm.csv --registered CA,TX --json
```

See [ADR-0012: Deterministic Recurring Revenue (MRR Waterfall / Dunning) & 51-Jurisdiction US Economic Nexus Architecture](./adr/0012-recurring-revenue-and-economic-nexus.md). Citations preserve `[nexus:<ST>]` and verbatim order source tags.

## Unified Autonomous CFO Decision Brief Orchestrator (`omni-one cfo`)

Compose **10 core deterministic engines** (`daily_close` + VCP proof, `tax_cash_reserve`, `accounting_ledger`, `cash_runway`, `margin_sentinel`, `fee_auditor`, `pricing_optimizer`, `dead_stock`, `cohort_ltv`, `landed_cost`) from a single canonical anchor close into ONE globally ranked Priority Action Plan (**`$6,526.90/30d`** across 10 actions on demo, `impact_conservation_verified: True`), a 5-pillar CFO Health Score (`0–100` + executive grade), an **RFC-6962 `cfo_brief_merkle_root`** with independent 8-check `verify_cfo_brief()`, and a zero-CDN strict-CSP printable `cfo_brief.html` (also wired live inside `/close/` Browser CFO Studio `#cfoStudio`):

```bash
# 1. Run 10-engine Autonomous CFO Decision Brief, verify RFC-6962 Merkle seal, and write strict-CSP HTML
#    (Grade D 48/100 · $6,526.90/30d across 10 actions [4 P0 today] · 8/8 checks VERIFIED · cfo_brief.html)
omni-one cfo --demo --verify --html-out ./cfo_brief.html

# 2. Customize opening cash / tax rate or export Markdown / JSON
omni-one cfo --demo --opening-cash 1500 --income-tax 25 --markdown
omni-one cfo --demo --verify --json
```

See [ADR-0011: Quad-Facade Python SDK Architecture & Autonomous CFO Brief Orchestration](./adr/0011-quad-facade-sdk-and-cfo-orchestration.md).

## Multi-Channel Ad-Spend POAS, Break-Even ROAS & Stop-Loss Engine (`omni-one ad-roas`)

Evaluate paid-acquisition profitability on true contribution margin (`55%` default) rather than vanity ROAS — computing Break-Even ROAS (**`1.82x`**), Target ROAS (**`2.50x`**), Profit on Ad Spend (`POAS`, `1.193x` blended), 4-tier stop-loss verdicts (`SCALE`, `OPTIMIZE`, `CAP_BUDGET`, `PAUSE_IMMEDIATELY`), and exact Hamilton zero-sum budget reallocation (**`$970.00`** shifted → **`+$3,169.89/7d`** / **`+$13,585.24/30d`** profit lift on demo, `budget_conservation_verified: True`, 0¢ drift):

```bash
# 1. Run built-in 6-channel paid-acquisition POAS & stop-loss demo
#    (Spend $2,400 -> Rev $5,206 · 2.17x ROAS · 1.193x POAS · B/E 1.82x · shifts $970 -> +$3,169.89/7d / +$13,585.24/30d)
omni-one ad-roas --demo

# 2. Override contribution margin / target profit margin or emit Markdown / JSON
omni-one ad-roas --demo --margin 60 --target-profit 15 --markdown
omni-one ad-roas --demo --json
```

Every campaign verdict and budget shift preserves verbatim `[ads_export.csv:line]` citations with `budget_conservation_verified: True`.

## Landed-Cost & Customs/Tariff Margin Shield (`omni-one landed-cost`)

Allocate shared inbound freight, marine insurance, customs brokerage, packaging, and 3PL receiving across SKUs using exact **Hamilton Largest-Remainder** integer-cent apportionment (`apportionment_verified: True`, `apportionment_residual_cents == 0`, zero penny drift across all 4 allocation bases: `value`, `weight`, `units`, `volume`), apply **8 HTS tariff categories** (`textiles` 12.0%, `ceramics` 8.5%, `leather_bags` 16.0%, `electronics` 3.5%, `prints_paper` 0.0%, `jewelry` 5.5%, `cosmetics` 4.0%, `general` 6.5%), expose naive-vs-true landed margin illusion, run `+10%/+25%/+50%` tariff stress tests with margin-defending retail price targets, and emit a ready-to-import `CloseMemory` `cost_catalog_patch`:

```bash
# 1. Run built-in 4-SKU / 280-unit import shipment demo (SHIP-DEMO-042)
#    (Factory $1,375.00 + Shared $830.00 + Duty $139.25 = Landed $2,344.25 | 0c residual | 71.46% -> 57.33% = 1,413 bps illusion)
omni-one landed-cost --demo

# 2. Switch apportionment basis (value|weight|units|volume) or stress freight / brokerage overrides
omni-one landed-cost --demo --basis weight --target-margin 50 --fee-rate 8.5 --markdown
omni-one landed-cost --demo --freight 680 --brokerage 195 --insurance 90 --json
```

See [ADR-0010: Exact Integer-Minor-Unit Arithmetic & Hamilton Largest-Remainder Apportionment](./adr/0010-exact-apportionment-and-zero-penny-drift.md). Citations preserve `[landed:<shipment_id>:<sku>]` verbatim.

## Dead-Stock, Carrying-Cost & Liquidation Markdown Planner (`omni-one dead-stock`)

Audit inventory aging in exact integer cents (`capital_conservation_verified: True`) across **5 stock classifications** (`FAST_MOVER`, `HEALTHY`, `OVERSTOCK`, `SLOW_MOVER`, `DEAD_STOCK`), compute Days of Supply (`DOS`), `GMROI`, and monthly carrying bleed, and build a **5-tier cash-positive liquidation markdown ladder** (`0%/15%/25%/40%/60%`) enforced by an exact `ROUND_CEILING` `min_cash_positive_clearance_price_usd` solvency floor:

```bash
# 1. Run built-in 6-SKU / 658-unit aging demo spanning all 5 buckets
#    ($7,204.00 trapped · $5,660.00 dead+slow · $144.08/mo bleed · $9,725.97 cash freed + $699.60 carrying avoided)
omni-one dead-stock --demo

# 2. Audit a local shop folder with custom carrying cost %, fee rate, shipping & horizon
omni-one dead-stock --demo --carrying-pct 2.5 --fee-rate 8.5 --shipping 4.5 --horizon-months 6 --markdown
omni-one dead-stock --folder /tmp/my_shop --json
```

Every SKU row preserves verbatim `[inventory.csv:line]` citations and strictly blocks below-solvency clearance tiers (`cash_positive: True`).

## IRS Form 1099-K ↔ Schedule C Reconciliation & Quarterly 1040-ES (`omni-one tax-season`)

Reconcile marketplace Form 1099-K Box 1a gross payment volume into exact IRS Schedule C (Form 1040) Lines 1–31 in `decimal.Decimal` integer cents (`reconciliation_verified: True`, `residual_cents == 0`), run automated CP2000 variance auditing (`MATCHED`, `OVERREPORTED_1099K_REVIEW`, `UNDERREPORTED_1099K`), calculate Schedule SE + federal/state income tax, emit penny-exact 4-quarter Form 1040-ES vouchers, measure your Tax Reserve Vault funding gap, anchor every close to VCP `close_digest`s, and export a CPA-ready Schedule C worksheet CSV (`schedule_c_to_csv()`):

```bash
# 1. Run built-in 12-close Tax Year 2026 reconciliation demo
#    (1099-K Box 1a $104,832.97 -> Schedule C Line 31 $42,886.00 | Est. Tax $16,820.77 | Saves $24,296.89 | 4x 1040-ES)
omni-one tax-season --demo

# 2. Export CPA-ready Schedule C CSV, Markdown report, or JSON with custom tax rates & reported 1099-K gross
omni-one tax-season --demo --csv ./schedule_c_2026.csv
omni-one tax-season --demo --form-1099k-gross 104832.97 --federal-rate 22 --state-rate 5 --markdown
omni-one tax-season --folder /tmp/my_shop --tax-year 2026 --json
```

Citations preserve `[tax:1099k:box_1a]`, `[tax:schedule_c:line_1..line_31]`, `[tax:1040es:q1..q4]`, `[tax:vault:coverage]`, and `[vcp:close:<digest12>]` verbatim.

## Unit-Economics SKU Pricing & Shipping-Amortized Bundle Optimizer (`omni-one pricing`)

Compute exact `Decimal` break-even (`break_even_price_usd`), minimum margin floor (`25%`), and target-margin (`55%`) prices for every SKU, solve constant-elasticity (`e = -1.35`) Lerner profit-maximizing charm prices (`.99`, `.95`, `.00`) within safe guardrails (`-15%..+20%`), and model shipping-amortized 2-pack (`-8%`) & 3-pack (`-12%`) bundle offers that save outbound shipping labels + `$0.30` fixed transaction fees per single-parcel order:

```bash
# 1. Run built-in golden demo close optimization
#    (4 SKUs: 3 RAISE_PRICE, 1 HOLD_OPTIMAL · daily profit $23.60 -> $24.31 · +$21.30/30d · +$259.15/yr)
omni-one pricing --demo

# 2. Tune target margin, elasticity, or bundle discounts with Markdown or JSON output
omni-one pricing --demo --target-margin 55 --min-floor 25 --elasticity -1.35 --markdown
omni-one pricing --folder /tmp/my_shop --json
```

Actions: `FIX_UNDERWATER`, `RAISE_PRICE`, `TRIM_FOR_VOLUME`, and `HOLD_OPTIMAL` — each anchored to verbatim `[file:line]` order evidence.

## Working-Capital Cash Runway & Supplier Terms Planner (`omni-one runway`)

Simulate day-by-day working-capital cash flow over 30/60/90-day horizons (`1..365d`) in exact `Decimal` integer cents (`conservation_verified: True` on every day), model **8-channel payout lags** (`paypal`/`square` 1d, `shopify`/`stripe` 2d, `etsy`/`ebay` 3d, `tiktok` 7d, `amazon` 14d), schedule fixed bills & quarterly tax remittance, compute `max_safe_owner_draw_today_usd`, and compare all 4 supplier payment terms (`NET0`, `SPLIT_50_50`, `NET15`, `NET30`):

```bash
# 1. Run built-in working-capital squeeze demo
#    (NET0 -$173.40 SQUEEZE_RISK -> SPLIT_50_50 +$293.80 [+$467.20 lift] -> NET15/NET30 +$761.00 COMFORTABLE [+$934.40 lift])
omni-one runway --demo

# 2. Simulate NET15 supplier terms or longer payout lags with Markdown / JSON output
omni-one runway --demo --terms NET15 --payout-lag 7 --horizon 60 --markdown
omni-one runway --folder /tmp/my_shop --opening-cash 2500 --safety-buffer 500 --json
```

Alert codes: `SQUEEZE_RISK`, `SAFETY_BUFFER_BREACH`, `PO_TIMING_CONFLICT`, and `PAYOUT_LAG_GAP` — each anchored to `[runway:day_N]` citations with exact dollar actions.

## Privacy-Safe Customer Cohort Retention & RFM/LTV Engine (`omni-one cohorts`)

Compute zero-PII monthly acquisition cohorts (`m0..m3`), repeat-purchase rate, gross-profit LTV:CAC & payback orders, deterministic 6-segment RFM partitioning (`CHAMPIONS`, `LOYAL`, `AT_RISK_WHALE`, `NEW_PROMISING`, `ONE_TIME_BUYER`, `HIBERNATING`), and a ranked win-back priority queue preserving verbatim `[file:line]` citations while pseudonymizing every raw customer identifier via SHA-256 (`cust_<12-hex>`, `pii_redacted: True`):

```bash
# 1. Run built-in 4-month multi-channel demo (75 orders · 36 customers · 58.33% repeat · 4.48x LTV:CAC · $787 win-back)
omni-one cohorts --demo

# 2. Analyze a real shop folder with custom CAC and Markdown/JSON export
omni-one cohorts --folder /tmp/my_shop --cac 22.50 --markdown
omni-one cohorts --folder /tmp/my_shop --cac 18.00 --json
```

## Marketplace & Payment Fee Schedule Auditor (`omni-one fee-audit`)

Audit marketplace order fees and payment-processor settlements against published schedules for **8 channels** (`shopify`, `etsy`, `amazon`, `stripe`, `paypal`, `square`, `tiktok`, `ebay`) or custom overrides using exact `Decimal` integer-cent math (`fee-audit-1.0`), classify root causes, project 30-day & annualized recovery, and emit copy-paste **Platform Fee Dispute Tickets** preserving verbatim `[file:line]` citations:

```bash
# 1. Run built-in demo with copy-paste platform dispute tickets
#    ($29.40/day · $882.00/30d · $10,731.00/yr · Etsy Offsite Ads + Stripe cross-border/FX)
omni-one fee-audit --demo --tickets

# 2. Audit a local shop folder with Markdown or JSON output
omni-one fee-audit --folder /tmp/my_shop --markdown
omni-one fee-audit --folder /tmp/my_shop --json
```

Root-cause classifications: `etsy_offsite_ads_surcharge`, `cross_border_or_fx_surcharge`, `category_or_weight_tier_misclassification`, and `unscheduled_fee_overcharge`.

## Multi-Shop Cross-Border Portfolio Consolidation (`omni-one portfolio`)

Consolidate `N` multi-currency shop closes (`USD + EUR + GBP -> USD/EUR/JPY`, supporting all 12 ISO currencies incl. zero-decimal `JPY`) with exact minor-unit FX math, symmetric intercompany eliminations (`net_profit_impact_minor == 0`), a canonical **Hierarchical RFC-6962 Portfolio Merkle Root** (`portfolio_merkle_root` + per-shop `O(log K)` inclusion proofs), shop capital-allocation rankings (`SCALE_WINNER` / `CORE_PERFORMER` / `MARGIN_WATCH` / `CAPITAL_PROTECT`), and a **Consolidated Balanced Double-Entry Ledger** (QBO/Xero/Beancount):

```bash
# 1. Consolidate the built-in 3-shop cross-border demo (USD + EUR + GBP -> USD) & verify Merkle root
omni-one portfolio --demo --base USD --verify

# 2. Report in EUR or zero-decimal JPY with Markdown or JSON output
omni-one portfolio --demo --base EUR --markdown
omni-one portfolio --demo --base JPY --json
```

See [ADR-0007: Hierarchical RFC-6962 Portfolio Merkle Consolidation](./adr/0007-portfolio-merkle-consolidation.md) for the exact minor-unit aggregation, intercompany elimination neutrality proof, and two-tier Merkle verification specification.

## Shell Completions, Quad-Facade Architecture & Machine-Readable Diagnostics (`completion`, `version --json`, `doctor --json`)

Omni-One v3.6 runs on the **Quad-Facade Modular Architecture** (mapped end-to-end in [`ARCHITECTURE.md`](../ARCHITECTURE.md)) across all 4 surfaces — MCP (`src/omni_one/mcp_server.py` → `src/omni_one/mcp/`), CLI (`src/omni_one/cli.py` → `src/omni_one/cli_commands/`, `6.6 ms` cold import — [ADR-0008](./adr/0008-modular-cli-and-mcp-facades.md)), REST API (`src/omni_one/api/ops.py` 65-LOC facade → `src/omni_one/api/routes/` — [ADR-0009](./adr/0009-triple-facade-api-modularization.md)), and Python SDK (`src/omni_one/client.py` 52-LOC facade → `src/omni_one/sdk/{transport,core_closes,finance_sidecars,ops_sidecars}.py`, 0 `# type: ignore`, `6.0 ms` cold import — [ADR-0011](./adr/0011-quad-facade-sdk-and-cfo-orchestration.md)) — paired with platform-wide exact integer-minor-unit & Hamilton apportionment arithmetic ([ADR-0010](./adr/0010-exact-apportionment-and-zero-penny-drift.md)), v3.1 recurring-revenue & 51-jurisdiction nexus sidecars ([ADR-0012](./adr/0012-recurring-revenue-and-economic-nexus.md)), v3.2 multi-processor payout reconciliation & Visa VAMP / Mastercard ECP chargeback shield ([ADR-0013](./adr/0013-payout-reconciliation-and-chargeback-shield.md)), v3.3 GAAP 3-statement exact-cent tie-out & multi-warehouse inventory rebalancing ([ADR-0014](./adr/0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md)), v3.4 B2B wholesale AR aging (ASC 326 CECL) & promo discount-stacking margin auditing ([ADR-0015](./adr/0015-b2b-ar-aging-and-promo-margin-auditor.md)), v3.5 FP&A operating budget-vs-actuals / Price-Volume variance & supplier OTIF / cost-creep scorecards ([ADR-0016](./adr/0016-fpa-budget-variance-and-supplier-scorecard.md)), and v3.6 employer payroll burden (YTD wage caps, LER & balanced accrual journal) & parcel shipping carrier DIM-weight / GSR auditing ([ADR-0017](./adr/0017-payroll-burden-and-shipping-dim-auditor.md)). Dynamic shell completions introspect the live Typer app graph seamlessly:

```bash
# Enable tab completion for bash, zsh, or fish
echo 'eval "$(omni-one completion bash)"' >> ~/.bashrc && source ~/.bashrc
echo 'eval "$(omni-one completion zsh)"' >> ~/.zshrc && source ~/.zshrc
mkdir -p ~/.config/fish/completions && omni-one completion fish > ~/.config/fish/completions/omni-one.fish

# Machine-readable version/schema metadata and local environment diagnostics
omni-one version --json
omni-one doctor --json
```

## Margin Sentinel Drift & Early-Warning Engine (`omni-one sentinel`)

Detect silent margin erosion, stealth fee hikes, shipping spikes, and supplier COGS creep across your VCP hash-chained close history using non-parametric **Median + MAD Modified Z-Score** (`0.6745 * (x - median) / MAD`), **Tukey IQR fences**, and **closed-form OLS trend slopes** — 100% deterministic, zero LLM arithmetic, immune to Black Friday / viral-day masking:

```bash
# 1. Run built-in 14-close longitudinal demo (6 detectors · $1,050.33/30d drag · VCP CHAIN INTACT)
omni-one sentinel --demo

# 2. Emit Markdown or JSON report for a real shop's CloseMemory history
omni-one sentinel --shop "Maya's Handmade" --markdown
omni-one sentinel --shop "Maya's Handmade" --json
```

Detectors: `margin_erosion`, `fee_rate_creep`, `shipping_ratio_spike`, `cogs_drift`, `gmv_velocity_drop`, and `risk_exposure_surge` with non-overlapping 30-day profit drag accounting. See [ADR-0006: Robust MAD / IQR / OLS Margin Sentinel](./adr/0006-robust-mad-iqr-margin-sentinel.md).

## Zero-Network Notification & Digest Payloads (`omni-one notify`)

Build deterministic, escaped, citation-preserving notification payloads for **Slack Block Kit**, **Discord Embeds**, **Microsoft Teams Adaptive Cards (v1.4)**, and **inline-CSS HTML/Text Email Digests** — strictly zero network I/O so you pipe them cleanly to `curl`, cron, `n8n`, or GitHub Actions:

```bash
# 1. Slack Block Kit payload (mrkdwn &<> escaped · VCP close_digest footer)
omni-one notify --demo --channel slack

# 2. Discord color-coded Embed, MS Teams Adaptive Card v1.4, or inline-CSS Email Digest
omni-one notify --demo --channel discord
omni-one notify --demo --channel teams
omni-one notify --demo --channel email --out ./morning_email.json

# 3. Optional delivery via curl using your own webhook secret (Omni-One itself makes zero network calls)
omni-one notify --demo --channel slack | curl -sf -X POST -H 'Content-Type: application/json' -d @- "$SLACK_WEBHOOK_URL"
```

## Self-Verifying Audit Packets (`omni-one audit-packet`)

Build a deterministic 13-file CPA/lender archive (`manifest.json` + 12 signed artifacts including `close.json`, `close.csv`, `proof.json`, `disclosure_proof.json`, `certificate.html`, `morning_brief.html`, `ledger/{journal.json,qbo_journal.csv,xero_journal.csv,close.beancount}`, `VERIFY_README.txt`, and zero-dependency `verify.py`) and verify it completely offline (or drop the unzipped folder into [`web/accountant/`](../web/accountant/index.html) over `file://`):

```bash
# 1. Build packet directory + bit-for-bit reproducible .zip archive (2025-01-01 timestamps)
omni-one audit-packet --demo --out ./audit_packet --zip ./audit_packet.zip

# 2. Verify a packet directory or .zip via Omni-One (in-memory ZIP-slip & symlink hardened)
omni-one audit-packet --verify ./audit_packet.zip

# 3. Standalone CPA / SBA-lender verification with ZERO Omni-One installation (Python 3.10+ stdlib only)
python3 ./audit_packet/verify.py
python3 ./audit_packet/verify.py --json
```

See [ADR-0005: Self-Verifying Audit Packets](./adr/0005-self-verifying-audit-packets.md) for the 5-layer cryptographic & double-entry verification specification.

## Multi-Currency FX Normalization (`omni-one fx`)

Normalize any close into one of **12 global currencies** (`USD`, `EUR`, `GBP`, `CAD`, `AUD`, `JPY` [0 decimals], `CNY`, `CHF`, `MXN`, `SEK`, `NZD`, `SGD`) with exact `Decimal` cross-rates, guaranteed minor-unit P&L identity (`true_profit == gmv - fees - shipping - cogs`), and a 5-point sensitivity matrix (`-5%`, `-2%`, `0%`, `+2%`, `+5%`):

```bash
# 1. Uniform reporting currency conversion (USD -> EUR)
omni-one fx --demo --base EUR

# 2. Mixed cross-border components (EUR sales/fees, GBP shipping, CNY supplier COGS -> EUR)
omni-one fx --demo --base EUR --components gmv=EUR,fees=EUR,shipping=GBP,cogs=CNY

# 3. Offline JSON or CSV rate overrides + Markdown report (incl. zero-decimal JPY)
omni-one fx --demo --base JPY --rates-file ./fx_rates.json --markdown
```

## MCP Server & IDE Wiring (`omni-one mcp ...` — MCP v4.1 · 62 MCP Tools · 41 URIs!)

| Command | What it does |
|---|---|
| `omni-one mcp inspect` | In-process JSON-RPC 2.0 check (`initialize`, `ping`, **62 tools** incl. `lease_accounting`, `valuation`, `tax_provision`, `board_pack`, `treasury_sweep`, `inventory_costing`, `debt_covenants`, `rev_rec`, `cap_table`, `intercompany`, `payroll`, `shipping_audit`, `budget_variance`, `suppliers`, `ar_aging`, `promo_audit`, `statements`, `rebalance`, `payouts`, `chargebacks`, `subscriptions`, `nexus`, `cfo_brief`, `ad_roas`, `landed_cost`, `dead_stock`, `tax_season`, `pricing_optimizer`, `cash_runway`, `cohort_ltv`, `fee_audit`, `portfolio_consolidate`, `margin_sentinel`, `notify_payload`, `audit_packet`, `fx_normalize`, `accounting_ledger` & `diff_closes`, **41 resource URIs** — 39 concrete incl. `omni://shop/lease-accounting`, `omni://shop/valuation`, `omni://shop/tax-provision`, `omni://shop/board-pack`, `omni://shop/treasury-sweep`, `omni://shop/inventory-costing`, `omni://shop/debt-covenants`, `omni://shop/rev-rec`, `omni://shop/cap-table`, `omni://shop/intercompany`, `omni://shop/payroll`, `omni://shop/shipping-audit`, `omni://shop/budget-variance`, `omni://shop/suppliers`, `omni://shop/ar-aging`, `omni://shop/promo-audit`, `omni://shop/statements`, `omni://shop/rebalance`, `omni://shop/payouts`, `omni://shop/chargebacks`, `omni://shop/subscriptions`, `omni://shop/nexus`, `omni://shop/cfo-brief`, `omni://shop/ad-roas`, `omni://shop/landed-cost`, `omni://shop/dead-stock`, `omni://shop/tax-season`, `omni://shop/pricing`, `omni://shop/runway`, `omni://shop/cohorts`, `omni://shop/fee-audit`, `omni://portfolio/consolidated`, `omni://shop/sentinel`, `omni://shop/audit-manifest` & `omni://shop/ledger` + 2 templates — and **4 grounded prompts**) |
| `omni-one mcp install --client claude\|claude-code\|cursor\|windsurf\|print [--dry-run]` | Safely install Omni-One's stdio MCP server with automatic backup (or print JSON snippet) |
| `omni-one mcp uninstall --client ... [--dry-run]` | Safely remove Omni-One's entry without touching unrelated MCP servers |
| `omni-one mcp serve` | Run the modular stdio MCP JSON-RPC 2.0 v4.1 server (`src/omni_one/mcp/`, `2024-11-05` + `2025-03-26`, `SERVER_INFO["version"] == "4.1.0"`) |

## Additional Closes, Benchmarks, Diagnostics & Server

| Command | What it does |
|---|---|
| `omni-one auto --folder ./my_shop --out ./auto_today` | Sniff folder and run all matching closes with cited reasons |
| `omni-one doctor [--json]` | Check Python, Tesseract OCR, dependencies, and pipeline smoke |
| `omni-one version [--json]` | Print Omni-One version, MCP protocol, and sidecar schema versions |
| `omni-one completion bash\|zsh\|fish` | Generate zero-dependency dynamic shell completions |
| `omni-one demo` / `omni-one briefing --demo --json b.json` | Seller OS briefing (golden KPIs: GMV $274.00 / True Profit $169.09) |
| `omni-one scenarios --demo` | Run 12 seller scenarios ranked into Workshop decisions |
| `omni-one operations` | Full methodology loop: briefing → ontology → workshop → AIP → governance audit |
| `omni-one export --demo --out briefing.csv` | Export briefing KPIs + actions to CSV |
| `omni-one pipeline-close` \| `vision-close` \| `micro-close` \| `revops-close` \| `ops-close` \| `returns-close` \| `cashflow-close` \| `reputation-close` \| `forecast-close` \| `rollup-close` | Specialized vertical & operational close bundles |
| `omni-one serve --port 5003` | Run FastAPI server (`/api/docs`) + zero-CDN web PWAs (`/`, Browser CFO Studio at `/close/#cfoStudio`, GAAP 3-Statement Lender Pack Studio at `/accountant/#statementsStudio`, Showcase Edition 4.1 with **9 Live Studios** `#runway-studio`/`#poas-studio`/`#nexus-studio`/`#vcp-studio`/`#captable-studio`/`#debt-studio`/`#treasury-studio`/`#board-studio`/`#valuation-studio` & **42 CLI Tabs** at `/showcase/`) |
| `omni-one evaluate --n 500` | Run deterministic 500-record eval harness |
| `PYTHONPATH=src python3 benchmarks/bench_suite.py [--quick]` | Run reproducible **44-engine** offline wall-clock benchmark suite (See [`docs/BENCHMARKS.md`](./BENCHMARKS.md)) |
| `python3 scripts/check_docs_links.py` | Validate internal Markdown links across README, ADRs, Wiki & reference docs |

`make verify|demo|close|auto|test|test-all|e2e|serve|docker|lint|typecheck|check-docs|bench|doctor` wraps the core workflows (`make verify` runs the complete offline OSS gate: strict `ruff` + `mypy --check-untyped-defs` + PEP 561 `py.typed` + **5,004+ algebraic property proofs** + TS SDK v4.1.0 checks (`432/432` across `49` endpoints) + docs link check + zero `DeprecationWarning`s).
