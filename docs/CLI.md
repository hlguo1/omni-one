# CLI Reference (Omni-One v2.3)

Run via `omni-one` (after `pip install -e .`) or `PYTHONPATH=src python3 -m omni_one.cli ...`.
For visual walkthroughs and personas, see the [Omni-One Wiki](./wiki/README.md), [Performance Benchmarks](./BENCHMARKS.md), and [Architecture Decision Records](./adr/README.md) (`ADR-0001`..`ADR-0005`).

## Core Daily Adoption Commands (v2.3)

| Command | What it does |
|---|---|
| `omni-one onboard --demo --non-interactive` | 60-second setup: writes `omni_workspace.json`, runs remembered first close + `morning_brief.html` + VCP `recompute=True` check + syncs checklist |
| `omni-one close --demo --out ./close_today` | **Daily Close bundle** (`close.json`, `close.csv`, `sku_pnl.csv`, `reorder.csv`, `replies.txt`, `po.txt`, `proof.json`, `morning_brief.html`); supports `--budget`, `--remember`, `--locale en\|es\|zh\|fr\|de` |
| `omni-one audit-packet --demo --out ./audit_packet --zip ./audit_packet.zip` | **Self-Verifying CPA & SBA-Lender Audit Packet**: deterministic 13-file directory + bit-for-bit reproducible `.zip` containing `manifest.json` (`packet_merkle_root`), VCP proofs, QuickBooks/Xero/Beancount ledgers, HTML certificate & brief, and zero-dependency standalone `verify.py` ([ADR-0005](./adr/0005-self-verifying-audit-packets.md)) |
| `omni-one fx --demo --base EUR [--components ...] [--rates-file FILE] [--markdown]` | **Multi-Currency FX Normalization**: converts uniform or mixed cross-border P&L across 12 currencies (`USD`..`SGD`, incl. 0-decimal `JPY`) with exact `Decimal` cross-rates, guaranteed minor-unit P&L identity, and 5-point sensitivity (`-5%`..`+5%`) |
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

## Self-Verifying Audit Packets (`omni-one audit-packet`)

Build a deterministic 13-file CPA/lender archive (`manifest.json` + 12 signed artifacts including `close.json`, `close.csv`, `proof.json`, `disclosure_proof.json`, `certificate.html`, `morning_brief.html`, `ledger/{journal.json,qbo_journal.csv,xero_journal.csv,close.beancount}`, `VERIFY_README.txt`, and zero-dependency `verify.py`) and verify it completely offline:

```bash
# 1. Build packet directory + bit-for-bit reproducible .zip archive (2025-01-01 timestamps)
omni-one audit-packet --demo --out ./audit_packet --zip ./audit_packet.zip

# 2. Verify a packet directory or .zip via Omni-One (in-memory ZIP-slip & symlink hardened)
omni-one audit-packet --verify ./audit_packet.zip

# 3. Standalone CPA / SBA-lender verification with ZERO Omni-One installation (Python 3.10+ stdlib only)
python3 ./audit_packet/verify.py
python3 ./audit_packet/verify.py --json
```

See [ADR-0005: Self-Verifying Audit Packets](./adr/0005-self-verifying-audit-packets.md) for the 5-layer cryptographic & double-entry verification specification.

## Multi-Currency FX Normalization (`omni-one fx`)

Normalize any close into one of **12 global currencies** (`USD`, `EUR`, `GBP`, `CAD`, `AUD`, `JPY` [0 decimals], `CNY`, `CHF`, `MXN`, `SEK`, `NZD`, `SGD`) with exact `Decimal` cross-rates, guaranteed minor-unit P&L identity (`true_profit == gmv - fees - shipping - cogs`), and a 5-point sensitivity matrix (`-5%`, `-2%`, `0%`, `+2%`, `+5%`):

```bash
# 1. Uniform reporting currency conversion (USD -> EUR)
omni-one fx --demo --base EUR

# 2. Mixed cross-border components (EUR sales/fees, GBP shipping, CNY supplier COGS -> EUR)
omni-one fx --demo --base EUR --components gmv=EUR,fees=EUR,shipping=GBP,cogs=CNY

# 3. Offline JSON or CSV rate overrides + Markdown report (incl. zero-decimal JPY)
omni-one fx --demo --base JPY --rates-file ./fx_rates.json --markdown
```

## MCP Server & IDE Wiring (`omni-one mcp ...`)

| Command | What it does |
|---|---|
| `omni-one mcp inspect` | In-process JSON-RPC 2.0 check (`initialize`, `ping`, **28 tools** incl. `audit_packet`, `fx_normalize`, `accounting_ledger` & `diff_closes`, **8 resource URIs** — 6 concrete incl. `omni://shop/audit-manifest` & `omni://shop/ledger` + 2 templates — and **4 grounded prompts**) |
| `omni-one mcp install --client claude\|claude-code\|cursor\|windsurf\|print [--dry-run]` | Safely install Omni-One's stdio MCP server with automatic backup (or print JSON snippet) |
| `omni-one mcp uninstall --client ... [--dry-run]` | Safely remove Omni-One's entry without touching unrelated MCP servers |
| `omni-one mcp serve` | Run the modular stdio MCP JSON-RPC 2.0 server (`src/omni_one/mcp/`, `2024-11-05` + `2025-03-26`) |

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
| `python3 scripts/check_docs_links.py` | Validate 113+ internal Markdown links across README, ADRs, Wiki & reference docs |

`make demo|close|auto|test|test-all|e2e|serve|docker|lint|typecheck|check-docs|bench|doctor` wraps the core workflows (strict `ruff` + `mypy --check-untyped-defs` + PEP 561 `py.typed`).
