# Security Policy (Omni-One v4.1)

Omni-One handles sensitive small-business financial records, tax reconciliations, processor settlements, and customer order logs. Security, offline privacy, and cryptographic tamper-evidence are first-class engineering invariants — not optional add-ons.

---

## 1. Supported Versions

| Version | Status | Security Fixes |
|---|---|---|
| **4.x** *(current: v4.1.0)* | Active | Full feature & security support |
| **3.x** | Maintenance | Security fixes only |
| **1.x – 2.x** | End of Life | Upgrade to `4.x` |

---

## 2. Security & Privacy Architecture Guarantees

### 2.1 100% Offline Local-First Execution (`$0`, Zero Telemetry)

- **Zero hidden network traffic:** All deterministic core pipelines, 12 domain closes, pure sidecar engines, VCP cryptographic verifiers, and browser PWAs run **100% offline** with zero telemetry beacons, zero third-party analytics, and zero outbound HTTP calls.
- **Mock-by-default LLM gate:** `SELLER_LLM=mock` and `SELLER_MAX_LLM_USD=0.0` by default ([`ADR-0001`](docs/adr/0001-zero-llm-arithmetic.md)). External LLM APIs are never contacted unless explicitly configured and budgeted by the operator.
- **Zero-retention browser uploads:** `POST /api/v1/seller/close/upload` processes uploaded CSVs, DM logs, and invoice images inside an ephemeral temporary directory that is wiped before the HTTP response returns.

### 2.2 Strict PII Redaction Policy

- **Salted SHA-256 buyer pseudonymization (`pii_redacted: True`):** Both [`src/omni_one/packs/cohort_ltv.py`](src/omni_one/packs/cohort_ltv.py) and [`src/omni_one/packs/chargeback_shield.py`](src/omni_one/packs/chargeback_shield.py) immediately hash raw buyer identifiers via salted SHA-256 into deterministic opaque tokens (`cust_<12hex>`), stamp `"pii_redacted": True` on every output report, and **never emit raw customer emails, full names, street addresses, or card PANs** in JSON, Markdown, CSV, or terminal outputs.
- **Zero-PII selective disclosure:** Single-claim inclusion proofs (`prove_claim` / `build_selective_disclosure` in [`src/omni_one/packs/proof_card.py`](src/omni_one/packs/proof_card.py)) reveal only the targeted KPI leaf (for example, `kpi:true_profit`) and its `O(log N)` Merkle sibling hashes — never buyer identities, customer DMs, review text, or supplier unit costs.

### 2.3 Cryptographic Integrity Threat Model

Omni-One provides **offline cryptographic tamper-evidence** across four layered commitments:

| Layer | Implementation | Cryptographic Mechanism | What Tampering It Detects |
|---|---|---|---|
| **Daily Close (VCP v1)** | [`src/omni_one/core/proof.py`](src/omni_one/core/proof.py) ([`ADR-0003`](docs/adr/0003-vcp-v1-rfc6962-rfc8785-parity.md)) | **RFC-6962 §2.1** domain-separated binary Merkle trees (`0x00` leaf / `0x01` node, power-of-two split `k < n` with zero odd-leaf duplication), **RFC-8785 JCS** UTF-16BE canonical JSON, uncapped event sealing, and `claim_count`/`input_files_count`-bound `chain_hash` | Modified raw source files (`inputs_root`), forged/duplicated/dropped claims (`evidence_root` + `claim_count`), edited close totals (`close_digest`), or altered chain links (`chain_hash`) |
| **CPA Audit Packets** | [`src/omni_one/packs/audit_packet.py`](src/omni_one/packs/audit_packet.py) ([`ADR-0005`](docs/adr/0005-self-verifying-audit-packets.md)) | 13-file deterministic bundle with `packet_merkle_root`, fixed-timestamp bit-for-bit reproducible `.zip`, and embedded stdlib-only `verify.py` (`python3 -I verify.py`, zero `omni_one` import) | Missing/extra/altered archive files, broken Merkle inclusion proofs, unbalanced double-entry ledgers, or tampered digests |
| **Autonomous CFO Brief** | [`src/omni_one/packs/cfo_orchestrator.py`](src/omni_one/packs/cfo_orchestrator.py) ([`ADR-0011`](docs/adr/0011-quad-facade-sdk-and-cfo-orchestration.md)) | RFC-6962 `cfo_brief_merkle_root` sealing all 10 composed engine digests with independent 8-check `verify_cfo_brief()` | Post-generation edits to ranked CFO actions, dollar impacts, or underlying sidecar summaries |
| **Multi-Shop Portfolio** | [`src/omni_one/packs/portfolio_consolidator.py`](src/omni_one/packs/portfolio_consolidator.py) ([`ADR-0007`](docs/adr/0007-portfolio-merkle-consolidation.md)) | Hierarchical RFC-6962 `portfolio_merkle_root` over child shop VCP digests with `O(log K)` subsidiary inclusion proofs | Altered subsidiary close figures or omitted entities in holding-company roll-ups |

**Threat-model boundaries (`self_consistent_bundle_only` vs `externally_anchored`):**
- Verifying `close.json` + `proof.json` without an external anchor returns `trust_scope: "self_consistent_bundle_only"`: it proves internal derivation consistency between the files present without trusting a cloud SaaS.
- SHA-256 hash chaining alone cannot prevent an actor with write access to **both** `close.json` and `proof.json` from regenerating an entire history from `GENESIS`.
- For independent external tamper resistance (`trust_scope: "externally_anchored"`), store or publish `chain_hash` / `packet_merkle_root` out-of-band (signed git tag/commit, WORM object lock storage, RFC 3161 TSA, or out-of-band email to a CPA/lender) and pass it via `--expected-chain-hash` / `expected_chain_hash` when running `omni-one verify`, `python3 -I verify.py`, or `/accountant/` offline verification.

### 2.4 Zero-CDN & Strict-CSP HTML Policy

- **Zero-script strict CSP on executive HTML packs:** Printable HTML reports (`cfo_brief.html` via `CFO_HTML_CSP` in [`src/omni_one/packs/cfo_orchestrator.py`](src/omni_one/packs/cfo_orchestrator.py) and `statements.html` / `omni-financial-statements.html` via `STATEMENTS_HTML_CSP` in [`src/omni_one/packs/financial_statements.py`](src/omni_one/packs/financial_statements.py)) enforce:
  ```text
  Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; img-src data:;
  ```
  applied both as an embedded `<meta http-equiv="Content-Security-Policy">` tag and as an HTTP response header on REST API HTML endpoints.
- **Offline interactive HTML deliverables:** `morning_brief.html` ([`src/omni_one/packs/digest_html.py`](src/omni_one/packs/digest_html.py)) and `proof_certificate.html` ([`src/omni_one/packs/proof_card.py`](src/omni_one/packs/proof_card.py)) enforce `default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:;`, neutralize embedded JSON data islands (`<`, `>`, `&`, `\u2028`, `\u2029`), and verify SHA-256 offline on `file://` origins via an embedded pure-JS FIPS 180-4 fallback.
- **Zero-CDN browser PWAs:** All browser apps (`web/close/`, `web/accountant/`, `web/index.html`, `web/seller.html`) load **zero external CDN scripts, zero external stylesheets/Google Fonts, and zero raster JPEG assets** (verified offline by `make pwa-smoke` and `tests/unit/test_web_ui.py`).

### 2.5 Safe API, Filesystem & Input Hardening

Implemented in [`src/omni_one/infra/security.py`](src/omni_one/infra/security.py), [`src/omni_one/infra/middleware.py`](src/omni_one/infra/middleware.py), [`src/omni_one/api/fastapi_app.py`](src/omni_one/api/fastapi_app.py), and deterministic sidecar validators:

- **Fail-closed Admin Auth (`X-API-Key` / `Bearer`):** `/api/v1/admin/*` routes require a valid `X-API-Key` or `Bearer` token; default development keys (`demo-key`, `test-key`) are rejected when `ENVIRONMENT=production`.
- **Rate Limiting & Upload Guards:** Thread-safe in-memory fixed-window `RateLimiter` (`60 req/min` default via `SELLER_PHOTO_RPM`), extension + MIME allowlist, size caps (`5 MB`/file, `10 MB`/batch, `25` files max), and Pillow image verification (`check_upload()`).
- **Path-Traversal & ZIP-Slip Defense:** `resolve_seller_folder()` jails folder ingestion to `ALLOWED_ROOT` (`./data/inbox`) and `/tmp`, rejecting `..` traversal segments, NUL bytes, symlink escapes, and sensitive system paths (`/etc`, `/root`, `/var/root`, `/proc`, `/sys`). `audit_packet.py` rejects `..`, absolute paths, Windows drive letters, and symlinks, and enforces `50 MB`/file and `100 MB` total archive extraction caps.
- **XSS, Log & CSV Injection Defense:** Every HTML/email renderer escapes dynamic strings and attributes via `html.escape(..., quote=True)`. Log lines and tabular CSV/evidence outputs sanitize control/newline characters to keep single-line records intact and prevent log forging or broken spreadsheet rows.
- **Strict Finite-Numeric Validation (`NaN` / `Inf` Rejection):** Financial engines parse numeric inputs strictly into finite `Decimal` or whole integers, rejecting `NaN`, `Inf`, `-Inf`, and `bool` values before arithmetic executes so division-by-zero or non-finite values can never poison reports or JSON payloads.
- **Hash-Chained Audit Log:** Append-only `data/audit.jsonl` (fsynced via `LocalStore` in [`src/omni_one/infra/store.py`](src/omni_one/infra/store.py)) verified via `AuditLog.verify()` across pipeline, ontology, workshop, AIP, and foundry actions.
- **No Secrets in Repo:** `.env` is gitignored; start from [`.env.example`](.env.example).

---

## 3. Production Hardening Checklist

```bash
# Generate cryptographically random 256-bit keys
python3 -c "import secrets; print('VALID_API_KEYS=' + secrets.token_hex(32)); print('SECRET_KEY=' + secrets.token_hex(32))"

# Run with production fail-closed posture and jailed inbox root
ENVIRONMENT=production \
VALID_API_KEYS=<random-64-hex> \
SECRET_KEY=<random-64-hex> \
ALLOWED_ROOT=/var/lib/omni-one/inbox \
SELLER_LLM=mock \
SELLER_MAX_LLM_USD=0.0 \
omni-one serve --port 5003
```

---

## 4. Reporting a Vulnerability

**Do not open a public GitHub issue or pull request for security vulnerabilities.**

1. **Preferred:** Open a private draft **GitHub Security Advisory** via the repository's **Security → Advisories** tab.
2. **Alternative:** Open a minimal issue titled `[SECURITY] Private contact request` with **no exploit details** so a maintainer can establish a private channel.

### What to Include

- Affected component, endpoint, CLI command, or file path (e.g. `src/omni_one/core/proof.py`, `src/omni_one/infra/security.py`).
- Exact reproduction steps or minimal proof-of-concept payload.
- Impact assessment (e.g. path traversal, XSS/CSP bypass, VCP verification bypass, PII leakage, DoS).

### Response Commitments

- **Acknowledgment:** Within **72 hours**.
- **Triage & fix:** Coordinated patch with a dedicated regression test (and CVE/advisory credit if desired) before public disclosure.
