"""Comprehensive unit tests for Multi-Processor Payout & Bank Settlement Reconciler (`payout_reconciler.py`)."""
from __future__ import annotations

import ast
import copy
import math
import random
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from omni_one.packs import payout_reconciler
from omni_one.packs.payout_reconciler import (
    BATCH_STATUSES,
    CLEARING_CHART_OF_ACCOUNTS,
    EXCEPTION_TYPES,
    PAYOUT_SCHEMA_VERSION,
    RECONCILIATION_STATUSES,
    SUPPORTED_PROCESSORS,
    make_demo_payout_dataset,
    reconcile_payouts,
    render_payouts_markdown,
    render_payouts_terminal,
)

# ---------------------------------------------------------------------------
# 1. Public API, Constants, Pure Stdlib & Hygiene Contract
# ---------------------------------------------------------------------------


def test_public_api_constants_stdlib_only_and_zero_type_ignore() -> None:
    assert PAYOUT_SCHEMA_VERSION == "payouts-1.0"
    assert SUPPORTED_PROCESSORS == (
        "shopify_payments",
        "stripe",
        "amazon_seller",
        "paypal",
        "square",
        "etsy",
        "tiktok_shop",
    )
    assert set(BATCH_STATUSES) == {"MATCHED", "SHORT_PAID", "OVER_PAID", "IN_TRANSIT"}
    assert set(RECONCILIATION_STATUSES) == {
        "NO_DATA",
        "RECONCILED",
        "IN_TRANSIT_ONLY",
        "DISCREPANCY_FOUND",
    }
    assert set(EXCEPTION_TYPES) == {
        "SHORT_PAID",
        "UNMATCHED_DEPOSIT",
        "OVER_PAID",
        "IN_TRANSIT",
        "RESERVE_HELD",
    }
    assert {"1000", "1050", "1060", "1090", "4000", "4100", "5110", "5120"} == set(
        CLEARING_CHART_OF_ACCOUNTS.keys()
    )
    assert {
        "PAYOUT_SCHEMA_VERSION",
        "make_demo_payout_dataset",
        "reconcile_payouts",
        "render_payouts_terminal",
        "render_payouts_markdown",
    }.issubset(set(payout_reconciler.__all__))

    src_path = Path(payout_reconciler.__file__).resolve()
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
# 2. Demo Dataset Determinism, Exact Penny Conservation & Verified Metrics
# ---------------------------------------------------------------------------


def test_demo_dataset_determinism_structure_and_alternate_seed() -> None:
    demo = make_demo_payout_dataset(seed=42, shop="Roast & Craft Co")
    assert demo == make_demo_payout_dataset(seed=42, shop="Roast & Craft Co")
    assert demo == make_demo_payout_dataset(42, "Roast & Craft Co")

    assert demo["shop"] == "Roast & Craft Co"
    assert len(demo["batches"]) == 5
    assert len(demo["bank_deposits"]) == 5

    processors_seen = {b["processor"] for b in demo["batches"]}
    assert processors_seen == {"shopify_payments", "stripe", "amazon_seller", "paypal"}
    assert [b["payout_id"] for b in demo["batches"]] == [
        "PAY-SHP-001",
        "PAY-STR-002",
        "PAY-PPL-003",
        "PAY-SHP-004",
        "PAY-AMZ-005",
    ]
    assert [b["citation"] for b in demo["batches"]] == [f"[payout:{i}]" for i in range(2, 7)]
    assert [d["deposit_id"] for d in demo["bank_deposits"]] == [
        "DEP-SHP-001",
        "DEP-STR-002",
        "DEP-PPL-003",
        "DEP-AMZ-005",
        "DEP-UNK-901",
    ]
    assert [d["citation"] for d in demo["bank_deposits"]] == [f"[bank:{i}]" for i in range(2, 7)]

    # Alternate seed is deterministic, distinct, and preserves all scenarios & conservation
    alt = make_demo_payout_dataset(seed=99, shop="Roast & Craft Co")
    assert alt == make_demo_payout_dataset(seed=99, shop="Roast & Craft Co")
    assert alt != demo
    alt_rep = reconcile_payouts(alt)
    assert alt_rep["reconciliation_conservation_verified"] is True
    assert alt_rep["clearing_journal_balanced"] is True
    assert alt_rep["matched_count"] == 3
    assert alt_rep["short_paid_count"] == 1
    assert alt_rep["in_transit_count"] == 1
    assert alt_rep["unmatched_deposit_count"] == 1
    assert alt_rep["reserve_holdback_batch_count"] == 1


def test_demo_exact_reconciliation_metrics_and_penny_conservation() -> None:
    demo = make_demo_payout_dataset(seed=42, shop="Roast & Craft Co")
    report = reconcile_payouts(demo)
    # Deterministic idempotency
    assert report == reconcile_payouts(demo)

    assert report["schema_version"] == PAYOUT_SCHEMA_VERSION
    assert report["shop"] == "Roast & Craft Co"
    assert report["status"] == "DISCREPANCY_FOUND"
    assert report["deterministic"] is True
    assert report["offline"] is True
    assert report["free"] is True

    # Counts
    assert report["batch_count"] == 5
    assert report["deposit_count"] == 5
    assert report["total_order_count"] == 231
    assert report["matched_count"] == 3  # PAY-SHP-001, PAY-STR-002, PAY-AMZ-005
    assert report["short_paid_count"] == 1  # PAY-PPL-003
    assert report["over_paid_count"] == 0
    assert report["in_transit_count"] == 1  # PAY-SHP-004
    assert report["unmatched_deposit_count"] == 1  # DEP-UNK-901
    assert report["reserve_holdback_batch_count"] == 1  # PAY-AMZ-005

    # Exact integer-cent & USD totals
    assert report["total_gross_sales_cents"] == 2_277_000
    assert report["total_gross_sales_usd"] == 22770.0
    assert report["total_refunds_cents"] == 60_500
    assert report["total_processor_fees_cents"] == 136_916
    assert report["total_chargebacks_cents"] == 3_500
    assert report["total_shipping_labels_cents"] == 75_528
    assert report["total_reserve_held_cents"] == 62_000
    assert report["total_reserve_released_cents"] == 21_000
    assert report["total_reserve_net_held_cents"] == 41_000
    assert report["total_reserve_net_held_usd"] == 410.0

    assert report["total_expected_payout_cents"] == 1_959_556
    assert report["total_expected_payout_usd"] == 19595.56
    assert report["matched_bank_deposited_cents"] == 1_636_766
    assert report["unmatched_deposits_cents"] == 18_425
    assert report["unmatched_deposits_usd"] == 184.25
    assert report["total_bank_deposited_cents"] == 1_655_191
    assert report["total_bank_deposited_usd"] == 16551.91
    assert report["total_in_transit_cents"] == 318_040
    assert report["total_in_transit_usd"] == 3180.40
    assert report["short_paid_cents"] == 4_750
    assert report["short_paid_usd"] == 47.50
    assert report["over_paid_cents"] == 0
    assert report["net_variance_cents"] == -304_365
    assert report["net_variance_usd"] == -3043.65

    # Exact 4-equation conservation proof
    assert report["reconciliation_conservation_verified"] is True
    batches = report["batches"]
    assert sum(b["expected_payout_cents"] for b in batches) == report["total_expected_payout_cents"]
    assert (
        sum(b["bank_deposited_cents"] for b in batches) + report["unmatched_deposits_cents"]
        == report["total_bank_deposited_cents"]
    )
    assert (
        report["total_bank_deposited_cents"] - report["total_expected_payout_cents"]
        == report["net_variance_cents"]
    )
    assert (
        sum(b["variance_cents"] for b in batches) + report["unmatched_deposits_cents"]
        == report["net_variance_cents"]
    )

    # Per-batch statuses & match methods
    by_pid = {b["payout_id"]: b for b in batches}
    assert by_pid["PAY-SHP-001"]["status"] == "MATCHED"
    assert by_pid["PAY-SHP-001"]["match_method"] == "EXACT_PAYOUT_ID"
    assert by_pid["PAY-SHP-001"]["variance_cents"] == 0

    assert by_pid["PAY-STR-002"]["status"] == "MATCHED"
    assert by_pid["PAY-STR-002"]["match_method"] == "PROCESSOR_AMOUNT"
    assert by_pid["PAY-STR-002"]["variance_cents"] == 0

    assert by_pid["PAY-PPL-003"]["status"] == "SHORT_PAID"
    assert by_pid["PAY-PPL-003"]["variance_cents"] == -4_750

    assert by_pid["PAY-SHP-004"]["status"] == "IN_TRANSIT"
    assert by_pid["PAY-SHP-004"]["in_transit_cents"] == 318_040
    assert by_pid["PAY-SHP-004"]["variance_cents"] == -318_040

    assert by_pid["PAY-AMZ-005"]["status"] == "MATCHED"
    assert by_pid["PAY-AMZ-005"]["variance_cents"] == 0
    assert by_pid["PAY-AMZ-005"]["has_reserve_holdback"] is True
    assert by_pid["PAY-AMZ-005"]["reserve_net_held_cents"] == 41_000


def test_demo_clearing_journal_double_entry_accounts_and_tie_out() -> None:
    report = reconcile_payouts(make_demo_payout_dataset(seed=42))
    journal = report["clearing_journal"]

    assert report["clearing_journal_balanced"] is True
    assert journal["balanced"] is True
    assert journal["imbalance_cents"] == 0
    assert journal["debits_cents"] == journal["credits_cents"] == 2_316_425
    assert journal["total_debits_cents"] == journal["total_credits_cents"] == 2_316_425
    assert journal["debits_usd"] == journal["credits_usd"] == 23164.25

    entries = journal["entries"]
    assert sum(e["debit_cents"] for e in entries) == 2_316_425
    assert sum(e["credit_cents"] for e in entries) == 2_316_425

    # Verify exact account postings
    debits_by_acct: dict[str, int] = {}
    credits_by_acct: dict[str, int] = {}
    for e in entries:
        code = e["account_code"]
        debits_by_acct[code] = debits_by_acct.get(code, 0) + e["debit_cents"]
        credits_by_acct[code] = credits_by_acct.get(code, 0) + e["credit_cents"]

    assert debits_by_acct["1000"] == 1_655_191  # Operating Cash
    assert debits_by_acct["1050"] == 318_040    # In-Transit Clearing Receivable
    assert debits_by_acct["1060"] == 62_000     # Rolling Reserve Held
    assert credits_by_acct["1060"] == 21_000    # Rolling Reserve Released
    assert debits_by_acct["5110"] == 136_916    # Payment Processing Fees
    assert debits_by_acct["4100"] == 64_000     # Refunds ($605) + Chargebacks ($35)
    assert debits_by_acct["5120"] == 75_528     # Shipping Labels
    assert debits_by_acct["1090"] == 4_750      # Short-paid Suspense Receivable
    assert credits_by_acct["1090"] == 18_425    # Unmatched Deposit Suspense
    assert credits_by_acct["4000"] == 2_277_000  # Gross Merchandise Sales


def test_demo_exception_queue_ordering_severity_and_citations() -> None:
    report = reconcile_payouts(make_demo_payout_dataset(seed=42))
    queue = report["exception_queue"]

    assert len(queue) == 4
    assert [item["priority"] for item in queue] == [1, 2, 3, 4]
    assert [item["exception_type"] for item in queue] == [
        "SHORT_PAID",
        "UNMATCHED_DEPOSIT",
        "IN_TRANSIT",
        "RESERVE_HELD",
    ]
    assert [item["severity"] for item in queue] == ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
    assert [item["reference_id"] for item in queue] == [
        "PAY-PPL-003",
        "DEP-UNK-901",
        "PAY-SHP-004",
        "PAY-AMZ-005",
    ]
    assert [item["amount_cents"] for item in queue] == [4_750, 18_425, 318_040, 41_000]
    assert [item["citation"] for item in queue] == [
        "[payout:4]",
        "[bank:6]",
        "[payout:5]",
        "[payout:6]",
    ]
    for item in queue:
        assert item["action"]
        assert "\n" not in item["action"]


def test_demo_by_processor_breakdown_and_conservation() -> None:
    report = reconcile_payouts(make_demo_payout_dataset(seed=42))
    by_proc = report["by_processor"]

    assert [p["processor"] for p in by_proc] == [
        "shopify_payments",
        "amazon_seller",
        "stripe",
        "paypal",
    ]
    # Exact sum conservation across by_processor
    assert sum(p["batch_count"] for p in by_proc) == report["batch_count"]
    assert sum(p["gross_sales_cents"] for p in by_proc) == report["total_gross_sales_cents"]
    assert sum(p["expected_payout_cents"] for p in by_proc) == report["total_expected_payout_cents"]
    assert sum(p["bank_deposited_cents"] for p in by_proc) == report["total_bank_deposited_cents"]
    assert sum(p["variance_cents"] for p in by_proc) == report["net_variance_cents"]
    assert sum(p["reserve_net_held_cents"] for p in by_proc) == report["total_reserve_net_held_cents"]

    proc_map = {p["processor"]: p for p in by_proc}
    assert proc_map["shopify_payments"]["batch_count"] == 2
    assert proc_map["shopify_payments"]["variance_cents"] == -318_040
    assert proc_map["amazon_seller"]["variance_cents"] == 0
    assert proc_map["amazon_seller"]["reserve_net_held_cents"] == 41_000
    assert proc_map["stripe"]["variance_cents"] == 18_425
    assert proc_map["paypal"]["variance_cents"] == -4_750


# ---------------------------------------------------------------------------
# 3. Individual Accounting Scenarios (MATCHED, IN_TRANSIT, SHORT/OVER, UNMATCHED, RESERVES)
# ---------------------------------------------------------------------------


def test_all_matched_reconciled_status_and_no_suspense_account() -> None:
    batches = [
        {
            "payout_id": "PAY-1",
            "processor": "shopify_payments",
            "settlement_date": "2026-11-20",
            "order_count": 10,
            "gross_sales_usd": 1000.00,
            "refunds_usd": 50.00,
            "processor_fees_usd": 32.00,
            "shipping_labels_usd": 18.00,
            "citation": "[payout:2]",
        },
    ]
    deposits = [
        {
            "deposit_id": "DEP-1",
            "payout_id": "PAY-1",
            "processor": "shopify_payments",
            "deposit_date": "2026-11-22",
            "amount_usd": 900.00,
            "bank_account": "Operating",
            "citation": "[bank:2]",
        },
    ]
    report = reconcile_payouts(batches, deposits, shop="Clean Books Co")

    assert report["status"] == "RECONCILED"
    assert report["matched_count"] == 1
    assert report["net_variance_cents"] == 0
    assert report["reconciliation_rate_pct"] == 100.0
    assert report["exception_queue"] == []
    assert report["reconciliation_conservation_verified"] is True
    assert report["clearing_journal_balanced"] is True

    acct_codes = {e["account_code"] for e in report["clearing_journal"]["entries"]}
    assert "1090" not in acct_codes
    assert "1050" not in acct_codes
    assert report["clearing_journal"]["debits_cents"] == 100_000


def test_in_transit_only_status_and_1050_clearing_receivable() -> None:
    batches = [
        {
            "payout_id": "PAY-T1",
            "processor": "stripe",
            "settlement_date": "2026-11-24",
            "gross_sales_usd": 500.00,
            "processor_fees_usd": 15.00,
            "citation": "[payout:2]",
        },
    ]
    report = reconcile_payouts(batches, [])
    assert report["status"] == "IN_TRANSIT_ONLY"
    assert report["in_transit_count"] == 1
    assert report["total_in_transit_cents"] == 48_500
    assert report["net_variance_cents"] == -48_500
    assert report["reconciliation_conservation_verified"] is True
    assert report["clearing_journal_balanced"] is True
    assert len(report["exception_queue"]) == 1
    assert report["exception_queue"][0]["exception_type"] == "IN_TRANSIT"

    entries = {e["account_code"]: e for e in report["clearing_journal"]["entries"]}
    assert entries["1050"]["debit_cents"] == 48_500
    assert "1090" not in entries
    assert "1000" not in entries


def test_short_paid_batch_variance_and_suspense_debit() -> None:
    batches = [
        {
            "payout_id": "PAY-S1",
            "processor": "paypal",
            "gross_sales_usd": 400.00,
            "processor_fees_usd": 14.00,
            "citation": "[payout:2]",
        },
    ]
    deposits = [
        {
            "deposit_id": "DEP-S1",
            "payout_id": "PAY-S1",
            "processor": "paypal",
            "amount_usd": 361.25,
            "citation": "[bank:2]",
        },
    ]
    report = reconcile_payouts(batches, deposits)
    assert report["status"] == "DISCREPANCY_FOUND"
    assert report["short_paid_count"] == 1
    assert report["short_paid_cents"] == 2_475  # $386.00 - $361.25 = $24.75
    assert report["net_variance_cents"] == -2_475
    assert report["reconciliation_conservation_verified"] is True
    assert report["clearing_journal_balanced"] is True

    suspense_lines = [e for e in report["clearing_journal"]["entries"] if e["account_code"] == "1090"]
    assert len(suspense_lines) == 1
    assert suspense_lines[0]["debit_cents"] == 2_475
    assert suspense_lines[0]["credit_cents"] == 0


def test_over_paid_batch_variance_and_suspense_credit() -> None:
    batches = [
        {
            "payout_id": "PAY-O1",
            "processor": "square",
            "gross_sales_usd": 300.00,
            "processor_fees_usd": 9.00,
            "citation": "[payout:2]",
        },
    ]
    deposits = [
        {
            "deposit_id": "DEP-O1",
            "payout_id": "PAY-O1",
            "processor": "square",
            "amount_usd": 325.50,
            "citation": "[bank:2]",
        },
    ]
    report = reconcile_payouts(batches, deposits)
    assert report["status"] == "DISCREPANCY_FOUND"
    assert report["over_paid_count"] == 1
    assert report["over_paid_cents"] == 3_450  # $325.50 - $291.00 = $34.50
    assert report["net_variance_cents"] == 3_450
    assert report["batches"][0]["status"] == "OVER_PAID"
    assert report["exception_queue"][0]["exception_type"] == "OVER_PAID"
    assert report["exception_queue"][0]["severity"] == "HIGH"
    assert report["reconciliation_conservation_verified"] is True
    assert report["clearing_journal_balanced"] is True

    suspense_lines = [e for e in report["clearing_journal"]["entries"] if e["account_code"] == "1090"]
    assert len(suspense_lines) == 1
    assert suspense_lines[0]["debit_cents"] == 0
    assert suspense_lines[0]["credit_cents"] == 3_450


def test_unmatched_deposits_only_without_batches() -> None:
    deposits = [
        {
            "deposit_id": "DEP-ONLY-1",
            "processor": "etsy",
            "deposit_date": "2026-11-22",
            "amount_usd": 215.40,
            "bank_account": "Chase ****1122",
            "citation": "[bank:2]",
        },
    ]
    report = reconcile_payouts([], deposits)
    assert report["status"] == "DISCREPANCY_FOUND"
    assert report["batch_count"] == 0
    assert report["unmatched_deposit_count"] == 1
    assert report["total_bank_deposited_cents"] == 21_540
    assert report["net_variance_cents"] == 21_540
    assert report["reconciliation_conservation_verified"] is True
    assert report["clearing_journal_balanced"] is True
    assert report["clearing_journal"]["debits_cents"] == 21_540
    assert report["clearing_journal"]["credits_cents"] == 21_540
    assert report["by_processor"][0]["processor"] == "etsy"
    assert report["by_processor"][0]["variance_cents"] == 21_540


def test_reserve_holdback_and_net_release_accounting() -> None:
    # Net reserve release > reserve held -> increases expected payout and no RESERVE_HELD exception
    batches = [
        {
            "payout_id": "PAY-RES-REL",
            "processor": "amazon_seller",
            "gross_sales_usd": 1000.00,
            "processor_fees_usd": 150.00,
            "reserve_held_usd": 100.00,
            "reserve_released_usd": 350.00,
            "citation": "[payout:2]",
        },
    ]
    # Expected = 1000 - 150 - 100 + 350 = 1100.00
    deposits = [
        {
            "deposit_id": "DEP-RES-REL",
            "payout_id": "PAY-RES-REL",
            "processor": "amazon_seller",
            "amount_usd": 1100.00,
            "citation": "[bank:2]",
        },
    ]
    report = reconcile_payouts(batches, deposits)
    assert report["status"] == "RECONCILED"
    assert report["total_expected_payout_cents"] == 110_000
    assert report["total_reserve_held_cents"] == 10_000
    assert report["total_reserve_released_cents"] == 35_000
    assert report["total_reserve_net_held_cents"] == -25_000
    assert report["batches"][0]["has_reserve_holdback"] is False
    assert report["exception_queue"] == []
    assert report["reconciliation_conservation_verified"] is True
    assert report["clearing_journal_balanced"] is True
    assert report["clearing_journal"]["debits_cents"] == 135_000  # 1100 cash + 100 res_held + 150 fees
    assert report["clearing_journal"]["credits_cents"] == 135_000  # 1000 sales + 350 res_released


def test_negative_expected_payout_batch_conservation_and_journal_balance() -> None:
    # Refunds + chargebacks exceed gross sales -> negative expected payout (-$160.00)
    batch = {
        "payout_id": "PAY-NEG-1",
        "processor": "stripe",
        "gross_sales_usd": 100.00,
        "refunds_usd": 200.00,
        "processor_fees_usd": 10.00,
        "chargebacks_usd": 50.00,
        "citation": "[payout:2]",
    }
    # Case 1: In-transit negative expected payout -> credits 1050 clearing deficit payable
    r_transit = reconcile_payouts([batch], [])
    assert r_transit["total_expected_payout_cents"] == -16_000
    assert r_transit["total_in_transit_cents"] == -16_000
    assert r_transit["net_variance_cents"] == 16_000
    assert r_transit["reconciliation_conservation_verified"] is True
    assert r_transit["clearing_journal_balanced"] is True
    assert r_transit["clearing_journal"]["debits_cents"] == 26_000  # 250 refunds+cb + 10 fees
    assert r_transit["clearing_journal"]["credits_cents"] == 26_000  # 100 sales + 160 in-transit payable

    # Case 2: Matched to $0.00 deposit -> OVER_PAID by +$160.00
    r_zero = reconcile_payouts(
        [batch],
        [{"deposit_id": "DEP-ZERO", "payout_id": "PAY-NEG-1", "processor": "stripe", "amount_usd": 0.0}],
    )
    assert r_zero["batches"][0]["status"] == "OVER_PAID"
    assert r_zero["over_paid_cents"] == 16_000
    assert r_zero["reconciliation_conservation_verified"] is True
    assert r_zero["clearing_journal_balanced"] is True


def test_simultaneous_equal_short_paid_and_unmatched_not_silently_netted() -> None:
    batches = [
        {
            "payout_id": "PAY-NET-1",
            "processor": "paypal",
            "gross_sales_usd": 500.00,
            "citation": "[payout:2]",
        },
    ]
    deposits: list[dict[str, Any]] = [
        {
            "deposit_id": "DEP-NET-1",
            "payout_id": "PAY-NET-1",
            "processor": "paypal",
            "amount_usd": 400.00,  # -$100 short
            "citation": "[bank:2]",
        },
        {
            "deposit_id": "DEP-NET-UNK",
            "payout_id": None,
            "processor": "stripe",
            "amount_usd": 100.00,  # +$100 unmatched
            "citation": "[bank:3]",
        },
    ]
    report = reconcile_payouts(batches, deposits)
    assert report["net_variance_cents"] == 0
    assert report["status"] == "DISCREPANCY_FOUND"
    assert report["short_paid_cents"] == 10_000
    assert report["unmatched_deposits_cents"] == 10_000
    assert len(report["exception_queue"]) == 2
    assert report["reconciliation_conservation_verified"] is True
    assert report["clearing_journal_balanced"] is True

    # Both 1090 Debit ($100) and 1090 Credit ($100) MUST appear explicitly!
    suspense = [e for e in report["clearing_journal"]["entries"] if e["account_code"] == "1090"]
    assert len(suspense) == 2
    assert sum(e["debit_cents"] for e in suspense) == 10_000
    assert sum(e["credit_cents"] for e in suspense) == 10_000


# ---------------------------------------------------------------------------
# 4. Matching Rules, Pass-1/Pass-2 Determinism & Deposit Single-Consumption
# ---------------------------------------------------------------------------


def test_matching_pass1_normalized_payout_id_and_pass2_processor_amount() -> None:
    batches = [
        {
            "payout_id": "  pay-case-01  ",
            "processor": "Shopify Payments",
            "gross_sales_usd": 200.00,
            "citation": "[payout:2]",
        },
        {
            "payout_id": "PAY-NOID-02",
            "processor": "TikTok Shop",
            "gross_sales_usd": 350.00,
            "citation": "[payout:3]",
        },
        {
            "payout_id": "PAY-GUARD-03",
            "processor": "stripe",
            "gross_sales_usd": 125.00,
            "citation": "[payout:4]",
        },
    ]
    deposits: list[dict[str, Any]] = [
        {
            "deposit_id": "DEP-1",
            "payout_id": "PAY-CASE-01",
            "processor": "shopify",
            "amount_usd": 200.00,
            "citation": "[bank:2]",
        },
        {
            "deposit_id": "DEP-2",
            "payout_id": None,
            "processor": "tiktok",
            "amount_usd": 350.00,
            "citation": "[bank:3]",
        },
        {
            # Explicit DIFFERENT payout_id must NOT be hijacked by PAY-GUARD-03 in Pass 2!
            "deposit_id": "DEP-OTHER",
            "payout_id": "PAY-FROM-LAST-MONTH",
            "processor": "stripe",
            "amount_usd": 125.00,
            "citation": "[bank:4]",
        },
    ]
    report = reconcile_payouts(batches, deposits)
    by_pid = {b["payout_id"]: b for b in report["batches"]}

    assert by_pid["pay-case-01"]["status"] == "MATCHED"
    assert by_pid["pay-case-01"]["match_method"] == "EXACT_PAYOUT_ID"
    assert by_pid["PAY-NOID-02"]["status"] == "MATCHED"
    assert by_pid["PAY-NOID-02"]["match_method"] == "PROCESSOR_AMOUNT"
    assert by_pid["PAY-GUARD-03"]["status"] == "IN_TRANSIT"
    assert len(report["unmatched_deposits"]) == 1
    assert report["unmatched_deposits"][0]["deposit_id"] == "DEP-OTHER"
    assert report["reconciliation_conservation_verified"] is True
    assert report["clearing_journal_balanced"] is True


def test_single_consumption_guarantee_for_identical_amount_batches() -> None:
    batches = [
        {
            "payout_id": "PAY-DUP-A",
            "processor": "stripe",
            "settlement_date": "2026-11-20",
            "gross_sales_usd": 500.00,
        },
        {
            "payout_id": "PAY-DUP-B",
            "processor": "stripe",
            "settlement_date": "2026-11-21",
            "gross_sales_usd": 500.00,
        },
    ]
    deposits = [
        {
            "deposit_id": "DEP-ONLY-ONE",
            "payout_id": None,
            "processor": "stripe",
            "deposit_date": "2026-11-22",
            "amount_usd": 500.00,
        },
    ]
    report = reconcile_payouts(batches, deposits)
    assert report["matched_count"] == 1
    assert report["in_transit_count"] == 1
    assert report["total_bank_deposited_cents"] == 50_000
    assert report["batches"][0]["status"] == "MATCHED"
    assert report["batches"][1]["status"] == "IN_TRANSIT"
    assert report["reconciliation_conservation_verified"] is True
    assert report["clearing_journal_balanced"] is True


def test_split_wire_and_duplicate_deposit_same_payout_id() -> None:
    batch = {
        "payout_id": "PAY-SPLIT",
        "processor": "amazon_seller",
        "gross_sales_usd": 1000.00,
    }
    # Split wire summing to exact expected -> MATCHED
    split_deposits = [
        {"deposit_id": "DEP-W1", "payout_id": "PAY-SPLIT", "processor": "amazon_seller", "amount_usd": 600.00},
        {"deposit_id": "DEP-W2", "payout_id": "PAY-SPLIT", "processor": "amazon_seller", "amount_usd": 400.00},
    ]
    r_split = reconcile_payouts([batch], split_deposits)
    assert r_split["status"] == "RECONCILED"
    assert r_split["batches"][0]["matched_deposit_ids"] == ["DEP-W1", "DEP-W2"]
    assert r_split["reconciliation_conservation_verified"] is True

    # Duplicate full bank deposit -> OVER_PAID
    dup_deposits = [
        {"deposit_id": "DEP-D1", "payout_id": "PAY-SPLIT", "processor": "amazon_seller", "amount_usd": 1000.00},
        {"deposit_id": "DEP-D2", "payout_id": "PAY-SPLIT", "processor": "amazon_seller", "amount_usd": 1000.00},
    ]
    r_dup = reconcile_payouts([batch], dup_deposits)
    assert r_dup["status"] == "DISCREPANCY_FOUND"
    assert r_dup["batches"][0]["status"] == "OVER_PAID"
    assert r_dup["over_paid_cents"] == 100_000
    assert r_dup["reconciliation_conservation_verified"] is True
    assert r_dup["clearing_journal_balanced"] is True


# ---------------------------------------------------------------------------
# 5. Input Forms, Empty Data, Non-Mutation, Exact Decimal & Strict Validation
# ---------------------------------------------------------------------------


def test_dict_wrapper_and_two_arg_input_equivalence_and_shop_inheritance() -> None:
    demo = make_demo_payout_dataset(seed=42, shop="Studio Goods")
    r_dict = reconcile_payouts(demo)
    r_two = reconcile_payouts(demo["batches"], demo["bank_deposits"], shop="Studio Goods")
    assert r_dict == r_two

    # Explicit shop kwarg overrides wrapper shop
    r_override = reconcile_payouts(demo, shop="Explicit Override Shop")
    assert r_override["shop"] == "Explicit Override Shop"

    # Alias keys ("settlements" / "deposits") work identically
    r_alias = reconcile_payouts(
        {"shop": "Studio Goods", "settlements": demo["batches"], "deposits": demo["bank_deposits"]}
    )
    assert r_alias == r_dict

    # Two-arg form with bank_deposits=None treats deposits as empty (all IN_TRANSIT)
    r_none_dep = reconcile_payouts(demo["batches"])
    assert r_none_dep["in_transit_count"] == 5
    assert r_none_dep["total_bank_deposited_cents"] == 0
    assert r_none_dep["status"] == "IN_TRANSIT_ONLY"


def test_empty_inputs_return_no_data_balanced_report() -> None:
    for payload in (
        reconcile_payouts([], []),
        reconcile_payouts([]),
        reconcile_payouts({}),
        reconcile_payouts({"batches": [], "bank_deposits": []}),
    ):
        assert payload["status"] == "NO_DATA"
        assert payload["batch_count"] == 0
        assert payload["deposit_count"] == 0
        assert payload["net_variance_cents"] == 0
        assert payload["reconciliation_conservation_verified"] is True
        assert payload["clearing_journal_balanced"] is True
        assert payload["clearing_journal"]["debits_cents"] == 0
        assert payload["clearing_journal"]["credits_cents"] == 0
        assert payload["clearing_journal"]["entries"] == []

        term = render_payouts_terminal(payload)
        md = render_payouts_markdown(payload)
        assert "NO_DATA" in term
        assert "NO_DATA" in md


def test_non_mutation_of_caller_inputs_and_reports() -> None:
    demo = make_demo_payout_dataset(seed=42, shop="Immutable Shop")
    demo_snapshot = copy.deepcopy(demo)
    batches_copy = copy.deepcopy(demo["batches"])
    deposits_copy = copy.deepcopy(demo["bank_deposits"])

    r1 = reconcile_payouts(demo)
    assert demo == demo_snapshot

    r2 = reconcile_payouts(batches_copy, deposits_copy, shop="Immutable Shop")
    assert batches_copy == demo_snapshot["batches"]
    assert deposits_copy == demo_snapshot["bank_deposits"]
    assert r1 == r2

    rep_snapshot = copy.deepcopy(r1)
    _ = render_payouts_terminal(r1)
    _ = render_payouts_markdown(r1)
    assert r1 == rep_snapshot


def test_exact_decimal_round_half_up_and_float_drift_immunity() -> None:
    batches = [
        {
            "payout_id": "PAY-DEC",
            "processor": "stripe",
            "gross_sales_usd": "$1,000.005",  # ROUND_HALF_UP -> $1,000.01 (100001c)
            "refunds_usd": Decimal("0.1") + Decimal("0.2"),  # 30c
            "processor_fees_usd": 2.675,  # ROUND_HALF_UP -> $2.68 (268c)
            "shipping_labels_cents": 103,  # exact integer cents input
        },
    ]
    # Expected = 100001 - 30 - 268 - 103 = 99600c ($996.00)
    deposits = [
        {
            "deposit_id": "DEP-DEC",
            "payout_id": "PAY-DEC",
            "processor": "stripe",
            "amount_usd": 0.1 + 0.2 + 995.70,  # binary float hazard -> exact 99600c
        },
    ]
    report = reconcile_payouts(batches, deposits)
    assert report["status"] == "RECONCILED"
    assert report["total_gross_sales_cents"] == 100_001
    assert report["total_processor_fees_cents"] == 268
    assert report["total_expected_payout_cents"] == 99_600
    assert report["total_bank_deposited_cents"] == 99_600
    assert report["net_variance_cents"] == 0
    assert report["reconciliation_conservation_verified"] is True
    assert report["clearing_journal_balanced"] is True


@pytest.mark.parametrize(
    "bad_value",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
        "NaN",
        "inf",
        "not-a-number",
        "",
        True,
        False,
        -0.01,
        -100,
    ],
)
def test_strict_validation_rejects_nan_inf_bool_and_negative_money(bad_value: Any) -> None:
    for field in (
        "gross_sales_usd",
        "refunds_usd",
        "processor_fees_usd",
        "chargebacks_usd",
        "shipping_labels_usd",
        "reserve_held_usd",
        "reserve_released_usd",
    ):
        with pytest.raises(ValueError):
            reconcile_payouts([{"payout_id": "PAY-BAD", "processor": "stripe", field: bad_value}], [])

    with pytest.raises(ValueError):
        reconcile_payouts([], [{"deposit_id": "DEP-BAD", "processor": "stripe", "amount_usd": bad_value}])


def test_strict_validation_rejects_bad_order_count_and_containers() -> None:
    for bad_count in (-1, 2.5, True, False, math.nan, math.inf, "abc"):
        with pytest.raises(ValueError):
            reconcile_payouts([{"payout_id": "P1", "order_count": bad_count}], [])

    bad_str: Any = "not-a-list"
    bad_batch_list: Any = ["not-a-dict"]
    bad_dep_list: Any = [123]
    bad_wrapper: Any = {"batches": "not-a-list"}

    with pytest.raises(ValueError):
        reconcile_payouts(bad_str)
    with pytest.raises(ValueError):
        reconcile_payouts(bad_batch_list)
    with pytest.raises(ValueError):
        reconcile_payouts(bad_wrapper)
    with pytest.raises(ValueError):
        reconcile_payouts([], bad_str)
    with pytest.raises(ValueError):
        reconcile_payouts([], bad_dep_list)
    with pytest.raises(ValueError):
        reconcile_payouts([], [{"deposit_id": "D1", "payout_id": True, "amount_usd": 10.0}])


# ---------------------------------------------------------------------------
# 6. Exception Queue Priority, All 7 Processors & 50-Trial Randomized Fuzz
# ---------------------------------------------------------------------------


def test_exception_queue_tie_breaking_and_all_five_exception_types() -> None:
    batches = [
        {"payout_id": "P-SH-SMALL", "processor": "paypal", "gross_sales_usd": 100.00, "citation": "[payout:2]"},
        {"payout_id": "P-SH-BIG", "processor": "stripe", "gross_sales_usd": 200.00, "citation": "[payout:3]"},
        {"payout_id": "P-OVER", "processor": "etsy", "gross_sales_usd": 150.00, "citation": "[payout:4]"},
        {"payout_id": "P-TRANSIT", "processor": "square", "gross_sales_usd": 300.00, "citation": "[payout:5]"},
        {
            "payout_id": "P-RES",
            "processor": "amazon_seller",
            "gross_sales_usd": 400.00,
            "reserve_held_usd": 80.00,
            "reserve_released_usd": 20.00,
            "citation": "[payout:6]",
        },
    ]
    deposits: list[dict[str, Any]] = [
        {"deposit_id": "D1", "payout_id": "P-SH-SMALL", "processor": "paypal", "amount_usd": 90.00, "citation": "[bank:2]"},
        {"deposit_id": "D2", "payout_id": "P-SH-BIG", "processor": "stripe", "amount_usd": 150.00, "citation": "[bank:3]"},
        {"deposit_id": "D3", "payout_id": "P-OVER", "processor": "etsy", "amount_usd": 175.00, "citation": "[bank:4]"},
        {"deposit_id": "D4", "payout_id": "P-RES", "processor": "amazon_seller", "amount_usd": 340.00, "citation": "[bank:5]"},
        {"deposit_id": "D-UNK", "payout_id": None, "processor": "tiktok_shop", "amount_usd": 95.00, "citation": "[bank:6]"},
    ]
    report = reconcile_payouts(batches, deposits)
    queue = report["exception_queue"]

    assert [q["exception_type"] for q in queue] == [
        "SHORT_PAID",
        "SHORT_PAID",
        "UNMATCHED_DEPOSIT",
        "OVER_PAID",
        "IN_TRANSIT",
        "RESERVE_HELD",
    ]
    # Within SHORT_PAID, larger absolute dollar impact ($50) comes before smaller ($10)
    assert [q["reference_id"] for q in queue] == [
        "P-SH-BIG",
        "P-SH-SMALL",
        "D-UNK",
        "P-OVER",
        "P-TRANSIT",
        "P-RES",
    ]
    assert [q["priority"] for q in queue] == [1, 2, 3, 4, 5, 6]


def test_all_seven_supported_processors_and_aliases() -> None:
    raw_names = [
        "Shopify Payments",
        "Stripe",
        "Amazon Seller",
        "PayPal",
        "Square POS",
        "Etsy Payments",
        "TikTok Shop",
    ]
    batches = [
        {
            "payout_id": f"PAY-{i + 1}",
            "processor": name,
            "gross_sales_usd": 100.00 * (i + 1),
            "processor_fees_usd": 3.00 * (i + 1),
        }
        for i, name in enumerate(raw_names)
    ]
    deposits = [
        {
            "deposit_id": f"DEP-{i + 1}",
            "payout_id": f"PAY-{i + 1}",
            "processor": SUPPORTED_PROCESSORS[i],
            "amount_usd": 97.00 * (i + 1),
        }
        for i in range(len(raw_names))
    ]
    report = reconcile_payouts(batches, deposits)
    assert report["status"] == "RECONCILED"
    assert {p["processor"] for p in report["by_processor"]} == set(SUPPORTED_PROCESSORS)
    assert report["reconciliation_conservation_verified"] is True
    assert report["clearing_journal_balanced"] is True


def test_randomized_50_trial_conservation_and_journal_fuzz() -> None:
    """50-trial deterministic fuzz testing exact penny conservation & double-entry balance."""
    for seed in range(1, 51):
        rng = random.Random(seed * 7919)
        n_batches = rng.randint(0, 12)
        batches: list[dict[str, Any]] = []
        deposits: list[dict[str, Any]] = []

        for idx in range(n_batches):
            proc = rng.choice(SUPPORTED_PROCESSORS)
            gross_c = rng.randint(0, 500_000)
            refunds_c = rng.randint(0, 120_000)
            fees_c = rng.randint(0, 40_000)
            cb_c = rng.randint(0, 25_000)
            ship_c = rng.randint(0, 30_000)
            res_held_c = rng.randint(0, 60_000)
            res_rel_c = rng.randint(0, 60_000)
            exp_c = gross_c - refunds_c - fees_c - cb_c - ship_c - res_held_c + res_rel_c
            pid = f"PAY-{seed:02d}-{idx:02d}"

            batches.append(
                {
                    "payout_id": pid,
                    "processor": proc,
                    "settlement_date": f"2026-11-{(idx % 28) + 1:02d}",
                    "order_count": rng.randint(0, 150),
                    "gross_sales_usd": gross_c / 100.0,
                    "refunds_usd": refunds_c / 100.0,
                    "processor_fees_usd": fees_c / 100.0,
                    "chargebacks_usd": cb_c / 100.0,
                    "shipping_labels_usd": ship_c / 100.0,
                    "reserve_held_usd": res_held_c / 100.0,
                    "reserve_released_usd": res_rel_c / 100.0,
                    "citation": f"[payout:{idx + 2}]",
                }
            )

            mode = rng.choice(["exact_id", "pass2_match", "short", "over", "split", "in_transit"])
            if mode == "exact_id" and exp_c >= 0:
                deposits.append(
                    {
                        "deposit_id": f"DEP-{seed:02d}-{idx:02d}",
                        "payout_id": pid,
                        "processor": proc,
                        "deposit_date": f"2026-11-{(idx % 28) + 1:02d}",
                        "amount_usd": exp_c / 100.0,
                        "citation": f"[bank:{len(deposits) + 2}]",
                    }
                )
            elif mode == "pass2_match" and exp_c >= 0:
                deposits.append(
                    {
                        "deposit_id": f"DEP-P2-{seed:02d}-{idx:02d}",
                        "payout_id": None,
                        "processor": proc,
                        "deposit_date": f"2026-11-{(idx % 28) + 1:02d}",
                        "amount_usd": exp_c / 100.0,
                        "citation": f"[bank:{len(deposits) + 2}]",
                    }
                )
            elif mode == "short" and exp_c > 100:
                short_amt = max(0, exp_c - rng.randint(1, exp_c))
                deposits.append(
                    {
                        "deposit_id": f"DEP-SH-{seed:02d}-{idx:02d}",
                        "payout_id": pid,
                        "processor": proc,
                        "amount_usd": short_amt / 100.0,
                        "citation": f"[bank:{len(deposits) + 2}]",
                    }
                )
            elif mode == "over":
                over_amt = max(0, exp_c) + rng.randint(1, 25_000)
                deposits.append(
                    {
                        "deposit_id": f"DEP-OV-{seed:02d}-{idx:02d}",
                        "payout_id": pid,
                        "processor": proc,
                        "amount_usd": over_amt / 100.0,
                        "citation": f"[bank:{len(deposits) + 2}]",
                    }
                )
            elif mode == "split" and exp_c >= 2:
                part1 = rng.randint(1, exp_c - 1)
                part2 = exp_c - part1
                deposits.append(
                    {
                        "deposit_id": f"DEP-SP1-{seed:02d}-{idx:02d}",
                        "payout_id": pid,
                        "processor": proc,
                        "amount_usd": part1 / 100.0,
                    }
                )
                deposits.append(
                    {
                        "deposit_id": f"DEP-SP2-{seed:02d}-{idx:02d}",
                        "payout_id": pid,
                        "processor": proc,
                        "amount_usd": part2 / 100.0,
                    }
                )

        # Add 0..4 orphaned bank deposits
        for u_idx in range(rng.randint(0, 4)):
            deposits.append(
                {
                    "deposit_id": f"DEP-UNK-{seed:02d}-{u_idx:02d}",
                    "payout_id": rng.choice([None, f"PAY-GHOST-{u_idx}"]),
                    "processor": rng.choice(SUPPORTED_PROCESSORS),
                    "amount_usd": rng.randint(100, 75_000) / 100.0,
                }
            )

        rng.shuffle(deposits)
        b_snap = copy.deepcopy(batches)
        d_snap = copy.deepcopy(deposits)

        rep = reconcile_payouts(batches, deposits, shop=f"FuzzShop-{seed}")

        # Non-mutation
        assert batches == b_snap
        assert deposits == d_snap

        # All 4 global conservation invariants
        assert rep["reconciliation_conservation_verified"] is True
        assert (
            sum(b["expected_payout_cents"] for b in rep["batches"])
            == rep["total_expected_payout_cents"]
        )
        assert (
            sum(b["bank_deposited_cents"] for b in rep["batches"]) + rep["unmatched_deposits_cents"]
            == rep["total_bank_deposited_cents"]
        )
        assert (
            rep["total_bank_deposited_cents"] - rep["total_expected_payout_cents"]
            == rep["net_variance_cents"]
        )
        assert (
            sum(b["variance_cents"] for b in rep["batches"]) + rep["unmatched_deposits_cents"]
            == rep["net_variance_cents"]
        )

        # By-processor conservation
        assert sum(p["expected_payout_cents"] for p in rep["by_processor"]) == rep["total_expected_payout_cents"]
        assert sum(p["bank_deposited_cents"] for p in rep["by_processor"]) == rep["total_bank_deposited_cents"]
        assert sum(p["variance_cents"] for p in rep["by_processor"]) == rep["net_variance_cents"]
        assert sum(p["reserve_net_held_cents"] for p in rep["by_processor"]) == rep["total_reserve_net_held_cents"]

        # Balanced double-entry clearing journal
        journal = rep["clearing_journal"]
        assert rep["clearing_journal_balanced"] is True
        assert journal["balanced"] is True
        assert journal["debits_cents"] == journal["credits_cents"]
        assert sum(e["debit_cents"] for e in journal["entries"]) == journal["debits_cents"]
        assert sum(e["credit_cents"] for e in journal["entries"]) == journal["credits_cents"]
        assert journal["imbalance_cents"] == 0

        # Both renderers succeed cleanly
        assert render_payouts_terminal(rep)
        assert render_payouts_markdown(rep)


# ---------------------------------------------------------------------------
# 7. Terminal & Markdown Renderers, Sanitization & Resilience
# ---------------------------------------------------------------------------


def test_terminal_and_markdown_renderers_demo_sanitization_and_resilience() -> None:
    demo = make_demo_payout_dataset(seed=42, shop="Pipe | Shop\nLine2")
    report = reconcile_payouts(demo)
    assert report["shop"] == "Pipe | Shop Line2"

    term = render_payouts_terminal(report)
    md = render_payouts_markdown(report)

    for expected_token in (
        "payouts-1.0",
        "DISCREPANCY_FOUND",
        "$22,770.00",
        "$19,595.56",
        "$16,551.91",
        "-$3,043.65",
        "$47.50",
        "$3,180.40",
        "$184.25",
        "$410.00",
        "$23,164.25",
        "PAY-SHP-001",
        "PAY-STR-002",
        "PAY-PPL-003",
        "PAY-SHP-004",
        "PAY-AMZ-005",
        "DEP-UNK-901",
        "[payout:4]",
        "[bank:6]",
        "[payout:refunds_chargebacks]",
        "VERIFIED",
        "BALANCED",
    ):
        assert expected_token in term, f"Missing {expected_token!r} in terminal output"
        assert expected_token in md, f"Missing {expected_token!r} in markdown output"

    # Markdown escapes pipes and keeps headers single-line
    assert "Pipe \\| Shop Line2" in md
    assert "\nLine2" not in md
    assert "\nLine2" not in term

    # Renderers are resilient on empty/minimal dicts
    assert "NO_DATA" in render_payouts_terminal({})
    assert "NO_DATA" in render_payouts_markdown({})


def test_duplicate_payout_id_batches_deterministic_one_to_one() -> None:
    batches = [
        {"payout_id": "PAY-SAME", "processor": "stripe", "gross_sales_usd": 100.00},
        {"payout_id": "PAY-SAME", "processor": "stripe", "gross_sales_usd": 200.00},
    ]
    deposits = [
        {"deposit_id": "DEP-A", "payout_id": "PAY-SAME", "processor": "stripe", "amount_usd": 100.00},
        {"deposit_id": "DEP-B", "payout_id": "PAY-SAME", "processor": "stripe", "amount_usd": 200.00},
    ]
    report = reconcile_payouts(batches, deposits)
    assert report["status"] == "RECONCILED"
    assert report["matched_count"] == 2
    assert report["batches"][0]["matched_deposit_ids"] == ["DEP-A"]
    assert report["batches"][1]["matched_deposit_ids"] == ["DEP-B"]
    assert report["reconciliation_conservation_verified"] is True
    assert report["clearing_journal_balanced"] is True

