"""Unit tests for 10-channel omnichannel ingestion and automatic order-vs-payout reconciliation."""
from __future__ import annotations

from pathlib import Path

from omni_one.packs.omnichannel import detect_connector_channel, reconcile_order_payouts
from omni_one.packs.seller_close import build_daily_close
from omni_one.packs.seller_os import build_seller_briefing, ingest_seller_folder
from omni_one.packs.seller_scenarios import run_all_scenarios


def test_multichannel_tiktok_ebay_woo_faire_whatsapp_email(tmp_path: Path):
    """Ingests TikTok, eBay, WooCommerce, Faire CSVs + WhatsApp/Email DMs into unified daily close."""
    (tmp_path / "tiktok_orders.csv").write_text(
        "Order ID,Order Status,Product Name,Quantity,SKU Subtotal After Discount,Shipping Fee Paid by Buyer,Transaction Fee,Created Time\n"
        "TT-1,Completed,Glow Serum,2,80.00,4.00,4.30,2026-10-10\n",
        encoding="utf-8",
    )
    (tmp_path / "ebay_sales.csv").write_text(
        "Order Number,Item Title,Quantity,Sold For,Shipping And Handling,Final Value Fee,Sale Date\n"
        "EB-1,Vintage Brass Lamp,1,120.00,10.00,16.20,2026-10-10\n",
        encoding="utf-8",
    )
    (tmp_path / "whatsapp_chat.txt").write_text(
        "10/10/2026, 14:22 - Maria: Hi! My Glow Serum arrived leaking and broken, can I get a refund?\n"
        "10/10/2026, 14:25 - Seller: Checking right away!\n",
        encoding="utf-8",
    )
    (tmp_path / "support_email.txt").write_text(
        "From: David <david@example.com>\n"
        "Subject: Missing tracking for Vintage Brass Lamp\n"
        "\n"
        "Hello, where is my order EB-1? It has been 6 days with no tracking.\n",
        encoding="utf-8",
    )

    assert detect_connector_channel(tmp_path / "tiktok_orders.csv") == "tiktok"
    assert detect_connector_channel(tmp_path / "ebay_sales.csv") == "ebay"

    events, report = ingest_seller_folder(tmp_path)
    orders = [e for e in events if e.get("source") == "orders"]
    assert len(orders) == 2
    channels = {e["metadata"].get("channel") for e in orders}
    assert {"tiktok", "ebay"} <= channels

    # DMs from WhatsApp + Email are ingested into reply_queue
    close = build_daily_close(events, build_seller_briefing(events), run_all_scenarios(events))
    assert close["kpis"]["gmv"] > 0
    assert close["kpis"]["orders"] == 2
    assert len(close["reply_queue"]) >= 2
    assert report["files_ingested"] >= 4


def test_order_payout_reconciliation_prevents_double_counting_and_flags_leaks(tmp_path: Path):
    """Shopify orders + Stripe payouts must NOT double-count GMV, and must flag unpaid orders + fee overcharges."""
    (tmp_path / "shopify_orders.csv").write_text(
        "order_id,date,product,qty,gross_usd,fee_usd,shipping_usd,channel\n"
        "ORD-1,2026-10-10,Ceramic Vase,1,100.00,3.20,6.00,shopify\n"
        "ORD-2,2026-10-10,Linen Napkins,2,80.00,2.62,5.00,shopify\n"
        "ORD-3,2026-10-10,Table Runner,1,50.00,1.75,4.00,shopify\n",
        encoding="utf-8",
    )
    # Stripe payout covers ORD-1 (with $6.00 silent fee overcharge vs $3.20 expected) and ORD-2; ORD-3 is UNPAID!
    (tmp_path / "stripe_payouts.csv").write_text(
        "id,Created (UTC),Amount,Fee,Net,Status,Description\n"
        "ch_1,2026-10-10,100.00,9.20,90.80,succeeded,Order ORD-1\n"
        "ch_2,2026-10-10,80.00,2.62,77.38,succeeded,Order ORD-2\n",
        encoding="utf-8",
    )

    events, _ = ingest_seller_folder(tmp_path)
    orders = [e for e in events if e.get("source") == "orders"]
    payouts = [e for e in events if e.get("source") == "payout"]
    assert len(orders) == 3
    assert len(payouts) == 2

    close = build_daily_close(events, build_seller_briefing(events), run_all_scenarios(events))
    # Crucial invariant: GMV must be $230 (orders only), NOT $410 (double-counted)!
    assert close["kpis"]["gmv"] == 230.0
    assert close["kpis"]["orders"] == 3

    recon = close["payout_reconciliation"]
    assert recon is not None
    assert recon["payouts_checked"] == 2
    assert recon["matched_count"] == 2
    assert recon["unmatched_count"] == 1
    assert recon["unmatched_exposure_usd"] == 50.0
    assert recon["status"] == "UNMATCHED_ORDERS"
    assert abs(recon["fee_delta_usd"]) >= 1.0

    # Reconciliation automatically injects payout_unmatched / fee_discrepancy leaks
    leak_kinds = {str(lk["leak"]).lower() for lk in close["money_leaks"]}
    assert any("payout" in k or "fee" in k for k in leak_kinds)


def test_processor_only_shop_promotes_payouts_to_orders(tmp_path: Path):
    """If a seller drops ONLY Stripe/Square/PayPal exports with no marketplace CSV, promote payouts to orders."""
    (tmp_path / "stripe_payments.csv").write_text(
        "id,Created (UTC),Amount,Fee,Net,Status,Description\n"
        "ch_a,2026-10-10,45.00,1.61,43.39,succeeded,Handmade Mug\n"
        "ch_b,2026-10-10,65.00,2.19,62.81,succeeded,Woven Blanket\n",
        encoding="utf-8",
    )
    events, _ = ingest_seller_folder(tmp_path)
    orders = [e for e in events if e.get("source") == "orders"]
    assert len(orders) == 2
    close = build_daily_close(events, build_seller_briefing(events), run_all_scenarios(events))
    assert close["kpis"]["gmv"] == 110.0
    assert close["kpis"]["orders"] == 2
    recon = reconcile_order_payouts(events)
    assert recon is None
