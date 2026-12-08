# ADR-0021: ASC 740 Corporate Tax Provision & IRC §41 R&D Credit + 8-Engine Merkle-of-Merkles Board Pack Orchestrator Architecture (Omni-One v4.0.0 Major Release)

- **Status:** Accepted (Omni-One v4.0.0 Major Release — 60 MCP Tools · 8 Live Zero-CDN Studios)
- **Date:** 2026-12-08
- **Deciders:** Omni-One Core Architecture
- **Related:** [ADR-0001](./0001-zero-llm-arithmetic.md), [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md), [ADR-0005](./0005-self-verifying-audit-packets.md), [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md), [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md), [ADR-0012](./0012-recurring-revenue-and-economic-nexus.md), [ADR-0014](./0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md), [ADR-0018](./0018-cap-table-and-intercompany-consolidation.md), [ADR-0019](./0019-debt-covenants-and-asc606-rev-rec.md), [ADR-0020](./0020-treasury-sweep-and-inventory-costing.md)

---

## Status

**Accepted (Omni-One v4.0.0 Major Release)** — Completes Omni-One's boardroom-ready corporate finance architecture by establishing two flagship deterministic engines — the **ASC 740 Corporate Tax Provision, Schedule M-1, DTA/DTL, IRC §41 R&D Credit & IRC §6655 Safe-Harbor Engine (`taxprov-1.0`)** and the **8-Engine Board Pack Orchestrator & RFC-6962 Merkle-of-Merkles Governance Packet Engine (`boardpack-1.0`)** — engineered with exact integer-cent `Decimal` (`ROUND_HALF_UP`) and rational `fractions.Fraction` Hamilton Largest-Remainder arithmetic (`0c` conservation drift), zero LLM arithmetic, zero external runtime dependencies, strict-CSP zero-CDN printable board packets, and full v4.0.0 parity across all eight delivery surfaces:

1. **MCP v4.0 Surface (`60 tools · 39 URIs · 4 prompts` — 60-Tool Milestone):** `src/omni_one/mcp_server.py` -> `src/omni_one/mcp/` (`tools.py`, `resources.py`, `prompts.py`).
2. **CLI Surface (`40` tabs / commands, adding `tax-provision` & `board-pack`):** `src/omni_one/cli.py` -> `src/omni_one/cli_commands/sidecars.py`.
3. **REST API Surface (`47` TypeScript SDK endpoints):** `src/omni_one/api/ops.py` -> `src/omni_one/api/routes/seller_sidecars.py` (`POST /api/v1/seller/tax-provision`, `POST /api/v1/seller/board-pack`).
4. **Python SDK Surface:** `src/omni_one/client.py` -> `src/omni_one/sdk/` (bit-for-bit local + HTTP parity for `compute_tax_provision()` and `generate_board_pack()`).
5. **TypeScript SDK (`@omni-one/sdk-ts` v4.0.0):** `sdks/ts/package.json`, `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` (`47` endpoints, `computeTaxProvision()`, `generateBoardPack()`, 11 strongly typed v4.0 interfaces aligned bit-for-bit to `taxprov-1.0` & `boardpack-1.0`, zero runtime dependencies, `396` offline smoke checks).
6. **42-Engine Benchmarks Suite:** `benchmarks/bench_suite.py` & `docs/BENCHMARKS.md` (deterministic micro-benchmark latency, throughput, and exact conservation invariants across **42** Seller OS & corporate-finance engines).
7. **4,684+ Algebraic Property Proofs:** `tests/unit/test_property_invariants*.py` (seedable stdlib-only algebraic conservation proofs covering `0c` Schedule M-1 book-to-tax reconciliation, `0c` IRC §164 state-tax deduction, `0c` ASC 740 current + deferred provision conservation, `0c` ASC 740-10-50-12 ETR reconciliation, IRC §41 ASC 14%/6% & `$500k` QSB payroll-offset statutory cap enforcement, `0c` IRC §6655 Hamilton quarterly installment splits, balanced CPA ASC 740 GL journals, 8-engine Board Pack sub-engine verification, 100-point governance rubric conservation, depth-3 RFC-6962 Merkle-of-Merkles `O(log 8)` inclusion proofs & tamper detection, and strict-CSP HTML validation).
8. **8 Live Zero-CDN Browser Studios (`#board-studio` + 7 prior studios):** `web/index.html` (Showcase Edition 4.0 launching our **8th live zero-CDN browser studio** — the **Live 8-Engine Board Pack & Merkle-of-Merkles Governance Studio (`#board-studio`)** — alongside `#treasury-studio`, `#debt-studio`, `#captable-studio`, `#vcp-studio`, `#nexus-studio`, `#runway-studio`, and `#poas-studio`).

---

## Context

Through v3.9 ([ADR-0001](./0001-zero-llm-arithmetic.md) through [ADR-0020](./0020-treasury-sweep-and-inventory-costing.md)), Omni-One delivered 40 deterministic finance, treasury, inventory, equity, debt, and accounting engines. Yet preparing for an institutional board meeting, CPA financial-statement audit, or Series A/B diligence room still exposed two final executive-level gaps:

1. **ASC 740 Corporate Income Tax Provision, Schedule M-1, IRC §41 R&D Credits & IRC §6655 Safe-Harbor Compliance:**
   - Growing C-Corporations and venture-backed commerce brands routinely discover at year-end audit that interim tax accruals carry material misstatements because ad-hoc spreadsheets mishandle four coupled statutory rules:
     1. *Broken Book-to-Tax Schedule M-1 bridges & IRC §164 state deductibility:* Permanent differences (50% disallowed meals under IRC §274(n), tax-exempt municipal bond interest, non-deductible penalties under IRC §162(f)) and temporary differences (MACRS accelerated depreciation DTLs vs. ASC 606 deferred revenue tax acceleration, Sec. 461 accrued bonus/warranty reserves, and ASC 326 CECL bad-debt DTAs) frequently fail to reconcile Pre-Tax Book Income to Taxable Income and federal taxable income (net of deductible state income tax under IRC §164, yielding $r_{\text{combined}} = r_{\text{fed}} + r_{\text{state}} (1 - r_{\text{fed}})$) to `0c`.
     2. *Unreconciled Effective Tax Rate (ETR) footnotes:* Under **FASB ASC 740-10-50-12**, auditors require a penny-exact bridge from Expected Tax at the Federal Statutory Rate (`21.0%`) through net state tax, permanent differences, valuation allowance (ASC 740-10-30-5), and R&D credits directly to Total Tax Provision (`0c` drift).
     3. *Miscomputed IRC §41 R&D Tax Credits & QSB Payroll Offsets:* Teams routinely miscalculate the **Alternative Simplified Credit (14% of QREs exceeding 50% of the prior 3-year average, or 6% startup rate with no prior QRE history)** or forget to enforce the statutory **`$500,000.00` Qualified Small Business (QSB) FICA payroll-tax offset cap** under IRC §41(h).
     4. *IRC §6655 underpayment penalties & unbalanced tax GL journals:* Quarterly corporate estimated tax installments (`April 15`, `June 15`, `September 15`, `December 15`) lose pennies under naive `/ 4` division instead of exact Hamilton apportionment, and disconnected tax workpapers leave `8100`/`2310` (Current Federal), `8110`/`2320` (Current State), and `1420`/`8150`/`2510` (DTA / Deferred Expense / DTL) out of balance.

2. **Boardroom Governance Silos & End-to-End Cryptographic Provenance Across 8 Corporate Finance Engines:**
   - Even when individual accounting engines (GAAP 3-Statements, Recurring Revenue Subscriptions, Working-Capital Cash Runway, Cap Table, Debt Covenants, Treasury FDIC Sweep, ASC 606 Rev-Rec, and Multi-Entity ASC 830 Intercompany Consolidation) are mathematically exact on their own, CFOs spend 2–4 days every quarter copy-pasting KPIs into slide decks — introducing transcription errors, stale snapshots, missing board motions, and unprovable provenance.
   - Institutional boards and Audit Committees need a **single live-composed orchestrator** that runs all 8 corporate-finance engines deterministically in one pass, scores board readiness on a transparent 100-point weighted rubric, ranks actionable board resolutions anchored to verbatim `[engine:code]` citations, seals all 8 child engines' 64-hex RFC-6962 roots (5 native + 3 canonically derived) into a **depth-3 Merkle-of-Merkles binary tree** with `O(log 8) = 3`-step inclusion proofs per pillar (`verify_board_pack_merkle_chain`), and renders an offline-printable strict-CSP zero-CDN HTML board packet.

---

## Decision

Omni-One v4.0.0 introduces two flagship pure deterministic engines governed by [ADR-0001](./0001-zero-llm-arithmetic.md) (Zero-LLM Arithmetic), [ADR-0002](./0002-pure-sidecar-contract-stability.md) (Pure-Sidecar Isolation), [ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md) (RFC-6962 / RFC-8785 Merkle Commitments), and [ADR-0010](./0010-exact-apportionment-and-zero-penny-drift.md) (Exact Integer Minor Units & Hamilton Largest-Remainder Apportionment), delivered with full Quad-Facade parity across **MCP v4.0 (`60 tools · 39 URIs · 4 prompts`)**, **CLI (`40` tabs)**, **REST API (`47` TS endpoints)**, **Python SDK**, **`@omni-one/sdk-ts` v4.0.0 (`47` endpoints, `396` offline checks)**, **`42` benchmarks**, **`4,684+` algebraic property proofs**, and **8 Live Zero-CDN Browser Studios (`#board-studio`)**.

```text
  Pre-Tax Book Income + M-1 Perm/Temp Items + QREs           8 Live Corporate-Finance Engines (PILLAR_ENGINE_IDS)
  (Fed 21% + State 6.5% -> 26.135% Combined, §6655)          (Statements, Subs, Runway, CapTable, Debt, Treasury, RevRec, Interco)
                        │                                                                   │
                        ▼  Exact Decimal + Hamilton §6655                                   ▼  Live Fan-Out / Fan-In + RFC-6962
  ┌───────────────────────────────────────────────────────┐       ┌──────────────────────────────────────────────────────────┐
  │  ASC 740 Corporate Tax Provision & R&D Credit Engine  │       │  8-Engine Board Pack & Merkle-of-Merkles Orchestrator    │
  │  (src/omni_one/packs/tax_provision.py)                │       │  (src/omni_one/packs/board_pack.py)                      │
  │  ├── Schema: taxprov-1.0                              │       │  ├── Schema: boardpack-1.0                               │
  │  ├── Exact 0c Schedule M-1 Bridge + IRC §164:         │       │  ├── Live Composition of 8 Corporate-Finance Engines:    │
  │  │   • Book + Perm + Temp === Taxable ($840k, 0c)     │       │  │   • 5 native + 3 derived canonical 64-hex child roots   │
  │  │   • Fed Taxable === Taxable - State Tax ($785.4k)  │       │  │   • all_subengines_verified: True (8/8 verified)        │
  │  ├── Exact 0c ASC 740 Current + Deferred Provision:   │       │  ├── Transparent 100-Point Board Readiness Rubric:       │
  │  │   • $181,734.00 + $6,533.75 === $188,267.75 (0c)   │       │  │   • 15+12+13+12+15+11+11+11 === 100 max_points        │
  │  ├── Exact 0c ASC 740-10-50-12 ETR Bridge (22.15%)    │       │  ├── Ranked Board Resolutions (9 motions, verbatim cites)│
  │  ├── IRC §41 ASC 14%/6% ($37.8k) & $500k QSB Cap      │       │  ├── Depth-3 RFC-6962 Merkle-of-Merkles + O(log 8) Proofs│
  │  ├── IRC §6655 Hamilton Q1–Q4 Safe Harbor ($160k, 0c) │       │  │   • leaf_i = SHA256(0x00 || JCS(pillar_commitment_i)) │
  │  ├── Balanced CPA GL (7 lines, $213,096 DR === CR)    │       │  │   • board_pack_merkle_root commits all 8 engines        │
  │  └── RFC-6962 `taxprov_merkle_root` (15 leaves)       │       │  └── Zero-CDN Strict-CSP HTML (`default-src 'none'`)     │
  └──────────────────────────┬────────────────────────────┘       └────────────────────────────┬─────────────────────────────┘
                             │                                                                 │
                             └────────────────────────────────┬────────────────────────────────┘
                                                              ▼
               ┌──────────────────────────────────────────────────────────────────────────────────────────┐
               │   Omni-One v4.0.0 Full 8-Surface Parity — 60 MCP Tools · 47 TS EP · 8 Zero-CDN Studios   │
               │  • MCP v4.0 (`60 tools · 39 URIs · 4 prompts`)   • @omni-one/sdk-ts v4.0.0 (`47 EP`)     │
               │  • CLI (`40` tabs: `tax-provision`, `board-pack`) • `42` Engine Benchmarks               │
               │  • REST (`/seller/tax-provision`,                • `4,684+` Algebraic Property Proofs    │
               │          `/seller/board-pack`)                   • 8 Live Zero-CDN Studios (`#board-     │
               │  • Python SDK (local + HTTP bit-for-bit parity)    studio` + 7 prior studios)            │
               └──────────────────────────────────────────────────────────────────────────────────────────┘
```

### 1. ASC 740 Corporate Tax Provision, Schedule M-1, IRC §41 R&D Credit & IRC §6655 Safe Harbor (`taxprov-1.0`)

Every M-1 adjustment, enacted federal/state statutory rate calculation (`FEDERAL_STATUTORY_RATE_PCT = 21.0%`), IRC §164 state-tax deductibility, DTA/DTL schedule, valuation allowance, ASC 740-10-50-12 ETR reconciliation bridge, IRC §41 R&D credit computation, IRC §6655 quarterly safe-harbor installment, and CPA GL entry in `src/omni_one/packs/tax_provision.py` executes strictly in exact integer cents (`decimal.Decimal`, `ROUND_HALF_UP`) and exact rational Hamilton Largest-Remainder apportionment. Before returning, the engine asserts five coupled mathematical invariants plus an RFC-6962 cryptographic root:

1. **Exact `0c` Schedule M-1 Book-to-Tax Bridge & IRC §164 Federal Deductibility (`m1_bridge_verified: True`):**
   - Reconciles Pre-Tax Book Income ($I_{\text{book}}$) through itemized permanent differences ($P$) and temporary differences ($T$) to Taxable Income ($I_{\text{tax}}$), deducts current state income tax ($T_{\text{state}} = r_{\text{state}} \cdot \max(0, I_{\text{tax}})$) under IRC §164 to obtain Federal Taxable Income ($I_{\text{fed}}$), and derives the exact net state & combined enacted statutory rates:
     $$I_{\text{tax}} \;\equiv\; I_{\text{book}} + \sum_i P_i + \sum_j T_j, \qquad I_{\text{fed}} \;\equiv\; \max(0, I_{\text{tax}} - T_{\text{state}}), \qquad r_{\text{combined}} = r_{\text{fed}} + r_{\text{state}}(1 - r_{\text{fed}})$$
   - Golden demo (`our shop`, TY `2026`, `ESTIMATED_PAYMENT_DUE`): Pre-Tax Book **`$850,000.00`** `+ $15,000.00` net permanent (`+$18,000` 50% Meals, `-$10,000` Muni Interest, `+$7,000` Penalties) `- $25,000.00` net temporary (`-$120,000` MACRS DTL, `+$45,000` ASC 606 Deferred Rev DTA, `+$35,000` Sec. 461 Accruals DTA, `+$15,000` ASC 326 CECL DTA) `=== $840,000.00` taxable income; state tax (`6.5%`) `= $54,600.00` -> federal taxable income **`$785,400.00`**; combined enacted statutory rate **`26.135%`** (`21.0%` federal `+ 5.135%` net state).

2. **Exact `0c` ASC 740 Current + Deferred Tax Provision Conservation (`provision_conservation_verified: True`):**
   - Computes gross current federal tax (`21.0% * $785,400 = $164,934.00`), applies the IRC §41 R&D credit (`-$37,800.00` -> `$127,134.00` net federal) plus current state tax (`$54,600.00`) for Net Current Tax **`$181,734.00`**, computes DTA (`$24,828.25`) vs. DTL (`$31,362.00`) for Net Deferred Tax Expense **`+$6,533.75`**, and asserts exact `0c` additivity:
     $$E_{\text{cur\_net}} \;\equiv\; T_{\text{fed\_net}} + T_{\text{state}}, \qquad E_{\text{total}} \;\equiv\; E_{\text{cur\_net}} + E_{\text{def}} \qquad (\text{0c drift})$$
   - Golden demo: `$181,734.00 + $6,533.75 === $188,267.75` Total ASC 740 Provision (`22.15%` ETR, `+115 bps` vs. `21.0%` federal, `-399 bps` vs. `26.135%` combined statutory), yielding Net Income After Tax **`$661,732.25`**.

3. **Exact `0c` ASC 740-10-50-12 Statutory-to-ETR Reconciliation (`etr_reconciliation_verified: True`):**
   - Reconciles Expected Tax at Federal Statutory Rate (`21.0% * $850,000 = $178,500.00`) through every statutory rate driver (`+$43,647.50` Net State Tax, `+$4,704.30` Meals, `-$2,613.50` Muni Interest, `+$1,829.45` Penalties, `-$37,800.00` IRC §41 R&D Credit; sum `+$9,767.75`) directly to Total Tax Provision **`$188,267.75`** (`0c` drift):
     $$r_{\text{fed}} \cdot I_{\text{book}} + \sum_{k \in \text{bridge}} \Delta T_k \;\equiv\; E_{\text{total}} \qquad (\text{0c drift})$$

4. **IRC §41 Alternative Simplified Credit (ASC 14% / 6%) & QSB `$500k` Payroll-Tax Offset Cap (`rd_credit_detail`):**
   - Computes `14.0%` of current-year QREs exceeding `50%` of the prior 3-year average (`ASC_STANDARD_14PCT`) or `6.0%` startup rate (`ASC_STARTUP_6PCT`) when no prior 3-year QREs exist, and strictly caps IRC §41(h) QSB payroll-tax offsets at `QSB_PAYROLL_OFFSET_CAP_CENTS = 50_000_000` (`$500,000.00`):
     $$C_{\text{ASC}} = \begin{cases} 0.14 \cdot \max\!\big(0,\; \text{QRE}_0 - 0.50 \cdot \overline{\text{QRE}}_{-3:-1}\big), & \text{if } \overline{\text{QRE}}_{-3:-1} > 0 \\ 0.06 \cdot \text{QRE}_0, & \text{if } \overline{\text{QRE}}_{-3:-1} = 0 \end{cases}$$
   - Golden demo: `$420,000.00` current QRE vs. `50%` of `$300,000.00` prior 3-yr avg (`$150,000.00` base) = `$270,000.00` excess QRE -> `14.0%` credit = **`$37,800.00`** applied to current federal tax (`qsb_payroll_offset_cap_usd = $500,000.00`).

5. **Exact `0c` IRC §6655 Hamilton Quarterly Safe Harbor (`quarterly_schedule_verified: True`), Balanced CPA GL (`journal_balanced: True`) & RFC-6962 `taxprov_merkle_root`:**
   - Computes annual required safe harbor (`PRIOR_YEAR_100PCT_SAFE_HARBOR`, `$160,000.00` in golden demo) and apportions across Q1–Q4 (`2026-04-15`, `2026-06-15`, `2026-09-15`, `2026-12-15`) via exact Hamilton Largest-Remainder (`$40,000.00 x 4 === $160,000.00`, `$120,000.00` paid YTD, `$40,000.00` Q4 cash due, `$21,734.00` extension true-up due `2027-04-15`, `0c` drift).
   - Emits `7` balanced double-entry CPA ASC 740 GL lines (`8100`/`2310` Current Federal `$127,134.00`, `8110`/`2320` Current State `$54,600.00`, `1420` DTA `$24,828.25`, `8150` Deferred Tax Expense `$6,533.75`, `2510` DTL `$31,362.00` -> **`$213,096.00` DR === `$213,096.00` CR**, `0c` drift), sealed under 15-leaf RFC-6962 SHA-256 `taxprov_merkle_root` (`81fb19a92aa68e3595a91b8afb4871ebf722e773c6ae2309c2e4efa1164935f7`).

### 2. 8-Engine Board Pack Orchestrator & RFC-6962 Merkle-of-Merkles Governance Packet (`boardpack-1.0`)

`src/omni_one/packs/board_pack.py` composes 8 independent, deterministic Omni-One corporate-finance engines (`PILLAR_ENGINE_IDS`) live in a single offline pass without duplicating arithmetic or mutating child outputs:

| Pillar # | `pillar_id` | Schema | Max Weight | Golden Score | Golden Status | Merkle Root Source |
|---:|---|---|---:|---:|---|---|
| 1 | `financial_statements` | `statements-1.0` | `15` | `15 / 15` | `TIED_OUT_CLEAN` | `derived:rfc6962_canonical_sha256` |
| 2 | `subscription_metrics` | `subscriptions-1.0` | `12` | `10 / 12` | `HYPERGROWTH` | `derived:rfc6962_canonical_sha256` |
| 3 | `cash_runway` | `runway-1.0` | `13` | `4 / 13` | `SQUEEZE_RISK` | `derived:rfc6962_canonical_sha256` |
| 4 | `cap_table` | `captable-1.0` | `12` | `8 / 12` | `CONTROL_ALERT` | `native:cap_table_merkle_root` |
| 5 | `debt_covenants` | `debt-1.0` | `15` | `4 / 15` | `COVENANT_BREACH` | `native:debt_merkle_root` |
| 6 | `treasury_sweep` | `treasury-1.0` | `11` | `4 / 11` | `FDIC_RISK_CRITICAL` | `native:treasury_merkle_root` |
| 7 | `rev_rec` | `revrec-1.0` | `11` | `10 / 11` | `AUDIT_READY` | `native:revrec_merkle_root` |
| 8 | `intercompany_consolidation` | `interco-1.0` | `11` | `8 / 11` | `RECONCILIATION_ACTION_NEEDED` | `native:consolidation_merkle_root` |
| **TOTAL** | **8 Live Engines** | **`boardpack-1.0`** | **`100`** | **`63 / 100` (`D`)** | **`CRITICAL_GOVERNANCE_ALERT`** | **5 native + 3 derived -> Depth-3 RFC-6962** |

Before returning, the Board Pack orchestrator asserts four master governance & cryptographic invariants:

1. **All 8 Sub-Engines Verified (`all_subengines_verified: True`):**
   - Verifies every single one of the 8 composed child engines passed all internal conservation, tie-out, and balanced-journal invariants (`pillar_count === 8`, `all(p.verified for p in pillars)`).
2. **Transparent 100-Point Board Readiness Governance Rubric (`governance_score_valid: True`):**
   - Evaluates transparent per-pillar criteria (`governance_rubric`, 8 pillar breakdown objects) whose weights sum strictly to `100` (`15+12+13+12+15+11+11+11 === 100`) and whose earned points sum strictly to `governance_score` (`63 / 100`, Grade `D`, status `CRITICAL_GOVERNANCE_ALERT` in golden demo), emitting `9` ranked `board_resolutions` (`3 CRITICAL`, `3 HIGH`, `3 MEDIUM`, total exposure `$9,693,128.40`) with verbatim `[engine:code]` citations (`[debt_covenants:DSCR, FCCR]`, `[treasury_sweep:UNINSURED_DEPOSIT_RISK]`, `[cash_runway:day_3]`, etc.).
3. **Depth-3 RFC-6962 Merkle-of-Merkles Provenance Chain + `O(log 8)` Inclusion Proofs (`merkle_chain_verified: True`):**
   - Commits each child engine's canonical 64-hex root ($R_i$; `5` native RFC-6962 roots + `3` derived canonical SHA-256 roots) together with its governance metadata via RFC-8785 JCS canonical JSON and RFC-6962 domain separation ([ADR-0003](./0003-vcp-v1-rfc6962-rfc8785-parity.md), `src/omni_one/core/proof.py`), emitting a 3-step `merkle_proof` per pillar and sealing all 8 leaves into `board_pack_merkle_root`:
     $$L_i = \text{SHA-256}\!\big(\texttt{0x00} \parallel \text{JCS}(\text{pillar\_commitment}_i)\big), \qquad R_{\text{board}} = \text{MerkleRoot}_{\text{RFC-6962}}(L_0, \dots, L_7)$$
   - Golden demo `board_pack_merkle_root`: `cb9b0106d58c57649b55912dc191fbca6ec2ceb69522327e0f4688900ca704eb`. Independent verifier `verify_board_pack_merkle_chain()` (and `@omni-one/sdk-ts`'s offline test verifier) recomputes all 8 `leaf_hash`es, walks all 8 3-step `merkle_proof` paths, and detects any 1-nibble child tamper.
4. **Zero-CDN Strict-CSP Printable HTML Board Packet (`strict_csp_html_verified: True`):**
   - When `include_html: True`, renders a self-contained printable HTML board packet enforcing `Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; img-src data:;` with zero external CDN links and zero `<script>` tags; when `include_html: False`, omits HTML while preserving `strict_csp_html_verified: True`.

### 3. Architectural Boundaries & Full v4.0.0 8-Surface Parity — 60 MCP Tools · 47 TS Endpoints · 8 Live Zero-CDN Studios (`#board-studio`)

Following [ADR-0002](./0002-pure-sidecar-contract-stability.md), [ADR-0008](./0008-modular-cli-and-mcp-facades.md), [ADR-0009](./0009-triple-facade-api-modularization.md), and [ADR-0011](./0011-quad-facade-sdk-and-cfo-orchestration.md) through [ADR-0020](./0020-treasury-sweep-and-inventory-costing.md):

- **Zero mutation of `build_daily_close()` or frozen OpenAPI snapshot:** Both `tax_provision.py` and `board_pack.py` ship strictly as additive pure sidecar modules (`copy.deepcopy` defensive isolation). They never modify `seller_close.py`, golden Seed-42 KPIs (`GMV $274.00`, `true_profit $169.09`), VCP v1 daily-close digests, or the immutable pinned OpenAPI 1.1.0 generated snapshot (`sdks/gen/`).
- **8th Live Zero-CDN Browser Studio (`#board-studio`):** Showcase Edition 4.0 (`web/index.html`) launches an interactive **Live 8-Engine Board Pack & Merkle-of-Merkles Governance Studio (`#board-studio`)** directly alongside `#treasury-studio`, `#debt-studio`, `#captable-studio`, `#vcp-studio`, `#nexus-studio`, `#runway-studio`, and `#poas-studio` — letting founders, CFOs, and directors inspect all 8 live corporate-finance pillars, simulate board-readiness rubric changes, verify the depth-3 RFC-6962 Merkle-of-Merkles chain with 1-click tamper simulation, and preview ranked board resolutions offline with zero CDN dependencies.

| Surface | Modules / Entrypoints | v4.0.0 Parity Addition |
|---|---|---|
| **MCP v4.0 (`60 tools · 39 URIs · 4 prompts`)** | `src/omni_one/mcp_server.py` -> `src/omni_one/mcp/{tools,resources,prompts}.py` | ASC 740 Corporate Tax Provision (`taxprov-1.0`) & 8-Engine Board Pack Orchestrator (`boardpack-1.0`) MCP tools and read-only URI resources (**60 MCP Tools Milestone**: `60 tools · 39 URIs · 4 prompts`) |
| **CLI (`40` tabs)** | `src/omni_one/cli.py` -> `src/omni_one/cli_commands/sidecars.py` | Deterministic JSON / Markdown / Terminal / HTML commands `omni-one tax-provision` and `omni-one board-pack` completing `40` CLI tabs |
| **REST API (`47` TS endpoints)** | `src/omni_one/api/ops.py` -> `src/omni_one/api/routes/seller_sidecars.py` | `POST /api/v1/seller/tax-provision` & `POST /api/v1/seller/board-pack` |
| **Python SDK** | `src/omni_one/client.py` -> `src/omni_one/sdk/` | Local + HTTP bit-for-bit parity methods `compute_tax_provision()` and `generate_board_pack()` |
| **TypeScript SDK (`@omni-one/sdk-ts` v4.0.0)** | `sdks/ts/package.json`, `sdks/ts/src/{index,close}.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` | Zero-dependency fetch client: `SDK_VERSION = "4.0.0"`, `47` `ENDPOINTS` (`sellerTaxProvision`, `sellerBoardPack`), 11 strongly typed interfaces (`TaxProvisionRequest`, `TaxProvisionM1Bridge`, `TaxProvisionSummary`, `TaxProvisionQuarterlyRow`, `TaxProvisionJournalEntry`, `TaxProvisionResponse`, `BoardPackRequest`, `BoardPackPillarCard`, `BoardPackResolution`, `BoardPackMerkleChain`, `BoardPackResponse`), `computeTaxProvision()`, `generateBoardPack()` (`396` offline smoke checks) |
| **42-Engine Benchmarks** | `benchmarks/bench_suite.py`, `docs/BENCHMARKS.md` | Deterministic micro-benchmark coverage across **42** Seller OS & corporate-finance engines including `tax_provision` and `board_pack` |
| **4,684+ Algebraic Property Proofs** | `tests/unit/test_property_invariants*.py` | Seedable stdlib-only property proofs asserting `0c` Schedule M-1 bridge, IRC §164 deductibility, `0c` ASC 740 current+deferred & ETR reconciliation, IRC §41 `$500k` QSB cap, `0c` IRC §6655 Hamilton quarterly installments, balanced CPA tax GL, 8-engine Board Pack verification, 100-pt rubric conservation, depth-3 RFC-6962 Merkle-of-Merkles `O(log 8)` proof verification & tamper sensitivity, and strict-CSP HTML |
| **8 Live Zero-CDN Studios (`#board-studio`)** | `web/index.html` | Launches our **8th live zero-CDN browser studio** — **Live 8-Engine Board Pack & Merkle-of-Merkles Studio (`#board-studio`)** alongside `#treasury-studio`, `#debt-studio`, `#captable-studio`, `#vcp-studio`, `#nexus-studio`, `#runway-studio`, and `#poas-studio` |

### Architecture Comparison Summary

| Criterion | Enterprise Tax Provision & Board Portal Suites (OneSource / Longview / Diligent / Mosaic) | Manual Spreadsheets & Slide Decks | **Pure Local-First Exact-Decimal/Fraction Engines + Merkle-of-Merkles Board Pack (Chosen)** |
|---|---|---|---|
| Cost & data sovereignty | `$40,000–$200,000+/yr` enterprise SaaS + third-party cloud custody of tax workpapers & board packets | Free, high audit-adjustment & copy-paste transcription risk | **`$0`, 100% local/offline, stdlib-only, zero external runtime dependencies** |
| ASC 740 tax provision, IRC §41 R&D & IRC §6655 safe harbor | Heavy Big-4 configured SaaS; opaque ETR workpapers decoupled from GL | Broken M-1/ETR links, missed IRC §164 state deductibility or `$500k` QSB caps, float rounding on estimates | **Exact `0c` M-1 bridge (`m1_bridge_verified`), IRC §164 combined rate (`26.135%`), current+deferred (`provision_conservation_verified`), ASC 740-10-50-12 ETR bridge (`etr_reconciliation_verified`), IRC §41 ASC 14%/6% & `$500k` QSB cap, IRC §6655 Hamilton Q1–Q4 (`quarterly_schedule_verified`), balanced CPA GL (`journal_balanced`), RFC-6962 `taxprov_merkle_root`** |
| Quarterly Board Pack orchestration & provenance | Static PDF uploads into board portals with zero mathematical link to underlying ledgers | 2–4 days of manual copy-paste into Keynote/PowerPoint; undetectable staleness or edits | **Live 8-engine composition (`all_subengines_verified`), transparent 100-pt rubric (`governance_score_valid`), cited ranked `board_resolutions`, depth-3 RFC-6962 Merkle-of-Merkles + `O(log 8)` proofs (`merkle_chain_verified`), zero-CDN strict-CSP HTML (`strict_csp_html_verified`)** |
| Cross-surface & browser delivery | Separate tax portal + board portal silos | Disconnected `.xlsx` + `.pptx` files | **Single deterministic contract across MCP v4.0 (`60 tools · 39 URIs · 4 prompts`), CLI (`40` tabs), REST (`47` TS EP), Python SDK, `@omni-one/sdk-ts` v4.0.0 (`396` checks), `42` Benchmarks, `4,684+` Property Proofs & 8 Live Zero-CDN Studios (`#board-studio`)** |

---

## Consequences

### Positive
- **Audit-ready ASC 740 tax provision & R&D credit capture at `$0`:** Finance teams close corporate income taxes locally with exact `0c` Schedule M-1 (`$850k -> $840k` taxable / `$785.4k` federal taxable), exact IRC §164 combined enacted rate (`26.135%`), current/deferred provision (`$181,734.00 + $6,533.75 === $188,267.75`), ASC 740-10-50-12 ETR reconciliation (`22.15%`, `-399 bps`), IRC §41 ASC 14%/6% R&D credits (`$37,800.00` + `$500k` QSB payroll-offset cap), IRC §6655 Hamilton quarterly safe-harbor schedules (`$160,000.00` across Q1–Q4), and balanced `7`-line CPA ASC 740 GL entries (`$213,096.00` DR === CR) sealed under a 15-leaf RFC-6962 `taxprov_merkle_root`.
- **Tamper-evident boardroom packets in milliseconds:** The 8-Engine Board Pack orchestrator eliminates multi-day manual deck assembly by composing GAAP 3-Statements, Recurring Revenue Subscriptions, Working-Capital Cash Runway, Cap Table, Debt Covenants, Treasury FDIC Sweep, ASC 606 Rev-Rec, and Multi-Entity ASC 830 Intercompany Consolidation live into a single scored (`63/100` Grade `D` golden demo), cited (`9` ranked resolutions), depth-3 Merkle-of-Merkles-sealed governance packet with `O(log 8)` inclusion proofs and zero-CDN printable HTML.
- **v4.0.0 Platform Milestones:** Reaches **60 MCP tools (`39 URIs · 4 prompts`)**, **`40` CLI tabs**, **`47` TypeScript SDK endpoints (`396` offline checks)**, **`42` deterministic benchmarks**, **`4,684+` algebraic property proofs**, and **8 Live Zero-CDN Browser Studios (`#board-studio`)**.
- **Zero regression on prior contracts:** Both v4.0.0 engines ship strictly as additive pure sidecars ([ADR-0002](./0002-pure-sidecar-contract-stability.md)); `build_daily_close()`, golden Seed-42 KPIs (`GMV $274.00`, `true_profit $169.09`), VCP v1 digests, and the immutable pinned OpenAPI 1.1.0 generated snapshot (`sdks/gen/`) remain bit-for-bit untouched.

### Trade-offs & Mitigations
- **Jurisdictional tax complexity (multi-state apportionment, IRC §174 R&E capitalization, Pillar Two):** Corporate tax law includes state-by-state apportionment factors, federal IRC §174 5-year domestic / 15-year foreign R&E amortization, and international GILTI/BEAT regimes. *Mitigation:* `tax_provision.py` explicitly separates permanent vs. temporary M-1 items (allowing IRC §174 capitalized R&E temporary add-backs and blended state rates to be passed cleanly in `tax_payload`) and emits CPA-reviewable workpaper citations rather than claiming to replace licensed tax return filing software.
- **Live 8-engine orchestration latency vs. single-engine micro-benchmarks:** Running 8 deterministic engines sequentially in a single `board_pack` call naturally takes the sum of their runtimes rather than a single engine's sub-millisecond budget. *Mitigation:* All 8 engines execute purely in-memory in stdlib Python with zero network or LLM calls, keeping full end-to-end 8-engine Board Pack generation + RFC-6962 Merkle-of-Merkles sealing + strict-CSP HTML rendering fast and predictable — tracked continuously in the 42-engine benchmark suite (`benchmarks/bench_suite.py`).
- **Two-level Merkle verification ergonomics (5 native + 3 derived child roots):** Earlier engines (`financial_statements`, `subscription_metrics`, `cash_runway`) predate native per-engine Merkle roots. *Mitigation:* `board_pack.py` canonically derives RFC-6962 SHA-256 roots for those 3 pillars (`derived:rfc6962_canonical_sha256`), consumes the 5 native roots directly (`native:*_merkle_root`), exports every pillar's `leaf_hash` and `O(log 8) = 3`-step `merkle_proof`, and ships a standalone `verify_board_pack_merkle_chain()` verifier mirrored in `@omni-one/sdk-ts` and `#board-studio`.

---

## Verification

| Invariant | Source Location | Enforcing Tests / Checks |
|---|---|---|
| Exact `0c` Schedule M-1 bridge (`m1_bridge_verified`), IRC §164 state deductibility (`26.135%`), ASC 740 current+deferred conservation (`provision_conservation_verified`), ASC 740-10-50-12 ETR bridge (`etr_reconciliation_verified`), IRC §41 ASC 14%/6% & `$500k` QSB payroll cap, exact `0c` IRC §6655 Hamilton quarterly safe harbor (`quarterly_schedule_verified`), balanced CPA ASC 740 GL (`journal_balanced`), and 15-leaf RFC-6962 `taxprov_merkle_root` | `src/omni_one/packs/tax_provision.py`, `sdks/ts/src/index.ts` | `tests/unit/test_tax_provision.py`, `tests/unit/test_property_invariants*.py`, `node sdks/ts/tests/run.mjs` |
| 8-engine live Board Pack orchestration (`all_subengines_verified`), transparent 100-pt governance rubric conservation (`governance_score_valid`), cited ranked `board_resolutions`, depth-3 RFC-6962 Merkle-of-Merkles `O(log 8)` inclusion-proof verification & 1-nibble tamper detection (`merkle_chain_verified`, `board_pack_merkle_root`), and zero-CDN strict-CSP HTML (`strict_csp_html_verified`) | `src/omni_one/packs/board_pack.py`, `sdks/ts/src/index.ts` | `tests/unit/test_board_pack.py`, `tests/unit/test_property_invariants*.py`, `node sdks/ts/tests/run.mjs` |
| `@omni-one/sdk-ts` v4.0.0 parity (`SDK_VERSION === "4.0.0"`, `47` endpoints, 11 new v4.0 interfaces in `index.ts` & `close.ts`, zero runtime deps, `computeTaxProvision()`, `generateBoardPack()`, 429 retry, 400 fail-fast, native TS import, `396` offline checks) | `sdks/ts/package.json`, `sdks/ts/src/index.ts`, `sdks/ts/src/close.ts`, `sdks/ts/tests/run.mjs`, `sdks/ts/README.md` | `node --check sdks/ts/src/index.ts && node --check sdks/ts/src/close.ts`, `make sdk-check`, `pytest tests/unit/test_sdk_contract.py` |
| Generated OpenAPI 1.1.0 snapshot & TS generated client stability (untouched) | `sdks/gen/openapi_snapshot.json`, `sdks/gen/typescript/client_generated.ts` | `node sdks/gen/typescript/tests/contract.mjs`, `python3 sdks/gen/regen.py` |
| Full v4.0.0 8-surface parity (MCP v4.0 `60 tools · 39 URIs · 4 prompts`, CLI `40` tabs, REST `47` TS endpoints, Python SDK, `42` benchmarks, `4,684+` algebraic property proofs, 8 Live Zero-CDN Studios including `#board-studio`) | `src/omni_one/mcp/`, `src/omni_one/cli_commands/`, `src/omni_one/api/routes/`, `src/omni_one/sdk/`, `benchmarks/bench_suite.py`, `web/index.html` | Python MCP/API/CLI/SDK/property suites, `benchmarks/bench_suite.py` |
| ADR-0021 registration & relative Markdown link integrity | `docs/adr/0021-v40-tax-provision-and-board-pack-orchestrator.md`, `docs/adr/README.md` | `python3 scripts/check_docs_links.py` |

```bash
node --check sdks/ts/src/index.ts && node --check sdks/ts/src/close.ts
make sdk-check
python3 scripts/check_docs_links.py
PYTHONPATH=src python3 -m pytest tests/unit/test_sdk_contract.py -v
```
