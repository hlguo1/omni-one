"""Comprehensive unit tests for Employer Payroll Burden, Tiered Commissions & LER Engine."""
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

from omni_one.packs import payroll_burden
from omni_one.packs.payroll_burden import (
    DEFAULT_COMMISSION_TIERS,
    EMPLOYER_TAX_DEFAULTS,
    PAYROLL_CHART_OF_ACCOUNTS,
    PAYROLL_SCHEMA_VERSION,
    PAYROLL_STATUSES,
    audit_payroll_burden,
    calculate_marginal_commission_cents,
    make_demo_payroll_roster,
    render_payroll_markdown,
    render_payroll_terminal,
)


def _assert_no_nonfinite_floats(obj: Any, path: str = "report") -> None:
    """Recursively assert that no float anywhere in `obj` is NaN or Inf."""
    if isinstance(obj, float):
        assert math.isfinite(obj), f"Non-finite float at {path}: {obj!r}"
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _assert_no_nonfinite_floats(v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple)):
        for idx, item in enumerate(obj):
            _assert_no_nonfinite_floats(item, f"{path}[{idx}]")


def _assert_full_conservation(report: dict[str, Any]) -> None:
    """Assert every exact integer-cent conservation and double-entry invariant (`0c` drift)."""
    assert report["payroll_conservation_verified"] is True
    assert report["journal_balanced"] is True

    emps = report["employees"]
    depts = report["by_department"]
    journal = report["accrual_journal"]

    assert len(emps) == report["employee_count"]

    for emp in emps:
        assert emp["net_commissionable_sales_cents"] == max(
            0, emp["gross_sales_cents"] - emp["refund_clawback_cents"]
        )
        assert emp["clawback_saved_commission_cents"] == (
            emp["gross_commission_cents"] - emp["net_commission_cents"]
        )
        assert emp["clawback_saved_commission_cents"] >= 0
        assert emp["gross_pay_cents"] == (
            emp["base_pay_cents"] + emp["overtime_pay_cents"] + emp["net_commission_cents"]
        )
        assert emp["employer_taxes_cents"] == (
            emp["fica_ss_cents"]
            + emp["fica_medicare_cents"]
            + emp["futa_suta_cents"]
            + emp["workers_comp_cents"]
        )
        assert emp["employer_burden_cents"] == (
            emp["employer_taxes_cents"] + emp["benefits_match_cents"]
        )
        assert emp["fully_loaded_cents"] == (
            emp["gross_pay_cents"] + emp["employer_burden_cents"]
        )

    assert sum(e["base_pay_cents"] for e in emps) == report["total_base_pay_cents"]
    assert sum(e["overtime_pay_cents"] for e in emps) == report["total_overtime_pay_cents"]
    assert sum(e["net_commission_cents"] for e in emps) == report["total_net_commission_cents"]
    assert sum(e["gross_pay_cents"] for e in emps) == report["total_gross_pay_cents"]
    assert sum(e["employer_burden_cents"] for e in emps) == report["total_employer_burden_cents"]
    assert sum(e["fully_loaded_cents"] for e in emps) == report["total_fully_loaded_cents"]
    assert report["total_fully_loaded_cents"] == (
        report["total_gross_pay_cents"] + report["total_employer_burden_cents"]
    )
    assert (
        report["direct_labor_cents"] + report["indirect_labor_cents"]
        == report["total_fully_loaded_cents"]
    )

    assert sum(d["employee_count"] for d in depts) == report["employee_count"]
    assert sum(d["gross_pay_cents"] for d in depts) == report["total_gross_pay_cents"]
    assert sum(d["employer_burden_cents"] for d in depts) == report["total_employer_burden_cents"]
    assert sum(d["fully_loaded_cents"] for d in depts) == report["total_fully_loaded_cents"]

    assert journal["balanced"] is True
    assert journal["imbalance_cents"] == 0
    assert journal["debits_cents"] == journal["credits_cents"]
    assert journal["debits_cents"] == report["total_fully_loaded_cents"]
    assert sum(line["debit_cents"] for line in journal["entries"]) == journal["debits_cents"]
    assert sum(line["credit_cents"] for line in journal["entries"]) == journal["credits_cents"]


# ---------------------------------------------------------------------------
# 1. Public API, Constants, Pure Stdlib & Hygiene Contract
# ---------------------------------------------------------------------------


def test_public_api_constants_stdlib_only_and_zero_type_ignore() -> None:
    assert PAYROLL_SCHEMA_VERSION == "payroll-1.0"
    expected_tax_defaults = {
        "fica_ss_rate_pct": Decimal("6.2"),
        "fica_ss_wage_cap_cents": 16_860_000,
        "fica_medicare_rate_pct": Decimal("1.45"),
        "futa_suta_rate_pct": Decimal("3.4"),
        "futa_suta_wage_cap_cents": 700_000,
        "workers_comp_rate_pct": Decimal("1.2"),
    }
    assert expected_tax_defaults == EMPLOYER_TAX_DEFAULTS
    assert isinstance(EMPLOYER_TAX_DEFAULTS["fica_ss_rate_pct"], Decimal)
    assert isinstance(EMPLOYER_TAX_DEFAULTS["fica_medicare_rate_pct"], Decimal)
    assert isinstance(EMPLOYER_TAX_DEFAULTS["futa_suta_rate_pct"], Decimal)
    assert isinstance(EMPLOYER_TAX_DEFAULTS["workers_comp_rate_pct"], Decimal)

    expected_tiers = (
        (0, 2_500_000, Decimal("5.0")),
        (2_500_000, 7_500_000, Decimal("8.0")),
        (7_500_000, None, Decimal("12.0")),
    )
    assert expected_tiers == DEFAULT_COMMISSION_TIERS
    assert set(PAYROLL_STATUSES) == {"NO_DATA", "LABOR_RATIO_ALERT", "WATCH", "HEALTHY"}
    assert set(PAYROLL_CHART_OF_ACCOUNTS.keys()) == {"6100", "6110", "6120", "2100", "2110"}

    assert {
        "PAYROLL_SCHEMA_VERSION",
        "EMPLOYER_TAX_DEFAULTS",
        "DEFAULT_COMMISSION_TIERS",
        "make_demo_payroll_roster",
        "audit_payroll_burden",
        "render_payroll_terminal",
        "render_payroll_markdown",
    }.issubset(set(payroll_burden.__all__))

    src_path = Path(payroll_burden.__file__).resolve()
    src_text = src_path.read_text(encoding="utf-8")

    # Zero `# type: ignore` and Python 3.10-3.12 UTC hygiene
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
                assert top in stdlib_names, f"Non-stdlib import detected: {alias.name}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            assert top in stdlib_names, f"Non-stdlib from-import detected: {node.module}"


# ---------------------------------------------------------------------------
# 2. Demo Roster Determinism, Structure & Exact Golden Metrics
# ---------------------------------------------------------------------------


def test_demo_payroll_roster_determinism_structure_and_alternate_seed() -> None:
    demo = make_demo_payroll_roster(seed=42, shop="Northstar Craft Goods")
    assert demo == make_demo_payroll_roster(seed=42, shop="Northstar Craft Goods")
    assert demo == make_demo_payroll_roster(42, "Northstar Craft Goods")

    assert demo["shop"] == "Northstar Craft Goods"
    assert demo["period_label"] == "2026-11"
    assert demo["net_revenue_usd"] == 148000.0
    assert demo["gross_profit_usd"] == 92500.0
    assert len(demo["employees"]) == 6

    required_keys = {
        "employee_id",
        "name",
        "role",
        "department",
        "fte",
        "is_direct_labor",
        "base_pay_usd",
        "overtime_pay_usd",
        "gross_sales_usd",
        "refund_clawback_usd",
        "benefits_match_usd",
        "ytd_wages_prior_usd",
        "citation",
    }
    for idx, emp in enumerate(demo["employees"], start=2):
        assert required_keys.issubset(emp.keys())
        assert emp["citation"] == f"[payroll:{idx}]"

    depts = {e["department"] for e in demo["employees"]}
    assert depts == {"OPERATIONS", "SALES", "MARKETING", "FULFILLMENT", "SUPPORT"}
    assert sum(1 for e in demo["employees"] if e["is_direct_labor"]) == 2
    assert sum(e["fte"] for e in demo["employees"]) == 5.5

    # Alternate seed is deterministic, distinct, and preserves every cap/commission scenario
    alt = make_demo_payroll_roster(seed=99, shop="Northstar Craft Goods")
    assert alt == make_demo_payroll_roster(seed=99, shop="Northstar Craft Goods")
    assert alt != demo
    alt_rep = audit_payroll_burden(alt)
    _assert_full_conservation(alt_rep)
    _assert_no_nonfinite_floats(alt_rep)
    assert alt_rep["employee_count"] == 6
    assert alt_rep["total_fte"] == 5.5
    assert alt_rep["total_clawback_saved_commission_cents"] > 0
    assert alt_rep["total_futa_suta_cents"] > 0

    for bad_seed in (True, False, 42.5, "42"):
        with pytest.raises(ValueError):
            make_demo_payroll_roster(seed=bad_seed)  # type: ignore[arg-type]


def test_demo_exact_payroll_burden_commissions_caps_ler_and_conservation() -> None:
    demo = make_demo_payroll_roster(seed=42, shop="Northstar Craft Goods")
    report = audit_payroll_burden(demo)
    assert report == audit_payroll_burden(demo)
    _assert_no_nonfinite_floats(report)
    _assert_full_conservation(report)

    assert report["schema_version"] == PAYROLL_SCHEMA_VERSION
    assert report["shop"] == "Northstar Craft Goods"
    assert report["period_label"] == "2026-11"
    assert report["status"] == "LABOR_RATIO_ALERT"
    assert report["deterministic"] is True
    assert report["offline"] is True
    assert report["free"] is True

    # Headcount & FTE
    assert report["employee_count"] == 6
    assert report["direct_labor_headcount"] == 2
    assert report["total_fte"] == 5.5
    assert report["direct_labor_fte"] == 2.0

    # Per-employee exact checks
    by_id = {e["employee_id"]: e for e in report["employees"]}

    # EMP-001 Operations Lead: $164,000 prior YTD -> $4,600 FICA SS headroom -> $285.20 SS
    ops = by_id["EMP-001"]
    assert ops["gross_pay_cents"] == 950_000
    assert ops["fica_ss_taxable_cents"] == 460_000
    assert ops["fica_ss_cents"] == 28_520
    assert ops["fica_ss_capped"] is True
    assert ops["fica_medicare_cents"] == 13_775
    assert ops["futa_suta_cents"] == 0
    assert ops["workers_comp_cents"] == 11_400
    assert ops["employer_burden_cents"] == 138_695
    assert ops["fully_loaded_cents"] == 1_088_695

    # EMP-002 Wholesale AE: $62,000 - $4,500 = $57,500 net spanning 2 brackets
    ae = by_id["EMP-002"]
    assert ae["net_commissionable_sales_cents"] == 5_750_000
    assert ae["gross_commission_cents"] == 421_000
    assert ae["net_commission_cents"] == 385_000
    assert ae["clawback_saved_commission_cents"] == 36_000
    assert ae["gross_pay_cents"] == 905_000
    assert ae["fica_ss_cents"] == 56_110
    assert ae["fica_medicare_cents"] == 13_123  # 13122.5 -> ROUND_HALF_UP
    assert ae["workers_comp_cents"] == 10_860
    assert ae["employer_burden_cents"] == 142_093
    assert ae["fully_loaded_cents"] == 1_047_093

    # EMP-003 DTC Growth: $31,000 - $1,000 = $30,000 net spanning 2 brackets
    mkt = by_id["EMP-003"]
    assert mkt["net_commissionable_sales_cents"] == 3_000_000
    assert mkt["gross_commission_cents"] == 173_000
    assert mkt["net_commission_cents"] == 165_000
    assert mkt["clawback_saved_commission_cents"] == 8_000
    assert mkt["gross_pay_cents"] == 745_000
    assert mkt["employer_burden_cents"] == 123_933
    assert mkt["fully_loaded_cents"] == 868_933

    # EMP-004 & EMP-005 Fulfillment Packers (Direct Labor)
    p1 = by_id["EMP-004"]
    p2 = by_id["EMP-005"]
    assert p1["gross_pay_cents"] == 437_000
    assert p1["employer_burden_cents"] == 80_675
    assert p1["fully_loaded_cents"] == 517_675
    assert p2["gross_pay_cents"] == 398_200
    assert p2["employer_burden_cents"] == 75_240
    assert p2["fully_loaded_cents"] == 473_440

    # EMP-006 PT CX Specialist: $5,800 prior YTD -> $1,200 FUTA headroom -> $40.80 FUTA/SUTA
    cx = by_id["EMP-006"]
    assert cx["fte"] == 0.5
    assert cx["gross_pay_cents"] == 220_000
    assert cx["futa_suta_taxable_cents"] == 120_000
    assert cx["futa_suta_cents"] == 4_080
    assert cx["futa_suta_capped"] is True
    assert cx["employer_burden_cents"] == 38_550
    assert cx["fully_loaded_cents"] == 258_550

    # Exact Roster Totals
    assert report["total_base_pay_cents"] == 2_990_000
    assert report["total_overtime_pay_cents"] == 115_200
    assert report["total_net_commission_cents"] == 550_000
    assert report["total_net_commission_usd"] == 5500.0
    assert report["total_clawback_saved_commission_cents"] == 44_000
    assert report["total_clawback_saved_commission_usd"] == 440.0
    assert report["total_gross_pay_cents"] == 3_655_200
    assert report["total_gross_pay_usd"] == 36552.0
    assert report["total_fica_ss_cents"] == 196_242
    assert report["total_fica_medicare_cents"] == 53_002
    assert report["total_futa_suta_cents"] == 4_080
    assert report["total_workers_comp_cents"] == 43_862
    assert report["total_employer_taxes_cents"] == 297_186
    assert report["total_benefits_match_cents"] == 302_000
    assert report["total_employer_burden_cents"] == 599_186
    assert report["total_employer_burden_usd"] == 5991.86
    assert report["total_fully_loaded_cents"] == 4_254_386
    assert report["total_fully_loaded_usd"] == 42543.86

    # Executive Labor Efficiency Metrics
    assert report["effective_burden_pct"] == 16.39
    assert report["payroll_pct_of_revenue"] == 28.75
    assert report["direct_labor_cents"] == 991_115
    assert report["direct_labor_usd"] == 9911.15
    assert report["indirect_labor_cents"] == 3_263_271
    assert report["labor_efficiency_ratio"] == 9.33
    assert report["revenue_per_fte_cents"] == 2_690_909
    assert report["revenue_per_fte_usd"] == 26909.09


# ---------------------------------------------------------------------------
# 3. Balanced Double-Entry Payroll Accrual Journal
# ---------------------------------------------------------------------------


def test_accrual_journal_exact_double_entry_accounts_and_demo_tie_out() -> None:
    report = audit_payroll_burden(make_demo_payroll_roster(seed=42))
    journal = report["accrual_journal"]

    assert report["journal_balanced"] is True
    assert journal["balanced"] is True
    assert journal["imbalance_cents"] == 0
    assert journal["debits_cents"] == 4_254_386
    assert journal["credits_cents"] == 4_254_386
    assert journal["debits_usd"] == 42543.86
    assert journal["credits_usd"] == 42543.86
    assert journal["entry_count"] == 5

    by_code = {line["account_code"]: line for line in journal["entries"]}
    assert set(by_code.keys()) == {"6100", "6110", "6120", "2100", "2110"}

    # Debits
    assert by_code["6100"]["account_name"] == "Wages & Overtime"
    assert by_code["6100"]["debit_cents"] == 3_105_200  # 2,990,000 + 115,200
    assert by_code["6100"]["credit_cents"] == 0

    assert by_code["6110"]["account_name"] == "Sales Commissions"
    assert by_code["6110"]["debit_cents"] == 550_000
    assert by_code["6110"]["credit_cents"] == 0

    assert by_code["6120"]["account_name"] == "Employer Payroll Taxes & Benefits"
    assert by_code["6120"]["debit_cents"] == 599_186
    assert by_code["6120"]["credit_cents"] == 0

    # Credits
    assert by_code["2100"]["account_name"] == "Accrued Payroll Payable"
    assert by_code["2100"]["debit_cents"] == 0
    assert by_code["2100"]["credit_cents"] == 3_655_200

    assert by_code["2110"]["account_name"] == "Employer Tax & Benefits Payable"
    assert by_code["2110"]["debit_cents"] == 0
    assert by_code["2110"]["credit_cents"] == 599_186


def test_accrual_journal_omits_zero_commission_and_zero_wages_cleanly() -> None:
    # Salaried-only employee (no commissions) -> 6110 omitted, still balanced
    rep_no_comm = audit_payroll_burden(
        [{"employee_id": "E1", "base_pay_usd": 5000.0, "ytd_wages_prior_usd": 10000.0}]
    )
    _assert_full_conservation(rep_no_comm)
    codes = {line["account_code"] for line in rep_no_comm["accrual_journal"]["entries"]}
    assert codes == {"6100", "6120", "2100", "2110"}

    # Commission-only rep (no base/OT) -> 6100 omitted, still balanced
    rep_comm_only = audit_payroll_burden(
        [{"employee_id": "E2", "base_pay_usd": 0.0, "gross_sales_usd": 40000.0}]
    )
    _assert_full_conservation(rep_comm_only)
    codes2 = {line["account_code"] for line in rep_comm_only["accrual_journal"]["entries"]}
    assert codes2 == {"6110", "6120", "2100", "2110"}


# ---------------------------------------------------------------------------
# 4. Marginal Commission Bracket Continuity (Zero Cliff Bugs) & Clawbacks
# ---------------------------------------------------------------------------


def test_marginal_commission_continuity_across_25k_and_75k_boundaries() -> None:
    # Exact tier points: $0, $25k, $75k, $100k
    assert calculate_marginal_commission_cents(0) == 0
    assert calculate_marginal_commission_cents(2_500_000) == 125_000  # $1,250.00
    assert calculate_marginal_commission_cents(7_500_000) == 525_000  # $1,250 + $4,000 = $5,250.00
    assert calculate_marginal_commission_cents(10_000_000) == 825_000  # + $3,000 = $8,250.00

    # Zero cliff across $25,000 boundary ($24,999.99 -> $25,000.00 -> $25,000.01 -> $25,001.00)
    c_25k_minus_1c = calculate_marginal_commission_cents(2_499_999)
    c_25k_exact = calculate_marginal_commission_cents(2_500_000)
    c_25k_plus_1c = calculate_marginal_commission_cents(2_500_001)
    c_25k_plus_1d = calculate_marginal_commission_cents(2_500_100)
    assert c_25k_minus_1c == 125_000  # 124999.95 -> 125000
    assert c_25k_exact == 125_000
    assert c_25k_plus_1c == 125_000  # 125000.08 -> 125000 (NOT $2,000 cliff!)
    assert c_25k_plus_1d == 125_008  # $1 over $25k earns exactly $0.08 (8%), never a cliff jump

    # Zero cliff across $75,000 boundary ($74,999.99 -> $75,000.00 -> $75,000.01 -> $75,001.00)
    c_75k_minus_1c = calculate_marginal_commission_cents(7_499_999)
    c_75k_exact = calculate_marginal_commission_cents(7_500_000)
    c_75k_plus_1c = calculate_marginal_commission_cents(7_500_001)
    c_75k_plus_1d = calculate_marginal_commission_cents(7_500_100)
    assert c_75k_minus_1c == 525_000  # 524999.92 -> 525000
    assert c_75k_exact == 525_000
    assert c_75k_plus_1c == 525_000  # 525000.12 -> 525000 (NOT $9,000 cliff!)
    assert c_75k_plus_1d == 525_012  # $1 over $75k earns exactly $0.12 (12%)

    # Cent-by-cent continuity & monotonicity sweep around both boundaries
    for boundary in (2_500_000, 7_500_000):
        prev = calculate_marginal_commission_cents(boundary - 25)
        for sales_c in range(boundary - 24, boundary + 26):
            curr = calculate_marginal_commission_cents(sales_c)
            delta = curr - prev
            assert delta in (0, 1), f"Cliff/non-monotonic step {delta} at sales_c={sales_c}"
            prev = curr


def test_refund_clawback_cross_bracket_and_excess_clawback_clamping() -> None:
    # Rep with $85,000 gross sales and $65,000 clawback -> $20,000 net (crosses 12% -> 8% -> 5%)
    # Gross comm: $25k*5% ($1,250) + $50k*8% ($4,000) + $10k*12% ($1,200) = $6,450.00 (645,000c)
    # Net comm ($20k): $20k*5% = $1,000.00 (100,000c)
    # Clawback saved: $5,450.00 (545,000c)
    rep = audit_payroll_burden(
        [
            {
                "employee_id": "REP-CROSS",
                "base_pay_usd": 4000.0,
                "gross_sales_usd": 85000.0,
                "refund_clawback_usd": 65000.0,
            },
            # Clawback exceeds gross sales -> clamps net sales to $0.00, commission to $0.00
            {
                "employee_id": "REP-CLAMP",
                "base_pay_usd": 3000.0,
                "gross_sales_usd": 10000.0,
                "refund_clawback_usd": 15000.0,
            },
        ]
    )
    _assert_full_conservation(rep)

    e_cross = rep["employees"][0]
    assert e_cross["net_commissionable_sales_cents"] == 2_000_000
    assert e_cross["gross_commission_cents"] == 645_000
    assert e_cross["net_commission_cents"] == 100_000
    assert e_cross["clawback_saved_commission_cents"] == 545_000
    assert e_cross["gross_pay_cents"] == 500_000

    e_clamp = rep["employees"][1]
    assert e_clamp["net_commissionable_sales_cents"] == 0
    assert e_clamp["gross_commission_cents"] == 50_000
    assert e_clamp["net_commission_cents"] == 0
    assert e_clamp["clawback_saved_commission_cents"] == 50_000
    assert e_clamp["gross_pay_cents"] == 300_000

    assert rep["total_net_commission_cents"] == 100_000
    assert rep["total_clawback_saved_commission_cents"] == 595_000


# ---------------------------------------------------------------------------
# 5. Exact Wage-Cap Boundary Transitions (FICA SS $168.6k & FUTA/SUTA $7k)
# ---------------------------------------------------------------------------


def test_fica_social_security_168600_wage_cap_boundary_transitions() -> None:
    cases = [
        # (ytd_prior_usd, base_pay_usd, expected_ss_taxable_c, expected_ss_c, expected_capped)
        (150_000.0, 10_000.0, 1_000_000, 62_000, False),  # Strictly below cap
        (158_600.0, 10_000.0, 1_000_000, 62_000, False),  # Lands exactly on $168,600.00
        (168_000.0, 2_000.0, 60_000, 3_720, True),  # Partial cap ($600 taxable @ 6.2% = $37.20)
        (168_599.99, 100.0, 1, 0, True),  # $0.01 remaining cap (0.062c -> 0c)
        (168_600.0, 10_000.0, 0, 0, True),  # Already exactly at cap -> $0 SS
        (210_000.0, 15_000.0, 0, 0, True),  # Already well over cap -> $0 SS
    ]
    for ytd_prior, base_pay, exp_taxable, exp_ss, exp_capped in cases:
        rep = audit_payroll_burden(
            [
                {
                    "employee_id": "SS-TEST",
                    "base_pay_usd": base_pay,
                    "ytd_wages_prior_usd": ytd_prior,
                }
            ]
        )
        _assert_full_conservation(rep)
        emp = rep["employees"][0]
        assert emp["fica_ss_taxable_cents"] == exp_taxable
        assert emp["fica_ss_cents"] == exp_ss
        assert emp["fica_ss_capped"] is exp_capped
        # Medicare (1.45%) and Workers Comp (1.2%) are NEVER capped
        gross_c = emp["gross_pay_cents"]
        expected_med = int(
            (Decimal(gross_c) * Decimal("1.45") / Decimal(100)).quantize(
                Decimal(1), rounding=ROUND_HALF_UP
            )
        )
        expected_wc = int(
            (Decimal(gross_c) * Decimal("1.2") / Decimal(100)).quantize(
                Decimal(1), rounding=ROUND_HALF_UP
            )
        )
        assert emp["fica_medicare_cents"] == expected_med
        assert emp["workers_comp_cents"] == expected_wc

    # Verify PARTIAL_CAP vs FULLY_EXEMPT_OVER_CAP event labeling
    rep_partial = audit_payroll_burden(
        [{"employee_id": "P", "base_pay_usd": 2000.0, "ytd_wages_prior_usd": 168000.0}]
    )
    ss_events_p = [e for e in rep_partial["tax_cap_events"] if e["tax"] == "FICA_SS"]
    assert len(ss_events_p) == 1
    assert ss_events_p[0]["cap_status"] == "PARTIAL_CAP"
    assert ss_events_p[0]["cap_exempt_wages_cents"] == 140_000

    rep_over = audit_payroll_burden(
        [{"employee_id": "O", "base_pay_usd": 2000.0, "ytd_wages_prior_usd": 170000.0}]
    )
    ss_events_o = [e for e in rep_over["tax_cap_events"] if e["tax"] == "FICA_SS"]
    assert len(ss_events_o) == 1
    assert ss_events_o[0]["cap_status"] == "FULLY_EXEMPT_OVER_CAP"
    assert ss_events_o[0]["cap_exempt_wages_cents"] == 200_000


def test_futa_suta_7000_wage_cap_boundary_transitions() -> None:
    cases = [
        # (ytd_prior_usd, base_pay_usd, expected_futa_taxable_c, expected_futa_c, expected_capped)
        (0.0, 3_000.0, 300_000, 10_200, False),  # Fully taxable ($102.00)
        (5_000.0, 2_000.0, 200_000, 6_800, False),  # Lands exactly on $7,000.00
        (6_500.0, 2_000.0, 50_000, 1_700, True),  # Partial cap ($500 taxable @ 3.4% = $17.00)
        (7_000.0, 2_000.0, 0, 0, True),  # Exactly at cap -> $0 FUTA/SUTA
        (25_000.0, 4_000.0, 0, 0, True),  # Over cap -> $0 FUTA/SUTA
    ]
    for ytd_prior, base_pay, exp_taxable, exp_futa, exp_capped in cases:
        rep = audit_payroll_burden(
            [
                {
                    "employee_id": "FUTA-TEST",
                    "base_pay_usd": base_pay,
                    "ytd_wages_prior_usd": ytd_prior,
                }
            ]
        )
        _assert_full_conservation(rep)
        emp = rep["employees"][0]
        assert emp["futa_suta_taxable_cents"] == exp_taxable
        assert emp["futa_suta_cents"] == exp_futa
        assert emp["futa_suta_capped"] is exp_capped


def test_exact_round_half_up_cent_precision() -> None:
    # Choose gross pay = $150.00 (15,000c) and $10.00 (1,000c) to test .5 cent ties:
    # For gross = $10.00 (1,000c):
    #   Medicare 1.45% of 1,000c = 14.5c -> ROUND_HALF_UP = 15c (banker's rounding would give 14c!)
    # For gross = $30.00 (3,000c):
    #   Medicare 1.45% of 3,000c = 43.5c -> ROUND_HALF_UP = 44c
    rep = audit_payroll_burden(
        [
            {"employee_id": "TIE-1", "base_pay_usd": 10.0, "ytd_wages_prior_usd": 10000.0},
            {"employee_id": "TIE-2", "base_pay_usd": 30.0, "ytd_wages_prior_usd": 10000.0},
        ]
    )
    _assert_full_conservation(rep)
    assert rep["employees"][0]["fica_medicare_cents"] == 15
    assert rep["employees"][1]["fica_medicare_cents"] == 44


# ---------------------------------------------------------------------------
# 6. LER, Zero-Denominator Safety & Status Thresholds
# ---------------------------------------------------------------------------


def test_zero_revenue_zero_direct_labor_zero_fte_and_negative_gp_safety() -> None:
    # Zero revenue + zero direct labor -> payroll_pct_of_revenue is None, LER is None
    rep_no_rev = audit_payroll_burden(
        [
            {
                "employee_id": "IND-1",
                "department": "ADMIN",
                "fte": 1.0,
                "is_direct_labor": False,
                "base_pay_usd": 5000.0,
            }
        ],
        net_revenue_usd=0.0,
        gross_profit_usd=50000.0,
    )
    _assert_no_nonfinite_floats(rep_no_rev)
    _assert_full_conservation(rep_no_rev)
    assert rep_no_rev["payroll_pct_of_revenue"] is None
    assert rep_no_rev["direct_labor_cents"] == 0
    assert rep_no_rev["labor_efficiency_ratio"] is None
    assert rep_no_rev["revenue_per_fte_usd"] == 0.0
    assert rep_no_rev["status"] == "HEALTHY"

    # Zero FTE (e.g., commission-only contractor/0-FTE line) -> revenue_per_fte_usd is None
    rep_zero_fte = audit_payroll_burden(
        [
            {
                "employee_id": "ZERO-FTE",
                "fte": 0.0,
                "is_direct_labor": True,
                "base_pay_usd": 2000.0,
            }
        ],
        net_revenue_usd=50000.0,
        gross_profit_usd=-4000.0,  # Negative gross profit is valid & produces negative finite LER
    )
    _assert_no_nonfinite_floats(rep_zero_fte)
    _assert_full_conservation(rep_zero_fte)
    assert rep_zero_fte["total_fte"] == 0.0
    assert rep_zero_fte["revenue_per_fte_usd"] is None
    assert rep_zero_fte["payroll_cost_per_fte_usd"] is None
    assert rep_zero_fte["labor_efficiency_ratio"] is not None
    assert rep_zero_fte["labor_efficiency_ratio"] < 0.0


def test_status_thresholds_exact_20_and_25_percent_boundaries() -> None:
    # Single employee with ytd_prior = $200,000 (SS & FUTA exempt) -> only Med 1.45% + WC 1.2% = 2.65%
    # base_pay = $10,000.00 -> burden = $145.00 + $120.00 = $265.00 -> fully_loaded = $10,265.00
    emp = [
        {
            "employee_id": "BOUND",
            "base_pay_usd": 10000.0,
            "ytd_wages_prior_usd": 200000.0,
        }
    ]
    # Exact 20.00%: net_revenue = $51,325.00 -> 10,265 / 51,325 == 20.00% -> HEALTHY
    rep_20 = audit_payroll_burden(emp, net_revenue_usd=51325.0)
    assert rep_20["payroll_pct_of_revenue"] == 20.0
    assert rep_20["status"] == "HEALTHY"

    # Slightly above 20%: net_revenue = $51,320.00 -> > 20% -> WATCH
    rep_20_plus = audit_payroll_burden(emp, net_revenue_usd=51320.0)
    assert rep_20_plus["status"] == "WATCH"

    # Exact 25.00%: net_revenue = $41,060.00 -> 10,265 / 41,060 == 25.00% -> WATCH
    rep_25 = audit_payroll_burden(emp, net_revenue_usd=41060.0)
    assert rep_25["payroll_pct_of_revenue"] == 25.0
    assert rep_25["status"] == "WATCH"

    # Slightly above 25%: net_revenue = $41,059.00 -> > 25% -> LABOR_RATIO_ALERT
    rep_25_plus = audit_payroll_burden(emp, net_revenue_usd=41059.0)
    assert rep_25_plus["status"] == "LABOR_RATIO_ALERT"


def test_empty_roster_no_data_in_both_dict_and_list_modes() -> None:
    for payload in ([], {}, {"shop": "Quiet Shop", "period_label": "2026-11", "employees": []}):
        rep = audit_payroll_burden(payload)
        _assert_no_nonfinite_floats(rep)
        _assert_full_conservation(rep)
        assert rep["status"] == "NO_DATA"
        assert rep["employee_count"] == 0
        assert rep["total_fte"] == 0.0
        assert rep["total_gross_pay_cents"] == 0
        assert rep["total_employer_burden_cents"] == 0
        assert rep["total_fully_loaded_cents"] == 0
        assert rep["effective_burden_pct"] == 0.0
        assert rep["payroll_pct_of_revenue"] is None
        assert rep["labor_efficiency_ratio"] is None
        assert rep["revenue_per_fte_usd"] is None
        assert rep["accrual_journal"]["entry_count"] == 0
        assert rep["accrual_journal"]["balanced"] is True


# ---------------------------------------------------------------------------
# 7. Flat-List Input, Kwarg Overrides, Cents Inputs & Department Rollup
# ---------------------------------------------------------------------------


def test_flat_list_input_kwarg_overrides_cents_keys_and_department_rollup() -> None:
    # Support flat list, `*_cents` keys, lowercase/messy department names, and kwarg overrides
    employees = [
        {
            "employee_id": "A1",
            "name": "Alpha",
            "department": "  sales ",
            "fte": 1.0,
            "is_direct_labor": False,
            "base_pay_cents": 400_000,
            "gross_sales_cents": 3_000_000,
            "refund_clawback_cents": 200_000,
            "benefits_match_cents": 50_000,
            "ytd_wages_prior_cents": 5_000_000,
        },
        {
            "employee_id": "B1",
            "name": "Beta",
            "department": "Fulfillment",
            "fte": 1.0,
            "is_direct_labor": True,
            "base_pay_usd": 3500.0,
            "overtime_pay_usd": 500.0,
            "benefits_match_usd": 300.0,
            "ytd_wages_prior_usd": 20000.0,
        },
        {
            "employee_id": "A2",
            "name": "Gamma",
            "department": "SALES",
            "fte": 0.5,
            "is_direct_labor": False,
            "base_pay_usd": 2500.0,
            "ytd_wages_prior_usd": 10000.0,
        },
    ]
    rep = audit_payroll_burden(
        employees,
        net_revenue_usd=100000.0,
        gross_profit_usd=60000.0,
        shop="Override Shop",
    )
    _assert_full_conservation(rep)
    assert rep["shop"] == "Override Shop"
    assert rep["net_revenue_cents"] == 10_000_000
    assert rep["gross_profit_cents"] == 6_000_000
    assert len(rep["by_department"]) == 2
    # SALES (2 employees) > FULFILLMENT (1 employee) -> sorted descending by fully_loaded_cents
    assert [d["department"] for d in rep["by_department"]] == ["SALES", "FULFILLMENT"]
    assert rep["by_department"][0]["employee_count"] == 2
    assert rep["by_department"][0]["fte"] == 1.5
    assert rep["by_department"][1]["direct_labor_headcount"] == 1

    # Dict wrapper kwarg overrides beat embedded dict metadata
    demo = make_demo_payroll_roster(seed=42, shop="Original Shop")
    overridden = audit_payroll_burden(
        demo,
        net_revenue_usd=250000.0,
        gross_profit_usd=150000.0,
        shop="New Shop",
    )
    _assert_full_conservation(overridden)
    assert overridden["shop"] == "New Shop"
    assert overridden["net_revenue_usd"] == 250000.0
    assert overridden["gross_profit_usd"] == 150000.0
    assert overridden["status"] == "HEALTHY"  # $42,543.86 / $250,000 = 17.02%


def test_roster_alias_key_and_custom_tiers_and_tax_overrides() -> None:
    payload = {
        "shop": "Custom Plan Co",
        "period_label": "2026-12",
        "roster": [
            {
                "employee_id": "C1",
                "base_pay_usd": 3000.0,
                "gross_sales_usd": 20000.0,
                "ytd_wages_prior_usd": 0.0,
            }
        ],
    }
    custom_tiers = (
        (0, 1_000_000, Decimal("10.0")),
        (1_000_000, None, Decimal("15.0")),
    )
    custom_taxes: dict[str, Decimal | int] = {
        "fica_ss_rate_pct": Decimal("6.2"),
        "fica_ss_wage_cap_cents": 100_000,  # $1,000 custom cap
        "futa_suta_rate_pct": Decimal("5.0"),
        "futa_suta_wage_cap_cents": 200_000,  # $2,000 custom cap
    }
    rep = audit_payroll_burden(
        payload,
        commission_tiers=custom_tiers,
        tax_defaults=custom_taxes,
    )
    _assert_full_conservation(rep)
    emp = rep["employees"][0]
    # $10k @ 10% ($1,000) + $10k @ 15% ($1,500) = $2,500.00
    assert emp["net_commission_cents"] == 250_000
    assert emp["gross_pay_cents"] == 550_000
    # SS capped at $1,000 -> $62.00; FUTA capped at $2,000 @ 5% -> $100.00
    assert emp["fica_ss_cents"] == 6_200
    assert emp["futa_suta_cents"] == 10_000


# ---------------------------------------------------------------------------
# 8. Strict Input Validation & Non-Mutation Guarantees
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_val",
    [float("nan"), float("inf"), float("-inf"), True, False, -1.0, -0.01, "not-a-number", ""],
)
def test_strict_validation_rejects_bad_employee_numeric_fields(bad_val: Any) -> None:
    nonneg_fields = (
        "base_pay_usd",
        "overtime_pay_usd",
        "gross_sales_usd",
        "refund_clawback_usd",
        "benefits_match_usd",
        "ytd_wages_prior_usd",
        "fte",
    )
    for field in nonneg_fields:
        row: dict[str, Any] = {"employee_id": "BAD", field: bad_val}
        with pytest.raises(ValueError):
            audit_payroll_burden([row])


@pytest.mark.parametrize(
    "bad_val",
    [float("nan"), float("inf"), float("-inf"), True, False, -100.0, "abc"],
)
def test_strict_validation_rejects_bad_net_revenue(bad_val: Any) -> None:
    with pytest.raises(ValueError):
        audit_payroll_burden([], net_revenue_usd=bad_val)
    with pytest.raises(ValueError):
        audit_payroll_burden({"employees": [], "net_revenue_usd": bad_val})


@pytest.mark.parametrize("bad_gp", [float("nan"), float("inf"), float("-inf"), True, False, "xyz"])
def test_strict_validation_rejects_nonfinite_or_bool_gross_profit(bad_gp: Any) -> None:
    with pytest.raises(ValueError):
        audit_payroll_burden([], gross_profit_usd=bad_gp)
    with pytest.raises(ValueError):
        audit_payroll_burden({"employees": [], "gross_profit_usd": bad_gp})


def test_strict_validation_rejects_malformed_containers_direct_labor_and_tiers() -> None:
    for bad_root in (None, 123, "employees", True):
        with pytest.raises(ValueError):
            audit_payroll_burden(bad_root)  # type: ignore[arg-type]

    with pytest.raises(ValueError):
        audit_payroll_burden({"employees": "not-a-list"})

    with pytest.raises(ValueError):
        audit_payroll_burden(["not-a-dict"])  # type: ignore[list-item]

    for bad_flag in ("yes", 1, 0, "true"):
        with pytest.raises(ValueError):
            audit_payroll_burden([{"employee_id": "E1", "is_direct_labor": bad_flag}])

    # Invalid custom commission tiers (non-contiguous, empty, negative rate, None before end)
    with pytest.raises(ValueError):
        audit_payroll_burden([], commission_tiers=())
    with pytest.raises(ValueError):
        audit_payroll_burden([], commission_tiers=((100, None, Decimal("5.0")),))
    with pytest.raises(ValueError):
        audit_payroll_burden(
            [],
            commission_tiers=((0, None, Decimal("5.0")), (100, None, Decimal("8.0"))),
        )
    with pytest.raises(ValueError):
        audit_payroll_burden([], commission_tiers=((0, None, Decimal("-1.0")),))

    # Invalid custom tax defaults
    with pytest.raises(ValueError):
        audit_payroll_burden([], tax_defaults="bad")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        audit_payroll_burden([], tax_defaults={"fica_ss_rate_pct": Decimal("105.0")})
    with pytest.raises(ValueError):
        audit_payroll_burden([], tax_defaults={"fica_ss_wage_cap_cents": -1})


def test_strict_non_mutation_of_inputs_and_reports() -> None:
    demo_dict = make_demo_payroll_roster(seed=42, shop="Immutable Shop")
    dict_snap = copy.deepcopy(demo_dict)
    report = audit_payroll_burden(demo_dict)
    assert demo_dict == dict_snap

    emp_list = copy.deepcopy(demo_dict["employees"])
    list_snap = copy.deepcopy(emp_list)
    _ = audit_payroll_burden(emp_list, net_revenue_usd=148000.0, gross_profit_usd=92500.0)
    assert emp_list == list_snap

    report_snap = copy.deepcopy(report)
    _ = render_payroll_terminal(report)
    _ = render_payroll_markdown(report)
    assert report == report_snap


# ---------------------------------------------------------------------------
# 9. 60-Trial Randomized Conservation, Journal & Monotonicity Fuzz Proof
# ---------------------------------------------------------------------------


def test_60_trial_randomized_conservation_journal_and_monotonicity_fuzz() -> None:
    rng = random.Random(202607)
    departments = ["OPERATIONS", "SALES", "MARKETING", "FULFILLMENT", "SUPPORT", "ENGINEERING"]

    for trial in range(60):
        n_emps = rng.randint(1, 14)
        employees: list[dict[str, Any]] = []
        for idx in range(n_emps):
            gross_sales_c = rng.choice([0, 0, rng.randint(100_000, 12_000_000)])
            clawback_c = rng.randint(0, int(gross_sales_c * 1.2)) if gross_sales_c > 0 else 0
            # Deliberately sample prior YTD around both wage caps ($7k and $168.6k)
            ytd_choice = rng.choice(
                [
                    0,
                    rng.randint(0, 699_999),
                    700_000,
                    rng.randint(700_001, 16_000_000),
                    rng.randint(16_000_000, 16_859_999),
                    16_860_000,
                    rng.randint(16_860_001, 22_000_000),
                ]
            )
            employees.append(
                {
                    "employee_id": f"F{trial:02d}-{idx:02d}",
                    "name": f"Employee {idx}",
                    "role": "Role",
                    "department": rng.choice(departments),
                    "fte": rng.choice([0.0, 0.25, 0.5, 0.75, 1.0]),
                    "is_direct_labor": rng.choice([True, False]),
                    "base_pay_usd": round(rng.randint(0, 1_500_000) / 100.0, 2),
                    "overtime_pay_usd": round(rng.randint(0, 250_000) / 100.0, 2),
                    "gross_sales_usd": round(gross_sales_c / 100.0, 2),
                    "refund_clawback_usd": round(clawback_c / 100.0, 2),
                    "benefits_match_usd": round(rng.randint(0, 150_000) / 100.0, 2),
                    "ytd_wages_prior_usd": round(ytd_choice / 100.0, 2),
                    "citation": f"[payroll:{idx + 2}]",
                }
            )

        net_rev = rng.choice([0.0, round(rng.randint(5_000_000, 40_000_000) / 100.0, 2)])
        gross_profit = round(rng.randint(-2_000_000, 25_000_000) / 100.0, 2)

        payload = {
            "shop": f"Fuzz Shop {trial}",
            "period_label": "2026-11",
            "net_revenue_usd": net_rev,
            "gross_profit_usd": gross_profit,
            "employees": employees,
        }
        snap = copy.deepcopy(payload)
        rep = audit_payroll_burden(payload)

        assert payload == snap
        _assert_no_nonfinite_floats(rep)
        _assert_full_conservation(rep)

        # Verify wage-cap bounds for every employee
        for emp in rep["employees"]:
            assert 0 <= emp["fica_ss_taxable_cents"] <= emp["gross_pay_cents"]
            assert emp["fica_ss_taxable_cents"] <= max(
                0, 16_860_000 - emp["ytd_wages_prior_cents"]
            )
            assert 0 <= emp["futa_suta_taxable_cents"] <= emp["gross_pay_cents"]
            assert emp["futa_suta_taxable_cents"] <= max(
                0, 700_000 - emp["ytd_wages_prior_cents"]
            )
            assert emp["fully_loaded_cents"] >= emp["gross_pay_cents"]

        # Verify clawback monotonicity: adding +$500 refund clawback never increases commission
        mutated = copy.deepcopy(payload)
        mutated["employees"][0]["refund_clawback_usd"] = round(
            mutated["employees"][0]["refund_clawback_usd"] + 500.0, 2
        )
        rep_more_claw = audit_payroll_burden(mutated)
        assert (
            rep_more_claw["employees"][0]["net_commission_cents"]
            <= rep["employees"][0]["net_commission_cents"]
        )
        assert (
            rep_more_claw["employees"][0]["clawback_saved_commission_cents"]
            >= rep["employees"][0]["clawback_saved_commission_cents"]
        )


# ---------------------------------------------------------------------------
# 10. Terminal & Markdown Renderers (Formatting, Pipe-Safety & Resilience)
# ---------------------------------------------------------------------------


def test_render_payroll_terminal_demo_and_no_data() -> None:
    report = audit_payroll_burden(make_demo_payroll_roster(seed=42, shop="Northstar Craft"))
    term = render_payroll_terminal(report)

    assert "OMNI-ONE EMPLOYER PAYROLL BURDEN, COMMISSIONS & LER ENGINE" in term
    assert "Northstar Craft" in term
    assert "LABOR_RATIO_ALERT" in term
    assert "VERIFIED (0c drift)" in term
    assert "BALANCED ($42,543.86)" in term
    assert "$36,552.00" in term
    assert "$5,991.86" in term
    assert "$42,543.86" in term
    assert "16.39%" in term
    assert "28.75%" in term
    assert "9.33x" in term
    assert "EMP-001" in term
    assert "EMP-006" in term
    assert "SS_CAP_HIT" in term
    assert "FUTA_CAP_HIT" in term
    assert "DIRECT_LABOR" in term
    assert "6100" in term
    assert "6110" in term
    assert "6120" in term
    assert "2100" in term
    assert "2110" in term
    assert "[payroll:2]" in term

    empty_term = render_payroll_terminal(audit_payroll_burden([]))
    assert "NO_DATA" in empty_term
    assert "No payroll roster employees provided." in empty_term

    # Lenient resilience on empty/minimal dict
    minimal_term = render_payroll_terminal({})
    assert "NO_DATA" in minimal_term


def test_render_payroll_markdown_demo_pipe_sanitization_and_no_data() -> None:
    roster = {
        "shop": "Craft | Goods\nWholesale",
        "period_label": "2026-11\nQ4",
        "net_revenue_usd": 100000.0,
        "gross_profit_usd": 65000.0,
        "employees": [
            {
                "employee_id": "EMP|1",
                "name": "Alex | River\nSmith",
                "role": "Sales | Lead\r\nWest",
                "department": "SALES | B2B",
                "fte": 1.0,
                "is_direct_labor": False,
                "base_pay_usd": 5000.0,
                "gross_sales_usd": 40000.0,
                "refund_clawback_usd": 2000.0,
                "benefits_match_usd": 400.0,
                "ytd_wages_prior_usd": 40000.0,
                "citation": "[payroll:2]",
            }
        ],
    }
    report = audit_payroll_burden(roster)
    md = render_payroll_markdown(report)

    assert "## Omni-One Employer Payroll Burden, Tiered Commissions & LER Engine:" in md
    assert "Craft \\| Goods Wholesale" in md
    assert "Alex \\| River Smith" in md
    assert "Sales \\| Lead West" in md
    assert "SALES \\| B2B" in md
    assert "### 1. Employee Payroll Burden Register" in md
    assert "### 2. Marginal Commissions & Refund Clawbacks" in md
    assert "### 3. Department Payroll Rollup" in md
    assert "### 4. Balanced Double-Entry Payroll Accrual Journal" in md
    assert "VERIFIED (`0` cents drift)" in md
    assert "BALANCED" in md

    # Ensure no unescaped newline broke any Markdown table row
    for line in md.splitlines():
        if line.startswith("|"):
            assert line.endswith("|")

    empty_md = render_payroll_markdown(audit_payroll_burden([]))
    assert "NO_DATA" in empty_md
    assert "_No payroll roster employees provided._" in empty_md

    # Lenient resilience on empty/minimal dict
    minimal_md = render_payroll_markdown({})
    assert "NO_DATA" in minimal_md


def test_summary_single_line_sanitization() -> None:
    report = audit_payroll_burden(
        {
            "shop": "Line1\nLine2\r\nLine3",
            "period_label": "2026-11\nPeriod",
            "employees": [{"employee_id": "E1", "base_pay_usd": 3000.0}],
        }
    )
    assert "\n" not in report["summary"]
    assert "\r" not in report["summary"]
    assert "\n" not in report["shop"]
    assert "\n" not in report["period_label"]


def test_commission_brackets_audit_trail_conserves_employee_commission() -> None:
    # $100,000 net commissionable sales spans all 3 default tiers
    rep = audit_payroll_burden(
        [
            {
                "employee_id": "TOP-REP",
                "base_pay_usd": 6000.0,
                "gross_sales_usd": 105000.0,
                "refund_clawback_usd": 5000.0,
            }
        ]
    )
    _assert_full_conservation(rep)
    emp = rep["employees"][0]
    brackets = emp["commission_brackets"]
    assert len(brackets) == 3
    assert [b["taxable_sales_cents"] for b in brackets] == [2_500_000, 5_000_000, 2_500_000]
    assert [b["commission_cents"] for b in brackets] == [125_000, 400_000, 300_000]
    assert sum(b["commission_cents"] for b in brackets) == emp["net_commission_cents"]
    assert emp["net_commission_cents"] == 825_000
    assert emp["effective_commission_rate_pct"] == 8.25


def test_demo_tax_cap_events_capture_ss_and_futa_partial_caps() -> None:
    rep = audit_payroll_burden(make_demo_payroll_roster(seed=42))
    events = rep["tax_cap_events"]

    ss_events = [e for e in events if e["tax"] == "FICA_SS"]
    assert len(ss_events) == 1
    assert ss_events[0]["employee_id"] == "EMP-001"
    assert ss_events[0]["cap_status"] == "PARTIAL_CAP"
    assert ss_events[0]["taxable_wages_cents"] == 460_000
    assert ss_events[0]["cap_exempt_wages_cents"] == 490_000
    assert ss_events[0]["tax_cents"] == 28_520
    assert ss_events[0]["cap_tax_savings_cents"] == 30_380  # $589.00 - $285.20

    futa_partial = [
        e for e in events if e["tax"] == "FUTA_SUTA" and e["cap_status"] == "PARTIAL_CAP"
    ]
    assert len(futa_partial) == 1
    assert futa_partial[0]["employee_id"] == "EMP-006"
    assert futa_partial[0]["taxable_wages_cents"] == 120_000
    assert futa_partial[0]["cap_exempt_wages_cents"] == 100_000
    assert futa_partial[0]["tax_cents"] == 4_080
    assert futa_partial[0]["cap_tax_savings_cents"] == 3_400  # $74.80 - $40.80


def test_string_currency_and_decimal_inputs_with_none_defaults() -> None:
    rep = audit_payroll_burden(
        {
            "shop": "String Dollar Co",
            "net_revenue_usd": "$120,000.00",
            "gross_profit_usd": Decimal("75000.50"),
            "employees": [
                {
                    "employee_id": "STR-1",
                    "base_pay_usd": "$4,250.50",
                    "overtime_pay_usd": Decimal("350.25"),
                    "gross_sales_usd": "$30,000.00",
                    "refund_clawback_usd": "$1,000.00",
                    "benefits_match_usd": "$500.00",
                    "ytd_wages_prior_usd": "$50,000.00",
                    "fte": None,
                    "is_direct_labor": None,
                }
            ],
        }
    )
    _assert_full_conservation(rep)
    _assert_no_nonfinite_floats(rep)
    emp = rep["employees"][0]
    assert emp["fte"] == 1.0
    assert emp["is_direct_labor"] is False
    assert emp["base_pay_cents"] == 425_050
    assert emp["overtime_pay_cents"] == 35_025
    assert emp["net_commissionable_sales_cents"] == 2_900_000
    assert emp["net_commission_cents"] == 157_000  # $1,250 + $320


def test_zero_gross_pay_benefits_only_employee_balances_journal() -> None:
    # Employee on unpaid leave who still receives employer health benefit contribution
    rep = audit_payroll_burden(
        [
            {
                "employee_id": "LEAVE-1",
                "base_pay_usd": 0.0,
                "benefits_match_usd": 650.0,
            }
        ],
        net_revenue_usd=50000.0,
    )
    _assert_full_conservation(rep)
    assert rep["total_gross_pay_cents"] == 0
    assert rep["total_employer_burden_cents"] == 65_000
    assert rep["total_fully_loaded_cents"] == 65_000
    assert rep["effective_burden_pct"] == 0.0
    assert rep["employees"][0]["effective_burden_pct"] == 0.0
    codes = {line["account_code"] for line in rep["accrual_journal"]["entries"]}
    assert codes == {"6120", "2110"}


def test_department_rollup_deterministic_alphabetical_tie_break() -> None:
    rep = audit_payroll_burden(
        [
            {"employee_id": "E1", "department": "ZEBRA", "base_pay_usd": 4000.0},
            {"employee_id": "E2", "department": "ALPHA", "base_pay_usd": 4000.0},
            {"employee_id": "E3", "department": "MIDDLE", "base_pay_usd": 4000.0},
        ]
    )
    _assert_full_conservation(rep)
    assert [d["department"] for d in rep["by_department"]] == ["ALPHA", "MIDDLE", "ZEBRA"]


def test_default_utc_period_label_when_omitted() -> None:
    rep = audit_payroll_burden([{"employee_id": "E1", "base_pay_usd": 3000.0}])
    _assert_full_conservation(rep)
    parts = rep["period_label"].split("-")
    assert len(parts) == 2
    assert len(parts[0]) == 4 and parts[0].isdigit()
    assert len(parts[1]) == 2 and parts[1].isdigit()

