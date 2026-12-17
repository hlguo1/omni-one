# Verifiable Close Protocol (VCP v1)

**Proof-carrying, deterministic financial closes — $0, offline, zero-dependency, cross-language verifiable.**

## Why VCP exists

AI-generated financial summaries have a structural trust gap: accountants, lenders, partners, and founders cannot tell whether a profit figure was hallucinated by an LLM, edited in a spreadsheet, or deterministically computed from unaltered marketplace exports.

Omni-One v2.0 closes that gap with **VCP v1 (`vcp-1.0`)**: every Daily Close automatically produces a compact cryptographic receipt embedded in `close.json` (`close["proof"]`) and a standalone audit artifact `proof.json` built purely from standard SHA-256 primitives.

---

## Cryptographic Primitives

| Layer | Standard | Purpose |
|---|---|---|
| Canonical JSON | **RFC-8785 (JCS)** (`canonical_json`) | UTF-16BE key sort (`key.encode("utf-16-be")`), ECMAScript `Number::toString` finite-float formatting (`-0.0 -> 0`, rejecting `NaN`/`±Inf`), compact separators — bit-for-bit parity across Python, JavaScript Web Crypto, Go, and Rust. |
| Merkle Trees | **RFC-6962 §2.1** domain separation & binary split | Leaves hashed as `SHA-256(0x00 \|\| payload)`, internal nodes as `SHA-256(0x01 \|\| left \|\| right)`, recursive split at `k = 2^floor(log2(n-1))` without odd-leaf duplication. Prevents second-preimage attacks and trailing-leaf duplicate collisions. |
| Hash Chain | Count-bound longitudinal SHA-256 chain | Links today's close to the shop's prior close (`GENESIS` on day 1) and binds `claim_count` + `input_files_count` so deleting/appending leaves or historical closes breaks continuity. |

---

## Proof Receipt Fields (`proof.json`)

1. **`inputs_root`** — RFC-6962 §2.1 Merkle root over every raw input file in the shop folder (sorted POSIX path, byte length, raw file SHA-256, line count). Modifying a single byte in any raw export invalidates `inputs_root`.
2. **`evidence_root`** — RFC-6962 §2.1 Merkle root over every extracted claim (all KPIs, `reconciliation:payout` claim, reorder rows, reply queue items, money leaks, per-SKU P&L rows, and **all** ingested events with `[file:line]` citations; `events_total == events_sealed`, `events_truncated == 0`).
3. **`close_digest`** — `SHA-256(canonical_json(close_accounting_payload(close)))` over the deterministic accounting state (`shop`, `locale`, `headline`, `kpis`, `do_today`, `reorder_sheet`, `reply_queue`, `money_leaks`, `listing_fixes`, `po_draft`, `sku_pnl`, `payout_reconciliation`, `health_score`), intentionally excluding volatile wall-clock timestamps so identical inputs reproduce the identical digest.
4. **`chain_hash`** — `SHA-256(canonical_json({chain_prev, close_digest, evidence_root, inputs_root, shop, date, claim_count, input_files_count}))`.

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

## Trust Boundary & External Chain-Head Anchoring

Verifying `close.json` + `proof.json` alone returns `trust_scope: "self_consistent_bundle_only"`: it cryptographically proves internal consistency across the files present, **not** immunity from a malicious party with write access to the local machine rewriting an entire history from `GENESIS`.

For independent tamper resistance (`trust_scope: "externally_anchored"`), anchor the 64-hex `chain_hash` (or `packet_merkle_root`) out-of-band immediately after running `omni-one close`:
- Commit/tag `chain_hash` in a signed git repository or immutable WORM object bucket (e.g., S3 Object Lock)
- Timestamp via RFC 3161 TSA or transparency log
- Send/deliver the 64-hex `chain_hash` separately to your CPA, auditor, or bank portal

Then verify against that out-of-band anchor:

```bash
omni-one verify ./close_today --folder /tmp/my_shop --recompute --expected-chain-hash <64-hex>
python3 -I ./audit_packet/verify.py --expected-chain-hash <64-hex> --json
```

---

## Verification Modes

### 1. CLI (with raw source folder + full deterministic recomputation)

```bash
omni-one close --folder /tmp/my_shop --out ./close_today
omni-one verify ./close_today --folder /tmp/my_shop --recompute --expected-chain-hash <64-hex>
```

Checks performed:
- `close_digest` — `close.json` matches receipt digest
- `embedded_proof_parity` — `close["proof"]` agrees with `proof.json`
- `evidence_merkle_root` & `claim_count_match` — recomputed RFC-6962 §2.1 root over `claims` and cardinality match `proof.json`
- `inputs_merkle_root` & `input_files_count_match` — recomputed RFC-6962 §2.1 root over `input_manifest` and file count match `proof.json`
- `chain_hash` + `chain_continuity` + optional `external_anchor` — count-bound hash chain matches `--prev-chain` and optional `--expected-chain-hash`
- `source_files_unchanged` — every source file's live SHA-256 matches `input_manifest`
- `citations_grounded` — every `[file:line]` citation resolves to an existing line in `source_folder`
- `deterministic_recomputation` — re-running the entire close pipeline on `--folder` reproduces the exact same `close_digest` bit-for-bit

### 2. HTTP API

```bash
curl -X POST http://localhost:5003/api/v1/seller/verify \
  -H 'Content-Type: application/json' \
  -d '{"close_dir": "./close_today", "folder": "/tmp/my_shop", "recompute": true, "expected_chain_hash": "<64-hex>"}'
```

### 3. MCP Tool (Claude Desktop / Cursor / Windsurf)

Invoke `verify_close` over standard MCP JSON-RPC 2.0 (`2024-11-05`) via `python3 -m omni_one.mcp_server` (supports `expected_chain_hash`).

### 4. 100% Offline Browser Verification (Accountant PWA)

Open `web/accountant/index.html` (even via `file://` with WiFi off), paste `close.json` + `proof.json`, and click **Verify VCP Proof (Offline)**. `web/accountant/app.js` runs pure Web Crypto `SHA-256` with RFC-8785 JCS canonicalization, RFC-6962 §2.1 Merkle hashing, count binding, and optional external anchor checks (`verifyVcpOffline(proof, close, expectedChainHash)`) directly in the browser — zero server calls, zero CDN.

### 5. Physical `[source_file:line]` Citation Grounding & Recompute Parity

- **Exact Physical Coordinates**: Every extracted event carries its true 1-indexed physical line number in the originating file (accounting for CSV report preambles, blank lines, multiline quoted cells, paired Etsy Orders + Items exports, subdirectory-relative paths, and single-line JSON DMs).
- **Deterministic Recompute (`verify --recompute`)**: Re-ingesting `source_folder` deterministically reproduces identical KPIs (net completed orders, tax-excluded GMV, rebate/refund accounting, and cross-file deduplication), identical canonical `close_digest`, and 100% grounded `[file:line]` claims.

---

*Implementation: [`src/omni_one/core/proof.py`](../src/omni_one/core/proof.py) · Offline JS Verifier: [`web/accountant/app.js`](../web/accountant/app.js) · Tests: [`tests/unit/test_proof_vcp.py`](../tests/unit/test_proof_vcp.py)*
