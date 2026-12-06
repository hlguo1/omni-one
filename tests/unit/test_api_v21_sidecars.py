"""Unit tests for Omni-One v2.1 FastAPI sidecar endpoints and Python SDK parity."""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import omni_one.infra.store as store_mod
from omni_one.api.fastapi_app import create_omni_one_app
from omni_one.api.ops import COUNTERS
from omni_one.client import OmniOneClient


@pytest.fixture(autouse=True)
def _isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data_dir = tmp_path / "omni_data"
    monkeypatch.setenv("OMNI_DATA_DIR", str(data_dir))
    monkeypatch.setenv("DUCKDB_PATH", str(data_dir / "omni.duckdb"))
    if store_mod._global_store is not None:
        store_mod._global_store.close()
    monkeypatch.setattr(store_mod, "_global_store", None)
    yield
    if store_mod._global_store is not None:
        store_mod._global_store.close()
    store_mod._global_store = None


@pytest.fixture()
def api_client() -> TestClient:
    return TestClient(create_omni_one_app())


def test_invariants_counters_tags_closes_and_mcp_metadata(api_client: TestClient):
    """Strict invariants: 20 COUNTERS, 9 tags, 12 closes, 24 MCP tools + 6 resources + 4 prompts."""
    assert len(COUNTERS) == 20

    r = api_client.get("/api/v1/openapi-tags")
    assert r.status_code == 200
    data = r.json()
    assert len(data["tags"]) == 9
    assert len(data["closes"]) == 12
    assert data["mcp"]["tools"] == 24
    assert data["mcp"]["resources"] == 6
    assert data["mcp"]["prompts"] == 4
    assert data["mcp"]["protocol"] == "2024-11-05"


def test_api_seller_prove_json_html_and_list_claims(api_client: TestClient):
    """POST /api/v1/seller/prove supports JSON disclosure, HTML certificate, list_claims, and path guard."""
    # List claims
    r_list = api_client.post("/api/v1/seller/prove", json={"demo": True, "list_claims": True})
    assert r_list.status_code == 200, r_list.text
    listed = r_list.json()
    assert listed["claim_count"] >= 5
    assert any(c["claim_id"] == "kpi:true_profit" for c in listed["claims"])

    # JSON selective disclosure
    r_json = api_client.post(
        "/api/v1/seller/prove",
        json={"demo": True, "claim_id": "kpi:true_profit", "recipient": "SBA Lender", "format": "json"},
    )
    assert r_json.status_code == 200, r_json.text
    disc = r_json.json()
    assert disc["verified"] is True
    assert disc["claim"]["claim_id"] == "kpi:true_profit"
    assert disc["claim"]["value"] == 169.09
    assert disc["recipient"] == "SBA Lender"

    # HTML standalone certificate card
    r_html = api_client.post(
        "/api/v1/seller/prove",
        json={"demo": True, "claim_id": "kpi:gmv", "recipient": "Landlord", "format": "html"},
    )
    assert r_html.status_code == 200
    assert "text/html" in r_html.headers["content-type"]
    assert "Selective-Disclosure Financial Proof Certificate" in r_html.text
    assert "OmniProofVerifier" in r_html.text

    # Unknown claim -> 404
    r_404 = api_client.post("/api/v1/seller/prove", json={"demo": True, "claim_id": "kpi:nope"})
    assert r_404.status_code == 404

    # Path traversal blocked -> 400
    r_400 = api_client.post("/api/v1/seller/prove", json={"close_dir": "/etc"})
    assert r_400.status_code == 400


def test_api_seller_digest_html_get_and_post(api_client: TestClient):
    """GET and POST /api/v1/seller/digest.html render zero-CDN HTML Morning Brief."""
    r_get = api_client.get("/api/v1/seller/digest.html?demo=true&seed=42&income_tax_rate_pct=25")
    assert r_get.status_code == 200
    assert "text/html" in r_get.headers["content-type"]
    assert "Omni-One Morning Brief" in r_get.text
    assert "Tax &amp; Cash Reserve Vault" in r_get.text
    assert "https://" not in r_get.text and "http://" not in r_get.text

    r_post = api_client.post(
        "/api/v1/seller/digest.html",
        json={"demo": True, "shop": "Maya Studio", "sales_tax_rate_pct": 7.5, "income_tax_rate_pct": 20.0},
    )
    assert r_post.status_code == 200
    assert "Maya Studio" in r_post.text


def test_api_seller_tax_reserve(api_client: TestClient):
    """POST /api/v1/seller/tax-reserve computes deterministic tax escrow & Safe-to-Spend."""
    r = api_client.post(
        "/api/v1/seller/tax-reserve",
        json={
            "demo": True,
            "seed": 42,
            "sales_tax_rate_pct": 8.0,
            "income_tax_rate_pct": 25.0,
            "cash_on_hand_usd": 400.0,
            "upcoming_bills_usd": 50.0,
        },
    )
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["gmv_usd"] == 274.0
    assert res["true_profit_usd"] == 169.09
    assert res["sales_tax_escrow_usd"] == round(274.0 * 0.08, 2)
    assert res["income_tax_reserve_usd"] == round(169.09 * 0.25, 2)
    assert res["owner_draw_from_cash_usd"] is not None
    assert res["deterministic"] is True


def test_api_seller_checklist_get_and_post(api_client: TestClient):
    """GET and POST /api/v1/seller/checklist persist sync, mark_done, mark_open, and clear."""
    shop = "api-ck-shop"
    r0 = api_client.get("/api/v1/seller/checklist", params={"shop": shop})
    assert r0.status_code == 200
    assert r0.json()["open_count"] == 0

    r_sync = api_client.post(
        "/api/v1/seller/checklist",
        json={"action": "sync_from_close", "shop": shop, "demo": True},
    )
    assert r_sync.status_code == 200, r_sync.text
    synced = r_sync.json()
    assert synced["open_count"] >= 2
    iid = synced["items"][0]["item_id"]

    r_done = api_client.post(
        "/api/v1/seller/checklist",
        json={"action": "mark_done", "shop": shop, "item_id": iid, "note": "sent"},
    )
    assert r_done.status_code == 200
    assert r_done.json()["done_count"] == 1

    r_get = api_client.get("/api/v1/seller/checklist", params={"shop": shop, "status": "done"})
    assert r_get.status_code == 200
    assert len(r_get.json()["items"]) == 1

    r_open = api_client.post(
        "/api/v1/seller/checklist",
        json={"action": "mark_open", "shop": shop, "item_id": iid},
    )
    assert r_open.status_code == 200
    assert r_open.json()["done_count"] == 0

    r_clear = api_client.post("/api/v1/seller/checklist", json={"action": "clear", "shop": shop})
    assert r_clear.status_code == 200
    assert r_clear.json()["open_count"] == 0

    # Counters still exact 20 after exercising all v2.1 routes
    assert len(COUNTERS) == 20


def test_sdk_local_v21_sidecar_methods():
    """OmniOneClient.local() provides full parity for prove_claim, tax_cash_reserve, morning_digest_html, checklist."""
    sdk = OmniOneClient.local()

    disc = sdk.prove_claim(claim_id="kpi:true_profit", demo=True, recipient="CPA")
    assert disc["verified"] is True
    assert disc["claim"]["value"] == 169.09
    assert disc["recipient"] == "CPA"

    tax = sdk.tax_cash_reserve(demo=True, sales_tax_rate_pct=6.0, income_tax_rate_pct=25.0, cash_on_hand_usd=300.0)
    assert tax["sales_tax_escrow_usd"] == round(274.0 * 0.06, 2)
    assert tax["owner_draw_from_cash_usd"] is not None

    html_doc = sdk.morning_digest_html(demo=True, shop="SDK Shop")
    assert html_doc.startswith("<!DOCTYPE html>")
    assert "SDK Shop" in html_doc

    shop = "sdk-ck-shop"
    s1 = sdk.checklist(action="sync_from_close", shop=shop, demo=True)
    assert s1["open_count"] >= 2
    iid = s1["items"][0]["item_id"]
    s2 = sdk.checklist(action="mark_done", shop=shop, item_id=iid, note="done via sdk")
    assert s2["done_count"] == 1
    s3 = sdk.checklist(action="list", shop=shop)
    assert s3["done_count"] == 1
    s4 = sdk.checklist(action="clear", shop=shop)
    assert s4["open_count"] == 0
