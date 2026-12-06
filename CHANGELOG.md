# Changelog

All notable changes. Format: Keep a Changelog. Versioning: SemVer.

## [2.1.0] — Pure-Sidecar Daily Adoption, MCP v2.1 & Visual Wiki

### Added
- **Pure-Sidecar Engines (zero mutation of golden KPIs or VCP digests)**:
  - **Tax & Cash Reserve Vault** `src/omni_one/packs/tax_cash_reserve.py`: deterministic sales tax escrow, quarterly income tax reserve, next IRS quarterly due date countdown, urgent restock reserve, dispute buffer, and Safe-to-Spend cash.
  - **Persistent Per-Shop Action Done-List** `src/omni_one/packs/action_checklist.py`: lock-free atomic JSON checklist tracking priority replies, urgent reorders, money leaks, and tax transfers across days with open vs retired dollar impact.
  - **Zero-CDN Morning Brief HTML Digest** `src/omni_one/packs/digest_html.py`: CSP-hardened, print-ready single-file HTML briefing with inline SVG Health Gauge, P&L-to-Safe-to-Spend Waterfall, SKU Quadrants, Tax Vault, copy-paste replies/PO, and VCP receipt.
  - **Zero-PII Selective-Disclosure Proof Certificates** `src/omni_one/packs/proof_card.py`: standalone offline-verifying HTML certificate cards with embedded pure-JS FIPS 180-4 SHA-256 fallback (works even on `file://` without Web Crypto).
  - **Debounced Folder Watcher** `src/omni_one/packs/watcher.py`: safe local folder change detector (`run_watch_once`, `watch_folder`) that ignores partial downloads/dotfiles/system roots and runs verified closes automatically.
  - **Safe MCP Config Installer** `src/omni_one/packs/mcp_install.py`: fail-closed, backup-protected atomic config installer/uninstaller for Claude Desktop, Claude Code, Cursor, and Windsurf (`--dry-run` and `print` supported).
  - **Lock-Free Latest Close Snapshots** `src/omni_one/infra/store.py`: `save_latest_close`, `load_latest_close`, `list_latest_shops`, `safe_shop_slug`.
- **MCP Server v2.1** `src/omni_one/mcp_server.py`:
  - Protocol version negotiation (`2024-11-05` default; `2025-03-26` echoed when requested).
  - **24 tools** (all with explicit rich `TOOL_SCHEMAS`): adds `prove_claim`, `tax_cash_reserve`, `morning_digest`, and `action_checklist`, plus `include_full_proof` on `seller_close`.
  - **MCP Resources** (`resources/list`, `resources/templates/list`, `resources/read`): 4 concrete `omni://` resources (`latest`, `checklist`, `tax-reserve`, `vcp/spec`) + 2 URI templates (`shop/{shop}/history`, `shop/{shop}/claim/{claim_id}`).
  - **MCP Prompts** (`prompts/list`, `prompts/get`): 4 prompts (`morning_close_briefing`, `draft_customer_replies`, `draft_supplier_po`, `audit_and_prove_claim`), each embedding the Zero-LLM-Arithmetic Grounding Rule.
- **CLI v2.1** `src/omni_one/cli.py`: `onboard`, `prove`, `digest`, `watch`, `checklist`, `done`, and `mcp [serve|install|uninstall|inspect]`.
- **REST API & Python SDK v2.1** `src/omni_one/api/ops.py` + `src/omni_one/client.py`: `POST /api/v1/seller/prove`, `GET`/`POST /api/v1/seller/digest.html`, `POST /api/v1/seller/tax-reserve`, `GET`/`POST /api/v1/seller/checklist` (preserving exact 20 Prometheus counters, 9 OpenAPI tags, and 12 closes), plus local + HTTP SDK parity (`prove_claim`, `tax_cash_reserve`, `morning_digest_html`, `checklist`).
- **Dual-Audience Visual Wiki & Offline Guide**: `docs/wiki/README.md` (7 illustrated guides + SVG diagrams), `web/guide/index.html`, and upgraded PWAs (`web/index.html`, `web/close/`, `web/accountant/`).

### Fixed
- `mcp_server.py`: preserved `po_draft` and full accounting payload in `tool_seller_close` so piping `seller_close` → `verify_close` passes `close_digest` verification; fixed `tempfile.mkdtemp` leak in `tool_auto`; isolated stdout→stderr during JSON-RPC dispatch in `serve_stdio()` and returned `-32700` Parse Error on invalid JSON.
- `api/ops.py` & `client.py`: fixed `tempfile.mkdtemp` leaks in `auto_close` / `auto()` via `TemporaryDirectory`.

## [2.0.0] — Verifiable Autonomous Close OS

### Added
- **Verifiable Close Protocol (VCP v1)** `src/omni_one/core/proof.py` + `docs/VERIFIABLE_CLOSE_PROTOCOL.md`: RFC-8785 JCS canonical JSON + RFC-6962 SHA-256 Merkle trees (`inputs_root`, `evidence_root`, `close_digest`, `chain_hash`), $O(\log N)$ selective-disclosure claim proofs (`prove_claim`/`verify_claim_disclosure`), full `verify_close_bundle(..., recompute=True)` audit, and bit-for-bit cross-language parity with pure-JS Web Crypto SHA-256 verification.
- **Unit Economics SKU P&L, Working-Capital Reorder Optimizer & Counterfactual Profit Simulator** `src/omni_one/packs/unit_economics.py`: universal supplier invoice COGS extraction (any SKU, `N x $P` and `N units @ $P`), per-SKU true contribution margin / GMROI / BCG quadrants (`STAR`, `STOCKOUT_EMERGENCY`, `MARGIN_BLEEDER`, `DEAD_STOCK`, `HEALTHY`), budget-constrained knapsack reorder optimizer (`optimize_reorders`), deterministic What-If simulator (`simulate_what_if`), ranked Profit Recovery Playbooks, 0–100 Operating Health Score, and `sku_pnl.csv` bundle export.
- **Unified 10-Channel Omnichannel Ingest & Automatic Payout Reconciliation** `src/omni_one/packs/omnichannel.py`: wires all 10 hardened channel connectors + WhatsApp/Email DM normalizers into `seller_os.py` & `seller_close.py`, prevents GMV double-counting when Stripe/PayPal/Square exports accompany marketplace orders, promotes processor-only shops cleanly, and surfaces unpaid orders + fee discrepancies as cited `money_leaks`.
- **Longitudinal Close Memory & Persistent Supplier Cost Catalog** `src/omni_one/packs/close_memory.py` + `src/omni_one/infra/store.py`: DuckDB + atomic JSON fallback tables (`close_history`, `supplier_cost_catalog`), unbroken longitudinal hash chain, cross-day COGS memory recall, `>=5%` supplier cost drift alerts, EWMA SKU velocity stats, Day-over-Day `what_changed` deltas, and `money_at_risk -> $0` clean-close streaks.
- **Full MCP JSON-RPC 2.0 (`2024-11-05`) Server** `src/omni_one/mcp_server.py`: standard `initialize`, `notifications/initialized`, `ping`, `tools/list` (20 tools with JSON Schema), `tools/call` + 100% backward-compatible legacy line protocol.
- **Zero-Retention Multipart Upload & v2 API/CLI/SDK**: `POST /api/v1/seller/close/upload` (ephemeral temp dir wiped before return), `POST /api/v1/seller/verify`, `POST /api/v1/seller/simulate`, `GET /api/v1/seller/history`, 20 Prometheus counters, CLI commands (`verify`, `simulate`, `history`, enhanced `close --budget --remember`), Python SDK methods (`verify_close`, `simulate_profit`, `close_history`).
- **Upgraded Zero-CDN PWAs**: `web/close/` adds real drag-and-drop multi-file upload, VCP Trust + Operating Health ribbon, and `SKU P&L`, `What-If`, and `VCP Proof` power tabs; `web/accountant/` adds a 100% offline Web Crypto SHA-256 VCP verifier (`verifyVcpOffline`).

### Fixed
- Deterministic sorted `rglob("*")` traversal in `src/omni_one/packs/_labs/micro_biz.py` (fixes Linux inode-order flake in `test_micro_close.py`).
- `GET /status` 500 (`HealthStatus.components.checks` was a list, model demands dicts): endpoint wraps checks as `{items, total, healthy}`; tolerant test hardened into strict 200 + dict-components regression test

### Fixed/CI
- CI `ci.yml`: new API probe job step (`/status` 200 + all 12 closes 200 + tools/tags/counters cross-checked against code), regen now fails on drift (`grep REGEN PASS`), CLI smoke covers `auto` + wave-2 closes, docker job probes `/status` + `/api/v1/auto/close`; `permissions: read` + `concurrency` cancel on both workflows; `seller-ci.yml` normalized to `python3`
- Makefile: new `make auto` (one-command router) + `make closes` (wave-2 smoke)

### Added (close-pack wave 2 + AUTO router)
- Returns Close `src/omni_one/packs/returns_close.py` + docs/RETURNS_CLOSE.md ($868.73 refunded, top leak wrong_item $359.02)
- Cash-Flow Close `src/omni_one/packs/cashflow_close.py` + docs/CASHFLOW_CLOSE.md ($4,948.69 net 7d, runway 50.3d)
- Reputation Close `src/omni_one/packs/reputation_close.py` + docs/REPUTATION_CLOSE.md (4.2★, reply queue, gripe themes)
- Forecast Close `src/omni_one/packs/forecast_close.py` + docs/FORECAST_CLOSE.md (safety stock, stockout dates, PO)
- Multi-Shop Rollup Close `src/omni_one/packs/rollup_close.py` + docs/ROLLUP_CLOSE.md (4 shops, $101,127 GMV, ranking)
- **AUTO router `src/omni_one/packs/auto_close.py` + docs/AUTO_CLOSE.md**: `omni-one auto --folder ./my_shop` sniffs files/pics/docs, runs the right closes with cited reasons, never hard-fails (demo fallback); no folder = demo showcase
- Wiring wave 2: CLI (6 commands), SDK (6 methods), API (6 endpoints), MCP (17 tools), Prometheus (17 counters)

### Added (close-pack wave: 5 new flagship closes, 1399 tests green)
- Pipeline Analyze Close `src/omni_one/packs/pipeline_close.py` + docs/PIPELINE_CLOSE.md (evidence + cost ledger + verdict, mock-LLM, $0)
- Vision Close `src/omni_one/packs/vision_close.py` + docs/VISION_CLOSE.md (photo→OCR + numbers + COGS + chart, offline)
- Micro-biz Close `src/omni_one/packs/micro_close.py` + docs/MICRO_CLOSE.md (taco-shop ritual: revenue, buys, win-backs, vendor SMS, locale)
- RevOps Close `src/omni_one/packs/revops_close.py` + docs/REVOPS_CLOSE.md (pipeline tiers, churn $ at risk, call sheet, top plays)
- Ops-loop Close `src/omni_one/packs/ops_close.py` + docs/OPS_CLOSE.md (foundry→ontology→workshop→AIP→audit, hash-verified)
- Wiring: CLI (`pipeline-close`, `vision-close`, `micro-close`, `revops-close`, `ops-close`), SDK (`pipeline_close`/`vision_close`/`micro_close`/`revops_close`/`ops_close`), API (`POST /api/v1/{pipeline,vision,micro,revenue,ops}/close`), MCP (11 tools), Prometheus (+5 counters)

### Added (scale push: ~100k LOC, 1350+ tests)
- Connectors universe `src/omni_one/connectors/` (10 channels + payouts reconcile, 58 fixtures, fee/refund/currency/date hardened)
- i18n `src/omni_one/i18n/` (EN/ES/ZH/FR/DE drafts + channel DM/review normalizers, 30 fixtures)
- Close PWA `web/close/` + Accountant PWA `web/accountant/` (offline, printable, 10 sample pairs) + `web/seller.html` Close banner
- SDKs: hand TS + Go (`sdks/ts`, `sdks/go`) + generated Python/TS/Go (`sdks/gen`, 18 routes, regen-checked, COMPATIBILITY matrix)
- Evals: `evals/` generator + runner + 6-shop corpus + 80-shop `corpus_big` + gate test; 9 notebooks
- Deploy: prod Dockerfile, K8s + dev/staging/prod overlays, Helm, Terraform, Grafana, backup/restore, cron, compose variants, devcontainer, Tiltfile, per-shop examples, load selftest (p95 469ms)
- Docs: handbook (routine/supplier/reply/accountant/incidents/thresholds/quick-ref) + full ES/ZH translations
- Tests: API contract matrix (3 files), multishop + persistence e2e, property/fuzz/contract, corpus gate, deploy validation — 1350+ green

### Added
- `omni-one` CLI (`demo`, `briefing`, `scenarios`, `serve`, `eval`, `doctor`, `export`) + `pip install -e .`
- Python SDK `omni_one.client.OmniOneClient` (briefing/scenarios/operations/vision/health, retry + file:line passthrough)
- MCP server `src/omni_one/mcp_server.py` (tools: seller_briefing, seller_scenarios, seller_operations, vision_analyze, pipeline_analyze) for Claude/Cursor
- Prometheus metrics: `GET /metrics` (briefings, scenarios, vision, pipeline counters) + `GET /api/v1/seller/export.csv`
- `Makefile` (install/demo/test/e2e/serve/docker/lint), `pre-commit`, full CI matrix, Dependabot, Docker ignore
- Community health: LICENSE (Apache-2.0), CONTRIBUTING, Code of Conduct, Security policy, PR/issue templates, CODEOWNERS, FUNDING
- `examples/` quickstart shops (demo + empty template), `docs/QUICKSTART.md`, `docs/API.md`, `docs/CLI.md`, `docs/DEPLOYMENT.md`, `docs/ROADMAP.md`
- Coverage + golden-KPI gates in CI

### Changed
- README rewritten for 60-second adoption: badges, quickstart, comparison, architecture, roadmap
- API OpenAPI tags extended (Seller OS, Vision, Verticals, Ops); versioned title

## [1.0.0] — 2026-04-16
- 4-layer pipeline + ontology suite + Seller OS 12 scenarios + vision OCR + audit chain
- 24 unit + 7 integration tests, E2E methodology loop, golden KPIs (GMV $274 / profit $169.09)
- Daily Close `locale` (en/es/zh/fr/de) end-to-end: pack → CLI `--locale` → SDK/API/MCP `locale` → Close PWA dropdown; numbers invariant, drafts localized
- Wave 3: Go generated client + gen contract suites (42 py / 86 ts / go httptest green),
  80-shop corpus_big + INDEX, notebooks 05–10, handbook 00/06–09 + ES/ZH mirrors,
  68 connector fixtures, 10 accountant sample pairs, k8s overlays, compose variants,
  devcontainer, Tiltfile, per-shop deploy examples, cron i18n + README
- Scale: ~100k LOC / 900+ files / 1350+ tests green (unit + integration + contracts)
