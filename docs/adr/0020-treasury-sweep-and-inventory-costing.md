# ADR-0020: Corporate Treasury FDIC Sweep & US T-Bill Ladder Optimizer + ASC 330 Perpetual Inventory Costing (FIFO / LIFO / WAC) & LCNRV Audit Architecture (20-ADR Milestone)

- **Status:** Accepted (Omni-One v3.9 — 20-ADR Milestone!)
- **Date:** 2026-12-07
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0001](./0001-zero-llm-arithmetic.md), [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md), [ADR-0005](./0005-self-verifying-audit-packets.md), [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md), [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md), [ADR-0014](./0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md), [ADR-0019](./0019-debt-covenants-and-asc606-rev-rec.md)

---

## Status

**Accepted (Omni-One v3.9 — 20-ADR Architectural Milestone)** — Establishes two pure deterministic corporate-treasury and GAAP inventory-accounting sidecar engines — **Corporate Treasury FDIC Sweep & US T-Bill Ladder Optimizer (`treasury-1.0`)** and **ASC 330 Perpetual Inventory Costing (FIFO / LIFO / Weighted-Average) & LCNRV Audit Engine (`invcost-1.0`)** — engineered with exact integer-cent `Decimal` (`ROUND_HALF_UP`) and rational `fractions.Fraction` arithmetic (`0c` conservation drift), exact FDIC `$250k` per-charter cap compliance, T+0 operating liquidity floor enforcement, **31 U.S.C. § 3124** state-tax-exempt US Treasury Tax-Equivalent Yield (TEY) optimization, **31 CFR Part 356 Appendix B** ACT/360 T-Bill discount pricing & capacity-constrained Hamilton Largest-Remainder ladder apportionment, exact Goods Available for Sale (GAFS) conservation across FIFO / LIFO / perpetual moving Weighted-Average Cost (`Opening + Purchases == COGS + Gross Ending` to `0c`), exact LIFO Reserve duality (`FIFO_End - LIFO_End == LIFO_COGS - FIFO_COGS`) & tax-shield valuation, **ASC 330-10-35** Lower of Cost or Net Realizable Value (LCNRV) write-down conservation, balanced CPA double-entry GL journals (`debits == credits`, `0c` drift), RFC-6962 SHA-256 Merkle commitments, zero LLM arithmetic, zero external runtime dependencies, and full parity across all eight v3.9 ecosystem delivery surfaces:

1. **MCP v3.9 Surface (`58 tools · 37 URIs · 4 prompts`):** `src/omni_one/mcp_server.py` -> `src/omni_one/mcp/` (`tools.py`, `resources.py`, `prompts.py`).
2. **CLI Surface (`treasury-sweep`, `inventory-costing`):** `src/omni_one/cli.py` -> `src/omni_one/cli_commands/sidecars.py`.
3. **REST API Surface:** `src/omni_one/api/ops.py` -> `src/omni_one/api/routes/seller_sidecars.py` (`POST /api/v1/seller/treasury-sweep`, `POST /api/v1/seller/inventory-costing`).
4. **Python SDK Surface:** `src/omni_one/client.py` -> `src/omni_one/sdk/` (bit-for-bit local + HTTP parity).
5. **TypeScript SDK (`@omni-one/sdk-ts` v3.9.0):** `sdks/ts/package.json`, `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` (`45` endpoints, `optimizeTreasurySweep()`, `auditInventoryCosting()`, 12 strongly typed v3.9 interfaces, zero runtime dependencies, `360+` offline smoke checks).
6. **40-Engine Benchmarks Milestone:** `benchmarks/bench_suite.py` & `docs/BENCHMARKS.md` (deterministic micro-benchmark latency, throughput, and exact conservation invariants across **40** Seller OS engines).
7. **4,404+ Algebraic Property Proofs:** `tests/unit/test_property_invariants*.py` (seedable stdlib-only algebraic conservation proofs covering `0c` treasury sweep & transfer conservation, FDIC `$250k` per-charter cap compliance, T+0 liquidity floor preservation, state-tax-exempt Treasury TEY advantage, exact `0c` GAFS & unit conservation across FIFO / LIFO / WAC, exact LIFO Reserve duality, ASC 330-10-35 LCNRV write-down conservation, and balanced CPA GL journals).
8. **Showcase Edition 3.9 — 7th Live Zero-CDN Browser Studio (`#treasury-studio` + `#debt-studio` + `#captable-studio` + `#vcp-studio` + `#nexus-studio` + `#runway-studio` + `#poas-studio`):** `web/index.html` (offline-capable zero-CDN interactive Showcase featuring our **7th live zero-CDN browser studio** — the **Live Treasury FDIC Sweep & US T-Bill Ladder Studio (`#treasury-studio`)** — right alongside `#debt-studio`, `#captable-studio`, `#vcp-studio`, `#nexus-studio`, `#runway-studio`, and `#poas-studio`).

---

## Context

By v3.8, Omni-One's 19-ADR Quad-Facade Seller OS ([ADR-0001](./0001-zero-llm-arithmetic.md) through [ADR-0019](./0019-debt-covenants-and-asc606-rev-rec.md)) covered daily close verification, GAAP 3-statement tie-outs, cap tables, multi-entity ASC 830 consolidation, bank debt covenants, and ASC 606 revenue recognition. Yet operators holding `$500k–$10M+` in working capital and managing physical inventory across inflationary supplier cohorts still suffer two massive balance-sheet risks that spreadsheets routinely mishandle:

1. **Post-SVB `$250k` FDIC Uninsured Bank Exposure & Idle Checking Yield Drag:**
   - The 2023 regional banking failures (SVB, Signature, First Republic) demonstrated that holding `$900k–$1.5M+` in a single operating checking account creates existential **uninsured counterparty concentration** above the statutory **`$250,000.00` per-depositor, per-insured-bank-charter FDIC cap**, while simultaneously forfeiting tens of thousands of dollars per year in risk-free interest when idle balances sit at `0.05%` checking APY:
     1. *Charter-level FDIC blind spots:* Fintech banking front-ends often share a single underlying partner bank charter (`bank_charter`), so multiple accounts at the same charter aggregate against a single `$250,000.00` FDIC cap.
     2. *Yield drag & missed US Treasury state-income-tax exemption (**31 U.S.C. § 3124**):* Operators in high-tax states (e.g., California `9.30%`, New York `6.85%–10.90%`) compare bank HYSA APYs against US Treasury Bill / 100%-Treasury Government MMF yields on a nominal basis, ignoring that US Treasury interest is exempt from state and local income tax — a `4.80%` 13-week T-Bill delivers a **`5.29%` State-Tax-Equivalent Yield** in California.
     3. *Broken T-Bill ACT/360 pricing & liquidity floor breaches:* Treasury Bills trade at a bank discount under **31 CFR Part 356 Appendix B** (`ACT/360`), not simple annual interest; naive sweeps either over-allocate into illiquid maturities (violating payroll / AP T+0 operating liquidity floors) or lose pennies when apportioning across 4-week, 13-week, and 26-week ladder rungs.
     4. *Unreconciled cash-transfer ledgers:* Manual treasury sweeps across checking, savings, Gov MMFs, and T-Bill custody accounts drift from the Balance Sheet if every transfer does not tie penny-exactly to a balanced CPA asset-reclassification GL journal.

2. **ASC 330 Perpetual FIFO / LIFO / WAC Cost-Flow Audit & ASC 330-10-35 LCNRV Write-Down Compliance:**
   - Under **FASB ASC 330 (*Inventory*)**, physical inventory is typically the single largest current asset on a commerce operator's balance sheet and COGS is the largest income-statement expense. Inflationary supplier price spikes and seasonal clearance markdowns trigger four recurring CPA audit adjustments:
     1. *Silent GAFS & unit-conservation drift:* Manual ERP exports and Excel FIFO/LIFO/WAC tabs routinely violate the fundamental identity $\text{Opening} + \text{Purchases} \equiv \text{COGS} + \text{Gross Ending Inventory}$ by floating-point rounding drift (especially under perpetual moving Weighted-Average Cost where unit cost has repeating decimals like `$48.2037...`).
     2. *Opaque LIFO Reserve & tax-shield math:* During supplier cost inflation (e.g., `+27.27%` on flagship hardware lots), FIFO inflates gross profit and current tax liability while LIFO increases COGS and defers taxes. Auditors require the **ASC 330 LIFO Reserve footnote disclosure** proving the exact duality $\text{FIFO\_End} - \text{LIFO\_End} \equiv \text{LIFO\_COGS} - \text{FIFO\_COGS}$ to `0c`, alongside the marginal-rate tax-shield valuation.
     3. *Missed ASC 330-10-35 Lower of Cost or Net Realizable Value (LCNRV) write-downs:* Seasonal or slow-moving SKUs whose Net Realizable Value ($\text{NRV} = \text{Estimated Selling Price} - \text{Selling/Disposal Cost}$) falls below carrying cost must be written down immediately via an allowance contra-asset (`1210`) and LCNRV write-down loss (`5150`) — and the write-down magnitude varies across FIFO, LIFO, and WAC!
     4. *Unbalanced inventory-relief & allowance GL entries:* Disconnected cost-flow spreadsheets leave `5000` COGS, `1200` Merchandise Inventory, `5150` LCNRV Loss, and `1210` LCNRV Allowance out of balance at quarter close.

---

## Decision

Omni-One v3.9 (**20-ADR Milestone!**) introduces two pure, stdlib-only deterministic sidecar engines governed by [ADR-0001](./0001-zero-llm-arithmetic.md) (Zero-LLM Arithmetic), [ADR-0002](./0002-pure-sidecar-contract-stability.md) (Pure-Sidecar Isolation), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md) (RFC-6962 / RFC-8785 Merkle Commitments), and [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md) (Exact Integer Minor Units & Hamilton Largest-Remainder Apportionment), delivered with full Quad-Facade parity across MCP v3.9 (`58 tools · 37 URIs · 4 prompts`), CLI (`treasury-sweep`, `inventory-costing`), REST API, Python SDK, `@omni-one/sdk-ts` v3.9.0 (`45 endpoints`, `360+` offline smoke checks), **40-engine benchmarks milestone**, **4,404+ algebraic property proofs**, and Showcase Edition 3.9 featuring our **7th live zero-CDN browser studio — the Live Treasury FDIC Sweep & US T-Bill Ladder Studio (`#treasury-studio`)**.

```text
  Depository Bank Accounts + Operating Liquidity Policy            Chronological SKU Inventory Lots, Purchases, Sales & NRVs
  (Charters, Balances, APYs, Tax Rates, $250k FDIC Cap)            (Opening Layers, Purchase Lots, Sales, Est Price - Disposal)
                         │                                                                │
                         ▼  Exact Decimal + Capacity Hamilton                             ▼  Exact Fraction + Integer Cents
  ┌────────────────────────────────────────────────────────┐    ┌─────────────────────────────────────────────────────────┐
  │  Treasury FDIC Sweep & US T-Bill Ladder Optimizer      │    │  ASC 330 Perpetual Inventory Costing & LCNRV Auditor    │
  │  (src/omni_one/packs/treasury_sweep.py)                │    │  (src/omni_one/packs/inventory_costing.py)              │
  │  ├── Schema: treasury-1.0                              │    │  ├── Schema: invcost-1.0                                │
  │  ├── 0c Sweep & Transfer Conservation:                 │    │  ├── Exact 0c GAFS & Unit Conservation (FIFO/LIFO/WAC): │
  │  │   • sum(pre) === sum(post) === total_cash (0c)      │    │  │   • Opening + Purchases === COGS + Gross Ending (0c) │
  │  │   • pre_i + in_i - out_i === post_i (every acct)    │    │  │   • open_u + purch_u - sold_u === ending_u (per SKU) │
  │  ├── FDIC $250k Per-Charter Compliance + T+0 Floor:    │    │  ├── Exact LIFO Reserve Duality & Tax Shield (0c):      │
  │  │   • post uninsured === $0.00; T+0 >= floor          │    │  │   • FIFO_End - LIFO_End === LIFO_COGS - FIFO_COGS    │
  │  ├── State-Tax-Exempt US Treasury TEY (31 USC § 3124)  │    │  ├── ASC 330-10-35 LCNRV Write-Down Conservation (0c):  │
  │  │   & ACT/360 T-Bill Ladder (31 CFR 356 App B)        │    │  │   • writedown = max(0, Gross_End - Total_NRV)        │
  │  ├── Balanced CPA Treasury GL (DR == CR, 0c)           │    │  │   • Net_End === Gross_End - WriteDown                │
  │  └── RFC-6962 `treasury_merkle_root` (SHA-256)         │    │  ├── Balanced CPA Inventory GL (DR == CR, 0c)           │
  │                                                        │    │  └── RFC-6962 `invcost_merkle_root` (SHA-256)           │
  └──────────────────────────┬─────────────────────────────┘    └───────────────────────────┬─────────────────────────────┘
                             │                                                              │
                             └──────────────────────────────┬───────────────────────────────┘
                                                            ▼
               ┌────────────────────────────────────────────────────────────────────────────────────────┐
               │   Full v3.9 Quad-Facade & 8-Surface Parity + 20-ADR + 40-Engine + 7th Zero-CDN Studio  │
               │  • MCP v3.9 (58 tools · 37 URIs · 4 prompts)    • @omni-one/sdk-ts v3.9.0 (45 EP)      │
               │  • CLI (`treasury-sweep`, `inventory-costing`)  • 40-Engine Benchmarks Milestone       │
               │  • REST (`/seller/treasury-sweep`,              • 4,404+ Algebraic Property Proofs     │
               │          `/seller/inventory-costing`)           • Showcase 3.9 (#treasury-studio +     │
               │  • Python SDK (local + HTTP bit-for-bit parity)   #debt + #captable + #vcp + #nexus +  │
               │                                                   #runway + #poas)                     │
               └────────────────────────────────────────────────────────────────────────────────────────┘
```

### 1. Corporate Treasury FDIC Sweep & US T-Bill Ladder Optimizer (`treasury-1.0`)

Every account balance, charter-level FDIC exposure cap, T+0 liquidity floor, T-Bill ladder rung, ACT/360 discount price, gross/federal/state/after-tax yield, transfer instruction, and CPA GL entry in `src/omni_one/packs/treasury_sweep.py` executes strictly in exact integer cents via `decimal.Decimal` (`ROUND_HALF_UP`) and exact `fractions.Fraction` capacity-constrained Hamilton Largest-Remainder apportionment (`_apportion_hamilton_capped`). Before returning, the engine asserts five coupled mathematical invariants plus an RFC-6962 cryptographic root:

1. **Exact `0c` Total-Cash Sweep Conservation (`sweep_conservation_verified: True`):**
   - Total corporate cash across all accounts before optimization equals total cash across all post-sweep allocations identically to `0c`:
     $$\sum_{i \in \mathcal{A}_{\text{pre}}} B_{i,\text{pre}} \;\equiv\; \sum_{j \in \mathcal{A}_{\text{post}}} B_{j,\text{post}} \;\equiv\; C_{\text{total}} \qquad (\text{0c drift})$$
   - Golden demo (`our shop`, `2026-12-07`, `FDIC_RISK_CRITICAL`): `$1,450,000.00` pre-sweep (`CHK-01` `$920,000.00` @ Choice Financial Group `0.05%`, `CHK-02` `$150,000.00` @ First Citizens NA `0.10%`, `SAV-01` `$380,000.00` @ Regional Bank NA `1.25%`) === `$1,450,000.00` post-sweep (`$200,000.00` FDIC operating depository + `$250,000.00` T+0 US Gov MMF + `$1,000,000.00` 4W/13W/26W US T-Bill ladder).

2. **Exact `0c` Net Transfer Conservation (`transfer_conservation_verified: True`):**
   - For every directed sweep transfer $k \in \mathcal{T}$ with positive integer amount $x_k > 0$ from source $s_k$ to destination $d_k$, every account satisfies exact flow conservation and zero net cash creation:
     $$B_{a,\text{pre}} + \sum_{k: d_k = a} x_k - \sum_{k: s_k = a} x_k \;\equiv\; B_{a,\text{post}} \quad (\forall a), \qquad \sum_{a} \big(B_{a,\text{post}} - B_{a,\text{pre}}\big) \;\equiv\; 0$$
   - Golden demo: `5` deterministic Fedwire / Same-Day Sweep instructions (`XFER-001`–`XFER-005`) totaling `$1,250,000.00` (`$870,000.00` out of `CHK-01`, `$380,000.00` out of `SAV-01` -> `$250,000.00` `MMF-GOV`, `$328,621.91` `TBILL-4W`, `$339,222.61` `TBILL-13W`, `$332,155.48` `TBILL-26W`, `0c` residual).

3. **FDIC `$250k` Per-Charter Cap Compliance (`fdic_compliance_verified: True`) & T+0 Operating Liquidity Floor (`liquidity_floor_verified: True`):**
   - Aggregates depository balances by legal `bank_charter`, capping FDIC coverage strictly at `FDIC_INSURANCE_CAP_CENTS = 25_000_000` (`$250,000.00`) per charter, and routes all uninsured excess into 100%-US-Treasury Government MMFs, US Treasury Bills, or multi-charter ICS Insured Bank Sweep Networks so post-sweep uninsured exposure drops to **`$0.00` (`0.00%`)**:
     $$\forall \text{charter } c: \sum_{a \in c,\;\text{depository}} B_{a,\text{post}} \le \$250{,}000.00, \qquad \text{uninsured\_exposure\_cents}_{\text{post}} \;\equiv\; 0$$
   - Enforces the T+0 operating liquidity floor (`effective_liquidity_floor_cents = min(required_liquid_cash_cents, total_cash_cents)`):
     $$\sum_{a: \text{is\_t0\_liquid}(a)} B_{a,\text{post}} \;\ge\; \text{effective\_liquidity\_floor\_cents}$$
   - Golden demo: Pre-sweep uninsured `$800,000.00` (`55.17%`, with `63.45%` single-bank concentration at Choice Financial Group) -> **`$0.00` (`0.00%`)** post-sweep (`100%` protected cash); T+0 liquid cash **`$450,000.00`** (`31.03%`) >= `$200,000.00` operating floor.

4. **State-Tax-Exempt US Treasury TEY (**31 U.S.C. § 3124**) & ACT/360 T-Bill Pricing (**31 CFR Part 356 Appendix B**):**
   - For state-tax-exempt US Treasury instruments (`GOV_MMF`, `US_TBILL`) under state tax rate $t_s$ and federal rate $t_f$:
     $$\text{TEY} = \frac{\text{APY}}{1 - t_s}, \qquad \text{GrossYield}_a \;\equiv\; \text{FedTax}_a + \text{StateTax}_a + \text{AfterTaxYield}_a \qquad (\text{0c exact})$$
   - Prices each US Treasury Bill rung (28D / 91D / 182D) under `ACT/360` bank-discount rules:
     $$P_{100} = 100 \cdot \!\left(1 - \frac{r \cdot d}{360}\right), \qquad \text{BEY} = \frac{100 - P_{100}}{P_{100}} \cdot \frac{365}{d} \cdot 100$$
   - Golden demo (`9.30%` state / `24.00%` federal): Blended APY rises from `0.37%` (`$5,360.00/yr`) to **`4.03%` (`+366 bps`, State-Tax-Equivalent APY `4.45%`)**, unlocking **`+$53,114.92/yr` gross (`+$40,849.54/yr` after-tax)** and **`$5,421.90/yr` state income tax saved**, with a `69.33`-day weighted-average maturity ladder.

5. **Balanced CPA Treasury GL (`journal_balanced: True`) & RFC-6962 `treasury_merkle_root`:**
   - Emits balanced double-entry asset-reclassification GL entries mapped to canonical accounts (`1010`, `1015`, `1020`, `1030`, `1040`, `1050`) verifying `sum(debit_cents) == sum(credit_cents)` (`0c` drift; golden demo: `$1,250,000.00` DR === `$1,250,000.00` CR across 4 lines), sealed under a deterministic 64-hex-char RFC-6962 SHA-256 `treasury_merkle_root` (`19` leaves; golden demo `6b4cfa0b616804d8f7b6a6939fe8fcc16939569dabb02df7e829cca4541298ad`, matching [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md)).

### 2. ASC 330 Perpetual Inventory Costing (FIFO / LIFO / WAC) & LCNRV Audit Engine (`invcost-1.0`)

Every SKU opening inventory layer, chronological purchase lot, sale fulfillment, moving weighted-average pool valuation, Net Realizable Value (NRV) impairment test, LIFO Reserve reconciliation, and CPA GL journal entry in `src/omni_one/packs/inventory_costing.py` executes strictly in exact `int`, `decimal.Decimal` (`ROUND_HALF_UP`), and exact rational `fractions.Fraction` arithmetic. Before returning, the engine asserts five coupled mathematical invariants plus an RFC-6962 cryptographic root:

1. **Exact `0c` Goods Available for Sale Conservation Across All 3 Cost-Flow Methods (`gafs_conservation_verified: True`):**
   - Evaluates every SKU simultaneously under perpetual **FIFO** (oldest-lot queue), perpetual **LIFO** (newest-lot stack), and perpetual **Moving Weighted-Average Cost (WAC)** (exact `Fraction` unit cost recalculated on every purchase and rounded half-up on every sale, deducting exact `cogs_cents` from pool carrying value so zero sub-cent drift ever accumulates), enforcing unconditionally per SKU and across the portfolio for every method $m \in \{\text{FIFO}, \text{LIFO}, \text{WEIGHTED\_AVERAGE}\}$:
     $$\text{Opening}_s + \text{Purchases}_s \;\equiv\; \text{GAFS}_s \;\equiv\; \text{COGS}_{s,m} + \text{GrossEnding}_{s,m} \qquad (\text{0c drift})$$
   - Golden demo (`our shop`, `2026-Q4`, `FIFO`, `WRITEDOWN_ACTION_REQUIRED`): Across 3 SKUs (`SKU-ESPRESSO-PRO`, `SKU-CERAMIC-MUG`, `SKU-GRINDER-MINI`), Opening `$11,040.00` `+ $29,020.00` Purchases `=== $40,060.00` GAFS identically equals:
     - **FIFO:** `$23,700.00` COGS `+ $16,360.00` Gross Ending `=== $40,060.00` (`0c` drift)
     - **WEIGHTED_AVERAGE:** `$24,607.37` COGS `+ $15,452.63` Gross Ending `=== $40,060.00` (`0c` drift)
     - **LIFO:** `$25,595.00` COGS `+ $14,465.00` Gross Ending `=== $40,060.00` (`0c` drift)

2. **Exact Per-SKU Unit Conservation (`unit_conservation_verified: True`):**
   - Rejects negative-inventory oversales cleanly and verifies exact integer physical unit rollforward on every SKU and portfolio roll-up:
     $$U_{s,\text{open}} + U_{s,\text{purchased}} \;\equiv\; U_{s,\text{GAFS}}, \qquad U_{s,\text{GAFS}} - U_{s,\text{sold}} \;\equiv\; U_{s,\text{ending}}$$
   - Golden demo: `320` opening `+ 620` purchased `=== 940` GAFS `- 540` sold `=== 400` ending units (`SKU-ESPRESSO-PRO` `50`, `SKU-CERAMIC-MUG` `240`, `SKU-GRINDER-MINI` `110`).

3. **Exact LIFO Reserve Duality & Tax-Shield Valuation (`lifo_reserve_verified: True`):**
   - Because GAFS is method-invariant ($\text{COGS}_{\text{FIFO}} + \text{End}_{\text{FIFO}} \equiv \text{GAFS} \equiv \text{COGS}_{\text{LIFO}} + \text{End}_{\text{LIFO}}$), the engine asserts exact penny-level LIFO Reserve duality on every SKU and across the portfolio:
     $$\text{LIFO\_Reserve} \;\equiv\; \text{GrossEnd}_{\text{FIFO}} - \text{GrossEnd}_{\text{LIFO}} \;\equiv\; \text{COGS}_{\text{LIFO}} - \text{COGS}_{\text{FIFO}} \qquad (\text{0c drift})$$
     $$\text{LIFO\_Tax\_Shield} = \text{round\_half\_up}\!\left(\text{LIFO\_Reserve} \cdot \frac{t_{\text{marginal}}}{100}\right)$$
   - Golden demo: `$16,360.00 - $14,465.00 === $25,595.00 - $23,700.00 === +$1,895.00` (`+$1,275.00` Espresso Pro `+ $400.00` Ceramic Mug `+ $220.00` Grinder Mini), yielding an estimated **`+$473.75` LIFO tax shield** at `25.00%` marginal tax rate (ASC 330 footnote disclosure).

4. **ASC 330-10-35 LCNRV Write-Down Conservation (`lcnrv_conservation_verified: True`):**
   - Computes per-unit Net Realizable Value $\text{NRV}_s = \max(0, \text{EstSellingPrice}_s - \text{DisposalCost}_s)$ and tests every SKU under each valuation method:
     $$\text{WriteDown}_{s,m} = \max\!\big(0,\; \text{GrossEnding}_{s,m} - U_{s,\text{ending}} \cdot \text{NRV}_s\big)$$
     $$\text{NetEnding}_{s,m} \;\equiv\; \text{GrossEnding}_{s,m} - \text{WriteDown}_{s,m} \;\le\; U_{s,\text{ending}} \cdot \text{NRV}_s \qquad (\text{0c drift})$$
   - Golden demo: `SKU-CERAMIC-MUG` (`240` seasonal units @ `$11.00` NRV = `$2,640.00` total NRV vs `$3,840.00` FIFO gross cost) triggers an exact **`$1,200.00` LCNRV write-down** under FIFO (`$800.00` under LIFO, `$1,008.00` under WAC), reducing FIFO Net Ending Inventory from `$16,360.00` to **`$15,160.00`**.

5. **Balanced CPA Inventory GL (`journal_balanced: True`) & RFC-6962 `invcost_merkle_root`:**
   - Emits balanced period-end COGS recognition and LCNRV allowance GL entries mapped to canonical accounts (`1200` Merchandise Inventory, `1210` Allowance to Reduce Inventory to NRV, `5000` Cost of Goods Sold, `5150` Loss on Inventory Write-Down) verifying `sum(debit_cents) == sum(credit_cents)` (`0c` drift; golden demo: `$23,700.00` COGS + `$1,200.00` LCNRV = **`$24,900.00` DR === `$24,900.00` CR** across 4 lines), sealed under a deterministic 64-hex-char RFC-6962 SHA-256 `invcost_merkle_root` (`6` leaves; golden demo `04bed628198616c979236c6ace8c77a799fd9f4cdecb83c17d41e8798d8d1179`).

### 3. Architectural Boundaries & Full 8-Surface Parity — 20-ADR + 40-Engine Milestone + 7th Live Zero-CDN Studio (`#treasury-studio`)

Following [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), and [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md) through [ADR-0019](./0019-debt-covenants-and-asc606-rev-rec.md):

- **Zero mutation of `build_daily_close()` or caller inputs:** Both `treasury_sweep.py` and `inventory_costing.py` ship strictly as additive pure sidecar modules (`copy.deepcopy` defensive isolation). They never modify `seller_close.py`, golden Seed-42 KPIs (`GMV $274.00`, `true_profit $169.09`), VCP v1 daily-close digests, or the immutable pinned OpenAPI 1.1.0 generated snapshot (`sdks/gen/`).
- **7th Live Zero-CDN Browser Studio (`#treasury-studio`):** Showcase Edition 3.9 (`web/index.html`) adds an interactive **Live Treasury FDIC Sweep & US T-Bill Ladder Studio (`#treasury-studio`)** directly alongside `#debt-studio`, `#captable-studio`, `#vcp-studio`, `#nexus-studio`, `#runway-studio`, and `#poas-studio` — letting founders and CFOs eliminate `$250k`-cap uninsured bank exposure, adjust T+0 operating liquidity floors, compare state-tax-exempt US Treasury TEY (`31 U.S.C. § 3124`), and preview ACT/360 T-Bill ladder allocations offline in pure JS with zero CDN dependencies.

| Surface | Modules / Entrypoints | v3.9 Parity Addition |
|---|---|---|
| **MCP v3.9 (`58 tools · 37 URIs · 4 prompts`)** | `src/omni_one/mcp_server.py` -> `src/omni_one/mcp/{tools,resources,prompts}.py` | Corporate Treasury FDIC Sweep Optimizer (`treasury-1.0`) & ASC 330 Perpetual Inventory Costing / LCNRV Auditor (`invcost-1.0`) MCP tools and read-only URI resources (`58 tools · 37 URIs · 4 prompts`) |
| **CLI (`treasury-sweep`, `inventory-costing`)** | `src/omni_one/cli.py` -> `src/omni_one/cli_commands/sidecars.py` | Deterministic JSON / Markdown / Terminal commands `omni-one treasury-sweep` and `omni-one inventory-costing` |
| **REST API** | `src/omni_one/api/ops.py` -> `src/omni_one/api/routes/seller_sidecars.py` | `POST /api/v1/seller/treasury-sweep` & `POST /api/v1/seller/inventory-costing` |
| **Python SDK** | `src/omni_one/client.py` -> `src/omni_one/sdk/` | Local + HTTP bit-for-bit parity methods `optimize_treasury_sweep()` and `audit_inventory_costing()` |
| **TypeScript SDK (`@omni-one/sdk-ts` v3.9.0)** | `sdks/ts/package.json`, `sdks/ts/src/{index,close}.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` | Zero-dependency fetch client: `SDK_VERSION = "3.9.0"`, `45` `ENDPOINTS` (`sellerTreasurySweep`, `sellerInventoryCosting`), 12 strongly typed interfaces (`TreasurySweepRequest`, `TreasuryPreSweepSummary`, `TreasuryPostSweepSummary`, `TreasuryAccountRow`, `TreasuryTransferRow`, `TreasuryJournalEntry`, `TreasurySweepResponse`, `InventoryCostingRequest`, `InventoryMethodTotals`, `InventorySkuBreakdown`, `InventoryJournalEntry`, `InventoryCostingResponse`), `optimizeTreasurySweep()`, `auditInventoryCosting()` (`364` offline smoke checks) |
| **40-Engine Benchmarks Milestone** | `benchmarks/bench_suite.py`, `docs/BENCHMARKS.md` | Deterministic micro-benchmark coverage across **40** Seller OS engines including `treasury_sweep` and `inventory_costing` |
| **4,404+ Algebraic Property Proofs** | `tests/unit/test_property_invariants*.py` | Seedable stdlib-only property proofs asserting `0c` sweep & transfer conservation, FDIC `$250k` per-charter compliance, T+0 liquidity floor, state-tax-exempt Treasury TEY math, `0c` FIFO/LIFO/WAC GAFS & unit conservation, exact LIFO Reserve duality, ASC 330-10-35 LCNRV conservation, and balanced CPA GL journals |
| **Showcase Edition 3.9 (`#treasury-studio`)** | `web/index.html` | Launches our **7th live zero-CDN browser studio** — **Live Treasury FDIC Sweep & US T-Bill Ladder Studio (`#treasury-studio`)** alongside `#debt-studio`, `#captable-studio`, `#vcp-studio`, `#nexus-studio`, `#runway-studio`, and `#poas-studio` — plus v3.9 Treasury & ASC 330 documentation |

### Architecture Comparison Summary

| Criterion | Enterprise Treasury / ERP Inventory Suites (Kyriba / Treasury Prime / NetSuite Costing) | Spreadsheets / Ad-Hoc Scripts | **Pure Local-First Exact-Decimal/Fraction Engines + 8-Surface Parity (Chosen)** |
|---|---|---|---|
| Cost & data sovereignty | `$20,000–$120,000+/yr` enterprise SaaS contracts + cloud upload of bank balances & supplier lot costs | Free, high uninsured-FDIC / rounding-drift / audit-adjustment risk | **`$0`, 100% local/offline, stdlib-only, zero external runtime dependencies** |
| Corporate treasury FDIC sweep & T-Bill ladder | Bank-locked cash portals; opaque spreads; rarely compute state-tax-exempt TEY alongside GL journals | Charter aggregation misses, nominal APY comparisons ignoring 31 U.S.C. § 3124, float ladder drift | **Exact `0c` sweep & transfer conservation (`sweep_conservation_verified`, `transfer_conservation_verified`), `$250k` per-charter FDIC compliance (`fdic_compliance_verified`), T+0 floor (`liquidity_floor_verified`), ACT/360 T-Bill ladder & state-tax-exempt TEY, balanced CPA GL, RFC-6962 `treasury_merkle_root`** |
| ASC 330 inventory costing & LCNRV audit | Heavy ERP modules requiring custom consultants to run parallel FIFO / LIFO / WAC comparisons | Moving-average float drift, broken LIFO Reserve footnotes, missed seasonal LCNRV write-downs | **Exact `0c` perpetual FIFO/LIFO/WAC GAFS & unit conservation (`gafs_conservation_verified`, `unit_conservation_verified`), exact LIFO Reserve duality (`lifo_reserve_verified`) & tax shield, ASC 330-10-35 LCNRV write-down conservation (`lcnrv_conservation_verified`), balanced CPA GL, RFC-6962 `invcost_merkle_root`** |
| Cross-surface & browser delivery | Vendor portals only | Disconnected `.xlsx` tabs | **Single deterministic contract across MCP v3.9 (`58 tools · 37 URIs · 4 prompts`), CLI, REST, Python SDK, `@omni-one/sdk-ts` v3.9.0 (`45 EP`), 40-Engine Benchmarks, 4,404+ Property Proofs & Showcase 3.9 (`#treasury-studio` + 6 prior live zero-CDN studios)** |

---

## Consequences

### Positive
- **Zero uninsured bank exposure + immediate after-tax yield capture:** Founders and CFOs eliminate post-SVB single-bank charter concentration (`$800,000.00 -> $0.00` uninsured in the golden demo) while preserving T+0 operating liquidity (`$450,000.00 >= $200,000.00` floor) and lifting blended APY from `0.37%` to `4.03%` (`4.45%` State-Tax-Equivalent APY), generating `+$53,114.92/yr` gross (`+$40,849.54/yr` after-tax, including `$5,421.90/yr` state tax saved under 31 U.S.C. § 3124) backed by a balanced `$1,250,000.00` CPA asset-reclassification journal.
- **Audit-ready ASC 330 inventory valuation with zero penny drift:** Perpetual FIFO, LIFO, and Moving Weighted-Average Cost run side-by-side over chronological transaction logs with `0c` GAFS drift (`$40,060.00` across 3 SKUs / 940 units), exact LIFO Reserve duality (`+$1,895.00` -> `+$473.75` tax shield at `25%`), immediate ASC 330-10-35 LCNRV impairment detection (`$1,200.00` write-down on `SKU-CERAMIC-MUG`), and a balanced `$24,900.00` CPA GL journal sealed under an RFC-6962 `invcost_merkle_root`.
- **20-ADR Architectural Milestone + 40-Engine Benchmarks + 7th Live Zero-CDN Studio (`#treasury-studio`):** Completing ADR-0020 codifies 20 foundational local-first architectural decisions across 40 deterministic financial/operational engines and 7 interactive zero-CDN browser studios.
- **Zero regression on prior contracts:** Both v3.9 engines ship strictly as additive pure sidecars ([ADR-0002](./0002-pure-sidecar-contract-stability.md)); `build_daily_close()`, golden v1.0–v3.8 Daily Close KPIs (`GMV $274.00`, `true_profit $169.09`), VCP v1 digests, and the frozen generated OpenAPI 1.1.0 snapshot (`sdks/gen/`) remain bit-for-bit untouched.

### Trade-offs & Mitigations
- **Annualized steady-state yield projection vs. intraday T-Bill auction reinvestment risk:** Real-world 4W/13W/26W T-Bill rollover yields fluctuate with Federal Reserve FOMC policy decisions. *Mitigation:* `treasury_sweep.py` explicitly models deterministic `as_of_date` ACT/360 discount prices, maturity face values, and weighted-average maturity (`69.33` days in the golden demo) and allows callers to pass custom ladder rates and tax brackets for instant rate-cut sensitivity modeling.
- **LIFO Conformity Rule (IRC § 472) & IFRS prohibition (IAS 2):** Under US tax law, electing LIFO for tax reporting requires LIFO financial reporting conformity, and IFRS forbids LIFO altogether. *Mitigation:* `inventory_costing.py` computes FIFO, LIFO, and Moving Weighted-Average simultaneously regardless of `reporting_method` (defaulting to `FIFO`), emitting explicit LIFO Reserve (`LIFO_RESERVE_MATERIAL`) and LCNRV (`LCNRV_WRITEDOWN_REQUIRED`) alerts for CPA tax-method and GAAP/IFRS review.
- **Standalone sidecar GL journals vs. full ERP sub-ledger posting:** Each engine emits self-contained balanced double-entry GL lines (`journal_balanced: True`, `0c` imbalance) mapped to canonical accounts (`1010–1050` for treasury cash/investments; `1200`, `1210`, `5000`, `5150` for inventory/COGS/LCNRV). *Mitigation:* Account codes align with Omni-One's standard chart of accounts alongside `accounting_ledger.py` and `financial_statements.py` ([ADR-0014](./0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md)) for zero-friction CPA import.

---

## Verification

| Invariant | Source Location | Enforcing Tests / Checks |
|---|---|---|
| Exact `0c` treasury sweep & transfer conservation (`sweep_conservation_verified`, `transfer_conservation_verified`), FDIC `$250k` per-charter compliance (`fdic_compliance_verified`), T+0 liquidity floor (`liquidity_floor_verified`), 31 U.S.C. § 3124 state-tax-exempt TEY & ACT/360 T-Bill pricing, balanced CPA GL (`journal_balanced`), and RFC-6962 `treasury_merkle_root` | `src/omni_one/packs/treasury_sweep.py`, `sdks/ts/src/index.ts` | `tests/unit/test_treasury_sweep.py`, `tests/unit/test_property_invariants*.py`, `node sdks/ts/tests/run.mjs` |
| Exact `0c` perpetual FIFO/LIFO/WAC GAFS & unit conservation (`gafs_conservation_verified`, `unit_conservation_verified`), exact LIFO Reserve duality (`lifo_reserve_verified`) & tax shield, ASC 330-10-35 LCNRV write-down conservation (`lcnrv_conservation_verified`), balanced CPA GL (`journal_balanced`), and RFC-6962 `invcost_merkle_root` | `src/omni_one/packs/inventory_costing.py`, `sdks/ts/src/index.ts` | `tests/unit/test_inventory_costing.py`, `tests/unit/test_property_invariants*.py`, `node sdks/ts/tests/run.mjs` |
| `@omni-one/sdk-ts` v3.9.0 parity (`SDK_VERSION === "3.9.0"`, `45` endpoints, 12 new v3.9 interfaces in `index.ts` & `close.ts`, zero runtime deps, `optimizeTreasurySweep()`, `auditInventoryCosting()`, 429 retry, 400 fail-fast, native TS import, `360+` offline checks) | `sdks/ts/package.json`, `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` | `node --check sdks/ts/src/index.ts && node --check sdks/ts/src/close.ts`, `make sdk-check`, `pytest tests/unit/test_sdk_contract.py` |
| Generated OpenAPI 1.1.0 snapshot & TS generated client stability (untouched) | `sdks/gen/openapi_snapshot.json`, `sdks/gen/typescript/client_generated.ts` | `node sdks/gen/typescript/tests/contract.mjs`, `python3 sdks/gen/regen.py` |
| Full 8-surface parity (MCP v3.9 `58 tools · 37 URIs · 4 prompts`, CLI `treasury-sweep` & `inventory-costing`, REST API, Python SDK, 40-engine benchmarks milestone, 4,404+ algebraic property proofs, Showcase Edition 3.9 with 7th live zero-CDN studio `#treasury-studio` alongside `#debt-studio`, `#captable-studio`, `#vcp-studio`, `#nexus-studio`, `#runway-studio`, `#poas-studio`) | `src/omni_one/mcp/`, `src/omni_one/cli_commands/`, `src/omni_one/api/routes/`, `src/omni_one/sdk/`, `benchmarks/bench_suite.py`, `web/index.html` | Python MCP/API/CLI/SDK/property suites, `benchmarks/bench_suite.py` |
| ADR-0020 index (20-ADR milestone) & relative Markdown link integrity | `docs/adr/0020-treasury-sweep-and-inventory-costing.md`, `docs/adr/README.md` | `python3 scripts/check_docs_links.py` |

```bash
node --check sdks/ts/src/index.ts && node --check sdks/ts/src/close.ts
make sdk-check
python3 scripts/check_docs_links.py
PYTHONPATH=src python3 -m pytest tests/unit/test_sdk_contract.py -v
```
