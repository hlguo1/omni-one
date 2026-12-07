# 07 — Complete CLI, HTTP API & Python/TypeScript SDK Reference (v3.1)

> **Copy-paste developer cheat sheet for every Omni-One v3.1 CLI command, FastAPI REST endpoint, modular Python SDK method (`src/omni_one/sdk/`), and zero-dependency TypeScript SDK (`@omni-one/sdk-ts` v3.1.0, 29 typed endpoints).**

See also the deep-dive references: [`docs/CLI.md`](../CLI.md) · [`docs/API.md`](../API.md) · [`docs/BENCHMARKS.md`](../BENCHMARKS.md) · [`sdks/ts/README.md`](../../sdks/ts/README.md).

---

## 1. CLI Quick-Reference (`omni-one`)

Run via `omni-one ...` (after `pip install -e .`) or `PYTHONPATH=src python3 -m omni_one.cli ...` (`6.6 ms` cold facade import via `src/omni_one/cli_commands/`, [ADR-0008](../adr/0008-modular-cli-and-mcp-facades.md)).

### A. Core Daily Ritual, CFO & Financial Defense Commands

| Command | Copy-Paste Example | What It Produces |
|---|---|---|
| **`onboard`** | `omni-one onboard --demo --non-interactive` | 60-sec workspace setup, first verified close, `morning_brief.html` & checklist sync |
| **`cfo`** | `omni-one cfo --demo --verify --html-out ./cfo_brief.html` | 10-engine Autonomous CFO Brief (`$6,526.90/30d`, `cfo_brief_merkle_root`, 8/8 verify, strict-CSP HTML) |
| **`ad-roas`** | `omni-one ad-roas --demo --margin 55 --target-profit 15` | 6-channel POAS & Stop-Loss (`1.82x` B/E ROAS, `$970.00` zero-sum shift → `+$13,585.24/30d`) |
| **`subscriptions`** *(v3.1)* | `omni-one subscriptions --demo --markdown` | Exact-cent MRR/ARR waterfall (`mrr_conservation_verified`), NRR/GRR, Quick Ratio & churn audit |
| **`nexus`** *(v3.1)* | `omni-one nexus --demo --markdown` | US 50-state + DC post-*Wayfair* economic sales-tax nexus monitor (`sales_conservation_verified`) |
| **`close`** | `omni-one close --demo --out ./close_today --remember --budget 60` | Full Daily Close (`close.json`, `close.csv`, `sku_pnl.csv`, `reorder.csv`, `replies.txt`, `po.txt`, `proof.json`, `morning_brief.html`) |
| **`landed-cost`** | `omni-one landed-cost --demo --basis value` | Hamilton exact landed cost (`0c` residual, `1,413 bps` illusion, `+10%/+25%/+50%` tariff shield) |
| **`dead-stock`** | `omni-one dead-stock --demo --carrying-pct 2.0` | Exact-cent inventory aging (`$7,204` trapped, `$144.08/mo` bleed) & 5-tier cash-positive liquidation ladder |
| **`tax-season`** | `omni-one tax-season --demo --csv ./schedule_c_2026.csv` | IRS 1099-K Box 1a (`$104,832.97`) → Schedule C Line 31 (`$42,886.00`), saves `$24,296.89`, 4× Form 1040-ES |
| **`pricing`** | `omni-one pricing --demo --target-margin 55 --elasticity -1.35` | Exact `Decimal` break-even/floor/target prices, Lerner charm prices (`+$259.15/yr`) & 2/3-pack bundles |
| **`runway`** | `omni-one runway --demo --terms NET15 --horizon 30` | 30/60/90d exact-cent working-capital runway (`-$173.40` `NET0` → `+$761.00` `NET15`, `+$934.40` lift) |
| **`cohorts`** | `omni-one cohorts --demo --cac 18.0` | Zero-PII SHA-256 (`cust_<12-hex>`) retention cohorts, 6 RFM segments, `4.48x` LTV:CAC & win-back queue |
| **`fee-audit`** | `omni-one fee-audit --demo --tickets` | 8-channel fee overcharge audit (`$882/30d` · `$10,731/yr`) + copy-paste Platform Fee Dispute Tickets |
| **`portfolio`** | `omni-one portfolio --demo --base USD --verify` | Multi-shop 12-currency rollup, symmetric eliminations, `portfolio_merkle_root` (10/10 verify) & GL |
| **`sentinel`** | `omni-one sentinel --demo` | Robust Median/MAD, Tukey IQR & OLS margin-drift sentinel across 6 detectors + VCP chain audit |
| **`notify`** | `omni-one notify --demo --channel slack\|discord\|teams\|email` | Zero-network Slack Block Kit, Discord Embed, MS Teams Adaptive Card v1.4 & Email Digest payloads |
| **`audit-packet`** | `omni-one audit-packet --demo --out ./pkt --zip ./pkt.zip` | 13-file CPA/SBA packet + bit-for-bit reproducible `.zip` + zero-dependency standalone `verify.py` |
| **`fx`** | `omni-one fx --demo --base EUR --components gmv=EUR,cogs=CNY` | 12-currency exact `Decimal` FX (incl. 0-decimal `JPY`), `0` minor residual & 5-point shock matrix |
| **`ledger`** | `omni-one ledger --demo --format qbo\|xero\|beancount` | Penny-exact balanced Double-Entry GL (`$380.47 = $380.47`, 9-account COA, VCP-anchored) |
| **`diff`** | `omni-one diff --demo --format markdown` | Cryptographic Close Diff (`+$84.66` / `-172 bps`, `$0.00` residual, VCP `CHAIN_INTACT`) |
| **`prove`** | `omni-one prove ./close_today --claim kpi:true_profit --out ./cert` | Zero-PII `O(log N)` selective-disclosure Merkle cert (JSON + offline HTML card; `--verify` supported) |
| **`verify`** | `omni-one verify ./close_today --folder /tmp/my_shop --recompute` | Full VCP v1 SHA-256 Merkle, `[file:line]` citation & bit-for-bit deterministic recompute audit |
| **`digest`** | `omni-one digest --demo --out ./morning_brief.html --income-tax 25` | Zero-CDN strict-CSP Morning Brief HTML + Safe-to-Spend Tax & Restock Vault |
| **`simulate`** | `omni-one simulate --demo --price-lift 5 --cogs-cut 10 --budget 60` | Counterfactual What-If profit simulator & bounded knapsack reorder optimizer |
| **`history`** | `omni-one history --shop "our shop" --limit 30` | Longitudinal close journal, hash-chain continuity, `$0`-risk streak & supplier cost catalog |
| **`watch`** | `omni-one watch --folder ./data/inbox --out ./closes --remember` | Debounced inbox auto-close watcher (skips partial downloads & unchanged folders) |
| **`checklist` / `done`** | `omni-one checklist list` · `omni-one done <item_id> --note "Sent"` | Lock-free persistent Done-List across days (zero re-nagging) |
| **`auto`** | `omni-one auto --folder /tmp/my_shop --out ./auto_today` | Auto-sniff messy shop folder and run all matching domain closes with cited reasons |

### B. MCP, Shell Completions, Diagnostics & Server Commands

| Command | Copy-Paste Example | Purpose |
|---|---|---|
| **`mcp inspect`** | `omni-one mcp inspect` | 8/8 in-process JSON-RPC 2.0 self-test (`42` tools · `19` concrete resources · `2` templates · `4` prompts) |
| **`mcp install` / `uninstall`** | `omni-one mcp install --client claude --dry-run` | Fail-closed config installer/uninstaller (`claude`, `claude-code`, `cursor`, `windsurf`, `print`) |
| **`mcp serve`** | `omni-one mcp serve` | Run modular stdio MCP JSON-RPC 2.0 v3.1 server (`src/omni_one/mcp/`) |
| **`completion`** | `eval "$(omni-one completion zsh)"` (`bash\|zsh\|fish`) | Dynamic zero-dependency shell completions introspecting the live Typer app graph |
| **`version --json`** | `omni-one version --json` | Machine-readable Omni-One version, MCP protocol & sidecar schema metadata |
| **`doctor --json`** | `omni-one doctor --json` | Machine-readable Python, Tesseract OCR, DuckDB & pipeline smoke diagnostics |
| **`serve`** | `omni-one serve --port 5003` | Start FastAPI server (`/api/docs`) + zero-CDN PWAs (`/`, `/close/`, `/accountant/`, `/showcase/`) |
| **`demo` / `briefing` / `scenarios`** | `omni-one scenarios --demo` · `omni-one operations` · `omni-one export --demo --out b.csv` · `omni-one evaluate --n 500` | Single-step Seller OS briefing, 12 scenario detectors, methodology loop & 500-record bypass benchmark |

### C. All 12 Domain Closes

```bash
omni-one close --demo --out ./close_today               # 1. Seller Daily Close (hero)
omni-one auto --out ./auto_today                        # 2. Auto-Sniff Multi-Close
omni-one pipeline-close --out ./pipeline_close          # 3. 4-Layer Pipeline Evidence Close
omni-one vision-close --out ./vision_close              # 4. Vision OCR Receipt/Invoice Close
omni-one micro-close --out ./micro_close --locale en    # 5. Micro-Biz (Food/Local Shop) Close
omni-one revops-close --n 20 --out ./revops_close       # 6. RevOps Pipeline Close
omni-one ops-close --out ./ops_close                    # 7. Methodology Audit Loop Close
omni-one returns-close --out ./returns_close            # 8. Returns & Refund Leak Close
omni-one cashflow-close --out ./cashflow_close          # 9. Cashflow & Runway Close
omni-one reputation-close --out ./reputation_close      # 10. Reviews & Reputation Close
omni-one forecast-close --out ./forecast_close          # 11. Stockout & Safety-Stock Forecast
omni-one rollup-close --out ./rollup_close              # 12. Multi-Shop Portfolio Rollup
```

---

## 2. REST API Matrix (`omni-one serve --port 5003`)

Interactive OpenAPI docs live at `/api/docs`. Routes are modularized under `src/omni_one/api/routes/{meta,seller_sidecars,domain_closes}.py` behind the 65-LOC `src/omni_one/api/ops.py` facade ([ADR-0009](../adr/0009-triple-facade-api-modularization.md)).

### A. Seller OS & Pure-Sidecar Endpoints (`/api/v1/seller/*`)

| Method & Route | Purpose |
|---|---|
| `POST /api/v1/seller/close` | Full Daily Close bundle (`demo`, `folder`, `shop`, `locale`, `cash_budget_usd`, `remember`, `include_full_proof`) |
| `POST /api/v1/seller/close/upload` | Zero-retention multipart upload close (CSVs, DMs, invoice photos; temp dir wiped before return) |
| `GET /api/v1/seller/close.csv` · `GET /api/v1/seller/export.csv` | Accountant-ready `close.csv` / briefing CSV downloads |
| `POST /api/v1/seller/cfo` | **Autonomous CFO Brief Orchestrator** (10 engines, `cfo_brief_merkle_root`, 8/8 verify, `cfo_brief.html`) |
| `POST /api/v1/seller/ad-roas` | **Ad-Spend POAS & Stop-Loss Reallocator** (`1.82x` B/E ROAS, Hamilton zero-sum reallocation) |
| **`POST /api/v1/seller/subscriptions`** *(v3.1)* | **Subscription MRR/ARR Waterfall & NRR/GRR** (`mrr_conservation_verified`, Quick Ratio, churn audit) |
| **`POST /api/v1/seller/nexus`** *(v3.1)* | **US 50-State Economic Sales-Tax Nexus Monitor** (*Wayfair* thresholds, `sales_conservation_verified`) |
| `POST /api/v1/seller/landed-cost` | **Landed-Cost & Customs/Tariff Shield** (Hamilton 0¢ apportionment, 8 HTS tariffs, shock stress tests) |
| `POST /api/v1/seller/dead-stock` | **Dead-Stock & Liquidation Markdown Planner** (5 aging classes, carry bleed, `ROUND_CEILING` ladder) |
| `POST /api/v1/seller/tax-season` | **IRS 1099-K ↔ Schedule C & 4-Quarter 1040-ES** (`residual_cents == 0`, CP2000 audit, CPA CSV) |
| `POST /api/v1/seller/pricing` | **SKU Pricing & Bundle Optimizer** (break-even/floor/target prices, Lerner charm prices, 2/3-packs) |
| `POST /api/v1/seller/runway` | **Working-Capital Cash Runway** (30/60/90d exact-cent ledger, 8-channel payout lags, 4 supplier terms) |
| `POST /api/v1/seller/cohorts` | **Privacy-Safe Cohorts & RFM/LTV** (zero-PII SHA-256 `cust_<12-hex>`, 6 RFM segments, win-back queue) |
| `POST /api/v1/seller/fee-audit` | **8-Channel Fee Schedule Auditor** (exact-cent overcharges, root-cause tags & dispute tickets) |
| `POST /api/v1/seller/portfolio` | **Multi-Shop Cross-Border Portfolio** (12 currencies, symmetric eliminations, `portfolio_merkle_root`) |
| `POST /api/v1/seller/sentinel` | **Margin Sentinel Drift Engine** (Median/MAD, Tukey IQR, OLS across 6 detectors + VCP chain) |
| `POST /api/v1/seller/notify` | **Zero-Network Notification Digests** (`slack`, `discord`, `teams`, `email` — XSS/mrkdwn escaped) |
| `POST /api/v1/seller/audit-packet` | **13-File Self-Verifying Audit Packet** (`format: "json"` manifest or reproducible binary `application/zip`) |
| `POST /api/v1/seller/fx` | **12-Currency Exact `Decimal` FX Normalizer** (incl. 0-decimal `JPY`, component overrides, 5-pt shocks) |
| `POST /api/v1/seller/ledger` | **Balanced Double-Entry General Ledger** (`json`, `qbo`, `xero`, `beancount`, VCP-anchored) |
| `POST /api/v1/seller/diff` | **Cryptographic Close Diff** (exact Profit Variance Bridge, SKU movers, VCP `CHAIN_INTACT`) |
| `POST /api/v1/seller/verify` | **VCP v1 Cryptographic Verifier** (Merkle roots, `close_digest`, citations, `recompute`) |
| `POST /api/v1/seller/prove` | **Zero-PII Selective-Disclosure Proof** (`format: "json"|"html"` or `list_claims`) |
| `GET` / `POST /api/v1/seller/digest.html` | **Morning Brief HTML Digest** (zero-CDN, strict CSP, inline SVG gauge & waterfall) |
| `POST /api/v1/seller/tax-reserve` | **Tax & Cash Reserve Vault** (sales/income tax escrow, IRS dates, restock reserve, Safe-to-Spend) |
| `GET` / `POST /api/v1/seller/checklist` | **Persistent Action Done-List** (`list`, `sync_from_close`, `mark_done`, `mark_open`, `clear`) |
| `POST /api/v1/seller/simulate` | **Counterfactual What-If Simulator** & working-capital reorder knapsack |
| `GET /api/v1/seller/history` | **Longitudinal Close Memory** (`?shop=...&limit=30`, hash chain, streak, supplier cost catalog) |
| `POST /api/v1/seller/briefing` · `operations` · `photo` | Seller OS briefing, full methodology loop & single invoice photo Tesseract OCR |
| `GET /api/v1/seller/scenarios` · `POST /api/v1/seller/scenarios/run` | 12-scenario registry & ranked idempotent Workshop decisions |

### B. All 12 Domain Closes, Pipeline, Health, OpenAPI Meta & Admin

| Method & Route | Purpose |
|---|---|
| `POST /api/v1/{seller,pipeline,vision,micro,revenue,ops,returns,cashflow,reputation,forecast,rollup,auto}/close` | All **12 domain close bundles** + AUTO folder sniffer |
| `POST /api/v1/analyze` · `POST /api/v1/synthesize` | Raw 4-layer deterministic pipeline / gated LLM synthesis |
| `POST /api/v1/vision/analyze` · `GET /api/v1/vision/demo` | Offline Tesseract OCR + OpenCV chart extraction |
| `POST /api/v1/micro/briefing` · `POST /api/v1/revenue/health` | Micro-biz briefing & RevOps pipeline health scoring |
| `GET /health` · `/readiness` · `/status` · `/ping` | Liveness & readiness probes |
| `GET /metrics` · `GET /api/v1/metrics` · `GET /api/v1/models` | 20 Prometheus counters, eval telemetry & model catalog |
| `GET /api/v1/openapi-tags` | Integrator catalog (`9` tags, `12` closes, MCP v3.1 `42` tools / `21` URIs / `4` prompts metadata) |
| `GET /api/v1/admin/services` · `POST /api/v1/admin/clear-cache` | Admin routes (require `X-API-Key` or `Bearer` token; fail closed) |

---

## 3. Modular Python SDK (`OmniOneClient` via `src/omni_one/sdk/`)

`src/omni_one/client.py` (52-LOC facade, `6.0 ms` cold import, PEP 561 `py.typed`, `0 # type: ignore` — [ADR-0011](../adr/0011-quad-facade-sdk-and-cfo-orchestration.md)) delegates cleanly to `src/omni_one/sdk/{transport,core_closes,finance_sidecars,ops_sidecars}.py`. The **exact same methods** execute **in-process with zero server** (`OmniOneClient.local()`) or against a live HTTP API (`OmniOneClient("http://127.0.0.1:5003")`):

```python
from omni_one.client import OmniOneClient

# 1. Zero-server local client ($0, offline)
client = OmniOneClient.local()
close = client.close(demo=True, shop="Maya's Handmade")
assert close["kpis"]["true_profit"] == 169.09

# 2. 10-Engine Autonomous CFO Brief + Ad-Spend POAS Stop-Loss
cfo = client.cfo_brief(demo=True, verify=True, include_html=False)
assert cfo["impact_conservation_verified"] is True

ads = client.analyze_ad_roas(demo=True, contribution_margin_pct=55.0)
assert ads["budget_conservation_verified"] is True

# 3. Landed-Cost Hamilton Shield & IRS 1099-K Schedule C Bridge
landed = client.compute_landed_costs(demo=True, allocation_basis="value")
assert landed["apportionment_verified"] is True

tax = client.reconcile_tax_season(demo=True, tax_year=2026)
assert tax["reconciliation_verified"] is True

# 4. Balanced Double-Entry GL & Self-Verifying 13-File Audit Packet
ledger = client.accounting_ledger(demo=True)
assert ledger["balanced"] is True

# 5. Live HTTP client (identical method signatures!)
remote = OmniOneClient("http://127.0.0.1:5003", api_key=None)
assert remote.health()["status"] == "alive"
```

---

## 4. Zero-Dependency TypeScript SDK (`@omni-one/sdk-ts` v3.1.0 — 29 Endpoints)

[`@omni-one/sdk-ts`](../../sdks/ts/README.md) (`sdks/ts/`) is a **fetch-only, zero-runtime-dependency** typed client for Node 18+ and modern browsers covering **29 typed REST endpoints** (expanding v3.0's 27 endpoints with `analyzeSubscriptions()` and `auditNexus()`):

```ts
import { OmniOneClient } from "@omni-one/sdk-ts";

const client = new OmniOneClient({ baseUrl: "http://127.0.0.1:5003" });

const close = await client.close({ demo: true });
const cfo = await client.cfoBrief({ demo: true, verify: true });
const ads = await client.analyzeAdRoas({ demo: true, contribution_margin_pct: 55 });
const subs = await client.analyzeSubscriptions({ demo: true });
const nexus = await client.auditNexus({ demo: true });
const { bytes, merkleRoot } = await client.auditPacketZip({ demo: true });

console.log(
  close.kpis.true_profit,
  cfo.total_30d_impact_usd,
  ads.projected_30d_profit_lift_usd,
  subs.ending_mrr_usd,
  nexus.total_estimated_exposure_usd,
  merkleRoot,
);
```

### Full Cross-Surface Parity Matrix (REST ↔ Python SDK ↔ TypeScript SDK v3.1.0)

| # | Capability / Engine | REST Endpoint | Python SDK (`OmniOneClient`) | TypeScript SDK (`@omni-one/sdk-ts` v3.1.0) |
|---|---|---|---|---|
| 1 | Health Probe | `GET /health` | `.health()` | `.health()` |
| 2 | Daily Close | `POST /api/v1/seller/close` | `.close(...)` | `.close(...)` |
| 3 | Daily Close CSV | `GET /api/v1/seller/close.csv` | `.export_csv(...)` | `.closeCSV(...)` / `.exportCSV(...)` |
| 4 | Seller Briefing | `POST /api/v1/seller/briefing` | `.briefing_demo()` / `.briefing_folder(...)` | `.briefingDemo()` / `.briefingFolder(...)` |
| 5 | 12 Scenarios | `POST /api/v1/seller/scenarios/run` | `.scenarios_run(...)` | `.scenariosRun(...)` |
| 6 | Full Methodology Loop | `POST /api/v1/seller/operations` | `.operations(...)` | `.operations(...)` |
| 7 | Raw 4-Layer Pipeline | `POST /api/v1/analyze` | `.analyze(...)` | `.analyze(...)` |
| 8 | VCP Cryptographic Verify | `POST /api/v1/seller/verify` | `.verify_close(...)` | `.verifyClose(...)` |
| 9 | Selective-Disclosure Proof | `POST /api/v1/seller/prove` | `.prove_claim(...)` | `.proveClaim(...)` |
| 10 | What-If Profit Simulator | `POST /api/v1/seller/simulate` | `.simulate_profit(...)` | `.simulateProfit(...)` |
| 11 | Close History & Chain | `GET /api/v1/seller/history` | `.close_history(...)` | `.closeHistory(...)` |
| 12 | Tax & Cash Reserve Vault | `POST /api/v1/seller/tax-reserve` | `.tax_cash_reserve(...)` | `.taxCashReserve(...)` |
| 13 | Double-Entry GL | `POST /api/v1/seller/ledger` | `.accounting_ledger(...)` | `.accountingLedger(...)` |
| 14 | Cryptographic Close Diff | `POST /api/v1/seller/diff` | `.diff_closes(...)` | `.diffCloses(...)` |
| 15 | 13-File Audit Packet (JSON/ZIP) | `POST /api/v1/seller/audit-packet` | `.audit_packet(...)` / `.verify_audit_packet(...)` | `.auditPacket(...)` / `.auditPacketZip(...)` |
| 16 | 12-Currency Exact FX | `POST /api/v1/seller/fx` | `.fx_normalize(...)` | `.fxNormalize(...)` |
| 17 | Margin Sentinel (MAD/IQR/OLS) | `POST /api/v1/seller/sentinel` | `.margin_sentinel(...)` | `.marginSentinel(...)` |
| 18 | Zero-Network Notifications | `POST /api/v1/seller/notify` | `.notify_payload(...)` | `.notifyPayload(...)` |
| 19 | 8-Channel Fee Auditor | `POST /api/v1/seller/fee-audit` | `.fee_audit(...)` | `.auditFees(...)` |
| 20 | Multi-Shop Portfolio Rollup | `POST /api/v1/seller/portfolio` | `.consolidate_portfolio(...)` | `.consolidatePortfolio(...)` |
| 21 | Working-Capital Cash Runway | `POST /api/v1/seller/runway` | `.simulate_cash_runway(...)` | `.simulateCashRunway(...)` |
| 22 | Privacy-Safe Cohorts & LTV | `POST /api/v1/seller/cohorts` | `.analyze_cohorts(...)` | `.analyzeCohorts(...)` |
| 23 | IRS 1099-K ↔ Schedule C | `POST /api/v1/seller/tax-season` | `.reconcile_tax_season(...)` | `.reconcileTaxSeason(...)` |
| 24 | SKU Pricing & Bundles | `POST /api/v1/seller/pricing` | `.optimize_pricing(...)` | `.optimizePricing(...)` |
| 25 | Landed-Cost & Tariff Shield | `POST /api/v1/seller/landed-cost` | `.compute_landed_costs(...)` | `.computeLandedCosts(...)` |
| 26 | Dead-Stock & Liquidation | `POST /api/v1/seller/dead-stock` | `.analyze_dead_stock(...)` | `.analyzeDeadStock(...)` |
| 27 | Ad-Spend POAS & Stop-Loss | `POST /api/v1/seller/ad-roas` | `.analyze_ad_roas(...)` | `.analyzeAdRoas(...)` |
| 28 | Autonomous CFO Brief | `POST /api/v1/seller/cfo` | `.cfo_brief(...)` | `.cfoBrief(...)` |
| 29a | **Subscription MRR & Dunning** *(v3.1)* | `POST /api/v1/seller/subscriptions` | `src/omni_one/sdk/ops_sidecars.py` (local + HTTP) | `.analyzeSubscriptions(...)` |
| 29b | **51-Jurisdiction US Nexus** *(v3.1)* | `POST /api/v1/seller/nexus` | `src/omni_one/sdk/ops_sidecars.py` (local + HTTP) | `.auditNexus(...)` |

*(Python `OmniOneClient` also provides local + HTTP helpers for `.morning_digest_html()`, `.checklist()`, and all 11 additional domain closes: `.auto()`, `.pipeline_close()`, `.vision_close()`, `.micro_close()`, `.revops_close()`, `.ops_close()`, `.returns_close()`, `.cashflow_close()`, `.reputation_close()`, `.forecast_close()`, and `.rollup_close()`.)*

---

## 5. 30-Second Quick Fixes & Local Verification

| Issue | Instant Fix |
|---|---|
| **`omni-one: command not found`** | Activate your virtualenv or run `pip install -e .` (or prefix with `PYTHONPATH=src python3 -m omni_one.cli`). |
| **`Folder not allowed` on `--folder` / API** | Move your shop folder inside `./data/inbox/` or `/tmp/my_shop/`, or export `ALLOWED_ROOT=/path/to/root`. |
| **Verify MCP handshake before opening IDE** | Run `omni-one mcp inspect` (8/8 checks) and `omni-one doctor --json`. |
| **Invoice photo OCR skipped** | Install free local Tesseract: `brew install tesseract` (macOS) or `sudo apt-get install tesseract-ocr` (Ubuntu/Debian). |
| **Browser verifier on `file://` Safari/Firefox** | Works automatically! [`web/accountant/index.html`](../../web/accountant/index.html) falls back to its built-in Pure-JS FIPS 180-4 SHA-256 engine. |
| **Verify tests, lint, types & doc links locally** | Run `make test`, `make lint`, `make typecheck`, and `python3 scripts/check_docs_links.py`. |

---

← [06 — Systems Architecture, Quad-Facade Design & Pure Sidecars](./06-architecture-and-sidecars.md) | [Back to Wiki Hub](./README.md)
