"""Comprehensive unit tests for Ad-Spend POAS, Break-Even ROAS & Stop-Loss Reallocator (`ad_roas.py`)."""
from __future__ import annotations

import ast
import copy
import random
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

import pytest

from omni_one.packs import ad_roas
from omni_one.packs.ad_roas import (
    AD_ROAS_SCHEMA_VERSION,
    AD_VERDICTS,
    SUPPORTED_AD_CHANNELS,
    analyze_ad_roas,
    make_demo_ad_campaigns,
    render_ad_roas_markdown,
    render_ad_roas_terminal,
)
from omni_one.packs.seller_close import build_daily_close
from omni_one.packs.seller_os import (
    build_seller_briefing,
    ingest_seller_folder,
    make_seller_demo_folder,
)
from omni_one.packs.seller_scenarios import run_all_scenarios

# ---------------------------------------------------------------------------
# 1. Public API, Constants & Stdlib-Only Contract
# ---------------------------------------------------------------------------


def test_public_api_constants_and_stdlib_only_contract() -> None:
    assert AD_ROAS_SCHEMA_VERSION == "ad-roas-1.0"
    assert SUPPORTED_AD_CHANNELS == (
        "meta",
        "google",
        "tiktok_ads",
        "etsy_ads",
        "pinterest",
        "amazon_ppc",
        "email_klaviyo",
    )
    assert AD_VERDICTS == ("SCALE", "OPTIMIZE", "CAP_BUDGET", "PAUSE_IMMEDIATELY")
    assert set(ad_roas.__all__) == {
        "AD_ROAS_SCHEMA_VERSION",
        "SUPPORTED_AD_CHANNELS",
        "AD_VERDICTS",
        "analyze_ad_roas",
        "make_demo_ad_campaigns",
        "render_ad_roas_terminal",
        "render_ad_roas_markdown",
    }

    # Verify ad_roas.py imports Python stdlib modules only (zero third-party deps)
    src_path = Path(ad_roas.__file__).resolve()
    tree = ast.parse(src_path.read_text(encoding="utf-8"))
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
# 2. Golden Demo Campaigns: All 4 Verdicts, Exact Math & Budget Conservation
# ---------------------------------------------------------------------------


def test_demo_campaigns_all_verdicts_conservation_lift_and_citations() -> None:
    campaigns = make_demo_ad_campaigns(seed=42, shop="Studio Crafted")
    assert len(campaigns) == 6
    assert {c["channel"] for c in campaigns} == {
        "meta",
        "google",
        "tiktok_ads",
        "etsy_ads",
        "pinterest",
        "email_klaviyo",
    }
    assert [c["citation"] for c in campaigns] == [f"[ads_export.csv:{i}]" for i in range(2, 8)]

    report = analyze_ad_roas(campaigns)
    # Deterministic idempotency
    assert report == analyze_ad_roas(campaigns)

    assert report["schema_version"] == AD_ROAS_SCHEMA_VERSION
    assert report["shop"] == "Studio Crafted"
    assert report["period_days"] == 7
    assert report["contribution_margin_pct"] == 55.0
    assert report["contribution_margin_source"] == "default"
    assert report["target_profit_margin_pct"] == 15.0
    assert report["break_even_roas"] == 1.82
    assert report["target_roas"] == 2.5
    assert report["scale_poas_threshold"] == 1.375
    assert report["deterministic"] is True
    assert report["free"] is True
    assert report["offline"] is True

    # All 4 verdicts are represented
    verdicts_seen = {c["verdict"] for c in report["campaigns"]}
    assert verdicts_seen == set(AD_VERDICTS)
    assert report["by_verdict"]["SCALE"]["count"] == 2
    assert report["by_verdict"]["OPTIMIZE"]["count"] == 1
    assert report["by_verdict"]["CAP_BUDGET"]["count"] == 1
    assert report["by_verdict"]["PAUSE_IMMEDIATELY"]["count"] == 2

    # Verbatim citations preserved on every campaign and reallocation shift
    assert [c["citation"] for c in report["campaigns"]] == [
        f"[ads_export.csv:{i}]" for i in range(2, 8)
    ]

    # Exact portfolio totals
    assert report["campaign_count"] == 6
    assert report["total_spend_cents"] == 240000
    assert report["total_spend_usd"] == 2400.0
    assert report["total_attributed_revenue_cents"] == 520600
    assert report["total_attributed_revenue_usd"] == 5206.0
    assert report["total_gross_contribution_cents"] == 286330
    assert report["total_gross_contribution_usd"] == 2863.3
    assert report["total_net_profit_after_ads_cents"] == 46330
    assert report["total_net_profit_after_ads_usd"] == 463.3
    assert report["blended_roas"] == 2.17
    assert report["blended_mer"] == 2.17
    assert report["blended_poas"] == 1.193
    # Wasted spend = PAUSE ($260 + $550) + CAP_BUDGET ($640) = $1,450.00
    assert report["wasted_spend_cents"] == 145000
    assert report["wasted_spend_usd"] == 1450.0

    # Zero-sum budget reallocation conservation proof
    plan = report["reallocation_plan"]
    assert report["budget_conservation_verified"] is True
    assert plan["budget_conservation_verified"] is True
    assert plan["mode"] == "zero_sum_reallocation"
    assert plan["recipient_tier"] == "SCALE"

    shifts_out_sum = sum(s["shift_cents"] for s in plan["shifts_out"])
    shifts_in_sum = sum(s["shift_cents"] for s in plan["shifts_in"])
    # Cuts: $550 (100% TikTok) + $260 (100% Pinterest) + $160 (25% of $640 Meta) = $970.00
    assert shifts_out_sum == 97000
    assert shifts_in_sum == 97000
    assert plan["reallocated_budget_cents"] == 97000
    assert plan["cash_retained_cents"] == 0
    assert shifts_in_sum == shifts_out_sum == plan["reallocated_budget_cents"]

    # Hamilton largest-remainder split across 2 SCALE campaigns (weights 3.400 and 0.925):
    # 97000 * 3.400 / 4.325 = 76254.335... and 97000 * 0.925 / 4.325 = 20745.664...
    # Remainder 0.664 > 0.335 gives the extra penny to CMP-GOOG-02!
    by_in_id = {s["campaign_id"]: s for s in plan["shifts_in"]}
    assert by_in_id["CMP-KLAV-01"]["shift_cents"] == 76254
    assert by_in_id["CMP-GOOG-02"]["shift_cents"] == 20746

    # Positive period & 30-day profit lift
    assert plan["prevented_net_loss_cents"] == 38535
    assert plan["projected_period_profit_lift_usd"] > 0
    assert plan["projected_30d_profit_lift_usd"] > plan["projected_period_profit_lift_usd"]
    assert report["projected_period_profit_lift_usd"] == plan["projected_period_profit_lift_usd"]
    assert report["projected_30d_profit_lift_usd"] == plan["projected_30d_profit_lift_usd"]
    expected_30d = int(
        (Decimal(plan["projected_period_profit_lift_cents"]) * Decimal(30) / Decimal(7)).quantize(
            Decimal(1), rounding=ROUND_HALF_UP
        )
    )
    assert plan["projected_30d_profit_lift_cents"] == expected_30d

    # Alternate seeds remain deterministic, differ from seed=42, and cover all 4 verdicts
    alt_campaigns = make_demo_ad_campaigns(seed=99)
    assert alt_campaigns == make_demo_ad_campaigns(seed=99)
    assert [c["spend_usd"] for c in alt_campaigns] != [c["spend_usd"] for c in campaigns]
    alt_report = analyze_ad_roas(alt_campaigns)
    assert {c["verdict"] for c in alt_report["campaigns"]} == set(AD_VERDICTS)
    assert alt_report["budget_conservation_verified"] is True


# ---------------------------------------------------------------------------
# 3. Deriving Contribution Margin From Golden `build_daily_close()`
# ---------------------------------------------------------------------------


def test_derives_contribution_margin_from_golden_daily_close(tmp_path: Path) -> None:
    folder = make_seller_demo_folder(tmp_path / "shop", seed=42)
    events, _ = ingest_seller_folder(folder)
    close = build_daily_close(
        events,
        build_seller_briefing(events),
        run_all_scenarios(events),
        date_str="2026-10-10",
        shop="Maya Craft Studio",
        source_folder=folder,
    )
    # Golden demo close: GMV=274.00, fees=16.71, shipping=24.00, cogs=64.20 -> profit=169.09
    # Exact contribution margin = 169.09 / 274.00 * 100 = 61.711678... -> 61.71%
    campaigns = make_demo_ad_campaigns(seed=42)
    report = analyze_ad_roas(campaigns, close=close)

    assert report["contribution_margin_source"] == "daily_close"
    assert report["contribution_margin_pct"] == 61.71
    assert report["shop"] == "Maya Craft Studio"
    assert report["break_even_roas"] == 1.62
    assert report["target_roas"] == 2.14
    assert report["scale_poas_threshold"] > 1.0
    assert {c["verdict"] for c in report["campaigns"]} == set(AD_VERDICTS)
    assert report["budget_conservation_verified"] is True

    # Explicit contribution_margin_pct takes precedence over close
    override_report = analyze_ad_roas(campaigns, contribution_margin_pct=40.0, close=close)
    assert override_report["contribution_margin_source"] == "explicit"
    assert override_report["contribution_margin_pct"] == 40.0
    assert override_report["break_even_roas"] == 2.5

    # Close with zero GMV gracefully falls back to 55.0% default
    zero_gmv_close = {"shop": "Quiet Shop", "kpis": {"gmv": 0.0, "fees": 0.0, "shipping": 0.0, "cogs": 0.0}}
    fallback_report = analyze_ad_roas(campaigns, close=zero_gmv_close)
    assert fallback_report["contribution_margin_source"] == "default"
    assert fallback_report["contribution_margin_pct"] == 55.0
    assert fallback_report["shop"] == "Quiet Shop"


# ---------------------------------------------------------------------------
# 4. Exact Formulas, Verdict Threshold Boundaries & OPTIMIZE Fallback
# ---------------------------------------------------------------------------


def test_exact_verdict_boundaries_cpa_aov_and_fallback_citation() -> None:
    # At 50% margin & 10% target profit:
    # break_even_roas = 2.00, target_roas = 2.50, scale_poas_threshold = 1.25
    campaigns = [
        {
            "campaign_id": "B-PAUSE",
            "channel": "meta",
            "name": "Below 0.85 POAS",
            "spend_usd": 100.00,
            "attributed_revenue_usd": 169.80,  # contrib = 84.90 -> POAS 0.849
            "orders": 4,
            "clicks": 200,
        },
        {
            "campaign_id": "B-CAP-LOW",
            "channel": "google",
            "name": "Exact 0.85 POAS",
            "spend_usd": 100.00,
            "attributed_revenue_usd": 170.00,  # contrib = 85.00 -> POAS 0.850
            "orders": 5,
        },
        {
            "campaign_id": "B-CAP-HIGH",
            "channel": "pinterest",
            "name": "Just Under 1.00 POAS",
            "spend_usd": 100.00,
            "attributed_revenue_usd": 199.80,  # contrib = 99.90 -> POAS 0.999
            "orders": 5,
        },
        {
            "campaign_id": "B-OPT-LOW",
            "channel": "etsy_ads",
            "name": "Exact 1.00 POAS",
            "spend_usd": 100.00,
            "attributed_revenue_usd": 200.00,  # contrib = 100.00 -> POAS 1.000
            "orders": 4,
        },
        {
            "campaign_id": "B-OPT-HIGH",
            "channel": "amazon_ppc",
            "name": "Just Under Scale POAS",
            "spend_usd": 100.00,
            "attributed_revenue_usd": 249.80,  # contrib = 124.90 -> POAS 1.249
            "orders": 5,
        },
        {
            "campaign_id": "B-SCALE",
            "channel": "email_klaviyo",
            "name": "Exact 1.25 Scale POAS",
            "spend_usd": 100.00,
            "attributed_revenue_usd": 250.00,  # contrib = 125.00 -> POAS 1.250
            "orders": 5,
            "clicks": 100,
        },
    ]

    rep = analyze_ad_roas(
        campaigns,
        contribution_margin_pct=50.0,
        target_profit_margin_pct=10.0,
        period_days=30,
    )
    assert rep["break_even_roas"] == 2.0
    assert rep["target_roas"] == 2.5
    assert rep["scale_poas_threshold"] == 1.25

    by_id = {c["campaign_id"]: c for c in rep["campaigns"]}
    assert by_id["B-PAUSE"]["verdict"] == "PAUSE_IMMEDIATELY"
    assert by_id["B-CAP-LOW"]["verdict"] == "CAP_BUDGET"
    assert by_id["B-CAP-HIGH"]["verdict"] == "CAP_BUDGET"
    assert by_id["B-OPT-LOW"]["verdict"] == "OPTIMIZE"
    assert by_id["B-OPT-HIGH"]["verdict"] == "OPTIMIZE"
    assert by_id["B-SCALE"]["verdict"] == "SCALE"

    # Fallback citation format `[ads:<channel>:<campaign_id>]`
    assert by_id["B-SCALE"]["citation"] == "[ads:email_klaviyo:B-SCALE]"
    # Exact unit metrics on B-SCALE: spend $100, rev $250, 5 orders -> CPA $20, AOV $50, MaxCPA $25
    assert by_id["B-SCALE"]["cpa_usd"] == 20.0
    assert by_id["B-SCALE"]["aov_usd"] == 50.0
    assert by_id["B-SCALE"]["max_allowable_cpa_usd"] == 25.0
    assert by_id["B-SCALE"]["cpc_usd"] == 1.0
    assert by_id["B-SCALE"]["cvr_pct"] == 5.0
    assert by_id["B-SCALE"]["net_profit_after_ads_cents"] == 2500

    # At period_days == 30, period lift == 30d lift identically
    assert rep["projected_period_profit_lift_usd"] == rep["projected_30d_profit_lift_usd"]


def test_optimize_fallback_recipients_and_randomized_hamilton_conservation() -> None:
    # No SCALE campaigns present -> OPTIMIZE campaigns with poas > 1.0 receive freed budget,
    # while an OPTIMIZE campaign at exact poas == 1.0 is excluded.
    campaigns = [
        {
            "campaign_id": "CUT-1",
            "channel": "tiktok_ads",
            "name": "Bleeder",
            "spend_usd": 100.00,
            "attributed_revenue_usd": 80.00,  # POAS 0.44 -> PAUSE
            "orders": 2,
        },
        {
            "campaign_id": "OPT-EVEN",
            "channel": "meta",
            "name": "Exact Break-Even",
            "spend_usd": 100.00,
            "attributed_revenue_usd": 200.00,  # at 50% margin -> POAS 1.000 (excluded)
            "orders": 4,
        },
        {
            "campaign_id": "OPT-A",
            "channel": "google",
            "name": "Optimize A",
            "spend_usd": 100.00,
            "attributed_revenue_usd": 220.00,  # POAS 1.100 (weight 0.100)
            "orders": 4,
        },
        {
            "campaign_id": "OPT-B",
            "channel": "etsy_ads",
            "name": "Optimize B",
            "spend_usd": 100.00,
            "attributed_revenue_usd": 240.00,  # POAS 1.200 (weight 0.200)
            "orders": 5,
        },
    ]
    rep = analyze_ad_roas(
        campaigns,
        contribution_margin_pct=50.0,
        target_profit_margin_pct=15.0,  # target_roas=2.86, scale_poas=1.43
    )
    plan = rep["reallocation_plan"]
    assert plan["recipient_tier"] == "OPTIMIZE"
    assert plan["budget_conservation_verified"] is True
    by_in = {s["campaign_id"]: s["shift_cents"] for s in plan["shifts_in"]}
    assert set(by_in.keys()) == {"OPT-A", "OPT-B"}
    # Exact 1:2 ratio across 10000 cents -> 3333 and 6667 cents
    assert by_in["OPT-A"] == 3333
    assert by_in["OPT-B"] == 6667
    assert sum(by_in.values()) == 10000

    # Randomized fuzz invariant: 50 multi-campaign portfolios maintain 0-cent conservation drift
    rng = random.Random(202608)
    for _ in range(50):
        n = rng.randint(2, 12)
        rand_camps: list[dict[str, Any]] = []
        for i in range(n):
            spend = round(rng.uniform(10.0, 2000.0), 2)
            roas_m = rng.choice([0.4, 0.9, 1.6, 1.9, 2.8, 5.1])
            rev = round(spend * roas_m, 2)
            rand_camps.append(
                {
                    "campaign_id": f"R-{i:02d}",
                    "channel": SUPPORTED_AD_CHANNELS[i % len(SUPPORTED_AD_CHANNELS)],
                    "name": f"Rand {i}",
                    "spend_usd": spend,
                    "attributed_revenue_usd": rev,
                    "orders": rng.randint(0, 50),
                }
            )
        r = analyze_ad_roas(rand_camps)
        p = r["reallocation_plan"]
        assert r["budget_conservation_verified"] is True
        assert p["sum_shifts_in_cents"] + p["cash_retained_cents"] == p["sum_shifts_out_cents"]
        assert (
            sum(c["gross_contribution_cents"] for c in r["campaigns"])
            - sum(c["spend_cents"] for c in r["campaigns"])
            == r["total_net_profit_after_ads_cents"]
        )


# ---------------------------------------------------------------------------
# 5. Regimes: All-Profitable, All-Unprofitable, Zero-Spend, Empty, Validation
# ---------------------------------------------------------------------------


def test_all_profitable_zero_reallocation() -> None:
    campaigns = [
        {
            "campaign_id": "WIN-1",
            "channel": "google",
            "name": "Brand Exact",
            "spend_usd": 300.00,
            "attributed_revenue_usd": 1200.00,  # POAS 2.20 -> SCALE
            "orders": 30,
        },
        {
            "campaign_id": "WIN-2",
            "channel": "etsy_ads",
            "name": "Steady Search",
            "spend_usd": 200.00,
            "attributed_revenue_usd": 420.00,  # POAS 1.155 -> OPTIMIZE
            "orders": 12,
        },
    ]
    rep = analyze_ad_roas(campaigns, contribution_margin_pct=55.0, target_profit_margin_pct=15.0)
    plan = rep["reallocation_plan"]

    assert rep["wasted_spend_cents"] == 0
    assert rep["wasted_spend_usd"] == 0.0
    assert plan["mode"] == "hold_steady"
    assert plan["freed_budget_cents"] == 0
    assert plan["reallocated_budget_cents"] == 0
    assert plan["cash_retained_cents"] == 0
    assert plan["shifts_out"] == []
    assert plan["shifts_in"] == []
    assert plan["projected_period_profit_lift_usd"] == 0.0
    assert plan["projected_30d_profit_lift_usd"] == 0.0
    assert rep["budget_conservation_verified"] is True


def test_all_unprofitable_100pct_pause_cash_saved_equals_prevented_net_loss() -> None:
    campaigns = [
        {
            "campaign_id": "LOSS-1",
            "channel": "tiktok_ads",
            "name": "Cold Broad 1",
            "spend_usd": 500.00,
            "attributed_revenue_usd": 400.00,  # contrib = $220.00, net = -$280.00, POAS = 0.44
            "orders": 10,
        },
        {
            "campaign_id": "LOSS-2",
            "channel": "meta",
            "name": "Cold Broad 2",
            "spend_usd": 300.00,
            "attributed_revenue_usd": 100.00,  # contrib = $55.00, net = -$245.00, POAS = 0.183
            "orders": 3,
        },
    ]
    rep = analyze_ad_roas(
        campaigns,
        contribution_margin_pct=55.0,
        target_profit_margin_pct=15.0,
        period_days=7,
    )
    plan = rep["reallocation_plan"]

    assert rep["by_verdict"]["PAUSE_IMMEDIATELY"]["count"] == 2
    assert rep["total_spend_usd"] == 800.0
    assert rep["wasted_spend_usd"] == 800.0
    assert rep["total_net_profit_after_ads_usd"] == -525.0

    # 100% paused -> cash retained == full $800 spend, prevented net loss == $525.00
    assert plan["mode"] == "cash_preservation"
    assert plan["recipient_tier"] == "NONE"
    assert plan["shifts_in"] == []
    assert len(plan["shifts_out"]) == 2
    assert plan["sum_shifts_out_cents"] == 80000
    assert plan["cash_retained_cents"] == 80000
    assert plan["cash_retained_usd"] == 800.0
    assert plan["reallocated_budget_cents"] == 0
    assert plan["prevented_net_loss_cents"] == 52500
    assert plan["prevented_net_loss_usd"] == 525.0
    assert plan["projected_period_profit_lift_usd"] == abs(rep["total_net_profit_after_ads_usd"])
    assert plan["projected_30d_profit_lift_usd"] == 2250.0  # 525 * 30 / 7 = 2250.00 exact
    assert rep["budget_conservation_verified"] is True


def test_zero_spend_zero_orders_and_empty_list() -> None:
    # Empty list
    empty_rep = analyze_ad_roas([])
    assert empty_rep["campaign_count"] == 0
    assert empty_rep["total_spend_usd"] == 0.0
    assert empty_rep["total_attributed_revenue_usd"] == 0.0
    assert empty_rep["blended_mer"] == 0.0
    assert empty_rep["blended_roas"] == 0.0
    assert empty_rep["blended_poas"] == 0.0
    assert empty_rep["wasted_spend_usd"] == 0.0
    assert empty_rep["budget_conservation_verified"] is True
    assert empty_rep["break_even_roas"] == 1.82
    assert empty_rep["target_roas"] == 2.5

    # Zero-spend & zero-order campaigns
    edge_camps = [
        {
            "campaign_id": "ZERO-SPEND",
            "channel": "pinterest",
            "name": "Draft Campaign",
            "spend_usd": 0.0,
            "attributed_revenue_usd": 0.0,
            "orders": 0,
        },
        {
            "campaign_id": "ZERO-ORDERS",
            "channel": "meta",
            "name": "Zero Conversions",
            "spend_usd": 75.00,
            "attributed_revenue_usd": 0.0,
            "orders": 0,
            "clicks": 150,
        },
    ]
    edge_rep = analyze_ad_roas(edge_camps)
    by_id = {c["campaign_id"]: c for c in edge_rep["campaigns"]}
    assert by_id["ZERO-SPEND"]["roas"] == 0.0
    assert by_id["ZERO-SPEND"]["poas"] == 0.0
    assert by_id["ZERO-SPEND"]["verdict"] == "OPTIMIZE"

    assert by_id["ZERO-ORDERS"]["roas"] == 0.0
    assert by_id["ZERO-ORDERS"]["poas"] == 0.0
    assert by_id["ZERO-ORDERS"]["cpa_usd"] == 0.0
    assert by_id["ZERO-ORDERS"]["aov_usd"] == 0.0
    assert by_id["ZERO-ORDERS"]["max_allowable_cpa_usd"] == 0.0
    assert by_id["ZERO-ORDERS"]["verdict"] == "PAUSE_IMMEDIATELY"
    assert edge_rep["reallocation_plan"]["prevented_net_loss_usd"] == 75.0
    assert edge_rep["budget_conservation_verified"] is True


@pytest.mark.parametrize(
    "kwargs",
    [
        {"contribution_margin_pct": 0.0},
        {"contribution_margin_pct": -10.0},
        {"contribution_margin_pct": 100.1},
        {"contribution_margin_pct": float("nan")},
        {"contribution_margin_pct": float("inf")},
        {"contribution_margin_pct": True},
        {"contribution_margin_pct": 55.0, "target_profit_margin_pct": -1.0},
        {"contribution_margin_pct": 55.0, "target_profit_margin_pct": 55.0},
        {"contribution_margin_pct": 55.0, "target_profit_margin_pct": 60.0},
        {"period_days": 0},
        {"period_days": -7},
        {"period_days": True},
        {"period_days": 7.5},
    ],
)
def test_invalid_parameters_raise_value_error(kwargs: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        analyze_ad_roas([], **kwargs)


def test_invalid_campaign_and_negative_margin_close_raise_value_error() -> None:
    with pytest.raises(ValueError):
        analyze_ad_roas("not-a-list")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        analyze_ad_roas([{"campaign_id": "NEG", "channel": "meta", "spend_usd": -5.0}])
    with pytest.raises(ValueError):
        analyze_ad_roas([{"campaign_id": "NEG-REV", "channel": "meta", "spend_usd": 10.0, "attributed_revenue_usd": -1.0}])
    with pytest.raises(ValueError):
        analyze_ad_roas([{"campaign_id": "NEG-ORD", "channel": "meta", "spend_usd": 10.0, "orders": -2}])
    with pytest.raises(ValueError):
        # Underwater close -> negative contribution margin
        bad_close = {"kpis": {"gmv": 100.0, "fees": 20.0, "shipping": 30.0, "cogs": 60.0}}
        analyze_ad_roas([], close=bad_close)


# ---------------------------------------------------------------------------
# 6. Pure-Sidecar Non-Mutation & Terminal / Markdown Renderers
# ---------------------------------------------------------------------------


def test_pure_sidecar_non_mutation_and_renderers() -> None:
    campaigns = make_demo_ad_campaigns(seed=42, shop="Craft & Co | Studio")
    campaigns[0]["name"] = "VIP Flows | High Margin"  # exercise markdown pipe escaping
    close_input: dict[str, Any] = {
        "shop": "Craft & Co | Studio",
        "kpis": {"gmv": 1000.0, "fees": 85.0, "shipping": 65.0, "cogs": 300.0},
    }
    campaigns_before = copy.deepcopy(campaigns)
    close_before = copy.deepcopy(close_input)

    report = analyze_ad_roas(campaigns, close=close_input)
    assert campaigns == campaigns_before
    assert close_input == close_before

    report_before = copy.deepcopy(report)
    terminal_out = render_ad_roas_terminal(report)
    markdown_out = render_ad_roas_markdown(report)
    assert report == report_before

    # Verify rich terminal output
    assert "OMNI-ONE AD-SPEND POAS & STOP-LOSS REALLOCATOR" in terminal_out
    assert "Craft & Co | Studio" in terminal_out
    assert "Break-Even ROAS: 1.82x" in terminal_out
    assert "Target ROAS: 2.50x" in terminal_out
    assert "ZERO-SUM BUDGET REALLOCATION PLAN" in terminal_out
    for verdict in AD_VERDICTS:
        assert verdict in terminal_out
    for i in range(2, 8):
        assert f"[ads_export.csv:{i}]" in terminal_out

    # Verify rich Markdown output
    assert "## Omni-One Ad-Spend POAS & Stop-Loss Reallocator:" in markdown_out
    assert "VIP Flows \\| High Margin" in markdown_out
    assert "### Campaign POAS & Stop-Loss Scoreboard" in markdown_out
    assert "### Verdict Breakdown" in markdown_out
    assert "### Zero-Sum Budget Reallocation Plan" in markdown_out
    assert "#### Shifts Out (Stop-Loss Cuts)" in markdown_out
    assert "#### Shifts In (Hamilton POAS-Weighted Reallocation)" in markdown_out
    for i in range(2, 8):
        assert f"[ads_export.csv:{i}]" in markdown_out

    # Graceful rendering for empty report & cash-preservation report
    empty_term = render_ad_roas_terminal(analyze_ad_roas([]))
    empty_md = render_ad_roas_markdown(analyze_ad_roas([]))
    assert "No ad campaigns provided." in empty_term
    assert "_No ad campaigns provided._" in empty_md

    cash_pres_rep = analyze_ad_roas(
        [{"campaign_id": "L1", "channel": "meta", "name": "Loss", "spend_usd": 100.0, "attributed_revenue_usd": 50.0, "orders": 1}]
    )
    cash_term = render_ad_roas_terminal(cash_pres_rep)
    cash_md = render_ad_roas_markdown(cash_pres_rep)
    assert "CASH_PRESERVATION" in cash_term
    assert "Cash Retained in Treasury" in cash_term
    assert "cash_preservation" in cash_md
