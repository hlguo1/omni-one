"""Comprehensive unit tests for B2B Wholesale AR Aging, DSO & CECL Credit Shield (`ar_aging.py`)."""
from __future__ import annotations

import ast
import copy
import math
import random
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

import pytest

from omni_one.packs import ar_aging
from omni_one.packs.ar_aging import (
    ACCOUNT_STATUSES,
    AGING_BUCKETS,
    AR_AGING_SCHEMA_VERSION,
    CECL_RESERVE_RATES_PCT,
    COLLECTION_STAGES,
    EARLY_PAY_2_10_NET_30_APR_PCT,
    REPORT_STATUSES,
    audit_ar_aging,
    make_demo_ar_ledger,
    render_ar_aging_markdown,
    render_ar_aging_terminal,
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


# ---------------------------------------------------------------------------
# 1. Public API, Constants, Pure Stdlib & Hygiene Contract
# ---------------------------------------------------------------------------


def test_public_api_constants_stdlib_only_and_zero_type_ignore() -> None:
    assert AR_AGING_SCHEMA_VERSION == "ar_aging-1.0"
    assert AGING_BUCKETS == (
        "CURRENT",
        "DAYS_1_30",
        "DAYS_31_60",
        "DAYS_61_90",
        "DAYS_OVER_90",
    )
    expected_rates = {
        "CURRENT": Decimal("0.5"),
        "DAYS_1_30": Decimal("2.0"),
        "DAYS_31_60": Decimal("8.0"),
        "DAYS_61_90": Decimal("25.0"),
        "DAYS_OVER_90": Decimal("65.0"),
    }
    assert expected_rates == CECL_RESERVE_RATES_PCT
    for rate in CECL_RESERVE_RATES_PCT.values():
        assert isinstance(rate, Decimal)

    assert set(ACCOUNT_STATUSES) == {
        "CREDIT_HOLD",
        "OVER_LIMIT",
        "PAST_DUE_STOP",
        "WATCH",
        "HEALTHY",
    }
    assert set(REPORT_STATUSES) == {
        "NO_DATA",
        "CREDIT_RISK_ALERT",
        "COLLECTIONS_WATCH",
        "HEALTHY",
    }
    assert set(COLLECTION_STAGES) == {
        "FINAL_DEMAND_HOLD",
        "FIRM_NOTICE",
        "FRIENDLY_REMINDER",
    }
    assert EARLY_PAY_2_10_NET_30_APR_PCT == 36.73

    assert {
        "AR_AGING_SCHEMA_VERSION",
        "AGING_BUCKETS",
        "CECL_RESERVE_RATES_PCT",
        "make_demo_ar_ledger",
        "audit_ar_aging",
        "render_ar_aging_terminal",
        "render_ar_aging_markdown",
    }.issubset(set(ar_aging.__all__))

    src_path = Path(ar_aging.__file__).resolve()
    src_text = src_path.read_text(encoding="utf-8")

    # Zero `# type: ignore` and zero Python 3.11+ `datetime.UTC` / deprecated `utcnow`
    assert "type: ignore" not in src_text
    assert "datetime.UTC" not in src_text
    assert "utcnow" not in src_text

    # Pure Python stdlib only (zero third-party or internal imports)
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
# 2. Demo Ledger Determinism, Structure & Exact Verified Metrics
# ---------------------------------------------------------------------------


def test_demo_ar_ledger_determinism_structure_and_alternate_seed() -> None:
    demo = make_demo_ar_ledger(seed=42, shop="Roast & Craft Wholesale")
    assert demo == make_demo_ar_ledger(seed=42, shop="Roast & Craft Wholesale")
    assert demo == make_demo_ar_ledger(42, "Roast & Craft Wholesale")

    assert demo["shop"] == "Roast & Craft Wholesale"
    assert demo["as_of_date"] == "2026-11-15"
    assert demo["period_credit_sales_usd"] == 48000.0
    assert demo["period_days"] == 30
    assert len(demo["accounts"]) == 6
    assert len(demo["invoices"]) == 10

    expected_account_ids = {
        "ACC-NORTHSTAR",
        "ACC-HARBOR",
        "ACC-SUMMIT",
        "ACC-CEDAR",
        "ACC-METRO",
        "ACC-COASTAL",
    }
    assert {a["account_id"] for a in demo["accounts"]} == expected_account_ids

    required_inv_keys = {
        "invoice_id",
        "account_id",
        "account_name",
        "issue_date",
        "due_date",
        "terms",
        "amount_usd",
        "paid_usd",
        "citation",
    }
    for idx, inv in enumerate(demo["invoices"], start=2):
        assert required_inv_keys.issubset(inv.keys())
        assert inv["citation"] == f"[ar:{idx}]"
        assert inv["amount_usd"] > inv["paid_usd"]

    # Alternate seed is deterministic, distinct, and preserves every scenario
    alt = make_demo_ar_ledger(seed=99, shop="Roast & Craft Wholesale")
    assert alt == make_demo_ar_ledger(seed=99, shop="Roast & Craft Wholesale")
    assert alt != demo
    alt_rep = audit_ar_aging(alt)
    assert alt_rep["ar_conservation_verified"] is True
    assert alt_rep["allowance_conservation_verified"] is True
    assert alt_rep["open_invoice_count"] == 10
    assert all(b["amount_cents"] > 0 for b in alt_rep["buckets"])
    assert {a["status"] for a in alt_rep["accounts"]} == set(ACCOUNT_STATUSES)

    for bad_seed in (True, False, 42.5, "42"):
        with pytest.raises(ValueError):
            make_demo_ar_ledger(seed=bad_seed)  # type: ignore[arg-type]


def test_demo_exact_ar_cecl_dso_and_conservation_metrics() -> None:
    demo = make_demo_ar_ledger(seed=42, shop="Roast & Craft Wholesale")
    report = audit_ar_aging(demo)
    assert report == audit_ar_aging(demo)
    _assert_no_nonfinite_floats(report)

    assert report["schema_version"] == AR_AGING_SCHEMA_VERSION
    assert report["shop"] == "Roast & Craft Wholesale"
    assert report["as_of_date"] == "2026-11-15"
    assert report["status"] == "CREDIT_RISK_ALERT"
    assert report["deterministic"] is True
    assert report["offline"] is True
    assert report["free"] is True

    # Counts
    assert report["account_count"] == 6
    assert report["total_invoice_count"] == 10
    assert report["open_invoice_count"] == 10
    assert report["paid_invoice_count"] == 0
    assert report["past_due_invoice_count"] == 5

    # Exact bucket amounts & CECL allowances
    buckets_by_key = {b["bucket"]: b for b in report["buckets"]}
    assert [b["bucket"] for b in report["buckets"]] == list(AGING_BUCKETS)

    assert buckets_by_key["CURRENT"]["invoice_count"] == 5
    assert buckets_by_key["CURRENT"]["amount_cents"] == 2_935_000
    assert buckets_by_key["CURRENT"]["cecl_allowance_cents"] == 14_675

    assert buckets_by_key["DAYS_1_30"]["invoice_count"] == 2
    assert buckets_by_key["DAYS_1_30"]["amount_cents"] == 880_000
    assert buckets_by_key["DAYS_1_30"]["cecl_allowance_cents"] == 17_600

    assert buckets_by_key["DAYS_31_60"]["invoice_count"] == 1
    assert buckets_by_key["DAYS_31_60"]["amount_cents"] == 425_000
    assert buckets_by_key["DAYS_31_60"]["cecl_allowance_cents"] == 34_000

    assert buckets_by_key["DAYS_61_90"]["invoice_count"] == 1
    assert buckets_by_key["DAYS_61_90"]["amount_cents"] == 480_000
    assert buckets_by_key["DAYS_61_90"]["cecl_allowance_cents"] == 120_000

    assert buckets_by_key["DAYS_OVER_90"]["invoice_count"] == 1
    assert buckets_by_key["DAYS_OVER_90"]["amount_cents"] == 460_000
    assert buckets_by_key["DAYS_OVER_90"]["cecl_allowance_cents"] == 299_000

    # Exact portfolio totals
    assert report["total_open_ar_cents"] == 5_180_000
    assert report["total_open_ar_usd"] == 51800.0
    assert report["current_ar_cents"] == 2_935_000
    assert report["past_due_cents"] == 2_245_000
    assert report["past_due_usd"] == 22450.0
    assert report["past_due_pct"] == 43.34
    assert report["bad_debt_allowance_cents"] == 485_275
    assert report["bad_debt_allowance_usd"] == 4852.75
    assert report["effective_cecl_rate_pct"] == 9.37
    assert report["net_realizable_ar_cents"] == 4_694_725
    assert report["net_realizable_ar_usd"] == 46947.25
    assert report["dso_days"] == 32.4
    assert report["weighted_avg_days_past_due"] == 22.9
    assert report["early_pay_2_10_net_30_apr_pct"] == 36.73

    # Exact conservation proofs (0c drift)
    assert report["ar_conservation_verified"] is True
    assert report["allowance_conservation_verified"] is True
    assert sum(b["amount_cents"] for b in report["buckets"]) == report["total_open_ar_cents"]
    assert sum(a["open_ar_cents"] for a in report["accounts"]) == report["total_open_ar_cents"]
    assert (
        sum(b["cecl_allowance_cents"] for b in report["buckets"])
        == report["bad_debt_allowance_cents"]
    )
    assert (
        report["net_realizable_ar_cents"]
        == report["total_open_ar_cents"] - report["bad_debt_allowance_cents"]
    )

    # Account credit statuses
    accts = {a["account_id"]: a for a in report["accounts"]}
    assert accts["ACC-METRO"]["status"] == "CREDIT_HOLD"
    assert accts["ACC-METRO"]["max_days_past_due"] == 108
    assert accts["ACC-HARBOR"]["status"] == "OVER_LIMIT"
    assert accts["ACC-HARBOR"]["credit_utilization_pct"] == 115.0
    assert accts["ACC-SUMMIT"]["status"] == "PAST_DUE_STOP"
    assert accts["ACC-SUMMIT"]["max_days_past_due"] == 75
    assert accts["ACC-CEDAR"]["status"] == "WATCH"
    assert accts["ACC-CEDAR"]["credit_utilization_pct"] == 83.5
    assert accts["ACC-CEDAR"]["max_days_past_due"] == 45
    assert accts["ACC-NORTHSTAR"]["status"] == "HEALTHY"
    assert accts["ACC-COASTAL"]["status"] == "HEALTHY"

    assert report["credit_hold_count"] == 1
    assert report["over_limit_count"] == 1
    assert report["past_due_stop_count"] == 1
    assert report["watch_count"] == 1
    assert report["healthy_count"] == 2
    assert report["blocked_account_count"] == 3
    assert len(report["credit_holds"]) == 3

    # Collections queue priority order
    queue = report["collections_queue"]
    assert [c["invoice_id"] for c in queue] == [
        "INV-2026-110",
        "INV-2026-109",
        "INV-2026-107",
        "INV-2026-105",
        "INV-2026-108",
    ]
    assert [c["stage"] for c in queue] == [
        "FINAL_DEMAND_HOLD",
        "FIRM_NOTICE",
        "FIRM_NOTICE",
        "FRIENDLY_REMINDER",
        "FRIENDLY_REMINDER",
    ]


# ---------------------------------------------------------------------------
# 3. Exact Aging Bucket Boundaries & CECL ROUND_HALF_UP Precision
# ---------------------------------------------------------------------------


def test_exact_aging_bucket_day_boundaries() -> None:
    as_of = date(2026, 11, 15)
    boundary_specs = [
        ("INV-NEG10", -10, "CURRENT", None),
        ("INV-D0", 0, "CURRENT", None),
        ("INV-D1", 1, "DAYS_1_30", "FRIENDLY_REMINDER"),
        ("INV-D30", 30, "DAYS_1_30", "FRIENDLY_REMINDER"),
        ("INV-D31", 31, "DAYS_31_60", "FIRM_NOTICE"),
        ("INV-D60", 60, "DAYS_31_60", "FIRM_NOTICE"),
        ("INV-D61", 61, "DAYS_61_90", "FIRM_NOTICE"),
        ("INV-D90", 90, "DAYS_61_90", "FIRM_NOTICE"),
        ("INV-D91", 91, "DAYS_OVER_90", "FINAL_DEMAND_HOLD"),
    ]
    invoices = [
        {
            "invoice_id": inv_id,
            "account_id": f"ACC-{idx}",
            "due_date": (as_of - timedelta(days=dpd)).isoformat(),
            "amount_usd": 100.0,
            "paid_usd": 0.0,
            "citation": f"[ar:{idx + 2}]",
        }
        for idx, (inv_id, dpd, _, _) in enumerate(boundary_specs)
    ]

    rep = audit_ar_aging(invoices, as_of_date=as_of.isoformat())
    inv_map = {inv["invoice_id"]: inv for inv in rep["invoices"]}
    queue_map = {c["invoice_id"]: c for c in rep["collections_queue"]}

    for inv_id, dpd, expected_bucket, expected_stage in boundary_specs:
        assert inv_map[inv_id]["days_past_due"] == dpd
        assert inv_map[inv_id]["aging_bucket"] == expected_bucket
        if expected_stage is None:
            assert inv_id not in queue_map
        else:
            assert queue_map[inv_id]["stage"] == expected_stage

    bmap = {b["bucket"]: b for b in rep["buckets"]}
    assert bmap["CURRENT"]["invoice_count"] == 2
    assert bmap["DAYS_1_30"]["invoice_count"] == 2
    assert bmap["DAYS_31_60"]["invoice_count"] == 2
    assert bmap["DAYS_61_90"]["invoice_count"] == 2
    assert bmap["DAYS_OVER_90"]["invoice_count"] == 1
    assert rep["ar_conservation_verified"] is True
    assert rep["allowance_conservation_verified"] is True


def test_exact_cecl_round_half_up_cent_precision() -> None:
    as_of = date(2026, 11, 15)
    # Deliberately choose amounts that land on exact .5 cent boundaries for ROUND_HALF_UP:
    # CURRENT:      100c * 0.5%  = 0.5c  -> 1c (ROUND_HALF_UP; banker's would give 0c!)
    # DAYS_1_30:    375c * 2.0%  = 7.5c  -> 8c
    # DAYS_31_60:   125c * 8.0%  = 10.0c -> 10c
    # DAYS_61_90:     2c * 25.0% = 0.5c  -> 1c (ROUND_HALF_UP; banker's would give 0c!)
    # DAYS_OVER_90:  10c * 65.0% = 6.5c  -> 7c (ROUND_HALF_UP; banker's would give 6c!)
    invoices = [
        {"invoice_id": "I1", "account_id": "A1", "due_date": "2026-11-15", "amount_cents": 100},
        {"invoice_id": "I2", "account_id": "A2", "due_date": "2026-11-05", "amount_cents": 375},
        {"invoice_id": "I3", "account_id": "A3", "due_date": "2026-10-05", "amount_cents": 125},
        {"invoice_id": "I4", "account_id": "A4", "due_date": "2026-09-05", "amount_cents": 2},
        {"invoice_id": "I5", "account_id": "A5", "due_date": "2026-08-01", "amount_cents": 10},
    ]
    rep = audit_ar_aging(invoices, as_of_date=as_of.isoformat())
    bmap = {b["bucket"]: b for b in rep["buckets"]}

    assert bmap["CURRENT"]["cecl_allowance_cents"] == 1
    assert bmap["DAYS_1_30"]["cecl_allowance_cents"] == 8
    assert bmap["DAYS_31_60"]["cecl_allowance_cents"] == 10
    assert bmap["DAYS_61_90"]["cecl_allowance_cents"] == 1
    assert bmap["DAYS_OVER_90"]["cecl_allowance_cents"] == 7

    assert rep["total_open_ar_cents"] == 612
    assert rep["bad_debt_allowance_cents"] == 27
    assert rep["net_realizable_ar_cents"] == 585
    assert rep["allowance_conservation_verified"] is True


# ---------------------------------------------------------------------------
# 4. DSO, Early-Pay Benchmark & Zero-Denominator Safety
# ---------------------------------------------------------------------------


def test_dso_calculation_rounding_and_zero_sales_none_safety() -> None:
    # Exact 1dp ROUND_HALF_UP: (10_000c * 30) / 8_000c = 37.5 -> 37.5
    # (10_000c * 30) / 16_000c = 18.75 -> 18.8 (HALF_UP!)
    inv = [{"invoice_id": "I1", "account_id": "A1", "due_date": "2026-11-30", "amount_usd": 100.0}]

    rep_half = audit_ar_aging(
        inv, as_of_date="2026-11-15", period_credit_sales_usd=160.0, period_days=30
    )
    assert rep_half["dso_days"] == 18.8

    # Quarterly period_days=90 from dict, overridden by kwarg
    rep_dict_days = audit_ar_aging(
        {
            "as_of_date": "2026-11-15",
            "period_credit_sales_usd": 300.0,
            "period_days": 90,
            "invoices": inv,
        }
    )
    assert rep_dict_days["period_days"] == 90
    assert rep_dict_days["dso_days"] == 30.0

    rep_override_days = audit_ar_aging(
        {
            "as_of_date": "2026-11-15",
            "period_credit_sales_usd": 300.0,
            "period_days": 90,
            "invoices": inv,
        },
        period_days=60,
    )
    assert rep_override_days["period_days"] == 60
    assert rep_override_days["dso_days"] == 20.0

    # Zero credit sales -> dso_days MUST be None (never NaN/Inf/ZeroDivisionError)
    rep_zero_sales = audit_ar_aging(inv, as_of_date="2026-11-15", period_credit_sales_usd=0.0)
    assert rep_zero_sales["dso_days"] is None
    _assert_no_nonfinite_floats(rep_zero_sales)

    # Zero open AR with positive credit sales -> dso_days == 0.0
    paid_inv = [
        {
            "invoice_id": "I1",
            "account_id": "A1",
            "due_date": "2026-11-30",
            "amount_usd": 100.0,
            "paid_usd": 100.0,
        }
    ]
    rep_zero_ar = audit_ar_aging(paid_inv, as_of_date="2026-11-15", period_credit_sales_usd=500.0)
    assert rep_zero_ar["dso_days"] == 0.0


def test_early_pay_2_10_net_30_apr_benchmark_exact() -> None:
    expected = float(
        ((Decimal("2") / Decimal("98")) * (Decimal("360") / Decimal("20")) * Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    )
    assert expected == 36.73
    rep = audit_ar_aging(make_demo_ar_ledger())
    assert rep["early_pay_2_10_net_30_apr_pct"] == 36.73
    assert "2/10 NET 30" in rep["wholesale_terms_benchmark_note"]
    assert "36.73%" in rep["wholesale_terms_benchmark_note"]


# ---------------------------------------------------------------------------
# 5. Credit Shield Enforcement: OVER_LIMIT, WATCH, PAST_DUE_STOP, CREDIT_HOLD
# ---------------------------------------------------------------------------


def test_credit_limit_enforcement_over_limit_exact_boundary() -> None:
    # Exactly 100.00% of limit -> WATCH (not OVER_LIMIT)
    at_limit = {
        "as_of_date": "2026-11-15",
        "accounts": [{"account_id": "A1", "account_name": "Alpha", "credit_limit_usd": 1000.0}],
        "invoices": [
            {"invoice_id": "I1", "account_id": "A1", "due_date": "2026-11-30", "amount_usd": 1000.0}
        ],
    }
    rep_at = audit_ar_aging(at_limit)
    assert rep_at["accounts"][0]["status"] == "WATCH"
    assert rep_at["accounts"][0]["credit_utilization_pct"] == 100.0
    assert rep_at["accounts"][0]["credit_shield_hold"] is False
    assert rep_at["accounts"][0]["over_limit_cents"] == 0
    assert rep_at["status"] == "COLLECTIONS_WATCH"

    # 1 cent over limit -> OVER_LIMIT
    over_1c = {
        "as_of_date": "2026-11-15",
        "accounts": [{"account_id": "A1", "account_name": "Alpha", "credit_limit_usd": 1000.0}],
        "invoices": [
            {"invoice_id": "I1", "account_id": "A1", "due_date": "2026-11-30", "amount_usd": 1000.01}
        ],
    }
    rep_over = audit_ar_aging(over_1c)
    acct = rep_over["accounts"][0]
    assert acct["status"] == "OVER_LIMIT"
    assert acct["credit_shield_hold"] is True
    assert acct["over_limit_cents"] == 1
    assert acct["available_credit_cents"] == -1
    assert rep_over["over_limit_count"] == 1
    assert rep_over["blocked_account_count"] == 1
    assert rep_over["status"] == "CREDIT_RISK_ALERT"


def test_credit_shield_watch_80_pct_utilization_exact_boundary() -> None:
    below_80 = {
        "as_of_date": "2026-11-15",
        "accounts": [{"account_id": "A1", "credit_limit_usd": 1000.0}],
        "invoices": [
            {"invoice_id": "I1", "account_id": "A1", "due_date": "2026-11-30", "amount_usd": 799.99}
        ],
    }
    rep_below = audit_ar_aging(below_80)
    assert rep_below["accounts"][0]["status"] == "HEALTHY"
    assert rep_below["status"] == "HEALTHY"

    at_80 = {
        "as_of_date": "2026-11-15",
        "accounts": [{"account_id": "A1", "credit_limit_usd": 1000.0}],
        "invoices": [
            {"invoice_id": "I1", "account_id": "A1", "due_date": "2026-11-30", "amount_usd": 800.0}
        ],
    }
    rep_at = audit_ar_aging(at_80)
    assert rep_at["accounts"][0]["status"] == "WATCH"
    assert rep_at["accounts"][0]["credit_utilization_pct"] == 80.0
    assert rep_at["watch_count"] == 1
    assert rep_at["status"] == "COLLECTIONS_WATCH"


def test_credit_shield_past_due_stop_61_90_days() -> None:
    as_of = date(2026, 11, 15)
    for dpd, expected_status in [(60, "WATCH"), (61, "PAST_DUE_STOP"), (90, "PAST_DUE_STOP")]:
        ledger = {
            "as_of_date": as_of.isoformat(),
            "accounts": [{"account_id": "A1", "credit_limit_usd": 5000.0}],
            "invoices": [
                {
                    "invoice_id": "I1",
                    "account_id": "A1",
                    "due_date": (as_of - timedelta(days=dpd)).isoformat(),
                    "amount_usd": 1000.0,
                }
            ],
        }
        rep = audit_ar_aging(ledger)
        assert rep["accounts"][0]["status"] == expected_status
        if expected_status == "PAST_DUE_STOP":
            assert rep["accounts"][0]["credit_shield_hold"] is True
            assert rep["past_due_stop_count"] == 1
            assert rep["status"] == "CREDIT_RISK_ALERT"
        else:
            assert rep["accounts"][0]["credit_shield_hold"] is False
            assert rep["status"] == "COLLECTIONS_WATCH"


def test_credit_shield_credit_hold_triggers_90_plus_combo_and_manual() -> None:
    as_of = date(2026, 11, 15)

    # 1. >90d past due (91d) -> CREDIT_HOLD even well under limit
    rep_91 = audit_ar_aging(
        {
            "as_of_date": as_of.isoformat(),
            "accounts": [{"account_id": "A1", "credit_limit_usd": 50000.0}],
            "invoices": [
                {
                    "invoice_id": "I1",
                    "account_id": "A1",
                    "due_date": (as_of - timedelta(days=91)).isoformat(),
                    "amount_usd": 500.0,
                }
            ],
        }
    )
    assert rep_91["accounts"][0]["status"] == "CREDIT_HOLD"
    assert rep_91["credit_hold_count"] == 1

    # 2. OVER_LIMIT + 61..90d past due escalates directly to CREDIT_HOLD
    rep_combo = audit_ar_aging(
        {
            "as_of_date": as_of.isoformat(),
            "accounts": [{"account_id": "A1", "credit_limit_usd": 1000.0}],
            "invoices": [
                {
                    "invoice_id": "I1",
                    "account_id": "A1",
                    "due_date": (as_of - timedelta(days=70)).isoformat(),
                    "amount_usd": 1200.0,
                }
            ],
        }
    )
    assert rep_combo["accounts"][0]["status"] == "CREDIT_HOLD"
    assert rep_combo["credit_hold_count"] == 1

    # 3. Manual credit_hold=True overrides even when all invoices are current
    rep_manual = audit_ar_aging(
        {
            "as_of_date": as_of.isoformat(),
            "accounts": [{"account_id": "A1", "credit_limit_usd": 10000.0, "credit_hold": True}],
            "invoices": [
                {
                    "invoice_id": "I1",
                    "account_id": "A1",
                    "due_date": "2026-12-01",
                    "amount_usd": 200.0,
                }
            ],
        }
    )
    assert rep_manual["accounts"][0]["status"] == "CREDIT_HOLD"
    assert rep_manual["accounts"][0]["manual_credit_hold"] is True
    assert rep_manual["status"] == "CREDIT_RISK_ALERT"


# ---------------------------------------------------------------------------
# 6. Collections Queue Ordering, Paid Invoices, Flat List & Empty Ledger
# ---------------------------------------------------------------------------


def test_collections_queue_sorting_stages_and_tiebreakers() -> None:
    invoices = [
        # Same 45d past due, smaller balance -> must rank AFTER larger balance
        {"invoice_id": "INV-B", "account_id": "A1", "due_date": "2026-10-01", "amount_usd": 1000.0, "citation": "[ar:2]"},
        # Same 45d past due, larger balance -> must rank BEFORE smaller balance
        {"invoice_id": "INV-A", "account_id": "A2", "due_date": "2026-10-01", "amount_usd": 3500.0, "citation": "[ar:3]"},
        # 120d past due -> #1 FINAL_DEMAND_HOLD
        {"invoice_id": "INV-OLD", "account_id": "A3", "due_date": "2026-07-18", "amount_usd": 400.0, "citation": "[ar:4]"},
        # 10d past due -> last FRIENDLY_REMINDER
        {"invoice_id": "INV-NEW", "account_id": "A4", "due_date": "2026-11-05", "amount_usd": 9000.0, "citation": "[ar:5]"},
        # Current -> excluded from collections queue
        {"invoice_id": "INV-CUR", "account_id": "A5", "due_date": "2026-11-25", "amount_usd": 5000.0, "citation": "[ar:6]"},
    ]
    rep = audit_ar_aging(invoices, as_of_date="2026-11-15")
    q = rep["collections_queue"]
    assert [c["invoice_id"] for c in q] == ["INV-OLD", "INV-A", "INV-B", "INV-NEW"]
    assert [c["priority"] for c in q] == [1, 2, 3, 4]
    assert [c["stage"] for c in q] == [
        "FINAL_DEMAND_HOLD",
        "FIRM_NOTICE",
        "FIRM_NOTICE",
        "FRIENDLY_REMINDER",
    ]
    assert [c["citation"] for c in q] == ["[ar:4]", "[ar:3]", "[ar:2]", "[ar:5]"]
    assert all(isinstance(c["draft_action"], str) and c["draft_action"] for c in q)
    assert sum(c["open_cents"] for c in q) == rep["past_due_cents"]


def test_fully_paid_and_overpaid_invoices_excluded_cleanly() -> None:
    invoices = [
        # Partially paid: $1,000 - $350 = $650 open
        {"invoice_id": "I-PART", "account_id": "A1", "due_date": "2026-11-30", "amount_usd": 1000.0, "paid_usd": 350.0},
        # Fully paid (even though due date is >90d ago -> must NOT trigger hold or collections!)
        {"invoice_id": "I-FULL", "account_id": "A1", "due_date": "2026-06-01", "amount_usd": 5000.0, "paid_usd": 5000.0},
        # Overpaid: clamped cleanly to 0 open cents
        {"invoice_id": "I-OVER", "account_id": "A2", "due_date": "2026-05-01", "amount_usd": 400.0, "paid_usd": 450.0},
    ]
    rep = audit_ar_aging(invoices, as_of_date="2026-11-15")
    assert rep["total_invoice_count"] == 3
    assert rep["open_invoice_count"] == 1
    assert rep["paid_invoice_count"] == 2
    assert rep["total_open_ar_cents"] == 65_000
    assert rep["past_due_cents"] == 0
    assert rep["collections_queue"] == []
    assert rep["status"] == "HEALTHY"
    assert rep["ar_conservation_verified"] is True

    # All invoices paid -> HEALTHY (not NO_DATA) with $0 AR
    all_paid = [
        {"invoice_id": "I-1", "account_id": "A1", "due_date": "2026-08-01", "amount_usd": 1500.0, "paid_usd": 1500.0}
    ]
    rep_all_paid = audit_ar_aging(all_paid, as_of_date="2026-11-15")
    assert rep_all_paid["status"] == "HEALTHY"
    assert rep_all_paid["open_invoice_count"] == 0
    assert rep_all_paid["paid_invoice_count"] == 1
    assert rep_all_paid["total_open_ar_cents"] == 0
    assert rep_all_paid["bad_debt_allowance_cents"] == 0
    assert rep_all_paid["net_realizable_ar_cents"] == 0
    assert rep_all_paid["ar_conservation_verified"] is True
    assert rep_all_paid["allowance_conservation_verified"] is True


def test_flat_list_vs_dict_input_equivalence() -> None:
    demo = make_demo_ar_ledger(seed=42, shop="Demo B2B")
    rep_dict = audit_ar_aging(demo)
    rep_list = audit_ar_aging(
        demo["invoices"],
        as_of_date=demo["as_of_date"],
        period_credit_sales_usd=demo["period_credit_sales_usd"],
        period_days=demo["period_days"],
        shop=demo["shop"],
    )

    assert rep_list["total_open_ar_cents"] == rep_dict["total_open_ar_cents"]
    assert rep_list["past_due_cents"] == rep_dict["past_due_cents"]
    assert rep_list["bad_debt_allowance_cents"] == rep_dict["bad_debt_allowance_cents"]
    assert rep_list["net_realizable_ar_cents"] == rep_dict["net_realizable_ar_cents"]
    assert rep_list["dso_days"] == rep_dict["dso_days"]
    assert rep_list["weighted_avg_days_past_due"] == rep_dict["weighted_avg_days_past_due"]
    assert rep_list["buckets"] == rep_dict["buckets"]
    assert len(rep_list["collections_queue"]) == len(rep_dict["collections_queue"])
    # Without credit limits on flat list, utilization is cleanly None (never crashes or divides by 0)
    assert all(a["credit_utilization_pct"] is None for a in rep_list["accounts"])
    assert rep_list["ar_conservation_verified"] is True
    assert rep_list["allowance_conservation_verified"] is True

    # Flat list WITH inline credit_limit_usd on invoices reproduces exact credit limit statuses
    limits = {a["account_id"]: a["credit_limit_usd"] for a in demo["accounts"]}
    enriched_flat = [{**inv, "credit_limit_usd": limits[inv["account_id"]]} for inv in demo["invoices"]]
    rep_flat_limits = audit_ar_aging(
        enriched_flat,
        as_of_date=demo["as_of_date"],
        period_credit_sales_usd=demo["period_credit_sales_usd"],
    )
    assert {a["account_id"]: a["status"] for a in rep_flat_limits["accounts"]} == {
        a["account_id"]: a["status"] for a in rep_dict["accounts"]
    }


def test_empty_ledger_no_data_variants() -> None:
    for payload in (
        [],
        {},
        {"accounts": [], "invoices": []},
        {"as_of_date": "2026-11-15", "accounts": [{"account_id": "A1", "credit_limit_usd": 5000.0}], "invoices": []},
    ):
        rep = audit_ar_aging(payload, as_of_date="2026-11-15")
        assert rep["status"] == "NO_DATA"
        assert rep["total_open_ar_cents"] == 0
        assert rep["bad_debt_allowance_cents"] == 0
        assert rep["net_realizable_ar_cents"] == 0
        assert rep["past_due_cents"] == 0
        assert rep["past_due_pct"] == 0.0
        assert rep["weighted_avg_days_past_due"] == 0.0
        assert rep["dso_days"] is None
        assert len(rep["buckets"]) == 5
        assert all(b["amount_cents"] == 0 and b["cecl_allowance_cents"] == 0 for b in rep["buckets"])
        assert rep["collections_queue"] == []
        assert rep["ar_conservation_verified"] is True
        assert rep["allowance_conservation_verified"] is True
        _assert_no_nonfinite_floats(rep)


def test_healthy_and_collections_watch_portfolio_statuses() -> None:
    healthy = audit_ar_aging(
        {
            "as_of_date": "2026-11-15",
            "accounts": [{"account_id": "A1", "credit_limit_usd": 10000.0}],
            "invoices": [
                {"invoice_id": "I1", "account_id": "A1", "due_date": "2026-11-30", "amount_usd": 2000.0}
            ],
        }
    )
    assert healthy["status"] == "HEALTHY"
    assert healthy["past_due_cents"] == 0
    assert healthy["weighted_avg_days_past_due"] == 0.0
    assert healthy["bad_debt_allowance_cents"] == 1_000  # 0.5% of $2,000 = $10.00
    assert healthy["net_realizable_ar_cents"] == 199_000

    watch = audit_ar_aging(
        {
            "as_of_date": "2026-11-15",
            "accounts": [{"account_id": "A1", "credit_limit_usd": 10000.0}],
            "invoices": [
                {"invoice_id": "I1", "account_id": "A1", "due_date": "2026-11-05", "amount_usd": 2000.0}
            ],
        }
    )
    assert watch["status"] == "COLLECTIONS_WATCH"
    assert watch["blocked_account_count"] == 0
    assert len(watch["collections_queue"]) == 1


def test_due_date_derivation_cents_keys_and_utc_default() -> None:
    # Derive due_date from issue_date + NET60
    rep = audit_ar_aging(
        [
            {
                "invoice_id": "I-DERIVED",
                "account_id": "A1",
                "issue_date": "2026-09-01",
                "terms": "NET60",
                "amount_cents": 250_000,
                "paid_cents": 50_000,
            }
        ],
        as_of_date="2026-11-15",
    )
    # 2026-09-01 + 60d = 2026-10-31 -> 15d past due on 2026-11-15
    assert rep["invoices"][0]["due_date"] == "2026-10-31"
    assert rep["invoices"][0]["days_past_due"] == 15
    assert rep["total_open_ar_cents"] == 200_000

    # String dollar inputs with commas/$
    rep_str = audit_ar_aging(
        [{"invoice_id": "I-STR", "account_id": "A1", "due_date": "2026-11-30", "amount_usd": "$1,250.50", "paid_usd": "$50.25"}],
        as_of_date="2026-11-15",
    )
    assert rep_str["total_open_ar_cents"] == 120_025

    # Default as_of_date uses UTC today
    today_utc = datetime.now(timezone.utc).date().isoformat()
    rep_default = audit_ar_aging([])
    assert rep_default["as_of_date"] == today_utc

    # Shop precedence: explicit shop overrides dict shop; default inherits dict shop
    demo = make_demo_ar_ledger(shop="Dict Brand")
    assert audit_ar_aging(demo)["shop"] == "Dict Brand"
    assert audit_ar_aging(demo, shop="Override Brand")["shop"] == "Override Brand"


# ---------------------------------------------------------------------------
# 7. 50-Trial Randomized Conservation & Invariant Fuzz Test
# ---------------------------------------------------------------------------


def test_randomized_conservation_fuzz_50_trials() -> None:
    base_date = date(2026, 11, 15)
    for trial in range(50):
        rng = random.Random(10_000 + trial)
        n_accounts = rng.randint(1, 10)
        accounts = [
            {
                "account_id": f"ACC-{i:02d}",
                "account_name": f"Wholesale Buyer {i}",
                "credit_limit_usd": (
                    0.0 if rng.random() < 0.2 else round(rng.uniform(500.0, 25000.0), 2)
                ),
                "terms": rng.choice(["NET30", "NET60", "NET45"]),
                "credit_hold": rng.random() < 0.1,
            }
            for i in range(n_accounts)
        ]

        n_invoices = rng.randint(0, 25)
        invoices: list[dict[str, Any]] = []
        for j in range(n_invoices):
            acct = rng.choice(accounts)
            dpd = rng.randint(-60, 180)
            due_dt = base_date - timedelta(days=dpd)
            amt_c = rng.randint(0, 1_500_000)
            roll = rng.random()
            if roll < 0.15:
                paid_c = amt_c  # fully paid
            elif roll < 0.22:
                paid_c = amt_c + rng.randint(1, 50_000)  # overpaid
            elif roll < 0.50:
                paid_c = rng.randint(0, amt_c)  # partially paid
            else:
                paid_c = 0
            invoices.append(
                {
                    "invoice_id": f"INV-{trial}-{j:03d}",
                    "account_id": acct["account_id"],
                    "account_name": acct["account_name"],
                    "due_date": due_dt.isoformat(),
                    "terms": acct["terms"],
                    "amount_cents": amt_c,
                    "paid_cents": paid_c,
                    "citation": f"[ar:{j + 2}]",
                }
            )

        period_sales = 0.0 if rng.random() < 0.2 else round(rng.uniform(1000.0, 200000.0), 2)
        period_days = rng.choice([15, 30, 60, 90])

        rep = audit_ar_aging(
            {
                "shop": f"Fuzz Shop {trial}",
                "as_of_date": base_date.isoformat(),
                "period_credit_sales_usd": period_sales,
                "period_days": period_days,
                "accounts": accounts,
                "invoices": invoices,
            }
        )

        # Strict 0c conservation invariants
        assert rep["ar_conservation_verified"] is True
        assert rep["allowance_conservation_verified"] is True
        assert sum(b["amount_cents"] for b in rep["buckets"]) == rep["total_open_ar_cents"]
        assert sum(a["open_ar_cents"] for a in rep["accounts"]) == rep["total_open_ar_cents"]
        assert (
            sum(b["cecl_allowance_cents"] for b in rep["buckets"])
            == rep["bad_debt_allowance_cents"]
        )
        assert (
            rep["net_realizable_ar_cents"]
            == rep["total_open_ar_cents"] - rep["bad_debt_allowance_cents"]
        )
        assert sum(c["open_cents"] for c in rep["collections_queue"]) == rep["past_due_cents"]
        assert rep["open_invoice_count"] + rep["paid_invoice_count"] == rep["total_invoice_count"]
        assert 0 <= rep["bad_debt_allowance_cents"] <= rep["total_open_ar_cents"]
        assert rep["status"] in REPORT_STATUSES
        assert all(a["status"] in ACCOUNT_STATUSES for a in rep["accounts"])
        assert all(c["stage"] in COLLECTION_STAGES for c in rep["collections_queue"])

        # DSO safety & weighted avg DPD bounds
        if period_sales == 0.0:
            assert rep["dso_days"] is None
        else:
            assert rep["dso_days"] is not None and rep["dso_days"] >= 0.0
        max_dpd = max((a["max_days_past_due"] for a in rep["accounts"]), default=0)
        assert 0.0 <= rep["weighted_avg_days_past_due"] <= float(max_dpd) + 0.1
        _assert_no_nonfinite_floats(rep)


# ---------------------------------------------------------------------------
# 8. Non-Mutation & Strict Validation Rejection Tests
# ---------------------------------------------------------------------------


def test_non_mutation_of_caller_inputs_and_report() -> None:
    demo = make_demo_ar_ledger(seed=42, shop="Immutability Co")
    demo_snapshot = copy.deepcopy(demo)

    report = audit_ar_aging(demo)
    assert demo == demo_snapshot

    flat = copy.deepcopy(demo["invoices"])
    flat_snapshot = copy.deepcopy(flat)
    _ = audit_ar_aging(flat, as_of_date="2026-11-15", period_credit_sales_usd=48000.0)
    assert flat == flat_snapshot

    report_snapshot = copy.deepcopy(report)
    _ = render_ar_aging_terminal(report)
    _ = render_ar_aging_markdown(report)
    assert report == report_snapshot


@pytest.mark.parametrize(
    "bad_value",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
        "NaN",
        "Infinity",
        "-Infinity",
        Decimal("NaN"),
        Decimal("Infinity"),
        True,
        False,
        -1.0,
        -0.01,
        "not-a-number",
    ],
)
def test_rejects_nan_inf_bool_and_negative_numeric_inputs(bad_value: Any) -> None:
    # Bad amount_usd
    with pytest.raises(ValueError):
        audit_ar_aging(
            [{"invoice_id": "I1", "account_id": "A1", "due_date": "2026-11-30", "amount_usd": bad_value}],
            as_of_date="2026-11-15",
        )
    # Bad paid_usd
    with pytest.raises(ValueError):
        audit_ar_aging(
            [
                {
                    "invoice_id": "I1",
                    "account_id": "A1",
                    "due_date": "2026-11-30",
                    "amount_usd": 100.0,
                    "paid_usd": bad_value,
                }
            ],
            as_of_date="2026-11-15",
        )
    # Bad credit_limit_usd
    with pytest.raises(ValueError):
        audit_ar_aging(
            {
                "as_of_date": "2026-11-15",
                "accounts": [{"account_id": "A1", "credit_limit_usd": bad_value}],
                "invoices": [],
            }
        )
    # Bad period_credit_sales_usd
    with pytest.raises(ValueError):
        audit_ar_aging([], as_of_date="2026-11-15", period_credit_sales_usd=bad_value)


@pytest.mark.parametrize("bad_days", [0, -1, -30, 30.5, True, False, float("nan"), float("inf"), "abc"])
def test_rejects_invalid_period_days(bad_days: Any) -> None:
    with pytest.raises(ValueError):
        audit_ar_aging([], as_of_date="2026-11-15", period_days=bad_days)
    with pytest.raises(ValueError):
        audit_ar_aging({"period_days": bad_days, "invoices": []}, as_of_date="2026-11-15")


@pytest.mark.parametrize(
    "bad_date",
    ["bad-date", "2026-02-30", "2026-02-29", "2026-13-01", "11/15/2026", "", "   ", 20261115, True],
)
def test_rejects_bad_dates(bad_date: Any) -> None:
    with pytest.raises(ValueError):
        audit_ar_aging([], as_of_date=bad_date)
    with pytest.raises(ValueError):
        audit_ar_aging(
            [{"invoice_id": "I1", "account_id": "A1", "due_date": bad_date, "amount_usd": 100.0}],
            as_of_date="2026-11-15",
        )
    if bad_date not in ("", "   "):
        with pytest.raises(ValueError):
            audit_ar_aging(
                [
                    {
                        "invoice_id": "I1",
                        "account_id": "A1",
                        "issue_date": bad_date,
                        "due_date": "2026-11-30",
                        "amount_usd": 100.0,
                    }
                ],
                as_of_date="2026-11-15",
            )


def test_rejects_malformed_containers_and_duplicate_accounts() -> None:
    for bad_root in (None, 123, "bad", True):
        with pytest.raises(ValueError):
            audit_ar_aging(bad_root)  # type: ignore[arg-type]

    with pytest.raises(ValueError):
        audit_ar_aging({"invoices": "not-a-list"})
    with pytest.raises(ValueError):
        audit_ar_aging({"accounts": "not-a-list", "invoices": []})
    with pytest.raises(ValueError):
        audit_ar_aging(["not-a-dict"])  # type: ignore[list-item]
    with pytest.raises(ValueError):
        audit_ar_aging({"accounts": ["not-a-dict"], "invoices": []})
    with pytest.raises(ValueError):
        audit_ar_aging(
            {
                "accounts": [{"account_id": "ACC-1"}, {"account_id": "acc-1"}],
                "invoices": [],
            }
        )
    with pytest.raises(ValueError):
        audit_ar_aging(
            {
                "accounts": [{"account_id": "ACC-1", "credit_hold": "yes"}],
                "invoices": [],
            }
        )
    # Missing both due_date and issue_date
    with pytest.raises(ValueError):
        audit_ar_aging([{"invoice_id": "I1", "account_id": "A1", "amount_usd": 100.0}], as_of_date="2026-11-15")
    # Missing amount
    with pytest.raises(ValueError):
        audit_ar_aging([{"invoice_id": "I1", "account_id": "A1", "due_date": "2026-11-30"}], as_of_date="2026-11-15")
    # Fractional cents rejected
    with pytest.raises(ValueError):
        audit_ar_aging(
            [{"invoice_id": "I1", "account_id": "A1", "due_date": "2026-11-30", "amount_cents": 100.5}],
            as_of_date="2026-11-15",
        )


# ---------------------------------------------------------------------------
# 9. Terminal & Markdown Renderers + Single-Line & Pipe Sanitization
# ---------------------------------------------------------------------------


def test_render_ar_aging_terminal_content_and_edge_cases() -> None:
    rep = audit_ar_aging(make_demo_ar_ledger(seed=42, shop="Roast & Craft Wholesale"))
    term = render_ar_aging_terminal(rep)

    assert "OMNI-ONE B2B WHOLESALE AR AGING, DSO & CECL CREDIT SHIELD" in term
    assert "Roast & Craft Wholesale" in term
    assert "CREDIT_RISK_ALERT" in term
    assert "2026-11-15" in term
    assert "$51,800.00" in term
    assert "$22,450.00" in term
    assert "$4,852.75" in term
    assert "$46,947.25" in term
    assert "32.4d" in term
    assert "36.73% APR" in term
    assert "VERIFIED (0c drift)" in term

    for bucket in AGING_BUCKETS:
        assert bucket in term
    for acct_id in ("ACC-NORTHSTAR", "ACC-HARBOR", "ACC-SUMMIT", "ACC-CEDAR", "ACC-METRO", "ACC-COASTAL"):
        assert acct_id in term
    assert "FINAL_DEMAND_HOLD" in term
    assert "FIRM_NOTICE" in term
    assert "FRIENDLY_REMINDER" in term
    assert "[ar:11]" in term
    assert "SHIELD ACTION:" in term

    # NO_DATA rendering
    empty_term = render_ar_aging_terminal(audit_ar_aging([], as_of_date="2026-11-15"))
    assert "NO_DATA" in empty_term
    assert "DSO: N/A" in empty_term
    assert "No wholesale AR invoices provided." in empty_term

    # Defensive rendering on minimal/partial dict
    minimal_term = render_ar_aging_terminal({})
    assert "NO_DATA" in minimal_term


def test_render_ar_aging_markdown_tables_and_pipe_sanitization() -> None:
    ledger = {
        "shop": "Pipe | Brand\nWholesale",
        "as_of_date": "2026-11-15",
        "period_credit_sales_usd": 10000.0,
        "accounts": [
            {
                "account_id": "ACC|1",
                "account_name": "North | Star\r\nGoods",
                "credit_limit_usd": 5000.0,
            }
        ],
        "invoices": [
            {
                "invoice_id": "INV|101",
                "account_id": "ACC|1",
                "account_name": "North | Star\r\nGoods",
                "due_date": "2026-08-01",
                "amount_usd": 2000.0,
                "paid_usd": 0.0,
                "citation": "[ar:2|raw]\n",
            }
        ],
    }
    rep = audit_ar_aging(ledger)

    # Report fields themselves are sanitized to single lines
    assert "\n" not in rep["shop"]
    assert "\r" not in rep["shop"]
    assert "\n" not in rep["summary"]
    assert "\r" not in rep["summary"]
    assert "\n" not in rep["accounts"][0]["account_name"]
    assert "\n" not in rep["collections_queue"][0]["citation"]

    md = render_ar_aging_markdown(rep)
    assert "## Omni-One B2B Wholesale AR Aging, DSO & CECL Credit Shield: Pipe \\| Brand Wholesale" in md
    assert "### 1. GAAP Aging Buckets & ASC 326 CECL Allowance" in md
    assert "### 2. Wholesale Account Credit Shield" in md
    assert "### 3. Prioritized Collections Queue" in md
    assert "North \\| Star Goods" in md
    assert "`INV\\|101`" in md
    assert "`[ar:2\\|raw]`" in md
    assert "36.73% APR" in md

    # Verify demo Markdown renders cleanly and includes all key figures
    demo_md = render_ar_aging_markdown(audit_ar_aging(make_demo_ar_ledger()))
    assert "$51,800.00" in demo_md
    assert "$4,852.75" in demo_md
    assert "$46,947.25" in demo_md
    assert "`FINAL_DEMAND_HOLD`" in demo_md
    assert "`OVER_LIMIT`" in demo_md

    # NO_DATA and HEALTHY Markdown variants
    empty_md = render_ar_aging_markdown(audit_ar_aging([], as_of_date="2026-11-15"))
    assert "_No wholesale AR invoices provided._" in empty_md

    healthy_md = render_ar_aging_markdown(
        audit_ar_aging(
            [{"invoice_id": "I1", "account_id": "A1", "due_date": "2026-11-30", "amount_usd": 500.0}],
            as_of_date="2026-11-15",
        )
    )
    assert "_No past-due invoices — all open receivables are current._" in healthy_md


# ---------------------------------------------------------------------------
# 10. Additional Account Aggregation & Terms Derivation Edge Cases
# ---------------------------------------------------------------------------


def test_zero_invoice_accounts_and_case_insensitive_account_matching() -> None:
    ledger = {
        "as_of_date": "2026-11-15",
        "accounts": [
            {"account_id": "ACC-NORTHSTAR", "account_name": "Northstar Mercantile", "credit_limit_usd": 10000.0},
            {"account_id": "ACC-IDLE", "account_name": "Idle Wholesale", "credit_limit_usd": 5000.0},
        ],
        "invoices": [
            # Lowercase account_id must merge cleanly into ACC-NORTHSTAR
            {
                "invoice_id": "INV-CASE-1",
                "account_id": "acc-northstar",
                "due_date": "2026-11-30",
                "amount_usd": 2500.0,
            }
        ],
    }
    rep = audit_ar_aging(ledger)
    assert rep["account_count"] == 2
    accts = {a["account_id"]: a for a in rep["accounts"]}
    assert accts["ACC-NORTHSTAR"]["open_ar_cents"] == 250_000
    assert accts["ACC-NORTHSTAR"]["credit_utilization_pct"] == 25.0
    assert accts["ACC-IDLE"]["open_ar_cents"] == 0
    assert accts["ACC-IDLE"]["credit_utilization_pct"] == 0.0
    assert accts["ACC-IDLE"]["status"] == "HEALTHY"
    assert rep["ar_conservation_verified"] is True


def test_multi_invoice_same_account_aggregation_and_bucket_rollup() -> None:
    ledger = {
        "as_of_date": "2026-11-15",
        "accounts": [{"account_id": "ACC-MULTI", "credit_limit_usd": 20000.0}],
        "invoices": [
            {"invoice_id": "I1", "account_id": "ACC-MULTI", "due_date": "2026-12-01", "amount_usd": 1000.0},
            {"invoice_id": "I2", "account_id": "ACC-MULTI", "due_date": "2026-11-05", "amount_usd": 2000.0},
            {"invoice_id": "I3", "account_id": "ACC-MULTI", "due_date": "2026-10-01", "amount_usd": 3000.0},
            {"invoice_id": "I4", "account_id": "ACC-MULTI", "due_date": "2026-09-01", "amount_usd": 4000.0},
        ],
    }
    rep = audit_ar_aging(ledger)
    acct = rep["accounts"][0]
    assert acct["open_invoice_count"] == 4
    assert acct["open_ar_cents"] == 1_000_000
    assert acct["current_ar_cents"] == 100_000
    assert acct["past_due_cents"] == 900_000
    assert acct["max_days_past_due"] == 75
    assert acct["status"] == "PAST_DUE_STOP"
    assert acct["aging_buckets_cents"] == {
        "CURRENT": 100_000,
        "DAYS_1_30": 200_000,
        "DAYS_31_60": 300_000,
        "DAYS_61_90": 400_000,
        "DAYS_OVER_90": 0,
    }
    assert sum(acct["aging_buckets_cents"].values()) == acct["open_ar_cents"]
    assert rep["ar_conservation_verified"] is True
    assert rep["allowance_conservation_verified"] is True


def test_due_on_receipt_and_unrecognized_terms_without_due_date() -> None:
    rep = audit_ar_aging(
        [
            {
                "invoice_id": "I-COD",
                "account_id": "A1",
                "issue_date": "2026-11-10",
                "terms": "DUE_ON_RECEIPT",
                "amount_usd": 750.0,
            }
        ],
        as_of_date="2026-11-15",
    )
    assert rep["invoices"][0]["due_date"] == "2026-11-10"
    assert rep["invoices"][0]["days_past_due"] == 5
    assert rep["invoices"][0]["aging_bucket"] == "DAYS_1_30"

    with pytest.raises(ValueError):
        audit_ar_aging(
            [
                {
                    "invoice_id": "I-CUSTOM",
                    "account_id": "A1",
                    "issue_date": "2026-11-10",
                    "terms": "CUSTOM_MILESTONE",
                    "amount_usd": 750.0,
                }
            ],
            as_of_date="2026-11-15",
        )

