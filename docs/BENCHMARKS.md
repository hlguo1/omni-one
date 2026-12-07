# Omni-One Performance Benchmarks

> **Measured, reproducible, offline wall-clock benchmarks for Omni-One's deterministic pipeline, omnichannel ingestion, Verifiable Close Protocol (VCP v1), and zero-CDN HTML rendering.**

All measurements below are captured directly by [`benchmarks/bench_suite.py`](../benchmarks/bench_suite.py) with `SELLER_LLM=mock` and `SELLER_MAX_LLM_USD=0.0` (zero network I/O, zero LLM token spend, zero third-party benchmark libraries).

---

## Summary Results

| Benchmark | Median | p95 | Min | Throughput | Warmup / Rounds | Workload Notes |
|---|---:|---:|---:|---:|---:|---|
| `cold_import_ms` | 16.05 ms | 17.86 ms | 15.32 ms | **62.3 imports/sec** | 2w / 10r | Isolated Python subprocess via `python3 -c` |
| `omnichannel_ingest_rows_per_sec` | 164.9 ms | 176.3 ms | 161.1 ms | **9,096 rows/sec** | 2w / 9r | 1,500 CSV rows (40% Shopify, 30% Etsy, 30% Stripe payouts) |
| `daily_close_with_vcp_ms` | 205.0 ms | 216.3 ms | 198.3 ms | **4.9 closes/sec** | 2w / 12r | Seed-42 shop: briefing, scenarios, SKU P&L, playbooks, VCP proof |
| `vcp_merkle_tree_500_claims_ms` | 9.67 ms | 11.23 ms | 8.53 ms | **103.4 trees/sec** | 5w / 40r | 500 claims -> 500 leaf hashes + 9-level binary SHA-256 tree |
| `vcp_selective_disclosure_verify_per_sec` | 1.08 ms | 1.16 ms | 1.00 ms | **923.1 roundtrips/sec** | 3w / 30r | 500-claim tree (depth 9), 12 roundtrips/sample |
| `morning_brief_html_ms` | 0.636 ms | 0.716 ms | 0.528 ms | **1,571 renders/sec** | 5w / 60r | Single-file HTML (26,885 bytes, strict CSP, zero CDN) |

*Total suite wall time: `18.14s` (`full` mode, recorded `2026-12-07T02:34:40Z`).*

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
| **Recorded (UTC)** | `2026-12-07T02:34:40Z` |

---

## Workload Breakdown

- **`cold_import_ms`** — Subprocess cold `import omni_one` (PEP 562 lazy exports). (Isolated Python subprocess via `python3 -c`; measured median 16.05 ms, p95 17.86 ms, min 15.32 ms, throughput 62.3 imports/sec.)
- **`omnichannel_ingest_rows_per_sec`** — Multi-channel Shopify + Etsy + Stripe CSV ingest. (1,500 CSV rows (40% Shopify, 30% Etsy, 30% Stripe payouts); measured median 164.9 ms, p95 176.3 ms, min 161.1 ms, throughput 9,096 rows/sec.)
- **`daily_close_with_vcp_ms`** — Full `build_daily_close()` + VCP v1 proof sealing. (Seed-42 shop: briefing, scenarios, SKU P&L, playbooks, VCP proof; measured median 205.0 ms, p95 216.3 ms, min 198.3 ms, throughput 4.9 closes/sec.)
- **`vcp_merkle_tree_500_claims_ms`** — RFC-6962 Merkle root over 500 JCS-normalized claims. (500 claims -> 500 leaf hashes + 9-level binary SHA-256 tree; measured median 9.67 ms, p95 11.23 ms, min 8.53 ms, throughput 103.4 trees/sec.)
- **`vcp_selective_disclosure_verify_per_sec`** — `prove_claim` + `verify_merkle_proof` roundtrips/sec. (500-claim tree (depth 9), 12 roundtrips/sample; measured median 1.08 ms, p95 1.16 ms, min 1.00 ms, throughput 923.1 roundtrips/sec.)
- **`morning_brief_html_ms`** — Zero-CDN `morning_brief.html` render (3 inline SVGs). (Single-file HTML (26,885 bytes, strict CSP, zero CDN); measured median 0.636 ms, p95 0.716 ms, min 0.528 ms, throughput 1,571 renders/sec.)

### Source Modules Under Test

| Benchmark | Primary Code Paths |
|---|---|
| `cold_import_ms` | `src/omni_one/__init__.py` (PEP 562 `__getattr__` lazy imports) |
| `omnichannel_ingest_rows_per_sec` | `src/omni_one/packs/seller_os.py` (`ingest_seller_folder`), `src/omni_one/packs/omnichannel.py`, `src/omni_one/connectors/` |
| `daily_close_with_vcp_ms` | `src/omni_one/packs/seller_close.py` (`build_daily_close`), `src/omni_one/packs/unit_economics.py`, `src/omni_one/core/proof.py` |
| `vcp_merkle_tree_500_claims_ms` | `src/omni_one/core/proof.py` (`canonical_json`, `hash_leaf`, `merkle_root`) |
| `vcp_selective_disclosure_verify_per_sec` | `src/omni_one/core/proof.py` (`prove_claim`, `merkle_proof`, `verify_merkle_proof`) |
| `morning_brief_html_ms` | `src/omni_one/packs/digest_html.py` (`render_morning_brief_html`), `src/omni_one/packs/tax_cash_reserve.py` |

---

## Methodology

1. **Monotonic Wall-Clock Timing:** Every measured sample uses `time.perf_counter()` (highest-resolution monotonic clock available on the host OS). For `cold_import_ms`, timing happens inside a fresh Python subprocess so module import caches (`sys.modules`) start completely cold on every sample.
2. **Isolated Warmups & GC Hygiene:** Each in-process workload executes explicit warmup passes before recording timed rounds and invokes `gc.collect()` between measured rounds to avoid cross-sample garbage-collection jitter.
3. **Percentile Calculation:** `Median` is exact `statistics.median`; `p95` uses linear interpolation (`R-7`) across sorted sample latencies. Throughput is computed from the median latency (`work_units / (median_ms / 1000)`).
4. **Deterministic Synthetic Inputs & Sandboxed Storage:** All multi-channel CSVs, demo shop folders, and 500-claim VCP trees are generated deterministically inside an ephemeral `tempfile.TemporaryDirectory()`. `OMNI_DATA_DIR` and `DUCKDB_PATH` are isolated to the temporary directory and restored on exit so running benchmarks never modifies repository state.
5. **Zero-LLM-Arithmetic Verification:** Every timed call asserts domain invariants (e.g., exact ingested row counts, golden `true_profit == 169.09`, 64-hex-char SHA-256 Merkle roots, valid inclusion proofs, `<55 KB` strict-CSP HTML) so fast failures cannot masquerade as fast performance.

### Design Drivers

- **Sub-20 ms cold start:** `src/omni_one/__init__.py` uses PEP 562 `__getattr__` lazy exports so importing `omni_one` avoids eagerly loading FastAPI, DuckDB, pandas, or matplotlib.
- **End-to-end daily close timing:** `daily_close_with_vcp_ms` measures the complete default close path (4-layer pipeline, matplotlib summary chart, scenario engine, SKU P&L, profit playbooks, and RFC-6962 VCP sealing) rather than a stripped-down microbenchmark.
- **Related architecture decisions:** See [`docs/adr/README.md`](./adr/README.md) for the Zero-LLM Arithmetic, Pure-Sidecar Isolation, VCP v1 Parity, and Lock-Free Atomic Snapshot ADRs.

---

## Reproduce Locally

```bash
# Run the full benchmark suite and print the ASCII summary table
PYTHONPATH=src python3 benchmarks/bench_suite.py

# Fast CI smoke run (~5s on 2 vCPU)
PYTHONPATH=src python3 benchmarks/bench_suite.py --quick

# Regenerate this report and export structured JSON telemetry
PYTHONPATH=src python3 benchmarks/bench_suite.py --markdown docs/BENCHMARKS.md --json /tmp/omni_bench.json

# Run the automated benchmark smoke test
PYTHONPATH=src python3 -m pytest tests/unit/test_benchmarks_smoke.py -q
```
