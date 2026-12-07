# 04 — Daily Operations, What-If Scenarios & Full Margin/Risk Playbook (v3.2)

> **Day 1 saves a refund and prevents a stockout. Day 7 locks in your supplier cost catalog and stops wasted ad spend. Day 30 turns your shop into a calm `$0` risk streak backed by unbroken cryptographic accounting and full compliance shields.**
> This handbook is your complete morning-to-month-end deterministic operating manual for **Omni-One v3.2** — **$0 default, 100% offline, zero LLM arithmetic.**

---

## Operational Cadence: Daily → Weekly → Monthly → Tax Season

```mermaid
flowchart TD
    subgraph DAILY["Daily: 2-Minute Morning Triage (08:00)"]
        D1["Auto-Watch Close (omni-one watch --remember)"] --> D2["P0 Replies ($102.75 Risk) + ORDER TODAY Stockouts"]
        D2 --> D3["Supplier PO Draft + What-If Stress Test (omni-one simulate)"]
        D3 --> D4["Persistent Done-List (omni-one done) + Tax Vault Transfer"]
    end

    subgraph WEEKLY["Weekly: Growth & Margin Defense (Monday 09:00)"]
        W1["Ad-Spend POAS Stop-Loss (omni-one ad-roas · 1.82x B/E ROAS)"]
        W2["SKU Pricing & Bundles (omni-one pricing) + Dead-Stock Ladder (omni-one dead-stock)"]
        W3["Landed-Cost Tariff Shield (omni-one landed-cost) + Fee Disputes (omni-one fee-audit)"]
        W4["Longitudinal Margin Sentinel (omni-one sentinel · MAD/IQR/OLS)"]
    end

    subgraph MONTHLY["Monthly: Recurring, Compliance & Payment Risk Shields"]
        M1["MRR/ARR Waterfall & Dunning (omni-one subscriptions)"]
        M2["51-Jurisdiction US Wayfair Nexus (omni-one nexus)"]
        M3["Multi-Processor Payout Reconciliation (omni-one payouts)"]
        M4["Visa VAMP / Mastercard ECP Chargeback Shield (omni-one chargebacks)"]
    end

    subgraph EXEC["Executive Synthesis & Tax-Season Audit Pack"]
        E1["10-Engine Autonomous CFO Brief (omni-one cfo --verify --html-out)"]
        E2["Zero-Network Digests (omni-one notify · Slack / Discord / Teams / Email)"]
        E3["1099-K Schedule C (omni-one tax-season) + 13-File CPA Audit Packet (.zip)"]
    end

    DAILY --> WEEKLY
    WEEKLY --> MONTHLY
    MONTHLY --> EXEC
    EXEC --> DAILY
```

---

## 1. Morning 2-Minute Triage & Zero-Friction Habit Automation

Every morning at 8:00 AM, open `morning_brief.html` (or `/close/` in [`web/close/index.html`](../../web/close/index.html)) and clear four deterministic queues top-down:

### A. Reorder Sheet (`ORDER TODAY` Stockouts) & Supplier PO Drafts
- **Stop silent stockout burn:** On the Golden Demo, **`Tote Bag Handmade`** sits at **`2.3 days` of stock left** (`2` on hand, `6` sold in 7d, burning `$14.34/day` once out of stock) citing `[inventory.csv:2]`.
- **Cash-constrained knapsack allocation:** Passing `--budget 60` allocates **`$40.00`** to `Tote Bag Handmade ×10`, retains `$20.00` cash, and protects **`$166.70`** in upcoming gross profit (**`4.17× ROI`**).
- **Ready-to-email Supplier PO (`po.txt`):** Pre-populated with SKU quantities, exact remembered unit costs (`invoice_today` → `cost_memory`), and verbatim `[file:line]` citations so you send to Acme Textiles in 30 seconds.

### B. Customer Reply Queue (Verbatim `[citations]`)
- **Rescue revenue in 2 hours:** Omni-One scans customer DMs, emails, and low-star reviews for late-delivery, damaged-item, and refund-risk language (`$102.75` at risk across 3 urgent messages on Golden Demo, citing `[instagram_dm.txt:1]`, `[reviews.csv:...]`).
- **2-Hour Complaint Rescue Rule:** Answering 70% of P0/P1 messages within 2 hours protects **`+$71.93`** immediately and prevents avoidable chargebacks and 1-star review spirals.

### C. Interactive What-If Scenario Simulator (`omni-one simulate` & Close PWA `🧪 What-If`)
Never guess before running a sale, hiking ad budgets, or negotiating supplier payment terms. Stress-test counterfactual scenarios directly over your real ledger:

| Founder Scenario Question | Exact Deterministic Command / Studio Tab | Verified Decision Guardrail |
|---|---|---|
| **Promo discount (`-15%` price) vs `+5%` lift** | `omni-one simulate --demo --price-lift -15 --elasticity -1.35` (or `+5`) | Quantifies exact contribution margin impact before launching a discount; default `+5%` lift + `-10%` COGS + `30%` direct shift + `50%` ship recovery boosts Golden Demo **`$169.09` (`61.7%`) → `$192.41` (`68.5%`)** (`+$23.32/period` · **`+$1,216/yr`**) |
| **Scaling ad spend (`+20%` budget)** | `omni-one ad-roas --demo --margin 55 --target-profit 15` | Blocks scaling any campaign below **`1.82×` Break-Even ROAS** (`POAS < 1.0`) and directs every incremental dollar strictly to `SCALE` winners |
| **Supplier delay or payout lag shock** | `omni-one runway --demo --terms NET0 --payout-lag 7` vs `--terms NET15` | Reveals exact cash-trough day (`-$173.40` on Day 3 under `NET0` → **`+$761.00`** under `NET15`, **`+$934.40`** working-capital relief) |
| **Bundle promo (`2-pack` / `3-pack`)** | `omni-one pricing --demo --target-margin 55` | Models shipping-amortized bundles (1 label + 1 fixed tx fee per pack: `-8%` 2-pack / `-12%` 3-pack) to lift net profit per order instead of discounting single units |

```bash
# Run the counterfactual What-If simulator + bounded knapsack reorder cap
omni-one simulate --demo \
  --price-lift 5 \
  --cogs-cut 10 \
  --shift-direct 30 \
  --ship-recover 50 \
  --budget 60

# Inspect all 12 built-in operational scenario detectors (stockouts, DMs, reviews, price mismatches, COGS spikes)
omni-one scenarios --demo
```

### D. Auto-Watch, Persistent Done-List & Longitudinal Memory (`watch`, `done`, `--remember`)
Automate the habit loop so Omni-One runs quietly in the background and never nags you twice about completed work:

```bash
# 1. Zero-effort inbox watcher (debounces partial downloads, skips unchanged folders, anti-loop guarded)
omni-one watch --folder ./data/inbox/my_shop --out ./close_today --shop "Maya's Handmade" --remember --debounce 1.5

# 2. Persistent lock-free Done-List (atomic JSON in data/checklists/<shop>.json — zero DuckDB contention)
omni-one checklist list --shop "Maya's Handmade"
omni-one done chk_reply_a1b2c3d4 --shop "Maya's Handmade" --note "Reshipped via USPS #9400..."

# 3. Longitudinal close history, unbroken VCP hash chain, $0-risk streak & supplier cost catalog
omni-one history --shop "Maya's Handmade" --limit 30
```

- **Smart Watcher Guardrails (`src/omni_one/packs/watcher.py`):** Debounces identical folder fingerprints (`--debounce`), skips `.tmp`/`.part`/`.crdownload`/`~$*`, refuses `--out` inside `--folder`, and blocks system roots or escaping symlinks.
- **Close Memory (`src/omni_one/packs/close_memory.py`):** Remembers invoice unit COGS across days (`source: cost_memory`), smooths noisy velocity via EWMA (`alpha = 0.35`), and auto-flags **`>= 5%` supplier cost drift** (`supplier_cost_drift`) citing both prior and new invoices.

---

## 2. Weekly Growth & Margin Defense Playbook (6 Deterministic Engines)

Every Monday morning (10 minutes), run the six pure-`Decimal` margin and capital defense engines ([ADR-0010](../adr/0010-exact-apportionment-and-zero-penny-drift.md)):

| Weekly Engine | Copy-Paste Command | Verified Demo Output & Mathematical Guarantee | Actionable Weekly Play |
|---|---|---|---|
| **1. Multi-Channel Ad-Spend POAS & Stop-Loss** | `omni-one ad-roas --demo` | `1.82×` B/E ROAS · `2.50×` Target ROAS · `1.193×` POAS · `$1,450.00` (`60.4%`) wasted spend · Hamilton zero-sum **`$970.00`** shift (`budget_conservation_verified: True`, `0c` drift) → **`+$3,169.89/7d` (`+$13,585.24/30d`)** lift | Pause `PAUSE_IMMEDIATELY` campaigns (`TikTok 0.495× POAS`, `Pinterest 0.660×`), cap `CAP_BUDGET` (`Meta 0.880×`), and redeploy freed cash into `SCALE` winners (`Klaviyo 4.400×`, `Google 1.925×`) citing `[ads_export.csv:line]` |
| **2. Unit-Economics SKU Pricing & Bundles** | `omni-one pricing --demo` | Daily profit `$23.60 → $24.31` (**`+$21.30/30d` · `+$259.15/yr`**) across 3 `RAISE_PRICE` SKUs (`Ceramic Mug`, `Print - Botanical`, `Knitted Scarf`) + 1 `HOLD_OPTIMAL` (`Tote Bag Handmade`) | Apply Lerner elasticity charm prices without crossing floor margin (`25%`), and launch shipping-amortized 2-pack (`-8%`) & 3-pack (`-12%`) bundles |
| **3. Dead-Stock Liquidation Markdown Ladder** | `omni-one dead-stock --demo` | 6 SKUs / 658 units · **`$7,204.00`** trapped (`$5,660.00` dead/slow) · **`$144.08/mo`** (`$1,728.96/yr`) carrying bleed · **`$9,725.97` cash freed + `$699.60` carrying avoided** (`capital_conservation_verified: True`) | Execute 5-tier markdown ladder guarded by directional `ROUND_CEILING` cash-positive floor (`$4.92`) starting with `DEAD_STOCK` SKUs (`[inventory.csv:line]`) |
| **4. Landed-Cost & HTS Tariff Stress Ladder** | `omni-one landed-cost --demo` | `SHIP-DEMO-042`: factory `$1,375.00` + shared `$830.00` + duty `$139.25` = **`$2,344.25`** (`+70.49%` hidden markup, `apportionment_verified: True`, `0c` residual) · **`1,413 bps`** margin illusion (`71.46%` naive → `57.33%` true) | Import `cost_catalog_patch` into `CloseMemory`, audit 8 HTS schedules, and pre-price `+10% / +25% / +50%` tariff shock scenarios (`+50%` → `$3,031.75` landed, `-1,002 bps`) |
| **5. Longitudinal Margin Sentinel** | `omni-one sentinel --demo` | 14 closes · **`CRITICAL (100/100)`** · True margin `61.70% → 54.89%` (`-6.81 pts`, Mod-Z `-27.02`) · **`$1,050.33/30d`** non-overlapping profit drag · `VCP CHAIN INTACT` | Catch silent COGS drift (`+4.40 pts`) and fee creep (`+2.27 pts`) weeks before month-end P&L via robust Median/MAD, Tukey IQR & OLS slopes ([ADR-0006](../adr/0006-robust-mad-iqr-margin-sentinel.md)) |
| **6. Marketplace Fee Schedule Auditor** | `omni-one fee-audit --demo --tickets` | `4/10` orders overcharged across Etsy (`+$22.80` offsite-ads surcharge) & Stripe (`+$6.60` cross-border FX) = `$29.40/d` → **`$882.00/30d` (`$10,731.00/yr`)** recovery | Submit the pre-generated copy-paste **Platform Fee Dispute Tickets** citing exact order rows (`[etsy_settlement.csv:4]`, `[stripe_payouts.csv:4]`) |

```bash
# Monday 10-minute margin & capital sweep (all offline, <1 second total)
omni-one ad-roas --demo --margin 55 --target-profit 15
omni-one pricing --demo --target-margin 55 --elasticity -1.35
omni-one dead-stock --demo --carrying-pct 2.0
omni-one landed-cost --demo --basis value
omni-one sentinel --demo
omni-one fee-audit --demo --tickets
```

---

## 3. Recurring Revenue, Compliance & Payment Risk Shields (v3.1 + v3.2)

Fast-growing shops don't fail from lack of sales — they get blindsided by silent subscription churn, retroactive state sales-tax audits, unreconciled payout holds, or card-network chargeback monitoring fines. Omni-One v3.2 deploys four deterministic shields:

### A. Subscription MRR/ARR Waterfall & Dunning Recovery (`omni-one subscriptions`)
Built for DTC subscribe-and-save clubs, replenishment boxes, and VIP memberships ([ADR-0012](../adr/0012-recurring-revenue-and-economic-nexus.md)):
- **Exact Conservation (`mrr_conservation_verified: True`, `0c` drift):** Reconciles `Starting MRR ($858.00) + New (+$88.00) + Expansion (+$120.00) + Reactivation (+$59.00) − Contraction (-$30.00) − Churned (-$29.00) = Ending MRR ($1,066.00)` (`+$208.00` net new · **`$12,792.00` ARR**).
- **Bounded Retention & Dunning Isolation:** Guarantees `0 <= GRR <= 100` and `GRR <= NRR` (**`113.99%` NRR · `93.12%` GRR · `4.53×` Quick Ratio · `$76.14` ARPU**) while isolating involuntary failed-card accounts into a dollar-ranked **`$237.00/mo` (`$2,844.00/yr` ARR) Dunning Recovery Queue** across 3 accounts.

### B. US 51-Jurisdiction Economic Sales-Tax Nexus (`omni-one nexus`)
Embeds a complete offline **50 US states + DC** statutory threshold registry under ***South Dakota v. Wayfair, Inc.*** ([ADR-0012](../adr/0012-recurring-revenue-and-economic-nexus.md)):
- **All 4 Statutory Regimes:** `SALES_ONLY` (`FL`, `WA`, `PA`, `CA`, `TX`, `CO`), `SALES_OR_TXNS` (`GA`, `IL`, `NC`, `NJ`, `VA`, `DC` — where 200 low-AOV orders trigger nexus before `$100k`), `SALES_AND_TXNS` (`NY`: `$500k` **and** `100` txns), and `NO_STATE_SALES_TAX` (5 NOMAD states: `AK`, `DE`, `MT`, `NH`, `OR`).
- **Verified Demo (`sales_conservation_verified: True`, `0c` residual):** Conserves **`$945,400.00`** across `2,126` orders; flags **`FL`** (`$118,450` / `118.5%`) & **`GA`** (`236` txns / `118.0%`) as **`TRIGGERED`** (`IMMEDIATE`), **`WA`** (`86.4%`) & **`PA`** (`82.2%`) as **`APPROACHING`** (`>= 80%`), and quantifies **`$14,791.68`** conservative back-tax exposure (`FL $8,016.84` + `GA $6,774.84`) for CPA/SALT handoff.

### C. Multi-Processor Payout & Bank-Settlement Reconciliation (`omni-one payouts`, v3.2)
Sales dashboards celebrate gross order volume, but bank accounts only care about settled cash. `src/omni_one/packs/payout_reconciler.py` (`schema_version: "payouts-1.0"`) closes the blind spot between order ledgers, payment processors, and bank clearing statements:
- **Exact Waterfall & Clearing Journal (`reconciliation_conservation_verified: True`, `0c` drift):** Reconciles `expected_net = gross − fees − refunds − chargebacks − reserve_hold + reserve_release + adjustments` across Shopify Payments, Stripe, PayPal, Square, Etsy, and Amazon, while emitting a penny-exact balanced clearing journal (`total_debits_cents == total_credits_cents`).
- **Verified Demo (`DISCREPANCY_FOUND`, `3/5` batches matched):** Conserves **`$22,770.00`** gross sales → **`$19,595.56`** expected payouts → **`$16,551.91`** bank deposited (**`-$3,043.65`** net variance), isolating **`$47.50`** short-paid (`PAY-PPL-003`), **`$3,180.40`** in-transit, **`$184.25`** unmatched deposits, and **`$410.00`** held rolling reserve — backed by a **`BALANCED ($23,164.25)`** clearing journal and verbatim `[payout:...]` / `[bank:...]` citations.

### D. Visa VAMP / Mastercard ECP Chargeback & Return-Fraud Defense (`omni-one chargebacks`, v3.2)
One unchecked spike in disputes can trigger card-network monitoring programs, rolling reserves, or merchant-account termination. The v3.2 Chargeback & Return-Fraud Shield (`schema_version: "chargeback-1.0"`) defends both compliance ratios and unit margin:
- **Exact Basis-Point Card-Network Thresholds:** Monitors monthly dispute ratios in exact integer basis points against **Visa Acquirer Monitoring Program (VAMP)** (**`65 bps` / `0.65%` `WATCH`** · **`90 bps` / `0.90%` `BREACH`**) and **Mastercard Excessive Chargeback Program (ECP)** (**`100 bps` / `1.00%` `BREACH`**) before network fines or reserve holds trigger.
- **Privacy-Safe Friendly-Fraud & Serial-Returner Detection (`pii_redacted: True`):** Replaces all raw buyer PII with salted SHA-256 tokens (`cust_<12-hex>`) while ranking high-risk repeat returners (`customer_risks`) and defect-heavy SKUs (`sku_defects`).
- **Exact Dollar Loss Conservation (`loss_conservation_verified: True`):** Conserves disputed principal, non-refundable dispute fees, lost COGS/shipping, and representment recovery to the exact cent, prioritizing evidence-grounded dossiers inside `representment_queue`.

```bash
# Monthly recurring-revenue, Wayfair nexus, payout clearing & chargeback defense sweep
omni-one subscriptions --demo --markdown
omni-one nexus --demo --markdown
omni-one payouts --demo --markdown
omni-one chargebacks --demo --markdown
```

---

## 4. Executive Synthesis, Zero-Network Digests & Month-End Close

### A. One-Command Autonomous 10-Engine CFO Decision Brief (`omni-one cfo`)
Instead of reading ten separate reports, compose **10 core deterministic engines** from a single anchor close into one globally ranked executive action plan sealed by an RFC-6962 **`cfo_brief_merkle_root`** ([ADR-0011](../adr/0011-quad-facade-sdk-and-cfo-orchestration.md)):

```bash
omni-one cfo --demo --verify --html-out ./cfo_brief.html
```

- **Verified Demo Snapshot:** `CFO Grade D (48/100)` across 5 transparent 20-pt pillars (`Cash Solvency 3/20`, `Margin Integrity 10/20`, `Fee Cleanliness 8/20`, `Ledger & Proof 20/20`, `Inventory Velocity 7/20`), **10 priority actions (`4 P0_TODAY`)** summing to **`$6,526.90/30d`** (`impact_conservation_verified: True`), **`VERIFIED 8/8`** cryptographic verification, balanced double-entry ledger, and a standalone strict-CSP **`cfo_brief.html`** board pack.
- Also available with 1 click inside the Daily Close PWA **CFO Studio (`#cfoStudio`)** and via MCP tool `cfo_brief` / resource `omni://shop/cfo-brief`.

### B. Zero-Network Team Digests (`omni-one notify`)
Build rich executive summaries in pure Python stdlib with **zero outbound HTTP calls** inside Omni-One — inspect the payload locally, then pipe to your own webhook or email client only when you decide:

```bash
omni-one notify --demo --channel slack   --include-sentinel --out ./slack_blocks.json
omni-one notify --demo --channel discord --include-sentinel --out ./discord_embed.json
omni-one notify --demo --channel teams   --include-sentinel --out ./teams_card.json
omni-one notify --demo --channel email   --html-only        --out ./daily_digest.html
```

### C. Month-End & Tax-Season Close Commands

```bash
# Day-over-day / month-over-month cryptographic Profit Variance Bridge (+$84.66, $0.00 residual, CHAIN_INTACT)
omni-one diff --demo --format markdown

# Privacy-safe customer retention cohorts & RFM/LTV (cust_<12-hex>, 58.33% repeat, 4.48x LTV:CAC, $787 win-back)
omni-one cohorts --demo --cac 18.0

# IRS Form 1099-K Box 1a ($104,832.97) -> Schedule C Line 31 ($42,886.00) + 4x 1040-ES (saves $24,296.89)
omni-one tax-season --demo --csv ./schedule_c_2026.csv

# Multi-shop cross-border rollup under hierarchical RFC-6962 portfolio_merkle_root (10/10 verify)
omni-one portfolio --demo --base USD --verify

# Self-verifying 13-file CPA/SBA Audit Packet + reproducible .zip + zero-dependency verify.py
omni-one audit-packet --demo --out ./audit_pkt --zip ./audit_pkt.zip
```

---

## 5. Three Real-World Operator Routines (v3.2)

### Persona 1 — Maya (Solo Handmade Maker · Etsy + Shopify + IG DMs)
- **Setup:** Uses Door 1 (**Daily Close PWA** in `⚡ Simple View`) on her laptop at 8:00 AM.
- **Daily & Weekly Routine (4 min):** Drops Etsy + Shopify CSVs, `instagram_dm.txt`, and invoice `.png` scans; sends 2 cited P0 replies; checks **Safe-to-Spend (`$86.82`)** before moving **`$42.27`** to her Tax Vault; runs **`▶ Run CFO Brief`** in `#cfoStudio` every Monday and clicks **`⬇ QuickBooks CSV`** once a week for her bookkeeper.
- **Impact:** Zero surprise quarterly tax bills; caught a `$4.00 → $4.60` canvas supplier hike on Day 14 and stopped `$22.80/day` in hidden Etsy offsite-ads overcharges.

### Persona 2 — Carlos (4-Person Omnichannel Brand · Shopify + Amazon + TikTok + Stripe + Subscriptions)
- **Setup:** Runs `omni-one watch --folder ~/ShopInbox --out ~/ShopClose --remember --budget 2500` alongside **Claude Desktop** wired via **MCP v3.2** (`omni-one mcp install --client claude`).
- **Daily & Weekly Routine (6 min):** Ops lead drops exports into `~/ShopInbox`; `morning_brief.html` updates in 1s and posts a Slack Block Kit summary (`omni-one notify`). Every Monday, Carlos runs `ad-roas`, `landed-cost`, `payouts`, and `chargebacks` — shifting `$970.00` out of negative-POAS TikTok/Pinterest ads (`+$13,585.24/30d` lift), verifying every Stripe/Shopify bank deposit, and keeping Visa VAMP / Mastercard ECP ratios well below monitoring limits.
- **Impact:** Eliminated GMV double-counting, caught a `1,413 bps` landed-cost margin illusion before Q4 tariffs, and recovered `$237.00/mo` in failed-card dunning MRR.

### Persona 3 — Priya (Fractional CFO Supporting 8 E-Commerce Brands)
- **Setup:** Each client exports a **13-file Audit Packet `.zip`** (`omni-one audit-packet`), `cfo_brief.html`, and monthly `nexus` + `payouts` + `tax-season` schedules.
- **Month-End Routine (2 min/client):** Drops each client's unzipped Audit Packet into Door 2 ([`web/accountant/index.html`](../../web/accountant/index.html)) offline to verify `packet_merkle_root`, double-entry GL parity, and `cfo_brief_merkle_root` (`VERIFIED 8/8`); reviews `FL`/`GA` Wayfair registration queues and `payouts` bank-clearing variances; consolidates multi-entity holdings via `omni-one portfolio --verify`.
- **Impact:** Cuts monthly multi-brand audit prep from 3 hours per client to 15 minutes with mathematical tamper resistance and zero SaaS seat fees.

---

← [03 — Proof Certificates, Self-Verifying Audit Packets & CPA Verification](./03-proof-certificates-and-cpa.md) | [Wiki Hub](./README.md) | **Next:** [05 — MCP AI Copilot Guide (Claude, Cursor, Windsurf & VS Code) →](./05-mcp-ai-copilot-guide.md)
