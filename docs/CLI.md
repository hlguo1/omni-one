# CLI Reference (Omni-One v2.2)

Run via `omni-one` (after `pip install -e .`) or `PYTHONPATH=src python3 -m omni_one.cli ...`.
For visual walkthroughs and personas, see the [Omni-One Wiki](./wiki/README.md), [Performance Benchmarks](./BENCHMARKS.md), and [Architecture Decision Records](./adr/README.md).

## Core Daily Adoption Commands (v2.2)

| Command | What it does |
|---|---|
| `omni-one onboard --demo --non-interactive` | 60-second setup: writes `omni_workspace.json`, runs remembered first close + `morning_brief.html` + VCP `recompute=True` check + syncs checklist |
| `omni-one close --demo --out ./close_today` | **Daily Close bundle** (`close.json`, `close.csv`, `sku_pnl.csv`, `reorder.csv`, `replies.txt`, `po.txt`, `proof.json`, `morning_brief.html`); supports `--budget`, `--remember`, `--locale en\|es\|zh\|fr\|de` |
| `omni-one ledger --demo --format qbo\|xero\|beancount [--out PATH]` | **Balanced Double-Entry General Ledger**: penny-exact `Decimal` Debits = Credits (`$380.47` on demo with tax reserve), 9-account COA, VCP `evidence_root` + `close_digest` anchor, exporting QuickBooks Online CSV (`qbo`), Xero CSV (`xero`), plain-text `beancount`, or `json`/`all` |
| `omni-one diff [--demo \| CLOSE_A CLOSE_B] [--format text\|markdown\|json]` | **Cryptographic Close Diff** (`git diff` for financial closes): exact `Decimal` Profit Variance Bridge (`+$84.66` / `-172 bps` on demo pair, `$0.00` residual), per-SKU profit/margin movers, newly urgent/resolved reorders, and VCP hash-chain audit (`CHAIN_INTACT` / `CHAIN_BROKEN` / `UNLINKED`) |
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
| `omni-one mcp inspect` | In-process JSON-RPC 2.0 check (`initialize`, `ping`, **26 tools** incl. `accounting_ledger` & `diff_closes`, **7 resources** incl. `omni://shop/ledger`, **4 prompts**, `verify_close`, `prove_claim`) |
| `omni-one mcp install --client claude\|claude-code\|cursor\|windsurf\|print [--dry-run]` | Safely install Omni-One's stdio MCP server with automatic backup (or print JSON snippet) |
| `omni-one mcp uninstall --client ... [--dry-run]` | Safely remove Omni-One's entry without touching unrelated MCP servers |
| `omni-one mcp serve` | Run the stdio MCP JSON-RPC 2.0 server (`2024-11-05` + `2025-03-26`) |

## Additional Closes, Benchmarks, Diagnostics & Server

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
| `PYTHONPATH=src python3 benchmarks/bench_suite.py [--quick]` | Run reproducible offline wall-clock benchmark suite (see [`docs/BENCHMARKS.md`](./BENCHMARKS.md)) |

`make demo|close|auto|test|test-all|e2e|serve|docker|lint|typecheck|bench|doctor` wraps the core workflows (strict `ruff` + `mypy --check-untyped-defs` + PEP 561 `py.typed`).
