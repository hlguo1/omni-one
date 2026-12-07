#!/usr/bin/env python3
"""Omni-One deterministic performance benchmark suite.

Zero-external-dependency benchmark harness measuring real wall-clock latency
(median, p95, min) and throughput across six genuine Omni-One workloads:

  1. ``cold_import_ms`` — subprocess cold ``import omni_one`` latency.
  2. ``omnichannel_ingest_rows_per_sec`` — synthetic Shopify + Etsy + Stripe
     CSV ingestion through ``packs/seller_os.py`` & ``packs/omnichannel.py``.
  3. ``daily_close_with_vcp_ms`` — full ``build_daily_close()`` + VCP v1
     cryptographic proof sealing.
  4. ``vcp_merkle_tree_500_claims_ms`` — RFC-8785 JCS canonicalization +
     RFC-6962 domain-separated Merkle tree construction over 500 claims.
  5. ``vcp_selective_disclosure_verify_per_sec`` — ``prove_claim`` +
     ``verify_merkle_proof`` roundtrips/sec over a 500-claim Merkle tree.
  6. ``morning_brief_html_ms`` — zero-CDN, inline-SVG ``morning_brief.html``
     rendering via ``packs/digest_html.py``.

Usage:
  PYTHONPATH=src python3 benchmarks/bench_suite.py
  PYTHONPATH=src python3 benchmarks/bench_suite.py --quick
  PYTHONPATH=src python3 benchmarks/bench_suite.py --json /tmp/bench.json --markdown docs/BENCHMARKS.md
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import gc
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path and SRC_DIR.is_dir():
    sys.path.insert(0, str(SRC_DIR))


@dataclass(frozen=True)
class BenchmarkResult:
    """Measured latency and throughput statistics for a single workload."""

    name: str
    description: str
    primary_metric: str
    median_ms: float
    p95_ms: float
    min_ms: float
    max_ms: float
    throughput: float
    throughput_unit: str
    warmups: int
    rounds: int
    work_units: int
    notes: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class EnvironmentInfo:
    """Host and runtime environment captured alongside benchmark results."""

    os: str
    platform: str
    machine: str
    cpu_count: int
    cpu_model: str
    python_version: str
    python_implementation: str
    omni_one_version: str
    timestamp_utc: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class BenchmarkReport:
    """Complete benchmark suite execution report."""

    suite: str
    mode: str
    environment: EnvironmentInfo
    results: list[BenchmarkResult]
    total_elapsed_s: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "suite": self.suite,
            "mode": self.mode,
            "total_elapsed_s": round(self.total_elapsed_s, 3),
            "environment": self.environment.to_dict(),
            "results": [r.to_dict() for r in self.results],
        }


def _detect_cpu_model() -> str:
    """Best-effort CPU model detection using stdlib only."""
    proc = platform.processor().strip()
    if proc and proc != platform.machine():
        return proc
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        with contextlib.suppress(OSError):
            for line in cpuinfo.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.lower().startswith("model name"):
                    _, _, value = line.partition(":")
                    cleaned = value.strip()
                    if cleaned:
                        return cleaned
    return platform.machine() or "unknown"


def _collect_environment() -> EnvironmentInfo:
    import omni_one

    return EnvironmentInfo(
        os=f"{platform.system()} {platform.release()}",
        platform=platform.platform(),
        machine=platform.machine() or "unknown",
        cpu_count=os.cpu_count() or 1,
        cpu_model=_detect_cpu_model(),
        python_version=platform.python_version(),
        python_implementation=platform.python_implementation(),
        omni_one_version=str(getattr(omni_one, "__version__", "unknown")),
        timestamp_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )


def _percentile(sorted_values: list[float], pct: float) -> float:
    """Linear-interpolated percentile (R-7 / NumPy default) over sorted samples."""
    if not sorted_values:
        raise ValueError("Cannot compute percentile of empty sample list")
    if len(sorted_values) == 1:
        return sorted_values[0]
    rank = (pct / 100.0) * (len(sorted_values) - 1)
    lo = int(rank)
    hi = min(lo + 1, len(sorted_values) - 1)
    frac = rank - lo
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * frac


def _measure_callable(
    fn: Callable[[], None],
    *,
    warmups: int,
    rounds: int,
) -> list[float]:
    """Run isolated warmups then record `rounds` monotonic wall-clock timings in ms."""
    for _ in range(warmups):
        fn()
    samples_ms: list[float] = []
    for _ in range(rounds):
        gc.collect()
        t0 = time.perf_counter()
        fn()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        samples_ms.append(elapsed_ms)
    return samples_ms


def _summarize(
    *,
    name: str,
    description: str,
    primary_metric: str,
    samples_ms: list[float],
    warmups: int,
    rounds: int,
    work_units: int,
    throughput_unit: str,
    notes: str,
) -> BenchmarkResult:
    ordered = sorted(samples_ms)
    median_ms = statistics.median(ordered)
    p95_ms = _percentile(ordered, 95.0)
    min_ms = ordered[0]
    max_ms = ordered[-1]
    throughput = (work_units / (median_ms / 1000.0)) if median_ms > 0.0 else 0.0
    return BenchmarkResult(
        name=name,
        description=description,
        primary_metric=primary_metric,
        median_ms=round(median_ms, 3),
        p95_ms=round(p95_ms, 3),
        min_ms=round(min_ms, 3),
        max_ms=round(max_ms, 3),
        throughput=round(throughput, 1),
        throughput_unit=throughput_unit,
        warmups=warmups,
        rounds=rounds,
        work_units=work_units,
        notes=notes,
    )


@contextlib.contextmanager
def _isolated_omni_env(tmp_dir: Path) -> Iterator[None]:
    """Isolate LocalStore / DuckDB paths and enforce $0 mock LLM mode during benchmarks."""
    import omni_one.infra.store as store_mod

    env_keys = ("OMNI_DATA_DIR", "DUCKDB_PATH", "SELLER_LLM", "SELLER_MAX_LLM_USD")
    prior_env = {k: os.environ.get(k) for k in env_keys}
    prior_store = store_mod._global_store

    data_dir = tmp_dir / "bench_data"
    data_dir.mkdir(parents=True, exist_ok=True)
    os.environ["OMNI_DATA_DIR"] = str(data_dir)
    os.environ["DUCKDB_PATH"] = str(data_dir / "omni.duckdb")
    os.environ["SELLER_LLM"] = "mock"
    os.environ["SELLER_MAX_LLM_USD"] = "0.0"
    store_mod._global_store = None
    try:
        yield
    finally:
        if store_mod._global_store is not None:
            with contextlib.suppress(Exception):
                store_mod._global_store.close()
        store_mod._global_store = prior_store
        for k, val in prior_env.items():
            if val is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = val


# ---------------------------------------------------------------------------
# Synthetic deterministic workload fixtures
# ---------------------------------------------------------------------------


def _write_multichannel_csv_corpus(folder: Path, *, total_rows: int) -> int:
    """Generate deterministic Shopify + Etsy + Stripe CSVs totaling `total_rows` rows."""
    folder.mkdir(parents=True, exist_ok=True)
    shopify_n = int(total_rows * 0.40)
    etsy_n = int(total_rows * 0.30)
    stripe_n = total_rows - shopify_n - etsy_n

    products = [
        ("Tote Bag Handmade", 28.00),
        ("Ceramic Mug", 22.00),
        ("Print - Botanical", 15.00),
        ("Knitted Scarf", 45.00),
        ("Linen Apron", 36.00),
        ("Brass Candle Holder", 32.00),
    ]

    with (folder / "shopify_orders.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "Order Name",
                "Created at",
                "Lineitem name",
                "Lineitem quantity",
                "Lineitem price",
                "Total",
                "Fees",
                "Shipping",
                "Customer",
            ]
        )
        for i in range(shopify_n):
            prod, unit_price = products[i % len(products)]
            qty = (i % 3) + 1
            total = round(unit_price * qty, 2)
            fee = round(total * 0.029 + 0.30, 2)
            ship = 4.00 if total < 50.0 else 0.00
            day = (i % 28) + 1
            w.writerow(
                [
                    f"#SH{10000 + i}",
                    f"2026-10-{day:02d}",
                    prod,
                    qty,
                    f"{unit_price:.2f}",
                    f"{total:.2f}",
                    f"{fee:.2f}",
                    f"{ship:.2f}",
                    f"Customer {i % 90}",
                ]
            )

    with (folder / "etsy_settlement.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["order_id", "order_date", "product", "qty", "price", "fees", "shipping", "buyer"])
        for i in range(etsy_n):
            prod, unit_price = products[(i + 2) % len(products)]
            qty = (i % 2) + 1
            total = round(unit_price * qty, 2)
            fee = round(total * 0.065 + 0.20, 2)
            ship = 3.50
            day = (i % 28) + 1
            w.writerow(
                [
                    f"ET{20000 + i}",
                    f"2026-10-{day:02d}",
                    prod,
                    qty,
                    f"{total:.2f}",
                    f"{fee:.2f}",
                    f"{ship:.2f}",
                    f"Buyer {i % 75}",
                ]
            )

    with (folder / "stripe_payouts.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "Created (UTC)", "Amount", "Fee", "Net", "Status", "Description"])
        for i in range(stripe_n):
            prod, unit_price = products[i % len(products)]
            qty = (i % 3) + 1
            total = round(unit_price * qty, 2)
            fee = round(total * 0.029 + 0.30, 2)
            net = round(total - fee, 2)
            day = (i % 28) + 1
            w.writerow(
                [
                    f"ch_{30000 + i}",
                    f"2026-10-{day:02d}",
                    f"{total:.2f}",
                    f"{fee:.2f}",
                    f"{net:.2f}",
                    "succeeded",
                    f"Order ORD-{10000 + i} {prod}",
                ]
            )

    return shopify_n + etsy_n + stripe_n


def _build_synthetic_claims(count: int = 500) -> list[dict[str, Any]]:
    """Generate `count` deterministic VCP v1 evidence claim payloads."""
    claims: list[dict[str, Any]] = []
    for i in range(count):
        if i < 12:
            claims.append(
                {
                    "claim_id": f"kpi:metric_{i:02d}",
                    "kind": "kpi",
                    "metric": f"metric_{i:02d}",
                    "value": float(100 + i * 17) if i % 2 == 0 else round(142.35 + i * 3.17, 2),
                    "citation": "[close:kpis]",
                    "source_file": "",
                    "line": None,
                }
            )
        else:
            line_no = i - 10
            claims.append(
                {
                    "claim_id": f"event:{i}",
                    "kind": "event:orders",
                    "metric": "order_gmv",
                    "value": round(18.50 + (i % 40) * 2.25, 2),
                    "citation": f"[shopify_orders.csv:{line_no}] SKU-{i % 25:03d} gmv${18.50 + (i % 40) * 2.25:.2f}",
                    "source_file": "shopify_orders.csv",
                    "line": line_no,
                }
            )
    return claims


# ---------------------------------------------------------------------------
# Six genuine Omni-One benchmarks
# ---------------------------------------------------------------------------


def _bench_cold_import(*, quick: bool) -> BenchmarkResult:
    """1. Subprocess cold `import omni_one` wall-clock latency."""
    warmups = 1 if quick else 2
    rounds = 3 if quick else 10
    snippet = "import time; t0=time.perf_counter(); import omni_one; print((time.perf_counter()-t0)*1000)"

    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{SRC_DIR}{os.pathsep}{existing_pp}" if existing_pp else str(SRC_DIR)

    def _run_once() -> float:
        proc = subprocess.run(
            [sys.executable, "-c", snippet],
            capture_output=True,
            text=True,
            check=True,
            env=env,
        )
        return float(proc.stdout.strip().splitlines()[-1])

    for _ in range(warmups):
        _run_once()
    samples_ms = [_run_once() for _ in range(rounds)]

    return _summarize(
        name="cold_import_ms",
        description="Subprocess cold `import omni_one` (PEP 562 lazy exports)",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="imports/sec",
        notes="Isolated Python subprocess via `python3 -c`",
    )


def _bench_omnichannel_ingest(tmp_dir: Path, *, quick: bool) -> BenchmarkResult:
    """2. Synthetic multi-channel Shopify/Etsy/Stripe CSV ingestion throughput."""
    from omni_one.packs.omnichannel import detect_connector_channel
    from omni_one.packs.seller_os import ingest_seller_folder

    total_rows = 300 if quick else 1500
    warmups = 1 if quick else 2
    rounds = 3 if quick else 9

    corpus_dir = tmp_dir / "omnichannel_corpus"
    written = _write_multichannel_csv_corpus(corpus_dir, total_rows=total_rows)
    if detect_connector_channel(corpus_dir / "stripe_payouts.csv") != "stripe":
        raise RuntimeError("Stripe payout connector detection failed on synthetic corpus")

    last_count = 0

    def _run_once() -> None:
        nonlocal last_count
        events, _report = ingest_seller_folder(corpus_dir)
        last_count = len(events)
        if last_count != written:
            raise RuntimeError(f"Expected {written} ingested rows, got {last_count}")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="omnichannel_ingest_rows_per_sec",
        description="Multi-channel Shopify + Etsy + Stripe CSV ingest",
        primary_metric="throughput",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=written,
        throughput_unit="rows/sec",
        notes=f"{written:,} CSV rows (40% Shopify, 30% Etsy, 30% Stripe payouts)",
    )


def _bench_daily_close_with_vcp(tmp_dir: Path, *, quick: bool) -> BenchmarkResult:
    """3. Full `build_daily_close()` + VCP v1 cryptographic proof sealing."""
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_os import ingest_seller_folder, make_seller_demo_folder

    warmups = 1 if quick else 2
    rounds = 3 if quick else 12

    demo_dir = make_seller_demo_folder(tmp_dir / "demo_shop", seed=42)
    events, _ = ingest_seller_folder(demo_dir)

    def _run_once() -> None:
        close = build_daily_close(
            events,
            date_str="2026-10-11",
            shop="Bench Studio",
            locale="en",
            source_folder=demo_dir,
        )
        if close["kpis"]["true_profit"] != 169.09:
            raise RuntimeError(f"Unexpected golden true_profit: {close['kpis']['true_profit']}")
        if not close.get("proof", {}).get("close_digest"):
            raise RuntimeError("Missing VCP close_digest")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="daily_close_with_vcp_ms",
        description="Full `build_daily_close()` + VCP v1 proof sealing",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="closes/sec",
        notes="Seed-42 shop: briefing, scenarios, SKU P&L, playbooks, VCP proof",
    )


def _bench_vcp_merkle_tree_500_claims(*, quick: bool) -> BenchmarkResult:
    """4. RFC-8785 JCS + RFC-6962 Merkle root construction over 500 claims."""
    from omni_one.core.proof import canonical_json, hash_leaf, merkle_root

    claim_count = 500
    warmups = 1 if quick else 5
    rounds = 5 if quick else 40
    claims = _build_synthetic_claims(claim_count)

    def _run_once() -> None:
        leaves = [hash_leaf(canonical_json(c)) for c in claims]
        root = merkle_root(leaves)
        if len(root) != 64:
            raise RuntimeError("Invalid SHA-256 Merkle root")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    result = _summarize(
        name="vcp_merkle_tree_500_claims_ms",
        description="RFC-6962 Merkle root over 500 JCS-normalized claims",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="trees/sec",
        notes="500 claims -> 500 leaf hashes + 9-level binary SHA-256 tree",
    )
    return result


def _bench_vcp_selective_disclosure(*, quick: bool) -> BenchmarkResult:
    """5. `prove_claim` + `verify_merkle_proof` roundtrips/sec over 500 claims."""
    from omni_one.core.proof import (
        VCP_VERSION,
        canonical_json,
        hash_leaf,
        merkle_root,
        prove_claim,
        verify_merkle_proof,
    )

    claim_count = 500
    claims = _build_synthetic_claims(claim_count)
    leaves = [hash_leaf(canonical_json(c)) for c in claims]
    evidence_root = merkle_root(leaves)
    proof_obj: dict[str, Any] = {
        "vcp_version": VCP_VERSION,
        "shop": "Bench Studio",
        "date": "2026-10-11",
        "evidence_root": evidence_root,
        "close_digest": "0" * 64,
        "claims": claims,
        "leaf_hashes": leaves,
    }
    target_ids = [claims[i]["claim_id"] for i in (0, 5, 11, 64, 249, 499)]

    warmups = 1 if quick else 3
    rounds = 5 if quick else 30
    batch_roundtrips = 6 if quick else 12
    cursor = 0

    def _run_once() -> None:
        nonlocal cursor
        for _ in range(batch_roundtrips):
            cid = target_ids[cursor % len(target_ids)]
            cursor += 1
            disclosure = prove_claim(proof_obj, cid)
            ok = verify_merkle_proof(
                str(disclosure["leaf_hash"]),
                list(disclosure["merkle_path"]),
                str(disclosure["evidence_root"]),
            )
            if not ok:
                raise RuntimeError(f"Merkle inclusion proof verification failed for {cid}")

    raw_batch_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    per_roundtrip_ms = [ms / batch_roundtrips for ms in raw_batch_ms]

    return _summarize(
        name="vcp_selective_disclosure_verify_per_sec",
        description="`prove_claim` + `verify_merkle_proof` roundtrips/sec",
        primary_metric="throughput",
        samples_ms=per_roundtrip_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="roundtrips/sec",
        notes=f"500-claim tree (depth 9), {batch_roundtrips} roundtrips/sample",
    )


def _bench_morning_brief_html(tmp_dir: Path, *, quick: bool) -> BenchmarkResult:
    """6. Zero-CDN, inline-SVG `morning_brief.html` rendering via `packs/digest_html.py`."""
    from omni_one.core.proof import build_close_proof
    from omni_one.packs.action_checklist import ActionChecklist
    from omni_one.packs.digest_html import render_morning_brief_html
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_os import ingest_seller_folder, make_seller_demo_folder
    from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

    warmups = 1 if quick else 5
    rounds = 5 if quick else 60

    demo_dir = make_seller_demo_folder(tmp_dir / "digest_shop", seed=42)
    events, _ = ingest_seller_folder(demo_dir)
    close = build_daily_close(
        events,
        date_str="2026-10-11",
        shop="Bench Studio",
        locale="en",
        source_folder=demo_dir,
    )
    full_proof = build_close_proof(close, events=events, source_folder=demo_dir)
    tax = compute_tax_cash_reserve(close, cash_on_hand_usd=250.0, today=date(2026, 4, 1))
    checklist = {
        "items": ActionChecklist.extract_items(close, tax_reserve=tax),
        "open_count": 4,
        "done_count": 1,
        "completion_pct": 20.0,
        "retired_impact_usd": 34.25,
    }
    html_bytes = 0

    def _run_once() -> None:
        nonlocal html_bytes
        doc = render_morning_brief_html(
            close,
            tax_reserve=tax,
            checklist=checklist,
            proof=full_proof,
        )
        html_bytes = len(doc.encode("utf-8"))
        if html_bytes >= 55_000 or not doc.startswith("<!DOCTYPE html>"):
            raise RuntimeError(f"Morning brief HTML violated contract (bytes={html_bytes})")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="morning_brief_html_ms",
        description="Zero-CDN `morning_brief.html` render (3 inline SVGs)",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="renders/sec",
        notes=f"Single-file HTML ({html_bytes:,} bytes, strict CSP, zero CDN)",
    )


def run_benchmarks(*, quick: bool = False) -> BenchmarkReport:
    """Execute all six Omni-One benchmarks in an isolated environment."""
    t_start = time.perf_counter()
    env_info = _collect_environment()
    with tempfile.TemporaryDirectory(prefix="omni_one_bench_") as tmp_str:
        tmp_dir = Path(tmp_str)
        with _isolated_omni_env(tmp_dir):
            results = [
                _bench_cold_import(quick=quick),
                _bench_omnichannel_ingest(tmp_dir, quick=quick),
                _bench_daily_close_with_vcp(tmp_dir, quick=quick),
                _bench_vcp_merkle_tree_500_claims(quick=quick),
                _bench_vcp_selective_disclosure(quick=quick),
                _bench_morning_brief_html(tmp_dir, quick=quick),
            ]
    elapsed = time.perf_counter() - t_start
    return BenchmarkReport(
        suite="omni-one-core-benchmarks",
        mode="quick" if quick else "full",
        environment=env_info,
        results=results,
        total_elapsed_s=round(elapsed, 3),
    )


# ---------------------------------------------------------------------------
# Formatters (ASCII table, JSON, Markdown)
# ---------------------------------------------------------------------------


def _fmt_ms(val: float) -> str:
    if val >= 100.0:
        return f"{val:,.1f} ms"
    if val >= 1.0:
        return f"{val:,.2f} ms"
    return f"{val:,.3f} ms"


def _fmt_throughput(val: float, unit: str) -> str:
    if val >= 1000.0:
        return f"{val:,.0f} {unit}"
    return f"{val:,.1f} {unit}"


def format_ascii_table(report: BenchmarkReport) -> str:
    """Format benchmark results as a crisp fixed-width ASCII table."""
    env = report.environment
    headers = ["Benchmark", "Median", "p95", "Min", "Throughput", "Rounds"]
    rows: list[list[str]] = []
    for r in report.results:
        rows.append(
            [
                r.name,
                _fmt_ms(r.median_ms),
                _fmt_ms(r.p95_ms),
                _fmt_ms(r.min_ms),
                _fmt_throughput(r.throughput, r.throughput_unit),
                f"{r.warmups}w/{r.rounds}r",
            ]
        )

    widths = [max(len(h), *(len(row[i]) for row in rows)) for i, h in enumerate(headers)]
    right_align = {1, 2, 3, 4, 5}

    def _border(ch: str = "-") -> str:
        return "+" + "+".join(ch * (w + 2) for w in widths) + "+"

    def _row_line(cols: list[str]) -> str:
        cells = [
            f" {col.rjust(widths[i])} " if i in right_align else f" {col.ljust(widths[i])} "
            for i, col in enumerate(cols)
        ]
        return "|" + "|".join(cells) + "|"

    lines = [
        f"Omni-One Benchmark Suite ({report.mode} mode) — Python {env.python_version} | {env.os} | {env.cpu_count} vCPU",
        _border("-"),
        _row_line(headers),
        _border("="),
        *(_row_line(row) for row in rows),
        _border("-"),
        f"Completed 6 workloads in {report.total_elapsed_s:.2f}s (offline, $0 LLM spend, zero external deps).",
    ]
    return "\n".join(lines)


def render_json(report: BenchmarkReport) -> str:
    """Serialize a BenchmarkReport to deterministic indented JSON."""
    return json.dumps(report.to_dict(), indent=2) + "\n"


def render_markdown(report: BenchmarkReport) -> str:
    """Render a publication-grade Markdown benchmark report for `docs/BENCHMARKS.md`."""
    env = report.environment
    table_rows = [
        f"| `{r.name}` | {_fmt_ms(r.median_ms)} | {_fmt_ms(r.p95_ms)} | {_fmt_ms(r.min_ms)} | "
        f"**{_fmt_throughput(r.throughput, r.throughput_unit)}** | {r.warmups}w / {r.rounds}r | {r.notes} |"
        for r in report.results
    ]
    workload_bullets = [
        f"- **`{r.name}`** — {r.description}. ({r.notes}; measured median {_fmt_ms(r.median_ms)}, p95 {_fmt_ms(r.p95_ms)}, min {_fmt_ms(r.min_ms)}, throughput {_fmt_throughput(r.throughput, r.throughput_unit)}.)"
        for r in report.results
    ]

    return "\n".join(
        [
            "# Omni-One Performance Benchmarks",
            "",
            "> **Measured, reproducible, offline wall-clock benchmarks for Omni-One's deterministic pipeline, omnichannel ingestion, Verifiable Close Protocol (VCP v1), and zero-CDN HTML rendering.**",
            "",
            "All measurements below are captured directly by [`benchmarks/bench_suite.py`](../benchmarks/bench_suite.py) with `SELLER_LLM=mock` and `SELLER_MAX_LLM_USD=0.0` (zero network I/O, zero LLM token spend, zero third-party benchmark libraries).",
            "",
            "---",
            "",
            "## Summary Results",
            "",
            "| Benchmark | Median | p95 | Min | Throughput | Warmup / Rounds | Workload Notes |",
            "|---|---:|---:|---:|---:|---:|---|",
            *table_rows,
            "",
            f"*Total suite wall time: `{report.total_elapsed_s:.2f}s` (`{report.mode}` mode, recorded `{env.timestamp_utc}`).*",
            "",
            "---",
            "",
            "## Reference Environment",
            "",
            "| Property | Value |",
            "|---|---|",
            f"| **Operating System** | `{env.os}` (`{env.platform}`) |",
            f"| **CPU Architecture** | `{env.machine}` |",
            f"| **CPU Model** | `{env.cpu_model}` |",
            f"| **Logical CPUs** | `{env.cpu_count}` |",
            f"| **Python Runtime** | `{env.python_implementation} {env.python_version}` |",
            f"| **Omni-One Version** | `{env.omni_one_version}` |",
            f"| **Recorded (UTC)** | `{env.timestamp_utc}` |",
            "",
            "---",
            "",
            "## Workload Breakdown",
            "",
            *workload_bullets,
            "",
            "### Source Modules Under Test",
            "",
            "| Benchmark | Primary Code Paths |",
            "|---|---|",
            "| `cold_import_ms` | `src/omni_one/__init__.py` (PEP 562 `__getattr__` lazy imports) |",
            "| `omnichannel_ingest_rows_per_sec` | `src/omni_one/packs/seller_os.py` (`ingest_seller_folder`), `src/omni_one/packs/omnichannel.py`, `src/omni_one/connectors/` |",
            "| `daily_close_with_vcp_ms` | `src/omni_one/packs/seller_close.py` (`build_daily_close`), `src/omni_one/packs/unit_economics.py`, `src/omni_one/core/proof.py` |",
            "| `vcp_merkle_tree_500_claims_ms` | `src/omni_one/core/proof.py` (`canonical_json`, `hash_leaf`, `merkle_root`) |",
            "| `vcp_selective_disclosure_verify_per_sec` | `src/omni_one/core/proof.py` (`prove_claim`, `merkle_proof`, `verify_merkle_proof`) |",
            "| `morning_brief_html_ms` | `src/omni_one/packs/digest_html.py` (`render_morning_brief_html`), `src/omni_one/packs/tax_cash_reserve.py` |",
            "",
            "---",
            "",
            "## Methodology",
            "",
            "1. **Monotonic Wall-Clock Timing:** Every measured sample uses `time.perf_counter()` (highest-resolution monotonic clock available on the host OS). For `cold_import_ms`, timing happens inside a fresh Python subprocess so module import caches (`sys.modules`) start completely cold on every sample.",
            "2. **Isolated Warmups & GC Hygiene:** Each in-process workload executes explicit warmup passes before recording timed rounds and invokes `gc.collect()` between measured rounds to avoid cross-sample garbage-collection jitter.",
            "3. **Percentile Calculation:** `Median` is exact `statistics.median`; `p95` uses linear interpolation (`R-7`) across sorted sample latencies. Throughput is computed from the median latency (`work_units / (median_ms / 1000)`).",
            "4. **Deterministic Synthetic Inputs & Sandboxed Storage:** All multi-channel CSVs, demo shop folders, and 500-claim VCP trees are generated deterministically inside an ephemeral `tempfile.TemporaryDirectory()`. `OMNI_DATA_DIR` and `DUCKDB_PATH` are isolated to the temporary directory and restored on exit so running benchmarks never modifies repository state.",
            "5. **Zero-LLM-Arithmetic Verification:** Every timed call asserts domain invariants (e.g., exact ingested row counts, golden `true_profit == 169.09`, 64-hex-char SHA-256 Merkle roots, valid inclusion proofs, `<55 KB` strict-CSP HTML) so fast failures cannot masquerade as fast performance.",
            "",
            "### Design Drivers",
            "",
            "- **Sub-20 ms cold start:** `src/omni_one/__init__.py` uses PEP 562 `__getattr__` lazy exports so importing `omni_one` avoids eagerly loading FastAPI, DuckDB, pandas, or matplotlib.",
            "- **End-to-end daily close timing:** `daily_close_with_vcp_ms` measures the complete default close path (4-layer pipeline, matplotlib summary chart, scenario engine, SKU P&L, profit playbooks, and RFC-6962 VCP sealing) rather than a stripped-down microbenchmark.",
            "- **Related architecture decisions:** See [`docs/adr/README.md`](./adr/README.md) for the Zero-LLM Arithmetic, Pure-Sidecar Isolation, VCP v1 Parity, and Lock-Free Atomic Snapshot ADRs.",
            "",
            "---",
            "",
            "## Reproduce Locally",
            "",
            "```bash",
            "# Run the full benchmark suite and print the ASCII summary table",
            "PYTHONPATH=src python3 benchmarks/bench_suite.py",
            "",
            "# Fast CI smoke run (~5s on 2 vCPU)",
            "PYTHONPATH=src python3 benchmarks/bench_suite.py --quick",
            "",
            "# Regenerate this report and export structured JSON telemetry",
            "PYTHONPATH=src python3 benchmarks/bench_suite.py --markdown docs/BENCHMARKS.md --json /tmp/omni_bench.json",
            "",
            "# Run the automated benchmark smoke test",
            "PYTHONPATH=src python3 -m pytest tests/unit/test_benchmarks_smoke.py -q",
            "```",
            "",
        ]
    )


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run Omni-One deterministic performance benchmarks.",
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Run reduced warmups, rounds, and synthetic corpus size for CI smoke testing.",
    )
    parser.add_argument(
        "--json",
        dest="json_path",
        type=Path,
        default=None,
        help="Write full structured JSON benchmark report to this path.",
    )
    parser.add_argument(
        "--markdown",
        dest="markdown_path",
        type=Path,
        default=None,
        help="Write Markdown benchmark report to this path (e.g. docs/BENCHMARKS.md).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    report = run_benchmarks(quick=bool(args.quick))
    print(format_ascii_table(report))

    if args.json_path is not None:
        args.json_path.parent.mkdir(parents=True, exist_ok=True)
        args.json_path.write_text(render_json(report), encoding="utf-8")

    if args.markdown_path is not None:
        args.markdown_path.parent.mkdir(parents=True, exist_ok=True)
        args.markdown_path.write_text(render_markdown(report), encoding="utf-8")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
