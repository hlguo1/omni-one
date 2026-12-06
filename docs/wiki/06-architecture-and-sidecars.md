# 06 — Systems Architecture, Pure Sidecars & VCP Internals

> **How Omni-One stays $0, deterministic, tamper-evident, and lock-free — without breaking golden KPIs when new adoption features ship.**

---

## 1. End-to-End Deterministic Architecture

```mermaid
flowchart TD
    IN["Raw Shop Folder or Zero-Retention Upload"] --> ING["Layer 0: 10-Channel Omnichannel Ingest + Local OCR"]
    ING --> PIPE["4-Layer Deterministic Pipeline (98.8% LLM Bypass)"]
    PIPE --> CORE["Core Close Kernel: seller_os + seller_scenarios + unit_economics + seller_close"]
    CORE --> VCP["VCP v1 Cryptographic Seal: core/proof.py (RFC-8785 JCS + RFC-6962 Merkle)"]

    VCP --> SC1["Sidecar: tax_cash_reserve.py (Safe-to-Spend & Tax Vault)"]
    VCP --> SC2["Sidecar: digest_html.py (Zero-CDN morning_brief.html)"]
    VCP --> SC3["Sidecar: proof_card.py (Zero-PII Selective-Disclosure Cert)"]
    VCP --> SC4["Sidecar: action_checklist.py (Lock-Free Done-List)"]
    VCP --> SC5["Sidecar: watcher.py (Debounced Inbox Auto-Close)"]

    VCP --> STORE["LocalStore: DuckDB + Lock-Free Atomic JSON Snapshots"]
    STORE --> SURFACES["Interfaces: CLI · FastAPI · MCP v2.1 (stdio) · Zero-CDN PWAs"]
```

### The 4-Layer Deterministic-First Pipeline (`src/omni_one/core/`)
1. **Layer 1 — Ingestion & Validation (`<1ms`, `layer_1_ingestion.py`):** Normalizes schemas, filters malformed records, and extracts structured numeric signals.
2. **Layer 2 — Statistical Anomaly Detection (`<10ms`, `layer_2_statistical.py`):** Deterministic Z-score, threshold, and distribution checks with `[file:line]` evidence trails.
3. **Layer 3 — ML Features & Ranking (`<100ms`, `layer_3_ml_features.py`):** Deterministic feature engineering, velocity smoothing, and priority scoring.
4. **Layer 4 — Gated LLM Synthesis (Mock-by-default, `98.8%` bypass):** Only invoked when explicitly enabled and budgeted (`cost_ledger.py`); **never** allowed to perform financial arithmetic.

---

## 2. The Pure-Sidecar Isolation Invariant

One of the hardest problems in financial software is adding user-facing features (HTML briefs, tax vaults, checklists, watchers, MCP helpers) without silently mutating accounting digests or breaking backward compatibility.

Omni-One enforces a strict **Pure-Sidecar Isolation Invariant**:

1. **`close_accounting_payload(close)` stays immutable:** `src/omni_one/core/proof.py` hashes ONLY the canonical accounting body (`shop`, `locale`, `headline`, `kpis`, `do_today`, `reorder_sheet`, `reply_queue`, `money_leaks`, `listing_fixes`, `po_draft`, `sku_pnl`, `payout_reconciliation`, `health_score`).
2. **Golden KPIs never drift:** Seed-42 demo always produces `GMV = $274.00`, `fees = $16.71`, `shipping = $24.00`, `cogs = $64.20`, `true_profit = $169.09`, `margin_pct = 61.7%`, `money_at_risk_usd = $102.75`.
3. **Sidecars are pure consumers:** Every v2.1 adoption module reads the immutable `close` and/or `proof` dict and outputs separate artifacts or lock-free JSON state:

| Sidecar Module | Responsibility | Touches `close_accounting_payload`? |
|---|---|---|
| `src/omni_one/packs/tax_cash_reserve.py` | Tax escrow, quarterly IRS due countdown, urgent restock reserve, Safe-to-Spend | **No** (pure function of `close`) |
| `src/omni_one/packs/digest_html.py` | Single-file `<55 KB` zero-CDN `morning_brief.html` with inline SVG health gauge | **No** (read-only renderer) |
| `src/omni_one/packs/proof_card.py` | Zero-PII selective-disclosure cert JSON + printable offline HTML proof card | **No** (wraps `core.proof.prove_claim`) |
| `src/omni_one/packs/action_checklist.py` | Persistent per-shop Done-List (`data/checklists/<slug>.json`) | **No** (lock-free JSON store) |
| `src/omni_one/packs/watcher.py` | Debounced folder watcher & auto-close runner | **No** (orchestrates `build_daily_close`) |
| `src/omni_one/packs/mcp_install.py` | Fail-closed JSON merger & backup creator for Claude/Cursor/Windsurf configs | **No** (config tooling only) |

---

## 3. VCP v1 Cryptographic Internals (`src/omni_one/core/proof.py`)

VCP achieves **bit-for-bit cross-language SHA-256 parity** between Python (`hashlib`), browser Web Crypto (`crypto.subtle`), and our pure-JS FIPS 180-4 fallback (`web/accountant/app.js`):

- **RFC-8785 (JCS) Normalization:** `_jcs_normalize()` converts integer-valued floats (`274.0 -> 274`, `-0.0 -> 0`), sorts object keys lexicographically, and serializes compact UTF-8 JSON (`separators=(",", ":")`, `ensure_ascii=False`).
- **RFC-6962 Domain Separation:**
  - Leaf hash: `SHA-256(0x00 || UTF8(JCS(leaf)))`
  - Internal node hash: `SHA-256(0x01 || left_32_bytes || right_32_bytes)`
  - Empty root sentinel: `SHA-256(b"OMNI-ONE:VCP:EMPTY")`
- **Four Cryptographic Anchors:**
  1. `inputs_root` — Merkle root over sorted POSIX source files (`path`, `bytes`, `sha256`, `lines`).
  2. `evidence_root` — Merkle root over every extracted claim (`kpi:*`, `reorder:*`, `reply:*`, `leak:*`, `sku:*`, `event:*`).
  3. `close_digest` — `SHA-256(JCS(close_accounting_payload(close)))`.
  4. `chain_hash` — `SHA-256(JCS({chain_prev, close_digest, evidence_root, inputs_root, shop, date}))`.

---

## 4. Storage Model: DuckDB + Lock-Free Atomic JSON Concurrency

DuckDB excels at local analytical history, while simultaneous multi-process readers/writers (CLI + background `watch` + MCP stdio server + FastAPI) require zero lock contention. `src/omni_one/infra/store.py` combines both:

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

### Crash-Safety & Concurrency Guarantees
- **Atomic writes (`atomic_write_json`):** Every JSON write creates a sibling temp file via `mkstemp()`, flushes + calls `os.fsync()`, and atomically swaps it into place via `os.replace()`.
- **Lock-free read/write lanes:**
  - `data/latest/<shop_slug>/{close,proof,meta}.json` (`save_latest_close` / `load_latest_close`) lets MCP resources, CLI digest, and API readers fetch the latest close without touching the DuckDB file lock.
  - `data/checklists/<shop_slug>.json` (`ActionChecklist`) avoids DuckDB contention when marking items done while `omni-one watch` is running.
- **Graceful degradation:** If DuckDB is unavailable or locked by another process, `LocalStore` retries and seamlessly degrades to atomic JSON files (`close_history.json`, `supplier_cost_catalog.json`, `kv.json`).

---

## 5. Security Boundaries (`src/omni_one/infra/security.py` & Sidecars)

| Threat Surface | Deterministic Defense |
|---|---|
| **Path Traversal** | `resolve_seller_folder()` restricts folder access to `ALLOWED_ROOT` (`./data/inbox`) and `/tmp`; explicitly blocks `/etc`, `/proc`, `/sys`, `/root`, and `..` escapes. |
| **Malicious Uploads** | `POST /api/v1/seller/close/upload` enforces extension allowlist, `5 MB`/file, `10 MB`/batch, `25` files max, Pillow image verification, rate limiting (`60/min`), and ephemeral temp directory wipe before HTTP return. |
| **HTML / XSS Injection** | `digest_html.py` and `proof_card.py` enforce `CSP: default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:;`, escape every dynamic value via `html.escape(..., quote=True)`, and neutralize `<`, `>`, `&`, `\u2028`, `\u2029` inside JSON data islands. |
| **Config Corruption** | `mcp_install.py` fails closed on invalid JSON, creates timestamped `.bak.<UTC>` backups, deep-merges ONLY `mcpServers["omni-one"]`, and writes atomically. |
| **Watcher Infinite Loops** | `watcher.py` rejects `out_dir` inside `watch_dir`, skips partial downloads (`.crdownload`, `.part`, `.tmp`), and never traverses escaping symlinks. |
| **Admin Routes** | `/api/v1/admin/*` fail closed without a valid `X-API-Key` or `Bearer` token. |

---

## 6. Ten-Minute Extension Recipes

### Recipe A — Add a New Sales Channel Connector
1. Copy an existing connector under `src/omni_one/connectors/` (e.g. `etsy.py` or `square.py`) using helpers in `_common.py`.
2. Map channel-specific CSV headers into normalized order/payout event dicts carrying `metadata.citation = "[filename:line]"`, `metadata.channel`, `gmv`, `fees`, `shipping`, `qty`, `product`.
3. Register the detector in `src/omni_one/connectors/__init__.py` and add fee benchmarks to `CHANNEL_FEE_SCHEDULE` in `src/omni_one/packs/unit_economics.py`.
4. Add fixture CSVs + unit tests under `tests/unit/` proving zero GMV double-counting.

### Recipe B — Add a New Seller Scenario Detector
1. Open `src/omni_one/packs/seller_scenarios.py`.
2. Add any tunable threshold to `SCENARIO_THRESHOLDS`.
3. Write a pure O(n) function `s_my_scenario(events, ctx) -> list[dict]` using stable IDs via `_sid("MY_SCENARIO", key)` and verbatim `[file:line]` citations.
4. Append your detector to `SCENARIOS` — it automatically surfaces in `omni-one scenarios`, Daily Close, Workshop queues, and MCP `seller_scenarios`.

### Recipe C — Add a New MCP Tool (Zero-LLM-Arithmetic Compliant)
1. Implement the pure deterministic Python function in a sidecar module under `src/omni_one/packs/`.
2. Add a thin `tool_<name>(args: dict) -> dict` wrapper in `src/omni_one/mcp_server.py` (calling `resolve_seller_folder()` for any path input and `_trim()` on output).
3. Register the function in `TOOLS` and add its complete JSON Schema description in `TOOL_SCHEMAS`.
4. Test both JSON-RPC 2.0 (`tools/list`, `tools/call`) and legacy line protocol via `handle_message()`.

---

**Next:** [07 — Complete CLI, HTTP API & Python SDK Reference →](./07-cli-api-sdk-reference.md)
