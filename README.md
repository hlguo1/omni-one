# Omni-One — the 5-minute Daily Close for sellers (free, offline, cited)

![ci](https://github.com/hlguo1/omni-one/actions/workflows/ci/badge.svg)
![license](https://img.shields.io/badge/license-Apache--2.0-blue)
![python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-green)
![cost](https://img.shields.io/badge/cost-%240%20default-brightgreen)
![tests](https://img.shields.io/badge/tests-1700%2B%20passing-success)

**Live demo:** https://omni-one-dw5t.onrender.com/ — free Render instance; may sleep when idle and resets data on restart. Do not upload real shop data.

> **New to Omni-One? Start here:**
> - **Visual Wiki Portal (3 tracks — Shop Owner · CPA/Lender · Developer/MCP):** [`docs/wiki/README.md`](docs/wiki/README.md)
> - **Flagship Interactive Showcase (Live SHA-256 Proof Lab, Safe-to-Spend Studio & 11-Chapter Docs):** [`web/index.html`](web/index.html) (`/showcase/` on `omni-one serve`) · [`web/guide/index.html`](web/guide/index.html)
> - **Verified Performance & Architecture (5 ADRs):** [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md) · [`docs/adr/README.md`](docs/adr/README.md)

**Sellers don't live in dashboards. They close the day.** Omni-One's **Daily Close** answers the 6
questions a 1–5 person Shopify/Etsy/Amazon shop asks every morning — in one command, offline, $0:

> Did I actually make money? How much cash is **Safe to Spend** after taxes & restocks? What stocks out TODAY?
> Who is angry RIGHT NOW? Where is money leaking? What self-verifying audit packet, FX normalization & double-entry ledger do I hand my CPA or lender?
> → `close.json + close.csv + sku_pnl.csv + reorder.csv + replies.txt + po.txt + proof.json + morning_brief.html` (+ 13-file `.zip` Audit Packet with zero-dependency `verify.py`)

```bash
git clone https://github.com/hlguo1/omni-one.git && cd omni-one
pip install -r requirements-seller.txt && pip install -e .
omni-one onboard --demo --non-interactive                           # 60s workspace + verified close + Morning Brief HTML + checklist
omni-one close --demo --out ./close_today                           # profit $169.09 · $102.75 at risk · Tote ORDER TODAY
omni-one audit-packet --demo --out ./audit_packet --zip ./audit.zip # 13-file CPA/SBA packet + zero-install standalone verify.py
omni-one fx --demo --base EUR --components gmv=EUR,fees=EUR,shipping=GBP,cogs=CNY  # 12-currency exact Decimal FX + sensitivity
omni-one ledger --demo --format qbo|xero|beancount                  # balanced Double-Entry General Ledger (Debits == Credits, VCP-anchored)
omni-one diff --demo                                                # Profit Variance Bridge (+$84.66, -172 bps) + VCP CHAIN_INTACT audit
omni-one mcp install --client claude                                # 1-command Claude/Cursor/Windsurf MCP v2.3 (28 tools · 8 URIs · 4 prompts)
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

| Pain (real money) | Daily Close v2.3 gives you | Artifact / Command |
|---|---|---|
| "GMV is vanity" | True profit GMV−fees−ship−COGS ($169.09 on $274 demo) | `close.csv` + `sku_pnl.csv` |
| CPA / SBA lender wants a self-contained audit archive | **Self-Verifying Audit Packet**: 13-file deterministic bundle + reproducible `.zip` + embedded stdlib `verify.py` (ZERO Omni-One install!) | `omni-one audit-packet --demo --zip ./audit_packet.zip` · `POST /api/v1/seller/audit-packet` |
| Selling in EUR/GBP/JPY while buying stock in CNY/USD | **Multi-Currency FX Normalization**: 12 currencies (`USD`..`SGD`, 0-decimal `JPY`), exact `Decimal` cross-rates, minor-unit P&L identity & 5-point sensitivity (`-5%`..`+5%`) | `omni-one fx --demo --base EUR` · `POST /api/v1/seller/fx` |
| April tax shock / cash squeeze | **Tax & Cash Reserve Vault**: Sales Tax Escrow + Income Tax + Restock Reserve → **Safe to Spend** | `morning_brief.html` · `POST /api/v1/seller/tax-reserve` |
| CPA wants balanced books, not CSVs | **Double-Entry General Ledger**: penny-exact `Decimal` Debits = Credits (`$380.47`), 9-account COA, VCP-anchored | `omni-one ledger --demo --format qbo\|xero\|beancount` · `POST /api/v1/seller/ledger` |
| "Why did profit change vs yesterday?" | **Cryptographic Close Diff**: exact Profit Variance Bridge, SKU movers, reorder deltas & VCP `CHAIN_INTACT` audit | `omni-one diff --demo` · `POST /api/v1/seller/diff` |
| Stockout kills tomorrow | Reorder sheet: velocity→days_left→qty_14d + budget-capped knapsack + supplier PO email | `reorder.csv` + `po.txt` |
| Slow reply → refund/1-star | Reply queue with copy-paste drafts (name, issue, order cite, 2h promise) + **Done-List** | `replies.txt` · `omni-one done <id>` |
| Lender / landlord asks for proof | **Zero-PII Proof Certificate Card**: prove `kpi:true_profit` offline via RFC-6962 Merkle path | `omni-one prove --demo` · `web/accountant/` |
| Fees/shipping quietly eat margin | Leaks with $: fee creep, shipping loss, payout gaps, `>=5%` supplier cost drift | `close.csv` · `omni-one history` |

Day 1: one refund saved pays for the year (it's $0). Day 7: velocity learned, POs one-click, Done-List tracks completed impact.
Day 30: `money_at_risk → $0` streak. Principles: **$0 default, offline-first, cited numbers,
zero LLM arithmetic, laptop-private data.**

---

## Engineering Quality & Verified Benchmarks

Measured offline on a 2-vCPU reference VM (`Linux 6.18.65`, `Intel(R) Xeon(R) CPU @ 2.30GHz`, `CPython 3.12.16`, `SELLER_LLM=mock`, `SELLER_MAX_LLM_USD=0.0`) via [`benchmarks/bench_suite.py`](benchmarks/bench_suite.py). Full methodology, p95/min distributions, and reproduction commands live in [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md).

| Benchmark Workload | Measured Median | Throughput | Notes |
|---|---:|---:|---|
| Cold `import omni_one` (PEP 562 lazy exports) | **`16.05 ms`** | **62.3 imports/sec** | Fresh isolated `python3 -c` subprocess (p95 `17.86 ms`) |
| Omnichannel ingest (Shopify + Etsy + Stripe) | **`164.9 ms`** | **`9,096 rows/sec`** | 1,500 mixed CSV rows, zero GMV double-counting |
| Full `build_daily_close()` + VCP v1 sealing | **`205.0 ms`** | **4.9 closes/sec** | Seed-42 shop: briefing, scenarios, SKU P&L, playbooks, proof |
| 500-claim RFC-6962 Merkle tree (JCS + SHA-256) | **`9.67 ms`** | **103.4 trees/sec** | 500 leaf hashes + 9-level binary tree |
| Selective-disclosure `prove` + `verify` | **`1.08 ms`** | **`923 roundtrips/sec`** | Exact `923.1 roundtrips/sec` on 500-claim tree (depth 9) |
| Zero-CDN `morning_brief.html` render | **`0.636 ms`** | **1,571 renders/sec** | 26,885 bytes, strict CSP, 3 inline SVGs |

- **Static Quality, Algebraic Proofs & Docs Gates:** **`0 ruff`** errors across `src/`, `tests/`, `scripts/`, and `benchmarks/`; **`0 mypy --check-untyped-defs`** errors across `src/omni_one/`; **PEP 561 `py.typed`** marker at `src/omni_one/py.typed`; **760+ algebraic property proofs** (`tests/unit/test_property_invariants.py`); zero-warning multilingual rendering (`core/vision.py`); and **113+ internal Markdown links** verified in CI via [`scripts/check_docs_links.py`](scripts/check_docs_links.py) (`make check-docs`).
- **Architecture Decision Records ([`docs/adr/README.md`](docs/adr/README.md)):**
  - [`ADR-0001`](docs/adr/0001-zero-llm-arithmetic.md) — **Zero-LLM Arithmetic & `$0.0` Default Budget Gate**
  - [`ADR-0002`](docs/adr/0002-pure-sidecar-contract-stability.md) — **Pure-Sidecar Isolation & Golden Contract Stability**
  - [`ADR-0003`](docs/adr/0003-vcp-v1-rfc6962-rfc8785-parity.md) — **VCP v1: RFC-6962 Merkle Trees, RFC-8785 JCS & Pure-JS FIPS 180-4 Parity**
  - [`ADR-0004`](docs/adr/0004-lock-free-atomic-snapshots.md) — **Lock-Free Atomic Snapshots & DuckDB Contention Isolation**
  - [`ADR-0005`](docs/adr/0005-self-verifying-audit-packets.md) — **Self-Verifying Audit Packets & Zero-Dependency Standalone `verify.py`**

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
- **Vision** `src/omni_one/core/vision.py`: Tesseract + OpenCV + Matplotlib ($0, offline, photo→text+chart, zero-warning CJK/emoji glyph isolation)
- **Seller packs** `src/omni_one/packs/`: `seller_os.py`, `seller_scenarios.py` (12), `seller_close.py`, `unit_economics.py`, `omnichannel.py`, `close_memory.py`
- **v2.1–v2.3 Pure Sidecars** `src/omni_one/packs/`: `audit_packet.py`, `fx_normalize.py`, `accounting_ledger.py`, `close_diff.py`, `tax_cash_reserve.py`, `action_checklist.py`, `digest_html.py`, `proof_card.py`, `watcher.py`, `mcp_install.py`
- **Modular MCP v2.3** `src/omni_one/mcp/`: `common.py`, `tools.py`, `resources.py`, `prompts.py`, `protocol.py`, `__init__.py` (behind a 100% backward-compatible `src/omni_one/mcp_server.py` facade)

## Use it your way

```bash
omni-one onboard --demo --non-interactive                           # 60s workspace + verified close + checklist + HTML brief
omni-one audit-packet --demo --out ./audit_packet --zip ./audit.zip # 13-file CPA/SBA packet + zero-install python3 verify.py
omni-one fx --demo --base EUR --components gmv=EUR,fees=EUR,shipping=GBP,cogs=CNY  # 12-currency exact Decimal FX + sensitivity
omni-one ledger --demo --format qbo|xero|beancount                  # balanced Double-Entry General Ledger + VCP anchor
omni-one diff --demo                                                # Profit Variance Bridge + SKU movers + VCP CHAIN_INTACT audit
omni-one prove --demo --out ./profit_cert                           # zero-PII selective-disclosure JSON + offline HTML cert
omni-one digest --demo --out ./brief.html                           # zero-CDN Morning Brief HTML with inline SVG charts
omni-one checklist list && omni-one done <id>                       # track completed daily actions across days
omni-one watch --folder /tmp/my_shop --out ./closes --once          # debounced folder auto-close
omni-one mcp install --client claude && omni-one mcp inspect        # 1-command AI copilot wiring (28 tools · 8 URIs · 4 prompts)
omni-one serve --port 5003 &                                        # API at /api/docs + PWAs at /
```

| Endpoint | Purpose |
|---|---|
| `POST /api/v1/seller/close {"demo":true}` | Daily Close bundle (SKU P&L, Health Score, Playbooks & VCP Proof) |
| `POST /api/v1/seller/close/upload` (multipart) | **Zero-retention browser upload close** (drop CSVs/DMs/invoice photos; temp dir wiped before return) |
| `POST /api/v1/seller/audit-packet` | **Self-Verifying Audit Packet** (`format: "json"` manifest + RFC-6962 `packet_merkle_root`, or binary `application/zip` with embedded zero-dependency `verify.py`) |
| `POST /api/v1/seller/fx` | **Multi-Currency FX Normalization** (12 ISO currencies incl. 0-decimal `JPY`, exact `Decimal` cross-rates, component overrides & 5-point sensitivity matrix) |
| `POST /api/v1/seller/ledger` | **Double-Entry General Ledger** (penny-exact `Decimal` Debits = Credits, QBO/Xero CSV & Beancount export) |
| `POST /api/v1/seller/diff` | **Cryptographic Close Diff** (exact Profit Variance Bridge, SKU movers, reorder deltas, VCP chain audit) |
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
| MCP `omni-one mcp serve` (`python3 -m omni_one.mcp_server`) | **MCP JSON-RPC 2.0 v2.3** (`2024-11-05` + `2025-03-26`) · **28 tools** + **8 resource URIs** (6 concrete incl. `omni://shop/audit-manifest` + 2 templates) + **4 grounded prompts** |

### What's new in v2.3 — Self-Verifying Audit Packets, Multi-Currency FX, Modular MCP v2.3 & Property Proofs

- **Self-Verifying CPA & SBA-Lender Audit Packets** (`src/omni_one/packs/audit_packet.py`, [`ADR-0005`](docs/adr/0005-self-verifying-audit-packets.md)): one command (`omni-one audit-packet --demo --out ./audit_packet --zip ./audit_packet.zip`), `POST /api/v1/seller/audit-packet` (JSON or binary `.zip`), MCP `audit_packet` tool + `omni://shop/audit-manifest` resource, or 1-click download inside [`web/close/`](web/close/index.html). Emits a deterministic **13-file packet** (`manifest.json` with RFC-6962 `packet_merkle_root`, `close.json`, `close.csv`, `proof.json`, `disclosure_proof.json`, `certificate.html`, `morning_brief.html`, `ledger/{journal.json,qbo_journal.csv,xero_journal.csv,close.beancount}`, `VERIFY_README.txt`, and zero-dependency standalone `verify.py` so any CPA or lender can run `python3 verify.py` with ZERO Omni-One installation). Bit-for-bit reproducible ZIP framing (`2025-01-01 00:00:00` normalized timestamps) + in-memory ZIP-slip, symlink & zip-bomb hardening.
- **Deterministic Multi-Currency FX Normalization** (`src/omni_one/packs/fx_normalize.py`, `omni-one fx`, `POST /api/v1/seller/fx`, MCP `fx_normalize`, `OmniOneClient.fx_normalize()`): 12 global e-commerce currencies (`USD`, `EUR`, `GBP`, `CAD`, `AUD`, `JPY` [0 decimals], `CNY`, `CHF`, `MXN`, `SEK`, `NZD`, `SGD`), exact `Decimal` cross-rates, offline JSON/CSV rate overrides, mixed cross-border component currencies (`--components gmv=EUR,fees=EUR,shipping=GBP,cogs=CNY`), guaranteed minor-unit P&L identity (`true_profit == gmv - fees - shipping - cogs`), and a 5-point FX sensitivity matrix (`-5%` to `+5%`).
- **Modular `src/omni_one/mcp/` Architecture (MCP v2.3)**: decomposed monolithic 1,796-LOC `mcp_server.py` into 6 cohesive modules (`common.py`, `tools.py`, `resources.py`, `prompts.py`, `protocol.py`, `__init__.py`) behind a 100% backward-compatible `mcp_server.py` facade, expanding to **28 tools** · **8 resource URIs** (6 concrete + 2 templates) · **4 grounded prompts**.
- **Zero-Warning Multilingual Rendering, 760+ Algebraic Property Proofs, Docs Link Gate & Close PWA Upgrades**: zero `UserWarning`s across multilingual eval shops (`core/vision.py` CJK/emoji glyph isolation), `tests/unit/test_property_invariants.py` proving RFC-6962 tamper sensitivity / RFC-8785 JCS idempotence / double-entry balance / profit-bridge antisymmetry, [`scripts/check_docs_links.py`](scripts/check_docs_links.py) & `make check-docs` validating 113+ internal Markdown links in CI, and 1-click QuickBooks CSV, Xero CSV, Beancount, and Audit Packet `.zip` downloads in [`web/close/`](web/close/index.html) (with byte-exact pure-JS offline fallback).

### Shipped in v2.2 — Double-Entry Accounting Ledger, Cryptographic Close Diff, Benchmarks & ADRs

- **Balanced Double-Entry General Ledger & CPA Exports** (`src/omni_one/packs/accounting_ledger.py`, `omni-one ledger`, `POST /api/v1/seller/ledger`): pure deterministic sidecar using exact `decimal.Decimal` integer-cent math (`total_debits_cents == total_credits_cents` guaranteed on every input), a 9-account Chart of Accounts (`1010..5200`), `[close:kpis]` / `[tax_reserve:...]` citations, VCP `evidence_root` & `close_digest` anchoring, and native QuickBooks Online CSV (`qbo`), Xero Manual Journal CSV (`xero`), and plain-text `beancount` export.
- **Cryptographic Close Diff & Profit Variance Bridge** (`src/omni_one/packs/close_diff.py`, `omni-one diff`, `POST /api/v1/seller/diff`): `git diff` for financial closes — exact `Decimal` Profit Variance Bridge (`bridge_residual_usd <= $0.01`), basis-point margin delta, per-SKU profit & margin movers, newly urgent / resolved reorder deltas, and VCP hash-chain continuity audit (`CHAIN_INTACT` / `CHAIN_BROKEN` / `UNLINKED`).
- **Reproducible Benchmarks, ADRs & Strict Static Quality**: [`benchmarks/bench_suite.py`](benchmarks/bench_suite.py) + [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md) (`16.05 ms` cold import, `9,096 rows/sec` ingest, `9.67 ms` 500-claim Merkle tree, `923.1 roundtrips/sec` verify, `0.636 ms` HTML render), ADRs in [`docs/adr/README.md`](docs/adr/README.md), PEP 561 `src/omni_one/py.typed`, **`0 ruff`**, and **`0 mypy --check-untyped-defs`**.

### Shipped in v2.1 — Zero-Friction Daily Adoption & Pure Sidecars

- **60-Second Onboarding & Workspace Config** (`omni-one onboard`): non-interactive safe setup creating `omni_workspace.json`, running your first remembered close + `morning_brief.html` + VCP `recompute=True` verification + Action Checklist sync.
- **Tax & Cash Reserve Vault** (`src/omni_one/packs/tax_cash_reserve.py`): deterministic sales tax escrow, quarterly income tax reserve, next IRS quarterly due date countdown, urgent restock reserve, dispute buffer, and **Safe-to-Spend** cash.
- **Zero-PII Selective-Disclosure Proof Certificates** (`src/omni_one/packs/proof_card.py`, `omni-one prove`): share a single verified KPI (e.g. `kpi:true_profit`) as a standalone HTML certificate card with an embedded pure-JS FIPS 180-4 SHA-256 verifier that works offline even on `file://` without exposing customer DMs or supplier margins.
- **Morning Brief HTML Digest** (`src/omni_one/packs/digest_html.py`, `omni-one digest`): single-file, zero-CDN, CSP-hardened printable morning brief with inline SVG Health Gauge, P&L-to-Safe-to-Spend Waterfall, SKU Quadrants, copy-paste replies, `mailto:` PO button, and VCP receipt.
- **Persistent Action Done-List & Debounced Folder Watcher** (`omni-one checklist`, `omni-one done <id>`, `omni-one watch`): lock-free atomic JSON checklist tracking open vs retired dollar impact, plus a debounced auto-close folder watcher.
- **MCP Server & 1-Command Installer** (`omni-one mcp install|uninstall|inspect|serve`): fully-schema'd tools, live `omni://` resources + URI templates, 4 Zero-LLM-Arithmetic prompts, `2025-03-26` negotiation, digest parity fix (`seller_close` → `verify_close`), and stdout isolation.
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
Methods (local or HTTP parity): `c.close()`, `.audit_packet()`, `.verify_audit_packet()`, `.fx_normalize()`, `.accounting_ledger()`, `.diff_closes()`, `.verify_close()`, `.prove_claim()`, `.tax_cash_reserve()`, `.morning_digest_html()`, `.checklist()`, `.simulate_profit()`, `.close_history()`, plus all 11 vertical/ops closes and `.auto(folder)`.

## vs. the world

| | Omni-One v2.3 | Shopify reports | LangChain/RAG demo | Enterprise suite |
|---|---|---|---|---|
| True profit + Safe-to-Spend Tax Vault | yes, `file:line` cited | GMV-centric | no | yes, enterprise cost |
| Self-Verifying 13-File Audit Packet `.zip` | yes, zero-install `python3 verify.py` | no | no | paid audit module |
| Multi-Currency FX + 5-Point Sensitivity | yes, 12 currencies (`Decimal` exact) | basic FX only | hallucinates math | $$$ add-on |
| Balanced Double-Entry GL + Close Diff | yes, QBO/Xero/Beancount + `CHAIN_INTACT` | CSV dump only | hallucinates math | manual setup |
| Cryptographic Merkle proof + Zero-PII cert | yes, offline SHA-256 (`923/s` verify) | no | no | no |
| Cash-constrained reorder + What-If | yes, deterministic | alerts only | hallucinates math | custom build |
| 10-channel + payout reconciliation | yes, no double-count (`9,096 rows/s`) | 1 channel | no | $$$ connectors |
| Angry-customer drafts + Done-List + MCP | yes, 28 MCP tools · 8 URIs | no | generic chat | no |
| Cost / privacy | $0, laptop-private | subscription + cloud | API $$$ | enterprise $$$ |

## Verify (robust, offline)

```bash
make test       # 1,700+ tests (core + audit-packet + fx + 760+ property proofs + ledger + diff + VCP + MCP v2.3 + API/CLI e2e)
make lint       # 0 ruff across src/tests/scripts/benchmarks + 0 mypy --check-untyped-defs across src/omni_one
make check-docs # verify 113+ internal Markdown links across README, ADRs, Wiki & reference docs
make bench      # reproducible offline wall-clock benchmark suite -> docs/BENCHMARKS.md
make test-all   # + generated-client contracts (py/ts/go), regen check
make close      # Daily Close bundle -> ./close_today (+ morning_brief.html + proof.json + sku_pnl.csv)
make e2e        # methodology loop PASSED + golden KPIs (GMV $274 / profit $169.09)
make eval       # 500-record bypass/cost/latency -> docs/EVAL_REPORT.md
```

Scale of this repo: **127+ typed Python modules (`py.typed`), 1,700+ offline tests + 760+ algebraic property proofs, 0 Ruff · 0 Mypy (`check_untyped_defs`), 0 broken docs links** — 10 channel connectors (58 fixtures),
Verifiable Close Protocol (VCP v1), 10 pure v2.1–v2.3 sidecars (including Self-Verifying Audit Packets, 12-Currency FX Normalization, Double-Entry General Ledger & Close Diff), 5 accepted ADRs, reproducible benchmark suite, 5-locale i18n (EN/ES/ZH/FR/DE), 80-shop eval corpus + 9 notebooks, TS + Go + generated
Python/TS/Go clients, Start/Guide/Close/Accountant zero-CDN PWAs (with 1-click QBO/Xero/Beancount & Audit Packet `.zip` downloads), modular MCP JSON-RPC 2.0 v2.3 (`src/omni_one/mcp/`: 28 tools · 8 resource URIs · 4 prompts), K8s/Helm/Terraform/Grafana,
ES/ZH docs. See [`docs/wiki/README.md`](docs/wiki/README.md) and [`docs/handbook/00-quick-reference.md`](docs/handbook/00-quick-reference.md).

## Docs

- **Visual Wiki Portal (start here):** [`docs/wiki/README.md`](docs/wiki/README.md)
- **Benchmarks & ADRs:** [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md) · [`docs/adr/README.md`](docs/adr/README.md) (`ADR-0001`..`ADR-0005`)
- Ritual: [`docs/DAILY_CLOSE.md`](docs/DAILY_CLOSE.md) · VCP Spec: [`docs/VERIFIABLE_CLOSE_PROTOCOL.md`](docs/VERIFIABLE_CLOSE_PROTOCOL.md) · 60s: [`docs/QUICKSTART.md`](docs/QUICKSTART.md) · API: [`docs/API.md`](docs/API.md) · CLI: [`docs/CLI.md`](docs/CLI.md)
- Deploy/cron/7am: [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) · Roadmap: [`docs/ROADMAP.md`](docs/ROADMAP.md) · Scenarios: [`docs/SCENARIOS.md`](docs/SCENARIOS.md)
- Core: [`docs/MULTI_LAYER_ARCHITECTURE.md`](docs/MULTI_LAYER_ARCHITECTURE.md) · [`docs/EVAL_REPORT.md`](docs/EVAL_REPORT.md) · Seller: [`docs/SELLER_OS.md`](docs/SELLER_OS.md)
- Contribute: [`CONTRIBUTING.md`](CONTRIBUTING.md) (+ `CODE_OF_CONDUCT.md` `SECURITY.md` `CHANGELOG.md`)

## Roadmap

**v2.3 shipped**: Self-Verifying 13-File CPA & SBA-Lender Audit Packets (`omni-one audit-packet`, reproducible `.zip` + zero-dependency standalone `verify.py`, `ADR-0005`), 12-Currency Exact `Decimal` FX Normalization & 5-Point Sensitivity Matrix (`omni-one fx`), Modular `src/omni_one/mcp/` Architecture (28 tools · 8 URIs incl. `omni://shop/audit-manifest` · 4 prompts), zero-warning multilingual rendering (`core/vision.py`), 760+ algebraic property proofs (`tests/unit/test_property_invariants.py`), CI Markdown link gate (`make check-docs`), and 1-click Close PWA QBO/Xero/Beancount/Audit Packet `.zip` downloads.
**v2.2 shipped**: Balanced Double-Entry Accounting Ledger (`qbo`/`xero`/`beancount`), Cryptographic Close Diff & Profit Variance Bridge (`omni-one diff`), reproducible wall-clock benchmarks (`docs/BENCHMARKS.md`), 4 accepted ADRs (`ADR-0001`..`ADR-0004`), PEP 561 `py.typed`, and zero-warning `ruff` + `mypy --check-untyped-defs`.
**v2.1 shipped**: Pure-sidecar adoption suite (`onboard`, Tax & Cash Reserve Vault, Zero-PII Selective-Disclosure Proof Cards, zero-CDN Morning Brief HTML Digest, persistent Action Done-List, debounced Folder Watcher), MCP Server & 1-command installer, and Dual-Audience Visual Wiki + Offline Guide.
**Next (v2.4)**: Hosted close-by-email (forward inbox -> verified close reply), shelf-photo stock counts, review webhooks, supplier PO dispatch network.
Propose a scenario: `.github/ISSUE_TEMPLATE/seller_scenario.yml`.

*Apache-2.0. Built for the shop that can't afford a data team — one verifiable close at a time.*
