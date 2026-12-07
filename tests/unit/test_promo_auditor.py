"""Comprehensive unit tests for Promo, Coupon & Discount-Stacking Margin Auditor (`promo_auditor.py`)."""
from __future__ import annotations

import ast
import copy
import math
import random
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

import pytest

from omni_one.packs import promo_auditor
from omni_one.packs.promo_auditor import (
    PROMO_ACTION_TYPES,
    PROMO_AUDIT_STATUSES,
    PROMO_SCHEMA_VERSION,
    PROMO_VERDICTS,
    audit_promo_margins,
    make_demo_promo_orders,
    render_promo_markdown,
    render_promo_terminal,
)

# ---------------------------------------------------------------------------
# 1. Public API, Constants, Stdlib-Only & Zero Type-Ignore Contract
# ---------------------------------------------------------------------------


def test_public_api_constants_and_stdlib_only_contract() -> None:
    assert PROMO_SCHEMA_VERSION == "promo-1.0"
    assert PROMO_VERDICTS == (
        "NEGATIVE_MARGIN_BLEED",
        "LEAKED_CODE_SPIKE",
        "STACKING_ABUSE",
        "BELOW_MARGIN_FLOOR",
        "HEALTHY_GROWTH",
    )
    assert PROMO_ACTION_TYPES == (
        "REVOKE_LEAKED_CODE",
        "KILL_NEGATIVE_PROMO",
        "DISABLE_STACKING",
        "CAP_DISCOUNT",
    )
    assert PROMO_AUDIT_STATUSES == (
        "NO_DATA",
        "MARGIN_BLEED_ALERT",
        "STACKING_WARNING",
        "HEALTHY",
    )
    assert set(promo_auditor.__all__) == {
        "PROMO_SCHEMA_VERSION",
        "PROMO_VERDICTS",
        "PROMO_ACTION_TYPES",
        "PROMO_AUDIT_STATUSES",
        "make_demo_promo_orders",
        "audit_promo_margins",
        "render_promo_terminal",
        "render_promo_markdown",
    }

    src_path = Path(promo_auditor.__file__).resolve()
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
# 2. Golden Demo Orders: Determinism, Exact Metrics, Verdicts & Conservation
# ---------------------------------------------------------------------------


def test_demo_orders_determinism_and_alternate_seeds() -> None:
    demo_a = make_demo_promo_orders(42, "Studio Crafted")
    demo_b = make_demo_promo_orders(seed=42, shop="Studio Crafted")
    assert demo_a == demo_b
    assert 16 <= len(demo_a) <= 20
    assert len(demo_a) == 19
    assert [o["citation"] for o in demo_a] == [f"[orders:{i}]" for i in range(2, 21)]
    assert all(o["shop"] == "Studio Crafted" for o in demo_a)

    alt_a = make_demo_promo_orders(seed=99, shop="Alt Brand")
    alt_b = make_demo_promo_orders(seed=99, shop="Alt Brand")
    assert alt_a == alt_b
    assert [o["gross_price_usd"] for o in alt_a] != [o["gross_price_usd"] for o in demo_a]

    alt_rep = audit_promo_margins(alt_a)
    assert alt_rep["status"] == "MARGIN_BLEED_ALERT"
    assert alt_rep["discount_conservation_verified"] is True
    assert alt_rep["profit_conservation_verified"] is True
    by_code_alt = {c["code"]: c for c in alt_rep["by_code"]}
    assert set(by_code_alt["VIP40"]["flags"]) == {"NEGATIVE_MARGIN_BLEED", "LEAKED_CODE_SPIKE"}
    assert set(by_code_alt["BUNDLE20"]["flags"]) == {"NEGATIVE_MARGIN_BLEED", "STACKING_ABUSE"}
    assert set(by_code_alt["WELCOME15"]["flags"]) == {"NEGATIVE_MARGIN_BLEED", "STACKING_ABUSE"}
    assert by_code_alt["SAVE20"]["verdict"] == "BELOW_MARGIN_FLOOR"
    assert by_code_alt["FALL10"]["verdict"] == "HEALTHY_GROWTH"


def test_demo_audit_exact_metrics_verdicts_actions_and_conservation() -> None:
    orders = make_demo_promo_orders(seed=42, shop="Studio Crafted")
    report = audit_promo_margins(orders)
    # Deterministic idempotency across calls
    assert report == audit_promo_margins(orders)

    assert report["schema_version"] == PROMO_SCHEMA_VERSION
    assert report["shop"] == "Studio Crafted"
    assert report["status"] == "MARGIN_BLEED_ALERT"
    assert report["period_days"] == 7
    assert report["max_discount_cap_pct"] == 25.0
    assert report["min_margin_floor_pct"] == 15.0
    assert report["leak_usage_threshold"] == 5
    assert report["deterministic"] is True
    assert report["offline"] is True
    assert report["free"] is True

    # Exact order mix counts
    assert report["total_orders"] == 19
    assert report["promo_order_count"] == 15
    assert report["full_price_order_count"] == 4
    assert report["stacked_order_count"] == 3
    assert report["negative_margin_order_count"] == 9
    assert report["promo_order_count"] + report["full_price_order_count"] == report["total_orders"]

    # Exact integer-cent & USD economics
    assert report["total_gross_price_cents"] == 240500
    assert report["total_gross_price_usd"] == 2405.0
    assert report["total_discount_cents"] == 60075
    assert report["total_discount_usd"] == 600.75
    assert report["total_promo_discount_cents"] == 60075
    assert report["total_promo_discount_usd"] == 600.75
    assert report["total_net_revenue_cents"] == 180425
    assert report["total_net_revenue_usd"] == 1804.25
    assert report["total_net_profit_cents"] == 30274
    assert report["total_net_profit_usd"] == 302.74
    assert report["effective_promo_discount_pct"] == 30.73
    assert report["blended_net_margin_pct"] == 16.78
    assert report["negative_margin_bleed_cents"] == 11375
    assert report["negative_margin_bleed_usd"] == 113.75
    assert report["excess_discount_above_cap_cents"] == 17825
    assert report["excess_discount_above_cap_usd"] == 178.25
    assert report["recoverable_period_savings_cents"] == 17825
    assert report["recoverable_period_savings_usd"] == 178.25
    expected_30d = int(
        (Decimal(17825) * Decimal(30) / Decimal(7)).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    )
    assert report["projected_30d_margin_saved_cents"] == expected_30d == 76393
    assert report["projected_30d_margin_saved_usd"] == 763.93

    # Exact 0c mathematical conservation proofs
    assert report["discount_conservation_verified"] is True
    assert report["discount_conservation_residual_cents"] == 0
    assert report["profit_conservation_verified"] is True
    assert report["profit_conservation_residual_cents"] == 0
    assert (
        sum(c["discount_cents"] for c in report["by_code"])
        == report["total_promo_discount_cents"]
        == report["total_discount_cents"]
    )
    assert (
        sum(o["net_profit_cents"] for o in report["audited_orders"])
        == report["total_net_profit_cents"]
    )

    # Per-code verdicts & secondary flags
    by_code = {c["code"]: c for c in report["by_code"]}
    assert set(by_code.keys()) == {"VIP40", "BUNDLE20", "WELCOME15", "SAVE20", "FALL10"}

    assert by_code["VIP40"]["verdict"] == "NEGATIVE_MARGIN_BLEED"
    assert by_code["VIP40"]["flags"] == ["NEGATIVE_MARGIN_BLEED", "LEAKED_CODE_SPIKE"]
    assert by_code["VIP40"]["is_restricted"] is True
    assert by_code["VIP40"]["order_count"] == 6
    assert by_code["VIP40"]["discount_cents"] == 37800
    assert by_code["VIP40"]["net_profit_cents"] == -8823
    assert by_code["VIP40"]["excess_discount_cents"] == 14175

    # Stacked odd-cent Hamilton split across BUNDLE20 & WELCOME15 reconciles to 0c residual
    assert by_code["BUNDLE20"]["verdict"] == "NEGATIVE_MARGIN_BLEED"
    assert by_code["BUNDLE20"]["flags"] == ["NEGATIVE_MARGIN_BLEED", "STACKING_ABUSE"]
    assert by_code["WELCOME15"]["verdict"] == "NEGATIVE_MARGIN_BLEED"
    assert by_code["WELCOME15"]["flags"] == ["NEGATIVE_MARGIN_BLEED", "STACKING_ABUSE"]
    assert by_code["BUNDLE20"]["discount_cents"] + by_code["WELCOME15"]["discount_cents"] == 12775
    assert by_code["BUNDLE20"]["net_profit_cents"] + by_code["WELCOME15"]["net_profit_cents"] == -2552
    assert (
        by_code["BUNDLE20"]["gross_price_cents"] - by_code["BUNDLE20"]["discount_cents"]
        == by_code["BUNDLE20"]["net_revenue_cents"]
    )
    assert (
        by_code["WELCOME15"]["gross_price_cents"] - by_code["WELCOME15"]["discount_cents"]
        == by_code["WELCOME15"]["net_revenue_cents"]
    )

    assert by_code["SAVE20"]["verdict"] == "BELOW_MARGIN_FLOOR"
    assert by_code["SAVE20"]["flags"] == ["BELOW_MARGIN_FLOOR"]
    assert by_code["SAVE20"]["net_profit_cents"] == 2652
    assert by_code["SAVE20"]["net_margin_pct"] == 10.87

    assert by_code["FALL10"]["verdict"] == "HEALTHY_GROWTH"
    assert by_code["FALL10"]["flags"] == []
    assert by_code["FALL10"]["net_profit_cents"] == 14623

    # Action queue sorted by descending projected_30d_savings_cents with verbatim citations
    actions = report["action_queue"]
    assert len(actions) == 3
    assert [a["action_type"] for a in actions] == [
        "REVOKE_LEAKED_CODE",
        "DISABLE_STACKING",
        "CAP_DISCOUNT",
    ]
    assert [a["code"] for a in actions] == ["VIP40", "BUNDLE20+WELCOME15", "SAVE20"]
    assert [a["priority"] for a in actions] == [1, 2, 3]
    for prev, nxt in zip(actions, actions[1:], strict=False):
        assert prev["projected_30d_savings_cents"] >= nxt["projected_30d_savings_cents"]
    for a in actions:
        assert a["citations"]
        assert all(c.startswith("[orders:") and c.endswith("]") for c in a["citations"])


# ---------------------------------------------------------------------------
# 3. Exact Hamilton Largest-Remainder Apportionment (2-Code & 3-Code Stacks)
# ---------------------------------------------------------------------------


def test_hamilton_apportionment_2_code_odd_cents_and_permutation_invariance() -> None:
    order_a = {
        "order_id": "STK-2A",
        "gross_price_usd": 100.01,
        "discount_usd": 35.01,
        "cogs_usd": 60.01,
        "shipping_usd": 9.00,
        "fee_usd": 3.00,
        "promo_codes": ["WELCOME15", "BUNDLE20"],
        "citation": "[orders:42]",
    }
    # Reversed promo_codes order must yield identical per-code apportionment
    order_b = dict(order_a, promo_codes=["BUNDLE20", "WELCOME15"])

    rep_a = audit_promo_margins([order_a])
    rep_b = audit_promo_margins([order_b])

    assert rep_a["by_code"] == rep_b["by_code"]
    assert rep_a["discount_conservation_verified"] is True
    assert rep_a["profit_conservation_verified"] is True

    by_code = {c["code"]: c for c in rep_a["by_code"]}
    # Alphabetical tie-break gives extra cent to BUNDLE20:
    # gross 10001 -> [5001, 5000], discount 3501 -> [1751, 1750], net_rev -> [3250, 3250]
    # net_profit = 6500 - 7201 = -701 -> [-351, -350]
    # cap = round(10001 * 0.25) = 2500 -> excess = 1001 -> [501, 500]
    assert by_code["BUNDLE20"]["gross_price_cents"] == 5001
    assert by_code["WELCOME15"]["gross_price_cents"] == 5000
    assert by_code["BUNDLE20"]["discount_cents"] == 1751
    assert by_code["WELCOME15"]["discount_cents"] == 1750
    assert by_code["BUNDLE20"]["net_revenue_cents"] == 3250
    assert by_code["WELCOME15"]["net_revenue_cents"] == 3250
    assert by_code["BUNDLE20"]["net_profit_cents"] == -351
    assert by_code["WELCOME15"]["net_profit_cents"] == -350
    assert by_code["BUNDLE20"]["excess_discount_cents"] == 501
    assert by_code["WELCOME15"]["excess_discount_cents"] == 500

    assert sum(c["discount_cents"] for c in rep_a["by_code"]) == 3501
    assert sum(c["net_revenue_cents"] for c in rep_a["by_code"]) == 6500
    assert sum(c["net_profit_cents"] for c in rep_a["by_code"]) == -701
    assert sum(c["excess_discount_cents"] for c in rep_a["by_code"]) == 1001


def test_hamilton_apportionment_3_code_stacked_orders_signed_exact() -> None:
    orders = [
        # Negative net profit (-$10.00 = -1000c) & $40.00 (4000c) discount split 3 ways
        {
            "order_id": "STK-3-NEG",
            "gross_price_usd": 100.00,
            "discount_usd": 40.00,  # 4000c -> [1334, 1333, 1333]; cap 2500 -> excess 1500 -> [500, 500, 500]
            "cogs_usd": 58.00,
            "shipping_usd": 9.00,
            "fee_usd": 3.00,  # net_rev 6000 - costs 7000 = -1000c -> [-334, -333, -333]
            "promo_codes": ["GAMMA", "ALPHA", "BETA"],
            "citation": "[orders:2]",
        },
        # Positive net profit (+$5.00 = 500c) & $10.00 (1000c) discount split 3 ways
        {
            "order_id": "STK-3-POS",
            "gross_price_usd": 50.00,
            "discount_usd": 10.00,  # 1000c -> [334, 333, 333]; cap 1250 -> excess 0
            "cogs_usd": 28.00,
            "shipping_usd": 5.00,
            "fee_usd": 2.00,  # net_rev 4000 - costs 3500 = +500c -> [167, 167, 166]
            "promo_codes": ["BETA", "GAMMA", "ALPHA"],
            "citation": "[orders:3]",
        },
    ]
    rep = audit_promo_margins(orders)
    assert rep["discount_conservation_verified"] is True
    assert rep["profit_conservation_verified"] is True
    assert rep["stacked_order_count"] == 2

    by_code = {c["code"]: c for c in rep["by_code"]}
    # Discounts: ALPHA 1334+334=1668, BETA 1333+333=1666, GAMMA 1333+333=1666 -> sum=5000
    assert by_code["ALPHA"]["discount_cents"] == 1668
    assert by_code["BETA"]["discount_cents"] == 1666
    assert by_code["GAMMA"]["discount_cents"] == 1666
    assert sum(c["discount_cents"] for c in rep["by_code"]) == 5000 == rep["total_discount_cents"]

    # Signed profits: ALPHA -334+167=-167, BETA -333+167=-166, GAMMA -333+166=-167 -> sum=-500
    assert by_code["ALPHA"]["net_profit_cents"] == -167
    assert by_code["BETA"]["net_profit_cents"] == -166
    assert by_code["GAMMA"]["net_profit_cents"] == -167
    assert sum(c["net_profit_cents"] for c in rep["by_code"]) == -500 == rep["total_net_profit_cents"]

    # Row-wise gross - discount == net_revenue on every code
    for c in rep["by_code"]:
        assert c["gross_price_cents"] - c["discount_cents"] == c["net_revenue_cents"]


# ---------------------------------------------------------------------------
# 4. Individual Verdict Classes, Boundaries & Action Queue Types
# ---------------------------------------------------------------------------


def test_verdict_negative_margin_bleed_single_code_emits_kill_negative_promo() -> None:
    orders = [
        {
            "order_id": "BLEED-1",
            "gross_price_usd": 100.00,
            "discount_usd": 35.00,  # excess $10.00
            "cogs_usd": 65.00,
            "shipping_usd": 10.00,
            "fee_usd": 3.00,  # net_rev 65 - 78 = -$13.00 (bleed > excess!)
            "promo_codes": ["FLASH35"],
            "citation": "[orders:10]",
        }
    ]
    rep = audit_promo_margins(orders, period_days=7)
    assert rep["status"] == "MARGIN_BLEED_ALERT"
    assert rep["negative_margin_bleed_cents"] == 1300
    assert rep["excess_discount_above_cap_cents"] == 1000
    # max(bleed=1300, excess=1000) == 1300 (zero double counting!)
    assert rep["recoverable_period_savings_cents"] == 1300

    assert len(rep["by_code"]) == 1
    code = rep["by_code"][0]
    assert code["code"] == "FLASH35"
    assert code["verdict"] == "NEGATIVE_MARGIN_BLEED"
    assert code["flags"] == ["NEGATIVE_MARGIN_BLEED"]

    assert len(rep["action_queue"]) == 1
    act = rep["action_queue"][0]
    assert act["action_type"] == "KILL_NEGATIVE_PROMO"
    assert act["code"] == "FLASH35"
    assert act["period_savings_cents"] == 1300
    assert act["citations"] == ["[orders:10]"]


def test_verdict_leaked_code_spike_positive_margin_and_threshold_boundary() -> None:
    base_orders = [
        {
            "order_id": f"EMP-{i}",
            "gross_price_usd": 100.00,
            "discount_usd": 15.00,
            "cogs_usd": 45.00,
            "shipping_usd": 8.00,
            "fee_usd": 2.50,  # net_rev 85, profit +29.50 (34.71% margin)
            "promo_codes": ["EMP15"],
            "is_restricted": True,
            "citation": f"[orders:{i + 1}]",
        }
        for i in range(4)
    ]
    # 4 uses < default threshold 5 -> still HEALTHY_GROWTH
    rep_under = audit_promo_margins(base_orders, leak_usage_threshold=5)
    assert rep_under["status"] == "HEALTHY"
    assert rep_under["by_code"][0]["verdict"] == "HEALTHY_GROWTH"
    assert rep_under["action_queue"] == []

    # 5th use == threshold 5 -> LEAKED_CODE_SPIKE + MARGIN_BLEED_ALERT + REVOKE_LEAKED_CODE
    five_orders = base_orders + [
        {
            "order_id": "EMP-5",
            "gross_price_usd": 100.00,
            "discount_usd": 15.00,
            "cogs_usd": 45.00,
            "shipping_usd": 8.00,
            "fee_usd": 2.50,
            "promo_codes": ["EMP15"],
            "is_restricted": True,
            "citation": "[orders:6]",
        }
    ]
    rep_leak = audit_promo_margins(five_orders, leak_usage_threshold=5)
    assert rep_leak["status"] == "MARGIN_BLEED_ALERT"
    assert rep_leak["by_code"][0]["verdict"] == "LEAKED_CODE_SPIKE"
    assert rep_leak["by_code"][0]["flags"] == ["LEAKED_CODE_SPIKE"]
    assert len(rep_leak["action_queue"]) == 1
    assert rep_leak["action_queue"][0]["action_type"] == "REVOKE_LEAKED_CODE"
    # Positive margin & under cap -> fallback to unauthorized leaked discount ($75.00)
    assert rep_leak["action_queue"][0]["period_savings_cents"] == 7500


def test_verdict_stacking_abuse_positive_margin_triggers_stacking_warning() -> None:
    orders = [
        {
            "order_id": "STK-POS-1",
            "gross_price_usd": 200.00,
            "discount_usd": 60.00,  # 30% > 25% cap ($50) -> excess $10.00
            "cogs_usd": 80.00,
            "shipping_usd": 10.00,
            "fee_usd": 4.00,  # net_rev $140, profit +$46.00 (32.86% >= 15% floor)
            "promo_codes": ["LOYAL10", "VIP20"],
            "citation": "[orders:3]",
        }
    ]
    rep = audit_promo_margins(orders, max_discount_cap_pct=25.0, min_margin_floor_pct=15.0)
    assert rep["status"] == "STACKING_WARNING"
    assert rep["stacked_order_count"] == 1
    assert rep["negative_margin_order_count"] == 0
    assert rep["excess_discount_above_cap_cents"] == 1000
    assert rep["recoverable_period_savings_cents"] == 1000

    for c in rep["by_code"]:
        assert c["verdict"] == "STACKING_ABUSE"
        assert c["flags"] == ["STACKING_ABUSE"]

    assert len(rep["action_queue"]) == 1
    assert rep["action_queue"][0]["action_type"] == "DISABLE_STACKING"
    assert rep["action_queue"][0]["code"] == "LOYAL10+VIP20"
    assert rep["action_queue"][0]["period_savings_cents"] == 1000


def test_verdict_below_margin_floor_exact_boundary() -> None:
    # Exact 15.00% net margin: gross=100, disc=20 -> net_rev=80; costs=68 -> profit=12 (12/80 = 15.00%)
    exact_floor_order = {
        "order_id": "FLR-EXACT",
        "gross_price_usd": 100.00,
        "discount_usd": 20.00,
        "cogs_usd": 58.00,
        "shipping_usd": 8.00,
        "fee_usd": 2.00,
        "promo_codes": ["FLOOR15"],
    }
    rep_ok = audit_promo_margins([exact_floor_order], min_margin_floor_pct=15.0)
    assert rep_ok["status"] == "HEALTHY"
    assert rep_ok["by_code"][0]["verdict"] == "HEALTHY_GROWTH"
    assert rep_ok["by_code"][0]["net_margin_pct"] == 15.0
    assert rep_ok["action_queue"] == []

    # 1 cent higher cost -> profit=$11.99 -> margin=14.9875% < 15.0% -> BELOW_MARGIN_FLOOR
    below_floor_order = dict(exact_floor_order, order_id="FLR-BELOW", cogs_usd=58.01)
    rep_below = audit_promo_margins([below_floor_order], min_margin_floor_pct=15.0)
    assert rep_below["status"] == "STACKING_WARNING"
    assert rep_below["by_code"][0]["verdict"] == "BELOW_MARGIN_FLOOR"
    assert rep_below["by_code"][0]["flags"] == ["BELOW_MARGIN_FLOOR"]
    assert len(rep_below["action_queue"]) == 1
    assert rep_below["action_queue"][0]["action_type"] == "CAP_DISCOUNT"
    assert rep_below["action_queue"][0]["period_savings_cents"] > 0


def test_verdict_healthy_growth_single_code_only() -> None:
    orders = [
        {
            "order_id": "HLTH-1",
            "gross_price_usd": 120.00,
            "discount_usd": 12.00,
            "cogs_usd": 40.00,
            "shipping_usd": 8.00,
            "fee_usd": 3.40,
            "promo_codes": ["SPRING10"],
        }
    ]
    rep = audit_promo_margins(orders)
    assert rep["status"] == "HEALTHY"
    assert rep["by_code"][0]["verdict"] == "HEALTHY_GROWTH"
    assert rep["by_code"][0]["flags"] == []
    assert rep["action_queue"] == []
    assert rep["recoverable_period_savings_cents"] == 0
    assert rep["projected_30d_margin_saved_cents"] == 0


def test_single_code_cap_breach_with_healthy_margin_emits_cap_discount() -> None:
    orders = [
        {
            "order_id": "CAP-1",
            "gross_price_usd": 100.00,
            "discount_usd": 30.00,  # 30% > 25% cap -> $5.00 excess
            "cogs_usd": 35.00,
            "shipping_usd": 7.00,
            "fee_usd": 2.50,  # net_rev 70, profit +25.50 (36.43% margin >= 15%)
            "promo_codes": ["BIG30"],
            "citation": "[orders:7]",
        }
    ]
    rep = audit_promo_margins(orders)
    assert rep["status"] == "STACKING_WARNING"
    assert rep["by_code"][0]["verdict"] == "HEALTHY_GROWTH"
    assert rep["excess_discount_above_cap_cents"] == 500
    assert len(rep["action_queue"]) == 1
    assert rep["action_queue"][0]["action_type"] == "CAP_DISCOUNT"
    assert rep["action_queue"][0]["period_savings_cents"] == 500


def test_mixed_stacked_and_unstacked_bleeder_emits_both_actions_without_double_count() -> None:
    orders = [
        {
            "order_id": "MIX-STK",
            "gross_price_usd": 100.00,
            "discount_usd": 35.00,  # excess $10
            "cogs_usd": 65.00,
            "shipping_usd": 8.00,
            "fee_usd": 2.00,  # net_rev 65 - 75 = -$10 (recov $10)
            "promo_codes": ["BADCODE", "EXTRA10"],
            "citation": "[orders:2]",
        },
        {
            "order_id": "MIX-SINGLE",
            "gross_price_usd": 100.00,
            "discount_usd": 30.00,  # excess $5
            "cogs_usd": 68.00,
            "shipping_usd": 8.00,
            "fee_usd": 2.00,  # net_rev 70 - 78 = -$8 (recov $8)
            "promo_codes": ["BADCODE"],
            "citation": "[orders:3]",
        },
    ]
    rep = audit_promo_margins(orders)
    by_type = {a["action_type"]: a for a in rep["action_queue"]}
    assert set(by_type.keys()) == {"DISABLE_STACKING", "KILL_NEGATIVE_PROMO"}
    assert by_type["DISABLE_STACKING"]["code"] == "BADCODE+EXTRA10"
    assert by_type["DISABLE_STACKING"]["period_savings_cents"] == 1000
    assert by_type["KILL_NEGATIVE_PROMO"]["code"] == "BADCODE"
    assert by_type["KILL_NEGATIVE_PROMO"]["period_savings_cents"] == 800
    assert rep["recoverable_period_savings_cents"] == 1800


# ---------------------------------------------------------------------------
# 5. Full-Price Baseline, Empty / NO_DATA & Wrapper Dict Inputs
# ---------------------------------------------------------------------------


def test_full_price_only_baseline() -> None:
    orders = [
        {
            "order_id": f"FP-{i}",
            "gross_price_usd": 100.00 + i * 25.0,
            "discount_usd": 0.0,
            "cogs_usd": 35.00 + i * 8.0,
            "shipping_usd": 8.00,
            "fee_usd": 3.50,
            "promo_codes": [],
        }
        for i in range(3)
    ]
    rep = audit_promo_margins(orders, shop="Full Price Co")
    assert rep["status"] == "HEALTHY"
    assert rep["total_orders"] == 3
    assert rep["full_price_order_count"] == 3
    assert rep["promo_order_count"] == 0
    assert rep["stacked_order_count"] == 0
    assert rep["negative_margin_order_count"] == 0
    assert rep["total_discount_cents"] == 0
    assert rep["total_promo_discount_cents"] == 0
    assert rep["effective_promo_discount_pct"] == 0.0
    assert rep["blended_discount_pct"] == 0.0
    assert rep["full_price_net_margin_pct"] == rep["blended_net_margin_pct"]
    assert rep["by_code"] == []
    assert rep["action_queue"] == []
    assert rep["discount_conservation_verified"] is True
    assert rep["profit_conservation_verified"] is True


def test_empty_orders_list_and_wrapper_dict_no_data() -> None:
    for payload, expected_shop in (
        ([], "our shop"),
        ({}, "our shop"),
        ({"orders": [], "shop": "Quiet Boutique"}, "Quiet Boutique"),
        ({"orders": None, "shop": "Null Orders Shop"}, "Null Orders Shop"),
    ):
        rep = audit_promo_margins(payload)
        assert rep["status"] == "NO_DATA"
        assert rep["shop"] == expected_shop
        assert rep["total_orders"] == 0
        assert rep["promo_order_count"] == 0
        assert rep["full_price_order_count"] == 0
        assert rep["total_discount_cents"] == 0
        assert rep["total_net_profit_cents"] == 0
        assert rep["projected_30d_margin_saved_cents"] == 0
        assert rep["discount_conservation_verified"] is True
        assert rep["profit_conservation_verified"] is True
        assert rep["by_code"] == []
        assert rep["audited_orders"] == []
        assert rep["action_queue"] == []


def test_wrapper_dict_with_shop_and_restricted_codes_metadata() -> None:
    raw_orders = [
        {
            "order_id": f"STF-{i}",
            "gross_price_usd": 100.00,
            "discount_usd": 30.00,
            "cogs_usd": 50.00,
            "shipping_usd": 8.00,
            "fee_usd": 2.50,
            "promo_codes": "staff30",
        }
        for i in range(5)
    ]
    wrapper = {"shop": "Loom & Clay", "orders": raw_orders, "restricted_codes": ["STAFF30"]}
    rep = audit_promo_margins(wrapper)
    assert rep["shop"] == "Loom & Clay"
    assert rep["by_code"][0]["code"] == "STAFF30"
    assert rep["by_code"][0]["is_restricted"] is True
    assert rep["by_code"][0]["verdict"] == "LEAKED_CODE_SPIKE"

    # Explicit shop kwarg overrides wrapper shop
    rep_override = audit_promo_margins(wrapper, shop="Override Shop")
    assert rep_override["shop"] == "Override Shop"


def test_promo_codes_string_parsing_normalization_and_deduplication() -> None:
    orders = [
        {
            "order_id": "STR-1",
            "gross_price_usd": 100.00,
            "discount_usd": 10.00,
            "cogs_usd": 40.00,
            "promo_codes": "  fall10  ",
        },
        {
            "order_id": "STR-2",
            "gross_price_usd": 100.00,
            "discount_usd": 30.00,
            "cogs_usd": 40.00,
            "promo_codes": "welcome15, bundle20",
        },
        {
            "order_id": "DUP-1",
            "gross_price_usd": 100.00,
            "discount_usd": 10.00,
            "cogs_usd": 40.00,
            "promo_codes": ["FALL10", "fall10", "  "],
        },
    ]
    rep = audit_promo_margins(orders)
    assert rep["stacked_order_count"] == 1  # Only STR-2 is stacked; DUP-1 deduplicated!
    by_oid = {o["order_id"]: o for o in rep["audited_orders"]}
    assert by_oid["STR-1"]["promo_codes"] == ["FALL10"]
    assert by_oid["STR-2"]["promo_codes"] == ["WELCOME15", "BUNDLE20"]
    assert by_oid["DUP-1"]["promo_codes"] == ["FALL10"]
    assert by_oid["DUP-1"]["is_stacked"] is False
    assert rep["discount_conservation_verified"] is True


def test_unattributed_auto_discount_preserves_zero_cent_conservation() -> None:
    orders = [
        {
            "order_id": "AUTO-1",
            "gross_price_usd": 100.00,
            "discount_usd": 12.34,
            "cogs_usd": 40.00,
            "shipping_usd": 8.00,
            "fee_usd": 3.00,
            "promo_codes": [],
        }
    ]
    rep = audit_promo_margins(orders)
    assert rep["discount_conservation_verified"] is True
    assert rep["profit_conservation_verified"] is True
    assert rep["total_discount_cents"] == 1234
    assert rep["total_promo_discount_cents"] == 1234
    assert sum(c["discount_cents"] for c in rep["by_code"]) == 1234
    assert rep["by_code"][0]["code"] == "AUTO_DISCOUNT"


def test_zero_gross_and_100_pct_discount_and_extreme_policy_bounds() -> None:
    orders = [
        {
            "order_id": "ZERO-1",
            "gross_price_usd": 0.0,
            "discount_usd": 0.0,
            "cogs_usd": 0.0,
            "shipping_usd": 0.0,
            "fee_usd": 0.0,
            "promo_codes": [],
        },
        {
            "order_id": "FREEBIE-1",
            "gross_price_usd": 50.00,
            "discount_usd": 50.00,
            "cogs_usd": 20.00,
            "shipping_usd": 5.00,
            "fee_usd": 0.0,
            "promo_codes": ["FREE100"],
        },
    ]
    rep = audit_promo_margins(
        orders,
        max_discount_cap_pct=0.0,
        min_margin_floor_pct=100.0,
        leak_usage_threshold=1,
        period_days=30,
    )
    assert rep["discount_conservation_verified"] is True
    assert rep["profit_conservation_verified"] is True
    by_oid = {o["order_id"]: o for o in rep["audited_orders"]}
    assert by_oid["ZERO-1"]["effective_discount_pct"] == 0.0
    assert by_oid["ZERO-1"]["net_margin_pct"] == 0.0
    assert by_oid["FREEBIE-1"]["effective_discount_pct"] == 100.0
    assert by_oid["FREEBIE-1"]["net_revenue_cents"] == 0
    assert by_oid["FREEBIE-1"]["net_profit_cents"] == -2500
    assert by_oid["FREEBIE-1"]["net_margin_pct"] == -100.0
    assert by_oid["FREEBIE-1"]["excess_discount_cents"] == 5000
    # At period_days=30, period savings == 30d savings identically
    assert rep["recoverable_period_savings_cents"] == rep["projected_30d_margin_saved_cents"]

    # Also test max_discount_cap_pct=100.0 and min_margin_floor_pct=0.0
    rep_lax = audit_promo_margins(
        [
            {
                "order_id": "LAX-1",
                "gross_price_usd": 100.00,
                "discount_usd": 40.00,
                "cogs_usd": 50.00,
                "shipping_usd": 8.00,
                "fee_usd": 1.00,
                "promo_codes": ["LAX40"],
            }
        ],
        max_discount_cap_pct=100.0,
        min_margin_floor_pct=0.0,
        period_days=1,
    )
    assert rep_lax["excess_discount_above_cap_cents"] == 0
    assert rep_lax["by_code"][0]["verdict"] == "HEALTHY_GROWTH"


def test_decimal_half_up_rounding_and_zero_ieee754_noise() -> None:
    orders = [
        {
            "order_id": "ROUND-1",
            "gross_price_usd": 10.005,  # ROUND_HALF_UP -> 1001c
            "discount_usd": 2.675,  # ROUND_HALF_UP -> 268c (float binary is 2.6749999...)
            "cogs_usd": "3.335",  # ROUND_HALF_UP -> 334c
            "shipping_usd": Decimal("1.115"),  # ROUND_HALF_UP -> 112c
            "fee_usd": 0.505,  # ROUND_HALF_UP -> 51c
            "promo_codes": ["ROUND"],
        }
    ]
    rep = audit_promo_margins(orders)
    o = rep["audited_orders"][0]
    assert o["gross_price_cents"] == 1001
    assert o["discount_cents"] == 268
    assert o["net_revenue_cents"] == 733
    assert o["cogs_cents"] == 334
    assert o["shipping_cents"] == 112
    assert o["fee_cents"] == 51
    assert o["net_profit_cents"] == 733 - (334 + 112 + 51) == 236
    assert rep["discount_conservation_verified"] is True
    assert rep["profit_conservation_verified"] is True


# ---------------------------------------------------------------------------
# 6. 50-Trial Randomized Conservation Fuzz
# ---------------------------------------------------------------------------


def test_randomized_50_trial_conservation_fuzz() -> None:
    rng = random.Random(20261207)
    code_pool = ["FALL10", "SAVE20", "VIP40", "WELCOME15", "BUNDLE20", "INFLUENCER30", "STAFF25"]

    for trial in range(50):
        n_orders = rng.randint(1, 28)
        cap_pct = rng.choice([0.0, 15.0, 20.0, 25.0, 30.0, 50.0, 100.0])
        floor_pct = rng.choice([0.0, 10.0, 15.0, 20.0, 35.0, 100.0])
        leak_thr = rng.randint(1, 8)
        period_d = rng.choice([1, 7, 14, 30, 90])

        orders: list[dict[str, Any]] = []
        for i in range(n_orders):
            gross_cents = rng.randint(0, 50000)
            mode = rng.choice(["full", "single", "stack2", "stack3", "stack4", "auto"])
            if mode == "full":
                codes: list[str] = []
                disc_cents = 0
            elif mode == "auto":
                codes = []
                disc_cents = rng.randint(0, gross_cents)
            else:
                k = {"single": 1, "stack2": 2, "stack3": 3, "stack4": 4}[mode]
                codes = rng.sample(code_pool, k)
                disc_cents = rng.randint(0, gross_cents)

            cogs_cents = rng.randint(0, max(1, gross_cents))
            ship_cents = rng.randint(0, 2500)
            fee_cents = rng.randint(0, 1500)
            orders.append(
                {
                    "order_id": f"T{trial:02d}-O{i:02d}",
                    "gross_price_usd": gross_cents / 100.0,
                    "discount_usd": disc_cents / 100.0,
                    "cogs_usd": cogs_cents / 100.0,
                    "shipping_usd": ship_cents / 100.0,
                    "fee_usd": fee_cents / 100.0,
                    "promo_codes": codes,
                    "is_restricted": bool(codes and rng.random() < 0.2),
                    "citation": f"[orders:{i + 2}]",
                }
            )

        rep = audit_promo_margins(
            orders,
            max_discount_cap_pct=cap_pct,
            min_margin_floor_pct=floor_pct,
            leak_usage_threshold=leak_thr,
            period_days=period_d,
        )

        # Exact 0c mathematical conservation across ALL 50 randomized trials
        assert rep["discount_conservation_verified"] is True
        assert rep["discount_conservation_residual_cents"] == 0
        assert rep["profit_conservation_verified"] is True
        assert rep["profit_conservation_residual_cents"] == 0

        assert (
            sum(c["discount_cents"] for c in rep["by_code"])
            == rep["total_promo_discount_cents"]
            == rep["total_discount_cents"]
        )
        assert (
            sum(o["net_profit_cents"] for o in rep["audited_orders"])
            == rep["total_net_profit_cents"]
        )
        assert (
            sum(c["excess_discount_cents"] for c in rep["by_code"])
            == rep["excess_discount_above_cap_cents"]
        )
        assert rep["promo_order_count"] + rep["full_price_order_count"] == rep["total_orders"]
        for c in rep["by_code"]:
            assert c["gross_price_cents"] - c["discount_cents"] == c["net_revenue_cents"]

        # Action queue strictly sorted by descending projected_30d_savings_cents
        actions = rep["action_queue"]
        for prev, nxt in zip(actions, actions[1:], strict=False):
            assert prev["projected_30d_savings_cents"] >= nxt["projected_30d_savings_cents"]


# ---------------------------------------------------------------------------
# 7. Non-Mutation & Strict Input Validation
# ---------------------------------------------------------------------------


def test_non_mutation_of_caller_inputs_and_reports() -> None:
    orders_list = make_demo_promo_orders(seed=42, shop="No Mutate Shop")
    orders_list_snap = copy.deepcopy(orders_list)

    wrapper = {
        "shop": "Wrapper Shop",
        "orders": copy.deepcopy(orders_list),
        "restricted_codes": ["VIP40"],
    }
    wrapper_snap = copy.deepcopy(wrapper)

    rep_list = audit_promo_margins(orders_list)
    rep_wrap = audit_promo_margins(wrapper)

    assert orders_list == orders_list_snap
    assert wrapper == wrapper_snap

    rep_snap = copy.deepcopy(rep_list)
    _ = render_promo_terminal(rep_list)
    _ = render_promo_markdown(rep_list)
    assert rep_list == rep_snap
    assert rep_wrap["discount_conservation_verified"] is True


@pytest.mark.parametrize(
    "bad_order",
    [
        {"order_id": "NAN-G", "gross_price_usd": float("nan")},
        {"order_id": "INF-G", "gross_price_usd": float("inf")},
        {"order_id": "NINF-G", "gross_price_usd": float("-inf")},
        {"order_id": "DNAN-G", "gross_price_usd": Decimal("NaN")},
        {"order_id": "DINF-G", "gross_price_usd": Decimal("Infinity")},
        {"order_id": "BOOL-G", "gross_price_usd": True},
        {"order_id": "NEG-G", "gross_price_usd": -10.0},
        {"order_id": "NONE-G", "gross_price_usd": None},
        {"order_id": "NAN-D", "gross_price_usd": 100.0, "discount_usd": float("nan")},
        {"order_id": "INF-D", "gross_price_usd": 100.0, "discount_usd": float("inf")},
        {"order_id": "BOOL-D", "gross_price_usd": 100.0, "discount_usd": False},
        {"order_id": "NEG-D", "gross_price_usd": 100.0, "discount_usd": -1.0},
        {"order_id": "GT-D", "gross_price_usd": 50.0, "discount_usd": 50.01},
        {"order_id": "GT-DEC", "gross_price_usd": 50.0, "discount_usd": 50.004},
        {"order_id": "BOOL-C", "gross_price_usd": 100.0, "cogs_usd": True},
        {"order_id": "NEG-C", "gross_price_usd": 100.0, "cogs_usd": -0.01},
        {"order_id": "INF-S", "gross_price_usd": 100.0, "shipping_usd": math.inf},
        {"order_id": "NEG-S", "gross_price_usd": 100.0, "shipping_usd": -5.0},
        {"order_id": "NAN-F", "gross_price_usd": 100.0, "fee_usd": math.nan},
        {"order_id": "NEG-F", "gross_price_usd": 100.0, "fee_usd": -0.5},
        {"order_id": "BAD-R", "gross_price_usd": 100.0, "is_restricted": "yes"},
        {"order_id": "BAD-P1", "gross_price_usd": 100.0, "promo_codes": 123},
        {"order_id": "BAD-P2", "gross_price_usd": 100.0, "promo_codes": [True]},
    ],
)
def test_rejects_invalid_order_fields(bad_order: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        audit_promo_margins([bad_order])


@pytest.mark.parametrize(
    "bad_kwargs",
    [
        {"max_discount_cap_pct": float("nan")},
        {"max_discount_cap_pct": float("inf")},
        {"max_discount_cap_pct": True},
        {"max_discount_cap_pct": -0.01},
        {"max_discount_cap_pct": 100.01},
        {"min_margin_floor_pct": float("nan")},
        {"min_margin_floor_pct": float("-inf")},
        {"min_margin_floor_pct": False},
        {"min_margin_floor_pct": -1.0},
        {"min_margin_floor_pct": 100.5},
        {"leak_usage_threshold": 0},
        {"leak_usage_threshold": -3},
        {"leak_usage_threshold": True},
        {"leak_usage_threshold": 2.5},
        {"period_days": 0},
        {"period_days": -7},
        {"period_days": False},
        {"period_days": 7.5},
    ],
)
def test_rejects_invalid_scalar_parameters(bad_kwargs: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        audit_promo_margins([], **bad_kwargs)


def test_rejects_malformed_containers() -> None:
    bad_containers: list[Any] = [None, 42, "not-a-list", True, {"orders": "bad"}, ["not-a-dict"]]
    for bad_container in bad_containers:
        with pytest.raises(ValueError):
            audit_promo_margins(bad_container)

    with pytest.raises(ValueError):
        audit_promo_margins({"orders": [], "restricted_codes": "VIP40"})
    with pytest.raises(ValueError):
        audit_promo_margins({"orders": [], "restricted_codes": [123]})


def test_leaked_code_also_stacked_triggers_all_three_flags_and_both_actions() -> None:
    orders = [
        {
            "order_id": f"LEAK-STK-{i}",
            "gross_price_usd": 120.00,
            "discount_usd": 60.00,  # 50% > 25% cap ($30) -> excess $30
            "cogs_usd": 58.00,
            "shipping_usd": 10.00,
            "fee_usd": 2.50,  # net_rev $60 - costs $70.50 = -$10.50 bleed
            "promo_codes": ["VIP40", "BUNDLE10"],
            "is_restricted": True,
            "citation": f"[orders:{i + 2}]",
        }
        for i in range(5)
    ]
    rep = audit_promo_margins(orders, leak_usage_threshold=5)
    assert rep["status"] == "MARGIN_BLEED_ALERT"
    assert rep["discount_conservation_verified"] is True
    assert rep["profit_conservation_verified"] is True

    by_code = {c["code"]: c for c in rep["by_code"]}
    assert by_code["VIP40"]["verdict"] == "NEGATIVE_MARGIN_BLEED"
    assert by_code["VIP40"]["flags"] == [
        "NEGATIVE_MARGIN_BLEED",
        "LEAKED_CODE_SPIKE",
        "STACKING_ABUSE",
    ]
    action_types = {a["action_type"] for a in rep["action_queue"]}
    assert "REVOKE_LEAKED_CODE" in action_types
    assert "DISABLE_STACKING" in action_types


def test_by_verdict_rollups_reconcile_identically_with_by_code_and_totals() -> None:
    rep = audit_promo_margins(make_demo_promo_orders(seed=42))
    by_verdict = rep["by_verdict"]
    assert set(by_verdict.keys()) == set(PROMO_VERDICTS)
    assert sum(v["code_count"] for v in by_verdict.values()) == len(rep["by_code"])
    assert (
        sum(v["discount_cents"] for v in by_verdict.values())
        == rep["total_promo_discount_cents"]
        == rep["total_discount_cents"]
    )
    assert (
        sum(v["excess_discount_cents"] for v in by_verdict.values())
        == rep["excess_discount_above_cap_cents"]
    )
    assert sum(v["net_profit_cents"] for v in by_verdict.values()) == sum(
        c["net_profit_cents"] for c in rep["by_code"]
    )
    assert by_verdict["NEGATIVE_MARGIN_BLEED"]["code_count"] == 3  # VIP40, BUNDLE20, WELCOME15
    assert by_verdict["BELOW_MARGIN_FLOOR"]["code_count"] == 1  # SAVE20
    assert by_verdict["HEALTHY_GROWTH"]["code_count"] == 1  # FALL10


def test_missing_optional_fields_fallback_ids_and_fallback_citations() -> None:
    orders = [
        {"gross_price_usd": 80.0, "discount_usd": 8.0, "promo_codes": "save10"},
        {"gross_price_usd": 100.0},
    ]
    rep = audit_promo_margins(orders)
    assert rep["status"] == "HEALTHY"
    assert rep["total_orders"] == 2
    assert rep["promo_order_count"] == 1
    assert rep["full_price_order_count"] == 1
    assert rep["audited_orders"][0]["order_id"] == "ORD-0001"
    assert rep["audited_orders"][0]["citation"] == "[orders:1]"
    assert rep["audited_orders"][1]["order_id"] == "ORD-0002"
    assert rep["audited_orders"][1]["citation"] == "[orders:2]"
    assert rep["audited_orders"][0]["net_profit_cents"] == 7200
    assert rep["audited_orders"][1]["net_profit_cents"] == 10000
    assert rep["discount_conservation_verified"] is True
    assert rep["profit_conservation_verified"] is True


# ---------------------------------------------------------------------------
# 8. Terminal & Markdown Renderers (Full, NO_DATA, Sanitization & Pipe Safety)
# ---------------------------------------------------------------------------


def test_render_promo_terminal_full_no_data_and_sanitization() -> None:
    orders = make_demo_promo_orders(seed=42, shop="Studio\nCrafted\r\nDTC")
    rep = audit_promo_margins(orders)
    out = render_promo_terminal(rep)

    assert out.endswith("\n")
    assert "OMNI-ONE PROMO, COUPON & DISCOUNT-STACKING MARGIN AUDITOR" in out
    assert "Studio Crafted DTC" in out
    assert "MARGIN_BLEED_ALERT" in out
    assert "VERIFIED (0c drift)" in out
    assert "VIP40" in out
    assert "BUNDLE20" in out
    assert "WELCOME15" in out
    assert "SAVE20" in out
    assert "FALL10" in out
    assert "BUNDLE20+WELCOME15" in out
    assert "REVOKE_LEAKED_CODE" in out
    assert "DISABLE_STACKING" in out
    assert "CAP_DISCOUNT" in out
    assert "[orders:15]" in out
    assert "[orders:12]" in out

    # NO_DATA and partial/empty dict render cleanly without raising
    empty_out = render_promo_terminal(audit_promo_margins([]))
    assert "NO_DATA" in empty_out
    assert "No promo codes observed" in empty_out
    assert "No promo remediations required" in empty_out
    assert "OMNI-ONE PROMO" in render_promo_terminal({})


def test_render_promo_markdown_full_no_data_and_pipe_escaping() -> None:
    orders = make_demo_promo_orders(seed=42, shop="Studio Crafted")
    rep = audit_promo_margins(orders)
    md = render_promo_markdown(rep)

    assert md.endswith("\n")
    assert "## Omni-One Promo, Coupon & Discount-Stacking Margin Auditor: Studio Crafted (7d)" in md
    assert "VERIFIED (`0` cents drift)" in md
    assert "### Promo Code Margin & Abuse Scoreboard" in md
    assert "### Stacked Coupon Combinations" in md
    assert "### Prioritized Remediation Action Queue" in md
    assert "`VIP40`" in md
    assert "`BUNDLE20+WELCOME15`" in md
    assert "`REVOKE_LEAKED_CODE`" in md
    assert "`DISABLE_STACKING`" in md
    assert "`CAP_DISCOUNT`" in md
    assert "`[orders:15]`" in md

    # Malicious pipe & newline characters inside code/shop/citation are escaped cleanly
    tricky_orders = [
        {
            "order_id": "PIPE\n1",
            "gross_price_usd": 100.00,
            "discount_usd": 40.00,
            "cogs_usd": 65.00,
            "shipping_usd": 10.00,
            "fee_usd": 3.00,
            "promo_codes": ["BAD|CODE\nX"],
            "citation": "[orders:2|evil]",
        }
    ]
    tricky_md = render_promo_markdown(audit_promo_margins(tricky_orders, shop="Pipe|Shop\nInc"))
    assert "Pipe\\|Shop Inc" in tricky_md
    assert "BAD\\|CODE X" in tricky_md
    assert "[orders:2\\|evil]" in tricky_md

    # NO_DATA and empty dict render cleanly
    no_data_md = render_promo_markdown(audit_promo_margins([]))
    assert "`NO_DATA`" in no_data_md
    assert "_No promo codes observed" in no_data_md
    assert "## Omni-One Promo" in render_promo_markdown({})
