# ADR-0010: Exact Integer-Minor-Unit Arithmetic & Hamilton Largest-Remainder Apportionment (Zero Penny Drift)

- **Status:** Accepted
- **Date:** 2026-12-07
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0001](./0001-zero-llm-arithmetic.md), [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md), [ADR-0007](./0007-portfolio-merkle-consolidation.md)

---

## Status

**Accepted** — Enforced platform-wide across every Omni-One deterministic financial, tax, treasury, pricing, landed-cost, and inventory sidecar (`accounting_ledger.py`, `fx_normalize.py`, `portfolio_consolidator.py`, `fee_auditor.py`, `cash_runway.py`, `cohort_ltv.py`, `tax_season.py`, `pricing_optimizer.py`, `landed_cost.py`, and `dead_stock.py`), and continuously proven by two seedable stdlib-only algebraic property & fuzz suites (`tests/unit/test_property_invariants.py` and `tests/unit/test_property_invariants_v2.py`).

---

## Context

Omni-One produces CPA-importable double-entry journals (QuickBooks Online, Xero, Beancount), IRS Form 1099-K / Schedule C & Form 1040-ES quarterly tax vouchers, multi-currency holding-company consolidations, 60-day cash-flow runway ledgers, multi-SKU landed-cost schedules, and liquidation clearance ladders. Across every one of these accounting domains, **even a `$0.01` rounding discrepancy is an audit defect** — it rejects journal imports in QuickBooks/Beancount, triggers manual CPA review exceptions, or leaks orphan pennies when shared costs or taxes are split across buckets.

Four concrete failure modes recur whenever financial software relies on naive floating-point arithmetic or ad-hoc per-line rounding:

1. **IEEE-754 binary noise & banker's rounding mismatch:** Binary floats cannot represent decimal tenths or hundredths exactly (`0.1 + 0.2 = 0.30000000000000004`, `2.675` stores as `2.67499999999999982...`). Meanwhile Python's built-in `round()` uses `ROUND_HALF_EVEN` (banker's rounding), which disagrees with commercial accounting and marketplace settlement statements that standardize on `ROUND_HALF_UP`. Passing a raw `float` directly into `Decimal(2.675)` inherits the binary error instead of fixing it.
2. **Zero-decimal currency corruption (`JPY`):** Hardcoding 2 decimal places (`* 100` / `/ 100` or `Decimal("0.01")`) silently mis-scales zero-decimal currencies such as Japanese Yen (`JPY`, `decimals = 0`), distorting converted yen totals, formatted outputs, and cross-border P&L identities.
3. **Orphan pennies under independent proportional splits:** Dividing a single exact total across $N$ buckets and rounding each bucket independently breaks exact sum conservation:
   - Splitting `$100.00` (`10000` cents) of shared ocean freight evenly across 3 SKUs yields `$33.33 × 3 = $99.99` (`$0.01` lost).
   - Splitting `$100.01` (`10001` cents) of annual estimated tax across 4 IRS Form 1040-ES quarters yields `$25.00 × 4 = $100.00` (`$0.01` underpaid).
   - Splitting an odd-cent `$101.01` (`10101` cents) supplier PO under `SPLIT_50_50` terms by rounding each half independently yields `$50.51 × 2 = $101.02` (`$0.01` phantom outflow).
   - Adding a last-bucket "plug" (`total - sum(first N-1)`) fixes conservation only by distorting the last line arbitrarily — potentially even making it negative or violating input symmetry.
4. **Cross-engine drift without algebraic proof coverage:** Individual unit tests check hand-crafted happy paths, but subtle fractional-cent, negative-profit, odd-cent, and repeating-decimal (`1/3`, `1/7`) bugs hide in boundary combinations unless verified across hundreds of randomized property trials.

---

## Decision

Omni-One standardizes on a **platform-wide Exact Integer-Minor-Unit & Hamilton Largest-Remainder Apportionment Architecture** governed by five concrete engineering rules and zero external math dependencies (Python stdlib `decimal` + `fractions` only):

```text
  Raw Numeric Inputs (CSV / JSON / float / str / Decimal)
                         │
                         ▼  Boundary Parse: Decimal(str(f))  [no binary float noise]
                         │  Quantize: ROUND_HALF_UP to 10^(-d_B)  (d_JPY = 0, others = 2)
                         ▼
         Exact Signed Integer Minor Units  (Z: cents or yen)
            ├── Addition / Subtraction / Conservation   ──▶ Exact in Z (0 residual)
            ├── Double-Entry Journal Balance            ──▶ sum(debits) == sum(credits)
            ├── 4-Quarter Form 1040-ES Split            ──▶ divmod(T, 4), front-loaded rem
            ├── SPLIT_50_50 PO Schedule                 ──▶ T // 2  +  (T - T // 2)
            └── N-Way Shared-Cost Apportionment         ──▶ Exact Fraction Hamilton Method
                         │
                         ▼  Final Projection Only (never fed back into math)
         Display Floats / Formatted Currency / CSV / Beancount / Markdown
```

### 1. Canonical Integer Minor-Unit Representation & Zero-Decimal Currency Safety
- **Safe scalar ingestion:** Every monetary engine parses incoming floats via `Decimal(str(value))` (never `Decimal(float)`), rejects `bool`, `NaN`, and `±Inf`, and quantizes immediately with `ROUND_HALF_UP`.
- **Native minor-unit precision ($d_B \in \{0, 2\}$):** In `src/omni_one/packs/fx_normalize.py` and `src/omni_one/packs/portfolio_consolidator.py`, `SUPPORTED_CURRENCIES` (12 ISO-4217 currencies) declares exact per-currency minor-unit exponents — `decimals = 0` for `JPY` and `decimals = 2` for `USD`, `EUR`, `GBP`, `CAD`, `AUD`, `CNY`, `CHF`, `MXN`, `SEK`, `NZD`, `SGD`. `_decimal_to_minor(value, decimals)` quantizes to `10^(-decimals)` (`ROUND_HALF_UP`) and scales to exact integer minor units (`int`).
- **Exact integer P&L identity:** Every converted close and consolidated portfolio computes profit exclusively in $\mathbb{Z}$:
  $$\text{true\_profit\_minor} = \text{gmv\_minor} - \text{fees\_minor} - \text{shipping\_minor} - \text{cogs\_minor}$$
  guaranteeing `identity_verified == True` and `identity_residual_minor == 0` across uniform, mixed cross-border, and zero-decimal `JPY` closes.
- **Explicit directional rounding where solvency requires it:** Standard commercial accounting uses `ROUND_HALF_UP`; whenever a minimum safety floor must never understate a solvency threshold (such as `min_cash_positive_clearance_price_usd` in `src/omni_one/packs/dead_stock.py`), the module explicitly uses `ROUND_CEILING` so clearing at the floor is mathematically guaranteed to cover fees and outbound shipping.

### 2. `ROUND_HALF_UP` Double-Entry General Ledgers (`src/omni_one/packs/accounting_ledger.py`)
- `build_double_entry_journal()` converts `gmv`, `fees`, `shipping`, `cogs`, and optional Tax Reserve Vault escrows into exact integer cents via `_to_cents()` (`ROUND_HALF_UP`) and derives clearing settlement identically as `net_payout_cents = gmv_cents - fees_cents - shipping_cents`.
- Signed ledger entries (`_append_signed_line`) automatically flip debit/credit sides for refunds, carrier credits, or net-loss periods without ever creating a two-sided or zero-amount posting.
- **Invariant:** `total_debits_cents == total_credits_cents` (`balanced == True`) holds identically in memory and across round-trip parsed exports for QuickBooks Online (`journal_to_qbo_csv`), Xero (`journal_to_xero_csv`), and Beancount (`journal_to_beancount`).

### 3. Exact 4-Quarter Form 1040-ES Penny Splits (`src/omni_one/packs/tax_season.py`)
- `reconcile_1099k_schedule_c()` aggregates 1..$N$ sealed closes in exact integer cents and verifies exact Schedule C algebraic conservation (`reconciliation_verified == True`, `residual_cents == 0`):
  $$\text{Line 31} = \text{Line 1} - \text{Line 2} - \text{Line 23} - \text{Line 4} - \text{Line 10} - \text{Line 27a} - \text{Line 27b} - \text{Line 30}$$
- When $\text{Line 31} \le 0$ (net loss or break-even), self-employment, federal, and state estimated taxes clamp strictly to `0` cents (`$0.00`).
- Positive `total_estimated_tax_cents` ($T$) is split across Q1–Q4 IRS Form 1040-ES vouchers using exact Euclidean division:
  ```python
  q_base, q_rem = divmod(total_estimated_tax_cents, 4)
  amt_cents = q_base + (1 if idx < q_rem else 0)  # idx in 0..3 (Q1..Q4)
  ```
- **Invariants:** $\sum_{i=1}^{4} v_i \equiv T$ (zero orphan cents), $\max_i v_i - \min_i v_i \le 1\text{ cent}$, and remainder cents are front-loaded into earlier quarters (`Q1..Q3`) so quarterly safe-harbor cumulative remittances never lag by a penny.

### 4. Exact `SPLIT_50_50` Supplier PO Schedules & Daily Cash Conservation (`src/omni_one/packs/cash_runway.py`)
- `_build_po_schedule_cents()` schedules supplier PO commitments in exact integer cents across `NET0`, `SPLIT_50_50`, `NET15`, and `NET30`. For `SPLIT_50_50`:
  ```python
  first_cents = po_total_cents // 2
  second_cents = po_total_cents - first_cents  # exact cent conservation on odd-cent POs
  ```
  guaranteeing `first_cents + second_cents == po_total_cents` even for odd totals (e.g., `$101.01` splits into `$50.50` on Day 1 and `$50.51` on Day 15).
- `_run_core_simulation()` verifies per-day continuity and horizon-wide integer-cent conservation (`opening + inflows - po - bills - tax == closing`, `conservation_verified == True`), proving unconditional trough monotonicity (`NET30 >= NET15 >= SPLIT_50_50 >= NET0`) and exact owner-draw solvency (`max_safe_owner_draw_today_cents = max(0, min(opening, trough) - safety_buffer)`).

### 5. Exact Rational Hamilton Largest-Remainder Apportionment (`src/omni_one/packs/landed_cost.py`)
- Shared import shipment costs (`freight + insurance + brokerage + packaging + 3PL receiving`, totaling $T \in \mathbb{Z}_{\ge 0}$ cents) must be apportioned across $N \ge 1$ SKU lines according to nonnegative `Decimal` weights $(w_0, \dots, w_{N-1})$ under any of the four supported allocation bases (`value`, `weight`, `units`, `volume`).
- `apportion_cents(total_cents, weights)` implements the **exact rational Hamilton Largest-Remainder method** using Python's stdlib `fractions.Fraction`:
  1. Convert each validated finite `Decimal` weight $w_i \ge 0$ to an exact rational $W_i = \operatorname{Fraction}(w_i)$ (avoiding any repeating-decimal precision truncation on ratios such as `1/3`, `1/7`, or extreme weight spreads). If $\sum_i W_i = 0$ on a non-empty list, fall back deterministically to uniform weights $W_i = 1$.
  2. Compute exact rational quotas $q_i = \frac{T \cdot W_i}{\sum_{j=0}^{N-1} W_j} \in \mathbb{Q}_{\ge 0}$, exact integer floors $f_i = \lfloor q_i \rfloor = \texttt{q\_i.numerator // q\_i.denominator}$, and exact fractional remainders $r_i = q_i - f_i \in [0, 1)$.
  3. Compute the exact leftover penny count $L = T - \sum_{i=0}^{N-1} f_i \in \{0, \dots, N-1\}$.
  4. Sort candidate buckets by `(-r_i, i)` (largest exact rational remainder first; deterministic lowest-index tie-break) and add `+1` cent to the top $L$ buckets.
- **Mathematical Guarantees:**
  - **Zero orphan pennies:** $\sum_{i=0}^{N-1} a_i \equiv T$ (`apportionment_residual_cents == 0`, `apportionment_verified == True`) holds on every non-empty shipment across all four bases.
  - **Quota-rule fairness:** Every bucket satisfies $\lfloor q_i \rfloor \le a_i \le \lceil q_i \rceil$ (each SKU deviates from its exact unrounded share by strictly less than `$0.01`, eliminating last-line plug distortion).
  - **Deterministic reproducibility:** Exact rational remainder comparison plus lowest-index tie-break yields bit-for-bit identical allocations across platforms, Python builds, and runs.
- The same largest-remainder principle governs proportional channel order-count allocation in `src/omni_one/packs/fee_auditor.py` (`_allocate_orders_proportionally`, with deterministic channel-name tie-breaking).

### Platform-Wide Exact-Arithmetic Matrix

| Engine / Module | Domain | Numeric Representation | Rounding / Apportionment Rule | Enforced Algebraic Invariant |
|---|---|---|---|---|
| `src/omni_one/packs/accounting_ledger.py` | Double-Entry GL (QBO / Xero / Beancount) | Signed integer cents ($\mathbb{Z}$) | `Decimal(str(x))` + `ROUND_HALF_UP` | `total_debits_cents == total_credits_cents` (`balanced is True`) |
| `src/omni_one/packs/fx_normalize.py` | 12-Currency FX Translation (`JPY` = 0dp) | Signed minor units ($\mathbb{Z}, d_B \in \{0,2\}$) | Exact `Decimal` cross-rate + `ROUND_HALF_UP` | `true_profit_minor == gmv - fees - shipping - cogs` (`residual == 0`) |
| `src/omni_one/packs/portfolio_consolidator.py` | Multi-Shop Consolidation & Eliminations | Signed minor units ($\mathbb{Z}, d_B \in \{0,2\}$) | Per-shop FX minor units + symmetric `-E` GMV/COGS | `consolidated_profit == sum(leaf_profits)`, `net_profit_impact_minor == 0` |
| `src/omni_one/packs/fee_auditor.py` | 8-Channel Fee Schedule Audit | Integer cents + exact `Decimal` rates | `ROUND_HALF_UP` + largest-remainder order split | Exact penny-for-penny overcharge recovery (`delta_cents`) |
| `src/omni_one/packs/cash_runway.py` | 1–365d Working-Capital Forecast | Signed integer cents ($\mathbb{Z}$) | `ROUND_HALF_UP` + `SPLIT_50_50` (`T//2`, `T - T//2`) | Per-day & horizon conservation; `NET30 >= NET15 >= SPLIT_50_50 >= NET0` |
| `src/omni_one/packs/cohort_ltv.py` | Cohort Retention & RFM/LTV | Integer cents ($\mathbb{Z}$) | `ROUND_HALF_UP` | Segment & cohort counts/GMV partition totals identically |
| `src/omni_one/packs/tax_season.py` | IRS 1099-K / Schedule C & 1040-ES | Signed integer cents ($\mathbb{Z}$) | `ROUND_HALF_UP` + `divmod(T, 4)` front-loaded split | `residual_cents == 0`; `sum(Q1..Q4) == total_estimated_tax_cents` |
| `src/omni_one/packs/pricing_optimizer.py` | SKU Pricing & Bundle Optimizer | Exact `Decimal` (28-digit ctx) + cents | `ROUND_HALF_UP` to `$0.01` retail grid | Non-regression on profitable SKUs; underwater strictly `> break_even` |
| `src/omni_one/packs/landed_cost.py` | Multi-SKU Landed Cost & Tariff Shield | Integer cents + exact `Fraction` quotas | **Hamilton largest-remainder** (`apportion_cents`) | `sum(allocated_shared_cents) == total_shared_cents` (`residual == 0`) |
| `src/omni_one/packs/dead_stock.py` | Dead-Stock Bleed & Clearance Ladder | Integer cents ($\mathbb{Z}$) | `ROUND_HALF_UP` + `ROUND_CEILING` clearance floor | `sum(sku.trapped_capital_cents) == total_trapped_capital_cents` |

### Architecture Comparison Summary

| Criterion | Binary IEEE-754 `float` | Independent `Decimal` Rounding + Last-Line Plug | **Exact Integer Minor Units + Rational Hamilton Apportionment (Chosen)** |
|---|---|---|---|
| Exact sum conservation (`residual == 0`) | **Fails** (`±$0.01–$0.05` drift) | Holds via arbitrary plug | **Mathematically guaranteed in $\mathbb{Z}$** |
| Quota-rule fairness ($\|a_i - q_i\| < 1\text{ cent}$) | **No** | **No** (last bucket absorbs up to $\pm N/2$ cents) | **Yes** ($\lfloor q_i \rfloor \le a_i \le \lceil q_i \rceil$) |
| Zero-decimal currency safety (`JPY`) | Corrupted by `/ 100` | Easy to regress | **Native $d_B \in \{0, 2\}$ per currency** |
| Exact tie-breaking on repeating fractions (`1/3`, `1/7`) | Order- and arch-dependent | Truncated at `Decimal` precision | **Exact rational `Fraction` comparison + deterministic tie-break** |
| Zero external dependencies (`$0`, offline) | Yes | Yes | **Yes (Python stdlib `decimal` + `fractions`)** |

---

## Consequences

### Positive
- **Zero-penny-drift CPA interoperability:** Double-entry exports (QBO CSV, Xero CSV, Beancount), Schedule C reconciliations, Form 1040-ES quarterly vouchers, consolidated multi-currency roll-ups, and landed-cost schedules foot to exact `0` minor-unit residual without manual plug lines.
- **Fair, deterministic cost allocation:** Hamilton largest-remainder apportionment in exact `fractions.Fraction` distributes freight, insurance, brokerage, packaging, and 3PL receiving across any number of SKUs and any weight ratio with `< $0.01` deviation from exact rational shares and zero orphan pennies.
- **Continuous algebraic proof coverage:** Every invariant is enforced not only by unit examples but by **1,800+ seedable randomized property/fuzz trials** across `tests/unit/test_property_invariants.py` (v1) and `tests/unit/test_property_invariants_v2.py` (v2), completing offline in seconds.

### Trade-offs & Mitigations
- **Per-module conversion helpers (`_to_cents`, `_decimal_to_minor`):** Keeping lightweight stdlib conversion helpers local to each pack preserves zero-coupling pure-sidecar isolation ([ADR-0002](./0002-pure-sidecar-contract-stability.md)) at the cost of a small amount of boilerplate. *Mitigation:* Every pack follows the exact `Decimal(str(float))` + `ROUND_HALF_UP` convention and is verified uniformly by the platform property suites.
- **Unit-cost display rounding vs. line-total minor units:** In `landed_cost.py`, a SKU's `total_landed_cents` is exact in $\mathbb{Z}$, while `true_landed_unit_cost_usd` (`total_landed / units`) is displayed rounded to `$0.01` for catalog import. *Mitigation:* Downstream margin and tariff-defense formulas operate on the exact `Decimal` unit cost (`(Decimal(line_landed_cents) / 100) / units_dec`) before final `$0.01` display quantization, and line-level integer-cent fields (`allocated_shared_cents`, `duty_cents`, `total_landed_cents`) are always emitted alongside USD floats.
- **Alabama paradox awareness in Hamilton apportionment:** While Hamilton's largest-remainder method is mathematically optimal for fixed-total apportionment (minimizing $L_1$, $L_2$, and $L_\infty$ deviation from exact quotas), adding a penny to `total_cents` can theoretically shift a remainder penny between buckets with close fractional remainders. *Mitigation:* Shared shipment costs are fixed per invoice/shipment (never incrementally stepped seat-by-seat), and exact `Fraction` sorting with index tie-breaking ensures strict determinism for every shipment.

---

## Verification

| Invariant / Proof Domain | Source Module(s) | Enforcing Test Suite(s) |
|---|---|---|
| VCP RFC-6962 Merkle, RFC-8785 JCS, Double-Entry Ledger (QBO/Xero/Beancount round-trip), Close Diff Bridge (1,060+ trials) | `src/omni_one/core/proof.py`, `src/omni_one/packs/accounting_ledger.py`, `src/omni_one/packs/close_diff.py` | `tests/unit/test_property_invariants.py`, `tests/unit/test_accounting_ledger.py` |
| FX 12-Currency Identity incl. zero-decimal `JPY` (200 trials) | `src/omni_one/packs/fx_normalize.py` | `tests/unit/test_property_invariants_v2.py`, `tests/unit/test_fx_normalize.py` |
| 8-Channel Fee Auditor Exact Penny Recovery (120 trials) | `src/omni_one/packs/fee_auditor.py` | `tests/unit/test_property_invariants_v2.py`, `tests/unit/test_fee_auditor.py` |
| Portfolio Merkle Permutation, Elimination Invariance & 1-Cent Tamper Sensitivity (80 trials) | `src/omni_one/packs/portfolio_consolidator.py` | `tests/unit/test_property_invariants_v2.py`, `tests/unit/test_portfolio_consolidator.py` |
| Cash Runway Per-Day Conservation, `SPLIT_50_50` Cent Split, Terms Monotonicity & Solvency Bound (120 trials) | `src/omni_one/packs/cash_runway.py` | `tests/unit/test_property_invariants_v2.py`, `tests/unit/test_cash_runway.py` |
| Cohort Retention Zero-PII & Exact Partition Conservation (80 trials) | `src/omni_one/packs/cohort_ltv.py` | `tests/unit/test_property_invariants_v2.py`, `tests/unit/test_cohort_ltv.py` |
| IRS 1099-K / Schedule C Conservation & Exact 4-Quarter 1040-ES Penny Splits (120 trials) | `src/omni_one/packs/tax_season.py` | `tests/unit/test_property_invariants_v2.py`, `tests/unit/test_tax_season.py` |
| SKU Pricing Non-Regression, Underwater Escape & Bundle Savings (100 trials) | `src/omni_one/packs/pricing_optimizer.py` | `tests/unit/test_property_invariants_v2.py`, `tests/unit/test_pricing_optimizer.py` |
| Exact Rational Hamilton Apportionment (`apportion_cents`, `apportionment_residual_cents == 0`) & Dead-Stock Conservation | `src/omni_one/packs/landed_cost.py`, `src/omni_one/packs/dead_stock.py` | `tests/unit/test_landed_cost.py`, `tests/unit/test_dead_stock.py` |

```bash
ruff check tests/unit/test_property_invariants.py tests/unit/test_property_invariants_v2.py
PYTHONPATH=src python3 -m pytest \
  tests/unit/test_property_invariants.py \
  tests/unit/test_property_invariants_v2.py \
  tests/unit/test_landed_cost.py \
  tests/unit/test_dead_stock.py -v
python3 scripts/check_docs_links.py
```
