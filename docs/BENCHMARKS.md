# Omni-One Performance Benchmarks

> **Measured, reproducible, offline wall-clock benchmarks across all 24 Omni-One v2.0–v3.1 deterministic engines: cold start, omnichannel ingestion, daily close + VCP v1 Merkle proofs, zero-CDN HTML, double-entry ledger, close diff, 13-file self-verifying audit packet ZIP, cross-border FX normalization, Margin Sentinel, multi-channel notifications, fee overcharge auditor, multi-shop portfolio consolidation, working-capital cash runway, privacy-safe cohort retention & RFM/LTV, IRS Form 1099-K / Schedule C tax-season reconciliation, unit-economics SKU pricing & bundle optimization, Hamilton exact landed-cost apportionment & tariff margin shield, inventory dead-stock carrying-bleed & liquidation planner, multi-channel ad-spend POAS & zero-sum Hamilton stop-loss reallocation, 10-engine RFC-6962 Merkle-sealed Autonomous CFO Decision Brief orchestration, recurring-revenue MRR/ARR waterfall & dunning recovery, and 51-jurisdiction US Wayfair economic sales-tax nexus monitoring.**

All measurements below are captured directly by [`benchmarks/bench_suite.py`](../benchmarks/bench_suite.py) with `SELLER_LLM=mock` and `SELLER_MAX_LLM_USD=0.0` (zero network I/O, zero LLM token spend, zero third-party benchmark libraries).

---

## Summary Results

| Benchmark | Median | p95 | Min | Throughput | Warmup / Rounds | Workload Notes |
|---|---:|---:|---:|---:|---:|---|
| `cold_import_ms` | 17.26 ms | 20.26 ms | 15.98 ms | **57.9 imports/sec** | 2w / 10r | Isolated Python subprocess via `python3 -c` |
| `omnichannel_ingest_rows_per_sec` | 171.5 ms | 191.8 ms | 160.3 ms | **8,744 rows/sec** | 2w / 9r | 1,500 CSV rows (40% Shopify, 30% Etsy, 30% Stripe payouts) |
| `daily_close_with_vcp_ms` | 214.2 ms | 236.8 ms | 200.4 ms | **4.7 closes/sec** | 2w / 12r | Seed-42 shop: briefing, scenarios, SKU P&L, playbooks, VCP proof |
| `vcp_merkle_tree_500_claims_ms` | 9.76 ms | 10.47 ms | 8.88 ms | **102.5 trees/sec** | 5w / 40r | 500 claims -> 500 leaf hashes + 9-level binary SHA-256 tree |
| `vcp_selective_disclosure_verify_per_sec` | 1.13 ms | 1.25 ms | 1.03 ms | **882.8 roundtrips/sec** | 3w / 30r | 500-claim tree (depth 9), 12 roundtrips/sample |
| `morning_brief_html_ms` | 0.659 ms | 0.760 ms | 0.589 ms | **1,518 renders/sec** | 5w / 60r | Single-file HTML (26,885 bytes, strict CSP, zero CDN) |
| `accounting_ledger` | 0.457 ms | 0.553 ms | 0.402 ms | **2,188 ledgers/sec** | 5w / 50r | 8 balanced entries (exact Decimal cents) -> QBO+Xero+Beancount (4,675 B) |
| `close_diff` | 0.422 ms | 0.517 ms | 0.353 ms | **2,369 diffs/sec** | 5w / 50r | Demo pair bridge ($0.00 residual), 5 SKU movers, VCP chain verified |
| `audit_packet_zip` | 13.15 ms | 13.55 ms | 12.36 ms | **76.0 packets/sec** | 2w / 20r | 13-file ZIP (37,320 B) + packet_merkle_root + 8/8 verify |
| `fx_normalize` | 0.985 ms | 1.18 ms | 0.839 ms | **1,015 normalizations/sec** | 5w / 50r | gmv/fees=EUR, ship=GBP, cogs=CNY -> USD; 5-pt matrix, 0 minor residual |
| `margin_sentinel` | 1.05 ms | 1.17 ms | 0.958 ms | **949.2 analyses/sec** | 5w / 50r | 14-day series, 6 detectors, 13 VCP links verified, 3 alerts |
| `notify_formats` | 1.33 ms | 1.46 ms | 1.17 ms | **3,016 payloads/sec** | 5w / 50r | 4-channel sweep (Slack Block Kit, Discord Embed, Teams Card, Email HTML/Text) |
| `fee_auditor` | 0.654 ms | 0.776 ms | 0.537 ms | **1,530 audits/sec** | 5w / 50r | 10 multi-channel orders (Etsy/Shopify/Stripe), 4 overcharges, 2 tickets |
| `portfolio_consolidator` | 3.83 ms | 4.08 ms | 3.37 ms | **260.8 rollups/sec** | 3w / 30r | 3 shops (USD+EUR+GBP -> USD), portfolio_merkle_root, 10/10 verify |
| `cash_runway` | 1.14 ms | 1.26 ms | 0.967 ms | **880.0 simulations/sec** | 5w / 50r | 30-day squeeze scenario, 4-term what-if sweep, 30/30 days conserved, 4 alerts |
| `cohort_ltv` | 16.13 ms | 17.32 ms | 14.74 ms | **62.0 analyses/sec** | 5w / 50r | 36 customers / 75 orders (4 cohorts), 6 RFM segments, 11 win-back targets, SHA-256 PII redacted |
| `tax_season` | 0.956 ms | 1.34 ms | 0.785 ms | **1,046 reconciliations/sec** | 5w / 50r | 12 annual closes, 0-cent residual, 4-quarter 1040-ES conserved, CSV (35 rows, 4,814 B) |
| `pricing_optimizer` | 14.20 ms | 15.45 ms | 13.09 ms | **70.4 optimizations/sec** | 5w / 50r | 4 SKUs (3 raise, 1 hold), break-even/floor/target + Lerner + 2pk/3pk (4 bundles) |
| `landed_cost` | 1.12 ms | 1.36 ms | 0.938 ms | **891.7 shipments/sec** | 5w / 50r | 4 SKUs (280 units), 0c apportionment residual, 4-pt tariff stress, 4-SKU catalog patch |
| `dead_stock` | 1.37 ms | 1.71 ms | 1.21 ms | **731.2 analyses/sec** | 5w / 50r | 6 SKUs (658 units), all 5 classes, capital conserved, carrying bleed + 5-tier ladders (4 actionable) |
| `ad_roas` | 0.842 ms | 0.973 ms | 0.712 ms | **1,188 analyses/sec** | 5w / 50r | 6 campaigns (6 channels), all 4 verdicts, 0c Hamilton drift (3 out -> 2 in), +$13,585.24/30d lift |
| `cfo_orchestrator` | 267.7 ms | 306.7 ms | 260.8 ms | **3.7 briefs/sec** | 2w / 10r | 10 engines, cfo_brief_merkle_root (10/10 proofs), 8/8 verify, 10 actions conserved, HTML (19,757 B, strict CSP, zero CDN) |
| `subscription_metrics` | 0.959 ms | 1.10 ms | 0.759 ms | **1,043 analyses/sec** | 5w / 50r | 15 accounts (3 plans), 0c MRR drift ($1,066.00 MRR / $12,792.00 ARR), NRR 113.99% / GRR 93.12%, 3 dunning, terminal (3,336 B) |
| `nexus_monitor` | 1.06 ms | 1.19 ms | 0.936 ms | **943.5 audits/sec** | 5w / 50r | 51 jurisdictions (9 active, 2,126 orders), 0c sales drift, 2 triggered / 2 approaching, $14,791.68 exposure, terminal (4,348 B) |

*Total suite wall time: `80.30s` (`full` mode, `24` workloads, recorded `2026-12-07T11:02:59Z`).*

---

## Reference Environment

| Property | Value |
|---|---|
| **Operating System** | `Linux 6.18.65` (`Linux-6.18.65-x86_64-with-glibc2.39`) |
| **CPU Architecture** | `x86_64` |
| **CPU Model** | `Intel(R) Xeon(R) CPU @ 2.30GHz` |
| **Logical CPUs** | `2` |
| **Python Runtime** | `CPython 3.12.16` |
| **Omni-One Version** | `1.0.0` |
| **Recorded (UTC)** | `2026-12-07T11:02:59Z` |

---

## Workload Breakdown

- **`cold_import_ms`** — Subprocess cold `import omni_one` (PEP 562 lazy exports). (Isolated Python subprocess via `python3 -c`; measured median 17.26 ms, p95 20.26 ms, min 15.98 ms, throughput 57.9 imports/sec.)
- **`omnichannel_ingest_rows_per_sec`** — Multi-channel Shopify + Etsy + Stripe CSV ingest. (1,500 CSV rows (40% Shopify, 30% Etsy, 30% Stripe payouts); measured median 171.5 ms, p95 191.8 ms, min 160.3 ms, throughput 8,744 rows/sec.)
- **`daily_close_with_vcp_ms`** — Full `build_daily_close()` + VCP v1 proof sealing. (Seed-42 shop: briefing, scenarios, SKU P&L, playbooks, VCP proof; measured median 214.2 ms, p95 236.8 ms, min 200.4 ms, throughput 4.7 closes/sec.)
- **`vcp_merkle_tree_500_claims_ms`** — RFC-6962 Merkle root over 500 JCS-normalized claims. (500 claims -> 500 leaf hashes + 9-level binary SHA-256 tree; measured median 9.76 ms, p95 10.47 ms, min 8.88 ms, throughput 102.5 trees/sec.)
- **`vcp_selective_disclosure_verify_per_sec`** — `prove_claim` + `verify_merkle_proof` roundtrips/sec. (500-claim tree (depth 9), 12 roundtrips/sample; measured median 1.13 ms, p95 1.25 ms, min 1.03 ms, throughput 882.8 roundtrips/sec.)
- **`morning_brief_html_ms`** — Zero-CDN `morning_brief.html` render (3 inline SVGs). (Single-file HTML (26,885 bytes, strict CSP, zero CDN); measured median 0.659 ms, p95 0.760 ms, min 0.589 ms, throughput 1,518 renders/sec.)
- **`accounting_ledger`** — Double-entry Decimal journal + QBO/Xero/Beancount export. (8 balanced entries (exact Decimal cents) -> QBO+Xero+Beancount (4,675 B); measured median 0.457 ms, p95 0.553 ms, min 0.402 ms, throughput 2,188 ledgers/sec.)
- **`close_diff`** — Profit variance bridge + VCP hash-chain audit (`diff_closes`). (Demo pair bridge ($0.00 residual), 5 SKU movers, VCP chain verified; measured median 0.422 ms, p95 0.517 ms, min 0.353 ms, throughput 2,369 diffs/sec.)
- **`audit_packet_zip`** — 13-file deterministic audit ZIP + RFC-6962 Merkle root + verify. (13-file ZIP (37,320 B) + packet_merkle_root + 8/8 verify; measured median 13.15 ms, p95 13.55 ms, min 12.36 ms, throughput 76.0 packets/sec.)
- **`fx_normalize`** — Cross-border 4-currency FX normalization + 5-point sensitivity. (gmv/fees=EUR, ship=GBP, cogs=CNY -> USD; 5-pt matrix, 0 minor residual; measured median 0.985 ms, p95 1.18 ms, min 0.839 ms, throughput 1,015 normalizations/sec.)
- **`margin_sentinel`** — 14-day Margin Sentinel (Median/MAD/IQR/OLS + 6 detectors + VCP). (14-day series, 6 detectors, 13 VCP links verified, 3 alerts; measured median 1.05 ms, p95 1.17 ms, min 0.958 ms, throughput 949.2 analyses/sec.)
- **`notify_formats`** — All 4 notification channels (`slack`, `discord`, `teams`, `email`). (4-channel sweep (Slack Block Kit, Discord Embed, Teams Card, Email HTML/Text); measured median 1.33 ms, p95 1.46 ms, min 1.17 ms, throughput 3,016 payloads/sec.)
- **`fee_auditor`** — Marketplace fee overcharge audit + dispute ticket generation. (10 multi-channel orders (Etsy/Shopify/Stripe), 4 overcharges, 2 tickets; measured median 0.654 ms, p95 0.776 ms, min 0.537 ms, throughput 1,530 audits/sec.)
- **`portfolio_consolidator`** — 3-shop cross-border consolidation + RFC-6962 Merkle rollup + verify. (3 shops (USD+EUR+GBP -> USD), portfolio_merkle_root, 10/10 verify; measured median 3.83 ms, p95 4.08 ms, min 3.37 ms, throughput 260.8 rollups/sec.)
- **`cash_runway`** — 30-day working-capital runway + 4-term supplier what-if + cent conservation. (30-day squeeze scenario, 4-term what-if sweep, 30/30 days conserved, 4 alerts; measured median 1.14 ms, p95 1.26 ms, min 0.967 ms, throughput 880.0 simulations/sec.)
- **`cohort_ltv`** — Privacy-safe cohort retention, 6-segment RFM/LTV & win-back queue. (36 customers / 75 orders (4 cohorts), 6 RFM segments, 11 win-back targets, SHA-256 PII redacted; measured median 16.13 ms, p95 17.32 ms, min 14.74 ms, throughput 62.0 analyses/sec.)
- **`tax_season`** — IRS Form 1099-K <-> Schedule C reconciliation + 1040-ES + CSV export. (12 annual closes, 0-cent residual, 4-quarter 1040-ES conserved, CSV (35 rows, 4,814 B); measured median 0.956 ms, p95 1.34 ms, min 0.785 ms, throughput 1,046 reconciliations/sec.)
- **`pricing_optimizer`** — Unit-economics SKU pricing, Lerner elasticity & 2-pack/3-pack bundles. (4 SKUs (3 raise, 1 hold), break-even/floor/target + Lerner + 2pk/3pk (4 bundles); measured median 14.20 ms, p95 15.45 ms, min 13.09 ms, throughput 70.4 optimizations/sec.)
- **`landed_cost`** — Hamilton exact landed-cost apportionment, margin illusion & 4-pt tariff shield. (4 SKUs (280 units), 0c apportionment residual, 4-pt tariff stress, 4-SKU catalog patch; measured median 1.12 ms, p95 1.36 ms, min 0.938 ms, throughput 891.7 shipments/sec.)
- **`dead_stock`** — Dead-stock aging, carrying-cost bleed & 5-tier markdown liquidation planner. (6 SKUs (658 units), all 5 classes, capital conserved, carrying bleed + 5-tier ladders (4 actionable); measured median 1.37 ms, p95 1.71 ms, min 1.21 ms, throughput 731.2 analyses/sec.)
- **`ad_roas`** — Multi-channel ad-spend POAS, break-even ROAS & zero-sum Hamilton reallocation. (6 campaigns (6 channels), all 4 verdicts, 0c Hamilton drift (3 out -> 2 in), +$13,585.24/30d lift; measured median 0.842 ms, p95 0.973 ms, min 0.712 ms, throughput 1,188 analyses/sec.)
- **`cfo_orchestrator`** — 10-engine Autonomous CFO brief + RFC-6962 Merkle seal + strict-CSP HTML + verify. (10 engines, cfo_brief_merkle_root (10/10 proofs), 8/8 verify, 10 actions conserved, HTML (19,757 B, strict CSP, zero CDN); measured median 267.7 ms, p95 306.7 ms, min 260.8 ms, throughput 3.7 briefs/sec.)
- **`subscription_metrics`** — Subscription MRR/ARR waterfall, NRR/GRR retention & dunning recovery. (15 accounts (3 plans), 0c MRR drift ($1,066.00 MRR / $12,792.00 ARR), NRR 113.99% / GRR 93.12%, 3 dunning, terminal (3,336 B); measured median 0.959 ms, p95 1.10 ms, min 0.759 ms, throughput 1,043 analyses/sec.)
- **`nexus_monitor`** — US 50-state (+DC) Wayfair economic sales-tax nexus audit & exposure queue. (51 jurisdictions (9 active, 2,126 orders), 0c sales drift, 2 triggered / 2 approaching, $14,791.68 exposure, terminal (4,348 B); measured median 1.06 ms, p95 1.19 ms, min 0.936 ms, throughput 943.5 audits/sec.)

### Source Modules Under Test

| Benchmark | Primary Code Paths |
|---|---|
| `cold_import_ms` | `src/omni_one/__init__.py` (PEP 562 `__getattr__` lazy imports) |
| `omnichannel_ingest_rows_per_sec` | `src/omni_one/packs/seller_os.py` (`ingest_seller_folder`), `src/omni_one/packs/omnichannel.py`, `src/omni_one/connectors/` |
| `daily_close_with_vcp_ms` | `src/omni_one/packs/seller_close.py` (`build_daily_close`), `src/omni_one/packs/unit_economics.py`, `src/omni_one/core/proof.py` |
| `vcp_merkle_tree_500_claims_ms` | `src/omni_one/core/proof.py` (`canonical_json`, `hash_leaf`, `merkle_root`) |
| `vcp_selective_disclosure_verify_per_sec` | `src/omni_one/core/proof.py` (`prove_claim`, `merkle_proof`, `verify_merkle_proof`) |
| `morning_brief_html_ms` | `src/omni_one/packs/digest_html.py` (`render_morning_brief_html`), `src/omni_one/packs/tax_cash_reserve.py` |
| `accounting_ledger` | `src/omni_one/packs/accounting_ledger.py` (`build_double_entry_journal`, `journal_to_qbo_csv`, `journal_to_xero_csv`, `journal_to_beancount`) |
| `close_diff` | `src/omni_one/packs/close_diff.py` (`diff_closes`, `make_demo_diff_pair`) |
| `audit_packet_zip` | `src/omni_one/packs/audit_packet.py` (`build_audit_packet_zip_bytes`, `verify_audit_packet`) |
| `fx_normalize` | `src/omni_one/packs/fx_normalize.py` (`normalize_close_currency`, `cross_rate`, `convert_money`) |
| `margin_sentinel` | `src/omni_one/packs/margin_sentinel.py` (`analyze_margin_sentinel`, `make_demo_sentinel_series`) |
| `notify_formats` | `src/omni_one/packs/notify_formats.py` (`build_notification_payload`, `build_slack_blocks`, `build_discord_embed`, `build_teams_adaptive_card`, `build_email_digest`) |
| `fee_auditor` | `src/omni_one/packs/fee_auditor.py` (`audit_marketplace_fees`, `make_demo_fee_audit_events`) |
| `portfolio_consolidator` | `src/omni_one/packs/portfolio_consolidator.py` (`consolidate_portfolio`, `make_demo_portfolio`, `verify_portfolio_rollup`) |
| `cash_runway` | `src/omni_one/packs/cash_runway.py` (`simulate_cash_runway`, `make_demo_runway_scenario`) |
| `cohort_ltv` | `src/omni_one/packs/cohort_ltv.py` (`analyze_customer_cohorts`, `make_demo_cohort_events`, `pseudonymize_customer`) |
| `tax_season` | `src/omni_one/packs/tax_season.py` (`reconcile_1099k_schedule_c`, `schedule_c_to_csv`, `make_demo_tax_season_inputs`) |
| `pricing_optimizer` | `src/omni_one/packs/pricing_optimizer.py` (`optimize_sku_pricing`) |
| `landed_cost` | `src/omni_one/packs/landed_cost.py` (`compute_landed_costs`, `apportion_cents`, `make_demo_landed_shipment`) |
| `dead_stock` | `src/omni_one/packs/dead_stock.py` (`analyze_dead_stock`, `make_demo_dead_stock_items`) |
| `ad_roas` | `src/omni_one/packs/ad_roas.py` (`analyze_ad_roas`, `make_demo_ad_campaigns`) |
| `cfo_orchestrator` | `src/omni_one/packs/cfo_orchestrator.py` (`build_cfo_brief`, `verify_cfo_brief`, `render_cfo_brief_html`) |
| `subscription_metrics` | `src/omni_one/packs/subscription_metrics.py` (`make_demo_subscription_ledger`, `analyze_subscriptions`, `render_subscriptions_terminal`) |
| `nexus_monitor` | `src/omni_one/packs/nexus_monitor.py` (`make_demo_nexus_orders`, `audit_economic_nexus`, `render_nexus_terminal`) |

---

## Methodology

1. **Monotonic Wall-Clock Timing:** Every measured sample uses `time.perf_counter()` (highest-resolution monotonic clock available on the host OS). For `cold_import_ms`, timing happens inside a fresh Python subprocess so module import caches (`sys.modules`) start completely cold on every sample.
2. **Isolated Warmups & GC Hygiene:** Each in-process workload executes explicit warmup passes before recording timed rounds and invokes `gc.collect()` between measured rounds to avoid cross-sample garbage-collection jitter.
3. **Percentile Calculation:** `Median` is exact `statistics.median`; `p95` uses linear interpolation (`R-7`) across sorted sample latencies. Throughput is computed from the median latency (`work_units / (median_ms / 1000)`).
4. **Deterministic Synthetic Inputs & Sandboxed Storage:** All multi-channel CSVs, demo shop folders, 500-claim VCP trees, 14-day sentinel series, multi-channel fee streams, 3-shop cross-border portfolios, 30-day working-capital runway scenarios, 4-month multi-channel customer cohort histories, 12-close annual 1099-K tax-season inputs, golden 4-SKU unit-economics closes, 4-SKU multi-category import shipments, 6-SKU multi-class inventory aging snapshots, 6-campaign multi-channel ad-spend fixtures, full 10-engine Autonomous CFO brief demo packs, 15-account DTC subscription ledgers, and trailing-12-month US multi-state order datasets are generated deterministically inside an ephemeral `tempfile.TemporaryDirectory()`. `OMNI_DATA_DIR` and `DUCKDB_PATH` are isolated to the temporary directory and restored on exit so running benchmarks never modifies repository state.
5. **Zero-LLM-Arithmetic Verification:** Every timed call asserts domain invariants (exact ingested row counts, golden `true_profit == 169.09`, 64-hex-char SHA-256 Merkle roots, valid inclusion proofs, `<55 KB` strict-CSP HTML, exact balanced Decimal cent debits/credits, `$0.00` close-diff bridge residual, 13-file deterministic ZIP + 8/8 verification, 0 minor-unit FX/portfolio P&L residuals, intact VCP hash chains, exact fee overcharge cents & dispute tickets, 10/10 portfolio rollup verification, 30/30 per-day exact-cent runway conservation + 4-term supplier what-if sweep, SHA-256 PII-redacted 36-customer/75-order cohort & 6-segment RFM partition conservation, `reconciliation_verified is True` + `0`-cent Schedule C residual + exact 4-quarter Form 1040-ES cent conservation + CPA CSV export, 4-SKU break-even/floor/target ordering + constant-elasticity Lerner non-regression + shipping-amortized 2-pack/3-pack bundle savings, `apportionment_verified is True` + `0`-cent Hamilton apportionment residual + 4-point tariff stress monotonicity + 4-SKU `cost_catalog_patch`, `capital_conservation_verified is True` + all 5 aging classifications + carrying-cost bleed + 5-tier cash-positive liquidation markdown ladders, `budget_conservation_verified is True` + all 4 POAS verdicts + zero-sum Hamilton reallocation + positive 30-day profit lift, 10-engine `cfo_orchestrator` `cfo_brief_merkle_root` + 10/10 RFC-6962 inclusion proofs + `impact_conservation_verified is True` + strict-CSP zero-CDN HTML rendering, `subscription_metrics` `mrr_conservation_verified is True` + `ending_mrr_cents == 106600` + `arr_cents == 1279200` + NRR/GRR bounds + terminal report rendering, and `nexus_monitor` `sales_conservation_verified is True` + `jurisdiction_count == 51` + `triggered_count == 2` + `total_estimated_exposure_cents == 1479168` + terminal report rendering) so fast failures cannot masquerade as fast performance.

### Design Drivers

- **Sub-20 ms cold start & Quad-Facade modular architecture:** `src/omni_one/__init__.py` uses PEP 562 `__getattr__` lazy exports paired with thin MCP, CLI, REST API, and Python SDK entrypoint facades ([`ADR-0008`](./adr/0008-modular-cli-and-mcp-facades.md), [`ADR-0009`](./adr/0009-triple-facade-api-modularization.md), [`ADR-0011`](./adr/0011-quad-facade-sdk-and-cfo-orchestration.md)) so importing `omni_one` avoids eagerly loading FastAPI, DuckDB, pandas, or matplotlib.
- **End-to-end daily close & 10-engine Autonomous CFO orchestration timing:** `daily_close_with_vcp_ms` measures the complete default close path (4-layer pipeline, matplotlib summary chart, scenario engine, SKU P&L, profit playbooks, and RFC-6962 VCP sealing), while `cfo_orchestrator` measures the full fan-out/fan-in orchestration of all 10 deterministic engines, RFC-6962 `cfo_brief_merkle_root` + 10/10 inclusion proofs, strict-CSP zero-CDN executive HTML rendering, and independent `verify_cfo_brief()` tamper verification ([`ADR-0011`](./adr/0011-quad-facade-sdk-and-cfo-orchestration.md)).
- **Pure-Python integer/Decimal accounting, Hamilton apportionment & cryptographic verification:** All v2.2–v3.1 sidecar engines (`accounting_ledger`, `close_diff`, `audit_packet_zip`, `fx_normalize`, `margin_sentinel`, `notify_formats`, `fee_auditor`, `portfolio_consolidator`, `cash_runway`, `cohort_ltv`, `tax_season`, `pricing_optimizer`, `landed_cost`, `dead_stock`, `ad_roas`, `cfo_orchestrator`, `subscription_metrics`, `nexus_monitor`) execute in pure Python stdlib with exact `Decimal` / `Fraction` integer minor-unit arithmetic ([`ADR-0010`](./adr/0010-exact-apportionment-and-zero-penny-drift.md), [`ADR-0012`](./adr/0012-recurring-revenue-and-economic-nexus.md)) and RFC-6962 / RFC-8785 cryptographic sealing—delivering sub-millisecond to low-millisecond latencies with zero LLM token spend.
- **Related architecture decisions:** See [`docs/adr/README.md`](./adr/README.md) (`ADR-0001`..`ADR-0012`), including [`ADR-0005`](./adr/0005-self-verifying-audit-packets.md), [`ADR-0006`](./adr/0006-robust-mad-iqr-margin-sentinel.md), [`ADR-0007`](./adr/0007-portfolio-merkle-consolidation.md), [`ADR-0008`](./adr/0008-modular-cli-and-mcp-facades.md), [`ADR-0009`](./adr/0009-triple-facade-api-modularization.md), [`ADR-0010`](./adr/0010-exact-apportionment-and-zero-penny-drift.md), [`ADR-0011`](./adr/0011-quad-facade-sdk-and-cfo-orchestration.md), and [`ADR-0012`](./adr/0012-recurring-revenue-and-economic-nexus.md).

---

## Reproduce Locally

```bash
# Run the full 24-benchmark suite and print the ASCII summary table
PYTHONPATH=src python3 benchmarks/bench_suite.py

# Fast CI smoke run (<16s on 2 vCPU across all 24 benchmarks)
PYTHONPATH=src python3 benchmarks/bench_suite.py --quick

# Run a filtered subset of benchmarks (comma-separated substrings)
PYTHONPATH=src python3 benchmarks/bench_suite.py --quick --filter subscription_metrics,nexus_monitor

# List all registered benchmark IDs
PYTHONPATH=src python3 benchmarks/bench_suite.py --list

# Regenerate this report and export structured JSON telemetry
PYTHONPATH=src python3 benchmarks/bench_suite.py --markdown docs/BENCHMARKS.md --json /tmp/omni_bench.json

# Run the automated benchmark smoke test
PYTHONPATH=src python3 -m pytest tests/unit/test_benchmarks_smoke.py -v
```
