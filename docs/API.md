# HTTP API Reference (Omni-One v2.5)

Base: `http://localhost:5003`. Interactive OpenAPI docs: `/api/docs`. Health: `/health`, `/readiness`, `/status`, `/ping`. Metrics: `/metrics` (20 Prometheus counters).
See the [Omni-One Wiki](./wiki/README.md), [CLI / API / SDK Reference](./wiki/07-cli-api-sdk-reference.md), [Performance Benchmarks](./BENCHMARKS.md) (14 deterministic engines), and [Architecture Decision Records](./adr/README.md) (`ADR-0001`..`ADR-0007`).

## Daily Close & v2.1–v2.5 Pure-Sidecar Endpoints (`Seller OS`)

- `POST /api/v1/seller/close` — `{"demo": true}` or `{"folder": "/tmp/my_shop", "shop": "Maya's", "locale": "en", "cash_budget_usd": 60, "remember": true, "include_full_proof": true}` → full Daily Close bundle (KPIs, SKU P&L, reorder plan, replies, leaks, Health Score, Playbooks, VCP proof).
- `POST /api/v1/seller/close/upload` (multipart) — Zero-retention browser upload close (CSVs, DMs, reviews, invoice photos); ephemeral temp dir wiped before return.
- `POST /api/v1/seller/fee-audit` — **Marketplace & Payment Fee Schedule Auditor** (`schema_version: "fee-audit-1.0"`): accepts `{"demo": true}` or `{"folder": "/tmp/my_shop"}` or explicit `{"events": [...]}` / `{"close": {...}}` with optional `"schedules"` overrides, `"tolerance_usd"` (default `0.05`), `"tolerance_bps"` (default `25`), `"shop"`, `"period_days"`, and `"format": "json"|"markdown"|"terminal"`. Audits orders & settlements against published schedules for **8 channels** (`shopify`, `etsy`, `amazon`, `stripe`, `paypal`, `square`, `tiktok`, `ebay`) using exact `Decimal` integer-cent math, classifies root causes (`etsy_offsite_ads_surcharge`, `cross_border_or_fx_surcharge`, `category_or_weight_tier_misclassification`), quantifies 30-day & annualized recoverable leakage (`$29.40/day` · `$882.00/30d` · `$10,731.00/yr` on demo), and returns copy-paste `dispute_tickets` preserving verbatim `[file:line]` citations.
- `POST /api/v1/seller/portfolio` — **Multi-Shop Cross-Border Portfolio Consolidator** ([ADR-0007](./adr/0007-portfolio-merkle-consolidation.md), `schema_version: "portfolio-1.0"`): accepts `{"demo": true, "base_currency": "USD", "include_ledger": true}` or explicit `{"shops": [...], "base_currency": "USD"|"EUR"|"JPY"|..., "rates": {...}, "intercompany_eliminations": [...], "include_ledger": true, "verify": true}` with optional `"format": "json"|"markdown"|"terminal"`. Consolidates `N` shops across all 12 ISO currencies in exact minor units (`true_profit_minor == gmv_minor - fees_minor - shipping_minor - cogs_minor`), enforces profit-neutral symmetric intercompany eliminations (`net_profit_impact_minor == 0`), computes a canonical **Hierarchical RFC-6962 Portfolio Merkle Root** (`portfolio_merkle_root` + per-shop `O(log K)` inclusion proofs + 10-check verification), ranks shops (`SCALE_WINNER` / `CORE_PERFORMER` / `MARGIN_WATCH` / `CAPITAL_PROTECT`), and emits a balanced consolidated Double-Entry GL (QBO/Xero/Beancount).
- `POST /api/v1/seller/sentinel` — **Margin Sentinel Longitudinal Drift & Early-Warning Engine** ([ADR-0006](./adr/0006-robust-mad-iqr-margin-sentinel.md)): accepts `{"demo": true}` or `{"shop": "our shop", "min_history": 3}` or explicit `{"series": [...]}` / `{"history": [...]}` with optional `"format": "json"|"markdown"|"terminal"`. Runs non-parametric Median+MAD Modified Z-Score (`0.6745 * (x - median) / MAD`), Tukey IQR fences (`1.5×`/`3.0×`), and closed-form OLS trend slopes across **6 dollar-quantified detectors** (`margin_erosion`, `fee_rate_creep`, `shipping_ratio_spike`, `cogs_drift`, `gmv_velocity_drop`, `risk_exposure_surge`), emitting non-overlapping 30-day dollar drag estimates (`total_estimated_30d_impact_usd`), status (`HEALTHY|WATCH|ALERT|CRITICAL`), and VCP hash-chain integrity audit (`vcp_chain`).
- `POST /api/v1/seller/notify` — **Zero-Network Notification & Digest Formatters**: accepts `{"demo": true, "channel": "slack"|"discord"|"teams"|"email"}` or `{"close": {...}, "proof": {...}, "tax_reserve": {...}, "sentinel": {...}, "channel": "slack", "include_tax_reserve": true, "include_sentinel": false}`. Deterministically formats **Slack Block Kit**, **Discord Embeds**, **Microsoft Teams Adaptive Cards (v1.4)**, or **inline-CSS HTML/Text Email Digests** (`schema_version: "notify-1.0"`) with zero outbound network calls, XSS/mrkdwn escaping, verbatim `[file:line]` citations, and VCP `close_digest` / `evidence_root` footers.
- `POST /api/v1/seller/audit-packet` — **Self-Verifying CPA & SBA-Lender Audit Packet** ([ADR-0005](./adr/0005-self-verifying-audit-packets.md)): accepts `{"demo": true}` or `{"close": {...}, "proof": {...}}` with `"format": "json"|"zip"`, optional `"claim_id"` / `"disclosure_claim_id"` (default `"kpi:true_profit"`), `"income_tax_rate_pct"` (default `25.0`), `"shop"`, and `"include_zip_b64"`. Returns JSON manifest (13 files + RFC-6962 `packet_merkle_root` + VCP anchors) or a bit-for-bit reproducible binary `application/zip` (`2025-01-01 00:00:00` timestamps, `X-Packet-Merkle-Root` / `X-Packet-Zip-Sha256` headers) bundling an embedded zero-dependency standalone `verify.py`.
- `POST /api/v1/seller/fx` — **Multi-Currency FX Normalization**: accepts `{"demo": true}` or `{"close": {...}}` with `"base_currency"` (12 supported ISO currencies: `USD`, `EUR`, `GBP`, `CAD`, `AUD`, `JPY` [0 decimals], `CNY`, `CHF`, `MXN`, `SEK`, `NZD`, `SGD`), optional `"source_currency"`, `"component_currencies"` (e.g. `{"gmv":"EUR","fees":"EUR","shipping":"GBP","cogs":"CNY"}`), and offline `"rates"` overrides. Guarantees exact `Decimal` minor-unit P&L identity (`true_profit == gmv - fees - shipping - cogs`) and returns normalized KPIs, SKU P&L, cross-border exposure, and a 5-point FX sensitivity matrix (`-5%` to `+5%`).
- `POST /api/v1/seller/ledger` — **Balanced Double-Entry General Ledger**: accepts `{"demo": true}` or `{close, tax_reserve}` with `"format": "json"|"qbo"|"xero"|"beancount"` → penny-exact `Decimal` journal (`total_debits_cents == total_credits_cents`), 9-account Chart of Accounts (`1010..5200`), VCP `evidence_root` & `close_digest` anchor, and QuickBooks Online / Xero CSV / Beancount text output.
- `POST /api/v1/seller/diff` — **Cryptographic Close Diff**: accepts `{"demo": true}` or `{"close_a": {...}, "close_b": {...}}` with `"format": "json"|"markdown"|"text"` → exact `Decimal` Profit Variance Bridge (`bridge_residual_usd <= $0.01`), margin variance in bps, SKU profit/margin movers, newly urgent / resolved reorders, and VCP chain audit (`CHAIN_INTACT` / `CHAIN_BROKEN` / `UNLINKED`).
- `POST /api/v1/seller/verify` — Cryptographically verify `{close, proof}` or `{close_dir, folder, recompute}` under VCP v1.
- `POST /api/v1/seller/prove` — Issue a zero-PII selective-disclosure Merkle inclusion proof (`{"claim_id": "kpi:true_profit", "demo": true, "format": "json"|"html", "recipient": "Lender"}`) or list available claims (`{"list_claims": true}`).
- `GET` / `POST /api/v1/seller/digest.html` — Render zero-CDN, CSP-hardened Morning Brief HTML with inline SVG Health Gauge, P&L-to-Safe-to-Spend Waterfall, SKU Quadrants, Tax Vault, and VCP receipt.
- `POST /api/v1/seller/tax-reserve` — Compute deterministic Sales Tax Escrow, Quarterly Income Tax Reserve, next IRS due date, Urgent Restock Reserve, Dispute Buffer, and Safe-to-Spend cash.
- `GET` / `POST /api/v1/seller/checklist` — Persistent per-shop Action Done-List (`list`, `sync_from_close`, `mark_done`, `mark_open`, `clear`).
- `POST /api/v1/seller/simulate` — Counterfactual What-If profit simulator & cash-constrained reorder optimizer (works on `demo`, `folder`, or client-held `close`).
- `GET /api/v1/seller/history?shop=...&limit=30` — Longitudinal close journal, hash-chain continuity, margin trend, clean-close streak, and supplier cost catalog.
- `GET /api/v1/seller/close.csv?demo=true` / `GET /api/v1/seller/export.csv?demo=true` — Accountant CSV downloads.

## Seller OS & Vision

- `POST /api/v1/seller/briefing` — True profit, stockout risk, alerts, draft, chart.
- `POST /api/v1/seller/operations` — Full methodology loop (briefing → ontology → workshop → AIP → audit).
- `GET /api/v1/seller/scenarios` / `POST /api/v1/seller/scenarios/run` — 12-scenario registry & ranked idempotent decisions.
- `POST /api/v1/seller/photo` (multipart) — Supplier invoice/product photo → offline Tesseract OCR + COGS.
- `POST /api/v1/vision/analyze` (multipart) / `GET /api/v1/vision/demo` — Offline OCR + OpenCV chart detection.

## All 12 Close Bundles & Engine

- `POST /api/v1/{seller,pipeline,vision,micro,revenue,ops,returns,cashflow,reputation,forecast,rollup,auto}/close` — All 12 close bundles + AUTO folder sniffer.
- `POST /api/v1/analyze` `{"records": [...]}` — Raw 4-layer deterministic-first pipeline.
- `POST /api/v1/synthesize` — Gated LLM synthesis with semantic cache + citations.
- `GET /api/v1/openapi-tags` — Integrator catalog (9 tags, 12 closes, modular MCP v2.5 metadata: **32 tools** incl. `fee_audit`, `portfolio_consolidate`, `margin_sentinel`, `notify_payload`, `audit_packet`, `fx_normalize`, `accounting_ledger` & `diff_closes`, **11 resource URIs** — 9 concrete incl. `omni://shop/fee-audit`, `omni://portfolio/consolidated`, `omni://shop/sentinel`, `omni://shop/audit-manifest` & `omni://shop/ledger` + 2 URI templates — and **4 grounded prompts**).
- `GET /api/v1/metrics` / `GET /api/v1/models` — Eval metrics & model catalog.
- Admin (`X-API-Key`/`Bearer`, fail closed): `GET /api/v1/admin/services`, `POST /api/v1/admin/clear-cache`.

## Typed SDK Parity (Python `OmniOneClient` & TypeScript `@omni-one/sdk-ts` v2.5)

Both SDKs preserve verbatim `[file:line]` citations and cover all v2.0–v2.5 sidecars (**107** offline checks passing across **19** typed endpoints in [`sdks/ts/`](../sdks/ts/README.md)):

| Sidecar / Capability | REST Route | Python SDK (`src/omni_one/client.py`) | TypeScript SDK (`@omni-one/sdk-ts` v2.5) |
|---|---|---|---|
| VCP Verification | `POST /api/v1/seller/verify` | `client.verify_close(...)` | `client.verifyClose(...)` |
| What-If Simulator | `POST /api/v1/seller/simulate` | `client.simulate_profit(...)` | `client.simulateProfit(...)` |
| Close History & Chain | `GET /api/v1/seller/history` | `client.close_history(...)` | `client.closeHistory(...)` |
| Tax & Cash Reserve Vault | `POST /api/v1/seller/tax-reserve` | `client.tax_cash_reserve(...)` | `client.taxCashReserve(...)` |
| Selective-Disclosure Proof | `POST /api/v1/seller/prove` | `client.prove_claim(...)` | `client.proveClaim(...)` |
| Double-Entry GL (QBO/Xero/Beancount) | `POST /api/v1/seller/ledger` | `client.accounting_ledger(...)` | `client.accountingLedger(...)` |
| Cryptographic Close Diff | `POST /api/v1/seller/diff` | `client.diff_closes(...)` | `client.diffCloses(...)` |
| 13-File Audit Packet (JSON / `.zip`) | `POST /api/v1/seller/audit-packet` | `client.audit_packet(...)` / `.verify_audit_packet(...)` | `client.auditPacket(...)` / `.auditPacketZip(...)` |
| 12-Currency Exact Decimal FX | `POST /api/v1/seller/fx` | `client.fx_normalize(...)` | `client.fxNormalize(...)` |
| Margin Sentinel (MAD/IQR/OLS) | `POST /api/v1/seller/sentinel` | `client.margin_sentinel(...)` | `client.marginSentinel(...)` |
| Zero-Network Notification Digests | `POST /api/v1/seller/notify` | `client.notify_payload(...)` | `client.notifyPayload(...)` |
| **8-Channel Fee Schedule Auditor** | `POST /api/v1/seller/fee-audit` | `client.fee_audit(...)` | `client.auditFees(...)` |
| **Multi-Shop Portfolio Consolidator** | `POST /api/v1/seller/portfolio` | `client.consolidate_portfolio(...)` | `client.consolidatePortfolio(...)` |

All seller numbers cite `[file:line]`. Mock LLM by default (`SELLER_LLM=mock`, `$0`). Typed Python SDK (`OmniOneClient`, PEP 561 `py.typed`) provides local + HTTP parity across all endpoints.
