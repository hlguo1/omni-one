"""Comprehensive unit tests for Privacy-Safe Cohort Retention & RFM/LTV Engine (`cohort_ltv.py`)."""
from __future__ import annotations

import copy
import hashlib
import json
import re
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

import pytest

from omni_one.packs import cohort_ltv
from omni_one.packs.cohort_ltv import (
    COHORT_SCHEMA_VERSION,
    RFM_SEGMENTS,
    analyze_customer_cohorts,
    make_demo_cohort_events,
    pseudonymize_customer,
    render_cohort_markdown,
    render_cohort_terminal,
)
from omni_one.packs.seller_os import ingest_seller_folder, make_seller_demo_folder

_CITATION_ANCHOR_RE = re.compile(r"^\[[^\[\]]+:\d+\]$")
_CUST_HASH_RE = re.compile(r"^cust_[0-9a-f]{12}$")


def _make_order(
    *,
    customer: str,
    date_str: str,
    gmv: Any,
    fees: Any = 0.0,
    shipping: Any = 0.0,
    cogs: Any = None,
    unit_cost: Any = None,
    qty: int = 1,
    product: str = "Ceramic Mug",
    source: str = "orders",
    channel: str = "shopify",
    source_file: str | None = None,
    line: int = 2,
    citation: str | None = None,
    extra_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    sf = source_file or f"{channel}_orders.csv"
    cite = citation if citation is not None else f"[{sf}:{line}] {product} qty{qty} gmv${gmv}"
    md: dict[str, Any] = {
        "channel": channel,
        "date": date_str,
        "product": product,
        "qty": qty,
        "gmv": gmv,
        "fees": fees,
        "shipping": shipping,
        "customer": customer,
        "source_file": sf,
        "line": line,
        "citation": cite,
    }
    if cogs is not None:
        md["cogs"] = cogs
    if unit_cost is not None:
        md["unit_cost"] = unit_cost
    if extra_meta:
        md.update(extra_meta)
    return {
        "timestamp": f"{date_str}T12:00:00Z",
        "source": source,
        "entity_id": f"{source}:{channel}:{line}",
        "value": gmv,
        "metadata": md,
    }


def test_public_api_and_constants_contract() -> None:
    assert COHORT_SCHEMA_VERSION == "cohort-ltv-1.0"
    assert RFM_SEGMENTS == (
        "CHAMPIONS",
        "LOYAL",
        "AT_RISK_WHALE",
        "NEW_PROMISING",
        "ONE_TIME_BUYER",
        "HIBERNATING",
    )
    assert set(cohort_ltv.__all__) == {
        "COHORT_SCHEMA_VERSION",
        "RFM_SEGMENTS",
        "pseudonymize_customer",
        "analyze_customer_cohorts",
        "make_demo_cohort_events",
        "render_cohort_terminal",
        "render_cohort_markdown",
    }


def test_pseudonymize_customer_normalization_and_sha256_contract() -> None:
    expected = "cust_" + hashlib.sha256(b"alice.secret@example.com").hexdigest()[:12]
    assert pseudonymize_customer("alice.secret@example.com") == expected
    assert pseudonymize_customer("  ALICE.SECRET@EXAMPLE.COM  ") == expected
    assert pseudonymize_customer("Bob   SecretName") == pseudonymize_customer("bob secretname")
    assert _CUST_HASH_RE.match(expected)
    assert pseudonymize_customer("alice@example.com") != pseudonymize_customer("bob@example.com")


def test_demo_cohort_history_metrics_retention_and_winback() -> None:
    events = make_demo_cohort_events(seed=42, shop="Linen & Clay")
    assert len(events) == 75

    report = analyze_customer_cohorts(events, shop="Linen & Clay")
    assert report["schema_version"] == COHORT_SCHEMA_VERSION
    assert report["pii_redacted"] is True
    assert report["deterministic"] is True
    assert report["free"] is True
    assert report["offline"] is True
    assert report["shop"] == "Linen & Clay"
    assert report["reference_date"] == "2026-10-28"

    assert report["total_orders"] == 75
    assert report["total_customers"] == 36
    assert report["repeat_customers"] > 0
    assert report["repeat_purchase_rate_pct"] > 0.0
    assert report["orders_per_customer"] > 1.0
    assert report["total_gmv_usd"] > 0.0
    assert report["repeat_gmv_usd"] > 0.0
    assert report["revenue_from_repeat_pct"] > 0.0
    assert report["avg_order_value_usd"] > 0.0
    assert report["avg_ltv_revenue_usd"] > report["avg_order_value_usd"]
    assert report["avg_ltv_gross_profit_usd"] > 0.0
    assert report["cac_usd"] == 18.0
    assert report["ltv_to_cac_ratio"] > 0.0
    assert report["payback_orders"] > 0.0

    # 4 monthly acquisition cohorts sorted chronologically, all with m0 == 100.0%
    cohorts = report["cohorts"]
    assert [c["cohort_month"] for c in cohorts] == ["2026-07", "2026-08", "2026-09", "2026-10"]
    for idx, c in enumerate(cohorts):
        ret = c["retention_by_month_offset"]
        assert ret["m0"] == 100.0
        expected_max_offset = 3 - idx
        for k in range(expected_max_offset + 1):
            assert f"m{k}" in ret
            assert 0.0 <= ret[f"m{k}"] <= 100.0

    # All 6 RFM segments populated in demo
    assert set(report["segments"].keys()) == set(RFM_SEGMENTS)
    assert len(report["segments_ranked"]) == len(RFM_SEGMENTS)
    for seg in RFM_SEGMENTS:
        assert report["segments"][seg]["customer_count"] > 0

    # Win-back targets include AT_RISK_WHALE at the top with verbatim [file:line] citations
    winbacks = report["winback_targets"]
    assert len(winbacks) >= 5
    whales = [w for w in winbacks if w["segment"] == "AT_RISK_WHALE"]
    assert len(whales) == report["segments"]["AT_RISK_WHALE"]["customer_count"]
    assert winbacks[0]["segment"] == "AT_RISK_WHALE"

    # Sorted by historical spend descending
    spends = [w["historical_gmv_usd"] for w in winbacks]
    assert spends == sorted(spends, reverse=True)

    for w in winbacks:
        assert _CUST_HASH_RE.match(w["customer_hash"])
        assert _CITATION_ANCHOR_RE.match(w["citation"])
        assert w["citation"].startswith(("[shopify_orders.csv:", "[etsy_orders.csv:"))
        assert w["estimated_winback_usd"] > 0.0
        assert w["days_since_last_order"] > 45

    # Exact penny sum of estimated_winback_usd == total_winback_opportunity_usd
    expected_winback_sum = sum(Decimal(str(w["estimated_winback_usd"])) for w in winbacks)
    assert Decimal(str(report["total_winback_opportunity_usd"])) == expected_winback_sum

    # Zero demo customer email leakage across JSON, terminal, and Markdown
    demo_emails = {ev["metadata"]["customer"] for ev in events}
    serialized = json.dumps(report)
    terminal = render_cohort_terminal(report)
    markdown = render_cohort_markdown(report)
    for email in demo_emails:
        assert email not in serialized
        assert email not in terminal
        assert email not in markdown


@pytest.mark.parametrize("seed", [1, 7, 42, 99, 2026])
def test_demo_cohort_events_spans_all_six_segments_across_seeds(seed: int) -> None:
    events = make_demo_cohort_events(seed=seed)
    report = analyze_customer_cohorts(events)
    assert report["total_customers"] >= 32
    assert report["total_orders"] == 75
    for seg in RFM_SEGMENTS:
        assert report["segments"][seg]["customer_count"] >= 1


def test_zero_pii_leakage_across_report_terminal_and_markdown() -> None:
    events = [
        # Alice: AT_RISK_WHALE with email in customer, customer_email, citation, and product
        _make_order(
            customer="alice.secret@example.com",
            date_str="2026-07-05",
            gmv=120.00,
            fees=3.78,
            shipping=5.00,
            product="Linen Throw for alice.secret@example.com",
            source_file="shopify_orders.csv",
            line=14,
            citation="[shopify_orders.csv:14] alice.secret@example.com Linen Throw $120.00",
            extra_meta={"customer_email": "alice.secret@example.com"},
        ),
        _make_order(
            customer="alice.secret@example.com",
            date_str="2026-08-10",
            gmv=140.00,
            fees=4.36,
            shipping=5.00,
            product="Ceramic Pitcher",
            source_file="shopify_orders.csv",
            line=27,
            citation="[shopify_orders.csv:27] alice.secret@example.com Ceramic Pitcher $140.00",
        ),
        # Bob: HIBERNATING with raw name in customer, buyer, citation, and product
        _make_order(
            customer="Bob SecretName",
            date_str="2026-07-12",
            gmv=45.00,
            fees=4.73,
            shipping=4.00,
            product="Custom Mug - Bob SecretName",
            channel="etsy",
            source_file="etsy_orders.csv",
            line=22,
            citation="[etsy_orders.csv:22] Bob SecretName Custom Mug $45.00",
            extra_meta={"buyer": "Bob SecretName"},
        ),
        # Recent anchor order so reference_date = 2026-10-25
        _make_order(
            customer="carol.recent@example.com",
            date_str="2026-10-25",
            gmv=55.00,
            fees=1.90,
            shipping=4.50,
            product="Beeswax Candle",
            source_file="shopify_orders.csv",
            line=41,
        ),
    ]

    report = analyze_customer_cohorts(events, shop="Privacy Test Shop")
    assert report["pii_redacted"] is True
    assert len(report["winback_targets"]) == 2

    # Verbatim [file:line] citations preserved while stripping raw PII
    cites = {w["citation"] for w in report["winback_targets"]}
    assert cites == {"[shopify_orders.csv:27]", "[etsy_orders.csv:22]"}

    json_blob = json.dumps(report)
    terminal_blob = render_cohort_terminal(report)
    markdown_blob = render_cohort_markdown(report)

    forbidden_tokens = [
        "alice.secret@example.com",
        "Bob SecretName",
        "carol.recent@example.com",
    ]
    for blob in (json_blob, terminal_blob, markdown_blob):
        low = blob.lower()
        for pii in forbidden_tokens:
            assert pii not in blob
            assert pii.lower() not in low

    # Verbatim citations and pseudonymized hashes DO appear in both renderers
    alice_hash = pseudonymize_customer("alice.secret@example.com")
    bob_hash = pseudonymize_customer("Bob SecretName")
    for blob in (terminal_blob, markdown_blob):
        assert alice_hash in blob
        assert bob_hash in blob
        assert "[shopify_orders.csv:27]" in blob
        assert "[etsy_orders.csv:22]" in blob


def test_exact_decimal_math_and_conservation_invariants() -> None:
    events = [
        # Customer A (2026-07 cohort): 2 orders, explicit line COGS & unit_cost
        _make_order(
            customer="cust-a@example.com",
            date_str="2026-07-10",
            gmv="100.00",
            fees="3.20",
            shipping="5.00",
            cogs="30.00",
            product="Throw Blanket",
            line=2,
        ),
        _make_order(
            customer="cust-a@example.com",
            date_str="2026-08-15",
            gmv="50.00",
            fees="1.75",
            shipping="4.00",
            unit_cost="7.50",
            qty=2,
            product="Throw Blanket",
            line=3,
        ),
        # Customer B (2026-07 cohort): 1 order, fallback COGS 30% of $33.33 = $10.00
        _make_order(
            customer="cust-b@example.com",
            date_str="2026-07-20",
            gmv="33.33",
            fees="1.27",
            shipping="4.06",
            product="Ceramic Mug",
            line=4,
        ),
    ]

    report = analyze_customer_cohorts(
        events,
        cac_usd=18.0,
        reference_date="2026-10-15",
        cogs_fallback_pct=30.0,
    )

    # Exact totals:
    # GMV = 100.00 + 50.00 + 33.33 = 183.33
    # First-order GMV = 100.00 + 33.33 = 133.33; Repeat GMV = 50.00
    # Fees = 3.20 + 1.75 + 1.27 = 6.22
    # Shipping = 5.00 + 4.00 + 4.06 = 13.06
    # COGS = 30.00 + 15.00 + 10.00 = 55.00
    # Gross Profit = 183.33 - 6.22 - 13.06 - 55.00 = 109.05
    assert report["total_orders"] == 3
    assert report["total_customers"] == 2
    assert report["repeat_customers"] == 1
    assert report["repeat_purchase_rate_pct"] == 50.0
    assert report["orders_per_customer"] == 1.5
    assert report["total_gmv_usd"] == 183.33
    assert report["first_order_gmv_usd"] == 133.33
    assert report["repeat_gmv_usd"] == 50.0
    assert report["revenue_from_repeat_pct"] == float(
        (Decimal("50.00") * Decimal(100) / Decimal("183.33")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    )
    assert report["avg_order_value_usd"] == 61.11
    assert report["total_fees_usd"] == 6.22
    assert report["total_shipping_usd"] == 13.06
    assert report["total_cogs_usd"] == 55.0
    assert report["total_gross_profit_usd"] == 109.05
    assert report["avg_ltv_revenue_usd"] == 91.67
    assert report["avg_ltv_gross_profit_usd"] == 54.53
    # LTV:CAC = (109.05 / 2) / 18.00 = 54.525 / 18 = 3.029166... -> 3.03
    assert report["ltv_to_cac_ratio"] == 3.03
    # Payback orders = 18.00 / (109.05 / 3) = 18.00 / 36.35 = 0.495185... -> 0.50
    assert report["payback_orders"] == 0.5

    # Cohort 2026-07 retention up to reference_date 2026-10-15: m0=100%, m1=50%, m2=0%, m3=0%
    assert len(report["cohorts"]) == 1
    c = report["cohorts"][0]
    assert c["cohort_month"] == "2026-07"
    assert c["cohort_size"] == 2
    assert c["repeat_rate_pct"] == 50.0
    assert c["retention_by_month_offset"] == {"m0": 100.0, "m1": 50.0, "m2": 0.0, "m3": 0.0}

    # Exact conservation across RFM segments
    seg_cust_sum = sum(s["customer_count"] for s in report["segments"].values())
    seg_gmv_sum = sum(s["gmv_usd"] for s in report["segments"].values())
    assert seg_cust_sum == report["total_customers"]
    assert abs(seg_gmv_sum - report["total_gmv_usd"]) < 0.01
    assert sum(s["gmv_cents"] for s in report["segments"].values()) == 18333


def test_rfm_classification_boundaries_and_zero_partition_gaps() -> None:
    ref = "2026-10-31"
    events = [
        # 1. CHAMPIONS: freq=3, recency=30d (2026-10-01), spend=300 >= median
        _make_order(customer="champ", date_str="2026-08-01", gmv=100, line=2),
        _make_order(customer="champ", date_str="2026-09-01", gmv=100, line=3),
        _make_order(customer="champ", date_str="2026-10-01", gmv=100, line=4),
        # 2. AT_RISK_WHALE: freq=2, recency=46d (2026-09-15), spend=240 >= median
        _make_order(customer="whale", date_str="2026-07-10", gmv=120, line=5),
        _make_order(customer="whale", date_str="2026-09-15", gmv=120, line=6),
        # 3. LOYAL: freq=2, recency=45d (2026-09-16)
        _make_order(customer="loyal", date_str="2026-08-05", gmv=60, line=7),
        _make_order(customer="loyal", date_str="2026-09-16", gmv=60, line=8),
        # 4. LOYAL (low-spend frequent recent): freq=3, recency=10d, spend=30 < median
        _make_order(customer="loyal_small", date_str="2026-08-10", gmv=10, line=9),
        _make_order(customer="loyal_small", date_str="2026-09-10", gmv=10, line=10),
        _make_order(customer="loyal_small", date_str="2026-10-21", gmv=10, line=11),
        # 5. NEW_PROMISING: freq=1, recency=30d (2026-10-01)
        _make_order(customer="new_buyer", date_str="2026-10-01", gmv=50, line=12),
        # 6. ONE_TIME_BUYER: freq=1, recency=31d (2026-09-30) and 60d (2026-09-01)
        _make_order(customer="otb_31", date_str="2026-09-30", gmv=55, line=13),
        _make_order(customer="otb_60", date_str="2026-09-01", gmv=55, line=14),
        # 7. HIBERNATING (1-order >60d): freq=1, recency=61d (2026-08-31)
        _make_order(customer="hib_single", date_str="2026-08-31", gmv=40, line=15),
        # 8. HIBERNATING (dormant multi-order < median): freq=2, recency=50d (2026-09-11), spend=20 < median
        _make_order(customer="hib_dormant_low", date_str="2026-07-20", gmv=10, line=16),
        _make_order(customer="hib_dormant_low", date_str="2026-09-11", gmv=10, line=17),
    ]

    report = analyze_customer_cohorts(events, reference_date=ref)
    segs = report["segments"]
    assert segs["CHAMPIONS"]["customer_count"] == 1
    assert segs["AT_RISK_WHALE"]["customer_count"] == 1
    assert segs["LOYAL"]["customer_count"] == 2
    assert segs["NEW_PROMISING"]["customer_count"] == 1
    assert segs["ONE_TIME_BUYER"]["customer_count"] == 2
    assert segs["HIBERNATING"]["customer_count"] == 2

    # Conservation invariant holds across every customer and penny
    assert sum(s["customer_count"] for s in segs.values()) == report["total_customers"] == 9
    assert abs(sum(s["gmv_usd"] for s in segs.values()) - report["total_gmv_usd"]) < 0.01


def test_empty_events_graceful_zeroed_report() -> None:
    report = analyze_customer_cohorts([], cac_usd=25.0, shop="Empty Shop")
    assert report["schema_version"] == COHORT_SCHEMA_VERSION
    assert report["pii_redacted"] is True
    assert report["total_orders"] == 0
    assert report["total_customers"] == 0
    assert report["repeat_customers"] == 0
    assert report["repeat_purchase_rate_pct"] == 0.0
    assert report["orders_per_customer"] == 0.0
    assert report["total_gmv_usd"] == 0.0
    assert report["repeat_gmv_usd"] == 0.0
    assert report["revenue_from_repeat_pct"] == 0.0
    assert report["avg_order_value_usd"] == 0.0
    assert report["avg_ltv_revenue_usd"] == 0.0
    assert report["avg_ltv_gross_profit_usd"] == 0.0
    assert report["cac_usd"] == 25.0
    assert report["ltv_to_cac_ratio"] == 0.0
    assert report["payback_orders"] == 0.0
    assert report["cohorts"] == []
    assert set(report["segments"].keys()) == set(RFM_SEGMENTS)
    assert len(report["segments_ranked"]) == len(RFM_SEGMENTS)
    assert all(s["customer_count"] == 0 for s in report["segments"].values())
    assert report["winback_targets"] == []
    assert report["total_winback_opportunity_usd"] == 0.0

    term = render_cohort_terminal(report)
    md = render_cohort_markdown(report)
    assert "Empty Shop" in term
    assert "No cohort activity found." in term
    assert "Empty Shop" in md
    assert "_No cohort activity found._" in md


def test_single_order_shop_and_custom_cac_scaling() -> None:
    events = [
        _make_order(
            customer="solo@example.com",
            date_str="2026-10-15",
            gmv=100.00,
            fees=3.20,
            shipping=6.80,
            cogs=30.00,
            line=2,
        )
    ]
    # Gross profit = 100 - 3.20 - 6.80 - 30 = 60.00
    r1 = analyze_customer_cohorts(events, cac_usd=15.0)
    assert r1["total_orders"] == 1
    assert r1["total_customers"] == 1
    assert r1["repeat_customers"] == 0
    assert r1["repeat_purchase_rate_pct"] == 0.0
    assert r1["repeat_gmv_usd"] == 0.0
    assert r1["revenue_from_repeat_pct"] == 0.0
    assert r1["orders_per_customer"] == 1.0
    assert r1["avg_ltv_revenue_usd"] == 100.0
    assert r1["avg_ltv_gross_profit_usd"] == 60.0
    assert r1["ltv_to_cac_ratio"] == 4.0
    assert r1["payback_orders"] == 0.25
    assert r1["cohorts"][0]["retention_by_month_offset"] == {"m0": 100.0}
    assert r1["segments"]["NEW_PROMISING"]["customer_count"] == 1

    # Doubling CAC halves LTV:CAC and doubles payback_orders
    r2 = analyze_customer_cohorts(events, cac_usd=30.0)
    assert r2["ltv_to_cac_ratio"] == 2.0
    assert r2["payback_orders"] == 0.5

    # Zero CAC handles division safely
    r0 = analyze_customer_cohorts(events, cac_usd=0.0)
    assert r0["cac_usd"] == 0.0
    assert r0["ltv_to_cac_ratio"] == 0.0
    assert r0["payback_orders"] == 0.0


def test_negative_zero_gmv_and_non_order_events_skipped_cleanly() -> None:
    events: list[dict[str, Any]] = [
        _make_order(customer="valid@example.com", date_str="2026-10-10", gmv=80.00, line=2),
        # Negative GMV refund row -> skipped
        _make_order(customer="valid@example.com", date_str="2026-10-11", gmv=-25.00, line=3),
        # Zero GMV cancelled row -> skipped
        _make_order(customer="zero@example.com", date_str="2026-10-11", gmv=0.0, line=4),
        # NaN GMV -> skipped
        _make_order(customer="nan@example.com", date_str="2026-10-11", gmv=float("nan"), line=5),
        # Non-order Seller OS events -> skipped
        {
            "timestamp": datetime(2026, 10, 12, 10, 0, 0),
            "source": "inventory",
            "entity_id": "inv:mug",
            "value": 15.0,
            "metadata": {"product": "Ceramic Mug", "qty_on_hand": 15},
        },
        {
            "timestamp": datetime(2026, 10, 12, 10, 0, 0),
            "source": "review",
            "entity_id": "review:1",
            "value": "Love this mug!",
            "metadata": {"sentiment": 1},
        },
        # Custom source WITH metadata.gmv > 0 AND customer identifier -> included!
        {
            "timestamp": "2026-10-14T15:30:00Z",
            "source": "wholesale_custom",
            "entity_id": "wh:101",
            "value": 120.0,
            "metadata": {
                "gmv": 120.0,
                "fees": 0.0,
                "shipping": 10.0,
                "customer": "valid@example.com",
                "product": "Bulk Mug Box",
                "source_file": "wholesale.csv",
                "line": 9,
            },
        },
        # Custom source with metadata.gmv > 0 but NO customer identifier -> skipped!
        {
            "timestamp": "2026-10-14T16:00:00Z",
            "source": "custom_misc",
            "entity_id": "misc:1",
            "value": 50.0,
            "metadata": {"gmv": 50.0},
        },
    ]

    report = analyze_customer_cohorts(events)
    assert report["total_orders"] == 2
    assert report["total_customers"] == 1
    assert report["repeat_customers"] == 1
    assert report["total_gmv_usd"] == 200.0
    assert report["skipped_events"] == 6


def test_pure_sidecar_non_mutation_and_deterministic_reproducibility() -> None:
    events = make_demo_cohort_events(seed=42)
    snapshot = copy.deepcopy(events)

    r1 = analyze_customer_cohorts(events, cac_usd=20.0, shop="Repeatability Shop")
    assert events == snapshot

    # Reversed event ordering must yield identical deterministic results
    reversed_events = list(reversed(copy.deepcopy(events)))
    r2 = analyze_customer_cohorts(reversed_events, cac_usd=20.0, shop="Repeatability Shop")
    assert json.dumps(r1, sort_keys=True) == json.dumps(r2, sort_keys=True)
    assert render_cohort_terminal(r1) == render_cohort_terminal(r2)
    assert render_cohort_markdown(r1) == render_cohort_markdown(r2)


def test_segment_and_cohort_exact_conservation_on_demo() -> None:
    report = analyze_customer_cohorts(make_demo_cohort_events(seed=42))
    seg_values = list(report["segments"].values())
    ranked = report["segments_ranked"]

    assert sum(s["customer_count"] for s in seg_values) == report["total_customers"]
    assert abs(sum(s["gmv_usd"] for s in seg_values) - report["total_gmv_usd"]) < 0.01
    assert sum(s["customer_count"] for s in ranked) == report["total_customers"]
    assert abs(sum(s["gmv_usd"] for s in ranked) - report["total_gmv_usd"]) < 0.01
    assert [s["gmv_cents"] for s in ranked] == sorted(
        (s["gmv_cents"] for s in ranked), reverse=True
    )

    cohorts = report["cohorts"]
    assert sum(c["cohort_size"] for c in cohorts) == report["total_customers"]
    assert sum(c["total_orders"] for c in cohorts) == report["total_orders"]
    assert abs(sum(c["total_gmv_usd"] for c in cohorts) - report["total_gmv_usd"]) < 0.01


def test_seamless_integration_with_seller_os_folder_ingestion(tmp_path: Path) -> None:
    demo_dir = make_seller_demo_folder(tmp_path / "seller_demo")
    events, _ = ingest_seller_folder(demo_dir)
    report = analyze_customer_cohorts(events, shop="Seller OS Demo")

    assert report["pii_redacted"] is True
    assert report["total_orders"] == 8
    assert report["total_customers"] == 7
    assert report["repeat_customers"] == 1  # Alice ordered twice in seller_os demo
    assert report["repeat_purchase_rate_pct"] == 14.29

    # Raw names from seller_os demo ("Alice", "Bob", "Charlie", etc.) must NOT appear anywhere
    blob = (
        json.dumps(report)
        + render_cohort_terminal(report)
        + render_cohort_markdown(report)
    )
    for raw_name in ("Alice", "Charlie", "David", "Frank", "Grace"):
        assert raw_name not in blob
