"""Comprehensive unit tests for Subscription & Recurring Revenue Engine (`subscription_metrics.py`)."""
from __future__ import annotations

import ast
import copy
import math
import random
import sys
from pathlib import Path
from typing import Any

import pytest

from omni_one.packs import subscription_metrics
from omni_one.packs.subscription_metrics import (
    HEALTH_STATUSES,
    SUBSCRIPTION_SCHEMA_VERSION,
    SUBSCRIPTION_STATUSES,
    analyze_subscriptions,
    make_demo_subscription_ledger,
    render_subscriptions_markdown,
    render_subscriptions_terminal,
)

# ---------------------------------------------------------------------------
# 1. Public API, Constants, Stdlib-Only & Typing Contract
# ---------------------------------------------------------------------------


def test_public_api_constants_stdlib_only_and_zero_type_ignore() -> None:
    assert SUBSCRIPTION_SCHEMA_VERSION == "subscriptions-1.0"
    assert set(SUBSCRIPTION_STATUSES) == {
        "ACTIVE",
        "NEW",
        "EXPANDED",
        "CONTRACTED",
        "REACTIVATED",
        "CHURNED",
        "DUNNING",
        "PAUSED",
    }
    assert set(HEALTH_STATUSES) == {
        "NO_DATA",
        "HYPERGROWTH",
        "HEALTHY",
        "STABLE",
        "CHURN_ALERT",
        "CONTRACTION_RISK",
    }
    assert {
        "SUBSCRIPTION_SCHEMA_VERSION",
        "make_demo_subscription_ledger",
        "analyze_subscriptions",
        "render_subscriptions_terminal",
        "render_subscriptions_markdown",
    }.issubset(set(subscription_metrics.__all__))

    src_path = Path(subscription_metrics.__file__).resolve()
    src_text = src_path.read_text(encoding="utf-8")

    # Zero `# type: ignore` and zero Python 3.11+ `datetime.UTC` / deprecated `utcnow`
    assert "type: ignore" not in src_text
    assert "datetime.UTC" not in src_text
    assert "utcnow" not in src_text

    # Pure Python stdlib only (zero third-party dependencies)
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
# 2. Demo Ledger Determinism, Exact Waterfall Conservation & Verified Metrics
# ---------------------------------------------------------------------------


def test_demo_ledger_determinism_structure_and_alternate_seed() -> None:
    ledger = make_demo_subscription_ledger(seed=42, shop="Roast & Craft Co")
    assert ledger == make_demo_subscription_ledger(seed=42, shop="Roast & Craft Co")
    assert 12 <= len(ledger) <= 15
    assert len(ledger) == 15

    plans_seen = {row["plan"] for row in ledger}
    assert plans_seen == {
        "Starter Box ($29/mo)",
        "Roaster Reserve ($59/mo)",
        "Studio Wholesale ($149/mo)",
    }

    statuses_seen = {row["status"] for row in ledger}
    assert {
        "ACTIVE",
        "NEW",
        "EXPANDED",
        "CONTRACTED",
        "REACTIVATED",
        "CHURNED",
        "DUNNING",
    }.issubset(statuses_seen)

    dunning_rows = [row for row in ledger if row["status"] == "DUNNING"]
    assert 2 <= len(dunning_rows) <= 3
    assert [row["citation"] for row in ledger] == [f"[subs:{i}]" for i in range(2, 17)]

    # Positional argument call signature matches required public API
    pos_ledger = make_demo_subscription_ledger(42, "Roast & Craft Co")
    assert pos_ledger == ledger

    # Alternate seed is deterministic and distinct from seed=42
    alt = make_demo_subscription_ledger(seed=99, shop="Roast & Craft Co")
    assert alt == make_demo_subscription_ledger(seed=99, shop="Roast & Craft Co")
    assert alt != ledger
    alt_report = analyze_subscriptions(alt)
    assert alt_report["mrr_conservation_verified"] is True


def test_demo_exact_waterfall_kpis_retention_and_ltv() -> None:
    ledger = make_demo_subscription_ledger(seed=42, shop="Roast & Craft Co")
    report = analyze_subscriptions(ledger)
    # Deterministic idempotency
    assert report == analyze_subscriptions(ledger)

    assert report["schema_version"] == SUBSCRIPTION_SCHEMA_VERSION
    assert report["shop"] == "Roast & Craft Co"
    assert report["period_label"] == "2026-11"
    assert report["gross_margin_pct"] == 65.0
    assert report["deterministic"] is True
    assert report["offline"] is True
    assert report["free"] is True

    # Exact integer-cent MRR waterfall
    assert report["starting_mrr_cents"] == 85800
    assert report["starting_mrr_usd"] == 858.0
    assert report["new_mrr_cents"] == 8800
    assert report["new_mrr_usd"] == 88.0
    assert report["expansion_mrr_cents"] == 12000
    assert report["expansion_mrr_usd"] == 120.0
    assert report["reactivation_mrr_cents"] == 5900
    assert report["reactivation_mrr_usd"] == 59.0
    assert report["contraction_mrr_cents"] == 3000
    assert report["contraction_mrr_usd"] == 30.0
    assert report["churned_mrr_cents"] == 2900
    assert report["churned_mrr_usd"] == 29.0
    assert report["net_new_mrr_cents"] == 20800
    assert report["net_new_mrr_usd"] == 208.0
    assert report["ending_mrr_cents"] == 106600
    assert report["ending_mrr_usd"] == 1066.0

    # Exact conservation identity & ARR == ending_mrr * 12
    assert report["mrr_conservation_verified"] is True
    assert (
        report["starting_mrr_cents"]
        + report["new_mrr_cents"]
        + report["expansion_mrr_cents"]
        + report["reactivation_mrr_cents"]
        - report["contraction_mrr_cents"]
        - report["churned_mrr_cents"]
        == report["ending_mrr_cents"]
    )
    assert report["arr_cents"] == report["ending_mrr_cents"] * 12 == 1279200
    assert report["arr_usd"] == 12792.0

    # Retention & efficiency KPIs
    assert report["grr_pct"] == 93.12
    assert report["nrr_pct"] == 113.99
    assert 0.0 <= report["grr_pct"] <= 100.0
    assert report["grr_pct"] <= report["nrr_pct"]
    assert report["revenue_churn_pct"] == 6.88
    assert report["logo_churn_pct"] == 8.33
    assert report["quick_ratio"] == 4.53
    assert report["status"] == "HYPERGROWTH"

    # Subscriber counts & exact count conservation
    assert report["starting_subscribers"] == 12
    assert report["active_subscribers"] == 14
    assert report["new_subscribers"] == 2
    assert report["reactivated_subscribers"] == 1
    assert report["churned_subscribers"] == 1
    assert report["dunning_subscribers"] == 3
    assert (
        report["starting_subscribers"]
        + report["new_subscribers"]
        + report["reactivated_subscribers"]
        - report["churned_subscribers"]
        == report["active_subscribers"]
    )

    # Unit economics: ARPU & Implied LTV
    assert report["arpu_cents"] == 7614
    assert report["arpu_usd"] == 76.14
    assert report["implied_ltv_cents"] == 71935
    assert report["implied_ltv_usd"] == 719.35


def test_demo_dunning_recovery_queue_ordering_citations_and_annual_value() -> None:
    report = analyze_subscriptions(make_demo_subscription_ledger(seed=42))
    assert report["dunning_at_risk_mrr_cents"] == 23700
    assert report["dunning_at_risk_mrr_usd"] == 237.0
    assert report["dunning_at_risk_arr_cents"] == 284400
    assert report["dunning_at_risk_arr_usd"] == 2844.0

    queue = report["dunning_recovery_queue"]
    assert len(queue) == 3
    assert [item["subscriber_id"] for item in queue] == ["SUB-1013", "SUB-1014", "SUB-1015"]
    assert [item["mrr_cents"] for item in queue] == [14900, 5900, 2900]
    assert [item["annual_value_usd"] for item in queue] == [1788.0, 708.0, 348.0]
    assert [item["citation"] for item in queue] == ["[subs:14]", "[subs:15]", "[subs:16]"]
    assert queue[0]["action"].startswith("URGENT:")
    assert queue[1]["action"].startswith("HIGH:")
    assert queue[2]["action"].startswith("STANDARD:")
    assert sum(item["mrr_cents"] for item in queue) == report["dunning_at_risk_mrr_cents"]


def test_dunning_queue_tie_break_by_subscriber_id() -> None:
    rows = [
        {
            "subscriber_id": "SUB-Z",
            "plan": "Roaster Reserve ($59/mo)",
            "status": "DUNNING",
            "prev_mrr_usd": 59.0,
            "curr_mrr_usd": 59.0,
            "failed_payment_attempts": 2,
            "days_past_due": 5,
            "citation": "[subs:2]",
        },
        {
            "subscriber_id": "SUB-A",
            "plan": "Roaster Reserve ($59/mo)",
            "status": "DUNNING",
            "prev_mrr_usd": 59.0,
            "curr_mrr_usd": 59.0,
            "failed_payment_attempts": 1,
            "days_past_due": 2,
            "citation": "[subs:3]",
        },
        {
            "subscriber_id": "SUB-M",
            "plan": "Studio Wholesale ($149/mo)",
            "status": "DUNNING",
            "prev_mrr_usd": 149.0,
            "curr_mrr_usd": 149.0,
            "failed_payment_attempts": 3,
            "days_past_due": 12,
            "citation": "[subs:4]",
        },
    ]
    report = analyze_subscriptions(rows)
    assert [item["subscriber_id"] for item in report["dunning_recovery_queue"]] == [
        "SUB-M",
        "SUB-A",
        "SUB-Z",
    ]
    for item in report["dunning_recovery_queue"]:
        assert item["annual_value_usd"] == round(item["mrr_usd"] * 12, 2)


def test_by_plan_sorted_breakdown_and_totals() -> None:
    report = analyze_subscriptions(make_demo_subscription_ledger(seed=42))
    by_plan = report["by_plan"]
    assert [p["plan"] for p in by_plan] == [
        "Studio Wholesale ($149/mo)",
        "Roaster Reserve ($59/mo)",
        "Starter Box ($29/mo)",
    ]
    assert [p["active_count"] for p in by_plan] == [4, 6, 4]
    assert [p["mrr_cents"] for p in by_plan] == [59600, 35400, 11600]
    assert [p["mrr_usd"] for p in by_plan] == [596.0, 354.0, 116.0]
    assert [p["share_pct"] for p in by_plan] == [55.91, 33.21, 10.88]
    assert sum(p["mrr_cents"] for p in by_plan) == report["ending_mrr_cents"]
    assert sum(p["active_count"] for p in by_plan) == report["active_subscribers"]


# ---------------------------------------------------------------------------
# 3. Core Edge Regimes: Empty, Zero Churn, 100% Churn, Pure Expansion, Statuses
# ---------------------------------------------------------------------------


def test_empty_ledger_list_and_dict_wrappers_return_no_data() -> None:
    for payload in ([], {}, {"subscriptions": []}, {"records": []}):
        report = analyze_subscriptions(payload, shop="Quiet Roasters", period_label="2026-12")
        assert report["status"] == "NO_DATA"
        assert report["shop"] == "Quiet Roasters"
        assert report["period_label"] == "2026-12"
        assert report["starting_mrr_cents"] == 0
        assert report["ending_mrr_cents"] == 0
        assert report["arr_cents"] == 0
        assert report["net_new_mrr_cents"] == 0
        assert report["mrr_conservation_verified"] is True
        assert report["grr_pct"] == 100.0
        assert report["nrr_pct"] == 100.0
        assert report["logo_churn_pct"] == 0.0
        assert report["revenue_churn_pct"] == 0.0
        assert report["quick_ratio"] is None
        assert report["active_subscribers"] == 0
        assert report["arpu_cents"] == 0
        assert report["implied_ltv_cents"] == 0
        assert report["dunning_at_risk_mrr_cents"] == 0
        assert report["dunning_recovery_queue"] == []
        assert report["by_plan"] == []


def test_zero_churn_quick_ratio_is_none_and_ltv_floor_is_finite() -> None:
    rows = [
        {
            "subscriber_id": "S-1",
            "plan": "Roaster Reserve ($59/mo)",
            "status": "ACTIVE",
            "prev_mrr_usd": 59.0,
            "curr_mrr_usd": 59.0,
        },
        {
            "subscriber_id": "S-2",
            "plan": "Starter Box ($29/mo)",
            "status": "NEW",
            "prev_mrr_usd": 0.0,
            "curr_mrr_usd": 29.0,
        },
    ]
    report = analyze_subscriptions(rows, gross_margin_pct=80.0)
    assert report["mrr_conservation_verified"] is True
    assert report["quick_ratio"] is None
    assert report["grr_pct"] == 100.0
    assert report["nrr_pct"] == 100.0
    assert report["revenue_churn_pct"] == 0.0
    assert report["logo_churn_pct"] == 0.0
    assert report["ending_mrr_cents"] == 8800
    assert report["arr_cents"] == 8800 * 12
    # ARPU = $44.00, 80% GM, 1.0% churn floor => LTV = 4400 * 80 / 1 = 352000 cents ($3,520.00)
    assert report["arpu_cents"] == 4400
    assert report["implied_ltv_cents"] == 352000
    assert report["implied_ltv_usd"] == 3520.0
    assert math.isfinite(report["implied_ltv_usd"])
    assert report["status"] == "HEALTHY"


def test_full_100_percent_churn_grr_zero_and_churn_alert() -> None:
    rows = [
        {
            "subscriber_id": "S-1",
            "plan": "Studio Wholesale ($149/mo)",
            "status": "CHURNED",
            "prev_mrr_usd": 149.0,
            "curr_mrr_usd": 0.0,
        },
        {
            "subscriber_id": "S-2",
            "plan": "Starter Box ($29/mo)",
            "status": "CHURNED",
            "prev_mrr_usd": 29.0,
            "curr_mrr_usd": 0.0,
        },
    ]
    report = analyze_subscriptions(rows)
    assert report["mrr_conservation_verified"] is True
    assert report["starting_mrr_cents"] == 17800
    assert report["churned_mrr_cents"] == 17800
    assert report["ending_mrr_cents"] == 0
    assert report["arr_cents"] == 0
    assert report["grr_pct"] == 0.0
    assert report["nrr_pct"] == 0.0
    assert report["revenue_churn_pct"] == 100.0
    assert report["logo_churn_pct"] == 100.0
    assert report["quick_ratio"] == 0.0
    assert report["active_subscribers"] == 0
    assert report["arpu_cents"] == 0
    assert report["implied_ltv_cents"] == 0
    assert report["status"] == "CHURN_ALERT"


def test_pure_expansion_nrr_above_100_and_grr_capped_at_100() -> None:
    rows = [
        {
            "subscriber_id": "S-1",
            "plan": "Studio Wholesale ($149/mo)",
            "status": "EXPANDED",
            "prev_mrr_usd": 59.0,
            "curr_mrr_usd": 149.0,
        },
        {
            "subscriber_id": "S-2",
            "plan": "Roaster Reserve ($59/mo)",
            "status": "ACTIVE",
            "prev_mrr_usd": 59.0,
            "curr_mrr_usd": 59.0,
        },
    ]
    report = analyze_subscriptions(rows)
    assert report["mrr_conservation_verified"] is True
    assert report["starting_mrr_cents"] == 11800
    assert report["expansion_mrr_cents"] == 9000
    assert report["ending_mrr_cents"] == 20800
    assert report["grr_pct"] == 100.0
    assert report["nrr_pct"] == 176.27
    assert report["nrr_pct"] > 100.0
    assert report["grr_pct"] <= report["nrr_pct"]
    assert report["quick_ratio"] is None
    assert report["status"] == "HYPERGROWTH"


def test_all_remaining_health_status_regimes_stable_healthy_contraction_risk() -> None:
    # CONTRACTION_RISK: modest contraction (GRR = 92%, NRR = 92%, net_new < 0)
    contraction_rows = [
        {"subscriber_id": "C-1", "plan": "Pro", "status": "ACTIVE", "prev_mrr_usd": 900.0, "curr_mrr_usd": 900.0},
        {"subscriber_id": "C-2", "plan": "Pro", "status": "CONTRACTED", "prev_mrr_usd": 100.0, "curr_mrr_usd": 20.0},
    ]
    rep_contraction = analyze_subscriptions(contraction_rows)
    assert rep_contraction["grr_pct"] == 92.0
    assert rep_contraction["nrr_pct"] == 92.0
    assert rep_contraction["status"] == "CONTRACTION_RISK"
    assert rep_contraction["mrr_conservation_verified"] is True

    # STABLE: flat retained cohort (GRR = 100%, NRR = 100%, net_new == 0)
    stable_rows = [
        {"subscriber_id": "ST-1", "plan": "Core", "status": "ACTIVE", "prev_mrr_usd": 500.0, "curr_mrr_usd": 500.0},
    ]
    rep_stable = analyze_subscriptions(stable_rows)
    assert rep_stable["grr_pct"] == 100.0
    assert rep_stable["nrr_pct"] == 100.0
    assert rep_stable["net_new_mrr_cents"] == 0
    assert rep_stable["status"] == "STABLE"

    # HEALTHY: solid retention (GRR = 95%, NRR = 98%, QR = 2.60, net_new > 0)
    healthy_rows = [
        {"subscriber_id": "H-1", "plan": "Core", "status": "ACTIVE", "prev_mrr_usd": 900.0, "curr_mrr_usd": 900.0},
        {"subscriber_id": "H-2", "plan": "Core", "status": "EXPANDED", "prev_mrr_usd": 50.0, "curr_mrr_usd": 80.0},
        {"subscriber_id": "H-3", "plan": "Core", "status": "CHURNED", "prev_mrr_usd": 50.0, "curr_mrr_usd": 0.0},
        {"subscriber_id": "H-4", "plan": "Core", "status": "NEW", "prev_mrr_usd": 0.0, "curr_mrr_usd": 100.0},
    ]
    rep_healthy = analyze_subscriptions(healthy_rows)
    assert rep_healthy["grr_pct"] == 95.0
    assert rep_healthy["nrr_pct"] == 98.0
    assert rep_healthy["quick_ratio"] == 2.6
    assert rep_healthy["status"] == "HEALTHY"


def test_churned_status_forces_zero_ending_and_paused_accounts_reconcile() -> None:
    rows = [
        # Even if caller leaves stale curr_mrr_usd on a CHURNED row, ending contribution is forced to 0
        {
            "subscriber_id": "CH-STALE",
            "plan": "Starter Box ($29/mo)",
            "status": "CHURNED",
            "prev_mrr_usd": 29.0,
            "curr_mrr_usd": 29.0,
        },
        # Newly paused subscriber transitions from $59 -> $0
        {
            "subscriber_id": "P-NEW",
            "plan": "Roaster Reserve ($59/mo)",
            "status": "PAUSED",
            "prev_mrr_usd": 59.0,
            "curr_mrr_usd": 0.0,
        },
        # Already paused subscriber stays $0 -> $0
        {
            "subscriber_id": "P-OLD",
            "plan": "Starter Box ($29/mo)",
            "status": "PAUSED",
            "prev_mrr_usd": 0.0,
            "curr_mrr_usd": 0.0,
        },
        # Active retained subscriber
        {
            "subscriber_id": "A-1",
            "plan": "Studio Wholesale ($149/mo)",
            "status": "ACTIVE",
            "prev_mrr_usd": 149.0,
            "curr_mrr_usd": 149.0,
        },
    ]
    report = analyze_subscriptions(rows)
    assert report["mrr_conservation_verified"] is True
    assert report["starting_mrr_cents"] == 23700
    assert report["churned_mrr_cents"] == 8800
    assert report["ending_mrr_cents"] == 14900
    assert report["active_subscribers"] == 1
    assert report["churned_subscribers"] == 2
    by_id = {r["subscriber_id"]: r for r in report["subscribers"]}
    assert by_id["CH-STALE"]["curr_mrr_cents"] == 0
    assert by_id["CH-STALE"]["waterfall_bucket"] == "CHURN"
    assert by_id["P-OLD"]["waterfall_bucket"] == "INACTIVE"


def test_reactivated_vs_new_separation_and_status_inference() -> None:
    rows = [
        {
            "subscriber_id": "R-1",
            "plan": "Pro",
            "status": "REACTIVATED",
            "prev_mrr_usd": 0.0,
            "curr_mrr_usd": 50.0,
        },
        # Omitted status fields -> inferred cleanly from prev/curr and days_past_due
        {
            "subscriber_id": "N-1",
            "plan": "Pro",
            "prev_mrr_usd": 0.0,
            "curr_mrr_usd": 100.0,
        },
        {
            "subscriber_id": "D-1",
            "plan": "Pro",
            "prev_mrr_usd": 100.0,
            "curr_mrr_usd": 100.0,
            "days_past_due": 4,
            "failed_payment_attempts": 1,
        },
    ]
    report = analyze_subscriptions(rows)
    assert report["mrr_conservation_verified"] is True
    assert report["new_mrr_cents"] == 10000
    assert report["reactivation_mrr_cents"] == 5000
    assert report["new_subscribers"] == 1
    assert report["reactivated_subscribers"] == 1
    assert report["dunning_subscribers"] == 1
    assert report["dunning_at_risk_mrr_cents"] == 10000
    by_id = {r["subscriber_id"]: r for r in report["subscribers"]}
    assert by_id["N-1"]["status"] == "NEW"
    assert by_id["D-1"]["status"] == "DUNNING"


# ---------------------------------------------------------------------------
# 4. Dict Wrappers, Non-Mutation, Precision, Order-Invariance & Fuzz Proof
# ---------------------------------------------------------------------------


def test_dict_wrapper_inputs_and_shop_period_precedence() -> None:
    rows = make_demo_subscription_ledger(seed=42, shop="Row Shop")

    wrap_subs = {"subscriptions": rows, "shop": "Wrapper Coffee", "period_label": "2026-10"}
    wrap_recs = {"records": rows, "shop": "Wrapper Coffee", "period_label": "2026-10"}

    r1 = analyze_subscriptions(wrap_subs)
    r2 = analyze_subscriptions(wrap_recs)
    assert r1 == r2
    assert r1["shop"] == "Wrapper Coffee"
    assert r1["period_label"] == "2026-10"
    assert r1["ending_mrr_cents"] == 106600

    # Explicit kwargs override wrapper metadata
    r3 = analyze_subscriptions(wrap_subs, shop="Explicit Override", period_label="2027-01")
    assert r3["shop"] == "Explicit Override"
    assert r3["period_label"] == "2027-01"


def test_pure_sidecar_non_mutation_of_caller_inputs_and_report() -> None:
    rows = make_demo_subscription_ledger(seed=42, shop="Bean | Craft")
    wrapper = {"subscriptions": copy.deepcopy(rows), "shop": "Bean | Craft"}
    rows_before = copy.deepcopy(rows)
    wrapper_before = copy.deepcopy(wrapper)

    rep_list = analyze_subscriptions(rows)
    rep_wrap = analyze_subscriptions(wrapper)
    assert rows == rows_before
    assert wrapper == wrapper_before

    rep_before = copy.deepcopy(rep_list)
    _ = render_subscriptions_terminal(rep_list)
    _ = render_subscriptions_markdown(rep_list)
    assert rep_list == rep_before
    assert rep_wrap["ending_mrr_cents"] == rep_list["ending_mrr_cents"]


def test_exact_cent_precision_float_traps_and_cents_input() -> None:
    # Classic IEEE-754 float trap values: 0.1 + 0.2, 29.99, 19.995 (ROUND_HALF_UP -> 20.00)
    rows = [
        {
            "subscriber_id": "F-1",
            "plan": "Tier A",
            "status": "EXPANDED",
            "prev_mrr_usd": 0.10,
            "curr_mrr_usd": 0.30,
        },
        {
            "subscriber_id": "F-2",
            "plan": "Tier B",
            "status": "NEW",
            "prev_mrr_usd": 0.0,
            "curr_mrr_usd": 19.995,  # ROUND_HALF_UP -> $20.00 (2000 cents)
        },
        {
            "subscriber_id": "F-3",
            "plan": "Tier C",
            "status": "ACTIVE",
            "prev_mrr_cents": 2999,
            "curr_mrr_cents": 2999,
        },
    ]
    report = analyze_subscriptions(rows)
    assert report["mrr_conservation_verified"] is True
    assert report["starting_mrr_cents"] == 3009
    assert report["expansion_mrr_cents"] == 20
    assert report["new_mrr_cents"] == 2000
    assert report["ending_mrr_cents"] == 5029
    assert report["ending_mrr_usd"] == 50.29
    assert report["arr_cents"] == 5029 * 12


def test_order_invariance_and_randomized_conservation_invariants() -> None:
    ledger = make_demo_subscription_ledger(seed=42)
    shuffled = list(reversed(ledger))
    r_orig = analyze_subscriptions(ledger)
    r_shuf = analyze_subscriptions(shuffled)

    for key in (
        "starting_mrr_cents",
        "ending_mrr_cents",
        "new_mrr_cents",
        "expansion_mrr_cents",
        "reactivation_mrr_cents",
        "contraction_mrr_cents",
        "churned_mrr_cents",
        "net_new_mrr_cents",
        "arr_cents",
        "grr_pct",
        "nrr_pct",
        "logo_churn_pct",
        "revenue_churn_pct",
        "quick_ratio",
        "arpu_cents",
        "implied_ltv_cents",
        "dunning_at_risk_mrr_cents",
        "dunning_recovery_queue",
        "by_plan",
        "status",
    ):
        assert r_orig[key] == r_shuf[key], f"Order-invariance mismatch on {key}"

    # 80 randomized subscription ledgers: exact conservation + ARR + GRR/NRR bounds
    rng = random.Random(202612)
    plans = ("Starter ($29)", "Growth ($79)", "Scale ($199)")
    for _ in range(80):
        n = rng.randint(1, 20)
        rand_rows: list[dict[str, Any]] = []
        for i in range(n):
            prev_v = rng.choice([0.0, 29.0, 59.99, 79.0, 149.50, 199.0])
            curr_v = rng.choice([0.0, 29.0, 59.99, 79.0, 149.50, 199.0])
            st = rng.choice(SUBSCRIPTION_STATUSES)
            rand_rows.append(
                {
                    "subscriber_id": f"RAND-{i:03d}",
                    "plan": rng.choice(plans),
                    "status": st,
                    "prev_mrr_usd": prev_v,
                    "curr_mrr_usd": curr_v,
                    "failed_payment_attempts": rng.randint(0, 4) if st == "DUNNING" else 0,
                    "days_past_due": rng.randint(1, 15) if st == "DUNNING" else 0,
                    "months_active": rng.randint(0, 24),
                }
            )
        rep = analyze_subscriptions(rand_rows, gross_margin_pct=rng.choice([35.0, 65.0, 85.0]))
        assert rep["mrr_conservation_verified"] is True
        assert rep["arr_cents"] == rep["ending_mrr_cents"] * 12
        assert 0.0 <= rep["grr_pct"] <= 100.0
        assert rep["grr_pct"] <= rep["nrr_pct"]
        assert rep["status"] in HEALTH_STATUSES
        if rep["quick_ratio"] is not None:
            assert math.isfinite(rep["quick_ratio"])
            assert rep["quick_ratio"] >= 0.0
        assert sum(p["mrr_cents"] for p in rep["by_plan"]) == rep["ending_mrr_cents"]
        assert (
            sum(d["mrr_cents"] for d in rep["dunning_recovery_queue"])
            == rep["dunning_at_risk_mrr_cents"]
        )


# ---------------------------------------------------------------------------
# 5. Strict Validation & Rejection of NaN / Inf / Negative / Out-of-Range Inputs
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_margin",
    [0.0, -5.0, 100.01, float("nan"), float("inf"), float("-inf"), True, False, "bad"],
)
def test_invalid_gross_margin_raises_value_error(bad_margin: Any) -> None:
    with pytest.raises(ValueError):
        analyze_subscriptions([], gross_margin_pct=bad_margin)


@pytest.mark.parametrize(
    "bad_row",
    [
        {"subscriber_id": "B1", "prev_mrr_usd": float("nan"), "curr_mrr_usd": 29.0},
        {"subscriber_id": "B2", "prev_mrr_usd": float("inf"), "curr_mrr_usd": 29.0},
        {"subscriber_id": "B3", "prev_mrr_usd": 29.0, "curr_mrr_usd": float("-inf")},
        {"subscriber_id": "B4", "prev_mrr_usd": -1.0, "curr_mrr_usd": 29.0},
        {"subscriber_id": "B5", "prev_mrr_usd": 29.0, "curr_mrr_usd": -0.01},
        {"subscriber_id": "B6", "prev_mrr_usd": True, "curr_mrr_usd": 29.0},
        {"subscriber_id": "B7", "prev_mrr_usd": 29.0, "curr_mrr_usd": "not-a-number"},
        {"subscriber_id": "B8", "prev_mrr_usd": 29.0, "curr_mrr_usd": 29.0, "failed_payment_attempts": -1},
        {"subscriber_id": "B9", "prev_mrr_usd": 29.0, "curr_mrr_usd": 29.0, "days_past_due": -2},
        {"subscriber_id": "B10", "prev_mrr_usd": 29.0, "curr_mrr_usd": 29.0, "months_active": 1.5},
        {"subscriber_id": "B11", "prev_mrr_usd": 29.0, "curr_mrr_usd": 29.0, "days_past_due": True},
    ],
)
def test_invalid_row_values_raise_value_error(bad_row: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        analyze_subscriptions([bad_row])


def test_invalid_container_types_raise_value_error() -> None:
    with pytest.raises(ValueError):
        analyze_subscriptions("not-a-list")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        analyze_subscriptions({"subscriptions": "not-a-list"})
    with pytest.raises(ValueError):
        analyze_subscriptions(["not-a-dict"])  # type: ignore[list-item]


# ---------------------------------------------------------------------------
# 6. Sanitization, Summary Contract & Terminal / Markdown Renderers
# ---------------------------------------------------------------------------


def test_single_line_sanitization_and_executive_summary_contract() -> None:
    rows = make_demo_subscription_ledger(seed=42, shop="Coffee\nClub | Lab\r\n")
    rows[0]["plan"] = "Studio\nWholesale | VIP"
    report = analyze_subscriptions(rows, period_label="2026-11\nQ4")

    assert "\n" not in report["shop"]
    assert "\r" not in report["shop"]
    assert report["shop"] == "Coffee Club | Lab"
    assert "\n" not in report["period_label"]
    assert "\n" not in report["summary"]

    # Summary includes MRR, ARR, NRR, GRR, Quick Ratio, and dunning recovery amount
    summary = report["summary"]
    assert "$1,066.00" in summary
    assert "$12,792.00" in summary
    assert "113.99%" in summary
    assert "93.12%" in summary
    assert "4.53x" in summary
    assert "$237.00/mo" in summary


def test_terminal_and_markdown_renderers_rich_and_empty_modes() -> None:
    rows = make_demo_subscription_ledger(seed=42, shop="Craft | Roast Co")
    rows[12]["plan"] = "Studio | Wholesale ($149/mo)"
    report = analyze_subscriptions(rows)

    term = render_subscriptions_terminal(report)
    md = render_subscriptions_markdown(report)

    # Terminal assertions
    assert "OMNI-ONE SUBSCRIPTION & RECURRING REVENUE ENGINE" in term
    assert "Craft | Roast Co" in term
    assert "HYPERGROWTH" in term
    assert "VERIFIED (0c drift)" in term
    assert "MRR WATERFALL" in term
    assert "$1,066.00" in term
    assert "$12,792.00" in term
    assert "REVENUE BY PLAN" in term
    assert "DUNNING RECOVERY QUEUE" in term
    assert "SUB-1013" in term
    assert "[subs:14]" in term
    assert "URGENT:" in term

    # Markdown assertions (including pipe escaping)
    assert "## Omni-One Subscription & Recurring Revenue Engine: Craft \\| Roast Co (2026-11)" in md
    assert "### MRR Waterfall" in md
    assert "### Revenue by Plan" in md
    assert "### Dunning Recovery Queue" in md
    assert "Studio \\| Wholesale ($149/mo)" in md
    assert "`SUB-1013`" in md
    assert "`[subs:14]`" in md
    assert "VERIFIED (`0` cents drift)" in md

    # Empty / NO_DATA renderers
    empty_rep = analyze_subscriptions([])
    empty_term = render_subscriptions_terminal(empty_rep)
    empty_md = render_subscriptions_markdown(empty_rep)
    assert "NO_DATA" in empty_term
    assert "No subscription records provided." in empty_term
    assert "_No subscription records provided._" in empty_md

    # Zero-dunning populated report
    clean_rep = analyze_subscriptions(
        [{"subscriber_id": "OK-1", "plan": "Starter ($29)", "status": "ACTIVE", "prev_mrr_usd": 29.0, "curr_mrr_usd": 29.0}]
    )
    assert "No failed-payment accounts currently in dunning." in render_subscriptions_terminal(clean_rep)
    assert "_No failed-payment accounts currently in dunning._" in render_subscriptions_markdown(clean_rep)
