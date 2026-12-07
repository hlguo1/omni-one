# ADR-0004: Lock-Free Atomic Snapshots & DuckDB Contention Isolation

- **Status:** Accepted
- **Date:** 2026-10-18
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md)

---

## Status

**Accepted** — Implemented in `src/omni_one/infra/store.py` and adopted across `watcher.py`, `close_memory.py`, `action_checklist.py`, `mcp_server.py`, `api/ops.py`, and `cli.py`.

---

## Context

Omni-One is designed to run locally on a merchant's laptop with zero external database servers (no PostgreSQL, Redis, or Docker required). In real daily workflows, **four independent OS processes** frequently access the same `./data/` directory simultaneously:

1. **`omni-one watch`** (`src/omni_one/packs/watcher.py`) — background daemon polling a drop folder and writing new daily closes, VCP proofs, and longitudinal history.
2. **`omni-one serve`** (`src/omni_one/api/fastapi_app.py`, `api/ops.py`) — local FastAPI server backing the web workbenches and HTTP API.
3. **`omni-one mcp`** (`src/omni_one/mcp_server.py`) — stdio JSON-RPC server spawned by Claude Desktop, Cursor, or Windsurf reading `omni://shop/...` resources and updating checklists.
4. **Ad-hoc CLI invocations** (`src/omni_one/cli.py`) — e.g., `omni-one digest`, `omni-one checklist done`, or `omni-one close`.

DuckDB (`./data/omni.duckdb` + WAL) provides fast embedded SQL analytics for longitudinal close history (`close_history`) and supplier cost memory (`supplier_cost_catalog`), **but DuckDB enforces a strict single-writer / exclusive-write file lock across OS processes**. Without isolation:

- An MCP resource read (`omni://shop/latest/close`) or FastAPI `/api/v1/seller/digest.html` request crashes with `IO Error: Could not set lock on file` whenever `omni-one watch` holds a write handle.
- Marking an action checklist item done (`omni-one checklist done`) contends with background watcher ingestion.
- Naive `Path.write_text()` JSON files risk **torn reads** (partial/corrupted JSON) if a reader opens the file mid-write or power is lost.

---

## Decision

Omni-One splits local persistence in `src/omni_one/infra/store.py` into **two complementary tiers**:

### 1. Analytical & Longitudinal Tier — DuckDB with Transient-Lock Backoff & Atomic JSON Fallback
- **Connection & write backoff (`LocalStore.__init__`, `LocalStore._duck_write`):**
  - `_is_transient_lock_error(exc)` inspects exception messages for transient contention signatures (`lock`, `busy`, `conflict`, `database is locked`, `could not set lock`, `conflicting lock`).
  - Both `duckdb.connect()` and every write operation (`kv_set`, `ledger_append`, `briefing_put`, `workshop_save`, `ontology_save`, `close_history_append`, `cost_catalog_upsert`) execute inside `_duck_write(fn, retries=3, base_delay=0.02)` with bounded exponential backoff (`20ms -> 40ms -> 80ms`).
  - Non-lock errors (such as SQL/schema errors) propagate immediately without wasting retry cycles.
- **Automatic JSON degradation:** If DuckDB is absent or remains exclusively locked by another process after backoff, `LocalStore` degrades gracefully to crash-safe atomic JSON/JSONL files (`close_history.json`, `supplier_cost_catalog.json`, `kv.json`, `cost_ledger.jsonl`) so user-facing commands never fail hard.
- **In-process thread safety:** All in-process store mutations acquire a re-entrant `threading.RLock`.

### 2. Lock-Free Multi-Process Hot Lanes — POSIX Atomic-Rename JSON Snapshots
Every hot multi-process read/write path bypasses the DuckDB file lock completely by reading and writing per-shop JSON snapshots via `atomic_write_bytes()` / `atomic_write_json()`:

```text
Write protocol (atomic_write_bytes in src/omni_one/infra/store.py):
  1. tempfile.mkstemp(dir=target.parent, prefix=target.name + ".tmp.")
  2. write(bytes) -> flush() -> os.fsync(fd)
  3. os.replace(tmp_path, target_path)   # Atomic POSIX directory entry swap
  4. finally: unlink stale tmp on failure
```

Two dedicated lock-free directories live under `<OMNI_DATA_DIR>` (default `./data/`):

1. **Latest Close Snapshots — `data/latest/<safe_shop_slug>/`** (`save_latest_close()`, `load_latest_close()`, `list_latest_shops()`):
   - Stores `close.json`, optional `proof.json`, and compact `meta.json` (date, headline, key KPIs, `close_digest`).
   - Updated atomically on every `CloseMemory.record_close()` (`src/omni_one/packs/close_memory.py`, best-effort so snapshot I/O never aborts journal commits) and every `run_watch_once()` (`src/omni_one/packs/watcher.py`).
   - Consumed directly — with **zero DuckDB lock acquisition** — by `mcp_server.py` (resources and tools), `api/ops.py` (sidecar routes), and `cli.py` (`digest`, `prove`).
2. **Action Done-List Store — `data/checklists/<safe_shop_slug>.json`** (`ActionChecklist` in `src/omni_one/packs/action_checklist.py`):
   - Persists per-shop checklist items (`open`/`done`, `done_at`, notes, retired impact USD) purely via `atomic_write_json()`.
   - Allows owners or MCP assistants to mark tasks done concurrently while `omni-one watch` is actively closing a drop folder.
3. **Path-Traversal-Safe Deterministic Slugs (`safe_shop_slug()`):**
   - Shop names map to `<sanitized-alnum-prefix>-<sha256[:8]>` (collision-resistant and immune to `../` traversal), followed by explicit `.resolve()` containment checks inside `_latest_shop_dir()` and `ActionChecklist._shop_path()`.

---

## Consequences

### Positive
- **Zero read/write lock contention across concurrent daemons:** `watch`, `serve`, `mcp`, and CLI commands operate simultaneously on the same shop without blocking or failing on DuckDB exclusive locks.
- **Crash-safe, tear-free reads:** Because `os.replace()` atomically swaps the directory inode after `os.fsync()`, concurrent readers always observe either the complete previous JSON document or the complete new JSON document — never truncated JSON.
- **Sub-millisecond hot reads:** Loading `data/latest/<slug>/close.json` skips DuckDB initialization and WAL replay entirely, keeping MCP resource reads and CLI digest renders fast.
- **Zero-dependency operational simplicity:** Requires no external daemon, lockfile manager, or client-server database setup on Windows/macOS/Linux.

### Trade-offs & Mitigations
- **Last-writer-wins semantics on concurrent checklist edits:** Two processes calling `ActionChecklist.mark_done()` at the exact same millisecond could overwrite each other's JSON update (though neither file will be corrupted). *Mitigation:* Checklist mutations are low-frequency human/assistant actions on a single-owner laptop, and `sync_from_close()` preserves historical completed items deterministically by `item_id`.
- **Dual storage surface (DuckDB + JSON mirrors):** If a DuckDB write falls back to `close_history.json` while another process holds the DuckDB lock, `list_latest_shops()` and `_history_shop_names()` must union both sources. *Mitigation:* `LocalStore` explicitly merges `data/latest/`, DuckDB `close_history`, and `close_history.json` when discovering shops.

---

## Verification

| Invariant | Source Location | Enforcing Tests |
|---|---|---|
| Atomic write helper (`mkstemp` + `fsync` + `os.replace`) & lock-free `data/latest/<slug>/` snapshots | `src/omni_one/infra/store.py` (`atomic_write_bytes`, `save_latest_close`, `load_latest_close`, `list_latest_shops`) | `tests/unit/test_watcher_and_mcp_install.py::test_store_latest_close_snapshots_and_list_shops` |
| DuckDB transient-lock exponential backoff retries lock errors and fails fast on non-lock errors | `src/omni_one/infra/store.py` (`_is_transient_lock_error`, `_duck_write`) | `tests/unit/test_watcher_and_mcp_install.py::test_store_duck_write_retries_transient_lock_contention` |
| Watcher updates lock-free snapshots while ignoring temp/partial downloads and escaping symlinks | `src/omni_one/packs/watcher.py` (`run_watch_once`, `compute_folder_state_hash`) | `tests/unit/test_watcher_and_mcp_install.py::test_watcher_run_once_change_no_change_and_temp_file_ignore` |
| Lock-free per-shop checklist storage under `data/checklists/<safe_shop_slug>.json` | `src/omni_one/packs/action_checklist.py` (`ActionChecklist`) | `tests/unit/test_action_checklist.py` |
| Longitudinal chain journal + automatic best-effort snapshot mirroring | `src/omni_one/packs/close_memory.py` (`CloseMemory.record_close`) | `tests/unit/test_close_memory.py`, `tests/unit/test_watcher_and_mcp_install.py` |

```bash
PYTHONPATH=src python3 -m pytest \
  tests/unit/test_watcher_and_mcp_install.py \
  tests/unit/test_action_checklist.py \
  tests/unit/test_close_memory.py -q
```
