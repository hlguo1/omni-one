# 01 — Shop Owner 3-Minute Quickstart & Daily Cockpit (v3.2)

> **No spreadsheets to fix. No API keys to connect. No monthly subscription.**
> Drop whatever messy CSVs, customer DMs, and supplier invoices you already have — and go from raw exports to **exact True Profit**, **Safe-to-Spend Cash**, a **10-Engine Autonomous CFO Brief**, and a **CPA-Ready Audit Packet** in 3 minutes while your coffee brews. **$0 default · 100% offline · zero LLM arithmetic.**

![Omni-One 5-Minute Morning Close Flow](../assets/diagrams/01-morning-close-flow.svg)

---

## Your 3-Minute Owner Journey (Raw CSVs → Verified CFO Brief & CPA Packet)

```mermaid
flowchart LR
    DROP["00:00 Drop Exports (CSVs, DMs & Invoice PNG)"] --> CLOSE["00:30 Deterministic Close ($274.00 GMV -> $169.09 True Profit)"]
    CLOSE --> SAFE["01:00 Safe-to-Spend ($86.82) + P0 Replies ($102.75)"]
    SAFE --> CFO["02:00 Autonomous CFO Brief ($6,526.90/30d · VERIFIED 8/8)"]
    CFO --> PACK["03:00 CPA Exports (QBO / Xero / Beancount / 13-File ZIP)"]
```

On the built-in **Golden Demo** (seed `42`, 8 orders across Shopify & Etsy), Omni-One cuts straight through dashboard vanity in under a second:

> `Profit $169.09 (61.7%) · $102.75 at risk in 3 angry messages · 1 reorder(s) TODAY · 0 leak(s) to plug`

| Step in the Money Walk | Golden Demo Amount | % of GMV | Plain-English Meaning |
|---|---:|---:|---|
| **Gross Sales (GMV)** | **$274.00** | 100.0% | What your storefront ticker flashes (`[shopify_orders.csv]`, `[etsy_settlement.csv]`) |
| − Platform & Payment Fees | −$16.71 | 6.1% | Exact marketplace & card processing fees (no Stripe/Shopify double-counting) |
| − Shipping Labels | −$24.00 | 8.8% | Exact carrier postage deducted per order |
| − Supplier COGS | −$64.20 | 23.4% | Real factory unit cost parsed from your supplier invoice (`$4.00/tote`, etc.) |
| **= True Profit** | **$169.09** | **61.7%** | Exact deterministic identity: `GMV − Fees − Shipping − COGS` |
| − Tax Vault Reserve (25%) | −$42.27 | 15.4% | Set aside automatically so quarterly IRS due dates never ambush you |
| − Urgent Restock Reserve | −$40.00 | 14.6% | `Tote Bag Handmade ×10` (`2.3d` stock left · protects `$166.70` profit · `4.17× ROI`) |
| **= Safe to Spend Today** | **$86.82** | **31.7%** | True owner-discretionary cash left after taxes and urgent restock |

---

## Pick Any of the 3 Zero-Setup Doors

Omni-One v3.2 gives founders, bookkeepers, and AI-copilot builders **three identical, zero-CDN doors** backed by the exact same deterministic Python `Decimal` math ([ADR-0001](../adr/0001-zero-llm-arithmetic.md), [ADR-0010](../adr/0010-exact-apportionment-and-zero-penny-drift.md)):

| Door | Best For | Zero-Setup Launch | What You Get Immediately |
|---|---|---|---|
| **Door 1 — Daily Close PWA (`/close/`)** | Founders who prefer clicking over terminals | `omni-one serve --port 5003` → open `/close/` ([`web/close/index.html`](../../web/close/index.html)) | Drag-and-drop close, `⚡ Simple View` / `📊 CFO View`, live **CFO Brief Studio (`#cfoStudio`)**, `omni-cfo-brief.html` + QBO/Xero/Beancount/ZIP exports |
| **Door 2 — Accountant Verifier PWA (`/accountant/`)** | CPAs, bookkeepers, lenders & landlords | Open [`web/accountant/index.html`](../../web/accountant/index.html) directly on `file://` (WiFi OFF) | Offline browser RFC-6962 **Audit-Packet Folder Verifier**, full P&L walk, 8-channel fee benchmarks, 6-step CPA checklist & print-to-PDF close pack |
| **Door 3 — Terminal & AI Copilot (`omni-one` CLI + MCP v3.2)** | Power operators, scripts & Claude/Cursor/Windsurf users | `omni-one onboard --demo --non-interactive` · `omni-one mcp install --client claude` | 1-command onboarding, full v3.2 CLI defense suite (`cfo`, `ad-roas`, `subscriptions`, `nexus`, `payouts`, `chargebacks`) & **MCP v3.2 (`44 tools · 23 URIs · 4 prompts`)** |

---

### Door 1 — Daily Close PWA (`/close/`) & Live Autonomous CFO Brief Studio

Prefer visual buttons over a terminal? Start the local server once (`omni-one serve --port 5003`) and open **`http://127.0.0.1:5003/close/`** (or launch from the [Start Portal](../../web/index.html) / offline [3-Minute Visual Guide](../../web/guide/index.html)):

1. **Drop Raw Shop Files (Zero Cloud Retention):** Drag your Shopify/Etsy/Amazon/TikTok CSVs, customer DM `.txt` notes, and supplier invoice `.png` scans straight into the upload dropzone. Files post locally to `/api/v1/seller/close/upload` into an ephemeral temp folder that is wiped before the response returns.
2. **Choose Your View:**
   - **`⚡ Simple View`** shows just the 5 everyday owner tabs (`Today`, `Reorder+PO`, `Replies`, `Leaks`, `Listings`) — zero jargon.
   - **`📊 CFO View`** unlocks `SKU P&L`, `What-If` counterfactual simulator, `Files`, and `VCP Proof`.
3. **Run the Live Autonomous CFO Decision Brief Studio (`#cfoStudio`):**
   - Click **`▶ Run CFO Brief`** (`POST /api/v1/seller/cfo`) to orchestrate **10 deterministic financial engines** in one click (~259 ms).
   - Inspect your **5-Pillar CFO Health Score** (`Cash Solvency`, `Margin Integrity`, `Fee Cleanliness`, `Ledger & Proof`, `Inventory Velocity`), your globally ranked **`$6,526.90/30d`** priority action list (`impact_conservation_verified: True`), and the cryptographic RFC-6962 `cfo_brief_merkle_root` stamped **`VERIFIED 8/8`**.
   - Click **`⬇ CFO Brief (.html)`** to download **`omni-cfo-brief.html`** — a self-contained, zero-CDN, strict-CSP executive board pack ready to email or print to PDF.
4. **1-Click Bookkeeper & CPA Exports:** Download penny-exact balanced double-entry journals (`$380.47 = $380.47`) via **`⬇ QuickBooks CSV`** (QBO), **`⬇ Xero CSV`**, **`⬇ Beancount (.beancount)`**, or click **`⬇ Audit Packet (.zip)`** for a bit-for-bit reproducible 13-file Self-Verifying CPA Audit Packet.

---

### Door 2 — Accountant Verifier PWA (`/accountant/`) — 100% Offline Audit

Your CPA, bookkeeper, or SBA lender does **not** need Python, a login, or an internet connection to audit your numbers. Send them your `audit_packet.zip` (or `disclosure_proof.json`) and open [`web/accountant/index.html`](../../web/accountant/index.html) straight from disk (`file://`) with WiFi switched off:

1. **Offline Browser RFC-6962 Audit-Packet Folder Verifier (Section 8c):** Drop an unzipped 13-file Audit Packet folder to recompute `packet_merkle_root`, every per-file SHA-256 hash, VCP `close_digest`, `disclosure_proof.json` Merkle inclusion, and double-entry `Debits == Credits` parity using Web Crypto SHA-256 (with an automatic built-in Pure-JS FIPS 180-4 fallback for Safari/Firefox).
2. **Instant P&L Walk & Fee Benchmarks:** Reviews your exact GMV → Fees → Shipping → COGS → True Profit walk alongside marketplace fee schedule benchmarks and warnings.
3. **6-Step Interactive CPA Reconciliation Checklist:** Ticks off month-end close checks (saved locally per close date) and prints a clean audit-ready PDF.

*Deep dive:* [03 — Proof Certificates, Self-Verifying Audit Packets & CPA Verification](./03-proof-certificates-and-cpa.md)

---

### Door 3 — Terminal & AI Copilot (`omni-one` CLI + MCP v3.2)

If you have Python 3.10+ installed, install once and complete onboarding in a single non-interactive command:

```bash
pip install -r requirements-seller.txt && pip install -e .

# 1-command onboarding: workspace config, verified first close (recompute=True),
# morning_brief.html, Safe-to-Spend Tax Vault & persistent checklist sync
omni-one onboard --demo --non-interactive
```

Run any of the flagship **Omni-One v3.2** deterministic engines in one line — zero API keys, zero network calls:

```bash
# 1. Unified 10-Engine Autonomous CFO Decision Brief + RFC-6962 8/8 verify + board-pack HTML
omni-one cfo --demo --verify --html-out ./cfo_brief.html

# 2. Multi-Channel Ad-Spend POAS & Stop-Loss (1.82x B/E ROAS · $970 shift -> +$13,585.24/30d)
omni-one ad-roas --demo

# 3. Recurring Revenue MRR/ARR Waterfall & Dunning Queue ($1,066 MRR · 113.99% NRR · 4.53x Quick Ratio)
omni-one subscriptions --demo

# 4. US 51-Jurisdiction Economic Sales-Tax Nexus Monitor (Wayfair thresholds · $14,791.68 est. exposure)
omni-one nexus --demo

# 5. v3.2 Multi-Processor Payout & Bank-Settlement Reconciliation ($22,770 gross -> $19,595.56 expected -> $16,551.91 bank · 0c drift)
omni-one payouts --demo

# 6. v3.2 Visa VAMP (0.65%/0.90%) & Mastercard ECP (1.00%) Chargeback Shield (pii_redacted · loss_conservation_verified)
omni-one chargebacks --demo
```

#### Wire Your AI Copilot in 10 Seconds (MCP v3.2: `44 tools · 23 URIs · 4 grounded prompts`)

Give **Claude Desktop**, **Claude Code**, **Cursor**, **Windsurf**, or **VS Code Copilot** direct read/verify access to every Omni-One v3.2 deterministic engine — while enforcing **Zero LLM Arithmetic** (`SELLER_MAX_LLM_USD=0.0`):

```bash
# Preview exact config diff (zero disk writes), then install with automatic timestamped .bak backup
omni-one mcp install --client claude --dry-run
omni-one mcp install --client claude        # or: claude-code | cursor | windsurf | print

# Run the in-process JSON-RPC 2.0 self-test (verifies 44 tools, 23 URIs, 4 grounded prompts)
omni-one mcp inspect
```

*Full setup & copy-paste operator prompts:* [05 — MCP AI Copilot Guide](./05-mcp-ai-copilot-guide.md)

---

## Exact 2-Click Export Cheat-Sheet (10 Sales Channels + Invoices + Ops)

You never need to rename headers or merge spreadsheets. Omni-One's fuzzy ingestion layer recognizes exports from **10 channels** automatically and prevents GMV double-counting when Stripe/PayPal/Square settlement files accompany marketplace orders:

| Platform / Source | Exact 2-Click Export Path | What Omni-One Extracts Automatically |
|---|---|---|
| **Shopify** | Admin → **Orders** → **Export** (CSV for Excel) | Orders, line items, discounts, shipping, payment fees |
| **Etsy** | **Shop Manager** → **Settings** → **Options** → **Download Data** → Order Items CSV | Gross sales, Etsy transaction + processing + offsite-ads fees, SKU quantities |
| **Amazon** | **Seller Central** → **Reports** → **Payments** → **Date Range Reports** → CSV | Product sales, FBA/referral fees, shipping credits, refunds |
| **TikTok Shop** | **Seller Center** → **Orders** → **Manage Orders** → **Export** | Orders, affiliate/platform commissions, shipping subsidies |
| **Square** | **Dashboard** → **Transactions** → **Export** → Transactions CSV | POS/online orders, Square fees (`2.6% + $0.10`), payouts |
| **Stripe** | **Dashboard** → **Balance** → **Transactions** → **Export** | Settlement payouts, reserves, disputes & processing fees (auto-reconciled against orders) |
| **PayPal / eBay / Woo / Faire** | Standard Orders or Activity CSV export | Normalized into the same order + payout reconciliation ledger |
| **Instagram / Email DMs** | Paste urgent messages into any `.txt` file (e.g. `instagram_dm.txt`) | Flags late-delivery, damaged-item & refund-risk messages with exact `[file:line]` |
| **Supplier Invoice Scan** | Save a clear invoice scan (`.png`) or `.txt` invoice | Offline Tesseract OCR parses `<Product> <qty> x <unit_cost>` for real COGS & `>= 5%` drift alerts |
| **Inventory / Ads / Subs / Payouts** | Drop `inventory.csv`, `ads_export.csv`, or processor payout/dispute CSVs | Unlocks days-of-supply POs, POAS stop-loss, MRR waterfall, Wayfair nexus, payout & VAMP/ECP audits |

> **Pro Tip:** Even a minimal 3-column `inventory.csv` (`product, on_hand, supplier`) unlocks exact **days-of-supply** countdowns, **GMROI** quadrants, dead-stock liquidation ladders, and ready-to-email 14-day supplier PO drafts.

---

## Reading `morning_brief.html` & `omni-cfo-brief.html` (Your 60-Second Coffee Read)

Every close writes **`morning_brief.html`** (`<55 KB`, zero-CDN, print-ready), and `omni-one cfo --html-out` (or Door 1's **`⬇ CFO Brief (.html)`** button) emits **`omni-cfo-brief.html`** with strict CSP (`default-src 'none'; style-src 'unsafe-inline'; img-src data:;`):

1. **Operating Health Gauge & 5-Pillar CFO Score (`0–100`):** Daily Close scores 5 operational pillars (`74/100 · Grade B` on Golden Demo); the 10-engine CFO Brief scores 5 executive pillars (`Cash Solvency`, `Margin Integrity`, `Fee Cleanliness`, `Ledger & Proof`, `Inventory Velocity`).
2. **Safe-to-Spend Money Walk:** Gross Sales (`$274.00`) → True Profit (`$169.09`, `61.7%`) → Tax Vault (`-$42.27`) → Urgent Restock (`-$40.00`) → **Safe to Spend Today (`$86.82`)**.
3. **Ranked Priority Actions (Stop Bleeding First):** Sorted strictly by dollars at risk or 30-day profit lift (`$6,526.90/30d` conserved across 10 engines on demo), never vanity charts.
4. **Copy-Paste Replies & One-Click Supplier PO:** Every draft embeds verbatim `[file:line]` citations (e.g. `[instagram_dm.txt:1]`, `[inventory.csv:2]`).
5. **Cryptographic VCP & CFO Merkle Stamp:** Footer proving `deterministic: true`, `llm_arithmetic: false`, `VERIFIED 8/8`, and RFC-6962 `cfo_brief_merkle_root`.

---

## Your First 3-Minute Morning Checklist

| Clock | Action | Output / Dollars Protected |
|---|---|---|
| **00:00** | Drop yesterday's CSVs + DM notes + invoice scan into Door 1 (`/close/`) or inbox folder | Zero column cleanup, zero cloud retention |
| **00:30** | Run Daily Close (`omni-one close` or `omni-one watch`) | `morning_brief.html`, `close.csv`, `sku_pnl.csv`, `replies.txt`, `po.txt`, `proof.json` |
| **01:00** | Send the 3 P0 customer reply drafts + email `po.txt` for `Tote Bag Handmade ×10` | Protects **`$102.75`** refund/review risk + **`$166.70`** gross profit (`4.17× ROI`) |
| **02:00** | Click **`▶ Run CFO Brief`** in `#cfoStudio` (or `omni-one cfo --demo --verify`) | Ranked **`$6,526.90/30d`** action plan across 10 engines · **`VERIFIED 8/8`** |
| **03:00** | Move **`$42.27`** to Tax Vault, mark items done (`omni-one done`), export QBO/Xero/Audit ZIP | Clean close sealed to your VCP hash chain & ready for your CPA |

---

[Wiki Hub](./README.md) | **Next:** [02 — Money, True Profit, Tax Vault & Financial Defense Stack →](./02-money-and-tax-vault.md)
