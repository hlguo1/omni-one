# Omni-One — the 5-minute Daily Close for sellers (free, offline, cited)

![ci](https://github.com/garyguo123456789/omni-one/actions/workflows/ci/badge.svg)
![license](https://img.shields.io/badge/license-Apache--2.0-blue)
![python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-green)
![cost](https://img.shields.io/badge/cost-%240%20default-brightgreen)
![tests](https://img.shields.io/badge/tests-1350%2B%20passing-success)

**Live demo:** https://omni-one-dw5t.onrender.com/ — free Render instance; may sleep when idle and resets data on restart. Do not upload real shop data.

> **New to Omni-One? Start here:**
> - **Visual Wiki Portal (3 tracks — Shop Owner · CPA/Lender · Developer/MCP):** [`docs/wiki/README.md`](docs/wiki/README.md)
> - **Flagship Interactive Showcase (Live SHA-256 Proof Lab, Safe-to-Spend Studio & Codebase Atlas):** [`web/index.html`](web/index.html) (`/showcase/` on `omni-one serve`) · [`web/guide/index.html`](web/guide/index.html)

**Sellers don't live in dashboards. They close the day.** Omni-One's **Daily Close** answers the 6
questions a 1–5 person Shopify/Etsy/Amazon shop asks every morning — in one command, offline, $0:

> Did I actually make money? How much cash is **Safe to Spend** after taxes & restocks? What stocks out TODAY?
> Who is angry RIGHT NOW? Where is money leaking? What cryptographic proof do I hand my accountant or lender?
> → `close.json + close.csv + sku_pnl.csv + reorder.csv + replies.txt + po.txt + proof.json + morning_brief.html`

```bash
git clone https://github.com/garyguo123456789/omni-one.git && cd omni-one
pip install -r requirements-seller.txt && pip install -e .
omni-one onboard --demo --non-interactive           # 60s workspace + verified close + Morning Brief HTML + checklist
omni-one close --demo --out ./close_today           # profit $169.09 · $102.75 at risk · Tote ORDER TODAY
omni-one mcp install --client claude                # 1-command Claude/Cursor/Windsurf MCP setup (24 tools · 6 resources · 4 prompts)
```

Your shop: drop the mess in a folder (any headers, DMs, invoice photos), no renaming, no integration:

```bash
mkdir -p /tmp/my_shop
cp ~/Downloads/*orders*.csv ~/Downloads/inventory.csv ~/Downloads/*dm*.txt /tmp/my_shop/
omni-one close --folder /tmp/my_shop --out ./close_2026-10-11 --shop "Maya's Handmade" --remember
omni-one watch --folder /tmp/my_shop --out ./closes --shop "Maya's Handmade"  # auto-close on new exports
```

Demo headline: `Profit $169.09 (61.7%) · $102.75 at risk in 3 angry messages · 1 reorder TODAY · 0 leaks`.
Every dollar cites `file:line` (e.g. `[inventory.csv:2] Tote on_hand=2`). See [`docs/DAILY_CLOSE.md`](docs/DAILY_CLOSE.md) and [`docs/wiki/README.md`](docs/wiki/README.md).

---

## Why shops use it daily (not another dashboard)

| Pain (real money) | Daily Close v2.1 gives you | Artifact / Command |
|---|---|---|
| "GMV is vanity" | True profit GMV−fees−ship−COGS ($169.09 on $274 demo) | `close.csv` + `sku_pnl.csv` |
| April tax shock / cash squeeze | **Tax & Cash Reserve Vault**: Sales Tax Escrow + Income Tax + Restock Reserve → **Safe to Spend** | `morning_brief.html` · `POST /api/v1/seller/tax-reserve` |
| Stockout kills tomorrow | Reorder sheet: velocity→days_left→qty_14d + budget-capped knapsack + supplier PO email | `reorder.csv` + `po.txt` |
| Slow reply → refund/1-star | Reply queue with copy-paste drafts (name, issue, order cite, 2h promise) + **Done-List** | `replies.txt` · `omni-one done <id>` |
| Lender / landlord asks for proof | **Zero-PII Proof Certificate Card**: prove `kpi:true_profit` offline via RFC-6962 Merkle path | `omni-one prove --demo` · `web/accountant/` |
| Fees/shipping quietly eat margin | Leaks with $: fee creep, shipping loss, payout gaps, `>=5%` supplier cost drift | `close.csv` · `omni-one history` |

Day 1: one refund saved pays for the year (it's $0). Day 7: velocity learned, POs one-click, Done-List tracks completed impact.
Day 30: `money_at_risk → $0` streak. Principles: **$0 default, offline-first, cited numbers,
zero LLM arithmetic, laptop-private data.**

## Engine underneath (deterministic-first)

```
messy folder → [Foundry: versioned datasets, expectations gate, DuckDB $0]
  → [Ontology: typed twin Product/Order/Shipment, history, approvals, markings]
  → [4-layer pipeline: <1ms ingest → <10ms stats → <100ms ML → gated LLM + evidence/cost ledger, 98.8% bypass]
  → [12 scenarios: STOCKOUT…LISTING_GAP, stable IDs, idempotent]
  → [Workshop: queue FROM ontology only] → [AIP: grounded check, eval 2/2]
  → [Governance: hash-chained audit, verify()] → DAILY CLOSE + VCP v1 Proof + Pure Sidecars
```

- **Pipeline** `src/omni_one/core/data_processing_pipeline.py` (+ `layer_1/2/3`, `types.py`, `proof.py` VCP v1)
- **Suite** `src/omni_one/engine/`: `foundry.py` `ontology.py` `workshop.py` `aip.py` `governance.py` `apollo.py`
- **Vision** `src/omni_one/core/vision.py`: Tesseract + OpenCV + Matplotlib ($0, offline, photo→text+chart)
- **Seller packs** `src/omni_one/packs/`: `seller_os.py`, `seller_scenarios.py` (12), `seller_close.py`, `unit_economics.py`, `omnichannel.py`, `close_memory.py`
- **v2.1 Pure Sidecars** `src/omni_one/packs/`: `tax_cash_reserve.py`, `action_checklist.py`, `digest_html.py`, `proof_card.py`, `watcher.py`, `mcp_install.py`

## Use it your way

```bash
omni-one onboard --demo --non-interactive  # 60s workspace + verified close + checklist + HTML brief
omni-one prove --demo --out ./profit_cert  # zero-PII selective-disclosure JSON + offline HTML cert
omni-one digest --demo --out ./brief.html  # zero-CDN Morning Brief HTML with inline SVG charts
omni-one checklist list && omni-one done <id>  # track completed daily actions across days
omni-one watch --folder /tmp/my_shop --out ./closes --once  # debounced folder auto-close
omni-one mcp install --client claude && omni-one mcp inspect  # 1-command AI copilot wiring
omni-one serve --port 5003 &               # API at /api/docs + PWAs at /
```

| Endpoint | Purpose |
|---|---|
| `POST /api/v1/seller/close {"demo":true}` | Daily Close bundle (SKU P&L, Health Score, Playbooks & VCP Proof) |
| `POST /api/v1/seller/close/upload` (multipart) | **Zero-retention browser upload close** (drop CSVs/DMs/invoice photos; temp dir wiped before return) |
| `POST /api/v1/seller/verify` | **VCP v1 cryptographic verifier** (SHA-256 Merkle roots, digest, citations, recompute parity) |
| `POST /api/v1/seller/prove` | **Zero-PII selective-disclosure proof** (`format: "json"` or offline-verifying `"html"` certificate card, or `list_claims`) |
| `GET` / `POST /api/v1/seller/digest.html` | **Morning Brief HTML Digest** (zero-CDN, CSP-hardened, inline SVG Health Gauge + P&L Waterfall + Tax Vault) |
| `POST /api/v1/seller/tax-reserve` | **Tax & Cash Reserve Vault** (sales/income tax escrow, next IRS due date, restock reserve, Safe-to-Spend) |
| `GET` / `POST /api/v1/seller/checklist` | **Persistent Action Done-List** (`list`, `sync_from_close`, `mark_done`, `mark_open`, `clear`) |
| `POST /api/v1/seller/simulate` | **Counterfactual What-If profit simulator** + working-capital knapsack reorder optimizer |
| `GET /api/v1/seller/history?shop=...` | **Longitudinal Close Memory** (hash chain, clean-close streak, margin trend, supplier cost catalog) |
| `GET /api/v1/seller/close.csv?demo=true` | accountant CSV download |
| `POST /api/v1/{pipeline,vision,micro,revenue,ops,returns,cashflow,reputation,forecast,rollup,auto}/close` | all 11 additional closes + AUTO folder router |
| `POST /api/v1/seller/briefing` / `operations` / `scenarios/run` / `photo` | briefing / full loop / 12 decisions / invoice photo OCR |
| `POST /api/v1/analyze {"records":[...]}` | raw 4-layer pipeline |
| `GET /metrics` | Prometheus counters (20 stable counters) |
| MCP `omni-one mcp serve` (`python3 -m omni_one.mcp_server`) | **MCP JSON-RPC 2.0 v2.1** (`2024-11-05` + `2025-03-26`) · **24 tools** + **6 resources** (4 concrete + 2 templates) + **4 grounded prompts** |

### What's new in v2.1 — Zero-Friction Daily Adoption & Pure Sidecars

- **60-Second Onboarding & Workspace Config** (`omni-one onboard`): non-interactive safe setup creating `omni_workspace.json`, running your first remembered close + `morning_brief.html` + VCP `recompute=True` verification + Action Checklist sync.
- **Tax & Cash Reserve Vault** (`src/omni_one/packs/tax_cash_reserve.py`): deterministic sales tax escrow, quarterly income tax reserve, next IRS quarterly due date countdown, urgent restock reserve, dispute buffer, and **Safe-to-Spend** cash.
- **Zero-PII Selective-Disclosure Proof Certificates** (`src/omni_one/packs/proof_card.py`, `omni-one prove`): share a single verified KPI (e.g. `kpi:true_profit`) as a standalone HTML certificate card with an embedded pure-JS FIPS 180-4 SHA-256 verifier that works offline even on `file://` without exposing customer DMs or supplier margins.
- **Morning Brief HTML Digest** (`src/omni_one/packs/digest_html.py`, `omni-one digest`): single-file, zero-CDN, CSP-hardened printable morning brief with inline SVG Health Gauge, P&L-to-Safe-to-Spend Waterfall, SKU Quadrants, copy-paste replies, `mailto:` PO button, and VCP receipt.
- **Persistent Action Done-List & Debounced Folder Watcher** (`omni-one checklist`, `omni-one done <id>`, `omni-one watch`): lock-free atomic JSON checklist tracking open vs retired dollar impact, plus a debounced auto-close folder watcher.
- **MCP Server v2.1 & 1-Command Installer** (`omni-one mcp install|uninstall|inspect|serve`): 24 fully-schema'd tools, 4 concrete `omni://` resources + 2 URI templates, 4 Zero-LLM-Arithmetic prompts, `2025-03-26` negotiation, digest parity fix (`seller_close` → `verify_close`), and stdout isolation.
- **Dual-Audience Visual Wiki & Offline Guide**: [`docs/wiki/README.md`](docs/wiki/README.md) + [`web/guide/index.html`](web/guide/index.html) + upgraded Simple/CFO toggle in [`web/close/`](web/close/index.html) & Pure-JS offline verifier in [`web/accountant/`](web/accountant/index.html).

### Shipped in v2.0 — Verifiable Autonomous Close OS

- **Verifiable Close Protocol (VCP v1)** (`src/omni_one/core/proof.py`, `docs/VERIFIABLE_CLOSE_PROTOCOL.md`): RFC-8785 JCS canonical JSON + RFC-6962 SHA-256 Merkle trees (`inputs_root`, `evidence_root`, `close_digest`, `chain_hash`), $O(\log N)$ selective-disclosure claim proofs, and `omni-one verify --recompute`.
- **Unit Economics SKU P&L, Working-Capital Reorder Optimizer & What-If Simulator** (`src/omni_one/packs/unit_economics.py`): universal supplier invoice COGS catalog, per-SKU margin/GMROI/BCG quadrants, budget-constrained knapsack reorders (`--budget`), counterfactual What-If simulator (`omni-one simulate`), Profit Playbooks, and 0–100 Operating Health Score.
- **Unified 10-Channel Omnichannel Ingest & Automatic Payout Reconciliation** (`src/omni_one/packs/omnichannel.py`): connects Shopify, Etsy, Amazon, TikTok, eBay, WooCommerce, Faire, Stripe, PayPal, Square + WhatsApp/Email DMs with zero GMV double-counting.
- **Longitudinal Close Memory & Persistent Cost Catalog** (`src/omni_one/packs/close_memory.py`): DuckDB + atomic JSON fallback remembers supplier unit costs (`--remember`), alerts on `>=5%` cost drift, and tracks `money_at_risk -> $0` streaks (`omni-one history`).

**Don't know which close to run?** Dump everything into one folder and run one command:

```bash
omni-one auto --folder ./my_shop --out ./auto_today
omni-one verify ./close_today --folder ./my_shop --recompute
omni-one simulate --demo --price-lift 5 --cogs-cut 10 --shift-direct 40 --budget 60
omni-one history --shop "Maya's Handmade"
```

Python SDK: `from omni_one.client import OmniOneClient; c = OmniOneClient.local()`.
Methods (local or HTTP parity): `c.close()`, `.verify_close()`, `.prove_claim()`, `.tax_cash_reserve()`, `.morning_digest_html()`, `.checklist()`, `.simulate_profit()`, `.close_history()`, plus all 11 vertical/ops closes and `.auto(folder)`.

## vs. the world

| | Omni-One v2.1 | Shopify reports | LangChain/RAG demo | Enterprise suite |
|---|---|---|---|---|
| True profit + Safe-to-Spend Tax Vault | yes, `file:line` cited | GMV-centric | no | yes, enterprise cost |
| Cryptographic Merkle proof + Zero-PII cert | yes, offline SHA-256 | no | no | no |
| Cash-constrained reorder + What-If | yes, deterministic | alerts only | hallucinates math | custom build |
| 10-channel + payout reconciliation | yes, no double-count | 1 channel | no | $$$ connectors |
| Angry-customer drafts + Done-List + MCP | yes, 24 MCP tools | no | generic chat | no |
| Cost / privacy | $0, laptop-private | subscription + cloud | API $$$ | enterprise $$$ |

## Verify (robust, offline)

```bash
make test     # 1500+ tests (core + VCP proofs + sidecars + unit economics + omnichannel + memory + MCP v2.1 + API/CLI e2e)
make test-all # + generated-client contracts (py/ts/go), regen check
make close    # Daily Close bundle -> ./close_today (+ morning_brief.html + proof.json + sku_pnl.csv)
make e2e      # methodology loop PASSED + golden KPIs (GMV $274 / profit $169.09)
make eval     # 500-record bypass/cost/latency -> docs/EVAL_REPORT.md
```

Scale of this repo: **100k+ LOC, 900+ files** — 10 channel connectors (58 fixtures),
Verifiable Close Protocol (VCP v1), 6 pure v2.1 sidecars, 5-locale i18n (EN/ES/ZH/FR/DE), 80-shop eval corpus + 9 notebooks, TS + Go + generated
Python/TS/Go clients (18 routes), Start/Guide/Close/Accountant zero-CDN PWAs, full MCP JSON-RPC 2.0 v2.1 (24 tools · 6 resources · 4 prompts), K8s/Helm/Terraform/Grafana,
ES/ZH docs. See [`docs/wiki/README.md`](docs/wiki/README.md) and [`docs/handbook/00-quick-reference.md`](docs/handbook/00-quick-reference.md).

## Docs

- **Visual Wiki Portal (start here):** [`docs/wiki/README.md`](docs/wiki/README.md)
- Ritual: [`docs/DAILY_CLOSE.md`](docs/DAILY_CLOSE.md) · VCP Spec: [`docs/VERIFIABLE_CLOSE_PROTOCOL.md`](docs/VERIFIABLE_CLOSE_PROTOCOL.md) · 60s: [`docs/QUICKSTART.md`](docs/QUICKSTART.md) · API: [`docs/API.md`](docs/API.md) · CLI: [`docs/CLI.md`](docs/CLI.md)
- Deploy/cron/7am: [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) · Roadmap: [`docs/ROADMAP.md`](docs/ROADMAP.md) · Scenarios: [`docs/SCENARIOS.md`](docs/SCENARIOS.md)
- Core: [`docs/MULTI_LAYER_ARCHITECTURE.md`](docs/MULTI_LAYER_ARCHITECTURE.md) · [`docs/EVAL_REPORT.md`](docs/EVAL_REPORT.md) · Seller: [`docs/SELLER_OS.md`](docs/SELLER_OS.md)
- Contribute: [`CONTRIBUTING.md`](CONTRIBUTING.md) (+ `CODE_OF_CONDUCT.md` `SECURITY.md` `CHANGELOG.md`)

## Roadmap

**v2.1 shipped**: Pure-sidecar adoption suite (`onboard`, Tax & Cash Reserve Vault, Zero-PII Selective-Disclosure Proof Cards, zero-CDN Morning Brief HTML Digest, persistent Action Done-List, debounced Folder Watcher), MCP Server v2.1 (24 tools · 6 resources · 4 grounded prompts + 1-command `mcp install`/`inspect`), and Dual-Audience Visual Wiki + Offline Guide.
**Next (v2.2)**: Hosted close-by-email (forward inbox -> verified close reply), shelf-photo stock counts, review webhooks, supplier PO dispatch network.
Propose a scenario: `.github/ISSUE_TEMPLATE/seller_scenario.yml`.

*Apache-2.0. Built for the shop that can't afford a data team — one verifiable close at a time.*
