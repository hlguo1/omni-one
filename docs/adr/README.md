# Architecture Decision Records (ADRs)

This directory documents the foundational architectural decisions that govern Omni-One's correctness, cryptographic verifiability, zero-cost determinism, contract stability, and local multi-process concurrency.

Each ADR follows the lightweight **Status / Context / Decision / Consequences / Verification** format and links directly to the source modules and automated test suites enforcing every invariant.

## Decision Index

| ID | Decision | Status | Core Modules |
|---|---|---|---|
| [ADR-0001](./0001-zero-llm-arithmetic.md) | **Zero-LLM Arithmetic & `$0.0` Default Budget Gate** | Accepted | `src/omni_one/core/cost_ledger.py`, `src/omni_one/core/data_processing_pipeline.py`, `src/omni_one/packs/seller_os.py`, `src/omni_one/mcp_server.py` |
| [ADR-0002](./0002-pure-sidecar-contract-stability.md) | **Pure-Sidecar Isolation & Golden Contract Stability** | Accepted | `src/omni_one/packs/seller_close.py`, `src/omni_one/core/proof.py`, `src/omni_one/packs/tax_cash_reserve.py`, `src/omni_one/packs/digest_html.py`, `src/omni_one/packs/proof_card.py` |
| [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md) | **VCP v1: RFC-6962 Merkle Trees, RFC-8785 JCS & Pure-JS FIPS 180-4 Parity** | Accepted | `src/omni_one/core/proof.py`, `src/omni_one/packs/proof_card.py`, `web/accountant/app.js` |
| [ADR-0004](./0004-lock-free-atomic-snapshots.md) | **Lock-Free Atomic Snapshots & DuckDB Contention Isolation** | Accepted | `src/omni_one/infra/store.py`, `src/omni_one/packs/watcher.py`, `src/omni_one/packs/action_checklist.py`, `src/omni_one/packs/close_memory.py` |
| [ADR-0005](./0005-self-verifying-audit-packets.md) | **Self-Verifying Audit Packets & Zero-Dependency Standalone `verify.py`** | Accepted | `src/omni_one/packs/audit_packet.py`, `src/omni_one/core/proof.py`, `src/omni_one/packs/accounting_ledger.py`, `src/omni_one/packs/proof_card.py` |
| [ADR-0006](./0006-robust-mad-iqr-margin-sentinel.md) | **Robust MAD / IQR / OLS Margin Sentinel Over VCP Hash-Chained Closes** | Accepted | `src/omni_one/packs/margin_sentinel.py`, `src/omni_one/packs/close_memory.py`, `src/omni_one/core/proof.py` |
| [ADR-0007](./0007-portfolio-merkle-consolidation.md) | **Hierarchical RFC-6962 Portfolio Merkle Consolidation, Minor-Unit FX Aggregation & Intercompany Elimination** | Accepted | `src/omni_one/packs/portfolio_consolidator.py`, `src/omni_one/packs/fx_normalize.py`, `src/omni_one/core/proof.py`, `src/omni_one/packs/accounting_ledger.py` |
| [ADR-0008](./0008-modular-cli-and-mcp-facades.md) | **Modular Facade + Domain-Package Pattern for CLI & MCP Entrypoints** | Accepted | `src/omni_one/cli.py`, `src/omni_one/cli_commands/`, `src/omni_one/mcp_server.py`, `src/omni_one/mcp/`, `src/omni_one/__init__.py` |
| [ADR-0009](./0009-triple-facade-api-modularization.md) | **Triple-Facade Modular Architecture — REST API Route Decomposition** | Accepted | `src/omni_one/api/ops.py`, `src/omni_one/api/routes/`, `src/omni_one/api/fastapi_app.py` |
| [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md) | **Exact Integer-Minor-Unit Arithmetic & Hamilton Largest-Remainder Apportionment (Zero Penny Drift)** | Accepted | `src/omni_one/packs/accounting_ledger.py`, `src/omni_one/packs/fx_normalize.py`, `src/omni_one/packs/cash_runway.py`, `src/omni_one/packs/tax_season.py`, `src/omni_one/packs/landed_cost.py`, `tests/unit/test_property_invariants_v2.py` |
| [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md) | **Quad-Facade Python SDK Architecture & Autonomous CFO Brief Orchestration** | Accepted | `src/omni_one/client.py`, `src/omni_one/sdk/`, `src/omni_one/api/ops.py`, `src/omni_one/cli.py`, `src/omni_one/mcp_server.py`, `src/omni_one/core/proof.py` |

## Guiding Principles

1. **Deterministic math before probabilistic prose.** Every dollar, margin, reorder quantity, tax reserve, and hash is computed in pure Python and grounded to a verbatim `[file:line]` citation before any model sees it (ADR-0001).
2. **Additive evolution without silent drift.** New adoption capabilities ship as pure sidecar consumers so existing accounting digests, golden KPIs, and multi-language SDKs stay bit-for-bit stable (ADR-0002).
3. **Offline, cross-runtime cryptographic verification.** A third party (accountant, lender, auditor) must be able to verify any close or single-claim disclosure offline in Python, browser Web Crypto, or a double-clicked `file://` HTML certificate with zero external network dependencies (ADR-0003).
4. **Zero-drama local concurrency.** Background watchers, HTTP API servers, MCP stdio servers, and ad-hoc CLI commands must coexist safely on a laptop filesystem without DuckDB write locks or torn JSON reads (ADR-0004).
5. **No vendor lock-in at audit time.** Reproducible Audit Packet `.zip` archives embed a stdlib-only `verify.py` so CPAs, underwriters, and auditors can independently verify manifests, Merkle roots, selective disclosures, and double-entry ledger balance without installing Omni-One (ADR-0005).
6. **Outlier-resistant longitudinal anomaly detection.** Margin erosion and cost shocks across small-shop close histories are detected via deterministic, high-breakdown robust statistics (Median/MAD Modified Z-Score, Tukey IQR fences, and OLS drift slope) anchored to the VCP hash chain — never fragile Gaussian mean/stddev or stochastic LLM guessing (ADR-0006).
7. **Verifiable multi-entity consolidation without rounding drift.** Multi-shop holding-company roll-ups compose child VCP digests into a canonical RFC-6962 `portfolio_merkle_root` with `O(log K)` subsidiary inclusion proofs, exact integer minor-unit FX aggregation (`true_profit == gmv - fees - shipping - cogs`), and profit-neutral symmetric intercompany revenue/COGS elimination (ADR-0007).
8. **Thin backward-compatible facades over cohesive domain packages.** User-facing entrypoints (`omni_one.cli`, `omni_one.mcp_server`) stay small, re-export every public symbol verbatim, preserve `python -m` and Typer introspection contracts, and pair with PEP 562 lazy top-level exports so cold startup remains `< 0.25s` with zero warnings (ADR-0008).
9. **Triple-Facade parity across MCP, CLI, and REST API.** The REST API surface (`omni_one.api.ops` -> `omni_one.api.routes/{meta,seller_sidecars,domain_closes}`) mirrors the CLI and MCP facade pattern while preserving strict singleton `COUNTERS` identity (`len == 20`), canonical `OPENAPI_TAGS` (`len == 9`), exact route-registration order, and bit-for-bit OpenAPI/SDK stability (ADR-0009).
10. **Zero-penny-drift integer minor units & exact rational apportionment.** All financial arithmetic executes in signed integer minor units (`ROUND_HALF_UP`, respecting zero-decimal currencies like `JPY`) with exact `divmod` 4-quarter Form 1040-ES splits, exact `SPLIT_50_50` PO schedules, and exact `fractions.Fraction` Hamilton largest-remainder shared-cost apportionment (`sum(allocated_cents) == total_cents`, zero orphan pennies), continuously proven across 1,800+ seedable algebraic property trials (ADR-0010).
11. **Quad-Facade parity across all 4 surfaces & Merkle-sealed CFO orchestration.** Completing the fourth thin facade (`omni_one.client` -> `omni_one.sdk/{transport,core_closes,finance_sidecars,ops_sidecars}`) unifies MCP, CLI, REST API, and Python SDK behind zero-`# type: ignore`, warning-free, sub-`0.25s` modules while enabling compute-once fan-out/fan-in Autonomous CFO Brief orchestration over 10+ pure sidecars sealed under a single RFC-6962 Merkle root with zero LLM arithmetic (ADR-0011).

## Adding a New ADR

1. Create `docs/adr/NNNN-short-kebab-title.md` using the next sequential number.
2. Include `Status`, `Context`, `Decision`, `Consequences`, and `Verification` sections referencing concrete files and tests.
3. Add a row to the Decision Index table above.
