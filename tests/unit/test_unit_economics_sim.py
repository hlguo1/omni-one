"""Unit tests for Unit Economics SKU P&L, Reorder Optimizer & Counterfactual Simulator."""
from __future__ import annotations

from pathlib import Path

from omni_one.packs.seller_close import build_daily_close
from omni_one.packs.seller_os import build_seller_briefing, ingest_seller_folder, make_seller_demo_folder
from omni_one.packs.seller_scenarios import run_all_scenarios
from omni_one.packs.unit_economics import (
    build_profit_playbooks,
    build_sku_pnl,
    compute_health_score,
    extract_supplier_catalog,
    optimize_reorders,
    simulate_what_if,
    sku_pnl_to_csv,
)


def _make_custom_non_demo_shop(root: Path) -> Path:
    """Create a realistic shop with non-demo SKUs (coffee, hoodie, candle, dead-stock coaster)."""
    root.mkdir(parents=True, exist_ok=True)
    (root / "shopify_orders.csv").write_text(
        "order_id,date,product,qty,gross_usd,fee_usd,shipping_usd,channel\n"
        "101,2026-10-10,Artisan Espresso Roast,10,220.00,6.68,12.00,shopify\n"
        "102,2026-10-10,Organic Cotton Hoodie,4,260.00,39.00,24.00,amazon\n"
        "103,2026-10-10,Lavender Soy Candle,6,90.00,13.50,42.00,etsy\n",
        encoding="utf-8",
    )
    (root / "inventory.csv").write_text(
        "sku,product,on_hand,sold_last_7d,lead_time_days,supplier\n"
        "ESP-1,Artisan Espresso Roast,2,10,5,RoastCo\n"
        "HDY-1,Organic Cotton Hoodie,12,4,7,LoomMill\n"
        "CND-1,Lavender Soy Candle,15,6,7,WaxWorks\n"
        "CST-1,Cork Coaster Pack,40,0,7,WoodCraft\n",
        encoding="utf-8",
    )
    (root / "supplier_invoice.txt").write_text(
        "Invoice #9901 - RoastCo & LoomMill & WaxWorks\n"
        "Artisan Espresso Roast - 50 units @ $6.50 = $325.00\n"
        "Organic Cotton Hoodie - 20 units @ $28.00 = $560.00\n"
        "Lavender Soy Candle - 40 units @ $8.00 = $320.00\n",
        encoding="utf-8",
    )
    return root


def test_universal_supplier_cogs_matches_non_demo_skus(tmp_path: Path):
    """Universal invoice matcher must resolve arbitrary SKUs without a hardcoded 7-word list."""
    shop_dir = _make_custom_non_demo_shop(tmp_path / "coffee_shop")
    events, _ = ingest_seller_folder(shop_dir)
    catalog, _drifts = extract_supplier_catalog(events)

    assert any("espresso" in k for k in catalog)
    assert any("hoodie" in k for k in catalog)
    assert any("candle" in k for k in catalog)

    pnl = build_sku_pnl(events)
    by_prod = {r["product"]: r for r in pnl["skus"]}

    # Artisan Espresso Roast: 10 units @ $6.50 = $65 COGS, stockout emergency (2 on hand, 10 sold/7d -> 1.4d left)
    esp = by_prod["Artisan Espresso Roast"]
    assert esp["cogs"] == 65.0
    assert esp["cogs_source"] == "invoice_today"
    assert esp["quadrant"] == "STOCKOUT_EMERGENCY"
    assert esp["true_profit"] == round(220.0 - 6.68 - 12.0 - 65.0, 2)

    # Lavender Soy Candle: GMV $90 - fees $13.50 - ship $42 - COGS $48 = -$13.50 -> MARGIN_BLEEDER
    cnd = by_prod["Lavender Soy Candle"]
    assert cnd["cogs"] == 48.0
    assert cnd["true_profit"] < 0
    assert cnd["quadrant"] == "MARGIN_BLEEDER"

    # Cork Coaster Pack: 40 on hand, 0 sold -> DEAD_STOCK
    cst = by_prod["Cork Coaster Pack"]
    assert cst["quadrant"] == "DEAD_STOCK"

    # CSV export includes headers and every SKU
    csv_text = sku_pnl_to_csv(pnl["skus"])
    assert "Artisan Espresso Roast" in csv_text
    assert "MARGIN_BLEEDER" in csv_text
    assert "DEAD_STOCK" in csv_text


def test_working_capital_knapsack_reorder_optimizer(tmp_path: Path):
    """Budget-constrained reorder optimizer allocates cash to highest ROI/$ urgent SKUs first."""
    shop_dir = _make_custom_non_demo_shop(tmp_path / "coffee_shop")
    events, _ = ingest_seller_folder(shop_dir)
    b = build_seller_briefing(events)
    scen = run_all_scenarios(events)
    close = build_daily_close(events, b, scen)

    # Unconstrained plan funds 100%
    unconstrained = optimize_reorders(close["reorder_sheet"], close["sku_pnl"], cash_budget_usd=None)
    assert unconstrained["budget_constrained"] is False
    assert unconstrained["unfunded_gap_usd"] == 0.0
    assert unconstrained["total_needed_usd"] > 0

    # Tight budget ($50) must never exceed cash_budget_usd and records deferred shortfall
    tight = optimize_reorders(close["reorder_sheet"], close["sku_pnl"], cash_budget_usd=50.0)
    assert tight["budget_constrained"] is True
    assert tight["allocated_usd"] <= 50.0
    assert tight["cash_remaining_usd"] >= 0.0
    assert round(tight["allocated_usd"] + tight["cash_remaining_usd"], 2) == 50.0
    if unconstrained["total_needed_usd"] > 50.0:
        assert tight["unfunded_gap_usd"] > 0
        assert len(tight["deferred"]) >= 1


def test_what_if_simulator_invariants(tmp_path: Path):
    """Counterfactual What-If simulator preserves baseline at 0 levers and computes exact lever deltas."""
    demo = make_seller_demo_folder(tmp_path / "demo", seed=42)
    events, _ = ingest_seller_folder(demo)
    close = build_daily_close(events, build_seller_briefing(events), run_all_scenarios(events))

    # Zero levers == exact baseline
    zero = simulate_what_if(events, close)
    assert zero["projected"]["true_profit"] == close["kpis"]["true_profit"]
    assert zero["deltas"]["profit_delta_usd"] == 0.0
    assert zero["deterministic"] is True
    assert zero["free"] is True

    # +10% price with -0.5 elasticity -> volume_factor = 0.95, GMV = 274 * 1.1 * 0.95 = 286.33
    priced = simulate_what_if(events, close, price_change_pct=10.0, elasticity=-0.5)
    assert priced["projected"]["volume_factor"] == 0.95
    assert priced["projected"]["gmv"] == round(274.0 * 1.10 * 0.95, 2)
    assert priced["deltas"]["profit_delta_usd"] > 0
    assert priced["deltas"]["annualized_profit_delta_usd"] > priced["deltas"]["profit_delta_usd"] * 50

    # COGS cut + channel shift + shipping recovery all strictly increase profit
    combined = simulate_what_if(
        events,
        close,
        cogs_reduction_pct=15.0,
        channel_shift_to_direct_pct=50.0,
        shipping_recovery_pct=40.0,
        cash_budget_usd=40.0,
    )
    assert combined["deltas"]["cogs_savings_usd"] > 0
    assert combined["deltas"]["shipping_savings_usd"] > 0
    assert combined["deltas"]["profit_delta_usd"] > 0
    assert combined["reorder_plan"]["budget_constrained"] is True
    assert combined["reorder_plan"]["allocated_usd"] <= 40.0

    # Extreme out-of-range inputs are safely clamped
    clamped = simulate_what_if(events, close, price_change_pct=999.0, cogs_reduction_pct=999.0)
    assert clamped["inputs"]["price_change_pct"] == 50.0
    assert clamped["inputs"]["cogs_reduction_pct"] == 50.0


def test_profit_playbooks_and_health_score_bounds(tmp_path: Path):
    """Playbooks rank highest-impact actions first; Operating Health Score stays within [0, 100]."""
    demo = make_seller_demo_folder(tmp_path / "demo", seed=42)
    events, _ = ingest_seller_folder(demo)
    close = build_daily_close(events, build_seller_briefing(events), run_all_scenarios(events))

    hs = close["health_score"]
    assert 0 <= hs["score"] <= 100
    assert hs["grade"] in {"A", "B", "C", "D", "F"}
    assert set(hs["pillars"].keys()) == {
        "margin_health", "inventory_health", "customer_risk_health", "leak_hygiene", "integrity"
    }

    pb = build_profit_playbooks(events, close, {"skus": close["sku_pnl"], "summary": close["sku_summary"]})
    plays = pb["plays"]
    assert len(plays) >= 1
    impacts = [p["period_upside_usd"] for p in plays]
    assert impacts == sorted(impacts, reverse=True)
    # Re-calling compute_health_score directly is deterministic
    recomputed = compute_health_score(
        close["kpis"], close["reorder_sheet"], close["reply_queue"], close["money_leaks"],
        sku_pnl={"skus": close["sku_pnl"], "summary": close["sku_summary"]},
        reconciliation=close.get("payout_reconciliation"),
    )
    assert recomputed == hs
