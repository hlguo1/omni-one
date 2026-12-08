# @omni-one/sdk-ts — Omni-One TypeScript SDK (v4.1)

Fetch-based, zero-dependency client for the Omni-One Seller OS API (`v4.1.0`). Works on **node18+** and **browsers**. $0, offline-friendly, citation-preserving.

Mirrors the Python SDK (`src/omni_one/client.py`) and FastAPI v2.0–v4.1 sidecars (49 endpoints): same methods, same close shape, same golden KPIs, same verbatim `[file:line]` citations.

Repository: <https://github.com/hlguo1/omni-one>

## Install

```bash
npm install @omni-one/sdk-ts
# dev (this repo):
#   cd sdks/ts && npm install && npm run build
```

Requires Node >= 18 (global `fetch`). No runtime dependencies.

## Quickstart

```ts
import { OmniOneClient } from "@omni-one/sdk-ts";

const client = new OmniOneClient({ baseUrl: "http://localhost:5003" });

// Health
console.log(await client.health()); // { status: "alive", ... }

// Demo briefing (golden: GMV 274.00 / true_profit 169.09)
const briefing = await client.briefingDemo();
console.log(briefing.kpis);

// Daily close (profit, reorder+PO, reply drafts, leaks — all cited file:line)
const close = await client.close({ demo: true });
console.log(close.headline); // "Profit $169.09 ..."
console.log(close.kpis.true_profit); // 169.09
console.log(close.kpis.money_at_risk_usd); // > 0
console.log(close.reorder_sheet[0]); // { product, reorder_qty, citation: "inventory.csv:2", ... }
console.log(close.reply_queue[0].draft); // copy-paste reply (>40 chars)
console.log(close.po_draft.slice(0, 60)); // "Subject: Reorder ..."
```

With an API key:

```ts
const authed = new OmniOneClient({ baseUrl, apiKey: process.env.OMNI_ONE_API_KEY });
// sends `X-API-Key: ...` on every request
```

## v2.0–v4.1 Sidecar Examples

### VCP Verification & Selective-Disclosure Proof (`verifyClose`, `proveClaim`)

```ts
import { OmniOneClient } from "@omni-one/sdk-ts";

const client = OmniOneClient.local();

// Verify a Daily Close + VCP v1 proof receipt
const verify = await client.verifyClose({ close_dir: "/path/to/close_today", recompute: true });
console.log(verify.verified, verify.evidence_root, verify.summary);

// Issue a zero-PII Merkle inclusion proof for a single KPI (e.g. for an SBA lender)
const proofCard = await client.proveClaim({
  demo: true,
  claim_id: "kpi:true_profit",
  recipient: "SBA Lender",
});
console.log(proofCard.verified, proofCard.claim?.value, proofCard.claim?.citation);
```

### What-If Simulator, History & Tax Reserve Vault (`simulateProfit`, `closeHistory`, `taxCashReserve`)

```ts
// Counterfactual profit recovery + working-capital reorder plan
const sim = await client.simulateProfit({
  demo: true,
  price_change_pct: 5,
  cogs_reduction_pct: 10,
  cash_budget_usd: 250,
});
console.log(sim.deltas.profit_delta_usd, sim.projected.margin_pct);

// Longitudinal close memory, margin trend & zero-risk streak
const history = await client.closeHistory({ shop: "our shop", limit: 30 });
console.log(history.chain.verified, history.streak.zero_risk_current);

// Deterministic sales/income tax escrow & Safe-to-Spend cash
const tax = await client.taxCashReserve({
  demo: true,
  sales_tax_rate_pct: 8.25,
  income_tax_rate_pct: 25,
});
console.log(tax.total_tax_reserve_usd, tax.safe_to_spend_from_period_usd, tax.citations);
```

### Double-Entry Ledger, Close Diff & CPA Audit Packet (`accountingLedger`, `diffCloses`, `auditPacket`, `auditPacketZip`)

```ts
// Penny-exact balanced double-entry general ledger journal
const ledger = await client.accountingLedger({ demo: true, currency: "USD" });
console.log(ledger.balanced, ledger.total_debits_cents === ledger.total_credits_cents);

// Cryptographic Close Diff (profit variance bridge + VCP hash chain audit)
const diff = await client.diffCloses({ demo: true, label_a: "Yesterday", label_b: "Today" });
console.log(diff.headline, diff.profit_bridge.true_profit_delta_usd, diff.vcp_chain?.chain_intact);

// Self-verifying CPA Audit Packet (JSON metadata or deterministic .zip archive)
const packet = await client.auditPacket({ demo: true, income_tax_rate_pct: 25 });
console.log(packet.packet_merkle_root, packet.file_count, packet.ledger_summary.balanced);

const { bytes, merkleRoot, zipSha256 } = await client.auditPacketZip({ demo: true });
console.log(bytes.byteLength, merkleRoot, zipSha256);
```

### Multi-Currency FX, Margin Sentinel & Notification Payloads (`fxNormalize`, `marginSentinel`, `notifyPayload`)

```ts
// Multi-currency FX normalization with exact minor-unit math & shock sensitivity
const fx = await client.fxNormalize({ demo: true, base_currency: "EUR" });
console.log(fx.normalized_kpis.true_profit, fx.identity_verified, fx.citations);

// Margin Sentinel MAD/IQR drift & VCP chain guardrail analysis (citations preserved verbatim)
const sentinel = await client.marginSentinel({
  demo: true,
  shop: "our shop",
  min_history: 3,
});
console.log(sentinel.status, sentinel.severity_score, sentinel.alerts);

// Deterministic notification payload builder (slack | discord | teams | email)
const notify = await client.notifyPayload({
  demo: true,
  channel: "slack",
  shop: "our shop",
});
console.log(notify.channel, notify.text, notify.blocks);
```

### Marketplace Fee Auditor & Multi-Shop Portfolio Consolidation (`auditFees`, `consolidatePortfolio`)

```ts
// Audit marketplace fees against published/custom schedules & generate cited dispute tickets
const feeAudit = await client.auditFees({
  demo: true,
  shop: "our shop",
  tolerance_usd: 0.05,
  tolerance_bps: 25,
});
console.log(
  feeAudit.status,
  feeAudit.total_overcharge_usd,
  feeAudit.estimated_30d_recoverable_usd,
  feeAudit.overcharges[0]?.citation,
);
console.log(feeAudit.dispute_tickets.etsy); // copy-paste ticket with verbatim [file:line] citations

// Consolidate multi-shop closes into a base-currency P&L with RFC-6962 Merkle root
const portfolio = await client.consolidatePortfolio({
  demo: true,
  base_currency: "USD",
  include_ledger: true,
});
console.log(
  portfolio.portfolio_merkle_root,
  portfolio.identity_verified,
  portfolio.consolidated_kpis.true_profit,
);
```

### Working-Capital Cash Runway & Customer Cohort / LTV Engine (`simulateCashRunway`, `analyzeCohorts`)

```ts
// Day-by-day working-capital cash runway, safe owner draw & supplier payment-terms planner
const runway = await client.simulateCashRunway({
  demo: true,
  opening_cash_usd: 2500,
  horizon_days: 30,
  payout_lag_days: 3,
  supplier_terms: "NET0",
  safety_buffer_usd: 500,
});
console.log(
  runway.status,
  runway.conservation_verified,
  runway.trough_balance_usd,
  runway.max_safe_owner_draw_today_usd,
  runway.alerts[0]?.citation, // verbatim "[runway:day_N]" citation
);

// Privacy-safe customer cohort retention, 6-segment RFM, LTV:CAC & win-back queue (zero PII)
const cohorts = await client.analyzeCohorts({
  demo: true,
  cac_usd: 18.0,
  cogs_fallback_pct: 30.0,
  shop: "our shop",
});
console.log(
  cohorts.pii_redacted, // true (customers pseudonymized to cust_<sha256[:12]>)
  cohorts.ltv_to_cac_ratio,
  cohorts.winback_targets[0]?.customer_hash,
  cohorts.winback_targets[0]?.citation, // verbatim "[file:line]" citation
);
```

### 1099-K Tax Season Reconciliation & SKU Pricing / Bundle Optimizer (`reconcileTaxSeason`, `optimizePricing`)

```ts
// Reconcile 1099-K Box 1a gross -> Schedule C Line 31 net profit & Form 1040-ES quarterly vouchers
const taxSeason = await client.reconcileTaxSeason({
  demo: true,
  tax_year: 2026,
  shop: "our shop",
  federal_marginal_pct: 22.0,
  state_tax_pct: 5.0,
  tax_vault_balance_usd: 8500.0,
});
console.log(
  taxSeason.reconciliation_verified, // true (0c drift across 1099-K <-> Schedule C)
  taxSeason.schedule_c.line_31_net_profit_usd,
  taxSeason.quarterly_vouchers, // exact 4-quarter IRS Form 1040-ES vouchers
  taxSeason.citations, // verbatim "[tax:...]" / "[vcp:close:...]" / "[file:line]" citations
);

// Unit-economics SKU pricing, break-even floors & shipping-amortized 2-pack/3-pack bundles
const pricing = await client.optimizePricing({
  demo: true,
  shop: "our shop",
  target_margin_pct: 55.0,
  min_margin_floor_pct: 25.0,
  default_elasticity: -1.35,
  bundle_2pack_discount_pct: 8.0,
  bundle_3pack_discount_pct: 12.0,
});
console.log(
  pricing.projected_30d_profit_lift_usd,
  pricing.skus[0]?.bundle_2pack, // 2-pack offer with bundle_price_usd & shipping_and_fee_saved_usd
  pricing.skus[0]?.bundle_3pack, // 3-pack offer with bundle_price_usd & bundle_margin_pct
  pricing.skus[0]?.citation, // verbatim "[file:line]" citation
);
```

### Landed Cost Tariff Shield & Dead-Stock Liquidation Engine (`computeLandedCosts`, `analyzeDeadStock`)

```ts
// Apportion freight, insurance, brokerage, packaging & 3PL costs + tariff shock stress tests
const landed = await client.computeLandedCosts({
  demo: true,
  shop: "our shop",
  freight_usd: 420.0,
  insurance_usd: 65.0,
  brokerage_usd: 145.0,
  packaging_usd: 110.0,
  receiving_3pl_usd: 90.0,
  allocation_basis: "value",
  tariff_shock_pcts: [0, 10, 25, 50],
});
console.log(
  landed.apportionment_verified, // true (exact 0c drift via Largest-Remainder)
  landed.apportionment_residual_cents, // 0
  landed.cost_catalog_patch, // keyed by sku_norm with verbatim "[landed:...]" citations
  landed.items[0]?.true_landed_unit_cost_usd,
  landed.items[0]?.landed_citation, // verbatim "[landed:SHIP-DEMO-042:TB001]" citation
);

// Quantify dead & slow-moving working capital, carrying bleed & per-SKU markdown ladders
const deadStock = await client.analyzeDeadStock({
  demo: true,
  shop: "our shop",
  monthly_carrying_cost_pct: 2.0,
  fee_rate_pct: 8.5,
  shipping_per_unit_usd: 4.5,
  holding_horizon_months: 6,
  markdown_tiers_pct: [0, 15, 25, 40, 60],
});
console.log(
  deadStock.capital_conservation_verified, // true (exact 0c drift across classifications)
  deadStock.dead_and_slow_capital_usd,
  deadStock.skus[0]?.markdown_ladder, // staged discount tiers with cash recovery & carrying avoided
  deadStock.skus[0]?.citation, // verbatim "[inventory.csv:6]" citation
);
```

### Multi-Channel Ad-Spend POAS & Autonomous CFO Brief (`analyzeAdRoas`, `cfoBrief`)

```ts
// Evaluate campaign POAS, break-even ROAS & zero-sum Hamilton stop-loss reallocation
const adRoas = await client.analyzeAdRoas({
  demo: true,
  shop: "our shop",
  contribution_margin_pct: 55.0,
  target_profit_margin_pct: 15.0,
  period_days: 7,
});
console.log(
  adRoas.budget_conservation_verified, // true (exact 0c drift across shifts_out/shifts_in)
  adRoas.break_even_roas, // 1.82
  adRoas.blended_poas, // 1.193
  adRoas.projected_30d_profit_lift_usd, // 13585.24
  adRoas.campaigns[0]?.citation, // verbatim "[ads_export.csv:2]" citation
);

// Orchestrate 10 deterministic engines into a Merkle-sealed Autonomous CFO Brief
const brief = await client.cfoBrief({
  demo: true,
  seed: 42,
  shop: "our shop",
  opening_cash_usd: 850.0,
  income_tax_rate_pct: 25.0,
});
console.log(
  brief.cfo_brief_merkle_root, // 64-hex-char RFC-6962 SHA-256 root sealing all 10 engines
  brief.cfo_health_score, // 0..100 composite across 5 transparent 20-pt pillars
  brief.impact_conservation_verified, // true (exact 0c drift across priority_actions)
  brief.priority_actions[0]?.title,
  brief.priority_actions[0]?.citation, // verbatim evidence citation
);
```

### Recurring Revenue MRR Waterfall & US Economic Nexus Audit (`analyzeSubscriptions`, `auditNexus`)

```ts
// Exact integer-cent MRR waterfall, bounded GRR/NRR, Quick Ratio & prioritized dunning recovery
const subs = await client.analyzeSubscriptions({
  demo: true,
  shop: "our shop",
  gross_margin_pct: 65.0,
  period_label: "2026-11",
});
console.log(
  subs.mrr_conservation_verified, // true (starting + new + expansion + reactivation - contraction - churned === ending)
  subs.ending_mrr_usd, // 1066.00 (golden demo)
  subs.arr_usd, // 12792.00
  subs.grr_pct, // 93.12 (0 <= grr_pct <= 100)
  subs.nrr_pct, // 113.99 (grr_pct <= nrr_pct)
  subs.quick_ratio, // 4.53
  subs.dunning_recovery_queue[0]?.citation, // verbatim "[subs:14]" citation
);

// 51-jurisdiction US sales tax economic nexus audit (50 states + DC; South Dakota v. Wayfair)
const nexus = await client.auditNexus({
  demo: true,
  shop: "our shop",
  registered_states: ["CA"],
  approaching_pct: 80.0,
});
console.log(
  nexus.jurisdiction_count, // 51 (50 states + DC)
  nexus.sales_conservation_verified, // true (exact 0c drift across all states)
  nexus.triggered_states, // e.g. ["FL", "GA"]
  nexus.approaching_states, // e.g. ["WA", "PA"]
  nexus.exempt_states, // active NO_STATE_SALES_TAX states (AK, DE, MT, NH, OR)
  nexus.total_estimated_exposure_usd,
  nexus.registration_queue[0]?.citation, // verbatim "[nexus:FL]" citation
);
```

### Multi-Processor Payout Reconciliation & Chargeback / Return-Fraud Shield (`reconcilePayouts`, `auditChargebacks`)

```ts
// Multi-processor payout <-> bank settlement reconciliation with exact penny conservation & balanced clearing journal
const payouts = await client.reconcilePayouts({
  demo: true,
  seed: 42,
  shop: "our shop",
});
console.log(
  payouts.reconciliation_conservation_verified, // true (0c drift across batches, deposits & net variance)
  payouts.clearing_journal_balanced, // true (debits_cents === credits_cents, imbalance_cents === 0)
  payouts.total_expected_payout_usd, // 19595.56 (golden demo)
  payouts.total_bank_deposited_usd, // 16551.91
  payouts.net_variance_usd, // -3043.65
  payouts.exception_queue[0]?.citation, // verbatim "[payout:4]" citation
);

// Visa VAMP (0.65% watch / 0.90% breach) & Mastercard ECP (1.00% breach) chargeback & return-fraud defense
const shield = await client.auditChargebacks({
  demo: true,
  seed: 42,
  shop: "our shop",
  dispute_fee_usd: 15.0,
});
console.log(
  shield.pii_redacted, // true (salted SHA-256 cust_<12hex> tokens, zero raw emails/names/card PANs)
  shield.loss_conservation_verified, // true (return_amount + principal + fee === total_combined_loss, 0c drift)
  shield.dispute_rate_bps, // 114 bps (1.14% golden demo)
  shield.visa_vamp_status, // "COMPLIANT" | "EARLY_WARNING" | "BREACH" | "EXCESSIVE"
  shield.mastercard_ecp_status, // "COMPLIANT" | "BREACH" | "EXCESSIVE"
  shield.representment_queue[0]?.citation, // verbatim "[disputes:1]" citation
);
```

### GAAP 3-Statement Financial Package & Multi-Warehouse Inventory Rebalancer (`buildFinancialStatements`, `planWarehouseRebalance`)

```ts
// GAAP 3-Statement Financial Package with exact 4-way integer-cent tie-out & zero-CDN strict-CSP HTML lender pack
const statements = await client.buildFinancialStatements({
  demo: true,
  seed: 42,
  shop: "our shop",
  include_html: true,
});
console.log(
  statements.balance_sheet_balanced, // true (Assets === Liabilities + Equity, 0c drift)
  statements.retained_earnings_reconciled, // true (Opening RE + Net Income - Draws === Ending RE)
  statements.cash_flow_reconciled, // true (Beginning Cash + OCF + ICF + FCF === Ending Cash === BS Cash)
  statements.three_statement_tied_out, // true (4-way GAAP tie-out verified)
  statements.income_statement.net_income_usd, // 56627.6 (golden demo)
  statements.balance_sheet.total_assets_usd, // 467360.0
  statements.cash_flow_statement.ending_cash_usd, // 168360.0
  statements.ratios.current_ratio, // 3.81
  statements.html_report?.includes("default-src 'none'"), // true (zero-CDN strict-CSP printable pack)
);

// Multi-Warehouse Inventory Rebalancer using exact Decimal.sqrt() safety stock, unit conservation & positive-ROI gating
const rebalance = await client.planWarehouseRebalance({
  demo: true,
  seed: 42,
  shop: "our shop",
  service_level: 0.95,
  target_cover_days: 30,
  min_donor_cover_days: 35,
});
console.log(
  rebalance.unit_conservation_verified, // true (0 units created or lost per SKU)
  rebalance.financial_conservation_verified, // true (0c drift across transfer costs & avoided profit)
  rebalance.total_units_transferred, // 1350 (golden demo across 4 warehouses)
  rebalance.total_net_roi_usd, // 32602.0 (20.20x ROI)
  rebalance.transfer_orders[0]?.from_citation, // verbatim "[inv:1]" citation
  rebalance.transfer_orders[0]?.to_citation, // verbatim "[inv:4]" citation
);
```

### B2B Wholesale AR Aging / ASC 326 CECL & Promo Margin Auditor (`auditArAging`, `auditPromoMargins`)

```ts
// B2B wholesale AR aging & ASC 326 CECL expected credit loss monitor with hard credit-limit holds
const ar = await client.auditArAging({
  demo: true,
  seed: 42,
  shop: "our shop",
  as_of_date: "2026-11-15",
});
console.log(
  ar.ar_conservation_verified, // true (bucket sum === account sum === total_open_ar, 0c drift)
  ar.allowance_conservation_verified, // true (bucket CECL sum === bad_debt_allowance, 0c drift)
  ar.total_open_ar_usd, // 51800.0 (golden demo across 10 open wholesale invoices)
  ar.bad_debt_allowance_usd, // 4852.75 (9.37% deterministic ASC 326 CECL reserve)
  ar.net_realizable_ar_usd, // 46947.25 (total_open_ar - bad_debt_allowance)
  ar.blocked_account_count, // 3 (CREDIT_HOLD / OVER_LIMIT / PAST_DUE_STOP)
  ar.collections_queue[0]?.citation, // verbatim "[ar:11]" citation
);

// Promo, coupon & stacked-code margin auditor using exact Hamilton Largest-Remainder apportionment
const promo = await client.auditPromoMargins({
  demo: true,
  seed: 42,
  shop: "our shop",
  max_discount_cap_pct: 25.0,
  min_margin_floor_pct: 15.0,
  leak_usage_threshold: 5,
});
console.log(
  promo.discount_conservation_verified, // true (Hamilton stacked-code splits sum with 0c residual)
  promo.profit_conservation_verified, // true (gross - discount - cogs - shipping - fee === net_profit)
  promo.discount_conservation_residual_cents, // 0
  promo.negative_margin_bleed_usd, // 113.75 (negative-margin bleed across 9 orders)
  promo.projected_30d_margin_saved_usd, // 763.93 (recoverable margin from revoking VIP40 & blocking stacking)
  promo.action_queue[0]?.citation, // verbatim "[orders:15]" citation
);
```

### FP&A Operating Budget Variance & Supplier OTIF Scorecard (`analyzeBudgetVariance`, `auditSuppliers`)

```ts
// FP&A operating budget-vs-actuals variance, SKU Price/Volume decomposition & full-year rolling reforecast
const bva = await client.analyzeBudgetVariance({
  demo: true,
  seed: 42,
  shop: "our shop",
  material_threshold_pct: 5.0,
});
console.log(
  bva.variance_conservation_verified, // true (sum(net_income_impact_cents) === net_income_variance_cents, 0c drift)
  bva.pv_conservation_verified, // true (volume_variance + price_variance === total_sku_pv_variance, 0c drift)
  bva.reforecast_conservation_verified, // true (ytd_actual_ni + remaining_budget_ni === full_year_reforecast_ni)
  bva.ytd_actual_net_income_usd, // 100859.6 (golden demo: -$15,420.40 vs $116,280.00 plan)
  bva.full_year_reforecast_net_income_usd, // 154971.6 (vs $170,392.00 full-year plan)
  bva.total_volume_variance_usd, // +123000.0 (offset by -$58,150.0 price variance = +$64,850.0 rev variance)
  bva.lines[0]?.citation, // verbatim "[bva:2]" citation
  bva.sku_pv[0]?.citation, // verbatim "[pv:2]" citation
);

// Supplier OTIF scorecard (100-pt conserved weights: 35/20/25/20) & unit cost-creep / defect-loss auditor
const suppliers = await client.auditSuppliers({
  demo: true,
  seed: 42,
  shop: "our shop",
  creep_alert_bps: 300,
  otif_floor_pct: 90.0,
  defect_ceiling_pct: 2.0,
});
console.log(
  suppliers.score_conservation_verified, // true (otif_pts + fill_rate_pts + quality_pts + cost_discipline_pts === score)
  suppliers.creep_conservation_verified, // true (0c drift across spend, net creep, overcharge, defect loss & recoverable)
  suppliers.creep_conservation_residual_cents, // 0
  suppliers.portfolio_otif_pct, // 78.57 (11/14 POs OTIF across 4 suppliers)
  suppliers.total_net_cost_creep_usd, // 1156.5 (+242 bps vs $47,882.00 contract spend)
  suppliers.total_recoverable_usd, // 2145.4 ($1,156.50 overcharge + $988.90 defect loss)
  suppliers.action_queue[0]?.citation, // verbatim "[po:5]" citation
);
```

### Employer Payroll Burden & Parcel Shipping DIM/GSR Auditor (`auditPayrollBurden`, `auditShippingInvoices`)

```ts
// Employer payroll burden, statutory wage-cap taxes ($168,600 SS / $7,000 FUTA+SUTA),
// cliff-free marginal-bracket commissions with refund clawback & balanced accrual journal
const payroll = await client.auditPayrollBurden({
  demo: true,
  seed: 42,
  shop: "our shop",
  net_revenue_usd: 148000.0,
  gross_profit_usd: 92500.0,
});
console.log(
  payroll.payroll_conservation_verified, // true (0c drift across employees, departments & direct/indirect labor)
  payroll.journal_balanced, // true (accrual_journal debits_cents === credits_cents === 4254386, imbalance_cents === 0)
  payroll.total_gross_pay_usd, // 36552.0 (6 employees / 5.50 FTE; $5,500.00 net commissions, $440.00 clawback saved)
  payroll.total_employer_burden_usd, // 5991.86 (16.39% effective burden: FICA SS/Med, FUTA/SUTA, WC & benefits)
  payroll.total_fully_loaded_usd, // 42543.86 (28.75% of revenue; 9.33x Labor Efficiency Ratio)
  payroll.employees[0]?.citation, // verbatim "[payroll:2]" citation
);

// Parcel shipping carrier DIM-weight (ROUND_CEILING L*W*H/139) & GSR late-delivery invoice auditor
const shipping = await client.auditShippingInvoices({
  demo: true,
  seed: 42,
  shop: "our shop",
  dim_divisor: 139,
});
console.log(
  shipping.shipping_conservation_verified, // true (claimable_refund + optimization_savings <= billed, 0c drift)
  shipping.total_claimable_refund_usd, // 149.6 (5 ready-to-file tickets: GSR late delivery, duplicate & surcharge)
  shipping.total_optimization_savings_usd, // 55.5 (5 non-overlapping DIM carton rightsizing & rate-shop actions)
  shipping.total_recoverable_usd, // 205.1 (38.19% of $537.00 billed -> $331.90 net optimized spend)
  shipping.carrier_claim_tickets[0]?.dispute_copy, // copy-paste carrier claim with tracking # & verbatim citation
  shipping.carrier_claim_tickets[0]?.citation, // verbatim "[ship:2]" citation
);
```

### Cap Table, SAFE / Option-Pool Dilution & Exit Waterfall + Multi-Entity ASC 830 Intercompany Consolidation (`simulateCapTable`, `consolidateIntercompany`)

```ts
// Simulate priced rounds, YC Post-Money SAFE / convertible-note conversions, pre-closing
// option-pool shuffles, Hamilton 10000-bps ownership conservation & 0c rational exit waterfalls
const capTable = await client.simulateCapTable({
  demo: true,
  shop_name: "our shop",
  round_name: "Series A",
  pre_money_valuation_usd: 12_000_000,
  new_money_usd: 3_000_000,
  target_option_pool_pct: 10.0,
  exit_valuations_usd: [8_000_000, 20_000_000, 50_000_000, 100_000_000],
  liquidation_preference_multiple: 1.0,
  participating_preferred: false,
});
console.log(
  capTable.share_conservation_verified, // true (17,014,513 exact integer FD shares @ $0.8816/sh)
  capTable.ownership_conservation_verified, // true (Hamilton Largest-Remainder === 10000 bps; Founders 85.00% -> 49.96%)
  capTable.exit_conservation_verified, // true (0c residual across $8M / $20M / $50M / $100M exits)
  capTable.cap_table_merkle_root, // 64-hex-char RFC-6962 SHA-256 commitment
  capTable.post_round_holders, // post-round ownership table (+901,451 option-pool top-up -> 10.00%)
  capTable.exit_waterfall, // Nash convert-vs-preference payout matrix (unallocated pool cancels to $0)
);

// Consolidate multi-entity financials under ASC 830 (avg IS / closing BS / historical equity +
// exact CTA plug), eliminate IC Revenue/COGS/AR/AP/Loans + unrealized inventory profit, isolate mismatches
const interco = await client.consolidateIntercompany({
  demo: true,
  group_name: "Omni-One Holdings Inc.",
  reporting_currency: "USD",
  period: "2026-Q4",
});
console.log(
  interco.all_entities_balanced, // true (US-OPCO, UK-SUBCO GBP, IP-HOLDCO all balanced to 0c)
  interco.eliminations_balanced, // true (6 elimination entries: $129,550.00 DR === CR)
  interco.consolidated_balanced, // true (Assets $762,800.00 === L $166,000.00 + E $596,800.00, 0c drift)
  interco.consolidation_conservation_verified, // true (line-by-line 0c conservation across IS & BS)
  interco.cta_conservation_verified, // true (UK-SUBCO CTA +$7,400.00 === consolidated CTA)
  interco.unrealized_inventory_profit_usd, // 4200.0 (deferred on BOTH IS COGS/NI and BS Inventory/RE)
  interco.mismatches, // 1 reciprocal IC-03 AR/AP variance ($350.00 -> 1190 Reconciling Suspense)
  interco.consolidation_merkle_root, // 64-hex-char RFC-6962 SHA-256 commitment
);
```

### Debt Schedule, Bank Covenant Monitor & SOFR Rate-Shock Stress + ASC 606 Revenue Recognition Waterfall (`auditDebtCovenants`, `runRevRecWaterfall`)

```ts
// Audit debt amortization (penny-exact 0c payoff), expose hidden RBF effective APR (40.62% APR / 49.10% EAR),
// monitor DSCR/FCCR/Leverage/Liquidity/Current Ratio headroom & EBITDA cushion (-$127,947.35),
// stress +0/+100/+200/+300 bps SOFR shocks, and emit balanced CPA debt-service GL entries
const debt = await client.auditDebtCovenants({
  demo: true,
  shop_name: "our shop",
  period: "2026-Q4",
  sofr_shock_bps: 0,
});
console.log(
  debt.amortization_conservation_verified, // true (TERM-01, RBF-01, LEASE-01 amortize to exact 0c)
  debt.debt_service_conservation_verified, // true ($486,357.88 NTM DS = $391,523.80 prin + $74,384.08 int + $20,450.00 fees)
  debt.journal_balanced, // true ($52,804.83 DR === $52,804.83 CR across 6 GL lines, 0c imbalance)
  debt.portfolio_summary.dscr, // 0.99 (BREACH vs >= 1.25x; FCCR 0.83x BREACH vs >= 1.15x)
  debt.rate_shock_scenarios, // +0 / +100 / +200 / +300 bps SOFR stress matrix (+$9,300/yr at +300 bps)
  debt.debt_merkle_root, // 64-hex-char RFC-6962 SHA-256 commitment
);

// Run ASC 606 multi-element revenue recognition: Step 4 Hamilton Largest-Remainder SSP allocation,
// exact 0c ratable / point-in-time / milestone / gift-card breakage schedules,
// monthly deferred revenue rollforward (Beg + Bill - CM - Rec === End), exact ST/LT split & CPA GL
const revRec = await client.runRevRecWaterfall({
  demo: true,
  shop_name: "our shop",
  report_period: "2026-12",
});
console.log(
  revRec.ssp_conservation_verified, // true (CTR-001 $4,000 bundle discount allocated to 0c across 3 POBs)
  revRec.recognition_conservation_verified, // true (POINT_IN_TIME / MILESTONE / RATABLE_MONTHLY / GIFT_CARD_BREAKAGE)
  revRec.rollforward_conservation_verified, // true ($74,500 + $18,500 - $500 - $12,100 === $80,400 across 25 months)
  revRec.liability_split_verified, // true ($60,400.00 ST <=12m + $20,000.00 LT >12m === $80,400.00)
  revRec.journal_balanced, // true ($31,100.00 DR === $31,100.00 CR across 4 CPA journal entries)
  revRec.revrec_merkle_root, // 64-hex-char RFC-6962 SHA-256 commitment
);
```

### Treasury FDIC Sweep & US T-Bill Optimizer + ASC 330 Inventory Costing & LCNRV Auditor (`optimizeTreasurySweep`, `auditInventoryCosting`)

```ts
// Eliminate post-SVB uninsured FDIC exposure ($800,000.00 -> $0.00 across $250k per-charter caps),
// protect T+0 operating liquidity ($450,000.00 >= $200,000.00 floor), build a 4W/13W/26W
// state-tax-exempt US Treasury T-Bill ladder ($1,000,000.00, 4.45% TEY, +$40,849.54/yr after-tax),
// and emit balanced $1,250,000.00 CPA treasury GL entries sealed under RFC-6962 treasury_merkle_root
const treasury = await client.optimizeTreasurySweep({
  demo: true,
  shop_name: "our shop",
  as_of_date: "2026-12-07",
  state_tax_rate_pct: 9.3,
  federal_tax_rate_pct: 24.0,
});
console.log(
  treasury.sweep_conservation_verified, // true ($1,450,000.00 pre === $1,450,000.00 post, 0c drift)
  treasury.transfer_conservation_verified, // true (5 transfers: $1,250,000.00, pre + in - out === post)
  treasury.fdic_compliance_verified, // true ($800,000.00 uninsured -> $0.00 across all charters)
  treasury.liquidity_floor_verified, // true ($450,000.00 T+0 >= $200,000.00 floor)
  treasury.journal_balanced, // true ($1,250,000.00 DR === $1,250,000.00 CR across 4 GL lines)
  treasury.post_sweep_summary.incremental_after_tax_yield_usd, // 40849.54 (+$5,421.90/yr state tax saved)
  treasury.treasury_merkle_root, // 64-hex-char RFC-6962 SHA-256 commitment
);

// Audit ASC 330 perpetual FIFO / LIFO / Weighted-Average Cost (WAC) valuation ($40,060.00 GAFS across
// 3 SKUs / 940 units) & ASC 330-10-35 LCNRV write-downs ($1,200.00 on SKU-CERAMIC-MUG), exact LIFO
// Reserve duality (+$1,895.00 -> +$473.75 tax shield @ 25%) & balanced $24,900.00 CPA GL entries
const invCost = await client.auditInventoryCosting({
  demo: true,
  shop_name: "our shop",
  period: "2026-Q4",
  reporting_method: "FIFO",
  marginal_tax_rate_pct: 25.0,
});
console.log(
  invCost.gafs_conservation_verified, // true ($11,040 + $29,020 === $40,060 === COGS + Gross Ending across FIFO/LIFO/WAC)
  invCost.unit_conservation_verified, // true (320 + 620 - 540 === 400 ending units across 3 SKUs)
  invCost.lifo_reserve_verified, // true ($16,360 - $14,465 === $25,595 - $23,700 === $1,895.00, 0c)
  invCost.lcnrv_conservation_verified, // true ($16,360 - $1,200 === $15,160 net FIFO carrying, 0c)
  invCost.journal_balanced, // true ($24,900.00 DR === $24,900.00 CR across 4 CPA GL lines)
  invCost.lifo_reserve_usd, // 1895.0
  invCost.lifo_tax_shield_usd, // 473.75
  invCost.invcost_merkle_root, // 64-hex-char RFC-6962 SHA-256 commitment
);
```

### ASC 740 Corporate Tax Provision & 8-Engine Board Pack Orchestrator (`computeTaxProvision`, `generateBoardPack`)

```ts
// Compute ASC 740 corporate income tax provision, Book-to-Tax Schedule M-1 bridge,
// IRC §164 net state rate (21.0% + 6.5%*(1-0.21) = 26.135%), DTA/DTL & valuation allowance,
// ASC 740-10-50-12 ETR reconciliation, IRC §41 ASC 14%/6% & $500k QSB payroll-offset cap,
// IRC §6655 Hamilton quarterly safe-harbor installments & balanced CPA GL entries
const taxProv = await client.computeTaxProvision({
  demo: true,
  shop_name: "our shop",
  tax_year: 2026,
  federal_rate_pct: 21.0,
  state_rate_pct: 6.5,
});
console.log(
  taxProv.m1_bridge_verified, // true ($850,000 + $15,000 - $25,000 === $840,000 taxable, 0c)
  taxProv.provision_conservation_verified, // true ($181,734.00 current + $6,533.75 deferred === $188,267.75, 0c)
  taxProv.etr_reconciliation_verified, // true ($178,500 fed stat + $9,767.75 bridge === $188,267.75, 0c)
  taxProv.quarterly_schedule_verified, // true ($40,000 x 4 === $160,000.00 IRC §6655 safe harbor, 0c)
  taxProv.journal_balanced, // true ($213,096.00 DR === $213,096.00 CR across 7 CPA GL lines)
  taxProv.provision_summary.effective_tax_rate_pct, // 22.15 (-399 bps vs 26.135% combined statutory)
  taxProv.provision_summary.rd_credit_applied_current_usd, // 37800.0 (IRC §41 ASC 14%)
  taxProv.taxprov_merkle_root, // 64-hex-char RFC-6962 SHA-256 commitment (15 leaves)
);

// Live-compose 8 deterministic Omni-One corporate-finance engines (GAAP 3-Statements,
// Subscriptions, Cash Runway, Cap Table, Debt Covenants, Treasury Sweep, ASC 606 Rev-Rec,
// ASC 830 Intercompany Consolidation) into a Merkle-of-Merkles Board Pack with a 100-pt
// governance rubric, ranked board resolutions, O(log 8) inclusion proofs & strict-CSP HTML
const boardPack = await client.generateBoardPack({
  demo: true,
  company_name: "Omni-One Holdings Inc.",
  quarter: "2026-Q4",
  prepared_for: "Board of Directors & Institutional Investors",
  include_html: true,
});
console.log(
  boardPack.pillar_count, // 8 live-composed engines (5 native + 3 derived RFC-6962 roots)
  boardPack.governance_score, // 63 (0..100 transparent Board Readiness score, golden demo)
  boardPack.governance_grade, // "D" ("CRITICAL_GOVERNANCE_ALERT": 3 CRITICAL, 3 HIGH motions)
  boardPack.all_subengines_verified, // true (8/8 child engines verified)
  boardPack.merkle_chain_verified, // true (8-leaf depth-3 Merkle-of-Merkles & O(log 8) proofs verified)
  boardPack.governance_score_valid, // true (score === sum of rubric earned_points === 63)
  boardPack.strict_csp_html_verified, // true (zero-CDN default-src 'none' printable HTML)
  boardPack.board_pack_merkle_root, // 64-hex-char RFC-6962 Merkle-of-Merkles master root
  boardPack.board_resolutions[0]?.citation, // "[debt_covenants:DSCR, FCCR]" (verbatim citation)
);
```

### ASC 842 / IFRS 16 Lease Accounting & 5-Year DCF / Comps Valuation Engine (`auditLeases`, `runValuation`)

```ts
// Audit operating & finance leases under FASB ASC 842 / IFRS 16 with penny-exact PV
// Lease Liability ($673,584.19), Right-of-Use (ROU) Asset ($677,584.19), free-rent
// abatement straight-line operating expense, ASC 842-20-50-6 maturity footnote tie-out
// ($740,289.60 - $66,705.41 === $673,584.19), ST/LT split & balanced CPA GL ($709,449.81)
const leases = await client.auditLeases({
  demo: true,
  shop_name: "our shop",
  as_of_period: "2026-12",
  report_month_index: 1,
});
console.log(
  leases.schema_version, // "lease842-1.0"
  leases.status, // "ASC842_COMPLIANT"
  leases.liability_conservation_verified, // true (3 leases pay down to exact 0c)
  leases.rou_conservation_verified, // true (ROU assets amortize to exact 0c)
  leases.straight_line_verified, // true (operating SL expense conserved over 2mo free rent + 3% esc)
  leases.maturity_tieout_verified, // true ($740,289.60 - $66,705.41 === $673,584.19, 0c)
  leases.liability_split_verified, // true ($222,291.41 ST + $451,292.78 LT === $673,584.19, 0c)
  leases.journal_balanced, // true ($709,449.81 DR === $709,449.81 CR across 14 GL lines)
  leases.lease842_merkle_root, // 64-hex-char RFC-6962 SHA-256 commitment (7 leaves)
);

// Run institutional CAPM/WACC (12.48125%) 5-year DCF & Comparable Company Valuation with
// dual Terminal Value (Gordon Growth $22.24M & 9.0x Exit EBITDA $26.92M -> $24.58M Blended EV),
// net-cash EV-to-Equity bridge ($24.85M / $1.4604/sh), Rule of 40 (50.0%), 5x5 WACC x Growth
// monotonicity & 5-method Valuation Football Field (incl. SDE Multiple)
const val = await client.runValuation({
  demo: true,
  company_name: "Omni-One Holdings Inc.",
  valuation_date: "2026-12-31",
  terminal_growth_pct: 3.0,
  exit_ebitda_multiple: 9.0,
});
console.log(
  val.schema_version, // "valuation-1.0"
  val.ufcf_conservation_verified, // true (NOPAT + D&A - CapEx - nwc_change === UFCF, 0c)
  val.dcf_conservation_verified, // true ($5.82M PV UFCF + PV TV === EV for Gordon & Exit Mult)
  val.ev_bridge_verified, // true ($24,577,437.81 EV + $1.45M Cash - $1.18M Debt === $24,847,437.81)
  val.sensitivity_monotonicity_verified, // true (strict 5x5 WACC x Growth monotonicity)
  val.dcf_summary.blended_ev_usd, // 24577437.81
  val.dcf_summary.blended_equity_value_usd, // 24847437.81 ($1.4604/sh)
  val.dcf_summary.rule_of_40_score_pct, // 50.0 (Rule-of-40 Outperformer)
  val.valuation_merkle_root, // 64-hex-char RFC-6962 SHA-256 commitment (13 leaves)
);
```

## API Surface (49 Endpoints)

### Core Seller OS (6 Endpoints + Local CSV Helpers)

| Method | Endpoint | Returns |
|---|---|---|
| `briefingDemo({seed})` | `POST /api/v1/seller/briefing` | `BriefingBundle` |
| `briefingFolder(folder, {seed})` | `POST /api/v1/seller/briefing` | `BriefingBundle` |
| `scenariosRun({demo, folder, seed})` | `POST /api/v1/seller/scenarios/run` | `ScenariosResult` |
| `operations({seed})` | `POST /api/v1/seller/operations` | `OperationsResult` |
| `close({demo, folder, seed, shop})` | `POST /api/v1/seller/close` | `CloseBundle` (shape-validated) |
| `analyze(records)` | `POST /api/v1/analyze` | `AnalyzeResult` |
| `health()` | `GET /health` | `HealthResult` |
| `exportCSV({demo, folder, seed})` | briefing + local CSV render | `string` (CSV) |
| `closeCSV({demo, folder, seed, shop})` | close + local renders | `CloseCSVBundle` |

### v2.0–v4.1 Sidecars (43 Endpoints)

| Method | Endpoint | Returns |
|---|---|---|
| `verifyClose(payload)` | `POST /api/v1/seller/verify` | `VerifyCloseResult` |
| `simulateProfit(payload)` | `POST /api/v1/seller/simulate` | `SimulateProfitResult` |
| `closeHistory({shop, limit})` | `GET /api/v1/seller/history` | `CloseHistoryResult` |
| `taxCashReserve(payload)` | `POST /api/v1/seller/tax-reserve` | `TaxCashReserveResult` |
| `proveClaim(payload)` | `POST /api/v1/seller/prove` | `SelectiveDisclosureResult` |
| `accountingLedger(payload)` | `POST /api/v1/seller/ledger` | `AccountingLedgerResult` |
| `diffCloses(payload)` | `POST /api/v1/seller/diff` | `CloseDiffResult` |
| `auditPacket(payload)` | `POST /api/v1/seller/audit-packet` | `AuditPacketResult` |
| `auditPacketZip(payload)` | `POST /api/v1/seller/audit-packet` (`format: "zip"`) | `AuditPacketZipResult` (`{ bytes, merkleRoot, zipSha256 }`) |
| `fxNormalize(payload)` | `POST /api/v1/seller/fx` | `FxNormalizeResult` |
| `marginSentinel(payload)` | `POST /api/v1/seller/sentinel` | `MarginSentinelResult` |
| `notifyPayload(payload)` | `POST /api/v1/seller/notify` | `NotifyPayloadResult` |
| `auditFees(payload)` | `POST /api/v1/seller/fee-audit` | `FeeAuditResult` |
| `consolidatePortfolio(payload)` | `POST /api/v1/seller/portfolio` | `PortfolioConsolidationResult` |
| `simulateCashRunway(payload)` | `POST /api/v1/seller/runway` | `CashRunwayResult` |
| `analyzeCohorts(payload)` | `POST /api/v1/seller/cohorts` | `CohortLtvResult` |
| `reconcileTaxSeason(payload)` | `POST /api/v1/seller/tax-season` | `TaxSeasonResult` |
| `optimizePricing(payload)` | `POST /api/v1/seller/pricing` | `PricingOptimizerResult` |
| `computeLandedCosts(payload)` | `POST /api/v1/seller/landed-cost` | `LandedCostResult` |
| `analyzeDeadStock(payload)` | `POST /api/v1/seller/dead-stock` | `DeadStockResult` |
| `analyzeAdRoas(payload)` | `POST /api/v1/seller/ad-roas` | `AdRoasResult` |
| `cfoBrief(payload)` | `POST /api/v1/seller/cfo` | `CfoBriefResult` |
| `analyzeSubscriptions(req)` | `POST /api/v1/seller/subscriptions` | `SubscriptionMetricsReport` |
| `auditNexus(req)` | `POST /api/v1/seller/nexus` | `NexusAuditReport` |
| `reconcilePayouts(req)` | `POST /api/v1/seller/payouts` | `PayoutReconcileReport` |
| `auditChargebacks(req)` | `POST /api/v1/seller/chargebacks` | `ChargebackShieldReport` |
| `buildFinancialStatements(req)` | `POST /api/v1/seller/statements` | `FinancialStatementsReport` |
| `planWarehouseRebalance(req)` | `POST /api/v1/seller/rebalance` | `WarehouseRebalanceReport` |
| `auditArAging(req)` | `POST /api/v1/seller/ar-aging` | `ArAgingReport` |
| `auditPromoMargins(req)` | `POST /api/v1/seller/promo-audit` | `PromoAuditReport` |
| `analyzeBudgetVariance(req)` | `POST /api/v1/seller/budget-variance` | `BudgetVarianceReport` |
| `auditSuppliers(req)` | `POST /api/v1/seller/suppliers` | `SupplierScorecardReport` |
| `auditPayrollBurden(req)` | `POST /api/v1/seller/payroll` | `PayrollBurdenReport` |
| `auditShippingInvoices(req)` | `POST /api/v1/seller/shipping-audit` | `ShippingAuditReport` |
| `simulateCapTable(req)` | `POST /api/v1/seller/cap-table` | `CapTableResponse` |
| `consolidateIntercompany(req)` | `POST /api/v1/seller/intercompany` | `IntercompanyResponse` |
| `auditDebtCovenants(req)` | `POST /api/v1/seller/debt-covenants` | `DebtCovenantsResponse` |
| `runRevRecWaterfall(req)` | `POST /api/v1/seller/rev-rec` | `RevRecResponse` |
| `optimizeTreasurySweep(req)` | `POST /api/v1/seller/treasury-sweep` | `TreasurySweepResponse` |
| `auditInventoryCosting(req)` | `POST /api/v1/seller/inventory-costing` | `InventoryCostingResponse` |
| `computeTaxProvision(req)` | `POST /api/v1/seller/tax-provision` | `TaxProvisionResponse` |
| `generateBoardPack(req)` | `POST /api/v1/seller/board-pack` | `BoardPackResponse` |
| `auditLeases(req)` | `POST /api/v1/seller/lease-accounting` | `LeaseAccountingResponse` |
| `runValuation(req)` | `POST /api/v1/seller/valuation` | `ValuationResponse` |

Typed interfaces: `CloseBundle`, `KPIs`, `ReorderLine`, `ReplyItem`, `MoneyLeak`, `BriefingBundle`, `ScenariosResult`, `OperationsResult`, `AnalyzeResult`, `HealthResult`, `VerifyCloseResult`, `SimulateProfitResult`, `CloseHistoryResult`, `TaxCashReserveResult`, `SelectiveDisclosureResult`, `AccountingLedgerResult`, `CloseDiffResult`, `AuditPacketResult`, `AuditPacketZipResult`, `FxNormalizeResult`, `MarginSentinelResult`, `NotifyPayloadResult`, `FeeAuditRequest`, `FeeAuditResult`, `PortfolioConsolidationRequest`, `PortfolioConsolidationResult`, `CashRunwayRequest`, `CashRunwayResult`, `CohortLtvRequest`, `CohortLtvResult`, `TaxSeasonRequest`, `TaxSeasonResult`, `PricingOptimizerRequest`, `PricingOptimizerResult`, `LandedCostRequest`, `LandedCostResult`, `DeadStockRequest`, `DeadStockResult`, `AdRoasRequest`, `AdRoasResult`, `CfoBriefRequest`, `CfoBriefResult`, `SubscriptionMetricsRequest`, `DunningRecoveryItem`, `SubscriptionPlanBreakdown`, `SubscriptionMetricsReport`, `NexusAuditRequest`, `StateNexusRow`, `NexusRegistrationItem`, `NexusAuditReport`, `PayoutReconcileRequest`, `PayoutBatchResult`, `PayoutExceptionItem`, `PayoutProcessorSummary`, `PayoutReconcileReport`, `ChargebackAuditRequest`, `ChargebackRepresentmentItem`, `SkuDefectRow`, `CustomerRiskRow`, `ChargebackShieldReport`, `FinancialStatementsRequest`, `IncomeStatement`, `BalanceSheet`, `CashFlowStatement`, `FinancialRatios`, `FinancialStatementsReport`, `WarehouseRebalanceRequest`, `WarehouseTransferOrder`, `WarehouseNodeSummary`, `WarehouseRebalanceReport`, `ArAgingRequest`, `ArAgingBucket`, `ArAccountRiskRow`, `ArCollectionAction`, `ArAgingReport`, `PromoAuditRequest`, `PromoCodeAuditRow`, `PromoActionItem`, `PromoAuditReport`, `BudgetVarianceRequest`, `BudgetLineVariance`, `SkuPriceVolumeRow`, `BudgetVarianceReport`, `SupplierScorecardRequest`, `SupplierScoreRow`, `SupplierActionItem`, `SupplierScorecardReport`, `PayrollBurdenRequest`, `EmployeePayrollRow`, `PayrollBurdenReport`, `ShippingAuditRequest`, `ShippingClaimTicket`, `ShippingCarrierSummary`, `ShippingAuditReport`, `CapTableRequest`, `CapTableRoundTerms`, `CapTableHolderRow`, `CapTableConversionItem`, `CapTableExitPayoutRow`, `CapTableExitScenario`, `CapTableResponse`, `IntercompanyRequest`, `IntercompanyEntityRow`, `IntercompanyEliminationItem`, `IntercompanyMismatchItem`, `IntercompanyIncomeStatement`, `IntercompanyBalanceSheet`, `IntercompanyResponse`, `DebtCovenantsRequest`, `DebtPortfolioSummary`, `DebtFacilityRow`, `DebtCovenantResult`, `DebtRateShockScenario`, `DebtJournalEntry`, `DebtCovenantsResponse`, `RevRecRequest`, `RevRecPeriodSummary`, `RevRecContractRow`, `RevRecRollforwardRow`, `RevRecJournalEntry`, `RevRecResponse`, `TreasurySweepRequest`, `TreasuryPreSweepSummary`, `TreasuryPostSweepSummary`, `TreasuryAccountRow`, `TreasuryTransferRow`, `TreasuryJournalEntry`, `TreasurySweepResponse`, `InventoryCostingRequest`, `InventoryMethodTotals`, `InventorySkuBreakdown`, `InventoryJournalEntry`, `InventoryCostingResponse`, `TaxProvisionRequest`, `TaxProvisionM1Bridge`, `TaxProvisionSummary`, `TaxProvisionQuarterlyRow`, `TaxProvisionJournalEntry`, `TaxProvisionResponse`, `BoardPackRequest`, `BoardPackPillarCard`, `BoardPackResolution`, `BoardPackMerkleChain`, `BoardPackResponse`, `LeaseAccountingRequest`, `LeasePortfolioSummary`, `LeaseScheduleSummary`, `LeaseMaturityBucket`, `LeaseJournalEntry`, `LeaseAccountingResponse`, `ValuationRequest`, `ValuationWaccBreakdown`, `ValuationYearProjection`, `ValuationDcfSummary`, `ValuationFootballFieldRow`, `ValuationResponse` (plus typed request option interfaces and supporting sub-types for every method).

Close & sidecar types subpath:

```ts
import { ENDPOINTS, closeToCsv, repliesToTxt } from "@omni-one/sdk-ts/close";
import type {
  CloseBundle,
  LeaseAccountingRequest,
  LeaseAccountingResponse,
  ValuationRequest,
  ValuationResponse,
} from "@omni-one/sdk-ts/close";
```

## Reliability

- **Retry with backoff**: 3 tries on 429 / 408 / 5xx + network errors. Backoff 400ms → 800ms + jitter. Other 4xx fail fast with the server message.
- **Timeout**: per-attempt `AbortController` timeout (default 30s, `timeoutMs` option, per-call `RequestOptions.timeoutMs`). Surfaced as `OmniOneTimeoutError`.
- **Auth**: `apiKey` option (or per-call override) sends `X-API-Key` on every request.
- **Errors**: `OmniOneError` (`.status`, `.path`, `.attempts`), `OmniOneTimeoutError`, `OmniOneRateLimitError`.

## Citations (file:line passthrough)

Every `citation` / `citations` / `evidence` / `draft` / `po_draft` string passes through **verbatim** — never stripped, lowercased, or truncated. CSV helpers (`briefingToCsv`, `closeToCsv`, `reorderToCsv`, `repliesToTxt`) copy citations cell-for-cell so accountants can audit any dollar back to `file:line` (e.g. `inventory.csv:2`).

## ESM + CJS

Dual `exports` (`import` → `dist/esm`, `require` → `dist/cjs`). Build with `npm run build` (needs `typescript` dev dep). The source has no node-only imports, so bundlers + browsers work.

## Smoke test (no network)

```bash
node tests/run.mjs
# 425+ offline checks (no network): asserts method shapes, all 49 v4.1 endpoints,
# sidecar mock-HTTP roundtrips, exact 0c ASC 842 / IFRS 16 lease accounting proofs
# (liability zero-payoff, ROU zero-amortization, free-rent straight-line conservation,
# ASC 842-20-50-6 maturity footnote tie-out, ST/LT split, balanced CPA GL), institutional
# CAPM/WACC 5-year DCF & Comps valuation proofs (0c UFCF conservation, Gordon & Exit-Multiple
# EV conservation, EV-to-Equity bridge, strict 5x5 WACC x Growth monotonicity, Valuation
# Football Field), RFC-6962 Merkle roots, verbatim citations, and 429 retry / 400 fail-fast logic
```

See `tests/run.mjs` and `../../examples/sdk_ts_demo.mjs`.
