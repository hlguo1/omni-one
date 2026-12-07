"""Comprehensive unit tests for Marketplace & Payment Fee Schedule Auditor (`fee_auditor.py`)."""
from __future__ import annotations

import copy
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

import pytest

from omni_one.packs import fee_auditor
from omni_one.packs.fee_auditor import (
    DEFAULT_FEE_SCHEDULES,
    FEE_AUDIT_SCHEMA_VERSION,
    audit_marketplace_fees,
    make_demo_fee_audit_events,
    render_fee_audit_markdown,
    render_fee_audit_terminal,
)


def _exact_expected_fee(channel: str, gmv: str | Decimal, schedules: dict[str, dict[str, Any]] | None = None) -> float:
    sched = (schedules or DEFAULT_FEE_SCHEDULES)[channel]
    gmv_dec = Decimal(str(gmv))
    rate = Decimal(str(sched["rate_pct"]))
    fixed = Decimal(str(sched["fixed_usd"]))
    fee = (gmv_dec * rate / Decimal(100) + fixed).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return float(fee)


def _make_order_event(
    *,
    channel: str,
    gmv: Any,
    fees: Any,
    order_id: str = "ORD-1001",
    product: str = "Handmade Ceramic Mug",
    date_str: str = "2026-10-10",
    source: str = "orders",
    source_file: str | None = None,
    line: int = 2,
    citation: str | None = None,
) -> dict[str, Any]:
    sf = source_file or f"{channel}_orders.csv"
    cite = citation if citation is not None else f"[{sf}:{line}] {product} gmv${gmv} fees${fees}"
    return {
        "timestamp": f"{date_str}T10:00:00Z",
        "source": source,
        "entity_id": f"{source}:{channel}:{order_id}",
        "value": gmv,
        "metadata": {
            "channel": channel,
            "order_id": order_id,
            "product": product,
            "date": date_str,
            "gmv": gmv,
            "fees": fees,
            "source_file": sf,
            "line": line,
            "citation": cite,
        },
    }


def test_public_api_and_default_schedules_contract() -> None:
    assert FEE_AUDIT_SCHEMA_VERSION == "fee-audit-1.0"
    assert set(fee_auditor.__all__) == {
        "FEE_AUDIT_SCHEMA_VERSION",
        "DEFAULT_FEE_SCHEDULES",
        "audit_marketplace_fees",
        "make_demo_fee_audit_events",
        "render_fee_audit_terminal",
        "render_fee_audit_markdown",
    }

    expected_channels = {
        "shopify": ("2.90", "0.30"),
        "etsy": ("9.50", "0.45"),
        "amazon": ("15.00", "0.00"),
        "stripe": ("2.90", "0.30"),
        "paypal": ("3.49", "0.49"),
        "square": ("2.60", "0.10"),
        "tiktok": ("6.00", "0.00"),
        "ebay": ("13.25", "0.30"),
    }
    assert set(DEFAULT_FEE_SCHEDULES.keys()) == set(expected_channels.keys())
    for ch, (rate_pct, fixed_usd) in expected_channels.items():
        spec = DEFAULT_FEE_SCHEDULES[ch]
        assert spec["rate_pct"] == rate_pct
        assert spec["fixed_usd"] == fixed_usd
        assert spec["label"]
        assert spec["notes"]


@pytest.mark.parametrize("channel", sorted(DEFAULT_FEE_SCHEDULES.keys()))
def test_each_builtin_channel_clean_order_matches_exact_schedule(channel: str) -> None:
    gmvs = ["25.00", "48.50", "129.99"]
    events = [
        _make_order_event(
            channel=channel,
            gmv=float(g),
            fees=_exact_expected_fee(channel, g),
            order_id=f"{channel.upper()}-{idx}",
            line=idx + 1,
        )
        for idx, g in enumerate(gmvs, 1)
    ]

    report = audit_marketplace_fees(events, shop="Clean Bench Shop")
    assert report["schema_version"] == FEE_AUDIT_SCHEMA_VERSION
    assert report["status"] == "CLEAN"
    assert report["orders_audited"] == 3
    assert report["overcharged_orders"] == 0
    assert report["skipped_orders"] == 0
    assert report["total_overcharge_usd"] == 0.0
    assert report["total_overcharge_cents"] == 0
    assert report["estimated_30d_recoverable_usd"] == 0.0
    assert report["estimated_annual_recoverable_usd"] == 0.0
    assert report["overcharges"] == []
    assert report["dispute_tickets"] == {}
    assert report["deterministic"] is True
    assert report["free"] is True
    assert report["offline"] is True

    ch_summary = report["by_channel"][channel]
    assert ch_summary["orders_audited"] == 3
    assert ch_summary["overcharged_orders"] == 0
    assert ch_summary["overcharge_usd"] == 0.0
    assert ch_summary["actual_fees_usd"] == ch_summary["expected_fees_usd"]
    assert ch_summary["effective_fee_pct"] == ch_summary["scheduled_fee_pct"]


def test_all_eight_builtin_channels_combined_clean_stream() -> None:
    events = [
        _make_order_event(
            channel=ch,
            gmv=75.00,
            fees=_exact_expected_fee(ch, "75.00"),
            order_id=f"ALL-{ch.upper()}",
        )
        for ch in sorted(DEFAULT_FEE_SCHEDULES.keys())
    ]
    report = audit_marketplace_fees(events)
    assert report["status"] == "CLEAN"
    assert report["orders_audited"] == 8
    assert len(report["by_channel"]) == 8
    assert report["total_overcharge_usd"] == 0.0
    assert report["dispute_tickets"] == {}


def test_demo_event_stream_detects_etsy_offsite_ads_and_stripe_cross_border() -> None:
    events_a = make_demo_fee_audit_events(seed=42, shop="Harbor Craft Studio")
    events_b = make_demo_fee_audit_events(seed=42, shop="Harbor Craft Studio")
    assert events_a == events_b  # 100% deterministic

    report = audit_marketplace_fees(events_a, period_days=1, shop="Harbor Craft Studio")
    assert report["schema_version"] == FEE_AUDIT_SCHEMA_VERSION
    assert report["shop"] == "Harbor Craft Studio"
    assert report["status"] == "OVERCHARGED"
    assert report["orders_audited"] == 10
    assert report["overcharged_orders"] == 4
    assert report["skipped_orders"] == 0

    # Exact penny verification for seed=42:
    # Etsy: $84 * 15% = $12.60 + $68 * 15% = $10.20 => $22.80 (2280 cents)
    # Stripe: $140 * 1.5% = $2.10 + $180 * 2.5% = $4.50 => $6.60 (660 cents)
    # Total: $29.40 (2940 cents)
    assert report["total_overcharge_cents"] == 2940
    assert report["total_overcharge_usd"] == 29.40
    assert report["estimated_30d_recoverable_usd"] == 882.00
    assert report["estimated_annual_recoverable_usd"] == 10731.00

    # Per-channel summaries
    assert report["by_channel"]["shopify"]["overcharge_usd"] == 0.0
    assert report["by_channel"]["shopify"]["overcharged_orders"] == 0
    assert report["by_channel"]["etsy"]["overcharge_usd"] == 22.80
    assert report["by_channel"]["etsy"]["overcharged_orders"] == 2
    assert report["by_channel"]["stripe"]["overcharge_usd"] == 6.60
    assert report["by_channel"]["stripe"]["overcharged_orders"] == 2

    # Sum of channel overcharges == total overcharge exactly
    assert sum(v["overcharge_cents"] for v in report["by_channel"].values()) == report["total_overcharge_cents"]
    assert sum(o["overcharge_cents"] for o in report["overcharges"]) == report["total_overcharge_cents"]

    # Root causes accurately classified
    by_oid = {o["order_id"]: o for o in report["overcharges"]}
    assert by_oid["ETSY-2083"]["root_cause"] == "etsy_offsite_ads_surcharge"
    assert by_oid["ETSY-2083"]["excess_bps"] == 1500
    assert by_oid["ETSY-2084"]["root_cause"] == "etsy_offsite_ads_surcharge"
    assert by_oid["ETSY-2084"]["excess_bps"] == 1500
    assert by_oid["ch_3Q9002"]["root_cause"] == "cross_border_or_fx_surcharge"
    assert by_oid["ch_3Q9002"]["excess_bps"] == 150
    assert by_oid["ch_3Q9003"]["root_cause"] == "cross_border_or_fx_surcharge"
    assert by_oid["ch_3Q9003"]["excess_bps"] == 250

    # Dispute tickets generated ONLY for overcharged channels with verbatim [file:line] citations
    assert set(report["dispute_tickets"].keys()) == {"etsy", "stripe"}
    etsy_ticket = report["dispute_tickets"]["etsy"]
    assert "ETSY-2083" in etsy_ticket and "ETSY-2084" in etsy_ticket
    assert "$22.80" in etsy_ticket
    assert "$12.60" in etsy_ticket and "$10.20" in etsy_ticket
    assert "[etsy_settlement.csv:4]" in etsy_ticket
    assert "[etsy_settlement.csv:5]" in etsy_ticket
    assert "Offsite Ads" in etsy_ticket

    stripe_ticket = report["dispute_tickets"]["stripe"]
    assert "ch_3Q9002" in stripe_ticket and "ch_3Q9003" in stripe_ticket
    assert "$6.60" in stripe_ticket
    assert "$2.10" in stripe_ticket and "$4.50" in stripe_ticket
    assert "[stripe_payouts.csv:3]" in stripe_ticket
    assert "[stripe_payouts.csv:4]" in stripe_ticket

    # Verbatim citation preservation across events -> overcharges -> tickets
    event_cites = {e["metadata"]["citation"] for e in events_a}
    for ov in report["overcharges"]:
        assert ov["citation"] in event_cites
        assert ov["citation"] in report["dispute_tickets"][ov["channel"]]
        assert ov["citation"] in report["citations"]


def test_demo_period_days_scaling_and_multiple_seeds() -> None:
    events = make_demo_fee_audit_events(seed=42)
    rep_7d = audit_marketplace_fees(events, period_days=7)
    # Exact Decimal: 29.40 * 30 / 7 = 126.00; 29.40 * 365 / 7 = 1533.00
    assert rep_7d["estimated_30d_recoverable_usd"] == 126.00
    assert rep_7d["estimated_annual_recoverable_usd"] == 1533.00

    # Zero / negative period_days clamps cleanly to 1
    rep_0d = audit_marketplace_fees(events, period_days=0)
    assert rep_0d["period_days"] == 1
    assert rep_0d["estimated_30d_recoverable_usd"] == 882.00

    # Alternate seeds still detect both root causes cleanly with exact math
    for seed in (7, 99, 2026):
        ev = make_demo_fee_audit_events(seed=seed)
        rep = audit_marketplace_fees(ev)
        assert rep["status"] == "OVERCHARGED"
        assert set(rep["dispute_tickets"].keys()) == {"etsy", "stripe"}
        causes = {o["root_cause"] for o in rep["overcharges"]}
        assert causes == {"etsy_offsite_ads_surcharge", "cross_border_or_fx_surcharge"}
        assert rep["estimated_30d_recoverable_usd"] > 0
        assert rep["estimated_annual_recoverable_usd"] > rep["estimated_30d_recoverable_usd"]


def test_custom_schedule_override_and_custom_channel() -> None:
    # Standard Shopify 2.90% + $0.30 on $100 -> $3.20
    # Under custom Shopify Advanced/Plus override 2.60% + $0.30 -> expected $2.90 -> $0.30 (+30 bps) overcharge!
    events = [
        _make_order_event(channel="shopify", gmv=100.00, fees=3.20, order_id="SHP-ADV-1"),
        _make_order_event(channel="faire", gmv=200.00, fees=36.00, order_id="FAIRE-1"),
    ]
    custom_schedules = {
        "shopify": {"rate_pct": "2.60", "fixed_usd": "0.30"},
        "faire": {"rate_pct": "15.00", "fixed_usd": "0.00", "label": "Faire Reorder Commission"},
    }
    report = audit_marketplace_fees(events, schedules=custom_schedules, shop="Negotiated Rates Co")
    assert report["status"] == "OVERCHARGED"
    assert report["orders_audited"] == 2
    assert report["overcharged_orders"] == 2
    # Shopify: 3.20 - 2.90 = 0.30; Faire: 36.00 - 30.00 = 6.00 => 6.30 total
    assert report["by_channel"]["shopify"]["expected_fees_usd"] == 2.90
    assert report["by_channel"]["shopify"]["overcharge_usd"] == 0.30
    assert report["by_channel"]["faire"]["expected_fees_usd"] == 30.00
    assert report["by_channel"]["faire"]["overcharge_usd"] == 6.00
    assert report["total_overcharge_usd"] == 6.30
    assert set(report["dispute_tickets"].keys()) == {"faire", "shopify"}
    assert "2.60% + $0.30" in report["dispute_tickets"]["shopify"]
    # Built-in default schedule remains untouched
    assert DEFAULT_FEE_SCHEDULES["shopify"]["rate_pct"] == "2.90"


def test_root_cause_classification_rules_across_channels() -> None:
    events = [
        # Etsy +1200 bps (12% Offsite Ads tier) -> etsy_offsite_ads_surcharge
        _make_order_event(channel="etsy", gmv=100.00, fees=21.95, order_id="ETSY-12PCT"),
        # Etsy +400 bps -> unscheduled_fee_overcharge (< 1000 bps)
        _make_order_event(channel="etsy", gmv=100.00, fees=13.95, order_id="ETSY-4PCT"),
        # PayPal +200 bps -> cross_border_or_fx_surcharge
        _make_order_event(channel="paypal", gmv=100.00, fees=5.98, order_id="PP-FX"),
        # Shopify +150 bps -> cross_border_or_fx_surcharge
        _make_order_event(channel="shopify", gmv=100.00, fees=4.70, order_id="SHP-FX"),
        # Stripe +500 bps (> 300 bps) -> unscheduled_fee_overcharge
        _make_order_event(channel="stripe", gmv=100.00, fees=8.20, order_id="STR-5PCT"),
        # Amazon +200 bps (17% vs 15%) -> category_or_weight_tier_misclassification
        _make_order_event(channel="amazon", gmv=100.00, fees=17.00, order_id="AMZ-CAT"),
        # eBay +300 bps (16.25% vs 13.25%) -> category_or_weight_tier_misclassification
        _make_order_event(channel="ebay", gmv=100.00, fees=16.55, order_id="EBAY-CAT"),
        # Square +200 bps -> unscheduled_fee_overcharge
        _make_order_event(channel="square", gmv=100.00, fees=4.70, order_id="SQ-EXTRA"),
    ]
    report = audit_marketplace_fees(events)
    causes = {o["order_id"]: o["root_cause"] for o in report["overcharges"]}
    assert causes == {
        "ETSY-12PCT": "etsy_offsite_ads_surcharge",
        "ETSY-4PCT": "unscheduled_fee_overcharge",
        "PP-FX": "cross_border_or_fx_surcharge",
        "SHP-FX": "cross_border_or_fx_surcharge",
        "STR-5PCT": "unscheduled_fee_overcharge",
        "AMZ-CAT": "category_or_weight_tier_misclassification",
        "EBAY-CAT": "category_or_weight_tier_misclassification",
        "SQ-EXTRA": "unscheduled_fee_overcharge",
    }


def test_close_dict_fallback_on_golden_build_daily_close(tmp_path: Path) -> None:
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_os import ingest_seller_folder, make_seller_demo_folder

    demo_dir = make_seller_demo_folder(tmp_path / "demo_shop", seed=42)
    events, _ = ingest_seller_folder(demo_dir)
    close = build_daily_close(events, shop="Golden Demo Shop")

    report = audit_marketplace_fees(close)
    assert report["schema_version"] == FEE_AUDIT_SCHEMA_VERSION
    assert report["shop"] == "Golden Demo Shop"
    assert report["audit_mode"] == "close_channel_breakdown"
    assert report["status"] == "CLEAN"
    assert report["orders_audited"] == 8
    assert report["total_gmv_usd"] == 274.0
    assert report["total_actual_fees_usd"] == 16.71
    assert set(report["by_channel"].keys()) == {"etsy", "shopify"}
    assert report["by_channel"]["shopify"]["expected_fees_usd"] == 6.69
    assert report["by_channel"]["shopify"]["actual_fees_usd"] == 6.69
    assert report["dispute_tickets"] == {}


def test_close_dict_fallbacks_explicit_channels_and_minimal_kpis() -> None:
    # Explicit channels breakdown with an Etsy overcharge
    close_with_channels = {
        "shop": "Channel Close Shop",
        "date": "2026-10-12",
        "channels": {
            "etsy": {"orders": 2, "gmv": 100.00, "fees": 25.40},
            "shopify": {"orders": 2, "gmv": 100.00, "fees": 3.50},
        },
    }
    rep = audit_marketplace_fees(close_with_channels)
    assert rep["audit_mode"] == "close_channel_breakdown"
    assert rep["status"] == "OVERCHARGED"
    # Etsy expected = 9.50 + 2 * 0.45 = 10.40; actual = 25.40 => overcharge = 15.00 (+1500 bps)
    assert rep["by_channel"]["etsy"]["expected_fees_usd"] == 10.40
    assert rep["by_channel"]["etsy"]["overcharge_usd"] == 15.00
    assert rep["overcharges"][0]["root_cause"] == "etsy_offsite_ads_surcharge"
    assert rep["by_channel"]["shopify"]["overcharge_usd"] == 0.0
    assert set(rep["dispute_tickets"].keys()) == {"etsy"}

    # Minimal KPI-only close (normal blended rate -> CLEAN)
    minimal_clean = {"shop": "Minimal Shop", "kpis": {"gmv": 500.00, "fees": 32.50, "orders": 10}}
    rep_clean = audit_marketplace_fees(minimal_clean)
    assert rep_clean["audit_mode"] == "close_kpis"
    assert rep_clean["status"] == "CLEAN"
    assert rep_clean["orders_audited"] == 10
    assert rep_clean["total_overcharge_usd"] == 0.0

    # Minimal KPI-only close with explicit channel tag and overcharge
    minimal_channel = {
        "shop": "Stripe Only Shop",
        "channel": "stripe",
        "date": "2026-10-12",
        "kpis": {"gmv": 200.00, "fees": 10.40, "orders": 2},
    }
    rep_ch = audit_marketplace_fees(minimal_channel)
    assert rep_ch["audit_mode"] == "close_kpis"
    assert rep_ch["status"] == "OVERCHARGED"
    # Expected = 200 * 2.9% + 2 * 0.30 = 6.40; overcharge = 4.00 (+200 bps)
    assert rep_ch["total_overcharge_usd"] == 4.00
    assert rep_ch["overcharges"][0]["root_cause"] == "cross_border_or_fx_surcharge"
    assert "[close:kpis]" in rep_ch["dispute_tickets"]["stripe"]

    # Minimal blended KPI close exceeding even 15% highest standard rate
    minimal_extreme = {"shop": "Extreme Fee Shop", "kpis": {"gmv": 100.00, "fees": 22.00, "orders": 1}}
    rep_ext = audit_marketplace_fees(minimal_extreme)
    assert rep_ext["status"] == "OVERCHARGED"
    assert rep_ext["total_overcharge_usd"] == 7.00

    # Empty close & empty events -> CLEAN with 0 orders
    assert audit_marketplace_fees({})["status"] == "CLEAN"
    assert audit_marketplace_fees([])["status"] == "CLEAN"


def test_refunds_zero_gmv_unknown_channels_and_non_order_events() -> None:
    events: list[dict[str, Any]] = [
        # Clean Shopify order (should be audited)
        _make_order_event(channel="shopify", gmv=50.00, fees=1.75, order_id="SHP-OK"),
        # Negative refund line (must be skipped, never flagged)
        _make_order_event(channel="shopify", gmv=-50.00, fees=-1.45, order_id="SHP-REFUND"),
        # Zero-GMV promotional/replacement line with fee (must be skipped, no div-by-zero)
        _make_order_event(channel="etsy", gmv=0.00, fees=0.45, order_id="ETSY-ZERO"),
        # Unknown channels (must be skipped gracefully and tracked)
        _make_order_event(channel="poshmark", gmv=80.00, fees=16.00, order_id="PM-1"),
        _make_order_event(channel="depop", gmv=40.00, fees=4.00, order_id="DP-1"),
        # Non-order Seller OS events (must be ignored, not counted as skipped order lines)
        {"source": "inventory", "entity_id": "inv:1", "value": 12, "metadata": {"product": "Mug"}},
        {"source": "dm", "entity_id": "dm:1", "value": "Where is my order?", "metadata": {}},
        {"source": "review", "entity_id": "rev:1", "value": "5 stars", "metadata": {}},
    ]

    report = audit_marketplace_fees(events)
    assert report["status"] == "CLEAN"
    assert report["orders_audited"] == 1
    assert report["overcharged_orders"] == 0
    assert report["skipped_orders"] == 4
    assert report["skipped_reasons"] == {
        "negative_or_refund": 1,
        "zero_gmv": 1,
        "unknown_channel": 2,
    }
    assert report["unknown_channels"] == ["depop", "poshmark"]
    assert report["total_overcharge_usd"] == 0.0
    assert report["dispute_tickets"] == {}


def test_fractional_penny_round_half_up_and_watch_thresholds() -> None:
    # eBay 13.25% + $0.30 on $2.00 = 0.265 + 0.30 = 0.565 -> ROUND_HALF_UP = $0.57 (NOT banker's $0.56)
    ebay_half_up = _make_order_event(channel="ebay", gmv="2.00", fees="0.57", order_id="EBAY-HALF-UP")
    rep_half = audit_marketplace_fees([ebay_half_up], tolerance_usd=0.00, tolerance_bps=0)
    assert rep_half["status"] == "CLEAN"
    assert rep_half["by_channel"]["ebay"]["expected_fees_usd"] == 0.57
    assert rep_half["total_overcharge_cents"] == 0

    # Custom 2.95% + $0.00 on $50.00 = 1.475 -> ROUND_HALF_UP = $1.48; actual $1.49 -> 1 cent overcharge
    custom_half = _make_order_event(channel="shopify", gmv=Decimal("50.00"), fees=Decimal("1.49"), order_id="HALF-1C")
    rep_1c = audit_marketplace_fees(
        [custom_half],
        schedules={"shopify": {"rate_pct": "2.95", "fixed_usd": "0.00"}},
        tolerance_usd=0.00,
        tolerance_bps=0,
    )
    assert rep_1c["status"] == "OVERCHARGED"
    assert rep_1c["by_channel"]["shopify"]["expected_fees_usd"] == 1.48
    assert rep_1c["total_overcharge_cents"] == 1
    assert rep_1c["total_overcharge_usd"] == 0.01

    # WATCH state: large order ($2,000) with $0.40 extra fee -> exceeds $0.05 tolerance,
    # but only +2 bps (< 25 bps tolerance) => WATCH, not OVERCHARGED, no dispute ticket
    large_minor = _make_order_event(channel="stripe", gmv=2000.00, fees=58.70, order_id="STR-WATCH")
    rep_watch = audit_marketplace_fees([large_minor])
    assert rep_watch["status"] == "WATCH"
    assert rep_watch["overcharges"] == []
    assert rep_watch["dispute_tickets"] == {}
    assert len(rep_watch["watch_items"]) == 1
    assert rep_watch["watch_items"][0]["delta_cents"] == 40
    assert rep_watch["watch_items"][0]["excess_bps"] == 2

    # Channel inference from source_file when metadata["channel"] is omitted (parse_orders_csv style)
    no_channel_md = {
        "timestamp": "2026-10-10",
        "source": "orders",
        "entity_id": "order:etsy_settlement:E900",
        "value": 100.00,
        "metadata": {
            "source_file": "etsy_settlement.csv",
            "line": 9,
            "order_id": "E900",
            "product": "Wool Scarf",
            "gmv": "$100.00",
            "fees": "$24.95",
        },
    }
    rep_infer = audit_marketplace_fees([no_channel_md])
    assert rep_infer["status"] == "OVERCHARGED"
    assert rep_infer["overcharges"][0]["channel"] == "etsy"
    assert rep_infer["overcharges"][0]["root_cause"] == "etsy_offsite_ads_surcharge"
    assert "[etsy_settlement.csv:9]" in rep_infer["overcharges"][0]["citation"]


def test_pure_sidecar_non_mutation_and_renderers() -> None:
    events = make_demo_fee_audit_events(seed=42, shop="Pure Sidecar Shop")
    events_snapshot = copy.deepcopy(events)
    schedules_override = {"shopify": {"rate_pct": "2.90", "fixed_usd": "0.30"}}
    schedules_snapshot = copy.deepcopy(schedules_override)
    defaults_snapshot = copy.deepcopy(DEFAULT_FEE_SCHEDULES)

    report = audit_marketplace_fees(events, schedules=schedules_override, shop="Pure Sidecar Shop")
    assert events == events_snapshot
    assert schedules_override == schedules_snapshot
    assert defaults_snapshot == DEFAULT_FEE_SCHEDULES

    close_input = {
        "shop": "Close Sidecar Shop",
        "kpis": {"gmv": 100.0, "fees": 5.0, "orders": 2},
        "channels": {"shopify": {"gmv": 100.0, "fees": 5.0, "orders": 2}},
    }
    close_snapshot = copy.deepcopy(close_input)
    close_report = audit_marketplace_fees(close_input)
    assert close_input == close_snapshot
    assert close_report["status"] == "OVERCHARGED"

    # Terminal and Markdown renderers preserve report immutability and include key sections
    report_snapshot = copy.deepcopy(report)
    term = render_fee_audit_terminal(report)
    md = render_fee_audit_markdown(report)
    assert report == report_snapshot

    assert "OMNI-ONE MARKETPLACE FEE AUDITOR" in term
    assert "Pure Sidecar Shop" in term
    assert "OVERCHARGED" in term
    assert "CHANNEL BREAKDOWN" in term
    assert "FLAGGED OVERCHARGES" in term
    assert "PLATFORM DISPUTE TICKETS" in term
    assert "[etsy_settlement.csv:4]" in term
    assert "[stripe_payouts.csv:4]" in term
    assert "$29.40" in term

    assert "## Omni-One Marketplace Fee Audit: Pure Sidecar Shop — `OVERCHARGED`" in md
    assert "### Channel Breakdown" in md
    assert "### Flagged Overcharges" in md
    assert "### Platform Dispute Tickets (Copy-Paste Ready)" in md
    assert "```text" in md
    assert "[etsy_settlement.csv:4]" in md
    assert "[stripe_payouts.csv:4]" in md

    # Clean renderers also work cleanly without dispute ticket blocks
    clean_events = [_make_order_event(channel="shopify", gmv=50.0, fees=1.75, product="Pipe | Mug")]
    clean_report = audit_marketplace_fees(clean_events, shop="Clean Shop")
    clean_term = render_fee_audit_terminal(clean_report)
    clean_md = render_fee_audit_markdown(clean_report)
    assert "No fee overcharges detected" in clean_term
    assert "PLATFORM DISPUTE TICKETS" not in clean_term
    assert "_No fee overcharges detected" in clean_md
    assert "Platform Dispute Tickets" not in clean_md
