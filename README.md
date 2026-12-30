# Omni-One

[![ci](https://github.com/hlguo1/omni-one/actions/workflows/ci/badge.svg)](https://github.com/hlguo1/omni-one/actions/workflows/ci)
[![license](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)
[![python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-green)](pyproject.toml)
[![cost](https://img.shields.io/badge/cost-%240%20default-brightgreen)](docs/adr/0001-zero-llm-arithmetic.md)
[![version](https://img.shields.io/badge/version-v4.1.0-emerald)](CHANGELOG.md)

Local-first, offline, `$0` financial & operational close engine — zero LLM arithmetic, RFC-6962 verifiable proofs.
Turns raw exports from 10 commerce channels into reconciled unit economics, GAAP financial packages, treasury sweeps, and audit-grade Merkle receipts in a single command.

**Live showcase & diagrams (GitHub Pages):** <https://hlguo1.github.io/omni-one/> · **Live API demo (Render):** <https://omni-one-dw5t.onrender.com/> *(free Render tier; sleeps when idle — do not upload real shop data)*.

---

## Quickstart

Install minimal runtime dependencies and run a verified demo close or connect your AI client:

```bash
git clone https://github.com/hlguo1/omni-one.git && cd omni-one
pip install -r requirements-seller.txt && pip install -e .
omni-one onboard --demo --non-interactive
omni-one close --demo --out ./close_today
omni-one mcp install --client claude
```

Run directly on any local folder of messy CSVs, DMs, or invoice photos (no column renaming required):

```bash
omni-one close --folder /path/to/exports --shop "My Shop" --out ./close_today
```

Use the typed Python SDK ([`src/omni_one/client.py`](src/omni_one/client.py)) or start the local REST API + PWAs:

```python
from omni_one import OmniOneClient

client = OmniOneClient()
close = client.close(demo=True)
leases = client.audit_leases(demo=True)
valuation = client.run_valuation(demo=True)
```

```bash
omni-one serve --port 5003          # FastAPI REST + OpenAPI (/api/docs) + offline PWAs
docker compose up -d                # containerized API & UI stack
```

Ingests 10 channels out of the box (Shopify, Etsy, Amazon, TikTok Shop, eBay, WooCommerce, Square, Faire, Stripe, PayPal) and exports QuickBooks Online, Xero, Beancount, strict-CSP HTML packs, and reproducible 13-file Audit `.zip` archives.

---

## Core Guarantees

- **Zero-LLM Arithmetic**: `Decimal` integer minor units (`ROUND_HALF_UP`, 0-decimal `JPY`) + `fractions.Fraction` Hamilton Largest-Remainder apportionment; LLMs never touch math ([`ADR-0001`](docs/adr/0001-zero-llm-arithmetic.md)).
- **Cryptographically Verifiable Proofs (VCP v1)**: RFC-6962 §2.1 SHA-256 Merkle trees + RFC-8785 JCS canonical JSON with `O(log N)` selective disclosure and standalone stdlib `verify.py` audit packets ([`ADR-0003`](docs/adr/0003-vcp-v1-rfc6962-rfc8785-parity.md)). Standalone bundle checks prove internal consistency (`self_consistent_bundle_only`); pass `--expected-chain-hash` for independent externally anchored verification ([`VERIFIABLE_CLOSE_PROTOCOL.md`](docs/VERIFIABLE_CLOSE_PROTOCOL.md)).
- **Offline-First & Zero-PII**: Runs 100% locally with `$0` default API spend, zero external telemetry, and salted SHA-256 customer redaction on PII surfaces ([`SECURITY.md`](SECURITY.md)).
- **Fast Single-Process Runtime**: Sub-50 ms cold `import omni_one` via PEP 562 lazy loading across Quad-Facade surfaces — CLI, FastAPI REST, MCP, and Python/TS SDKs ([`ARCHITECTURE.md`](ARCHITECTURE.md)).

---

## Capabilities by Domain

| Domain | Commands & Capabilities | Reference |
|---|---|---|
| **Daily Close & Proof** | `close`, `verify`, `prove`, `diff`, `audit-packet`, `digest`, `simulate`, `history`, `checklist` — VCP v1 Merkle receipts, `O(log N)` proof cards, 13-file `.zip` + `verify.py` | [`docs/ENGINES.md`](docs/ENGINES.md#1-daily-close--proof) |
| **Accounting, GAAP & Tax** | `ledger`, `statements`, `rev-rec`, `lease-accounting`, `inventory-costing`, `tax-provision`, `tax-season`, `nexus`, `intercompany` — QBO/Xero/Beancount, 4-way GAAP tie-out, ASC 606/842/330/740/830, 51-jurisdiction *Wayfair* | [`docs/ENGINES.md`](docs/ENGINES.md#2-accounting-gaap--tax) |
| **Treasury, Debt & Cash** | `runway`, `debt-covenants`, `treasury-sweep`, `payouts`, `fx` — working capital, DSCR/FCCR & SOFR shock, FDIC `$250k` sweep + T-Bill ladder, 7-processor bank ties, 12-currency FX | [`docs/ENGINES.md`](docs/ENGINES.md#3-treasury-debt--cash) |
| **Operations & Growth** | `fee-audit`, `ad-roas`, `subscriptions`, `cohorts`, `pricing`, `landed-cost`, `dead-stock`, `rebalance`, `ar-aging`, `promo-audit`, `chargebacks`, `shipping-audit`, `suppliers`, `payroll`, `budget-variance`, `sentinel` | [`docs/ENGINES.md`](docs/ENGINES.md#4-operations--growth) |
| **Cap-Table, Valuation & Governance** | `cap-table`, `valuation`, `cfo`, `board-pack`, `portfolio` — SAFE/pool-shuffle/waterfall, 5Y CAPM/WACC DCF + Football Field, 10-engine CFO brief, 8-engine Merkle-of-Merkles board pack | [`docs/ENGINES.md`](docs/ENGINES.md#5-cap-table-valuation--governance) |
| **Interfaces & Automation** | `watch`, `serve`, `notify`, `completion`, 12 domain closes, MCP Server (`62 tools · 41 URIs · 4 prompts`), Python/TS SDKs (`49 endpoints`), Offline PWAs & Tabbed Studio Deck | [`docs/ENGINES.md`](docs/ENGINES.md#6-12-domain-closes--automation) |

Explore every module, schema version, REST route, and ADR in [`docs/ENGINES.md`](docs/ENGINES.md), CLI flags in [`docs/CLI.md`](docs/CLI.md), and REST/SDK signatures in [`docs/API.md`](docs/API.md).

---

## Browser Workbenches & Offline PWAs

Start the local server (`omni-one serve --port 5003`) or open the static apps from disk (`file://`) to explore sample data.

- **[Getting started](web/guide/index.html)** covers owner reports, accountant checks and local setup.

- **Daily Close & CFO Studio PWA** ([`web/close/index.html`](web/close/index.html)): Review files before uploading to a trusted server, estimate profit after reserves and edit replies. The built-in sample, CSV export and print view work offline. Uploads and the audit ZIP need the API.
- **Accountant Verifier & 3-Statement Studio PWA** ([`web/accountant/index.html`](web/accountant/index.html)): Offline Web Crypto / pure-JS FIPS 180-4 verifier for `proof.json`, selective disclosures, and `#statementsStudio` GAAP lender packs.
- **Interactive Showcase & Tabbed Studio Deck** ([`web/index.html`](web/index.html)): Live zero-CDN studios (`#runway-studio`, `#poas-studio`, `#nexus-studio`, `#vcp-studio`, `#captable-studio`, `#debt-studio`, `#treasury-studio`, `#board-studio`, `#valuation-studio`).

```bash
omni-one audit-packet --demo --out ./audit_packet --zip ./audit.zip
python3 -I ./audit_packet/verify.py --json   # zero-install offline verification
omni-one completion zsh                      # dynamic bash/zsh/fish completions
```

---

## Verification & Benchmarks

```bash
make verify                                          # ruff, mypy, docs-check, sdk-check, pwa-smoke, mcp-inspect & pytest
pytest tests/unit/test_property_invariants.py -q     # 5,004+ seeded property-invariant checks
python3 evals/run.py --corpus evals/corpus           # Golden close & corpus invariant suite
make test-parallel                                   # 2-shard parallel full test runner
make bench                                           # 44 deterministic offline latency & throughput workloads
```

All `44` deterministic engine workloads, conservation assertions, and runtime telemetry are documented in [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md).

---

## Documentation & Architecture

| Resource | Purpose |
|---|---|
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | System boundaries, Quad-Facade entrypoints, and platform invariants |
| [`docs/ENGINES.md`](docs/ENGINES.md) | Complete 5-domain catalog of sidecars, schemas, routes, and ADRs |
| [`docs/wiki/README.md`](docs/wiki/README.md) | Dual-audience visual handbooks (Shop Owner, CPA/Lender, Developer/MCP) |
| [`docs/CLI.md`](docs/CLI.md) | Full CLI command reference and demo walkthroughs |
| [`docs/API.md`](docs/API.md) | FastAPI REST endpoints and Python/TypeScript SDK parity matrix |
| [`docs/adr/README.md`](docs/adr/README.md) | Index of all 22 Architecture Decision Records (`ADR-0001`–`0022`) |
| [`web/index.html`](web/index.html) | Zero-CDN interactive showcase and studio workbench |
| [`CHANGELOG.md`](CHANGELOG.md) | Release history from v2.0 through v4.1.0 |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | Development workflow, Quad-Facade playbook, and PR checklist |
| [`SECURITY.md`](SECURITY.md) | Threat model, VCP v1 integrity, strict CSP, and PII redaction policy |

---

## Author

Created and maintained by [Haolin Guo](https://hlguo1.github.io/) ([Google Scholar](https://scholar.google.com/citations?user=U6IoAjQAAAAJ&hl=en) · [ORCID](https://orcid.org/0000-0001-5704-3616)).

## License

Licensed under the [Apache-2.0 License](LICENSE). Built for independent operators — offline, `$0`, and mathematically verifiable.
