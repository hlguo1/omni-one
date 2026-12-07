# ADR-0003: VCP v1 — RFC-6962 Merkle Trees, RFC-8785 JCS & Pure-JS FIPS 180-4 Parity

- **Status:** Accepted
- **Date:** 2026-10-18
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0001](./0001-zero-llm-arithmetic.md), [ADR-0002](./0002-pure-sidecar-contract-stability.md)

---

## Status

**Accepted** — Implemented with bit-for-bit cross-runtime parity across Python (`src/omni_one/core/proof.py`), standalone HTML proof certificates (`src/omni_one/packs/proof_card.py`), and the offline Accountant Workbench (`web/accountant/app.js`).

---

## Context

Omni-One's Verifiable Close Protocol (VCP v1) lets a seller prove financial claims — either an entire Daily Close bundle or a single zero-PII KPI such as `kpi:true_profit` — to an accountant, lender, or landlord **100% offline, with zero trusted third parties and zero CDN scripts**.

Achieving bit-for-bit cryptographic parity between Python (which seals proofs) and JavaScript running inside a recipient's browser (which verifies proofs) introduces three subtle, security-critical pitfalls:

1. **Merkle second-preimage attacks:** Naive Merkle trees that hash leaves and internal nodes identically (`SHA-256(a || b)`) allow an attacker to present an internal node's 64-byte concatenation as a forged leaf payload.
2. **Cross-language JSON float serialization drift:** Python's `json.dumps({"gmv": 274.0})` emits `{"gmv":274.0}` and serializes `-0.0` as `-0.0`, whereas ECMAScript `JSON.stringify({gmv: 274.0})` emits `{"gmv":274}` and `"0"`. Without canonical number normalization, Python and JavaScript compute completely different SHA-256 digests for identical financial objects!
3. **Web Crypto unavailability on `file://` origins:** Browser Web Crypto (`window.crypto.subtle.digest`) is restricted by W3C specifications to Secure Contexts (`https://` or `localhost`). When a lender or accountant downloads a standalone `proof_certificate.html` email attachment or opens `web/accountant/index.html` directly from disk via `file://` (especially in Safari or Firefox) or over a non-HTTPS LAN URL, `crypto.subtle` is `undefined` — causing naive browser verifiers to crash right when offline verification matters most.

---

## Decision

VCP v1 standardizes three interlocking cryptographic primitives across both runtimes:

### 1. RFC-6962 Domain-Separated Binary Merkle Trees
Implemented identically in `src/omni_one/core/proof.py`, `src/omni_one/packs/proof_card.py`, and `web/accountant/app.js`:

- **Leaf hash (`0x00` domain prefix):** `hash_leaf(data) = SHA-256(0x00 || UTF8(data))`
- **Internal node hash (`0x01` domain prefix):** `hash_node(left_hex, right_hex) = SHA-256(0x01 || bytes(left_hex) || bytes(right_hex))`
- **Odd-level promotion:** At any tree level with odd cardinality, the rightmost hash is duplicated (`level.append(level[-1])`) before pairwise hashing.
- **Empty-tree sentinel:** `_EMPTY_ROOT = SHA-256(b"OMNI-ONE:VCP:EMPTY")`.
- **Four commitments per close:**
  1. `inputs_root` — Merkle root over sorted POSIX source files (`path`, `bytes`, `sha256`, `lines`).
  2. `evidence_root` — Merkle root over ordered verifiable claims (`kpi:*`, `reorder:*`, `reply:*`, `leak:*`, `sku:*`, `event:*`).
  3. `close_digest` — `SHA-256(UTF8(JCS(close_accounting_payload(close))))`.
  4. `chain_hash` — `SHA-256(UTF8(JCS({chain_prev, close_digest, evidence_root, inputs_root, shop, date})))`.
- **Zero-PII Selective Disclosure:** `prove_claim(proof, claim_id)` produces an `O(log N)` inclusion path (`[{side: "left"|"right", hash: hex}, ...]`) so a recipient verifies `kpi:true_profit` against `evidence_root` via `verify_merkle_proof()` without receiving customer names, DMs, reviews, or supplier unit costs.

### 2. RFC-8785 (JCS) Canonical JSON Number Normalization
- In Python (`_jcs_normalize()` and `canonical_json()` in `src/omni_one/core/proof.py`):
  - Whole floats with `abs(x) < 1e15` convert to `int` (`274.0 -> 274`).
  - Signed zero normalizes to integer zero (`-0.0 -> 0`).
  - Dictionary keys serialize as strings sorted lexicographically (`sort_keys=True`), compact separators `(",", ":")`, and `ensure_ascii=False`.
- In JavaScript (`canonicalJSON()` in `src/omni_one/packs/proof_card.py` and `vcpCanonicalJSON()` in `web/accountant/app.js`):
  - Sorts `Object.keys(obj)` lexicographically, skips `undefined` properties, converts `-0` to `"0"` and non-finite numbers to `"null"`, and serializes numbers/strings via `JSON.stringify()`.
  - Because ECMAScript `Number.prototype.toString` / `JSON.stringify` naturally formats whole numbers without `.0` (`274.0 -> "274"`), Python and JS produce byte-identical UTF-8 strings.

### 3. Dual-Engine Browser SHA-256 with Pure-JS FIPS 180-4 Fallback
Both `src/omni_one/packs/proof_card.py` (`_EMBEDDED_VERIFIER_JS` -> `sha256PureJS` / `sha256Hex`) and `web/accountant/app.js` (`_vcpPureSha256Hex` / `vcpSha256Hex`) implement a two-tier hash provider:

1. **Fast path (`webcrypto` / `web-crypto`):** Uses native hardware-accelerated `crypto.subtle.digest("SHA-256", bytes)` when available in a Secure Context.
2. **Automatic offline fallback (`pure-js-fips180-4`):** Whenever `crypto.subtle` is absent or throws (such as `file://` in Safari/Firefox, sandboxed iframes, or non-HTTPS LAN origins), verification transparently falls back to an embedded ~75-line zero-dependency FIPS 180-4 SHA-256 implementation using `Int32Array` bitwise 32-bit math and the standard 64 SHA-256 round constants.
3. **Strict CSP & zero external assets:** Rendered certificates enforce `default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:;` and escape JSON data islands (`<`, `>`, `&`, `\u2028`, `\u2029`) so zero CDN requests are ever made.

---

## Consequences

### Positive
- **True `file://` offline verification:** Recipients can double-click a single emailed HTML proof certificate on an air-gapped laptop in any modern browser and cryptographically verify both the leaf hash and `O(log N)` Merkle path, plus click "Simulate `$1` Tamper" to observe instant verification failure.
- **Bit-for-bit cross-language integrity:** Zero mismatch between Python CLI (`omni-one verify`), FastAPI (`/api/v1/seller/prove`), Accountant Workbench (`web/accountant/app.js`), and standalone HTML proof cards.
- **Cryptographic sound construction:** RFC-6962 `0x00`/`0x01` domain separation blocks leaf/internal-node confusion, and RFC-8785 normalization eliminates floating-point formatting ambiguity.
- **Sub-millisecond verification throughput:** Pure-Python 500-claim Merkle construction and selective-disclosure roundtrips run in single-digit milliseconds (measured in [`docs/BENCHMARKS.md`](../BENCHMARKS.md)).

### Trade-offs & Mitigations
- **Two maintained JS verifier copies (`proof_card.py` and `web/accountant/app.js`):** Embedding the verifier inline inside self-contained HTML certificates requires keeping the pure-JS FIPS 180-4 + JCS logic synchronized with `web/accountant/app.js` and `core/proof.py`. *Mitigation:* Automated Node.js cross-runtime parity tests execute **both** JS verifiers against Python-generated proofs on every CI run (including with `globalThis.crypto` forcibly set to `undefined`).
- **Floating-point range boundary (`abs(x) < 1e15`):** Extremely large non-integer scientific-notation floats could theoretically differ in string formatting beyond IEEE-754 integer precision. *Mitigation:* All Omni-One monetary KPIs are rounded to 2 decimal places (`cents`) and bounded well below `1e15`.

---

## Verification

| Invariant | Source Location | Enforcing Tests |
|---|---|---|
| RFC-8785 JCS normalization (`274.0 -> 274`, `-0.0 -> 0`, key sorting) | `src/omni_one/core/proof.py` (`_jcs_normalize`, `canonical_json`) | `tests/unit/test_proof_vcp.py::test_jcs_canonical_json_number_normalization` |
| RFC-6962 `0x00`/`0x01` domain separation & odd-leaf Merkle inclusion proofs | `src/omni_one/core/proof.py` (`hash_leaf`, `hash_node`, `merkle_root`, `merkle_proof`, `verify_merkle_proof`) | `tests/unit/test_proof_vcp.py::test_merkle_tree_domain_separation_and_odd_leaves` |
| Tamper detection across `close.json`, raw CSVs, chain links, and `[file:line]` citations | `src/omni_one/core/proof.py` (`verify_close_proof`, `verify_close_bundle`) | `tests/unit/test_proof_vcp.py::test_tamper_detection_all_vectors` |
| Python ↔ `web/accountant/app.js` bit-for-bit parity (Node.js) | `web/accountant/app.js` (`vcpCanonicalJSON`, `_vcpPureSha256Hex`, `verifyVcpOffline`) | `tests/unit/test_proof_vcp.py::test_python_to_accountant_js_offline_verifier_parity` |
| Standalone HTML proof certificate pure-JS FIPS 180-4 verification with `globalThis.crypto = undefined` + NIST/UTF-8 test vectors + zero PII leakage | `src/omni_one/packs/proof_card.py` (`_EMBEDDED_VERIFIER_JS`, `build_selective_disclosure`, `render_proof_certificate_html`) | `tests/unit/test_digest_and_proof_card.py::test_certificate_embedded_pure_js_sha256_verifier_without_crypto`, `test_selective_disclosure_zero_pii_and_claims_listing` |

```bash
PYTHONPATH=src python3 -m pytest \
  tests/unit/test_proof_vcp.py \
  tests/unit/test_digest_and_proof_card.py -q
```
