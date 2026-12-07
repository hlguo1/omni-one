"""Comprehensive unit tests for Multi-Warehouse Inventory Rebalancer (`warehouse_rebalancer.py`)."""
from __future__ import annotations

import ast
import copy
import math
import random
import re
import sys
from decimal import ROUND_CEILING, Decimal
from pathlib import Path
from typing import Any

import pytest

from omni_one.packs import warehouse_rebalancer
from omni_one.packs.warehouse_rebalancer import (
    CELL_STATUSES,
    PLAN_STATUSES,
    REBALANCE_SCHEMA_VERSION,
    SERVICE_LEVEL_Z,
    make_demo_warehouse_network,
    plan_warehouse_rebalance,
    render_rebalance_markdown,
    render_rebalance_terminal,
)


def _cell(
    *,
    node_id: str,
    sku: str = "SKU-1",
    on_hand: int = 100,
    daily_demand: float = 5.0,
    daily_std_dev: float = 1.0,
    lead_time_days: int = 7,
    unit_price_usd: float = 30.0,
    unit_cost_usd: float = 10.0,
    region: str = "US",
    sku_name: str = "Widget",
    citation: str = "[inv:1]",
) -> dict[str, Any]:
    return {
        "node_id": node_id,
        "region": region,
        "sku": sku,
        "sku_name": sku_name,
        "on_hand": on_hand,
        "daily_demand": daily_demand,
        "daily_std_dev": daily_std_dev,
        "lead_time_days": lead_time_days,
        "unit_price_usd": unit_price_usd,
        "unit_cost_usd": unit_cost_usd,
        "citation": citation,
    }


# ---------------------------------------------------------------------------
# 1. Public API, Constants & Stdlib-Only Contract
# ---------------------------------------------------------------------------


def test_public_api_constants_and_stdlib_only_contract() -> None:
    assert REBALANCE_SCHEMA_VERSION == "rebalance-1.0"
    expected_z_map = {
        0.90: Decimal("1.28"),
        0.95: Decimal("1.65"),
        0.98: Decimal("2.05"),
        0.99: Decimal("2.33"),
    }
    assert expected_z_map == SERVICE_LEVEL_Z
    for z in SERVICE_LEVEL_Z.values():
        assert isinstance(z, Decimal)

    assert CELL_STATUSES == ("CRITICAL_STOCKOUT", "REORDER_NEEDED", "HEALTHY", "EXCESS_DONOR")
    assert PLAN_STATUSES == ("NO_DATA", "REBALANCE_RECOMMENDED", "BALANCED", "STOCKOUT_UNCOVERED")
    assert set(warehouse_rebalancer.__all__) == {
        "REBALANCE_SCHEMA_VERSION",
        "SERVICE_LEVEL_Z",
        "CELL_STATUSES",
        "PLAN_STATUSES",
        "make_demo_warehouse_network",
        "plan_warehouse_rebalance",
        "render_rebalance_terminal",
        "render_rebalance_markdown",
    }

    src_path = Path(warehouse_rebalancer.__file__).resolve()
    source_text = src_path.read_text(encoding="utf-8")
    assert "type: ignore" not in source_text

    tree = ast.parse(source_text)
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
# 2. Demo Network Determinism, Exact Metrics & Multi-Seed Invariants
# ---------------------------------------------------------------------------


def test_demo_network_structure_and_determinism() -> None:
    net_a = make_demo_warehouse_network(seed=42, shop="Cedar Logistics")
    net_b = make_demo_warehouse_network(seed=42, shop="Cedar Logistics")
    assert net_a == net_b
    assert net_a["shop"] == "Cedar Logistics"

    nodes = net_a["nodes"]
    lanes = net_a["lanes"]
    assert len(nodes) == 16
    assert len(lanes) == 12

    node_ids = {n["node_id"] for n in nodes}
    skus = {n["sku"] for n in nodes}
    assert node_ids == {"US-WEST-LA", "US-EAST-NJ", "US-CENTRAL-TX", "FBA-ONT8"}
    assert skus == {"SKU-TOTE-BLK", "SKU-MUG-CER", "SKU-COFFEE-12OZ", "SKU-HOODIE-M"}

    cite_re = re.compile(r"^\[inv:\d+\]$")
    for row in nodes:
        assert cite_re.match(row["citation"]), f"Unexpected citation: {row['citation']}"

    # Different seeds are deterministic yet distinct
    net_alt_a = make_demo_warehouse_network(seed=99)
    net_alt_b = make_demo_warehouse_network(seed=99)
    assert net_alt_a == net_alt_b
    assert [n["on_hand"] for n in net_alt_a["nodes"]] != [n["on_hand"] for n in nodes]


def test_demo_rebalance_plan_metrics_and_conservation() -> None:
    net = make_demo_warehouse_network(seed=42, shop="Northstar Supply")
    rep = plan_warehouse_rebalance(net)
    rep_repeat = plan_warehouse_rebalance(net)
    assert rep == rep_repeat

    assert rep["schema_version"] == REBALANCE_SCHEMA_VERSION
    assert rep["shop"] == "Northstar Supply"
    assert rep["service_level"] == 0.95
    assert rep["z_score"] == 1.65
    assert rep["target_cover_days"] == 30
    assert rep["min_donor_cover_days"] == 35
    assert rep["deterministic"] is True
    assert rep["offline"] is True
    assert rep["free"] is True

    assert rep["node_count"] == 4
    assert rep["sku_count"] == 4
    assert rep["cell_count"] == 16
    assert rep["critical_stockout_count"] == 4
    assert rep["after_critical_stockout_count"] == 0
    assert rep["excess_donor_count"] == 5
    assert 3 <= rep["transfer_count"] <= 5
    assert rep["transfer_count"] == 5
    assert rep["total_units_transferred"] == 1350
    assert rep["total_transfer_cost_cents"] == 169800
    assert rep["total_transfer_cost_usd"] == 1698.0
    assert rep["total_avoided_profit_cents"] == 3430000
    assert rep["total_avoided_profit_usd"] == 34300.0
    assert rep["total_net_roi_cents"] == 3260200
    assert rep["total_net_roi_usd"] == 32602.0
    assert rep["blended_roi_multiple"] == 20.2
    assert rep["uncovered_deficit_units"] == 0
    assert rep["status"] == "REBALANCE_RECOMMENDED"
    assert rep["unit_conservation_verified"] is True
    assert rep["financial_conservation_verified"] is True

    # Critical stockouts at US-EAST-NJ and FBA-ONT8 all have DOC < 5d
    crit_cells = [c for c in rep["cells"] if c["status"] == "CRITICAL_STOCKOUT"]
    assert {c["node_id"] for c in crit_cells} == {"US-EAST-NJ", "FBA-ONT8"}
    for c in crit_cells:
        assert c["days_of_cover"] is not None and c["days_of_cover"] < 5.0
        assert c["after_status"] == "HEALTHY"

    # Donors at US-WEST-LA and US-CENTRAL-TX all start at 60-110d DOC
    donor_cells = [c for c in rep["cells"] if c["status"] == "EXCESS_DONOR"]
    assert {c["node_id"] for c in donor_cells} == {"US-WEST-LA", "US-CENTRAL-TX"}
    for c in donor_cells:
        assert c["days_of_cover"] is not None and 60.0 <= c["days_of_cover"] <= 110.0

    # Every transfer order is strictly profitable
    for t in rep["transfer_orders"]:
        assert t["qty"] > 0
        assert t["avoided_stockout_profit_cents"] > t["transfer_cost_cents"]
        assert t["net_roi_cents"] == t["avoided_stockout_profit_cents"] - t["transfer_cost_cents"]
        assert t["net_roi_cents"] > 0

    # Exact per-SKU unit conservation across all 4 SKUs
    assert len(rep["sku_conservation"]) == 4
    for sc in rep["sku_conservation"]:
        assert sc["before_total_units"] == sc["after_total_units"]
        assert sc["delta_units"] == 0
        assert sc["conserved"] is True

    # Node summary conservation tie-out
    assert sum(n["before_units"] for n in rep["node_summaries"]) == sum(
        n["after_units"] for n in rep["node_summaries"]
    )
    assert (
        sum(n["units_in"] for n in rep["node_summaries"])
        == sum(n["units_out"] for n in rep["node_summaries"])
        == rep["total_units_transferred"]
    )


def test_demo_network_multi_seed_invariants() -> None:
    for seed in (0, 1, 7, 13, 42, 99, 123, 256, 777, 2026):
        rep = plan_warehouse_rebalance(make_demo_warehouse_network(seed=seed))
        assert rep["unit_conservation_verified"] is True
        assert rep["financial_conservation_verified"] is True
        assert rep["status"] == "REBALANCE_RECOMMENDED"
        assert 3 <= rep["transfer_count"] <= 5
        assert rep["total_net_roi_cents"] > 0
        crit_nodes = {c["node_id"] for c in rep["cells"] if c["status"] == "CRITICAL_STOCKOUT"}
        assert crit_nodes == {"US-EAST-NJ", "FBA-ONT8"}
        for c in rep["cells"]:
            if c["status"] == "CRITICAL_STOCKOUT":
                assert c["days_of_cover"] is not None and c["days_of_cover"] < 5.0
            if c["status"] == "EXCESS_DONOR":
                assert c["days_of_cover"] is not None and 60.0 <= c["days_of_cover"] <= 110.0


# ---------------------------------------------------------------------------
# 3. Statistical Decimal.sqrt() Safety Stock, ROP & Status Boundaries
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("service_level", "expected_z", "lead_time_days", "daily_demand", "daily_std_dev"),
    [
        (0.90, Decimal("1.28"), 9, Decimal("10"), Decimal("3")),
        (0.95, Decimal("1.65"), 9, Decimal("10"), Decimal("3")),
        (0.98, Decimal("2.05"), 4, Decimal("12.5"), Decimal("4.2")),
        (0.99, Decimal("2.33"), 7, Decimal("14.3"), Decimal("3.7")),
        (0.95, Decimal("1.65"), 11, Decimal("7.5"), Decimal("2.1")),
    ],
)
def test_statistical_decimal_sqrt_safety_stock_and_rop_exact(
    service_level: float,
    expected_z: Decimal,
    lead_time_days: int,
    daily_demand: Decimal,
    daily_std_dev: Decimal,
) -> None:
    expected_ss = int(
        (expected_z * daily_std_dev * Decimal(lead_time_days).sqrt()).to_integral_value(
            rounding=ROUND_CEILING
        )
    )
    expected_rop = (
        int((daily_demand * Decimal(lead_time_days)).to_integral_value(rounding=ROUND_CEILING))
        + expected_ss
    )

    rep = plan_warehouse_rebalance(
        [
            _cell(
                node_id="WH-A",
                on_hand=200,
                daily_demand=float(daily_demand),
                daily_std_dev=float(daily_std_dev),
                lead_time_days=lead_time_days,
            )
        ],
        service_level=service_level,
    )
    assert rep["z_score"] == float(expected_z)
    c = rep["cells"][0]
    assert c["safety_stock"] == expected_ss
    assert c["reorder_point"] == expected_rop


def test_custom_service_level_in_open_interval_monotonic() -> None:
    cell = _cell(
        node_id="WH-A",
        on_hand=100,
        daily_demand=10.0,
        daily_std_dev=5.0,
        lead_time_days=9,
    )
    levels = (0.60, 0.80, 0.90, 0.92, 0.95, 0.97, 0.98, 0.99, 0.995)
    z_scores: list[float] = []
    safety_stocks: list[int] = []
    for sl in levels:
        rep = plan_warehouse_rebalance([cell], service_level=sl)
        z_scores.append(rep["z_score"])
        safety_stocks.append(rep["cells"][0]["safety_stock"])

    for prev_z, curr_z in zip(z_scores, z_scores[1:], strict=False):
        assert curr_z > prev_z
    for prev_ss, curr_ss in zip(safety_stocks, safety_stocks[1:], strict=False):
        assert curr_ss >= prev_ss


@pytest.mark.parametrize(
    ("on_hand", "daily_demand", "daily_std_dev", "lead_time_days", "expected_status"),
    [
        # demand=10, std=2, lt=4, z=1.65 -> SS=ceil(1.65*2*2)=7, ROP=40+7=47, donor_floor=350
        (0, 10.0, 2.0, 4, "CRITICAL_STOCKOUT"),
        (7, 10.0, 2.0, 4, "CRITICAL_STOCKOUT"),  # on_hand <= safety_stock
        (39, 10.0, 2.0, 4, "CRITICAL_STOCKOUT"),  # doc=3.9 < lead_time=4
        (40, 10.0, 2.0, 4, "REORDER_NEEDED"),  # doc=4.0 >= 4, on_hand <= ROP(47)
        (47, 10.0, 2.0, 4, "REORDER_NEEDED"),  # exact ROP boundary
        (48, 10.0, 2.0, 4, "HEALTHY"),  # above ROP, <= donor_floor(350)
        (350, 10.0, 2.0, 4, "HEALTHY"),  # exact donor_floor boundary
        (351, 10.0, 2.0, 4, "EXCESS_DONOR"),  # above donor_floor
        # Zero demand cases
        (0, 0.0, 0.0, 7, "HEALTHY"),
        (1, 0.0, 0.0, 7, "EXCESS_DONOR"),
        (250, 0.0, 0.0, 7, "EXCESS_DONOR"),
    ],
)
def test_cell_status_classification_boundaries(
    on_hand: int,
    daily_demand: float,
    daily_std_dev: float,
    lead_time_days: int,
    expected_status: str,
) -> None:
    rep = plan_warehouse_rebalance(
        [
            _cell(
                node_id="WH-B",
                on_hand=on_hand,
                daily_demand=daily_demand,
                daily_std_dev=daily_std_dev,
                lead_time_days=lead_time_days,
            )
        ],
        service_level=0.95,
        target_cover_days=30,
        min_donor_cover_days=35,
    )
    assert rep["cells"][0]["status"] == expected_status


def test_zero_demand_excess_donor_redeployed_to_active_node() -> None:
    network = {
        "nodes": [
            _cell(
                node_id="WH-DEAD",
                sku="SKU-A",
                on_hand=150,
                daily_demand=0.0,
                daily_std_dev=0.0,
                lead_time_days=7,
                unit_price_usd=40.0,
                unit_cost_usd=10.0,
                citation="[inv:1]",
            ),
            _cell(
                node_id="WH-HOT",
                sku="SKU-A",
                on_hand=10,
                daily_demand=5.0,
                daily_std_dev=1.0,
                lead_time_days=4,
                unit_price_usd=40.0,
                unit_cost_usd=10.0,
                citation="[inv:2]",
            ),
        ],
        "lanes": [
            {"from_node": "WH-DEAD", "to_node": "WH-HOT", "unit_transfer_cost_usd": 2.00, "transit_days": 2}
        ],
    }
    rep = plan_warehouse_rebalance(network, target_cover_days=30, min_donor_cover_days=35)
    assert rep["status"] == "REBALANCE_RECOMMENDED"
    assert rep["unit_conservation_verified"] is True
    assert rep["financial_conservation_verified"] is True
    assert rep["transfer_count"] == 1

    # WH-HOT needs target=150 -> deficit=140; WH-DEAD has donor_floor=0, surplus=150 -> sends 140
    t = rep["transfer_orders"][0]
    assert t["from_node"] == "WH-DEAD"
    assert t["to_node"] == "WH-HOT"
    assert t["qty"] == 140
    assert t["transfer_cost_cents"] == 140 * 200
    assert t["avoided_stockout_profit_cents"] == 140 * 3000
    assert t["net_roi_cents"] == 140 * 2800

    by_node = {c["node_id"]: c for c in rep["cells"]}
    assert by_node["WH-DEAD"]["days_of_cover"] is None
    assert by_node["WH-DEAD"]["donor_floor"] == 0
    assert by_node["WH-DEAD"]["after_on_hand"] == 10
    assert by_node["WH-HOT"]["after_on_hand"] == 150


# ---------------------------------------------------------------------------
# 4. Greedy Minimum-Cost Routing, Priority & Tie-Breaking
# ---------------------------------------------------------------------------


def test_greedy_minimum_cost_lane_selection_and_spillover() -> None:
    # Dest needs 250 units (target 300 - on_hand 50).
    # Donors: D-EXP ($4.00, surplus 300), D-CHEAP ($1.00, surplus 100), D-MID ($2.00, surplus 200)
    # Expected: 100 from D-CHEAP, then 150 from D-MID, 0 from D-EXP!
    network = {
        "nodes": [
            _cell(node_id="DEST", on_hand=50, daily_demand=10.0, daily_std_dev=2.0, lead_time_days=7, unit_price_usd=30.0, unit_cost_usd=10.0),
            _cell(node_id="D-EXP", on_hand=300, daily_demand=0.0, daily_std_dev=0.0, lead_time_days=7, unit_price_usd=30.0, unit_cost_usd=10.0),
            _cell(node_id="D-CHEAP", on_hand=100, daily_demand=0.0, daily_std_dev=0.0, lead_time_days=7, unit_price_usd=30.0, unit_cost_usd=10.0),
            _cell(node_id="D-MID", on_hand=200, daily_demand=0.0, daily_std_dev=0.0, lead_time_days=7, unit_price_usd=30.0, unit_cost_usd=10.0),
        ],
        "lanes": [
            {"from_node": "D-EXP", "to_node": "DEST", "unit_transfer_cost_usd": 4.00, "transit_days": 1},
            {"from_node": "D-CHEAP", "to_node": "DEST", "unit_transfer_cost_usd": 1.00, "transit_days": 3},
            {"from_node": "D-MID", "to_node": "DEST", "unit_transfer_cost_usd": 2.00, "transit_days": 2},
        ],
    }
    rep = plan_warehouse_rebalance(network)
    assert rep["transfer_count"] == 2
    t1, t2 = rep["transfer_orders"]
    assert (t1["from_node"], t1["qty"], t1["unit_transfer_cost_usd"]) == ("D-CHEAP", 100, 1.0)
    assert (t2["from_node"], t2["qty"], t2["unit_transfer_cost_usd"]) == ("D-MID", 150, 2.0)
    assert rep["total_transfer_cost_usd"] == 400.0
    assert rep["unit_conservation_verified"] is True
    assert rep["financial_conservation_verified"] is True


def test_critical_stockout_prioritized_before_reorder_needed_and_lowest_doc() -> None:
    # Single donor with 200 surplus units, 3 deficit nodes competing:
    # - REORD-A: REORDER_NEEDED (demand=10, lt=4, SS=7, ROP=47, on_hand=45 -> doc=4.5d, deficit=255)
    # - CRIT-HI: CRITICAL_STOCKOUT (on_hand=30 -> doc=3.0d, deficit=270)
    # - CRIT-LO: CRITICAL_STOCKOUT (on_hand=10 -> doc=1.0d, deficit=290)
    # CRIT-LO (lowest DOC) must get all 200 surplus units before CRIT-HI and REORD-A.
    network = {
        "nodes": [
            _cell(node_id="DONOR", on_hand=200, daily_demand=0.0, daily_std_dev=0.0, lead_time_days=4),
            _cell(node_id="REORD-A", on_hand=45, daily_demand=10.0, daily_std_dev=2.0, lead_time_days=4),
            _cell(node_id="CRIT-HI", on_hand=30, daily_demand=10.0, daily_std_dev=2.0, lead_time_days=4),
            _cell(node_id="CRIT-LO", on_hand=10, daily_demand=10.0, daily_std_dev=2.0, lead_time_days=4),
        ],
        "lanes": [
            {"from_node": "DONOR", "to_node": "REORD-A", "unit_transfer_cost_usd": 1.00, "transit_days": 1},
            {"from_node": "DONOR", "to_node": "CRIT-HI", "unit_transfer_cost_usd": 1.00, "transit_days": 1},
            {"from_node": "DONOR", "to_node": "CRIT-LO", "unit_transfer_cost_usd": 1.00, "transit_days": 1},
        ],
    }
    rep = plan_warehouse_rebalance(network)
    assert rep["transfer_count"] == 1
    assert rep["transfer_orders"][0]["to_node"] == "CRIT-LO"
    assert rep["transfer_orders"][0]["qty"] == 200
    assert rep["uncovered_deficit_units"] == (290 - 200) + 270 + 255
    assert rep["unit_conservation_verified"] is True


def test_donor_tie_breaking_by_descending_surplus_then_from_node() -> None:
    # Equal lane cost ($1.50):
    # - D-BIG has surplus 120, D-EQ-B has surplus 80, D-EQ-A has surplus 80.
    # Dest needs 150 -> pulls 120 from D-BIG first, then 30 from D-EQ-A (alphabetically before D-EQ-B).
    network = {
        "nodes": [
            _cell(node_id="DEST", on_hand=0, daily_demand=5.0, daily_std_dev=1.0, lead_time_days=4),
            _cell(node_id="D-EQ-B", on_hand=80, daily_demand=0.0, daily_std_dev=0.0, lead_time_days=4),
            _cell(node_id="D-BIG", on_hand=120, daily_demand=0.0, daily_std_dev=0.0, lead_time_days=4),
            _cell(node_id="D-EQ-A", on_hand=80, daily_demand=0.0, daily_std_dev=0.0, lead_time_days=4),
        ],
        "lanes": [
            {"from_node": "D-EQ-B", "to_node": "DEST", "unit_transfer_cost_usd": 1.50},
            {"from_node": "D-BIG", "to_node": "DEST", "unit_transfer_cost_usd": 1.50},
            {"from_node": "D-EQ-A", "to_node": "DEST", "unit_transfer_cost_usd": 1.50},
        ],
    }
    rep = plan_warehouse_rebalance(network, target_cover_days=30, min_donor_cover_days=35)
    assert [(t["from_node"], t["qty"]) for t in rep["transfer_orders"]] == [
        ("D-BIG", 120),
        ("D-EQ-A", 30),
    ]


def test_flat_list_input_uses_default_lane_cost_and_shop_resolution() -> None:
    rows = [
        {**_cell(node_id="WH-1", on_hand=400, daily_demand=2.0), "shop": "Flat List Brand"},
        _cell(node_id="WH-2", on_hand=5, daily_demand=10.0, lead_time_days=5),
    ]
    rep = plan_warehouse_rebalance(rows, default_lane_cost_usd=3.25)
    assert rep["shop"] == "Flat List Brand"
    assert rep["transfer_count"] == 1
    t = rep["transfer_orders"][0]
    assert t["unit_transfer_cost_usd"] == 3.25
    assert t["lane_source"] == "default"
    assert t["transit_days"] is None
    assert rep["unit_conservation_verified"] is True
    assert rep["financial_conservation_verified"] is True

    # Explicit shop argument overrides inferred shop
    rep_override = plan_warehouse_rebalance(rows, default_lane_cost_usd=3.25, shop="Override Shop")
    assert rep_override["shop"] == "Override Shop"


def test_duplicate_lane_keeps_cheapest_route() -> None:
    network = {
        "nodes": [
            _cell(node_id="DONOR", on_hand=300, daily_demand=0.0, daily_std_dev=0.0),
            _cell(node_id="DEST", on_hand=10, daily_demand=5.0, daily_std_dev=1.0),
        ],
        "lanes": [
            {"from_node": "DONOR", "to_node": "DEST", "unit_transfer_cost_usd": 5.50, "transit_days": 1},
            {"from_node": "DONOR", "to_node": "DEST", "unit_transfer_cost_usd": 1.75, "transit_days": 3},
            {"from_node": "DONOR", "to_node": "DEST", "unit_transfer_cost_usd": 1.75, "transit_days": 2},
        ],
    }
    rep = plan_warehouse_rebalance(network)
    assert rep["transfer_count"] == 1
    assert rep["transfer_orders"][0]["unit_transfer_cost_usd"] == 1.75
    assert rep["transfer_orders"][0]["transit_days"] == 2


# ---------------------------------------------------------------------------
# 5. Strict Positive-ROI Gate & Edge Economics
# ---------------------------------------------------------------------------


def test_roi_gate_rejects_unprofitable_and_breakeven_lanes() -> None:
    # Margin = $10.00 - $6.00 = $4.00 (400 cents)
    base_nodes = [
        _cell(node_id="DONOR", on_hand=500, daily_demand=0.0, unit_price_usd=10.00, unit_cost_usd=6.00),
        _cell(node_id="DEST", on_hand=5, daily_demand=5.0, unit_price_usd=10.00, unit_cost_usd=6.00),
    ]

    # Case 1: transfer_cost ($4.50) > margin ($4.00) -> rejected
    rep_loss = plan_warehouse_rebalance(
        {"nodes": base_nodes, "lanes": [{"from_node": "DONOR", "to_node": "DEST", "unit_transfer_cost_usd": 4.50}]}
    )
    assert rep_loss["transfer_count"] == 0
    assert rep_loss["rejected_unprofitable_lanes_count"] == 1
    assert rep_loss["status"] == "STOCKOUT_UNCOVERED"
    assert rep_loss["uncovered_deficit_units"] == 145

    # Case 2: transfer_cost ($4.00) == margin ($4.00) -> break-even rejected (must be strictly positive!)
    rep_even = plan_warehouse_rebalance(
        {"nodes": base_nodes, "lanes": [{"from_node": "DONOR", "to_node": "DEST", "unit_transfer_cost_usd": 4.00}]}
    )
    assert rep_even["transfer_count"] == 0
    assert rep_even["rejected_unprofitable_lanes_count"] == 1
    assert rep_even["status"] == "STOCKOUT_UNCOVERED"

    # Case 3: transfer_cost ($3.99) < margin ($4.00) -> accepted with 1c/unit net ROI
    rep_profit = plan_warehouse_rebalance(
        {"nodes": base_nodes, "lanes": [{"from_node": "DONOR", "to_node": "DEST", "unit_transfer_cost_usd": 3.99}]}
    )
    assert rep_profit["transfer_count"] == 1
    assert rep_profit["status"] == "REBALANCE_RECOMMENDED"
    assert rep_profit["total_net_roi_cents"] == 145 * 1
    assert rep_profit["unit_conservation_verified"] is True
    assert rep_profit["financial_conservation_verified"] is True


def test_underwater_zero_margin_sku_never_transferred() -> None:
    # unit_price ($8) < unit_cost ($12) -> unit_margin_cents == 0 -> never transferred even at $0 lane cost
    network = {
        "nodes": [
            _cell(node_id="DONOR", on_hand=300, daily_demand=0.0, unit_price_usd=8.0, unit_cost_usd=12.0),
            _cell(node_id="DEST", on_hand=5, daily_demand=5.0, unit_price_usd=8.0, unit_cost_usd=12.0),
        ],
        "lanes": [{"from_node": "DONOR", "to_node": "DEST", "unit_transfer_cost_usd": 0.0}],
    }
    rep = plan_warehouse_rebalance(network, default_lane_cost_usd=0.0)
    assert rep["transfer_count"] == 0
    assert rep["status"] == "STOCKOUT_UNCOVERED"
    for c in rep["cells"]:
        assert c["unit_margin_cents"] == 0


def test_zero_cost_internal_transfer_roi_multiple_none() -> None:
    network = {
        "nodes": [
            _cell(node_id="DONOR", on_hand=300, daily_demand=0.0, unit_price_usd=25.0, unit_cost_usd=10.0),
            _cell(node_id="DEST", on_hand=10, daily_demand=5.0, unit_price_usd=25.0, unit_cost_usd=10.0),
        ],
        "lanes": [{"from_node": "DONOR", "to_node": "DEST", "unit_transfer_cost_usd": 0.0, "transit_days": 0}],
    }
    rep = plan_warehouse_rebalance(network)
    assert rep["transfer_count"] == 1
    t = rep["transfer_orders"][0]
    assert t["transfer_cost_cents"] == 0
    assert t["avoided_stockout_profit_cents"] == 140 * 1500
    assert t["net_roi_cents"] == 140 * 1500
    assert t["roi_multiple"] is None
    assert t["transit_days"] == 0
    assert rep["blended_roi_multiple"] is None
    assert rep["financial_conservation_verified"] is True


# ---------------------------------------------------------------------------
# 6. Plan Statuses: NO_DATA, BALANCED, STOCKOUT_UNCOVERED, Partial Coverage
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "empty_input",
    [
        [],
        {},
        {"nodes": [], "lanes": []},
        {"shop": "Empty Warehouse Co", "nodes": []},
    ],
)
def test_empty_network_returns_no_data(empty_input: dict[str, Any] | list[dict[str, Any]]) -> None:
    rep = plan_warehouse_rebalance(empty_input)
    assert rep["schema_version"] == REBALANCE_SCHEMA_VERSION
    assert rep["status"] == "NO_DATA"
    assert rep["node_count"] == 0
    assert rep["sku_count"] == 0
    assert rep["cell_count"] == 0
    assert rep["transfer_count"] == 0
    assert rep["total_units_transferred"] == 0
    assert rep["total_transfer_cost_cents"] == 0
    assert rep["total_avoided_profit_cents"] == 0
    assert rep["total_net_roi_cents"] == 0
    assert rep["blended_roi_multiple"] is None
    assert rep["uncovered_deficit_units"] == 0
    assert rep["unit_conservation_verified"] is True
    assert rep["financial_conservation_verified"] is True
    assert rep["transfer_orders"] == []
    assert rep["cells"] == []
    assert rep["node_summaries"] == []
    assert rep["sku_conservation"] == []


def test_balanced_network_returns_balanced_zero_transfers() -> None:
    nodes = [
        _cell(node_id="WH-WEST", sku="SKU-A", on_hand=150, daily_demand=5.0, daily_std_dev=1.0, lead_time_days=7),
        _cell(node_id="WH-EAST", sku="SKU-A", on_hand=160, daily_demand=5.0, daily_std_dev=1.0, lead_time_days=7),
        _cell(node_id="WH-WEST", sku="SKU-B", on_hand=300, daily_demand=10.0, daily_std_dev=2.0, lead_time_days=7),
        _cell(node_id="WH-EAST", sku="SKU-B", on_hand=280, daily_demand=10.0, daily_std_dev=2.0, lead_time_days=7),
    ]
    rep = plan_warehouse_rebalance(nodes)
    assert rep["status"] == "BALANCED"
    assert rep["critical_stockout_count"] == 0
    assert rep["transfer_count"] == 0
    assert rep["total_units_transferred"] == 0
    assert rep["uncovered_deficit_units"] == 0
    assert rep["blended_roi_multiple"] is None
    assert rep["unit_conservation_verified"] is True
    assert rep["financial_conservation_verified"] is True


def test_uncovered_stockout_no_donors_returns_stockout_uncovered() -> None:
    nodes = [
        _cell(node_id="WH-WEST", sku="SKU-A", on_hand=15, daily_demand=10.0, daily_std_dev=2.0, lead_time_days=7),
        _cell(node_id="WH-EAST", sku="SKU-A", on_hand=200, daily_demand=8.0, daily_std_dev=1.5, lead_time_days=7),
    ]
    rep = plan_warehouse_rebalance(nodes)
    assert rep["status"] == "STOCKOUT_UNCOVERED"
    assert rep["critical_stockout_count"] == 1
    assert rep["excess_donor_count"] == 0
    assert rep["transfer_count"] == 0
    assert rep["uncovered_deficit_units"] == 285
    assert rep["unit_conservation_verified"] is True
    assert rep["financial_conservation_verified"] is True


def test_partial_coverage_reports_residual_uncovered_deficit() -> None:
    # Dest needs 290 units (on_hand=10, target=300); donor only has 100 surplus -> 100 transferred, 190 uncovered
    network = {
        "nodes": [
            _cell(node_id="DONOR", on_hand=100, daily_demand=0.0, daily_std_dev=0.0),
            _cell(node_id="DEST", on_hand=10, daily_demand=10.0, daily_std_dev=2.0, lead_time_days=7),
        ],
        "lanes": [{"from_node": "DONOR", "to_node": "DEST", "unit_transfer_cost_usd": 1.50, "transit_days": 2}],
    }
    rep = plan_warehouse_rebalance(network)
    assert rep["status"] == "REBALANCE_RECOMMENDED"
    assert rep["transfer_count"] == 1
    assert rep["total_units_transferred"] == 100
    assert rep["uncovered_deficit_units"] == 190
    assert rep["unit_conservation_verified"] is True
    assert rep["financial_conservation_verified"] is True
    assert "residual deficit" in rep["summary"]


# ---------------------------------------------------------------------------
# 7. 50-Trial Randomized Unit & Financial Conservation Fuzz
# ---------------------------------------------------------------------------


def test_50_trial_randomized_unit_and_financial_conservation_fuzz() -> None:
    rng = random.Random(20261207)

    for trial in range(50):
        num_nodes = rng.randint(2, 6)
        num_skus = rng.randint(1, 5)
        node_ids = [f"WH-{i + 1}" for i in range(num_nodes)]
        sku_ids = [f"SKU-{j + 1}" for j in range(num_skus)]

        nodes: list[dict[str, Any]] = []
        row_idx = 0
        for sid in sku_ids:
            price = round(rng.uniform(10.0, 95.0), 2)
            cost = round(rng.uniform(3.0, price * 1.05), 2)  # occasionally underwater
            for nid in node_ids:
                if rng.random() < 0.15 and len(nodes) > 0:
                    continue  # sparse warehouse-SKU matrix
                row_idx += 1
                demand = 0.0 if rng.random() < 0.15 else round(rng.uniform(0.5, 25.0), 2)
                std_dev = 0.0 if demand == 0.0 else round(rng.uniform(0.0, demand * 0.45), 2)
                lead_time = rng.randint(0, 14)
                # Mix stockout, healthy, and excess donor inventories
                regime = rng.choice(["low", "mid", "high"])
                if regime == "low":
                    on_hand = rng.randint(0, max(5, int(demand * 5)))
                elif regime == "mid":
                    on_hand = rng.randint(int(demand * 15), max(20, int(demand * 35)))
                else:
                    on_hand = rng.randint(max(30, int(demand * 45)), max(120, int(demand * 120)))
                nodes.append(
                    {
                        "node_id": nid,
                        "region": f"R-{nid}",
                        "sku": sid,
                        "sku_name": f"Product {sid}",
                        "on_hand": on_hand,
                        "daily_demand": demand,
                        "daily_std_dev": std_dev,
                        "lead_time_days": lead_time,
                        "unit_price_usd": price,
                        "unit_cost_usd": cost,
                        "citation": f"[inv:{row_idx}]",
                    }
                )

        lanes: list[dict[str, Any]] = []
        for fn in node_ids:
            for tn in node_ids:
                if fn != tn and rng.random() < 0.7:
                    lanes.append(
                        {
                            "from_node": fn,
                            "to_node": tn,
                            "unit_transfer_cost_usd": round(rng.uniform(0.0, 15.0), 2),
                            "transit_days": rng.randint(1, 7),
                        }
                    )

        sl = rng.choice([0.85, 0.90, 0.95, 0.98, 0.99])
        target_d = rng.randint(10, 40)
        donor_d = target_d + rng.randint(0, 20)
        default_cost = round(rng.uniform(0.5, 8.0), 2)

        payload = {"shop": f"Fuzz-{trial}", "nodes": nodes, "lanes": lanes}
        rep = plan_warehouse_rebalance(
            payload,
            service_level=sl,
            target_cover_days=target_d,
            min_donor_cover_days=donor_d,
            default_lane_cost_usd=default_cost,
        )
        # Strict determinism
        assert rep == plan_warehouse_rebalance(
            payload,
            service_level=sl,
            target_cover_days=target_d,
            min_donor_cover_days=donor_d,
            default_lane_cost_usd=default_cost,
        )

        assert rep["unit_conservation_verified"] is True, f"trial={trial}"
        assert rep["financial_conservation_verified"] is True, f"trial={trial}"
        assert rep["status"] in PLAN_STATUSES

        # Per-SKU exact conservation
        for sc in rep["sku_conservation"]:
            assert sc["before_total_units"] == sc["after_total_units"], f"trial={trial}"
            assert sc["delta_units"] == 0
            assert sc["conserved"] is True

        # Per-cell invariants: non-negative, exact flow identity, never both donor and receiver
        for c in rep["cells"]:
            assert c["after_on_hand"] >= 0
            assert c["after_on_hand"] == c["on_hand"] + c["units_in"] - c["units_out"]
            assert not (c["units_in"] > 0 and c["units_out"] > 0)

        # Transfer-level strict ROI & exact cent equations
        for t in rep["transfer_orders"]:
            assert t["from_node"] != t["to_node"]
            assert t["qty"] > 0
            assert t["avoided_stockout_profit_cents"] > t["transfer_cost_cents"]
            assert t["net_roi_cents"] == t["avoided_stockout_profit_cents"] - t["transfer_cost_cents"]
            assert t["net_roi_cents"] > 0

        # Portfolio-level exact conservation
        assert sum(t["qty"] for t in rep["transfer_orders"]) == rep["total_units_transferred"]
        assert (
            sum(t["transfer_cost_cents"] for t in rep["transfer_orders"])
            == rep["total_transfer_cost_cents"]
        )
        assert (
            sum(t["avoided_stockout_profit_cents"] for t in rep["transfer_orders"])
            == rep["total_avoided_profit_cents"]
        )
        assert (
            rep["total_net_roi_cents"]
            == rep["total_avoided_profit_cents"] - rep["total_transfer_cost_cents"]
        )
        assert sum(n["before_units"] for n in rep["node_summaries"]) == sum(
            n["after_units"] for n in rep["node_summaries"]
        )


# ---------------------------------------------------------------------------
# 8. Pure-Sidecar Non-Mutation & Strict Validation Errors
# ---------------------------------------------------------------------------


def test_pure_sidecar_never_mutates_inputs_or_report() -> None:
    network = make_demo_warehouse_network(seed=42, shop="Pure Sidecar Co")
    network_before = copy.deepcopy(network)
    service_z_before = copy.deepcopy(SERVICE_LEVEL_Z)

    report = plan_warehouse_rebalance(network)
    assert network == network_before
    assert service_z_before == SERVICE_LEVEL_Z

    flat_nodes = copy.deepcopy(network["nodes"])
    flat_before = copy.deepcopy(flat_nodes)
    _ = plan_warehouse_rebalance(flat_nodes)
    assert flat_nodes == flat_before

    report_before = copy.deepcopy(report)
    _ = render_rebalance_terminal(report)
    _ = render_rebalance_markdown(report)
    assert report == report_before


@pytest.mark.parametrize(
    "kwargs",
    [
        {"service_level": 0.5},
        {"service_level": 0.4},
        {"service_level": 0.999},
        {"service_level": 1.0},
        {"service_level": math.nan},
        {"service_level": math.inf},
        {"service_level": -math.inf},
        {"service_level": True},
        {"service_level": False},
        {"service_level": None},
        {"target_cover_days": 0},
        {"target_cover_days": -10},
        {"target_cover_days": 15.5},
        {"target_cover_days": True},
        {"min_donor_cover_days": 29},  # < default target_cover_days=30
        {"target_cover_days": 40, "min_donor_cover_days": 35},
        {"min_donor_cover_days": True},
        {"min_donor_cover_days": 35.5},
        {"default_lane_cost_usd": -0.01},
        {"default_lane_cost_usd": math.nan},
        {"default_lane_cost_usd": math.inf},
        {"default_lane_cost_usd": True},
    ],
)
def test_invalid_parameters_raise_value_error(kwargs: dict[str, Any]) -> None:
    net = make_demo_warehouse_network()
    with pytest.raises(ValueError):
        plan_warehouse_rebalance(net, **kwargs)


@pytest.mark.parametrize(
    "bad_container",
    [
        None,
        "invalid",
        123,
        True,
        {"nodes": "not-a-list"},
        {"nodes": [], "lanes": "not-a-list"},
        {"nodes": ["not-a-dict"]},
        {"nodes": [_cell(node_id="WH-1")], "lanes": ["not-a-dict"]},
    ],
)
def test_invalid_container_types_raise_value_error(bad_container: Any) -> None:
    with pytest.raises(ValueError):
        plan_warehouse_rebalance(bad_container)


@pytest.mark.parametrize(
    "bad_network",
    [
        # Invalid on_hand
        [_cell(node_id="WH-1", on_hand=-1)],
        [{**_cell(node_id="WH-1"), "on_hand": 10.5}],
        [{**_cell(node_id="WH-1"), "on_hand": math.nan}],
        [{**_cell(node_id="WH-1"), "on_hand": math.inf}],
        [{**_cell(node_id="WH-1"), "on_hand": True}],
        [{**_cell(node_id="WH-1"), "on_hand": None}],
        # Invalid daily_demand
        [_cell(node_id="WH-1", daily_demand=-0.1)],
        [_cell(node_id="WH-1", daily_demand=math.nan)],
        [_cell(node_id="WH-1", daily_demand=math.inf)],
        [{**_cell(node_id="WH-1"), "daily_demand": False}],
        # Invalid daily_std_dev
        [_cell(node_id="WH-1", daily_std_dev=-1.0)],
        [_cell(node_id="WH-1", daily_std_dev=math.nan)],
        [{**_cell(node_id="WH-1"), "daily_std_dev": True}],
        # Invalid lead_time_days
        [_cell(node_id="WH-1", lead_time_days=-1)],
        [{**_cell(node_id="WH-1"), "lead_time_days": math.inf}],
        [{**_cell(node_id="WH-1"), "lead_time_days": True}],
        # Invalid prices/costs
        [_cell(node_id="WH-1", unit_price_usd=-5.0)],
        [_cell(node_id="WH-1", unit_cost_usd=-1.0)],
        [_cell(node_id="WH-1", unit_price_usd=math.nan)],
        [_cell(node_id="WH-1", unit_cost_usd=math.inf)],
        [{**_cell(node_id="WH-1"), "unit_price_usd": True}],
        # Missing/blank IDs & duplicate (node_id, sku)
        [_cell(node_id="   ")],
        [_cell(node_id="WH-1", sku="   ")],
        [_cell(node_id="WH-1", sku="SKU-A"), _cell(node_id="WH-1", sku="SKU-A")],
        # Invalid lane definitions
        {
            "nodes": [_cell(node_id="WH-1")],
            "lanes": [{"from_node": "", "to_node": "WH-2", "unit_transfer_cost_usd": 1.0}],
        },
        {
            "nodes": [_cell(node_id="WH-1")],
            "lanes": [{"from_node": "WH-1", "to_node": "", "unit_transfer_cost_usd": 1.0}],
        },
        {
            "nodes": [_cell(node_id="WH-1")],
            "lanes": [{"from_node": "WH-1", "to_node": "WH-2", "unit_transfer_cost_usd": -1.0}],
        },
        {
            "nodes": [_cell(node_id="WH-1")],
            "lanes": [{"from_node": "WH-1", "to_node": "WH-2", "unit_transfer_cost_usd": math.nan}],
        },
        {
            "nodes": [_cell(node_id="WH-1")],
            "lanes": [{"from_node": "WH-1", "to_node": "WH-2", "unit_transfer_cost_usd": True}],
        },
        {
            "nodes": [_cell(node_id="WH-1")],
            "lanes": [
                {"from_node": "WH-1", "to_node": "WH-2", "unit_transfer_cost_usd": 1.0, "transit_days": -2}
            ],
        },
    ],
)
def test_invalid_cell_and_lane_fields_raise_value_error(bad_network: Any) -> None:
    with pytest.raises(ValueError):
        plan_warehouse_rebalance(bad_network)


# ---------------------------------------------------------------------------
# 9. Terminal & Markdown Renderers + Sanitization
# ---------------------------------------------------------------------------


def test_render_terminal_and_markdown_demo_and_pipe_escaping() -> None:
    net = make_demo_warehouse_network(seed=42, shop="Cedar | Pine\nLogistics")
    rep = plan_warehouse_rebalance(net)

    term = render_rebalance_terminal(rep)
    assert term.endswith("\n")
    assert "OMNI-ONE MULTI-WAREHOUSE INVENTORY REBALANCER" in term
    assert REBALANCE_SCHEMA_VERSION in term
    assert "Cedar | Pine Logistics" in term
    assert "REBALANCE_RECOMMENDED" in term
    assert "Units=VERIFIED (0 drift)" in term
    assert "Financials=VERIFIED (0c drift)" in term
    assert "RECOMMENDED TRANSFER ORDERS" in term
    assert "WAREHOUSE NODE SUMMARY" in term
    assert "INVENTORY CELL DIAGNOSTICS" in term
    assert "SKU UNIT CONSERVATION PROOF" in term
    assert "US-WEST-LA -> FBA-ONT8" in term
    assert "$1,698.00" in term
    assert "$34,300.00" in term
    assert "$32,602.00" in term
    assert "[inv:1]" in term
    assert "[inv:14]" in term

    md = render_rebalance_markdown(rep)
    assert md.endswith("\n")
    assert "## Omni-One Multi-Warehouse Inventory Rebalancer: Cedar \\| Pine Logistics" in md
    assert f"`{REBALANCE_SCHEMA_VERSION}`" in md
    assert "### Recommended Transfer Orders" in md
    assert "### Warehouse Node Summary" in md
    assert "### Inventory Cell Diagnostics" in md
    assert "### SKU Unit Conservation Proof" in md
    assert "`[inv:1]`" in md
    assert "`[inv:14]`" in md
    assert "**$32,602.00**" in md or "`$32,602.00`" in md


def test_render_terminal_and_markdown_empty_balanced_and_uncovered_reports() -> None:
    empty_rep = plan_warehouse_rebalance([])
    empty_term = render_rebalance_terminal(empty_rep)
    empty_md = render_rebalance_markdown(empty_rep)
    assert "NO_DATA" in empty_term
    assert "No transfer orders recommended." in empty_term
    assert "No warehouse inventory cells provided." in empty_term
    assert "_No transfer orders recommended._" in empty_md
    assert "_No warehouse inventory cells provided._" in empty_md

    # Bare dict defensive rendering never crashes
    assert render_rebalance_terminal({}).endswith("\n")
    assert render_rebalance_markdown({}).endswith("\n")

    # Uncovered stockout renders cleanly without truncating CRITICAL_STOCKOUT -> CRITICAL_STOCKOUT
    uncov_rep = plan_warehouse_rebalance(
        [_cell(node_id="WH-LONELY", on_hand=2, daily_demand=10.0, lead_time_days=5)]
    )
    uncov_term = render_rebalance_terminal(uncov_rep)
    uncov_md = render_rebalance_markdown(uncov_rep)
    assert "STOCKOUT_UNCOVERED" in uncov_term
    assert "CRITICAL_STOCKOUT -> CRITICAL_STOCKOUT" in uncov_term
    assert "`STOCKOUT_UNCOVERED`" in uncov_md
    assert "`CRITICAL_STOCKOUT` -> `CRITICAL_STOCKOUT`" in uncov_md
