"""Comprehensive unit tests for Deterministic ASC 740 Corporate Tax Provision, IRC §41 R&D Tax Credit & IRC §6655 Quarterly Estimated Tax Planner (`taxprov-1.0`)."""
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
from omni_one.packs import tax_provision as tp
from omni_one.packs.tax_provision import (
    ALERT_CODES,
    ALERT_SEVERITIES,
    FEDERAL_STATUTORY_RATE_PCT,
    QSB_PAYROLL_OFFSET_CAP_CENTS,
    QSB_PAYROLL_OFFSET_CAP_USD,
    SCHEMA_VERSION,
    TAX_CHART_OF_ACCOUNTS,
    TAX_PROVISION_STATUSES,
    compute_tax_provision,
    demo_tax_provision_payload,
    format_tax_provision_markdown,
)

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")

_REQUIRED_TOP_LEVEL_KEYS = {
    "schema_version",
    "shop_name",
    "tax_year",
    "generated_at",
    "status",
    "summary",
    "summary_text",
    "m1_bridge",
    "provision_summary",
    "etr_reconciliation",
    "rd_credit_detail",
    "quarterly_schedule",
    "journal_entries",
    "total_debits_usd",
    "total_credits_usd",
    "alerts",
    "m1_bridge_verified",
    "provision_conservation_verified",
    "etr_reconciliation_verified",
    "quarterly_schedule_verified",
    "journal_balanced",
    "taxprov_merkle_root",
    "rendered_markdown",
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


def _assert_all_5_invariants(res: dict[str, Any]) -> None:
    """Assert ALL 5 exact integer-cent ASC 740 / IRC §6655 invariants (0c drift) & hygiene."""
    _assert_no_nonfinite_floats(res)

    assert res["schema_version"] == SCHEMA_VERSION
    assert res["status"] in TAX_PROVISION_STATUSES
    assert res["m1_bridge_verified"] is True
    assert res["provision_conservation_verified"] is True
    assert res["etr_reconciliation_verified"] is True
    assert res["quarterly_schedule_verified"] is True
    assert res["journal_balanced"] is True
    assert _HEX64_RE.match(res["taxprov_merkle_root"])

    m1 = res["m1_bridge"]
    ps = res["provision_summary"]
    etr = res["etr_reconciliation"]
    q_sched = res["quarterly_schedule"]
    est = res["estimated_tax_summary"]

    # 1. Exact 0c M-1 Bridge invariant
    assert (
        m1["pre_tax_book_income_cents"]
        + m1["net_permanent_diff_cents"]
        + m1["net_temporary_diff_cents"]
        == m1["taxable_income_cents"]
    )
    assert sum(p["amount_cents"] for p in m1["permanent_differences"]) == m1["net_permanent_diff_cents"]
    assert sum(t["amount_cents"] for t in m1["temporary_differences"]) == m1["net_temporary_diff_cents"]

    # 2. Exact 0c Provision Conservation invariant
    assert (
        ps["total_tax_provision_cents"]
        == ps["current_tax_net_cents"] + ps["net_deferred_tax_expense_cents"]
    )
    assert (
        ps["current_tax_net_cents"]
        == ps["current_federal_tax_net_cents"] + ps["current_state_tax_cents"]
    )
    assert ps["net_deferred_tax_expense_cents"] == ps["total_dtl_cents"] - ps["total_dta_cents"]
    assert ps["total_dta_cents"] == ps["gross_dta_cents"] - ps["valuation_allowance_cents"]
    assert ps["net_income_after_tax_cents"] == (
        ps["pre_tax_book_income_cents"] - ps["total_tax_provision_cents"]
    )

    # 3. Exact 0c ASC 740 ETR Reconciliation invariant
    bridge_sum = sum(b["tax_effect_cents"] for b in etr["bridge_items"])
    assert bridge_sum == etr["bridge_items_sum_cents"]
    assert (
        etr["expected_tax_at_fed_statutory_cents"] + bridge_sum
        == ps["total_tax_provision_cents"]
        == etr["total_tax_provision_cents"]
    )

    # 4. Exact 0c Hamilton Quarterly Estimated Schedule invariant
    assert len(q_sched) == 4
    assert [q["quarter"] for q in q_sched] == ["Q1", "Q2", "Q3", "Q4"]
    assert sum(q["required_cents"] for q in q_sched) == est["required_annual_safe_harbor_cents"]
    assert sum(q["paid_cents"] for q in q_sched) == est["total_payments_made_ytd_cents"]
    assert q_sched[-1]["cumulative_required_cents"] == est["required_annual_safe_harbor_cents"]
    assert q_sched[-1]["remaining_due_cents"] == est["q4_cash_due_cents"]

    # 5. Exact 0c Balanced CPA Journal invariant
    dr_sum = sum(e["debit_cents"] for e in res["journal_entries"])
    cr_sum = sum(e["credit_cents"] for e in res["journal_entries"])
    assert dr_sum == cr_sum == res["total_debits_cents"] == res["total_credits_cents"]
    assert res["total_debits_usd"] == res["total_credits_usd"]
    for entry in res["journal_entries"]:
        assert entry["debit_cents"] >= 0
        assert entry["credit_cents"] >= 0
        assert (entry["debit_cents"] == 0) ^ (entry["credit_cents"] == 0)

    # Alert vocabulary check
    for alert in res["alerts"]:
        assert alert["code"] in ALERT_CODES
        assert alert["severity"] in ALERT_SEVERITIES


def _clean_payload(
    *,
    ptbi: float = 500_000.0,
    fed_rate: float = 21.0,
    state_rate: float = 5.0,
    perm: list[dict[str, Any]] | None = None,
    temp: list[dict[str, Any]] | None = None,
    rd: dict[str, Any] | None = None,
    est: dict[str, Any] | None = None,
    **extra: Any,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "shop_name": "Clean Corp",
        "tax_year": 2026,
        "pre_tax_book_income_usd": ptbi,
        "federal_statutory_rate_pct": fed_rate,
        "blended_state_rate_pct": state_rate,
        "permanent_differences": perm if perm is not None else [],
        "temporary_differences": temp if temp is not None else [],
    }
    if rd is not None:
        payload["rd_credit"] = rd
    if est is not None:
        payload["estimated_payments"] = est
    payload.update(extra)
    return payload


# ---------------------------------------------------------------------------
# 1. Public API, Constants, Pure Stdlib & Python 3.10-3.12 Hygiene
# ---------------------------------------------------------------------------


def test_public_api_constants_and_exports() -> None:
    assert SCHEMA_VERSION == "taxprov-1.0"
    assert isinstance(FEDERAL_STATUTORY_RATE_PCT, Decimal)
    assert Decimal("21.00") == FEDERAL_STATUTORY_RATE_PCT
    assert QSB_PAYROLL_OFFSET_CAP_USD == 500000.0
    assert QSB_PAYROLL_OFFSET_CAP_CENTS == 50_000_000
    assert set(TAX_PROVISION_STATUSES) == {
        "PROVISION_READY",
        "ESTIMATED_PAYMENT_DUE",
        "NOL_BENEFIT_POSITION",
    }
    assert set(ALERT_CODES) == {
        "ETR_VARIANCE_MATERIAL",
        "RD_TAX_CREDIT_CAPTURED",
        "DTL_MACRS_DEFERRED_LIABILITY",
        "Q4_ESTIMATED_TAX_CASH_DUE",
        "NOL_LOSS_CARRYFORWARD",
    }
    assert set(ALERT_SEVERITIES) == {"CRITICAL", "HIGH", "MEDIUM", "INFO"}
    assert {"1420", "1425", "1435", "2310", "2320", "2510", "5210", "8100", "8110", "8150"} == set(
        TAX_CHART_OF_ACCOUNTS.keys()
    )
    assert {
        "SCHEMA_VERSION",
        "FEDERAL_STATUTORY_RATE_PCT",
        "QSB_PAYROLL_OFFSET_CAP_USD",
        "demo_tax_provision_payload",
        "compute_tax_provision",
        "format_tax_provision_markdown",
    }.issubset(set(tp.__all__))


def test_pure_stdlib_only_zero_type_ignore_and_py310_utc_hygiene() -> None:
    src_path = Path(tp.__file__).resolve()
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
        {"claim": "m1", "amount": 850000.0, "zero": -0.0},
        {"claim": "etr", "rate": 22.15, "ok": True},
        {"claim": "q4", "due": 40000.0},
    ]
    tp_json = [tp._canonical_json(s) for s in samples]
    vcp_json = [vcp_canonical_json(s) for s in samples]
    assert tp_json == vcp_json

    tp_leaves = [tp._hash_leaf(s) for s in tp_json]
    vcp_leaves = [vcp_hash_leaf(s) for s in vcp_json]
    assert tp_leaves == vcp_leaves
    assert tp._hash_node(tp_leaves[0], tp_leaves[1]) == vcp_hash_node(vcp_leaves[0], vcp_leaves[1])
    assert tp._merkle_root(tp_leaves) == vcp_merkle_root(vcp_leaves)


def test_demo_payload_structure_and_fresh_copies() -> None:
    p1 = demo_tax_provision_payload()
    p2 = demo_tax_provision_payload()
    assert p1 == p2
    assert p1 is not p2
    assert p1["tax_year"] == 2026
    assert p1["pre_tax_book_income_usd"] == 850_000.00
    assert p1["federal_statutory_rate_pct"] == 21.00
    assert p1["blended_state_rate_pct"] == 6.50
    assert len(p1["permanent_differences"]) == 3
    assert len(p1["temporary_differences"]) == 4
    p1["permanent_differences"][0]["amount_usd"] = 999_999.0
    assert demo_tax_provision_payload()["permanent_differences"][0]["amount_usd"] == 18_000.00


def test_required_top_level_keys_and_utc_timestamp() -> None:
    res = compute_tax_provision(demo=True)
    missing = _REQUIRED_TOP_LEVEL_KEYS - set(res.keys())
    assert not missing, f"Missing required top-level keys: {missing}"
    assert res["deterministic"] is True
    assert res["offline"] is True
    assert res["free"] is True
    parsed_dt = datetime.fromisoformat(res["generated_at"])
    assert parsed_dt.tzinfo is not None


# ---------------------------------------------------------------------------
# 2. Demo Golden Verification (Exact Cent-by-Cent Tie-Out)
# ---------------------------------------------------------------------------


def test_demo_all_5_invariants_and_status() -> None:
    res = compute_tax_provision(demo=True)
    _assert_all_5_invariants(res)
    assert res["shop_name"] == "our shop"
    assert res["tax_year"] == 2026
    assert res["status"] == "ESTIMATED_PAYMENT_DUE"


def test_demo_m1_bridge_golden_metrics() -> None:
    res = compute_tax_provision(demo=True)
    m1 = res["m1_bridge"]
    assert m1["pre_tax_book_income_usd"] == 850_000.00
    assert m1["pre_tax_book_income_cents"] == 85_000_000
    assert m1["net_permanent_diff_usd"] == 15_000.00
    assert m1["net_permanent_diff_cents"] == 1_500_000
    assert m1["net_temporary_diff_usd"] == -25_000.00
    assert m1["net_temporary_diff_cents"] == -2_500_000
    assert m1["taxable_income_usd"] == 840_000.00
    assert m1["taxable_income_cents"] == 84_000_000
    assert m1["federal_taxable_income_usd"] == 785_400.00
    assert m1["nol_generated_cents"] == 0


def test_demo_enacted_rates_and_current_tax_golden() -> None:
    res = compute_tax_provision(demo=True)
    ps = res["provision_summary"]
    assert ps["federal_statutory_rate_pct"] == 21.0
    assert ps["blended_state_rate_pct"] == 6.5
    assert ps["net_state_rate_pct"] == 5.135
    assert ps["combined_statutory_rate_pct"] == 26.135
    assert ps["current_state_tax_usd"] == 54_600.00
    assert ps["current_federal_tax_gross_usd"] == 164_934.00
    assert ps["current_tax_gross_usd"] == 219_534.00
    assert ps["rd_credit_applied_current_usd"] == 37_800.00
    assert ps["current_federal_tax_net_usd"] == 127_134.00
    assert ps["current_tax_net_usd"] == 181_734.00


def test_demo_rd_credit_golden() -> None:
    res = compute_tax_provision(demo=True)
    rd = res["rd_credit_detail"]
    assert rd["method"] == "ASC_STANDARD_14PCT"
    assert rd["asc_rate_pct"] == 14.0
    assert rd["current_year_qre_usd"] == 420_000.00
    assert rd["prior_3yr_qre_usd"] == [260_000.0, 300_000.0, 340_000.0]
    assert rd["prior_3yr_avg_qre_usd"] == 300_000.00
    assert rd["base_amount_usd"] == 150_000.00
    assert rd["excess_qre_usd"] == 270_000.00
    assert rd["gross_credit_usd"] == 37_800.00
    assert rd["is_qualified_small_business"] is True
    assert rd["qsb_payroll_offset_applied_usd"] == 0.0
    assert rd["income_tax_credit_applied_current_usd"] == 37_800.00
    assert rd["income_tax_credit_carryforward_usd"] == 0.0


def test_demo_deferred_tax_and_total_provision_golden() -> None:
    res = compute_tax_provision(demo=True)
    ps = res["provision_summary"]
    temps = {t["id"]: t for t in res["m1_bridge"]["temporary_differences"]}
    assert temps["TEMP-MACRS-DEPR"]["deferred_classification"] == "DTL"
    assert temps["TEMP-MACRS-DEPR"]["dtl_usd"] == 31_362.00
    assert temps["TEMP-ASC606-DEFREV"]["dta_usd"] == 11_760.75
    assert temps["TEMP-SEC461-ACCRUALS"]["dta_usd"] == 9_147.25
    assert temps["TEMP-ASC326-CECL"]["dta_usd"] == 3_920.25

    assert ps["total_dta_usd"] == 24_828.25
    assert ps["total_dtl_usd"] == 31_362.00
    assert ps["net_deferred_tax_position_usd"] == -6_533.75
    assert ps["net_deferred_tax_expense_usd"] == 6_533.75
    assert ps["total_tax_provision_usd"] == 188_267.75
    assert ps["effective_tax_rate_pct"] == 22.15
    assert ps["net_income_after_tax_usd"] == 661_732.25
    assert ps["etr_vs_combined_bps"] == -399
    assert ps["etr_vs_federal_bps"] == 115


def test_demo_etr_reconciliation_exact_zero_residual() -> None:
    res = compute_tax_provision(demo=True)
    etr = res["etr_reconciliation"]
    assert etr["expected_tax_at_fed_statutory_usd"] == 178_500.00
    assert etr["total_tax_provision_usd"] == 188_267.75
    codes = [b["code"] for b in etr["bridge_items"]]
    assert "ROUNDING_ADJUSTMENT" not in codes
    by_code = {b["code"]: b for b in etr["bridge_items"]}
    assert by_code["STATE_TAX_NET_OF_FED"]["tax_effect_usd"] == 43_647.50
    assert by_code["PERM:PERM-MEALS-50"]["tax_effect_usd"] == 4_704.30
    assert by_code["PERM:PERM-PENALTIES"]["tax_effect_usd"] == 1_829.45
    assert by_code["PERM:PERM-MUNI-INTEREST"]["tax_effect_usd"] == -2_613.50
    assert by_code["IRC_41_RD_CREDIT"]["tax_effect_usd"] == -37_800.00


def test_demo_quarterly_schedule_golden() -> None:
    res = compute_tax_provision(demo=True)
    est = res["estimated_tax_summary"]
    sched = res["quarterly_schedule"]
    assert est["safe_harbor_method"] == "PRIOR_YEAR_100PCT_SAFE_HARBOR"
    assert est["required_annual_safe_harbor_usd"] == 160_000.00
    assert est["total_payments_made_ytd_usd"] == 120_000.00
    assert est["q4_cash_due_usd"] == 40_000.00
    assert est["extension_true_up_due_usd"] == 21_734.00
    assert est["overpayment_refund_usd"] == 0.0
    assert est["safe_harbor_met"] is False
    assert [q["due_date"] for q in sched] == [
        "2026-04-15",
        "2026-06-15",
        "2026-09-15",
        "2026-12-15",
    ]
    assert [q["required_usd"] for q in sched] == [40_000.0, 40_000.0, 40_000.0, 40_000.0]
    assert [q["status"] for q in sched] == ["PAID", "PAID", "PAID", "DUE"]
    assert sched[3]["remaining_due_usd"] == 40_000.00


def test_demo_journal_and_alerts_golden() -> None:
    res = compute_tax_provision(demo=True)
    assert res["total_debits_usd"] == 213_096.00
    assert res["total_credits_usd"] == 213_096.00
    assert len(res["journal_entries"]) == 7

    # Net P&L tax expense accounts (8100, 8110, 8150) == total_tax_provision
    pnl_net_c = sum(
        e["debit_cents"] - e["credit_cents"]
        for e in res["journal_entries"]
        if e["account_code"] in ("8100", "8110", "8150")
    )
    assert pnl_net_c == res["provision_summary"]["total_tax_provision_cents"]

    alert_codes = {a["code"] for a in res["alerts"]}
    assert alert_codes == {
        "Q4_ESTIMATED_TAX_CASH_DUE",
        "DTL_MACRS_DEFERRED_LIABILITY",
        "ETR_VARIANCE_MATERIAL",
        "RD_TAX_CREDIT_CAPTURED",
    }
    by_code = {a["code"]: a for a in res["alerts"]}
    assert by_code["Q4_ESTIMATED_TAX_CASH_DUE"]["severity"] == "HIGH"
    assert by_code["DTL_MACRS_DEFERRED_LIABILITY"]["severity"] == "MEDIUM"
    assert by_code["ETR_VARIANCE_MATERIAL"]["severity"] == "MEDIUM"
    assert by_code["RD_TAX_CREDIT_CAPTURED"]["severity"] == "INFO"


# ---------------------------------------------------------------------------
# 3. Schedule M-1 Bridge & ASC 740 DTA / DTL / Valuation Allowance
# ---------------------------------------------------------------------------


def test_clean_zero_diffs_matches_combined_statutory_rate_exactly() -> None:
    # Fully paid safe harbor, zero diffs, zero R&D -> PROVISION_READY, 0 alerts
    payload = _clean_payload(
        ptbi=400_000.0,
        fed_rate=21.0,
        state_rate=6.5,
        est={"prior_year_tax_liability_usd": 104_540.0, "payments_made_ytd_usd": [26_135.0] * 4},
    )
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    ps = res["provision_summary"]
    assert res["status"] == "PROVISION_READY"
    assert ps["taxable_income_usd"] == 400_000.0
    assert ps["total_dta_cents"] == 0
    assert ps["total_dtl_cents"] == 0
    assert ps["net_deferred_tax_expense_cents"] == 0
    assert ps["total_tax_provision_usd"] == 104_540.00
    assert ps["effective_tax_rate_pct"] == 26.14
    assert res["alerts"] == []


def test_temporary_differences_shift_current_vs_deferred_but_preserve_total_provision() -> None:
    """Fundamental ASC 740 theorem: temporary differences do not alter Total Tax Provision or ETR."""
    base = compute_tax_provision(_clean_payload(ptbi=600_000.0, fed_rate=21.0, state_rate=6.5))
    with_temp = compute_tax_provision(
        _clean_payload(
            ptbi=600_000.0,
            fed_rate=21.0,
            state_rate=6.5,
            temp=[
                {"name": "MACRS Depr", "amount_usd": -150_000.0},
                {"name": "Warranty Reserve", "amount_usd": 60_000.0},
            ],
        )
    )
    _assert_all_5_invariants(base)
    _assert_all_5_invariants(with_temp)
    assert with_temp["provision_summary"]["current_tax_net_cents"] < base["provision_summary"]["current_tax_net_cents"]
    assert with_temp["provision_summary"]["net_deferred_tax_expense_cents"] > 0
    assert (
        with_temp["provision_summary"]["total_tax_provision_cents"]
        == base["provision_summary"]["total_tax_provision_cents"]
    )
    assert (
        with_temp["provision_summary"]["effective_tax_rate_pct"]
        == base["provision_summary"]["effective_tax_rate_pct"]
    )


def test_all_dta_temporary_diffs_create_deferred_tax_benefit_journal_credit() -> None:
    payload = _clean_payload(
        ptbi=500_000.0,
        fed_rate=21.0,
        state_rate=5.0,
        temp=[
            {"name": "Deferred Revenue", "amount_usd": 100_000.0},
            {"name": "Bad Debt Reserve", "amount_usd": 20_000.0},
        ],
    )
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    ps = res["provision_summary"]
    assert ps["total_dtl_cents"] == 0
    assert ps["total_dta_cents"] > 0
    assert ps["net_deferred_tax_expense_cents"] == -ps["total_dta_cents"]
    # Verify CR 8150 Deferred Tax Benefit in CPA journal
    def_ben_lines = [e for e in res["journal_entries"] if e["account_code"] == "8150"]
    assert len(def_ben_lines) == 1
    assert def_ben_lines[0]["credit_cents"] == ps["total_dta_cents"]
    assert def_ben_lines[0]["debit_cents"] == 0
    # No DTL alert since DTL == 0
    assert not any(a["code"] == "DTL_MACRS_DEFERRED_LIABILITY" for a in res["alerts"])


def test_dtl_alert_severity_scaling_info_medium_high() -> None:
    # Small DTL (< $5,000) -> INFO
    r_info = compute_tax_provision(
        _clean_payload(ptbi=300_000.0, state_rate=0.0, temp=[{"name": "MACRS", "amount_usd": -10_000.0}])
    )
    # Medium DTL ($5,000 .. < $100,000) -> MEDIUM
    r_med = compute_tax_provision(
        _clean_payload(ptbi=300_000.0, state_rate=0.0, temp=[{"name": "MACRS", "amount_usd": -100_000.0}])
    )
    # High DTL (>= $100,000) -> HIGH
    r_high = compute_tax_provision(
        _clean_payload(ptbi=800_000.0, state_rate=0.0, temp=[{"name": "MACRS", "amount_usd": -500_000.0}])
    )
    for r, expected_sev in [(r_info, "INFO"), (r_med, "MEDIUM"), (r_high, "HIGH")]:
        _assert_all_5_invariants(r)
        dtl_alerts = [a for a in r["alerts"] if a["code"] == "DTL_MACRS_DEFERRED_LIABILITY"]
        assert len(dtl_alerts) == 1
        assert dtl_alerts[0]["severity"] == expected_sev


def test_zero_amount_differences_and_alias_fields() -> None:
    payload = _clean_payload(
        ptbi="$250,000.00",  # type: ignore[arg-type]
        perm=[
            {"description": "Zero Perm", "amount_usd": 0.0},
            {"label": "Meals Disallowed", "amount_cents": 500_000},
        ],
        temp=[
            {"label": "Zero Temp", "diff_usd": 0.0},
            {"description": "Accrued Bonus", "adjustment_usd": "$10,000.00"},
        ],
    )
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    assert res["m1_bridge"]["permanent_differences"][0]["direction"] == "NEUTRAL"
    assert res["m1_bridge"]["permanent_differences"][1]["amount_usd"] == 5_000.0
    assert res["m1_bridge"]["temporary_differences"][0]["deferred_classification"] == "NEUTRAL"
    assert res["m1_bridge"]["temporary_differences"][1]["deferred_classification"] == "DTA"
    assert res["m1_bridge"]["taxable_income_usd"] == 265_000.0


def test_valuation_allowance_pct_and_usd_clamping() -> None:
    # 50% Valuation Allowance on DTA
    p_pct = _clean_payload(
        ptbi=200_000.0,
        fed_rate=21.0,
        state_rate=0.0,
        temp=[{"name": "Deferred Rev", "amount_usd": 100_000.0}],
        valuation_allowance_pct=50.0,
    )
    r_pct = compute_tax_provision(p_pct)
    _assert_all_5_invariants(r_pct)
    ps = r_pct["provision_summary"]
    assert ps["gross_dta_usd"] == 21_000.0
    assert ps["valuation_allowance_usd"] == 10_500.0
    assert ps["total_dta_usd"] == 10_500.0
    assert any(b["code"] == "VALUATION_ALLOWANCE" for b in r_pct["etr_reconciliation"]["bridge_items"])
    assert any(e["account_code"] == "1425" and e["credit_usd"] == 10_500.0 for e in r_pct["journal_entries"])

    # Valuation Allowance USD > gross DTA gets clamped to gross DTA
    p_usd = _clean_payload(
        ptbi=200_000.0,
        fed_rate=21.0,
        state_rate=0.0,
        temp=[{"name": "Deferred Rev", "amount_usd": 100_000.0}],
        valuation_allowance_usd=50_000.0,
    )
    r_usd = compute_tax_provision(p_usd)
    _assert_all_5_invariants(r_usd)
    assert r_usd["provision_summary"]["valuation_allowance_usd"] == 21_000.0
    assert r_usd["provision_summary"]["total_dta_usd"] == 0.0


def test_macrs_bonus_depreciation_turning_book_profit_into_nol_preserves_etr() -> None:
    payload = _clean_payload(
        ptbi=100_000.0,
        fed_rate=21.0,
        state_rate=6.5,
        temp=[{"name": "Bonus MACRS", "amount_usd": -300_000.0}],
    )
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    ps = res["provision_summary"]
    assert res["status"] == "NOL_BENEFIT_POSITION"
    assert ps["taxable_income_usd"] == -200_000.0
    assert ps["nol_generated_usd"] == 200_000.0
    assert ps["current_tax_net_usd"] == 0.0
    assert ps["nol_dta_usd"] == 52_270.00
    assert ps["total_dtl_usd"] == 78_405.00
    assert ps["net_deferred_tax_expense_usd"] == 26_135.00
    assert ps["total_tax_provision_usd"] == 26_135.00
    assert ps["effective_tax_rate_pct"] == 26.14
    assert any(a["code"] == "NOL_LOSS_CARRYFORWARD" for a in res["alerts"])


# ---------------------------------------------------------------------------
# 4. IRC §41 Federal R&D Tax Credit (14% ASC, 6% Startup, QSB $500k Cap)
# ---------------------------------------------------------------------------


def test_rd_credit_14pct_zero_excess_when_current_below_base() -> None:
    payload = _clean_payload(
        ptbi=400_000.0,
        rd={
            "current_year_qre_usd": 100_000.0,
            "prior_3yr_qre_usd": [300_000.0, 300_000.0, 300_000.0],
        },
    )
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    rd = res["rd_credit_detail"]
    assert rd["method"] == "ASC_STANDARD_14PCT"
    assert rd["base_amount_usd"] == 150_000.0
    assert rd["excess_qre_usd"] == 0.0
    assert rd["gross_credit_usd"] == 0.0
    assert not any(a["code"] == "RD_TAX_CREDIT_CAPTURED" for a in res["alerts"])


def test_rd_credit_14pct_non_divisible_prior_3yr_exact_fraction_rounding() -> None:
    # sum = 300,001.00 -> avg = 100,000.33, 50% base = 300,001 / 6 = 50,000.1666... -> 50,000.17
    payload = _clean_payload(
        ptbi=500_000.0,
        rd={
            "current_year_qre_usd": 200_000.00,
            "prior_3yr_qre_usd": [100_001.00, 100_000.00, 100_000.00],
        },
    )
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    rd = res["rd_credit_detail"]
    assert rd["prior_3yr_avg_qre_usd"] == 100_000.33
    assert rd["base_amount_usd"] == 50_000.17
    assert rd["excess_qre_usd"] == 149_999.83
    # 149,999.83 * 0.14 = 20,999.9762 -> 20,999.98
    assert rd["gross_credit_usd"] == 20_999.98


@pytest.mark.parametrize(
    "prior_qres",
    [
        [],
        [0.0, 0.0, 0.0],
        [0.0, 200_000.0, 300_000.0],
        [200_000.0, 300_000.0],
    ],
)
def test_rd_credit_6pct_startup_rule_when_any_prior_year_zero_or_missing(
    prior_qres: list[float],
) -> None:
    payload = _clean_payload(
        ptbi=500_000.0,
        rd={"current_year_qre_usd": 250_000.0, "prior_3yr_qre_usd": prior_qres},
    )
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    rd = res["rd_credit_detail"]
    assert rd["method"] == "ASC_STARTUP_6PCT"
    assert rd["asc_rate_pct"] == 6.0
    assert rd["base_amount_usd"] == 0.0
    assert rd["excess_qre_usd"] == 250_000.0
    assert rd["gross_credit_usd"] == 15_000.00


def test_rd_credit_zero_current_qre_returns_none_method() -> None:
    payload = _clean_payload(
        ptbi=500_000.0,
        rd={"current_year_qre_usd": 0.0, "prior_3yr_qre_usd": [100_000.0, 100_000.0, 100_000.0]},
    )
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    assert res["rd_credit_detail"]["method"] == "NONE"
    assert res["rd_credit_detail"]["gross_credit_cents"] == 0


def test_rd_credit_qsb_partial_payroll_offset_journal_and_etr() -> None:
    payload = demo_tax_provision_payload()
    payload["rd_credit"]["qsb_payroll_offset_election_usd"] = 15_000.00
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    rd = res["rd_credit_detail"]
    assert rd["gross_credit_usd"] == 37_800.00
    assert rd["qsb_payroll_offset_applied_usd"] == 15_000.00
    assert rd["qsb_payroll_offset_capped"] is False
    assert rd["income_tax_credit_available_usd"] == 22_800.00
    assert rd["income_tax_credit_applied_current_usd"] == 22_800.00

    # ETR bridge only reflects income-tax credit portion (-$22,800)
    rd_bridge = [b for b in res["etr_reconciliation"]["bridge_items"] if b["code"] == "IRC_41_RD_CREDIT"]
    assert len(rd_bridge) == 1
    assert rd_bridge[0]["tax_effect_usd"] == -22_800.00

    # CPA journal posts DR 1435 / CR 5210 for $15,000 QSB payroll offset
    assert any(e["account_code"] == "1435" and e["debit_usd"] == 15_000.0 for e in res["journal_entries"])
    assert any(e["account_code"] == "5210" and e["credit_usd"] == 15_000.0 for e in res["journal_entries"])


def test_rd_credit_qsb_payroll_offset_enforces_500k_statutory_cap() -> None:
    # Gross credit = 14% * (6,000,000 - 1,000,000) = 700,000; QSB election 650,000 -> capped at 500,000!
    payload = _clean_payload(
        ptbi=4_000_000.0,
        fed_rate=21.0,
        state_rate=5.0,
        rd={
            "current_year_qre_usd": 6_000_000.0,
            "prior_3yr_qre_usd": [2_000_000.0, 2_000_000.0, 2_000_000.0],
            "is_qualified_small_business": True,
            "qsb_payroll_offset_election_usd": 650_000.0,
        },
    )
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    rd = res["rd_credit_detail"]
    assert rd["gross_credit_usd"] == 700_000.00
    assert rd["qsb_payroll_offset_applied_usd"] == QSB_PAYROLL_OFFSET_CAP_USD == 500_000.00
    assert rd["qsb_payroll_offset_capped"] is True
    assert rd["income_tax_credit_available_usd"] == 200_000.00
    assert rd["income_tax_credit_applied_current_usd"] == 200_000.00


def test_rd_credit_qsb_payroll_offset_capped_by_gross_credit() -> None:
    payload = demo_tax_provision_payload()
    payload["rd_credit"]["qsb_payroll_offset_election_usd"] = 100_000.00
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    rd = res["rd_credit_detail"]
    assert rd["qsb_payroll_offset_applied_usd"] == 37_800.00
    assert rd["qsb_payroll_offset_capped"] is True
    assert rd["income_tax_credit_available_usd"] == 0.0


def test_rd_credit_non_qsb_cannot_elect_payroll_offset() -> None:
    payload = demo_tax_provision_payload()
    payload["rd_credit"]["is_qualified_small_business"] = False
    payload["rd_credit"]["qsb_payroll_offset_election_usd"] = 20_000.00
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    rd = res["rd_credit_detail"]
    assert rd["qsb_payroll_offset_applied_usd"] == 0.0
    assert rd["qsb_payroll_offset_capped"] is True
    assert rd["income_tax_credit_applied_current_usd"] == 37_800.00


def test_rd_credit_exceeding_federal_tax_creates_carryforward_dta() -> None:
    # PTBI = $100,000, State = 0% -> Fed gross tax = $21,000; R&D credit = $36,000 (6% * $600k)
    payload = _clean_payload(
        ptbi=100_000.0,
        fed_rate=21.0,
        state_rate=0.0,
        rd={"current_year_qre_usd": 600_000.0, "prior_3yr_qre_usd": []},
    )
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    rd = res["rd_credit_detail"]
    ps = res["provision_summary"]
    assert rd["gross_credit_usd"] == 36_000.00
    assert rd["income_tax_credit_applied_current_usd"] == 21_000.00
    assert rd["income_tax_credit_carryforward_usd"] == 15_000.00
    assert ps["current_federal_tax_net_usd"] == 0.0
    assert ps["rd_credit_carryforward_dta_usd"] == 15_000.00
    assert ps["total_dta_usd"] == 15_000.00
    assert ps["net_deferred_tax_expense_usd"] == -15_000.00
    assert ps["total_tax_provision_usd"] == -15_000.00


# ---------------------------------------------------------------------------
# 5. NOL Loss Positions & Zero / Break-Even Edge Cases
# ---------------------------------------------------------------------------


def test_nol_loss_position_full_benefit_and_alert() -> None:
    payload = _clean_payload(
        ptbi=-500_000.0,
        fed_rate=21.0,
        state_rate=6.5,
        perm=[{"name": "Disallowed Meals", "amount_usd": 10_000.0}],
        temp=[{"name": "MACRS Depr", "amount_usd": -20_000.0}],
    )
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    ps = res["provision_summary"]
    assert res["status"] == "NOL_BENEFIT_POSITION"
    assert ps["taxable_income_usd"] == -510_000.0
    assert ps["nol_generated_usd"] == 510_000.0
    assert ps["current_tax_net_usd"] == 0.0
    assert ps["nol_dta_usd"] == 133_288.50
    assert ps["total_dtl_usd"] == 5_227.00
    assert ps["net_deferred_tax_expense_usd"] == -128_061.50
    assert ps["total_tax_provision_usd"] == -128_061.50
    # Positive tax benefit ETR on pre-tax loss: (-128,061.50) / (-500,000) = 25.61%
    assert ps["effective_tax_rate_pct"] == 25.61
    nol_alerts = [a for a in res["alerts"] if a["code"] == "NOL_LOSS_CARRYFORWARD"]
    assert len(nol_alerts) == 1
    assert nol_alerts[0]["severity"] == "HIGH"  # >= $500k NOL


def test_nol_loss_with_100pct_valuation_allowance() -> None:
    payload = _clean_payload(
        ptbi=-200_000.0,
        fed_rate=21.0,
        state_rate=5.0,
        valuation_allowance_pct=100.0,
    )
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    ps = res["provision_summary"]
    assert res["status"] == "NOL_BENEFIT_POSITION"
    assert ps["total_dta_usd"] == 0.0
    assert ps["valuation_allowance_usd"] == ps["gross_dta_usd"]
    assert ps["total_tax_provision_usd"] == 0.0
    assert ps["effective_tax_rate_pct"] == 0.0
    nol_alerts = [a for a in res["alerts"] if a["code"] == "NOL_LOSS_CARRYFORWARD"]
    assert nol_alerts[0]["severity"] == "HIGH"


def test_nol_loss_with_rd_credit_and_qsb_payroll_offset() -> None:
    payload = _clean_payload(
        ptbi=-300_000.0,
        fed_rate=21.0,
        state_rate=0.0,
        rd={
            "current_year_qre_usd": 200_000.0,
            "prior_3yr_qre_usd": [],
            "is_qualified_small_business": True,
            "qsb_payroll_offset_election_usd": 8_000.0,
        },
    )
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    rd = res["rd_credit_detail"]
    ps = res["provision_summary"]
    assert res["status"] == "NOL_BENEFIT_POSITION"
    assert rd["gross_credit_usd"] == 12_000.0
    assert rd["qsb_payroll_offset_applied_usd"] == 8_000.0
    assert rd["income_tax_credit_applied_current_usd"] == 0.0
    assert rd["income_tax_credit_carryforward_usd"] == 4_000.0
    assert ps["rd_credit_carryforward_dta_usd"] == 4_000.0
    assert ps["nol_dta_usd"] == 63_000.0
    assert ps["total_dta_usd"] == 67_000.0


def test_book_loss_with_positive_taxable_income_is_not_nol() -> None:
    payload = _clean_payload(
        ptbi=-100_000.0,
        fed_rate=21.0,
        state_rate=6.5,
        temp=[{"name": "ASC 606 Deferred Revenue", "amount_usd": 250_000.0}],
    )
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    ps = res["provision_summary"]
    assert ps["taxable_income_usd"] == 150_000.0
    assert ps["nol_generated_cents"] == 0
    assert ps["current_tax_net_usd"] == 39_202.50
    assert ps["total_dta_usd"] == 65_337.50
    assert ps["total_tax_provision_usd"] == -26_135.00
    assert res["status"] == "ESTIMATED_PAYMENT_DUE"
    assert not any(a["code"] == "NOL_LOSS_CARRYFORWARD" for a in res["alerts"])


def test_zero_pre_tax_book_income_no_division_by_zero() -> None:
    payload = _clean_payload(ptbi=0.0, fed_rate=21.0, state_rate=6.5)
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    assert res["status"] == "PROVISION_READY"
    assert res["provision_summary"]["effective_tax_rate_pct"] is None
    assert res["provision_summary"]["etr_vs_combined_bps"] is None
    assert res["etr_reconciliation"]["effective_tax_rate_pct"] is None
    assert res["journal_entries"] == []
    assert res["total_debits_cents"] == 0
    assert res["alerts"] == []
    assert all(q["status"] == "NOT_REQUIRED" for q in res["quarterly_schedule"])


def test_zero_federal_and_state_tax_rates() -> None:
    payload = _clean_payload(ptbi=250_000.0, fed_rate=0.0, state_rate=0.0)
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    assert res["provision_summary"]["total_tax_provision_cents"] == 0
    assert res["provision_summary"]["effective_tax_rate_pct"] == 0.0
    assert res["status"] == "PROVISION_READY"


# ---------------------------------------------------------------------------
# 6. IRC §6655 Quarterly Estimated Tax Safe Harbor & Hamilton Apportionment
# ---------------------------------------------------------------------------


def test_small_corp_uses_current_year_safe_harbor_when_lower_than_prior() -> None:
    payload = _clean_payload(
        ptbi=500_000.0,
        fed_rate=21.0,
        state_rate=0.0,  # Current tax = $105,000
        est={
            "prior_year_tax_liability_usd": 200_000.0,
            "payments_made_ytd_usd": [26_250.0, 26_250.0, 26_250.0, 0.0],
            "is_large_corp": False,
        },
    )
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    est = res["estimated_tax_summary"]
    assert est["safe_harbor_method"] == "CURRENT_YEAR_100PCT_SAFE_HARBOR"
    assert est["required_annual_safe_harbor_usd"] == 105_000.0
    assert est["q4_cash_due_usd"] == 26_250.0


def test_small_corp_with_zero_prior_year_tax_must_use_current_year() -> None:
    # IRC §6655(d)(1)(B): cannot use prior-year safe harbor when prior-year tax == $0
    payload = _clean_payload(
        ptbi=200_000.0,
        fed_rate=21.0,
        state_rate=0.0,
        est={"prior_year_tax_liability_usd": 0.0, "payments_made_ytd_usd": [0.0, 0.0, 0.0, 0.0]},
    )
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    est = res["estimated_tax_summary"]
    assert est["safe_harbor_method"] == "CURRENT_YEAR_100PCT_SAFE_HARBOR"
    assert est["required_annual_safe_harbor_usd"] == 42_000.0
    assert est["q4_cash_due_usd"] == 42_000.0


def test_large_corp_cannot_use_prior_year_safe_harbor() -> None:
    payload = demo_tax_provision_payload()
    payload["estimated_payments"]["is_large_corp"] = True
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    est = res["estimated_tax_summary"]
    assert est["is_large_corp"] is True
    assert est["safe_harbor_method"] == "LARGE_CORP_100PCT_CURRENT_YEAR"
    assert est["required_annual_safe_harbor_usd"] == 181_734.00
    assert est["q4_cash_due_usd"] == 61_734.00
    assert est["extension_true_up_due_usd"] == 0.0
    assert [q["required_usd"] for q in res["quarterly_schedule"]] == [
        45_433.50,
        45_433.50,
        45_433.50,
        45_433.50,
    ]
    assert all(q["status"] == "UNDERPAID" for q in res["quarterly_schedule"])


def test_demo_fully_paid_q4_switches_status_to_provision_ready() -> None:
    payload = demo_tax_provision_payload()
    payload["estimated_payments"]["payments_made_ytd_usd"] = [
        40_000.0,
        40_000.0,
        40_000.0,
        40_000.0,
    ]
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    assert res["status"] == "PROVISION_READY"
    assert res["estimated_tax_summary"]["q4_cash_due_usd"] == 0.0
    assert res["estimated_tax_summary"]["safe_harbor_met"] is True
    assert res["estimated_tax_summary"]["extension_true_up_due_usd"] == 21_734.00
    assert not any(a["code"] == "Q4_ESTIMATED_TAX_CASH_DUE" for a in res["alerts"])


def test_front_loaded_q1_prepayment_covers_all_quarters() -> None:
    payload = demo_tax_provision_payload()
    payload["estimated_payments"]["payments_made_ytd_usd"] = [160_000.0, 0.0, 0.0, 0.0]
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    assert res["status"] == "PROVISION_READY"
    assert res["estimated_tax_summary"]["q4_cash_due_cents"] == 0
    assert all(q["status"] == "PAID" for q in res["quarterly_schedule"])


def test_overpayment_above_current_tax_tracks_refund_and_zero_extension_due() -> None:
    payload = demo_tax_provision_payload()
    payload["estimated_payments"]["payments_made_ytd_usd"] = [
        50_000.0,
        50_000.0,
        50_000.0,
        50_000.0,
    ]
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    est = res["estimated_tax_summary"]
    assert res["status"] == "PROVISION_READY"
    assert est["q4_cash_due_usd"] == 0.0
    assert est["extension_true_up_due_usd"] == 0.0
    assert est["overpayment_refund_usd"] == 18_266.00


@pytest.mark.parametrize(
    ("total_cents", "expected_quarters"),
    [
        (0, [0, 0, 0, 0]),
        (1, [1, 0, 0, 0]),
        (2, [1, 1, 0, 0]),
        (3, [1, 1, 1, 0]),
        (10_001, [2501, 2500, 2500, 2500]),
        (10_002, [2501, 2501, 2500, 2500]),
        (10_003, [2501, 2501, 2501, 2500]),
    ],
)
def test_hamilton_quarterly_apportionment_exact_zero_drift(
    total_cents: int, expected_quarters: list[int]
) -> None:
    assert tp._apportion_hamilton(total_cents, [1, 1, 1, 1]) == expected_quarters
    # Also test through full compute_tax_provision via prior_year_tax_liability_cents
    payload = _clean_payload(
        ptbi=1_000_000.0,
        fed_rate=21.0,
        state_rate=0.0,
        est={"prior_year_tax_liability_cents": total_cents} if total_cents > 0 else None,
    )
    if total_cents > 0:
        res = compute_tax_provision(payload)
        _assert_all_5_invariants(res)
        assert [q["required_cents"] for q in res["quarterly_schedule"]] == expected_quarters


def test_below_irs_500_de_minimis_flag() -> None:
    small = compute_tax_provision(_clean_payload(ptbi=1_000.0, fed_rate=21.0, state_rate=0.0))
    larger = compute_tax_provision(_clean_payload(ptbi=5_000.0, fed_rate=21.0, state_rate=0.0))
    _assert_all_5_invariants(small)
    _assert_all_5_invariants(larger)
    assert small["estimated_tax_summary"]["below_irs_500_de_minimis"] is True
    assert larger["estimated_tax_summary"]["below_irs_500_de_minimis"] is False


# ---------------------------------------------------------------------------
# 7. Overrides, Immutability, Determinism, Order-Invariance & Fuzz Invariants
# ---------------------------------------------------------------------------


def test_parameter_overrides_shop_year_and_rates() -> None:
    res = compute_tax_provision(
        demo=True,
        shop_name="Apex SaaS Inc",
        tax_year=2027,
        federal_rate_pct=Decimal("25.00"),
        state_rate_pct=8.0,
    )
    _assert_all_5_invariants(res)
    assert res["shop_name"] == "Apex SaaS Inc"
    assert res["tax_year"] == 2027
    assert res["provision_summary"]["federal_statutory_rate_pct"] == 25.0
    assert res["provision_summary"]["blended_state_rate_pct"] == 8.0
    # Net state = 8.0 * (1 - 0.25) = 6.0; combined = 31.0
    assert res["provision_summary"]["net_state_rate_pct"] == 6.0
    assert res["provision_summary"]["combined_statutory_rate_pct"] == 31.0
    assert [q["due_date"] for q in res["quarterly_schedule"]] == [
        "2027-04-15",
        "2027-06-15",
        "2027-09-15",
        "2027-12-15",
    ]
    assert res["journal_entries"][0]["entry_date"] == "2027-12-31"


def test_payload_tax_year_preserved_unless_explicitly_overridden() -> None:
    payload = demo_tax_provision_payload()
    payload["tax_year"] = 2025
    r_keep = compute_tax_provision(payload)
    r_override = compute_tax_provision(payload, tax_year=2028)
    _assert_all_5_invariants(r_keep)
    _assert_all_5_invariants(r_override)
    assert r_keep["tax_year"] == 2025
    assert r_keep["quarterly_schedule"][0]["due_date"] == "2025-04-15"
    assert r_override["tax_year"] == 2028
    assert r_override["quarterly_schedule"][0]["due_date"] == "2028-04-15"


def test_strict_zero_input_mutation() -> None:
    payload = demo_tax_provision_payload()
    snapshot = copy.deepcopy(payload)
    res = compute_tax_provision(payload, shop_name="Mutate Check", federal_rate_pct=22.0, state_rate_pct=7.0)
    _assert_all_5_invariants(res)
    assert payload == snapshot


def test_determinism_across_repeated_invocations() -> None:
    r1 = compute_tax_provision(demo=True)
    r2 = compute_tax_provision(demo=True)
    assert r1["taxprov_merkle_root"] == r2["taxprov_merkle_root"]
    assert r1["provision_summary"] == r2["provision_summary"]
    assert r1["etr_reconciliation"] == r2["etr_reconciliation"]
    assert r1["quarterly_schedule"] == r2["quarterly_schedule"]
    assert r1["journal_entries"] == r2["journal_entries"]
    assert r1["rendered_markdown"] == r2["rendered_markdown"]


def test_merkle_root_order_invariant_under_difference_shuffling_with_and_without_ids() -> None:
    base_payload = demo_tax_provision_payload()
    base_root = compute_tax_provision(base_payload)["taxprov_merkle_root"]

    rng = random.Random(20261208)
    for _ in range(15):
        shuffled = copy.deepcopy(base_payload)
        rng.shuffle(shuffled["permanent_differences"])
        rng.shuffle(shuffled["temporary_differences"])
        res = compute_tax_provision(shuffled)
        _assert_all_5_invariants(res)
        assert res["taxprov_merkle_root"] == base_root

    # Also verify order-invariance when caller omits explicit `id` keys!
    no_id_base = copy.deepcopy(base_payload)
    for item in no_id_base["permanent_differences"]:
        item.pop("id", None)
    for item in no_id_base["temporary_differences"]:
        item.pop("id", None)
    no_id_root = compute_tax_provision(no_id_base)["taxprov_merkle_root"]

    for _ in range(10):
        shuffled = copy.deepcopy(no_id_base)
        rng.shuffle(shuffled["permanent_differences"])
        rng.shuffle(shuffled["temporary_differences"])
        res = compute_tax_provision(shuffled)
        _assert_all_5_invariants(res)
        assert res["taxprov_merkle_root"] == no_id_root


def test_merkle_root_tamper_sensitivity_one_cent_change() -> None:
    base = demo_tax_provision_payload()
    base_root = compute_tax_provision(base)["taxprov_merkle_root"]

    mutations: list[dict[str, Any]] = []
    # 1. +1c on PTBI
    m1 = copy.deepcopy(base)
    m1["pre_tax_book_income_usd"] = 850_000.01
    mutations.append(m1)
    # 2. +1c on permanent diff
    m2 = copy.deepcopy(base)
    m2["permanent_differences"][0]["amount_usd"] = 18_000.01
    mutations.append(m2)
    # 3. +1c on temporary diff
    m3 = copy.deepcopy(base)
    m3["temporary_differences"][0]["amount_usd"] = -120_000.01
    mutations.append(m3)
    # 4. +1c on QRE
    m4 = copy.deepcopy(base)
    m4["rd_credit"]["current_year_qre_usd"] = 420_000.01
    mutations.append(m4)
    # 5. +1c on Q1 payment
    m5 = copy.deepcopy(base)
    m5["estimated_payments"]["payments_made_ytd_usd"][0] = 40_000.01
    mutations.append(m5)
    # 6. +0.01% on state rate
    m6 = copy.deepcopy(base)
    m6["blended_state_rate_pct"] = 6.51
    mutations.append(m6)

    roots = {base_root}
    for m in mutations:
        r = compute_tax_provision(m)
        _assert_all_5_invariants(r)
        assert r["taxprov_merkle_root"] != base_root
        roots.add(r["taxprov_merkle_root"])
    assert len(roots) == len(mutations) + 1


def test_randomized_property_fuzz_40_scenarios_zero_cent_drift() -> None:
    """Property test: ALL 5 invariants hold with exact 0c drift across 40 diverse fractional scenarios."""
    rng = random.Random(424242)
    for i in range(40):
        ptbi_c = rng.randint(-150_000_000, 300_000_000)
        fed_rate = Decimal(rng.randint(0, 3500)) / Decimal(100)
        state_rate = Decimal(rng.randint(0, 1300)) / Decimal(100)

        perm = [
            {"name": f"Perm {i}-{j}", "amount_cents": rng.randint(-5_000_000, 8_000_000)}
            for j in range(rng.randint(0, 4))
        ]
        temp = [
            {"name": f"Temp {i}-{j}", "amount_cents": rng.randint(-20_000_000, 20_000_000)}
            for j in range(rng.randint(0, 5))
        ]
        prior_n = rng.choice([0, 2, 3])
        prior_qres = [rng.randint(0, 50_000_000) for _ in range(prior_n)]
        rd = {
            "current_year_qre_cents": rng.randint(0, 80_000_000),
            "prior_3yr_qre_cents": prior_qres,
            "is_qualified_small_business": rng.choice([True, False]),
            "qsb_payroll_offset_election_cents": rng.choice([0, rng.randint(0, 60_000_000)]),
        }
        est = {
            "prior_year_tax_liability_cents": rng.randint(0, 40_000_000),
            "payments_made_ytd_cents": [rng.randint(0, 12_000_000) for _ in range(4)],
            "is_large_corp": rng.choice([True, False]),
        }
        va_pct = rng.choice([None, 0.0, 25.0, 100.0])

        payload: dict[str, Any] = {
            "shop_name": f"FuzzCorp-{i}",
            "tax_year": rng.choice([2025, 2026, 2027]),
            "pre_tax_book_income_cents": ptbi_c,
            "federal_statutory_rate_pct": fed_rate,
            "blended_state_rate_pct": state_rate,
            "permanent_differences": perm,
            "temporary_differences": temp,
            "rd_credit": rd,
            "estimated_payments": est,
        }
        if va_pct is not None:
            payload["valuation_allowance_pct"] = va_pct

        res = compute_tax_provision(payload)
        _assert_all_5_invariants(res)


# ---------------------------------------------------------------------------
# 8. Strict Invalid Input Rejection
# ---------------------------------------------------------------------------


def test_invalid_missing_payload_when_demo_false() -> None:
    with pytest.raises(ValueError, match="tax_payload is required"):
        compute_tax_provision(None, demo=False)


@pytest.mark.parametrize("bad_payload", [[], "invalid", 123, True])
def test_invalid_payload_type(bad_payload: Any) -> None:
    with pytest.raises(ValueError, match="tax_payload must be a dict"):
        compute_tax_provision(bad_payload)


@pytest.mark.parametrize("bad_demo", [1, 0, "true", None])
def test_invalid_demo_flag_type(bad_demo: Any) -> None:
    with pytest.raises(ValueError, match="demo must be a boolean"):
        compute_tax_provision(demo=bad_demo)


@pytest.mark.parametrize("bad_year", [True, 2026.5, 1899, 3000, "2026a", float("nan")])
def test_invalid_tax_year(bad_year: Any) -> None:
    with pytest.raises(ValueError, match="tax_year"):
        compute_tax_provision(demo=True, tax_year=bad_year)


@pytest.mark.parametrize("bad_rate", [-0.01, 100.01, float("nan"), float("inf"), True, "abc"])
def test_invalid_federal_and_state_rates(bad_rate: Any) -> None:
    with pytest.raises(ValueError, match="federal_rate_pct"):
        compute_tax_provision(demo=True, federal_rate_pct=bad_rate)
    with pytest.raises(ValueError, match="state_rate_pct"):
        compute_tax_provision(demo=True, state_rate_pct=bad_rate)


@pytest.mark.parametrize("bad_ptbi", [None, True, float("nan"), float("inf"), float("-inf"), "bad"])
def test_invalid_pre_tax_book_income(bad_ptbi: Any) -> None:
    payload = _clean_payload()
    payload["pre_tax_book_income_usd"] = bad_ptbi
    with pytest.raises(ValueError):
        compute_tax_provision(payload)


def test_invalid_m1_differences_shapes_and_values() -> None:
    # Non-list permanent_differences
    with pytest.raises(ValueError, match="permanent_differences must be a list"):
        compute_tax_provision(_clean_payload(perm={"name": "x"}))  # type: ignore[arg-type]
    # Non-dict item
    with pytest.raises(ValueError, match="must be a dict"):
        compute_tax_provision(_clean_payload(perm=["bad"]))  # type: ignore[list-item]
    # Empty name
    with pytest.raises(ValueError, match="name is required"):
        compute_tax_provision(_clean_payload(temp=[{"name": "   ", "amount_usd": 100.0}]))
    # Missing amount
    with pytest.raises(ValueError, match="missing required monetary field"):
        compute_tax_provision(_clean_payload(perm=[{"name": "Meals"}]))
    # NaN amount
    with pytest.raises(ValueError, match="must be finite"):
        compute_tax_provision(_clean_payload(temp=[{"name": "MACRS", "amount_usd": float("nan")}]))


def test_invalid_rd_credit_inputs() -> None:
    with pytest.raises(ValueError, match="rd_credit must be a dict"):
        compute_tax_provision(_clean_payload(rd=[]))  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="must be >= 0"):
        compute_tax_provision(_clean_payload(rd={"current_year_qre_usd": -1.0}))
    with pytest.raises(ValueError, match="at most 3"):
        compute_tax_provision(
            _clean_payload(rd={"current_year_qre_usd": 100.0, "prior_3yr_qre_usd": [1, 2, 3, 4]})
        )
    with pytest.raises(ValueError, match="must be >= 0"):
        compute_tax_provision(
            _clean_payload(rd={"current_year_qre_usd": 100.0, "prior_3yr_qre_usd": [1, -5, 3]})
        )
    with pytest.raises(ValueError, match="must be a boolean"):
        compute_tax_provision(
            _clean_payload(rd={"current_year_qre_usd": 100.0, "is_qualified_small_business": "yes"})
        )
    with pytest.raises(ValueError, match="must be >= 0"):
        compute_tax_provision(
            _clean_payload(
                rd={"current_year_qre_usd": 100.0, "qsb_payroll_offset_election_usd": -10.0}
            )
        )


def test_invalid_estimated_payments_inputs() -> None:
    with pytest.raises(ValueError, match="estimated_payments must be a dict"):
        compute_tax_provision(_clean_payload(est="bad"))  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="must be >= 0"):
        compute_tax_provision(_clean_payload(est={"prior_year_tax_liability_usd": -100.0}))
    with pytest.raises(ValueError, match="exactly 4"):
        compute_tax_provision(_clean_payload(est={"payments_made_ytd_usd": [10.0, 10.0, 10.0]}))
    with pytest.raises(ValueError, match="must be >= 0"):
        compute_tax_provision(
            _clean_payload(est={"payments_made_ytd_usd": [10.0, -1.0, 10.0, 0.0]})
        )
    with pytest.raises(ValueError, match="must be a boolean"):
        compute_tax_provision(_clean_payload(est={"is_large_corp": 1}))


def test_invalid_valuation_allowance_inputs() -> None:
    with pytest.raises(ValueError, match="valuation_allowance_pct"):
        compute_tax_provision(_clean_payload(valuation_allowance_pct=-5.0))
    with pytest.raises(ValueError, match="valuation_allowance_pct"):
        compute_tax_provision(_clean_payload(valuation_allowance_pct=105.0))
    with pytest.raises(ValueError, match="must be >= 0"):
        compute_tax_provision(_clean_payload(valuation_allowance_usd=-1.0))


# ---------------------------------------------------------------------------
# 9. Alerts Threshold Calibration & Pipe-Safe Markdown Rendering
# ---------------------------------------------------------------------------


def test_etr_variance_alert_thresholds_absent_medium_high() -> None:
    # < 200 bps variance -> NO ETR_VARIANCE_MATERIAL alert
    r_none = compute_tax_provision(
        _clean_payload(ptbi=500_000.0, fed_rate=21.0, state_rate=0.0, perm=[{"name": "Small", "amount_usd": 10_000.0}])
    )
    # ~210-499 bps variance -> MEDIUM
    r_med = compute_tax_provision(
        _clean_payload(ptbi=500_000.0, fed_rate=21.0, state_rate=0.0, perm=[{"name": "Med", "amount_usd": 75_000.0}])
    )
    # >= 500 bps variance -> HIGH
    r_high = compute_tax_provision(
        _clean_payload(ptbi=500_000.0, fed_rate=21.0, state_rate=0.0, perm=[{"name": "Big", "amount_usd": 150_000.0}])
    )
    assert not any(a["code"] == "ETR_VARIANCE_MATERIAL" for a in r_none["alerts"])
    assert [a["severity"] for a in r_med["alerts"] if a["code"] == "ETR_VARIANCE_MATERIAL"] == ["MEDIUM"]
    assert [a["severity"] for a in r_high["alerts"] if a["code"] == "ETR_VARIANCE_MATERIAL"] == ["HIGH"]


def test_markdown_contains_all_7_sections_and_golden_values() -> None:
    res = compute_tax_provision(demo=True)
    md = res["rendered_markdown"]
    assert md == format_tax_provision_markdown(res)
    for heading in (
        "## Omni-One ASC 740 Corporate Tax Provision",
        "### 1. Schedule M-1 Book-to-Tax Bridge",
        "### 2. ASC 740 Effective Tax Rate (ETR) Reconciliation Bridge",
        "### 3. IRC §41 Federal R&D Tax Credit",
        "### 4. IRC §6655 Quarterly Estimated Tax Safe-Harbor Schedule",
        "### 5. Balanced CPA ASC 740 Tax Provision Journal Entry",
        "### 6. ASC 740 Tax Alerts & Compliance Disclosures",
        "### 7. Cryptographic Integrity Anchor",
    ):
        assert heading in md
    for snippet in (
        "$850,000.00",
        "$840,000.00",
        "$181,734.00",
        "$37,800.00",
        "$24,828.25",
        "$31,362.00",
        "$6,533.75",
        "$188,267.75",
        "22.15%",
        "$160,000.00",
        "$40,000.00",
        "$213,096.00",
        res["taxprov_merkle_root"],
        "PASS (`0c`)",
    ):
        assert snippet in md


def test_markdown_pipe_and_newline_escaping_preserves_gfm_tables() -> None:
    payload = demo_tax_provision_payload()
    payload["shop_name"] = "Pipe | Shop\nMultiline"
    payload["permanent_differences"][0]["name"] = "Meals | Client\nEntertainment"
    payload["temporary_differences"][0]["name"] = "MACRS | Bonus\r\nDepr"
    res = compute_tax_provision(payload)
    _assert_all_5_invariants(res)
    md = res["rendered_markdown"]

    assert "Pipe \\| Shop Multiline" in md
    assert "Meals \\| Client Entertainment" in md
    assert "MACRS \\| Bonus Depr" in md

    # Every Markdown table block must have consistent unescaped pipe column counts
    table_blocks: list[list[str]] = []
    current: list[str] = []
    for line in md.splitlines():
        if line.startswith("|") and line.endswith("|"):
            current.append(line)
        else:
            if current:
                table_blocks.append(current)
                current = []
    if current:
        table_blocks.append(current)
    assert len(table_blocks) >= 6

    for block in table_blocks:
        col_counts = [len(re.findall(r"(?<!\\)\|", row)) for row in block]
        assert len(set(col_counts)) == 1, f"Inconsistent table columns in block: {block}"


def test_markdown_graceful_on_empty_or_minimal_dict() -> None:
    md_empty = format_tax_provision_markdown({})
    assert "## Omni-One ASC 740 Corporate Tax Provision" in md_empty
    assert "No quarterly estimated tax schedule generated." in md_empty
    assert "No tax provision journal entries required" in md_empty

    md_partial = format_tax_provision_markdown(
        {
            "shop_name": "Evil | Co",
            "tax_year": "2026 | X",
            "status": "PROVISION_READY",
            "provision_summary": {"pre_tax_book_income_usd": 100.0},
        }
    )
    assert "Evil \\| Co" in md_partial
    assert "2026 \\| X" in md_partial
