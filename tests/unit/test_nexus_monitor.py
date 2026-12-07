"""Comprehensive unit tests for US 50-State (+DC) Economic Sales-Tax Nexus Monitor (`nexus_monitor.py`)."""
from __future__ import annotations

import ast
import copy
import random
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from omni_one.packs import nexus_monitor
from omni_one.packs.nexus_monitor import (
    NEXUS_DISCLAIMER,
    NEXUS_SCHEMA_VERSION,
    STATE_NEXUS_THRESHOLDS,
    SUPPORTED_NEXUS_RULES,
    audit_economic_nexus,
    make_demo_nexus_orders,
    render_nexus_markdown,
    render_nexus_terminal,
)

# ---------------------------------------------------------------------------
# 1. Public API, Stdlib-Only Contract & 51-Jurisdiction Registry
# ---------------------------------------------------------------------------


def test_public_api_constants_and_stdlib_only_contract() -> None:
    assert NEXUS_SCHEMA_VERSION == "nexus-1.0"
    assert SUPPORTED_NEXUS_RULES == (
        "NO_STATE_SALES_TAX",
        "SALES_ONLY",
        "SALES_OR_TXNS",
        "SALES_AND_TXNS",
    )
    assert isinstance(NEXUS_DISCLAIMER, str) and len(NEXUS_DISCLAIMER) > 20
    assert set(nexus_monitor.__all__) == {
        "NEXUS_SCHEMA_VERSION",
        "NEXUS_DISCLAIMER",
        "SUPPORTED_NEXUS_RULES",
        "STATE_NEXUS_THRESHOLDS",
        "make_demo_nexus_orders",
        "audit_economic_nexus",
        "render_nexus_terminal",
        "render_nexus_markdown",
    }

    # Verify nexus_monitor.py imports Python stdlib modules only and uses zero `# type: ignore`.
    src_path = Path(nexus_monitor.__file__).resolve()
    src_text = src_path.read_text(encoding="utf-8")
    assert "# type: ignore" not in src_text
    assert "datetime.UTC" not in src_text
    assert "datetime.utcnow" not in src_text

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


def test_state_nexus_thresholds_all_51_us_jurisdictions() -> None:
    expected_51 = {
        "AK", "AL", "AR", "AZ", "CA", "CO", "CT", "DC", "DE", "FL",
        "GA", "HI", "IA", "ID", "IL", "IN", "KS", "KY", "LA", "MA",
        "MD", "ME", "MI", "MN", "MO", "MS", "MT", "NC", "ND", "NE",
        "NH", "NJ", "NM", "NV", "NY", "OH", "OK", "OR", "PA", "RI",
        "SC", "SD", "TN", "TX", "UT", "VA", "VT", "WA", "WI", "WV",
        "WY",
    }
    assert len(STATE_NEXUS_THRESHOLDS) == 51
    assert set(STATE_NEXUS_THRESHOLDS.keys()) == expected_51

    nomad_states = {"AK", "DE", "MT", "NH", "OR"}
    sales_500k = {"CA", "TX", "NY"}
    sales_250k = {"AL", "MS"}
    sales_or_txns = {
        "AR", "CT", "DC", "GA", "HI", "IL", "KY", "MD", "MI", "MN",
        "NC", "NE", "NJ", "NV", "RI", "UT", "VT", "VA", "WV",
    }
    sales_only_100k = expected_51 - nomad_states - sales_500k - sales_250k - sales_or_txns
    assert len(sales_only_100k) == 22

    for code, meta in STATE_NEXUS_THRESHOLDS.items():
        assert isinstance(meta["name"], str) and len(meta["name"]) >= 4
        assert meta["rule"] in SUPPORTED_NEXUS_RULES
        rate = meta["avg_combined_rate_pct"]
        assert isinstance(rate, (int, float))

        if code in nomad_states:
            assert meta["rule"] == "NO_STATE_SALES_TAX"
            assert meta["sales_threshold_usd"] is None
            assert meta["txn_threshold"] is None
            assert rate == 0.0
        elif code == "NY":
            assert meta["rule"] == "SALES_AND_TXNS"
            assert meta["sales_threshold_usd"] == 500000
            assert meta["txn_threshold"] == 100
            assert 0.0 < rate < 15.0
        elif code in {"CA", "TX"}:
            assert meta["rule"] == "SALES_ONLY"
            assert meta["sales_threshold_usd"] == 500000
            assert meta["txn_threshold"] is None
            assert 0.0 < rate < 15.0
        elif code in sales_250k:
            assert meta["rule"] == "SALES_ONLY"
            assert meta["sales_threshold_usd"] == 250000
            assert meta["txn_threshold"] is None
            assert 0.0 < rate < 15.0
        elif code in sales_or_txns:
            assert meta["rule"] == "SALES_OR_TXNS"
            assert meta["sales_threshold_usd"] == 100000
            assert meta["txn_threshold"] == 200
            assert 0.0 < rate < 15.0
        else:
            assert code in sales_only_100k
            assert meta["rule"] == "SALES_ONLY"
            assert meta["sales_threshold_usd"] == 100000
            assert meta["txn_threshold"] is None
            assert 0.0 < rate < 15.0


# ---------------------------------------------------------------------------
# 2. Demo Dataset Determinism, Metrics & Exact Conservation
# ---------------------------------------------------------------------------


def test_demo_dataset_determinism_and_conservation() -> None:
    demo_a = make_demo_nexus_orders(seed=42, shop="Studio Crafted")
    demo_b = make_demo_nexus_orders(seed=42, shop="Studio Crafted")
    assert demo_a == demo_b
    assert len(demo_a) == 18

    rep_a = audit_economic_nexus(demo_a, registered_states=["NY"], shop="Studio Crafted")
    rep_b = audit_economic_nexus(demo_b, registered_states=["NY"], shop="Studio Crafted")
    assert rep_a == rep_b
    assert rep_a["sales_conservation_verified"] is True
    assert rep_a["sales_residual_cents"] == 0
    assert (
        sum(s["gross_sales_cents"] for s in rep_a["states"]) + rep_a["unmapped_sales_cents"]
        == rep_a["total_gross_sales_cents"]
    )
    assert (
        sum(s["order_count"] for s in rep_a["states"]) + rep_a["unmapped_order_count"]
        == rep_a["total_orders"]
    )

    # Alternate seeds stay deterministic and preserve core trigger/approaching demo buckets.
    demo_99 = make_demo_nexus_orders(seed=99, shop="Studio Crafted")
    assert demo_99 == make_demo_nexus_orders(seed=99, shop="Studio Crafted")
    assert demo_99 != demo_a
    rep_99 = audit_economic_nexus(demo_99, registered_states=["NY"], shop="Studio Crafted")
    assert rep_99["sales_conservation_verified"] is True
    assert set(rep_99["triggered_states"]) == {"FL", "GA"}
    assert set(rep_99["approaching_states"]) == {"WA", "PA"}
    assert rep_99["registered_states"] == ["NY"]
    assert rep_99["exempt_states"] == ["OR"]


def test_demo_exact_status_buckets_and_exposure() -> None:
    orders = make_demo_nexus_orders(seed=42, shop="Studio Crafted")
    rep = audit_economic_nexus(orders, registered_states=["NY"], shop="Studio Crafted")

    assert rep["schema_version"] == NEXUS_SCHEMA_VERSION
    assert rep["shop"] == "Studio Crafted"
    assert rep["jurisdiction_count"] == 51
    assert rep["active_state_count"] == 9
    assert rep["total_gross_sales_cents"] == 94_540_000
    assert rep["total_gross_sales_usd"] == 945_400.0
    assert rep["total_taxable_sales_cents"] == 91_682_000
    assert rep["total_taxable_sales_usd"] == 916_820.0
    assert rep["total_orders"] == 2126
    assert rep["triggered_states"] == ["FL", "GA"]
    assert rep["triggered_count"] == 2
    assert rep["approaching_states"] == ["WA", "PA"]
    assert rep["approaching_count"] == 2
    assert rep["monitor_states"] == ["CO"]
    assert rep["registered_states"] == ["NY"]
    assert rep["safe_states"] == ["CA", "TX"]
    assert rep["exempt_states"] == ["OR"]
    assert rep["overall_status"] == "ACTION_REQUIRED"
    assert rep["deterministic"] is True
    assert rep["offline"] is True
    assert rep["free"] is True

    # Exact exposure: FL ($114,200 * 7.02% = $8,016.84) + GA ($91,800 * 7.38% = $6,774.84) = $14,791.68
    by_state = {s["state"]: s for s in rep["states"]}
    assert by_state["FL"]["estimated_exposure_cents"] == 801_684
    assert by_state["GA"]["estimated_exposure_cents"] == 677_484
    assert rep["total_estimated_exposure_cents"] == 1_479_168
    assert rep["total_estimated_exposure_usd"] == 14_791.68

    # Non-triggered states always carry $0 exposure
    for code in ("WA", "PA", "CO", "NY", "CA", "TX", "OR"):
        assert by_state[code]["estimated_exposure_cents"] == 0
        assert by_state[code]["estimated_exposure_usd"] == 0.0

    # Without registered_states, NY (SALES_AND_TXNS: $185.2k < $500k, 412 >= 100 txns) is SAFE, not TRIGGERED
    rep_unreg = audit_economic_nexus(orders, shop="Studio Crafted")
    assert rep_unreg["triggered_states"] == ["FL", "GA"]
    assert rep_unreg["registered_states"] == []
    by_state_unreg = {s["state"]: s for s in rep_unreg["states"]}
    assert by_state_unreg["NY"]["status"] == "SAFE"
    assert by_state_unreg["NY"]["estimated_exposure_cents"] == 0


# ---------------------------------------------------------------------------
# 3. Statutory Rule Families (SALES_ONLY, SALES_OR_TXNS, SALES_AND_TXNS, NOMAD)
# ---------------------------------------------------------------------------


def test_sales_only_rule_exact_threshold_and_exposure() -> None:
    # FL ($100k SALES_ONLY): high txn count (500 orders) with $50k sales does NOT trigger
    rep_low = audit_economic_nexus(
        [{"state": "FL", "gross_sales_usd": 50000.0, "order_count": 500}]
    )
    fl_low = rep_low["states"][0]
    assert fl_low["status"] == "MONITOR"
    assert fl_low["txn_pct_of_threshold"] is None
    assert fl_low["remaining_txns"] is None
    assert fl_low["estimated_exposure_cents"] == 0

    # Exact $99,999.99 is still APPROACHING with 1 cent remaining
    rep_edge = audit_economic_nexus(
        [{"state": "FL", "gross_sales_usd": 99999.99, "order_count": 10}]
    )
    fl_edge = rep_edge["states"][0]
    assert fl_edge["status"] == "APPROACHING"
    assert fl_edge["remaining_sales_cents"] == 1
    assert fl_edge["remaining_sales_usd"] == 0.01
    assert fl_edge["estimated_exposure_cents"] == 0

    # Exact $100,000.00 triggers SALES_ONLY; exposure computed on taxable_sales_cents
    rep_hit = audit_economic_nexus(
        [{"state": "FL", "gross_sales_usd": 100000.00, "taxable_sales_usd": 80000.00, "order_count": 10}]
    )
    fl_hit = rep_hit["states"][0]
    assert fl_hit["status"] == "TRIGGERED"
    assert fl_hit["remaining_sales_cents"] == 0
    assert fl_hit["sales_pct_of_threshold"] == 100.0
    assert fl_hit["estimated_exposure_cents"] == 561_600  # $80,000 * 7.02% = $5,616.00
    assert fl_hit["estimated_exposure_usd"] == 5616.0

    # AL ($250k) and CA ($500k) higher revenue thresholds
    rep_high = audit_economic_nexus(
        [
            {"state": "AL", "gross_sales_usd": 250000.0, "order_count": 12},
            {"state": "CA", "gross_sales_usd": 450000.0, "order_count": 900},
        ]
    )
    by_st = {s["state"]: s for s in rep_high["states"]}
    assert by_st["AL"]["status"] == "TRIGGERED"
    assert by_st["CA"]["status"] == "APPROACHING"
    assert by_st["CA"]["sales_pct_of_threshold"] == 90.0
    assert by_st["CA"]["remaining_sales_usd"] == 50000.0


def test_sales_or_txns_rule_triggers_on_either_sales_or_transactions() -> None:
    # GA ($100k OR 200 txns): triggers via 200 orders even with low sales
    rep_txn = audit_economic_nexus(
        [{"state": "GA", "gross_sales_usd": 12000.0, "order_count": 200}]
    )
    ga_txn = rep_txn["states"][0]
    assert ga_txn["status"] == "TRIGGERED"
    assert ga_txn["sales_pct_of_threshold"] == 12.0
    assert ga_txn["txn_pct_of_threshold"] == 100.0
    assert ga_txn["max_threshold_pct"] == 100.0
    assert ga_txn["remaining_txns"] == 0
    assert ga_txn["estimated_exposure_cents"] == 88_560  # $12,000 * 7.38% = $885.60

    # DC ($100k OR 200 txns): triggers via $100k sales even with 4 orders
    rep_sales = audit_economic_nexus(
        [{"state": "DC", "gross_sales_usd": 100000.0, "order_count": 4}]
    )
    dc_sales = rep_sales["states"][0]
    assert dc_sales["status"] == "TRIGGERED"
    assert dc_sales["sales_pct_of_threshold"] == 100.0
    assert dc_sales["txn_pct_of_threshold"] == 2.0
    assert dc_sales["estimated_exposure_cents"] == 600_000  # $100,000 * 6.00% = $6,000.00

    # IL ($100k OR 200 txns): 199 orders and $75k -> APPROACHING (99.5% of txns)
    rep_near = audit_economic_nexus(
        [{"state": "IL", "gross_sales_usd": 75000.0, "order_count": 199}]
    )
    il_near = rep_near["states"][0]
    assert il_near["status"] == "APPROACHING"
    assert il_near["remaining_txns"] == 1
    assert il_near["remaining_sales_usd"] == 25000.0
    assert il_near["estimated_exposure_cents"] == 0


def test_sales_and_txns_rule_ny_requires_both_thresholds() -> None:
    # 1. Sales >= $500k BUT only 99 txns -> NOT TRIGGERED (APPROACHING because both >= 80%)
    rep_short_txns = audit_economic_nexus(
        [{"state": "NY", "gross_sales_usd": 600000.0, "order_count": 99}]
    )
    ny1 = rep_short_txns["states"][0]
    assert ny1["status"] == "APPROACHING"
    assert ny1["threshold_exceeded"] is False
    assert ny1["remaining_txns"] == 1
    assert ny1["estimated_exposure_cents"] == 0

    # 2. Txns >= 100 BUT sales $499,999.99 -> NOT TRIGGERED (APPROACHING because both >= 80%)
    rep_short_sales = audit_economic_nexus(
        [{"state": "NY", "gross_sales_usd": 499999.99, "order_count": 250}]
    )
    ny2 = rep_short_sales["states"][0]
    assert ny2["status"] == "APPROACHING"
    assert ny2["threshold_exceeded"] is False
    assert ny2["remaining_sales_cents"] == 1
    assert ny2["estimated_exposure_cents"] == 0

    # 3. Sales >= $500k BUT only 40 txns (40% < 50%) -> SAFE
    rep_low_txns = audit_economic_nexus(
        [{"state": "NY", "gross_sales_usd": 650000.0, "order_count": 40}]
    )
    ny3 = rep_low_txns["states"][0]
    assert ny3["status"] == "SAFE"
    assert ny3["effective_threshold_pct"] == 40.0
    assert ny3["max_threshold_pct"] == 130.0
    assert ny3["estimated_exposure_cents"] == 0

    # 4. Txns >= 100 BUT only $260k sales (52%) -> MONITOR
    rep_mid_sales = audit_economic_nexus(
        [{"state": "NY", "gross_sales_usd": 260000.0, "order_count": 180}]
    )
    ny4 = rep_mid_sales["states"][0]
    assert ny4["status"] == "MONITOR"
    assert ny4["effective_threshold_pct"] == 52.0
    assert ny4["estimated_exposure_cents"] == 0

    # 5. BOTH >= $500,000 AND >= 100 txns -> TRIGGERED with exact 8.53% exposure
    rep_both = audit_economic_nexus(
        [{"state": "NY", "gross_sales_usd": 500000.0, "order_count": 100}]
    )
    ny5 = rep_both["states"][0]
    assert ny5["status"] == "TRIGGERED"
    assert ny5["threshold_exceeded"] is True
    assert ny5["estimated_exposure_cents"] == 4_265_000  # $500,000 * 8.53% = $42,650.00
    assert ny5["estimated_exposure_usd"] == 42650.0
    assert rep_both["overall_status"] == "ACTION_REQUIRED"


def test_nomad_no_state_sales_tax_exempt_all_five_states() -> None:
    orders = [
        {"state": code, "gross_sales_usd": 1_250_000.0, "order_count": 5000}
        for code in ("AK", "DE", "MT", "NH", "OR")
    ]
    rep = audit_economic_nexus(orders, registered_states=["OR"])
    assert rep["active_state_count"] == 5
    assert rep["overall_status"] == "COMPLIANT"
    assert rep["triggered_count"] == 0
    assert rep["approaching_count"] == 0
    assert rep["total_estimated_exposure_cents"] == 0
    assert set(rep["exempt_states"]) == {"AK", "DE", "MT", "NH", "OR"}
    assert rep["registration_queue"] == []
    for st in rep["states"]:
        assert st["status"] == "EXEMPT_NO_SALES_TAX"
        assert st["sales_pct_of_threshold"] is None
        assert st["txn_pct_of_threshold"] is None
        assert st["remaining_sales_cents"] is None
        assert st["remaining_txns"] is None
        assert st["estimated_exposure_cents"] == 0


# ---------------------------------------------------------------------------
# 4. Registration Suppression, Threshold Boundaries & Status Transitions
# ---------------------------------------------------------------------------


def test_registered_states_suppresses_triggered_and_zeroes_exposure() -> None:
    orders = make_demo_nexus_orders(seed=42)
    # Register both previously triggered states (using lowercase + full name) plus NY
    rep = audit_economic_nexus(
        orders,
        registered_states=["fl", "Georgia", "NY"],
    )
    assert rep["triggered_count"] == 0
    assert rep["triggered_states"] == []
    assert rep["total_estimated_exposure_cents"] == 0
    assert rep["total_estimated_exposure_usd"] == 0.0
    assert rep["overall_status"] == "APPROACHING_THRESHOLD"
    assert set(rep["registered_states"]) == {"FL", "GA", "NY"}

    by_st = {s["state"]: s for s in rep["states"]}
    assert by_st["FL"]["status"] == "REGISTERED"
    assert by_st["FL"]["threshold_exceeded"] is True
    assert by_st["FL"]["estimated_exposure_cents"] == 0
    assert by_st["GA"]["status"] == "REGISTERED"
    assert by_st["GA"]["threshold_exceeded"] is True
    assert by_st["GA"]["estimated_exposure_cents"] == 0

    # Registration queue now only contains WA and PA (PROACTIVE)
    assert [q["state"] for q in rep["registration_queue"]] == ["WA", "PA"]
    assert all(q["urgency"] == "PROACTIVE" for q in rep["registration_queue"])

    # Also register WA and PA -> fully COMPLIANT
    rep_full = audit_economic_nexus(orders, registered_states=["FL", "GA", "WA", "PA", "NY"])
    assert rep_full["overall_status"] == "COMPLIANT"
    assert rep_full["registration_queue"] == []
    assert rep_full["total_estimated_exposure_cents"] == 0


def test_approaching_threshold_exact_boundaries_79_9_vs_80_0() -> None:
    # Default approaching_pct=80.0
    rep_799 = audit_economic_nexus([{"state": "WA", "gross_sales_usd": 79900.0, "order_count": 50}])
    assert rep_799["states"][0]["sales_pct_of_threshold"] == 79.9
    assert rep_799["states"][0]["status"] == "MONITOR"
    assert rep_799["overall_status"] == "COMPLIANT"

    # $79,999.99 is 79.99999% — exact Decimal comparison prevents rounding false positive to 80.00%
    rep_79999 = audit_economic_nexus([{"state": "WA", "gross_sales_usd": 79999.99, "order_count": 50}])
    assert rep_79999["states"][0]["status"] == "MONITOR"

    # Exact $80,000.00 (80.0%) triggers APPROACHING
    rep_800 = audit_economic_nexus([{"state": "WA", "gross_sales_usd": 80000.0, "order_count": 50}])
    assert rep_800["states"][0]["sales_pct_of_threshold"] == 80.0
    assert rep_800["states"][0]["status"] == "APPROACHING"
    assert rep_800["overall_status"] == "APPROACHING_THRESHOLD"

    # Transaction approaching boundary on GA (200 txns): 159 (79.5%) vs 160 (80.0%)
    rep_ga_159 = audit_economic_nexus([{"state": "GA", "gross_sales_usd": 10000.0, "order_count": 159}])
    assert rep_ga_159["states"][0]["status"] == "MONITOR"
    rep_ga_160 = audit_economic_nexus([{"state": "GA", "gross_sales_usd": 10000.0, "order_count": 160}])
    assert rep_ga_160["states"][0]["status"] == "APPROACHING"

    # Custom approaching_pct=70.0
    rep_custom = audit_economic_nexus(
        [
            {"state": "WA", "gross_sales_usd": 70000.0, "order_count": 50},
            {"state": "PA", "gross_sales_usd": 69999.99, "order_count": 50},
        ],
        approaching_pct=70.0,
    )
    by_st = {s["state"]: s for s in rep_custom["states"]}
    assert by_st["WA"]["status"] == "APPROACHING"
    assert by_st["PA"]["status"] == "MONITOR"


def test_monitor_and_safe_band_boundaries() -> None:
    rep = audit_economic_nexus(
        [
            {"state": "CO", "gross_sales_usd": 50000.00, "order_count": 80},
            {"state": "OH", "gross_sales_usd": 49999.99, "order_count": 80},
        ]
    )
    by_st = {s["state"]: s for s in rep["states"]}
    assert by_st["CO"]["status"] == "MONITOR"
    assert by_st["OH"]["status"] == "SAFE"
    assert rep["overall_status"] == "COMPLIANT"


# ---------------------------------------------------------------------------
# 5. State Normalization, Unmapped Conservation & Input Shapes
# ---------------------------------------------------------------------------


def test_state_code_and_full_name_normalization_and_dc_aliases() -> None:
    orders = [
        {"state": "ca", "gross_sales_usd": 20000.0, "order_count": 10},
        {"state": "California", "gross_sales_usd": 30000.0, "order_count": 15},
        {"state": "US-CA", "gross_sales_usd": 10000.0, "order_count": 5},
        {"state": "District of Columbia", "gross_sales_usd": 40000.0, "order_count": 50},
        {"state": "Washington, D.C.", "gross_sales_usd": 35000.0, "order_count": 80},
        {"state": "Washington DC", "gross_sales_usd": 30000.0, "order_count": 75},
        {"state": "Washington", "gross_sales_usd": 85000.0, "order_count": 100},
    ]
    rep = audit_economic_nexus(orders)
    assert rep["active_state_count"] == 3
    assert rep["unmapped_sales_cents"] == 0
    assert rep["unmapped_order_count"] == 0
    assert rep["sales_conservation_verified"] is True

    by_st = {s["state"]: s for s in rep["states"]}
    assert by_st["CA"]["gross_sales_usd"] == 60000.0
    assert by_st["CA"]["order_count"] == 30
    assert by_st["DC"]["gross_sales_usd"] == 105000.0
    assert by_st["DC"]["order_count"] == 205
    assert by_st["DC"]["status"] == "TRIGGERED"
    assert by_st["WA"]["gross_sales_usd"] == 85000.0
    assert by_st["WA"]["order_count"] == 100
    assert by_st["WA"]["status"] == "APPROACHING"


def test_unmapped_international_and_blank_orders_exact_conservation() -> None:
    orders = [
        {"state": "FL", "gross_sales_usd": 110000.25, "order_count": 150, "citation": "[orders:fl]"},
        {"state": "Canada", "gross_sales_usd": 14500.50, "order_count": 32, "citation": "[orders:ca_intl]"},
        {"state": "ON", "gross_sales_usd": 3200.75, "order_count": 9},
        {"state": "UK", "gross_sales_usd": 8900.10, "order_count": 18},
        {"state": "PR", "gross_sales_usd": 1200.00, "order_count": 4},
        {"state": "", "gross_sales_usd": 450.40, "order_count": 2},
        {"state": None, "gross_sales_usd": 250.00, "order_count": 1},
    ]
    rep = audit_economic_nexus(orders)
    assert rep["active_state_count"] == 1
    assert rep["sales_conservation_verified"] is True
    assert rep["sales_residual_cents"] == 0
    assert rep["mapped_gross_sales_cents"] == 11_000_025
    assert rep["unmapped_sales_cents"] == 2_850_175
    assert rep["unmapped_sales_usd"] == 28501.75
    assert rep["unmapped_order_count"] == 66
    assert rep["total_gross_sales_cents"] == 13_850_200
    assert rep["total_orders"] == 216
    assert (
        sum(s["gross_sales_cents"] for s in rep["states"]) + rep["unmapped_sales_cents"]
        == rep["total_gross_sales_cents"]
    )
    assert (
        sum(s["order_count"] for s in rep["states"]) + rep["unmapped_order_count"]
        == rep["total_orders"]
    )
    assert set(rep["unmapped_destinations"]) == {"Canada", "ON", "PR", "UK", "UNKNOWN"}


def test_dict_input_formats_orders_key_states_list_states_map_and_single_record() -> None:
    # 1. Dict with "orders" list & inferred shop
    rep_orders_dict = audit_economic_nexus(
        {
            "shop": "Atelier North",
            "orders": [
                {"state": "FL", "gross_sales_usd": 105000.0, "order_count": 80},
            ],
        }
    )
    assert rep_orders_dict["shop"] == "Atelier North"
    assert rep_orders_dict["triggered_states"] == ["FL"]

    # 2. Dict with "states" list
    rep_states_list = audit_economic_nexus(
        {
            "states": [
                {"state": "WA", "gross_sales_usd": 85000.0, "order_count": 90},
            ]
        }
    )
    assert rep_states_list["approaching_states"] == ["WA"]

    # 3. Dict with "states" mapping {code: record}
    states_map_input = {
        "states": {
            "FL": {"gross_sales_usd": 120000.0, "order_count": 100},
            "OR": {"gross_sales_usd": 40000.0, "order_count": 50},
        }
    }
    snapshot = copy.deepcopy(states_map_input)
    rep_states_map = audit_economic_nexus(states_map_input)
    assert states_map_input == snapshot  # no mutation
    assert rep_states_map["triggered_states"] == ["FL"]
    assert rep_states_map["exempt_states"] == ["OR"]

    # 4. Single order dict
    rep_single = audit_economic_nexus({"state": "TX", "gross_sales_usd": 50000.0})
    assert rep_single["active_state_count"] == 1
    assert rep_single["total_orders"] == 1  # default order_count=1
    assert rep_single["states"][0]["state"] == "TX"


def test_empty_orders_returns_no_data() -> None:
    for empty_input in ([], {"orders": []}, {"states": []}, {}):
        rep = audit_economic_nexus(empty_input)
        assert rep["overall_status"] == "NO_DATA"
        assert rep["active_state_count"] == 0
        assert rep["jurisdiction_count"] == 51
        assert rep["total_gross_sales_cents"] == 0
        assert rep["total_gross_sales_usd"] == 0.0
        assert rep["total_orders"] == 0
        assert rep["total_estimated_exposure_cents"] == 0
        assert rep["sales_conservation_verified"] is True
        assert rep["states"] == []
        assert rep["registration_queue"] == []


# ---------------------------------------------------------------------------
# 6. Non-Mutation, Exact Decimal Precision, Sorting & Queue Details
# ---------------------------------------------------------------------------


def test_pure_sidecar_non_mutation() -> None:
    orders = make_demo_nexus_orders(seed=42)
    reg_states = ["NY", "CA"]
    orders_before = copy.deepcopy(orders)
    reg_before = copy.deepcopy(reg_states)

    rep = audit_economic_nexus(orders, registered_states=reg_states, shop="Zero Mutate")
    rep_before = copy.deepcopy(rep)

    _ = render_nexus_terminal(rep)
    _ = render_nexus_markdown(rep)

    assert orders == orders_before
    assert reg_states == reg_before
    assert rep == rep_before


def test_exact_decimal_cent_precision_and_half_up_rounding() -> None:
    # Classic IEEE-754 traps: 0.1 + 0.2, 19.99 * 3, and exact half-cent exposure rounding
    # TX rate = 8.20%: taxable = $500,000.05 -> 50_000_005 * 8.20 / 100 = 4_100_000.41 -> 4_100_000c
    # PA rate = 6.34%: taxable = $100,000.25 -> 10_000_025 * 6.34 / 100 = 634_001.585 -> 634_002c
    # Exact half-cent test: CO rate = 7.81%, taxable = $100,000.50?
    #   Let's use HI rate = 4.50% -> taxable = $100,000.11 (10_000_011c)
    #   10_000_011 * 4.50 / 100 = 450_000.495 -> 450_000c
    #   taxable = $100,000.33 (10_000_033c) -> 10_000_033 * 4.50 / 100 = 450_001.485 -> 450_001c
    #   IN rate = 7.00%: taxable = $100,000.50 (10_000_050c) -> 700_003.5 -> ROUND_HALF_UP = 700_004c!
    orders = [
        {"state": "IN", "gross_sales_usd": 50000.10, "order_count": 10},
        {"state": "IN", "gross_sales_usd": 50000.20, "order_count": 10},
        {"state": "IN", "gross_sales_usd": 0.20, "order_count": 1},
    ]
    rep = audit_economic_nexus(orders)
    ind = rep["states"][0]
    assert ind["gross_sales_cents"] == 10_000_050
    assert ind["gross_sales_usd"] == 100000.5
    # 10_000_050 * 7.00 / 100 = 700_003.5 cents -> ROUND_HALF_UP => 700_004 cents ($7,000.04)
    assert ind["estimated_exposure_cents"] == 700_004
    assert ind["estimated_exposure_usd"] == 7000.04
    assert rep["sales_conservation_verified"] is True


def test_deterministic_sorting_priority_and_tie_breaking() -> None:
    # Construct all 6 statuses plus exact percentage ties to verify deterministic ordering
    orders = [
        {"state": "OR", "gross_sales_usd": 90000.0, "order_count": 50},   # EXEMPT_NO_SALES_TAX
        {"state": "DE", "gross_sales_usd": 90000.0, "order_count": 50},   # EXEMPT_NO_SALES_TAX (DE before OR)
        {"state": "TX", "gross_sales_usd": 100000.0, "order_count": 50},  # SAFE (20%)
        {"state": "CA", "gross_sales_usd": 100000.0, "order_count": 50},  # SAFE (20%, CA before TX)
        {"state": "NY", "gross_sales_usd": 200000.0, "order_count": 50},  # REGISTERED
        {"state": "OH", "gross_sales_usd": 60000.0, "order_count": 50},   # MONITOR (60%)
        {"state": "CO", "gross_sales_usd": 60000.0, "order_count": 50},   # MONITOR (60%, CO before OH)
        {"state": "PA", "gross_sales_usd": 85000.0, "order_count": 50},   # APPROACHING (85%)
        {"state": "WA", "gross_sales_usd": 90000.0, "order_count": 50},   # APPROACHING (90%, WA before PA)
        {"state": "AZ", "gross_sales_usd": 110000.0, "order_count": 50},  # TRIGGERED (110%)
        {"state": "FL", "gross_sales_usd": 130000.0, "order_count": 50},  # TRIGGERED (130%, FL before AZ)
    ]
    rep = audit_economic_nexus(orders, registered_states=["NY"])
    ordered_codes = [s["state"] for s in rep["states"]]
    assert ordered_codes == ["FL", "AZ", "WA", "PA", "CO", "OH", "NY", "CA", "TX", "DE", "OR"]


def test_registration_queue_ordering_actions_and_citations() -> None:
    orders = [
        {"order_id": "A1", "state": "FL", "gross_sales_usd": 60000.0, "order_count": 60, "citation": "[orders:fl:1]"},
        {"order_id": "A2", "state": "FL", "gross_sales_usd": 55000.0, "order_count": 55, "citation": "[orders:fl:2]"},
        {"order_id": "A3", "state": "FL", "gross_sales_usd": 5000.0, "order_count": 5, "citation": "[orders:fl:2]"},
        {"order_id": "B1", "state": "WA", "gross_sales_usd": 84000.0, "order_count": 90},
        {"order_id": "C1", "state": "CA", "gross_sales_usd": 40000.0, "order_count": 30},
    ]
    rep = audit_economic_nexus(orders)
    queue = rep["registration_queue"]
    assert len(queue) == 2
    assert queue[0]["priority"] == 1
    assert queue[0]["state"] == "FL"
    assert queue[0]["urgency"] == "IMMEDIATE"
    assert queue[0]["citations"] == ["[orders:fl:1]", "[orders:fl:2]"]
    assert "Florida" in queue[0]["action"]
    assert queue[0]["estimated_exposure_cents"] > 0

    assert queue[1]["priority"] == 2
    assert queue[1]["state"] == "WA"
    assert queue[1]["urgency"] == "PROACTIVE"
    assert queue[1]["citations"] == ["[orders:B1]"]
    assert queue[1]["remaining_sales_usd"] == 16000.0
    assert "$16,000.00" in queue[1]["action"]


def test_taxable_sales_default_and_exempt_wholesale_override() -> None:
    # Default taxable_sales_usd == gross_sales_usd
    rep_default = audit_economic_nexus([{"state": "FL", "gross_sales_usd": 100000.0, "order_count": 20}])
    assert rep_default["states"][0]["taxable_sales_cents"] == 10_000_000
    assert rep_default["states"][0]["estimated_exposure_cents"] == 702_000

    # 100% resale/wholesale exempt -> TRIGGERED on gross sales, $0 exposure on taxable sales
    rep_exempt = audit_economic_nexus(
        [{"state": "FL", "gross_sales_usd": 120000.0, "taxable_sales_usd": 0.0, "order_count": 20}]
    )
    assert rep_exempt["states"][0]["status"] == "TRIGGERED"
    assert rep_exempt["states"][0]["taxable_sales_cents"] == 0
    assert rep_exempt["states"][0]["estimated_exposure_cents"] == 0


# ---------------------------------------------------------------------------
# 7. Strict Validation & Error Handling
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_orders,kwargs",
    [
        ([{"state": "FL", "gross_sales_usd": float("nan")}], {}),
        ([{"state": "FL", "gross_sales_usd": float("inf")}], {}),
        ([{"state": "FL", "gross_sales_usd": float("-inf")}], {}),
        ([{"state": "FL", "gross_sales_usd": -100.0}], {}),
        ([{"state": "FL", "gross_sales_usd": True}], {}),
        ([{"state": "FL", "gross_sales_usd": Decimal("NaN")}], {}),
        ([{"state": "FL", "gross_sales_usd": 100.0, "taxable_sales_usd": -1.0}], {}),
        ([{"state": "FL", "gross_sales_usd": 100.0, "taxable_sales_usd": float("inf")}], {}),
        ([{"state": "FL", "gross_sales_usd": 100.0, "order_count": -1}], {}),
        ([{"state": "FL", "gross_sales_usd": 100.0, "order_count": 2.5}], {}),
        ([{"state": "FL", "gross_sales_usd": 100.0, "order_count": True}], {}),
        ([{"state": "FL", "gross_sales_usd": 100.0, "order_count": float("nan")}], {}),
        ([{"state": "FL", "gross_sales_usd": 100.0}], {"approaching_pct": 0.0}),
        ([{"state": "FL", "gross_sales_usd": 100.0}], {"approaching_pct": -10.0}),
        ([{"state": "FL", "gross_sales_usd": 100.0}], {"approaching_pct": 100.0}),
        ([{"state": "FL", "gross_sales_usd": 100.0}], {"approaching_pct": 120.0}),
        ([{"state": "FL", "gross_sales_usd": 100.0}], {"approaching_pct": float("nan")}),
        ([{"state": "FL", "gross_sales_usd": 100.0}], {"approaching_pct": float("inf")}),
        ([{"state": "FL", "gross_sales_usd": 100.0}], {"approaching_pct": True}),
        ("not-a-list", {}),
        (["not-a-dict"], {}),
        ({"orders": "not-a-list"}, {}),
        ({"states": 123}, {}),
        ({"unrelated_key": 1}, {}),
        ([], {"registered_states": "NY"}),
        ([], {"registered_states": [123]}),
    ],
)
def test_strict_validation_rejects_nan_inf_negative_bool_and_invalid_inputs(
    bad_orders: Any, kwargs: dict[str, Any]
) -> None:
    with pytest.raises(ValueError):
        audit_economic_nexus(bad_orders, **kwargs)


# ---------------------------------------------------------------------------
# 8. Terminal & Markdown Renderers + Sanitization
# ---------------------------------------------------------------------------


def test_terminal_and_markdown_renderers_complete_and_sanitized() -> None:
    orders = make_demo_nexus_orders(seed=42, shop="Craft\nCo | LLC")
    orders.append(
        {
            "state": "Canada | ON\nLine2",
            "gross_sales_usd": 5250.0,
            "order_count": 14,
            "citation": "[orders:intl|ca\nrow1]",
        }
    )
    rep = audit_economic_nexus(orders, registered_states=["NY"], shop="Craft\nCo | LLC")

    term = render_nexus_terminal(rep)
    md = render_nexus_markdown(rep)

    # Terminal checks
    assert "OMNI-ONE US 50-STATE (+DC) ECONOMIC NEXUS MONITOR" in term
    assert "Craft Co | LLC" in term
    assert "ACTION_REQUIRED" in term
    assert "VERIFIED (0c residual)" in term
    assert "FL" in term and "GA" in term and "WA" in term and "PA" in term
    assert "NO_STATE_SALES_TAX" in term
    assert "$14,791.68" in term
    assert "UNMAPPED / NON-US DESTINATIONS" in term
    assert "DISCLAIMER:" in term
    assert term.endswith("\n")

    # Markdown checks + pipe/newline injection safety
    assert "## Omni-One US 50-State (+DC) Economic Nexus Monitor: Craft Co \\| LLC (`ACTION_REQUIRED`)" in md
    assert "### 1. State-by-State Economic Nexus Matrix" in md
    assert "### 2. Prioritized Registration Queue" in md
    assert "### 3. Unmapped / Non-US Destinations (Conserved)" in md
    assert "Canada \\| ON Line2" in md
    assert "**`$14,791.68`**" in md
    assert md.endswith("\n")
    # Every GFM table row must have consistent unescaped pipe boundaries (no injected raw newlines)
    for line in md.splitlines():
        if line.startswith("|"):
            assert "\r" not in line
            assert line.endswith("|")

    # Empty NO_DATA report renders cleanly in both renderers
    empty_rep = audit_economic_nexus([])
    empty_term = render_nexus_terminal(empty_rep)
    empty_md = render_nexus_markdown(empty_rep)
    assert "NO_DATA" in empty_term
    assert "No active US jurisdiction sales recorded." in empty_term
    assert "NO_DATA" in empty_md
    assert "_No active US jurisdiction sales recorded._" in empty_md


# ---------------------------------------------------------------------------
# 9. Randomized 50-State Conservation & Invariant Property Test
# ---------------------------------------------------------------------------


def test_randomized_50_state_conservation_property() -> None:
    rng = random.Random(20261207)
    all_codes = sorted(STATE_NEXUS_THRESHOLDS.keys())
    intl_dests = ["Canada", "UK", "Germany", "Australia", "JP", ""]

    for _trial in range(50):
        n_rows = rng.randint(1, 35)
        rows: list[dict[str, Any]] = []
        for i in range(n_rows):
            is_intl = rng.random() < 0.15
            dest = rng.choice(intl_dests) if is_intl else rng.choice(all_codes)
            gross_cents = rng.randint(0, 25_000_000)
            taxable_cents = rng.randint(0, gross_cents)
            rows.append(
                {
                    "order_id": f"R-{i}",
                    "state": dest,
                    "gross_sales_usd": float(Decimal(gross_cents) / Decimal(100)),
                    "taxable_sales_usd": float(Decimal(taxable_cents) / Decimal(100)),
                    "order_count": rng.randint(0, 120),
                }
            )
        reg = rng.sample(all_codes, k=rng.randint(0, 6))
        rep = audit_economic_nexus(rows, registered_states=reg)

        # Exact determinism
        assert rep == audit_economic_nexus(rows, registered_states=reg)

        # Exact mathematical conservation of dollars and orders
        assert rep["sales_conservation_verified"] is True
        assert rep["sales_residual_cents"] == 0
        assert (
            sum(s["gross_sales_cents"] for s in rep["states"]) + rep["unmapped_sales_cents"]
            == rep["total_gross_sales_cents"]
        )
        assert (
            sum(s["taxable_sales_cents"] for s in rep["states"]) + rep["unmapped_taxable_sales_cents"]
            == rep["total_taxable_sales_cents"]
        )
        assert (
            sum(s["order_count"] for s in rep["states"]) + rep["unmapped_order_count"]
            == rep["total_orders"]
        )

        # Exposure invariant: only unregistered TRIGGERED states can have > 0 exposure
        total_exp = 0
        for st in rep["states"]:
            if st["status"] != "TRIGGERED":
                assert st["estimated_exposure_cents"] == 0
            else:
                assert st["registered"] is False
                assert st["rule"] != "NO_STATE_SALES_TAX"
                assert st["estimated_exposure_cents"] >= 0
            total_exp += st["estimated_exposure_cents"]
        assert total_exp == rep["total_estimated_exposure_cents"]
