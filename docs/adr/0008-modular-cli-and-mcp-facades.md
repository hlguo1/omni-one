# ADR-0008: Modular Facade + Domain-Package Pattern for CLI & MCP Entrypoints

- **Status:** Accepted
- **Date:** 2026-12-07
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0001](./0001-zero-llm-arithmetic.md), [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md), [ADR-0004](./0004-lock-free-atomic-snapshots.md)

---

## Status

**Accepted** — Applied uniformly across both major Omni-One interface entrypoints and top-level package startup:

1. **MCP Server Facade (v2.3+):** `src/omni_one/mcp_server.py` (178-line facade) delegating to `src/omni_one/mcp/` (`common.py`, `protocol.py`, `tools.py`, `resources.py`, `prompts.py`, `__init__.py`).
2. **CLI Entrypoint Facade (v2.6+):** `src/omni_one/cli.py` (~145-line facade) delegating to `src/omni_one/cli_commands/` (`common.py`, `core_ops.py`, `sidecars.py`, `mcp_cli.py`, `closes.py`, `__init__.py`).
3. **Top-Level Package Startup:** `src/omni_one/__init__.py` (52-line PEP 562 lazy-export facade) keeping cold `import omni_one` strictly `< 0.25s` with zero warnings.

---

## Context

As Omni-One expanded from a single-close prototype into a local-first Seller OS platform with 12 domain closes, 10 deterministic pure-sidecar analytics packs, 32 MCP tools, 9 concrete `omni://` resources + 2 URI templates, 4 grounded prompts, and 40 top-level CLI commands/groups, two interface modules grew into single-file monoliths:

- `src/omni_one/mcp_server.py` grew past 2,500 lines before v2.3, co-locating JSON-RPC 2.0 framing, legacy line-protocol dispatch, path security guards, 32 tool implementations + JSON Schemas, resource URI routers, and prompt templates in one file.
- `src/omni_one/cli.py` reached 2,056 lines by v2.5, mixing shared Rich rendering helpers, core seller workflows (`onboard`, `close`, `verify`, `watch`, `checklist`), 10 pure-sidecar reporting commands (`prove`, `digest`, `ledger`, `diff`, `audit-packet`, `fx`, `sentinel`, `notify`, `fee-audit`, `portfolio`), the nested `mcp` Typer sub-application, and 11 domain close-pack wrappers (`pipeline-close` .. `rollup-close`, `auto`).

Leaving interface entrypoints as multi-thousand-line monoliths created three concrete engineering risks:

1. **High blast radius and parallel-development contention:** Every new sidecar pack or MCP capability had to edit the same 2,000+ line entrypoint file, inflating code review diff size, causing avoidable merge conflicts across independent workstreams, and discouraging focused unit testing of command wiring.
2. **Hard external entrypoint contracts that cannot break:**
   - Desktop IDE integrations written by `omni-one mcp install` (Claude Desktop, Claude Code, Cursor, Windsurf) invoke `python -m omni_one.mcp_server` directly over stdio.
   - Packaged console scripts in `pyproject.toml` bind `omni-one = "omni_one.cli:main"`, while cron jobs, shell scripts, and tests execute `python -m omni_one.cli ...` and import `from omni_one.cli import app` or `from omni_one.mcp_server import handle_message, TOOLS`.
   - Dynamic shell completion (`src/omni_one/packs/shell_completion.py`) introspects `omni_one.cli.app` via `registered_commands` and `registered_groups` (`collect_cli_commands(app)`); restructuring the CLI into disconnected entrypoints would silently drop commands or subcommand groups from `bash`, `zsh`, and `fish` completions.
3. **Cold-start latency and warning hygiene:** Eagerly importing heavy dependencies (`fastapi`, `uvicorn`, `pandas`, `duckdb`, `matplotlib`, `sklearn`) during top-level package or CLI/MCP module loading causes multi-second CLI startup lag and breaks strict warning gates (`-W error::UserWarning -W error::DeprecationWarning:omni_one`). Meanwhile, stdlib-only sidecars such as `src/omni_one/packs/shell_completion.py` must stay importable without eagerly loading `typer` or `omni_one.cli`.

---

## Decision

Omni-One standardizes on the **Facade + Domain-Package** modularization pattern paired with **PEP 562 lazy top-level exports** and **function-local heavy imports**.

### 1. Unified Facade + Domain-Package Architecture

```text
  External Callers / Entrypoints              Thin Facades (~140–180 LOC)         Cohesive Domain Packages
  ──────────────────────────────              ───────────────────────────         ────────────────────────
  python -m omni_one.mcp_server  ──┐
  Claude / Cursor / Windsurf     ──┼──▶  src/omni_one/mcp_server.py       ──▶  src/omni_one/mcp/
  from omni_one.mcp_server ...   ──┘      (re-exports + __main__ stdio)          ├── common.py     (constants, guards, loaders)
                                                                                 ├── protocol.py   (JSON-RPC 2.0 + legacy stdio)
                                                                                 ├── tools.py      (32 tools + JSON Schemas)
                                                                                 ├── resources.py  (9 resources + 2 templates)
                                                                                 ├── prompts.py    (4 grounded prompts)
                                                                                 └── __init__.py   (package exports)

  omni-one (pyproject script)    ──┐
  python -m omni_one.cli ...     ──┼──▶  src/omni_one/cli.py              ──▶  src/omni_one/cli_commands/
  from omni_one.cli import app   ──┤      (Typer app + register_all +            ├── common.py     (console, tables, loaders)
  collect_cli_commands(app)      ──┘       re-exports + main/__main__)           ├── core_ops.py   (18 core workflow cmds)
                                                                                 ├── sidecars.py   (10 pure-sidecar cmds)
                                                                                 ├── mcp_cli.py    (mcp sub-app: 4 subcmds)
                                                                                 ├── closes.py     (11 close-pack cmds)
                                                                                 └── __init__.py   (register_all_commands)

  import omni_one                ─────▶  src/omni_one/__init__.py         ──▶  PEP 562 __getattr__ / __dir__
                                          (52 LOC; < 0.01s cold import)          (defers server, RAG, router, cache, tasks)
```

### 2. Zero-Breakage Facade Contract Guarantees
Both `src/omni_one/mcp_server.py` and `src/omni_one/cli.py` preserve 100% backward compatibility as thin facades:

- **Stable module execution (`python -m`) & console scripts:**
  - `python -m omni_one.mcp_server` continues invoking `serve_stdio()` directly (`if __name__ == "__main__": serve_stdio()`).
  - `python -m omni_one.cli` and `omni-one` (`omni_one.cli:main` in `pyproject.toml`) continue invoking `main()` -> `app()`.
- **Complete explicit re-exports (`__all__`):**
  - `omni_one.mcp_server` re-exports every protocol constant (`MCP_PROTOCOL_VERSION`, `SUPPORTED_PROTOCOL_VERSIONS`, `SERVER_INFO`, `ZERO_LLM_ARITHMETIC_RULE`), registry (`TOOLS`, `TOOL_SCHEMAS`, `MCP_RESOURCES`, `MCP_RESOURCE_TEMPLATES`, `MCP_PROMPTS`), handler (`handle_message`, `serve_stdio`), all 32 `tool_*` callables, and shared helpers.
  - `omni_one.cli` re-exports `app`, `mcp_app`, `console`, `main`, `register_all_commands`, shared CLI helpers (`_seller_mods`, `_resolve_folder`, `_build_demo_close_bundle_mem`, `_render_checklist_table`, `_load_close_json_cli`, etc.), and every top-level / `mcp` command function verbatim.
- **Explicit registration over import-time mutation:**
  - Command modules under `src/omni_one/cli_commands/` define pure module-level command functions and expose explicit registrars: `register_core_ops(app)`, `register_sidecars(app)`, `register_mcp_commands(app)`, and `register_closes(app)`, composed by `register_all_commands(app)`.
  - `src/omni_one/cli.py` creates `app = typer.Typer(add_completion=False, ...)` and calls `register_all_commands(app)` once. This eliminates circular imports between `cli.py` and submodules and allows unit tests to register any subset of commands onto an isolated `typer.Typer()` instance.
- **Lossless Typer introspection for shell completion:**
  - Because every command is registered directly onto `app` (`app.command(...)`) and `mcp_app` is mounted via `app.add_typer(mcp_app, name="mcp")`, `collect_cli_commands(app)` in `src/omni_one/packs/shell_completion.py` continues seeing the exact same 40 top-level commands/groups and 4 `mcp` subcommands (`inspect`, `install`, `serve`, `uninstall`) without special-casing module paths.
  - The `completion` command binds the registered `app` instance via closure in `register_core_ops(app)`, so both the global `omni_one.cli.app` and custom test apps introspect their own live command tree.

### 3. PEP 562 Lazy Startup & Deferred Heavy Imports
- **Top-level package (`src/omni_one/__init__.py`):** Heavy exports (`app`, `ModelRouter`, `RAGEngine`, `CacheManager`, `SemanticCache`, `TaskManager`) are declared in `_LAZY_EXPORTS` and resolved on first attribute access via PEP 562 `__getattr__` and advertised via `__dir__`. Importing `omni_one` performs only stdlib `importlib` setup and completes in `< 0.01s` (hard-gated below `0.25s` in CI).
- **Deferred pack/engine imports inside commands & tools:** Every command in `src/omni_one/cli_commands/` and every tool in `src/omni_one/mcp/tools.py` imports heavy domain packs, DuckDB stores, FastAPI/Uvicorn, and ML/data dependencies lazily inside function bodies rather than at module import time.
- **Zero-warning cleanliness:** Importing `omni_one`, `omni_one.cli`, `omni_one.cli_commands`, `omni_one.mcp_server`, and `omni_one.mcp` emits zero `UserWarning` and zero `DeprecationWarning`.

### Architecture Comparison Summary

| Criterion | Monolithic Entrypoint (`cli.py` / `mcp_server.py` 2k+ LOC) | Hard Rename to New Package (Remove Legacy Modules) | **Facade + Domain-Package + PEP 562 Lazy Startup (Chosen)** |
|---|---|---|---|
| Backward compatibility (`python -m`, `pyproject` scripts, IDE configs) | Preserved | **Broken** (breaks installed Claude/Cursor configs & scripts) | **100% preserved** (zero migration required) |
| Parallel multi-workstream maintainability & file ownership | Poor (high merge contention) | Good | **High** (bounded ~140–780 LOC domain modules) |
| Dynamic `collect_cli_commands(app)` shell completion parity | Preserved | Requires completion rewrites | **100% identical** (single `Typer` app graph) |
| Cold import time (`import omni_one < 0.25s`) | Vulnerable to import creep | Neutral | **Enforced** (PEP 562 + function-local heavy imports) |
| Static typing (`mypy check_untyped_defs`) & PEP 561 exports | Single file | Breaks downstream type imports | **Clean** (explicit `__all__` across facades & submodules) |

---

## Consequences

### Positive
- **Bounded, cohesive modules:** `src/omni_one/cli.py` dropped from **2,056 LOC** to **~145 LOC** (93% reduction) while delegating cleanly across five focused modules (`common.py`, `core_ops.py`, `sidecars.py`, `mcp_cli.py`, `closes.py`), mirroring `src/omni_one/mcp_server.py` (178 LOC -> `src/omni_one/mcp/`).
- **Zero downstream breakage:** Every console entrypoint (`omni-one`), module invocation (`python -m omni_one.cli`, `python -m omni_one.mcp_server`), desktop IDE MCP config, Python import (`from omni_one.cli import app`), CLI flag, help text, exit code, and shell completion script remains 100% identical.
- **Fast, warning-free startup:** `import omni_one` stays under `0.01s` (`<< 0.25s` gate) with zero `UserWarning` or `DeprecationWarning` emissions, and `shell_completion.py` continues importing without pulling in `typer` or `omni_one.cli`.
- **Isolated composability:** Each `register_*` function can be mounted independently onto a fresh `typer.Typer()` in unit tests without mutating global CLI state.

### Trade-offs & Mitigations
- **Facade re-export synchronization:** Adding a new CLI command or MCP tool requires adding it both to its domain submodule (`cli_commands/*.py` or `mcp/tools.py`) and to the corresponding package `__init__.py` + facade (`cli.py` or `mcp_server.py`). *Mitigation:* Explicit sorted `__all__` lists, `ruff` (`F401`/`I001`), `mypy` (`check_untyped_defs = true`), `omni-one mcp inspect` (8/8 checks), and `test_shell_completion.py` immediately catch any missing export or registration drift.
- **Extra hop when reading code:** A reader opening `cli.py` or `mcp_server.py` jumps one level into `cli_commands/` or `mcp/` to inspect command bodies. *Mitigation:* Domain boundaries are self-evident from filenames (`core_ops`, `sidecars`, `mcp_cli`, `closes`, `common`; `tools`, `resources`, `prompts`, `protocol`, `common`) and documented in each facade's module docstring.

---

## Verification

| Invariant | Source Location | Enforcing Tests / Checks |
|---|---|---|
| CLI modular facade, all flags/options/exit codes & end-to-end subprocess parity | `src/omni_one/cli.py`, `src/omni_one/cli_commands/` (`common.py`, `core_ops.py`, `sidecars.py`, `mcp_cli.py`, `closes.py`, `__init__.py`) | `tests/unit/test_onboard_cli.py`, `tests/unit/test_daily_close.py`, `tests/unit/test_close_i18n_smoke.py`, `tests/integration/test_v2_api_cli.py` |
| Dynamic Typer introspection (`collect_cli_commands(app)`) & `bash -n` syntax parity | `src/omni_one/cli.py`, `src/omni_one/packs/shell_completion.py` | `tests/unit/test_shell_completion.py`, `python3 -m omni_one.cli completion bash \| bash -n` |
| MCP modular facade (`mcp_server.py` -> `mcp/`), 32 tools, 9 resources + 2 templates, 4 prompts | `src/omni_one/mcp_server.py`, `src/omni_one/mcp/` (`common.py`, `protocol.py`, `tools.py`, `resources.py`, `prompts.py`, `__init__.py`) | `tests/unit/test_mcp_jsonrpc.py`, `tests/unit/test_mcp_v21.py`, `python3 -m omni_one.cli mcp inspect` |
| Cold import budget (`< 0.25s`) & zero `UserWarning` / `DeprecationWarning` | `src/omni_one/__init__.py`, `src/omni_one/cli.py`, `src/omni_one/cli_commands/` | Strict warning import gate (`-W error::UserWarning -W error::DeprecationWarning:omni_one`) |
| Static typing & lint cleanliness (`ruff`, `mypy check_untyped_defs = true`) | `src/omni_one/cli.py`, `src/omni_one/cli_commands/`, `src/omni_one/mcp_server.py`, `src/omni_one/mcp/` | `ruff check`, `mypy` |

```bash
ruff check src/omni_one/cli.py src/omni_one/cli_commands src/omni_one/mcp_server.py src/omni_one/mcp
mypy src/omni_one/cli.py src/omni_one/cli_commands src/omni_one/mcp_server.py src/omni_one/mcp
PYTHONPATH=src python3 -W error::UserWarning -W error::DeprecationWarning:omni_one \
  -c "import time; t0=time.perf_counter(); import omni_one; dt=time.perf_counter()-t0; print(f'cold: {dt:.4f}s'); assert dt < 0.25"
PYTHONPATH=src python3 -m pytest \
  tests/unit/test_onboard_cli.py \
  tests/unit/test_daily_close.py \
  tests/unit/test_shell_completion.py \
  tests/unit/test_close_i18n_smoke.py \
  tests/unit/test_mcp_jsonrpc.py -q
PYTHONPATH=src python3 -m omni_one.cli mcp inspect
PYTHONPATH=src python3 -m omni_one.cli completion bash | bash -n
```
