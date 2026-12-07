# Omni-One Performance Benchmarks

> **Measured, reproducible, offline wall-clock benchmarks across all 34 Omni-One v2.0–v3.6 deterministic engines: cold start, omnichannel ingestion, daily close + VCP v1 Merkle proofs, zero-CDN HTML, double-entry ledger, close diff, 13-file self-verifying audit packet ZIP, cross-border FX normalization, Margin Sentinel, multi-channel notifications, fee overcharge auditor, multi-shop portfolio consolidation, working-capital cash runway, privacy-safe cohort retention & RFM/LTV, IRS Form 1099-K / Schedule C tax-season reconciliation, unit-economics SKU pricing & bundle optimization, Hamilton exact landed-cost apportionment & tariff margin shield, inventory dead-stock carrying-bleed & liquidation planner, multi-channel ad-spend POAS & zero-sum Hamilton stop-loss reallocation, 10-engine RFC-6962 Merkle-sealed Autonomous CFO Decision Brief orchestration, recurring-revenue MRR/ARR waterfall & dunning recovery, 51-jurisdiction US Wayfair economic sales-tax nexus monitoring, multi-processor payout & bank-settlement reconciliation, Visa VAMP / Mastercard ECP chargeback & privacy-safe return-fraud defense, GAAP 3-statement financial packages (P&L, comparative Balance Sheet, ASC 230 Cash Flows) with 4-way 0c tie-out & strict-CSP HTML lender packs, multi-warehouse statistical safety-stock & positive-ROI inventory rebalancing, B2B wholesale AR aging / DSO / ASC 326 CECL bad-debt allowance & credit-hold shield, promo/coupon leak & discount-stacking margin-erosion auditing, FP&A operating Budget-vs-Actuals / SKU price-volume decomposition & full-year reforecasting, supplier OTIF/fill/defect 100-point scorecard & unit cost-creep auditing, employer payroll burden / wage-cap FICA & FUTA / marginal commissions / LER & balanced accrual journal auditing, and parcel shipping carrier invoice / DIM-weight trap & Guaranteed Service Refund (GSR) auditing.**

All measurements below are captured directly by [`benchmarks/bench_suite.py`](../benchmarks/bench_suite.py) with `SELLER_LLM=mock` and `SELLER_MAX_LLM_USD=0.0` (zero network I/O, zero LLM token spend, zero third-party benchmark libraries).

---

## Summary Results

| Benchmark | Median | p95 | Min | Throughput | Warmup / Rounds | Workload Notes |
|---|---:|---:|---:|---:|---:|---|
| `cold_import_ms` | 17.38 ms | 19.11 ms | 16.67 ms | **57.5 imports/sec** | 2w / 10r | Isolated Python subprocess via `python3 -c` |
| `omnichannel_ingest_rows_per_sec` | 165.0 ms | 170.4 ms | 159.5 ms | **9,090 rows/sec** | 2w / 9r | 1,500 CSV rows (40% Shopify, 30% Etsy, 30% Stripe payouts) |
| `daily_close_with_vcp_ms` | 210.1 ms | 248.4 ms | 202.4 ms | **4.8 closes/sec** | 2w / 12r | Seed-42 shop: briefing, scenarios, SKU P&L, playbooks, VCP proof |
| `vcp_merkle_tree_500_claims_ms` | 9.81 ms | 11.40 ms | 9.02 ms | **102.0 trees/sec** | 5w / 40r | 500 claims -> 500 leaf hashes + 9-level binary SHA-256 tree |
| `vcp_selective_disclosure_verify_per_sec` | 1.19 ms | 1.62 ms | 1.08 ms | **841.0 roundtrips/sec** | 3w / 30r | 500-claim tree (depth 9), 12 roundtrips/sample |
| `morning_brief_html_ms` | 0.675 ms | 0.753 ms | 0.585 ms | **1,482 renders/sec** | 5w / 60r | Single-file HTML (26,885 bytes, strict CSP, zero CDN) |
| `accounting_ledger` | 0.451 ms | 0.549 ms | 0.390 ms | **2,215 ledgers/sec** | 5w / 50r | 8 balanced entries (exact Decimal cents) -> QBO+Xero+Beancount (4,675 B) |
| `close_diff` | 0.414 ms | 0.574 ms | 0.349 ms | **2,417 diffs/sec** | 5w / 50r | Demo pair bridge ($0.00 residual), 5 SKU movers, VCP chain verified |
| `audit_packet_zip` | 13.26 ms | 15.21 ms | 12.26 ms | **75.4 packets/sec** | 2w / 20r | 13-file ZIP (37,320 B) + packet_merkle_root + 8/8 verify |
| `fx_normalize` | 0.972 ms | 1.09 ms | 0.793 ms | **1,029 normalizations/sec** | 5w / 50r | gmv/fees=EUR, ship=GBP, cogs=CNY -> USD; 5-pt matrix, 0 minor residual |
| `margin_sentinel` | 1.03 ms | 1.11 ms | 0.893 ms | **971.4 analyses/sec** | 5w / 50r | 14-day series, 6 detectors, 13 VCP links verified, 3 alerts |
| `notify_formats` | 1.37 ms | 1.60 ms | 1.17 ms | **2,927 payloads/sec** | 5w / 50r | 4-channel sweep (Slack Block Kit, Discord Embed, Teams Card, Email HTML/Text) |
| `fee_auditor` | 0.638 ms | 0.725 ms | 0.540 ms | **1,567 audits/sec** | 5w / 50r | 10 multi-channel orders (Etsy/Shopify/Stripe), 4 overcharges, 2 tickets |
| `portfolio_consolidator` | 3.61 ms | 4.12 ms | 3.27 ms | **277.1 rollups/sec** | 3w / 30r | 3 shops (USD+EUR+GBP -> USD), portfolio_merkle_root, 10/10 verify |
| `cash_runway` | 1.07 ms | 1.18 ms | 0.929 ms | **935.4 simulations/sec** | 5w / 50r | 30-day squeeze scenario, 4-term what-if sweep, 30/30 days conserved, 4 alerts |
| `cohort_ltv` | 15.56 ms | 16.58 ms | 14.29 ms | **64.2 analyses/sec** | 5w / 50r | 36 customers / 75 orders (4 cohorts), 6 RFM segments, 11 win-back targets, SHA-256 PII redacted |
| `tax_season` | 0.969 ms | 1.10 ms | 0.846 ms | **1,032 reconciliations/sec** | 5w / 50r | 12 annual closes, 0-cent residual, 4-quarter 1040-ES conserved, CSV (35 rows, 4,814 B) |
| `pricing_optimizer` | 13.86 ms | 14.59 ms | 13.00 ms | **72.2 optimizations/sec** | 5w / 50r | 4 SKUs (3 raise, 1 hold), break-even/floor/target + Lerner + 2pk/3pk (4 bundles) |
| `landed_cost` | 1.09 ms | 1.33 ms | 0.895 ms | **916.2 shipments/sec** | 5w / 50r | 4 SKUs (280 units), 0c apportionment residual, 4-pt tariff stress, 4-SKU catalog patch |
| `dead_stock` | 1.35 ms | 1.54 ms | 1.20 ms | **739.4 analyses/sec** | 5w / 50r | 6 SKUs (658 units), all 5 classes, capital conserved, carrying bleed + 5-tier ladders (4 actionable) |
| `ad_roas` | 0.813 ms | 0.903 ms | 0.705 ms | **1,230 analyses/sec** | 5w / 50r | 6 campaigns (6 channels), all 4 verdicts, 0c Hamilton drift (3 out -> 2 in), +$13,585.24/30d lift |
| `cfo_orchestrator` | 257.3 ms | 266.1 ms | 253.7 ms | **3.9 briefs/sec** | 2w / 10r | 10 engines, cfo_brief_merkle_root (10/10 proofs), 8/8 verify, 10 actions conserved, HTML (19,757 B, strict CSP, zero CDN) |
| `subscription_metrics` | 0.958 ms | 1.04 ms | 0.818 ms | **1,043 analyses/sec** | 5w / 50r | 15 accounts (3 plans), 0c MRR drift ($1,066.00 MRR / $12,792.00 ARR), NRR 113.99% / GRR 93.12%, 3 dunning, terminal (3,336 B) |
| `nexus_monitor` | 1.06 ms | 1.21 ms | 0.929 ms | **946.2 audits/sec** | 5w / 50r | 51 jurisdictions (9 active, 2,126 orders), 0c sales drift, 2 triggered / 2 approaching, $14,791.68 exposure, terminal (4,348 B) |
| `payout_reconciler` | 1.17 ms | 1.38 ms | 1.01 ms | **857.9 reconciliations/sec** | 5w / 50r | 5 batches (4 processors), 0c drift ($19,595.56 expected / $16,551.91 bank), balanced journal (10 lines), 4 exceptions, terminal (6,684 B) |
| `chargeback_shield` | 1.94 ms | 2.44 ms | 1.70 ms | **515.8 audits/sec** | 5w / 50r | 350 orders / 4 disputes (114 bps) / 9 returns, Visa VAMP BREACH / MC ECP BREACH, 0c loss drift ($1,584.00), PII redacted, terminal (3,996 B) |
| `financial_statements` | 1.61 ms | 1.95 ms | 1.43 ms | **622.2 packages/sec** | 5w / 50r | 4/4 0c GAAP tie-out (NI $56,627.60 / Assets $467,360.00 / Cash $168,360.00), HTML (20,474 B, strict CSP, zero CDN), terminal (7,246 B) |
| `warehouse_rebalancer` | 1.87 ms | 2.10 ms | 1.67 ms | **535.9 plans/sec** | 5w / 50r | 4 nodes / 4 SKUs (16 cells), 4->0 critical stockouts, 5 transfers (1,350 u, 0 drift), $32,602.00 net ROI (20.20x), terminal (5,906 B) |
| `ar_aging` | 1.14 ms | 1.23 ms | 1.02 ms | **878.9 audits/sec** | 5w / 50r | 6 accounts / 10 invoices (5 GAAP buckets), 0c AR/CECL drift ($51,800.00 open / $4,852.75 CECL / $46,947.25 net), DSO 32.4d, 3 credit holds, 5 collections, terminal (5,471 B) |
| `promo_auditor` | 3.00 ms | 5.28 ms | 2.60 ms | **333.7 audits/sec** | 5w / 50r | 19 orders (15 promo / 3 stacked / 9 neg-margin), 5 codes, 0c Hamilton drift ($600.75 disc / $113.75 bleed / $763.93 30d saved), 3 actions, terminal (3,898 B) |
| `budget_variance` | 1.17 ms | 1.31 ms | 1.01 ms | **854.5 analyses/sec** | 5w / 50r | 8 P&L lines / 4 SKUs (FY26 YTD-Q3), 3-way 0c conservation (NI var -$15,420.40 / FY reforecast $154,971.60 / PV +$123k vol -$58.15k price), 6 drivers, terminal (6,286 B) |
| `supplier_scorecard` | 1.78 ms | 1.94 ms | 1.54 ms | **562.1 audits/sec** | 5w / 50r | 14 POs / 4 suppliers (11/14 OTIF, avg 80.5/100), 0c creep & 100-pt conservation ($1,156.50 overcharge / $988.90 defect / $2,145.40 recoverable), 3 actions, terminal (3,815 B) |
| `payroll_burden` | 1.56 ms | 1.73 ms | 1.36 ms | **642.1 audits/sec** | 5w / 50r | 6 employees (5.5 FTE / 5 depts), 0c conservation & balanced journal (5 lines, $36,552.00 gross / $5,991.86 burden / $42,543.86 loaded), LER 9.33x, terminal (5,842 B) |
| `shipping_auditor` | 2.04 ms | 2.17 ms | 1.77 ms | **489.6 audits/sec** | 5w / 50r | 16 shipments / 4 carriers (3 DIM traps +33 lb air), 0c conservation ($537.00 billed / $149.60 refunds / $55.50 opt / $205.10 recoverable), 5 tickets / 5 actions, terminal (4,511 B) |

*Total suite wall time: `128.88s` (`full` mode, `34` workloads, recorded `2026-12-07T19:38:29Z`).*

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
| **Recorded (UTC)** | `2026-12-07T19:38:29Z` |

---

## Workload Breakdown

- **`cold_import_ms`** — Subprocess cold `import omni_one` (PEP 562 lazy exports). (Isolated Python subprocess via `python3 -c`; measured median 17.38 ms, p95 19.11 ms, min 16.67 ms, throughput 57.5 imports/sec.)
- **`omnichannel_ingest_rows_per_sec`** — Multi-channel Shopify + Etsy + Stripe CSV ingest. (1,500 CSV rows (40% Shopify, 30% Etsy, 30% Stripe payouts); measured median 165.0 ms, p95 170.4 ms, min 159.5 ms, throughput 9,090 rows/sec.)
- **`daily_close_with_vcp_ms`** — Full `build_daily_close()` + VCP v1 proof sealing. (Seed-42 shop: briefing, scenarios, SKU P&L, playbooks, VCP proof; measured median 210.1 ms, p95 248.4 ms, min 202.4 ms, throughput 4.8 closes/sec.)
- **`vcp_merkle_tree_500_claims_ms`** — RFC-6962 Merkle root over 500 JCS-normalized claims. (500 claims -> 500 leaf hashes + 9-level binary SHA-256 tree; measured median 9.81 ms, p95 11.40 ms, min 9.02 ms, throughput 102.0 trees/sec.)
- **`vcp_selective_disclosure_verify_per_sec`** — `prove_claim` + `verify_merkle_proof` roundtrips/sec. (500-claim tree (depth 9), 12 roundtrips/sample; measured median 1.19 ms, p95 1.62 ms, min 1.08 ms, throughput 841.0 roundtrips/sec.)
- **`morning_brief_html_ms`** — Zero-CDN `morning_brief.html` render (3 inline SVGs). (Single-file HTML (26,885 bytes, strict CSP, zero CDN); measured median 0.675 ms, p95 0.753 ms, min 0.585 ms, throughput 1,482 renders/sec.)
- **`accounting_ledger`** — Double-entry Decimal journal + QBO/Xero/Beancount export. (8 balanced entries (exact Decimal cents) -> QBO+Xero+Beancount (4,675 B); measured median 0.451 ms, p95 0.549 ms, min 0.390 ms, throughput 2,215 ledgers/sec.)
- **`close_diff`** — Profit variance bridge + VCP hash-chain audit (`diff_closes`). (Demo pair bridge ($0.00 residual), 5 SKU movers, VCP chain verified; measured median 0.414 ms, p95 0.574 ms, min 0.349 ms, throughput 2,417 diffs/sec.)
- **`audit_packet_zip`** — 13-file deterministic audit ZIP + RFC-6962 Merkle root + verify. (13-file ZIP (37,320 B) + packet_merkle_root + 8/8 verify; measured median 13.26 ms, p95 15.21 ms, min 12.26 ms, throughput 75.4 packets/sec.)
- **`fx_normalize`** — Cross-border 4-currency FX normalization + 5-point sensitivity. (gmv/fees=EUR, ship=GBP, cogs=CNY -> USD; 5-pt matrix, 0 minor residual; measured median 0.972 ms, p95 1.09 ms, min 0.793 ms, throughput 1,029 normalizations/sec.)
- **`margin_sentinel`** — 14-day Margin Sentinel (Median/MAD/IQR/OLS + 6 detectors + VCP). (14-day series, 6 detectors, 13 VCP links verified, 3 alerts; measured median 1.03 ms, p95 1.11 ms, min 0.893 ms, throughput 971.4 analyses/sec.)
- **`notify_formats`** — All 4 notification channels (`slack`, `discord`, `teams`, `email`). (4-channel sweep (Slack Block Kit, Discord Embed, Teams Card, Email HTML/Text); measured median 1.37 ms, p95 1.60 ms, min 1.17 ms, throughput 2,927 payloads/sec.)
- **`fee_auditor`** — Marketplace fee overcharge audit + dispute ticket generation. (10 multi-channel orders (Etsy/Shopify/Stripe), 4 overcharges, 2 tickets; measured median 0.638 ms, p95 0.725 ms, min 0.540 ms, throughput 1,567 audits/sec.)
- **`portfolio_consolidator`** — 3-shop cross-border consolidation + RFC-6962 Merkle rollup + verify. (3 shops (USD+EUR+GBP -> USD), portfolio_merkle_root, 10/10 verify; measured median 3.61 ms, p95 4.12 ms, min 3.27 ms, throughput 277.1 rollups/sec.)
- **`cash_runway`** — 30-day working-capital runway + 4-term supplier what-if + cent conservation. (30-day squeeze scenario, 4-term what-if sweep, 30/30 days conserved, 4 alerts; measured median 1.07 ms, p95 1.18 ms, min 0.929 ms, throughput 935.4 simulations/sec.)
- **`cohort_ltv`** — Privacy-safe cohort retention, 6-segment RFM/LTV & win-back queue. (36 customers / 75 orders (4 cohorts), 6 RFM segments, 11 win-back targets, SHA-256 PII redacted; measured median 15.56 ms, p95 16.58 ms, min 14.29 ms, throughput 64.2 analyses/sec.)
- **`tax_season`** — IRS Form 1099-K <-> Schedule C reconciliation + 1040-ES + CSV export. (12 annual closes, 0-cent residual, 4-quarter 1040-ES conserved, CSV (35 rows, 4,814 B); measured median 0.969 ms, p95 1.10 ms, min 0.846 ms, throughput 1,032 reconciliations/sec.)
- **`pricing_optimizer`** — Unit-economics SKU pricing, Lerner elasticity & 2-pack/3-pack bundles. (4 SKUs (3 raise, 1 hold), break-even/floor/target + Lerner + 2pk/3pk (4 bundles); measured median 13.86 ms, p95 14.59 ms, min 13.00 ms, throughput 72.2 optimizations/sec.)
- **`landed_cost`** — Hamilton exact landed-cost apportionment, margin illusion & 4-pt tariff shield. (4 SKUs (280 units), 0c apportionment residual, 4-pt tariff stress, 4-SKU catalog patch; measured median 1.09 ms, p95 1.33 ms, min 0.895 ms, throughput 916.2 shipments/sec.)
- **`dead_stock`** — Dead-stock aging, carrying-cost bleed & 5-tier markdown liquidation planner. (6 SKUs (658 units), all 5 classes, capital conserved, carrying bleed + 5-tier ladders (4 actionable); measured median 1.35 ms, p95 1.54 ms, min 1.20 ms, throughput 739.4 analyses/sec.)
- **`ad_roas`** — Multi-channel ad-spend POAS, break-even ROAS & zero-sum Hamilton reallocation. (6 campaigns (6 channels), all 4 verdicts, 0c Hamilton drift (3 out -> 2 in), +$13,585.24/30d lift; measured median 0.813 ms, p95 0.903 ms, min 0.705 ms, throughput 1,230 analyses/sec.)
- **`cfo_orchestrator`** — 10-engine Autonomous CFO brief + RFC-6962 Merkle seal + strict-CSP HTML + verify. (10 engines, cfo_brief_merkle_root (10/10 proofs), 8/8 verify, 10 actions conserved, HTML (19,757 B, strict CSP, zero CDN); measured median 257.3 ms, p95 266.1 ms, min 253.7 ms, throughput 3.9 briefs/sec.)
- **`subscription_metrics`** — Subscription MRR/ARR waterfall, NRR/GRR retention & dunning recovery. (15 accounts (3 plans), 0c MRR drift ($1,066.00 MRR / $12,792.00 ARR), NRR 113.99% / GRR 93.12%, 3 dunning, terminal (3,336 B); measured median 0.958 ms, p95 1.04 ms, min 0.818 ms, throughput 1,043 analyses/sec.)
- **`nexus_monitor`** — US 50-state (+DC) Wayfair economic sales-tax nexus audit & exposure queue. (51 jurisdictions (9 active, 2,126 orders), 0c sales drift, 2 triggered / 2 approaching, $14,791.68 exposure, terminal (4,348 B); measured median 1.06 ms, p95 1.21 ms, min 0.929 ms, throughput 946.2 audits/sec.)
- **`payout_reconciler`** — Multi-processor payout <-> bank settlement reconciliation & balanced clearing journal. (5 batches (4 processors), 0c drift ($19,595.56 expected / $16,551.91 bank), balanced journal (10 lines), 4 exceptions, terminal (6,684 B); measured median 1.17 ms, p95 1.38 ms, min 1.01 ms, throughput 857.9 reconciliations/sec.)
- **`chargeback_shield`** — Visa VAMP / Mastercard ECP chargeback compliance & privacy-safe return-fraud shield. (350 orders / 4 disputes (114 bps) / 9 returns, Visa VAMP BREACH / MC ECP BREACH, 0c loss drift ($1,584.00), PII redacted, terminal (3,996 B); measured median 1.94 ms, p95 2.44 ms, min 1.70 ms, throughput 515.8 audits/sec.)
- **`financial_statements`** — GAAP 3-statement package (P&L, BS, ASC 230 CF), 4-way 0c tie-out & strict-CSP HTML lender pack. (4/4 0c GAAP tie-out (NI $56,627.60 / Assets $467,360.00 / Cash $168,360.00), HTML (20,474 B, strict CSP, zero CDN), terminal (7,246 B); measured median 1.61 ms, p95 1.95 ms, min 1.43 ms, throughput 622.2 packages/sec.)
- **`warehouse_rebalancer`** — Multi-warehouse statistical safety stock, min-cost positive-ROI transfer planner & conservation. (4 nodes / 4 SKUs (16 cells), 4->0 critical stockouts, 5 transfers (1,350 u, 0 drift), $32,602.00 net ROI (20.20x), terminal (5,906 B); measured median 1.87 ms, p95 2.10 ms, min 1.67 ms, throughput 535.9 plans/sec.)
- **`ar_aging`** — B2B wholesale AR aging, DSO, ASC 326 CECL bad-debt allowance & credit-hold shield. (6 accounts / 10 invoices (5 GAAP buckets), 0c AR/CECL drift ($51,800.00 open / $4,852.75 CECL / $46,947.25 net), DSO 32.4d, 3 credit holds, 5 collections, terminal (5,471 B); measured median 1.14 ms, p95 1.23 ms, min 1.02 ms, throughput 878.9 audits/sec.)
- **`promo_auditor`** — Promo, coupon leak & discount-stacking margin-erosion auditor (Hamilton 0c conservation). (19 orders (15 promo / 3 stacked / 9 neg-margin), 5 codes, 0c Hamilton drift ($600.75 disc / $113.75 bleed / $763.93 30d saved), 3 actions, terminal (3,898 B); measured median 3.00 ms, p95 5.28 ms, min 2.60 ms, throughput 333.7 audits/sec.)
- **`budget_variance`** — FP&A operating Budget-vs-Actuals, SKU price/volume decomposition & FY reforecast (3-way 0c conservation). (8 P&L lines / 4 SKUs (FY26 YTD-Q3), 3-way 0c conservation (NI var -$15,420.40 / FY reforecast $154,971.60 / PV +$123k vol -$58.15k price), 6 drivers, terminal (6,286 B); measured median 1.17 ms, p95 1.31 ms, min 1.01 ms, throughput 854.5 analyses/sec.)
- **`supplier_scorecard`** — Supplier OTIF/fill/defect 100-point weighted scorecard & unit cost-creep auditor (0c drift). (14 POs / 4 suppliers (11/14 OTIF, avg 80.5/100), 0c creep & 100-pt conservation ($1,156.50 overcharge / $988.90 defect / $2,145.40 recoverable), 3 actions, terminal (3,815 B); measured median 1.78 ms, p95 1.94 ms, min 1.54 ms, throughput 562.1 audits/sec.)
- **`payroll_burden`** — Employer payroll burden, wage-cap FICA/FUTA, marginal commissions, LER & balanced accrual journal (0c drift). (6 employees (5.5 FTE / 5 depts), 0c conservation & balanced journal (5 lines, $36,552.00 gross / $5,991.86 burden / $42,543.86 loaded), LER 9.33x, terminal (5,842 B); measured median 1.56 ms, p95 1.73 ms, min 1.36 ms, throughput 642.1 audits/sec.)
- **`shipping_auditor`** — Parcel carrier invoice, DIM-weight trap & Guaranteed Service Refund (GSR) auditor (0c drift). (16 shipments / 4 carriers (3 DIM traps +33 lb air), 0c conservation ($537.00 billed / $149.60 refunds / $55.50 opt / $205.10 recoverable), 5 tickets / 5 actions, terminal (4,511 B); measured median 2.04 ms, p95 2.17 ms, min 1.77 ms, throughput 489.6 audits/sec.)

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
| `financial_statements` | `src/omni_one/packs/financial_statements.py` (`make_demo_financial_period`, `build_financial_statements`, `render_financial_statements_terminal`) |
| `warehouse_rebalancer` | `src/omni_one/packs/warehouse_rebalancer.py` (`make_demo_warehouse_network`, `plan_warehouse_rebalance`, `render_rebalance_terminal`) |
| `ar_aging` | `src/omni_one/packs/ar_aging.py` (`make_demo_ar_ledger`, `audit_ar_aging`, `render_ar_aging_terminal`) |
| `promo_auditor` | `src/omni_one/packs/promo_auditor.py` (`make_demo_promo_orders`, `audit_promo_margins`, `render_promo_terminal`) |
| `budget_variance` | `src/omni_one/packs/budget_variance.py` (`make_demo_budget_plan`, `analyze_budget_variance`, `render_budget_terminal`) |
| `supplier_scorecard` | `src/omni_one/packs/supplier_scorecard.py` (`make_demo_supplier_pos`, `audit_supplier_scorecards`, `render_supplier_terminal`) |
| `payroll_burden` | `src/omni_one/packs/payroll_burden.py` (`make_demo_payroll_roster`, `audit_payroll_burden`, `render_payroll_terminal`) |
| `shipping_auditor` | `src/omni_one/packs/shipping_auditor.py` (`make_demo_shipping_invoices`, `audit_shipping_invoices`, `render_shipping_terminal`) |

---

## Methodology

1. **Monotonic Wall-Clock Timing:** Every measured sample uses `time.perf_counter()` (highest-resolution monotonic clock available on the host OS). For `cold_import_ms`, timing happens inside a fresh Python subprocess so module import caches (`sys.modules`) start completely cold on every sample.
2. **Isolated Warmups & GC Hygiene:** Each in-process workload executes explicit warmup passes before recording timed rounds and invokes `gc.collect()` between measured rounds to avoid cross-sample garbage-collection jitter.
3. **Percentile Calculation:** `Median` is exact `statistics.median`; `p95` uses linear interpolation (`R-7`) across sorted sample latencies. Throughput is computed from the median latency (`work_units / (median_ms / 1000)`).
4. **Deterministic Synthetic Inputs & Sandboxed Storage:** All multi-channel CSVs, demo shop folders, 500-claim VCP trees, 14-day sentinel series, multi-channel fee streams, 3-shop cross-border portfolios, 30-day working-capital runway scenarios, 4-month multi-channel customer cohort histories, 12-close annual 1099-K tax-season inputs, golden 4-SKU unit-economics closes, 4-SKU multi-category import shipments, 6-SKU multi-class inventory aging snapshots, 6-campaign multi-channel ad-spend fixtures, full 10-engine Autonomous CFO brief demo packs, 15-account DTC subscription ledgers, trailing-12-month US multi-state order datasets, multi-processor payout & bank settlement datasets, 350-order Visa VAMP / Mastercard ECP chargeback & return event streams, quarterly GAAP 3-statement financial periods, 4-node / 4-SKU multi-warehouse inventory networks, 6-account / 10-invoice B2B wholesale AR ledgers, 19-order Q4 promo/coupon stacking & leak streams, 8-line / 4-SKU FY2026 YTD-Q3 FP&A operating budget plans, 14-PO / 4-supplier OTIF & unit cost-creep procurement streams, 6-employee (5.5 FTE) monthly employer payroll burden & marginal-commission rosters, and 16-shipment / 4-carrier parcel invoice, DIM-weight & GSR batches are generated deterministically inside an ephemeral `tempfile.TemporaryDirectory()`. `OMNI_DATA_DIR` and `DUCKDB_PATH` are isolated to the temporary directory and restored on exit so running benchmarks never modifies repository state.
5. **Zero-LLM-Arithmetic Verification:** Every timed call asserts domain invariants (exact ingested row counts, golden `true_profit == 169.09`, 64-hex-char SHA-256 Merkle roots, valid inclusion proofs, `<55 KB` strict-CSP HTML, exact balanced Decimal cent debits/credits, `$0.00` close-diff bridge residual, 13-file deterministic ZIP + 8/8 verification, 0 minor-unit FX/portfolio P&L residuals, intact VCP hash chains, exact fee overcharge cents & dispute tickets, 10/10 portfolio rollup verification, 30/30 per-day exact-cent runway conservation + 4-term supplier what-if sweep, SHA-256 PII-redacted 36-customer/75-order cohort & 6-segment RFM partition conservation, `reconciliation_verified is True` + `0`-cent Schedule C residual + exact 4-quarter Form 1040-ES cent conservation + CPA CSV export, 4-SKU break-even/floor/target ordering + constant-elasticity Lerner non-regression + shipping-amortized 2-pack/3-pack bundle savings, `apportionment_verified is True` + `0`-cent Hamilton apportionment residual + 4-point tariff stress monotonicity + 4-SKU `cost_catalog_patch`, `capital_conservation_verified is True` + all 5 aging classifications + carrying-cost bleed + 5-tier cash-positive liquidation markdown ladders, `budget_conservation_verified is True` + all 4 POAS verdicts + zero-sum Hamilton reallocation + positive 30-day profit lift, 10-engine `cfo_orchestrator` `cfo_brief_merkle_root` + 10/10 RFC-6962 inclusion proofs + `impact_conservation_verified is True` + strict-CSP zero-CDN HTML rendering, `subscription_metrics` `mrr_conservation_verified is True` + `ending_mrr_cents == 106600` + `arr_cents == 1279200` + NRR/GRR bounds + terminal report rendering, `nexus_monitor` `sales_conservation_verified is True` + `jurisdiction_count == 51` + `triggered_count == 2` + `total_estimated_exposure_cents == 1479168` + terminal report rendering, `payout_reconciler` `reconciliation_conservation_verified is True` + `clearing_journal_balanced is True` + `total_expected_payout_cents == 1959556` + `total_bank_deposited_cents == 1655191` + terminal report rendering, `chargeback_shield` `loss_conservation_verified is True` + `pii_redacted is True` + `dispute_rate_bps == 114` + `total_combined_loss_cents == 158400` + `visa_vamp_status == 'BREACH'` + terminal report rendering, `financial_statements` `three_statement_tied_out is True` + `balance_sheet_balanced is True` + `net_income_cents == 5662760` + `total_assets_cents == 46736000` + `len(html_report) > 5000` strict-CSP zero-CDN HTML + terminal report rendering, `warehouse_rebalancer` `unit_conservation_verified is True` + `financial_conservation_verified is True` + `total_units_transferred == 1350` + `total_net_roi_cents == 3260200` + `transfer_count == 5` + terminal report rendering, `ar_aging` `ar_conservation_verified is True` + `allowance_conservation_verified is True` + `total_open_ar_cents == 5180000` + `bad_debt_allowance_cents == 485275` + `net_realizable_ar_cents == 4694725` + terminal report rendering, `promo_auditor` `discount_conservation_verified is True` + `profit_conservation_verified is True` + `total_discount_cents == 60075` + `negative_margin_bleed_cents == 11375` + `projected_30d_margin_saved_cents == 76393` + terminal report rendering, `budget_variance` `variance_conservation_verified is True` + `pv_conservation_verified is True` + `reforecast_conservation_verified is True` + `net_income_variance_cents == -1542040` + `full_year_reforecast_net_income_cents == 15497160` + terminal report rendering, `supplier_scorecard` `creep_conservation_verified is True` + `score_conservation_verified is True` + `total_overcharge_cents == 115650` + `total_defect_loss_cents == 98890` + `total_recoverable_cents == 214540` + terminal report rendering, `payroll_burden` `payroll_conservation_verified is True` + `journal_balanced is True` + `total_fully_loaded_cents == 4254386` + `total_gross_pay_cents == 3655200` + `total_employer_burden_cents == 599186` + terminal report rendering, and `shipping_auditor` `shipping_conservation_verified is True` + `total_billed_cents == 53700` + `total_claimable_refund_cents == 14960` + `total_optimization_savings_cents == 5550` + `total_recoverable_cents == 20510` + terminal report rendering) so fast failures cannot masquerade as fast performance.

### Design Drivers

- **Sub-20 ms cold start & Quad-Facade modular architecture:** `src/omni_one/__init__.py` uses PEP 562 `__getattr__` lazy exports paired with thin MCP, CLI, REST API, and Python SDK entrypoint facades ([`ADR-0008`](./adr/0008-modular-cli-and-mcp-facades.md), [`ADR-0009`](./adr/0009-triple-facade-api-modularization.md), [`ADR-0011`](./adr/0011-quad-facade-sdk-and-cfo-orchestration.md)) so importing `omni_one` avoids eagerly loading FastAPI, DuckDB, pandas, or matplotlib.
- **End-to-end daily close & 10-engine Autonomous CFO orchestration timing:** `daily_close_with_vcp_ms` measures the complete default close path (4-layer pipeline, matplotlib summary chart, scenario engine, SKU P&L, profit playbooks, and RFC-6962 VCP sealing), while `cfo_orchestrator` measures the full fan-out/fan-in orchestration of all 10 deterministic engines, RFC-6962 `cfo_brief_merkle_root` + 10/10 inclusion proofs, strict-CSP zero-CDN executive HTML rendering, and independent `verify_cfo_brief()` tamper verification ([`ADR-0011`](./adr/0011-quad-facade-sdk-and-cfo-orchestration.md)).
- **Pure-Python integer/Decimal accounting, Hamilton apportionment & cryptographic verification:** All v2.2–v3.6 sidecar engines (`accounting_ledger`, `close_diff`, `audit_packet_zip`, `fx_normalize`, `margin_sentinel`, `notify_formats`, `fee_auditor`, `portfolio_consolidator`, `cash_runway`, `cohort_ltv`, `tax_season`, `pricing_optimizer`, `landed_cost`, `dead_stock`, `ad_roas`, `cfo_orchestrator`, `subscription_metrics`, `nexus_monitor`, `payout_reconciler`, `chargeback_shield`, `financial_statements`, `warehouse_rebalancer`, `ar_aging`, `promo_auditor`, `budget_variance`, `supplier_scorecard`, `payroll_burden`, `shipping_auditor`) execute in pure Python stdlib with exact `Decimal` / `Fraction` integer minor-unit arithmetic ([`ADR-0010`](./adr/0010-exact-apportionment-and-zero-penny-drift.md), [`ADR-0012`](./adr/0012-recurring-revenue-and-economic-nexus.md), [`ADR-0013`](./adr/0013-payout-reconciliation-and-chargeback-shield.md), [`ADR-0014`](./adr/0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md), [`ADR-0015`](./adr/0015-b2b-ar-aging-and-promo-margin-auditor.md), [`ADR-0016`](./adr/0016-fpa-budget-variance-and-supplier-scorecard.md), [`ADR-0017`](./adr/0017-payroll-burden-and-shipping-dim-auditor.md)) and RFC-6962 / RFC-8785 cryptographic sealing—delivering sub-millisecond to low-millisecond latencies with zero LLM token spend.
- **Related architecture decisions:** See [`docs/adr/README.md`](./adr/README.md) (`ADR-0001`..`ADR-0017`), including [`ADR-0005`](./adr/0005-self-verifying-audit-packets.md), [`ADR-0006`](./adr/0006-robust-mad-iqr-margin-sentinel.md), [`ADR-0007`](./adr/0007-portfolio-merkle-consolidation.md), [`ADR-0008`](./adr/0008-modular-cli-and-mcp-facades.md), [`ADR-0009`](./adr/0009-triple-facade-api-modularization.md), [`ADR-0010`](./adr/0010-exact-apportionment-and-zero-penny-drift.md), [`ADR-0011`](./adr/0011-quad-facade-sdk-and-cfo-orchestration.md), [`ADR-0012`](./adr/0012-recurring-revenue-and-economic-nexus.md), [`ADR-0013`](./adr/0013-payout-reconciliation-and-chargeback-shield.md), [`ADR-0014`](./adr/0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md), [`ADR-0015`](./adr/0015-b2b-ar-aging-and-promo-margin-auditor.md), [`ADR-0016`](./adr/0016-fpa-budget-variance-and-supplier-scorecard.md), and [`ADR-0017`](./adr/0017-payroll-burden-and-shipping-dim-auditor.md).

---

## Reproduce Locally

```bash
# Run the full 34-benchmark suite and print the ASCII summary table
PYTHONPATH=src python3 benchmarks/bench_suite.py

# Fast CI smoke run (<16s on 2 vCPU across all 34 benchmarks)
PYTHONPATH=src python3 benchmarks/bench_suite.py --quick

# Run a filtered subset of benchmarks (comma-separated substrings)
PYTHONPATH=src python3 benchmarks/bench_suite.py --quick --filter payroll_burden,shipping_auditor

# List all registered benchmark IDs
PYTHONPATH=src python3 benchmarks/bench_suite.py --list

# Regenerate this report and export structured JSON telemetry
PYTHONPATH=src python3 benchmarks/bench_suite.py --markdown docs/BENCHMARKS.md --json /tmp/omni_bench.json

# Run the automated benchmark smoke test
PYTHONPATH=src python3 -m pytest tests/unit/test_benchmarks_smoke.py -v
```
