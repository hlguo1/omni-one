# ADR-0001: Zero-LLM Arithmetic & `$0.0` Default Budget Gate

- **Status:** Accepted
- **Date:** 2026-10-15
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md)

---

## Status

**Accepted** — Enforced across the 4-layer core pipeline, Seller OS Daily Close, Verifiable Close Protocol (VCP v1) proof receipts, and MCP v2.1 prompt templates.

---

## Context

Small-business owners, solo merchants, and their bookkeepers evaluate financial tooling on two non-negotiable properties:

1. **Numerical exactness and auditability:** An LLM hallucinating a `$12` COGS error, mis-summing Shopify fees, or inventing a stockout figure destroys trust immediately and creates tax/accounting liability.
2. **Predictable `$0` offline operation:** Micro-sellers cannot incur metered API bills on every daily folder close, nor should their core close stop working on airplane Wi-Fi or without API keys.

Traditional "AI accounting agents" feed raw CSVs directly into a language model and ask it to sum revenue, infer profit, and draft recommendations. That approach fails on four axes simultaneously:

- **Non-determinism:** Identical raw exports yield different numbers across runs, temperatures, and model versions.
- **Unverifiability:** Cryptographic recomputation (`verify_close_bundle(..., recompute=True)`) is impossible when numbers originate from stochastic sampling.
- **Cost & latency blowup:** Tokenizing thousands of order rows burns dollars and seconds on arithmetic Python computes in milliseconds.
- **Data exfiltration risk:** Shipping raw customer names, DMs, and supplier invoices to external cloud inference endpoints violates local-first privacy guarantees.

---

## Decision

Omni-One enforces a hard architectural boundary between **deterministic financial computation** and **optional LLM narration**:

1. **Default `$0.0` LLM budget cap and `mock` mode:**
   - `src/omni_one/core/cost_ledger.py` sets `SELLER_LLM=mock` (`seller_llm_mode()`) and `SELLER_MAX_LLM_USD=0.0` (`budget_ok()`) by default, mirrored in `src/omni_one/engine/apollo.py`.
   - `should_use_live_llm()` returns `False` unless the operator explicitly opts into `SELLER_LLM=google` (with `GOOGLE_API_KEY`/`GEMINI_API_KEY`) or `SELLER_LLM=ollama`, AND cumulative persisted spend in `LocalStore.cost_ledger` remains within `SELLER_MAX_LLM_USD`.
   - Every deterministic run logs a `$0.0` cost entry (`record_cost("seller_briefing_mock", 0.0, ...)`) so the audit ledger proves zero spend.
2. **100% deterministic Python for all arithmetic, anomalies, and citations:**
   - **Layers 1–3 (`src/omni_one/core/layer_1_ingestion.py`, `layer_2_statistical.py`, `layer_3_ml_features.py`, `data_processing_pipeline.py`):** Schema normalization, Z-score/threshold anomaly detection, ML feature ranking, and selective propagation bypass Layer 4 entirely for non-anomalous records and produce an explicit `llm_decision_audit` trail (`skipped_by_selective_propagation`, `not_required`, or `invoked`).
   - **Seller Close Kernel (`src/omni_one/packs/seller_os.py`, `seller_close.py`, `seller_scenarios.py`, `unit_economics.py`, `omnichannel.py`, `tax_cash_reserve.py`):** Computes GMV, channel fees, shipping, invoice-grounded COGS, `true_profit`, margin %, per-SKU contribution margin, order-vs-payout reconciliation, inventory cover days, reorder optimization, profit recovery playbooks, and tax reserve escrows purely in Python with verbatim `[file:line]` citations.
   - **VCP cryptographic attestation (`src/omni_one/core/proof.py`):** Every generated `proof.json` and embedded `close.proof` summary stamps `"deterministic": True` and `"llm_arithmetic": False`.
3. **LLMs are restricted strictly to narrating deterministic outputs:**
   - In `build_seller_briefing()` (`src/omni_one/packs/seller_os.py`), the optional model router is only allowed to draft customer-facing prose for flagged at-risk messages, falling back to grounded deterministic templates (`draft_dm_reply`, `draft_review_reply`, `draft_po_email` in `seller_close.py` and localized variants in `src/omni_one/i18n/drafts.py`).
   - When Layer 4 requires human/LLM synthesis but no live router is configured or reachable (`data_processing_pipeline.py`), Omni-One still returns complete `basic_analytics` plus a compact, deterministic `copy_paste_prompt` (`build_copy_paste_prompt()`) so the user can paste pre-computed facts into any assistant without exposing raw ledgers.
   - Across MCP v2.1 (`src/omni_one/mcp_server.py`), `ZERO_LLM_ARITHMETIC_RULE` is embedded verbatim into all 4 MCP prompt templates (`morning_close_briefing`, `draft_customer_replies`, `draft_supplier_po`, `audit_and_prove_claim`), instructing connected AI clients (Claude Desktop, Cursor, Windsurf) never to calculate, round, or invent dollar amounts, margins, reorder quantities, or hashes.

---

## Consequences

### Positive
- **Bit-for-bit reproducibility:** Re-running `build_daily_close()` on the same source folder produces identical KPIs and an identical VCP `close_digest` offline, enabling `verify_close_bundle(..., recompute=True)`.
- **Zero marginal cost & air-gapped resilience:** Complete daily closes, HTML morning briefs, tax vaults, and cryptographic proof certificates run at `$0.00` without network access or API credentials.
- **Eliminates silent arithmetic hallucinations:** External AI hosts using Omni-One via MCP receive pre-computed, `[file:line]`-cited JSON payloads instead of raw CSVs.
- **Fast local execution:** Pure-Python deterministic ingestion and Merkle sealing execute in milliseconds rather than waiting on multi-second LLM roundtrips (see [`docs/BENCHMARKS.md`](../BENCHMARKS.md)).

### Trade-offs & Mitigations
- **Template prose vs. bespoke copywriting:** Default offline customer reply drafts and PO emails are intentionally concise deterministic templates rather than deeply stylized prose. *Mitigation:* Operators who want tailored tone can either opt into local Ollama / budgeted cloud narration (`SELLER_LLM` + `SELLER_MAX_LLM_USD`) or connect Claude/Cursor via MCP prompts governed by `ZERO_LLM_ARITHMETIC_RULE`.
- **Explicit parser maintenance for messy inputs:** Deterministic connectors require explicit header alias tables and regex/OCR fallbacks instead of relying on an LLM to "guess" arbitrary file formats. *Mitigation:* 10 hardened channel connectors under `src/omni_one/connectors/` plus fuzz testing (`tests/unit/test_fuzz_parsers.py`) cover malformed exports without raising.

---

## Verification

| Invariant | Source Location | Enforcing Tests |
|---|---|---|
| Default `$0.0` budget cap & `mock` mode | `src/omni_one/core/cost_ledger.py` (`budget_ok`, `seller_llm_mode`, `should_use_live_llm`) | `tests/integration/test_seller_e2e_offline.py`, `tests/integration/test_v2_api_cli.py` |
| Selective propagation bypass & `llm_decision_audit` contract | `src/omni_one/core/data_processing_pipeline.py` (`MultiLayerDataPipeline`) | `tests/unit/test_llm_decision_audit.py` |
| Offline Layer 4 fallback returns `basic_analytics` + deterministic `copy_paste_prompt` | `src/omni_one/core/data_processing_pipeline.py` (`build_basic_analytics`, `build_copy_paste_prompt`) | `tests/unit/test_layer4_user_llm_handoff.py` |
| All 4 MCP prompt templates embed `ZERO_LLM_ARITHMETIC_RULE` | `src/omni_one/mcp_server.py` (`ZERO_LLM_ARITHMETIC_RULE`) | `tests/unit/test_mcp_v21.py::test_mcp_prompts_list_and_get_zero_llm_arithmetic` |
| Bit-for-bit deterministic recomputation & `llm_arithmetic: False` proof stamp | `src/omni_one/core/proof.py` (`build_close_proof`, `verify_close_proof`) | `tests/unit/test_proof_vcp.py::test_full_bundle_verification_and_recompute_parity` |

```bash
PYTHONPATH=src python3 -m pytest \
  tests/unit/test_llm_decision_audit.py \
  tests/unit/test_layer4_user_llm_handoff.py \
  tests/unit/test_mcp_v21.py \
  tests/unit/test_proof_vcp.py -q
```
