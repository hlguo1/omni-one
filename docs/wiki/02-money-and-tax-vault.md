# 02 — Why Your Bank Has Less Cash Than Your Sales Dashboard

> **GMV is vanity. True Profit is reality. Safe-to-Spend is survival.**
> Most shop owners get blindsided in April (quarterly taxes) or October (stockout cash crunch) because platform dashboards celebrate gross sales while hiding fees, shipping, COGS, tax escrow, and urgent restocks.

![Safe-to-Spend Waterfall — Golden Demo Money Walk](../assets/diagrams/04-safe-to-spend-waterfall.svg)

---

## The Two Cash Traps (and How Omni-One Solves Both)

### Trap 1: Confusing Sales (GMV) with True Profit
On the Golden Demo (seed 42, 8 orders across Shopify & Etsy), your sales ticker flashes **$274.00**. Before a single penny belongs to you, three real costs come off the top:

| Line Item | Golden Demo Amount | % of GMV | Where Omni-One Gets It |
|---|---:|---:|---|
| **Gross Sales (GMV)** | **$274.00** | 100.0% | `[shopify_orders.csv]`, `[etsy_settlement.csv]` |
| − Platform & Payment Fees | −$16.71 | 6.1% | Exact fee columns (auto-benchmarked vs 5 marketplaces) |
| − Shipping Labels | −$24.00 | 8.8% | Exact shipping cost per order |
| − Supplier COGS | −$64.20 | 23.4% | Real invoice unit costs (`invoice_today` → `cost_memory` → 30% fallback) |
| **= True Profit** | **$169.09** | **61.7%** | Deterministic identity: `GMV − Fees − Shipping − COGS` |

### Trap 2: Confusing True Profit with Safe-to-Spend Cash
Even after earning **$169.09** in True Profit, spending all `$169.09` creates tomorrow's emergency:
1. **Tax Vault Reserve (default 25% of profit, adjustable 0–60% + optional sales tax escrow):** Sets aside **$42.27** so quarterly IRS due dates (**Jan 15, Apr 15, Jun 15, Sep 15**) never hurt.
2. **Urgent Restock Reserve:** Your best seller (`Tote Bag Handmade`) has only **2.3 days of stock left**. Ordering 10 units at `$4.00`/unit requires **$40.00** today — protecting **$166.70** in gross profit (**4.17× ROI**).
3. **Safe to Spend Today:** `$169.09 − $42.27 − $40.00 = $86.82`.

> **Dispute Buffer Awareness:** Omni-One's `tax_cash_reserve.py` sidecar also computes `safe_after_risk_usd` by showing your `money_at_risk_usd` (`$102.75` from 3 unanswered angry messages) plus any unmatched processor payouts — reminding you why replying within 2 hours literally unlocks cash!

> *Note: Tax reserve estimates are deterministic calculations from user-supplied rates (`income_tax_rate_pct`, `sales_tax_rate_pct`) and are not tax or legal advice.*

Try your own numbers interactively offline inside [`web/guide/index.html`](../../web/guide/index.html) or adjust the **Tax Reserve %** live inside the Daily Close PWA (`Today` tab).

---

## SKU 2×2 Merchandising Quadrant Matrix

Not every product deserves your cash. Omni-One computes per-SKU true contribution margin, **GMROI** (Gross Margin Return on Inventory Investment), working capital locked on shelves, and assigns every product a clear action quadrant:

| Quadrant | Exact Deterministic Rule | What To Do Today | Golden Demo Example |
|---|---|---|---|
| **STOCKOUT_EMERGENCY** | `days_left < 3.0` and `units_sold > 0` | **Order today!** Every day out of stock burns `$14.34/day` | **Tote Bag Handmade** — `$100.02` profit (`71.4%`), `2.3d` left, `651.9×` GMROI |
| **STAR** | `margin_pct >= 45%` and `units_sold >= 3` | **Promote & bundle** — high margin, healthy stock | **Print - Botanical** (`55.3%`, `$24.89`) · **Ceramic Mug** (`46.1%`, `$20.30`) |
| **MARGIN_BLEEDER** | `true_profit < 0` or `margin_pct < 15%` | **Raise price, cut shipping subsidy, or renegotiate COGS** | Flagged automatically with dollar leak citation |
| **DEAD_STOCK** | `units_sold == 0` and `on_hand >= 5` | **Run clearance / bundle** with a STAR to unlock trapped cash | Shows exact `working_capital_tied_usd` locked on shelves |
| **HEALTHY** | Positive margin, safe cover window | Maintain steady reorder cadence | **Knitted Scarf** — `$23.88` profit (`53.1%`), `55.9d` left |

### COGS Provenance Transparency
Every SKU row tells you **how** Omni-One knows its cost — never silently guessing:
- `invoice_today` — parsed directly from today's supplier invoice (`.txt` or photo OCR), citing `[supplier_invoice:line]`
- `cost_memory` — remembered from a prior verified invoice via `--remember`
- `heuristic_30pct` — clearly labeled 30% fallback until you drop a supplier invoice

---

## Counterfactual What-If Profit Simulator (`omni-one simulate`)

Before changing prices, negotiating with factories, or shifting volume off high-fee marketplaces, test the exact math over your real order ledger — **100% deterministic, zero LLM arithmetic**:

```bash
omni-one simulate --demo \
  --price-lift 5 \
  --cogs-cut 10 \
  --shift-direct 30 \
  --ship-recover 50 \
  --budget 60
```

### Concrete Worked Example (Golden Demo, Seed 42)

| Lever | Setting | How the Deterministic Engine Computes It |
|---|---|---|
| **Price Adjustment** | `+5%` (`elasticity = -0.5`) | Raises unit price `+5%`, realistically models `-2.5%` demand elasticity (`volume_factor = 0.975`) |
| **Supplier COGS Cut** | `10%` | Applies `-10%` negotiation savings to exact per-SKU COGS (`$64.20` baseline) |
| **Channel Shift → Direct** | `30%` | Moves 30% of high-fee Etsy/Amazon GMV to Shopify Direct (`2.9% + $0.30`) |
| **Shipping Subsidy Recovery** | `50%` | Recovers half of absorbed shipping (`$24.00` baseline) via free-shipping thresholds |
| **Working-Capital Reorder Cap** | `--budget 60` | Runs a **bounded knapsack optimizer** maximizing protected gross profit per `$1` of cash spent |

Result on Golden Demo (`+5%` price, `-10%` COGS, `30%` shift to direct, `50%` shipping recovery):
- **Baseline Profit:** `$169.09` (`61.7%` margin)
- **Projected Profit:** **`$192.41`** (`68.5%` margin) → **`+$23.32/period`** (**`+$1,216/year`** run-rate!)
- **2-Hour Complaint Rescue:** Answering 70% of at-risk buyers protects **`+$71.93`** immediately.
- **Reorder Allocation (`$60` cap):** Fully funds `Tote Bag Handmade ×10` (`$40.00` spent, `$20.00` cash remaining, `$166.70` profit protected, **`4.17× ROI`**).

You can also slide all 4 levers live inside the Daily Close PWA (`🧪 What-If` tab) — it works both with the local API and 100% offline.

---

**Next:** [03 — Proof Certificates, Selective Disclosure & 60-Second CPA Verification →](./03-proof-certificates-and-cpa.md)
