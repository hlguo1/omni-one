"""Comprehensive unit tests for Deterministic Debt Schedule, Credit-Facility & Bank Covenant Engine (`debt-1.0`)."""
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

from omni_one.core.proof import hash_leaf as vcp_hash_leaf
from omni_one.core.proof import hash_node as vcp_hash_node
from omni_one.core.proof import merkle_root as vcp_merkle_root
from omni_one.packs import debt_covenants as dc
from omni_one.packs.debt_covenants import (
    ALERT_CODES,
    COVENANT_CODES,
    DEBT_CHART_OF_ACCOUNTS,
    DEBT_COVENANTS_STATUSES,
    FACILITY_TYPES,
    SCHEMA_VERSION,
    audit_debt_covenants,
    demo_debt_covenants_payload,
    format_debt_covenants_markdown,
)

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")

_REQUIRED_TOP_LEVEL_KEYS = {
    "schema_version",
    "shop_name",
    "period",
    "generated_at",
    "sofr_shock_bps",
    "status",
    "summary",
    "summary_text",
    "portfolio_summary",
    "facilities",
    "covenant_results",
    "rate_shock_scenarios",
    "journal_entries",
    "total_debits_usd",
    "total_credits_usd",
    "alerts",
    "amortization_conservation_verified",
    "debt_service_conservation_verified",
    "journal_balanced",
    "debt_merkle_root",
    "rendered_markdown",
}

_REQUIRED_PORTFOLIO_KEYS = {
    "total_debt_usd",
    "total_debt_cents",
    "weighted_avg_rate_pct",
    "annual_principal_usd",
    "annual_interest_usd",
    "annual_fees_usd",
    "annual_debt_service_usd",
    "revolver_availability_usd",
    "ebitda_usd",
    "ebitda_cushion_usd",
    "dscr",
    "fccr",
    "leverage_ratio",
    "current_ratio",
    "cash_usd",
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


def _assert_all_conservation_invariants(res: dict[str, Any]) -> None:
    """Assert ALL 4 exact integer-cent mathematical conservation invariants (0c drift)."""
    assert res["amortization_conservation_verified"] is True
    assert res["debt_service_conservation_verified"] is True
    assert res["journal_balanced"] is True

    ps = res["portfolio_summary"]
    facilities = res["facilities"]

    # 1. Total debt exact sum of facility opening principals
    assert ps["total_debt_cents"] == sum(f["opening_principal_cents"] for f in facilities)

    # 2. Exact annual debt service decomposition
    assert ps["annual_debt_service_cents"] == (
        ps["annual_principal_cents"] + ps["annual_interest_cents"] + ps["annual_fees_cents"]
    )
    assert ps["annual_debt_service_cents"] == sum(f["annual_debt_service_cents"] for f in facilities)
    assert ps["annual_principal_cents"] == sum(f["annual_principal_cents"] for f in facilities)
    assert ps["annual_interest_cents"] == sum(f["annual_interest_cents"] for f in facilities)
    assert ps["annual_fees_cents"] == sum(f["annual_fees_cents"] for f in facilities)

    # 3. Exact per-facility amortization & row conservation
    for fac in facilities:
        assert fac["schedule_conservation_verified"] is True
        sched = fac["amortization_schedule"]
        for i, row in enumerate(sched):
            assert row["opening_balance_cents"] - row["principal_cents"] == row["ending_balance_cents"]
            assert row["payment_cents"] == row["principal_cents"] + row["interest_or_fee_cents"]
            assert row["interest_or_fee_cents"] == row["interest_cents"] + row["fee_cents"]
            if i > 0:
                assert row["opening_balance_cents"] == sched[i - 1]["ending_balance_cents"]
        if fac["facility_type"] in ("TERM_LOAN", "RBF", "EQUIPMENT_LEASE"):
            assert sum(r["principal_cents"] for r in sched) == fac["opening_principal_cents"]
            if fac["opening_principal_cents"] > 0:
                assert sched[-1]["ending_balance_cents"] == 0
            if fac["facility_type"] == "RBF":
                assert sum(r["fee_cents"] for r in sched) == fac["total_fee_cents"]
                assert sum(r["payment_cents"] for r in sched) == fac["total_payback_cents"]

    # 4. Exact balanced CPA journal
    entries = res["journal_entries"]
    sum_dr = sum(e["debit_cents"] for e in entries)
    sum_cr = sum(e["credit_cents"] for e in entries)
    assert sum_dr == sum_cr == res["total_debits_cents"] == res["total_credits_cents"]
    assert res["total_debits_usd"] == res["total_credits_usd"]


def _make_healthy_payload() -> dict[str, Any]:
    """Return a clean COMPLIANT portfolio with comfortable covenant headroom."""
    return {
        "shop_name": "Healthy Commerce Co",
        "period": "2026-Q4",
        "financial_metrics": {
            "ebitda_usd": 900_000.00,
            "cash_usd": 450_000.00,
            "current_assets_usd": 950_000.00,
            "current_liabilities_usd": 400_000.00,
            "capex_usd": 50_000.00,
            "cash_taxes_usd": 60_000.00,
            "monthly_gmv_usd": 300_000.00,
            "base_sofr_pct": 4.75,
        },
        "facilities": [
            {
                "facility_id": "TERM-01",
                "name": "Senior Term Loan",
                "lender": "Regional Bank",
                "facility_type": "TERM_LOAN",
                "opening_principal_usd": 500_000.00,
                "rate_type": "FIXED",
                "annual_rate_pct": 7.50,
                "remaining_months": 48,
            },
            {
                "facility_id": "REV-01",
                "name": "Working Capital Revolver",
                "lender": "Regional Bank",
                "facility_type": "REVOLVER",
                "commitment_usd": 400_000.00,
                "borrowing_base_usd": 350_000.00,
                "drawn_balance_usd": 100_000.00,
                "rate_type": "FLOATING",
                "spread_bps": 275,
                "undrawn_fee_bps": 35,
            },
        ],
    }


# ---------------------------------------------------------------------------
# 1. Public API, Constants, Pure Stdlib & Python 3.10-3.12 Hygiene
# ---------------------------------------------------------------------------


def test_public_api_constants_and_exports() -> None:
    assert SCHEMA_VERSION == "debt-1.0"
    assert set(DEBT_COVENANTS_STATUSES) == {"COMPLIANT", "COVENANT_WATCH", "COVENANT_BREACH"}
    assert set(FACILITY_TYPES) == {"TERM_LOAN", "REVOLVER", "RBF", "EQUIPMENT_LEASE"}
    assert set(ALERT_CODES) == {
        "COVENANT_BREACH",
        "COVENANT_HEADROOM_TIGHT",
        "HIGH_EFFECTIVE_APR_RBF",
        "FLOATING_RATE_EXPOSURE",
        "BORROWING_BASE_OVERDRAW",
    }
    assert set(COVENANT_CODES) == {
        "DSCR",
        "FCCR",
        "LEVERAGE_RATIO",
        "MIN_LIQUIDITY",
        "CURRENT_RATIO",
    }
    assert {"1000", "2150", "2160", "2170", "2180", "7100", "7110"} == set(
        DEBT_CHART_OF_ACCOUNTS.keys()
    )
    assert {
        "SCHEMA_VERSION",
        "demo_debt_covenants_payload",
        "audit_debt_covenants",
        "format_debt_covenants_markdown",
    }.issubset(set(dc.__all__))


def test_pure_stdlib_only_zero_type_ignore_and_py310_utc_hygiene() -> None:
    src_path = Path(dc.__file__).resolve()
    src_text = src_path.read_text(encoding="utf-8")

    # Zero type: ignore comments anywhere
    assert "type: ignore" not in src_text
    # Python 3.10-3.12 UTC hygiene: NEVER datetime.UTC or datetime.utcnow
    assert "datetime.UTC" not in src_text
    assert "utcnow(" not in src_text
    assert "timezone.utc" in src_text

    # Every import must belong to Python standard library
    tree = ast.parse(src_text)
    stdlib_names = set(sys.stdlib_module_names)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                assert top in stdlib_names, f"Non-stdlib import found: {alias.name}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            assert top in stdlib_names, f"Non-stdlib import-from found: {node.module}"


def test_merkle_primitives_match_vcp_rfc6962_exactly() -> None:
    samples = ['{"a":1}', '{"b":2}', '{"c":3}']
    dc_leaves = [dc._hash_leaf(s) for s in samples]
    vcp_leaves = [vcp_hash_leaf(s) for s in samples]
    assert dc_leaves == vcp_leaves
    assert dc._hash_node(dc_leaves[0], dc_leaves[1]) == vcp_hash_node(vcp_leaves[0], vcp_leaves[1])
    assert dc._merkle_root(dc_leaves) == vcp_merkle_root(vcp_leaves)


def test_top_level_contract_keys_and_no_nonfinite_floats() -> None:
    res = audit_debt_covenants(demo=True)
    assert _REQUIRED_TOP_LEVEL_KEYS.issubset(set(res.keys()))
    assert _REQUIRED_PORTFOLIO_KEYS.issubset(set(res["portfolio_summary"].keys()))
    assert res["schema_version"] == "debt-1.0"
    assert res["deterministic"] is True
    assert res["offline"] is True
    assert res["free"] is True
    assert _HEX64_RE.match(res["debt_merkle_root"])
    # generated_at must parse as ISO-8601 UTC timestamp
    dt = datetime.fromisoformat(res["generated_at"])
    assert dt.tzinfo is not None
    _assert_no_nonfinite_floats(res)


# ---------------------------------------------------------------------------
# 2. Demo Golden Metrics & 4-Facility Full Verification
# ---------------------------------------------------------------------------


def test_demo_payload_structure_and_defaults() -> None:
    payload = demo_debt_covenants_payload()
    fm = payload["financial_metrics"]
    assert fm["ebitda_usd"] == 480_000.00
    assert fm["cash_usd"] == 245_000.00
    assert fm["current_assets_usd"] == 610_000.00
    assert fm["current_liabilities_usd"] == 420_000.00
    assert fm["capex_usd"] == 40_000.00
    assert fm["cash_taxes_usd"] == 35_000.00
    assert fm["monthly_gmv_usd"] == 220_000.00
    assert fm["base_sofr_pct"] == 4.75
    assert [f["facility_id"] for f in payload["facilities"]] == [
        "TERM-01",
        "REV-01",
        "RBF-01",
        "LEASE-01",
    ]
    assert [c["code"] for c in payload["covenants"]] == [
        "DSCR",
        "FCCR",
        "LEVERAGE_RATIO",
        "MIN_LIQUIDITY",
        "CURRENT_RATIO",
    ]


def test_demo_golden_portfolio_summary_metrics() -> None:
    res = audit_debt_covenants(demo=True)
    _assert_all_conservation_invariants(res)
    ps = res["portfolio_summary"]

    assert ps["total_debt_cents"] == 118_000_000
    assert ps["total_debt_usd"] == 1_180_000.0
    assert ps["floating_debt_usd"] == 310_000.0
    assert ps["fixed_debt_usd"] == 870_000.0
    assert ps["floating_debt_share_pct"] == 26.27
    assert ps["weighted_avg_rate_pct"] == 12.28
    assert ps["annual_principal_usd"] == 391_523.80
    assert ps["annual_interest_usd"] == 74_384.08
    assert ps["annual_fees_usd"] == 20_450.00
    assert ps["annual_debt_service_usd"] == 486_357.88
    assert ps["revolver_availability_usd"] == 110_000.0
    assert ps["ebitda_usd"] == 480_000.0
    assert ps["fixed_charge_ebitda_usd"] == 405_000.0
    assert ps["dscr"] == 0.99
    assert ps["fccr"] == 0.83
    assert ps["leverage_ratio"] == 2.46
    assert ps["current_ratio"] == 1.45
    assert ps["cash_usd"] == 245_000.0


def test_demo_term_loan_exact_36m_amortization_zero_residual() -> None:
    res = audit_debt_covenants(demo=True)
    term = next(f for f in res["facilities"] if f["facility_id"] == "TERM-01")
    sched = term["amortization_schedule"]

    assert term["facility_type"] == "TERM_LOAN"
    assert term["opening_principal_cents"] == 60_000_000
    assert term["stated_rate_pct"] == 8.50
    assert term["effective_apr_pct"] == 8.50
    assert len(sched) == 36
    assert sched[0]["payment_cents"] == 1_894_052
    assert sched[0]["interest_cents"] == 425_000
    assert sched[0]["principal_cents"] == 1_469_052
    assert sched[-1]["ending_balance_cents"] == 0
    assert sum(r["principal_cents"] for r in sched) == 60_000_000
    assert term["annual_debt_service_usd"] == 227_286.24


def test_demo_revolver_interest_undrawn_fee_and_availability() -> None:
    res = audit_debt_covenants(demo=True)
    rev = next(f for f in res["facilities"] if f["facility_id"] == "REV-01")

    assert rev["facility_type"] == "REVOLVER"
    assert rev["is_floating"] is True
    assert rev["commitment_usd"] == 500_000.0
    assert rev["borrowing_base_usd"] == 420_000.0
    assert rev["drawn_balance_usd"] == 310_000.0
    assert rev["opening_principal_usd"] == 310_000.0
    assert rev["availability_usd"] == 110_000.0
    assert rev["overdraw_cents"] == 0
    assert rev["stated_rate_pct"] == 8.00
    assert rev["annual_interest_usd"] == 24_800.0
    assert rev["annual_fees_usd"] == 950.0
    assert rev["annual_debt_service_usd"] == 25_750.0
    assert rev["effective_apr_pct"] == 8.31
    assert len(rev["amortization_schedule"]) == 12


def test_demo_rbf_exact_7m_payoff_and_high_effective_apr() -> None:
    res = audit_debt_covenants(demo=True)
    rbf = next(f for f in res["facilities"] if f["facility_id"] == "RBF-01")
    sched = rbf["amortization_schedule"]

    assert rbf["facility_type"] == "RBF"
    assert rbf["opening_principal_cents"] == 15_000_000
    assert rbf["factor_rate"] == 1.13
    assert rbf["total_payback_cents"] == 16_950_000
    assert rbf["total_fee_cents"] == 1_950_000
    assert rbf["payoff_months"] == 7
    assert len(sched) == 7
    assert sched[0]["payment_cents"] == 2_640_000
    assert sched[-1]["payment_cents"] == 1_110_000
    assert sched[-1]["ending_balance_cents"] == 0
    assert sum(r["principal_cents"] for r in sched) == 15_000_000
    assert sum(r["fee_cents"] for r in sched) == 1_950_000
    assert rbf["effective_apr_pct"] == 40.62
    assert rbf["effective_ear_pct"] == 49.10


def test_demo_equipment_lease_exact_24m_amortization_zero_residual() -> None:
    res = audit_debt_covenants(demo=True)
    lease = next(f for f in res["facilities"] if f["facility_id"] == "LEASE-01")
    sched = lease["amortization_schedule"]

    assert lease["facility_type"] == "EQUIPMENT_LEASE"
    assert lease["opening_principal_cents"] == 12_000_000
    assert lease["stated_rate_pct"] == 6.00
    assert len(sched) == 24
    assert sched[0]["payment_cents"] == 531_847
    assert sched[0]["interest_cents"] == 60_000
    assert sched[0]["principal_cents"] == 471_847
    assert sched[-1]["ending_balance_cents"] == 0
    assert sum(r["principal_cents"] for r in sched) == 12_000_000
    assert lease["annual_debt_service_usd"] == 63_821.64


def test_demo_covenant_results_and_breach_classification() -> None:
    res = audit_debt_covenants(demo=True)
    cov_by_code = {c["code"]: c for c in res["covenant_results"]}

    assert res["status"] == "COVENANT_BREACH"
    assert cov_by_code["DSCR"]["status"] == "BREACH"
    assert cov_by_code["DSCR"]["actual"] == 0.99
    assert cov_by_code["DSCR"]["headroom"] == -0.26
    assert cov_by_code["FCCR"]["status"] == "BREACH"
    assert cov_by_code["FCCR"]["actual"] == 0.83
    assert cov_by_code["LEVERAGE_RATIO"]["status"] == "PASS"
    assert cov_by_code["LEVERAGE_RATIO"]["actual"] == 2.46
    assert cov_by_code["LEVERAGE_RATIO"]["headroom"] == 1.04
    assert cov_by_code["MIN_LIQUIDITY"]["status"] == "PASS"
    assert cov_by_code["MIN_LIQUIDITY"]["headroom"] == 45_000.0
    assert cov_by_code["CURRENT_RATIO"]["status"] == "PASS"
    assert cov_by_code["CURRENT_RATIO"]["actual"] == 1.45


def test_demo_ebitda_cushion_exact_math() -> None:
    res = audit_debt_covenants(demo=True)
    ps = res["portfolio_summary"]

    # DSCR min EBITDA = 1.25 * $486,357.88 = $607,947.35 -> cushion = $480,000 - $607,947.35 = -$127,947.35
    assert ps["dscr_ebitda_cushion_cents"] == -12_794_735
    assert ps["dscr_ebitda_cushion_usd"] == -127_947.35
    # Leverage min EBITDA = $1,180,000 / 3.50 = $337,142.86 -> cushion = +$142,857.14
    assert ps["leverage_ebitda_cushion_cents"] == 14_285_714
    assert ps["leverage_ebitda_cushion_usd"] == 142_857.14
    # Binding covenant is DSCR
    assert ps["binding_ebitda_covenant"] == "DSCR"
    assert ps["ebitda_cushion_cents"] == -12_794_735
    assert ps["ebitda_cushion_usd"] == -127_947.35


def test_demo_balanced_monthly_cpa_journal_entry() -> None:
    res = audit_debt_covenants(demo=True)
    assert res["journal_balanced"] is True
    assert res["total_debits_cents"] == 5_280_483
    assert res["total_credits_cents"] == 5_280_483
    assert res["total_debits_usd"] == 52_804.83
    assert res["total_credits_usd"] == 52_804.83

    by_code = {j["account_code"]: j for j in res["journal_entries"]}
    assert set(by_code.keys()) == {"7100", "7110", "2150", "2160", "2170", "1000"}
    assert by_code["7100"]["debit_cents"] == 691_667
    assert by_code["7110"]["debit_cents"] == 311_634
    assert by_code["2150"]["debit_cents"] == 1_469_052
    assert by_code["2160"]["debit_cents"] == 2_336_283
    assert by_code["2170"]["debit_cents"] == 471_847
    assert by_code["1000"]["credit_cents"] == 5_280_483


def test_demo_alerts_raised_accurately() -> None:
    res = audit_debt_covenants(demo=True)
    codes = [a["code"] for a in res["alerts"]]
    assert codes.count("COVENANT_BREACH") == 2
    assert "HIGH_EFFECTIVE_APR_RBF" in codes
    assert "FLOATING_RATE_EXPOSURE" in codes
    assert "BORROWING_BASE_OVERDRAW" not in codes
    assert "COVENANT_HEADROOM_TIGHT" not in codes


# ---------------------------------------------------------------------------
# 3. Exact 0c Amortization Edge Cases & Randomized Property Proof
# ---------------------------------------------------------------------------


def test_zero_interest_term_loan_exact_amortization() -> None:
    payload = _make_healthy_payload()
    payload["facilities"] = [
        {
            "facility_id": "ZERO-01",
            "name": "0% Promotional SBA Loan",
            "facility_type": "TERM_LOAN",
            "opening_principal_usd": 100_000.00,
            "rate_type": "FIXED",
            "annual_rate_pct": 0.0,
            "remaining_months": 7,
        }
    ]
    res = audit_debt_covenants(payload)
    _assert_all_conservation_invariants(res)
    fac = res["facilities"][0]
    assert fac["total_interest_cents"] == 0
    assert fac["effective_apr_pct"] == 0.0
    assert fac["total_payback_cents"] == 10_000_000
    assert fac["amortization_schedule"][-1]["ending_balance_cents"] == 0
    assert sum(r["principal_cents"] for r in fac["amortization_schedule"]) == 10_000_000


def test_zero_interest_equipment_lease_exact_amortization() -> None:
    payload = _make_healthy_payload()
    payload["facilities"] = [
        {
            "facility_id": "LEASE-ZERO",
            "name": "0% Equipment Financing",
            "facility_type": "EQUIPMENT_LEASE",
            "opening_principal_usd": 35_000.01,
            "annual_rate_pct": 0.0,
            "remaining_months": 13,
        }
    ]
    res = audit_debt_covenants(payload)
    _assert_all_conservation_invariants(res)
    fac = res["facilities"][0]
    assert fac["total_interest_cents"] == 0
    assert fac["amortization_schedule"][-1]["ending_balance_cents"] == 0
    assert sum(r["principal_cents"] for r in fac["amortization_schedule"]) == 3_500_001


def test_single_month_term_loan_amortization() -> None:
    payload = _make_healthy_payload()
    payload["facilities"] = [
        {
            "facility_id": "SHORT-1M",
            "name": "1-Month Bridge Note",
            "facility_type": "TERM_LOAN",
            "opening_principal_usd": 120_000.00,
            "annual_rate_pct": 12.00,
            "remaining_months": 1,
        }
    ]
    res = audit_debt_covenants(payload)
    _assert_all_conservation_invariants(res)
    fac = res["facilities"][0]
    assert len(fac["amortization_schedule"]) == 1
    row = fac["amortization_schedule"][0]
    assert row["principal_cents"] == 12_000_000
    assert row["interest_cents"] == 120_000
    assert row["payment_cents"] == 12_120_000
    assert row["ending_balance_cents"] == 0


def test_tiny_principal_pennies_term_loan_zero_residual() -> None:
    payload = _make_healthy_payload()
    payload["facilities"] = [
        {
            "facility_id": "PENNY-1",
            "name": "5-Cent Residual Test",
            "facility_type": "TERM_LOAN",
            "opening_principal_usd": 0.05,
            "annual_rate_pct": 0.0,
            "remaining_months": 36,
        },
        {
            "facility_id": "PENNY-2",
            "name": "2-Cent Rounding Up Test",
            "facility_type": "TERM_LOAN",
            "opening_principal_usd": 0.02,
            "annual_rate_pct": 0.0,
            "remaining_months": 3,
        },
    ]
    res = audit_debt_covenants(payload)
    _assert_all_conservation_invariants(res)
    for fac in res["facilities"]:
        assert fac["amortization_schedule"][-1]["ending_balance_cents"] == 0


def test_floating_term_loan_responds_to_sofr_shock() -> None:
    payload = _make_healthy_payload()
    payload["facilities"] = [
        {
            "facility_id": "FLT-TERM",
            "name": "Floating Senior Term Loan",
            "facility_type": "TERM_LOAN",
            "opening_principal_usd": 400_000.00,
            "rate_type": "FLOATING",
            "spread_bps": 300,
            "remaining_months": 36,
        }
    ]
    base = audit_debt_covenants(payload, sofr_shock_bps=0)
    shocked = audit_debt_covenants(payload, sofr_shock_bps=300)
    _assert_all_conservation_invariants(base)
    _assert_all_conservation_invariants(shocked)
    assert base["facilities"][0]["stated_rate_pct"] == 7.75
    assert shocked["facilities"][0]["stated_rate_pct"] == 10.75
    assert (
        shocked["portfolio_summary"]["annual_interest_cents"]
        > base["portfolio_summary"]["annual_interest_cents"]
    )
    assert shocked["facilities"][0]["amortization_schedule"][-1]["ending_balance_cents"] == 0


def test_rbf_zero_fee_factor_one_point_zero() -> None:
    payload = _make_healthy_payload()
    payload["facilities"] = [
        {
            "facility_id": "RBF-ZERO",
            "name": "Zero-Fee Advance",
            "facility_type": "RBF",
            "opening_principal_usd": 50_000.00,
            "factor_rate": 1.00,
            "monthly_remittance_usd": 12_000.00,
        }
    ]
    res = audit_debt_covenants(payload)
    _assert_all_conservation_invariants(res)
    rbf = res["facilities"][0]
    assert rbf["total_fee_cents"] == 0
    assert rbf["effective_apr_pct"] == 0.0
    assert rbf["effective_ear_pct"] == 0.0
    assert rbf["payoff_months"] == 5
    assert all(a["code"] != "HIGH_EFFECTIVE_APR_RBF" for a in res["alerts"])


def test_rbf_single_month_payoff_and_irr_apr() -> None:
    payload = _make_healthy_payload()
    payload["facilities"] = [
        {
            "facility_id": "RBF-1M",
            "name": "1-Month Fast Payoff RBF",
            "facility_type": "RBF",
            "opening_principal_usd": 10_000.00,
            "factor_rate": 1.10,
            "monthly_remittance_usd": 20_000.00,
        }
    ]
    res = audit_debt_covenants(payload)
    _assert_all_conservation_invariants(res)
    rbf = res["facilities"][0]
    assert rbf["payoff_months"] == 1
    # 10% in 1 month => 120.00% nominal APR!
    assert rbf["effective_apr_pct"] == 120.0


def test_randomized_50_portfolios_exact_zero_cent_conservation_invariants() -> None:
    rng = random.Random(20261207)
    for trial in range(50):
        facs: list[dict[str, Any]] = [
            {
                "facility_id": f"T-{trial}",
                "facility_type": "TERM_LOAN",
                "opening_principal_usd": round(rng.uniform(1_000.0, 950_000.0), 2),
                "annual_rate_pct": round(rng.choice([0.0, rng.uniform(1.5, 18.0)]), 2),
                "remaining_months": rng.randint(1, 84),
            },
            {
                "facility_id": f"R-{trial}",
                "facility_type": "REVOLVER",
                "commitment_usd": round(rng.uniform(50_000.0, 500_000.0), 2),
                "borrowing_base_usd": round(rng.uniform(40_000.0, 500_000.0), 2),
                "drawn_balance_usd": round(rng.uniform(0.0, 400_000.0), 2),
                "spread_bps": rng.randint(100, 600),
                "undrawn_fee_bps": rng.randint(0, 100),
            },
            {
                "facility_id": f"F-{trial}",
                "facility_type": "RBF",
                "opening_principal_usd": round(rng.uniform(5_000.0, 250_000.0), 2),
                "factor_rate": round(rng.uniform(1.00, 1.35), 2),
                "remittance_pct_of_gmv": round(rng.uniform(5.0, 25.0), 2),
            },
            {
                "facility_id": f"L-{trial}",
                "facility_type": "EQUIPMENT_LEASE",
                "opening_principal_usd": round(rng.uniform(2_500.0, 200_000.0), 2),
                "annual_rate_pct": round(rng.uniform(0.0, 12.0), 2),
                "remaining_months": rng.randint(3, 60),
            },
        ]
        payload = {
            "financial_metrics": {
                "ebitda_usd": round(rng.uniform(-50_000.0, 1_500_000.0), 2),
                "cash_usd": round(rng.uniform(0.0, 500_000.0), 2),
                "current_assets_usd": round(rng.uniform(10_000.0, 1_000_000.0), 2),
                "current_liabilities_usd": round(rng.uniform(0.0, 600_000.0), 2),
                "capex_usd": round(rng.uniform(0.0, 100_000.0), 2),
                "cash_taxes_usd": round(rng.uniform(0.0, 80_000.0), 2),
                "monthly_gmv_usd": round(rng.uniform(80_000.0, 600_000.0), 2),
                "base_sofr_pct": round(rng.uniform(0.0, 8.0), 2),
            },
            "facilities": facs,
        }
        shock = rng.choice([-100, 0, 100, 200, 300, 450])
        res = audit_debt_covenants(payload, sofr_shock_bps=shock)
        _assert_all_conservation_invariants(res)
        _assert_no_nonfinite_floats(res)


# ---------------------------------------------------------------------------
# 4. Revolver & Borrowing Base Mechanics
# ---------------------------------------------------------------------------


def test_revolver_borrowing_base_overdraw_alert_and_breach_status() -> None:
    payload = _make_healthy_payload()
    # Borrowing base drops below drawn balance ($180K drawn vs $150K BB => $30K overdraw)
    payload["facilities"][1]["borrowing_base_usd"] = 150_000.00
    payload["facilities"][1]["drawn_balance_usd"] = 180_000.00

    res = audit_debt_covenants(payload)
    _assert_all_conservation_invariants(res)
    rev = next(f for f in res["facilities"] if f["facility_id"] == "REV-01")

    assert rev["availability_usd"] == 0.0
    assert rev["overdraw_usd"] == 30_000.0
    assert res["portfolio_summary"]["revolver_overdraw_usd"] == 30_000.0
    assert res["status"] == "COVENANT_BREACH"
    overdraw_alerts = [a for a in res["alerts"] if a["code"] == "BORROWING_BASE_OVERDRAW"]
    assert len(overdraw_alerts) == 1
    assert overdraw_alerts[0]["severity"] == "CRITICAL"
    assert overdraw_alerts[0]["facility_id"] == "REV-01"


def test_revolver_commitment_overdraw_alert() -> None:
    payload = _make_healthy_payload()
    payload["facilities"][1]["commitment_usd"] = 200_000.00
    payload["facilities"][1]["borrowing_base_usd"] = 300_000.00
    payload["facilities"][1]["drawn_balance_usd"] = 225_000.00

    res = audit_debt_covenants(payload)
    rev = next(f for f in res["facilities"] if f["facility_id"] == "REV-01")
    assert rev["overdraw_usd"] == 25_000.0
    assert rev["availability_usd"] == 0.0
    assert rev["annual_fees_cents"] == 0  # undrawn commitment is 0 when overdrawn
    assert any(a["code"] == "BORROWING_BASE_OVERDRAW" for a in res["alerts"])


def test_revolver_zero_drawn_balance_undrawn_fee_only() -> None:
    payload = _make_healthy_payload()
    payload["facilities"][1]["drawn_balance_usd"] = 0.00
    payload["facilities"][1]["commitment_usd"] = 400_000.00
    payload["facilities"][1]["borrowing_base_usd"] = 350_000.00
    payload["facilities"][1]["undrawn_fee_bps"] = 50

    res = audit_debt_covenants(payload)
    _assert_all_conservation_invariants(res)
    rev = next(f for f in res["facilities"] if f["facility_id"] == "REV-01")
    assert rev["annual_interest_cents"] == 0
    assert rev["annual_fees_usd"] == 2_000.0  # $400,000 * 0.50%
    assert rev["availability_usd"] == 350_000.0
    assert rev["overdraw_cents"] == 0


def test_revolver_default_borrowing_base_equals_commitment() -> None:
    payload = _make_healthy_payload()
    del payload["facilities"][1]["borrowing_base_usd"]
    res = audit_debt_covenants(payload)
    rev = next(f for f in res["facilities"] if f["facility_id"] == "REV-01")
    assert rev["borrowing_base_usd"] == 400_000.0
    assert rev["availability_usd"] == 300_000.0


def test_revolver_fixed_rate_ignores_sofr_shock() -> None:
    payload = _make_healthy_payload()
    payload["facilities"][1] = {
        "facility_id": "REV-FIXED",
        "name": "Fixed-Rate Credit Line",
        "facility_type": "REVOLVER",
        "commitment_usd": 300_000.00,
        "drawn_balance_usd": 100_000.00,
        "rate_type": "FIXED",
        "annual_rate_pct": 9.00,
        "undrawn_fee_bps": 25,
    }
    res = audit_debt_covenants(payload, sofr_shock_bps=300)
    rev = next(f for f in res["facilities"] if f["facility_id"] == "REV-FIXED")
    assert rev["is_floating"] is False
    assert rev["stated_rate_pct"] == 9.0
    assert rev["annual_interest_usd"] == 9_000.0
    assert all(sc["annual_interest_delta_cents"] == 0 for sc in res["rate_shock_scenarios"])


def test_revolver_borrowing_base_tighter_than_commitment_caps_availability() -> None:
    payload = _make_healthy_payload()
    payload["facilities"][1]["commitment_usd"] = 1_000_000.00
    payload["facilities"][1]["borrowing_base_usd"] = 250_000.00
    payload["facilities"][1]["drawn_balance_usd"] = 200_000.00
    res = audit_debt_covenants(payload)
    rev = next(f for f in res["facilities"] if f["facility_id"] == "REV-01")
    assert rev["availability_usd"] == 50_000.0


# ---------------------------------------------------------------------------
# 5. RBF Effective APR & Remittance Math
# ---------------------------------------------------------------------------


def test_rbf_faster_remittance_increases_effective_apr() -> None:
    p_slow = _make_healthy_payload()
    p_slow["facilities"] = [
        {
            "facility_id": "RBF-1",
            "facility_type": "RBF",
            "opening_principal_usd": 150_000.00,
            "factor_rate": 1.13,
            "monthly_remittance_usd": 15_000.00,
        }
    ]
    p_fast = copy.deepcopy(p_slow)
    p_fast["facilities"][0]["monthly_remittance_usd"] = 35_000.00

    r_slow = audit_debt_covenants(p_slow)
    r_fast = audit_debt_covenants(p_fast)
    assert r_fast["facilities"][0]["payoff_months"] < r_slow["facilities"][0]["payoff_months"]
    assert r_fast["facilities"][0]["effective_apr_pct"] > r_slow["facilities"][0]["effective_apr_pct"]


def test_rbf_slower_remittance_decreases_effective_apr_below_alert_threshold() -> None:
    payload = _make_healthy_payload()
    payload["facilities"] = [
        {
            "facility_id": "RBF-LOW",
            "facility_type": "RBF",
            "opening_principal_usd": 100_000.00,
            "factor_rate": 1.08,
            "monthly_remittance_usd": 5_000.00,  # ~22 months -> ~8.3% APR
        }
    ]
    res = audit_debt_covenants(payload)
    _assert_all_conservation_invariants(res)
    rbf = res["facilities"][0]
    assert rbf["effective_apr_pct"] < 20.0
    assert all(a["code"] != "HIGH_EFFECTIVE_APR_RBF" for a in res["alerts"])


def test_rbf_explicit_monthly_remittance_usd_override() -> None:
    payload = _make_healthy_payload()
    payload["facilities"] = [
        {
            "facility_id": "RBF-EXPLICIT",
            "facility_type": "RBF",
            "opening_principal_usd": 60_000.00,
            "factor_rate": 1.15,
            "monthly_remittance_usd": 10_000.00,
        }
    ]
    res = audit_debt_covenants(payload)
    rbf = res["facilities"][0]
    assert rbf["total_payback_usd"] == 69_000.0
    assert rbf["payoff_months"] == 7
    assert rbf["amortization_schedule"][0]["payment_usd"] == 10_000.0
    assert rbf["amortization_schedule"][-1]["payment_usd"] == 9_000.0


def test_rbf_facility_level_monthly_gmv_override() -> None:
    payload = _make_healthy_payload()
    payload["financial_metrics"]["monthly_gmv_usd"] = 100_000.00
    payload["facilities"] = [
        {
            "facility_id": "RBF-GMV",
            "facility_type": "RBF",
            "opening_principal_usd": 50_000.00,
            "factor_rate": 1.12,
            "monthly_gmv_usd": 200_000.00,
            "remittance_pct_of_gmv": 10.0,
        }
    ]
    res = audit_debt_covenants(payload)
    rbf = res["facilities"][0]
    assert rbf["amortization_schedule"][0]["payment_usd"] == 20_000.0
    assert rbf["payoff_months"] == 3


def test_rbf_irr_satisfies_npv_zero_equation() -> None:
    res = audit_debt_covenants(demo=True)
    rbf = next(f for f in res["facilities"] if f["facility_id"] == "RBF-01")
    r_m = rbf["effective_apr_pct"] / 100.0 / 12.0
    pv = sum(
        row["payment_usd"] / ((1.0 + r_m) ** row["period"])
        for row in rbf["amortization_schedule"]
    )
    # Rounded to 2dp APR -> PV within 0.05% of opening principal
    assert abs(pv - rbf["opening_principal_usd"]) / rbf["opening_principal_usd"] < 0.0005


# ---------------------------------------------------------------------------
# 6. SOFR Interest-Rate Stress Test Ladder & Shock Sensitivity
# ---------------------------------------------------------------------------


def test_demo_rate_shock_ladder_exact_deltas() -> None:
    res = audit_debt_covenants(demo=True)
    shocks = res["rate_shock_scenarios"]
    assert [s["shock_bps"] for s in shocks] == [0, 100, 200, 300]
    assert [s["annual_interest_delta_usd"] for s in shocks] == [0.0, 3_100.0, 6_200.0, 9_300.0]
    assert [s["effective_sofr_pct"] for s in shocks] == [4.75, 5.75, 6.75, 7.75]
    assert [s["is_active_scenario"] for s in shocks] == [True, False, False, False]


@pytest.mark.parametrize("shock_bps,expected_delta", [(100, 3_100.0), (200, 6_200.0), (300, 9_300.0), (500, 15_500.0)])
def test_primary_run_applies_sofr_shock_bps_100_200_300_500(
    shock_bps: int, expected_delta: float
) -> None:
    base = audit_debt_covenants(demo=True, sofr_shock_bps=0)
    shocked = audit_debt_covenants(demo=True, sofr_shock_bps=shock_bps)
    _assert_all_conservation_invariants(shocked)

    assert shocked["sofr_shock_bps"] == shock_bps
    delta_usd = round(
        shocked["portfolio_summary"]["annual_interest_usd"]
        - base["portfolio_summary"]["annual_interest_usd"],
        2,
    )
    assert delta_usd == expected_delta
    assert shocked["portfolio_summary"]["effective_sofr_pct"] == round(4.75 + shock_bps / 100.0, 2)


def test_custom_shock_500_bps_included_and_marked_active_in_ladder() -> None:
    res = audit_debt_covenants(demo=True, sofr_shock_bps=500)
    shocks = res["rate_shock_scenarios"]
    assert [s["shock_bps"] for s in shocks] == [0, 100, 200, 300, 500]
    active = [s for s in shocks if s["is_active_scenario"]]
    assert len(active) == 1
    assert active[0]["shock_bps"] == 500
    assert active[0]["annual_interest_delta_usd"] == 15_500.0


def test_negative_sofr_shock_rate_cut_and_zero_floor() -> None:
    cut_100 = audit_debt_covenants(demo=True, sofr_shock_bps=-100)
    _assert_all_conservation_invariants(cut_100)
    rev = next(f for f in cut_100["facilities"] if f["facility_id"] == "REV-01")
    assert rev["stated_rate_pct"] == 7.00
    assert rev["annual_interest_usd"] == 21_700.0

    # Deep rate cut floors floating rate cleanly at 0.00% (never negative interest)
    floor_test = audit_debt_covenants(demo=True, sofr_shock_bps=-2_000)
    _assert_all_conservation_invariants(floor_test)
    rev_floor = next(f for f in floor_test["facilities"] if f["facility_id"] == "REV-01")
    assert rev_floor["stated_rate_pct"] == 0.0
    assert rev_floor["annual_interest_cents"] == 0


def test_rate_shock_flips_compliant_borrower_to_breach() -> None:
    # Borrower has large floating revolver so +200/+300 bps pushes DSCR below 1.25x
    payload = {
        "financial_metrics": {
            "ebitda_usd": 205_000.00,
            "cash_usd": 300_000.00,
            "current_assets_usd": 600_000.00,
            "current_liabilities_usd": 300_000.00,
            "capex_usd": 5_000.00,
            "cash_taxes_usd": 5_000.00,
            "base_sofr_pct": 4.75,
        },
        "facilities": [
            {
                "facility_id": "REV-BIG",
                "name": "Large Floating ABL Revolver",
                "facility_type": "REVOLVER",
                "commitment_usd": 2_000_000.00,
                "borrowing_base_usd": 2_000_000.00,
                "drawn_balance_usd": 2_000_000.00,
                "rate_type": "FLOATING",
                "spread_bps": 325,  # 8.00% base => $160K interest => DSCR = 205/160 = 1.28125x (PASS!)
                "undrawn_fee_bps": 0,
            }
        ],
        "covenants": [
            {"code": "DSCR", "operator": ">=", "threshold": 1.25},
            {"code": "MIN_LIQUIDITY", "operator": ">=", "threshold": 200_000.00},
        ],
    }
    res = audit_debt_covenants(payload)
    _assert_all_conservation_invariants(res)
    assert res["status"] in ("COMPLIANT", "COVENANT_WATCH")
    assert res["portfolio_summary"]["dscr"] == 1.28

    shocks = {s["shock_bps"]: s for s in res["rate_shock_scenarios"]}
    assert shocks[0]["flips_to_breach"] is False
    # At +100 bps: 9% * $2M = $180K => DSCR = 205/180 = 1.14x < 1.25x => FLIPS TO BREACH!
    assert shocks[100]["flips_to_breach"] is True
    assert shocks[100]["new_breach_covenants"] == ["DSCR"]
    assert shocks[100]["status"] == "COVENANT_BREACH"
    assert shocks[300]["flips_to_breach"] is True

    flt_alert = next(a for a in res["alerts"] if a["code"] == "FLOATING_RATE_EXPOSURE")
    assert flt_alert["severity"] == "HIGH"


def test_all_fixed_portfolio_has_zero_shock_interest_delta() -> None:
    payload = _make_healthy_payload()
    payload["facilities"] = [payload["facilities"][0]]  # Fixed term loan only
    res = audit_debt_covenants(payload)
    _assert_all_conservation_invariants(res)
    assert res["portfolio_summary"]["floating_debt_cents"] == 0
    assert all(sc["annual_interest_delta_cents"] == 0 for sc in res["rate_shock_scenarios"])
    assert all(a["code"] != "FLOATING_RATE_EXPOSURE" for a in res["alerts"])


def test_rate_shock_increases_monthly_cpa_journal_cash_and_interest() -> None:
    base = audit_debt_covenants(demo=True, sofr_shock_bps=0)
    shock = audit_debt_covenants(demo=True, sofr_shock_bps=300)
    assert shock["total_debits_cents"] > base["total_debits_cents"]
    assert shock["total_debits_cents"] == shock["total_credits_cents"]


def test_rate_shock_reduces_ebitda_cushion_monotonically() -> None:
    res = audit_debt_covenants(demo=True)
    cushions = [s["ebitda_cushion_cents"] for s in res["rate_shock_scenarios"]]
    assert cushions == sorted(cushions, reverse=True)
    assert cushions[0] > cushions[1] > cushions[2] > cushions[3]


# ---------------------------------------------------------------------------
# 7. Covenant Transitions (COMPLIANT / WATCH / BREACH) & EBITDA Cushion
# ---------------------------------------------------------------------------


def test_fully_compliant_portfolio_status_and_zero_covenant_alerts() -> None:
    res = audit_debt_covenants(_make_healthy_payload())
    _assert_all_conservation_invariants(res)
    assert res["status"] == "COMPLIANT"
    assert all(c["status"] == "PASS" for c in res["covenant_results"])
    assert res["portfolio_summary"]["ebitda_cushion_cents"] > 0
    assert all(
        a["code"] not in ("COVENANT_BREACH", "COVENANT_HEADROOM_TIGHT") for a in res["alerts"]
    )


def test_covenant_watch_tight_headroom_dscr_and_alert() -> None:
    payload = _make_healthy_payload()
    # Set annual debt service around $153.8K -> set EBITDA to $200K so DSCR ~1.30x (4% headroom < 10%)
    payload["facilities"] = [payload["facilities"][0]]  # ~$145,073.40 annual DS
    payload["financial_metrics"]["ebitda_usd"] = 190_000.00  # DSCR = 190 / 145.07 = 1.31x (< 1.375x => WATCH)
    payload["financial_metrics"]["capex_usd"] = 0.0
    payload["financial_metrics"]["cash_taxes_usd"] = 0.0
    payload["covenants"] = [
        {"code": "DSCR", "operator": ">=", "threshold": 1.25},
        {"code": "LEVERAGE_RATIO", "operator": "<=", "threshold": 3.50},
        {"code": "MIN_LIQUIDITY", "operator": ">=", "threshold": 200_000.00},
    ]
    res = audit_debt_covenants(payload)
    assert res["status"] == "COVENANT_WATCH"
    dscr_cov = next(c for c in res["covenant_results"] if c["code"] == "DSCR")
    assert dscr_cov["status"] == "WATCH"
    assert any(a["code"] == "COVENANT_HEADROOM_TIGHT" and a["covenant_code"] == "DSCR" for a in res["alerts"])


def test_covenant_watch_tight_headroom_leverage_and_liquidity() -> None:
    payload = _make_healthy_payload()
    payload["financial_metrics"]["cash_usd"] = 210_000.00  # 5% headroom above $200K => WATCH
    res = audit_debt_covenants(payload)
    assert res["status"] == "COVENANT_WATCH"
    liq = next(c for c in res["covenant_results"] if c["code"] == "MIN_LIQUIDITY")
    assert liq["status"] == "WATCH"
    assert liq["headroom_pct"] == 5.0


def test_covenant_breach_leverage_ratio_only() -> None:
    payload = _make_healthy_payload()
    # Long-term low-rate loan so DSCR passes, but Total Debt / EBITDA > 3.50x breaches Leverage!
    payload["financial_metrics"]["ebitda_usd"] = 300_000.00
    payload["financial_metrics"]["capex_usd"] = 0.0
    payload["financial_metrics"]["cash_taxes_usd"] = 0.0
    payload["facilities"] = [
        {
            "facility_id": "LONG-TERM",
            "facility_type": "TERM_LOAN",
            "opening_principal_usd": 1_200_000.00,  # 4.00x leverage (> 3.50x BREACH)
            "annual_rate_pct": 3.00,
            "remaining_months": 120,  # ~$139K/yr DS => DSCR ~2.15x PASS
        }
    ]
    res = audit_debt_covenants(payload)
    covs = {c["code"]: c for c in res["covenant_results"]}
    assert res["status"] == "COVENANT_BREACH"
    assert covs["LEVERAGE_RATIO"]["status"] == "BREACH"
    assert covs["DSCR"]["status"] == "PASS"
    assert res["portfolio_summary"]["binding_ebitda_covenant"] == "LEVERAGE_RATIO"
    assert res["portfolio_summary"]["ebitda_cushion_cents"] < 0


def test_covenant_breach_min_liquidity_only() -> None:
    payload = _make_healthy_payload()
    payload["financial_metrics"]["cash_usd"] = 125_000.00
    res = audit_debt_covenants(payload)
    covs = {c["code"]: c for c in res["covenant_results"]}
    assert res["status"] == "COVENANT_BREACH"
    assert covs["MIN_LIQUIDITY"]["status"] == "BREACH"
    assert covs["MIN_LIQUIDITY"]["headroom"] == -75_000.0
    assert covs["DSCR"]["status"] == "PASS"


def test_covenant_breach_current_ratio_only() -> None:
    payload = _make_healthy_payload()
    payload["financial_metrics"]["current_assets_usd"] = 400_000.00
    payload["financial_metrics"]["current_liabilities_usd"] = 450_000.00  # 0.89x < 1.20x
    res = audit_debt_covenants(payload)
    covs = {c["code"]: c for c in res["covenant_results"]}
    assert res["status"] == "COVENANT_BREACH"
    assert covs["CURRENT_RATIO"]["status"] == "BREACH"
    assert covs["CURRENT_RATIO"]["actual"] == 0.89


def test_negative_ebitda_breaches_dscr_fccr_and_leverage_without_nan() -> None:
    payload = _make_healthy_payload()
    payload["financial_metrics"]["ebitda_usd"] = -50_000.00
    res = audit_debt_covenants(payload)
    _assert_no_nonfinite_floats(res)
    _assert_all_conservation_invariants(res)
    covs = {c["code"]: c for c in res["covenant_results"]}
    assert res["status"] == "COVENANT_BREACH"
    assert covs["DSCR"]["status"] == "BREACH"
    assert covs["FCCR"]["status"] == "BREACH"
    assert covs["LEVERAGE_RATIO"]["status"] == "BREACH"
    assert covs["LEVERAGE_RATIO"]["actual"] is None


def test_ebitda_cushion_switches_binding_covenant_between_dscr_and_leverage() -> None:
    # Tight leverage threshold makes LEVERAGE_RATIO binding even when both pass
    payload = _make_healthy_payload()
    payload["covenants"] = [
        {"code": "DSCR", "operator": ">=", "threshold": 1.25},
        {"code": "LEVERAGE_RATIO", "operator": "<=", "threshold": 1.00},
    ]
    res = audit_debt_covenants(payload)
    ps = res["portfolio_summary"]
    # Total debt $600K / 1.00 = $600K min EBITDA -> cushion $300K
    # DSCR 1.25 * ~$154K = ~$192K min EBITDA -> cushion ~$708K
    assert ps["binding_ebitda_covenant"] == "LEVERAGE_RATIO"
    assert ps["leverage_ebitda_cushion_usd"] == 300_000.0
    assert ps["ebitda_cushion_usd"] == 300_000.0


def test_exact_boundary_equality_passes_inclusive_operators_and_breaches_strict() -> None:
    payload = _make_healthy_payload()
    payload["financial_metrics"]["cash_usd"] = 200_000.00
    payload["covenants"] = [{"code": "MIN_LIQUIDITY", "operator": ">=", "threshold": 200_000.00}]
    res_ge = audit_debt_covenants(payload)
    assert res_ge["covenant_results"][0]["status"] == "WATCH"
    assert res_ge["covenant_results"][0]["headroom"] == 0.0

    payload["covenants"] = [{"code": "MIN_LIQUIDITY", "operator": ">", "threshold": 200_000.00}]
    res_gt = audit_debt_covenants(payload)
    assert res_gt["covenant_results"][0]["status"] == "BREACH"


# ---------------------------------------------------------------------------
# 8. Zero-Debt, Single-Facility & Custom Covenant Edge Cases
# ---------------------------------------------------------------------------


def test_zero_debt_empty_facilities_edge_case() -> None:
    payload = {
        "shop_name": "Debt-Free Brand",
        "period": "2026-Q4",
        "financial_metrics": {
            "ebitda_usd": 350_000.00,
            "cash_usd": 300_000.00,
            "current_assets_usd": 500_000.00,
            "current_liabilities_usd": 150_000.00,
            "capex_usd": 20_000.00,
            "cash_taxes_usd": 25_000.00,
            "base_sofr_pct": 4.75,
        },
        "facilities": [],
    }
    res = audit_debt_covenants(payload)
    _assert_all_conservation_invariants(res)
    _assert_no_nonfinite_floats(res)
    ps = res["portfolio_summary"]

    assert res["status"] == "COMPLIANT"
    assert ps["total_debt_cents"] == 0
    assert ps["weighted_avg_rate_pct"] == 0.0
    assert ps["annual_debt_service_cents"] == 0
    assert ps["dscr"] is None
    assert ps["fccr"] is None
    assert ps["leverage_ratio"] == 0.0
    assert ps["ebitda_cushion_usd"] == 350_000.0
    assert res["journal_entries"] == []
    assert res["total_debits_cents"] == 0
    assert res["journal_balanced"] is True


def test_single_term_loan_facility_only() -> None:
    payload = _make_healthy_payload()
    payload["facilities"] = [payload["facilities"][0]]
    res = audit_debt_covenants(payload)
    _assert_all_conservation_invariants(res)
    assert len(res["facilities"]) == 1
    assert res["portfolio_summary"]["total_debt_usd"] == 500_000.0
    assert res["portfolio_summary"]["revolver_availability_usd"] == 0.0


def test_zero_opening_principal_amortizing_and_rbf_facilities() -> None:
    payload = _make_healthy_payload()
    payload["facilities"] = [
        {
            "facility_id": "TERM-PAID",
            "facility_type": "TERM_LOAN",
            "opening_principal_usd": 0.0,
            "annual_rate_pct": 8.0,
            "remaining_months": 0,
        },
        {
            "facility_id": "RBF-PAID",
            "facility_type": "RBF",
            "opening_principal_usd": 0.0,
            "factor_rate": 1.15,
        },
    ]
    res = audit_debt_covenants(payload)
    _assert_all_conservation_invariants(res)
    assert res["portfolio_summary"]["total_debt_cents"] == 0
    assert all(f["amortization_schedule"] == [] for f in res["facilities"])


def test_custom_covenants_subset_and_empty_covenants_list() -> None:
    payload = _make_healthy_payload()
    payload["covenants"] = []
    res = audit_debt_covenants(payload)
    _assert_all_conservation_invariants(res)
    assert res["covenant_results"] == []
    assert res["status"] == "COMPLIANT"
    assert res["portfolio_summary"]["binding_ebitda_covenant"] == "NONE"
    assert res["portfolio_summary"]["ebitda_cushion_usd"] == 900_000.0


def test_zero_current_liabilities_current_ratio_none_no_crash() -> None:
    payload = _make_healthy_payload()
    payload["financial_metrics"]["current_liabilities_usd"] = 0.0
    res = audit_debt_covenants(payload)
    _assert_no_nonfinite_floats(res)
    assert res["portfolio_summary"]["current_ratio"] is None
    cr = next(c for c in res["covenant_results"] if c["code"] == "CURRENT_RATIO")
    assert cr["actual"] is None
    assert cr["status"] == "PASS"


# ---------------------------------------------------------------------------
# 9. Input Immutability, Determinism & Merkle Root Stability
# ---------------------------------------------------------------------------


def test_zero_input_mutation_on_nested_payload() -> None:
    payload = demo_debt_covenants_payload()
    snapshot = copy.deepcopy(payload)
    _ = audit_debt_covenants(payload, sofr_shock_bps=200)
    assert payload == snapshot


def test_determinism_and_merkle_root_stable_across_runs() -> None:
    r1 = audit_debt_covenants(demo=True)
    r2 = audit_debt_covenants(demo=True)
    assert r1["debt_merkle_root"] == r2["debt_merkle_root"]
    assert _HEX64_RE.match(r1["debt_merkle_root"])
    assert r1["portfolio_summary"] == r2["portfolio_summary"]
    assert r1["covenant_results"] == r2["covenant_results"]
    assert r1["rate_shock_scenarios"] == r2["rate_shock_scenarios"]
    assert r1["journal_entries"] == r2["journal_entries"]


def test_merkle_root_order_invariance_for_facilities_and_covenants() -> None:
    p1 = demo_debt_covenants_payload()
    p2 = copy.deepcopy(p1)
    p2["facilities"] = list(reversed(p2["facilities"]))
    p2["covenants"] = list(reversed(p2["covenants"]))
    r1 = audit_debt_covenants(p1)
    r2 = audit_debt_covenants(p2)
    assert r1["debt_merkle_root"] == r2["debt_merkle_root"]


def test_merkle_root_changes_on_single_cent_mutation() -> None:
    p1 = demo_debt_covenants_payload()
    p2 = copy.deepcopy(p1)
    p2["facilities"][0]["opening_principal_usd"] = 600_000.01
    r1 = audit_debt_covenants(p1)
    r2 = audit_debt_covenants(p2)
    assert r1["debt_merkle_root"] != r2["debt_merkle_root"]


def test_shop_name_and_period_kwargs_override_payload_metadata() -> None:
    payload = demo_debt_covenants_payload()
    res = audit_debt_covenants(payload, shop_name="Acme Apparel LLC", period="2027-Q1")
    assert res["shop_name"] == "Acme Apparel LLC"
    assert res["period"] == "2027-Q1"
    assert "Acme Apparel LLC" in res["summary"]
    assert "2027-Q1" in res["rendered_markdown"]


# ---------------------------------------------------------------------------
# 10. Strict Input Validation (Error Handling)
# ---------------------------------------------------------------------------


def test_missing_payload_with_demo_false_raises_value_error() -> None:
    with pytest.raises(ValueError, match="debt_payload is required"):
        audit_debt_covenants(None, demo=False)


def test_invalid_payload_types_and_demo_non_bool_raise_value_error() -> None:
    with pytest.raises(ValueError, match="debt_payload must be a dict"):
        audit_debt_covenants(["not", "a", "dict"])  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="demo must be a boolean"):
        audit_debt_covenants(demo="yes")  # type: ignore[arg-type]


def test_rejects_bool_nan_inf_in_metrics_and_facilities() -> None:
    for bad in (True, False, float("nan"), float("inf"), float("-inf"), "not-a-number"):
        p = demo_debt_covenants_payload()
        p["financial_metrics"]["ebitda_usd"] = bad
        with pytest.raises(ValueError):
            audit_debt_covenants(p)

    for bad in (True, float("nan"), float("inf")):
        p = demo_debt_covenants_payload()
        p["facilities"][0]["opening_principal_usd"] = bad
        with pytest.raises(ValueError):
            audit_debt_covenants(p)


def test_rejects_negative_principal_cash_rates_and_out_of_range_sofr() -> None:
    p = demo_debt_covenants_payload()
    p["facilities"][0]["opening_principal_usd"] = -100.0
    with pytest.raises(ValueError):
        audit_debt_covenants(p)

    p = demo_debt_covenants_payload()
    p["financial_metrics"]["cash_usd"] = -1.0
    with pytest.raises(ValueError):
        audit_debt_covenants(p)

    p = demo_debt_covenants_payload()
    p["financial_metrics"]["base_sofr_pct"] = 105.0
    with pytest.raises(ValueError):
        audit_debt_covenants(p)

    p = demo_debt_covenants_payload()
    p["facilities"][0]["annual_rate_pct"] = -2.0
    with pytest.raises(ValueError):
        audit_debt_covenants(p)


def test_rejects_invalid_facility_type_and_duplicate_facility_id() -> None:
    p = demo_debt_covenants_payload()
    p["facilities"][0]["facility_type"] = "CRYPTO_MARGIN"
    with pytest.raises(ValueError, match="facility_type"):
        audit_debt_covenants(p)

    p = demo_debt_covenants_payload()
    p["facilities"][1]["facility_id"] = "TERM-01"
    with pytest.raises(ValueError, match="Duplicate facility_id"):
        audit_debt_covenants(p)


def test_rejects_invalid_rbf_factor_rate_and_zero_remittance() -> None:
    p = demo_debt_covenants_payload()
    p["facilities"][2]["factor_rate"] = 0.95
    with pytest.raises(ValueError, match="factor_rate"):
        audit_debt_covenants(p)

    p = demo_debt_covenants_payload()
    p["financial_metrics"]["monthly_gmv_usd"] = 0.0
    with pytest.raises(ValueError, match="monthly remittance"):
        audit_debt_covenants(p)

    p = demo_debt_covenants_payload()
    p["facilities"][2]["monthly_remittance_usd"] = 1.00  # > 600 months to pay off $169.5K
    with pytest.raises(ValueError, match="exceeds"):
        audit_debt_covenants(p)


def test_rejects_invalid_covenant_code_operator_and_duplicate_code() -> None:
    p = demo_debt_covenants_payload()
    p["covenants"][0]["code"] = "MAGIC_RATIO"
    with pytest.raises(ValueError, match="code"):
        audit_debt_covenants(p)

    p = demo_debt_covenants_payload()
    p["covenants"][0]["operator"] = "=="
    with pytest.raises(ValueError, match="operator"):
        audit_debt_covenants(p)

    p = demo_debt_covenants_payload()
    p["covenants"].append({"code": "DSCR", "operator": ">=", "threshold": 1.10})
    with pytest.raises(ValueError, match="Duplicate covenant code"):
        audit_debt_covenants(p)


def test_rejects_invalid_sofr_shock_bps_bool_float_out_of_bounds() -> None:
    with pytest.raises(ValueError, match="sofr_shock_bps"):
        audit_debt_covenants(demo=True, sofr_shock_bps=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="sofr_shock_bps"):
        audit_debt_covenants(demo=True, sofr_shock_bps=12.5)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="sofr_shock_bps"):
        audit_debt_covenants(demo=True, sofr_shock_bps=50_000)


# ---------------------------------------------------------------------------
# 11. Markdown Formatting & Pipe-Safety
# ---------------------------------------------------------------------------


def test_markdown_contains_all_6_sections_and_golden_values() -> None:
    res = audit_debt_covenants(demo=True)
    md = res["rendered_markdown"]
    assert md == format_debt_covenants_markdown(res)
    assert "### 1. Credit Facilities & Effective Cost of Capital" in md
    assert "### 2. Bank Covenant Compliance Scorecard" in md
    assert "### 3. SOFR Interest-Rate Stress Test Ladder" in md
    assert "### 4. Facility Amortization & Payoff Conservation Tie-Out" in md
    assert "### 5. Balanced Monthly Debt Service & Accrual CPA Journal" in md
    assert "### 6. Credit & Covenant Risk Alerts" in md
    assert "$1,180,000.00" in md
    assert "40.62%" in md
    assert "$52,804.83" in md
    assert res["debt_merkle_root"] in md


def test_markdown_escapes_pipe_characters_and_newlines() -> None:
    payload = demo_debt_covenants_payload()
    payload["shop_name"] = "Pipe | Shop\nInc"
    payload["facilities"][0]["name"] = "Term | Loan\nSeries A"
    res = audit_debt_covenants(payload)
    md = res["rendered_markdown"]
    assert "Pipe \\| Shop Inc" in md
    assert "Term \\| Loan Series A" in md
    term_rows = [ln for ln in md.splitlines() if ln.startswith("| `TERM-01`")]
    assert len(term_rows) == 2  # Section 1 facilities table + Section 4 conservation table
    assert "Term \\| Loan Series A" in term_rows[0]
    # Escaped pipe must not break column count of Section 1 facility table (10 cols => 11 unescaped pipes)
    unescaped_pipes = len(re.findall(r"(?<!\\)\|", term_rows[0]))
    assert unescaped_pipes == 11


def test_markdown_renders_zero_debt_cleanly() -> None:
    payload = _make_healthy_payload()
    payload["facilities"] = []
    res = audit_debt_covenants(payload)
    md = res["rendered_markdown"]
    assert "debt-free balance sheet" in md
    assert "No monthly debt service journal entries posted" in md


def test_markdown_defensive_on_partial_and_empty_dict() -> None:
    md_empty = format_debt_covenants_markdown({})
    assert "## Omni-One Debt Schedule" in md_empty
    md_bad = format_debt_covenants_markdown(
        {
            "shop_name": "Partial Co",
            "sofr_shock_bps": "not-an-int",
            "portfolio_summary": {"total_debt_usd": "bad", "dscr": float("nan")},
            "facilities": [{"facility_id": "X", "facility_type": "RBF", "payoff_months": "oops"}],
        }
    )
    assert "Partial Co" in md_bad
    assert "N/A" in md_bad


def test_decimal_and_currency_string_inputs_produce_identical_merkle_root() -> None:
    base = audit_debt_covenants(demo=True)
    p = demo_debt_covenants_payload()
    p["financial_metrics"]["ebitda_usd"] = "$480,000.00"
    p["financial_metrics"]["cash_usd"] = Decimal("245000.00")
    p["financial_metrics"]["base_sofr_pct"] = Decimal("4.75")
    p["facilities"][0]["opening_principal_usd"] = Decimal("600000.00")
    p["facilities"][2]["factor_rate"] = Decimal("1.13")
    res = audit_debt_covenants(p)
    assert res["debt_merkle_root"] == base["debt_merkle_root"]
    _assert_all_conservation_invariants(res)

