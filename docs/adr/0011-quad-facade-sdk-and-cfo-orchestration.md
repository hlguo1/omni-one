# ADR-0011: Quad-Facade Python SDK Architecture & Autonomous CFO Brief Orchestration

- **Status:** Accepted
- **Date:** 2026-12-07
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0001](./0001-zero-llm-arithmetic.md), [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md), [ADR-0007](./0007-portfolio-merkle-consolidation.md), [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md)

---

## Status

**Accepted** — Completes Omni-One's **Quad-Facade Modular Architecture** across all four user-facing surfaces and establishes the **Autonomous CFO Brief Orchestration** pattern for composing 10+ pure deterministic sidecars into a single RFC-6962 Merkle-sealed executive brief with zero LLM arithmetic:

1. **MCP Surface (v2.3+):** `src/omni_one/mcp_server.py` (194-line facade) -> `src/omni_one/mcp/` (`common.py`, `protocol.py`, `tools.py`, `resources.py`, `prompts.py`, `__init__.py`).
2. **CLI Surface (v2.6+):** `src/omni_one/cli.py` (158-line facade) -> `src/omni_one/cli_commands/` (`common.py`, `core_ops.py`, `sidecars.py`, `mcp_cli.py`, `closes.py`, `__init__.py`).
3. **REST API Surface (v2.7+):** `src/omni_one/api/ops.py` (65-line facade) -> `src/omni_one/api/routes/` (`meta.py`, `seller_sidecars.py`, `domain_closes.py`, `__init__.py`).
4. **Python SDK Surface (v3.0):** `src/omni_one/client.py` (52-line facade) -> `src/omni_one/sdk/` (`transport.py`, `core_closes.py`, `finance_sidecars.py`, `ops_sidecars.py`, `__init__.py`).

---

## Context

By v2.8, [ADR-0008](./0008-modular-cli-and-mcp-facades.md) and [ADR-0009](./0009-triple-facade-api-modularization.md) had decomposed three of Omni-One's four external surfaces (MCP, CLI, and REST API) into thin backward-compatible facades over cohesive domain packages. Only the fourth user-facing surface — the local-first Python SDK in `src/omni_one/client.py` — remained a single-file monolith.

Two converging architectural pressures in v3.0 required resolving both SDK modularity and multi-sidecar executive synthesis together:

1. **Monolithic Python SDK (`1,952 LOC` in `src/omni_one/client.py`):**
   - A single `OmniOneClient` class housed **49 methods** spanning four distinct concerns: HTTP/local transport (`__init__`, `local`, `is_local`, `_headers`, `_post`, `_post_text`, `_get`, `_local_close_and_proof`), Seller OS + 12 domain closes (`briefing_demo`..`rollup_close`, `auto`), v2.0–v2.3 finance/VCP/ledger/audit-packet/FX sidecars (12 methods), and v2.4–v2.8 operational/treasury/pricing/landed-cost/liquidation sidecars (10 methods).
   - Every new sidecar or orchestration workflow had to modify the same ~2,000-line file, creating merge contention across parallel workstreams and forcing `# type: ignore` workarounds (`_local` attribute assignment, optional-path narrowing) under `mypy` (`check_untyped_defs = true`).
   - Meanwhile, downstream callers, notebooks, CI contract suites (`tests/unit/test_sdk_contract.py`, `tests/unit/test_api_v21_sidecars.py`, `tests/unit/test_daily_close.py`, `tests/integration/test_v2_api_cli.py`), and docs depend on `from omni_one.client import OmniOneClient`, `OmniOneClient.local()`, monkeypatchable instance transport hooks (`_post`, `_post_text`, `_get`), bit-for-bit local/HTTP parity, and sub-`0.25s` warning-free cold imports.

2. **Fragmented Executive Synthesis Across 10+ Pure Sidecars:**
   - By v2.8+, Omni-One's pure-sidecar catalog ([ADR-0002](./0002-pure-sidecar-contract-stability.md)) had expanded to over a dozen independent deterministic engines (`tax_cash_reserve`, `accounting_ledger`, `close_diff`, `audit_packet`, `fx_normalize`, `margin_sentinel`, `fee_auditor`, `portfolio_consolidator`, `cash_runway`, `cohort_ltv`, `tax_season`, `pricing_optimizer`, `landed_cost`, `dead_stock`, plus v3.0 ad-spend/ROAS attribution).
   - Asking a founder, CPA, or MCP AI agent to invoke 10+ tools sequentially and mentally reconcile conflicting priorities ("Should I clear dead stock, fix a fee overcharge, adjust SKU pricing, hold cash for Q2 Form 1040-ES, or cut negative-ROAS ad campaigns first?") introduces two failure modes:
     - **LLM arithmetic hallucination:** Leaving an AI host to sum dollar impacts, cross-rank priorities, or derive composite health scores across 10 tool responses violates [ADR-0001](./0001-zero-llm-arithmetic.md).
     - **Fragmented provenance:** Ten separate JSON payloads lack a single cryptographic digest binding the complete executive briefing to the exact underlying close and sidecar outputs.

---

## Decision

Omni-One adopts two coordinated v3.0 architectural standards:

1. **Quad-Facade Modular Architecture** completing the thin-facade + domain-package pattern across the Python SDK (`src/omni_one/client.py` -> `src/omni_one/sdk/`).
2. **Autonomous CFO Brief Orchestration** defining a deterministic, zero-LLM-arithmetic fan-out/fan-in composition layer over 10+ pure sidecars sealed with a single RFC-6962 Merkle root.

### 1. Quad-Facade Modular Architecture Across All Four Surfaces

```text
  External Callers / Protocols            Thin Facades (52–194 LOC)          Cohesive Domain Packages
  ────────────────────────────            ─────────────────────────          ────────────────────────
  python -m omni_one.mcp_server  ──┐
  Claude / Cursor / Windsurf     ──┼──▶  src/omni_one/mcp_server.py  ──▶   src/omni_one/mcp/
  from omni_one.mcp_server ...   ──┘      (194 LOC facade + stdio)           common, protocol, tools,
                                                                             resources, prompts, __init__

  omni-one (pyproject script)    ──┐
  python -m omni_one.cli ...     ──┼──▶  src/omni_one/cli.py         ──▶   src/omni_one/cli_commands/
  collect_cli_commands(app)      ──┘      (158 LOC facade + Typer)           common, core_ops, sidecars,
                                                                             mcp_cli, closes, __init__

  create_omni_one_app()          ──┐
  uvicorn / TestClient / SDKs    ──┼──▶  src/omni_one/api/ops.py     ──▶   src/omni_one/api/routes/
  from omni_one.api.ops import   ──┘      (65 LOC facade + re-exports)       meta, seller_sidecars,
                                                                             domain_closes, __init__

  from omni_one.client import    ──┐
  OmniOneClient.local()          ──┼──▶  src/omni_one/client.py      ──▶   src/omni_one/sdk/
  OmniOneClient("http://...")    ──┘      (52 LOC facade + re-exports)       ├── transport.py        (131 LOC)
                                                                             ├── core_closes.py      (264 LOC)
                                                                             ├── finance_sidecars.py (614 LOC)
                                                                             ├── ops_sidecars.py   (1,006 LOC)
                                                                             └── __init__.py          (39 LOC)
```

### 2. Python SDK Mixin Decomposition (`src/omni_one/sdk/`)

- **`transport.py` (131 LOC) — `OmniOneTransportBase` (aliased `OmniOneTransportMixin`):**
  - Declares explicit typed instance attributes (`base_url: str`, `api_key: str | None`, `timeout: float`, `_local: bool`) and generic `@classmethod def local(cls: type[_TClient]) -> _TClient` using `TypeVar("_TClient", bound="OmniOneTransportBase")` for Python 3.10+ compatibility.
  - Owns `__init__`, `local`, `is_local`, `_headers`, `_post`, `_post_text`, `_get`, and `_local_close_and_proof`.
  - Every domain mixin inherits directly from `OmniOneTransportBase`, giving `mypy` (`check_untyped_defs = true`) full static visibility of transport attributes and methods with **zero `# type: ignore` comments** across the entire SDK package.
  - Keeps `httpx` and all `omni_one.packs.*` imports function-local so importing `omni_one` or `omni_one.client` performs zero heavy I/O and completes well below the `0.25s` cold-start gate.
- **`core_closes.py` (264 LOC) — `CoreClosesMixin(OmniOneTransportBase)`:**
  - Seller OS entrypoints (`briefing_demo`, `briefing_folder`, `scenarios_run`, `operations`, `analyze`, `health`, `export_csv`), daily `close`, all 10 domain close packs (`pipeline_close`, `vision_close`, `micro_close`, `revops_close`, `ops_close`, `returns_close`, `cashflow_close`, `reputation_close`, `forecast_close`, `rollup_close`), and `auto`.
- **`finance_sidecars.py` (614 LOC) — `FinanceSidecarsMixin(OmniOneTransportBase)`:**
  - VCP verification, counterfactual simulation, longitudinal memory, and v2.1–v2.3 accounting/proof engines (`verify_close`, `simulate_profit`, `close_history`, `prove_claim`, `tax_cash_reserve`, `morning_digest_html`, `checklist`, `accounting_ledger`, `diff_closes`, `audit_packet`, `verify_audit_packet`, `fx_normalize`).
- **`ops_sidecars.py` (1,006 LOC) — `OpsSidecarsMixin(OmniOneTransportBase)`:**
  - v2.4–v2.8+ operational, treasury, tax-season, pricing, landed-cost, and liquidation sidecars (`margin_sentinel`, `notify_payload`, `fee_audit`, `consolidate_portfolio`, `simulate_cash_runway`, `analyze_cohorts`, `reconcile_tax_season`, `optimize_pricing`, `compute_landed_costs`, `analyze_dead_stock`), and the natural home for v3.0+ orchestrated advisory methods.
- **`__init__.py` (39 LOC) — Deterministic Mixin Composition:**
  - Composes a clean, conflict-free C3 MRO:
    ```python
    class OmniOneClient(
        OpsSidecarsMixin,
        FinanceSidecarsMixin,
        CoreClosesMixin,
        OmniOneTransportBase,
    ):
        ...
    ```
  - Exports `OmniOneClient` alongside all mixins (`OmniOneTransportBase`, `OmniOneTransportMixin`, `CoreClosesMixin`, `FinanceSidecarsMixin`, `OpsSidecarsMixin`) in an explicit sorted `__all__`.
- **Backward-Compatible Facade (`src/omni_one/client.py`, 52 LOC):**
  - Re-exports `OmniOneClient` (with `__all__ = ["OmniOneClient"]`) and mixin aliases verbatim from `omni_one.sdk`.
  - Preserves bit-for-bit compatibility for all 49 method signatures, defaults, docstrings, descriptor types, instance-level monkeypatching (`monkeypatch.setattr(http_sdk, "_post", ...)`), and local/HTTP parity.

### 3. Autonomous CFO Brief Orchestration Pattern

To synthesize Omni-One's 10+ pure deterministic sidecars into a single executive decision artifact without breaking [ADR-0001](./0001-zero-llm-arithmetic.md) (Zero-LLM Arithmetic), [ADR-0002](./0002-pure-sidecar-contract-stability.md) (Pure-Sidecar Isolation), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md) (VCP v1), or [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md) (Zero-Penny-Drift Integer Minor Units), Omni-One establishes the **Autonomous CFO Brief Orchestrator** pattern:

```text
                        Single Canonical Daily Close + VCP Proof
                     (build_daily_close + build_close_proof, run ONCE)
                                            │
        ┌───────────────────────────────────┼───────────────────────────────────┐
        ▼                                   ▼                                   ▼
  Treasury & Tax Pillar             Margin & Unit-Econ Pillar         Growth & Working-Capital Pillar
  ├── tax_cash_reserve              ├── margin_sentinel               ├── cohort_ltv (zero-PII RFM)
  ├── accounting_ledger             ├── fee_auditor                   ├── pricing_optimizer (bundles)
  ├── cash_runway (30–60d)          ├── landed_cost (Hamilton)        ├── dead_stock (5-tier ladder)
  └── tax_season (1099-K/Sched C)   └── fx_normalize / close_diff     └── ad_roas / blended MER (v3.0)
        │                                   │                                   │
        └───────────────────────────────────┼───────────────────────────────────┘
                                            ▼
                     Deterministic Fan-In Synthesis (Pure Python, $0.0)
                     ├── Exact integer minor-unit dollar impact ranking
                     ├── Composite CFO Health & Solvency Scorecard (rule-based)
                     ├── Conflict-free Prioritized Executive Action Queue
                     ├── Per-sidecar execution status (ok / skipped / degraded)
                     └── RFC-8785 JCS + RFC-6962 Merkle Seal (`cfo_merkle_root`)
                                            │
                                            ▼
             Uniform Quad-Facade Delivery (MCP · CLI · REST API · Python SDK)
             [JSON | Markdown | Terminal | Self-Contained Print-Ready HTML]
```

Five architectural invariants govern every Autonomous CFO Brief orchestration:

1. **Compute-Once Anchor Close + Read-Only Fan-Out:** The orchestrator ingests/resolves the base Daily Close and its VCP proof once, then passes read-only inputs to each participating pure sidecar. Sidecars never mutate the anchor close and never import one another in cycles; every sidecar remains independently invocable and testable.
2. **100% Deterministic Synthesis & Zero LLM Arithmetic:** Every executive KPI, total recoverable cash opportunity, runway solvency status, composite CFO health score, and dollar-ranked priority queue is computed strictly in pure Python using integer minor units / `Decimal` (`ROUND_HALF_UP`). An LLM or MCP host may read the finalized executive brief to answer conversational follow-ups, but performs **zero** aggregation or ranking math.
3. **Fault-Isolated Graceful Degradation:** Each sidecar stage executes behind an explicit input-availability & error boundary, recording `status` (`"ok"`, `"skipped"`, or `"degraded"`) and an explicit provenance note. Missing optional feeds (e.g., no historical close series for Margin Sentinel, or no ad-spend CSV for ROAS attribution) produce deterministic `"skipped"` entries rather than fabricated estimates or whole-brief failures.
4. **Hierarchical RFC-6962 Executive Merkle Seal:** Following [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md) and [ADR-0007](./0007-portfolio-merkle-consolidation.md), each executed sidecar summary is canonicalized via RFC-8785 JCS (`canonical_json_bytes`), hashed with the RFC-6962 leaf prefix (`0x00`), and folded with internal node prefix (`0x01`) into a single `cfo_merkle_root` anchored to the base close's `close_digest` and `chain_hash`. Any recipient (board advisor, CPA, lender, or MCP client) can verify the entire executive brief or selectively verify a single pillar via an $O(\log K)$ Merkle inclusion proof offline.
5. **Single-Submodule Quad-Facade Wiring:** Exposing the orchestrated CFO brief across all four surfaces modifies only one focused module per facade (`src/omni_one/mcp/tools.py`, `src/omni_one/cli_commands/sidecars.py`, `src/omni_one/api/routes/seller_sidecars.py`, `src/omni_one/sdk/ops_sidecars.py`) while leaving all four top-level entrypoints (`mcp_server.py`, `cli.py`, `api/ops.py`, `client.py`) thin and stable.

### Architecture Comparison Summary

| Criterion | Monolithic `client.py` (1,952 LOC) | Separate Client Classes per Domain | **Typed Mixin Package + Thin Facade (Chosen)** |
|---|---|---|---|
| Backward compatibility (`from omni_one.client import OmniOneClient`) | Preserved | **Broken** (forces multi-client instantiation) | **100% preserved** (single `OmniOneClient` surface) |
| Static typing (`mypy check_untyped_defs = true`) | Required `# type: ignore` workarounds | Clean | **Clean, zero `# type: ignore`** via `OmniOneTransportBase` |
| Parallel workstream ownership across SDK domains | High merge contention | Good | **High** (isolated `transport`, `core_closes`, `finance_sidecars`, `ops_sidecars`) |
| Test monkeypatching (`monkeypatch.setattr(sdk, "_post", ...)`) | Works | Requires patching each sub-client | **100% preserved** (single instance MRO) |
| Architectural parity across all 4 surfaces | Asymmetric (3 of 4 modular) | Divergent pattern | **Unified Quad-Facade Architecture** |

---

## Consequences

### Positive
- **97.3% reduction in SDK facade size:** `src/omni_one/client.py` shrinks from **1,952 LOC** to **52 LOC**, completing the **Quad-Facade Modular Architecture** alongside `mcp_server.py` (194 LOC), `cli.py` (158 LOC), and `api/ops.py` (65 LOC).
- **Zero-suppression static typing:** `mypy src/omni_one/client.py src/omni_one/sdk` passes with `check_untyped_defs = true` and **zero `# type: ignore` directives**, while `OmniOneClient.local()` preserves exact concrete return type inference via `_TClient`.
- **Bit-for-bit contract preservation:** All 49 SDK methods, parameter defaults, annotations, docstrings, local/HTTP parity guarantees, and multi-language SDK schema contracts (`sdks/ts`, `sdks/go`) remain unchanged, with cold `import omni_one` and `from omni_one.client import OmniOneClient` both well under `0.25s` and warning-free.
- **Verifiable single-shot executive intelligence:** The Autonomous CFO Brief Orchestration pattern eliminates multi-tool LLM math drift by collapsing 10+ pure sidecars into one deterministic, fault-isolated, RFC-6962 Merkle-sealed executive artifact.

### Trade-offs & Mitigations
- **Multiple inheritance MRO discipline:** Composing `OmniOneClient` from three domain mixins over `OmniOneTransportBase` requires avoiding method-name collisions across mixins. *Mitigation:* Mixins have strictly disjoint domain boundaries (`core_closes`, `finance_sidecars`, `ops_sidecars`), zero cross-mixin state mutations, and static verification via `mypy` + contract/parity tests.
- **`ops_sidecars.py` is the largest SDK mixin (1,006 LOC):** It carries 10 v2.4–v2.8 operational/advisory sidecar wrappers with local/HTTP validation parity. *Mitigation:* If v3.x adds further advisory or orchestration clusters, `ops_sidecars.py` can itself compose a dedicated `advisory_sidecars.py` mixin into `OmniOneClient` without changing `src/omni_one/client.py` or any caller import.
- **Orchestrator fan-out latency:** Running 10+ pure sidecars in a single CFO brief call executes more work than a single sidecar. *Mitigation:* Because every sidecar runs strictly in-process on the single anchor close with pure Python stdlib math (zero network calls, zero LLM calls, zero redundant folder ingest), full 10+ sidecar orchestration completes in tens of milliseconds on a laptop.

---

## Verification

| Invariant | Source Location | Enforcing Tests / Checks |
|---|---|---|
| Thin SDK facade (`52 LOC`) & 4 typed mixin modules with zero `# type: ignore` | `src/omni_one/client.py`, `src/omni_one/sdk/` (`transport.py`, `core_closes.py`, `finance_sidecars.py`, `ops_sidecars.py`, `__init__.py`) | `ruff check src/omni_one/client.py src/omni_one/sdk`, `mypy src/omni_one/client.py src/omni_one/sdk` |
| Cold import latency (`< 0.25s`) & zero warnings | `src/omni_one/__init__.py`, `src/omni_one/client.py`, `src/omni_one/sdk/` | `python3 -W error::UserWarning -W error::DeprecationWarning:omni_one -c "import omni_one"` |
| Cross-language SDK close schema & citation preservation | `src/omni_one/sdk/core_closes.py`, `sdks/ts/`, `sdks/go/` | `tests/unit/test_sdk_contract.py`, `tests/unit/test_daily_close.py` |
| Local + HTTP bit-for-bit parity across all v2.0–v2.8 sidecars | `src/omni_one/sdk/finance_sidecars.py`, `src/omni_one/sdk/ops_sidecars.py` | `tests/unit/test_api_v21_sidecars.py`, `tests/integration/test_v2_api_cli.py` |
| Quad-Facade ADR index & relative Markdown link integrity | `docs/adr/0011-quad-facade-sdk-and-cfo-orchestration.md`, `docs/adr/README.md` | `python3 scripts/check_docs_links.py` |

```bash
ruff check src/omni_one/client.py src/omni_one/sdk
mypy src/omni_one/client.py src/omni_one/sdk
PYTHONPATH=src python3 -W error::UserWarning -W error::DeprecationWarning:omni_one \
  -c "import time; t0=time.perf_counter(); import omni_one; dt=time.perf_counter()-t0; print(f'cold: {dt:.4f}s'); assert dt < 0.25"
PYTHONPATH=src python3 -m pytest \
  tests/unit/test_sdk_contract.py \
  tests/unit/test_api_v21_sidecars.py \
  tests/unit/test_daily_close.py \
  tests/integration/test_v2_api_cli.py -v
python3 scripts/check_docs_links.py
```
