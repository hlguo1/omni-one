# HTTP API Reference (Omni-One v2.3)

Base: `http://localhost:5003`. Interactive OpenAPI docs: `/api/docs`. Health: `/health`, `/readiness`, `/status`, `/ping`. Metrics: `/metrics` (20 Prometheus counters).
See the [Omni-One Wiki](./wiki/README.md), [CLI / API / SDK Reference](./wiki/07-cli-api-sdk-reference.md), [Performance Benchmarks](./BENCHMARKS.md), and [Architecture Decision Records](./adr/README.md) (`ADR-0001`..`ADR-0005`).

## Daily Close & v2.1–v2.3 Pure-Sidecar Endpoints (`Seller OS`)

- `POST /api/v1/seller/close` — `{"demo": true}` or `{"folder": "/tmp/my_shop", "shop": "Maya's", "locale": "en", "cash_budget_usd": 60, "remember": true, "include_full_proof": true}` → full Daily Close bundle (KPIs, SKU P&L, reorder plan, replies, leaks, Health Score, Playbooks, VCP proof).
- `POST /api/v1/seller/close/upload` (multipart) — Zero-retention browser upload close (CSVs, DMs, reviews, invoice photos); ephemeral temp dir wiped before return.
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
- `GET /api/v1/openapi-tags` — Integrator catalog (9 tags, 12 closes, modular MCP v2.3 metadata: **28 tools** incl. `audit_packet`, `fx_normalize`, `accounting_ledger` & `diff_closes`, **8 resource URIs** — 6 concrete incl. `omni://shop/audit-manifest` & `omni://shop/ledger` + 2 URI templates — and **4 grounded prompts**).
- `GET /api/v1/metrics` / `GET /api/v1/models` — Eval metrics & model catalog.
- Admin (`X-API-Key`/`Bearer`, fail closed): `GET /api/v1/admin/services`, `POST /api/v1/admin/clear-cache`.

All seller numbers cite `[file:line]`. Mock LLM by default (`SELLER_LLM=mock`, `$0`). Typed Python SDK (`OmniOneClient`, PEP 561 `py.typed`) provides local + HTTP parity across all endpoints (including `.audit_packet()`, `.verify_audit_packet()`, and `.fx_normalize()`).
