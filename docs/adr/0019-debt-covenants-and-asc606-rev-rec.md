# ADR-0019: Debt Schedule, Covenant Compliance & SOFR Rate-Shock Stress + ASC 606 Revenue Recognition & Deferred Revenue Waterfall Architecture

- **Status:** Accepted (Omni-One v3.8)
- **Date:** 2026-12-07
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0001](./0001-zero-llm-arithmetic.md), [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md), [ADR-0005](./0005-self-verifying-audit-packets.md), [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md), [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md), [ADR-0014](./0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md), [ADR-0018](./0018-cap-table-and-intercompany-consolidation.md)

---

## Status

**Accepted (Omni-One v3.8)** — Establishes two pure deterministic treasury-debt and GAAP revenue-recognition sidecar engines — **Debt Schedule, Bank Covenant Compliance & SOFR Rate-Shock Stress Engine (`debt-1.0`)** and **ASC 606 Revenue Recognition & Deferred Revenue Waterfall Engine (`revrec-1.0`)** — engineered with exact integer-cent `Decimal` (`ROUND_HALF_UP`) and rational `fractions.Fraction` arithmetic (`0c` conservation drift), penny-exact final-payment amortization payoff to `0c`, RBF hidden effective APR exposure, 5-covenant bank credit-agreement monitoring (`DSCR`, `FCCR`, `Leverage Ratio`, `Min Liquidity`, `Current Ratio`) with exact headroom & EBITDA cushion, `+0 / +100 / +200 / +300 bps` SOFR rate-shock stress testing, ASC 606 Step 4 Hamilton Largest-Remainder Standalone Selling Price (SSP) allocation, exact `0c` ratable / point-in-time / milestone / gift-card breakage recognition schedules, exact deferred revenue rollforward conservation (`Beg + Bill - CM - Rec == End`), exact Short-Term (`<= 12 mo`) vs Long-Term (`> 12 mo`) liability splits, balanced CPA double-entry GL journals (`debits == credits`), RFC-6962 SHA-256 Merkle commitments, zero LLM arithmetic, zero external runtime dependencies, and full parity across all eight v3.8 ecosystem delivery surfaces:

1. **MCP v3.8 Surface (`56 tools · 35 URIs · 4 prompts`):** `src/omni_one/mcp_server.py` -> `src/omni_one/mcp/` (`tools.py`, `resources.py`, `prompts.py`).
2. **CLI Surface (`debt-covenants`, `rev-rec`):** `src/omni_one/cli.py` -> `src/omni_one/cli_commands/sidecars.py`.
3. **REST API Surface:** `src/omni_one/api/ops.py` -> `src/omni_one/api/routes/seller_sidecars.py` (`POST /api/v1/seller/debt-covenants`, `POST /api/v1/seller/rev-rec`).
4. **Python SDK Surface:** `src/omni_one/client.py` -> `src/omni_one/sdk/` (bit-for-bit local + HTTP parity).
5. **TypeScript SDK (`@omni-one/sdk-ts` v3.8.0):** `sdks/ts/package.json`, `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` (`43` endpoints, `auditDebtCovenants()`, `runRevRecWaterfall()`, 13 strongly typed interfaces, zero runtime dependencies, `330+` offline smoke checks).
6. **38-Engine Benchmark Suite:** `benchmarks/bench_suite.py` & `docs/BENCHMARKS.md` (deterministic latency, throughput, and exact conservation invariants across all 38 Seller OS engines).
7. **4,124+ Algebraic Property Proofs:** `tests/unit/test_property_invariants*.py` (seedable stdlib-only algebraic conservation proofs covering penny-exact `0c` final-payment debt amortization, exact debt-service conservation, monotonic SOFR rate-shock stress, ASC 606 Step 4 Hamilton SSP conservation, `0c` recognition schedules, rollforward identity `Beg + Bill - CM - Rec == End`, ST/LT deferred split conservation, and balanced CPA GL entries).
8. **Showcase Edition 3.8 — 6th Live Zero-CDN Browser Studio (`#debt-studio` + `#captable-studio` + `#vcp-studio` + `#nexus-studio` + `#runway-studio` + `#poas-studio`):** `web/index.html` (offline-capable zero-CDN interactive Showcase featuring our 6th live zero-CDN browser studio — the **Live Debt Covenant & SOFR Rate-Shock Studio (`#debt-studio`)** — right alongside `#captable-studio`, `#vcp-studio`, `#nexus-studio`, `#runway-studio`, and `#poas-studio`).

---

## Context

By v3.7, Omni-One's Quad-Facade Seller OS ([ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md) through [ADR-0018](./0018-cap-table-and-intercompany-consolidation.md)) delivered GAAP 3-statement financial packs ([ADR-0014](./0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md)), startup cap table / SAFE / exit waterfall modeling, and multi-entity ASC 830 / ASC 810 intercompany consolidation ([ADR-0018](./0018-cap-table-and-intercompany-consolidation.md)). Yet scaling commerce, SaaS-enabled, and omnichannel operators borrowing bank credit or selling multi-element subscriptions, prepaid bundles, and gift cards still face two severe existential audit and solvency traps:

1. **Bank Credit Agreement Technical Default & The Hidden RBF Effective-APR Trap:**
   - Operators carrying an SBA 7(a) floating-rate term loan, a senior SOFR-indexed revolving line of credit, an equipment note, and a short-term Merchant Cash Advance / Revenue-Based Financing (RBF) facility routinely stumble into **technical default** even while growing top-line revenue, driven by four compounding modeling blind spots:
     1. *Silent covenant cliff breaches (`DSCR`, `FCCR`, `Leverage Ratio`, `Min Liquidity`, `Current Ratio`):* Credit agreements typically test quarterly Debt Service Coverage Ratio (`DSCR >= 1.25x`), Fixed Charge Coverage Ratio (`FCCR >= 1.15x`), Senior Leverage (`Debt / EBITDA <= 2.50x`), Minimum Unrestricted Cash, and Current Ratio (`>= 1.20x`). Missing a single covenant by `0.02x` triggers default interest step-ups (`+300–500 bps`), lockbox cash sweeps, or loan acceleration — yet founders rarely know their exact **EBITDA cushion** in dollars before quarter-end closes.
     2. *Floating-rate SOFR rate-shock vulnerability:* A `+200` or `+300 bps` SOFR move on floating-rate SBA / revolver balances immediately expands annual debt service and pushes a thin `1.27x` DSCR below the `1.25x` covenant floor. Static Excel amortization tabs fail to stress all floating facilities simultaneously across `+0 / +100 / +200 / +300 bps` shocks.
     3. *Hidden RBF / MCA factor-fee APR traps:* Short-duration RBF / merchant cash advances quote seemingly modest flat factor rates (e.g., `1.18x` factor fee over 4–6 months — "only 18% cost of capital") whose **true annualized effective APR** exceeds `50%–85%+` because principal amortizes rapidly every month, quietly crushing DSCR and cash flow.
     4. *Float-drifting amortization tables & unbalanced debt-service GL entries:* IEEE-754 floating-point PMT formulas leave `$0.04` or `-$0.11` orphan balances at loan maturity instead of absorbing final-period penny rounding cleanly into the final principal payment, causing debt schedules and balance-sheet notes payable to drift apart during CPA review.

2. **ASC 606 Multi-Element SSP Allocation, Deferred Revenue Rollforward Drift & ST/LT Liability Audit Pain:**
   - Under **FASB ASC 606 (*Revenue from Contracts with Customers*)**, cash collected upfront is **not** revenue. Multi-element commerce and B2B subscriptions (annual/multi-year software + point-in-time onboarding + custom integration milestones + holiday gift cards) fail CPA close audits on four recurring fronts:
     1. *Broken Step 4 Standalone Selling Price (SSP) allocations:* When a bundled contract sells at a discount relative to combined SSPs (e.g., `$10,000.00` transaction price across obligations with `$12,000.00` total SSP, or 3-way splits producing repeating decimals like `$3,333.333...`), naive per-obligation rounding drops or invents pennies so `sum(allocated_obligations) != transaction_price`, failing audit tie-out before recognition even starts.
     2. *Multi-pattern recognition drift & unmodeled gift-card breakage:* Operators mix ratable over-time SaaS subscriptions, point-in-time onboarding/hardware deliveries, acceptance milestones, and gift-card / store-credit pools (which require proportional breakage recognition under ASC 606-10-55-46 rather than sitting indefinitely as phantom liabilities). Ad-hoc spreadsheets routinely leave residual pennies after the final service month.
     3. *Broken deferred-revenue rollforward & missing credit-memo integration:* Auditors test the exact rollforward waterfall `Beginning Deferred + Gross Billings - Credit Memos - Recognized Revenue == Ending Deferred` across every reporting period. Manual spreadsheets disconnect credit memos from deferred revenue and break period-to-period continuity (`Ending[t] != Beginning[t+1]`).
     4. *Missing Short-Term (`<= 12 mo`) vs. Long-Term (`> 12 mo`) deferred revenue reclassification:* GAAP requires splitting ending contract liabilities on the Balance Sheet between **Current (Short-Term) Deferred Revenue** (recognizable within the next 12 months) and **Non-Current (Long-Term) Deferred Revenue** (recognizable beyond 12 months). Failing to separate multi-year contracts overstates Current Liabilities and artificially depresses the borrower's **Current Ratio** — directly risking bank covenant breaches!

---

## Decision

Omni-One v3.8 introduces two pure, stdlib-only deterministic sidecar engines governed by [ADR-0001](./0001-zero-llm-arithmetic.md) (Zero-LLM Arithmetic), [ADR-0002](./0002-pure-sidecar-contract-stability.md) (Pure-Sidecar Isolation), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md) (RFC-6962 / RFC-8785 Merkle Commitments), and [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md) (Exact Integer Minor Units & Hamilton Largest-Remainder Apportionment), delivered with full Quad-Facade parity across MCP v3.8 (`56 tools · 35 URIs · 4 prompts`), CLI (`debt-covenants`, `rev-rec`), REST API, Python SDK, `@omni-one/sdk-ts` v3.8.0 (`43 endpoints`, `330+` offline smoke checks), 38-engine benchmarks, **4,124+ algebraic property proofs**, and Showcase Edition 3.8 featuring our **6th live zero-CDN browser studio — the Live Debt Covenant & SOFR Rate-Shock Studio (`#debt-studio`)**.

```text
  Debt Facilities (SBA, Term, Revolver, RBF) + Financials         Multi-Element Contracts, Billings, Credit Memos & Gift Cards
  (Balances, Spreads, Factor Rates, EBITDA, Covenants)            (Ratable, Point-in-Time, Milestone, Breakage + SSPs)
                         │                                                                │
                         ▼  Exact Decimal (ROUND_HALF_UP)                                 ▼  Exact Fraction + Integer Cents
  ┌────────────────────────────────────────────────────────┐    ┌─────────────────────────────────────────────────────────┐
  │  Debt Schedule, Covenant & SOFR Rate-Shock Engine      │    │  ASC 606 Revenue Recognition & Deferred Rev Waterfall   │
  │  (src/omni_one/packs/debt_covenants.py)                │    │  (src/omni_one/packs/rev_rec.py)                        │
  │  ├── Schema: debt-1.0                                  │    │  ├── Schema: revrec-1.0                                 │
  │  ├── Penny-Exact Final-Payment Amortization (0c):      │    │  ├── Step 4 Hamilton Largest-Remainder SSP (0c):        │
  │  │   • sum(principal_t) == current_balance             │    │  │   • sum(allocated_k) == transaction_price            │
  │  │   • final_ending_balance_cents === 0                │    │  ├── 4 Exact 0c Recognition Patterns:                   │
  │  │   • RBF true annualized effective APR exposure      │    │  │   • Ratable (final-mo remainder), Point-in-Time,     │
  │  ├── 5-Covenant Monitor + EBITDA Cushion:              │    │  │     Milestone, Gift-Card Proportional Breakage       │
  │  │   • DSCR, FCCR, Leverage, Min Liquidity, Current    │    │  ├── Exact Deferred Revenue Rollforward (0c):           │
  │  ├── SOFR Stress Matrix (+0/+100/+200/+300 bps):       │    │  │   • Beg + Bill - CM - Rec === End (every period)     │
  │  │   • Incremental interest, stressed DSCR/FCCR/breach │    │  ├── Exact ST (<=12m) / LT (>12m) Liability Split (0c): │
  │  ├── Balanced CPA Debt-Service GL (DR == CR, 0c)       │    │  │   • ST_Deferred + LT_Deferred === Ending_Deferred    │
  │  └── RFC-6962 `debt_merkle_root` (SHA-256)             │    │  ├── Balanced CPA ASC 606 GL (DR == CR, 0c)             │
  │                                                        │    │  └── RFC-6962 `revrec_merkle_root` (SHA-256)            │
  └──────────────────────────┬─────────────────────────────┘    └───────────────────────────┬─────────────────────────────┘
                             │                                                              │
                             └──────────────────────────────┬───────────────────────────────┘
                                                            ▼
               ┌────────────────────────────────────────────────────────────────────────────────────────┐
               │           Full v3.8 Quad-Facade & 8-Surface Parity + 6th Zero-CDN Studio               │
               │  • MCP v3.8 (56 tools · 35 URIs · 4 prompts)    • @omni-one/sdk-ts v3.8.0 (43 EP)      │
               │  • CLI (`omni-one debt-covenants`, `rev-rec`)   • 38-Engine Benchmarks                 │
               │  • REST (`/seller/debt-covenants`, `/rev-rec`)  • 4,124+ Algebraic Property Proofs     │
               │  • Python SDK (local + HTTP bit-for-bit parity) • Showcase 3.8 (#debt-studio +         │
               │                                                   #captable + #vcp + #nexus +          │
               │                                                   #runway + #poas)                     │
               └────────────────────────────────────────────────────────────────────────────────────────┘
```

### 1. Debt Schedule, Bank Covenant Monitor & SOFR Rate-Shock Stress Engine (`debt-1.0`)

Every principal balance, interest accrual, payment schedule row, factor fee, covenant headroom metric, EBITDA cushion, rate-shock scenario, and GL journal entry in `src/omni_one/packs/debt_covenants.py` executes strictly in exact integer cents via `decimal.Decimal` (`ROUND_HALF_UP`), rejecting `bool`, `NaN`, `±Inf`, negative principals, or invalid maturities. Before returning, the engine asserts three conservation invariants plus an RFC-6962 cryptographic root:

1. **Penny-Exact Final-Payment Amortization Payoff (`amortization_conservation_verified: True`):**
   - For every amortizing facility $f$ (`TERM_LOAN`, `RBF`, `EQUIPMENT_LEASE`) with opening principal $B_{f,0} \in \mathbb{Z}_{\ge 0}$ cents, monthly rate $r_f = \text{APR}_f / 12$, and remaining term $N_f \in \mathbb{Z}_{>0}$ months:
     - For periods $t = 1, \dots, N_f - 1$:
       $$I_{f,t} = \text{round\_half\_up}(B_{f,t-1} \cdot r_f), \qquad P_{f,t} = \min\!\big(B_{f,t-1},\; \text{PMT}_f - I_{f,t}\big), \qquad B_{f,t} = B_{f,t-1} - P_{f,t}$$
     - On the final period $t = N_f$, exact final-payment true-up absorbs any cumulative sub-penny rounding into the final principal payment:
       $$P_{f,N_f} = B_{f,N_f - 1}, \qquad \text{Payment}_{f,N_f} = P_{f,N_f} + I_{f,N_f} + F_{f,N_f}, \qquad B_{f,N_f} \;\equiv\; 0$$
     - Unconditional penny-exact payoff conservation is verified per facility and across the portfolio:
       $$\sum_{t=1}^{N_f} P_{f,t} \;\equiv\; B_{f,0}, \qquad B_{f,N_f} \;\equiv\; 0, \qquad \sum_{t=1}^{N_f} \big(P_{f,t} + I_{f,t} + F_{f,t}\big) \;\equiv\; \text{total\_payback\_cents}_f$$
   - For RBF / MCA factor-fee advances (`factor_rate` $F > 1$ over $M$ months), the engine explicitly computes both **true annualized nominal APR** (`effective_apr_pct`) and **compounded Effective Annual Rate** (`effective_ear_pct`), raising `HIGH_EFFECTIVE_APR_RBF` whenever hidden effective APR breaches high-cost capital thresholds. In the golden demo (`our shop`, `2026-Q4`), `RBF-01` (Shopify Capital Revenue-Based Advance, `$150,000.00` principal, `1.13x` factor rate = `$19,500.00` fee over 7 months) exposes a hidden **`40.62%` nominal APR (`49.10%` compounded EAR)** alongside `TERM-01` (`$600,000.00` SBA 7(a) @ `8.50%`, 36 mo -> `$0.00`), `REV-01` (`$310,000.00` drawn floating SOFR + `325 bps` revolver, `$110,000.00` borrowing-base availability, `8.31%` effective APR incl. undrawn commitment fee), and `LEASE-01` (`$120,000.00` ASC 842 warehouse lease @ `6.00%`, 24 mo -> `$0.00`).

2. **Exact Debt-Service Conservation (`debt_service_conservation_verified: True`):**
   - For every facility $f$ and for the portfolio roll-up:
     $$\text{annual\_principal\_cents}_f + \text{annual\_interest\_cents}_f + \text{annual\_fees\_cents}_f \;\equiv\; \text{annual\_debt\_service\_cents}_f$$
     $$\sum_f \text{opening\_principal\_cents}_f \;\equiv\; \text{total\_debt\_cents}, \qquad \sum_f \text{annual\_debt\_service\_cents}_f \;\equiv\; \text{annual\_debt\_service\_cents} \qquad (\text{0c drift})$$
   - In the golden demo: Total Debt `$1,180,000.00` (`$310,000.00` floating `26.27%` + `$870,000.00` fixed), NTM Annual Debt Service `$486,357.88` === `$391,523.80` Principal + `$74,384.08` Interest + `$20,450.00` Fees (`0c` drift).

3. **5-Covenant Compliance Engine, Headroom, EBITDA Cushion & `+0 / +100 / +200 / +300 bps` SOFR Rate-Shock Matrix:**
   - Evaluates all five canonical bank credit-agreement covenants (`DSCR`, `FCCR`, `LEVERAGE_RATIO`, `MIN_LIQUIDITY`, `CURRENT_RATIO`) deterministically with portfolio statuses `COMPLIANT`, `COVENANT_WATCH`, or `COVENANT_BREACH`:
     - **DSCR (`>= 1.25x`):** $\text{DSCR} = \text{EBITDA}_{\text{LTM}} / \text{AnnualDebtService}$, with exact dollar EBITDA cushion $\text{EBITDA}_{\text{LTM}} - \text{threshold} \cdot \text{AnnualDebtService}$ (golden demo: `0.99x` `BREACH`, binding EBITDA cushion `-$127,947.35`).
     - **FCCR (`>= 1.15x`):** $(\text{EBITDA}_{\text{LTM}} - \text{CapEx} - \text{CashTaxes}) / \text{AnnualDebtService}$ (golden demo: `$405,000 / $486,357.88 = 0.83x` `BREACH`).
     - **Leverage Ratio (`<= 3.50x`):** $\text{TotalDebt} / \text{EBITDA}_{\text{LTM}}$ (golden demo: `2.46x` `PASS`, `+1.04x` headroom).
     - **Minimum Liquidity (`>= $200,000.00`):** $\text{UnrestrictedCash}$ (golden demo: `$245,000.00` `PASS`, `+$45,000.00` headroom).
     - **Current Ratio (`>= 1.20x`):** $\text{CurrentAssets} / \text{CurrentLiabilities}$ (golden demo: `$610,000 / $420,000 = 1.45x` `PASS`, `+0.25x` headroom).
   - Re-prices every floating-rate facility simultaneously across $\Delta \text{SOFR} \in \{+0, +100, +200, +300\}\text{ bps}$ (plus any caller-requested `sofr_shock_bps`), quantifying incremental annual interest (`+$0 / +$3,100 / +$6,200 / +$9,300` on `$310,000.00` floating exposure), stressed DSCR/FCCR, EBITDA cushion compression, and `flips_to_breach` cliff detection.

4. **Balanced CPA Debt-Service GL (`journal_balanced: True`) & RFC-6962 `debt_merkle_root`:**
   - Emits a balanced monthly double-entry debt-service journal mapped to canonical accounts (`1000`, `2150`, `2160`, `2170`, `2180`, `7100`, `7110`) asserting `sum(debit_cents) === sum(credit_cents)` (`0c` imbalance; golden demo: `$52,804.83` DR === `$52,804.83` CR across 6 lines).
   - Seals all facilities, covenants, SOFR stress scenarios, and GL lines under a deterministic 64-hex-char RFC-6962 SHA-256 `debt_merkle_root` (`16` leaves; golden demo `4acea8676a3bd99afeda44c27bafbc8b364c1b4dd804d7ac17b3ba72ed3a1a05`, matching [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md)).

### 2. ASC 606 Revenue Recognition & Deferred Revenue Waterfall Engine (`revrec-1.0`)

Every contract transaction price, Standalone Selling Price (SSP), obligation allocation, monthly recognition slice, credit memo, deferred-revenue rollforward cell, Short-Term / Long-Term liability split, and CPA GL journal entry in `src/omni_one/packs/rev_rec.py` executes strictly in exact `int`, `decimal.Decimal` (`ROUND_HALF_UP`), and rational `fractions.Fraction` arithmetic. Before returning, the engine asserts five coupled mathematical invariants plus an RFC-6962 cryptographic root:

1. **ASC 606 Step 4 Hamilton Largest-Remainder SSP Allocation (`ssp_conservation_verified: True`):**
   - For every multi-element contract $c$ with net transaction price $T_c \in \mathbb{Z}_{\ge 0}$ cents and $K$ distinct performance obligations with Standalone Selling Prices $\text{SSP}_{c,1}, \dots, \text{SSP}_{c,K} > 0$:
     - Computes exact rational quotas $q_{c,k} = T_c \cdot \frac{\text{SSP}_{c,k}}{\sum_{j=1}^K \text{SSP}_{c,j}} \in \mathbb{Q}_{\ge 0}$ and applies [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md) Hamilton Largest-Remainder apportionment:
       $$A_{c,k} = \lfloor q_{c,k} \rfloor + \mathbb{I}[k \text{ among top } R_c \text{ fractional remainders}], \qquad R_c = T_c - \sum_{k=1}^K \lfloor q_{c,k} \rfloor$$
     - Unconditionally guarantees $\sum_{k=1}^K A_{c,k} \equiv T_c$ with **exact `0c` drift**. In the golden demo (`our shop`, `2026-12`, `AUDIT_READY`), `CTR-001` (Northstar Retail Group) allocates a `$36,000.00` net price (`$4,000.00` / `10.00%` bundle discount off `$40,000.00` SSP) cleanly across `POB-1A` POS Hardware Kit (`$7,200.00`), `POB-1B` Onboarding & Migration (`$3,600.00`), and `POB-1C` 12-Month Cloud Commerce SaaS (`$25,200.00`) with `0c` residual.

2. **Exact `0c` Recognition Schedules Across All 4 ASC 606 Patterns (`recognition_conservation_verified: True`):**
   - Supports all four real-world commerce & SaaS recognition mechanics in exact integer cents (`RECOGNITION_METHODS`):
     1. **Point-in-Time (`POINT_IN_TIME`):** Recognizes 100% of $A_{c,k}$ upon delivery/control transfer (`POB-1A` `$7,200.00` in `2026-10`).
     2. **Milestone Acceptance (`MILESTONE`):** Recognizes allocated milestone tranches upon verified customer completion (`POB-1B` `$3,600.00` in `2026-11`).
     3. **Ratable Over-Time (`RATABLE_MONTHLY`):** Exact monthly slices via `divmod(A, M)` with remainder absorption so cumulative recognition sums identically to $A_{c,k}$ with `0c` residual (`POB-1C` `$2,100/mo` x 12, `CTR-002` `$2,000/mo` x 24, `CTR-003` `$3,000/mo` x 6 after `$500.00` credit memo).
     4. **Gift-Card / Store-Credit Breakage (`GIFT_CARD_BREAKAGE`, ASC 606-10-55-48):** Recognizes proportional expected breakage in lockstep with actual redemptions capped strictly so cumulative redemptions + breakage never exceed issued liability (`CTR-004` `$10,000.00` Q4 pool @ `8.00%` breakage rate -> `$4,600.00` redemptions + `$400.00` breakage in `2026-12`, `$2,500.00` remaining deferred).
   - Verifies $\sum_t \text{recognized}_{c,k,t} + \text{remaining\_deferred}_{c,k} \equiv A_{c,k}$ (`0c` drift) across every obligation and contract.

3. **Exact Deferred Revenue Rollforward Conservation (`rollforward_conservation_verified: True`):**
   - For every reporting period $t$ across the full horizon (`25` months `2026-10`–`2028-10` in the golden demo) and on `period_summary`, asserts both exact intra-period conservation and strict inter-period continuity:
     $$\text{Beginning}_t + \text{Billings}_t - \text{CreditMemos}_t - \text{Recognized}_t \;\equiv\; \text{Ending}_t \qquad (\text{0c drift})$$
     $$\text{Ending}_t \;\equiv\; \text{Beginning}_{t+1} \qquad (\forall t < T_{\max})$$
   - Golden demo `2026-12` report period: Beginning Deferred `$74,500.00` `+ $18,500.00` Billings `- $500.00` Credit Memos `- $12,100.00` Recognized `=== $80,400.00` Ending Deferred (`0c` drift).

4. **Exact Short-Term (`<= 12 mo`) vs. Long-Term (`> 12 mo`) Liability Split (`liability_split_verified: True`):**
   - Classifies every penny of ending deferred revenue scheduled for recognition within the next 12 reporting months as **Short-Term Deferred Revenue (Current Liability)** and all remaining deferred revenue beyond 12 months as **Long-Term Deferred Revenue (Non-Current Liability)** under ASC 606-10-45-2 / ASC 210-10, enforcing unconditionally on every contract and on `period_summary`:
     $$\text{short\_term\_deferred\_cents} + \text{long\_term\_deferred\_cents} \;\equiv\; \text{ending\_deferred\_cents} \qquad (\text{0c drift})$$
   - Golden demo `2026-12`: `$60,400.00` Short-Term (`75.12%`) `+ $20,000.00` Long-Term (`24.88%`, from 24-month `CTR-002`) `=== $80,400.00` Ending Deferred (`0c` drift).

5. **Balanced CPA ASC 606 GL (`journal_balanced: True`) & RFC-6962 `revrec_merkle_root`:**
   - Emits balanced double-entry period journal entries mapped to canonical accounts (`1200` AR/Cash, `1210` Credit Memos & Refunds Payable, `2400` Deferred Revenue, `4000` Recognized Revenue — Contracts & Subscriptions, `4050` Gift Card Redemptions, `4060` Gift Card Breakage): `JE-REVREC-01` billing (`$18,500.00`), `JE-REVREC-02` credit memo (`$500.00`), `JE-REVREC-03` revenue recognition (`$11,700.00`), and `JE-REVREC-04` gift-card breakage (`$400.00`) -> **`$31,100.00` DR === `$31,100.00` CR (`0c` imbalance)**, sealed under RFC-6962 `revrec_merkle_root` (`18` leaves; golden demo `8c5806e9d1c6df0de5e62e920f0a1f2bc83e09831dfdcc9accf63b9c84156498`).

### 3. Architectural Boundaries & Full 8-Surface Parity — Plus Our 6th Live Zero-CDN Studio (`#debt-studio`)

Following [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), and [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md) through [ADR-0018](./0018-cap-table-and-intercompany-consolidation.md):

- **Zero mutation of `build_daily_close()` or caller inputs:** Both `debt_covenants.py` and `rev_rec.py` ship strictly as additive pure sidecar modules (`copy.deepcopy` defensive isolation). They never modify `seller_close.py`, golden Seed-42 KPIs (`GMV $274.00`, `true_profit $169.09`), VCP v1 daily-close digests, or the immutable pinned OpenAPI 1.1.0 generated snapshot (`sdks/gen/`).
- **6th Live Zero-CDN Browser Studio (`#debt-studio`):** Showcase Edition 3.8 (`web/index.html`) adds an interactive **Live Debt Covenant & SOFR Rate-Shock Studio (`#debt-studio`)** directly alongside `#captable-studio`, `#vcp-studio`, `#nexus-studio`, `#runway-studio`, and `#poas-studio` — letting founders and CFOs stress SOFR rate shocks (`+0` to `+300 bps`), inspect hidden RBF effective APR (`40.62% APR / 49.10% EAR`), and test DSCR / FCCR / Leverage / Liquidity covenant cushions offline in pure JS with zero CDN dependencies.

| Surface | Modules / Entrypoints | v3.8 Parity Addition |
|---|---|---|
| **MCP v3.8 (`56 tools · 35 URIs · 4 prompts`)** | `src/omni_one/mcp_server.py` -> `src/omni_one/mcp/{tools,resources,prompts}.py` | Debt Covenant & SOFR Rate-Shock Monitor (`debt-1.0`) & ASC 606 Revenue Recognition Waterfall (`revrec-1.0`) MCP tools and read-only URI resources (`56 tools · 35 URIs · 4 prompts`) |
| **CLI (`debt-covenants`, `rev-rec`)** | `src/omni_one/cli.py` -> `src/omni_one/cli_commands/sidecars.py` | Deterministic JSON / Markdown / Terminal commands `omni-one debt-covenants` and `omni-one rev-rec` |
| **REST API** | `src/omni_one/api/ops.py` -> `src/omni_one/api/routes/seller_sidecars.py` | `POST /api/v1/seller/debt-covenants` & `POST /api/v1/seller/rev-rec` |
| **Python SDK** | `src/omni_one/client.py` -> `src/omni_one/sdk/` | Local + HTTP bit-for-bit parity methods for debt covenant auditing and ASC 606 revenue recognition |
| **TypeScript SDK (`@omni-one/sdk-ts` v3.8.0)** | `sdks/ts/package.json`, `sdks/ts/src/{index,close}.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` | Zero-dependency fetch client: `SDK_VERSION = "3.8.0"`, `43` `ENDPOINTS` (`sellerDebtCovenants`, `sellerRevRec`), 13 strongly typed interfaces (`DebtCovenantsRequest`, `DebtPortfolioSummary`, `DebtFacilityRow`, `DebtCovenantResult`, `DebtRateShockScenario`, `DebtJournalEntry`, `DebtCovenantsResponse`, `RevRecRequest`, `RevRecPeriodSummary`, `RevRecContractRow`, `RevRecRollforwardRow`, `RevRecJournalEntry`, `RevRecResponse`), `auditDebtCovenants()`, `runRevRecWaterfall()` (`334` offline smoke checks) |
| **38-Engine Benchmarks** | `benchmarks/bench_suite.py`, `docs/BENCHMARKS.md` | Expanded deterministic micro-benchmark coverage across all 38 Seller OS engines including `debt_covenants` and `rev_rec` |
| **4,124+ Algebraic Property Proofs** | `tests/unit/test_property_invariants*.py` | Seedable property proofs asserting exact `0c` final-payment debt amortization, exact debt-service conservation, monotonic SOFR stress, Hamilton `0c` SSP allocation, `0c` multi-pattern recognition, exact `Beg + Bill - CM - Rec == End` rollforward, exact `ST + LT == End` split, and balanced CPA GL journals |
| **Showcase Edition 3.8 (`#debt-studio`)** | `web/index.html` | Launches our **6th live zero-CDN browser studio** — **Live Debt Covenant & SOFR Rate-Shock Studio (`#debt-studio`)** alongside `#captable-studio`, `#vcp-studio`, `#nexus-studio`, `#runway-studio`, and `#poas-studio` — plus v3.8 Debt Covenants & ASC 606 Rev-Rec documentation |

### Architecture Comparison Summary

| Criterion | Enterprise Treasury / Rev-Rec SaaS (Zuora Revenue / NetSuite ARM / Kyriba) | Spreadsheets / Ad-Hoc Scripts | **Pure Local-First Exact-Decimal/Fraction Engines + 8-Surface Parity (Chosen)** |
|---|---|---|---|
| Cost & data sovereignty | `$15,000–$100,000+/yr` enterprise contracts + cloud upload of credit agreements & customer contracts | Free, high rounding-drift / covenant-miss / audit-adjustment risk | **`$0`, 100% local/offline, stdlib-only, zero external runtime dependencies** |
| Debt schedule, covenants & SOFR stress | Heavy treasury suites; rarely model SMB RBF hidden APR traps | Float PMT residual drift at maturity; static rates; hidden RBF factor APRs; manual GL entries | **Penny-exact `0c` final-payment payoff (`amortization_conservation_verified`), RBF effective APR/EAR exposure, 5-covenant EBITDA cushion, `+0/+100/+200/+300 bps` SOFR stress matrix, balanced CPA GL (`journal_balanced`), RFC-6962 `debt_merkle_root`** |
| ASC 606 revenue recognition & deferred waterfall | Complex ERP modules requiring months of implementation | Broken SSP rounding, missing credit-memo / gift-card breakage ties, omitted ST/LT liability split | **Step 4 Hamilton `0c` SSP allocation (`ssp_conservation_verified`), 4 exact `0c` recognition patterns (`recognition_conservation_verified`), exact `Beg + Bill - CM - Rec == End` rollforward (`rollforward_conservation_verified`), exact `ST + LT == End` split (`liability_split_verified`), balanced CPA GL, RFC-6962 `revrec_merkle_root`** |
| Cross-surface & browser delivery | Vendor web portals only | Disconnected `.xlsx` tabs | **Single deterministic contract across MCP v3.8 (`56 tools · 35 URIs · 4 prompts`), CLI, REST, Python SDK, `@omni-one/sdk-ts` v3.8 (`43 EP`), 38-Engine Benchmarks, 4,124+ Property Proofs & Showcase 3.8 (`#debt-studio` + 5 prior live zero-CDN studios)** |

---

## Consequences

### Positive
- **Proactive protection against technical default & predatory RBF capital:** CFOs and founders can quantify exact DSCR / FCCR / Leverage / Liquidity / Current Ratio headroom and dollar EBITDA cushions before quarter close (`-$127,947.35` binding DSCR cushion in the golden demo), preview `+100 / +200 / +300 bps` SOFR rate-shock interest jumps (`+$9,300.00/yr` at `+300 bps`), and surface hidden RBF effective APR traps (`40.62%` nominal APR / `49.10%` EAR on a `1.13x` 7-month advance) backed by penny-exact `0c` amortization schedules and balanced `$52,804.83` CPA debt-service journals.
- **Audit-ready ASC 606 close with zero penny drift:** Multi-element contracts allocate transaction prices via exact Hamilton Largest-Remainder SSP (`0c` residual across `CTR-001` `$4,000.00` bundle discount), execute `POINT_IN_TIME`, `MILESTONE`, `RATABLE_MONTHLY`, and proportional `GIFT_CARD_BREAKAGE` schedules to `0c`, enforce `Beg + Bill - CM - Rec == End` rollforward continuity across 25 months (`$74,500 + $18,500 - $500 - $12,100 === $80,400`), separate Short-Term (`$60,400.00`) vs Long-Term (`$20,000.00`) deferred liabilities cleanly for accurate Current Ratio reporting, and seal the `$31,100.00` balanced CPA GL under an RFC-6962 `revrec_merkle_root`.
- **Interactive treasury stress testing in the browser (`#debt-studio`):** Adding the 6th live zero-CDN studio (`#debt-studio`) turns SOFR shocks, RBF effective APR math, and bank covenant headroom into an instant offline decision surface with zero external scripts.
- **Zero regression on prior contracts:** Both v3.8 engines ship strictly as additive pure sidecars ([ADR-0002](./0002-pure-sidecar-contract-stability.md)); `build_daily_close()`, golden v1.0–v3.7 Daily Close KPIs (`GMV $274.00`, `true_profit $169.09`), VCP v1 digests, and the frozen generated OpenAPI 1.1.0 snapshot (`sdks/gen/`) remain bit-for-bit untouched.

### Trade-offs & Mitigations
- **Standardized monthly period granularity vs. exact daily ACT/365 interest accrual:** Bank revolving facilities sometimes compound daily on an ACT/360 or ACT/365 basis while SaaS/commerce closes operate on monthly periods. *Mitigation:* `debt_covenants.py` executes exact `Decimal` monthly amortization with deterministic final-payment `0c` true-up and exposes explicit facility-level spread/SOFR overrides (`sofr_shock_bps`) so borrowers can stress conservative rate buffers well ahead of lender compliance certificates.
- **Expected gift-card breakage estimation uncertainty (ASC 606-10-55-48):** ASC 606 permits proportional breakage recognition only to the extent a significant revenue reversal is not probable (constraint on variable consideration), and state escheatment laws vary by jurisdiction. *Mitigation:* `rev_rec.py` requires explicit caller-supplied breakage rates (defaulting safely to `0%` when omitted), caps cumulative redemptions plus breakage strictly at issued face value (`breakage_cap_triggered`) so liabilities never go negative, and emits `GIFT_CARD_BREAKAGE_RECOGNIZED` alerts for CPA breakage-study and escheatment review.
- **Standalone sidecar GL journals vs. full multi-entity ledger posting:** Each engine produces self-contained balanced monthly GL entries (`journal_balanced: True`, `0c` imbalance) scoped to debt service (`1000`, `2150`, `2160`, `2170`, `2180`, `7100`, `7110`) or ASC 606 revenue recognition (`1200`, `1210`, `2400`, `4000`, `4050`, `4060`). *Mitigation:* Account codes follow Omni-One's standard chart-of-accounts numbering alongside `accounting_ledger.py` and `financial_statements.py` ([ADR-0014](./0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md)) for zero-friction CPA import.

---

## Verification

| Invariant | Source Location | Enforcing Tests / Checks |
|---|---|---|
| Penny-exact `0c` final-payment amortization payoff (`amortization_conservation_verified`), exact debt-service conservation (`debt_service_conservation_verified`), RBF hidden effective APR, 5-covenant headroom & EBITDA cushion, `+0/+100/+200/+300 bps` SOFR stress matrix, balanced CPA GL (`journal_balanced`), and RFC-6962 `debt_merkle_root` | `src/omni_one/packs/debt_covenants.py`, `sdks/ts/src/index.ts` | `tests/unit/test_debt_covenants.py`, `tests/unit/test_property_invariants*.py`, `node sdks/ts/tests/run.mjs` |
| ASC 606 Step 4 Hamilton SSP allocation (`ssp_conservation_verified`), exact `0c` ratable / point-in-time / milestone / gift-card breakage schedules (`recognition_conservation_verified`), exact `Beg + Bill - CM - Rec == End` rollforward (`rollforward_conservation_verified`), exact `ST + LT == End` split (`liability_split_verified`), balanced CPA GL (`journal_balanced`), and RFC-6962 `revrec_merkle_root` | `src/omni_one/packs/rev_rec.py`, `sdks/ts/src/index.ts` | `tests/unit/test_rev_rec.py`, `tests/unit/test_property_invariants*.py`, `node sdks/ts/tests/run.mjs` |
| `@omni-one/sdk-ts` v3.8.0 parity (`SDK_VERSION === "3.8.0"`, `43` endpoints, 13 new v3.8 interfaces in `index.ts` & `close.ts`, zero runtime deps, `auditDebtCovenants()`, `runRevRecWaterfall()`, 429 retry, 400 fail-fast, native TS import, `330+` offline checks) | `sdks/ts/package.json`, `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` | `node --check sdks/ts/src/index.ts && node --check sdks/ts/src/close.ts`, `make sdk-check`, `pytest tests/unit/test_sdk_contract.py` |
| Generated OpenAPI 1.1.0 snapshot & TS generated client stability (untouched) | `sdks/gen/openapi_snapshot.json`, `sdks/gen/typescript/client_generated.ts` | `node sdks/gen/typescript/tests/contract.mjs`, `python3 sdks/gen/regen.py` |
| Full 8-surface parity (MCP v3.8 `56 tools · 35 URIs · 4 prompts`, CLI `debt-covenants` & `rev-rec`, REST API, Python SDK, 38-engine benchmarks, 4,124+ algebraic property proofs, Showcase Edition 3.8 with 6th live zero-CDN studio `#debt-studio` alongside `#captable-studio`, `#vcp-studio`, `#nexus-studio`, `#runway-studio`, `#poas-studio`) | `src/omni_one/mcp/`, `src/omni_one/cli_commands/`, `src/omni_one/api/routes/`, `src/omni_one/sdk/`, `benchmarks/bench_suite.py`, `web/index.html` | Python MCP/API/CLI/SDK/property suites, `benchmarks/bench_suite.py` |
| ADR-0019 index & relative Markdown link integrity | `docs/adr/0019-debt-covenants-and-asc606-rev-rec.md`, `docs/adr/README.md` | `python3 scripts/check_docs_links.py` |

```bash
node --check sdks/ts/src/index.ts && node --check sdks/ts/src/close.ts
make sdk-check
python3 scripts/check_docs_links.py
PYTHONPATH=src python3 -m pytest tests/unit/test_sdk_contract.py -v
```
