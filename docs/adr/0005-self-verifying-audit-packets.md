# ADR-0005: Self-Verifying Audit Packets & Zero-Dependency Standalone `verify.py`

- **Status:** Accepted
- **Date:** 2026-12-07
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0001](./0001-zero-llm-arithmetic.md), [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md)

---

## Status

**Accepted** — Implemented as a pure deterministic sidecar in `src/omni_one/packs/audit_packet.py` (`PACKET_VERSION = "omni-audit-packet-1.0"`), delivering bit-for-bit reproducible Audit Packet directories and `.zip` archives bundled with an embedded, zero-dependency Python 3.10+ verifier (`verify.py`).

---

## Context

Even with VCP v1 cryptographic proofs ([ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md)) and penny-exact double-entry general ledger exports (`src/omni_one/packs/accounting_ledger.py`), real-world third parties — CPAs, SBA loan underwriters, tax preparers, and commercial landlords — face a practical **last-mile verification bottleneck**:

1. **"Trust-the-tool" lock-in:** Asking an external CPA or lender to install `omni-one` (`pip install omni-one`), clone a repository, or create an account on a SaaS portal just to verify a single merchant's financial close introduces friction and an implicit vendor dependency. If Omni-One is unavailable five years later during an IRS audit, historical close archives must still verify autonomously.
2. **Fragmented multi-file handoff:** A complete audit review requires six distinct artifact families — raw close JSON/CSV, VCP cryptographic proof, zero-PII selective-disclosure certificate (`certificate.html` + `disclosure_proof.json`), executive Morning Brief (`morning_brief.html`), balanced double-entry ledgers (`ledger/qbo_journal.csv`, `ledger/xero_journal.csv`, `ledger/close.beancount`, `ledger/journal.json`), and human instructions (`VERIFY_README.txt`). Emailing loose files makes it trivial for one file (e.g., a QuickBooks CSV) to drift out of sync with `close.json` or `proof.json`.
3. **Non-deterministic archives break content addressing:** Standard `zipfile` creation embeds wall-clock `mtime` timestamps and platform-dependent directory ordering, so archiving the exact same close twice produces different `.zip` SHA-256 checksums — defeating archive-level integrity checks and reproducible audit trails.
4. **Untrusted archive attack surface:** Naive ZIP verification that extracts archives to disk before inspecting entries is vulnerable to **ZIP-slip** path traversal (`../../etc/passwd`, Windows drive letters, NUL bytes), symlink escapes, duplicate member shadowing, and decompression bombs.

---

## Decision

Omni-One packages CPA and lender handoffs as **Self-Verifying Audit Packets** (`omni-audit-packet-1.0`) governed by four architectural invariants:

### 1. Embedded Zero-Dependency Standalone `verify.py`
Every Audit Packet ships an executable, self-contained `verify.py` (`render_standalone_verifier_py()` in `src/omni_one/packs/audit_packet.py`) alongside the financial artifacts:

- **Strict stdlib-only surface:** Imports ONLY Python 3.10+ standard library modules (`argparse`, `hashlib`, `json`, `pathlib`, `sys`). It **never** imports `omni_one` or any third-party package and makes zero network calls.
- **Zero workspace pollution:** Sets `sys.dont_write_bytecode = True` before executing so running `python3 verify.py` inside an extracted packet folder never creates `__pycache__/` directories that would trigger unexpected-file tamper alerts on subsequent runs.
- **Automation-ready CLI contract:** Supports `python3 verify.py`, `python3 verify.py --json`, and `python3 verify.py --dir /path/to/packet`, exiting `0` when all cryptographic and accounting checks pass and `1` on any tamper, missing file, or imbalance.

### 2. Five-Layer Defense-in-Depth Verification
Both the standalone `verify.py` and `verify_audit_packet()` execute the same five independent verification layers:

| Layer | What Is Verified | Tamper / Drift Caught |
|---|---|---|
| **1. Manifest & File Integrity** | Exact byte size & SHA-256 of all 12 required artifacts against `manifest.json`, plus missing and unexpected file detection | Any 1-byte edit to a CSV, HTML, JSON, or `verify.py` file; deleted or injected files |
| **2. Packet Merkle Root** | RFC-6962 `0x00`/`0x01` domain-separated `packet_merkle_root` recomputed over sorted manifest file records | Silent modification of `manifest.json` file entries without matching root commitment |
| **3. VCP Close & Chain Integrity** | RFC-8785 JCS `close_digest` recomputed from `close.json` and cross-checked against `proof.json` (`evidence_root`, `inputs_root`, `chain_hash`) | Altered KPI numbers, unsealed close bodies, or mismatched proof metadata |
| **4. Selective-Disclosure Proof** | `disclosure_proof.json` leaf hash + `O(log N)` RFC-6962 Merkle inclusion path verified against `proof.json`'s `evidence_root` | Forged single-claim KPI disclosures or broken proof paths |
| **5. Double-Entry GL Balance** | Exact integer-cent recomputation across `ledger/journal.json` (`sum(debit_cents) == sum(credit_cents) == total_debits_cents`, `balanced is True`) and `vcp_anchor` binding | Out-of-balance journal entries or ledger detached from the close's `close_digest`/`evidence_root` |

### 3. Bit-for-Bit Reproducible `.zip` Archives & Pure-Sidecar Isolation
- **Pure sidecar ([ADR-0002](./0002-pure-sidecar-contract-stability.md)):** `build_audit_packet()` and `build_audit_packet_zip_bytes()` never mutate `close`, `proof`, or `tax_reserve` and never alter `close_accounting_payload()`.
- **Canonical 12-file + `manifest.json` layout:** Sorted POSIX paths (`VERIFY_README.txt`, `certificate.html`, `close.csv`, `close.json`, `disclosure_proof.json`, `ledger/close.beancount`, `ledger/journal.json`, `ledger/qbo_journal.csv`, `ledger/xero_journal.csv`, `morning_brief.html`, `proof.json`, `verify.py`, plus `manifest.json`).
- **Deterministic ZIP framing:** Fixed `ZipInfo.date_time = (2025, 1, 1, 0, 0, 0)`, sorted member write order, deterministic POSIX permissions, and canonical JSON serialization ensure identical inputs always produce bit-for-bit identical `packet_merkle_root` and `.zip` SHA-256 digests across runs and machines.

### 4. In-Memory ZIP-Slip, Symlink & Zip-Bomb Hardening
`verify_audit_packet()` (`_load_zip_blobs` and `_load_directory_blobs`) **never extracts untrusted `.zip` files to disk**:

- Validates every member path via `_is_safe_rel_path()` — rejecting `..` traversal segments, leading `/`, Windows drive prefixes (`C:`), backslashes, and NUL bytes.
- Rejects symlinks (`stat.S_ISLNK` on ZIP external attributes and `Path.is_symlink()` on directories) and duplicate ZIP member names.
- Enforces strict decompression caps (`50 MB` per member, `100 MB` total uncompressed) to neutralize zip bombs before reading member payloads into memory.

---

## Consequences

### Positive
- **Zero vendor lock-in for 10-year audit retention:** A CPA, SBA underwriter, or IRS auditor needs only stock `python3` (or any browser for `certificate.html`) to verify an entire financial close packet completely offline — no `pip install`, no SaaS login, no network access.
- **Single-artifact integrity across accounting & crypto layers:** Because `manifest.json` and `packet_merkle_root` bind `close.json`, `proof.json`, `certificate.html`, `morning_brief.html`, and all QuickBooks/Xero/Beancount ledger files together, editing even one cent in `ledger/qbo_journal.csv` or `close.csv` fails verification immediately.
- **Reproducible content-addressed handoffs:** Bit-for-bit identical `.zip` SHA-256 digests enable merchants and accountants to anchor or compare packet hashes out-of-band (e.g., in an email subject line or engagement letter).
- **Hardened against hostile archive inputs:** Pure in-memory ZIP inspection with path, symlink, duplicate-entry, and decompression-size guards makes verifying untrusted third-party packets safe by construction.

### Trade-offs & Mitigations
- **Bootstrap trust boundary of an embedded verifier:** If an attacker controls the entire packet before delivery, they could theoretically tamper with both `close.json` and the bundled `verify.py` so the modified script prints `VERIFIED`. *Mitigations:*
  1. `verify.py` is itself hashed in `manifest.json` and committed into `packet_merkle_root` — recipients with higher threat models can check `sha256sum verify.py` against a published release hash, inspect the compact stdlib script directly, or run an independent copy via `verify_audit_packet()` / `omni-one`.
  2. `certificate.html` independently verifies the selective-disclosure Merkle path inside a CSP-hardened browser runtime using pure-JS FIPS 180-4 SHA-256 ([ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md)), providing cross-runtime verification diversity.
- **Synchronized verification logic across `verify.py` and `audit_packet.py`:** Maintaining the embedded verifier source string alongside `core/proof.py` and `verify_audit_packet()` requires discipline when VCP or ledger schemas evolve. *Mitigation:* `PACKET_VERSION` is explicitly versioned (`omni-audit-packet-1.0`), and automated tests execute the extracted `verify.py` as an isolated subprocess (`python3 verify.py` with `PYTHONPATH` cleared) across authentic and tampered packets.

---

## Verification

| Invariant | Source Location | Enforcing Tests |
|---|---|---|
| Pure-sidecar build, 12-file + `manifest.json` layout, bit-for-bit `.zip` reproducibility | `src/omni_one/packs/audit_packet.py` (`build_audit_packet`, `build_audit_packet_zip_bytes`) | `tests/unit/test_audit_packet.py` |
| Isolated zero-dependency `python3 verify.py` execution (exit `0` on valid, exit `1` on tamper/missing/extra file) | `src/omni_one/packs/audit_packet.py` (`render_standalone_verifier_py`, `_STANDALONE_VERIFIER_SOURCE`) | `tests/unit/test_audit_packet.py` |
| ZIP-slip traversal, symlink escape, duplicate member & size-cap rejection | `src/omni_one/packs/audit_packet.py` (`_load_zip_blobs`, `_load_directory_blobs`, `verify_audit_packet`) | `tests/unit/test_audit_packet.py` |
| Underlying RFC-6962 Merkle, RFC-8785 JCS, and double-entry ledger algebraic invariants | `src/omni_one/core/proof.py`, `src/omni_one/packs/accounting_ledger.py` | `tests/unit/test_property_invariants.py`, `tests/unit/test_proof_vcp.py`, `tests/unit/test_accounting_ledger.py` |

```bash
PYTHONPATH=src python3 -m pytest \
  tests/unit/test_property_invariants.py \
  tests/unit/test_proof_vcp.py \
  tests/unit/test_accounting_ledger.py -q
```
