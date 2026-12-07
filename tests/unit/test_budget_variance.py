"""Comprehensive unit tests for FP&A Budget-vs-Actuals & Price/Volume Engine (`budget_variance.py`)."""
from __future__ import annotations

import ast
import copy
import math
import random
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from omni_one.packs import budget_variance
from omni_one.packs.budget_variance import (
    BUDGET_SCHEMA_VERSION,
    BUDGET_STATUSES,
    LINE_CATEGORIES,
    LINE_KINDS,
    VARIANCE_DIRECTIONS,
    analyze_budget_variance,
    make_demo_budget_plan,
    render_budget_markdown,
    render_budget_terminal,
)


def _assert_no_nonfinite_floats(obj: Any, path: str = "report") -> None:
    """Recursively assert that no float anywhere in `obj` is NaN or Inf."""
    if isinstance(obj, float):
        assert math.isfinite(obj), f"Non-finite float at {path}: {obj!r}"
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _assert_no_nonfinite_floats(v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple)):
        for idx, item in enumerate(obj):
            _assert_no_nonfinite_floats(item, f"{path}[{idx}]")


# ---------------------------------------------------------------------------
# 1. Public API, Constants, Pure Stdlib & Hygiene Contract
# ---------------------------------------------------------------------------


def test_public_api_constants_stdlib_only_and_zero_type_ignore() -> None:
    assert BUDGET_SCHEMA_VERSION == "budget-1.0"
    assert LINE_KINDS == ("REVENUE", "EXPENSE")
    assert LINE_CATEGORIES == ("REVENUE", "COGS", "OPEX", "BELOW_LINE")
    assert VARIANCE_DIRECTIONS == ("FAVORABLE", "UNFAVORABLE", "ON_BUDGET")
    assert BUDGET_STATUSES == ("NO_DATA", "BEATING_PLAN", "ON_PLAN", "BUDGET_OVERRUN_ALERT")

    assert {
        "BUDGET_SCHEMA_VERSION",
        "make_demo_budget_plan",
        "analyze_budget_variance",
        "render_budget_terminal",
        "render_budget_markdown",
    }.issubset(set(budget_variance.__all__))

    src_path = Path(budget_variance.__file__).resolve()
    src_text = src_path.read_text(encoding="utf-8")

    # Zero `# type: ignore`, zero Python 3.11+ `datetime.UTC`, zero deprecated `utcnow`
    assert "type: ignore" not in src_text
    assert "datetime.UTC" not in src_text
    assert "utcnow" not in src_text

    # Pure Python stdlib only (zero third-party or internal imports)
    tree = ast.parse(src_text)
    stdlib_names = set(sys.stdlib_module_names)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                assert top in stdlib_names, f"Non-stdlib import detected: {alias.name}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            assert top in stdlib_names, f"Non-stdlib from-import detected: {node.module}"


# ---------------------------------------------------------------------------
# 2. Demo Plan Determinism, Structure & Exact Verified Metrics
# ---------------------------------------------------------------------------


def test_demo_budget_plan_determinism_structure_and_alternate_seeds() -> None:
    demo = make_demo_budget_plan(seed=42, shop="Northwind Roasters")
    assert demo == make_demo_budget_plan(seed=42, shop="Northwind Roasters")
    assert demo == make_demo_budget_plan(42, "Northwind Roasters")

    assert demo["shop"] == "Northwind Roasters"
    assert demo["fiscal_year"] == 2026
    assert demo["period_label"] == "2026-YTD-Q3"
    assert demo["completed_months"] == 9
    assert len(demo["lines"]) == 8
    assert len(demo["sku_pv"]) == 4

    expected_lines = [
        ("Net Revenue", "REVENUE", "REVENUE"),
        ("COGS", "EXPENSE", "COGS"),
        ("Fulfillment & Shipping", "EXPENSE", "OPEX"),
        ("Paid Marketing", "EXPENSE", "OPEX"),
        ("Payroll & Ops", "EXPENSE", "OPEX"),
        ("Software & Rent", "EXPENSE", "OPEX"),
        ("Depreciation & Interest", "EXPENSE", "BELOW_LINE"),
        ("Income Tax", "EXPENSE", "BELOW_LINE"),
    ]
    assert [(row["name"], row["kind"], row["category"]) for row in demo["lines"]] == expected_lines
    for idx, row in enumerate(demo["lines"], start=2):
        assert row["citation"] == f"[bva:{idx}]"
        assert {
            "line_id",
            "name",
            "kind",
            "category",
            "ytd_budget_usd",
            "ytd_actual_usd",
            "remaining_budget_usd",
            "citation",
        }.issubset(row.keys())

    expected_skus = ["SKU-TOTE-BLK", "SKU-MUG-CER", "SKU-COFFEE-12OZ", "SKU-HOODIE-M"]
    assert [row["sku"] for row in demo["sku_pv"]] == expected_skus
    for idx, row in enumerate(demo["sku_pv"], start=2):
        assert row["citation"] == f"[pv:{idx}]"
        assert {
            "sku",
            "name",
            "budget_units",
            "actual_units",
            "budget_price_usd",
            "actual_price_usd",
            "citation",
        }.issubset(row.keys())

    # Alternate seeds are deterministic, distinct, conserve to 0c, and show +volume / -price
    for alt_seed in (7, 99, 2026):
        alt = make_demo_budget_plan(seed=alt_seed, shop="Northwind Roasters")
        assert alt == make_demo_budget_plan(seed=alt_seed, shop="Northwind Roasters")
        assert alt != demo
        rep = analyze_budget_variance(alt)
        assert rep["variance_conservation_verified"] is True
        assert rep["pv_conservation_verified"] is True
        assert rep["reforecast_conservation_verified"] is True
        assert rep["total_volume_variance_cents"] > 0
        assert rep["total_price_variance_cents"] < 0

    for bad_seed in (True, False, 42.5, "42"):
        with pytest.raises(ValueError):
            make_demo_budget_plan(seed=bad_seed)  # type: ignore[arg-type]


def test_demo_exact_bva_pv_reforecast_and_conservation_metrics() -> None:
    demo = make_demo_budget_plan(seed=42, shop="Northwind Roasters")
    report = analyze_budget_variance(demo)
    assert report == analyze_budget_variance(demo)
    _assert_no_nonfinite_floats(report)

    assert report["schema_version"] == BUDGET_SCHEMA_VERSION
    assert report["shop"] == "Northwind Roasters"
    assert report["fiscal_year"] == 2026
    assert report["period_label"] == "2026-YTD-Q3"
    assert report["completed_months"] == 9
    assert report["status"] == "BUDGET_OVERRUN_ALERT"
    assert report["deterministic"] is True
    assert report["offline"] is True
    assert report["free"] is True

    # Exact YTD P&L totals
    assert report["ytd_budget_revenue_cents"] == 120_000_000
    assert report["ytd_budget_revenue_usd"] == 1_200_000.0
    assert report["ytd_actual_revenue_cents"] == 126_485_000
    assert report["ytd_actual_revenue_usd"] == 1_264_850.0
    assert report["ytd_revenue_variance_cents"] == 6_485_000
    assert report["ytd_revenue_variance_pct"] == 5.4

    assert report["ytd_budget_expense_cents"] == 108_372_000
    assert report["ytd_actual_expense_cents"] == 116_399_040
    assert report["ytd_budget_net_income_cents"] == 11_628_000
    assert report["ytd_budget_net_income_usd"] == 116_280.0
    assert report["ytd_actual_net_income_cents"] == 10_085_960
    assert report["ytd_actual_net_income_usd"] == 100_859.6
    assert report["net_income_variance_cents"] == -1_542_040
    assert report["net_income_variance_usd"] == -15_420.4
    assert report["net_income_variance_pct"] == -13.26

    # Exact Remaining & Full-Year Reforecast
    assert report["remaining_budget_net_income_cents"] == 5_411_200
    assert report["full_year_budget_net_income_cents"] == 17_039_200
    assert report["full_year_budget_net_income_usd"] == 170_392.0
    assert report["full_year_reforecast_net_income_cents"] == 15_497_160
    assert report["full_year_reforecast_net_income_usd"] == 154_971.6

    # Exact SKU Price/Volume decomposition totals
    assert report["total_sku_budget_rev_cents"] == 120_000_000
    assert report["total_sku_actual_rev_cents"] == 126_485_000
    assert report["total_volume_variance_cents"] == 12_300_000
    assert report["total_volume_variance_usd"] == 123_000.0
    assert report["total_price_variance_cents"] == -5_815_000
    assert report["total_price_variance_usd"] == -58_150.0
    assert report["total_sku_pv_variance_cents"] == 6_485_000
    assert report["total_sku_pv_variance_usd"] == 64_850.0

    # Exact 3-way conservation proofs (0c drift)
    assert report["variance_conservation_verified"] is True
    assert report["pv_conservation_verified"] is True
    assert report["reforecast_conservation_verified"] is True
    assert (
        sum(line["net_income_impact_cents"] for line in report["lines"])
        == report["net_income_variance_cents"]
    )
    assert (
        report["total_volume_variance_cents"] + report["total_price_variance_cents"]
        == report["total_sku_pv_variance_cents"]
    )
    assert (
        report["ytd_actual_net_income_cents"] + report["remaining_budget_net_income_cents"]
        == report["full_year_reforecast_net_income_cents"]
    )
    assert (
        report["full_year_reforecast_net_income_cents"] - report["full_year_budget_net_income_cents"]
        == report["net_income_variance_cents"]
    )

    # Line directions & ranked material drivers
    assert report["favorable_line_count"] == 4
    assert report["unfavorable_line_count"] == 3
    assert report["on_budget_line_count"] == 1
    assert report["material_driver_count"] == 6
    assert [d["name"] for d in report["material_drivers"]] == [
        "Net Revenue",
        "Paid Marketing",
        "COGS",
        "Fulfillment & Shipping",
        "Income Tax",
        "Software & Rent",
    ]
    assert [d["citation"] for d in report["material_drivers"]] == [
        "[bva:2]",
        "[bva:5]",
        "[bva:3]",
        "[bva:4]",
        "[bva:9]",
        "[bva:7]",
    ]
    assert all(d["recommended_action"] for d in report["material_drivers"])


# ---------------------------------------------------------------------------
# 3. Favorable vs Unfavorable Sign Conventions & Rounding Precision
# ---------------------------------------------------------------------------


def test_revenue_favorable_unfavorable_and_on_budget_signs() -> None:
    plan = {
        "lines": [
            {
                "line_id": "R-BEAT",
                "name": "DTC Sales",
                "kind": "REVENUE",
                "ytd_budget_usd": 1000.0,
                "ytd_actual_usd": 1250.0,
            },
            {
                "line_id": "R-MISS",
                "name": "Wholesale Sales",
                "kind": "REVENUE",
                "ytd_budget_usd": 1000.0,
                "ytd_actual_usd": 800.0,
            },
            {
                "line_id": "R-FLAT",
                "name": "Licensing",
                "kind": "REVENUE",
                "ytd_budget_usd": 500.0,
                "ytd_actual_usd": 500.0,
            },
        ]
    }
    rep = analyze_budget_variance(plan)
    by_id = {line["line_id"]: line for line in rep["lines"]}

    assert by_id["R-BEAT"]["raw_variance_cents"] == 25_000
    assert by_id["R-BEAT"]["net_income_impact_cents"] == 25_000
    assert by_id["R-BEAT"]["direction"] == "FAVORABLE"
    assert by_id["R-BEAT"]["variance_pct"] == 25.0

    assert by_id["R-MISS"]["raw_variance_cents"] == -20_000
    assert by_id["R-MISS"]["net_income_impact_cents"] == -20_000
    assert by_id["R-MISS"]["direction"] == "UNFAVORABLE"
    assert by_id["R-MISS"]["variance_pct"] == -20.0

    assert by_id["R-FLAT"]["raw_variance_cents"] == 0
    assert by_id["R-FLAT"]["net_income_impact_cents"] == 0
    assert by_id["R-FLAT"]["direction"] == "ON_BUDGET"
    assert by_id["R-FLAT"]["variance_pct"] == 0.0

    assert rep["net_income_variance_cents"] == 5_000
    assert rep["variance_conservation_verified"] is True


def test_expense_favorable_unfavorable_and_on_budget_signs() -> None:
    plan = {
        "lines": [
            {
                "line_id": "E-SAVE",
                "name": "Software",
                "kind": "EXPENSE",
                "ytd_budget_usd": 1000.0,
                "ytd_actual_usd": 850.0,
            },
            {
                "line_id": "E-OVER",
                "name": "Paid Ads",
                "kind": "EXPENSE",
                "ytd_budget_usd": 1000.0,
                "ytd_actual_usd": 1300.0,
            },
            {
                "line_id": "E-FLAT",
                "name": "Rent",
                "kind": "EXPENSE",
                "ytd_budget_usd": 500.0,
                "ytd_actual_usd": 500.0,
            },
        ]
    }
    rep = analyze_budget_variance(plan)
    by_id = {line["line_id"]: line for line in rep["lines"]}

    # Under-budget expense -> negative raw_variance, POSITIVE net_income_impact -> FAVORABLE
    assert by_id["E-SAVE"]["raw_variance_cents"] == -15_000
    assert by_id["E-SAVE"]["net_income_impact_cents"] == 15_000
    assert by_id["E-SAVE"]["direction"] == "FAVORABLE"
    assert by_id["E-SAVE"]["variance_pct"] == -15.0

    # Over-budget expense -> positive raw_variance, NEGATIVE net_income_impact -> UNFAVORABLE
    assert by_id["E-OVER"]["raw_variance_cents"] == 30_000
    assert by_id["E-OVER"]["net_income_impact_cents"] == -30_000
    assert by_id["E-OVER"]["direction"] == "UNFAVORABLE"
    assert by_id["E-OVER"]["variance_pct"] == 30.0

    assert by_id["E-FLAT"]["raw_variance_cents"] == 0
    assert by_id["E-FLAT"]["net_income_impact_cents"] == 0
    assert by_id["E-FLAT"]["direction"] == "ON_BUDGET"

    assert rep["net_income_variance_cents"] == -15_000
    assert rep["variance_conservation_verified"] is True


def test_exact_round_half_up_cent_precision_and_cents_or_currency_strings() -> None:
    plan = {
        "lines": [
            {
                "name": "Net Revenue",
                "kind": "revenue",  # lowercase normalized
                "ytd_budget_usd": "$1,000.005",  # ROUND_HALF_UP -> $1,000.01 (100_001c)
                "ytd_actual_usd": 1000.025,  # ROUND_HALF_UP -> $1,000.03 (100_003c; banker's gives .02)
                "remaining_budget_cents": 50_000,
            },
            {
                "name": "COGS",
                "kind": "expense",
                "ytd_budget_cents": 40_000,
                "ytd_actual_usd": Decimal("400.015"),  # ROUND_HALF_UP -> 40_002c
                "remaining_budget_usd": "$200.00",
            },
        ],
        "sku_pv": [
            {
                "sku": "SKU-HALF",
                "budget_units": 10,
                "actual_units": 12,
                "budget_price_usd": 2.675,  # ROUND_HALF_UP -> 268c
                "actual_price_cents": 265,
            }
        ],
    }
    rep = analyze_budget_variance(plan)
    assert rep["lines"][0]["ytd_budget_cents"] == 100_001
    assert rep["lines"][0]["ytd_actual_cents"] == 100_003
    assert rep["lines"][0]["remaining_budget_cents"] == 50_000
    assert rep["lines"][1]["ytd_actual_cents"] == 40_002
    assert rep["net_income_variance_cents"] == (100_003 - 100_001) + (40_000 - 40_002) == 0

    sku = rep["sku_pv"][0]
    assert sku["budget_price_cents"] == 268
    assert sku["actual_price_cents"] == 265
    assert sku["volume_variance_cents"] == (12 - 10) * 268 == 536
    assert sku["price_variance_cents"] == (265 - 268) * 12 == -36
    assert sku["total_variance_cents"] == 500
    assert rep["variance_conservation_verified"] is True
    assert rep["pv_conservation_verified"] is True
    assert rep["reforecast_conservation_verified"] is True


# ---------------------------------------------------------------------------
# 4. SKU Price/Volume Decomposition Identities
# ---------------------------------------------------------------------------


def test_sku_pv_pure_volume_and_pure_price_effects() -> None:
    plan = {
        "lines": [
            {"name": "Rev", "kind": "REVENUE", "ytd_budget_usd": 3000.0, "ytd_actual_usd": 3300.0}
        ],
        "sku_pv": [
            # Pure volume expansion: +50 units @ $20 -> +$1,000 volume, $0 price
            {
                "sku": "SKU-VOL-UP",
                "budget_units": 100,
                "actual_units": 150,
                "budget_price_usd": 20.0,
                "actual_price_usd": 20.0,
            },
            # Pure price discounting: 100 units, -$7 price -> $0 volume, -$700 price
            {
                "sku": "SKU-PRC-DN",
                "budget_units": 100,
                "actual_units": 100,
                "budget_price_usd": 10.0,
                "actual_price_usd": 3.0,
            },
        ],
    }
    rep = analyze_budget_variance(plan)
    by_sku = {s["sku"]: s for s in rep["sku_pv"]}

    assert by_sku["SKU-VOL-UP"]["volume_variance_cents"] == 100_000
    assert by_sku["SKU-VOL-UP"]["price_variance_cents"] == 0
    assert by_sku["SKU-VOL-UP"]["total_variance_cents"] == 100_000
    assert by_sku["SKU-VOL-UP"]["volume_direction"] == "FAVORABLE"
    assert by_sku["SKU-VOL-UP"]["price_direction"] == "ON_BUDGET"

    assert by_sku["SKU-PRC-DN"]["volume_variance_cents"] == 0
    assert by_sku["SKU-PRC-DN"]["price_variance_cents"] == -70_000
    assert by_sku["SKU-PRC-DN"]["total_variance_cents"] == -70_000
    assert by_sku["SKU-PRC-DN"]["volume_direction"] == "ON_BUDGET"
    assert by_sku["SKU-PRC-DN"]["price_direction"] == "UNFAVORABLE"

    assert rep["total_volume_variance_cents"] == 100_000
    assert rep["total_price_variance_cents"] == -70_000
    assert rep["total_sku_pv_variance_cents"] == 30_000
    assert rep["pv_conservation_verified"] is True


def test_sku_pv_mixed_interaction_and_zero_unit_or_price_edge_cases() -> None:
    plan = {
        "lines": [
            {"name": "Rev", "kind": "REVENUE", "ytd_budget_usd": 1000.0, "ytd_actual_usd": 1100.0}
        ],
        "sku_pv": [
            # Mixed: budget 200 @ $33.33, actual 237 @ $31.17
            {
                "sku": "SKU-MIX",
                "budget_units": 200,
                "actual_units": 237,
                "budget_price_usd": 33.33,
                "actual_price_usd": 31.17,
            },
            # Newly launched SKU (0 budget units -> budget_rev == 0, total_variance_pct == None)
            {
                "sku": "SKU-NEW",
                "budget_units": 0,
                "actual_units": 40,
                "budget_price_usd": 25.0,
                "actual_price_usd": 22.0,
            },
            # Discontinued SKU (0 actual units -> price variance is 0, full loss is volume)
            {
                "sku": "SKU-STOP",
                "budget_units": 50,
                "actual_units": 0,
                "budget_price_usd": 18.5,
                "actual_price_usd": 15.0,
            },
        ],
    }
    rep = analyze_budget_variance(plan)
    by_sku = {s["sku"]: s for s in rep["sku_pv"]}

    mix = by_sku["SKU-MIX"]
    assert mix["volume_variance_cents"] == (237 - 200) * 3333
    assert mix["price_variance_cents"] == (3117 - 3333) * 237
    assert mix["volume_variance_cents"] + mix["price_variance_cents"] == mix["total_variance_cents"]

    new_sku = by_sku["SKU-NEW"]
    assert new_sku["budget_rev_cents"] == 0
    assert new_sku["total_variance_pct"] is None
    assert new_sku["volume_variance_cents"] == 40 * 2500
    assert new_sku["price_variance_cents"] == (2200 - 2500) * 40
    assert new_sku["total_variance_cents"] == 40 * 2200

    stop = by_sku["SKU-STOP"]
    assert stop["actual_rev_cents"] == 0
    assert stop["price_variance_cents"] == 0
    assert stop["volume_variance_cents"] == -50 * 1850
    assert stop["total_variance_cents"] == -50 * 1850

    assert rep["pv_conservation_verified"] is True
    _assert_no_nonfinite_floats(rep)


def test_optional_sku_pv_omitted_or_none() -> None:
    plan = {
        "shop": "No SKU Shop",
        "lines": [
            {"name": "Net Revenue", "kind": "REVENUE", "ytd_budget_usd": 5000.0, "ytd_actual_usd": 5600.0},
            {"name": "COGS", "kind": "EXPENSE", "ytd_budget_usd": 2000.0, "ytd_actual_usd": 2050.0},
        ],
    }
    rep = analyze_budget_variance(plan)
    assert rep["sku_count"] == 0
    assert rep["sku_pv"] == []
    assert rep["total_volume_variance_cents"] == 0
    assert rep["total_price_variance_cents"] == 0
    assert rep["total_sku_pv_variance_cents"] == 0
    assert rep["pv_conservation_verified"] is True
    assert rep["variance_conservation_verified"] is True
    assert rep["reforecast_conservation_verified"] is True
    assert rep["status"] == "BEATING_PLAN"


# ---------------------------------------------------------------------------
# 5. Full-Year Reforecast Bridge
# ---------------------------------------------------------------------------


def test_full_year_reforecast_bridge_exact_identities() -> None:
    plan = {
        "fiscal_year": 2026,
        "period_label": "2026-YTD-Q2",
        "completed_months": 6,
        "lines": [
            {
                "name": "Net Revenue",
                "kind": "REVENUE",
                "ytd_budget_usd": 500_000.0,
                "ytd_actual_usd": 540_000.0,
                "remaining_budget_usd": 600_000.0,
            },
            {
                "name": "COGS",
                "kind": "EXPENSE",
                "category": "COGS",
                "ytd_budget_usd": 200_000.0,
                "ytd_actual_usd": 215_000.0,
                "remaining_budget_usd": 240_000.0,
            },
            {
                "name": "OpEx",
                "kind": "EXPENSE",
                "category": "OPEX",
                "ytd_budget_usd": 220_000.0,
                "ytd_actual_usd": 210_000.0,
                "remaining_budget_usd": 250_000.0,
            },
        ],
    }
    rep = analyze_budget_variance(plan)
    # YTD Budget NI: 500k - 420k = 80k; YTD Actual NI: 540k - 425k = 115k (+35k var)
    # Remaining Budget NI: 600k - 490k = 110k
    # FY Budget NI: 80k + 110k = 190k; FY Reforecast NI: 115k + 110k = 225k (190k + 35k)
    assert rep["ytd_budget_net_income_cents"] == 8_000_000
    assert rep["ytd_actual_net_income_cents"] == 11_500_000
    assert rep["net_income_variance_cents"] == 3_500_000
    assert rep["remaining_budget_net_income_cents"] == 11_000_000
    assert rep["full_year_budget_net_income_cents"] == 19_000_000
    assert rep["full_year_reforecast_net_income_cents"] == 22_500_000
    assert rep["reforecast_conservation_verified"] is True

    bridge = rep["reforecast_bridge"]
    assert bridge["full_year_budget_net_income_cents"] == 19_000_000
    assert bridge["ytd_net_income_variance_cents"] == 3_500_000
    assert bridge["full_year_reforecast_net_income_cents"] == 22_500_000
    assert bridge["ytd_actual_net_income_cents"] + bridge["remaining_budget_net_income_cents"] == 22_500_000


def test_zero_remaining_budget_full_year_equals_ytd() -> None:
    plan = {
        "completed_months": 12,
        "lines": [
            {"name": "Revenue", "kind": "REVENUE", "ytd_budget_usd": 1000.0, "ytd_actual_usd": 900.0},
            {"name": "Expense", "kind": "EXPENSE", "ytd_budget_usd": 600.0, "ytd_actual_usd": 650.0},
        ],
    }
    rep = analyze_budget_variance(plan)
    assert rep["remaining_budget_net_income_cents"] == 0
    assert rep["full_year_budget_net_income_cents"] == rep["ytd_budget_net_income_cents"]
    assert rep["full_year_reforecast_net_income_cents"] == rep["ytd_actual_net_income_cents"]
    assert rep["reforecast_conservation_verified"] is True


# ---------------------------------------------------------------------------
# 6. Materiality Threshold Boundaries & Driver Ranking
# ---------------------------------------------------------------------------


def test_material_threshold_exact_boundary_below_at_and_above() -> None:
    plan = {
        "lines": [
            # 4.99% -> NOT material at 5.0%
            {"line_id": "L-499", "name": "Below", "kind": "EXPENSE", "ytd_budget_usd": 100.0, "ytd_actual_usd": 104.99},
            # Exactly 5.00% -> MATERIAL at 5.0%
            {"line_id": "L-500", "name": "Exact", "kind": "EXPENSE", "ytd_budget_usd": 100.0, "ytd_actual_usd": 105.00},
            # -5.00% -> MATERIAL at 5.0%
            {"line_id": "L-NEG500", "name": "ExactFav", "kind": "EXPENSE", "ytd_budget_usd": 100.0, "ytd_actual_usd": 95.00},
            # 10.00% -> MATERIAL at 5.0% and at 10.0%
            {"line_id": "L-1000", "name": "Above", "kind": "REVENUE", "ytd_budget_usd": 100.0, "ytd_actual_usd": 110.00},
            # 0.00% -> NOT material at 5.0%, IS material at 0.0%
            {"line_id": "L-ZERO", "name": "Flat", "kind": "EXPENSE", "ytd_budget_usd": 100.0, "ytd_actual_usd": 100.00},
        ]
    }
    rep_5 = analyze_budget_variance(plan, material_threshold_pct=5.0)
    by_id_5 = {line["line_id"]: line for line in rep_5["lines"]}
    assert by_id_5["L-499"]["is_material"] is False
    assert by_id_5["L-500"]["is_material"] is True
    assert by_id_5["L-NEG500"]["is_material"] is True
    assert by_id_5["L-1000"]["is_material"] is True
    assert by_id_5["L-ZERO"]["is_material"] is False
    assert rep_5["material_driver_count"] == 3

    rep_10 = analyze_budget_variance(plan, material_threshold_pct=10.0)
    assert [d["line_id"] for d in rep_10["material_drivers"]] == ["L-1000"]

    rep_0 = analyze_budget_variance(plan, material_threshold_pct=0.0)
    assert rep_0["material_driver_count"] == 5


def test_zero_budget_unbudgeted_spend_materiality_and_zero_denominator_safety() -> None:
    plan = {
        "lines": [
            # Budget == 0, Actual > 0 -> material, variance_pct is None (never NaN/Inf)
            {"line_id": "L-UNB", "name": "Emergency Legal", "kind": "EXPENSE", "ytd_budget_usd": 0.0, "ytd_actual_usd": 2500.0},
            # Budget == 0, Actual == 0 -> NOT material, variance_pct is None
            {"line_id": "L-NIL", "name": "Unused Line", "kind": "EXPENSE", "ytd_budget_usd": 0.0, "ytd_actual_usd": 0.0},
        ]
    }
    rep = analyze_budget_variance(plan)
    by_id = {line["line_id"]: line for line in rep["lines"]}
    assert by_id["L-UNB"]["is_material"] is True
    assert by_id["L-UNB"]["variance_pct"] is None
    assert by_id["L-UNB"]["direction"] == "UNFAVORABLE"
    assert by_id["L-NIL"]["is_material"] is False
    assert by_id["L-NIL"]["variance_pct"] is None
    assert by_id["L-NIL"]["direction"] == "ON_BUDGET"
    assert rep["ytd_revenue_variance_pct"] is None
    assert rep["ytd_budget_net_margin_pct"] is None
    assert rep["ytd_actual_net_margin_pct"] is None
    assert rep["net_income_variance_pct"] is None
    assert rep["status"] == "BUDGET_OVERRUN_ALERT"
    _assert_no_nonfinite_floats(rep)


def test_material_drivers_sorting_tiebreakers_and_cfo_actions() -> None:
    plan = {
        "lines": [
            # Tied at $1,000 abs impact: FAVORABLE vs UNFAVORABLE -> UNFAVORABLE ranks first
            {"line_id": "L-FAV", "name": "Software", "kind": "EXPENSE", "category": "OPEX", "ytd_budget_usd": 5000.0, "ytd_actual_usd": 4000.0, "citation": "[bva:2]"},
            {"line_id": "L-UNF", "name": "Paid Marketing", "kind": "EXPENSE", "category": "OPEX", "ytd_budget_usd": 5000.0, "ytd_actual_usd": 6000.0, "citation": "[bva:3]"},
            # Largest absolute impact: $3,000 unfavorable COGS -> rank #1
            {"line_id": "L-BIG", "name": "COGS", "kind": "EXPENSE", "category": "COGS", "ytd_budget_usd": 10000.0, "ytd_actual_usd": 13000.0, "citation": "[bva:4]"},
            # Revenue miss: $2,000 unfavorable -> rank #2
            {"line_id": "L-REV", "name": "Net Revenue", "kind": "REVENUE", "category": "REVENUE", "ytd_budget_usd": 20000.0, "ytd_actual_usd": 18000.0, "citation": "[bva:5]"},
        ]
    }
    rep = analyze_budget_variance(plan)
    drivers = rep["material_drivers"]
    assert [d["line_id"] for d in drivers] == ["L-BIG", "L-REV", "L-UNF", "L-FAV"]
    assert [d["rank"] for d in drivers] == [1, 2, 3, 4]
    assert [d["citation"] for d in drivers] == ["[bva:4]", "[bva:5]", "[bva:3]", "[bva:2]"]
    assert "COGS" in drivers[0]["recommended_action"]
    assert "Revenue" in drivers[1]["recommended_action"]
    assert "CAC" in drivers[2]["recommended_action"] or "Marketing" in drivers[2]["recommended_action"]
    assert "Software" in drivers[3]["recommended_action"]


# ---------------------------------------------------------------------------
# 7. Overall Plan Statuses & Metadata Precedence
# ---------------------------------------------------------------------------


def test_status_no_data_empty_plan_variants() -> None:
    for payload in (
        {},
        {"lines": []},
        {"lines": None, "sku_pv": None},
        {"shop": "Empty Shop", "fiscal_year": 2026, "lines": [], "sku_pv": []},
    ):
        rep = analyze_budget_variance(payload)
        assert rep["status"] == "NO_DATA"
        assert rep["line_count"] == 0
        assert rep["material_driver_count"] == 0
        assert rep["ytd_budget_net_income_cents"] == 0
        assert rep["ytd_actual_net_income_cents"] == 0
        assert rep["net_income_variance_cents"] == 0
        assert rep["full_year_budget_net_income_cents"] == 0
        assert rep["full_year_reforecast_net_income_cents"] == 0
        assert rep["variance_conservation_verified"] is True
        assert rep["pv_conservation_verified"] is True
        assert rep["reforecast_conservation_verified"] is True
        _assert_no_nonfinite_floats(rep)


def test_status_beating_plan_on_plan_and_budget_overrun_alert() -> None:
    # 1. BEATING_PLAN: revenue +12% beats plan even as variable COGS rises +6%
    beating = analyze_budget_variance(
        {
            "lines": [
                {"name": "Net Revenue", "kind": "REVENUE", "ytd_budget_usd": 100_000.0, "ytd_actual_usd": 112_000.0},
                {"name": "COGS", "kind": "EXPENSE", "category": "COGS", "ytd_budget_usd": 40_000.0, "ytd_actual_usd": 42_400.0},
                {"name": "OpEx", "kind": "EXPENSE", "ytd_budget_usd": 40_000.0, "ytd_actual_usd": 40_000.0},
            ]
        }
    )
    assert beating["status"] == "BEATING_PLAN"
    assert beating["net_income_variance_cents"] == 960_000  # +$9,600 on $20k budget = +48%

    # 2. ON_PLAN: exact match AND small variance inside +-5% with no material unfavorable driver
    on_exact = analyze_budget_variance(
        {
            "lines": [
                {"name": "Net Revenue", "kind": "REVENUE", "ytd_budget_usd": 100_000.0, "ytd_actual_usd": 100_000.0},
                {"name": "OpEx", "kind": "EXPENSE", "ytd_budget_usd": 80_000.0, "ytd_actual_usd": 80_000.0},
            ]
        }
    )
    assert on_exact["status"] == "ON_PLAN"

    on_small_band = analyze_budget_variance(
        {
            "lines": [
                {"name": "Net Revenue", "kind": "REVENUE", "ytd_budget_usd": 100_000.0, "ytd_actual_usd": 101_000.0},
                {"name": "OpEx", "kind": "EXPENSE", "ytd_budget_usd": 80_000.0, "ytd_actual_usd": 81_500.0},
            ]
        }
    )
    # NI: $19,500 vs $20,000 (-2.5%, within 5% band, no material line drivers) -> ON_PLAN
    assert on_small_band["status"] == "ON_PLAN"

    # 3. BUDGET_OVERRUN_ALERT: loss budget widens from -$10k to -$12k (-20% using abs denominator)
    wider_loss = analyze_budget_variance(
        {
            "lines": [
                {"name": "Net Revenue", "kind": "REVENUE", "ytd_budget_usd": 50_000.0, "ytd_actual_usd": 48_000.0},
                {"name": "OpEx", "kind": "EXPENSE", "ytd_budget_usd": 60_000.0, "ytd_actual_usd": 60_000.0},
            ]
        }
    )
    assert wider_loss["ytd_budget_net_income_cents"] == -1_000_000
    assert wider_loss["ytd_actual_net_income_cents"] == -1_200_000
    assert wider_loss["net_income_variance_cents"] == -200_000
    assert wider_loss["net_income_variance_pct"] == -20.0
    assert wider_loss["status"] == "BUDGET_OVERRUN_ALERT"

    # 4. Breakeven budget (budget NI == 0) beating plan -> BEATING_PLAN
    breakeven_beat = analyze_budget_variance(
        {
            "lines": [
                {"name": "Net Revenue", "kind": "REVENUE", "ytd_budget_usd": 50_000.0, "ytd_actual_usd": 52_000.0},
                {"name": "OpEx", "kind": "EXPENSE", "ytd_budget_usd": 50_000.0, "ytd_actual_usd": 50_000.0},
            ]
        }
    )
    assert breakeven_beat["ytd_budget_net_income_cents"] == 0
    assert breakeven_beat["net_income_variance_pct"] is None
    assert breakeven_beat["status"] == "BEATING_PLAN"


def test_metadata_defaults_shop_override_and_utc_fiscal_year() -> None:
    rep_default = analyze_budget_variance({})
    assert rep_default["fiscal_year"] == datetime.now(timezone.utc).year
    assert rep_default["shop"] == "our shop"
    assert rep_default["completed_months"] is None

    demo = make_demo_budget_plan(shop="Plan Dict Brand")
    assert analyze_budget_variance(demo)["shop"] == "Plan Dict Brand"
    assert analyze_budget_variance(demo, shop="Explicit Override Brand")["shop"] == "Explicit Override Brand"


# ---------------------------------------------------------------------------
# 8. 50-Trial Randomized 3-Way Conservation Fuzz Test
# ---------------------------------------------------------------------------


def test_randomized_three_way_conservation_fuzz_50_trials() -> None:
    for trial in range(50):
        rng = random.Random(35_000 + trial)
        n_lines = rng.randint(0, 14)
        lines: list[dict[str, Any]] = []
        for i in range(n_lines):
            kind = "REVENUE" if (i == 0 and rng.random() < 0.85) or rng.random() < 0.25 else "EXPENSE"
            category = (
                "REVENUE"
                if kind == "REVENUE"
                else rng.choice(["COGS", "OPEX", "BELOW_LINE"])
            )
            ytd_b_c = 0 if rng.random() < 0.1 else rng.randint(0, 25_000_000)
            ytd_a_c = 0 if rng.random() < 0.1 else rng.randint(0, 25_000_000)
            rem_b_c = rng.randint(0, 10_000_000)
            lines.append(
                {
                    "line_id": f"L-{trial}-{i:02d}",
                    "name": f"Line {i}",
                    "kind": kind,
                    "category": category,
                    "ytd_budget_cents": ytd_b_c,
                    "ytd_actual_cents": ytd_a_c,
                    "remaining_budget_cents": rem_b_c,
                    "citation": f"[bva:{i + 2}]",
                }
            )

        n_skus = rng.randint(0, 8)
        sku_pv: list[dict[str, Any]] = []
        for j in range(n_skus):
            sku_pv.append(
                {
                    "sku": f"SKU-{trial}-{j:02d}",
                    "name": f"Product {j}",
                    "budget_units": rng.randint(0, 20_000),
                    "actual_units": rng.randint(0, 20_000),
                    "budget_price_cents": rng.randint(0, 25_000),
                    "actual_price_cents": rng.randint(0, 25_000),
                    "citation": f"[pv:{j + 2}]",
                }
            )

        threshold = rng.choice([0.0, 2.5, 5.0, 10.0, 15.0])
        rep = analyze_budget_variance(
            {
                "shop": f"Fuzz Brand {trial}",
                "fiscal_year": 2026,
                "period_label": f"2026-M{rng.randint(1, 12):02d}",
                "completed_months": rng.randint(0, 12),
                "lines": lines,
                "sku_pv": sku_pv,
            },
            material_threshold_pct=threshold,
        )

        # 3-Way exact 0c conservation
        assert rep["variance_conservation_verified"] is True
        assert rep["pv_conservation_verified"] is True
        assert rep["reforecast_conservation_verified"] is True

        assert (
            sum(line["net_income_impact_cents"] for line in rep["lines"])
            == rep["net_income_variance_cents"]
        )
        assert (
            sum(cat["net_income_impact_cents"] for cat in rep["category_summary"])
            == rep["net_income_variance_cents"]
        )
        assert (
            rep["total_volume_variance_cents"] + rep["total_price_variance_cents"]
            == rep["total_sku_pv_variance_cents"]
        )
        assert (
            rep["total_sku_actual_rev_cents"] - rep["total_sku_budget_rev_cents"]
            == rep["total_sku_pv_variance_cents"]
        )
        for s in rep["sku_pv"]:
            assert (
                s["volume_variance_cents"] + s["price_variance_cents"]
                == s["total_variance_cents"]
            )
        assert (
            rep["ytd_actual_net_income_cents"] + rep["remaining_budget_net_income_cents"]
            == rep["full_year_reforecast_net_income_cents"]
        )
        assert (
            rep["full_year_reforecast_net_income_cents"] - rep["full_year_budget_net_income_cents"]
            == rep["net_income_variance_cents"]
        )

        assert rep["status"] in BUDGET_STATUSES
        assert (
            rep["favorable_line_count"] + rep["unfavorable_line_count"] + rep["on_budget_line_count"]
            == rep["line_count"]
        )
        # Material drivers strictly sorted by descending abs(net_income_impact_cents)
        impacts = [abs(d["net_income_impact_cents"]) for d in rep["material_drivers"]]
        assert impacts == sorted(impacts, reverse=True)
        _assert_no_nonfinite_floats(rep)


# ---------------------------------------------------------------------------
# 9. Non-Mutation & Strict Validation Rejection Tests
# ---------------------------------------------------------------------------


def test_non_mutation_of_caller_plan_and_report() -> None:
    demo = make_demo_budget_plan(seed=42, shop="Immutability Co")
    demo_snapshot = copy.deepcopy(demo)

    report = analyze_budget_variance(demo)
    assert demo == demo_snapshot

    report_snapshot = copy.deepcopy(report)
    _ = render_budget_terminal(report)
    _ = render_budget_markdown(report)
    assert report == report_snapshot


def test_rejects_non_dict_and_malformed_containers() -> None:
    for bad_root in (None, [], 123, "bad", True, False):
        with pytest.raises(ValueError):
            analyze_budget_variance(bad_root)  # type: ignore[arg-type]

    with pytest.raises(ValueError):
        analyze_budget_variance({"lines": "not-a-list"})
    with pytest.raises(ValueError):
        analyze_budget_variance({"lines": ["not-a-dict"]})
    with pytest.raises(ValueError):
        analyze_budget_variance({"lines": [], "sku_pv": "not-a-list"})
    with pytest.raises(ValueError):
        analyze_budget_variance({"lines": [], "sku_pv": ["not-a-dict"]})


@pytest.mark.parametrize(
    "bad_value",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
        "NaN",
        "Infinity",
        "-Infinity",
        Decimal("NaN"),
        Decimal("Infinity"),
        True,
        False,
        -1.0,
        -0.01,
        "not-a-number",
    ],
)
def test_rejects_nan_inf_bool_and_negative_numeric_inputs_on_lines(bad_value: Any) -> None:
    for field in ("ytd_budget_usd", "ytd_actual_usd", "remaining_budget_usd"):
        line: dict[str, Any] = {
            "name": "Bad Line",
            "kind": "REVENUE",
            "ytd_budget_usd": 100.0,
            "ytd_actual_usd": 100.0,
            "remaining_budget_usd": 50.0,
        }
        line[field] = bad_value
        with pytest.raises(ValueError):
            analyze_budget_variance({"lines": [line]})


@pytest.mark.parametrize(
    "bad_value",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
        "NaN",
        True,
        False,
        -1,
        -0.01,
        "abc",
    ],
)
def test_rejects_invalid_sku_pv_units_and_prices(bad_value: Any) -> None:
    for field in ("budget_units", "actual_units", "budget_price_usd", "actual_price_usd"):
        sku: dict[str, Any] = {
            "sku": "SKU-1",
            "budget_units": 10,
            "actual_units": 12,
            "budget_price_usd": 20.0,
            "actual_price_usd": 19.0,
        }
        sku[field] = bad_value
        with pytest.raises(ValueError):
            analyze_budget_variance({"lines": [], "sku_pv": [sku]})

    # Fractional units and fractional cents are rejected
    with pytest.raises(ValueError):
        analyze_budget_variance(
            {
                "lines": [],
                "sku_pv": [{"sku": "SKU-1", "budget_units": 10.5, "actual_units": 10, "budget_price_usd": 5.0, "actual_price_usd": 5.0}],
            }
        )
    with pytest.raises(ValueError):
        analyze_budget_variance(
            {
                "lines": [{"name": "Rev", "kind": "REVENUE", "ytd_budget_cents": 100.5, "ytd_actual_cents": 100}]
            }
        )


@pytest.mark.parametrize("bad_kind", ["INVALID", "ASSET", "COGS", "", "   ", None, 123, True])
def test_rejects_invalid_line_kind(bad_kind: Any) -> None:
    with pytest.raises(ValueError):
        analyze_budget_variance(
            {"lines": [{"name": "Test", "kind": bad_kind, "ytd_budget_usd": 10.0, "ytd_actual_usd": 10.0}]}
        )


def test_rejects_invalid_threshold_category_and_metadata() -> None:
    for bad_thresh in (-0.01, -5.0, float("nan"), float("inf"), float("-inf"), True, False, "abc"):
        with pytest.raises(ValueError):
            analyze_budget_variance({"lines": []}, material_threshold_pct=bad_thresh)  # type: ignore[arg-type]

    for bad_fy in (0, -2026, 2026.5, True, False, "bad"):
        with pytest.raises(ValueError):
            analyze_budget_variance({"fiscal_year": bad_fy, "lines": []})

    for bad_mo in (-1, 13, 6.5, True, False, "bad"):
        with pytest.raises(ValueError):
            analyze_budget_variance({"completed_months": bad_mo, "lines": []})

    with pytest.raises(ValueError):
        analyze_budget_variance(
            {"lines": [{"name": "Bad Cat", "kind": "EXPENSE", "category": 123, "ytd_budget_usd": 10.0, "ytd_actual_usd": 10.0}]}
        )


# ---------------------------------------------------------------------------
# 10. Terminal & Markdown Renderers + Single-Line & Pipe Sanitization
# ---------------------------------------------------------------------------


def test_render_budget_terminal_demo_no_data_no_sku_and_minimal_dict() -> None:
    rep = analyze_budget_variance(make_demo_budget_plan(seed=42, shop="Northwind Roasters"))
    term = render_budget_terminal(rep)

    assert "OMNI-ONE FP&A BUDGET-VS-ACTUALS & PRICE/VOLUME ENGINE" in term
    assert "Northwind Roasters" in term
    assert "FY2026 2026-YTD-Q3" in term
    assert "BUDGET_OVERRUN_ALERT" in term
    assert "$1,200,000.00" in term
    assert "$1,264,850.00" in term
    assert "$116,280.00" in term
    assert "$100,859.60" in term
    assert "-$15,420.40" in term
    assert "$170,392.00" in term
    assert "$154,971.60" in term
    assert "+$123,000.00" in term
    assert "-$58,150.00" in term
    assert "VERIFIED (0c)" in term
    for sku in ("SKU-TOTE-BLK", "SKU-MUG-CER", "SKU-COFFEE-12OZ", "SKU-HOODIE-M"):
        assert sku in term
    assert "[bva:5]" in term
    assert "CFO Action:" in term

    # NO_DATA rendering
    empty_term = render_budget_terminal(analyze_budget_variance({}))
    assert "NO_DATA" in empty_term
    assert "No operating budget lines or SKU price/volume rows provided." in empty_term

    # No-SKU and no-material-drivers rendering
    on_plan_term = render_budget_terminal(
        analyze_budget_variance(
            {
                "lines": [
                    {"name": "Net Revenue", "kind": "REVENUE", "ytd_budget_usd": 1000.0, "ytd_actual_usd": 1000.0}
                ]
            }
        )
    )
    assert "No SKU price/volume lines provided." in on_plan_term
    assert "No material variance drivers at or above" in on_plan_term

    # Defensive rendering on minimal/partial dict
    minimal_term = render_budget_terminal({})
    assert "NO_DATA" in minimal_term


def test_render_budget_markdown_tables_and_pipe_newline_sanitization() -> None:
    plan = {
        "shop": "Pipe | Brand\nFP&A",
        "fiscal_year": 2026,
        "period_label": "2026 | YTD\r\nQ3",
        "lines": [
            {
                "line_id": "REV|1",
                "name": "Net | Revenue\r\nCore",
                "kind": "REVENUE",
                "category": "REVENUE",
                "ytd_budget_usd": 100_000.0,
                "ytd_actual_usd": 110_000.0,
                "remaining_budget_usd": 40_000.0,
                "citation": "[bva:2|raw]\n",
            },
            {
                "line_id": "EXP|1",
                "name": "Paid | Marketing\nAds",
                "kind": "EXPENSE",
                "category": "OPEX",
                "ytd_budget_usd": 20_000.0,
                "ytd_actual_usd": 35_000.0,
                "remaining_budget_usd": 8_000.0,
                "citation": "[bva:3|raw]",
            },
        ],
        "sku_pv": [
            {
                "sku": "SKU|1",
                "name": "Tote | Bag\nBlack",
                "budget_units": 1000,
                "actual_units": 1200,
                "budget_price_usd": 50.0,
                "actual_price_usd": 48.0,
                "citation": "[pv:2|raw]\n",
            }
        ],
    }
    rep = analyze_budget_variance(plan)

    # Single-line sanitization on report fields themselves
    assert "\n" not in rep["shop"] and "\r" not in rep["shop"]
    assert "\n" not in rep["period_label"] and "\r" not in rep["period_label"]
    assert "\n" not in rep["summary"] and "\r" not in rep["summary"]
    assert "\n" not in rep["lines"][0]["name"]
    assert "\n" not in rep["sku_pv"][0]["name"]
    assert "\n" not in rep["material_drivers"][0]["citation"]

    md = render_budget_markdown(rep)
    assert "## Omni-One FP&A Operating Budget-vs-Actuals & Price/Volume Variance: Pipe \\| Brand FP&A" in md
    assert "### 1. Operating P&L Budget-vs-Actuals & Full-Year Reforecast" in md
    assert "### 2. Full-Year Net Income Reforecast Bridge" in md
    assert "### 3. SKU Price/Volume Variance Decomposition" in md
    assert "### 4. Material Variance Drivers & CFO Actions" in md
    assert "Net \\| Revenue Core" in md
    assert "Paid \\| Marketing Ads" in md
    assert "`SKU\\|1`" in md
    assert "Tote \\| Bag Black" in md
    assert "`[bva:2\\|raw]`" in md
    assert "`[pv:2\\|raw]`" in md

    # Demo Markdown renders cleanly with all canonical figures
    demo_md = render_budget_markdown(analyze_budget_variance(make_demo_budget_plan()))
    assert "$1,200,000.00" in demo_md
    assert "$1,264,850.00" in demo_md
    assert "$100,859.60" in demo_md
    assert "$154,971.60" in demo_md
    assert "+$123,000.00" in demo_md
    assert "-$58,150.00" in demo_md
    assert "`BUDGET_OVERRUN_ALERT`" in demo_md

    # NO_DATA Markdown
    empty_md = render_budget_markdown(analyze_budget_variance({}))
    assert "_No operating budget lines or SKU price/volume rows provided._" in empty_md


# ---------------------------------------------------------------------------
# 11. Category Rollups, Margins, All CFO Action Branches & SKU-Only Edge Case
# ---------------------------------------------------------------------------


def test_category_summary_rollups_and_custom_categories() -> None:
    plan = {
        "lines": [
            {"name": "Net Revenue", "kind": "REVENUE", "category": "REVENUE", "ytd_budget_usd": 100_000.0, "ytd_actual_usd": 110_000.0},
            {"name": "COGS", "kind": "EXPENSE", "category": "COGS", "ytd_budget_usd": 35_000.0, "ytd_actual_usd": 36_000.0},
            {"name": "Ads", "kind": "EXPENSE", "category": "OPEX", "ytd_budget_usd": 20_000.0, "ytd_actual_usd": 22_000.0},
            {"name": "Payroll", "kind": "EXPENSE", "category": "OPEX", "ytd_budget_usd": 15_000.0, "ytd_actual_usd": 14_000.0},
            {"name": "Tax", "kind": "EXPENSE", "category": "BELOW_LINE", "ytd_budget_usd": 5_000.0, "ytd_actual_usd": 6_000.0},
            {"name": "Prototype Lab", "kind": "EXPENSE", "category": "R&D", "ytd_budget_usd": 4_000.0, "ytd_actual_usd": 3_500.0},
        ]
    }
    rep = analyze_budget_variance(plan)
    by_cat = {c["category"]: c for c in rep["category_summary"]}
    assert [c["category"] for c in rep["category_summary"]] == [
        "REVENUE",
        "COGS",
        "OPEX",
        "BELOW_LINE",
        "R&D",
    ]
    assert by_cat["OPEX"]["line_count"] == 2
    assert by_cat["OPEX"]["ytd_budget_cents"] == 3_500_000
    assert by_cat["OPEX"]["ytd_actual_cents"] == 3_600_000
    assert by_cat["OPEX"]["net_income_impact_cents"] == -100_000
    assert by_cat["R&D"]["net_income_impact_cents"] == 50_000
    assert (
        sum(c["net_income_impact_cents"] for c in rep["category_summary"])
        == rep["net_income_variance_cents"]
    )


def test_net_margin_pct_and_margin_variance_pp_exact() -> None:
    rep = analyze_budget_variance(make_demo_budget_plan(seed=42))
    # Budget NI $116,280 / $1,200,000 = 9.69%
    # Actual NI $100,859.60 / $1,264,850 = 7.974036...% -> 7.97%
    # Variance: 7.97 - 9.69 = -1.72 pp
    assert rep["ytd_budget_net_margin_pct"] == 9.69
    assert rep["ytd_actual_net_margin_pct"] == 7.97
    assert rep["ytd_net_margin_variance_pp"] == -1.72

    # Zero actual revenue -> actual margin and pp variance safely None
    zero_act = analyze_budget_variance(
        {"lines": [{"name": "Rev", "kind": "REVENUE", "ytd_budget_usd": 1000.0, "ytd_actual_usd": 0.0}]}
    )
    assert zero_act["ytd_budget_net_margin_pct"] == 100.0
    assert zero_act["ytd_actual_net_margin_pct"] is None
    assert zero_act["ytd_net_margin_variance_pp"] is None
    _assert_no_nonfinite_floats(zero_act)


def test_cfo_action_recommendations_all_categories_and_directions() -> None:
    plan = {
        "lines": [
            {"name": "COGS", "kind": "EXPENSE", "category": "COGS", "ytd_budget_usd": 1000.0, "ytd_actual_usd": 800.0},
            {"name": "Interest Expense", "kind": "EXPENSE", "category": "BELOW_LINE", "ytd_budget_usd": 1000.0, "ytd_actual_usd": 1200.0},
            {"name": "Fulfillment & 3PL", "kind": "EXPENSE", "category": "OPEX", "ytd_budget_usd": 1000.0, "ytd_actual_usd": 1200.0},
            {"name": "Payroll & Labor", "kind": "EXPENSE", "category": "OPEX", "ytd_budget_usd": 1000.0, "ytd_actual_usd": 1200.0},
            {"name": "Office Supplies", "kind": "EXPENSE", "category": "OPEX", "ytd_budget_usd": 1000.0, "ytd_actual_usd": 1200.0},
        ]
    }
    rep = analyze_budget_variance(plan)
    actions_by_name = {d["name"]: d["recommended_action"] for d in rep["material_drivers"]}
    assert "blanket PO" in actions_by_name["COGS"]
    assert "CPA" in actions_by_name["Interest Expense"]
    assert "3PL" in actions_by_name["Fulfillment & 3PL"]
    assert "FTE" in actions_by_name["Payroll & Labor"]
    assert "zero-based" in actions_by_name["Office Supplies"]


def test_only_sku_pv_without_pnl_lines_status_and_renderers() -> None:
    plan = {
        "shop": "SKU Only Co",
        "fiscal_year": 2026,
        "lines": [],
        "sku_pv": [
            {
                "sku": "SKU-ONLY",
                "name": "Solo Item",
                "budget_units": 100,
                "actual_units": 120,
                "budget_price_usd": 30.0,
                "actual_price_usd": 28.0,
            }
        ],
    }
    rep = analyze_budget_variance(plan)
    assert rep["status"] == "NO_DATA"
    assert rep["sku_count"] == 1
    assert rep["total_volume_variance_cents"] == 60_000
    assert rep["total_price_variance_cents"] == -24_000
    assert rep["total_sku_pv_variance_cents"] == 36_000
    assert rep["variance_conservation_verified"] is True
    assert rep["pv_conservation_verified"] is True
    assert rep["reforecast_conservation_verified"] is True

    term = render_budget_terminal(rep)
    md = render_budget_markdown(rep)
    assert "SKU-ONLY" in term and "No P&L budget lines recorded." in term
    assert "`SKU-ONLY`" in md and "_No P&L budget lines recorded._" in md

