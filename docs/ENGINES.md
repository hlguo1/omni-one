# Omni-One Deterministic Engine Catalog (v4.1)

Every financial, accounting, tax, treasury, and operational engine in `src/omni_one/packs/` obeys a strict deterministic contract:

- **Zero-LLM Arithmetic & Exact Minor Units**: Computed in `decimal.Decimal` integer cents (`ROUND_HALF_UP`, zero-decimal `JPY`) and `fractions.Fraction` Hamilton Largest-Remainder apportionment ([`ADR-0001`](./adr/0001-zero-llm-arithmetic.md), [`ADR-0010`](./adr/0010-exact-apportionment-and-zero-penny-drift.md)).
- **Pure-Sidecar Isolation & Conservation**: Zero mutation of caller inputs ([`ADR-0002`](./adr/0002-pure-sidecar-contract-stability.md)), strict `NaN`/`Inf`/`bool` rejection, verbatim `[file:line]` citations, and explicit `0c` conservation assertions (`*_verified: True`).
- **Offline Cryptographic Provenance**: Daily closes and corporate-finance packs seal deterministic claims under RFC-6962 SHA-256 Merkle roots + RFC-8785 JCS canonical JSON ([`ADR-0003`](./adr/0003-vcp-v1-rfc6962-rfc8785-parity.md)).

---

## 1. Daily Close & Proof

| Engine | Module | Schema | CLI (`omni-one ...`) | REST Route | MCP Tool | ADR |
|---|---|---|---|---|---|---|
| Daily Close & VCP Bundle | [`seller_close.py`](../src/omni_one/packs/seller_close.py) | `vcp-1.0` | `close` | `POST /api/v1/seller/close` | `seller_close` | [`ADR-0003`](./adr/0003-vcp-v1-rfc6962-rfc8785-parity.md) |
| VCP Bundle Verifier | [`seller_close.py`](../src/omni_one/packs/seller_close.py) | `vcp-1.0` | `verify` | `POST /api/v1/seller/verify` | `verify_close` | [`ADR-0003`](./adr/0003-vcp-v1-rfc6962-rfc8785-parity.md) |
| Selective-Disclosure Proof Card | [`proof_card.py`](../src/omni_one/packs/proof_card.py) | `vcp-1.0` | `prove` | `POST /api/v1/seller/prove` | `prove_claim` | [`ADR-0003`](./adr/0003-vcp-v1-rfc6962-rfc8785-parity.md) |
| Cryptographic Close Diff | [`close_diff.py`](../src/omni_one/packs/close_diff.py) | `—` | `diff` | `POST /api/v1/seller/diff` | `diff_closes` | [`ADR-0002`](./adr/0002-pure-sidecar-contract-stability.md) |
| Self-Verifying 13-File Audit Packet | [`audit_packet.py`](../src/omni_one/packs/audit_packet.py) | `omni-audit-packet-1.0` | `audit-packet` | `POST /api/v1/seller/audit-packet` | `audit_packet` | [`ADR-0005`](./adr/0005-self-verifying-audit-packets.md) |
| Zero-CDN Morning Brief HTML | [`digest_html.py`](../src/omni_one/packs/digest_html.py) | `—` | `digest` | `GET/POST /api/v1/seller/digest.html` | `morning_digest` | [`ADR-0002`](./adr/0002-pure-sidecar-contract-stability.md) |
| Counterfactual Profit Simulator | [`unit_economics.py`](../src/omni_one/packs/unit_economics.py) | `—` | `simulate` | `POST /api/v1/seller/simulate` | `simulate_profit` | [`ADR-0001`](./adr/0001-zero-llm-arithmetic.md) |
| Longitudinal Close History | [`close_memory.py`](../src/omni_one/packs/close_memory.py) | `—` | `history` | `GET /api/v1/seller/history` | `close_history` | [`ADR-0004`](./adr/0004-lock-free-atomic-snapshots.md) |
| Persistent Action Done-List | [`action_checklist.py`](../src/omni_one/packs/action_checklist.py) | `—` | `checklist` / `done` | `GET/POST /api/v1/seller/checklist` | `action_checklist` | [`ADR-0004`](./adr/0004-lock-free-atomic-snapshots.md) |
| Zero-Network Notification Payloads | [`notify_formats.py`](../src/omni_one/packs/notify_formats.py) | `notify-1.0` | `notify` | `POST /api/v1/seller/notify` | `notify_payload` | [`ADR-0002`](./adr/0002-pure-sidecar-contract-stability.md) |

### Core Ingest & Seller OS Primitives

| Component | Module | CLI (`omni-one ...`) | REST Route | MCP Tool | Role |
|---|---|---|---|---|---|
| Core Briefing & Demo Generator | [`seller_os.py`](../src/omni_one/packs/seller_os.py) | `briefing`, `demo`, `onboard` | `POST /api/v1/seller/briefing` | `seller_briefing` | Fuzzy folder ingest, P&L, and cited alerts |
| 12-Scenario Deterministic Rules | [`seller_scenarios.py`](../src/omni_one/packs/seller_scenarios.py) | `scenarios` | `GET/POST /api/v1/seller/scenarios` | `seller_scenarios` | Idempotent threshold rules → Workshop actions |
| Omnichannel Normalizer | [`omnichannel.py`](../src/omni_one/packs/omnichannel.py) | `—` | `—` | `—` | 10-channel header mapping & payout dedup |
| Fuzzy Parser & CSV Exporter | [`seller_parse.py`](../src/omni_one/packs/seller_parse.py), [`seller_export.py`](../src/omni_one/packs/seller_export.py) | `export` | `GET /api/v1/seller/export.csv` | `—` | Currency/date parsing and accountant CSV output |

---

## 2. Accounting, GAAP & Tax

| Engine | Module | Schema | CLI (`omni-one ...`) | REST Route | MCP Tool | ADR |
|---|---|---|---|---|---|---|
| Double-Entry General Ledger | [`accounting_ledger.py`](../src/omni_one/packs/accounting_ledger.py) | `—` | `ledger` | `POST /api/v1/seller/ledger` | `accounting_ledger` | [`ADR-0010`](./adr/0010-exact-apportionment-and-zero-penny-drift.md) |
| GAAP 3-Statement Lender Pack | [`financial_statements.py`](../src/omni_one/packs/financial_statements.py) | `statements-1.0` | `statements` | `POST /api/v1/seller/statements` | `statements` | [`ADR-0014`](./adr/0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md) |
| ASC 606 Deferred Revenue Waterfall | [`rev_rec.py`](../src/omni_one/packs/rev_rec.py) | `revrec-1.0` | `rev-rec` | `POST /api/v1/seller/rev-rec` | `rev_rec` | [`ADR-0019`](./adr/0019-debt-covenants-and-asc606-rev-rec.md) |
| FASB ASC 842 / IFRS 16 Leases | [`lease_accounting.py`](../src/omni_one/packs/lease_accounting.py) | `lease842-1.0` | `lease-accounting` | `POST /api/v1/seller/lease-accounting` | `lease_accounting` | [`ADR-0022`](./adr/0022-asc842-lease-accounting-and-dcf-valuation.md) |
| ASC 330 Perpetual Inventory & LCNRV | [`inventory_costing.py`](../src/omni_one/packs/inventory_costing.py) | `invcost-1.0` | `inventory-costing` | `POST /api/v1/seller/inventory-costing` | `inventory_costing` | [`ADR-0020`](./adr/0020-treasury-sweep-and-inventory-costing.md) |
| ASC 740 Tax Provision & IRC §41 R&D | [`tax_provision.py`](../src/omni_one/packs/tax_provision.py) | `taxprov-1.0` | `tax-provision` | `POST /api/v1/seller/tax-provision` | `tax_provision` | [`ADR-0021`](./adr/0021-v40-tax-provision-and-board-pack-orchestrator.md) |
| IRS 1099-K ↔ Schedule C & 1040-ES | [`tax_season.py`](../src/omni_one/packs/tax_season.py) | `tax-season-1.0` | `tax-season` | `POST /api/v1/seller/tax-season` | `tax_season` | [`ADR-0010`](./adr/0010-exact-apportionment-and-zero-penny-drift.md) |
| Safe-to-Spend Tax & Cash Vault | [`tax_cash_reserve.py`](../src/omni_one/packs/tax_cash_reserve.py) | `—` | `digest` | `POST /api/v1/seller/tax-reserve` | `tax_cash_reserve` | [`ADR-0002`](./adr/0002-pure-sidecar-contract-stability.md) |
| US 51-Jurisdiction *Wayfair* Nexus | [`nexus_monitor.py`](../src/omni_one/packs/nexus_monitor.py) | `nexus-1.0` | `nexus` | `POST /api/v1/seller/nexus` | `nexus` | [`ADR-0012`](./adr/0012-recurring-revenue-and-economic-nexus.md) |
| Multi-Entity ASC 830/810 Intercompany | [`intercompany_consolidation.py`](../src/omni_one/packs/intercompany_consolidation.py) | `interco-1.0` | `intercompany` | `POST /api/v1/seller/intercompany` | `intercompany` | [`ADR-0018`](./adr/0018-cap-table-and-intercompany-consolidation.md) |

---

## 3. Treasury, Debt & Cash

| Engine | Module | Schema | CLI (`omni-one ...`) | REST Route | MCP Tool | ADR |
|---|---|---|---|---|---|---|
| Working-Capital Cash Runway | [`cash_runway.py`](../src/omni_one/packs/cash_runway.py) | `runway-1.0` | `runway` | `POST /api/v1/seller/runway` | `cash_runway` | [`ADR-0010`](./adr/0010-exact-apportionment-and-zero-penny-drift.md) |
| Debt Covenants & SOFR Stress | [`debt_covenants.py`](../src/omni_one/packs/debt_covenants.py) | `debt-1.0` | `debt-covenants` | `POST /api/v1/seller/debt-covenants` | `debt_covenants` | [`ADR-0019`](./adr/0019-debt-covenants-and-asc606-rev-rec.md) |
| FDIC Sweep & US T-Bill Ladder | [`treasury_sweep.py`](../src/omni_one/packs/treasury_sweep.py) | `treasury-1.0` | `treasury-sweep` | `POST /api/v1/seller/treasury-sweep` | `treasury_sweep` | [`ADR-0020`](./adr/0020-treasury-sweep-and-inventory-costing.md) |
| Multi-Processor Payout Reconciler | [`payout_reconciler.py`](../src/omni_one/packs/payout_reconciler.py) | `payouts-1.0` | `payouts` | `POST /api/v1/seller/payouts` | `payouts` | [`ADR-0013`](./adr/0013-payout-reconciliation-and-chargeback-shield.md) |
| 12-Currency FX Normalization | [`fx_normalize.py`](../src/omni_one/packs/fx_normalize.py) | `fx-1.0` | `fx` | `POST /api/v1/seller/fx` | `fx_normalize` | [`ADR-0010`](./adr/0010-exact-apportionment-and-zero-penny-drift.md) |

---

## 4. Operations & Growth

| Engine | Module | Schema | CLI (`omni-one ...`) | REST Route | MCP Tool | ADR |
|---|---|---|---|---|---|---|
| 8-Channel Fee Schedule Auditor | [`fee_auditor.py`](../src/omni_one/packs/fee_auditor.py) | `fee-audit-1.0` | `fee-audit` | `POST /api/v1/seller/fee-audit` | `fee_audit` | [`ADR-0002`](./adr/0002-pure-sidecar-contract-stability.md) |
| Ad-Spend POAS & Stop-Loss | [`ad_roas.py`](../src/omni_one/packs/ad_roas.py) | `ad-roas-1.0` | `ad-roas` | `POST /api/v1/seller/ad-roas` | `ad_roas` | [`ADR-0010`](./adr/0010-exact-apportionment-and-zero-penny-drift.md) |
| Subscription MRR/ARR & Dunning | [`subscription_metrics.py`](../src/omni_one/packs/subscription_metrics.py) | `subscriptions-1.0` | `subscriptions` | `POST /api/v1/seller/subscriptions` | `subscriptions` | [`ADR-0012`](./adr/0012-recurring-revenue-and-economic-nexus.md) |
| Privacy-Safe Cohorts & RFM/LTV | [`cohort_ltv.py`](../src/omni_one/packs/cohort_ltv.py) | `cohort-ltv-1.0` | `cohorts` | `POST /api/v1/seller/cohorts` | `cohort_ltv` | [`ADR-0002`](./adr/0002-pure-sidecar-contract-stability.md) |
| SKU Pricing & Bundle Optimizer | [`pricing_optimizer.py`](../src/omni_one/packs/pricing_optimizer.py) | `pricing-1.0` | `pricing` | `POST /api/v1/seller/pricing` | `pricing_optimizer` | [`ADR-0010`](./adr/0010-exact-apportionment-and-zero-penny-drift.md) |
| Landed-Cost & Tariff Shield | [`landed_cost.py`](../src/omni_one/packs/landed_cost.py) | `landed-cost-1.0` | `landed-cost` | `POST /api/v1/seller/landed-cost` | `landed_cost` | [`ADR-0010`](./adr/0010-exact-apportionment-and-zero-penny-drift.md) |
| Dead-Stock & Liquidation Planner | [`dead_stock.py`](../src/omni_one/packs/dead_stock.py) | `dead-stock-1.0` | `dead-stock` | `POST /api/v1/seller/dead-stock` | `dead_stock` | [`ADR-0010`](./adr/0010-exact-apportionment-and-zero-penny-drift.md) |
| Multi-Warehouse Rebalancer | [`warehouse_rebalancer.py`](../src/omni_one/packs/warehouse_rebalancer.py) | `rebalance-1.0` | `rebalance` | `POST /api/v1/seller/rebalance` | `rebalance` | [`ADR-0014`](./adr/0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md) |
| B2B AR Aging & ASC 326 CECL | [`ar_aging.py`](../src/omni_one/packs/ar_aging.py) | `ar_aging-1.0` | `ar-aging` | `POST /api/v1/seller/ar-aging` | `ar_aging` | [`ADR-0015`](./adr/0015-b2b-ar-aging-and-promo-margin-auditor.md) |
| Promo & Discount-Stacking Auditor | [`promo_auditor.py`](../src/omni_one/packs/promo_auditor.py) | `promo-1.0` | `promo-audit` | `POST /api/v1/seller/promo-audit` | `promo_audit` | [`ADR-0015`](./adr/0015-b2b-ar-aging-and-promo-margin-auditor.md) |
| Visa VAMP / MC ECP Chargebacks | [`chargeback_shield.py`](../src/omni_one/packs/chargeback_shield.py) | `chargeback-1.0` | `chargebacks` | `POST /api/v1/seller/chargebacks` | `chargebacks` | [`ADR-0013`](./adr/0013-payout-reconciliation-and-chargeback-shield.md) |
| Parcel Shipping DIM & GSR Auditor | [`shipping_auditor.py`](../src/omni_one/packs/shipping_auditor.py) | `shipping-1.0` | `shipping-audit` | `POST /api/v1/seller/shipping-audit` | `shipping_audit` | [`ADR-0017`](./adr/0017-payroll-burden-and-shipping-dim-auditor.md) |
| Supplier OTIF & Cost-Creep | [`supplier_scorecard.py`](../src/omni_one/packs/supplier_scorecard.py) | `supplier-1.0` | `suppliers` | `POST /api/v1/seller/suppliers` | `suppliers` | [`ADR-0016`](./adr/0016-fpa-budget-variance-and-supplier-scorecard.md) |
| Employer Payroll Burden & LER | [`payroll_burden.py`](../src/omni_one/packs/payroll_burden.py) | `payroll-1.0` | `payroll` | `POST /api/v1/seller/payroll` | `payroll` | [`ADR-0017`](./adr/0017-payroll-burden-and-shipping-dim-auditor.md) |
| FP&A Budget & P/V Variance | [`budget_variance.py`](../src/omni_one/packs/budget_variance.py) | `budget-1.0` | `budget-variance` | `POST /api/v1/seller/budget-variance` | `budget_variance` | [`ADR-0016`](./adr/0016-fpa-budget-variance-and-supplier-scorecard.md) |
| Margin Sentinel (MAD/IQR/OLS) | [`margin_sentinel.py`](../src/omni_one/packs/margin_sentinel.py) | `sentinel-1.0` | `sentinel` | `POST /api/v1/seller/sentinel` | `margin_sentinel` | [`ADR-0006`](./adr/0006-robust-mad-iqr-margin-sentinel.md) |

---

## 5. Cap-Table, Valuation & Governance

| Engine | Module | Schema | CLI (`omni-one ...`) | REST Route | MCP Tool | ADR |
|---|---|---|---|---|---|---|
| Cap Table, SAFE & Exit Waterfall | [`cap_table.py`](../src/omni_one/packs/cap_table.py) | `captable-1.0` | `cap-table` | `POST /api/v1/seller/cap-table` | `cap_table` | [`ADR-0018`](./adr/0018-cap-table-and-intercompany-consolidation.md) |
| 5Y CAPM/WACC DCF & Comps | [`valuation_engine.py`](../src/omni_one/packs/valuation_engine.py) | `valuation-1.0` | `valuation` | `POST /api/v1/seller/valuation` | `valuation` | [`ADR-0022`](./adr/0022-asc842-lease-accounting-and-dcf-valuation.md) |
| 10-Engine Autonomous CFO Brief | [`cfo_orchestrator.py`](../src/omni_one/packs/cfo_orchestrator.py) | `cfo-brief-1.0` | `cfo` | `POST /api/v1/seller/cfo` | `cfo_brief` | [`ADR-0011`](./adr/0011-quad-facade-sdk-and-cfo-orchestration.md) |
| 8-Engine Board Pack Orchestrator | [`board_pack.py`](../src/omni_one/packs/board_pack.py) | `boardpack-1.0` | `board-pack` | `POST /api/v1/seller/board-pack` | `board_pack` | [`ADR-0021`](./adr/0021-v40-tax-provision-and-board-pack-orchestrator.md) |
| Multi-Shop Portfolio Consolidator | [`portfolio_consolidator.py`](../src/omni_one/packs/portfolio_consolidator.py) | `portfolio-1.0` | `portfolio` | `POST /api/v1/seller/portfolio` | `portfolio_consolidate` | [`ADR-0007`](./adr/0007-portfolio-merkle-consolidation.md) |

---

## 6. 12 Domain Closes & Automation

| Domain / Helper | Module | CLI (`omni-one ...`) | REST Route | MCP Tool |
|---|---|---|---|---|
| `seller` (Daily Close) | [`seller_close.py`](../src/omni_one/packs/seller_close.py) | `close` | `POST /api/v1/seller/close` | `seller_close` |
| `pipeline` (4-Layer Core) | [`pipeline_close.py`](../src/omni_one/packs/pipeline_close.py) | `pipeline-close` | `POST /api/v1/pipeline/close` | `pipeline_close` |
| `vision` (Offline OCR/COGS) | [`vision_close.py`](../src/omni_one/packs/vision_close.py) | `vision-close` | `POST /api/v1/vision/close` | `vision_close` |
| `micro` (Micro-Biz Ritual) | [`micro_close.py`](../src/omni_one/packs/micro_close.py) | `micro-close` | `POST /api/v1/micro/close` | `micro_close` |
| `revenue` (RevOps Pipeline) | [`revops_close.py`](../src/omni_one/packs/revops_close.py) | `revops-close` | `POST /api/v1/revenue/close` | `revops_close` |
| `ops` (Ontology Loop) | [`ops_close.py`](../src/omni_one/packs/ops_close.py) | `ops-close` | `POST /api/v1/ops/close` | `ops_close` |
| `returns` (Refund Recovery) | [`returns_close.py`](../src/omni_one/packs/returns_close.py) | `returns-close` | `POST /api/v1/returns/close` | `returns_close` |
| `cashflow` (Payouts & Runway) | [`cashflow_close.py`](../src/omni_one/packs/cashflow_close.py) | `cashflow-close` | `POST /api/v1/cashflow/close` | `cashflow_close` |
| `reputation` (Reviews & Replies) | [`reputation_close.py`](../src/omni_one/packs/reputation_close.py) | `reputation-close` | `POST /api/v1/reputation/close` | `reputation_close` |
| `forecast` (Demand & Stockouts) | [`forecast_close.py`](../src/omni_one/packs/forecast_close.py) | `forecast-close` | `POST /api/v1/forecast/close` | `forecast_close` |
| `rollup` (Multi-Shop Ranker) | [`rollup_close.py`](../src/omni_one/packs/rollup_close.py) | `rollup-close` | `POST /api/v1/rollup/close` | `rollup_close` |
| `auto` (Folder Auto-Sniffer) | [`auto_close.py`](../src/omni_one/packs/auto_close.py) | `auto` | `POST /api/v1/auto/close` | `auto` |
| Debounced Folder Watcher | [`watcher.py`](../src/omni_one/packs/watcher.py) | `watch` | `—` | `—` |
| MCP Client Config Installer | [`mcp_install.py`](../src/omni_one/packs/mcp_install.py) | `mcp install` / `uninstall` | `—` | `—` |
| Shell Completions (`completion-1.0`) | [`shell_completion.py`](../src/omni_one/packs/shell_completion.py) | `completion bash\|zsh\|fish` | `—` | `—` |

---

## Further Reference

- **CLI flags & demo payloads:** [`docs/CLI.md`](./CLI.md)
- **REST & Python/TS SDK parity (`49` endpoints):** [`docs/API.md`](./API.md)
- **44-engine benchmarks & 5,004+ proofs:** [`docs/BENCHMARKS.md`](./BENCHMARKS.md)
- **Architectural boundaries & ADRs:** [`ARCHITECTURE.md`](../ARCHITECTURE.md) · [`docs/adr/README.md`](./adr/README.md)
