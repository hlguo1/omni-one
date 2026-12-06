# 01 — Shop Owner 60-Second Start Guide

> **No spreadsheets to fix. No API keys to connect. No monthly subscription.**
> Drop whatever messy CSVs, DMs, and invoice photos you already have, and close your entire shop in 5 minutes while your coffee brews.

![Omni-One 5-Minute Morning Close Flow](../assets/diagrams/01-morning-close-flow.svg)

---

## Option 1 — Guided 60-Second Setup (`omni-one onboard`)

If you have Python 3.10+ installed, run the guided setup wizard once:

```bash
pip install -r requirements-seller.txt && pip install -e .
omni-one onboard
```

What `omni-one onboard` does automatically:
1. Creates a clean local inbox folder for your shop (default `./data/inbox/<your-shop>`).
2. Runs your first deterministic close (using the built-in Golden Demo if you want a dry run first, or your own exports immediately).
3. Generates your complete close folder — including a single-file printable **`morning_brief.html`** you can open in any browser.
4. Prints your headline, top 3 actions, Safe-to-Spend cash, and next steps.

Want to test the Golden Demo in a single line first?

```bash
omni-one close --demo --out ./close_today
```

Expected headline (deterministic seed 42):
> `Profit $169.09 (61.7%) · $102.75 at risk in 3 angry messages · 1 reorder(s) TODAY · 0 leak(s) to plug`

---

## Option 2 — Zero-Code Browser Drag-and-Drop (Daily Close PWA)

Prefer clicking over terminals? Start the local server once (`omni-one serve --port 5003`) and open **`http://127.0.0.1:5003/close/`** (or start from the [Start Portal](../../web/index.html)):

1. **Switch to Simple View** (top bar button `⚡ Simple View`) if you want just the 5 everyday owner tabs (`Today`, `Reorder+PO`, `Replies`, `Leaks`, `Listings`). Toggle back to `📊 CFO View` anytime for `SKU P&L`, `What-If`, `Files`, and `VCP Proof`.
2. **Drop your raw shop files** into the upload dropzone — CSVs, DM `.txt` notes, and supplier invoice `.jpg`/`.png` photos all at once.
3. **Zero cloud retention:** Files post to your local `/api/v1/seller/close/upload` into an ephemeral temp folder that is wiped before the response returns.
4. **Read Today top-down:** Check your **Safe-to-Spend Cash & Tax Vault** strip, copy-paste your P0 customer replies, copy your supplier PO email, and click **⬇ CSV** for your bookkeeper.

---

## Exact 2-Click Export Cheat-Sheet

You never need to rename headers or merge spreadsheets. Omni-One's fuzzy parser recognizes exports from **10 channels** automatically and prevents GMV double-counting when Stripe/PayPal/Square settlement files accompany marketplace orders.

| Platform | Exact 2-Click Export Path | What Omni-One Extracts Automatically |
|---|---|---|
| **Shopify** | Admin → **Orders** → **Export** (CSV for Excel) | Orders, line items, discounts, shipping, payment fees |
| **Etsy** | **Shop Manager** → **Settings** → **Options** → **Download Data** → Order Items CSV | Gross sales, Etsy transaction + processing fees, SKU quantities |
| **Amazon** | **Seller Central** → **Reports** → **Payments** → **Date Range Reports** → CSV | Product sales, FBA/referral fees, shipping credits, refunds |
| **TikTok Shop** | **Seller Center** → **Orders** → **Manage Orders** → **Export** | Orders, affiliate/platform commissions, shipping subsidies |
| **Square** | **Dashboard** → **Transactions** → **Export** → Transactions CSV | POS/online orders, Square fees (2.6% + $0.10), payouts |
| **Stripe** | **Dashboard** → **Balance** → **Transactions** → **Export** | Settlement payouts & processing fees (auto-reconciled against orders) |
| **PayPal / eBay / Woo / Faire** | Standard Orders or Activity CSV export | Normalized into the same order + payout reconciliation ledger |
| **Instagram / Email DMs** | Copy urgent messages into any `.txt` file (e.g. `instagram_dm.txt`) | Flags late-delivery / damaged-item / refund-risk messages with `[file:line]` |
| **Supplier Invoice Photo** | Snap a clear phone photo (`.jpg` / `.png`) or save `.txt` invoice | Offline Tesseract OCR parses `<Product> <qty> x <unit_cost>` for real COGS |

> **Tip:** Drop an `inventory.csv` (even a simple 3-column sheet: `product, on_hand, supplier`) to unlock exact **days-of-supply** countdowns and automatic 14-day PO drafts.

---

## Reading `morning_brief.html` (Your 60-Second Coffee Read)

Every v2.1 close produces **`morning_brief.html`** inside your output folder (`./close_today/morning_brief.html`). It is a self-contained (<55 KB), zero-CDN, print-ready HTML briefing that opens instantly offline:

1. **Operating Health Gauge (0–100):** 5 clear pillars — Margin Health, Inventory Health, Customer Risk, Leak Hygiene, and Proof Integrity (`74/100 · Grade B` on Golden Demo).
2. **Safe-to-Spend Money Walk:** Shows Gross Sales (`$274.00`) → True Profit (`$169.09`) → Tax Vault (`-$42.27`) → Urgent Restock (`-$40.00`) → **Safe to Spend Today (`$86.82`)**.
3. **Do Today (Top 3 Priorities):** Ranked strictly by dollars at risk so you stop bleeding money before doing busywork.
4. **Copy-Paste Replies & One-Click Supplier PO:** Every draft cites the exact `[file:line]` evidence (e.g. `[instagram_dm.txt:1]`, `[inventory.csv:2]`).
5. **VCP Proof Stamp:** Compact SHA-256 receipt footer confirming `deterministic: true` and `llm_arithmetic: false`.

---

## Your 5-Minute Morning Timeline

```mermaid
flowchart LR
    S1["08:00 Drop Exports (30s)"] --> S2["08:01 Run Close (1s)"]
    S2 --> S3["08:02 Send 3 P0 Replies (90s)"]
    S3 --> S4["08:04 Email Supplier PO (60s)"]
    S4 --> S5["08:05 Check Safe-to-Spend & Done (30s)"]
```

| Minute | What You Do | Output / Dollars Protected |
|---|---|---|
| **08:00** | Drop yesterday's CSVs + invoice photo into your inbox folder or Close PWA | Zero column cleanup |
| **08:01** | Run `omni-one close` (or let `omni-one watch` auto-run it) | `morning_brief.html`, `close.csv`, `replies.txt`, `po.txt`, `proof.json` |
| **08:02** | Copy-paste the P0 reply drafts for angry / missing-tracking buyers | Protects `$102.75` in refund & 1-star review risk |
| **08:04** | Copy `po.txt` and email Acme Textiles for `Tote Bag Handmade ×10` | Protects `$166.70` in upcoming gross profit (`4.17× ROI`) |
| **08:05** | Transfer `$42.27` to your Tax Vault, mark items done (`omni-one done`) | Clean close logged to your hash chain |

---

**Next:** [02 — Why Your Bank Has Less Cash Than Your Sales Dashboard (Safe-to-Spend & Tax Vault) →](./02-money-and-tax-vault.md)
