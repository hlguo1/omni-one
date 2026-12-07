"""
Multi-Warehouse Inventory Rebalancer & Safety-Stock Engine (`rebalance-1.0`).
=============================================================================
Pure deterministic, stdlib-only, offline, $0 multi-warehouse inventory rebalancing
and statistical safety-stock engine for DTC, 3PL, and Amazon FBA brands operating
multiple fulfillment nodes.

Computes exact `decimal.Decimal` integer-cent (`ROUND_HALF_UP`) and exact integer-unit
(`ROUND_CEILING` for safety stock, reorder point, target cover, and donor floor)
rebalancing plans:
  1. Statistical safety stock & reorder point per `(node, sku)` cell:
       safety_stock  = ceil(z * daily_std_dev * sqrt(lead_time_days))
       reorder_point = ceil(daily_demand * lead_time_days) + safety_stock
       days_of_cover = on_hand / daily_demand  (when daily_demand > 0, else None)
  2. Mutually exclusive cell health classification:
       - CRITICAL_STOCKOUT: daily_demand > 0 and (on_hand <= safety_stock or doc < lead_time_days)
       - REORDER_NEEDED:    daily_demand > 0 and on_hand <= reorder_point
       - EXCESS_DONOR:      (daily_demand == 0 and on_hand > 0) or
                            (daily_demand > 0 and on_hand > ceil(daily_demand * min_donor_cover_days))
       - HEALTHY:           otherwise
  3. Deterministic greedy minimum-cost-per-unit inter-warehouse transfer matching
     with a strict positive-ROI gate (`unit_margin_cents > unit_transfer_cost_cents`),
     prioritizing `CRITICAL_STOCKOUT` before `REORDER_NEEDED` (then lowest DOC,
     SKU, node_id) and cheapest lane first (then largest remaining surplus, from_node).
  4. Exact unit & financial conservation asserted before return:
       - For EVERY SKU: before_total_units == after_total_units (0 units created/lost)
       - sum(t["qty"]) == total_units_transferred
       - sum(t["transfer_cost_cents"]) == total_transfer_cost_cents
       - sum(t["avoided_stockout_profit_cents"]) == total_avoided_profit_cents
       - total_net_roi_cents == total_avoided_profit_cents - total_transfer_cost_cents
  5. Crisp monospace terminal and GitHub-flavored Markdown renderers with verbatim
     `[inv:row]` citations and pipe-safe Markdown escaping.

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent and exact-integer unit math: zero float drift.
- Pure sidecar: NEVER mutates caller `network_data`, `nodes`, `lanes`, or `report` dicts.
- Strict input validation: rejects `NaN`, `Inf`, `bool`, negative numbers, invalid service
  levels, fractional unit counts, and malformed container types.
- Zero third-party dependencies (Python stdlib only), zero LLM arithmetic, offline, $0,
  Python 3.10-3.12 compatible.
"""
from __future__ import annotations

import math
import random
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal, InvalidOperation
from statistics import NormalDist
from typing import Any

REBALANCE_SCHEMA_VERSION = "rebalance-1.0"

SERVICE_LEVEL_Z: dict[float, Decimal] = {
    0.90: Decimal("1.28"),
    0.95: Decimal("1.65"),
    0.98: Decimal("2.05"),
    0.99: Decimal("2.33"),
}

CELL_STATUSES: tuple[str, ...] = (
    "CRITICAL_STOCKOUT",
    "REORDER_NEEDED",
    "HEALTHY",
    "EXCESS_DONOR",
)

PLAN_STATUSES: tuple[str, ...] = (
    "NO_DATA",
    "REBALANCE_RECOMMENDED",
    "BALANCED",
    "STOCKOUT_UNCOVERED",
)

_ZERO = Decimal(0)
_CENT = Decimal("0.01")
_TENTH = Decimal("0.1")
_TEN_THOUSANDTH = Decimal("0.0001")
_HUNDRED = Decimal(100)
_MIN_SERVICE_LEVEL = Decimal("0.5")
_MAX_SERVICE_LEVEL = Decimal("0.999")

_CELL_STATUS_PRIORITY: dict[str, int] = {
    "CRITICAL_STOCKOUT": 0,
    "REORDER_NEEDED": 1,
    "HEALTHY": 2,
    "EXCESS_DONOR": 3,
}

_DEFICIT_STATUSES: frozenset[str] = frozenset({"CRITICAL_STOCKOUT", "REORDER_NEEDED"})


# ---------------------------------------------------------------------------
# Exact Decimal, Validation & Formatting Helpers
# ---------------------------------------------------------------------------


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _parse_strict_decimal(value: Any, name: str) -> Decimal:
    """Strictly parse a required numeric scalar into a finite `Decimal`."""
    if value is None or isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{name} must be finite, got {value!r}")
        dec = Decimal(str(value))
    elif isinstance(value, str):
        raw = value.strip().replace(",", "")
        if not raw:
            raise ValueError(f"{name} must be a finite number, got {value!r}")
        try:
            dec = Decimal(raw)
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"{name} must be a finite number, got {value!r}") from exc
    else:
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    if not dec.is_finite():
        raise ValueError(f"{name} must be finite, got {value!r}")
    return dec


def _to_decimal_safe(value: Any, default: Decimal = _ZERO) -> Decimal:
    """Lenient finite `Decimal` parser used by renderers."""
    try:
        return _parse_strict_decimal(value, "value")
    except ValueError:
        return default


def _parse_nonneg_decimal(value: Any, name: str) -> Decimal:
    dec = _parse_strict_decimal(value, name)
    if dec < _ZERO:
        raise ValueError(f"{name} must be >= 0, got {value!r}")
    return dec


def _parse_nonneg_int(value: Any, name: str) -> int:
    dec = _parse_nonneg_decimal(value, name)
    if dec != dec.to_integral_value():
        raise ValueError(f"{name} must be a non-negative integer, got {value!r}")
    return int(dec)


def _parse_strict_int(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer, got {value!r}")
    return value


def _ceil_int(value: Decimal) -> int:
    if value <= _ZERO:
        return 0
    return int(value.to_integral_value(rounding=ROUND_CEILING))


def _to_cents(value: Decimal) -> int:
    quantized = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    return int(quantized * _HUNDRED)


def _cents_to_usd(cents: int) -> float:
    if cents == 0:
        return 0.0
    return float(Decimal(cents) / _HUNDRED)


def _dec_to_float(value: Decimal, quant: Decimal = _CENT) -> float:
    q = value.quantize(quant, rounding=ROUND_HALF_UP)
    return 0.0 if q == _ZERO else float(q)


def _fmt_usd(value: Decimal | float | int, *, signed: bool = False) -> str:
    cents = _to_cents(_to_decimal_safe(value))
    abs_val = abs(Decimal(cents)) / _HUNDRED
    if signed:
        prefix = "+" if cents >= 0 else "-"
        return f"{prefix}${abs_val:,.2f}"
    prefix = "-" if cents < 0 else ""
    return f"{prefix}${abs_val:,.2f}"


def _fmt_pct(value: Decimal | float | int, *, decimals: int = 1) -> str:
    quant = _CENT if decimals == 2 else _TENTH
    dec = _to_decimal_safe(value).quantize(quant, rounding=ROUND_HALF_UP)
    if dec == _ZERO:
        dec = Decimal("0.00") if decimals == 2 else Decimal("0.0")
    return f"{dec:.{decimals}f}%"


def _resolve_service_level_z(service_level: Any) -> tuple[Decimal, Decimal]:
    """Validate `service_level` and return `(service_level_dec, exact_z_dec)`."""
    sl_dec = _parse_strict_decimal(service_level, "service_level")
    for key_float, z_val in SERVICE_LEVEL_Z.items():
        if sl_dec == Decimal(str(key_float)):
            return sl_dec, z_val
    if not (_MIN_SERVICE_LEVEL < sl_dec < _MAX_SERVICE_LEVEL):
        raise ValueError(
            "service_level must be in SERVICE_LEVEL_Z (0.90, 0.95, 0.98, 0.99) "
            f"or strictly within (0.5, 0.999), got {service_level!r}"
        )
    raw_z = NormalDist().inv_cdf(float(sl_dec))
    if not math.isfinite(raw_z) or raw_z <= 0.0:
        raise ValueError(f"Could not compute finite z-score for service_level={service_level!r}")
    z_dec = Decimal(str(raw_z)).quantize(_TEN_THOUSANDTH, rounding=ROUND_HALF_UP)
    return sl_dec, z_dec


def _classify_cell_status(
    *,
    on_hand: int,
    daily_demand_dec: Decimal,
    lead_time_dec: Decimal,
    safety_stock: int,
    reorder_point: int,
    donor_floor: int,
) -> str:
    """Classify a single `(node, sku)` cell deterministically."""
    if daily_demand_dec > _ZERO:
        # Exact comparison: doc < lead_time_days  <=>  on_hand < daily_demand * lead_time_days
        if on_hand <= safety_stock or Decimal(on_hand) < daily_demand_dec * lead_time_dec:
            return "CRITICAL_STOCKOUT"
        if on_hand <= reorder_point:
            return "REORDER_NEEDED"
        if on_hand > donor_floor:
            return "EXCESS_DONOR"
        return "HEALTHY"
    if on_hand > 0:
        return "EXCESS_DONOR"
    return "HEALTHY"


# ---------------------------------------------------------------------------
# Deterministic Demo Warehouse Network Generator
# ---------------------------------------------------------------------------


def make_demo_warehouse_network(
    seed: int = 42,
    shop: str = "our shop",
) -> dict[str, Any]:
    """Build a deterministic 4-warehouse x 4-SKU demo network with inter-warehouse lanes.

    Warehouses:
      - `US-WEST-LA` (Los Angeles 3PL)   — 85–95d excess donor on hero SKUs
      - `US-CENTRAL-TX` (Dallas 3PL)     — 80–100d excess donor on hero SKUs
      - `US-EAST-NJ` (Newark 3PL)        — CRITICAL_STOCKOUT (<5d DOC) on Tote & Hoodie
      - `FBA-ONT8` (Amazon FBA ONT8)     — CRITICAL_STOCKOUT (<5d DOC) on Tote & Coffee

    SKUs:
      - `SKU-TOTE-BLK`, `SKU-MUG-CER`, `SKU-COFFEE-12OZ`, `SKU-HOODIE-M`

    Under default parameters (`service_level=0.95`, `target_cover_days=30`,
    `min_donor_cover_days=35`), greedy minimum-cost-per-unit routing recommends 5 strictly
    profitable transfer orders conserving 100% of units across all 4 SKUs.
    """
    resolved_shop = _clean_single_line(shop) or "our shop"
    rng = random.Random(seed)

    def _jit(base: int, delta: int, lo: int, hi: int) -> int:
        if seed == 42:
            return base
        return max(lo, min(hi, base + rng.randint(-delta, delta)))

    nodes: list[dict[str, Any]] = [
        # --- SKU-TOTE-BLK ($34.00 retail, $9.50 COGS, $24.50 margin) ---
        {
            "node_id": "US-WEST-LA",
            "region": "US-West",
            "sku": "SKU-TOTE-BLK",
            "sku_name": "Heavyweight Canvas Tote (Black)",
            "on_hand": _jit(720, 24, 730, 800),
            "daily_demand": 8.0,
            "daily_std_dev": 2.0,
            "lead_time_days": 7,
            "unit_price_usd": 34.00,
            "unit_cost_usd": 9.50,
            "citation": "[inv:1]",
        },
        {
            "node_id": "US-EAST-NJ",
            "region": "US-East",
            "sku": "SKU-TOTE-BLK",
            "sku_name": "Heavyweight Canvas Tote (Black)",
            "on_hand": _jit(36, 6, 18, 48),
            "daily_demand": 12.0,
            "daily_std_dev": 3.0,
            "lead_time_days": 9,
            "unit_price_usd": 34.00,
            "unit_cost_usd": 9.50,
            "citation": "[inv:2]",
        },
        {
            "node_id": "US-CENTRAL-TX",
            "region": "US-Central",
            "sku": "SKU-TOTE-BLK",
            "sku_name": "Heavyweight Canvas Tote (Black)",
            "on_hand": _jit(600, 24, 480, 650),
            "daily_demand": 6.0,
            "daily_std_dev": 1.5,
            "lead_time_days": 7,
            "unit_price_usd": 34.00,
            "unit_cost_usd": 9.50,
            "citation": "[inv:3]",
        },
        {
            "node_id": "FBA-ONT8",
            "region": "Amazon-FBA-West",
            "sku": "SKU-TOTE-BLK",
            "sku_name": "Heavyweight Canvas Tote (Black)",
            "on_hand": _jit(40, 8, 20, 60),
            "daily_demand": 16.0,
            "daily_std_dev": 4.0,
            "lead_time_days": 7,
            "unit_price_usd": 34.00,
            "unit_cost_usd": 9.50,
            "citation": "[inv:4]",
        },
        # --- SKU-MUG-CER ($24.00 retail, $6.00 COGS, $18.00 margin — balanced across network) ---
        {
            "node_id": "US-WEST-LA",
            "region": "US-West",
            "sku": "SKU-MUG-CER",
            "sku_name": "Artisan Ceramic Mug (12oz)",
            "on_hand": _jit(240, 12, 190, 265),
            "daily_demand": 8.0,
            "daily_std_dev": 2.0,
            "lead_time_days": 7,
            "unit_price_usd": 24.00,
            "unit_cost_usd": 6.00,
            "citation": "[inv:5]",
        },
        {
            "node_id": "US-EAST-NJ",
            "region": "US-East",
            "sku": "SKU-MUG-CER",
            "sku_name": "Artisan Ceramic Mug (12oz)",
            "on_hand": _jit(180, 10, 140, 200),
            "daily_demand": 6.0,
            "daily_std_dev": 1.5,
            "lead_time_days": 7,
            "unit_price_usd": 24.00,
            "unit_cost_usd": 6.00,
            "citation": "[inv:6]",
        },
        {
            "node_id": "US-CENTRAL-TX",
            "region": "US-Central",
            "sku": "SKU-MUG-CER",
            "sku_name": "Artisan Ceramic Mug (12oz)",
            "on_hand": _jit(150, 8, 120, 170),
            "daily_demand": 5.0,
            "daily_std_dev": 1.2,
            "lead_time_days": 7,
            "unit_price_usd": 24.00,
            "unit_cost_usd": 6.00,
            "citation": "[inv:7]",
        },
        {
            "node_id": "FBA-ONT8",
            "region": "Amazon-FBA-West",
            "sku": "SKU-MUG-CER",
            "sku_name": "Artisan Ceramic Mug (12oz)",
            "on_hand": _jit(310, 15, 250, 340),
            "daily_demand": 10.0,
            "daily_std_dev": 2.5,
            "lead_time_days": 7,
            "unit_price_usd": 24.00,
            "unit_cost_usd": 6.00,
            "citation": "[inv:8]",
        },
        # --- SKU-COFFEE-12OZ ($22.00 retail, $7.50 COGS, $14.50 margin) ---
        {
            "node_id": "US-WEST-LA",
            "region": "US-West",
            "sku": "SKU-COFFEE-12OZ",
            "sku_name": "Single-Origin Roast Coffee (12oz)",
            "on_hand": _jit(700, 24, 620, 840),
            "daily_demand": 8.0,
            "daily_std_dev": 2.0,
            "lead_time_days": 7,
            "unit_price_usd": 22.00,
            "unit_cost_usd": 7.50,
            "citation": "[inv:9]",
        },
        {
            "node_id": "US-EAST-NJ",
            "region": "US-East",
            "sku": "SKU-COFFEE-12OZ",
            "sku_name": "Single-Origin Roast Coffee (12oz)",
            "on_hand": _jit(220, 12, 180, 260),
            "daily_demand": 8.0,
            "daily_std_dev": 2.0,
            "lead_time_days": 7,
            "unit_price_usd": 22.00,
            "unit_cost_usd": 7.50,
            "citation": "[inv:10]",
        },
        {
            "node_id": "US-CENTRAL-TX",
            "region": "US-Central",
            "sku": "SKU-COFFEE-12OZ",
            "sku_name": "Single-Origin Roast Coffee (12oz)",
            "on_hand": _jit(210, 10, 175, 220),
            "daily_demand": 6.5,
            "daily_std_dev": 1.5,
            "lead_time_days": 7,
            "unit_price_usd": 22.00,
            "unit_cost_usd": 7.50,
            "citation": "[inv:11]",
        },
        {
            "node_id": "FBA-ONT8",
            "region": "Amazon-FBA-West",
            "sku": "SKU-COFFEE-12OZ",
            "sku_name": "Single-Origin Roast Coffee (12oz)",
            "on_hand": _jit(52, 8, 28, 64),
            "daily_demand": 14.0,
            "daily_std_dev": 3.5,
            "lead_time_days": 7,
            "unit_price_usd": 22.00,
            "unit_cost_usd": 7.50,
            "citation": "[inv:12]",
        },
        # --- SKU-HOODIE-M ($68.00 retail, $21.00 COGS, $47.00 margin — multi-donor split) ---
        {
            "node_id": "US-WEST-LA",
            "region": "US-West",
            "sku": "SKU-HOODIE-M",
            "sku_name": "Organic Fleece Pullover Hoodie (M)",
            "on_hand": _jit(360, 18, 280, 420),
            "daily_demand": 4.0,
            "daily_std_dev": 1.2,
            "lead_time_days": 7,
            "unit_price_usd": 68.00,
            "unit_cost_usd": 21.00,
            "citation": "[inv:13]",
        },
        {
            "node_id": "US-EAST-NJ",
            "region": "US-East",
            "sku": "SKU-HOODIE-M",
            "sku_name": "Organic Fleece Pullover Hoodie (M)",
            "on_hand": _jit(22, 4, 12, 32),
            "daily_demand": 8.0,
            "daily_std_dev": 2.5,
            "lead_time_days": 9,
            "unit_price_usd": 68.00,
            "unit_cost_usd": 21.00,
            "citation": "[inv:14]",
        },
        {
            "node_id": "US-CENTRAL-TX",
            "region": "US-Central",
            "sku": "SKU-HOODIE-M",
            "sku_name": "Organic Fleece Pullover Hoodie (M)",
            "on_hand": _jit(320, 12, 270, 340),
            "daily_demand": 4.0,
            "daily_std_dev": 1.0,
            "lead_time_days": 7,
            "unit_price_usd": 68.00,
            "unit_cost_usd": 21.00,
            "citation": "[inv:15]",
        },
        {
            "node_id": "FBA-ONT8",
            "region": "Amazon-FBA-West",
            "sku": "SKU-HOODIE-M",
            "sku_name": "Organic Fleece Pullover Hoodie (M)",
            "on_hand": _jit(190, 10, 150, 205),
            "daily_demand": 6.0,
            "daily_std_dev": 1.5,
            "lead_time_days": 7,
            "unit_price_usd": 68.00,
            "unit_cost_usd": 21.00,
            "citation": "[inv:16]",
        },
    ]

    lanes: list[dict[str, Any]] = [
        {"from_node": "US-WEST-LA", "to_node": "FBA-ONT8", "unit_transfer_cost_usd": 0.95, "transit_days": 1},
        {"from_node": "FBA-ONT8", "to_node": "US-WEST-LA", "unit_transfer_cost_usd": 1.15, "transit_days": 2},
        {"from_node": "US-CENTRAL-TX", "to_node": "US-EAST-NJ", "unit_transfer_cost_usd": 1.65, "transit_days": 3},
        {"from_node": "US-EAST-NJ", "to_node": "US-CENTRAL-TX", "unit_transfer_cost_usd": 1.75, "transit_days": 3},
        {"from_node": "US-CENTRAL-TX", "to_node": "FBA-ONT8", "unit_transfer_cost_usd": 1.85, "transit_days": 3},
        {"from_node": "FBA-ONT8", "to_node": "US-CENTRAL-TX", "unit_transfer_cost_usd": 1.95, "transit_days": 4},
        {"from_node": "US-WEST-LA", "to_node": "US-CENTRAL-TX", "unit_transfer_cost_usd": 1.90, "transit_days": 3},
        {"from_node": "US-CENTRAL-TX", "to_node": "US-WEST-LA", "unit_transfer_cost_usd": 1.90, "transit_days": 3},
        {"from_node": "US-WEST-LA", "to_node": "US-EAST-NJ", "unit_transfer_cost_usd": 2.60, "transit_days": 5},
        {"from_node": "US-EAST-NJ", "to_node": "US-WEST-LA", "unit_transfer_cost_usd": 2.65, "transit_days": 5},
        {"from_node": "FBA-ONT8", "to_node": "US-EAST-NJ", "unit_transfer_cost_usd": 2.80, "transit_days": 5},
        {"from_node": "US-EAST-NJ", "to_node": "FBA-ONT8", "unit_transfer_cost_usd": 2.85, "transit_days": 5},
    ]

    return {
        "shop": resolved_shop,
        "nodes": nodes,
        "lanes": lanes,
    }


# ---------------------------------------------------------------------------
# Input Parsing & Normalization
# ---------------------------------------------------------------------------


def _extract_network_inputs(
    network_data: dict[str, Any] | list[dict[str, Any]],
) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    """Validate container shapes and extract `(inferred_shop, raw_nodes, raw_lanes)`."""
    if isinstance(network_data, dict):
        inferred_shop = _clean_single_line(network_data.get("shop") or "")
        raw_nodes_obj = network_data.get("nodes")
        if raw_nodes_obj is None and "cells" in network_data:
            raw_nodes_obj = network_data.get("cells")
        if raw_nodes_obj is None:
            raw_nodes: list[dict[str, Any]] = []
        elif isinstance(raw_nodes_obj, (list, tuple)):
            raw_nodes = list(raw_nodes_obj)
        else:
            raise ValueError(
                f"network_data['nodes'] must be a list of dicts, got {type(raw_nodes_obj).__name__}"
            )

        raw_lanes_obj = network_data.get("lanes")
        if raw_lanes_obj is None:
            raw_lanes: list[dict[str, Any]] = []
        elif isinstance(raw_lanes_obj, (list, tuple)):
            raw_lanes = list(raw_lanes_obj)
        else:
            raise ValueError(
                f"network_data['lanes'] must be a list of dicts, got {type(raw_lanes_obj).__name__}"
            )
        return inferred_shop, raw_nodes, raw_lanes

    if isinstance(network_data, (list, tuple)):
        rows = list(network_data)
        inferred_shop = (
            _clean_single_line(rows[0].get("shop") or "")
            if rows and isinstance(rows[0], dict)
            else ""
        )
        return inferred_shop, rows, []

    raise ValueError(
        "network_data must be a dict with 'nodes'/'lanes' or a list of node-SKU dicts, "
        f"got {type(network_data).__name__}"
    )


def _parse_lanes(
    raw_lanes: list[dict[str, Any]],
) -> dict[tuple[str, str], dict[str, Any]]:
    """Parse shipping lanes into a deterministic lookup keyed by `(from_node, to_node)`."""
    lane_map: dict[tuple[str, str], dict[str, Any]] = {}
    for idx, raw in enumerate(raw_lanes):
        if not isinstance(raw, dict):
            raise ValueError(f"lanes[{idx}] must be a dict, got {type(raw).__name__}")

        from_node = _clean_single_line(raw.get("from_node") or "")
        to_node = _clean_single_line(raw.get("to_node") or "")
        if not from_node:
            raise ValueError(f"lanes[{idx}].from_node must be a non-empty string")
        if not to_node:
            raise ValueError(f"lanes[{idx}].to_node must be a non-empty string")

        if "unit_transfer_cost_usd" in raw:
            cost_dec = _parse_nonneg_decimal(
                raw.get("unit_transfer_cost_usd"), f"lanes[{idx}].unit_transfer_cost_usd"
            )
            cost_cents = _to_cents(cost_dec)
        elif "unit_transfer_cost_cents" in raw:
            cost_cents = _parse_nonneg_int(
                raw.get("unit_transfer_cost_cents"), f"lanes[{idx}].unit_transfer_cost_cents"
            )
        else:
            raise ValueError(
                f"lanes[{idx}] must specify 'unit_transfer_cost_usd' or 'unit_transfer_cost_cents'"
            )

        transit_days: int | float | None = None
        if "transit_days" in raw and raw["transit_days"] is not None:
            td_dec = _parse_nonneg_decimal(raw["transit_days"], f"lanes[{idx}].transit_days")
            transit_days = int(td_dec) if td_dec == td_dec.to_integral_value() else float(td_dec)

        key = (from_node, to_node)
        candidate = {
            "from_node": from_node,
            "to_node": to_node,
            "unit_transfer_cost_cents": cost_cents,
            "transit_days": transit_days,
        }
        existing = lane_map.get(key)
        if existing is None:
            lane_map[key] = candidate
        else:
            cand_td = transit_days if transit_days is not None else float("inf")
            exist_td = existing["transit_days"] if existing["transit_days"] is not None else float("inf")
            if (cost_cents, cand_td) < (int(existing["unit_transfer_cost_cents"]), exist_td):
                lane_map[key] = candidate

    return lane_map


# ---------------------------------------------------------------------------
# Public API: plan_warehouse_rebalance
# ---------------------------------------------------------------------------


def plan_warehouse_rebalance(
    network_data: dict[str, Any] | list[dict[str, Any]],
    *,
    service_level: float = 0.95,
    target_cover_days: int = 30,
    min_donor_cover_days: int = 35,
    default_lane_cost_usd: float = 2.50,
    shop: str = "our shop",
) -> dict[str, Any]:
    """Compute statistical safety stock, ROP, and greedy ROI-positive inter-warehouse transfers.

    Accepts either `{"nodes": [...], "lanes": [...]}` or a flat `list[dict]` of node-SKU
    inventory cells. Never mutates any caller inputs. Asserts exact unit conservation per
    SKU and exact integer-cent financial conservation before returning.
    """
    # 1. Strict parameter validation
    sl_dec, z_dec = _resolve_service_level_z(service_level)

    target_days = _parse_strict_int(target_cover_days, "target_cover_days")
    if target_days < 1:
        raise ValueError(f"target_cover_days must be >= 1, got {target_cover_days!r}")

    donor_days = _parse_strict_int(min_donor_cover_days, "min_donor_cover_days")
    if donor_days < target_days:
        raise ValueError(
            f"min_donor_cover_days ({donor_days}) must be >= target_cover_days ({target_days})"
        )

    default_lane_cost_dec = _parse_nonneg_decimal(default_lane_cost_usd, "default_lane_cost_usd")
    default_lane_cost_cents = _to_cents(default_lane_cost_dec)

    inferred_shop, raw_nodes, raw_lanes = _extract_network_inputs(network_data)

    clean_shop_arg = _clean_single_line(shop)
    if clean_shop_arg and clean_shop_arg != "our shop":
        resolved_shop = clean_shop_arg
    elif inferred_shop:
        resolved_shop = inferred_shop
    else:
        resolved_shop = clean_shop_arg or "our shop"

    lane_map = _parse_lanes(raw_lanes)

    # 2. Handle empty network gracefully (`NO_DATA`)
    if not raw_nodes:
        return {
            "schema_version": REBALANCE_SCHEMA_VERSION,
            "shop": resolved_shop,
            "service_level": float(sl_dec),
            "z_score": float(z_dec),
            "target_cover_days": target_days,
            "min_donor_cover_days": donor_days,
            "default_lane_cost_cents": default_lane_cost_cents,
            "default_lane_cost_usd": _cents_to_usd(default_lane_cost_cents),
            "node_count": 0,
            "sku_count": 0,
            "cell_count": 0,
            "critical_stockout_count": 0,
            "reorder_needed_count": 0,
            "healthy_count": 0,
            "excess_donor_count": 0,
            "after_critical_stockout_count": 0,
            "transfer_count": 0,
            "total_units_transferred": 0,
            "total_transfer_cost_cents": 0,
            "total_transfer_cost_usd": 0.0,
            "total_avoided_profit_cents": 0,
            "total_avoided_profit_usd": 0.0,
            "total_net_roi_cents": 0,
            "total_net_roi_usd": 0.0,
            "blended_roi_multiple": None,
            "rejected_unprofitable_lanes_count": 0,
            "unit_conservation_verified": True,
            "financial_conservation_verified": True,
            "transfer_orders": [],
            "cells": [],
            "node_summaries": [],
            "sku_conservation": [],
            "uncovered_deficit_units": 0,
            "status": "NO_DATA",
            "summary": f"No warehouse inventory cells provided for {resolved_shop} — nothing to rebalance.",
            "deterministic": True,
            "offline": True,
            "free": True,
        }

    # 3. Parse, validate, and compute statistical safety stock & ROP for every (node, sku) cell
    target_days_dec = Decimal(target_days)
    donor_days_dec = Decimal(donor_days)

    parsed_cells: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str]] = set()

    for idx, raw in enumerate(raw_nodes):
        if not isinstance(raw, dict):
            raise ValueError(f"nodes[{idx}] must be a dict, got {type(raw).__name__}")

        node_id = _clean_single_line(raw.get("node_id") or "")
        if not node_id:
            raise ValueError(f"nodes[{idx}].node_id must be a non-empty string")

        sku = _clean_single_line(raw.get("sku") or "")
        if not sku:
            raise ValueError(f"nodes[{idx}].sku must be a non-empty string")

        cell_key = (node_id, sku)
        if cell_key in seen_keys:
            raise ValueError(f"Duplicate (node_id, sku) inventory cell: ({node_id!r}, {sku!r})")
        seen_keys.add(cell_key)

        region = _clean_single_line(raw.get("region") or "")
        sku_name = _clean_single_line(raw.get("sku_name") or raw.get("product") or sku) or sku

        on_hand = _parse_nonneg_int(raw.get("on_hand"), f"nodes[{idx}].on_hand")
        daily_demand_dec = _parse_nonneg_decimal(raw.get("daily_demand"), f"nodes[{idx}].daily_demand")

        if "daily_std_dev" in raw:
            daily_std_dev_dec = _parse_nonneg_decimal(
                raw.get("daily_std_dev"), f"nodes[{idx}].daily_std_dev"
            )
        else:
            daily_std_dev_dec = _ZERO

        if "lead_time_days" in raw:
            lead_time_dec = _parse_nonneg_decimal(
                raw.get("lead_time_days"), f"nodes[{idx}].lead_time_days"
            )
        else:
            lead_time_dec = _ZERO

        if "unit_price_usd" in raw:
            unit_price_cents = _to_cents(
                _parse_nonneg_decimal(raw.get("unit_price_usd"), f"nodes[{idx}].unit_price_usd")
            )
        elif "unit_price_cents" in raw:
            unit_price_cents = _parse_nonneg_int(
                raw.get("unit_price_cents"), f"nodes[{idx}].unit_price_cents"
            )
        else:
            unit_price_cents = 0

        if "unit_cost_usd" in raw:
            unit_cost_cents = _to_cents(
                _parse_nonneg_decimal(raw.get("unit_cost_usd"), f"nodes[{idx}].unit_cost_usd")
            )
        elif "unit_cost_cents" in raw:
            unit_cost_cents = _parse_nonneg_int(
                raw.get("unit_cost_cents"), f"nodes[{idx}].unit_cost_cents"
            )
        else:
            unit_cost_cents = 0

        raw_cite = _clean_single_line(raw.get("citation") or "")
        citation = raw_cite if raw_cite else f"[inv:{idx + 1}]"

        # Exact Decimal statistical safety stock & reorder point
        lead_time_sqrt = lead_time_dec.sqrt() if lead_time_dec > _ZERO else _ZERO
        safety_stock = _ceil_int(z_dec * daily_std_dev_dec * lead_time_sqrt)
        lead_time_demand = _ceil_int(daily_demand_dec * lead_time_dec)
        reorder_point = lead_time_demand + safety_stock

        doc_dec: Decimal | None = (
            Decimal(on_hand) / daily_demand_dec if daily_demand_dec > _ZERO else None
        )
        days_of_cover: float | None = (
            _dec_to_float(doc_dec, _CENT) if doc_dec is not None else None
        )

        unit_margin_cents = max(0, unit_price_cents - unit_cost_cents)

        target_units = (
            max(reorder_point, _ceil_int(daily_demand_dec * target_days_dec))
            if daily_demand_dec > _ZERO
            else 0
        )
        donor_floor = (
            _ceil_int(daily_demand_dec * donor_days_dec) if daily_demand_dec > _ZERO else 0
        )

        status = _classify_cell_status(
            on_hand=on_hand,
            daily_demand_dec=daily_demand_dec,
            lead_time_dec=lead_time_dec,
            safety_stock=safety_stock,
            reorder_point=reorder_point,
            donor_floor=donor_floor,
        )

        deficit = max(0, target_units - on_hand) if status in _DEFICIT_STATUSES else 0
        surplus = max(0, on_hand - donor_floor) if status == "EXCESS_DONOR" else 0

        lead_time_out: int | float = (
            int(lead_time_dec) if lead_time_dec == lead_time_dec.to_integral_value() else float(lead_time_dec)
        )

        parsed_cells.append(
            {
                "key": cell_key,
                "node_id": node_id,
                "region": region,
                "sku": sku,
                "sku_name": sku_name,
                "on_hand": on_hand,
                "daily_demand_dec": daily_demand_dec,
                "daily_demand": _dec_to_float(daily_demand_dec, _CENT),
                "daily_std_dev": _dec_to_float(daily_std_dev_dec, _CENT),
                "lead_time_dec": lead_time_dec,
                "lead_time_days": lead_time_out,
                "safety_stock": safety_stock,
                "reorder_point": reorder_point,
                "doc_dec": doc_dec,
                "days_of_cover": days_of_cover,
                "unit_price_cents": unit_price_cents,
                "unit_price_usd": _cents_to_usd(unit_price_cents),
                "unit_cost_cents": unit_cost_cents,
                "unit_cost_usd": _cents_to_usd(unit_cost_cents),
                "unit_margin_cents": unit_margin_cents,
                "unit_margin_usd": _cents_to_usd(unit_margin_cents),
                "target_units": target_units,
                "donor_floor": donor_floor,
                "deficit": deficit,
                "surplus": surplus,
                "status": status,
                "citation": citation,
            }
        )

    # 4. Deterministic greedy minimum-cost-per-unit transfer matching with ROI gate
    remaining_surplus: dict[tuple[str, str], int] = {
        c["key"]: int(c["surplus"]) for c in parsed_cells if int(c["surplus"]) > 0
    }
    remaining_deficit_by_key: dict[tuple[str, str], int] = {
        c["key"]: int(c["deficit"]) for c in parsed_cells
    }
    units_in_by_key: dict[tuple[str, str], int] = {c["key"]: 0 for c in parsed_cells}
    units_out_by_key: dict[tuple[str, str], int] = {c["key"]: 0 for c in parsed_cells}

    donors_by_sku: dict[str, list[dict[str, Any]]] = {}
    for c in parsed_cells:
        if int(c["surplus"]) > 0:
            donors_by_sku.setdefault(str(c["sku"]), []).append(c)

    deficit_cells = [
        c
        for c in parsed_cells
        if c["status"] in _DEFICIT_STATUSES and int(c["deficit"]) > 0
    ]
    deficit_cells.sort(
        key=lambda c: (
            _CELL_STATUS_PRIORITY[str(c["status"])],
            c["doc_dec"] if c["doc_dec"] is not None else _ZERO,
            str(c["sku"]),
            str(c["node_id"]),
        )
    )

    transfer_orders: list[dict[str, Any]] = []
    rejected_unprofitable_lanes_count = 0

    for dest in deficit_cells:
        dest_key: tuple[str, str] = dest["key"]
        dest_node = str(dest["node_id"])
        dest_sku = str(dest["sku"])
        dest_margin_cents = int(dest["unit_margin_cents"])
        rem_def = remaining_deficit_by_key[dest_key]

        candidates = [
            donor
            for donor in donors_by_sku.get(dest_sku, [])
            if str(donor["node_id"]) != dest_node and remaining_surplus.get(donor["key"], 0) > 0
        ]

        # Resolve lane cost per candidate and sort by (cost asc, surplus desc, from_node asc)
        scored_candidates: list[tuple[int, int, str, dict[str, Any], int | float | None, str]] = []
        for donor in candidates:
            from_node = str(donor["node_id"])
            donor_surp = remaining_surplus[donor["key"]]
            lane = lane_map.get((from_node, dest_node))
            if lane is not None:
                lane_cost_cents = int(lane["unit_transfer_cost_cents"])
                transit_days = lane["transit_days"]
                lane_source = "explicit"
            else:
                lane_cost_cents = default_lane_cost_cents
                transit_days = None
                lane_source = "default"
            scored_candidates.append(
                (lane_cost_cents, -donor_surp, from_node, donor, transit_days, lane_source)
            )

        scored_candidates.sort(key=lambda item: (item[0], item[1], item[2]))

        for lane_cost_cents, _neg_surp, from_node, donor, transit_days, lane_source in scored_candidates:
            if rem_def <= 0:
                break
            donor_key: tuple[str, str] = donor["key"]
            avail_surplus = remaining_surplus.get(donor_key, 0)
            if avail_surplus <= 0:
                continue

            # Strict positive-ROI gate: avoided profit per unit must strictly exceed transfer cost
            if dest_margin_cents <= lane_cost_cents:
                rejected_unprofitable_lanes_count += 1
                continue

            qty = min(rem_def, avail_surplus)
            if qty <= 0:
                continue

            transfer_cost_cents = qty * lane_cost_cents
            avoided_profit_cents = qty * dest_margin_cents
            net_roi_cents = avoided_profit_cents - transfer_cost_cents
            roi_multiple: float | None = (
                _dec_to_float(Decimal(avoided_profit_cents) / Decimal(transfer_cost_cents), _CENT)
                if transfer_cost_cents > 0
                else None
            )

            rem_def -= qty
            remaining_surplus[donor_key] = avail_surplus - qty
            units_out_by_key[donor_key] += qty
            units_in_by_key[dest_key] += qty

            transfer_orders.append(
                {
                    "transfer_id": f"XFER-{len(transfer_orders) + 1:03d}",
                    "sku": dest_sku,
                    "sku_name": str(dest["sku_name"]),
                    "from_node": from_node,
                    "from_region": str(donor["region"]),
                    "to_node": dest_node,
                    "to_region": str(dest["region"]),
                    "to_status": str(dest["status"]),
                    "qty": qty,
                    "unit_transfer_cost_cents": lane_cost_cents,
                    "unit_transfer_cost_usd": _cents_to_usd(lane_cost_cents),
                    "unit_margin_cents": dest_margin_cents,
                    "unit_margin_usd": _cents_to_usd(dest_margin_cents),
                    "transfer_cost_cents": transfer_cost_cents,
                    "transfer_cost_usd": _cents_to_usd(transfer_cost_cents),
                    "avoided_stockout_profit_cents": avoided_profit_cents,
                    "avoided_stockout_profit_usd": _cents_to_usd(avoided_profit_cents),
                    "net_roi_cents": net_roi_cents,
                    "net_roi_usd": _cents_to_usd(net_roi_cents),
                    "roi_multiple": roi_multiple,
                    "transit_days": transit_days,
                    "lane_source": lane_source,
                    "from_citation": str(donor["citation"]),
                    "to_citation": str(dest["citation"]),
                }
            )

        remaining_deficit_by_key[dest_key] = rem_def

    # 5. Materialize post-transfer cell state
    emitted_cells: list[dict[str, Any]] = []
    for c in parsed_cells:
        key = c["key"]
        units_in = units_in_by_key[key]
        units_out = units_out_by_key[key]
        after_on_hand = int(c["on_hand"]) + units_in - units_out
        if after_on_hand < 0:
            raise AssertionError(f"Negative post-transfer inventory for {key}: {after_on_hand}")

        cell_demand_dec: Decimal = c["daily_demand_dec"]
        after_doc_dec: Decimal | None = (
            Decimal(after_on_hand) / cell_demand_dec if cell_demand_dec > _ZERO else None
        )
        after_days_of_cover: float | None = (
            _dec_to_float(after_doc_dec, _CENT) if after_doc_dec is not None else None
        )
        after_status = _classify_cell_status(
            on_hand=after_on_hand,
            daily_demand_dec=cell_demand_dec,
            lead_time_dec=c["lead_time_dec"],
            safety_stock=int(c["safety_stock"]),
            reorder_point=int(c["reorder_point"]),
            donor_floor=int(c["donor_floor"]),
        )

        emitted_cells.append(
            {
                "node_id": c["node_id"],
                "region": c["region"],
                "sku": c["sku"],
                "sku_name": c["sku_name"],
                "on_hand": int(c["on_hand"]),
                "after_on_hand": after_on_hand,
                "units_in": units_in,
                "units_out": units_out,
                "daily_demand": c["daily_demand"],
                "daily_std_dev": c["daily_std_dev"],
                "lead_time_days": c["lead_time_days"],
                "safety_stock": int(c["safety_stock"]),
                "reorder_point": int(c["reorder_point"]),
                "days_of_cover": c["days_of_cover"],
                "after_days_of_cover": after_days_of_cover,
                "unit_price_cents": int(c["unit_price_cents"]),
                "unit_price_usd": c["unit_price_usd"],
                "unit_cost_cents": int(c["unit_cost_cents"]),
                "unit_cost_usd": c["unit_cost_usd"],
                "unit_margin_cents": int(c["unit_margin_cents"]),
                "unit_margin_usd": c["unit_margin_usd"],
                "target_units": int(c["target_units"]),
                "donor_floor": int(c["donor_floor"]),
                "deficit": int(c["deficit"]),
                "surplus": int(c["surplus"]),
                "uncovered_deficit_units": remaining_deficit_by_key[key],
                "status": c["status"],
                "after_status": after_status,
                "citation": c["citation"],
                "_doc_sort": (0, c["doc_dec"]) if c["doc_dec"] is not None else (1, _ZERO),
            }
        )

    emitted_cells.sort(
        key=lambda row: (
            _CELL_STATUS_PRIORITY[str(row["status"])],
            row["_doc_sort"],
            str(row["sku"]),
            str(row["node_id"]),
        )
    )
    for row in emitted_cells:
        row.pop("_doc_sort", None)

    # 6. Per-node summaries & per-SKU exact unit conservation audit
    node_ids = sorted({str(c["node_id"]) for c in emitted_cells})
    sku_ids = sorted({str(c["sku"]) for c in emitted_cells})

    node_summaries: list[dict[str, Any]] = []
    for nid in node_ids:
        ncells = [c for c in emitted_cells if c["node_id"] == nid]
        region = str(ncells[0]["region"]) if ncells else ""
        before_u = sum(int(c["on_hand"]) for c in ncells)
        after_u = sum(int(c["after_on_hand"]) for c in ncells)
        in_u = sum(int(c["units_in"]) for c in ncells)
        out_u = sum(int(c["units_out"]) for c in ncells)
        node_transfer_cost_cents = sum(
            int(t["transfer_cost_cents"]) for t in transfer_orders if t["to_node"] == nid
        )
        node_avoided_profit_cents = sum(
            int(t["avoided_stockout_profit_cents"]) for t in transfer_orders if t["to_node"] == nid
        )
        node_summaries.append(
            {
                "node_id": nid,
                "region": region,
                "sku_count": len(ncells),
                "before_units": before_u,
                "after_units": after_u,
                "units_in": in_u,
                "units_out": out_u,
                "net_unit_change": after_u - before_u,
                "critical_stockout_count": sum(1 for c in ncells if c["status"] == "CRITICAL_STOCKOUT"),
                "reorder_needed_count": sum(1 for c in ncells if c["status"] == "REORDER_NEEDED"),
                "healthy_count": sum(1 for c in ncells if c["status"] == "HEALTHY"),
                "excess_donor_count": sum(1 for c in ncells if c["status"] == "EXCESS_DONOR"),
                "after_critical_stockout_count": sum(
                    1 for c in ncells if c["after_status"] == "CRITICAL_STOCKOUT"
                ),
                "uncovered_deficit_units": sum(int(c["uncovered_deficit_units"]) for c in ncells),
                "transfer_in_cost_cents": node_transfer_cost_cents,
                "transfer_in_cost_usd": _cents_to_usd(node_transfer_cost_cents),
                "avoided_profit_cents": node_avoided_profit_cents,
                "avoided_profit_usd": _cents_to_usd(node_avoided_profit_cents),
            }
        )

    sku_conservation: list[dict[str, Any]] = []
    for sid in sku_ids:
        scells = [c for c in emitted_cells if c["sku"] == sid]
        sku_name = str(scells[0]["sku_name"]) if scells else sid
        before_total = sum(int(c["on_hand"]) for c in scells)
        after_total = sum(int(c["after_on_hand"]) for c in scells)
        sku_units_in = sum(int(c["units_in"]) for c in scells)
        sku_units_out = sum(int(c["units_out"]) for c in scells)
        sku_transferred = sum(int(t["qty"]) for t in transfer_orders if t["sku"] == sid)
        delta_units = after_total - before_total
        conserved = (
            before_total == after_total
            and delta_units == 0
            and sku_units_in == sku_units_out == sku_transferred
        )
        sku_conservation.append(
            {
                "sku": sid,
                "sku_name": sku_name,
                "before_total_units": before_total,
                "after_total_units": after_total,
                "units_transferred": sku_transferred,
                "delta_units": delta_units,
                "conserved": conserved,
            }
        )

    # 7. Exact totals & mandatory conservation assertions before return
    total_units_transferred = sum(int(t["qty"]) for t in transfer_orders)
    total_transfer_cost_cents = sum(int(t["transfer_cost_cents"]) for t in transfer_orders)
    total_avoided_profit_cents = sum(int(t["avoided_stockout_profit_cents"]) for t in transfer_orders)
    total_net_roi_cents = total_avoided_profit_cents - total_transfer_cost_cents

    total_before_units = sum(int(c["on_hand"]) for c in emitted_cells)
    total_after_units = sum(int(c["after_on_hand"]) for c in emitted_cells)
    total_cell_units_in = sum(int(c["units_in"]) for c in emitted_cells)
    total_cell_units_out = sum(int(c["units_out"]) for c in emitted_cells)

    unit_conservation_verified = (
        all(bool(row["conserved"]) for row in sku_conservation)
        and total_before_units == total_after_units
        and total_cell_units_in == total_cell_units_out == total_units_transferred
        and sum(int(t["qty"]) for t in transfer_orders) == total_units_transferred
    )
    if not unit_conservation_verified:
        raise AssertionError("Unit conservation invariant violated during warehouse rebalancing")

    sum_transfer_cost_cents = sum(int(t["transfer_cost_cents"]) for t in transfer_orders)
    sum_avoided_profit_cents = sum(int(t["avoided_stockout_profit_cents"]) for t in transfer_orders)
    sum_net_roi_cents = sum(int(t["net_roi_cents"]) for t in transfer_orders)

    financial_conservation_verified = (
        sum_transfer_cost_cents == total_transfer_cost_cents
        and sum_avoided_profit_cents == total_avoided_profit_cents
        and sum_net_roi_cents == total_net_roi_cents
        and total_net_roi_cents == total_avoided_profit_cents - total_transfer_cost_cents
    )
    if not financial_conservation_verified:
        raise AssertionError("Financial conservation invariant violated during warehouse rebalancing")

    blended_roi_multiple: float | None = (
        _dec_to_float(Decimal(total_avoided_profit_cents) / Decimal(total_transfer_cost_cents), _CENT)
        if total_transfer_cost_cents > 0
        else None
    )

    critical_stockout_count = sum(1 for c in emitted_cells if c["status"] == "CRITICAL_STOCKOUT")
    reorder_needed_count = sum(1 for c in emitted_cells if c["status"] == "REORDER_NEEDED")
    healthy_count = sum(1 for c in emitted_cells if c["status"] == "HEALTHY")
    excess_donor_count = sum(1 for c in emitted_cells if c["status"] == "EXCESS_DONOR")
    after_critical_stockout_count = sum(
        1 for c in emitted_cells if c["after_status"] == "CRITICAL_STOCKOUT"
    )
    uncovered_deficit_units = sum(int(c["uncovered_deficit_units"]) for c in emitted_cells)
    transfer_count = len(transfer_orders)

    if transfer_count > 0:
        plan_status = "REBALANCE_RECOMMENDED"
    elif uncovered_deficit_units > 0 or critical_stockout_count > 0 or reorder_needed_count > 0:
        plan_status = "STOCKOUT_UNCOVERED"
    else:
        plan_status = "BALANCED"

    roi_tag = f", {blended_roi_multiple:.2f}x ROI" if blended_roi_multiple is not None else ""
    if plan_status == "REBALANCE_RECOMMENDED":
        uncovered_note = (
            f" · {uncovered_deficit_units:,} residual deficit unit(s) require supplier PO"
            if uncovered_deficit_units > 0
            else " · 0 uncovered deficit units"
        )
        summary = (
            f"{resolved_shop}: {len(node_ids)} warehouse(s), {len(sku_ids)} SKU(s) "
            f"({critical_stockout_count} critical stockout(s) -> {after_critical_stockout_count} post-plan) · "
            f"{transfer_count} transfer(s) moving {total_units_transferred:,} units for "
            f"{_fmt_usd(_cents_to_usd(total_transfer_cost_cents))} -> "
            f"{_fmt_usd(_cents_to_usd(total_avoided_profit_cents))} avoided profit "
            f"(net ROI {_fmt_usd(_cents_to_usd(total_net_roi_cents))}{roi_tag}){uncovered_note}"
        )
    elif plan_status == "STOCKOUT_UNCOVERED":
        summary = (
            f"{resolved_shop}: {len(node_ids)} warehouse(s), {len(sku_ids)} SKU(s) · "
            f"{critical_stockout_count} critical stockout(s), {reorder_needed_count} reorder alert(s), "
            f"{uncovered_deficit_units:,} uncovered deficit unit(s) with 0 profitable transfers "
            f"(expedite supplier PO)"
        )
    else:
        summary = (
            f"{resolved_shop}: {len(node_ids)} warehouse(s), {len(sku_ids)} SKU(s) are BALANCED "
            f"at {_fmt_pct(float(sl_dec) * 100.0)} service level (z={z_dec}) — 0 transfers needed."
        )

    return {
        "schema_version": REBALANCE_SCHEMA_VERSION,
        "shop": resolved_shop,
        "service_level": float(sl_dec),
        "z_score": float(z_dec),
        "target_cover_days": target_days,
        "min_donor_cover_days": donor_days,
        "default_lane_cost_cents": default_lane_cost_cents,
        "default_lane_cost_usd": _cents_to_usd(default_lane_cost_cents),
        "node_count": len(node_ids),
        "sku_count": len(sku_ids),
        "cell_count": len(emitted_cells),
        "critical_stockout_count": critical_stockout_count,
        "reorder_needed_count": reorder_needed_count,
        "healthy_count": healthy_count,
        "excess_donor_count": excess_donor_count,
        "after_critical_stockout_count": after_critical_stockout_count,
        "transfer_count": transfer_count,
        "total_units_transferred": total_units_transferred,
        "total_transfer_cost_cents": total_transfer_cost_cents,
        "total_transfer_cost_usd": _cents_to_usd(total_transfer_cost_cents),
        "total_avoided_profit_cents": total_avoided_profit_cents,
        "total_avoided_profit_usd": _cents_to_usd(total_avoided_profit_cents),
        "total_net_roi_cents": total_net_roi_cents,
        "total_net_roi_usd": _cents_to_usd(total_net_roi_cents),
        "blended_roi_multiple": blended_roi_multiple,
        "rejected_unprofitable_lanes_count": rejected_unprofitable_lanes_count,
        "unit_conservation_verified": unit_conservation_verified,
        "financial_conservation_verified": financial_conservation_verified,
        "transfer_orders": transfer_orders,
        "cells": emitted_cells,
        "node_summaries": node_summaries,
        "sku_conservation": sku_conservation,
        "uncovered_deficit_units": uncovered_deficit_units,
        "status": plan_status,
        "summary": summary,
        "deterministic": True,
        "offline": True,
        "free": True,
    }


# ---------------------------------------------------------------------------
# Terminal & Markdown Renderers
# ---------------------------------------------------------------------------


def render_rebalance_terminal(report: dict[str, Any]) -> str:
    """Render a crisp monospace terminal report for multi-warehouse inventory rebalancing."""
    rep = _as_dict(report)
    shop = _clean_single_line(rep.get("shop") or "our shop")
    schema = _clean_single_line(rep.get("schema_version") or REBALANCE_SCHEMA_VERSION)
    status = _clean_single_line(rep.get("status") or "NO_DATA")
    summary = _clean_single_line(rep.get("summary") or "")

    sl_pct = float(_to_decimal_safe(rep.get("service_level", 0.95), Decimal("0.95")) * _HUNDRED)
    z_score = float(_to_decimal_safe(rep.get("z_score", 1.65), Decimal("1.65")))
    target_d = int(rep.get("target_cover_days", 30) or 30)
    donor_d = int(rep.get("min_donor_cover_days", 35) or 35)

    node_count = int(rep.get("node_count", 0) or 0)
    sku_count = int(rep.get("sku_count", 0) or 0)
    cell_count = int(rep.get("cell_count", 0) or 0)
    crit_before = int(rep.get("critical_stockout_count", 0) or 0)
    crit_after = int(rep.get("after_critical_stockout_count", 0) or 0)
    donor_count = int(rep.get("excess_donor_count", 0) or 0)
    xfer_count = int(rep.get("transfer_count", 0) or 0)
    total_units = int(rep.get("total_units_transferred", 0) or 0)
    uncovered = int(rep.get("uncovered_deficit_units", 0) or 0)

    xfer_cost = rep.get("total_transfer_cost_usd", 0.0)
    avoided_profit = rep.get("total_avoided_profit_usd", 0.0)
    net_roi = rep.get("total_net_roi_usd", 0.0)
    blended_roi = rep.get("blended_roi_multiple")
    roi_str = f"{float(blended_roi):.2f}x" if blended_roi is not None else "n/a"

    unit_ok = bool(rep.get("unit_conservation_verified", False))
    fin_ok = bool(rep.get("financial_conservation_verified", False))

    transfers = [t for t in (rep.get("transfer_orders") or []) if isinstance(t, dict)]
    node_summaries = [n for n in (rep.get("node_summaries") or []) if isinstance(n, dict)]
    cells = [c for c in (rep.get("cells") or []) if isinstance(c, dict)]
    sku_cons = [s for s in (rep.get("sku_conservation") or []) if isinstance(s, dict)]

    bar = "=" * 106
    sep = "-" * 106
    lines: list[str] = [
        bar,
        f"OMNI-ONE MULTI-WAREHOUSE INVENTORY REBALANCER | {shop} | {schema}",
        summary or f"Status: {status} | {node_count} warehouse(s), {sku_count} SKU(s), {cell_count} cell(s)",
        bar,
        (
            f"  Status: {status} | Warehouses: {node_count} | SKUs: {sku_count} | Cells: {cell_count} | "
            f"Service Level: {_fmt_pct(sl_pct)} (z={z_score:.2f})"
        ),
        (
            f"  Policy: Target Cover {target_d}d | Donor Floor {donor_d}d | "
            f"Critical Stockouts: {crit_before} -> {crit_after} | Excess Donors: {donor_count} | "
            f"Uncovered Deficit: {uncovered:,} u"
        ),
        (
            f"  Transfers: {xfer_count} ({total_units:,} units) | Cost: {_fmt_usd(xfer_cost)} | "
            f"Avoided Profit: {_fmt_usd(avoided_profit)} | Net ROI: {_fmt_usd(net_roi)} ({roi_str})"
        ),
        (
            f"  Conservation Audit: Units={'VERIFIED (0 drift)' if unit_ok else 'UNVERIFIED'} | "
            f"Financials={'VERIFIED (0c drift)' if fin_ok else 'UNVERIFIED'}"
        ),
    ]

    lines.extend(["", "RECOMMENDED TRANSFER ORDERS", sep])
    if not transfers:
        lines.append("  No transfer orders recommended.")
    else:
        lines.append(
            f"  {'ID':<9} {'SKU':<16} {'From -> To':<28} {'Qty':>5} {'$/u':>7} "
            f"{'Cost':>10} {'Profit':>11} {'Net ROI':>11} {'ROI':>7}"
        )
        lines.append(sep)
        for t in transfers:
            tid = _clean_single_line(t.get("transfer_id") or "")[:9]
            sku = _clean_single_line(t.get("sku") or "")[:16]
            route = f"{_clean_single_line(t.get('from_node') or '')} -> {_clean_single_line(t.get('to_node') or '')}"[:28]
            qty = int(t.get("qty", 0) or 0)
            unit_c = _fmt_usd(t.get("unit_transfer_cost_usd", 0.0))
            cost_s = _fmt_usd(t.get("transfer_cost_usd", 0.0))
            prof_s = _fmt_usd(t.get("avoided_stockout_profit_usd", 0.0))
            net_s = _fmt_usd(t.get("net_roi_usd", 0.0))
            rm = t.get("roi_multiple")
            rm_s = f"{float(rm):.2f}x" if rm is not None else "n/a"
            lines.append(
                f"  {tid:<9} {sku:<16} {route:<28} {qty:>5,} {unit_c:>7} "
                f"{cost_s:>10} {prof_s:>11} {net_s:>11} {rm_s:>7}"
            )
            td = t.get("transit_days")
            td_s = f"{td}d" if td is not None else "n/a"
            from_c = _clean_single_line(t.get("from_citation") or "")
            to_c = _clean_single_line(t.get("to_citation") or "")
            lines.append(
                f"    Transit: {td_s} ({_clean_single_line(t.get('lane_source') or 'explicit')}) | "
                f"Evidence: {from_c} -> {to_c}"
            )

    lines.extend(["", "WAREHOUSE NODE SUMMARY", sep])
    if not node_summaries:
        lines.append("  No warehouse inventory cells provided.")
    else:
        lines.append(
            f"  {'Node':<15} {'Region':<16} {'SKUs':>4} {'Before':>8} {'In':>7} {'Out':>7} "
            f"{'After':>8} {'Crit':>5} {'Donor':>5} {'Uncov':>7}"
        )
        lines.append(sep)
        for ns in node_summaries:
            nid = _clean_single_line(ns.get("node_id") or "")[:15]
            reg = _clean_single_line(ns.get("region") or "-")[:16]
            lines.append(
                f"  {nid:<15} {reg:<16} {int(ns.get('sku_count', 0) or 0):>4} "
                f"{int(ns.get('before_units', 0) or 0):>8,} "
                f"{int(ns.get('units_in', 0) or 0):>7,} "
                f"{int(ns.get('units_out', 0) or 0):>7,} "
                f"{int(ns.get('after_units', 0) or 0):>8,} "
                f"{int(ns.get('critical_stockout_count', 0) or 0):>5} "
                f"{int(ns.get('excess_donor_count', 0) or 0):>5} "
                f"{int(ns.get('uncovered_deficit_units', 0) or 0):>7,}"
            )

    lines.extend(["", "INVENTORY CELL DIAGNOSTICS (NODE x SKU)", sep])
    if not cells:
        lines.append("  No inventory cells to display.")
    else:
        lines.append(
            f"  {'Node':<14} {'SKU':<16} {'OnHnd':>6} {'After':>6} {'Dem/d':>6} "
            f"{'SS':>4} {'ROP':>5} {'DOC':>7} Status -> After"
        )
        lines.append(sep)
        for c in cells:
            nid = _clean_single_line(c.get("node_id") or "")[:14]
            sku = _clean_single_line(c.get("sku") or "")[:16]
            on_h = int(c.get("on_hand", 0) or 0)
            aft_h = int(c.get("after_on_hand", on_h) or 0)
            dem = float(_to_decimal_safe(c.get("daily_demand", 0.0)))
            ss = int(c.get("safety_stock", 0) or 0)
            rop = int(c.get("reorder_point", 0) or 0)
            doc_raw = c.get("days_of_cover")
            doc_s = f"{float(doc_raw):.1f}d" if doc_raw is not None else "inf"
            st_pair = f"{_clean_single_line(c.get('status') or '')} -> {_clean_single_line(c.get('after_status') or '')}"
            cite = _clean_single_line(c.get("citation") or "")
            lines.append(
                f"  {nid:<14} {sku:<16} {on_h:>6,} {aft_h:>6,} {dem:>6.1f} "
                f"{ss:>4} {rop:>5} {doc_s:>7} {st_pair}"
            )
            if cite:
                lines.append(f"    Evidence: {cite}")

    if sku_cons:
        lines.extend(["", "SKU UNIT CONSERVATION PROOF", sep])
        lines.append(
            f"  {'SKU':<18} {'Before Units':>14} {'Transferred':>14} {'After Units':>14} {'Drift':>8} {'Proof':>10}"
        )
        lines.append(sep)
        for sc in sku_cons:
            sku = _clean_single_line(sc.get("sku") or "")[:18]
            bef = int(sc.get("before_total_units", 0) or 0)
            xfr = int(sc.get("units_transferred", 0) or 0)
            aft = int(sc.get("after_total_units", 0) or 0)
            drf = int(sc.get("delta_units", 0) or 0)
            prf = "VERIFIED" if sc.get("conserved") else "FAILED"
            lines.append(f"  {sku:<18} {bef:>14,} {xfr:>14,} {aft:>14,} {drf:>8} {prf:>10}")

    lines.append(bar)
    return "\n".join(lines) + "\n"


def render_rebalance_markdown(report: dict[str, Any]) -> str:
    """Render a PR/Slack/digest-ready Markdown report for multi-warehouse inventory rebalancing."""
    rep = _as_dict(report)
    shop = _md_escape(rep.get("shop") or "our shop")
    schema = _md_escape(rep.get("schema_version") or REBALANCE_SCHEMA_VERSION)
    status = _md_escape(rep.get("status") or "NO_DATA")
    summary = _clean_single_line(rep.get("summary") or "")

    sl_pct = float(_to_decimal_safe(rep.get("service_level", 0.95), Decimal("0.95")) * _HUNDRED)
    z_score = float(_to_decimal_safe(rep.get("z_score", 1.65), Decimal("1.65")))
    target_d = int(rep.get("target_cover_days", 30) or 30)
    donor_d = int(rep.get("min_donor_cover_days", 35) or 35)

    node_count = int(rep.get("node_count", 0) or 0)
    sku_count = int(rep.get("sku_count", 0) or 0)
    cell_count = int(rep.get("cell_count", 0) or 0)
    crit_before = int(rep.get("critical_stockout_count", 0) or 0)
    crit_after = int(rep.get("after_critical_stockout_count", 0) or 0)
    donor_count = int(rep.get("excess_donor_count", 0) or 0)
    xfer_count = int(rep.get("transfer_count", 0) or 0)
    total_units = int(rep.get("total_units_transferred", 0) or 0)
    uncovered = int(rep.get("uncovered_deficit_units", 0) or 0)

    xfer_cost = rep.get("total_transfer_cost_usd", 0.0)
    avoided_profit = rep.get("total_avoided_profit_usd", 0.0)
    net_roi = rep.get("total_net_roi_usd", 0.0)
    blended_roi = rep.get("blended_roi_multiple")
    roi_str = f"`{float(blended_roi):.2f}x`" if blended_roi is not None else "`n/a`"

    unit_ok = bool(rep.get("unit_conservation_verified", False))
    fin_ok = bool(rep.get("financial_conservation_verified", False))

    transfers = [t for t in (rep.get("transfer_orders") or []) if isinstance(t, dict)]
    node_summaries = [n for n in (rep.get("node_summaries") or []) if isinstance(n, dict)]
    cells = [c for c in (rep.get("cells") or []) if isinstance(c, dict)]
    sku_cons = [s for s in (rep.get("sku_conservation") or []) if isinstance(s, dict)]

    lines: list[str] = [
        f"## Omni-One Multi-Warehouse Inventory Rebalancer: {shop}",
        "",
        f"> **{summary or f'Status {status} across {node_count} warehouse(s) and {sku_count} SKU(s).'}**",
        "",
        (
            f"- **Schema**: `{schema}` | **Status**: `{status}` | "
            f"**Network**: `{node_count}` warehouse(s), `{sku_count}` SKU(s), `{cell_count}` cell(s)"
        ),
        (
            f"- **Safety-Stock Policy**: Service Level `{_fmt_pct(sl_pct)}` (`z={z_score:.2f}`) | "
            f"Target Cover `{target_d}d` | Donor Floor `{donor_d}d`"
        ),
        (
            f"- **Risk & Transfers**: Critical Stockouts `{crit_before} -> {crit_after}` | "
            f"Excess Donors `{donor_count}` | Transfers `{xfer_count}` (`{total_units:,}` units) | "
            f"Uncovered Deficit `{uncovered:,}` units"
        ),
        (
            f"- **Rebalancing Economics**: Transfer Cost `{_fmt_usd(xfer_cost)}` | "
            f"Avoided Stockout Profit `{_fmt_usd(avoided_profit)}` | "
            f"**Net ROI `{_fmt_usd(net_roi)}`** (Blended ROI {roi_str})"
        ),
        (
            f"- **Conservation Proof**: Units `{'VERIFIED' if unit_ok else 'UNVERIFIED'}` | "
            f"Financials `{'VERIFIED' if fin_ok else 'UNVERIFIED'}`"
        ),
        "",
        "### Recommended Transfer Orders",
        "",
    ]

    if not transfers:
        lines.append("_No transfer orders recommended._")
    else:
        lines.extend(
            [
                (
                    "| Transfer | SKU | From | To | Qty | Cost/u | Transfer Cost | "
                    "Avoided Profit | Net ROI | ROI | Transit | Citations |"
                ),
                "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        for t in transfers:
            tid = _md_escape(t.get("transfer_id") or "")
            sku = _md_escape(t.get("sku") or "")
            frm = _md_escape(t.get("from_node") or "")
            to = _md_escape(t.get("to_node") or "")
            qty = int(t.get("qty", 0) or 0)
            uc = _fmt_usd(t.get("unit_transfer_cost_usd", 0.0))
            tc = _fmt_usd(t.get("transfer_cost_usd", 0.0))
            ap = _fmt_usd(t.get("avoided_stockout_profit_usd", 0.0))
            nr = _fmt_usd(t.get("net_roi_usd", 0.0))
            rm = t.get("roi_multiple")
            rm_s = f"{float(rm):.2f}x" if rm is not None else "n/a"
            td = t.get("transit_days")
            td_s = f"{td}d" if td is not None else "n/a"
            cites = f"`{_md_escape(t.get('from_citation') or '')}` -> `{_md_escape(t.get('to_citation') or '')}`"
            lines.append(
                f"| `{tid}` | `{sku}` | `{frm}` | `{to}` | {qty:,} | {uc} | {tc} | "
                f"{ap} | **{nr}** | `{rm_s}` | {td_s} | {cites} |"
            )

    lines.extend(["", "### Warehouse Node Summary", ""])
    if not node_summaries:
        lines.append("_No warehouse inventory cells provided._")
    else:
        lines.extend(
            [
                "| Warehouse | Region | SKUs | Before | In | Out | After | Critical | Donors | Uncovered |",
                "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for ns in node_summaries:
            lines.append(
                f"| `{_md_escape(ns.get('node_id') or '')}` "
                f"| {_md_escape(ns.get('region') or '-')} "
                f"| {int(ns.get('sku_count', 0) or 0)} "
                f"| {int(ns.get('before_units', 0) or 0):,} "
                f"| {int(ns.get('units_in', 0) or 0):,} "
                f"| {int(ns.get('units_out', 0) or 0):,} "
                f"| {int(ns.get('after_units', 0) or 0):,} "
                f"| {int(ns.get('critical_stockout_count', 0) or 0)} "
                f"| {int(ns.get('excess_donor_count', 0) or 0)} "
                f"| {int(ns.get('uncovered_deficit_units', 0) or 0):,} |"
            )

    lines.extend(["", "### Inventory Cell Diagnostics", ""])
    if not cells:
        lines.append("_No inventory cells to display._")
    else:
        lines.extend(
            [
                (
                    "| Warehouse | SKU | On Hand | After | Demand/d | Safety Stock | ROP | "
                    "DOC (Before -> After) | Status | Citation |"
                ),
                "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |",
            ]
        )
        for c in cells:
            doc_b = c.get("days_of_cover")
            doc_a = c.get("after_days_of_cover")
            doc_b_s = f"{float(doc_b):.1f}d" if doc_b is not None else "∞"
            doc_a_s = f"{float(doc_a):.1f}d" if doc_a is not None else "∞"
            st_b = _md_escape(c.get("status") or "")
            st_a = _md_escape(c.get("after_status") or "")
            cite = _md_escape(c.get("citation") or "")
            lines.append(
                f"| `{_md_escape(c.get('node_id') or '')}` "
                f"| `{_md_escape(c.get('sku') or '')}` "
                f"| {int(c.get('on_hand', 0) or 0):,} "
                f"| {int(c.get('after_on_hand', 0) or 0):,} "
                f"| {float(_to_decimal_safe(c.get('daily_demand', 0.0))):.1f} "
                f"| {int(c.get('safety_stock', 0) or 0):,} "
                f"| {int(c.get('reorder_point', 0) or 0):,} "
                f"| {doc_b_s} -> {doc_a_s} "
                f"| `{st_b}` -> `{st_a}` "
                f"| `{cite}` |"
            )

    if sku_cons:
        lines.extend(
            [
                "",
                "### SKU Unit Conservation Proof",
                "",
                "| SKU | Before Total Units | Units Transferred | After Total Units | Drift | Verified |",
                "| --- | ---: | ---: | ---: | ---: | :---: |",
            ]
        )
        for sc in sku_cons:
            lines.append(
                f"| `{_md_escape(sc.get('sku') or '')}` "
                f"| {int(sc.get('before_total_units', 0) or 0):,} "
                f"| {int(sc.get('units_transferred', 0) or 0):,} "
                f"| {int(sc.get('after_total_units', 0) or 0):,} "
                f"| {int(sc.get('delta_units', 0) or 0)} "
                f"| {'VERIFIED' if sc.get('conserved') else 'FAILED'} |"
            )

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "REBALANCE_SCHEMA_VERSION",
    "SERVICE_LEVEL_Z",
    "CELL_STATUSES",
    "PLAN_STATUSES",
    "make_demo_warehouse_network",
    "plan_warehouse_rebalance",
    "render_rebalance_terminal",
    "render_rebalance_markdown",
]
