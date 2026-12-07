# 02 — Money, True Profit, Tax Vault & Financial Defense Stack (v3.1)

> **GMV is vanity. True Profit is reality. Safe-to-Spend is survival.**
> Most shop owners get blindsided in April (IRS 1099-K & quarterly taxes), October (stockout cash crunch), or Q4 (vanity ROAS burning contribution margin, surprise tariff hikes, or uncollected state sales-tax nexus). Omni-One v3.1 pairs your daily Safe-to-Spend walk with an entire **exact-`Decimal` financial defense stack** — 100% deterministic, offline, `$0`, and zero LLM arithmetic.

![Safe-to-Spend Waterfall — Golden Demo Money Walk](../assets/diagrams/04-safe-to-spend-waterfall.svg)

---

## 1. The Two Cash Traps: Golden Demo P&L & Daily Tax Reserve Vault (`tax_reserve`)

### Trap 1: Confusing Sales (GMV) with True Profit
On the Golden Demo (seed `42`, 8 orders across Shopify & Etsy), your sales ticker flashes **$274.00**. Before a single penny belongs to you, three real costs come off the top:

| Line Item | Golden Demo Amount | % of GMV | Where Omni-One Gets It |
|---|---:|---:|---|
| **Gross Sales (GMV)** | **$274.00** | 100.0% | `[shopify_orders.csv]`, `[etsy_settlement.csv]` |
| − Platform & Payment Fees | −$16.71 | 6.1% | Exact fee columns (auto-benchmarked vs 8 channel schedules) |
| − Shipping Labels | −$24.00 | 8.8% | Exact shipping cost per order |
| − Supplier COGS | −$64.20 | 23.4% | Real invoice unit costs (`invoice_today` → `cost_memory` → 30% fallback) |
| **= True Profit** | **$169.09** | **61.7%** | Deterministic identity: `GMV − Fees − Shipping − COGS` |

### Trap 2: Confusing True Profit with Safe-to-Spend Cash
Even after earning **$169.09** in True Profit, spending all `$169.09` creates tomorrow's emergency. The pure `tax_cash_reserve.py` sidecar (`POST /api/v1/seller/tax-reserve`, MCP `tax_cash_reserve`) computes your exact daily reserve waterfall:

1. **Tax Vault Reserve (default 25% of profit, adjustable 0–60% + optional sales tax escrow):** Sets aside **$42.27** so quarterly IRS due dates (**Jan 15, Apr 15, Jun 15, Sep 15**) never hurt.
2. **Urgent Restock Reserve:** Your best seller (`Tote Bag Handmade`) has only **2.3 days of stock left**. Ordering 10 units at `$4.00`/unit requires **$40.00** today — protecting **$166.70** in gross profit (**4.17× ROI**).
3. **Safe to Spend Today:** `$169.09 − $42.27 − $40.00 = $86.82`.

> **Dispute Buffer Awareness:** `tax_cash_reserve.py` also computes `safe_after_risk_usd` by factoring in `money_at_risk_usd` (**`$102.75`** from 3 unanswered angry messages) plus any unmatched processor payouts — showing why replying within 2 hours literally unlocks working capital.

> *Disclaimer: Tax reserve, 1099-K, and economic nexus outputs are deterministic bookkeeping calculations from seller records and user-supplied rates for CPA/counsel review — not tax, legal, or accounting advice.*

Try your own numbers interactively offline inside [`web/guide/index.html`](../../web/guide/index.html) or adjust the **Tax Reserve %** live inside the Daily Close PWA ([`web/close/index.html`](../../web/close/index.html)).

---

## 2. SKU 2×2 Merchandising Matrix & What-If Profit Simulator (`omni-one simulate`)

Not every product deserves your cash. Omni-One computes per-SKU true contribution margin, **GMROI** (Gross Margin Return on Inventory Investment), working capital locked on shelves, and assigns every SKU a deterministic quadrant:

| Quadrant | Exact Deterministic Rule | What To Do Today | Golden Demo Example |
|---|---|---|---|
| **STOCKOUT_EMERGENCY** | `days_left < 3.0` and `units_sold > 0` | **Order today!** Every day out of stock burns `$14.34/day` | **Tote Bag Handmade** — `$100.02` profit (`71.4%`), `2.3d` left, `651.9×` GMROI |
| **STAR** | `margin_pct >= 45%` and `units_sold >= 3` | **Promote & bundle** — high margin, healthy stock | **Print - Botanical** (`55.3%`, `$24.89`) · **Ceramic Mug** (`46.1%`, `$20.30`) |
| **MARGIN_BLEEDER** | `true_profit < 0` or `margin_pct < 15%` | **Raise price, cut shipping subsidy, or renegotiate COGS** | Flagged automatically with dollar leak citation |
| **DEAD_STOCK** | `units_sold == 0` and `on_hand >= 5` | **Run clearance / bundle** with `omni-one dead-stock` | Shows exact `working_capital_tied_usd` & monthly carry bleed |
| **HEALTHY** | Positive margin, safe cover window | Maintain steady reorder cadence | **Knitted Scarf** — `$23.88` profit (`53.1%`), `55.9d` left |

**COGS Provenance Transparency:** Every SKU row explicitly declares how Omni-One knows its unit cost — `invoice_today` (`[supplier_invoice:line]`), `cost_memory` (remembered via `--remember`), or `heuristic_30pct` (labeled 30% fallback until an invoice is dropped).

### Counterfactual What-If Simulator (`omni-one simulate`)
Test price elasticity, factory negotiations, marketplace shift, and working-capital budget caps over your real ledger before changing a single listing:

```bash
omni-one simulate --demo \
  --price-lift 5 \
  --cogs-cut 10 \
  --shift-direct 30 \
  --ship-recover 50 \
  --budget 60
```

- **Baseline → Projected Profit (Golden Demo):** `$169.09` (`61.7%`) → **`$192.41`** (`68.5%`) = **`+$23.32/period`** (**`+$1,216/year`** run-rate).
- **2-Hour Complaint Rescue:** Answering 70% of at-risk buyers protects **`+$71.93`** immediately.
- **Bounded Knapsack Reorder (`--budget 60`):** Funds `Tote Bag Handmade ×10` (`$40.00` spent, `$20.00` cash retained, `$166.70` profit protected, **`4.17× ROI`**).

---

## 3. End-to-End Deterministic Financial Defense Stack (v3.1)

Every financial engine in Omni-One v3.1 runs in pure Python stdlib using exact `decimal.Decimal` integer minor units and exact rational `fractions.Fraction` apportionment ([ADR-0010](../adr/0010-exact-apportionment-and-zero-penny-drift.md)), guaranteeing **zero penny drift** and verbatim source citations.

```mermaid
flowchart LR
    CL["Daily Close + VCP Proof"] --> TAX["1099-K & 1040-ES (tax_season)"]
    CL --> FX["12-Currency FX (fx_normalize)"]
    CL --> RUN["Cash Runway (cash_runway)"]
    CL --> LC["Landed Cost & Tariffs (landed_cost)"]
    CL --> AD["Ad POAS Stop-Loss (ad_roas)"]
    CL --> SUB["MRR/ARR Waterfall (subscription_metrics)"]
    CL --> NEX["50-State Nexus (nexus_monitor)"]
    TAX --> CFO["Autonomous CFO Brief (cfo_orchestrator)"]
    RUN --> CFO
    LC --> CFO
```

---

## 4. IRS Form 1099-K ↔ Schedule C & 4-Quarter Form 1040-ES (`tax_season`)

Every January, marketplaces (Shopify, Etsy, Amazon, TikTok Shop, Stripe, PayPal) issue **Form 1099-K Box 1a** reporting *gross* payment volume — including sales tax collected, refunds, platform fees, and shipping labels before COGS. Filing raw 1099-K gross causes massive tax overpayment, while reporting net bank deposits on Schedule C Line 1 triggers automated IRS **CP2000** mismatch notices.

`src/omni_one/packs/tax_season.py` (`schema_version: "tax-season-1.0"`) closes this gap with exact integer-cent conservation:

```bash
omni-one tax-season --demo --csv ./schedule_c_2026.csv
omni-one tax-season --demo --form-1099k-gross 104832.97 --federal-rate 22 --state-rate 5 --markdown
```

| Metric (12-Close Tax Year 2026 Demo) | Exact Verified Value | Algebraic Guarantee |
|---|---:|---|
| **Form 1099-K Box 1a Gross Volume** | **`$104,832.97`** | `[tax:1099k:box_1a]` |
| **IRS Schedule C Line 31 Net Profit** | **`$42,886.00`** | `reconciliation_verified: True`, `residual_cents == 0` |
| **CP2000 Variance Audit** | `MATCHED` / `OVERREPORTED_1099K_REVIEW` / `UNDERREPORTED_1099K` | `$1.00` variance tolerance audit |
| **Reconciled Tax vs Naive 1099-K Tax** | **`$16,820.77`** vs `$41,117.66` | **Saves `$24,296.89`** (Schedule SE `15.3%` on `92.35%` + `22%` fed + `5%` state) |
| **4-Quarter Form 1040-ES Vouchers** | `Q1 $4,205.20` · `Q2/Q3/Q4 $4,205.19` | `sum(vouchers_cents) == total_estimated_tax_cents` (exact `divmod`) |
| **Tax Reserve Vault Gap** | `$5,382.65` gap (`68.0%` funded) | `[tax:vault:coverage]` + VCP `[vcp:close:<digest12>]` anchors |

Exports CPA-ready CSV directly via `--csv` (`schedule_c_to_csv()`). Available via `POST /api/v1/seller/tax-season` and MCP tool `tax_season` / resource `omni://shop/tax-season`.

---

## 5. 12-Currency Exact-`Decimal` FX Normalizer (`fx_normalize`)

Cross-border brands routinely sell in `EUR` or `GBP`, pay local shipping in `GBP`, and source inventory in `CNY` or `USD`. `src/omni_one/packs/fx_normalize.py` (`schema_version: "fx-1.0"`) converts uniform or mixed-component closes into any reporting currency with zero floating-point drift:

- **12 Supported ISO-4217 Currencies:** `USD`, `EUR`, `GBP`, `CAD`, `AUD`, **`JPY` (0 decimals)**, `CNY`, `CHF`, `MXN`, `SEK`, `NZD`, `SGD`.
- **Exact Minor-Unit Identity:** Guarantees `true_profit_minor == gmv_minor - fees_minor - shipping_minor - cogs_minor` (`0` minor-unit residual) in the target reporting currency using `ROUND_HALF_UP`.
- **5-Point FX Sensitivity Matrix:** Stress-tests non-base currency exposure across `-5%`, `-2%`, `0%`, `+2%`, and `+5%` shocks with verbatim `[fx:FROM->TO@RATE]` citations.

```bash
# Uniform conversion (USD -> EUR)
omni-one fx --demo --base EUR

# Mixed cross-border components (EUR sales/fees, GBP shipping, CNY supplier COGS -> EUR)
omni-one fx --demo --base EUR --components gmv=EUR,fees=EUR,shipping=GBP,cogs=CNY

# Zero-decimal JPY reporting with custom offline rate file
omni-one fx --demo --base JPY --rates-file ./fx_rates.json --markdown
```

Available via `POST /api/v1/seller/fx` and MCP tool `fx_normalize`.

---

## 6. Working-Capital Cash Runway & Supplier Terms Simulator (`cash_runway`)

A shop can be 61% profitable on paper and still bounce a supplier wire because marketplace payouts settle days after you pay for inventory. `src/omni_one/packs/cash_runway.py` (`schema_version: "runway-1.0"`) simulates day-by-day working-capital cash flow (`1..365` days) in exact integer cents:

- **Exact Per-Day Conservation (`conservation_verified: True`):** On every simulated day `d`, `opening_cents + inflows_cents - po_outflows_cents - bills_outflows_cents - tax_outflows_cents == closing_cents`.
- **8-Channel Payout Lag Defaults:** `paypal` / `square` (`1d`), `shopify` / `stripe` (`2d`), `etsy` / `ebay` (`3d`), `tiktok` (`7d`), `amazon` (`14d`).
- **Safe Owner Draw & Supplier Terms Sweep:** Computes exact `trough_balance_usd`, `trough_day`, `max_safe_owner_draw_today_usd` (keeping every day ≥ `safety_buffer_usd`), `[runway:day_N]` alerts (`SQUEEZE_RISK`, `SAFETY_BUFFER_BREACH`, `PO_TIMING_CONFLICT`, `PAYOUT_LAG_GAP`), and compares all 4 supplier payment terms automatically:

| Supplier Terms | Demo Trough Balance | Status | Working-Capital Relief vs `NET0` |
|---|---:|---|---:|
| **`NET0`** (100% upfront) | **`-$173.40`** | `SQUEEZE_RISK` | Baseline |
| **`SPLIT_50_50`** (50% now / 50% on delivery) | **`+$293.80`** | Buffer watch | **`+$467.20`** trough lift |
| **`NET15`** (due Day 15) | **`+$761.00`** | `COMFORTABLE` | **`+$934.40`** trough lift |
| **`NET30`** (due Day 30) | **`+$761.00`** | `COMFORTABLE` | **`+$934.40`** trough lift |

```bash
omni-one runway --demo
omni-one runway --demo --terms NET15 --payout-lag 7 --horizon 60 --markdown
```

Available via `POST /api/v1/seller/runway`, MCP tool `cash_runway` / resource `omni://shop/runway`, and interactively inside [`web/index.html`](../../web/index.html).

---

## 7. Landed-Cost & Customs/Tariff Margin Shield (`landed_cost`)

Factory unit price is rarely your real unit cost. Ocean/air freight, marine insurance, customs brokerage, packaging, 3PL receiving, and HTS import duties regularly hide 10–15 margin points. `src/omni_one/packs/landed_cost.py` (`schema_version: "landed-cost-1.0"`, [ADR-0010](../adr/0010-exact-apportionment-and-zero-penny-drift.md)) computes exact landed costs with **Hamilton Largest-Remainder Apportionment**:

- **Zero-Penny-Drift Apportionment (`apportionment_verified: True`, `apportionment_residual_cents == 0`):** Allocates shared inbound overhead across SKUs using exact `fractions.Fraction` quotas + largest-remainder tie-breaking across all 4 bases (`value`, `weight`, `units`, `volume`), guaranteeing `sum(allocated_shared_cents) == total_shared_cents`.
- **8 Built-In HTS Tariff Schedules:** `textiles` (`12.0%`), `ceramics` (`8.5%`), `leather_bags` (`16.0%`), `electronics` (`3.5%`), `prints_paper` (`0.0%`), `jewelry` (`5.5%`), `cosmetics` (`4.0%`), `general` (`6.5%`).
- **Verified Demo (`SHIP-DEMO-042`, 4 SKUs / 280 units):**
  - Factory `$1,375.00` + Shared Overhead `$830.00` + Customs Duty `$139.25` = **`$2,344.25`** true landed cost (**`+70.49%`** hidden markup, `0c` apportionment residual).
  - Exposes **`1,413 bps`** naive-vs-true margin illusion (**`71.46%`** naive → **`57.33%`** true landed margin).
  - Runs **`+10%` / `+25%` / `+50%` tariff shock stress tests** outputting exact margin-defending retail price targets.
  - Emits a ready-to-import `CloseMemory` `cost_catalog_patch` citing `[landed:<shipment_id>:<sku>]`.

```bash
omni-one landed-cost --demo
omni-one landed-cost --demo --basis weight --target-margin 50 --fee-rate 8.5 --markdown
```

Available via `POST /api/v1/seller/landed-cost` and MCP tool `landed_cost` / resource `omni://shop/landed-cost`.

---

## 8. Multi-Channel Ad-Spend POAS & Stop-Loss Reallocator (`ad_roas`)

A `2.0x` ROAS campaign looks "profitable" in an ad manager — until you subtract COGS, marketplace fees, and shipping. `src/omni_one/packs/ad_roas.py` (`schema_version: "ad-roas-1.0"`) evaluates paid acquisition strictly on **Profit on Ad Spend (`POAS`)** and true contribution margin across 7 channels (`meta`, `google`, `tiktok_ads`, `etsy_ads`, `pinterest`, `amazon_ppc`, `email_klaviyo`):

- **Exact Break-Even & Target Thresholds (at 55% contribution margin, 15% target profit):**
  - **Break-Even ROAS:** `1 / 0.55` = **`1.82x`** (below this, every ad dollar destroys cash).
  - **Target ROAS:** `1 / (0.55 − 0.15)` = **`2.50x`** (hits target net profit after ads).
  - **POAS Formula:** `POAS = (Attributed Revenue × Contribution Margin) / Ad Spend`. `POAS < 1.0` loses money; `POAS >= 1.0` generates net profit.
- **4-Tier Stop-Loss Verdicts:** `SCALE`, `OPTIMIZE`, `CAP_BUDGET`, `PAUSE_IMMEDIATELY`.
- **Hamilton Zero-Sum Budget Reallocation (`budget_conservation_verified: True`, 0¢ drift):** Shifts budget strictly from losing/capped campaigns into proven `SCALE` winners (`sum(shifts_in_cents) == sum(shifts_out_cents)`), or preserves 100% as cash if no profitable recipient exists.

| Golden Demo Metric (7d · 6 Channels) | Exact Verified Value |
|---|---:|
| Total Ad Spend → Attributed Revenue | `$2,400.00` → `$5,206.00` (`2.17x` ROAS) |
| Blended POAS & Net Profit After Ads | **`1.193x` POAS** · **`+$463.30`** net profit |
| Wasted Spend (`POAS < 1.0`) | `$1,450.00` (`60.4%` of spend) |
| Zero-Sum Reallocation (`2 PAUSE` + `1 CAP` → `2 SCALE`) | **`$970.00`** shifted (`budget_conservation_verified: True`) |
| **Projected Profit Lift** | **`+$3,169.89 / 7d`** → **`+$13,585.24 / 30d`** |

```bash
omni-one ad-roas --demo
omni-one ad-roas --demo --margin 60 --target-profit 15 --markdown
```

Every campaign verdict and reallocation line preserves verbatim `[ads_export.csv:line]` citations. Available via `POST /api/v1/seller/ad-roas` and MCP tool `ad_roas` / resource `omni://shop/ad-roas`.

---

## 9. New in v3.1 — Recurring Revenue & 51-Jurisdiction Economic Nexus Defense

Omni-One v3.1 adds two pure deterministic defense engines governed by [ADR-0012](../adr/0012-recurring-revenue-and-economic-nexus.md) for DTC subscribe-and-save brands, membership boxes, and multi-state US merchants:

### A. Subscription MRR/ARR Waterfall, NRR/GRR & Dunning Recovery (`subscription_metrics`)
Recurring-revenue stores (coffee clubs, skincare refills, craft subscription boxes, VIP memberships, and SaaS add-ons on Recharge/Skio/Stripe Billing) need institutional-grade recurring unit economics without float drift or a `$300/mo` BI fee. `src/omni_one/packs/subscription_metrics.py` (`schema_version: "subscriptions-1.0"`) computes the full waterfall in exact signed integer cents:

- **Exact MRR Conservation Identity (`mrr_conservation_verified: True`, `0c` drift):**
  $$\text{Starting MRR} + \text{New} + \text{Expansion} + \text{Reactivation} - \text{Contraction} - \text{Churned} = \text{Ending MRR}$$
  with $\text{ARR} = 12 \times \text{Ending MRR}$ and exact `Decimal` billing-cadence normalization (monthly, quarterly `/3`, annual `/12`).
- **Bounded Retention & Prioritized Dunning Queue:** Unconditionally enforces $0 \le \text{GRR} \le 100$ and $\text{GRR} \le \text{NRR}$, computes the **Quick Ratio** `(New + Expansion + Reactivation) / (Contraction + Churn)`, and isolates involuntary failed-payment accounts into a dollar-ranked **Dunning Recovery Queue** (`dunning_recovery_queue`) separate from voluntary churn.

| Subscription Demo Metric (`2026-11`, `HYPERGROWTH`) | Exact Verified Value | Invariant / Note |
|---|---:|---|
| Starting → Ending MRR (`+$208.00` net new) | `$858.00` → **`$1,066.00`** | `+$88` new `+$120` exp `+$59` react `-$30` contr `-$29` churn (`mrr_conservation_verified: True`) |
| Annualized Recurring Revenue (**ARR**) | **`$12,792.00`** | Exact `12 × ending_mrr_cents` |
| **NRR** · **GRR** · **Quick Ratio** · **ARPU** | **`113.99%`** · **`93.12%`** · **`4.53x`** · **`$76.14`** | `0 <= GRR <= 100` and `GRR <= NRR` |
| **Dunning Recovery Queue** (involuntary churn) | **`$237.00/mo`** (`$2,844.00/yr` ARR) | 3 past-due failed-payment accounts ranked by MRR at risk |

```bash
# Run deterministic MRR/ARR waterfall, NRR/GRR & dunning recovery demo
omni-one subscriptions --demo
omni-one subscriptions --demo --markdown
```

Available via `POST /api/v1/seller/subscriptions`, MCP tool `subscriptions` + resource `omni://shop/subscriptions`, Python `OmniOneClient`, TypeScript `@omni-one/sdk-ts` v3.1 (`client.analyzeSubscriptions()`), and the Daily Close PWA CFO Studio.

### B. US 51-Jurisdiction Economic Sales-Tax Nexus Monitor (`nexus_monitor`)
Under the US Supreme Court's landmark ***South Dakota v. Wayfair, Inc.*** (2018) ruling, remote US e-commerce sellers incur binding obligations to register, collect, and remit state sales tax the moment sales or order volume cross a state's economic nexus threshold — even with zero physical warehouses or employees. Uncollected back tax is audited 2–4 years later and assessed **directly out of seller net profit**.

`src/omni_one/packs/nexus_monitor.py` (`schema_version: "nexus-1.0"`) embeds a complete, offline **51-jurisdiction statutory threshold registry** (`50 US states + DC`) across all 4 statutory rule regimes:

- **`SALES_ONLY`:** Dollar threshold only (e.g., `CA`/`TX` `$500k`; `FL`/`WA`/`PA`/`CO` `$100k`).
- **`SALES_OR_TXNS`:** Dual disjunctive trigger (`$100,000 OR 200 transactions`, e.g., `GA`, `IL`, `MD`, `NC`, `NJ`, `VA`, `DC`) — where high-velocity, low-AOV shops cross `200` orders well before `$100k`.
- **`SALES_AND_TXNS`:** **`NY` (New York)** — uniquely requires **both** `$500,000` gross sales **and** `100` transactions.
- **`NO_STATE_SALES_TAX`:** 5 exempt jurisdictions (`AK`, `DE`, `MT`, `NH`, `OR`; `$0` statewide exposure, with Alaska ARSSTC local advisory).

| Nexus Demo Metric (`9/51` Active Jurisdictions) | Exact Verified Value | Algebraic / Compliance Guarantee |
|---|---:|---|
| Trailing Gross Sales & Order Volume | **`$945,400.00`** (`2,126` orders) | `sales_conservation_verified: True`, `sales_residual_cents == 0` |
| **`TRIGGERED` (`IMMEDIATE` Registration)** | **`FL`** (`$118,450` / `118.45%`) · **`GA`** (`236` txns / `118.0%`) | `GA` caught by 200-txn leg despite `$94,620` < `$100k`! |
| **`APPROACHING` (`PROACTIVE`, `>= 80%`)** | **`WA`** (`86.42%`, `$13,580` headroom) · **`PA`** | Early warning before retrospective liability starts |
| **Total Estimated Back-Tax Exposure** | **`$14,791.68`** (`FL $8,016.84` + `GA $6,774.84`) | Conservative state + avg-local rate, verbatim `[nexus:<ST>]` & order citations |

```bash
# Audit trailing 51-jurisdiction US economic sales-tax nexus status
omni-one nexus --demo
omni-one nexus --demo --markdown
```

Available via `POST /api/v1/seller/nexus`, MCP tool `nexus` + resource `omni://shop/nexus`, Python `OmniOneClient`, TypeScript `@omni-one/sdk-ts` v3.1 (`client.auditNexus()`), and the Daily Close PWA CFO Studio.

---

## 10. Complementary Profit & Capital Engines

Omni-One v3.1 also includes five additional pure-stdlib profit engines that feed straight into the **Autonomous CFO Decision Brief** (`omni-one cfo`):

| Engine | Command | Core Financial Question Answered |
|---|---|---|
| **Dead-Stock & Liquidation** | `omni-one dead-stock --demo` | Exact-cent inventory aging (`$7,204.00` trapped · `$144.08/mo` bleed) + 5-tier cash-positive clearance ladder guarded by `ROUND_CEILING` floor (`$4.92`) freeing `$9,725.97` cash + `$699.60` carrying avoided |
| **SKU Pricing & Bundles** | `omni-one pricing --demo` | Exact `Decimal` break-even/floor/target prices, Lerner elasticity charm prices (`+$21.30/30d` · `+$259.15/yr`), and shipping-amortized 2-pack (`-8%`) & 3-pack (`-12%`) bundles |
| **8-Channel Fee Auditor** | `omni-one fee-audit --demo --tickets` | Audits Shopify/Etsy/Amazon/Stripe/PayPal/Square/TikTok/eBay fees (`$29.40/d` · `$882/30d` · `$10,731/yr` recovery) + copy-paste Platform Fee Dispute Tickets |
| **Privacy-Safe Cohorts & LTV** | `omni-one cohorts --demo` | Zero-PII SHA-256 (`cust_<12-hex>`) monthly retention, `58.33%` repeat rate, `4.48x` LTV:CAC, 6 RFM segments & `$787.00` win-back queue |
| **Margin Sentinel Drift** | `omni-one sentinel --demo` | Robust Median/MAD Modified Z-Score, Tukey IQR & OLS drift across 6 detectors (`$1,050.33/30d` drag) + VCP hash-chain audit ([ADR-0006](../adr/0006-robust-mad-iqr-margin-sentinel.md)) |

---

← [01 — Shop Owner 60-Second Start](./01-owner-60-second-start.md) | [Wiki Hub](./README.md) | **Next:** [03 — Proof Certificates, Self-Verifying Audit Packets & CPA Verification →](./03-proof-certificates-and-cpa.md)
