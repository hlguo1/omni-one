"""Comprehensive unit tests for Deterministic Corporate Treasury, FDIC Sweep & T-Bill Yield Ladder Optimizer (`treasury-1.0`)."""
from __future__ import annotations

import ast
import copy
import math
import random
import re
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from omni_one.core.proof import hash_leaf as vcp_hash_leaf
from omni_one.core.proof import hash_node as vcp_hash_node
from omni_one.core.proof import merkle_root as vcp_merkle_root
from omni_one.packs import treasury_sweep as ts
from omni_one.packs.treasury_sweep import (
    ACCOUNT_TYPES,
    ALERT_CODES,
    ALERT_SEVERITIES,
    DESTINATION_TYPES,
    FDIC_INSURANCE_CAP_CENTS,
    FDIC_INSURANCE_CAP_USD,
    SCHEMA_VERSION,
    TREASURY_CHART_OF_ACCOUNTS,
    TREASURY_STATUSES,
    demo_treasury_sweep_payload,
    format_treasury_sweep_markdown,
    optimize_treasury_sweep,
)

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")

_REQUIRED_TOP_LEVEL_KEYS = {
    "schema_version",
    "shop_name",
    "as_of_date",
    "generated_at",
    "status",
    "summary",
    "summary_text",
    "policy",
    "pre_sweep_summary",
    "post_sweep_summary",
    "pre_sweep_accounts",
    "post_sweep_allocations",
    "transfers",
    "journal_entries",
    "total_debits_usd",
    "total_credits_usd",
    "alerts",
    "sweep_conservation_verified",
    "transfer_conservation_verified",
    "fdic_compliance_verified",
    "liquidity_floor_verified",
    "journal_balanced",
    "treasury_merkle_root",
    "rendered_markdown",
}

_REQUIRED_PRE_SUMMARY_KEYS = {
    "total_cash_usd",
    "total_cash_cents",
    "uninsured_exposure_usd",
    "uninsured_pct",
    "blended_apy_pct",
    "annual_gross_yield_usd",
    "annual_after_tax_yield_usd",
}

_REQUIRED_POST_SUMMARY_KEYS = {
    "total_cash_usd",
    "total_cash_cents",
    "uninsured_exposure_usd",
    "uninsured_pct",
    "blended_apy_pct",
    "tax_equivalent_apy_pct",
    "annual_gross_yield_usd",
    "annual_after_tax_yield_usd",
    "incremental_gross_yield_usd",
    "incremental_after_tax_yield_usd",
    "state_tax_saved_usd",
    "t0_liquid_cash_usd",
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


def _assert_core_invariants(
    res: dict[str, Any],
    *,
    expect_fdic_compliant: bool = True,
    expect_liquidity_met: bool = True,
) -> None:
    """Assert exact 0c conservation, transfer simulation parity, CPA journal balance, and Merkle integrity."""
    _assert_no_nonfinite_floats(res)

    assert res["schema_version"] == SCHEMA_VERSION
    assert res["status"] in TREASURY_STATUSES
    assert res["sweep_conservation_verified"] is True
    assert res["transfer_conservation_verified"] is True
    assert res["journal_balanced"] is True
    if expect_fdic_compliant:
        assert res["fdic_compliance_verified"] is True
    if expect_liquidity_met:
        assert res["liquidity_floor_verified"] is True
    assert _HEX64_RE.match(res["treasury_merkle_root"])

    pre = res["pre_sweep_summary"]
    post = res["post_sweep_summary"]
    pol = res["policy"]

    # 1. Exact 0c sweep conservation
    pre_total = sum(a["balance_cents"] for a in res["pre_sweep_accounts"])
    post_total = sum(a["balance_cents"] for a in res["post_sweep_allocations"])
    assert pre_total == pre["total_cash_cents"] == post["total_cash_cents"] == post_total

    # 2. Exact 0c transfer simulation parity
    sim = {a["account_id"]: a["pre_balance_cents"] for a in res["post_sweep_allocations"]}
    xfer_total = 0
    for xfer in res["transfers"]:
        amt = xfer["amount_cents"]
        assert amt > 0
        sim[xfer["from_account_id"]] -= amt
        sim[xfer["to_account_id"]] += amt
        xfer_total += amt
    for alloc in res["post_sweep_allocations"]:
        assert sim[alloc["account_id"]] == alloc["balance_cents"]
        assert alloc["balance_cents"] - alloc["pre_balance_cents"] == alloc["net_change_cents"]
        assert alloc["insured_cents"] + alloc["uninsured_cents"] == alloc["balance_cents"]
        assert (
            alloc["annual_federal_tax_cents"]
            + alloc["annual_state_tax_cents"]
            + alloc["annual_after_tax_yield_cents"]
            == alloc["annual_gross_yield_cents"]
        )
    assert xfer_total == post["total_transferred_cents"]

    # 3. Exact 0c CPA journal balance & tie-out to transfers
    dr_sum = sum(e["debit_cents"] for e in res["journal_entries"])
    cr_sum = sum(e["credit_cents"] for e in res["journal_entries"])
    assert dr_sum == cr_sum == res["total_debits_cents"] == res["total_credits_cents"] == xfer_total
    assert res["total_debits_usd"] == res["total_credits_usd"]

    # 4. FDIC per-charter compliance check when expected
    if expect_fdic_compliant:
        assert post["uninsured_exposure_cents"] == 0
        charter_totals: dict[str, int] = {}
        for alloc in res["post_sweep_allocations"]:
            if alloc["account_type"] in ("DEPOSITORY_CHECKING", "DEPOSITORY_SAVINGS"):
                ch = alloc["bank_charter"]
                charter_totals[ch] = charter_totals.get(ch, 0) + alloc["balance_cents"]
        for ch, bal in charter_totals.items():
            assert bal <= pol["fdic_cap_per_charter_cents"], (
                f"Charter {ch} exceeded FDIC cap: {bal} > {pol['fdic_cap_per_charter_cents']}"
            )

    # 5. Liquidity floor check when expected
    if expect_liquidity_met:
        eff_floor = min(pol["required_liquid_cash_cents"], pre_total)
        assert post["t0_liquid_cash_cents"] >= eff_floor

    # 6. Alert vocabulary
    for alert in res["alerts"]:
        assert alert["code"] in ALERT_CODES
        assert alert["severity"] in ALERT_SEVERITIES


def _standard_destinations() -> list[dict[str, Any]]:
    return copy.deepcopy(demo_treasury_sweep_payload()["destinations"])


# ---------------------------------------------------------------------------
# 1. Public API, Constants, Pure Stdlib & Python 3.10-3.12 Hygiene
# ---------------------------------------------------------------------------


def test_public_api_constants_and_exports() -> None:
    assert SCHEMA_VERSION == "treasury-1.0"
    assert FDIC_INSURANCE_CAP_USD == 250000.0
    assert FDIC_INSURANCE_CAP_CENTS == 25_000_000
    assert set(TREASURY_STATUSES) == {
        "OPTIMIZED",
        "SWEEP_ACTION_RECOMMENDED",
        "FDIC_RISK_CRITICAL",
    }
    assert set(ACCOUNT_TYPES) == {
        "DEPOSITORY_CHECKING",
        "DEPOSITORY_SAVINGS",
        "FDIC_SWEEP_NETWORK",
        "GOV_MMF",
        "US_TBILL",
    }
    assert set(DESTINATION_TYPES) == {"FDIC_SWEEP_NETWORK", "GOV_MMF", "US_TBILL"}
    assert set(ALERT_CODES) == {
        "UNINSURED_DEPOSIT_RISK",
        "IDLE_CASH_YIELD_DRAG",
        "STATE_TAX_EXEMPT_TREASURY_UPSIDE",
        "CONCENTRATION_SINGLE_BANK",
    }
    assert set(ALERT_SEVERITIES) == {"CRITICAL", "HIGH", "MEDIUM", "INFO"}
    assert {"1010", "1015", "1020", "1030", "1040", "1050"} == set(TREASURY_CHART_OF_ACCOUNTS.keys())
    assert {
        "SCHEMA_VERSION",
        "FDIC_INSURANCE_CAP_USD",
        "FDIC_INSURANCE_CAP_CENTS",
        "demo_treasury_sweep_payload",
        "optimize_treasury_sweep",
        "format_treasury_sweep_markdown",
    }.issubset(set(ts.__all__))


def test_pure_stdlib_only_zero_type_ignore_and_py310_utc_hygiene() -> None:
    src_path = Path(ts.__file__).resolve()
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
    samples = ['{"claim":"a","v":1}', '{"claim":"b","v":2}', '{"claim":"c","v":3}']
    ts_leaves = [ts._hash_leaf(s) for s in samples]
    vcp_leaves = [vcp_hash_leaf(s) for s in samples]
    assert ts_leaves == vcp_leaves
    assert ts._hash_node(ts_leaves[0], ts_leaves[1]) == vcp_hash_node(vcp_leaves[0], vcp_leaves[1])
    assert ts._merkle_root(ts_leaves) == vcp_merkle_root(vcp_leaves)


def test_top_level_and_summary_contract_keys_and_timestamps() -> None:
    res = optimize_treasury_sweep(demo=True)
    assert _REQUIRED_TOP_LEVEL_KEYS.issubset(res.keys())
    assert _REQUIRED_PRE_SUMMARY_KEYS.issubset(res["pre_sweep_summary"].keys())
    assert _REQUIRED_POST_SUMMARY_KEYS.issubset(res["post_sweep_summary"].keys())
    assert res["schema_version"] == "treasury-1.0"
    assert res["deterministic"] is True
    assert res["offline"] is True
    assert res["free"] is True
    assert isinstance(res["summary"], str) and len(res["summary"]) > 20
    assert isinstance(res["summary_text"], str) and len(res["summary_text"]) > 20
    parsed_dt = datetime.fromisoformat(res["generated_at"])
    assert parsed_dt.tzinfo is not None
    _assert_core_invariants(res)


# ---------------------------------------------------------------------------
# 2. Demo Golden Metrics & End-to-End Verification
# ---------------------------------------------------------------------------


def test_demo_pre_sweep_audit_golden_metrics() -> None:
    res = optimize_treasury_sweep(demo=True)
    pre = res["pre_sweep_summary"]
    assert pre["total_cash_cents"] == 145_000_000
    assert pre["total_cash_usd"] == 1_450_000.0
    assert pre["fdic_insured_usd"] == 650_000.0
    assert pre["uninsured_exposure_cents"] == 80_000_000
    assert pre["uninsured_exposure_usd"] == 800_000.0
    assert pre["uninsured_pct"] == 55.17
    assert pre["blended_apy_pct"] == 0.37
    assert pre["annual_gross_yield_usd"] == 5_360.0
    assert pre["annual_federal_tax_usd"] == 1_286.4
    assert pre["annual_state_tax_usd"] == 498.48
    assert pre["annual_after_tax_yield_usd"] == 3_575.12
    assert pre["max_single_bank_charter"] == "Choice Financial Group"
    assert pre["max_single_bank_usd"] == 920_000.0
    assert pre["max_single_bank_pct"] == 63.45

    by_id = {a["account_id"]: a for a in res["pre_sweep_accounts"]}
    assert by_id["CHK-01"]["uninsured_usd"] == 670_000.0
    assert by_id["CHK-01"]["insured_usd"] == 250_000.0
    assert by_id["SAV-01"]["uninsured_usd"] == 130_000.0
    assert by_id["SAV-01"]["insured_usd"] == 250_000.0
    assert by_id["CHK-02"]["uninsured_usd"] == 0.0
    assert by_id["CHK-02"]["insured_usd"] == 150_000.0


def test_demo_post_sweep_zero_uninsured_and_optimal_allocations() -> None:
    res = optimize_treasury_sweep(demo=True)
    post = res["post_sweep_summary"]
    assert post["total_cash_usd"] == 1_450_000.0
    assert post["uninsured_exposure_cents"] == 0
    assert post["uninsured_exposure_usd"] == 0.0
    assert post["uninsured_pct"] == 0.0
    assert post["uninsured_reduction_usd"] == 800_000.0
    assert post["t0_liquid_cash_usd"] == 450_000.0
    assert post["tbill_ladder_total_usd"] == 1_000_000.0

    by_id = {a["account_id"]: a for a in res["post_sweep_allocations"]}
    assert by_id["CHK-01"]["balance_usd"] == 50_000.0
    assert by_id["CHK-02"]["balance_usd"] == 150_000.0
    assert by_id["SAV-01"]["balance_usd"] == 0.0
    assert by_id["SWEEP-ICS"]["balance_usd"] == 0.0
    assert by_id["MMF-GOV"]["balance_usd"] == 250_000.0
    assert by_id["TBILL-4W"]["balance_cents"] == 32_862_191
    assert by_id["TBILL-13W"]["balance_cents"] == 33_922_261
    assert by_id["TBILL-26W"]["balance_cents"] == 33_215_548
    assert (
        by_id["TBILL-4W"]["balance_cents"]
        + by_id["TBILL-13W"]["balance_cents"]
        + by_id["TBILL-26W"]["balance_cents"]
        == 100_000_000
    )
    # Highest-yielding 13W T-Bill receives the largest ladder share
    assert by_id["TBILL-13W"]["balance_cents"] > by_id["TBILL-26W"]["balance_cents"] > by_id["TBILL-4W"]["balance_cents"]


def test_demo_post_sweep_yield_tey_and_state_tax_savings_golden() -> None:
    res = optimize_treasury_sweep(demo=True)
    post = res["post_sweep_summary"]
    assert post["blended_apy_pct"] == 4.03
    assert post["yield_pickup_bps"] == 366
    assert post["tax_equivalent_apy_pct"] == 4.45
    assert post["annual_gross_yield_usd"] == 58_474.92
    assert post["annual_federal_tax_usd"] == 14_033.98
    assert post["annual_state_tax_usd"] == 16.28
    assert post["annual_after_tax_yield_usd"] == 44_424.66
    assert post["incremental_gross_yield_usd"] == 53_114.92
    assert post["incremental_after_tax_yield_usd"] == 40_849.54
    assert post["state_tax_saved_usd"] == 5_421.9


def test_demo_transfers_and_balanced_cpa_journal_golden() -> None:
    res = optimize_treasury_sweep(demo=True)
    assert len(res["transfers"]) == 5
    assert sum(t["amount_cents"] for t in res["transfers"]) == 125_000_000
    assert res["post_sweep_summary"]["total_transferred_usd"] == 1_250_000.0
    assert res["total_debits_usd"] == 1_250_000.0
    assert res["total_credits_usd"] == 1_250_000.0
    assert res["journal_balanced"] is True

    dr_by_gl = {e["account_code"]: e["debit_usd"] for e in res["journal_entries"] if e["debit_cents"] > 0}
    cr_by_gl = {e["account_code"]: e["credit_usd"] for e in res["journal_entries"] if e["credit_cents"] > 0}
    assert dr_by_gl == {"1040": 250_000.0, "1050": 1_000_000.0}
    assert cr_by_gl == {"1010": 870_000.0, "1020": 380_000.0}


def test_demo_alerts_and_status_golden() -> None:
    res = optimize_treasury_sweep(demo=True)
    assert res["status"] == "FDIC_RISK_CRITICAL"
    alerts_by_code = {a["code"]: a for a in res["alerts"]}
    assert set(alerts_by_code.keys()) == {
        "UNINSURED_DEPOSIT_RISK",
        "CONCENTRATION_SINGLE_BANK",
        "IDLE_CASH_YIELD_DRAG",
        "STATE_TAX_EXEMPT_TREASURY_UPSIDE",
    }
    assert alerts_by_code["UNINSURED_DEPOSIT_RISK"]["severity"] == "CRITICAL"
    assert alerts_by_code["UNINSURED_DEPOSIT_RISK"]["amount_usd"] == 800_000.0
    assert alerts_by_code["CONCENTRATION_SINGLE_BANK"]["severity"] == "HIGH"
    assert alerts_by_code["CONCENTRATION_SINGLE_BANK"]["amount_usd"] == 920_000.0
    assert alerts_by_code["IDLE_CASH_YIELD_DRAG"]["severity"] == "HIGH"
    assert alerts_by_code["IDLE_CASH_YIELD_DRAG"]["amount_usd"] == 53_114.92
    assert alerts_by_code["STATE_TAX_EXEMPT_TREASURY_UPSIDE"]["severity"] == "INFO"
    assert alerts_by_code["STATE_TAX_EXEMPT_TREASURY_UPSIDE"]["amount_usd"] == 5_421.9


def test_demo_payload_returns_fresh_independent_copy() -> None:
    p1 = demo_treasury_sweep_payload()
    p2 = demo_treasury_sweep_payload()
    assert p1 == p2
    p1["accounts"][0]["balance_usd"] = 1.0
    assert p2["accounts"][0]["balance_usd"] == 920_000.0


# ---------------------------------------------------------------------------
# 3. Exact 0c Conservation, Hamilton Largest-Remainder & Idempotency
# ---------------------------------------------------------------------------


def test_hamilton_apportionment_exact_cents_prime_and_edge_cases() -> None:
    assert ts._apportion_hamilton(0, [Decimal("1"), Decimal("2")]) == [0, 0]
    assert ts._apportion_hamilton(1, [Decimal("1"), Decimal("1"), Decimal("1")]) == [1, 0, 0]
    assert ts._apportion_hamilton(2, [Decimal("1"), Decimal("1"), Decimal("1")]) == [1, 1, 0]
    alloc = ts._apportion_hamilton(10_000_001, [Decimal("4.65"), Decimal("4.80"), Decimal("4.70")])
    assert sum(alloc) == 10_000_001
    assert all(x > 0 for x in alloc)
    seven_way = ts._apportion_hamilton(123_456_789, [Decimal("1")] * 7)
    assert sum(seven_way) == 123_456_789
    assert max(seven_way) - min(seven_way) <= 1


def test_hamilton_capped_water_filling_exact_conservation() -> None:
    alloc, rem = ts._apportion_hamilton_capped(
        100_000,
        [Decimal("50"), Decimal("30"), Decimal("20")],
        [20_000, None, 15_000],
    )
    assert alloc[0] == 20_000
    assert alloc[2] == 15_000
    assert alloc[1] == 65_000
    assert rem == 0
    assert sum(alloc) + rem == 100_000


def test_hamilton_capped_reports_exact_unallocated_when_all_capped() -> None:
    alloc, rem = ts._apportion_hamilton_capped(
        100_000,
        [Decimal("1"), Decimal("1")],
        [30_000, 40_000],
    )
    assert alloc == [30_000, 40_000]
    assert rem == 30_000


def test_idempotency_resubmitting_post_sweep_state_yields_optimized() -> None:
    first = optimize_treasury_sweep(demo=True)
    base = demo_treasury_sweep_payload()
    # Feed post-sweep allocations back as pre-sweep accounts along with the same destinations
    post_accounts = []
    for alloc in first["post_sweep_allocations"]:
        acct: dict[str, Any] = {
            "account_id": alloc["account_id"],
            "name": alloc["name"],
            "institution": alloc["institution"],
            "bank_charter": alloc["bank_charter"],
            "account_type": alloc["account_type"],
            "balance_cents": alloc["balance_cents"],
            "apy_pct": alloc["apy_pct"],
            "fdic_insured": alloc["fdic_insured"],
            "liquidity": alloc["liquidity"],
            "state_tax_exempt": alloc["state_tax_exempt"],
            "gl_account_code": alloc["gl_account_code"],
        }
        if alloc["account_type"] == "US_TBILL":
            acct["maturity_days"] = alloc["maturity_days"]
        if alloc["account_type"] == "FDIC_SWEEP_NETWORK":
            acct["partner_bank_charters"] = 4
        post_accounts.append(acct)

    second = optimize_treasury_sweep(
        {
            "shop_name": base["shop_name"],
            "as_of_date": base["as_of_date"],
            "policy": base["policy"],
            "accounts": post_accounts,
            "destinations": base["destinations"],
        }
    )
    _assert_core_invariants(second)
    assert second["status"] == "OPTIMIZED"
    assert second["transfers"] == []
    assert second["journal_entries"] == []
    assert second["pre_sweep_summary"]["uninsured_exposure_cents"] == 0
    assert second["post_sweep_summary"]["uninsured_exposure_cents"] == 0
    assert second["post_sweep_summary"]["incremental_gross_yield_cents"] == 0


def test_explicit_destination_target_weights_exact_conservation() -> None:
    payload = demo_treasury_sweep_payload()
    # Explicit 10% SWEEP-ICS, 30% MMF-GOV, 60% TBILL-13W
    for d in payload["destinations"]:
        if d["destination_id"] == "SWEEP-ICS":
            d["target_weight"] = 10
        elif d["destination_id"] == "MMF-GOV":
            d["target_weight"] = 30
        elif d["destination_id"] == "TBILL-13W":
            d["target_weight"] = 60
        else:
            d["target_weight"] = 0

    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res)
    by_id = {a["account_id"]: a for a in res["post_sweep_allocations"]}
    assert by_id["SWEEP-ICS"]["balance_usd"] == 125_000.0
    assert by_id["MMF-GOV"]["balance_usd"] == 375_000.0
    assert by_id["TBILL-13W"]["balance_usd"] == 750_000.0
    assert by_id["TBILL-4W"]["balance_usd"] == 0.0
    assert by_id["TBILL-26W"]["balance_usd"] == 0.0


@pytest.mark.parametrize("tranche_pct", [0.0, 25.0, 50.0, 100.0])
def test_custom_liquidity_tranche_pct_preserves_invariants(tranche_pct: float) -> None:
    payload = demo_treasury_sweep_payload()
    payload["policy"]["liquidity_tranche_pct"] = tranche_pct
    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res)
    by_id = {a["account_id"]: a for a in res["post_sweep_allocations"]}
    expected_mmf = round(1_250_000.0 * tranche_pct / 100.0, 2)
    assert by_id["MMF-GOV"]["balance_usd"] == expected_mmf
    assert res["post_sweep_summary"]["tbill_ladder_total_usd"] == round(1_250_000.0 - expected_mmf, 2)


def test_randomized_multi_bank_portfolios_always_satisfy_all_5_invariants() -> None:
    rng = random.Random(20261207)
    for trial in range(15):
        n_banks = rng.randint(1, 5)
        accounts = []
        for b in range(n_banks):
            atype = "DEPOSITORY_CHECKING" if b % 2 == 0 else "DEPOSITORY_SAVINGS"
            bal = round(rng.uniform(0.01, 1_500_000.0), 2)
            accounts.append(
                {
                    "account_id": f"ACC-{trial}-{b}",
                    "name": f"Bank Account {b}",
                    "institution": f"Bank {b}",
                    "bank_charter": f"Charter {b % max(1, n_banks - 1)}",
                    "account_type": atype,
                    "balance_usd": bal,
                    "apy_pct": round(rng.uniform(0.0, 3.0), 2),
                }
            )
        payload = {
            "shop_name": f"Random Co #{trial}",
            "as_of_date": "2026-12-07",
            "policy": {
                "operating_cash_floor_usd": round(rng.uniform(0.0, 450_000.0), 2),
                "upcoming_30d_obligations_usd": round(rng.uniform(0.0, 350_000.0), 2),
                "state_tax_rate_pct": round(rng.uniform(0.0, 13.3), 2),
                "federal_tax_rate_pct": round(rng.uniform(0.0, 37.0), 2),
            },
            "accounts": accounts,
            "destinations": _standard_destinations(),
        }
        res = optimize_treasury_sweep(payload)
        _assert_core_invariants(res, expect_fdic_compliant=True, expect_liquidity_met=True)


# ---------------------------------------------------------------------------
# 4. FDIC Charter Compliance, Concentration & Bank Risk Scenarios
# ---------------------------------------------------------------------------


def test_single_bank_catastrophic_uninsured_exposure() -> None:
    payload = {
        "shop_name": "SVB-Risk Startup Inc",
        "as_of_date": "2026-12-07",
        "policy": {
            "operating_cash_floor_usd": 200_000.00,
            "upcoming_30d_obligations_usd": 150_000.00,
            "state_tax_rate_pct": 9.30,
            "federal_tax_rate_pct": 24.00,
        },
        "accounts": [
            {
                "account_id": "CHK-ONLY",
                "name": "Sole Operating Account",
                "institution": "Single Concentration Bank",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": 2_000_000.00,
                "apy_pct": 0.01,
            }
        ],
        "destinations": _standard_destinations(),
    }
    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res)
    assert res["status"] == "FDIC_RISK_CRITICAL"
    assert res["pre_sweep_summary"]["uninsured_exposure_usd"] == 1_750_000.0
    assert res["pre_sweep_summary"]["uninsured_pct"] == 87.5
    assert res["post_sweep_summary"]["uninsured_exposure_usd"] == 0.0
    assert res["post_sweep_summary"]["uninsured_reduction_usd"] == 1_750_000.0

    alerts_by_code = {a["code"]: a for a in res["alerts"]}
    assert alerts_by_code["UNINSURED_DEPOSIT_RISK"]["severity"] == "CRITICAL"
    assert alerts_by_code["CONCENTRATION_SINGLE_BANK"]["severity"] == "CRITICAL"
    assert alerts_by_code["IDLE_CASH_YIELD_DRAG"]["severity"] == "HIGH"


def test_multiple_accounts_same_bank_charter_share_single_250k_fdic_cap() -> None:
    payload = {
        "shop_name": "Shared Charter Co",
        "policy": {
            "operating_cash_floor_usd": 300_000.00,
            "state_tax_rate_pct": 9.30,
            "federal_tax_rate_pct": 24.00,
        },
        "accounts": [
            {
                "account_id": "CHK-A",
                "name": "Checking A",
                "institution": "Choice Bank Checking",
                "bank_charter": "Choice Financial Charter",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": 200_000.00,
                "apy_pct": 0.05,
            },
            {
                "account_id": "CHK-B",
                "name": "Checking B",
                "institution": "Choice Bank Payroll",
                "bank_charter": "Choice Financial Charter",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": 180_000.00,
                "apy_pct": 0.10,
            },
        ],
        "destinations": _standard_destinations(),
    }
    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res)
    # Pre-sweep combined balance at Choice Financial Charter = $380k -> $130k uninsured!
    assert res["pre_sweep_summary"]["fdic_insured_usd"] == 250_000.0
    assert res["pre_sweep_summary"]["uninsured_exposure_usd"] == 130_000.0
    # Post-sweep combined depository at Choice Financial Charter MUST be <= $250k!
    by_id = {a["account_id"]: a for a in res["post_sweep_allocations"]}
    assert by_id["CHK-A"]["balance_cents"] + by_id["CHK-B"]["balance_cents"] <= FDIC_INSURANCE_CAP_CENTS
    assert res["post_sweep_summary"]["uninsured_exposure_usd"] == 0.0
    # Remaining $50k of $300k floor spills to T+0 MMF-GOV
    assert res["post_sweep_summary"]["t0_liquid_cash_usd"] >= 300_000.0


def test_operating_floor_above_fdic_cap_spills_liquidity_to_t0_sweep() -> None:
    payload = {
        "shop_name": "High Payroll Co",
        "policy": {
            "operating_cash_floor_usd": 400_000.00,
            "upcoming_30d_obligations_usd": 100_000.00,
            "state_tax_rate_pct": 9.30,
            "federal_tax_rate_pct": 24.00,
        },
        "accounts": [
            {
                "account_id": "CHK-01",
                "name": "Primary Checking",
                "institution": "Single Bank NA",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": 1_000_000.00,
                "apy_pct": 0.05,
            }
        ],
        "destinations": _standard_destinations(),
    }
    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res)
    by_id = {a["account_id"]: a for a in res["post_sweep_allocations"]}
    # CHK-01 strictly capped at $250k; $150k spillover + 20% of $600k excess = $270k in MMF-GOV
    assert by_id["CHK-01"]["balance_usd"] == 250_000.0
    assert by_id["MMF-GOV"]["balance_usd"] == 270_000.0
    assert res["post_sweep_summary"]["t0_liquid_cash_usd"] == 520_000.0
    assert res["post_sweep_summary"]["tbill_ladder_total_usd"] == 480_000.0
    assert res["fdic_compliance_verified"] is True
    assert res["liquidity_floor_verified"] is True


def test_upcoming_30d_obligations_exceeding_floor_controls_liquidity() -> None:
    payload = demo_treasury_sweep_payload()
    payload["policy"]["operating_cash_floor_usd"] = 100_000.00
    payload["policy"]["upcoming_30d_obligations_usd"] = 350_000.00
    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res)
    assert res["policy"]["required_liquid_cash_usd"] == 350_000.0
    assert res["post_sweep_summary"]["t0_liquid_cash_usd"] >= 350_000.0


def test_fdic_sweep_network_only_respects_partner_charter_capacity_and_flags_overflow() -> None:
    payload = {
        "shop_name": "Capped Sweep Co",
        "policy": {
            "operating_cash_floor_usd": 100_000.00,
            "state_tax_rate_pct": 0.0,
            "federal_tax_rate_pct": 21.0,
        },
        "accounts": [
            {
                "account_id": "CHK-01",
                "name": "Checking",
                "institution": "Bank A",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": 900_000.00,
                "apy_pct": 0.10,
            }
        ],
        "destinations": [
            {
                "destination_id": "SWEEP-2",
                "name": "2-Charter Sweep",
                "account_type": "FDIC_SWEEP_NETWORK",
                "partner_bank_charters": 2,  # $500k FDIC capacity
                "apy_pct": 4.10,
            }
        ],
    }
    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res, expect_fdic_compliant=False, expect_liquidity_met=True)
    by_id = {a["account_id"]: a for a in res["post_sweep_allocations"]}
    # $500k into SWEEP-2, remaining $400k stays in CHK-01 ($250k insured + $150k unavoidable uninsured)
    assert by_id["SWEEP-2"]["balance_usd"] == 500_000.0
    assert by_id["SWEEP-2"]["uninsured_usd"] == 0.0
    assert by_id["CHK-01"]["balance_usd"] == 400_000.0
    assert by_id["CHK-01"]["uninsured_usd"] == 150_000.0
    assert res["post_sweep_summary"]["uninsured_exposure_usd"] == 150_000.0
    assert res["fdic_compliance_verified"] is False
    assert res["status"] == "FDIC_RISK_CRITICAL"


def test_non_fdic_depository_account_swept_completely_into_protected_custody() -> None:
    payload = {
        "shop_name": "Fintech Non-FDIC Co",
        "policy": {"operating_cash_floor_usd": 50_000.00},
        "accounts": [
            {
                "account_id": "UNINS-01",
                "name": "Uninsured Fintech Wallet",
                "institution": "Uninsured Platform",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": 200_000.00,
                "apy_pct": 0.25,
                "fdic_insured": False,
            }
        ],
        "destinations": _standard_destinations(),
    }
    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res)
    assert res["pre_sweep_summary"]["uninsured_exposure_usd"] == 200_000.0
    assert res["pre_sweep_summary"]["uninsured_pct"] == 100.0
    by_id = {a["account_id"]: a for a in res["post_sweep_allocations"]}
    assert by_id["UNINS-01"]["balance_usd"] == 0.0
    assert res["post_sweep_summary"]["uninsured_exposure_usd"] == 0.0


def test_high_yield_insured_savings_retained_when_beating_sweep_destinations() -> None:
    payload = {
        "shop_name": "Promo HYSA Co",
        "policy": {
            "operating_cash_floor_usd": 50_000.00,
            "state_tax_rate_pct": 0.0,
            "federal_tax_rate_pct": 24.0,
        },
        "accounts": [
            {
                "account_id": "CHK-01",
                "name": "Operating Checking",
                "institution": "Bank A",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": 50_000.00,
                "apy_pct": 0.05,
            },
            {
                "account_id": "SAV-PROMO",
                "name": "Promo 5.50% HYSA",
                "institution": "Bank B",
                "account_type": "DEPOSITORY_SAVINGS",
                "balance_usd": 200_000.00,
                "apy_pct": 5.50,
            },
        ],
        "destinations": [
            {
                "destination_id": "SWEEP-ICS",
                "name": "Insured Sweep",
                "account_type": "FDIC_SWEEP_NETWORK",
                "partner_bank_charters": 4,
                "apy_pct": 4.10,
            }
        ],
    }
    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res)
    by_id = {a["account_id"]: a for a in res["post_sweep_allocations"]}
    assert by_id["SAV-PROMO"]["balance_usd"] == 200_000.0
    assert by_id["SWEEP-ICS"]["balance_usd"] == 0.0
    assert res["transfers"] == []
    assert res["status"] == "OPTIMIZED"


def test_depository_only_rebalance_eliminates_uninsured_across_two_banks() -> None:
    payload = {
        "shop_name": "Two-Bank No-Treasury Co",
        "policy": {"operating_cash_floor_usd": 100_000.00},
        "accounts": [
            {
                "account_id": "CHK-A",
                "name": "Bank A Checking",
                "institution": "Bank A",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": 400_000.00,
                "apy_pct": 0.10,
            },
            {
                "account_id": "SAV-B",
                "name": "Bank B Savings",
                "institution": "Bank B",
                "account_type": "DEPOSITORY_SAVINGS",
                "balance_usd": 50_000.00,
                "apy_pct": 2.00,
            },
        ],
        "destinations": [],
    }
    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res)
    assert res["pre_sweep_summary"]["uninsured_exposure_usd"] == 150_000.0
    assert res["post_sweep_summary"]["uninsured_exposure_usd"] == 0.0
    by_id = {a["account_id"]: a for a in res["post_sweep_allocations"]}
    assert by_id["CHK-A"]["balance_usd"] == 200_000.0
    assert by_id["SAV-B"]["balance_usd"] == 250_000.0


# ---------------------------------------------------------------------------
# 5. Small-Cash, Zero-Cash & Status Transitions
# ---------------------------------------------------------------------------


def test_small_cash_below_operating_floor_stays_liquid_and_optimized() -> None:
    payload = {
        "shop_name": "Early Stage Shop",
        "policy": {
            "operating_cash_floor_usd": 200_000.00,
            "upcoming_30d_obligations_usd": 80_000.00,
            "state_tax_rate_pct": 9.30,
            "federal_tax_rate_pct": 24.00,
        },
        "accounts": [
            {
                "account_id": "CHK-01",
                "name": "Operating Checking",
                "institution": "Mercury / Choice Financial",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": 110_000.00,
                "apy_pct": 0.05,
            }
        ],
        "destinations": _standard_destinations(),
    }
    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res)
    assert res["status"] == "OPTIMIZED"
    assert res["transfers"] == []
    assert res["journal_entries"] == []
    assert res["post_sweep_summary"]["t0_liquid_cash_usd"] == 110_000.0
    assert res["post_sweep_summary"]["tbill_ladder_total_usd"] == 0.0
    assert res["policy"]["effective_liquidity_floor_usd"] == 110_000.0
    # Must NOT raise false concentration alert when fully FDIC-insured
    assert not any(a["code"] == "CONCENTRATION_SINGLE_BANK" for a in res["alerts"])


def test_small_cash_in_savings_below_floor_sweeps_to_t0_mmf_not_tbills() -> None:
    payload = {
        "shop_name": "Savings-Only Small Shop",
        "policy": {
            "operating_cash_floor_usd": 200_000.00,
            "state_tax_rate_pct": 9.30,
            "federal_tax_rate_pct": 24.00,
        },
        "accounts": [
            {
                "account_id": "SAV-01",
                "name": "Low Yield Savings",
                "institution": "Local Bank",
                "account_type": "DEPOSITORY_SAVINGS",
                "balance_usd": 120_000.00,
                "apy_pct": 0.50,
            }
        ],
        "destinations": _standard_destinations(),
    }
    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res)
    assert res["post_sweep_summary"]["t0_liquid_cash_usd"] == 120_000.0
    assert res["post_sweep_summary"]["tbill_ladder_total_usd"] == 0.0
    by_id = {a["account_id"]: a for a in res["post_sweep_allocations"]}
    assert by_id["MMF-GOV"]["balance_usd"] == 120_000.0
    assert res["status"] == "SWEEP_ACTION_RECOMMENDED"


def test_zero_cash_all_accounts_zero() -> None:
    payload = {
        "shop_name": "Zero Cash Co",
        "policy": {
            "operating_cash_floor_usd": 200_000.00,
            "state_tax_rate_pct": 9.30,
            "federal_tax_rate_pct": 24.00,
        },
        "accounts": [
            {
                "account_id": "CHK-01",
                "name": "Checking",
                "institution": "Bank A",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": 0.0,
                "apy_pct": 0.05,
            }
        ],
        "destinations": _standard_destinations(),
    }
    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res)
    assert res["status"] == "OPTIMIZED"
    assert res["pre_sweep_summary"]["total_cash_usd"] == 0.0
    assert res["post_sweep_summary"]["total_cash_usd"] == 0.0
    assert res["pre_sweep_summary"]["blended_apy_pct"] == 0.0
    assert res["post_sweep_summary"]["blended_apy_pct"] == 0.0
    assert res["post_sweep_summary"]["tax_equivalent_apy_pct"] == 0.0
    assert res["transfers"] == []
    assert res["journal_entries"] == []
    assert res["alerts"] == []


def test_empty_accounts_list_graceful_zero_state() -> None:
    res = optimize_treasury_sweep({"accounts": [], "destinations": _standard_destinations()})
    _assert_core_invariants(res)
    assert res["status"] == "OPTIMIZED"
    assert res["pre_sweep_summary"]["total_cash_cents"] == 0
    assert res["post_sweep_summary"]["total_cash_cents"] == 0


def test_sweep_action_recommended_when_insured_but_idle_cash_drags_yield() -> None:
    payload = {
        "shop_name": "Idle Insured Co",
        "policy": {
            "operating_cash_floor_usd": 150_000.00,
            "state_tax_rate_pct": 9.30,
            "federal_tax_rate_pct": 24.00,
        },
        "accounts": [
            {
                "account_id": "CHK-A",
                "name": "Checking A",
                "institution": "Bank A",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": 200_000.00,
                "apy_pct": 0.05,
            },
            {
                "account_id": "CHK-B",
                "name": "Checking B",
                "institution": "Bank B",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": 200_000.00,
                "apy_pct": 0.05,
            },
        ],
        "destinations": _standard_destinations(),
    }
    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res)
    assert res["pre_sweep_summary"]["uninsured_exposure_usd"] == 0.0
    assert res["status"] == "SWEEP_ACTION_RECOMMENDED"
    assert len(res["transfers"]) > 0
    assert res["post_sweep_summary"]["incremental_gross_yield_usd"] > 10_000.0
    assert any(a["code"] == "IDLE_CASH_YIELD_DRAG" for a in res["alerts"])
    assert not any(a["code"] == "UNINSURED_DEPOSIT_RISK" for a in res["alerts"])


def test_moderate_uninsured_exposure_raises_high_alert_and_sweep_recommended() -> None:
    payload = {
        "shop_name": "Moderate Risk Co",
        "policy": {
            "operating_cash_floor_usd": 100_000.00,
            "state_tax_rate_pct": 5.0,
            "federal_tax_rate_pct": 24.0,
        },
        "accounts": [
            {
                "account_id": "CHK-A",
                "name": "Checking A",
                "institution": "Bank A",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": 270_000.00,  # $20k uninsured (4% of $500k)
                "apy_pct": 0.10,
            },
            {
                "account_id": "CHK-B",
                "name": "Checking B",
                "institution": "Bank B",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": 230_000.00,
                "apy_pct": 0.10,
            },
        ],
        "destinations": _standard_destinations(),
    }
    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res)
    assert res["pre_sweep_summary"]["uninsured_exposure_usd"] == 20_000.0
    assert res["pre_sweep_summary"]["uninsured_pct"] == 4.0
    assert res["status"] == "SWEEP_ACTION_RECOMMENDED"
    unins_alert = next(a for a in res["alerts"] if a["code"] == "UNINSURED_DEPOSIT_RISK")
    assert unins_alert["severity"] == "HIGH"


# ---------------------------------------------------------------------------
# 6. State-Tax Exemption Math & TEY (0% TX/FL vs 9.3% CA vs 13.3% Top Bracket)
# ---------------------------------------------------------------------------


def test_state_tax_exemption_zero_pct_tx_fl_vs_9_3_ca_vs_13_3_top_bracket() -> None:
    tx = optimize_treasury_sweep(demo=True, state_tax_rate_pct=0.0, federal_tax_rate_pct=24.0)
    ca = optimize_treasury_sweep(demo=True, state_tax_rate_pct=9.30, federal_tax_rate_pct=24.0)
    ca_top = optimize_treasury_sweep(demo=True, state_tax_rate_pct=Decimal("13.30"), federal_tax_rate_pct=Decimal("37.0"))

    for res in (tx, ca, ca_top):
        _assert_core_invariants(res)

    # 0% TX/FL: zero state tax saved, TEY == blended APY, no state-tax upside alert
    assert tx["post_sweep_summary"]["state_tax_saved_usd"] == 0.0
    assert tx["post_sweep_summary"]["tax_equivalent_apy_pct"] == tx["post_sweep_summary"]["blended_apy_pct"]
    assert not any(a["code"] == "STATE_TAX_EXEMPT_TREASURY_UPSIDE" for a in tx["alerts"])

    # 9.3% CA: exact TEY = apy / (1 - 0.093) per Treasury instrument
    ca_alloc = {a["account_id"]: a for a in ca["post_sweep_allocations"]}
    assert ca_alloc["MMF-GOV"]["tax_equivalent_apy_pct"] == 4.91  # 4.45 / 0.907 = 4.90628
    assert ca_alloc["TBILL-4W"]["tax_equivalent_apy_pct"] == 5.13  # 4.65 / 0.907 = 5.12679
    assert ca_alloc["TBILL-13W"]["tax_equivalent_apy_pct"] == 5.29  # 4.80 / 0.907 = 5.29217
    assert ca_alloc["TBILL-26W"]["tax_equivalent_apy_pct"] == 5.18  # 4.70 / 0.907 = 5.18192
    assert ca_alloc["CHK-01"]["tax_equivalent_apy_pct"] == 0.05
    assert ca["post_sweep_summary"]["state_tax_saved_usd"] == 5_421.9

    # 13.3% CA top bracket: TEY and state tax saved strictly exceed 9.3% CA
    top_alloc = {a["account_id"]: a for a in ca_top["post_sweep_allocations"]}
    assert top_alloc["TBILL-13W"]["tax_equivalent_apy_pct"] == 5.54  # 4.80 / 0.867 = 5.53633
    assert top_alloc["MMF-GOV"]["tax_equivalent_apy_pct"] == 5.13  # 4.45 / 0.867 = 5.13264
    assert ca_top["post_sweep_summary"]["tax_equivalent_apy_pct"] > ca["post_sweep_summary"]["tax_equivalent_apy_pct"]
    assert ca_top["post_sweep_summary"]["state_tax_saved_usd"] > ca["post_sweep_summary"]["state_tax_saved_usd"] > 0.0


def test_state_tax_exemption_flips_optimal_t0_choice_between_tx_and_ca() -> None:
    """SWEEP-ICS @ 4.60% taxable beats MMF-GOV @ 4.45% exempt in TX (0%), but loses in CA (9.3%)."""
    base = {
        "shop_name": "Tax Arbitrage Co",
        "policy": {
            "operating_cash_floor_usd": 100_000.00,
            "federal_tax_rate_pct": 24.00,
            "liquidity_tranche_pct": 100.0,
        },
        "accounts": [
            {
                "account_id": "CHK-01",
                "name": "Checking",
                "institution": "Bank A",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": 500_000.00,
                "apy_pct": 0.05,
            }
        ],
        "destinations": [
            {
                "destination_id": "SWEEP-ICS",
                "name": "High-APY Bank Sweep",
                "account_type": "FDIC_SWEEP_NETWORK",
                "partner_bank_charters": 4,
                "apy_pct": 4.60,
                "state_taxable": True,
            },
            {
                "destination_id": "MMF-GOV",
                "name": "100% Treasury MMF",
                "account_type": "GOV_MMF",
                "apy_pct": 4.45,
                "state_tax_exempt": True,
            },
        ],
    }

    res_tx = optimize_treasury_sweep(base, state_tax_rate_pct=0.0)
    res_ca = optimize_treasury_sweep(base, state_tax_rate_pct=9.30)
    _assert_core_invariants(res_tx)
    _assert_core_invariants(res_ca)

    tx_by_id = {a["account_id"]: a for a in res_tx["post_sweep_allocations"]}
    ca_by_id = {a["account_id"]: a for a in res_ca["post_sweep_allocations"]}

    # TX (0% state tax): SWEEP-ICS (3.50% after-tax) > MMF-GOV (3.38% after-tax)
    assert tx_by_id["SWEEP-ICS"]["balance_usd"] == 400_000.0
    assert tx_by_id["MMF-GOV"]["balance_usd"] == 0.0

    # CA (9.3% state tax): MMF-GOV (3.38% after-tax, 4.91% TEY) > SWEEP-ICS (3.07% after-tax, 4.60% TEY)
    assert ca_by_id["MMF-GOV"]["balance_usd"] == 400_000.0
    assert ca_by_id["SWEEP-ICS"]["balance_usd"] == 0.0


def test_kwarg_overrides_shop_name_as_of_date_and_tax_rates() -> None:
    res = optimize_treasury_sweep(
        demo=True,
        shop_name="Apex Direct Commerce LLC",
        as_of_date="2027-01-15",
        state_tax_rate_pct=Decimal("6.50"),
        federal_tax_rate_pct=Decimal("21.00"),
    )
    _assert_core_invariants(res)
    assert res["shop_name"] == "Apex Direct Commerce LLC"
    assert res["as_of_date"] == "2027-01-15"
    assert res["policy"]["state_tax_rate_pct"] == 6.5
    assert res["policy"]["federal_tax_rate_pct"] == 21.0
    assert res["policy"]["combined_taxable_rate_pct"] == 27.5
    # Verify maturity dates roll forward from overridden as_of_date
    by_id = {a["account_id"]: a for a in res["post_sweep_allocations"]}
    assert by_id["TBILL-4W"]["maturity_date"] == (date(2027, 1, 15) + timedelta(days=28)).isoformat()
    assert by_id["TBILL-13W"]["maturity_date"] == (date(2027, 1, 15) + timedelta(days=91)).isoformat()
    assert by_id["TBILL-26W"]["maturity_date"] == (date(2027, 1, 15) + timedelta(days=182)).isoformat()


# ---------------------------------------------------------------------------
# 7. ACT/360 US Treasury Bill Discount Price & BEY Math
# ---------------------------------------------------------------------------


def test_tbill_act360_discount_price_and_bey_golden_demo() -> None:
    res = optimize_treasury_sweep(demo=True)
    by_id = {a["account_id"]: a for a in res["post_sweep_allocations"]}

    # 4W: 100 * (1 - 0.0465 * 28 / 360) = 99.638333; BEY = 4.73%
    t4 = by_id["TBILL-4W"]
    assert t4["day_count_convention"] == "ACT/360"
    assert t4["maturity_days"] == 28
    assert t4["maturity_date"] == "2027-01-04"
    assert t4["tbill_discount_price_per_100"] == 99.638333
    assert t4["tbill_bond_equivalent_yield_pct"] == 4.73
    assert t4["balance_cents"] + t4["tbill_maturity_discount_cents"] == t4["tbill_maturity_face_value_cents"]
    assert t4["tbill_maturity_discount_cents"] > 0

    # 13W: 100 * (1 - 0.0480 * 91 / 360) = 98.786667; BEY = 4.93%
    t13 = by_id["TBILL-13W"]
    assert t13["tbill_discount_price_per_100"] == 98.786667
    assert t13["tbill_bond_equivalent_yield_pct"] == 4.93
    assert t13["balance_cents"] + t13["tbill_maturity_discount_cents"] == t13["tbill_maturity_face_value_cents"]

    # 26W: 100 * (1 - 0.0470 * 182 / 360) = 97.623889; BEY = 4.88%
    t26 = by_id["TBILL-26W"]
    assert t26["tbill_discount_price_per_100"] == 97.623889
    assert t26["tbill_bond_equivalent_yield_pct"] == 4.88
    assert t26["balance_cents"] + t26["tbill_maturity_discount_cents"] == t26["tbill_maturity_face_value_cents"]

    # Non-TBILL instruments have None T-Bill fields
    assert by_id["CHK-01"]["tbill_discount_price_per_100"] is None
    assert by_id["MMF-GOV"]["tbill_discount_price_per_100"] is None


def test_tbill_act360_zero_yield_and_maturity_monotonicity() -> None:
    zero = ts._compute_tbill_act360_metrics(
        purchase_cost_cents=10_000_000,
        discount_rate_pct=Decimal("0"),
        maturity_days=91,
        as_of_dt=date(2026, 12, 7),
    )
    assert zero["tbill_discount_price_per_100"] == 100.0
    assert zero["tbill_bond_equivalent_yield_pct"] == 0.0
    assert zero["tbill_maturity_face_value_cents"] == 10_000_000
    assert zero["tbill_maturity_discount_cents"] == 0

    m28 = ts._compute_tbill_act360_metrics(
        purchase_cost_cents=10_000_000,
        discount_rate_pct=Decimal("5.00"),
        maturity_days=28,
        as_of_dt=date(2026, 12, 7),
    )
    m91 = ts._compute_tbill_act360_metrics(
        purchase_cost_cents=10_000_000,
        discount_rate_pct=Decimal("5.00"),
        maturity_days=91,
        as_of_dt=date(2026, 12, 7),
    )
    m182 = ts._compute_tbill_act360_metrics(
        purchase_cost_cents=10_000_000,
        discount_rate_pct=Decimal("5.00"),
        maturity_days=182,
        as_of_dt=date(2026, 12, 7),
    )
    assert m182["tbill_discount_price_per_100"] < m91["tbill_discount_price_per_100"] < m28["tbill_discount_price_per_100"] < 100.0
    assert m182["tbill_maturity_discount_cents"] > m91["tbill_maturity_discount_cents"] > m28["tbill_maturity_discount_cents"] > 0
    assert m182["tbill_bond_equivalent_yield_pct"] >= m91["tbill_bond_equivalent_yield_pct"] >= m28["tbill_bond_equivalent_yield_pct"] > 5.0


def test_tbill_only_destinations_100_pct_excess_ladder() -> None:
    payload = demo_treasury_sweep_payload()
    payload["destinations"] = [d for d in payload["destinations"] if d["account_type"] == "US_TBILL"]
    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res)
    assert res["post_sweep_summary"]["tbill_ladder_total_usd"] == 1_250_000.0
    assert res["post_sweep_summary"]["t0_liquid_cash_usd"] == 200_000.0


# ---------------------------------------------------------------------------
# 8. Balanced CPA Journal & Custom GL Overrides
# ---------------------------------------------------------------------------


def test_custom_gl_account_codes_and_names_propagate_to_journal() -> None:
    payload = demo_treasury_sweep_payload()
    payload["accounts"][0]["gl_account_code"] = "1011"
    payload["accounts"][0]["gl_account_name"] = "Mercury Operating Cash GL"
    payload["destinations"][1]["gl_account_code"] = "1045"
    payload["destinations"][1]["gl_account_name"] = "Fidelity Treasury MMF GL"
    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res)
    gl_map = {e["account_code"]: e["account_name"] for e in res["journal_entries"]}
    assert gl_map["1011"] == "Mercury Operating Cash GL"
    assert gl_map["1045"] == "Fidelity Treasury MMF GL"


def test_journal_entry_dates_match_as_of_date_and_no_dual_sided_lines() -> None:
    res = optimize_treasury_sweep(demo=True, as_of_date="2026-12-31")
    for entry in res["journal_entries"]:
        assert entry["entry_date"] == "2026-12-31"
        assert (entry["debit_cents"] > 0) != (entry["credit_cents"] > 0)
        assert entry["account_type"] == "ASSET"


# ---------------------------------------------------------------------------
# 9. Input Immutability, Determinism & Order-Invariant Merkle Root
# ---------------------------------------------------------------------------


def test_zero_input_mutation_deepcopy_guarantee() -> None:
    payload = demo_treasury_sweep_payload()
    snapshot = copy.deepcopy(payload)
    res = optimize_treasury_sweep(payload, state_tax_rate_pct=13.3, shop_name="Immutable Co")
    assert payload == snapshot
    _assert_core_invariants(res)


def test_deterministic_merkle_root_ignores_generated_at() -> None:
    r1 = optimize_treasury_sweep(demo=True)
    r2 = optimize_treasury_sweep(demo=True)
    assert r1["treasury_merkle_root"] == r2["treasury_merkle_root"]
    assert _HEX64_RE.match(r1["treasury_merkle_root"])


def test_order_invariant_merkle_root_and_allocations_under_permutations() -> None:
    base = demo_treasury_sweep_payload()
    ref = optimize_treasury_sweep(base)

    # Reversed accounts and destinations
    rev = copy.deepcopy(base)
    rev["accounts"].reverse()
    rev["destinations"].reverse()
    res_rev = optimize_treasury_sweep(rev)
    assert res_rev["treasury_merkle_root"] == ref["treasury_merkle_root"]
    assert res_rev["post_sweep_allocations"] == ref["post_sweep_allocations"]
    assert res_rev["transfers"] == ref["transfers"]
    assert res_rev["journal_entries"] == ref["journal_entries"]

    # Multiple deterministic random shuffles
    rng = random.Random(999)
    for _ in range(5):
        shuffled = copy.deepcopy(base)
        rng.shuffle(shuffled["accounts"])
        rng.shuffle(shuffled["destinations"])
        res_shuf = optimize_treasury_sweep(shuffled)
        assert res_shuf["treasury_merkle_root"] == ref["treasury_merkle_root"]


def test_merkle_root_tamper_sensitivity() -> None:
    ref = optimize_treasury_sweep(demo=True)
    base = demo_treasury_sweep_payload()

    # $0.01 balance change
    p_bal = copy.deepcopy(base)
    p_bal["accounts"][0]["balance_usd"] = 920_000.01
    assert optimize_treasury_sweep(p_bal)["treasury_merkle_root"] != ref["treasury_merkle_root"]

    # Tax rate change
    assert (
        optimize_treasury_sweep(demo=True, state_tax_rate_pct=9.29)["treasury_merkle_root"]
        != ref["treasury_merkle_root"]
    )

    # Date change
    assert (
        optimize_treasury_sweep(demo=True, as_of_date="2026-12-08")["treasury_merkle_root"]
        != ref["treasury_merkle_root"]
    )

    # Shop name change
    assert (
        optimize_treasury_sweep(demo=True, shop_name="Different Shop")["treasury_merkle_root"]
        != ref["treasury_merkle_root"]
    )


# ---------------------------------------------------------------------------
# 10. Strict Input Validation
# ---------------------------------------------------------------------------


def test_rejects_missing_payload_when_demo_false() -> None:
    with pytest.raises(ValueError, match="treasury_payload is required"):
        optimize_treasury_sweep(None, demo=False)


@pytest.mark.parametrize("bad_demo", ["true", 1, None])
def test_rejects_non_bool_demo(bad_demo: Any) -> None:
    with pytest.raises(ValueError, match="demo must be a boolean"):
        optimize_treasury_sweep(demo=bad_demo)


@pytest.mark.parametrize("bad_payload", [[], "str", 123])
def test_rejects_non_dict_payload(bad_payload: Any) -> None:
    with pytest.raises(ValueError, match="treasury_payload must be a dict"):
        optimize_treasury_sweep(bad_payload)


@pytest.mark.parametrize("bad_date", ["2026-02-30", "2026-13-01", "12/07/2026", "bad", 20261207])
def test_rejects_invalid_as_of_date(bad_date: Any) -> None:
    with pytest.raises(ValueError, match="as_of_date"):
        optimize_treasury_sweep(demo=True, as_of_date=bad_date)


@pytest.mark.parametrize(
    ("state_rate", "fed_rate"),
    [
        (-1.0, 24.0),
        (100.0, 0.0),
        (9.3, -0.5),
        (9.3, 100.0),
        (60.0, 40.0),
        (True, 24.0),
        (float("nan"), 24.0),
        (float("inf"), 24.0),
    ],
)
def test_rejects_invalid_tax_rates(state_rate: Any, fed_rate: Any) -> None:
    with pytest.raises(ValueError):
        optimize_treasury_sweep(
            demo=True,
            state_tax_rate_pct=state_rate,
            federal_tax_rate_pct=fed_rate,
        )


def test_rejects_invalid_policy_types_and_bounds() -> None:
    p = demo_treasury_sweep_payload()
    p["policy"] = "bad"
    with pytest.raises(ValueError, match="policy must be a dict"):
        optimize_treasury_sweep(p)

    p2 = demo_treasury_sweep_payload()
    p2["policy"]["operating_cash_floor_usd"] = -100.0
    with pytest.raises(ValueError, match="operating_cash_floor_usd"):
        optimize_treasury_sweep(p2)

    p3 = demo_treasury_sweep_payload()
    p3["policy"]["liquidity_tranche_pct"] = 105.0
    with pytest.raises(ValueError, match="liquidity_tranche_pct"):
        optimize_treasury_sweep(p3)


def test_rejects_invalid_accounts() -> None:
    # Non-list accounts
    with pytest.raises(ValueError, match="accounts must be a list"):
        optimize_treasury_sweep({"accounts": "bad"})

    # Invalid account_type
    with pytest.raises(ValueError, match="account_type"):
        optimize_treasury_sweep(
            {"accounts": [{"account_id": "A1", "account_type": "CRYPTO_WALLET", "balance_usd": 100}]}
        )

    # Duplicate account_id
    with pytest.raises(ValueError, match="Duplicate account_id"):
        optimize_treasury_sweep(
            {
                "accounts": [
                    {"account_id": "DUP", "account_type": "DEPOSITORY_CHECKING", "balance_usd": 100},
                    {"account_id": "DUP", "account_type": "DEPOSITORY_SAVINGS", "balance_usd": 200},
                ]
            }
        )

    # Negative balance
    with pytest.raises(ValueError, match="balance_usd"):
        optimize_treasury_sweep(
            {"accounts": [{"account_id": "A1", "account_type": "DEPOSITORY_CHECKING", "balance_usd": -1}]}
        )

    # Bool balance
    with pytest.raises(ValueError, match="balance_usd"):
        optimize_treasury_sweep(
            {"accounts": [{"account_id": "A1", "account_type": "DEPOSITORY_CHECKING", "balance_usd": True}]}
        )

    # Contradictory state_tax_exempt and state_taxable
    with pytest.raises(ValueError, match="contradictory"):
        optimize_treasury_sweep(
            {
                "accounts": [
                    {
                        "account_id": "A1",
                        "account_type": "DEPOSITORY_CHECKING",
                        "balance_usd": 100,
                        "state_tax_exempt": True,
                        "state_taxable": True,
                    }
                ]
            }
        )


def test_rejects_invalid_destinations() -> None:
    # Non-list destinations
    with pytest.raises(ValueError, match="destinations must be a list"):
        optimize_treasury_sweep({"accounts": [], "destinations": {}})

    # Invalid destination type (cannot sweep into DEPOSITORY_CHECKING via destinations list)
    with pytest.raises(ValueError, match="account_type"):
        optimize_treasury_sweep(
            {
                "accounts": [],
                "destinations": [{"destination_id": "D1", "account_type": "DEPOSITORY_CHECKING", "apy_pct": 1.0}],
            }
        )

    # Duplicate destination_id
    with pytest.raises(ValueError, match="Duplicate destination_id"):
        optimize_treasury_sweep(
            {
                "accounts": [],
                "destinations": [
                    {"destination_id": "MMF", "account_type": "GOV_MMF", "apy_pct": 4.4},
                    {"destination_id": "MMF", "account_type": "GOV_MMF", "apy_pct": 4.5},
                ],
            }
        )

    # Missing apy_pct
    with pytest.raises(ValueError, match="apy_pct is required"):
        optimize_treasury_sweep(
            {"accounts": [], "destinations": [{"destination_id": "MMF", "account_type": "GOV_MMF"}]}
        )

    # US_TBILL missing maturity_days
    with pytest.raises(ValueError, match="maturity_days is required"):
        optimize_treasury_sweep(
            {"accounts": [], "destinations": [{"destination_id": "TB1", "account_type": "US_TBILL", "apy_pct": 4.7}]}
        )

    # US_TBILL out-of-range maturity_days
    with pytest.raises(ValueError, match="maturity_days"):
        optimize_treasury_sweep(
            {
                "accounts": [],
                "destinations": [
                    {"destination_id": "TB1", "account_type": "US_TBILL", "apy_pct": 4.7, "maturity_days": 400}
                ],
            }
        )

    # FDIC_SWEEP_NETWORK partner_bank_charters == 0
    with pytest.raises(ValueError, match="partner_bank_charters"):
        optimize_treasury_sweep(
            {
                "accounts": [],
                "destinations": [
                    {
                        "destination_id": "SW1",
                        "account_type": "FDIC_SWEEP_NETWORK",
                        "apy_pct": 4.1,
                        "partner_bank_charters": 0,
                    }
                ],
            }
        )

    # Negative target_weight
    with pytest.raises(ValueError, match="target_weight"):
        optimize_treasury_sweep(
            {
                "accounts": [],
                "destinations": [
                    {"destination_id": "MMF", "account_type": "GOV_MMF", "apy_pct": 4.4, "target_weight": -1}
                ],
            }
        )


def test_rejects_account_and_destination_id_collision_with_mismatched_type() -> None:
    with pytest.raises(ValueError, match="mismatched account_type"):
        optimize_treasury_sweep(
            {
                "accounts": [
                    {"account_id": "X1", "account_type": "DEPOSITORY_CHECKING", "balance_usd": 1000.0}
                ],
                "destinations": [
                    {"destination_id": "X1", "account_type": "GOV_MMF", "apy_pct": 4.45}
                ],
            }
        )


# ---------------------------------------------------------------------------
# 11. Markdown Renderer & Pipe-Safety
# ---------------------------------------------------------------------------


def test_markdown_renderer_contains_all_sections_and_golden_metrics() -> None:
    res = optimize_treasury_sweep(demo=True)
    md = res["rendered_markdown"]
    assert md == format_treasury_sweep_markdown(res)
    assert "## Omni-One Corporate Treasury, FDIC Sweep & T-Bill Yield Ladder: our shop" in md
    assert "### 1. Pre-Sweep Bank Cash & FDIC Charter Exposure Audit" in md
    assert "### 2. Post-Sweep Optimal Allocation & T-Bill Yield Ladder" in md
    assert "### 3. Deterministic Treasury Transfer Instructions" in md
    assert "### 4. Balanced CPA Treasury Transfer Journal" in md
    assert "### 5. Treasury Risk, Concentration & Tax Alerts" in md
    assert "### 6. Cryptographic Integrity Anchor (RFC-6962 SHA-256)" in md
    assert "$1,450,000.00" in md
    assert "$800,000.00" in md
    assert "$53,114.92" in md
    assert "$5,421.90" in md
    assert "$1,250,000.00" in md
    assert "99.638333" in md
    assert "98.786667" in md
    assert "97.623889" in md
    assert res["treasury_merkle_root"] in md


def test_markdown_renderer_pipe_safe_and_newline_sanitized() -> None:
    payload = demo_treasury_sweep_payload()
    payload["shop_name"] = "Pipe | Shop\nInjected"
    payload["accounts"][0]["name"] = "Checking | Main\r\nRow"
    payload["accounts"][0]["institution"] = "Mercury | Choice\nBank"
    res = optimize_treasury_sweep(payload)
    md = res["rendered_markdown"]

    assert "Pipe \\| Shop Injected" in md
    assert "Checking \\| Main Row" in md
    assert "Mercury \\| Choice Bank" in md

    # Every Markdown table row must have consistent unescaped pipe counts per table
    table_blocks: list[list[str]] = []
    cur: list[str] = []
    for line in md.splitlines():
        if line.startswith("|"):
            cur.append(line)
        else:
            if cur:
                table_blocks.append(cur)
                cur = []
    if cur:
        table_blocks.append(cur)

    assert len(table_blocks) == 5
    for block in table_blocks:
        counts = [len(re.findall(r"(?<!\\)\|", row)) for row in block]
        assert len(set(counts)) == 1, f"Broken table column counts: {counts}\n{block}"


def test_markdown_renderer_defensive_on_minimal_dict() -> None:
    md = format_treasury_sweep_markdown({})
    assert "## Omni-One Corporate Treasury, FDIC Sweep & T-Bill Yield Ladder:" in md
    assert "_No bank accounts reported._" in md
    assert "_No post-sweep allocations generated._" in md
    assert "_No sweep transfers required" in md
    assert "_No treasury transfer journal entries required" in md
    assert "_No uninsured deposit, concentration, or yield-drag alerts raised._" in md


# ---------------------------------------------------------------------------
# 12. Advanced Edge Cases (Liquidity Fallback, Capacity Spillback & String Currency)
# ---------------------------------------------------------------------------


def test_operating_floor_above_fdic_cap_with_tbill_only_keeps_payroll_liquid() -> None:
    """When NO T+0 sweep destination exists, operating floor stays T+0 liquid in checking rather than locked in T-Bills."""
    payload = {
        "shop_name": "Payroll Protected Co",
        "policy": {"operating_cash_floor_usd": 300_000.00},
        "accounts": [
            {
                "account_id": "CHK-01",
                "name": "Sole Checking",
                "institution": "Bank A",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": 500_000.00,
                "apy_pct": 0.05,
            }
        ],
        "destinations": [
            {
                "destination_id": "TBILL-4W",
                "name": "4-Week T-Bill",
                "account_type": "US_TBILL",
                "maturity_days": 28,
                "apy_pct": 4.65,
            }
        ],
    }
    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res, expect_fdic_compliant=False, expect_liquidity_met=True)
    by_id = {a["account_id"]: a for a in res["post_sweep_allocations"]}
    assert by_id["CHK-01"]["balance_usd"] == 300_000.0
    assert by_id["TBILL-4W"]["balance_usd"] == 200_000.0
    assert res["liquidity_floor_verified"] is True
    assert res["fdic_compliance_verified"] is False
    assert res["status"] == "FDIC_RISK_CRITICAL"


def test_operating_floor_uses_second_bank_charter_when_no_t0_sweep_available() -> None:
    payload = {
        "shop_name": "Dual Bank T-Bill Co",
        "policy": {"operating_cash_floor_usd": 400_000.00},
        "accounts": [
            {
                "account_id": "CHK-01",
                "name": "Bank A Checking",
                "institution": "Bank A",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": 600_000.00,
                "apy_pct": 0.05,
            },
            {
                "account_id": "SAV-02",
                "name": "Bank B Savings",
                "institution": "Bank B",
                "account_type": "DEPOSITORY_SAVINGS",
                "balance_usd": 100_000.00,
                "apy_pct": 1.25,
            },
        ],
        "destinations": [
            {
                "destination_id": "TBILL-13W",
                "name": "13-Week T-Bill",
                "account_type": "US_TBILL",
                "maturity_days": 91,
                "apy_pct": 4.80,
            }
        ],
    }
    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res, expect_fdic_compliant=True, expect_liquidity_met=True)
    by_id = {a["account_id"]: a for a in res["post_sweep_allocations"]}
    assert by_id["CHK-01"]["balance_usd"] == 250_000.0
    assert by_id["SAV-02"]["balance_usd"] == 150_000.0
    assert by_id["TBILL-13W"]["balance_usd"] == 300_000.0


def test_capacity_capped_tbills_spill_excess_back_to_t0_mmf() -> None:
    payload = {
        "shop_name": "Capped Auction Co",
        "policy": {"operating_cash_floor_usd": 100_000.00},
        "accounts": [
            {
                "account_id": "CHK-01",
                "name": "Checking",
                "institution": "Bank A",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": 1_000_000.00,
                "apy_pct": 0.05,
            }
        ],
        "destinations": [
            {
                "destination_id": "MMF-GOV",
                "name": "Gov MMF",
                "account_type": "GOV_MMF",
                "apy_pct": 4.45,
            },
            {
                "destination_id": "TBILL-4W",
                "name": "4W T-Bill (Capped)",
                "account_type": "US_TBILL",
                "maturity_days": 28,
                "apy_pct": 4.65,
                "max_capacity_usd": 200_000.00,
            },
        ],
    }
    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res)
    by_id = {a["account_id"]: a for a in res["post_sweep_allocations"]}
    assert by_id["CHK-01"]["balance_usd"] == 100_000.0
    assert by_id["TBILL-4W"]["balance_usd"] == 200_000.0
    assert by_id["MMF-GOV"]["balance_usd"] == 700_000.0


def test_formatted_string_currency_and_custom_fdic_cap_scaling() -> None:
    payload = {
        "shop_name": "String Dollar Co",
        "policy": {
            "operating_cash_floor_usd": "$150,000.00",
            "fdic_cap_per_charter_usd": "$100,000.00",
            "state_tax_rate_pct": "9.30",
            "federal_tax_rate_pct": "24.00",
        },
        "accounts": [
            {
                "account_id": "CHK-01",
                "name": "Checking",
                "institution": "Bank A",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": "$400,000.00",
                "apy_pct": "0.10",
            }
        ],
        "destinations": [
            {
                "destination_id": "SWEEP-4",
                "name": "4-Charter Sweep",
                "account_type": "FDIC_SWEEP_NETWORK",
                "partner_bank_charters": 4,  # scales to 4 * $100k = $400k
                "apy_pct": "4.20",
            }
        ],
    }
    res = optimize_treasury_sweep(payload)
    _assert_core_invariants(res)
    by_id = {a["account_id"]: a for a in res["post_sweep_allocations"]}
    assert res["pre_sweep_summary"]["uninsured_exposure_usd"] == 300_000.0
    assert by_id["CHK-01"]["balance_usd"] == 100_000.0
    assert by_id["SWEEP-4"]["balance_usd"] == 300_000.0
    assert by_id["SWEEP-4"]["fdic_cap_usd"] == 400_000.0

