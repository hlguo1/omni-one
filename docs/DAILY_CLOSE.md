# Daily Close — the 5-minute ritual your shop runs every morning

Sellers don't live in dashboards. They **close the day**: money in, angry customers answered,
shelves restocked, leaks plugged, accountant handed a file. Omni-One's Daily Close is that ritual
in one command — offline, free ($0), private, every number cited `file:line`.

```bash
omni-one close --folder /tmp/my_shop --out ./close_2026-10-11 --shop "Maya's Handmade"
# -> close.json + close.csv + reorder.csv + replies.txt + po.txt
```

## The morning routine (5 min)

| Min | You do | Close gives you |
|-----|--------|-----------------|
| 0–1 | Read the headline | `Profit $169.09 (61.7%) · $102.75 at risk in 3 angry messages · 1 reorder TODAY · 0 leaks` |
| 1–3 | Copy-paste replies | `replies.txt`: 3 drafts with customer name, issue, order citation — send in IG/Etsy/Amazon |
| 3–4 | Send the PO | `po.txt`: `Subject: Reorder — Acme Textiles: Tote x10 (2 left, 2.3d supply) [inventory.csv:2]` |
| 4–5 | File + fix | `close.csv` → accountant/sheets; fix 1 listing from `listing_fixes` |

## What it computes (deterministic, no LLM for numbers)

- **True profit, not GMV**: GMV − fees − shipping − COGS (COGS from supplier invoices via OCR/photo or CSV; per-unit catalog; 30% heuristic fallback). Golden demo: GMV $274.00 → profit **$169.09**.
- **Money at risk**: `unanswered complaints × AOV`. Each ignored "where is my order" ≈ one refund + one 1-star. Demo: 3 messages × $34.25 AOV ≈ **$102.75 at risk** — that number gets owners out of bed.
- **Reorder sheet**: `daily_velocity = sold_7d/7`, `days_left = on_hand/velocity`, `reorder_qty = ceil(velocity×14 − on_hand)`. Tote demo: 2 left, 6 sold/7d → **2.3d left → ORDER TODAY x10**. Urgency: `<3d ORDER TODAY`, `<5d this week`.
- **Reply drafts**: deterministic templates (no hallucination, no cost) grounded in `[file:line]`: apology + order pull + 2h fix promise + reship/refund choice. Review variant for public replies.
- **Money leaks with $**: fee creep (fees/GMV ≥12% → $ + channel comparison), shipping loss per order (≥20%), margin dip (<10%), COGS spike. Each with dollar + evidence.
- **Listing fixes**: LISTING_GAP (sales, zero reviews → UGC ask), REVIEW_CRISIS (public reply), PRICE_MISMATCH (align channels), WORST_SELLER (clearance).

## Inputs: your mess, as-is

Drop anything in the folder — parsers auto-detect, no renaming:
`shopify_orders.csv` / `etsy_settlement.csv` / `amazon_*.csv` (any headers), `inventory.csv`
(with `supplier` column kept), `reviews.csv`, `instagram_dm.txt` / `tiktok_dm.json`,
`supplier_invoice.jpg/png/pdf/txt` (Tesseract OCR + sidecar `.jpg.txt` dedup via content hash).

## Outputs: artifacts you already use

- `morning_brief.html` — standalone zero-CDN, print-ready Morning Brief with inline SVG Health Gauge, P&L-to-Safe-to-Spend Waterfall, SKU Quadrants, Tax & Cash Reserve Vault, copy-paste replies, and `mailto:` PO button
- `proof.json` — Verifiable Close Protocol (VCP v1) RFC-6962 SHA-256 Merkle receipt (verifiable offline via `omni-one verify` or `web/accountant/`)
- `sku_pnl.csv` — per-SKU true contribution margin, GMROI, and merchandising quadrant
- `close.csv` — accountant/sheets-ready KPIs + actions + leaks
- `reorder.csv` — supplier-ready: product, on_hand, days_left, qty_14d, supplier, citation
- `replies.txt` — copy-paste drafts + PO email in one printable file
- `po.txt` — send as-is to supplier
- `close.json` — everything, for API/MCP/automation

## Interfaces (v2.1)

```bash
omni-one onboard --demo --non-interactive             # 60s workspace + verified close + checklist
omni-one close --demo --out ./close_today --remember  # CLI Daily Close bundle + morning_brief.html
omni-one verify ./close_today --recompute             # offline VCP v1 SHA-256 verification
omni-one prove ./close_today --claim kpi:true_profit  # zero-PII selective-disclosure HTML cert
omni-one digest --demo --out ./morning_brief.html     # standalone HTML brief with Tax Vault
omni-one watch --folder /tmp/my_shop --out ./closes   # auto-close on debounced folder drops
omni-one checklist list && omni-one done <item_id>    # persistent Action Done-List
omni-one mcp install --client claude                  # Claude/Cursor/Windsurf MCP v2.1 (24 tools)

POST /api/v1/seller/close {"demo":true}               # API Daily Close
POST /api/v1/seller/tax-reserve {"demo":true}         # API Tax & Cash Reserve Vault
POST /api/v1/seller/prove {"claim_id":"kpi:true_profit","format":"html"}
GET  /api/v1/seller/digest.html?demo=true             # API Morning Brief HTML
GET  /api/v1/seller/close.csv?demo=true               # CSV download

from omni_one.client import OmniOneClient             # Python SDK (local or HTTP)
OmniOneClient.local().close(demo=True)["headline"]
```

## Habit loop (why thousands stick)

Day 1: `omni-one onboard` → folder drop → close bundle + Safe-to-Spend Tax Vault → 1 refund saved pays for the year ($0).
Day 7: supplier catalog + velocity learned, `omni-one done` tracks completed impact, `omni-one watch` closes new exports automatically.
Day 30: `money_at_risk → $0` streak + margin trend + offline-verifiable VCP proof certificates for lenders & CPAs.

See the full **[Omni-One v2.1 Visual Wiki](./wiki/README.md)**, `src/omni_one/packs/seller_close.py`,
`docs/VERIFIABLE_CLOSE_PROTOCOL.md`, `tests/unit/test_daily_close.py`, `examples/daily_close_demo.py`,
and `docs/SCENARIOS.md` (12 detectors feeding the close).

## Draft language (numbers never change)

```bash
omni-one close --demo --locale es --out ./close_today   # respuestas + PO en español
POST /api/v1/seller/close {"demo":true,"locale":"zh"}   # 中文草稿
```

`locale` ∈ `en es zh fr de` (see `src/omni_one/i18n/`). Only reply + PO drafts switch language;
KPIs, reorder math, leaks, citations, and Tax Vault math are identical across locales (contract-tested).
The Close PWA has a language dropdown; the CLI/API/MCP/SDK all accept `locale`.

---

## Accounting & Refund Conventions (v1 Canonical Rules)

Every channel and ingest path uses one uniform, deterministic set of accounting rules:

1. **Completed Orders (`kpis.orders`)**: Net completed orders where the grouped order (`(channel, normalized_order_id)`) has at least one positive sale event and net GMV after linked refunds exceeds `$0.005`. Fully refunded orders (`net_gmv <= $0.005`) are excluded uniformly across every channel (Shopify, Amazon, Etsy, PayPal, Stripe, WooCommerce, eBay, Square, TikTok, Faire); partially refunded orders (`net_gmv > $0.005`) remain counted as `1`.
2. **Tax-Excluded GMV (`kpis.gmv`)**: Sales tax (`Taxes`, `Sales Tax`, `Order Sales Tax`, `product sales tax`, etc.) is excluded from GMV across all channels when totals are tax-inclusive.
3. **Restock Shipping Convention**: Fully refunded orders contribute `$0.00` seller shipping cost across all channels.
4. **Amazon Rebates & Shipping Credits**: Promotional rebates (`Promotional rebate` / `Promotional rebates`) are subtracted from GMV. Buyer `Shipping credits` are excluded from net profit via matching `Shipping Services` label expense rows when present, or booked into `shipping` when no `Shipping Services` row exists.
5. **Website vs. Marketplace Separation**: Independent Stripe/PayPal/Square sales alongside marketplace CSVs count toward both `orders` and `gmv` unless the row explicitly references a marketplace order ID or originates from an explicit payout/settlement reconciliation file.
6. **Overlap Deduplication & COGS Provenance**: Duplicate exports are deduplicated across distinct files before summing money while preserving multi-line items within each file. Fuzzy/variant-base/ambiguous/unmatched COGS resolutions are surfaced via `cogs_match_type`, `cogs_fuzzy_matched`, `cogs_unmatched`, and `cogs_warning` on `sku_pnl` and `sku_summary["cogs_warnings"]`.
