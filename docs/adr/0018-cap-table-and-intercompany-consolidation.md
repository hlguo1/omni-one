# ADR-0018: Startup Cap Table (SAFE / Option-Pool Shuffle / Exit Waterfall) & Multi-Entity ASC 830 Intercompany Consolidation Architecture

- **Status:** Accepted (Omni-One v3.7)
- **Date:** 2026-12-07
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0001](./0001-zero-llm-arithmetic.md), [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md), [ADR-0005](./0005-self-verifying-audit-packets.md), [ADR-0007](./0007-portfolio-merkle-consolidation.md), [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md), [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md), [ADR-0014](./0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md), [ADR-0017](./0017-payroll-burden-and-shipping-dim-auditor.md)

---

## Status

**Accepted (Omni-One v3.7)** — Establishes two pure deterministic corporate-finance and multi-entity GAAP consolidation sidecar engines — **Startup Cap Table, Post-Money SAFE / Convertible Note Dilution & Rational Exit Waterfall Engine (`captable-1.0`)** and **Multi-Entity Intercompany Elimination & ASC 830 FX Consolidation Engine (`interco-1.0`)** — engineered with exact integer share / integer-cent `Decimal` and rational `fractions.Fraction` arithmetic (`0c` conservation drift), Hamilton Largest-Remainder `10000` bps ownership conservation, self-consistent iterative Nash convert-vs-preference exit waterfalls, ASC 830 multi-rate FX translation (`avg` / `closing` / `historical` + exact CTA plug), balanced ASC 810 double-entry eliminations including unrealized inventory profit deferral on both Income Statement and Balance Sheet, transparent reciprocal mismatch suspense isolation, RFC-6962 SHA-256 Merkle roots, zero LLM arithmetic, zero external runtime dependencies, and full parity across all eight v3.7 ecosystem delivery surfaces:

1. **MCP v3.7 Surface (`54 tools · 33 URIs · 4 prompts`):** `src/omni_one/mcp_server.py` -> `src/omni_one/mcp/` (`tools.py`, `resources.py`, `prompts.py`).
2. **CLI Surface (`cap-table`, `intercompany`):** `src/omni_one/cli.py` -> `src/omni_one/cli_commands/sidecars.py`.
3. **REST API Surface:** `src/omni_one/api/ops.py` -> `src/omni_one/api/routes/seller_sidecars.py` (`POST /api/v1/seller/cap-table`, `POST /api/v1/seller/intercompany`).
4. **Python SDK Surface:** `src/omni_one/client.py` -> `src/omni_one/sdk/` (bit-for-bit local + HTTP parity).
5. **TypeScript SDK (`@omni-one/sdk-ts` v3.7.0):** `sdks/ts/package.json`, `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` (`41` endpoints, `simulateCapTable()`, `consolidateIntercompany()`, 14 strongly typed interfaces, zero runtime dependencies, `308` offline smoke checks).
6. **36-Engine Benchmark Suite:** `benchmarks/bench_suite.py` & `docs/BENCHMARKS.md` (deterministic latency, throughput, and exact conservation invariants across all 36 Seller OS engines).
7. **Algebraic Property Proofs:** `tests/unit/test_property_invariants*.py` (seedable stdlib-only algebraic conservation proofs covering coupled SAFE/note conversion & option-pool shuffle share conservation, Hamilton `10000` bps ownership conservation, rational `0c` exit waterfalls, ASC 830 multi-rate FX CTA conservation, and 5-way line-by-line `0c` intercompany consolidation).
8. **Showcase Edition 3.7 — 5th Live Zero-CDN Browser Studio (`#captable-studio` + `#vcp-studio` + `#nexus-studio` + `#runway-studio` + `#poas-studio`):** `web/index.html` (offline-capable zero-CDN interactive Showcase featuring our 5th live zero-CDN browser studio — the **Live Cap Table, SAFE & Exit Waterfall Studio (`#captable-studio`)** — right alongside `#vcp-studio`, `#nexus-studio`, `#runway-studio`, and `#poas-studio`).

---

## Context

By v3.6, Omni-One's Quad-Facade Seller OS ([ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md) through [ADR-0017](./0017-payroll-burden-and-shipping-dim-auditor.md)) covered day-to-day profitability, single-entity 3-statement GAAP packages ([ADR-0014](./0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md)), multi-shop P&L portfolio roll-ups ([ADR-0007](./0007-portfolio-merkle-consolidation.md)), payroll burden, and parcel logistics. Yet as high-growth commerce brands raise venture equity and expand into multi-subsidiary international holding groups (`US OpCo` + `UK SubCo` + `IP HoldCo`), CFOs and founders confront two of the highest-stakes financial modeling failure modes in corporate finance:

1. **Founder Equity Dilution Traps, Coupled Post-Money SAFE Conversions, Option-Pool Shuffles & Float-Drifting Exit Waterfalls:**
   - Founders negotiating a priced Series A after raising multiple YC Post-Money SAFEs and a bridge convertible note consistently underestimate dilution by `8–15` percentage points because ad-hoc spreadsheets fail on four coupled mechanics:
     1. *Circular coupling of YC Post-Money SAFEs and the pre-closing option-pool shuffle:* In a YC Post-Money SAFE, conversion price depends on total company capitalization *including* all converting SAFEs (`K_i / (S_0 + S_conv)`), while the priced round share price depends on *both* the converting instruments and the pre-closing option-pool top-up (`P_series = V_pre / (S_0 + T + S_conv)`), and `T` itself must deliver an exact post-closing unallocated pool percentage `target_option_pool_pct` of post-closing fully diluted shares. Naive spreadsheets either break circularity with arbitrary approximations, dilute new investors instead of pre-money holders, or leak fractional shares.
     2. *Ownership percentages that fail to sum to `100.00%`:* Independently rounding per-holder percentages to two decimal places routinely produces `99.97%` or `100.04%` on term-sheet exhibits — immediately flagging diligence errors for institutional counsel.
     3. *Broken convert-vs-preference liquidation waterfalls & phantom unallocated-pool payouts:* At intermediate exit valuations (`$8M–$25M`), whether one preferred class elects `TAKE_PREFERENCE` or `CONVERT_TO_COMMON` changes the remaining common denominator and can flip a sibling preferred class's rational optimum. Naive single-pass spreadsheets miss this coupled Nash equilibrium, accidentally allocate exit dollars to canceled unallocated options, or drift by pennies (`sum(payouts) != exit_valuation`).
     4. *Opaque, un-auditable spreadsheet snapshots:* Investors and founders routinely pass conflicting Excel tabs (`SeriesA_v7_FINAL2.xlsx`) with no cryptographic commitment binding the round terms, conversions, post-round cap table, and exit waterfall together.

2. **Multi-Entity ASC 830 FX Translation & ASC 810 Intercompany Consolidation Audit Pain:**
   - While Omni-One's v2.5 `portfolio_consolidator.py` ([ADR-0007](./0007-portfolio-merkle-consolidation.md)) provides hierarchical Merkle-verified P&L roll-ups across shops with symmetric revenue/COGS elimination, a statutory multi-entity holding group preparing **consolidated Income Statements and Balance Sheets** faces three harder GAAP problems:
     1. *Mixed-rate FX translation imbalance under ASC 830 (Current Rate Method):* GAAP forbids translating an international subsidiary's entire trial balance at one flat FX rate. Income Statement lines must translate at the period average rate (`avg_fx_rate`), Balance Sheet assets and liabilities at the period-end closing spot rate (`closing_fx_rate`), and contributed capital / opening retained earnings at historical rates (`historical_fx_rate`). Because three different rates multiply a balanced local ledger, the translated Balance Sheet will *not* balance unless the exact **Cumulative Translation Adjustment (CTA)** equity plug is isolated — while crucially *refusing* to let CTA mask an entity that was already unbalanced in its local functional currency!
     2. *Overstated consolidated net income and inventory from unrealized intercompany profit (ASC 810):* Eliminating `$45,000` of intercompany wholesale revenue against `$45,000` of intercompany COGS is profit-neutral only if 100% of that inventory has already been resold to external customers. Whenever a subsidiary still holds unsold intercompany inventory at period end (e.g., `$4,200.00` seller gross profit remaining in `UK-SUBCO` inventory), failing to post `DR 5000 COGS / CR 1200 Inventory` inflates Consolidated Gross Profit, Consolidated Net Income, Retained Earnings, *and* Consolidated Inventory simultaneously — a classic CPA audit adjustment.
     3. *Reciprocal intercompany timing/FX mismatches silently plugged into revenue or equity:* When `US-OPCO` books `$12,350.00` intercompany AR and `UK-SUBCO` translates `$12,000.00` intercompany AP due to invoice cutoff or spot-rate timing, naive eliminators either crash with an unbalanced consolidation or silently bury the `$350.00` variance into COGS/equity instead of eliminating the matched `$12,000.00`, isolating the `$350.00` mismatch in `mismatches`, and transparently reclassifying it to `1190 Reconciling Intercompany Suspense` so the consolidated Balance Sheet balances to `0c` while flagging explicit CPA reconciliation work.

---

## Decision

Omni-One v3.7 introduces two pure, stdlib-only deterministic sidecar engines governed by [ADR-0001](./0001-zero-llm-arithmetic.md) (Zero-LLM Arithmetic), [ADR-0002](./0002-pure-sidecar-contract-stability.md) (Pure-Sidecar Isolation), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md) (RFC-6962 / RFC-8785 Merkle Commitments), and [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md) (Exact Integer Minor Units & Hamilton Apportionment), delivered with full Quad-Facade parity across MCP v3.7 (`54 tools · 33 URIs · 4 prompts`), CLI (`cap-table`, `intercompany`), REST API, Python SDK, `@omni-one/sdk-ts` v3.7.0 (`41 endpoints`, `308` offline smoke checks), 36-engine benchmarks, algebraic property proofs, and Showcase Edition 3.7 featuring our **5th live zero-CDN browser studio — the Live Cap Table, SAFE & Exit Waterfall Studio (`#captable-studio`)**.

```text
  Pre-Round Cap Table + SAFEs/Notes + Round Terms               Multi-Entity Local Trial Balances + ASC 830 FX Rates
  (Shares, Pool Target, Caps/Discounts, Exits, Prefs)           (US-OPCO USD, UK-SUBCO GBP, IP-HOLDCO USD + IC Pairs)
                         │                                                                │
                         ▼  Exact Fraction + Integer Shares/Cents                         ▼  Decimal(str(x)) + ROUND_HALF_UP
  ┌────────────────────────────────────────────────────────┐    ┌─────────────────────────────────────────────────────────┐
  │  Startup Cap Table, SAFE & Exit Waterfall Engine       │    │  Multi-Entity Intercompany & ASC 830 Consolidation      │
  │  (src/omni_one/packs/cap_table.py)                     │    │  (src/omni_one/packs/intercompany_consolidation.py)     │
  │  ├── Schema: captable-1.0                              │    │  ├── Schema: interco-1.0                                │
  │  ├── Coupled Exact Fraction Round Solver:              │    │  ├── ASC 830 Current Rate Translation (0c drift):       │
  │  │   • YC Post-Money SAFE: K_i / (S_0 + S_conv)        │    │  │   • IS @ avg_fx_rate; BS A/L @ closing_fx_rate       │
  │  │   • Note Accrued Interest: round(P*r*d/365)         │    │  │   • Equity @ historical_fx_rate + exact CTA plug     │
  │  │   • Pre-Closing Pool Top-Up T >= 0 -> target %      │    │  │   • Refuses to mask locally unbalanced entities      │
  │  ├── Exact Integer Share Conservation:                 │    │  ├── Balanced ASC 810 Eliminations (DR == CR):          │
  │  │   S_0 + T + S_safe + S_note + S_new == S_fd         │    │  │   • IC Sales (4150/5150), Royalties (4150/6150)      │
  │  ├── Hamilton 10000 bps Ownership Conservation:        │    │  │   • Unrealized Inv Profit on IS & BS (5000/1200)     │
  │  │   sum(ownership_bps) == 10000 (pre & post)          │    │  │   • IC AR/AP (2150/1150), Loans (2550/1150)          │
  │  ├── Iterative Rational Nash Exit Waterfall (0c):      │    │  │   • Mismatch Isolation -> 1190 Suspense (0c plug)    │
  │  │   • TAKE_PREFERENCE vs CONVERT_TO_COMMON            │    │  ├── 5-Way Exact 0c Line-by-Line Conservation:          │
  │  │   • Unallocated Pool -> $0; sum(payouts) == exit    │    │  │   combined[line] + elim[line] == consolidated[line]  │
  │  └── RFC-6962 `cap_table_merkle_root` (SHA-256)        │    │  └── RFC-6962 `consolidation_merkle_root` (SHA-256)     │
  └──────────────────────────┬─────────────────────────────┘    └───────────────────────────┬─────────────────────────────┘
                             │                                                              │
                             └──────────────────────────────┬───────────────────────────────┘
                                                            ▼
               ┌────────────────────────────────────────────────────────────────────────────────────────┐
               │           Full v3.7 Quad-Facade & 8-Surface Parity + 5th Zero-CDN Studio               │
               │  • MCP v3.7 (54 tools · 33 URIs · 4 prompts)    • @omni-one/sdk-ts v3.7.0 (41 EP)      │
               │  • CLI (`omni-one cap-table`, `intercompany`)   • 36-Engine Benchmarks                 │
               │  • REST (`/seller/cap-table`, `/intercompany`)  • Algebraic Property Proofs            │
               │  • Python SDK (local + HTTP bit-for-bit parity) • Showcase 3.7 (#captable-studio +     │
               │                                                   #vcp + #nexus + #runway + #poas)     │
               └────────────────────────────────────────────────────────────────────────────────────────┘
```

### 1. Startup Cap Table, SAFE / Option-Pool Shuffle & Exit Waterfall (`captable-1.0`)

Every share count, valuation, accrued interest dollar, conversion price, basis-point ownership allocation, and exit payout in `src/omni_one/packs/cap_table.py` executes strictly in exact `int`, `decimal.Decimal` (`ROUND_HALF_UP`), and rational `fractions.Fraction` arithmetic (rejecting `bool`, `NaN`, `±Inf`, fractional share counts, negative inputs, infeasible option pool targets, and over-allocated SAFEs/notes). Before returning, the engine asserts three coupled mathematical invariants plus an RFC-6962 cryptographic root:

1. **Exact Integer Share Conservation & Coupled Rational Round Solution (`share_conservation_verified: True`):**
   - Let $S_0 = \sum_h s_{0,h} \in \mathbb{Z}_{>0}$ be total pre-round fully diluted shares (including existing unallocated option pool $U_0$), $V_{\text{pre}} > 0$ pre-money valuation, $V_{\text{new}} \ge 0$ new investor money ($V_{\text{post}} = V_{\text{pre}} + V_{\text{new}}$), and $p_{\text{pool}} \in [0, 1)$ target post-closing unallocated option pool fraction.
   - Each convertible note accrues exact integer-cent simple interest (`ROUND_HALF_UP`):
     $$\text{interest}_j = \text{round\_half\_up}\!\left(P_j \cdot \frac{r_j}{100} \cdot \frac{d_j}{365}\right), \qquad B_j = P_j + \text{interest}_j$$
   - The coupled system of converting instruments and pre-closing option-pool top-up $T \ge 0$ is solved in exact rational arithmetic (`fractions.Fraction`) so that:
     $$P_{\text{series}} = \frac{V_{\text{pre}}}{S_0 + T + S_{\text{conv}}}, \qquad P_{\text{cap}, i} = \begin{cases} K_i / (S_0 + S_{\text{conv}}) & \text{YC Post-Money SAFE} \\ K_i / S_0 & \text{Pre-Money Cap} \end{cases}, \qquad P_{\text{disc}, i} = P_{\text{series}} \cdot \left(1 - \frac{\delta_i}{100}\right)$$
     $$P_{\text{eff}, i} = \min\!\big(P_{\text{cap}, i},\; P_{\text{disc}, i},\; P_{\text{series}}\big), \qquad s_{\text{conv}, i} = \text{round\_half\_up}\!\left(\frac{B_i}{P_{\text{eff}, i}}\right) \in \mathbb{Z}_{>0}$$
     where $T \ge 0$ is solved analytically such that post-closing unallocated pool $(U_0 + T) / S_{\text{fd}} = p_{\text{pool}}$ (clamped to $T = 0$ if $U_0 / S_{\text{fd}} \ge p_{\text{pool}}$).
   - Unconditional exact integer share conservation is verified before returning:
     $$S_0 + T + S_{\text{safe}} + S_{\text{note}} + S_{\text{new}} \;\equiv\; S_{\text{fd}} \;\equiv\; \sum_{h \in \text{post\_round\_holders}} s_h \qquad (\text{exact integer shares})$$
   - In the golden Series A demo (`$12,000,000` pre `+ $3,000,000` new `= $15,000,000` post `@ $0.8816/sh`, `10.00%` target unallocated pool): `10,000,000` pre-round shares `+ 901,451` pool top-up `+ 2,334,423` SAFE shares (`SAFE-001` `$500k` @ `$5M` post-money cap -> `1,271,016` sh `VALUATION_CAP`; `SAFE-002` `$750k` @ `20%` discount -> `1,063,407` sh `DISCOUNT`) `+ 375,737` Bridge Note shares (`$250k + $15k` accrued interest @ `20%` discount) `+ 3,402,902` Series A Lead + Co-Investor shares `=== 17,014,513` total fully diluted shares — exposing how founders dilute from `85.00%` to `49.96%` (`-35.04 pp`, raising `CONTROL_ALERT`).

2. **Exact Hamilton Largest-Remainder `10000` bps Ownership Conservation (`ownership_conservation_verified: True`):**
   - Applying [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md) Hamilton Largest-Remainder apportionment over exact rational quotas $q_h = 10{,}000 \cdot s_h / S$:
     $$\text{bps}_h = \lfloor q_h \rfloor + \mathbb{I}[h \text{ among top } R \text{ fractional remainders}], \qquad R = 10{,}000 - \sum_h \lfloor q_h \rfloor$$
   - Guarantees $\sum_h \text{ownership\_bps}_h \equiv 10{,}000$ (`100.00%` exact, zero missing or orphan basis points) for *both* `pre_round_holders` and `post_round_holders`.

3. **Iterative Rational Nash Convert-vs-Preference `0c` Exit Waterfall (`exit_conservation_verified: True`):**
   - At every exit valuation $E \in \mathbb{Z}_{\ge 0}$ (cents):
     1. Unallocated option pool shares cancel (`election = "UNALLOCATED_CANCELED"`, payout `0c`), so 100% of exit proceeds accrue to issued equity holders.
     2. Non-participating preferred classes iterate to a self-consistent Nash conversion equilibrium comparing each class's seniority-ordered liquidation preference (`TAKE_PREFERENCE`, pari passu pro-rata within a tier when proceeds are insufficient) against its as-converted pro-rata common share (`CONVERT_TO_COMMON`), converging deterministically in finite iterations because conversion sets evolve monotonically.
     3. Participating preferred classes collect preference up to available proceeds and then share residual proceeds pro-rata alongside common and converted preferred (`election = "PARTICIPATING"`).
     4. Every pro-rata distribution uses exact Hamilton Largest-Remainder integer-cent apportionment, asserting unconditionally on every scenario (including `$0` exit):
        $$\sum_{h} \text{payout\_cents}_h \;\equiv\; E, \qquad \text{preferred\_payout\_cents} + \text{common\_payout\_cents} \;\equiv\; E, \qquad \forall h:\;\text{payout\_cents}_h \ge 0$$
   - In the golden demo (`$4,515,000.00` total `1.00x` non-participating preference stack), at `$8M Exit` all 5 preferred holders rationally elect `TAKE_PREFERENCE` (`$4,515,000.00` preferred + `$3,485,000.00` common = `$8,000,000.00`, `0c` drift), whereas at `$20M`, `$50M`, and `$100M` exits all 5 preferred holders rationally elect `CONVERT_TO_COMMON` (`0c` drift across all 4 scenarios).

4. **RFC-6962 Cap Table Merkle Commitment (`cap_table_merkle_root`):**
   - Seals round terms, instrument conversions, post-round holders, and exit waterfall scenarios into a deterministic 64-hex-char RFC-6962 SHA-256 root (`0x00` leaf / `0x01` internal node over RFC-8785 JCS canonical payloads, matching [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md)) so founders, counsel, and VCs can cryptographically prove two parties are looking at the identical simulation.

### 2. Multi-Entity Intercompany Elimination & ASC 830 FX Consolidation (`interco-1.0`)

Every local balance, FX rate, translated line item, elimination journal line, and consolidated statement total in `src/omni_one/packs/intercompany_consolidation.py` executes strictly in exact `Decimal` integer cents (`ROUND_HALF_UP`). Unlike v2.5 `portfolio_consolidator.py` ([ADR-0007](./0007-portfolio-merkle-consolidation.md)), which aggregates single-currency/multi-currency shop P&Ls, `interco-1.0` delivers full **ASC 830 / ASC 810 Income Statement + Balance Sheet multi-entity consolidation** enforcing five coupled mathematical invariants:

1. **ASC 830 Multi-Rate FX Translation & Exact CTA Plug (`all_entities_balanced`, `cta_conservation_verified`):**
   - For each legal entity $k$ with functional currency $C_k$ and rates $(r_{\text{avg}, k}, r_{\text{close}, k}, r_{\text{hist}, k})$ into reporting currency $B$:
     - First verifies local-currency accounting balance (`local_balanced: True`, `local_imbalance == 0`). A locally unbalanced source trial balance is **never** disguised by CTA — it raises `UNBALANCED_SOURCE_ENTITY` and sets `status = "UNBALANCED_ENTITY_ERROR"`, `all_entities_balanced = False`.
     - Translates Income Statement lines at $r_{\text{avg}, k}$, Balance Sheet Assets & Liabilities at $r_{\text{close}, k}$, Contributed Capital and prior Retained Earnings at $r_{\text{hist}, k}$, and current-period Net Income at $r_{\text{avg}, k}$.
     - Isolates the exact integer-cent Cumulative Translation Adjustment plug for locally balanced entities:
       $$\text{CTA}_k = A^{\text{USD}}_k - L^{\text{USD}}_k - \big(\text{ContributedCapital}^{\text{USD}}_k + \text{RetainedEarnings}^{\text{USD}}_k\big) \in \mathbb{Z}$$
       $$\text{TotalEquity}^{\text{USD}}_k = \text{ContributedCapital}^{\text{USD}}_k + \text{RetainedEarnings}^{\text{USD}}_k + \text{CTA}_k \implies A^{\text{USD}}_k \equiv L^{\text{USD}}_k + \text{TotalEquity}^{\text{USD}}_k$$
     - Asserts exact cross-entity CTA conservation: $\sum_k \text{CTA}_k \equiv \text{total\_cta\_cents} \equiv \text{consolidated\_balance\_sheet.cta\_cents}$ (`0c` drift).
   - In the golden demo (`Omni-One Holdings Inc.`, `2026-Q4`, `USD`), `UK-SUBCO` (`GBP` @ `avg=1.27`, `closing=1.30`, `historical=1.22`) produces an exact `+$7,400.00` (`+740,000c`) CTA plug while `US-OPCO` (`USD`) and `IP-HOLDCO` (`USD`) contribute `$0.00`, totaling `+$7,400.00` on the consolidated Balance Sheet.

2. **Balanced Double-Entry ASC 810 Eliminations & Unrealized Inventory Profit on BOTH IS & BS (`eliminations_balanced: True`):**
   - Every intercompany elimination posts a strictly balanced double-entry journal (`debits_cents === credits_cents`, `balanced: True`) mapped to canonical accounts (`1150`, `1190`, `1200`, `2150`, `2550`, `4150`, `5000`, `5150`, `6150`):
     - *Intercompany Inventory Sales (`IC-01`, `$45,000.00`):* `DR 4150 Interco Revenue / CR 5150 Interco COGS`.
     - *Unrealized Profit in Ending Intercompany Inventory (`IC-01-UIP`, `$4,200.00`):* `DR 5000 COGS` (reducing Consolidated Gross Profit, Operating Income, Net Income, and Balance Sheet Retained Earnings by `$4,200.00`) / `CR 1200 Inventory` (reducing Consolidated Inventory and Total Assets by `$4,200.00`). Applying the identical `-$4,200.00` deferral to **both** the Income Statement and Balance Sheet keeps Consolidated `Assets == Liabilities + Equity` balanced to `0c`!
     - *Intercompany IP Royalties (`IC-02`, `$18,000.00`):* `DR 4150 Interco Revenue / CR 6150 Interco OpEx`.
     - *Reciprocal Intercompany AR/AP (`IC-03`, `$12,000.00` matched):* `DR 2150 Interco Payables / CR 1150 Interco Receivables`.
     - *Intercompany Loan (`IC-04`, `$50,000.00`):* `DR 2550 Interco Debt / CR 1150 Interco Receivables`.

3. **Transparent Reciprocal Mismatch Isolation (`IC_RECIPROCAL_MISMATCH` -> `1190 Reconciling Intercompany Suspense`):**
   - When `US-OPCO` books `$12,350.00` intercompany AR against `UK-SUBCO`'s translated `$12,000.00` intercompany AP (`IC-03`), the engine eliminates the matched `$12,000.00`, emits an explicit `mismatches` record (`difference_usd: 350.0`, `resolution: "reclassified_to_interco_suspense"`), raises alert `IC_RECIPROCAL_MISMATCH` (`status = "RECONCILIATION_ACTION_NEEDED"`), and posts balanced entry `IC-03-SUSP` (`DR 1190 Reconciling Intercompany Suspense $350.00 / CR 1150 Intercompany Receivables $350.00`) so `interco_receivable` and `interco_payable` clear cleanly to `$0.00` while the `$350.00` variance remains explicitly visible on the Balance Sheet for CPA closeout.

4. **Line-by-Line `0c` Conservation & RFC-6962 Consolidation Merkle Root (`consolidated_balanced`, `consolidation_conservation_verified`):**
   - For **every** line item $\ell$ on both the Income Statement (`13` lines) and Balance Sheet (`17` lines), asserts exact `0c` integer-cent conservation:
     $$\text{combined\_cents}[\ell] + \text{elimination\_cents}[\ell] \;\equiv\; \text{consolidated\_cents}[\ell]$$
     $$\text{consolidated\_assets\_cents} \;\equiv\; \text{consolidated\_liabilities\_cents} + \text{consolidated\_equity\_cents}$$
   - In the golden demo: Combined Revenue `$566,800.00` `- $63,000.00` IC eliminations `= $503,800.00` Consolidated Revenue; Combined Net Income `$133,560.00` `- $4,200.00` UIP deferral `= $129,360.00` Consolidated Net Income; Consolidated Assets `$762,800.00 === Liabilities $166,000.00 + Equity $596,800.00` (`imbalance_cents: 0`, Total Eliminations `$129,550.00`), sealed under an RFC-6962 `consolidation_merkle_root`.

### 3. Architectural Boundaries & Full 8-Surface Parity — Plus Our 5th Live Zero-CDN Studio (`#captable-studio`)

Following [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), and [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md) through [ADR-0017](./0017-payroll-burden-and-shipping-dim-auditor.md):

- **Zero mutation of `build_daily_close()` or caller inputs:** Both `cap_table.py` and `intercompany_consolidation.py` ship strictly as additive pure sidecar modules (`copy.deepcopy` defensive isolation). They never modify `seller_close.py`, golden Seed-42 KPIs (`GMV $274.00`, `true_profit $169.09`), VCP v1 daily-close digests, or the immutable pinned OpenAPI 1.1.0 generated snapshot (`sdks/gen/`).
- **5th Live Zero-CDN Browser Studio (`#captable-studio`):** Showcase Edition 3.7 (`web/index.html`) adds an interactive **Live Cap Table, SAFE & Exit Waterfall Studio (`#captable-studio`)** directly alongside `#vcp-studio`, `#nexus-studio`, `#runway-studio`, and `#poas-studio` — letting founders and investors tweak pre-money valuation, new money, option-pool target, SAFE caps, and liquidation multiples offline in pure JS with zero CDN scripts and immediately inspect Hamilton `10000` bps ownership and `0c` exit payouts.

| Surface | Modules / Entrypoints | v3.7 Parity Addition |
|---|---|---|
| **MCP v3.7 (`54 tools · 33 URIs · 4 prompts`)** | `src/omni_one/mcp_server.py` -> `src/omni_one/mcp/{tools,resources,prompts}.py` | Cap Table Simulator (`captable-1.0`) & Multi-Entity Intercompany Consolidation (`interco-1.0`) MCP tools and read-only URI resources (`54 tools · 33 URIs · 4 prompts`) |
| **CLI (`cap-table`, `intercompany`)** | `src/omni_one/cli.py` -> `src/omni_one/cli_commands/sidecars.py` | Deterministic JSON / Markdown / Terminal commands `omni-one cap-table` and `omni-one intercompany` |
| **REST API** | `src/omni_one/api/ops.py` -> `src/omni_one/api/routes/seller_sidecars.py` | `POST /api/v1/seller/cap-table` & `POST /api/v1/seller/intercompany` |
| **Python SDK** | `src/omni_one/client.py` -> `src/omni_one/sdk/` | Local + HTTP bit-for-bit parity methods for cap table simulation and intercompany consolidation |
| **TypeScript SDK (`@omni-one/sdk-ts` v3.7.0)** | `sdks/ts/package.json`, `sdks/ts/src/{index,close}.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` | Zero-dependency fetch client: `SDK_VERSION = "3.7.0"`, `41` `ENDPOINTS` (`sellerCapTable`, `sellerIntercompany`), 14 strongly typed interfaces (`CapTableRequest`, `CapTableRoundTerms`, `CapTableHolderRow`, `CapTableConversionItem`, `CapTableExitPayoutRow`, `CapTableExitScenario`, `CapTableResponse`, `IntercompanyRequest`, `IntercompanyEntityRow`, `IntercompanyEliminationItem`, `IntercompanyMismatchItem`, `IntercompanyIncomeStatement`, `IntercompanyBalanceSheet`, `IntercompanyResponse`), `simulateCapTable()`, `consolidateIntercompany()` (`308` offline smoke checks) |
| **36-Engine Benchmarks** | `benchmarks/bench_suite.py`, `docs/BENCHMARKS.md` | Expanded deterministic micro-benchmark coverage across all 36 Seller OS engines including `cap_table` and `intercompany_consolidation` |
| **Algebraic Property Proofs** | `tests/unit/test_property_invariants*.py` | Seedable property proofs asserting exact integer share conservation, Hamilton `10000` bps ownership conservation, Nash `0c` exit waterfall conservation, ASC 830 CTA conservation, balanced ASC 810 eliminations, and line-by-line `0c` consolidated BS/IS conservation |
| **Showcase Edition 3.7 (`#captable-studio`)** | `web/index.html` | Launches our **5th live zero-CDN browser studio** — **Live Cap Table, SAFE & Exit Waterfall Studio (`#captable-studio`)** alongside `#vcp-studio`, `#nexus-studio`, `#runway-studio`, and `#poas-studio` — plus v3.7 Cap Table & Intercompany Consolidation documentation |

### Architecture Comparison Summary

| Criterion | Cloud Cap Table / Consolidation SaaS (Carta Modeling / NetSuite Multi-Book / Fluence) | Spreadsheets / Ad-Hoc Scripts | **Pure Local-First Exact-Fraction/Decimal Engines + 8-Surface Parity (Chosen)** |
|---|---|---|---|
| Cost & data sovereignty | `$3,000–$40,000+/yr` SaaS subscriptions + sensitive ownership & entity GL upload | Free, high circular-ref / FX / rounding error risk | **`$0`, 100% local/offline, stdlib-only, zero external runtime dependencies** |
| Cap table, SAFE & exit waterfall math | Proprietary modeling black-boxes; paywalled scenario modeling | Broken SAFE/pool circularity, `99.97%` rounding drift, single-pass waterfall bugs | **Exact `Fraction` coupled solver, `share_conservation_verified`, Hamilton `10000` bps (`ownership_conservation_verified`), Nash `0c` waterfall (`exit_conservation_verified`), RFC-6962 `cap_table_merkle_root`** |
| Multi-entity ASC 830 & ASC 810 consolidation | Expensive ERP modules; opaque adjustment journals | Single-rate FX errors, omitted unrealized inventory profit, silent mismatch plugs | **Exact ASC 830 avg/closing/historical + CTA plug (`cta_conservation_verified`), unrealized profit deferred on BOTH IS & BS, `1190` suspense mismatch isolation, 5-way `0c` line-by-line conservation, RFC-6962 `consolidation_merkle_root`** |
| Cross-surface & browser delivery | Web portals only | Static `.xlsx` files | **Single deterministic contract across MCP v3.7 (`54 tools · 33 URIs · 4 prompts`), CLI, REST, Python SDK, `@omni-one/sdk-ts` v3.7 (`41 EP`), 36-Engine Benchmarks, Property Proofs & Showcase 3.7 (`#captable-studio`, `#vcp-studio`, `#nexus-studio`, `#runway-studio`, `#poas-studio`)** |

---

## Consequences

### Positive
- **Founder-ready equity transparency with zero rounding drift:** Founders see immediately how stacked YC Post-Money SAFEs, convertible-note accrued interest, and a pre-closing option-pool shuffle compress round PPS (`$0.9441 -> $0.8816`) and founder control (`85.00% -> 49.96%` in the golden Series A demo), backed by exact integer shares (`17,014,513`), exact `10000` bps Hamilton ownership, exact `0c` Nash exit waterfalls across `$8M–$100M`, and a verifiable RFC-6962 `cap_table_merkle_root`.
- **CPA-ready ASC 830 / ASC 810 multi-entity close:** Multi-subsidiary groups translate foreign trial balances using compliant mixed FX rates (`avg` / `closing` / `historical` -> `+$7,400.00` CTA on `UK-SUBCO`), defer unrealized profit in ending intercompany inventory on both IS and BS (`$4,200.00`), isolate reciprocal counterparty mismatches cleanly into `1190 Reconciling Intercompany Suspense` (`$350.00`), prove 5-way `0c` conservation on every IS and BS line item (`$762,800.00` Assets == L+E), and seal the consolidation under an RFC-6962 `consolidation_merkle_root`.
- **Interactive equity modeling in the browser (`#captable-studio`):** Adding the 5th live zero-CDN studio (`#captable-studio`) turns circular SAFE conversion, option-pool shuffle dilution, and liquidation preference inflection points into an instant offline exploration tool with zero external scripts.
- **Zero regression on prior contracts:** Both v3.7 engines ship strictly as additive pure sidecars ([ADR-0002](./0002-pure-sidecar-contract-stability.md)); `build_daily_close()`, golden v1.0–v3.6 Daily Close KPIs (`GMV $274.00`, `true_profit $169.09`), VCP v1 digests, and the frozen generated OpenAPI 1.1.0 snapshot (`sdks/gen/`) remain bit-for-bit untouched.

### Trade-offs & Mitigations
- **Integer-share quantization vs. theoretical fractional shares in priced rounds:** Dividing exact investment dollars by an exact rational price per share produces fractional theoretical shares, whereas Delaware corporate law and stock ledgers issue whole integer shares. *Mitigation:* `cap_table.py` solves the coupled pricing system in exact `fractions.Fraction` first, rounds issued shares strictly to whole integers (`ROUND_HALF_UP`), and verifies exact integer share conservation (`share_conservation_verified`) and exact `10000` bps Hamilton ownership (`ownership_conservation_verified`) over the resulting integer share counts.
- **ASC 830 Current Rate Method vs. Temporal Method (remeasurement):** Subsidiaries whose functional currency equals the parent reporting currency require temporal remeasurement rather than current-rate CTA translation. *Mitigation:* `intercompany_consolidation.py` explicitly models functional currency per entity (setting `avg == closing == historical == 1.0`, `cta == 0` for reporting-currency entities) and exposes per-entity rate overrides (`avg_fx_rate`, `closing_fx_rate`, `historical_fx_rate`) alongside clear `FX_CTA_MATERIALITY` alerts when CTA becomes material to consolidated equity.
- **Unresolved reciprocal mismatches reclassified to `1190 Reconciling Intercompany Suspense`:** Rather than failing hard or plugging variances into COGS/equity, the engine clears matched intercompany AR/AP and places the isolated variance in `1190`. *Mitigation:* Whenever `mismatches` is non-empty, `status` escalates to `RECONCILIATION_ACTION_NEEDED` and emits a structured `IC_RECIPROCAL_MISMATCH` alert with both counterparty amounts and the exact variance so auditors never mistake a suspense-cleared balance sheet for a mismatch-free close.

---

## Verification

| Invariant | Source Location | Enforcing Tests / Checks |
|---|---|---|
| Exact integer share conservation (`share_conservation_verified`), coupled `Fraction` YC Post-Money SAFE / convertible-note / option-pool shuffle math, Hamilton `10000` bps ownership conservation (`ownership_conservation_verified`), iterative Nash `0c` exit waterfall (`exit_conservation_verified`), and RFC-6962 `cap_table_merkle_root` | `src/omni_one/packs/cap_table.py`, `sdks/ts/src/index.ts` | `tests/unit/test_cap_table.py`, `tests/unit/test_property_invariants*.py`, `node sdks/ts/tests/run.mjs` |
| ASC 830 avg/closing/historical FX translation + exact CTA plug (`all_entities_balanced`, `cta_conservation_verified`), balanced ASC 810 eliminations (`eliminations_balanced`), unrealized inventory profit deferral on both IS & BS, reciprocal mismatch isolation (`1190` suspense), 5-way line-by-line `0c` conservation (`consolidated_balanced`, `consolidation_conservation_verified`), and RFC-6962 `consolidation_merkle_root` | `src/omni_one/packs/intercompany_consolidation.py`, `sdks/ts/src/index.ts` | `tests/unit/test_intercompany_consolidation.py`, `tests/unit/test_property_invariants*.py`, `node sdks/ts/tests/run.mjs` |
| `@omni-one/sdk-ts` v3.7.0 parity (`SDK_VERSION === "3.7.0"`, `41` endpoints, 14 new v3.7 interfaces in `index.ts` & `close.ts`, zero runtime deps, `simulateCapTable()`, `consolidateIntercompany()`, 429 retry, 400 fail-fast, native TS import, `308` offline checks) | `sdks/ts/package.json`, `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` | `node --check sdks/ts/src/index.ts && node --check sdks/ts/src/close.ts`, `make sdk-check`, `pytest tests/unit/test_sdk_contract.py` |
| Generated OpenAPI 1.1.0 snapshot & TS generated client stability (untouched) | `sdks/gen/openapi_snapshot.json`, `sdks/gen/typescript/client_generated.ts` | `node sdks/gen/typescript/tests/contract.mjs`, `python3 sdks/gen/regen.py` |
| Full 8-surface parity (MCP v3.7 `54 tools · 33 URIs · 4 prompts`, CLI `cap-table` & `intercompany`, REST API, Python SDK, 36-engine benchmarks, algebraic property proofs, Showcase Edition 3.7 with 5th live zero-CDN studio `#captable-studio` alongside `#vcp-studio`, `#nexus-studio`, `#runway-studio`, `#poas-studio`) | `src/omni_one/mcp/`, `src/omni_one/cli_commands/`, `src/omni_one/api/routes/`, `src/omni_one/sdk/`, `benchmarks/bench_suite.py`, `web/index.html` | Python MCP/API/CLI/SDK/property suites, `benchmarks/bench_suite.py` |
| ADR-0018 index & relative Markdown link integrity | `docs/adr/0018-cap-table-and-intercompany-consolidation.md`, `docs/adr/README.md` | `python3 scripts/check_docs_links.py` |

```bash
node --check sdks/ts/src/index.ts && node --check sdks/ts/src/close.ts
make sdk-check
python3 scripts/check_docs_links.py
PYTHONPATH=src python3 -m pytest tests/unit/test_sdk_contract.py -v
```
