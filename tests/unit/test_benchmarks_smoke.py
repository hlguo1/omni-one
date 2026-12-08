"""Smoke and contract tests for `benchmarks/bench_suite.py`."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
BENCH_SCRIPT = REPO_ROOT / "benchmarks" / "bench_suite.py"

EXPECTED_BENCHMARKS = [
    "cold_import_ms",
    "omnichannel_ingest_rows_per_sec",
    "daily_close_with_vcp_ms",
    "vcp_merkle_tree_500_claims_ms",
    "vcp_selective_disclosure_verify_per_sec",
    "morning_brief_html_ms",
    "accounting_ledger",
    "close_diff",
    "audit_packet_zip",
    "fx_normalize",
    "margin_sentinel",
    "notify_formats",
    "fee_auditor",
    "portfolio_consolidator",
    "cash_runway",
    "cohort_ltv",
    "tax_season",
    "pricing_optimizer",
    "landed_cost",
    "dead_stock",
    "ad_roas",
    "cfo_orchestrator",
    "subscription_metrics",
    "nexus_monitor",
    "payout_reconciler",
    "chargeback_shield",
    "financial_statements",
    "warehouse_rebalancer",
    "ar_aging",
    "promo_auditor",
    "budget_variance",
    "supplier_scorecard",
    "payroll_burden",
    "shipping_auditor",
    "cap_table",
    "intercompany_consolidation",
    "debt_covenants",
    "rev_rec",
    "treasury_sweep",
    "inventory_costing",
    "tax_provision",
    "board_pack",
    "lease_accounting",
    "valuation_engine",
]


def _load_bench_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("omni_one_bench_suite", BENCH_SCRIPT)
    assert spec is not None and spec.loader is not None, f"Could not load {BENCH_SCRIPT}"
    mod = importlib.util.module_from_spec(spec)
    import sys

    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def bench_mod() -> ModuleType:
    return _load_bench_module()


@pytest.fixture(scope="module")
def quick_report(bench_mod: ModuleType):
    return bench_mod.run_benchmarks(quick=True)


def test_run_benchmarks_quick_all_forty_four_workloads(bench_mod: ModuleType, quick_report) -> None:
    """All 44 genuine Omni-One v2.0-v4.1 workloads (Omni-One v4.1.0 44-Engine Suite) execute cleanly."""
    assert list(bench_mod.BENCHMARK_IDS) == EXPECTED_BENCHMARKS
    assert len(EXPECTED_BENCHMARKS) == 44
    assert quick_report.suite == "omni-one-core-benchmarks"
    assert quick_report.mode == "quick"
    assert quick_report.total_elapsed_s > 0.0

    env = quick_report.environment
    assert env.python_version
    assert env.os
    assert env.cpu_count >= 1
    assert env.timestamp_utc.endswith("Z")

    names = [r.name for r in quick_report.results]
    assert names == EXPECTED_BENCHMARKS

    by_name = {r.name: r for r in quick_report.results}
    assert by_name["subscription_metrics"].throughput_unit == "analyses/sec"
    assert by_name["nexus_monitor"].throughput_unit == "audits/sec"
    assert by_name["payout_reconciler"].throughput_unit == "reconciliations/sec"
    assert by_name["chargeback_shield"].throughput_unit == "audits/sec"
    assert by_name["financial_statements"].throughput_unit == "packages/sec"
    assert by_name["warehouse_rebalancer"].throughput_unit == "plans/sec"
    assert by_name["ar_aging"].throughput_unit == "audits/sec"
    assert by_name["promo_auditor"].throughput_unit == "audits/sec"
    assert by_name["budget_variance"].throughput_unit == "analyses/sec"
    assert by_name["supplier_scorecard"].throughput_unit == "audits/sec"
    assert by_name["payroll_burden"].throughput_unit == "audits/sec"
    assert by_name["shipping_auditor"].throughput_unit == "audits/sec"
    assert by_name["cap_table"].throughput_unit == "simulations/sec"
    assert by_name["intercompany_consolidation"].throughput_unit == "consolidations/sec"
    assert by_name["debt_covenants"].throughput_unit == "audits/sec"
    assert by_name["rev_rec"].throughput_unit == "waterfalls/sec"
    assert by_name["treasury_sweep"].throughput_unit == "sweeps/sec"
    assert by_name["inventory_costing"].throughput_unit == "audits/sec"
    assert by_name["tax_provision"].throughput_unit == "provisions/sec"
    assert by_name["board_pack"].throughput_unit == "packs/sec"
    assert by_name["lease_accounting"].throughput_unit == "audits/sec"
    assert by_name["valuation_engine"].throughput_unit == "valuations/sec"

    for res in quick_report.results:
        assert res.min_ms > 0.0, f"{res.name} min_ms must be > 0"
        assert res.min_ms <= res.median_ms <= res.p95_ms <= res.max_ms, (
            f"{res.name} percentiles out of order: "
            f"min={res.min_ms} median={res.median_ms} p95={res.p95_ms} max={res.max_ms}"
        )
        assert res.throughput > 0.0, f"{res.name} throughput must be > 0"
        assert res.throughput_unit
        assert res.warmups >= 1
        assert res.rounds >= 1
        assert res.work_units >= 1


def test_ascii_json_and_markdown_renderers(bench_mod: ModuleType, quick_report) -> None:
    """ASCII table, JSON payload, and Markdown document are well-formed and include all 44 benchmarks."""
    ascii_table = bench_mod.format_ascii_table(quick_report)
    assert "Omni-One Benchmark Suite" in ascii_table
    assert "Completed 44 workloads" in ascii_table
    for col in ("Benchmark", "Median", "p95", "Min", "Throughput"):
        assert col in ascii_table
    for name in EXPECTED_BENCHMARKS:
        assert name in ascii_table

    raw_json = bench_mod.render_json(quick_report)
    parsed = json.loads(raw_json)
    assert parsed["mode"] == "quick"
    assert len(parsed["results"]) == 44
    assert [r["name"] for r in parsed["results"]] == EXPECTED_BENCHMARKS
    assert parsed["environment"]["cpu_count"] >= 1

    md = bench_mod.render_markdown(quick_report)
    assert md.startswith("# Omni-One Performance Benchmarks")
    assert "Omni-One v4.1.0 — 44-Engine Platform Benchmarks" in md
    assert "## Summary Results" in md
    assert "## Reference Environment" in md
    assert "## Methodology" in md
    assert "## Reproduce Locally" in md
    assert "./adr/0008-modular-cli-and-mcp-facades.md" in md
    assert "./adr/0009-triple-facade-api-modularization.md" in md
    assert "./adr/0010-exact-apportionment-and-zero-penny-drift.md" in md
    assert "./adr/0011-quad-facade-sdk-and-cfo-orchestration.md" in md
    assert "./adr/0012-recurring-revenue-and-economic-nexus.md" in md
    assert "./adr/0013-payout-reconciliation-and-chargeback-shield.md" in md
    assert "./adr/0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md" in md
    assert "./adr/0015-b2b-ar-aging-and-promo-margin-auditor.md" in md
    assert "./adr/0016-fpa-budget-variance-and-supplier-scorecard.md" in md
    assert "./adr/0017-payroll-burden-and-shipping-dim-auditor.md" in md
    assert "./adr/0018-cap-table-and-intercompany-consolidation.md" in md
    assert "./adr/0019-debt-covenants-and-asc606-rev-rec.md" in md
    assert "./adr/0020-treasury-sweep-and-inventory-costing.md" in md
    assert "./adr/0021-v40-tax-provision-and-board-pack-orchestrator.md" in md
    assert "./adr/0022-asc842-lease-accounting-and-dcf-valuation.md" in md
    assert ".jpg" not in md.lower()
    for name in EXPECTED_BENCHMARKS:
        assert f"`{name}`" in md


def test_cli_main_writes_json_and_markdown(
    bench_mod: ModuleType,
    quick_report,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """CLI entrypoint exits 0, prints ASCII table, and writes valid --json and --markdown outputs."""
    monkeypatch.setattr(bench_mod, "run_benchmarks", lambda *, quick=False: quick_report)
    json_out = tmp_path / "out" / "bench.json"
    md_out = tmp_path / "out" / "BENCHMARKS.md"

    rc = bench_mod.main(["--quick", "--json", str(json_out), "--markdown", str(md_out)])
    assert rc == 0

    captured = capsys.readouterr()
    assert "cold_import_ms" in captured.out
    assert "morning_brief_html_ms" in captured.out
    assert "portfolio_consolidator" in captured.out
    assert "cash_runway" in captured.out
    assert "cohort_ltv" in captured.out
    assert "tax_season" in captured.out
    assert "pricing_optimizer" in captured.out
    assert "landed_cost" in captured.out
    assert "dead_stock" in captured.out
    assert "ad_roas" in captured.out
    assert "cfo_orchestrator" in captured.out
    assert "subscription_metrics" in captured.out
    assert "nexus_monitor" in captured.out
    assert "payout_reconciler" in captured.out
    assert "chargeback_shield" in captured.out
    assert "financial_statements" in captured.out
    assert "warehouse_rebalancer" in captured.out
    assert "ar_aging" in captured.out
    assert "promo_auditor" in captured.out
    assert "budget_variance" in captured.out
    assert "supplier_scorecard" in captured.out
    assert "payroll_burden" in captured.out
    assert "shipping_auditor" in captured.out
    assert "cap_table" in captured.out
    assert "intercompany_consolidation" in captured.out
    assert "debt_covenants" in captured.out
    assert "rev_rec" in captured.out
    assert "treasury_sweep" in captured.out
    assert "inventory_costing" in captured.out
    assert "tax_provision" in captured.out
    assert "board_pack" in captured.out
    assert "lease_accounting" in captured.out
    assert "valuation_engine" in captured.out

    assert json_out.exists()
    loaded = json.loads(json_out.read_text(encoding="utf-8"))
    assert len(loaded["results"]) == 44

    assert md_out.exists()
    md_text = md_out.read_text(encoding="utf-8")
    assert "## Summary Results" in md_text
    assert "Omni-One v4.1.0 — 44-Engine Platform Benchmarks" in md_text
    assert "morning_brief_html_ms" in md_text
    assert "portfolio_consolidator" in md_text
    assert "cash_runway" in md_text
    assert "cohort_ltv" in md_text
    assert "tax_season" in md_text
    assert "pricing_optimizer" in md_text
    assert "landed_cost" in md_text
    assert "dead_stock" in md_text
    assert "ad_roas" in md_text
    assert "cfo_orchestrator" in md_text
    assert "subscription_metrics" in md_text
    assert "nexus_monitor" in md_text
    assert "payout_reconciler" in md_text
    assert "chargeback_shield" in md_text
    assert "financial_statements" in md_text
    assert "warehouse_rebalancer" in md_text
    assert "ar_aging" in md_text
    assert "promo_auditor" in md_text
    assert "budget_variance" in md_text
    assert "supplier_scorecard" in md_text
    assert "payroll_burden" in md_text
    assert "shipping_auditor" in md_text
    assert "cap_table" in md_text
    assert "intercompany_consolidation" in md_text
    assert "debt_covenants" in md_text
    assert "rev_rec" in md_text
    assert "treasury_sweep" in md_text
    assert "inventory_costing" in md_text
    assert "tax_provision" in md_text
    assert "board_pack" in md_text
    assert "lease_accounting" in md_text
    assert "valuation_engine" in md_text
    assert "./adr/0009-triple-facade-api-modularization.md" in md_text
    assert "./adr/0010-exact-apportionment-and-zero-penny-drift.md" in md_text
    assert "./adr/0011-quad-facade-sdk-and-cfo-orchestration.md" in md_text
    assert "./adr/0012-recurring-revenue-and-economic-nexus.md" in md_text
    assert "./adr/0013-payout-reconciliation-and-chargeback-shield.md" in md_text
    assert "./adr/0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md" in md_text
    assert "./adr/0015-b2b-ar-aging-and-promo-margin-auditor.md" in md_text
    assert "./adr/0016-fpa-budget-variance-and-supplier-scorecard.md" in md_text
    assert "./adr/0017-payroll-burden-and-shipping-dim-auditor.md" in md_text
    assert "./adr/0018-cap-table-and-intercompany-consolidation.md" in md_text
    assert "./adr/0019-debt-covenants-and-asc606-rev-rec.md" in md_text
    assert "./adr/0020-treasury-sweep-and-inventory-costing.md" in md_text
    assert "./adr/0021-v40-tax-provision-and-board-pack-orchestrator.md" in md_text
    assert "./adr/0022-asc842-lease-accounting-and-dcf-valuation.md" in md_text


def test_cli_filter_and_list_flags(
    bench_mod: ModuleType,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """CLI supports --list and --filter (including clean non-zero exit on unmatched filter)."""
    rc_list = bench_mod.main(["--list"])
    assert rc_list == 0
    listed = [line.strip() for line in capsys.readouterr().out.splitlines() if line.strip()]
    assert listed == EXPECTED_BENCHMARKS

    filtered = bench_mod.run_benchmarks(quick=True, filter_pattern="lease_accounting,valuation_engine")
    assert [r.name for r in filtered.results] == ["lease_accounting", "valuation_engine"]
    assert filtered.results[0].throughput_unit == "audits/sec"
    assert filtered.results[1].throughput_unit == "valuations/sec"
    for res in filtered.results:
        assert res.min_ms > 0.0
        assert res.throughput > 0.0

    rc_bad = bench_mod.main(["--quick", "--filter", "nonexistent_engine_xyz"])
    assert rc_bad == 2
    err = capsys.readouterr().err
    assert "No benchmarks matched" in err


def test_percentile_helper_edge_cases(bench_mod: ModuleType) -> None:
    """Linear percentile interpolation handles singletons, ranges, and rejects empty input."""
    assert bench_mod._percentile([4.2], 95.0) == pytest.approx(4.2)
    assert bench_mod._percentile([10.0, 20.0, 30.0, 40.0, 50.0], 50.0) == pytest.approx(30.0)
    assert bench_mod._percentile([10.0, 20.0, 30.0, 40.0, 50.0], 95.0) == pytest.approx(48.0)
    with pytest.raises(ValueError, match="empty"):
        bench_mod._percentile([], 95.0)
