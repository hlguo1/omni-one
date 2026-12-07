# Omni-One v2.8 Wiki — Dual-Audience Visual Guide

> **Sellers don't live in dashboards. They close the day.**
> Omni-One v2.8 turns messy exports from 10 sales channels into exact **True Profit**, **Landed-Cost & Customs/Tariff Margin Shields** (Hamilton Largest-Remainder exact-cent apportionment, `ADR-0010`), **Dead-Stock, Carrying-Cost & Cash-Positive Liquidation Markdown Plans**, **IRS Form 1099-K ↔ Schedule C Reconciliation & Quarterly 1040-ES Vouchers** (saving `$24,296.89` vs naive raw 1099-K tax on demo), **Unit-Economics SKU Pricing & Shipping-Amortized 2/3-Pack Bundles**, **Working-Capital Cash Runway & Supplier Terms Plans** (`NET0`/`SPLIT_50_50`/`NET15`/`NET30`), **Privacy-Safe Customer Cohort Retention & RFM/LTV** (`cust_<12-hex>`, zero PII), **8-Channel Fee Schedule Audits & Dispute Tickets**, **Multi-Shop Cross-Border Portfolio Merkle Consolidations** (`ADR-0007`), **Margin Sentinel** longitudinal drift early warnings (`ADR-0006`), **zero-network Slack/Discord/Teams/Email digests**, **12-currency FX Normalization**, your **Safe-to-Spend Tax & Restock Vault**, balanced **Double-Entry General Ledgers** (QuickBooks/Xero/Beancount), cryptographic **Close Diffs**, urgent reorders, copy-paste customer replies, and a **13-file Self-Verifying Audit Packet** (verifiable via standalone `verify.py` or 100% offline in the Accountant Verifier PWA) — in under 5 minutes, **$0 default**, **100% offline**, and **zero LLM arithmetic**.

![Omni-One 5-Minute Morning Close Flow](../assets/diagrams/01-morning-close-flow.svg)

---

## Choose Your Track

Pick the track that fits what you need right now. Every page is short, visual, and copy-paste ready.

### Track A — Shop Owner (No Code · 5-Min Morning Ritual)

> *Best for 1–5 person Shopify, Etsy, Amazon, TikTok, Square, or cross-border multi-brand shops.*

- **Goal:** Know your real profit (in any of 12 global currencies), uncover true landed unit costs after freight/insurance/brokerage/HTS tariffs and stress-test `+10%/+25%/+50%` tariff shocks (`omni-one landed-cost --demo`, `$1,375.00` factory → `$2,344.25` landed, `1,413 bps` margin illusion, `0c` drift), free trapped cash from slow and dead stock via cash-positive liquidation markdown ladders (`omni-one dead-stock --demo`, `$7,204.00` trapped · `$144.08/mo` bleed → `$9,725.97` cash freed + `$699.60` carrying avoided), reconcile your **IRS Form 1099-K Box 1a → Schedule C** with exact 4-quarter Form 1040-ES vouchers (`omni-one tax-season --demo`), optimize SKU charm prices & shipping-amortized 2/3-pack bundles (`omni-one pricing --demo`, `+$21.30/30d` & `+$259.15/yr` on golden demo), simulate your 30/60/90-day working-capital cash runway & negotiate supplier terms (`omni-one runway --demo`, turning a `-$173.40` `NET0` squeeze into `+$761.00` `COMFORTABLE` under `NET15`), retain top buyers and win back at-risk whales with zero PII exposure (`omni-one cohorts --demo`, `4.48x` LTV:CAC & `$787.00` win-back queue), catch hidden marketplace & payment fee overcharges via `omni-one fee-audit` (with copy-paste Platform Fee Dispute Tickets citing `[file:line]`), roll up multi-shop cross-border brands via `omni-one portfolio`, catch silent margin erosion via **Margin Sentinel**, pipe daily digests cleanly into **Slack, Discord, Microsoft Teams, or Email**, see how much cash is safe to draw today, reply to angry buyers in 2 hours, and reorder before stockout — with 1-click QuickBooks/Xero/Beancount and Audit Packet `.zip` downloads in `web/close/`.
- **Start here:**
  1. [01 — Shop Owner 60-Second Start](./01-owner-60-second-start.md) (`omni-one onboard`, drag-and-drop PWA, 2-click export cheat-sheet)
  2. [02 — Your Money, True Profit & Safe-to-Spend Tax Vault](./02-money-and-tax-vault.md) (waterfall walk, SKU quadrants, What-If simulator, Landed-Cost Tariff Shield via `omni-one landed-cost`, Dead-Stock Liquidation via `omni-one dead-stock`, 1099-K Tax Season via `omni-one tax-season`, SKU Pricing & Bundles via `omni-one pricing`, Working-Capital Runway via `omni-one runway`, Multi-Currency FX via `omni-one fx`, Fee Schedule Audits via `omni-one fee-audit`)
  3. [04 — Daily Habits: Auto-Watch, Done-List & 30-Day Streaks](./04-daily-habits-watch-and-done.md) (`watch`, `done`, `omni-one cohorts`, `omni-one sentinel`, `omni-one notify`, `omni-one diff`, supplier cost-drift alerts, 3 real routines)

### Track B — Accountant, Lender & Auditor (60-Sec Offline Audit)

> *Best for CPAs, bookkeepers, commercial landlords, SBA/working-capital lenders, and multi-entity holding companies.*

- **Goal:** Independently verify a shop's profit, exact Hamilton Largest-Remainder landed-cost COGS schedules (`omni-one landed-cost --demo`, `apportionment_verified: True`, `apportionment_residual_cents == 0`, [ADR-0010](../adr/0010-exact-apportionment-and-zero-penny-drift.md)), exact integer-cent inventory capital conservation (`omni-one dead-stock --demo`, `capital_conservation_verified: True`), **IRS Form 1099-K Box 1a → Schedule C Line 1–31** bridge (`omni-one tax-season --demo`, `reconciliation_verified: True`, `residual_cents == 0`, CP2000 audit & CPA-ready `schedule_c_to_csv()`), balanced double-entry journal (`qbo`/`xero`/`beancount`), day-over-day Profit Variance Bridge (`omni-one diff`), day-by-day integer-cent working-capital cash conservation (`omni-one runway`), zero-PII pseudonymized customer retention cohorts (`omni-one cohorts`, `pii_redacted: True`), multi-shop cross-border **Hierarchical RFC-6962 Portfolio Merkle Root** (`omni-one portfolio --verify` with `O(log K)` per-shop proofs & profit-neutral symmetric intercompany eliminations), and `[file:line]` citations **100% offline** — either by running `python3 verify.py` inside a 13-file Self-Verifying Audit Packet `.zip` with ZERO Omni-One installation, or by dropping the unzipped Audit Packet folder straight into the **Accountant Verifier PWA** (`web/accountant/`) on `file://` with WiFi switched off.
- **Start here:**
  1. [03 — Proof Certificates, Selective Disclosure & CPA Verification](./03-proof-certificates-and-cpa.md) (VCP v1 Merkle proofs, `$1 Tamper Test`, 60-second offline browser audit)
  2. [ADR-0010 — Exact Integer-Minor-Unit Arithmetic & Hamilton Largest-Remainder Apportionment](../adr/0010-exact-apportionment-and-zero-penny-drift.md) (zero penny drift across landed costs, inventory capital, 1040-ES vouchers, FX & 1,560+ algebraic property proofs)
  3. [ADR-0007 — Hierarchical RFC-6962 Portfolio Merkle Consolidation](../adr/0007-portfolio-merkle-consolidation.md) (`portfolio_merkle_root`, `O(log K)` subsidiary proofs, exact minor-unit FX aggregation & symmetric intercompany eliminations)
  4. [ADR-0005 — Self-Verifying Audit Packets & Zero-Dependency `verify.py`](../adr/0005-self-verifying-audit-packets.md) (13-file packet, reproducible `.zip`, 5-layer tamper verification, ZIP-slip hardening)
  5. [ADR-0006 — Robust MAD / IQR / OLS Margin Sentinel Over VCP Hash-Chained Closes](../adr/0006-robust-mad-iqr-margin-sentinel.md) (50%-breakdown drift detection, 6 dollar-quantified detectors, VCP chain audit)
  6. [02 — Your Money, True Profit & Safe-to-Spend Tax Vault](./02-money-and-tax-vault.md) (reconciled P&L identity, 1099-K Schedule C CSV `omni-one tax-season`, Double-Entry GL `omni-one ledger`, 8-channel fee benchmarks)

### Track C — Developer & AI Agent Builder (CLI / MCP v2.8 / API / SDKs / Sidecars)

> *Best for engineers, indie hackers, and Claude / Cursor / Windsurf users connecting AI copilots to deterministic accounting.*

- **Goal:** Wire Claude/Cursor/Windsurf in 10 seconds with zero-hallucination math (`src/omni_one/mcp/`: **38 tools, 15 concrete resources + 2 templates = 17 URIs, 4 grounded prompts**), build cleanly on Omni-One's **Triple-Facade Modular Architecture** ([ADR-0008](../adr/0008-modular-cli-and-mcp-facades.md), [ADR-0009](../adr/0009-triple-facade-api-modularization.md) & [ADR-0010](../adr/0010-exact-apportionment-and-zero-penny-drift.md) — `mcp_server.py` → `mcp/`, `cli.py` → `cli_commands/` at `6.6 ms` cold import, and `api/ops.py` 65-LOC facade → `api/routes/{meta,seller_sidecars,domain_closes}.py` with bit-for-bit OpenAPI/metrics parity), install dynamic shell completions (`omni-one completion bash|zsh|fish`) + machine-readable JSON diagnostics (`version --json`, `doctor --json`), extend 21 pure sidecars (`landed_cost.py`, `dead_stock.py`, `tax_season.py`, `pricing_optimizer.py`, `cash_runway.py`, `cohort_ltv.py`, `fee_auditor.py`, `portfolio_consolidator.py`, `shell_completion.py`, `margin_sentinel.py`, `notify_formats.py`, `audit_packet.py`, `fx_normalize.py`, `accounting_ledger.py`, `close_diff.py`) backed by **1,560+ algebraic property proofs** without breaking VCP digests, or call the typed Python SDK (`py.typed`) and [`@omni-one/sdk-ts` v2.8](../../sdks/ts/README.md) (**143/143 offline checks** across **25 typed endpoints**).
- **Start here:**
  1. [05 — MCP AI Copilot Guide (Claude, Cursor & Windsurf)](./05-mcp-ai-copilot-guide.md) (`omni-one mcp install`, 38 tools, 15 concrete resources incl. `omni://shop/landed-cost`, `omni://shop/dead-stock`, `omni://shop/tax-season`, `omni://shop/pricing`, `omni://shop/runway`, `omni://shop/cohorts`, `omni://shop/fee-audit`, `omni://portfolio/consolidated` & `omni://shop/sentinel` + 2 templates, 4 grounded prompts)
  2. [06 — Systems Architecture, Pure Sidecars & VCP Internals](./06-architecture-and-sidecars.md) (4-layer pipeline, sidecar isolation invariant, Triple-Facade `src/omni_one/mcp/`, `src/omni_one/cli_commands/` & `src/omni_one/api/routes/`, DuckDB + atomic JSON)
  3. [ADR-0010 — Exact Integer-Minor-Unit Arithmetic & Hamilton Largest-Remainder Apportionment](../adr/0010-exact-apportionment-and-zero-penny-drift.md) (exact integer cents/yen, Hamilton apportionment, directional `ROUND_CEILING` solvency floors & 1,560+ algebraic property proofs)
  4. [ADR-0009 — Triple-Facade Modular Architecture — REST API Route Decomposition](../adr/0009-triple-facade-api-modularization.md) (65-LOC `api/ops.py` facade over `api/routes/{meta,seller_sidecars,domain_closes}.py`, 96.1% reduction, bit-for-bit OpenAPI & singleton `COUNTERS` parity)
  5. [ADR-0008 — Modular Facade + Domain-Package Pattern for CLI & MCP Entrypoints](../adr/0008-modular-cli-and-mcp-facades.md) (149-LOC `cli.py` facade, 5 domain modules, `6.6 ms` cold import, lossless Typer completion introspection)
  6. [07 — Complete CLI, HTTP API & Python SDK Reference](./07-cli-api-sdk-reference.md) + [CLI Reference](../CLI.md) + [HTTP API Reference](../API.md)
  7. [Verified 20-Engine Benchmarks](../BENCHMARKS.md) & [Architecture Decision Records (`ADR-0001`..`ADR-0010`)](../adr/README.md)

---

## Complete Wiki Map

| # | Page | Primary Audience | Visual Diagrams Included | Reading Time |
|---|---|---|---|---|
| **01** | [Shop Owner 60-Second Start](./01-owner-60-second-start.md) | Shop Owners | Morning Close Flow SVG + 5-Min Timeline Mermaid | 3 min |
| **02** | [Money, True Profit & Tax Vault](./02-money-and-tax-vault.md) | Shop Owners & CPAs | Safe-to-Spend Waterfall SVG + SKU 2×2 Matrix | 4 min |
| **03** | [Proof Certificates & CPA Audit](./03-proof-certificates-and-cpa.md) | CPAs, Lenders & Owners | VCP Merkle Selective Disclosure SVG + Verification Sequence | 4 min |
| **04** | [Daily Habits: Watch, Done & Streaks](./04-daily-habits-watch-and-done.md) | Shop Owners & Ops | Day 1 → Day 30 Loop Mermaid + 3 Persona Routines | 4 min |
| **05** | [MCP AI Copilot Guide](./05-mcp-ai-copilot-guide.md) | Developers & AI Users | MCP Architecture SVG + Tool Call Sequence (v2.8: 38 tools · 17 URIs · 4 prompts) | 5 min |
| **06** | [Architecture & Pure Sidecars](./06-architecture-and-sidecars.md) | Developers & Contributors | 4-Layer Pipeline Flowchart + LocalStore ER Diagram | 6 min |
| **07** | [CLI, HTTP API & SDK Reference](./07-cli-api-sdk-reference.md) | Everyone (Cheat Sheet) | Command Matrix + 30-Second Quick Fixes | 3 min |

---

## Zero-CDN Interactive Apps (Included in This Repo)

Every web app works **without external CDNs, Google Fonts, or cloud logins** — open locally via `omni-one serve` or straight from disk:

| App | File Path | What It Does |
|---|---|---|
| **Flagship Showcase & 16-Chapter Docs** | [`web/index.html`](../../web/index.html) | Live Close Workbench, FIPS 180-4 Merkle tamper lab, Safe-to-Spend studio, **Interactive 30-Day Working-Capital Runway Simulator** (`NET0`/`SPLIT_50_50`/`NET15`/`NET30`), **18 CLI Workbench tabs** (`landed-cost`, `dead-stock`, `tax-season`, `pricing`, `runway`, `cohorts`, `fee-audit`, `portfolio`, `sentinel`, `notify`, `audit-packet`, `fx`, `ledger`, `diff`) & **16-chapter living docs** |
| **Visual 3-Min Guide** | [`web/guide/index.html`](../../web/guide/index.html) | Offline (`file://`) interactive guide + Safe-to-Spend calculator |
| **Daily Close PWA** | [`web/close/index.html`](../../web/close/index.html) | Zero-retention drag-and-drop close, Simple/CFO toggle, Tax Vault, What-If, Selective Disclosure & 1-click QuickBooks/Xero/Beancount/Audit Packet `.zip` downloads |
| **Accountant Verifier PWA** | [`web/accountant/index.html`](../../web/accountant/index.html) | 100% offline SHA-256 verifier (Web Crypto + Pure-JS FIPS 180-4 fallback) for `proof.json`, `disclosure_proof.json` & **13-file Audit Packet folders** (RFC-6962 `packet_merkle_root`, per-file SHA-256 & double-entry balance — works on `file://` with WiFi off!) |

---

## Core Design Principles

1. **$0 Default, Offline-First:** Runs locally on a laptop with WiFi turned off — no SaaS seat fee, no required LLM API key, and zero outbound network calls (even Hamilton landed-cost apportionment, dead-stock liquidation ladders, 1099-K tax reconciliation, Lerner pricing/bundle optimization, Slack/Discord/Teams/Email payload builders, cash runway planners, cohort retention engines, and shell completion generators are pure deterministic stdlib modules).
2. **Zero LLM Arithmetic & Privacy-by-Design:** LLMs never add dollars, apportion shared freight or tariffs, compute liquidation clearance floors, reconcile IRS Schedule C lines, compute Lerner pricing optima, project working-capital troughs, hash customer cohorts, audit marketplace fee schedules, consolidate cross-border shops, detect statistical drift, convert currencies, or invent counts. Every number comes from deterministic Python `Decimal` / `Fraction` / MAD / IQR / OLS math ([ADR-0010](../adr/0010-exact-apportionment-and-zero-penny-drift.md)) with `[file:line]`, `[landed:...]`, `[inventory.csv:line]`, `[tax:...]`, `[vcp:close:...]`, `[runway:day_N]`, `[sentinel:close_N]`, or `[fx:FROM->TO@RATE]` citations — and customer cohort analytics pseudonymize every buyer to `cust_<12-hex>` (`pii_redacted: True`).
3. **Verifiable by Math, Not Trust:** Every close emits an RFC-6962 SHA-256 Merkle receipt (`proof.json`), supports privacy-preserving selective disclosure (`disclosure_proof.json`), rolls up into a hierarchical `portfolio_merkle_root` (`ADR-0007`), anchors annual 1099-K reconciliations to VCP close digests, verifies 1,560+ randomized algebraic invariants across every financial sidecar, and packages into a reproducible 13-file Audit Packet `.zip` verifiable via standalone `verify.py` or offline in the Accountant Verifier PWA.
4. **Pure-Sidecar Isolation & Triple-Facade Architecture:** All 21 adoption sidecars (Landed-Cost & Customs/Tariff Margin Shield, Dead-Stock & Liquidation Markdown Planner, IRS 1099-K Tax Season Engine, Unit-Economics Pricing & Bundle Optimizer, Working-Capital Cash Runway Planner, Privacy-Safe Customer Cohorts & RFM/LTV, 8-Channel Fee Schedule Auditor, Multi-Shop Portfolio Consolidator, Dynamic Shell Completions, Margin Sentinel, Zero-Network Slack/Discord/Teams/Email Digests, Self-Verifying Audit Packets, 12-Currency FX Normalization, Double-Entry Ledger, Close Diff, Safe-to-Spend Tax Vault, Morning Brief HTML, Done-List, Watch Mode, Proof Cards) read close outputs without mutating golden KPIs or `close_accounting_payload`, behind thin modular MCP, CLI, and REST API facades (`ADR-0008`, `ADR-0009` & `ADR-0010`).
