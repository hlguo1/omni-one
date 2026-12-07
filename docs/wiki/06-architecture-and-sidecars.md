# 06 — Systems Architecture, Quad-Facade Design & Pure Sidecars (v3.1)

> **How Omni-One scales to 25 deterministic financial engines, 42 MCP tools, 49 CLI commands, and 29+ typed REST/SDK endpoints — while keeping cold imports near `16 ms`, golden KPIs bit-for-bit frozen, and zero LLM arithmetic.**

---

## 1. Quad-Facade Modular Architecture

Every user-facing surface in Omni-One v3.1 follows the **Thin Facade + Domain-Package Pattern** ([ADR-0008](../adr/0008-modular-cli-and-mcp-facades.md), [ADR-0009](../adr/0009-triple-facade-api-modularization.md), [ADR-0011](../adr/0011-quad-facade-sdk-and-cfo-orchestration.md)). Public entrypoints remain tiny, re-export every legacy symbol verbatim, and pair with PEP 562 lazy top-level exports (`src/omni_one/__init__.py`) so importing `omni_one` never eagerly pulls in FastAPI, DuckDB, pandas, or matplotlib.

```mermaid
flowchart TD
    subgraph FACADES["Quad-Facade Public Entrypoints (Backward-Compatible)"]
        F1["MCP Facade: src/omni_one/mcp_server.py (200 LOC)"]
        F2["CLI Facade: src/omni_one/cli.py (162 LOC)"]
        F3["REST API Facade: src/omni_one/api/ops.py (65 LOC)"]
        F4["Python SDK Facade: src/omni_one/client.py (52 LOC)"]
    end

    subgraph PACKAGES["Cohesive Domain Packages"]
        P1["src/omni_one/mcp/ (common, tools, resources, prompts, protocol)"]
        P2["src/omni_one/cli_commands/ (common, core_ops, sidecars, mcp_cli, closes)"]
        P3["src/omni_one/api/routes/ (meta, seller_sidecars, domain_closes)"]
        P4["src/omni_one/sdk/ (transport, core_closes, finance_sidecars, ops_sidecars)"]
    end

    F1 --> P1
    F2 --> P2
    F3 --> P3
    F4 --> P4

    subgraph ENGINE["Deterministic Core & Cryptographic Kernel"]
        CORE["4-Layer Pipeline + 10-Channel Ingest + Seller Close + VCP v1 (core/proof.py)"]
        SIDECARS["25 Pure Sidecars & Orchestrators (src/omni_one/packs/*)"]
        STORE["LocalStore: DuckDB + Lock-Free Atomic JSON Snapshots (infra/store.py)"]
    end

    P1 --> CORE
    P2 --> CORE
    P3 --> CORE
    P4 --> CORE
    CORE --> SIDECARS
    SIDECARS --> STORE
    CORE --> STORE
```

| Surface | Thin Public Facade | Domain Package Modules | Cold Import / Parity Notes | Governing ADR |
|---|---|---|---|---|
| **MCP v3.1** | `src/omni_one/mcp_server.py` (`200` LOC) | `mcp/{common,tools,resources,prompts,protocol}.py` | **42 tools · 21 URIs · 4 prompts** · JSON-RPC 2.0 + legacy stdio | [ADR-0008](../adr/0008-modular-cli-and-mcp-facades.md) |
| **CLI** | `src/omni_one/cli.py` (`162` LOC) | `cli_commands/{common,core_ops,sidecars,mcp_cli,closes}.py` | **`6.6 ms`** cold facade import · lossless Typer completion introspection | [ADR-0008](../adr/0008-modular-cli-and-mcp-facades.md) |
| **REST API** | `src/omni_one/api/ops.py` (`65` LOC, `-96.1%`) | `api/routes/{meta,seller_sidecars,domain_closes}.py` | Bit-for-bit OpenAPI parity · singleton `COUNTERS` (`20`) & `OPENAPI_TAGS` (`9`) | [ADR-0009](../adr/0009-triple-facade-api-modularization.md) |
| **Python SDK** | `src/omni_one/client.py` (`52` LOC, `-97.3%`) | `sdk/{transport,core_closes,finance_sidecars,ops_sidecars}.py` | **`6.0 ms`** cold facade import · `0 # type: ignore` · PEP 561 `py.typed` · local + HTTP parity | [ADR-0011](../adr/0011-quad-facade-sdk-and-cfo-orchestration.md) |

---

## 2. The 4-Layer Deterministic-First Pipeline (`src/omni_one/core/`)

1. **Layer 1 — Ingestion & Validation (`<1 ms`, `layer_1_ingestion.py`):** Normalizes 10-channel schemas, filters malformed rows, prevents Stripe/PayPal GMV double-counting, and attaches verbatim `[file:line]` citations.
2. **Layer 2 — Statistical Anomaly Detection (`<10 ms`, `layer_2_statistical.py`):** Deterministic Z-score, threshold, and distribution checks grounded in exact source lines.
3. **Layer 3 — ML Features & Ranking (`<100 ms`, `layer_3_ml_features.py`):** Deterministic feature engineering, EWMA demand velocity smoothing (`alpha = 0.35`), and dollar-impact priority ranking.
4. **Layer 4 — Gated LLM Synthesis (Mock-by-default, `98.8%` bypass):** Invoked only when explicitly opted-in and within `SELLER_MAX_LLM_USD` (`cost_ledger.py`); strictly prohibited from performing arithmetic ([ADR-0001](../adr/0001-zero-llm-arithmetic.md)).

---

## 3. Pure-Sidecar Isolation Invariant & All 25 Deterministic Sidecars

Adding financial modules must never mutate historical accounting digests or break golden KPIs ([ADR-0002](../adr/0002-pure-sidecar-contract-stability.md)). Omni-One enforces three strict invariants across every sidecar:

1. **Immutable `close_accounting_payload(close)`:** `src/omni_one/core/proof.py` hashes ONLY the canonical close accounting body; golden seed-42 KPIs (`GMV $274.00`, `fees $16.71`, `shipping $24.00`, `cogs $64.20`, `true_profit $169.09`, `61.7%` margin, `money_at_risk_usd $102.75`) never drift.
2. **Zero Input Mutation & Zero LLM Arithmetic:** Every sidecar is a pure Python stdlib consumer that never mutates caller dicts/lists and never delegates math to an LLM.
3. **Exact Integer Minor-Unit `Decimal` / `Fraction` Math ([ADR-0010](../adr/0010-exact-apportionment-and-zero-penny-drift.md)):** All monetary arithmetic runs in signed integer cents (or 0-decimal yen for `JPY`) with `ROUND_HALF_UP`, directional `ROUND_CEILING` solvency floors, and exact rational **Hamilton Largest-Remainder** apportionment (`0` orphan pennies).

### Complete Catalog of All 25 Pure Sidecars & Orchestrators (`src/omni_one/packs/`)

| # | Sidecar / Orchestrator Module | Exact Responsibility & Mathematical Invariant | Mutates Input? |
|---|---|---|---|
| 1 | `cfo_orchestrator.py` | Composes 10 engines into one ranked `$6,526.90/30d` plan, RFC-6962 `cfo_brief_merkle_root`, 8/8 verify, strict-CSP HTML | **No** |
| 2 | **`subscription_metrics.py`** *(v3.1)* | Exact-cent MRR/ARR waterfall (`mrr_conservation_verified`), `0 <= GRR <= 100`, `GRR <= NRR`, Quick Ratio & prioritized `dunning_recovery_queue` | **No** |
| 3 | **`nexus_monitor.py`** *(v3.1)* | 51-jurisdiction (`50 US states + DC`) *Wayfair* nexus (`SALES_ONLY`/`SALES_OR_TXNS`/`SALES_AND_TXNS`/`NO_STATE_SALES_TAX`, `sales_conservation_verified`) & `registration_queue` | **No** |
| 4 | `ad_roas.py` | Break-Even ROAS (`1.82x`), POAS (`1.193x`), 4-tier stop-loss & Hamilton zero-sum budget reallocation (`budget_conservation_verified`) | **No** |
| 5 | `landed_cost.py` | Hamilton largest-remainder landed-cost apportionment (`apportionment_residual_cents == 0`), 8 HTS tariffs & `+10%/+25%/+50%` shield | **No** |
| 6 | `dead_stock.py` | Exact-cent inventory aging (`capital_conservation_verified`), GMROI, carrying bleed & `ROUND_CEILING` 5-tier liquidation ladder | **No** |
| 7 | `tax_season.py` | IRS 1099-K Box 1a ↔ Schedule C Line 1–31 (`residual_cents == 0`), CP2000 audit & exact `divmod` 4-quarter Form 1040-ES | **No** |
| 8 | `pricing_optimizer.py` | Exact `Decimal` break-even/floor/target prices, constant-elasticity Lerner charm pricing & shipping-amortized 2/3-pack bundles | **No** |
| 9 | `cash_runway.py` | 1–365d working-capital runway (`conservation_verified` daily), 8-channel payout lags & `NET0`/`SPLIT_50_50`/`NET15`/`NET30` lift | **No** |
| 10 | `cohort_ltv.py` | Zero-PII SHA-256 (`cust_<12-hex>`, `pii_redacted: True`) retention cohorts, 6 RFM segments, LTV:CAC & win-back queue | **No** |
| 11 | `fee_auditor.py` | 8-channel marketplace/payment fee schedule auditor (exact cents) + copy-paste Platform Fee Dispute Tickets | **No** |
| 12 | `portfolio_consolidator.py` | Multi-shop 12-currency rollup, profit-neutral symmetric intercompany eliminations & hierarchical `portfolio_merkle_root` | **No** |
| 13 | `margin_sentinel.py` | Robust Median/MAD Modified Z-Score, Tukey IQR fences & OLS trend slopes across 6 detectors + VCP chain audit | **No** |
| 14 | `notify_formats.py` | Zero-network Slack Block Kit, Discord Embed, MS Teams Adaptive Card v1.4 & inline-CSS Email Digest formatters | **No** |
| 15 | `audit_packet.py` | 13-file CPA/SBA packet, `packet_merkle_root`, bit-for-bit reproducible `.zip` & zero-dep standalone `verify.py` | **No** |
| 16 | `fx_normalize.py` | 12-currency exact `Decimal` FX (incl. 0-decimal `JPY`), `0` minor-unit P&L residual & 5-point shock sensitivity | **No** |
| 17 | `accounting_ledger.py` | Penny-exact balanced Double-Entry GL (`total_debits_cents == total_credits_cents`), 9-account COA, QBO/Xero/Beancount | **No** |
| 18 | `close_diff.py` | Exact `Decimal` Profit Variance Bridge (`bridge_residual_usd <= $0.01`), SKU movers & VCP `CHAIN_INTACT` audit | **No** |
| 19 | `tax_cash_reserve.py` | Sales/income tax escrow, IRS quarterly due countdown, urgent restock reserve & Safe-to-Spend walk | **No** |
| 20 | `digest_html.py` | Single-file `<55 KB` zero-CDN strict-CSP `morning_brief.html` with 3 inline SVGs | **No** |
| 21 | `proof_card.py` | Zero-PII selective-disclosure `O(log N)` Merkle JSON + offline printable HTML proof card | **No** |
| 22 | `action_checklist.py` | Lock-free persistent per-shop Done-List (`data/checklists/<slug>.json`) | **No** |
| 23 | `watcher.py` | Debounced folder watcher & auto-close runner (anti-loop + partial-download guards) | **No** |
| 24 | `mcp_install.py` | Fail-closed JSON merger & timestamped `.bak` creator for Claude/Cursor/Windsurf configs | **No** |
| 25 | `shell_completion.py` | Zero-dependency dynamic `bash`/`zsh`/`fish` shell completion generator introspecting Typer | **No** |

---

## 4. VCP v1 Internals, Storage Concurrency & Security Boundaries

### VCP v1 Cryptographic Kernel (`src/omni_one/core/proof.py`)
Achieves **bit-for-bit cross-language SHA-256 parity** across Python `hashlib`, browser Web Crypto (`crypto.subtle`), and our embedded Pure-JS FIPS 180-4 fallback (`web/accountant/app.js`, [ADR-0003](../adr/0003-vcp-v1-rfc6962-rfc8785-parity.md)):
- **RFC-8785 JCS Normalization:** `_jcs_normalize()` normalizes integral floats (`274.0 -> 274`, `-0.0 -> 0`), sorts keys lexicographically, and emits compact UTF-8 JSON (`separators=(",", ":")`, `ensure_ascii=False`).
- **RFC-6962 Domain Separation:** Leaf `SHA-256(0x00 || UTF8(JCS(leaf)))`; Node `SHA-256(0x01 || left_32B || right_32B)`; Empty sentinel `SHA-256(b"OMNI-ONE:VCP:EMPTY")`.

### Storage Model: DuckDB + Lock-Free Atomic JSON (`src/omni_one/infra/store.py`, [ADR-0004](../adr/0004-lock-free-atomic-snapshots.md))

```mermaid
erDiagram
    CLOSE_HISTORY {
        string shop PK
        int seq PK
        string date
        string chain_hash
        string chain_prev
        string close_digest
        string data_json
        string recorded_at
    }
    SUPPLIER_COST_CATALOG {
        string shop PK
        string sku_norm PK
        string product
        float unit_cost
        string supplier
        string citation
        string seen_date
    }
    LATEST_SNAPSHOT_JSON {
        string shop_slug PK
        string close_json
        string proof_json
        string meta_json
    }
    ACTION_CHECKLIST_JSON {
        string shop_slug PK
        string item_id
        string category
        string priority
        string status
        string done_at
    }
    CLOSE_HISTORY ||--o{ SUPPLIER_COST_CATALOG : "tracks unit COGS"
    CLOSE_HISTORY ||--o| LATEST_SNAPSHOT_JSON : "mirrors latest atomically"
    LATEST_SNAPSHOT_JSON ||--o{ ACTION_CHECKLIST_JSON : "extracts open items"
```

- **Crash-safe atomic writes (`atomic_write_json`):** `mkstemp()` → `flush()` + `os.fsync()` → `os.replace()`.
- **Zero lock contention:** Concurrent CLI, `watch`, FastAPI, and MCP `stdio` readers consume lock-free JSON lanes (`data/latest/<slug>/`, `data/checklists/<slug>.json`); `LocalStore` retries/degrades cleanly if DuckDB is locked.

### Security Boundaries (`src/omni_one/infra/security.py` & Sidecars)

| Threat Surface | Deterministic Defense |
|---|---|
| **Path Traversal** | `resolve_seller_folder()` restricts folder access to `ALLOWED_ROOT` (`./data/inbox`) and `/tmp`; blocks `/etc`, `/proc`, `/sys`, `/root`, and `..` escapes. |
| **Malicious Uploads** | `POST /api/v1/seller/close/upload` enforces extension allowlist, `5 MB`/file, `10 MB`/batch, `25` files max, Pillow image validation, rate limiting (`60/min`), and ephemeral temp dir wipe before return. |
| **ZIP-Slip / Symlinks** | `audit_packet.py` rejects `..`, absolute paths, Windows drive letters, symlinks, and enforces `50 MB`/file & `100 MB` total caps during in-memory verification. |
| **HTML / XSS Injection** | `digest_html.py`, `proof_card.py`, and `cfo_orchestrator.py` enforce strict zero-CDN CSP (`default-src 'none'; ...`), `html.escape(..., quote=True)`, and `\u2028`/`\u2029` JSON island neutralization. |
| **PII Exposure** | `cohort_ltv.py` pseudonymizes every buyer via SHA-256 (`cust_<12-hex>`, `pii_redacted: True`); `prove_claim` strips all non-disclosed claims. |
| **Admin Routes** | `/api/v1/admin/*` fail closed without a valid `X-API-Key` or `Bearer` token. |

---

## 5. Architecture Decision Records (`ADR-0001`–`ADR-0012`)

All **12 accepted** engineering decisions are maintained in [`docs/adr/README.md`](../adr/README.md):

| ID | Decision Title | Core Guarantee |
|---|---|---|
| [ADR-0001](../adr/0001-zero-llm-arithmetic.md) | Zero-LLM Arithmetic & `$0.0` Default Budget Gate | Deterministic Python computes every number; mock LLM default |
| [ADR-0002](../adr/0002-pure-sidecar-contract-stability.md) | Pure-Sidecar Isolation & Golden Contract Stability | Additive sidecars never mutate `close_accounting_payload` |
| [ADR-0003](../adr/0003-vcp-v1-rfc6962-rfc8785-parity.md) | VCP v1: RFC-6962 Merkle, RFC-8785 JCS & Pure-JS Parity | Bit-for-bit Python ↔ Browser WebCrypto / Pure-JS FIPS 180-4 SHA-256 |
| [ADR-0004](../adr/0004-lock-free-atomic-snapshots.md) | Lock-Free Atomic Snapshots & DuckDB Contention Isolation | Multi-process CLI + `watch` + API + MCP without write-lock failures |
| [ADR-0005](../adr/0005-self-verifying-audit-packets.md) | Self-Verifying Audit Packets & Standalone `verify.py` | 13-file reproducible `.zip`, 8-check verifier, zero Omni-One install needed |
| [ADR-0006](../adr/0006-robust-mad-iqr-margin-sentinel.md) | Robust MAD / IQR / OLS Margin Sentinel | 50%-breakdown drift detection over VCP hash-chained closes |
| [ADR-0007](../adr/0007-portfolio-merkle-consolidation.md) | Hierarchical RFC-6962 Portfolio Merkle Consolidation | `portfolio_merkle_root`, `O(log K)` proofs, symmetric eliminations |
| [ADR-0008](../adr/0008-modular-cli-and-mcp-facades.md) | Modular Facade + Domain-Package for CLI & MCP | Thin `cli.py` (`6.6 ms`) & `mcp_server.py` facades with full symbol parity |
| [ADR-0009](../adr/0009-triple-facade-api-modularization.md) | Triple-Facade REST API Route Decomposition | 65-LOC `api/ops.py` over `api/routes/`, OpenAPI & `COUNTERS` parity |
| [ADR-0010](../adr/0010-exact-apportionment-and-zero-penny-drift.md) | Exact Integer-Minor-Unit Math & Hamilton Apportionment | Zero penny drift across 12 currencies, 1040-ES, landed cost & ad budgets |
| [ADR-0011](../adr/0011-quad-facade-sdk-and-cfo-orchestration.md) | Quad-Facade Python SDK & Autonomous CFO Orchestration | 52-LOC `client.py` (`6.0 ms`) + 10-engine RFC-6962 `cfo_brief_merkle_root` |
| [ADR-0012](../adr/0012-recurring-revenue-and-economic-nexus.md) | Recurring Revenue (MRR Waterfall / Dunning) & 51-Jurisdiction Economic Nexus | Exact `mrr_conservation_verified` & `sales_conservation_verified` across all 6 surfaces (Quad-Facade + `@omni-one/sdk-ts` v3.1 + PWA CFO Studio) |

---

## 6. Performance & Mathematical Proof Posture

Verified offline on a 2-vCPU reference VM (`Linux 6.18.65`, `CPython 3.12.16`, `SELLER_LLM=mock`, `SELLER_MAX_LLM_USD=0.0`) via [`benchmarks/bench_suite.py`](../../benchmarks/bench_suite.py) (full distributions in [`docs/BENCHMARKS.md`](../BENCHMARKS.md)):

| Representative Engine (22+ Benchmarked Workloads) | Median Latency | Throughput | Verified Invariant |
|---|---:|---:|---|
| Cold `import omni_one` (PEP 562 lazy exports) | **`~16–18 ms`** | `56–62 imports/s` | `6.0 ms` SDK facade · `6.6 ms` CLI facade |
| Omnichannel CSV ingest (1,500 mixed rows) | **`163.3 ms`** | **`9,188 rows/s`** | Zero GMV double-counting |
| Full `build_daily_close()` + VCP v1 seal | **`211.6 ms`** | `4.7 closes/s` | Golden `true_profit == 169.09` |
| 500-claim RFC-6962 Merkle tree + Selective Disclosure | **`9.57 ms` / `1.08 ms`** | **`924 roundtrips/s`** | 9-level binary SHA-256 parity |
| Balanced Double-Entry GL (`accounting_ledger`) | **`0.456 ms`** | **`2,193 ledgers/s`** | `total_debits_cents == total_credits_cents` |
| Ad-Spend POAS & Hamilton Reallocation (`ad_roas`) | **`0.797 ms`** | **`1,254 analyses/s`** | `budget_conservation_verified`, 0¢ drift |
| 13-file Self-Verifying Audit Packet ZIP (`audit_packet`) | **`12.69 ms`** | `78.8 packets/s` | Reproducible ZIP + 8/8 checks |
| 10-Engine Autonomous CFO Brief (`cfo_orchestrator`) | **`258.9 ms`** | `3.9 briefs/s` | 10/10 proofs + 8/8 verify + strict-CSP HTML |

**Continuous Engineering & Mathematical Proof Gates:**
- **Algebraic Property Proofs:** Expanding from **1,580+ to 2,200+ randomized deterministic property trials** across VCP Merkle, JCS, Ledger, Diff, FX, Fee Auditor, Portfolio, Runway, Zero-PII Cohorts, 1099-K/1040-ES, Pricing, Landed-Cost Hamilton apportionment, Dead-Stock liquidation, Ad-ROAS conservation, CFO Brief Merkle sealing, plus v3.1 `subscription_metrics` MRR conservation and `nexus_monitor` 50-state sales conservation.
- **Zero-Warning Static Hygiene:** **`0 Ruff`** errors across `src/`, `tests/`, `scripts/`, `benchmarks/`; **`0 Mypy`** errors with `check_untyped_defs = true` (`0 # type: ignore` in `src/omni_one/sdk/`, PEP 561 `py.typed`); **`0` `omni_one` `DeprecationWarning`s** on Python 3.10–3.12; and CI-enforced link verification via [`scripts/check_docs_links.py`](../../scripts/check_docs_links.py).

---

## 7. Ten-Minute Extension Recipes

### Recipe A — Add a New Sales Channel Connector
1. Copy an existing connector under `src/omni_one/connectors/` using `_common.py` helpers.
2. Map channel CSV headers into normalized order/payout dicts carrying `metadata.citation = "[filename:line]"`, `metadata.channel`, `gmv`, `fees`, `shipping`, `qty`, `product`.
3. Register the detector in `src/omni_one/connectors/__init__.py` and add fee benchmarks in `src/omni_one/packs/unit_economics.py` and `src/omni_one/packs/fee_auditor.py`.
4. Add unit tests proving zero GMV double-counting when settlement exports coexist with order exports.

### Recipe B — Add a New Seller Scenario Detector
1. Open `src/omni_one/packs/seller_scenarios.py` and add tunable thresholds to `SCENARIO_THRESHOLDS`.
2. Write a pure `O(n)` detector `s_my_scenario(events, ctx) -> list[dict]` with stable `_sid("MY_SCENARIO", key)` IDs and verbatim `[file:line]` citations.
3. Append to `SCENARIOS` — it automatically surfaces in `omni-one scenarios`, Daily Close, Workshop queues, and MCP `seller_scenarios`.

### Recipe C — Add a Pure Sidecar Across All Four Facades
1. Implement the pure stdlib `Decimal` sidecar under `src/omni_one/packs/` (zero input mutation, exact conservation flag, verbatim citations).
2. Wire all four modular packages:
   - **MCP:** add handler + JSON Schema in `src/omni_one/mcp/tools.py` and concrete resource in `src/omni_one/mcp/resources.py`.
   - **CLI:** add Typer command in `src/omni_one/cli_commands/sidecars.py`.
   - **REST API:** add endpoint in `src/omni_one/api/routes/seller_sidecars.py`.
   - **SDKs:** add local + HTTP method in `src/omni_one/sdk/finance_sidecars.py` (or `ops_sidecars.py`) and typed fetch method in `sdks/ts/src/index.ts`.
3. Add randomized property invariants proving conservation, determinism, and zero mutation.

---

← [05 — MCP AI Copilot Guide](./05-mcp-ai-copilot-guide.md) | [Wiki Hub](./README.md) | **Next:** [07 — Complete CLI, HTTP API & Python/TypeScript SDK Reference →](./07-cli-api-sdk-reference.md)
