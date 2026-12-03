"""Unit tests for Longitudinal Close Memory & Persistent Supplier Cost Catalog."""
from __future__ import annotations

from pathlib import Path

import pytest

from omni_one.infra.store import LocalStore
from omni_one.packs.close_memory import CloseMemory
from omni_one.packs.seller_close import build_daily_close
from omni_one.packs.seller_os import build_seller_briefing, ingest_seller_folder
from omni_one.packs.seller_scenarios import run_all_scenarios


def _day_folder(root: Path, *, gmv_price: float = 25.0, qty: int = 4, invoice_cost: float | None = 8.0, angry: bool = False) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "shopify_orders.csv").write_text(
        "order_id,date,product,qty,gross_usd,fee_usd,shipping_usd,channel\n"
        f"O-1,2026-10-10,Matcha Whisk Set,{qty},{gmv_price * qty:.2f},{gmv_price * qty * 0.03:.2f},8.00,shopify\n",
        encoding="utf-8",
    )
    (root / "inventory.csv").write_text(
        "sku,product,on_hand,sold_last_7d,lead_time_days,supplier\n"
        f"MWS-1,Matcha Whisk Set,10,{qty},5,KyotoGoods\n",
        encoding="utf-8",
    )
    if invoice_cost is not None:
        (root / "supplier_invoice.txt").write_text(
            f"Invoice KyotoGoods\nMatcha Whisk Set - 20 units @ ${invoice_cost:.2f} = ${invoice_cost * 20:.2f}\n",
            encoding="utf-8",
        )
    if angry:
        (root / "instagram_dm.txt").write_text(
            "Maya: My order is late and damaged, want a refund!\n",
            encoding="utf-8",
        )
    return root


@pytest.mark.parametrize("force_json", [False, True])
def test_multiday_chain_cost_memory_drift_and_streaks(tmp_path: Path, force_json: bool):
    """Multi-day memory preserves unbroken chain, recalls COGS without invoice, alerts >=5% cost drift, tracks streaks."""
    data_dir = tmp_path / f"data_{force_json}"
    store = LocalStore(data_root=data_dir, duckdb_path=data_dir / "mem.duckdb")
    if force_json:
        # Exercise the pure JSON atomic fallback path explicitly too
        store._duck_ok = False
        store._con = None
    mem = CloseMemory(store=store)
    shop = "Kyoto Tea Co"

    # Day 1: Invoice shows $8.00 unit cost; 1 angry DM -> money_at_risk > 0
    d1 = _day_folder(tmp_path / "day1", gmv_price=25.0, qty=4, invoice_cost=8.0, angry=True)
    ev1, _ = ingest_seller_folder(d1)
    c1 = build_daily_close(ev1, build_seller_briefing(ev1), run_all_scenarios(ev1), shop=shop, source_folder=d1, memory_store=store, remember=True)
    c1_rec = c1["memory"]
    assert c1_rec["seq"] == 1
    assert c1_rec["chain_prev"] == "GENESIS"
    assert c1_rec["chain_verified"] is True
    assert c1_rec["catalog_saved"] >= 1
    assert c1["kpis"]["cogs"] == 32.0  # 4 * $8.00

    # Day 2: NO invoice file in folder! Persisted cost catalog must still remember $8.00 COGS!
    # Also zero angry DMs -> clean-close streak = 1
    d2 = _day_folder(tmp_path / "day2", gmv_price=25.0, qty=6, invoice_cost=None, angry=False)
    persisted = mem.get_cost_catalog(shop)
    assert any("matcha" in k for k in persisted)
    ev2, _ = ingest_seller_folder(d2)
    c2 = build_daily_close(ev2, build_seller_briefing(ev2, persisted_catalog=persisted), run_all_scenarios(ev2), shop=shop, source_folder=d2, memory_store=store, remember=True)
    assert c2["memory"]["seq"] == 2
    assert c2["memory"]["chain_prev"] == c1_rec["chain_hash"]
    assert c2["memory"]["chain_verified"] is True
    # COGS recalled from memory: 6 * $8.00 = $48.00 (NOT 30% fallback = $45.00!)
    assert c2["kpis"]["cogs"] == 48.0
    assert c2["sku_pnl"][0]["cogs_source"] == "cost_memory"
    assert c2["memory"]["what_changed"]["has_prior"] is True
    assert c2["memory"]["what_changed"]["gmv_delta_usd"] == 50.0
    assert c2["memory"]["streak"]["zero_risk_current"] == 1

    # Day 3: Supplier raises price from $8.00 -> $9.60 (+20% drift!) -> must flag supplier_cost_drift leak!
    d3 = _day_folder(tmp_path / "day3", gmv_price=25.0, qty=5, invoice_cost=9.60, angry=False)
    ev3, _ = ingest_seller_folder(d3)
    c3 = build_daily_close(ev3, build_seller_briefing(ev3, persisted_catalog=mem.get_cost_catalog(shop)), run_all_scenarios(ev3), shop=shop, source_folder=d3, memory_store=store, remember=True)
    assert c3["memory"]["seq"] == 3
    assert c3["memory"]["chain_prev"] == c2["memory"]["chain_hash"]
    assert c3["memory"]["streak"]["zero_risk_current"] == 2
    assert c3["memory"]["streak"]["zero_risk_best"] == 2
    leak_names = {str(lk["leak"]).lower() for lk in c3["money_leaks"]}
    assert any("cost" in n or "drift" in n for n in leak_names)

    # EWMA velocity & history summary checks
    vel_stats = mem.get_velocity_stats(shop)
    assert any("matcha" in k and v["observations"] == 3 for k, v in vel_stats.items())

    hist = mem.get_history(shop, limit=10)
    assert hist["total_closes"] == 3
    assert hist["chain"]["verified"] is True
    assert hist["chain"]["length"] == 3
    assert len(hist["series"]) == 3
