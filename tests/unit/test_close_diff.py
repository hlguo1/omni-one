"""Unit tests for Cryptographic Close Diff & Profit Variance Bridge (close_diff.py)."""
from __future__ import annotations

import copy
import random

import pytest

from omni_one.packs.close_diff import (
    diff_closes,
    make_demo_diff_pair,
    render_diff_markdown,
    render_diff_terminal,
)


def test_make_demo_diff_pair_deterministic_and_chained():
    day1_a, day2_a = make_demo_diff_pair()
    day1_b, day2_b = make_demo_diff_pair()

    # Bit-for-bit deterministic across repeated invocations
    assert day1_a == day1_b
    assert day2_a == day2_b

    # Day 2 is cryptographically chained to Day 1
    assert day1_a["proof"]["chain_prev"] == "GENESIS"
    assert day2_a["proof"]["chain_prev"] == day1_a["proof"]["chain_hash"]
    assert len(day1_a["proof"]["chain_hash"]) == 64

    diff = diff_closes(day1_a, day2_a)
    assert diff["deterministic"] is True
    assert diff["free"] is True
    assert diff["offline"] is True
    assert diff["label_a"] == "2026-10-10"
    assert diff["label_b"] == "2026-10-11"
    assert "\n" not in diff["headline"]
    assert "CHAIN_INTACT" in diff["headline"]

    # VCP chain audit verified intact
    vcp = diff["vcp_chain"]
    assert vcp["chain_status"] == "CHAIN_INTACT"
    assert vcp["chain_intact"] is True
    assert vcp["root_a"] == day1_a["proof"]["evidence_root"]
    assert vcp["root_b"] == day2_a["proof"]["evidence_root"]
    assert vcp["digest_a"] == day1_a["proof"]["close_digest"]
    assert vcp["digest_b"] == day2_a["proof"]["close_digest"]

    # Profit variance bridge math is exact
    bridge = diff["profit_bridge"]
    assert bridge["gmv_delta_usd"] > 0
    assert bridge["fees_impact_usd"] < 0
    assert bridge["shipping_impact_usd"] < 0
    assert bridge["cogs_impact_usd"] < 0
    assert bridge["true_profit_delta_usd"] > 0
    assert abs(bridge["bridge_residual_usd"]) <= 0.01
    assert isinstance(bridge["margin_delta_bps"], int)
    assert bridge["orders_delta"] == 3
    assert bridge["money_at_risk_delta_usd"] < 0

    # SKU movers show both gainers and decliners
    movers = diff["sku_movers"]
    gainer_names = [g["product"] for g in movers["top_gainers"]]
    decliner_names = [d["product"] for d in movers["top_decliners"]]
    assert "Ceramic Mug" in gainer_names
    assert "Tote Bag Handmade" in gainer_names
    assert "Knitted Scarf" in decliner_names
    assert movers["top_gainers"][0]["profit_delta_usd"] >= movers["top_gainers"][-1]["profit_delta_usd"]

    # Reorder & operational movements
    ops = diff["operations"]
    assert ops["newly_urgent_reorders"] == ["Ceramic Mug"]
    assert ops["resolved_reorders"] == ["Tote Bag Handmade"]
    assert ops["reply_queue_delta"] < 0


def test_profit_variance_bridge_exact_math_bps_and_tamper_residual():
    close_a = {
        "date": "2026-11-01",
        "shop": "Bridge Shop",
        "kpis": {
            "gmv": 1000.00,
            "fees": 100.00,
            "shipping": 150.00,
            "cogs": 500.00,
            "true_profit": 250.00,  # 25.00% = 2500 bps
            "orders": 10,
            "money_at_risk_usd": 120.00,
        },
    }
    close_b = {
        "date": "2026-11-02",
        "shop": "Bridge Shop",
        "kpis": {
            "gmv": 1200.00,
            "fees": 90.00,      # fees dropped $10 -> +$10 profit impact
            "shipping": 180.00, # shipping rose $30 -> -$30 profit impact
            "cogs": 570.00,     # cogs rose $70 -> -$70 profit impact
            "true_profit": 360.00,  # 30.00% = 3000 bps (+500 bps)
            "orders": 12,
            "money_at_risk_usd": 40.00,
        },
    }
    diff = diff_closes(close_a, close_b, label_a="Nov 1", label_b="Nov 2")
    assert diff["label_a"] == "Nov 1"
    assert diff["label_b"] == "Nov 2"

    b = diff["profit_bridge"]
    assert b["gmv_delta_usd"] == 200.0
    assert b["fees_impact_usd"] == 10.0
    assert b["shipping_impact_usd"] == -30.0
    assert b["cogs_impact_usd"] == -70.0
    assert b["true_profit_delta_usd"] == 110.0
    assert b["bridge_residual_usd"] == 0.0
    assert b["margin_delta_bps"] == 500
    assert b["orders_delta"] == 2
    assert b["aov_a_usd"] == 100.0
    assert b["aov_b_usd"] == 100.0
    assert b["aov_delta_usd"] == 0.0
    assert b["money_at_risk_delta_usd"] == -80.0

    # Tampering true_profit independently surfaces exact unexplained bridge_residual_usd
    tampered_b = copy.deepcopy(close_b)
    tampered_b["kpis"]["true_profit"] = 400.00  # +$40 phantom profit
    diff_tampered = diff_closes(close_a, tampered_b)
    assert diff_tampered["profit_bridge"]["bridge_residual_usd"] == 40.0


def test_vcp_chain_audit_intact_broken_and_unlinked():
    day1, day2 = make_demo_diff_pair()

    # 1. Intact chain
    intact = diff_closes(day1, day2)["vcp_chain"]
    assert intact["chain_status"] == "CHAIN_INTACT"
    assert intact["chain_intact"] is True

    # 2. Broken chain: day2 claims a different prior chain_hash
    broken_day2 = copy.deepcopy(day2)
    broken_day2["proof"]["chain_prev"] = "deadbeef" * 8
    broken = diff_closes(day1, broken_day2)["vcp_chain"]
    assert broken["chain_status"] == "CHAIN_BROKEN"
    assert broken["chain_intact"] is False

    # 2b. Broken chain: day1 chain_hash altered after day2 chained to original
    tampered_day1 = copy.deepcopy(day1)
    tampered_day1["proof"]["chain_hash"] = "0" * 64
    broken2 = diff_closes(tampered_day1, day2)["vcp_chain"]
    assert broken2["chain_status"] == "CHAIN_BROKEN"
    assert broken2["chain_intact"] is False

    # 3. Unlinked: day2 starts standalone GENESIS chain
    genesis_day2 = copy.deepcopy(day2)
    genesis_day2["proof"]["chain_prev"] = "GENESIS"
    unlinked_genesis = diff_closes(day1, genesis_day2)["vcp_chain"]
    assert unlinked_genesis["chain_status"] == "UNLINKED"
    assert unlinked_genesis["chain_intact"] is False

    # 3b. Unlinked: proofs missing altogether
    unlinked_empty = diff_closes({"kpis": {"gmv": 10}}, {"kpis": {"gmv": 20}})["vcp_chain"]
    assert unlinked_empty["chain_status"] == "UNLINKED"
    assert unlinked_empty["chain_intact"] is False
    assert unlinked_empty["root_a"] == ""
    assert unlinked_empty["digest_b"] == ""


def test_sku_movers_supports_unit_economics_and_added_removed():
    close_a = {
        "kpis": {"gmv": 300.0, "fees": 30.0, "shipping": 20.0, "cogs": 100.0, "true_profit": 150.0},
        "unit_economics": {
            "skus": [
                {"product": "Alpha Mug", "gmv": 100.0, "true_profit": 40.0, "margin_pct": 40.0, "units_sold": 5},
                {"product": "Beta Scarf", "gmv": 120.0, "true_profit": 70.0, "margin_pct": 58.3, "units_sold": 3},
                {"product": "Old Pin", "gmv": 80.0, "true_profit": 40.0, "margin_pct": 50.0, "units_sold": 8},
            ]
        },
    }
    close_b = {
        "kpis": {"gmv": 360.0, "fees": 36.0, "shipping": 24.0, "cogs": 110.0, "true_profit": 190.0},
        "unit_economics": [
            {"product": "alpha mug", "gmv": 200.0, "true_profit": 110.0, "margin_pct": 55.0, "units_sold": 10},
            {"product": "Beta Scarf", "gmv": 60.0, "true_profit": 20.0, "margin_pct": 33.3, "units_sold": 2},
            {"product": "New Candle", "gmv": 100.0, "true_profit": 60.0, "margin_pct": 60.0, "units_sold": 4},
        ],
    }

    diff = diff_closes(close_a, close_b)
    movers = diff["sku_movers"]
    assert movers["added_skus"] == ["New Candle"]
    assert movers["removed_skus"] == ["Old Pin"]

    # Gainers sorted descending by profit_delta_usd: alpha mug (+70) > New Candle (+60)
    assert [g["sku_norm"] for g in movers["top_gainers"]] == ["alpha mug", "new candle"]
    assert movers["top_gainers"][0]["profit_delta_usd"] == 70.0
    assert movers["top_gainers"][0]["gmv_delta_usd"] == 100.0
    assert movers["top_gainers"][0]["margin_delta_pct"] == 15.0

    # Decliners sorted ascending (most negative first): Beta Scarf (-50) < Old Pin (-40)
    assert [d["sku_norm"] for d in movers["top_decliners"]] == ["beta scarf", "old pin"]
    assert movers["top_decliners"][0]["profit_delta_usd"] == -50.0
    assert movers["top_decliners"][0]["margin_delta_pct"] == -25.0


def test_reorder_and_operational_deltas_with_plan_fallback():
    close_a = {
        "reorder_plan": {
            "lines": [
                {"product": "Widget A", "urgency": "ORDER TODAY"},
                {"product": "Widget B", "urgency": "watch"},
            ]
        },
        "reply_queue": [{"customer": "Alice"}, {"customer": "Bob"}],
        "leaks": [{"leak": "fee_creep"}],
    }
    close_b = {
        "reorder_sheet": [
            {"product": "Widget A", "urgency": "this week"},
            {"product": "Widget C", "urgency": "ORDER TODAY"},
            {"product": "Widget D", "urgency": "ORDER TODAY"},
        ],
        "reply_queue": [{"customer": "Alice"}],
        "money_leaks": [{"leak": "fee_creep"}, {"leak": "shipping_loss"}, {"leak": "margin_dip"}],
    }
    ops = diff_closes(close_a, close_b)["operations"]
    assert ops["newly_urgent_reorders"] == ["Widget C", "Widget D"]
    assert ops["resolved_reorders"] == ["Widget A"]
    assert ops["reply_queue_delta"] == -1
    assert ops["leaks_delta"] == 2


def test_identical_empty_and_zero_gmv_edge_cases():
    # Empty dicts never raise
    empty = diff_closes({}, {})
    assert empty["profit_bridge"]["true_profit_delta_usd"] == 0.0
    assert empty["profit_bridge"]["bridge_residual_usd"] == 0.0
    assert empty["profit_bridge"]["margin_delta_bps"] == 0
    assert empty["vcp_chain"]["chain_status"] == "UNLINKED"
    assert "\n" not in empty["headline"]

    # Zero GMV -> positive GMV and reverse
    zero_c = {"kpis": {"gmv": 0.0, "fees": 0.0, "shipping": 0.0, "cogs": 0.0, "true_profit": 0.0, "orders": 0}}
    pos_c = {"kpis": {"gmv": 200.0, "fees": 20.0, "shipping": 10.0, "cogs": 70.0, "true_profit": 100.0, "orders": 4}}
    up = diff_closes(zero_c, pos_c)
    assert up["profit_bridge"]["margin_delta_bps"] == 5000
    assert up["profit_bridge"]["aov_delta_usd"] == 50.0
    down = diff_closes(pos_c, zero_c)
    assert down["profit_bridge"]["margin_delta_bps"] == -5000
    assert down["profit_bridge"]["aov_delta_usd"] == -50.0

    # Identical real close produces zero deltas
    day1, _ = make_demo_diff_pair()
    same = diff_closes(day1, day1)
    assert same["profit_bridge"]["true_profit_delta_usd"] == 0.0
    assert same["profit_bridge"]["bridge_residual_usd"] == 0.0
    assert same["profit_bridge"]["margin_delta_bps"] == 0
    assert same["sku_movers"]["top_gainers"] == []
    assert same["sku_movers"]["top_decliners"] == []
    assert same["operations"]["newly_urgent_reorders"] == []
    assert same["operations"]["resolved_reorders"] == []


def test_pure_sidecar_does_not_mutate_inputs():
    day1, day2 = make_demo_diff_pair()
    snap1 = copy.deepcopy(day1)
    snap2 = copy.deepcopy(day2)

    _ = diff_closes(day1, day2)

    assert day1 == snap1
    assert day2 == snap2


def test_render_diff_terminal_and_markdown():
    day1, day2 = make_demo_diff_pair()
    diff = diff_closes(day1, day2)

    term = render_diff_terminal(diff)
    assert "OMNI-ONE CLOSE DIFF | 2026-10-10 -> 2026-10-11" in term
    assert "PROFIT VARIANCE BRIDGE" in term
    assert "GMV Change" in term
    assert "Platform & Payment Fees Impact" in term
    assert "SKU MOVERS" in term
    assert "+ Ceramic Mug" in term
    assert "- Knitted Scarf" in term
    assert "CHAIN_INTACT" in term

    md = render_diff_markdown(diff)
    assert "## Omni-One Close Diff: `2026-10-10` -> `2026-10-11`" in md
    assert "| Driver | 2026-10-10 | 2026-10-11 | Profit Impact |" in md
    assert "| **True Profit** |" in md
    assert "| + Gainer | Ceramic Mug |" in md
    assert "| - Decliner | Knitted Scarf |" in md
    assert "**Chain Status**: `CHAIN_INTACT`" in md

    # Empty diff renders cleanly too
    empty_diff = diff_closes({}, {})
    assert "UNLINKED" in render_diff_terminal(empty_diff)
    assert "UNLINKED" in render_diff_markdown(empty_diff)


@pytest.mark.parametrize("seed", [1, 7, 42, 99])
def test_bridge_residual_invariant_randomized_sweep(seed: int):
    rng = random.Random(seed)
    for _ in range(50):
        gmv_a = round(rng.uniform(0.0, 10000.0), 2)
        fees_a = round(rng.uniform(0.0, 1500.0), 2)
        ship_a = round(rng.uniform(0.0, 1200.0), 2)
        cogs_a = round(rng.uniform(0.0, 5000.0), 2)
        tp_a = round(gmv_a - fees_a - ship_a - cogs_a, 2)

        gmv_b = round(rng.uniform(0.0, 10000.0), 2)
        fees_b = round(rng.uniform(0.0, 1500.0), 2)
        ship_b = round(rng.uniform(0.0, 1200.0), 2)
        cogs_b = round(rng.uniform(0.0, 5000.0), 2)
        tp_b = round(gmv_b - fees_b - ship_b - cogs_b, 2)

        ca = {"kpis": {"gmv": gmv_a, "fees": fees_a, "shipping": ship_a, "cogs": cogs_a, "true_profit": tp_a}}
        cb = {"kpis": {"gmv": gmv_b, "fees": fees_b, "shipping": ship_b, "cogs": cogs_b, "true_profit": tp_b}}
        bridge = diff_closes(ca, cb)["profit_bridge"]
        assert abs(bridge["bridge_residual_usd"]) <= 0.01
