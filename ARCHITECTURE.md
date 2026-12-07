# Omni-One Architecture (v3.4)

> **Reading guide (in the spirit of `matklad`'s `ARCHITECTURE.md`):** This document describes Omni-One's high-level mental model, load-bearing boundaries, non-negotiable invariants, and exact file locations — not class-by-class API docs. If you want to understand *why* the codebase is shaped the way it is and *where* to make a change in 60 seconds, start here.

---

## 1. Bird's-Eye Mental Model

**Omni-One is a local-first, zero-LLM-arithmetic, cryptographically verifiable operating system for small-shop finance and operations.**

Most analytics tools ingest messy exports into a cloud database, render charts, or ask an LLM to summarize CSVs (introducing silent floating-point drift, cloud PII exposure, and unverified hallucinations). Omni-One inverts that architecture around four load-bearing pillars:

1. **Zero-LLM Deterministic Financial Engine Core (`src/omni_one/core/`, `src/omni_one/packs/`):**
   Every dollar, margin, tax reserve, reorder quantity, variance bridge, and financial tie-out is computed deterministically in pure Python using exact `Decimal` integer minor units (`ROUND_HALF_UP`, respecting 0-decimal currencies like `JPY`) and exact `fractions.Fraction` Hamilton Largest-Remainder apportionment. A 4-layer pipeline (`<1 ms` ingestion → `<10 ms` statistical anomaly checks → `<100 ms` ML features & ranking → mock-by-default gated LLM with `98.8%` bypass and `$0.0` default budget) guarantees that **LLMs never perform arithmetic** ([`ADR-0001`](docs/adr/0001-zero-llm-arithmetic.md)) and every user-facing metric carries a verbatim `[file:line]` citation.
2. **RFC-6962 Verifiable Close Proofs — VCP v1 (`src/omni_one/core/proof.py`):**
   Every Daily Close seals four SHA-256 commitments (`inputs_root`, `evidence_root`, `close_digest`, `chain_hash`) using RFC-6962 domain-separated Merkle trees (`0x00` leaf / `0x01` internal node) and RFC-8785 JCS canonical JSON serialization, achieving bit-for-bit Python ↔ Browser Web Crypto / pure-JS FIPS 180-4 parity ([`ADR-0003`](docs/adr/0003-vcp-v1-rfc6962-rfc8785-parity.md)). Selective-disclosure proofs (`O(log N)`) let owners prove a single KPI (`kpi:true_profit`) to lenders or landlords without leaking buyer PII, DMs, or supplier costs, and self-verifying Audit Packet `.zip` bundles embed a zero-dependency stdlib `verify.py` ([`ADR-0005`](docs/adr/0005-self-verifying-audit-packets.md)).
3. **Quad-Facade Modular Architecture (`mcp_server.py`, `cli.py`, `api/ops.py`, `client.py`):**
   Every external interface is a **thin backward-compatible facade** (`52–224` LOC) delegating into a cohesive domain package (`mcp/`, `cli_commands/`, `api/routes/`, `sdk/`), paired with PEP 562 lazy top-level exports in `src/omni_one/__init__.py` ([`ADR-0008`](docs/adr/0008-modular-cli-and-mcp-facades.md), [`ADR-0009`](docs/adr/0009-triple-facade-api-modularization.md), [`ADR-0011`](docs/adr/0011-quad-facade-sdk-and-cfo-orchestration.md)). Importing `omni_one` stays around **`~16 ms`** (`< 0.25s` CI ceiling) without eagerly pulling FastAPI, DuckDB, pandas, or matplotlib.
4. **Zero-CDN Browser PWAs & Strict-CSP Artifacts (`web/`):**
   All interactive browser workbenches — **Daily Close & CFO Studio** (`/close/`), **Accountant Verifier & 3-Statement Lender Pack Studio** (`/accountant/`), and the **Interactive Showcase** (`/index.html`) — are zero-build, zero-CDN static apps (no external scripts, no Google Fonts, no decorative JPEG photography) that run offline and verify SHA-256 proofs locally in the browser.

---

## 2. System Data-Flow & Boundary Map

```mermaid
flowchart TD
    IN["Raw Shop Exports: 10 Channels, DMs, Invoices, Browser Uploads"]

    subgraph CORE["Deterministic Core and Cryptographic Kernel"]
        CONN["Omnichannel Connectors and 4-Layer Pipeline (connectors/, core/)"]
        ENG["Local Methodology Suite: Foundry, Ontology, Workshop, AIP, Governance (engine/)"]
        CLOSES["12 Domain Closes and Seller Core (packs/*_close.py, seller_os.py)"]
        SIDECARS["31 Pure Deterministic Sidecars and Orchestrators (packs/)"]
        VCP["VCP v1 Crypto Kernel: RFC-6962 Merkle and RFC-8785 JCS (core/proof.py)"]
        STORE["LocalStore: DuckDB WAL plus Lock-Free Atomic JSON Snapshots (infra/store.py)"]
    end

    subgraph FACADES["Quad-Facade Modular Surfaces"]
        MCP["MCP Facade (mcp_server.py -> mcp/)"]
        CLI["CLI Facade (cli.py -> cli_commands/)"]
        API["REST API Facade (api/ops.py -> api/routes/, api/fastapi_app.py)"]
        PYSDK["Python SDK Facade (client.py -> sdk/)"]
    end

    subgraph CLIENTS["Polyglot SDKs, Browser PWAs and Offline Auditors"]
        TSSDK["Hand-Crafted SDKs (@omni-one/sdk-ts, sdks/go/) and Generated Contract (sdks/gen/)"]
        CLOSE_PWA["/close/ Daily Close and CFO Studio PWA (web/close/)"]
        ACCT_PWA["/accountant/ VCP Verifier and 3-Statement Lender Pack PWA (web/accountant/)"]
        SHOWCASE["/index.html Flagship Interactive Showcase and Guide (web/)"]
        AUDIT["Self-Verifying Audit Packet ZIP and Standalone verify.py"]
    end

    IN --> CONN
    CONN --> ENG
    ENG --> CLOSES
    CLOSES --> VCP
    CLOSES --> SIDECARS
    SIDECARS --> VCP
    CLOSES --> STORE
    SIDECARS --> STORE

    VCP --> MCP
    VCP --> CLI
    VCP --> API
    VCP --> PYSDK
    SIDECARS --> MCP
    SIDECARS --> CLI
    SIDECARS --> API
    SIDECARS --> PYSDK

    API --> TSSDK
    API --> CLOSE_PWA
    API --> ACCT_PWA
    API --> SHOWCASE
    SIDECARS --> AUDIT
    VCP --> ACCT_PWA
```

---

## 3. Codebase Map ("Where to Find X")

### 3.1 Quad-Facade Entrypoints & Domain Packages

| Surface | Thin Public Facade | Cohesive Domain Package | Key Responsibilities & Contracts |
|---|---|---|---|
| **MCP Server** | [`src/omni_one/mcp_server.py`](src/omni_one/mcp_server.py) | `src/omni_one/mcp/` (`common.py`, `tools.py`, `resources.py`, `prompts.py`, `protocol.py`) | JSON-RPC 2.0 + legacy stdio protocol, strict JSON Schemas, concrete `omni://` resources & URI templates, grounded prompts (`ADR-0008`). |
| **CLI (`omni-one`)** | [`src/omni_one/cli.py`](src/omni_one/cli.py) | `src/omni_one/cli_commands/` (`common.py`, `core_ops.py`, `sidecars.py`, `mcp_cli.py`, `closes.py`) | Typer CLI (`~6.6 ms` cold import), lossless completion introspection, `version --json`, `doctor --json`, `mcp inspect` (`ADR-0008`). |
| **REST API** | [`src/omni_one/api/ops.py`](src/omni_one/api/ops.py) | `src/omni_one/api/routes/` (`meta.py`, `seller_sidecars.py`, `domain_closes.py`) + [`src/omni_one/api/fastapi_app.py`](src/omni_one/api/fastapi_app.py) | FastAPI app factory ([`src/omni_one/infra/fastapi_factory.py`](src/omni_one/infra/fastapi_factory.py)), singleton `COUNTERS` (`20`), `OPENAPI_TAGS` (`9`), `DOMAIN_CLOSES` (`12`), static PWA mounts (`ADR-0009`). |
| **Python SDK** | [`src/omni_one/client.py`](src/omni_one/client.py) | `src/omni_one/sdk/` (`transport.py`, `core_closes.py`, `finance_sidecars.py`, `ops_sidecars.py`) | Dual local-engine + HTTP client (`~6.0 ms` cold import, `0 # type: ignore`, PEP 561 [`src/omni_one/py.typed`](src/omni_one/py.typed)) (`ADR-0011`). |

### 3.2 Core Pipeline, VCP Cryptography, Storage & Security

| Subsystem | Exact Paths | What Lives Here |
|---|---|---|
| **Package Lazy Exports** | [`src/omni_one/__init__.py`](src/omni_one/__init__.py) | PEP 562 `__getattr__` lazy exports keeping cold `import omni_one` near `16 ms` (`< 0.25s`). |
| **4-Layer Pipeline** | [`src/omni_one/core/data_processing_pipeline.py`](src/omni_one/core/data_processing_pipeline.py), `layer_1_ingestion.py`, `layer_2_statistical.py`, `layer_3_ml_features.py`, `model_router.py`, `cost_ledger.py`, `evidence.py`, `types.py`, `eval_harness.py` | Deterministic ingest → stats → ML feature ranking → gated mock-by-default LLM with `$0.0` budget enforcement and `[file:line]` evidence tracking. |
| **VCP v1 Crypto Kernel** | [`src/omni_one/core/proof.py`](src/omni_one/core/proof.py) | RFC-8785 JCS `_jcs_normalize()`, RFC-6962 `hash_leaf(0x00)` / `hash_node(0x01)`, `merkle_root()`, `merkle_proof()`, `close_accounting_payload()`, `verify_close_bundle()`. |
| **Offline Vision & OCR** | [`src/omni_one/core/vision.py`](src/omni_one/core/vision.py) | Local Tesseract + OpenCV + Matplotlib photo-to-COGS extraction and chart rendering (zero external APIs). |
| **Local Methodology Suite** | `src/omni_one/engine/` (`foundry.py`, `ontology.py`, `workshop.py`, `aip.py`, `governance.py`, `apollo.py`, `gotham.py`) | Local-first Foundry dataset gates, typed Ontology twin, Workshop queues (from ontology objects only), AIP grounding evals, and hash-chained `AuditLog.verify()`. |
| **10-Channel Connectors** | `src/omni_one/connectors/` (`shopify.py`, `etsy.py`, `amazon.py`, `tiktok.py`, `ebay.py`, `woocommerce.py`, `square.py`, `faire.py`, `stripe.py`, `paypal.py`, `payouts.py`, `_common.py`) + [`src/omni_one/packs/omnichannel.py`](src/omni_one/packs/omnichannel.py) | Header-tolerant schema normalization, Stripe/PayPal GMV double-count prevention, and verbatim `[file:line]` citation tagging. |
| **LocalStore Persistence** | [`src/omni_one/infra/store.py`](src/omni_one/infra/store.py) | Embedded DuckDB (`./data/omni.duckdb` + WAL with transient lock retry/backoff) paired with lock-free crash-safe atomic JSON/JSONL snapshots (`mkstemp` → `fsync` → `os.replace` in `data/latest/<slug>/`, `data/checklists/<slug>.json`, `data/audit.jsonl`), automatically degrading to atomic JSON when DuckDB is locked or absent ([`ADR-0004`](docs/adr/0004-lock-free-atomic-snapshots.md)). |
| **Security & Middleware** | [`src/omni_one/infra/security.py`](src/omni_one/infra/security.py), [`src/omni_one/infra/middleware.py`](src/omni_one/infra/middleware.py) | `resolve_seller_folder()` path-traversal jail, `check_upload()` size/type/Pillow guard, thread-safe in-memory `RateLimiter`, `X-API-Key` / `Bearer` admin auth, request correlation IDs. |
| **Internationalization** | `src/omni_one/i18n/` (`en.py`, `es.py`, `zh.py`, `fr.py`, `de.py`, `channels.py`, `drafts.py`) | Localized Daily Close copy, customer reply drafts, and channel labels across 5 languages. |

### 3.3 Seller Core & All 12 Domain Closes (`DOMAIN_CLOSES == 12`)

Seller OS foundational modules live in `src/omni_one/packs/`: `seller_os.py` (core briefing & ingest), `seller_scenarios.py` (12 deterministic scenario detectors), `seller_parse.py`, `seller_export.py`, `unit_economics.py` (SKU P&L, knapsack reorder, counterfactual simulator), and `close_memory.py` (longitudinal history & supplier cost catalog).

All **12 domain closes** registered in [`src/omni_one/api/routes/meta.py`](src/omni_one/api/routes/meta.py) (`DOMAIN_CLOSES`) and [`src/omni_one/api/routes/domain_closes.py`](src/omni_one/api/routes/domain_closes.py):

| # | Domain Key | Route | Module Path | Focus |
|---|---|---|---|---|
| 1 | `seller` | `POST /api/v1/seller/close` | `src/omni_one/packs/seller_close.py` | Flagship Seller Daily Close + VCP v1 proof + playbooks |
| 2 | `pipeline` | `POST /api/v1/pipeline/close` | `src/omni_one/packs/pipeline_close.py` | 4-layer pipeline evidence, cost ledger & verdict bundle |
| 3 | `vision` | `POST /api/v1/vision/close` | `src/omni_one/packs/vision_close.py` | Receipt/invoice photo → OCR + COGS + evidence |
| 4 | `micro` | `POST /api/v1/micro/close` | `src/omni_one/packs/micro_close.py` | Micro-business daily ritual (`packs/_labs/micro_biz.py`) |
| 5 | `revenue` | `POST /api/v1/revenue/close` | `src/omni_one/packs/revops_close.py` | RevOps pipeline health & deal review (`packs/_labs/revenue_ops.py`) |
| 6 | `ops` | `POST /api/v1/ops/close` | `src/omni_one/packs/ops_close.py` | Full Foundry → Ontology → Workshop → AIP → Governance loop |
| 7 | `returns` | `POST /api/v1/returns/close` | `src/omni_one/packs/returns_close.py` | Refund leak detection & restock recovery |
| 8 | `cashflow` | `POST /api/v1/cashflow/close` | `src/omni_one/packs/cashflow_close.py` | Processor payouts & cashflow close |
| 9 | `reputation` | `POST /api/v1/reputation/close` | `src/omni_one/packs/reputation_close.py` | Review sentiment & prioritized customer reply queue |
| 10 | `forecast` | `POST /api/v1/forecast/close` | `src/omni_one/packs/forecast_close.py` | SKU demand velocity, stockout dates & PO forecast |
| 11 | `rollup` | `POST /api/v1/rollup/close` | `src/omni_one/packs/rollup_close.py` | Multi-shop portfolio ranking rollup |
| 12 | `auto` | `POST /api/v1/auto/close` | `src/omni_one/packs/auto_close.py` | Folder sniffer dispatching the right domain closes automatically |

### 3.4 All 31 Pure Deterministic Sidecars & Orchestrators (`src/omni_one/packs/`)

Every sidecar obeys **Pure-Sidecar Isolation** ([`ADR-0002`](docs/adr/0002-pure-sidecar-contract-stability.md)): read-only over caller inputs (zero mutation), zero LLM arithmetic, exact `Decimal` integer minor units ([`ADR-0010`](docs/adr/0010-exact-apportionment-and-zero-penny-drift.md)), and explicit mathematical conservation assertions.

| Category | # | Module (`src/omni_one/packs/`) | Primary Contract & Conservation Guarantee |
|---|---|---|---|
| **Executive & GAAP Reporting** | 1 | `cfo_orchestrator.py` | Composes 10 core engines into one ranked 30d CFO Action Plan, RFC-6962 `cfo_brief_merkle_root`, 8/8 `verify_cfo_brief()`, strict-CSP HTML |
| | 2 | `financial_statements.py` | GAAP 3-Statement Package (P&L, comparative BS, indirect ASC 230 CF) with 4-way exact-cent `0c` tie-out + strict-CSP HTML Lender Pack |
| | 3 | `accounting_ledger.py` | Balanced Double-Entry General Ledger (`total_debits_cents == total_credits_cents`), 9-account COA, QBO / Xero / Beancount |
| | 4 | `portfolio_consolidator.py` | Multi-shop 12-currency consolidation, profit-neutral symmetric intercompany eliminations & hierarchical `portfolio_merkle_root` |
| | 5 | `close_diff.py` | Exact `Decimal` Profit Variance Bridge (`bridge_residual_usd <= $0.01`), SKU movers & VCP `CHAIN_INTACT` audit |
| **Treasury, AR & Working Capital** | 6 | `cash_runway.py` | 1–365d working-capital runway (`conservation_verified`), 8-channel payout lags & `NET0`/`SPLIT_50_50`/`NET15`/`NET30` lift |
| | 7 | `payout_reconciler.py` | 7-processor payout ↔ bank settlement tie-out (`reconciliation_conservation_verified`, `0c` drift) + clearing GL (`1090` suspense) |
| | 8 | `tax_cash_reserve.py` | Sales/income tax escrow, IRS quarterly countdown, urgent restock reserve & Safe-to-Spend walk |
| | 9 | `ar_aging.py` *(v3.4)* | B2B wholesale AR aging (`CURRENT`..`DAYS_OVER_90`), DSO, ASC 326 CECL allowance (`ar_conservation_verified`, `allowance_conservation_verified`, `0c` drift), credit-hold shield & `collections_queue` |
| **Tax, Nexus & FX** | 10 | `tax_season.py` | IRS Form 1099-K Box 1a ↔ Schedule C bridge (`residual_cents == 0`), CP2000 audit & exact `divmod` 4-quarter Form 1040-ES |
| | 11 | `nexus_monitor.py` | 51-jurisdiction (`50 US states + DC`) *Wayfair* economic sales-tax nexus (`sales_conservation_verified`) & registration queue |
| | 12 | `fx_normalize.py` | 12-currency exact `Decimal` FX (incl. 0-decimal `JPY`), `0` minor-unit P&L residual & 5-point shock sensitivity |
| **Growth, Ads, Pricing & Promos** | 13 | `subscription_metrics.py` | Exact-cent MRR/ARR waterfall (`mrr_conservation_verified`), `0 <= GRR <= 100`, `GRR <= NRR`, Quick Ratio & dunning queue |
| | 14 | `ad_roas.py` | Break-Even ROAS, POAS, 4-tier stop-loss verdicts & Hamilton zero-sum budget reallocation (`budget_conservation_verified`) |
| | 15 | `pricing_optimizer.py` | Exact `Decimal` break-even/floor/target prices, Lerner charm pricing & shipping-amortized 2/3-pack bundles |
| | 16 | `cohort_ltv.py` | Zero-PII SHA-256 (`cust_<12hex>`, `pii_redacted: True`) retention cohorts, 6 RFM segments, LTV:CAC & win-back queue |
| | 17 | `promo_auditor.py` *(v3.4)* | Promo, coupon & multi-code stacking margin auditor with exact Hamilton apportionment (`discount_conservation_verified`, `profit_conservation_verified`, `0c` drift) & prioritized `action_queue` |
| **Risk, Fraud & Fee Defense** | 18 | `chargeback_shield.py` | Visa VAMP (`65/90/180 bps`) & Mastercard ECP (`100/180 bps`) defense, `loss_conservation_verified`, salted SHA-256 `pii_redacted: True` |
| | 19 | `fee_auditor.py` | 8-channel marketplace/payment fee schedule auditor (exact cents) + copy-paste Platform Fee Dispute Tickets |
| | 20 | `margin_sentinel.py` | Robust Median/MAD Modified Z-Score, Tukey IQR fences & OLS drift slopes across 6 detectors + VCP chain audit |
| **Supply Chain & Inventory** | 21 | `landed_cost.py` | Hamilton largest-remainder landed-cost apportionment (`apportionment_residual_cents == 0`), 8 HTS tariffs & `+10%/+25%/+50%` shield |
| | 22 | `dead_stock.py` | Exact-cent inventory aging (`capital_conservation_verified`), GMROI, carrying bleed & `ROUND_CEILING` 5-tier liquidation ladder |
| | 23 | `warehouse_rebalancer.py` | Multi-warehouse `Decimal.sqrt()` safety stock, `unit_conservation_verified` (`0` drift) & positive-ROI transfer gating |
| **Proof, Audit, Alerts & DX** | 24 | `audit_packet.py` | 13-file CPA/SBA packet, `packet_merkle_root`, bit-for-bit reproducible `.zip` & zero-dependency standalone `verify.py` |
| | 25 | `proof_card.py` | Zero-PII selective-disclosure `O(log N)` Merkle JSON + offline printable HTML certificate (`file://` FIPS 180-4 verify) |
| | 26 | `digest_html.py` | Single-file zero-CDN `morning_brief.html` with strict CSP and 3 inline SVGs |
| | 27 | `notify_formats.py` | Zero-network Slack Block Kit, Discord Embed, MS Teams Adaptive Card v1.4 & inline-CSS Email Digest formatters |
| | 28 | `action_checklist.py` | Lock-free persistent per-shop Done-List (`data/checklists/<slug>.json`) |
| | 29 | `watcher.py` | Debounced folder watcher & auto-close runner (anti-loop + partial-download guards) |
| | 30 | `mcp_install.py` | Fail-closed JSON merger & timestamped `.bak` creator for Claude Desktop / Cursor / Windsurf configs |
| | 31 | `shell_completion.py` | Zero-dependency dynamic `bash`/`zsh`/`fish` shell completion generator introspecting Typer |

### 3.5 Polyglot SDKs, Browser PWAs, Benchmarks & Proof Suites

| Area | Exact Paths | Contract & Notes |
|---|---|---|
| **TypeScript SDK (`@omni-one/sdk-ts`)** | `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts`, `sdks/ts/tests/run.mjs`, [`sdks/ts/package.json`](sdks/ts/package.json) | Zero-dependency `fetch` client (Node 18+ & browser) covering Seller Close + full deterministic sidecar parity with offline mock-fetch test suite. |
| **Go SDK** | `sdks/go/client.go`, `sdks/go/close.go`, `sdks/go/go.mod` | Stdlib `net/http` client + cron example (`sdks/go/example/`). |
| **Generated SDKs (`sdks/gen/` — READ-ONLY)** | [`sdks/gen/README.md`](sdks/gen/README.md), `sdks/gen/openapi_snapshot.json`, `sdks/gen/regen.py`, `sdks/gen/python/client_generated.py`, `sdks/gen/typescript/client_generated.ts`, `sdks/gen/go/client_generated.go` | **NEVER hand-edit `*_generated.*`.** `openapi_snapshot.json` (pinned v1.1.0, 18 core routes, 6 schemas) is the source of truth verified by `python3 sdks/gen/regen.py` (`REGEN PASS`). |
| **Zero-CDN Browser PWAs** | [`web/close/index.html`](web/close/index.html) (`app.js`, `tests_smoke.py`), [`web/accountant/index.html`](web/accountant/index.html) (`app.js`, `tests_smoke.py`), [`web/index.html`](web/index.html), [`web/guide/index.html`](web/guide/index.html), [`web/seller.html`](web/seller.html) | `/close/` CFO Studio, `/accountant/` VCP Verifier & GAAP 3-Statement Lender Pack Studio, `/index.html` Showcase. Zero external CDNs, zero Google Fonts, zero JPEG image assets, offline-capable. |
| **30-Engine Benchmarks** | [`benchmarks/bench_suite.py`](benchmarks/bench_suite.py), [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md) | Deterministic offline latency & throughput benchmark suite (`make bench` for `--quick`, `make bench-full` for full distributions) scaling to 30 deterministic engine workloads in v3.4. |
| **2,980+ Property Proof Suites & Tests** | `tests/unit/test_property_invariants.py`, `tests/unit/test_property_invariants_v2.py`, `tests/unit/test_property_invariants_v3.py`, `tests/unit/`, `tests/integration/`, `evals/` | Seedable randomized algebraic property proofs verifying conservation, zero penny drift, non-mutation, VCP Merkle parity, and `NaN`/`Inf` rejection (2,724+ in v3.3 → 2,980+ in v3.4), alongside unit, integration, and 80-shop corpus evaluations. |
| **Docs & Link Hygiene** | [`scripts/check_docs_links.py`](scripts/check_docs_links.py), [`docs/wiki/README.md`](docs/wiki/README.md), [`docs/wiki/06-architecture-and-sidecars.md`](docs/wiki/06-architecture-and-sidecars.md) | Zero-dependency internal Markdown link & asset validator enforced in CI and `make docs-check`. |

---

## 4. Non-Negotiable Platform Invariants

Any pull request that violates one of these invariants must be rejected or accompanied by an explicit, reviewed ADR superseding the prior decision:

| Invariant | Exact Contract | Enforcement Gate |
|---|---|---|
| **Golden Seed-42 KPIs** | `GMV == $274.00`, `fees == $16.71`, `shipping == $24.00`, `cogs == $64.20`, `true_profit == $169.09`, `margin_pct == 61.7%`, `money_at_risk_usd == $102.75` | `tests/unit/test_daily_close.py`, `tests/unit/test_contract_close.py`, CI golden KPI check |
| **Exact Integer Minor-Unit Math** | All financial calculations use `Decimal` integer minor units (`ROUND_HALF_UP`, 0-decimal `JPY`), exact `divmod` / `fractions.Fraction` Hamilton largest-remainder apportionment (`0` orphan pennies), and strictly reject `NaN`, `Inf`, and `bool` scalars | `tests/unit/test_property_invariants*.py`, [`ADR-0010`](docs/adr/0010-exact-apportionment-and-zero-penny-drift.md) |
| **Zero Input Mutation & Immutable Accounting Body** | Pure sidecars NEVER mutate caller dicts/lists; `close_accounting_payload(close)` hashes only the canonical accounting payload | `tests/unit/test_property_invariants*.py`, [`ADR-0002`](docs/adr/0002-pure-sidecar-contract-stability.md) |
| **Zero LLM Arithmetic & `$0.0` Default** | `SELLER_LLM=mock`, `SELLER_MAX_LLM_USD=0.0` by default; every financial number is computed in pure Python and carries a `[file:line]` citation | `src/omni_one/core/cost_ledger.py`, [`ADR-0001`](docs/adr/0001-zero-llm-arithmetic.md) |
| **Singleton API Metadata & Redirects** | `len(COUNTERS) == 20`, `len(OPENAPI_TAGS) == 9`, `len(DOMAIN_CLOSES) == 12`, `GET /health` returns `"version": "1.0.0"`, and `GET /` responds `307` → `/close/` | `tests/unit/test_api_close_contract.py`, `tests/unit/test_web_ui.py`, CI API probe |
| **Cold Import Budget** | `import omni_one` completes in `< 0.25s` (measured `~16 ms`) with zero `UserWarning` or `omni_one` `DeprecationWarning` | CI cold-import probe, `src/omni_one/__init__.py` PEP 562 lazy exports |
| **Static Hygiene & Zero Warnings** | `0` Ruff errors (`src tests scripts benchmarks`), `0` Mypy errors (`check_untyped_defs = true`, `src/omni_one` + `benchmarks/bench_suite.py`), `0` `omni_one` `DeprecationWarning`s, `0` broken relative Markdown links | `make verify` (`lint`, `typecheck`, `docs-check`, `test`) |
| **Zero-CDN & Pure-Vector UI Policy** | Zero external CDN scripts or fonts, strict CSP on generated HTML packs, `0` decorative JPEG image assets/references across `web/` and docs, and `0px` mobile horizontal overflow | `make pwa-smoke`, `tests/unit/test_web_ui.py` |
| **Read-Only Generated SDKs** | `sdks/gen/*_generated.*` are never hand-edited; `sdks/gen/openapi_snapshot.json` stays `REGEN PASS` across Python/TS/Go | `make sdk-check` (`python3 sdks/gen/regen.py`) |

---

## 5. Architecture Decision Records (ADRs)

All accepted design decisions are indexed in [`docs/adr/README.md`](docs/adr/README.md):

| ID | Decision |
|---|---|
| [`ADR-0001`](docs/adr/0001-zero-llm-arithmetic.md) | Zero-LLM Arithmetic & `$0.0` Default Budget Gate |
| [`ADR-0002`](docs/adr/0002-pure-sidecar-contract-stability.md) | Pure-Sidecar Isolation & Golden Contract Stability |
| [`ADR-0003`](docs/adr/0003-vcp-v1-rfc6962-rfc8785-parity.md) | VCP v1: RFC-6962 Merkle Trees, RFC-8785 JCS & Pure-JS FIPS 180-4 Parity |
| [`ADR-0004`](docs/adr/0004-lock-free-atomic-snapshots.md) | Lock-Free Atomic Snapshots & DuckDB Contention Isolation |
| [`ADR-0005`](docs/adr/0005-self-verifying-audit-packets.md) | Self-Verifying Audit Packets & Zero-Dependency Standalone `verify.py` |
| [`ADR-0006`](docs/adr/0006-robust-mad-iqr-margin-sentinel.md) | Robust MAD / IQR / OLS Margin Sentinel Over VCP Hash-Chained Closes |
| [`ADR-0007`](docs/adr/0007-portfolio-merkle-consolidation.md) | Hierarchical RFC-6962 Portfolio Merkle Consolidation, Minor-Unit FX Aggregation & Intercompany Elimination |
| [`ADR-0008`](docs/adr/0008-modular-cli-and-mcp-facades.md) | Modular Facade + Domain-Package Pattern for CLI & MCP Entrypoints |
| [`ADR-0009`](docs/adr/0009-triple-facade-api-modularization.md) | Triple-Facade Modular Architecture — REST API Route Decomposition |
| [`ADR-0010`](docs/adr/0010-exact-apportionment-and-zero-penny-drift.md) | Exact Integer-Minor-Unit Arithmetic & Hamilton Largest-Remainder Apportionment (Zero Penny Drift) |
| [`ADR-0011`](docs/adr/0011-quad-facade-sdk-and-cfo-orchestration.md) | Quad-Facade Python SDK Architecture & Autonomous CFO Brief Orchestration |
| [`ADR-0012`](docs/adr/0012-recurring-revenue-and-economic-nexus.md) | Deterministic Recurring Revenue (MRR Waterfall / Dunning) & 51-Jurisdiction US Economic Nexus Architecture |
| [`ADR-0013`](docs/adr/0013-payout-reconciliation-and-chargeback-shield.md) | Multi-Processor Payout Reconciliation & Visa VAMP / Mastercard ECP Chargeback Shield Architecture |
| [`ADR-0014`](docs/adr/0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md) | GAAP 3-Statement Financial Package Tie-Out & Multi-Warehouse Statistical Rebalancing Architecture |
| **ADR-0015** *(v3.4)* | B2B Wholesale AR Aging & Collections + Promo/Discount Margin Auditor — tracked in [`docs/adr/README.md`](docs/adr/README.md) |

---

## 6. Further Reading

- **How to contribute & Quad-Facade extension playbook:** [`CONTRIBUTING.md`](CONTRIBUTING.md)
- **Threat model, VCP guarantees, CSP & PII redaction:** [`SECURITY.md`](SECURITY.md)
- **Dual-audience deep dive into sidecars & internals:** [`docs/wiki/06-architecture-and-sidecars.md`](docs/wiki/06-architecture-and-sidecars.md)
- **Reproducible benchmark methodology & distributions:** [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md)
