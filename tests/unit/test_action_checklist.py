"""Unit tests for Persistent Per-Shop Action Done-List (action_checklist.py)."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from omni_one.infra.store import LocalStore, safe_shop_slug
from omni_one.packs.action_checklist import ActionChecklist
from omni_one.packs.seller_close import build_daily_close
from omni_one.packs.seller_os import build_seller_briefing, ingest_seller_folder, make_seller_demo_folder
from omni_one.packs.seller_scenarios import run_all_scenarios
from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve


def _demo_close(tmp_path: Path, shop: str = "Tote Studio") -> dict:
    d = make_seller_demo_folder(tmp_path / "shop", seed=42)
    evs, _ = ingest_seller_folder(d)
    c = build_daily_close(evs, build_seller_briefing(evs), run_all_scenarios(evs), shop=shop, source_folder=d)
    # Add one money leak to cover all 4 categories (reply, reorder, leak, tax)
    c["money_leaks"] = [
        {
            "leak": "fee_creep",
            "amount_usd": 16.71,
            "note": "Etsy fees above Shopify benchmark",
            "evidence": "[orders] fees $16.71",
        }
    ]
    return c


def test_extract_items_deterministic_ids_and_all_categories(tmp_path: Path):
    close = _demo_close(tmp_path)
    tax = compute_tax_cash_reserve(close, today=date(2026, 4, 1))

    items1 = ActionChecklist.extract_items(close, tax_reserve=tax)
    items2 = ActionChecklist.extract_items(close, tax_reserve=tax)
    assert items1 == items2

    cats = {it["category"] for it in items1}
    assert cats == {"reply", "reorder", "leak", "tax"}
    for it in items1:
        assert it["item_id"].startswith(f"chk_{it['category']}_")
        assert len(it["item_id"]) == len(f"chk_{it['category']}_") + 8
        assert it["status"] == "open"
        assert it["done_at"] is None


def test_sync_mark_done_prefix_persistence_and_reopen(tmp_path: Path):
    data_dir = tmp_path / "data"
    store = LocalStore(data_root=data_dir, duckdb_path=data_dir / "omni.duckdb")
    ck = ActionChecklist(store=store)
    shop = "Tote Studio"
    close = _demo_close(tmp_path, shop=shop)
    tax = compute_tax_cash_reserve(close, today=date(2026, 4, 1))

    synced = ck.sync_from_close(shop, close, tax_reserve=tax)
    assert synced["shop"] == shop
    assert synced["done_count"] == 0
    assert synced["open_count"] == len(synced["items"])
    assert synced["open_count"] >= 4
    assert synced["completion_pct"] == 0.0
    assert synced["total_impact_open_usd"] > 0

    # Verify atomic JSON file lives under store.data_root/checklists/<slug>.json
    expected_file = data_dir / "checklists" / f"{safe_shop_slug(shop)}.json"
    assert expected_file.exists()

    # Mark first reply done using unambiguous prefix
    reply_item = next(it for it in synced["items"] if it["category"] == "reply")
    prefix = reply_item["item_id"][:13]
    done_res = ck.mark_done(shop, prefix, note="Replied via IG DM with tracking")
    assert done_res["done_count"] == 1
    assert done_res["open_count"] == synced["open_count"] - 1
    assert done_res["retired_impact_usd"] == reply_item["impact_usd"]
    assert done_res["updated_item"]["status"] == "done"
    assert done_res["updated_item"]["done_at"] is not None
    assert done_res["updated_item"]["note"] == "Replied via IG DM with tracking"
    orig_done_at = done_res["updated_item"]["done_at"]

    # Day 2 sync with same close + a brand new leak -> answered DM STAYS done with original done_at!
    close_day2 = dict(close)
    close_day2["date"] = "2026-10-12"
    close_day2["money_leaks"] = list(close["money_leaks"]) + [
        {
            "leak": "supplier_cost_drift",
            "amount_usd": 2.5,
            "note": "Canvas price +20%",
            "evidence": "[invoice.txt:2]",
        }
    ]
    resynced = ck.sync_from_close(shop, close_day2, tax_reserve=tax)
    assert resynced["done_count"] == 1
    reloaded_reply = next(it for it in resynced["items"] if it["item_id"] == reply_item["item_id"])
    assert reloaded_reply["status"] == "done"
    assert reloaded_reply["done_at"] == orig_done_at
    assert reloaded_reply["note"] == "Replied via IG DM with tracking"

    # Filtering by status
    only_done = ck.list_items(shop, status="done")
    assert len(only_done["items"]) == 1
    assert only_done["done_count"] == 1
    only_open = ck.list_items(shop, status="open")
    assert all(it["status"] == "open" for it in only_open["items"])
    assert len(only_open["items"]) == resynced["open_count"]

    # Ambiguous prefix raises ValueError; missing ID raises KeyError
    with pytest.raises(ValueError, match="Ambiguous"):
        ck.mark_done(shop, "chk_")
    with pytest.raises(KeyError):
        ck.mark_done(shop, "chk_nonexistent")

    # Re-open item
    reopened = ck.mark_open(shop, reply_item["item_id"])
    assert reopened["done_count"] == 0
    assert reopened["updated_item"]["status"] == "open"
    assert reopened["updated_item"]["done_at"] is None

    # Clear shop checklist
    cleared = ck.clear(shop)
    assert cleared["items"] == []
    assert cleared["open_count"] == 0
    assert cleared["done_count"] == 0
    assert cleared["completion_pct"] == 0.0
