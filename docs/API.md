# HTTP API Reference (Omni-One v2.1)

Base: `http://localhost:5003`. Interactive OpenAPI docs: `/api/docs`. Health: `/health`, `/readiness`, `/status`, `/ping`. Metrics: `/metrics` (20 Prometheus counters).
See the [Omni-One v2.1 Wiki](./wiki/README.md) and [CLI / API / SDK Reference](./wiki/07-cli-api-sdk-reference.md) for full request/response examples.

## Daily Close & v2.1 Sidecar Endpoints (`Seller OS`)

- `POST /api/v1/seller/close` — `{"demo": true}` or `{"folder": "/tmp/my_shop", "shop": "Maya's", "locale": "en", "cash_budget_usd": 60, "remember": true, "include_full_proof": true}` → full Daily Close bundle (KPIs, SKU P&L, reorder plan, replies, leaks, Health Score, Playbooks, VCP proof).
- `POST /api/v1/seller/close/upload` (multipart) — Zero-retention browser upload close (CSVs, DMs, reviews, invoice photos); ephemeral temp dir wiped before return.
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
- `GET /api/v1/openapi-tags` — Integrator catalog (9 tags, 12 closes, MCP v2.1 metadata: 24 tools, 6 resources, 4 prompts).
- `GET /api/v1/metrics` / `GET /api/v1/models` — Eval metrics & model catalog.
- Admin (`X-API-Key`/`Bearer`, fail closed): `GET /api/v1/admin/services`, `POST /api/v1/admin/clear-cache`.

All seller numbers cite `[file:line]`. Mock LLM by default (`SELLER_LLM=mock`, `$0`).
