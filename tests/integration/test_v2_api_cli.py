"""Integration tests for Verifiable Close OS v2 API endpoints, SDK client & CLI."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from omni_one.api.fastapi_app import create_omni_one_app
from omni_one.client import OmniOneClient


def test_api_upload_close_verify_simulate_history_e2e():
    """End-to-end API flow: zero-retention multipart upload -> verify -> tamper fail -> simulate -> history -> metrics."""
    client = TestClient(create_omni_one_app())

    orders_csv = (
        "order_id,date,product,qty,gross_usd,fee_usd,shipping_usd,channel\n"
        "U-1,2026-10-11,Hand-Poured Candle,5,150.00,15.00,10.00,etsy\n"
        "U-2,2026-10-11,Ceramic Tray,2,80.00,2.62,6.00,shopify\n"
    )
    inv_csv = (
        "sku,product,on_hand,sold_last_7d,lead_time_days,supplier\n"
        "CND-1,Hand-Poured Candle,2,5,5,WaxWorks\n"
        "TRY-1,Ceramic Tray,14,2,7,ClayStudio\n"
    )
    inv_txt = "Invoice WaxWorks\nHand-Poured Candle - 20 units @ $7.00 = $140.00\n"
    dm_txt = "Lena: My Hand-Poured Candle arrived melted! Can you refund or replace?\n"

    # 1) Real zero-retention multipart browser upload
    r_up = client.post(
        "/api/v1/seller/close/upload",
        data={"shop": "Upload Test Shop", "locale": "en", "cash_budget_usd": "45", "include_full_proof": "true"},
        files=[
            ("files", ("orders.csv", orders_csv.encode("utf-8"), "text/csv")),
            ("files", ("inventory.csv", inv_csv.encode("utf-8"), "text/csv")),
            ("files", ("supplier_invoice.txt", inv_txt.encode("utf-8"), "text/plain")),
            ("files", ("instagram_dm.txt", dm_txt.encode("utf-8"), "text/plain")),
        ],
    )
    assert r_up.status_code == 200, r_up.text
    close = r_up.json()
    assert close["shop"] == "Upload Test Shop"
    assert close["kpis"]["gmv"] == 230.0
    assert close["ingest_report"]["ephemeral_wiped"] is True
    assert len(close["ingest_report"]["uploaded_files"]) == 4
    assert close["reorder_plan"]["budget_constrained"] is True
    assert close["reorder_plan"]["allocated_usd"] <= 45.0
    assert "full_proof" in close and close["proof"]["vcp_version"] == "vcp-1.0"
    assert close["health_score"]["score"] >= 0

    # 2) Cryptographic VCP verification passes on unaltered close + full_proof
    r_ver = client.post("/api/v1/seller/verify", json={"close": close, "proof": close["full_proof"]})
    assert r_ver.status_code == 200, r_ver.text
    ver = r_ver.json()
    cm = {c["name"]: c["ok"] for c in ver["checks"]}
    assert ver["verified"] is True
    assert cm["close_digest"] is True
    assert cm["evidence_merkle_root"] is True
    assert cm["inputs_merkle_root"] is True
    assert cm["chain_hash"] is True

    # 3) Tamper $0.01 -> VCP verification MUST fail
    tampered = json.loads(json.dumps(close))
    tampered["kpis"]["true_profit"] = round(tampered["kpis"]["true_profit"] + 0.01, 2)
    r_bad = client.post("/api/v1/seller/verify", json={"close": tampered, "proof": close["full_proof"]})
    assert r_bad.status_code == 200
    bad_ver = r_bad.json()
    assert bad_ver["verified"] is False
    assert {c["name"]: c["ok"] for c in bad_ver["checks"]}["close_digest"] is False

    # 4) Simulate directly on client-held uploaded close (zero server retention!)
    r_sim = client.post(
        "/api/v1/seller/simulate",
        json={
            "close": close,
            "price_change_pct": 8.0,
            "cogs_reduction_pct": 10.0,
            "channel_shift_to_direct_pct": 50.0,
            "shipping_recovery_pct": 50.0,
            "cash_budget_usd": 35.0,
        },
    )
    assert r_sim.status_code == 200, r_sim.text
    sim = r_sim.json()
    assert sim["deltas"]["profit_delta_usd"] > 0
    assert sim["deltas"]["fee_savings_usd"] > 0
    assert sim["reorder_plan"]["allocated_usd"] <= 35.0

    # 5) Security validation on upload: unsupported extension -> 400
    r_ext = client.post(
        "/api/v1/seller/close/upload",
        files=[("files", ("malware.exe", b"MZ\x90\x00", "application/octet-stream"))],
    )
    assert r_ext.status_code == 400

    # 6) History endpoint & Prometheus metrics
    r_hist = client.get("/api/v1/seller/history", params={"shop": "Upload Test Shop"})
    assert r_hist.status_code == 200
    assert "chain" in r_hist.json()

    metrics_txt = client.get("/metrics").text
    assert 'op="close_uploads_total"' in metrics_txt
    assert 'op="close_verifies_total"' in metrics_txt
    assert 'op="simulations_total"' in metrics_txt


def test_sdk_local_v2_methods(tmp_path: Path):
    """OmniOneClient local mode supports verify_close, simulate_profit, and close_history."""
    sdk = OmniOneClient()
    sim = sdk.simulate_profit(seed=42, price_change_pct=5.0, cogs_reduction_pct=10.0, cash_budget_usd=50.0)
    assert sim["deltas"]["profit_delta_usd"] > 0
    assert sim["reorder_plan"]["allocated_usd"] <= 50.0

    hist = sdk.close_history(shop="sdk-empty-shop-test")
    assert hist["total_closes"] == 0
    assert hist["chain"]["verified"] is True


def test_cli_close_verify_simulate_history_e2e(tmp_path: Path):
    """CLI commands close (--budget), verify (--recompute), simulate, and history work end-to-end."""
    env = {"PYTHONPATH": "src", "SELLER_LLM": "mock", "SELLER_MAX_LLM_USD": "0.0"}
    out_dir = tmp_path / "cli_close"

    # 1) omni-one close --demo --budget 60 --out <dir>
    p1 = subprocess.run(
        [sys.executable, "-m", "omni_one.cli", "close", "--demo", "--seed", "42", "--budget", "60", "--out", str(out_dir)],
        capture_output=True, text=True, env=env, check=False,
    )
    assert p1.returncode == 0, p1.stderr + p1.stdout
    assert "169.09" in p1.stdout
    assert "Health:" in p1.stdout
    assert "VCP Proof" in p1.stdout
    assert (out_dir / "close.json").exists()
    assert (out_dir / "proof.json").exists()
    assert (out_dir / "sku_pnl.csv").exists()

    # 2) omni-one verify <out_dir>
    p2 = subprocess.run(
        [sys.executable, "-m", "omni_one.cli", "verify", str(out_dir)],
        capture_output=True, text=True, env=env, check=False,
    )
    assert p2.returncode == 0, p2.stderr + p2.stdout
    assert "VERIFIED" in p2.stdout

    # Tamper close.json -> verify exits non-zero!
    cj = json.loads((out_dir / "close.json").read_text(encoding="utf-8"))
    cj["kpis"]["true_profit"] = 999.99
    (out_dir / "close.json").write_text(json.dumps(cj), encoding="utf-8")
    p2_bad = subprocess.run(
        [sys.executable, "-m", "omni_one.cli", "verify", str(out_dir)],
        capture_output=True, text=True, env=env, check=False,
    )
    assert p2_bad.returncode != 0
    assert "FAIL" in p2_bad.stdout

    # 3) omni-one simulate --demo --price-lift 5 --cogs-cut 10 --shift-direct 50 --budget 60
    p3 = subprocess.run(
        [sys.executable, "-m", "omni_one.cli", "simulate", "--demo", "--price-lift", "5", "--cogs-cut", "10", "--shift-direct", "50", "--budget", "60"],
        capture_output=True, text=True, env=env, check=False,
    )
    assert p3.returncode == 0, p3.stderr + p3.stdout
    assert "SIMULATOR" in p3.stdout.upper() or "PROFIT" in p3.stdout.upper()

    # 4) omni-one history --shop "cli-empty-shop"
    p4 = subprocess.run(
        [sys.executable, "-m", "omni_one.cli", "history", "--shop", "cli-empty-shop"],
        capture_output=True, text=True, env=env, check=False,
    )
    assert p4.returncode == 0, p4.stderr + p4.stdout
    assert "cli-empty-shop" in p4.stdout
