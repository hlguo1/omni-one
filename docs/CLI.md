# CLI Reference (Omni-One v2.1)

Run via `omni-one` (after `pip install -e .`) or `PYTHONPATH=src python3 -m omni_one.cli ...`.
For visual walkthroughs and personas, see the [Omni-One v2.1 Wiki](./wiki/README.md).

## Core Daily Adoption Commands (v2.1)

| Command | What it does |
|---|---|
| `omni-one onboard --demo --non-interactive` | 60-second setup: writes `omni_workspace.json`, runs remembered first close + `morning_brief.html` + VCP `recompute=True` check + syncs checklist |
| `omni-one close --demo --out ./close_today` | **Daily Close bundle** (`close.json`, `close.csv`, `sku_pnl.csv`, `reorder.csv`, `replies.txt`, `po.txt`, `proof.json`, `morning_brief.html`); supports `--budget`, `--remember`, `--locale en\|es\|zh\|fr\|de` |
| `omni-one verify ./close_today [--folder PATH --recompute]` | Cryptographically verify VCP v1 SHA-256 Merkle proof, `[file:line]` citations & deterministic recomputation |
| `omni-one prove [CLOSE_DIR] [--demo] [--claim kpi:true_profit] [--out ./cert]` | Issue zero-PII selective-disclosure `<out>.json` + offline-verifying `<out>.html` cert, list claims (`--list-claims`), or verify (`--verify FILE`) |
| `omni-one digest --demo --out ./morning_brief.html` | Render zero-CDN, CSP-hardened Morning Brief HTML with inline SVG charts & Tax Reserve Vault (`--sales-tax`, `--income-tax`, `--cash-on-hand`) |
| `omni-one watch --folder /tmp/my_shop --out ./closes [--once]` | Watch a local shop folder and run verified Daily Close on debounced file changes |
| `omni-one checklist [list\|sync\|done\|undo\|clear] [--demo]` | Manage persistent per-shop Action Done-List across days |
| `omni-one done <item_id> [--shop "our shop"] [--note "..."]` | Mark a checklist item done in one command |
| `omni-one simulate --demo --price-lift 5 --cogs-cut 10 --budget 60` | Counterfactual What-If profit simulator & cash-constrained reorder optimizer |
| `omni-one history --shop "our shop"` | Longitudinal close journal, margin trend, zero-risk streak & supplier cost catalog |

## MCP Server & IDE Wiring (`omni-one mcp ...`)

| Command | What it does |
|---|---|
| `omni-one mcp inspect` | In-process JSON-RPC 2.0 check (`initialize`, `ping`, 24 tools, 6 resources, 4 prompts, `verify_close`, `prove_claim`) |
| `omni-one mcp install --client claude\|claude-code\|cursor\|windsurf\|print [--dry-run]` | Safely install Omni-One's stdio MCP server with automatic backup (or print JSON snippet) |
| `omni-one mcp uninstall --client ... [--dry-run]` | Safely remove Omni-One's entry without touching unrelated MCP servers |
| `omni-one mcp serve` | Run the stdio MCP JSON-RPC 2.0 server |

## Additional Closes, Diagnostics & Server

| Command | What it does |
|---|---|
| `omni-one auto --folder ./my_shop --out ./auto_today` | Sniff folder and run all matching closes with cited reasons |
| `omni-one doctor` | Check Python, Tesseract OCR, dependencies, and pipeline smoke |
| `omni-one demo` / `omni-one briefing --demo --json b.json` | Seller OS briefing (golden KPIs: GMV $274.00 / True Profit $169.09) |
| `omni-one scenarios --demo` | Run 12 seller scenarios ranked into Workshop decisions |
| `omni-one operations` | Full methodology loop: briefing → ontology → workshop → AIP → governance audit |
| `omni-one export --demo --out briefing.csv` | Export briefing KPIs + actions to CSV |
| `omni-one pipeline-close` \| `vision-close` \| `micro-close` \| `revops-close` \| `ops-close` \| `returns-close` \| `cashflow-close` \| `reputation-close` \| `forecast-close` \| `rollup-close` | Specialized vertical & operational close bundles |
| `omni-one serve --port 5003` | Run FastAPI server (`/api/docs`) + zero-CDN web PWAs (`/`) |
| `omni-one evaluate --n 500` | Run deterministic 500-record eval harness |

`make demo|close|auto|test|test-all|e2e|serve|docker|lint|doctor` wraps the core workflows.
