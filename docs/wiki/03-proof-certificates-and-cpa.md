# 03 — Proof Certificates, Selective Disclosure & CPA Verification

> **Prove your profit to a bank, landlord, or wholesale supplier — without handing over your customer list, angry DMs, or factory unit costs.**

![Verifiable Close Protocol (VCP v1) — Merkle Proofs & Selective Disclosure](../assets/diagrams/02-vcp-merkle-selective-disclosure.svg)

---

## Why Traditional Spreadsheets & AI Summaries Fail Audits

When a small shop sends a PDF profit summary to a CPA, commercial landlord, or SBA lender, the reviewer has no mathematical way to know:
1. Did an AI hallucinate the total?
2. Did someone quietly edit a cell in Excel before exporting?
3. Did the owner omit a refund file or alter a historical month?

**Verifiable Close Protocol (VCP v1)** eliminates that trust gap using pure standard cryptography (`SHA-256`, **RFC-8785 JCS** canonical JSON, and **RFC-6962** domain-separated Merkle trees) — **$0 cost, zero cloud notary, 100% offline verifiable**.

---

## Selective Disclosure: Share One Number, Keep Everything Else Private

A full Daily Close contains ~42+ verifiable claims (`proof.json`): KPIs, per-SKU unit margins, supplier costs, inventory rows, and customer complaint citations.

With **Selective Disclosure** (`omni-one prove`), you generate an **$O(\log N)$ Merkle inclusion proof** (`disclosure_proof.json` + optional standalone printable HTML certificate card) that reveals **ONLY** the claim you choose — for example `kpi:true_profit = $169.09` — along with 6 sibling hashes leading up to `evidence_root`:

```bash
# 1. Run your daily close (emits close.json + proof.json)
omni-one close --demo --out ./close_today

# 2. Export a zero-PII Selective-Disclosure Certificate for True Profit ONLY
omni-one prove ./close_today --claim kpi:true_profit --out ./profit_cert.json
```

What the recipient sees vs. what stays cryptographically redacted:

| Disclosed to Bank / Landlord | Cryptographically Redacted (Never Leaves Your Laptop) |
|---|---|
| `claim_id`: `kpi:true_profit` | Customer names, emails & Instagram DMs |
| `value`: `$169.09` (`shop`, `date`) | Supplier names & factory unit costs (`$4.00/tote`) |
| `6` sibling SHA-256 hashes (`merkle_path`) | Order-level SKU margins & customer reviews |
| `evidence_root` & `close_digest` | All other 41 claims in the close |

You can also export this directly from the Daily Close PWA (`🔐 VCP Proof` tab → select `kpi:true_profit` → **🔏 Export Selective-Disclosure Cert**).

---

## How Verification Works (End-to-End Sequence)

```mermaid
sequenceDiagram
    participant Owner as "Shop Owner (Laptop)"
    participant Engine as "Omni-One VCP Engine"
    participant CPA as "Accountant / Lender (Offline Browser)"

    Owner->>Engine: "Drop raw CSVs + invoice photo"
    Engine->>Engine: "Compute deterministic close + inputs_root + evidence_root + chain_hash"
    Engine-->>Owner: "close.json + proof.json + morning_brief.html"
    Owner->>Engine: "omni-one prove --claim kpi:true_profit"
    Engine-->>Owner: "disclosure_proof.json (1 claim + 6 sibling hashes)"
    Owner->>CPA: "Email disclosure_proof.json (or full proof.json)"
    CPA->>CPA: "Open Accountant PWA (file://, WiFi OFF)"
    CPA->>CPA: "Recompute SHA-256(0x00 || JCS(claim)) & walk 0x01 Merkle nodes"
    CPA-->>Owner: "VERIFIED (bit-for-bit match to evidence_root)"
```

---

## Live "$1 Tamper Test" (Try It in 15 Seconds)

Want to prove to your CPA or partner that **nobody — not even you — can alter a single dollar without being caught instantly**? Run this 4-step test:

```bash
# Step 1: Generate a verifiable demo close + selective-disclosure cert
omni-one close --demo --out ./tamper_demo
omni-one prove ./tamper_demo --claim kpi:true_profit --out ./tamper_demo/cert.json

# Step 2: Verify the untouched bundle & certificate -> PASS (exit 0)
omni-one verify ./tamper_demo
omni-one verify --disclosure ./tamper_demo/cert.json

# Step 3: Inflate True Profit by just $1.00 ($169.09 -> $170.09)
python3 -c "
from pathlib import Path
p = Path('./tamper_demo/cert.json')
p.write_text(p.read_text().replace('169.09', '170.09'))
"

# Step 4: Re-verify -> INSTANT TAMPER DETECTED (exit 1)
omni-one verify --disclosure ./tamper_demo/cert.json
```

**Why it fails immediately:** Changing `169.09` to `170.09` changes `SHA-256(0x00 || canonical_json(claim))`, which breaks `leaf_hash` AND propagates all 6 levels up the Merkle tree so the computed root no longer matches `evidence_root`.

---

## 60-Second Accountant PWA Offline Audit Workflow

CPAs and lenders do **not** need Python, terminals, or an internet connection.

1. Open [`web/accountant/index.html`](../../web/accountant/index.html) directly in Chrome, Safari, Edge, or Firefox (even via `file://` with airplane mode on).
2. **Optional financial review (Sections 1–8):** Drop `close.csv` or `close.json` to inspect:
   - Automated validation checks (`V1_PROFIT_GT_GMV`, negative cost guards, missing `[file:line]` flags)
   - Visual P&L waterfall bars (`GMV → Fees → Shipping → COGS → Profit`)
   - 5-marketplace fee benchmark comparison (Shopify, Etsy, Amazon, TikTok, eBay)
   - Persistent 6-step reconciliation sign-off checklist (saved per close date)
3. **Cryptographic audit (Section 8b):** Paste or choose **either**:
   - Full **`proof.json`** (checks `evidence_root`, `inputs_root`, `close_digest`, and `chain_hash`), **OR**
   - Selective-disclosure **`disclosure_proof.json`** (auto-detected; checks `leaf_hash_ok` and `merkle_inclusion_ok`).
4. Click **🔐 Verify VCP Proof / Cert (Offline)**.
   - Uses browser **Web Crypto `SHA-256`** when available, and automatically switches to an embedded **Pure-JS FIPS 180-4 SHA-256** engine on `file://` Safari/Firefox or non-HTTPS LAN origins.
5. Press **`p`** (or **Print / Save PDF**) to archive the clean audit sheet.

---

## Full CLI Recompute Verification (Gold Standard)

When an auditor also has access to the raw source folder, one command verifies every file hash, every `[file:line]` citation, AND re-runs the entire deterministic pipeline from scratch to prove bit-for-bit reproducibility:

```bash
omni-one verify ./close_today --folder /tmp/my_shop --recompute
```

Checks verified:
- `close_digest` · `embedded_proof_parity` · `evidence_merkle_root` · `inputs_merkle_root` · `chain_hash` · `chain_continuity` · `source_files_unchanged` · `citations_grounded` · `deterministic_recomputation`

---

**Next:** [04 — Daily Habits: Auto-Watch, Persistent Done-List & 30-Day Streaks →](./04-daily-habits-watch-and-done.md)
