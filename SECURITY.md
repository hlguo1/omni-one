# Security Policy

## Supported versions

| Version | Supported |
| ------- | --------- |
| 2.x     | Yes       |
| 1.x     | Yes       |

## Reporting a vulnerability

**Do not open a public issue for vulnerabilities.** Instead:

1. Open a draft GitHub Security Advisory on this repo, or
2. Open an issue titled `[SECURITY] <short>` with minimal detail and ask for a contact — a maintainer will follow up.

We aim to acknowledge within 72h and ship a fix + regression test promptly.

## Cryptographic & Offline Security Guarantees

- **VCP v1 tamper verification (RFC-6962 & RFC-8785):** Every Daily Close seals four SHA-256 commitments (`inputs_root`, `evidence_root`, `close_digest`, `chain_hash`) using RFC-6962 domain-separated Merkle trees (`0x00` leaf / `0x01` internal node prefixes, blocking second-preimage attacks) and RFC-8785 JCS canonical JSON normalization for bit-for-bit Python ↔ JavaScript parity (`src/omni_one/core/proof.py`; see [ADR-0003](docs/adr/0003-vcp-v1-rfc6962-rfc8785-parity.md) and [ADR-0005](docs/adr/0005-self-verifying-audit-packets.md)).
- **Zero-PII selective disclosure:** Single-claim inclusion proofs (`prove_claim` / `build_selective_disclosure` in `src/omni_one/packs/proof_card.py`) expose only the targeted KPI leaf (e.g. `kpi:true_profit`) and its `O(log N)` sibling hashes — never customer names, emails, addresses, DMs, reviews, or supplier unit costs.
- **CSP-hardened offline HTML artifacts:** Standalone HTML deliverables (`morning_brief.html` and `proof_certificate.html`) enforce a strict Content Security Policy (`default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:;`), escape embedded JSON data islands (`<`, `>`, `&`, `\u2028`, `\u2029`), make zero external CDN/network requests, and verify SHA-256 offline on `file://` origins via an embedded pure-JS FIPS 180-4 fallback.
- **ZIP-slip & path-traversal validation:** Archive extraction, self-verifying Audit Packet manifests, and seller folder access reject absolute paths, `..` traversal segments, NUL bytes, and symlink escapes outside the target root (`resolve_seller_folder` in `src/omni_one/infra/security.py`).

## Built-in posture

- API keys required on `/admin/*` (fail closed; demo keys rejected in `ENVIRONMENT=production`).
- Seller folder access is jailed to `ALLOWED_ROOT` (`resolve_seller_folder`); path traversal → 400.
- Uploads: extension + magic-byte + size cap (`max_upload_mb`, default 5) + 60/min rate limit.
- Audit: hash-chained `AuditLog.verify()` across pipeline/ontology/workshop/AIP/foundry.
- No secrets in repo: `.env` is gitignored; copy `.env.example`.

## Hardening checklist for production

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"  # VALID_API_KEYS + SECRET_KEY
ENVIRONMENT=production VALID_API_KEYS=<random-32+> SECRET_KEY=<random-32+>
```

See `src/omni_one/infra/security.py`.
