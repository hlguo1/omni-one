# 05 — MCP AI Copilot Guide (Claude, Cursor & Windsurf)

> **Connect your AI copilot to real, tamper-evident accounting in 10 seconds — with ZERO hallucinated math.**
> Omni-One v2.1 speaks standard **MCP JSON-RPC 2.0 (`2024-11-05`)** over local `stdio` with zero extra pip dependencies and zero cloud telemetry.

![Omni-One MCP Server v2.1 Architecture](../assets/diagrams/03-mcp-architecture.svg)

---

## 10-Second Setup (`omni-one mcp install`)

Preview the exact JSON diff safely first with `--dry-run`, then install for your client:

```bash
# 1. Safe dry-run preview (zero disk writes)
omni-one mcp install --client claude --dry-run

# 2. Install into your AI client (creates automatic timestamped .bak backup first)
omni-one mcp install --client claude        # Claude Desktop
omni-one mcp install --client claude-code   # Claude Code (~/.claude.json or ./.mcp.json with --project)
omni-one mcp install --client cursor        # Cursor (~/.cursor/mcp.json or ./.cursor/mcp.json)
omni-one mcp install --client windsurf      # Windsurf (~/.codeium/windsurf/mcp_config.json)
omni-one mcp install --client print         # Just print the JSON snippet
```

### Exact Config Paths & Safety Guarantees (`src/omni_one/packs/mcp_install.py`)

| Client Flag | Default Global Config Path | Project-Scoped (`--project`) |
|---|---|---|
| `claude` | macOS: `~/Library/Application Support/Claude/claude_desktop_config.json` · Linux: `~/.config/Claude/claude_desktop_config.json` · Windows: `%APPDATA%\Claude\claude_desktop_config.json` | N/A |
| `claude-code` | `~/.claude.json` | `./.mcp.json` |
| `cursor` | `~/.cursor/mcp.json` | `./.cursor/mcp.json` |
| `windsurf` | `~/.codeium/windsurf/mcp_config.json` | `./.windsurf/mcp_config.json` |

**Safety guarantees built into the installer:**
- Uses absolute `sys.executable` (preserving your virtualenv Python path).
- Automatically injects `PYTHONPATH=<repo>/src` when running from a source checkout.
- **Fails closed** on invalid JSON (never overwrites a corrupted config).
- Deep-merges ONLY `mcpServers["omni-one"]`, preserving all your other MCP servers.
- Writes a timestamped `<config>.bak.<UTC>` backup and updates atomically via `atomic_write_json`.
- Clean removal anytime: `omni-one mcp uninstall --client claude`.

---

## The Zero-LLM-Arithmetic Rule

```mermaid
sequenceDiagram
    participant User as "Shop Owner"
    participant LLM as "Claude / Cursor / Windsurf"
    participant MCP as "Omni-One MCP Server (stdio)"
    participant Engine as "Deterministic Python Engine"

    User->>LLM: "How much can I safely spend today, and what stocks out first?"
    LLM->>MCP: "tools/call seller_close + tax_cash_reserve"
    MCP->>Engine: "Execute deterministic close + Safe-to-Spend math"
    Engine-->>MCP: "profit=$169.09, tax=$42.27, restock=$40.00, safe=$86.82 [inventory.csv:2]"
    MCP-->>LLM: "Structured JSON + verbatim [file:line] citations"
    LLM-->>User: "Plain-English summary quoting exact tool numbers only"
```

> **Non-negotiable safety rule:** The AI client **narrates, prioritizes, and explains** — it **never** sums CSV rows, estimates margins, or invents stockout dates in prose. Every dollar, percentage, count, and `[file:line]` citation MUST come verbatim from Omni-One's deterministic tools and resources.

---

## Complete MCP v2.1 Capability Reference

### A. All 24 Deterministic Tools (`tools/list` · `tools/call`)

#### Core Daily Close, Proof & Adoption Tools (11)

| # | Tool Name | What It Computes Deterministically |
|---|---|---|
| 1 | `seller_close` | Full 5-min Daily Close (true profit, SKU P&L, reorder+PO, replies, payout recon, Health Score, VCP proof) |
| 2 | `verify_close` | Cryptographic VCP v1 audit (SHA-256 Merkle roots, `close_digest`, citations, optional `--recompute`) |
| 3 | `prove_claim` | Zero-PII selective-disclosure `O(log N)` Merkle cert for a single `claim_id` (e.g. `kpi:true_profit`) |
| 4 | `tax_cash_reserve` | Safe-to-Spend walk: True Profit − Sales/Income Tax Vault − Urgent Restock + IRS quarterly due date |
| 5 | `simulate_profit` | Counterfactual What-If profit simulator (price elasticity, COGS cut, channel shift, cash knapsack) |
| 6 | `close_history` | Longitudinal hash-chain status, clean-close streak (`$0` risk), margin trend & supplier cost catalog |
| 7 | `checklist_status` | Persistent per-shop Done-List (`open_count`, `done_count`, retired `$` impact, sorted P0 → P2) |
| 8 | `checklist_done` | Mark an action item Done (or re-open) in lock-free `data/checklists/<shop>.json` |
| 9 | `seller_briefing` | Lightweight Seller OS KPIs, stockout risk, at-risk messages & citations |
| 10 | `seller_scenarios` | All 12 practical seller scenario detectors with stable IDs & `[file:line]` evidence |
| 11 | `seller_operations` | Full methodology loop: briefing → ontology twin → Workshop queue → hash-chained governance audit |

#### Domain Close Suite & Pipeline/Vision Tools (13)

| # | Tool Name | Purpose |
|---|---|---|
| 12 | `auto` | Sniff any shop folder and automatically run the matching closes with cited reasons |
| 13 | `pipeline_close` | 4-layer pipeline evidence + cost ledger + verdict bundle (`$0`, mock LLM) |
| 14 | `vision_close` | Receipt/invoice photo → offline Tesseract OCR + COGS numbers + evidence bundle |
| 15 | `micro_close` | Micro-biz daily ritual (e.g. food stand / local shop: buys, win-backs, vendor SMS) |
| 16 | `revops_close` | RevOps pipeline review (health tiers, churn `$`, call sheet) |
| 17 | `ops_close` | Full methodology audit bundle (`foundry -> ontology -> workshop -> AIP -> audit`) |
| 18 | `returns_close` | Refund leaks + restock impact + reply drafts |
| 19 | `cashflow_close` | Payouts in, bills out, cash runway |
| 20 | `reputation_close` | Review reply queue + star-rating repair |
| 21 | `forecast_close` | Stockout dates + statistical safety stock + PO |
| 22 | `rollup_close` | Multi-shop portfolio ranking + cross-shop playbooks |
| 23 | `pipeline_analyze` | Raw 4-layer deterministic-first batch processing with bypass/cost telemetry |
| 24 | `vision_analyze` | Offline local OCR (Tesseract) + chart extraction (OpenCV) on a base64 image |

---

### B. 4 Live Resources + 2 URI Templates (`resources/list` · `resources/read`)

Resources read lock-free atomic JSON snapshots (`data/latest/<shop>/` and `data/checklists/`) so your AI copilot inspects live state without triggering DuckDB locks:

| Kind | URI / Template | Contents Returned |
|---|---|---|
| Static Resource 1 | `omni://shops` | Catalog of all shops with latest snapshot metadata, close digests & history counts |
| Static Resource 2 | `omni://latest/close` | Most recent Daily Close snapshot (JSON) for the default shop |
| Static Resource 3 | `omni://latest/checklist` | Current open/done action checklist and retired dollar impact |
| Static Resource 4 | `omni://glossary` | Canonical KPI formulas, SKU quadrant definitions & VCP protocol contract |
| URI Template 1 | `omni://shop/{shop}/latest` | Lock-free latest Daily Close + VCP receipt for any named shop |
| URI Template 2 | `omni://shop/{shop}/history` | Longitudinal close journal, hash-chain verification & supplier cost catalog for `{shop}` |

---

### C. 4 Grounded Prompts (`prompts/list` · `prompts/get`)

Every prompt embeds the **Zero-LLM-Arithmetic** instruction and binds directly to deterministic Omni-One tools:

| # | Prompt Name | Owner Question It Answers | Tools Orchestrated |
|---|---|---|---|
| 1 | `morning_standup` | *"Give me my 5-minute morning standup: real profit, Safe-to-Spend, and top 3 actions."* | `seller_close`, `tax_cash_reserve`, `checklist_status` |
| 2 | `profit_rescue` | *"Where am I leaking margin and what's the fastest deterministic way to add profit?"* | `seller_close`, `simulate_profit`, `close_history` |
| 3 | `cpa_handoff` | *"Verify today's close cryptographically and prepare a zero-PII proof summary for my CPA/lender."* | `verify_close`, `prove_claim` |
| 4 | `stockout_triage` | *"What stocks out first and how should I allocate my cash budget across suppliers?"* | `seller_close`, `simulate_profit` (`cash_budget_usd`) |

---

## Troubleshooting MCP Connections

| Symptom | Fast Fix |
|---|---|
| **Client says "Server disconnected" on startup** | Run `python3 -m omni_one.mcp_server` in a terminal and paste `{"jsonrpc":"2.0","id":1,"method":"ping"}` + Enter. You should immediately get `{"jsonrpc":"2.0","id":1,"result":{}}`. |
| **`ModuleNotFoundError: omni_one`** | Re-run `omni-one mcp install --client claude` from inside your activated virtualenv so the installer captures the exact `sys.executable` and `PYTHONPATH`. |
| **`Folder not allowed` error when passing `folder`** | Security guard (`resolve_seller_folder`) allows `./data/inbox` and `/tmp` by default. Copy exports there or pass `--allowed-root` / set `ALLOWED_ROOT` in the MCP `env` block. |
| **Existing MCP config has a JSON syntax error** | `mcp_install.py` intentionally fails closed rather than wiping your file. Fix the trailing comma in your client JSON, then re-run `omni-one mcp install --dry-run`. |
| **Want to test legacy line protocol** | Send `{"id":1,"tool":"seller_close","args":{"demo":true}}` on stdin — 100% backward compatible alongside JSON-RPC 2.0. |

---

**Next:** [06 — Systems Architecture, Pure Sidecars & VCP Internals →](./06-architecture-and-sidecars.md)
