# Omni-One Performance Benchmarks

> **Measured, reproducible, offline wall-clock benchmarks across all 26 Omni-One v2.0–v3.2 deterministic engines: cold start, omnichannel ingestion, daily close + VCP v1 Merkle proofs, zero-CDN HTML, double-entry ledger, close diff, 13-file self-verifying audit packet ZIP, cross-border FX normalization, Margin Sentinel, multi-channel notifications, fee overcharge auditor, multi-shop portfolio consolidation, working-capital cash runway, privacy-safe cohort retention & RFM/LTV, IRS Form 1099-K / Schedule C tax-season reconciliation, unit-economics SKU pricing & bundle optimization, Hamilton exact landed-cost apportionment & tariff margin shield, inventory dead-stock carrying-bleed & liquidation planner, multi-channel ad-spend POAS & zero-sum Hamilton stop-loss reallocation, 10-engine RFC-6962 Merkle-sealed Autonomous CFO Decision Brief orchestration, recurring-revenue MRR/ARR waterfall & dunning recovery, 51-jurisdiction US Wayfair economic sales-tax nexus monitoring, multi-processor payout & bank-settlement reconciliation, and Visa VAMP / Mastercard ECP chargeback & privacy-safe return-fraud defense.**

All measurements below are captured directly by [`benchmarks/bench_suite.py`](../benchmarks/bench_suite.py) with `SELLER_LLM=mock` and `SELLER_MAX_LLM_USD=0.0` (zero network I/O, zero LLM token spend, zero third-party benchmark libraries).

---

## Summary Results

| Benchmark | Median | p95 | Min | Throughput | Warmup / Rounds | Workload Notes |
|---|---:|---:|---:|---:|---:|---|
| `cold_import_ms` | 17.22 ms | 19.28 ms | 15.89 ms | **58.1 imports/sec** | 2w / 10r | Isolated Python subprocess via `python3 -c` |
| `omnichannel_ingest_rows_per_sec` | 162.5 ms | 177.8 ms | 158.3 ms | **9,231 rows/sec** | 2w / 9r | 1,500 CSV rows (40% Shopify, 30% Etsy, 30% Stripe payouts) |
| `daily_close_with_vcp_ms` | 212.0 ms | 231.0 ms | 201.4 ms | **4.7 closes/sec** | 2w / 12r | Seed-42 shop: briefing, scenarios, SKU P&L, playbooks, VCP proof |
| `vcp_merkle_tree_500_claims_ms` | 9.48 ms | 11.41 ms | 8.63 ms | **105.4 trees/sec** | 5w / 40r | 500 claims -> 500 leaf hashes + 9-level binary SHA-256 tree |
| `vcp_selective_disclosure_verify_per_sec` | 1.08 ms | 1.16 ms | 0.976 ms | **928.2 roundtrips/sec** | 3w / 30r | 500-claim tree (depth 9), 12 roundtrips/sample |
| `morning_brief_html_ms` | 0.642 ms | 0.731 ms | 0.526 ms | **1,558 renders/sec** | 5w / 60r | Single-file HTML (26,885 bytes, strict CSP, zero CDN) |
| `accounting_ledger` | 0.447 ms | 0.640 ms | 0.365 ms | **2,235 ledgers/sec** | 5w / 50r | 8 balanced entries (exact Decimal cents) -> QBO+Xero+Beancount (4,675 B) |
| `close_diff` | 0.387 ms | 0.505 ms | 0.330 ms | **2,584 diffs/sec** | 5w / 50r | Demo pair bridge ($0.00 residual), 5 SKU movers, VCP chain verified |
| `audit_packet_zip` | 12.86 ms | 13.81 ms | 12.12 ms | **77.8 packets/sec** | 2w / 20r | 13-file ZIP (37,320 B) + packet_merkle_root + 8/8 verify |
| `fx_normalize` | 0.957 ms | 1.23 ms | 0.828 ms | **1,045 normalizations/sec** | 5w / 50r | gmv/fees=EUR, ship=GBP, cogs=CNY -> USD; 5-pt matrix, 0 minor residual |
| `margin_sentinel` | 1.02 ms | 1.41 ms | 0.866 ms | **981.4 analyses/sec** | 5w / 50r | 14-day series, 6 detectors, 13 VCP links verified, 3 alerts |
| `notify_formats` | 1.35 ms | 2.13 ms | 1.18 ms | **2,968 payloads/sec** | 5w / 50r | 4-channel sweep (Slack Block Kit, Discord Embed, Teams Card, Email HTML/Text) |
| `fee_auditor` | 0.658 ms | 0.712 ms | 0.545 ms | **1,519 audits/sec** | 5w / 50r | 10 multi-channel orders (Etsy/Shopify/Stripe), 4 overcharges, 2 tickets |
| `portfolio_consolidator` | 3.79 ms | 4.01 ms | 3.48 ms | **263.9 rollups/sec** | 3w / 30r | 3 shops (USD+EUR+GBP -> USD), portfolio_merkle_root, 10/10 verify |
| `cash_runway` | 1.12 ms | 1.23 ms | 0.985 ms | **893.3 simulations/sec** | 5w / 50r | 30-day squeeze scenario, 4-term what-if sweep, 30/30 days conserved, 4 alerts |
| `cohort_ltv` | 15.70 ms | 18.68 ms | 14.88 ms | **63.7 analyses/sec** | 5w / 50r | 36 customers / 75 orders (4 cohorts), 6 RFM segments, 11 win-back targets, SHA-256 PII redacted |
| `tax_season` | 0.940 ms | 1.04 ms | 0.791 ms | **1,064 reconciliations/sec** | 5w / 50r | 12 annual closes, 0-cent residual, 4-quarter 1040-ES conserved, CSV (35 rows, 4,814 B) |
| `pricing_optimizer` | 13.97 ms | 19.39 ms | 12.78 ms | **71.6 optimizations/sec** | 5w / 50r | 4 SKUs (3 raise, 1 hold), break-even/floor/target + Lerner + 2pk/3pk (4 bundles) |
| `landed_cost` | 1.06 ms | 1.21 ms | 0.936 ms | **946.0 shipments/sec** | 5w / 50r | 4 SKUs (280 units), 0c apportionment residual, 4-pt tariff stress, 4-SKU catalog patch |
| `dead_stock` | 1.33 ms | 1.48 ms | 1.15 ms | **752.3 analyses/sec** | 5w / 50r | 6 SKUs (658 units), all 5 classes, capital conserved, carrying bleed + 5-tier ladders (4 actionable) |
| `ad_roas` | 0.806 ms | 0.910 ms | 0.712 ms | **1,241 analyses/sec** | 5w / 50r | 6 campaigns (6 channels), all 4 verdicts, 0c Hamilton drift (3 out -> 2 in), +$13,585.24/30d lift |
| `cfo_orchestrator` | 264.0 ms | 294.8 ms | 256.4 ms | **3.8 briefs/sec** | 2w / 10r | 10 engines, cfo_brief_merkle_root (10/10 proofs), 8/8 verify, 10 actions conserved, HTML (19,757 B, strict CSP, zero CDN) |
| `subscription_metrics` | 0.945 ms | 1.18 ms | 0.780 ms | **1,058 analyses/sec** | 5w / 50r | 15 accounts (3 plans), 0c MRR drift ($1,066.00 MRR / $12,792.00 ARR), NRR 113.99% / GRR 93.12%, 3 dunning, terminal (3,336 B) |
| `nexus_monitor` | 1.08 ms | 1.27 ms | 0.966 ms | **925.0 audits/sec** | 5w / 50r | 51 jurisdictions (9 active, 2,126 orders), 0c sales drift, 2 triggered / 2 approaching, $14,791.68 exposure, terminal (4,348 B) |
| `payout_reconciler` | 1.18 ms | 1.42 ms | 1.08 ms | **849.7 reconciliations/sec** | 5w / 50r | 5 batches (4 processors), 0c drift ($19,595.56 expected / $16,551.91 bank), balanced journal (10 lines), 4 exceptions, terminal (6,684 B) |
| `chargeback_shield` | 1.91 ms | 2.17 ms | 1.61 ms | **524.6 audits/sec** | 5w / 50r | 350 orders / 4 disputes (114 bps) / 9 returns, Visa VAMP BREACH / MC ECP BREACH, 0c loss drift ($1,584.00), PII redacted, terminal (3,996 B) |

*Total suite wall time: `95.85s` (`full` mode, `26` workloads, recorded `2026-12-07T12:38:40Z`).*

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
| **Recorded (UTC)** | `2026-12-07T12:38:40Z` |

---

## Workload Breakdown

- **`cold_import_ms`** — Subprocess cold `import omni_one` (PEP 562 lazy exports). (Isolated Python subprocess via `python3 -c`; measured median 17.22 ms, p95 19.28 ms, min 15.89 ms, throughput 58.1 imports/sec.)
- **`omnichannel_ingest_rows_per_sec`** — Multi-channel Shopify + Etsy + Stripe CSV ingest. (1,500 CSV rows (40% Shopify, 30% Etsy, 30% Stripe payouts); measured median 162.5 ms, p95 177.8 ms, min 158.3 ms, throughput 9,231 rows/sec.)
- **`daily_close_with_vcp_ms`** — Full `build_daily_close()` + VCP v1 proof sealing. (Seed-42 shop: briefing, scenarios, SKU P&L, playbooks, VCP proof; measured median 212.0 ms, p95 231.0 ms, min 201.4 ms, throughput 4.7 closes/sec.)
- **`vcp_merkle_tree_500_claims_ms`** — RFC-6962 Merkle root over 500 JCS-normalized claims. (500 claims -> 500 leaf hashes + 9-level binary SHA-256 tree; measured median 9.48 ms, p95 11.41 ms, min 8.63 ms, throughput 105.4 trees/sec.)
- **`vcp_selective_disclosure_verify_per_sec`** — `prove_claim` + `verify_merkle_proof` roundtrips/sec. (500-claim tree (depth 9), 12 roundtrips/sample; measured median 1.08 ms, p95 1.16 ms, min 0.976 ms, throughput 928.2 roundtrips/sec.)
- **`morning_brief_html_ms`** — Zero-CDN `morning_brief.html` render (3 inline SVGs). (Single-file HTML (26,885 bytes, strict CSP, zero CDN); measured median 0.642 ms, p95 0.731 ms, min 0.526 ms, throughput 1,558 renders/sec.)
- **`accounting_ledger`** — Double-entry Decimal journal + QBO/Xero/Beancount export. (8 balanced entries (exact Decimal cents) -> QBO+Xero+Beancount (4,675 B); measured median 0.447 ms, p95 0.640 ms, min 0.365 ms, throughput 2,235 ledgers/sec.)
- **`close_diff`** — Profit variance bridge + VCP hash-chain audit (`diff_closes`). (Demo pair bridge ($0.00 residual), 5 SKU movers, VCP chain verified; measured median 0.387 ms, p95 0.505 ms, min 0.330 ms, throughput 2,584 diffs/sec.)
- **`audit_packet_zip`** — 13-file deterministic audit ZIP + RFC-6962 Merkle root + verify. (13-file ZIP (37,320 B) + packet_merkle_root + 8/8 verify; measured median 12.86 ms, p95 13.81 ms, min 12.12 ms, throughput 77.8 packets/sec.)
- **`fx_normalize`** — Cross-border 4-currency FX normalization + 5-point sensitivity. (gmv/fees=EUR, ship=GBP, cogs=CNY -> USD; 5-pt matrix, 0 minor residual; measured median 0.957 ms, p95 1.23 ms, min 0.828 ms, throughput 1,045 normalizations/sec.)
- **`margin_sentinel`** — 14-day Margin Sentinel (Median/MAD/IQR/OLS + 6 detectors + VCP). (14-day series, 6 detectors, 13 VCP links verified, 3 alerts; measured median 1.02 ms, p95 1.41 ms, min 0.866 ms, throughput 981.4 analyses/sec.)
- **`notify_formats`** — All 4 notification channels (`slack`, `discord`, `teams`, `email`). (4-channel sweep (Slack Block Kit, Discord Embed, Teams Card, Email HTML/Text); measured median 1.35 ms, p95 2.13 ms, min 1.18 ms, throughput 2,968 payloads/sec.)
- **`fee_auditor`** — Marketplace fee overcharge audit + dispute ticket generation. (10 multi-channel orders (Etsy/Shopify/Stripe), 4 overcharges, 2 tickets; measured median 0.658 ms, p95 0.712 ms, min 0.545 ms, throughput 1,519 audits/sec.)
- **`portfolio_consolidator`** — 3-shop cross-border consolidation + RFC-6962 Merkle rollup + verify. (3 shops (USD+EUR+GBP -> USD), portfolio_merkle_root, 10/10 verify; measured median 3.79 ms, p95 4.01 ms, min 3.48 ms, throughput 263.9 rollups/sec.)
- **`cash_runway`** — 30-day working-capital runway + 4-term supplier what-if + cent conservation. (30-day squeeze scenario, 4-term what-if sweep, 30/30 days conserved, 4 alerts; measured median 1.12 ms, p95 1.23 ms, min 0.985 ms, throughput 893.3 simulations/sec.)
- **`cohort_ltv`** — Privacy-safe cohort retention, 6-segment RFM/LTV & win-back queue. (36 customers / 75 orders (4 cohorts), 6 RFM segments, 11 win-back targets, SHA-256 PII redacted; measured median 15.70 ms, p95 18.68 ms, min 14.88 ms, throughput 63.7 analyses/sec.)
- **`tax_season`** — IRS Form 1099-K <-> Schedule C reconciliation + 1040-ES + CSV export. (12 annual closes, 0-cent residual, 4-quarter 1040-ES conserved, CSV (35 rows, 4,814 B); measured median 0.940 ms, p95 1.04 ms, min 0.791 ms, throughput 1,064 reconciliations/sec.)
- **`pricing_optimizer`** — Unit-economics SKU pricing, Lerner elasticity & 2-pack/3-pack bundles. (4 SKUs (3 raise, 1 hold), break-even/floor/target + Lerner + 2pk/3pk (4 bundles); measured median 13.97 ms, p95 19.39 ms, min 12.78 ms, throughput 71.6 optimizations/sec.)
- **`landed_cost`** — Hamilton exact landed-cost apportionment, margin illusion & 4-pt tariff shield. (4 SKUs (280 units), 0c apportionment residual, 4-pt tariff stress, 4-SKU catalog patch; measured median 1.06 ms, p95 1.21 ms, min 0.936 ms, throughput 946.0 shipments/sec.)
- **`dead_stock`** — Dead-stock aging, carrying-cost bleed & 5-tier markdown liquidation planner. (6 SKUs (658 units), all 5 classes, capital conserved, carrying bleed + 5-tier ladders (4 actionable); measured median 1.33 ms, p95 1.48 ms, min 1.15 ms, throughput 752.3 analyses/sec.)
- **`ad_roas`** — Multi-channel ad-spend POAS, break-even ROAS & zero-sum Hamilton reallocation. (6 campaigns (6 channels), all 4 verdicts, 0c Hamilton drift (3 out -> 2 in), +$13,585.24/30d lift; measured median 0.806 ms, p95 0.910 ms, min 0.712 ms, throughput 1,241 analyses/sec.)
- **`cfo_orchestrator`** — 10-engine Autonomous CFO brief + RFC-6962 Merkle seal + strict-CSP HTML + verify. (10 engines, cfo_brief_merkle_root (10/10 proofs), 8/8 verify, 10 actions conserved, HTML (19,757 B, strict CSP, zero CDN); measured median 264.0 ms, p95 294.8 ms, min 256.4 ms, throughput 3.8 briefs/sec.)
- **`subscription_metrics`** — Subscription MRR/ARR waterfall, NRR/GRR retention & dunning recovery. (15 accounts (3 plans), 0c MRR drift ($1,066.00 MRR / $12,792.00 ARR), NRR 113.99% / GRR 93.12%, 3 dunning, terminal (3,336 B); measured median 0.945 ms, p95 1.18 ms, min 0.780 ms, throughput 1,058 analyses/sec.)
- **`nexus_monitor`** — US 50-state (+DC) Wayfair economic sales-tax nexus audit & exposure queue. (51 jurisdictions (9 active, 2,126 orders), 0c sales drift, 2 triggered / 2 approaching, $14,791.68 exposure, terminal (4,348 B); measured median 1.08 ms, p95 1.27 ms, min 0.966 ms, throughput 925.0 audits/sec.)
- **`payout_reconciler`** — Multi-processor payout <-> bank settlement reconciliation & balanced clearing journal. (5 batches (4 processors), 0c drift ($19,595.56 expected / $16,551.91 bank), balanced journal (10 lines), 4 exceptions, terminal (6,684 B); measured median 1.18 ms, p95 1.42 ms, min 1.08 ms, throughput 849.7 reconciliations/sec.)
- **`chargeback_shield`** — Visa VAMP / Mastercard ECP chargeback compliance & privacy-safe return-fraud shield. (350 orders / 4 disputes (114 bps) / 9 returns, Visa VAMP BREACH / MC ECP BREACH, 0c loss drift ($1,584.00), PII redacted, terminal (3,996 B); measured median 1.91 ms, p95 2.17 ms, min 1.61 ms, throughput 524.6 audits/sec.)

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
| `payout_reconciler` | `src/omni_one/packs/payout_reconciler.py` (`make_demo_payout_dataset`, `reconcile_payouts`, `render_payouts_terminal`) |
| `chargeback_shield` | `src/omni_one/packs/chargeback_shield.py` (`make_demo_chargeback_events`, `audit_chargeback_shield`, `render_chargeback_terminal`) |

---

## Methodology

1. **Monotonic Wall-Clock Timing:** Every measured sample uses `time.perf_counter()` (highest-resolution monotonic clock available on the host OS). For `cold_import_ms`, timing happens inside a fresh Python subprocess so module import caches (`sys.modules`) start completely cold on every sample.
2. **Isolated Warmups & GC Hygiene:** Each in-process workload executes explicit warmup passes before recording timed rounds and invokes `gc.collect()` between measured rounds to avoid cross-sample garbage-collection jitter.
3. **Percentile Calculation:** `Median` is exact `statistics.median`; `p95` uses linear interpolation (`R-7`) across sorted sample latencies. Throughput is computed from the median latency (`work_units / (median_ms / 1000)`).
4. **Deterministic Synthetic Inputs & Sandboxed Storage:** All multi-channel CSVs, demo shop folders, 500-claim VCP trees, 14-day sentinel series, multi-channel fee streams, 3-shop cross-border portfolios, 30-day working-capital runway scenarios, 4-month multi-channel customer cohort histories, 12-close annual 1099-K tax-season inputs, golden 4-SKU unit-economics closes, 4-SKU multi-category import shipments, 6-SKU multi-class inventory aging snapshots, 6-campaign multi-channel ad-spend fixtures, full 10-engine Autonomous CFO brief demo packs, 15-account DTC subscription ledgers, trailing-12-month US multi-state order datasets, multi-processor payout & bank settlement datasets, and 350-order Visa VAMP / Mastercard ECP chargeback & return event streams are generated deterministically inside an ephemeral `tempfile.TemporaryDirectory()`. `OMNI_DATA_DIR` and `DUCKDB_PATH` are isolated to the temporary directory and restored on exit so running benchmarks never modifies repository state.
5. **Zero-LLM-Arithmetic Verification:** Every timed call asserts domain invariants (exact ingested row counts, golden `true_profit == 169.09`, 64-hex-char SHA-256 Merkle roots, valid inclusion proofs, `<55 KB` strict-CSP HTML, exact balanced Decimal cent debits/credits, `$0.00` close-diff bridge residual, 13-file deterministic ZIP + 8/8 verification, 0 minor-unit FX/portfolio P&L residuals, intact VCP hash chains, exact fee overcharge cents & dispute tickets, 10/10 portfolio rollup verification, 30/30 per-day exact-cent runway conservation + 4-term supplier what-if sweep, SHA-256 PII-redacted 36-customer/75-order cohort & 6-segment RFM partition conservation, `reconciliation_verified is True` + `0`-cent Schedule C residual + exact 4-quarter Form 1040-ES cent conservation + CPA CSV export, 4-SKU break-even/floor/target ordering + constant-elasticity Lerner non-regression + shipping-amortized 2-pack/3-pack bundle savings, `apportionment_verified is True` + `0`-cent Hamilton apportionment residual + 4-point tariff stress monotonicity + 4-SKU `cost_catalog_patch`, `capital_conservation_verified is True` + all 5 aging classifications + carrying-cost bleed + 5-tier cash-positive liquidation markdown ladders, `budget_conservation_verified is True` + all 4 POAS verdicts + zero-sum Hamilton reallocation + positive 30-day profit lift, 10-engine `cfo_orchestrator` `cfo_brief_merkle_root` + 10/10 RFC-6962 inclusion proofs + `impact_conservation_verified is True` + strict-CSP zero-CDN HTML rendering, `subscription_metrics` `mrr_conservation_verified is True` + `ending_mrr_cents == 106600` + `arr_cents == 1279200` + NRR/GRR bounds + terminal report rendering, `nexus_monitor` `sales_conservation_verified is True` + `jurisdiction_count == 51` + `triggered_count == 2` + `total_estimated_exposure_cents == 1479168` + terminal report rendering, `payout_reconciler` `reconciliation_conservation_verified is True` + `clearing_journal_balanced is True` + `total_expected_payout_cents == 1959556` + `total_bank_deposited_cents == 1655191` + terminal report rendering, and `chargeback_shield` `loss_conservation_verified is True` + `pii_redacted is True` + `dispute_rate_bps == 114` + `total_combined_loss_cents == 158400` + `visa_vamp_status == 'BREACH'` + terminal report rendering) so fast failures cannot masquerade as fast performance.

### Design Drivers

- **Sub-20 ms cold start & Quad-Facade modular architecture:** `src/omni_one/__init__.py` uses PEP 562 `__getattr__` lazy exports paired with thin MCP, CLI, REST API, and Python SDK entrypoint facades ([`ADR-0008`](./adr/0008-modular-cli-and-mcp-facades.md), [`ADR-0009`](./adr/0009-triple-facade-api-modularization.md), [`ADR-0011`](./adr/0011-quad-facade-sdk-and-cfo-orchestration.md)) so importing `omni_one` avoids eagerly loading FastAPI, DuckDB, pandas, or matplotlib.
- **End-to-end daily close & 10-engine Autonomous CFO orchestration timing:** `daily_close_with_vcp_ms` measures the complete default close path (4-layer pipeline, matplotlib summary chart, scenario engine, SKU P&L, profit playbooks, and RFC-6962 VCP sealing), while `cfo_orchestrator` measures the full fan-out/fan-in orchestration of all 10 deterministic engines, RFC-6962 `cfo_brief_merkle_root` + 10/10 inclusion proofs, strict-CSP zero-CDN executive HTML rendering, and independent `verify_cfo_brief()` tamper verification ([`ADR-0011`](./adr/0011-quad-facade-sdk-and-cfo-orchestration.md)).
- **Pure-Python integer/Decimal accounting, Hamilton apportionment & cryptographic verification:** All v2.2–v3.2 sidecar engines (`accounting_ledger`, `close_diff`, `audit_packet_zip`, `fx_normalize`, `margin_sentinel`, `notify_formats`, `fee_auditor`, `portfolio_consolidator`, `cash_runway`, `cohort_ltv`, `tax_season`, `pricing_optimizer`, `landed_cost`, `dead_stock`, `ad_roas`, `cfo_orchestrator`, `subscription_metrics`, `nexus_monitor`, `payout_reconciler`, `chargeback_shield`) execute in pure Python stdlib with exact `Decimal` / `Fraction` integer minor-unit arithmetic ([`ADR-0010`](./adr/0010-exact-apportionment-and-zero-penny-drift.md), [`ADR-0012`](./adr/0012-recurring-revenue-and-economic-nexus.md), [`ADR-0013`](./adr/0013-payout-reconciliation-and-chargeback-shield.md)) and RFC-6962 / RFC-8785 cryptographic sealing—delivering sub-millisecond to low-millisecond latencies with zero LLM token spend.
- **Related architecture decisions:** See [`docs/adr/README.md`](./adr/README.md) (`ADR-0001`..`ADR-0013`), including [`ADR-0005`](./adr/0005-self-verifying-audit-packets.md), [`ADR-0006`](./adr/0006-robust-mad-iqr-margin-sentinel.md), [`ADR-0007`](./adr/0007-portfolio-merkle-consolidation.md), [`ADR-0008`](./adr/0008-modular-cli-and-mcp-facades.md), [`ADR-0009`](./adr/0009-triple-facade-api-modularization.md), [`ADR-0010`](./adr/0010-exact-apportionment-and-zero-penny-drift.md), [`ADR-0011`](./adr/0011-quad-facade-sdk-and-cfo-orchestration.md), [`ADR-0012`](./adr/0012-recurring-revenue-and-economic-nexus.md), and [`ADR-0013`](./adr/0013-payout-reconciliation-and-chargeback-shield.md).

---

## Reproduce Locally

```bash
# Run the full 26-benchmark suite and print the ASCII summary table
PYTHONPATH=src python3 benchmarks/bench_suite.py

# Fast CI smoke run (<16s on 2 vCPU across all 26 benchmarks)
PYTHONPATH=src python3 benchmarks/bench_suite.py --quick

# Run a filtered subset of benchmarks (comma-separated substrings)
PYTHONPATH=src python3 benchmarks/bench_suite.py --quick --filter payout_reconciler,chargeback_shield

# List all registered benchmark IDs
PYTHONPATH=src python3 benchmarks/bench_suite.py --list

# Regenerate this report and export structured JSON telemetry
PYTHONPATH=src python3 benchmarks/bench_suite.py --markdown docs/BENCHMARKS.md --json /tmp/omni_bench.json

# Run the automated benchmark smoke test
PYTHONPATH=src python3 -m pytest tests/unit/test_benchmarks_smoke.py -v
```
