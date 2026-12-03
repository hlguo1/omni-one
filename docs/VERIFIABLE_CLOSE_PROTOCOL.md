# Verifiable Close Protocol (VCP v1)

**Proof-carrying, deterministic financial closes — $0, offline, zero-dependency, cross-language verifiable.**

## Why VCP exists

AI-generated financial summaries have a structural trust gap: accountants, lenders, partners, and founders cannot tell whether a profit figure was hallucinated by an LLM, edited in a spreadsheet, or deterministically computed from unaltered marketplace exports.

Omni-One v2.0 closes that gap with **VCP v1 (`vcp-1.0`)**: every Daily Close automatically produces a compact cryptographic receipt embedded in `close.json` (`close["proof"]`) and a standalone audit artifact `proof.json` built purely from standard SHA-256 primitives.

---

## Cryptographic Primitives

| Layer | Standard | Purpose |
|---|---|---|
| Canonical JSON | **RFC-8785 (JCS)** compatible (`canonical_json`) | Deterministic sorted-key compact JSON with IEEE-754 integer-float normalization (`274.0 -> 274`, `-0.0 -> 0`) for bit-for-bit parity across Python, JavaScript Web Crypto, Go, and Rust. |
| Merkle Trees | **RFC-6962** domain separation | Leaves hashed as `SHA-256(0x00 || payload)`, internal nodes as `SHA-256(0x01 || left || right)`. Eliminates second-preimage attacks. |
| Hash Chain | Longitudinal SHA-256 chain | Links today's close to the shop's prior close (`GENESIS` on day 1). Deleting or altering a historical day breaks continuity. |

---

## Proof Receipt Fields (`proof.json`)

1. **`inputs_root`** — RFC-6962 Merkle root over every raw input file in the shop folder (sorted POSIX path, byte length, raw file SHA-256, line count). Modifying a single byte in `shopify_orders.csv` or `supplier_invoice.txt` invalidates `inputs_root`.
2. **`evidence_root`** — RFC-6962 Merkle root over every extracted claim (all KPIs, reorder rows, reply queue items, money leaks, per-SKU P&L rows, and ingested raw events with `[file:line]` citations).
3. **`close_digest`** — `SHA-256(canonical_json(close_accounting_payload(close)))` over the deterministic accounting state (`shop`, `locale`, `headline`, `kpis`, `do_today`, `reorder_sheet`, `reply_queue`, `money_leaks`, `listing_fixes`, `po_draft`, `sku_pnl`, `payout_reconciliation`, `health_score`), intentionally excluding volatile wall-clock timestamps so identical inputs reproduce the identical digest.
4. **`chain_hash`** — `SHA-256(canonical_json({chain_prev, close_digest, evidence_root, inputs_root, shop, date}))`.

---

## Selective Disclosure ($O(\log N)$ Proofs)

Need to prove your true profit or GMV to a lender, landlord, or wholesale supplier **without** exposing customer names, DMs, or per-SKU supplier costs?

```python
from omni_one.core.proof import prove_claim, verify_claim_disclosure

disclosure = prove_claim(proof, "kpi:true_profit")  # O(log N) sibling hashes only
assert verify_claim_disclosure(disclosure)["verified"] is True
```

The verifier validates `disclosure["claim"]` against `evidence_root` without ever seeing any other leaf in the close.

---

## Verification Modes

### 1. CLI (with raw source folder + full deterministic recomputation)

```bash
omni-one close --folder /tmp/my_shop --out ./close_today
omni-one verify ./close_today --folder /tmp/my_shop --recompute
```

Checks performed:
- `close_digest` — `close.json` matches receipt digest
- `embedded_proof_parity` — `close["proof"]` agrees with `proof.json`
- `evidence_merkle_root` — recomputed RFC-6962 root over `claims` matches `evidence_root`
- `inputs_merkle_root` — recomputed RFC-6962 root over `input_manifest` matches `inputs_root`
- `chain_hash` + `chain_continuity` — hash chain is intact against `--prev-chain`
- `source_files_unchanged` — every source file's live SHA-256 matches `input_manifest`
- `citations_grounded` — every `[file:line]` citation resolves to an existing line in `source_folder`
- `deterministic_recompute` — re-running the entire close pipeline on `--folder` reproduces the exact same `close_digest` bit-for-bit

### 2. HTTP API

```bash
curl -X POST http://localhost:5003/api/v1/seller/verify \
  -H 'Content-Type: application/json' \
  -d '{"close_dir": "./close_today", "folder": "/tmp/my_shop", "recompute": true}'
```

### 3. MCP Tool (Claude Desktop / Cursor / Windsurf)

Invoke `verify_close` over standard MCP JSON-RPC 2.0 (`2024-11-05`) via `python3 -m omni_one.mcp_server`.

### 4. 100% Offline Browser Verification (Accountant PWA)

Open `web/accountant/index.html` (even via `file://` with WiFi off), paste `close.json` + `proof.json`, and click **Verify VCP Proof (Offline)**. `web/accountant/app.js` runs pure Web Crypto `SHA-256` with RFC-8785 JCS canonicalization and RFC-6962 Merkle hashing directly in the browser — zero server calls, zero CDN.

---

*Implementation: [`src/omni_one/core/proof.py`](../src/omni_one/core/proof.py) · Offline JS Verifier: [`web/accountant/app.js`](../web/accountant/app.js) · Tests: [`tests/unit/test_proof_vcp.py`](../tests/unit/test_proof_vcp.py)*
