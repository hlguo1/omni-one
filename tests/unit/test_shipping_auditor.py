"""Comprehensive unit tests for Parcel Carrier Invoice, DIM-Weight & GSR Auditor (`shipping_auditor.py`)."""
from __future__ import annotations

import ast
import copy
import random
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from omni_one.packs import shipping_auditor
from omni_one.packs.shipping_auditor import (
    DEFAULT_DIM_DIVISOR,
    SHIPPING_AUDIT_STATUSES,
    SHIPPING_ISSUE_CATEGORIES,
    SHIPPING_SCHEMA_VERSION,
    SUPPORTED_CARRIERS,
    audit_shipping_invoices,
    make_demo_shipping_invoices,
    render_shipping_markdown,
    render_shipping_terminal,
)

# ---------------------------------------------------------------------------
# 1. Public API, Constants, Stdlib-Only & Zero Type-Ignore Contract
# ---------------------------------------------------------------------------


def test_public_api_constants_and_stdlib_only_contract() -> None:
    assert SHIPPING_SCHEMA_VERSION == "shipping-1.0"
    assert DEFAULT_DIM_DIVISOR == 139
    assert SUPPORTED_CARRIERS == ("UPS", "FedEx", "USPS", "DHL")
    assert SHIPPING_ISSUE_CATEGORIES == (
        "DUPLICATE_CHARGE",
        "GSR_LATE_DELIVERY",
        "SURCHARGE_DISPUTE",
        "DIM_WEIGHT_TRAP",
        "RATE_SHOP_OVERPAY",
        "OPTIMAL",
    )
    assert SHIPPING_AUDIT_STATUSES == (
        "NO_DATA",
        "RECOVERY_ALERT",
        "OPTIMIZATION_AVAILABLE",
        "OPTIMAL",
    )
    assert {
        "SHIPPING_SCHEMA_VERSION",
        "DEFAULT_DIM_DIVISOR",
        "SUPPORTED_CARRIERS",
        "make_demo_shipping_invoices",
        "audit_shipping_invoices",
        "render_shipping_terminal",
        "render_shipping_markdown",
    }.issubset(set(shipping_auditor.__all__))

    src_path = Path(shipping_auditor.__file__).resolve()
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
# 2. Demo Invoice Batch, Determinism & Exact Conservation
# ---------------------------------------------------------------------------


def test_demo_shipping_invoices_structure_and_determinism() -> None:
    demo_a = make_demo_shipping_invoices(seed=42, shop="ParcelCraft Co.")
    demo_b = make_demo_shipping_invoices(seed=42, shop="ParcelCraft Co.")
    assert demo_a == demo_b
    assert len(demo_a) == 16

    required_keys = {
        "shipment_id",
        "tracking_number",
        "carrier",
        "service",
        "actual_weight_lbs",
        "length_in",
        "width_in",
        "height_in",
        "billed_usd",
        "is_guaranteed_service",
        "delivered_late_minutes",
        "is_duplicate_charge",
        "disputed_surcharge_usd",
        "disputed_surcharge_reason",
        "rightsized_cost_usd",
        "optimal_alt_carrier",
        "optimal_alt_cost_usd",
        "citation",
    }
    carriers_seen: set[str] = set()
    for idx, row in enumerate(demo_a, 1):
        assert required_keys.issubset(set(row.keys()))
        assert row["citation"] == f"[ship:{idx}]"
        carriers_seen.add(row["carrier"])

    assert carriers_seen == set(SUPPORTED_CARRIERS)

    # Positional shop argument works too
    demo_pos = make_demo_shipping_invoices(42, "ParcelCraft Co.")
    assert demo_pos == demo_a

    # Alternate seed is deterministic yet produces distinct billed amounts while keeping all 6 categories
    demo_alt_1 = make_demo_shipping_invoices(seed=99, shop="Alt Shop")
    demo_alt_2 = make_demo_shipping_invoices(seed=99, shop="Alt Shop")
    assert demo_alt_1 == demo_alt_2
    assert [r["billed_usd"] for r in demo_alt_1] != [r["billed_usd"] for r in demo_a]
    alt_rep = audit_shipping_invoices(demo_alt_1)
    assert alt_rep["shipping_conservation_verified"] is True
    assert alt_rep["by_issue_category"]["GSR_LATE_DELIVERY"]["count"] == 2
    assert alt_rep["by_issue_category"]["DUPLICATE_CHARGE"]["count"] == 1
    assert alt_rep["by_issue_category"]["SURCHARGE_DISPUTE"]["count"] == 2
    assert alt_rep["by_issue_category"]["DIM_WEIGHT_TRAP"]["count"] == 3
    assert alt_rep["by_issue_category"]["RATE_SHOP_OVERPAY"]["count"] == 2
    assert alt_rep["by_issue_category"]["OPTIMAL"]["count"] == 6


def test_demo_audit_exact_metrics_and_conservation() -> None:
    demo = make_demo_shipping_invoices(seed=42, shop="Harbor Goods")
    report = audit_shipping_invoices(demo)
    assert report == audit_shipping_invoices(demo)

    assert report["schema_version"] == SHIPPING_SCHEMA_VERSION
    assert report["shop"] == "Harbor Goods"
    assert report["status"] == "RECOVERY_ALERT"
    assert report["dim_divisor"] == 139
    assert report["deterministic"] is True
    assert report["offline"] is True
    assert report["free"] is True

    # Exact category counts: 2 GSR + 1 Dup + 2 Surcharge + 3 DIM + 2 Rate-Shop + 6 Optimal = 16
    assert report["shipment_count"] == 16
    assert report["carrier_count"] == 4
    by_cat = report["by_issue_category"]
    assert by_cat["GSR_LATE_DELIVERY"]["count"] == 2
    assert by_cat["DUPLICATE_CHARGE"]["count"] == 1
    assert by_cat["SURCHARGE_DISPUTE"]["count"] == 2
    assert by_cat["DIM_WEIGHT_TRAP"]["count"] == 3
    assert by_cat["RATE_SHOP_OVERPAY"]["count"] == 2
    assert by_cat["OPTIMAL"]["count"] == 6
    assert sum(v["count"] for v in by_cat.values()) == 16

    assert report["claim_ticket_count"] == 5
    assert report["packaging_rate_action_count"] == 5
    assert report["dim_trapped_count"] == 3
    assert report["dim_trap_action_count"] == 3
    assert report["rate_shop_action_count"] == 2
    assert report["optimal_shipment_count"] == 6

    # Exact integer-cent totals for seed=42
    assert report["total_billed_cents"] == 53700
    assert report["total_billed_usd"] == 537.0
    assert report["total_claimable_refund_cents"] == 14960
    assert report["total_claimable_refund_usd"] == 149.6
    assert report["total_optimization_savings_cents"] == 5550
    assert report["total_optimization_savings_usd"] == 55.5
    assert report["total_recoverable_cents"] == 20510
    assert report["total_recoverable_usd"] == 205.1
    assert report["net_optimized_spend_cents"] == 33190
    assert report["effective_recovery_pct"] == 38.19

    # Exact conservation assertions (0c drift & recoverable <= billed)
    assert report["shipping_conservation_verified"] is True
    assert report["shipping_conservation_residual_cents"] == 0
    assert (
        sum(s["billed_cents"] for s in report["audited_shipments"])
        == report["total_billed_cents"]
    )
    assert (
        sum(s["claimable_refund_cents"] for s in report["audited_shipments"])
        == report["total_claimable_refund_cents"]
    )
    assert (
        sum(s["optimization_savings_cents"] for s in report["audited_shipments"])
        == report["total_optimization_savings_cents"]
    )
    assert (
        report["total_recoverable_cents"]
        == report["total_claimable_refund_cents"] + report["total_optimization_savings_cents"]
    )
    assert report["total_recoverable_cents"] <= report["total_billed_cents"]
    assert (
        sum(c["billed_cents"] for c in report["by_carrier"]) == report["total_billed_cents"]
    )
    assert (
        sum(c["claimable_refund_cents"] for c in report["by_carrier"])
        == report["total_claimable_refund_cents"]
    )
    assert (
        sum(c["optimization_savings_cents"] for c in report["by_carrier"])
        == report["total_optimization_savings_cents"]
    )
    assert (
        sum(t["claimable_refund_cents"] for t in report["carrier_claim_tickets"])
        == report["total_claimable_refund_cents"]
    )
    assert (
        sum(a["optimization_savings_cents"] for a in report["packaging_rate_actions"])
        == report["total_optimization_savings_cents"]
    )


# ---------------------------------------------------------------------------
# 3. Exact ROUND_CEILING DIM-Weight Math
# ---------------------------------------------------------------------------


def test_exact_round_ceiling_dim_weight_math_18x14x6() -> None:
    # 18 * 14 * 6 = 1512; 1512 / 139 = 10.877697... -> ceil = 11 lb DIM vs 2 lb actual -> +9 lb penalty
    report = audit_shipping_invoices(
        [
            {
                "shipment_id": "DIM-EXACT",
                "tracking_number": "1ZDIM0001",
                "carrier": "UPS",
                "service": "UPS Ground",
                "actual_weight_lbs": 2.0,
                "length_in": 18,
                "width_in": 14,
                "height_in": 6,
                "billed_usd": 19.45,
                "rightsized_cost_usd": 11.20,
                "citation": "[ship:dim1]",
            }
        ]
    )
    row = report["audited_shipments"][0]
    assert row["cubic_inches"] == 1512.0
    assert row["dim_weight_lbs"] == 11
    assert row["actual_weight_ceil_lbs"] == 2
    assert row["billable_weight_lbs"] == 11
    assert row["dim_penalty_lbs"] == 9
    assert row["dim_trapped"] is True
    assert row["optimization_savings_cents"] == 825
    assert row["primary_issue"] == "DIM_WEIGHT_TRAP"
    assert report["status"] == "OPTIMIZATION_AVAILABLE"


def test_dim_weight_exact_boundaries_zero_dims_and_custom_divisor() -> None:
    report = audit_shipping_invoices(
        [
            # Exact integer multiple: 139 * 1 * 1 / 139 == 1 lb (NOT 2!)
            {
                "shipment_id": "B1",
                "carrier": "UPS",
                "actual_weight_lbs": 1.0,
                "length_in": 139,
                "width_in": 1,
                "height_in": 1,
                "billed_usd": 10.00,
            },
            # Just above integer multiple: 139.01 / 139 == 1.00007... -> ceil = 2 lb!
            {
                "shipment_id": "B2",
                "carrier": "UPS",
                "actual_weight_lbs": 1.0,
                "length_in": Decimal("139.01"),
                "width_in": 1,
                "height_in": 1,
                "billed_usd": 12.00,
                "rightsized_cost_usd": 8.00,
            },
            # Fractional actual weight: ceil(2.01) == 3 lb vs DIM 3 lb -> penalty 0
            {
                "shipment_id": "B3",
                "carrier": "FedEx",
                "actual_weight_lbs": 2.01,
                "length_in": 10,
                "width_in": 8,
                "height_in": 5,  # 400 / 139 = 2.877 -> 3 lb
                "billed_usd": 11.00,
            },
            # Zero dimension: dim_weight_lbs == 0 regardless of other dimensions
            {
                "shipment_id": "B4",
                "carrier": "USPS",
                "actual_weight_lbs": 1.5,
                "length_in": 20,
                "width_in": 15,
                "height_in": 0,
                "billed_usd": 6.00,
            },
        ]
    )
    b1, b2, b3, b4 = report["audited_shipments"]
    assert b1["dim_weight_lbs"] == 1
    assert b1["dim_penalty_lbs"] == 0
    assert b2["dim_weight_lbs"] == 2
    assert b2["dim_penalty_lbs"] == 1
    assert b2["optimization_savings_cents"] == 400
    assert b3["actual_weight_ceil_lbs"] == 3
    assert b3["dim_weight_lbs"] == 3
    assert b3["dim_penalty_lbs"] == 0
    assert b4["cubic_inches"] == 0.0
    assert b4["dim_weight_lbs"] == 0
    assert b4["billable_weight_lbs"] == 2
    assert b4["dim_penalty_lbs"] == 0

    # Custom dim_divisor=166 (USPS retail DIM divisor): 1512 / 166 = 9.108 -> 10 lb (vs 11 lb at 139)
    custom_div = audit_shipping_invoices(
        [
            {
                "shipment_id": "C1",
                "carrier": "USPS",
                "actual_weight_lbs": 2.0,
                "length_in": 18,
                "width_in": 14,
                "height_in": 6,
                "billed_usd": 15.00,
            }
        ],
        dim_divisor=166,
    )
    assert custom_div["dim_divisor"] == 166
    assert custom_div["audited_shipments"][0]["dim_weight_lbs"] == 10
    assert custom_div["audited_shipments"][0]["dim_penalty_lbs"] == 8


# ---------------------------------------------------------------------------
# 4. All 6 Issue Categories & Refund Qualification Rules
# ---------------------------------------------------------------------------


def test_gsr_late_delivery_requires_guaranteed_service_and_positive_late_minutes() -> None:
    report = audit_shipping_invoices(
        [
            # Guaranteed + late -> 100% GSR refund
            {
                "shipment_id": "GSR-YES",
                "tracking_number": "1ZGSR1",
                "carrier": "UPS",
                "service": "UPS Next Day Air",
                "actual_weight_lbs": 2.0,
                "length_in": 10,
                "width_in": 8,
                "height_in": 4,
                "billed_usd": 45.00,
                "is_guaranteed_service": True,
                "delivered_late_minutes": 1,
            },
            # Guaranteed + on-time (0 late minutes) -> OPTIMAL, $0 refund
            {
                "shipment_id": "GSR-ONTIME",
                "tracking_number": "1ZGSR2",
                "carrier": "UPS",
                "service": "UPS Next Day Air",
                "actual_weight_lbs": 2.0,
                "length_in": 10,
                "width_in": 8,
                "height_in": 4,
                "billed_usd": 45.00,
                "is_guaranteed_service": True,
                "delivered_late_minutes": 0,
            },
            # Non-guaranteed Ground + late -> OPTIMAL, $0 refund (no GSR eligibility)
            {
                "shipment_id": "GROUND-LATE",
                "tracking_number": "1ZGND3",
                "carrier": "UPS",
                "service": "UPS Ground",
                "actual_weight_lbs": 2.0,
                "length_in": 10,
                "width_in": 8,
                "height_in": 4,
                "billed_usd": 14.00,
                "is_guaranteed_service": False,
                "delivered_late_minutes": 240,
            },
        ]
    )
    yes, ontime, ground = report["audited_shipments"]
    assert yes["primary_issue"] == "GSR_LATE_DELIVERY"
    assert yes["claimable_refund_cents"] == 4500
    assert ontime["primary_issue"] == "OPTIMAL"
    assert ontime["claimable_refund_cents"] == 0
    assert ground["primary_issue"] == "OPTIMAL"
    assert ground["claimable_refund_cents"] == 0
    assert report["claim_ticket_count"] == 1
    assert report["carrier_claim_tickets"][0]["claim_deadline_days"] == 15


def test_duplicate_charge_100_percent_refund() -> None:
    report = audit_shipping_invoices(
        [
            {
                "shipment_id": "DUP-1",
                "tracking_number": "7946DUP001",
                "carrier": "FedEx",
                "service": "FedEx Ground",
                "actual_weight_lbs": 5.0,
                "length_in": 12,
                "width_in": 10,
                "height_in": 6,
                "billed_usd": 17.85,
                "is_duplicate_charge": True,
                "citation": "[ship:dup1]",
            }
        ]
    )
    assert report["status"] == "RECOVERY_ALERT"
    assert report["total_claimable_refund_cents"] == 1785
    assert report["total_optimization_savings_cents"] == 0
    assert report["audited_shipments"][0]["primary_issue"] == "DUPLICATE_CHARGE"
    ticket = report["carrier_claim_tickets"][0]
    assert ticket["claim_type"] == "DUPLICATE_CHARGE"
    assert ticket["claimable_refund_cents"] == 1785
    assert ticket["claim_deadline_days"] == 60
    assert "[ship:dup1]" in ticket["dispute_copy"]


def test_surcharge_dispute_normal_and_capped_at_billed_amount() -> None:
    report = audit_shipping_invoices(
        [
            {
                "shipment_id": "SUR-NORMAL",
                "carrier": "UPS",
                "billed_usd": 24.60,
                "disputed_surcharge_usd": 5.65,
                "disputed_surcharge_reason": "Commercial address billed Residential Surcharge",
            },
            {
                "shipment_id": "SUR-CAPPED",
                "carrier": "DHL",
                "billed_usd": 15.00,
                "disputed_surcharge_usd": 25.00,  # exceeds billed_usd -> must cap at $15.00
                "disputed_surcharge_reason": "",
            },
        ]
    )
    s_norm, s_cap = report["audited_shipments"]
    assert s_norm["primary_issue"] == "SURCHARGE_DISPUTE"
    assert s_norm["claimable_refund_cents"] == 565
    assert s_cap["primary_issue"] == "SURCHARGE_DISPUTE"
    assert s_cap["claimable_refund_cents"] == 1500
    assert s_cap["recoverable_cents"] == 1500 <= s_cap["billed_cents"]
    assert report["total_claimable_refund_cents"] == 2065
    # Fallback reason provided when disputed_surcharge_reason is empty
    dhl_ticket = next(t for t in report["carrier_claim_tickets"] if t["shipment_id"] == "SUR-CAPPED")
    assert "DHL" in dhl_ticket["reason"]
    assert dhl_ticket["claim_deadline_days"] == 30


def test_dim_weight_trap_requires_positive_dim_penalty_and_cheaper_rightsized_cost() -> None:
    report = audit_shipping_invoices(
        [
            # No DIM penalty (10x8x4 = 320/139 = 3 lb vs 5 lb actual) -> rightsized_cost ignored
            {
                "shipment_id": "NO-DIM-PENALTY",
                "carrier": "UPS",
                "actual_weight_lbs": 5.0,
                "length_in": 10,
                "width_in": 8,
                "height_in": 4,
                "billed_usd": 18.00,
                "rightsized_cost_usd": 12.00,
            },
            # DIM penalty exists, but rightsized_cost >= billed -> $0 savings
            {
                "shipment_id": "NO-SAVINGS",
                "carrier": "UPS",
                "actual_weight_lbs": 2.0,
                "length_in": 18,
                "width_in": 14,
                "height_in": 6,
                "billed_usd": 12.00,
                "rightsized_cost_usd": 12.50,
            },
        ]
    )
    r1, r2 = report["audited_shipments"]
    assert r1["dim_penalty_lbs"] == 0
    assert r1["optimization_savings_cents"] == 0
    assert r1["primary_issue"] == "OPTIMAL"

    assert r2["dim_penalty_lbs"] == 9
    assert r2["dim_trapped"] is True
    assert r2["optimization_savings_cents"] == 0
    assert r2["primary_issue"] == "OPTIMAL"
    assert report["status"] == "OPTIMAL"
    assert report["dim_trapped_count"] == 1
    assert report["packaging_rate_action_count"] == 0


def test_rate_shop_overpay_category_and_no_savings_floor() -> None:
    report = audit_shipping_invoices(
        [
            {
                "shipment_id": "RS-1",
                "tracking_number": "1ZRS001",
                "carrier": "UPS",
                "service": "UPS Ground",
                "actual_weight_lbs": 1.4,
                "length_in": 9,
                "width_in": 6,
                "height_in": 4,
                "billed_usd": 11.80,
                "optimal_alt_carrier": "usps",
                "optimal_alt_cost_usd": 5.40,
                "citation": "[ship:rs1]",
            },
            {
                "shipment_id": "RS-EXPENSIVE-ALT",
                "carrier": "USPS",
                "service": "USPS Ground Advantage",
                "actual_weight_lbs": 1.2,
                "billed_usd": 5.20,
                "optimal_alt_carrier": "UPS",
                "optimal_alt_cost_usd": 9.80,
            },
        ]
    )
    assert report["status"] == "OPTIMIZATION_AVAILABLE"
    rs1, rs2 = report["audited_shipments"]
    assert rs1["primary_issue"] == "RATE_SHOP_OVERPAY"
    assert rs1["optimal_alt_carrier"] == "USPS"
    assert rs1["optimization_savings_cents"] == 640
    assert rs2["primary_issue"] == "OPTIMAL"
    assert rs2["optimization_savings_cents"] == 0
    assert len(report["packaging_rate_actions"]) == 1
    act = report["packaging_rate_actions"][0]
    assert act["action_type"] == "RATE_SHOP_OVERPAY"
    assert act["optimal_alt_carrier"] == "USPS"
    assert act["optimization_savings_usd"] == 6.4


# ---------------------------------------------------------------------------
# 5. Non-Double-Counting Caps & Overlapping Fault Precedence
# ---------------------------------------------------------------------------


def test_non_double_counting_when_gsr_late_delivery_also_has_dim_trap_and_rate_shop() -> None:
    report = audit_shipping_invoices(
        [
            {
                "shipment_id": "COMBO-GSR-DIM",
                "tracking_number": "1ZCOMBO1",
                "carrier": "UPS",
                "service": "UPS Next Day Air",
                "actual_weight_lbs": 2.0,
                "length_in": 18,
                "width_in": 14,
                "height_in": 6,  # 11 lb DIM -> +9 lb penalty
                "billed_usd": 52.00,
                "is_guaranteed_service": True,
                "delivered_late_minutes": 80,
                "disputed_surcharge_usd": 6.00,
                "rightsized_cost_usd": 28.00,
                "optimal_alt_carrier": "USPS",
                "optimal_alt_cost_usd": 24.00,
            }
        ]
    )
    row = report["audited_shipments"][0]
    assert row["primary_issue"] == "GSR_LATE_DELIVERY"
    assert row["claimable_refund_cents"] == 5200
    assert row["net_after_refund_cents"] == 0
    assert row["optimization_savings_cents"] == 0
    assert row["recoverable_cents"] == 5200 == row["billed_cents"]
    assert row["dim_trapped"] is True
    assert "DIM_WEIGHT_TRAP" in row["secondary_issues"]
    assert report["packaging_rate_action_count"] == 0
    assert report["claim_ticket_count"] == 1
    assert report["shipping_conservation_verified"] is True


def test_non_double_counting_duplicate_overrides_all_other_faults() -> None:
    report = audit_shipping_invoices(
        [
            {
                "shipment_id": "COMBO-DUP",
                "carrier": "FedEx",
                "service": "FedEx Priority Overnight",
                "actual_weight_lbs": 1.5,
                "length_in": 18,
                "width_in": 14,
                "height_in": 6,
                "billed_usd": 60.00,
                "is_duplicate_charge": True,
                "is_guaranteed_service": True,
                "delivered_late_minutes": 120,
                "disputed_surcharge_usd": 15.00,
                "rightsized_cost_usd": 30.00,
                "optimal_alt_cost_usd": 20.00,
            }
        ]
    )
    row = report["audited_shipments"][0]
    assert row["primary_issue"] == "DUPLICATE_CHARGE"
    assert row["claimable_refund_cents"] == 6000
    assert row["optimization_savings_cents"] == 0
    assert row["recoverable_cents"] == 6000 == row["billed_cents"]


def test_partial_surcharge_plus_dim_trap_uses_net_after_refund_without_double_counting() -> None:
    # Billed $25.00, erroneous surcharge $5.00 -> net_after_refund = $20.00
    # DIM rightsized cost = $12.00 -> dim_savings = $20.00 - $12.00 = $8.00 (NOT $25 - $12 = $13!)
    # Total recoverable = $5.00 + $8.00 = $13.00 <= $25.00
    report = audit_shipping_invoices(
        [
            {
                "shipment_id": "SUR-PLUS-DIM",
                "carrier": "UPS",
                "actual_weight_lbs": 2.0,
                "length_in": 18,
                "width_in": 14,
                "height_in": 6,
                "billed_usd": 25.00,
                "disputed_surcharge_usd": 5.00,
                "disputed_surcharge_reason": "Wrong residential fee",
                "rightsized_cost_usd": 12.00,
            }
        ]
    )
    row = report["audited_shipments"][0]
    assert row["primary_issue"] == "SURCHARGE_DISPUTE"
    assert row["optimization_lever"] == "DIM_WEIGHT_TRAP"
    assert row["claimable_refund_cents"] == 500
    assert row["net_after_refund_cents"] == 2000
    assert row["optimization_savings_cents"] == 800
    assert row["recoverable_cents"] == 1300
    assert report["claim_ticket_count"] == 1
    assert report["packaging_rate_action_count"] == 1
    assert report["shipping_conservation_verified"] is True


def test_mutually_exclusive_dim_vs_rate_shop_chooses_larger_lever_only() -> None:
    report = audit_shipping_invoices(
        [
            # DIM saves $9.00 vs rate-shop saves $6.00 -> chooses DIM ($9.00)
            {
                "shipment_id": "DIM-WINS",
                "carrier": "UPS",
                "actual_weight_lbs": 2.0,
                "length_in": 18,
                "width_in": 14,
                "height_in": 6,
                "billed_usd": 20.00,
                "rightsized_cost_usd": 11.00,
                "optimal_alt_carrier": "USPS",
                "optimal_alt_cost_usd": 14.00,
            },
            # Rate-shop saves $11.00 vs DIM saves $8.00 -> chooses RATE_SHOP ($11.00)
            {
                "shipment_id": "RATE-WINS",
                "carrier": "FedEx",
                "actual_weight_lbs": 1.5,
                "length_in": 16,
                "width_in": 12,
                "height_in": 8,
                "billed_usd": 20.00,
                "rightsized_cost_usd": 12.00,
                "optimal_alt_carrier": "USPS",
                "optimal_alt_cost_usd": 9.00,
            },
            # Exact tie ($7.00 vs $7.00) -> deterministic tie-break picks DIM_WEIGHT_TRAP
            {
                "shipment_id": "TIE-DIM",
                "carrier": "UPS",
                "actual_weight_lbs": 2.0,
                "length_in": 18,
                "width_in": 14,
                "height_in": 6,
                "billed_usd": 18.00,
                "rightsized_cost_usd": 11.00,
                "optimal_alt_carrier": "USPS",
                "optimal_alt_cost_usd": 11.00,
            },
        ]
    )
    r_dim, r_rate, r_tie = report["audited_shipments"]
    assert r_dim["primary_issue"] == "DIM_WEIGHT_TRAP"
    assert r_dim["optimization_savings_cents"] == 900
    assert "RATE_SHOP_OVERPAY" in r_dim["secondary_issues"]

    assert r_rate["primary_issue"] == "RATE_SHOP_OVERPAY"
    assert r_rate["optimization_savings_cents"] == 1100
    assert "DIM_WEIGHT_TRAP" in r_rate["secondary_issues"]

    assert r_tie["primary_issue"] == "DIM_WEIGHT_TRAP"
    assert r_tie["optimization_savings_cents"] == 700

    assert report["total_optimization_savings_cents"] == 900 + 1100 + 700
    assert report["shipping_conservation_verified"] is True


# ---------------------------------------------------------------------------
# 6. Carrier Rollup, Ticket Ordering, Wrapper Dicts & Empty Handling
# ---------------------------------------------------------------------------


def test_carrier_rollup_normalization_sorting_and_custom_carrier() -> None:
    report = audit_shipping_invoices(
        [
            {"shipment_id": "U1", "carrier": "ups", "billed_usd": 30.00, "is_duplicate_charge": True},
            {"shipment_id": "F1", "carrier": "fed ex", "billed_usd": 50.00, "is_guaranteed_service": True, "delivered_late_minutes": 30},
            {"shipment_id": "C1", "carrier": "OnTrac", "billed_usd": 12.00, "disputed_surcharge_usd": 3.00},
            {"shipment_id": "P1", "carrier": "usps", "billed_usd": 6.00},
            {"shipment_id": "D1", "carrier": "dhl express", "billed_usd": 40.00},
        ]
    )
    carriers = [c["carrier"] for c in report["by_carrier"]]
    # Sorted by descending recoverable_cents, then descending billed_cents, then carrier ascending
    assert carriers == ["FedEx", "UPS", "OnTrac", "DHL", "USPS"]
    assert sum(c["billed_cents"] for c in report["by_carrier"]) == report["total_billed_cents"]
    assert sum(c["shipment_count"] for c in report["by_carrier"]) == 5

    # Custom carrier gets sensible default claim deadline guidance
    ontrac_ticket = next(t for t in report["carrier_claim_tickets"] if t["carrier"] == "OnTrac")
    assert ontrac_ticket["claim_deadline_days"] == 60
    assert "60 calendar days" in ontrac_ticket["claim_deadline_guidance"]


def test_ticket_and_action_priority_sorting() -> None:
    demo = make_demo_shipping_invoices(seed=42)
    report = audit_shipping_invoices(demo)

    tickets = report["carrier_claim_tickets"]
    assert [t["priority"] for t in tickets] == list(range(1, len(tickets) + 1))
    refunds = [t["claimable_refund_cents"] for t in tickets]
    assert refunds == sorted(refunds, reverse=True)
    assert tickets[0]["shipment_id"] == "SHP-1002"  # $54.20 FedEx GSR
    assert tickets[1]["shipment_id"] == "SHP-1001"  # $48.50 UPS GSR

    actions = report["packaging_rate_actions"]
    assert [a["priority"] for a in actions] == list(range(1, len(actions) + 1))
    savings = [a["optimization_savings_cents"] for a in actions]
    assert savings == sorted(savings, reverse=True)
    assert actions[0]["shipment_id"] == "SHP-1008"  # $23.50 DHL DIM trap


def test_wrapper_dict_inputs_and_shop_resolution() -> None:
    demo = make_demo_shipping_invoices(seed=42, shop="Inner Shop")
    r_shipments = audit_shipping_invoices({"shipments": demo, "shop": "Wrapper Shop"})
    r_invoices = audit_shipping_invoices({"invoices": demo, "shop": "Invoices Shop"})
    r_explicit_shop = audit_shipping_invoices(
        {"shipments": demo, "shop": "Wrapper Shop"},
        shop="Explicit Override",
    )

    assert r_shipments["shop"] == "Wrapper Shop"
    assert r_invoices["shop"] == "Invoices Shop"
    assert r_explicit_shop["shop"] == "Explicit Override"
    assert r_shipments["total_billed_cents"] == r_invoices["total_billed_cents"] == 53700
    assert r_shipments["total_recoverable_cents"] == r_invoices["total_recoverable_cents"] == 20510


def test_empty_shipments_and_empty_wrapper_return_no_data() -> None:
    for payload in ([], {"shipments": []}, {"invoices": []}, {}):
        report = audit_shipping_invoices(payload, shop="Quiet Warehouse")
        assert report["schema_version"] == SHIPPING_SCHEMA_VERSION
        assert report["shop"] == "Quiet Warehouse"
        assert report["status"] == "NO_DATA"
        assert report["shipment_count"] == 0
        assert report["carrier_count"] == 0
        assert report["total_billed_cents"] == 0
        assert report["total_claimable_refund_cents"] == 0
        assert report["total_optimization_savings_cents"] == 0
        assert report["total_recoverable_cents"] == 0
        assert report["effective_recovery_pct"] == 0.0
        assert report["shipping_conservation_verified"] is True
        assert report["shipping_conservation_residual_cents"] == 0
        assert report["by_carrier"] == []
        assert report["carrier_claim_tickets"] == []
        assert report["packaging_rate_actions"] == []
        assert report["audited_shipments"] == []
        assert report["deterministic"] is True
        assert report["offline"] is True
        assert report["free"] is True


def test_zero_dollar_billed_and_integer_cents_and_round_half_up() -> None:
    report = audit_shipping_invoices(
        [
            # $0.00 billed with duplicate/GSR flags -> no $0 claim tickets emitted
            {
                "shipment_id": "FREE-PROMO",
                "carrier": "UPS",
                "billed_usd": 0.0,
                "is_duplicate_charge": True,
                "is_guaranteed_service": True,
                "delivered_late_minutes": 45,
                "disputed_surcharge_usd": 5.0,
            },
            # Half-cent rounding via ROUND_HALF_UP: 10.005 -> 1001c; 2.005 -> 201c
            {
                "shipment_id": "HALF-CENT",
                "carrier": "FedEx",
                "billed_usd": Decimal("10.005"),
                "disputed_surcharge_usd": Decimal("2.005"),
            },
            # Integer-cent input keys supported cleanly
            {
                "shipment_id": "INT-CENTS",
                "carrier": "UPS",
                "actual_weight_lbs": 1.0,
                "length_in": 18,
                "width_in": 14,
                "height_in": 6,
                "billed_cents": 2000,
                "rightsized_cost_cents": 1150,
            },
        ]
    )
    free_row, half_row, int_row = report["audited_shipments"]
    assert free_row["claimable_refund_cents"] == 0
    assert free_row["primary_issue"] == "OPTIMAL"
    assert half_row["billed_cents"] == 1001
    assert half_row["claimable_refund_cents"] == 201
    assert int_row["billed_cents"] == 2000
    assert int_row["optimization_savings_cents"] == 850
    assert report["claim_ticket_count"] == 1
    assert report["packaging_rate_action_count"] == 1
    assert report["shipping_conservation_verified"] is True


# ---------------------------------------------------------------------------
# 7. 50-Trial Randomized Conservation & Bound Fuzz Test
# ---------------------------------------------------------------------------


def test_50_trial_randomized_conservation_and_non_double_counting_fuzz() -> None:
    rng = random.Random(20261207)
    carriers = ("UPS", "FedEx", "USPS", "DHL", "OnTrac")
    services = (
        "UPS Next Day Air",
        "FedEx Priority Overnight",
        "UPS Ground",
        "FedEx Home Delivery",
        "USPS Ground Advantage",
        "DHL Express Worldwide",
    )

    for trial in range(50):
        n = rng.randint(1, 35)
        divisor = rng.choice([139, 166, 194, 250])
        batch: list[dict[str, Any]] = []
        for idx in range(n):
            billed = Decimal(rng.randint(0, 15000)) / Decimal(100)
            actual_wt = Decimal(rng.randint(1, 400)) / Decimal(10)
            l_in = Decimal(rng.randint(0, 30))
            w_in = Decimal(rng.randint(0, 24))
            h_in = Decimal(rng.randint(0, 20))
            is_guar = rng.random() < 0.25
            late_min = rng.randint(0, 240) if rng.random() < 0.35 else 0
            is_dup = rng.random() < 0.12
            surcharge = (
                Decimal(rng.randint(0, 4000)) / Decimal(100) if rng.random() < 0.30 else Decimal(0)
            )
            rightsized = (
                float(Decimal(rng.randint(0, 12000)) / Decimal(100))
                if rng.random() < 0.45
                else None
            )
            alt_cost = (
                float(Decimal(rng.randint(0, 12000)) / Decimal(100))
                if rng.random() < 0.45
                else None
            )
            batch.append(
                {
                    "shipment_id": f"FZ-{trial}-{idx}",
                    "tracking_number": f"TRK{trial:02d}{idx:04d}",
                    "carrier": rng.choice(carriers),
                    "service": rng.choice(services),
                    "actual_weight_lbs": float(actual_wt),
                    "length_in": float(l_in),
                    "width_in": float(w_in),
                    "height_in": float(h_in),
                    "billed_usd": float(billed),
                    "is_guaranteed_service": is_guar,
                    "delivered_late_minutes": late_min,
                    "is_duplicate_charge": is_dup,
                    "disputed_surcharge_usd": float(surcharge),
                    "disputed_surcharge_reason": "Fuzz surcharge dispute" if surcharge > 0 else "",
                    "rightsized_cost_usd": rightsized,
                    "optimal_alt_carrier": rng.choice(SUPPORTED_CARRIERS) if alt_cost is not None else "",
                    "optimal_alt_cost_usd": alt_cost,
                    "citation": f"[ship:{trial}:{idx + 1}]",
                }
            )

        rep = audit_shipping_invoices(batch, dim_divisor=divisor, shop=f"FuzzShop-{trial}")

        assert rep["shipping_conservation_verified"] is True
        assert rep["shipping_conservation_residual_cents"] == 0
        assert rep["shipment_count"] == n

        ships = rep["audited_shipments"]
        assert sum(s["billed_cents"] for s in ships) == rep["total_billed_cents"]
        assert (
            sum(s["claimable_refund_cents"] for s in ships)
            == rep["total_claimable_refund_cents"]
        )
        assert (
            sum(s["optimization_savings_cents"] for s in ships)
            == rep["total_optimization_savings_cents"]
        )
        assert (
            rep["total_recoverable_cents"]
            == rep["total_claimable_refund_cents"] + rep["total_optimization_savings_cents"]
        )
        assert rep["total_recoverable_cents"] <= rep["total_billed_cents"]
        assert (
            rep["net_optimized_spend_cents"] + rep["total_recoverable_cents"]
            == rep["total_billed_cents"]
        )
        assert 0.0 <= rep["effective_recovery_pct"] <= 100.0

        for s in ships:
            assert s["claimable_refund_cents"] >= 0
            assert s["optimization_savings_cents"] >= 0
            assert s["claimable_refund_cents"] <= s["billed_cents"]
            assert (
                s["claimable_refund_cents"] + s["optimization_savings_cents"]
                == s["recoverable_cents"]
                <= s["billed_cents"]
            )
            assert s["billable_weight_lbs"] == max(
                s["actual_weight_ceil_lbs"], s["dim_weight_lbs"]
            )
            assert s["dim_penalty_lbs"] == max(
                0, s["dim_weight_lbs"] - s["actual_weight_ceil_lbs"]
            )

        # Carrier & category & ticket/action rollups conserve to 0c drift
        assert sum(c["billed_cents"] for c in rep["by_carrier"]) == rep["total_billed_cents"]
        assert (
            sum(c["claimable_refund_cents"] for c in rep["by_carrier"])
            == rep["total_claimable_refund_cents"]
        )
        assert (
            sum(c["optimization_savings_cents"] for c in rep["by_carrier"])
            == rep["total_optimization_savings_cents"]
        )
        assert (
            sum(c["dim_trapped_count"] for c in rep["by_carrier"]) == rep["dim_trapped_count"]
        )
        assert (
            sum(v["billed_cents"] for v in rep["by_issue_category"].values())
            == rep["total_billed_cents"]
        )
        assert (
            sum(v["recoverable_cents"] for v in rep["by_issue_category"].values())
            == rep["total_recoverable_cents"]
        )
        assert (
            sum(t["claimable_refund_cents"] for t in rep["carrier_claim_tickets"])
            == rep["total_claimable_refund_cents"]
        )
        assert (
            sum(a["optimization_savings_cents"] for a in rep["packaging_rate_actions"])
            == rep["total_optimization_savings_cents"]
        )


# ---------------------------------------------------------------------------
# 8. Pure-Sidecar Non-Mutation Guarantee
# ---------------------------------------------------------------------------


def test_pure_sidecar_non_mutation_for_list_wrapper_and_renderers() -> None:
    demo = make_demo_shipping_invoices(seed=42, shop="Craft | Studio")
    list_before = copy.deepcopy(demo)

    rep_list = audit_shipping_invoices(demo)
    assert demo == list_before

    wrapper = {"shipments": demo, "shop": "Craft | Studio"}
    wrapper_before = copy.deepcopy(wrapper)
    rep_wrapper = audit_shipping_invoices(wrapper)
    assert wrapper == wrapper_before
    assert rep_list == rep_wrapper

    rep_before = copy.deepcopy(rep_list)
    term = render_shipping_terminal(rep_list)
    md = render_shipping_markdown(rep_list)
    assert rep_list == rep_before
    assert term and md


# ---------------------------------------------------------------------------
# 9. Strict Input Validation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("payload", "kwargs"),
    [
        # Invalid dim_divisor
        ([], {"dim_divisor": 0}),
        ([], {"dim_divisor": -139}),
        ([], {"dim_divisor": True}),
        ([], {"dim_divisor": False}),
        ([], {"dim_divisor": 139.5}),
        ([], {"dim_divisor": float("nan")}),
        ([], {"dim_divisor": float("inf")}),
        ([], {"dim_divisor": "139"}),
        # Invalid top-level container / wrapper
        ("not-a-list", {}),
        (123, {}),
        (None, {}),
        ({"shipments": "bad"}, {}),
        ({"invoices": 42}, {}),
        (["not-a-dict"], {}),
        # Missing or invalid billed_usd
        ([{"carrier": "UPS"}], {}),
        ([{"carrier": "UPS", "billed_usd": None}], {}),
        ([{"carrier": "UPS", "billed_usd": -1.0}], {}),
        ([{"carrier": "UPS", "billed_usd": float("nan")}], {}),
        ([{"carrier": "UPS", "billed_usd": float("inf")}], {}),
        ([{"carrier": "UPS", "billed_usd": float("-inf")}], {}),
        ([{"carrier": "UPS", "billed_usd": True}], {}),
        ([{"carrier": "UPS", "billed_usd": "abc"}], {}),
        ([{"carrier": "UPS", "billed_cents": -5}], {}),
        ([{"carrier": "UPS", "billed_cents": 12.5}], {}),
        # Invalid weights & dimensions
        ([{"carrier": "UPS", "billed_usd": 10.0, "actual_weight_lbs": -0.5}], {}),
        ([{"carrier": "UPS", "billed_usd": 10.0, "actual_weight_lbs": float("nan")}], {}),
        ([{"carrier": "UPS", "billed_usd": 10.0, "actual_weight_lbs": True}], {}),
        ([{"carrier": "UPS", "billed_usd": 10.0, "length_in": -1}], {}),
        ([{"carrier": "UPS", "billed_usd": 10.0, "width_in": float("inf")}], {}),
        ([{"carrier": "UPS", "billed_usd": 10.0, "height_in": False}], {}),
        # Invalid late minutes & boolean flags
        ([{"carrier": "UPS", "billed_usd": 10.0, "delivered_late_minutes": -1}], {}),
        ([{"carrier": "UPS", "billed_usd": 10.0, "delivered_late_minutes": float("nan")}], {}),
        ([{"carrier": "UPS", "billed_usd": 10.0, "delivered_late_minutes": True}], {}),
        ([{"carrier": "UPS", "billed_usd": 10.0, "is_guaranteed_service": "yes"}], {}),
        ([{"carrier": "UPS", "billed_usd": 10.0, "is_duplicate_charge": 1}], {}),
        # Invalid surcharge & optimization costs
        ([{"carrier": "UPS", "billed_usd": 10.0, "disputed_surcharge_usd": -2.0}], {}),
        ([{"carrier": "UPS", "billed_usd": 10.0, "disputed_surcharge_usd": float("inf")}], {}),
        ([{"carrier": "UPS", "billed_usd": 10.0, "disputed_surcharge_usd": True}], {}),
        ([{"carrier": "UPS", "billed_usd": 10.0, "rightsized_cost_usd": -1.0}], {}),
        ([{"carrier": "UPS", "billed_usd": 10.0, "rightsized_cost_usd": float("nan")}], {}),
        ([{"carrier": "UPS", "billed_usd": 10.0, "rightsized_cost_usd": False}], {}),
        ([{"carrier": "UPS", "billed_usd": 10.0, "optimal_alt_cost_usd": -0.01}], {}),
        ([{"carrier": "UPS", "billed_usd": 10.0, "optimal_alt_cost_usd": float("inf")}], {}),
        ([{"carrier": "UPS", "billed_usd": 10.0, "optimal_alt_cost_usd": True}], {}),
    ],
)
def test_strict_validation_rejects_invalid_inputs(payload: Any, kwargs: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        audit_shipping_invoices(payload, **kwargs)


# ---------------------------------------------------------------------------
# 10. Terminal & Markdown Renderers & Text Sanitization
# ---------------------------------------------------------------------------


def test_render_shipping_terminal_and_markdown_demo_and_sanitization() -> None:
    demo = make_demo_shipping_invoices(seed=42, shop="Craft | Studio\nMain")
    demo[3]["disputed_surcharge_reason"] = "Commercial | Dock\nWrongly billed Residential"
    report = audit_shipping_invoices(demo)

    assert report["shop"] == "Craft | Studio Main"
    assert "\n" not in report["audited_shipments"][3]["disputed_surcharge_reason"]

    term = render_shipping_terminal(report)
    md = render_shipping_markdown(report)

    # Terminal checks
    assert term.endswith("\n")
    assert "OMNI-ONE SHIPPING CARRIER, DIM-WEIGHT & GSR AUDITOR" in term
    assert "VERIFIED (0c drift)" in term
    assert "CARRIER SUMMARY" in term
    assert "IMMEDIATE CARRIER CLAIM TICKETS (5)" in term
    assert "PACKAGING RIGHTSIZING & RATE-SHOPPING ACTIONS (5)" in term
    assert "GSR_LATE_DELIVERY" in term
    assert "DUPLICATE_CHARGE" in term
    assert "SURCHARGE_DISPUTE" in term
    assert "DIM_WEIGHT_TRAP" in term
    assert "RATE_SHOP_OVERPAY" in term
    assert "[ship:1]" in term
    assert "[ship:6]" in term
    assert "[ship:9]" in term
    assert "1Z999AA10123456784" in term
    assert "$537.00" in term
    assert "$149.60" in term
    assert "$55.50" in term
    assert "$205.10" in term

    # Markdown checks (pipe escaping & structure)
    assert md.endswith("\n")
    assert "## Omni-One Shipping Carrier Invoice, DIM-Weight & GSR Auditor: Craft \\| Studio Main" in md
    assert "VERIFIED (`0` cents drift)" in md
    assert "### Carrier Summary" in md
    assert "### Immediate Carrier Refund Claim Tickets" in md
    assert "### Packaging Rightsizing & Rate-Shopping Actions" in md
    assert "### Audit Category Breakdown" in md
    assert "Commercial \\| Dock Wrongly billed Residential" in md
    assert "`[ship:2]`" in md
    assert "`[ship:8]`" in md


def test_renderers_defensive_on_no_data_optimal_and_bare_dict() -> None:
    empty_rep = audit_shipping_invoices([])
    term_empty = render_shipping_terminal(empty_rep)
    md_empty = render_shipping_markdown(empty_rep)
    assert "No parcel shipments observed." in term_empty
    assert "_No parcel shipments observed._" in md_empty

    optimal_rep = audit_shipping_invoices(
        [
            {
                "shipment_id": "CLEAN-1",
                "carrier": "USPS",
                "service": "USPS Ground Advantage",
                "actual_weight_lbs": 1.0,
                "length_in": 8,
                "width_in": 6,
                "height_in": 3,
                "billed_usd": 5.10,
            }
        ]
    )
    assert optimal_rep["status"] == "OPTIMAL"
    assert "No claimable carrier billing refunds" in render_shipping_terminal(optimal_rep)
    assert "No packaging DIM-weight or carrier rate-shopping actions required." in render_shipping_terminal(optimal_rep)
    assert "_No claimable carrier billing refunds" in render_shipping_markdown(optimal_rep)

    # Bare empty dict never crashes
    assert render_shipping_terminal({}).endswith("\n")
    assert render_shipping_markdown({}).endswith("\n")


# ---------------------------------------------------------------------------
# 11. Carrier Deadlines, Status Transitions, Fallbacks & Tie-Breaking
# ---------------------------------------------------------------------------


def test_all_supported_carrier_claim_deadline_windows() -> None:
    report = audit_shipping_invoices(
        [
            {"shipment_id": "U-GSR", "carrier": "UPS", "billed_usd": 40.0, "is_guaranteed_service": True, "delivered_late_minutes": 10},
            {"shipment_id": "F-GSR", "carrier": "FedEx", "billed_usd": 45.0, "is_guaranteed_service": True, "delivered_late_minutes": 20},
            {"shipment_id": "P-GSR", "carrier": "USPS", "billed_usd": 30.0, "is_guaranteed_service": True, "delivered_late_minutes": 30},
            {"shipment_id": "D-GSR", "carrier": "DHL", "billed_usd": 80.0, "is_guaranteed_service": True, "delivered_late_minutes": 40},
            {"shipment_id": "P-DUP", "carrier": "USPS", "billed_usd": 12.0, "is_duplicate_charge": True},
            {"shipment_id": "D-SUR", "carrier": "DHL", "billed_usd": 50.0, "disputed_surcharge_usd": 10.0},
        ]
    )
    by_sid = {t["shipment_id"]: t for t in report["carrier_claim_tickets"]}
    assert by_sid["U-GSR"]["claim_deadline_days"] == 15
    assert "UPS Billing Center" in by_sid["U-GSR"]["claim_deadline_guidance"]
    assert by_sid["F-GSR"]["claim_deadline_days"] == 15
    assert "FedEx Billing Online" in by_sid["F-GSR"]["claim_deadline_guidance"]
    assert by_sid["P-GSR"]["claim_deadline_days"] == 30
    assert "PS Form 3533" in by_sid["P-GSR"]["claim_deadline_guidance"]
    assert by_sid["D-GSR"]["claim_deadline_days"] == 14
    assert "DHL MyBill" in by_sid["D-GSR"]["claim_deadline_guidance"]
    assert by_sid["P-DUP"]["claim_deadline_days"] == 60
    assert by_sid["D-SUR"]["claim_deadline_days"] == 30


def test_status_state_machine_all_four_statuses() -> None:
    r_no_data = audit_shipping_invoices([])
    r_optimal = audit_shipping_invoices([{"carrier": "USPS", "billed_usd": 6.00}])
    r_opt_avail = audit_shipping_invoices(
        [
            {
                "carrier": "UPS",
                "billed_usd": 12.00,
                "optimal_alt_carrier": "USPS",
                "optimal_alt_cost_usd": 5.50,
            }
        ]
    )
    r_alert = audit_shipping_invoices(
        [
            {
                "carrier": "UPS",
                "billed_usd": 12.00,
                "disputed_surcharge_usd": 4.00,
            }
        ]
    )
    assert r_no_data["status"] == "NO_DATA"
    assert r_optimal["status"] == "OPTIMAL"
    assert r_opt_avail["status"] == "OPTIMIZATION_AVAILABLE"
    assert r_alert["status"] == "RECOVERY_ALERT"


def test_minimal_row_default_fallbacks_for_ids_tracking_carrier_and_citation() -> None:
    report = audit_shipping_invoices([{"billed_usd": 14.25}])
    row = report["audited_shipments"][0]
    assert row["shipment_id"] == "SHP-0001"
    assert row["tracking_number"] == "TRK-000001"
    assert row["carrier"] == "UNKNOWN"
    assert row["service"] == "Standard"
    assert row["citation"] == "[ship:1]"
    assert row["billed_cents"] == 1425
    assert row["dim_weight_lbs"] == 0
    assert row["actual_weight_ceil_lbs"] == 0
    assert row["billable_weight_lbs"] == 0
    assert row["primary_issue"] == "OPTIMAL"


def test_fractional_late_minutes_and_fractional_decimal_dimensions() -> None:
    # 11.5 * 8.5 * 5.5 = 537.625 cubic inches; 537.625 / 139 = 3.8678... -> ceil = 4 lb DIM
    report = audit_shipping_invoices(
        [
            {
                "shipment_id": "FRAC-1",
                "carrier": "FedEx",
                "service": "FedEx 2Day",
                "actual_weight_lbs": Decimal("1.25"),
                "length_in": Decimal("11.5"),
                "width_in": Decimal("8.5"),
                "height_in": Decimal("5.5"),
                "billed_usd": "34.50",
                "is_guaranteed_service": True,
                "delivered_late_minutes": 12.5,
            }
        ]
    )
    row = report["audited_shipments"][0]
    assert row["cubic_inches"] == 537.63  # rounded display from exact 537.625
    assert row["dim_weight_lbs"] == 4
    assert row["actual_weight_ceil_lbs"] == 2
    assert row["dim_penalty_lbs"] == 2
    assert row["delivered_late_minutes"] == 12.5
    assert row["primary_issue"] == "GSR_LATE_DELIVERY"
    assert row["claimable_refund_cents"] == 3450


def test_citations_deduplicated_when_shipment_emits_both_ticket_and_action() -> None:
    report = audit_shipping_invoices(
        [
            {
                "shipment_id": "BOTH-1",
                "carrier": "UPS",
                "actual_weight_lbs": 2.0,
                "length_in": 18,
                "width_in": 14,
                "height_in": 6,
                "billed_usd": 28.00,
                "disputed_surcharge_usd": 5.00,
                "rightsized_cost_usd": 12.00,
                "citation": "[ship:combo]",
            }
        ]
    )
    assert report["claim_ticket_count"] == 1
    assert report["packaging_rate_action_count"] == 1
    assert report["citations"] == ["[ship:combo]"]


def test_deterministic_tie_breaking_for_equal_refunds_and_equal_savings() -> None:
    batch = [
        {"shipment_id": "SHP-B", "tracking_number": "T2", "carrier": "UPS", "billed_usd": 20.0, "is_duplicate_charge": True, "citation": "[ship:2]"},
        {"shipment_id": "SHP-A", "tracking_number": "T1", "carrier": "FedEx", "billed_usd": 20.0, "is_duplicate_charge": True, "citation": "[ship:1]"},
        {"shipment_id": "OPT-B", "tracking_number": "T4", "carrier": "UPS", "billed_usd": 15.0, "optimal_alt_carrier": "USPS", "optimal_alt_cost_usd": 8.0, "citation": "[ship:4]"},
        {"shipment_id": "OPT-A", "tracking_number": "T3", "carrier": "DHL", "billed_usd": 15.0, "optimal_alt_carrier": "USPS", "optimal_alt_cost_usd": 8.0, "citation": "[ship:3]"},
    ]
    r1 = audit_shipping_invoices(batch)
    r2 = audit_shipping_invoices(list(reversed(batch)))

    assert [t["shipment_id"] for t in r1["carrier_claim_tickets"]] == ["SHP-A", "SHP-B"]
    assert [t["shipment_id"] for t in r2["carrier_claim_tickets"]] == ["SHP-A", "SHP-B"]
    assert [a["shipment_id"] for a in r1["packaging_rate_actions"]] == ["OPT-A", "OPT-B"]
    assert [a["shipment_id"] for a in r2["packaging_rate_actions"]] == ["OPT-A", "OPT-B"]

