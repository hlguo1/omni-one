"""Comprehensive unit tests for Working-Capital Cash Runway Engine (`cash_runway.py`)."""
from __future__ import annotations

import copy
from decimal import Decimal
from typing import Any

import pytest

from omni_one.packs import cash_runway
from omni_one.packs.cash_runway import (
    DEFAULT_PAYOUT_LAGS_DAYS,
    RUNWAY_SCHEMA_VERSION,
    SUPPORTED_SUPPLIER_TERMS,
    make_demo_runway_scenario,
    render_runway_markdown,
    render_runway_terminal,
    simulate_cash_runway,
)
from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve


def _make_close(
    *,
    gmv: float = 400.0,
    fees: float = 40.0,
    shipping: float = 30.0,
    cogs: float = 130.0,
    true_profit: float | None = None,
    reorder_sheet: list[dict[str, Any]] | None = None,
    date_str: str = "2026-10-10",
    shop: str = "Test Ceramic Co.",
) -> dict[str, Any]:
    net = round(gmv - fees - shipping, 2)
    tp = round(net - cogs, 2) if true_profit is None else true_profit
    return {
        "date": date_str,
        "shop": shop,
        "kpis": {
            "gmv": gmv,
            "fees": fees,
            "shipping": shipping,
            "net": net,
            "cogs": cogs,
            "true_profit": tp,
            "margin_pct": round(tp / gmv * 100.0, 2) if gmv > 0 else 0.0,
        },
        "reorder_sheet": [] if reorder_sheet is None else reorder_sheet,
    }


def _assert_exact_conservation(report: dict[str, Any]) -> None:
    """Assert exact per-day and global integer-cent cash conservation."""
    assert report["conservation_verified"] is True
    ledger = report["daily_ledger"]
    assert len(ledger) == report["horizon_days"]

    prev_closing = report["opening_cash_cents"]
    sum_inflows = 0
    sum_po = 0
    sum_bills = 0
    sum_tax = 0

    for idx, row in enumerate(ledger, 1):
        assert row["day"] == idx
        assert row["citation"] == f"[runway:day_{idx}]"
        assert row["opening_cents"] == prev_closing

        expected_closing = (
            row["opening_cents"]
            + row["inflows_cents"]
            - row["po_outflows_cents"]
            - row["bills_outflows_cents"]
            - row["tax_outflows_cents"]
        )
        assert row["closing_cents"] == expected_closing
        assert row["total_outflows_cents"] == (
            row["po_outflows_cents"] + row["bills_outflows_cents"] + row["tax_outflows_cents"]
        )
        assert row["net_flow_cents"] == row["inflows_cents"] - row["total_outflows_cents"]

        # USD fields match integer cents exactly
        assert Decimal(str(row["opening_usd"])) == Decimal(row["opening_cents"]) / Decimal(100)
        assert Decimal(str(row["closing_usd"])) == Decimal(row["closing_cents"]) / Decimal(100)

        sum_inflows += row["inflows_cents"]
        sum_po += row["po_outflows_cents"]
        sum_bills += row["bills_outflows_cents"]
        sum_tax += row["tax_outflows_cents"]
        prev_closing = row["closing_cents"]

    totals = report["totals"]
    assert totals["total_inflows_cents"] == sum_inflows
    assert totals["total_po_outflows_cents"] == sum_po
    assert totals["total_bills_outflows_cents"] == sum_bills
    assert totals["total_tax_outflows_cents"] == sum_tax
    assert report["ending_balance_cents"] == prev_closing
    assert (
        report["opening_cash_cents"] + sum_inflows - sum_po - sum_bills - sum_tax
        == report["ending_balance_cents"]
    )
    assert totals["net_cash_change_cents"] == report["ending_balance_cents"] - report["opening_cash_cents"]


# ---------------------------------------------------------------------------
# 1. Public API & Constants Contract
# ---------------------------------------------------------------------------


def test_public_api_and_constants_contract() -> None:
    assert RUNWAY_SCHEMA_VERSION == "runway-1.0"
    assert DEFAULT_PAYOUT_LAGS_DAYS == {
        "shopify": 2,
        "stripe": 2,
        "etsy": 3,
        "amazon": 14,
        "paypal": 1,
        "square": 1,
        "tiktok": 7,
        "ebay": 3,
    }
    assert SUPPORTED_SUPPLIER_TERMS == ("NET0", "NET15", "NET30", "SPLIT_50_50")
    assert set(cash_runway.__all__) == {
        "RUNWAY_SCHEMA_VERSION",
        "DEFAULT_PAYOUT_LAGS_DAYS",
        "SUPPORTED_SUPPLIER_TERMS",
        "simulate_cash_runway",
        "make_demo_runway_scenario",
        "render_runway_terminal",
        "render_runway_markdown",
    }


# ---------------------------------------------------------------------------
# 2. Exact Per-Day Integer-Cent Conservation Across 30 / 60 / 90+ Horizons
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("horizon_days", [1, 14, 30, 60, 90, 365])
@pytest.mark.parametrize("terms", SUPPORTED_SUPPLIER_TERMS)
def test_exact_integer_cent_conservation_across_horizons_and_terms(
    horizon_days: int,
    terms: str,
) -> None:
    close = _make_close(
        gmv=317.89,
        fees=31.47,
        shipping=19.93,
        cogs=101.23,
        reorder_sheet=[
            {"product": "Mug A", "est_cost_usd": 451.37},
            {"product": "Bowl B", "reorder_qty": 17, "unit_cost": 13.385},
        ],
    )
    fixed_bills = [
        {"name": "Shopify + Apps", "amount_usd": 89.37, "day": 3},
        {"name": "Studio Rent", "amount_usd": 650.19, "day": 5},
        {"name": "Mid-Quarter Insurance", "amount_usd": 214.83, "day": 45},
        {"name": "Late Storage", "amount_usd": 175.05, "day": 75},
    ]

    report = simulate_cash_runway(
        close,
        opening_cash_usd=1234.57,
        horizon_days=horizon_days,
        payout_lag_days=3,
        supplier_terms=terms,
        fixed_bills=fixed_bills,
        quarterly_tax_day=15,
        safety_buffer_usd=512.39,
    )

    assert report["schema_version"] == RUNWAY_SCHEMA_VERSION
    assert report["supplier_terms"] == terms
    assert report["horizon_days"] == horizon_days
    _assert_exact_conservation(report)


# ---------------------------------------------------------------------------
# 3. Demo Squeeze Scenario & Terms Relief
# ---------------------------------------------------------------------------


def test_demo_squeeze_scenario_net0_squeeze_flips_positive_under_split_and_net15() -> None:
    scenario = make_demo_runway_scenario(seed=42, shop="Demo Ceramic Studio")
    assert scenario["opening_cash_usd"] == 850.0
    assert scenario["payout_lag_days"] == 3
    assert len(scenario["fixed_bills"]) == 2
    assert scenario["fixed_bills"][0]["day"] == 3
    assert scenario["fixed_bills"][1]["day"] == 5

    # Deterministic repeatability
    assert make_demo_runway_scenario(seed=42, shop="Demo Ceramic Studio") == scenario

    net0_report = simulate_cash_runway(**scenario)
    _assert_exact_conservation(net0_report)
    assert net0_report["shop"] == "Demo Ceramic Studio"
    assert net0_report["status"] == "SQUEEZE_RISK"
    assert net0_report["trough_balance_usd"] < 0.0
    assert net0_report["cash_positive_all_days"] is False
    assert net0_report["first_negative_day"] == 1
    assert net0_report["days_of_runway"] == 0
    assert net0_report["max_safe_owner_draw_today_usd"] == 0.0

    # What-if supplier terms strictly improve trough
    what_if = net0_report["what_if_terms"]
    assert list(what_if.keys()) == ["NET0", "SPLIT_50_50", "NET15", "NET30"]
    assert what_if["NET0"]["trough_lift_vs_net0_usd"] == 0.0
    assert what_if["SPLIT_50_50"]["trough_lift_vs_net0_usd"] > 0.0
    assert what_if["SPLIT_50_50"]["trough_balance_usd"] > 0.0
    assert what_if["NET15"]["trough_lift_vs_net0_usd"] > what_if["SPLIT_50_50"]["trough_lift_vs_net0_usd"]
    assert what_if["NET15"]["status"] == "COMFORTABLE"
    assert what_if["NET30"]["status"] == "COMFORTABLE"

    # Cross-check what_if_terms matches running simulate_cash_runway directly for each term
    for term in ("SPLIT_50_50", "NET15", "NET30"):
        direct = simulate_cash_runway(**{**scenario, "supplier_terms": term})
        _assert_exact_conservation(direct)
        assert direct["trough_balance_usd"] == what_if[term]["trough_balance_usd"]
        assert direct["trough_day"] == what_if[term]["trough_day"]
        assert direct["status"] == what_if[term]["status"]
        assert direct["cash_positive_all_days"] is True
        assert direct["first_negative_day"] is None
        assert direct["days_of_runway"] is None


@pytest.mark.parametrize("seed", [0, 1, 7, 42, 99, 2026])
def test_demo_scenario_holds_across_seeds(seed: int) -> None:
    scenario = make_demo_runway_scenario(seed=seed)
    report = simulate_cash_runway(**scenario)
    _assert_exact_conservation(report)

    assert report["status"] in ("SQUEEZE_RISK", "TIGHT")
    assert report["what_if_terms"]["SPLIT_50_50"]["trough_balance_usd"] > 0.0
    assert report["what_if_terms"]["NET15"]["trough_lift_vs_net0_usd"] > 0.0
    assert report["what_if_terms"]["NET30"]["trough_lift_vs_net0_usd"] >= report["what_if_terms"]["NET15"]["trough_lift_vs_net0_usd"]
    assert report["what_if_terms"]["NET15"]["status"] == "COMFORTABLE"


# ---------------------------------------------------------------------------
# 4. Mathematical Bound on max_safe_owner_draw_today_usd
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("opening_cash", "safety_buffer", "payout_lag", "po_cost", "bills"),
    [
        # Trough-binding COMFORTABLE scenario (trough < opening)
        (2500.0, 500.0, 3, 600.0, [{"name": "Rent", "amount_usd": 450.0, "day": 4}]),
        # Opening-binding COMFORTABLE scenario (immediate inflows -> opening < trough)
        (1800.0, 500.0, 0, 0.0, []),
        # Fractional-cent precision check
        (2345.67, 512.39, 2, 419.83, [{"name": "Apps", "amount_usd": 89.47, "day": 2}]),
        # Zero safety buffer
        (1200.0, 0.0, 2, 300.0, [{"name": "Hosting", "amount_usd": 50.0, "day": 1}]),
    ],
)
def test_max_safe_owner_draw_mathematical_bound_exact(
    opening_cash: float,
    safety_buffer: float,
    payout_lag: int,
    po_cost: float,
    bills: list[dict[str, Any]],
) -> None:
    close = _make_close(
        gmv=500.0,
        fees=45.0,
        shipping=35.0,
        cogs=150.0,
        reorder_sheet=[{"product": "SKU-1", "est_cost_usd": po_cost}] if po_cost > 0 else [],
    )
    report = simulate_cash_runway(
        close,
        opening_cash_usd=opening_cash,
        horizon_days=30,
        payout_lag_days=payout_lag,
        supplier_terms="NET0",
        fixed_bills=bills,
        quarterly_tax_day=15,
        safety_buffer_usd=safety_buffer,
    )
    draw = report["max_safe_owner_draw_today_usd"]
    assert draw > 0.0

    # Reducing opening_cash_usd by max_safe_owner_draw_today_usd MUST keep trough >= safety_buffer
    after_draw = simulate_cash_runway(
        close,
        opening_cash_usd=float(Decimal(str(opening_cash)) - Decimal(str(draw))),
        horizon_days=30,
        payout_lag_days=payout_lag,
        supplier_terms="NET0",
        fixed_bills=bills,
        quarterly_tax_day=15,
        safety_buffer_usd=safety_buffer,
    )
    assert after_draw["trough_balance_usd"] >= safety_buffer
    assert after_draw["opening_cash_usd"] >= safety_buffer
    assert after_draw["status"] == "COMFORTABLE"
    assert after_draw["max_safe_owner_draw_today_usd"] == 0.0

    # Drawing even $0.01 MORE violates either the trough floor or opening floor
    over_draw = simulate_cash_runway(
        close,
        opening_cash_usd=float(Decimal(str(opening_cash)) - Decimal(str(draw)) - Decimal("0.01")),
        horizon_days=30,
        payout_lag_days=payout_lag,
        supplier_terms="NET0",
        fixed_bills=bills,
        quarterly_tax_day=15,
        safety_buffer_usd=safety_buffer,
    )
    assert min(over_draw["opening_cash_usd"], over_draw["trough_balance_usd"]) < safety_buffer


def test_max_safe_owner_draw_is_zero_when_tight_or_squeeze() -> None:
    close = _make_close(
        gmv=300.0,
        fees=30.0,
        shipping=20.0,
        reorder_sheet=[{"product": "Mug", "est_cost_usd": 400.0}],
    )
    tight = simulate_cash_runway(
        close,
        opening_cash_usd=650.0,
        payout_lag_days=2,
        supplier_terms="NET0",
        safety_buffer_usd=500.0,
        quarterly_tax_day=None,
    )
    assert tight["status"] == "TIGHT"
    assert tight["trough_balance_usd"] == 250.0
    assert tight["max_safe_owner_draw_today_usd"] == 0.0

    squeeze = simulate_cash_runway(
        close,
        opening_cash_usd=300.0,
        payout_lag_days=2,
        supplier_terms="NET0",
        safety_buffer_usd=500.0,
        quarterly_tax_day=None,
    )
    assert squeeze["status"] == "SQUEEZE_RISK"
    assert squeeze["trough_balance_usd"] == -100.0
    assert squeeze["max_safe_owner_draw_today_usd"] == 0.0


# ---------------------------------------------------------------------------
# 5. All 4 Supplier Terms, Odd-Cent SPLIT_50_50, and PO Cost Extraction
# ---------------------------------------------------------------------------


def test_all_four_supplier_terms_scheduling_and_odd_cent_split_conservation() -> None:
    # Odd-cent PO = $100.01 (10001 cents): SPLIT_50_50 must split into $50.00 (Day 1) + $50.01 (Day 15)
    close = _make_close(
        gmv=100.0,
        fees=0.0,
        shipping=0.0,
        cogs=0.0,
        true_profit=0.0,
        reorder_sheet=[{"product": "Odd-Cent SKU", "est_cost_usd": 100.01}],
    )

    r_net0 = simulate_cash_runway(close, opening_cash_usd=500.0, horizon_days=30, payout_lag_days=0, supplier_terms="NET0", quarterly_tax_day=None)
    assert r_net0["daily_ledger"][0]["po_outflows_cents"] == 10001
    assert r_net0["totals"]["total_po_outflows_cents"] == 10001

    r_split = simulate_cash_runway(close, opening_cash_usd=500.0, horizon_days=30, payout_lag_days=0, supplier_terms=" split_50_50 ", quarterly_tax_day=None)
    assert r_split["supplier_terms"] == "SPLIT_50_50"
    assert r_split["daily_ledger"][0]["po_outflows_cents"] == 5000
    assert r_split["daily_ledger"][14]["po_outflows_cents"] == 5001
    assert r_split["totals"]["total_po_outflows_cents"] == 10001

    r_net15 = simulate_cash_runway(close, opening_cash_usd=500.0, horizon_days=30, payout_lag_days=0, supplier_terms="net15", quarterly_tax_day=None)
    assert r_net15["supplier_terms"] == "NET15"
    assert r_net15["daily_ledger"][0]["po_outflows_cents"] == 0
    assert r_net15["daily_ledger"][14]["po_outflows_cents"] == 10001
    assert r_net15["totals"]["total_po_outflows_cents"] == 10001

    r_net30 = simulate_cash_runway(close, opening_cash_usd=500.0, horizon_days=30, payout_lag_days=0, supplier_terms="NET30", quarterly_tax_day=None)
    assert r_net30["daily_ledger"][29]["po_outflows_cents"] == 10001
    assert r_net30["totals"]["total_po_outflows_cents"] == 10001

    # Short horizon (< 15 days): NET15/NET30 defer PO beyond horizon; SPLIT_50_50 pays only Day 1 tranche
    r_short_net15 = simulate_cash_runway(close, opening_cash_usd=500.0, horizon_days=10, payout_lag_days=0, supplier_terms="NET15", quarterly_tax_day=None)
    assert r_short_net15["totals"]["total_po_outflows_cents"] == 0

    r_short_split = simulate_cash_runway(close, opening_cash_usd=500.0, horizon_days=10, payout_lag_days=0, supplier_terms="SPLIT_50_50", quarterly_tax_day=None)
    assert r_short_split["totals"]["total_po_outflows_cents"] == 5000

    # Monotonicity across terms: NET0 <= SPLIT_50_50 <= NET15 <= NET30
    wi = r_net0["what_if_terms"]
    assert (
        wi["NET0"]["trough_balance_cents"]
        <= wi["SPLIT_50_50"]["trough_balance_cents"]
        <= wi["NET15"]["trough_balance_cents"]
        <= wi["NET30"]["trough_balance_cents"]
    )


def test_po_cost_derivation_from_qty_times_unit_cost_and_reorder_plan_fallback() -> None:
    # Exact Decimal ROUND_HALF_UP: 3 * 2.675 = 8.025 -> $8.03 (803 cents)
    close_unit = _make_close(
        gmv=100.0,
        fees=10.0,
        shipping=5.0,
        reorder_sheet=[{"product": "Candle", "reorder_qty": 3, "unit_cost": 2.675}],
    )
    r1 = simulate_cash_runway(close_unit, opening_cash_usd=500.0, horizon_days=10, payout_lag_days=0, supplier_terms="NET0", quarterly_tax_day=None)
    assert r1["totals"]["total_po_outflows_cents"] == 803

    # Real seller_close fallback: reorder_sheet omits cost, reorder_plan provides reorder_cost_usd
    close_plan = _make_close(
        gmv=200.0,
        fees=20.0,
        shipping=10.0,
        reorder_sheet=[{"product": "Ceramic Mug", "reorder_qty": 20, "supplier": "ClayWorks"}],
    )
    close_plan["reorder_plan"] = {
        "lines": [{"product": "Ceramic Mug", "reorder_qty": 20, "unit_cogs": 12.50, "reorder_cost_usd": 250.0}]
    }
    r2 = simulate_cash_runway(close_plan, opening_cash_usd=1000.0, horizon_days=10, payout_lag_days=0, supplier_terms="NET0", quarterly_tax_day=None)
    assert r2["totals"]["total_po_outflows_cents"] == 25000


# ---------------------------------------------------------------------------
# 6. Payout Lag Sensitivity & Negative-Net Inflow Floor
# ---------------------------------------------------------------------------


def test_payout_lag_sensitivity_monotonic_and_settlement_gating() -> None:
    close = _make_close(
        gmv=500.0,
        fees=50.0,
        shipping=50.0,
        cogs=150.0,
        reorder_sheet=[{"product": "SKU", "est_cost_usd": 600.0}],
    )
    bills = [{"name": "Rent", "amount_usd": 500.0, "day": 5}]
    lags = [0, 1, 2, 3, 7, 14, 30]
    troughs: list[int] = []
    endings: list[int] = []

    for lag in lags:
        rep = simulate_cash_runway(
            close,
            opening_cash_usd=1500.0,
            horizon_days=30,
            payout_lag_days=lag,
            supplier_terms="NET0",
            fixed_bills=bills,
            quarterly_tax_day=None,
        )
        _assert_exact_conservation(rep)
        for row in rep["daily_ledger"]:
            if row["day"] <= lag:
                assert row["inflows_cents"] == 0
                assert row["payout_settled"] is False
            else:
                assert row["inflows_cents"] == 40000
                assert row["payout_settled"] is True
        troughs.append(rep["trough_balance_cents"])
        endings.append(rep["ending_balance_cents"])

    # Strictly non-increasing trough and ending balance as payout lag increases
    for i in range(1, len(lags)):
        assert troughs[i] <= troughs[i - 1]
        assert endings[i] <= endings[i - 1]
    assert troughs[-1] < troughs[0]


def test_negative_daily_net_sales_inflow_floored_at_zero() -> None:
    # gmv - fees - shipping = 50 - 40 - 30 = -20 -> floored at 0
    close = _make_close(gmv=50.0, fees=40.0, shipping=30.0, cogs=10.0)
    rep = simulate_cash_runway(
        close,
        opening_cash_usd=1000.0,
        horizon_days=10,
        payout_lag_days=0,
        quarterly_tax_day=None,
    )
    _assert_exact_conservation(rep)
    assert rep["totals"]["total_inflows_cents"] == 0
    assert rep["ending_balance_cents"] == 100000


# ---------------------------------------------------------------------------
# 7. Fixed Bills & Quarterly Tax Remittance
# ---------------------------------------------------------------------------


def test_fixed_bills_exact_day_and_out_of_horizon_filtering() -> None:
    close = _make_close(gmv=100.0, fees=0.0, shipping=0.0, cogs=0.0, true_profit=0.0)
    bills = [
        {"name": "Bill A", "amount_usd": 120.50, "day": 3},
        {"name": "Bill B Same Day", "amount_usd": 79.50, "day": 3},
        {"name": "Bill Out Of Horizon", "amount_usd": 999.00, "day": 25},
        {"name": "Bill Zero Day Ignored", "amount_usd": 50.00, "day": 0},
    ]
    rep = simulate_cash_runway(
        close,
        opening_cash_usd=1000.0,
        horizon_days=14,
        payout_lag_days=0,
        fixed_bills=bills,
        quarterly_tax_day=None,
    )
    _assert_exact_conservation(rep)
    # Day 3 gets both bills ($120.50 + $79.50 = $200.00); day 25 & day 0 excluded
    assert rep["daily_ledger"][2]["bills_outflows_cents"] == 20000
    assert rep["totals"]["total_bills_outflows_cents"] == 20000
    assert rep["assumptions"]["fixed_bills_scheduled_count"] == 2


def test_quarterly_tax_remittance_auto_and_explicit_tax_reserve() -> None:
    close = _make_close(gmv=400.0, fees=40.0, shipping=30.0, cogs=130.0)  # true_profit = $200.00
    auto_tr = compute_tax_cash_reserve(close)  # default 25% income tax -> $50.00/day
    assert auto_tr["total_tax_reserve_usd"] == 50.0

    # Auto tax reserve on day 15 -> 50.00 * 15 = $750.00
    r_auto = simulate_cash_runway(
        close,
        opening_cash_usd=2000.0,
        horizon_days=30,
        payout_lag_days=0,
        quarterly_tax_day=15,
    )
    _assert_exact_conservation(r_auto)
    assert r_auto["daily_ledger"][14]["tax_outflows_cents"] == 75000
    assert r_auto["totals"]["total_tax_outflows_cents"] == 75000

    # Explicit custom tax_reserve (e.g. with 8% sales tax + 25% income tax -> $82.00/day * 10 = $820.00)
    custom_tr = compute_tax_cash_reserve(close, sales_tax_rate_pct=8.0, income_tax_rate_pct=25.0)
    assert custom_tr["total_tax_reserve_usd"] == 82.0
    r_custom = simulate_cash_runway(
        close,
        opening_cash_usd=2000.0,
        horizon_days=30,
        payout_lag_days=0,
        tax_reserve=custom_tr,
        quarterly_tax_day=10,
    )
    _assert_exact_conservation(r_custom)
    assert r_custom["daily_ledger"][9]["tax_outflows_cents"] == 82000
    assert r_custom["totals"]["total_tax_outflows_cents"] == 82000

    # quarterly_tax_day=None or beyond horizon -> $0 tax outflow
    r_none = simulate_cash_runway(close, opening_cash_usd=2000.0, horizon_days=30, quarterly_tax_day=None)
    assert r_none["totals"]["total_tax_outflows_cents"] == 0

    r_beyond = simulate_cash_runway(close, opening_cash_usd=2000.0, horizon_days=10, quarterly_tax_day=15)
    assert r_beyond["totals"]["total_tax_outflows_cents"] == 0


# ---------------------------------------------------------------------------
# 8. Ranked Alerts & Citations
# ---------------------------------------------------------------------------


def test_ranked_alerts_all_four_codes_and_citations() -> None:
    scenario = make_demo_runway_scenario(seed=42)
    report = simulate_cash_runway(**scenario)
    alerts = report["alerts"]
    codes = [a["code"] for a in alerts]
    assert set(codes) == {
        "SQUEEZE_RISK",
        "SAFETY_BUFFER_BREACH",
        "PAYOUT_LAG_GAP",
        "PO_TIMING_CONFLICT",
    }

    # Severity ordering: CRITICAL <= HIGH <= MEDIUM <= WATCH
    rank = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "WATCH": 3}
    severities = [rank[a["severity"]] for a in alerts]
    assert severities == sorted(severities)
    assert alerts[0]["code"] == "SQUEEZE_RISK"

    for alert in alerts:
        assert alert["citation"] == f"[runway:day_{alert['day']}]"
        assert "$" in alert["action"]
        assert alert["amount_usd"] > 0.0


def test_po_timing_conflict_detects_day15_tax_collision_and_clean_has_no_alerts() -> None:
    close = _make_close(
        gmv=400.0,
        fees=40.0,
        shipping=30.0,
        cogs=130.0,
        reorder_sheet=[{"product": "Mug", "est_cost_usd": 500.0}],
    )
    # NET15 PO on day 15 collides with quarterly_tax_day=15
    rep_collide = simulate_cash_runway(
        close,
        opening_cash_usd=2000.0,
        horizon_days=30,
        payout_lag_days=0,
        supplier_terms="NET15",
        quarterly_tax_day=15,
    )
    po_alerts = [a for a in rep_collide["alerts"] if a["code"] == "PO_TIMING_CONFLICT"]
    assert len(po_alerts) == 1
    assert po_alerts[0]["day"] == 15
    assert po_alerts[0]["citation"] == "[runway:day_15]"
    assert "tax" in po_alerts[0]["title"].lower()

    # Clean comfortable scenario: no lag, no PO, no bills -> zero alerts
    clean_close = _make_close(gmv=400.0, fees=40.0, shipping=30.0, cogs=130.0, reorder_sheet=[])
    rep_clean = simulate_cash_runway(
        clean_close,
        opening_cash_usd=2500.0,
        horizon_days=30,
        payout_lag_days=0,
        quarterly_tax_day=None,
    )
    assert rep_clean["status"] == "COMFORTABLE"
    assert rep_clean["alerts"] == []


# ---------------------------------------------------------------------------
# 9. Input Validation (ValueError)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "kwargs",
    [
        {"horizon_days": 0},
        {"horizon_days": -10},
        {"horizon_days": 366},
        {"horizon_days": True},
        {"horizon_days": 30.5},
        {"payout_lag_days": -1},
        {"payout_lag_days": False},
        {"payout_lag_days": 2.5},
        {"supplier_terms": "NET60"},
        {"supplier_terms": ""},
        {"supplier_terms": "COD"},
        {"quarterly_tax_day": 0},
        {"quarterly_tax_day": -3},
        {"quarterly_tax_day": True},
        {"opening_cash_usd": float("nan")},
        {"opening_cash_usd": float("inf")},
        {"safety_buffer_usd": -1.0},
        {"safety_buffer_usd": float("nan")},
        {"fixed_bills": [{"name": "Bad Bill", "amount_usd": -25.0, "day": 3}]},
        {"fixed_bills": [{"name": "Bad Day", "amount_usd": 25.0, "day": True}]},
        {"fixed_bills": "not-a-list"},
    ],
)
def test_invalid_inputs_raise_value_error(kwargs: dict[str, Any]) -> None:
    close = _make_close()
    with pytest.raises(ValueError):
        simulate_cash_runway(close, **kwargs)


def test_non_dict_close_raises_value_error() -> None:
    with pytest.raises(ValueError):
        simulate_cash_runway("invalid")  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# 10. Pure-Sidecar Non-Mutation & Terminal / Markdown Renderers
# ---------------------------------------------------------------------------


def test_pure_sidecar_never_mutates_inputs_or_report() -> None:
    close = _make_close(
        gmv=420.0,
        fees=40.0,
        shipping=30.0,
        cogs=140.0,
        reorder_sheet=[{"product": "Ceramic Mug", "est_cost_usd": 650.0}],
    )
    tax_reserve = compute_tax_cash_reserve(close, sales_tax_rate_pct=6.5, income_tax_rate_pct=25.0)
    fixed_bills = [
        {"name": "Shopify + Apps", "amount_usd": 89.0, "day": 3},
        {"name": "Studio Rent", "amount_usd": 650.0, "day": 5},
    ]

    close_snap = copy.deepcopy(close)
    tax_snap = copy.deepcopy(tax_reserve)
    bills_snap = copy.deepcopy(fixed_bills)

    report = simulate_cash_runway(
        close,
        opening_cash_usd=850.0,
        horizon_days=30,
        payout_lag_days=3,
        supplier_terms="NET0",
        fixed_bills=fixed_bills,
        tax_reserve=tax_reserve,
        quarterly_tax_day=15,
    )

    assert close == close_snap
    assert tax_reserve == tax_snap
    assert fixed_bills == bills_snap

    report_snap = copy.deepcopy(report)
    term_out = render_runway_terminal(report)
    md_out = render_runway_markdown(report)
    assert report == report_snap
    assert term_out
    assert md_out


def test_terminal_and_markdown_renderers_sparkline_tables_and_escaping() -> None:
    scenario = make_demo_runway_scenario(seed=42, shop="Clay | Studio")
    report = simulate_cash_runway(**scenario)

    term = render_runway_terminal(report)
    assert "OMNI-ONE WORKING-CAPITAL CASH RUNWAY" in term
    assert "Clay | Studio" in term
    assert "SQUEEZE_RISK" in term
    assert "WHAT-IF SUPPLIER PAYMENT TERMS" in term
    assert "*NET0" in term
    assert "SPLIT_50_50" in term
    assert "NET15" in term
    assert "NET30" in term
    assert "[runway:day_" in term
    assert any(ch in "▁▂▃▄▅▆▇█" for ch in term)

    md = render_runway_markdown(report)
    assert "## Omni-One Working-Capital Cash Runway:" in md
    assert "Clay \\| Studio" in md
    assert "### What-If Supplier Payment Terms" in md
    assert "| **`NET0` (active)** |" in md
    assert "### Working-Capital Alerts" in md
    assert "`[runway:day_" in md
    assert any(ch in "▁▂▃▄▅▆▇█" for ch in md)

    # Edge cases: 90-day downsampled sparkline + flat-balance sparkline + alert-free render
    flat_close = _make_close(gmv=0.0, fees=0.0, shipping=0.0, cogs=0.0, reorder_sheet=[])
    flat_report = simulate_cash_runway(
        flat_close,
        opening_cash_usd=1000.0,
        horizon_days=90,
        payout_lag_days=0,
        quarterly_tax_day=None,
    )
    term_flat = render_runway_terminal(flat_report)
    md_flat = render_runway_markdown(flat_report)
    assert "90+ days (never negative)" in term_flat
    assert "No working-capital risks detected" in term_flat
    assert "▄" * 60 in term_flat
    assert "_No working-capital alerts" in md_flat
