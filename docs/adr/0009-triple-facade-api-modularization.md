# ADR-0009: Triple-Facade Modular Architecture — REST API Route Decomposition

- **Status:** Accepted
- **Date:** 2026-12-07
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0001](./0001-zero-llm-arithmetic.md), [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0004](./0004-lock-free-atomic-snapshots.md), [ADR-0008](./0008-modular-cli-and-mcp-facades.md)

---

## Status

**Accepted** — Completes Omni-One's **Triple-Facade Modular Architecture** across all three user-facing protocol surfaces:

1. **MCP Surface (v2.3+):** `src/omni_one/mcp_server.py` (183-line facade) -> `src/omni_one/mcp/` (`common.py`, `protocol.py`, `tools.py`, `resources.py`, `prompts.py`, `__init__.py`).
2. **CLI Surface (v2.6+):** `src/omni_one/cli.py` (149-line facade) -> `src/omni_one/cli_commands/` (`common.py`, `core_ops.py`, `sidecars.py`, `mcp_cli.py`, `closes.py`, `__init__.py`).
3. **REST API Surface (v2.7+):** `src/omni_one/api/ops.py` (65-line facade) -> `src/omni_one/api/routes/` (`meta.py`, `seller_sidecars.py`, `domain_closes.py`, `__init__.py`).

---

## Context

Following [ADR-0008](./0008-modular-cli-and-mcp-facades.md), both the MCP server (`src/omni_one/mcp_server.py`) and the Typer CLI (`src/omni_one/cli.py`) had been decomposed into thin backward-compatible facades over cohesive domain packages. Only the third user-facing surface — the FastAPI operational and sidecar router in `src/omni_one/api/ops.py` — remained monolithic.

By v2.6, `src/omni_one/api/ops.py` had grown to **1,678 lines** inside a single `setup_ops_routes(app)` function registering **36 endpoints** across three distinct domains:

1. **Observability & contract metadata (3 routes):** `/metrics` (Prometheus exposition), `/api/v1/seller/export.csv`, and `/api/v1/openapi-tags` (integrator capability & MCP catalog), alongside the process-wide `COUNTERS` singleton and `bump()` helper.
2. **Seller OS close & v2.0–v2.6 pure-sidecar endpoints (22 routes):** `/api/v1/seller/close`, `/api/v1/seller/close/upload`, `/api/v1/seller/close.csv`, plus every deterministic sidecar (`/verify`, `/prove`, `/digest.html` GET/POST, `/tax-reserve`, `/ledger`, `/diff`, `/audit-packet`, `/fx`, `/sentinel`, `/notify`, `/fee-audit`, `/portfolio`, `/runway`, `/cohorts`, `/checklist` GET/POST, `/simulate`, `/history`) and their upload/path/close resolution guards.
3. **Non-seller domain close packs & auto-sniffer (11 routes):** `/api/v1/pipeline/close`, `/api/v1/vision/close`, `/api/v1/micro/close`, `/api/v1/revenue/close`, `/api/v1/ops/close`, `/api/v1/returns/close`, `/api/v1/cashflow/close`, `/api/v1/reputation/close`, `/api/v1/forecast/close`, `/api/v1/rollup/close`, and `/api/v1/auto/close`.

Leaving `ops.py` as a 1,678-line monolith created parallel-workstream merge contention whenever new v2.7+ Seller OS sidecar routes were added, while carrying strict external and internal contract invariants that a naive split would silently break:

- **Singleton `COUNTERS` identity:** `src/omni_one/api/fastapi_app.py` calls `from omni_one.api.ops import bump` (updating `briefings_total`, `scenarios_runs_total`, `operations_total`, `vision_total`, `analyzes_total`), while unit tests import `from omni_one.api.ops import COUNTERS` and assert `len(COUNTERS) == 20`. If a route submodule constructed a second `Counter` or copied `COUNTERS` by value, `/metrics` scrapes and `fastapi_app.py` bumps would silently diverge.
- **OpenAPI schema & SDK snapshot stability:** FastAPI derives OpenAPI path ordering, `operationId` identifiers (from endpoint function names), tag lists (`len(OPENAPI_TAGS) == 9`), close domain lists (`len(closes) == 12`), MCP metadata (`"server": "src/omni_one/mcp_server.py"`), and `/health` (`version == "1.0.0"`) directly from registered routes and endpoint metadata. Generated Python/TypeScript/Go SDK conformance (`sdks/gen/regen.py`) depends on preserving these contracts verbatim.
- **Zero-migration caller compatibility:** `src/omni_one/api/fastapi_app.py` imports `setup_ops_routes` and `bump` directly from `omni_one.api.ops`, and existing integrations/tests may import `COUNTERS`, `prometheus_text`, or internal upload/path helpers from `omni_one.api.ops`.

---

## Decision

Omni-One completes the **Triple-Facade Modular Architecture** by decomposing `src/omni_one/api/ops.py` into a **65-line backward-compatible facade** over `src/omni_one/api/routes/`, preserving **bit-for-bit parity** in routes, OpenAPI schema, `COUNTERS` singleton identity, HTTP status codes, headers, and response payloads.

### 1. Triple-Facade Modular Architecture Across All Three Surfaces

```text
  External Callers / Protocols            Thin Facades (65–183 LOC)          Cohesive Domain Packages
  ────────────────────────────            ─────────────────────────          ────────────────────────
  python -m omni_one.mcp_server  ──┐
  Claude / Cursor / Windsurf     ──┼──▶  src/omni_one/mcp_server.py  ──▶   src/omni_one/mcp/
  from omni_one.mcp_server ...   ──┘      (183 LOC facade + stdio)           common, protocol, tools,
                                                                             resources, prompts, __init__

  omni-one (pyproject script)    ──┐
  python -m omni_one.cli ...     ──┼──▶  src/omni_one/cli.py         ──▶   src/omni_one/cli_commands/
  collect_cli_commands(app)      ──┘      (149 LOC facade + Typer)           common, core_ops, sidecars,
                                                                             mcp_cli, closes, __init__

  create_omni_one_app()          ──┐
  uvicorn / TestClient / SDKs    ──┼──▶  src/omni_one/api/ops.py     ──▶   src/omni_one/api/routes/
  from omni_one.api.ops import   ──┘      (65 LOC facade + re-exports)       ├── meta.py            (193 LOC)
                                                                             ├── seller_sidecars.py (1,457 LOC)
                                                                             ├── domain_closes.py   (145 LOC)
                                                                             └── __init__.py        (58 LOC)
```

### 2. Route Package Boundaries (`src/omni_one/api/routes/`)

- **`meta.py` (193 LOC):**
  - Owns the **single canonical mutable instance** of `COUNTERS: Counter[str]` (exact 20 keys in original insertion order), `OPENAPI_TAGS` (exact 9 tags), and `DOMAIN_CLOSES` (exact 12 close domains).
  - Implements `bump(key, n=1)` and `render_metrics()` (with backward-compatible alias `prometheus_text = render_metrics`).
  - Exposes `mount_meta_routes(app)` registering `GET /metrics`, `GET /api/v1/seller/export.csv`, and `GET /api/v1/openapi-tags`.
- **`seller_sidecars.py` (1,457 LOC):**
  - Owns upload constraints and path-safety/close-resolution helpers (`_UPLOAD_ALLOWED_EXT`, `_UPLOAD_MAX_FILES`, `_UPLOAD_MAX_FILE_BYTES`, `_UPLOAD_MAX_TOTAL_BYTES`, `_safe_upload_name`, `_resolve_folder_or_400`, `_load_close_from_path_for_api`, `_resolve_close_and_proof_for_api`).
  - Imports `bump` from `omni_one.api.routes.meta` so every Seller OS request increments the single shared `COUNTERS` object.
  - Exposes `mount_seller_sidecar_routes(app)` registering all 22 Seller OS close and v2.0–v2.6 sidecar routes verbatim.
- **`domain_closes.py` (145 LOC):**
  - Imports `bump` from `omni_one.api.routes.meta`.
  - Exposes `mount_domain_close_routes(app)` registering all 11 non-seller domain close endpoints plus `/api/v1/auto/close`.
- **`__init__.py` (58 LOC):**
  - Exposes `mount_ops_routes(app)` (plus backward-compatible alias `setup_ops_routes = mount_ops_routes`), invoking the three mounters in exact original registration order:
    1. `mount_meta_routes(app)` (routes 1–3)
    2. `mount_seller_sidecar_routes(app)` (routes 4–25)
    3. `mount_domain_close_routes(app)` (routes 26–36)
  - Re-exports all constants, helpers, and mounters via an explicit sorted `__all__`.

### 3. Why Zero-Breakage Modularization Holds

1. **Strict Singleton `COUNTERS` Identity (`len == 20`):** `COUNTERS` is instantiated once in `omni_one.api.routes.meta` and imported by object reference into `omni_one.api.routes` and `omni_one.api.ops`. Consequently:
   ```python
   omni_one.api.ops.COUNTERS is omni_one.api.routes.COUNTERS is omni_one.api.routes.meta.COUNTERS
   ```
   Bumps from `fastapi_app.py`, `meta.py`, `seller_sidecars.py`, and `domain_closes.py` all mutate the exact same 20-key `Counter` observed by `/metrics` and test assertions.
2. **Canonical OpenAPI Tag & Catalog Stability (`len == 9`, `len(closes) == 12`):** `OPENAPI_TAGS` and `DOMAIN_CLOSES` are defined once in `meta.py` and returned as fresh lists (`list(OPENAPI_TAGS)`, `list(DOMAIN_CLOSES)`) from `/api/v1/openapi-tags`, preventing accidental caller mutation while preserving `"server": "src/omni_one/mcp_server.py"`, `/health` (`version == "1.0.0"`), and `sdks/gen/regen.py` (`REGEN PASS`).
3. **Deterministic Route-Registration Order & Function Names:** Calling `mount_meta_routes` -> `mount_seller_sidecar_routes` -> `mount_domain_close_routes` with identical route paths, HTTP methods, endpoint function names, parameter annotations, summaries, and tags keeps the complete FastAPI route table (61 total routes across `create_omni_one_app()`) and generated `app.openapi()` schema **100% bit-for-bit identical**.
4. **Complete Backward-Compatible Facade (`src/omni_one/api/ops.py`):** Re-exports both legacy names (`setup_ops_routes`, `prometheus_text`, `COUNTERS`, `bump`, internal `_resolve_*` / `_UPLOAD_*` helpers) and canonical modular names (`mount_ops_routes`, `render_metrics`, `OPENAPI_TAGS`, `DOMAIN_CLOSES`, `mount_meta_routes`, `mount_seller_sidecar_routes`, `mount_domain_close_routes`).

### Architecture Comparison Summary

| Criterion | Monolithic `api/ops.py` (1,678 LOC) | FastAPI `APIRouter` Rewrite (Prefix/Name Churn) | **Thin Facade + Cohesive Route Mounters (Chosen)** |
|---|---|---|---|
| Backward compatibility (`fastapi_app.py`, tests, SDKs) | Preserved | Risk of `operationId` / tag / import drift | **100% preserved** (bit-for-bit `app.openapi()` parity) |
| Singleton `COUNTERS` identity (`len == 20`) | Single module | Risk of split registries | **Guaranteed** (`ops.COUNTERS is meta.COUNTERS`) |
| Parallel multi-workstream route additions | High merge contention | Good | **High** (isolated `meta`, `seller_sidecars`, `domain_closes`) |
| Selective mounting in focused unit tests | Requires mounting all 36 routes | Supported | **Supported** (`mount_meta_routes`, `mount_domain_close_routes`, etc.) |
| Consistency across MCP, CLI, and REST API | Asymmetric (only 2 of 3 modular) | Divergent pattern | **Unified Triple-Facade Architecture** |

---

## Consequences

### Positive
- **96.1% reduction in facade size:** `src/omni_one/api/ops.py` shrinks from **1,678 LOC** to **65 LOC**, matching `src/omni_one/cli.py` (149 LOC) and `src/omni_one/mcp_server.py` (183 LOC).
- **Zero-risk OpenAPI and SDK continuity:** All 61 application routes, `app.openapi()` JSON, `/api/v1/openapi-tags`, `/metrics`, `/health` (`version == "1.0.0"`), and `sdks/gen/regen.py` remain bit-for-bit unchanged.
- **Clean parallel workstream ownership:** Adding new Seller OS sidecars edits `seller_sidecars.py` without touching observability (`meta.py`) or domain close packs (`domain_closes.py`), and vice versa.
- **Direct unit composability:** Any route group can be mounted independently onto an isolated `FastAPI()` instance in tests.

### Trade-offs & Mitigations
- **`seller_sidecars.py` remains the largest route file (1,457 LOC):** Because Seller OS hosts 22 endpoints spanning v2.0–v2.6 sidecars, `seller_sidecars.py` carries the bulk of endpoint request validation. *Mitigation:* Keeping all `/api/v1/seller/*` endpoints together preserves exact contiguous registration order and shared close/upload helpers today; if future releases add further sidecar families, `seller_sidecars.py` can itself sub-delegate to focused sub-mounters behind `mount_seller_sidecar_routes(app)` without altering `api/ops.py` or `api/routes/__init__.py`.
- **Dual-name aliases (`setup_ops_routes` / `mount_ops_routes`, `prometheus_text` / `render_metrics`):** Maintaining aliases adds minor export surface. *Mitigation:* Aliases point to the exact same function objects (zero duplicated logic) and are statically verified via `__all__`, `ruff`, and `mypy`.

---

## Verification

| Invariant | Source Location | Enforcing Tests / Checks |
|---|---|---|
| Singleton `COUNTERS` (`len == 20`), `OPENAPI_TAGS` (`len == 9`), `closes` (`len == 12`), MCP metadata (`src/omni_one/mcp_server.py`) | `src/omni_one/api/ops.py`, `src/omni_one/api/routes/meta.py` | `tests/unit/test_api_v21_sidecars.py` (`test_invariants_counters_tags_closes_and_mcp_metadata`) |
| All 22 Seller OS close + v2.0–v2.6 sidecar routes, upload limits, path guards, CSV/HTML/ZIP/JSON responses | `src/omni_one/api/routes/seller_sidecars.py` | `tests/unit/test_api_v21_sidecars.py`, `tests/unit/test_api_seller_matrix.py`, `tests/unit/test_api_close_contract.py` |
| Prometheus `/metrics`, engine endpoints, `/health` (`version == "1.0.0"`), and 11 domain closes + `/api/v1/auto/close` | `src/omni_one/api/routes/meta.py`, `src/omni_one/api/routes/domain_closes.py`, `src/omni_one/api/fastapi_app.py` | `tests/unit/test_api_engine_matrix.py`, `tests/unit/test_api_close_contract.py` |
| OpenAPI snapshot & multi-language SDK conformance (`REGEN PASS`) | `sdks/gen/regen.py`, `sdks/gen/openapi_snapshot.json` | `python3 sdks/gen/regen.py` |
| Static typing, lint cleanliness, and Markdown link integrity | `src/omni_one/api/ops.py`, `src/omni_one/api/routes/`, `docs/adr/` | `ruff check`, `mypy`, `python3 scripts/check_docs_links.py` |

```bash
ruff check src/omni_one/api/ops.py src/omni_one/api/routes
mypy src/omni_one/api/ops.py src/omni_one/api/routes
PYTHONPATH=src python3 -m pytest \
  tests/unit/test_api_v21_sidecars.py \
  tests/unit/test_api_seller_matrix.py \
  tests/unit/test_api_engine_matrix.py \
  tests/unit/test_api_close_contract.py -q
python3 sdks/gen/regen.py
python3 scripts/check_docs_links.py
```
