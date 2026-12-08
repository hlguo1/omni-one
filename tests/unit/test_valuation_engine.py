"""Comprehensive unit tests for Deterministic M&A & Fundraising Valuation Engine (`valuation-1.0`)."""
from __future__ import annotations

import ast
import copy
import math
import random
import re
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from omni_one.core.proof import canonical_json as vcp_canonical_json
from omni_one.core.proof import hash_leaf as vcp_hash_leaf
from omni_one.core.proof import hash_node as vcp_hash_node
from omni_one.core.proof import merkle_root as vcp_merkle_root
from omni_one.packs import valuation_engine as ve
from omni_one.packs.valuation_engine import (
    ALERT_CODES,
    ALERT_SEVERITIES,
    FOOTBALL_FIELD_METHODS,
    SCHEMA_VERSION,
    VALUATION_SCHEMA_VERSION,
    VALUATION_STATUSES,
    demo_valuation_payload,
    format_valuation_markdown,
    run_valuation,
)

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")

_REQUIRED_TOP_LEVEL_KEYS = {
    "schema_version",
    "company_name",
    "valuation_date",
    "generated_at",
    "status",
    "summary",
    "summary_text",
    "wacc_breakdown",
    "projections",
    "dcf_summary",
    "sensitivity_matrix",
    "football_field",
    "recommended_ev_range_usd",
    "alerts",
    "ufcf_conservation_verified",
    "dcf_conservation_verified",
    "ev_bridge_verified",
    "sensitivity_monotonicity_verified",
    "valuation_merkle_root",
    "rendered_markdown",
}

_REQUIRED_DCF_SUMMARY_KEYS = {
    "pv_explicit_ufcf_usd",
    "gordon_tv_usd",
    "pv_gordon_tv_usd",
    "ev_gordon_usd",
    "exit_mult_tv_usd",
    "pv_exit_mult_tv_usd",
    "ev_exit_mult_usd",
    "blended_ev_usd",
    "total_debt_usd",
    "cash_usd",
    "net_debt_usd",
    "blended_equity_value_usd",
    "implied_share_price_usd",
    "tv_share_of_ev_pct",
    "implied_ltm_ev_rev",
    "implied_ltm_ev_ebitda",
    "rule_of_40_score_pct",
}


def _assert_no_nonfinite_floats(obj: Any, path: str = "result") -> None:
    """Recursively assert that no float anywhere in `obj` is NaN or Inf."""
    if isinstance(obj, float):
        assert math.isfinite(obj), f"Non-finite float at {path}: {obj!r}"
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _assert_no_nonfinite_floats(v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple)):
        for idx, item in enumerate(obj):
            _assert_no_nonfinite_floats(item, f"{path}[{idx}]")


def _assert_all_4_invariants(res: dict[str, Any]) -> None:
    """Assert ALL 4 exact mathematical conservation / monotonicity invariants & output hygiene."""
    _assert_no_nonfinite_floats(res)

    assert res["schema_version"] == SCHEMA_VERSION
    assert res["status"] in VALUATION_STATUSES
    assert res["ufcf_conservation_verified"] is True
    assert res["dcf_conservation_verified"] is True
    assert res["ev_bridge_verified"] is True
    assert res["sensitivity_monotonicity_verified"] is True
    assert _HEX64_RE.match(res["valuation_merkle_root"])

    projs = res["projections"]
    dcf = res["dcf_summary"]
    sens = res["sensitivity_matrix"]
    ff = res["football_field"]
    rec = res["recommended_ev_range_usd"]

    # 1. UFCF Conservation (0c drift on every projection year)
    assert len(projs) >= 1
    for p in projs:
        assert p["ufcf_conservation_verified"] is True
        assert p["ebit_cents"] == p["ebitda_cents"] - p["da_cents"]
        assert p["nopat_cents"] == p["ebit_cents"] - p["taxes_cents"]
        assert p["ufcf_cents"] == (
            p["nopat_cents"] + p["da_cents"] - p["capex_cents"] - p["nwc_change_cents"]
        )
    assert sum(p["pv_ufcf_cents"] for p in projs) == dcf["pv_explicit_ufcf_cents"]

    # 2. Dual DCF Conservation (0c drift)
    assert dcf["ev_gordon_cents"] == dcf["pv_explicit_ufcf_cents"] + dcf["pv_gordon_tv_cents"]
    assert dcf["ev_exit_mult_cents"] == dcf["pv_explicit_ufcf_cents"] + dcf["pv_exit_mult_tv_cents"]
    assert dcf["blended_ev_cents"] == dcf["pv_explicit_ufcf_cents"] + dcf["pv_blended_tv_cents"]

    # 3. Exact EV-to-Equity Bridge (0c drift across DCF + all 5 Football Field methods + Recommended Range)
    debt_c = dcf["total_debt_cents"]
    cash_c = dcf["cash_cents"]
    assert dcf["net_debt_cents"] == debt_c - cash_c
    assert dcf["gordon_equity_value_cents"] == dcf["ev_gordon_cents"] - debt_c + cash_c
    assert dcf["exit_mult_equity_value_cents"] == dcf["ev_exit_mult_cents"] - debt_c + cash_c
    assert dcf["blended_equity_value_cents"] == dcf["blended_ev_cents"] - debt_c + cash_c
    assert len(ff) == 5
    for row in ff:
        assert row["low_ev_cents"] <= row["mid_ev_cents"] <= row["high_ev_cents"]
        assert row["low_equity_cents"] == row["low_ev_cents"] - debt_c + cash_c
        assert row["mid_equity_cents"] == row["mid_ev_cents"] - debt_c + cash_c
        assert row["high_equity_cents"] == row["high_ev_cents"] - debt_c + cash_c
        assert row["implied_share_price_usd"] >= 0.0
    assert rec["low_ev_cents"] <= rec["mid_ev_cents"] <= rec["high_ev_cents"]
    assert rec["low_equity_cents"] == rec["low_ev_cents"] - debt_c + cash_c
    assert rec["mid_equity_cents"] == rec["mid_ev_cents"] - debt_c + cash_c
    assert rec["high_equity_cents"] == rec["high_ev_cents"] - debt_c + cash_c

    # 4. 5x5 Sensitivity Grid Hygiene & Monotonicity
    w_axis = sens["wacc_axis_pct"]
    g_axis = sens["growth_axis_pct"]
    grid_c = sens["ev_grid_cents"]
    grid_u = sens["ev_grid_usd"]
    assert len(w_axis) == 5
    assert len(g_axis) == 5
    assert len(grid_c) == 5 and all(len(r) == 5 for r in grid_c)
    assert len(grid_u) == 5 and all(len(r) == 5 for r in grid_u)
    assert all(w_axis[i + 1] > w_axis[i] for i in range(4))
    assert all(g_axis[i] >= 0.0 for i in range(5))
    assert all(g_axis[i + 1] > g_axis[i] for i in range(4))
    assert all(w > g for w in w_axis for g in g_axis)

    ufcf_last = projs[-1]["ufcf_cents"]
    if ufcf_last > 0:
        for r in range(5):
            for c in range(4):
                assert grid_c[r][c + 1] >= grid_c[r][c]
    if all(p["ufcf_cents"] >= 0 for p in projs):
        for c in range(5):
            for r in range(4):
                assert grid_c[r + 1][c] <= grid_c[r][c]

    # Alerts vocabulary
    for alert in res["alerts"]:
        assert alert["code"] in ALERT_CODES
        assert alert["severity"] in ALERT_SEVERITIES


def _base_payload(**overrides: Any) -> dict[str, Any]:
    payload = copy.deepcopy(demo_valuation_payload())
    payload.update(overrides)
    return payload


# ---------------------------------------------------------------------------
# 1. Public API, Constants, Pure Stdlib & Python 3.10-3.12 Hygiene
# ---------------------------------------------------------------------------


def test_public_api_constants_and_exports() -> None:
    assert SCHEMA_VERSION == "valuation-1.0"
    assert VALUATION_SCHEMA_VERSION == "valuation-1.0"
    assert set(VALUATION_STATUSES) == {
        "VALUATION_READY",
        "TERMINAL_VALUE_HEAVY",
        "NEGATIVE_EQUITY_ALERT",
    }
    assert set(ALERT_CODES) == {
        "TERMINAL_VALUE_DOMINANCE",
        "RULE_OF_40_OUTPERFORMER",
        "RULE_OF_40_BELOW_THRESHOLD",
        "WACC_SENSITIVITY_HIGH",
        "NET_CASH_BRIDGE_BOOST",
        "NET_DEBT_BRIDGE_DRAG",
    }
    assert set(ALERT_SEVERITIES) == {"CRITICAL", "HIGH", "MEDIUM", "INFO"}
    assert FOOTBALL_FIELD_METHODS == (
        "DCF Gordon Growth",
        "DCF Exit Multiple",
        "EV / LTM Revenue",
        "EV / LTM EBITDA",
        "SDE Multiple",
    )
    assert {
        "SCHEMA_VERSION",
        "demo_valuation_payload",
        "run_valuation",
        "format_valuation_markdown",
    }.issubset(set(ve.__all__))


def test_pure_stdlib_only_zero_type_ignore_and_py310_utc_hygiene() -> None:
    src_path = Path(ve.__file__).resolve()
    src_text = src_path.read_text(encoding="utf-8")

    assert "type: ignore" not in src_text
    assert "datetime.UTC" not in src_text
    assert "utcnow(" not in src_text
    assert "timezone.utc" in src_text

    tree = ast.parse(src_text)
    stdlib_names = set(sys.stdlib_module_names)
    allowed_internal = {"omni_one.core.exact_math"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                assert top in stdlib_names, f"Non-stdlib import: {alias.name}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            assert (
                top in stdlib_names or node.module in allowed_internal
            ), f"Non-stdlib from-import: {node.module}"


def test_merkle_primitives_match_vcp_rfc6962_bit_for_bit() -> None:
    samples = [
        {"claim": "wacc", "rate": 12.48125, "zero": -0.0},
        {"claim": "dcf", "ev": 24577437.81, "verified": True},
        {"claim": "bridge", "net_debt": -270000.0},
    ]
    ve_json = [ve._canonical_json(s) for s in samples]
    vcp_json = [vcp_canonical_json(s) for s in samples]
    assert ve_json == vcp_json

    ve_leaves = [ve._hash_leaf(s) for s in ve_json]
    vcp_leaves = [vcp_hash_leaf(s) for s in vcp_json]
    assert ve_leaves == vcp_leaves

    assert ve._hash_node(ve_leaves[0], ve_leaves[1]) == vcp_hash_node(vcp_leaves[0], vcp_leaves[1])
    assert ve._merkle_root(ve_leaves) == vcp_merkle_root(vcp_leaves)


def test_required_top_level_and_nested_schema_keys() -> None:
    res = run_valuation(demo=True)
    assert _REQUIRED_TOP_LEVEL_KEYS.issubset(set(res.keys()))
    assert _REQUIRED_DCF_SUMMARY_KEYS.issubset(set(res["dcf_summary"].keys()))
    assert {"wacc_axis_pct", "growth_axis_pct", "ev_grid_usd"}.issubset(
        set(res["sensitivity_matrix"].keys())
    )
    for row in res["football_field"]:
        assert {
            "method",
            "low_ev_usd",
            "mid_ev_usd",
            "high_ev_usd",
            "mid_equity_usd",
            "implied_share_price_usd",
        }.issubset(set(row.keys()))


def test_generated_at_is_utc_iso8601_and_sidecar_flags_true() -> None:
    res = run_valuation(demo=True)
    dt = datetime.fromisoformat(res["generated_at"])
    assert dt.tzinfo is not None
    assert res["deterministic"] is True
    assert res["offline"] is True
    assert res["free"] is True


# ---------------------------------------------------------------------------
# 2. Demo Golden Metrics & Exact Tie-Outs
# ---------------------------------------------------------------------------


def test_demo_payload_fixture_values() -> None:
    p = demo_valuation_payload()
    assert p["company_name"] == "Omni-One Holdings Inc."
    assert p["valuation_date"] == "2026-12-31"
    assert p["ltm_revenue_usd"] == 6_000_000.00
    assert p["ltm_ebitda_usd"] == 1_200_000.00
    assert p["ltm_sde_usd"] == 1_420_000.00
    assert len(p["projections"]) == 5
    assert p["ev_bridge"]["fully_diluted_shares"] == 17_014_513
    assert p["ev_bridge"]["total_debt_usd"] == 1_180_000.00
    assert p["ev_bridge"]["cash_and_equivalents_usd"] == 1_450_000.00


def test_demo_exact_capm_wacc_12_48125_pct() -> None:
    res = run_valuation(demo=True)
    wb = res["wacc_breakdown"]
    assert wb["risk_free_rate_pct"] == 4.25
    assert wb["equity_risk_premium_pct"] == 5.5
    assert wb["beta"] == 1.25
    assert wb["size_premium_pct"] == 2.5
    assert wb["cost_of_equity_pct"] == 13.625
    assert wb["pre_tax_cost_of_debt_pct"] == 8.0
    assert wb["tax_rate_pct"] == 25.0
    assert wb["after_tax_cost_of_debt_pct"] == 6.0
    assert wb["equity_weight_pct"] == 85.0
    assert wb["debt_weight_pct"] == 15.0
    assert wb["computed_capm_wacc_pct"] == 12.48125
    assert wb["wacc_override_applied"] is False
    assert wb["wacc_pct"] == 12.48125
    assert wb["wacc_display_pct"] == 12.48


def test_demo_exact_5yr_ufcf_projection_values_and_conservation() -> None:
    res = run_valuation(demo=True)
    _assert_all_4_invariants(res)
    projs = res["projections"]
    assert len(projs) == 5

    expected = [
        # (yr, rev, growth, ebitda, da, ebit, tax, nopat, capex, nwc, ufcf, pv_ufcf)
        (1, 7_800_000.00, 30.0, 1_638_000.00, 234_000.00, 1_404_000.00, 351_000.00, 1_053_000.00, 273_000.00, 180_000.00, 834_000.00, 741_456.91),
        (2, 9_750_000.00, 25.0, 2_242_500.00, 273_000.00, 1_969_500.00, 492_375.00, 1_477_125.00, 312_000.00, 195_000.00, 1_243_125.00, 982_549.71),
        (3, 11_700_000.00, 20.0, 2_925_000.00, 304_200.00, 2_620_800.00, 655_200.00, 1_965_600.00, 351_000.00, 195_000.00, 1_723_800.00, 1_211_285.38),
        (4, 13_455_000.00, 15.0, 3_565_575.00, 336_375.00, 3_229_200.00, 807_300.00, 2_421_900.00, 376_740.00, 175_500.00, 2_206_035.00, 1_378_135.32),
        (5, 15_069_600.00, 12.0, 4_219_488.00, 376_740.00, 3_842_748.00, 960_687.00, 2_882_061.00, 376_740.00, 161_460.00, 2_720_601.00, 1_510_999.02),
    ]
    for p, exp in zip(projs, expected, strict=True):
        yr, rev, gr, eb, da, ebit, tx, nop, cx, nwc, ufcf, pv = exp
        assert p["year"] == yr
        assert p["revenue_usd"] == rev
        assert p["revenue_growth_pct"] == gr
        assert p["ebitda_usd"] == eb
        assert p["da_usd"] == da
        assert p["ebit_usd"] == ebit
        assert p["taxes_usd"] == tx
        assert p["nopat_usd"] == nop
        assert p["capex_usd"] == cx
        assert p["nwc_change_usd"] == nwc
        assert p["ufcf_usd"] == ufcf
        assert p["pv_ufcf_usd"] == pv
        assert p["ufcf_conservation_verified"] is True


def test_demo_exact_pv_explicit_ufcf() -> None:
    res = run_valuation(demo=True)
    dcf = res["dcf_summary"]
    assert dcf["pv_explicit_ufcf_cents"] == 582_442_634
    assert dcf["pv_explicit_ufcf_usd"] == 5_824_426.34


def test_demo_exact_gordon_growth_tv_and_ev() -> None:
    res = run_valuation(demo=True)
    dcf = res["dcf_summary"]
    assert dcf["gordon_tv_cents"] == 2_955_537_540
    assert dcf["gordon_tv_usd"] == 29_555_375.40
    assert dcf["pv_gordon_tv_cents"] == 1_641_480_810
    assert dcf["pv_gordon_tv_usd"] == 16_414_808.10
    assert dcf["ev_gordon_cents"] == 2_223_923_444
    assert dcf["ev_gordon_usd"] == 22_239_234.44
    assert dcf["gordon_equity_value_usd"] == 22_509_234.44
    assert dcf["gordon_share_price_usd"] == 1.3229


def test_demo_exact_exit_multiple_tv_and_ev() -> None:
    res = run_valuation(demo=True)
    dcf = res["dcf_summary"]
    assert dcf["exit_mult_tv_cents"] == 3_797_539_200
    assert dcf["exit_mult_tv_usd"] == 37_975_392.00
    assert dcf["pv_exit_mult_tv_cents"] == 2_109_121_484
    assert dcf["pv_exit_mult_tv_usd"] == 21_091_214.84
    assert dcf["ev_exit_mult_cents"] == 2_691_564_118
    assert dcf["ev_exit_mult_usd"] == 26_915_641.18
    assert dcf["exit_mult_equity_value_usd"] == 27_185_641.18
    assert dcf["exit_mult_share_price_usd"] == 1.5978


def test_demo_exact_blended_ev_equity_and_share_price() -> None:
    res = run_valuation(demo=True)
    dcf = res["dcf_summary"]
    assert dcf["blended_ev_cents"] == 2_457_743_781
    assert dcf["blended_ev_usd"] == 24_577_437.81
    assert dcf["pv_blended_tv_cents"] == 1_875_301_147
    assert dcf["pv_blended_tv_usd"] == 18_753_011.47
    assert dcf["blended_equity_value_cents"] == 2_484_743_781
    assert dcf["blended_equity_value_usd"] == 24_847_437.81
    assert dcf["fully_diluted_shares"] == 17_014_513
    assert dcf["implied_share_price_usd"] == 1.4604


def test_demo_exact_ev_bridge_net_cash_boost() -> None:
    res = run_valuation(demo=True)
    dcf = res["dcf_summary"]
    assert dcf["total_debt_usd"] == 1_180_000.00
    assert dcf["cash_usd"] == 1_450_000.00
    assert dcf["net_debt_usd"] == -270_000.00
    assert dcf["blended_equity_value_cents"] - dcf["blended_ev_cents"] == 27_000_000


def test_demo_exact_tv_share_and_status_terminal_value_heavy() -> None:
    res = run_valuation(demo=True)
    dcf = res["dcf_summary"]
    assert dcf["tv_share_of_ev_pct"] == 76.30
    assert dcf["gordon_tv_share_of_ev_pct"] == 73.81
    assert dcf["exit_mult_tv_share_of_ev_pct"] == 78.36
    assert res["status"] == "TERMINAL_VALUE_HEAVY"


def test_demo_exact_implied_ltm_multiples_and_rule_of_40() -> None:
    res = run_valuation(demo=True)
    dcf = res["dcf_summary"]
    assert dcf["implied_ltm_ev_rev"] == 4.10
    assert dcf["implied_ltm_ev_ebitda"] == 20.48
    assert dcf["implied_ltm_ev_sde"] == 17.31
    assert dcf["y1_revenue_growth_pct"] == 30.0
    assert dcf["ltm_ebitda_margin_pct"] == 20.0
    assert dcf["rule_of_40_score_pct"] == 50.0
    assert dcf["rule_of_40_outperformer"] is True
    assert dcf["rule_of_40_multiple_premium_pct"] == 10.0


def test_demo_exact_football_field_5_methods_and_composite_range() -> None:
    res = run_valuation(demo=True)
    ff = res["football_field"]
    assert [r["method"] for r in ff] == list(FOOTBALL_FIELD_METHODS)

    by_method = {r["method"]: r for r in ff}
    assert by_method["DCF Gordon Growth"]["low_ev_usd"] == 19_148_806.30
    assert by_method["DCF Gordon Growth"]["mid_ev_usd"] == 22_239_234.44
    assert by_method["DCF Gordon Growth"]["high_ev_usd"] == 26_489_992.87

    assert by_method["DCF Exit Multiple"]["low_ev_usd"] == 23_591_710.34
    assert by_method["DCF Exit Multiple"]["mid_ev_usd"] == 26_915_641.18
    assert by_method["DCF Exit Multiple"]["high_ev_usd"] == 30_505_555.04

    assert by_method["EV / LTM Revenue"]["low_ev_usd"] == 13_200_000.00
    assert by_method["EV / LTM Revenue"]["mid_ev_usd"] == 18_000_000.00
    assert by_method["EV / LTM Revenue"]["high_ev_usd"] == 24_000_000.00
    assert by_method["EV / LTM Revenue"]["mid_equity_usd"] == 18_270_000.00

    assert by_method["EV / LTM EBITDA"]["low_ev_usd"] == 9_600_000.00
    assert by_method["EV / LTM EBITDA"]["mid_ev_usd"] == 12_600_000.00
    assert by_method["EV / LTM EBITDA"]["high_ev_usd"] == 16_200_000.00
    assert by_method["EV / LTM EBITDA"]["mid_equity_usd"] == 12_870_000.00

    assert by_method["SDE Multiple"]["low_ev_usd"] == 5_396_000.00
    assert by_method["SDE Multiple"]["mid_ev_usd"] == 6_390_000.00
    assert by_method["SDE Multiple"]["high_ev_usd"] == 7_810_000.00
    assert by_method["SDE Multiple"]["mid_equity_usd"] == 6_660_000.00

    rec = res["recommended_ev_range_usd"]
    assert rec["low_ev_usd"] == 16_581_621.66
    assert rec["mid_ev_usd"] == 19_678_462.69
    assert rec["high_ev_usd"] == 23_499_997.71
    assert rec["mid_equity_usd"] == 19_948_462.69
    assert rec["mid_share_price_usd"] == 1.1724
    assert rec == res["dcf_summary"]["recommended_ev_range_usd"]


def test_demo_exact_alerts_and_deterministic_merkle_root() -> None:
    res = run_valuation(demo=True)
    codes = {a["code"] for a in res["alerts"]}
    assert codes == {
        "TERMINAL_VALUE_DOMINANCE",
        "WACC_SENSITIVITY_HIGH",
        "NET_CASH_BRIDGE_BOOST",
        "RULE_OF_40_OUTPERFORMER",
    }
    assert _HEX64_RE.match(res["valuation_merkle_root"])
    assert res["merkle_leaf_count"] == 13


# ---------------------------------------------------------------------------
# 3. CAPM / WACC Mechanics & Overrides
# ---------------------------------------------------------------------------


def test_zero_debt_100_percent_equity_wacc() -> None:
    p = _base_payload()
    p["wacc_inputs"] = {
        "risk_free_rate_pct": 4.0,
        "equity_risk_premium_pct": 5.0,
        "beta": 1.2,
        "size_premium_pct": 2.0,
        "pre_tax_cost_of_debt_pct": 9.0,
        "tax_rate_pct": 25.0,
        "equity_weight_pct": 100.0,
        "debt_weight_pct": 0.0,
    }
    p["ev_bridge"]["total_debt_usd"] = 0.0
    res = run_valuation(p)
    _assert_all_4_invariants(res)
    wb = res["wacc_breakdown"]
    # Ke = 4.0 + 1.2*5.0 + 2.0 = 12.0%, Wd = 0 -> WACC == Ke == 12.0%
    assert wb["cost_of_equity_pct"] == 12.0
    assert wb["wacc_pct"] == 12.0
    assert wb["equity_weight_pct"] == 100.0
    assert wb["debt_weight_pct"] == 0.0


def test_zero_debt_omitted_cost_of_debt_and_debt_weight() -> None:
    p = _base_payload()
    p["wacc_inputs"] = {
        "risk_free_rate_pct": 4.5,
        "equity_risk_premium_pct": 5.0,
        "beta": 1.1,
        "equity_weight_pct": 100.0,
    }
    res = run_valuation(p)
    _assert_all_4_invariants(res)
    wb = res["wacc_breakdown"]
    assert wb["cost_of_equity_pct"] == 10.0
    assert wb["wacc_pct"] == 10.0
    assert wb["debt_weight_pct"] == 0.0
    assert wb["pre_tax_cost_of_debt_pct"] == 0.0


def test_inferred_equity_weight_from_debt_weight() -> None:
    p = _base_payload()
    del p["wacc_inputs"]["equity_weight_pct"]
    p["wacc_inputs"]["debt_weight_pct"] = 20.0
    res = run_valuation(p)
    _assert_all_4_invariants(res)
    assert res["wacc_breakdown"]["equity_weight_pct"] == 80.0
    assert res["wacc_breakdown"]["debt_weight_pct"] == 20.0


def test_higher_leverage_tax_shield_reduces_wacc() -> None:
    p_low = _base_payload()
    p_low["wacc_inputs"]["equity_weight_pct"] = 95.0
    p_low["wacc_inputs"]["debt_weight_pct"] = 5.0

    p_high = _base_payload()
    p_high["wacc_inputs"]["equity_weight_pct"] = 70.0
    p_high["wacc_inputs"]["debt_weight_pct"] = 30.0

    r_low = run_valuation(p_low)
    r_high = run_valuation(p_high)
    assert r_high["wacc_breakdown"]["wacc_pct"] < r_low["wacc_breakdown"]["wacc_pct"]
    assert r_high["dcf_summary"]["blended_ev_cents"] > r_low["dcf_summary"]["blended_ev_cents"]


def test_wacc_override_pct_float_and_decimal_parity() -> None:
    r_float = run_valuation(demo=True, wacc_override_pct=11.0)
    r_dec = run_valuation(demo=True, wacc_override_pct=Decimal("11.0"))
    _assert_all_4_invariants(r_float)
    assert r_float["wacc_breakdown"]["wacc_override_applied"] is True
    assert r_float["wacc_breakdown"]["wacc_pct"] == 11.0
    assert r_float["valuation_merkle_root"] == r_dec["valuation_merkle_root"]
    assert r_float["dcf_summary"]["blended_ev_cents"] == r_dec["dcf_summary"]["blended_ev_cents"]


def test_wacc_override_preserves_computed_capm_audit_lineage() -> None:
    res = run_valuation(demo=True, wacc_override_pct=14.0)
    wb = res["wacc_breakdown"]
    assert wb["wacc_override_applied"] is True
    assert wb["computed_capm_wacc_pct"] == 12.48125
    assert wb["wacc_pct"] == 14.0
    assert wb["cost_of_equity_pct"] == 13.625


def test_wacc_override_without_wacc_inputs_dict() -> None:
    p = _base_payload()
    del p["wacc_inputs"]
    res = run_valuation(p, wacc_override_pct=13.0)
    _assert_all_4_invariants(res)
    assert res["wacc_breakdown"]["wacc_override_applied"] is True
    assert res["wacc_breakdown"]["wacc_pct"] == 13.0


def test_higher_wacc_strictly_reduces_ev() -> None:
    r_10 = run_valuation(demo=True, wacc_override_pct=10.0)
    r_12 = run_valuation(demo=True, wacc_override_pct=12.0)
    r_15 = run_valuation(demo=True, wacc_override_pct=15.0)
    assert r_10["dcf_summary"]["ev_gordon_cents"] > r_12["dcf_summary"]["ev_gordon_cents"] > r_15["dcf_summary"]["ev_gordon_cents"]
    assert r_10["dcf_summary"]["ev_exit_mult_cents"] > r_12["dcf_summary"]["ev_exit_mult_cents"] > r_15["dcf_summary"]["ev_exit_mult_cents"]
    assert r_10["dcf_summary"]["blended_ev_cents"] > r_12["dcf_summary"]["blended_ev_cents"] > r_15["dcf_summary"]["blended_ev_cents"]


def test_zero_tax_rate_eliminates_debt_tax_shield_and_ebit_taxes() -> None:
    p = _base_payload()
    p["wacc_inputs"]["tax_rate_pct"] = 0.0
    for row in p["projections"]:
        row["effective_tax_rate_pct"] = 0.0
    res = run_valuation(p)
    _assert_all_4_invariants(res)
    assert res["wacc_breakdown"]["after_tax_cost_of_debt_pct"] == res["wacc_breakdown"]["pre_tax_cost_of_debt_pct"]
    for row in res["projections"]:
        assert row["taxes_cents"] == 0
        assert row["nopat_cents"] == row["ebit_cents"]


# ---------------------------------------------------------------------------
# 4. UFCF Projection & DCF Conservation Math
# ---------------------------------------------------------------------------


def test_ufcf_conservation_exact_0c_with_negative_ebit_zero_cash_tax() -> None:
    p = _base_payload()
    p["projections"][0]["ebitda_margin_pct"] = -10.0
    p["projections"][1]["ebitda_margin_pct"] = 2.0  # EBITDA 2% < D&A 2.8% -> EBIT < 0
    res = run_valuation(p)
    _assert_all_4_invariants(res)
    assert res["projections"][0]["ebit_cents"] < 0
    assert res["projections"][0]["taxes_cents"] == 0
    assert res["projections"][0]["nopat_cents"] == res["projections"][0]["ebit_cents"]
    assert res["projections"][1]["ebit_cents"] < 0
    assert res["projections"][1]["taxes_cents"] == 0


def test_ufcf_conservation_with_negative_nwc_cash_release() -> None:
    p = _base_payload()
    p["projections"][0]["nwc_change_usd"] = -150_000.00  # Working capital cash release!
    res = run_valuation(p)
    _assert_all_4_invariants(res)
    y1 = res["projections"][0]
    assert y1["nwc_change_usd"] == -150_000.00
    # Subtracting negative ΔNWC adds +$150,000 to UFCF vs $0 ΔNWC (and +$330,000 vs +$180,000)
    assert y1["ufcf_usd"] == 834_000.00 + 330_000.00


def test_explicit_ebitda_da_capex_dollar_inputs_accepted() -> None:
    p = _base_payload()
    p["projections"][0] = {
        "year": 1,
        "revenue_usd": 5_000_000.00,
        "ebitda_usd": 1_000_000.00,
        "da_usd": 150_000.00,
        "capex_usd": 200_000.00,
        "nwc_change_usd": 50_000.00,
        "effective_tax_rate_pct": 20.0,
    }
    res = run_valuation(p)
    _assert_all_4_invariants(res)
    y1 = res["projections"][0]
    # EBIT = 850k, Tax = 170k, NOPAT = 680k, UFCF = 680k + 150k - 200k - 50k = 580k
    assert y1["ebit_usd"] == 850_000.00
    assert y1["taxes_usd"] == 170_000.00
    assert y1["nopat_usd"] == 680_000.00
    assert y1["ufcf_usd"] == 580_000.00


def test_explicit_cents_inputs_accepted() -> None:
    p = _base_payload()
    p["ltm_revenue_cents"] = 600_000_000
    del p["ltm_revenue_usd"]
    p["ev_bridge"] = {
        "total_debt_cents": 118_000_000,
        "cash_and_equivalents_cents": 145_000_000,
        "fully_diluted_shares": 17_014_513,
    }
    res_cents = run_valuation(p)
    res_demo = run_valuation(demo=True)
    _assert_all_4_invariants(res_cents)
    assert res_cents["valuation_merkle_root"] == res_demo["valuation_merkle_root"]


def test_terminal_growth_override_moves_gordon_ev_only() -> None:
    r_base = run_valuation(demo=True)
    r_hi_g = run_valuation(demo=True, terminal_growth_pct=Decimal("4.00"))
    _assert_all_4_invariants(r_hi_g)
    assert r_hi_g["dcf_summary"]["ev_gordon_cents"] > r_base["dcf_summary"]["ev_gordon_cents"]
    assert r_hi_g["dcf_summary"]["ev_exit_mult_cents"] == r_base["dcf_summary"]["ev_exit_mult_cents"]
    assert r_hi_g["dcf_summary"]["terminal_growth_pct"] == 4.0


def test_exit_ebitda_multiple_override_moves_exit_mult_ev_only() -> None:
    r_base = run_valuation(demo=True)
    r_hi_m = run_valuation(demo=True, exit_ebitda_multiple=Decimal("12.0"))
    _assert_all_4_invariants(r_hi_m)
    assert r_hi_m["dcf_summary"]["ev_exit_mult_cents"] > r_base["dcf_summary"]["ev_exit_mult_cents"]
    assert r_hi_m["dcf_summary"]["ev_gordon_cents"] == r_base["dcf_summary"]["ev_gordon_cents"]
    assert r_hi_m["dcf_summary"]["exit_ebitda_multiple"] == 12.0


def test_zero_terminal_growth_valid_and_clamps_sensitivity_grid() -> None:
    res = run_valuation(demo=True, terminal_growth_pct=0.0)
    _assert_all_4_invariants(res)
    sens = res["sensitivity_matrix"]
    assert sens["growth_axis_clamped"] is True
    assert sens["growth_axis_pct"] == [0.0, 0.5, 1.0, 1.5, 2.0]
    assert sens["base_col_index"] == 0


def test_custom_3yr_and_7yr_projection_horizons_preserve_all_invariants() -> None:
    p3 = _base_payload()
    p3["projections"] = p3["projections"][:3]
    r3 = run_valuation(p3)
    _assert_all_4_invariants(r3)
    assert len(r3["projections"]) == 3
    assert r3["dcf_summary"]["forecast_years"] == 3

    p7 = _base_payload()
    p7["projections"].append(
        {
            "year": 6,
            "revenue_usd": 16_576_560.00,
            "ebitda_margin_pct": 29.0,
            "da_pct_of_rev": 2.4,
            "capex_pct_of_rev": 2.4,
            "nwc_change_usd": 150_000.00,
            "effective_tax_rate_pct": 25.0,
        }
    )
    p7["projections"].append(
        {
            "year": 7,
            "revenue_usd": 17_902_684.80,
            "ebitda_margin_pct": 30.0,
            "da_pct_of_rev": 2.3,
            "capex_pct_of_rev": 2.3,
            "nwc_change_usd": 130_000.00,
            "effective_tax_rate_pct": 25.0,
        }
    )
    r7 = run_valuation(p7)
    _assert_all_4_invariants(r7)
    assert len(r7["projections"]) == 7
    assert r7["dcf_summary"]["forecast_years"] == 7


# ---------------------------------------------------------------------------
# 5. 5x5 WACC x Terminal Growth Sensitivity Matrix & Strict Monotonicity
# ---------------------------------------------------------------------------


def test_sensitivity_matrix_5x5_shape_and_center_matches_gordon_ev() -> None:
    res = run_valuation(demo=True)
    sens = res["sensitivity_matrix"]
    assert sens["wacc_axis_pct"] == [10.48125, 11.48125, 12.48125, 13.48125, 14.48125]
    assert sens["growth_axis_pct"] == [2.0, 2.5, 3.0, 3.5, 4.0]
    assert sens["base_row_index"] == 2
    assert sens["base_col_index"] == 2
    assert sens["wacc_axis_clamped"] is False
    assert sens["growth_axis_clamped"] is False
    assert sens["ev_grid_usd"][2][2] == res["dcf_summary"]["ev_gordon_usd"]
    assert sens["ev_grid_cents"][2][2] == res["dcf_summary"]["ev_gordon_cents"]


def test_sensitivity_matrix_strict_row_and_column_monotonicity_on_demo() -> None:
    res = run_valuation(demo=True)
    grid = res["sensitivity_matrix"]["ev_grid_cents"]
    for r in range(5):
        for c in range(4):
            assert grid[r][c + 1] > grid[r][c]
    for c in range(5):
        for r in range(4):
            assert grid[r + 1][c] < grid[r][c]


def test_sensitivity_matrix_growth_clamped_nonnegative_when_g_near_zero() -> None:
    res = run_valuation(demo=True, terminal_growth_pct=0.5)
    _assert_all_4_invariants(res)
    sens = res["sensitivity_matrix"]
    assert sens["growth_axis_clamped"] is True
    assert sens["growth_axis_pct"] == [0.0, 0.5, 1.0, 1.5, 2.0]
    assert sens["base_col_index"] == 1
    assert sens["ev_grid_cents"][2][1] == res["dcf_summary"]["ev_gordon_cents"]


def test_sensitivity_matrix_wacc_clamped_safely_above_max_g_plus_half_pct() -> None:
    res = run_valuation(demo=True, wacc_override_pct=5.0, terminal_growth_pct=3.0)
    _assert_all_4_invariants(res)
    sens = res["sensitivity_matrix"]
    assert sens["wacc_axis_clamped"] is True
    max_g = max(sens["growth_axis_pct"])
    assert all(w > max_g + 0.5 for w in sens["wacc_axis_pct"])


def test_sensitivity_matrix_zero_final_ufcf_flat_rows_and_verified() -> None:
    p = _base_payload()
    p["projections"][-1] = {
        "year": 5,
        "revenue_usd": 10_000_000.00,
        "ebitda_usd": 1_000_000.00,
        "da_usd": 200_000.00,
        "capex_usd": 200_000.00,
        "nwc_change_usd": 600_000.00,  # NOPAT(600k)+DA(200k)-CapEx(200k)-NWC(600k) = 0
        "effective_tax_rate_pct": 25.0,
    }
    res = run_valuation(p)
    _assert_all_4_invariants(res)
    assert res["projections"][-1]["ufcf_cents"] == 0
    grid = res["sensitivity_matrix"]["ev_grid_cents"]
    for r in range(5):
        assert len(set(grid[r])) == 1


def test_sensitivity_matrix_negative_final_ufcf_reverses_row_monotonicity() -> None:
    p = _base_payload()
    p["projections"][-1]["ebitda_margin_pct"] = -20.0
    res = run_valuation(p)
    _assert_all_4_invariants(res)
    assert res["projections"][-1]["ufcf_cents"] < 0
    grid = res["sensitivity_matrix"]["ev_grid_cents"]
    for r in range(5):
        for c in range(4):
            assert grid[r][c + 1] <= grid[r][c]


def test_sensitivity_matrix_high_wacc_clears_wacc_sensitivity_alert() -> None:
    res = run_valuation(demo=True, wacc_override_pct=22.0, terminal_growth_pct=1.0)
    _assert_all_4_invariants(res)
    codes = {a["code"] for a in res["alerts"]}
    assert "WACC_SENSITIVITY_HIGH" not in codes
    assert res["sensitivity_matrix"]["wacc_sensitivity_per_100bps_pct"] <= 10.0


# ---------------------------------------------------------------------------
# 6. EV-to-Equity Bridge, Negative Equity & Status Transitions
# ---------------------------------------------------------------------------


def test_status_valuation_ready_when_tv_share_under_75_pct() -> None:
    res = run_valuation(demo=True, wacc_override_pct=18.0, exit_ebitda_multiple=6.0)
    _assert_all_4_invariants(res)
    assert res["dcf_summary"]["tv_share_of_ev_pct"] <= 75.0
    assert res["status"] == "VALUATION_READY"
    assert "TERMINAL_VALUE_DOMINANCE" not in {a["code"] for a in res["alerts"]}


def test_status_terminal_value_heavy_and_high_severity_above_85_pct() -> None:
    res = run_valuation(demo=True, wacc_override_pct=8.0, terminal_growth_pct=4.5, exit_ebitda_multiple=15.0)
    _assert_all_4_invariants(res)
    assert res["dcf_summary"]["tv_share_of_ev_pct"] > 85.0
    assert res["status"] == "TERMINAL_VALUE_HEAVY"
    tv_alerts = [a for a in res["alerts"] if a["code"] == "TERMINAL_VALUE_DOMINANCE"]
    assert len(tv_alerts) == 1
    assert tv_alerts[0]["severity"] == "HIGH"


def test_negative_equity_alert_status_and_zero_share_price_floor() -> None:
    p = _base_payload()
    p["ev_bridge"]["total_debt_usd"] = 40_000_000.00
    p["ev_bridge"]["cash_and_equivalents_usd"] = 1_000_000.00
    res = run_valuation(p)
    _assert_all_4_invariants(res)
    assert res["status"] == "NEGATIVE_EQUITY_ALERT"
    assert res["dcf_summary"]["blended_equity_value_usd"] < 0
    assert res["dcf_summary"]["implied_share_price_usd"] == 0.0
    assert res["dcf_summary"]["net_debt_usd"] == 39_000_000.00
    nd_alerts = [a for a in res["alerts"] if a["code"] == "NET_DEBT_BRIDGE_DRAG"]
    assert len(nd_alerts) == 1
    assert nd_alerts[0]["severity"] == "CRITICAL"


def test_net_debt_bridge_drag_alert_severities_info_medium_high_critical() -> None:
    # INFO: small net debt (< 20% of EV)
    p_info = _base_payload()
    p_info["ev_bridge"]["total_debt_usd"] = 2_000_000.00
    p_info["ev_bridge"]["cash_and_equivalents_usd"] = 1_000_000.00
    r_info = run_valuation(p_info)
    a_info = [a for a in r_info["alerts"] if a["code"] == "NET_DEBT_BRIDGE_DRAG"][0]
    assert a_info["severity"] == "INFO"

    # MEDIUM: net debt >= 20% and < 50% of EV
    p_med = _base_payload()
    p_med["ev_bridge"]["total_debt_usd"] = 8_000_000.00
    p_med["ev_bridge"]["cash_and_equivalents_usd"] = 1_000_000.00
    r_med = run_valuation(p_med)
    a_med = [a for a in r_med["alerts"] if a["code"] == "NET_DEBT_BRIDGE_DRAG"][0]
    assert a_med["severity"] == "MEDIUM"

    # HIGH: net debt >= 50% of EV but equity still positive
    p_hi = _base_payload()
    p_hi["ev_bridge"]["total_debt_usd"] = 16_000_000.00
    p_hi["ev_bridge"]["cash_and_equivalents_usd"] = 1_000_000.00
    r_hi = run_valuation(p_hi)
    a_hi = [a for a in r_hi["alerts"] if a["code"] == "NET_DEBT_BRIDGE_DRAG"][0]
    assert a_hi["severity"] == "HIGH"
    assert r_hi["dcf_summary"]["blended_equity_value_cents"] > 0


def test_exact_neutral_balance_sheet_debt_equals_cash_no_bridge_alert() -> None:
    p = _base_payload()
    p["ev_bridge"]["total_debt_usd"] = 1_500_000.00
    p["ev_bridge"]["cash_and_equivalents_usd"] = 1_500_000.00
    res = run_valuation(p)
    _assert_all_4_invariants(res)
    assert res["dcf_summary"]["net_debt_cents"] == 0
    assert res["dcf_summary"]["blended_equity_value_cents"] == res["dcf_summary"]["blended_ev_cents"]
    codes = {a["code"] for a in res["alerts"]}
    assert "NET_CASH_BRIDGE_BOOST" not in codes
    assert "NET_DEBT_BRIDGE_DRAG" not in codes


def test_ev_bridge_exact_0c_across_all_5_football_field_methods() -> None:
    p = _base_payload()
    p["ev_bridge"]["total_debt_usd"] = 3_456_789.12
    p["ev_bridge"]["cash_and_equivalents_usd"] = 987_654.32
    res = run_valuation(p)
    _assert_all_4_invariants(res)
    net_delta = 98_765_432 - 345_678_912
    for row in res["football_field"]:
        assert row["low_equity_cents"] - row["low_ev_cents"] == net_delta
        assert row["mid_equity_cents"] - row["mid_ev_cents"] == net_delta
        assert row["high_equity_cents"] - row["high_ev_cents"] == net_delta


def test_share_price_4dp_rounding_half_up_exact() -> None:
    # Exact half-up at the 5th decimal place: $10.00005 -> $10.0001
    assert ve._implied_share_price_4dp(100_005, 100) == 10.0005
    assert ve._implied_share_price_4dp(10_000_050, 10_000) == 10.0001
    assert ve._implied_share_price_4dp(0, 100) == 0.0
    assert ve._implied_share_price_4dp(-500_000, 100) == 0.0


def test_single_share_cap_table_equity_equals_share_price() -> None:
    p = _base_payload()
    p["ev_bridge"]["fully_diluted_shares"] = 1
    res = run_valuation(p)
    _assert_all_4_invariants(res)
    assert res["dcf_summary"]["implied_share_price_usd"] == res["dcf_summary"]["blended_equity_value_usd"]


# ---------------------------------------------------------------------------
# 7. Rule-of-40 & Comps Football Field Triangulation
# ---------------------------------------------------------------------------


def test_rule_of_40_outperformer_exactly_at_40_pct_boundary() -> None:
    p = _base_payload()
    # LTM Rev 6M, LTM EBITDA 1.2M (20% margin) + Y1 Rev 7.2M (+20% growth) = exact 40.0%
    p["projections"][0]["revenue_usd"] = 7_200_000.00
    res = run_valuation(p)
    _assert_all_4_invariants(res)
    assert res["dcf_summary"]["rule_of_40_score_pct"] == 40.0
    assert res["dcf_summary"]["rule_of_40_outperformer"] is True
    codes = {a["code"] for a in res["alerts"]}
    assert "RULE_OF_40_OUTPERFORMER" in codes
    assert "RULE_OF_40_BELOW_THRESHOLD" not in codes


def test_rule_of_40_below_threshold_medium_alert() -> None:
    p = _base_payload()
    # LTM Rev 6M, LTM EBITDA 900k (15%) + Y1 Rev 6.9M (+15%) = 30.0% (< 40%, >= 20%)
    p["ltm_ebitda_usd"] = 900_000.00
    p["projections"][0]["revenue_usd"] = 6_900_000.00
    res = run_valuation(p)
    _assert_all_4_invariants(res)
    assert res["dcf_summary"]["rule_of_40_score_pct"] == 30.0
    assert res["dcf_summary"]["rule_of_40_outperformer"] is False
    r40_alerts = [a for a in res["alerts"] if a["code"] == "RULE_OF_40_BELOW_THRESHOLD"]
    assert len(r40_alerts) == 1
    assert r40_alerts[0]["severity"] == "MEDIUM"


def test_rule_of_40_below_20_pct_high_severity_alert() -> None:
    p = _base_payload()
    # LTM Rev 6M, LTM EBITDA 300k (5%) + Y1 Rev 6.3M (+5%) = 10.0% (< 20%)
    p["ltm_ebitda_usd"] = 300_000.00
    p["projections"][0]["revenue_usd"] = 6_300_000.00
    res = run_valuation(p)
    _assert_all_4_invariants(res)
    assert res["dcf_summary"]["rule_of_40_score_pct"] == 10.0
    r40_alerts = [a for a in res["alerts"] if a["code"] == "RULE_OF_40_BELOW_THRESHOLD"]
    assert len(r40_alerts) == 1
    assert r40_alerts[0]["severity"] == "HIGH"


def test_comps_accepts_low_mid_high_dict_and_list_formats() -> None:
    p1 = _base_payload()
    p1["comps_benchmarks"] = {
        "ev_revenue_multiples": {"low": 2.2, "mid": 3.0, "high": 4.0},
        "ev_ebitda_multiples": [8.0, 10.5, 13.5],
        "sde_multiples": (3.8, 4.5, 5.5),
    }
    res_alt = run_valuation(p1)
    res_demo = run_valuation(demo=True)
    _assert_all_4_invariants(res_alt)
    assert res_alt["valuation_merkle_root"] == res_demo["valuation_merkle_root"]


def test_comps_omitted_uses_default_industry_multiples() -> None:
    p = _base_payload()
    del p["comps_benchmarks"]
    res = run_valuation(p)
    res_demo = run_valuation(demo=True)
    _assert_all_4_invariants(res)
    assert res["valuation_merkle_root"] == res_demo["valuation_merkle_root"]


def test_negative_ltm_ebitda_and_sde_floor_comps_at_zero_and_nm_implied_multiples() -> None:
    p = _base_payload()
    p["ltm_ebitda_usd"] = -500_000.00
    p["ltm_sde_usd"] = -250_000.00
    res = run_valuation(p)
    _assert_all_4_invariants(res)
    assert res["dcf_summary"]["implied_ltm_ev_ebitda"] is None
    assert res["dcf_summary"]["implied_ltm_ev_sde"] is None
    by_method = {r["method"]: r for r in res["football_field"]}
    assert by_method["EV / LTM EBITDA"]["mid_ev_usd"] == 0.0
    assert by_method["SDE Multiple"]["mid_ev_usd"] == 0.0


def test_zero_ltm_revenue_handles_implied_ev_rev_none_gracefully() -> None:
    p = _base_payload()
    p["ltm_revenue_usd"] = 0.0
    p["ltm_ebitda_usd"] = 0.0
    p["ltm_sde_usd"] = 0.0
    res = run_valuation(p)
    _assert_all_4_invariants(res)
    assert res["dcf_summary"]["implied_ltm_ev_rev"] is None
    assert res["dcf_summary"]["implied_ltm_ev_ebitda"] is None
    assert res["projections"][0]["revenue_growth_pct"] is None


def test_top_level_flat_payload_fields_supported() -> None:
    p = _base_payload()
    flat: dict[str, Any] = {
        "company_name": "Flat Co",
        "valuation_date": "2026-06-30",
        "ltm_revenue_usd": p["ltm_revenue_usd"],
        "ltm_ebitda_usd": p["ltm_ebitda_usd"],
        "ltm_sde_usd": p["ltm_sde_usd"],
        "projections": p["projections"],
        "wacc_inputs": p["wacc_inputs"],
        "terminal_growth_pct": 3.0,
        "exit_ebitda_multiple": 9.0,
        "total_debt_usd": 1_180_000.00,
        "cash_and_equivalents_usd": 1_450_000.00,
        "fully_diluted_shares": 17_014_513,
        "ev_revenue_multiples": [2.2, 3.0, 4.0],
        "ev_ebitda_multiples": [8.0, 10.5, 13.5],
        "sde_multiples": [3.8, 4.5, 5.5],
    }
    res = run_valuation(flat)
    _assert_all_4_invariants(res)
    assert res["company_name"] == "Flat Co"
    assert res["valuation_date"] == "2026-06-30"
    assert res["dcf_summary"]["blended_ev_usd"] == 24_577_437.81


# ---------------------------------------------------------------------------
# 8. Input Immutability, Determinism & Cryptographic Merkle Anchor
# ---------------------------------------------------------------------------


def test_input_payload_never_mutated() -> None:
    original = demo_valuation_payload()
    snapshot = copy.deepcopy(original)
    res = run_valuation(original, wacc_override_pct=11.5, terminal_growth_pct=3.5)
    assert original == snapshot
    # Mutating returned result does not affect subsequent runs
    res["dcf_summary"]["blended_ev_usd"] = -999.0
    res2 = run_valuation(original, wacc_override_pct=11.5, terminal_growth_pct=3.5)
    assert res2["dcf_summary"]["blended_ev_usd"] > 0


def test_determinism_identical_merkle_root_across_repeated_runs() -> None:
    r1 = run_valuation(demo=True)
    r2 = run_valuation(demo=True)
    r3 = run_valuation(demo_valuation_payload())
    assert r1["valuation_merkle_root"] == r2["valuation_merkle_root"] == r3["valuation_merkle_root"]
    assert r1["dcf_summary"] == r2["dcf_summary"] == r3["dcf_summary"]


def test_merkle_root_excludes_generated_at_and_rendered_markdown() -> None:
    r1 = run_valuation(demo=True)
    r2 = run_valuation(demo=True)
    # Even when generated_at timestamps differ slightly, Merkle root is identical
    assert r1["valuation_merkle_root"] == r2["valuation_merkle_root"]


def test_merkle_root_changes_on_single_cent_debt_perturbation() -> None:
    p1 = _base_payload()
    p2 = _base_payload()
    p2["ev_bridge"]["total_debt_usd"] = 1_180_000.01
    r1 = run_valuation(p1)
    r2 = run_valuation(p2)
    assert r1["valuation_merkle_root"] != r2["valuation_merkle_root"]
    assert r1["dcf_summary"]["blended_equity_value_cents"] - r2["dcf_summary"]["blended_equity_value_cents"] == 1


def test_merkle_root_changes_on_single_bps_wacc_perturbation() -> None:
    r1 = run_valuation(demo=True, wacc_override_pct=Decimal("12.00"))
    r2 = run_valuation(demo=True, wacc_override_pct=Decimal("12.01"))
    assert r1["valuation_merkle_root"] != r2["valuation_merkle_root"]
    assert r2["dcf_summary"]["blended_ev_cents"] < r1["dcf_summary"]["blended_ev_cents"]


def test_company_name_and_valuation_date_override_resolution() -> None:
    p = _base_payload()
    p["company_name"] = "Payload Corp"
    p["valuation_date"] = "2026-09-30"

    r_from_payload = run_valuation(p)
    assert r_from_payload["company_name"] == "Payload Corp"
    assert r_from_payload["valuation_date"] == "2026-09-30"

    r_overridden = run_valuation(p, company_name="Acquirer Target LLC", valuation_date="2027-03-31")
    assert r_overridden["company_name"] == "Acquirer Target LLC"
    assert r_overridden["valuation_date"] == "2027-03-31"
    assert r_overridden["valuation_merkle_root"] != r_from_payload["valuation_merkle_root"]


# ---------------------------------------------------------------------------
# 9. Strict Input Validation & Error Guards
# ---------------------------------------------------------------------------


def test_error_when_payload_none_and_demo_false() -> None:
    with pytest.raises(ValueError, match="valuation_payload is required"):
        run_valuation(None, demo=False)


def test_error_non_bool_demo() -> None:
    with pytest.raises(ValueError, match="demo must be a boolean"):
        run_valuation(demo="yes")  # type: ignore[arg-type]


def test_error_non_dict_payload() -> None:
    with pytest.raises(ValueError, match="must be a dict"):
        run_valuation([1, 2, 3])  # type: ignore[arg-type]


def test_error_wacc_equal_to_terminal_growth() -> None:
    with pytest.raises(ValueError, match="strictly exceed"):
        run_valuation(demo=True, wacc_override_pct=3.0, terminal_growth_pct=3.0)


def test_error_wacc_less_than_terminal_growth() -> None:
    with pytest.raises(ValueError, match="strictly exceed"):
        run_valuation(demo=True, wacc_override_pct=2.5, terminal_growth_pct=3.0)


def test_error_wacc_override_less_than_or_equal_terminal_growth() -> None:
    with pytest.raises(ValueError, match="strictly exceed"):
        run_valuation(demo=True, terminal_growth_pct=12.48125)


def test_error_wacc_weights_not_summing_to_100() -> None:
    p = _base_payload()
    p["wacc_inputs"]["equity_weight_pct"] = 80.0
    p["wacc_inputs"]["debt_weight_pct"] = 25.0
    with pytest.raises(ValueError, match="must equal 100.0"):
        run_valuation(p)


def test_error_missing_wacc_inputs_without_override() -> None:
    p = _base_payload()
    del p["wacc_inputs"]
    with pytest.raises(ValueError, match="wacc_inputs is required"):
        run_valuation(p)


def test_error_missing_cost_of_debt_when_debt_weight_positive() -> None:
    p = _base_payload()
    del p["wacc_inputs"]["pre_tax_cost_of_debt_pct"]
    with pytest.raises(ValueError, match="pre_tax_cost_of_debt_pct is required"):
        run_valuation(p)


def test_error_negative_terminal_growth() -> None:
    with pytest.raises(ValueError, match="terminal_growth_pct"):
        run_valuation(demo=True, terminal_growth_pct=-0.5)


def test_error_non_positive_exit_ebitda_multiple() -> None:
    with pytest.raises(ValueError, match="exit_ebitda_multiple"):
        run_valuation(demo=True, exit_ebitda_multiple=0.0)
    with pytest.raises(ValueError, match="exit_ebitda_multiple"):
        run_valuation(demo=True, exit_ebitda_multiple=-3.0)


def test_error_empty_or_non_list_projections() -> None:
    p_empty = _base_payload(projections=[])
    with pytest.raises(ValueError, match="non-empty list"):
        run_valuation(p_empty)

    p_bad = _base_payload(projections={"year": 1})
    with pytest.raises(ValueError, match="non-empty list"):
        run_valuation(p_bad)


def test_error_non_sequential_projection_years() -> None:
    p = _base_payload()
    p["projections"][2]["year"] = 9
    with pytest.raises(ValueError, match="sequential"):
        run_valuation(p)


def test_error_negative_revenue_or_debt_or_cash() -> None:
    p_rev = _base_payload()
    p_rev["projections"][0]["revenue_usd"] = -100.0
    with pytest.raises(ValueError, match="must be >= 0"):
        run_valuation(p_rev)

    p_debt = _base_payload()
    p_debt["ev_bridge"]["total_debt_usd"] = -1.0
    with pytest.raises(ValueError, match="must be >= 0"):
        run_valuation(p_debt)

    p_cash = _base_payload()
    p_cash["ev_bridge"]["cash_and_equivalents_usd"] = -1.0
    with pytest.raises(ValueError, match="must be >= 0"):
        run_valuation(p_cash)


def test_error_non_positive_or_fractional_or_bool_fully_diluted_shares() -> None:
    for bad_shares in (0, -100, 100.5, True, "abc", None):
        p = _base_payload()
        p["ev_bridge"]["fully_diluted_shares"] = bad_shares
        with pytest.raises(ValueError):
            run_valuation(p)


def test_error_nan_inf_and_bool_scalars_rejected() -> None:
    for bad_val in (float("nan"), float("inf"), float("-inf"), True, False):
        with pytest.raises(ValueError):
            run_valuation(demo=True, wacc_override_pct=bad_val)  # type: ignore[arg-type]

    p = _base_payload()
    p["projections"][0]["nwc_change_usd"] = float("nan")
    with pytest.raises(ValueError):
        run_valuation(p)


def test_error_invalid_comps_multiple_ordering() -> None:
    p = _base_payload()
    p["comps_benchmarks"]["ev_revenue_multiples"] = {"bear": 4.0, "base": 3.0, "bull": 2.0}
    with pytest.raises(ValueError, match="bear <= base <= bull"):
        run_valuation(p)


def test_error_invalid_valuation_date_format() -> None:
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        run_valuation(demo=True, valuation_date="12/31/2026")
    with pytest.raises(ValueError, match="valid calendar date"):
        run_valuation(demo=True, valuation_date="2026-02-30")


def test_error_missing_ltm_revenue_or_ebitda() -> None:
    p1 = _base_payload()
    del p1["ltm_revenue_usd"]
    with pytest.raises(ValueError, match="ltm_revenue_usd"):
        run_valuation(p1)

    p2 = _base_payload()
    del p2["ltm_ebitda_usd"]
    with pytest.raises(ValueError, match="ltm_ebitda_usd"):
        run_valuation(p2)


def test_error_non_dict_nested_sections() -> None:
    for field in ("wacc_inputs", "terminal_value_inputs", "ev_bridge", "comps_benchmarks", "ltm_metrics"):
        p = _base_payload()
        p[field] = ["bad"]
        with pytest.raises(ValueError, match="must be a dict"):
            run_valuation(p)


# ---------------------------------------------------------------------------
# 10. Markdown Rendering & Randomized Invariant Stress Suite
# ---------------------------------------------------------------------------


def test_markdown_rendering_contains_all_7_sections_and_golden_values() -> None:
    res = run_valuation(demo=True)
    md = res["rendered_markdown"]
    assert "## Omni-One M&A & Fundraising Valuation Report: Omni-One Holdings Inc." in md
    assert "### 1. CAPM / WACC Cost of Capital Derivation" in md
    assert "### 2. Unlevered Free Cash Flow (UFCF) Forecast & Present Value Schedule" in md
    assert "### 3. Dual Terminal Value & Exact Enterprise-to-Equity Value Bridge" in md
    assert "### 4. 5x5 WACC x Terminal Growth Sensitivity Matrix (Gordon Growth EV)" in md
    assert "### 5. Valuation Football Field & Rule-of-40 / SDE Comps Triangulation" in md
    assert "### 6. Valuation Alerts & Risk Disclosures" in md
    assert "### 7. Cryptographic Integrity Anchor (RFC-6962 SHA-256)" in md
    assert "12.48125%" in md
    assert "$24,577,437.81" in md
    assert "$24,847,437.81" in md
    assert "$1.4604" in md
    assert "50.00%" in md
    assert res["valuation_merkle_root"] in md


def test_markdown_escapes_pipe_and_newlines_in_company_name() -> None:
    res = run_valuation(demo=True, company_name="Alpha | Beta\nHoldings")
    md = res["rendered_markdown"]
    assert "Alpha \\| Beta Holdings" in md
    assert "\nHoldings" not in md


def test_markdown_handles_empty_or_partial_dict_safely() -> None:
    md_empty = format_valuation_markdown({})
    assert "## Omni-One M&A & Fundraising Valuation Report:" in md_empty
    assert "### 7. Cryptographic Integrity Anchor" in md_empty
    assert md_empty.endswith("\n")


def test_format_valuation_markdown_matches_result_rendered_markdown() -> None:
    res = run_valuation(demo=True)
    assert format_valuation_markdown(res) == res["rendered_markdown"]


def test_randomized_50_scenarios_preserve_all_4_invariants() -> None:
    rng = random.Random(20261231)
    for idx in range(50):
        ltm_rev = round(rng.uniform(500_000, 50_000_000), 2)
        ltm_ebitda_margin = rng.uniform(-0.15, 0.40)
        ltm_ebitda = round(ltm_rev * ltm_ebitda_margin, 2)
        ltm_sde = round(ltm_ebitda + rng.uniform(0, 350_000), 2)

        projs: list[dict[str, Any]] = []
        rev = ltm_rev
        for yr in range(1, 6):
            rev = round(rev * rng.uniform(0.95, 1.45), 2)
            projs.append(
                {
                    "year": yr,
                    "revenue_usd": rev,
                    "ebitda_margin_pct": round(rng.uniform(5.0, 42.0), 2),
                    "da_pct_of_rev": round(rng.uniform(1.0, 6.0), 2),
                    "capex_pct_of_rev": round(rng.uniform(1.0, 7.0), 2),
                    "nwc_change_usd": round(rng.uniform(-100_000, 500_000), 2),
                    "effective_tax_rate_pct": round(rng.uniform(15.0, 32.0), 2),
                }
            )

        we = round(rng.uniform(50.0, 100.0), 2)
        wd = round(100.0 - we, 2)
        g_pct = round(rng.uniform(0.0, 4.5), 2)
        exit_m = round(rng.uniform(3.5, 18.0), 2)

        payload: dict[str, Any] = {
            "company_name": f"Stress Co #{idx + 1}",
            "valuation_date": "2026-12-31",
            "ltm_revenue_usd": ltm_rev,
            "ltm_ebitda_usd": ltm_ebitda,
            "ltm_sde_usd": ltm_sde,
            "projections": projs,
            "wacc_inputs": {
                "risk_free_rate_pct": round(rng.uniform(3.0, 5.5), 2),
                "equity_risk_premium_pct": round(rng.uniform(4.5, 6.5), 2),
                "beta": round(rng.uniform(0.7, 2.0), 2),
                "size_premium_pct": round(rng.uniform(0.5, 4.0), 2),
                "pre_tax_cost_of_debt_pct": round(rng.uniform(5.0, 12.0), 2),
                "tax_rate_pct": round(rng.uniform(15.0, 30.0), 2),
                "equity_weight_pct": we,
                "debt_weight_pct": wd,
            },
            "terminal_value_inputs": {
                "terminal_growth_pct": g_pct,
                "exit_ebitda_multiple": exit_m,
            },
            "ev_bridge": {
                "total_debt_usd": round(rng.uniform(0, 15_000_000), 2),
                "cash_and_equivalents_usd": round(rng.uniform(0, 10_000_000), 2),
                "fully_diluted_shares": rng.randint(100_000, 50_000_000),
            },
        }
        res = run_valuation(payload)
        _assert_all_4_invariants(res)
