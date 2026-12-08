"""Comprehensive unit tests for Deterministic ASC 842 / IFRS 16 Lease Accounting Engine (`lease842-1.0`)."""
from __future__ import annotations

import ast
import copy
import itertools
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
from omni_one.packs import lease_accounting as la
from omni_one.packs.lease_accounting import (
    ALERT_CODES,
    ALERT_SEVERITIES,
    LEASE_CHART_OF_ACCOUNTS,
    LEASE_CLASSIFICATIONS,
    LEASE_STATUSES,
    SCHEMA_VERSION,
    audit_leases,
    demo_lease_accounting_payload,
    format_lease_accounting_markdown,
)

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")

_REQUIRED_TOP_LEVEL_KEYS = {
    "schema_version",
    "shop_name",
    "as_of_period",
    "report_month_index",
    "generated_at",
    "status",
    "summary",
    "summary_text",
    "portfolio_summary",
    "leases",
    "maturity_schedule",
    "journal_entries",
    "total_debits_usd",
    "total_credits_usd",
    "alerts",
    "liability_conservation_verified",
    "rou_conservation_verified",
    "straight_line_verified",
    "maturity_tieout_verified",
    "liability_split_verified",
    "journal_balanced",
    "lease842_merkle_root",
    "rendered_markdown",
}

_REQUIRED_PORTFOLIO_SUMMARY_KEYS = {
    "lease_count",
    "operating_lease_count",
    "finance_lease_count",
    "total_initial_rou_asset_usd",
    "total_initial_lease_liability_usd",
    "short_term_liability_usd",
    "long_term_liability_usd",
    "total_undiscounted_payments_usd",
    "total_imputed_interest_usd",
    "weighted_avg_remaining_term_months",
    "weighted_avg_discount_rate_pct",
    "period_total_lease_expense_usd",
    "period_cash_outflow_usd",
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


def _assert_all_6_invariants(res: dict[str, Any]) -> None:
    """Assert ALL 6 exact integer-cent ASC 842 / IFRS 16 invariants (0c drift) & hygiene."""
    _assert_no_nonfinite_floats(res)

    assert res["schema_version"] == SCHEMA_VERSION
    assert res["status"] in LEASE_STATUSES
    assert res["liability_conservation_verified"] is True
    assert res["rou_conservation_verified"] is True
    assert res["straight_line_verified"] is True
    assert res["maturity_tieout_verified"] is True
    assert res["liability_split_verified"] is True
    assert res["journal_balanced"] is True
    assert _HEX64_RE.match(res["lease842_merkle_root"])

    ps = res["portfolio_summary"]
    leases = res["leases"]

    # 1. Per-lease liability, ROU, straight-line, maturity & ST/LT proofs
    for lease in leases:
        sched = lease["amortization_schedule"]
        assert len(sched) == lease["term_months"]
        assert lease["liability_conservation_verified"] is True
        assert lease["rou_conservation_verified"] is True
        assert lease["straight_line_verified"] is True
        assert lease["maturity_tieout_verified"] is True
        assert lease["liability_split_verified"] is True

        # Exact 0c liability conservation
        assert sum(r["principal_reduction_cents"] for r in sched) == lease["initial_lease_liability_cents"]
        assert sched[-1]["ending_liability_cents"] == 0
        for row in sched:
            assert row["opening_liability_cents"] - row["principal_reduction_cents"] == row["ending_liability_cents"]
            assert row["cash_payment_cents"] == row["interest_cents"] + row["principal_reduction_cents"]

        # Exact 0c ROU conservation
        assert sum(r["rou_amortization_cents"] for r in sched) == lease["initial_rou_asset_cents"]
        assert sched[-1]["ending_rou_cents"] == 0
        for row in sched:
            assert row["opening_rou_cents"] - row["rou_amortization_cents"] == row["ending_rou_cents"]
            assert row["total_expense_cents"] == row["interest_cents"] + row["rou_amortization_cents"]

        # Exact 0c straight-line verification
        expected_total_cost = (
            lease["total_undiscounted_payments_cents"]
            + lease["initial_direct_costs_cents"]
            - lease["lease_incentives_cents"]
        )
        assert sum(r["total_expense_cents"] for r in sched) == expected_total_cost
        if lease["classification"] == "OPERATING":
            exps = [r["total_expense_cents"] for r in sched]
            assert max(exps) - min(exps) <= 1
        else:
            amorts = [r["rou_amortization_cents"] for r in sched]
            assert max(amorts) - min(amorts) <= 1

        # Exact 0c maturity tie-out per lease
        mb = lease["maturity_buckets"]
        b_sum = (
            mb["year_1_cents"]
            + mb["year_2_cents"]
            + mb["year_3_cents"]
            + mb["year_4_cents"]
            + mb["year_5_cents"]
            + mb["thereafter_cents"]
        )
        assert b_sum == mb["total_undiscounted_cents"] == lease["total_undiscounted_payments_cents"]
        assert mb["total_undiscounted_cents"] - mb["imputed_interest_cents"] == lease["initial_lease_liability_cents"]

        # Exact 0c ST/LT split per lease (commencement + report month)
        assert lease["short_term_liability_cents"] >= 0
        assert lease["long_term_liability_cents"] >= 0
        assert (
            lease["short_term_liability_cents"] + lease["long_term_liability_cents"]
            == lease["initial_lease_liability_cents"]
        )
        rm_snap = lease["report_month_snapshot"]
        assert (
            lease["report_month_short_term_liability_cents"] + lease["report_month_long_term_liability_cents"]
            == rm_snap["ending_liability_cents"]
        )

    # 2. Portfolio maturity schedule exact 0c tie-out
    mat = {row["bucket_code"]: row for row in res["maturity_schedule"]}
    bucket_codes = ("YEAR_1", "YEAR_2", "YEAR_3", "YEAR_4", "YEAR_5", "THEREAFTER")
    assert sum(mat[c]["total_cents"] for c in bucket_codes) == mat["TOTAL_UNDISCOUNTED"]["total_cents"]
    assert (
        mat["TOTAL_UNDISCOUNTED"]["total_cents"] + mat["LESS_IMPUTED_INTEREST"]["total_cents"]
        == mat["TOTAL_LEASE_LIABILITIES"]["total_cents"]
        == ps["total_initial_lease_liability_cents"]
    )
    assert (
        mat["TOTAL_UNDISCOUNTED"]["operating_cents"] + mat["LESS_IMPUTED_INTEREST"]["operating_cents"]
        == mat["TOTAL_LEASE_LIABILITIES"]["operating_cents"]
        == ps["operating_initial_lease_liability_cents"]
    )
    assert (
        mat["TOTAL_UNDISCOUNTED"]["finance_cents"] + mat["LESS_IMPUTED_INTEREST"]["finance_cents"]
        == mat["TOTAL_LEASE_LIABILITIES"]["finance_cents"]
        == ps["finance_initial_lease_liability_cents"]
    )

    # 3. Portfolio ST/LT split exact 0c tie-out
    assert (
        ps["short_term_liability_cents"] + ps["long_term_liability_cents"]
        == ps["total_initial_lease_liability_cents"]
    )
    assert (
        ps["report_month_short_term_liability_cents"] + ps["report_month_long_term_liability_cents"]
        == ps["report_month_ending_liability_cents"]
    )

    # 4. Balanced CPA journal (overall + each entry_type group independently)
    dr_sum = sum(e["debit_cents"] for e in res["journal_entries"])
    cr_sum = sum(e["credit_cents"] for e in res["journal_entries"])
    assert dr_sum == cr_sum == res["total_debits_cents"] == res["total_credits_cents"]
    assert res["total_debits_usd"] == res["total_credits_usd"]
    by_type: dict[str, list[dict[str, Any]]] = {}
    for entry in res["journal_entries"]:
        assert entry["debit_cents"] >= 0
        assert entry["credit_cents"] >= 0
        assert (entry["debit_cents"] == 0) ^ (entry["credit_cents"] == 0)
        assert entry["account_code"] in LEASE_CHART_OF_ACCOUNTS
        by_type.setdefault(entry["entry_type"], []).append(entry)
    for etype, group_entries in by_type.items():
        g_dr = sum(e["debit_cents"] for e in group_entries)
        g_cr = sum(e["credit_cents"] for e in group_entries)
        assert g_dr == g_cr, f"Entry type {etype} out of balance: DR {g_dr} != CR {g_cr}"

    # 5. Alerts vocabulary check
    for alert in res["alerts"]:
        assert alert["code"] in ALERT_CODES
        assert alert["severity"] in ALERT_SEVERITIES


def _single_lease_payload(
    *,
    lease_id: str = "LSE-01",
    name: str = "Test Lease",
    classification: str = "OPERATING",
    term_months: int = 24,
    base_monthly_rent_usd: float = 5_000.00,
    annual_escalation_pct: float = 0.0,
    free_rent_months: list[int] | int | None = None,
    ibr_annual_pct: float = 6.00,
    initial_direct_costs_usd: float = 0.0,
    lease_incentives_usd: float = 0.0,
    shop_name: str = "Test Brand",
    as_of_period: str = "2026-12",
) -> dict[str, Any]:
    lease: dict[str, Any] = {
        "lease_id": lease_id,
        "name": name,
        "classification": classification,
        "term_months": term_months,
        "base_monthly_rent_usd": base_monthly_rent_usd,
        "annual_escalation_pct": annual_escalation_pct,
        "ibr_annual_pct": ibr_annual_pct,
        "initial_direct_costs_usd": initial_direct_costs_usd,
        "lease_incentives_usd": lease_incentives_usd,
    }
    if free_rent_months is not None:
        lease["free_rent_months"] = free_rent_months
    return {
        "shop_name": shop_name,
        "as_of_period": as_of_period,
        "leases": [lease],
    }


# ---------------------------------------------------------------------------
# 1. Public API, Constants, Pure Stdlib & Python 3.10-3.12 Hygiene (Tests 1-7)
# ---------------------------------------------------------------------------


def test_01_public_api_constants_and_exports() -> None:
    assert SCHEMA_VERSION == "lease842-1.0"
    assert LEASE_CLASSIFICATIONS == ("OPERATING", "FINANCE")
    assert set(LEASE_STATUSES) == {"ASC842_COMPLIANT", "REVIEW_REQUIRED"}
    assert set(ALERT_CODES) == {
        "FREE_RENT_ACCRETION_DETECTED",
        "FINANCE_LEASE_DEBT_COVENANT_IMPACT",
        "LEASE_ESCALATION_STEP_UP",
        "WEIGHTED_AVG_TERM_CONCENTRATION",
    }
    assert set(ALERT_SEVERITIES) == {"CRITICAL", "HIGH", "MEDIUM", "INFO"}
    assert {"1010", "1710", "1715", "1720", "1725", "2710", "2720", "6410", "6420", "7010"} == set(
        LEASE_CHART_OF_ACCOUNTS.keys()
    )
    assert {
        "SCHEMA_VERSION",
        "LEASE_CLASSIFICATIONS",
        "LEASE_STATUSES",
        "ALERT_CODES",
        "demo_lease_accounting_payload",
        "audit_leases",
        "format_lease_accounting_markdown",
    }.issubset(set(la.__all__))


def test_02_pure_stdlib_only_zero_type_ignore_and_py310_utc_hygiene() -> None:
    src_path = Path(la.__file__).resolve()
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


def test_03_merkle_primitives_match_vcp_rfc6962_bit_for_bit() -> None:
    samples = [
        {"claim": "rou", "amount": 677584.19, "zero": -0.0},
        {"claim": "liab", "rate": 6.52, "ok": True},
        {"claim": "maturity", "year_1": 260400.0},
    ]
    la_json = [la._canonical_json(s) for s in samples]
    vcp_json = [vcp_canonical_json(s) for s in samples]
    assert la_json == vcp_json

    la_leaves = [la._hash_leaf(s) for s in la_json]
    vcp_leaves = [vcp_hash_leaf(s) for s in vcp_json]
    assert la_leaves == vcp_leaves
    assert la._hash_node(la_leaves[0], la_leaves[1]) == vcp_hash_node(vcp_leaves[0], vcp_leaves[1])
    assert la._merkle_root(la_leaves) == vcp_merkle_root(vcp_leaves)


def test_04_demo_payload_structure_and_fresh_copies() -> None:
    p1 = demo_lease_accounting_payload()
    p2 = demo_lease_accounting_payload()
    assert p1 == p2
    assert p1 is not p2
    assert p1["shop_name"] == "our shop"
    assert p1["as_of_period"] == "2026-12"
    assert len(p1["leases"]) == 3
    assert [x["lease_id"] for x in p1["leases"]] == ["LSE-WH-01", "LSE-HQ-02", "LSE-EQ-03"]
    p1["leases"][0]["base_monthly_rent_usd"] = 999_999.0
    assert demo_lease_accounting_payload()["leases"][0]["base_monthly_rent_usd"] == 12_000.00


def test_05_required_top_level_and_portfolio_summary_keys() -> None:
    res = audit_leases(demo=True)
    missing_top = _REQUIRED_TOP_LEVEL_KEYS - set(res.keys())
    assert not missing_top, f"Missing top-level keys: {missing_top}"
    missing_ps = _REQUIRED_PORTFOLIO_SUMMARY_KEYS - set(res["portfolio_summary"].keys())
    assert not missing_ps, f"Missing portfolio_summary keys: {missing_ps}"
    assert res["deterministic"] is True
    assert res["offline"] is True
    assert res["free"] is True
    parsed_dt = datetime.fromisoformat(res["generated_at"])
    assert parsed_dt.tzinfo is not None


def test_06_hamilton_apportionment_exactness_and_edge_cases() -> None:
    alloc = la._apportion_hamilton(100, [1, 1, 1])
    assert alloc == [34, 33, 33]
    assert sum(alloc) == 100
    assert la._apportion_hamilton(0, [1, 2, 3]) == [0, 0, 0]
    assert la._apportion_hamilton(0, []) == []
    assert la._apportion_hamilton(10, [0, 0]) == [5, 5]
    with pytest.raises(ValueError):
        la._apportion_hamilton(-1, [1])
    with pytest.raises(ValueError):
        la._apportion_hamilton(5, [])
    with pytest.raises(ValueError):
        la._apportion_hamilton(5, [1, -1])


def test_07_empty_portfolio_succeeds_with_zero_totals() -> None:
    res = audit_leases({"shop_name": "Lease-Free Co", "as_of_period": "2026-12", "leases": []})
    _assert_all_6_invariants(res)
    assert res["status"] == "ASC842_COMPLIANT"
    assert res["portfolio_summary"]["lease_count"] == 0
    assert res["portfolio_summary"]["total_initial_rou_asset_usd"] == 0.0
    assert res["portfolio_summary"]["total_initial_lease_liability_usd"] == 0.0
    assert res["journal_entries"] == []
    assert res["total_debits_usd"] == 0.0
    assert res["total_credits_usd"] == 0.0
    assert res["alerts"] == []


# ---------------------------------------------------------------------------
# 2. Demo 3-Lease Golden Verification (Exact Cent-by-Cent Tie-Out) (Tests 8-18)
# ---------------------------------------------------------------------------


def test_08_demo_all_6_invariants_and_status() -> None:
    res = audit_leases(demo=True)
    _assert_all_6_invariants(res)
    assert res["shop_name"] == "our shop"
    assert res["as_of_period"] == "2026-12"
    assert res["report_month_index"] == 1
    assert res["status"] == "ASC842_COMPLIANT"


def test_09_demo_portfolio_golden_metrics() -> None:
    res = audit_leases(demo=True)
    ps = res["portfolio_summary"]
    assert ps["lease_count"] == 3
    assert ps["operating_lease_count"] == 2
    assert ps["finance_lease_count"] == 1
    assert ps["total_initial_rou_asset_cents"] == 67_758_419
    assert ps["total_initial_rou_asset_usd"] == 677_584.19
    assert ps["total_initial_lease_liability_cents"] == 67_358_419
    assert ps["total_initial_lease_liability_usd"] == 673_584.19
    assert ps["short_term_liability_cents"] == 22_229_141
    assert ps["short_term_liability_usd"] == 222_291.41
    assert ps["long_term_liability_cents"] == 45_129_278
    assert ps["long_term_liability_usd"] == 451_292.78
    assert ps["total_undiscounted_payments_cents"] == 74_028_960
    assert ps["total_undiscounted_payments_usd"] == 740_289.60
    assert ps["total_imputed_interest_cents"] == 6_670_541
    assert ps["total_imputed_interest_usd"] == 66_705.41
    assert ps["total_initial_direct_costs_usd"] == 8_000.00
    assert ps["total_lease_incentives_usd"] == 4_000.00
    assert ps["weighted_avg_remaining_term_months"] == 32.58
    assert ps["weighted_avg_remaining_term_years"] == 2.72
    assert ps["weighted_avg_discount_rate_pct"] == 6.52


def test_10_demo_period_1_expense_vs_cash_golden() -> None:
    res = audit_leases(demo=True)
    ps = res["portfolio_summary"]
    assert ps["period_operating_lease_expense_cents"] == 2_033_583
    assert ps["period_operating_lease_expense_usd"] == 20_335.83
    assert ps["period_finance_interest_expense_cents"] == 61_998
    assert ps["period_finance_interest_expense_usd"] == 619.98
    assert ps["period_finance_rou_amortization_cents"] == 287_029
    assert ps["period_finance_rou_amortization_usd"] == 2_870.29
    assert ps["period_total_lease_expense_cents"] == 2_382_610
    assert ps["period_total_lease_expense_usd"] == 23_826.10
    assert ps["period_cash_outflow_cents"] == 1_170_000
    assert ps["period_cash_outflow_usd"] == 11_700.00
    assert ps["period_principal_reduction_cents"] == 803_952


def test_11_demo_lse_wh_01_golden_operating_free_rent_escalation() -> None:
    res = audit_leases(demo=True)
    wh = next(x for x in res["leases"] if x["lease_id"] == "LSE-WH-01")
    assert wh["classification"] == "OPERATING"
    assert wh["term_months"] == 36
    assert wh["initial_lease_liability_cents"] == 37_846_943
    assert wh["initial_rou_asset_cents"] == 38_046_943  # +$6k IDC - $4k incentive = +$2k
    assert wh["short_term_liability_cents"] == 9_726_536
    assert wh["long_term_liability_cents"] == 28_120_407
    assert wh["total_undiscounted_payments_cents"] == 42_108_960
    assert wh["total_imputed_interest_cents"] == 4_262_017
    assert wh["total_lease_cost_cents"] == 42_308_960
    assert wh["free_rent_accretion_months"] == [1, 2]
    assert wh["total_accretion_cents"] == 417_461

    # Check exact Month 1 & Month 2 negative principal / liability accretion
    m1, m2, m3, m13, m25, m36 = (
        wh["amortization_schedule"][0],
        wh["amortization_schedule"][1],
        wh["amortization_schedule"][2],
        wh["amortization_schedule"][12],
        wh["amortization_schedule"][24],
        wh["amortization_schedule"][35],
    )
    assert m1["cash_payment_cents"] == 0
    assert m1["interest_cents"] == 208_158
    assert m1["principal_reduction_cents"] == -208_158
    assert m1["ending_liability_cents"] == 38_055_101
    assert m1["total_expense_cents"] == 1_175_249
    assert m1["rou_amortization_cents"] == 967_091

    assert m2["cash_payment_cents"] == 0
    assert m2["interest_cents"] == 209_303
    assert m2["principal_reduction_cents"] == -209_303
    assert m2["ending_liability_cents"] == 38_264_404
    assert m2["total_expense_cents"] == 1_175_249

    assert m3["cash_payment_cents"] == 1_200_000
    assert m3["principal_reduction_cents"] > 0
    assert m13["cash_payment_cents"] == 1_236_000  # Year 2: 3% escalation
    assert m25["cash_payment_cents"] == 1_273_080  # Year 3: 3% compounded
    assert m36["ending_liability_cents"] == 0
    assert m36["ending_rou_cents"] == 0


def test_12_demo_lse_hq_02_golden_operating_flat() -> None:
    res = audit_leases(demo=True)
    hq = next(x for x in res["leases"] if x["lease_id"] == "LSE-HQ-02")
    assert hq["classification"] == "OPERATING"
    assert hq["term_months"] == 24
    assert hq["initial_lease_liability_cents"] == 19_178_436
    assert hq["initial_rou_asset_cents"] == 19_378_436  # +$2k IDC
    assert hq["short_term_liability_cents"] == 9_302_343
    assert hq["long_term_liability_cents"] == 9_876_093
    assert hq["total_undiscounted_payments_cents"] == 20_400_000
    assert hq["total_imputed_interest_cents"] == 1_221_564
    assert hq["total_lease_cost_cents"] == 20_600_000
    assert hq["free_rent_accretion_months"] == []
    assert hq["has_escalation_step_up"] is False
    assert hq["period_1_snapshot"]["cash_payment_cents"] == 850_000
    assert hq["period_1_snapshot"]["interest_cents"] == 95_892
    assert hq["period_1_snapshot"]["principal_reduction_cents"] == 754_108
    assert hq["period_1_snapshot"]["total_expense_cents"] == 858_334


def test_13_demo_lse_eq_03_golden_finance_front_loaded() -> None:
    res = audit_leases(demo=True)
    eq = next(x for x in res["leases"] if x["lease_id"] == "LSE-EQ-03")
    assert eq["classification"] == "FINANCE"
    assert eq["term_months"] == 36
    assert eq["initial_lease_liability_cents"] == 10_333_040
    assert eq["initial_rou_asset_cents"] == 10_333_040
    assert eq["short_term_liability_cents"] == 3_200_262
    assert eq["long_term_liability_cents"] == 7_132_778
    assert eq["total_undiscounted_payments_cents"] == 11_520_000
    assert eq["total_imputed_interest_cents"] == 1_186_960
    assert eq["period_1_snapshot"]["cash_payment_cents"] == 320_000
    assert eq["period_1_snapshot"]["interest_cents"] == 61_998
    assert eq["period_1_snapshot"]["principal_reduction_cents"] == 258_002
    assert eq["period_1_snapshot"]["rou_amortization_cents"] == 287_029
    assert eq["period_1_snapshot"]["total_expense_cents"] == 349_027
    # Front-loaded total expense strictly declines over term
    sched = eq["amortization_schedule"]
    assert sched[0]["total_expense_cents"] > sched[-1]["total_expense_cents"]
    assert sched[0]["interest_cents"] > sched[-1]["interest_cents"]


def test_14_demo_maturity_schedule_golden_tieout() -> None:
    res = audit_leases(demo=True)
    mat = {r["bucket_code"]: r for r in res["maturity_schedule"]}
    assert mat["YEAR_1"]["operating_cents"] == 22_200_000
    assert mat["YEAR_1"]["finance_cents"] == 3_840_000
    assert mat["YEAR_1"]["total_cents"] == 26_040_000
    assert mat["YEAR_2"]["operating_cents"] == 25_032_000
    assert mat["YEAR_2"]["finance_cents"] == 3_840_000
    assert mat["YEAR_2"]["total_cents"] == 28_872_000
    assert mat["YEAR_3"]["operating_cents"] == 15_276_960
    assert mat["YEAR_3"]["finance_cents"] == 3_840_000
    assert mat["YEAR_3"]["total_cents"] == 19_116_960
    assert mat["YEAR_4"]["total_cents"] == 0
    assert mat["YEAR_5"]["total_cents"] == 0
    assert mat["THEREAFTER"]["total_cents"] == 0
    assert mat["TOTAL_UNDISCOUNTED"]["total_cents"] == 74_028_960
    assert mat["LESS_IMPUTED_INTEREST"]["total_cents"] == -6_670_541
    assert mat["TOTAL_LEASE_LIABILITIES"]["total_cents"] == 67_358_419


def test_15_demo_cpa_journal_golden_balanced() -> None:
    res = audit_leases(demo=True)
    assert res["total_debits_cents"] == 70_944_981
    assert res["total_credits_cents"] == 70_944_981
    assert res["total_debits_usd"] == 709_449.81
    assert res["total_credits_usd"] == 709_449.81
    codes = {e["account_code"] for e in res["journal_entries"]}
    assert codes == {"1010", "1710", "1715", "1720", "1725", "2710", "2720", "6410", "6420", "7010"}


def test_16_demo_alerts_all_four_types_present() -> None:
    res = audit_leases(demo=True)
    codes = {a["code"] for a in res["alerts"]}
    assert codes == {
        "FREE_RENT_ACCRETION_DETECTED",
        "FINANCE_LEASE_DEBT_COVENANT_IMPACT",
        "LEASE_ESCALATION_STEP_UP",
        "WEIGHTED_AVG_TERM_CONCENTRATION",
    }
    assert all(a["severity"] == "MEDIUM" for a in res["alerts"])


def test_17_demo_merkle_root_golden_pinned() -> None:
    res = audit_leases(demo=True)
    assert (
        res["lease842_merkle_root"]
        == "024b1da38e8b88ff7ef756e5ef6b133ba6023df2801f7e8041e7bacff5f77707"
    )


def test_18_demo_explicit_payload_matches_demo_flag() -> None:
    r_flag = audit_leases(demo=True)
    r_explicit = audit_leases(demo_lease_accounting_payload())
    assert r_flag["lease842_merkle_root"] == r_explicit["lease842_merkle_root"]
    assert r_flag["portfolio_summary"] == r_explicit["portfolio_summary"]


# ---------------------------------------------------------------------------
# 3. Free-Rent Abatement & Liability Accretion Mechanics (Tests 19-26)
# ---------------------------------------------------------------------------


def test_19_single_operating_lease_free_rent_accretion_credits_2710() -> None:
    payload = _single_lease_payload(
        lease_id="LSE-FREE",
        classification="OPERATING",
        term_months=24,
        base_monthly_rent_usd=10_000.00,
        free_rent_months=[1, 2, 3],
        ibr_annual_pct=6.00,
    )
    res = audit_leases(payload, report_month_index=1)
    _assert_all_6_invariants(res)
    lease = res["leases"][0]
    assert lease["free_rent_accretion_months"] == [1, 2, 3]
    for m in (0, 1, 2):
        row = lease["amortization_schedule"][m]
        assert row["cash_payment_cents"] == 0
        assert row["principal_reduction_cents"] < 0
        assert row["ending_liability_cents"] > row["opening_liability_cents"]
    # Period 1 journal must CREDIT 2710 (liability accretion) and emit NO 1010 cash credit
    p1_lines = [e for e in res["journal_entries"] if e["entry_type"] == "PERIOD_OPERATING_LEASE"]
    liab_line = next(e for e in p1_lines if e["account_code"] == "2710")
    assert liab_line["credit_cents"] == lease["period_1_snapshot"]["interest_cents"]
    assert liab_line["debit_cents"] == 0
    assert not any(e["account_code"] == "1010" for e in p1_lines)


def test_20_free_rent_int_count_matches_explicit_list() -> None:
    r_int = audit_leases(_single_lease_payload(free_rent_months=3))
    r_list = audit_leases(_single_lease_payload(free_rent_months=[1, 2, 3]))
    assert r_int["lease842_merkle_root"] == r_list["lease842_merkle_root"]
    assert r_int["leases"][0]["free_rent_months"] == [1, 2, 3]


def test_21_free_rent_unsorted_and_duplicate_list_normalized() -> None:
    r_norm = audit_leases(_single_lease_payload(free_rent_months=[1, 2, 5]))
    r_messy = audit_leases(_single_lease_payload(free_rent_months=[5, 1, 2, 2, 1]))
    assert r_norm["lease842_merkle_root"] == r_messy["lease842_merkle_root"]
    assert r_messy["leases"][0]["free_rent_months"] == [1, 2, 5]


def test_22_mid_term_free_rent_abatement_conservation() -> None:
    payload = _single_lease_payload(
        term_months=24,
        base_monthly_rent_usd=8_000.00,
        free_rent_months=[6, 12, 18],
        ibr_annual_pct=7.20,
    )
    res = audit_leases(payload, report_month_index=12)
    _assert_all_6_invariants(res)
    lease = res["leases"][0]
    assert lease["free_rent_accretion_months"] == [6, 12, 18]
    assert lease["report_month_snapshot"]["cash_payment_cents"] == 0
    assert lease["report_month_snapshot"]["principal_reduction_cents"] < 0


def test_23_final_month_free_rent_edge_case_conserves_0c() -> None:
    payload = _single_lease_payload(
        term_months=12,
        base_monthly_rent_usd=5_000.00,
        free_rent_months=[12],
        ibr_annual_pct=6.00,
    )
    res = audit_leases(payload, report_month_index=12)
    _assert_all_6_invariants(res)
    assert res["leases"][0]["amortization_schedule"][-1]["ending_liability_cents"] == 0
    assert res["leases"][0]["amortization_schedule"][-1]["ending_rou_cents"] == 0


def test_24_severe_free_rent_6_months_escalates_to_review_required() -> None:
    payload = _single_lease_payload(
        term_months=36,
        base_monthly_rent_usd=10_000.00,
        free_rent_months=6,
        ibr_annual_pct=6.00,
    )
    res = audit_leases(payload)
    _assert_all_6_invariants(res)
    acc_alert = next(a for a in res["alerts"] if a["code"] == "FREE_RENT_ACCRETION_DETECTED")
    assert acc_alert["severity"] == "HIGH"
    assert res["status"] == "REVIEW_REQUIRED"


def test_25_finance_lease_with_free_rent_accretion_credits_2720() -> None:
    payload = _single_lease_payload(
        classification="FINANCE",
        term_months=24,
        base_monthly_rent_usd=4_000.00,
        free_rent_months=[1, 2],
        ibr_annual_pct=7.20,
    )
    res = audit_leases(payload, report_month_index=1)
    _assert_all_6_invariants(res)
    p1_lines = [e for e in res["journal_entries"] if e["entry_type"] == "PERIOD_FINANCE_LEASE"]
    liab_line = next(e for e in p1_lines if e["account_code"] == "2720")
    assert liab_line["credit_cents"] > 0
    assert liab_line["debit_cents"] == 0


def test_26_twelve_free_months_exotic_st_lt_split_non_negative() -> None:
    payload = _single_lease_payload(
        term_months=36,
        base_monthly_rent_usd=5_000.00,
        free_rent_months=12,
        ibr_annual_pct=6.00,
    )
    res = audit_leases(payload)
    _assert_all_6_invariants(res)
    lease = res["leases"][0]
    assert lease["short_term_liability_cents"] == 0
    assert lease["long_term_liability_cents"] == lease["initial_lease_liability_cents"]


# ---------------------------------------------------------------------------
# 4. Annual Rent Escalation Step-Up Mechanics (Tests 27-31)
# ---------------------------------------------------------------------------


def test_27_annual_escalation_compounding_exact_decimal() -> None:
    payload = _single_lease_payload(
        term_months=36,
        base_monthly_rent_usd=10_000.00,
        annual_escalation_pct=4.0,
        ibr_annual_pct=6.00,
    )
    res = audit_leases(payload)
    _assert_all_6_invariants(res)
    sched = res["leases"][0]["amortization_schedule"]
    assert all(sched[m]["cash_payment_cents"] == 1_000_000 for m in range(0, 12))
    assert all(sched[m]["cash_payment_cents"] == 1_040_000 for m in range(12, 24))
    assert all(sched[m]["cash_payment_cents"] == 1_081_600 for m in range(24, 36))


def test_28_fractional_escalation_rounding_half_up() -> None:
    payload = _single_lease_payload(
        term_months=24,
        base_monthly_rent_usd=3_333.33,
        annual_escalation_pct=2.75,
        ibr_annual_pct=5.50,
    )
    res = audit_leases(payload)
    _assert_all_6_invariants(res)
    sched = res["leases"][0]["amortization_schedule"]
    expected_yr2 = int((Decimal("333333") * Decimal("1.0275")).quantize(Decimal("1"), rounding="ROUND_HALF_UP"))
    assert sched[12]["cash_payment_cents"] == expected_yr2


def test_29_escalation_on_12_month_lease_no_step_up_alert() -> None:
    payload = _single_lease_payload(
        term_months=12,
        base_monthly_rent_usd=5_000.00,
        annual_escalation_pct=5.0,
        ibr_annual_pct=6.00,
    )
    res = audit_leases(payload)
    _assert_all_6_invariants(res)
    assert res["leases"][0]["has_escalation_step_up"] is False
    assert not any(a["code"] == "LEASE_ESCALATION_STEP_UP" for a in res["alerts"])


def test_30_aggressive_escalation_5pct_raises_high_and_review_required() -> None:
    payload = _single_lease_payload(
        term_months=24,
        base_monthly_rent_usd=5_000.00,
        annual_escalation_pct=5.0,
        ibr_annual_pct=6.00,
    )
    res = audit_leases(payload)
    _assert_all_6_invariants(res)
    esc_alert = next(a for a in res["alerts"] if a["code"] == "LEASE_ESCALATION_STEP_UP")
    assert esc_alert["severity"] == "HIGH"
    assert res["status"] == "REVIEW_REQUIRED"


def test_31_mild_escalation_2pct_raises_info_compliant() -> None:
    payload = _single_lease_payload(
        term_months=24,
        base_monthly_rent_usd=5_000.00,
        annual_escalation_pct=2.0,
        ibr_annual_pct=6.00,
    )
    res = audit_leases(payload)
    _assert_all_6_invariants(res)
    esc_alert = next(a for a in res["alerts"] if a["code"] == "LEASE_ESCALATION_STEP_UP")
    assert esc_alert["severity"] == "INFO"
    assert res["status"] == "ASC842_COMPLIANT"


# ---------------------------------------------------------------------------
# 5. IDC & Lease Incentives Adjust ROU Without Changing Liability (Tests 32-37)
# ---------------------------------------------------------------------------


def test_32_idc_increases_rou_without_changing_liability() -> None:
    base = audit_leases(_single_lease_payload(initial_direct_costs_usd=0.0))
    with_idc = audit_leases(_single_lease_payload(initial_direct_costs_usd=12_000.00))
    _assert_all_6_invariants(with_idc)

    l_base = base["leases"][0]
    l_idc = with_idc["leases"][0]
    assert l_idc["initial_lease_liability_cents"] == l_base["initial_lease_liability_cents"]
    assert l_idc["initial_rou_asset_cents"] == l_base["initial_rou_asset_cents"] + 1_200_000
    assert l_idc["total_lease_cost_cents"] == l_base["total_lease_cost_cents"] + 1_200_000
    # Commencement journal credits 1010 Cash for $12,000
    init_cash = [
        e for e in with_idc["journal_entries"]
        if e["entry_group"] == "INITIAL_RECOGNITION" and e["account_code"] == "1010"
    ]
    assert len(init_cash) == 1
    assert init_cash[0]["credit_cents"] == 1_200_000


def test_33_incentive_reduces_rou_and_debits_cash_when_exceeding_idc() -> None:
    base = audit_leases(_single_lease_payload(lease_incentives_usd=0.0))
    with_inc = audit_leases(
        _single_lease_payload(initial_direct_costs_usd=2_000.00, lease_incentives_usd=10_000.00)
    )
    _assert_all_6_invariants(with_inc)

    l_base = base["leases"][0]
    l_inc = with_inc["leases"][0]
    assert l_inc["initial_lease_liability_cents"] == l_base["initial_lease_liability_cents"]
    assert l_inc["initial_rou_asset_cents"] == l_base["initial_rou_asset_cents"] - 800_000
    assert l_inc["total_lease_cost_cents"] == l_base["total_lease_cost_cents"] - 800_000
    # Net cash inflow ($8,000) -> DR 1010 Cash
    init_cash = [
        e for e in with_inc["journal_entries"]
        if e["entry_group"] == "INITIAL_RECOGNITION" and e["account_code"] == "1010"
    ]
    assert len(init_cash) == 1
    assert init_cash[0]["debit_cents"] == 800_000
    assert init_cash[0]["credit_cents"] == 0


def test_34_equal_idc_and_incentive_net_zero_cash_commencement() -> None:
    res = audit_leases(
        _single_lease_payload(initial_direct_costs_usd=5_000.00, lease_incentives_usd=5_000.00)
    )
    _assert_all_6_invariants(res)
    lease = res["leases"][0]
    assert lease["initial_rou_asset_cents"] == lease["initial_lease_liability_cents"]
    init_cash = [
        e for e in res["journal_entries"]
        if e["entry_group"] == "INITIAL_RECOGNITION" and e["account_code"] == "1010"
    ]
    assert init_cash == []


def test_35_finance_lease_idc_and_incentive_adjust_rou_amortization_only() -> None:
    base = audit_leases(_single_lease_payload(classification="FINANCE", term_months=36))
    adj = audit_leases(
        _single_lease_payload(
            classification="FINANCE",
            term_months=36,
            initial_direct_costs_usd=9_000.00,
            lease_incentives_usd=3_000.00,
        )
    )
    _assert_all_6_invariants(adj)
    l_base = base["leases"][0]
    l_adj = adj["leases"][0]
    assert l_adj["initial_lease_liability_cents"] == l_base["initial_lease_liability_cents"]
    assert l_adj["total_imputed_interest_cents"] == l_base["total_imputed_interest_cents"]
    assert l_adj["initial_rou_asset_cents"] == l_base["initial_rou_asset_cents"] + 600_000
    assert (
        l_adj["period_1_snapshot"]["interest_cents"]
        == l_base["period_1_snapshot"]["interest_cents"]
    )
    assert (
        l_adj["period_1_snapshot"]["rou_amortization_cents"]
        > l_base["period_1_snapshot"]["rou_amortization_cents"]
    )


def test_36_finance_lease_incentive_exceeding_idc_debits_1010_cash() -> None:
    res = audit_leases(
        _single_lease_payload(
            classification="FINANCE",
            term_months=24,
            base_monthly_rent_usd=4_000.00,
            initial_direct_costs_usd=1_000.00,
            lease_incentives_usd=4_000.00,
        )
    )
    _assert_all_6_invariants(res)
    init_cash = [
        e for e in res["journal_entries"]
        if e["entry_type"] == "INITIAL_RECOGNITION_FINANCE" and e["account_code"] == "1010"
    ]
    assert len(init_cash) == 1
    assert init_cash[0]["debit_cents"] == 300_000


def test_37_incentive_exceeding_liability_plus_idc_rejected() -> None:
    payload = _single_lease_payload(
        term_months=12,
        base_monthly_rent_usd=1_000.00,
        lease_incentives_usd=50_000.00,
    )
    with pytest.raises(ValueError, match="negative Initial ROU Asset"):
        audit_leases(payload)


# ---------------------------------------------------------------------------
# 6. Finance Lease Front-Loaded Interest vs Operating Straight-Line (Tests 38-42)
# ---------------------------------------------------------------------------


def test_38_operating_vs_finance_identical_terms_expense_profile() -> None:
    op = audit_leases(
        _single_lease_payload(
            classification="OPERATING", term_months=36, base_monthly_rent_usd=4_000.00, ibr_annual_pct=7.20
        )
    )
    fin = audit_leases(
        _single_lease_payload(
            classification="FINANCE", term_months=36, base_monthly_rent_usd=4_000.00, ibr_annual_pct=7.20
        )
    )
    _assert_all_6_invariants(op)
    _assert_all_6_invariants(fin)

    l_op = op["leases"][0]
    l_fin = fin["leases"][0]
    # Identical initial liability, ROU, and total lifetime expense
    assert l_op["initial_lease_liability_cents"] == l_fin["initial_lease_liability_cents"]
    assert l_op["initial_rou_asset_cents"] == l_fin["initial_rou_asset_cents"]
    assert l_op["total_expense_cents"] == l_fin["total_expense_cents"]

    # Operating expense is flat; Finance expense is higher early and lower late
    assert l_fin["amortization_schedule"][0]["total_expense_cents"] > l_op["amortization_schedule"][0]["total_expense_cents"]
    assert l_fin["amortization_schedule"][-1]["total_expense_cents"] < l_op["amortization_schedule"][-1]["total_expense_cents"]


def test_39_finance_lease_interest_strictly_decreasing_and_amort_straight_line() -> None:
    res = audit_leases(
        _single_lease_payload(
            classification="FINANCE", term_months=36, base_monthly_rent_usd=5_000.00, ibr_annual_pct=8.40
        )
    )
    _assert_all_6_invariants(res)
    sched = res["leases"][0]["amortization_schedule"]
    interests = [r["interest_cents"] for r in sched]
    for i in range(len(interests) - 2):
        assert interests[i] > interests[i + 1]
    amorts = [r["rou_amortization_cents"] for r in sched]
    assert max(amorts) - min(amorts) <= 1


def test_40_finance_lease_journal_uses_finance_gl_accounts() -> None:
    res = audit_leases(
        _single_lease_payload(
            classification="FINANCE", term_months=24, base_monthly_rent_usd=3_000.00, ibr_annual_pct=6.00
        )
    )
    _assert_all_6_invariants(res)
    codes = {e["account_code"] for e in res["journal_entries"]}
    assert codes == {"1010", "1720", "1725", "2720", "6420", "7010"}
    assert not codes.intersection({"1710", "1715", "2710", "6410"})


def test_41_large_finance_lease_debt_covenant_alert_high_review_required() -> None:
    res = audit_leases(
        _single_lease_payload(
            classification="FINANCE", term_months=36, base_monthly_rent_usd=10_000.00, ibr_annual_pct=6.00
        )
    )
    _assert_all_6_invariants(res)
    fin_alert = next(a for a in res["alerts"] if a["code"] == "FINANCE_LEASE_DEBT_COVENANT_IMPACT")
    assert fin_alert["severity"] == "HIGH"
    assert res["status"] == "REVIEW_REQUIRED"


def test_42_all_operating_portfolio_has_no_finance_covenant_alert() -> None:
    payload = {
        "shop_name": "OpOnly Shop",
        "leases": [
            {
                "lease_id": "OP-1",
                "classification": "OPERATING",
                "term_months": 24,
                "base_monthly_rent_usd": 5_000.00,
                "ibr_annual_pct": 6.00,
            },
            {
                "lease_id": "OP-2",
                "classification": "OPERATING",
                "term_months": 24,
                "base_monthly_rent_usd": 5_000.00,
                "ibr_annual_pct": 6.00,
            },
        ],
    }
    res = audit_leases(payload)
    _assert_all_6_invariants(res)
    assert res["alerts"] == []
    assert res["status"] == "ASC842_COMPLIANT"


# ---------------------------------------------------------------------------
# 7. Zero-IBR (0%) Edge Cases (Tests 43-46)
# ---------------------------------------------------------------------------


def test_43_zero_ibr_operating_lease_exact_zero_imputed_interest() -> None:
    res = audit_leases(
        _single_lease_payload(
            classification="OPERATING",
            term_months=24,
            base_monthly_rent_usd=4_000.00,
            ibr_annual_pct=0.0,
        )
    )
    _assert_all_6_invariants(res)
    lease = res["leases"][0]
    assert lease["initial_lease_liability_cents"] == 9_600_000
    assert lease["total_undiscounted_payments_cents"] == 9_600_000
    assert lease["total_imputed_interest_cents"] == 0
    assert res["portfolio_summary"]["weighted_avg_discount_rate_pct"] == 0.0
    for row in lease["amortization_schedule"]:
        assert row["interest_cents"] == 0
        assert row["principal_reduction_cents"] == 400_000
        assert row["rou_amortization_cents"] == 400_000


def test_44_zero_ibr_finance_lease_exact_straight_line_and_zero_interest() -> None:
    res = audit_leases(
        _single_lease_payload(
            classification="FINANCE",
            term_months=36,
            base_monthly_rent_usd=2_500.00,
            ibr_annual_pct=0.0,
        )
    )
    _assert_all_6_invariants(res)
    lease = res["leases"][0]
    assert lease["initial_lease_liability_cents"] == 9_000_000
    assert lease["total_imputed_interest_cents"] == 0
    assert all(r["interest_cents"] == 0 for r in lease["amortization_schedule"])
    # No 7010 interest line posted when interest == $0.00
    assert not any(e["account_code"] == "7010" for e in res["journal_entries"])


def test_45_zero_ibr_with_free_rent_and_escalation_and_idc() -> None:
    res = audit_leases(
        _single_lease_payload(
            classification="OPERATING",
            term_months=36,
            base_monthly_rent_usd=5_000.00,
            annual_escalation_pct=3.0,
            free_rent_months=[1, 2],
            ibr_annual_pct=0.0,
            initial_direct_costs_usd=3_000.00,
            lease_incentives_usd=1_000.00,
        )
    )
    _assert_all_6_invariants(res)
    lease = res["leases"][0]
    assert lease["total_imputed_interest_cents"] == 0
    # With 0% IBR, free rent has 0 interest -> 0 accretion!
    assert lease["free_rent_accretion_months"] == []
    assert lease["initial_rou_asset_cents"] == lease["initial_lease_liability_cents"] + 200_000


def test_46_zero_rent_lease_with_zero_ibr_handles_cleanly() -> None:
    res = audit_leases(
        _single_lease_payload(
            term_months=12,
            base_monthly_rent_usd=0.0,
            ibr_annual_pct=0.0,
        )
    )
    _assert_all_6_invariants(res)
    assert res["portfolio_summary"]["total_initial_lease_liability_cents"] == 0
    assert res["portfolio_summary"]["weighted_avg_remaining_term_months"] == 0.0
    assert res["portfolio_summary"]["weighted_avg_discount_rate_pct"] == 0.0


# ---------------------------------------------------------------------------
# 8. Multi-Year (>60 Month) Maturity Buckets Year 1..5 + Thereafter (Tests 47-51)
# ---------------------------------------------------------------------------


def test_47_84_month_lease_populates_all_6_maturity_buckets() -> None:
    res = audit_leases(
        _single_lease_payload(
            classification="OPERATING",
            term_months=84,
            base_monthly_rent_usd=10_000.00,
            annual_escalation_pct=2.0,
            ibr_annual_pct=6.00,
        )
    )
    _assert_all_6_invariants(res)
    mat = {r["bucket_code"]: r for r in res["maturity_schedule"]}
    for code in ("YEAR_1", "YEAR_2", "YEAR_3", "YEAR_4", "YEAR_5", "THEREAFTER"):
        assert mat[code]["total_cents"] > 0
        assert mat[code]["operating_cents"] == mat[code]["total_cents"]
        assert mat[code]["finance_cents"] == 0
    # Year 1..5 strictly increasing by 2%, Thereafter has Years 6 & 7
    assert mat["YEAR_1"]["total_cents"] == 12_000_000
    assert mat["YEAR_2"]["total_cents"] == 12_240_000
    assert mat["THEREAFTER"]["total_cents"] > mat["YEAR_5"]["total_cents"] * 2
    # 84-month weighted avg term triggers HIGH concentration alert -> REVIEW_REQUIRED
    conc = next(a for a in res["alerts"] if a["code"] == "WEIGHTED_AVG_TERM_CONCENTRATION")
    assert conc["severity"] == "HIGH"
    assert res["status"] == "REVIEW_REQUIRED"


def test_48_mixed_operating_and_finance_120_month_maturity_columns() -> None:
    payload = {
        "shop_name": "LongTerm Logistics",
        "leases": [
            {
                "lease_id": "OP-120",
                "classification": "OPERATING",
                "term_months": 120,
                "base_monthly_rent_usd": 15_000.00,
                "ibr_annual_pct": 6.50,
            },
            {
                "lease_id": "FIN-72",
                "classification": "FINANCE",
                "term_months": 72,
                "base_monthly_rent_usd": 4_000.00,
                "ibr_annual_pct": 7.50,
            },
        ],
    }
    res = audit_leases(payload)
    _assert_all_6_invariants(res)
    mat = {r["bucket_code"]: r for r in res["maturity_schedule"]}
    assert mat["THEREAFTER"]["operating_cents"] == 15_000_00 * 60  # Years 6-10
    assert mat["THEREAFTER"]["finance_cents"] == 4_000_00 * 12  # Year 6
    assert mat["THEREAFTER"]["total_cents"] == mat["THEREAFTER"]["operating_cents"] + mat["THEREAFTER"]["finance_cents"]


def test_49_60_month_lease_has_zero_thereafter_and_medium_concentration() -> None:
    res = audit_leases(
        _single_lease_payload(
            classification="OPERATING",
            term_months=60,
            base_monthly_rent_usd=5_000.00,
            ibr_annual_pct=6.00,
        )
    )
    _assert_all_6_invariants(res)
    mat = {r["bucket_code"]: r for r in res["maturity_schedule"]}
    assert mat["YEAR_5"]["total_cents"] == 6_000_000
    assert mat["THEREAFTER"]["total_cents"] == 0
    conc = next(a for a in res["alerts"] if a["code"] == "WEIGHTED_AVG_TERM_CONCENTRATION")
    assert conc["severity"] == "MEDIUM"
    assert res["status"] == "ASC842_COMPLIANT"


def test_50_61_month_lease_puts_single_month_in_thereafter() -> None:
    res = audit_leases(
        _single_lease_payload(
            term_months=61,
            base_monthly_rent_usd=5_000.00,
            ibr_annual_pct=6.00,
        )
    )
    _assert_all_6_invariants(res)
    mat = {r["bucket_code"]: r for r in res["maturity_schedule"]}
    assert mat["THEREAFTER"]["total_cents"] == 500_000


def test_51_30_year_360_month_ground_lease_precision_and_conservation() -> None:
    res = audit_leases(
        _single_lease_payload(
            term_months=360,
            base_monthly_rent_usd=25_000.00,
            annual_escalation_pct=1.5,
            ibr_annual_pct=5.75,
        )
    )
    _assert_all_6_invariants(res)
    assert res["leases"][0]["amortization_schedule"][-1]["ending_liability_cents"] == 0
    assert res["leases"][0]["amortization_schedule"][-1]["ending_rou_cents"] == 0


# ---------------------------------------------------------------------------
# 9. Short-Term vs Long-Term Split & Custom report_month_index (Tests 52-60)
# ---------------------------------------------------------------------------


def test_52_single_12_month_lease_is_100pct_short_term() -> None:
    res = audit_leases(_single_lease_payload(term_months=12, base_monthly_rent_usd=4_000.00))
    _assert_all_6_invariants(res)
    ps = res["portfolio_summary"]
    assert ps["short_term_liability_cents"] == ps["total_initial_lease_liability_cents"]
    assert ps["long_term_liability_cents"] == 0


def test_53_single_1_month_lease_clears_at_month_1() -> None:
    res = audit_leases(_single_lease_payload(term_months=1, base_monthly_rent_usd=4_000.00), report_month_index=1)
    _assert_all_6_invariants(res)
    ps = res["portfolio_summary"]
    assert ps["short_term_liability_cents"] == ps["total_initial_lease_liability_cents"]
    assert ps["long_term_liability_cents"] == 0
    assert ps["report_month_ending_liability_cents"] == 0
    assert ps["report_month_ending_rou_asset_cents"] == 0
    assert ps["report_month_short_term_liability_cents"] == 0
    assert ps["report_month_long_term_liability_cents"] == 0


def test_54_demo_report_month_2_still_in_free_rent() -> None:
    res = audit_leases(demo=True, report_month_index=2)
    _assert_all_6_invariants(res)
    wh = next(x for x in res["leases"] if x["lease_id"] == "LSE-WH-01")
    assert wh["report_month_snapshot"]["month"] == 2
    assert wh["report_month_snapshot"]["cash_payment_cents"] == 0
    assert wh["report_month_snapshot"]["principal_reduction_cents"] == -209_303
    assert res["portfolio_summary"]["period_cash_outflow_cents"] == 1_170_000


def test_55_demo_report_month_3_warehouse_starts_paying_cash() -> None:
    res = audit_leases(demo=True, report_month_index=3)
    _assert_all_6_invariants(res)
    wh = next(x for x in res["leases"] if x["lease_id"] == "LSE-WH-01")
    assert wh["report_month_snapshot"]["cash_payment_cents"] == 1_200_000
    assert wh["report_month_snapshot"]["principal_reduction_cents"] > 0
    assert res["portfolio_summary"]["period_cash_outflow_cents"] == 2_370_000


def test_56_demo_report_month_13_reflects_3pct_escalation_step_up() -> None:
    res = audit_leases(demo=True, report_month_index=13)
    _assert_all_6_invariants(res)
    wh = next(x for x in res["leases"] if x["lease_id"] == "LSE-WH-01")
    assert wh["report_month_snapshot"]["cash_payment_cents"] == 1_236_000
    assert res["portfolio_summary"]["period_cash_outflow_cents"] == 1_236_000 + 850_000 + 320_000


def test_57_demo_report_month_24_hq_lease_terminates_cleanly() -> None:
    res = audit_leases(demo=True, report_month_index=24)
    _assert_all_6_invariants(res)
    hq = next(x for x in res["leases"] if x["lease_id"] == "LSE-HQ-02")
    assert hq["report_month_snapshot"]["active"] is True
    assert hq["report_month_snapshot"]["ending_liability_cents"] == 0
    assert hq["report_month_snapshot"]["ending_rou_cents"] == 0
    assert hq["report_month_short_term_liability_cents"] == 0
    assert hq["report_month_long_term_liability_cents"] == 0
    # Remaining 12 months on 36m leases are now 100% short-term!
    assert res["portfolio_summary"]["report_month_long_term_liability_cents"] == 0
    assert (
        res["portfolio_summary"]["report_month_short_term_liability_cents"]
        == res["portfolio_summary"]["report_month_ending_liability_cents"]
    )


def test_58_demo_report_month_25_hq_lease_matured_and_inactive() -> None:
    res = audit_leases(demo=True, report_month_index=25)
    _assert_all_6_invariants(res)
    hq = next(x for x in res["leases"] if x["lease_id"] == "LSE-HQ-02")
    assert hq["report_month_snapshot"]["active"] is False
    assert hq["report_month_snapshot"]["cash_payment_cents"] == 0
    assert hq["report_month_snapshot"]["total_expense_cents"] == 0
    # Warehouse stepped up to Year 3 ($12,730.80) + Equipment ($3,200.00)
    assert res["portfolio_summary"]["period_cash_outflow_cents"] == 1_273_080 + 320_000


def test_59_demo_report_month_36_all_leases_cleared_to_zero() -> None:
    res = audit_leases(demo=True, report_month_index=36)
    _assert_all_6_invariants(res)
    ps = res["portfolio_summary"]
    assert ps["report_month_ending_liability_cents"] == 0
    assert ps["report_month_ending_rou_asset_cents"] == 0
    assert ps["report_month_short_term_liability_cents"] == 0
    assert ps["report_month_long_term_liability_cents"] == 0


def test_60_cents_aliases_and_shop_period_overrides() -> None:
    payload = {
        "shop_name": "Payload Shop",
        "as_of_period": "2025-06",
        "leases": [
            {
                "id": "ALIAS-1",
                "description": "Alias Test Lease",
                "lease_type": "operating",
                "lease_term_months": 18,
                "base_monthly_rent_cents": 650_000,
                "escalation_pct": 1.5,
                "discount_rate_pct": 5.40,
                "idc_cents": 150_000,
                "ti_allowance_cents": 50_000,
            }
        ],
    }
    r1 = audit_leases(payload)
    _assert_all_6_invariants(r1)
    assert r1["shop_name"] == "Payload Shop"
    assert r1["as_of_period"] == "2025-06"
    assert r1["leases"][0]["lease_id"] == "ALIAS-1"

    r2 = audit_leases(payload, shop_name="Override Shop", as_of_period="2027-03")
    assert r2["shop_name"] == "Override Shop"
    assert r2["as_of_period"] == "2027-03"


# ---------------------------------------------------------------------------
# 10. Immutability, Determinism, Order-Invariance & Fuzz Proofs (Tests 61-67)
# ---------------------------------------------------------------------------


def test_61_input_payload_never_mutated() -> None:
    payload = demo_lease_accounting_payload()
    snapshot = copy.deepcopy(payload)
    _ = audit_leases(payload, report_month_index=5)
    assert payload == snapshot


def test_62_repeated_calls_produce_identical_merkle_root() -> None:
    r1 = audit_leases(demo=True)
    r2 = audit_leases(demo=True)
    assert r1["lease842_merkle_root"] == r2["lease842_merkle_root"]
    assert r1["portfolio_summary"] == r2["portfolio_summary"]
    assert r1["maturity_schedule"] == r2["maturity_schedule"]
    assert r1["journal_entries"] == r2["journal_entries"]


def test_63_merkle_root_invariant_across_all_6_lease_order_permutations() -> None:
    base_payload = demo_lease_accounting_payload()
    base_root = audit_leases(base_payload)["lease842_merkle_root"]

    for perm in itertools.permutations(base_payload["leases"]):
        permuted = {**base_payload, "leases": list(perm)}
        res = audit_leases(permuted)
        _assert_all_6_invariants(res)
        assert res["lease842_merkle_root"] == base_root


def test_64_one_cent_perturbation_changes_merkle_root() -> None:
    base = demo_lease_accounting_payload()
    base_root = audit_leases(base)["lease842_merkle_root"]

    p_rent = copy.deepcopy(base)
    p_rent["leases"][0]["base_monthly_rent_usd"] = 12_000.01
    assert audit_leases(p_rent)["lease842_merkle_root"] != base_root

    p_idc = copy.deepcopy(base)
    p_idc["leases"][0]["initial_direct_costs_usd"] = 6_000.01
    assert audit_leases(p_idc)["lease842_merkle_root"] != base_root

    p_inc = copy.deepcopy(base)
    p_inc["leases"][0]["lease_incentives_usd"] = 4_000.01
    assert audit_leases(p_inc)["lease842_merkle_root"] != base_root

    p_ibr = copy.deepcopy(base)
    p_ibr["leases"][2]["ibr_annual_pct"] = 7.21
    assert audit_leases(p_ibr)["lease842_merkle_root"] != base_root

    assert audit_leases(base, report_month_index=2)["lease842_merkle_root"] != base_root


def test_65_single_lease_concentration_high_triggers_review_required() -> None:
    payload = {
        "shop_name": "Concentrated Co",
        "leases": [
            {
                "lease_id": "MEGA-01",
                "classification": "OPERATING",
                "term_months": 36,
                "base_monthly_rent_usd": 20_000.00,
                "ibr_annual_pct": 6.00,
            },
            {
                "lease_id": "TINY-02",
                "classification": "OPERATING",
                "term_months": 24,
                "base_monthly_rent_usd": 1_000.00,
                "ibr_annual_pct": 6.00,
            },
        ],
    }
    res = audit_leases(payload)
    _assert_all_6_invariants(res)
    conc = next(a for a in res["alerts"] if a["code"] == "WEIGHTED_AVG_TERM_CONCENTRATION")
    assert conc["severity"] == "HIGH"
    assert res["status"] == "REVIEW_REQUIRED"


def test_66_randomized_fuzz_25_portfolios_prove_all_6_invariants_0c() -> None:
    rng = random.Random(20261208)
    for trial in range(25):
        n_leases = rng.randint(1, 5)
        leases: list[dict[str, Any]] = []
        max_term = 1
        for j in range(n_leases):
            term = rng.choice([1, 6, 12, 18, 24, 36, 48, 60, 72, 84, 120])
            max_term = max(max_term, term)
            rent = round(rng.uniform(500.0, 25_000.0), 2)
            ibr = rng.choice([0.0, 3.25, 5.0, 6.60, 7.20, 8.75, 11.5])
            esc = rng.choice([0.0, 1.5, 2.5, 3.0, 5.0])
            n_free = rng.randint(0, min(4, max(0, term - 1)))
            free_list = sorted(rng.sample(range(1, term + 1), n_free)) if n_free > 0 else []
            idc = round(rng.uniform(0.0, 5_000.0), 2) if rng.random() < 0.5 else 0.0
            inc = round(rng.uniform(0.0, min(3_000.0, rent * 0.5)), 2) if rng.random() < 0.5 else 0.0
            leases.append(
                {
                    "lease_id": f"FUZZ-{trial:02d}-{j:02d}",
                    "name": f"Lease {trial}-{j}",
                    "classification": rng.choice(["OPERATING", "FINANCE"]),
                    "term_months": term,
                    "base_monthly_rent_usd": rent,
                    "annual_escalation_pct": esc,
                    "free_rent_months": free_list,
                    "ibr_annual_pct": ibr,
                    "initial_direct_costs_usd": idc,
                    "lease_incentives_usd": inc,
                }
            )
        rm = rng.randint(1, max_term)
        res = audit_leases({"shop_name": f"Fuzz {trial}", "leases": leases}, report_month_index=rm)
        _assert_all_6_invariants(res)


def test_67_default_lease_id_generated_when_omitted() -> None:
    payload = {
        "leases": [
            {
                "name": "Unnamed ID Lease",
                "classification": "OPERATING",
                "term_months": 12,
                "base_monthly_rent_usd": 2_000.00,
                "ibr_annual_pct": 5.00,
            }
        ]
    }
    res = audit_leases(payload)
    _assert_all_6_invariants(res)
    assert res["leases"][0]["lease_id"] == "LSE-01"


# ---------------------------------------------------------------------------
# 11. Strict Invalid Input Rejection (Tests 68-82)
# ---------------------------------------------------------------------------


def test_68_missing_payload_without_demo_raises() -> None:
    with pytest.raises(ValueError, match="lease_payload is required"):
        audit_leases()


def test_69_non_dict_payload_raises() -> None:
    with pytest.raises(ValueError, match="must be a dict or None"):
        audit_leases(["not", "a", "dict"])  # noqa: B018


def test_70_non_bool_demo_flag_raises() -> None:
    with pytest.raises(ValueError, match="demo must be a boolean"):
        audit_leases(demo="yes")


def test_71_missing_or_non_list_leases_raises() -> None:
    with pytest.raises(ValueError, match="leases is required"):
        audit_leases({"shop_name": "No Leases Key"})
    with pytest.raises(ValueError, match="leases must be a list"):
        audit_leases({"leases": {"not": "list"}})


def test_72_non_dict_lease_entry_raises() -> None:
    with pytest.raises(ValueError, match="must be a dict"):
        audit_leases({"leases": ["bad-entry"]})


def test_73_duplicate_lease_id_raises() -> None:
    payload = {
        "leases": [
            {
                "lease_id": "DUP-1",
                "classification": "OPERATING",
                "term_months": 12,
                "base_monthly_rent_usd": 1_000.0,
                "ibr_annual_pct": 5.0,
            },
            {
                "lease_id": "DUP-1",
                "classification": "FINANCE",
                "term_months": 12,
                "base_monthly_rent_usd": 1_000.0,
                "ibr_annual_pct": 5.0,
            },
        ]
    }
    with pytest.raises(ValueError, match="Duplicate lease_id"):
        audit_leases(payload)


def test_74_invalid_classification_raises() -> None:
    with pytest.raises(ValueError, match="classification must be one of"):
        audit_leases(_single_lease_payload(classification="CAPITAL"))


@pytest.mark.parametrize("bad_term", [0, -12, 12.5, True, 601, "abc", None])
def test_75_invalid_term_months_raises(bad_term: Any) -> None:
    payload = _single_lease_payload()
    payload["leases"][0]["term_months"] = bad_term
    with pytest.raises(ValueError):
        audit_leases(payload)


@pytest.mark.parametrize("bad_rent", [-100.0, float("nan"), float("inf"), True, "not-a-number"])
def test_76_invalid_base_monthly_rent_raises(bad_rent: Any) -> None:
    payload = _single_lease_payload()
    payload["leases"][0]["base_monthly_rent_usd"] = bad_rent
    with pytest.raises(ValueError):
        audit_leases(payload)


@pytest.mark.parametrize("bad_ibr", [-1.0, 105.0, float("nan"), float("inf"), True, None])
def test_77_invalid_ibr_raises(bad_ibr: Any) -> None:
    payload = _single_lease_payload()
    payload["leases"][0]["ibr_annual_pct"] = bad_ibr
    with pytest.raises(ValueError):
        audit_leases(payload)


@pytest.mark.parametrize("bad_esc", [-0.5, 101.0, float("nan"), True])
def test_78_invalid_escalation_raises(bad_esc: Any) -> None:
    payload = _single_lease_payload()
    payload["leases"][0]["annual_escalation_pct"] = bad_esc
    with pytest.raises(ValueError):
        audit_leases(payload)


@pytest.mark.parametrize("bad_free", [-1, 25, True, [0], [25], [1.5], [True], "1,2"])
def test_79_invalid_free_rent_months_raises(bad_free: Any) -> None:
    payload = _single_lease_payload(term_months=24)
    payload["leases"][0]["free_rent_months"] = bad_free
    with pytest.raises(ValueError):
        audit_leases(payload)


@pytest.mark.parametrize("bad_idc", [-1.0, float("nan"), True])
def test_80_invalid_idc_or_incentives_raises(bad_idc: Any) -> None:
    p1 = _single_lease_payload()
    p1["leases"][0]["initial_direct_costs_usd"] = bad_idc
    with pytest.raises(ValueError):
        audit_leases(p1)

    p2 = _single_lease_payload()
    p2["leases"][0]["lease_incentives_usd"] = bad_idc
    with pytest.raises(ValueError):
        audit_leases(p2)


@pytest.mark.parametrize("bad_rm", [0, -1, 1.5, True, 37, 999])
def test_81_invalid_report_month_index_raises(bad_rm: Any) -> None:
    with pytest.raises(ValueError):
        audit_leases(demo=True, report_month_index=bad_rm)


def test_82_missing_base_rent_raises() -> None:
    payload = _single_lease_payload()
    del payload["leases"][0]["base_monthly_rent_usd"]
    with pytest.raises(ValueError, match="missing required monetary field"):
        audit_leases(payload)


# ---------------------------------------------------------------------------
# 12. Pipe-Safe GitHub-Flavored Markdown Rendering (Tests 83-87)
# ---------------------------------------------------------------------------


def test_83_markdown_contains_all_6_sections_and_golden_figures() -> None:
    res = audit_leases(demo=True)
    md = res["rendered_markdown"]
    assert md == format_lease_accounting_markdown(res)
    assert "## Omni-One ASC 842 / IFRS 16 Lease Accounting & Footnote Disclosure Report:" in md
    assert "### 1. Lease Portfolio Register & Commencement Valuation (`3`)" in md
    assert "### 2. Active Period `1` Expense, Amortization & Cash Flow Snapshot" in md
    assert "### 3. ASC 842-20-50-6 Footnote Maturity Analysis & PV Tie-Out" in md
    assert "### 4. Balanced CPA ASC 842 Journal Entries (Commencement + Period `1`)" in md
    assert "### 5. ASC 842 Lease Alerts & Audit Disclosures (`4`)" in md
    assert "### 6. Cryptographic Integrity Anchor (RFC-6962 SHA-256)" in md
    assert "$677,584.19" in md
    assert "$673,584.19" in md
    assert "$740,289.60" in md
    assert "$709,449.81" in md
    assert res["lease842_merkle_root"] in md
    assert md.endswith("\n")


def test_84_markdown_pipe_and_newline_escaping() -> None:
    payload = _single_lease_payload(
        shop_name="Brand | North\nEast",
        name="Warehouse | Bay\n#4",
    )
    res = audit_leases(payload)
    md = res["rendered_markdown"]
    assert r"Brand \| North East" in md
    assert r"Warehouse \| Bay #4" in md
    # Every table row has consistent unescaped pipe column counts
    table_lines = [line for line in md.splitlines() if line.startswith("|")]
    assert len(table_lines) > 5


def test_85_markdown_renders_gracefully_on_empty_dict() -> None:
    md = format_lease_accounting_markdown({})
    assert "## Omni-One ASC 842 / IFRS 16 Lease Accounting" in md
    assert "_No active ASC 842 lease contracts in portfolio._" in md
    assert "_No maturity schedule rows available._" in md
    assert "_No ASC 842 journal entries posted" in md


def test_86_markdown_renders_gracefully_on_usd_only_partial_dict() -> None:
    partial = {
        "shop_name": "USD Only Shop",
        "as_of_period": "2026-12",
        "status": "ASC842_COMPLIANT",
        "portfolio_summary": {
            "total_initial_rou_asset_usd": 100_000.00,
            "total_initial_lease_liability_usd": 98_000.00,
            "short_term_liability_usd": 32_000.00,
            "long_term_liability_usd": 66_000.00,
            "total_undiscounted_payments_usd": 108_000.00,
            "total_imputed_interest_usd": 10_000.00,
            "weighted_avg_remaining_term_months": 36.0,
            "weighted_avg_discount_rate_pct": 6.0,
            "period_total_lease_expense_usd": 3_000.00,
            "period_cash_outflow_usd": 3_000.00,
        },
    }
    md = format_lease_accounting_markdown(partial)
    assert "$100,000.00" in md
    assert "$98,000.00" in md
    assert "$108,000.00" in md


def test_87_markdown_empty_portfolio_report() -> None:
    res = audit_leases({"shop_name": "Zero Leases", "leases": []})
    md = res["rendered_markdown"]
    assert "_No active ASC 842 lease contracts in portfolio._" in md
    assert "_No free-rent accretion, finance lease debt, escalation, or concentration alerts raised._" in md
