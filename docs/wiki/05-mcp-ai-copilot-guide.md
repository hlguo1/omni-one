# 05 — MCP v3.1 AI Copilot Guide (Claude, Cursor, Windsurf & VS Code)

> **Connect your AI copilot to tamper-evident, exact-`Decimal` accounting in 10 seconds — with ZERO hallucinated math.**
> Omni-One v3.1 speaks standard **MCP JSON-RPC 2.0 (`2024-11-05` + `2025-03-26`)** over local `stdio` via its modular `src/omni_one/mcp/` package (**42 tools · 21 URIs · 4 grounded prompts**) with zero extra pip dependencies and zero cloud telemetry.

![Omni-One MCP Server Architecture](../assets/diagrams/03-mcp-architecture.svg)

---

## 1. Modular MCP v3.1 Architecture (`src/omni_one/mcp/`)

Omni-One v3.1 decomposes its MCP server behind a thin, backward-compatible facade (`src/omni_one/mcp_server.py`, 200 LOC) delegating cleanly to five cohesive modules ([ADR-0008](../adr/0008-modular-cli-and-mcp-facades.md), [ADR-0011](../adr/0011-quad-facade-sdk-and-cfo-orchestration.md), plus self-verifying CPA packets in [ADR-0005](../adr/0005-self-verifying-audit-packets.md)):

| Module | Responsibility |
|---|---|
| `src/omni_one/mcp/common.py` | `SERVER_INFO` (`omni-one` v3.1), `SUPPORTED_PROTOCOL_VERSIONS`, `ZERO_LLM_ARITHMETIC_RULE`, safe output path guards & payload trimming |
| `src/omni_one/mcp/tools.py` | All **42 deterministic tools** + strict JSON Schemas (`tools/list`, `tools/call`) |
| `src/omni_one/mcp/resources.py` | All **21 URIs** (**19 concrete `omni://` resources** + **2 URI templates**) reading lock-free atomic snapshots (`resources/list`, `resources/read`) |
| `src/omni_one/mcp/prompts.py` | All **4 grounded prompts** embedding the Zero-LLM-Arithmetic guardrail (`prompts/list`, `prompts/get`) |
| `src/omni_one/mcp/protocol.py` | JSON-RPC 2.0 + backward-compatible legacy line-protocol stdio dispatcher (`handle_message`, `serve_stdio`) |

---

## 2. 10-Second Setup (`omni-one mcp install`) & Copy-Paste Client Configs

### Option A — Automated Fail-Closed Installer (`src/omni_one/packs/mcp_install.py`)

```bash
# 1. Safe dry-run preview (zero disk writes)
omni-one mcp install --client claude --dry-run

# 2. Install into your AI client (creates automatic timestamped .bak.<UTC> backup first)
omni-one mcp install --client claude        # Claude Desktop
omni-one mcp install --client claude-code   # Claude Code (~/.claude.json or ./.mcp.json with --project)
omni-one mcp install --client cursor        # Cursor (~/.cursor/mcp.json or ./.cursor/mcp.json)
omni-one mcp install --client windsurf      # Windsurf (~/.codeium/windsurf/mcp_config.json)
omni-one mcp install --client print         # Print clean JSON snippet to stdout

# 3. Clean removal anytime (preserves all other MCP servers)
omni-one mcp uninstall --client claude
```

| Client Flag | Default Global Config Path | Project-Scoped (`--project`) |
|---|---|---|
| `claude` | macOS: `~/Library/Application Support/Claude/claude_desktop_config.json` · Linux: `~/.config/Claude/claude_desktop_config.json` · Windows: `%APPDATA%\Claude\claude_desktop_config.json` | N/A |
| `claude-code` | `~/.claude.json` | `./.mcp.json` |
| `cursor` | `~/.cursor/mcp.json` | `./.cursor/mcp.json` |
| `windsurf` | `~/.codeium/windsurf/mcp_config.json` | `./.windsurf/mcp_config.json` |

**Built-in installer safety guarantees:** captures exact `sys.executable` (preserving your virtualenv), injects `PYTHONPATH=<repo>/src` on source checkouts, **fails closed** on invalid JSON, deep-merges ONLY `mcpServers["omni-one"]`, writes a timestamped backup, and swaps atomically via `atomic_write_json`.

### Option B — Copy-Paste Configs for Every Major MCP Client

#### Claude Desktop (`claude_desktop_config.json`), Cursor (`~/.cursor/mcp.json`), & Windsurf (`mcp_config.json`)
```json
{
  "mcpServers": {
    "omni-one": {
      "command": "/path/to/venv/bin/python3",
      "args": ["-m", "omni_one.mcp_server"],
      "env": {
        "SELLER_LLM": "mock",
        "SELLER_MAX_LLM_USD": "0.0",
        "ALLOWED_ROOT": "/path/to/your/shop/inbox"
      }
    }
  }
}
```

#### VS Code Copilot (`.vscode/mcp.json`)
```json
{
  "servers": {
    "omni-one": {
      "type": "stdio",
      "command": "/path/to/venv/bin/python3",
      "args": ["-m", "omni_one.mcp_server"],
      "env": {
        "SELLER_LLM": "mock",
        "SELLER_MAX_LLM_USD": "0.0"
      }
    }
  }
}
```

#### Custom JSON-RPC 2.0 `stdio` Client (Shell / Python)
```bash
printf '%s\n%s\n%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","clientInfo":{"name":"custom","version":"1.0"}}}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
  '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"cfo_brief","arguments":{"demo":true}}}' \
  | omni-one mcp serve
```

---

## 3. 8/8 Protocol Self-Test (`omni-one mcp inspect`)

Before opening your AI client, verify every JSON-RPC 2.0 handshake, registry count, and live cryptographic tool call in-process in under 1 second:

```bash
omni-one mcp inspect
```

| # | Check Name | What It Verifies Deterministically |
|---|---|---|
| 1 | `initialize` | Negotiates `MCP_PROTOCOL_VERSION`, verifies `serverInfo.name == "omni-one"` & v3.1 server version |
| 2 | `ping` | Confirms liveness heartbeat returns `{}` |
| 3 | `tools/list` | Verifies all **42** registered tools with valid JSON Schemas |
| 4 | `resources/list` | Verifies all **19** concrete `omni://` resources |
| 5 | `resources/templates/list` | Verifies both **2** parameterized URI templates |
| 6 | `prompts/list` | Verifies all **4** grounded Zero-LLM-Arithmetic prompts |
| 7 | `tools/call:verify_close` | Runs live VCP v1 Merkle audit on seed-42 close (`isError: false`, `verified: true`) |
| 8 | `tools/call:prove_claim` | Issues & verifies a live `O(log N)` selective-disclosure proof for `kpi:true_profit` |

Exits `0` with `MCP INSPECT PASS (8/8 checks)` or exits `1` naming the exact failing check.

---

## 4. The Zero-LLM-Arithmetic Rule

```mermaid
sequenceDiagram
    participant User as "Shop Owner"
    participant LLM as "Claude / Cursor / Windsurf / Copilot"
    participant MCP as "Omni-One MCP v3.1 (stdio)"
    participant Engine as "Deterministic Python Engine"

    User->>LLM: "Run my morning CFO brief and flag any 50-state nexus triggers."
    LLM->>MCP: "tools/call cfo_brief + nexus + subscriptions"
    MCP->>Engine: "Execute exact Decimal engines + RFC-6962 cfo_brief_merkle_root"
    Engine-->>MCP: "Exact integer-cent JSON + verbatim [file:line] citations"
    MCP-->>LLM: "structuredContent JSON + Zero-LLM-Arithmetic guardrail"
    LLM-->>User: "Executive brief quoting exact verified tool numbers only"
```

> **Non-negotiable safety invariant ([ADR-0001](../adr/0001-zero-llm-arithmetic.md)):** The AI client **narrates, prioritizes, and drafts prose** — it **never** sums CSV rows, calculates ROAS/POAS, computes MRR churn, checks sales-tax thresholds, or invents stockout dates. Every dollar, percentage, count, hash, and `[file:line]` citation comes verbatim from Omni-One's deterministic tools and resources.

---

## 5. Complete MCP v3.1 Capability Reference

### A. All 42 Deterministic Tools (`tools/list` · `tools/call`)

#### Core Daily Close, VCP Proofs & Daily Habits (11)

| # | Tool Name | Deterministic Capability |
|---|---|---|
| 1 | `seller_briefing` | Seller OS KPIs, stockout risk, at-risk messages & verbatim `[file:line]` citations |
| 2 | `seller_scenarios` | All 12 ranked seller scenario detectors with stable IDs & evidence |
| 3 | `seller_operations` | Full methodology loop: briefing → ontology twin → Workshop queue → hash-chained governance audit |
| 4 | `seller_close` | Full 5-min Daily Close (true profit, SKU P&L, reorder+PO, replies, payout recon, Health Score, VCP proof) |
| 5 | `verify_close` | Cryptographic VCP v1 audit (SHA-256 Merkle roots, `close_digest`, citations, optional `recompute`) |
| 6 | `simulate_profit` | Counterfactual What-If profit simulator (price elasticity, COGS cut, channel shift, cash knapsack) |
| 7 | `close_history` | Longitudinal hash-chain status, `$0`-risk streak, margin trend & supplier cost catalog |
| 8 | `prove_claim` | Zero-PII selective-disclosure `O(log N)` Merkle cert for a single `claim_id` (e.g. `kpi:true_profit`) |
| 9 | `tax_cash_reserve` | Safe-to-Spend walk: True Profit − Sales/Income Tax Vault − Urgent Restock + IRS due date |
| 10 | `morning_digest` | Render zero-CDN strict-CSP `morning_brief.html` with inline SVG health gauge & waterfall |
| 11 | `action_checklist` | Lock-free persistent Done-List (`list`, `sync_from_close`, `mark_done`, `mark_open`, `clear`) |

#### CFO, Financial Defense, Compliance & Operations Sidecars (18)

| # | Tool Name | Deterministic Capability |
|---|---|---|
| 12 | `accounting_ledger` | Penny-exact balanced Double-Entry GL (`total_debits == total_credits`, QBO / Xero / Beancount) |
| 13 | `diff_closes` | Cryptographic Close Diff: exact Profit Variance Bridge, SKU movers & VCP `CHAIN_INTACT` audit |
| 14 | `audit_packet` | Self-verifying 13-file CPA/SBA Audit Packet manifest, RFC-6962 `packet_merkle_root` & reproducible `.zip` |
| 15 | `fx_normalize` | 12-currency exact `Decimal` FX normalization (incl. 0-decimal `JPY`) & 5-point shock sensitivity |
| 16 | `margin_sentinel` | Robust Median/MAD Modified Z-Score, Tukey IQR & OLS drift across 6 detectors + VCP chain audit |
| 17 | `notify_payload` | Zero-network Slack Block Kit, Discord Embed, MS Teams Adaptive Card v1.4 & HTML/Text Email builder |
| 18 | `fee_audit` | 8-channel marketplace/payment fee overcharge auditor + copy-paste Platform Fee Dispute Tickets |
| 19 | `portfolio_consolidate` | Multi-shop cross-border rollup with symmetric eliminations & hierarchical `portfolio_merkle_root` |
| 20 | `cash_runway` | 30/60/90-day exact-cent working-capital runway, payout lags & `NET0`/`SPLIT_50_50`/`NET15`/`NET30` lift |
| 21 | `cohort_ltv` | Zero-PII SHA-256 (`cust_<12-hex>`) retention cohorts, 6 RFM segments, LTV:CAC & win-back queue |
| 22 | `tax_season` | IRS Form 1099-K Box 1a ↔ Schedule C Line 1–31 reconciliation, CP2000 audit & 4-quarter Form 1040-ES |
| 23 | `pricing_optimizer` | Exact `Decimal` break-even/floor/target prices, Lerner charm pricing & 2-pack/3-pack bundle economics |
| 24 | `landed_cost` | Hamilton largest-remainder landed-cost apportionment (0¢ drift), 8 HTS tariffs & `+10%/+25%/+50%` shield |
| 25 | `dead_stock` | Exact-cent inventory aging, GMROI, carrying bleed & 5-tier cash-positive liquidation markdown ladder |
| 26 | `ad_roas` | Multi-channel Ad-Spend POAS, Break-Even ROAS (`1.82x`), 4-tier stop-loss & Hamilton zero-sum reallocation |
| 27 | `cfo_brief` | 10-engine Unified Autonomous CFO Decision Brief sealed by RFC-6962 `cfo_brief_merkle_root` + 8/8 verify |
| 28 | **`subscriptions`** *(v3.1)* | Exact-cent Subscription MRR/ARR waterfall (`mrr_conservation_verified`), NRR/GRR, Quick Ratio & churn audit |
| 29 | **`nexus`** *(v3.1)* | US 50-state + DC post-*Wayfair* economic sales-tax nexus monitor (`sales_conservation_verified`) & headroom |

#### Domain Close Suite & Pipeline/Vision Tools (13)

| # | Tool Name | Purpose |
|---|---|---|
| 30 | `pipeline_close` | 4-layer pipeline evidence + cost ledger + verdict bundle (`$0`, mock LLM) |
| 31 | `vision_close` | Receipt/invoice photo → offline Tesseract OCR + COGS numbers + evidence bundle |
| 32 | `micro_close` | Micro-biz daily ritual (local shop / food stand: buys, win-backs, vendor SMS) |
| 33 | `revops_close` | RevOps pipeline review (health tiers, churn `$`, call sheet) |
| 34 | `ops_close` | Full methodology audit bundle (`foundry -> ontology -> workshop -> AIP -> audit`) |
| 35 | `returns_close` | Refund leaks + restock impact + reply drafts |
| 36 | `cashflow_close` | Payouts in, bills out, cash runway close |
| 37 | `reputation_close` | Review reply queue + star-rating repair |
| 38 | `forecast_close` | Stockout dates + statistical safety stock + PO |
| 39 | `rollup_close` | Multi-shop portfolio ranking + cross-shop playbooks |
| 40 | `auto` | Sniff any shop folder and automatically run all matching closes with cited reasons |
| 41 | `pipeline_analyze` | Raw 4-layer deterministic-first batch processing with bypass/cost telemetry |
| 42 | `vision_analyze` | Offline local OCR (Tesseract) + chart extraction (OpenCV) on a base64 image |

---

### B. All 21 Resource URIs — 19 Concrete + 2 URI Templates (`resources/list` · `resources/read`)

Resources read lock-free atomic JSON snapshots (`data/latest/<shop>/` and `data/checklists/`) or deterministic demo fallbacks — zero DuckDB lock contention ([ADR-0004](../adr/0004-lock-free-atomic-snapshots.md)).

| # | Kind | URI / URI Template | Contents Returned |
|---|---|---|---|
| 1 | Concrete | `omni://shop/latest` | Latest persisted Daily Close summary + VCP proof receipt |
| 2 | Concrete | `omni://shop/checklist` | Persistent open/done action checklist & retired dollar impact |
| 3 | Concrete | `omni://shop/tax-reserve` | Sales/income tax escrow, urgent restock reserve & Safe-to-Spend cash |
| 4 | Concrete | `omni://shop/ledger` | Balanced double-entry general ledger journal (exact `Decimal` cents) |
| 5 | Concrete | `omni://shop/audit-manifest` | 13-file CPA Audit Packet manifest + RFC-6962 `packet_merkle_root` |
| 6 | Concrete | `omni://shop/sentinel` | Longitudinal MAD/IQR/OLS margin-drift alerts & VCP chain audit |
| 7 | Concrete | `omni://shop/fee-audit` | 8-channel marketplace fee overcharge audit & dispute tickets |
| 8 | Concrete | `omni://portfolio/consolidated` | Multi-shop cross-border rollup + `portfolio_merkle_root` |
| 9 | Concrete | `omni://shop/runway` | 30-day working-capital runway, trough balance & 4-term supplier lift |
| 10 | Concrete | `omni://shop/cohorts` | Zero-PII SHA-256 retention cohorts, 6 RFM segments & LTV:CAC |
| 11 | Concrete | `omni://shop/tax-season` | IRS 1099-K Box 1a ↔ Schedule C reconciliation & 4-quarter 1040-ES |
| 12 | Concrete | `omni://shop/pricing` | SKU break-even/target floors, Lerner charm prices & 2/3-pack bundles |
| 13 | Concrete | `omni://shop/landed-cost` | Hamilton exact landed-cost allocation, margin illusion & tariff stress |
| 14 | Concrete | `omni://shop/dead-stock` | Aging, GMROI, carrying bleed & 5-tier cash-positive markdown ladder |
| 15 | Concrete | `omni://shop/ad-roas` | Multi-channel Ad-Spend POAS, Break-Even ROAS & zero-sum reallocation |
| 16 | Concrete | `omni://shop/cfo-brief` | 10-engine Autonomous CFO Brief + RFC-6962 `cfo_brief_merkle_root` |
| 17 | Concrete *(v3.1)* | **`omni://shop/subscriptions`** | Exact-cent Subscription MRR/ARR waterfall, NRR/GRR & churn metrics |
| 18 | Concrete *(v3.1)* | **`omni://shop/nexus`** | US 50-state + DC post-*Wayfair* economic sales-tax nexus dashboard |
| 19 | Concrete | `omni://vcp/spec` | Verifiable Close Protocol (VCP v1) RFC-8785 + RFC-6962 specification |
| 20 | Template | `omni://shop/{shop}/history` | Longitudinal close journal, hash-chain audit & supplier cost catalog for `{shop}` |
| 21 | Template | `omni://shop/{shop}/claim/{claim_id}` | Zero-PII VCP Merkle inclusion proof for `{claim_id}` from `{shop}`'s latest close |

---

### C. All 4 Grounded Prompts (`prompts/list` · `prompts/get`)

| # | Prompt Name | Owner Question It Answers | Tools Orchestrated |
|---|---|---|---|
| 1 | `morning_close_briefing` | *"Run my 5-minute morning Daily Close, Tax Reserve check, and sync my checklist."* | `seller_close`, `tax_cash_reserve`, `action_checklist` |
| 2 | `draft_customer_replies` | *"Draft empathetic, cited replies for every P0/P1 angry customer message."* | `seller_close`, `action_checklist` |
| 3 | `draft_supplier_po` | *"Draft a supplier PO grounded in exact velocity, invoice COGS, and cost drift."* | `seller_close`, `close_history`, `simulate_profit` |
| 4 | `audit_and_prove_claim` | *"Verify my VCP close and issue a zero-PII selective-disclosure proof for a CPA/lender."* | `verify_close`, `prove_claim` |

---

## 6. Five High-ROI Real-World Operator Prompts (Copy-Paste Ready)

Paste any of these directly into Claude Desktop, Cursor, Windsurf, or VS Code Copilot once Omni-One is connected:

1. **Morning Autonomous CFO Brief**
   > *"Read `omni://shop/cfo-brief` and run `cfo_brief` with `verify=true`. Give me my 5-pillar CFO Health Score, my top 5 ranked actions sorted by 30-day dollar impact with exact citations, confirm `impact_conservation_verified` and `cfo_brief_merkle_root`, and sync today's open items via `action_checklist`."*

2. **Ad-Spend Stop-Loss & Zero-Sum Reallocation**
   > *"Call `ad_roas` (or read `omni://shop/ad-roas`). List my Break-Even ROAS, Target ROAS, blended POAS, every campaign marked `PAUSE_IMMEDIATELY` or `CAP_BUDGET`, and the exact Hamilton zero-sum dollar shift into `SCALE` winners with 7-day and 30-day projected profit lift. Quote `[ads_export.csv:line]` citations verbatim."*

3. **CPA Audit Packet & Zero-PII Lender Certificate**
   > *"Call `verify_close`, `accounting_ledger`, `audit_packet`, and `prove_claim` for `kpi:true_profit` addressed to `SBA Underwriting`. Confirm `total_debits_cents == total_credits_cents`, report `packet_merkle_root` and `evidence_root`, and list which sensitive fields stay cryptographically redacted."*

4. **US 50-State Economic Sales-Tax Nexus Check (v3.1)**
   > *"Run `nexus` (and inspect `omni://shop/nexus`) alongside `tax_cash_reserve`. Confirm `sales_conservation_verified`, list every state in `TRIGGERED` or `APPROACHING` status from `registration_queue` with exact sales/transaction headroom remaining and estimated back-tax exposure under South Dakota v. Wayfair, and summarize what I should hand to my CPA this week."*

5. **Subscription MRR/ARR Waterfall & Churn Audit (v3.1)**
   > *"Call `subscriptions` (and read `omni://shop/subscriptions`) plus `cohort_ltv`. Confirm `mrr_conservation_verified`, walk through Starting MRR → New + Expansion + Reactivation − Contraction − Churn = Ending MRR and ARR, report NRR, GRR, Quick Ratio, and `dunning_recovery_queue` at-risk MRR, and identify the highest-value retention targets without revealing any customer PII."*

---

## 7. Troubleshooting MCP Connections

| Symptom | Fast Fix |
|---|---|
| **Verify server before debugging your IDE** | Run `omni-one mcp inspect` — confirms all 8/8 JSON-RPC checks (`42` tools, `19` concrete resources, `2` templates, `4` prompts) in <1s. |
| **Client says "Server disconnected" on startup** | Run `omni-one mcp serve` in a terminal and paste `{"jsonrpc":"2.0","id":1,"method":"ping"}` + Enter. You should immediately get `{"jsonrpc":"2.0","id":1,"result":{}}`. |
| **`ModuleNotFoundError: omni_one`** | Re-run `omni-one mcp install --client claude` from inside your activated virtualenv so the installer captures exact `sys.executable` and `PYTHONPATH`. |
| **`Folder not allowed` error when passing `folder`** | Security guard (`resolve_seller_folder`) allows `./data/inbox` and `/tmp` by default. Copy exports there or pass `--allowed-root` / set `ALLOWED_ROOT` in your MCP `env` block. |
| **Existing MCP config has a JSON syntax error** | `mcp_install.py` intentionally fails closed rather than wiping your file. Fix the syntax error in your client JSON, then re-run `omni-one mcp install --dry-run`. |
| **Testing legacy line protocol** | Send `{"id":1,"tool":"seller_close","args":{"demo":true}}` on stdin — 100% backward compatible alongside JSON-RPC 2.0. |

---

← [04 — Daily Habits: Watch, Done & Streaks](./04-daily-habits-watch-and-done.md) | [Wiki Hub](./README.md) | **Next:** [06 — Systems Architecture, Quad-Facade Design & Pure Sidecars →](./06-architecture-and-sidecars.md)
