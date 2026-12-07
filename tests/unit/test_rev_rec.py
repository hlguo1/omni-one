"""Comprehensive unit tests for Deterministic ASC 606 Deferred Revenue Waterfall Engine (`revrec-1.0`)."""
from __future__ import annotations

import ast
import copy
import hashlib
import math
import random
import re
import sys
from pathlib import Path
from typing import Any

import pytest

from omni_one.packs import rev_rec
from omni_one.packs.rev_rec import (
    ALERT_CODES,
    ALERT_SEVERITIES,
    RECOGNITION_METHODS,
    REV_REC_CHART_OF_ACCOUNTS,
    REV_REC_STATUSES,
    SCHEMA_VERSION,
    demo_rev_rec_payload,
    format_rev_rec_markdown,
    run_rev_rec_waterfall,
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
    """Assert all 5 exact-cent ASC 606 invariants, GL tie-outs, and Merkle integrity."""
    _assert_no_nonfinite_floats(res)

    assert res["schema_version"] == SCHEMA_VERSION
    assert res["status"] in REV_REC_STATUSES
    assert res["ssp_conservation_verified"] is True
    assert res["recognition_conservation_verified"] is True
    assert res["rollforward_conservation_verified"] is True
    assert res["liability_split_verified"] is True
    assert res["journal_balanced"] is True
    assert _HEX64_RE.match(res["revrec_merkle_root"])

    # 1. SSP Step 4 Conservation across every contract
    for c in res["contracts"]:
        assert c["ssp_conservation_verified"] is True
        assert c["recognition_conservation_verified"] is True
        assert c["net_transaction_price_cents"] == (
            c["gross_contract_value_cents"] - c["credit_memos_cents"]
        )
        assert (
            sum(ob["allocated_price_cents"] for ob in c["obligations"])
            == c["net_transaction_price_cents"]
        )
        # 2. Recognition Step 5 Conservation across every obligation
        for ob in c["obligations"]:
            assert ob["conservation_verified"] is True
            sched_sum = sum(row["recognized_cents"] for row in ob["schedule"])
            assert sched_sum == ob["total_scheduled_recognized_cents"]
            assert sched_sum + ob["remaining_deferred_cents"] == ob["allocated_price_cents"]
            if (
                ob["recognition_method"] == "RATABLE_MONTHLY"
                or (ob["recognition_method"] == "POINT_IN_TIME" and ob["delivered"])
                or (ob["recognition_method"] == "MILESTONE" and ob["milestone_completed"])
            ):
                assert sched_sum == ob["allocated_price_cents"]
                assert ob["remaining_deferred_cents"] == 0

    # 3. Rollforward identity and continuity across every period
    rf = res["monthly_rollforward"]
    assert len(rf) >= 1
    assert rf[0]["beginning_deferred_cents"] == 0
    report_rows = [r for r in rf if r["is_report_period"]]
    assert len(report_rows) == 1
    assert report_rows[0]["period"] == res["report_period"]

    for i, row in enumerate(rf):
        assert row["rollforward_verified"] is True
        assert (
            row["beginning_deferred_cents"]
            + row["billings_cents"]
            - row["credit_memos_cents"]
            - row["recognized_cents"]
            == row["ending_deferred_cents"]
        )
        if i > 0:
            assert row["beginning_deferred_cents"] == rf[i - 1]["ending_deferred_cents"]

    # 4. Short-Term + Long-Term deferred liability split exact tie-out at report_period
    ps = res["period_summary"]
    assert ps["report_period"] == res["report_period"]
    assert (
        ps["short_term_deferred_cents"] + ps["long_term_deferred_cents"]
        == ps["ending_deferred_cents"]
    )
    assert ps["ending_deferred_cents"] == report_rows[0]["ending_deferred_cents"]
    assert (
        ps["cumulative_recognized_cents"] + ps["remaining_backlog_cents"]
        == ps["total_contract_value_cents"]
    )

    # 5. Balanced CPA period journal entries (DR == CR exact to 0c + GL tie-out)
    sum_dr = 0
    sum_cr = 0
    net_deferred_cr = 0
    total_rev_cr = 0
    for je in res["journal_entries"]:
        assert je["balanced"] is True
        assert je["debits_cents"] == je["credits_cents"]
        assert sum(ln["debit_cents"] for ln in je["lines"]) == je["debits_cents"]
        assert sum(ln["credit_cents"] for ln in je["lines"]) == je["credits_cents"]
        sum_dr += je["debits_cents"]
        sum_cr += je["credits_cents"]
        for ln in je["lines"]:
            if ln["account_code"] == "2400":
                net_deferred_cr += ln["credit_cents"] - ln["debit_cents"]
            if ln["statement"] == "income_statement":
                total_rev_cr += ln["credit_cents"] - ln["debit_cents"]
    assert sum_dr == sum_cr == res["total_debits_cents"] == res["total_credits_cents"]
    assert net_deferred_cr == (ps["ending_deferred_cents"] - ps["beginning_deferred_cents"])
    assert total_rev_cr == ps["period_recognized_cents"]

    for alert in res["alerts"]:
        assert alert["code"] in ALERT_CODES
        assert alert["severity"] in ALERT_SEVERITIES


def _single_ratable_payload(
    *,
    contract_value_usd: float = 12_000.0,
    billing_period: str = "2026-10",
    start_period: str = "2026-10",
    term_months: int = 12,
    report_period: str = "2026-12",
    credit_memos: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "shop_name": "Acme Cloud Co",
        "report_period": report_period,
        "contracts": [
            {
                "contract_id": "CTR-SINGLE",
                "customer_name": "Beacon Labs",
                "billing_period": billing_period,
                "contract_value_usd": contract_value_usd,
                "credit_memos": [] if credit_memos is None else credit_memos,
                "obligations": [
                    {
                        "obligation_id": "POB-1",
                        "name": "Cloud Platform Subscription",
                        "recognition_method": "RATABLE_MONTHLY",
                        "start_period": start_period,
                        "term_months": term_months,
                    }
                ],
            }
        ],
    }


# ---------------------------------------------------------------------------
# 1. Public API, Constants, Pure Stdlib & Python 3.10-3.12 Hygiene
# ---------------------------------------------------------------------------


def test_public_api_constants_stdlib_only_and_python_hygiene() -> None:
    assert SCHEMA_VERSION == "revrec-1.0"
    assert set(REV_REC_STATUSES) == {"AUDIT_READY", "REVIEW_REQUIRED"}
    assert set(RECOGNITION_METHODS) == {
        "POINT_IN_TIME",
        "MILESTONE",
        "RATABLE_MONTHLY",
        "GIFT_CARD_BREAKAGE",
    }
    assert set(ALERT_CODES) == {
        "LONG_TERM_DEFERRED_LIABILITY",
        "BUNDLE_SSP_DISCOUNT_ALLOCATION",
        "GIFT_CARD_BREAKAGE_RECOGNIZED",
        "UNRECOGNIZED_BACKLOG_CONCENTRATION",
    }
    assert set(ALERT_SEVERITIES) == {"CRITICAL", "HIGH", "MEDIUM", "INFO"}
    assert {"1200", "1210", "2400", "4000", "4050", "4060"}.issubset(REV_REC_CHART_OF_ACCOUNTS.keys())
    assert {
        "SCHEMA_VERSION",
        "demo_rev_rec_payload",
        "run_rev_rec_waterfall",
        "format_rev_rec_markdown",
    }.issubset(set(rev_rec.__all__))

    src_path = Path(rev_rec.__file__).resolve()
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


def test_top_level_and_period_summary_contract_keys() -> None:
    res = run_rev_rec_waterfall(demo=True)
    required_top = {
        "schema_version",
        "shop_name",
        "report_period",
        "generated_at",
        "status",
        "summary",
        "summary_text",
        "period_summary",
        "contracts",
        "monthly_rollforward",
        "journal_entries",
        "total_debits_usd",
        "total_credits_usd",
        "alerts",
        "ssp_conservation_verified",
        "recognition_conservation_verified",
        "rollforward_conservation_verified",
        "liability_split_verified",
        "journal_balanced",
        "revrec_merkle_root",
        "rendered_markdown",
    }
    assert required_top.issubset(res.keys())
    assert isinstance(res["summary"], str) and len(res["summary"]) > 20
    assert isinstance(res["summary_text"], str) and len(res["summary_text"]) > 20
    assert res["generated_at"].endswith("+00:00") or res["generated_at"].endswith("Z")
    assert res["deterministic"] is True
    assert res["offline"] is True
    assert res["free"] is True

    required_ps = {
        "report_period",
        "period_billings_usd",
        "period_credit_memos_usd",
        "period_recognized_usd",
        "beginning_deferred_usd",
        "ending_deferred_usd",
        "short_term_deferred_usd",
        "long_term_deferred_usd",
        "total_contract_value_usd",
        "cumulative_recognized_usd",
        "remaining_backlog_usd",
        "book_to_bill_ratio",
    }
    assert required_ps.issubset(res["period_summary"].keys())
    _assert_all_invariants(res)


def test_demo_rev_rec_payload_structure_and_isolation() -> None:
    p1 = demo_rev_rec_payload()
    p2 = demo_rev_rec_payload()
    assert p1 == p2
    assert p1["report_period"] == "2026-12"
    assert len(p1["contracts"]) == 4
    assert [c["contract_id"] for c in p1["contracts"]] == [
        "CTR-001",
        "CTR-002",
        "CTR-003",
        "CTR-004",
    ]

    # Mutating p1 must not leak into subsequent demo calls
    p1["contracts"][0]["contract_value_usd"] = 1.0
    p1["contracts"].pop()
    assert demo_rev_rec_payload() == p2


def test_run_demo_with_custom_shop_name_and_report_period_override() -> None:
    res = run_rev_rec_waterfall(demo=True, shop_name="Helios Commerce Inc.", report_period="2026-11")
    assert res["shop_name"] == "Helios Commerce Inc."
    assert res["report_period"] == "2026-11"
    assert res["period_summary"]["report_period"] == "2026-11"
    assert res["period_summary"]["period_billings_usd"] == 58_000.0
    assert res["period_summary"]["period_recognized_usd"] == 10_200.0
    assert res["period_summary"]["ending_deferred_usd"] == 74_500.0
    _assert_all_invariants(res)


# ---------------------------------------------------------------------------
# 2. Demo 4-Contract Golden Metrics & Exact ASC 606 Verification
# ---------------------------------------------------------------------------


def test_demo_golden_headline_metrics_2026_12() -> None:
    res = run_rev_rec_waterfall(demo=True)
    _assert_all_invariants(res)

    ps = res["period_summary"]
    assert res["status"] == "AUDIT_READY"
    assert res["report_period"] == "2026-12"
    assert res["horizon_start"] == "2026-10"
    assert res["horizon_end"] == "2028-10"
    assert res["horizon_months"] == 25

    assert ps["total_gross_contract_value_usd"] == 112_500.0
    assert ps["total_credit_memos_usd"] == 500.0
    assert ps["total_contract_value_usd"] == 112_000.0
    assert ps["total_ssp_usd"] == 116_000.0
    assert ps["total_bundle_discount_usd"] == 4_000.0

    assert ps["beginning_deferred_usd"] == 74_500.0
    assert ps["period_billings_usd"] == 18_500.0
    assert ps["period_credit_memos_usd"] == 500.0
    assert ps["period_net_billings_usd"] == 18_000.0
    assert ps["period_recognized_usd"] == 12_100.0
    assert ps["period_breakage_recognized_usd"] == 400.0
    assert ps["ending_deferred_usd"] == 80_400.0

    assert ps["short_term_deferred_usd"] == 60_400.0
    assert ps["long_term_deferred_usd"] == 20_000.0
    assert ps["short_term_deferred_pct"] == 75.12
    assert ps["long_term_deferred_pct"] == 24.88

    assert ps["cumulative_recognized_usd"] == 31_600.0
    assert ps["cumulative_breakage_recognized_usd"] == 600.0
    assert ps["remaining_backlog_usd"] == 80_400.0
    assert ps["book_to_bill_ratio"] == 1.49


def test_demo_ctr_001_multi_element_bundle_ssp_allocation() -> None:
    res = run_rev_rec_waterfall(demo=True)
    c1 = next(c for c in res["contracts"] if c["contract_id"] == "CTR-001")

    assert c1["gross_contract_value_usd"] == 36_000.0
    assert c1["net_transaction_price_usd"] == 36_000.0
    assert c1["total_ssp_usd"] == 40_000.0
    assert c1["bundle_discount_usd"] == 4_000.0
    assert c1["bundle_discount_pct"] == 10.0

    obs = {ob["obligation_id"]: ob for ob in c1["obligations"]}
    assert obs["POB-1A"]["allocated_price_usd"] == 7_200.0
    assert obs["POB-1A"]["ssp_share_pct"] == 20.0
    assert obs["POB-1A"]["discount_allocated_usd"] == 800.0
    assert obs["POB-1A"]["cumulative_recognized_usd"] == 7_200.0
    assert obs["POB-1A"]["period_recognized_usd"] == 0.0

    assert obs["POB-1B"]["allocated_price_usd"] == 3_600.0
    assert obs["POB-1B"]["ssp_share_pct"] == 10.0
    assert obs["POB-1B"]["discount_allocated_usd"] == 400.0
    assert obs["POB-1B"]["cumulative_recognized_usd"] == 3_600.0
    assert obs["POB-1B"]["period_recognized_usd"] == 0.0

    assert obs["POB-1C"]["allocated_price_usd"] == 25_200.0
    assert obs["POB-1C"]["ssp_share_pct"] == 70.0
    assert obs["POB-1C"]["discount_allocated_usd"] == 2_800.0
    assert len(obs["POB-1C"]["schedule"]) == 12
    assert all(s["recognized_usd"] == 2_100.0 for s in obs["POB-1C"]["schedule"])
    assert obs["POB-1C"]["period_recognized_usd"] == 2_100.0
    assert obs["POB-1C"]["cumulative_recognized_usd"] == 6_300.0

    assert c1["cumulative_recognized_usd"] == 17_100.0
    assert c1["ending_deferred_usd"] == 18_900.0
    assert c1["short_term_deferred_usd"] == 18_900.0
    assert c1["long_term_deferred_usd"] == 0.0


def test_demo_ctr_002_24_month_st_lt_deferred_split() -> None:
    res = run_rev_rec_waterfall(demo=True)
    c2 = next(c for c in res["contracts"] if c["contract_id"] == "CTR-002")

    assert c2["net_transaction_price_usd"] == 48_000.0
    assert c2["period_recognized_usd"] == 2_000.0
    assert c2["cumulative_recognized_usd"] == 4_000.0
    assert c2["ending_deferred_usd"] == 44_000.0
    assert c2["short_term_deferred_usd"] == 24_000.0
    assert c2["long_term_deferred_usd"] == 20_000.0
    ob = c2["obligations"][0]
    assert len(ob["schedule"]) == 24
    assert ob["schedule"][0]["period"] == "2026-11"
    assert ob["schedule"][-1]["period"] == "2028-10"


def test_demo_ctr_003_credit_memo_reduces_deferred_and_net_price() -> None:
    res = run_rev_rec_waterfall(demo=True)
    c3 = next(c for c in res["contracts"] if c["contract_id"] == "CTR-003")

    assert c3["gross_contract_value_usd"] == 18_500.0
    assert c3["credit_memos_usd"] == 500.0
    assert c3["net_transaction_price_usd"] == 18_000.0
    assert c3["period_recognized_usd"] == 3_000.0
    assert c3["cumulative_recognized_usd"] == 3_000.0
    assert c3["ending_deferred_usd"] == 15_000.0
    assert c3["short_term_deferred_usd"] == 15_000.0
    assert c3["long_term_deferred_usd"] == 0.0


def test_demo_ctr_004_gift_card_proportional_breakage() -> None:
    res = run_rev_rec_waterfall(demo=True)
    c4 = next(c for c in res["contracts"] if c["contract_id"] == "CTR-004")
    ob = c4["obligations"][0]

    assert ob["recognition_method"] == "GIFT_CARD_BREAKAGE"
    assert ob["breakage_rate_pct"] == 8.0
    assert ob["breakage_cap_triggered"] is False
    assert len(ob["schedule"]) == 2

    # 2026-11: $2,300 redeemed + $200 breakage = $2,500
    assert ob["schedule"][0]["period"] == "2026-11"
    assert ob["schedule"][0]["redemption_cents"] == 230_000
    assert ob["schedule"][0]["breakage_cents"] == 20_000
    assert ob["schedule"][0]["recognized_usd"] == 2_500.0

    # 2026-12: $4,600 redeemed + $400 breakage = $5,000
    assert ob["schedule"][1]["period"] == "2026-12"
    assert ob["schedule"][1]["redemption_cents"] == 460_000
    assert ob["schedule"][1]["breakage_cents"] == 40_000
    assert ob["schedule"][1]["recognized_usd"] == 5_000.0

    assert ob["period_recognized_usd"] == 5_000.0
    assert ob["period_breakage_recognized_usd"] == 400.0
    assert ob["cumulative_recognized_usd"] == 7_500.0
    assert ob["cumulative_breakage_recognized_usd"] == 600.0
    assert ob["remaining_deferred_usd"] == 2_500.0
    assert c4["ending_deferred_usd"] == 2_500.0
    assert c4["short_term_deferred_usd"] == 2_500.0
    assert c4["long_term_deferred_usd"] == 0.0


def test_demo_monthly_rollforward_exact_trajectory() -> None:
    res = run_rev_rec_waterfall(demo=True)
    by_p = {r["period"]: r for r in res["monthly_rollforward"]}

    assert by_p["2026-10"]["beginning_deferred_usd"] == 0.0
    assert by_p["2026-10"]["billings_usd"] == 36_000.0
    assert by_p["2026-10"]["recognized_usd"] == 9_300.0
    assert by_p["2026-10"]["ending_deferred_usd"] == 26_700.0

    assert by_p["2026-11"]["beginning_deferred_usd"] == 26_700.0
    assert by_p["2026-11"]["billings_usd"] == 58_000.0
    assert by_p["2026-11"]["recognized_usd"] == 10_200.0
    assert by_p["2026-11"]["breakage_recognized_usd"] == 200.0
    assert by_p["2026-11"]["ending_deferred_usd"] == 74_500.0

    assert by_p["2026-12"]["beginning_deferred_usd"] == 74_500.0
    assert by_p["2026-12"]["billings_usd"] == 18_500.0
    assert by_p["2026-12"]["credit_memos_usd"] == 500.0
    assert by_p["2026-12"]["recognized_usd"] == 12_100.0
    assert by_p["2026-12"]["breakage_recognized_usd"] == 400.0
    assert by_p["2026-12"]["ending_deferred_usd"] == 80_400.0

    assert by_p["2027-05"]["ending_deferred_usd"] == 44_900.0
    assert by_p["2027-09"]["ending_deferred_usd"] == 28_500.0
    assert by_p["2027-12"]["ending_deferred_usd"] == 22_500.0
    assert by_p["2028-10"]["ending_deferred_usd"] == 2_500.0


def test_demo_journal_entries_balanced_and_gl_tie_out() -> None:
    res = run_rev_rec_waterfall(demo=True)
    jes = {je["entry_type"]: je for je in res["journal_entries"]}

    assert set(jes.keys()) == {"billing", "credit_memo", "revenue_recognition", "gift_card_breakage"}
    assert jes["billing"]["debits_usd"] == 18_500.0
    assert jes["credit_memo"]["debits_usd"] == 500.0
    assert jes["revenue_recognition"]["debits_usd"] == 11_700.0
    assert jes["gift_card_breakage"]["debits_usd"] == 400.0

    assert res["total_debits_usd"] == 31_100.0
    assert res["total_credits_usd"] == 31_100.0
    assert res["total_debits_cents"] == 3_110_000
    assert res["total_credits_cents"] == 3_110_000
    assert res["journal_balanced"] is True


def test_demo_all_four_cpa_alerts_emitted() -> None:
    res = run_rev_rec_waterfall(demo=True)
    by_code = {a["code"]: a for a in res["alerts"]}
    assert set(by_code.keys()) == set(ALERT_CODES)

    assert by_code["LONG_TERM_DEFERRED_LIABILITY"]["severity"] == "MEDIUM"
    assert by_code["LONG_TERM_DEFERRED_LIABILITY"]["amount_usd"] == 20_000.0

    assert by_code["BUNDLE_SSP_DISCOUNT_ALLOCATION"]["severity"] == "INFO"
    assert by_code["BUNDLE_SSP_DISCOUNT_ALLOCATION"]["contract_id"] == "CTR-001"
    assert by_code["BUNDLE_SSP_DISCOUNT_ALLOCATION"]["amount_usd"] == 4_000.0

    assert by_code["GIFT_CARD_BREAKAGE_RECOGNIZED"]["severity"] == "INFO"
    assert by_code["GIFT_CARD_BREAKAGE_RECOGNIZED"]["contract_id"] == "CTR-004"
    assert by_code["GIFT_CARD_BREAKAGE_RECOGNIZED"]["amount_usd"] == 400.0

    assert by_code["UNRECOGNIZED_BACKLOG_CONCENTRATION"]["severity"] == "MEDIUM"
    assert by_code["UNRECOGNIZED_BACKLOG_CONCENTRATION"]["contract_id"] == "CTR-002"
    assert by_code["UNRECOGNIZED_BACKLOG_CONCENTRATION"]["amount_usd"] == 44_000.0


def test_demo_earlier_report_period_2026_10_snapshot() -> None:
    res = run_rev_rec_waterfall(demo=True, report_period="2026-10")
    _assert_all_invariants(res)
    ps = res["period_summary"]
    assert ps["beginning_deferred_usd"] == 0.0
    assert ps["period_billings_usd"] == 36_000.0
    assert ps["period_recognized_usd"] == 9_300.0
    assert ps["ending_deferred_usd"] == 26_700.0
    assert ps["short_term_deferred_usd"] == 26_700.0
    assert ps["long_term_deferred_usd"] == 0.0
    alert_codes = {a["code"] for a in res["alerts"]}
    assert "LONG_TERM_DEFERRED_LIABILITY" not in alert_codes
    assert "GIFT_CARD_BREAKAGE_RECOGNIZED" not in alert_codes


def test_demo_post_amortization_report_period_2028_10_snapshot() -> None:
    res = run_rev_rec_waterfall(demo=True, report_period="2028-10")
    _assert_all_invariants(res)
    ps = res["period_summary"]
    assert ps["period_billings_usd"] == 0.0
    assert ps["period_recognized_usd"] == 2_000.0
    assert ps["ending_deferred_usd"] == 2_500.0
    assert ps["short_term_deferred_usd"] == 2_500.0
    assert ps["long_term_deferred_usd"] == 0.0
    assert ps["cumulative_recognized_usd"] == 109_500.0
    assert ps["remaining_backlog_usd"] == 2_500.0


# ---------------------------------------------------------------------------
# 3. ASC 606 Step 4 SSP Hamilton Largest-Remainder Allocation
# ---------------------------------------------------------------------------


def test_ssp_hamilton_100_usd_across_3_equal_obligations() -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "CTR-3WAY",
                "customer_name": "Triad Inc",
                "billing_period": "2026-12",
                "contract_value_usd": 100.00,
                "obligations": [
                    {"obligation_id": "OB-1", "name": "Part A", "recognition_method": "POINT_IN_TIME", "delivery_period": "2026-12", "ssp_usd": 40.00},
                    {"obligation_id": "OB-2", "name": "Part B", "recognition_method": "POINT_IN_TIME", "delivery_period": "2026-12", "ssp_usd": 40.00},
                    {"obligation_id": "OB-3", "name": "Part C", "recognition_method": "POINT_IN_TIME", "delivery_period": "2026-12", "ssp_usd": 40.00},
                ],
            }
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    allocs = [ob["allocated_price_cents"] for ob in res["contracts"][0]["obligations"]]
    assert allocs == [3334, 3333, 3333]
    assert sum(allocs) == 10_000


def test_ssp_hamilton_prime_non_divisible_weights_zero_drift() -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "CTR-PRIME",
                "customer_name": "PrimeCo",
                "billing_period": "2026-12",
                "contract_value_usd": 100.01,
                "obligations": [
                    {"obligation_id": "P1", "name": "W1", "recognition_method": "POINT_IN_TIME", "delivery_period": "2026-12", "ssp_usd": 1.00},
                    {"obligation_id": "P2", "name": "W3", "recognition_method": "POINT_IN_TIME", "delivery_period": "2026-12", "ssp_usd": 3.00},
                    {"obligation_id": "P3", "name": "W7", "recognition_method": "POINT_IN_TIME", "delivery_period": "2026-12", "ssp_usd": 7.00},
                    {"obligation_id": "P4", "name": "W11", "recognition_method": "POINT_IN_TIME", "delivery_period": "2026-12", "ssp_usd": 11.00},
                ],
            }
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    obs = res["contracts"][0]["obligations"]
    assert sum(ob["allocated_price_cents"] for ob in obs) == 10_001
    assert sum(ob["ssp_share_bps"] for ob in obs) == 10_000


def test_ssp_bundle_premium_contract_above_ssp() -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "CTR-PREM",
                "customer_name": "Rush Enterprise",
                "billing_period": "2026-12",
                "contract_value_usd": 11_000.00,
                "obligations": [
                    {"obligation_id": "O1", "name": "Hardware", "recognition_method": "POINT_IN_TIME", "delivery_period": "2026-12", "ssp_usd": 5_000.00},
                    {"obligation_id": "O2", "name": "Support", "recognition_method": "RATABLE_MONTHLY", "start_period": "2026-12", "term_months": 5, "ssp_usd": 5_000.00},
                ],
            }
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    c = res["contracts"][0]
    assert c["bundle_discount_usd"] == -1_000.0
    assert c["bundle_discount_pct"] == -10.0
    assert [ob["allocated_price_usd"] for ob in c["obligations"]] == [5_500.0, 5_500.0]
    assert any(a["code"] == "BUNDLE_SSP_DISCOUNT_ALLOCATION" and "premium" in a["message"] for a in res["alerts"])


def test_ssp_deep_discount_triggers_high_severity_and_review_required() -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "CTR-DEEP",
                "customer_name": "MegaBuyer",
                "billing_period": "2026-12",
                "contract_value_usd": 7_000.00,
                "obligations": [
                    {"obligation_id": "O1", "name": "License", "recognition_method": "POINT_IN_TIME", "delivery_period": "2026-12", "ssp_usd": 6_000.00},
                    {"obligation_id": "O2", "name": "SaaS", "recognition_method": "RATABLE_MONTHLY", "start_period": "2026-12", "term_months": 6, "ssp_usd": 4_000.00},
                ],
            }
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    assert res["status"] == "REVIEW_REQUIRED"
    disc_alert = next(a for a in res["alerts"] if a["code"] == "BUNDLE_SSP_DISCOUNT_ALLOCATION")
    assert disc_alert["severity"] == "HIGH"


def test_ssp_default_for_single_obligation_omitting_ssp() -> None:
    res = run_rev_rec_waterfall(_single_ratable_payload(contract_value_usd=6_000.0, term_months=6))
    _assert_all_invariants(res)
    c = res["contracts"][0]
    assert c["total_ssp_usd"] == 6_000.0
    assert c["bundle_discount_usd"] == 0.0
    assert c["obligations"][0]["allocated_price_usd"] == 6_000.0


def test_ssp_zero_dollar_and_100_pct_refunded_contract() -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "CTR-ZERO",
                "customer_name": "Promo Partner",
                "billing_period": "2026-12",
                "contract_value_usd": 0.0,
                "obligations": [
                    {"obligation_id": "Z1", "name": "Free Pilot", "recognition_method": "RATABLE_MONTHLY", "start_period": "2026-12", "term_months": 3, "ssp_usd": 300.0},
                    {"obligation_id": "Z2", "name": "Free Setup", "recognition_method": "POINT_IN_TIME", "delivery_period": "2026-12", "ssp_usd": 100.0},
                ],
            }
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    assert all(ob["allocated_price_cents"] == 0 for ob in res["contracts"][0]["obligations"])


def test_ssp_allocation_tie_breaking_deterministic_by_lowest_index() -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "CTR-TIE",
                "customer_name": "TieBreak LLC",
                "billing_period": "2026-12",
                "contract_value_cents": 5,
                "obligations": [
                    {"obligation_id": "T1", "name": "A", "recognition_method": "POINT_IN_TIME", "delivery_period": "2026-12", "ssp_cents": 10},
                    {"obligation_id": "T2", "name": "B", "recognition_method": "POINT_IN_TIME", "delivery_period": "2026-12", "ssp_cents": 10},
                    {"obligation_id": "T3", "name": "C", "recognition_method": "POINT_IN_TIME", "delivery_period": "2026-12", "ssp_cents": 10},
                ],
            }
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    assert [ob["allocated_price_cents"] for ob in res["contracts"][0]["obligations"]] == [2, 2, 1]


# ---------------------------------------------------------------------------
# 4. Ratable Monthly Exact Conservation Across Prime & Multi-Year Counts
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("term_months", [1, 3, 6, 7, 11, 13, 17, 19, 23, 24, 36, 37])
def test_ratable_monthly_prime_and_multiyear_zero_residue(term_months: int) -> None:
    payload = _single_ratable_payload(
        contract_value_usd=10_000.01,
        billing_period="2026-10",
        start_period="2026-10",
        term_months=term_months,
        report_period="2026-12",
    )
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    sched = res["contracts"][0]["obligations"][0]["schedule"]
    assert len(sched) == term_months
    monthly_vals = [s["recognized_cents"] for s in sched]
    assert sum(monthly_vals) == 1_000_001
    assert max(monthly_vals) - min(monthly_vals) <= 1
    assert res["monthly_rollforward"][-1]["ending_deferred_cents"] == 0


def test_ratable_monthly_prepaid_future_start_period() -> None:
    payload = _single_ratable_payload(
        contract_value_usd=12_000.0,
        billing_period="2026-10",
        start_period="2027-01",
        term_months=12,
        report_period="2026-12",
    )
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    ps = res["period_summary"]
    assert ps["cumulative_recognized_usd"] == 0.0
    assert ps["ending_deferred_usd"] == 12_000.0
    assert ps["short_term_deferred_usd"] == 12_000.0
    assert ps["long_term_deferred_usd"] == 0.0
    assert ps["book_to_bill_ratio"] is None


def test_ratable_monthly_year_boundary_rollover_dec_to_jan() -> None:
    payload = _single_ratable_payload(
        contract_value_usd=300.0,
        billing_period="2026-11",
        start_period="2026-11",
        term_months=3,
        report_period="2026-12",
    )
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    periods = [s["period"] for s in res["contracts"][0]["obligations"][0]["schedule"]]
    assert periods == ["2026-11", "2026-12", "2027-01"]


def test_ratable_monthly_single_cent_over_seven_months() -> None:
    payload = _single_ratable_payload(
        contract_value_usd=0.01,
        billing_period="2026-10",
        start_period="2026-10",
        term_months=7,
        report_period="2026-12",
    )
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    vals = [s["recognized_cents"] for s in res["contracts"][0]["obligations"][0]["schedule"]]
    assert vals == [1, 0, 0, 0, 0, 0, 0]


# ---------------------------------------------------------------------------
# 5. Point-in-Time & Milestone Recognition
# ---------------------------------------------------------------------------


def test_point_in_time_delivered_recognizes_100_pct_in_delivery_period() -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "CTR-PIT",
                "customer_name": "Hardware Buyer",
                "billing_period": "2026-11",
                "contract_value_usd": 5_000.00,
                "obligations": [
                    {
                        "obligation_id": "PIT-1",
                        "name": "Terminal Kit",
                        "recognition_method": "POINT_IN_TIME",
                        "delivery_period": "2026-12",
                        "delivered": True,
                    }
                ],
            }
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    ps = res["period_summary"]
    assert ps["beginning_deferred_usd"] == 5_000.0
    assert ps["period_recognized_usd"] == 5_000.0
    assert ps["ending_deferred_usd"] == 0.0


def test_point_in_time_undelivered_remains_100_pct_deferred() -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "CTR-UNDELIV",
                "customer_name": "Preorder Co",
                "billing_period": "2026-12",
                "contract_value_usd": 4_500.00,
                "obligations": [
                    {
                        "obligation_id": "PIT-U",
                        "name": "Backordered Hardware",
                        "recognition_method": "POINT_IN_TIME",
                        "delivered": False,
                    }
                ],
            }
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    ob = res["contracts"][0]["obligations"][0]
    assert ob["schedule"] == []
    assert ob["remaining_deferred_usd"] == 4_500.0
    assert res["period_summary"]["ending_deferred_usd"] == 4_500.0
    assert res["period_summary"]["short_term_deferred_usd"] == 4_500.0


def test_milestone_completed_recognizes_in_milestone_period() -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "CTR-MS",
                "customer_name": "Enterprise Client",
                "billing_period": "2026-10",
                "contract_value_usd": 9_000.00,
                "obligations": [
                    {
                        "obligation_id": "MS-1",
                        "name": "ERP Cutover Go-Live",
                        "recognition_method": "MILESTONE",
                        "milestone_period": "2026-12",
                        "milestone_completed": True,
                    }
                ],
            }
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    assert res["period_summary"]["beginning_deferred_usd"] == 9_000.0
    assert res["period_summary"]["period_recognized_usd"] == 9_000.0
    assert res["period_summary"]["ending_deferred_usd"] == 0.0


def test_milestone_uncompleted_remains_100_pct_deferred_st() -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "CTR-MS-OPEN",
                "customer_name": "Pending Migration Inc",
                "billing_period": "2026-11",
                "contract_value_usd": 7_500.00,
                "obligations": [
                    {
                        "obligation_id": "MS-OPEN",
                        "name": "Phase 2 Go-Live",
                        "recognition_method": "MILESTONE",
                        "milestone_completed": False,
                    }
                ],
            }
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    assert res["period_summary"]["cumulative_recognized_usd"] == 0.0
    assert res["period_summary"]["ending_deferred_usd"] == 7_500.0
    assert res["period_summary"]["short_term_deferred_usd"] == 7_500.0
    assert res["contracts"][0]["obligations"][0]["remaining_deferred_usd"] == 7_500.0


def test_milestone_future_completion_beyond_12_months_classified_lt() -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "CTR-MS-LT",
                "customer_name": "Multi-Year Project Co",
                "billing_period": "2026-12",
                "contract_value_usd": 15_000.00,
                "obligations": [
                    {
                        "obligation_id": "MS-LT",
                        "name": "Year-2 Phase Acceptance",
                        "recognition_method": "MILESTONE",
                        "milestone_period": "2028-03",
                        "milestone_completed": True,
                    }
                ],
            }
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    assert res["period_summary"]["short_term_deferred_usd"] == 0.0
    assert res["period_summary"]["long_term_deferred_usd"] == 15_000.0
    assert res["status"] == "REVIEW_REQUIRED"  # 100% LT share >= 50%


# ---------------------------------------------------------------------------
# 6. Gift Card Proportional Breakage & Cap Mechanics
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("rate_pct", "redeemed_usd", "expected_breakage_cents"),
    [
        (5.0, 950.00, 5_000),       # 950 * (5/95) = $50.00
        (8.0, 2_300.00, 20_000),    # 2300 * (8/92) = $200.00
        (10.0, 900.00, 10_000),     # 900 * (10/90) = $100.00
        (12.5, 700.00, 10_000),     # 700 * (12.5/87.5) = $100.00
        (10.0, 100.00, 1_111),      # 100 * (1/9) = 11.111... -> 1111c (ROUND_HALF_UP)
        (10.0, 50.00, 556),         # 50 * (1/9) = 5.555... -> 556c (ROUND_HALF_UP)
    ],
)
def test_gift_card_exact_proportional_breakage_formula(
    rate_pct: float,
    redeemed_usd: float,
    expected_breakage_cents: int,
) -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "CTR-GC",
                "customer_name": "Gift Card Cohort",
                "billing_period": "2026-12",
                "contract_value_usd": 10_000.00,
                "obligations": [
                    {
                        "obligation_id": "GC-1",
                        "name": "Gift Cards",
                        "recognition_method": "GIFT_CARD_BREAKAGE",
                        "breakage_rate_pct": rate_pct,
                        "redemptions": [{"period": "2026-12", "amount_usd": redeemed_usd}],
                    }
                ],
            }
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    ob = res["contracts"][0]["obligations"][0]
    assert ob["period_breakage_recognized_cents"] == expected_breakage_cents
    assert ob["schedule"][0]["breakage_cents"] == expected_breakage_cents


def test_gift_card_breakage_rate_decimal_alias() -> None:
    p_pct = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "GC-1",
                "billing_period": "2026-11",
                "contract_value_usd": 10_000.0,
                "obligations": [
                    {
                        "obligation_id": "O1",
                        "recognition_method": "GIFT_CARD_BREAKAGE",
                        "breakage_rate_pct": 8.0,
                        "redemptions": [{"period": "2026-12", "amount_usd": 2_300.0}],
                    }
                ],
            }
        ],
    }
    p_dec = copy.deepcopy(p_pct)
    del p_dec["contracts"][0]["obligations"][0]["breakage_rate_pct"]
    p_dec["contracts"][0]["obligations"][0]["breakage_rate"] = 0.08

    r1 = run_rev_rec_waterfall(p_pct)
    r2 = run_rev_rec_waterfall(p_dec)
    assert r1["revrec_merkle_root"] == r2["revrec_merkle_root"]
    assert r1["period_summary"]["period_breakage_recognized_usd"] == 200.0


def test_gift_card_breakage_zero_rate_recognizes_only_redemptions() -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "GC-ZERO",
                "billing_period": "2026-12",
                "contract_value_usd": 1_000.0,
                "obligations": [
                    {
                        "obligation_id": "O1",
                        "recognition_method": "GIFT_CARD_BREAKAGE",
                        "breakage_rate_pct": 0.0,
                        "redemptions": [{"period": "2026-12", "amount_usd": 400.0}],
                    }
                ],
            }
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    assert res["period_summary"]["period_recognized_usd"] == 400.0
    assert res["period_summary"]["period_breakage_recognized_usd"] == 0.0
    assert res["period_summary"]["ending_deferred_usd"] == 600.0
    assert not any(a["code"] == "GIFT_CARD_BREAKAGE_RECOGNIZED" for a in res["alerts"])


def test_gift_card_breakage_exact_100_pct_exhaustion_at_expected_redemption() -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "GC-EXACT",
                "billing_period": "2026-11",
                "contract_value_usd": 10_000.0,
                "obligations": [
                    {
                        "obligation_id": "O1",
                        "recognition_method": "GIFT_CARD_BREAKAGE",
                        "breakage_rate_pct": 8.0,
                        "redemptions": [
                            {"period": "2026-11", "amount_usd": 4_600.0},
                            {"period": "2026-12", "amount_usd": 4_600.0},
                        ],
                    }
                ],
            }
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    ob = res["contracts"][0]["obligations"][0]
    assert ob["total_redemptions_recognized_usd"] == 9_200.0
    assert ob["total_breakage_recognized_usd"] == 800.0
    assert ob["remaining_deferred_usd"] == 0.0
    assert ob["breakage_cap_triggered"] is False


def test_gift_card_breakage_capped_when_redemptions_exceed_expected_ratio() -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "GC-CAP",
                "billing_period": "2026-11",
                "contract_value_usd": 10_000.0,
                "obligations": [
                    {
                        "obligation_id": "O1",
                        "recognition_method": "GIFT_CARD_BREAKAGE",
                        "breakage_rate_pct": 8.0,
                        "redemptions": [{"period": "2026-12", "amount_usd": 9_500.0}],
                    }
                ],
            }
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    ob = res["contracts"][0]["obligations"][0]
    assert ob["total_redemptions_recognized_usd"] == 9_500.0
    assert ob["total_breakage_recognized_usd"] == 500.0
    assert ob["cumulative_recognized_usd"] == 10_000.0
    assert ob["remaining_deferred_usd"] == 0.0
    assert ob["breakage_cap_triggered"] is True
    assert res["status"] == "REVIEW_REQUIRED"
    brk_alert = next(a for a in res["alerts"] if a["code"] == "GIFT_CARD_BREAKAGE_RECOGNIZED")
    assert brk_alert["severity"] == "HIGH"


def test_gift_card_breakage_capped_when_redemptions_exceed_face_value() -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "GC-OVER",
                "billing_period": "2026-11",
                "contract_value_usd": 10_000.0,
                "obligations": [
                    {
                        "obligation_id": "O1",
                        "recognition_method": "GIFT_CARD_BREAKAGE",
                        "breakage_rate_pct": 8.0,
                        "redemptions": [
                            {"period": "2026-11", "amount_usd": 9_200.0},
                            {"period": "2026-12", "amount_usd": 1_500.0},
                        ],
                    }
                ],
            }
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    ob = res["contracts"][0]["obligations"][0]
    assert ob["cumulative_recognized_usd"] == 10_000.0
    assert ob["remaining_deferred_usd"] == 0.0
    assert ob["schedule"][1]["recognized_cents"] == 0
    assert ob["breakage_cap_triggered"] is True


def test_gift_card_high_breakage_rate_triggers_high_alert_and_review_required() -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "GC-HIGH",
                "billing_period": "2026-12",
                "contract_value_usd": 10_000.0,
                "obligations": [
                    {
                        "obligation_id": "O1",
                        "recognition_method": "GIFT_CARD_BREAKAGE",
                        "breakage_rate_pct": 20.0,
                        "redemptions": [{"period": "2026-12", "amount_usd": 4_000.0}],
                    }
                ],
            }
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    assert res["period_summary"]["period_breakage_recognized_usd"] == 1_000.0
    assert res["status"] == "REVIEW_REQUIRED"
    brk_alert = next(a for a in res["alerts"] if a["code"] == "GIFT_CARD_BREAKAGE_RECOGNIZED")
    assert brk_alert["severity"] == "HIGH"


def test_gift_card_redemptions_dict_form_and_same_period_aggregation() -> None:
    p_dict = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "GC-MAP",
                "billing_period": "2026-11",
                "contract_value_usd": 10_000.0,
                "obligations": [
                    {
                        "obligation_id": "O1",
                        "recognition_method": "GIFT_CARD_BREAKAGE",
                        "breakage_rate_pct": 8.0,
                        "redemptions": {"2026-11": 2_300.0, "2026-12": 4_600.0},
                    }
                ],
            }
        ],
    }
    p_dup_list = copy.deepcopy(p_dict)
    p_dup_list["contracts"][0]["obligations"][0]["redemptions"] = [
        {"period": "2026-11", "amount_usd": 1_000.0},
        {"period": "2026-11", "amount_usd": 1_300.0},
        {"period": "2026-12", "amount_usd": 4_600.0},
    ]
    r1 = run_rev_rec_waterfall(p_dict)
    r2 = run_rev_rec_waterfall(p_dup_list)
    _assert_all_invariants(r1)
    _assert_all_invariants(r2)
    assert r1["revrec_merkle_root"] == r2["revrec_merkle_root"]


# ---------------------------------------------------------------------------
# 7. Credit Memos & Refunds
# ---------------------------------------------------------------------------


def test_credit_memo_same_period_as_billing_reduces_net_price_and_deferred() -> None:
    payload = _single_ratable_payload(
        contract_value_usd=6_500.0,
        billing_period="2026-12",
        start_period="2026-12",
        term_months=6,
        report_period="2026-12",
        credit_memos=[{"memo_id": "CM-1", "period": "2026-12", "amount_usd": 500.0, "reason": "Adjustment"}],
    )
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    ps = res["period_summary"]
    assert ps["period_billings_usd"] == 6_500.0
    assert ps["period_credit_memos_usd"] == 500.0
    assert ps["period_recognized_usd"] == 1_000.0
    assert ps["ending_deferred_usd"] == 5_000.0


def test_credit_memo_later_period_preserves_rollforward_and_st_lt_identity() -> None:
    payload = _single_ratable_payload(
        contract_value_usd=12_600.0,
        billing_period="2026-10",
        start_period="2026-10",
        term_months=12,
        report_period="2026-12",
        credit_memos=[{"memo_id": "CM-LATE", "period": "2026-12", "amount_usd": 600.0, "reason": "Retroactive rebate"}],
    )
    # Report BEFORE credit memo is posted (2026-11)
    r_before = run_rev_rec_waterfall(payload, report_period="2026-11")
    _assert_all_invariants(r_before)
    assert r_before["period_summary"]["ending_deferred_usd"] == 10_600.0
    assert r_before["period_summary"]["short_term_deferred_usd"] == 10_600.0

    # Report IN credit memo period (2026-12)
    r_in = run_rev_rec_waterfall(payload)
    _assert_all_invariants(r_in)
    assert r_in["period_summary"]["period_credit_memos_usd"] == 600.0
    assert r_in["period_summary"]["ending_deferred_usd"] == 9_000.0
    assert r_in["monthly_rollforward"][-1]["ending_deferred_usd"] == 0.0


def test_credit_memo_shorthand_field_on_contract() -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "CTR-SHORT-CM",
                "billing_period": "2026-12",
                "contract_value_usd": 1_250.0,
                "credit_memo_usd": 50.0,
                "obligations": [
                    {
                        "obligation_id": "O1",
                        "recognition_method": "RATABLE_MONTHLY",
                        "start_period": "2026-12",
                        "term_months": 6,
                    }
                ],
            }
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    assert res["contracts"][0]["net_transaction_price_usd"] == 1_200.0
    assert res["period_summary"]["period_credit_memos_usd"] == 50.0
    assert res["period_summary"]["period_recognized_usd"] == 200.0
    assert res["period_summary"]["ending_deferred_usd"] == 1_000.0


def test_multiple_credit_memos_across_periods() -> None:
    payload = _single_ratable_payload(
        contract_value_usd=13_000.0,
        billing_period="2026-10",
        start_period="2026-10",
        term_months=12,
        report_period="2026-12",
        credit_memos=[
            {"memo_id": "CM-1", "period": "2026-10", "amount_usd": 400.0},
            {"memo_id": "CM-2", "period": "2026-12", "amount_usd": 600.0},
        ],
    )
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    assert res["contracts"][0]["net_transaction_price_usd"] == 12_000.0
    assert res["period_summary"]["ending_deferred_usd"] == 9_000.0


def test_full_refund_credit_memo_equal_to_contract_value() -> None:
    payload = _single_ratable_payload(
        contract_value_usd=3_000.0,
        billing_period="2026-12",
        start_period="2026-12",
        term_months=3,
        report_period="2026-12",
        credit_memos=[{"memo_id": "CM-FULL", "period": "2026-12", "amount_usd": 3_000.0}],
    )
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    assert res["contracts"][0]["net_transaction_price_usd"] == 0.0
    assert res["period_summary"]["ending_deferred_usd"] == 0.0
    assert res["total_debits_usd"] == 6_000.0  # $3,000 billing + $3,000 credit memo


# ---------------------------------------------------------------------------
# 8. Short-Term (<=12m) vs Long-Term (>12m) Split Boundary & Status Rules
# ---------------------------------------------------------------------------


def test_st_lt_exact_12_month_boundary_12_is_st_13_is_lt() -> None:
    # Billed & starts 2026-12 for 14 months:
    # Month 1 (2026-12): recognized ($100)
    # Months 2..13 (2027-01..2027-12, delta 1..12): 12 months ST ($1,200)
    # Month 14 (2028-01, delta 13): 1 month LT ($100)
    payload = _single_ratable_payload(
        contract_value_usd=1_400.0,
        billing_period="2026-12",
        start_period="2026-12",
        term_months=14,
        report_period="2026-12",
    )
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    ps = res["period_summary"]
    assert ps["period_recognized_usd"] == 100.0
    assert ps["short_term_deferred_usd"] == 1_200.0
    assert ps["long_term_deferred_usd"] == 100.0
    assert ps["ending_deferred_usd"] == 1_300.0


def test_high_lt_share_ge_50_pct_triggers_review_required() -> None:
    # 36 months starting 2026-12: 1 mo rec, 12 mo ST, 23 mo LT (23/35 = 65.71% >= 50%)
    payload = _single_ratable_payload(
        contract_value_usd=36_000.0,
        billing_period="2026-12",
        start_period="2026-12",
        term_months=36,
        report_period="2026-12",
    )
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    assert res["status"] == "REVIEW_REQUIRED"
    lt_alert = next(a for a in res["alerts"] if a["code"] == "LONG_TERM_DEFERRED_LIABILITY")
    assert lt_alert["severity"] == "HIGH"


def test_backlog_concentration_50_50_split_does_not_alert() -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "C1",
                "billing_period": "2026-12",
                "contract_value_usd": 6_000.0,
                "obligations": [{"obligation_id": "O1", "recognition_method": "RATABLE_MONTHLY", "start_period": "2026-12", "term_months": 6}],
            },
            {
                "contract_id": "C2",
                "billing_period": "2026-12",
                "contract_value_usd": 6_000.0,
                "obligations": [{"obligation_id": "O2", "recognition_method": "RATABLE_MONTHLY", "start_period": "2026-12", "term_months": 6}],
            },
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    assert res["alerts"] == []
    assert res["status"] == "AUDIT_READY"


def test_backlog_concentration_ge_70_pct_triggers_high_and_review_required() -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "WHALE",
                "billing_period": "2026-12",
                "contract_value_usd": 9_000.0,
                "obligations": [{"obligation_id": "O1", "recognition_method": "RATABLE_MONTHLY", "start_period": "2026-12", "term_months": 6}],
            },
            {
                "contract_id": "SMALL",
                "billing_period": "2026-12",
                "contract_value_usd": 1_000.0,
                "obligations": [{"obligation_id": "O2", "recognition_method": "RATABLE_MONTHLY", "start_period": "2026-12", "term_months": 6}],
            },
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    assert res["status"] == "REVIEW_REQUIRED"
    conc = next(a for a in res["alerts"] if a["code"] == "UNRECOGNIZED_BACKLOG_CONCENTRATION")
    assert conc["severity"] == "HIGH"
    assert conc["contract_id"] == "WHALE"


def test_future_unbilled_contract_has_zero_deferred_but_counts_in_rpo_backlog() -> None:
    payload = _single_ratable_payload(
        contract_value_usd=12_000.0,
        billing_period="2027-02",
        start_period="2027-02",
        term_months=12,
        report_period="2026-12",
    )
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    ps = res["period_summary"]
    assert ps["ending_deferred_usd"] == 0.0
    assert ps["short_term_deferred_usd"] == 0.0
    assert ps["long_term_deferred_usd"] == 0.0
    assert ps["remaining_backlog_usd"] == 12_000.0
    assert res["journal_entries"] == []


def test_recognition_before_billing_flags_review_required_with_exact_conservation() -> None:
    payload = {
        "report_period": "2026-10",
        "contracts": [
            {
                "contract_id": "CTR-UNBILLED",
                "billing_period": "2026-11",
                "contract_value_usd": 2_000.0,
                "obligations": [
                    {
                        "obligation_id": "O1",
                        "recognition_method": "POINT_IN_TIME",
                        "delivery_period": "2026-10",
                    }
                ],
            }
        ],
    }
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    assert res["period_summary"]["ending_deferred_usd"] == -2_000.0
    assert res["period_summary"]["short_term_deferred_pct"] is None
    assert res["status"] == "REVIEW_REQUIRED"


# ---------------------------------------------------------------------------
# 9. Empty Contracts, Single Contract & Custom Horizon Edge Cases
# ---------------------------------------------------------------------------


def test_empty_contracts_edge_case() -> None:
    res = run_rev_rec_waterfall({"shop_name": "Empty Shop", "report_period": "2026-12", "contracts": []})
    _assert_all_invariants(res)
    assert res["status"] == "AUDIT_READY"
    assert res["contracts"] == []
    assert len(res["monthly_rollforward"]) == 1
    assert res["monthly_rollforward"][0]["period"] == "2026-12"
    assert res["monthly_rollforward"][0]["ending_deferred_cents"] == 0
    assert res["journal_entries"] == []
    assert res["total_debits_usd"] == 0.0
    assert res["total_credits_usd"] == 0.0
    assert res["alerts"] == []
    assert res["period_summary"]["book_to_bill_ratio"] is None
    assert "No active contracts" in res["rendered_markdown"]


def test_single_contract_no_alerts_audit_ready() -> None:
    res = run_rev_rec_waterfall(
        _single_ratable_payload(
            contract_value_usd=6_000.0,
            billing_period="2026-12",
            start_period="2026-12",
            term_months=6,
            report_period="2026-12",
        )
    )
    _assert_all_invariants(res)
    assert res["status"] == "AUDIT_READY"
    assert res["alerts"] == []
    assert res["period_summary"]["book_to_bill_ratio"] == 6.0


def test_custom_horizon_start_and_horizon_end_padding() -> None:
    payload = _single_ratable_payload(
        contract_value_usd=300.0,
        billing_period="2026-12",
        start_period="2026-12",
        term_months=3,
        report_period="2026-12",
    )
    payload["horizon_start"] = "2026-10"
    payload["horizon_end"] = "2027-06"
    res = run_rev_rec_waterfall(payload)
    _assert_all_invariants(res)
    assert res["horizon_start"] == "2026-10"
    assert res["horizon_end"] == "2027-06"
    assert res["horizon_months"] == 9
    assert res["monthly_rollforward"][0]["ending_deferred_cents"] == 0
    assert res["monthly_rollforward"][-1]["ending_deferred_cents"] == 0


def test_cents_input_keys_produce_identical_results_to_usd_keys() -> None:
    p_usd = {
        "shop_name": "Parity Shop",
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "CTR-PAR",
                "customer_name": "Parity Customer",
                "billing_period": "2026-12",
                "contract_value_usd": 1_050.25,
                "credit_memos": [{"memo_id": "CM-1", "period": "2026-12", "amount_usd": 50.25}],
                "obligations": [
                    {"obligation_id": "O1", "name": "H", "recognition_method": "POINT_IN_TIME", "delivery_period": "2026-12", "ssp_usd": 400.00},
                    {"obligation_id": "O2", "name": "S", "recognition_method": "RATABLE_MONTHLY", "start_period": "2026-12", "term_months": 3, "ssp_usd": 800.00},
                ],
            }
        ],
    }
    p_cents = {
        "shop_name": "Parity Shop",
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "CTR-PAR",
                "customer_name": "Parity Customer",
                "billing_period": "2026-12",
                "contract_value_cents": 105_025,
                "credit_memos": [{"memo_id": "CM-1", "period": "2026-12", "amount_cents": 5_025}],
                "obligations": [
                    {"obligation_id": "O1", "name": "H", "recognition_method": "POINT_IN_TIME", "delivery_period": "2026-12", "ssp_cents": 40_000},
                    {"obligation_id": "O2", "name": "S", "recognition_method": "RATABLE_MONTHLY", "start_period": "2026-12", "term_months": 3, "ssp_cents": 80_000},
                ],
            }
        ],
    }
    r1 = run_rev_rec_waterfall(p_usd)
    r2 = run_rev_rec_waterfall(p_cents)
    _assert_all_invariants(r1)
    _assert_all_invariants(r2)
    assert r1["revrec_merkle_root"] == r2["revrec_merkle_root"]


# ---------------------------------------------------------------------------
# 10. Input Immutability, Determinism, Merkle Integrity & Randomized Stress
# ---------------------------------------------------------------------------


def test_input_payload_never_mutated() -> None:
    payload = demo_rev_rec_payload()
    snapshot = copy.deepcopy(payload)
    res = run_rev_rec_waterfall(payload)
    assert payload == snapshot
    # Mutating returned result must also not corrupt input payload
    res["contracts"][0]["obligations"][0]["allocated_price_cents"] = 999
    assert payload == snapshot


def test_determinism_and_merkle_root_stability_across_runs_and_contract_order() -> None:
    r1 = run_rev_rec_waterfall(demo=True)
    r2 = run_rev_rec_waterfall(demo=True)
    assert r1["revrec_merkle_root"] == r2["revrec_merkle_root"]
    assert r1["period_summary"] == r2["period_summary"]
    assert r1["monthly_rollforward"] == r2["monthly_rollforward"]
    assert r1["journal_entries"] == r2["journal_entries"]

    # Reversing contract input order yields identical canonical Merkle root
    reversed_payload = demo_rev_rec_payload()
    reversed_payload["contracts"] = list(reversed(reversed_payload["contracts"]))
    r3 = run_rev_rec_waterfall(reversed_payload)
    _assert_all_invariants(r3)
    assert r3["revrec_merkle_root"] == r1["revrec_merkle_root"]


def test_merkle_root_changes_on_single_cent_perturbation() -> None:
    p1 = demo_rev_rec_payload()
    p2 = demo_rev_rec_payload()
    p2["contracts"][0]["contract_value_usd"] = 36_000.01
    r1 = run_rev_rec_waterfall(p1)
    r2 = run_rev_rec_waterfall(p2)
    _assert_all_invariants(r1)
    _assert_all_invariants(r2)
    assert r1["revrec_merkle_root"] != r2["revrec_merkle_root"]


def test_merkle_root_rfc6962_domain_separation_verified() -> None:
    leaf_a = rev_rec._hash_leaf("claim-a")
    leaf_b = rev_rec._hash_leaf("claim-b")
    assert leaf_a == hashlib.sha256(b"\x00claim-a").hexdigest()
    assert leaf_b == hashlib.sha256(b"\x00claim-b").hexdigest()
    expected_node = hashlib.sha256(
        b"\x01" + bytes.fromhex(leaf_a) + bytes.fromhex(leaf_b)
    ).hexdigest()
    assert rev_rec._hash_node(leaf_a, leaf_b) == expected_node
    assert rev_rec._merkle_root([leaf_a, leaf_b]) == expected_node
    assert rev_rec._merkle_root([]) == rev_rec._EMPTY_MERKLE_ROOT


def test_randomized_multi_contract_stress_invariants() -> None:
    rng = random.Random(20261207)
    base_periods = ["2026-08", "2026-09", "2026-10", "2026-11", "2026-12", "2027-01"]
    prime_terms = [1, 3, 5, 7, 11, 13, 17, 19, 23, 24, 29]

    for trial in range(25):
        n_contracts = rng.randint(1, 5)
        contracts: list[dict[str, Any]] = []
        for c_idx in range(n_contracts):
            bill_p = rng.choice(base_periods[:5])
            gross_c = rng.randint(100, 5_000_000)
            cm_c = rng.randint(0, gross_c // 4)
            cms = (
                [{"memo_id": f"CM-{c_idx}", "period": rng.choice([bill_p, "2026-12"]), "amount_cents": cm_c}]
                if cm_c > 0
                else []
            )
            n_obs = rng.randint(1, 4)
            obs: list[dict[str, Any]] = []
            for o_idx in range(n_obs):
                meth = rng.choice(list(RECOGNITION_METHODS))
                ssp_c = rng.randint(50, 2_000_000)
                ob: dict[str, Any] = {
                    "obligation_id": f"C{c_idx}-O{o_idx}",
                    "name": f"Obligation {o_idx}",
                    "recognition_method": meth,
                    "ssp_cents": ssp_c,
                }
                if meth == "POINT_IN_TIME":
                    ob["delivery_period"] = rng.choice(base_periods)
                    ob["delivered"] = rng.choice([True, True, False])
                elif meth == "MILESTONE":
                    ob["milestone_period"] = rng.choice(base_periods)
                    ob["milestone_completed"] = rng.choice([True, True, False])
                elif meth == "RATABLE_MONTHLY":
                    ob["start_period"] = bill_p
                    ob["term_months"] = rng.choice(prime_terms)
                else:
                    ob["breakage_rate_pct"] = rng.choice([0.0, 5.0, 8.0, 12.5, 18.0])
                    ob["redemptions"] = [
                        {"period": "2026-11", "amount_cents": rng.randint(0, gross_c // 2)},
                        {"period": "2026-12", "amount_cents": rng.randint(0, gross_c)},
                    ]
                obs.append(ob)
            contracts.append(
                {
                    "contract_id": f"T{trial}-C{c_idx}",
                    "customer_name": f"Customer {c_idx}",
                    "billing_period": bill_p,
                    "contract_value_cents": gross_c,
                    "credit_memos": cms,
                    "obligations": obs,
                }
            )
        res = run_rev_rec_waterfall({"report_period": "2026-12", "contracts": contracts})
        _assert_all_invariants(res)


# ---------------------------------------------------------------------------
# 11. Strict Input Validation (Malformed & Adversarial Inputs)
# ---------------------------------------------------------------------------


def test_validation_missing_or_non_dict_payload() -> None:
    with pytest.raises(ValueError, match="rev_rec_payload is required"):
        run_rev_rec_waterfall(None, demo=False)
    with pytest.raises(ValueError, match="must be a dict"):
        run_rev_rec_waterfall("not-a-dict")  # type: ignore[arg-type]


@pytest.mark.parametrize("bad_period", ["2026-13", "2026-00", "2026", "2026/12", "", "1800-01", 202612])
def test_validation_invalid_report_period(bad_period: Any) -> None:
    with pytest.raises(ValueError, match="report_period"):
        run_rev_rec_waterfall({"contracts": []}, report_period=bad_period)


def test_validation_contracts_container_and_duplicates() -> None:
    with pytest.raises(ValueError, match="contracts must be a list"):
        run_rev_rec_waterfall({"contracts": "bad"})
    with pytest.raises(ValueError, match="must be a dict"):
        run_rev_rec_waterfall({"contracts": [123]})
    dup = _single_ratable_payload()
    dup["contracts"].append(copy.deepcopy(dup["contracts"][0]))
    with pytest.raises(ValueError, match="Duplicate contract_id"):
        run_rev_rec_waterfall(dup)


@pytest.mark.parametrize("bad_val", [-1.0, float("nan"), float("inf"), float("-inf"), True, False, "abc"])
def test_validation_invalid_contract_value(bad_val: Any) -> None:
    payload = _single_ratable_payload()
    payload["contracts"][0]["contract_value_usd"] = bad_val
    with pytest.raises(ValueError):
        run_rev_rec_waterfall(payload)


def test_validation_credit_memos_exceed_contract_value() -> None:
    payload = _single_ratable_payload(
        contract_value_usd=1_000.0,
        credit_memos=[{"memo_id": "CM-BIG", "period": "2026-12", "amount_usd": 1_000.01}],
    )
    with pytest.raises(ValueError, match="exceed gross contract value"):
        run_rev_rec_waterfall(payload)


def test_validation_obligations_empty_duplicate_or_unknown_method() -> None:
    p_empty = _single_ratable_payload()
    p_empty["contracts"][0]["obligations"] = []
    with pytest.raises(ValueError, match="non-empty list"):
        run_rev_rec_waterfall(p_empty)

    p_dup_ob = _single_ratable_payload()
    p_dup_ob["contracts"][0]["obligations"][0]["ssp_usd"] = 1_000.0
    p_dup_ob["contracts"][0]["obligations"].append(copy.deepcopy(p_dup_ob["contracts"][0]["obligations"][0]))
    with pytest.raises(ValueError, match="Duplicate obligation_id"):
        run_rev_rec_waterfall(p_dup_ob)

    p_bad_meth = _single_ratable_payload()
    p_bad_meth["contracts"][0]["obligations"][0]["recognition_method"] = "MAGIC_METHOD"
    with pytest.raises(ValueError, match="recognition_method"):
        run_rev_rec_waterfall(p_bad_meth)


def test_validation_ssp_missing_on_multi_obligation_or_zero_total_ssp() -> None:
    p_missing = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "C1",
                "billing_period": "2026-12",
                "contract_value_usd": 1_000.0,
                "obligations": [
                    {"obligation_id": "O1", "recognition_method": "POINT_IN_TIME", "ssp_usd": 500.0},
                    {"obligation_id": "O2", "recognition_method": "POINT_IN_TIME"},
                ],
            }
        ],
    }
    with pytest.raises(ValueError, match="ssp_usd is required"):
        run_rev_rec_waterfall(p_missing)

    p_zero_ssp = _single_ratable_payload(contract_value_usd=1_000.0)
    p_zero_ssp["contracts"][0]["obligations"][0]["ssp_usd"] = 0.0
    with pytest.raises(ValueError, match="total SSP must be > 0"):
        run_rev_rec_waterfall(p_zero_ssp)


@pytest.mark.parametrize("bad_term", [0, -6, 2.5, True, None])
def test_validation_invalid_ratable_term_months(bad_term: Any) -> None:
    payload = _single_ratable_payload()
    payload["contracts"][0]["obligations"][0]["term_months"] = bad_term
    with pytest.raises(ValueError, match="term_months"):
        run_rev_rec_waterfall(payload)


@pytest.mark.parametrize("bad_rate", [-0.1, 100.0, 120.0, float("nan"), float("inf"), True])
def test_validation_invalid_gift_card_breakage_rate_pct(bad_rate: Any) -> None:
    payload = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "GC-BAD",
                "billing_period": "2026-12",
                "contract_value_usd": 1_000.0,
                "obligations": [
                    {
                        "obligation_id": "O1",
                        "recognition_method": "GIFT_CARD_BREAKAGE",
                        "breakage_rate_pct": bad_rate,
                    }
                ],
            }
        ],
    }
    with pytest.raises(ValueError, match="breakage_rate_pct"):
        run_rev_rec_waterfall(payload)


def test_validation_invalid_breakage_rate_decimal_and_redemptions() -> None:
    p_rate = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "GC-BAD-DEC",
                "billing_period": "2026-12",
                "contract_value_usd": 1_000.0,
                "obligations": [
                    {"obligation_id": "O1", "recognition_method": "GIFT_CARD_BREAKAGE", "breakage_rate": 1.0}
                ],
            }
        ],
    }
    with pytest.raises(ValueError, match="breakage_rate"):
        run_rev_rec_waterfall(p_rate)

    p_red = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "GC-BAD-RED",
                "billing_period": "2026-12",
                "contract_value_usd": 1_000.0,
                "obligations": [
                    {
                        "obligation_id": "O1",
                        "recognition_method": "GIFT_CARD_BREAKAGE",
                        "breakage_rate_pct": 8.0,
                        "redemptions": [{"period": "2026-12", "amount_usd": -10.0}],
                    }
                ],
            }
        ],
    }
    with pytest.raises(ValueError, match="must be >= 0"):
        run_rev_rec_waterfall(p_red)


def test_validation_invalid_bool_flags_and_inverted_horizon() -> None:
    p_flag = {
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "C-BOOL",
                "billing_period": "2026-12",
                "contract_value_usd": 1_000.0,
                "obligations": [
                    {"obligation_id": "O1", "recognition_method": "MILESTONE", "milestone_completed": "yes"}
                ],
            }
        ],
    }
    with pytest.raises(ValueError, match="must be a boolean"):
        run_rev_rec_waterfall(p_flag)

    with pytest.raises(ValueError, match="horizon_start"):
        run_rev_rec_waterfall({"contracts": [], "horizon_start": "2027-01", "horizon_end": "2026-12"})


# ---------------------------------------------------------------------------
# 12. Pipe-Safe GitHub-Flavored Markdown Renderer
# ---------------------------------------------------------------------------


def test_format_rev_rec_markdown_contains_all_sections_and_golden_values() -> None:
    res = run_rev_rec_waterfall(demo=True)
    md = res["rendered_markdown"]
    assert "## Omni-One ASC 606 Deferred Revenue Waterfall & Contract Recognition:" in md
    assert "### 1. Contract Portfolio & ASC 606 Step 4 SSP Allocation" in md
    assert "### 2. Monthly Deferred Revenue Rollforward Waterfall" in md
    assert "### 3. Balanced CPA ASC 606 Journal Entries" in md
    assert "### 4. CPA Audit Alerts & ASC 606 Disclosures" in md
    assert "### 5. Cryptographic Integrity Anchor (RFC-6962 SHA-256)" in md
    assert "$80,400.00" in md
    assert "$60,400.00" in md
    assert "$20,000.00" in md
    assert "$31,100.00" in md
    assert res["revrec_merkle_root"] in md


def test_format_rev_rec_markdown_escapes_pipes_and_newlines() -> None:
    payload = {
        "shop_name": "Alpha | Beta\nShop",
        "report_period": "2026-12",
        "contracts": [
            {
                "contract_id": "CTR|01",
                "customer_name": "Pipe | Corp\nLLC",
                "billing_period": "2026-12",
                "contract_value_usd": 1_000.0,
                "obligations": [
                    {
                        "obligation_id": "POB|1",
                        "name": "SaaS | Core\nModule",
                        "recognition_method": "RATABLE_MONTHLY",
                        "start_period": "2026-12",
                        "term_months": 4,
                    }
                ],
            }
        ],
    }
    res = run_rev_rec_waterfall(payload)
    md = res["rendered_markdown"]
    assert "Alpha \\| Beta Shop" in md
    assert "Pipe \\| Corp LLC" in md
    assert "SaaS \\| Core Module" in md

    # Every markdown table line in each table must have identical unescaped pipe counts
    table_blocks: list[list[str]] = []
    current: list[str] = []
    for line in md.splitlines():
        if line.startswith("|"):
            current.append(line)
        elif current:
            table_blocks.append(current)
            current = []
    if current:
        table_blocks.append(current)

    assert len(table_blocks) >= 3
    for block in table_blocks:
        counts = [len(re.findall(r"(?<!\\)\|", row)) for row in block]
        assert len(set(counts)) == 1, f"Unbalanced table pipes: {counts} in {block}"


def test_format_rev_rec_markdown_handles_empty_and_partial_dicts() -> None:
    md = format_rev_rec_markdown({})
    assert "## Omni-One ASC 606 Deferred Revenue Waterfall" in md
    assert "_No active contracts" in md


def test_rendered_markdown_matches_format_rev_rec_markdown_call() -> None:
    res = run_rev_rec_waterfall(demo=True)
    assert res["rendered_markdown"] == format_rev_rec_markdown(res)
