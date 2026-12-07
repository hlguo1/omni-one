# Omni-One Performance Benchmarks

> **Measured, reproducible, offline wall-clock benchmarks across all 14 Omni-One v2.0–v2.5 deterministic engines: cold start, omnichannel ingestion, daily close + VCP v1 Merkle proofs, zero-CDN HTML, double-entry ledger, close diff, 13-file self-verifying audit packet ZIP, cross-border FX normalization, Margin Sentinel, multi-channel notifications, fee overcharge auditor, and multi-shop portfolio consolidation.**

All measurements below are captured directly by [`benchmarks/bench_suite.py`](../benchmarks/bench_suite.py) with `SELLER_LLM=mock` and `SELLER_MAX_LLM_USD=0.0` (zero network I/O, zero LLM token spend, zero third-party benchmark libraries).

---

## Summary Results

| Benchmark | Median | p95 | Min | Throughput | Warmup / Rounds | Workload Notes |
|---|---:|---:|---:|---:|---:|---|
| `cold_import_ms` | 16.21 ms | 16.89 ms | 15.77 ms | **61.7 imports/sec** | 2w / 10r | Isolated Python subprocess via `python3 -c` |
| `omnichannel_ingest_rows_per_sec` | 156.3 ms | 162.7 ms | 153.6 ms | **9,594 rows/sec** | 2w / 9r | 1,500 CSV rows (40% Shopify, 30% Etsy, 30% Stripe payouts) |
| `daily_close_with_vcp_ms` | 202.5 ms | 263.3 ms | 196.0 ms | **4.9 closes/sec** | 2w / 12r | Seed-42 shop: briefing, scenarios, SKU P&L, playbooks, VCP proof |
| `vcp_merkle_tree_500_claims_ms` | 9.59 ms | 10.54 ms | 8.34 ms | **104.3 trees/sec** | 5w / 40r | 500 claims -> 500 leaf hashes + 9-level binary SHA-256 tree |
| `vcp_selective_disclosure_verify_per_sec` | 1.09 ms | 1.19 ms | 1.02 ms | **914.0 roundtrips/sec** | 3w / 30r | 500-claim tree (depth 9), 12 roundtrips/sample |
| `morning_brief_html_ms` | 0.643 ms | 0.770 ms | 0.552 ms | **1,556 renders/sec** | 5w / 60r | Single-file HTML (26,885 bytes, strict CSP, zero CDN) |
| `accounting_ledger` | 0.449 ms | 0.559 ms | 0.386 ms | **2,228 ledgers/sec** | 5w / 50r | 8 balanced entries (exact Decimal cents) -> QBO+Xero+Beancount (4,675 B) |
| `close_diff` | 0.419 ms | 0.599 ms | 0.348 ms | **2,386 diffs/sec** | 5w / 50r | Demo pair bridge ($0.00 residual), 5 SKU movers, VCP chain verified |
| `audit_packet_zip` | 12.81 ms | 14.19 ms | 12.02 ms | **78.0 packets/sec** | 2w / 20r | 13-file ZIP (37,320 B) + packet_merkle_root + 8/8 verify |
| `fx_normalize` | 0.988 ms | 1.18 ms | 0.817 ms | **1,012 normalizations/sec** | 5w / 50r | gmv/fees=EUR, ship=GBP, cogs=CNY -> USD; 5-pt matrix, 0 minor residual |
| `margin_sentinel` | 1.04 ms | 1.23 ms | 0.927 ms | **958.5 analyses/sec** | 5w / 50r | 14-day series, 6 detectors, 13 VCP links verified, 3 alerts |
| `notify_formats` | 1.31 ms | 1.45 ms | 1.14 ms | **3,055 payloads/sec** | 5w / 50r | 4-channel sweep (Slack Block Kit, Discord Embed, Teams Card, Email HTML/Text) |
| `fee_auditor` | 0.633 ms | 0.768 ms | 0.542 ms | **1,581 audits/sec** | 5w / 50r | 10 multi-channel orders (Etsy/Shopify/Stripe), 4 overcharges, 2 tickets |
| `portfolio_consolidator` | 3.76 ms | 4.32 ms | 3.37 ms | **266.2 rollups/sec** | 3w / 30r | 3 shops (USD+EUR+GBP -> USD), portfolio_merkle_root, 10/10 verify |

*Total suite wall time: `41.36s` (`full` mode, `14` workloads, recorded `2026-12-07T05:11:53Z`).*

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
| **Recorded (UTC)** | `2026-12-07T05:11:53Z` |

---

## Workload Breakdown

- **`cold_import_ms`** — Subprocess cold `import omni_one` (PEP 562 lazy exports). (Isolated Python subprocess via `python3 -c`; measured median 16.21 ms, p95 16.89 ms, min 15.77 ms, throughput 61.7 imports/sec.)
- **`omnichannel_ingest_rows_per_sec`** — Multi-channel Shopify + Etsy + Stripe CSV ingest. (1,500 CSV rows (40% Shopify, 30% Etsy, 30% Stripe payouts); measured median 156.3 ms, p95 162.7 ms, min 153.6 ms, throughput 9,594 rows/sec.)
- **`daily_close_with_vcp_ms`** — Full `build_daily_close()` + VCP v1 proof sealing. (Seed-42 shop: briefing, scenarios, SKU P&L, playbooks, VCP proof; measured median 202.5 ms, p95 263.3 ms, min 196.0 ms, throughput 4.9 closes/sec.)
- **`vcp_merkle_tree_500_claims_ms`** — RFC-6962 Merkle root over 500 JCS-normalized claims. (500 claims -> 500 leaf hashes + 9-level binary SHA-256 tree; measured median 9.59 ms, p95 10.54 ms, min 8.34 ms, throughput 104.3 trees/sec.)
- **`vcp_selective_disclosure_verify_per_sec`** — `prove_claim` + `verify_merkle_proof` roundtrips/sec. (500-claim tree (depth 9), 12 roundtrips/sample; measured median 1.09 ms, p95 1.19 ms, min 1.02 ms, throughput 914.0 roundtrips/sec.)
- **`morning_brief_html_ms`** — Zero-CDN `morning_brief.html` render (3 inline SVGs). (Single-file HTML (26,885 bytes, strict CSP, zero CDN); measured median 0.643 ms, p95 0.770 ms, min 0.552 ms, throughput 1,556 renders/sec.)
- **`accounting_ledger`** — Double-entry Decimal journal + QBO/Xero/Beancount export. (8 balanced entries (exact Decimal cents) -> QBO+Xero+Beancount (4,675 B); measured median 0.449 ms, p95 0.559 ms, min 0.386 ms, throughput 2,228 ledgers/sec.)
- **`close_diff`** — Profit variance bridge + VCP hash-chain audit (`diff_closes`). (Demo pair bridge ($0.00 residual), 5 SKU movers, VCP chain verified; measured median 0.419 ms, p95 0.599 ms, min 0.348 ms, throughput 2,386 diffs/sec.)
- **`audit_packet_zip`** — 13-file deterministic audit ZIP + RFC-6962 Merkle root + verify. (13-file ZIP (37,320 B) + packet_merkle_root + 8/8 verify; measured median 12.81 ms, p95 14.19 ms, min 12.02 ms, throughput 78.0 packets/sec.)
- **`fx_normalize`** — Cross-border 4-currency FX normalization + 5-point sensitivity. (gmv/fees=EUR, ship=GBP, cogs=CNY -> USD; 5-pt matrix, 0 minor residual; measured median 0.988 ms, p95 1.18 ms, min 0.817 ms, throughput 1,012 normalizations/sec.)
- **`margin_sentinel`** — 14-day Margin Sentinel (Median/MAD/IQR/OLS + 6 detectors + VCP). (14-day series, 6 detectors, 13 VCP links verified, 3 alerts; measured median 1.04 ms, p95 1.23 ms, min 0.927 ms, throughput 958.5 analyses/sec.)
- **`notify_formats`** — All 4 notification channels (`slack`, `discord`, `teams`, `email`). (4-channel sweep (Slack Block Kit, Discord Embed, Teams Card, Email HTML/Text); measured median 1.31 ms, p95 1.45 ms, min 1.14 ms, throughput 3,055 payloads/sec.)
- **`fee_auditor`** — Marketplace fee overcharge audit + dispute ticket generation. (10 multi-channel orders (Etsy/Shopify/Stripe), 4 overcharges, 2 tickets; measured median 0.633 ms, p95 0.768 ms, min 0.542 ms, throughput 1,581 audits/sec.)
- **`portfolio_consolidator`** — 3-shop cross-border consolidation + RFC-6962 Merkle rollup + verify. (3 shops (USD+EUR+GBP -> USD), portfolio_merkle_root, 10/10 verify; measured median 3.76 ms, p95 4.32 ms, min 3.37 ms, throughput 266.2 rollups/sec.)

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

---

## Methodology

1. **Monotonic Wall-Clock Timing:** Every measured sample uses `time.perf_counter()` (highest-resolution monotonic clock available on the host OS). For `cold_import_ms`, timing happens inside a fresh Python subprocess so module import caches (`sys.modules`) start completely cold on every sample.
2. **Isolated Warmups & GC Hygiene:** Each in-process workload executes explicit warmup passes before recording timed rounds and invokes `gc.collect()` between measured rounds to avoid cross-sample garbage-collection jitter.
3. **Percentile Calculation:** `Median` is exact `statistics.median`; `p95` uses linear interpolation (`R-7`) across sorted sample latencies. Throughput is computed from the median latency (`work_units / (median_ms / 1000)`).
4. **Deterministic Synthetic Inputs & Sandboxed Storage:** All multi-channel CSVs, demo shop folders, 500-claim VCP trees, 14-day sentinel series, multi-channel fee streams, and 3-shop cross-border portfolios are generated deterministically inside an ephemeral `tempfile.TemporaryDirectory()`. `OMNI_DATA_DIR` and `DUCKDB_PATH` are isolated to the temporary directory and restored on exit so running benchmarks never modifies repository state.
5. **Zero-LLM-Arithmetic Verification:** Every timed call asserts domain invariants (exact ingested row counts, golden `true_profit == 169.09`, 64-hex-char SHA-256 Merkle roots, valid inclusion proofs, `<55 KB` strict-CSP HTML, exact balanced Decimal cent debits/credits, `$0.00` close-diff bridge residual, 13-file deterministic ZIP + 8/8 verification, 0 minor-unit FX/portfolio P&L residuals, intact VCP hash chains, exact fee overcharge cents & dispute tickets, and 10/10 portfolio rollup verification) so fast failures cannot masquerade as fast performance.

### Design Drivers

- **Sub-20 ms cold start:** `src/omni_one/__init__.py` uses PEP 562 `__getattr__` lazy exports so importing `omni_one` avoids eagerly loading FastAPI, DuckDB, pandas, or matplotlib.
- **End-to-end daily close timing:** `daily_close_with_vcp_ms` measures the complete default close path (4-layer pipeline, matplotlib summary chart, scenario engine, SKU P&L, profit playbooks, and RFC-6962 VCP sealing) rather than a stripped-down microbenchmark.
- **Pure-Python integer/Decimal accounting & cryptographic verification:** All v2.2–v2.5 engines (`accounting_ledger`, `close_diff`, `audit_packet_zip`, `fx_normalize`, `margin_sentinel`, `notify_formats`, `fee_auditor`, `portfolio_consolidator`) execute in pure Python stdlib with exact `Decimal` / integer minor-unit arithmetic and RFC-6962 / RFC-8785 cryptographic sealing—delivering sub-millisecond to low-millisecond latencies with zero LLM token spend.
- **Related architecture decisions:** See [`docs/adr/README.md`](./adr/README.md) (`ADR-0001`..`ADR-0007`), including [`ADR-0005`](./adr/0005-self-verifying-audit-packets.md), [`ADR-0006`](./adr/0006-robust-mad-iqr-margin-sentinel.md), and [`ADR-0007`](./adr/0007-portfolio-merkle-consolidation.md).

---

## Reproduce Locally

```bash
# Run the full 14-benchmark suite and print the ASCII summary table
PYTHONPATH=src python3 benchmarks/bench_suite.py

# Fast CI smoke run (<15s on 2 vCPU across all 14 benchmarks)
PYTHONPATH=src python3 benchmarks/bench_suite.py --quick

# Run a filtered subset of benchmarks (comma-separated substrings)
PYTHONPATH=src python3 benchmarks/bench_suite.py --quick --filter fee_auditor,portfolio_consolidator

# List all registered benchmark IDs
PYTHONPATH=src python3 benchmarks/bench_suite.py --list

# Regenerate this report and export structured JSON telemetry
PYTHONPATH=src python3 benchmarks/bench_suite.py --markdown docs/BENCHMARKS.md --json /tmp/omni_bench.json

# Run the automated benchmark smoke test
PYTHONPATH=src python3 -m pytest tests/unit/test_benchmarks_smoke.py -v
```
