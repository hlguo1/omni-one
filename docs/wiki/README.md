# Omni-One v2.1 Wiki — Dual-Audience Visual Guide

> **Sellers don't live in dashboards. They close the day.**
> Omni-One turns messy exports from 10 sales channels into exact **True Profit**, your **Safe-to-Spend Tax & Restock Vault**, urgent reorders, copy-paste customer replies, and a **cryptographic SHA-256 proof receipt** — in under 5 minutes, **$0 default**, **100% offline**, and **zero LLM arithmetic**.

![Omni-One 5-Minute Morning Close Flow](../assets/diagrams/01-morning-close-flow.svg)

---

## Choose Your Track

Pick the track that fits what you need right now. Every page is short, visual, and copy-paste ready.

### Track A — Shop Owner (No Code · 5-Min Morning Ritual)

> *Best for 1–5 person Shopify, Etsy, Amazon, TikTok, Square, or Instagram shops.*

- **Goal:** Know your real profit, how much cash is safe to draw today, who to reply to in the next 2 hours, and what to reorder before stockout.
- **Start here:**
  1. [01 — Shop Owner 60-Second Start](./01-owner-60-second-start.md) (`omni-one onboard`, drag-and-drop PWA, 2-click export cheat-sheet)
  2. [02 — Your Money, True Profit & Safe-to-Spend Tax Vault](./02-money-and-tax-vault.md) (waterfall walk, SKU quadrants, What-If simulator)
  3. [04 — Daily Habits: Auto-Watch, Done-List & 30-Day Streaks](./04-daily-habits-watch-and-done.md) (`watch`, `done`, supplier cost-drift alerts, 3 real routines)

### Track B — Accountant, Lender & Auditor (60-Sec Offline Audit)

> *Best for CPAs, bookkeepers, commercial landlords, SBA/working-capital lenders, and wholesale suppliers.*

- **Goal:** Independently verify a shop's profit and `[file:line]` citations **100% offline** in a browser — with zero cloud accounts and zero exposure of customer PII or factory costs.
- **Start here:**
  1. [03 — Proof Certificates, Selective Disclosure & CPA Verification](./03-proof-certificates-and-cpa.md) (VCP v1 Merkle proofs, `$1 Tamper Test`, 60-second offline browser audit)
  2. [02 — Your Money, True Profit & Safe-to-Spend Tax Vault](./02-money-and-tax-vault.md) (reconciled P&L identity & fee benchmarks)

### Track C — Developer & AI Agent Builder (CLI / MCP / API / Sidecars)

> *Best for engineers, indie hackers, and Claude / Cursor / Windsurf users connecting AI copilots to deterministic accounting.*

- **Goal:** Wire Claude/Cursor/Windsurf in 10 seconds with zero-hallucination math, extend pure sidecars without breaking VCP digests, or call the Python SDK / FastAPI routes.
- **Start here:**
  1. [05 — MCP AI Copilot Guide (Claude, Cursor & Windsurf)](./05-mcp-ai-copilot-guide.md) (`omni-one mcp install`, 24 tools, 4 resources + 2 templates, 4 grounded prompts)
  2. [06 — Systems Architecture, Pure Sidecars & VCP Internals](./06-architecture-and-sidecars.md) (4-layer pipeline, sidecar isolation invariant, DuckDB + atomic JSON, extension recipes)
  3. [07 — Complete CLI, HTTP API & Python SDK Reference](./07-cli-api-sdk-reference.md) (copy-paste v2.1 command & route cheat-sheet + 30-second quick fixes)

---

## Complete Wiki Map

| # | Page | Primary Audience | Visual Diagrams Included | Reading Time |
|---|---|---|---|---|
| **01** | [Shop Owner 60-Second Start](./01-owner-60-second-start.md) | Shop Owners | Morning Close Flow SVG + 5-Min Timeline Mermaid | 3 min |
| **02** | [Money, True Profit & Tax Vault](./02-money-and-tax-vault.md) | Shop Owners & CPAs | Safe-to-Spend Waterfall SVG + SKU 2×2 Matrix | 4 min |
| **03** | [Proof Certificates & CPA Audit](./03-proof-certificates-and-cpa.md) | CPAs, Lenders & Owners | VCP Merkle Selective Disclosure SVG + Verification Sequence | 4 min |
| **04** | [Daily Habits: Watch, Done & Streaks](./04-daily-habits-watch-and-done.md) | Shop Owners & Ops | Day 1 → Day 30 Loop Mermaid + 3 Persona Routines | 4 min |
| **05** | [MCP AI Copilot Guide](./05-mcp-ai-copilot-guide.md) | Developers & AI Users | MCP v2.1 Architecture SVG + Tool Call Sequence | 5 min |
| **06** | [Architecture & Pure Sidecars](./06-architecture-and-sidecars.md) | Developers & Contributors | 4-Layer Pipeline Flowchart + LocalStore ER Diagram | 6 min |
| **07** | [CLI, HTTP API & SDK Reference](./07-cli-api-sdk-reference.md) | Everyone (Cheat Sheet) | Command Matrix + 30-Second Quick Fixes | 3 min |

---

## Zero-CDN Interactive Apps (Included in This Repo)

Every web app works **without external CDNs, Google Fonts, or cloud logins** — open locally via `omni-one serve` or straight from disk:

| App | File Path | What It Does |
|---|---|---|
| **Start Portal** | [`web/index.html`](../../web/index.html) | 3-door launcher + Golden Demo walk + copy-paste CLI 1-liners |
| **Visual 3-Min Guide** | [`web/guide/index.html`](../../web/guide/index.html) | Offline (`file://`) interactive guide + Safe-to-Spend calculator |
| **Daily Close PWA** | [`web/close/index.html`](../../web/close/index.html) | Zero-retention drag-and-drop close, Simple/CFO view toggle, Tax Vault, What-If & Selective Disclosure |
| **Accountant Verifier PWA** | [`web/accountant/index.html`](../../web/accountant/index.html) | 100% offline SHA-256 verifier (Web Crypto + Pure-JS FIPS 180-4 fallback) for `proof.json` & `disclosure_proof.json` |

---

## Core Design Principles

1. **$0 Default, Offline-First:** Runs locally on a laptop with WiFi turned off — no SaaS seat fee, no required LLM API key.
2. **Zero LLM Arithmetic:** LLMs never add dollars, compute margins, or invent counts. Every number comes from deterministic Python math and carries a `[file:line]` citation.
3. **Verifiable by Math, Not Trust:** Every close emits an RFC-6962 SHA-256 Merkle receipt (`proof.json`) and supports privacy-preserving selective disclosure (`disclosure_proof.json`).
4. **Pure-Sidecar Isolation:** Adoption features (Safe-to-Spend Tax Vault, Morning Brief HTML, Done-List, Watch Mode, Proof Cards) read close outputs without mutating golden KPIs or `close_accounting_payload`.
