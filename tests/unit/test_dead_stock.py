"""Comprehensive unit tests for Dead-Stock, Carrying-Cost & Markdown Liquidation Planner (`dead_stock.py`)."""
from __future__ import annotations

import ast
import copy
import math
import re
import sys
import tempfile
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

import pytest

from omni_one.packs import dead_stock
from omni_one.packs.dead_stock import (
    DEAD_STOCK_SCHEMA_VERSION,
    STOCK_CLASSIFICATIONS,
    analyze_dead_stock,
    make_demo_dead_stock_items,
    render_dead_stock_markdown,
    render_dead_stock_terminal,
)


def _golden_demo_close(seed: int = 42) -> dict[str, Any]:
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_os import ingest_seller_folder, make_seller_demo_folder

    tmp = Path(tempfile.mkdtemp())
    folder = make_seller_demo_folder(tmp / "shop_demo", seed=seed)
    events, _ = ingest_seller_folder(folder)
    return build_daily_close(events)


# ---------------------------------------------------------------------------
# 1. Public API, Constants & Stdlib-Only Contract
# ---------------------------------------------------------------------------


def test_public_api_and_stdlib_only_contract() -> None:
    assert DEAD_STOCK_SCHEMA_VERSION == "dead-stock-1.0"
    assert STOCK_CLASSIFICATIONS == (
        "FAST_MOVER",
        "HEALTHY",
        "OVERSTOCK",
        "SLOW_MOVER",
        "DEAD_STOCK",
    )
    assert set(dead_stock.__all__) == {
        "DEAD_STOCK_SCHEMA_VERSION",
        "STOCK_CLASSIFICATIONS",
        "analyze_dead_stock",
        "make_demo_dead_stock_items",
        "render_dead_stock_terminal",
        "render_dead_stock_markdown",
    }

    src_path = Path(dead_stock.__file__).resolve()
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
# 2. Demo Inventory Fixture & Full Portfolio Verification
# ---------------------------------------------------------------------------


def test_demo_inventory_spans_all_classifications_and_conserves_capital() -> None:
    items = make_demo_dead_stock_items(seed=42, shop="Cedar & Clay")
    assert len(items) == 6
    cite_re = re.compile(r"^\[inventory\.csv:\d+\]$")
    for item in items:
        assert cite_re.match(item["citation"]), f"Bad citation format: {item['citation']}"

    report = analyze_dead_stock(items)
    report_repeat = analyze_dead_stock(items)
    assert report == report_repeat

    assert report["schema_version"] == DEAD_STOCK_SCHEMA_VERSION
    assert report["shop"] == "Cedar & Clay"
    assert report["deterministic"] is True
    assert report["free"] is True
    assert report["offline"] is True
    assert report["sku_count"] == 6
    assert report["total_units_on_hand"] == sum(i["on_hand"] for i in items)
    assert report["capital_conservation_verified"] is True

    # All 5 classifications present in demo inventory
    observed_classes = {s["classification"] for s in report["skus"]}
    assert observed_classes == set(STOCK_CLASSIFICATIONS)

    by_cls = report["by_classification"]
    assert set(by_cls.keys()) == set(STOCK_CLASSIFICATIONS)
    for cls in STOCK_CLASSIFICATIONS:
        assert by_cls[cls]["sku_count"] >= 1
    assert sum(by_cls[c]["sku_count"] for c in STOCK_CLASSIFICATIONS) == report["sku_count"]
    assert (
        sum(by_cls[c]["units_on_hand"] for c in STOCK_CLASSIFICATIONS)
        == report["total_units_on_hand"]
    )
    assert (
        sum(by_cls[c]["trapped_capital_cents"] for c in STOCK_CLASSIFICATIONS)
        == report["total_trapped_capital_cents"]
    )
    assert (
        sum(s["trapped_capital_cents"] for s in report["skus"])
        == report["total_trapped_capital_cents"]
    )

    # Clear trapped capital, carrying bleed & cash liberation opportunities
    assert report["total_trapped_capital_usd"] > 0.0
    assert report["dead_and_slow_capital_usd"] > 0.0
    assert report["overstock_capital_usd"] > 0.0
    assert report["monthly_carrying_bleed_usd"] > 0.0
    assert report["annual_carrying_bleed_cents"] == report["monthly_carrying_bleed_cents"] * 12
    assert report["projected_cash_freed_usd"] > 0.0
    assert report["carrying_cost_avoided_usd"] > 0.0

    # Verbatim [inventory.csv:N] citations preserved on every SKU
    for sku_row in report["skus"]:
        assert cite_re.match(sku_row["citation"])

    # Actionable recommendations span markdowns & promos while healthy/fast hold at 0%
    by_sku = {s["sku"]: s for s in report["skus"]}
    assert by_sku["SKU-TOTE-01"]["classification"] == "FAST_MOVER"
    assert by_sku["SKU-TOTE-01"]["recommended_action"] == "REORDER_WATCH"
    assert by_sku["SKU-TOTE-01"]["recommended_markdown_pct"] == 0.0

    assert by_sku["SKU-MUG-02"]["classification"] == "HEALTHY"
    assert by_sku["SKU-MUG-02"]["recommended_action"] == "HOLD_RESTOCK_WAIT"
    assert by_sku["SKU-MUG-02"]["recommended_markdown_pct"] == 0.0

    assert by_sku["SKU-PRINT-03"]["classification"] == "OVERSTOCK"
    assert by_sku["SKU-PRINT-03"]["recommended_action"] == "BUNDLE_OR_PROMO"
    assert by_sku["SKU-PRINT-03"]["recommended_markdown_pct"] > 0.0

    assert by_sku["SKU-SCARF-04"]["classification"] == "SLOW_MOVER"
    assert by_sku["SKU-SCARF-04"]["recommended_action"] == "LIQUIDATE_MARKDOWN"
    assert by_sku["SKU-SCARF-04"]["recommended_markdown_pct"] > 0.0

    assert by_sku["SKU-CANDLE-05"]["classification"] == "DEAD_STOCK"
    assert by_sku["SKU-CANDLE-05"]["days_of_supply"] is None
    assert by_sku["SKU-CANDLE-05"]["gmroi"] == 0.0
    assert by_sku["SKU-CANDLE-05"]["recommended_action"] == "LIQUIDATE_MARKDOWN"
    assert by_sku["SKU-CANDLE-05"]["recommended_markdown_pct"] > 0.0

    assert by_sku["SKU-VASE-06"]["classification"] == "DEAD_STOCK"
    assert by_sku["SKU-VASE-06"]["days_of_supply"] is not None
    assert by_sku["SKU-VASE-06"]["days_of_supply"] > 365.0
    assert by_sku["SKU-VASE-06"]["recommended_action"] == "LIQUIDATE_MARKDOWN"


def test_demo_items_seed_determinism_preserves_all_five_classes() -> None:
    items_a = make_demo_dead_stock_items(seed=7)
    items_b = make_demo_dead_stock_items(seed=7)
    assert items_a == items_b

    report = analyze_dead_stock(items_a)
    assert {s["classification"] for s in report["skus"]} == set(STOCK_CLASSIFICATIONS)
    assert report["capital_conservation_verified"] is True


# ---------------------------------------------------------------------------
# 3. Dual-Input Close Dict Fallback (Golden Close + Nested `unit_economics`)
# ---------------------------------------------------------------------------


def test_close_dict_golden_daily_close() -> None:
    close = _golden_demo_close(seed=42)
    report = analyze_dead_stock(close)
    assert report == analyze_dead_stock(close)

    assert report["schema_version"] == DEAD_STOCK_SCHEMA_VERSION
    assert report["sku_count"] == 4
    assert report["capital_conservation_verified"] is True
    assert report["source_mode"].startswith("close:")
    assert report["total_units_on_hand"] == 65
    assert report["total_trapped_capital_usd"] > 0.0

    by_prod = {s["product"]: s for s in report["skus"]}
    assert set(by_prod.keys()) == {
        "Tote Bag Handmade",
        "Print - Botanical",
        "Knitted Scarf",
        "Ceramic Mug",
    }
    assert by_prod["Tote Bag Handmade"]["classification"] == "FAST_MOVER"
    assert by_prod["Print - Botanical"]["classification"] == "OVERSTOCK"
    assert by_prod["Knitted Scarf"]["classification"] == "HEALTHY"
    assert by_prod["Ceramic Mug"]["classification"] == "HEALTHY"


def test_close_dict_nested_unit_economics_and_reorder_sheet_merge() -> None:
    close: dict[str, Any] = {
        "shop": "Studio Loom",
        "date": "2026-10-15",
        "unit_economics": {
            "sku_pnl": [
                {
                    "sku_norm": "linen pillow",
                    "product": "Linen Pillow",
                    "on_hand": None,  # backfilled from reorder_sheet
                    "daily_velocity": 0.25,
                    "unit_cogs": 12.00,
                    "avg_price": 38.00,
                    "citation": "[orders.csv:12]",
                },
                {
                    "sku_norm": "wool throw",
                    "product": "Wool Throw",
                    "on_hand": 90,
                    "daily_velocity": 0.0,
                    "unit_cogs": 22.00,
                    "avg_price": 68.00,
                    "citation": "[inventory.csv:9]",
                },
            ]
        },
        "reorder_sheet": [
            {
                "product": "Linen Pillow",
                "on_hand": 60,
                "sold_7d": 2,
                "daily_velocity": 0.29,
                "supplier": "Loom Mill",
                "citation": "[inventory.csv:4]",
            },
            {
                "product": "Canvas Apron",
                "on_hand": 5,
                "sold_7d": 7,
                "daily_velocity": 1.0,
                "unit_cogs_usd": 8.00,
                "retail_price_usd": 29.00,
                "supplier": "Apron Co",
                "citation": "[inventory.csv:10]",
            },
        ],
    }

    report = analyze_dead_stock(close)
    assert report["shop"] == "Studio Loom"
    assert report["as_of_date"] == "2026-10-15"
    assert report["source_mode"] == "close:unit_economics.sku_pnl+reorder_sheet"
    assert report["sku_count"] == 3
    assert report["capital_conservation_verified"] is True

    by_prod = {s["product"]: s for s in report["skus"]}
    assert by_prod["Linen Pillow"]["on_hand"] == 60
    assert by_prod["Linen Pillow"]["classification"] == "SLOW_MOVER"
    assert by_prod["Linen Pillow"]["trapped_capital_usd"] == 720.0
    assert by_prod["Wool Throw"]["classification"] == "DEAD_STOCK"
    assert by_prod["Wool Throw"]["days_of_supply"] is None
    assert by_prod["Canvas Apron"]["classification"] == "FAST_MOVER"
    assert by_prod["Canvas Apron"]["citation"] == "[inventory.csv:10]"


# ---------------------------------------------------------------------------
# 4. Zero-Velocity SKU & Exact Classification Boundaries
# ---------------------------------------------------------------------------


def test_zero_velocity_sku_dead_stock_and_exact_cent_math() -> None:
    sku_input = [
        {
            "sku": "DEAD-001",
            "product": "Discontinued Brass Lantern",
            "on_hand": 100,
            "daily_velocity": 0.0,
            "unit_cogs_usd": 12.345,  # ROUND_HALF_UP -> $12.35 -> 1235 cents
            "retail_price_usd": 30.00,
            "citation": "[inventory.csv:11]",
        }
    ]
    report = analyze_dead_stock(
        sku_input,
        monthly_carrying_cost_pct=2.0,
        fee_rate_pct=8.5,
        shipping_per_unit_usd=4.50,
        holding_horizon_months=6,
    )
    assert report["sku_count"] == 1
    assert report["capital_conservation_verified"] is True

    s = report["skus"][0]
    assert s["classification"] == "DEAD_STOCK"
    assert s["days_of_supply"] is None
    assert s["gmroi"] == 0.0
    assert s["unit_cogs_cents"] == 1235
    assert s["trapped_capital_cents"] == 123500
    assert s["trapped_capital_usd"] == 1235.0
    assert s["retail_value_cents"] == 300000
    assert s["retail_value_usd"] == 3000.0
    # 123500 * 2 / 100 = 2470 cents = $24.70/mo
    assert s["monthly_carrying_cost_cents"] == 2470
    assert s["monthly_carrying_cost_usd"] == 24.70
    assert s["annual_carrying_cost_cents"] == 2470 * 12
    assert s["annual_carrying_cost_usd"] == 296.40

    # ceil_cent(4.50 / (1 - 0.085)) = ceil_cent(4.918032...) = $4.92
    expected_floor = (Decimal("4.50") / Decimal("0.915")).quantize(
        Decimal("0.01"), rounding=ROUND_CEILING
    )
    assert s["min_cash_positive_clearance_price_usd"] == float(expected_floor) == 4.92
    assert s["recommended_action"] == "LIQUIDATE_MARKDOWN"
    assert s["recommended_markdown_pct"] > 0.0


@pytest.mark.parametrize(
    ("on_hand", "velocity", "expected_class", "expected_action"),
    [
        (0, 0.0, "FAST_MOVER", "REORDER_WATCH"),
        (0, 2.0, "FAST_MOVER", "REORDER_WATCH"),
        (29, 1.0, "FAST_MOVER", "REORDER_WATCH"),
        (30, 1.0, "HEALTHY", "HOLD_RESTOCK_WAIT"),
        (90, 1.0, "HEALTHY", "HOLD_RESTOCK_WAIT"),
        (91, 1.0, "OVERSTOCK", "BUNDLE_OR_PROMO"),
        (180, 1.0, "OVERSTOCK", "BUNDLE_OR_PROMO"),
        (181, 1.0, "SLOW_MOVER", "LIQUIDATE_MARKDOWN"),
        (365, 1.0, "SLOW_MOVER", "LIQUIDATE_MARKDOWN"),
        (366, 1.0, "DEAD_STOCK", "LIQUIDATE_MARKDOWN"),
        (1, 0.0, "DEAD_STOCK", "LIQUIDATE_MARKDOWN"),
    ],
)
def test_classification_boundary_thresholds(
    on_hand: int,
    velocity: float,
    expected_class: str,
    expected_action: str,
) -> None:
    report = analyze_dead_stock(
        [
            {
                "sku": "BOUNDARY",
                "product": "Boundary Item",
                "on_hand": on_hand,
                "daily_velocity": velocity,
                "unit_cogs_usd": 10.0,
                "retail_price_usd": 30.0,
            }
        ]
    )
    s = report["skus"][0]
    assert s["classification"] == expected_class
    assert s["recommended_action"] == expected_action


def test_gmroi_exact_decimal_formula() -> None:
    # on_hand=100, cogs=$10 -> trapped=$1000
    # retail=$40, fee=8.5%, shipping=$4.50 -> unit_gp = 40*0.915 - 4.50 - 10 = $22.10
    # daily_velocity=1.0 -> annualized_gp = 365 * 22.10 = $8066.50 -> GMROI = 8.07
    report = analyze_dead_stock(
        [
            {
                "sku": "GMROI-1",
                "product": "Exact GMROI SKU",
                "on_hand": 100,
                "daily_velocity": 1.0,
                "unit_cogs_usd": 10.0,
                "retail_price_usd": 40.0,
            }
        ],
        fee_rate_pct=8.5,
        shipping_per_unit_usd=4.50,
    )
    expected = (
        Decimal("1.0") * Decimal(365) * (Decimal("40") * Decimal("0.915") - Decimal("4.50") - Decimal("10"))
        / Decimal("1000")
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    assert report["skus"][0]["gmroi"] == float(expected) == 8.07


# ---------------------------------------------------------------------------
# 5. Markdown Ladder Monotonicity & Cash-Positive Floor Guardrail
# ---------------------------------------------------------------------------


def test_markdown_ladder_monotonicity_and_cash_positive_floor() -> None:
    # Retail $10.00, shipping $4.50, fee 8.5% -> min_cash_positive_clearance_price = $4.92
    # Tiers: 0% ($10.00), 15% ($8.50), 25% ($7.50), 40% ($6.00), 55% ($4.50 < $4.92!), 70% ($3.00 < $4.92!)
    report = analyze_dead_stock(
        [
            {
                "sku": "LOW-PX-01",
                "product": "Mini Glass Jar",
                "on_hand": 200,
                "daily_velocity": 0.0,
                "unit_cogs_usd": 3.00,
                "retail_price_usd": 10.00,
                "citation": "[inventory.csv:19]",
            }
        ],
        fee_rate_pct=8.5,
        shipping_per_unit_usd=4.50,
        markdown_tiers_pct=(0.0, 15.0, 25.0, 40.0, 55.0, 70.0),
    )
    s = report["skus"][0]
    floor_price = s["min_cash_positive_clearance_price_usd"]
    assert floor_price == 4.92

    ladder = s["markdown_ladder"]
    assert len(ladder) == 6

    # Strict monotonicity: higher discount -> lower clearance price & lower net cash per unit
    for prev, curr in zip(ladder, ladder[1:], strict=False):
        assert curr["discount_pct"] > prev["discount_pct"]
        assert curr["clearance_price_usd"] < prev["clearance_price_usd"]
        assert curr["net_cash_per_unit_usd"] < prev["net_cash_per_unit_usd"]

    # Cash-positive floor guardrail & exact cent recovery identity on every tier
    below_floor_seen = False
    above_floor_seen = False
    for tier in ladder:
        assert (
            tier["net_economic_recovery_cents"]
            == tier["total_cash_recovered_cents"] + tier["carrying_cost_avoided_cents"]
        )
        if tier["clearance_price_usd"] < floor_price:
            assert tier["cash_positive"] is False
            assert tier["net_cash_per_unit_usd"] < 0.0
            below_floor_seen = True
        else:
            assert tier["cash_positive"] is True
            assert tier["net_cash_per_unit_usd"] > 0.0
            above_floor_seen = True

    assert below_floor_seen and above_floor_seen

    # Recommended markdown must be a cash-positive tier (never 55% or 70%)
    rec_tier = next(t for t in ladder if t["discount_pct"] == s["recommended_markdown_pct"])
    assert rec_tier["cash_positive"] is True
    assert rec_tier["clearance_price_usd"] >= floor_price


def test_markdown_ladder_velocity_uplift_formula() -> None:
    report = analyze_dead_stock(
        [
            {
                "sku": "SLOW-01",
                "product": "Ceramic Pitcher",
                "on_hand": 160,
                "daily_velocity": 0.5,
                "unit_cogs_usd": 12.00,
                "retail_price_usd": 40.00,
            }
        ],
        markdown_tiers_pct=(0.0, 20.0, 40.0),
    )
    ladder = report["skus"][0]["markdown_ladder"]
    # 1 + 2.5 * (d/100): 0% -> 1.0, 20% -> 1.5, 40% -> 2.0
    assert [t["velocity_uplift"] for t in ladder] == [1.0, 1.5, 2.0]
    assert [t["projected_daily_velocity"] for t in ladder] == [0.5, 0.75, 1.0]


# ---------------------------------------------------------------------------
# 6. Empty Input, Invalid Parameter Validation & Pure-Sidecar Non-Mutation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "empty_data",
    [
        [],
        {},
        {"shop": "Empty Shop", "sku_pnl": [], "reorder_sheet": []},
        {"shop": "Empty Shop", "unit_economics": {"sku_pnl": []}},
    ],
)
def test_empty_input_graceful_output(empty_data: list[dict[str, Any]] | dict[str, Any]) -> None:
    report = analyze_dead_stock(empty_data)
    assert report["schema_version"] == DEAD_STOCK_SCHEMA_VERSION
    assert report["sku_count"] == 0
    assert report["total_units_on_hand"] == 0
    assert report["total_trapped_capital_usd"] == 0.0
    assert report["dead_and_slow_capital_usd"] == 0.0
    assert report["overstock_capital_usd"] == 0.0
    assert report["monthly_carrying_bleed_usd"] == 0.0
    assert report["annual_carrying_bleed_usd"] == 0.0
    assert report["projected_cash_freed_usd"] == 0.0
    assert report["carrying_cost_avoided_usd"] == 0.0
    assert report["capital_conservation_verified"] is True
    assert report["skus"] == []
    assert set(report["by_classification"].keys()) == set(STOCK_CLASSIFICATIONS)
    assert "No inventory SKUs" in report["summary"]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"monthly_carrying_cost_pct": -0.1},
        {"monthly_carrying_cost_pct": 25.1},
        {"monthly_carrying_cost_pct": math.nan},
        {"monthly_carrying_cost_pct": math.inf},
        {"monthly_carrying_cost_pct": True},
        {"fee_rate_pct": -1.0},
        {"fee_rate_pct": 50.0},
        {"fee_rate_pct": 65.0},
        {"fee_rate_pct": math.nan},
        {"fee_rate_pct": False},
        {"shipping_per_unit_usd": -0.01},
        {"shipping_per_unit_usd": math.nan},
        {"shipping_per_unit_usd": math.inf},
        {"shipping_per_unit_usd": True},
        {"holding_horizon_months": 0},
        {"holding_horizon_months": 37},
        {"holding_horizon_months": -3},
        {"holding_horizon_months": 6.5},
        {"holding_horizon_months": True},
        {"markdown_tiers_pct": ()},
        {"markdown_tiers_pct": [-5.0, 15.0]},
        {"markdown_tiers_pct": [0.0, 105.0]},
    ],
)
def test_invalid_parameters_raise_value_error(kwargs: dict[str, Any]) -> None:
    items = make_demo_dead_stock_items()
    with pytest.raises(ValueError):
        analyze_dead_stock(items, **kwargs)


def test_invalid_data_type_raises_value_error() -> None:
    with pytest.raises(ValueError):
        analyze_dead_stock(None)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        analyze_dead_stock("not-a-list")  # type: ignore[arg-type]


def test_pure_sidecar_never_mutates_inputs() -> None:
    items = make_demo_dead_stock_items()
    items_snapshot = copy.deepcopy(items)
    tiers = [40.0, 0.0, 25.0, 15.0, 60.0]
    tiers_snapshot = copy.deepcopy(tiers)

    _ = analyze_dead_stock(items, markdown_tiers_pct=tiers)
    assert items == items_snapshot
    assert tiers == tiers_snapshot

    close = _golden_demo_close(seed=42)
    close_snapshot = copy.deepcopy(close)
    _ = analyze_dead_stock(close)
    assert close == close_snapshot


# ---------------------------------------------------------------------------
# 7. Terminal & Markdown Renderers
# ---------------------------------------------------------------------------


def test_render_terminal_and_markdown_reports() -> None:
    items = make_demo_dead_stock_items(shop="Cedar | Clay")
    report = analyze_dead_stock(items)

    term = render_dead_stock_terminal(report)
    assert "OMNI-ONE DEAD-STOCK, CARRYING-COST & LIQUIDATION PLANNER" in term
    assert DEAD_STOCK_SCHEMA_VERSION in term
    assert "Cedar | Clay" in term
    assert "VERIFIED" in term
    assert "DEAD_STOCK" in term
    assert "SLOW_MOVER" in term
    assert "OVERSTOCK" in term
    assert "LIQUIDATION MARKDOWN LADDERS" in term
    assert "[inventory.csv:6]" in term
    assert term.endswith("\n")

    md = render_dead_stock_markdown(report)
    assert "## Omni-One Dead-Stock, Carrying-Cost & Liquidation Planner: Cedar \\| Clay" in md
    assert f"`{DEAD_STOCK_SCHEMA_VERSION}`" in md
    assert "### Inventory Classification Breakdown" in md
    assert "### SKU Aging & Liquidation Actions" in md
    assert "### Liquidation Markdown Ladders" in md
    assert "`[inventory.csv:6]`" in md
    assert md.endswith("\n")

    # Empty report rendering stays clean and graceful
    empty_report = analyze_dead_stock([])
    empty_term = render_dead_stock_terminal(empty_report)
    empty_md = render_dead_stock_markdown(empty_report)
    assert "No inventory SKUs to analyze." in empty_term
    assert "_No inventory SKUs to analyze._" in empty_md
