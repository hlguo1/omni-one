# Omni-One v2.4 Wiki — Dual-Audience Visual Guide

> **Sellers don't live in dashboards. They close the day.**
> Omni-One v2.4 turns messy exports from 10 sales channels into exact **True Profit**, **Margin Sentinel** longitudinal drift early warnings (`ADR-0006`), **zero-network Slack/Discord/Teams/Email digests**, **12-currency FX Normalization**, your **Safe-to-Spend Tax & Restock Vault**, balanced **Double-Entry General Ledgers** (QuickBooks/Xero/Beancount), cryptographic **Close Diffs**, urgent reorders, copy-paste customer replies, and a **13-file Self-Verifying Audit Packet** (verifiable via standalone `verify.py` or 100% offline in the Accountant Verifier PWA) — in under 5 minutes, **$0 default**, **100% offline**, and **zero LLM arithmetic**.

![Omni-One 5-Minute Morning Close Flow](../assets/diagrams/01-morning-close-flow.svg)

---

## Choose Your Track

Pick the track that fits what you need right now. Every page is short, visual, and copy-paste ready.

### Track A — Shop Owner (No Code · 5-Min Morning Ritual)

> *Best for 1–5 person Shopify, Etsy, Amazon, TikTok, Square, or cross-border shops.*

- **Goal:** Know your real profit (in any of 12 global currencies), catch silent margin erosion or fee/COGS creep early via **Margin Sentinel**, pipe daily digests cleanly into **Slack, Discord, Microsoft Teams, or Email**, see how much cash is safe to draw today, reply to angry buyers in 2 hours, and reorder before stockout — with 1-click QuickBooks/Xero/Beancount and Audit Packet `.zip` downloads in `web/close/`.
- **Start here:**
  1. [01 — Shop Owner 60-Second Start](./01-owner-60-second-start.md) (`omni-one onboard`, drag-and-drop PWA, 2-click export cheat-sheet)
  2. [02 — Your Money, True Profit & Safe-to-Spend Tax Vault](./02-money-and-tax-vault.md) (waterfall walk, SKU quadrants, What-If simulator, Multi-Currency FX via `omni-one fx`)
  3. [04 — Daily Habits: Auto-Watch, Done-List & 30-Day Streaks](./04-daily-habits-watch-and-done.md) (`watch`, `done`, `omni-one sentinel`, `omni-one notify`, `omni-one diff`, supplier cost-drift alerts, 3 real routines)

### Track B — Accountant, Lender & Auditor (60-Sec Offline Audit)

> *Best for CPAs, bookkeepers, commercial landlords, SBA/working-capital lenders, and wholesale suppliers.*

- **Goal:** Independently verify a shop's profit, balanced double-entry journal (`qbo`/`xero`/`beancount`), day-over-day Profit Variance Bridge (`omni-one diff`), and `[file:line]` citations **100% offline** — either by running `python3 verify.py` inside a 13-file Self-Verifying Audit Packet `.zip` with ZERO Omni-One installation, or by dropping the unzipped Audit Packet folder straight into the **Accountant Verifier PWA** (`web/accountant/`) on `file://` with WiFi switched off (verifies RFC-6962 `packet_merkle_root`, per-file SHA-256 digests, VCP `close_digest`, and double-entry balance with zero cloud accounts and zero exposure of customer PII).
- **Start here:**
  1. [03 — Proof Certificates, Selective Disclosure & CPA Verification](./03-proof-certificates-and-cpa.md) (VCP v1 Merkle proofs, `$1 Tamper Test`, 60-second offline browser audit)
  2. [ADR-0005 — Self-Verifying Audit Packets & Zero-Dependency `verify.py`](../adr/0005-self-verifying-audit-packets.md) (13-file packet, reproducible `.zip`, 5-layer tamper verification, ZIP-slip hardening)
  3. [ADR-0006 — Robust MAD / IQR / OLS Margin Sentinel Over VCP Hash-Chained Closes](../adr/0006-robust-mad-iqr-margin-sentinel.md) (50%-breakdown drift detection, 6 dollar-quantified detectors, VCP chain audit)
  4. [02 — Your Money, True Profit & Safe-to-Spend Tax Vault](./02-money-and-tax-vault.md) (reconciled P&L identity, Double-Entry GL `omni-one ledger`, fee benchmarks)

### Track C — Developer & AI Agent Builder (CLI / MCP v2.4 / API / SDKs / Sidecars)

> *Best for engineers, indie hackers, and Claude / Cursor / Windsurf users connecting AI copilots to deterministic accounting.*

- **Goal:** Wire Claude/Cursor/Windsurf in 10 seconds with zero-hallucination math (`src/omni_one/mcp/`: **30 tools, 7 concrete resources + 2 templates, 4 grounded prompts**), extend pure sidecars (`margin_sentinel.py`, `notify_formats.py`, `audit_packet.py`, `fx_normalize.py`, `accounting_ledger.py`, `close_diff.py`) without breaking VCP digests, or call the typed Python SDK (`py.typed`) and [`@omni-one/sdk-ts` v2.4](../../sdks/ts/README.md) (95 offline checks across all v2.0–v2.4 sidecars).
- **Start here:**
  1. [05 — MCP AI Copilot Guide (Claude, Cursor & Windsurf)](./05-mcp-ai-copilot-guide.md) (`omni-one mcp install`, 30 tools, 7 concrete resources incl. `omni://shop/sentinel` + 2 templates, 4 grounded prompts)
  2. [06 — Systems Architecture, Pure Sidecars & VCP Internals](./06-architecture-and-sidecars.md) (4-layer pipeline, sidecar isolation invariant, modular `src/omni_one/mcp/`, DuckDB + atomic JSON)
  3. [07 — Complete CLI, HTTP API & Python SDK Reference](./07-cli-api-sdk-reference.md) + [CLI Reference](../CLI.md) + [HTTP API Reference](../API.md)
  4. [Verified Benchmarks](../BENCHMARKS.md) & [Architecture Decision Records (`ADR-0001`..`ADR-0006`)](../adr/README.md)

---

## Complete Wiki Map

| # | Page | Primary Audience | Visual Diagrams Included | Reading Time |
|---|---|---|---|---|
| **01** | [Shop Owner 60-Second Start](./01-owner-60-second-start.md) | Shop Owners | Morning Close Flow SVG + 5-Min Timeline Mermaid | 3 min |
| **02** | [Money, True Profit & Tax Vault](./02-money-and-tax-vault.md) | Shop Owners & CPAs | Safe-to-Spend Waterfall SVG + SKU 2×2 Matrix | 4 min |
| **03** | [Proof Certificates & CPA Audit](./03-proof-certificates-and-cpa.md) | CPAs, Lenders & Owners | VCP Merkle Selective Disclosure SVG + Verification Sequence | 4 min |
| **04** | [Daily Habits: Watch, Done & Streaks](./04-daily-habits-watch-and-done.md) | Shop Owners & Ops | Day 1 → Day 30 Loop Mermaid + 3 Persona Routines | 4 min |
| **05** | [MCP AI Copilot Guide](./05-mcp-ai-copilot-guide.md) | Developers & AI Users | MCP Architecture SVG + Tool Call Sequence (v2.4: 30 tools · 9 URIs · 4 prompts) | 5 min |
| **06** | [Architecture & Pure Sidecars](./06-architecture-and-sidecars.md) | Developers & Contributors | 4-Layer Pipeline Flowchart + LocalStore ER Diagram | 6 min |
| **07** | [CLI, HTTP API & SDK Reference](./07-cli-api-sdk-reference.md) | Everyone (Cheat Sheet) | Command Matrix + 30-Second Quick Fixes | 3 min |

---

## Zero-CDN Interactive Apps (Included in This Repo)

Every web app works **without external CDNs, Google Fonts, or cloud logins** — open locally via `omni-one serve` or straight from disk:

| App | File Path | What It Does |
|---|---|---|
| **Flagship Showcase & 12-Chapter Docs** | [`web/index.html`](../../web/index.html) | Live Close Workbench, FIPS 180-4 Merkle tamper lab, Safe-to-Spend studio, 10 CLI Workbench tabs (`sentinel`, `notify`, `audit-packet`, `fx`, `ledger`, `diff`) & 12-chapter living docs |
| **Visual 3-Min Guide** | [`web/guide/index.html`](../../web/guide/index.html) | Offline (`file://`) interactive guide + Safe-to-Spend calculator |
| **Daily Close PWA** | [`web/close/index.html`](../../web/close/index.html) | Zero-retention drag-and-drop close, Simple/CFO toggle, Tax Vault, What-If, Selective Disclosure & 1-click QuickBooks/Xero/Beancount/Audit Packet `.zip` downloads |
| **Accountant Verifier PWA** | [`web/accountant/index.html`](../../web/accountant/index.html) | 100% offline SHA-256 verifier (Web Crypto + Pure-JS FIPS 180-4 fallback) for `proof.json`, `disclosure_proof.json` & **13-file Audit Packet folders** (RFC-6962 `packet_merkle_root`, per-file SHA-256 & double-entry balance — works on `file://` with WiFi off!) |

---

## Core Design Principles

1. **$0 Default, Offline-First:** Runs locally on a laptop with WiFi turned off — no SaaS seat fee, no required LLM API key, and zero outbound network calls (even Slack/Discord/Teams/Email payload builders are pure deterministic formatters).
2. **Zero LLM Arithmetic:** LLMs never add dollars, compute margins, detect statistical drift, convert currencies, or invent counts. Every number comes from deterministic Python `Decimal` / MAD / IQR / OLS math and carries a `[file:line]`, `[sentinel:close_N]`, or `[fx:FROM->TO@RATE]` citation.
3. **Verifiable by Math, Not Trust:** Every close emits an RFC-6962 SHA-256 Merkle receipt (`proof.json`), supports privacy-preserving selective disclosure (`disclosure_proof.json`), and packages into a reproducible 13-file Audit Packet `.zip` verifiable via standalone `verify.py` or offline in the Accountant Verifier PWA.
4. **Pure-Sidecar Isolation:** Adoption features (Margin Sentinel, Zero-Network Slack/Discord/Teams/Email Digests, Self-Verifying Audit Packets, 12-Currency FX Normalization, Double-Entry Ledger, Close Diff, Safe-to-Spend Tax Vault, Morning Brief HTML, Done-List, Watch Mode, Proof Cards) read close outputs without mutating golden KPIs or `close_accounting_payload`.
