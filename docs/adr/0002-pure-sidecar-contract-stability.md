# ADR-0002: Pure-Sidecar Isolation & Golden Contract Stability

- **Status:** Accepted
- **Date:** 2026-10-18
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0001](./0001-zero-llm-arithmetic.md), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md), [ADR-0004](./0004-lock-free-atomic-snapshots.md)

---

## Status

**Accepted** — Strictly enforced for all v2.1+ adoption capabilities, HTTP sidecar routes, Python/TypeScript/Go SDKs, and MCP resources.

---

## Context

As Omni-One expanded from a core Daily Close engine (v1/v2.0) into an end-to-end Adoption OS (v2.1+: Safe-to-Spend Tax & Cash Reserve Vault, zero-CDN Morning Brief HTML digests, zero-PII Selective-Disclosure Proof Certificates, Persistent Action Done-Lists, debounced Folder Watchers, and MCP client installers), a classic financial-systems hazard emerged:

- **Silent digest invalidation:** Any new key injected into `close_accounting_payload()` (`src/omni_one/core/proof.py`) changes `close_digest` for identical historical inputs, breaking longitudinal audit verification and cross-version recomputation.
- **Golden KPI drift:** Coupling tax projections, checklist state, or presentation metadata into `build_daily_close()` risks altering canonical outputs (e.g., Seed-42 golden numbers: `GMV = $274.00`, `fees = $16.71`, `shipping = $24.00`, `cogs = $64.20`, `true_profit = $169.09`, `margin_pct = 61.7%`, `orders = 8`, `money_at_risk_usd = $102.75`).
- **Multi-language SDK & API breakage:** Downstream consumers rely on pinned JSON contracts across FastAPI endpoints, `tests/fixtures/close_schema.json`, the Python SDK (`src/omni_one/client.py`), TypeScript SDK (`sdks/ts/src/index.ts`), Go SDK (`sdks/go/client.go`), and operational telemetry invariants (`20` ops counters in `src/omni_one/api/ops.py`, `9` OpenAPI tags, `12` close domains).

---

## Decision

Omni-One enforces the **Pure-Sidecar Isolation Invariant**:

1. **Freeze `build_daily_close()` accounting output and `close_accounting_payload()`:**
   - `build_daily_close()` (`src/omni_one/packs/seller_close.py`) remains the single deterministic accounting kernel. New v2.1+ features do **not** add fields to its KPI dictionary or mutate its return payload.
   - `close_accounting_payload(close)` (`src/omni_one/core/proof.py`) hashes strictly the canonical accounting projection:
     `shop`, `locale`, `headline`, `kpis`, `do_today`, `reorder_sheet`, `reply_queue`, `money_leaks`, `listing_fixes`, `po_draft`, plus optional `sku_pnl`, `payout_reconciliation`, and `health_score`.
   - Volatile or operational metadata (`date`, `proof`, `memory`, `ingest_report`, checklist state, tax assumptions) is excluded from `close_accounting_payload()` so re-running identical exports yields an identical `close_digest`.
2. **Ship v2.1+ capabilities as pure read-only sidecar modules:**
   Every adoption feature is implemented as an independent module under `src/omni_one/packs/` that consumes an immutable `close` and/or `proof` dict and emits separate artifacts or isolated state:

   | Sidecar Module | Inputs Consumed | Outputs Produced | Mutates `close_accounting_payload`? |
   |---|---|---|---|
   | `src/omni_one/packs/tax_cash_reserve.py` | `close` dict + rate/cash params | Deterministic tax escrow, IRS due countdown, Safe-to-Spend dict | **No** |
   | `src/omni_one/packs/digest_html.py` | `close`, optional `tax_reserve`, `checklist`, `proof` | Standalone `<55 KB` zero-CDN `morning_brief.html` | **No** |
   | `src/omni_one/packs/proof_card.py` | `proof` dict + `claim_id` | Zero-PII selective-disclosure JSON + offline HTML certificate | **No** |
   | `src/omni_one/packs/action_checklist.py` | `close` + optional `tax_reserve` | Persistent per-shop `data/checklists/<slug>.json` | **No** |
   | `src/omni_one/packs/watcher.py` | Watch folder path + `out_dir` | Orchestrates `build_daily_close` + `write_close_bundle` + latest snapshot | **No** |
   | `src/omni_one/packs/mcp_install.py` | Target AI client config path | Atomic fail-closed JSON merge + `.bak.<UTC>` backup | **No** |

3. **Additive bundle & API surfaces preserve existing contracts:**
   - `write_close_bundle()` (`src/omni_one/packs/seller_close.py`) writes `morning_brief.html` alongside the existing bundle files (opt-out via `include_html=False`) without touching `close.json` or `proof.json` digests.
   - New HTTP capabilities expose dedicated sidecar routes (`/api/v1/seller/prove`, `/api/v1/seller/digest.html`, `/api/v1/seller/tax-reserve`, `/api/v1/seller/checklist`) and corresponding `OmniOneClient` methods (`src/omni_one/client.py`) without altering existing close route payloads or breaking pinned ops counters (`len(COUNTERS) == 20`).

---

## Consequences

### Positive
- **Zero-regression feature velocity:** New user-facing workflows ship rapidly in isolated sidecar modules with zero risk of breaking golden KPIs, accountant CSV parsers, or VCP digest verification.
- **Cross-version cryptographic continuity:** Historical `proof.json` files verified against `close.json` continue passing `verify_close_bundle(..., recompute=True)` across minor releases.
- **Composable, independently testable units:** Each sidecar has a small, pure function surface (`compute_tax_cash_reserve`, `render_morning_brief_html`, `build_selective_disclosure`, `ActionChecklist.extract_items`) that can be invoked from CLI, FastAPI, Python SDK, or MCP with identical behavior.
- **Stable cross-language SDKs:** TypeScript (`sdks/ts/`) and Go (`sdks/go/`) clients never break when adoption sidecars evolve.

### Trade-offs & Mitigations
- **Multiple artifacts / endpoints instead of one monolithic JSON blob:** Callers wanting both Daily Close accounting and Tax Reserve or Checklist state either invoke the dedicated sidecar endpoint/function or consume the rendered `morning_brief.html` / MCP resources. *Mitigation:* `OmniOneClient.local()`, FastAPI routes, CLI subcommands, and MCP tools expose uniform one-call entrypoints that compose sidecars automatically from the latest snapshot.
- **Disciplined review boundary for schema changes:** Legitimate future accounting schema changes (e.g., a hypothetical VCP v2) require an explicit version bump (`VCP_VERSION`) rather than ad-hoc key additions to `close_accounting_payload()`. *Mitigation:* Contract tests fail immediately if required keys or golden numbers drift.

---

## Verification

| Invariant | Source Location | Enforcing Tests |
|---|---|---|
| Canonical `close.json` schema & required keys | `src/omni_one/packs/seller_close.py`, `tests/fixtures/close_schema.json` | `tests/unit/test_contract_close.py`, `tests/unit/test_api_close_contract.py` |
| Python + TypeScript + Go SDK golden shape parity (`Profit $169.09`, `orders == 8`) | `src/omni_one/client.py`, `sdks/ts/src/index.ts`, `sdks/go/client.go` | `tests/unit/test_sdk_contract.py` |
| `close_digest` ignores volatile metadata & bundle with `morning_brief.html` still passes VCP recompute | `src/omni_one/core/proof.py` (`close_accounting_payload`), `src/omni_one/packs/seller_close.py` (`write_close_bundle`) | `tests/unit/test_proof_vcp.py::test_close_digest_ignores_volatile_fields`, `tests/unit/test_digest_and_proof_card.py` |
| Sidecar HTTP routes, SDK parity, and pinned counters/tags/closes (`20`/`9`/`12`) | `src/omni_one/api/ops.py`, `src/omni_one/api/fastapi_app.py`, `src/omni_one/client.py` | `tests/unit/test_api_v21_sidecars.py` |
| Pure tax reserve sidecar determinism | `src/omni_one/packs/tax_cash_reserve.py` | `tests/unit/test_tax_cash_reserve.py` |

```bash
PYTHONPATH=src python3 -m pytest \
  tests/unit/test_contract_close.py \
  tests/unit/test_sdk_contract.py \
  tests/unit/test_api_v21_sidecars.py \
  tests/unit/test_tax_cash_reserve.py \
  tests/unit/test_digest_and_proof_card.py -q
```
