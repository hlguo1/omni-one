"""Comprehensive unit tests for Unit-Economics Pricing & Bundle Optimizer (`pricing_optimizer.py`)."""
from __future__ import annotations

import ast
import copy
import sys
import tempfile
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

import pytest

from omni_one.packs import pricing_optimizer
from omni_one.packs.pricing_optimizer import (
    PRICING_SCHEMA_VERSION,
    optimize_sku_pricing,
    render_pricing_markdown,
    render_pricing_terminal,
)


def _golden_demo_close(seed: int = 42) -> dict[str, Any]:
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_os import ingest_seller_folder, make_seller_demo_folder

    tmp = Path(tempfile.mkdtemp())
    folder = make_seller_demo_folder(tmp / "shop_demo", seed=seed)
    events, _ = ingest_seller_folder(folder)
    return build_daily_close(events)


def _make_close_with_skus(
    skus: list[dict[str, Any]],
    *,
    nested: bool = False,
    shop: str = "Studio Ceramic",
    date_str: str = "2026-10-15",
) -> dict[str, Any]:
    if nested:
        return {
            "shop": shop,
            "date": date_str,
            "unit_economics": {"sku_pnl": skus},
        }
    return {
        "shop": shop,
        "date": date_str,
        "sku_pnl": skus,
    }


def _usd_to_cents(val: float) -> int:
    return int(Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) * 100)


# ---------------------------------------------------------------------------
# 1. Public API, Schema Version, Determinism & Stdlib-Only Contract
# ---------------------------------------------------------------------------


def test_public_api_and_stdlib_only_contract() -> None:
    assert PRICING_SCHEMA_VERSION == "pricing-1.0"
    assert set(pricing_optimizer.__all__) == {
        "PRICING_SCHEMA_VERSION",
        "optimize_sku_pricing",
        "render_pricing_terminal",
        "render_pricing_markdown",
    }

    # Verify pricing_optimizer.py uses Python stdlib imports only (zero third-party deps)
    src_path = Path(pricing_optimizer.__file__).resolve()
    tree = ast.parse(src_path.read_text(encoding="utf-8"))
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
# 2. Golden Demo Close Verification
# ---------------------------------------------------------------------------


def test_golden_demo_close_pricing_and_bundles() -> None:
    close = _golden_demo_close(seed=42)
    report = optimize_sku_pricing(close)
    report_repeat = optimize_sku_pricing(close)

    # 100% deterministic across runs
    assert report == report_repeat

    assert report["schema_version"] == PRICING_SCHEMA_VERSION
    assert report["deterministic"] is True
    assert report["free"] is True
    assert report["offline"] is True
    assert report["sku_count"] == 4
    assert len(report["skus"]) == 4
    assert report["underwater_count"] == 0
    assert (
        report["underwater_count"]
        + report["raise_candidates"]
        + report["trim_candidates"]
        + report["hold_optimal_count"]
        == report["sku_count"]
    )

    products = {s["product"] for s in report["skus"]}
    assert products == {
        "Tote Bag Handmade",
        "Print - Botanical",
        "Knitted Scarf",
        "Ceramic Mug",
    }

    sum_cur_cents = 0
    sum_proj_cents = 0
    sum_lift_cents = 0

    for sku in report["skus"]:
        # All demo SKUs are profitable: break-even strictly below current price
        assert sku["break_even_price_usd"] < sku["current_price_usd"]
        # Non-regression guarantee on every SKU
        assert sku["projected_daily_profit_usd"] >= sku["current_daily_profit_usd"]
        assert sku["daily_profit_lift_usd"] >= 0.0
        # Variable fee rate safely bounded < 0.5
        assert 0.0 <= sku["variable_fee_rate"] < 0.5
        # Verbatim [file:line] citations preserved from demo events
        assert "[" in sku["citation"] and ":" in sku["citation"]
        assert ".csv:" in sku["citation"]

        # Exact shipping-amortized 2-pack & 3-pack bundle savings
        b2 = sku["bundle_2pack"]
        b3 = sku["bundle_3pack"]
        expected_2_saved = round(sku["unit_shipping_usd"] + sku["fixed_tx_fee_usd"], 2)
        expected_3_saved = round(2 * (sku["unit_shipping_usd"] + sku["fixed_tx_fee_usd"]), 2)
        assert b2["shipping_and_fee_saved_usd"] == expected_2_saved
        assert b3["shipping_and_fee_saved_usd"] == expected_3_saved
        assert b2["shipping_and_fee_saved_usd"] > 0.0
        assert b3["shipping_and_fee_saved_usd"] > b2["shipping_and_fee_saved_usd"]
        assert b2["discount_pct"] == 8.0
        assert b3["discount_pct"] == 12.0
        assert b2["bundle_profit_usd"] > 0.0
        assert b3["bundle_profit_usd"] > b2["bundle_profit_usd"]
        assert b2["profit_lift_vs_single_order_usd"] > 0.0
        assert b3["profit_lift_vs_single_order_usd"] > b2["profit_lift_vs_single_order_usd"]

        sum_cur_cents += _usd_to_cents(sku["current_daily_profit_usd"])
        sum_proj_cents += _usd_to_cents(sku["projected_daily_profit_usd"])
        sum_lift_cents += _usd_to_cents(sku["daily_profit_lift_usd"])

    # Exact cent conservation across portfolio totals
    assert _usd_to_cents(report["current_daily_profit_usd"]) == sum_cur_cents
    assert _usd_to_cents(report["projected_daily_profit_usd"]) == sum_proj_cents
    assert _usd_to_cents(report["daily_profit_lift_usd"]) == sum_lift_cents
    assert sum_proj_cents - sum_cur_cents == sum_lift_cents
    assert _usd_to_cents(report["projected_30d_profit_lift_usd"]) == sum_lift_cents * 30
    assert _usd_to_cents(report["projected_annual_profit_lift_usd"]) == sum_lift_cents * 365

    # Positive 30-day & annual profit lift on golden demo
    assert report["projected_30d_profit_lift_usd"] > 0.0
    assert report["projected_annual_profit_lift_usd"] > report["projected_30d_profit_lift_usd"]
    assert len(report["top_bundle_opportunities"]) == 4
    assert report["summary"]


# ---------------------------------------------------------------------------
# 3. Exact Decimal Formula Verification & High-Fee Edge Cases
# ---------------------------------------------------------------------------


def test_exact_decimal_break_even_floor_target_and_bundle_math() -> None:
    # Crafted so exact Decimal ROUND_HALF_UP differs from banker's rounding if mishandled:
    # unit_cogs=4.00, unit_shipping=1.70, fixed_tx_fee=0.30 => numerator = 6.00
    # gmv=200, units=10 => current_price=20.00; fees=20 => variable_fee_rate=0.10
    # break_even = 6.00 / (1 - 0.10) = 6.6666... => $6.67
    # min_floor (25%) = 6.00 / (1 - 0.10 - 0.25) = 6.00 / 0.65 = 9.2307... => $9.23
    # target (55%) = 6.00 / (1 - 0.10 - 0.55) = 6.00 / 0.35 = 17.1428... => $17.14
    close = _make_close_with_skus(
        [
            {
                "sku_norm": "linen_apron",
                "product": "Linen Apron",
                "units_sold": 10,
                "daily_velocity": 2.0,
                "gmv": 200.0,
                "fees": 20.0,
                "shipping": 17.0,
                "unit_cogs": 4.0,
                "citation": "[orders.csv:12]",
            }
        ],
        nested=True,
    )
    report = optimize_sku_pricing(
        close,
        target_margin_pct=55.0,
        min_margin_floor_pct=25.0,
        fixed_tx_fee_usd=0.30,
        bundle_2pack_discount_pct=10.0,
        bundle_3pack_discount_pct=15.0,
    )
    assert report["source_mode"] == "unit_economics.sku_pnl"
    assert report["sku_count"] == 1
    sku = report["skus"][0]
    assert sku["current_price_usd"] == 20.0
    assert sku["unit_cogs_usd"] == 4.0
    assert sku["unit_shipping_usd"] == 1.7
    assert sku["variable_fee_rate"] == 0.1
    assert sku["break_even_price_usd"] == 6.67
    assert sku["min_floor_price_usd"] == 9.23
    assert sku["target_margin_price_usd"] == 17.14
    assert sku["citation"] == "[orders.csv:12]"

    # Verify bundle savings exactness: unit_shipping ($1.70) + fixed_tx_fee ($0.30) = $2.00
    assert sku["bundle_2pack"]["shipping_and_fee_saved_usd"] == 2.0
    assert sku["bundle_3pack"]["shipping_and_fee_saved_usd"] == 4.0
    assert sku["bundle_2pack"]["bundle_price_usd"] == round(sku["optimal_price_usd"] * 2 * 0.90, 2)
    assert sku["bundle_3pack"]["bundle_price_usd"] == round(sku["optimal_price_usd"] * 3 * 0.85, 2)


def test_high_variable_fee_rate_is_bounded_and_unachievable_target_is_none() -> None:
    # Raw fees/gmv = 0.70 must be bounded safely < 0.5 (0.4999).
    # With r=0.4999 and target_margin_pct=55.0, denom = 1 - 0.4999 - 0.55 = -0.0499 <= 0.05 -> None.
    close = _make_close_with_skus(
        [
            {
                "product": "High Fee Widget",
                "units_sold": 2,
                "gmv": 100.0,
                "fees": 70.0,
                "shipping": 6.0,
                "unit_cogs": 10.0,
            }
        ]
    )
    report = optimize_sku_pricing(close, target_margin_pct=55.0, min_margin_floor_pct=20.0)
    sku = report["skus"][0]
    assert sku["variable_fee_rate"] < 0.5
    assert sku["variable_fee_rate"] == 0.4999
    assert sku["target_margin_price_usd"] is None
    assert sku["min_floor_price_usd"] is not None
    # Missing citation falls back cleanly to [pricing:<sku>]
    assert sku["citation"] == "[pricing:high_fee_widget]"


# ---------------------------------------------------------------------------
# 4. Underwater SKU Handling & All Recommended Actions
# ---------------------------------------------------------------------------


def test_underwater_sku_flagged_and_raised_strictly_above_break_even() -> None:
    # Current price = $10.00, COGS = $8.00, shipping = $3.00, tx fee = $0.30, fee rate = 10%
    # break_even = 11.30 / 0.90 = $12.56 > $10.00 (and even +20% guardrail $12.00 < $12.56!)
    close = _make_close_with_skus(
        [
            {
                "product": "Profitable Bowl",
                "units_sold": 5,
                "daily_velocity": 1.0,
                "gmv": 150.0,
                "fees": 9.0,
                "shipping": 10.0,
                "unit_cogs": 6.0,
                "citation": "[orders.csv:5]",
            },
            {
                "product": "Underwater Vase",
                "units_sold": 4,
                "daily_velocity": 1.0,
                "gmv": 40.0,
                "fees": 4.0,
                "shipping": 12.0,
                "unit_cogs": 8.0,
                "citation": "[orders.csv:9]",
            },
        ]
    )
    report = optimize_sku_pricing(close, max_price_increase_pct=20.0, min_margin_floor_pct=25.0)
    assert report["underwater_count"] == 1
    # Underwater SKU is prioritized first
    uw = report["skus"][0]
    assert uw["product"] == "Underwater Vase"
    assert uw["recommended_action"] == "FIX_UNDERWATER"
    assert uw["current_price_usd"] == 10.0
    assert uw["break_even_price_usd"] == 12.56
    assert uw["current_unit_profit_usd"] < 0.0
    assert uw["current_daily_profit_usd"] < 0.0
    # Must raise strictly above break-even and become profitable
    assert uw["optimal_price_usd"] > uw["break_even_price_usd"]
    assert uw["optimal_unit_profit_usd"] > 0.0
    assert uw["projected_daily_profit_usd"] > 0.0
    assert uw["projected_daily_profit_usd"] > uw["current_daily_profit_usd"]

    # Also verify with min_margin_floor_pct=0.0: still strictly > break_even_price_usd
    report_zero_floor = optimize_sku_pricing(close, min_margin_floor_pct=0.0)
    uw_zero = report_zero_floor["skus"][0]
    assert uw_zero["recommended_action"] == "FIX_UNDERWATER"
    assert uw_zero["optimal_price_usd"] > uw_zero["break_even_price_usd"]
    assert uw_zero["optimal_unit_profit_usd"] > 0.0


def test_all_four_recommended_actions_raise_trim_hold_underwater() -> None:
    close = _make_close_with_skus(
        [
            # 1. Underwater: price $9 < break-even ~$11.44
            {
                "product": "SKU Underwater",
                "units_sold": 2,
                "daily_velocity": 1.0,
                "gmv": 18.0,
                "fees": 1.8,
                "shipping": 6.0,
                "unit_cogs": 7.0,
            },
            # 2. Underpriced -> RAISE_PRICE (e=-1.35 wants ~$38+, current $20)
            {
                "product": "SKU Raise",
                "units_sold": 2,
                "daily_velocity": 1.0,
                "gmv": 40.0,
                "fees": 2.0,
                "shipping": 4.0,
                "unit_cogs": 8.0,
            },
            # 3. Overpriced + elastic -> TRIM_FOR_VOLUME (e=-3.50 wants ~$15.18, current $40 -> trims -15% to $34)
            {
                "product": "SKU Trim",
                "units_sold": 2,
                "daily_velocity": 1.0,
                "gmv": 80.0,
                "fees": 4.0,
                "shipping": 4.0,
                "unit_cogs": 8.0,
            },
            # 4. Near Lerner optimum -> HOLD_OPTIMAL (e=-2.00 => Lerner = 2 * 10.30 / 0.95 = $21.68, current $21.70)
            {
                "product": "SKU Hold",
                "units_sold": 2,
                "daily_velocity": 1.0,
                "gmv": 43.4,
                "fees": 2.17,
                "shipping": 4.0,
                "unit_cogs": 8.0,
            },
        ]
    )
    elasticities = {
        "SKU Trim": -3.50,
        "sku hold": -2.00,  # case-insensitive lookup test
    }
    report = optimize_sku_pricing(close, default_elasticity=-1.35, elasticity_by_sku=elasticities)
    by_name = {s["product"]: s for s in report["skus"]}

    assert by_name["SKU Underwater"]["recommended_action"] == "FIX_UNDERWATER"
    assert by_name["SKU Raise"]["recommended_action"] == "RAISE_PRICE"
    assert by_name["SKU Trim"]["recommended_action"] == "TRIM_FOR_VOLUME"
    assert by_name["SKU Hold"]["recommended_action"] == "HOLD_OPTIMAL"

    assert report["underwater_count"] == 1
    assert report["raise_candidates"] == 1
    assert report["trim_candidates"] == 1
    assert report["hold_optimal_count"] == 1

    # Trimming an overpriced elastic SKU must genuinely increase daily profit!
    assert by_name["SKU Trim"]["optimal_price_usd"] < by_name["SKU Trim"]["current_price_usd"]
    assert (
        by_name["SKU Trim"]["projected_daily_profit_usd"]
        > by_name["SKU Trim"]["current_daily_profit_usd"]
    )
    for sku in report["skus"]:
        assert sku["projected_daily_profit_usd"] >= sku["current_daily_profit_usd"]


# ---------------------------------------------------------------------------
# 5. Elasticity Sensitivity (Inelastic >= Elastic Optimal Price)
# ---------------------------------------------------------------------------


def test_elasticity_sensitivity_inelastic_vs_elastic() -> None:
    close = _golden_demo_close(seed=42)
    inelastic = optimize_sku_pricing(
        close,
        default_elasticity=-1.15,
        max_price_increase_pct=50.0,
        max_price_cut_pct=40.0,
    )
    moderate = optimize_sku_pricing(
        close,
        default_elasticity=-1.80,
        max_price_increase_pct=50.0,
        max_price_cut_pct=40.0,
    )
    elastic = optimize_sku_pricing(
        close,
        default_elasticity=-3.50,
        max_price_increase_pct=50.0,
        max_price_cut_pct=40.0,
    )

    in_by_sku = {s["product"]: s["optimal_price_usd"] for s in inelastic["skus"]}
    mod_by_sku = {s["product"]: s["optimal_price_usd"] for s in moderate["skus"]}
    el_by_sku = {s["product"]: s["optimal_price_usd"] for s in elastic["skus"]}

    strict_gap_count = 0
    for prod in in_by_sku:
        assert in_by_sku[prod] >= mod_by_sku[prod] >= el_by_sku[prod], (
            f"Monotonicity violated for {prod}: "
            f"{in_by_sku[prod]} vs {mod_by_sku[prod]} vs {el_by_sku[prod]}"
        )
        if in_by_sku[prod] > el_by_sku[prod]:
            strict_gap_count += 1
    assert strict_gap_count == len(in_by_sku)


# ---------------------------------------------------------------------------
# 6. Validation & ValueError Guardrails
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "kwargs",
    [
        {"default_elasticity": -1.0},
        {"default_elasticity": -0.5},
        {"default_elasticity": 0.0},
        {"default_elasticity": 1.2},
        {"default_elasticity": float("nan")},
        {"default_elasticity": float("-inf")},
        {"default_elasticity": True},
        {"elasticity_by_sku": {"Mug": -1.0}},
        {"elasticity_by_sku": {"Mug": -0.2}},
        {"elasticity_by_sku": {"Mug": float("nan")}},
        {"min_margin_floor_pct": -0.1},
        {"min_margin_floor_pct": 95.0},
        {"min_margin_floor_pct": 120.0},
        {"min_margin_floor_pct": float("nan")},
        {"min_margin_floor_pct": False},
        {"target_margin_pct": 0.0},
        {"target_margin_pct": -10.0},
        {"target_margin_pct": 95.0},
        {"target_margin_pct": 99.9},
        {"target_margin_pct": float("inf")},
        {"max_price_increase_pct": -1.0},
        {"max_price_increase_pct": float("nan")},
        {"max_price_cut_pct": -1.0},
        {"max_price_cut_pct": 90.0},
        {"max_price_cut_pct": 95.0},
        {"fixed_tx_fee_usd": -0.05},
        {"bundle_2pack_discount_pct": -2.0},
        {"bundle_2pack_discount_pct": 90.0},
        {"bundle_3pack_discount_pct": -1.0},
        {"bundle_3pack_discount_pct": 95.0},
    ],
)
def test_invalid_parameters_raise_value_error(kwargs: dict[str, Any]) -> None:
    close = _make_close_with_skus([])
    with pytest.raises(ValueError):
        optimize_sku_pricing(close, **kwargs)


# ---------------------------------------------------------------------------
# 7. Source Fallbacks, Empty SKU Handling & Pure-Sidecar Non-Mutation
# ---------------------------------------------------------------------------


def test_kpis_synthesis_fallback_when_sku_pnl_absent() -> None:
    close = {
        "shop": "KPI Only Shop",
        "date": "2026-10-20",
        "kpis": {
            "gmv": 300.0,
            "fees": 21.0,
            "shipping": 25.0,
            "cogs": 90.0,
            "orders": 10,
        },
    }
    report = optimize_sku_pricing(close)
    assert report["source_mode"] == "kpis_synthesized"
    assert report["sku_count"] == 1
    assert report["shop"] == "KPI Only Shop"
    sku = report["skus"][0]
    assert sku["current_price_usd"] == 30.0
    assert sku["unit_cogs_usd"] == 9.0
    assert sku["unit_shipping_usd"] == 2.5
    assert sku["variable_fee_rate"] == 0.07
    assert sku["citation"] == "[close:kpis]"
    assert sku["projected_daily_profit_usd"] >= sku["current_daily_profit_usd"]


@pytest.mark.parametrize(
    "empty_close",
    [
        {},
        {"shop": "Empty Shop", "sku_pnl": []},
        {"shop": "Empty Nested", "unit_economics": {"sku_pnl": []}, "kpis": {"gmv": 500.0, "orders": 5}},
        {"shop": "Dead Stock Only", "sku_pnl": [{"product": "Dusty Candle", "units_sold": 0, "gmv": 0.0}]},
    ],
)
def test_empty_sku_list_graceful_handling(empty_close: dict[str, Any]) -> None:
    report = optimize_sku_pricing(empty_close)
    assert report["schema_version"] == PRICING_SCHEMA_VERSION
    assert report["sku_count"] == 0
    assert report["underwater_count"] == 0
    assert report["raise_candidates"] == 0
    assert report["trim_candidates"] == 0
    assert report["hold_optimal_count"] == 0
    assert report["current_daily_profit_usd"] == 0.0
    assert report["projected_daily_profit_usd"] == 0.0
    assert report["projected_30d_profit_lift_usd"] == 0.0
    assert report["projected_annual_profit_lift_usd"] == 0.0
    assert report["skus"] == []
    assert report["top_bundle_opportunities"] == []
    assert "No active SKUs" in report["summary"]

    term = render_pricing_terminal(report)
    md = render_pricing_markdown(report)
    assert "No active SKUs" in term
    assert "No active SKUs" in md


def test_pure_sidecar_never_mutates_close_or_elasticity_map() -> None:
    close = _golden_demo_close(seed=42)
    elasticities = {
        "Tote Bag Handmade": -1.45,
        "Ceramic Mug": -2.10,
    }
    close_snapshot = copy.deepcopy(close)
    elast_snapshot = copy.deepcopy(elasticities)

    report = optimize_sku_pricing(close, elasticity_by_sku=elasticities, shop="Override Shop")
    _ = render_pricing_terminal(report)
    _ = render_pricing_markdown(report)

    assert close == close_snapshot
    assert elasticities == elast_snapshot
    assert report["shop"] == "Override Shop"


# ---------------------------------------------------------------------------
# 8. Terminal & Markdown Renderers
# ---------------------------------------------------------------------------


def test_renderers_golden_and_markdown_escaping() -> None:
    close = _golden_demo_close(seed=42)
    report = optimize_sku_pricing(close, shop="Acme Craft Studio")

    term = render_pricing_terminal(report)
    md = render_pricing_markdown(report)

    assert "OMNI-ONE UNIT-ECONOMICS PRICING & BUNDLE OPTIMIZER" in term
    assert "Acme Craft Studio" in term
    assert "SHIPPING-AMORTIZED BUNDLE ECONOMICS" in term
    assert "TOP BUNDLE OPPORTUNITIES" in term
    for prod in ("Tote Bag Handmade", "Print - Botanical", "Knitted Scarf", "Ceramic Mug"):
        assert prod in term
        assert prod in md
    assert term.endswith("\n")

    assert "## Omni-One Unit-Economics Pricing & Bundle Optimizer: Acme Craft Studio" in md
    assert "### SKU Pricing Recommendations" in md
    assert "### Shipping-Amortized Bundle Economics" in md
    assert "### Top Bundle Opportunities" in md
    assert md.endswith("\n")

    # Pipe characters and newlines in SKU names/citations must be escaped cleanly in Markdown
    tricky_close = _make_close_with_skus(
        [
            {
                "product": "Mug | Blue\nEdition",
                "units_sold": 3,
                "daily_velocity": 1.0,
                "gmv": 60.0,
                "fees": 3.0,
                "shipping": 6.0,
                "unit_cogs": 5.0,
                "citation": "[orders.csv:7] pipe|note",
            }
        ],
        shop="Pipe | Shop",
    )
    tricky_report = optimize_sku_pricing(tricky_close)
    tricky_md = render_pricing_markdown(tricky_report)
    assert "Mug \\| Blue Edition" in tricky_md
    assert "pipe\\|note" in tricky_md

    # Defensive rendering on empty dict
    assert "PRICING" in render_pricing_terminal({})
    assert "## Omni-One" in render_pricing_markdown({})
