# 03 — Proof Certificates, Self-Verifying Audit Packets & CPA Verification (v3.1)

> **Prove your profit, balanced general ledger, multi-shop portfolio, and 10-engine CFO brief to a CPA, bank, landlord, or SBA underwriter — 100% offline, with zero vendor lock-in and zero customer PII exposure.**

![Verifiable Close Protocol (VCP v1) — Merkle Proofs & Selective Disclosure](../assets/diagrams/02-vcp-merkle-selective-disclosure.svg)

---

## 1. Why Traditional Spreadsheets & AI Summaries Fail Audits

When a merchant emails a PDF P&L or spreadsheet export to a CPA, commercial landlord, or working-capital lender, the reviewer has no mathematical way to answer three questions:
1. Did an AI assistant hallucinate or silently round a total?
2. Did someone edit a cell in Excel between export and submission?
3. Did the seller omit a refund file or quietly alter a historical month?

**Verifiable Close Protocol (VCP v1)** eliminates that trust gap using standard, open cryptography — **SHA-256**, **RFC-8785 JCS** canonical JSON, and **RFC-6962** domain-separated Merkle trees ([ADR-0003](../adr/0003-vcp-v1-rfc6962-rfc8785-parity.md)) — **$0 cost, zero cloud notary, 100% offline verifiable** across Python, Node/Browser Web Crypto, and pure-JS FIPS 180-4 fallback.

---

## 2. VCP v1: RFC-6962 SHA-256 Merkle Trees & `O(log N)` Selective Disclosure

Every Daily Close seals four independent cryptographic commitments inside `proof.json`:

| Cryptographic Anchor | Exact Deterministic Formula | What Tampering It Catches |
|---|---|---|
| **`inputs_root`** | RFC-6962 Merkle root over sorted POSIX source files (`path`, `bytes`, `sha256`, `lines`) | Added, deleted, or modified raw CSVs, DMs, or invoices |
| **`evidence_root`** | RFC-6962 Merkle root over every extracted claim (`kpi:*`, `reorder:*`, `reply:*`, `leak:*`, `sku:*`, `event:*`) | Any `$0.01` change to KPIs, SKU margins, or citations |
| **`close_digest`** | `SHA-256(JCS(close_accounting_payload(close)))` | Any mutation to the canonical accounting body |
| **`chain_hash`** | `SHA-256(JCS({chain_prev, close_digest, evidence_root, inputs_root, shop, date}))` | Retroactive edits or broken day-over-day close continuity |

Domain separation prevents second-preimage attacks (`Leaf = SHA-256(0x00 || UTF8(JCS(leaf)))`, `Node = SHA-256(0x01 || left_32B || right_32B)`, empty tree sentinel `SHA-256("OMNI-ONE:VCP:EMPTY")`).

### Selective Disclosure (`verify_close`, `prove_claim`, `verify_proof`)
A full Daily Close contains ~42+ verifiable claims (`proof.json`). With **Selective Disclosure**, you issue an **`O(log N)` Merkle inclusion proof** (`disclosure_proof.json` + optional standalone printable HTML proof card) proving **ONLY** one chosen claim — e.g. `kpi:true_profit = $169.09` — without exposing your buyers, angry DMs, or supplier costs:

```bash
# 1. Run a verified Daily Close (emits close.json + proof.json + morning_brief.html)
omni-one close --demo --out ./close_today

# 2. Export a zero-PII Selective-Disclosure Certificate for True Profit ONLY
omni-one prove ./close_today --claim kpi:true_profit --out ./profit_cert

# 3. Verify both the full close and the selective-disclosure proof offline
omni-one verify ./close_today
omni-one prove --verify ./profit_cert.json
```

| Disclosed to Bank / Landlord | Cryptographically Redacted (Never Leaves Your Laptop) |
|---|---|
| `claim_id`: `kpi:true_profit` | Customer names, emails & Instagram DMs |
| `value`: `$169.09` (`shop`, `date`, citation) | Supplier names & factory unit costs (`$4.00/tote`) |
| `6` sibling SHA-256 hashes (`merkle_path`) | Order-level SKU margins & customer reviews |
| `evidence_root` & `close_digest` | All other 41 claims in the close |

```mermaid
sequenceDiagram
    participant Owner as "Shop Owner (Laptop)"
    participant Engine as "Omni-One VCP Engine"
    participant CPA as "Accountant or Lender (Offline)"

    Owner->>Engine: "Drop raw CSVs + supplier invoice"
    Engine->>Engine: "Compute deterministic close + inputs_root + evidence_root + chain_hash"
    Engine-->>Owner: "close.json + proof.json + 13-file audit_packet.zip"
    Owner->>Engine: "omni-one prove --claim kpi:true_profit"
    Engine-->>Owner: "disclosure_proof.json (1 claim + O(log N) sibling hashes)"
    Owner->>CPA: "Email disclosure_proof.json or audit_packet.zip"
    CPA->>CPA: "Run python3 verify.py OR drop folder in Accountant PWA (WiFi OFF)"
    CPA->>CPA: "Recompute SHA-256(0x00 || JCS(leaf)) and walk 0x01 Merkle nodes"
    CPA-->>Owner: "VERIFIED (bit-for-bit match to packet_merkle_root & evidence_root)"
```

### Live "$1 Tamper Test" (Verify Tamper Detection in 15 Seconds)

```bash
# Step 1: Generate a verifiable demo close + selective-disclosure cert
omni-one close --demo --out ./tamper_demo
omni-one prove ./tamper_demo --claim kpi:true_profit --out ./tamper_demo/cert

# Step 2: Verify untouched bundle & certificate -> PASS (exit 0)
omni-one verify ./tamper_demo
omni-one prove --verify ./tamper_demo/cert.json

# Step 3: Inflate True Profit by just $1.00 ($169.09 -> $170.09)
python3 -c "
from pathlib import Path
p = Path('./tamper_demo/cert.json')
p.write_text(p.read_text().replace('169.09', '170.09'))
"

# Step 4: Re-verify -> INSTANT TAMPER DETECTED (exit 1)
omni-one prove --verify ./tamper_demo/cert.json
```

Changing `169.09` to `170.09` alters `SHA-256(0x00 || JCS(claim))`, breaking `leaf_hash` and propagating through all 6 internal Merkle levels so the recomputed root no longer matches `evidence_root`.

---

## 3. Self-Verifying 13-File CPA Audit Packets (`audit_packet.py`, [ADR-0005](../adr/0005-self-verifying-audit-packets.md))

Auditors, CPAs, and SBA lenders should never need to install vendor software to trust an archive. `src/omni_one/packs/audit_packet.py` (`PACKET_VERSION = "omni-audit-packet-1.0"`) compiles a **deterministic 13-file Audit Packet** and bit-for-bit reproducible `.zip` archive (fixed `2025-01-01 00:00:00` entry timestamps, ZIP-slip & symlink hardened, `50 MB`/file & `100 MB` total caps):

| # | Packet File | Purpose |
|---|---|---|
| 1 | `manifest.json` | Canonical per-file byte sizes, SHA-256 digests, VCP anchors & RFC-6962 `packet_merkle_root` |
| 2 | `verify.py` | **Zero-dependency standalone verifier** (Python 3.10+ stdlib only — NEVER imports `omni_one`) |
| 3 | `VERIFY_README.txt` | Plain-English CPA & underwriter verification SOP |
| 4 | `close.json` | Full sealed Daily Close JSON |
| 5 | `close.csv` | Accountant-ready flat summary CSV |
| 6 | `proof.json` | Full VCP v1 Merkle receipt (`inputs_root`, `evidence_root`, `close_digest`, `chain_hash`) |
| 7 | `disclosure_proof.json` | Zero-PII `O(log N)` selective-disclosure proof (`kpi:true_profit` by default) |
| 8 | `certificate.html` | Offline-verifying printable selective-disclosure HTML certificate card |
| 9 | `morning_brief.html` | Zero-CDN strict-CSP Morning Brief executive digest |
| 10 | `ledger/journal.json` | Penny-exact balanced double-entry journal JSON |
| 11 | `ledger/qbo_journal.csv` | QuickBooks Online import-ready CSV |
| 12 | `ledger/xero_journal.csv` | Xero import-ready CSV |
| 13 | `ledger/close.beancount` | Plain-text double-entry Beancount ledger |

### 8 Independent Verification Checks (`verify_audit_packet()` & standalone `verify.py`)
1. `zip_path_safety` — Rejects `..` path traversal, absolute paths, Windows drive prefixes, symlinks, and zip bombs.
2. `manifest_valid` — Validates `omni-audit-packet-1.0` schema, required keys, and 64-hex SHA-256 formatting.
3. `manifest_files` — Recomputes exact byte count & SHA-256 for all 12 signed files and flags missing/extra files.
4. `packet_merkle_root` — Rebuilds the RFC-6962 SHA-256 Merkle tree over all manifest entries and verifies bit-for-bit root parity.
5. `close_digest` — Recomputes RFC-8785 JCS `close_digest` over `close_accounting_payload(close.json)`.
6. `vcp_proof_integrity` — Verifies `proof.json` internal `evidence_root`, `inputs_root`, `close_digest`, and `chain_hash`.
7. `disclosure_merkle_proof` — Walks the `O(log N)` Merkle inclusion path in `disclosure_proof.json` against `evidence_root`.
8. `ledger_double_entry_balance` — Independently sums every line in `ledger/journal.json` in exact integer cents proving `total_debits_cents == total_credits_cents`.

```bash
# 1. Build 13-file directory + bit-for-bit reproducible .zip archive
omni-one audit-packet --demo --out ./audit_packet --zip ./audit_packet.zip

# 2. Verify directory or .zip via Omni-One
omni-one audit-packet --verify ./audit_packet.zip

# 3. Standalone CPA verification with ZERO Omni-One installation (Python 3.10+ stdlib only)
python3 ./audit_packet/verify.py
python3 ./audit_packet/verify.py --json
```

---

## 4. Accountant PWA (`/accountant/`) — 100% Offline Browser Verifier

CPAs and lenders do **not** need Python, terminals, or an internet connection. Open [`web/accountant/index.html`](../../web/accountant/index.html) directly in Chrome, Safari, Edge, or Firefox — even via `file://` with WiFi switched off — or visit `/accountant/` when running `omni-one serve --port 5003`:

1. **Financial Review (Sections 1–8):** Drop `close.csv` or `close.json` for automated validation checks (`V1_PROFIT_GT_GMV`, missing `[file:line]` citation warnings), visual P&L waterfall bars, 5-marketplace fee benchmark comparisons, and a persistent 6-step reconciliation checklist.
2. **VCP & Selective-Disclosure Verifier (Section 8b):** Paste or select `proof.json` or `disclosure_proof.json` (`verifyVcpOffline()` / `verifyClaimDisclosureOffline()`) to verify `evidence_root`, `inputs_root`, `close_digest`, `chain_hash`, and `O(log N)` Merkle paths.
3. **Full 13-File Audit Packet Folder Verifier (Section 8c):** Drop an entire unzipped **Audit Packet** folder directly into the browser (`verifyAuditPacketFiles()`). Recomputes per-file SHA-256 digests, rebuilds the RFC-6962 `packet_merkle_root`, checks `close_digest` + selective disclosure, and verifies integer-cent double-entry ledger balance locally with zero network requests.
4. **Bidirectional Python ↔ Browser Crypto Parity ([ADR-0003](../adr/0003-vcp-v1-rfc6962-rfc8785-parity.md)):** Uses browser **Web Crypto `crypto.subtle.digest("SHA-256", ...)`** when available, and seamlessly falls back to an embedded **Pure-JS FIPS 180-4 SHA-256** implementation on `file://` Safari/Firefox or non-HTTPS LAN origins — producing bit-for-bit identical hashes to Python `hashlib.sha256`.
5. Press **`p`** (or **Print / Save PDF**) for a clean `@media print` audit sign-off sheet.

---

## 5. Double-Entry General Ledger & Cryptographic Close Diff

### Balanced Double-Entry General Ledger (`accounting_ledger.py`)
Translates any Daily Close (plus optional Tax Reserve Vault) into a penny-exact balanced double-entry journal using `decimal.Decimal` integer cents (`ROUND_HALF_UP`):

- **Mathematical Invariant:** `total_debits_cents == total_credits_cents` (`$380.47 = $380.47` across 8 balanced entries on Golden Demo with Tax Reserve Vault), holding across profitable closes, zero-GMV days, and net-loss days.
- **9-Account Chart of Accounts:** `1010 Assets:MarketplaceClearing`, `1020 Assets:TaxReserveVault`, `1200 Assets:Inventory`, `2100 Liabilities:SalesTaxPayable`, `2200 Liabilities:EstimatedIncomeTax`, `4000 Income:GrossMerchandiseSales`, `5000 Expenses:CostOfGoodsSold`, `5100 Expenses:PlatformAndPaymentFees`, `5200 Expenses:OutboundShipping`.
- **VCP-Anchored Exports:** Every journal embeds `evidence_root` and `close_digest` metadata and exports directly to **QuickBooks Online (`qbo`)**, **Xero (`xero`)**, and **Beancount (`beancount`)**:

```bash
omni-one ledger --demo --format qbo --out ./qbo_journal.csv
omni-one ledger --demo --format xero --out ./xero_journal.csv
omni-one ledger --demo --format beancount --out ./close.beancount
```

### Cryptographic Close Diff (`close_diff.py`)
`git diff` for financial closes — compares any two close bundles (`close_a → close_b`) without mutating either input:
- **Exact Profit Variance Bridge:** Decomposes `true_profit_delta_usd` (`+$84.66`, `-172 bps` margin change, **`$0.00` bridge residual** on demo pair) into GMV, fee, shipping, and COGS variances.
- **SKU Movers & Operational Deltas:** Ranks `top_gainers`, `top_decliners`, `added_skus`, `removed_skus`, `newly_urgent_reorders`, and `resolved_reorders`.
- **VCP Chain Continuity Audit:** Verifies `proof_a.chain_hash == proof_b.chain_prev` to classify `CHAIN_INTACT`, `CHAIN_BROKEN`, or `UNLINKED`.

```bash
omni-one diff --demo
omni-one diff ./close_yesterday ./close_today --format markdown
```

---

## 6. Hierarchical Portfolio & Autonomous CFO Merkle Seals

### Multi-Shop Cross-Border Portfolio Roll-Up (`portfolio_consolidator.py`, [ADR-0007](../adr/0007-portfolio-merkle-consolidation.md))
Holding companies and multi-brand operators consolidate `N` shops across all 12 ISO currencies (`USD + EUR + GBP → USD/EUR/JPY`) under one **Hierarchical RFC-6962 `portfolio_merkle_root`**:
- **Two-Tier Cryptographic Commitment:** Each child shop commits its `(shop, currency, close_digest, evidence_root, inputs_root, chain_hash, true_profit_base_minor)` as an RFC-6962 leaf with `O(log K)` per-shop inclusion proofs.
- **Symmetric Intercompany Eliminations:** Deducts inter-brand revenue and COGS symmetrically (`net_profit_impact_minor == 0`) so consolidated net profit equals the exact sum of subsidiary profits.
- **10/10 Independent Verification (`verify_portfolio_rollup()`):** Verifies `portfolio_leaves_structure`, `portfolio_leaves_order`, `leaf_hashes_integrity`, `portfolio_merkle_root`, `leaf_merkle_inclusion_proofs`, `consolidated_pnl_identity`, `leaf_profit_sum_parity`, `intercompany_elimination_invariance`, `consolidated_ledger_balance`, and `consolidated_ledger_merkle_anchor`.

```bash
omni-one portfolio --demo --base USD --verify
```

### Autonomous CFO Decision Brief (`cfo_orchestrator.py`, [ADR-0011](../adr/0011-quad-facade-sdk-and-cfo-orchestration.md))
Composes **10 core deterministic engines** (`daily_close`, `tax_cash_reserve`, `accounting_ledger`, `cash_runway`, `margin_sentinel`, `fee_auditor`, `pricing_optimizer`, `dead_stock`, `cohort_ltv`, `landed_cost`) from one canonical anchor close into a single globally ranked Priority Action Plan (**`$6,526.90/30d`** across 10 actions on demo, `impact_conservation_verified: True`), a 5-pillar CFO Health Score (`0–100`), a canonical **RFC-6962 `cfo_brief_merkle_root`**, and a zero-CDN, strict-CSP (`default-src 'none'; style-src 'unsafe-inline'; img-src data:;`) printable **`cfo_brief.html`**.

**8/8 Independent Verification Checks (`verify_cfo_brief()`):**
1. `engine_commitments_structure` · 2. `engine_summary_digests` · 3. `engine_leaf_hashes` · 4. `cfo_brief_merkle_root` · 5. `merkle_inclusion_proofs` · 6. `impact_conservation` · 7. `ledger_balanced` · 8. `health_score_pillars`.

```bash
omni-one cfo --demo --verify --html-out ./cfo_brief.html
```

---

## 7. Gold-Standard Full Recompute Audit

When an auditor holds both the close bundle and the raw source folder, one command verifies every file hash, every `[file:line]` citation, AND re-runs the entire deterministic pipeline from scratch to prove bit-for-bit reproducibility:

```bash
omni-one verify ./close_today --folder /tmp/my_shop --recompute
```

Checks verified: `close_digest` · `embedded_proof_parity` · `evidence_merkle_root` · `inputs_merkle_root` · `chain_hash` · `chain_continuity` · `source_files_unchanged` · `citations_grounded` · `deterministic_recomputation`.

---

← [02 — Money, True Profit & Tax Vault](./02-money-and-tax-vault.md) | [Wiki Hub](./README.md) | **Next:** [04 — Daily Habits: Auto-Watch, Persistent Done-List & 30-Day Streaks →](./04-daily-habits-watch-and-done.md)
