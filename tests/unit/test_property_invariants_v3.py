"""Full-Platform Deterministic Algebraic Property & Fuzz Invariant Suite (v2.8–v4.1).

Stdlib-only, seedable (`random.Random(seed)`) property-based fuzz suite proving
3,424 deterministic randomized algebraic, cryptographic, working-capital, recurring-revenue,
multi-state tax compliance, multi-processor payout reconciliation, chargeback-defense,
GAAP 3-statement financial tie-out, multi-warehouse inventory rebalancing, B2B AR aging & CECL,
promo/discount-stacking margin-erosion, FP&A budget-vs-actuals & price/volume variance,
supplier OTIF scorecard & unit cost-creep, employer payroll burden & marginal-bracket commission,
parcel carrier DIM-weight & GSR recovery, startup cap table SAFE/note dilution & exit waterfall,
multi-entity intercompany elimination & ASC 830 FX consolidation, multi-facility debt schedule
& bank covenant SOFR rate-shock, ASC 606 deferred revenue waterfall & multi-element SSP
recognition, corporate treasury FDIC sweep & ACT/360 T-Bill yield ladder, ASC 330 inventory
valuation & 3-method COGS cost-flow (FIFO/LIFO/WAC + LCNRV), ASC 740 corporate tax provision
(Schedule M-1 / IRC §41 R&D credit / IRC §6655 safe-harbor), 8-engine Board Deck & Investor
Governance Merkle-of-Merkles orchestrator, ASC 842 / IFRS 16 lease accounting (ROU asset,
liability amortization, maturity tie-out, ST/LT split & CPA journal), and M&A / fundraising
CAPM WACC DCF valuation (UFCF conservation, dual terminal value, EV-to-equity bridge, 5x5
sensitivity monotonicity & Football Field triangulation) invariants across ALL 26 Omni-One
v2.8–v4.1 engines (pushing Omni-One's combined platform mathematical proof count past the
historic 5,004+ proofs milestone — 5,000+ Proofs Milestone!):

1. **Landed-Cost Apportionment & Tariff Monotonicity** (100 trials):
   - Exact rational Hamilton Largest-Remainder cent conservation (`0`-cent residual across
     1–12 SKUs, FOB prices, weights, volumes, freight, insurance, brokerage, packaging,
     3PL receiving, and HTS duty rates under all `SUPPORTED_ALLOCATION_BASES`:
     `value`, `weight`, `units`, `volume`).
   - Duty-rate monotonicity: strictly increasing one SKU's HTS duty rate monotonically
     increases or preserves its total landed cost, preserves every other SKU's landed cost,
     and never decreases total shipment duty.
   - Strict non-mutation of input items & shock schedules.
2. **Dead-Stock Trapped Capital Conservation & Markdown Ladder** (100 trials):
   - Exact trapped capital conservation across all 5 aging buckets (`DEAD_STOCK`,
     `SLOW_MOVER`, `OVERSTOCK`, `HEALTHY`, `FAST_MOVER`):
     `dead_and_slow_capital_cents + overstock_capital_cents + healthy_and_fast_capital_cents
     == total_trapped_capital_cents` (`capital_conservation_verified is True`).
   - Liquidation recovery bounds (`0 <= recoverable <= retail_value`), cash-positive
     clearance floor soundness, and markdown ladder monotonicity (higher discount pct
     monotonically lowers or preserves clearance price and net unit proceeds).
   - Strict non-mutation of inputs.
3. **Ad-Spend ROAS/POAS Zero-Sum Budget Reallocation & Reciprocal Bounds** (100 trials):
   - Exact zero-sum Hamilton budget reallocation conservation (`budget_conservation_verified is True`,
     `sum(after_spend_cents) == sum(before_spend_cents)` whenever profitable recipients exist,
     and `sum(after_spend_cents) + cash_retained_cents == sum(before_spend_cents)` across all
     2–10 campaign portfolios with contribution margins `15%–85%`).
   - Exact `break_even_roas` reciprocal relationship with contribution margin
     (`break_even_roas * margin_ratio ≈ 1.0`) and contribution-margin monotonicity
     (higher contribution margin strictly lowers or preserves break-even ROAS & target ROAS).
   - Strict non-mutation of inputs.
4. **Autonomous CFO Orchestrator Parametric & 10-Engine RFC-6962 Tamper Matrix** (64 trials):
   - 30 parametric trials across randomized `opening_cash_usd` (`0..50000`) &
     `income_tax_rate_pct` (`0..50`) covering both golden demo mode and randomized custom
     closes: `verify_cfo_brief(brief)["verified"] is True` (8/8 checks),
     `impact_conservation_verified is True`, `sum(pillars.values()) == cfo_health_score`,
     `0 <= cfo_health_score <= 100`, `sum(a["impact_30d_cents"]) == total_30d_impact_cents`.
   - 34 cryptographic tamper sensitivity trials spanning ALL 10 engines: single-byte mutation
     in ANY engine summary dict (10), single-hex-nibble flip in ANY leaf hash (10),
     attacker-forged summary+digest+leaf against frozen `cfo_brief_merkle_root` (10),
     plus Merkle root, action-cent conservation, total-impact conservation, and health-pillar
     tampers (4) — ALL rejected 100% by `verify_cfo_brief()` with non-empty `failed_checks`.
5. **Subscription MRR/ARR Waterfall & Retention Invariants** (130 trials):
   - Across randomized 1–25 subscriber ledgers spanning all 8 `SUBSCRIPTION_STATUSES`
     (`ACTIVE`, `NEW`, `EXPANDED`, `REACTIVATED`, `CONTRACTED`, `CHURNED`, `DUNNING`, `PAUSED`):
     - Exact integer-cent MRR waterfall conservation
       (`starting + new + expansion + reactivation - contraction - churned == ending`,
       `mrr_conservation_verified is True`).
     - Exact `arr_cents == ending_mrr_cents * 12`.
     - Exact retention bounds (`0.0 <= grr_pct <= 100.0`, and `grr_pct <= nrr_pct` whenever
       `starting_mrr_cents > 0`).
     - Finite `quick_ratio` (never `NaN`/`Inf`) and strict non-mutation.
6. **US 50-State (+ DC) Economic Nexus Conservation, Monotonicity & Rules** (130 trials):
   - 100 randomized multi-state + international unmapped order sets spanning all 51 US
     jurisdictions:
     - Exact cross-state + unmapped gross/taxable sales & order conservation
       (`sales_conservation_verified is True`, `sales_residual_cents == 0`).
     - Registration monotonicity: adding any `TRIGGERED` state to `registered_states` drops
       its exposure to `0` and strictly reduces (or preserves if 0 taxable)
       `total_estimated_exposure_cents`.
   - 30 randomized NOMAD invariance & New York `SALES_AND_TXNS` conjunction trials:
     - NOMAD invariance: `$1M–$10M` sales into `AK`, `DE`, `MT`, `NH`, `OR` ALWAYS yield
       `EXEMPT_NO_SALES_TAX` and `0` cents exposure.
     - New York `SALES_AND_TXNS` conjunction: `$600k` / `99` orders and `$400k` / `500` orders
       stay non-triggered, while `$500k` / `100` orders triggers `TRIGGERED`.
   - Strict non-mutation of inputs.
7. **Multi-Processor Payout Reconciliation & CPA Clearing Journal Tie-Out** (130 trials):
   - Across randomized 1–12 multi-processor settlement batches spanning all 7
     `SUPPORTED_PROCESSORS` with matched, short-paid, over-paid, missing/in-transit, and
     orphaned bank deposits (both dict-wrapper and two-arg call conventions, including
     Pass-2 processor+amount matching without explicit `payout_id`):
     - All 4 exact penny conservation identities (`reconciliation_conservation_verified is True`,
       `0c` drift).
     - Exact balanced CPA clearing-account double-entry journal
       (`clearing_journal_balanced is True`, `debits_cents == credits_cents`, `imbalance_cents == 0`).
     - Exact per-processor `by_processor` rollup conservation across all monetary & count totals.
     - Strict `copy.deepcopy` non-mutation of input `batches` and `bank_deposits`.
8. **Visa VAMP / Mastercard ECP Chargeback Shield, Loss Conservation & Zero-PII Proof** (130 trials):
   - Across randomized order/return/chargeback event streams (10–600 orders, 0–25 returns,
     0–12 chargebacks across all `REASON_CODES` & `DISPUTE_STATUSES`, randomized
     `dispute_fee_usd` in `[0, 35]`) with injected synthetic PII emails and names:
     - Exact integer-cent combined-loss conservation (`loss_conservation_verified is True`,
       `return_amount_cents + chargeback_principal_cents + chargeback_fee_cents == total_combined_loss_cents`).
     - Zero-PII-Leak cryptographic invariant (`pii_redacted is True`, zero synthetic PII leakage
       in `json.dumps(report)` across 130/130 trials plus sampled terminal & Markdown renders).
     - Visa VAMP / Mastercard ECP monotonicity under +1 OPEN chargeback injection (`dispute_rate_bps`
       monotonically non-decreasing; `disputes_until_visa_breach` and
       `disputes_until_mastercard_breach` monotonically non-increasing and `>= 0`).
     - Strict `copy.deepcopy` non-mutation of input `events`.
9. **GAAP 3-Statement Financial Package & 4-Way Exact-Cent Tie-Out Proof** (130 trials):
   - Across 130 randomized balanced opening balance sheets (`opening_assets == opening_liabilities
     + opening_equity`, spanning accumulated deficit negative retained earnings, zero debt,
     zero current liabilities, asset disposal gains & losses, profitable & net-loss periods,
     tax rates `0%–45%`, CapEx, debt proceeds/repayments, equity contributions & owner draws):
     - Exact 4-Way GAAP Tie-Out (`balance_sheet_balanced is True`, `retained_earnings_reconciled
       is True`, `cash_flow_reconciled is True`, `three_statement_tied_out is True`,
       `tie_out["balance_sheet_imbalance_cents"] == 0`).
     - Exact Cash Bridge (`beginning_cash + operating_cf + investing_cf + financing_cf ==
       ending_cash == balance_sheet.cash`).
     - Exact Safe Ratios (every non-None ratio is `math.isfinite`, never `NaN`/`Inf`).
     - Unbalanced-opening rejection on every 10th trial (13 samples): perturbing opening cash
       by `+$0.01` strictly raises `ValueError`.
     - Strict `copy.deepcopy` non-mutation of input `period_data`.
10. **Multi-Warehouse Inventory Rebalancer: Unit Conservation, ROI Gate & Monotonicity** (130 trials):
    - Across 130 randomized multi-warehouse networks (2–6 fulfillment nodes × 1–6 SKUs,
      randomized on-hand, demand, volatility, lead times, lane costs, unit prices & costs,
      all 4 `SERVICE_LEVEL_Z` service levels `0.90/0.95/0.98/0.99`, testing both dict-with-lanes
      and flat-list modes):
      - Exact per-SKU unit conservation (`unit_conservation_verified is True` AND independently
        verified `sum(before_on_hand) == sum(after_on_hand)` with `0` units created/lost).
      - Exact financial conservation (`financial_conservation_verified is True`,
        `total_net_roi_cents == total_avoided_profit_cents - total_transfer_cost_cents`).
      - Strict positive-ROI transfer gate: EVERY recommended transfer satisfies `qty > 0`,
        `avoided_stockout_profit_cents > transfer_cost_cents`, and `net_roi_cents > 0`.
      - Service-level monotonicity (sampled every 5th trial, 26 samples): raising
        `service_level` from `0.90` -> `0.99` monotonically increases or preserves
        `safety_stock` and `reorder_point` for EVERY `(node_id, sku)` cell.
      - Strict `copy.deepcopy` non-mutation of inputs.
11. **B2B Wholesale AR Aging, ASC 326 CECL Allowance & Credit Shield** (140 trials):
    - Across 140 randomized B2B AR ledgers (1–10 wholesale accounts, 1–25 invoices spanning
      all 5 GAAP aging buckets `CURRENT`, `DAYS_1_30`, `DAYS_31_60`, `DAYS_61_90`, `DAYS_OVER_90`,
      partial payments, fully paid invoices, zero-sales `dso_days is None` edge cases,
      randomized credit limits & manual holds, both dict-wrapper and flat-list modes):
      - Exact bucket & account AR conservation (`ar_conservation_verified is True`,
        `sum(buckets) == sum(accounts) == total_open_ar_cents`, `0c` drift).
      - Exact CECL allowance conservation (`allowance_conservation_verified is True`,
        `sum(bucket_allowances) == bad_debt_allowance_cents`,
        `net_realizable_ar_cents == total_open_ar_cents - bad_debt_allowance_cents`,
        `0 <= bad_debt_allowance_cents <= total_open_ar_cents`).
      - Aging Monotonicity (sampled every 5th trial, 28 samples): advancing `as_of_date` by
        `+35 days` monotonically increases or preserves `past_due_cents` and
        `bad_debt_allowance_cents` (strictly rising CECL tier rates `0.5% < 2% < 8% < 25% < 65%`)
        and monotonically decreases or preserves `net_realizable_ar_cents`.
      - Strict `copy.deepcopy` non-mutation of inputs.
12. **Promo, Coupon & Discount-Stacking Margin-Erosion Auditor** (140 trials):
    - Across 140 randomized promo order ledgers (1–30 orders spanning full-price, single-code,
      2-code stacked, and 3-code stacked orders with odd-cent splits, restricted VIP/employee
      codes, negative-margin bleed orders, `max_discount_cap_pct` in `[5, 50]`,
      `min_margin_floor_pct` in `[5, 40]`, `period_days` in `[1, 30]`, both wrapper-dict
      and flat-list inputs):
      - Exact Hamilton Largest-Remainder stacked-code discount conservation
        (`discount_conservation_verified is True`,
        `sum(c["discount_cents"] for c in by_code) == total_discount_cents`, `0c` residual
        even across 2-code and 3-code odd-cent splits, plus per-order `<= 1c` Hamilton spread).
      - Exact net profit conservation (`profit_conservation_verified is True`,
        `sum(o["net_profit_cents"]) == total_net_profit_cents`, `0c` residual).
      - Cap Monotonicity (sampled every 5th trial, 28 samples): tightening `max_discount_cap_pct`
        by `-10` percentage points (floored at `0%`) monotonically increases or preserves
        `excess_discount_above_cap_cents`.
      - Strict `copy.deepcopy` non-mutation of inputs.
13. **FP&A Operating Budget-vs-Actuals, Price/Volume & Full-Year Reforecast** (140 trials):
    - Across 140 randomized operating P&L plans (1–12 lines mixing `REVENUE` & `EXPENSE` across
      all 4 categories `REVENUE`, `COGS`, `OPEX`, `BELOW_LINE`, plus 0–8 SKU price/volume lines
      covering zero-budget, zero-actual, favorable volume + unfavorable price, and favorable
      price + unfavorable volume):
      - Exact 3-way FP&A `0c` conservation (`variance_conservation_verified is True`,
        `pv_conservation_verified is True`, `reforecast_conservation_verified is True`).
      - Exact sign-flip symmetry (sampled every 5th trial, 28/28 samples): raising an `EXPENSE`
        line's `ytd_actual` by `+delta_c` strictly decreases `net_income_impact_cents` and
        `full_year_reforecast_net_income_cents` by the exact same `-delta_c` cent delta (and
        raising a `REVENUE` line increases both by `+delta_c`).
      - Strict `copy.deepcopy` non-mutation of inputs.
14. **Supplier OTIF Scorecard (100-Pt) & Unit Cost-Creep Auditor** (140 trials):
    - Across 140 randomized procurement ledgers (1–20 POs across 1–6 suppliers with randomized
      ordered/received/defect quantities `0 <= defect <= received`, promised & actual lead times,
      contract & actual unit costs including negative cost creep = supplier savings, zero-defect
      lots, late shipments, short fills, and both list and wrapper-dict inputs):
      - Exact `0c` cost-creep & defect-loss conservation (`creep_conservation_verified is True`,
        `total_net_cost_creep_cents == total_actual_spend_cents - total_contract_spend_cents`,
        `total_recoverable_cents == total_overcharge_cents + total_defect_loss_cents`).
      - Exact 100-pt scorecard component conservation (`score_conservation_verified is True`,
        `sum(component_pts.values()) == score` in `0..100` for EVERY supplier).
      - Cost-Creep Monotonicity (sampled every 5th trial, 28/28 samples): raising one PO's
        `actual_unit_cost` by `+$1.00` increases `total_actual_spend_cents` and
        `total_net_cost_creep_cents` by exactly `+received_qty * 100c`, and monotonically lowers
        or preserves that supplier's `cost_discipline_pts` & overall `score`.
      - Strict `copy.deepcopy` non-mutation of inputs.
15. **Employer Payroll Burden, Wage Caps & Marginal-Bracket Commissions** (140 trials):
    - Across 140 randomized payroll rosters (1–12 employees across departments, randomized
      base pay, overtime, sales & refund clawbacks spanning all 3 marginal commission brackets
      `$0`, `$25k`, `$75k`, `$120k+`, randomized `ytd_wages_prior` below/across/above `$7,000`
      FUTA cap and `$168,600` FICA SS cap, direct vs indirect labor, zero-revenue edge cases,
      and 70/70 dict-wrapper vs flat-list modes):
      - Exact `0c` payroll conservation (`payroll_conservation_verified is True`,
        `total_fully_loaded_cents == total_gross_pay_cents + total_employer_burden_cents`,
        exact department & direct/indirect sums).
      - Exact balanced double-entry accrual journal (`journal_balanced is True`,
        `debits_cents == credits_cents == total_fully_loaded_cents`, `imbalance_cents == 0`).
      - Exact wage-cap bounds for EVERY employee (`fica_ss_cents <= round_half_up(max(0, 16860000 - ytd_prior) * 6.2 / 100)`
        and `futa_suta_cents <= round_half_up(max(0, 700000 - ytd_prior) * 3.4 / 100)`).
      - Marginal Bracket Continuity & Clawback Monotonicity (sampled every 5th trial, 28/28
        samples): increasing `gross_sales` by `+$1.00` monotonically increases or preserves
        `net_commission_cents` with marginal jump `<= 12c` (zero cliff jumps!), and increasing
        `refund_clawback` monotonically decreases or preserves `net_commission_cents`.
      - Strict `copy.deepcopy` non-mutation of inputs.
16. **Parcel Shipping Carrier, DIM-Weight Ceiling & Non-Overlapping Recovery Auditor** (140 trials):
    - Across 140 randomized parcel invoice batches (1–25 shipments across all 4 carriers
      `UPS`, `FedEx`, `USPS`, `DHL` with randomized dims `0..36 in`, actual weights `0.5..60 lb`,
      billed amounts, GSR late minutes, duplicate flags, disputed surcharges, rightsized costs,
      alternative carrier rates, simultaneous overlapping flags GSR + DIM + Rate-Shop on the
      same shipment, and 70/70 list vs wrapper-dict inputs):
      - Exact `0c` shipping conservation (`shipping_conservation_verified is True`,
        `total_recoverable_cents == total_claimable_refund_cents + total_optimization_savings_cents`,
        exact `by_carrier` billed/refund/optimization sums).
      - Strict Non-Double-Counting Upper Bound for EVERY shipment AND globally
        (`claimable_refund_cents + optimization_savings_cents <= billed_cents`).
      - DIM Divisor Monotonicity (sampled every 5th trial, 28/28 samples): increasing
        `dim_divisor` from `139` -> `166` monotonically decreases or preserves `dim_weight_lbs`
        and `billable_weight_lbs` for EVERY shipment.
      - Strict `copy.deepcopy` non-mutation of inputs.
17. **Startup Cap Table, SAFE/Convertible Note Dilution & Exit Waterfall** (140 trials):
    - Across 140 randomized priced financing rounds (randomized pre-round holder share counts,
      0–3 post-money & pre-money SAFEs with varying caps & discounts, 0–2 convertible notes with
      varying principal/interest/days, pre-money valuations `$3M–$50M`, new money `$500k–$15M`,
      target option pools `0%–20%`, liquidation preference multiples `1.0x–2.0x`, participating
      vs non-participating preferred, and multiple exit scenarios `$0` / down-round / mid-exit /
      hypergrowth exit):
      - Exact integer share conservation (`share_conservation_verified is True`,
        `sum(h["shares"] for h in post_round_holders) == total_fully_diluted_shares`,
        `option_pool_top_up_shares >= 0`).
      - Exact Hamilton `10,000` bps ownership conservation (`ownership_conservation_verified is True`,
        `sum(h["ownership_bps"] for h in post_round_holders) == 10000`).
      - Exact `0c` exit waterfall proceeds conservation across every exit scenario
        (`exit_conservation_verified is True`, `sum(p["payout_cents"]) == exit_valuation_cents`,
        all `payout_cents >= 0`).
      - Deterministic 64-hex RFC-6962 `cap_table_merkle_root` across repeated calls.
      - Founder Payout Monotonicity (every trial's sorted exit ladder plus dedicated 28-sample
        paired probe): `payout(exit_hi) >= payout(exit_lo)` with zero regression.
      - Strict `copy.deepcopy` non-mutation of inputs.
18. **Multi-Entity Intercompany Elimination & ASC 830 FX Consolidation** (140 trials):
    - Across 140 randomized multi-entity corporate consolidations (2–4 locally balanced legal
      entities spanning `USD`, `GBP`, `EUR`, `CAD`, `JPY`, randomized `avg_fx_rate`,
      `closing_fx_rate`, and `historical_fx_rate`, balanced local IS & BS accounts including
      accumulated deficits, and randomized intercompany pairs across `inventory_sale` +
      `unrealized_inventory_profit`, `royalty`, matched & mismatched `ar_ap`, and `loan`):
      - Exact 5-way `0c` accounting proofs: `all_entities_balanced is True`,
        `eliminations_balanced is True` (`total_elim_debits_cents == total_elim_credits_cents`),
        `consolidated_balanced is True` (`consolidated_assets == consolidated_liabilities + equity`),
        `consolidation_conservation_verified is True` (entity sum + elimination == consolidated
        line-by-line across every IS & BS line), and `cta_conservation_verified is True`
        (`consolidated_cta_cents == sum(entity_cta_cents)`).
      - Deterministic 64-hex RFC-6962 `consolidation_merkle_root` invariant to repeated calls
        AND arbitrary permutations of `entities` and `intercompany_pairs`.
      - Strict `copy.deepcopy` non-mutation of inputs.
19. **Multi-Facility Debt Schedule, Bank Covenants & SOFR Rate-Shock Engine** (140 trials):
    - Across 140 randomized corporate credit portfolios (varied EBITDA, cash, current
      assets/liabilities, CapEx, cash taxes, monthly GMV, base SOFR, `sofr_shock_bps` in
      `0..+500`, and 1–4 facilities mixing `TERM_LOAN`, `REVOLVER`, `RBF`, and `EQUIPMENT_LEASE`
      with varied principals, fixed/floating rates including `0%`, remaining terms `6–60` months,
      RBF factor rates `1.05x–1.30x`, and GMV remittance percentages `5%–25%`):
      - Exact `0c` amortization conservation (`amortization_conservation_verified is True`,
        every amortizing facility clears to exact `ending_balance_cents == 0`,
        `sum(principal_cents) == opening_principal_cents`, and `opening - principal == ending`
        on every row).
      - Exact `0c` debt-service & total-debt conservation (`debt_service_conservation_verified
        is True`, `annual_debt_service == annual_principal + annual_interest + annual_fees`,
        `total_debt_cents == sum(opening_principal_cents)`).
      - Exact balanced monthly CPA debt-service journal (`journal_balanced is True`,
        `total_debits_cents == total_credits_cents`).
      - Rate-Shock Monotonicity across the `+0/+100/+200/+300 bps` ladder (and any custom
        `sofr_shock_bps`): `interest(+300) >= interest(+200) >= interest(+100) >= interest(+0)`
        and `dscr(+300) <= dscr(+200) <= dscr(+100) <= dscr(+0)`.
      - Deterministic 64-hex RFC-6962 `debt_merkle_root` across repeated calls.
      - Strict `copy.deepcopy` non-mutation of inputs.
20. **ASC 606 Deferred Revenue Waterfall & Multi-Element SSP Recognition Engine** (140 trials):
    - Across 140 randomized multi-contract ASC 606 portfolios (1–4 contracts mixing
      multi-element SSP bundles with bundled discounts & premiums, `POINT_IN_TIME`, `MILESTONE`,
      `RATABLE_MONTHLY` including prime month counts `3, 5, 7, 11, 13, 18, 24`,
      `GIFT_CARD_BREAKAGE` with `0%–15%` breakage & multi-month redemptions, and random credit
      memos/refunds across randomized `report_period`s):
      - Exact 5-way `0c` ASC 606 conservation proofs: `ssp_conservation_verified is True`
        (`sum(allocated_price_cents) == net_transaction_price_cents`),
        `recognition_conservation_verified is True` (`sum(recognized_cents) +
        remaining_deferred_cents == allocated_price_cents`, plus `<= 1c` Hamilton spread on
        `RATABLE_MONTHLY`), `rollforward_conservation_verified is True` (`beginning + billings -
        credit_memos - recognized == ending` and `month[i].beginning == month[i-1].ending`),
        `liability_split_verified is True` (`short_term_deferred_cents + long_term_deferred_cents
        == ending_deferred_cents`), and `journal_balanced is True` (`total_debits_cents ==
        total_credits_cents`).
      - Deterministic 64-hex RFC-6962 `revrec_merkle_root` across repeated calls.
      - Strict `copy.deepcopy` non-mutation of inputs.
21. **Corporate Treasury, FDIC Sweep & ACT/360 US T-Bill Yield Ladder Optimizer** (140 trials):
    - Across 140 randomized multi-bank corporate cash portfolios (1–4 depository accounts across
      distinct & shared bank charters, balances `$0–$5,000,000`, APYs `0.00%–4.50%`, randomized
      operating cash floors & upcoming 30d obligations, state tax rates `0.0%–13.3%`, federal
      tax rates `0.0%–37.0%`, and `FDIC_SWEEP_NETWORK`, `GOV_MMF`, and 4W/13W/26W `US_TBILL`
      destinations):
      - Exact 5-way `0c` treasury proofs: `sweep_conservation_verified is True`
        (`sum(post_cents) == sum(pre_cents) == total_cash_cents`),
        `transfer_conservation_verified is True` (`sum(out) == sum(in)` and exact transfer
        replay reproduces every post-sweep balance), `fdic_compliance_verified is True`
        (every depository charter `<= fdic_cap` and `post_uninsured_cents == 0`),
        `liquidity_floor_verified is True` (`post_t0_liquid >= min(required_liquid, total_cash)`),
        and `journal_balanced is True` (`total_debits_cents == total_credits_cents`).
      - Yield improvement / non-degradation (`post_gross >= pre_gross`, `post_after_tax >=
        pre_after_tax`, `yield_pickup_bps >= 0`), exact ACT/360 T-Bill pricing, and exact
        `state_tax_saved_cents >= 0` (`== 0` whenever `state_tax_rate == 0`).
      - Deterministic 64-hex RFC-6962 `treasury_merkle_root` invariant to repeated calls AND
        arbitrary account/destination permutations.
      - Strict `copy.deepcopy` non-mutation of inputs.
22. **ASC 330 Inventory Valuation, 3-Method Perpetual Cost-Flow & LCNRV Auditor** (140 trials):
    - Across 140 randomized multi-SKU inventory periods (1–4 SKUs per trial with opening layers,
      1–5 chronological purchases & sales strictly enforcing `cumulative_sold <= available`,
      dedicated full-stockout `ending_units == 0`, constant-unit-cost, strictly-rising
      inflationary, deflationary, and markdown LCNRV write-down scenarios across all 3 reporting
      methods `FIFO`/`LIFO`/`WEIGHTED_AVERAGE` and `marginal_tax_rate_pct` in `0%–35%`):
      - Exact 5-way `0c` ASC 330 proofs: `gafs_conservation_verified is True`
        (`opening + purchases == cogs + gross_ending` for every SKU and all 3 methods),
        `unit_conservation_verified is True` (`opening + purchased == sold + ending`, `ending >= 0`),
        `lifo_reserve_verified is True` (`fifo_gross_end - lifo_gross_end == lifo_cogs - fifo_cogs
        == lifo_reserve_cents`), `lcnrv_conservation_verified is True`
        (`net_ending == gross_ending - lcnrv_writedown`, `writedown >= 0`), and
        `journal_balanced is True` (`total_debits_cents == total_credits_cents`).
      - Exact full-stockout zero-dust proof (`ending_units == 0 => gross_ending_cents == 0`
        across FIFO, LIFO, and Moving WAC) and constant-price exact equivalence
        (`FIFO == LIFO == WEIGHTED_AVERAGE` to `0c`).
      - Deterministic 64-hex RFC-6962 `invcost_merkle_root` invariant to repeated calls AND
        arbitrary SKU-order permutations.
      - Strict `copy.deepcopy` non-mutation of inputs.
23. **ASC 740 Corporate Tax Provision, IRC §41 R&D Tax Credit & IRC §6655 Safe-Harbor** (140 trials):
    - Across 140 randomized corporate tax periods (profitable & NOL loss pre-tax book incomes
      `-$400k` to `+$4M` plus `$0` edge cases, federal rates `15%–28%`, state rates `0%–12%`,
      0–4 permanent differences & 0–4 temporary DTA/DTL differences, current & 3-year prior
      QREs spanning `NONE`, 6% startup ASC, and 14% standard ASC + QSB payroll offset elections
      up to/above the `$500k` statutory cap, optional valuation allowances, small-corp vs
      large-corp IRC §6655 safe-harbor rules, and randomized prior-year tax / YTD payments):
      - Exact 5-way `0c` ASC 740 & IRC §6655 proofs: `m1_bridge_verified is True`
        (`pre_tax_book_income + net_permanent + net_temporary == taxable_income`),
        `provision_conservation_verified is True` (`total_tax_provision == current_tax_net +
        net_deferred_tax_expense`), `etr_reconciliation_verified is True` (exact `0c` ETR
        dollar bridge tie-out), `quarterly_schedule_verified is True` (`sum(required_cents)
        == required_annual_safe_harbor_cents` & `<= 1c` Hamilton spread across Q1–Q4), and
        `journal_balanced is True` (`total_debits_cents == total_credits_cents`).
      - Deterministic 64-hex RFC-6962 `taxprov_merkle_root` invariant to repeated calls AND
        arbitrary permanent/temporary difference permutations.
      - Strict `copy.deepcopy` non-mutation of inputs.
24. **8-Engine Board Deck & Investor Governance Merkle-of-Merkles Orchestrator** (140 trials):
    - Across 140 randomized multi-engine governance packets (varying subset & full overrides
      across all 8 orchestrated engines — `financial_statements`, `subscription_metrics`,
      `cash_runway`, `cap_table`, `debt_covenants`, `treasury_sweep`, `rev_rec`,
      `intercompany_consolidation` — plus `company_name`, `quarter`, and `include_html`
      `True`/`False` with >= 40 full Strict-CSP HTML trials):
      - Exact `pillar_count == 8` and `all_subengines_verified is True` across all 140/140 trials.
      - Cryptographic RFC-6962 Merkle-of-Merkles verification (`merkle_chain_verified is True`
        AND independent `verify_board_pack_merkle_chain(res)["verified"] is True`), plus
        dedicated 1-cent child-engine input tamper probes proving every pillar mutation
        mutates both its `child_merkle_root` AND master `board_pack_merkle_root` while
        leaving the other 7 pillars unchanged.
      - Exact 100-point governance rubric (`governance_score_valid is True`, `0 <= score <= 100`,
        `sum(max_points) == 100`, `sum(earned_points) == governance_score`, exact `A/B/C/D/F`
        grade mapping).
      - Strict-CSP Zero-CDN HTML verification (`strict_csp_html_verified is True`, zero
        `http://`/`https://` URLs, zero `.jpg`/`.jpeg` references) on every `include_html=True`
        trial.
      - Repeat-call determinism and strict `copy.deepcopy` non-mutation of inputs.
25. **ASC 842 / IFRS 16 Lease Accounting, ROU Amortization & Maturity Tie-Out** (160 trials):
    - Across 160 randomized multi-lease portfolios (1–4 leases mixing `OPERATING` and
      `FINANCE`, terms `6–84` months spanning all 6 maturity buckets `Year 1..5` + `Thereafter`,
      monthly base rents `$500–$50,000`, annual escalations `0%–8%`, `0–3` free-rent abatement
      months triggering liability accretion, IBRs `0.0%–12.0%` including exact `0.0%`
      zero-discount edge cases, initial direct costs & lease incentives with strict `ROU > 0`,
      and varied `report_month_index` across `1..min_term`):
      - Exact 6-way `0c` ASC 842 proofs: `liability_conservation_verified is True`
        (`sum(principal_reduction) == initial_liability`, `ending_liability == 0`),
        `rou_conservation_verified is True` (`sum(rou_amortization) == initial_rou_asset`,
        `ending_rou == 0`), `straight_line_verified is True` (every Operating lease satisfies
        `sum(total_expense) == sum(cash) + idc - incentives` with `<= 1c` Hamilton spread),
        `maturity_tieout_verified is True` (`sum(maturity_buckets) - imputed_interest ==
        total_initial_lease_liability`), `liability_split_verified is True`
        (`short_term + long_term == total_initial_lease_liability`), and `journal_balanced
        is True` (`total_debits_cents == total_credits_cents`).
      - Deterministic 64-hex RFC-6962 `lease842_merkle_root` invariant to repeated calls AND
        arbitrary lease-order permutations, with strict `copy.deepcopy` non-mutation.
26. **M&A & Fundraising Valuation Engine (CAPM WACC, Dual-TV DCF & 5x5 Sensitivity)** (160 trials):
    - Across 160 randomized 5-year valuation models (varied revenue/EBITDA/D&A/CapEx/ΔNWC
      forecasts, CAPM WACC components Rf `1%–6%`, Beta `0.6–2.2`, ERP `4%–7%`, Size `0%–4%`,
      Kd `3%–12%`, equity/debt weights summing to `100%` including `100%` equity / `0%` debt,
      terminal growth `0.0%–4.5%` strictly `< WACC - 1.5%`, exit EBITDA multiples `5.0x–18.0x`,
      debt & cash balances spanning net-cash, net-debt, and negative-equity distress regimes,
      and varied FD share counts):
      - Exact 4-way valuation proofs: `ufcf_conservation_verified is True`
        (`NOPAT + DA - CapEx - dNWC == UFCF` every year, `0c` drift),
        `dcf_conservation_verified is True` (`ev_gordon == sum(pv_ufcf) + pv_tv_gg` AND
        `ev_exit_mult == sum(pv_ufcf) + pv_tv_mult`, `0c` drift), `ev_bridge_verified is True`
        (`equity_value == ev - total_debt + cash` across EVERY valuation method, `0c` drift),
        and `sensitivity_monotonicity_verified is True` (strict row & column monotonicity
        across the entire 5x5 WACC x Terminal Growth matrix).
      - Paired comparative-statics probes on ALL 160 trials: increasing `wacc_override_pct`
        strictly decreases Gordon EV; increasing `terminal_growth_pct` strictly increases
        Gordon EV; increasing `exit_ebitda_multiple` strictly increases Exit-Multiple EV.
      - Deterministic 64-hex RFC-6962 `valuation_merkle_root`, repeat-call determinism, and
        strict `copy.deepcopy` non-mutation of inputs.
"""
from __future__ import annotations

import copy
import json
import math
import random
import re
from datetime import date, timedelta
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from fractions import Fraction
from typing import Any

from omni_one.core.proof import (
    build_close_proof,
    canonical_json,
    hash_leaf,
    sha256_text,
)
from omni_one.packs.ad_roas import (
    AD_VERDICTS,
    SUPPORTED_AD_CHANNELS,
    analyze_ad_roas,
)
from omni_one.packs.ar_aging import (
    ACCOUNT_STATUSES,
    AGING_BUCKETS,
    AR_AGING_SCHEMA_VERSION,
    CECL_RESERVE_RATES_PCT,
    COLLECTION_STAGES,
    REPORT_STATUSES,
    audit_ar_aging,
)
from omni_one.packs.board_pack import (
    BOARD_PACK_HTML_CSP,
    BOARD_PACK_SCHEMA_VERSION,
    BOARD_PACK_STATUSES,
    GOVERNANCE_GRADES,
    PILLAR_ENGINE_IDS,
    PILLAR_WEIGHTS,
    RESOLUTION_SEVERITIES,
    demo_board_pack_payload,
    generate_board_pack,
    verify_board_pack_merkle_chain,
)
from omni_one.packs.budget_variance import (
    BUDGET_SCHEMA_VERSION,
    BUDGET_STATUSES,
    LINE_CATEGORIES,
    LINE_KINDS,
    VARIANCE_DIRECTIONS,
    analyze_budget_variance,
)
from omni_one.packs.cap_table import (
    CAP_TABLE_STATUSES,
    CONVERSION_TRIGGERS,
    simulate_cap_table,
)
from omni_one.packs.cap_table import (
    SCHEMA_VERSION as CAP_TABLE_SCHEMA_VERSION,
)
from omni_one.packs.cfo_orchestrator import (
    build_cfo_brief,
    verify_cfo_brief,
)
from omni_one.packs.chargeback_shield import (
    DISPUTE_STATUSES,
    MASTERCARD_ECP_STATUSES,
    OVERALL_STATUSES,
    REASON_CODES,
    VISA_VAMP_STATUSES,
    audit_chargeback_shield,
    render_chargeback_markdown,
    render_chargeback_terminal,
)
from omni_one.packs.dead_stock import (
    STOCK_CLASSIFICATIONS,
    analyze_dead_stock,
)
from omni_one.packs.debt_covenants import (
    ALERT_CODES as DEBT_ALERT_CODES,
)
from omni_one.packs.debt_covenants import (
    COVENANT_CODES,
    DEBT_CHART_OF_ACCOUNTS,
    DEBT_COVENANTS_STATUSES,
    FACILITY_TYPES,
    audit_debt_covenants,
)
from omni_one.packs.debt_covenants import (
    SCHEMA_VERSION as DEBT_SCHEMA_VERSION,
)
from omni_one.packs.financial_statements import (
    STATEMENTS_SCHEMA_VERSION,
    build_financial_statements,
)
from omni_one.packs.intercompany_consolidation import (
    ALERT_CODES as INTERCO_ALERT_CODES,
)
from omni_one.packs.intercompany_consolidation import (
    CONSOLIDATION_STATUSES,
    ELIMINATION_CHART_OF_ACCOUNTS,
    INTERCO_SCHEMA_VERSION,
    consolidate_intercompany,
)
from omni_one.packs.inventory_costing import (
    ALERT_CODES as INVCOST_ALERT_CODES,
)
from omni_one.packs.inventory_costing import (
    COSTING_METHODS,
    INVENTORY_CHART_OF_ACCOUNTS,
    INVENTORY_COSTING_STATUSES,
    audit_inventory_costing,
)
from omni_one.packs.inventory_costing import (
    SCHEMA_VERSION as INVCOST_SCHEMA_VERSION,
)
from omni_one.packs.landed_cost import (
    DEFAULT_TARIFF_SCHEDULES,
    SUPPORTED_ALLOCATION_BASES,
    compute_landed_costs,
)
from omni_one.packs.lease_accounting import (
    ALERT_CODES as LEASE_ALERT_CODES,
)
from omni_one.packs.lease_accounting import (
    ALERT_SEVERITIES as LEASE_ALERT_SEVERITIES,
)
from omni_one.packs.lease_accounting import (
    LEASE_ACCOUNTING_SCHEMA_VERSION,
    LEASE_CHART_OF_ACCOUNTS,
    LEASE_CLASSIFICATIONS,
    LEASE_STATUSES,
    audit_leases,
)
from omni_one.packs.nexus_monitor import (
    STATE_NEXUS_THRESHOLDS,
    audit_economic_nexus,
)
from omni_one.packs.payout_reconciler import (
    BATCH_STATUSES,
    CLEARING_CHART_OF_ACCOUNTS,
    RECONCILIATION_STATUSES,
    SUPPORTED_PROCESSORS,
    reconcile_payouts,
)
from omni_one.packs.payroll_burden import (
    DEFAULT_COMMISSION_TIERS,
    EMPLOYER_TAX_DEFAULTS,
    PAYROLL_CHART_OF_ACCOUNTS,
    PAYROLL_SCHEMA_VERSION,
    PAYROLL_STATUSES,
    audit_payroll_burden,
    calculate_marginal_commission_cents,
)
from omni_one.packs.promo_auditor import (
    PROMO_ACTION_TYPES,
    PROMO_AUDIT_STATUSES,
    PROMO_SCHEMA_VERSION,
    PROMO_VERDICTS,
    audit_promo_margins,
)
from omni_one.packs.rev_rec import (
    ALERT_CODES as REV_REC_ALERT_CODES,
)
from omni_one.packs.rev_rec import (
    RECOGNITION_METHODS,
    REV_REC_CHART_OF_ACCOUNTS,
    REV_REC_STATUSES,
    REVREC_SCHEMA_VERSION,
    run_rev_rec_waterfall,
)
from omni_one.packs.shipping_auditor import (
    DEFAULT_DIM_DIVISOR,
    SHIPPING_AUDIT_STATUSES,
    SHIPPING_ISSUE_CATEGORIES,
    SHIPPING_SCHEMA_VERSION,
    SUPPORTED_CARRIERS,
    audit_shipping_invoices,
)
from omni_one.packs.subscription_metrics import (
    HEALTH_STATUSES,
    SUBSCRIPTION_STATUSES,
    analyze_subscriptions,
)
from omni_one.packs.supplier_scorecard import (
    SCORE_WEIGHTS,
    SUPPLIER_AUDIT_STATUSES,
    SUPPLIER_GRADES,
    SUPPLIER_SCHEMA_VERSION,
    SUPPLIER_VERDICTS,
    audit_supplier_scorecards,
)
from omni_one.packs.tax_provision import (
    ALERT_CODES as TAX_PROVISION_ALERT_CODES,
)
from omni_one.packs.tax_provision import (
    ALERT_SEVERITIES as TAX_PROVISION_ALERT_SEVERITIES,
)
from omni_one.packs.tax_provision import (
    QSB_PAYROLL_OFFSET_CAP_CENTS,
    RD_ASC_STANDARD_RATE_PCT,
    RD_ASC_STARTUP_RATE_PCT,
    TAX_CHART_OF_ACCOUNTS,
    TAX_PROVISION_SCHEMA_VERSION,
    TAX_PROVISION_STATUSES,
    compute_tax_provision,
)
from omni_one.packs.treasury_sweep import (
    ALERT_CODES as TREASURY_ALERT_CODES,
)
from omni_one.packs.treasury_sweep import (
    DEPOSITORY_ACCOUNT_TYPES,
    DESTINATION_TYPES,
    FDIC_INSURANCE_CAP_CENTS,
    TREASURY_CHART_OF_ACCOUNTS,
    TREASURY_SCHEMA_VERSION,
    TREASURY_STATUSES,
    optimize_treasury_sweep,
)
from omni_one.packs.valuation_engine import (
    ALERT_CODES as VALUATION_ALERT_CODES,
)
from omni_one.packs.valuation_engine import (
    ALERT_SEVERITIES as VALUATION_ALERT_SEVERITIES,
)
from omni_one.packs.valuation_engine import (
    FOOTBALL_FIELD_METHODS,
    VALUATION_SCHEMA_VERSION,
    VALUATION_STATUSES,
    run_valuation,
)
from omni_one.packs.warehouse_rebalancer import (
    CELL_STATUSES,
    PLAN_STATUSES,
    REBALANCE_SCHEMA_VERSION,
    SERVICE_LEVEL_Z,
    plan_warehouse_rebalance,
)

_HEX_CHARS = frozenset("0123456789abcdef")
_ONE = Decimal(1)
_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)
_TARIFF_CATEGORIES: tuple[str, ...] = tuple(DEFAULT_TARIFF_SCHEDULES.keys())
_ALL_US_STATES: tuple[str, ...] = tuple(sorted(STATE_NEXUS_THRESHOLDS.keys()))
_NOMAD_STATES: tuple[str, ...] = ("AK", "DE", "MT", "NH", "OR")
_TAXABLE_US_STATES: tuple[str, ...] = tuple(
    code for code in _ALL_US_STATES if code not in _NOMAD_STATES
)
_UNMAPPED_CODES: tuple[str | None, ...] = (
    "CA-ON",
    "GB",
    "JP",
    "FR",
    "AU",
    "INTL",
    "ZZ",
    "",
    None,
)
_EXPECTED_CFO_ENGINES: tuple[str, ...] = (
    "accounting_ledger",
    "cash_runway",
    "cohort_ltv",
    "daily_close",
    "dead_stock",
    "fee_auditor",
    "landed_cost",
    "margin_sentinel",
    "pricing_optimizer",
    "tax_cash_reserve",
)
_SUB_PLANS: tuple[str, ...] = (
    "Starter Box ($29/mo)",
    "Roaster Reserve ($59/mo)",
    "Studio Wholesale ($149/mo)",
    "Enterprise Club ($299/mo)",
)
_CHARGEBACK_SKUS: tuple[str, ...] = (
    "SKU-LINEN-THROW",
    "SKU-CERAMIC-LAMP",
    "SKU-ESPRESSO-SUB",
    "SKU-TRAVEL-TOTE",
    "SKU-GLASS-CARAFE",
    "SKU-WOOL-BLANKET",
)
_VISA_STATUS_RANK: dict[str, int] = {
    "NO_DATA": -1,
    "COMPLIANT": 0,
    "EARLY_WARNING": 1,
    "BREACH": 2,
    "EXCESSIVE": 3,
}
_MC_STATUS_RANK: dict[str, int] = {
    "NO_DATA": -1,
    "COMPLIANT": 0,
    "BREACH": 1,
    "EXCESSIVE": 2,
}
_SERVICE_LEVELS: tuple[float, ...] = tuple(sorted(SERVICE_LEVEL_Z.keys()))
_WAREHOUSE_NODES: tuple[tuple[str, str], ...] = (
    ("US-WEST-LA", "US-West"),
    ("US-CENTRAL-TX", "US-Central"),
    ("US-EAST-NJ", "US-East"),
    ("FBA-ONT8", "Amazon-FBA-West"),
    ("FBA-ABE8", "Amazon-FBA-East"),
    ("US-MIDWEST-IL", "US-Midwest"),
)
_WAREHOUSE_SKUS: tuple[tuple[str, str], ...] = (
    ("SKU-TOTE-BLK", "Heavyweight Canvas Tote"),
    ("SKU-MUG-CER", "Artisan Ceramic Mug"),
    ("SKU-COFFEE-12OZ", "Single-Origin Coffee"),
    ("SKU-HOODIE-M", "Organic Fleece Hoodie"),
    ("SKU-CANDLE-FIG", "Cedar & Fig Candle"),
    ("SKU-FLASK-24OZ", "Insulated Steel Flask"),
)
_AR_ACCOUNTS: tuple[tuple[str, str], ...] = (
    ("ACC-NORTHSTAR", "Northstar Mercantile"),
    ("ACC-HARBOR", "Harbor & Pine Goods"),
    ("ACC-SUMMIT", "Summit Outdoor Supply"),
    ("ACC-CEDAR", "Cedar Grove Home"),
    ("ACC-METRO", "Metro Market Collective"),
    ("ACC-COASTAL", "Coastal Boutique Group"),
    ("ACC-ALDER", "Alder & Loom Retail"),
    ("ACC-REDWOOD", "Redwood Supply Co"),
    ("ACC-BEACON", "Beacon General Store"),
    ("ACC-VALLEY", "Valley Hearth Market"),
)
_AR_TERMS: tuple[str, ...] = ("NET15", "NET30", "NET45", "NET60")
_PROMO_PUBLIC_CODES: tuple[str, ...] = (
    "WELCOME10",
    "SAVE15",
    "BFCM25",
    "FLASH30",
    "BUNDLE20",
    "CREATOR20",
    "SUMMER12",
    "LOYALTY18",
)
_PROMO_RESTRICTED_CODES: tuple[str, ...] = (
    "EMP50",
    "VIP45",
    "FOUNDER60",
    "STAFF40",
)
_BUDGET_EXPENSE_CATEGORIES: tuple[str, ...] = ("COGS", "OPEX", "BELOW_LINE")
_BUDGET_LINE_NAMES: dict[str, tuple[str, ...]] = {
    "REVENUE": ("DTC Net Revenue", "Wholesale Revenue", "Subscription Revenue"),
    "COGS": ("Product COGS", "Inbound Freight & Duty", "Packaging COGS"),
    "OPEX": (
        "Paid Marketing",
        "Fulfillment & Shipping",
        "Payroll & Ops",
        "Software & Rent",
    ),
    "BELOW_LINE": ("Depreciation & Interest", "Income Tax Provision", "Non-Op Expense"),
}
_BUDGET_SKUS: tuple[tuple[str, str], ...] = (
    ("SKU-TOTE-BLK", "Canvas Everyday Tote"),
    ("SKU-MUG-CER", "Stoneware Ceramic Mug"),
    ("SKU-COFFEE-12OZ", "Single-Origin Coffee"),
    ("SKU-HOODIE-M", "Heavyweight Fleece Hoodie"),
    ("SKU-CANDLE-FIG", "Cedar & Fig Candle"),
    ("SKU-FLASK-24OZ", "Insulated Steel Flask"),
    ("SKU-THROW-LIN", "Belgian Linen Throw"),
    ("SKU-CARAFE-GLS", "Borosilicate Glass Carafe"),
)
_SUPPLIER_CATALOG: tuple[tuple[str, str], ...] = (
    ("SUP-PACIFIC-TEX", "Pacific Textiles Co."),
    ("SUP-APEX-CER", "Apex Ceramics Ltd."),
    ("SUP-VALLEY-PACK", "Valley Packaging Inc."),
    ("SUP-NOVA-ROAST", "Nova Specialty Roasters"),
    ("SUP-CASCADE-MTL", "Cascade Metalworks LLC"),
    ("SUP-HARBOR-WOOD", "Harbor Timber Goods"),
)
_PAYROLL_DEPARTMENTS: tuple[str, ...] = (
    "OPERATIONS",
    "SALES",
    "MARKETING",
    "FULFILLMENT",
    "SUPPORT",
    "ENGINEERING",
    "FINANCE",
)
_PAYROLL_ROLES: dict[str, str] = {
    "OPERATIONS": "Operations Lead",
    "SALES": "Wholesale Account Exec",
    "MARKETING": "DTC Growth Lead",
    "FULFILLMENT": "Warehouse Packer",
    "SUPPORT": "CX Specialist",
    "ENGINEERING": "Commerce Engineer",
    "FINANCE": "Controller",
}
_CARRIER_SERVICES: dict[str, tuple[str, str]] = {
    "UPS": ("UPS Ground", "UPS Next Day Air"),
    "FedEx": ("FedEx Ground", "FedEx Priority Overnight"),
    "USPS": ("USPS Ground Advantage", "USPS Priority Mail Express"),
    "DHL": ("DHL eCommerce Ground", "DHL Express Worldwide"),
}
_CAP_TABLE_ROUND_NAMES: tuple[str, ...] = (
    "Seed",
    "Series A",
    "Series A-1",
    "Series B",
)
_INTERCO_CURRENCIES: tuple[str, ...] = ("USD", "GBP", "EUR", "CAD", "JPY")
_INTERCO_FX_RANGES: dict[str, tuple[float, float]] = {
    "USD": (1.0, 1.0),
    "GBP": (1.18, 1.38),
    "EUR": (1.02, 1.18),
    "CAD": (0.68, 0.80),
    "JPY": (0.0060, 0.0075),
}
_INTERCO_ENTITY_TEMPLATES: tuple[tuple[str, str], ...] = (
    ("OPCO", "Operating Co LLC"),
    ("SUBCO", "Regional SubCo Ltd"),
    ("HOLDCO", "IP HoldCo Inc"),
    ("DISTCO", "Fulfillment DistCo GmbH"),
)
_INTERCO_IS_LINES: tuple[str, ...] = (
    "revenue",
    "interco_revenue",
    "total_revenue",
    "cogs",
    "interco_cogs",
    "total_cogs",
    "gross_profit",
    "opex",
    "interco_opex",
    "total_opex",
    "operating_income",
    "interest_tax",
    "net_income",
)
_INTERCO_BS_LINES: tuple[str, ...] = (
    "cash",
    "accounts_receivable",
    "interco_receivable",
    "inventory",
    "fixed_assets",
    "reconciling_interco_suspense",
    "total_assets",
    "accounts_payable",
    "interco_payable",
    "interco_debt",
    "external_debt",
    "total_liabilities",
    "contributed_capital",
    "retained_earnings",
    "cta",
    "total_equity",
    "total_liabilities_and_equity",
)


# ---------------------------------------------------------------------------
# Shared Helpers
# ---------------------------------------------------------------------------


def _cents_to_usd(cents: int) -> float:
    return float(Decimal(cents) / _HUNDRED)


def _flip_hex_nibble(hex_str: str) -> str:
    """Return a same-length valid 64-hex string differing in exactly one nibble."""
    assert len(hex_str) == 64
    replacement = "0" if hex_str[0] != "0" else "1"
    return replacement + hex_str[1:]


def _tamper_single_char(text: str) -> str:
    """Mutate exactly one character/byte of a non-empty string while preserving length."""
    if not text:
        return "X"
    replacement = "X" if text[0] != "X" else "Y"
    return replacement + text[1:]


# ---------------------------------------------------------------------------
# 1. Landed-Cost Apportionment & Duty-Rate Monotonicity (100 trials)
# ---------------------------------------------------------------------------


def test_landed_cost_apportionment_and_duty_monotonicity_100_trials() -> None:
    rng = random.Random(20260901)
    assert len(SUPPORTED_ALLOCATION_BASES) == 4
    seen_bases: set[str] = set()
    strict_duty_increases = 0

    for trial in range(100):
        basis = SUPPORTED_ALLOCATION_BASES[trial % len(SUPPORTED_ALLOCATION_BASES)]
        seen_bases.add(basis)

        n_skus = 1 if trial == 0 else rng.randint(1, 12)
        zero_shared_edge = trial == 1
        zero_weight_fallback_edge = trial == 5 and basis == "weight"

        if zero_shared_edge:
            freight_c = insurance_c = brokerage_c = packaging_c = receiving_c = 0
        else:
            # Mix prime/odd cents and realistic ocean/air shipment fee pools.
            freight_c = rng.choice([0, 1, 7, 10001, rng.randint(2500, 1_200_000)])
            insurance_c = rng.choice([0, 3, 99, rng.randint(500, 150_000)])
            brokerage_c = rng.choice([0, 13, 14500, rng.randint(1000, 250_000)])
            packaging_c = rng.choice([0, 5, 11000, rng.randint(500, 180_000)])
            receiving_c = rng.choice([0, 11, 9000, rng.randint(500, 120_000)])

        expected_shared_c = freight_c + insurance_c + brokerage_c + packaging_c + receiving_c

        items: list[dict[str, Any]] = []
        for s_idx in range(n_skus):
            units = rng.randint(1, 600)
            factory_unit_c = rng.randint(100, 12_500)  # $1.00 .. $125.00
            retail_unit_c = rng.randint(factory_unit_c + 100, factory_unit_c * 4 + 500)
            weight_kg = 0.0 if zero_weight_fallback_edge else round(rng.uniform(0.05, 18.0), 3)
            volume_cbm = round(rng.uniform(0.0005, 0.25), 4)
            cat = rng.choice(_TARIFF_CATEGORIES)

            row: dict[str, Any] = {
                "sku": f"LC-{trial:03d}-{s_idx:02d}",
                "product": f"Import SKU {trial}-{s_idx}",
                "category": cat,
                "units": units,
                "factory_unit_cost_usd": _cents_to_usd(factory_unit_c),
                "retail_price_usd": _cents_to_usd(retail_unit_c),
                "weight_kg": weight_kg,
                "volume_cbm": volume_cbm,
                "citation": f"[invoice_{trial}.csv:{s_idx + 2}]",
            }
            if (trial + s_idx) % 2 == 0:
                row["tariff_pct"] = round(rng.uniform(0.0, 35.0), 2)
            items.append(row)

        shocks = [0.0, 10.0, 25.0, 50.0]
        target_margin = round(rng.uniform(25.0, 65.0), 1)
        fee_rate = round(rng.uniform(0.0, 20.0), 1)

        items_snap = copy.deepcopy(items)
        shocks_snap = copy.deepcopy(shocks)

        report = compute_landed_costs(
            items,
            freight_usd=_cents_to_usd(freight_c),
            insurance_usd=_cents_to_usd(insurance_c),
            brokerage_usd=_cents_to_usd(brokerage_c),
            packaging_usd=_cents_to_usd(packaging_c),
            receiving_3pl_usd=_cents_to_usd(receiving_c),
            allocation_basis=basis,
            tariff_shock_pcts=shocks,
            target_margin_pct=target_margin,
            fee_rate_pct=fee_rate,
            shipment_id=f"SHIP-{trial:03d}",
            shop=f"Import Shop #{trial}",
        )

        # 1) Strict non-mutation of inputs.
        assert items == items_snap
        assert shocks == shocks_snap

        # 2) Exact Hamilton Largest-Remainder 0-cent residual & shipment-wide conservation.
        assert report["apportionment_verified"] is True
        assert report["apportionment_residual_cents"] == 0
        assert report["item_count"] == n_skus
        assert report["total_shared_costs_cents"] == expected_shared_c
        assert report["allocated_shared_costs_cents"] == expected_shared_c

        out_items = report["items"]
        assert len(out_items) == n_skus
        assert sum(int(it["allocated_shared_cents"]) for it in out_items) == expected_shared_c
        assert sum(int(it["factory_total_cents"]) for it in out_items) == report["total_factory_cents"]
        assert sum(int(it["duty_cents"]) for it in out_items) == report["total_duty_cents"]
        assert sum(int(it["total_landed_cents"]) for it in out_items) == report["total_landed_cents"]
        assert (
            report["total_factory_cents"] + report["total_shared_costs_cents"] + report["total_duty_cents"]
            == report["total_landed_cents"]
        )

        for it in out_items:
            assert it["allocated_shared_cents"] >= 0
            assert it["duty_cents"] >= 0
            assert it["hidden_cost_cents"] == it["allocated_shared_cents"] + it["duty_cents"]
            assert (
                it["total_landed_cents"]
                == it["factory_total_cents"] + it["allocated_shared_cents"] + it["duty_cents"]
            )

        # Tariff stress ladder preserves baseline at +0% and grows monotonically with shock %.
        stress_rows = report["tariff_stress_tests"]
        assert len(stress_rows) == len(shocks)
        assert stress_rows[0]["tariff_shock_pct"] == 0.0
        assert stress_rows[0]["incremental_duty_cents"] == 0
        assert stress_rows[0]["total_landed_cents"] == report["total_landed_cents"]
        for prev_st, next_st in zip(stress_rows, stress_rows[1:], strict=False):
            assert next_st["total_duty_cents"] >= prev_st["total_duty_cents"]
            assert next_st["total_landed_cents"] >= prev_st["total_landed_cents"]

        # 3) Duty-rate monotonicity: strictly increasing 1 SKU's HTS duty rate monotonically
        #    increases or preserves its landed cost, never decreases total duty, and leaves
        #    every other SKU's landed cost invariant.
        target_idx = rng.randrange(n_skus)
        bumped_items = copy.deepcopy(items)
        base_tariff_pct = float(out_items[target_idx]["tariff_pct"])
        delta_pct = round(rng.uniform(1.0, 30.0), 2)
        bumped_items[target_idx]["tariff_pct"] = round(base_tariff_pct + delta_pct, 2)
        bumped_snap = copy.deepcopy(bumped_items)

        bumped_report = compute_landed_costs(
            bumped_items,
            freight_usd=_cents_to_usd(freight_c),
            insurance_usd=_cents_to_usd(insurance_c),
            brokerage_usd=_cents_to_usd(brokerage_c),
            packaging_usd=_cents_to_usd(packaging_c),
            receiving_3pl_usd=_cents_to_usd(receiving_c),
            allocation_basis=basis,
            tariff_shock_pcts=shocks,
            target_margin_pct=target_margin,
            fee_rate_pct=fee_rate,
            shipment_id=f"SHIP-{trial:03d}",
            shop=f"Import Shop #{trial}",
        )
        assert bumped_items == bumped_snap
        assert bumped_report["apportionment_verified"] is True
        assert bumped_report["apportionment_residual_cents"] == 0

        base_target = out_items[target_idx]
        bumped_target = bumped_report["items"][target_idx]
        assert bumped_target["duty_cents"] >= base_target["duty_cents"]
        assert bumped_target["total_landed_cents"] >= base_target["total_landed_cents"]
        assert bumped_target["true_landed_unit_cost_usd"] >= base_target["true_landed_unit_cost_usd"]
        assert bumped_report["total_duty_cents"] >= report["total_duty_cents"]
        assert bumped_report["total_landed_cents"] >= report["total_landed_cents"]

        duty_delta_cents = bumped_target["duty_cents"] - base_target["duty_cents"]
        assert bumped_report["total_duty_cents"] - report["total_duty_cents"] == duty_delta_cents
        assert bumped_report["total_landed_cents"] - report["total_landed_cents"] == duty_delta_cents
        if bumped_target["total_landed_cents"] > base_target["total_landed_cents"]:
            strict_duty_increases += 1

        for other_idx in range(n_skus):
            if other_idx == target_idx:
                continue
            assert bumped_report["items"][other_idx]["allocated_shared_cents"] == (
                out_items[other_idx]["allocated_shared_cents"]
            )
            assert bumped_report["items"][other_idx]["duty_cents"] == out_items[other_idx]["duty_cents"]
            assert bumped_report["items"][other_idx]["total_landed_cents"] == (
                out_items[other_idx]["total_landed_cents"]
            )

    assert seen_bases == set(SUPPORTED_ALLOCATION_BASES)
    assert strict_duty_increases == 100


# ---------------------------------------------------------------------------
# 2. Dead-Stock Capital Conservation & Markdown Ladder (100 trials)
# ---------------------------------------------------------------------------


def test_dead_stock_capital_conservation_and_ladder_100_trials() -> None:
    rng = random.Random(20260902)
    seen_classifications: set[str] = set()
    cash_positive_tiers_checked = 0
    non_cash_positive_tiers_checked = 0

    for trial in range(100):
        # Trial 0 tests empty input; remaining 99 trials span 2..14 SKUs across all 5 buckets.
        n_skus = 0 if trial == 0 else rng.randint(2, 14)
        rows: list[dict[str, Any]] = []

        for s_idx in range(n_skus):
            # Systematically cover every aging bucket across each trial.
            bucket_mode = (trial + s_idx) % 6
            if bucket_mode == 0:
                # DEAD_STOCK via zero velocity
                on_hand = rng.randint(20, 400)
                daily_vel = 0.0
            elif bucket_mode == 1:
                # DEAD_STOCK via DoS > 365
                on_hand = rng.randint(150, 600)
                daily_vel = round(rng.uniform(0.05, on_hand / 420.0), 3)
            elif bucket_mode == 2:
                # SLOW_MOVER (180 < DoS <= 365)
                on_hand = rng.randint(100, 400)
                dos_target = rng.uniform(195.0, 345.0)
                daily_vel = round(on_hand / dos_target, 3)
            elif bucket_mode == 3:
                # OVERSTOCK (90 < DoS <= 180)
                on_hand = rng.randint(80, 350)
                dos_target = rng.uniform(100.0, 170.0)
                daily_vel = round(on_hand / dos_target, 3)
            elif bucket_mode == 4:
                # HEALTHY (30 <= DoS <= 90)
                on_hand = rng.randint(40, 250)
                dos_target = rng.uniform(35.0, 85.0)
                daily_vel = round(on_hand / dos_target, 3)
            else:
                # FAST_MOVER (DoS < 30 or on_hand == 0)
                if (trial + s_idx) % 12 == 5:
                    on_hand = 0
                    daily_vel = round(rng.uniform(0.5, 4.0), 2)
                else:
                    on_hand = rng.randint(5, 80)
                    dos_target = rng.uniform(4.0, 25.0)
                    daily_vel = round(on_hand / dos_target, 3)

            unit_cogs_c = rng.randint(150, 6500)  # $1.50 .. $65.00
            # Occasionally generate low-price items to exercise cash-negative deep discounts.
            if (trial + s_idx) % 7 == 0:
                retail_c = rng.randint(400, 1500)
            else:
                retail_c = rng.randint(unit_cogs_c + 500, unit_cogs_c * 4 + 2000)

            rows.append(
                {
                    "sku": f"DS-{trial:03d}-{s_idx:02d}",
                    "product": f"Warehouse SKU {trial}-{s_idx}",
                    "supplier": f"Vendor {(s_idx % 4) + 1}",
                    "on_hand": on_hand,
                    "daily_velocity": daily_vel,
                    "unit_cogs_usd": _cents_to_usd(unit_cogs_c),
                    "retail_price_usd": _cents_to_usd(retail_c),
                    "citation": f"[inventory_{trial}.csv:{s_idx + 2}]",
                }
            )

        # Exercise both inventory list input and sealed close dict input modes.
        use_close_wrapper = trial > 0 and trial % 5 == 0
        payload: list[dict[str, Any]] | dict[str, Any]
        if use_close_wrapper:
            payload = {
                "shop": f"DeadStock Shop #{trial}",
                "date": f"2026-{(trial % 12) + 1:02d}-{(trial % 28) + 1:02d}",
                "sku_pnl": rows,
            }
        else:
            payload = rows

        monthly_carry = round(rng.uniform(0.5, 6.0), 1)
        fee_rate = round(rng.uniform(0.0, 18.0), 1)
        shipping_usd = _cents_to_usd(rng.randint(0, 950))
        horizon_months = rng.randint(1, 12)
        tiers = [0.0, 10.0, 20.0, 35.0, 50.0, 70.0] if trial % 2 == 0 else [0.0, 15.0, 25.0, 40.0, 60.0]

        payload_snap = copy.deepcopy(payload)
        tiers_snap = copy.deepcopy(tiers)

        report = analyze_dead_stock(
            payload,
            monthly_carrying_cost_pct=monthly_carry,
            fee_rate_pct=fee_rate,
            shipping_per_unit_usd=shipping_usd,
            holding_horizon_months=horizon_months,
            markdown_tiers_pct=tiers,
            shop=f"DeadStock Shop #{trial}",
        )

        # 1) Strict non-mutation of inputs.
        assert payload == payload_snap
        assert tiers == tiers_snap

        # 2) Exact trapped capital conservation across all aging buckets.
        assert report["capital_conservation_verified"] is True
        by_cls = report["by_classification"]
        assert tuple(by_cls.keys()) == STOCK_CLASSIFICATIONS

        dead_and_slow_c = int(report["dead_and_slow_capital_cents"])
        overstock_c = int(report["overstock_capital_cents"])
        healthy_and_fast_c = int(by_cls["HEALTHY"]["trapped_capital_cents"]) + int(
            by_cls["FAST_MOVER"]["trapped_capital_cents"]
        )
        total_trapped_c = int(report["total_trapped_capital_cents"])

        assert dead_and_slow_c == (
            int(by_cls["DEAD_STOCK"]["trapped_capital_cents"])
            + int(by_cls["SLOW_MOVER"]["trapped_capital_cents"])
        )
        assert overstock_c == int(by_cls["OVERSTOCK"]["trapped_capital_cents"])
        assert dead_and_slow_c + overstock_c + healthy_and_fast_c == total_trapped_c
        assert sum(int(s["trapped_capital_cents"]) for s in report["skus"]) == total_trapped_c
        assert sum(int(by_cls[c]["sku_count"]) for c in STOCK_CLASSIFICATIONS) == report["sku_count"]
        assert (
            sum(int(by_cls[c]["units_on_hand"]) for c in STOCK_CLASSIFICATIONS)
            == report["total_units_on_hand"]
        )
        assert (
            sum(int(s["monthly_carrying_cost_cents"]) for s in report["skus"])
            == report["monthly_carrying_bleed_cents"]
        )
        assert report["annual_carrying_bleed_cents"] == report["monthly_carrying_bleed_cents"] * 12
        assert (
            report["projected_net_economic_recovery_cents"]
            == report["projected_cash_freed_cents"] + report["carrying_cost_avoided_cents"]
        )

        # 3) Portfolio-level & SKU-level liquidation recovery bounds + ladder monotonicity.
        assert 0 <= report["projected_cash_freed_cents"] <= report["total_retail_value_cents"]

        for sku in report["skus"]:
            seen_classifications.add(str(sku["classification"]))
            retail_val_c = int(sku["retail_value_cents"])
            min_floor_c = int(sku["min_cash_positive_clearance_price_cents"])

            assert 0 <= int(sku["projected_cash_freed_cents"]) <= retail_val_c
            assert 0 <= int(sku["carrying_cost_avoided_cents"]) <= (
                int(sku["monthly_carrying_cost_cents"]) * horizon_months
            )

            ladder = sku["markdown_ladder"]
            assert len(ladder) == len(tiers)

            for tier in ladder:
                assert 0 <= int(tier["units_cleared"]) <= int(sku["on_hand"])
                if tier["cash_positive"]:
                    cash_positive_tiers_checked += 1
                    assert int(tier["net_cash_per_unit_cents"]) >= 0
                    assert 0 <= int(tier["total_cash_recovered_cents"]) <= retail_val_c
                else:
                    non_cash_positive_tiers_checked += 1
                    assert int(tier["net_cash_per_unit_cents"]) <= 0
                if int(tier["clearance_price_cents"]) < min_floor_c:
                    assert tier["cash_positive"] is False

            # Markdown ladder monotonicity: higher discount pct lowers or preserves clearance
            # price and net unit cash proceeds, while clearing at least as many units.
            for t_lo, t_hi in zip(ladder, ladder[1:], strict=False):
                assert float(t_hi["discount_pct"]) > float(t_lo["discount_pct"])
                assert int(t_hi["clearance_price_cents"]) <= int(t_lo["clearance_price_cents"])
                assert int(t_hi["net_cash_per_unit_cents"]) <= int(t_lo["net_cash_per_unit_cents"])
                assert int(t_hi["units_cleared"]) >= int(t_lo["units_cleared"])
                assert int(t_hi["carrying_cost_avoided_cents"]) >= int(t_lo["carrying_cost_avoided_cents"])

    assert seen_classifications == set(STOCK_CLASSIFICATIONS)
    assert cash_positive_tiers_checked > 1000
    assert non_cash_positive_tiers_checked > 50


# ---------------------------------------------------------------------------
# 3. Ad-Spend ROAS/POAS Zero-Sum Reallocation & Reciprocal Bounds (100 trials)
# ---------------------------------------------------------------------------


def test_ad_roas_zero_sum_reallocation_and_reciprocal_100_trials() -> None:
    rng = random.Random(20260903)
    modes_seen: set[str] = set()
    zero_sum_trials = 0
    strict_be_roas_drops = 0

    for trial in range(100):
        n_campaigns = rng.randint(2, 10)
        if trial == 0:
            cm_pct = 15.0
        elif trial == 1:
            cm_pct = 85.0
        else:
            cm_pct = round(rng.uniform(15.0, 85.0), 2)
        target_profit_pct = round(rng.uniform(0.0, min(20.0, cm_pct - 2.0)), 2)
        period_days = rng.choice([7, 14, 30])
        exact_be_roas = 100.0 / cm_pct

        # Exercise all 3 reallocation regimes:
        #   - majority: mixed profitable + unprofitable (zero_sum_reallocation)
        #   - every 12th: all unprofitable (cash_preservation)
        #   - every 13th: all profitable (hold_steady)
        if trial % 12 == 1:
            regime = "all_losing"
        elif trial % 13 == 2:
            regime = "all_winning"
        else:
            regime = "mixed"

        campaigns: list[dict[str, Any]] = []
        for c_idx in range(n_campaigns):
            ch = SUPPORTED_AD_CHANNELS[(trial + c_idx) % len(SUPPORTED_AD_CHANNELS)]
            spend_c = rng.choice([1001, 2503, 5007, rng.randint(500, 250_000)])
            if regime == "all_losing":
                roas_mult = rng.uniform(0.15, exact_be_roas * 0.90)
            elif regime == "all_winning":
                roas_mult = rng.uniform(exact_be_roas * 1.15, exact_be_roas * 3.50)
            else:
                # Guarantee at least one losing donor (idx 0) and one winning recipient (idx 1).
                if c_idx == 0:
                    roas_mult = rng.uniform(0.10, exact_be_roas * 0.80)
                elif c_idx == 1:
                    roas_mult = rng.uniform(exact_be_roas * 1.60, exact_be_roas * 3.80)
                else:
                    roas_mult = rng.uniform(0.20, exact_be_roas * 3.50)

            rev_c = max(0, int(round(spend_c * roas_mult)))
            orders = rng.randint(0, max(1, rev_c // 2500 + 2))
            clicks = rng.randint(orders, orders * 25 + 20)

            campaigns.append(
                {
                    "campaign_id": f"CMP-{trial:03d}-{c_idx:02d}",
                    "channel": ch,
                    "name": f"{ch.title()} Campaign {c_idx}",
                    "spend_usd": _cents_to_usd(spend_c),
                    "attributed_revenue_usd": _cents_to_usd(rev_c),
                    "orders": orders,
                    "clicks": clicks,
                    "citation": f"[ads_{trial}.csv:{c_idx + 2}]",
                }
            )

        campaigns_snap = copy.deepcopy(campaigns)
        report = analyze_ad_roas(
            campaigns,
            contribution_margin_pct=cm_pct,
            target_profit_margin_pct=target_profit_pct,
            period_days=period_days,
            shop=f"Ad Shop #{trial}",
        )

        # 1) Strict non-mutation of inputs.
        assert campaigns == campaigns_snap

        # 2) Exact zero-sum Hamilton budget reallocation conservation.
        assert report["budget_conservation_verified"] is True
        plan = report["reallocation_plan"]
        assert plan["budget_conservation_verified"] is True
        modes_seen.add(str(plan["mode"]))

        before_by_id = {str(c["campaign_id"]): int(c["spend_cents"]) for c in report["campaigns"]}
        after_by_id = dict(before_by_id)

        for s_out in plan["shifts_out"]:
            cid = str(s_out["campaign_id"])
            after_by_id[cid] -= int(s_out["shift_cents"])
            assert after_by_id[cid] == int(s_out["new_spend_cents"]) >= 0

        for s_in in plan["shifts_in"]:
            cid = str(s_in["campaign_id"])
            after_by_id[cid] += int(s_in["shift_cents"])
            assert after_by_id[cid] == int(s_in["new_spend_cents"])

        total_before_c = sum(before_by_id.values())
        total_after_c = sum(after_by_id.values())
        assert total_before_c == report["total_spend_cents"]
        assert total_after_c + int(plan["cash_retained_cents"]) == total_before_c
        assert (
            int(plan["sum_shifts_in_cents"]) + int(plan["cash_retained_cents"])
            == int(plan["sum_shifts_out_cents"])
        )

        if plan["mode"] == "zero_sum_reallocation":
            zero_sum_trials += 1
            assert int(plan["cash_retained_cents"]) == 0
            assert int(plan["sum_shifts_in_cents"]) == int(plan["sum_shifts_out_cents"]) > 0
            assert total_after_c == total_before_c
        elif plan["mode"] == "cash_preservation":
            assert int(plan["sum_shifts_in_cents"]) == 0
            assert int(plan["cash_retained_cents"]) == int(plan["sum_shifts_out_cents"]) > 0
        else:
            assert plan["mode"] == "hold_steady"
            assert int(plan["sum_shifts_out_cents"]) == 0
            assert int(plan["sum_shifts_in_cents"]) == 0
            assert int(plan["cash_retained_cents"]) == 0
            assert total_after_c == total_before_c

        # Exact campaign, verdict, and channel rollups.
        assert sum(int(c["revenue_cents"]) for c in report["campaigns"]) == (
            report["total_attributed_revenue_cents"]
        )
        assert sum(int(c["gross_contribution_cents"]) for c in report["campaigns"]) == (
            report["total_gross_contribution_cents"]
        )
        assert report["total_net_profit_after_ads_cents"] == (
            report["total_gross_contribution_cents"] - report["total_spend_cents"]
        )
        assert tuple(report["by_verdict"].keys()) == AD_VERDICTS
        assert sum(int(v["spend_cents"]) for v in report["by_verdict"].values()) == total_before_c
        assert sum(int(ch["spend_cents"]) for ch in report["by_channel"].values()) == total_before_c
        assert int(plan["projected_period_profit_lift_cents"]) == (
            int(plan["prevented_net_loss_cents"]) + int(plan["incremental_recipient_profit_cents"])
        )
        assert int(plan["projected_period_profit_lift_cents"]) >= 0

        # Permutation invariance check on every 10th trial.
        if trial % 10 == 0:
            shuffled = list(campaigns)
            rng.shuffle(shuffled)
            shuf_report = analyze_ad_roas(
                shuffled,
                contribution_margin_pct=cm_pct,
                target_profit_margin_pct=target_profit_pct,
                period_days=period_days,
                shop=f"Ad Shop #{trial}",
            )
            assert shuf_report["reallocated_budget_cents"] == report["reallocated_budget_cents"]
            assert (
                shuf_report["reallocation_plan"]["projected_period_profit_lift_cents"]
                == plan["projected_period_profit_lift_cents"]
            )
            assert shuf_report["reallocation_plan"]["shifts_in"] == plan["shifts_in"]

        # 3) Exact break_even_roas reciprocal relationship & contribution-margin monotonicity.
        cm_dec = Decimal(str(cm_pct))
        expected_be = (_HUNDRED / cm_dec).quantize(_CENT, rounding=ROUND_HALF_UP)
        assert Decimal(str(report["break_even_roas"])) == expected_be
        assert abs(float(report["break_even_roas"]) * (cm_pct / 100.0) - 1.0) <= 0.01

        cm_high = round(min(95.0, cm_pct + rng.uniform(2.0, 10.0)), 2)
        assert cm_high > cm_pct
        higher_report = analyze_ad_roas(
            campaigns,
            contribution_margin_pct=cm_high,
            target_profit_margin_pct=target_profit_pct,
            period_days=period_days,
            shop=f"Ad Shop #{trial}",
        )
        assert campaigns == campaigns_snap
        assert higher_report["budget_conservation_verified"] is True
        assert float(higher_report["break_even_roas"]) <= float(report["break_even_roas"])
        assert float(higher_report["target_roas"]) <= float(report["target_roas"])
        assert (
            int(higher_report["total_gross_contribution_cents"])
            >= int(report["total_gross_contribution_cents"])
        )
        assert (
            int(higher_report["total_net_profit_after_ads_cents"])
            >= int(report["total_net_profit_after_ads_cents"])
        )
        if float(higher_report["break_even_roas"]) < float(report["break_even_roas"]):
            strict_be_roas_drops += 1

    assert modes_seen == {"zero_sum_reallocation", "cash_preservation", "hold_steady"}
    assert zero_sum_trials >= 75
    assert strict_be_roas_drops == 100


# ---------------------------------------------------------------------------
# 4. Autonomous CFO Orchestrator: 30 Parametric + 34 RFC-6962 Tamper Trials
# ---------------------------------------------------------------------------


def _build_random_cfo_close(rng: random.Random, trial: int) -> dict[str, Any]:
    """Synthesize a rich randomized Daily Close dict exercising all 10 CFO engines."""
    gmv_c = rng.randint(40_000, 1_500_000)  # $400 .. $15,000
    fees_c = rng.randint(gmv_c // 35, gmv_c // 8)
    ship_c = rng.randint(gmv_c // 30, gmv_c // 7)
    # Mix healthy profitable and thin/loss-making closes.
    if trial % 6 == 0:
        cogs_c = max(0, gmv_c - fees_c - ship_c + rng.randint(500, 25_000))
    else:
        cogs_c = rng.randint(gmv_c // 8, gmv_c // 2)
    net_c = gmv_c - fees_c - ship_c
    profit_c = net_c - cogs_c
    margin_pct = round((profit_c / gmv_c) * 100.0, 2) if gmv_c > 0 else 0.0
    orders = rng.randint(6, 120)
    risk_c = rng.choice([0, 0, rng.randint(2500, 45_000)])

    # Two SKU rows: one core SKU and one slow/underwater candidate.
    u1 = max(2, orders // 2)
    u2 = max(1, orders - u1)
    g1 = gmv_c * 6 // 10
    g2 = gmv_c - g1
    f1 = fees_c * 6 // 10
    f2 = fees_c - f1
    s1 = ship_c * 6 // 10
    s2 = ship_c - s1
    c1 = cogs_c * 6 // 10
    c2 = cogs_c - c1

    date_str = f"2026-{(trial % 12) + 1:02d}-{(trial % 28) + 1:02d}"
    shop_name = f"CFO Parametric Shop #{trial}"

    sku_pnl = [
        {
            "sku_norm": f"hero_sku_{trial}",
            "product": f"Hero Product #{trial}",
            "units_sold": u1,
            "daily_velocity": round(rng.uniform(1.5, 12.0), 2),
            "on_hand": rng.randint(40, 220),
            "gmv": _cents_to_usd(g1),
            "fees": _cents_to_usd(f1),
            "shipping": _cents_to_usd(s1),
            "cogs": _cents_to_usd(c1),
            "unit_cogs": round(_cents_to_usd(c1) / u1, 2),
            "avg_price": round(_cents_to_usd(g1) / u1, 2),
            "true_profit": _cents_to_usd(g1 - f1 - s1 - c1),
            "margin_pct": round(((g1 - f1 - s1 - c1) / g1) * 100.0, 2) if g1 > 0 else 0.0,
            "channels": {"shopify": {"gmv": _cents_to_usd(g1), "fees": _cents_to_usd(f1), "orders": u1}},
            "citation": f"[shopify_orders_{trial}.csv:2]",
        },
        {
            "sku_norm": f"slow_sku_{trial}",
            "product": f"Slow Product #{trial}",
            "units_sold": u2,
            "daily_velocity": round(rng.uniform(0.0, 0.4), 2),
            "on_hand": rng.randint(90, 260),
            "gmv": _cents_to_usd(g2),
            "fees": _cents_to_usd(f2),
            "shipping": _cents_to_usd(s2),
            "cogs": _cents_to_usd(c2),
            "unit_cogs": round(_cents_to_usd(c2) / u2, 2),
            "avg_price": round(_cents_to_usd(g2) / u2, 2),
            "true_profit": _cents_to_usd(g2 - f2 - s2 - c2),
            "margin_pct": round(((g2 - f2 - s2 - c2) / g2) * 100.0, 2) if g2 > 0 else 0.0,
            "channels": {"etsy": {"gmv": _cents_to_usd(g2), "fees": _cents_to_usd(f2), "orders": u2}},
            "citation": f"[etsy_orders_{trial}.csv:3]",
        },
    ]

    reorder_sheet = [
        {
            "product": f"Hero Product #{trial}",
            "on_hand": 15,
            "daily_velocity": 4.0,
            "reorder_qty": 40,
            "est_cost_usd": _cents_to_usd(rng.randint(15_000, 120_000)),
            "urgency": "ORDER TODAY" if trial % 2 == 0 else "THIS WEEK",
            "citation": f"[inventory_{trial}.csv:2]",
        }
    ]
    reply_queue = (
        [
            {
                "priority": "P0_URGENT",
                "customer": "Buyer",
                "citation": f"[messages_{trial}.csv:2]",
            }
        ]
        if risk_c > 0
        else []
    )
    money_leaks = (
        [
            {
                "leak": "shipping_overpay",
                "amount_usd": _cents_to_usd(rng.randint(1500, 18_000)),
                "note": "Audit oversized carrier surcharge",
                "evidence": f"[shipping_{trial}.csv:4]",
            }
        ]
        if trial % 3 == 0
        else []
    )
    events = [
        {
            "timestamp": f"2026-08-{(e_i % 20) + 1:02d}T12:00:00Z",
            "source": "orders",
            "entity_id": f"order:shopify:C{trial}-{e_i}",
            "value": 65.0,
            "metadata": {
                "channel": "shopify",
                "order_id": f"ORD-{trial}-{e_i}",
                "date": f"2026-08-{(e_i % 20) + 1:02d}",
                "customer_email": f"buyer{trial}_{e_i % 3}@example.com",
                "customer_name": f"Customer {trial}-{e_i % 3}",
                "product": f"Hero Product #{trial}",
                "gmv": 65.0,
                "fees": 2.20,
                "shipping": 4.50,
                "source_file": f"orders_{trial}.csv",
                "line": e_i + 2,
            },
        }
        for e_i in range(4)
    ]
    landed_shipment = {
        "shipment_id": f"SHIP-CFO-{trial:03d}",
        "allocation_basis": "value",
        "freight_usd": _cents_to_usd(rng.randint(10_000, 80_000)),
        "insurance_usd": _cents_to_usd(rng.randint(1000, 10_000)),
        "brokerage_usd": _cents_to_usd(rng.randint(5000, 20_000)),
        "packaging_usd": _cents_to_usd(rng.randint(2000, 15_000)),
        "receiving_3pl_usd": _cents_to_usd(rng.randint(2000, 12_000)),
        "items": [
            {
                "sku": f"LC-CFO-{trial}-1",
                "product": f"Hero Product #{trial}",
                "category": "ceramics",
                "units": 100,
                "factory_unit_cost_usd": 8.50,
                "retail_price_usd": 34.00,
                "weight_kg": 0.45,
            },
            {
                "sku": f"LC-CFO-{trial}-2",
                "product": f"Slow Product #{trial}",
                "category": "textiles",
                "units": 60,
                "factory_unit_cost_usd": 11.25,
                "retail_price_usd": 38.00,
                "weight_kg": 0.30,
            },
        ],
    }

    return {
        "date": date_str,
        "shop": shop_name,
        "locale": "en",
        "headline": f"Parametric close #{trial}",
        "kpis": {
            "gmv": _cents_to_usd(gmv_c),
            "fees": _cents_to_usd(fees_c),
            "shipping": _cents_to_usd(ship_c),
            "net": _cents_to_usd(net_c),
            "cogs": _cents_to_usd(cogs_c),
            "true_profit": _cents_to_usd(profit_c),
            "margin_pct": margin_pct,
            "orders": orders,
            "aov": round(_cents_to_usd(gmv_c) / orders, 2),
            "money_at_risk_usd": _cents_to_usd(risk_c),
        },
        "sku_pnl": sku_pnl,
        "reorder_sheet": reorder_sheet,
        "reply_queue": reply_queue,
        "money_leaks": money_leaks,
        "events": events,
        "landed_shipment": landed_shipment,
        "listing_fixes": [],
        "do_today": [],
        "po_draft": "",
    }


def test_cfo_orchestrator_parametric_30_trials() -> None:
    rng = random.Random(20260904)
    demo_checked = 0
    custom_checked = 0

    for trial in range(30):
        # Include exact boundary points (0 cash / 0% tax and $50k cash / 50% tax).
        if trial == 0:
            opening_cash = 0.0
            tax_rate = 0.0
        elif trial == 1:
            opening_cash = 50_000.0
            tax_rate = 50.0
        else:
            opening_cash = round(rng.uniform(0.0, 50_000.0), 2)
            tax_rate = round(rng.uniform(0.0, 50.0), 2)

        # First 2 trials exercise full demo-folder ingestion + VCP sealing at exact
        # (0 cash / 0% tax) and ($50k cash / 50% tax) boundaries; remaining 28 trials
        # exercise rich randomized custom closes across all 10 engines.
        if trial < 2:
            demo_checked += 1
            brief = build_cfo_brief(
                demo=True,
                seed=42 + trial,
                shop=f"Demo CFO Shop #{trial}",
                opening_cash_usd=opening_cash,
                income_tax_rate_pct=tax_rate,
                include_html=False,
            )
        else:
            custom_checked += 1
            close_doc = _build_random_cfo_close(rng, trial)
            proof_doc = build_close_proof(close_doc)
            close_snap = copy.deepcopy(close_doc)
            proof_snap = copy.deepcopy(proof_doc)

            brief = build_cfo_brief(
                close=close_doc,
                proof=proof_doc,
                demo=False,
                opening_cash_usd=opening_cash,
                income_tax_rate_pct=tax_rate,
                include_html=False,
            )
            # Pure-sidecar non-mutation check.
            assert close_doc == close_snap
            assert proof_doc == proof_snap

        brief_snap = copy.deepcopy(brief)
        verdict = verify_cfo_brief(brief)
        assert brief == brief_snap

        # 8/8 cryptographic & accounting verification checks pass.
        assert verdict["verified"] is True
        assert len(verdict["checks"]) == 8
        assert all(c["ok"] is True for c in verdict["checks"])
        assert verdict["failed_checks"] == []

        # Exact 10-engine Merkle commitment seal.
        assert brief["engine_count"] == 10
        assert tuple(sorted(brief["engines"].keys())) == _EXPECTED_CFO_ENGINES
        root = str(brief["cfo_brief_merkle_root"])
        assert len(root) == 64
        assert set(root) <= _HEX_CHARS

        # Exact 5-pillar CFO Health Score bounds & sum parity.
        pillars = brief["pillars"]
        score = int(brief["cfo_health_score"])
        assert len(pillars) == 5
        assert all(isinstance(v, int) and 0 <= v <= 20 for v in pillars.values())
        assert sum(pillars.values()) == score
        assert 0 <= score <= 100

        # Exact integer-cent priority action impact conservation.
        assert brief["impact_conservation_verified"] is True
        actions = brief["priority_actions"]
        assert sum(int(a["impact_30d_cents"]) for a in actions) == int(brief["total_30d_impact_cents"])
        assert brief["engines"]["accounting_ledger"]["balanced"] is True

    assert demo_checked == 2
    assert custom_checked == 28


def test_cfo_orchestrator_10_engine_rfc6962_tamper_matrix_34_trials() -> None:
    base_brief = build_cfo_brief(
        demo=True,
        seed=42,
        shop="Tamper Matrix Shop",
        opening_cash_usd=1250.0,
        income_tax_rate_pct=25.0,
        include_html=False,
    )
    base_snap = copy.deepcopy(base_brief)
    base_check = verify_cfo_brief(base_brief)
    assert base_brief == base_snap
    assert base_check["verified"] is True
    assert len(base_check["checks"]) == 8
    assert base_brief["engine_count"] == 10
    assert len(base_brief["priority_actions"]) >= 1

    tamper_trials_executed = 0

    # 1) 10 trials: single-byte mutation inside EVERY engine's summary dict.
    for eng_name in _EXPECTED_CFO_ENGINES:
        tampered = copy.deepcopy(base_brief)
        orig_summary = str(tampered["engines"][eng_name]["summary"])
        tampered["engines"][eng_name]["summary"] = _tamper_single_char(orig_summary)
        res = verify_cfo_brief(tampered)
        assert res["verified"] is False
        assert "engine_summary_digests" in res["failed_checks"]
        tamper_trials_executed += 1

    # 2) 10 trials: single-hex-nibble flip in EVERY engine's RFC-6962 leaf_hash.
    for idx, comm in enumerate(base_brief["engine_commitments"]):
        assert comm["engine"] == _EXPECTED_CFO_ENGINES[idx]
        tampered = copy.deepcopy(base_brief)
        tampered["engine_commitments"][idx]["leaf_hash"] = _flip_hex_nibble(str(comm["leaf_hash"]))
        res = verify_cfo_brief(tampered)
        assert res["verified"] is False
        assert "engine_leaf_hashes" in res["failed_checks"]
        tamper_trials_executed += 1

    # 3) 10 trials: sophisticated forgery (attacker mutates engine summary AND recomputes
    #    both summary_sha256 and leaf_hash) rejected 100% by frozen cfo_brief_merkle_root.
    for idx, eng_name in enumerate(_EXPECTED_CFO_ENGINES):
        forged = copy.deepcopy(base_brief)
        forged["engines"][eng_name]["summary"] = _tamper_single_char(
            str(forged["engines"][eng_name]["summary"])
        )
        new_sha = sha256_text(canonical_json(forged["engines"][eng_name]))
        forged_comm = forged["engine_commitments"][idx]
        forged_comm["summary_sha256"] = new_sha
        forged_leaf_payload = {
            "engine": forged_comm["engine"],
            "schema_version": forged_comm["schema_version"],
            "status": forged_comm["status"],
            "summary_sha256": new_sha,
        }
        forged_comm["leaf_hash"] = hash_leaf(canonical_json(forged_leaf_payload))

        res = verify_cfo_brief(forged)
        assert res["verified"] is False
        assert "cfo_brief_merkle_root" in res["failed_checks"]
        assert "merkle_inclusion_proofs" in res["failed_checks"]
        tamper_trials_executed += 1

    # 4) 4 structural / root / accounting tamper trials:
    #    a) Single-nibble flip in cfo_brief_merkle_root
    t_root = copy.deepcopy(base_brief)
    t_root["cfo_brief_merkle_root"] = _flip_hex_nibble(str(t_root["cfo_brief_merkle_root"]))
    r_root = verify_cfo_brief(t_root)
    assert r_root["verified"] is False
    assert "cfo_brief_merkle_root" in r_root["failed_checks"]
    assert "merkle_inclusion_proofs" in r_root["failed_checks"]
    tamper_trials_executed += 1

    #    b) 1-cent tamper on priority_actions[0] (updating USD to match, leaving total untouched)
    t_act = copy.deepcopy(base_brief)
    new_act_c = int(t_act["priority_actions"][0]["impact_30d_cents"]) + 1
    t_act["priority_actions"][0]["impact_30d_cents"] = new_act_c
    t_act["priority_actions"][0]["impact_30d_usd"] = _cents_to_usd(new_act_c)
    r_act = verify_cfo_brief(t_act)
    assert r_act["verified"] is False
    assert "impact_conservation" in r_act["failed_checks"]
    tamper_trials_executed += 1

    #    c) 1-cent tamper on total_30d_impact_cents
    t_tot = copy.deepcopy(base_brief)
    t_tot["total_30d_impact_cents"] = int(t_tot["total_30d_impact_cents"]) + 1
    t_tot["total_30d_impact_usd"] = _cents_to_usd(int(t_tot["total_30d_impact_cents"]))
    r_tot = verify_cfo_brief(t_tot)
    assert r_tot["verified"] is False
    assert "impact_conservation" in r_tot["failed_checks"]
    tamper_trials_executed += 1

    #    d) 1-point tamper on cfo_health_score breaking 5-pillar parity
    t_score = copy.deepcopy(base_brief)
    orig_score = int(t_score["cfo_health_score"])
    t_score["cfo_health_score"] = orig_score - 1 if orig_score > 0 else 1
    r_score = verify_cfo_brief(t_score)
    assert r_score["verified"] is False
    assert "health_score_pillars" in r_score["failed_checks"]
    tamper_trials_executed += 1

    assert tamper_trials_executed == 34
    assert base_brief == base_snap


# ---------------------------------------------------------------------------
# 5. Subscription MRR/ARR Waterfall & Retention Invariants (130 trials)
# ---------------------------------------------------------------------------


def test_subscription_metrics_mrr_waterfall_and_retention_130_trials() -> None:
    rng = random.Random(20260905)
    seen_statuses: set[str] = set()
    starting_positive_checked = 0
    quick_ratio_none_seen = 0
    quick_ratio_finite_seen = 0

    for trial in range(130):
        gross_margin = round(rng.uniform(10.0, 95.0), 2)
        rows: list[dict[str, Any]] = []

        if trial == 0:
            # Edge: all-NEW cohort (starting MRR == 0, quick_ratio == None).
            n_subs = 6
            for i in range(n_subs):
                curr_c = rng.randint(999, 29_900)
                rows.append(
                    {
                        "subscriber_id": f"SUB-T{trial}-{i}",
                        "plan": _SUB_PLANS[i % len(_SUB_PLANS)],
                        "status": "NEW",
                        "prev_mrr_usd": 0.0,
                        "curr_mrr_usd": _cents_to_usd(curr_c),
                        "months_active": 1,
                        "citation": f"[subs_{trial}:{i + 2}]",
                    }
                )
        elif trial == 1:
            # Edge: zero-churn / zero-contraction expansion cohort (quick_ratio == None, GRR == 100%).
            for i in range(8):
                prev_c = rng.randint(1900, 14_900)
                curr_c = prev_c if i % 2 == 0 else prev_c + rng.randint(500, 10_000)
                st = "ACTIVE" if curr_c == prev_c else "EXPANDED"
                rows.append(
                    {
                        "subscriber_id": f"SUB-T{trial}-{i}",
                        "plan": _SUB_PLANS[i % len(_SUB_PLANS)],
                        "status": st,
                        "prev_mrr_usd": _cents_to_usd(prev_c),
                        "curr_mrr_usd": _cents_to_usd(curr_c),
                        "months_active": rng.randint(2, 18),
                    }
                )
        elif trial == 2:
            # Edge: 100% churn cohort (GRR == 0%, NRR == 0%).
            for i in range(5):
                prev_c = rng.randint(1999, 14_999)
                rows.append(
                    {
                        "subscriber_id": f"SUB-T{trial}-{i}",
                        "plan": _SUB_PLANS[i % len(_SUB_PLANS)],
                        "status": "CHURNED",
                        "prev_mrr_usd": _cents_to_usd(prev_c),
                        "curr_mrr_usd": 0.0 if i % 2 == 0 else _cents_to_usd(prev_c),
                        "months_active": rng.randint(1, 12),
                    }
                )
        elif trial == 3:
            # Edge: all-PAUSED zero-MRR ledger (status == NO_DATA).
            for i in range(3):
                rows.append(
                    {
                        "subscriber_id": f"SUB-T{trial}-{i}",
                        "plan": _SUB_PLANS[0],
                        "status": "PAUSED",
                        "prev_mrr_usd": 0.0,
                        "curr_mrr_usd": 0.0,
                        "months_active": 4,
                    }
                )
        else:
            n_subs = rng.randint(1, 25)
            for i in range(n_subs):
                status = SUBSCRIPTION_STATUSES[(trial + i) % len(SUBSCRIPTION_STATUSES)]
                plan = rng.choice(_SUB_PLANS)
                failed_attempts = 0
                days_past_due = 0

                if status == "ACTIVE":
                    mrr_c = rng.randint(999, 29_999)
                    prev_c, curr_c = mrr_c, mrr_c
                elif status == "NEW":
                    prev_c, curr_c = 0, rng.randint(999, 29_999)
                elif status == "REACTIVATED":
                    prev_c, curr_c = 0, rng.randint(1900, 29_999)
                elif status == "EXPANDED":
                    prev_c = rng.randint(999, 19_999)
                    curr_c = prev_c + rng.randint(1, 15_000)
                elif status == "CONTRACTED":
                    prev_c = rng.randint(2000, 29_999)
                    curr_c = rng.randint(1, prev_c - 1)
                elif status == "CHURNED":
                    prev_c = rng.randint(999, 29_999)
                    curr_c = 0
                elif status == "DUNNING":
                    mrr_c = rng.randint(1999, 29_999)
                    prev_c, curr_c = mrr_c, mrr_c
                    failed_attempts = rng.randint(1, 4)
                    days_past_due = rng.randint(1, 20)
                else:  # PAUSED
                    prev_c = 0 if (trial + i) % 2 == 0 else rng.randint(999, 9999)
                    curr_c = 0

                use_cents_keys = trial == 5
                row: dict[str, Any] = {
                    "subscriber_id": f"SUB-T{trial:03d}-{i:02d}",
                    "plan": plan,
                    "status": status,
                    "failed_payment_attempts": failed_attempts,
                    "days_past_due": days_past_due,
                    "months_active": rng.randint(1, 36),
                    "citation": f"[subs_{trial}.csv:{i + 2}]",
                }
                if use_cents_keys:
                    row["prev_mrr_cents"] = prev_c
                    row["curr_mrr_cents"] = curr_c
                else:
                    row["prev_mrr_usd"] = _cents_to_usd(prev_c)
                    row["curr_mrr_usd"] = _cents_to_usd(curr_c)
                rows.append(row)

        # Exercise wrapper dict input on trial 4 and list input on all others.
        payload: list[dict[str, Any]] | dict[str, Any] = (
            {"shop": f"Sub Shop #{trial}", "period_label": f"2026-{(trial % 12) + 1:02d}", "subscriptions": rows}
            if trial == 4
            else rows
        )
        payload_snap = copy.deepcopy(payload)

        report = analyze_subscriptions(
            payload,
            gross_margin_pct=gross_margin,
            period_label=f"2026-{(trial % 12) + 1:02d}",
            shop=f"Sub Shop #{trial}",
        )

        # 1) Strict non-mutation of inputs.
        assert payload == payload_snap

        # Track coverage across all 8 subscriber statuses.
        for sub in report["subscribers"]:
            seen_statuses.add(str(sub["status"]))

        # 2) Exact integer-cent MRR waterfall conservation.
        assert report["mrr_conservation_verified"] is True
        assert report["waterfall"]["mrr_conservation_verified"] is True
        reconciled_ending_c = (
            int(report["starting_mrr_cents"])
            + int(report["new_mrr_cents"])
            + int(report["expansion_mrr_cents"])
            + int(report["reactivation_mrr_cents"])
            - int(report["contraction_mrr_cents"])
            - int(report["churned_mrr_cents"])
        )
        assert reconciled_ending_c == int(report["ending_mrr_cents"])
        assert int(report["net_new_mrr_cents"]) == (
            int(report["ending_mrr_cents"]) - int(report["starting_mrr_cents"])
        )

        # Plan & dunning queue exact cent conservation.
        assert sum(int(p["mrr_cents"]) for p in report["by_plan"]) == int(report["ending_mrr_cents"])
        assert sum(int(p["arr_cents"]) for p in report["by_plan"]) == int(report["arr_cents"])
        assert sum(int(p["active_count"]) for p in report["by_plan"]) == int(report["active_subscribers"])
        assert sum(int(d["mrr_cents"]) for d in report["dunning_recovery_queue"]) == int(
            report["dunning_at_risk_mrr_cents"]
        )
        assert int(report["dunning_at_risk_arr_cents"]) == int(report["dunning_at_risk_mrr_cents"]) * 12

        # 3) Exact ARR identity.
        assert int(report["arr_cents"]) == int(report["ending_mrr_cents"]) * 12

        # 4) Exact retention bounds: 0 <= GRR <= 100 and GRR <= NRR whenever starting MRR > 0.
        grr = float(report["grr_pct"])
        nrr = float(report["nrr_pct"])
        assert 0.0 <= grr <= 100.0
        if int(report["starting_mrr_cents"]) > 0:
            starting_positive_checked += 1
            assert grr <= nrr
            assert nrr >= 0.0

        # 5) Finite Quick Ratio (None when zero contraction+churn, finite non-negative float otherwise).
        qr = report["quick_ratio"]
        gross_losses_c = int(report["contraction_mrr_cents"]) + int(report["churned_mrr_cents"])
        if gross_losses_c == 0:
            quick_ratio_none_seen += 1
            assert qr is None
        else:
            quick_ratio_finite_seen += 1
            assert isinstance(qr, float)
            assert math.isfinite(qr)
            assert qr >= 0.0

        assert report["status"] in HEALTH_STATUSES
        assert int(report["arpu_cents"]) >= 0
        assert int(report["implied_ltv_cents"]) >= 0

    assert seen_statuses == set(SUBSCRIPTION_STATUSES)
    assert starting_positive_checked >= 125
    assert quick_ratio_none_seen >= 2
    assert quick_ratio_finite_seen >= 100


# ---------------------------------------------------------------------------
# 6. Economic Nexus Monitor: Conservation, Monotonicity, NOMAD & NY (130 trials)
# ---------------------------------------------------------------------------


def test_nexus_monitor_conservation_and_registration_monotonicity_100_trials() -> None:
    rng = random.Random(20260906)
    assert len(_ALL_US_STATES) == 51
    seen_us_states: set[str] = set()
    monotonicity_checked = 0
    strict_exposure_drops = 0

    for trial in range(100):
        # Guarantee full coverage of all 51 US jurisdictions across the 100 trials.
        guaranteed_state = _ALL_US_STATES[trial % len(_ALL_US_STATES)]
        extra_states = rng.sample(list(_ALL_US_STATES), k=rng.randint(5, 14))
        trial_states = list(dict.fromkeys([guaranteed_state, *extra_states]))

        orders: list[dict[str, Any]] = []
        row_counter = 0

        for st_idx, st_code in enumerate(trial_states):
            meta = STATE_NEXUS_THRESHOLDS[st_code]
            rule = str(meta["rule"])
            sales_thr = meta["sales_threshold_usd"]
            txn_thr = meta["txn_threshold"]

            # Push first 2 taxable states above thresholds so registration monotonicity triggers.
            force_trigger = st_code in _TAXABLE_US_STATES and st_idx < 2
            n_rows_for_state = rng.randint(1, 3)

            if force_trigger:
                if rule == "SALES_AND_TXNS":
                    total_gross_c = rng.randint(52_000_000, 95_000_000)  # $520k .. $950k
                    total_txns = rng.randint(110, 400)
                elif rule == "SALES_OR_TXNS" and trial % 2 == 0:
                    # Trigger via transactions while sales stay below $100k.
                    total_gross_c = rng.randint(3_000_000, 9_500_000)
                    total_txns = rng.randint(int(txn_thr or 200) + 5, 450)
                else:
                    thr_c = int(sales_thr or 100_000) * 100
                    total_gross_c = rng.randint(thr_c + 100_000, thr_c + 25_000_000)
                    total_txns = rng.randint(40, 350)
            else:
                total_gross_c = rng.randint(50_000, 22_000_000)
                total_txns = rng.randint(1, 260)

            rem_gross = total_gross_c
            rem_txns = total_txns
            for r_i in range(n_rows_for_state):
                row_counter += 1
                if r_i == n_rows_for_state - 1:
                    chunk_gross_c = rem_gross
                    chunk_txns = rem_txns
                else:
                    chunk_gross_c = rng.randint(0, rem_gross)
                    chunk_txns = rng.randint(0, rem_txns)
                    rem_gross -= chunk_gross_c
                    rem_txns -= chunk_txns

                # Mix 100% taxable, partial taxable, and occasional 0-taxable (wholesale) rows.
                if (trial + row_counter) % 19 == 0:
                    chunk_taxable_c = 0
                elif (trial + row_counter) % 4 == 0:
                    chunk_taxable_c = int(chunk_gross_c * rng.uniform(0.50, 0.95))
                else:
                    chunk_taxable_c = chunk_gross_c

                # Exercise canonical 2-letter codes, lowercase codes, full state names & US-XX.
                state_repr_mode = (trial + st_idx + r_i) % 4
                if state_repr_mode == 0:
                    state_field = st_code
                elif state_repr_mode == 1:
                    state_field = st_code.lower()
                elif state_repr_mode == 2:
                    state_field = str(meta["name"])
                else:
                    state_field = f"US-{st_code}"

                orders.append(
                    {
                        "order_id": f"NX-{trial:03d}-{row_counter:03d}",
                        "state": state_field,
                        "gross_sales_usd": _cents_to_usd(chunk_gross_c),
                        "taxable_sales_usd": _cents_to_usd(chunk_taxable_c),
                        "order_count": chunk_txns,
                        "citation": f"[nexus_orders_{trial}.csv:{row_counter + 1}]",
                    }
                )

        # Inject 1..3 unmapped / international orders in every trial.
        n_unmapped = rng.randint(1, 3)
        for u_i in range(n_unmapped):
            row_counter += 1
            unmapped_code = rng.choice(_UNMAPPED_CODES)
            u_gross_c = rng.randint(1500, 3_500_000)
            orders.append(
                {
                    "order_id": f"INTL-{trial:03d}-{u_i}",
                    "state": unmapped_code,
                    "gross_sales_usd": _cents_to_usd(u_gross_c),
                    "order_count": rng.randint(1, 40),
                    "citation": f"[intl_{trial}.csv:{u_i + 2}]",
                }
            )

        # Optionally pre-register 0..2 non-forced states so both registered and unregistered exist.
        pre_reg_pool = [s for s in trial_states[2:] if s in _TAXABLE_US_STATES]
        registered_states = rng.sample(pre_reg_pool, k=min(len(pre_reg_pool), rng.randint(0, 2)))
        approaching_pct = round(rng.uniform(55.0, 95.0), 1)

        orders_snap = copy.deepcopy(orders)
        reg_snap = copy.deepcopy(registered_states)

        report = audit_economic_nexus(
            orders,
            registered_states=registered_states,
            approaching_pct=approaching_pct,
            shop=f"Nexus Shop #{trial}",
        )

        # 1) Strict non-mutation of inputs.
        assert orders == orders_snap
        assert registered_states == reg_snap

        # 2) Exact cross-state + unmapped sales, taxable sales & order conservation.
        assert report["jurisdiction_count"] == 51
        assert report["sales_conservation_verified"] is True
        assert report["sales_residual_cents"] == 0

        states_out = report["states"]
        for s_row in states_out:
            seen_us_states.add(str(s_row["state"]))

        mapped_gross_c = sum(int(s["gross_sales_cents"]) for s in states_out)
        mapped_taxable_c = sum(int(s["taxable_sales_cents"]) for s in states_out)
        mapped_orders = sum(int(s["order_count"]) for s in states_out)

        assert mapped_gross_c == int(report["mapped_gross_sales_cents"])
        assert mapped_gross_c + int(report["unmapped_sales_cents"]) == int(
            report["total_gross_sales_cents"]
        )
        assert mapped_taxable_c + int(report["unmapped_taxable_sales_cents"]) == int(
            report["total_taxable_sales_cents"]
        )
        assert mapped_orders + int(report["unmapped_order_count"]) == int(report["total_orders"])
        assert sum(int(s["estimated_exposure_cents"]) for s in states_out) == int(
            report["total_estimated_exposure_cents"]
        )
        assert (
            int(report["triggered_count"])
            + int(report["approaching_count"])
            + int(report["monitor_count"])
            + int(report["registered_count"])
            + int(report["exempt_count"])
            + int(report["safe_count"])
            == int(report["active_state_count"])
            == len(states_out)
        )

        # 3) Registration monotonicity: adding any TRIGGERED state to registered_states drops its
        #    exposure to 0 and strictly reduces (or preserves if 0 taxable) total exposure.
        if report["triggered_states"]:
            monotonicity_checked += 1
            state_by_code = {str(s["state"]): s for s in states_out}
            target_trig = rng.choice(report["triggered_states"])
            prev_state_exposure_c = int(state_by_code[target_trig]["estimated_exposure_cents"])
            prev_total_exposure_c = int(report["total_estimated_exposure_cents"])

            updated_reg = [*registered_states, target_trig]
            updated_reg_snap = copy.deepcopy(updated_reg)
            after_report = audit_economic_nexus(
                orders,
                registered_states=updated_reg,
                approaching_pct=approaching_pct,
                shop=f"Nexus Shop #{trial}",
            )
            assert orders == orders_snap
            assert updated_reg == updated_reg_snap
            assert after_report["sales_conservation_verified"] is True

            after_by_code = {str(s["state"]): s for s in after_report["states"]}
            assert after_by_code[target_trig]["status"] == "REGISTERED"
            assert int(after_by_code[target_trig]["estimated_exposure_cents"]) == 0
            assert target_trig not in after_report["triggered_states"]
            assert int(after_report["total_estimated_exposure_cents"]) == (
                prev_total_exposure_c - prev_state_exposure_c
            )
            if prev_state_exposure_c > 0:
                strict_exposure_drops += 1
                assert int(after_report["total_estimated_exposure_cents"]) < prev_total_exposure_c
            else:
                assert int(after_report["total_estimated_exposure_cents"]) <= prev_total_exposure_c

    assert seen_us_states == set(_ALL_US_STATES)
    assert monotonicity_checked >= 95
    assert strict_exposure_drops >= 90


def test_nexus_monitor_nomad_invariance_and_ny_conjunction_30_trials() -> None:
    rng = random.Random(20260907)

    for trial in range(30):
        # A) NOMAD invariance: arbitrary $1M..$10M sales across AK, DE, MT, NH, OR
        #    ALWAYS yield status EXEMPT_NO_SALES_TAX and exact 0 cents exposure.
        nomad_orders: list[dict[str, Any]] = []
        expected_nomad_gross_c = 0
        expected_nomad_txns = 0
        for code in _NOMAD_STATES:
            gross_c = rng.randint(100_000_000, 1_000_000_000)  # $1,000,000 .. $10,000,000
            txns = rng.randint(500, 50_000)
            expected_nomad_gross_c += gross_c
            expected_nomad_txns += txns
            nomad_orders.append(
                {
                    "state": code,
                    "gross_sales_usd": _cents_to_usd(gross_c),
                    "order_count": txns,
                    "citation": f"[nomad_{trial}:{code}]",
                }
            )

        # Even if caller passes NOMAD states in registered_states on odd trials, they stay EXEMPT.
        nomad_reg = list(_NOMAD_STATES) if trial % 2 == 1 else []
        nomad_snap = copy.deepcopy(nomad_orders)
        nomad_reg_snap = copy.deepcopy(nomad_reg)

        nomad_report = audit_economic_nexus(
            nomad_orders,
            registered_states=nomad_reg,
            shop=f"NOMAD Shop #{trial}",
        )
        assert nomad_orders == nomad_snap
        assert nomad_reg == nomad_reg_snap
        assert nomad_report["sales_conservation_verified"] is True
        assert nomad_report["total_gross_sales_cents"] == expected_nomad_gross_c
        assert nomad_report["total_orders"] == expected_nomad_txns
        assert nomad_report["total_estimated_exposure_cents"] == 0
        assert nomad_report["triggered_states"] == []
        assert nomad_report["registration_queue"] == []
        assert set(nomad_report["exempt_states"]) == set(_NOMAD_STATES)
        for st in nomad_report["states"]:
            assert st["status"] == "EXEMPT_NO_SALES_TAX"
            assert st["threshold_exceeded"] is False
            assert int(st["estimated_exposure_cents"]) == 0
            assert float(st["estimated_exposure_usd"]) == 0.0

        # B) New York SALES_AND_TXNS conjunction invariant ($500,000 AND 100 transactions):
        #    Trial 0 tests exact canonical boundaries ($600k/99, $400k/500, $500k/100);
        #    Trials 1..29 randomize across each of the three conjunction regimes.
        if trial == 0:
            high_sales_low_txns = (600_000.0, 99)
            low_sales_high_txns = (400_000.0, 500)
            both_met = (500_000.0, 100)
        else:
            high_sales_low_txns = (_cents_to_usd(rng.randint(50_000_000, 250_000_000)), rng.randint(1, 99))
            low_sales_high_txns = (_cents_to_usd(rng.randint(1_000_000, 49_999_999)), rng.randint(100, 2500))
            both_met = (_cents_to_usd(rng.randint(50_000_000, 250_000_000)), rng.randint(100, 2500))

        # Case 1: Sales >= $500k but txns < 100 -> MUST stay non-triggered, $0 exposure.
        ny_case1 = [{"state": "NY", "gross_sales_usd": high_sales_low_txns[0], "order_count": high_sales_low_txns[1]}]
        ny_case1_snap = copy.deepcopy(ny_case1)
        rep1 = audit_economic_nexus(ny_case1, shop=f"NY-C1-{trial}")
        assert ny_case1 == ny_case1_snap
        assert rep1["sales_conservation_verified"] is True
        ny1 = rep1["states"][0]
        assert ny1["state"] == "NY"
        assert ny1["rule"] == "SALES_AND_TXNS"
        assert ny1["threshold_exceeded"] is False
        assert ny1["status"] != "TRIGGERED"
        assert int(ny1["estimated_exposure_cents"]) == 0
        assert rep1["triggered_states"] == []

        # Case 2: Sales < $500k but txns >= 100 -> MUST stay non-triggered, $0 exposure.
        ny_case2 = [{"state": "NY", "gross_sales_usd": low_sales_high_txns[0], "order_count": low_sales_high_txns[1]}]
        ny_case2_snap = copy.deepcopy(ny_case2)
        rep2 = audit_economic_nexus(ny_case2, shop=f"NY-C2-{trial}")
        assert ny_case2 == ny_case2_snap
        assert rep2["sales_conservation_verified"] is True
        ny2 = rep2["states"][0]
        assert ny2["threshold_exceeded"] is False
        assert ny2["status"] != "TRIGGERED"
        assert int(ny2["estimated_exposure_cents"]) == 0
        assert rep2["triggered_states"] == []

        # Case 3: Sales >= $500k AND txns >= 100 -> MUST trigger TRIGGERED with positive exposure.
        ny_case3 = [{"state": "NY", "gross_sales_usd": both_met[0], "order_count": both_met[1]}]
        ny_case3_snap = copy.deepcopy(ny_case3)
        rep3 = audit_economic_nexus(ny_case3, shop=f"NY-C3-{trial}")
        assert ny_case3 == ny_case3_snap
        assert rep3["sales_conservation_verified"] is True
        ny3 = rep3["states"][0]
        assert ny3["threshold_exceeded"] is True
        assert ny3["status"] == "TRIGGERED"
        assert int(ny3["estimated_exposure_cents"]) > 0
        assert rep3["triggered_states"] == ["NY"]

        # Registering NY immediately zeros out exposure while preserving exact sales conservation.
        rep3_reg = audit_economic_nexus(ny_case3, registered_states=["NY"], shop=f"NY-C3-{trial}")
        assert ny_case3 == ny_case3_snap
        assert rep3_reg["sales_conservation_verified"] is True
        assert rep3_reg["states"][0]["status"] == "REGISTERED"
        assert int(rep3_reg["total_estimated_exposure_cents"]) == 0


# ---------------------------------------------------------------------------
# 7. Multi-Processor Payout Reconciliation & CPA Clearing Journal (130 trials)
# ---------------------------------------------------------------------------


def test_payout_reconciler_penny_conservation_and_clearing_journal_130_trials() -> None:
    rng = random.Random(20260908)
    assert len(SUPPORTED_PROCESSORS) == 7

    seen_processors: set[str] = set()
    seen_batch_statuses: set[str] = set()
    seen_match_methods: set[str] = set()
    seen_reconcil_statuses: set[str] = set()
    dict_wrapper_trials = 0
    two_arg_trials = 0
    pass2_matches = 0
    unmatched_deposit_trials = 0
    negative_expected_payout_batches = 0

    for trial in range(130):
        if trial == 0:
            # All 7 processors present, all batches cleanly matched (Pass-1 + Pass-2), 0 orphans.
            n_batches = len(SUPPORTED_PROCESSORS)
        elif trial == 1:
            # All batches in transit (empty bank_deposits) -> IN_TRANSIT_ONLY.
            n_batches = 4
        elif trial == 2:
            # Explicit negative expected payouts, split-wire deposit, cents-key batch, short-paid & orphan.
            n_batches = 5
        else:
            n_batches = rng.randint(1, 12)

        batches: list[dict[str, Any]] = []
        bank_deposits: list[dict[str, Any]] = []
        dep_seq = 0

        for b_idx in range(n_batches):
            proc = SUPPORTED_PROCESSORS[(trial + b_idx) % len(SUPPORTED_PROCESSORS)]
            payout_id = f"PAY-T{trial:03d}-{b_idx:02d}"
            settlement_date = f"2026-{(trial % 12) + 1:02d}-{(b_idx % 28) + 1:02d}"
            order_count = rng.randint(0, 250)

            if trial == 0:
                gross_c = rng.randint(80_000, 950_000)
                refunds_c = rng.randint(0, gross_c // 10)
                fees_c = rng.randint(100, gross_c // 12)
                cb_c = rng.choice([0, rng.randint(0, gross_c // 25)])
                ship_c = rng.randint(0, gross_c // 15)
                res_held_c = rng.choice([0, rng.randint(100, gross_c // 15)])
                res_rel_c = rng.choice([0, rng.randint(100, gross_c // 20)])
            elif trial == 2 and b_idx in (0, 1):
                # Force strictly negative expected_payout_cents to verify clearing-journal balance.
                gross_c = rng.randint(5_000, 20_000)
                refunds_c = gross_c + rng.randint(2_500, 15_000)
                fees_c = rng.randint(500, 3_000)
                cb_c = rng.randint(1_000, 8_000)
                ship_c = rng.randint(0, 2_000)
                res_held_c = rng.randint(1_000, 6_000)
                res_rel_c = 0
            else:
                gross_c = rng.choice([0, 1, 999, rng.randint(5_000, 1_500_000)])
                refunds_c = rng.choice([0, rng.randint(0, max(1, gross_c // 4))])
                fees_c = rng.choice([0, rng.randint(0, max(1, gross_c // 5))])
                cb_c = rng.choice([0, 0, rng.randint(0, max(1, gross_c // 6))])
                ship_c = rng.choice([0, rng.randint(0, max(1, gross_c // 8))])
                res_held_c = rng.choice([0, 0, rng.randint(100, max(101, gross_c // 5))])
                res_rel_c = rng.choice([0, 0, rng.randint(100, max(101, gross_c // 6))])

            exp_c = gross_c - refunds_c - fees_c - cb_c - ship_c - res_held_c + res_rel_c
            if exp_c < 0:
                negative_expected_payout_batches += 1

            use_cents_keys = (trial == 2 and b_idx == 2) or (trial == 9)
            batch_row: dict[str, Any] = {
                "payout_id": payout_id,
                "processor": proc,
                "settlement_date": settlement_date,
                "order_count": order_count,
                "citation": f"[payout_{trial}:{b_idx + 2}]",
            }
            if use_cents_keys:
                batch_row["gross_sales_cents"] = gross_c
                batch_row["refunds_cents"] = refunds_c
                batch_row["processor_fees_cents"] = fees_c
                batch_row["chargebacks_cents"] = cb_c
                batch_row["shipping_labels_cents"] = ship_c
                batch_row["reserve_held_cents"] = res_held_c
                batch_row["reserve_released_cents"] = res_rel_c
            else:
                batch_row["gross_sales_usd"] = _cents_to_usd(gross_c)
                batch_row["refunds_usd"] = _cents_to_usd(refunds_c)
                batch_row["processor_fees_usd"] = _cents_to_usd(fees_c)
                batch_row["chargebacks_usd"] = _cents_to_usd(cb_c)
                batch_row["shipping_labels_usd"] = _cents_to_usd(ship_c)
                batch_row["reserve_held_usd"] = _cents_to_usd(res_held_c)
                batch_row["reserve_released_usd"] = _cents_to_usd(res_rel_c)
            batches.append(batch_row)

            # Synthesize bank deposit scenario for this batch.
            dep_date = f"2026-{(trial % 12) + 1:02d}-{min(28, (b_idx % 26) + 2):02d}"
            if trial == 0:
                mode = "pass1_matched" if b_idx % 2 == 0 else "pass2_matched"
            elif trial == 1:
                mode = "missing"
            elif trial == 2:
                if b_idx == 0:
                    mode = "missing"
                elif b_idx == 1:
                    mode = "over_paid"
                elif b_idx == 2:
                    mode = "split_wire"
                elif b_idx == 3:
                    mode = "short_paid"
                else:
                    mode = "pass2_matched"
            else:
                mode = rng.choice(["pass1_matched", "pass2_matched", "short_paid", "over_paid", "missing"])

            # Bank deposit amounts must be non-negative; clamp negative/zero expected modes safely.
            if exp_c < 0 and mode in ("pass1_matched", "pass2_matched", "short_paid", "split_wire"):
                mode = "missing" if b_idx % 2 == 0 else "over_paid"
            elif exp_c == 0 and mode == "short_paid":
                mode = "pass1_matched"

            if mode == "pass1_matched":
                dep_seq += 1
                bank_deposits.append(
                    {
                        "deposit_id": f"DEP-T{trial:03d}-{dep_seq:02d}",
                        "payout_id": payout_id,
                        "processor": proc,
                        "deposit_date": dep_date,
                        "amount_usd": _cents_to_usd(exp_c),
                        "bank_account": "Mercury Operating ****4410",
                        "citation": f"[bank_{trial}:{dep_seq + 1}]",
                    }
                )
            elif mode == "pass2_matched":
                dep_seq += 1
                dep_row: dict[str, Any] = {
                    "deposit_id": f"DEP-T{trial:03d}-{dep_seq:02d}",
                    "processor": proc,
                    "deposit_date": dep_date,
                    "amount_usd": _cents_to_usd(exp_c),
                    "bank_account": "Mercury Operating ****4410",
                    "citation": f"[bank_{trial}:{dep_seq + 1}]",
                }
                if (trial + b_idx) % 2 == 0:
                    dep_row["payout_id"] = None
                bank_deposits.append(dep_row)
            elif mode == "split_wire" and exp_c >= 2:
                part1 = exp_c // 2
                part2 = exp_c - part1
                for part_c in (part1, part2):
                    dep_seq += 1
                    bank_deposits.append(
                        {
                            "deposit_id": f"DEP-T{trial:03d}-{dep_seq:02d}",
                            "payout_id": payout_id,
                            "processor": proc,
                            "deposit_date": dep_date,
                            "amount_cents": part_c,
                            "bank_account": "Mercury Operating ****4410",
                            "citation": f"[bank_{trial}:{dep_seq + 1}]",
                        }
                    )
            elif mode == "short_paid" and exp_c > 0:
                dep_seq += 1
                short_delta = rng.randint(1, exp_c)
                bank_deposits.append(
                    {
                        "deposit_id": f"DEP-T{trial:03d}-{dep_seq:02d}",
                        "payout_id": payout_id,
                        "processor": proc,
                        "deposit_date": dep_date,
                        "amount_usd": _cents_to_usd(exp_c - short_delta),
                        "bank_account": "Mercury Operating ****4410",
                        "citation": f"[bank_{trial}:{dep_seq + 1}]",
                    }
                )
            elif mode == "over_paid":
                dep_seq += 1
                dep_c = 0 if (trial == 2 and b_idx == 1) else max(0, exp_c) + rng.randint(1, 50_000)
                bank_deposits.append(
                    {
                        "deposit_id": f"DEP-T{trial:03d}-{dep_seq:02d}",
                        "payout_id": payout_id,
                        "processor": proc,
                        "deposit_date": dep_date,
                        "amount_usd": _cents_to_usd(dep_c),
                        "bank_account": "Mercury Operating ****4410",
                        "citation": f"[bank_{trial}:{dep_seq + 1}]",
                    }
                )

        # Inject 0..3 orphaned bank deposits on trials >= 2.
        if trial >= 2:
            n_orphans = 2 if trial == 2 else rng.randint(0, 3)
            for o_i in range(n_orphans):
                dep_seq += 1
                orphan_proc = rng.choice(SUPPORTED_PROCESSORS)
                orphan_amt_c = rng.randint(501, 250_003)
                orphan_row: dict[str, Any] = {
                    "deposit_id": f"DEP-ORPH-{trial:03d}-{o_i:02d}",
                    "payout_id": None if o_i % 2 == 0 else f"PAY-UNKNOWN-{trial:03d}-{o_i}",
                    "processor": orphan_proc,
                    "deposit_date": f"2026-{(trial % 12) + 1:02d}-{(o_i % 27) + 1:02d}",
                    "amount_usd": _cents_to_usd(orphan_amt_c),
                    "bank_account": "Mercury Operating ****4410",
                    "citation": f"[bank_orphan_{trial}:{o_i + 1}]",
                }
                bank_deposits.append(orphan_row)

        # Shuffle deposit feed on odd trials to test order-resilience of matching.
        if trial % 2 == 1 and len(bank_deposits) > 1:
            rng.shuffle(bank_deposits)

        batches_snap = copy.deepcopy(batches)
        deposits_snap = copy.deepcopy(bank_deposits)

        # Exercise both two-arg and dict-wrapper call conventions (50% / 50%).
        if trial % 2 == 0:
            two_arg_trials += 1
            report = reconcile_payouts(
                batches,
                bank_deposits,
                shop=f"Payout Shop #{trial}",
            )
            assert batches == batches_snap
            assert bank_deposits == deposits_snap
        else:
            dict_wrapper_trials += 1
            if trial % 6 == 1:
                wrapper: dict[str, Any] = {
                    "shop": f"Payout Shop #{trial}",
                    "settlements": batches,
                    "deposits": bank_deposits,
                }
            else:
                wrapper = {
                    "shop": f"Payout Shop #{trial}",
                    "batches": batches,
                    "bank_deposits": bank_deposits,
                }
            wrapper_snap = copy.deepcopy(wrapper)
            report = reconcile_payouts(wrapper)
            assert wrapper == wrapper_snap
            assert batches == batches_snap
            assert bank_deposits == deposits_snap

        # Track statuses & coverage.
        assert report["status"] in RECONCILIATION_STATUSES
        seen_reconcil_statuses.add(str(report["status"]))
        if trial == 0:
            assert report["status"] == "RECONCILED"
        elif trial == 1:
            assert report["status"] == "IN_TRANSIT_ONLY"

        out_batches = report["batches"]
        out_unmatched = report["unmatched_deposits"]
        assert int(report["batch_count"]) == n_batches == len(out_batches)
        assert int(report["deposit_count"]) == len(bank_deposits)
        assert int(report["unmatched_deposit_count"]) == len(out_unmatched)
        if out_unmatched:
            unmatched_deposit_trials += 1

        assert (
            int(report["matched_count"])
            + int(report["short_paid_count"])
            + int(report["over_paid_count"])
            + int(report["in_transit_count"])
            == n_batches
        )

        # Per-batch exact settlement equation & telemetry tracking.
        for b in out_batches:
            assert b["status"] in BATCH_STATUSES
            seen_processors.add(str(b["processor"]))
            seen_batch_statuses.add(str(b["status"]))
            seen_match_methods.add(str(b["match_method"]))
            if b["match_method"] == "PROCESSOR_AMOUNT":
                pass2_matches += 1
            assert int(b["expected_payout_cents"]) == (
                int(b["gross_sales_cents"])
                - int(b["refunds_cents"])
                - int(b["processor_fees_cents"])
                - int(b["chargebacks_cents"])
                - int(b["shipping_labels_cents"])
                - int(b["reserve_held_cents"])
                + int(b["reserve_released_cents"])
            )
            assert int(b["variance_cents"]) == (
                int(b["bank_deposited_cents"]) - int(b["expected_payout_cents"])
            )
            assert int(b["reserve_net_held_cents"]) == (
                int(b["reserve_held_cents"]) - int(b["reserve_released_cents"])
            )

        # 1) All 4 penny conservation identities (0c drift).
        assert report["reconciliation_conservation_verified"] is True
        sum_batch_expected_c = sum(int(b["expected_payout_cents"]) for b in out_batches)
        sum_batch_deposited_c = sum(int(b["bank_deposited_cents"]) for b in out_batches)
        sum_batch_variance_c = sum(int(b["variance_cents"]) for b in out_batches)
        sum_unmatched_c = sum(int(u["amount_cents"]) for u in out_unmatched)

        assert sum_unmatched_c == int(report["unmatched_deposits_cents"])
        assert sum_batch_deposited_c == int(report["matched_bank_deposited_cents"])
        assert sum_batch_expected_c == int(report["total_expected_payout_cents"])
        assert sum_batch_deposited_c + int(report["unmatched_deposits_cents"]) == int(
            report["total_bank_deposited_cents"]
        )
        assert int(report["total_bank_deposited_cents"]) - int(
            report["total_expected_payout_cents"]
        ) == int(report["net_variance_cents"])
        assert sum_batch_variance_c + int(report["unmatched_deposits_cents"]) == int(
            report["net_variance_cents"]
        )
        assert int(report["total_expected_payout_cents"]) == (
            int(report["total_gross_sales_cents"])
            - int(report["total_refunds_cents"])
            - int(report["total_processor_fees_cents"])
            - int(report["total_chargebacks_cents"])
            - int(report["total_shipping_labels_cents"])
            - int(report["total_reserve_held_cents"])
            + int(report["total_reserve_released_cents"])
        )

        # 2) Exact balanced CPA clearing-account double-entry journal.
        assert report["clearing_journal_balanced"] is True
        journal = report["clearing_journal"]
        assert journal["balanced"] is True
        assert int(journal["imbalance_cents"]) == 0
        assert int(journal["debits_cents"]) == int(journal["credits_cents"])
        assert int(journal["total_debits_cents"]) == int(journal["debits_cents"])
        assert int(journal["total_credits_cents"]) == int(journal["credits_cents"])

        entries = journal["entries"]
        assert len(entries) == int(journal["entry_count"])
        assert sum(int(e["debit_cents"]) for e in entries) == int(journal["debits_cents"])
        assert sum(int(e["credit_cents"]) for e in entries) == int(journal["credits_cents"])
        for entry in entries:
            assert entry["account_code"] in CLEARING_CHART_OF_ACCOUNTS
            dr_c = int(entry["debit_cents"])
            cr_c = int(entry["credit_cents"])
            assert dr_c >= 0 and cr_c >= 0
            assert (dr_c > 0) != (cr_c > 0)

        # 3) Exact per-processor `by_processor` rollup conservation.
        by_proc = report["by_processor"]
        assert sum(int(p["gross_sales_cents"]) for p in by_proc) == int(
            report["total_gross_sales_cents"]
        )
        assert sum(int(p["expected_payout_cents"]) for p in by_proc) == int(
            report["total_expected_payout_cents"]
        )
        assert sum(int(p["bank_deposited_cents"]) for p in by_proc) == int(
            report["total_bank_deposited_cents"]
        )
        assert sum(int(p["in_transit_cents"]) for p in by_proc) == int(
            report["total_in_transit_cents"]
        )
        assert sum(int(p["unmatched_deposits_cents"]) for p in by_proc) == int(
            report["unmatched_deposits_cents"]
        )
        assert sum(int(p["variance_cents"]) for p in by_proc) == int(report["net_variance_cents"])
        assert sum(int(p["refunds_cents"]) for p in by_proc) == int(report["total_refunds_cents"])
        assert sum(int(p["processor_fees_cents"]) for p in by_proc) == int(
            report["total_processor_fees_cents"]
        )
        assert sum(int(p["chargebacks_cents"]) for p in by_proc) == int(
            report["total_chargebacks_cents"]
        )
        assert sum(int(p["shipping_labels_cents"]) for p in by_proc) == int(
            report["total_shipping_labels_cents"]
        )
        assert sum(int(p["reserve_held_cents"]) for p in by_proc) == int(
            report["total_reserve_held_cents"]
        )
        assert sum(int(p["reserve_released_cents"]) for p in by_proc) == int(
            report["total_reserve_released_cents"]
        )
        assert sum(int(p["reserve_net_held_cents"]) for p in by_proc) == int(
            report["total_reserve_net_held_cents"]
        )
        assert sum(int(p["batch_count"]) for p in by_proc) == int(report["batch_count"])
        assert sum(int(p["order_count"]) for p in by_proc) == int(report["total_order_count"])
        assert sum(int(p["unmatched_deposit_count"]) for p in by_proc) == int(
            report["unmatched_deposit_count"]
        )

    assert seen_processors == set(SUPPORTED_PROCESSORS)
    assert seen_batch_statuses == set(BATCH_STATUSES)
    assert {"EXACT_PAYOUT_ID", "PROCESSOR_AMOUNT", "UNMATCHED"} <= seen_match_methods
    assert {"RECONCILED", "IN_TRANSIT_ONLY", "DISCREPANCY_FOUND"} <= seen_reconcil_statuses
    assert dict_wrapper_trials == 65
    assert two_arg_trials == 65
    assert pass2_matches >= 30
    assert unmatched_deposit_trials >= 60
    assert negative_expected_payout_batches >= 2


# ---------------------------------------------------------------------------
# 8. Chargeback Shield: Loss Conservation, Zero-PII & VAMP/ECP Monotonicity (130 trials)
# ---------------------------------------------------------------------------


def test_chargeback_shield_loss_conservation_pii_and_vamp_monotonicity_130_trials() -> None:
    rng = random.Random(20260909)

    seen_reason_codes: set[str] = set()
    seen_dispute_statuses: set[str] = set()
    seen_visa_statuses: set[str] = set()
    seen_mc_statuses: set[str] = set()
    seen_overall_statuses: set[str] = set()
    render_samples_checked = 0
    wrapper_trials = 0
    flagged_customers_seen = 0
    strict_bps_increases = 0
    strict_visa_headroom_drops = 0
    strict_mc_headroom_drops = 0

    for trial in range(130):
        # Cover exact boundaries on trials 0..2 and full randomized space on trials 3..129.
        if trial == 0:
            target_orders = 10
            n_returns = 0
            n_chargebacks = 0
            dispute_fee_usd = 0.0
        elif trial == 1:
            target_orders = 600
            n_returns = 12
            n_chargebacks = 4  # 4/600 = 67 bps -> Visa EARLY_WARNING, Mastercard COMPLIANT
            dispute_fee_usd = 35.0
        elif trial == 2:
            target_orders = 100
            n_returns = 8
            n_chargebacks = 0  # Serial returner -> RETURN_ABUSE_ALERT
            dispute_fee_usd = 15.0
        else:
            target_orders = rng.randint(10, 600)
            n_returns = rng.randint(0, 25)
            n_chargebacks = rng.randint(0, 12)
            dispute_fee_usd = _cents_to_usd(rng.randint(0, 3500))

        # Build synthetic customer PII pool with distinctive canary domain & names.
        n_customers = rng.randint(4, 10)
        customers: list[tuple[str, str]] = [
            (f"customer_{trial}_{j}@pii-canary.example", f"PiiCanary Buyer {trial}-{j}")
            for j in range(n_customers)
        ]
        injected_pii: list[str] = []
        for email, cname in customers:
            injected_pii.append(email)
            injected_pii.append(cname)

        events: list[dict[str, Any]] = []

        # 1) Emit itemized + bulk ORDER events summing to exact target_orders in [10, 600].
        itemized_orders = min(target_orders, rng.randint(4, min(target_orders, 12)))
        for o_i in range(itemized_orders):
            c_email, c_name = customers[o_i % n_customers]
            sku = _CHARGEBACK_SKUS[(trial + o_i) % len(_CHARGEBACK_SKUS)]
            amt_c = rng.randint(1_500, 35_000)
            events.append(
                {
                    "event_id": f"ORD-{trial:03d}-{o_i:02d}",
                    "event_type": "ORDER",
                    "order_count": 1,
                    "amount_usd": _cents_to_usd(amt_c),
                    "sku": sku,
                    "customer_email": c_email,
                    "customer_name": c_name,
                    "reason_code": "",
                    "dispute_status": "",
                    "has_avs_match": True,
                    "has_delivery_proof": True,
                    "citation": f"[orders_{trial}:{o_i + 1}]",
                }
            )

        rem_orders = target_orders - itemized_orders
        if rem_orders > 0:
            n_bulk = rng.randint(1, min(4, rem_orders))
            for b_i in range(n_bulk):
                chunk = rem_orders if b_i == n_bulk - 1 else rng.randint(1, rem_orders - (n_bulk - 1 - b_i))
                rem_orders -= chunk
                sku = _CHARGEBACK_SKUS[(trial + b_i) % len(_CHARGEBACK_SKUS)]
                unit_c = rng.randint(2_000, 18_000)
                bulk_email, bulk_name = customers[0] if b_i == 0 else ("", "")
                events.append(
                    {
                        "event_id": f"ORD-BULK-{trial:03d}-{b_i:02d}",
                        "event_type": "ORDER",
                        "order_count": chunk,
                        "amount_usd": _cents_to_usd(unit_c * chunk),
                        "sku": sku,
                        "customer_email": bulk_email,
                        "customer_name": bulk_name,
                        "reason_code": "",
                        "dispute_status": "",
                        "has_avs_match": True,
                        "has_delivery_proof": True,
                        "citation": f"[orders_bulk_{trial}:{b_i + 1}]",
                    }
                )

        # 2) Emit RETURN events (0..25) across all REASON_CODES with injected PII.
        for r_i in range(n_returns):
            # Bias serial returns onto customer 0 on trial 2 and even trials to trigger risk clusters.
            if trial == 2 or (trial % 2 == 0 and r_i < 4):
                c_email, c_name = customers[0]
            else:
                c_email, c_name = customers[rng.randrange(n_customers)]
            reason = REASON_CODES[(trial + r_i) % len(REASON_CODES)]
            seen_reason_codes.add(reason)
            sku = _CHARGEBACK_SKUS[(trial + r_i) % len(_CHARGEBACK_SKUS)]
            ret_amt_c = rng.randint(500, 25_000)
            cite = (
                f"[orders_{trial}:{c_email}:{r_i + 1}]"
                if (trial % 15 == 0 and r_i == 0)
                else f"[returns_{trial}:{r_i + 1}]"
            )
            ret_row: dict[str, Any] = {
                "event_id": f"RET-{trial:03d}-{r_i:02d}",
                "event_type": "RETURN",
                "order_count": 1,
                "amount_usd": _cents_to_usd(ret_amt_c),
                "sku": sku,
                "customer_email": c_email,
                "customer_name": c_name,
                "reason_code": reason,
                "dispute_status": "",
                "has_avs_match": True,
                "has_delivery_proof": True,
                "citation": cite,
            }
            if trial % 15 == 0 and r_i == 0:
                ret_row["metadata"] = {"buyer_email": c_email, "cardholder_name": c_name}
            events.append(ret_row)

        # 3) Emit CHARGEBACK events (0..12) across all REASON_CODES & OPEN/WON/LOST statuses.
        for c_i in range(n_chargebacks):
            c_email, c_name = customers[(c_i + 1) % n_customers]
            reason = (
                REASON_CODES[(trial + c_i) % len(REASON_CODES)]
                if c_i < 2
                else rng.choice(REASON_CODES)
            )
            d_status = (
                DISPUTE_STATUSES[(trial + c_i) % len(DISPUTE_STATUSES)]
                if c_i < 2
                else rng.choice(DISPUTE_STATUSES)
            )
            seen_reason_codes.add(reason)
            seen_dispute_statuses.add(d_status)
            cb_amt_c = rng.randint(500, 45_000)
            cb_row: dict[str, Any] = {
                "event_id": f"CB-{trial:03d}-{c_i:02d}",
                "event_type": "CHARGEBACK",
                "order_count": 1,
                "sku": _CHARGEBACK_SKUS[(trial + c_i) % len(_CHARGEBACK_SKUS)],
                "customer_email": c_email,
                "customer_name": c_name,
                "reason_code": reason,
                "dispute_status": d_status,
                "has_avs_match": bool(rng.getrandbits(1)),
                "has_delivery_proof": bool(rng.getrandbits(1)),
                "citation": f"[disputes_{trial}:{c_i + 1}]",
            }
            if trial == 7:
                cb_row["amount_cents"] = cb_amt_c
            else:
                cb_row["amount_usd"] = _cents_to_usd(cb_amt_c)
            events.append(cb_row)

        use_wrapper = trial % 4 == 0
        payload: list[dict[str, Any]] | dict[str, Any]
        if use_wrapper:
            wrapper_trials += 1
            payload = {"shop": f"Shield Shop #{trial}", "events": events}
        else:
            payload = events

        payload_snap = copy.deepcopy(payload)
        events_snap = copy.deepcopy(events)
        salt = f"omni-salt-{trial % 7}"

        report = audit_chargeback_shield(
            payload,
            dispute_fee_usd=dispute_fee_usd,
            salt=salt,
            shop=f"Shield Shop #{trial}",
        )

        # 1) Exact copy.deepcopy non-mutation of input events.
        assert payload == payload_snap
        assert events == events_snap

        # Track status coverage.
        assert report["visa_vamp_status"] in VISA_VAMP_STATUSES
        assert report["mastercard_ecp_status"] in MASTERCARD_ECP_STATUSES
        assert report["overall_status"] in OVERALL_STATUSES
        seen_visa_statuses.add(str(report["visa_vamp_status"]))
        seen_mc_statuses.add(str(report["mastercard_ecp_status"]))
        seen_overall_statuses.add(str(report["overall_status"]))
        if int(report["flagged_customer_count"]) > 0:
            flagged_customers_seen += 1

        # 2) Exact integer-cent combined-loss conservation.
        assert report["loss_conservation_verified"] is True
        assert int(report["total_orders"]) == target_orders
        assert int(report["return_count"]) == n_returns
        assert int(report["chargeback_count"]) == n_chargebacks
        assert (
            int(report["open_chargeback_count"])
            + int(report["won_chargeback_count"])
            + int(report["lost_chargeback_count"])
            == n_chargebacks
        )
        assert int(report["chargeback_fee_cents"]) == (
            int(report["chargeback_count"]) * int(report["dispute_fee_cents"])
        )
        assert int(report["total_chargeback_loss_cents"]) == (
            int(report["chargeback_principal_cents"]) + int(report["chargeback_fee_cents"])
        )
        assert (
            int(report["return_amount_cents"])
            + int(report["chargeback_principal_cents"])
            + int(report["chargeback_fee_cents"])
            == int(report["total_combined_loss_cents"])
        )
        assert len(report["representment_queue"]) == int(report["open_chargeback_count"])
        assert sum(int(q["recoverable_cents"]) for q in report["representment_queue"]) == int(
            report["recoverable_open_cents"]
        )

        # Exact SKU radar & reason-code breakdown conservation.
        assert sum(int(s["order_count"]) for s in report["sku_defect_radar"]) == target_orders
        assert sum(int(s["gross_sales_cents"]) for s in report["sku_defect_radar"]) == int(
            report["gross_sales_cents"]
        )
        assert sum(int(s["return_amount_cents"]) for s in report["sku_defect_radar"]) == int(
            report["return_amount_cents"]
        )
        assert sum(int(s["combined_loss_cents"]) for s in report["sku_defect_radar"]) == int(
            report["total_combined_loss_cents"]
        )
        assert sum(int(r["combined_loss_cents"]) for r in report["reason_code_breakdown"]) == int(
            report["total_combined_loss_cents"]
        )

        assert int(report["disputes_until_visa_breach"]) >= 0
        assert int(report["disputes_until_mastercard_breach"]) >= 0

        # 3) Zero-PII-Leak Cryptographic Invariant across JSON + sampled Terminal/Markdown outputs.
        assert report["pii_redacted"] is True
        report_json = json.dumps(report, sort_keys=True)
        report_json_lower = report_json.lower()
        assert "pii-canary.example" not in report_json_lower
        assert "piicanary" not in report_json_lower
        for pii_tok in injected_pii:
            assert pii_tok.lower() not in report_json_lower

        for item in (*report["representment_queue"], *report["flagged_customers"]):
            chash = str(item["customer_hash"])
            assert chash.startswith("cust_")
            assert len(chash) == 17
            assert set(chash[5:]) <= _HEX_CHARS

        if trial % 10 == 0:
            render_samples_checked += 1
            report_snap = copy.deepcopy(report)
            term_out = render_chargeback_terminal(report)
            md_out = render_chargeback_markdown(report)
            assert report == report_snap

            term_lower = term_out.lower()
            md_lower = md_out.lower()
            assert "pii-canary.example" not in term_lower
            assert "piicanary" not in term_lower
            assert "pii-canary.example" not in md_lower
            assert "piicanary" not in md_lower
            for pii_tok in injected_pii:
                assert pii_tok.lower() not in term_lower
                assert pii_tok.lower() not in md_lower

        # 4) Visa VAMP / Mastercard ECP Monotonicity under +1 OPEN chargeback injection.
        extra_email = f"customer_{trial}_extra@pii-canary.example"
        extra_name = f"PiiCanary Extra {trial}"
        extra_cb_c = rng.randint(1_000, 35_000)
        extra_cb: dict[str, Any] = {
            "event_id": f"CB-EXTRA-{trial:03d}",
            "event_type": "CHARGEBACK",
            "order_count": 1,
            "amount_usd": _cents_to_usd(extra_cb_c),
            "sku": _CHARGEBACK_SKUS[trial % len(_CHARGEBACK_SKUS)],
            "customer_email": extra_email,
            "customer_name": extra_name,
            "reason_code": REASON_CODES[trial % len(REASON_CODES)],
            "dispute_status": "OPEN",
            "has_avs_match": True,
            "has_delivery_proof": bool(trial % 2 == 0),
            "citation": f"[disputes_extra_{trial}:1]",
        }
        augmented_events = [*copy.deepcopy(events), extra_cb]
        augmented_payload: list[dict[str, Any]] | dict[str, Any] = (
            {"shop": f"Shield Shop #{trial}", "events": augmented_events}
            if use_wrapper
            else augmented_events
        )
        augmented_snap = copy.deepcopy(augmented_payload)

        after = audit_chargeback_shield(
            augmented_payload,
            dispute_fee_usd=dispute_fee_usd,
            salt=salt,
            shop=f"Shield Shop #{trial}",
        )
        assert augmented_payload == augmented_snap
        assert after["loss_conservation_verified"] is True
        assert after["pii_redacted"] is True

        after_json_lower = json.dumps(after, sort_keys=True).lower()
        assert "pii-canary.example" not in after_json_lower
        assert "piicanary" not in after_json_lower
        assert extra_email.lower() not in after_json_lower
        assert extra_name.lower() not in after_json_lower

        assert int(after["total_orders"]) == int(report["total_orders"])
        assert int(after["chargeback_count"]) == int(report["chargeback_count"]) + 1
        assert int(after["open_chargeback_count"]) == int(report["open_chargeback_count"]) + 1

        # Dispute rate monotonically increases or preserves; headroom monotonically decreases or preserves (>= 0).
        assert int(after["dispute_rate_bps"]) >= int(report["dispute_rate_bps"])
        assert float(after["dispute_rate_pct"]) >= float(report["dispute_rate_pct"])
        assert 0 <= int(after["disputes_until_visa_breach"]) <= int(
            report["disputes_until_visa_breach"]
        )
        assert 0 <= int(after["disputes_until_mastercard_breach"]) <= int(
            report["disputes_until_mastercard_breach"]
        )
        assert int(after["disputes_until_visa_breach"]) == max(
            0, int(report["disputes_until_visa_breach"]) - 1
        )
        assert int(after["disputes_until_mastercard_breach"]) == max(
            0, int(report["disputes_until_mastercard_breach"]) - 1
        )
        assert (
            _VISA_STATUS_RANK[str(after["visa_vamp_status"])]
            >= _VISA_STATUS_RANK[str(report["visa_vamp_status"])]
        )
        assert (
            _MC_STATUS_RANK[str(after["mastercard_ecp_status"])]
            >= _MC_STATUS_RANK[str(report["mastercard_ecp_status"])]
        )

        # Exact integer-cent loss & open-recoverable increment under +1 OPEN chargeback.
        expected_delta_c = extra_cb_c + int(report["dispute_fee_cents"])
        assert (
            int(after["total_combined_loss_cents"]) - int(report["total_combined_loss_cents"])
            == expected_delta_c
        )
        assert (
            int(after["recoverable_open_cents"]) - int(report["recoverable_open_cents"])
            == expected_delta_c
        )

        if int(after["dispute_rate_bps"]) > int(report["dispute_rate_bps"]):
            strict_bps_increases += 1
        if int(after["disputes_until_visa_breach"]) < int(report["disputes_until_visa_breach"]):
            strict_visa_headroom_drops += 1
        if int(after["disputes_until_mastercard_breach"]) < int(
            report["disputes_until_mastercard_breach"]
        ):
            strict_mc_headroom_drops += 1

    assert seen_reason_codes == set(REASON_CODES)
    assert seen_dispute_statuses == set(DISPUTE_STATUSES)
    assert {"COMPLIANT", "EARLY_WARNING", "BREACH", "EXCESSIVE"} <= seen_visa_statuses
    assert {"COMPLIANT", "BREACH", "EXCESSIVE"} <= seen_mc_statuses
    assert {"HEALTHY", "RETURN_ABUSE_ALERT", "EARLY_WARNING", "NETWORK_BREACH"} <= (
        seen_overall_statuses
    )
    assert render_samples_checked == 13
    assert wrapper_trials >= 30
    assert flagged_customers_seen >= 20
    assert strict_bps_increases == 130
    assert strict_visa_headroom_drops >= 20
    assert strict_mc_headroom_drops >= 20


# ---------------------------------------------------------------------------
# 9. GAAP 3-Statement Financial Package & 4-Way Exact-Cent Tie-Out (130 trials)
# ---------------------------------------------------------------------------


def test_financial_statements_four_way_gaap_tie_out_130_trials() -> None:
    rng = random.Random(20260910)

    accumulated_deficit_trials = 0
    zero_debt_trials = 0
    zero_curr_liab_trials = 0
    nonpositive_equity_trials = 0
    disposal_gain_trials = 0
    disposal_loss_trials = 0
    profitable_trials = 0
    net_loss_trials = 0
    zero_revenue_trials = 0
    zero_tax_rate_trials = 0
    high_tax_rate_trials = 0
    capex_trials = 0
    debt_proceeds_trials = 0
    debt_repayments_trials = 0
    equity_contrib_trials = 0
    owner_draws_trials = 0
    unbalanced_rejections = 0

    for trial in range(130):
        # 1) Construct a guaranteed-balanced opening balance sheet (0c imbalance)
        #    covering edge regimes on trials 0..4 and full randomized space on 5..129.
        zero_debt_mode = trial == 0 or (trial >= 5 and trial % 5 == 0)
        zero_curr_liab_mode = trial == 0 or (trial >= 5 and trial % 7 == 0)
        deficit_mode = trial == 1 or (trial >= 5 and trial % 3 == 0)
        neg_equity_mode = trial == 1 or (trial >= 5 and trial % 15 == 1)
        loss_period_mode = trial == 1 or (trial >= 5 and trial % 3 == 1)
        zero_rev_mode = trial == 2

        open_cash_c = rng.randint(50_000, 25_000_000)
        open_ar_c = 0 if trial == 0 else rng.randint(0, 8_000_000)
        open_inv_c = rng.randint(0, 15_000_000)
        open_prep_c = rng.randint(0, 2_500_000)
        open_ppe_c = rng.randint(100_000, 20_000_000)
        open_assets_c = open_cash_c + open_ar_c + open_inv_c + open_prep_c + open_ppe_c

        if zero_curr_liab_mode:
            open_ap_c = 0
            open_acc_c = 0
            open_tax_p_c = 0
        else:
            open_ap_c = rng.randint(10_000, 7_000_000)
            open_acc_c = rng.randint(0, 3_500_000)
            open_tax_p_c = rng.randint(0, 2_000_000)

        if zero_debt_mode:
            open_debt_c = 0
        elif neg_equity_mode:
            # Force Liabilities > Assets so opening total equity is strictly negative.
            open_debt_c = open_assets_c + rng.randint(50_000, 2_500_000)
        else:
            open_debt_c = rng.randint(50_000, 15_000_000)

        open_liabs_c = open_ap_c + open_acc_c + open_tax_p_c + open_debt_c
        open_equity_c = open_assets_c - open_liabs_c

        if deficit_mode:
            open_cc_c = max(0, open_equity_c) + rng.randint(25_000, 4_000_000)
        elif open_equity_c > 0:
            open_cc_c = rng.randint(0, open_equity_c)
        else:
            open_cc_c = rng.randint(0, 1_500_000)
        open_re_c = open_equity_c - open_cc_c
        assert open_assets_c == open_liabs_c + open_cc_c + open_re_c

        # 2) Income activity covering profitable, net-loss, zero-revenue, and 0%-45% tax rates.
        if zero_rev_mode:
            gross_rev_c = 0
            ret_disc_c = 0
            cogs_c = 0
        else:
            gross_rev_c = rng.randint(500_000, 60_000_000)
            ret_disc_c = rng.randint(0, gross_rev_c // 6)
            net_rev_tmp = gross_rev_c - ret_disc_c
            if loss_period_mode:
                cogs_c = rng.randint(net_rev_tmp // 2, net_rev_tmp + 2_000_000)
            else:
                cogs_c = rng.randint(net_rev_tmp // 10, (net_rev_tmp * 4) // 10)

        ship_c = rng.randint(0, 3_500_000)
        mkt_c = rng.randint(0, 6_000_000)
        pay_c = rng.randint(0, 5_000_000)
        soft_rent_c = rng.randint(0, 1_800_000)
        dep_c = rng.randint(0, min(open_ppe_c // 4, 1_500_000))
        if not loss_period_mode and not zero_rev_mode:
            # Ensure profitable trials stay comfortably net-income positive before disposal.
            max_opex = max(0, (gross_rev_c - ret_disc_c - cogs_c) // 2)
            ship_c = min(ship_c, max_opex // 5)
            mkt_c = min(mkt_c, max_opex // 4)
            pay_c = min(pay_c, max_opex // 4)
            soft_rent_c = min(soft_rent_c, max_opex // 6)
            dep_c = min(dep_c, max_opex // 8)

        interest_c = 0 if zero_debt_mode else rng.randint(1_000, 450_000)

        if trial == 0 or trial % 11 == 0:
            tax_rate_pct = 0.0
        elif trial in (1, 3) or trial % 13 == 0:
            tax_rate_pct = 45.0
        else:
            tax_rate_pct = round(rng.uniform(0.0, 45.0), 2)

        # 3) Working capital ending balances (omit section on trial 4 to test defaults).
        if zero_curr_liab_mode:
            end_ap_c = 0
            end_acc_c = 0
            end_tax_p_c = 0
        else:
            end_ap_c = rng.randint(0, 8_000_000)
            end_acc_c = rng.randint(0, 4_000_000)
            end_tax_p_c = rng.randint(0, 2_500_000)

        end_ar_c = rng.randint(0, 9_000_000)
        end_inv_c = rng.randint(0, 16_000_000)
        end_prep_c = rng.randint(0, 3_000_000)

        # 4) CapEx, asset disposal gain/loss, debt proceeds/repayments, equity & draws.
        capex_c = rng.randint(50_000, 4_000_000) if (trial == 3 or trial % 4 != 0) else 0

        if trial in (2, 3) or (trial >= 5 and trial % 3 == 1):
            # Asset disposal gain: proceeds > NBV.
            disp_nbv_c = rng.randint(10_000, max(10_000, open_ppe_c // 3))
            sale_proc_c = disp_nbv_c + rng.randint(500, 900_000)
        elif trial == 1 or (trial >= 5 and trial % 3 == 2):
            # Asset disposal loss: proceeds < NBV.
            disp_nbv_c = rng.randint(10_000, max(10_000, open_ppe_c // 3))
            sale_proc_c = rng.randint(0, disp_nbv_c - 500)
        else:
            disp_nbv_c = 0
            sale_proc_c = 0

        if zero_debt_mode:
            debt_proc_c = 0
            debt_repay_c = 0
        else:
            debt_proc_c = rng.randint(25_000, 3_500_000) if (trial == 3 or trial % 2 == 1) else 0
            max_repay = open_debt_c + debt_proc_c
            debt_repay_c = (
                rng.randint(10_000, min(max_repay, 2_500_000))
                if (trial == 3 or (max_repay >= 10_000 and trial % 3 != 0))
                else 0
            )

        eq_contrib_c = rng.randint(20_000, 5_000_000) if (trial == 3 or trial % 2 == 0) else 0
        if trial == 0:
            owner_draws_c = 0
        elif trial == 3 or trial % 2 == 1:
            owner_draws_c = rng.randint(10_000, 2_000_000)
        else:
            owner_draws_c = 0

        use_cents_opening = trial == 4
        if use_cents_opening:
            opening_bs_input: dict[str, Any] = {
                "cash_cents": open_cash_c,
                "accounts_receivable_cents": open_ar_c,
                "inventory_cents": open_inv_c,
                "prepaid_expenses_cents": open_prep_c,
                "net_ppe_cents": open_ppe_c,
                "accounts_payable_cents": open_ap_c,
                "accrued_liabilities_cents": open_acc_c,
                "tax_payable_cents": open_tax_p_c,
                "long_term_debt_cents": open_debt_c,
                "contributed_capital_cents": open_cc_c,
                "retained_earnings_cents": open_re_c,
            }
        else:
            opening_bs_input = {
                "cash_usd": _cents_to_usd(open_cash_c),
                "accounts_receivable_usd": _cents_to_usd(open_ar_c),
                "inventory_usd": _cents_to_usd(open_inv_c),
                "prepaid_expenses_usd": _cents_to_usd(open_prep_c),
                "net_ppe_usd": _cents_to_usd(open_ppe_c),
                "accounts_payable_usd": _cents_to_usd(open_ap_c),
                "accrued_liabilities_usd": _cents_to_usd(open_acc_c),
                "tax_payable_usd": _cents_to_usd(open_tax_p_c),
                "long_term_debt_usd": _cents_to_usd(open_debt_c),
                "contributed_capital_usd": _cents_to_usd(open_cc_c),
                "retained_earnings_usd": _cents_to_usd(open_re_c),
            }

        period_data: dict[str, Any] = {
            "shop": f"GAAP Shop #{trial}",
            "period_label": f"2026-Q{(trial % 4) + 1}",
            "as_of_date": f"2026-{(trial % 12) + 1:02d}-{(trial % 28) + 1:02d}",
            "opening_balance_sheet": opening_bs_input,
            "income_activity": {
                "gross_revenue_usd": _cents_to_usd(gross_rev_c),
                "returns_and_discounts_usd": _cents_to_usd(ret_disc_c),
                "cogs_usd": _cents_to_usd(cogs_c),
                "fulfillment_shipping_usd": _cents_to_usd(ship_c),
                "marketing_ads_usd": _cents_to_usd(mkt_c),
                "payroll_and_ops_usd": _cents_to_usd(pay_c),
                "software_and_rent_usd": _cents_to_usd(soft_rent_c),
                "depreciation_usd": _cents_to_usd(dep_c),
                "interest_expense_usd": _cents_to_usd(interest_c),
                "income_tax_rate_pct": tax_rate_pct,
            },
            "working_capital_ending": (
                {}
                if trial == 4
                else {
                    "accounts_receivable_usd": _cents_to_usd(end_ar_c),
                    "inventory_usd": _cents_to_usd(end_inv_c),
                    "prepaid_expenses_usd": _cents_to_usd(end_prep_c),
                    "accounts_payable_usd": _cents_to_usd(end_ap_c),
                    "accrued_liabilities_usd": _cents_to_usd(end_acc_c),
                    "tax_payable_usd": _cents_to_usd(end_tax_p_c),
                }
            ),
            "capital_and_financing": {
                "capex_usd": _cents_to_usd(capex_c),
                "asset_sale_proceeds_usd": _cents_to_usd(sale_proc_c),
                "asset_disposal_nbv_usd": _cents_to_usd(disp_nbv_c),
                "debt_proceeds_usd": _cents_to_usd(debt_proc_c),
                "debt_repayments_usd": _cents_to_usd(debt_repay_c),
                "equity_contributions_usd": _cents_to_usd(eq_contrib_c),
                "owner_draws_usd": _cents_to_usd(owner_draws_c),
            },
        }

        period_snap = copy.deepcopy(period_data)
        report = build_financial_statements(period_data)

        # 1) Exact copy.deepcopy non-mutation of input period_data.
        assert period_data == period_snap
        assert report["schema_version"] == STATEMENTS_SCHEMA_VERSION

        # 2) 4-Way Exact-Cent GAAP Tie-Out Proof.
        assert report["balance_sheet_balanced"] is True
        assert report["retained_earnings_reconciled"] is True
        assert report["cash_flow_reconciled"] is True
        assert report["three_statement_tied_out"] is True

        tie_out = report["tie_out"]
        assert tie_out["opening_balance_sheet_balanced"] is True
        assert int(tie_out["opening_balance_sheet_imbalance_cents"]) == 0
        assert int(tie_out["balance_sheet_imbalance_cents"]) == 0
        assert int(tie_out["retained_earnings_imbalance_cents"]) == 0
        assert int(tie_out["cash_flow_imbalance_cents"]) == 0
        assert int(tie_out["delta_equation_imbalance_cents"]) == 0
        assert int(tie_out["ppe_rollforward_imbalance_cents"]) == 0
        assert int(tie_out["debt_rollforward_imbalance_cents"]) == 0
        assert tie_out["three_statement_tied_out"] is True
        assert len(tie_out["checks"]) == 4
        assert all(c["passed"] is True and int(c["imbalance_cents"]) == 0 for c in tie_out["checks"])

        inc = report["income_statement"]
        bs = report["balance_sheet"]
        open_bs = bs["opening"]
        cf = report["cash_flow_statement"]
        ratios = report["ratios"]

        # Independent Income Statement waterfall verification.
        assert int(inc["net_revenue_cents"]) == (
            int(inc["gross_revenue_cents"]) - int(inc["returns_and_discounts_cents"])
        )
        assert int(inc["gross_profit_cents"]) == int(inc["net_revenue_cents"]) - int(inc["cogs_cents"])
        assert int(inc["total_opex_cents"]) == (
            int(inc["fulfillment_shipping_cents"])
            + int(inc["marketing_ads_cents"])
            + int(inc["payroll_and_ops_cents"])
            + int(inc["software_and_rent_cents"])
            + int(inc["depreciation_cents"])
        )
        assert int(inc["operating_income_cents"]) == (
            int(inc["gross_profit_cents"]) - int(inc["total_opex_cents"])
        )
        assert int(inc["ebit_cents"]) == int(inc["operating_income_cents"])
        assert int(inc["ebitda_cents"]) == (
            int(inc["operating_income_cents"]) + int(inc["depreciation_cents"])
        )
        assert int(inc["gain_loss_on_asset_sale_cents"]) == sale_proc_c - disp_nbv_c
        assert int(inc["pre_tax_income_cents"]) == (
            int(inc["operating_income_cents"])
            - int(inc["interest_expense_cents"])
            + int(inc["gain_loss_on_asset_sale_cents"])
        )
        if int(inc["pre_tax_income_cents"]) <= 0:
            assert int(inc["income_tax_expense_cents"]) == 0
            assert float(inc["effective_tax_rate_pct"]) == 0.0
        assert int(inc["net_income_cents"]) == (
            int(inc["pre_tax_income_cents"]) - int(inc["income_tax_expense_cents"])
        )

        # Independent Balance Sheet, Retained Earnings, PP&E & 3-Statement Delta verification.
        assert int(bs["total_current_assets_cents"]) == (
            int(bs["cash_cents"])
            + int(bs["accounts_receivable_cents"])
            + int(bs["inventory_cents"])
            + int(bs["prepaid_expenses_cents"])
        )
        assert int(bs["total_assets_cents"]) == (
            int(bs["total_current_assets_cents"]) + int(bs["net_ppe_cents"])
        )
        assert int(bs["total_current_liabilities_cents"]) == (
            int(bs["accounts_payable_cents"])
            + int(bs["accrued_liabilities_cents"])
            + int(bs["tax_payable_cents"])
        )
        assert int(bs["total_liabilities_cents"]) == (
            int(bs["total_current_liabilities_cents"]) + int(bs["long_term_debt_cents"])
        )
        assert int(bs["total_equity_cents"]) == (
            int(bs["contributed_capital_cents"]) + int(bs["retained_earnings_cents"])
        )
        assert (
            int(bs["total_assets_cents"])
            == int(bs["total_liabilities_cents"]) + int(bs["total_equity_cents"])
            == int(bs["total_liabilities_and_equity_cents"])
        )
        assert int(bs["retained_earnings_cents"]) == (
            int(open_bs["retained_earnings_cents"])
            + int(inc["net_income_cents"])
            - int(cf["owner_draws_cents"])
        )
        assert int(bs["net_ppe_cents"]) == (
            int(open_bs["net_ppe_cents"]) + capex_c - dep_c - disp_nbv_c
        )
        assert int(bs["total_assets_cents"]) - int(open_bs["total_assets_cents"]) == (
            (int(bs["total_liabilities_cents"]) - int(open_bs["total_liabilities_cents"]))
            + (int(bs["total_equity_cents"]) - int(open_bs["total_equity_cents"]))
        )

        # 3) Exact Cash Bridge (Beginning + OCF + ICF + FCF == Ending Cash == BS Cash).
        assert int(cf["beginning_cash_cents"]) == int(open_bs["cash_cents"]) == open_cash_c
        assert int(cf["net_change_in_cash_cents"]) == (
            int(cf["operating_cash_flow_cents"])
            + int(cf["investing_cash_flow_cents"])
            + int(cf["financing_cash_flow_cents"])
        )
        assert (
            int(cf["beginning_cash_cents"])
            + int(cf["operating_cash_flow_cents"])
            + int(cf["investing_cash_flow_cents"])
            + int(cf["financing_cash_flow_cents"])
            == int(cf["ending_cash_cents"])
            == int(bs["cash_cents"])
        )
        assert int(cf["free_cash_flow_cents"]) == (
            int(cf["operating_cash_flow_cents"]) - int(cf["capex_cents"])
        )
        assert int(cf["cash_taxes_paid_cents"]) == (
            int(inc["income_tax_expense_cents"]) - int(cf["delta_tax_payable_cents"])
        )

        # 4) Exact Safe Ratios: every non-None ratio is finite (never NaN/Inf) & zero-denom safe.
        for ratio_val in ratios.values():
            if ratio_val is not None:
                assert isinstance(ratio_val, (int, float))
                assert not isinstance(ratio_val, bool)
                assert math.isfinite(float(ratio_val))

        if int(bs["total_current_liabilities_cents"]) == 0:
            assert ratios["current_ratio"] is None
            assert ratios["quick_ratio"] is None
        if int(bs["total_equity_cents"]) <= 0:
            assert ratios["debt_to_equity"] is None
            assert ratios["long_term_debt_to_equity"] is None
            assert ratios["return_on_equity_pct"] is None
        if int(inc["interest_expense_cents"]) == 0:
            assert ratios["interest_coverage_ratio"] is None
        if int(inc["net_income_cents"]) <= 0:
            assert ratios["cash_conversion_pct"] is None
        if int(inc["net_revenue_cents"]) == 0:
            assert ratios["gross_margin_pct"] == 0.0
            assert ratios["operating_margin_pct"] == 0.0
            assert ratios["ebitda_margin_pct"] == 0.0
            assert ratios["net_margin_pct"] == 0.0

        # 5) Every 10th trial (13 samples): +$0.01 opening cash perturbation raises ValueError.
        if trial % 10 == 0:
            perturbed = copy.deepcopy(period_data)
            if "cash_usd" in perturbed["opening_balance_sheet"]:
                perturbed["opening_balance_sheet"]["cash_usd"] = _cents_to_usd(open_cash_c + 1)
            else:
                perturbed["opening_balance_sheet"]["cash_cents"] = open_cash_c + 1
            perturbed_snap = copy.deepcopy(perturbed)

            raised_unbalanced = False
            try:
                build_financial_statements(perturbed)
            except ValueError as exc:
                raised_unbalanced = True
                assert "unbalanced" in str(exc).lower()
                assert "+1 cents" in str(exc)
            assert raised_unbalanced is True
            assert perturbed == perturbed_snap
            unbalanced_rejections += 1

        # Telemetry tracking across regimes.
        if open_re_c < 0:
            accumulated_deficit_trials += 1
        if open_debt_c == 0 and debt_proc_c == 0:
            zero_debt_trials += 1
        if int(bs["total_current_liabilities_cents"]) == 0:
            zero_curr_liab_trials += 1
        if int(bs["total_equity_cents"]) <= 0:
            nonpositive_equity_trials += 1
        if int(inc["gain_loss_on_asset_sale_cents"]) > 0:
            disposal_gain_trials += 1
        elif int(inc["gain_loss_on_asset_sale_cents"]) < 0:
            disposal_loss_trials += 1
        if int(inc["net_income_cents"]) > 0:
            profitable_trials += 1
        elif int(inc["net_income_cents"]) < 0:
            net_loss_trials += 1
        if int(inc["net_revenue_cents"]) == 0:
            zero_revenue_trials += 1
        if tax_rate_pct == 0.0:
            zero_tax_rate_trials += 1
        elif tax_rate_pct == 45.0:
            high_tax_rate_trials += 1
        if capex_c > 0:
            capex_trials += 1
        if debt_proc_c > 0:
            debt_proceeds_trials += 1
        if debt_repay_c > 0:
            debt_repayments_trials += 1
        if eq_contrib_c > 0:
            equity_contrib_trials += 1
        if owner_draws_c > 0:
            owner_draws_trials += 1

    assert unbalanced_rejections == 13
    assert accumulated_deficit_trials >= 25
    assert zero_debt_trials >= 20
    assert zero_curr_liab_trials >= 15
    assert nonpositive_equity_trials >= 5
    assert disposal_gain_trials >= 30
    assert disposal_loss_trials >= 30
    assert profitable_trials >= 50
    assert net_loss_trials >= 30
    assert zero_revenue_trials >= 1
    assert zero_tax_rate_trials >= 10
    assert high_tax_rate_trials >= 10
    assert capex_trials >= 80
    assert debt_proceeds_trials >= 40
    assert debt_repayments_trials >= 40
    assert equity_contrib_trials >= 50
    assert owner_draws_trials >= 50


# ---------------------------------------------------------------------------
# 10. Multi-Warehouse Rebalancer: Unit Conservation & ROI Gate (130 trials)
# ---------------------------------------------------------------------------


def test_warehouse_rebalancer_unit_conservation_and_roi_gate_130_trials() -> None:
    rng = random.Random(20260911)

    seen_service_levels: set[float] = set()
    seen_cell_statuses: set[str] = set()
    seen_plan_statuses: set[str] = set()
    dict_mode_trials = 0
    flat_list_mode_trials = 0
    rebalance_trials = 0
    total_transfers_verified = 0
    rejected_unprofitable_trials = 0
    monotonicity_samples = 0
    strict_ss_increases = 0

    for trial in range(130):
        service_level = _SERVICE_LEVELS[trial % len(_SERVICE_LEVELS)]
        seen_service_levels.add(service_level)

        if trial == 0:
            # Edge: balanced 2-node x 1-SKU network (0 transfers).
            n_nodes = 2
            n_skus = 1
            target_cover_days = 25
            min_donor_cover_days = 40
            default_lane_cost_c = 250
        elif trial == 1:
            # Edge: max-size 6-node x 6-SKU network.
            n_nodes = 6
            n_skus = 6
            target_cover_days = 30
            min_donor_cover_days = 35
            default_lane_cost_c = 225
        elif trial == 2:
            # Edge: uncovered stockout where transfer lanes exceed unit margin (ROI gate rejects all).
            n_nodes = 3
            n_skus = 2
            target_cover_days = 30
            min_donor_cover_days = 35
            default_lane_cost_c = 2_500
        else:
            n_nodes = rng.randint(2, 6)
            n_skus = rng.randint(1, 6)
            target_cover_days = rng.randint(14, 35)
            min_donor_cover_days = target_cover_days + rng.randint(0, 25)
            default_lane_cost_c = rng.choice([0, 85, 175, 250, 450, 950, 1_800])

        chosen_nodes = list(_WAREHOUSE_NODES[:n_nodes])
        chosen_skus = list(_WAREHOUSE_SKUS[:n_skus])

        nodes: list[dict[str, Any]] = []
        expected_before_by_sku: dict[str, int] = {}

        for s_idx, (sku_code, sku_name) in enumerate(chosen_skus):
            # Mix high-margin, thin-margin, and occasional zero-margin SKUs to stress the ROI gate.
            if trial == 2 or (trial >= 5 and (trial + s_idx) % 9 == 0):
                unit_cost_c = rng.randint(800, 2_500)
                unit_price_c = unit_cost_c + rng.choice([0, 50, 120, 200])
            else:
                unit_cost_c = rng.randint(400, 3_000)
                unit_price_c = unit_cost_c + rng.randint(600, 6_500)

            for n_idx, (node_id, region) in enumerate(chosen_nodes):
                if trial == 0:
                    # Strictly HEALTHY: demand=5, lt=5, std=1 -> rop=29, donor_floor=200; on_hand=100.
                    daily_demand = 5.0
                    daily_std_dev = 1.0
                    lead_time_days = 5
                    on_hand = 100
                elif trial == 2:
                    # Explicit deficit + donor on same SKU so the ROI gate rejects expensive lanes.
                    daily_demand = 10.0
                    daily_std_dev = 2.0
                    lead_time_days = 7
                    if n_idx == 0:
                        on_hand = 15  # CRITICAL_STOCKOUT
                    elif n_idx == 1:
                        on_hand = int(daily_demand * min_donor_cover_days) + 200  # EXCESS_DONOR
                    else:
                        on_hand = 200  # HEALTHY
                else:
                    # Guarantee a mix of CRITICAL_STOCKOUT, EXCESS_DONOR, REORDER_NEEDED, HEALTHY,
                    # and zero-demand cells across nodes so rebalancing & ROI gates run heavily.
                    if trial % 5 == 0 and s_idx == 0 and n_idx == 0:
                        # Guarantee strictly positive std_dev & lead_time for monotonicity samples.
                        daily_demand = round(rng.uniform(4.0, 16.0), 2)
                        daily_std_dev = round(rng.uniform(2.0, 6.0), 2)
                        lead_time_days = rng.randint(5, 14)
                        on_hand = rng.randint(0, max(1, int(daily_demand * (lead_time_days - 1))))
                    else:
                        # Role 0=CRITICAL_STOCKOUT, 1=EXCESS_DONOR, 2=REORDER_NEEDED, 3=HEALTHY.
                        # Keeping n_idx=0,1 as deficit+donor ensures even 2-node trials rebalance.
                        role_mode = n_idx % 4 if s_idx == 0 else (n_idx + s_idx + trial) % 4
                        lead_time_days = 0 if (trial % 23 == 0 and n_idx == 0) else rng.randint(2, 16)
                        if role_mode == 3 and trial % 4 == 0:
                            # Zero-demand donor or zero-stock healthy cell.
                            daily_demand = 0.0
                            daily_std_dev = 0.0
                            on_hand = 0 if (trial + n_idx) % 2 == 0 else rng.randint(25, 300)
                        else:
                            daily_demand = round(rng.uniform(1.5, 22.0), 2)
                            daily_std_dev = round(
                                rng.uniform(0.4, max(0.8, daily_demand * 0.45)), 2
                            )
                            if role_mode == 0:
                                # CRITICAL_STOCKOUT (< lead_time_days of cover).
                                on_hand = rng.randint(
                                    0, max(0, int(daily_demand * max(1, lead_time_days - 1)))
                                )
                            elif role_mode == 1:
                                # EXCESS_DONOR (well above donor floor).
                                floor_est = int(math.ceil(daily_demand * min_donor_cover_days))
                                on_hand = floor_est + rng.randint(40, 450)
                            elif role_mode == 2:
                                # REORDER_NEEDED / low-cover band.
                                lo = max(1, int(daily_demand * lead_time_days))
                                hi = lo + max(10, int(daily_demand * 6))
                                on_hand = rng.randint(lo, hi)
                            else:
                                # HEALTHY / moderate stock.
                                mid = int(daily_demand * max(lead_time_days + 4, target_cover_days))
                                on_hand = max(0, rng.randint(mid // 2, mid + 80))

                cell_row: dict[str, Any] = {
                    "node_id": node_id,
                    "region": region,
                    "sku": sku_code,
                    "sku_name": sku_name,
                    "on_hand": on_hand,
                    "daily_demand": daily_demand,
                    "daily_std_dev": daily_std_dev,
                    "lead_time_days": lead_time_days,
                    "citation": f"[inv_{trial}:{len(nodes) + 1}]",
                }
                if trial % 17 == 0:
                    cell_row["unit_price_cents"] = unit_price_c
                    cell_row["unit_cost_cents"] = unit_cost_c
                else:
                    cell_row["unit_price_usd"] = _cents_to_usd(unit_price_c)
                    cell_row["unit_cost_usd"] = _cents_to_usd(unit_cost_c)

                nodes.append(cell_row)
                expected_before_by_sku[sku_code] = expected_before_by_sku.get(sku_code, 0) + on_hand

        # Alternate dict-with-lanes (even trials) and flat-list (odd trials) input modes (65/65).
        use_dict_mode = trial % 2 == 0
        payload: dict[str, Any] | list[dict[str, Any]]
        if use_dict_mode:
            dict_mode_trials += 1
            lanes: list[dict[str, Any]] = []
            for src_id, _ in chosen_nodes:
                for dst_id, _ in chosen_nodes:
                    if src_id == dst_id:
                        continue
                    # Omit ~20% of directed lanes so default_lane_cost_usd fallback is exercised.
                    if trial >= 5 and rng.random() < 0.20:
                        continue
                    if trial == 2:
                        lane_cost_c = rng.randint(2_600, 4_500)
                    else:
                        lane_cost_c = rng.choice([0, 65, 110, 185, 290, 650, 1_500, 3_500])
                    lane_row: dict[str, Any] = {
                        "from_node": src_id,
                        "to_node": dst_id,
                        "transit_days": rng.randint(1, 6),
                    }
                    if trial % 18 == 0:
                        lane_row["unit_transfer_cost_cents"] = lane_cost_c
                    else:
                        lane_row["unit_transfer_cost_usd"] = _cents_to_usd(lane_cost_c)
                    lanes.append(lane_row)
            payload = {
                "shop": f"Rebal Shop #{trial}",
                "nodes": nodes,
                "lanes": lanes,
            }
        else:
            flat_list_mode_trials += 1
            payload = nodes

        payload_snap = copy.deepcopy(payload)
        report = plan_warehouse_rebalance(
            payload,
            service_level=service_level,
            target_cover_days=target_cover_days,
            min_donor_cover_days=min_donor_cover_days,
            default_lane_cost_usd=_cents_to_usd(default_lane_cost_c),
            shop=f"Rebal Shop #{trial}",
        )

        # 1) Exact copy.deepcopy non-mutation of inputs.
        assert payload == payload_snap
        assert report["schema_version"] == REBALANCE_SCHEMA_VERSION
        assert report["status"] in PLAN_STATUSES
        assert float(report["service_level"]) == service_level
        assert Decimal(str(report["z_score"])) == SERVICE_LEVEL_Z[service_level]
        seen_plan_statuses.add(str(report["status"]))
        if trial == 0:
            assert report["status"] == "BALANCED"
            assert int(report["transfer_count"]) == 0
        elif trial == 2:
            assert report["status"] == "STOCKOUT_UNCOVERED"
            assert int(report["transfer_count"]) == 0
            assert int(report["rejected_unprofitable_lanes_count"]) > 0

        cells = report["cells"]
        transfers = report["transfer_orders"]
        assert int(report["cell_count"]) == len(cells) == len(nodes)
        assert int(report["node_count"]) == n_nodes
        assert int(report["sku_count"]) == n_skus
        assert int(report["transfer_count"]) == len(transfers)
        if transfers:
            rebalance_trials += 1
        if int(report["rejected_unprofitable_lanes_count"]) > 0:
            rejected_unprofitable_trials += 1

        # 2) Exact Per-SKU Unit Conservation (engine flag + independent per-SKU sum proof).
        assert report["unit_conservation_verified"] is True
        sku_before: dict[str, int] = {}
        sku_after: dict[str, int] = {}
        sku_in: dict[str, int] = {}
        sku_out: dict[str, int] = {}

        for cell in cells:
            assert cell["status"] in CELL_STATUSES
            assert cell["after_status"] in CELL_STATUSES
            seen_cell_statuses.add(str(cell["status"]))

            sku_code = str(cell["sku"])
            before_u = int(cell["on_hand"])
            after_u = int(cell["after_on_hand"])
            u_in = int(cell["units_in"])
            u_out = int(cell["units_out"])

            assert u_in >= 0 and u_out >= 0
            assert not (u_in > 0 and u_out > 0)
            assert after_u == before_u + u_in - u_out >= 0
            if u_out > 0:
                assert after_u >= int(cell["donor_floor"])

            sku_before[sku_code] = sku_before.get(sku_code, 0) + before_u
            sku_after[sku_code] = sku_after.get(sku_code, 0) + after_u
            sku_in[sku_code] = sku_in.get(sku_code, 0) + u_in
            sku_out[sku_code] = sku_out.get(sku_code, 0) + u_out

        xfer_qty_by_sku: dict[str, int] = {}
        for t in transfers:
            t_sku = str(t["sku"])
            xfer_qty_by_sku[t_sku] = xfer_qty_by_sku.get(t_sku, 0) + int(t["qty"])

        assert set(sku_before.keys()) == set(expected_before_by_sku.keys())
        for sku_code, exp_units in expected_before_by_sku.items():
            assert sku_before[sku_code] == exp_units
            assert sku_before[sku_code] == sku_after[sku_code]
            assert sku_in[sku_code] == sku_out[sku_code] == xfer_qty_by_sku.get(sku_code, 0)

        assert len(report["sku_conservation"]) == n_skus
        for sc_row in report["sku_conservation"]:
            assert sc_row["conserved"] is True
            assert int(sc_row["delta_units"]) == 0
            assert (
                int(sc_row["before_total_units"])
                == int(sc_row["after_total_units"])
                == expected_before_by_sku[str(sc_row["sku"])]
            )

        node_sums = report["node_summaries"]
        assert len(node_sums) == n_nodes
        assert sum(int(ns["before_units"]) for ns in node_sums) == sum(
            int(ns["after_units"]) for ns in node_sums
        )
        assert sum(int(ns["net_unit_change"]) for ns in node_sums) == 0
        assert (
            sum(int(ns["units_in"]) for ns in node_sums)
            == sum(int(ns["units_out"]) for ns in node_sums)
            == int(report["total_units_transferred"])
        )

        # 3) Exact Financial Conservation & Strict Positive-ROI Transfer Gate.
        assert report["financial_conservation_verified"] is True
        assert int(report["total_net_roi_cents"]) == (
            int(report["total_avoided_profit_cents"]) - int(report["total_transfer_cost_cents"])
        )
        assert sum(int(t["qty"]) for t in transfers) == int(report["total_units_transferred"])
        assert sum(int(t["transfer_cost_cents"]) for t in transfers) == int(
            report["total_transfer_cost_cents"]
        )
        assert sum(int(t["avoided_stockout_profit_cents"]) for t in transfers) == int(
            report["total_avoided_profit_cents"]
        )
        assert sum(int(t["net_roi_cents"]) for t in transfers) == int(report["total_net_roi_cents"])

        if report["blended_roi_multiple"] is not None:
            assert math.isfinite(float(report["blended_roi_multiple"]))
            assert float(report["blended_roi_multiple"]) >= 1.0

        for t in transfers:
            total_transfers_verified += 1
            qty = int(t["qty"])
            unit_cost_xfer = int(t["unit_transfer_cost_cents"])
            unit_margin = int(t["unit_margin_cents"])
            xfer_cost_c = int(t["transfer_cost_cents"])
            avoided_c = int(t["avoided_stockout_profit_cents"])
            net_roi_c = int(t["net_roi_cents"])

            assert qty > 0
            assert t["from_node"] != t["to_node"]
            assert unit_margin > unit_cost_xfer
            assert xfer_cost_c == qty * unit_cost_xfer
            assert avoided_c == qty * unit_margin
            assert avoided_c > xfer_cost_c
            assert net_roi_c == avoided_c - xfer_cost_c > 0
            if t["roi_multiple"] is not None:
                assert math.isfinite(float(t["roi_multiple"]))
                assert float(t["roi_multiple"]) >= 1.0

        # 4) Service-Level Monotonicity (sampled every 5th trial, 26 samples):
        #    raising service_level across 0.90 -> 0.95 -> 0.98 -> 0.99 monotonically
        #    increases or preserves safety_stock and reorder_point for EVERY cell.
        if trial % 5 == 0:
            monotonicity_samples += 1
            sl_reports: list[dict[str, Any]] = []
            for sl_val in _SERVICE_LEVELS:
                sl_rep = plan_warehouse_rebalance(
                    payload,
                    service_level=sl_val,
                    target_cover_days=target_cover_days,
                    min_donor_cover_days=min_donor_cover_days,
                    default_lane_cost_usd=_cents_to_usd(default_lane_cost_c),
                    shop=f"Rebal Shop #{trial}",
                )
                assert sl_rep["unit_conservation_verified"] is True
                assert sl_rep["financial_conservation_verified"] is True
                sl_reports.append(sl_rep)
            assert payload == payload_snap

            cell_maps = [
                {(str(c["node_id"]), str(c["sku"])): c for c in rep["cells"]}
                for rep in sl_reports
            ]
            for lo_map, hi_map in zip(cell_maps, cell_maps[1:], strict=False):
                assert set(lo_map.keys()) == set(hi_map.keys())
                for cell_key, lo_cell in lo_map.items():
                    hi_cell = hi_map[cell_key]
                    ss_lo = int(lo_cell["safety_stock"])
                    ss_hi = int(hi_cell["safety_stock"])
                    rop_lo = int(lo_cell["reorder_point"])
                    rop_hi = int(hi_cell["reorder_point"])
                    assert ss_hi >= ss_lo
                    assert rop_hi >= rop_lo
                    assert (rop_hi - rop_lo) == (ss_hi - ss_lo)

            # Direct 0.90 -> 0.99 strict-increase telemetry check.
            if any(
                int(cell_maps[-1][k]["safety_stock"]) > int(cell_maps[0][k]["safety_stock"])
                for k in cell_maps[0]
            ):
                strict_ss_increases += 1

    assert seen_service_levels == set(SERVICE_LEVEL_Z.keys())
    assert seen_cell_statuses == set(CELL_STATUSES)
    assert {"REBALANCE_RECOMMENDED", "BALANCED", "STOCKOUT_UNCOVERED"} <= seen_plan_statuses
    assert dict_mode_trials == 65
    assert flat_list_mode_trials == 65
    assert rebalance_trials >= 70
    assert total_transfers_verified >= 150
    assert rejected_unprofitable_trials >= 20
    assert monotonicity_samples == 26
    assert strict_ss_increases >= 25


# ---------------------------------------------------------------------------
# 11. B2B AR Aging: Bucket/CECL Conservation & Credit Holds (140 trials)
# ---------------------------------------------------------------------------


def test_ar_aging_bucket_cecl_conservation_and_credit_holds_140_trials() -> None:
    rng = random.Random(20260912)

    seen_buckets_populated: set[str] = set()
    seen_account_statuses: set[str] = set()
    seen_report_statuses: set[str] = set()
    seen_collection_stages: set[str] = set()
    dict_mode_trials = 0
    flat_list_mode_trials = 0
    zero_sales_trials = 0
    all_paid_trials = 0
    partial_payment_invoices = 0
    paid_invoices_total = 0
    manual_hold_accounts = 0
    unlimited_credit_accounts = 0
    monotonicity_samples = 0
    strict_allowance_increases = 0
    strict_past_due_increases = 0

    for trial in range(140):
        as_of = date(2026, 1, 15) + timedelta(days=rng.randint(0, 320))
        use_dict_mode = trial % 2 == 0
        use_cents_keys = trial >= 5 and trial % 14 == 0

        if trial == 0:
            # Edge: zero-sales (dso_days is None) + all 5 buckets + monotonicity sample #1.
            n_accounts = 5
            n_invoices = 10
            period_days = 30
            period_sales_c = 0
        elif trial == 1:
            # Edge: all invoices fully paid (0 open AR, 0 CECL allowance, HEALTHY).
            n_accounts = 3
            n_invoices = 6
            period_days = 30
            period_sales_c = 1_500_000
        elif trial == 2:
            # Edge: cleanly HEALTHY open AR (all CURRENT, <50% utilization, no holds).
            n_accounts = 4
            n_invoices = 8
            period_days = 30
            period_sales_c = 3_200_000
        elif trial == 3:
            # Edge: tiny/odd-cent CECL rounding stress (1c..1007c) + zero-sales in flat-list mode.
            n_accounts = 5
            n_invoices = 12
            period_days = 30
            period_sales_c = 0
        elif trial == 4:
            # Edge: cleanly COLLECTIONS_WATCH (past due 1..45d, zero blocked accounts).
            n_accounts = 3
            n_invoices = 6
            period_days = 45
            period_sales_c = 2_400_000
        else:
            n_accounts = 1 if trial == 6 else rng.randint(1, 10)
            n_invoices = 1 if trial == 6 else rng.randint(1, 25)
            period_days = rng.choice([15, 30, 45, 60, 90])
            period_sales_c = 0 if trial % 9 == 0 else rng.randint(250_000, 18_000_000)

        if period_sales_c == 0:
            zero_sales_trials += 1

        chosen_accounts = _AR_ACCOUNTS[:n_accounts]
        acct_specs: list[dict[str, Any]] = []
        for a_idx, (acct_id, acct_name) in enumerate(chosen_accounts):
            terms = _AR_TERMS[(trial + a_idx) % len(_AR_TERMS)]
            if trial in {1, 2, 4}:
                limit_c = 5_000_000
                manual_hold = False
            elif trial == 0:
                limit_c = [2_000_000, 400_000, 1_500_000, 0, 1_000_000][a_idx]
                manual_hold = a_idx == 4
            else:
                limit_roll = rng.random()
                if limit_roll < 0.15:
                    limit_c = 0
                elif limit_roll < 0.55:
                    limit_c = rng.randint(100_000, 650_000)
                else:
                    limit_c = rng.randint(700_000, 3_500_000)
                manual_hold = rng.random() < 0.08

            if manual_hold:
                manual_hold_accounts += 1
            if limit_c == 0:
                unlimited_credit_accounts += 1

            acct_specs.append(
                {
                    "account_id": acct_id,
                    "account_name": acct_name,
                    "terms": terms,
                    "credit_limit_cents": limit_c,
                    "credit_hold": manual_hold,
                }
            )

        tiny_amounts = (1, 2, 7, 13, 99, 100, 101, 251, 333, 501, 999, 1007)
        invoices: list[dict[str, Any]] = []
        expected_open_ar_c = 0
        expected_open_count = 0
        expected_paid_count = 0

        for inv_idx in range(n_invoices):
            acct_spec = (
                acct_specs[inv_idx % n_accounts]
                if inv_idx < n_accounts
                else acct_specs[rng.randrange(n_accounts)]
            )
            terms = str(acct_spec["terms"])
            net_days = int(terms.replace("NET", ""))

            if trial == 0:
                dpd = (-12, -5, 10, 25, 38, 52, 68, 84, 102, 135)[inv_idx]
                amount_c = rng.randint(120_000, 450_000)
                paid_c = 0 if inv_idx != 3 else 45_000
            elif trial == 1:
                dpd = (-10, 5, 22, 45, 78, 110)[inv_idx]
                amount_c = rng.randint(50_000, 300_000)
                paid_c = amount_c + (250 if inv_idx == 0 else 0)
            elif trial == 2:
                dpd = rng.randint(-30, 0)
                amount_c = rng.randint(40_000, 220_000)
                paid_c = rng.randint(0, 20_000) if inv_idx % 2 == 0 else 0
            elif trial == 3:
                bucket_mode = inv_idx % 5
                if bucket_mode == 0:
                    dpd = rng.randint(-25, 0)
                elif bucket_mode == 1:
                    dpd = rng.randint(1, 30)
                elif bucket_mode == 2:
                    dpd = rng.randint(31, 60)
                elif bucket_mode == 3:
                    dpd = rng.randint(61, 90)
                else:
                    dpd = rng.randint(91, 150)
                amount_c = tiny_amounts[inv_idx]
                if inv_idx in {10, 11}:
                    paid_c = amount_c
                elif inv_idx % 3 == 0 and amount_c > 3:
                    paid_c = amount_c // 2
                else:
                    paid_c = 0
            elif trial == 4:
                dpd = (-15, -2, 8, 19, 34, 44)[inv_idx]
                amount_c = rng.randint(50_000, 250_000)
                paid_c = 15_000 if inv_idx == 2 else 0
            else:
                if trial % 5 == 0 and inv_idx == 0:
                    # Guarantee at least one open CURRENT invoice within 35d of due date
                    # so advancing as_of_date by +35d strictly increases past-due & CECL.
                    dpd = rng.randint(-20, -1)
                    amount_c = rng.randint(25_000, 950_000)
                    paid_c = 0
                else:
                    bucket_mode = (trial + inv_idx) % 5
                    if bucket_mode == 0:
                        dpd = rng.randint(-40, 0)
                    elif bucket_mode == 1:
                        dpd = rng.randint(1, 30)
                    elif bucket_mode == 2:
                        dpd = rng.randint(31, 60)
                    elif bucket_mode == 3:
                        dpd = rng.randint(61, 90)
                    else:
                        dpd = rng.randint(91, 165)

                    amount_c = rng.randint(15_000, 1_200_000)
                    pay_roll = rng.random()
                    if pay_roll < 0.15:
                        paid_c = amount_c + (rng.randint(1, 500) if inv_idx % 7 == 0 else 0)
                    elif pay_roll < 0.45:
                        paid_c = rng.randint(100, amount_c - 1_000)
                    else:
                        paid_c = 0

            open_c = max(0, amount_c - paid_c)
            if open_c == 0:
                expected_paid_count += 1
                paid_invoices_total += 1
            else:
                expected_open_count += 1
                expected_open_ar_c += open_c
                if paid_c > 0:
                    partial_payment_invoices += 1

            due_dt = as_of - timedelta(days=dpd)
            issue_dt = due_dt - timedelta(days=net_days)
            omit_due_date = trial >= 5 and trial % 11 == 0 and inv_idx % 2 == 0

            inv_row: dict[str, Any] = {
                "invoice_id": f"INV-{trial:03d}-{inv_idx + 1:02d}",
                "account_id": acct_spec["account_id"],
                "account_name": acct_spec["account_name"],
                "issue_date": issue_dt.isoformat(),
                "terms": terms,
                "citation": f"[ar_{trial}:{inv_idx + 2}]",
            }
            if not omit_due_date:
                inv_row["due_date"] = due_dt.isoformat()
            if use_cents_keys:
                inv_row["amount_cents"] = amount_c
                inv_row["paid_cents"] = paid_c
            else:
                inv_row["amount_usd"] = _cents_to_usd(amount_c)
                inv_row["paid_usd"] = _cents_to_usd(paid_c)

            if not use_dict_mode:
                if use_cents_keys:
                    inv_row["credit_limit_cents"] = int(acct_spec["credit_limit_cents"])
                else:
                    inv_row["credit_limit_usd"] = _cents_to_usd(int(acct_spec["credit_limit_cents"]))
                inv_row["credit_hold"] = bool(acct_spec["credit_hold"])

            invoices.append(inv_row)

        payload: dict[str, Any] | list[dict[str, Any]]
        if use_dict_mode:
            dict_mode_trials += 1
            account_rows: list[dict[str, Any]] = []
            for spec in acct_specs:
                acct_row: dict[str, Any] = {
                    "account_id": spec["account_id"],
                    "account_name": spec["account_name"],
                    "terms": spec["terms"],
                    "credit_hold": bool(spec["credit_hold"]),
                }
                if use_cents_keys:
                    acct_row["credit_limit_cents"] = int(spec["credit_limit_cents"])
                else:
                    acct_row["credit_limit_usd"] = _cents_to_usd(int(spec["credit_limit_cents"]))
                account_rows.append(acct_row)

            payload = {
                "shop": f"Wholesale Shop #{trial}",
                "as_of_date": as_of.isoformat(),
                "period_days": period_days,
                "accounts": account_rows,
                "invoices": invoices,
            }
            if use_cents_keys:
                payload["period_credit_sales_cents"] = period_sales_c
            else:
                payload["period_credit_sales_usd"] = _cents_to_usd(period_sales_c)
        else:
            flat_list_mode_trials += 1
            payload = invoices

        payload_snap = copy.deepcopy(payload)

        if use_dict_mode and trial % 4 == 0:
            report = audit_ar_aging(payload)
        else:
            sales_arg: float | None = (
                None
                if (not use_dict_mode and period_sales_c == 0 and trial % 6 == 3)
                else _cents_to_usd(period_sales_c)
            )
            report = audit_ar_aging(
                payload,
                as_of_date=as_of.isoformat(),
                period_credit_sales_usd=sales_arg,
                period_days=period_days,
                shop=f"Wholesale Shop #{trial}",
            )

        # 1) Strict copy.deepcopy non-mutation of inputs.
        assert payload == payload_snap
        assert report["schema_version"] == AR_AGING_SCHEMA_VERSION
        assert report["status"] in REPORT_STATUSES
        assert report["as_of_date"] == as_of.isoformat()
        assert int(report["period_days"]) == period_days
        assert report["deterministic"] is True
        assert report["offline"] is True
        assert report["free"] is True
        seen_report_statuses.add(str(report["status"]))

        if trial == 1:
            all_paid_trials += 1
            assert int(report["total_open_ar_cents"]) == 0
            assert int(report["open_invoice_count"]) == 0
            assert int(report["paid_invoice_count"]) == n_invoices
            assert int(report["bad_debt_allowance_cents"]) == 0
            assert int(report["net_realizable_ar_cents"]) == 0
            assert report["status"] == "HEALTHY"
        elif trial == 2:
            assert report["status"] == "HEALTHY"
            assert int(report["past_due_cents"]) == 0
            assert int(report["blocked_account_count"]) == 0
        elif trial == 4:
            assert report["status"] == "COLLECTIONS_WATCH"
            assert int(report["blocked_account_count"]) == 0
            assert int(report["past_due_cents"]) > 0

        # 2) Exact Bucket & Account AR Conservation (0c drift).
        assert report["ar_conservation_verified"] is True
        buckets = report["buckets"]
        accounts = report["accounts"]
        open_invoices = report["invoices"]
        queue = report["collections_queue"]

        assert tuple(b["bucket"] for b in buckets) == AGING_BUCKETS
        if use_dict_mode:
            assert int(report["account_count"]) == len(accounts) == n_accounts
        else:
            assert 1 <= int(report["account_count"]) == len(accounts) <= n_accounts

        assert int(report["total_invoice_count"]) == n_invoices
        assert int(report["open_invoice_count"]) == len(open_invoices) == expected_open_count
        assert int(report["paid_invoice_count"]) == expected_paid_count
        assert int(report["open_invoice_count"]) + int(report["paid_invoice_count"]) == n_invoices
        assert int(report["past_due_invoice_count"]) == len(queue)

        total_open_ar_c = int(report["total_open_ar_cents"])
        current_ar_c = int(report["current_ar_cents"])
        past_due_c = int(report["past_due_cents"])

        assert total_open_ar_c == expected_open_ar_c
        assert sum(int(b["amount_cents"]) for b in buckets) == total_open_ar_c
        assert sum(int(a["open_ar_cents"]) for a in accounts) == total_open_ar_c
        assert sum(int(inv["open_cents"]) for inv in open_invoices) == total_open_ar_c
        assert sum(int(b["invoice_count"]) for b in buckets) == expected_open_count
        assert sum(int(a["open_invoice_count"]) for a in accounts) == expected_open_count
        assert sum(int(a["paid_invoice_count"]) for a in accounts) == expected_paid_count

        bucket_by_key = {str(b["bucket"]): b for b in buckets}
        assert current_ar_c == int(bucket_by_key["CURRENT"]["amount_cents"])
        assert current_ar_c + past_due_c == total_open_ar_c
        assert sum(int(a["current_ar_cents"]) for a in accounts) == current_ar_c
        assert sum(int(a["past_due_cents"]) for a in accounts) == past_due_c
        assert sum(int(q["open_cents"]) for q in queue) == past_due_c

        # 3) Exact ASC 326 CECL Allowance Conservation (0c drift).
        assert report["allowance_conservation_verified"] is True
        allowance_c = int(report["bad_debt_allowance_cents"])
        net_realizable_c = int(report["net_realizable_ar_cents"])

        assert sum(int(b["cecl_allowance_cents"]) for b in buckets) == allowance_c
        assert net_realizable_c == total_open_ar_c - allowance_c
        assert 0 <= allowance_c <= total_open_ar_c
        assert sum(int(b["net_realizable_cents"]) for b in buckets) == net_realizable_c

        for b in buckets:
            b_key = str(b["bucket"])
            b_amt = int(b["amount_cents"])
            b_allow = int(b["cecl_allowance_cents"])
            if b_amt > 0:
                seen_buckets_populated.add(b_key)
            assert Decimal(str(b["cecl_rate_pct"])) == CECL_RESERVE_RATES_PCT[b_key]
            assert 0 <= b_allow <= b_amt
            assert int(b["net_realizable_cents"]) == b_amt - b_allow

        # 4) Per-Account Credit Shield & Collections Queue Consistency.
        for acct in accounts:
            a_status = str(acct["status"])
            assert a_status in ACCOUNT_STATUSES
            seen_account_statuses.add(a_status)

            a_open = int(acct["open_ar_cents"])
            a_limit = int(acct["credit_limit_cents"])
            a_max_dpd = int(acct["max_days_past_due"])
            a_manual = bool(acct["manual_credit_hold"])
            a_over = int(acct["over_limit_cents"])

            assert int(acct["current_ar_cents"]) + int(acct["past_due_cents"]) == a_open
            assert sum(int(v) for v in acct["aging_buckets_cents"].values()) == a_open
            assert bool(acct["credit_shield_hold"]) == (
                a_status in {"CREDIT_HOLD", "OVER_LIMIT", "PAST_DUE_STOP"}
            )

            if a_limit > 0:
                assert int(acct["available_credit_cents"]) == a_limit - a_open
                assert a_over == max(0, a_open - a_limit)
                assert acct["credit_utilization_pct"] is not None
                assert math.isfinite(float(acct["credit_utilization_pct"]))
            else:
                assert acct["available_credit_cents"] is None
                assert acct["credit_utilization_pct"] is None
                assert a_over == 0

            if a_manual or a_max_dpd > 90 or (a_over > 0 and a_max_dpd > 60):
                assert a_status == "CREDIT_HOLD"
            elif a_over > 0:
                assert a_status == "OVER_LIMIT"
            elif a_max_dpd > 60:
                assert a_status == "PAST_DUE_STOP"
            elif a_max_dpd > 30 or (a_limit > 0 and a_open * 100 >= a_limit * 80):
                assert a_status == "WATCH"
            else:
                assert a_status == "HEALTHY"

        assert (
            int(report["credit_hold_count"])
            + int(report["over_limit_count"])
            + int(report["past_due_stop_count"])
            + int(report["watch_count"])
            + int(report["healthy_count"])
            == int(report["account_count"])
        )
        assert int(report["blocked_account_count"]) == len(report["credit_holds"]) == (
            int(report["credit_hold_count"])
            + int(report["over_limit_count"])
            + int(report["past_due_stop_count"])
        )

        prev_dpd: int | None = None
        for rank, item in enumerate(queue, start=1):
            dpd_val = int(item["days_past_due"])
            stage = str(item["stage"])
            assert int(item["priority"]) == rank
            assert dpd_val > 0
            assert int(item["open_cents"]) > 0
            assert stage in COLLECTION_STAGES
            seen_collection_stages.add(stage)
            if dpd_val > 90:
                assert stage == "FINAL_DEMAND_HOLD"
            elif dpd_val >= 31:
                assert stage == "FIRM_NOTICE"
            else:
                assert stage == "FRIENDLY_REMINDER"
            if prev_dpd is not None:
                assert dpd_val <= prev_dpd
            prev_dpd = dpd_val

        # 5) Zero-sales DSO safety & finite KPIs.
        if period_sales_c == 0:
            assert report["dso_days"] is None
        else:
            assert report["dso_days"] is not None
            assert math.isfinite(float(report["dso_days"]))
            assert float(report["dso_days"]) >= 0.0
        assert math.isfinite(float(report["past_due_pct"]))
        assert 0.0 <= float(report["past_due_pct"]) <= 100.0
        assert math.isfinite(float(report["effective_cecl_rate_pct"]))
        assert 0.0 <= float(report["effective_cecl_rate_pct"]) <= 100.0
        assert math.isfinite(float(report["weighted_avg_days_past_due"]))
        assert float(report["weighted_avg_days_past_due"]) >= 0.0

        # 6) Aging Monotonicity (sampled every 5th trial, 28 samples):
        #    advancing as_of_date by +35 days monotonically increases or preserves
        #    past_due_cents & bad_debt_allowance_cents (0.5% < 2% < 8% < 25% < 65%)
        #    and monotonically decreases or preserves net_realizable_ar_cents.
        if trial % 5 == 0:
            monotonicity_samples += 1
            advanced_as_of = (as_of + timedelta(days=35)).isoformat()
            adv = audit_ar_aging(
                payload,
                as_of_date=advanced_as_of,
                period_credit_sales_usd=_cents_to_usd(period_sales_c),
                period_days=period_days,
                shop=f"Wholesale Shop #{trial}",
            )
            assert payload == payload_snap
            assert adv["as_of_date"] == advanced_as_of
            assert adv["ar_conservation_verified"] is True
            assert adv["allowance_conservation_verified"] is True
            assert int(adv["total_open_ar_cents"]) == total_open_ar_c
            assert int(adv["past_due_cents"]) >= past_due_c
            assert int(adv["bad_debt_allowance_cents"]) >= allowance_c
            assert int(adv["net_realizable_ar_cents"]) <= net_realizable_c
            assert float(adv["weighted_avg_days_past_due"]) >= float(
                report["weighted_avg_days_past_due"]
            )
            assert int(adv["blocked_account_count"]) >= int(report["blocked_account_count"])

            if int(adv["bad_debt_allowance_cents"]) > allowance_c:
                strict_allowance_increases += 1
            if int(adv["past_due_cents"]) > past_due_c:
                strict_past_due_increases += 1

    assert seen_buckets_populated == set(AGING_BUCKETS)
    assert seen_account_statuses == set(ACCOUNT_STATUSES)
    assert {"CREDIT_RISK_ALERT", "COLLECTIONS_WATCH", "HEALTHY"} <= seen_report_statuses
    assert seen_collection_stages == set(COLLECTION_STAGES)
    assert dict_mode_trials == 70
    assert flat_list_mode_trials == 70
    assert zero_sales_trials >= 15
    assert all_paid_trials >= 1
    assert partial_payment_invoices >= 200
    assert paid_invoices_total >= 100
    assert manual_hold_accounts >= 15
    assert unlimited_credit_accounts >= 40
    assert monotonicity_samples == 28
    assert strict_allowance_increases == 28
    assert strict_past_due_increases == 28


# ---------------------------------------------------------------------------
# 12. Promo & Discount-Stacking Auditor: Hamilton Conservation & Bleed (140 trials)
# ---------------------------------------------------------------------------


def test_promo_auditor_hamilton_stacking_conservation_and_bleed_140_trials() -> None:
    rng = random.Random(20260913)

    seen_verdicts: set[str] = set()
    seen_action_types: set[str] = set()
    seen_statuses: set[str] = set()
    wrapper_dict_trials = 0
    list_mode_trials = 0
    full_price_orders_seen = 0
    single_code_orders_seen = 0
    stacked_2_orders_seen = 0
    stacked_3_orders_seen = 0
    auto_discount_orders_seen = 0
    negative_margin_orders_seen = 0
    restricted_orders_seen = 0
    odd_cent_stacked_orders_verified = 0
    monotonicity_samples = 0
    strict_excess_increases = 0

    for trial in range(140):
        use_wrapper = trial % 2 == 0
        wrapper_restricted: list[str] = []
        orders: list[dict[str, Any]] = []

        if trial == 0:
            # Edge: full mixed showcase (full-price, single, 2-code, 3-code, leak, bleed) + sample #1.
            max_cap = 25.0
            min_floor = 15.0
            period_days = 7
            leak_threshold = 4
            wrapper_restricted = ["EMP50", "VIP45"]
            orders = [
                {
                    "order_id": "ORD-000-01",
                    "gross_price_usd": 120.0,
                    "discount_usd": 0.0,
                    "cogs_usd": 36.0,
                    "shipping_usd": 8.0,
                    "fee_usd": 3.78,
                    "promo_codes": [],
                    "citation": "[orders_0:1]",
                },
                {
                    "order_id": "ORD-000-02",
                    "gross_price_usd": 100.0,
                    "discount_usd": 10.0,
                    "cogs_usd": 30.0,
                    "shipping_usd": 7.5,
                    "fee_usd": 2.91,
                    "promo_codes": ["WELCOME10"],
                    "citation": "[orders_0:2]",
                },
                {
                    "order_id": "ORD-000-03",
                    "gross_price_usd": 100.0,
                    "discount_usd": 20.0,
                    "cogs_usd": 58.0,
                    "shipping_usd": 9.0,
                    "fee_usd": 3.2,
                    "promo_codes": ["SAVE15"],
                    "citation": "[orders_0:3]",
                },
                {
                    "order_id": "ORD-000-04",
                    "gross_price_usd": 100.01,
                    "discount_usd": 33.33,
                    "cogs_usd": 42.0,
                    "shipping_usd": 8.5,
                    "fee_usd": 2.5,
                    "promo_codes": ["BFCM25", "BUNDLE20"],
                    "citation": "[orders_0:4]",
                },
                {
                    "order_id": "ORD-000-05",
                    "gross_price_usd": 111.11,
                    "discount_usd": 47.77,
                    "cogs_usd": 50.0,
                    "shipping_usd": 9.5,
                    "fee_usd": 2.8,
                    "promo_codes": ["FLASH30", "CREATOR20"],
                    "citation": "[orders_0:5]",
                },
                {
                    "order_id": "ORD-000-06",
                    "gross_price_usd": 100.0,
                    "discount_usd": 50.05,
                    "cogs_usd": 48.0,
                    "shipping_usd": 9.0,
                    "fee_usd": 2.2,
                    "promo_codes": ["BFCM25", "FLASH30", "LOYALTY18"],
                    "citation": "[orders_0:6]",
                },
                {
                    "order_id": "ORD-000-07",
                    "gross_price_usd": 120.0,
                    "discount_usd": 61.01,
                    "cogs_usd": 55.0,
                    "shipping_usd": 10.0,
                    "fee_usd": 2.1,
                    "promo_codes": ["BUNDLE20", "CREATOR20", "SUMMER12"],
                    "citation": "[orders_0:7]",
                },
            ]
            for leak_i in range(4):
                orders.append(
                    {
                        "order_id": f"ORD-000-L{leak_i + 1}",
                        "gross_price_usd": 95.0,
                        "discount_usd": 47.5,
                        "cogs_usd": 42.0,
                        "shipping_usd": 8.0,
                        "fee_usd": 1.9,
                        "promo_codes": ["EMP50"],
                        "citation": f"[orders_0:L{leak_i + 1}]",
                    }
                )
        elif trial == 1:
            # Edge: cleanly HEALTHY trial (all profitable, below cap, above floor, 0 actions).
            max_cap = 30.0
            min_floor = 10.0
            period_days = 14
            leak_threshold = 5
            for o_idx in range(6):
                is_promo = o_idx >= 3
                orders.append(
                    {
                        "order_id": f"ORD-001-{o_idx + 1:02d}",
                        "gross_price_usd": 120.0,
                        "discount_usd": 12.0 if is_promo else 0.0,
                        "cogs_usd": 35.0,
                        "shipping_usd": 7.0,
                        "fee_usd": 3.5,
                        "promo_codes": ["WELCOME10"] if is_promo else [],
                        "citation": f"[orders_1:{o_idx + 1}]",
                    }
                )
        elif trial == 2:
            # Edge: cleanly STACKING_WARNING (2-code stack over cap, positive margin, no leak/bleed).
            max_cap = 20.0
            min_floor = 15.0
            period_days = 7
            leak_threshold = 5
            orders = [
                {
                    "order_id": "ORD-002-01",
                    "gross_price_usd": 100.0,
                    "discount_usd": 0.0,
                    "cogs_usd": 22.0,
                    "shipping_usd": 5.0,
                    "fee_usd": 3.0,
                    "promo_codes": [],
                    "citation": "[orders_2:1]",
                },
                {
                    "order_id": "ORD-002-02",
                    "gross_price_usd": 100.0,
                    "discount_usd": 28.01,
                    "cogs_usd": 20.0,
                    "shipping_usd": 5.0,
                    "fee_usd": 3.0,
                    "promo_codes": ["WELCOME10", "BUNDLE20"],
                    "citation": "[orders_2:2]",
                },
                {
                    "order_id": "ORD-002-03",
                    "gross_price_usd": 125.0,
                    "discount_usd": 35.03,
                    "cogs_usd": 25.0,
                    "shipping_usd": 6.0,
                    "fee_usd": 3.2,
                    "promo_codes": ["SAVE15", "SUMMER12"],
                    "citation": "[orders_2:3]",
                },
            ]
        elif trial == 3:
            # Edge: zero-gross, uncoded AUTO_DISCOUNT, comma-string 3-code stack, 100% discount.
            max_cap = 20.0
            min_floor = 15.0
            period_days = 30
            leak_threshold = 3
            orders = [
                {
                    "order_id": "ORD-003-01",
                    "gross_price_usd": 0.0,
                    "discount_usd": 0.0,
                    "cogs_usd": 5.0,
                    "shipping_usd": 4.0,
                    "fee_usd": 0.0,
                    "promo_codes": [],
                    "citation": "[orders_3:1]",
                },
                {
                    "order_id": "ORD-003-02",
                    "gross_price_usd": 100.0,
                    "discount_usd": 10.01,
                    "cogs_usd": 35.0,
                    "shipping_usd": 6.0,
                    "fee_usd": 3.0,
                    "promo_codes": [],
                    "citation": "[orders_3:2]",
                },
                {
                    "order_id": "ORD-003-03",
                    "gross_price_usd": 100.01,
                    "discount_usd": 33.34,
                    "cogs_usd": 40.0,
                    "shipping_usd": 8.0,
                    "fee_usd": 3.5,
                    "promo_codes": "BFCM25, SAVE15, WELCOME10",
                    "citation": "[orders_3:3]",
                },
                {
                    "order_id": "ORD-003-04",
                    "gross_price_usd": 49.99,
                    "discount_usd": 49.99,
                    "cogs_usd": 18.0,
                    "shipping_usd": 6.5,
                    "fee_usd": 0.3,
                    "promo_codes": ["FOUNDER60", "VIP45"],
                    "is_restricted": True,
                    "citation": "[orders_3:4]",
                },
            ]
        elif trial == 4:
            # Edge: single-order trial (1 order, 3-code stack, prime-cent discount, period_days=1).
            max_cap = 15.0
            min_floor = 20.0
            period_days = 1
            leak_threshold = 2
            orders = [
                {
                    "order_id": "ORD-004-01",
                    "gross_price_usd": 30.01,
                    "discount_usd": 17.03,
                    "cogs_usd": 12.5,
                    "shipping_usd": 5.25,
                    "fee_usd": 0.88,
                    "promo_codes": ["BFCM25", "CREATOR20", "WELCOME10"],
                    "citation": "[orders_4:1]",
                }
            ]
        else:
            n_orders = rng.randint(1, 30)
            if trial == 5:
                max_cap = 5.0
            elif trial == 10:
                max_cap = 50.0
            else:
                max_cap = round(rng.uniform(5.0, 50.0), 1)

            if trial == 6:
                min_floor = 5.0
            elif trial == 11:
                min_floor = 40.0
            else:
                min_floor = round(rng.uniform(5.0, 40.0), 1)

            if trial == 7:
                period_days = 1
            elif trial == 8:
                period_days = 30
            else:
                period_days = rng.randint(1, 30)

            leak_threshold = rng.randint(2, 6)
            if use_wrapper:
                wrapper_restricted = list(
                    rng.sample(_PROMO_RESTRICTED_CODES, k=rng.randint(1, 3))
                )
            burst_leak_code = (
                wrapper_restricted[0] if wrapper_restricted else _PROMO_RESTRICTED_CODES[0]
            )
            inject_leak_burst = trial % 4 == 0 and n_orders >= leak_threshold + 1

            for o_idx in range(n_orders):
                gross_c = rng.randint(2_500, 65_000)
                if rng.random() < 0.60:
                    gross_c |= 1  # Bias odd cents to stress Hamilton splits.

                order_restricted = False
                codes: list[str] | str

                if trial % 5 == 0 and o_idx == 0:
                    # Guarantee discount strictly inside (max(0, max_cap - 10), 90%] so
                    # tightening max_discount_cap_pct by -10pp strictly raises excess discount.
                    target_pct = min(90.0, max(max_cap - 4.0, 8.0))
                    disc_c = max(1, min(gross_c, int(round(gross_c * target_pct / 100.0))))
                    if disc_c % 3 == 0 and disc_c + 1 <= gross_c:
                        disc_c += 1
                    codes = list(rng.sample(_PROMO_PUBLIC_CODES, k=3))
                    cogs_c = int(round(gross_c * rng.uniform(0.30, 0.55)))
                    ship_c = rng.randint(450, 1_400)
                    fee_c = int(round((gross_c - disc_c) * 0.029)) + 30
                elif inject_leak_burst and 1 <= o_idx <= leak_threshold:
                    codes = [burst_leak_code]
                    order_restricted = not use_wrapper or (o_idx % 2 == 0)
                    disc_c = min(gross_c, int(round(gross_c * rng.uniform(0.30, 0.65))))
                    cogs_c = int(round(gross_c * rng.uniform(0.32, 0.58)))
                    ship_c = rng.randint(500, 1_200)
                    fee_c = int(round((gross_c - disc_c) * 0.029)) + 30
                else:
                    archetype = (trial + o_idx) % 6
                    if archetype == 0:
                        # Full-price order
                        codes = []
                        disc_c = 0
                        cogs_c = int(round(gross_c * rng.uniform(0.22, 0.42)))
                        ship_c = rng.randint(400, 1_100)
                        fee_c = int(round(gross_c * 0.029)) + 30
                    elif archetype == 1:
                        # Single-code healthy or below-margin-floor order
                        codes = [rng.choice(_PROMO_PUBLIC_CODES)]
                        disc_c = max(1, min(gross_c, int(round(gross_c * rng.uniform(0.05, 0.28)))))
                        net_rev_est = gross_c - disc_c
                        if (trial + o_idx) % 2 == 0:
                            # Positive profit but thin margin (< min_floor)
                            target_margin = max(0.01, (min_floor - 3.0) / 100.0)
                            total_cost_target = max(100, int(round(net_rev_est * (1.0 - target_margin))))
                            ship_c = min(total_cost_target // 4, rng.randint(300, 900))
                            fee_c = min(total_cost_target // 6, int(round(net_rev_est * 0.029)) + 30)
                            cogs_c = max(0, total_cost_target - ship_c - fee_c)
                        else:
                            cogs_c = int(round(gross_c * rng.uniform(0.20, 0.35)))
                            ship_c = rng.randint(350, 900)
                            fee_c = int(round(net_rev_est * 0.029)) + 30
                    elif archetype == 2:
                        # Single-code negative-margin bleed order
                        codes = [rng.choice(_PROMO_PUBLIC_CODES)]
                        disc_c = max(1, min(gross_c, int(round(gross_c * rng.uniform(0.42, 0.78)))))
                        cogs_c = int(round(gross_c * rng.uniform(0.42, 0.65)))
                        ship_c = rng.randint(700, 1_800)
                        fee_c = int(round((gross_c - disc_c) * 0.029)) + 30
                    elif archetype == 3:
                        # 2-code stacked order with odd-cent discount
                        codes = list(rng.sample(_PROMO_PUBLIC_CODES, k=2))
                        disc_c = max(1, min(gross_c, int(round(gross_c * rng.uniform(0.18, 0.68)))))
                        if disc_c % 2 == 0 and disc_c + 1 <= gross_c:
                            disc_c += 1
                        cogs_c = int(round(gross_c * rng.uniform(0.28, 0.55)))
                        ship_c = rng.randint(500, 1_500)
                        fee_c = int(round((gross_c - disc_c) * 0.029)) + 30
                    elif archetype == 4:
                        # 3-code stacked order with non-divisible-by-3 discount
                        chosen_3 = list(rng.sample(_PROMO_PUBLIC_CODES, k=3))
                        codes = ", ".join(chosen_3) if (trial + o_idx) % 10 == 0 else chosen_3
                        disc_c = max(1, min(gross_c, int(round(gross_c * rng.uniform(0.25, 0.85)))))
                        if disc_c % 3 == 0 and disc_c + 1 <= gross_c:
                            disc_c += 1
                        cogs_c = int(round(gross_c * rng.uniform(0.32, 0.60)))
                        ship_c = rng.randint(550, 1_600)
                        fee_c = int(round((gross_c - disc_c) * 0.029)) + 30
                    else:
                        # Restricted VIP/employee code order
                        r_code = (
                            rng.choice(wrapper_restricted)
                            if wrapper_restricted
                            else rng.choice(_PROMO_RESTRICTED_CODES)
                        )
                        codes = [r_code]
                        order_restricted = not use_wrapper or (o_idx % 2 == 1)
                        disc_c = max(1, min(gross_c, int(round(gross_c * rng.uniform(0.25, 0.65)))))
                        cogs_c = int(round(gross_c * rng.uniform(0.30, 0.55)))
                        ship_c = rng.randint(450, 1_300)
                        fee_c = int(round((gross_c - disc_c) * 0.029)) + 30

                order_row: dict[str, Any] = {
                    "order_id": f"ORD-{trial:03d}-{o_idx + 1:02d}",
                    "gross_price_usd": _cents_to_usd(gross_c),
                    "discount_usd": _cents_to_usd(disc_c),
                    "cogs_usd": _cents_to_usd(cogs_c),
                    "shipping_usd": _cents_to_usd(ship_c),
                    "fee_usd": _cents_to_usd(fee_c),
                    "promo_codes": codes,
                    "citation": f"[orders_{trial}:{o_idx + 1}]",
                }
                if order_restricted:
                    order_row["is_restricted"] = True
                orders.append(order_row)

        payload: dict[str, Any] | list[dict[str, Any]]
        if use_wrapper:
            wrapper_dict_trials += 1
            payload = {
                "shop": f"Promo Shop #{trial}",
                "orders": orders,
            }
            if wrapper_restricted:
                payload["restricted_codes"] = wrapper_restricted
        else:
            list_mode_trials += 1
            payload = orders

        payload_snap = copy.deepcopy(payload)
        report = audit_promo_margins(
            payload,
            max_discount_cap_pct=max_cap,
            min_margin_floor_pct=min_floor,
            leak_usage_threshold=leak_threshold,
            period_days=period_days,
            shop=f"Promo Shop #{trial}",
        )

        # 1) Strict copy.deepcopy non-mutation of inputs.
        assert payload == payload_snap
        assert report["schema_version"] == PROMO_SCHEMA_VERSION
        assert report["status"] in PROMO_AUDIT_STATUSES
        assert report["deterministic"] is True
        assert report["offline"] is True
        assert report["free"] is True
        seen_statuses.add(str(report["status"]))

        if trial == 1:
            assert report["status"] == "HEALTHY"
            assert len(report["action_queue"]) == 0
            assert all(c["verdict"] == "HEALTHY_GROWTH" for c in report["by_code"])
        elif trial == 2:
            assert report["status"] == "STACKING_WARNING"
            assert int(report["negative_margin_order_count"]) == 0
            assert int(report["stacked_order_count"]) == 2
            assert int(report["excess_discount_above_cap_cents"]) > 0

        audited = report["audited_orders"]
        by_code = report["by_code"]
        by_verdict = report["by_verdict"]
        combos = report["stacked_combinations"]
        actions = report["action_queue"]

        assert int(report["total_orders"]) == len(audited) == len(orders)
        assert (
            int(report["promo_order_count"]) + int(report["full_price_order_count"])
            == int(report["total_orders"])
        )
        assert tuple(by_verdict.keys()) == PROMO_VERDICTS

        # 2) Exact Hamilton Largest-Remainder stacked-code discount conservation (0c residual).
        assert report["discount_conservation_verified"] is True
        assert int(report["discount_conservation_residual_cents"]) == 0
        total_disc_c = int(report["total_discount_cents"])
        assert (
            sum(int(c["discount_cents"]) for c in by_code)
            == int(report["total_promo_discount_cents"])
            == total_disc_c
        )
        assert sum(int(o["discount_cents"]) for o in audited) == total_disc_c
        assert sum(int(v["discount_cents"]) for v in by_verdict.values()) == total_disc_c
        assert sum(int(c["excess_discount_cents"]) for c in by_code) == int(
            report["excess_discount_above_cap_cents"]
        )
        assert sum(int(v["excess_discount_cents"]) for v in by_verdict.values()) == int(
            report["excess_discount_above_cap_cents"]
        )

        # 3) Exact net profit conservation (0c residual) & per-order Hamilton spread <= 1c.
        assert report["profit_conservation_verified"] is True
        assert int(report["profit_conservation_residual_cents"]) == 0
        total_profit_c = int(report["total_net_profit_cents"])
        assert sum(int(o["net_profit_cents"]) for o in audited) == total_profit_c
        assert int(report["total_net_revenue_cents"]) == (
            int(report["total_gross_price_cents"]) - total_disc_c
        )
        assert total_profit_c == (
            int(report["total_net_revenue_cents"])
            - int(report["total_cogs_cents"])
            - int(report["total_shipping_cents"])
            - int(report["total_fee_cents"])
        )

        promo_profit_c = 0
        full_price_profit_c = 0
        promo_bleed_c = 0
        stacked_disc_c = 0
        stacked_profit_c = 0

        for o in audited:
            o_gross = int(o["gross_price_cents"])
            o_disc = int(o["discount_cents"])
            o_net_rev = int(o["net_revenue_cents"])
            o_profit = int(o["net_profit_cents"])
            o_excess = int(o["excess_discount_cents"])
            o_bleed = int(o["negative_margin_bleed_cents"])
            attr_codes = list(o["attributed_codes"])
            raw_codes = list(o["promo_codes"])

            assert 0 <= o_disc <= o_gross
            assert o_net_rev == o_gross - o_disc
            assert o_profit == (
                o_net_rev - int(o["cogs_cents"]) - int(o["shipping_cents"]) - int(o["fee_cents"])
            )
            assert o_bleed == (-o_profit if o_profit < 0 else 0)
            if o["is_negative_margin"]:
                negative_margin_orders_seen += 1
            if o["is_restricted"]:
                restricted_orders_seen += 1

            if o["is_promo_order"]:
                promo_profit_c += o_profit
                promo_bleed_c += o_bleed
                if not raw_codes:
                    auto_discount_orders_seen += 1
                    assert attr_codes == ["AUTO_DISCOUNT"]
                elif len(raw_codes) == 1:
                    single_code_orders_seen += 1
                elif len(raw_codes) == 2:
                    stacked_2_orders_seen += 1
                elif len(raw_codes) == 3:
                    stacked_3_orders_seen += 1

                shares = o["code_apportionment"]
                assert set(shares.keys()) == set(attr_codes)
                d_parts = [int(shares[c]["discount_cents"]) for c in attr_codes]
                g_parts = [int(shares[c]["gross_price_cents"]) for c in attr_codes]
                nr_parts = [int(shares[c]["net_revenue_cents"]) for c in attr_codes]
                np_parts = [int(shares[c]["net_profit_cents"]) for c in attr_codes]
                ex_parts = [int(shares[c]["excess_discount_cents"]) for c in attr_codes]

                assert sum(d_parts) == o_disc
                assert sum(g_parts) == o_gross
                assert sum(nr_parts) == o_net_rev
                assert sum(np_parts) == o_profit
                assert sum(ex_parts) == o_excess
                for g_p, d_p, nr_p in zip(g_parts, d_parts, nr_parts, strict=True):
                    assert g_p - d_p == nr_p

                # Hamilton Largest-Remainder fairness bound: max - min <= 1c across stacked codes.
                if len(attr_codes) > 1:
                    assert max(d_parts) - min(d_parts) <= 1
                    assert max(g_parts) - min(g_parts) <= 1
                    assert max(nr_parts) - min(nr_parts) <= 1
                    assert max(np_parts) - min(np_parts) <= 1
                    assert max(ex_parts) - min(ex_parts) <= 1
                    if o_disc % len(attr_codes) != 0:
                        odd_cent_stacked_orders_verified += 1
            else:
                full_price_orders_seen += 1
                full_price_profit_c += o_profit
                assert o_disc == 0
                assert o["code_apportionment"] == {}

            if o["is_stacked"]:
                stacked_disc_c += o_disc
                stacked_profit_c += o_profit

        assert sum(int(o["negative_margin_bleed_cents"]) for o in audited) == int(
            report["negative_margin_bleed_cents"]
        )
        assert sum(int(c["negative_margin_bleed_cents"]) for c in by_code) == promo_bleed_c
        assert sum(int(c["net_profit_cents"]) for c in by_code) == promo_profit_c
        assert sum(int(v["net_profit_cents"]) for v in by_verdict.values()) == promo_profit_c
        assert promo_profit_c + full_price_profit_c == total_profit_c

        for c in by_code:
            assert c["verdict"] in PROMO_VERDICTS
            seen_verdicts.add(str(c["verdict"]))
            assert int(c["gross_price_cents"]) - int(c["discount_cents"]) == int(
                c["net_revenue_cents"]
            )

        assert sum(int(v["code_count"]) for v in by_verdict.values()) == len(by_code)
        assert sum(int(v["order_count"]) for v in by_verdict.values()) == sum(
            int(c["order_count"]) for c in by_code
        )
        assert sum(int(cb["order_count"]) for cb in combos) == int(report["stacked_order_count"])
        assert sum(int(cb["discount_cents"]) for cb in combos) == stacked_disc_c
        assert sum(int(cb["net_profit_cents"]) for cb in combos) == stacked_profit_c

        prev_30d_sav: int | None = None
        for rank, act in enumerate(actions, start=1):
            assert int(act["priority"]) == rank
            assert act["action_type"] in PROMO_ACTION_TYPES
            seen_action_types.add(str(act["action_type"]))
            sav_30d = int(act["projected_30d_savings_cents"])
            assert sav_30d >= 0
            if prev_30d_sav is not None:
                assert sav_30d <= prev_30d_sav
            prev_30d_sav = sav_30d

        for pct_key in (
            "promo_penetration_pct",
            "effective_promo_discount_pct",
            "blended_discount_pct",
            "blended_net_margin_pct",
            "full_price_net_margin_pct",
            "promo_net_margin_pct",
        ):
            assert math.isfinite(float(report[pct_key]))
        assert 0.0 <= float(report["promo_penetration_pct"]) <= 100.0
        assert 0.0 <= float(report["effective_promo_discount_pct"]) <= 100.0
        assert 0.0 <= float(report["blended_discount_pct"]) <= 100.0

        # 4) Cap Monotonicity (sampled every 5th trial, 28 samples):
        #    tightening max_discount_cap_pct by -10pp (floored at 0%) monotonically
        #    increases or preserves excess_discount_above_cap_cents.
        if trial % 5 == 0:
            monotonicity_samples += 1
            tighter_cap = round(max(0.0, max_cap - 10.0), 2)
            tight = audit_promo_margins(
                payload,
                max_discount_cap_pct=tighter_cap,
                min_margin_floor_pct=min_floor,
                leak_usage_threshold=leak_threshold,
                period_days=period_days,
                shop=f"Promo Shop #{trial}",
            )
            assert payload == payload_snap
            assert tight["discount_conservation_verified"] is True
            assert tight["profit_conservation_verified"] is True
            assert int(tight["total_discount_cents"]) == total_disc_c
            assert int(tight["total_net_profit_cents"]) == total_profit_c
            assert int(tight["excess_discount_above_cap_cents"]) >= int(
                report["excess_discount_above_cap_cents"]
            )
            assert int(tight["cap_breach_order_count"]) >= int(report["cap_breach_order_count"])
            assert int(tight["recoverable_period_savings_cents"]) >= int(
                report["recoverable_period_savings_cents"]
            )
            assert int(tight["projected_30d_margin_saved_cents"]) >= int(
                report["projected_30d_margin_saved_cents"]
            )
            for o_base, o_tight in zip(audited, tight["audited_orders"], strict=True):
                assert int(o_tight["cap_discount_cents"]) <= int(o_base["cap_discount_cents"])
                assert int(o_tight["excess_discount_cents"]) >= int(o_base["excess_discount_cents"])

            if int(tight["excess_discount_above_cap_cents"]) > int(
                report["excess_discount_above_cap_cents"]
            ):
                strict_excess_increases += 1

    assert seen_verdicts == set(PROMO_VERDICTS)
    assert seen_action_types == set(PROMO_ACTION_TYPES)
    assert {"MARGIN_BLEED_ALERT", "STACKING_WARNING", "HEALTHY"} <= seen_statuses
    assert wrapper_dict_trials == 70
    assert list_mode_trials == 70
    assert full_price_orders_seen >= 200
    assert single_code_orders_seen >= 400
    assert stacked_2_orders_seen >= 200
    assert stacked_3_orders_seen >= 200
    assert auto_discount_orders_seen >= 1
    assert negative_margin_orders_seen >= 300
    assert restricted_orders_seen >= 200
    assert odd_cent_stacked_orders_verified >= 300
    assert monotonicity_samples == 28
    assert strict_excess_increases == 28


# ---------------------------------------------------------------------------
# 13. FP&A Budget-vs-Actuals, Price/Volume & Full-Year Reforecast (140 trials)
# ---------------------------------------------------------------------------


def test_budget_variance_three_way_fpa_conservation_and_pv_140_trials() -> None:
    rng = random.Random(20260914)

    seen_kinds: set[str] = set()
    seen_categories: set[str] = set()
    seen_directions: set[str] = set()
    seen_statuses: set[str] = set()
    zero_budget_lines_seen = 0
    zero_actual_lines_seen = 0
    zero_sku_trials_seen = 0
    zero_budget_skus_seen = 0
    zero_actual_skus_seen = 0
    fav_vol_unfav_price_skus_seen = 0
    fav_price_unfav_vol_skus_seen = 0
    cents_input_trials = 0
    sign_flip_samples = 0
    strict_expense_ni_decreases = 0
    strict_revenue_ni_increases = 0

    for trial in range(140):
        lines: list[dict[str, Any]] = []
        sku_pv: list[dict[str, Any]] = []
        completed_months: int | None = rng.randint(1, 12)

        if trial == 0:
            # Edge: full 12-line + 8-SKU showcase spanning all 4 categories, zero-budget/zero-actual,
            # and every SKU PV quadrant (also sign-flip sample #1).
            material_threshold = 5.0
            completed_months = 9
            lines = [
                {
                    "line_id": "REV-DTC",
                    "name": "DTC Net Revenue",
                    "kind": "REVENUE",
                    "category": "REVENUE",
                    "ytd_budget_usd": 400_000.00,
                    "ytd_actual_usd": 445_000.03,
                    "remaining_budget_usd": 160_000.00,
                    "citation": "[bva_0:2]",
                },
                {
                    "line_id": "REV-UNBUD",
                    "name": "Wholesale Revenue",
                    "kind": "REVENUE",
                    "category": "REVENUE",
                    "ytd_budget_usd": 0.0,
                    "ytd_actual_usd": 12_345.67,
                    "remaining_budget_usd": 5_000.00,
                    "citation": "[bva_0:3]",
                },
                {
                    "line_id": "EXP-COGS-1",
                    "name": "Product COGS",
                    "kind": "EXPENSE",
                    "category": "COGS",
                    "ytd_budget_usd": 145_000.00,
                    "ytd_actual_usd": 162_500.11,
                    "remaining_budget_usd": 58_000.00,
                    "citation": "[bva_0:4]",
                },
                {
                    "line_id": "EXP-COGS-2",
                    "name": "Inbound Freight & Duty",
                    "kind": "EXPENSE",
                    "category": "COGS",
                    "ytd_budget_usd": 22_000.00,
                    "ytd_actual_usd": 19_450.00,
                    "remaining_budget_usd": 8_000.00,
                    "citation": "[bva_0:5]",
                },
                {
                    "line_id": "EXP-COGS-3",
                    "name": "Packaging COGS",
                    "kind": "EXPENSE",
                    "category": "COGS",
                    "ytd_budget_usd": 25_000.00,
                    "ytd_actual_usd": 0.0,
                    "remaining_budget_usd": 9_000.00,
                    "citation": "[bva_0:6]",
                },
                {
                    "line_id": "EXP-OPEX-1",
                    "name": "Paid Marketing",
                    "kind": "EXPENSE",
                    "category": "OPEX",
                    "ytd_budget_usd": 75_000.00,
                    "ytd_actual_usd": 91_200.50,
                    "remaining_budget_usd": 30_000.00,
                    "citation": "[bva_0:7]",
                },
                {
                    "line_id": "EXP-OPEX-2",
                    "name": "Fulfillment & Shipping",
                    "kind": "EXPENSE",
                    "category": "OPEX",
                    "ytd_budget_usd": 36_000.00,
                    "ytd_actual_usd": 31_500.25,
                    "remaining_budget_usd": 14_000.00,
                    "citation": "[bva_0:8]",
                },
                {
                    "line_id": "EXP-OPEX-3",
                    "name": "Payroll & Ops",
                    "kind": "EXPENSE",
                    "category": "OPEX",
                    "ytd_budget_usd": 50_000.00,
                    "ytd_actual_usd": 50_000.00,
                    "remaining_budget_usd": 18_000.00,
                    "citation": "[bva_0:9]",
                },
                {
                    "line_id": "EXP-OPEX-4",
                    "name": "Software & Rent",
                    "kind": "EXPENSE",
                    "category": "OPEX",
                    "ytd_budget_usd": 0.0,
                    "ytd_actual_usd": 4_321.09,
                    "remaining_budget_usd": 1_500.00,
                    "citation": "[bva_0:10]",
                },
                {
                    "line_id": "EXP-BL-1",
                    "name": "Depreciation & Interest",
                    "kind": "EXPENSE",
                    "category": "BELOW_LINE",
                    "ytd_budget_usd": 9_000.00,
                    "ytd_actual_usd": 9_000.00,
                    "remaining_budget_usd": 3_000.00,
                    "citation": "[bva_0:11]",
                },
                {
                    "line_id": "EXP-BL-2",
                    "name": "Income Tax Provision",
                    "kind": "EXPENSE",
                    "category": "BELOW_LINE",
                    "ytd_budget_usd": 12_000.00,
                    "ytd_actual_usd": 15_250.75,
                    "remaining_budget_usd": 4_500.00,
                    "citation": "[bva_0:12]",
                },
                {
                    "line_id": "EXP-BL-3",
                    "name": "Non-Op Expense",
                    "kind": "EXPENSE",
                    "category": "BELOW_LINE",
                    "ytd_budget_usd": 3_500.00,
                    "ytd_actual_usd": 2_100.00,
                    "remaining_budget_usd": 1_000.00,
                    "citation": "[bva_0:13]",
                },
            ]
            sku_pv = [
                {
                    "sku": "SKU-TOTE-BLK",
                    "name": "Canvas Everyday Tote",
                    "budget_units": 1_000,
                    "actual_units": 1_300,
                    "budget_price_usd": 50.00,
                    "actual_price_usd": 46.50,
                    "citation": "[pv_0:2]",
                },
                {
                    "sku": "SKU-MUG-CER",
                    "name": "Stoneware Ceramic Mug",
                    "budget_units": 1_200,
                    "actual_units": 900,
                    "budget_price_usd": 24.00,
                    "actual_price_usd": 29.75,
                    "citation": "[pv_0:3]",
                },
                {
                    "sku": "SKU-COFFEE-12OZ",
                    "name": "Single-Origin Coffee",
                    "budget_units": 0,
                    "actual_units": 350,
                    "budget_price_usd": 0.0,
                    "actual_price_usd": 19.99,
                    "citation": "[pv_0:4]",
                },
                {
                    "sku": "SKU-HOODIE-M",
                    "name": "Heavyweight Fleece Hoodie",
                    "budget_units": 450,
                    "actual_units": 0,
                    "budget_price_usd": 35.50,
                    "actual_price_usd": 0.0,
                    "citation": "[pv_0:5]",
                },
                {
                    "sku": "SKU-CANDLE-FIG",
                    "name": "Cedar & Fig Candle",
                    "budget_units": 500,
                    "actual_units": 500,
                    "budget_price_usd": 22.00,
                    "actual_price_usd": 22.00,
                    "citation": "[pv_0:6]",
                },
                {
                    "sku": "SKU-FLASK-24OZ",
                    "name": "Insulated Steel Flask",
                    "budget_units": 600,
                    "actual_units": 750,
                    "budget_price_usd": 30.00,
                    "actual_price_usd": 34.25,
                    "citation": "[pv_0:7]",
                },
                {
                    "sku": "SKU-THROW-LIN",
                    "name": "Belgian Linen Throw",
                    "budget_units": 800,
                    "actual_units": 620,
                    "budget_price_usd": 40.00,
                    "actual_price_usd": 36.15,
                    "citation": "[pv_0:8]",
                },
                {
                    "sku": "SKU-CARAFE-GLS",
                    "name": "Borosilicate Glass Carafe",
                    "budget_units": 200,
                    "actual_units": 250,
                    "budget_price_usd": 0.0,
                    "actual_price_usd": 15.01,
                    "citation": "[pv_0:9]",
                },
            ]
        elif trial == 1:
            # Edge: cleanly BEATING_PLAN across all 4 categories, 0 SKU PV lines.
            material_threshold = 5.0
            lines = [
                {
                    "line_id": "REV-1",
                    "name": "DTC Net Revenue",
                    "kind": "REVENUE",
                    "category": "REVENUE",
                    "ytd_budget_usd": 500_000.00,
                    "ytd_actual_usd": 580_000.00,
                    "remaining_budget_usd": 200_000.00,
                },
                {
                    "line_id": "EXP-COGS",
                    "name": "Product COGS",
                    "kind": "EXPENSE",
                    "category": "COGS",
                    "ytd_budget_usd": 180_000.00,
                    "ytd_actual_usd": 170_000.00,
                    "remaining_budget_usd": 72_000.00,
                },
                {
                    "line_id": "EXP-OPEX",
                    "name": "Payroll & Ops",
                    "kind": "EXPENSE",
                    "category": "OPEX",
                    "ytd_budget_usd": 140_000.00,
                    "ytd_actual_usd": 135_000.00,
                    "remaining_budget_usd": 50_000.00,
                },
                {
                    "line_id": "EXP-BL",
                    "name": "Income Tax Provision",
                    "kind": "EXPENSE",
                    "category": "BELOW_LINE",
                    "ytd_budget_usd": 36_000.00,
                    "ytd_actual_usd": 36_000.00,
                    "remaining_budget_usd": 15_000.00,
                },
            ]
        elif trial == 2:
            # Edge: cleanly ON_PLAN (tiny variances strictly below material threshold).
            material_threshold = 5.0
            lines = [
                {
                    "line_id": "REV-1",
                    "name": "DTC Net Revenue",
                    "kind": "REVENUE",
                    "category": "REVENUE",
                    "ytd_budget_usd": 200_000.00,
                    "ytd_actual_usd": 201_500.00,
                    "remaining_budget_usd": 75_000.00,
                },
                {
                    "line_id": "EXP-COGS",
                    "name": "Product COGS",
                    "kind": "EXPENSE",
                    "category": "COGS",
                    "ytd_budget_usd": 80_000.00,
                    "ytd_actual_usd": 80_400.00,
                    "remaining_budget_usd": 30_000.00,
                },
                {
                    "line_id": "EXP-OPEX",
                    "name": "Software & Rent",
                    "kind": "EXPENSE",
                    "category": "OPEX",
                    "ytd_budget_usd": 60_000.00,
                    "ytd_actual_usd": 60_300.00,
                    "remaining_budget_usd": 20_000.00,
                },
                {
                    "line_id": "EXP-BL",
                    "name": "Depreciation & Interest",
                    "kind": "EXPENSE",
                    "category": "BELOW_LINE",
                    "ytd_budget_usd": 10_000.00,
                    "ytd_actual_usd": 10_000.00,
                    "remaining_budget_usd": 3_500.00,
                },
            ]
            sku_pv = [
                {
                    "sku": "SKU-TOTE-BLK",
                    "name": "Canvas Everyday Tote",
                    "budget_units": 2_000,
                    "actual_units": 2_050,
                    "budget_price_usd": 50.00,
                    "actual_price_usd": 49.50,
                },
                {
                    "sku": "SKU-MUG-CER",
                    "name": "Stoneware Ceramic Mug",
                    "budget_units": 4_000,
                    "actual_units": 3_950,
                    "budget_price_usd": 25.00,
                    "actual_price_usd": 25.32,
                },
            ]
        elif trial == 3:
            # Edge: BUDGET_OVERRUN_ALERT with negative budget/actual net income & cent-key inputs.
            material_threshold = 5.0
            completed_months = None
            cents_input_trials += 1
            lines = [
                {
                    "line_id": "REV-1",
                    "name": "Subscription Revenue",
                    "kind": "REVENUE",
                    "category": "REVENUE",
                    "ytd_budget_cents": 10_000_000,
                    "ytd_actual_cents": 8_500_001,
                    "remaining_budget_cents": 3_500_000,
                },
                {
                    "line_id": "EXP-COGS",
                    "name": "Product COGS",
                    "kind": "EXPENSE",
                    "category": "COGS",
                    "ytd_budget_cents": 6_000_000,
                    "ytd_actual_cents": 7_250_003,
                    "remaining_budget_cents": 2_000_000,
                },
                {
                    "line_id": "EXP-OPEX",
                    "name": "Paid Marketing",
                    "kind": "EXPENSE",
                    "category": "OPEX",
                    "ytd_budget_cents": 5_500_000,
                    "ytd_actual_cents": 6_400_007,
                    "remaining_budget_cents": 1_800_000,
                },
                {
                    "line_id": "EXP-BL",
                    "name": "Depreciation & Interest",
                    "kind": "EXPENSE",
                    "category": "BELOW_LINE",
                    "ytd_budget_cents": 500_000,
                    "ytd_actual_cents": 550_000,
                    "remaining_budget_cents": 150_000,
                },
            ]
            sku_pv = [
                {
                    "sku": "SKU-COFFEE-12OZ",
                    "name": "Single-Origin Coffee",
                    "budget_units": 3_000,
                    "actual_units": 3_400,
                    "budget_price_cents": 2_199,
                    "actual_price_cents": 1_849,
                },
                {
                    "sku": "SKU-HOODIE-M",
                    "name": "Heavyweight Fleece Hoodie",
                    "budget_units": 500,
                    "actual_units": 325,
                    "budget_price_cents": 6_807,
                    "actual_price_cents": 7_111,
                },
            ]
        elif trial == 4:
            # Edge: minimal 1-line zero-budget/zero-actual expense line, 0 SKU PV lines.
            material_threshold = 5.0
            lines = [
                {
                    "line_id": "EXP-ZERO",
                    "name": "Software & Rent",
                    "kind": "EXPENSE",
                    "category": "OPEX",
                    "ytd_budget_usd": 0.0,
                    "ytd_actual_usd": 0.0,
                    "remaining_budget_usd": 1_500.00,
                }
            ]
        else:
            n_lines = rng.randint(1, 12)
            n_skus = rng.randint(0, 8)
            use_cents_keys = trial % 7 == 0
            if use_cents_keys:
                cents_input_trials += 1
            material_threshold = 0.0 if trial == 6 else round(rng.uniform(1.0, 25.0), 2)
            if trial % 13 == 0:
                completed_months = None

            for l_idx in range(n_lines):
                # Guarantee at least one EXPENSE line on every 5th trial (and a REVENUE line
                # whenever n_lines >= 2) so 28/28 sign-flip symmetry samples run cleanly.
                if trial % 5 == 0 and l_idx == 0 and n_lines == 1:
                    kind = "EXPENSE"
                    cat = rng.choice(_BUDGET_EXPENSE_CATEGORIES)
                elif trial % 5 == 0 and l_idx == 0:
                    kind = "REVENUE"
                    cat = "REVENUE"
                elif trial % 5 == 0 and l_idx == 1:
                    kind = "EXPENSE"
                    cat = rng.choice(_BUDGET_EXPENSE_CATEGORIES)
                else:
                    cat = LINE_CATEGORIES[(trial + l_idx) % len(LINE_CATEGORIES)]
                    kind = "REVENUE" if cat == "REVENUE" else "EXPENSE"

                regime = rng.random()
                if regime < 0.12:
                    ytd_b_c = 0
                    ytd_a_c = rng.randint(0, 1_500_000)
                elif regime < 0.24:
                    ytd_b_c = rng.randint(1, 1_500_000)
                    ytd_a_c = 0
                elif regime < 0.36:
                    ytd_b_c = rng.randint(100, 8_000_000)
                    ytd_a_c = ytd_b_c
                else:
                    ytd_b_c = rng.randint(100, 40_000_000)
                    ytd_a_c = rng.randint(100, 40_000_000)
                rem_b_c = 0 if rng.random() < 0.15 else rng.randint(100, 20_000_000)

                name_pool = _BUDGET_LINE_NAMES[cat]
                line_row: dict[str, Any] = {
                    "line_id": f"{'REV' if kind == 'REVENUE' else 'EXP'}-{trial:03d}-{l_idx + 1:02d}",
                    "name": f"{name_pool[l_idx % len(name_pool)]} #{l_idx + 1}",
                    "kind": kind,
                    "category": cat,
                    "citation": f"[bva_{trial}:{l_idx + 2}]",
                }
                if use_cents_keys:
                    line_row["ytd_budget_cents"] = ytd_b_c
                    line_row["ytd_actual_cents"] = ytd_a_c
                    line_row["remaining_budget_cents"] = rem_b_c
                else:
                    line_row["ytd_budget_usd"] = _cents_to_usd(ytd_b_c)
                    line_row["ytd_actual_usd"] = _cents_to_usd(ytd_a_c)
                    line_row["remaining_budget_usd"] = _cents_to_usd(rem_b_c)
                lines.append(line_row)

            for s_idx in range(n_skus):
                sku_code, sku_name = _BUDGET_SKUS[s_idx % len(_BUDGET_SKUS)]
                pv_mode = (trial + s_idx) % 8
                if pv_mode == 0:
                    # Favorable volume + unfavorable price
                    b_units = rng.randint(50, 5_000)
                    a_units = b_units + rng.randint(1, 2_500)
                    b_price_c = rng.randint(500, 20_000)
                    a_price_c = rng.randint(100, b_price_c - 1)
                elif pv_mode == 1:
                    # Favorable price + unfavorable volume
                    b_units = rng.randint(50, 5_000)
                    a_units = rng.randint(1, b_units - 1)
                    b_price_c = rng.randint(500, 15_000)
                    a_price_c = b_price_c + rng.randint(1, 5_000)
                elif pv_mode == 2:
                    # Zero-budget SKU
                    b_units = 0
                    a_units = rng.randint(1, 3_000)
                    b_price_c = rng.choice([0, rng.randint(500, 10_000)])
                    a_price_c = rng.randint(100, 15_000)
                elif pv_mode == 3:
                    # Zero-actual SKU
                    b_units = rng.randint(1, 3_000)
                    a_units = 0
                    b_price_c = rng.randint(100, 15_000)
                    a_price_c = rng.choice([0, rng.randint(500, 10_000)])
                elif pv_mode == 4:
                    # Both favorable
                    b_units = rng.randint(10, 4_000)
                    a_units = b_units + rng.randint(1, 1_500)
                    b_price_c = rng.randint(200, 12_000)
                    a_price_c = b_price_c + rng.randint(1, 3_000)
                elif pv_mode == 5:
                    # Both unfavorable
                    b_units = rng.randint(20, 4_000)
                    a_units = rng.randint(1, b_units - 1)
                    b_price_c = rng.randint(500, 12_000)
                    a_price_c = rng.randint(50, b_price_c - 1)
                elif pv_mode == 6:
                    # Exact on-budget SKU
                    b_units = rng.randint(10, 3_000)
                    a_units = b_units
                    b_price_c = rng.randint(200, 12_000)
                    a_price_c = b_price_c
                else:
                    # Fully unconstrained random (including occasional zero-price / odd cents)
                    b_units = rng.randint(0, 6_000)
                    a_units = rng.randint(0, 6_000)
                    b_price_c = rng.choice([0, rng.randint(99, 18_501)])
                    a_price_c = rng.choice([0, rng.randint(99, 18_501)])

                sku_row: dict[str, Any] = {
                    "sku": f"{sku_code}-{trial:03d}-{s_idx}",
                    "name": sku_name,
                    "budget_units": b_units,
                    "actual_units": a_units,
                    "citation": f"[pv_{trial}:{s_idx + 2}]",
                }
                if use_cents_keys:
                    sku_row["budget_price_cents"] = b_price_c
                    sku_row["actual_price_cents"] = a_price_c
                else:
                    sku_row["budget_price_usd"] = _cents_to_usd(b_price_c)
                    sku_row["actual_price_usd"] = _cents_to_usd(a_price_c)
                sku_pv.append(sku_row)

        plan: dict[str, Any] = {
            "shop": f"FP&A Shop #{trial}",
            "fiscal_year": 2026,
            "period_label": f"2026-YTD-T{trial:03d}",
            "lines": lines,
            "sku_pv": sku_pv,
        }
        if completed_months is not None:
            plan["completed_months"] = completed_months

        plan_snap = copy.deepcopy(plan)
        report = analyze_budget_variance(
            plan,
            material_threshold_pct=material_threshold,
            shop=f"FP&A Shop #{trial}",
        )

        # 1) Strict copy.deepcopy non-mutation of inputs.
        assert plan == plan_snap
        assert report["schema_version"] == BUDGET_SCHEMA_VERSION
        assert report["status"] in BUDGET_STATUSES
        assert report["deterministic"] is True
        assert report["offline"] is True
        assert report["free"] is True
        seen_statuses.add(str(report["status"]))

        if trial == 1:
            assert report["status"] == "BEATING_PLAN"
            assert int(report["sku_count"]) == 0
        elif trial == 2:
            assert report["status"] == "ON_PLAN"
        elif trial == 3:
            assert report["status"] == "BUDGET_OVERRUN_ALERT"
            assert int(report["ytd_budget_net_income_cents"]) < 0
            assert int(report["ytd_actual_net_income_cents"]) < 0
        elif trial == 4:
            assert report["status"] == "ON_PLAN"
            assert int(report["material_driver_count"]) == 0

        lines_out = report["lines"]
        skus_out = report["sku_pv"]
        cat_summary = report["category_summary"]
        drivers = report["material_drivers"]
        bridge = report["reforecast_bridge"]

        assert int(report["line_count"]) == len(lines_out) == len(lines)
        assert int(report["sku_count"]) == len(skus_out) == len(sku_pv)
        if not skus_out:
            zero_sku_trials_seen += 1

        # 2) Exact 3-way FP&A 0c conservation flags & independent algebraic verification.
        assert report["variance_conservation_verified"] is True
        assert report["pv_conservation_verified"] is True
        assert report["reforecast_conservation_verified"] is True

        rev_b_sum = 0
        rev_a_sum = 0
        rev_rem_sum = 0
        exp_b_sum = 0
        exp_a_sum = 0
        exp_rem_sum = 0
        ni_impact_sum = 0
        fav_cnt = 0
        unfav_cnt = 0
        on_bud_cnt = 0
        mat_cnt = 0

        for row in lines_out:
            kind = str(row["kind"])
            cat = str(row["category"])
            direction = str(row["direction"])
            lb = int(row["ytd_budget_cents"])
            la = int(row["ytd_actual_cents"])
            lrem = int(row["remaining_budget_cents"])
            lraw = int(row["raw_variance_cents"])
            limp = int(row["net_income_impact_cents"])

            assert kind in LINE_KINDS
            assert direction in VARIANCE_DIRECTIONS
            seen_kinds.add(kind)
            seen_categories.add(cat)
            seen_directions.add(direction)

            if lb == 0:
                zero_budget_lines_seen += 1
                assert row["variance_pct"] is None
                assert bool(row["is_material"]) is (la > 0)
            else:
                assert row["variance_pct"] is not None
                assert math.isfinite(float(row["variance_pct"]))
            if la == 0:
                zero_actual_lines_seen += 1

            assert lraw == la - lb
            if kind == "REVENUE":
                assert limp == lraw
                rev_b_sum += lb
                rev_a_sum += la
                rev_rem_sum += lrem
            else:
                assert limp == -lraw
                exp_b_sum += lb
                exp_a_sum += la
                exp_rem_sum += lrem

            assert int(row["full_year_budget_cents"]) == lb + lrem
            assert int(row["full_year_reforecast_cents"]) == la + lrem
            assert int(row["full_year_reforecast_cents"]) - int(row["full_year_budget_cents"]) == lraw

            if limp > 0:
                assert direction == "FAVORABLE"
                fav_cnt += 1
            elif limp < 0:
                assert direction == "UNFAVORABLE"
                unfav_cnt += 1
            else:
                assert direction == "ON_BUDGET"
                on_bud_cnt += 1

            if row["is_material"]:
                mat_cnt += 1
            ni_impact_sum += limp

        assert int(report["ytd_budget_revenue_cents"]) == rev_b_sum
        assert int(report["ytd_actual_revenue_cents"]) == rev_a_sum
        assert int(report["remaining_budget_revenue_cents"]) == rev_rem_sum
        assert int(report["ytd_budget_expense_cents"]) == exp_b_sum
        assert int(report["ytd_actual_expense_cents"]) == exp_a_sum
        assert int(report["remaining_budget_expense_cents"]) == exp_rem_sum
        assert int(report["ytd_revenue_variance_cents"]) == rev_a_sum - rev_b_sum
        assert int(report["ytd_expense_variance_cents"]) == exp_a_sum - exp_b_sum
        assert int(report["ytd_budget_net_income_cents"]) == rev_b_sum - exp_b_sum
        assert int(report["ytd_actual_net_income_cents"]) == rev_a_sum - exp_a_sum
        assert int(report["net_income_variance_cents"]) == (rev_a_sum - exp_a_sum) - (
            rev_b_sum - exp_b_sum
        )
        assert ni_impact_sum == int(report["net_income_variance_cents"])
        assert int(report["favorable_line_count"]) == fav_cnt
        assert int(report["unfavorable_line_count"]) == unfav_cnt
        assert int(report["on_budget_line_count"]) == on_bud_cnt
        assert fav_cnt + unfav_cnt + on_bud_cnt == len(lines_out)
        assert int(report["material_driver_count"]) == len(drivers) == mat_cnt

        # Category rollup conservation
        assert sum(int(c["line_count"]) for c in cat_summary) == len(lines_out)
        assert sum(int(c["net_income_impact_cents"]) for c in cat_summary) == int(
            report["net_income_variance_cents"]
        )

        # Full-year reforecast & bridge conservation
        fy_b_ni = (rev_b_sum + rev_rem_sum) - (exp_b_sum + exp_rem_sum)
        fy_rf_ni = (rev_a_sum + rev_rem_sum) - (exp_a_sum + exp_rem_sum)
        rem_ni = rev_rem_sum - exp_rem_sum
        assert int(report["remaining_budget_net_income_cents"]) == rem_ni
        assert int(report["full_year_budget_revenue_cents"]) == rev_b_sum + rev_rem_sum
        assert int(report["full_year_reforecast_revenue_cents"]) == rev_a_sum + rev_rem_sum
        assert int(report["full_year_budget_expense_cents"]) == exp_b_sum + exp_rem_sum
        assert int(report["full_year_reforecast_expense_cents"]) == exp_a_sum + exp_rem_sum
        assert int(report["full_year_budget_net_income_cents"]) == fy_b_ni
        assert int(report["full_year_reforecast_net_income_cents"]) == fy_rf_ni
        assert int(report["ytd_actual_net_income_cents"]) + rem_ni == fy_rf_ni
        assert fy_rf_ni - fy_b_ni == int(report["net_income_variance_cents"])
        assert int(bridge["full_year_budget_net_income_cents"]) == fy_b_ni
        assert int(bridge["ytd_net_income_variance_cents"]) == int(
            report["net_income_variance_cents"]
        )
        assert int(bridge["ytd_actual_net_income_cents"]) == int(
            report["ytd_actual_net_income_cents"]
        )
        assert int(bridge["remaining_budget_net_income_cents"]) == rem_ni
        assert int(bridge["full_year_reforecast_net_income_cents"]) == fy_rf_ni

        # SKU Price/Volume exact 0c decomposition
        sku_b_rev_sum = 0
        sku_a_rev_sum = 0
        vol_var_sum = 0
        price_var_sum = 0
        tot_pv_sum = 0

        for sku in skus_out:
            bu = int(sku["budget_units"])
            au = int(sku["actual_units"])
            bp = int(sku["budget_price_cents"])
            ap = int(sku["actual_price_cents"])
            br = int(sku["budget_rev_cents"])
            ar = int(sku["actual_rev_cents"])
            vv = int(sku["volume_variance_cents"])
            pv = int(sku["price_variance_cents"])
            tv = int(sku["total_variance_cents"])

            assert br == bu * bp
            assert ar == au * ap
            assert vv == (au - bu) * bp
            assert pv == (ap - bp) * au
            assert vv + pv == tv == ar - br
            assert int(sku["unit_variance"]) == au - bu
            assert int(sku["price_delta_cents"]) == ap - bp
            assert sku["volume_direction"] in VARIANCE_DIRECTIONS
            assert sku["price_direction"] in VARIANCE_DIRECTIONS
            assert sku["direction"] in VARIANCE_DIRECTIONS

            if br == 0:
                zero_budget_skus_seen += 1
                assert sku["total_variance_pct"] is None
            else:
                assert sku["total_variance_pct"] is not None
                assert math.isfinite(float(sku["total_variance_pct"]))
            if ar == 0:
                zero_actual_skus_seen += 1
            if vv > 0 and pv < 0:
                fav_vol_unfav_price_skus_seen += 1
            if pv > 0 and vv < 0:
                fav_price_unfav_vol_skus_seen += 1

            sku_b_rev_sum += br
            sku_a_rev_sum += ar
            vol_var_sum += vv
            price_var_sum += pv
            tot_pv_sum += tv

        assert int(report["total_sku_budget_rev_cents"]) == sku_b_rev_sum
        assert int(report["total_sku_actual_rev_cents"]) == sku_a_rev_sum
        assert int(report["total_volume_variance_cents"]) == vol_var_sum
        assert int(report["total_price_variance_cents"]) == price_var_sum
        assert int(report["total_sku_pv_variance_cents"]) == tot_pv_sum
        assert vol_var_sum + price_var_sum == tot_pv_sum == sku_a_rev_sum - sku_b_rev_sum

        # Material driver ranking & finite KPI guarantees
        prev_abs_impact: int | None = None
        for rank, drv in enumerate(drivers, start=1):
            assert int(drv["rank"]) == rank
            abs_imp = abs(int(drv["net_income_impact_cents"]))
            if prev_abs_impact is not None:
                assert abs_imp <= prev_abs_impact
            prev_abs_impact = abs_imp

        for opt_float_key in (
            "ytd_revenue_variance_pct",
            "ytd_expense_variance_pct",
            "net_income_variance_pct",
            "ytd_budget_net_margin_pct",
            "ytd_actual_net_margin_pct",
            "ytd_net_margin_variance_pp",
        ):
            val = report[opt_float_key]
            if val is not None:
                assert math.isfinite(float(val))

        # 3) Exact sign-flip symmetry (sampled every 5th trial, 28/28 samples):
        #    raising an EXPENSE line's ytd_actual by +delta_c strictly decreases
        #    net_income_impact_cents and full_year_reforecast_net_income_cents by exact -delta_c
        #    (while raising a REVENUE line increases both by exact +delta_c).
        if trial % 5 == 0:
            sign_flip_samples += 1
            exp_idx = next(idx for idx, row in enumerate(lines_out) if row["kind"] == "EXPENSE")
            delta_c = rng.choice([1, 7, 100, 12_345, rng.randint(500, 400_000)])

            bumped_plan = copy.deepcopy(plan)
            base_exp_actual_c = int(lines_out[exp_idx]["ytd_actual_cents"])
            target_row = bumped_plan["lines"][exp_idx]
            if "ytd_actual_usd" in target_row:
                target_row["ytd_actual_usd"] = _cents_to_usd(base_exp_actual_c + delta_c)
            else:
                target_row["ytd_actual_cents"] = base_exp_actual_c + delta_c
            bumped_snap = copy.deepcopy(bumped_plan)

            bumped = analyze_budget_variance(
                bumped_plan,
                material_threshold_pct=material_threshold,
                shop=f"FP&A Shop #{trial}",
            )
            assert bumped_plan == bumped_snap
            assert bumped["variance_conservation_verified"] is True
            assert bumped["pv_conservation_verified"] is True
            assert bumped["reforecast_conservation_verified"] is True

            base_line = lines_out[exp_idx]
            bumped_line = bumped["lines"][exp_idx]
            assert int(bumped_line["ytd_actual_cents"]) == base_exp_actual_c + delta_c
            assert int(bumped_line["raw_variance_cents"]) == int(base_line["raw_variance_cents"]) + delta_c
            assert int(bumped_line["net_income_impact_cents"]) == (
                int(base_line["net_income_impact_cents"]) - delta_c
            )
            assert int(bumped_line["full_year_reforecast_cents"]) == (
                int(base_line["full_year_reforecast_cents"]) + delta_c
            )
            assert int(bumped["ytd_actual_expense_cents"]) == (
                int(report["ytd_actual_expense_cents"]) + delta_c
            )
            assert int(bumped["ytd_actual_net_income_cents"]) == (
                int(report["ytd_actual_net_income_cents"]) - delta_c
            )
            assert int(bumped["net_income_variance_cents"]) == (
                int(report["net_income_variance_cents"]) - delta_c
            )
            assert int(bumped["full_year_reforecast_net_income_cents"]) == (
                int(report["full_year_reforecast_net_income_cents"]) - delta_c
            )
            assert int(bumped["full_year_budget_net_income_cents"]) == int(
                report["full_year_budget_net_income_cents"]
            )
            assert int(bumped["remaining_budget_net_income_cents"]) == int(
                report["remaining_budget_net_income_cents"]
            )
            for other_idx, (o_base, o_bump) in enumerate(
                zip(lines_out, bumped["lines"], strict=True)
            ):
                if other_idx != exp_idx:
                    assert o_bump == o_base
            strict_expense_ni_decreases += 1

            rev_indices = [idx for idx, row in enumerate(lines_out) if row["kind"] == "REVENUE"]
            if rev_indices:
                rev_idx = rev_indices[0]
                rev_plan = copy.deepcopy(plan)
                base_rev_actual_c = int(lines_out[rev_idx]["ytd_actual_cents"])
                rev_row = rev_plan["lines"][rev_idx]
                if "ytd_actual_usd" in rev_row:
                    rev_row["ytd_actual_usd"] = _cents_to_usd(base_rev_actual_c + delta_c)
                else:
                    rev_row["ytd_actual_cents"] = base_rev_actual_c + delta_c
                rev_snap = copy.deepcopy(rev_plan)

                rev_rep = analyze_budget_variance(
                    rev_plan,
                    material_threshold_pct=material_threshold,
                    shop=f"FP&A Shop #{trial}",
                )
                assert rev_plan == rev_snap
                assert int(rev_rep["lines"][rev_idx]["net_income_impact_cents"]) == (
                    int(lines_out[rev_idx]["net_income_impact_cents"]) + delta_c
                )
                assert int(rev_rep["net_income_variance_cents"]) == (
                    int(report["net_income_variance_cents"]) + delta_c
                )
                assert int(rev_rep["full_year_reforecast_net_income_cents"]) == (
                    int(report["full_year_reforecast_net_income_cents"]) + delta_c
                )
                strict_revenue_ni_increases += 1

    assert seen_kinds == set(LINE_KINDS)
    assert seen_categories == set(LINE_CATEGORIES)
    assert seen_directions == set(VARIANCE_DIRECTIONS)
    assert {"BEATING_PLAN", "ON_PLAN", "BUDGET_OVERRUN_ALERT"} <= seen_statuses
    assert zero_budget_lines_seen >= 50
    assert zero_actual_lines_seen >= 50
    assert zero_sku_trials_seen >= 10
    assert zero_budget_skus_seen >= 40
    assert zero_actual_skus_seen >= 40
    assert fav_vol_unfav_price_skus_seen >= 40
    assert fav_price_unfav_vol_skus_seen >= 40
    assert cents_input_trials >= 15
    assert sign_flip_samples == 28
    assert strict_expense_ni_decreases == 28
    assert strict_revenue_ni_increases >= 20


# ---------------------------------------------------------------------------
# 14. Supplier OTIF Scorecard (100-Pt) & Unit Cost-Creep Auditor (140 trials)
# ---------------------------------------------------------------------------


def test_supplier_scorecard_100pt_and_creep_conservation_140_trials() -> None:
    rng = random.Random(20260915)

    seen_grades: set[str] = set()
    seen_verdicts: set[str] = set()
    seen_statuses: set[str] = set()
    wrapper_dict_trials = 0
    list_mode_trials = 0
    purchase_orders_key_trials = 0
    cents_cost_trials = 0
    negative_creep_pos = 0
    zero_defect_pos = 0
    late_pos = 0
    short_fill_pos = 0
    zero_received_pos = 0
    monotonicity_samples = 0
    strict_spend_increases = 0
    strict_score_drops = 0

    for trial in range(140):
        use_wrapper = trial % 2 == 0
        wrapper_key = "purchase_orders" if trial % 4 == 2 else "pos"
        po_rows: list[dict[str, Any]] = []

        if trial == 0:
            # Edge: 6-supplier showcase spanning all 5 grades (A/B/C/D/F), all 5 verdicts,
            # negative cost creep (savings), zero-defect lots, late shipments, short fills,
            # and over-shipment (also monotonicity sample #1).
            creep_alert_bps = 300
            otif_floor_pct = 90.0
            defect_ceiling_pct = 2.0
            po_rows = [
                # SUP-HARBOR-WOOD: Grade B (89), MONITOR (active cost_discipline slope: 14/20)
                {
                    "po_id": "PO-000-01",
                    "supplier_id": "SUP-HARBOR-WOOD",
                    "supplier_name": "Harbor Timber Goods",
                    "sku": "SKU-TOTE-BLK",
                    "ordered_qty": 100,
                    "received_qty": 100,
                    "defect_qty": 2,
                    "promised_lead_days": 12,
                    "actual_lead_days": 12,
                    "contract_unit_cost_usd": 10.00,
                    "actual_unit_cost_usd": 10.29,
                    "citation": "[po_0:1]",
                },
                {
                    "po_id": "PO-000-02",
                    "supplier_id": "SUP-HARBOR-WOOD",
                    "supplier_name": "Harbor Timber Goods",
                    "sku": "SKU-MUG-CER",
                    "ordered_qty": 100,
                    "received_qty": 100,
                    "defect_qty": 2,
                    "promised_lead_days": 14,
                    "actual_lead_days": 13,
                    "contract_unit_cost_usd": 10.00,
                    "actual_unit_cost_usd": 10.29,
                    "citation": "[po_0:2]",
                },
                # SUP-PACIFIC-TEX: Grade A (100), PREFERRED_PARTNER, negative cost creep (savings!)
                {
                    "po_id": "PO-000-03",
                    "supplier_id": "SUP-PACIFIC-TEX",
                    "supplier_name": "Pacific Textiles Co.",
                    "sku": "SKU-HOODIE-M",
                    "ordered_qty": 200,
                    "received_qty": 210,
                    "defect_qty": 0,
                    "promised_lead_days": 15,
                    "actual_lead_days": 14,
                    "contract_unit_cost_usd": 12.00,
                    "actual_unit_cost_usd": 11.40,
                    "citation": "[po_0:3]",
                },
                # SUP-APEX-CER: Grade C (76), NEGOTIATE_REBATE
                {
                    "po_id": "PO-000-04",
                    "supplier_id": "SUP-APEX-CER",
                    "supplier_name": "Apex Ceramics Ltd.",
                    "sku": "SKU-MUG-CER",
                    "ordered_qty": 250,
                    "received_qty": 250,
                    "defect_qty": 4,
                    "promised_lead_days": 18,
                    "actual_lead_days": 17,
                    "contract_unit_cost_usd": 10.00,
                    "actual_unit_cost_usd": 11.00,
                    "citation": "[po_0:4]",
                },
                # SUP-NOVA-ROAST: Grade B (85), AUDIT_QUALITY
                {
                    "po_id": "PO-000-05",
                    "supplier_id": "SUP-NOVA-ROAST",
                    "supplier_name": "Nova Specialty Roasters",
                    "sku": "SKU-COFFEE-12OZ",
                    "ordered_qty": 300,
                    "received_qty": 300,
                    "defect_qty": 18,
                    "promised_lead_days": 7,
                    "actual_lead_days": 7,
                    "contract_unit_cost_usd": 8.00,
                    "actual_unit_cost_usd": 8.00,
                    "citation": "[po_0:5]",
                },
                # SUP-CASCADE-MTL: Grade D (65), DUAL_SOURCE_URGENT
                {
                    "po_id": "PO-000-06",
                    "supplier_id": "SUP-CASCADE-MTL",
                    "supplier_name": "Cascade Metalworks LLC",
                    "sku": "SKU-FLASK-24OZ",
                    "ordered_qty": 100,
                    "received_qty": 100,
                    "defect_qty": 4,
                    "promised_lead_days": 10,
                    "actual_lead_days": 10,
                    "contract_unit_cost_usd": 10.00,
                    "actual_unit_cost_usd": 10.20,
                    "citation": "[po_0:6]",
                },
                {
                    "po_id": "PO-000-07",
                    "supplier_id": "SUP-CASCADE-MTL",
                    "supplier_name": "Cascade Metalworks LLC",
                    "sku": "SKU-FLASK-24OZ",
                    "ordered_qty": 100,
                    "received_qty": 60,
                    "defect_qty": 2,
                    "promised_lead_days": 10,
                    "actual_lead_days": 16,
                    "contract_unit_cost_usd": 10.00,
                    "actual_unit_cost_usd": 10.20,
                    "citation": "[po_0:7]",
                },
                # SUP-VALLEY-PACK: Grade F (21), DUAL_SOURCE_URGENT
                {
                    "po_id": "PO-000-08",
                    "supplier_id": "SUP-VALLEY-PACK",
                    "supplier_name": "Valley Packaging Inc.",
                    "sku": "SKU-CANDLE-FIG",
                    "ordered_qty": 500,
                    "received_qty": 300,
                    "defect_qty": 24,
                    "promised_lead_days": 8,
                    "actual_lead_days": 17,
                    "contract_unit_cost_usd": 5.00,
                    "actual_unit_cost_usd": 5.40,
                    "citation": "[po_0:8]",
                },
            ]
        elif trial == 1:
            # Edge: cleanly HEALTHY (list mode, negative cost creep savings, 0 defects, 0 actions).
            creep_alert_bps = 300
            otif_floor_pct = 90.0
            defect_ceiling_pct = 2.0
            po_rows = [
                {
                    "po_id": "PO-001-01",
                    "supplier_id": "SUP-PACIFIC-TEX",
                    "supplier_name": "Pacific Textiles Co.",
                    "sku": "SKU-TOTE-BLK",
                    "ordered_qty": 400,
                    "received_qty": 400,
                    "defect_qty": 0,
                    "promised_lead_days": 14,
                    "actual_lead_days": 12,
                    "contract_unit_cost_usd": 9.50,
                    "actual_unit_cost_usd": 9.00,
                    "citation": "[po_1:1]",
                },
                {
                    "po_id": "PO-001-02",
                    "supplier_id": "SUP-HARBOR-WOOD",
                    "supplier_name": "Harbor Timber Goods",
                    "sku": "SKU-MUG-CER",
                    "ordered_qty": 250,
                    "received_qty": 250,
                    "defect_qty": 0,
                    "promised_lead_days": 10,
                    "actual_lead_days": 10,
                    "contract_unit_cost_usd": 6.25,
                    "actual_unit_cost_usd": 6.25,
                    "citation": "[po_1:2]",
                },
            ]
        elif trial == 2:
            # Edge: cleanly COST_CREEP_ALERT ("purchase_orders" wrapper key, 100% OTIF, 0% defect).
            creep_alert_bps = 300
            otif_floor_pct = 90.0
            defect_ceiling_pct = 2.0
            po_rows = [
                {
                    "po_id": "PO-002-01",
                    "supplier_id": "SUP-APEX-CER",
                    "supplier_name": "Apex Ceramics Ltd.",
                    "sku": "SKU-MUG-CER",
                    "ordered_qty": 300,
                    "received_qty": 300,
                    "defect_qty": 0,
                    "promised_lead_days": 15,
                    "actual_lead_days": 14,
                    "contract_unit_cost_usd": 8.00,
                    "actual_unit_cost_usd": 8.56,
                    "citation": "[po_2:1]",
                },
                {
                    "po_id": "PO-002-02",
                    "supplier_id": "SUP-PACIFIC-TEX",
                    "supplier_name": "Pacific Textiles Co.",
                    "sku": "SKU-TOTE-BLK",
                    "ordered_qty": 200,
                    "received_qty": 200,
                    "defect_qty": 0,
                    "promised_lead_days": 12,
                    "actual_lead_days": 12,
                    "contract_unit_cost_usd": 11.00,
                    "actual_unit_cost_usd": 10.75,
                    "citation": "[po_2:2]",
                },
            ]
        elif trial == 3:
            # Edge: 0-received non-delivery, $0 contract cost, 100% defect lot, cent-key inputs,
            # fractional lead days.
            creep_alert_bps = 250
            otif_floor_pct = 85.0
            defect_ceiling_pct = 2.5
            cents_cost_trials += 1
            po_rows = [
                {
                    "po_id": "PO-003-01",
                    "supplier_id": "SUP-VALLEY-PACK",
                    "supplier_name": "Valley Packaging Inc.",
                    "sku": "SKU-TOTE-BLK",
                    "ordered_qty": 150,
                    "received_qty": 0,
                    "defect_qty": 0,
                    "promised_lead_days": 10.5,
                    "actual_lead_days": 20.0,
                    "contract_unit_cost_cents": 450,
                    "actual_unit_cost_cents": 495,
                    "citation": "[po_3:1]",
                },
                {
                    "po_id": "PO-003-02",
                    "supplier_id": "SUP-APEX-CER",
                    "supplier_name": "Apex Ceramics Ltd.",
                    "sku": "SKU-MUG-CER",
                    "ordered_qty": 80,
                    "received_qty": 80,
                    "defect_qty": 0,
                    "promised_lead_days": 10.5,
                    "actual_lead_days": 10.5,
                    "contract_unit_cost_cents": 0,
                    "actual_unit_cost_cents": 250,
                    "citation": "[po_3:2]",
                },
                {
                    "po_id": "PO-003-03",
                    "supplier_id": "SUP-NOVA-ROAST",
                    "supplier_name": "Nova Specialty Roasters",
                    "sku": "SKU-COFFEE-12OZ",
                    "ordered_qty": 50,
                    "received_qty": 50,
                    "defect_qty": 50,
                    "promised_lead_days": 6,
                    "actual_lead_days": 6,
                    "contract_unit_cost_cents": 777,
                    "actual_unit_cost_cents": 777,
                    "citation": "[po_3:3]",
                },
            ]
        elif trial == 4:
            # Edge: minimal 1-PO, 1-supplier trial with odd-cent unit costs.
            creep_alert_bps = 0
            otif_floor_pct = 90.0
            defect_ceiling_pct = 1.0
            po_rows = [
                {
                    "po_id": "PO-004-01",
                    "supplier_id": "SUP-PACIFIC-TEX",
                    "supplier_name": "Pacific Textiles Co.",
                    "sku": "SKU-HOODIE-M",
                    "ordered_qty": 73,
                    "received_qty": 73,
                    "defect_qty": 0,
                    "promised_lead_days": 11,
                    "actual_lead_days": 11,
                    "contract_unit_cost_usd": 13.37,
                    "actual_unit_cost_usd": 13.37,
                    "citation": "[po_4:1]",
                }
            ]
        else:
            n_pos = rng.randint(1, 20)
            n_suppliers = rng.randint(1, min(6, n_pos))
            chosen_suppliers = list(rng.sample(_SUPPLIER_CATALOG, k=n_suppliers))
            creep_alert_bps = rng.choice([0, 100, 200, 300, 500, 750])
            otif_floor_pct = round(rng.uniform(60.0, 98.0), 1)
            defect_ceiling_pct = round(rng.uniform(0.5, 8.0), 1)
            use_cents_costs = trial % 11 == 3
            if use_cents_costs:
                cents_cost_trials += 1

            for p_idx in range(n_pos):
                sup_id, sup_name = (
                    chosen_suppliers[p_idx]
                    if p_idx < n_suppliers
                    else rng.choice(chosen_suppliers)
                )
                sku_code, _ = rng.choice(_BUDGET_SKUS)
                ordered_qty = rng.randint(10, 1_500)
                promised_days = rng.randint(3, 35)
                contract_c = rng.randint(200, 8_500)  # $2.00 .. $85.00

                if trial % 5 == 0 and p_idx == 0:
                    # Guarantee positive received_qty & interior cost-creep band so +$1.00 bump
                    # exercises both exact +received_qty*100c spend delta and score slope.
                    received_qty = ordered_qty
                    defect_qty = rng.randint(0, max(1, received_qty // 40))
                    actual_days = promised_days
                    contract_c = rng.randint(800, 2_500)
                    actual_c = contract_c + rng.randint(0, max(1, contract_c // 25))
                else:
                    archetype = (trial + p_idx) % 6
                    if archetype == 0:
                        # Clean partner lot (on-time, in-full, zero defects, contract held)
                        received_qty = ordered_qty
                        defect_qty = 0
                        actual_days = rng.randint(max(0, promised_days - 3), promised_days)
                        actual_c = contract_c
                    elif archetype == 1:
                        # Supplier savings lot (negative cost creep!)
                        received_qty = ordered_qty
                        defect_qty = 0 if rng.random() < 0.7 else rng.randint(1, max(1, ordered_qty // 50))
                        actual_days = rng.randint(max(0, promised_days - 2), promised_days)
                        actual_c = max(50, contract_c - rng.randint(5, max(6, contract_c // 6)))
                    elif archetype == 2:
                        # Silent cost-creep lot (+1% .. +18% overcharge)
                        received_qty = ordered_qty
                        defect_qty = rng.randint(0, max(1, ordered_qty // 40))
                        actual_days = rng.randint(max(0, promised_days - 1), promised_days + 2)
                        actual_c = contract_c + rng.randint(10, max(15, int(contract_c * 0.18)))
                    elif archetype == 3:
                        # Late & short-fill lot (with occasional 0-received non-delivery)
                        if rng.random() < 0.08:
                            received_qty = 0
                            defect_qty = 0
                        else:
                            received_qty = rng.randint(1, max(1, ordered_qty - 1))
                            defect_qty = rng.randint(0, max(1, received_qty // 15))
                        actual_days = promised_days + rng.randint(1, 18)
                        actual_c = contract_c + rng.randint(-contract_c // 15, contract_c // 10)
                        actual_c = max(1, actual_c)
                    elif archetype == 4:
                        # Elevated defect lot (3% .. 25% defective)
                        received_qty = ordered_qty
                        lo_def = max(1, int(received_qty * 0.03))
                        hi_def = max(lo_def, min(received_qty, int(received_qty * 0.25)))
                        defect_qty = rng.randint(lo_def, hi_def)
                        actual_days = rng.randint(max(0, promised_days - 1), promised_days + 4)
                        actual_c = max(1, contract_c + rng.randint(-50, 150))
                    else:
                        # Over-shipment or mixed random lot
                        received_qty = rng.randint(ordered_qty, ordered_qty + max(5, ordered_qty // 8))
                        defect_qty = rng.randint(0, min(received_qty, max(1, received_qty // 20)))
                        actual_days = rng.randint(max(0, promised_days - 2), promised_days + 8)
                        actual_c = max(1, contract_c + rng.randint(-contract_c // 8, contract_c // 8))

                assert 0 <= defect_qty <= received_qty
                po_row: dict[str, Any] = {
                    "po_id": f"PO-{trial:03d}-{p_idx + 1:02d}",
                    "supplier_id": sup_id,
                    "supplier_name": sup_name,
                    "sku": sku_code,
                    "ordered_qty": ordered_qty,
                    "received_qty": received_qty,
                    "defect_qty": defect_qty,
                    "promised_lead_days": promised_days,
                    "actual_lead_days": actual_days,
                    "citation": f"[po_{trial}:{p_idx + 1}]",
                }
                if use_cents_costs:
                    po_row["contract_unit_cost_cents"] = contract_c
                    po_row["actual_unit_cost_cents"] = actual_c
                else:
                    po_row["contract_unit_cost_usd"] = _cents_to_usd(contract_c)
                    po_row["actual_unit_cost_usd"] = _cents_to_usd(actual_c)
                po_rows.append(po_row)

        payload: dict[str, Any] | list[dict[str, Any]]
        if use_wrapper:
            wrapper_dict_trials += 1
            if wrapper_key == "purchase_orders":
                purchase_orders_key_trials += 1
            payload = {
                "shop": f"Procurement Shop #{trial}",
                wrapper_key: po_rows,
            }
        else:
            list_mode_trials += 1
            payload = po_rows

        payload_snap = copy.deepcopy(payload)
        report = audit_supplier_scorecards(
            payload,
            creep_alert_bps=creep_alert_bps,
            otif_floor_pct=otif_floor_pct,
            defect_ceiling_pct=defect_ceiling_pct,
            shop=f"Procurement Shop #{trial}",
        )

        # 1) Strict copy.deepcopy non-mutation of inputs.
        assert payload == payload_snap
        assert report["schema_version"] == SUPPLIER_SCHEMA_VERSION
        assert report["status"] in SUPPLIER_AUDIT_STATUSES
        assert report["score_weights"] == SCORE_WEIGHTS
        assert sum(SCORE_WEIGHTS.values()) == 100
        assert report["deterministic"] is True
        assert report["offline"] is True
        assert report["free"] is True
        seen_statuses.add(str(report["status"]))

        if trial == 1:
            assert report["status"] == "HEALTHY"
            assert len(report["action_queue"]) == 0
        elif trial == 2:
            assert report["status"] == "COST_CREEP_ALERT"

        audited_pos = report["audited_pos"]
        suppliers = report["suppliers"]
        by_verdict = report["by_verdict"]
        by_grade = report["by_grade"]
        actions = report["action_queue"]

        assert int(report["po_count"]) == len(audited_pos) == len(po_rows)
        assert int(report["supplier_count"]) == len(suppliers) >= 1
        assert tuple(by_verdict.keys()) == SUPPLIER_VERDICTS
        assert tuple(by_grade.keys()) == SUPPLIER_GRADES

        # 2) Exact 0c cost-creep & defect-loss conservation.
        assert report["creep_conservation_verified"] is True
        assert int(report["creep_conservation_residual_cents"]) == 0

        total_contract_c = int(report["total_contract_spend_cents"])
        total_actual_c = int(report["total_actual_spend_cents"])
        total_net_creep_c = int(report["total_net_cost_creep_cents"])
        total_overcharge_c = int(report["total_overcharge_cents"])
        total_savings_c = int(report["total_savings_cents"])
        total_defect_loss_c = int(report["total_defect_loss_cents"])
        total_recoverable_c = int(report["total_recoverable_cents"])

        assert total_net_creep_c == total_actual_c - total_contract_c
        assert total_overcharge_c - total_savings_c == total_net_creep_c
        assert total_recoverable_c == total_overcharge_c + total_defect_loss_c

        po_contract_sum = 0
        po_actual_sum = 0
        po_creep_sum = 0
        po_over_sum = 0
        po_sav_sum = 0
        po_def_sum = 0
        po_rec_sum = 0

        for po in audited_pos:
            o_qty = int(po["ordered_qty"])
            r_qty = int(po["received_qty"])
            d_qty = int(po["defect_qty"])
            c_unit = int(po["contract_unit_cost_cents"])
            a_unit = int(po["actual_unit_cost_cents"])
            c_tot = int(po["contract_total_cents"])
            a_tot = int(po["actual_total_cents"])
            creep_c = int(po["cost_creep_cents"])
            over_c = int(po["overcharge_cents"])
            sav_c = int(po["savings_cents"])
            def_c = int(po["defect_loss_cents"])
            rec_c = int(po["recoverable_cents"])

            assert 0 <= d_qty <= r_qty
            assert c_tot == r_qty * c_unit
            assert a_tot == r_qty * a_unit
            assert creep_c == a_tot - c_tot
            assert over_c == max(0, creep_c)
            assert sav_c == max(0, -creep_c)
            assert def_c == d_qty * a_unit
            assert rec_c == over_c + def_c
            assert int(po["short_qty"]) == max(0, o_qty - r_qty)
            assert bool(po["otif"]) is (bool(po["on_time"]) and bool(po["in_full"]))

            if creep_c < 0:
                negative_creep_pos += 1
            if d_qty == 0:
                zero_defect_pos += 1
            if not po["on_time"]:
                late_pos += 1
            if not po["in_full"]:
                short_fill_pos += 1
            if r_qty == 0:
                zero_received_pos += 1

            po_contract_sum += c_tot
            po_actual_sum += a_tot
            po_creep_sum += creep_c
            po_over_sum += over_c
            po_sav_sum += sav_c
            po_def_sum += def_c
            po_rec_sum += rec_c

        assert po_contract_sum == total_contract_c
        assert po_actual_sum == total_actual_c
        assert po_creep_sum == total_net_creep_c
        assert po_over_sum == total_overcharge_c
        assert po_sav_sum == total_savings_c
        assert po_def_sum == total_defect_loss_c
        assert po_rec_sum == total_recoverable_c

        # 3) Exact 100-pt scorecard component conservation & supplier rollups.
        assert report["score_conservation_verified"] is True

        sup_contract_sum = 0
        sup_actual_sum = 0
        sup_creep_sum = 0
        sup_over_sum = 0
        sup_sav_sum = 0
        sup_def_sum = 0
        sup_rec_sum = 0

        for sup in suppliers:
            cpts = sup["component_pts"]
            score = int(sup["score"])
            grade = str(sup["grade"])
            verdict = str(sup["verdict"])

            assert set(cpts.keys()) == set(SCORE_WEIGHTS.keys())
            for comp_key, max_w in SCORE_WEIGHTS.items():
                assert 0 <= int(cpts[comp_key]) <= max_w
            assert int(cpts["otif"]) == int(sup["otif_pts"])
            assert int(cpts["fill_rate"]) == int(sup["fill_rate_pts"])
            assert int(cpts["quality"]) == int(sup["quality_pts"])
            assert int(cpts["cost_discipline"]) == int(sup["cost_discipline_pts"])
            assert sum(int(v) for v in cpts.values()) == score
            assert 0 <= score <= 100

            assert grade in SUPPLIER_GRADES
            expected_grade = (
                "A"
                if score >= 90
                else ("B" if score >= 80 else ("C" if score >= 70 else ("D" if score >= 60 else "F")))
            )
            assert grade == expected_grade
            assert verdict in SUPPLIER_VERDICTS
            seen_grades.add(grade)
            seen_verdicts.add(verdict)

            s_contract = int(sup["total_contract_spend_cents"])
            s_actual = int(sup["total_actual_spend_cents"])
            s_creep = int(sup["net_cost_creep_cents"])
            s_over = int(sup["total_overcharge_cents"])
            s_sav = int(sup["total_savings_cents"])
            s_def = int(sup["total_defect_loss_cents"])
            s_rec = int(sup["recoverable_cents"])

            assert s_creep == s_actual - s_contract == s_over - s_sav
            assert s_rec == s_over + s_def

            sup_contract_sum += s_contract
            sup_actual_sum += s_actual
            sup_creep_sum += s_creep
            sup_over_sum += s_over
            sup_sav_sum += s_sav
            sup_def_sum += s_def
            sup_rec_sum += s_rec

        assert sup_contract_sum == total_contract_c
        assert sup_actual_sum == total_actual_c
        assert sup_creep_sum == total_net_creep_c
        assert sup_over_sum == total_overcharge_c
        assert sup_sav_sum == total_savings_c
        assert sup_def_sum == total_defect_loss_c
        assert sup_rec_sum == total_recoverable_c

        # Verdict & grade rollups conservation
        assert sum(int(v["supplier_count"]) for v in by_verdict.values()) == len(suppliers)
        assert sum(int(v["po_count"]) for v in by_verdict.values()) == len(audited_pos)
        assert sum(int(v["total_contract_spend_cents"]) for v in by_verdict.values()) == total_contract_c
        assert sum(int(v["total_actual_spend_cents"]) for v in by_verdict.values()) == total_actual_c
        assert sum(int(v["net_cost_creep_cents"]) for v in by_verdict.values()) == total_net_creep_c
        assert sum(int(v["total_overcharge_cents"]) for v in by_verdict.values()) == total_overcharge_c
        assert sum(int(v["total_defect_loss_cents"]) for v in by_verdict.values()) == total_defect_loss_c
        assert sum(int(v["recoverable_cents"]) for v in by_verdict.values()) == total_recoverable_c
        assert sum(int(v) for v in by_grade.values()) == len(suppliers)

        # Action queue priority & deterministic descending recoverable sort
        prev_action_key: tuple[int, int, str] | None = None
        for rank, act in enumerate(actions, start=1):
            assert int(act["priority"]) == rank
            cur_key = (-int(act["recoverable_cents"]), int(act["score"]), str(act["supplier_id"]))
            if prev_action_key is not None:
                assert cur_key >= prev_action_key
            prev_action_key = cur_key

        for pct_key in (
            "portfolio_on_time_pct",
            "portfolio_in_full_pct",
            "portfolio_otif_pct",
            "portfolio_fill_rate_pct",
            "portfolio_defect_rate_pct",
            "avg_supplier_score",
            "portfolio_cost_creep_pct",
        ):
            assert math.isfinite(float(report[pct_key]))

        # 4) Cost-Creep Monotonicity (sampled every 5th trial, 28/28 samples):
        #    raising one PO's actual_unit_cost by +$1.00 increases total_actual_spend_cents
        #    and total_net_cost_creep_cents by exact +received_qty * 100c, and monotonically
        #    lowers or preserves that supplier's cost_discipline_pts & overall score.
        if trial % 5 == 0:
            monotonicity_samples += 1
            target_idx = next(idx for idx, po in enumerate(audited_pos) if int(po["received_qty"]) > 0)
            target_po_out = audited_pos[target_idx]
            target_sup_id = str(target_po_out["supplier_id"])
            target_recv_qty = int(target_po_out["received_qty"])
            target_def_qty = int(target_po_out["defect_qty"])
            base_unit_c = int(target_po_out["actual_unit_cost_cents"])
            expected_spend_delta_c = target_recv_qty * 100
            expected_defect_delta_c = target_def_qty * 100

            bumped_payload = copy.deepcopy(payload)
            bumped_rows = (
                bumped_payload[wrapper_key] if isinstance(bumped_payload, dict) else bumped_payload
            )
            bumped_po_row = bumped_rows[target_idx]
            if "actual_unit_cost_usd" in bumped_po_row:
                bumped_po_row["actual_unit_cost_usd"] = _cents_to_usd(base_unit_c + 100)
            else:
                bumped_po_row["actual_unit_cost_cents"] = base_unit_c + 100
            bumped_snap = copy.deepcopy(bumped_payload)

            bumped = audit_supplier_scorecards(
                bumped_payload,
                creep_alert_bps=creep_alert_bps,
                otif_floor_pct=otif_floor_pct,
                defect_ceiling_pct=defect_ceiling_pct,
                shop=f"Procurement Shop #{trial}",
            )
            assert bumped_payload == bumped_snap
            assert bumped["creep_conservation_verified"] is True
            assert bumped["score_conservation_verified"] is True

            assert int(bumped["total_contract_spend_cents"]) == total_contract_c
            assert int(bumped["total_actual_spend_cents"]) == total_actual_c + expected_spend_delta_c
            assert int(bumped["total_net_cost_creep_cents"]) == total_net_creep_c + expected_spend_delta_c
            assert int(bumped["total_defect_loss_cents"]) == total_defect_loss_c + expected_defect_delta_c
            assert int(bumped["total_overcharge_cents"]) >= total_overcharge_c
            assert int(bumped["total_savings_cents"]) <= total_savings_c
            assert int(bumped["total_recoverable_cents"]) >= total_recoverable_c
            if expected_spend_delta_c > 0:
                strict_spend_increases += 1

            base_by_id = {str(s["supplier_id"]): s for s in suppliers}
            bumped_by_id = {str(s["supplier_id"]): s for s in bumped["suppliers"]}
            assert set(base_by_id.keys()) == set(bumped_by_id.keys())

            base_sup = base_by_id[target_sup_id]
            bumped_sup = bumped_by_id[target_sup_id]
            assert int(bumped_sup["total_contract_spend_cents"]) == int(
                base_sup["total_contract_spend_cents"]
            )
            assert int(bumped_sup["total_actual_spend_cents"]) == (
                int(base_sup["total_actual_spend_cents"]) + expected_spend_delta_c
            )
            assert int(bumped_sup["net_cost_creep_cents"]) == (
                int(base_sup["net_cost_creep_cents"]) + expected_spend_delta_c
            )
            assert int(bumped_sup["cost_creep_bps"]) >= int(base_sup["cost_creep_bps"])
            assert int(bumped_sup["otif_pts"]) == int(base_sup["otif_pts"])
            assert int(bumped_sup["fill_rate_pts"]) == int(base_sup["fill_rate_pts"])
            assert int(bumped_sup["quality_pts"]) == int(base_sup["quality_pts"])
            assert int(bumped_sup["cost_discipline_pts"]) <= int(base_sup["cost_discipline_pts"])
            assert int(bumped_sup["score"]) <= int(base_sup["score"])
            assert int(base_sup["score"]) - int(bumped_sup["score"]) == (
                int(base_sup["cost_discipline_pts"]) - int(bumped_sup["cost_discipline_pts"])
            )
            if int(bumped_sup["score"]) < int(base_sup["score"]):
                strict_score_drops += 1

            for other_id, other_base in base_by_id.items():
                if other_id != target_sup_id:
                    assert bumped_by_id[other_id] == other_base

    assert seen_grades == set(SUPPLIER_GRADES)
    assert seen_verdicts == set(SUPPLIER_VERDICTS)
    assert {"HEALTHY", "COST_CREEP_ALERT", "SUPPLY_RISK_ALERT"} <= seen_statuses
    assert wrapper_dict_trials == 70
    assert list_mode_trials == 70
    assert purchase_orders_key_trials >= 30
    assert cents_cost_trials >= 10
    assert negative_creep_pos >= 100
    assert zero_defect_pos >= 100
    assert late_pos >= 100
    assert short_fill_pos >= 100
    assert zero_received_pos >= 1
    assert monotonicity_samples == 28
    assert strict_spend_increases == 28
    assert strict_score_drops >= 15


# ---------------------------------------------------------------------------
# 15. Employer Payroll Burden, Wage Caps & Marginal Commissions (140 trials)
# ---------------------------------------------------------------------------


def test_payroll_burden_conservation_wage_caps_and_marginal_brackets_140_trials() -> None:
    rng = random.Random(20260916)

    ss_cap_c = int(EMPLOYER_TAX_DEFAULTS["fica_ss_wage_cap_cents"])
    futa_cap_c = int(EMPLOYER_TAX_DEFAULTS["futa_suta_wage_cap_cents"])
    ss_rate_pct = Decimal(EMPLOYER_TAX_DEFAULTS["fica_ss_rate_pct"])
    medicare_rate_pct = Decimal(EMPLOYER_TAX_DEFAULTS["fica_medicare_rate_pct"])
    futa_rate_pct = Decimal(EMPLOYER_TAX_DEFAULTS["futa_suta_rate_pct"])
    wc_rate_pct = Decimal(EMPLOYER_TAX_DEFAULTS["workers_comp_rate_pct"])

    assert ss_cap_c == 16_860_000
    assert futa_cap_c == 700_000
    assert ss_rate_pct == Decimal("6.2")
    assert futa_rate_pct == Decimal("3.4")
    assert len(DEFAULT_COMMISSION_TIERS) == 3

    seen_statuses: set[str] = set()
    seen_departments: set[str] = set()
    wrapper_dict_trials = 0
    list_mode_trials = 0
    roster_key_trials = 0
    cents_input_trials = 0
    zero_revenue_trials = 0
    zero_direct_labor_trials = 0
    zero_fte_trials = 0

    zero_sales_emps = 0
    tier1_emps = 0
    tier2_emps = 0
    tier3_emps = 0
    tier3_over_120k_emps = 0
    clawback_exceeds_sales_emps = 0

    below_futa_emps = 0
    partial_futa_cap_emps = 0
    over_futa_cap_emps = 0
    partial_ss_cap_emps = 0
    over_ss_cap_emps = 0

    continuity_samples = 0
    boundary_25k_samples = 0
    boundary_75k_samples = 0
    strict_comm_increases = 0
    strict_clawback_decreases = 0

    def _round_half_up_pct(amount_cents: int, rate_pct: Decimal) -> int:
        if amount_cents <= 0 or rate_pct <= 0:
            return 0
        return int(((Decimal(amount_cents) * rate_pct) / _HUNDRED).quantize(_ONE, rounding=ROUND_HALF_UP))

    for trial in range(140):
        use_wrapper = trial % 2 == 0
        wrapper_key = "roster" if trial % 4 == 2 else "employees"
        use_cents_fields = trial == 3 or (trial >= 5 and trial % 11 == 3)
        if use_cents_fields:
            cents_input_trials += 1

        emp_rows: list[dict[str, Any]] = []

        if trial == 0:
            # Edge showcase (also continuity sample #1): spans $0, Tier 1, exact $25k & $75k
            # boundaries, Tier 3 ($125k), clawback > sales, partial/full FUTA & SS caps,
            # exact ROUND_HALF_UP half-cent SS cap remainder (750c -> 46.5c -> 47c), direct/indirect.
            net_rev_c = 25_000_000
            gp_c = 15_500_000
            emp_rows = [
                {
                    # Target for +$1.00 sales bump: $24,999.50 net -> crosses $25k boundary cleanly!
                    "employee_id": "EMP-000-01",
                    "name": "Boundary AE 25k",
                    "role": "Wholesale Account Exec",
                    "department": "SALES",
                    "fte": 1.0,
                    "is_direct_labor": False,
                    "base_pay_usd": 4_800.00,
                    "overtime_pay_usd": 0.0,
                    "gross_sales_usd": 25_999.50,
                    "refund_clawback_usd": 1_000.00,
                    "benefits_match_usd": 550.00,
                    "ytd_wages_prior_usd": 82_000.00,
                    "citation": "[pay_0:1]",
                },
                {
                    # Exact $74,999.50 net sales right at Tier 2 -> Tier 3 boundary
                    "employee_id": "EMP-000-02",
                    "name": "Boundary AE 75k",
                    "role": "Wholesale Account Exec",
                    "department": "SALES",
                    "fte": 1.0,
                    "is_direct_labor": False,
                    "base_pay_usd": 5_200.00,
                    "overtime_pay_usd": 0.0,
                    "gross_sales_usd": 79_999.50,
                    "refund_clawback_usd": 5_000.00,
                    "benefits_match_usd": 600.00,
                    "ytd_wages_prior_usd": 165_000.00,  # Partial SS cap!
                    "citation": "[pay_0:2]",
                },
                {
                    # Tier 3 > $120k sales + already above $168,600 SS cap
                    "employee_id": "EMP-000-03",
                    "name": "Enterprise Closer",
                    "role": "Wholesale Account Exec",
                    "department": "SALES",
                    "fte": 1.0,
                    "is_direct_labor": False,
                    "base_pay_usd": 6_500.00,
                    "overtime_pay_usd": 0.0,
                    "gross_sales_usd": 132_000.00,
                    "refund_clawback_usd": 7_000.00,
                    "benefits_match_usd": 750.00,
                    "ytd_wages_prior_usd": 185_000.00,  # Fully exempt over SS cap
                    "citation": "[pay_0:3]",
                },
                {
                    # Tier 1 sales + clawback exceeds gross sales -> $0 net sales
                    "employee_id": "EMP-000-04",
                    "name": "Clawback Rep",
                    "role": "DTC Growth Lead",
                    "department": "MARKETING",
                    "fte": 1.0,
                    "is_direct_labor": False,
                    "base_pay_usd": 4_500.00,
                    "overtime_pay_usd": 0.0,
                    "gross_sales_usd": 12_000.00,
                    "refund_clawback_usd": 15_500.00,
                    "benefits_match_usd": 450.00,
                    "ytd_wages_prior_usd": 6_200.00,  # Partial FUTA cap!
                    "citation": "[pay_0:4]",
                },
                {
                    # Exact half-cent SS cap remainder: 168,600.00 - 168,592.50 = 7.50 (750c * 6.2% = 46.5c -> 47c)
                    "employee_id": "EMP-000-05",
                    "name": "Half-Cent Cap Exec",
                    "role": "Operations Lead",
                    "department": "OPERATIONS",
                    "fte": 1.0,
                    "is_direct_labor": False,
                    "base_pay_usd": 8_000.00,
                    "overtime_pay_usd": 0.0,
                    "gross_sales_usd": 0.0,
                    "refund_clawback_usd": 0.0,
                    "benefits_match_usd": 800.00,
                    "ytd_wages_prior_usd": 168_592.50,
                    "citation": "[pay_0:5]",
                },
                {
                    # Direct labor warehouse packer with OT + below FUTA cap
                    "employee_id": "EMP-000-06",
                    "name": "Packer One",
                    "role": "Warehouse Packer",
                    "department": "FULFILLMENT",
                    "fte": 1.0,
                    "is_direct_labor": True,
                    "base_pay_usd": 3_400.00,
                    "overtime_pay_usd": 650.00,
                    "gross_sales_usd": 0.0,
                    "refund_clawback_usd": 0.0,
                    "benefits_match_usd": 350.00,
                    "ytd_wages_prior_usd": 1_500.00,
                    "citation": "[pay_0:6]",
                },
                {
                    # Part-time support specialist, Tier 1 small referral sales
                    "employee_id": "EMP-000-07",
                    "name": "Support PT",
                    "role": "CX Specialist",
                    "department": "SUPPORT",
                    "fte": 0.5,
                    "is_direct_labor": False,
                    "base_pay_usd": 2_100.00,
                    "overtime_pay_usd": 120.00,
                    "gross_sales_usd": 14_500.00,
                    "refund_clawback_usd": 500.00,
                    "benefits_match_usd": 150.00,
                    "ytd_wages_prior_usd": 0.0,
                    "citation": "[pay_0:7]",
                },
            ]
        elif trial == 1:
            # Edge: zero revenue & zero direct labor (flat-list mode)
            net_rev_c = 0
            gp_c = 0
            emp_rows = [
                {
                    "employee_id": "EMP-001-01",
                    "name": "Ops Founder",
                    "role": "Operations Lead",
                    "department": "OPERATIONS",
                    "fte": 1.0,
                    "is_direct_labor": False,
                    "base_pay_usd": 7_500.00,
                    "overtime_pay_usd": 0.0,
                    "gross_sales_usd": 0.0,
                    "refund_clawback_usd": 0.0,
                    "benefits_match_usd": 600.00,
                    "ytd_wages_prior_usd": 45_000.00,
                    "citation": "[pay_1:1]",
                },
                {
                    "employee_id": "EMP-001-02",
                    "name": "Finance Lead",
                    "role": "Controller",
                    "department": "FINANCE",
                    "fte": 0.5,
                    "is_direct_labor": False,
                    "base_pay_usd": 4_200.00,
                    "overtime_pay_usd": 0.0,
                    "gross_sales_usd": 0.0,
                    "refund_clawback_usd": 0.0,
                    "benefits_match_usd": 300.00,
                    "ytd_wages_prior_usd": 5_000.00,
                    "citation": "[pay_1:2]",
                },
            ]
        elif trial == 2:
            # Edge: LABOR_RATIO_ALERT (>25% rev), "roster" wrapper key, all-direct labor, negative GP
            net_rev_c = 3_000_000
            gp_c = -450_000
            emp_rows = [
                {
                    "employee_id": "EMP-002-01",
                    "name": "Direct Packer A",
                    "role": "Warehouse Packer",
                    "department": "FULFILLMENT",
                    "fte": 1.0,
                    "is_direct_labor": True,
                    "base_pay_usd": 4_200.00,
                    "overtime_pay_usd": 980.00,
                    "gross_sales_usd": 0.0,
                    "refund_clawback_usd": 0.0,
                    "benefits_match_usd": 450.00,
                    "ytd_wages_prior_usd": 38_000.00,
                    "citation": "[pay_2:1]",
                },
                {
                    "employee_id": "EMP-002-02",
                    "name": "Direct Packer B",
                    "role": "Warehouse Packer",
                    "department": "FULFILLMENT",
                    "fte": 1.0,
                    "is_direct_labor": True,
                    "base_pay_usd": 3_900.00,
                    "overtime_pay_usd": 750.00,
                    "gross_sales_usd": 0.0,
                    "refund_clawback_usd": 0.0,
                    "benefits_match_usd": 400.00,
                    "ytd_wages_prior_usd": 6_500.00,
                    "citation": "[pay_2:2]",
                },
            ]
        elif trial == 3:
            # Edge: 0.0 FTE + $0 pay employee + _cents input fields (flat-list mode)
            net_rev_c = 8_000_000
            gp_c = 4_800_000
            emp_rows = [
                {
                    "employee_id": "EMP-003-01",
                    "name": "Zero Pay Leave",
                    "role": "Commerce Engineer",
                    "department": "ENGINEERING",
                    "fte": 0.0,
                    "is_direct_labor": False,
                    "base_pay_cents": 0,
                    "overtime_pay_cents": 0,
                    "gross_sales_cents": 0,
                    "refund_clawback_cents": 0,
                    "benefits_match_cents": 0,
                    "ytd_wages_prior_cents": 0,
                    "citation": "[pay_3:1]",
                },
                {
                    "employee_id": "EMP-003-02",
                    "name": "Commission Only",
                    "role": "Wholesale Account Exec",
                    "department": "SALES",
                    "fte": 0.0,
                    "is_direct_labor": False,
                    "base_pay_cents": 0,
                    "overtime_pay_cents": 0,
                    "gross_sales_cents": 8_500_000,
                    "refund_clawback_cents": 250_000,
                    "benefits_match_cents": 0,
                    "ytd_wages_prior_cents": 16_800_000,
                    "citation": "[pay_3:2]",
                },
            ]
        elif trial == 4:
            # Edge: 1-employee minimal roster, HEALTHY, $125k Tier 3 sales
            net_rev_c = 20_000_000
            gp_c = 13_000_000
            emp_rows = [
                {
                    "employee_id": "EMP-004-01",
                    "name": "Solo Closer",
                    "role": "Wholesale Account Exec",
                    "department": "SALES",
                    "fte": 1.0,
                    "is_direct_labor": True,
                    "base_pay_usd": 5_000.00,
                    "overtime_pay_usd": 0.0,
                    "gross_sales_usd": 125_000.00,
                    "refund_clawback_usd": 2_500.00,
                    "benefits_match_usd": 500.00,
                    "ytd_wages_prior_usd": 110_000.00,
                    "citation": "[pay_4:1]",
                }
            ]
        else:
            n_emps = rng.randint(1, 12)
            est_loaded_c = 0
            for e_idx in range(n_emps):
                dept = rng.choice(_PAYROLL_DEPARTMENTS)
                role = _PAYROLL_ROLES[dept]
                fte = rng.choice([0.25, 0.5, 0.75, 1.0, 1.0, 1.0])
                if trial % 17 == 1:
                    is_direct = False
                elif trial % 17 == 2:
                    is_direct = True
                else:
                    is_direct = dept == "FULFILLMENT" or rng.random() < 0.28

                base_c = rng.randint(150_000, 1_400_000)  # $1,500 .. $14,000
                ot_c = rng.randint(0, 250_000) if rng.random() < 0.40 else 0
                ben_c = rng.randint(0, 140_000)

                # Commission sales & refund clawbacks spanning all 3 marginal brackets
                if trial % 5 == 0 and e_idx == 0:
                    # Guarantee active commissioned employee for continuity & clawback checks,
                    # explicitly stressing $25k and $75k bracket boundaries!
                    sample_slot = (trial // 5) % 4
                    claw_c = rng.randint(0, 600_000)
                    if sample_slot == 0:
                        net_target_c = 2_499_950  # $24,999.50 -> +$1.00 crosses $25,000!
                    elif sample_slot == 1:
                        net_target_c = 7_499_950  # $74,999.50 -> +$1.00 crosses $75,000!
                    elif sample_slot == 2:
                        net_target_c = rng.randint(200_000, 7_000_000)
                    else:
                        net_target_c = rng.randint(8_000_000, 15_000_000)  # Tier 3 ($80k..$150k)
                    sales_c = net_target_c + claw_c
                else:
                    sales_mode = (trial + e_idx) % 6
                    if sales_mode == 0:
                        sales_c = 0
                        claw_c = 0
                    elif sales_mode == 1:
                        # Tier 1 ($0..$25k)
                        sales_c = rng.randint(10_000, 2_500_000)
                        claw_c = rng.randint(0, sales_c // 2) if rng.random() < 0.6 else 0
                    elif sales_mode == 2:
                        # Tier 2 ($25k..$75k)
                        sales_c = rng.randint(2_500_100, 7_500_000)
                        claw_c = rng.randint(0, sales_c // 3)
                    elif sales_mode == 3:
                        # Tier 3 ($75k..$160k, spanning $120k+)
                        sales_c = rng.randint(7_500_100, 16_000_000)
                        claw_c = rng.randint(0, 2_000_000)
                    elif sales_mode == 4:
                        # Refund clawback exceeds gross sales -> clamped to $0 net sales
                        sales_c = rng.randint(50_000, 3_000_000)
                        claw_c = sales_c + rng.randint(1, 500_000)
                    else:
                        # Near-boundary sales around $25k or $75k
                        anchor = rng.choice([2_500_000, 7_500_000, 12_000_000])
                        sales_c = max(0, anchor + rng.randint(-50_000, 50_000))
                        claw_c = rng.randint(0, 100_000)

                # Prior YTD wages spanning below/across/above $7,000 FUTA & $168,600 SS caps
                cap_mode = (trial + e_idx) % 5
                if cap_mode == 0:
                    ytd_prior_c = rng.randint(0, 220_000)  # Below FUTA cap
                    if not (trial % 5 == 0 and e_idx == 0):
                        base_c = rng.randint(50_000, 300_000)  # $500 .. $3,000 early-year/PT
                        ot_c = rng.randint(0, 50_000) if rng.random() < 0.30 else 0
                elif cap_mode == 1:
                    ytd_prior_c = rng.randint(500_000, 699_999)  # Straddling $7k FUTA cap
                elif cap_mode == 2:
                    ytd_prior_c = rng.randint(700_000, 15_000_000)  # Between FUTA and SS caps
                elif cap_mode == 3:
                    ytd_prior_c = rng.randint(16_000_000, 16_859_999)  # Straddling $168.6k SS cap
                else:
                    ytd_prior_c = rng.randint(16_860_000, 24_000_000)  # Above SS cap

                est_loaded_c += int((base_c + ot_c + ben_c) * 1.15)

                row: dict[str, Any] = {
                    "employee_id": f"EMP-{trial:03d}-{e_idx + 1:02d}",
                    "name": f"Staff {trial}-{e_idx + 1}",
                    "role": role,
                    "department": dept,
                    "fte": fte,
                    "is_direct_labor": is_direct,
                    "citation": f"[pay_{trial}:{e_idx + 1}]",
                }
                if use_cents_fields:
                    row["base_pay_cents"] = base_c
                    row["overtime_pay_cents"] = ot_c
                    row["gross_sales_cents"] = sales_c
                    row["refund_clawback_cents"] = claw_c
                    row["benefits_match_cents"] = ben_c
                    row["ytd_wages_prior_cents"] = ytd_prior_c
                else:
                    row["base_pay_usd"] = _cents_to_usd(base_c)
                    row["overtime_pay_usd"] = _cents_to_usd(ot_c)
                    row["gross_sales_usd"] = _cents_to_usd(sales_c)
                    row["refund_clawback_usd"] = _cents_to_usd(claw_c)
                    row["benefits_match_usd"] = _cents_to_usd(ben_c)
                    row["ytd_wages_prior_usd"] = _cents_to_usd(ytd_prior_c)
                emp_rows.append(row)

            # Vary revenue regimes: zero-revenue, HEALTHY, WATCH, LABOR_RATIO_ALERT
            if trial % 13 == 1:
                net_rev_c = 0
                gp_c = 0
            else:
                rev_regime = trial % 3
                if rev_regime == 0:
                    # HEALTHY (<= 20% payroll/rev)
                    net_rev_c = max(1_000_000, int(est_loaded_c * rng.uniform(5.8, 12.0)))
                elif rev_regime == 1:
                    # WATCH (~20%..25% payroll/rev)
                    net_rev_c = max(1_000_000, int(est_loaded_c * rng.uniform(4.1, 4.9)))
                else:
                    # LABOR_RATIO_ALERT (> 25% payroll/rev)
                    net_rev_c = max(500_000, int(est_loaded_c * rng.uniform(1.6, 3.4)))
                gp_c = int(net_rev_c * rng.uniform(0.35, 0.72))

        payload: dict[str, Any] | list[dict[str, Any]]
        if use_wrapper:
            wrapper_dict_trials += 1
            if wrapper_key == "roster":
                roster_key_trials += 1
            payload = {
                "shop": f"Payroll Shop #{trial}",
                "period_label": f"2026-{(trial % 12) + 1:02d}",
                "net_revenue_usd": _cents_to_usd(net_rev_c),
                "gross_profit_usd": _cents_to_usd(gp_c),
                wrapper_key: emp_rows,
            }
            payload_snap = copy.deepcopy(payload)
            report = audit_payroll_burden(payload)
        else:
            list_mode_trials += 1
            payload = emp_rows
            payload_snap = copy.deepcopy(payload)
            report = audit_payroll_burden(
                payload,
                net_revenue_usd=_cents_to_usd(net_rev_c),
                gross_profit_usd=_cents_to_usd(gp_c),
                shop=f"Payroll Shop #{trial}",
            )

        # 1) Exact copy.deepcopy non-mutation of inputs.
        assert payload == payload_snap
        assert report["schema_version"] == PAYROLL_SCHEMA_VERSION
        assert report["status"] in PAYROLL_STATUSES
        assert report["deterministic"] is True
        assert report["offline"] is True
        assert report["free"] is True
        seen_statuses.add(str(report["status"]))

        if trial == 1:
            assert report["payroll_pct_of_revenue"] is None
            assert report["labor_efficiency_ratio"] is None
            assert report["status"] == "HEALTHY"
        elif trial == 2:
            assert report["status"] == "LABOR_RATIO_ALERT"
            assert int(report["indirect_labor_cents"]) == 0
        elif trial == 3:
            assert report["revenue_per_fte_cents"] is None
            assert report["payroll_cost_per_fte_cents"] is None

        audited_emps = report["employees"]
        by_dept = report["by_department"]
        journal = report["accrual_journal"]
        cap_events = report["tax_cap_events"]

        assert int(report["employee_count"]) == len(audited_emps) == len(emp_rows)
        assert int(report["net_revenue_cents"]) == net_rev_c
        assert int(report["gross_profit_cents"]) == gp_c

        if net_rev_c == 0:
            zero_revenue_trials += 1
            assert report["payroll_pct_of_revenue"] is None
        else:
            assert report["payroll_pct_of_revenue"] is not None
            assert math.isfinite(float(report["payroll_pct_of_revenue"]))

        if int(report["direct_labor_cents"]) == 0:
            zero_direct_labor_trials += 1
            assert report["labor_efficiency_ratio"] is None
        else:
            assert report["labor_efficiency_ratio"] is not None
            assert math.isfinite(float(report["labor_efficiency_ratio"]))

        if float(report["total_fte"]) == 0.0:
            zero_fte_trials += 1
            assert report["revenue_per_fte_cents"] is None
            assert report["payroll_cost_per_fte_cents"] is None
        else:
            assert report["revenue_per_fte_cents"] is not None
            assert report["payroll_cost_per_fte_cents"] is not None
        assert math.isfinite(float(report["effective_burden_pct"]))

        # 2) Exact 0c payroll conservation across employees, tax components, direct/indirect & departments.
        assert report["payroll_conservation_verified"] is True

        tot_base_c = int(report["total_base_pay_cents"])
        tot_ot_c = int(report["total_overtime_pay_cents"])
        tot_gross_comm_c = int(report["total_gross_commission_cents"])
        tot_net_comm_c = int(report["total_net_commission_cents"])
        tot_claw_saved_c = int(report["total_clawback_saved_commission_cents"])
        tot_gross_pay_c = int(report["total_gross_pay_cents"])
        tot_ss_c = int(report["total_fica_ss_cents"])
        tot_med_c = int(report["total_fica_medicare_cents"])
        tot_futa_c = int(report["total_futa_suta_cents"])
        tot_wc_c = int(report["total_workers_comp_cents"])
        tot_emp_tax_c = int(report["total_employer_taxes_cents"])
        tot_ben_c = int(report["total_benefits_match_cents"])
        tot_burden_c = int(report["total_employer_burden_cents"])
        tot_loaded_c = int(report["total_fully_loaded_cents"])
        dir_labor_c = int(report["direct_labor_cents"])
        indir_labor_c = int(report["indirect_labor_cents"])

        assert tot_gross_pay_c == tot_base_c + tot_ot_c + tot_net_comm_c
        assert tot_claw_saved_c == tot_gross_comm_c - tot_net_comm_c
        assert tot_emp_tax_c == tot_ss_c + tot_med_c + tot_futa_c + tot_wc_c
        assert tot_burden_c == tot_emp_tax_c + tot_ben_c
        assert tot_loaded_c == tot_gross_pay_c + tot_burden_c
        assert dir_labor_c + indir_labor_c == tot_loaded_c

        # 3) Per-employee exact arithmetic & Wage-Cap Bounds verification.
        sum_base = sum_ot = sum_net_comm = sum_gross_pay = 0
        sum_ss = sum_med = sum_futa = sum_wc = sum_ben = sum_burden = sum_loaded = 0
        sum_direct = sum_indirect = 0
        expected_cap_event_count = 0

        for emp in audited_emps:
            seen_departments.add(str(emp["department"]))
            b_c = int(emp["base_pay_cents"])
            o_c = int(emp["overtime_pay_cents"])
            gs_c = int(emp["gross_sales_cents"])
            cl_c = int(emp["refund_clawback_cents"])
            net_s_c = int(emp["net_commissionable_sales_cents"])
            gc_c = int(emp["gross_commission_cents"])
            nc_c = int(emp["net_commission_cents"])
            cs_c = int(emp["clawback_saved_commission_cents"])
            gp_emp_c = int(emp["gross_pay_cents"])
            ytd_p_c = int(emp["ytd_wages_prior_cents"])
            ytd_a_c = int(emp["ytd_wages_after_cents"])
            ss_taxable_c = int(emp["fica_ss_taxable_cents"])
            ss_c = int(emp["fica_ss_cents"])
            med_c = int(emp["fica_medicare_cents"])
            futa_taxable_c = int(emp["futa_suta_taxable_cents"])
            futa_c = int(emp["futa_suta_cents"])
            wc_c = int(emp["workers_comp_cents"])
            etax_c = int(emp["employer_taxes_cents"])
            ben_emp_c = int(emp["benefits_match_cents"])
            burd_c = int(emp["employer_burden_cents"])
            load_c = int(emp["fully_loaded_cents"])

            assert net_s_c == max(0, gs_c - cl_c)
            assert nc_c == calculate_marginal_commission_cents(net_s_c)
            assert gc_c == calculate_marginal_commission_cents(gs_c)
            assert cs_c == gc_c - nc_c >= 0
            assert gp_emp_c == b_c + o_c + nc_c
            assert ytd_a_c == ytd_p_c + gp_emp_c

            # Coverage counters across brackets
            if gs_c == 0:
                zero_sales_emps += 1
            if cl_c > gs_c:
                clawback_exceeds_sales_emps += 1
                assert net_s_c == 0 and nc_c == 0
            if 0 < net_s_c <= 2_500_000:
                tier1_emps += 1
            elif 2_500_000 < net_s_c <= 7_500_000:
                tier2_emps += 1
            elif net_s_c > 7_500_000:
                tier3_emps += 1
                if net_s_c >= 12_000_000:
                    tier3_over_120k_emps += 1

            # Strict Wage-Cap Bounds for EVERY employee:
            #   fica_ss_cents <= round_half_up(max(0, 16860000 - ytd_prior) * 6.2 / 100)
            #   futa_suta_cents <= round_half_up(max(0, 700000 - ytd_prior) * 3.4 / 100)
            ss_rem_c = max(0, ss_cap_c - ytd_p_c)
            futa_rem_c = max(0, futa_cap_c - ytd_p_c)
            max_ss_c = _round_half_up_pct(ss_rem_c, ss_rate_pct)
            max_futa_c = _round_half_up_pct(futa_rem_c, futa_rate_pct)

            assert ss_taxable_c == min(gp_emp_c, ss_rem_c)
            assert 0 <= ss_c <= max_ss_c
            assert ss_c == _round_half_up_pct(ss_taxable_c, ss_rate_pct)
            if ytd_p_c >= ss_cap_c:
                assert ss_taxable_c == 0 and ss_c == 0
                if gp_emp_c > 0:
                    over_ss_cap_emps += 1
            elif gp_emp_c > ss_rem_c > 0:
                partial_ss_cap_emps += 1

            assert futa_taxable_c == min(gp_emp_c, futa_rem_c)
            assert 0 <= futa_c <= max_futa_c
            assert futa_c == _round_half_up_pct(futa_taxable_c, futa_rate_pct)
            if ytd_p_c >= futa_cap_c:
                assert futa_taxable_c == 0 and futa_c == 0
                if gp_emp_c > 0:
                    over_futa_cap_emps += 1
            elif gp_emp_c > futa_rem_c > 0:
                partial_futa_cap_emps += 1
            else:
                below_futa_emps += 1

            assert med_c == _round_half_up_pct(gp_emp_c, medicare_rate_pct)
            assert wc_c == _round_half_up_pct(gp_emp_c, wc_rate_pct)
            assert etax_c == ss_c + med_c + futa_c + wc_c
            assert burd_c == etax_c + ben_emp_c
            assert load_c == gp_emp_c + burd_c

            if emp["fica_ss_capped"]:
                expected_cap_event_count += 1
            if emp["futa_suta_capped"]:
                expected_cap_event_count += 1

            sum_base += b_c
            sum_ot += o_c
            sum_net_comm += nc_c
            sum_gross_pay += gp_emp_c
            sum_ss += ss_c
            sum_med += med_c
            sum_futa += futa_c
            sum_wc += wc_c
            sum_ben += ben_emp_c
            sum_burden += burd_c
            sum_loaded += load_c
            if emp["is_direct_labor"]:
                sum_direct += load_c
            else:
                sum_indirect += load_c

        assert sum_base == tot_base_c
        assert sum_ot == tot_ot_c
        assert sum_net_comm == tot_net_comm_c
        assert sum_gross_pay == tot_gross_pay_c
        assert sum_ss == tot_ss_c
        assert sum_med == tot_med_c
        assert sum_futa == tot_futa_c
        assert sum_wc == tot_wc_c
        assert sum_ben == tot_ben_c
        assert sum_burden == tot_burden_c
        assert sum_loaded == tot_loaded_c
        assert sum_direct == dir_labor_c
        assert sum_indirect == indir_labor_c
        assert len(cap_events) == expected_cap_event_count

        # Exact department rollup conservation & deterministic descending sort
        assert sum(int(d["employee_count"]) for d in by_dept) == len(audited_emps)
        assert sum(int(d["direct_labor_headcount"]) for d in by_dept) == int(
            report["direct_labor_headcount"]
        )
        assert sum(int(d["base_pay_cents"]) for d in by_dept) == tot_base_c
        assert sum(int(d["overtime_pay_cents"]) for d in by_dept) == tot_ot_c
        assert sum(int(d["net_commission_cents"]) for d in by_dept) == tot_net_comm_c
        assert sum(int(d["gross_pay_cents"]) for d in by_dept) == tot_gross_pay_c
        assert sum(int(d["employer_taxes_cents"]) for d in by_dept) == tot_emp_tax_c
        assert sum(int(d["benefits_match_cents"]) for d in by_dept) == tot_ben_c
        assert sum(int(d["employer_burden_cents"]) for d in by_dept) == tot_burden_c
        assert sum(int(d["fully_loaded_cents"]) for d in by_dept) == tot_loaded_c

        prev_dept_key: tuple[int, str] | None = None
        for d in by_dept:
            cur_key = (-int(d["fully_loaded_cents"]), str(d["department"]))
            if prev_dept_key is not None:
                assert cur_key >= prev_dept_key
            prev_dept_key = cur_key

        # 4) Exact balanced double-entry accrual journal
        assert report["journal_balanced"] is True
        assert journal["balanced"] is True
        assert int(journal["imbalance_cents"]) == 0
        assert int(journal["debits_cents"]) == int(journal["credits_cents"]) == tot_loaded_c
        assert int(journal["total_debits_cents"]) == int(journal["total_credits_cents"]) == tot_loaded_c
        j_entries = journal["entries"]
        assert len(j_entries) == int(journal["entry_count"])
        assert sum(int(e["debit_cents"]) for e in j_entries) == tot_loaded_c
        assert sum(int(e["credit_cents"]) for e in j_entries) == tot_loaded_c
        for entry in j_entries:
            assert str(entry["account_code"]) in PAYROLL_CHART_OF_ACCOUNTS
            assert int(entry["debit_cents"]) >= 0
            assert int(entry["credit_cents"]) >= 0

        # 5) Marginal Bracket Continuity & Clawback Monotonicity (sampled every 5th trial, 28/28):
        if trial % 5 == 0:
            continuity_samples += 1
            target_idx = 0
            base_emp = audited_emps[target_idx]
            base_sales_c = int(base_emp["gross_sales_cents"])
            base_claw_c = int(base_emp["refund_clawback_cents"])
            base_net_sales_c = int(base_emp["net_commissionable_sales_cents"])
            base_comm_c = int(base_emp["net_commission_cents"])

            if base_net_sales_c == 2_499_950:
                boundary_25k_samples += 1
            elif base_net_sales_c == 7_499_950:
                boundary_75k_samples += 1

            # 5a) +$1.00 gross_sales bump -> monotonically increases/preserves commission with jump <= 12c
            sales_payload = copy.deepcopy(payload)
            sales_rows = (
                sales_payload[wrapper_key] if isinstance(sales_payload, dict) else sales_payload
            )
            sales_target = sales_rows[target_idx]
            if "gross_sales_usd" in sales_target:
                sales_target["gross_sales_usd"] = _cents_to_usd(base_sales_c + 100)
            else:
                sales_target["gross_sales_cents"] = base_sales_c + 100
            sales_snap = copy.deepcopy(sales_payload)

            if use_wrapper:
                sales_rep = audit_payroll_burden(sales_payload)
            else:
                sales_rep = audit_payroll_burden(
                    sales_payload,
                    net_revenue_usd=_cents_to_usd(net_rev_c),
                    gross_profit_usd=_cents_to_usd(gp_c),
                    shop=f"Payroll Shop #{trial}",
                )
            assert sales_payload == sales_snap
            assert sales_rep["payroll_conservation_verified"] is True
            assert sales_rep["journal_balanced"] is True

            sales_emp = sales_rep["employees"][target_idx]
            delta_comm_c = int(sales_emp["net_commission_cents"]) - base_comm_c
            assert 0 <= delta_comm_c <= 12
            assert int(sales_emp["gross_pay_cents"]) == int(base_emp["gross_pay_cents"]) + delta_comm_c
            assert int(sales_emp["fully_loaded_cents"]) >= int(base_emp["fully_loaded_cents"])
            assert int(sales_rep["total_net_commission_cents"]) == tot_net_comm_c + delta_comm_c
            assert int(sales_rep["total_gross_pay_cents"]) == tot_gross_pay_c + delta_comm_c
            if delta_comm_c > 0:
                strict_comm_increases += 1
            for o_idx, (e_base, e_new) in enumerate(
                zip(audited_emps, sales_rep["employees"], strict=True)
            ):
                if o_idx != target_idx:
                    assert e_new == e_base

            # 5b) +refund_clawback bump -> monotonically decreases/preserves net_commission_cents
            claw_delta_c = rng.randint(10_000, 2_500_000)  # +$100 .. +$25,000
            claw_payload = copy.deepcopy(payload)
            claw_rows = (
                claw_payload[wrapper_key] if isinstance(claw_payload, dict) else claw_payload
            )
            claw_target = claw_rows[target_idx]
            if "refund_clawback_usd" in claw_target:
                claw_target["refund_clawback_usd"] = _cents_to_usd(base_claw_c + claw_delta_c)
            else:
                claw_target["refund_clawback_cents"] = base_claw_c + claw_delta_c
            claw_snap = copy.deepcopy(claw_payload)

            if use_wrapper:
                claw_rep = audit_payroll_burden(claw_payload)
            else:
                claw_rep = audit_payroll_burden(
                    claw_payload,
                    net_revenue_usd=_cents_to_usd(net_rev_c),
                    gross_profit_usd=_cents_to_usd(gp_c),
                    shop=f"Payroll Shop #{trial}",
                )
            assert claw_payload == claw_snap
            assert claw_rep["payroll_conservation_verified"] is True
            assert claw_rep["journal_balanced"] is True

            claw_emp = claw_rep["employees"][target_idx]
            assert int(claw_emp["net_commission_cents"]) <= base_comm_c
            assert int(claw_emp["gross_pay_cents"]) <= int(base_emp["gross_pay_cents"])
            assert int(claw_emp["fully_loaded_cents"]) <= int(base_emp["fully_loaded_cents"])
            assert int(claw_rep["total_net_commission_cents"]) <= tot_net_comm_c
            assert int(claw_rep["total_clawback_saved_commission_cents"]) >= tot_claw_saved_c
            if int(claw_emp["net_commission_cents"]) < base_comm_c:
                strict_clawback_decreases += 1
            for o_idx, (e_base, e_new) in enumerate(
                zip(audited_emps, claw_rep["employees"], strict=True)
            ):
                if o_idx != target_idx:
                    assert e_new == e_base

    assert {"HEALTHY", "WATCH", "LABOR_RATIO_ALERT"} <= seen_statuses
    assert seen_departments == set(_PAYROLL_DEPARTMENTS)
    assert wrapper_dict_trials == 70
    assert list_mode_trials == 70
    assert roster_key_trials >= 30
    assert cents_input_trials >= 10
    assert zero_revenue_trials >= 8
    assert zero_direct_labor_trials >= 6
    assert zero_fte_trials >= 1
    assert zero_sales_emps >= 50
    assert tier1_emps >= 50
    assert tier2_emps >= 50
    assert tier3_emps >= 50
    assert tier3_over_120k_emps >= 25
    assert clawback_exceeds_sales_emps >= 50
    assert below_futa_emps >= 50
    assert partial_futa_cap_emps >= 50
    assert over_futa_cap_emps >= 100
    assert partial_ss_cap_emps >= 50
    assert over_ss_cap_emps >= 50
    assert continuity_samples == 28
    assert boundary_25k_samples >= 6
    assert boundary_75k_samples >= 6
    assert strict_comm_increases == 28
    assert strict_clawback_decreases == 28


# ---------------------------------------------------------------------------
# 16. Parcel Carrier DIM Ceiling & Non-Overlapping Recovery (140 trials)
# ---------------------------------------------------------------------------


def test_shipping_auditor_dim_ceiling_and_non_overlapping_recovery_140_trials() -> None:
    rng = random.Random(20260917)

    seen_carriers: set[str] = set()
    seen_categories: set[str] = set()
    seen_statuses: set[str] = set()
    wrapper_dict_trials = 0
    list_mode_trials = 0
    invoices_key_trials = 0
    cents_input_trials = 0
    zero_dim_shipments = 0
    zero_billed_shipments = 0
    surcharge_capped_shipments = 0
    gsr_dim_rate_overlap_shipments = 0
    surcharge_dim_rate_overlap_shipments = 0
    dup_all_overlap_shipments = 0
    dim_rate_overlap_shipments = 0

    dim_monotonicity_samples = 0
    strict_dim_weight_drops = 0
    strict_billable_weight_drops = 0

    for trial in range(140):
        use_wrapper = trial % 2 == 0
        wrapper_key = "invoices" if trial % 4 == 2 else "shipments"
        use_cents_fields = trial == 3 or (trial >= 5 and trial % 11 == 3)
        if use_cents_fields:
            cents_input_trials += 1

        dim_divisor = (
            DEFAULT_DIM_DIVISOR
            if (trial % 5 == 0 or trial < 5)
            else rng.choice([139, 139, 166, 194, 250])
        )
        ship_rows: list[dict[str, Any]] = []

        if trial == 0:
            # Edge showcase (also DIM monotonicity sample #1, dim_divisor=139):
            # all 4 carriers, all 6 categories, combined overlapping flags simultaneously!
            ship_rows = [
                {
                    # Combined GSR + DIM + Rate-Shop simultaneously -> 100% GSR refund, 0 opt savings
                    "shipment_id": "SHP-000-01",
                    "tracking_number": "1Z999000001",
                    "carrier": "UPS",
                    "service": "UPS Next Day Air",
                    "actual_weight_lbs": 2.2,
                    "length_in": 20,
                    "width_in": 16,
                    "height_in": 10,
                    "billed_usd": 62.50,
                    "is_guaranteed_service": True,
                    "delivered_late_minutes": 85,
                    "is_duplicate_charge": False,
                    "disputed_surcharge_usd": 0.0,
                    "rightsized_cost_usd": 28.00,
                    "optimal_alt_carrier": "USPS",
                    "optimal_alt_cost_usd": 22.50,
                    "citation": "[ship_0:1]",
                },
                {
                    # Combined Duplicate + GSR + Surcharge + DIM + Rate-Shop -> 100% duplicate refund
                    "shipment_id": "SHP-000-02",
                    "tracking_number": "79460000002",
                    "carrier": "FedEx",
                    "service": "FedEx Priority Overnight",
                    "actual_weight_lbs": 1.8,
                    "length_in": 18,
                    "width_in": 14,
                    "height_in": 8,
                    "billed_usd": 54.00,
                    "is_guaranteed_service": True,
                    "delivered_late_minutes": 110,
                    "is_duplicate_charge": True,
                    "disputed_surcharge_usd": 14.50,
                    "rightsized_cost_usd": 18.00,
                    "optimal_alt_carrier": "USPS",
                    "optimal_alt_cost_usd": 12.00,
                    "citation": "[ship_0:2]",
                },
                {
                    # Combined Surcharge (partial refund) + DIM + Rate-Shop simultaneously!
                    "shipment_id": "SHP-000-03",
                    "tracking_number": "1Z999000003",
                    "carrier": "UPS",
                    "service": "UPS Ground",
                    "actual_weight_lbs": 2.0,
                    "length_in": 18,
                    "width_in": 14,
                    "height_in": 6,
                    "billed_usd": 28.50,
                    "is_guaranteed_service": False,
                    "delivered_late_minutes": 0,
                    "is_duplicate_charge": False,
                    "disputed_surcharge_usd": 6.50,
                    "disputed_surcharge_reason": "Commercial address billed residential surcharge",
                    "rightsized_cost_usd": 12.00,
                    "optimal_alt_carrier": "USPS",
                    "optimal_alt_cost_usd": 14.00,
                    "citation": "[ship_0:3]",
                },
                {
                    # Surcharge > billed -> strictly capped at billed_cents
                    "shipment_id": "SHP-000-04",
                    "tracking_number": "48290000004",
                    "carrier": "DHL",
                    "service": "DHL Express Worldwide",
                    "actual_weight_lbs": 5.5,
                    "length_in": 14,
                    "width_in": 10,
                    "height_in": 6,
                    "billed_usd": 19.25,
                    "is_guaranteed_service": False,
                    "delivered_late_minutes": 0,
                    "is_duplicate_charge": False,
                    "disputed_surcharge_usd": 35.00,
                    "disputed_surcharge_reason": "Excess disputed surcharge exceeds invoice",
                    "rightsized_cost_usd": 10.00,
                    "optimal_alt_carrier": "USPS",
                    "optimal_alt_cost_usd": 9.00,
                    "citation": "[ship_0:4]",
                },
                {
                    # Simultaneous DIM + Rate-Shop (0 refund) -> non-overlapping max lever
                    "shipment_id": "SHP-000-05",
                    "tracking_number": "79460000005",
                    "carrier": "FedEx",
                    "service": "FedEx Ground",
                    "actual_weight_lbs": 1.5,
                    "length_in": 16,
                    "width_in": 12,
                    "height_in": 8,
                    "billed_usd": 24.80,
                    "is_guaranteed_service": False,
                    "delivered_late_minutes": 0,
                    "is_duplicate_charge": False,
                    "disputed_surcharge_usd": 0.0,
                    "rightsized_cost_usd": 13.50,
                    "optimal_alt_carrier": "USPS",
                    "optimal_alt_cost_usd": 7.20,
                    "citation": "[ship_0:5]",
                },
                {
                    # Pure DIM_WEIGHT_TRAP
                    "shipment_id": "SHP-000-06",
                    "tracking_number": "48290000006",
                    "carrier": "DHL",
                    "service": "DHL Express Worldwide",
                    "actual_weight_lbs": 3.0,
                    "length_in": 22,
                    "width_in": 14,
                    "height_in": 8,
                    "billed_usd": 64.00,
                    "is_guaranteed_service": False,
                    "delivered_late_minutes": 45,  # Late non-guaranteed -> NOT GSR!
                    "is_duplicate_charge": False,
                    "disputed_surcharge_usd": 0.0,
                    "rightsized_cost_usd": 41.00,
                    "optimal_alt_carrier": "",
                    "optimal_alt_cost_usd": None,
                    "citation": "[ship_0:6]",
                },
                {
                    # Clean OPTIMAL on-time guaranteed USPS parcel + 0-dim edge
                    "shipment_id": "SHP-000-07",
                    "tracking_number": "94700000007",
                    "carrier": "USPS",
                    "service": "USPS Priority Mail Express",
                    "actual_weight_lbs": 1.2,
                    "length_in": 0,
                    "width_in": 10,
                    "height_in": 4,
                    "billed_usd": 29.95,
                    "is_guaranteed_service": True,
                    "delivered_late_minutes": 0,
                    "is_duplicate_charge": False,
                    "disputed_surcharge_usd": 0.0,
                    "rightsized_cost_usd": None,
                    "optimal_alt_carrier": "",
                    "optimal_alt_cost_usd": None,
                    "citation": "[ship_0:7]",
                },
            ]
        elif trial == 1:
            # Edge: cleanly OPTIMAL across all 4 carriers (flat-list mode)
            ship_rows = [
                {
                    "shipment_id": f"SHP-001-0{idx + 1}",
                    "tracking_number": f"OPT-{idx + 1:06d}",
                    "carrier": carrier,
                    "service": _CARRIER_SERVICES[carrier][0],
                    "actual_weight_lbs": 12.0 + idx,
                    "length_in": 10,
                    "width_in": 8,
                    "height_in": 6,
                    "billed_usd": 14.50 + idx,
                    "is_guaranteed_service": False,
                    "delivered_late_minutes": 0,
                    "is_duplicate_charge": False,
                    "disputed_surcharge_usd": 0.0,
                    "rightsized_cost_usd": None,
                    "optimal_alt_carrier": "",
                    "optimal_alt_cost_usd": None,
                    "citation": f"[ship_1:{idx + 1}]",
                }
                for idx, carrier in enumerate(SUPPORTED_CARRIERS)
            ]
        elif trial == 2:
            # Edge: cleanly OPTIMIZATION_AVAILABLE ("invoices" wrapper key)
            ship_rows = [
                {
                    "shipment_id": "SHP-002-01",
                    "tracking_number": "1Z999002001",
                    "carrier": "UPS",
                    "service": "UPS Ground",
                    "actual_weight_lbs": 1.5,
                    "length_in": 18,
                    "width_in": 14,
                    "height_in": 6,
                    "billed_usd": 19.45,
                    "is_guaranteed_service": False,
                    "delivered_late_minutes": 0,
                    "is_duplicate_charge": False,
                    "disputed_surcharge_usd": 0.0,
                    "rightsized_cost_usd": 11.20,
                    "optimal_alt_carrier": "",
                    "optimal_alt_cost_usd": None,
                    "citation": "[ship_2:1]",
                },
                {
                    "shipment_id": "SHP-002-02",
                    "tracking_number": "7946002002",
                    "carrier": "FedEx",
                    "service": "FedEx Ground",
                    "actual_weight_lbs": 1.1,
                    "length_in": 9,
                    "width_in": 6,
                    "height_in": 3,
                    "billed_usd": 12.60,
                    "is_guaranteed_service": False,
                    "delivered_late_minutes": 0,
                    "is_duplicate_charge": False,
                    "disputed_surcharge_usd": 0.0,
                    "rightsized_cost_usd": None,
                    "optimal_alt_carrier": "USPS",
                    "optimal_alt_cost_usd": 5.45,
                    "citation": "[ship_2:2]",
                },
            ]
        elif trial == 3:
            # Edge: $0.00 billed shipment + exact DIM divisor boundary (139 vs 140 cu in) + _cents keys
            ship_rows = [
                {
                    "shipment_id": "SHP-003-01",
                    "tracking_number": "ZERO-001",
                    "carrier": "USPS",
                    "service": "USPS Ground Advantage",
                    "actual_weight_lbs": 0.5,
                    "length_in": 13.9,
                    "width_in": 10.0,
                    "height_in": 1.0,  # Exact 139.0 cu in / 139 -> 1 lb DIM
                    "billed_cents": 0,
                    "is_guaranteed_service": True,
                    "delivered_late_minutes": 60,
                    "is_duplicate_charge": True,
                    "disputed_surcharge_cents": 500,
                    "rightsized_cost_cents": 0,
                    "optimal_alt_carrier": "UPS",
                    "optimal_alt_cost_cents": 0,
                    "citation": "[ship_3:1]",
                },
                {
                    "shipment_id": "SHP-003-02",
                    "tracking_number": "CEIL-002",
                    "carrier": "UPS",
                    "service": "UPS Ground",
                    "actual_weight_lbs": 1.0,
                    "length_in": 14.0,
                    "width_in": 10.0,
                    "height_in": 1.0,  # Exact 140.0 cu in / 139 -> 2 lb DIM!
                    "billed_cents": 1_250,
                    "is_guaranteed_service": False,
                    "delivered_late_minutes": 0,
                    "is_duplicate_charge": False,
                    "disputed_surcharge_cents": 0,
                    "rightsized_cost_cents": 850,
                    "optimal_alt_carrier": "",
                    "optimal_alt_cost_cents": None,
                    "citation": "[ship_3:2]",
                },
            ]
        elif trial == 4:
            # Edge: minimal 1-shipment RECOVERY_ALERT
            ship_rows = [
                {
                    "shipment_id": "SHP-004-01",
                    "tracking_number": "4829004001",
                    "carrier": "DHL",
                    "service": "DHL Express Worldwide",
                    "actual_weight_lbs": 4.25,
                    "length_in": 16.5,
                    "width_in": 12.25,
                    "height_in": 8.5,
                    "billed_usd": 78.90,
                    "is_guaranteed_service": True,
                    "delivered_late_minutes": 180,
                    "is_duplicate_charge": False,
                    "disputed_surcharge_usd": 0.0,
                    "rightsized_cost_usd": 52.00,
                    "optimal_alt_carrier": "UPS",
                    "optimal_alt_cost_usd": 49.00,
                    "citation": "[ship_4:1]",
                }
            ]
        else:
            n_ships = rng.randint(1, 25)
            for s_idx in range(n_ships):
                carrier = (
                    SUPPORTED_CARRIERS[s_idx % len(SUPPORTED_CARRIERS)]
                    if (n_ships >= 4 and s_idx < 4)
                    else rng.choice(SUPPORTED_CARRIERS)
                )
                ground_svc, express_svc = _CARRIER_SERVICES[carrier]

                # Dimensions & actual weight
                if trial % 5 == 0 and s_idx == 0:
                    # Guarantee large oversized box & light actual weight so 139 -> 166
                    # strictly lowers both dim_weight_lbs and billable_weight_lbs!
                    length_in = float(rng.randint(18, 34))
                    width_in = float(rng.randint(12, 24))
                    height_in = float(rng.randint(8, 18))
                    actual_wt = round(rng.uniform(0.5, 4.0), 2)
                else:
                    if rng.random() < 0.06:
                        # Zero-dimension edge case
                        dims = [
                            round(rng.uniform(4.0, 24.0), 2),
                            round(rng.uniform(4.0, 20.0), 2),
                            round(rng.uniform(2.0, 14.0), 2),
                        ]
                        dims[rng.randrange(3)] = 0.0
                        length_in, width_in, height_in = dims
                    else:
                        length_in = round(rng.uniform(1.0, 36.0), 2)
                        width_in = round(rng.uniform(1.0, 36.0), 2)
                        height_in = round(rng.uniform(1.0, 36.0), 2)
                    actual_wt = round(rng.uniform(0.5, 60.0), 2)

                billed_c = rng.randint(250, 22_000)  # $2.50 .. $220.00
                alt_carrier = rng.choice([c for c in SUPPORTED_CARRIERS if c != carrier])

                # Default clean shipment fields
                service = ground_svc
                is_guaranteed = False
                late_mins = 0
                is_duplicate = False
                surcharge_c = 0
                surcharge_reason = ""
                rightsized_c: int | None = None
                opt_alt_carrier = ""
                opt_alt_cost_c: int | None = None

                archetype = (trial + s_idx) % 8
                if archetype == 0:
                    # Simultaneous GSR + DIM + Rate-Shop on the same shipment!
                    service = express_svc
                    is_guaranteed = True
                    late_mins = rng.randint(1, 360)
                    if not (trial % 5 == 0 and s_idx == 0):
                        length_in = float(rng.randint(18, 32))
                        width_in = float(rng.randint(12, 22))
                        height_in = float(rng.randint(8, 16))
                        actual_wt = round(rng.uniform(0.5, 4.0), 2)
                    rightsized_c = max(100, billed_c - rng.randint(100, max(150, billed_c // 2)))
                    opt_alt_carrier = alt_carrier
                    opt_alt_cost_c = max(100, billed_c - rng.randint(100, max(150, billed_c // 2)))
                elif archetype == 1:
                    # Simultaneous Surcharge (partial) + DIM + Rate-Shop on the same shipment!
                    surcharge_c = rng.randint(100, max(150, int(billed_c * 0.55)))
                    surcharge_reason = "Erroneous residential surcharge"
                    if not (trial % 5 == 0 and s_idx == 0):
                        length_in = float(rng.randint(18, 30))
                        width_in = float(rng.randint(12, 20))
                        height_in = float(rng.randint(8, 14))
                        actual_wt = round(rng.uniform(0.5, 3.5), 2)
                    rightsized_c = max(50, int(billed_c * rng.uniform(0.20, 0.70)))
                    opt_alt_carrier = alt_carrier
                    opt_alt_cost_c = max(50, int(billed_c * rng.uniform(0.20, 0.70)))
                elif archetype == 2:
                    # Simultaneous Duplicate + GSR + Surcharge + DIM + Rate-Shop!
                    service = express_svc
                    is_duplicate = True
                    is_guaranteed = True
                    late_mins = rng.randint(15, 240)
                    surcharge_c = rng.randint(100, billed_c + 1_500)
                    rightsized_c = max(50, billed_c // 2)
                    opt_alt_carrier = alt_carrier
                    opt_alt_cost_c = max(50, billed_c // 3)
                elif archetype == 3:
                    # Simultaneous DIM + Rate-Shop (0 refund -> non-overlapping max lever!)
                    if not (trial % 5 == 0 and s_idx == 0):
                        length_in = float(rng.randint(16, 30))
                        width_in = float(rng.randint(12, 20))
                        height_in = float(rng.randint(6, 14))
                        actual_wt = round(rng.uniform(0.5, 3.0), 2)
                    rightsized_c = max(50, int(billed_c * rng.uniform(0.35, 0.85)))
                    opt_alt_carrier = alt_carrier
                    opt_alt_cost_c = max(50, int(billed_c * rng.uniform(0.35, 0.85)))
                elif archetype == 4:
                    # GSR (late guaranteed vs on-time guaranteed vs late non-guaranteed)
                    sub = (trial + s_idx) % 3
                    if sub == 0:
                        service = express_svc
                        is_guaranteed = True
                        late_mins = rng.randint(1, 480)
                    elif sub == 1:
                        service = express_svc
                        is_guaranteed = True
                        late_mins = 0
                    else:
                        is_guaranteed = False
                        late_mins = rng.randint(10, 300)
                elif archetype == 5:
                    # Surcharge dispute (sometimes exceeding billed to test strict cap!)
                    if rng.random() < 0.30:
                        surcharge_c = billed_c + rng.randint(1, 2_500)
                    else:
                        surcharge_c = rng.randint(100, max(150, billed_c))
                    surcharge_reason = "Erroneous address correction fee"
                elif archetype == 6:
                    # Single optimization lever (DIM or Rate-Shop, occasionally cost >= billed)
                    if (trial + s_idx) % 2 == 0:
                        rightsized_c = max(50, int(billed_c * rng.uniform(0.45, 1.15)))
                    else:
                        opt_alt_carrier = alt_carrier
                        opt_alt_cost_c = max(50, int(billed_c * rng.uniform(0.40, 1.15)))
                else:
                    # Clean OPTIMAL shipment
                    pass

                row: dict[str, Any] = {
                    "shipment_id": f"SHP-{trial:03d}-{s_idx + 1:02d}",
                    "tracking_number": f"TRK-{trial:03d}-{s_idx + 1:04d}",
                    "carrier": carrier,
                    "service": service,
                    "actual_weight_lbs": actual_wt,
                    "length_in": length_in,
                    "width_in": width_in,
                    "height_in": height_in,
                    "is_guaranteed_service": is_guaranteed,
                    "delivered_late_minutes": late_mins,
                    "is_duplicate_charge": is_duplicate,
                    "disputed_surcharge_reason": surcharge_reason,
                    "optimal_alt_carrier": opt_alt_carrier,
                    "citation": f"[ship_{trial}:{s_idx + 1}]",
                }
                if use_cents_fields:
                    row["billed_cents"] = billed_c
                    row["disputed_surcharge_cents"] = surcharge_c
                    row["rightsized_cost_cents"] = rightsized_c
                    row["optimal_alt_cost_cents"] = opt_alt_cost_c
                else:
                    row["billed_usd"] = _cents_to_usd(billed_c)
                    row["disputed_surcharge_usd"] = _cents_to_usd(surcharge_c)
                    row["rightsized_cost_usd"] = (
                        _cents_to_usd(rightsized_c) if rightsized_c is not None else None
                    )
                    row["optimal_alt_cost_usd"] = (
                        _cents_to_usd(opt_alt_cost_c) if opt_alt_cost_c is not None else None
                    )
                ship_rows.append(row)

        payload: dict[str, Any] | list[dict[str, Any]]
        if use_wrapper:
            wrapper_dict_trials += 1
            if wrapper_key == "invoices":
                invoices_key_trials += 1
            payload = {
                "shop": f"Shipping Shop #{trial}",
                wrapper_key: ship_rows,
            }
        else:
            list_mode_trials += 1
            payload = ship_rows

        payload_snap = copy.deepcopy(payload)
        report = audit_shipping_invoices(
            payload,
            dim_divisor=dim_divisor,
            shop=f"Shipping Shop #{trial}",
        )

        # 1) Exact copy.deepcopy non-mutation of inputs.
        assert payload == payload_snap
        assert report["schema_version"] == SHIPPING_SCHEMA_VERSION
        assert report["status"] in SHIPPING_AUDIT_STATUSES
        assert int(report["dim_divisor"]) == dim_divisor
        assert report["deterministic"] is True
        assert report["offline"] is True
        assert report["free"] is True
        seen_statuses.add(str(report["status"]))

        if trial == 1:
            assert report["status"] == "OPTIMAL"
            assert int(report["total_recoverable_cents"]) == 0
            assert int(report["claim_ticket_count"]) == 0
            assert int(report["packaging_rate_action_count"]) == 0
        elif trial == 2:
            assert report["status"] == "OPTIMIZATION_AVAILABLE"
            assert int(report["total_claimable_refund_cents"]) == 0
            assert int(report["total_optimization_savings_cents"]) > 0
        elif trial == 3:
            assert int(report["audited_shipments"][0]["dim_weight_lbs"]) == 1
            assert int(report["audited_shipments"][1]["dim_weight_lbs"]) == 2

        audited_ships = report["audited_shipments"]
        by_carrier = report["by_carrier"]
        by_category = report["by_issue_category"]
        tickets = report["carrier_claim_tickets"]
        actions = report["packaging_rate_actions"]

        assert int(report["shipment_count"]) == len(audited_ships) == len(ship_rows)
        assert int(report["carrier_count"]) == len(by_carrier) >= 1
        assert tuple(by_category.keys()) == SHIPPING_ISSUE_CATEGORIES

        # 2) Exact 0c shipping conservation & global non-double-counting bound.
        assert report["shipping_conservation_verified"] is True
        assert int(report["shipping_conservation_residual_cents"]) == 0

        tot_billed_c = int(report["total_billed_cents"])
        tot_refund_c = int(report["total_claimable_refund_cents"])
        tot_opt_c = int(report["total_optimization_savings_cents"])
        tot_recov_c = int(report["total_recoverable_cents"])
        tot_net_opt_c = int(report["net_optimized_spend_cents"])

        assert tot_recov_c == tot_refund_c + tot_opt_c
        assert tot_net_opt_c == tot_billed_c - tot_recov_c
        assert 0 <= tot_refund_c <= tot_billed_c
        assert 0 <= tot_opt_c <= tot_billed_c - tot_refund_c
        assert tot_refund_c + tot_opt_c <= tot_billed_c
        assert 0 <= tot_net_opt_c <= tot_billed_c
        assert 0.0 <= float(report["effective_recovery_pct"]) <= 100.0
        assert math.isfinite(float(report["effective_recovery_pct"]))

        # 3) Per-shipment exact rational DIM ceiling & strict non-double-counting upper bound.
        sum_billed = sum_refund = sum_opt = sum_recov = 0
        sum_dim_traps = sum_dim_penalty = sum_optimal = 0

        for raw_row, ship in zip(ship_rows, audited_ships, strict=True):
            carrier = str(ship["carrier"])
            seen_carriers.add(carrier)
            seen_categories.add(str(ship["primary_issue"]))

            # Independent exact rational DIM-weight ceiling verification
            l_dec = Decimal(str(raw_row["length_in"]))
            w_dec = Decimal(str(raw_row["width_in"]))
            h_dec = Decimal(str(raw_row["height_in"]))
            if l_dec == 0 or w_dec == 0 or h_dec == 0:
                zero_dim_shipments += 1
                expected_dim_wt = 0
            else:
                frac = Fraction(l_dec * w_dec * h_dec) / Fraction(dim_divisor)
                expected_dim_wt = (frac.numerator + frac.denominator - 1) // frac.denominator

            actual_dec = Decimal(str(raw_row["actual_weight_lbs"]))
            expected_actual_ceil = (
                0 if actual_dec <= 0 else int(actual_dec.to_integral_value(rounding=ROUND_CEILING))
            )
            expected_billable = max(expected_actual_ceil, expected_dim_wt)
            expected_penalty = max(0, expected_dim_wt - expected_actual_ceil)

            assert int(ship["dim_weight_lbs"]) == expected_dim_wt
            assert int(ship["actual_weight_ceil_lbs"]) == expected_actual_ceil
            assert int(ship["billable_weight_lbs"]) == expected_billable
            assert int(ship["dim_penalty_lbs"]) == expected_penalty
            assert bool(ship["dim_trapped"]) is (expected_penalty > 0)

            s_billed_c = int(ship["billed_cents"])
            s_refund_c = int(ship["claimable_refund_cents"])
            s_opt_c = int(ship["optimization_savings_cents"])
            s_recov_c = int(ship["recoverable_cents"])
            s_net_after_c = int(ship["net_after_refund_cents"])

            # Strict per-shipment non-double-counting upper bound
            assert 0 <= s_refund_c <= s_billed_c
            assert 0 <= s_opt_c <= s_billed_c - s_refund_c
            assert s_recov_c == s_refund_c + s_opt_c
            assert s_refund_c + s_opt_c <= s_billed_c
            assert s_net_after_c == s_billed_c - s_refund_c

            if s_billed_c == 0:
                zero_billed_shipments += 1
                assert s_refund_c == 0 and s_opt_c == 0 and s_recov_c == 0
            if int(ship["disputed_surcharge_cents"]) > s_billed_c and s_billed_c > 0:
                surcharge_capped_shipments += 1
            if (
                bool(ship["is_duplicate_charge"])
                and bool(ship["is_guaranteed_service"])
                and ship["rightsized_cost_cents"] is not None
                and ship["optimal_alt_cost_cents"] is not None
            ):
                dup_all_overlap_shipments += 1
                assert s_refund_c == s_billed_c and s_opt_c == 0
            elif (
                bool(ship["is_guaranteed_service"])
                and float(ship["delivered_late_minutes"]) > 0
                and bool(ship["dim_trapped"])
                and ship["rightsized_cost_cents"] is not None
                and ship["optimal_alt_cost_cents"] is not None
                and s_billed_c > 0
            ):
                gsr_dim_rate_overlap_shipments += 1
                assert s_refund_c == s_billed_c and s_opt_c == 0
            elif (
                int(ship["disputed_surcharge_cents"]) > 0
                and s_net_after_c > 0
                and int(ship["dim_savings_cents"]) > 0
                and int(ship["rate_savings_cents"]) > 0
            ):
                surcharge_dim_rate_overlap_shipments += 1
                assert s_opt_c == min(
                    s_net_after_c,
                    max(int(ship["dim_savings_cents"]), int(ship["rate_savings_cents"])),
                )
            elif (
                s_refund_c == 0
                and int(ship["dim_savings_cents"]) > 0
                and int(ship["rate_savings_cents"]) > 0
            ):
                dim_rate_overlap_shipments += 1
                assert s_opt_c == max(
                    int(ship["dim_savings_cents"]), int(ship["rate_savings_cents"])
                )

            sum_billed += s_billed_c
            sum_refund += s_refund_c
            sum_opt += s_opt_c
            sum_recov += s_recov_c
            if ship["dim_trapped"]:
                sum_dim_traps += 1
                sum_dim_penalty += expected_penalty
            if ship["primary_issue"] == "OPTIMAL":
                sum_optimal += 1

        assert sum_billed == tot_billed_c
        assert sum_refund == tot_refund_c
        assert sum_opt == tot_opt_c
        assert sum_recov == tot_recov_c
        assert sum_dim_traps == int(report["dim_trapped_count"])
        assert sum_dim_penalty == int(report["total_dim_penalty_lbs"])
        assert sum_optimal == int(report["optimal_shipment_count"])

        # Exact by_carrier conservation & deterministic sort
        assert sum(int(c["shipment_count"]) for c in by_carrier) == len(audited_ships)
        assert sum(int(c["billed_cents"]) for c in by_carrier) == tot_billed_c
        assert sum(int(c["claimable_refund_cents"]) for c in by_carrier) == tot_refund_c
        assert sum(int(c["optimization_savings_cents"]) for c in by_carrier) == tot_opt_c
        assert sum(int(c["recoverable_cents"]) for c in by_carrier) == tot_recov_c
        assert sum(int(c["dim_trapped_count"]) for c in by_carrier) == int(
            report["dim_trapped_count"]
        )
        assert sum(int(c["claim_ticket_count"]) for c in by_carrier) == len(tickets)
        assert sum(int(c["optimization_action_count"]) for c in by_carrier) == len(actions)
        assert sum(int(c["optimal_count"]) for c in by_carrier) == sum_optimal

        prev_carrier_key: tuple[int, int, str] | None = None
        for c in by_carrier:
            assert int(c["recoverable_cents"]) == (
                int(c["claimable_refund_cents"]) + int(c["optimization_savings_cents"])
            )
            assert int(c["recoverable_cents"]) <= int(c["billed_cents"])
            cur_c_key = (-int(c["recoverable_cents"]), -int(c["billed_cents"]), str(c["carrier"]))
            if prev_carrier_key is not None:
                assert cur_c_key >= prev_carrier_key
            prev_carrier_key = cur_c_key

        # Exact by_issue_category, ticket & action queue conservation
        assert sum(int(v["count"]) for v in by_category.values()) == len(audited_ships)
        assert sum(int(v["billed_cents"]) for v in by_category.values()) == tot_billed_c
        assert sum(int(v["claimable_refund_cents"]) for v in by_category.values()) == tot_refund_c
        assert sum(int(v["optimization_savings_cents"]) for v in by_category.values()) == tot_opt_c
        assert sum(int(v["recoverable_cents"]) for v in by_category.values()) == tot_recov_c

        assert sum(int(t["claimable_refund_cents"]) for t in tickets) == tot_refund_c
        assert sum(int(a["optimization_savings_cents"]) for a in actions) == tot_opt_c
        for rank, ticket in enumerate(tickets, start=1):
            assert int(ticket["priority"]) == rank
        for rank, action in enumerate(actions, start=1):
            assert int(action["priority"]) == rank

        # 4) DIM Divisor Monotonicity (sampled every 5th trial, 28/28 samples):
        #    increasing dim_divisor from 139 -> 166 monotonically decreases or preserves
        #    dim_weight_lbs and billable_weight_lbs for EVERY shipment!
        if trial % 5 == 0:
            assert dim_divisor == 139
            dim_monotonicity_samples += 1
            payload_166 = copy.deepcopy(payload)
            payload_166_snap = copy.deepcopy(payload_166)

            rep_166 = audit_shipping_invoices(
                payload_166,
                dim_divisor=166,
                shop=f"Shipping Shop #{trial}",
            )
            assert payload_166 == payload_166_snap
            assert rep_166["shipping_conservation_verified"] is True
            assert int(rep_166["shipping_conservation_residual_cents"]) == 0
            assert int(rep_166["dim_divisor"]) == 166
            assert int(rep_166["total_billed_cents"]) == tot_billed_c
            assert int(rep_166["total_claimable_refund_cents"]) == tot_refund_c
            assert int(rep_166["dim_trapped_count"]) <= int(report["dim_trapped_count"])
            assert int(rep_166["total_dim_penalty_lbs"]) <= int(report["total_dim_penalty_lbs"])

            saw_dim_drop = False
            saw_billable_drop = False
            for s139, s166 in zip(audited_ships, rep_166["audited_shipments"], strict=True):
                assert int(s166["dim_weight_lbs"]) <= int(s139["dim_weight_lbs"])
                assert int(s166["billable_weight_lbs"]) <= int(s139["billable_weight_lbs"])
                assert int(s166["dim_penalty_lbs"]) <= int(s139["dim_penalty_lbs"])
                assert int(s166["actual_weight_ceil_lbs"]) == int(s139["actual_weight_ceil_lbs"])
                assert int(s166["claimable_refund_cents"]) == int(s139["claimable_refund_cents"])
                assert int(s166["dim_savings_cents"]) <= int(s139["dim_savings_cents"])
                assert (
                    int(s166["claimable_refund_cents"]) + int(s166["optimization_savings_cents"])
                    <= int(s166["billed_cents"])
                )
                if int(s166["dim_weight_lbs"]) < int(s139["dim_weight_lbs"]):
                    saw_dim_drop = True
                if int(s166["billable_weight_lbs"]) < int(s139["billable_weight_lbs"]):
                    saw_billable_drop = True
            if saw_dim_drop:
                strict_dim_weight_drops += 1
            if saw_billable_drop:
                strict_billable_weight_drops += 1

    assert seen_carriers == set(SUPPORTED_CARRIERS)
    assert seen_categories == set(SHIPPING_ISSUE_CATEGORIES)
    assert {"RECOVERY_ALERT", "OPTIMIZATION_AVAILABLE", "OPTIMAL"} <= seen_statuses
    assert wrapper_dict_trials == 70
    assert list_mode_trials == 70
    assert invoices_key_trials >= 30
    assert cents_input_trials >= 10
    assert zero_dim_shipments >= 50
    assert zero_billed_shipments >= 1
    assert surcharge_capped_shipments >= 30
    assert gsr_dim_rate_overlap_shipments >= 100
    assert surcharge_dim_rate_overlap_shipments >= 25
    assert dup_all_overlap_shipments >= 100
    assert dim_rate_overlap_shipments >= 100
    assert dim_monotonicity_samples == 28
    assert strict_dim_weight_drops == 28
    assert strict_billable_weight_drops == 28


# ---------------------------------------------------------------------------
# 17. Startup Cap Table, SAFE/Note Dilution & Exit Waterfall (140 trials)
# ---------------------------------------------------------------------------


def _assert_all_finite_numbers(obj: Any) -> None:
    """Recursively assert every float scalar in a result structure is finite."""
    if isinstance(obj, float):
        assert math.isfinite(obj), f"Non-finite float encountered: {obj!r}"
    elif isinstance(obj, dict):
        for val in obj.values():
            _assert_all_finite_numbers(val)
    elif isinstance(obj, list):
        for item in obj:
            _assert_all_finite_numbers(item)


def _round_half_up_frac(frac: Fraction) -> int:
    """Exact rational ROUND_HALF_UP integer rounding matching cap_table."""
    if frac < 0:
        return -_round_half_up_frac(-frac)
    quotient, remainder = divmod(frac.numerator, frac.denominator)
    return quotient + 1 if 2 * remainder >= frac.denominator else quotient


def test_cap_table_dilution_waterfall_invariants_140_trials() -> None:
    rng = random.Random(20260918)

    seen_statuses: set[str] = set()
    seen_triggers: set[str] = set()
    seen_safe_counts: set[int] = set()
    seen_note_counts: set[int] = set()
    seen_elections: set[str] = set()

    post_money_safe_count = 0
    pre_money_safe_count = 0
    participating_trials = 0
    non_participating_trials = 0
    zero_top_up_trials = 0
    positive_top_up_trials = 0
    no_initial_pool_trials = 0
    liq_mult_above_1x_trials = 0
    liq_mult_2x_trials = 0
    zero_exit_scenarios = 0
    common_wipeout_scenarios = 0

    monotonicity_samples = 0
    strict_founder_payout_increases = 0

    for trial in range(140):
        round_name = _CAP_TABLE_ROUND_NAMES[trial % len(_CAP_TABLE_ROUND_NAMES)]

        if trial == 0:
            # Rich showcase (also monotonicity sample #1):
            # 2 post-money SAFEs (CAP + DISCOUNT), 1 pre-money SAFE (PRICED_ROUND),
            # 2 convertible notes, positive pool top-up, 1.0x non-participating.
            pre_money_usd = 12_000_000.0
            new_money_usd = 3_000_000.0
            target_pool_pct = 15.0
            liq_mult = 1.0
            participating = False
            pre_holders = [
                {
                    "holder_id": "F-001",
                    "name": "Founder CEO",
                    "share_class": "COMMON",
                    "category": "FOUNDER",
                    "is_founder": True,
                    "is_unallocated_pool": False,
                    "shares": 5_200_000,
                },
                {
                    "holder_id": "F-002",
                    "name": "Founder CTO",
                    "share_class": "COMMON",
                    "category": "FOUNDER",
                    "is_founder": True,
                    "is_unallocated_pool": False,
                    "shares": 3_300_000,
                },
                {
                    "holder_id": "EMP-001",
                    "name": "Issued Employee Options",
                    "share_class": "OPTIONS_ISSUED",
                    "category": "EMPLOYEE",
                    "is_founder": False,
                    "is_unallocated_pool": False,
                    "shares": 700_000,
                },
                {
                    "holder_id": "POOL-000",
                    "name": "Unallocated Option Pool",
                    "share_class": "OPTION_POOL_UNALLOCATED",
                    "category": "OPTION_POOL",
                    "is_founder": False,
                    "is_unallocated_pool": True,
                    "shares": 800_000,
                },
            ]
            safes = [
                {
                    "instrument_id": "SAFE-001",
                    "name": "Pre-Seed Cap SAFE",
                    "principal_usd": 450_000.0,
                    "valuation_cap_usd": 6_000_000.0,
                    "discount_pct": 20.0,
                    "post_money": True,
                    "seniority": 1,
                },
                {
                    "instrument_id": "SAFE-002",
                    "name": "Seed Discount SAFE",
                    "principal_usd": 350_000.0,
                    "valuation_cap_usd": None,
                    "discount_pct": 20.0,
                    "post_money": True,
                    "seniority": 1,
                },
                {
                    "instrument_id": "SAFE-003",
                    "name": "Uncapped Flat Pre-Money SAFE",
                    "principal_usd": 200_000.0,
                    "valuation_cap_usd": 20_000_000.0,
                    "discount_pct": 0.0,
                    "post_money": False,
                    "seniority": 1,
                },
            ]
            notes = [
                {
                    "instrument_id": "NOTE-001",
                    "name": "Bridge Note A",
                    "principal_usd": 250_000.0,
                    "interest_rate_pct": 6.0,
                    "days_outstanding": 180,
                    "valuation_cap_usd": 9_000_000.0,
                    "discount_pct": 15.0,
                    "post_money": False,
                    "seniority": 1,
                },
                {
                    "instrument_id": "NOTE-002",
                    "name": "Bridge Note B",
                    "principal_usd": 150_000.0,
                    "interest_rate_pct": 8.0,
                    "days_outstanding": 365,
                    "valuation_cap_usd": None,
                    "discount_pct": 20.0,
                    "post_money": True,
                    "seniority": 1,
                },
            ]
            new_investors = [
                {"holder_id": "INV-001", "name": "Lead VC", "investment_usd": 2_250_000.0, "seniority": 1},
                {"holder_id": "INV-002", "name": "Co-Lead VC", "investment_usd": 750_000.0, "seniority": 1},
            ]
            exit_vals = [0.0, 4_000_000.0, 15_000_000.0, 45_000_000.0, 120_000_000.0]
        elif trial == 1:
            # Clean HEALTHY round: 0 SAFEs, 0 notes, existing pool already exceeds target (top_up == 0).
            pre_money_usd = 25_000_000.0
            new_money_usd = 2_000_000.0
            target_pool_pct = 10.0
            liq_mult = 1.0
            participating = False
            pre_holders = [
                {
                    "holder_id": "F-001",
                    "name": "Founder A",
                    "share_class": "COMMON",
                    "category": "FOUNDER",
                    "is_founder": True,
                    "is_unallocated_pool": False,
                    "shares": 4_800_000,
                },
                {
                    "holder_id": "F-002",
                    "name": "Founder B",
                    "share_class": "COMMON",
                    "category": "FOUNDER",
                    "is_founder": True,
                    "is_unallocated_pool": False,
                    "shares": 3_200_000,
                },
                {
                    "holder_id": "POOL-000",
                    "name": "Unallocated Option Pool",
                    "share_class": "OPTION_POOL_UNALLOCATED",
                    "category": "OPTION_POOL",
                    "is_founder": False,
                    "is_unallocated_pool": True,
                    "shares": 2_000_000,
                },
            ]
            safes = []
            notes = []
            new_investors = [
                {"holder_id": "INV-001", "name": "Growth Fund", "investment_usd": 2_000_000.0, "seniority": 1},
            ]
            exit_vals = [0.0, 1_500_000.0, 27_000_000.0, 100_000_000.0]
        elif trial == 2:
            # Participating 2.0x preferred + NO pre-round unallocated pool row (creates POOL-001).
            pre_money_usd = 8_000_000.0
            new_money_usd = 4_000_000.0
            target_pool_pct = 12.0
            liq_mult = 2.0
            participating = True
            pre_holders = [
                {
                    "holder_id": "F-001",
                    "name": "Founder 1",
                    "share_class": "COMMON",
                    "category": "FOUNDER",
                    "is_founder": True,
                    "is_unallocated_pool": False,
                    "shares": 3_333_333,
                },
                {
                    "holder_id": "F-002",
                    "name": "Founder 2",
                    "share_class": "COMMON",
                    "category": "FOUNDER",
                    "is_founder": True,
                    "is_unallocated_pool": False,
                    "shares": 3_333_333,
                },
                {
                    "holder_id": "F-003",
                    "name": "Founder 3",
                    "share_class": "COMMON",
                    "category": "FOUNDER",
                    "is_founder": True,
                    "is_unallocated_pool": False,
                    "shares": 3_333_334,
                },
            ]
            safes = [
                {
                    "instrument_id": "SAFE-001",
                    "name": "Angel Post-Money SAFE",
                    "principal_usd": 500_000.0,
                    "valuation_cap_usd": 5_000_000.0,
                    "discount_pct": 15.0,
                    "post_money": True,
                    "seniority": 1,
                },
            ]
            notes = [
                {
                    "instrument_id": "NOTE-001",
                    "name": "Convertible Note",
                    "principal_usd": 200_000.0,
                    "interest_rate_pct": 10.0,
                    "days_outstanding": 270,
                    "valuation_cap_usd": 6_000_000.0,
                    "discount_pct": 20.0,
                    "post_money": False,
                    "seniority": 1,
                },
            ]
            new_investors = [
                {"holder_id": "INV-001", "name": "Lead Venture", "investment_usd": 4_000_000.0, "seniority": 1},
            ]
            exit_vals = [0.0, 6_000_000.0, 20_000_000.0, 80_000_000.0]
        elif trial == 3:
            # Lower valuation extreme ($3M pre + $15M new money) -> CONTROL_ALERT, feasible beta=0.30.
            pre_money_usd = 3_000_000.0
            new_money_usd = 15_000_000.0
            target_pool_pct = 5.0
            liq_mult = 1.5
            participating = False
            pre_holders = [
                {
                    "holder_id": "F-001",
                    "name": "Solo Founder",
                    "share_class": "COMMON",
                    "category": "FOUNDER",
                    "is_founder": True,
                    "is_unallocated_pool": False,
                    "shares": 8_500_000,
                },
                {
                    "holder_id": "EMP-001",
                    "name": "Key Hire Options",
                    "share_class": "OPTIONS_ISSUED",
                    "category": "EMPLOYEE",
                    "is_founder": False,
                    "is_unallocated_pool": False,
                    "shares": 1_000_000,
                },
                {
                    "holder_id": "POOL-000",
                    "name": "Unallocated Option Pool",
                    "share_class": "OPTION_POOL_UNALLOCATED",
                    "category": "OPTION_POOL",
                    "is_founder": False,
                    "is_unallocated_pool": True,
                    "shares": 500_000,
                },
            ]
            safes = [
                {
                    "instrument_id": "SAFE-001",
                    "name": "Discount Pre-Money SAFE",
                    "principal_usd": 250_000.0,
                    "valuation_cap_usd": None,
                    "discount_pct": 20.0,
                    "post_money": False,
                    "seniority": 1,
                },
            ]
            notes = []
            new_investors = [
                {"holder_id": "INV-001", "name": "Mega Lead", "investment_usd": 10_000_000.0, "seniority": 1},
                {"holder_id": "INV-002", "name": "Syndicate", "investment_usd": 5_000_000.0, "seniority": 1},
            ]
            exit_vals = [0.0, 12_000_000.0, 30_000_000.0, 150_000_000.0]
        elif trial == 4:
            # Upper valuation extreme ($50M pre + $500k new money, 0% pool, multi-seniority 2.0x).
            pre_money_usd = 50_000_000.0
            new_money_usd = 500_000.0
            target_pool_pct = 0.0
            liq_mult = 2.0
            participating = False
            pre_holders = [
                {
                    "holder_id": "F-001",
                    "name": "Founder CEO",
                    "share_class": "COMMON",
                    "category": "FOUNDER",
                    "is_founder": True,
                    "is_unallocated_pool": False,
                    "shares": 6_000_000,
                },
                {
                    "holder_id": "F-002",
                    "name": "Founder COO",
                    "share_class": "COMMON",
                    "category": "FOUNDER",
                    "is_founder": True,
                    "is_unallocated_pool": False,
                    "shares": 2_000_000,
                },
                {
                    "holder_id": "SEED-001",
                    "name": "Existing Seed Preferred",
                    "share_class": "SEED_PREFERRED",
                    "category": "EXISTING_INVESTOR",
                    "is_founder": False,
                    "is_unallocated_pool": False,
                    "is_preferred": True,
                    "shares": 1_500_000,
                    "invested_usd": 3_000_000.0,
                    "liquidation_preference_multiple": 1.0,
                    "participating": False,
                    "seniority": 1,
                },
                {
                    "holder_id": "EMP-001",
                    "name": "Employee Pool Issued",
                    "share_class": "OPTIONS_ISSUED",
                    "category": "EMPLOYEE",
                    "is_founder": False,
                    "is_unallocated_pool": False,
                    "shares": 500_000,
                },
            ]
            safes = [
                {
                    "instrument_id": "SAFE-001",
                    "name": "Late Bridge SAFE",
                    "principal_usd": 1_000_000.0,
                    "valuation_cap_usd": 35_000_000.0,
                    "discount_pct": 15.0,
                    "post_money": True,
                    "seniority": 1,
                },
            ]
            notes = [
                {
                    "instrument_id": "NOTE-001",
                    "name": "Zero-Day Note",
                    "principal_usd": 500_000.0,
                    "interest_rate_pct": 5.0,
                    "days_outstanding": 0,
                    "valuation_cap_usd": None,
                    "discount_pct": 0.0,
                    "post_money": False,
                    "seniority": 1,
                },
            ]
            new_investors = [
                {
                    "holder_id": "INV-001",
                    "name": "Senior Series B Lead",
                    "investment_usd": 500_000.0,
                    "seniority": 2,
                },
            ]
            exit_vals = [0.0, 2_000_000.0, 15_000_000.0, 60_000_000.0, 250_000_000.0]
        else:
            # Randomized trials spanning full parameter space:
            # Pre-money: $3M-$50M, New money: $500k-$15M, Pool: 0%-20%, Liq mult: 1.0x-2.0x.
            pre_money_usd = float(rng.randint(30, 500) * 100_000)  # $3.0M .. $50.0M
            max_new_cap = min(15_000_000, int(pre_money_usd * 1.5))
            new_money_usd = float(rng.randint(5, max(5, max_new_cap // 100_000)) * 100_000)

            post_money_usd = pre_money_usd + new_money_usd
            max_feasible_pool = min(20.0, (pre_money_usd / post_money_usd) * 55.0)
            pool_choices = [p for p in (0.0, 5.0, 10.0, 15.0, 20.0) if p <= max_feasible_pool]
            if rng.random() < 0.45 and pool_choices:
                target_pool_pct = rng.choice(pool_choices)
            else:
                target_pool_pct = round(rng.uniform(0.0, max_feasible_pool), 1)

            liq_mult = rng.choice([1.0, 1.0, 1.25, 1.5, 1.75, 2.0, round(rng.uniform(1.0, 2.0), 2)])
            participating = (trial % 2 == 1) if rng.random() < 0.7 else rng.choice([True, False])

            # Pre-round holders: 1-3 founders, optional issued options, optional pool, optional seed pref.
            n_founders = rng.randint(1, 3)
            pre_holders = []
            for f_idx in range(n_founders):
                shares = rng.randint(500_000, 9_500_000) + rng.choice([0, 1, 7, 13, 333])
                pre_holders.append(
                    {
                        "holder_id": f"F-{f_idx + 1:03d}",
                        "name": f"Founder #{f_idx + 1}",
                        "share_class": "COMMON",
                        "category": "FOUNDER",
                        "is_founder": True,
                        "is_unallocated_pool": False,
                        "shares": shares,
                    }
                )
            if rng.random() < 0.75:
                pre_holders.append(
                    {
                        "holder_id": "EMP-001",
                        "name": "Issued Employee Options",
                        "share_class": "OPTIONS_ISSUED",
                        "category": "EMPLOYEE",
                        "is_founder": False,
                        "is_unallocated_pool": False,
                        "shares": rng.randint(100_000, 2_000_000),
                    }
                )
            if rng.random() < 0.85:
                pre_holders.append(
                    {
                        "holder_id": "POOL-000",
                        "name": "Unallocated Option Pool",
                        "share_class": "OPTION_POOL_UNALLOCATED",
                        "category": "OPTION_POOL",
                        "is_founder": False,
                        "is_unallocated_pool": True,
                        "shares": rng.choice([0, rng.randint(100_000, 3_500_000)]),
                    }
                )
            if rng.random() < 0.20:
                pre_holders.append(
                    {
                        "holder_id": "SEED-001",
                        "name": "Prior Seed Preferred",
                        "share_class": "SEED_PREFERRED",
                        "category": "EXISTING_INVESTOR",
                        "is_founder": False,
                        "is_unallocated_pool": False,
                        "is_preferred": True,
                        "shares": rng.randint(300_000, 1_800_000),
                        "invested_usd": float(rng.randint(2, 20) * 100_000),
                        "liquidation_preference_multiple": rng.choice([1.0, 1.5]),
                        "participating": rng.choice([False, True]),
                        "seniority": 1,
                    }
                )

            # 0-3 SAFEs (post-money & pre-money) + 0-2 Convertible Notes within exact feasibility budget.
            n_safes = rng.randint(0, 3)
            n_notes = rng.randint(0, 2)
            beta_approx = (target_pool_pct / 100.0) * (post_money_usd / pre_money_usd)
            conv_budget = min(0.45, 0.65 * (1.0 - beta_approx))
            n_inst = n_safes + n_notes
            per_inst_cap_weight = (conv_budget / max(1, n_inst)) * 0.85

            safes = []
            for s_idx in range(n_safes):
                is_pm = rng.choice([True, False])
                mode = rng.choice(["cap", "discount", "both_cap", "priced"])
                if mode == "cap":
                    val_cap: float | None = float(
                        max(1_000_000, int(pre_money_usd * rng.uniform(0.35, 0.85)) // 50_000 * 50_000)
                    )
                    disc_pct = rng.choice([0.0, 10.0, 15.0, 20.0])
                elif mode == "both_cap":
                    val_cap = float(
                        max(1_000_000, int(pre_money_usd * rng.uniform(0.50, 1.15)) // 50_000 * 50_000)
                    )
                    disc_pct = rng.choice([15.0, 20.0, 25.0])
                elif mode == "discount":
                    val_cap = None
                    disc_pct = rng.choice([10.0, 15.0, 20.0, 25.0, 30.0])
                else:
                    val_cap = (
                        float(int(pre_money_usd * rng.uniform(1.15, 1.60)) // 50_000 * 50_000)
                        if rng.random() < 0.5
                        else None
                    )
                    disc_pct = 0.0

                eff_val = min(
                    val_cap if val_cap is not None else pre_money_usd,
                    pre_money_usd * (1.0 - disc_pct / 100.0),
                )
                max_prin = max(25_000, int(eff_val * per_inst_cap_weight))
                principal = float(rng.randint(25_000, min(max_prin, 2_500_000)) // 1_000 * 1_000)
                principal = max(25_000.0, principal)
                safes.append(
                    {
                        "instrument_id": f"SAFE-{s_idx + 1:03d}",
                        "name": f"SAFE #{s_idx + 1} ({'Post' if is_pm else 'Pre'})",
                        "principal_usd": principal,
                        "valuation_cap_usd": val_cap,
                        "discount_pct": disc_pct,
                        "post_money": is_pm,
                        "seniority": 1,
                    }
                )

            notes = []
            for n_idx in range(n_notes):
                is_pm = rng.choice([False, True])
                rate_pct = rng.choice([0.0, 5.0, 6.0, 8.0, 10.0, 12.0])
                days = rng.choice([0, 90, 180, 270, 365, 540, 730])
                val_cap = (
                    float(max(1_000_000, int(pre_money_usd * rng.uniform(0.45, 1.25)) // 50_000 * 50_000))
                    if rng.random() < 0.7
                    else None
                )
                disc_pct = rng.choice([0.0, 10.0, 15.0, 20.0, 25.0])
                eff_val = min(
                    val_cap if val_cap is not None else pre_money_usd,
                    pre_money_usd * (1.0 - disc_pct / 100.0),
                )
                accrual_factor = 1.0 + (rate_pct / 100.0) * (days / 365.0)
                max_prin = max(25_000, int((eff_val * per_inst_cap_weight) / accrual_factor))
                principal = float(rng.randint(25_000, min(max_prin, 1_500_000)) // 1_000 * 1_000)
                principal = max(25_000.0, principal)
                notes.append(
                    {
                        "instrument_id": f"NOTE-{n_idx + 1:03d}",
                        "name": f"Convertible Note #{n_idx + 1}",
                        "principal_usd": principal,
                        "interest_rate_pct": rate_pct,
                        "days_outstanding": days,
                        "valuation_cap_usd": val_cap,
                        "discount_pct": disc_pct,
                        "post_money": is_pm,
                        "seniority": 1,
                    }
                )

            # 1-3 new investors (occasionally omitted to test synthetic default investor).
            new_investors = []
            if rng.random() < 0.85:
                n_invs = rng.randint(1, 3)
                rem_c = int(round(new_money_usd * 100))
                for i_idx in range(n_invs):
                    if i_idx == n_invs - 1:
                        amt_c = rem_c
                    else:
                        amt_c = rng.randint(100_000, max(100_000, rem_c // 2))
                        rem_c -= amt_c
                    new_investors.append(
                        {
                            "holder_id": f"INV-{i_idx + 1:03d}",
                            "name": f"{round_name} Investor #{i_idx + 1}",
                            "investment_usd": _cents_to_usd(amt_c),
                            "seniority": rng.choice([1, 1, 2]) if n_invs == 1 else 1,
                        }
                    )

            # Multi-regime exit valuations: $0, down-round, mid-exit, hypergrowth exit.
            down_exit = round(post_money_usd * rng.uniform(0.15, 0.70), 2)
            mid_exit = round(post_money_usd * rng.uniform(1.10, 2.80), 2)
            hyper_exit = round(post_money_usd * rng.uniform(4.00, 12.00), 2)
            exit_vals = sorted([0.0, down_exit, mid_exit, hyper_exit])

        seen_safe_counts.add(len(safes))
        seen_note_counts.add(len(notes))
        for sf in safes:
            if sf["post_money"]:
                post_money_safe_count += 1
            else:
                pre_money_safe_count += 1
        if participating:
            participating_trials += 1
        else:
            non_participating_trials += 1
        if liq_mult > 1.0:
            liq_mult_above_1x_trials += 1
        if liq_mult >= 2.0:
            liq_mult_2x_trials += 1
        if not any(h["is_unallocated_pool"] for h in pre_holders):
            no_initial_pool_trials += 1

        payload: dict[str, Any] = {
            "shop_name": f"Venture Co #{trial}",
            "round_name": round_name,
            "pre_round_holders": pre_holders,
            "safes": safes,
            "convertible_notes": notes,
            "round_terms": {
                "pre_money_valuation_usd": pre_money_usd,
                "new_money_usd": new_money_usd,
                "target_option_pool_pct": target_pool_pct,
                "liquidation_preference_multiple": liq_mult,
                "participating_preferred": participating,
            },
            "new_investors": new_investors,
            "exit_valuations_usd": exit_vals,
        }

        payload_snap = copy.deepcopy(payload)
        res = simulate_cap_table(payload)

        # 1) Zero input mutation (copy.deepcopy check)
        assert payload == payload_snap
        _assert_all_finite_numbers(res)

        assert res["schema_version"] == CAP_TABLE_SCHEMA_VERSION
        assert res["status"] in CAP_TABLE_STATUSES
        assert res["deterministic"] is True
        assert res["offline"] is True
        assert res["free"] is True
        seen_statuses.add(str(res["status"]))

        rt = res["round_terms"]
        pre_out = res["pre_round_holders"]
        post_out = res["post_round_holders"]
        convs = res["instrument_conversions"]
        exits = res["exit_waterfall"]

        # 2) Exact integer share conservation & non-negative option pool top-up
        assert res["share_conservation_verified"] is True
        assert int(rt["option_pool_top_up_shares"]) >= 0
        if int(rt["option_pool_top_up_shares"]) == 0:
            zero_top_up_trials += 1
        else:
            positive_top_up_trials += 1

        assert sum(int(h["shares"]) for h in pre_out) == int(rt["total_pre_round_shares"])
        assert sum(int(h["shares"]) for h in post_out) == int(rt["total_fully_diluted_shares"])
        assert int(rt["total_fully_diluted_shares"]) == (
            int(rt["total_pre_round_shares"])
            + int(rt["option_pool_top_up_shares"])
            + int(rt["safe_conversion_shares"])
            + int(rt["note_conversion_shares"])
            + int(rt["new_investor_shares"])
        )
        for h in post_out:
            assert int(h["shares"]) >= 0
            assert int(h["shares"]) == int(h["pre_round_shares"]) + int(h["new_shares"])

        # 3) Exact Hamilton 10,000 bps ownership conservation & post-money value conservation
        assert res["ownership_conservation_verified"] is True
        assert sum(int(h["ownership_bps"]) for h in pre_out) == 10_000
        assert sum(int(h["ownership_bps"]) for h in post_out) == 10_000
        assert int(rt["post_money_valuation_cents"]) == (
            int(rt["pre_money_valuation_cents"]) + int(rt["new_money_cents"])
        )
        assert sum(int(h["post_money_value_cents"]) for h in post_out) == int(
            rt["post_money_valuation_cents"]
        )

        # 4) Exact SAFE / Convertible Note conversion schedule & exact simple accrued interest
        assert len(convs) == len(safes) + len(notes)
        note_by_id = {n["instrument_id"]: n for n in notes}
        for conv in convs:
            assert conv["conversion_trigger"] in CONVERSION_TRIGGERS
            seen_triggers.add(str(conv["conversion_trigger"]))
            assert int(conv["shares_issued"]) >= 0
            assert int(conv["converting_balance_cents"]) == (
                int(conv["principal_cents"]) + int(conv["accrued_interest_cents"])
            )
            if conv["instrument_type"] == "CONVERTIBLE_NOTE":
                raw_n = note_by_id[conv["instrument_id"]]
                expected_interest = _round_half_up_frac(
                    Fraction(int(conv["principal_cents"]))
                    * Fraction(Decimal(str(raw_n["interest_rate_pct"])))
                    * Fraction(int(raw_n["days_outstanding"]))
                    / Fraction(100 * 365)
                )
                assert int(conv["accrued_interest_cents"]) == expected_interest

        # 5) Exact 0c exit waterfall conservation across EVERY exit scenario
        assert res["exit_conservation_verified"] is True
        assert len(exits) == len(exit_vals)
        prev_exit_c = -1
        prev_founder_payout_c = -1
        for sc in exits:
            ex_c = int(sc["exit_valuation_cents"])
            payouts = sc["payouts"]
            assert sc["conservation_verified"] is True
            assert len(payouts) == len(post_out)
            assert sum(int(p["payout_cents"]) for p in payouts) == ex_c
            assert int(sc["total_payout_cents"]) == ex_c
            assert int(sc["preferred_payout_cents"]) + int(sc["common_payout_cents"]) == ex_c
            assert all(int(p["payout_cents"]) >= 0 for p in payouts)
            for p, h in zip(payouts, post_out, strict=True):
                seen_elections.add(str(p["election"]))
                assert int(p["payout_cents"]) == (
                    int(p["preference_payout_cents"]) + int(p["residual_payout_cents"])
                )
                if h["is_unallocated_pool"]:
                    assert int(p["payout_cents"]) == 0
                    assert p["election"] == "UNALLOCATED_CANCELED"
            if ex_c == 0:
                zero_exit_scenarios += 1
                assert all(int(p["payout_cents"]) == 0 for p in payouts)
                assert sum(int(p["payout_bps"]) for p in payouts) == 0
            else:
                assert sum(int(p["payout_bps"]) for p in payouts) == 10_000
                if int(sc["common_payout_cents"]) == 0:
                    common_wipeout_scenarios += 1

            # Sorted-exit founder payout monotonicity on EVERY trial
            if ex_c >= prev_exit_c and prev_founder_payout_c >= 0:
                assert int(sc["founder_payout_cents"]) >= prev_founder_payout_c
            prev_exit_c = ex_c
            prev_founder_payout_c = int(sc["founder_payout_cents"])

        # 6) 64-hex RFC-6962 Merkle root validity & determinism across repeated calls
        merkle_root = res["cap_table_merkle_root"]
        assert isinstance(merkle_root, str)
        assert len(merkle_root) == 64
        assert set(merkle_root) <= _HEX_CHARS

        res_repeat = simulate_cap_table(payload)
        assert payload == payload_snap
        assert res_repeat["cap_table_merkle_root"] == merkle_root
        assert res_repeat["round_terms"] == rt
        assert res_repeat["exit_waterfall"] == exits

        # 7) Dedicated founder payout monotonicity probe (every 5th trial, 28/28 samples)
        if trial % 5 == 0:
            monotonicity_samples += 1
            total_lp_usd = _cents_to_usd(int(rt["total_liquidation_preference_cents"]))
            post_m_usd = _cents_to_usd(int(rt["post_money_valuation_cents"]))
            exit_lo = round(max(0.0, post_m_usd * rng.uniform(0.25, 1.50)), 2)
            exit_hi = round(
                max(exit_lo + rng.randint(1_000_000, 20_000_000), total_lp_usd + 2_500_000.0),
                2,
            )
            assert exit_hi > exit_lo
            rep_mono = simulate_cap_table(payload, exit_valuations_usd=[exit_lo, exit_hi])
            assert payload == payload_snap
            assert rep_mono["exit_conservation_verified"] is True
            payout_lo = int(rep_mono["exit_waterfall"][0]["founder_payout_cents"])
            payout_hi = int(rep_mono["exit_waterfall"][1]["founder_payout_cents"])
            assert payout_hi >= payout_lo
            if payout_hi > payout_lo:
                strict_founder_payout_increases += 1

    assert seen_statuses == set(CAP_TABLE_STATUSES)
    assert seen_triggers == set(CONVERSION_TRIGGERS)
    assert seen_safe_counts == {0, 1, 2, 3}
    assert seen_note_counts == {0, 1, 2}
    assert {"TAKE_PREFERENCE", "CONVERT_TO_COMMON", "PARTICIPATING", "COMMON_PRO_RATA"} <= seen_elections
    assert post_money_safe_count >= 50
    assert pre_money_safe_count >= 50
    assert participating_trials >= 45
    assert non_participating_trials >= 45
    assert zero_top_up_trials >= 10
    assert positive_top_up_trials >= 50
    assert no_initial_pool_trials >= 10
    assert liq_mult_above_1x_trials >= 70
    assert liq_mult_2x_trials >= 15
    assert zero_exit_scenarios == 140
    assert common_wipeout_scenarios >= 5
    assert monotonicity_samples == 28
    assert strict_founder_payout_increases == 28


# ---------------------------------------------------------------------------
# 18. Multi-Entity Intercompany Elimination & ASC 830 FX (140 trials)
# ---------------------------------------------------------------------------


def _interco_fx_cents(local_dec: Decimal, fx_dec: Decimal) -> int:
    """Exact ASC 830 integer-cent FX translation matching intercompany_consolidation."""
    return int((local_dec * fx_dec).quantize(_CENT, rounding=ROUND_HALF_UP) * _HUNDRED)


def _interco_local_for_usd_cents(target_cents: int, fx_dec: Decimal) -> Decimal:
    """Invert USD cents into a 2-dp local currency Decimal close to `target_cents / fx_dec`."""
    raw = (Decimal(target_cents) / _HUNDRED) / fx_dec
    best = raw.quantize(_CENT, rounding=ROUND_HALF_UP)
    if _interco_fx_cents(best, fx_dec) == target_cents:
        return best
    for delta in (Decimal("0.01"), Decimal("-0.01"), Decimal("0.02"), Decimal("-0.02")):
        cand = best + delta
        if cand >= 0 and _interco_fx_cents(cand, fx_dec) == target_cents:
            return cand
    return max(Decimal("0.00"), best)


def _build_balanced_interco_entity(
    *,
    entity_id: str,
    name: str,
    currency: str,
    avg_fx: Decimal,
    closing_fx: Decimal,
    historical_fx: Decimal,
    ic_accum: dict[str, Decimal],
    rng: random.Random,
    force_deficit: bool = False,
    force_tax_benefit: bool = False,
) -> dict[str, Any]:
    """Construct a locally balanced (0.00 drift) legal entity in exact Decimal cents."""
    # Scale local-currency magnitudes inversely with FX rate so JPY books are realistic.
    scale = Decimal("100") if currency == "JPY" else Decimal("1")

    def _rand_amt(low_usd: int, high_usd: int) -> Decimal:
        base_c = rng.randint(low_usd * 100, high_usd * 100)
        return ((Decimal(base_c) / _HUNDRED) * scale).quantize(_CENT, rounding=ROUND_HALF_UP)

    ext_rev = _rand_amt(25_000, 450_000)
    ic_rev = ic_accum["interco_revenue"]
    ext_cogs = _rand_amt(8_000, 180_000)
    ic_cogs = ic_accum["interco_cogs"]
    ext_opex = _rand_amt(10_000, 140_000)
    ic_opex = ic_accum["interco_opex"]
    interest_tax = -_rand_amt(500, 12_000) if force_tax_benefit else _rand_amt(0, 35_000)

    cash = _rand_amt(15_000, 260_000)
    ar = _rand_amt(5_000, 110_000)
    ic_ar = ic_accum["interco_receivable"]
    inventory = ic_accum["inventory_floor"] + _rand_amt(5_000, 130_000)
    fixed_assets = _rand_amt(20_000, 300_000)

    ap = _rand_amt(4_000, 95_000)
    ic_ap = ic_accum["interco_payable"]
    ic_debt = ic_accum["interco_debt"]
    ext_debt = _rand_amt(0, 120_000)

    total_assets = cash + ar + ic_ar + inventory + fixed_assets
    total_liabs = ap + ic_ap + ic_debt + ext_debt
    net_equity = total_assets - total_liabs

    if force_deficit:
        contributed_capital = max(
            _rand_amt(50_000, 200_000),
            net_equity + _rand_amt(10_000, 80_000),
        )
    else:
        max_cc_c = max(10_000, int((total_assets * _HUNDRED) // 2))
        contributed_capital = (Decimal(rng.randint(10_000, max_cc_c)) / _HUNDRED).quantize(
            _CENT, rounding=ROUND_HALF_UP
        )

    retained_earnings = (total_assets - total_liabs - contributed_capital).quantize(
        _CENT, rounding=ROUND_HALF_UP
    )
    assert total_assets == total_liabs + contributed_capital + retained_earnings

    return {
        "entity_id": entity_id,
        "name": name,
        "functional_currency": currency,
        "avg_fx_rate": float(avg_fx),
        "closing_fx_rate": float(closing_fx),
        "historical_fx_rate": float(historical_fx),
        "income_statement": {
            "revenue": float(ext_rev),
            "interco_revenue": float(ic_rev),
            "cogs": float(ext_cogs),
            "interco_cogs": float(ic_cogs),
            "opex": float(ext_opex),
            "interco_opex": float(ic_opex),
            "interest_tax": float(interest_tax),
        },
        "balance_sheet": {
            "cash": float(cash),
            "accounts_receivable": float(ar),
            "interco_receivable": float(ic_ar),
            "inventory": float(inventory),
            "fixed_assets": float(fixed_assets),
            "accounts_payable": float(ap),
            "interco_payable": float(ic_ap),
            "interco_debt": float(ic_debt),
            "external_debt": float(ext_debt),
            "contributed_capital": float(contributed_capital),
            "retained_earnings": float(retained_earnings),
        },
    }


def test_intercompany_consolidation_invariants_140_trials() -> None:
    rng = random.Random(20260919)

    seen_currencies: set[str] = set()
    seen_entity_counts: set[int] = set()
    seen_pair_types: set[str] = set()
    seen_statuses: set[str] = set()
    seen_elim_accounts: set[str] = set()

    uip_positive_trials = 0
    matched_ar_ap_pairs = 0
    mismatched_ar_ap_seller_hi = 0
    mismatched_ar_ap_buyer_hi = 0
    positive_cta_entities = 0
    negative_cta_entities = 0
    zero_pair_trials = 0
    accumulated_deficit_entities = 0
    permutation_invariance_verified = 0

    for trial in range(140):
        # Determine entity count & currencies
        if trial == 0:
            currencies = ["USD", "GBP", "EUR", "JPY"]
        elif trial == 1:
            currencies = ["USD", "CAD", "GBP"]
        elif trial == 2:
            currencies = ["USD", "EUR"]
        elif trial == 3:
            currencies = ["USD", "JPY", "CAD"]
        elif trial == 4:
            currencies = ["GBP", "EUR"]
        else:
            n_ent = rng.randint(2, 4)
            currencies = [rng.choice(_INTERCO_CURRENCIES) for _ in range(n_ent)]
            # Guarantee non-USD exposure on most trials while keeping all-USD edge cases.
            if trial % 15 != 0 and all(c == "USD" for c in currencies):
                currencies[-1] = rng.choice(["GBP", "EUR", "CAD", "JPY"])

        n_entities = len(currencies)
        seen_entity_counts.add(n_entities)

        entity_specs: list[dict[str, Any]] = []
        ic_accums: dict[str, dict[str, Decimal]] = {}
        for idx, ccy in enumerate(currencies):
            seen_currencies.add(ccy)
            tpl_id, tpl_name = _INTERCO_ENTITY_TEMPLATES[idx]
            eid = f"{ccy}-{tpl_id}-{idx + 1}"
            if ccy == "USD":
                avg_fx = closing_fx = historical_fx = Decimal("1.0")
            else:
                lo, hi = _INTERCO_FX_RANGES[ccy]
                dp = Decimal("0.000001") if ccy == "JPY" else Decimal("0.0001")
                # Alternate closing > historical vs closing < historical to exercise +/- CTA.
                r1 = Decimal(str(rng.uniform(lo, hi))).quantize(dp, rounding=ROUND_HALF_UP)
                r2 = Decimal(str(rng.uniform(lo, hi))).quantize(dp, rounding=ROUND_HALF_UP)
                r3 = Decimal(str(rng.uniform(lo, hi))).quantize(dp, rounding=ROUND_HALF_UP)
                if (trial + idx) % 2 == 0:
                    historical_fx, closing_fx = min(r1, r2), max(r1, r2)
                    if closing_fx == historical_fx:
                        closing_fx = (closing_fx + dp * 10).quantize(dp, rounding=ROUND_HALF_UP)
                else:
                    closing_fx, historical_fx = min(r1, r2), max(r1, r2)
                    if closing_fx == historical_fx:
                        historical_fx = (historical_fx + dp * 10).quantize(dp, rounding=ROUND_HALF_UP)
                avg_fx = r3

            entity_specs.append(
                {
                    "entity_id": eid,
                    "name": f"{ccy} {tpl_name}",
                    "currency": ccy,
                    "avg_fx": avg_fx,
                    "closing_fx": closing_fx,
                    "historical_fx": historical_fx,
                }
            )
            ic_accums[eid] = {
                "interco_revenue": Decimal("0.00"),
                "interco_cogs": Decimal("0.00"),
                "interco_opex": Decimal("0.00"),
                "interco_receivable": Decimal("0.00"),
                "interco_payable": Decimal("0.00"),
                "interco_debt": Decimal("0.00"),
                "inventory_floor": Decimal("0.00"),
            }

        # Build intercompany pairs
        pairs: list[dict[str, Any]] = []
        if trial == 0:
            pair_plan = [
                ("inventory_sale", 0, 1, True, True),
                ("royalty", 2, 0, True, False),
                ("ar_ap", 0, 1, True, False),
                ("ar_ap", 1, 2, False, True),   # seller > buyer mismatch
                ("ar_ap", 2, 3, False, False),  # buyer > seller mismatch
                ("loan", 0, 3, True, False),
            ]
        elif trial == 1:
            # Clean consolidation: 0 mismatches
            pair_plan = [
                ("inventory_sale", 0, 1, True, True),
                ("royalty", 2, 0, True, False),
                ("ar_ap", 0, 2, True, False),
                ("loan", 1, 2, True, False),
            ]
        elif trial == 2:
            # Zero intercompany pairs edge case
            pair_plan = []
        elif trial == 3:
            pair_plan = [
                ("inventory_sale", 0, 1, True, True),
                ("loan", 0, 2, False, True),
                ("ar_ap", 1, 2, False, False),
            ]
        elif trial == 4:
            pair_plan = [
                ("inventory_sale", 0, 1, True, False),
                ("royalty", 1, 0, True, False),
                ("ar_ap", 0, 1, False, True),
            ]
        else:
            force_clean = trial % 5 == 1
            n_pairs = 0 if trial % 23 == 0 else rng.randint(1, 6)
            pair_plan = []
            for _p_i in range(n_pairs):
                p_type = rng.choice(["inventory_sale", "royalty", "ar_ap", "loan"])
                s_idx = rng.randrange(n_entities)
                b_idx = rng.choice([i for i in range(n_entities) if i != s_idx])
                if force_clean:
                    is_matched = True
                elif p_type == "ar_ap":
                    is_matched = rng.random() < 0.45
                elif p_type == "loan":
                    is_matched = rng.random() < 0.70
                else:
                    is_matched = rng.random() < 0.80
                extra_flag = rng.choice([True, False])
                pair_plan.append((p_type, s_idx, b_idx, is_matched, extra_flag))

        if not pair_plan:
            zero_pair_trials += 1

        for p_idx, (p_type, s_idx, b_idx, is_matched, extra_flag) in enumerate(pair_plan):
            seen_pair_types.add(p_type)
            s_spec = entity_specs[s_idx]
            b_spec = entity_specs[b_idx]
            s_id = str(s_spec["entity_id"])
            b_id = str(b_spec["entity_id"])
            fx_key = "closing_fx" if p_type in {"ar_ap", "loan"} else "avg_fx"
            s_fx: Decimal = s_spec[fx_key]
            b_fx: Decimal = b_spec[fx_key]

            base_usd_c = rng.randint(300_000, 9_500_000)  # $3,000 .. $95,000
            use_usd_legs = (trial == 3 and p_idx == 1) or (is_matched and rng.random() < 0.35)

            if use_usd_legs and is_matched:
                seller_c = buyer_c = base_usd_c
                s_local = _interco_local_for_usd_cents(seller_c, s_fx)
                b_local = _interco_local_for_usd_cents(buyer_c, b_fx)
                pair_row: dict[str, Any] = {
                    "pair_id": f"IC-{trial:03d}-{p_idx + 1:02d}",
                    "pair_type": p_type,
                    "seller_entity_id": s_id,
                    "buyer_entity_id": b_id,
                    "seller_amount_usd": _cents_to_usd(seller_c),
                    "buyer_amount_usd": _cents_to_usd(buyer_c),
                }
            else:
                s_local = _interco_local_for_usd_cents(base_usd_c, s_fx)
                seller_c = _interco_fx_cents(s_local, s_fx)
                if is_matched:
                    b_local = _interco_local_for_usd_cents(seller_c, b_fx)
                    buyer_c = _interco_fx_cents(b_local, b_fx)
                    # Guarantee exact 0c match when FX grid rounding leaves 1c residual.
                    if buyer_c != seller_c:
                        buyer_c = seller_c
                        pair_row = {
                            "pair_id": f"IC-{trial:03d}-{p_idx + 1:02d}",
                            "pair_type": p_type,
                            "seller_entity_id": s_id,
                            "buyer_entity_id": b_id,
                            "seller_amount_usd": _cents_to_usd(seller_c),
                            "buyer_amount_usd": _cents_to_usd(buyer_c),
                        }
                    else:
                        pair_row = {
                            "pair_id": f"IC-{trial:03d}-{p_idx + 1:02d}",
                            "pair_type": p_type,
                            "seller_entity_id": s_id,
                            "buyer_entity_id": b_id,
                            "seller_amount_local": float(s_local),
                            "buyer_amount_local": float(b_local),
                        }
                else:
                    delta_c = rng.randint(5_000, max(10_000, min(250_000, seller_c // 4)))
                    target_b_c = (
                        max(10_000, seller_c - delta_c)
                        if extra_flag
                        else (seller_c + delta_c)
                    )
                    b_local = _interco_local_for_usd_cents(target_b_c, b_fx)
                    buyer_c = _interco_fx_cents(b_local, b_fx)
                    if buyer_c == seller_c:
                        b_local = (b_local + Decimal("100.00")).quantize(_CENT, rounding=ROUND_HALF_UP)
                        buyer_c = _interco_fx_cents(b_local, b_fx)
                    pair_row = {
                        "pair_id": f"IC-{trial:03d}-{p_idx + 1:02d}",
                        "pair_type": p_type,
                        "seller_entity_id": s_id,
                        "buyer_entity_id": b_id,
                        "seller_amount_local": float(s_local),
                        "buyer_amount_local": float(b_local),
                    }

            matched_c = min(seller_c, buyer_c)

            if p_type == "inventory_sale":
                ic_accums[s_id]["interco_revenue"] += s_local
                ic_accums[b_id]["interco_cogs"] += b_local
                if extra_flag and matched_c >= 1_000:
                    uip_mode = (trial + p_idx) % 3
                    if uip_mode == 0 or (trial == 0 and p_idx == 0):
                        uip_c = rng.randint(500, max(500, int(matched_c * 0.40)))
                        pair_row["unrealized_profit_usd"] = _cents_to_usd(uip_c)
                    elif uip_mode == 1 or (trial == 1 and p_idx == 0):
                        end_inv_c = rng.randint(1_000, max(1_000, int(matched_c * 0.70)))
                        gm_pct = rng.randint(15, 45)
                        pair_row["ending_interco_inventory_usd"] = _cents_to_usd(end_inv_c)
                        pair_row["gross_margin_pct"] = float(gm_pct)
                        uip_c = int(
                            ((Decimal(end_inv_c) * Decimal(gm_pct)) / _HUNDRED).quantize(
                                _ONE, rounding=ROUND_HALF_UP
                            )
                        )
                    else:
                        uip_target_c = rng.randint(500, max(500, int(matched_c * 0.35)))
                        uip_local = _interco_local_for_usd_cents(uip_target_c, s_spec["avg_fx"])
                        while _interco_fx_cents(uip_local, s_spec["avg_fx"]) > matched_c:
                            uip_local = max(Decimal("0.00"), uip_local - Decimal("0.01"))
                        pair_row["unrealized_profit_local"] = float(uip_local)
                        uip_c = _interco_fx_cents(uip_local, s_spec["avg_fx"])
                    ic_accums[b_id]["inventory_floor"] += _interco_local_for_usd_cents(
                        uip_c + 10_000, b_spec["closing_fx"]
                    )
            elif p_type == "royalty":
                ic_accums[s_id]["interco_revenue"] += s_local
                ic_accums[b_id]["interco_opex"] += b_local
            elif p_type == "ar_ap":
                ic_accums[s_id]["interco_receivable"] += s_local
                ic_accums[b_id]["interco_payable"] += b_local
                if seller_c == buyer_c:
                    matched_ar_ap_pairs += 1
                elif seller_c > buyer_c:
                    mismatched_ar_ap_seller_hi += 1
                else:
                    mismatched_ar_ap_buyer_hi += 1
            else:  # loan
                ic_accums[s_id]["interco_receivable"] += s_local
                ic_accums[b_id]["interco_debt"] += b_local

            pairs.append(pair_row)

        entities = [
            _build_balanced_interco_entity(
                entity_id=str(spec["entity_id"]),
                name=str(spec["name"]),
                currency=str(spec["currency"]),
                avg_fx=spec["avg_fx"],
                closing_fx=spec["closing_fx"],
                historical_fx=spec["historical_fx"],
                ic_accum=ic_accums[str(spec["entity_id"])],
                rng=rng,
                force_deficit=(trial == 2 and idx == 0) or (trial > 4 and (trial + idx) % 13 == 0),
                force_tax_benefit=(trial == 2 and idx == 1) or (trial > 4 and (trial + idx) % 17 == 0),
            )
            for idx, spec in enumerate(entity_specs)
        ]

        payload: dict[str, Any] = {
            "group_name": f"Omni Holdings Group #{trial}",
            "reporting_currency": "USD",
            "period": f"2026-Q{(trial % 4) + 1}",
            "entities": entities,
            "intercompany_pairs": pairs,
        }

        payload_snap = copy.deepcopy(payload)
        res = consolidate_intercompany(payload)

        # 1) Zero input mutation (copy.deepcopy check)
        assert payload == payload_snap
        _assert_all_finite_numbers(res)

        assert res["schema_version"] == INTERCO_SCHEMA_VERSION
        assert res["status"] in CONSOLIDATION_STATUSES
        assert res["deterministic"] is True
        assert res["offline"] is True
        assert res["free"] is True
        seen_statuses.add(str(res["status"]))

        if int(res["unrealized_inventory_profit_cents"]) > 0:
            uip_positive_trials += 1

        ents_out = res["entities"]
        elims_out = res["eliminations"]
        mismatches_out = res["mismatches"]
        alerts_out = res["alerts"]
        comb_is = res["combined_income_statement"]
        comb_bs = res["combined_balance_sheet"]
        cons_is = res["consolidated_income_statement"]
        cons_bs = res["consolidated_balance_sheet"]

        assert int(res["entity_count"]) == len(ents_out) == n_entities

        # 2) All entities balanced locally AND post-ASC-830 translation (0c drift)
        assert res["all_entities_balanced"] is True
        for ent in ents_out:
            assert ent["local_balanced"] is True
            assert ent["balanced"] is True
            assert int(ent["imbalance_cents"]) == 0
            tbs = ent["translated_balance_sheet"]
            assert tbs["balanced"] is True
            assert int(tbs["imbalance_cents"]) == 0
            assert int(tbs["total_assets_cents"]) == (
                int(tbs["total_liabilities_cents"]) + int(tbs["total_equity_cents"])
            )
            assert int(tbs["total_assets_cents"]) == int(tbs["total_liabilities_and_equity_cents"])
            if int(ent["cta_cents"]) > 0:
                positive_cta_entities += 1
            elif int(ent["cta_cents"]) < 0:
                negative_cta_entities += 1
            if float(ent["local_balance_sheet"]["retained_earnings"]) < 0:
                accumulated_deficit_entities += 1

        # 3) Double-entry elimination balance (total_elim_debits_cents == total_elim_credits_cents)
        assert res["eliminations_balanced"] is True
        assert int(res["total_elim_debits_cents"]) == int(res["total_elim_credits_cents"])
        assert int(res["total_eliminations_cents"]) == int(res["total_elim_debits_cents"])
        sum_dr = 0
        sum_cr = 0
        for entry in elims_out:
            assert entry["balanced"] is True
            e_dr = sum(int(line["debit_cents"]) for line in entry["lines"])
            e_cr = sum(int(line["credit_cents"]) for line in entry["lines"])
            assert e_dr == e_cr == int(entry["debits_cents"]) == int(entry["credits_cents"])
            sum_dr += e_dr
            sum_cr += e_cr
            for line in entry["lines"]:
                acct_code = str(line["account_code"])
                assert acct_code in ELIMINATION_CHART_OF_ACCOUNTS
                seen_elim_accounts.add(acct_code)
        assert sum_dr == sum_cr == int(res["total_elim_debits_cents"])

        # 4) Consolidated Balance Sheet balance (0c drift)
        assert res["consolidated_balanced"] is True
        assert cons_bs["balanced"] is True
        assert int(cons_bs["imbalance_cents"]) == 0
        assert int(cons_bs["total_assets_cents"]) == (
            int(cons_bs["total_liabilities_cents"]) + int(cons_bs["total_equity_cents"])
        )
        assert int(cons_bs["total_assets_cents"]) == int(
            cons_bs["total_liabilities_and_equity_cents"]
        )

        # 5) Line-by-line consolidation conservation (entity sum + elimination == consolidated, 0c)
        assert res["consolidation_conservation_verified"] is True
        for line in _INTERCO_IS_LINES:
            ent_sum = sum(int(e["translated_income_statement"][f"{line}_cents"]) for e in ents_out)
            elim_delta = int(cons_is["elimination_cents"][line])
            cons_val = int(cons_is[f"{line}_cents"])
            assert ent_sum == int(comb_is[f"{line}_cents"]) == int(cons_is["combined_cents"][line])
            assert ent_sum + elim_delta == cons_val == int(cons_is["consolidated_cents"][line])
        for line in _INTERCO_BS_LINES:
            ent_sum = sum(int(e["translated_balance_sheet"][f"{line}_cents"]) for e in ents_out)
            elim_delta = int(cons_bs["elimination_cents"][line])
            cons_val = int(cons_bs[f"{line}_cents"])
            assert ent_sum == int(comb_bs[f"{line}_cents"]) == int(cons_bs["combined_cents"][line])
            assert ent_sum + elim_delta == cons_val == int(cons_bs["consolidated_cents"][line])

        # 6) Exact CTA conservation (consolidated_cta_cents == sum(entity_cta_cents))
        assert res["cta_conservation_verified"] is True
        entity_cta_sum = sum(int(e["cta_cents"]) for e in ents_out)
        assert int(cons_bs["cta_cents"]) == entity_cta_sum
        assert int(res["total_cta_cents"]) == entity_cta_sum

        # Status, mismatches & alerts coherence
        expected_status = "RECONCILIATION_ACTION_NEEDED" if mismatches_out else "CONSOLIDATED_CLEAN"
        assert res["status"] == expected_status
        assert int(res["total_mismatch_cents"]) == sum(
            int(m["abs_difference_cents"]) for m in mismatches_out
        )
        for alert in alerts_out:
            assert str(alert["code"]) in INTERCO_ALERT_CODES

        # 7) 64-hex RFC-6962 Merkle root: determinism + entity/pair permutation invariance
        merkle_root = res["consolidation_merkle_root"]
        assert isinstance(merkle_root, str)
        assert len(merkle_root) == 64
        assert set(merkle_root) <= _HEX_CHARS

        res_repeat = consolidate_intercompany(payload)
        assert payload == payload_snap
        assert res_repeat["consolidation_merkle_root"] == merkle_root

        perm_payload = copy.deepcopy(payload)
        # Rotate/shuffle both entities and intercompany pairs to guarantee a distinct input ordering.
        perm_entities = list(perm_payload["entities"])
        rng.shuffle(perm_entities)
        if perm_entities == perm_payload["entities"]:
            perm_entities.reverse()
        perm_payload["entities"] = perm_entities

        perm_pairs = list(perm_payload["intercompany_pairs"])
        if len(perm_pairs) >= 2:
            rng.shuffle(perm_pairs)
            if perm_pairs == perm_payload["intercompany_pairs"]:
                perm_pairs.reverse()
            perm_payload["intercompany_pairs"] = perm_pairs

        perm_snap = copy.deepcopy(perm_payload)
        res_perm = consolidate_intercompany(perm_payload)
        assert perm_payload == perm_snap
        assert res_perm["consolidation_merkle_root"] == merkle_root
        assert res_perm["consolidated_income_statement"]["consolidated_cents"] == (
            cons_is["consolidated_cents"]
        )
        assert res_perm["consolidated_balance_sheet"]["consolidated_cents"] == (
            cons_bs["consolidated_cents"]
        )
        assert int(res_perm["total_cta_cents"]) == int(res["total_cta_cents"])
        assert int(res_perm["total_elim_debits_cents"]) == int(res["total_elim_debits_cents"])
        assert res_perm["status"] == res["status"]
        permutation_invariance_verified += 1

    assert seen_currencies == set(_INTERCO_CURRENCIES)
    assert seen_entity_counts == {2, 3, 4}
    assert seen_pair_types == {"inventory_sale", "royalty", "ar_ap", "loan"}
    assert {"CONSOLIDATED_CLEAN", "RECONCILIATION_ACTION_NEEDED"} <= seen_statuses
    assert seen_elim_accounts == set(ELIMINATION_CHART_OF_ACCOUNTS.keys())
    assert uip_positive_trials >= 40
    assert matched_ar_ap_pairs >= 20
    assert mismatched_ar_ap_seller_hi >= 15
    assert mismatched_ar_ap_buyer_hi >= 15
    assert positive_cta_entities >= 40
    assert negative_cta_entities >= 40
    assert zero_pair_trials >= 1
    assert accumulated_deficit_entities >= 10
    assert permutation_invariance_verified == 140


# ---------------------------------------------------------------------------
# 19. Multi-Facility Debt Schedule, Bank Covenants & SOFR Shock (140 trials)
# ---------------------------------------------------------------------------

_DEBT_LENDERS: tuple[str, ...] = (
    "First Commercial Bank",
    "Pacific Credit Partners",
    "Shopify Capital",
    "Apex Equipment Leasing",
    "Meridian Treasury Bank",
    "Harborline Working Capital",
)
_DEBT_PRIME_TERMS: tuple[int, ...] = (7, 11, 13, 17, 23, 29, 37, 47, 59)


def _build_debt_facility(
    *,
    fac_idx: int,
    ftype: str,
    rng: random.Random,
    force_zero_rate: bool = False,
    force_floating: bool | None = None,
    force_overdraw: bool = False,
    allow_zero_drawn: bool = True,
    force_nonzero_ds: bool = False,
    base_sofr_pct: float = 4.5,
) -> dict[str, Any]:
    """Construct one randomized valid credit facility across all 4 facility types."""
    fac_id = f"{ftype[:4]}-{fac_idx + 1:02d}"
    lender = _DEBT_LENDERS[(fac_idx + rng.randrange(len(_DEBT_LENDERS))) % len(_DEBT_LENDERS)]

    if ftype in ("TERM_LOAN", "EQUIPMENT_LEASE"):
        princ_c = rng.randint(1_500_000, 95_000_000)  # $15,000.00 .. $950,000.00
        rem_months = rng.choice(_DEBT_PRIME_TERMS) if rng.random() < 0.35 else rng.randint(6, 60)

        if force_zero_rate:
            is_floating = False
        elif force_floating is not None:
            is_floating = force_floating
        else:
            is_floating = rng.random() < 0.35

        fac: dict[str, Any] = {
            "facility_id": fac_id,
            "name": f"{ftype.replace('_', ' ').title()} #{fac_idx + 1}",
            "lender": lender,
            "facility_type": ftype,
            "opening_principal_usd": _cents_to_usd(princ_c),
            "remaining_months": rem_months,
            "rate_type": "FLOATING" if is_floating else "FIXED",
        }
        if is_floating:
            fac["spread_bps"] = rng.randint(100, 650)
        else:
            fac["annual_rate_pct"] = (
                0.0 if force_zero_rate else round(rng.uniform(1.50, 16.50), 2)
            )
        return fac

    if ftype == "REVOLVER":
        comm_c = rng.randint(10_000_000, 120_000_000)  # $100k .. $1.2M
        if rng.random() < 0.80:
            bb_c = rng.randint(int(comm_c * 0.55), comm_c)
        else:
            bb_c = rng.randint(comm_c, int(comm_c * 1.25))
        eff_lim_c = min(comm_c, bb_c)

        if force_overdraw:
            drawn_c = eff_lim_c + rng.randint(500_000, 8_000_000)
        elif allow_zero_drawn and not force_nonzero_ds and rng.random() < 0.12:
            drawn_c = 0
        else:
            drawn_c = rng.randint(max(500_000, int(eff_lim_c * 0.10)), max(500_000, int(eff_lim_c * 0.95)))

        if force_zero_rate and not force_nonzero_ds:
            is_floating = False
        elif force_floating is not None:
            is_floating = force_floating
        else:
            is_floating = rng.random() < 0.80

        undrawn_fee_bps = rng.choice([0, 25, 35, 50, 75, 100])
        if force_nonzero_ds and drawn_c == 0 and undrawn_fee_bps == 0:
            undrawn_fee_bps = 50

        fac = {
            "facility_id": fac_id,
            "name": f"Working Capital Revolver #{fac_idx + 1}",
            "lender": lender,
            "facility_type": "REVOLVER",
            "commitment_usd": _cents_to_usd(comm_c),
            "borrowing_base_usd": _cents_to_usd(bb_c),
            "drawn_balance_usd": _cents_to_usd(drawn_c),
            "rate_type": "FLOATING" if is_floating else "FIXED",
            "undrawn_fee_bps": undrawn_fee_bps,
        }
        if is_floating:
            spread_bps = rng.randint(150, 550)
            if force_nonzero_ds and base_sofr_pct == 0.0 and spread_bps == 0:
                spread_bps = 250
            fac["spread_bps"] = spread_bps
        else:
            rate_pct = 0.0 if (force_zero_rate and not force_nonzero_ds) else round(rng.uniform(3.50, 14.50), 2)
            fac["annual_rate_pct"] = rate_pct
        return fac

    # RBF
    adv_c = rng.randint(2_000_000, 28_000_000)  # $20k .. $280k
    factor_rate = round(rng.uniform(1.05, 1.30), 2)
    remit_pct = round(rng.uniform(5.0, 25.0), 2)
    return {
        "facility_id": fac_id,
        "name": f"Revenue-Based Advance #{fac_idx + 1}",
        "lender": lender,
        "facility_type": "RBF",
        "opening_principal_usd": _cents_to_usd(adv_c),
        "factor_rate": factor_rate,
        "remittance_pct_of_gmv": remit_pct,
    }


def test_debt_covenants_invariants_140_trials() -> None:
    rng = random.Random(20260920)

    seen_facility_types: set[str] = set()
    seen_facility_counts: set[int] = set()
    seen_statuses: set[str] = set()
    seen_alerts: set[str] = set()
    seen_journal_accounts: set[str] = set()

    zero_rate_facilities = 0
    floating_facilities = 0
    overdraw_facilities = 0
    zero_drawn_revolvers = 0
    custom_shock_trials = 0
    strict_floating_interest_increases = 0
    strict_floating_dscr_decreases = 0
    zero_ebitda_trials = 0
    permutation_invariance_verified = 0

    for trial in range(140):
        # 1) Determine base SOFR, monthly GMV, shock bps, and facility roster
        base_sofr_pct = 0.0 if trial in (4, 18, 52, 97) else round(rng.uniform(0.25, 7.50), 2)
        monthly_gmv_c = rng.randint(8_000_000, 65_000_000)  # $80k .. $650k / mo

        if trial == 0:
            shock_bps = 0
            facilities = [
                {
                    "facility_id": "TERM-01",
                    "name": "Zero-Interest Promotional Term Note",
                    "lender": "First Commercial Bank",
                    "facility_type": "TERM_LOAN",
                    "opening_principal_usd": 320_000.00,
                    "rate_type": "FIXED",
                    "annual_rate_pct": 0.0,
                    "remaining_months": 36,
                },
                {
                    "facility_id": "REV-01",
                    "name": "Working Capital Line",
                    "lender": "Pacific Credit Partners",
                    "facility_type": "REVOLVER",
                    "commitment_usd": 450_000.00,
                    "borrowing_base_usd": 380_000.00,
                    "drawn_balance_usd": 190_000.00,
                    "rate_type": "FLOATING",
                    "spread_bps": 300,
                    "undrawn_fee_bps": 50,
                },
                {
                    "facility_id": "RBF-01",
                    "name": "Shopify Capital Advance",
                    "lender": "Shopify Capital",
                    "facility_type": "RBF",
                    "opening_principal_usd": 120_000.00,
                    "factor_rate": 1.13,
                    "remittance_pct_of_gmv": 12.0,
                },
                {
                    "facility_id": "LEASE-01",
                    "name": "ASC 842 Fulfillment Lease",
                    "lender": "Apex Equipment Leasing",
                    "facility_type": "EQUIPMENT_LEASE",
                    "opening_principal_usd": 95_000.00,
                    "rate_type": "FIXED",
                    "annual_rate_pct": 6.50,
                    "remaining_months": 24,
                },
            ]
            metrics = {
                "ebitda_usd": 950_000.00,
                "cash_usd": 480_000.00,
                "current_assets_usd": 920_000.00,
                "current_liabilities_usd": 340_000.00,
                "capex_usd": 45_000.00,
                "cash_taxes_usd": 60_000.00,
                "monthly_gmv_usd": 240_000.00,
                "base_sofr_pct": 4.75,
            }
        elif trial == 1:
            # Guaranteed COVENANT_WATCH (MIN_LIQUIDITY headroom = +3.5% < 10%) + custom shock +150 bps
            shock_bps = 150
            facilities = [
                {
                    "facility_id": "TERM-01",
                    "name": "Floating Senior Term Facility",
                    "lender": "First Commercial Bank",
                    "facility_type": "TERM_LOAN",
                    "opening_principal_usd": 410_000.37,
                    "rate_type": "FLOATING",
                    "spread_bps": 325,
                    "remaining_months": 37,
                },
                {
                    "facility_id": "REV-01",
                    "name": "Floating Revolver",
                    "lender": "Meridian Treasury Bank",
                    "facility_type": "REVOLVER",
                    "commitment_usd": 350_000.00,
                    "borrowing_base_usd": 300_000.00,
                    "drawn_balance_usd": 180_000.00,
                    "rate_type": "FLOATING",
                    "spread_bps": 275,
                    "undrawn_fee_bps": 40,
                },
                {
                    "facility_id": "RBF-01",
                    "name": "Growth RBF Advance",
                    "lender": "Shopify Capital",
                    "facility_type": "RBF",
                    "opening_principal_usd": 100_000.00,
                    "factor_rate": 1.28,
                    "remittance_pct_of_gmv": 22.0,
                },
                {
                    "facility_id": "LEASE-01",
                    "name": "0% Vendor Equipment Lease",
                    "lender": "Apex Equipment Leasing",
                    "facility_type": "EQUIPMENT_LEASE",
                    "opening_principal_usd": 77_777.77,
                    "rate_type": "FIXED",
                    "annual_rate_pct": 0.0,
                    "remaining_months": 7,
                },
            ]
            metrics = {
                "ebitda_usd": 1_250_000.00,
                "cash_usd": 207_000.00,  # +3.5% above $200k floor -> WATCH
                "current_assets_usd": 1_100_000.00,
                "current_liabilities_usd": 400_000.00,
                "capex_usd": 30_000.00,
                "cash_taxes_usd": 45_000.00,
                "monthly_gmv_usd": 210_000.00,
                "base_sofr_pct": 5.00,
            }
        elif trial == 2:
            # Guaranteed COVENANT_BREACH + BORROWING_BASE_OVERDRAW + +300 bps
            shock_bps = 300
            facilities = [
                _build_debt_facility(fac_idx=0, ftype="TERM_LOAN", rng=rng, force_floating=True),
                _build_debt_facility(fac_idx=1, ftype="REVOLVER", rng=rng, force_overdraw=True, force_floating=True),
                _build_debt_facility(fac_idx=2, ftype="RBF", rng=rng),
            ]
            metrics = {
                "ebitda_usd": 140_000.00,
                "cash_usd": 85_000.00,
                "current_assets_usd": 260_000.00,
                "current_liabilities_usd": 310_000.00,
                "capex_usd": 25_000.00,
                "cash_taxes_usd": 15_000.00,
                "monthly_gmv_usd": _cents_to_usd(monthly_gmv_c),
                "base_sofr_pct": 4.50,
            }
        elif trial == 3:
            # Single floating TERM_LOAN 60 months + max +500 bps shock + zero capex/taxes
            shock_bps = 500
            facilities = [
                {
                    "facility_id": "TERM-01",
                    "name": "60-Month Floating Term Loan",
                    "lender": "First Commercial Bank",
                    "facility_type": "TERM_LOAN",
                    "opening_principal_usd": 750_000.99,
                    "rate_type": "FLOATING",
                    "spread_bps": 375,
                    "remaining_months": 60,
                }
            ]
            metrics = {
                "ebitda_usd": 620_000.00,
                "cash_usd": 310_000.00,
                "current_assets_usd": 520_000.00,
                "current_liabilities_usd": 210_000.00,
                "capex_usd": 0.0,
                "cash_taxes_usd": 0.0,
                "monthly_gmv_usd": 180_000.00,
                "base_sofr_pct": 5.25,
            }
        elif trial == 4:
            # Single RBF at boundary factor 1.05x / 5% GMV + 0% base SOFR + 0 EBITDA edge case
            shock_bps = 200
            facilities = [
                {
                    "facility_id": "RBF-01",
                    "name": "Low-Factor Revenue Advance",
                    "lender": "Shopify Capital",
                    "facility_type": "RBF",
                    "opening_principal_usd": 65_000.13,
                    "factor_rate": 1.05,
                    "remittance_pct_of_gmv": 5.0,
                }
            ]
            metrics = {
                "ebitda_usd": 0.0,
                "cash_usd": 250_000.00,
                "current_assets_usd": 400_000.00,
                "current_liabilities_usd": 200_000.00,
                "capex_usd": 0.0,
                "cash_taxes_usd": 0.0,
                "monthly_gmv_usd": 160_000.00,
                "base_sofr_pct": 0.0,
            }
        else:
            shock_bps = rng.choice([0, 100, 200, 300]) if trial % 4 == 0 else rng.randint(0, 500)

            n_fac = rng.randint(1, 4)
            if n_fac == 4 and trial % 2 == 0:
                chosen_types = list(FACILITY_TYPES)
                rng.shuffle(chosen_types)
            else:
                chosen_types = [rng.choice(FACILITY_TYPES) for _ in range(n_fac)]

            regime = trial % 10
            is_clean_regime = regime in (0, 3, 6)
            is_watch_regime = regime in (1, 7)

            facilities = []
            for f_idx, ftype in enumerate(chosen_types):
                force_zero_r = (
                    ftype in ("TERM_LOAN", "EQUIPMENT_LEASE")
                    and (trial + f_idx) % 9 == 0
                )
                force_od = (
                    ftype == "REVOLVER"
                    and not is_clean_regime
                    and not is_watch_regime
                    and rng.random() < 0.25
                )
                facilities.append(
                    _build_debt_facility(
                        fac_idx=f_idx,
                        ftype=ftype,
                        rng=rng,
                        force_zero_rate=force_zero_r,
                        force_overdraw=force_od,
                        allow_zero_drawn=(n_fac > 1),
                        force_nonzero_ds=(n_fac == 1),
                        base_sofr_pct=base_sofr_pct,
                    )
                )

            est_principal = sum(
                float(f.get("opening_principal_usd", f.get("drawn_balance_usd", 0.0)))
                for f in facilities
            )
            if is_clean_regime:
                ebitda_c = int(round(max(750_000.0, est_principal * 1.40) * 100)) + rng.randint(0, 40_000_000)
                cash_c = rng.randint(32_000_000, 120_000_000)
                curr_liab_c = rng.randint(15_000_000, 55_000_000)
                curr_assets_c = int(curr_liab_c * rng.uniform(1.75, 3.20))
                capex_c = rng.randint(0, max(100_000, ebitda_c // 20))
                taxes_c = rng.randint(0, max(100_000, ebitda_c // 20))
            elif is_watch_regime:
                ebitda_c = int(round(max(900_000.0, est_principal * 1.60) * 100)) + rng.randint(0, 30_000_000)
                cash_c = rng.randint(20_200_000, 21_800_000)  # +1% .. +9% above $200k -> WATCH
                curr_liab_c = rng.randint(15_000_000, 45_000_000)
                curr_assets_c = int(curr_liab_c * rng.uniform(1.80, 3.00))
                capex_c = rng.randint(0, max(100_000, ebitda_c // 25))
                taxes_c = rng.randint(0, max(100_000, ebitda_c // 25))
            else:
                ebitda_c = 0 if trial % 37 == 0 else rng.randint(4_000_000, 160_000_000)
                cash_c = rng.randint(2_500_000, 75_000_000)
                curr_liab_c = rng.randint(10_000_000, 95_000_000)
                curr_assets_c = rng.randint(8_000_000, 160_000_000)
                capex_c = rng.randint(0, 14_000_000)
                taxes_c = rng.randint(0, 11_000_000)

            metrics = {
                "ebitda_usd": _cents_to_usd(ebitda_c),
                "cash_usd": _cents_to_usd(cash_c),
                "current_assets_usd": _cents_to_usd(curr_assets_c),
                "current_liabilities_usd": _cents_to_usd(curr_liab_c),
                "capex_usd": _cents_to_usd(capex_c),
                "cash_taxes_usd": _cents_to_usd(taxes_c),
                "monthly_gmv_usd": _cents_to_usd(monthly_gmv_c),
                "base_sofr_pct": base_sofr_pct,
            }

        if shock_bps not in (0, 100, 200, 300):
            custom_shock_trials += 1
        if float(metrics["ebitda_usd"]) == 0.0:
            zero_ebitda_trials += 1

        seen_facility_counts.add(len(facilities))
        payload: dict[str, Any] = {
            "shop_name": f"Treasury Portfolio #{trial}",
            "period": f"2026-Q{(trial % 4) + 1}",
            "financial_metrics": metrics,
            "facilities": facilities,
        }

        payload_snap = copy.deepcopy(payload)
        res = audit_debt_covenants(payload, sofr_shock_bps=shock_bps)

        # 1) Zero input mutation (copy.deepcopy check)
        assert payload == payload_snap
        _assert_all_finite_numbers(res)

        assert res["schema_version"] == DEBT_SCHEMA_VERSION
        assert res["status"] in DEBT_COVENANTS_STATUSES
        assert int(res["sofr_shock_bps"]) == shock_bps
        assert res["deterministic"] is True
        assert res["offline"] is True
        assert res["free"] is True
        seen_statuses.add(str(res["status"]))

        ps = res["portfolio_summary"]
        facs_out = res["facilities"]
        covs_out = res["covenant_results"]
        scenarios = res["rate_shock_scenarios"]
        journal_entries = res["journal_entries"]
        alerts_out = res["alerts"]

        assert len(facs_out) == len(facilities) == int(ps["facility_count"])

        # 2) Amortization conservation (0c drift across every facility & every period)
        assert res["amortization_conservation_verified"] is True
        for fac in facs_out:
            ftype = str(fac["facility_type"])
            seen_facility_types.add(ftype)
            assert fac["schedule_conservation_verified"] is True
            sched = fac["amortization_schedule"]
            open_c = int(fac["opening_principal_cents"])

            if bool(fac["is_floating"]):
                floating_facilities += 1
            if fac["stated_rate_pct"] == 0.0:
                zero_rate_facilities += 1

            # Per-facility annual debt service conservation
            assert int(fac["annual_debt_service_cents"]) == (
                int(fac["annual_principal_cents"])
                + int(fac["annual_interest_cents"])
                + int(fac["annual_fees_cents"])
            )

            for r_idx, row in enumerate(sched):
                r_open = int(row["opening_balance_cents"])
                r_princ = int(row["principal_cents"])
                r_int = int(row["interest_cents"])
                r_fee = int(row["fee_cents"])
                r_iof = int(row["interest_or_fee_cents"])
                r_pmt = int(row["payment_cents"])
                r_end = int(row["ending_balance_cents"])
                assert r_open >= 0 and r_princ >= 0 and r_int >= 0 and r_fee >= 0 and r_end >= 0
                assert r_open - r_princ == r_end
                assert r_iof == r_int + r_fee
                assert r_pmt == r_princ + r_iof
                if r_idx > 0:
                    assert r_open == int(sched[r_idx - 1]["ending_balance_cents"])

            if ftype in ("TERM_LOAN", "EQUIPMENT_LEASE", "RBF"):
                assert sum(int(r["principal_cents"]) for r in sched) == open_c
                if open_c > 0:
                    assert len(sched) >= 1
                    assert int(sched[0]["opening_balance_cents"]) == open_c
                    assert int(sched[-1]["ending_balance_cents"]) == 0
                else:
                    assert sched == []
                assert sum(int(r["payment_cents"]) for r in sched) == int(fac["total_payback_cents"])
                assert int(fac["total_payback_cents"]) == (
                    open_c + int(fac["total_interest_cents"]) + int(fac["total_fee_cents"])
                )
                if ftype == "RBF":
                    assert sum(int(r["fee_cents"]) for r in sched) == int(fac["total_fee_cents"])
                    assert float(fac["effective_apr_pct"]) >= 0.0
                    assert float(fac["effective_ear_pct"]) >= float(fac["effective_apr_pct"])
                else:
                    assert sum(int(r["interest_cents"]) for r in sched) == int(fac["total_interest_cents"])
            else:  # REVOLVER
                assert len(sched) == 12
                assert sum(int(r["interest_cents"]) for r in sched) == int(fac["annual_interest_cents"])
                assert sum(int(r["fee_cents"]) for r in sched) == int(fac["annual_fees_cents"])
                eff_lim_c = min(int(fac["commitment_cents"]), int(fac["borrowing_base_cents"]))
                drawn_c = int(fac["drawn_balance_cents"])
                assert int(fac["availability_cents"]) == max(0, eff_lim_c - drawn_c)
                assert int(fac["overdraw_cents"]) == max(0, drawn_c - eff_lim_c)
                if int(fac["overdraw_cents"]) > 0:
                    overdraw_facilities += 1
                if drawn_c == 0:
                    zero_drawn_revolvers += 1

        # 3) Portfolio debt-service & total-debt conservation (0c drift)
        assert res["debt_service_conservation_verified"] is True
        expected_total_debt_c = sum(int(f["opening_principal_cents"]) for f in facs_out)
        assert int(ps["total_debt_cents"]) == expected_total_debt_c
        assert int(ps["floating_debt_cents"]) + int(ps["fixed_debt_cents"]) == expected_total_debt_c
        assert int(ps["annual_principal_cents"]) == sum(int(f["annual_principal_cents"]) for f in facs_out)
        assert int(ps["annual_interest_cents"]) == sum(int(f["annual_interest_cents"]) for f in facs_out)
        assert int(ps["annual_fees_cents"]) == sum(int(f["annual_fees_cents"]) for f in facs_out)
        assert int(ps["annual_debt_service_cents"]) == (
            int(ps["annual_principal_cents"])
            + int(ps["annual_interest_cents"])
            + int(ps["annual_fees_cents"])
        )
        assert int(ps["annual_debt_service_cents"]) == sum(
            int(f["annual_debt_service_cents"]) for f in facs_out
        )

        # 4) Monthly CPA debt-service journal balance (0c drift)
        assert res["journal_balanced"] is True
        sum_dr = sum(int(e["debit_cents"]) for e in journal_entries)
        sum_cr = sum(int(e["credit_cents"]) for e in journal_entries)
        assert sum_dr == sum_cr
        assert sum_dr == int(res["total_debits_cents"]) == int(res["total_credits_cents"])
        assert sum_dr == int(ps["monthly_debt_service_cents"])
        for entry in journal_entries:
            acct_code = str(entry["account_code"])
            assert acct_code in DEBT_CHART_OF_ACCOUNTS
            seen_journal_accounts.add(acct_code)

        # Covenants & alerts sanity
        for cov in covs_out:
            assert str(cov["code"]) in COVENANT_CODES
        for alert in alerts_out:
            a_code = str(alert["code"])
            assert a_code in DEBT_ALERT_CODES
            seen_alerts.add(a_code)

        # 5) Rate-Shock Monotonicity across +0/+100/+200/+300 bps ladder (and full sorted ladder)
        by_shock = {int(sc["shock_bps"]): sc for sc in scenarios}
        assert {0, 100, 200, 300} <= set(by_shock.keys())
        assert shock_bps in by_shock
        assert by_shock[shock_bps]["is_active_scenario"] is True
        assert int(by_shock[shock_bps]["annual_interest_cents"]) == int(ps["annual_interest_cents"])
        assert by_shock[shock_bps]["dscr"] == ps["dscr"]

        # Full sorted ladder monotonicity
        for s_idx in range(1, len(scenarios)):
            prev_sc = scenarios[s_idx - 1]
            curr_sc = scenarios[s_idx]
            assert int(curr_sc["shock_bps"]) > int(prev_sc["shock_bps"])
            assert int(curr_sc["annual_interest_cents"]) >= int(prev_sc["annual_interest_cents"])
            assert int(curr_sc["annual_debt_service_cents"]) >= int(prev_sc["annual_debt_service_cents"])
            assert curr_sc["dscr"] is not None and prev_sc["dscr"] is not None
            assert float(curr_sc["dscr"]) <= float(prev_sc["dscr"])
            assert int(curr_sc["ebitda_cushion_cents"]) <= int(prev_sc["ebitda_cushion_cents"])

        # Explicit +0/+100/+200/+300 bps monotonicity inequalities
        assert (
            int(by_shock[300]["annual_interest_cents"])
            >= int(by_shock[200]["annual_interest_cents"])
            >= int(by_shock[100]["annual_interest_cents"])
            >= int(by_shock[0]["annual_interest_cents"])
        )
        assert (
            float(by_shock[300]["dscr"])
            <= float(by_shock[200]["dscr"])
            <= float(by_shock[100]["dscr"])
            <= float(by_shock[0]["dscr"])
        )
        if int(by_shock[300]["annual_interest_cents"]) > int(by_shock[0]["annual_interest_cents"]):
            strict_floating_interest_increases += 1
        if float(by_shock[300]["dscr"]) < float(by_shock[0]["dscr"]):
            strict_floating_dscr_decreases += 1

        # 6) 64-hex RFC-6962 debt_merkle_root validity, repeat determinism & facility permutation invariance
        merkle_root = res["debt_merkle_root"]
        assert isinstance(merkle_root, str)
        assert len(merkle_root) == 64
        assert set(merkle_root) <= _HEX_CHARS

        res_repeat = audit_debt_covenants(payload, sofr_shock_bps=shock_bps)
        assert payload == payload_snap
        assert res_repeat["debt_merkle_root"] == merkle_root
        assert res_repeat["portfolio_summary"] == ps
        assert res_repeat["rate_shock_scenarios"] == scenarios

        if len(facilities) >= 2:
            perm_payload = copy.deepcopy(payload)
            perm_facs = list(perm_payload["facilities"])
            rng.shuffle(perm_facs)
            if perm_facs == perm_payload["facilities"]:
                perm_facs.reverse()
            perm_payload["facilities"] = perm_facs
            perm_snap = copy.deepcopy(perm_payload)
            res_perm = audit_debt_covenants(perm_payload, sofr_shock_bps=shock_bps)
            assert perm_payload == perm_snap
            assert res_perm["debt_merkle_root"] == merkle_root
            assert res_perm["portfolio_summary"] == ps
            permutation_invariance_verified += 1

    assert seen_facility_types == set(FACILITY_TYPES)
    assert seen_facility_counts == {1, 2, 3, 4}
    assert seen_statuses == set(DEBT_COVENANTS_STATUSES)
    assert seen_alerts == set(DEBT_ALERT_CODES)
    assert {"1000", "2150", "2160", "2170", "7100", "7110"} <= seen_journal_accounts
    assert zero_rate_facilities >= 15
    assert floating_facilities >= 70
    assert overdraw_facilities >= 8
    assert zero_drawn_revolvers >= 3
    assert custom_shock_trials >= 50
    assert strict_floating_interest_increases >= 60
    assert strict_floating_dscr_decreases >= 40
    assert zero_ebitda_trials >= 2
    assert permutation_invariance_verified >= 90


# ---------------------------------------------------------------------------
# 20. ASC 606 Deferred Revenue Waterfall & Multi-Element SSP (140 trials)
# ---------------------------------------------------------------------------

_REVREC_TARGET_TERMS: tuple[int, ...] = (3, 5, 7, 11, 13, 18, 24)
_REVREC_EXTRA_TERMS: tuple[int, ...] = (1, 6, 12, 17, 19, 30, 36)
_REVREC_CUSTOMERS: tuple[str, ...] = (
    "Northstar Retail Group",
    "Meridian Commerce Corp",
    "Artisan Roasters Co",
    "Harbor Gift Card Cohort",
    "Summit Omnichannel LLC",
    "Cascade Brands Holdings",
)


def _revrec_period(month_index: int) -> str:
    """Convert an absolute month index (`year * 12 + (month - 1)`) to `YYYY-MM`."""
    year, m0 = divmod(month_index, 12)
    return f"{year:04d}-{m0 + 1:02d}"


def _build_revrec_obligation(
    *,
    contract_idx: int,
    ob_idx: int,
    method: str,
    billing_idx: int,
    ssp_c: int,
    est_alloc_c: int,
    rng: random.Random,
    force_term: int | None = None,
    force_zero_breakage: bool = False,
    force_breakage_cap: bool = False,
    force_clean: bool = False,
) -> dict[str, Any]:
    """Construct one randomized valid ASC 606 performance obligation."""
    ob_id = f"C{contract_idx + 1}-POB-{ob_idx + 1}"
    base: dict[str, Any] = {
        "obligation_id": ob_id,
        "name": f"{method.replace('_', ' ').title()} Obligation {ob_id}",
        "recognition_method": method,
        "ssp_usd": _cents_to_usd(ssp_c),
    }

    if method == "POINT_IN_TIME":
        delivered = True if force_clean else (rng.random() < 0.75)
        base["delivered"] = delivered
        if delivered or rng.random() < 0.5:
            base["delivery_period"] = _revrec_period(billing_idx + rng.randint(0, 5))
        return base

    if method == "MILESTONE":
        completed = True if force_clean else (rng.random() < 0.70)
        base["milestone_completed"] = completed
        if completed or rng.random() < 0.5:
            base["milestone_period"] = _revrec_period(billing_idx + rng.randint(0, 5))
        return base

    if method == "RATABLE_MONTHLY":
        if force_term is not None:
            term = force_term
        elif force_clean:
            term = rng.choice([3, 5, 6, 7, 11, 12])
        elif rng.random() < 0.78:
            term = rng.choice(_REVREC_TARGET_TERMS)
        else:
            term = rng.choice(_REVREC_EXTRA_TERMS)
        start_offset = 0 if force_clean else rng.randint(0, 3)
        base["start_period"] = _revrec_period(billing_idx + start_offset)
        base["term_months"] = term
        return base

    # GIFT_CARD_BREAKAGE
    if force_zero_breakage:
        brk_pct = 0.0
    elif force_breakage_cap:
        brk_pct = round(rng.uniform(8.0, 15.0), 2)
    else:
        brk_pct = round(rng.uniform(1.0, 15.0), 2)
    base["breakage_rate_pct"] = brk_pct

    redemptions: list[dict[str, Any]] = []
    if force_breakage_cap and est_alloc_c > 0:
        # Exceed unredeemed liability across 3 months so proportional breakage cap triggers
        n_red = 3
        total_red_c = int(est_alloc_c * rng.uniform(0.98, 1.25))
        part = max(100, total_red_c // n_red)
        for r_i in range(n_red):
            redemptions.append(
                {
                    "period": _revrec_period(billing_idx + r_i),
                    "amount_usd": _cents_to_usd(part if r_i < n_red - 1 else max(100, total_red_c - part * (n_red - 1))),
                }
            )
    elif rng.random() < 0.14:
        # Zero redemptions edge case (100% unredeemed gift card liability)
        redemptions = []
    else:
        n_red = rng.randint(1, 5)
        max_pool_c = max(10_000, int(est_alloc_c * rng.uniform(0.20, 0.85)))
        offsets = sorted(rng.sample(range(0, 7), k=min(n_red, 7)))
        remaining_budget = max_pool_c
        for idx_o, off in enumerate(offsets):
            if idx_o == len(offsets) - 1:
                amt_c = max(100, remaining_budget)
            else:
                amt_c = rng.randint(100, max(100, remaining_budget // (len(offsets) - idx_o)))
                remaining_budget = max(100, remaining_budget - amt_c)
            redemptions.append(
                {
                    "period": _revrec_period(billing_idx + off),
                    "amount_usd": _cents_to_usd(amt_c),
                }
            )

    base["redemptions"] = redemptions
    return base


def test_rev_rec_asc606_invariants_140_trials() -> None:
    rng = random.Random(20260921)

    seen_methods: set[str] = set()
    seen_contract_counts: set[int] = set()
    seen_ratable_terms: set[int] = set()
    seen_statuses: set[str] = set()
    seen_alerts: set[str] = set()
    seen_journal_accounts: set[str] = set()

    bundle_discount_contracts = 0
    bundle_premium_contracts = 0
    undelivered_pit_count = 0
    incomplete_milestone_count = 0
    zero_breakage_gc_count = 0
    positive_breakage_gc_count = 0
    breakage_cap_triggered_count = 0
    credit_memo_contracts = 0
    full_refund_contracts = 0
    future_credit_memo_trials = 0
    positive_lt_deferred_trials = 0
    positive_st_deferred_trials = 0
    permutation_invariance_verified = 0

    for trial in range(140):
        base_idx = 2026 * 12 + rng.randint(0, 8)  # 2026-01 .. 2026-09
        contracts: list[dict[str, Any]] = []

        if trial == 0:
            # 4-contract kitchen sink: discount bundle + 24m ST/LT + gift card w/ CM + premium undelivered bundle
            report_period = _revrec_period(base_idx + 2)
            contracts = [
                {
                    "contract_id": "CTR-001",
                    "customer_name": _REVREC_CUSTOMERS[0],
                    "billing_period": _revrec_period(base_idx),
                    "contract_value_usd": 37_111.17,
                    "credit_memos": [],
                    "obligations": [
                        {
                            "obligation_id": "C1-POB-1",
                            "name": "POS Hardware Kit",
                            "recognition_method": "POINT_IN_TIME",
                            "delivery_period": _revrec_period(base_idx),
                            "delivered": True,
                            "ssp_usd": 9_137.03,
                        },
                        {
                            "obligation_id": "C1-POB-2",
                            "name": "Implementation Milestone",
                            "recognition_method": "MILESTONE",
                            "milestone_period": _revrec_period(base_idx + 1),
                            "milestone_completed": True,
                            "ssp_usd": 4_821.11,
                        },
                        {
                            "obligation_id": "C1-POB-3",
                            "name": "7-Month Prime SaaS",
                            "recognition_method": "RATABLE_MONTHLY",
                            "start_period": _revrec_period(base_idx),
                            "term_months": 7,
                            "ssp_usd": 29_999.97,
                        },
                    ],
                },
                {
                    "contract_id": "CTR-002",
                    "customer_name": _REVREC_CUSTOMERS[1],
                    "billing_period": _revrec_period(base_idx + 1),
                    "contract_value_usd": 49_999.99,
                    "credit_memos": [],
                    "obligations": [
                        {
                            "obligation_id": "C2-POB-1",
                            "name": "24-Month Enterprise SaaS",
                            "recognition_method": "RATABLE_MONTHLY",
                            "start_period": _revrec_period(base_idx + 1),
                            "term_months": 24,
                            "ssp_usd": 49_999.99,
                        }
                    ],
                },
                {
                    "contract_id": "CTR-003",
                    "customer_name": _REVREC_CUSTOMERS[3],
                    "billing_period": _revrec_period(base_idx),
                    "contract_value_usd": 14_500.00,
                    "credit_memos": [
                        {
                            "memo_id": "CM-001",
                            "period": _revrec_period(base_idx + 2),
                            "amount_usd": 500.00,
                            "reason": "Partial batch refund",
                        }
                    ],
                    "obligations": [
                        {
                            "obligation_id": "C3-POB-1",
                            "name": "Gift Card Pool",
                            "recognition_method": "GIFT_CARD_BREAKAGE",
                            "breakage_rate_pct": 8.5,
                            "ssp_usd": 14_000.00,
                            "redemptions": [
                                {"period": _revrec_period(base_idx), "amount_usd": 2_250.33},
                                {"period": _revrec_period(base_idx + 1), "amount_usd": 3_410.17},
                                {"period": _revrec_period(base_idx + 2), "amount_usd": 4_125.50},
                            ],
                        }
                    ],
                },
                {
                    "contract_id": "CTR-004",
                    "customer_name": _REVREC_CUSTOMERS[4],
                    "billing_period": _revrec_period(base_idx + 2),
                    "contract_value_usd": 24_000.00,
                    "credit_memos": [],
                    "obligations": [
                        {
                            "obligation_id": "C4-POB-1",
                            "name": "Pending Hardware Delivery",
                            "recognition_method": "POINT_IN_TIME",
                            "delivered": False,
                            "ssp_usd": 12_000.00,
                        },
                        {
                            "obligation_id": "C4-POB-2",
                            "name": "Open Go-Live Milestone",
                            "recognition_method": "MILESTONE",
                            "milestone_completed": False,
                            "ssp_usd": 8_000.00,
                        },
                    ],
                },
            ]
        elif trial == 1:
            # Clean AUDIT_READY single contract (11-month prime ratable, exact SSP, no LT deferred)
            report_period = _revrec_period(base_idx + 2)
            contracts = [
                {
                    "contract_id": "CTR-001",
                    "customer_name": _REVREC_CUSTOMERS[2],
                    "billing_period": _revrec_period(base_idx),
                    "contract_value_usd": 22_000.07,
                    "credit_memos": [],
                    "obligations": [
                        {
                            "obligation_id": "C1-POB-1",
                            "name": "11-Month Prime Subscription",
                            "recognition_method": "RATABLE_MONTHLY",
                            "start_period": _revrec_period(base_idx),
                            "term_months": 11,
                            "ssp_usd": 22_000.07,
                        }
                    ],
                }
            ]
        elif trial == 2:
            # Full credit memo (net_tx == 0) + 0% breakage GC + 13-month prime ratable
            report_period = _revrec_period(base_idx + 1)
            contracts = [
                {
                    "contract_id": "CTR-001",
                    "customer_name": _REVREC_CUSTOMERS[0],
                    "billing_period": _revrec_period(base_idx),
                    "contract_value_usd": 12_500.00,
                    "credit_memos": [
                        {
                            "memo_id": "CM-FULL",
                            "period": _revrec_period(base_idx + 1),
                            "amount_usd": 12_500.00,
                            "reason": "Full pre-launch cancellation",
                        }
                    ],
                    "obligations": [
                        {
                            "obligation_id": "C1-POB-1",
                            "name": "Cancelled SaaS Subscription",
                            "recognition_method": "RATABLE_MONTHLY",
                            "start_period": _revrec_period(base_idx),
                            "term_months": 13,
                            "ssp_usd": 12_500.00,
                        }
                    ],
                },
                {
                    "contract_id": "CTR-002",
                    "customer_name": _REVREC_CUSTOMERS[3],
                    "billing_period": _revrec_period(base_idx),
                    "contract_value_usd": 9_000.00,
                    "credit_memos": [],
                    "obligations": [
                        {
                            "obligation_id": "C2-POB-1",
                            "name": "Zero-Breakage Gift Cards",
                            "recognition_method": "GIFT_CARD_BREAKAGE",
                            "breakage_rate_pct": 0.0,
                            "ssp_usd": 9_000.00,
                            "redemptions": [
                                {"period": _revrec_period(base_idx), "amount_usd": 3_000.00},
                                {"period": _revrec_period(base_idx + 1), "amount_usd": 2_500.00},
                            ],
                        }
                    ],
                },
                {
                    "contract_id": "CTR-003",
                    "customer_name": _REVREC_CUSTOMERS[5],
                    "billing_period": _revrec_period(base_idx),
                    "contract_value_usd": 31_333.33,
                    "credit_memos": [],
                    "obligations": [
                        {
                            "obligation_id": "C3-POB-1",
                            "name": "13-Month Prime Plan",
                            "recognition_method": "RATABLE_MONTHLY",
                            "start_period": _revrec_period(base_idx),
                            "term_months": 13,
                            "ssp_usd": 31_333.33,
                        }
                    ],
                },
            ]
        elif trial == 3:
            # Breakage-cap-triggered GC (15%) + 3m & 5m prime ratables + future credit memo after report_period
            report_period = _revrec_period(base_idx + 1)
            contracts = [
                {
                    "contract_id": "CTR-001",
                    "customer_name": _REVREC_CUSTOMERS[3],
                    "billing_period": _revrec_period(base_idx),
                    "contract_value_usd": 10_000.00,
                    "credit_memos": [],
                    "obligations": [
                        {
                            "obligation_id": "C1-POB-1",
                            "name": "Capped Gift Card Cohort",
                            "recognition_method": "GIFT_CARD_BREAKAGE",
                            "breakage_rate_pct": 15.0,
                            "ssp_usd": 10_000.00,
                            "redemptions": [
                                {"period": _revrec_period(base_idx), "amount_usd": 4_500.00},
                                {"period": _revrec_period(base_idx + 1), "amount_usd": 4_800.00},
                                {"period": _revrec_period(base_idx + 2), "amount_usd": 2_000.00},
                            ],
                        }
                    ],
                },
                {
                    "contract_id": "CTR-002",
                    "customer_name": _REVREC_CUSTOMERS[1],
                    "billing_period": _revrec_period(base_idx),
                    "contract_value_usd": 25_000.03,
                    "credit_memos": [
                        {
                            "memo_id": "CM-FUTURE",
                            "period": _revrec_period(base_idx + 4),
                            "amount_usd": 2_500.00,
                            "reason": "Scheduled post-report-period volume rebate",
                        }
                    ],
                    "obligations": [
                        {
                            "obligation_id": "C2-POB-1",
                            "name": "3-Month Prime Sprint",
                            "recognition_method": "RATABLE_MONTHLY",
                            "start_period": _revrec_period(base_idx),
                            "term_months": 3,
                            "ssp_usd": 10_000.00,
                        },
                        {
                            "obligation_id": "C2-POB-2",
                            "name": "5-Month Prime Retainer",
                            "recognition_method": "RATABLE_MONTHLY",
                            "start_period": _revrec_period(base_idx + 1),
                            "term_months": 5,
                            "ssp_usd": 16_000.00,
                        },
                    ],
                },
            ]
        elif trial == 4:
            # 18-month ratable + report_period BEFORE second contract's future billing_period
            report_period = _revrec_period(base_idx + 1)
            contracts = [
                {
                    "contract_id": "CTR-001",
                    "customer_name": _REVREC_CUSTOMERS[4],
                    "billing_period": _revrec_period(base_idx),
                    "contract_value_usd": 36_001.19,
                    "credit_memos": [],
                    "obligations": [
                        {
                            "obligation_id": "C1-POB-1",
                            "name": "18-Month Cloud Subscription",
                            "recognition_method": "RATABLE_MONTHLY",
                            "start_period": _revrec_period(base_idx),
                            "term_months": 18,
                            "ssp_usd": 36_001.19,
                        }
                    ],
                },
                {
                    "contract_id": "CTR-002",
                    "customer_name": _REVREC_CUSTOMERS[5],
                    "billing_period": _revrec_period(base_idx + 4),
                    "contract_value_usd": 18_000.00,
                    "credit_memos": [],
                    "obligations": [
                        {
                            "obligation_id": "C2-POB-1",
                            "name": "Future Hardware Shipment",
                            "recognition_method": "POINT_IN_TIME",
                            "delivery_period": _revrec_period(base_idx + 4),
                            "delivered": True,
                            "ssp_usd": 6_000.00,
                        },
                        {
                            "obligation_id": "C2-POB-2",
                            "name": "Future 7-Month Plan",
                            "recognition_method": "RATABLE_MONTHLY",
                            "start_period": _revrec_period(base_idx + 4),
                            "term_months": 7,
                            "ssp_usd": 14_000.00,
                        },
                    ],
                },
            ]
        else:
            force_clean = trial % 10 == 1
            n_contracts = 1 if force_clean else rng.randint(1, 4)
            report_offset = rng.randint(0, 3) if force_clean else rng.randint(-1, 14)
            report_period = _revrec_period(base_idx + report_offset)

            for c_idx in range(n_contracts):
                bill_idx = base_idx if force_clean else (base_idx + rng.randint(0, 4))
                gross_c = rng.randint(200_000, 12_000_000)  # $2,000.00 .. $120,000.00

                credit_memos: list[dict[str, Any]] = []
                total_cm_c = 0
                if not force_clean and rng.random() < 0.48:
                    if rng.random() < 0.06:
                        # Exact full refund -> net_transaction_price == 0
                        cm_c = gross_c
                        credit_memos.append(
                            {
                                "memo_id": f"CM-{c_idx + 1}-01",
                                "period": _revrec_period(bill_idx + rng.randint(0, 4)),
                                "amount_usd": _cents_to_usd(cm_c),
                                "reason": "Full contract cancellation refund",
                            }
                        )
                        total_cm_c = cm_c
                    else:
                        n_cms = rng.randint(1, 2)
                        max_cm_budget = max(1_000, int(gross_c * 0.30))
                        rem_cm = max_cm_budget
                        for cm_i in range(n_cms):
                            cm_c = rng.randint(500, max(500, rem_cm // (n_cms - cm_i)))
                            rem_cm = max(500, rem_cm - cm_c)
                            total_cm_c += cm_c
                            credit_memos.append(
                                {
                                    "memo_id": f"CM-{c_idx + 1}-{cm_i + 1:02d}",
                                    "period": _revrec_period(bill_idx + rng.randint(0, 6)),
                                    "amount_usd": _cents_to_usd(cm_c),
                                    "reason": "Partial billing adjustment / credit memo",
                                }
                            )

                net_tx_c = gross_c - total_cm_c
                n_obs = 1 if force_clean else (rng.randint(2, 4) if rng.random() < 0.60 else 1)

                # Choose obligation methods
                if force_clean:
                    ob_methods = [rng.choice(["POINT_IN_TIME", "MILESTONE", "RATABLE_MONTHLY"])]
                elif n_obs == 1:
                    ob_methods = [rng.choice(RECOGNITION_METHODS)]
                else:
                    ob_methods = [rng.choice(RECOGNITION_METHODS) for _ in range(n_obs)]

                # Choose SSPs exercising bundled discounts, bundled premiums, and exact matches
                if n_obs == 1:
                    ssp_list = [max(10_000, net_tx_c) if net_tx_c > 0 else gross_c]
                else:
                    raw_weights = [rng.randint(10_001, 500_007) for _ in range(n_obs)]
                    if net_tx_c == 0:
                        ssp_list = raw_weights
                    else:
                        pricing_mode = (trial + c_idx) % 5
                        if pricing_mode in (0, 1, 2):
                            # Bundled discount: total_ssp > net_tx
                            target_total_ssp = int(net_tx_c * rng.uniform(1.06, 1.38))
                        elif pricing_mode == 3:
                            # Bundled premium: total_ssp < net_tx
                            target_total_ssp = max(n_obs * 100, int(net_tx_c * rng.uniform(0.75, 0.94)))
                        else:
                            # Exact SSP match
                            target_total_ssp = net_tx_c
                        w_sum = sum(raw_weights)
                        ssp_list = [
                            max(100, int((target_total_ssp * w) // w_sum))
                            for w in raw_weights
                        ]
                        if pricing_mode == 4:
                            diff = target_total_ssp - sum(ssp_list)
                            ssp_list[0] = max(100, ssp_list[0] + diff)

                obs_list: list[dict[str, Any]] = []
                ssp_sum = sum(ssp_list)
                for o_idx, (m_kind, ssp_c) in enumerate(zip(ob_methods, ssp_list, strict=True)):
                    est_alloc_c = (
                        int((net_tx_c * ssp_c) // ssp_sum) if (net_tx_c > 0 and ssp_sum > 0) else 0
                    )
                    force_term = (
                        _REVREC_TARGET_TERMS[(trial + c_idx + o_idx) % len(_REVREC_TARGET_TERMS)]
                        if (m_kind == "RATABLE_MONTHLY" and not force_clean and trial % 3 == 0)
                        else None
                    )
                    obs_list.append(
                        _build_revrec_obligation(
                            contract_idx=c_idx,
                            ob_idx=o_idx,
                            method=m_kind,
                            billing_idx=bill_idx,
                            ssp_c=ssp_c,
                            est_alloc_c=est_alloc_c,
                            rng=rng,
                            force_term=force_term,
                            force_zero_breakage=(m_kind == "GIFT_CARD_BREAKAGE" and (trial + o_idx) % 7 == 0),
                            force_breakage_cap=(m_kind == "GIFT_CARD_BREAKAGE" and (trial + o_idx) % 5 == 0),
                            force_clean=force_clean,
                        )
                    )

                contracts.append(
                    {
                        "contract_id": f"CTR-{trial:03d}-{c_idx + 1:02d}",
                        "customer_name": _REVREC_CUSTOMERS[(trial + c_idx) % len(_REVREC_CUSTOMERS)],
                        "description": f"ASC 606 Contract #{trial}-{c_idx + 1}",
                        "billing_period": _revrec_period(bill_idx),
                        "contract_value_usd": _cents_to_usd(gross_c),
                        "credit_memos": credit_memos,
                        "obligations": obs_list,
                    }
                )

        seen_contract_counts.add(len(contracts))
        payload: dict[str, Any] = {
            "shop_name": f"RevRec Commerce Studio #{trial}",
            "report_period": report_period,
            "contracts": contracts,
        }

        payload_snap = copy.deepcopy(payload)
        res = run_rev_rec_waterfall(payload)

        # 1) Zero input mutation (copy.deepcopy check)
        assert payload == payload_snap
        _assert_all_finite_numbers(res)

        assert res["schema_version"] == REVREC_SCHEMA_VERSION
        assert res["status"] in REV_REC_STATUSES
        assert res["report_period"] == report_period
        assert res["deterministic"] is True
        assert res["offline"] is True
        assert res["free"] is True
        seen_statuses.add(str(res["status"]))

        ps = res["period_summary"]
        contracts_out = res["contracts"]
        rollforward = res["monthly_rollforward"]
        journal_entries = res["journal_entries"]
        alerts_out = res["alerts"]

        assert len(contracts_out) == len(contracts) == int(ps["contract_count"])

        # 2) ASC 606 Step 4 SSP Conservation (0c drift on EVERY contract)
        assert res["ssp_conservation_verified"] is True
        # 3) ASC 606 Step 5 Recognition Conservation (0c drift on EVERY obligation)
        assert res["recognition_conservation_verified"] is True

        total_all_sched_rec_c = 0
        total_all_rem_unsched_c = 0
        has_future_cm = False

        for c_out in contracts_out:
            assert c_out["ssp_conservation_verified"] is True
            assert c_out["recognition_conservation_verified"] is True

            gross_c = int(c_out["gross_contract_value_cents"])
            cm_c = int(c_out["credit_memos_cents"])
            net_c = int(c_out["net_transaction_price_cents"])
            assert net_c == gross_c - cm_c
            assert sum(int(m["amount_cents"]) for m in c_out["credit_memos"]) == cm_c

            if cm_c > 0:
                credit_memo_contracts += 1
            if cm_c == gross_c and gross_c > 0:
                full_refund_contracts += 1
            if any(str(m["period"]) > report_period for m in c_out["credit_memos"]):
                has_future_cm = True

            obs_out = c_out["obligations"]
            assert sum(int(ob["allocated_price_cents"]) for ob in obs_out) == net_c
            assert sum(int(ob["ssp_cents"]) for ob in obs_out) == int(c_out["total_ssp_cents"])
            if int(c_out["total_ssp_cents"]) > 0:
                assert sum(int(ob["ssp_share_bps"]) for ob in obs_out) == 10_000

            if len(obs_out) > 1:
                if int(c_out["bundle_discount_cents"]) > 0:
                    bundle_discount_contracts += 1
                elif int(c_out["bundle_discount_cents"]) < 0:
                    bundle_premium_contracts += 1

            # Per-contract ST + LT deferred liability split conservation
            assert (
                int(c_out["short_term_deferred_cents"]) + int(c_out["long_term_deferred_cents"])
                == int(c_out["ending_deferred_cents"])
            )

            for ob in obs_out:
                method = str(ob["recognition_method"])
                seen_methods.add(method)
                assert ob["conservation_verified"] is True

                alloc_c = int(ob["allocated_price_cents"])
                rem_c = int(ob["remaining_deferred_cents"])
                sched = ob["schedule"]
                sched_sum = sum(int(s["recognized_cents"]) for s in sched)
                assert sched_sum == int(ob["total_scheduled_recognized_cents"])
                assert sched_sum + rem_c == alloc_c
                assert rem_c >= 0

                total_all_sched_rec_c += sched_sum
                total_all_rem_unsched_c += rem_c

                if method == "RATABLE_MONTHLY":
                    term_m = int(ob["term_months"])
                    seen_ratable_terms.add(term_m)
                    assert len(sched) == term_m
                    assert rem_c == 0
                    assert sched_sum == alloc_c
                    recs = [int(s["recognized_cents"]) for s in sched]
                    assert max(recs) - min(recs) <= 1
                elif method == "POINT_IN_TIME":
                    if bool(ob["delivered"]):
                        assert sched_sum == alloc_c and rem_c == 0
                    else:
                        undelivered_pit_count += 1
                        assert sched_sum == 0 and rem_c == alloc_c
                elif method == "MILESTONE":
                    if bool(ob["milestone_completed"]):
                        assert sched_sum == alloc_c and rem_c == 0
                    else:
                        incomplete_milestone_count += 1
                        assert sched_sum == 0 and rem_c == alloc_c
                else:  # GIFT_CARD_BREAKAGE
                    if ob["breakage_rate_pct"] == 0.0:
                        zero_breakage_gc_count += 1
                    elif float(ob["breakage_rate_pct"]) > 0.0:
                        positive_breakage_gc_count += 1
                    if bool(ob["breakage_cap_triggered"]):
                        breakage_cap_triggered_count += 1
                    for s in sched:
                        assert int(s["recognized_cents"]) == (
                            int(s["redemption_cents"]) + int(s["breakage_cents"])
                        )
                    assert sched_sum <= alloc_c

        if has_future_cm:
            future_credit_memo_trials += 1

        # 4) Monthly Rollforward Conservation & Period Continuity (0c drift across EVERY month)
        assert res["rollforward_conservation_verified"] is True
        assert len(rollforward) >= 1
        assert int(rollforward[0]["beginning_deferred_cents"]) == 0
        report_rows: list[dict[str, Any]] = []
        for idx_r, row in enumerate(rollforward):
            assert row["rollforward_verified"] is True
            beg_c = int(row["beginning_deferred_cents"])
            bill_c = int(row["billings_cents"])
            cm_c = int(row["credit_memos_cents"])
            rec_c = int(row["recognized_cents"])
            end_c = int(row["ending_deferred_cents"])
            assert beg_c + bill_c - cm_c - rec_c == end_c
            assert int(row["net_billings_cents"]) == bill_c - cm_c
            if idx_r > 0:
                assert beg_c == int(rollforward[idx_r - 1]["ending_deferred_cents"])
            if bool(row["is_report_period"]):
                report_rows.append(row)

        assert len(report_rows) == 1
        rep_row = report_rows[0]
        assert rep_row["period"] == report_period
        assert int(rep_row["beginning_deferred_cents"]) == int(ps["beginning_deferred_cents"])
        assert int(rep_row["billings_cents"]) == int(ps["period_billings_cents"])
        assert int(rep_row["credit_memos_cents"]) == int(ps["period_credit_memos_cents"])
        assert int(rep_row["recognized_cents"]) == int(ps["period_recognized_cents"])
        assert int(rep_row["ending_deferred_cents"]) == int(ps["ending_deferred_cents"])

        # Whole-horizon rollforward totals vs contract & obligation aggregates
        assert sum(int(r["billings_cents"]) for r in rollforward) == int(
            ps["total_gross_contract_value_cents"]
        )
        assert sum(int(r["credit_memos_cents"]) for r in rollforward) == int(
            ps["total_credit_memos_cents"]
        )
        assert sum(int(r["recognized_cents"]) for r in rollforward) == total_all_sched_rec_c
        assert int(rollforward[-1]["ending_deferred_cents"]) == total_all_rem_unsched_c

        # 5) Short-Term + Long-Term Deferred Liability Split Conservation (0c drift)
        assert res["liability_split_verified"] is True
        st_c = int(ps["short_term_deferred_cents"])
        lt_c = int(ps["long_term_deferred_cents"])
        end_def_c = int(ps["ending_deferred_cents"])
        assert st_c + lt_c == end_def_c
        assert st_c == sum(int(c["short_term_deferred_cents"]) for c in contracts_out)
        assert lt_c == sum(int(c["long_term_deferred_cents"]) for c in contracts_out)
        assert end_def_c == sum(int(c["ending_deferred_cents"]) for c in contracts_out)
        if st_c > 0:
            positive_st_deferred_trials += 1
        if lt_c > 0:
            positive_lt_deferred_trials += 1

        # 6) Balanced CPA ASC 606 Double-Entry Period Journal (0c drift)
        assert res["journal_balanced"] is True
        sum_dr = 0
        sum_cr = 0
        for je in journal_entries:
            assert je["balanced"] is True
            e_dr = sum(int(ln["debit_cents"]) for ln in je["lines"])
            e_cr = sum(int(ln["credit_cents"]) for ln in je["lines"])
            assert e_dr == e_cr == int(je["debits_cents"]) == int(je["credits_cents"])
            sum_dr += e_dr
            sum_cr += e_cr
            for ln in je["lines"]:
                acct_code = str(ln["account_code"])
                assert acct_code in REV_REC_CHART_OF_ACCOUNTS
                seen_journal_accounts.add(acct_code)
        assert sum_dr == sum_cr == int(res["total_debits_cents"]) == int(res["total_credits_cents"])

        for alert in alerts_out:
            a_code = str(alert["code"])
            assert a_code in REV_REC_ALERT_CODES
            seen_alerts.add(a_code)

        # 7) 64-hex RFC-6962 revrec_merkle_root validity, repeat determinism & contract permutation invariance
        merkle_root = res["revrec_merkle_root"]
        assert isinstance(merkle_root, str)
        assert len(merkle_root) == 64
        assert set(merkle_root) <= _HEX_CHARS

        res_repeat = run_rev_rec_waterfall(payload)
        assert payload == payload_snap
        assert res_repeat["revrec_merkle_root"] == merkle_root
        assert res_repeat["period_summary"] == ps
        assert res_repeat["monthly_rollforward"] == rollforward
        assert res_repeat["journal_entries"] == journal_entries

        if len(contracts) >= 2:
            perm_payload = copy.deepcopy(payload)
            perm_contracts = list(perm_payload["contracts"])
            rng.shuffle(perm_contracts)
            if perm_contracts == perm_payload["contracts"]:
                perm_contracts.reverse()
            perm_payload["contracts"] = perm_contracts
            perm_snap = copy.deepcopy(perm_payload)
            res_perm = run_rev_rec_waterfall(perm_payload)
            assert perm_payload == perm_snap
            assert res_perm["revrec_merkle_root"] == merkle_root
            assert res_perm["period_summary"] == ps
            assert res_perm["monthly_rollforward"] == rollforward
            permutation_invariance_verified += 1

    assert seen_methods == set(RECOGNITION_METHODS)
    assert seen_contract_counts == {1, 2, 3, 4}
    assert set(_REVREC_TARGET_TERMS) <= seen_ratable_terms
    assert seen_statuses == set(REV_REC_STATUSES)
    assert seen_alerts == set(REV_REC_ALERT_CODES)
    assert seen_journal_accounts == set(REV_REC_CHART_OF_ACCOUNTS.keys())
    assert bundle_discount_contracts >= 40
    assert bundle_premium_contracts >= 15
    assert undelivered_pit_count >= 15
    assert incomplete_milestone_count >= 15
    assert zero_breakage_gc_count >= 8
    assert positive_breakage_gc_count >= 40
    assert breakage_cap_triggered_count >= 10
    assert credit_memo_contracts >= 50
    assert full_refund_contracts >= 2
    assert future_credit_memo_trials >= 20
    assert positive_st_deferred_trials >= 80
    assert positive_lt_deferred_trials >= 30
    assert permutation_invariance_verified >= 80


# ---------------------------------------------------------------------------
# 21. Corporate Treasury, FDIC Sweep & T-Bill Yield Ladder (140 trials)
# ---------------------------------------------------------------------------

_TREASURY_BANK_CHARTERS: tuple[tuple[str, str], ...] = (
    ("Mercury / Choice Financial", "Choice Financial Group"),
    ("Regional Bank NA", "Regional Bank NA"),
    ("First Citizens NA", "First Citizens NA"),
    ("JPMorgan Chase Bank", "JPMorgan Chase Bank NA"),
    ("Silicon Valley Bridge Bank", "First Citizens Commercial Charter"),
    ("Pacific Crest Commercial", "Pacific Crest Bank NA"),
)

_TREASURY_TBILL_RUNGS: tuple[tuple[str, str, int], ...] = (
    ("TBILL-4W", "4-Week US Treasury Bill", 28),
    ("TBILL-13W", "13-Week US Treasury Bill", 91),
    ("TBILL-26W", "26-Week US Treasury Bill", 182),
)


def _treasury_build_destinations(
    rng: random.Random,
    *,
    mode: str,
    max_dep_apy: float,
    total_cash_c: int,
    fdic_cap_c: int,
    state_tax_pct: float,
) -> list[dict[str, Any]]:
    """Build realistic deterministic sweep destinations calibrated above depository APYs."""
    sweep_floor = max(4.10, round(max_dep_apy + 0.05, 2))
    mmf_floor = max(4.45, round(max_dep_apy + 0.05, 2))
    tbill_floor = max(4.60, round(max_dep_apy + 0.10, 2))

    sweep_apy = round(rng.uniform(sweep_floor, max(sweep_floor + 0.10, 4.85)), 2)
    mmf_apy = round(rng.uniform(mmf_floor, max(mmf_floor + 0.10, 5.10)), 2)
    # Occasionally make FDIC_SWEEP_NETWORK out-yield GOV_MMF after tax so GL 1030 is actively routed
    if mode == "sweep_beats_mmf":
        mmf_apy = round(max(mmf_floor, 4.45), 2)
        min_sweep_to_win = round((mmf_apy / max(0.5, 1.0 - state_tax_pct / 100.0)) + 0.15, 2)
        sweep_apy = max(sweep_floor, min_sweep_to_win)

    tbill_apys = [
        round(rng.uniform(tbill_floor, max(tbill_floor + 0.15, 5.45)), 2)
        for _ in _TREASURY_TBILL_RUNGS
    ]

    min_charters = max(4, (total_cash_c // max(1, fdic_cap_c)) + 2)
    sweep_dest: dict[str, Any] = {
        "destination_id": "SWEEP-ICS",
        "name": "Insured Bank Sweep Network",
        "institution": f"IntraFi ICS Network ({min_charters} Partner Charters)",
        "account_type": "FDIC_SWEEP_NETWORK",
        "partner_bank_charters": min_charters,
        "apy_pct": sweep_apy,
        "liquidity": "T+0",
        "state_tax_exempt": False,
        "gl_account_code": "1030",
    }
    mmf_dest: dict[str, Any] = {
        "destination_id": "MMF-GOV",
        "name": "US Government Money Market Fund",
        "institution": "100% US Treasury Money Market Custody",
        "account_type": "GOV_MMF",
        "apy_pct": mmf_apy,
        "liquidity": "T+0",
        "state_tax_exempt": True,
        "gl_account_code": "1040",
    }
    tbill_dests: list[dict[str, Any]] = [
        {
            "destination_id": did,
            "name": dname,
            "institution": "US Department of the Treasury",
            "account_type": "US_TBILL",
            "maturity_days": days,
            "apy_pct": apy,
            "liquidity": f"{days}D",
            "state_tax_exempt": True,
            "gl_account_code": "1050",
        }
        for (did, dname, days), apy in zip(_TREASURY_TBILL_RUNGS, tbill_apys, strict=True)
    ]

    if mode == "full" or mode == "sweep_beats_mmf":
        return [sweep_dest, mmf_dest, *tbill_dests]
    if mode == "mmf_and_tbills":
        return [mmf_dest, *tbill_dests]
    if mode == "sweep_and_tbills":
        return [sweep_dest, *tbill_dests]
    if mode == "t0_only":
        return [sweep_dest, mmf_dest]
    if mode == "tbills_only":
        return tbill_dests
    # explicit_weights mode: assign positive caller target_weights across MMF + T-Bills (+ Sweep)
    weighted = [mmf_dest, *tbill_dests]
    if rng.random() < 0.5:
        weighted.insert(0, sweep_dest)
    for dest in weighted:
        dest["target_weight"] = round(rng.uniform(10.0, 40.0), 2)
    return weighted


def test_treasury_sweep_invariants_140_trials() -> None:
    rng = random.Random(20260922)

    seen_statuses: set[str] = set()
    seen_alerts: set[str] = set()
    seen_account_counts: set[int] = set()
    seen_dep_types: set[str] = set()
    seen_dest_types_allocated: set[str] = set()
    seen_tbill_maturities: set[int] = set()
    seen_gl_codes: set[str] = set()

    shared_charter_trials = 0
    zero_balance_trials = 0
    whale_balance_trials = 0
    zero_state_tax_trials = 0
    positive_state_tax_saved_trials = 0
    zero_fed_tax_trials = 0
    explicit_weight_trials = 0
    custom_fdic_cap_trials = 0
    permutation_invariance_verified = 0

    for trial in range(140):
        as_of_str = (date(2026, 1, 15) + timedelta(days=(trial * 3) % 340)).isoformat()
        used_explicit_weights = False

        if trial == 0:
            # Kitchen-sink: 4 depository accounts with shared charter, high CA+Fed taxes, obligations > floor
            fdic_cap_c = FDIC_INSURANCE_CAP_CENTS
            state_tax_pct = 13.30
            fed_tax_pct = 37.00
            policy: dict[str, Any] = {
                "operating_cash_floor_usd": 250_000.00,
                "upcoming_30d_obligations_usd": 320_000.00,
                "state_tax_rate_pct": state_tax_pct,
                "federal_tax_rate_pct": fed_tax_pct,
                "fdic_cap_per_charter_usd": _cents_to_usd(fdic_cap_c),
                "liquidity_tranche_pct": 20.00,
            }
            accounts: list[dict[str, Any]] = [
                {
                    "account_id": "CHK-01",
                    "name": "Primary Operating Checking",
                    "institution": "Mercury / Choice Financial",
                    "bank_charter": "Choice Financial Group",
                    "account_type": "DEPOSITORY_CHECKING",
                    "balance_usd": 1_250_000.37,
                    "apy_pct": 0.05,
                    "fdic_insured": True,
                    "liquidity": "T+0",
                    "state_tax_exempt": False,
                    "gl_account_code": "1010",
                },
                {
                    "account_id": "SAV-01",
                    "name": "Shared Charter Reserve Savings",
                    "institution": "Mercury / Choice Financial",
                    "bank_charter": "Choice Financial Group",
                    "account_type": "DEPOSITORY_SAVINGS",
                    "balance_usd": 310_000.13,
                    "apy_pct": 1.25,
                    "fdic_insured": True,
                    "liquidity": "T+0",
                    "state_tax_exempt": False,
                    "gl_account_code": "1020",
                },
                {
                    "account_id": "SAV-02",
                    "name": "Regional Money Reserve",
                    "institution": "Regional Bank NA",
                    "bank_charter": "Regional Bank NA",
                    "account_type": "DEPOSITORY_SAVINGS",
                    "balance_usd": 640_000.50,
                    "apy_pct": 2.40,
                    "fdic_insured": True,
                    "liquidity": "T+0",
                    "state_tax_exempt": False,
                    "gl_account_code": "1020",
                },
                {
                    "account_id": "CHK-02",
                    "name": "Payroll Clearing Account",
                    "institution": "First Citizens NA",
                    "bank_charter": "First Citizens NA",
                    "account_type": "DEPOSITORY_CHECKING",
                    "balance_usd": 195_000.00,
                    "apy_pct": 0.10,
                    "fdic_insured": True,
                    "liquidity": "T+0",
                    "state_tax_exempt": False,
                    "gl_account_code": "1015",
                },
            ]
            destinations = _treasury_build_destinations(
                rng,
                mode="full",
                max_dep_apy=2.40,
                total_cash_c=239_500_100,
                fdic_cap_c=fdic_cap_c,
                state_tax_pct=state_tax_pct,
            )
        elif trial == 1:
            # Zero-cash ($0.00) portfolio -> OPTIMIZED, 0 transfers, 0 tax saved
            fdic_cap_c = FDIC_INSURANCE_CAP_CENTS
            state_tax_pct = 9.30
            fed_tax_pct = 24.00
            policy = {
                "operating_cash_floor_usd": 150_000.00,
                "upcoming_30d_obligations_usd": 80_000.00,
                "state_tax_rate_pct": state_tax_pct,
                "federal_tax_rate_pct": fed_tax_pct,
                "fdic_cap_per_charter_usd": _cents_to_usd(fdic_cap_c),
            }
            accounts = [
                {
                    "account_id": "CHK-01",
                    "name": "Zero Operating Checking",
                    "institution": "Mercury / Choice Financial",
                    "bank_charter": "Choice Financial Group",
                    "account_type": "DEPOSITORY_CHECKING",
                    "balance_usd": 0.00,
                    "apy_pct": 0.00,
                    "fdic_insured": True,
                    "liquidity": "T+0",
                    "state_tax_exempt": False,
                    "gl_account_code": "1010",
                },
                {
                    "account_id": "SAV-01",
                    "name": "Zero Reserve Savings",
                    "institution": "Regional Bank NA",
                    "bank_charter": "Regional Bank NA",
                    "account_type": "DEPOSITORY_SAVINGS",
                    "balance_usd": 0.00,
                    "apy_pct": 1.50,
                    "fdic_insured": True,
                    "liquidity": "T+0",
                    "state_tax_exempt": False,
                    "gl_account_code": "1020",
                },
            ]
            destinations = _treasury_build_destinations(
                rng,
                mode="full",
                max_dep_apy=1.50,
                total_cash_c=0,
                fdic_cap_c=fdic_cap_c,
                state_tax_pct=state_tax_pct,
            )
        elif trial == 2:
            # Positive-cash already OPTIMIZED (single checking <= FDIC cap & <= operating floor -> 0 transfers)
            fdic_cap_c = FDIC_INSURANCE_CAP_CENTS
            state_tax_pct = 6.50
            fed_tax_pct = 21.00
            policy = {
                "operating_cash_floor_usd": 200_000.00,
                "upcoming_30d_obligations_usd": 150_000.00,
                "state_tax_rate_pct": state_tax_pct,
                "federal_tax_rate_pct": fed_tax_pct,
                "fdic_cap_per_charter_usd": _cents_to_usd(fdic_cap_c),
            }
            accounts = [
                {
                    "account_id": "CHK-01",
                    "name": "Insured Operating Checking",
                    "institution": "First Citizens NA",
                    "bank_charter": "First Citizens NA",
                    "account_type": "DEPOSITORY_CHECKING",
                    "balance_usd": 180_000.00,
                    "apy_pct": 0.25,
                    "fdic_insured": True,
                    "liquidity": "T+0",
                    "state_tax_exempt": False,
                    "gl_account_code": "1010",
                },
            ]
            destinations = _treasury_build_destinations(
                rng,
                mode="full",
                max_dep_apy=0.25,
                total_cash_c=18_000_000,
                fdic_cap_c=fdic_cap_c,
                state_tax_pct=state_tax_pct,
            )
        elif trial == 3:
            # 0% state tax (TX/FL) + FDIC_SWEEP_NETWORK beats GOV_MMF -> GL 1030 & state_tax_saved == 0
            fdic_cap_c = FDIC_INSURANCE_CAP_CENTS
            state_tax_pct = 0.00
            fed_tax_pct = 21.00
            policy = {
                "operating_cash_floor_usd": 175_000.00,
                "upcoming_30d_obligations_usd": 140_000.00,
                "state_tax_rate_pct": state_tax_pct,
                "federal_tax_rate_pct": fed_tax_pct,
                "fdic_cap_per_charter_usd": _cents_to_usd(fdic_cap_c),
                "liquidity_tranche_pct": 30.00,
            }
            accounts = [
                {
                    "account_id": "CHK-01",
                    "name": "Operating Checking",
                    "institution": "Mercury / Choice Financial",
                    "bank_charter": "Choice Financial Group",
                    "account_type": "DEPOSITORY_CHECKING",
                    "balance_usd": 620_000.41,
                    "apy_pct": 0.05,
                    "fdic_insured": True,
                    "liquidity": "T+0",
                    "state_tax_exempt": False,
                    "gl_account_code": "1010",
                },
                {
                    "account_id": "CHK-02",
                    "name": "Payroll Clearing",
                    "institution": "First Citizens NA",
                    "bank_charter": "First Citizens NA",
                    "account_type": "DEPOSITORY_CHECKING",
                    "balance_usd": 290_000.59,
                    "apy_pct": 0.15,
                    "fdic_insured": True,
                    "liquidity": "T+0",
                    "state_tax_exempt": False,
                    "gl_account_code": "1015",
                },
                {
                    "account_id": "SAV-01",
                    "name": "High-Yield Savings",
                    "institution": "Regional Bank NA",
                    "bank_charter": "Regional Bank NA",
                    "account_type": "DEPOSITORY_SAVINGS",
                    "balance_usd": 340_000.00,
                    "apy_pct": 4.25,
                    "fdic_insured": True,
                    "liquidity": "T+0",
                    "state_tax_exempt": False,
                    "gl_account_code": "1020",
                },
            ]
            destinations = _treasury_build_destinations(
                rng,
                mode="sweep_beats_mmf",
                max_dep_apy=4.25,
                total_cash_c=125_000_100,
                fdic_cap_c=fdic_cap_c,
                state_tax_pct=state_tax_pct,
            )
        elif trial == 4:
            # SWEEP_ACTION_RECOMMENDED (fully insured pre-sweep, sweeps excess for yield pickup)
            fdic_cap_c = FDIC_INSURANCE_CAP_CENTS
            state_tax_pct = 8.85
            fed_tax_pct = 0.00
            policy = {
                "operating_cash_floor_usd": 100_000.00,
                "upcoming_30d_obligations_usd": 90_000.00,
                "state_tax_rate_pct": state_tax_pct,
                "federal_tax_rate_pct": fed_tax_pct,
                "fdic_cap_per_charter_usd": _cents_to_usd(fdic_cap_c),
            }
            accounts = [
                {
                    "account_id": "CHK-01",
                    "name": "Operating Checking",
                    "institution": "Mercury / Choice Financial",
                    "bank_charter": "Choice Financial Group",
                    "account_type": "DEPOSITORY_CHECKING",
                    "balance_usd": 240_000.00,
                    "apy_pct": 0.10,
                    "fdic_insured": True,
                    "liquidity": "T+0",
                    "state_tax_exempt": False,
                    "gl_account_code": "1010",
                },
                {
                    "account_id": "SAV-01",
                    "name": "Reserve Savings",
                    "institution": "Regional Bank NA",
                    "bank_charter": "Regional Bank NA",
                    "account_type": "DEPOSITORY_SAVINGS",
                    "balance_usd": 210_000.00,
                    "apy_pct": 1.15,
                    "fdic_insured": True,
                    "liquidity": "T+0",
                    "state_tax_exempt": False,
                    "gl_account_code": "1020",
                },
            ]
            destinations = _treasury_build_destinations(
                rng,
                mode="full",
                max_dep_apy=1.15,
                total_cash_c=45_000_000,
                fdic_cap_c=fdic_cap_c,
                state_tax_pct=state_tax_pct,
            )
        elif trial == 5:
            # Whale $5,000,000.00 single-bank balance at max 4.50% savings vs T-Bills + MMF
            fdic_cap_c = FDIC_INSURANCE_CAP_CENTS
            state_tax_pct = 13.30
            fed_tax_pct = 37.00
            policy = {
                "operating_cash_floor_usd": 500_000.00,
                "upcoming_30d_obligations_usd": 450_000.00,
                "state_tax_rate_pct": state_tax_pct,
                "federal_tax_rate_pct": fed_tax_pct,
                "fdic_cap_per_charter_usd": _cents_to_usd(fdic_cap_c),
                "liquidity_tranche_pct": 25.00,
            }
            accounts = [
                {
                    "account_id": "CHK-01",
                    "name": "Whale Operating Checking",
                    "institution": "JPMorgan Chase Bank",
                    "bank_charter": "JPMorgan Chase Bank NA",
                    "account_type": "DEPOSITORY_CHECKING",
                    "balance_usd": 5_000_000.00,
                    "apy_pct": 0.00,
                    "fdic_insured": True,
                    "liquidity": "T+0",
                    "state_tax_exempt": False,
                    "gl_account_code": "1010",
                },
            ]
            destinations = _treasury_build_destinations(
                rng,
                mode="full",
                max_dep_apy=0.00,
                total_cash_c=500_000_000,
                fdic_cap_c=fdic_cap_c,
                state_tax_pct=state_tax_pct,
            )
        else:
            # 134 randomized multi-bank corporate treasury trials
            n_accts = rng.randint(1, 4)
            fdic_cap_c = (
                rng.choice([10_000_000, 50_000_000])
                if trial % 13 == 0
                else FDIC_INSURANCE_CAP_CENTS
            )
            if fdic_cap_c != FDIC_INSURANCE_CAP_CENTS:
                custom_fdic_cap_trials += 1

            state_tax_pct = 0.0 if rng.random() < 0.22 else round(rng.uniform(0.50, 13.30), 2)
            fed_tax_pct = 0.0 if rng.random() < 0.14 else round(rng.uniform(10.00, 37.00), 2)

            force_all_zero = trial % 31 == 0
            force_optimized = trial % 19 == 0 and not force_all_zero
            force_sweep_recommended = trial % 11 == 0 and not force_all_zero and not force_optimized
            share_charter = n_accts >= 2 and rng.random() < 0.45

            charter_pool = list(rng.sample(_TREASURY_BANK_CHARTERS, k=len(_TREASURY_BANK_CHARTERS)))
            accounts = []
            max_dep_apy = 0.0
            total_cash_c = 0

            for a_idx in range(n_accts):
                if share_charter and a_idx == 1:
                    inst_name, charter_name = charter_pool[0]
                elif share_charter and a_idx == 3 and rng.random() < 0.4:
                    inst_name, charter_name = charter_pool[2]
                else:
                    inst_name, charter_name = charter_pool[a_idx]

                if a_idx == 0 or force_optimized:
                    acct_type = "DEPOSITORY_CHECKING"
                else:
                    acct_type = rng.choice(DEPOSITORY_ACCOUNT_TYPES)

                is_payroll = acct_type == "DEPOSITORY_CHECKING" and a_idx == 1 and rng.random() < 0.55
                gl_code = (
                    "1015"
                    if is_payroll
                    else ("1010" if acct_type == "DEPOSITORY_CHECKING" else "1020")
                )
                acct_prefix = "CHK" if acct_type == "DEPOSITORY_CHECKING" else "SAV"
                acct_id = f"{acct_prefix}-{a_idx + 1:02d}"
                acct_name = (
                    f"Payroll Clearing #{a_idx + 1}"
                    if is_payroll
                    else (
                        f"Operating Checking #{a_idx + 1}"
                        if acct_type == "DEPOSITORY_CHECKING"
                        else f"Reserve Savings #{a_idx + 1}"
                    )
                )

                if force_all_zero:
                    bal_c = 0
                elif force_optimized:
                    # Keep each distinct charter <= fdic_cap_c (even when shared)
                    per_acct_cap = fdic_cap_c // 2 if share_charter else fdic_cap_c
                    bal_c = rng.randint(500_000, max(500_000, per_acct_cap))
                elif force_sweep_recommended:
                    per_acct_cap = fdic_cap_c // 2 if share_charter else fdic_cap_c
                    bal_c = rng.randint(500_000, max(500_000, per_acct_cap))
                else:
                    tier = rng.random()
                    if tier < 0.08:
                        bal_c = 0
                    elif tier < 0.35:
                        bal_c = rng.randint(500_000, 24_999_999)  # $5k .. $249,999.99
                    elif tier < 0.78:
                        bal_c = rng.randint(25_000_001, 150_000_000)  # $250k .. $1.5M
                    else:
                        bal_c = rng.randint(150_000_001, 500_000_000)  # $1.5M .. $5.0M

                if acct_type == "DEPOSITORY_CHECKING":
                    apy_val = 0.0 if rng.random() < 0.25 else round(rng.uniform(0.01, 1.75), 2)
                else:
                    apy_val = round(rng.uniform(0.25, 4.50), 2)

                max_dep_apy = max(max_dep_apy, apy_val)
                total_cash_c += bal_c
                accounts.append(
                    {
                        "account_id": acct_id,
                        "name": acct_name,
                        "institution": inst_name,
                        "bank_charter": charter_name,
                        "account_type": acct_type,
                        "balance_usd": _cents_to_usd(bal_c),
                        "apy_pct": apy_val,
                        "fdic_insured": True,
                        "liquidity": "T+0",
                        "state_tax_exempt": False,
                        "gl_account_code": gl_code,
                    }
                )

            dest_mode = rng.choices(
                [
                    "full",
                    "mmf_and_tbills",
                    "sweep_and_tbills",
                    "sweep_beats_mmf",
                    "t0_only",
                    "tbills_only",
                    "explicit_weights",
                ],
                weights=[32, 16, 14, 10, 10, 8, 10],
                k=1,
            )[0]
            if dest_mode == "explicit_weights":
                used_explicit_weights = True
                explicit_weight_trials += 1

            # Calibrate liquidity floor & obligations
            if force_optimized:
                floor_c = total_cash_c + rng.randint(0, 10_000_000)
                oblig_c = rng.randint(0, floor_c)
            elif force_sweep_recommended:
                floor_c = rng.randint(0, max(0, total_cash_c // 3))
                oblig_c = rng.randint(0, max(0, total_cash_c // 3))
            elif dest_mode == "tbills_only":
                # Without T+0 destinations, bound required T+0 liquidity to insured checking retention
                chk_by_charter: dict[str, int] = {}
                for acct in accounts:
                    if acct["account_type"] == "DEPOSITORY_CHECKING":
                        ch = str(acct["bank_charter"])
                        bal = int(round(float(acct["balance_usd"]) * 100))
                        chk_by_charter[ch] = chk_by_charter.get(ch, 0) + bal
                max_insured_chk_c = sum(min(v, fdic_cap_c) for v in chk_by_charter.values())
                floor_c = rng.randint(0, max_insured_chk_c)
                oblig_c = rng.randint(0, max_insured_chk_c)
            else:
                floor_c = (
                    0
                    if rng.random() < 0.10
                    else rng.randint(1_000_000, min(150_000_000, max(1_000_000, total_cash_c + 20_000_000)))
                )
                oblig_c = (
                    0
                    if rng.random() < 0.12
                    else rng.randint(500_000, min(150_000_000, max(500_000, total_cash_c + 10_000_000)))
                )

            policy = {
                "operating_cash_floor_usd": _cents_to_usd(floor_c),
                "upcoming_30d_obligations_usd": _cents_to_usd(oblig_c),
                "state_tax_rate_pct": state_tax_pct,
                "federal_tax_rate_pct": fed_tax_pct,
                "fdic_cap_per_charter_usd": _cents_to_usd(fdic_cap_c),
            }
            if rng.random() < 0.55:
                policy["liquidity_tranche_pct"] = rng.choice([0.0, 10.0, 20.0, 35.0, 50.0, 100.0])

            destinations = _treasury_build_destinations(
                rng,
                mode=dest_mode,
                max_dep_apy=max_dep_apy,
                total_cash_c=total_cash_c,
                fdic_cap_c=fdic_cap_c,
                state_tax_pct=state_tax_pct,
            )

        seen_account_counts.add(len(accounts))
        charters_in_trial = [str(a["bank_charter"]) for a in accounts]
        if len(set(charters_in_trial)) < len(charters_in_trial):
            shared_charter_trials += 1

        payload: dict[str, Any] = {
            "shop_name": f"Treasury Commerce Corp #{trial}",
            "as_of_date": as_of_str,
            "policy": policy,
            "accounts": accounts,
            "destinations": destinations,
        }
        payload_snap = copy.deepcopy(payload)
        res = optimize_treasury_sweep(payload)

        # 1) Zero input mutation & all finite numeric outputs
        assert payload == payload_snap
        _assert_all_finite_numbers(res)

        assert res["schema_version"] == TREASURY_SCHEMA_VERSION
        assert res["status"] in TREASURY_STATUSES
        assert res["as_of_date"] == as_of_str
        assert res["deterministic"] is True
        assert res["offline"] is True
        assert res["free"] is True
        seen_statuses.add(str(res["status"]))

        pol_out = res["policy"]
        pre_sum = res["pre_sweep_summary"]
        post_sum = res["post_sweep_summary"]
        pre_accts = res["pre_sweep_accounts"]
        post_allocs = res["post_sweep_allocations"]
        transfers = res["transfers"]
        journal_entries = res["journal_entries"]
        alerts_out = res["alerts"]

        total_cash_out = int(pre_sum["total_cash_cents"])
        if total_cash_out == 0:
            zero_balance_trials += 1
        if total_cash_out >= 300_000_000:
            whale_balance_trials += 1
        if state_tax_pct == 0.0:
            zero_state_tax_trials += 1
        if fed_tax_pct == 0.0:
            zero_fed_tax_trials += 1

        for acct in pre_accts:
            seen_dep_types.add(str(acct["account_type"]))

        # 2) Sweep Conservation (0c drift): sum(post) == sum(pre) == total_cash
        assert res["sweep_conservation_verified"] is True
        sum_pre_c = sum(int(a["balance_cents"]) for a in pre_accts)
        sum_post_c = sum(int(a["balance_cents"]) for a in post_allocs)
        assert sum_pre_c == sum_post_c == total_cash_out == int(post_sum["total_cash_cents"])
        assert (
            int(pre_sum["protected_cash_cents"]) + int(pre_sum["uninsured_exposure_cents"])
            == total_cash_out
        )
        assert (
            int(post_sum["protected_cash_cents"]) + int(post_sum["uninsured_exposure_cents"])
            == total_cash_out
        )
        assert (
            int(post_sum["fdic_insured_cents"]) + int(post_sum["treasury_backed_cents"])
            == int(post_sum["protected_cash_cents"])
        )
        assert sum(int(a["net_change_cents"]) for a in post_allocs) == 0
        for alloc in post_allocs:
            assert int(alloc["balance_cents"]) >= 0
            assert int(alloc["balance_cents"]) - int(alloc["pre_balance_cents"]) == int(
                alloc["net_change_cents"]
            )
            if int(alloc["balance_cents"]) > 0 and alloc["account_type"] in DESTINATION_TYPES:
                seen_dest_types_allocated.add(str(alloc["account_type"]))
                if alloc["account_type"] == "US_TBILL" and alloc["maturity_days"] is not None:
                    seen_tbill_maturities.add(int(alloc["maturity_days"]))

        # 3) Transfer Conservation & Exact Simulation Parity (0c drift)
        assert res["transfer_conservation_verified"] is True
        sim_bal: dict[str, int] = {
            str(a["account_id"]): int(a["pre_balance_cents"]) for a in post_allocs
        }
        xfer_out_total = 0
        xfer_in_total = 0
        for xfer in transfers:
            amt_c = int(xfer["amount_cents"])
            assert amt_c > 0
            sim_bal[str(xfer["from_account_id"])] -= amt_c
            sim_bal[str(xfer["to_account_id"])] += amt_c
            xfer_out_total += amt_c
            xfer_in_total += amt_c
        assert xfer_out_total == xfer_in_total == int(post_sum["total_transferred_cents"])
        assert len(transfers) == int(post_sum["transfer_count"])
        for alloc in post_allocs:
            assert sim_bal[str(alloc["account_id"])] == int(alloc["balance_cents"])

        # 4) FDIC Compliance (every depository charter <= fdic_cap & post uninsured == 0)
        assert res["fdic_compliance_verified"] is True
        assert int(post_sum["uninsured_exposure_cents"]) == 0
        assert float(post_sum["uninsured_pct"]) == 0.0
        post_charter_totals: dict[str, int] = {}
        for alloc in post_allocs:
            assert int(alloc["uninsured_cents"]) == 0
            if alloc["account_type"] in DEPOSITORY_ACCOUNT_TYPES:
                ch = str(alloc["bank_charter"])
                post_charter_totals[ch] = post_charter_totals.get(ch, 0) + int(alloc["balance_cents"])
            elif alloc["account_type"] == "FDIC_SWEEP_NETWORK" and alloc["fdic_cap_cents"] is not None:
                assert int(alloc["balance_cents"]) <= int(alloc["fdic_cap_cents"])
        resolved_fdic_cap_c = int(pol_out["fdic_cap_per_charter_cents"])
        for ch_bal in post_charter_totals.values():
            assert ch_bal <= resolved_fdic_cap_c

        # 5) Operating Liquidity Floor (T+0 >= min(required_liquid, total_cash))
        assert res["liquidity_floor_verified"] is True
        req_liq_c = max(
            int(pol_out["operating_cash_floor_cents"]),
            int(pol_out["upcoming_30d_obligations_cents"]),
        )
        assert req_liq_c == int(pol_out["required_liquid_cash_cents"])
        eff_floor_c = min(req_liq_c, total_cash_out)
        assert eff_floor_c == int(pol_out["effective_liquidity_floor_cents"])
        post_t0_c = sum(int(a["balance_cents"]) for a in post_allocs if bool(a["is_t0_liquid"]))
        assert post_t0_c == int(post_sum["t0_liquid_cash_cents"])
        assert post_t0_c >= eff_floor_c

        # 6) Balanced CPA Treasury Transfer Journal (0c drift)
        assert res["journal_balanced"] is True
        sum_dr = sum(int(e["debit_cents"]) for e in journal_entries)
        sum_cr = sum(int(e["credit_cents"]) for e in journal_entries)
        assert (
            sum_dr
            == sum_cr
            == int(res["total_debits_cents"])
            == int(res["total_credits_cents"])
            == int(post_sum["total_transferred_cents"])
        )
        for je in journal_entries:
            code = str(je["account_code"])
            assert code in TREASURY_CHART_OF_ACCOUNTS
            seen_gl_codes.add(code)

        # 7) Yield Improvement / Non-Degradation, Tax Identities & ACT/360 T-Bill Exactness
        for acct in pre_accts:
            assert int(acct["annual_gross_yield_cents"]) == (
                int(acct["annual_federal_tax_cents"])
                + int(acct["annual_state_tax_cents"])
                + int(acct["annual_after_tax_yield_cents"])
            )
        for alloc in post_allocs:
            assert int(alloc["annual_gross_yield_cents"]) == (
                int(alloc["annual_federal_tax_cents"])
                + int(alloc["annual_state_tax_cents"])
                + int(alloc["annual_after_tax_yield_cents"])
            )
            assert int(alloc["state_tax_saved_cents"]) >= 0
            if alloc["account_type"] == "US_TBILL":
                price_100 = float(alloc["tbill_discount_price_per_100"])
                assert 0.0 < price_100 <= 100.0
                bal_c = int(alloc["balance_cents"])
                face_c = int(alloc["tbill_maturity_face_value_cents"])
                disc_c = int(alloc["tbill_maturity_discount_cents"])
                if bal_c > 0:
                    assert face_c >= bal_c
                    assert disc_c == face_c - bal_c >= 0
                    if float(alloc["apy_pct"]) > 0.0:
                        assert float(alloc["tbill_bond_equivalent_yield_pct"]) >= float(alloc["apy_pct"])
                else:
                    assert face_c == 0 and disc_c == 0

        assert int(pre_sum["annual_gross_yield_cents"]) == (
            int(pre_sum["annual_federal_tax_cents"])
            + int(pre_sum["annual_state_tax_cents"])
            + int(pre_sum["annual_after_tax_yield_cents"])
        )
        assert int(post_sum["annual_gross_yield_cents"]) == (
            int(post_sum["annual_federal_tax_cents"])
            + int(post_sum["annual_state_tax_cents"])
            + int(post_sum["annual_after_tax_yield_cents"])
        )

        # Yield non-degradation & exact incremental deltas
        assert int(post_sum["annual_gross_yield_cents"]) >= int(pre_sum["annual_gross_yield_cents"])
        assert int(post_sum["annual_after_tax_yield_cents"]) >= int(
            pre_sum["annual_after_tax_yield_cents"]
        )
        assert int(post_sum["incremental_gross_yield_cents"]) == (
            int(post_sum["annual_gross_yield_cents"]) - int(pre_sum["annual_gross_yield_cents"])
        )
        assert int(post_sum["incremental_after_tax_yield_cents"]) == (
            int(post_sum["annual_after_tax_yield_cents"])
            - int(pre_sum["annual_after_tax_yield_cents"])
        )
        assert int(post_sum["incremental_gross_yield_cents"]) >= 0
        assert int(post_sum["incremental_after_tax_yield_cents"]) >= 0
        assert int(post_sum["yield_pickup_bps"]) >= 0
        assert float(post_sum["blended_apy_pct"]) >= float(pre_sum["blended_apy_pct"])
        assert float(post_sum["tax_equivalent_apy_pct"]) >= float(pre_sum["tax_equivalent_apy_pct"])

        # Exact state-tax exemption behavior
        state_saved_c = int(post_sum["state_tax_saved_cents"])
        assert state_saved_c >= 0
        assert state_saved_c == sum(int(a["state_tax_saved_cents"]) for a in post_allocs)
        if state_tax_pct == 0.0:
            assert state_saved_c == 0
            assert int(post_sum["annual_state_tax_cents"]) == 0
            assert float(post_sum["tax_equivalent_apy_pct"]) == float(post_sum["blended_apy_pct"])
        elif state_saved_c > 0:
            positive_state_tax_saved_trials += 1

        if used_explicit_weights:
            assert res["sweep_conservation_verified"] is True

        for alert in alerts_out:
            code = str(alert["code"])
            assert code in TREASURY_ALERT_CODES
            seen_alerts.add(code)

        # 8) 64-hex RFC-6962 treasury_merkle_root, repeat determinism & account/dest permutation invariance
        merkle_root = res["treasury_merkle_root"]
        assert isinstance(merkle_root, str)
        assert len(merkle_root) == 64
        assert set(merkle_root) <= _HEX_CHARS

        res_repeat = optimize_treasury_sweep(payload)
        assert payload == payload_snap
        assert res_repeat["treasury_merkle_root"] == merkle_root
        assert res_repeat["pre_sweep_summary"] == pre_sum
        assert res_repeat["post_sweep_summary"] == post_sum
        assert res_repeat["post_sweep_allocations"] == post_allocs
        assert res_repeat["transfers"] == transfers
        assert res_repeat["journal_entries"] == journal_entries

        if len(accounts) >= 2 or len(destinations) >= 2:
            perm_payload = copy.deepcopy(payload)
            if len(accounts) >= 2:
                perm_accts = list(perm_payload["accounts"])
                rng.shuffle(perm_accts)
                if perm_accts == perm_payload["accounts"]:
                    perm_accts.reverse()
                perm_payload["accounts"] = perm_accts
            if len(destinations) >= 2:
                perm_dests = list(perm_payload["destinations"])
                rng.shuffle(perm_dests)
                if perm_dests == perm_payload["destinations"]:
                    perm_dests.reverse()
                perm_payload["destinations"] = perm_dests
            perm_snap = copy.deepcopy(perm_payload)
            res_perm = optimize_treasury_sweep(perm_payload)
            assert perm_payload == perm_snap
            assert res_perm["treasury_merkle_root"] == merkle_root
            assert res_perm["pre_sweep_summary"] == pre_sum
            assert res_perm["post_sweep_summary"] == post_sum
            assert res_perm["post_sweep_allocations"] == post_allocs
            assert res_perm["transfers"] == transfers
            assert res_perm["journal_entries"] == journal_entries
            permutation_invariance_verified += 1

    assert seen_statuses == set(TREASURY_STATUSES)
    assert seen_alerts == set(TREASURY_ALERT_CODES)
    assert seen_account_counts == {1, 2, 3, 4}
    assert seen_dep_types == set(DEPOSITORY_ACCOUNT_TYPES)
    assert seen_dest_types_allocated == set(DESTINATION_TYPES)
    assert seen_tbill_maturities == {28, 91, 182}
    assert seen_gl_codes == set(TREASURY_CHART_OF_ACCOUNTS.keys())
    assert shared_charter_trials >= 30
    assert zero_balance_trials >= 4
    assert whale_balance_trials >= 25
    assert zero_state_tax_trials >= 20
    assert positive_state_tax_saved_trials >= 80
    assert zero_fed_tax_trials >= 10
    assert explicit_weight_trials >= 5
    assert custom_fdic_cap_trials >= 5
    assert permutation_invariance_verified >= 130


# ---------------------------------------------------------------------------
# 22. ASC 330 Inventory Valuation, 3-Method Cost-Flow & LCNRV (140 trials)
# ---------------------------------------------------------------------------

_INVCOST_SKU_CATALOG: tuple[tuple[str, str, str], ...] = (
    ("SKU-ESPRESSO-PRO", "Prosumer Dual-Boiler Espresso Machine", "Flagship Hardware"),
    ("SKU-CERAMIC-MUG", "Glazed Ceramic Mug Seasonal Edition", "Seasonal Drinkware"),
    ("SKU-GRINDER-MINI", "Precision Burr Grinder Mini", "Accessories"),
    ("SKU-LINEN-APRON", "Heavyweight Washed Linen Barista Apron", "Apparel"),
)


def _build_invcost_sku(
    rng: random.Random,
    *,
    sku_idx: int,
    trial: int,
    cost_regime: str,
    nrv_regime: str,
    force_stockout: bool = False,
    allow_total_cost_lot: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build one chronologically valid SKU ledger (cumulative sold <= cumulative available)."""
    base_code, base_name, category = _INVCOST_SKU_CATALOG[sku_idx % len(_INVCOST_SKU_CATALOG)]
    sku_code = f"{base_code}-{trial:03d}-{sku_idx + 1}"

    day_cursor = date(2026, 10, 1)
    transactions: list[dict[str, Any]] = []

    base_cost_c = rng.randint(500, 22_000)  # $5.00 .. $220.00
    has_opening = force_stockout or cost_regime in ("constant", "rising", "falling") or rng.random() < 0.85

    running_avail = 0
    lot_costs_c: list[int] = []
    used_non_divisible_total = False

    if has_opening:
        open_units = rng.randint(15, 220)
        lot_costs_c.append(base_cost_c)
        running_avail += open_units
        transactions.append(
            {
                "date": day_cursor.isoformat(),
                "type": "OPENING",
                "lot_id": f"OPEN-{sku_idx + 1}",
                "units": open_units,
                "unit_cost_usd": _cents_to_usd(base_cost_c),
            }
        )

    n_events = rng.randint(2, 5) if (force_stockout or cost_regime in ("rising", "falling")) else rng.randint(1, 5)
    current_cost_c = base_cost_c
    purchase_seq = 0
    sale_seq = 0

    for ev_idx in range(n_events):
        is_last = ev_idx == n_events - 1
        # Advance date monotonically (with occasional same-day purchase->sale testing tie-break)
        day_cursor += timedelta(days=rng.randint(1, 12))

        if force_stockout and is_last:
            if running_avail == 0:
                # Add a small replenishment first, then sell it out on the next day
                purchase_seq += 1
                p_units = rng.randint(7, 45)
                current_cost_c = (
                    base_cost_c
                    if cost_regime == "constant"
                    else max(200, current_cost_c + rng.randint(50, 900))
                )
                lot_costs_c.append(current_cost_c)
                running_avail += p_units
                transactions.append(
                    {
                        "date": day_cursor.isoformat(),
                        "type": "PURCHASE",
                        "lot_id": f"PO-{sku_idx + 1}-{purchase_seq:02d}",
                        "units": p_units,
                        "unit_cost_usd": _cents_to_usd(current_cost_c),
                    }
                )
                day_cursor += timedelta(days=1)
            sale_seq += 1
            transactions.append(
                {
                    "date": day_cursor.isoformat(),
                    "type": "SALE",
                    "lot_id": f"SO-{sku_idx + 1}-{sale_seq:02d}",
                    "units": running_avail,
                }
            )
            running_avail = 0
            break

        # Decide PURCHASE vs SALE while keeping cumulative sold <= cumulative available
        if running_avail == 0 or (cost_regime in ("rising", "falling") and purchase_seq == 0):
            ev_type = "PURCHASE"
        elif cost_regime in ("rising", "falling") and is_last and sale_seq == 0:
            ev_type = "SALE"
        elif force_stockout and ev_idx == n_events - 2 and purchase_seq == 0:
            ev_type = "PURCHASE"
        else:
            ev_type = "PURCHASE" if rng.random() < 0.52 else "SALE"

        if ev_type == "PURCHASE":
            purchase_seq += 1
            p_units = rng.randint(7, 180)
            if cost_regime == "constant":
                next_cost_c = base_cost_c
            elif cost_regime == "rising":
                step = max(50, int(current_cost_c * rng.uniform(0.08, 0.28)))
                next_cost_c = current_cost_c + step
            elif cost_regime == "falling":
                step = max(50, int(current_cost_c * rng.uniform(0.08, 0.25)))
                next_cost_c = max(100, current_cost_c - step)
                if next_cost_c > current_cost_c:
                    next_cost_c = current_cost_c
            else:
                delta = int(base_cost_c * rng.uniform(-0.35, 0.40))
                next_cost_c = max(150, base_cost_c + delta)
            current_cost_c = next_cost_c
            lot_costs_c.append(next_cost_c)
            running_avail += p_units

            tx_entry: dict[str, Any] = {
                "date": day_cursor.isoformat(),
                "type": "PURCHASE",
                "lot_id": f"PO-{sku_idx + 1}-{purchase_seq:02d}",
                "units": p_units,
            }
            if allow_total_cost_lot and not used_non_divisible_total and cost_regime == "volatile" and rng.random() < 0.25:
                # Non-divisible extended total_cost_usd stresses Fraction partial-lot consumption
                odd_total_c = p_units * next_cost_c + rng.randint(1, max(1, p_units - 1))
                tx_entry["total_cost_usd"] = _cents_to_usd(odd_total_c)
                used_non_divisible_total = True
            else:
                tx_entry["unit_cost_usd"] = _cents_to_usd(next_cost_c)
            transactions.append(tx_entry)
        else:
            sale_seq += 1
            if not force_stockout and running_avail >= 2 and (is_last or cost_regime in ("rising", "falling")):
                # Preserve >= 1 ending unit so FIFO vs LIFO vs WAC ending balances stay distinct
                s_units = rng.randint(1, running_avail - 1)
            else:
                s_units = rng.randint(1, running_avail)
            running_avail -= s_units
            transactions.append(
                {
                    "date": day_cursor.isoformat(),
                    "type": "SALE",
                    "lot_id": f"SO-{sku_idx + 1}-{sale_seq:02d}",
                    "units": s_units,
                }
            )

    sku_dict: dict[str, Any] = {
        "sku": sku_code,
        "name": base_name,
        "category": category,
        "transactions": transactions,
    }

    min_cost_c = min(lot_costs_c) if lot_costs_c else base_cost_c
    max_cost_c = max(lot_costs_c) if lot_costs_c else base_cost_c

    if nrv_regime == "high":
        disposal_c = rng.randint(50, max(100, min_cost_c // 4))
        sell_c = max_cost_c + disposal_c + rng.randint(200, max(500, max_cost_c))
        sku_dict["est_selling_price_usd"] = _cents_to_usd(sell_c)
        sku_dict["selling_disposal_cost_usd"] = _cents_to_usd(disposal_c)
    elif nrv_regime == "markdown":
        disposal_c = rng.randint(100, max(150, min_cost_c // 2))
        target_nrv_c = max(50, int(min_cost_c * rng.uniform(0.35, 0.78)))
        sell_c = target_nrv_c + disposal_c
        sku_dict["est_selling_price_usd"] = _cents_to_usd(sell_c)
        sku_dict["selling_disposal_cost_usd"] = _cents_to_usd(disposal_c)
    elif nrv_regime == "zero_nrv":
        # Disposal cost exceeds selling price -> NRV clamps to exact $0.00
        sell_c = rng.randint(100, max(200, min_cost_c // 2))
        disposal_c = sell_c + rng.randint(50, 500)
        sku_dict["est_selling_price_usd"] = _cents_to_usd(sell_c)
        sku_dict["selling_disposal_cost_usd"] = _cents_to_usd(disposal_c)
    elif nrv_regime == "mid":
        disposal_c = rng.randint(50, max(100, min_cost_c // 3))
        target_nrv_c = rng.randint(max(50, min_cost_c // 2), max_cost_c + 500)
        sku_dict["est_selling_price_usd"] = _cents_to_usd(target_nrv_c + disposal_c)
        sku_dict["selling_disposal_cost_usd"] = _cents_to_usd(disposal_c)
    # else nrv_regime == "none": omit NRV fields completely

    is_exact_unit_lots = not used_non_divisible_total and len(lot_costs_c) >= 1
    meta = {
        "sku": sku_code,
        "is_constant_price": is_exact_unit_lots and len(set(lot_costs_c)) == 1,
        "is_monotone_rising": is_exact_unit_lots
        and all(lot_costs_c[i] <= lot_costs_c[i + 1] for i in range(len(lot_costs_c) - 1)),
        "is_monotone_falling": is_exact_unit_lots
        and all(lot_costs_c[i] >= lot_costs_c[i + 1] for i in range(len(lot_costs_c) - 1)),
        "expected_ending_units": running_avail,
    }
    return sku_dict, meta


def test_inventory_costing_asc330_invariants_140_trials() -> None:
    rng = random.Random(20260923)

    seen_reporting_methods: set[str] = set()
    seen_statuses: set[str] = set()
    seen_alerts: set[str] = set()
    seen_sku_counts: set[int] = set()
    seen_gl_codes: set[str] = set()

    full_stockout_skus = 0
    full_stockout_trials = 0
    constant_price_trials = 0
    constant_price_skus = 0
    strictly_rising_positive_reserve_skus = 0
    deflationary_negative_reserve_skus = 0
    lcnrv_writedown_skus = 0
    zero_nrv_skus = 0
    no_nrv_skus = 0
    zero_tax_trials = 0
    zero_sales_skus = 0
    permutation_invariance_verified = 0

    for trial in range(140):
        sku_meta_by_code: dict[str, dict[str, Any]] = {}
        is_constant_price_trial = False

        if trial == 0:
            # 4-SKU kitchen sink: rising inflation + LCNRV markdown + exact full stockout + omitted NRV
            reporting_method = "FIFO"
            tax_rate_pct = 25.0
            skus: list[dict[str, Any]] = [
                {
                    "sku": "SKU-ESPRESSO-000",
                    "name": "Prosumer Espresso Machine",
                    "category": "Flagship Hardware",
                    "est_selling_price_usd": 280.00,
                    "selling_disposal_cost_usd": 25.00,
                    "transactions": [
                        {"date": "2026-10-01", "type": "OPENING", "lot_id": "O1", "units": 40, "unit_cost_usd": 100.00},
                        {"date": "2026-10-15", "type": "PURCHASE", "lot_id": "P1", "units": 50, "unit_cost_usd": 120.00},
                        {"date": "2026-11-01", "type": "SALE", "lot_id": "S1", "units": 45},
                        {"date": "2026-11-20", "type": "PURCHASE", "lot_id": "P2", "units": 60, "unit_cost_usd": 145.00},
                        {"date": "2026-12-10", "type": "SALE", "lot_id": "S2", "units": 50},
                    ],
                },
                {
                    "sku": "SKU-MUG-000",
                    "name": "Seasonal Glazed Ceramic Mug",
                    "category": "Seasonal Drinkware",
                    "est_selling_price_usd": 14.00,
                    "selling_disposal_cost_usd": 3.00,
                    "transactions": [
                        {"date": "2026-10-01", "type": "OPENING", "lot_id": "O2", "units": 150, "unit_cost_usd": 18.00},
                        {"date": "2026-10-28", "type": "PURCHASE", "lot_id": "P3", "units": 200, "unit_cost_usd": 20.50},
                        {"date": "2026-11-25", "type": "SALE", "lot_id": "S3", "units": 180},
                    ],
                },
                {
                    "sku": "SKU-STOCKOUT-000",
                    "name": "Sold-Out Odd-Cent Burr Kit",
                    "category": "Accessories",
                    "est_selling_price_usd": 45.00,
                    "selling_disposal_cost_usd": 5.00,
                    "transactions": [
                        {"date": "2026-10-01", "type": "OPENING", "lot_id": "O3", "units": 7, "unit_cost_usd": 17.33},
                        {"date": "2026-10-18", "type": "PURCHASE", "lot_id": "P4", "units": 13, "unit_cost_usd": 23.19},
                        {"date": "2026-11-05", "type": "SALE", "lot_id": "S4", "units": 9},
                        {"date": "2026-11-19", "type": "PURCHASE", "lot_id": "P5", "units": 11, "unit_cost_usd": 31.07},
                        {"date": "2026-12-15", "type": "SALE", "lot_id": "S5", "units": 22},
                    ],
                },
                {
                    "sku": "SKU-DEFLATE-000",
                    "name": "Deflating Linen Apron (No NRV)",
                    "category": "Apparel",
                    "transactions": [
                        {"date": "2026-10-01", "type": "OPENING", "lot_id": "O4", "units": 80, "unit_cost_usd": 55.00},
                        {"date": "2026-10-22", "type": "PURCHASE", "lot_id": "P6", "units": 90, "unit_cost_usd": 38.00},
                        {"date": "2026-11-14", "type": "SALE", "lot_id": "S6", "units": 100},
                    ],
                },
            ]
            sku_meta_by_code = {
                "SKU-ESPRESSO-000": {"is_constant_price": False, "is_monotone_rising": True, "is_monotone_falling": False},
                "SKU-MUG-000": {"is_constant_price": False, "is_monotone_rising": True, "is_monotone_falling": False},
                "SKU-STOCKOUT-000": {"is_constant_price": False, "is_monotone_rising": True, "is_monotone_falling": False},
                "SKU-DEFLATE-000": {"is_constant_price": False, "is_monotone_rising": False, "is_monotone_falling": True},
            }
        elif trial == 1:
            # Dedicated constant-price equivalence trial under WEIGHTED_AVERAGE & 0% tax
            reporting_method = "WEIGHTED_AVERAGE"
            tax_rate_pct = 0.0
            is_constant_price_trial = True
            skus = []
            for s_idx in range(3):
                sku_d, meta = _build_invcost_sku(
                    rng,
                    sku_idx=s_idx,
                    trial=trial,
                    cost_regime="constant",
                    nrv_regime="high",
                    force_stockout=False,
                )
                skus.append(sku_d)
                sku_meta_by_code[meta["sku"]] = meta
        elif trial == 2:
            # Dedicated full-stockout trial across ALL SKUs under LIFO (including non-divisible total_cost_usd)
            reporting_method = "LIFO"
            tax_rate_pct = 21.0
            skus = [
                {
                    "sku": "SKU-FULLOUT-A",
                    "name": "Prime-Lot Full Exhaustion A",
                    "category": "Accessories",
                    "est_selling_price_usd": 60.00,
                    "selling_disposal_cost_usd": 5.00,
                    "transactions": [
                        {"date": "2026-10-01", "type": "OPENING", "lot_id": "A-O", "units": 7, "unit_cost_usd": 11.17},
                        {"date": "2026-10-14", "type": "PURCHASE", "lot_id": "A-P1", "units": 13, "total_cost_usd": 225.01},
                        {"date": "2026-11-02", "type": "SALE", "lot_id": "A-S1", "units": 11},
                        {"date": "2026-11-18", "type": "PURCHASE", "lot_id": "A-P2", "units": 19, "unit_cost_usd": 23.41},
                        {"date": "2026-12-20", "type": "SALE", "lot_id": "A-S2", "units": 28},
                    ],
                },
                {
                    "sku": "SKU-FULLOUT-B",
                    "name": "Prime-Lot Full Exhaustion B",
                    "category": "Apparel",
                    "est_selling_price_usd": 12.00,
                    "selling_disposal_cost_usd": 15.00,
                    "transactions": [
                        {"date": "2026-10-01", "type": "OPENING", "lot_id": "B-O", "units": 17, "unit_cost_usd": 29.03},
                        {"date": "2026-11-01", "type": "PURCHASE", "lot_id": "B-P1", "units": 23, "unit_cost_usd": 37.97},
                        {"date": "2026-12-01", "type": "SALE", "lot_id": "B-S1", "units": 40},
                    ],
                },
            ]
            sku_meta_by_code = {
                "SKU-FULLOUT-A": {"is_constant_price": False, "is_monotone_rising": False, "is_monotone_falling": False},
                "SKU-FULLOUT-B": {"is_constant_price": False, "is_monotone_rising": True, "is_monotone_falling": False},
            }
        elif trial == 3:
            # Dedicated strictly-rising inflationary trial under LIFO & 35% marginal tax
            reporting_method = "LIFO"
            tax_rate_pct = 35.0
            skus = []
            for s_idx in range(3):
                sku_d, meta = _build_invcost_sku(
                    rng,
                    sku_idx=s_idx,
                    trial=trial,
                    cost_regime="rising",
                    nrv_regime="high",
                    force_stockout=False,
                )
                skus.append(sku_d)
                sku_meta_by_code[meta["sku"]] = meta
        elif trial == 4:
            # Dedicated deep-markdown LCNRV write-down (including disposal > selling_price -> NRV == $0)
            reporting_method = "WEIGHTED_AVERAGE"
            tax_rate_pct = 28.0
            skus = []
            for s_idx, nrv_r in enumerate(("zero_nrv", "markdown")):
                sku_d, meta = _build_invcost_sku(
                    rng,
                    sku_idx=s_idx,
                    trial=trial,
                    cost_regime="volatile",
                    nrv_regime=nrv_r,
                    force_stockout=False,
                )
                skus.append(sku_d)
                sku_meta_by_code[meta["sku"]] = meta
        elif trial == 5:
            # Zero-sales single-SKU edge case (COGS == $0, FIFO == LIFO == WAC)
            reporting_method = "FIFO"
            tax_rate_pct = 20.0
            skus = [
                {
                    "sku": "SKU-NOSALE-005",
                    "name": "Zero-Movement Seasonal Stock",
                    "category": "Seasonal Drinkware",
                    "est_selling_price_usd": 80.00,
                    "selling_disposal_cost_usd": 5.00,
                    "transactions": [
                        {"date": "2026-10-01", "type": "OPENING", "lot_id": "NS-O", "units": 50, "unit_cost_usd": 20.00},
                        {"date": "2026-11-10", "type": "PURCHASE", "lot_id": "NS-P", "units": 30, "unit_cost_usd": 24.50},
                    ],
                }
            ]
            sku_meta_by_code = {
                "SKU-NOSALE-005": {"is_constant_price": False, "is_monotone_rising": True, "is_monotone_falling": False}
            }
        else:
            n_skus = rng.randint(1, 4)
            reporting_method = rng.choice(COSTING_METHODS)
            tax_rate_pct = 0.0 if rng.random() < 0.15 else round(rng.uniform(5.0, 35.0), 2)

            trial_bucket = trial % 7
            skus = []
            if trial_bucket == 0:
                # Dedicated constant-price trial across all SKUs
                is_constant_price_trial = True
                for s_idx in range(n_skus):
                    nrv_r = rng.choices(["high", "markdown", "none"], weights=[60, 25, 15], k=1)[0]
                    sku_d, meta = _build_invcost_sku(
                        rng,
                        sku_idx=s_idx,
                        trial=trial,
                        cost_regime="constant",
                        nrv_regime=nrv_r,
                        force_stockout=False,
                    )
                    skus.append(sku_d)
                    sku_meta_by_code[meta["sku"]] = meta
            elif trial_bucket == 1:
                # Dedicated strictly-rising inflationary trial
                for s_idx in range(n_skus):
                    nrv_r = rng.choices(["high", "mid", "none"], weights=[70, 15, 15], k=1)[0]
                    sku_d, meta = _build_invcost_sku(
                        rng,
                        sku_idx=s_idx,
                        trial=trial,
                        cost_regime="rising",
                        nrv_regime=nrv_r,
                        force_stockout=False,
                    )
                    skus.append(sku_d)
                    sku_meta_by_code[meta["sku"]] = meta
            elif trial_bucket == 2:
                # Dedicated full-stockout trial (at least 1 SKU sells out to 0 units; some sell out ALL)
                all_out = rng.random() < 0.35
                for s_idx in range(n_skus):
                    do_out = all_out or s_idx == 0
                    c_reg = rng.choice(["rising", "falling", "volatile", "constant"])
                    nrv_r = rng.choice(["high", "markdown", "mid"])
                    sku_d, meta = _build_invcost_sku(
                        rng,
                        sku_idx=s_idx,
                        trial=trial,
                        cost_regime=c_reg,
                        nrv_regime=nrv_r,
                        force_stockout=do_out,
                        allow_total_cost_lot=True,
                    )
                    skus.append(sku_d)
                    sku_meta_by_code[meta["sku"]] = meta
            elif trial_bucket == 3:
                # Dedicated markdown LCNRV write-down trial
                for s_idx in range(n_skus):
                    c_reg = rng.choice(["rising", "falling", "volatile"])
                    nrv_r = (
                        "zero_nrv"
                        if (s_idx == 0 and rng.random() < 0.25)
                        else ("markdown" if s_idx == 0 else rng.choice(["markdown", "high", "mid"]))
                    )
                    sku_d, meta = _build_invcost_sku(
                        rng,
                        sku_idx=s_idx,
                        trial=trial,
                        cost_regime=c_reg,
                        nrv_regime=nrv_r,
                        force_stockout=False,
                        allow_total_cost_lot=True,
                    )
                    skus.append(sku_d)
                    sku_meta_by_code[meta["sku"]] = meta
            else:
                # Clean AUDIT_READY & general mixed randomized trials
                clean_trial = trial_bucket == 4
                for s_idx in range(n_skus):
                    c_reg = rng.choices(
                        ["rising", "falling", "volatile", "constant"],
                        weights=[30, 22, 33, 15],
                        k=1,
                    )[0]
                    nrv_r = (
                        rng.choice(["high", "none"])
                        if clean_trial
                        else rng.choices(
                            ["high", "mid", "markdown", "zero_nrv", "none"],
                            weights=[45, 20, 20, 5, 10],
                            k=1,
                        )[0]
                    )
                    do_out = (not clean_trial) and rng.random() < 0.12
                    sku_d, meta = _build_invcost_sku(
                        rng,
                        sku_idx=s_idx,
                        trial=trial,
                        cost_regime=c_reg,
                        nrv_regime=nrv_r,
                        force_stockout=do_out,
                        allow_total_cost_lot=True,
                    )
                    skus.append(sku_d)
                    sku_meta_by_code[meta["sku"]] = meta

        seen_reporting_methods.add(reporting_method)
        seen_sku_counts.add(len(skus))
        if tax_rate_pct == 0.0:
            zero_tax_trials += 1
        if is_constant_price_trial:
            constant_price_trials += 1

        payload: dict[str, Any] = {
            "shop_name": f"ASC 330 Retail Ledger #{trial}",
            "period": f"2026-Q{(trial % 4) + 1}",
            "reporting_method": reporting_method,
            "marginal_tax_rate_pct": tax_rate_pct,
            "skus": skus,
        }
        payload_snap = copy.deepcopy(payload)
        res = audit_inventory_costing(payload)

        # 1) Zero input mutation & all finite numeric outputs
        assert payload == payload_snap
        _assert_all_finite_numbers(res)

        assert res["schema_version"] == INVCOST_SCHEMA_VERSION
        assert res["status"] in INVENTORY_COSTING_STATUSES
        assert res["reporting_method"] == reporting_method
        assert res["deterministic"] is True
        assert res["offline"] is True
        assert res["free"] is True
        seen_statuses.add(str(res["status"]))

        skus_out = res["skus"]
        comp = res["method_comparison"]
        rs = res["reporting_summary"]
        journal_entries = res["journal_entries"]
        alerts_out = res["alerts"]

        assert len(skus_out) == len(skus) == int(rs["sku_count"])

        # 2) Top-level 5-way exact-cent proof flags
        assert res["gafs_conservation_verified"] is True
        assert res["unit_conservation_verified"] is True
        assert res["lifo_reserve_verified"] is True
        assert res["lcnrv_conservation_verified"] is True
        assert res["journal_balanced"] is True

        trial_has_stockout = False

        # 3) Per-SKU exact verification across ALL THREE methods (FIFO, LIFO, WEIGHTED_AVERAGE)
        for s_out in skus_out:
            scode = str(s_out["sku"])
            meta = sku_meta_by_code[scode]

            assert s_out["gafs_conservation_verified"] is True
            assert s_out["unit_conservation_verified"] is True
            assert s_out["lifo_reserve_verified"] is True
            assert s_out["lcnrv_conservation_verified"] is True

            open_u = int(s_out["opening_units"])
            purch_u = int(s_out["purchased_units"])
            sold_u = int(s_out["sold_units"])
            end_u = int(s_out["ending_units"])
            assert open_u + purch_u == int(s_out["gafs_units"]) == sold_u + end_u
            assert end_u >= 0
            if sold_u == 0:
                zero_sales_skus += 1

            open_c = int(s_out["opening_inventory_cents"])
            purch_c = int(s_out["purchases_cents"])
            gafs_c = int(s_out["gafs_cents"])
            assert open_c + purch_c == gafs_c

            nrv_provided = bool(s_out["nrv_provided"])
            if not nrv_provided:
                no_nrv_skus += 1
            else:
                est_p = int(s_out["est_selling_price_cents"])
                disp_c = int(s_out["selling_disposal_cost_cents"])
                nrv_u = int(s_out["nrv_per_unit_cents"])
                assert nrv_u == max(0, est_p - disp_c)
                assert int(s_out["total_nrv_cents"]) == end_u * nrv_u
                if nrv_u == 0:
                    zero_nrv_skus += 1

            methods_map = s_out["methods"]
            assert set(methods_map.keys()) == set(COSTING_METHODS)

            for m_name in COSTING_METHODS:
                mrow = methods_map[m_name]
                assert mrow["gafs_conservation_verified"] is True
                assert mrow["lcnrv_conservation_verified"] is True

                m_cogs = int(mrow["cogs_cents"])
                m_gross = int(mrow["gross_ending_inventory_cents"])
                m_wd = int(mrow["lcnrv_writedown_cents"])
                m_net = int(mrow["net_ending_inventory_cents"])

                # Exact GAFS conservation (0c drift)
                assert open_c + purch_c == m_cogs + m_gross
                # Exact LCNRV conservation (0c drift)
                assert m_wd >= 0
                assert m_net == m_gross - m_wd
                assert m_net >= 0
                if nrv_provided:
                    tot_nrv = int(s_out["total_nrv_cents"])
                    assert m_wd == max(0, m_gross - tot_nrv)
                    assert m_net == min(m_gross, tot_nrv)
                else:
                    assert m_wd == 0
                    assert m_net == m_gross

                # Exact ending layers tie-out to ending_units and gross_ending_inventory_cents
                layers = mrow["ending_layers"]
                assert sum(int(ln["remaining_units"]) for ln in layers) == end_u
                assert sum(int(ln["remaining_value_cents"]) for ln in layers) == m_gross

            if int(s_out["lcnrv_writedown_cents"]) > 0:
                lcnrv_writedown_skus += 1

            # Active reporting method top-level fields must match methods[reporting_method]
            active_m = methods_map[reporting_method]
            assert int(s_out["cogs_cents"]) == int(active_m["cogs_cents"])
            assert int(s_out["gross_ending_inventory_cents"]) == int(
                active_m["gross_ending_inventory_cents"]
            )
            assert int(s_out["lcnrv_writedown_cents"]) == int(active_m["lcnrv_writedown_cents"])
            assert int(s_out["net_ending_inventory_cents"]) == int(
                active_m["net_ending_inventory_cents"]
            )

            # Exact LIFO Reserve accounting duality per SKU (0c drift)
            fifo_m = methods_map["FIFO"]
            lifo_m = methods_map["LIFO"]
            wac_m = methods_map["WEIGHTED_AVERAGE"]
            sku_lifo_res = int(s_out["lifo_reserve_cents"])
            assert sku_lifo_res == (
                int(fifo_m["gross_ending_inventory_cents"])
                - int(lifo_m["gross_ending_inventory_cents"])
            )
            assert sku_lifo_res == (int(lifo_m["cogs_cents"]) - int(fifo_m["cogs_cents"]))

            # Full stockout exactness (0c penny dust across FIFO, LIFO, and Moving WAC!)
            if end_u == 0:
                trial_has_stockout = True
                full_stockout_skus += 1
                for m_name in COSTING_METHODS:
                    mrow = methods_map[m_name]
                    assert int(mrow["gross_ending_inventory_cents"]) == 0
                    assert int(mrow["lcnrv_writedown_cents"]) == 0
                    assert int(mrow["net_ending_inventory_cents"]) == 0
                    assert int(mrow["cogs_cents"]) == gafs_c
                    assert mrow["ending_layers"] == []
                assert sku_lifo_res == 0

            # Constant-price exact equivalence (FIFO == LIFO == WEIGHTED_AVERAGE to 0c!)
            if meta["is_constant_price"]:
                constant_price_skus += 1
                for field in (
                    "cogs_cents",
                    "gross_ending_inventory_cents",
                    "lcnrv_writedown_cents",
                    "net_ending_inventory_cents",
                ):
                    assert int(fifo_m[field]) == int(lifo_m[field]) == int(wac_m[field])
                assert sku_lifo_res == 0

            # Exact integer sandwich theorem under monotonic lot costs (zero rounding exceptions!)
            if meta["is_monotone_rising"]:
                assert (
                    int(lifo_m["gross_ending_inventory_cents"])
                    <= int(wac_m["gross_ending_inventory_cents"])
                    <= int(fifo_m["gross_ending_inventory_cents"])
                )
                assert int(fifo_m["cogs_cents"]) <= int(wac_m["cogs_cents"]) <= int(lifo_m["cogs_cents"])
                assert sku_lifo_res >= 0
                if sku_lifo_res > 0:
                    strictly_rising_positive_reserve_skus += 1
            if meta["is_monotone_falling"]:
                assert (
                    int(fifo_m["gross_ending_inventory_cents"])
                    <= int(wac_m["gross_ending_inventory_cents"])
                    <= int(lifo_m["gross_ending_inventory_cents"])
                )
                assert int(lifo_m["cogs_cents"]) <= int(wac_m["cogs_cents"]) <= int(fifo_m["cogs_cents"])
                assert sku_lifo_res <= 0
                if sku_lifo_res < 0:
                    deflationary_negative_reserve_skus += 1

        if trial_has_stockout:
            full_stockout_trials += 1

        # 4) Portfolio-level 3-Method Aggregation & LIFO Reserve Duality (0c drift)
        for m_name in COSTING_METHODS:
            mc = comp[m_name]
            assert mc["gafs_conservation_verified"] is True
            assert mc["lcnrv_conservation_verified"] is True
            assert int(mc["opening_inventory_cents"]) == sum(
                int(s["opening_inventory_cents"]) for s in skus_out
            )
            assert int(mc["purchases_cents"]) == sum(int(s["purchases_cents"]) for s in skus_out)
            assert int(mc["gafs_cents"]) == (
                int(mc["opening_inventory_cents"]) + int(mc["purchases_cents"])
            )
            assert int(mc["cogs_cents"]) == sum(int(s["methods"][m_name]["cogs_cents"]) for s in skus_out)
            assert int(mc["gross_ending_inventory_cents"]) == sum(
                int(s["methods"][m_name]["gross_ending_inventory_cents"]) for s in skus_out
            )
            assert int(mc["lcnrv_writedown_cents"]) == sum(
                int(s["methods"][m_name]["lcnrv_writedown_cents"]) for s in skus_out
            )
            assert int(mc["net_ending_inventory_cents"]) == sum(
                int(s["methods"][m_name]["net_ending_inventory_cents"]) for s in skus_out
            )
            assert int(mc["opening_inventory_cents"]) + int(mc["purchases_cents"]) == (
                int(mc["cogs_cents"]) + int(mc["gross_ending_inventory_cents"])
            )
            assert int(mc["net_ending_inventory_cents"]) == (
                int(mc["gross_ending_inventory_cents"]) - int(mc["lcnrv_writedown_cents"])
            )

        if is_constant_price_trial:
            for field in (
                "cogs_cents",
                "gross_ending_inventory_cents",
                "lcnrv_writedown_cents",
                "net_ending_inventory_cents",
            ):
                assert (
                    int(comp["FIFO"][field])
                    == int(comp["LIFO"][field])
                    == int(comp["WEIGHTED_AVERAGE"][field])
                )
            assert int(res["lifo_reserve_cents"]) == 0
            assert int(res["lifo_tax_shield_cents"]) == 0

        port_lifo_res = int(res["lifo_reserve_cents"])
        assert port_lifo_res == int(rs["lifo_reserve_cents"])
        assert port_lifo_res == sum(int(s["lifo_reserve_cents"]) for s in skus_out)
        assert port_lifo_res == (
            int(comp["FIFO"]["gross_ending_inventory_cents"])
            - int(comp["LIFO"]["gross_ending_inventory_cents"])
        )
        assert port_lifo_res == (int(comp["LIFO"]["cogs_cents"]) - int(comp["FIFO"]["cogs_cents"]))

        expected_shield = int(
            ((Decimal(port_lifo_res) * Decimal(str(tax_rate_pct))) / _HUNDRED).quantize(
                _ONE, rounding=ROUND_HALF_UP
            )
        )
        assert int(res["lifo_tax_shield_cents"]) == int(rs["lifo_tax_shield_cents"]) == expected_shield
        if tax_rate_pct == 0.0:
            assert int(res["lifo_tax_shield_cents"]) == 0

        # 5) Balanced Period CPA Journal Entry (0c drift)
        sum_dr = sum(int(e["debit_cents"]) for e in journal_entries)
        sum_cr = sum(int(e["credit_cents"]) for e in journal_entries)
        expected_journal_total = int(rs["cogs_cents"]) + int(rs["lcnrv_writedown_cents"])
        assert (
            sum_dr
            == sum_cr
            == int(res["total_debits_cents"])
            == int(res["total_credits_cents"])
            == expected_journal_total
        )
        for je in journal_entries:
            code = str(je["account_code"])
            assert code in INVENTORY_CHART_OF_ACCOUNTS
            seen_gl_codes.add(code)

        for alert in alerts_out:
            code = str(alert["code"])
            assert code in INVCOST_ALERT_CODES
            seen_alerts.add(code)

        # 6) 64-hex RFC-6962 invcost_merkle_root, repeat determinism & SKU-order permutation invariance
        merkle_root = res["invcost_merkle_root"]
        assert isinstance(merkle_root, str)
        assert len(merkle_root) == 64
        assert set(merkle_root) <= _HEX_CHARS

        res_repeat = audit_inventory_costing(payload)
        assert payload == payload_snap
        assert res_repeat["invcost_merkle_root"] == merkle_root
        assert res_repeat["method_comparison"] == comp
        assert res_repeat["reporting_summary"] == rs
        assert res_repeat["skus"] == skus_out
        assert res_repeat["journal_entries"] == journal_entries

        if len(skus) >= 2:
            perm_payload = copy.deepcopy(payload)
            perm_skus = list(perm_payload["skus"])
            rng.shuffle(perm_skus)
            if perm_skus == perm_payload["skus"]:
                perm_skus.reverse()
            perm_payload["skus"] = perm_skus
            perm_snap = copy.deepcopy(perm_payload)
            res_perm = audit_inventory_costing(perm_payload)
            assert perm_payload == perm_snap
            assert res_perm["invcost_merkle_root"] == merkle_root
            assert res_perm["method_comparison"] == comp
            assert res_perm["reporting_summary"] == rs
            assert res_perm["journal_entries"] == journal_entries
            assert sorted(res_perm["skus"], key=lambda s: str(s["sku"])) == sorted(
                skus_out, key=lambda s: str(s["sku"])
            )
            permutation_invariance_verified += 1

    assert seen_reporting_methods == set(COSTING_METHODS)
    assert seen_statuses == set(INVENTORY_COSTING_STATUSES)
    assert seen_alerts == set(INVCOST_ALERT_CODES)
    assert seen_sku_counts == {1, 2, 3, 4}
    assert seen_gl_codes == set(INVENTORY_CHART_OF_ACCOUNTS.keys())
    assert full_stockout_trials >= 20
    assert full_stockout_skus >= 25
    assert constant_price_trials >= 18
    assert constant_price_skus >= 35
    assert strictly_rising_positive_reserve_skus >= 35
    assert deflationary_negative_reserve_skus >= 10
    assert lcnrv_writedown_skus >= 35
    assert zero_nrv_skus >= 4
    assert no_nrv_skus >= 15
    assert zero_tax_trials >= 12
    assert zero_sales_skus >= 1
    assert permutation_invariance_verified >= 90


# ===========================================================================
# 23. ASC 740 Corporate Tax Provision, IRC §41 R&D Credit & IRC §6655 Safe-Harbor (140 trials)
# ===========================================================================

_TAXPROV_PERM_CATALOG: tuple[tuple[str, str, str, int], ...] = (
    ("PERM-MEALS-50", "50% Disallowed Business Meals", "IRC_274_MEALS", 1),
    ("PERM-PENALTIES", "Non-Deductible Regulatory Penalties", "IRC_162F_PENALTIES", 1),
    ("PERM-EXEC-162M", "IRC §162(m) Executive Comp Cap", "IRC_162M_COMP", 1),
    ("PERM-KEYMAN-INS", "Officer Key-Man Life Insurance Premium", "IRC_264_INSURANCE", 1),
    ("PERM-MUNI-INT", "Tax-Exempt Municipal Bond Interest", "IRC_103_EXEMPT_INCOME", -1),
    ("PERM-DRD-243", "Dividends Received Deduction (IRC §243)", "IRC_243_DRD", -1),
)

_TAXPROV_TEMP_CATALOG: tuple[tuple[str, str, str, int], ...] = (
    ("TEMP-MACRS-DEPR", "MACRS Accelerated Depreciation vs GAAP SL", "IRC_168_DEPRECIATION", -1),
    ("TEMP-PREPAID-INS", "Prepaid Insurance Current Tax Deduction", "IRC_461_PREPAID", -1),
    ("TEMP-INSTALLMENT", "Installment Sale Gain Deferral", "IRC_453_INSTALLMENT", -1),
    ("TEMP-ASC606-DEFREV", "ASC 606 Deferred Revenue Tax Acceleration", "IRC_451C_DEFERRED_REV", 1),
    ("TEMP-SEC461-BONUS", "Accrued Bonus & Warranty Reserves (Sec. 461)", "IRC_461H_ACCRUALS", 1),
    ("TEMP-ASC326-CECL", "ASC 326 CECL Bad Debt Allowance", "IRC_166_BAD_DEBT", 1),
)


def _round_half_up_fraction_v4(frac: Fraction) -> int:
    if frac < 0:
        return -_round_half_up_fraction_v4(-frac)
    quotient, remainder = divmod(frac.numerator, frac.denominator)
    if 2 * remainder >= frac.denominator:
        return quotient + 1
    return quotient


def _round_cents_from_usd_v4(amount_usd: float) -> int:
    return int(Decimal(str(amount_usd)).quantize(_CENT, rounding=ROUND_HALF_UP) * _HUNDRED)


def _build_taxprov_diffs(
    rng: random.Random,
    catalog: tuple[tuple[str, str, str, int], ...],
    count: int,
    *,
    max_abs_usd: int,
    allow_zero: bool = True,
) -> list[dict[str, Any]]:
    chosen = rng.sample(catalog, k=count)
    items: list[dict[str, Any]] = []
    for idx, (base_id, name, category, default_sign) in enumerate(chosen):
        if allow_zero and idx == count - 1 and rng.random() < 0.08:
            amt_usd = 0.0
        else:
            sign = default_sign if rng.random() < 0.85 else -default_sign
            mag_cents = rng.randint(50_000, max_abs_usd * 100)
            amt_usd = float(Decimal(sign * mag_cents) / _HUNDRED)
        items.append(
            {
                "id": base_id,
                "name": name,
                "category": category,
                "amount_usd": amt_usd,
            }
        )
    return items


def test_tax_provision_asc740_invariants_140_trials() -> None:
    """Prove 5-way exact-cent ASC 740, IRC §41 R&D credit & IRC §6655 invariants across 140 trials."""
    rng = random.Random(20260924)

    seen_statuses: set[str] = set()
    seen_alerts: set[str] = set()
    seen_rd_methods: set[str] = set()
    seen_safe_harbor_methods: set[str] = set()
    seen_gl_codes: set[str] = set()

    profitable_ptbi_trials = 0
    nol_loss_trials = 0
    zero_ptbi_trials = 0
    zero_state_rate_trials = 0
    qsb_cap_hit_trials = 0
    qsb_partial_offset_trials = 0
    valuation_allowance_trials = 0
    hamilton_non_div4_trials = 0
    large_corp_trials = 0
    permutation_invariance_verified = 0

    for trial in range(140):
        bucket = trial % 7
        tax_year = 2025 + (trial % 4)

        # Rates: federal 15%–28%, state 0%–12%
        fed_rate_pct = 21.0 if trial % 5 == 0 else round(rng.uniform(15.0, 28.0), 2)
        state_rate_pct = (
            0.0 if (bucket == 4 or rng.random() < 0.10) else round(rng.uniform(0.5, 12.0), 2)
        )

        # Pre-tax book income (-$400k to +$4M, plus $0 edge trials)
        if bucket == 1:
            ptbi_usd = round(-rng.uniform(15_000.0, 400_000.0), 2)
        elif bucket == 5 and trial in (5, 40, 75, 110):
            ptbi_usd = 0.0
        elif bucket == 5:
            ptbi_usd = round(rng.uniform(-120_000.0, 250_000.0), 2)
        elif bucket == 0:
            ptbi_usd = round(rng.uniform(400_000.0, 4_000_000.0), 2)
        elif bucket == 2:
            ptbi_usd = round(rng.uniform(500_000.0, 4_000_000.0), 2)
        elif bucket == 3:
            ptbi_usd = round(rng.uniform(250_000.0, 2_500_000.0), 2)
        else:
            if rng.random() < 0.25:
                ptbi_usd = round(-rng.uniform(10_000.0, 400_000.0), 2)
            else:
                ptbi_usd = round(rng.uniform(50_000.0, 4_000_000.0), 2)

        # 0–4 permanent & 0–4 temporary differences (DTA positive & DTL negative)
        if bucket == 3:
            n_perm = rng.randint(1, 4)
            n_temp = rng.randint(1, 4)
        elif bucket == 4:
            n_perm = rng.randint(0, 3)
            n_temp = rng.randint(0, 3)
        else:
            n_perm = rng.randint(0, 4)
            n_temp = rng.randint(0, 4)

        perm_diffs = _build_taxprov_diffs(rng, _TAXPROV_PERM_CATALOG, n_perm, max_abs_usd=95_000)
        temp_diffs = _build_taxprov_diffs(rng, _TAXPROV_TEMP_CATALOG, n_temp, max_abs_usd=220_000)

        # Ensure bucket 0 and 2 regularly include both DTA and DTL items
        if bucket in (0, 2) and len(temp_diffs) >= 2:
            temp_diffs[0]["amount_usd"] = -round(rng.uniform(25_000.0, 250_000.0), 2)
            temp_diffs[1]["amount_usd"] = round(rng.uniform(15_000.0, 140_000.0), 2)

        # IRC §41 R&D Credit inputs (NONE, 6% startup ASC, 14% standard ASC, QSB cap tests)
        if bucket == 0:
            # High QRE 14% standard ASC credit + QSB cap stress (above $500k cap on half)
            hit_qsb_cap = (trial // 7) % 2 == 0
            if hit_qsb_cap:
                prior_3yr = [
                    round(rng.uniform(150_000.0, 400_000.0), 2),
                    round(rng.uniform(180_000.0, 450_000.0), 2),
                    round(rng.uniform(200_000.0, 500_000.0), 2),
                ]
                curr_qre = round(rng.uniform(4_500_000.0, 7_500_000.0), 2)
                is_qsb = True
                qsb_elec = round(rng.uniform(550_000.0, 750_000.0), 2)
            else:
                prior_3yr = [
                    round(rng.uniform(120_000.0, 350_000.0), 2),
                    round(rng.uniform(150_000.0, 400_000.0), 2),
                    round(rng.uniform(180_000.0, 450_000.0), 2),
                ]
                curr_qre = round(rng.uniform(350_000.0, 1_400_000.0), 2)
                is_qsb = rng.random() < 0.70
                qsb_elec = round(rng.uniform(5_000.0, 80_000.0), 2) if is_qsb else 0.0
        elif bucket == 1:
            # Startup 6% ASC credit (0/1/2 prior years or a zero entry in prior_3yr)
            curr_qre = round(rng.uniform(120_000.0, 1_200_000.0), 2)
            prior_mode = rng.choice(["empty", "one", "two", "zero_in_three"])
            if prior_mode == "empty":
                prior_3yr = []
            elif prior_mode == "one":
                prior_3yr = [round(rng.uniform(50_000.0, 200_000.0), 2)]
            elif prior_mode == "two":
                prior_3yr = [
                    round(rng.uniform(50_000.0, 200_000.0), 2),
                    round(rng.uniform(80_000.0, 250_000.0), 2),
                ]
            else:
                prior_3yr = [
                    0.0,
                    round(rng.uniform(60_000.0, 250_000.0), 2),
                    round(rng.uniform(80_000.0, 300_000.0), 2),
                ]
            is_qsb = rng.random() < 0.75
            qsb_elec = round(rng.uniform(10_000.0, 250_000.0), 2) if is_qsb else 0.0
        elif bucket == 4:
            # Zero QRE (NONE method)
            curr_qre = 0.0
            prior_3yr = [100_000.0, 120_000.0, 140_000.0] if rng.random() < 0.5 else []
            is_qsb = False
            qsb_elec = 0.0
        else:
            rd_choice = rng.choice(["none", "startup6", "standard14", "below_base14"])
            if rd_choice == "none":
                curr_qre = 0.0
                prior_3yr = []
                is_qsb = False
                qsb_elec = 0.0
            elif rd_choice == "startup6":
                curr_qre = round(rng.uniform(80_000.0, 950_000.0), 2)
                prior_3yr = [0.0, 0.0, 0.0] if rng.random() < 0.5 else []
                is_qsb = rng.random() < 0.5
                qsb_elec = round(rng.uniform(0.0, 120_000.0), 2) if is_qsb else 0.0
            elif rd_choice == "below_base14":
                # Current QRE <= 50% of prior 3-year average -> 0 excess credit
                prior_3yr = [600_000.0, 700_000.0, 800_000.0]
                curr_qre = round(rng.uniform(100_000.0, 320_000.0), 2)
                is_qsb = rng.random() < 0.5
                qsb_elec = round(rng.uniform(0.0, 25_000.0), 2)
            else:
                prior_3yr = [
                    round(rng.uniform(100_000.0, 400_000.0), 2),
                    round(rng.uniform(120_000.0, 450_000.0), 2),
                    round(rng.uniform(150_000.0, 500_000.0), 2),
                ]
                curr_qre = round(rng.uniform(350_000.0, 1_500_000.0), 2)
                is_qsb = rng.random() < 0.5
                qsb_elec = round(rng.uniform(0.0, 600_000.0), 2) if rng.random() < 0.5 else 0.0

        # IRC §6655 Estimated Payments & Small vs Large Corp Safe Harbor
        if bucket == 2:
            is_large_corp = True
            prior_tax_usd = round(rng.uniform(10_000.0, 120_000.0), 2)
        elif bucket == 3:
            is_large_corp = False
            # Odd-cent prior tax smaller than current tax -> triggers PRIOR_YEAR_100PCT_SAFE_HARBOR & non-div-4 Hamilton
            odd_cents = rng.randint(1, 3)
            prior_tax_usd = float(Decimal(rng.randint(8_000, 40_000) * 100 + odd_cents) / _HUNDRED)
        else:
            is_large_corp = rng.random() < 0.35
            prior_tax_usd = 0.0 if rng.random() < 0.25 else round(rng.uniform(5_000.0, 1_200_000.0), 2)

        pay_mode = rng.choice(["q1_q3_paid", "fully_paid", "underpaid", "overpaid", "none_paid"])
        if bucket == 3 and (trial // 7) % 2 == 0:
            pay_mode = "fully_paid"
        if pay_mode == "none_paid":
            payments_ytd = [0.0, 0.0, 0.0, 0.0]
        elif pay_mode == "fully_paid":
            q_amt = round(rng.uniform(250_000.0, 450_000.0), 2)
            payments_ytd = [q_amt, q_amt, q_amt, q_amt]
        elif pay_mode == "overpaid":
            q_amt = round(rng.uniform(300_000.0, 600_000.0), 2)
            payments_ytd = [q_amt, q_amt, q_amt, q_amt]
        elif pay_mode == "q1_q3_paid":
            q_amt = round(rng.uniform(5_000.0, 80_000.0), 2)
            payments_ytd = [q_amt, q_amt, q_amt, 0.0]
        else:
            payments_ytd = [round(rng.uniform(0.0, 35_000.0), 2) for _ in range(4)]

        payload: dict[str, Any] = {
            "shop_name": f"ASC740 C-Corp #{trial}",
            "tax_year": tax_year,
            "pre_tax_book_income_usd": ptbi_usd,
            "federal_statutory_rate_pct": fed_rate_pct,
            "blended_state_rate_pct": state_rate_pct,
            "permanent_differences": perm_diffs,
            "temporary_differences": temp_diffs,
            "rd_credit": {
                "current_year_qre_usd": curr_qre,
                "prior_3yr_qre_usd": prior_3yr,
                "is_qualified_small_business": is_qsb,
                "qsb_payroll_offset_election_usd": qsb_elec,
            },
            "estimated_payments": {
                "prior_year_tax_liability_usd": prior_tax_usd,
                "payments_made_ytd_usd": payments_ytd,
                "is_large_corp": is_large_corp,
            },
        }

        # Optional ASC 740-10-30-5 Valuation Allowance on a subset of trials
        if bucket == 1 and (trial // 7) % 2 == 0:
            payload["valuation_allowance_pct"] = round(rng.uniform(10.0, 100.0), 2)
        elif bucket == 4 and (trial // 7) % 2 == 0:
            payload["valuation_allowance_usd"] = round(rng.uniform(1_000.0, 40_000.0), 2)

        payload_snap = copy.deepcopy(payload)
        res = compute_tax_provision(payload)

        # 1) Zero input mutation & finite numeric hygiene
        assert payload == payload_snap
        _assert_all_finite_numbers(res)

        assert res["schema_version"] == TAX_PROVISION_SCHEMA_VERSION
        assert res["status"] in TAX_PROVISION_STATUSES
        assert res["tax_year"] == tax_year
        assert res["deterministic"] is True
        assert res["offline"] is True
        assert res["free"] is True
        seen_statuses.add(str(res["status"]))

        if ptbi_usd > 0.0:
            profitable_ptbi_trials += 1
        elif ptbi_usd == 0.0:
            zero_ptbi_trials += 1
        if state_rate_pct == 0.0:
            zero_state_rate_trials += 1
        if is_large_corp:
            large_corp_trials += 1

        # 2) All 5 top-level exact-cent verification flags
        assert res["m1_bridge_verified"] is True
        assert res["provision_conservation_verified"] is True
        assert res["etr_reconciliation_verified"] is True
        assert res["quarterly_schedule_verified"] is True
        assert res["journal_balanced"] is True

        m1 = res["m1_bridge"]
        ps = res["provision_summary"]
        etr = res["etr_reconciliation"]
        rd = res["rd_credit_detail"]
        est = res["estimated_tax_summary"]
        q_sched = res["quarterly_schedule"]
        journal_entries = res["journal_entries"]
        alerts_out = res["alerts"]

        # 3) Exact 0c Schedule M-1 Book-to-Tax Bridge proof
        assert m1["m1_bridge_verified"] is True
        ptbi_c = int(m1["pre_tax_book_income_cents"])
        net_perm_c = int(m1["net_permanent_diff_cents"])
        net_temp_c = int(m1["net_temporary_diff_cents"])
        taxable_c = int(m1["taxable_income_cents"])
        assert ptbi_c == _round_cents_from_usd_v4(ptbi_usd)
        assert net_perm_c == sum(int(p["amount_cents"]) for p in m1["permanent_differences"])
        assert net_temp_c == sum(int(t["amount_cents"]) for t in m1["temporary_differences"])
        assert ptbi_c + net_perm_c + net_temp_c == taxable_c == int(ps["taxable_income_cents"])

        if taxable_c > 0:
            assert int(ps["nol_generated_cents"]) == 0
            assert int(ps["federal_taxable_income_cents"]) == max(
                0, taxable_c - int(ps["current_state_tax_cents"])
            )
        else:
            nol_loss_trials += 1
            assert int(ps["nol_generated_cents"]) == -taxable_c
            assert int(ps["current_state_tax_cents"]) == 0
            assert int(ps["current_federal_tax_gross_cents"]) == 0
            assert int(ps["current_tax_net_cents"]) == 0

        # 4) Exact 0c ASC 740 Provision Conservation proof
        curr_net_c = int(ps["current_tax_net_cents"])
        net_def_exp_c = int(ps["net_deferred_tax_expense_cents"])
        total_prov_c = int(ps["total_tax_provision_cents"])
        assert total_prov_c == curr_net_c + net_def_exp_c
        assert int(ps["current_tax_gross_cents"]) == (
            int(ps["current_federal_tax_gross_cents"]) + int(ps["current_state_tax_cents"])
        )
        assert curr_net_c == (
            int(ps["current_federal_tax_net_cents"]) + int(ps["current_state_tax_cents"])
        )
        assert int(ps["current_federal_tax_net_cents"]) == (
            int(ps["current_federal_tax_gross_cents"]) - int(ps["rd_credit_applied_current_cents"])
        )
        assert int(ps["gross_dta_cents"]) == (
            int(ps["temp_dta_cents"])
            + int(ps["nol_dta_cents"])
            + int(ps["rd_credit_carryforward_dta_cents"])
        )
        va_c = int(ps["valuation_allowance_cents"])
        assert 0 <= va_c <= int(ps["gross_dta_cents"])
        if va_c > 0:
            valuation_allowance_trials += 1
        assert int(ps["total_dta_cents"]) == int(ps["gross_dta_cents"]) - va_c
        assert net_def_exp_c == int(ps["total_dtl_cents"]) - int(ps["total_dta_cents"])
        assert int(ps["net_deferred_tax_position_cents"]) == -net_def_exp_c
        assert int(ps["net_income_after_tax_cents"]) == ptbi_c - total_prov_c

        # 5) Exact IRC §41 R&D Credit (6% startup vs 14% standard ASC) & $500k QSB Payroll Cap proof
        rd_method = str(rd["method"])
        seen_rd_methods.add(rd_method)
        curr_qre_c = _round_cents_from_usd_v4(curr_qre)
        prior_c = [_round_cents_from_usd_v4(x) for x in prior_3yr]
        has_3_pos = len(prior_c) == 3 and all(q > 0 for q in prior_c)
        if curr_qre_c == 0:
            assert rd_method == "NONE"
            assert int(rd["gross_credit_cents"]) == 0
        elif has_3_pos:
            assert rd_method == "ASC_STANDARD_14PCT"
            exp_base_c = _round_half_up_fraction_v4(Fraction(sum(prior_c), 6))
            exp_excess_c = max(0, curr_qre_c - exp_base_c)
            exp_gross_c = int(
                ((Decimal(exp_excess_c) * RD_ASC_STANDARD_RATE_PCT) / _HUNDRED).quantize(
                    _ONE, rounding=ROUND_HALF_UP
                )
            )
            assert int(rd["base_amount_cents"]) == exp_base_c
            assert int(rd["excess_qre_cents"]) == exp_excess_c
            assert int(rd["gross_credit_cents"]) == exp_gross_c
        else:
            assert rd_method == "ASC_STARTUP_6PCT"
            exp_gross_c = int(
                ((Decimal(curr_qre_c) * RD_ASC_STARTUP_RATE_PCT) / _HUNDRED).quantize(
                    _ONE, rounding=ROUND_HALF_UP
                )
            )
            assert int(rd["base_amount_cents"]) == 0
            assert int(rd["excess_qre_cents"]) == curr_qre_c
            assert int(rd["gross_credit_cents"]) == exp_gross_c

        gross_rd_c = int(rd["gross_credit_cents"])
        qsb_req_c = int(rd["qsb_payroll_offset_requested_cents"])
        qsb_app_c = int(rd["qsb_payroll_offset_applied_cents"])
        assert 0 <= qsb_app_c <= QSB_PAYROLL_OFFSET_CAP_CENTS
        assert qsb_app_c <= gross_rd_c
        if not is_qsb:
            assert qsb_app_c == 0
        elif qsb_req_c > 0 and gross_rd_c > 0:
            assert qsb_app_c == min(qsb_req_c, gross_rd_c, QSB_PAYROLL_OFFSET_CAP_CENTS)
            if qsb_app_c == QSB_PAYROLL_OFFSET_CAP_CENTS and qsb_req_c > QSB_PAYROLL_OFFSET_CAP_CENTS:
                assert rd["qsb_payroll_offset_capped"] is True
                qsb_cap_hit_trials += 1
            elif qsb_app_c > 0:
                qsb_partial_offset_trials += 1
        assert int(rd["income_tax_credit_available_cents"]) == gross_rd_c - qsb_app_c
        assert (
            int(rd["income_tax_credit_applied_current_cents"])
            + int(rd["income_tax_credit_carryforward_cents"])
            == int(rd["income_tax_credit_available_cents"])
        )
        assert int(rd["income_tax_credit_applied_current_cents"]) <= max(
            0, int(ps["current_federal_tax_gross_cents"])
        )

        # 6) Exact 0c ASC 740 ETR Reconciliation Bridge proof
        assert etr["etr_reconciliation_verified"] is True
        bridge_sum_c = sum(int(b["tax_effect_cents"]) for b in etr["bridge_items"])
        assert bridge_sum_c == int(etr["bridge_items_sum_cents"])
        assert (
            int(etr["expected_tax_at_fed_statutory_cents"]) + bridge_sum_c
            == total_prov_c
            == int(etr["total_tax_provision_cents"])
        )
        if ptbi_c == 0:
            assert etr["effective_tax_rate_pct"] is None
            assert ps["effective_tax_rate_pct"] is None
        else:
            assert etr["effective_tax_rate_pct"] is not None
            assert math.isfinite(float(etr["effective_tax_rate_pct"]))

        # 7) Exact 0c IRC §6655 Safe-Harbor & <= 1c Hamilton Spread across Q1–Q4 proof
        assert len(q_sched) == 4
        assert [q["quarter"] for q in q_sched] == ["Q1", "Q2", "Q3", "Q4"]
        req_sh_c = int(est["required_annual_safe_harbor_cents"])
        prior_tax_c = int(est["prior_year_tax_liability_cents"])
        sh_method = str(est["safe_harbor_method"])
        seen_safe_harbor_methods.add(sh_method)
        if curr_net_c <= 0:
            assert req_sh_c == 0
            assert sh_method == "ZERO_CURRENT_TAX_LIABILITY"
        elif is_large_corp:
            assert req_sh_c == curr_net_c
            assert sh_method == "LARGE_CORP_100PCT_CURRENT_YEAR"
        elif 0 < prior_tax_c <= curr_net_c:
            assert req_sh_c == prior_tax_c
            assert sh_method == "PRIOR_YEAR_100PCT_SAFE_HARBOR"
        else:
            assert req_sh_c == curr_net_c
            assert sh_method == "CURRENT_YEAR_100PCT_SAFE_HARBOR"

        q_reqs = [int(q["required_cents"]) for q in q_sched]
        assert sum(q_reqs) == req_sh_c
        assert max(q_reqs) - min(q_reqs) <= 1
        if req_sh_c % 4 != 0:
            assert max(q_reqs) - min(q_reqs) == 1
            hamilton_non_div4_trials += 1
        assert int(q_sched[-1]["cumulative_required_cents"]) == req_sh_c
        assert int(q_sched[-1]["cumulative_paid_cents"]) == int(est["total_payments_made_ytd_cents"])
        assert (
            int(q_sched[-1]["remaining_due_cents"])
            == int(est["q4_cash_due_cents"])
            == int(est["remaining_safe_harbor_due_cents"])
            == max(0, req_sh_c - int(est["total_payments_made_ytd_cents"]))
        )

        # 8) Exact 0c Balanced CPA ASC 740 Journal Entry proof
        sum_dr = sum(int(e["debit_cents"]) for e in journal_entries)
        sum_cr = sum(int(e["credit_cents"]) for e in journal_entries)
        assert sum_dr == sum_cr == int(res["total_debits_cents"]) == int(res["total_credits_cents"])
        for je in journal_entries:
            code = str(je["account_code"])
            assert code in TAX_CHART_OF_ACCOUNTS
            seen_gl_codes.add(code)
            dr_c = int(je["debit_cents"])
            cr_c = int(je["credit_cents"])
            assert dr_c >= 0
            assert cr_c >= 0
            assert (dr_c == 0) ^ (cr_c == 0)

        for alert in alerts_out:
            assert alert["code"] in TAX_PROVISION_ALERT_CODES
            assert alert["severity"] in TAX_PROVISION_ALERT_SEVERITIES
            seen_alerts.add(str(alert["code"]))

        # 9) 64-hex RFC-6962 taxprov_merkle_root, repeat determinism & perm/temp permutation invariance
        merkle_root = res["taxprov_merkle_root"]
        assert isinstance(merkle_root, str)
        assert len(merkle_root) == 64
        assert set(merkle_root) <= _HEX_CHARS

        res_repeat = compute_tax_provision(payload)
        assert payload == payload_snap
        assert res_repeat["taxprov_merkle_root"] == merkle_root
        assert res_repeat["provision_summary"] == ps
        assert res_repeat["etr_reconciliation"] == etr
        assert res_repeat["rd_credit_detail"] == rd
        assert res_repeat["estimated_tax_summary"] == est
        assert res_repeat["quarterly_schedule"] == q_sched
        assert res_repeat["journal_entries"] == journal_entries
        assert res_repeat["alerts"] == alerts_out

        if len(perm_diffs) >= 2 or len(temp_diffs) >= 2:
            perm_payload = copy.deepcopy(payload)
            if len(perm_diffs) >= 2:
                p_list = list(perm_payload["permanent_differences"])
                rng.shuffle(p_list)
                if p_list == perm_payload["permanent_differences"]:
                    p_list.reverse()
                perm_payload["permanent_differences"] = p_list
            if len(temp_diffs) >= 2:
                t_list = list(perm_payload["temporary_differences"])
                rng.shuffle(t_list)
                if t_list == perm_payload["temporary_differences"]:
                    t_list.reverse()
                perm_payload["temporary_differences"] = t_list
            perm_snap = copy.deepcopy(perm_payload)
            res_perm = compute_tax_provision(perm_payload)
            assert perm_payload == perm_snap
            assert res_perm["taxprov_merkle_root"] == merkle_root
            assert res_perm["provision_summary"] == ps
            assert res_perm["etr_reconciliation"] == etr
            assert res_perm["rd_credit_detail"] == rd
            assert res_perm["estimated_tax_summary"] == est
            assert res_perm["quarterly_schedule"] == q_sched
            assert res_perm["journal_entries"] == journal_entries
            assert res_perm["alerts"] == alerts_out
            permutation_invariance_verified += 1

    assert seen_statuses == set(TAX_PROVISION_STATUSES)
    assert seen_alerts == set(TAX_PROVISION_ALERT_CODES)
    assert seen_rd_methods == {"NONE", "ASC_STARTUP_6PCT", "ASC_STANDARD_14PCT"}
    assert seen_safe_harbor_methods == {
        "ZERO_CURRENT_TAX_LIABILITY",
        "LARGE_CORP_100PCT_CURRENT_YEAR",
        "PRIOR_YEAR_100PCT_SAFE_HARBOR",
        "CURRENT_YEAR_100PCT_SAFE_HARBOR",
    }
    assert seen_gl_codes == set(TAX_CHART_OF_ACCOUNTS.keys())
    assert profitable_ptbi_trials >= 80
    assert nol_loss_trials >= 25
    assert zero_ptbi_trials >= 4
    assert zero_state_rate_trials >= 18
    assert qsb_cap_hit_trials >= 8
    assert qsb_partial_offset_trials >= 10
    assert valuation_allowance_trials >= 10
    assert hamilton_non_div4_trials >= 40
    assert large_corp_trials >= 30
    assert permutation_invariance_verified >= 100


# ===========================================================================
# 24. 8-Engine Board Deck & Investor Governance Merkle Orchestrator (140 trials)
# ===========================================================================

_BP_EXTERNAL_URL_RE = re.compile(r"(?:https?:)?//", re.IGNORECASE)
_BP_JPEG_REF_RE = re.compile(r"\.jpe?g\b", re.IGNORECASE)
_BP_DISALLOWED_HTML_TAG_RE = re.compile(r"<\s*(?:script|link|iframe|object|embed)\b", re.IGNORECASE)

_BP_COMPANY_PREFIXES: tuple[str, ...] = (
    "Northstar Commerce",
    "Harbor & Pine",
    "Apex Foundry",
    "Redwood Cloud",
    "Summit Retail",
    "Cedar's Craft",
    "Vanguard Digital",
    "Meridian Ventures",
)

_BP_QUARTERS: tuple[str, ...] = (
    "2026-Q1",
    "2026-Q2",
    "2026-Q3",
    "2026-Q4",
    "2027-Q1",
    "2027-Q2",
)

_BP_REVREC_PERIODS: tuple[str, ...] = (
    "2026-10",
    "2026-11",
    "2026-12",
    "2027-01",
    "2027-02",
    "2027-03",
)


def _expected_board_grade(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def _flip_hex_nibble(hex_str: str) -> str:
    return ("0" if hex_str[0] != "0" else "1") + hex_str[1:]


def _build_board_pack_override_for_engine(
    rng: random.Random,
    base_ei: dict[str, Any],
    engine_id: str,
    *,
    posture: str,
    trial: int,
) -> Any:
    """Build a fast, schema-valid randomized override for one of the 8 board-pack sub-engines."""
    if engine_id == "financial_statements":
        fs = copy.deepcopy(base_ei["financial_statements"])
        if posture == "clean":
            fs["income_activity"]["gross_revenue_usd"] = round(rng.uniform(220_000.0, 420_000.0), 2)
            fs["income_activity"]["payroll_and_ops_usd"] = round(rng.uniform(20_000.0, 38_000.0), 2)
        elif posture == "stressed":
            fs["income_activity"]["gross_revenue_usd"] = round(rng.uniform(20_000.0, 45_000.0), 2)
            fs["income_activity"]["payroll_and_ops_usd"] = round(rng.uniform(75_000.0, 125_000.0), 2)
            fs["working_capital_ending"]["accounts_payable_usd"] = round(
                rng.uniform(165_000.0, 230_000.0), 2
            )
            fs["working_capital_ending"]["accounts_receivable_usd"] = round(
                rng.uniform(4_000.0, 12_000.0), 2
            )
        else:
            fs["income_activity"]["gross_revenue_usd"] = round(rng.uniform(110_000.0, 290_000.0), 2)
            fs["income_activity"]["marketing_ads_usd"] = round(rng.uniform(14_000.0, 48_000.0), 2)
        return fs

    if engine_id == "subscription_metrics":
        subs = copy.deepcopy(base_ei["subscription_metrics"])
        if posture == "clean":
            for row in subs:
                if row.get("status") == "DUNNING":
                    row["status"] = "ACTIVE"
                    row["failed_payment_attempts"] = 0
                    row["days_past_due"] = 0
                if row.get("status") == "ACTIVE":
                    row["curr_mrr_usd"] = round(
                        float(row["curr_mrr_usd"]) + rng.uniform(0.0, 25.0), 2
                    )
        elif posture == "stressed":
            for row in subs[:6]:
                row["status"] = "CHURNED"
                row["curr_mrr_usd"] = 0.0
            for row in subs[6:10]:
                row["status"] = "DUNNING"
                row["failed_payment_attempts"] = rng.randint(2, 4)
                row["days_past_due"] = rng.randint(15, 35)
        else:
            for row in subs:
                if row.get("status") == "ACTIVE":
                    row["curr_mrr_usd"] = round(
                        max(19.0, float(row["curr_mrr_usd"]) + rng.uniform(-10.0, 30.0)), 2
                    )
        return subs

    if engine_id == "cash_runway":
        rw = copy.deepcopy(base_ei["cash_runway"])
        if posture == "clean":
            rw["opening_cash_usd"] = round(rng.uniform(8_000.0, 22_000.0), 2)
            rw["supplier_terms"] = rng.choice(["NET15", "NET30"])
            rw["safety_buffer_usd"] = round(rng.uniform(300.0, 750.0), 2)
        elif posture == "stressed":
            rw["opening_cash_usd"] = round(rng.uniform(50.0, 450.0), 2)
            rw["supplier_terms"] = "NET0"
            rw["fixed_bills"][0]["amount_usd"] = round(rng.uniform(900.0, 2_200.0), 2)
            rw["safety_buffer_usd"] = round(rng.uniform(800.0, 1_500.0), 2)
        else:
            rw["opening_cash_usd"] = round(rng.uniform(650.0, 6_500.0), 2)
            rw["supplier_terms"] = rng.choice(["NET0", "NET15", "NET30", "SPLIT_50_50"])
            rw["fixed_bills"][0]["amount_usd"] = round(rng.uniform(80.0, 450.0), 2)
        return rw

    if engine_id == "cap_table":
        ct = copy.deepcopy(base_ei["cap_table"])
        if posture == "clean":
            pre_val = round(rng.uniform(22_000_000.0, 38_000_000.0), 2)
            new_money = round(rng.uniform(1_500_000.0, 3_000_000.0), 2)
            ct["safes"] = []
            ct["convertible_notes"] = []
            ct["round_terms"]["pre_money_valuation_usd"] = pre_val
            ct["round_terms"]["new_money_usd"] = new_money
            ct["round_terms"]["target_option_pool_pct"] = round(rng.uniform(6.0, 10.0), 2)
            ct["round_terms"]["liquidation_preference_multiple"] = 1.0
            ct["round_terms"]["participating_preferred"] = False
            ct["new_investors"] = [
                {"holder_id": "INV-1", "name": "Lead VC", "investment_usd": new_money}
            ]
            ct["exit_valuations_usd"] = [round(pre_val * 1.5, 2), round(pre_val * 3.0, 2)]
        elif posture == "stressed":
            pre_val = round(rng.uniform(5_000_000.0, 8_500_000.0), 2)
            new_money = round(rng.uniform(6_000_000.0, 9_500_000.0), 2)
            ct["round_terms"]["pre_money_valuation_usd"] = pre_val
            ct["round_terms"]["new_money_usd"] = new_money
            ct["round_terms"]["target_option_pool_pct"] = round(rng.uniform(14.0, 20.0), 2)
            ct["round_terms"]["liquidation_preference_multiple"] = 2.0
            ct["round_terms"]["participating_preferred"] = True
            ct["new_investors"] = [
                {"holder_id": "INV-1", "name": "Growth Equity", "investment_usd": new_money}
            ]
            ct["exit_valuations_usd"] = [round(new_money * 1.1, 2), round(pre_val * 3.0, 2)]
        else:
            pre_val = round(rng.uniform(10_000_000.0, 22_000_000.0), 2)
            new_money = round(rng.uniform(2_500_000.0, 5_500_000.0), 2)
            lead_amt = round(new_money * 0.70, 2)
            co_amt = round(new_money - lead_amt, 2)
            ct["round_terms"]["pre_money_valuation_usd"] = pre_val
            ct["round_terms"]["new_money_usd"] = new_money
            ct["round_terms"]["target_option_pool_pct"] = round(rng.uniform(10.0, 15.0), 2)
            ct["round_terms"]["liquidation_preference_multiple"] = rng.choice([1.0, 1.5])
            ct["round_terms"]["participating_preferred"] = rng.random() < 0.30
            ct["new_investors"] = [
                {"holder_id": "INV-1", "name": "Lead VC", "investment_usd": lead_amt},
                {"holder_id": "INV-2", "name": "Co-Investor", "investment_usd": co_amt},
            ]
            ct["exit_valuations_usd"] = [
                round(pre_val * 0.8, 2),
                round(pre_val * 2.5, 2),
            ]
        return ct

    if engine_id == "debt_covenants":
        dc = copy.deepcopy(base_ei["debt_covenants"])
        term_only = [f for f in dc["facilities"] if f["facility_type"] == "TERM_LOAN"]
        non_rbf = [f for f in dc["facilities"] if f["facility_type"] != "RBF"]
        if posture == "clean":
            dc["financial_metrics"]["ebitda_usd"] = round(rng.uniform(1_800_000.0, 3_200_000.0), 2)
            dc["financial_metrics"]["cash_usd"] = round(rng.uniform(600_000.0, 1_200_000.0), 2)
            dc["sofr_shock_bps"] = 0
            fac = copy.deepcopy(term_only[0])
            fac["remaining_months"] = rng.choice([12, 18, 24])
            dc["facilities"] = [fac]
        elif posture == "stressed":
            dc["financial_metrics"]["ebitda_usd"] = round(rng.uniform(140_000.0, 280_000.0), 2)
            dc["financial_metrics"]["cash_usd"] = round(rng.uniform(40_000.0, 160_000.0), 2)
            dc["sofr_shock_bps"] = rng.choice([200, 300, 400])
            # Keep RBF + floating revolver + term loan with concise remaining terms for speed
            short_facs = []
            for fac in dc["facilities"][:3]:
                f_copy = copy.deepcopy(fac)
                if "remaining_months" in f_copy:
                    f_copy["remaining_months"] = min(int(f_copy["remaining_months"]), 18)
                short_facs.append(f_copy)
            dc["facilities"] = short_facs
        else:
            dc["financial_metrics"]["ebitda_usd"] = round(rng.uniform(420_000.0, 1_300_000.0), 2)
            dc["financial_metrics"]["cash_usd"] = round(rng.uniform(180_000.0, 550_000.0), 2)
            dc["sofr_shock_bps"] = rng.choice([0, 100, 200])
            use_rbf = rng.random() < 0.40
            chosen_facs = dc["facilities"][:3] if use_rbf else non_rbf[:2]
            short_facs = []
            for fac in chosen_facs:
                f_copy = copy.deepcopy(fac)
                if "remaining_months" in f_copy:
                    f_copy["remaining_months"] = min(int(f_copy["remaining_months"]), 24)
                short_facs.append(f_copy)
            dc["facilities"] = short_facs
        return dc

    if engine_id == "treasury_sweep":
        ts = copy.deepcopy(base_ei["treasury_sweep"])
        ts["policy"]["state_tax_rate_pct"] = (
            0.0 if trial % 6 == 0 else round(rng.uniform(3.5, 13.3), 2)
        )
        if posture == "clean":
            bal = round(rng.uniform(80_000.0, 120_000.0), 2)
            ts["accounts"] = [
                {
                    "account_id": "CHK-01",
                    "name": "Operating Checking A",
                    "institution": "Bank A",
                    "bank_charter": "Bank Charter A",
                    "account_type": "DEPOSITORY_CHECKING",
                    "balance_usd": bal,
                    "apy_pct": 4.85,
                },
                {
                    "account_id": "CHK-02",
                    "name": "Payroll Checking B",
                    "institution": "Bank B",
                    "bank_charter": "Bank Charter B",
                    "account_type": "DEPOSITORY_CHECKING",
                    "balance_usd": bal,
                    "apy_pct": 4.85,
                },
            ]
        elif posture == "stressed":
            ts["accounts"][0]["balance_usd"] = round(rng.uniform(1_100_000.0, 2_400_000.0), 2)
            ts["accounts"][0]["apy_pct"] = 0.01
            ts["accounts"][1]["balance_usd"] = round(rng.uniform(350_000.0, 750_000.0), 2)
        else:
            ts["accounts"][0]["balance_usd"] = round(rng.uniform(180_000.0, 950_000.0), 2)
            ts["accounts"][1]["balance_usd"] = round(rng.uniform(100_000.0, 450_000.0), 2)
        return ts

    if engine_id == "rev_rec":
        rr = copy.deepcopy(base_ei["rev_rec"])
        if posture == "clean":
            rr["report_period"] = "2026-12"
            c_val = round(rng.uniform(10_000.0, 24_000.0), 2)
            rr["contracts"] = [
                {
                    "contract_id": f"CTR-CLEAN-{i}",
                    "customer_name": f"Enterprise Client {i}",
                    "description": "6-Month SaaS Subscription",
                    "billing_period": "2026-12",
                    "contract_value_usd": c_val,
                    "credit_memos": [],
                    "obligations": [
                        {
                            "obligation_id": f"POB-{i}",
                            "name": "Cloud SaaS",
                            "ssp_usd": c_val,
                            "recognition_method": "RATABLE_MONTHLY",
                            "start_period": "2026-12",
                            "term_months": 6,
                        }
                    ],
                }
                for i in range(1, 4)
            ]
        else:
            rr["report_period"] = rng.choice(_BP_REVREC_PERIODS)
            # Keep 2–3 contracts for snappy runtime while exercising SSP + breakage + deferrals
            rr["contracts"] = rr["contracts"][: rng.choice([2, 3])]
            rr["contracts"][0]["contract_value_usd"] = round(rng.uniform(24_000.0, 60_000.0), 2)
        return rr

    # intercompany_consolidation
    ic = copy.deepcopy(base_ei["intercompany_consolidation"])
    ic["reporting_currency"] = rng.choice(["USD", "EUR", "GBP"])
    if posture == "clean":
        # Align IC-03 AR/AP so mismatch == 0 while keeping US-OPCO balance sheet balanced at 0c
        ic["entities"][0]["balance_sheet"]["interco_receivable"] = 12_000.0
        ic["entities"][0]["balance_sheet"]["cash"] = round(
            float(ic["entities"][0]["balance_sheet"]["cash"]) + 350.0, 2
        )
        for pair in ic["intercompany_pairs"]:
            if pair["pair_id"] == "IC-03":
                pair["seller_amount_local"] = 12_000.0
    else:
        delta = round(rng.uniform(250.0, 4_500.0), 2)
        ic["entities"][0]["balance_sheet"]["interco_receivable"] = round(12_000.0 + delta, 2)
        ic["entities"][0]["balance_sheet"]["cash"] = round(
            float(ic["entities"][0]["balance_sheet"]["cash"]) + 350.0 - delta, 2
        )
        for pair in ic["intercompany_pairs"]:
            if pair["pair_id"] == "IC-03":
                pair["seller_amount_local"] = round(12_000.0 + delta, 2)
    return ic


def _mutate_board_pack_child_by_one_cent(payload: dict[str, Any], engine_id: str) -> None:
    """Mutate a single monetary input field in `engine_id` by exactly +$0.01 (keeping BS balanced)."""
    ei = payload["engine_inputs"]
    if engine_id == "financial_statements":
        ei["financial_statements"]["income_activity"]["gross_revenue_usd"] = round(
            float(ei["financial_statements"]["income_activity"]["gross_revenue_usd"]) + 0.01, 2
        )
    elif engine_id == "subscription_metrics":
        ei["subscription_metrics"][0]["curr_mrr_usd"] = round(
            float(ei["subscription_metrics"][0]["curr_mrr_usd"]) + 0.01, 2
        )
    elif engine_id == "cash_runway":
        ei["cash_runway"]["opening_cash_usd"] = round(
            float(ei["cash_runway"]["opening_cash_usd"]) + 0.01, 2
        )
    elif engine_id == "cap_table":
        ei["cap_table"]["round_terms"]["pre_money_valuation_usd"] = round(
            float(ei["cap_table"]["round_terms"]["pre_money_valuation_usd"]) + 0.01, 2
        )
    elif engine_id == "debt_covenants":
        ei["debt_covenants"]["financial_metrics"]["ebitda_usd"] = round(
            float(ei["debt_covenants"]["financial_metrics"]["ebitda_usd"]) + 0.01, 2
        )
    elif engine_id == "treasury_sweep":
        ei["treasury_sweep"]["accounts"][0]["balance_usd"] = round(
            float(ei["treasury_sweep"]["accounts"][0]["balance_usd"]) + 0.01, 2
        )
    elif engine_id == "rev_rec":
        ei["rev_rec"]["contracts"][0]["contract_value_usd"] = round(
            float(ei["rev_rec"]["contracts"][0]["contract_value_usd"]) + 0.01, 2
        )
    elif engine_id == "intercompany_consolidation":
        ei["intercompany_consolidation"]["entities"][0]["income_statement"]["revenue"] = round(
            float(ei["intercompany_consolidation"]["entities"][0]["income_statement"]["revenue"])
            + 0.01,
            2,
        )
    else:
        raise ValueError(f"Unexpected engine_id: {engine_id}")


def test_board_pack_merkle_orchestrator_invariants_140_trials() -> None:
    """Prove 8-pillar Merkle-of-Merkles, 100-pt rubric, Strict-CSP HTML & tamper proofs across 140 trials."""
    rng = random.Random(20260925)
    base_demo = demo_board_pack_payload()
    base_ei = base_demo["engine_inputs"]

    seen_statuses: set[str] = set()
    seen_grades: set[str] = set()
    seen_override_true: set[str] = set()
    seen_override_false: set[str] = set()

    html_true_trials = 0
    html_false_trials = 0
    partial_override_trials = 0
    repeat_determinism_checked = 0

    for trial in range(140):
        company_name = f"{rng.choice(_BP_COMPANY_PREFIXES)} Holdings #{trial}"
        quarter = rng.choice(_BP_QUARTERS)
        include_html = trial % 3 == 0  # 47 trials True (>= 40), 93 trials False

        regime = trial % 5
        is_partial_subset = trial in (4, 14, 24, 34, 44, 54, 64, 74, 84, 94, 104, 114, 124, 134)

        engine_inputs: dict[str, Any] = {}
        if is_partial_subset:
            partial_override_trials += 1
            subset_k = rng.randint(2, 5)
            chosen_engines = rng.sample(PILLAR_ENGINE_IDS, k=subset_k)
            for eid in chosen_engines:
                engine_inputs[eid] = _build_board_pack_override_for_engine(
                    rng,
                    base_ei,
                    eid,
                    posture=rng.choice(["clean", "mixed", "stressed"]),
                    trial=trial,
                )
        elif regime == 0:
            # Clean Grade A / BOARD_READY regime (all 8 clean, occasionally 1 mild watch)
            mild_watch_eid = None if (trial // 5) % 2 == 0 else rng.choice(
                ("intercompany_consolidation", "rev_rec")
            )
            for eid in PILLAR_ENGINE_IDS:
                posture = "mixed" if eid == mild_watch_eid else "clean"
                engine_inputs[eid] = _build_board_pack_override_for_engine(
                    rng, base_ei, eid, posture=posture, trial=trial
                )
        elif regime == 1:
            # Grade B / ACTION_ITEMS_REQUIRED regime (6 clean, 2 mixed)
            mixed_set = set(
                rng.sample(
                    (
                        "cash_runway",
                        "cap_table",
                        "debt_covenants",
                        "treasury_sweep",
                        "intercompany_consolidation",
                    ),
                    k=2,
                )
            )
            for eid in PILLAR_ENGINE_IDS:
                posture = "mixed" if eid in mixed_set else "clean"
                engine_inputs[eid] = _build_board_pack_override_for_engine(
                    rng, base_ei, eid, posture=posture, trial=trial
                )
        elif regime == 2:
            # Grade C / mixed governance regime
            stressed_set = set(
                rng.sample(("cash_runway", "debt_covenants", "treasury_sweep", "cap_table"), k=2)
            )
            for eid in PILLAR_ENGINE_IDS:
                if eid in stressed_set:
                    posture = "stressed"
                elif eid in ("financial_statements", "subscription_metrics"):
                    posture = "clean"
                else:
                    posture = "mixed"
                engine_inputs[eid] = _build_board_pack_override_for_engine(
                    rng, base_ei, eid, posture=posture, trial=trial
                )
        elif regime == 3:
            # Grade D / elevated risk regime (4–5 stressed pillars)
            stressed_set = {"cash_runway", "cap_table", "debt_covenants", "treasury_sweep"}
            if rng.random() < 0.5:
                stressed_set.add("subscription_metrics")
            for eid in PILLAR_ENGINE_IDS:
                posture = "stressed" if eid in stressed_set else rng.choice(["clean", "mixed"])
                engine_inputs[eid] = _build_board_pack_override_for_engine(
                    rng, base_ei, eid, posture=posture, trial=trial
                )
        else:
            # Grade F / CRITICAL_GOVERNANCE_ALERT regime (6–8 stressed pillars)
            for eid in PILLAR_ENGINE_IDS:
                posture = "stressed" if eid != "rev_rec" else "mixed"
                engine_inputs[eid] = _build_board_pack_override_for_engine(
                    rng, base_ei, eid, posture=posture, trial=trial
                )

        board_payload: dict[str, Any] = {
            "company_name": company_name,
            "quarter": quarter,
            "engine_inputs": engine_inputs,
        }
        payload_snap = copy.deepcopy(board_payload)
        res = generate_board_pack(board_payload, include_html=include_html)

        # 1) Zero input mutation & finite numeric hygiene
        assert board_payload == payload_snap
        _assert_all_finite_numbers(res)

        assert res["schema_version"] == BOARD_PACK_SCHEMA_VERSION
        assert res["status"] in BOARD_PACK_STATUSES
        assert res["company_name"] == company_name
        assert res["quarter"] == quarter
        assert res["deterministic"] is True
        assert res["offline"] is True
        assert res["free"] is True
        seen_statuses.add(str(res["status"]))

        # 2) All 8 orchestrated pillars present & 100% verified
        assert res["pillar_count"] == 8
        pillars = res["pillars"]
        assert len(pillars) == 8
        assert tuple(p["pillar_id"] for p in pillars) == PILLAR_ENGINE_IDS
        assert res["all_subengines_verified"] is True

        for pillar in pillars:
            pid = str(pillar["pillar_id"])
            assert pillar["verified"] is True
            assert all(bool(v) for v in pillar["verification_checks"].values())
            assert int(pillar["max_points"]) == PILLAR_WEIGHTS[pid]
            assert 0 <= int(pillar["earned_points"]) <= int(pillar["max_points"])
            assert len(str(pillar["merkle_root"])) == 64
            assert set(str(pillar["merkle_root"])) <= _HEX_CHARS
            assert len(str(pillar["merkle_leaf_hash"])) == 64
            assert set(str(pillar["merkle_leaf_hash"])) <= _HEX_CHARS
            if pillar["used_custom_override"]:
                seen_override_true.add(pid)
            else:
                seen_override_false.add(pid)

        # 3) RFC-6962 Merkle-of-Merkles chain self-check + independent verifier
        master_root = str(res["board_pack_merkle_root"])
        assert len(master_root) == 64
        assert set(master_root) <= _HEX_CHARS
        assert res["merkle_chain_verified"] is True
        merkle_chain = res["merkle_chain"]
        assert merkle_chain["verified"] is True
        assert int(merkle_chain["leaf_count"]) == 8
        assert int(merkle_chain["tree_depth"]) == 3
        assert int(merkle_chain["native_root_count"]) == 5
        assert int(merkle_chain["derived_root_count"]) == 3

        ver = verify_board_pack_merkle_chain(res)
        assert ver["verified"] is True
        assert ver["failed_checks"] == []
        assert int(ver["leaf_count"]) == 8
        assert ver["board_pack_merkle_root"] == ver["recomputed_root"] == master_root

        # 4) 100-Point Governance Score, Rubric & Exact Grade Mapping
        assert res["governance_score_valid"] is True
        score = int(res["governance_score"])
        grade = str(res["governance_grade"])
        assert 0 <= score <= 100
        assert grade in GOVERNANCE_GRADES
        assert grade == _expected_board_grade(score)
        seen_grades.add(grade)

        rubric = res["governance_rubric"]
        assert len(rubric) == 8
        assert sum(int(r["max_points"]) for r in rubric) == 100
        assert sum(int(r["earned_points"]) for r in rubric) == score
        assert sum(int(p["earned_points"]) for p in pillars) == score
        for r_row in rubric:
            r_max = int(r_row["max_points"])
            r_earned = int(r_row["earned_points"])
            assert 0 <= r_earned <= r_max
            assert int(r_row["deducted_points"]) == r_max - r_earned
            assert sum(int(b["max"]) for b in r_row["breakdown"]) == r_max
            assert sum(int(b["earned"]) for b in r_row["breakdown"]) == r_earned

        # Deterministic Board Resolutions ranking check
        resolutions = res["board_resolutions"]
        prev_sort_key: tuple[int, int, str] | None = None
        for idx, res_item in enumerate(resolutions, 1):
            assert int(res_item["rank"]) == idx
            assert res_item["severity"] in RESOLUTION_SEVERITIES
            assert res_item["pillar_id"] in PILLAR_ENGINE_IDS
            assert int(res_item["impact_usd_cents"]) >= 0
            cur_sort_key = (
                int(res_item["severity_rank"]),
                -int(res_item["impact_usd_cents"]),
                str(res_item["resolution_id"]),
            )
            if prev_sort_key is not None:
                assert cur_sort_key >= prev_sort_key
            prev_sort_key = cur_sort_key

        # 5) Strict-CSP Zero-CDN Printable HTML Verification
        if include_html:
            html_true_trials += 1
            assert res["strict_csp_html_verified"] is True
            html_doc = res["rendered_html"]
            assert isinstance(html_doc, str) and len(html_doc) > 500
            assert f'<meta http-equiv="Content-Security-Policy" content="{BOARD_PACK_HTML_CSP}">' in html_doc
            assert "http://" not in html_doc.lower()
            assert "https://" not in html_doc.lower()
            assert not _BP_EXTERNAL_URL_RE.search(html_doc)
            assert not _BP_JPEG_REF_RE.search(html_doc)
            assert not _BP_DISALLOWED_HTML_TAG_RE.search(html_doc)
            assert "<svg" in html_doc and "</svg>" in html_doc
            assert master_root in html_doc
        else:
            html_false_trials += 1
            assert res["strict_csp_html_verified"] is False
            assert res["rendered_html"] == ""

        # 6) Repeat-call determinism (20 trials spanning both include_html=True and False)
        if trial % 7 == 0:
            res_repeat = generate_board_pack(board_payload, include_html=include_html)
            assert board_payload == payload_snap
            assert res_repeat["board_pack_merkle_root"] == master_root
            assert res_repeat["merkle_chain"] == merkle_chain
            assert res_repeat["governance_score"] == score
            assert res_repeat["governance_grade"] == grade
            assert res_repeat["status"] == res["status"]
            assert res_repeat["pillars"] == pillars
            assert res_repeat["governance_rubric"] == rubric
            assert res_repeat["board_resolutions"] == resolutions
            assert res_repeat["rendered_markdown"] == res["rendered_markdown"]
            assert res_repeat["rendered_html"] == res["rendered_html"]
            repeat_determinism_checked += 1

    # 7) Dedicated 1-Cent Child-Engine Tamper Probes across ALL 8 Orchestrated Pillars
    tamper_base_payload = copy.deepcopy(base_demo)
    tamper_base_snap = copy.deepcopy(tamper_base_payload)
    tamper_base_res = generate_board_pack(tamper_base_payload, include_html=False)
    assert tamper_base_payload == tamper_base_snap
    assert tamper_base_res["all_subengines_verified"] is True
    assert tamper_base_res["merkle_chain_verified"] is True
    assert verify_board_pack_merkle_chain(tamper_base_res)["verified"] is True

    base_master_root = str(tamper_base_res["board_pack_merkle_root"])
    base_child_roots = {
        str(c["pillar_id"]): str(c["child_merkle_root"])
        for c in tamper_base_res["merkle_chain"]["pillar_commitments"]
    }

    tamper_probes_verified = 0
    for target_eid in PILLAR_ENGINE_IDS:
        mutated_payload = copy.deepcopy(base_demo)
        _mutate_board_pack_child_by_one_cent(mutated_payload, target_eid)
        mutated_snap = copy.deepcopy(mutated_payload)
        mutated_res = generate_board_pack(mutated_payload, include_html=False)
        assert mutated_payload == mutated_snap
        assert mutated_res["all_subengines_verified"] is True
        assert mutated_res["merkle_chain_verified"] is True
        assert verify_board_pack_merkle_chain(mutated_res)["verified"] is True

        new_master_root = str(mutated_res["board_pack_merkle_root"])
        new_child_roots = {
            str(c["pillar_id"]): str(c["child_merkle_root"])
            for c in mutated_res["merkle_chain"]["pillar_commitments"]
        }
        assert new_child_roots[target_eid] != base_child_roots[target_eid]
        assert new_master_root != base_master_root
        for other_eid in PILLAR_ENGINE_IDS:
            if other_eid != target_eid:
                assert new_child_roots[other_eid] == base_child_roots[other_eid]
        tamper_probes_verified += 1

    # 8) Post-seal cryptographic tamper detection probes on verify_board_pack_merkle_chain()
    for tamper_mode in ("child_root", "leaf_hash", "master_root"):
        forged = copy.deepcopy(tamper_base_res)
        if tamper_mode == "child_root":
            forged["merkle_chain"]["pillar_commitments"][0]["child_merkle_root"] = _flip_hex_nibble(
                forged["merkle_chain"]["pillar_commitments"][0]["child_merkle_root"]
            )
        elif tamper_mode == "leaf_hash":
            forged["merkle_chain"]["pillar_commitments"][3]["leaf_hash"] = _flip_hex_nibble(
                forged["merkle_chain"]["pillar_commitments"][3]["leaf_hash"]
            )
        else:
            forged["board_pack_merkle_root"] = _flip_hex_nibble(forged["board_pack_merkle_root"])
        forged_ver = verify_board_pack_merkle_chain(forged)
        assert forged_ver["verified"] is False
        assert len(forged_ver["failed_checks"]) >= 1
    assert verify_board_pack_merkle_chain(tamper_base_res)["verified"] is True

    # 9) Full-spectrum coverage assertions
    assert seen_statuses == set(BOARD_PACK_STATUSES)
    assert seen_grades == set(GOVERNANCE_GRADES)
    assert seen_override_true == set(PILLAR_ENGINE_IDS)
    assert seen_override_false == set(PILLAR_ENGINE_IDS)
    assert html_true_trials >= 40
    assert html_false_trials >= 90
    assert partial_override_trials >= 10
    assert repeat_determinism_checked >= 20
    assert tamper_probes_verified == 8


# ===========================================================================
# 25. ASC 842 / IFRS 16 Lease Accounting & Maturity Tie-Out (160 trials)
# ===========================================================================

_LEASE_MATURITY_KEYS: tuple[str, ...] = (
    "year_1",
    "year_2",
    "year_3",
    "year_4",
    "year_5",
    "thereafter",
)

_LEASE_MATURITY_CODES: tuple[str, ...] = (
    "YEAR_1",
    "YEAR_2",
    "YEAR_3",
    "YEAR_4",
    "YEAR_5",
    "THEREAFTER",
)

_LEASE_TERM_BUCKETS: tuple[tuple[int, int], ...] = (
    (6, 12),
    (13, 24),
    (25, 36),
    (37, 48),
    (49, 60),
    (61, 84),
)

_LEASE_ASSET_NAMES: tuple[str, ...] = (
    "Fulfillment Warehouse — Dallas TX",
    "Flagship Retail Studio — Austin TX",
    "Automated Conveyor & Sortation Line",
    "East Coast 3PL Distribution Hub",
    "Cold-Chain Storage Facility",
    "Robotic Pick-and-Pack Fleet",
    "HQ Design & Photography Loft",
    "Regional Freight Cross-Dock",
)

_LEASE_LESSORS: tuple[str, ...] = (
    "Prologis Industrial REIT",
    "Apex Industrial Equipment Finance",
    "Harborview Commercial Properties",
    "Meridian Logistics Realty",
    "Summit Capital Leasing LLC",
)


def _lease_round_cents(amount_usd: float) -> int:
    return int((Decimal(str(amount_usd)) * _HUNDRED).quantize(_ONE, rounding=ROUND_HALF_UP))


def test_lease_accounting_asc842_invariants_160_trials() -> None:
    """Prove 6-way 0c ASC 842 conservation, maturity tie-out, ST/LT split, journal & Merkle invariance across 160 trials."""
    rng = random.Random(20260926)

    seen_statuses: set[str] = set()
    seen_classifications: set[str] = set()
    seen_alerts: set[str] = set()
    seen_gl_codes: set[str] = set()
    seen_maturity_buckets: set[str] = set()

    zero_ibr_trials = 0
    accretion_trials = 0
    operating_only_trials = 0
    finance_only_trials = 0
    mixed_portfolio_trials = 0
    net_idc_positive_trials = 0
    net_incentive_positive_trials = 0
    hamilton_spread_one_cent_trials = 0
    permutation_invariance_verified = 0
    final_month_report_trials = 0
    repeat_determinism_verified = 0

    for trial in range(160):
        regime = trial % 10
        leases_input: list[dict[str, Any]] = []

        if regime == 0:
            # Clean ASC842_COMPLIANT operating portfolio (balanced rents, <5% escalation, <60m term)
            lease_count = rng.choice([2, 3])
            base_anchor = rng.uniform(3_500.0, 9_500.0)
            for idx in range(lease_count):
                term_m = rng.randint(18, 48)
                base_rent = round(base_anchor * rng.uniform(0.85, 1.15), 2)
                esc_pct = 0.0 if idx % 2 == 0 else round(rng.uniform(0.5, 2.75), 2)
                n_free = 1 if (idx == 0 and trial % 20 == 0) else 0
                free_spec: Any = [1] if n_free == 1 else []
                ibr_pct = round(rng.uniform(2.5, 7.0), 2)
                pv_lb = base_rent * (term_m - n_free) / ((1.0 + ibr_pct / 1200.0) ** term_m)
                idc = 0.0 if rng.random() < 0.4 else round(rng.uniform(200.0, min(5_000.0, pv_lb * 0.10)), 2)
                inc = 0.0 if rng.random() < 0.4 else round(rng.uniform(200.0, min(5_000.0, pv_lb * 0.10)), 2)
                leases_input.append(
                    {
                        "lease_id": f"LSE-{trial:03d}-{idx + 1:02d}",
                        "name": f"{_LEASE_ASSET_NAMES[(trial + idx) % len(_LEASE_ASSET_NAMES)]} #{idx + 1}",
                        "lessor": _LEASE_LESSORS[(trial + idx) % len(_LEASE_LESSORS)],
                        "classification": "OPERATING",
                        "term_months": term_m,
                        "base_monthly_rent_usd": base_rent,
                        "annual_escalation_pct": esc_pct,
                        "free_rent_months": free_spec,
                        "ibr_annual_pct": ibr_pct,
                        "initial_direct_costs_usd": idc,
                        "lease_incentives_usd": inc,
                    }
                )
        else:
            if regime == 1:
                # Finance-only portfolio
                lease_count = rng.randint(1, 3)
                cls_plan = ["FINANCE"] * lease_count
            elif regime == 2:
                # Exact 0.0% IBR zero-discount edge case across all leases
                lease_count = rng.randint(1, 4)
                if lease_count >= 2:
                    cls_plan = ["OPERATING", "FINANCE"] + [
                        rng.choice(LEASE_CLASSIFICATIONS) for _ in range(lease_count - 2)
                    ]
                    rng.shuffle(cls_plan)
                else:
                    cls_plan = [rng.choice(LEASE_CLASSIFICATIONS)]
            elif regime == 3:
                # Long-term Thereafter (61-84m) + high escalation + multi-month free rent accretion
                lease_count = rng.randint(2, 4)
                cls_plan = ["OPERATING", "FINANCE"] + [
                    rng.choice(LEASE_CLASSIFICATIONS) for _ in range(lease_count - 2)
                ]
                rng.shuffle(cls_plan)
            else:
                lease_count = 1 if (trial % 17 == 4) else rng.randint(2, 4)
                if lease_count >= 2 and trial % 4 != 0:
                    cls_plan = ["OPERATING", "FINANCE"] + [
                        rng.choice(LEASE_CLASSIFICATIONS) for _ in range(lease_count - 2)
                    ]
                    rng.shuffle(cls_plan)
                else:
                    cls_plan = [rng.choice(LEASE_CLASSIFICATIONS) for _ in range(lease_count)]

            for idx in range(lease_count):
                cls = cls_plan[idx]
                if regime == 3 and idx == 0:
                    term_m = rng.randint(61, 84)
                    base_rent = round(rng.uniform(15_000.0, 50_000.0), 2)
                    esc_pct = round(rng.uniform(5.0, 8.0), 2)
                    n_free = rng.choice([2, 3])
                    ibr_pct = round(rng.uniform(5.5, 12.0), 2)
                else:
                    lo_m, hi_m = _LEASE_TERM_BUCKETS[(trial + idx) % len(_LEASE_TERM_BUCKETS)]
                    term_m = rng.randint(lo_m, hi_m)
                    base_rent = round(rng.uniform(500.0, 50_000.0), 2)
                    esc_pct = 0.0 if rng.random() < 0.25 else round(rng.uniform(0.25, 8.0), 2)
                    n_free = rng.randint(0, 3)
                    if regime == 2:
                        ibr_pct = 0.0
                    else:
                        ibr_pct = 0.0 if rng.random() < 0.10 else round(rng.uniform(0.25, 12.0), 2)

                # Build free_rent_months using leading lists, mid-term lists, and integer counts
                if n_free == 0:
                    free_spec = 0 if rng.random() < 0.30 else []
                elif rng.random() < 0.35:
                    free_spec = n_free  # int leading-count convention
                elif rng.random() < 0.70:
                    free_spec = list(range(1, n_free + 1))
                else:
                    candidate_pool = list(range(1, min(term_m, 12)))
                    free_spec = sorted(rng.sample(candidate_pool, k=min(n_free, len(candidate_pool))))

                # Conservative lower bound on PV liability so initial_rou_asset_cents > 0 strictly
                pv_lb = base_rent * (term_m - n_free) / ((1.0 + ibr_pct / 1200.0) ** term_m)
                max_idc = min(30_000.0, max(150.0, pv_lb * 0.18))
                max_inc = round(max(0.0, pv_lb * 0.25), 2)

                idc = 0.0 if rng.random() < 0.28 else round(rng.uniform(100.0, max_idc), 2)

                inc_mode = rng.random()
                if inc_mode < 0.28 or max_inc < 50.0:
                    inc = 0.0
                elif inc_mode < 0.65 and max_inc > idc + 50.0:
                    # Force incentives > IDC to exercise net cash-in initial recognition journal
                    inc = round(rng.uniform(idc + 25.0, max_inc), 2)
                else:
                    inc = round(rng.uniform(50.0, max_inc), 2)

                leases_input.append(
                    {
                        "lease_id": f"LSE-{trial:03d}-{idx + 1:02d}",
                        "name": f"{_LEASE_ASSET_NAMES[(trial + idx) % len(_LEASE_ASSET_NAMES)]} #{idx + 1}",
                        "lessor": _LEASE_LESSORS[(trial + idx) % len(_LEASE_LESSORS)],
                        "classification": cls,
                        "term_months": term_m,
                        "base_monthly_rent_usd": base_rent,
                        "annual_escalation_pct": esc_pct,
                        "free_rent_months": free_spec,
                        "ibr_annual_pct": ibr_pct,
                        "initial_direct_costs_usd": idc,
                        "lease_incentives_usd": inc,
                    }
                )

        min_term = min(int(x["term_months"]) for x in leases_input)
        free_months_within_min: list[int] = []
        for l_spec in leases_input:
            raw_f = l_spec["free_rent_months"]
            f_list = list(range(1, raw_f + 1)) if isinstance(raw_f, int) else list(raw_f)
            free_months_within_min.extend(m for m in f_list if 1 <= m <= min_term)

        if trial % 8 == 0:
            report_month_index = 1
        elif trial % 8 == 1:
            report_month_index = min_term
            final_month_report_trials += 1
        elif trial % 8 == 2 and free_months_within_min:
            report_month_index = rng.choice(free_months_within_min)
        else:
            report_month_index = rng.randint(1, min_term)

        payload: dict[str, Any] = {
            "shop_name": f"Omni-Lease Co #{trial}",
            "as_of_period": f"2026-{(trial % 12) + 1:02d}",
            "leases": leases_input,
        }
        payload_snap = copy.deepcopy(payload)
        res = audit_leases(payload, report_month_index=report_month_index)

        # 1) Zero input mutation & finite numeric hygiene
        assert payload == payload_snap
        _assert_all_finite_numbers(res)

        assert res["schema_version"] == LEASE_ACCOUNTING_SCHEMA_VERSION
        assert res["status"] in LEASE_STATUSES
        assert res["report_month_index"] == report_month_index
        assert res["deterministic"] is True
        assert res["offline"] is True
        assert res["free"] is True
        seen_statuses.add(str(res["status"]))

        # 2) All 6 top-level exact-cent verification flags
        assert res["liability_conservation_verified"] is True
        assert res["rou_conservation_verified"] is True
        assert res["straight_line_verified"] is True
        assert res["maturity_tieout_verified"] is True
        assert res["liability_split_verified"] is True
        assert res["journal_balanced"] is True

        ps = res["portfolio_summary"]
        leases_out = res["leases"]
        maturity_sched = res["maturity_schedule"]
        journal_entries = res["journal_entries"]
        alerts_out = res["alerts"]

        assert len(leases_out) == len(leases_input)
        assert int(ps["lease_count"]) == len(leases_input)

        op_count = int(ps["operating_lease_count"])
        fin_count = int(ps["finance_lease_count"])
        assert op_count + fin_count == len(leases_input)
        if op_count > 0 and fin_count == 0:
            operating_only_trials += 1
        elif fin_count > 0 and op_count == 0:
            finance_only_trials += 1
        elif op_count > 0 and fin_count > 0:
            mixed_portfolio_trials += 1

        if any(float(x["ibr_annual_pct"]) == 0.0 for x in leases_input):
            zero_ibr_trials += 1

        trial_had_accretion = False
        trial_had_net_idc_pos = False
        trial_had_net_inc_pos = False

        # 3) Independent per-lease algebraic proofs (0c drift)
        for lease_in, lease_out in zip(leases_input, leases_out, strict=True):
            cls = str(lease_out["classification"])
            assert cls in LEASE_CLASSIFICATIONS
            seen_classifications.add(cls)

            term_m = int(lease_out["term_months"])
            assert term_m == int(lease_in["term_months"])
            sched = lease_out["amortization_schedule"]
            assert len(sched) == term_m

            init_liab_c = int(lease_out["initial_lease_liability_cents"])
            init_rou_c = int(lease_out["initial_rou_asset_cents"])
            idc_c = int(lease_out["initial_direct_costs_cents"])
            inc_c = int(lease_out["lease_incentives_cents"])
            assert idc_c == _lease_round_cents(float(lease_in["initial_direct_costs_usd"]))
            assert inc_c == _lease_round_cents(float(lease_in["lease_incentives_usd"]))
            assert init_liab_c > 0
            assert init_rou_c > 0
            assert init_rou_c == init_liab_c + idc_c - inc_c

            if idc_c > inc_c:
                trial_had_net_idc_pos = True
            elif inc_c > idc_c:
                trial_had_net_inc_pos = True

            # Per-lease verification flags
            assert lease_out["liability_conservation_verified"] is True
            assert lease_out["rou_conservation_verified"] is True
            assert lease_out["straight_line_verified"] is True
            assert lease_out["maturity_tieout_verified"] is True
            assert lease_out["liability_split_verified"] is True

            # Row-by-row liability & ROU continuity
            prev_end_liab = init_liab_c
            prev_end_rou = init_rou_c
            sum_cash_c = 0
            sum_int_c = 0
            sum_princ_c = 0
            sum_rou_amort_c = 0
            sum_exp_c = 0

            for m_idx, row in enumerate(sched, start=1):
                assert int(row["month"]) == m_idx
                open_l = int(row["opening_liability_cents"])
                cash_c = int(row["cash_payment_cents"])
                int_c = int(row["interest_cents"])
                princ_c = int(row["principal_reduction_cents"])
                end_l = int(row["ending_liability_cents"])
                open_r = int(row["opening_rou_cents"])
                amort_r = int(row["rou_amortization_cents"])
                end_r = int(row["ending_rou_cents"])
                exp_c = int(row["total_expense_cents"])

                assert open_l == prev_end_liab
                assert open_r == prev_end_rou
                assert cash_c == int_c + princ_c
                assert open_l - princ_c == end_l
                assert open_r - amort_r == end_r
                assert exp_c == int_c + amort_r

                sum_cash_c += cash_c
                sum_int_c += int_c
                sum_princ_c += princ_c
                sum_rou_amort_c += amort_r
                sum_exp_c += exp_c
                prev_end_liab = end_l
                prev_end_rou = end_r

            # Liability & ROU lifetime conservation (exact 0c drift & terminal zero)
            assert sum_princ_c == init_liab_c == int(lease_out["total_principal_reduction_cents"])
            assert int(sched[-1]["ending_liability_cents"]) == 0
            assert sum_int_c == int(lease_out["total_imputed_interest_cents"])
            assert sum_cash_c == int(lease_out["total_undiscounted_payments_cents"])
            assert sum_rou_amort_c == init_rou_c == int(lease_out["total_rou_amortization_cents"])
            assert int(sched[-1]["ending_rou_cents"]) == 0

            # Exact 0.0% IBR edge case identity
            if float(lease_in["ibr_annual_pct"]) == 0.0:
                assert init_liab_c == sum_cash_c
                assert sum_int_c == 0
                assert all(int(r["interest_cents"]) == 0 for r in sched)
                assert all(int(r["principal_reduction_cents"]) == int(r["cash_payment_cents"]) for r in sched)

            # Free-rent accretion check when IBR > 0 and free months precede final payoff
            free_months_norm = list(lease_out["free_rent_months"])
            if float(lease_in["ibr_annual_pct"]) > 0.0 and any(m < term_m for m in free_months_norm):
                assert len(lease_out["free_rent_accretion_months"]) >= 1
                assert int(lease_out["total_accretion_cents"]) > 0
                trial_had_accretion = True

            # Straight-line verification (exact lifetime cost + <= 1c Hamilton spread)
            expected_lifetime_cost_c = sum_cash_c + idc_c - inc_c
            assert sum_exp_c == expected_lifetime_cost_c == int(lease_out["total_lease_cost_cents"])
            if cls == "OPERATING":
                exp_vals = [int(r["total_expense_cents"]) for r in sched]
                spread = max(exp_vals) - min(exp_vals)
                assert spread <= 1
                if expected_lifetime_cost_c % term_m != 0:
                    assert spread == 1
                    hamilton_spread_one_cent_trials += 1
            else:
                amort_vals = [int(r["rou_amortization_cents"]) for r in sched]
                assert max(amort_vals) - min(amort_vals) <= 1

            # Per-lease maturity bucket tie-out
            mb = lease_out["maturity_buckets"]
            mb_sum_c = sum(int(mb[f"{k}_cents"]) for k in _LEASE_MATURITY_KEYS)
            for k in _LEASE_MATURITY_KEYS:
                if int(mb[f"{k}_cents"]) > 0:
                    seen_maturity_buckets.add(k)
            assert mb_sum_c == sum_cash_c == int(mb["total_undiscounted_cents"])
            assert mb_sum_c - int(mb["imputed_interest_cents"]) == init_liab_c
            assert int(mb["present_value_liability_cents"]) == init_liab_c

            # Per-lease ST/LT liability split (commencement + active report month)
            st_c = int(lease_out["short_term_liability_cents"])
            lt_c = int(lease_out["long_term_liability_cents"])
            assert st_c >= 0 and lt_c >= 0
            assert st_c + lt_c == init_liab_c
            if term_m <= 12:
                assert lt_c == 0
                assert st_c == init_liab_c

            rm_snap = lease_out["report_month_snapshot"]
            assert rm_snap["active"] is True
            assert int(rm_snap["month"]) == report_month_index
            rm_st_c = int(lease_out["report_month_short_term_liability_cents"])
            rm_lt_c = int(lease_out["report_month_long_term_liability_cents"])
            assert rm_st_c >= 0 and rm_lt_c >= 0
            assert rm_st_c + rm_lt_c == int(rm_snap["ending_liability_cents"])

        if trial_had_accretion:
            accretion_trials += 1
        if trial_had_net_idc_pos:
            net_idc_positive_trials += 1
        if trial_had_net_inc_pos:
            net_incentive_positive_trials += 1

        # 4) Consolidated Portfolio Maturity Tie-Out & ST/LT Split (0c drift)
        tot_init_liab_c = int(ps["total_initial_lease_liability_cents"])
        tot_init_rou_c = int(ps["total_initial_rou_asset_cents"])
        assert tot_init_liab_c == sum(int(x["initial_lease_liability_cents"]) for x in leases_out)
        assert tot_init_rou_c == sum(int(x["initial_rou_asset_cents"]) for x in leases_out)
        assert int(ps["short_term_liability_cents"]) + int(ps["long_term_liability_cents"]) == tot_init_liab_c
        assert (
            int(ps["report_month_short_term_liability_cents"])
            + int(ps["report_month_long_term_liability_cents"])
            == int(ps["report_month_ending_liability_cents"])
        )

        bucket_rows = [r for r in maturity_sched if r["row_type"] == "MATURITY_BUCKET"]
        assert tuple(r["bucket_code"] for r in bucket_rows) == _LEASE_MATURITY_CODES
        row_by_code = {str(r["bucket_code"]): r for r in maturity_sched}
        sum_tot_buckets = sum(int(r["total_cents"]) for r in bucket_rows)
        sum_op_buckets = sum(int(r["operating_cents"]) for r in bucket_rows)
        sum_fin_buckets = sum(int(r["finance_cents"]) for r in bucket_rows)

        assert sum_tot_buckets == int(row_by_code["TOTAL_UNDISCOUNTED"]["total_cents"])
        assert sum_op_buckets == int(row_by_code["TOTAL_UNDISCOUNTED"]["operating_cents"])
        assert sum_fin_buckets == int(row_by_code["TOTAL_UNDISCOUNTED"]["finance_cents"])

        # LESS_IMPUTED_INTEREST is stored negative in reconciliation row
        tot_imp_row = -int(row_by_code["LESS_IMPUTED_INTEREST"]["total_cents"])
        op_imp_row = -int(row_by_code["LESS_IMPUTED_INTEREST"]["operating_cents"])
        fin_imp_row = -int(row_by_code["LESS_IMPUTED_INTEREST"]["finance_cents"])
        assert tot_imp_row == int(ps["total_imputed_interest_cents"])
        assert sum_tot_buckets - tot_imp_row == tot_init_liab_c == int(
            row_by_code["TOTAL_LEASE_LIABILITIES"]["total_cents"]
        )
        assert sum_op_buckets - op_imp_row == int(ps["operating_initial_lease_liability_cents"]) == int(
            row_by_code["TOTAL_LEASE_LIABILITIES"]["operating_cents"]
        )
        assert sum_fin_buckets - fin_imp_row == int(ps["finance_initial_lease_liability_cents"]) == int(
            row_by_code["TOTAL_LEASE_LIABILITIES"]["finance_cents"]
        )

        # 5) Balanced CPA Journal Entry proof (global AND per entry_type 0c balance)
        sum_dr = sum(int(e["debit_cents"]) for e in journal_entries)
        sum_cr = sum(int(e["credit_cents"]) for e in journal_entries)
        assert sum_dr == sum_cr == int(res["total_debits_cents"]) == int(res["total_credits_cents"])
        assert sum_dr > 0

        by_entry_type: dict[str, list[int]] = {}
        for je in journal_entries:
            code = str(je["account_code"])
            assert code in LEASE_CHART_OF_ACCOUNTS
            seen_gl_codes.add(code)
            dr_c = int(je["debit_cents"])
            cr_c = int(je["credit_cents"])
            assert dr_c >= 0 and cr_c >= 0
            assert (dr_c == 0) ^ (cr_c == 0)
            et = str(je["entry_type"])
            pair = by_entry_type.setdefault(et, [0, 0])
            pair[0] += dr_c
            pair[1] += cr_c
        for _et, (et_dr, et_cr) in by_entry_type.items():
            assert et_dr == et_cr

        for alert in alerts_out:
            assert alert["code"] in LEASE_ALERT_CODES
            assert alert["severity"] in LEASE_ALERT_SEVERITIES
            seen_alerts.add(str(alert["code"]))

        # 6) Valid 64-hex RFC-6962 Merkle root, repeat-call determinism & lease-order permutation invariance
        merkle_root = res["lease842_merkle_root"]
        assert isinstance(merkle_root, str)
        assert len(merkle_root) == 64
        assert set(merkle_root) <= _HEX_CHARS

        res_repeat = audit_leases(payload, report_month_index=report_month_index)
        assert payload == payload_snap
        assert res_repeat["lease842_merkle_root"] == merkle_root
        assert res_repeat["status"] == res["status"]
        assert res_repeat["portfolio_summary"] == ps
        assert res_repeat["leases"] == leases_out
        assert res_repeat["maturity_schedule"] == maturity_sched
        assert res_repeat["journal_entries"] == journal_entries
        assert res_repeat["alerts"] == alerts_out
        assert res_repeat["rendered_markdown"] == res["rendered_markdown"]
        repeat_determinism_verified += 1

        if len(leases_input) >= 2:
            perm_payload = copy.deepcopy(payload)
            perm_leases = list(perm_payload["leases"])
            rng.shuffle(perm_leases)
            if perm_leases == perm_payload["leases"]:
                perm_leases.reverse()
            perm_payload["leases"] = perm_leases
            perm_snap = copy.deepcopy(perm_payload)

            res_perm = audit_leases(perm_payload, report_month_index=report_month_index)
            assert perm_payload == perm_snap
            assert res_perm["lease842_merkle_root"] == merkle_root
            assert res_perm["status"] == res["status"]
            assert res_perm["portfolio_summary"] == ps
            assert res_perm["maturity_schedule"] == maturity_sched
            assert res_perm["journal_entries"] == journal_entries
            assert res_perm["alerts"] == alerts_out
            permutation_invariance_verified += 1

    # 7) Full-spectrum coverage assertions across all 160 trials
    assert seen_statuses == set(LEASE_STATUSES)
    assert seen_classifications == set(LEASE_CLASSIFICATIONS)
    assert seen_alerts == set(LEASE_ALERT_CODES)
    assert seen_gl_codes == set(LEASE_CHART_OF_ACCOUNTS.keys())
    assert seen_maturity_buckets == set(_LEASE_MATURITY_KEYS)
    assert zero_ibr_trials >= 20
    assert accretion_trials >= 40
    assert operating_only_trials >= 15
    assert finance_only_trials >= 15
    assert mixed_portfolio_trials >= 80
    assert net_idc_positive_trials >= 30
    assert net_incentive_positive_trials >= 30
    assert hamilton_spread_one_cent_trials >= 30
    assert final_month_report_trials >= 15
    assert repeat_determinism_verified == 160
    assert permutation_invariance_verified >= 110


# ===========================================================================
# 26. M&A & Fundraising Valuation Engine — CAPM WACC, Dual-TV DCF & 5x5 Matrix (160 trials)
# ===========================================================================

_VAL_COMPANY_NAMES: tuple[str, ...] = (
    "Northstar Commerce Inc.",
    "Redwood Cloud Holdings",
    "Harbor & Pine Brands",
    "Meridian SaaS Corp.",
    "Apex Foundry Group",
    "Summit Omnichannel LLC",
    "Vanguard Digital Inc.",
    "Cedar Craft Consumer Co.",
)

_VAL_DATES: tuple[str, ...] = (
    "2026-03-31",
    "2026-06-30",
    "2026-09-30",
    "2026-12-31",
    "2027-03-31",
)

_FOUR_DP_VAL = Decimal("0.0001")
_FIVE_DP_VAL = Decimal("0.00001")


def _val_dec_5dp(val: Decimal) -> float:
    q = val.quantize(_FIVE_DP_VAL, rounding=ROUND_HALF_UP)
    return 0.0 if q == 0 else float(q)


def _val_dec_4dp(val: Decimal) -> float:
    q = val.quantize(_FOUR_DP_VAL, rounding=ROUND_HALF_UP)
    return 0.0 if q == 0 else float(q)


def _val_expected_pps(equity_cents: int, fd_shares: int) -> float:
    if equity_cents <= 0:
        return 0.0
    pps_dec = (Decimal(equity_cents) / _HUNDRED) / Decimal(fd_shares)
    return _val_dec_4dp(pps_dec)


def test_valuation_engine_dcf_invariants_160_trials() -> None:
    """Prove 4-way 0c DCF/UFCF/EV-bridge invariants, 5x5 monotonicity & comparative statics across 160 trials."""
    rng = random.Random(20260927)

    seen_statuses: set[str] = set()
    seen_alerts: set[str] = set()

    all_equity_trials = 0
    zero_growth_trials = 0
    net_cash_trials = 0
    net_debt_healthy_trials = 0
    negative_equity_trials = 0
    zero_net_debt_trials = 0
    unclamped_center_verified = 0
    growth_clamped_trials = 0
    explicit_dollar_proj_trials = 0
    comparative_statics_verified = 0
    repeat_determinism_verified = 0
    merkle_sensitivity_verified = 0

    for trial in range(160):
        regime = trial % 5

        # 1) CAPM WACC inputs spanning Rf 1-6%, Beta 0.6-2.2, ERP 4-7%, Size 0-4%, Kd 3-12%, We+Wd == 100%
        omit_kd = False
        if regime == 0:
            # VALUATION_READY target: higher WACC, modest growth, modest exit multiple, net cash
            rf = round(rng.uniform(4.5, 6.0), 2)
            beta = round(rng.uniform(1.55, 2.2), 2)
            erp = round(rng.uniform(5.6, 7.0), 2)
            size_prem = round(rng.uniform(2.2, 4.0), 2)
            kd_pre = round(rng.uniform(7.0, 12.0), 2)
            tax_rate = round(rng.uniform(18.0, 30.0), 2)
            wd_tenths = 0 if rng.random() < 0.35 else rng.randint(50, 200)
        elif regime == 1:
            # TERMINAL_VALUE_HEAVY + RULE_OF_40_OUTPERFORMER + WACC_SENSITIVITY_HIGH target
            rf = round(rng.uniform(1.0, 3.5), 2)
            beta = round(rng.uniform(0.6, 1.25), 2)
            erp = round(rng.uniform(4.0, 5.5), 2)
            size_prem = 0.0 if rng.random() < 0.30 else round(rng.uniform(0.25, 1.75), 2)
            kd_pre = round(rng.uniform(3.0, 7.5), 2)
            tax_rate = round(rng.uniform(15.0, 28.0), 2)
            wd_tenths = 0 if rng.random() < 0.25 else rng.randint(50, 350)
        elif regime == 3:
            # Dedicated 100% equity / 0% debt capital structure regime
            rf = round(rng.uniform(1.0, 6.0), 2)
            beta = round(rng.uniform(0.6, 2.2), 2)
            erp = round(rng.uniform(4.0, 7.0), 2)
            size_prem = 0.0 if rng.random() < 0.25 else round(rng.uniform(0.25, 4.0), 2)
            kd_pre = round(rng.uniform(3.0, 12.0), 2)
            tax_rate = 0.0 if trial % 15 == 3 else round(rng.uniform(10.0, 35.0), 2)
            wd_tenths = 0
            omit_kd = (trial // 5) % 2 == 0
        else:
            # Regime 2 (distress) and Regime 4 (full-range randomized sweep)
            rf = round(rng.uniform(1.0, 6.0), 2)
            beta = round(rng.uniform(0.6, 2.2), 2)
            erp = round(rng.uniform(4.0, 7.0), 2)
            size_prem = 0.0 if rng.random() < 0.20 else round(rng.uniform(0.25, 4.0), 2)
            kd_pre = round(rng.uniform(3.0, 12.0), 2)
            tax_rate = 0.0 if rng.random() < 0.12 else round(rng.uniform(10.0, 35.0), 2)
            wd_tenths = rng.randint(50, 500) if regime == 2 else rng.randint(0, 500)

        wd = wd_tenths / 10.0
        we = (1000 - wd_tenths) / 10.0
        assert Decimal(str(we)) + Decimal(str(wd)) == _HUNDRED

        rf_d = Decimal(str(rf))
        beta_d = Decimal(str(beta))
        erp_d = Decimal(str(erp))
        sp_d = Decimal(str(size_prem))
        kd_d = Decimal(0) if omit_kd else Decimal(str(kd_pre))
        tax_d = Decimal(str(tax_rate))
        we_d = Decimal(str(we))
        wd_d = Decimal(str(wd))

        ke_d = rf_d + (beta_d * erp_d) + sp_d
        kd_after_d = kd_d * (_HUNDRED - tax_d) / _HUNDRED
        capm_wacc_d = ((we_d * ke_d) + (wd_d * kd_after_d)) / _HUNDRED
        assert capm_wacc_d > Decimal("2.0")

        # 2) Terminal growth strictly in [0.0%, 4.5%] AND strictly < WACC - 1.5%
        max_g_float = min(4.5, float(capm_wacc_d) - 1.55)
        assert max_g_float >= 0.50
        if regime == 0:
            g_pct = 0.0 if (trial // 5) % 2 == 0 else round(rng.uniform(0.10, min(1.25, max_g_float)), 2)
            exit_mult = round(rng.uniform(5.0, 6.2), 2)
        elif regime == 1:
            g_lo = min(2.0, max_g_float * 0.60)
            g_pct = round(rng.uniform(g_lo, max_g_float), 2)
            exit_mult = round(rng.uniform(11.0, 18.0), 2)
        else:
            g_pct = 0.0 if rng.random() < 0.12 else round(rng.uniform(0.10, max_g_float), 2)
            exit_mult = round(rng.uniform(5.0, 18.0), 2)

        g_d = Decimal(str(g_pct))
        exit_mult_d = Decimal(str(exit_mult))
        assert Decimal(0) <= g_d <= Decimal("4.5")
        assert g_d < capm_wacc_d - Decimal("1.5")

        # 3) Randomized 5-year revenue/EBITDA/D&A/CapEx/ΔNWC forecast (strictly positive UFCF each year)
        ltm_rev = round(rng.uniform(2_000_000.0, 35_000_000.0), 2)
        if regime == 0:
            ltm_margin = round(rng.uniform(15.0, 26.0), 2)
            y1_growth = rng.uniform(-0.04, 0.09)
            step_growth_range = (-0.03, 0.05)
            ebitda_margin_range = (24.0, 38.0)
        elif regime == 1:
            ltm_margin = round(rng.uniform(18.0, 30.0), 2)
            y1_growth = rng.uniform(0.26, 0.45)
            step_growth_range = (0.14, 0.28)
            ebitda_margin_range = (20.0, 36.0)
        else:
            ltm_margin = round(rng.uniform(12.0, 32.0), 2)
            y1_growth = rng.uniform(-0.05, 0.40)
            step_growth_range = (-0.04, 0.25)
            ebitda_margin_range = (15.0, 40.0)

        ltm_ebitda = round(ltm_rev * ltm_margin / 100.0, 2)
        ltm_sde = round(ltm_ebitda + rng.uniform(50_000.0, 350_000.0), 2)

        use_explicit_dollars = regime == 4 and (trial // 5) % 2 == 0
        if use_explicit_dollars:
            explicit_dollar_proj_trials += 1

        projections_in: list[dict[str, Any]] = []
        curr_rev = ltm_rev
        for yr in range(1, 6):
            g_rate = y1_growth if yr == 1 else rng.uniform(*step_growth_range)
            curr_rev = round(max(1_000_000.0, curr_rev * (1.0 + g_rate)), 2)
            eb_m = round(rng.uniform(*ebitda_margin_range), 2)
            da_p = round(rng.uniform(1.0, 5.5), 2)
            cx_p = round(rng.uniform(0.5, 5.0), 2)
            yr_tax = tax_rate if rng.random() < 0.70 else round(rng.uniform(0.0, 35.0), 2)

            # Conservative pre-NWC operating cash flow so UFCF > 0 strictly every year
            est_ebitda = curr_rev * eb_m / 100.0
            est_da = curr_rev * da_p / 100.0
            est_ebit = max(0.0, est_ebitda - est_da)
            est_nopat = est_ebit * (1.0 - yr_tax / 100.0)
            est_capex = curr_rev * cx_p / 100.0
            est_pre_nwc = est_nopat + est_da - est_capex
            nwc_hi = min(curr_rev * 0.03, est_pre_nwc * 0.40)
            nwc_lo = -curr_rev * 0.02
            nwc_chg = round(rng.uniform(nwc_lo, max(0.0, nwc_hi)), 2)

            if use_explicit_dollars:
                projections_in.append(
                    {
                        "year": yr,
                        "revenue_usd": curr_rev,
                        "ebitda_usd": round(est_ebitda, 2),
                        "da_usd": round(est_da, 2),
                        "capex_usd": round(est_capex, 2),
                        "nwc_change_usd": nwc_chg,
                        "effective_tax_rate_pct": yr_tax,
                    }
                )
            else:
                projections_in.append(
                    {
                        "year": yr,
                        "revenue_usd": curr_rev,
                        "ebitda_margin_pct": eb_m,
                        "da_pct_of_rev": da_p,
                        "capex_pct_of_rev": cx_p,
                        "nwc_change_usd": nwc_chg,
                        "effective_tax_rate_pct": yr_tax,
                    }
                )

        # 4) Debt, Cash & FD Share Count covering net-cash, net-debt, zero-net-debt, and distress regimes
        fd_shares = rng.randint(100_000, 100_000_000)
        y5_rev = float(projections_in[-1]["revenue_usd"])

        if regime == 2:
            # Negative-equity distress regime: total_debt >> blended EV
            cash_usd = round(rng.uniform(100_000.0, 2_500_000.0), 2)
            debt_usd = round(cash_usd + y5_rev * rng.uniform(55.0, 95.0), 2)
        elif regime == 0:
            # Net-cash regime
            debt_usd = 0.0 if wd_tenths == 0 else round(rng.uniform(100_000.0, ltm_rev * 0.25), 2)
            cash_usd = round(debt_usd + rng.uniform(250_000.0, ltm_rev * 0.50), 2)
        elif regime == 4 and (trial // 5) % 4 == 0:
            # Exact zero net-debt edge case
            bal = round(rng.uniform(500_000.0, 5_000_000.0), 2)
            debt_usd = bal
            cash_usd = bal
        elif rng.random() < 0.50:
            # Net-cash regime
            debt_usd = 0.0 if wd_tenths == 0 else round(rng.uniform(100_000.0, ltm_rev * 0.40), 2)
            cash_usd = round(debt_usd + rng.uniform(150_000.0, ltm_rev * 0.60), 2)
        else:
            # Healthy net-debt regime (strictly < EV so equity remains positive)
            cash_usd = round(rng.uniform(100_000.0, ltm_rev * 0.25), 2)
            debt_usd = round(cash_usd + rng.uniform(200_000.0, ltm_ebitda * 2.5), 2)

        wacc_inputs: dict[str, Any] = {
            "risk_free_rate_pct": rf,
            "equity_risk_premium_pct": erp,
            "beta": beta,
            "size_premium_pct": size_prem,
            "tax_rate_pct": tax_rate,
            "equity_weight_pct": we,
            "debt_weight_pct": wd,
        }
        if not omit_kd:
            wacc_inputs["pre_tax_cost_of_debt_pct"] = kd_pre

        payload: dict[str, Any] = {
            "company_name": f"{_VAL_COMPANY_NAMES[trial % len(_VAL_COMPANY_NAMES)]} #{trial}",
            "valuation_date": _VAL_DATES[trial % len(_VAL_DATES)],
            "ltm_revenue_usd": ltm_rev,
            "ltm_ebitda_usd": ltm_ebitda,
            "ltm_sde_usd": ltm_sde,
            "projections": projections_in,
            "wacc_inputs": wacc_inputs,
            "terminal_value_inputs": {
                "terminal_growth_pct": g_pct,
                "exit_ebitda_multiple": exit_mult,
            },
            "ev_bridge": {
                "total_debt_usd": debt_usd,
                "cash_and_equivalents_usd": cash_usd,
                "fully_diluted_shares": fd_shares,
            },
        }
        if regime == 4:
            rev_b = round(rng.uniform(1.5, 3.0), 1)
            eb_b = round(rng.uniform(6.0, 9.5), 1)
            sde_b = round(rng.uniform(3.0, 4.5), 1)
            payload["comps_benchmarks"] = {
                "ev_revenue_multiples": {"bear": rev_b, "base": round(rev_b + 0.8, 1), "bull": round(rev_b + 1.8, 1)},
                "ev_ebitda_multiples": {"bear": eb_b, "base": round(eb_b + 2.5, 1), "bull": round(eb_b + 5.0, 1)},
                "sde_multiples": {"bear": sde_b, "base": round(sde_b + 0.8, 1), "bull": round(sde_b + 1.8, 1)},
            }

        payload_snap = copy.deepcopy(payload)
        res = run_valuation(payload)

        # 5) Zero input mutation & finite numeric hygiene
        assert payload == payload_snap
        _assert_all_finite_numbers(res)

        assert res["schema_version"] == VALUATION_SCHEMA_VERSION
        assert res["status"] in VALUATION_STATUSES
        assert res["deterministic"] is True
        assert res["offline"] is True
        assert res["free"] is True
        seen_statuses.add(str(res["status"]))

        # 6) All 4 top-level mathematical proof flags
        assert res["ufcf_conservation_verified"] is True
        assert res["dcf_conservation_verified"] is True
        assert res["ev_bridge_verified"] is True
        assert res["sensitivity_monotonicity_verified"] is True

        wb = res["wacc_breakdown"]
        projs_out = res["projections"]
        dcf = res["dcf_summary"]
        sens = res["sensitivity_matrix"]
        ff = res["football_field"]
        rec = res["recommended_ev_range_usd"]
        alerts_out = res["alerts"]

        # 7) Independent CAPM / WACC verification
        assert wb["wacc_override_applied"] is False
        assert float(wb["equity_weight_pct"]) + float(wb["debt_weight_pct"]) == 100.0
        assert wb["cost_of_equity_pct"] == _val_dec_5dp(ke_d)
        assert wb["after_tax_cost_of_debt_pct"] == _val_dec_5dp(kd_after_d)
        assert wb["computed_capm_wacc_pct"] == _val_dec_5dp(capm_wacc_d)
        assert wb["wacc_pct"] == _val_dec_5dp(capm_wacc_d)
        if wd_tenths == 0:
            all_equity_trials += 1
            assert wb["wacc_pct"] == wb["cost_of_equity_pct"]
        if g_pct == 0.0:
            zero_growth_trials += 1

        # 8) UFCF Conservation (exact 0c every year)
        assert len(projs_out) == 5
        sum_pv_ufcf_c = 0
        for idx, p_row in enumerate(projs_out, start=1):
            assert int(p_row["year"]) == idx
            assert p_row["ufcf_conservation_verified"] is True
            ebitda_c = int(p_row["ebitda_cents"])
            da_c = int(p_row["da_cents"])
            ebit_c = int(p_row["ebit_cents"])
            taxes_c = int(p_row["taxes_cents"])
            nopat_c = int(p_row["nopat_cents"])
            capex_c = int(p_row["capex_cents"])
            nwc_c = int(p_row["nwc_change_cents"])
            ufcf_c = int(p_row["ufcf_cents"])
            pv_c = int(p_row["pv_ufcf_cents"])

            assert ebitda_c > 0
            assert ebit_c == ebitda_c - da_c
            assert nopat_c == ebit_c - taxes_c
            assert nopat_c + da_c - capex_c - nwc_c == ufcf_c
            assert ufcf_c > 0
            assert pv_c > 0
            sum_pv_ufcf_c += pv_c

        pv_exp_c = int(dcf["pv_explicit_ufcf_cents"])
        assert sum_pv_ufcf_c == pv_exp_c

        # 9) Dual Terminal Value & Blended DCF Enterprise Value Conservation (exact 0c)
        pv_tv_gg_c = int(dcf["pv_gordon_tv_cents"])
        ev_gg_c = int(dcf["ev_gordon_cents"])
        pv_tv_em_c = int(dcf["pv_exit_mult_tv_cents"])
        ev_em_c = int(dcf["ev_exit_mult_cents"])
        blended_ev_c = int(dcf["blended_ev_cents"])
        pv_bl_tv_c = int(dcf["pv_blended_tv_cents"])

        assert ev_gg_c == pv_exp_c + pv_tv_gg_c
        assert ev_em_c == pv_exp_c + pv_tv_em_c
        expected_blended_c = int(
            (Decimal(ev_gg_c + ev_em_c) / Decimal(2)).quantize(_ONE, rounding=ROUND_HALF_UP)
        )
        assert blended_ev_c == expected_blended_c
        assert blended_ev_c == pv_exp_c + pv_bl_tv_c

        # 10) EV-to-Equity Value Bridge Conservation across EVERY methodology (exact 0c)
        tot_debt_c = int(dcf["total_debt_cents"])
        cash_c = int(dcf["cash_cents"])
        net_debt_c = int(dcf["net_debt_cents"])
        assert net_debt_c == tot_debt_c - cash_c

        gg_eq_c = int(dcf["gordon_equity_value_cents"])
        em_eq_c = int(dcf["exit_mult_equity_value_cents"])
        bl_eq_c = int(dcf["blended_equity_value_cents"])
        assert gg_eq_c == ev_gg_c - tot_debt_c + cash_c
        assert em_eq_c == ev_em_c - tot_debt_c + cash_c
        assert bl_eq_c == blended_ev_c - tot_debt_c + cash_c

        assert dcf["gordon_share_price_usd"] == _val_expected_pps(gg_eq_c, fd_shares)
        assert dcf["exit_mult_share_price_usd"] == _val_expected_pps(em_eq_c, fd_shares)
        assert dcf["implied_share_price_usd"] == _val_expected_pps(bl_eq_c, fd_shares)

        if net_debt_c < 0:
            net_cash_trials += 1
            assert bl_eq_c > blended_ev_c
        elif net_debt_c == 0:
            zero_net_debt_trials += 1
            assert bl_eq_c == blended_ev_c
        elif bl_eq_c < 0:
            negative_equity_trials += 1
            assert res["status"] == "NEGATIVE_EQUITY_ALERT"
            assert dcf["implied_share_price_usd"] == 0.0
        else:
            net_debt_healthy_trials += 1
            assert 0 <= bl_eq_c < blended_ev_c

        assert tuple(r["method"] for r in ff) == FOOTBALL_FIELD_METHODS
        for ff_row in ff:
            assert ff_row["ev_bridge_verified"] is True
            lo_ev = int(ff_row["low_ev_cents"])
            mi_ev = int(ff_row["mid_ev_cents"])
            hi_ev = int(ff_row["high_ev_cents"])
            assert lo_ev <= mi_ev <= hi_ev
            assert int(ff_row["low_equity_cents"]) == lo_ev - tot_debt_c + cash_c
            assert int(ff_row["mid_equity_cents"]) == mi_ev - tot_debt_c + cash_c
            assert int(ff_row["high_equity_cents"]) == hi_ev - tot_debt_c + cash_c
            assert ff_row["low_share_price_usd"] == _val_expected_pps(int(ff_row["low_equity_cents"]), fd_shares)
            assert ff_row["implied_share_price_usd"] == _val_expected_pps(int(ff_row["mid_equity_cents"]), fd_shares)
            assert ff_row["high_share_price_usd"] == _val_expected_pps(int(ff_row["high_equity_cents"]), fd_shares)

        assert int(rec["low_equity_cents"]) == int(rec["low_ev_cents"]) - tot_debt_c + cash_c
        assert int(rec["mid_equity_cents"]) == int(rec["mid_ev_cents"]) - tot_debt_c + cash_c
        assert int(rec["high_equity_cents"]) == int(rec["high_ev_cents"]) - tot_debt_c + cash_c

        # 11) Strict 5x5 WACC x Terminal Growth Sensitivity Matrix Monotonicity
        assert sens["monotonicity_verified"] is True
        w_axis = sens["wacc_axis_pct"]
        g_axis = sens["growth_axis_pct"]
        ev_grid = sens["ev_grid_cents"]
        assert len(w_axis) == 5 and len(g_axis) == 5 and len(ev_grid) == 5
        assert all(len(row) == 5 for row in ev_grid)
        assert all(g_axis[c] >= 0.0 for c in range(5))
        assert all(g_axis[c + 1] > g_axis[c] for c in range(4))
        assert all(w_axis[r + 1] > w_axis[r] for r in range(4))
        assert all(w_axis[r] > g_axis[c] for r in range(5) for c in range(5))

        # Strict monotonicity across ALL rows (increasing g -> strictly higher EV)
        # and ALL columns (increasing WACC -> strictly lower EV)
        for r in range(5):
            for c in range(4):
                assert int(ev_grid[r][c + 1]) > int(ev_grid[r][c])
        for c in range(5):
            for r in range(4):
                assert int(ev_grid[r + 1][c]) < int(ev_grid[r][c])

        if sens["growth_axis_clamped"]:
            growth_clamped_trials += 1
        if not sens["wacc_axis_clamped"] and not sens["growth_axis_clamped"]:
            assert int(sens["base_row_index"]) == 2
            assert int(sens["base_col_index"]) == 2
            assert int(ev_grid[2][2]) == ev_gg_c
            unclamped_center_verified += 1

        for alert in alerts_out:
            assert alert["code"] in VALUATION_ALERT_CODES
            assert alert["severity"] in VALUATION_ALERT_SEVERITIES
            seen_alerts.add(str(alert["code"]))

        # 12) Paired comparative-statics probes on ALL 160 trials
        # (a) Increasing wacc_override_pct strictly decreases Gordon EV & Exit-Multiple EV
        wacc_hi = capm_wacc_d + Decimal("1.00")
        res_hi_wacc = run_valuation(payload, wacc_override_pct=wacc_hi)
        assert payload == payload_snap
        assert res_hi_wacc["wacc_breakdown"]["wacc_override_applied"] is True
        assert int(res_hi_wacc["dcf_summary"]["ev_gordon_cents"]) < ev_gg_c
        assert int(res_hi_wacc["dcf_summary"]["ev_exit_mult_cents"]) < ev_em_c

        # (b) Increasing terminal_growth_pct strictly increases Gordon EV & leaves Exit-Multiple EV invariant
        g_hi = g_d + Decimal("0.50")
        res_hi_g = run_valuation(payload, terminal_growth_pct=g_hi)
        assert payload == payload_snap
        assert int(res_hi_g["dcf_summary"]["ev_gordon_cents"]) > ev_gg_c
        assert int(res_hi_g["dcf_summary"]["ev_exit_mult_cents"]) == ev_em_c

        # (c) Increasing exit_ebitda_multiple strictly increases Exit-Multiple EV & leaves Gordon EV invariant
        mult_hi = exit_mult_d + Decimal("1.00")
        res_hi_mult = run_valuation(payload, exit_ebitda_multiple=mult_hi)
        assert payload == payload_snap
        assert int(res_hi_mult["dcf_summary"]["ev_exit_mult_cents"]) > ev_em_c
        assert int(res_hi_mult["dcf_summary"]["ev_gordon_cents"]) == ev_gg_c
        comparative_statics_verified += 1

        # 13) Valid 64-hex RFC-6962 Merkle root, repeat-call determinism & sensitivity
        merkle_root = res["valuation_merkle_root"]
        assert isinstance(merkle_root, str)
        assert len(merkle_root) == 64
        assert set(merkle_root) <= _HEX_CHARS

        res_repeat = run_valuation(payload)
        assert payload == payload_snap
        assert res_repeat["valuation_merkle_root"] == merkle_root
        assert res_repeat["status"] == res["status"]
        assert res_repeat["wacc_breakdown"] == wb
        assert res_repeat["projections"] == projs_out
        assert res_repeat["dcf_summary"] == dcf
        assert res_repeat["sensitivity_matrix"] == sens
        assert res_repeat["football_field"] == ff
        assert res_repeat["recommended_ev_range_usd"] == rec
        assert res_repeat["alerts"] == alerts_out
        assert res_repeat["rendered_markdown"] == res["rendered_markdown"]
        repeat_determinism_verified += 1

        assert res_hi_wacc["valuation_merkle_root"] != merkle_root
        assert res_hi_g["valuation_merkle_root"] != merkle_root
        assert res_hi_mult["valuation_merkle_root"] != merkle_root
        merkle_sensitivity_verified += 1

    # 14) Full-spectrum coverage assertions across all 160 trials
    assert seen_statuses == set(VALUATION_STATUSES)
    assert seen_alerts == set(VALUATION_ALERT_CODES)
    assert all_equity_trials >= 32
    assert zero_growth_trials >= 12
    assert net_cash_trials >= 40
    assert net_debt_healthy_trials >= 20
    assert negative_equity_trials >= 30
    assert zero_net_debt_trials >= 5
    assert unclamped_center_verified >= 60
    assert growth_clamped_trials >= 20
    assert explicit_dollar_proj_trials >= 12
    assert comparative_statics_verified == 160
    assert repeat_determinism_verified == 160
    assert merkle_sensitivity_verified == 160


