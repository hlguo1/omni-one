# ADR-0022: FASB ASC 842 / IFRS 16 Lease Accounting & 5-Year CAPM/WACC DCF + Comps Valuation Engine Architecture (Omni-One v4.1.0 — 5,004+ Algebraic Proofs · 9 Live Zero-CDN Studios)

- **Status:** Accepted (Omni-One v4.1.0 — 62 MCP Tools · 5,004+ Algebraic Proofs · 9 Live Zero-CDN Studios)
- **Date:** 2026-12-08
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0001](./0001-zero-llm-arithmetic.md), [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md), [ADR-0005](./0005-self-verifying-audit-packets.md), [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md), [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md), [ADR-0014](./0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md), [ADR-0018](./0018-cap-table-and-intercompany-consolidation.md), [ADR-0019](./0019-debt-covenants-and-asc606-rev-rec.md), [ADR-0020](./0020-treasury-sweep-and-inventory-costing.md), [ADR-0021](./0021-v40-tax-provision-and-board-pack-orchestrator.md)

---

## Status

**Accepted (Omni-One v4.1.0)** — Extends Omni-One's corporate-finance and institutional audit architecture with two flagship deterministic engines — the **FASB ASC 842 / IFRS 16 Lease Accounting & ROU Balance-Sheet Engine (`lease842-1.0`)** and the **5-Year CAPM/WACC Discounted Cash Flow (DCF) & Comparable Company Valuation Engine (`valuation-1.0`)** — engineered strictly in exact integer-cent `Decimal` (`ROUND_HALF_UP`) and rational `fractions.Fraction` arithmetic (`0c` conservation drift), zero LLM arithmetic, zero external runtime dependencies, RFC-6962 cryptographic commitments, and full v4.1.0 parity across all eight delivery surfaces:

1. **MCP v4.1 Surface (`62 tools · 41 URIs · 4 prompts`):** `src/omni_one/mcp_server.py` -> `src/omni_one/mcp/` (`tools.py`, `resources.py`, `prompts.py`).
2. **CLI Surface (`42` CLI tabs, adding `lease-accounting` & `valuation`):** `src/omni_one/cli.py` -> `src/omni_one/cli_commands/sidecars.py`.
3. **REST API Surface (`49` TypeScript SDK endpoints):** `src/omni_one/api/ops.py` -> `src/omni_one/api/routes/seller_sidecars.py` (`POST /api/v1/seller/lease-accounting`, `POST /api/v1/seller/valuation`).
4. **Python SDK Surface:** `src/omni_one/client.py` -> `src/omni_one/sdk/` (bit-for-bit local + HTTP parity for `audit_leases()` and `run_valuation()`).
5. **TypeScript SDK (`@omni-one/sdk-ts` v4.1.0):** `sdks/ts/package.json`, `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` (`49` endpoints, `auditLeases()`, `runValuation()`, 12 strongly typed v4.1 interfaces aligned bit-for-bit to `lease842-1.0` & `valuation-1.0`, zero runtime dependencies, `432` offline smoke checks).
6. **44-Engine Benchmarks Suite:** `benchmarks/bench_suite.py` & `docs/BENCHMARKS.md` (deterministic micro-benchmark latency, throughput, and exact conservation invariants across **44** Seller OS & corporate-finance engines).
7. **5,004+ Algebraic Property Proofs Milestone:** `tests/unit/test_property_invariants*.py` (seedable stdlib-only algebraic proofs crossing the **5,000-proof milestone**, rigorously verifying all 6 exact `0c` ASC 842 lease conservation proofs plus exact `0c` UFCF, Gordon & Exit-Multiple EV conservation, exact EV-to-Equity bridge, and strict `5×5` WACC × Terminal Growth monotonicity across randomized corporate portfolios).
8. **9 Live Zero-CDN Browser Studios (`#valuation-studio` + 8 prior studios):** `web/index.html` (Showcase Edition 4.1 launching our **9th live zero-CDN browser studio** — the **Live 5-Year DCF, WACC & Comps Valuation Football Field Studio (`#valuation-studio`)** — alongside `#board-studio`, `#treasury-studio`, `#debt-studio`, `#captable-studio`, `#vcp-studio`, `#nexus-studio`, `#runway-studio`, and `#poas-studio`).

---

## Context

Through v4.0 ([ADR-0001](./0001-zero-llm-arithmetic.md) through [ADR-0021](./0021-v40-tax-provision-and-board-pack-orchestrator.md)), Omni-One delivered 42 deterministic accounting, tax, treasury, debt, equity, and board-governance engines. Yet private companies preparing for GAAP audits, bank credit renewals, M&A processes, or priced institutional equity rounds still hit two high-friction GAAP and corporate-finance bottlenecks:

1. **Private-Company FASB ASC 842 / IFRS 16 Balance-Sheet Lease Compliance & Free-Rent Straight-Line Accounting:**
   - Since ASC 842 became mandatory for all private US GAAP entities (fiscal years beginning after December 15, 2021), nearly every commerce operator leasing fulfillment warehouses, flagship retail showrooms, studio space, or automated packaging equipment must capitalize operating and finance leases on the balance sheet as a **Right-of-Use (ROU) Asset** and **Lease Liability**.
   - Ad-hoc spreadsheets routinely break CPA audit review on six coupled requirements:
     1. *Floating-point amortization residuals:* Present-value lease liabilities discounted at the monthly Incremental Borrowing Rate (IBR) fail to amortize cleanly to `$0.00` at lease expiration, leaving stray penny residuals on the trial balance.
     2. *ROU asset drift:* Operating lease ROU amortization is the monthly plug between straight-line lease cost and effective interest accretion on the liability ($A_t = E_{\text{SL},t} - I_t$), whereas finance lease ROU assets amortize straight-line separately from front-loaded effective interest. Mixing the two or rounding independently causes the ROU asset to overshoot or under-amortize `$0.00` at lease end.
     3. *Free-rent abatement accretion & annual rent escalations:* Commercial warehouse leases routinely include `2–6` months of free-rent abatement (`$0` cash rent), lease incentives / tenant improvement allowances, initial direct costs (IDC), and `3%` annual escalations. During free-rent months, interest accretion *increases* the lease liability (`principal_reduction < 0`) while ASC 842-20-25-6 still requires operating lease expense to be recognized **strictly straight-line** across all months (including abatement months), conserving total net cash payments plus IDC minus incentives to exact `0c`.
     4. *Broken ASC 842-20-50-6 maturity footnotes:* Auditors require a 5-year (`Year 1`..`Year 5`) plus `Thereafter` undiscounted cash-flow maturity table split by Operating vs. Finance leases that reconciles penny-for-penny to the balance-sheet PV Lease Liability once imputed interest is deducted.
     5. *Misclassified Short-Term vs. Long-Term lease liabilities:* Balance sheets and debt-covenant tests (`Current Ratio`, `Total Debt / EBITDA`, `DSCR`) require exact separation of the next-12-month liability reduction (`Short-Term <= 12m`) from non-current lease obligations (`Long-Term > 12m`).
     6. *Unbalanced GL journals:* Disconnected lease schedules leave initial-recognition and monthly period entries across Operating/Finance ROU Assets (`1710`/`1720`), Accumulated Amortization (`1715`/`1725`), Lease Liabilities (`2710`/`2720`), Operating Lease Expense (`6410`), Finance Amortization (`6420`), Finance Interest (`7010`), and Cash (`1010`) out of balance.

2. **Institutional CAPM/WACC 5-Year DCF & Comparable Company Valuation Transparency:**
   - Founders, CFOs, and boards negotiating Series A/B rounds, 409A reviews, bank credit facilities, or strategic M&A exits are frequently handed opaque investment-banker spreadsheets or black-box SaaS multiples where discount rates, working-capital drags, terminal-value dominance, and EV-to-Equity adjustments cannot be independently audited.
   - Institutional valuation requires a **deterministic, zero-LLM valuation engine** that:
     1. Derives **CAPM Cost of Equity ($K_e$)** and **after-tax WACC** transparently from Risk-Free Rate, Equity Risk Premium, Beta, Size Premium, Pre-Tax Cost of Debt, Tax Rate, and Capital Structure Weights ($w_E + w_D \equiv 100\%$).
     2. Builds a penny-exact **5-year Unlevered Free Cash Flow (UFCF)** waterfall ($\text{NOPAT} + \text{D\&A} - \text{CapEx} - \Delta\text{NWC} \equiv \text{UFCF}$) paired with **Rule of 40** growth-plus-profitability diagnostics.
     3. Computes dual-method **Enterprise Value** via both **Gordon Growth Perpetuity** and **Exit EBITDA Multiple** with zero rounding drift between explicit UFCF present values, discounted Terminal Value, and total EV.
     4. Reconciles **Enterprise Value to Equity Value** and per-share intrinsic value (`EV + Cash - Total Debt === Equity Value`), tests a **`5×5` WACC × Terminal Growth sensitivity grid** with provable strict partial-derivative monotonicity, and triangulates valuation ranges inside a **5-method Valuation Football Field** (`DCF Gordon Growth`, `DCF Exit Multiple`, `EV / LTM Revenue`, `EV / LTM EBITDA`, and `SDE Multiple`).

---

## Decision

Omni-One v4.1.0 introduces two flagship pure deterministic engines governed by [ADR-0001](./0001-zero-llm-arithmetic.md) (Zero-LLM Arithmetic), [ADR-0002](./0002-pure-sidecar-contract-stability.md) (Pure-Sidecar Isolation), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md) (RFC-6962 / RFC-8785 Merkle Commitments), and [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md) (Exact Integer Minor Units & Hamilton Largest-Remainder Apportionment), delivered with full 8-surface parity across **MCP v4.1 (`62 tools · 41 URIs · 4 prompts`)**, **CLI (`42` CLI tabs)**, **REST API (`49` TS endpoints)**, **Python SDK**, **`@omni-one/sdk-ts` v4.1.0 (`49` endpoints, `432` offline checks)**, **`44`-engine benchmarks**, **5,004+ Algebraic Property Proofs**, and **9 Live Zero-CDN Browser Studios (`#valuation-studio`)**.

```text
  Lease Portfolio (Operating + Finance, Free Rent,             Financial Model Inputs (LTM Base, 5Y Growth/Margins,
  Escalations, IDC, Incentives, IBR, Report Month)             CAPM/WACC Params, Net Debt, Comps & SDE Multiples)
                        │                                                                   │
                        ▼  Exact Decimal PV + Straight-Line Plug                            ▼  Exact Decimal UFCF + Dual TV + 5×5 Grid
  ┌───────────────────────────────────────────────────────┐       ┌──────────────────────────────────────────────────────────┐
  │  FASB ASC 842 / IFRS 16 Lease Accounting Engine       │       │  5-Year CAPM/WACC DCF & Comps Valuation Engine           │
  │  (src/omni_one/packs/lease_accounting.py)             │       │  (src/omni_one/packs/valuation_engine.py)                  │
  │  ├── Schema: lease842-1.0                             │       │  ├── Schema: valuation-1.0                                 │
  │  ├── Proof 1: Liability Zero-Payoff ($673.6k -> 0c)   │       │  ├── CAPM Ke (13.625%) & WACC (12.48125%, wE+wD=100%)    │
  │  ├── Proof 2: ROU Asset Zero-Amort ($677.6k -> 0c)    │       │  ├── Proof 1: 5Y UFCF 0c Conservation                      │
  │  ├── Proof 3: Operating Straight-Line Cost (0c)       │       │  │   • NOPAT + D&A - CapEx - ΔNWC === UFCF (Y1..Y5)        │
  │  │   • Free-rent accretion ($4,174.61) + 3% esc.      │       │  ├── Proof 2: Gordon ($22.24M) & Exit ($26.92M) EV (0c)    │
  │  ├── Proof 4: ASC 842-20-50-6 Maturity Footnote (0c)  │       │  │   • PV(Explicit $5.82M) + PV(TV) === Enterprise Value   │
  │  │   • $740,289.60 - $66,705.41 === $673,584.19       │       │  ├── Proof 3: Exact EV-to-Equity Bridge (0c)               │
  │  ├── Proof 5: Exact ST ($222.3k) + LT ($451.3k) Split │       │  │   • $24.58M EV + $1.45M Cash - $1.18M Debt = $24.85M    │
  │  ├── Proof 6: Balanced CPA GL (14 lines, $709.4k)     │       │  ├── Proof 4: Strict 5×5 WACC × Growth Monotonicity        │
  │  └── RFC-6962 `lease842_merkle_root` (7 leaves)       │       │  ├── 5-Method Football Field + Rule of 40 (50.00%)       │
  │                                                       │       │  └── RFC-6962 `valuation_merkle_root` (13 leaves)          │
  └──────────────────────────┬────────────────────────────┘       └────────────────────────────┬─────────────────────────────┘
                             │                                                                 │
                             └────────────────────────────────┬────────────────────────────────┘
                                                              ▼
               ┌───────────────────────────────────────────────────────────────────────────────────────────────┐
               │   Omni-One v4.1.0 Full 8-Surface Parity — 62 MCP Tools · 5,004+ Proofs · 9 Zero-CDN Studios   │
               │  • MCP v4.1 (`62 tools · 41 URIs · 4 prompts`)   • @omni-one/sdk-ts v4.1.0 (`49 EP / 432`)    │
               │  • CLI (`42` tabs: `lease-accounting`,           • `44`-Engine Benchmarks Suite               │
               │         `valuation`)                             • **5,004+ Algebraic Property Proofs**       │
               │  • REST (`/seller/lease-accounting`,             • 9 Live Zero-CDN Studios (`#valuation-      │
               │          `/seller/valuation`)                      studio` + 8 prior studios)                 │
               │  • Python SDK (local + HTTP bit-for-bit parity)                                               │
               └───────────────────────────────────────────────────────────────────────────────────────────────┘
```

### 1. FASB ASC 842 / IFRS 16 Lease Accounting Engine (`lease842-1.0`)

Every present-value lease liability schedule, Right-of-Use (ROU) asset rollforward, free-rent abatement straight-line expense allocation, ASC 842-20-50-6 maturity footnote bucket, Short-Term/Long-Term balance-sheet classification, and CPA journal entry in `src/omni_one/packs/lease_accounting.py` executes strictly in exact integer cents (`decimal.Decimal`, `ROUND_HALF_UP`). Before returning, the engine asserts **six coupled exact `0c` conservation proofs** plus a 7-leaf RFC-6962 cryptographic commitment:

1. **Proof 1 — Exact `0c` Lease Liability Zero-Payoff Conservation (`liability_conservation_verified: True`):**
   - For each lease with term $N$ months, monthly payment schedule $P_t$ (including `$0` free-rent abatement months and stepped annual escalations), and monthly discount rate $r_m = \text{IBR}/12$, initial Lease Liability is the exact present value $L_0 = \sum_{t=1}^{N} P_t (1 + r_m)^{-t}$ rounded to integer cents. Each month accrues interest $I_t = \text{round}(L_{t-1} \cdot r_m)$ and updates $L_t = L_{t-1} + I_t - P_t$, with an exact final-month true-up so every lease amortizes to `$0.00` with `0c` residual:
     $$L_0 + \sum_{t=1}^{N} I_t - \sum_{t=1}^{N} P_t \;\equiv\; 0\text{c}, \qquad \sum_{t=1}^{N} (P_t - I_t) \;\equiv\; L_0, \qquad L_N \;\equiv\; 0\text{c}$$
   - Golden demo (`our shop`, `2026-12`, Period `1`, `ASC842_COMPLIANT`): 3 leases (`LSE-WH-01` Dallas TX 36m Operating w/ Months 1–2 free rent & `3%` annual escalations; `LSE-HQ-02` SoHo HQ 24m Operating; `LSE-EQ-03` Automated Packaging 36m Finance) totaling **`$673,584.19`** initial PV lease liability, all paying down to exact `0c`.

2. **Proof 2 — Exact `0c` Right-of-Use (ROU) Asset Zero-Amortization Conservation (`rou_conservation_verified: True`):**
   - Initial ROU Asset is $R_0 = L_0 + \text{IDC} - \text{Incentives}$ (`$673,584.19 + $8,000.00 - $4,000.00 = $677,584.19` in golden demo).
   - For **Operating Leases** (ASC 842-20-25-6), monthly ROU amortization is the balance-sheet plug $A_t = E_{\text{SL},t} - I_t$ (so during free-rent abatement months when $P_t = 0$, the lease liability accretes by $I_t$ — `+$4,174.61` across Months 1–2 on `LSE-WH-01` — while the ROU asset declines by $E_{\text{SL},t} - I_t$, keeping net lease cost strictly flat).
   - For **Finance Leases** (ASC 842-20-25-5), ROU amortization is straight-line over the lease term ($A_t = R_0 / N$ with exact remainder distribution), recognized separately (`6420`) from front-loaded effective interest expense (`7010`).
   - Across both classifications, total amortization conserves initial ROU cost to exact `0c`:
     $$\sum_{t=1}^{N} A_t \;\equiv\; R_0, \qquad R_N \;\equiv\; 0\text{c}$$

3. **Proof 3 — Exact `0c` Operating Lease Straight-Line Expense Conservation (`straight_line_verified: True`):**
   - Total net undiscounted operating lease cost ($C_{\text{net}} = \sum_{t=1}^{N} P_t + \text{IDC} - \text{Incentives}$) is allocated evenly across all $N$ months — including `$0` free-rent abatement periods and stepped annual escalations — using exact integer-cent allocation (`divmod` remainder distribution) so zero pennies are created or lost:
     $$\sum_{t=1}^{N} E_{\text{SL},t} \;\equiv\; \sum_{t=1}^{N} P_t + \text{IDC} - \text{Incentives} \qquad (\text{0c drift})$$
   - Golden demo: `LSE-WH-01` recognizes `$11,752.49/mo` (`$423,089.60` total over 36m including Months 1–2 `$0` cash rent), and `LSE-HQ-02` recognizes `$8,583.34/mo` (`$206,000.00` over 24m) for Period-1 Operating Lease Expense **`$20,335.83`** (`$23,826.10` total portfolio expense vs. `$11,700.00` Period-1 cash outflow).

4. **Proof 4 — Exact `0c` ASC 842-20-50-6 Maturity Footnote Tie-Out (`maturity_tieout_verified: True`):**
   - Undiscounted lease payments are aggregated into statutory annual disclosure buckets (`Year 1`..`Year 5`, `Thereafter`) split by Operating vs. Finance leases. Deducting total imputed interest reconciles penny-for-penny to balance-sheet PV Lease Liabilities:
     $$\sum_{b \in \{\text{Y1..Y5, Thereafter}\}} M_b \;\equiv\; \text{CF}_{\text{undisc}}, \qquad \text{CF}_{\text{undisc}} - I_{\text{imputed}} \;\equiv\; L_0 \qquad (\text{0c drift})$$
   - Golden demo: `Year 1` `$260,400.00` + `Year 2` `$288,720.00` + `Year 3` `$191,169.60` `===` Total Undiscounted **`$740,289.60`** `-` Imputed Interest **`$66,705.41`** `===` PV Lease Liabilities **`$673,584.19`** (`0c` drift; Wtd Avg Term `32.58 mo` / `2.72 yr`, Wtd Avg IBR `6.52%`).

5. **Proof 5 — Exact `0c` Short-Term (`<= 12m`) & Long-Term (`> 12m`) Liability Split (`liability_split_verified: True`):**
   - Current lease liability ($L_{\text{ST}}$ = net liability reduction over the next 12 months) plus non-current lease liability ($L_{\text{LT}}$) conserves total balance-sheet Lease Liability to exact `0c` both at commencement and as of `report_month_index`:
     $$L_{\text{ST}} + L_{\text{LT}} \;\equiv\; L_{\text{total}} \qquad (\text{0c drift})$$
   - Golden demo: Commencement ST **`$222,291.41`** + LT **`$451,292.78`** `===` **`$673,584.19`** (`0c`); Period-1 Ending ST **`$235,843.50`** + LT **`$429,701.17`** `===` **`$665,544.67`** (`0c`).

6. **Proof 6 — Balanced CPA ASC 842 General Ledger (`journal_balanced: True`) & RFC-6962 `lease842_merkle_root`:**
   - Emits `14` CPA-ready double-entry journal lines spanning Initial Recognition (`1710`/`2710`/`1010` Operating ROU/Liability/Net IDC & `1720`/`2720` Finance ROU/Liability) and Period entries (`6410`/`2710`/`1715`/`1010` Operating & `7010`/`6420`/`2720`/`1725`/`1010` Finance), verifying **`$709,449.81` DR === `$709,449.81` CR** (`0c` drift), preserving verbatim `[lease842:...]` citations, and sealing under 7-leaf RFC-6962 SHA-256 `lease842_merkle_root` (`024b1da38e8b88ff7ef756e5ef6b133ba6023df2801f7e8041e7bacff5f77707`).

### 2. 5-Year CAPM/WACC DCF & Comparable Company Valuation Engine (`valuation-1.0`)

Every CAPM Cost of Equity calculation, WACC weighting, 5-year projection line, Unlevered Free Cash Flow (UFCF), Gordon Growth & Exit-Multiple Terminal Value, EV-to-Equity bridge, `5×5` sensitivity matrix cell, and 5-method Valuation Football Field range in `src/omni_one/packs/valuation_engine.py` executes deterministically in exact `Decimal` integer-cent math with zero LLM arithmetic. Before returning, the engine asserts **four institutional mathematical invariants** plus a 13-leaf RFC-6962 commitment:

1. **CAPM Cost of Equity & After-Tax WACC Derivation (`wacc_breakdown`):**
   $$K_e = R_f + \beta \cdot \text{ERP} + P_{\text{size}}, \qquad K_{d,\text{at}} = K_d (1 - \tau), \qquad \text{WACC} = w_E K_e + w_D K_{d,\text{at}} \quad (w_E + w_D \equiv 100\%)$$
   - Golden demo (`Omni-One Holdings Inc.`, `2026-12-31`, `TERMINAL_VALUE_HEAVY`): $K_e = 4.25\% + 1.25 \times 5.50\% + 2.50\% = \mathbf{13.625\%}$, $K_{d,\text{at}} = 8.0\% \times (1 - 0.25) = \mathbf{6.0\%}$, $\text{WACC} = 85\% \times 13.625\% + 15\% \times 6.0\% = \mathbf{12.48125\%}$ (`12.48%`), with explicit `wacc_override_pct` support for term-sheet benchmarking.

2. **Proof 1 — Exact `0c` 5-Year Unlevered Free Cash Flow Conservation (`ufcf_conservation_verified: True`):**
   - For every explicit projection year $t \in \{1, 2, 3, 4, 5\}$:
     $$\text{EBIT}_t \equiv \text{EBITDA}_t - \text{D\&A}_t, \qquad \text{NOPAT}_t \equiv \text{EBIT}_t - \text{Taxes}_t, \qquad \text{UFCF}_t \equiv \text{NOPAT}_t + \text{D\&A}_t - \text{CapEx}_t - \Delta\text{NWC}_t \quad (\text{0c drift})$$
   - Golden demo: LTM Revenue `$6,000,000.00` / LTM EBITDA `$1,200,000.00` (`20.0%` margin) / Y1 Revenue `$7,800,000.00` (`+30.0%` growth) -> **Rule of 40 = `50.00%`** (`rule_of_40_outperformer: True`, `+10.0%` upper-quartile multiple premium); Y1 UFCF = `$1,053,000 + $234,000 - $273,000 - $180,000 === $834,000.00` (`0c` drift), 5-year explicit `PV(UFCF)` = **`$5,824,426.34`**.

3. **Proof 2 — Exact `0c` Dual-Method DCF Enterprise Value Conservation (`dcf_conservation_verified: True`):**
   - Discounts each explicit UFCF using $DF_t = (1 + \text{WACC})^{-t}$, verifies $\text{PV}_{\text{explicit}} \equiv \sum_{t=1}^{5} \text{PV}(\text{UFCF}_t)$, and computes dual Terminal Values — **Gordon Growth Perpetuity** ($g = 3.0\% < \text{WACC}$) and **Exit EBITDA Multiple** ($9.0\times \text{Y5 EBITDA}$) — asserting exact `0c` additivity for both methods plus Blended DCF EV:
     $$\text{TV}_{\text{Gordon}} = \frac{\text{UFCF}_5 (1 + g)}{\text{WACC} - g}, \qquad \text{EV}_{\text{Gordon}} \equiv \text{PV}_{\text{explicit}} + \text{PV}(\text{TV}_{\text{Gordon}})$$
     $$\text{TV}_{\text{Exit}} = M_{\text{EBITDA}} \cdot \text{EBITDA}_5, \qquad \text{EV}_{\text{Exit}} \equiv \text{PV}_{\text{explicit}} + \text{PV}(\text{TV}_{\text{Exit}})$$
   - Golden demo: Gordon Growth EV = `$5,824,426.34 + $16,414,808.10 ===` **`$22,239,234.44`** (`73.81%` TV share); Exit-Multiple EV = `$5,824,426.34 + $21,091,214.84 ===` **`$26,915,641.18`** (`78.36%` TV share); Blended DCF EV = **`$24,577,437.81`** (`76.30%` TV share, triggering `TERMINAL_VALUE_DOMINANCE` governance alert).

4. **Proof 3 — Exact `0c` Enterprise Value to Equity Value Bridge (`ev_bridge_verified: True`):**
   - Bridges Enterprise Value cleanly to Implied Equity Value and Implied Share Price (`17,014,513` fully diluted shares matching Omni-One's Cap Table engine) to exact `0c` across all DCF methods and all 5 Football Field rows:
     $$\text{Net Debt} \equiv \text{Total Debt} - \text{Cash}, \qquad \text{Equity Value} \equiv \text{EV} - \text{Net Debt} \equiv \text{EV} + \text{Cash} - \text{Total Debt} \quad (\text{0c drift})$$
   - Golden demo: `$1,180,000.00` Total Debt `- $1,450,000.00` Cash `=== -$270,000.00` Net Cash (`+$270,000.00` bridge uplift) -> Blended Equity Value **`$24,847,437.81`** (**`$1.4604/sh`**; Gordon `$22,509,234.44` / `$1.3229/sh`; Exit Multiple `$27,185,641.18` / `$1.5978/sh`).
   - Triangulates across a **5-method Valuation Football Field** (`DCF Gordon Growth`, `DCF Exit Multiple`, `EV / LTM Revenue`, `EV / LTM EBITDA`, and `SDE Multiple`) emitting a `60% DCF / 40% Comps` recommended EV range of **`$16,581,621.66–$23,499,997.71`**.

5. **Proof 4 — Strict `5×5` WACC × Terminal Growth Monotonicity (`sensitivity_monotonicity_verified: True`) & RFC-6962 `valuation_merkle_root`:**
   - Evaluates a `5×5` grid spanning five ascending WACC levels (`10.48125%` to `14.48125%` in `+100 bps` steps) and five ascending terminal growth rates (`2.0%` to `4.0%` in `+50 bps` steps) with strict domain guard $g_{\max} < w_{\min}$. Asserts strict partial-derivative monotonicity on every row and column:
     $$\forall i,j:\quad \text{EV}(w_{i+1}, g_j) < \text{EV}(w_i, g_j) \quad \left(\frac{\partial\,\text{EV}}{\partial\,\text{WACC}} < 0\right), \qquad \text{EV}(w_i, g_{j+1}) > \text{EV}(w_i, g_j) \quad \left(\frac{\partial\,\text{EV}}{\partial\,g} > 0\right)$$
   - Golden demo center cell `[2][2] === $22,239,234.44` (`ev_gordon_cents`), WACC sensitivity `11.98% EV / 100 bps WACC`, sealed under 13-leaf RFC-6962 SHA-256 `valuation_merkle_root` (`50241a2b768467154e9667af693b409d606e4ea61ede70ff3a7c5e2954b3f514`).

### 3. Architectural Boundaries & Full v4.1.0 8-Surface Parity — 62 MCP Tools · 5,004+ Proofs · 9 Live Zero-CDN Studios (`#valuation-studio`)

Following [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), and [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md) through [ADR-0021](./0021-v40-tax-provision-and-board-pack-orchestrator.md):

- **Zero mutation of `build_daily_close()` or frozen OpenAPI snapshot:** Both `lease_accounting.py` and `valuation_engine.py` ship strictly as additive pure sidecar modules (`copy.deepcopy` defensive isolation). They never modify `seller_close.py`, golden Seed-42 KPIs (`GMV $274.00`, `true_profit $169.09`), VCP v1 daily-close digests, or the immutable pinned OpenAPI 1.1.0 generated snapshot (`sdks/gen/`).
- **9th Live Zero-CDN Browser Studio (`#valuation-studio`):** Showcase Edition 4.1 (`web/index.html`) launches an interactive **Live 5-Year DCF, WACC & Comps Valuation Football Field Studio (`#valuation-studio`)** directly alongside `#board-studio`, `#treasury-studio`, `#debt-studio`, `#captable-studio`, `#vcp-studio`, `#nexus-studio`, `#runway-studio`, and `#poas-studio` — letting founders, CFOs, and investors tune WACC, terminal growth, exit EBITDA multiples, and net debt live in-browser with real-time `5×5` sensitivity heatmaps, EV-to-Equity waterfall bridges, and 5-method Valuation Football Field bars using zero external CDN assets.

| Surface | Modules / Entrypoints | v4.1.0 Parity Addition |
|---|---|---|
| **MCP v4.1 (`62 tools · 41 URIs · 4 prompts`)** | `src/omni_one/mcp_server.py` -> `src/omni_one/mcp/{tools,resources,prompts}.py` | ASC 842 / IFRS 16 Lease Accounting (`lease842-1.0`) & 5-Year DCF/Comps Valuation (`valuation-1.0`) MCP tools and read-only URI resources (`62 tools · 41 URIs · 4 prompts`) |
| **CLI (`42` CLI tabs)** | `src/omni_one/cli.py` -> `src/omni_one/cli_commands/sidecars.py` | Deterministic JSON / Markdown / Terminal commands `omni-one lease-accounting` and `omni-one valuation` expanding the CLI to `42` tabs |
| **REST API (`49` TS endpoints)** | `src/omni_one/api/ops.py` -> `src/omni_one/api/routes/seller_sidecars.py` | `POST /api/v1/seller/lease-accounting` & `POST /api/v1/seller/valuation` |
| **Python SDK** | `src/omni_one/client.py` -> `src/omni_one/sdk/` | Local + HTTP bit-for-bit parity methods `audit_leases()` and `run_valuation()` |
| **TypeScript SDK (`@omni-one/sdk-ts` v4.1.0)** | `sdks/ts/package.json`, `sdks/ts/src/{index,close}.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` | Zero-dependency fetch client: `SDK_VERSION = "4.1.0"`, `49` `ENDPOINTS` (`sellerLeaseAccounting`, `sellerValuation`), 12 strongly typed v4.1 interfaces (`LeaseAccountingRequest`, `LeasePortfolioSummary`, `LeaseScheduleSummary`, `LeaseMaturityBucket`, `LeaseJournalEntry`, `LeaseAccountingResponse`, `ValuationRequest`, `ValuationWaccBreakdown`, `ValuationYearProjection`, `ValuationDcfSummary`, `ValuationFootballFieldRow`, `ValuationResponse`), `auditLeases()`, `runValuation()` (`432` offline smoke checks) |
| **44-Engine Benchmarks** | `benchmarks/bench_suite.py`, `docs/BENCHMARKS.md` | Deterministic micro-benchmark coverage across **44** Seller OS & corporate-finance engines including `lease_accounting` and `valuation_engine` |
| **5,004+ Algebraic Property Proofs Milestone** | `tests/unit/test_property_invariants*.py` | Crosses **5,004+ seedable stdlib-only algebraic property proofs**, proving all 6 exact `0c` ASC 842 lease conservation invariants plus exact `0c` UFCF, Gordon & Exit-Multiple EV conservation, exact EV-to-Equity bridge, and strict `5×5` WACC × Growth monotonicity |
| **9 Live Zero-CDN Studios (`#valuation-studio`)** | `web/index.html` | Launches our **9th live zero-CDN browser studio** — **Live 5-Year DCF, WACC & Comps Valuation Studio (`#valuation-studio`)** alongside `#board-studio`, `#treasury-studio`, `#debt-studio`, `#captable-studio`, `#vcp-studio`, `#nexus-studio`, `#runway-studio`, and `#poas-studio` |

### Architecture Comparison Summary

| Criterion | Enterprise Lease & Valuation Suites (LeaseQuery / Visual Lease / Carta 409A / FactSet) | Manual Excel Lease & DCF Models | **Pure Local-First Exact-Decimal Engines + Merkle Commitments (Chosen)** |
|---|---|---|---|
| Cost & data sovereignty | `$15,000–$100,000+/yr` SaaS subscriptions + cloud custody of leases, forecasts & cap structure | Free, high risk of circular-reference, ROU-plug, or formula-drag bugs | **`$0`, 100% local/offline, stdlib-only, zero external runtime dependencies** |
| ASC 842 / IFRS 16 lease accounting | Proprietary SaaS schedules; opaque amortization plugins disconnected from ERP/GL | Broken free-rent straight-line plugs, non-zero payoff pennies, unlinked 5-year maturity footnotes | **6 exact `0c` conservation proofs (`liability_conservation_verified`, `rou_conservation_verified`, `straight_line_verified`, `maturity_tieout_verified`, `liability_split_verified`, `journal_balanced`) + 7-leaf RFC-6962 `lease842_merkle_root`** |
| 5-Year CAPM/WACC DCF & Comps Football Field | Black-box valuation memos or `$25k+` advisory decks with static screenshots | Fragile Data Tables, inconsistent EV-to-Equity bridges, unverified UFCF signs | **Exact `0c` UFCF (`ufcf_conservation_verified`), dual Gordon & Exit-Multiple EV (`dcf_conservation_verified`), exact EV-to-Equity bridge (`ev_bridge_verified`), strict `5×5` WACC × Growth monotonicity (`sensitivity_monotonicity_verified`), Rule of 40 (`50.0%`), 5-method Football Field & 13-leaf RFC-6962 `valuation_merkle_root`** |
| Cross-surface & browser delivery | Separate lease-compliance & valuation-advisory silos | Disconnected `.xlsx` tabs and PDF decks | **Single deterministic contract across MCP v4.1 (`62 tools · 41 URIs · 4 prompts`), CLI (`42` tabs), REST (`49` TS EP), Python SDK, `@omni-one/sdk-ts` v4.1.0 (`432` checks), `44` Benchmarks, `5,004+` Property Proofs & 9 Live Zero-CDN Studios (`#valuation-studio`)** |

---

## Consequences

### Positive
- **Audit-ready ASC 842 / IFRS 16 lease balance sheet & footnotes at `$0`:** Private companies capitalize operating and finance leases locally with exact `0c` liability zero-payoff (`$673,584.19 -> 0c`), exact `0c` ROU asset zero-amortization (`$677,584.19 -> 0c`), exact `0c` free-rent abatement & rent-escalation straight-line operating lease cost conservation, exact `0c` ASC 842-20-50-6 maturity footnote tie-out (`$740,289.60 - $66,705.41 === $673,584.19`), exact ST (`$222,291.41`) / LT (`$451,292.78`) balance-sheet classification, and balanced `14`-line double-entry CPA ASC 842 GL entries (`$709,449.81` DR === CR) sealed under `lease842_merkle_root`.
- **Transparent institutional DCF & Comps valuation in milliseconds:** Founders, CFOs, and boards derive transparent CAPM/WACC discount rates (`12.48125%`), exact `0c` 5-year UFCF waterfalls (`$5,824,426.34` PV), dual-method Gordon Growth (`$22.24M`) & Exit-Multiple (`$26.92M`) Enterprise Values (`$24.58M` Blended EV), exact net-cash EV-to-Equity bridges (`$24.85M` / `$1.4604/sh`), Rule of 40 diagnostics (`50.00%`), strictly monotonic `5×5` WACC × Growth sensitivity matrices, and 5-method Valuation Football Fields (`$16.58M–$23.50M` recommended range) sealed under `valuation_merkle_root`.
- **v4.1.0 Platform Milestones:** Crosses the **5,004+ Algebraic Property Proofs Milestone** alongside **62 MCP tools (`41 URIs · 4 prompts`)**, **`42` CLI tabs**, **`49` TypeScript SDK endpoints (`432` offline checks)**, **`44`-engine benchmarks**, and **9 Live Zero-CDN Browser Studios (`#valuation-studio`)**.
- **Zero regression on prior contracts:** Both v4.1.0 engines ship strictly as additive pure sidecars ([ADR-0002](./0002-pure-sidecar-contract-stability.md)); `build_daily_close()`, golden Seed-42 KPIs (`GMV $274.00`, `true_profit $169.09`), VCP v1 digests, and the immutable pinned OpenAPI 1.1.0 generated snapshot (`sdks/gen/`) remain bit-for-bit untouched.

### Trade-offs & Mitigations
- **Complex lease modifications, remeasurements & variable index-linked rents (ASC 842-10-25-8 / IFRS 16):** Real-world lease portfolios occasionally undergo mid-term scope contractions, renewal option re-assessments, or CPI-indexed variable rent resets. *Mitigation:* `lease_accounting.py` models deterministic fixed schedules, free-rent abatements, annual escalations, initial direct costs, and lease incentives with full per-month audit transparency; mid-term modifications can be evaluated cleanly as a new remeasurement schedule from the modification effective date with updated remaining term and IBR.
- **DCF terminal-value sensitivity & WACC > g domain boundary:** When terminal growth $g$ approaches WACC, the Gordon Growth denominator $(\text{WACC} - g)$ amplifies sensitivity and becomes undefined for $g \ge \text{WACC}$. *Mitigation:* `valuation_engine.py` enforces strict domain clamping and validation ($g < \text{WACC}$ across both base inputs and every cell of the `5×5` sensitivity grid), always pairs Gordon Growth with an independent Exit EBITDA Multiple cross-check, flags `TERMINAL_VALUE_DOMINANCE` when terminal value exceeds `75%` of Blended EV and `WACC_SENSITIVITY_HIGH` when `±100 bps` WACC moves EV by `>10%`, and triangulates DCF against Market Comps (`EV/Rev`, `EV/EBITDA`, `SDE`) in the Football Field.
- **Private-company marketability & illiquidity discounts:** Public-comp multiples and CAPM betas reflect liquid public equities rather than illiquid private shares. *Mitigation:* `ValuationWaccBreakdown` explicitly exposes `size_premium_pct` (and `wacc_override_pct`) alongside public peer and owner-operator `SDE Multiple` ranges so CFOs and valuation specialists can document private-company risk adjustments transparently without hidden fudge factors.

---

## Verification

| Invariant | Source Location | Enforcing Tests / Checks |
|---|---|---|
| All 6 exact `0c` ASC 842 / IFRS 16 lease conservation proofs (`liability_conservation_verified`, `rou_conservation_verified`, `straight_line_verified`, `maturity_tieout_verified`, `liability_split_verified`, `journal_balanced`) + 7-leaf RFC-6962 `lease842_merkle_root` | `src/omni_one/packs/lease_accounting.py`, `sdks/ts/src/index.ts` | `tests/unit/test_lease_accounting.py`, `tests/unit/test_property_invariants*.py`, `node sdks/ts/tests/run.mjs` |
| All 4 institutional 5-year DCF & Comps valuation proofs (`ufcf_conservation_verified`, `dcf_conservation_verified`, `ev_bridge_verified`, strict `5×5` `sensitivity_monotonicity_verified`) + Rule of 40, 5-method Football Field & 13-leaf RFC-6962 `valuation_merkle_root` | `src/omni_one/packs/valuation_engine.py`, `sdks/ts/src/index.ts` | `tests/unit/test_valuation_engine.py`, `tests/unit/test_property_invariants*.py`, `node sdks/ts/tests/run.mjs` |
| `@omni-one/sdk-ts` v4.1.0 parity (`SDK_VERSION === "4.1.0"`, `49` endpoints, 12 new v4.1 interfaces in `index.ts` & `close.ts`, zero runtime deps, `auditLeases()`, `runValuation()`, 429 retry, 400 fail-fast, native TS import, `432` offline checks) | `sdks/ts/package.json`, `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` | `node --check sdks/ts/src/index.ts && node --check sdks/ts/src/close.ts`, `make sdk-check`, `pytest tests/unit/test_sdk_contract.py` |
| Generated OpenAPI 1.1.0 snapshot & TS generated client stability (untouched) | `sdks/gen/openapi_snapshot.json`, `sdks/gen/typescript/client_generated.ts` | `node sdks/gen/typescript/tests/contract.mjs`, `python3 sdks/gen/regen.py` |
| Full v4.1.0 8-surface parity (MCP v4.1 `62 tools · 41 URIs · 4 prompts`, CLI `42` tabs, REST `49` TS endpoints, Python SDK, `44`-engine benchmarks, **5,004+ algebraic property proofs**, 9 Live Zero-CDN Studios including `#valuation-studio`) | `src/omni_one/mcp/`, `src/omni_one/cli_commands/`, `src/omni_one/api/routes/`, `src/omni_one/sdk/`, `benchmarks/bench_suite.py`, `web/index.html` | Python MCP/API/CLI/SDK/property suites, `benchmarks/bench_suite.py` |
| ADR-0022 registration & relative Markdown link integrity | `docs/adr/0022-asc842-lease-accounting-and-dcf-valuation.md`, `docs/adr/README.md` | `python3 scripts/check_docs_links.py` |

```bash
node --check sdks/ts/src/index.ts && node --check sdks/ts/src/close.ts
make sdk-check
python3 scripts/check_docs_links.py
PYTHONPATH=src python3 -m pytest tests/unit/test_sdk_contract.py -v
```
