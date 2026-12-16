"""Comprehensive unit tests for Startup Cap Table, SAFE/Note Dilution & Exit Waterfall Engine."""
from __future__ import annotations

import ast
import copy
import hashlib
import math
import random
import re
import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

from omni_one.packs import cap_table
from omni_one.packs.cap_table import (
    ALERT_SEVERITIES,
    CAP_TABLE_STATUSES,
    CONVERSION_TRIGGERS,
    SCHEMA_VERSION,
    demo_cap_table_payload,
    format_cap_table_markdown,
    simulate_cap_table,
)

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


def _assert_no_nonfinite_floats(obj: Any, path: str = "result") -> None:
    """Recursively assert no float anywhere in `obj` is NaN or Inf."""
    if isinstance(obj, float):
        assert math.isfinite(obj), f"Non-finite float at {path}: {obj!r}"
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _assert_no_nonfinite_floats(v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple)):
        for idx, item in enumerate(obj):
            _assert_no_nonfinite_floats(item, f"{path}[{idx}]")


def _assert_all_invariants(res: dict[str, Any]) -> None:
    """Assert every exact integer-share, Hamilton 10,000-bps, and 0c exit conservation invariant."""
    _assert_no_nonfinite_floats(res)

    assert res["schema_version"] == SCHEMA_VERSION
    assert res["status"] in CAP_TABLE_STATUSES
    assert res["share_conservation_verified"] is True
    assert res["ownership_conservation_verified"] is True
    assert res["exit_conservation_verified"] is True
    assert _HEX64_RE.match(res["cap_table_merkle_root"])

    rt = res["round_terms"]
    pre = res["pre_round_holders"]
    post = res["post_round_holders"]
    exits = res["exit_waterfall"]

    # 1. Pre-round & post-round exact integer share conservation
    assert sum(h["shares"] for h in pre) == rt["total_pre_round_shares"]
    assert sum(h["shares"] for h in post) == rt["total_fully_diluted_shares"]
    assert rt["option_pool_top_up_shares"] >= 0
    assert rt["total_fully_diluted_shares"] == (
        rt["total_pre_round_shares"]
        + rt["option_pool_top_up_shares"]
        + rt["safe_conversion_shares"]
        + rt["note_conversion_shares"]
        + rt["new_investor_shares"]
    )
    assert rt["post_money_valuation_cents"] == (
        rt["pre_money_valuation_cents"] + rt["new_money_cents"]
    )

    # 2. Exact Hamilton Largest-Remainder 10,000 bps ownership conservation
    assert sum(h["ownership_bps"] for h in pre) == (10_000 if rt["total_pre_round_shares"] > 0 else 0)
    assert sum(h["ownership_bps"] for h in post) == (
        10_000 if rt["total_fully_diluted_shares"] > 0 else 0
    )
    for h in pre:
        assert h["ownership_pct"] == round(h["ownership_bps"] / 100, 2)
    for h in post:
        assert h["ownership_pct"] == round(h["ownership_bps"] / 100, 2)
        assert h["shares"] == h["pre_round_shares"] + h["new_shares"]
        assert h["shares"] >= 0
    assert sum(h["post_money_value_cents"] for h in post) == rt["post_money_valuation_cents"]

    # 3. Exact 0c exit proceeds conservation across every exit scenario
    for sc in exits:
        assert sc["conservation_verified"] is True
        payouts = sc["payouts"]
        assert len(payouts) == len(post)
        assert sum(p["payout_cents"] for p in payouts) == sc["exit_valuation_cents"]
        assert sc["total_payout_cents"] == sc["exit_valuation_cents"]
        assert sc["preferred_payout_cents"] + sc["common_payout_cents"] == sc["exit_valuation_cents"]
        assert all(p["payout_cents"] >= 0 for p in payouts)
        assert all(
            p["payout_cents"] == p["preference_payout_cents"] + p["residual_payout_cents"]
            for p in payouts
        )
        expected_bps = 10_000 if sc["exit_valuation_cents"] > 0 else 0
        assert sum(p["payout_bps"] for p in payouts) == expected_bps


def _minimal_payload(
    *,
    pre_money: float = 12_000_000.0,
    new_money: float = 3_000_000.0,
    target_pool_pct: float = 10.0,
    safes: list[dict[str, Any]] | None = None,
    notes: list[dict[str, Any]] | None = None,
    exits: list[float] | None = None,
    pool_shares: int = 800_000,
    include_pool: bool = True,
) -> dict[str, Any]:
    holders: list[dict[str, Any]] = [
        {"holder_id": "H-001", "name": "Founder CEO", "share_class": "COMMON", "category": "FOUNDER", "is_founder": True, "shares": 5_200_000},
        {"holder_id": "H-002", "name": "Founder CTO", "share_class": "COMMON", "category": "FOUNDER", "is_founder": True, "shares": 3_300_000},
        {"holder_id": "H-003", "name": "Issued Employee Options", "share_class": "OPTIONS_ISSUED", "category": "EMPLOYEE", "shares": 700_000},
    ]
    if include_pool:
        holders.append(
            {
                "holder_id": "H-004",
                "name": "Unallocated Option Pool",
                "share_class": "OPTION_POOL_UNALLOCATED",
                "category": "OPTION_POOL",
                "is_unallocated_pool": True,
                "shares": pool_shares,
            }
        )
    return {
        "shop_name": "Acme Labs",
        "round_name": "Series A",
        "pre_round_holders": holders,
        "safes": [] if safes is None else safes,
        "convertible_notes": [] if notes is None else notes,
        "round_terms": {
            "pre_money_valuation_usd": pre_money,
            "new_money_usd": new_money,
            "target_option_pool_pct": target_pool_pct,
            "liquidation_preference_multiple": 1.0,
            "participating_preferred": False,
        },
        "exit_valuations_usd": [8_000_000.0, 20_000_000.0, 50_000_000.0] if exits is None else exits,
    }


# ---------------------------------------------------------------------------
# 1. Public API, Constants, Pure Stdlib & Hygiene Contract
# ---------------------------------------------------------------------------


def test_public_api_constants_stdlib_only_and_python_hygiene() -> None:
    assert SCHEMA_VERSION == "captable-1.0"
    assert set(CAP_TABLE_STATUSES) == {"HEALTHY", "DILUTION_WATCH", "CONTROL_ALERT"}
    assert set(CONVERSION_TRIGGERS) == {"VALUATION_CAP", "DISCOUNT", "PRICED_ROUND"}
    assert set(ALERT_SEVERITIES) == {"CRITICAL", "HIGH", "MEDIUM", "INFO"}
    assert {
        "SCHEMA_VERSION",
        "demo_cap_table_payload",
        "simulate_cap_table",
        "format_cap_table_markdown",
    }.issubset(set(cap_table.__all__))

    src_path = Path(cap_table.__file__).resolve()
    src_text = src_path.read_text(encoding="utf-8")

    # Zero `# type: ignore`, Python 3.10-3.12 UTC hygiene
    assert "type: ignore" not in src_text
    assert "datetime.UTC" not in src_text
    assert "utcnow" not in src_text

    # Pure stdlib only (no third-party or omni_one imports)
    tree = ast.parse(src_text)
    stdlib_names = set(sys.stdlib_module_names)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                assert top in stdlib_names, f"Non-stdlib import: {alias.name}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            assert top in stdlib_names, f"Non-stdlib from-import: {node.module}"


def test_top_level_and_round_terms_contract_keys() -> None:
    res = simulate_cap_table(demo=True)
    required_top = {
        "schema_version",
        "shop_name",
        "round_name",
        "generated_at",
        "status",
        "summary",
        "summary_text",
        "round_terms",
        "pre_round_holders",
        "instrument_conversions",
        "post_round_holders",
        "exit_waterfall",
        "alerts",
        "share_conservation_verified",
        "ownership_conservation_verified",
        "exit_conservation_verified",
        "cap_table_merkle_root",
        "rendered_markdown",
    }
    assert required_top.issubset(res.keys())
    assert isinstance(res["summary"], str) and len(res["summary"]) > 20
    assert isinstance(res["summary_text"], str) and len(res["summary_text"]) > 20
    assert res["generated_at"].endswith("+00:00") or res["generated_at"].endswith("Z")

    required_rt = {
        "pre_money_valuation_usd",
        "new_money_usd",
        "post_money_valuation_usd",
        "price_per_share_usd",
        "total_pre_round_shares",
        "option_pool_top_up_shares",
        "safe_conversion_shares",
        "note_conversion_shares",
        "new_investor_shares",
        "total_fully_diluted_shares",
        "founder_pre_pct",
        "founder_post_pct",
        "founder_dilution_pct",
        "target_option_pool_pct",
        "actual_unallocated_pool_pct",
    }
    assert required_rt.issubset(res["round_terms"].keys())
    _assert_all_invariants(res)


def test_demo_cap_table_payload_structure_and_isolation() -> None:
    p1 = demo_cap_table_payload()
    p2 = demo_cap_table_payload()
    assert p1 == p2
    assert sum(h["shares"] for h in p1["pre_round_holders"]) == 10_000_000
    assert len(p1["safes"]) == 2
    assert len(p1["convertible_notes"]) == 1
    assert len(p1["new_investors"]) == 2
    assert p1["exit_valuations_usd"] == [8_000_000.0, 20_000_000.0, 50_000_000.0, 100_000_000.0]

    # Mutating p1 must not leak into subsequent demo calls
    p1["pre_round_holders"][0]["shares"] = 1
    p1["safes"].clear()
    assert demo_cap_table_payload() == p2


# ---------------------------------------------------------------------------
# 2. Demo Fixture Golden Values & Exact Math Verification
# ---------------------------------------------------------------------------


def test_demo_golden_round_terms_and_share_counts() -> None:
    res = simulate_cap_table(demo=True)
    _assert_all_invariants(res)
    rt = res["round_terms"]

    assert rt["pre_money_valuation_usd"] == 12_000_000.0
    assert rt["new_money_usd"] == 3_000_000.0
    assert rt["post_money_valuation_usd"] == 15_000_000.0
    assert rt["price_per_share_usd"] == 0.8816
    assert rt["total_pre_round_shares"] == 10_000_000
    assert rt["option_pool_top_up_shares"] == 901_451
    assert rt["post_round_unallocated_pool_shares"] == 1_701_451
    assert rt["safe_conversion_shares"] == 2_334_423
    assert rt["note_conversion_shares"] == 375_737
    assert rt["new_investor_shares"] == 3_402_902
    assert rt["total_fully_diluted_shares"] == 17_014_513
    assert rt["target_option_pool_pct"] == 10.0
    assert rt["actual_unallocated_pool_pct"] == 10.0


def test_demo_golden_founder_dilution_and_control_alert() -> None:
    res = simulate_cap_table(demo=True)
    rt = res["round_terms"]
    assert rt["founder_pre_shares"] == 8_500_000
    assert rt["founder_post_shares"] == 8_500_000
    assert rt["founder_pre_pct"] == 85.0
    assert rt["founder_post_pct"] == 49.96
    assert rt["founder_dilution_pct"] == 35.04
    assert res["status"] == "CONTROL_ALERT"


def test_demo_golden_instrument_conversions() -> None:
    res = simulate_cap_table(demo=True)
    convs = {c["instrument_id"]: c for c in res["instrument_conversions"]}
    assert set(convs.keys()) == {"SAFE-001", "SAFE-002", "NOTE-001"}

    pre_safe = convs["SAFE-001"]
    assert pre_safe["instrument_type"] == "SAFE"
    assert pre_safe["converting_balance_cents"] == 50_000_000
    assert pre_safe["conversion_trigger"] == "VALUATION_CAP"
    assert pre_safe["effective_price_usd"] == 0.393386
    assert pre_safe["shares_issued"] == 1_271_016
    assert pre_safe["post_round_ownership_bps"] == 747
    assert pre_safe["post_round_ownership_pct"] == 7.47

    seed_safe = convs["SAFE-002"]
    assert seed_safe["instrument_type"] == "SAFE"
    assert seed_safe["converting_balance_cents"] == 75_000_000
    assert seed_safe["conversion_trigger"] == "DISCOUNT"
    assert seed_safe["effective_price_usd"] == 0.70528
    assert seed_safe["shares_issued"] == 1_063_407
    assert seed_safe["post_round_ownership_bps"] == 625
    assert seed_safe["post_round_ownership_pct"] == 6.25

    note = convs["NOTE-001"]
    assert note["instrument_type"] == "CONVERTIBLE_NOTE"
    assert note["principal_cents"] == 25_000_000
    assert note["accrued_interest_cents"] == 1_500_000
    assert note["converting_balance_cents"] == 26_500_000
    assert note["conversion_trigger"] == "DISCOUNT"
    assert note["effective_price_usd"] == 0.70528
    assert note["shares_issued"] == 375_737
    assert note["post_round_ownership_bps"] == 221
    assert note["post_round_ownership_pct"] == 2.21


def test_demo_golden_post_round_investors_and_pool() -> None:
    res = simulate_cap_table(demo=True)
    by_id = {h["holder_id"]: h for h in res["post_round_holders"]}

    assert by_id["INV-001"]["shares"] == 2_835_752
    assert by_id["INV-001"]["ownership_bps"] == 1667
    assert by_id["INV-002"]["shares"] == 567_150
    assert by_id["INV-002"]["ownership_bps"] == 333
    assert by_id["INV-001"]["ownership_bps"] + by_id["INV-002"]["ownership_bps"] == 2000

    assert by_id["H-004"]["pre_round_shares"] == 800_000
    assert by_id["H-004"]["new_shares"] == 901_451
    assert by_id["H-004"]["shares"] == 1_701_451
    assert by_id["H-004"]["ownership_bps"] == 1000


def test_demo_golden_exit_waterfall_8m_takes_preference() -> None:
    res = simulate_cap_table(demo=True)
    sc8 = res["exit_waterfall"][0]
    assert sc8["exit_valuation_cents"] == 800_000_000
    assert sc8["preferred_taking_preference_count"] == 5
    assert sc8["preferred_converting_count"] == 0
    assert sc8["preferred_payout_cents"] == 451_500_000
    assert sc8["common_payout_cents"] == 348_500_000

    by_id = {p["holder_id"]: p for p in sc8["payouts"]}
    assert by_id["INV-001"]["election"] == "TAKE_PREFERENCE"
    assert by_id["INV-001"]["payout_cents"] == 250_000_000
    assert by_id["INV-001"]["moic"] == 1.0
    assert by_id["INV-002"]["payout_cents"] == 50_000_000
    assert by_id["SAFE-001"]["payout_cents"] == 50_000_000
    assert by_id["SAFE-002"]["payout_cents"] == 75_000_000
    assert by_id["NOTE-001"]["payout_cents"] == 26_500_000
    assert by_id["H-004"]["election"] == "UNALLOCATED_CANCELED"
    assert by_id["H-004"]["payout_cents"] == 0
    assert by_id["H-001"]["payout_cents"] == 196_978_261
    assert by_id["H-002"]["payout_cents"] == 125_005_435
    assert by_id["H-003"]["payout_cents"] == 26_516_304


def test_demo_golden_exit_waterfall_20m_50m_100m_convert() -> None:
    res = simulate_cap_table(demo=True)
    for sc in res["exit_waterfall"][1:]:
        assert sc["preferred_taking_preference_count"] == 0
        assert sc["preferred_converting_count"] == 5
        assert sc["founder_payout_pct"] == 55.51

    sc100 = res["exit_waterfall"][3]
    by_id = {p["holder_id"]: p for p in sc100["payouts"]}
    assert by_id["H-001"]["payout_cents"] == 3_395_793_735
    assert by_id["H-002"]["payout_cents"] == 2_155_022_947
    assert by_id["SAFE-001"]["moic"] == 16.6
    assert by_id["INV-001"]["moic"] == 7.41


def test_demo_golden_executive_alerts() -> None:
    res = simulate_cap_table(demo=True)
    alert_map = {a["code"]: a for a in res["alerts"]}
    assert {
        "FOUNDER_DILUTION_ALERT",
        "SAFE_CAP_COMPRESSION",
        "POOL_SHUFFLE_IMPACT",
        "LIQUIDATION_OVERHANG",
    }.issubset(alert_map.keys())
    assert alert_map["FOUNDER_DILUTION_ALERT"]["severity"] == "HIGH"
    assert alert_map["SAFE_CAP_COMPRESSION"]["severity"] == "HIGH"
    assert alert_map["POOL_SHUFFLE_IMPACT"]["severity"] == "HIGH"
    assert alert_map["LIQUIDATION_OVERHANG"]["severity"] == "MEDIUM"


# ---------------------------------------------------------------------------
# 3. SAFE Conversion Triggers (VALUATION_CAP, DISCOUNT, PRICED_ROUND)
# ---------------------------------------------------------------------------


def test_single_yc_post_money_safe_at_cap_exact_ownership() -> None:
    payload = _minimal_payload(
        pre_money=12_000_000.0,
        new_money=0.0,
        target_pool_pct=0.0,
        safes=[
            {
                "instrument_id": "SAFE-1",
                "name": "YC Post-Money SAFE",
                "principal_usd": 500_000.0,
                "valuation_cap_usd": 5_000_000.0,
                "discount_pct": 20.0,
                "post_money": True,
            }
        ],
    )
    res = simulate_cap_table(payload)
    _assert_all_invariants(res)
    conv = res["instrument_conversions"][0]
    assert conv["conversion_trigger"] == "VALUATION_CAP"
    # YC Post-Money property: $500k / $5M = exact 10.00% of post-SAFE cap table (10M / 0.9 = 11,111,111)
    assert conv["shares_issued"] == 1_111_111
    assert conv["post_round_ownership_bps"] == 1000
    assert conv["post_round_ownership_pct"] == 10.0


def test_two_yc_post_money_safes_do_not_dilute_each_other_pre_money() -> None:
    payload = _minimal_payload(
        pre_money=20_000_000.0,
        new_money=0.0,
        target_pool_pct=0.0,
        safes=[
            {"instrument_id": "S1", "name": "SAFE 1", "principal_usd": 500_000.0, "valuation_cap_usd": 5_000_000.0, "discount_pct": 0.0, "post_money": True},
            {"instrument_id": "S2", "name": "SAFE 2", "principal_usd": 750_000.0, "valuation_cap_usd": 7_500_000.0, "discount_pct": 0.0, "post_money": True},
        ],
    )
    res = simulate_cap_table(payload)
    _assert_all_invariants(res)
    convs = {c["instrument_id"]: c for c in res["instrument_conversions"]}
    # Both own exact 10.00% of 12,500,000 shares = 1,250,000 shares each!
    assert convs["S1"]["shares_issued"] == 1_250_000
    assert convs["S2"]["shares_issued"] == 1_250_000
    assert convs["S1"]["post_round_ownership_bps"] == 1000
    assert convs["S2"]["post_round_ownership_bps"] == 1000


def test_uncapped_safe_with_discount_triggers_discount() -> None:
    payload = _minimal_payload(
        pre_money=10_000_000.0,
        new_money=2_000_000.0,
        target_pool_pct=0.0,
        safes=[
            {"instrument_id": "S-DISC", "name": "Uncapped Discount SAFE", "principal_usd": 800_000.0, "valuation_cap_usd": None, "discount_pct": 20.0}
        ],
    )
    res = simulate_cap_table(payload)
    _assert_all_invariants(res)
    conv = res["instrument_conversions"][0]
    assert conv["valuation_cap_usd"] is None
    assert conv["cap_price_usd"] is None
    assert conv["conversion_trigger"] == "DISCOUNT"
    assert conv["effective_price_usd"] == conv["discount_price_usd"]
    assert conv["effective_price_usd"] < conv["priced_round_price_usd"]


def test_uncapped_zero_discount_safe_triggers_priced_round() -> None:
    payload = _minimal_payload(
        pre_money=10_000_000.0,
        new_money=2_000_000.0,
        target_pool_pct=0.0,
        safes=[
            {"instrument_id": "S-MFN", "name": "MFN Uncapped SAFE", "principal_usd": 1_000_000.0, "valuation_cap_usd": None, "discount_pct": 0.0}
        ],
    )
    res = simulate_cap_table(payload)
    _assert_all_invariants(res)
    conv = res["instrument_conversions"][0]
    assert conv["conversion_trigger"] == "PRICED_ROUND"
    assert conv["effective_price_usd"] == conv["priced_round_price_usd"]
    assert conv["effective_discount_pct"] == 0.0


def test_down_round_capped_zero_discount_safe_triggers_priced_round() -> None:
    payload = _minimal_payload(
        pre_money=4_000_000.0,
        new_money=1_000_000.0,
        target_pool_pct=0.0,
        safes=[
            {"instrument_id": "S-DN", "name": "High-Cap SAFE", "principal_usd": 400_000.0, "valuation_cap_usd": 8_000_000.0, "discount_pct": 0.0}
        ],
    )
    res = simulate_cap_table(payload)
    _assert_all_invariants(res)
    conv = res["instrument_conversions"][0]
    assert conv["conversion_trigger"] == "PRICED_ROUND"
    assert conv["cap_price_usd"] > conv["priced_round_price_usd"]
    assert conv["effective_price_usd"] == conv["priced_round_price_usd"]


def test_down_round_capped_discount_safe_triggers_discount() -> None:
    res = simulate_cap_table(demo=True, pre_money_valuation_usd=4_000_000.0, new_money_usd=1_000_000.0)
    _assert_all_invariants(res)
    for conv in res["instrument_conversions"]:
        assert conv["conversion_trigger"] == "DISCOUNT"


def test_seed_safe_flips_to_valuation_cap_at_higher_series_a_pre_money() -> None:
    res = simulate_cap_table(demo=True, pre_money_valuation_usd=15_000_000.0)
    _assert_all_invariants(res)
    convs = {c["instrument_id"]: c for c in res["instrument_conversions"]}
    assert convs["SAFE-001"]["conversion_trigger"] == "VALUATION_CAP"
    assert convs["SAFE-002"]["conversion_trigger"] == "VALUATION_CAP"


def test_pre_money_safe_uses_s0_cap_denominator() -> None:
    payload = _minimal_payload(
        pre_money=15_000_000.0,
        new_money=0.0,
        target_pool_pct=0.0,
        safes=[
            {"instrument_id": "PM-SAFE", "name": "Legacy Pre-Money SAFE", "principal_usd": 500_000.0, "valuation_cap_usd": 5_000_000.0, "discount_pct": 0.0, "post_money": False}
        ],
    )
    res = simulate_cap_table(payload)
    _assert_all_invariants(res)
    conv = res["instrument_conversions"][0]
    assert conv["post_money"] is False
    assert conv["conversion_trigger"] == "VALUATION_CAP"
    # Pre-money cap price = $5,000,000 / 10,000,000 = exact $0.50 -> exact 1,000,000 shares
    assert conv["cap_price_usd"] == 0.5
    assert conv["shares_issued"] == 1_000_000


# ---------------------------------------------------------------------------
# 4. Convertible Note Accrued Interest Exact Math
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("principal_usd", "rate_pct", "days", "expected_interest_cents"),
    [
        (250_000.0, 6.0, 365, 1_500_000),  # Exact $15,000.00
        (250_000.0, 6.0, 0, 0),  # 0 days -> $0.00
        (250_000.0, 0.0, 365, 0),  # 0% rate -> $0.00
        (250_000.0, 8.0, 730, 4_000_000),  # 2 years -> exact $40,000.00
        (100_000.0, 7.5, 180, 369_863),  # 10,000,000 * 7.5% * 180/365 = 369,863.0137 -> 369,863c
        (333_333.33, 5.25, 127, 608_904),  # 33,333,333 * 5.25 * 127 / 36,500 = 608,904.10 -> 608,904c
        (182.50, 1.0, 1, 1),  # Exact 0.5c -> 1c proves ROUND_HALF_UP (vs ROUND_HALF_EVEN -> 0c)
    ],
)
def test_convertible_note_accrued_interest_exact_cents(
    principal_usd: float,
    rate_pct: float,
    days: int,
    expected_interest_cents: int,
) -> None:
    payload = _minimal_payload(
        pre_money=12_000_000.0,
        new_money=2_000_000.0,
        target_pool_pct=0.0,
        notes=[
            {
                "instrument_id": "NOTE-T",
                "name": "Bridge Note",
                "principal_usd": principal_usd,
                "interest_rate_pct": rate_pct,
                "days_outstanding": days,
                "valuation_cap_usd": 10_000_000.0,
                "discount_pct": 20.0,
            }
        ],
    )
    res = simulate_cap_table(payload)
    _assert_all_invariants(res)
    conv = res["instrument_conversions"][0]

    principal_c = int((Decimal(str(principal_usd)) * 100).quantize(Decimal("1")))
    exact_frac = Fraction(principal_c) * Fraction(Decimal(str(rate_pct))) * Fraction(days) / Fraction(36_500)
    q, r = divmod(exact_frac.numerator, exact_frac.denominator)
    independent_cents = q + (1 if 2 * r >= exact_frac.denominator else 0)

    assert independent_cents == expected_interest_cents
    assert conv["accrued_interest_cents"] == expected_interest_cents
    assert conv["converting_balance_cents"] == principal_c + expected_interest_cents


def test_convertible_note_converting_at_pre_money_cap() -> None:
    payload = _minimal_payload(
        pre_money=15_000_000.0,
        new_money=3_000_000.0,
        target_pool_pct=0.0,
        notes=[
            {
                "instrument_id": "NOTE-CAP",
                "name": "Early Bridge Note",
                "principal_usd": 250_000.0,
                "interest_rate_pct": 6.0,
                "days_outstanding": 365,
                "valuation_cap_usd": 5_000_000.0,
                "discount_pct": 20.0,
                "post_money": False,
            }
        ],
    )
    res = simulate_cap_table(payload)
    _assert_all_invariants(res)
    conv = res["instrument_conversions"][0]
    assert conv["conversion_trigger"] == "VALUATION_CAP"
    assert conv["cap_price_usd"] == 0.5
    # $265,000 / $0.50 = exact 530,000 shares
    assert conv["shares_issued"] == 530_000


# ---------------------------------------------------------------------------
# 5. Option Pool Shuffle Exactness & Edge Cases
# ---------------------------------------------------------------------------


def test_option_pool_shuffle_exact_target_plain_round() -> None:
    payload = _minimal_payload(pre_money=12_000_000.0, new_money=3_000_000.0, target_pool_pct=10.0)
    res = simulate_cap_table(payload)
    _assert_all_invariants(res)
    rt = res["round_terms"]
    assert rt["option_pool_top_up_shares"] == 514_286
    assert rt["post_round_unallocated_pool_shares"] == 1_314_286
    assert rt["actual_unallocated_pool_pct"] == 10.0
    assert rt["new_investor_shares"] == 2_628_572
    assert rt["total_fully_diluted_shares"] == 13_142_858


def test_option_pool_zero_top_up_when_existing_pool_exceeds_target() -> None:
    payload = _minimal_payload(
        pre_money=12_000_000.0,
        new_money=3_000_000.0,
        target_pool_pct=10.0,
        pool_shares=2_000_000,
    )
    res = simulate_cap_table(payload)
    _assert_all_invariants(res)
    rt = res["round_terms"]
    assert rt["option_pool_top_up_shares"] == 0
    assert rt["actual_unallocated_pool_pct"] > 10.0
    assert all(a["code"] != "POOL_SHUFFLE_IMPACT" for a in res["alerts"])


def test_option_pool_zero_target_no_top_up() -> None:
    res = simulate_cap_table(demo=True, target_option_pool_pct=0.0)
    _assert_all_invariants(res)
    assert res["round_terms"]["option_pool_top_up_shares"] == 0
    assert all(a["code"] != "POOL_SHUFFLE_IMPACT" for a in res["alerts"])


def test_option_pool_created_automatically_when_absent_pre_round() -> None:
    payload = _minimal_payload(
        pre_money=10_000_000.0,
        new_money=2_500_000.0,
        target_pool_pct=12.0,
        include_pool=False,
    )
    res = simulate_cap_table(payload)
    _assert_all_invariants(res)
    rt = res["round_terms"]
    assert rt["existing_unallocated_pool_shares"] == 0
    assert rt["option_pool_top_up_shares"] > 0
    assert rt["actual_unallocated_pool_pct"] == 12.0
    pool_rows = [h for h in res["post_round_holders"] if h["is_unallocated_pool"]]
    assert len(pool_rows) == 1
    assert pool_rows[0]["pre_round_shares"] == 0
    assert pool_rows[0]["shares"] == rt["option_pool_top_up_shares"]


def test_option_pool_shuffle_strictly_reduces_pps() -> None:
    res_with_pool = simulate_cap_table(demo=True, target_option_pool_pct=15.0)
    res_no_pool = simulate_cap_table(demo=True, target_option_pool_pct=0.0)
    _assert_all_invariants(res_with_pool)
    _assert_all_invariants(res_no_pool)
    assert res_with_pool["round_terms"]["actual_unallocated_pool_pct"] == 15.0
    assert res_with_pool["round_terms"]["price_per_share_usd"] < res_no_pool["round_terms"]["price_per_share_usd"]


# ---------------------------------------------------------------------------
# 6. Zero-SAFE, Zero-Note, Zero-New-Money & Override Behavior
# ---------------------------------------------------------------------------


def test_plain_priced_round_zero_safes_zero_notes_healthy() -> None:
    payload = _minimal_payload(pre_money=12_000_000.0, new_money=3_000_000.0, target_pool_pct=10.0)
    res = simulate_cap_table(payload)
    _assert_all_invariants(res)
    assert res["instrument_conversions"] == []
    assert res["round_terms"]["safe_conversion_shares"] == 0
    assert res["round_terms"]["note_conversion_shares"] == 0
    assert res["round_terms"]["founder_post_pct"] == 64.67
    assert res["status"] == "HEALTHY"


def test_zero_new_money_with_converting_safes_and_notes() -> None:
    res = simulate_cap_table(demo=True, new_money_usd=0.0)
    _assert_all_invariants(res)
    rt = res["round_terms"]
    assert rt["new_money_usd"] == 0.0
    assert rt["post_money_valuation_usd"] == rt["pre_money_valuation_usd"]
    assert rt["new_investor_shares"] == 0
    assert rt["safe_conversion_shares"] > 0
    assert rt["note_conversion_shares"] > 0
    assert all(h["category"] != "NEW_INVESTOR" for h in res["post_round_holders"])


def test_zero_everything_identity_round() -> None:
    payload = _minimal_payload(pre_money=10_000_000.0, new_money=0.0, target_pool_pct=0.0)
    res = simulate_cap_table(payload)
    _assert_all_invariants(res)
    rt = res["round_terms"]
    assert rt["total_fully_diluted_shares"] == rt["total_pre_round_shares"]
    assert rt["founder_dilution_pct"] == 0.0
    assert rt["price_per_share_usd"] == 1.0
    assert res["status"] == "HEALTHY"
    assert res["alerts"] == []


def test_new_money_override_scales_multiple_investors_proportionally() -> None:
    res = simulate_cap_table(demo=True, new_money_usd=6_000_000.0)
    _assert_all_invariants(res)
    by_id = {h["holder_id"]: h for h in res["post_round_holders"]}
    # Original split was $2.5M (5/6) and $0.5M (1/6) -> scaled to $5.0M and $1.0M
    assert by_id["INV-001"]["invested_cents"] == 500_000_000
    assert by_id["INV-002"]["invested_cents"] == 100_000_000
    assert res["round_terms"]["post_money_valuation_usd"] == 18_000_000.0


def test_shop_name_and_round_name_override_vs_payload_preservation() -> None:
    payload = _minimal_payload()
    payload["shop_name"] = "Northstar Robotics"
    payload["round_name"] = "Series B"

    res_preserved = simulate_cap_table(payload)
    assert res_preserved["shop_name"] == "Northstar Robotics"
    assert res_preserved["round_name"] == "Series B"

    res_overridden = simulate_cap_table(payload, shop_name="Helios Bio", round_name="Series B-1")
    assert res_overridden["shop_name"] == "Helios Bio"
    assert res_overridden["round_name"] == "Series B-1"
    inv_rows = [h for h in res_overridden["post_round_holders"] if h["category"] == "NEW_INVESTOR"]
    assert inv_rows[0]["share_class"] == "SERIES_B_1_PREFERRED"


# ---------------------------------------------------------------------------
# 7. Exit Waterfall: Equilibrium, Overhang, Seniority, Participating & $0 Exit
# ---------------------------------------------------------------------------


def test_intermediate_11m_exit_mixed_conversion_equilibrium() -> None:
    res = simulate_cap_table(demo=True, exit_valuations_usd=[11_000_000.0])
    _assert_all_invariants(res)
    sc = res["exit_waterfall"][0]
    by_id = {p["holder_id"]: p for p in sc["payouts"]}
    # At $11M: Pre-Seed SAFE (lowest cost basis $0.3934) converts; Seed SAFE, Note, Series A take preference!
    assert by_id["SAFE-001"]["election"] == "CONVERT_TO_COMMON"
    assert by_id["SAFE-001"]["payout_cents"] > 50_000_000
    assert by_id["SAFE-002"]["election"] == "TAKE_PREFERENCE"
    assert by_id["NOTE-001"]["election"] == "TAKE_PREFERENCE"
    assert by_id["INV-001"]["election"] == "TAKE_PREFERENCE"
    assert by_id["INV-002"]["election"] == "TAKE_PREFERENCE"
    assert sc["preferred_converting_count"] == 1
    assert sc["preferred_taking_preference_count"] == 4


def test_intermediate_12m_exit_only_series_a_takes_preference() -> None:
    res = simulate_cap_table(demo=True, exit_valuations_usd=[12_000_000.0])
    _assert_all_invariants(res)
    sc = res["exit_waterfall"][0]
    by_id = {p["holder_id"]: p for p in sc["payouts"]}
    assert by_id["INV-001"]["election"] == "TAKE_PREFERENCE"
    assert by_id["INV-002"]["election"] == "TAKE_PREFERENCE"
    assert by_id["SAFE-001"]["election"] == "CONVERT_TO_COMMON"
    assert by_id["SAFE-002"]["election"] == "CONVERT_TO_COMMON"
    assert by_id["NOTE-001"]["election"] == "CONVERT_TO_COMMON"
    assert sc["preferred_taking_preference_count"] == 2
    assert sc["preferred_converting_count"] == 3


def test_below_preference_stack_exit_wipes_out_common_pari_passu() -> None:
    res = simulate_cap_table(demo=True, exit_valuations_usd=[4_000_000.0])
    _assert_all_invariants(res)
    sc = res["exit_waterfall"][0]
    assert sc["preferred_payout_cents"] == 400_000_000
    assert sc["common_payout_cents"] == 0
    assert sc["founder_payout_cents"] == 0
    assert sc["preferred_taking_preference_count"] == 5

    alert_map = {a["code"]: a for a in res["alerts"]}
    assert alert_map["LIQUIDATION_OVERHANG"]["severity"] == "CRITICAL"


def test_down_round_2x_liquidation_preference_overhang() -> None:
    res = simulate_cap_table(
        demo=True,
        pre_money_valuation_usd=5_000_000.0,
        new_money_usd=2_000_000.0,
        liquidation_preference_multiple=2.0,
        exit_valuations_usd=[6_000_000.0, 10_000_000.0, 40_000_000.0],
    )
    _assert_all_invariants(res)
    # Total LP = 2.0 * ($2M + $1.515M) = $7.03M > $6M exit -> common wiped out at $6M!
    assert res["round_terms"]["total_liquidation_preference_cents"] == 703_000_000
    assert res["exit_waterfall"][0]["common_payout_cents"] == 0
    assert res["exit_waterfall"][1]["preferred_taking_preference_count"] == 5
    assert res["exit_waterfall"][2]["preferred_converting_count"] == 5
    alert_map = {a["code"]: a for a in res["alerts"]}
    assert alert_map["LIQUIDATION_OVERHANG"]["severity"] == "CRITICAL"


def test_participating_preferred_double_dip_waterfall() -> None:
    res_non = simulate_cap_table(demo=True, participating_preferred=False)
    res_part = simulate_cap_table(demo=True, participating_preferred=True)
    _assert_all_invariants(res_non)
    _assert_all_invariants(res_part)

    assert res_part["round_terms"]["participating_preferred"] is True
    for sc_non, sc_part in zip(res_non["exit_waterfall"], res_part["exit_waterfall"], strict=True):
        assert sc_part["preferred_participating_count"] == 5
        assert sc_part["preferred_taking_preference_count"] == 0
        assert sc_part["preferred_converting_count"] == 0
        # Participating preferred ALWAYS captures >= non-participating preferred (strictly > on all exits > stack!)
        assert sc_part["preferred_payout_cents"] > sc_non["preferred_payout_cents"]
        assert sc_part["founder_payout_cents"] < sc_non["founder_payout_cents"]
        for p in sc_part["payouts"]:
            if p["is_preferred"]:
                assert p["election"] == "PARTICIPATING"
                assert p["preference_payout_cents"] > 0
                assert p["residual_payout_cents"] > 0

    alert_map = {a["code"]: a for a in res_part["alerts"]}
    assert alert_map["LIQUIDATION_OVERHANG"]["severity"] == "HIGH"


def test_stacked_seniority_waterfall_pays_senior_before_junior() -> None:
    payload = demo_cap_table_payload()
    # Make Series A senior (seniority=2) over SAFEs/Note (seniority=1)
    for inv in payload["new_investors"]:
        inv["seniority"] = 2
    res = simulate_cap_table(payload, exit_valuations_usd=[3_200_000.0])
    _assert_all_invariants(res)
    sc = res["exit_waterfall"][0]
    by_id = {p["holder_id"]: p for p in sc["payouts"]}
    # Senior Series A ($3.0M total pref) gets 100% paid first!
    assert by_id["INV-001"]["payout_cents"] == 250_000_000
    assert by_id["INV-002"]["payout_cents"] == 50_000_000
    # Junior SAFE/Note tier splits remaining $200,000 pro-rata by preference; common gets $0!
    junior_sum = (
        by_id["SAFE-001"]["payout_cents"]
        + by_id["SAFE-002"]["payout_cents"]
        + by_id["NOTE-001"]["payout_cents"]
    )
    assert junior_sum == 20_000_000
    assert sc["common_payout_cents"] == 0


def test_zero_exit_valuation_edge_case() -> None:
    res = simulate_cap_table(demo=True, exit_valuations_usd=[0.0])
    _assert_all_invariants(res)
    sc = res["exit_waterfall"][0]
    assert sc["scenario_label"] == "$0 Exit"
    assert sc["exit_valuation_cents"] == 0
    assert sc["total_payout_cents"] == 0
    assert sc["founder_payout_cents"] == 0
    assert sc["founder_payout_pct"] == 0.0
    for p in sc["payouts"]:
        assert p["payout_cents"] == 0
        assert p["payout_bps"] == 0
        assert p["payout_pct"] == 0.0
        if p["holder_id"] == "H-004":
            assert p["election"] == "UNALLOCATED_CANCELED"
        else:
            assert p["election"] == "ZERO_PROCEEDS"


def test_odd_cent_exit_valuations_exact_zero_cent_drift() -> None:
    odd_exits = [
        Decimal("0.01"),
        Decimal("0.07"),
        Decimal("3.33"),
        Decimal("1000000.01"),
        Decimal("7777777.77"),
        Decimal("12345678.91"),
    ]
    res = simulate_cap_table(demo=True, exit_valuations_usd=odd_exits)
    _assert_all_invariants(res)
    assert len(res["exit_waterfall"]) == len(odd_exits)


def test_empty_exit_valuations_list_allowed() -> None:
    res = simulate_cap_table(demo=True, exit_valuations_usd=[])
    _assert_all_invariants(res)
    assert res["exit_waterfall"] == []
    assert res["exit_conservation_verified"] is True


def test_zero_liquidation_preference_multiple_converts_at_all_exits() -> None:
    res = simulate_cap_table(
        demo=True,
        liquidation_preference_multiple=0.0,
        exit_valuations_usd=[1_000_000.0, 20_000_000.0],
    )
    _assert_all_invariants(res)
    assert res["round_terms"]["total_liquidation_preference_cents"] == 0
    for sc in res["exit_waterfall"]:
        assert sc["preferred_taking_preference_count"] == 0
        assert sc["preferred_converting_count"] == 5
        assert sc["founder_payout_cents"] > 0


def test_nash_equilibrium_self_consistency_across_exit_grid() -> None:
    """Verify no non-participating preferred class can strictly gain by unilaterally deviating."""
    grid = [4_000_000.0, 8_000_000.0, 10_000_000.0, 11_000_000.0, 12_000_000.0, 15_000_000.0, 20_000_000.0]
    res = simulate_cap_table(demo=True, exit_valuations_usd=grid)
    _assert_all_invariants(res)

    post = res["post_round_holders"]
    issued = [h for h in post if not h["is_unallocated_pool"] and h["shares"] > 0]
    classes: dict[str, list[dict[str, Any]]] = {}
    for h in issued:
        if h["is_preferred"] and not h["participating"]:
            classes.setdefault(cap_table._waterfall_class_key(h), []).append(h)

    for sc in res["exit_waterfall"]:
        exit_c = sc["exit_valuation_cents"]
        by_id = {p["holder_id"]: p for p in sc["payouts"]}
        eq_taking = {
            ck
            for ck, members in classes.items()
            if by_id[members[0]["holder_id"]]["election"] == "TAKE_PREFERENCE"
        }
        for ck, members in classes.items():
            cur_sum = sum(by_id[h["holder_id"]]["payout_cents"] for h in members)
            alt_taking = (eq_taking - {ck}) if ck in eq_taking else (eq_taking | {ck})
            alt_pref, alt_res = cap_table._distribute_exit_proceeds(exit_c, issued, alt_taking)
            alt_sum = sum(alt_pref[h["holder_id"]] + alt_res[h["holder_id"]] for h in members)
            assert alt_sum <= cur_sum, (
                f"Unilateral deviation found at {sc['scenario_label']} for {ck}: alt={alt_sum} > eq={cur_sum}"
            )


# ---------------------------------------------------------------------------
# 8. Executive Status Classification
# ---------------------------------------------------------------------------


def test_status_dilution_watch_threshold() -> None:
    # Raising pre-money to $20M keeps founders between 50% and 60% -> DILUTION_WATCH
    res = simulate_cap_table(demo=True, pre_money_valuation_usd=20_000_000.0, new_money_usd=3_000_000.0)
    _assert_all_invariants(res)
    f_post = res["round_terms"]["founder_post_pct"]
    assert 50.0 <= f_post < 60.0
    assert res["status"] == "DILUTION_WATCH"


def test_status_healthy_and_control_alert_thresholds() -> None:
    healthy_payload = _minimal_payload(pre_money=12_000_000.0, new_money=3_000_000.0, target_pool_pct=10.0)
    res_healthy = simulate_cap_table(healthy_payload)
    assert res_healthy["status"] == "HEALTHY"
    assert res_healthy["round_terms"]["founder_post_pct"] >= 60.0

    res_alert = simulate_cap_table(demo=True)
    assert res_alert["status"] == "CONTROL_ALERT"
    assert res_alert["round_terms"]["founder_post_pct"] < 50.0


# ---------------------------------------------------------------------------
# 9. Input Immutability, Determinism, RFC-6962 Merkle Root & Fuzz Properties
# ---------------------------------------------------------------------------


def test_zero_input_mutation_on_simulate_and_format() -> None:
    payload = demo_cap_table_payload()
    snapshot = copy.deepcopy(payload)
    res = simulate_cap_table(payload, shop_name="Immutable Co", new_money_usd=4_000_000.0)
    assert payload == snapshot

    res_snapshot = copy.deepcopy(res)
    md = format_cap_table_markdown(res)
    assert isinstance(md, str) and len(md) > 100
    assert res == res_snapshot


def test_determinism_and_merkle_root_stability() -> None:
    r1 = simulate_cap_table(demo=True)
    r2 = simulate_cap_table(demo=True)
    assert r1["cap_table_merkle_root"] == r2["cap_table_merkle_root"]
    assert r1["round_terms"] == r2["round_terms"]
    assert r1["pre_round_holders"] == r2["pre_round_holders"]
    assert r1["instrument_conversions"] == r2["instrument_conversions"]
    assert r1["post_round_holders"] == r2["post_round_holders"]
    assert r1["exit_waterfall"] == r2["exit_waterfall"]
    assert r1["alerts"] == r2["alerts"]
    assert r1["rendered_markdown"] == r2["rendered_markdown"]


def test_merkle_root_avalanche_on_every_parameter_change() -> None:
    base = simulate_cap_table(demo=True)
    base_root = base["cap_table_merkle_root"]

    variants = [
        simulate_cap_table(demo=True, shop_name="Different Shop"),
        simulate_cap_table(demo=True, round_name="Series A-1"),
        simulate_cap_table(demo=True, pre_money_valuation_usd=12_000_001.0),
        simulate_cap_table(demo=True, new_money_usd=3_000_001.0),
        simulate_cap_table(demo=True, target_option_pool_pct=10.5),
        simulate_cap_table(demo=True, liquidation_preference_multiple=1.5),
        simulate_cap_table(demo=True, participating_preferred=True),
        simulate_cap_table(demo=True, exit_valuations_usd=[8_000_000.01, 20_000_000.0, 50_000_000.0, 100_000_000.0]),
    ]
    roots = {v["cap_table_merkle_root"] for v in variants}
    assert base_root not in roots
    assert len(roots) == len(variants)


def test_rfc6962_merkle_domain_separation_independent_verification() -> None:
    # Verify leaf uses 0x00 prefix and internal node uses 0x01 prefix matching RFC-6962
    leaf_a = cap_table._hash_leaf("claim-a")
    leaf_b = cap_table._hash_leaf("claim-b")
    assert leaf_a == hashlib.sha256(b"\x00claim-a").hexdigest()
    assert leaf_b == hashlib.sha256(b"\x00claim-b").hexdigest()
    expected_root = hashlib.sha256(
        b"\x01" + bytes.fromhex(leaf_a) + bytes.fromhex(leaf_b)
    ).hexdigest()
    assert cap_table._merkle_root([leaf_a, leaf_b]) == expected_root

    # RFC-6962 §2.1 3-leaf split (k = 2): H(H(a, b), c) != [a, b, c, c]
    leaf_c = cap_table._hash_leaf("claim-c")
    n0 = hashlib.sha256(b"\x01" + bytes.fromhex(leaf_a) + bytes.fromhex(leaf_b)).hexdigest()
    expected_three = hashlib.sha256(b"\x01" + bytes.fromhex(n0) + bytes.fromhex(leaf_c)).hexdigest()
    assert cap_table._merkle_root([leaf_a, leaf_b, leaf_c]) == expected_three
    assert cap_table._merkle_root([leaf_a, leaf_b, leaf_c, leaf_c]) != expected_three


def test_randomized_property_fuzz_25_rounds_zero_conservation_drift() -> None:
    rng = random.Random(20261207)
    for trial in range(25):
        n_founders = rng.randint(1, 3)
        holders: list[dict[str, Any]] = [
            {
                "holder_id": f"F-{i}",
                "name": f"Founder {i}",
                "share_class": "COMMON",
                "category": "FOUNDER",
                "is_founder": True,
                "shares": rng.randint(500_000, 6_000_000),
            }
            for i in range(1, n_founders + 1)
        ]
        if rng.choice([True, False]):
            holders.append(
                {
                    "holder_id": "EMP-1",
                    "name": "Employee Options",
                    "share_class": "OPTIONS_ISSUED",
                    "category": "EMPLOYEE",
                    "shares": rng.randint(100_000, 1_500_000),
                }
            )
        if rng.choice([True, False]):
            holders.append(
                {
                    "holder_id": "POOL-0",
                    "name": "Unallocated Option Pool",
                    "share_class": "OPTION_POOL_UNALLOCATED",
                    "category": "OPTION_POOL",
                    "is_unallocated_pool": True,
                    "shares": rng.randint(0, 2_000_000),
                }
            )

        pre_money = Decimal(rng.randint(3_000_000, 30_000_000))
        new_money = Decimal(rng.choice([0, 500_000, 2_000_000, 5_000_000, 8_000_000]))
        target_pool = Decimal(rng.choice([0, 5, 10, 15]))

        safes: list[dict[str, Any]] = []
        for s_idx in range(rng.randint(0, 3)):
            safes.append(
                {
                    "instrument_id": f"S-{trial}-{s_idx}",
                    "name": f"SAFE {s_idx}",
                    "principal_usd": float(rng.randint(50_000, 500_000)),
                    "valuation_cap_usd": (
                        float(rng.randint(4_000_000, 25_000_000)) if rng.choice([True, False]) else None
                    ),
                    "discount_pct": float(rng.choice([0, 10, 15, 20, 25])),
                    "post_money": rng.choice([True, False]),
                    "seniority": rng.choice([1, 2]),
                }
            )

        notes: list[dict[str, Any]] = []
        for n_idx in range(rng.randint(0, 2)):
            notes.append(
                {
                    "instrument_id": f"N-{trial}-{n_idx}",
                    "name": f"Note {n_idx}",
                    "principal_usd": float(rng.randint(50_000, 400_000)),
                    "interest_rate_pct": float(rng.choice([0, 5, 6, 8, 10])),
                    "days_outstanding": rng.randint(0, 730),
                    "valuation_cap_usd": (
                        float(rng.randint(5_000_000, 20_000_000)) if rng.choice([True, False]) else None
                    ),
                    "discount_pct": float(rng.choice([0, 15, 20])),
                    "post_money": rng.choice([True, False]),
                    "seniority": rng.choice([1, 2]),
                }
            )

        exits = [
            Decimal("0"),
            Decimal(rng.randint(100_000, 5_000_000)) + Decimal("0.37"),
            Decimal(rng.randint(6_000_000, 25_000_000)) + Decimal("0.99"),
            Decimal(rng.randint(30_000_000, 150_000_000)),
        ]
        liq_mult = Decimal(rng.choice(["0", "1", "1.5", "2"]))
        part = rng.choice([True, False])

        payload = {
            "shop_name": f"Fuzz Shop {trial}",
            "round_name": "Series A",
            "pre_round_holders": holders,
            "safes": safes,
            "convertible_notes": notes,
            "round_terms": {
                "pre_money_valuation_usd": pre_money,
                "new_money_usd": new_money,
                "target_option_pool_pct": target_pool,
                "liquidation_preference_multiple": liq_mult,
                "participating_preferred": part,
            },
            "exit_valuations_usd": exits,
        }
        res = simulate_cap_table(payload)
        _assert_all_invariants(res)


def test_knife_edge_cap_discount_boundary_damped_fallback_stability() -> None:
    """Exercise knife-edge valuation cap right on top of effective discount price."""
    # With $12M pre, $3M new, 10% pool, 20% discount -> cap right near $8.96M sits at the CAP/DISC cliff
    for cap_val in [8_950_000.0, 8_960_000.0, 8_965_000.0, 8_970_000.0, 8_980_000.0]:
        payload = demo_cap_table_payload()
        payload["safes"][1]["valuation_cap_usd"] = cap_val
        res = simulate_cap_table(payload)
        _assert_all_invariants(res)


# ---------------------------------------------------------------------------
# 10. Strict Input Validation
# ---------------------------------------------------------------------------


def test_validation_missing_payload_without_demo_raises() -> None:
    with pytest.raises(ValueError, match="cap_table_payload is required"):
        simulate_cap_table()


def test_validation_non_dict_payload_raises() -> None:
    with pytest.raises(ValueError, match="must be a dict"):
        simulate_cap_table(["not", "a", "dict"])  # type: ignore[arg-type]


@pytest.mark.parametrize("bad_val", [0, -1, -1_000_000.0, float("nan"), float("inf"), float("-inf"), True, "abc"])
def test_validation_invalid_pre_money_valuation_raises(bad_val: Any) -> None:
    with pytest.raises(ValueError):
        simulate_cap_table(demo=True, pre_money_valuation_usd=bad_val)


@pytest.mark.parametrize("bad_val", [-1, -0.01, float("nan"), float("inf"), False])
def test_validation_invalid_new_money_raises(bad_val: Any) -> None:
    with pytest.raises(ValueError):
        simulate_cap_table(demo=True, new_money_usd=bad_val)


@pytest.mark.parametrize("bad_pool", [-0.1, 100.0, 120.0, float("nan"), float("inf"), True])
def test_validation_invalid_option_pool_pct_raises(bad_pool: Any) -> None:
    with pytest.raises(ValueError):
        simulate_cap_table(demo=True, target_option_pool_pct=bad_pool)


def test_validation_infeasible_option_pool_plus_new_money_raises() -> None:
    # New money = $3M on $12M pre = 20% post -> 80% or higher pool target is mathematically impossible!
    with pytest.raises(ValueError, match="Infeasible target_option_pool_pct"):
        simulate_cap_table(demo=True, target_option_pool_pct=80.0)


@pytest.mark.parametrize("bad_mult", [-0.5, -1.0, float("nan"), float("inf"), True])
def test_validation_invalid_liquidation_preference_multiple_raises(bad_mult: Any) -> None:
    with pytest.raises(ValueError):
        simulate_cap_table(demo=True, liquidation_preference_multiple=bad_mult)


def test_validation_invalid_booleans_raise() -> None:
    with pytest.raises(ValueError, match="demo must be a boolean"):
        simulate_cap_table(demo="yes")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="participating_preferred must be a boolean"):
        simulate_cap_table(demo=True, participating_preferred="true")  # type: ignore[arg-type]


@pytest.mark.parametrize("bad_exits", [[-100.0], [float("nan")], [float("inf")], [True], "not-a-list"])
def test_validation_invalid_exit_valuations_raise(bad_exits: Any) -> None:
    with pytest.raises(ValueError):
        simulate_cap_table(demo=True, exit_valuations_usd=bad_exits)


def test_validation_invalid_pre_round_holders_raise() -> None:
    p_empty = _minimal_payload()
    p_empty["pre_round_holders"] = []
    with pytest.raises(ValueError, match="non-empty list"):
        simulate_cap_table(p_empty)

    p_neg = _minimal_payload()
    p_neg["pre_round_holders"][0]["shares"] = -10
    with pytest.raises(ValueError):
        simulate_cap_table(p_neg)

    p_frac = _minimal_payload()
    p_frac["pre_round_holders"][0]["shares"] = 100.5
    with pytest.raises(ValueError, match="integer"):
        simulate_cap_table(p_frac)

    p_only_pool = _minimal_payload()
    p_only_pool["pre_round_holders"] = [
        {"name": "Unallocated Option Pool", "is_unallocated_pool": True, "shares": 1_000_000}
    ]
    with pytest.raises(ValueError, match="issued"):
        simulate_cap_table(p_only_pool)


def test_validation_invalid_safes_notes_and_overallocated_cap_table_raise() -> None:
    p_zero_safe = _minimal_payload(safes=[{"name": "Zero SAFE", "principal_usd": 0.0}])
    with pytest.raises(ValueError):
        simulate_cap_table(p_zero_safe)

    p_bad_disc = _minimal_payload(safes=[{"name": "Bad Disc", "principal_usd": 100_000.0, "discount_pct": 100.0}])
    with pytest.raises(ValueError, match="discount_pct"):
        simulate_cap_table(p_bad_disc)

    p_neg_days = _minimal_payload(
        notes=[{"name": "Bad Note", "principal_usd": 100_000.0, "interest_rate_pct": 6.0, "days_outstanding": -5}]
    )
    with pytest.raises(ValueError):
        simulate_cap_table(p_neg_days)

    # SAFE claims > 100% of company ($6M principal on $5M post-money cap!)
    p_insolvent = _minimal_payload(
        safes=[{"name": "Impossible SAFE", "principal_usd": 6_000_000.0, "valuation_cap_usd": 5_000_000.0}]
    )
    with pytest.raises(ValueError, match="exceed 100%"):
        simulate_cap_table(p_insolvent)


# ---------------------------------------------------------------------------
# 11. Markdown Renderer Checks
# ---------------------------------------------------------------------------


def test_markdown_renderer_matches_embedded_and_contains_all_sections() -> None:
    res = simulate_cap_table(demo=True)
    md = format_cap_table_markdown(res)
    assert md == res["rendered_markdown"]
    assert "## Omni-One Cap Table, SAFE/Note Dilution & Exit Waterfall: our shop — Series A" in md
    assert "### 1. Round Terms & Fully Diluted Share Bridge" in md
    assert "### 2. Convertible Instrument Conversions (`3` instrument(s))" in md
    assert "### 3. Post-Round Fully Diluted Cap Table (`9` holder(s))" in md
    assert "### 4. Exit Waterfall Analysis (`4` scenario(s))" in md
    assert "### 5. Executive Alerts & Governance Signals (`4`)" in md
    assert "### 6. Cryptographic Integrity Anchor (RFC-6962 SHA-256)" in md
    assert res["cap_table_merkle_root"] in md
    assert "`VALUATION_CAP`" in md
    assert "`DISCOUNT`" in md
    assert "`TAKE_PREFERENCE`" in md
    assert "`CONVERT_TO_COMMON`" in md


def test_markdown_renderer_pipe_and_newline_escaping() -> None:
    payload = _minimal_payload()
    payload["pre_round_holders"][0]["name"] = "CEO | Co-Founder\nPrimary"
    res = simulate_cap_table(payload, shop_name="Alpha | Beta\nInc.", round_name="Series A | Bridge")
    md = res["rendered_markdown"]
    assert "Alpha \\| Beta Inc." in md
    assert "CEO \\| Co-Founder Primary" in md
    # Ensure no broken multi-line table rows exist
    for line in md.splitlines():
        if line.startswith("|"):
            assert line.endswith("|")


def test_markdown_renderer_defensive_on_empty_or_partial_dict() -> None:
    md_empty = format_cap_table_markdown({})
    assert "## Omni-One Cap Table" in md_empty
    assert "_No SAFEs or convertible notes converted in this round._" in md_empty
    assert "_No exit scenarios modeled._" in md_empty
    assert "_No governance or dilution alerts raised._" in md_empty
