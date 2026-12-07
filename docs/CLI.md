# CLI Reference (Omni-One v2.5)

Run via `omni-one` (after `pip install -e .`) or `PYTHONPATH=src python3 -m omni_one.cli ...`.
For visual walkthroughs and personas, see the [Omni-One Wiki](./wiki/README.md), [Performance Benchmarks](./BENCHMARKS.md) (14 deterministic engines), and [Architecture Decision Records](./adr/README.md) (`ADR-0001`..`ADR-0007`).

## Core Daily Adoption Commands (v2.5)

| Command | What it does |
|---|---|
| `omni-one onboard --demo --non-interactive` | 60-second setup: writes `omni_workspace.json`, runs remembered first close + `morning_brief.html` + VCP `recompute=True` check + syncs checklist |
| `omni-one close --demo --out ./close_today` | **Daily Close bundle** (`close.json`, `close.csv`, `sku_pnl.csv`, `reorder.csv`, `replies.txt`, `po.txt`, `proof.json`, `morning_brief.html`); supports `--budget`, `--remember`, `--locale en\|es\|zh\|fr\|de` |
| `omni-one fee-audit --demo --tickets [--folder PATH] [--format terminal\|markdown\|json]` | **Marketplace & Payment Fee Schedule Auditor**: audits orders & settlements across 8 published schedules (`shopify`, `etsy`, `amazon`, `stripe`, `paypal`, `square`, `tiktok`, `ebay`) + custom overrides using exact `Decimal` cents; classifies surcharges (`etsy_offsite_ads_surcharge`, `cross_border_or_fx_surcharge`, `category_or_weight_tier_misclassification`), projects 30d/annual recovery (`$29.40/d · $882.00/30d · $10,731.00/yr` on demo), and generates copy-paste **Platform Fee Dispute Tickets** preserving verbatim `[file:line]` citations |
| `omni-one portfolio --demo --base USD --verify [--format terminal\|markdown\|json]` | **Multi-Shop Cross-Border Portfolio Consolidator** ([ADR-0007](./adr/0007-portfolio-merkle-consolidation.md)): consolidates `N` shops across 12 currencies (`USD+EUR+GBP -> USD/EUR/JPY`) in exact minor units, applies profit-neutral symmetric intercompany eliminations (`net_profit_impact_minor == 0`), seals a canonical **Hierarchical RFC-6962 `portfolio_merkle_root`** + per-shop `O(log K)` inclusion proofs, ranks shops (`SCALE_WINNER`/`CORE_PERFORMER`/`MARGIN_WATCH`/`CAPITAL_PROTECT`), and emits a balanced consolidated Double-Entry GL |
| `omni-one sentinel --demo [--shop "our shop"] [--min-history 3] [--format terminal\|markdown\|json]` | **Margin Sentinel Drift & Early-Warning Engine**: Median+MAD Modified Z-Score (`0.6745 * (x - median) / MAD`), Tukey IQR fences & OLS slopes across 6 dollar-quantified detectors + non-overlapping 30d `$` drag + VCP hash-chain audit ([ADR-0006](./adr/0006-robust-mad-iqr-margin-sentinel.md)) |
| `omni-one notify --demo --channel slack\|discord\|teams\|email [--out PATH]` | **Zero-Network Notification & Digest Formatters**: deterministic Slack Block Kit, Discord Embeds, MS Teams Adaptive Cards (v1.4), and inline-CSS HTML/Text Email Digests — zero network calls, XSS/mrkdwn escaped, verbatim `[file:line]` citations & VCP digest footer |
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
| `omni-one completion bash\|zsh\|fish` | Dynamic zero-dependency shell completion script generator (`src/omni_one/packs/shell_completion.py`) |
| `omni-one version [--json]` | Print Omni-One version, protocol & sidecar schema metadata (human-readable or `--json`) |
| `omni-one doctor [--json]` | Check Python, Tesseract OCR, dependencies & pipeline smoke (human-readable or `--json`) |

## Marketplace & Payment Fee Schedule Auditor (`omni-one fee-audit`)

Audit marketplace order fees and payment-processor settlements against published schedules for **8 channels** (`shopify`, `etsy`, `amazon`, `stripe`, `paypal`, `square`, `tiktok`, `ebay`) or custom overrides using exact `Decimal` integer-cent math (`fee-audit-1.0`), classify root causes, project 30-day & annualized recovery, and emit copy-paste **Platform Fee Dispute Tickets** preserving verbatim `[file:line]` citations:

```bash
# 1. Run built-in demo with copy-paste platform dispute tickets
#    ($29.40/day · $882.00/30d · $10,731.00/yr · Etsy Offsite Ads + Stripe cross-border/FX)
omni-one fee-audit --demo --tickets

# 2. Audit a local shop folder with Markdown or JSON output
omni-one fee-audit --folder /tmp/my_shop --format markdown
omni-one fee-audit --folder /tmp/my_shop --format json --out ./fee_audit.json
```

Root-cause classifications: `etsy_offsite_ads_surcharge`, `cross_border_or_fx_surcharge`, `category_or_weight_tier_misclassification`, and `unscheduled_fee_overcharge`.

## Multi-Shop Cross-Border Portfolio Consolidation (`omni-one portfolio`)

Consolidate `N` multi-currency shop closes (`USD + EUR + GBP -> USD/EUR/JPY`, supporting all 12 ISO currencies incl. zero-decimal `JPY`) with exact minor-unit FX math, symmetric intercompany eliminations (`net_profit_impact_minor == 0`), a canonical **Hierarchical RFC-6962 Portfolio Merkle Root** (`portfolio_merkle_root` + per-shop `O(log K)` inclusion proofs), shop capital-allocation rankings (`SCALE_WINNER` / `CORE_PERFORMER` / `MARGIN_WATCH` / `CAPITAL_PROTECT`), and a **Consolidated Balanced Double-Entry Ledger** (QBO/Xero/Beancount):

```bash
# 1. Consolidate the built-in 3-shop cross-border demo (USD + EUR + GBP -> USD) & verify Merkle root
omni-one portfolio --demo --base USD --verify

# 2. Report in EUR or zero-decimal JPY with Markdown or JSON output
omni-one portfolio --demo --base EUR --format markdown
omni-one portfolio --demo --base JPY --format json --out ./portfolio_jpy.json
```

See [ADR-0007: Hierarchical RFC-6962 Portfolio Merkle Consolidation](./adr/0007-portfolio-merkle-consolidation.md) for the exact minor-unit aggregation, intercompany elimination neutrality proof, and two-tier Merkle verification specification.

## Shell Completions & Machine-Readable Diagnostics (`completion`, `version --json`, `doctor --json`)

Generate dynamic, zero-dependency shell completions introspected directly from Omni-One's Typer CLI (`src/omni_one/packs/shell_completion.py`), and inspect version/environment health as structured JSON for CI scripts:

```bash
# Enable tab completion for bash, zsh, or fish
echo 'eval "$(omni-one completion bash)"' >> ~/.bashrc && source ~/.bashrc
echo 'eval "$(omni-one completion zsh)"' >> ~/.zshrc && source ~/.zshrc
mkdir -p ~/.config/fish/completions && omni-one completion fish > ~/.config/fish/completions/omni-one.fish

# Machine-readable version/schema metadata and local environment diagnostics
omni-one version --json
omni-one doctor --json
```

## Margin Sentinel Drift & Early-Warning Engine (`omni-one sentinel`)

Detect silent margin erosion, stealth fee hikes, shipping spikes, and supplier COGS creep across your VCP hash-chained close history using non-parametric **Median + MAD Modified Z-Score** (`0.6745 * (x - median) / MAD`), **Tukey IQR fences**, and **closed-form OLS trend slopes** — 100% deterministic, zero LLM arithmetic, immune to Black Friday / viral-day masking:

```bash
# 1. Run built-in 14-close longitudinal demo (6 detectors · $1,050.33/30d drag · VCP CHAIN INTACT)
omni-one sentinel --demo

# 2. Emit Markdown or JSON report for a real shop's CloseMemory history
omni-one sentinel --shop "Maya's Handmade" --format markdown
omni-one sentinel --shop "Maya's Handmade" --format json --out ./sentinel_report.json
```

Detectors: `margin_erosion`, `fee_rate_creep`, `shipping_ratio_spike`, `cogs_drift`, `gmv_velocity_drop`, and `risk_exposure_surge` with non-overlapping 30-day profit drag accounting. See [ADR-0006: Robust MAD / IQR / OLS Margin Sentinel](./adr/0006-robust-mad-iqr-margin-sentinel.md).

## Zero-Network Notification & Digest Payloads (`omni-one notify`)

Build deterministic, escaped, citation-preserving notification payloads for **Slack Block Kit**, **Discord Embeds**, **Microsoft Teams Adaptive Cards (v1.4)**, and **inline-CSS HTML/Text Email Digests** — strictly zero network I/O so you pipe them cleanly to `curl`, cron, `n8n`, or GitHub Actions:

```bash
# 1. Slack Block Kit payload (mrkdwn &<> escaped · VCP close_digest footer)
omni-one notify --demo --channel slack

# 2. Discord color-coded Embed, MS Teams Adaptive Card v1.4, or inline-CSS Email Digest
omni-one notify --demo --channel discord
omni-one notify --demo --channel teams
omni-one notify --demo --channel email --out ./morning_email.json

# 3. Optional delivery via curl using your own webhook secret (Omni-One itself makes zero network calls)
omni-one notify --demo --channel slack | curl -sf -X POST -H 'Content-Type: application/json' -d @- "$SLACK_WEBHOOK_URL"
```

## Self-Verifying Audit Packets (`omni-one audit-packet`)

Build a deterministic 13-file CPA/lender archive (`manifest.json` + 12 signed artifacts including `close.json`, `close.csv`, `proof.json`, `disclosure_proof.json`, `certificate.html`, `morning_brief.html`, `ledger/{journal.json,qbo_journal.csv,xero_journal.csv,close.beancount}`, `VERIFY_README.txt`, and zero-dependency `verify.py`) and verify it completely offline (or drop the unzipped folder into [`web/accountant/`](../web/accountant/index.html) over `file://`):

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
| `omni-one mcp inspect` | In-process JSON-RPC 2.0 check (`initialize`, `ping`, **32 tools** incl. `fee_audit`, `portfolio_consolidate`, `margin_sentinel`, `notify_payload`, `audit_packet`, `fx_normalize`, `accounting_ledger` & `diff_closes`, **11 resource URIs** — 9 concrete incl. `omni://shop/fee-audit`, `omni://portfolio/consolidated`, `omni://shop/sentinel`, `omni://shop/audit-manifest` & `omni://shop/ledger` + 2 templates — and **4 grounded prompts**) |
| `omni-one mcp install --client claude\|claude-code\|cursor\|windsurf\|print [--dry-run]` | Safely install Omni-One's stdio MCP server with automatic backup (or print JSON snippet) |
| `omni-one mcp uninstall --client ... [--dry-run]` | Safely remove Omni-One's entry without touching unrelated MCP servers |
| `omni-one mcp serve` | Run the modular stdio MCP JSON-RPC 2.0 v2.5 server (`src/omni_one/mcp/`, `2024-11-05` + `2025-03-26`, `SERVER_INFO["version"] == "2.5.0"`) |

## Additional Closes, Benchmarks, Diagnostics & Server

| Command | What it does |
|---|---|
| `omni-one auto --folder ./my_shop --out ./auto_today` | Sniff folder and run all matching closes with cited reasons |
| `omni-one doctor [--json]` | Check Python, Tesseract OCR, dependencies, and pipeline smoke |
| `omni-one version [--json]` | Print Omni-One version, MCP protocol, and sidecar schema versions |
| `omni-one completion bash\|zsh\|fish` | Generate zero-dependency dynamic shell completions |
| `omni-one demo` / `omni-one briefing --demo --json b.json` | Seller OS briefing (golden KPIs: GMV $274.00 / True Profit $169.09) |
| `omni-one scenarios --demo` | Run 12 seller scenarios ranked into Workshop decisions |
| `omni-one operations` | Full methodology loop: briefing → ontology → workshop → AIP → governance audit |
| `omni-one export --demo --out briefing.csv` | Export briefing KPIs + actions to CSV |
| `omni-one pipeline-close` \| `vision-close` \| `micro-close` \| `revops-close` \| `ops-close` \| `returns-close` \| `cashflow-close` \| `reputation-close` \| `forecast-close` \| `rollup-close` | Specialized vertical & operational close bundles |
| `omni-one serve --port 5003` | Run FastAPI server (`/api/docs`) + zero-CDN web PWAs (`/`) |
| `omni-one evaluate --n 500` | Run deterministic 500-record eval harness |
| `PYTHONPATH=src python3 benchmarks/bench_suite.py [--quick]` | Run reproducible 14-engine offline wall-clock benchmark suite (see [`docs/BENCHMARKS.md`](./BENCHMARKS.md)) |
| `python3 scripts/check_docs_links.py` | Validate internal Markdown links across README, ADRs, Wiki & reference docs |

`make demo|close|auto|test|test-all|e2e|serve|docker|lint|typecheck|check-docs|bench|doctor` wraps the core workflows (strict `ruff` + `mypy --check-untyped-defs` + PEP 561 `py.typed` + zero `DeprecationWarning`s).
