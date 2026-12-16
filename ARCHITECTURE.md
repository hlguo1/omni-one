# Omni-One Architecture (v4.1)

> **Reading guide (in the spirit of `matklad`'s `ARCHITECTURE.md`):** This document describes Omni-One's high-level mental model, load-bearing boundaries, non-negotiable invariants, and exact file locations — not class-by-class API docs. For the complete per-engine module/schema/route matrix, see [`docs/ENGINES.md`](docs/ENGINES.md).

---

## 1. Bird's-Eye Mental Model

**Omni-One is a local-first, zero-LLM-arithmetic, cryptographically verifiable operating system for commerce finance, accounting, and operations.**

Most analytics tools ingest messy exports into a cloud database, render charts, or ask an LLM to summarize CSVs (introducing silent floating-point drift, cloud PII exposure, and unverified hallucinations). Omni-One inverts that architecture around four load-bearing pillars:

1. **Unified Exact-Math & Pure Engine Core (`src/omni_one/core/exact_math.py`, `src/omni_one/packs/`):**
   Every dollar, margin, tax reserve, amortization schedule, DCF waterfall, and GAAP tie-out executes deterministically in pure Python via `src/omni_one/core/exact_math.py` (`Decimal` integer minor units with `ROUND_HALF_UP`, zero-decimal `JPY` awareness, `fractions.Fraction` Hamilton Largest-Remainder apportionment, and RFC-8785 JCS + RFC-6962 SHA-256 Merkle primitives). A 4-layer pipeline (`<1 ms` ingestion → `<10 ms` statistical checks → `<100 ms` ML ranking → mock-by-default gated LLM skipped unless explicitly opted in and within `SELLER_MAX_LLM_USD`) guarantees **LLMs never perform arithmetic** ([`ADR-0001`](docs/adr/0001-zero-llm-arithmetic.md)) and every metric cites `[file:line]`.
2. **RFC-6962 Verifiable Close Proofs — VCP v1 (`src/omni_one/core/proof.py`):**
   Every Daily Close seals four SHA-256 commitments (`inputs_root`, `evidence_root`, `close_digest`, `chain_hash`) using RFC-6962 domain-separated Merkle trees (`0x00` leaf / `0x01` internal node) and RFC-8785 JCS canonical JSON, achieving bit-for-bit Python ↔ Browser Web Crypto / pure-JS FIPS 180-4 parity ([`ADR-0003`](docs/adr/0003-vcp-v1-rfc6962-rfc8785-parity.md)). Selective-disclosure proofs (`O(log N)`) verify individual KPIs without exposing PII, and Audit Packet `.zip` bundles embed standalone stdlib `verify.py` ([`ADR-0005`](docs/adr/0005-self-verifying-audit-packets.md)).
3. **Quad-Facade Modular Surfaces (`mcp_server.py`, `cli.py`, `api/ops.py`, `client.py`):**
   Every external interface is a **thin backward-compatible facade** delegating into modularized surface subpackages (`mcp/tool_modules/`, `api/routes/sidecars/`, `cli_commands/sidecar_groups/`, `sdk/ops/` + `sdk/renderers.py`), paired with PEP 562 lazy top-level exports in [`src/omni_one/__init__.py`](src/omni_one/__init__.py) ([`ADR-0008`](docs/adr/0008-modular-cli-and-mcp-facades.md), [`ADR-0009`](docs/adr/0009-triple-facade-api-modularization.md), [`ADR-0011`](docs/adr/0011-quad-facade-sdk-and-cfo-orchestration.md)). Cold `import omni_one` stays `~17 ms` (`< 0.25s` CI ceiling) without pulling FastAPI, DuckDB, pandas, or matplotlib.
4. **Zero-CDN Browser PWAs & Tabbed Studio Deck (`web/`):**
   All browser apps — **Daily Close & CFO Studio** (`/close/`), **Accountant Verifier & 3-Statement Lender Pack Studio** (`/accountant/`), and the **Tabbed Zero-CDN Studio Deck** ([`web/index.html`](web/index.html) hosting all 9 interactive studios `#runway-studio` through `#valuation-studio`) — run offline with zero external CDNs, zero external fonts, and zero decorative JPEG assets.

---

## 2. System Data-Flow & Boundary Map

```mermaid
flowchart TD
    IN["Raw Shop Exports: 10 Channels, DMs, Invoices, Browser Uploads"]

    subgraph CORE["Deterministic Core and Cryptographic Kernel"]
        MATH["Unified Exact Math and Crypto Primitives (core/exact_math.py, core/proof.py)"]
        CONN["Omnichannel Connectors and 4-Layer Pipeline (connectors/, core/)"]
        ENG["Local Methodology Suite: Foundry, Ontology, Workshop, AIP, Governance (engine/)"]
        CLOSES["12 Domain Closes and Seller Core (packs/*_close.py, seller_os.py)"]
        SIDECARS["35+ Pure Sidecars and Orchestrators across 5 Domains (packs/)"]
        STORE["LocalStore: DuckDB WAL plus Lock-Free Atomic JSON Snapshots (infra/store.py)"]
    end

    subgraph FACADES["Quad-Facade Modular Surfaces"]
        MCP["MCP Facade (mcp_server.py -> mcp/ + mcp/tool_modules/)"]
        CLI["CLI Facade (cli.py -> cli_commands/ + sidecar_groups/)"]
        API["REST API Facade (api/ops.py -> api/routes/ + sidecars/, fastapi_app.py)"]
        PYSDK["Python SDK Facade (client.py -> sdk/ + ops/ + renderers.py)"]
    end

    subgraph CLIENTS["Polyglot SDKs, Browser PWAs and Offline Auditors"]
        TSSDK["Hand-Crafted SDKs (@omni-one/sdk-ts 49 EP, sdks/go/) and Generated Contract (sdks/gen/)"]
        CLOSE_PWA["/close/ Daily Close and CFO Studio PWA (web/close/)"]
        ACCT_PWA["/accountant/ VCP Verifier and 3-Statement Lender Pack PWA (web/accountant/)"]
        SHOWCASE["/index.html Tabbed Zero-CDN Studio Deck: 9 Studios and Guide (web/)"]
        AUDIT["Self-Verifying Audit Packet ZIP and Standalone verify.py"]
    end

    IN --> CONN --> ENG --> CLOSES
    CLOSES --> MATH
    CLOSES --> SIDECARS --> MATH
    CLOSES --> STORE
    SIDECARS --> STORE

    MATH --> MCP & CLI & API & PYSDK
    SIDECARS --> MCP & CLI & API & PYSDK

    API --> TSSDK & CLOSE_PWA & ACCT_PWA & SHOWCASE
    SIDECARS --> AUDIT
    MATH --> ACCT_PWA
```

---

## 3. Codebase Map ("Where to Find X")

### 3.1 Quad-Facade Entrypoints & Modularized Domain Subpackages

| Surface | Thin Public Facade | Modularized Domain Package | Key Responsibilities & Scale |
|---|---|---|---|
| **MCP Server** | [`src/omni_one/mcp_server.py`](src/omni_one/mcp_server.py) | `src/omni_one/mcp/` (`common.py`, `tools.py`, `tool_modules/`, `resources.py`, `prompts.py`, `protocol.py`) | JSON-RPC 2.0 + stdio, **62 tools · 41 URIs (39 concrete + 2 templates) · 4 prompts**, strict schemas ([`ADR-0008`](docs/adr/0008-modular-cli-and-mcp-facades.md)). |
| **CLI (`omni-one`)** | [`src/omni_one/cli.py`](src/omni_one/cli.py) | `src/omni_one/cli_commands/` (`common.py`, `core_ops.py`, `sidecars.py`, `sidecar_groups/`, `mcp_cli.py`, `closes.py`) | Typer CLI (`~6.6 ms` cold import), dynamic `bash`/`zsh`/`fish` completions, `version --json`, `doctor --json` ([`ADR-0008`](docs/adr/0008-modular-cli-and-mcp-facades.md)). |
| **REST API** | [`src/omni_one/api/ops.py`](src/omni_one/api/ops.py) | `src/omni_one/api/routes/` (`meta.py`, `seller_sidecars.py`, `sidecars/`, `domain_closes.py`) + [`src/omni_one/api/fastapi_app.py`](src/omni_one/api/fastapi_app.py) | FastAPI factory ([`src/omni_one/infra/fastapi_factory.py`](src/omni_one/infra/fastapi_factory.py)), singleton `COUNTERS` (`20`), `OPENAPI_TAGS` (`9`), `DOMAIN_CLOSES` (`12`) ([`ADR-0009`](docs/adr/0009-triple-facade-api-modularization.md)). |
| **Python SDK** | [`src/omni_one/client.py`](src/omni_one/client.py) | `src/omni_one/sdk/` (`transport.py`, `core_closes.py`, `finance_sidecars.py`, `ops_sidecars.py`, `ops/`, `renderers.py`) | Dual local-engine + HTTP client (`~6.0 ms` cold import, `0 # type: ignore`, PEP 561 [`src/omni_one/py.typed`](src/omni_one/py.typed)) ([`ADR-0011`](docs/adr/0011-quad-facade-sdk-and-cfo-orchestration.md)). |

### 3.2 Core Pipeline, Exact Math, VCP Cryptography, Storage & Security

| Subsystem | Exact Paths | What Lives Here |
|---|---|---|
| **Package Lazy Exports** | [`src/omni_one/__init__.py`](src/omni_one/__init__.py) | PEP 562 `__getattr__` lazy exports keeping cold `import omni_one` near `17 ms` (`< 0.25s`). |
| **Unified Exact Math & VCP** | `src/omni_one/core/exact_math.py`, [`src/omni_one/core/proof.py`](src/omni_one/core/proof.py) | `Decimal` integer minor units (`ROUND_HALF_UP`, `JPY` 0-decimal), `Fraction` Hamilton apportionment, RFC-8785 JCS, RFC-6962 `hash_leaf(0x00)` / `hash_node(0x01)` Merkle trees, and `verify_close_bundle()`. |
| **4-Layer Pipeline** | [`src/omni_one/core/data_processing_pipeline.py`](src/omni_one/core/data_processing_pipeline.py), `layer_1_ingestion.py`, `layer_2_statistical.py`, `layer_3_ml_features.py`, `model_router.py`, `cost_ledger.py`, `evidence.py`, `types.py`, `eval_harness.py` | Deterministic ingest → statistical checks → ML ranking → gated mock-by-default LLM with `$0.0` budget enforcement and `[file:line]` evidence tracking. |
| **Offline Vision & OCR** | [`src/omni_one/core/vision.py`](src/omni_one/core/vision.py) | Local Tesseract + OpenCV + Matplotlib photo-to-COGS extraction and chart rendering (zero external APIs). |
| **Local Methodology Suite** | `src/omni_one/engine/` (`foundry.py`, `ontology.py`, `workshop.py`, `aip.py`, `governance.py`, `apollo.py`, `gotham.py`) | Foundry dataset gates, typed Ontology twin, Workshop queues (from ontology objects only), AIP grounding evals, hash-chained `AuditLog.verify()`. |
| **10-Channel Connectors** | `src/omni_one/connectors/` (`shopify.py`, `etsy.py`, `amazon.py`, `tiktok.py`, `ebay.py`, `woocommerce.py`, `square.py`, `faire.py`, `stripe.py`, `paypal.py`, `payouts.py`) + [`src/omni_one/packs/omnichannel.py`](src/omni_one/packs/omnichannel.py) | Header-tolerant schema normalization, Stripe/PayPal GMV double-count prevention, verbatim `[file:line]` citation tagging. |
| **LocalStore Persistence** | [`src/omni_one/infra/store.py`](src/omni_one/infra/store.py) | Embedded DuckDB (`./data/omni.duckdb` + WAL retry/backoff) paired with lock-free atomic JSON/JSONL snapshots (`mkstemp` → `fsync` → `os.replace`) ([`ADR-0004`](docs/adr/0004-lock-free-atomic-snapshots.md)). |
| **Security, Middleware & i18n** | [`src/omni_one/infra/security.py`](src/omni_one/infra/security.py), [`src/omni_one/infra/middleware.py`](src/omni_one/infra/middleware.py), `src/omni_one/i18n/` | Path-traversal jail, upload/ZIP-slip guards, `RateLimiter`, `X-API-Key` / `Bearer` admin auth, request IDs, and 5-locale copy (`en`/`es`/`zh`/`fr`/`de`). |

#### VCP v1 Cryptographic Commitments (`core/proof.py`)

Every Daily Close and corporate-finance governance pack relies on four deterministic commitments verified offline across Python (`verify_close_bundle()`, `verify.py`) and browser Web Crypto / pure-JS FIPS 180-4 (`web/accountant/`):

| Commitment | Canonical Input | Tamper Evidence |
|---|---|---|
| `inputs_root` | RFC-6962 Merkle root over `(path, size, sha256)` of every raw input file | Detects edited, deleted, or injected CSV/DM/image exports |
| `evidence_root` | RFC-6962 Merkle root over JCS-normalized KPIs & `[file:line]` claims | Enables `O(log N)` zero-PII selective disclosure proofs (`prove_claim()`) |
| `close_digest` | SHA-256 over RFC-8785 JCS `close_accounting_payload(close)` | Locks KPIs/COGS/fees against post-close mutation without locking UI copy |
| `chain_hash` | `SHA-256(chain_prev \|\| close_digest)` linked from `GENESIS` | Exposes silent gaps, backdated edits, or reordered historical closes |

Sidecar orchestrators extend this pattern: `cfo_orchestrator.py` seals 10 engine digests into `cfo_brief_merkle_root`, `portfolio_consolidator.py` builds a hierarchical `portfolio_merkle_root` with `O(log K)` entity proofs, and `board_pack.py` seals 8 canonical engines into a depth-3 RFC-6962 Merkle-of-Merkles root (`board_pack_merkle_root`).

### 3.3 Seller Core & All 12 Domain Closes (`DOMAIN_CLOSES == 12`)

Seller OS foundational modules live in `src/omni_one/packs/`: `seller_os.py` (core briefing & ingest), `seller_scenarios.py` (12 deterministic scenario detectors), `seller_parse.py`, `seller_export.py`, `unit_economics.py`, and `close_memory.py`.

All **12 domain closes** registered in [`src/omni_one/api/routes/meta.py`](src/omni_one/api/routes/meta.py) (`DOMAIN_CLOSES`) and [`src/omni_one/api/routes/domain_closes.py`](src/omni_one/api/routes/domain_closes.py):

| # | Domain Key | Route | Module Path | Focus |
|---|---|---|---|---|
| 1 | `seller` | `POST /api/v1/seller/close` | [`src/omni_one/packs/seller_close.py`](src/omni_one/packs/seller_close.py) | Flagship Seller Daily Close + VCP v1 proof + playbooks |
| 2 | `pipeline` | `POST /api/v1/pipeline/close` | [`src/omni_one/packs/pipeline_close.py`](src/omni_one/packs/pipeline_close.py) | 4-layer pipeline evidence, cost ledger & verdict bundle |
| 3 | `vision` | `POST /api/v1/vision/close` | [`src/omni_one/packs/vision_close.py`](src/omni_one/packs/vision_close.py) | Receipt/invoice photo → OCR + COGS + evidence |
| 4 | `micro` | `POST /api/v1/micro/close` | [`src/omni_one/packs/micro_close.py`](src/omni_one/packs/micro_close.py) | Micro-business daily ritual (`packs/_labs/micro_biz.py`) |
| 5 | `revenue` | `POST /api/v1/revenue/close` | [`src/omni_one/packs/revops_close.py`](src/omni_one/packs/revops_close.py) | RevOps pipeline health & deal review (`packs/_labs/revenue_ops.py`) |
| 6 | `ops` | `POST /api/v1/ops/close` | [`src/omni_one/packs/ops_close.py`](src/omni_one/packs/ops_close.py) | Full Foundry → Ontology → Workshop → AIP → Governance loop |
| 7 | `returns` | `POST /api/v1/returns/close` | [`src/omni_one/packs/returns_close.py`](src/omni_one/packs/returns_close.py) | Refund leak detection & restock recovery |
| 8 | `cashflow` | `POST /api/v1/cashflow/close` | [`src/omni_one/packs/cashflow_close.py`](src/omni_one/packs/cashflow_close.py) | Processor payouts & cashflow close |
| 9 | `reputation` | `POST /api/v1/reputation/close` | [`src/omni_one/packs/reputation_close.py`](src/omni_one/packs/reputation_close.py) | Review sentiment & prioritized customer reply queue |
| 10 | `forecast` | `POST /api/v1/forecast/close` | [`src/omni_one/packs/forecast_close.py`](src/omni_one/packs/forecast_close.py) | SKU demand velocity, stockout dates & PO forecast |
| 11 | `rollup` | `POST /api/v1/rollup/close` | [`src/omni_one/packs/rollup_close.py`](src/omni_one/packs/rollup_close.py) | Multi-shop portfolio ranking rollup |
| 12 | `auto` | `POST /api/v1/auto/close` | [`src/omni_one/packs/auto_close.py`](src/omni_one/packs/auto_close.py) | Folder sniffer dispatching the right domain closes automatically |

### 3.4 Pure Deterministic Sidecars & Orchestrators (`35+` Engines across 5 Domains)

Every sidecar obeys **Pure-Sidecar Isolation** ([`ADR-0002`](docs/adr/0002-pure-sidecar-contract-stability.md)): read-only over caller inputs, zero LLM arithmetic, exact `Decimal` minor units ([`ADR-0010`](docs/adr/0010-exact-apportionment-and-zero-penny-drift.md)), and explicit `0c` conservation assertions. See [`docs/ENGINES.md`](docs/ENGINES.md) for every module path, schema version, CLI subcommand, REST route, MCP tool, and ADR:

| Domain | Modules (`src/omni_one/packs/`) | Key Guarantees |
|---|---|---|
| **Daily Close & Proof** | `seller_close`, `proof_card`, `close_diff`, `audit_packet`, `digest_html`, `notify_formats`, `action_checklist`, `watcher`, `mcp_install`, `shell_completion` | VCP v1 Merkle receipts, `O(log N)` selective disclosure, 13-file `.zip` + `verify.py`, strict-CSP HTML |
| **Accounting, GAAP & Tax** | `accounting_ledger`, `financial_statements`, `rev_rec`, `lease_accounting`, `inventory_costing`, `tax_provision`, `tax_season`, `tax_cash_reserve`, `nexus_monitor`, `intercompany_consolidation` | Balanced QBO/Xero/Beancount GL, 4-way GAAP tie-out, ASC 606/842/330/740/830 `0c` conservation, 51-jurisdiction *Wayfair* |
| **Treasury, Debt & Cash** | `cash_runway`, `debt_covenants`, `treasury_sweep`, `payout_reconciler`, `fx_normalize` | Daily runway conservation, DSCR/FCCR + SOFR shock, `$250k` FDIC sweep + T-Bill ladder, 7-processor bank ties, 12-currency FX |
| **Operations & Growth** | `fee_auditor`, `ad_roas`, `subscription_metrics`, `cohort_ltv`, `pricing_optimizer`, `landed_cost`, `dead_stock`, `warehouse_rebalancer`, `ar_aging`, `promo_auditor`, `chargeback_shield`, `shipping_auditor`, `supplier_scorecard`, `payroll_burden`, `budget_variance`, `margin_sentinel` | Hamilton apportionment (`0c` residual), SHA-256 PII redaction (`cust_<12hex>`), ASC 326 CECL, VAMP/ECP, `ROUND_CEILING` DIM/GSR, MAD/IQR/OLS |
| **Cap-Table, Valuation & Governance** | `cap_table`, `valuation_engine`, `cfo_orchestrator`, `board_pack`, `portfolio_consolidator` | Coupled YC SAFE/pool-shuffle (`10,000` bps), 5Y CAPM/WACC DCF + Football Field, 10-engine CFO brief, depth-3 Merkle-of-Merkles board pack |

### 3.5 Polyglot SDKs, Browser PWAs, Benchmarks & Proof Suites

| Area | Exact Paths | Contract & Scale |
|---|---|---|
| **TypeScript SDK (`@omni-one/sdk-ts`)** | `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts`, `sdks/ts/tests/run.mjs`, [`sdks/ts/package.json`](sdks/ts/package.json) | Zero-dependency `fetch` client (`v4.1.0`) covering **49 typed endpoints** with offline mock-fetch suite (`432+` checks). |
| **Go SDK** | `sdks/go/client.go`, `sdks/go/close.go`, `sdks/go/go.mod` | Stdlib `net/http` client + cron example (`sdks/go/example/`). |
| **Generated SDKs (`sdks/gen/`)** | [`sdks/gen/README.md`](sdks/gen/README.md), `sdks/gen/openapi_snapshot.json`, `sdks/gen/regen.py` | **Read-only `*_generated.*`** governed by pinned OpenAPI v1.1.0 snapshot (`REGEN PASS` via `make sdk-check`). |
| **Zero-CDN Browser PWAs & Deck** | [`web/close/index.html`](web/close/index.html), [`web/accountant/index.html`](web/accountant/index.html), [`web/index.html`](web/index.html), [`web/guide/index.html`](web/guide/index.html) | `/close/` (`#cfoStudio`), `/accountant/` (`#statementsStudio`), and **Tabbed Zero-CDN Studio Deck** (`9` live studios `#runway-studio`..`#valuation-studio`). Zero CDNs, zero JPEG assets. |
| **44-Engine Benchmarks** | [`benchmarks/bench_suite.py`](benchmarks/bench_suite.py), [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md) | Deterministic offline latency & throughput suite across **44 workloads** (`make bench` / `make bench-full`). |
| **5,004+ Property Proofs & Docs CI** | `tests/unit/test_property_invariants*.py`, [`scripts/check_docs_links.py`](scripts/check_docs_links.py), [`docs/wiki/README.md`](docs/wiki/README.md) | **5,004+ algebraic property proofs** (zero penny drift, non-mutation, VCP parity, `NaN`/`Inf` rejection) + automated link check. |

### 3.6 Cross-Layer Dependency Rules & Concurrency Boundaries

Omni-One enforces a strict **acyclic layered dependency graph** so cold imports stay fast (`~17 ms`) and concurrent processes never corrupt local state:

1. **Bottom-Up Layering (`core/` → `packs/` → Surface Facades):**
   - `src/omni_one/core/` (`exact_math.py`, `proof.py`, `types.py`, `cost_ledger.py`) depends only on the Python standard library.
   - `src/omni_one/packs/` pure sidecars import `core/` math/proof primitives and sibling packs only along explicit composition boundaries (`board_pack.py` and `cfo_orchestrator.py` fan out read-only); sidecars **never** import Typer, FastAPI, MCP, or SDK clients.
   - Surface packages (`mcp/`, `cli_commands/`, `api/routes/`, `sdk/`) are strict peers that delegate down to `packs/` and `core/` and **never** cross-import each other.
2. **Facade Re-Export Stability:**
   - Thin public facades (`mcp_server.py`, `cli.py`, `api/ops.py`, `client.py`) re-export every legacy symbol verbatim from their modularized subpackages (`mcp/tool_modules/`, `cli_commands/sidecar_groups/`, `api/routes/sidecars/`, `sdk/ops/` + `sdk/renderers.py`) so external callers and tests see zero breaking import changes.
3. **Crash-Safe Local Concurrency (`infra/store.py`):**
   - Background watchers (`watcher.py`), HTTP API workers, MCP stdio servers, and CLI commands share `./data/` safely: DuckDB (`omni.duckdb`) uses bounded retry/backoff on transient file locks, while canonical close snapshots, checklists, and `audit.jsonl` write lock-free via `mkstemp` → `fsync` → `os.replace` ([`ADR-0004`](docs/adr/0004-lock-free-atomic-snapshots.md)).
4. **Offline Browser Parity (`web/`):**
   - Browser calculators (`#runway-studio` through `#valuation-studio`, `#cfoStudio`, `#statementsStudio`) mirror Python `Decimal`/`Fraction` arithmetic with pure-JS integer-cent / `BigInt` math and Web Crypto / FIPS 180-4 SHA-256 verification, ensuring identical outputs offline (`file://`) and over REST.

---

## 4. Non-Negotiable Platform Invariants

| Invariant | Exact Contract | Enforcement Gate |
|---|---|---|
| **Golden Seed-42 KPIs** | `GMV == $274.00`, `fees == $16.71`, `shipping == $24.00`, `cogs == $64.20`, `true_profit == $169.09`, `margin_pct == 61.7%`, `money_at_risk_usd == $102.75` | `tests/unit/test_daily_close.py`, `tests/unit/test_contract_close.py`, CI golden KPI check |
| **Exact Integer Minor-Unit Math** | `Decimal` minor units (`ROUND_HALF_UP`, 0-decimal `JPY`), exact `divmod` / `Fraction` Hamilton apportionment (`0` orphan pennies), strict `NaN`/`Inf`/`bool` rejection | `tests/unit/test_property_invariants*.py`, [`ADR-0010`](docs/adr/0010-exact-apportionment-and-zero-penny-drift.md) |
| **Zero Mutation & Immutable Payload** | Pure sidecars never mutate caller inputs; `close_accounting_payload(close)` hashes only canonical accounting data | `tests/unit/test_property_invariants*.py`, [`ADR-0002`](docs/adr/0002-pure-sidecar-contract-stability.md) |
| **Zero LLM Arithmetic & `$0.0` Default** | `SELLER_LLM=mock`, `SELLER_MAX_LLM_USD=0.0`; all numbers computed deterministically with `[file:line]` citations | `src/omni_one/core/cost_ledger.py`, [`ADR-0001`](docs/adr/0001-zero-llm-arithmetic.md) |
| **Singleton API Metadata & Redirects** | `len(COUNTERS) == 20`, `len(OPENAPI_TAGS) == 9`, `len(DOMAIN_CLOSES) == 12`, `GET /health` `"version": "1.0.0"`, `GET /` → `307 /close/` | `tests/unit/test_api_close_contract.py`, `tests/unit/test_web_ui.py`, CI API probe |
| **Cold Import & Static Hygiene** | `import omni_one < 0.25s` (`~17 ms`), `0` Ruff errors, `0` Mypy errors (`check_untyped_defs = true`), `0` `omni_one` `DeprecationWarning`s, `0` broken doc links | `make verify`, CI cold-import probe |
| **Zero-CDN & Pure-Vector UI Policy** | Zero external CDN scripts/fonts, strict CSP on HTML packs, `0` decorative JPEG assets/refs across `web/` and docs, `0px` mobile horizontal overflow | `make pwa-smoke`, `tests/unit/test_web_ui.py` |
| **Read-Only Generated SDKs** | `sdks/gen/*_generated.*` never hand-edited; `openapi_snapshot.json` stays `REGEN PASS` across Python/TS/Go | `make sdk-check` (`python3 sdks/gen/regen.py`) |

---

## 5. Architecture Decision Records (`ADR-0001`–`0022`)

All **22** accepted design decisions are indexed in [`docs/adr/README.md`](docs/adr/README.md):

| ID | Decision |
|---|---|
| [`ADR-0001`](docs/adr/0001-zero-llm-arithmetic.md) | Zero-LLM Arithmetic & `$0.0` Default Budget Gate |
| [`ADR-0002`](docs/adr/0002-pure-sidecar-contract-stability.md) | Pure-Sidecar Isolation & Golden Contract Stability |
| [`ADR-0003`](docs/adr/0003-vcp-v1-rfc6962-rfc8785-parity.md) | VCP v1: RFC-6962 Merkle Trees, RFC-8785 JCS & Pure-JS FIPS 180-4 Parity |
| [`ADR-0004`](docs/adr/0004-lock-free-atomic-snapshots.md) | Lock-Free Atomic Snapshots & DuckDB Contention Isolation |
| [`ADR-0005`](docs/adr/0005-self-verifying-audit-packets.md) | Self-Verifying Audit Packets & Zero-Dependency Standalone `verify.py` |
| [`ADR-0006`](docs/adr/0006-robust-mad-iqr-margin-sentinel.md) | Robust MAD / IQR / OLS Margin Sentinel Over VCP Hash-Chained Closes |
| [`ADR-0007`](docs/adr/0007-portfolio-merkle-consolidation.md) | Hierarchical RFC-6962 Portfolio Merkle Consolidation, Minor-Unit FX & Elimination |
| [`ADR-0008`](docs/adr/0008-modular-cli-and-mcp-facades.md) | Modular Facade + Domain-Package Pattern for CLI & MCP Entrypoints |
| [`ADR-0009`](docs/adr/0009-triple-facade-api-modularization.md) | Triple-Facade Modular Architecture — REST API Route Decomposition |
| [`ADR-0010`](docs/adr/0010-exact-apportionment-and-zero-penny-drift.md) | Exact Integer-Minor-Unit Arithmetic & Hamilton Largest-Remainder Apportionment |
| [`ADR-0011`](docs/adr/0011-quad-facade-sdk-and-cfo-orchestration.md) | Quad-Facade Python SDK Architecture & Autonomous CFO Brief Orchestration |
| [`ADR-0012`](docs/adr/0012-recurring-revenue-and-economic-nexus.md) | Recurring Revenue (MRR Waterfall / Dunning) & 51-Jurisdiction US Economic Nexus |
| [`ADR-0013`](docs/adr/0013-payout-reconciliation-and-chargeback-shield.md) | Multi-Processor Payout Reconciliation & Visa VAMP / Mastercard ECP Shield |
| [`ADR-0014`](docs/adr/0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md) | GAAP 3-Statement Package Tie-Out & Multi-Warehouse Statistical Rebalancing |
| [`ADR-0015`](docs/adr/0015-b2b-ar-aging-and-promo-margin-auditor.md) | B2B Wholesale AR Aging (ASC 326 CECL) & Promo Discount-Stacking Auditor |
| [`ADR-0016`](docs/adr/0016-fpa-budget-variance-and-supplier-scorecard.md) | FP&A Operating Budget Variance (Price/Volume & Reforecast) & Supplier OTIF |
| [`ADR-0017`](docs/adr/0017-payroll-burden-and-shipping-dim-auditor.md) | Employer Payroll Burden (Wage-Cap & LER) & Parcel Shipping DIM-Weight / GSR |
| [`ADR-0018`](docs/adr/0018-cap-table-and-intercompany-consolidation.md) | Startup Cap Table (SAFE / Exit Waterfall) & ASC 830 Intercompany Consolidation |
| [`ADR-0019`](docs/adr/0019-debt-covenants-and-asc606-rev-rec.md) | Debt Covenants & SOFR Stress + ASC 606 Revenue Recognition Waterfall |
| [`ADR-0020`](docs/adr/0020-treasury-sweep-and-inventory-costing.md) | Corporate Treasury FDIC Sweep & US T-Bill Ladder + ASC 330 Perpetual Costing |
| [`ADR-0021`](docs/adr/0021-v40-tax-provision-and-board-pack-orchestrator.md) | ASC 740 Tax Provision & IRC §41 Credit + 8-Engine Board Pack Orchestrator |
| [`ADR-0022`](docs/adr/0022-asc842-lease-accounting-and-dcf-valuation.md) | FASB ASC 842 / IFRS 16 Lease Accounting & 5-Year CAPM/WACC DCF Valuation |

---

## 6. Further Reading

- **Complete engine catalog & schemas:** [`docs/ENGINES.md`](docs/ENGINES.md)
- **Contributor workflow & Quad-Facade checklist:** [`CONTRIBUTING.md`](CONTRIBUTING.md)
- **Threat model, VCP guarantees, CSP & PII redaction:** [`SECURITY.md`](SECURITY.md)
- **Dual-audience deep dive into sidecars & internals:** [`docs/wiki/06-architecture-and-sidecars.md`](docs/wiki/06-architecture-and-sidecars.md)
- **Reproducible 44-engine benchmarks:** [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md)
