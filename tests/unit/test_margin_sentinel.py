"""Unit tests for Margin Sentinel Longitudinal Drift & Early-Warning Engine."""
from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest

from omni_one.infra.store import LocalStore
from omni_one.packs.close_diff import diff_closes
from omni_one.packs.close_memory import CloseMemory
from omni_one.packs.margin_sentinel import (
    SENTINEL_SCHEMA_VERSION,
    analyze_margin_sentinel,
    make_demo_sentinel_series,
    render_sentinel_markdown,
    render_sentinel_terminal,
)
from omni_one.packs.seller_close import build_daily_close
from omni_one.packs.seller_os import build_seller_briefing, ingest_seller_folder
from omni_one.packs.seller_scenarios import run_all_scenarios


def _make_close_row(
    seq: int,
    *,
    gmv: float = 1000.0,
    fees: float = 60.0,
    shipping: float = 50.0,
    cogs: float = 290.0,
    money_at_risk_usd: float = 20.0,
    true_profit: float | None = None,
    margin_pct: float | None = None,
    chain_prev: str = "",
    chain_hash: str = "",
    shop: str = "Test Shop",
) -> dict[str, Any]:
    tp = round(gmv - fees - shipping - cogs, 2) if true_profit is None else true_profit
    mp = round((tp / gmv) * 100.0, 4) if (margin_pct is None and gmv > 0) else (margin_pct or 0.0)
    row: dict[str, Any] = {
        "seq": seq,
        "date": f"2026-10-{seq:02d}",
        "shop": shop,
        "kpis": {
            "gmv": gmv,
            "fees": fees,
            "shipping": shipping,
            "cogs": cogs,
            "true_profit": tp,
            "margin_pct": mp,
            "money_at_risk_usd": money_at_risk_usd,
        },
    }
    if chain_prev or chain_hash:
        row["proof"] = {
            "chain_prev": chain_prev,
            "chain_hash": chain_hash,
        }
    return row


def test_insufficient_history_empty_one_day_and_two_day():
    for count in (0, 1, 2):
        series = make_demo_sentinel_series(seed=42, days=count, shop="Small Shop")
        report = analyze_margin_sentinel(series, shop="Small Shop")
        assert report["schema_version"] == SENTINEL_SCHEMA_VERSION
        assert report["shop"] == "Small Shop"
        assert report["observations"] == count
        assert report["sufficient_history"] is False
        assert report["status"] == "INSUFFICIENT_DATA"
        assert report["severity_score"] == 0
        assert report["total_estimated_30d_impact_usd"] == 0.0
        assert report["alerts"] == []
        assert "\n" not in report["summary"]
        assert "INSUFFICIENT_DATA" in report["summary"]
        assert set(report["metrics"].keys()) == {
            "margin_pct",
            "fee_rate_pct",
            "shipping_rate_pct",
            "cogs_rate_pct",
            "gmv",
            "money_at_risk_usd",
        }
        if count == 2:
            assert report["vcp_chain"]["checked"] is True
            assert report["vcp_chain"]["links_checked"] == 1
            assert report["vcp_chain"]["chain_intact"] is True
        else:
            assert report["vcp_chain"]["checked"] is False
            assert report["vcp_chain"]["links_checked"] == 0

        # Renderers never crash on insufficient data
        term = render_sentinel_terminal(report)
        md = render_sentinel_markdown(report)
        assert "INSUFFICIENT_DATA" in term
        assert "INSUFFICIENT_DATA" in md


@pytest.mark.parametrize("seed", [1, 7, 42, 99, 2026])
def test_healthy_14_day_demo_series_across_seeds(seed: int):
    series = make_demo_sentinel_series(seed=seed, days=14, shop="Maya Craft Studio", inject_drift=False)
    assert len(series) == 14
    report = analyze_margin_sentinel(series, shop="Maya Craft Studio")

    assert report["schema_version"] == "sentinel-1.0"
    assert report["shop"] == "Maya Craft Studio"
    assert report["observations"] == 14
    assert report["sufficient_history"] is True
    assert report["status"] == "HEALTHY"
    assert report["severity_score"] == 0
    assert report["total_estimated_30d_impact_usd"] == 0.0
    assert report["alerts"] == []
    assert report["vcp_chain"] == {
        "checked": True,
        "links_checked": 13,
        "chain_intact": True,
        "broken_indices": [],
    }
    assert 60.0 <= report["metrics"]["margin_pct"]["baseline_median"] <= 63.0
    assert report["metrics"]["margin_pct"]["trend"] == "stable"
    assert "HEALTHY" in report["summary"]

    # Bonus check: consecutive demo closes also verify CHAIN_INTACT in close_diff
    pair_diff = diff_closes(series[0], series[1])
    assert pair_diff["vcp_chain"]["chain_intact"] is True


def test_drifted_14_day_demo_series_detects_silent_fee_and_cogs_creep():
    series = make_demo_sentinel_series(seed=42, days=14, shop="Maya Craft Studio", inject_drift=True)
    report = analyze_margin_sentinel(series, shop="Maya Craft Studio")

    assert report["schema_version"] == "sentinel-1.0"
    assert report["observations"] == 14
    assert report["sufficient_history"] is True
    assert report["status"] in ("ALERT", "CRITICAL")
    assert 35 <= report["severity_score"] <= 100
    assert report["total_estimated_30d_impact_usd"] > 500.0
    assert report["vcp_chain"]["chain_intact"] is True
    assert report["vcp_chain"]["links_checked"] == 13

    codes = {a["code"] for a in report["alerts"]}
    assert {"margin_erosion", "fee_rate_creep", "cogs_drift"}.issubset(codes)
    assert "shipping_ratio_spike" not in codes
    assert "gmv_velocity_drop" not in codes
    assert "risk_exposure_surge" not in codes

    # Every alert is properly structured with [sentinel:close_14] citation
    for alert in report["alerts"]:
        assert alert["citation"] == "[sentinel:close_14]"
        assert alert["severity"] in ("WATCH", "ALERT", "CRITICAL")
        assert alert["estimated_30d_impact_usd"] > 0.0
        assert alert["title"]
        assert alert["action"]

    # Non-overlapping accounting: total_estimated_30d_impact_usd must NOT double-count
    # composite margin_erosion + its component fee_rate_creep/cogs_drift drags
    raw_sum = sum(a["estimated_30d_impact_usd"] for a in report["alerts"])
    assert report["total_estimated_30d_impact_usd"] < raw_sum

    # Longitudinal trends show deteriorating margin, fees, and COGS
    assert report["metrics"]["margin_pct"]["trend"] == "deteriorating"
    assert report["metrics"]["margin_pct"]["slope_per_close"] < 0
    assert report["metrics"]["fee_rate_pct"]["trend"] == "deteriorating"
    assert report["metrics"]["fee_rate_pct"]["slope_per_close"] > 0
    assert report["metrics"]["cogs_rate_pct"]["trend"] == "deteriorating"
    assert report["metrics"]["cogs_rate_pct"]["slope_per_close"] > 0


def test_individual_detector_margin_erosion():
    # Flat baseline (mad == 0) tests relative/bps fallback too; shift margin directly without
    # triggering fee/shipping/cogs by reporting lower true_profit / margin_pct.
    series = [_make_close_row(i, gmv=1000.0, fees=60.0, shipping=50.0, cogs=290.0) for i in range(1, 8)]
    series.append(
        _make_close_row(
            8,
            gmv=1000.0,
            fees=60.0,
            shipping=50.0,
            cogs=290.0,
            true_profit=560.0,
            margin_pct=56.0,  # -4.0 pct pts vs 60.0% baseline
        )
    )
    report = analyze_margin_sentinel(series)
    codes = [a["code"] for a in report["alerts"]]
    assert codes == ["margin_erosion"]
    alert = report["alerts"][0]
    assert alert["delta"] == -4.0
    # 0.04 * 1000 * 30 = $1,200.00
    assert alert["estimated_30d_impact_usd"] == 1200.0
    assert report["total_estimated_30d_impact_usd"] == 1200.0
    assert alert["citation"] == "[sentinel:close_8]"
    assert alert["modified_z"] <= -2.5


def test_individual_detector_fee_rate_creep():
    # Fees rise +1.0 pt (6% -> 7%) while COGS drops -1.0 pt so total margin stays flat at 60%.
    series = [_make_close_row(i, gmv=1000.0, fees=60.0, shipping=50.0, cogs=290.0) for i in range(1, 8)]
    series.append(_make_close_row(8, gmv=1000.0, fees=70.0, shipping=50.0, cogs=280.0))
    report = analyze_margin_sentinel(series)
    codes = [a["code"] for a in report["alerts"]]
    assert codes == ["fee_rate_creep"]
    alert = report["alerts"][0]
    assert alert["delta"] == 1.0
    # 0.01 * 1000 * 30 = $300.00
    assert alert["estimated_30d_impact_usd"] == 300.0
    assert alert["modified_z"] >= 2.5


def test_individual_detector_shipping_ratio_spike():
    # Shipping rises +1.5 pts (5% -> 6.5%) while COGS offsets -1.5 pts so total margin stays flat.
    series = [_make_close_row(i, gmv=1000.0, fees=60.0, shipping=50.0, cogs=290.0) for i in range(1, 8)]
    series.append(_make_close_row(8, gmv=1000.0, fees=60.0, shipping=65.0, cogs=275.0))
    report = analyze_margin_sentinel(series)
    codes = [a["code"] for a in report["alerts"]]
    assert codes == ["shipping_ratio_spike"]
    alert = report["alerts"][0]
    assert alert["delta"] == 1.5
    # 0.015 * 1000 * 30 = $450.00
    assert alert["estimated_30d_impact_usd"] == 450.0
    assert alert["severity"] in ("ALERT", "CRITICAL")


def test_individual_detector_cogs_drift():
    # COGS rises +2.0 pts (29% -> 31%) while fees/shipping drop slightly so margin stays within -1.5 pts.
    series = [_make_close_row(i, gmv=1000.0, fees=60.0, shipping=50.0, cogs=290.0) for i in range(1, 8)]
    series.append(_make_close_row(8, gmv=1000.0, fees=55.0, shipping=45.0, cogs=310.0))
    report = analyze_margin_sentinel(series)
    codes = [a["code"] for a in report["alerts"]]
    assert codes == ["cogs_drift"]
    alert = report["alerts"][0]
    assert alert["delta"] == 2.0
    # 0.02 * 1000 * 30 = $600.00
    assert alert["estimated_30d_impact_usd"] == 600.0


def test_individual_detector_gmv_velocity_drop_and_tukey_fence():
    # Stable GMV around $1000 with slight variation, constant cost ratios (6%, 5%, 29% -> 60% margin).
    gmv_hist = [980.0, 1010.0, 990.0, 1020.0, 1000.0, 995.0, 1005.0]
    series = [
        _make_close_row(
            i + 1,
            gmv=g,
            fees=round(g * 0.06, 2),
            shipping=round(g * 0.05, 2),
            cogs=round(g * 0.29, 2),
        )
        for i, g in enumerate(gmv_hist)
    ]
    # Latest day GMV crashes -30% to $700 while keeping cost ratios identical.
    series.append(_make_close_row(8, gmv=700.0, fees=42.0, shipping=35.0, cogs=203.0))

    report = analyze_margin_sentinel(series)
    codes = [a["code"] for a in report["alerts"]]
    assert codes == ["gmv_velocity_drop"]
    alert = report["alerts"][0]
    assert alert["baseline"] == 1000.0
    assert alert["latest"] == 700.0
    assert alert["delta"] == -300.0
    assert alert["modified_z"] <= -2.0
    assert report["metrics"]["gmv"]["latest"] < report["metrics"]["gmv"]["lower_fence"]
    # Lost daily GMV $300 * 60% baseline margin * 30 days = $5,400.00
    assert alert["estimated_30d_impact_usd"] == 5400.0


def test_individual_detector_risk_exposure_surge():
    series = [
        _make_close_row(i, gmv=1000.0, fees=60.0, shipping=50.0, cogs=290.0, money_at_risk_usd=25.0)
        for i in range(1, 8)
    ]
    series.append(
        _make_close_row(8, gmv=1000.0, fees=60.0, shipping=50.0, cogs=290.0, money_at_risk_usd=185.0)
    )
    report = analyze_margin_sentinel(series)
    codes = [a["code"] for a in report["alerts"]]
    assert codes == ["risk_exposure_surge"]
    alert = report["alerts"][0]
    assert alert["baseline"] == 25.0
    assert alert["latest"] == 185.0
    assert alert["delta"] == 160.0
    assert alert["estimated_30d_impact_usd"] == 160.0
    assert alert["severity"] in ("ALERT", "CRITICAL")


def test_exact_robust_statistics_median_mad_mod_z_iqr_and_ols():
    # Baseline margin_pct: [50, 52, 54, 56, 58] -> median=54, abs_devs=[4,2,0,2,4] -> mad=2
    # Tukey hinges (odd n=5): lower=[50,52] -> Q1=51, upper=[56,58] -> Q3=57, IQR=6
    # Latest margin_pct: 60 -> delta=+6, mod_z = 0.6745 * 6 / 2 = 2.0235
    # Full series: [50, 52, 54, 56, 58, 60] -> exact OLS slope = +2.0 / close
    margins = [50.0, 52.0, 54.0, 56.0, 58.0, 60.0]
    series = [
        _make_close_row(
            i + 1,
            gmv=1000.0,
            fees=60.0,
            shipping=50.0,
            cogs=290.0,
            true_profit=m * 10.0,
            margin_pct=m,
        )
        for i, m in enumerate(margins)
    ]
    report = analyze_margin_sentinel(series)
    m_stat = report["metrics"]["margin_pct"]
    assert m_stat["baseline_median"] == 54.0
    assert m_stat["mad"] == 2.0
    assert m_stat["q1"] == 51.0
    assert m_stat["q3"] == 57.0
    assert m_stat["iqr"] == 6.0
    assert m_stat["latest"] == 60.0
    assert m_stat["delta"] == 6.0
    assert m_stat["modified_z"] == pytest.approx(2.024, abs=0.002)
    assert m_stat["slope_per_close"] == pytest.approx(2.0, abs=1e-4)
    assert m_stat["trend"] == "improving"
    assert report["status"] == "HEALTHY"


def test_broken_vcp_hash_chain_detection():
    series = make_demo_sentinel_series(seed=42, days=10, inject_drift=False)

    # 1. Tamper middle link's chain_prev
    broken_mid = copy.deepcopy(series)
    broken_mid[5]["proof"]["chain_prev"] = "deadbeef" * 8
    rep_mid = analyze_margin_sentinel(broken_mid)
    assert rep_mid["vcp_chain"]["checked"] is True
    assert rep_mid["vcp_chain"]["links_checked"] == 9
    assert rep_mid["vcp_chain"]["chain_intact"] is False
    assert 5 in rep_mid["vcp_chain"]["broken_indices"]
    assert "VCP CHAIN BROKEN" in rep_mid["summary"]

    # 2. Tamper tail entry's chain_hash (caught via SHA-256 self-hash verification)
    broken_tail = copy.deepcopy(series)
    broken_tail[-1]["proof"]["chain_hash"] = "0" * 64
    rep_tail = analyze_margin_sentinel(broken_tail)
    assert rep_tail["vcp_chain"]["checked"] is True
    assert rep_tail["vcp_chain"]["chain_intact"] is False
    assert 9 in rep_tail["vcp_chain"]["broken_indices"]


def test_close_memory_compact_row_compatibility(tmp_path: Path):
    # 1. Direct synthetic CloseMemory compact row format (top-level + data + chain_prev/chain_hash)
    compact_rows: list[dict[str, Any]] = []
    prev = "GENESIS"
    for seq in range(1, 9):
        h = f"hash_{seq:02d}"
        cogs = 290.0 if seq < 8 else 340.0  # +5.0 pct pts COGS jump on close 8
        fees = 60.0 if seq < 8 else 80.0    # +2.0 pct pts fee jump on close 8
        tp = round(1000.0 - fees - 50.0 - cogs, 2)
        compact_rows.append(
            {
                "seq": seq,
                "date": f"2026-10-{seq:02d}",
                "gmv": 1000.0,
                "true_profit": tp,
                "margin_pct": round(tp / 10.0, 2),
                "money_at_risk_usd": 20.0,
                "chain_prev": prev,
                "chain_hash": h,
                "data": {
                    "gmv": 1000.0,
                    "fees": fees,
                    "shipping": 50.0,
                    "cogs": cogs,
                    "true_profit": tp,
                    "margin_pct": round(tp / 10.0, 2),
                    "money_at_risk_usd": 20.0,
                },
            }
        )
        prev = h

    rep = analyze_margin_sentinel(compact_rows, shop="Compact Memory Shop")
    assert rep["observations"] == 8
    assert rep["sufficient_history"] is True
    assert rep["vcp_chain"]["checked"] is True
    assert rep["vcp_chain"]["links_checked"] == 7
    assert rep["vcp_chain"]["chain_intact"] is True
    codes = {a["code"] for a in rep["alerts"]}
    assert {"margin_erosion", "fee_rate_creep", "cogs_drift"}.issubset(codes)
    assert rep["alerts"][0]["citation"] == "[sentinel:close_8]"

    # 2. Real CloseMemory + LocalStore integration (actual close_history_list rows!)
    store = LocalStore(data_root=tmp_path / "store", duckdb_path=tmp_path / "store" / "mem.duckdb")
    shop = "Kyoto Tea Co"
    for day_idx in range(1, 6):
        d = tmp_path / f"day{day_idx}"
        d.mkdir(parents=True, exist_ok=True)
        fee = 3.00 if day_idx < 5 else 18.00  # fee spike on day 5
        unit_cost = 8.00 if day_idx < 5 else 12.00  # COGS spike on day 5
        (d / "shopify_orders.csv").write_text(
            "order_id,date,product,qty,gross_usd,fee_usd,shipping_usd,channel\n"
            f"O-{day_idx},2026-10-0{day_idx},Matcha Whisk Set,4,100.00,{fee:.2f},8.00,shopify\n",
            encoding="utf-8",
        )
        (d / "inventory.csv").write_text(
            "sku,product,on_hand,sold_last_7d,lead_time_days,supplier\n"
            "MWS-1,Matcha Whisk Set,20,4,5,KyotoGoods\n",
            encoding="utf-8",
        )
        (d / "supplier_invoice.txt").write_text(
            f"Invoice KyotoGoods\nMatcha Whisk Set - 20 units @ ${unit_cost:.2f} = ${unit_cost * 20:.2f}\n",
            encoding="utf-8",
        )
        ev, _ = ingest_seller_folder(d)
        build_daily_close(
            ev,
            build_seller_briefing(ev),
            run_all_scenarios(ev),
            date_str=f"2026-10-0{day_idx}",
            shop=shop,
            source_folder=d,
            memory_store=store,
            remember=True,
        )

    mem = CloseMemory(store=store)
    raw_rows = store.close_history_list(shop, limit=30)
    assert len(raw_rows) == 5
    real_rep = analyze_margin_sentinel(raw_rows, shop=shop)
    assert real_rep["observations"] == 5
    assert real_rep["vcp_chain"]["chain_intact"] is True
    assert real_rep["status"] in ("ALERT", "CRITICAL")
    real_codes = {a["code"] for a in real_rep["alerts"]}
    assert {"margin_erosion", "fee_rate_creep", "cogs_drift"}.issubset(real_codes)

    # Compact get_history()["series"] rows also work cleanly without crashing
    hist_series = mem.get_history(shop, limit=30)["series"]
    hist_rep = analyze_margin_sentinel(hist_series, shop=shop)
    assert hist_rep["observations"] == 5
    assert "margin_erosion" in {a["code"] for a in hist_rep["alerts"]}


def test_pure_sidecar_non_mutation_determinism_and_renderers():
    series_a = make_demo_sentinel_series(seed=42, days=14, shop="Maya Craft Studio", inject_drift=True)
    series_b = make_demo_sentinel_series(seed=42, days=14, shop="Maya Craft Studio", inject_drift=True)
    assert series_a == series_b

    snapshot = copy.deepcopy(series_a)
    rep_1 = analyze_margin_sentinel(series_a, shop="Maya Craft Studio")
    rep_2 = analyze_margin_sentinel(series_b, shop="Maya Craft Studio")

    # Never mutates input
    assert series_a == snapshot
    # Bit-for-bit deterministic output
    assert rep_1 == rep_2
    assert rep_1["deterministic"] is True
    assert rep_1["free"] is True
    assert rep_1["offline"] is True

    # Terminal renderer checks
    term = render_sentinel_terminal(rep_1)
    assert "OMNI-ONE MARGIN SENTINEL | Maya Craft Studio |" in term
    assert "LONGITUDINAL METRICS (14 closes)" in term
    assert "EARLY-WARNING ALERTS" in term
    assert "margin_erosion" in term
    assert "fee_rate_creep" in term
    assert "cogs_drift" in term
    assert "[sentinel:close_14]" in term
    assert "VCP CRYPTOGRAPHIC CHAIN AUDIT" in term
    assert "Intact: True" in term

    # Markdown renderer checks
    md = render_sentinel_markdown(rep_1)
    assert "## Omni-One Margin Sentinel: Maya Craft Studio — `" in md
    assert "### Longitudinal Metrics" in md
    assert "| Metric | Baseline Median | Latest | Delta | Mod-Z | Slope/Close | Trend |" in md
    assert "### Early-Warning Alerts" in md
    assert "`margin_erosion`" in md
    assert "`[sentinel:close_14]`" in md
    assert "### VCP Cryptographic Chain Audit" in md
    assert "**Chain Intact**: `True`" in md

    # Healthy report renders cleanly in both formats
    healthy_rep = analyze_margin_sentinel(
        make_demo_sentinel_series(seed=42, days=14, shop="Healthy Shop", inject_drift=False),
        shop="Healthy Shop",
    )
    assert "No anomalies detected" in render_sentinel_terminal(healthy_rep)
    assert "No anomalies detected" in render_sentinel_markdown(healthy_rep)


def test_single_day_baseline_outlier_robustness():
    # A single historical freak day (day 3) should NOT corrupt Median/MAD baseline.
    series = [
        _make_close_row(i, gmv=1000.0, fees=60.0, shipping=50.0, cogs=290.0, money_at_risk_usd=20.0)
        for i in range(1, 11)
    ]
    # Inject massive single-day outlier in historical baseline (day 3: 5% margin, $8000 GMV)
    series[2] = _make_close_row(
        3, gmv=8000.0, fees=3200.0, shipping=1600.0, cogs=2800.0, money_at_risk_usd=900.0
    )

    # Latest day is normal -> must stay HEALTHY despite day 3 outlier
    rep_healthy = analyze_margin_sentinel(series)
    assert rep_healthy["status"] == "HEALTHY"
    assert rep_healthy["alerts"] == []
    assert rep_healthy["metrics"]["margin_pct"]["baseline_median"] == 60.0

    # Latest day drops margin by -5 pts -> still caught despite day 3 outlier inflating std dev
    drifted = copy.deepcopy(series)
    drifted[-1] = _make_close_row(10, gmv=1000.0, fees=80.0, shipping=50.0, cogs=320.0)
    rep_drift = analyze_margin_sentinel(drifted)
    codes = {a["code"] for a in rep_drift["alerts"]}
    assert {"margin_erosion", "fee_rate_creep", "cogs_drift"}.issubset(codes)
    assert rep_drift["status"] in ("ALERT", "CRITICAL")


def test_zero_gmv_nan_and_sparse_entries_never_crash():
    weird_series: list[dict[str, Any]] = [
        {"date": "2026-10-01", "kpis": {"gmv": 0.0, "fees": 0.0, "shipping": 0.0, "cogs": 0.0}},
        {"date": "2026-10-02", "kpis": {"gmv": float("nan"), "margin_pct": float("inf")}},
        {},
        {"date": "2026-10-04", "kpis": {"gmv": 0.0, "money_at_risk_usd": None}},
    ]
    report = analyze_margin_sentinel(weird_series)
    assert report["observations"] == 4
    assert report["sufficient_history"] is True
    assert report["status"] == "HEALTHY"
    assert report["alerts"] == []
    assert report["total_estimated_30d_impact_usd"] == 0.0
    assert render_sentinel_terminal(report)
    assert render_sentinel_markdown(report)

