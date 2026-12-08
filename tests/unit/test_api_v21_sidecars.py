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
    """Strict invariants: 20 COUNTERS, 9 tags, 12 closes, 62 MCP tools + 41 resources + 4 prompts."""
    assert len(COUNTERS) == 20

    r = api_client.get("/api/v1/openapi-tags")
    assert r.status_code == 200
    data = r.json()
    assert len(data["tags"]) == 9
    assert len(data["closes"]) == 12
    assert data["mcp"]["server"] == "src/omni_one/mcp_server.py"
    assert data["mcp"]["version"] == "4.1.0"
    assert data["mcp"]["tools"] == 62
    assert data["mcp"]["resources"] == 41
    assert data["mcp"]["prompts"] == 4
    assert data["mcp"]["protocol"] == "2024-11-05"
    assert "v2_4_capabilities" in data
    assert "margin_sentinel_early_warning" in data["v2_4_capabilities"]
    assert "v2_5_capabilities" in data
    assert "marketplace_fee_schedule_auditor_and_dispute_tickets" in data["v2_5_capabilities"]
    assert "multi_shop_multi_currency_portfolio_merkle_consolidation" in data["v2_5_capabilities"]
    assert "v2_6_capabilities" in data
    assert "working_capital_cash_runway_and_supplier_terms_planner" in data["v2_6_capabilities"]
    assert "privacy_safe_customer_cohort_retention_and_rfm_ltv" in data["v2_6_capabilities"]
    assert "v2_7_capabilities" in data
    assert "irs_1099k_schedule_c_tax_season_reconciliation_and_1040es" in data["v2_7_capabilities"]
    assert "unit_economics_sku_pricing_and_bundle_optimizer" in data["v2_7_capabilities"]
    assert "v2_8_capabilities" in data
    assert "landed_cost_hamilton_apportionment_and_tariff_margin_shield" in data["v2_8_capabilities"]
    assert "dead_stock_carrying_bleed_gmroi_and_markdown_liquidation_ladder" in data["v2_8_capabilities"]
    assert "v3_0_capabilities" in data
    assert "unified_autonomous_cfo_decision_brief_10_engine_merkle_orchestrator" in data["v3_0_capabilities"]
    assert "multi_channel_ad_spend_poas_stop_loss_hamilton_reallocator" in data["v3_0_capabilities"]
    assert "modular_python_sdk_quad_facade_architecture" in data["v3_0_capabilities"]
    assert "v3_1_capabilities" in data
    assert "subscription_recurring_revenue_mrr_arr_waterfall_and_dunning_recovery" in data["v3_1_capabilities"]
    assert "us_51_jurisdiction_wayfair_economic_sales_tax_nexus_monitor" in data["v3_1_capabilities"]
    assert "v3_2_capabilities" in data
    assert "multi_processor_payout_reconciliation_and_clearing_journal" in data["v3_2_capabilities"]
    assert "visa_vamp_mastercard_ecp_chargeback_and_return_fraud_shield" in data["v3_2_capabilities"]
    assert "v3_3_capabilities" in data
    assert "gaap_three_statement_financial_package_and_4_way_exact_cent_tie_out" in data["v3_3_capabilities"]
    assert "multi_warehouse_inventory_rebalancer_and_statistical_safety_stock" in data["v3_3_capabilities"]
    assert "v3_4_capabilities" in data
    assert "b2b_wholesale_ar_aging_dso_cecl_and_credit_shield" in data["v3_4_capabilities"]
    assert "promo_coupon_and_discount_stacking_margin_erosion_auditor" in data["v3_4_capabilities"]
    assert "v3_5_capabilities" in data
    assert "fpa_operating_budget_vs_actuals_price_volume_and_fy_reforecast" in data["v3_5_capabilities"]
    assert "supplier_otif_scorecard_and_unit_cost_creep_auditor" in data["v3_5_capabilities"]
    assert "mcp_50_tools_milestone_and_typescript_sdk_v3_5_parity" in data["v3_5_capabilities"]
    assert "v3_6_capabilities" in data
    assert "employer_payroll_burden_tiered_commissions_ler_and_accrual_journal" in data["v3_6_capabilities"]
    assert "parcel_shipping_carrier_dim_weight_and_gsr_refund_auditor" in data["v3_6_capabilities"]
    assert "mcp_52_tools_and_typescript_sdk_v3_6_parity" in data["v3_6_capabilities"]
    assert "v3_7_capabilities" in data
    assert "startup_cap_table_post_money_safe_option_pool_shuffle_and_exit_waterfall" in data["v3_7_capabilities"]
    assert "multi_entity_asc830_fx_intercompany_consolidation_and_eliminations" in data["v3_7_capabilities"]
    assert "mcp_54_tools_and_typescript_sdk_v3_7_parity" in data["v3_7_capabilities"]
    assert "v3_8_capabilities" in data
    assert "debt_schedule_bank_covenant_compliance_and_sofr_rate_shock_stress" in data["v3_8_capabilities"]
    assert "asc606_multi_element_revenue_recognition_and_deferred_revenue_waterfall" in data["v3_8_capabilities"]
    assert "mcp_56_tools_and_typescript_sdk_v3_8_parity" in data["v3_8_capabilities"]
    assert "v3_9_capabilities" in data
    assert "corporate_treasury_fdic_sweep_and_us_tbill_yield_ladder_optimizer" in data["v3_9_capabilities"]
    assert "asc330_perpetual_inventory_costing_fifo_lifo_wac_and_lcnrv_auditor" in data["v3_9_capabilities"]
    assert "mcp_58_tools_and_typescript_sdk_v3_9_parity" in data["v3_9_capabilities"]
    assert "v4_0_capabilities" in data
    assert "asc740_corporate_tax_provision_irc41_rd_credit_and_irc6655_safe_harbor" in data["v4_0_capabilities"]
    assert "eight_engine_board_pack_orchestrator_and_merkle_of_merkles_governance" in data["v4_0_capabilities"]
    assert "accountant_pwa_v4_0_live_board_pack_and_merkle_of_merkles_studio" in data["v4_0_capabilities"]
    assert "mcp_60_tools_milestone_and_typescript_sdk_v4_0_parity" in data["v4_0_capabilities"]
    assert "v4_1_capabilities" in data
    assert "asc842_ifrs16_lease_accounting_rou_amortization_and_maturity_tieout" in data["v4_1_capabilities"]
    assert "five_year_capm_wacc_dcf_sensitivity_matrix_and_comps_football_field" in data["v4_1_capabilities"]
    assert "accountant_pwa_v4_1_live_dcf_wacc_and_comps_valuation_studio" in data["v4_1_capabilities"]
    assert "mcp_62_tools_5000_proofs_milestone_and_typescript_sdk_v4_1_parity" in data["v4_1_capabilities"]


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


def test_api_seller_ledger_json_and_text_formats(api_client: TestClient, tmp_path: Path):
    """POST /api/v1/seller/ledger returns balanced JSON or PlainTextResponse for qbo|xero|beancount."""
    import json

    r_json = api_client.post(
        "/api/v1/seller/ledger",
        json={"demo": True, "income_tax_rate_pct": 25.0, "sales_tax_rate_pct": 8.0},
    )
    assert r_json.status_code == 200, r_json.text
    j = r_json.json()
    assert j["balanced"] is True
    assert j["tax_entries_included"] is True
    assert j["total_debits_cents"] == j["total_credits_cents"] > 0

    for fmt, marker in (
        ("qbo", "JournalNo,JournalDate,AccountName,Debits,Credits,Description,Name"),
        ("xero", "*Narration,*Date,Description,*AccountCode,*TaxRate,*Amount"),
        ("beancount", "open Assets:MarketplaceClearing USD"),
    ):
        r_txt = api_client.post("/api/v1/seller/ledger", json={"demo": True, "format": fmt})
        assert r_txt.status_code == 200, r_txt.text
        assert "text/plain" in r_txt.headers["content-type"]
        assert marker in r_txt.text

    r_notax = api_client.post(
        "/api/v1/seller/ledger",
        json={"demo": True, "include_tax_entries": False},
    )
    assert r_notax.status_code == 200
    assert r_notax.json()["tax_entries_included"] is False

    # File path inside /tmp works; path traversal and invalid format return 400
    close_file = tmp_path / "close.json"
    close_file.write_text(
        json.dumps(
            {
                "shop": "Ledger File Shop",
                "date": "2026-10-12",
                "kpis": {"gmv": 120.0, "fees": 6.0, "shipping": 4.0, "cogs": 30.0, "true_profit": 80.0},
            }
        ),
        encoding="utf-8",
    )
    r_file = api_client.post("/api/v1/seller/ledger", json={"close_path": str(close_file)})
    assert r_file.status_code == 200, r_file.text
    assert r_file.json()["shop"] == "Ledger File Shop"
    assert r_file.json()["balanced"] is True

    assert api_client.post("/api/v1/seller/ledger", json={"demo": True, "format": "xml"}).status_code == 400
    assert api_client.post("/api/v1/seller/ledger", json={"close_path": "/etc/passwd"}).status_code == 400
    assert len(COUNTERS) == 20


def test_api_seller_diff_json_and_text_formats(api_client: TestClient, tmp_path: Path):
    """POST /api/v1/seller/diff returns variance bridge JSON or PlainTextResponse for markdown|terminal."""
    import json

    from omni_one.packs.close_diff import make_demo_diff_pair

    r_json = api_client.post("/api/v1/seller/diff", json={"demo": True})
    assert r_json.status_code == 200, r_json.text
    d = r_json.json()
    assert d["vcp_chain"]["chain_intact"] is True
    assert d["vcp_chain"]["chain_status"] == "CHAIN_INTACT"
    assert d["profit_bridge"]["bridge_residual_usd"] == 0.0

    for fmt, marker in (("markdown", "## Omni-One Close Diff"), ("terminal", "PROFIT VARIANCE BRIDGE")):
        r_txt = api_client.post("/api/v1/seller/diff", json={"demo": True, "format": fmt})
        assert r_txt.status_code == 200, r_txt.text
        assert "text/plain" in r_txt.headers["content-type"]
        assert marker in r_txt.text

    day1, day2 = make_demo_diff_pair()
    f1 = tmp_path / "day1.json"
    f2 = tmp_path / "day2.json"
    f1.write_text(json.dumps(day1), encoding="utf-8")
    f2.write_text(json.dumps(day2), encoding="utf-8")
    r_pair = api_client.post("/api/v1/seller/diff", json={"path_a": str(f1), "path_b": str(f2)})
    assert r_pair.status_code == 200, r_pair.text
    assert r_pair.json()["vcp_chain"]["chain_intact"] is True

    assert api_client.post("/api/v1/seller/diff", json={"demo": True, "format": "csv"}).status_code == 400
    assert api_client.post("/api/v1/seller/diff", json={"path_a": str(f1)}).status_code == 400
    assert api_client.post("/api/v1/seller/diff", json={"path_a": "/etc", "path_b": str(f2)}).status_code == 400
    assert len(COUNTERS) == 20


def test_sdk_v22_ledger_and_diff_local_and_http_parity(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """OmniOneClient accounting_ledger and diff_closes achieve full local + HTTP parity."""
    local_sdk = OmniOneClient.local()
    http_sdk = OmniOneClient("http://testserver")

    def _http_post(path: str, payload: dict) -> dict:
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()

    def _http_post_text(path: str, payload: dict) -> str:
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.text

    monkeypatch.setattr(http_sdk, "_post", _http_post)
    monkeypatch.setattr(http_sdk, "_post_text", _http_post_text)

    # Ledger parity across JSON + all 3 CPA text exports
    ldg_local = local_sdk.accounting_ledger(demo=True, income_tax_rate_pct=25.0, sales_tax_rate_pct=6.0)
    ldg_http = http_sdk.accounting_ledger(demo=True, income_tax_rate_pct=25.0, sales_tax_rate_pct=6.0)
    assert isinstance(ldg_local, dict) and isinstance(ldg_http, dict)
    assert ldg_local["balanced"] is True
    assert ldg_local["total_debits_cents"] == ldg_http["total_debits_cents"]
    assert ldg_local["entries"] == ldg_http["entries"]

    for fmt in ("qbo", "xero", "beancount"):
        t_local = local_sdk.accounting_ledger(demo=True, format=fmt)
        t_http = http_sdk.accounting_ledger(demo=True, format=fmt)
        assert isinstance(t_local, str) and isinstance(t_http, str)
        assert t_local == t_http

    # Diff parity across JSON + markdown + terminal
    diff_local = local_sdk.diff_closes(demo=True)
    diff_http = http_sdk.diff_closes(demo=True)
    assert isinstance(diff_local, dict) and isinstance(diff_http, dict)
    assert diff_local["vcp_chain"]["chain_intact"] is True
    assert diff_local["profit_bridge"] == diff_http["profit_bridge"]
    assert diff_local["headline"] == diff_http["headline"]

    for fmt in ("markdown", "terminal"):
        d_local = local_sdk.diff_closes(demo=True, format=fmt)
        d_http = http_sdk.diff_closes(demo=True, format=fmt)
        assert isinstance(d_local, str) and isinstance(d_http, str)
        assert d_local == d_http


def test_api_seller_audit_packet_json_zip_pwa_and_errors(api_client: TestClient, tmp_path: Path):
    """POST /api/v1/seller/audit-packet supports JSON, verifiable ZIP downloads, PWA payloads, and 400 on bad format."""
    import base64
    import hashlib

    from omni_one.packs.audit_packet import verify_audit_packet

    # 1) JSON metadata + base64 ZIP
    r_json = api_client.post(
        "/api/v1/seller/audit-packet",
        json={"demo": True, "income_tax_rate_pct": 25.0, "include_zip_b64": True},
    )
    assert r_json.status_code == 200, r_json.text
    meta = r_json.json()
    assert meta["packet_merkle_root"]
    assert meta["ledger_summary"]["balanced"] is True
    assert meta["file_count"] == 12
    assert meta["zip_bytes_b64"]
    b64_zip = tmp_path / "from_b64.zip"
    b64_zip.write_bytes(base64.b64decode(meta["zip_bytes_b64"]))
    v_b64 = verify_audit_packet(b64_zip)
    assert v_b64["verified"] is True, v_b64

    # 2) Direct ZIP binary download + cryptographic headers
    r_zip = api_client.post(
        "/api/v1/seller/audit-packet",
        json={"demo": True, "format": "zip", "income_tax_rate_pct": 25.0},
    )
    assert r_zip.status_code == 200
    assert "application/zip" in r_zip.headers["content-type"]
    assert r_zip.content[:2] == b"PK"
    assert "attachment; filename=" in r_zip.headers.get("content-disposition", "")
    assert r_zip.headers.get("x-packet-merkle-root") == meta["packet_merkle_root"]
    expected_sha = hashlib.sha256(r_zip.content).hexdigest()
    assert r_zip.headers.get("x-packet-zip-sha256") == expected_sha
    assert r_zip.headers.get("x-zip-sha256") == expected_sha

    dl_zip = tmp_path / "downloaded.zip"
    dl_zip.write_bytes(r_zip.content)
    v_dl = verify_audit_packet(dl_zip)
    assert v_dl["verified"] is True, v_dl
    assert v_dl["packet_merkle_root"] == meta["packet_merkle_root"]

    # 3) Exact PWA flow: POST /api/v1/seller/close -> POST /api/v1/seller/audit-packet with summary close.proof
    r_close = api_client.post("/api/v1/seller/close", json={"demo": True, "shop": "PWA Shop"})
    assert r_close.status_code == 200
    close_data = r_close.json()
    r_pwa = api_client.post(
        "/api/v1/seller/audit-packet",
        json={
            "close": close_data,
            "proof": close_data.get("proof"),
            "shop": close_data["shop"],
            "format": "zip",
            "income_tax_rate_pct": 20.0,
        },
    )
    assert r_pwa.status_code == 200
    pwa_zip = tmp_path / "pwa_packet.zip"
    pwa_zip.write_bytes(r_pwa.content)
    v_pwa = verify_audit_packet(pwa_zip)
    assert v_pwa["verified"] is True, v_pwa

    # 4) Close supplied without proof builds proof automatically
    r_noproof = api_client.post(
        "/api/v1/seller/audit-packet",
        json={"close": close_data, "format": "json"},
    )
    assert r_noproof.status_code == 200, r_noproof.text
    assert r_noproof.json()["ledger_summary"]["balanced"] is True

    # 5) Invalid format -> 400
    r_bad = api_client.post("/api/v1/seller/audit-packet", json={"demo": True, "format": "tar"})
    assert r_bad.status_code == 400
    assert len(COUNTERS) == 20


def test_api_seller_fx_uniform_cross_border_and_errors(api_client: TestClient):
    """POST /api/v1/seller/fx supports uniform EUR, mixed cross-border components, custom rates, and 400 errors."""
    # 1) Uniform USD -> EUR conversion
    r_eur = api_client.post("/api/v1/seller/fx", json={"demo": True, "base_currency": "EUR"})
    assert r_eur.status_code == 200, r_eur.text
    eur = r_eur.json()
    assert eur["base_currency"] == "EUR"
    assert eur["mode"] == "uniform"
    assert eur["identity_verified"] is True
    assert eur["identity_residual_minor"] == 0
    assert eur["normalized_kpis"]["gmv"] > 0

    # 2) Cross-border mixed currencies
    r_mix = api_client.post(
        "/api/v1/seller/fx",
        json={
            "demo": True,
            "base_currency": "USD",
            "component_currencies": {
                "gmv": "EUR",
                "fees": "EUR",
                "shipping": "GBP",
                "cogs": "CNY",
            },
        },
    )
    assert r_mix.status_code == 200, r_mix.text
    mix = r_mix.json()
    assert mix["mode"] == "mixed_cross_border"
    assert mix["identity_verified"] is True
    assert mix["exposure"]["has_fx_exposure"] is True
    assert set(mix["exposure"]["non_base_currencies"]) == {"CNY", "EUR", "GBP"}
    assert len(mix["sensitivity_matrix"]) == 5

    # 3) Custom rates override
    r_custom = api_client.post(
        "/api/v1/seller/fx",
        json={"demo": True, "base_currency": "EUR", "rates": {"EUR": "1.10"}},
    )
    assert r_custom.status_code == 200, r_custom.text
    assert r_custom.json()["identity_verified"] is True

    # 4) Invalid currency & invalid rate -> HTTP 400
    assert api_client.post("/api/v1/seller/fx", json={"demo": True, "base_currency": "NOPE"}).status_code == 400
    assert (
        api_client.post("/api/v1/seller/fx", json={"demo": True, "base_currency": "EUR", "rates": {"EUR": -1}}).status_code
        == 400
    )
    assert len(COUNTERS) == 20


def test_sdk_v23_audit_packet_and_fx_local_and_http_parity(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    """OmniOneClient audit_packet, verify_audit_packet, and fx_normalize achieve full local + HTTP parity."""
    local_sdk = OmniOneClient.local()
    http_sdk = OmniOneClient("http://testserver")

    def _http_post(path: str, payload: dict) -> dict:
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()

    monkeypatch.setattr(http_sdk, "_post", _http_post)

    # Audit packet parity (JSON + base64 zip)
    pkt_local = local_sdk.audit_packet(demo=True, income_tax_rate_pct=25.0, include_zip_b64=True)
    pkt_http = http_sdk.audit_packet(demo=True, income_tax_rate_pct=25.0, include_zip_b64=True)
    assert pkt_local["packet_merkle_root"] == pkt_http["packet_merkle_root"]
    assert pkt_local["zip_sha256"] == pkt_http["zip_sha256"]
    assert pkt_local["zip_bytes_b64"] == pkt_http["zip_bytes_b64"]
    assert pkt_local["ledger_summary"] == pkt_http["ledger_summary"]
    assert pkt_local["ledger_summary"]["balanced"] is True

    # Local write + verify_audit_packet helper
    out_dir = tmp_path / "sdk_pkt"
    out_zip = tmp_path / "sdk_pkt.zip"
    pkt_written = local_sdk.audit_packet(demo=True, out_dir=out_dir, write_zip=True, zip_path=out_zip)
    assert out_dir.is_dir() and out_zip.is_file()
    assert pkt_written["zip_sha256"] == pkt_local["zip_sha256"]
    assert local_sdk.verify_audit_packet(out_dir)["verified"] is True
    assert local_sdk.verify_audit_packet(out_zip)["verified"] is True

    # FX normalization parity (uniform + mixed cross-border)
    fx_local = local_sdk.fx_normalize(demo=True, base_currency="EUR")
    fx_http = http_sdk.fx_normalize(demo=True, base_currency="EUR")
    assert fx_local["identity_verified"] is True
    assert fx_local == fx_http

    comp = {"gmv": "EUR", "fees": "EUR", "shipping": "GBP", "cogs": "CNY"}
    fx_mix_local = local_sdk.fx_normalize(demo=True, base_currency="USD", component_currencies=comp)
    fx_mix_http = http_sdk.fx_normalize(demo=True, base_currency="USD", component_currencies=comp)
    assert fx_mix_local["mode"] == "mixed_cross_border"
    assert fx_mix_local == fx_mix_http


def test_api_seller_sentinel_demo_series_history_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/sentinel supports demo drift/healthy, explicit series, CloseMemory history, formats, and 400 errors."""
    from omni_one.packs.margin_sentinel import make_demo_sentinel_series

    # 1) Demo with drift -> ALERT/CRITICAL, intact VCP chain, non-zero 30d drag
    r_drift = api_client.post(
        "/api/v1/seller/sentinel",
        json={"demo": True, "seed": 42, "days": 14, "inject_drift": True, "shop": "Sentinel API Shop"},
    )
    assert r_drift.status_code == 200, r_drift.text
    d = r_drift.json()
    assert d["schema_version"] == "sentinel-1.0"
    assert d["shop"] == "Sentinel API Shop"
    assert d["observations"] == 14
    assert d["sufficient_history"] is True
    assert d["status"] in {"ALERT", "CRITICAL"}
    assert d["total_estimated_30d_impact_usd"] > 0
    assert d["vcp_chain"]["checked"] is True
    assert d["vcp_chain"]["chain_intact"] is True
    assert len(d["alerts"]) >= 2

    # 2) Demo without drift -> HEALTHY
    r_ok = api_client.post(
        "/api/v1/seller/sentinel",
        json={"demo": True, "seed": 42, "days": 14, "inject_drift": False},
    )
    assert r_ok.status_code == 200, r_ok.text
    ok = r_ok.json()
    assert ok["status"] == "HEALTHY"
    assert ok["alerts"] == []
    assert ok["total_estimated_30d_impact_usd"] == 0.0

    # 3) Explicit series list
    custom_series = make_demo_sentinel_series(seed=7, days=8, shop="Series Shop", inject_drift=True)
    r_ser = api_client.post(
        "/api/v1/seller/sentinel",
        json={"series": custom_series, "shop": "Series Shop", "min_history": 3},
    )
    assert r_ser.status_code == 200, r_ser.text
    ser = r_ser.json()
    assert ser["observations"] == 8
    assert ser["shop"] == "Series Shop"
    assert ser["vcp_chain"]["chain_intact"] is True

    # 4) demo=False on empty shop history -> INSUFFICIENT_DATA
    r_empty = api_client.post(
        "/api/v1/seller/sentinel",
        json={"demo": False, "shop": "brand-new-empty-shop"},
    )
    assert r_empty.status_code == 200, r_empty.text
    assert r_empty.json()["status"] == "INSUFFICIENT_DATA"
    assert r_empty.json()["observations"] == 0

    # 5) Markdown and terminal formats
    r_md = api_client.post("/api/v1/seller/sentinel", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200 and "text/plain" in r_md.headers["content-type"]
    assert "## Omni-One Margin Sentinel" in r_md.text

    r_term = api_client.post("/api/v1/seller/sentinel", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200 and "text/plain" in r_term.headers["content-type"]
    assert "OMNI-ONE MARGIN SENTINEL" in r_term.text

    # 6) Validation errors -> HTTP 400
    assert api_client.post("/api/v1/seller/sentinel", json={"demo": True, "days": 0}).status_code == 400
    assert api_client.post("/api/v1/seller/sentinel", json={"demo": True, "days": -3}).status_code == 400
    assert api_client.post("/api/v1/seller/sentinel", json={"demo": True, "days": True}).status_code == 400
    assert api_client.post("/api/v1/seller/sentinel", json={"series": "not-a-list"}).status_code == 400
    assert api_client.post("/api/v1/seller/sentinel", json={"series": [123]}).status_code == 400
    assert api_client.post("/api/v1/seller/sentinel", json={"demo": True, "format": "xml"}).status_code == 400
    assert len(COUNTERS) == 20


def test_api_seller_notify_all_channels_sentinel_and_errors(api_client: TestClient):
    """POST /api/v1/seller/notify formats Slack/Discord/Teams/Email payloads, embeds sentinel, and returns 400 on bad channel."""
    # 1) Slack
    r_slack = api_client.post(
        "/api/v1/seller/notify",
        json={"demo": True, "channel": "slack", "shop": "Notify Shop", "income_tax_rate_pct": 25.0},
    )
    assert r_slack.status_code == 200, r_slack.text
    slack = r_slack.json()
    assert slack["channel"] == "slack"
    assert slack["schema_version"] == "notify-1.0"
    assert "Notify Shop" in slack["text"]
    assert "Safe-to-Spend" in slack["text"]
    assert isinstance(slack["blocks"], list) and len(slack["blocks"]) >= 3

    # 2) Discord with include_sentinel=True
    r_disc = api_client.post(
        "/api/v1/seller/notify",
        json={"demo": True, "channel": "discord", "include_sentinel": True},
    )
    assert r_disc.status_code == 200, r_disc.text
    disc = r_disc.json()
    assert disc["channel"] == "discord"
    assert "[SENTINEL" in disc["content"]
    assert isinstance(disc["embeds"], list) and len(disc["embeds"]) == 1
    assert any("Margin Sentinel" in f["name"] for f in disc["embeds"][0]["fields"])

    # 3) Microsoft Teams without tax reserve
    r_teams = api_client.post(
        "/api/v1/seller/notify",
        json={"demo": True, "channel": "teams", "include_tax_reserve": False},
    )
    assert r_teams.status_code == 200, r_teams.text
    teams = r_teams.json()
    assert teams["channel"] == "teams"
    assert teams["type"] == "message"
    card = teams["attachments"][0]["content"]
    assert card["type"] == "AdaptiveCard" and card["version"] == "1.4"

    # 4) Email with explicit close + sentinel dict
    snt = api_client.post("/api/v1/seller/sentinel", json={"demo": True, "days": 14}).json()
    close_data = api_client.post("/api/v1/seller/close", json={"demo": True, "shop": "Email Shop"}).json()
    r_email = api_client.post(
        "/api/v1/seller/notify",
        json={
            "close": close_data,
            "proof": close_data.get("proof"),
            "channel": "email",
            "sentinel": snt,
        },
    )
    assert r_email.status_code == 200, r_email.text
    email = r_email.json()
    assert email["channel"] == "email"
    assert "Email Shop" in email["subject"]
    assert "<!DOCTYPE html>" in email["html_body"]
    assert "Margin Sentinel" in email["html_body"]
    assert "https://" not in email["html_body"]

    # 5) Unknown channel -> HTTP 400
    r_bad = api_client.post("/api/v1/seller/notify", json={"demo": True, "channel": "pagerduty"})
    assert r_bad.status_code == 400
    assert len(COUNTERS) == 20


def test_sdk_v24_sentinel_and_notify_local_and_http_parity(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """OmniOneClient margin_sentinel and notify_payload achieve full local + HTTP parity."""
    local_sdk = OmniOneClient.local()
    http_sdk = OmniOneClient("http://testserver")

    def _http_post(path: str, payload: dict) -> dict:
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()

    monkeypatch.setattr(http_sdk, "_post", _http_post)

    # Margin Sentinel parity (drift + healthy + empty demo=False)
    s_drift_local = local_sdk.margin_sentinel(demo=True, seed=42, days=14, shop="Parity Shop", inject_drift=True)
    s_drift_http = http_sdk.margin_sentinel(demo=True, seed=42, days=14, shop="Parity Shop", inject_drift=True)
    assert s_drift_local == s_drift_http
    assert s_drift_local["vcp_chain"]["chain_intact"] is True
    assert len(s_drift_local["alerts"]) >= 2

    s_ok_local = local_sdk.margin_sentinel(demo=True, seed=42, days=14, inject_drift=False)
    s_ok_http = http_sdk.margin_sentinel(demo=True, seed=42, days=14, inject_drift=False)
    assert s_ok_local == s_ok_http
    assert s_ok_local["status"] == "HEALTHY"

    s_empty_local = local_sdk.margin_sentinel(demo=False, shop="no-history-shop")
    s_empty_http = http_sdk.margin_sentinel(demo=False, shop="no-history-shop")
    assert s_empty_local == s_empty_http
    assert s_empty_local["status"] == "INSUFFICIENT_DATA"

    # Notify payload parity across all 4 channels + sentinel attachment
    for ch in ("slack", "discord", "teams", "email"):
        n_local = local_sdk.notify_payload(
            channel=ch,
            demo=True,
            seed=42,
            shop="Parity Shop",
            income_tax_rate_pct=25.0,
            include_sentinel=(ch == "slack"),
        )
        n_http = http_sdk.notify_payload(
            channel=ch,
            demo=True,
            seed=42,
            shop="Parity Shop",
            income_tax_rate_pct=25.0,
            include_sentinel=(ch == "slack"),
        )
        assert n_local == n_http, f"parity mismatch on channel={ch}"
        assert n_local["channel"] == ch
        assert n_local["schema_version"] == "notify-1.0"


def test_api_seller_fee_audit_demo_events_close_schedules_formats_and_errors(
    api_client: TestClient, tmp_path: Path
):
    """POST /api/v1/seller/fee-audit supports demo, custom events, close fallback, custom schedules, formats & 400 errors."""
    from omni_one.packs.fee_auditor import make_demo_fee_audit_events
    from omni_one.packs.seller_os import make_seller_demo_folder

    # 1) Demo stream -> OVERCHARGED with Etsy + Stripe dispute tickets
    r_demo = api_client.post(
        "/api/v1/seller/fee-audit",
        json={"demo": True, "seed": 42, "shop": "Fee API Shop", "period_days": 7},
    )
    assert r_demo.status_code == 200, r_demo.text
    d = r_demo.json()
    assert d["schema_version"] == "fee-audit-1.0"
    assert d["shop"] == "Fee API Shop"
    assert d["status"] == "OVERCHARGED"
    assert d["period_days"] == 7
    assert d["total_overcharge_usd"] > 0
    assert d["estimated_30d_recoverable_usd"] > 0
    assert d["estimated_annual_recoverable_usd"] > d["estimated_30d_recoverable_usd"]
    assert {"etsy", "stripe"} <= set(d["dispute_tickets"])

    # 2) Explicit events + custom schedule override suppressing Etsy overcharges
    events = make_demo_fee_audit_events(seed=42, shop="Custom Sched Shop")
    r_sched = api_client.post(
        "/api/v1/seller/fee-audit",
        json={
            "events": events,
            "shop": "Custom Sched Shop",
            "schedules": {"etsy": {"rate_pct": "24.50", "fixed_usd": "0.45"}},
        },
    )
    assert r_sched.status_code == 200, r_sched.text
    s_obj = r_sched.json()
    assert "etsy" not in s_obj["dispute_tickets"]
    assert "stripe" in s_obj["dispute_tickets"]

    # 3) Sealed close dict fallback
    close_data = api_client.post("/api/v1/seller/close", json={"demo": True, "shop": "Close Fee Shop"}).json()
    r_close = api_client.post("/api/v1/seller/fee-audit", json={"close": close_data, "shop": "Close Fee Shop"})
    assert r_close.status_code == 200, r_close.text
    assert r_close.json()["orders_audited"] > 0

    # 4) Safe folder inside /tmp works; disallowed folder returns 400
    demo_dir = make_seller_demo_folder(tmp_path / "fee_shop", seed=42)
    r_folder = api_client.post("/api/v1/seller/fee-audit", json={"folder": str(demo_dir), "demo": False})
    assert r_folder.status_code == 200, r_folder.text
    assert r_folder.json()["orders_audited"] > 0
    assert api_client.post("/api/v1/seller/fee-audit", json={"folder": "/etc", "demo": False}).status_code == 400

    # 5) Markdown and terminal formats
    r_md = api_client.post("/api/v1/seller/fee-audit", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200 and "text/plain" in r_md.headers["content-type"]
    assert "## Omni-One Marketplace Fee Audit" in r_md.text

    r_term = api_client.post("/api/v1/seller/fee-audit", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200 and "text/plain" in r_term.headers["content-type"]
    assert "OMNI-ONE MARKETPLACE FEE AUDITOR" in r_term.text

    # 6) Validation errors -> HTTP 400
    assert api_client.post("/api/v1/seller/fee-audit", json={"demo": False}).status_code == 400
    assert api_client.post("/api/v1/seller/fee-audit", json={"events": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/fee-audit", json={"demo": True, "period_days": 0}).status_code == 400
    assert api_client.post("/api/v1/seller/fee-audit", json={"demo": True, "tolerance_usd": -1}).status_code == 400
    assert api_client.post("/api/v1/seller/fee-audit", json={"demo": True, "tolerance_bps": -5}).status_code == 400
    assert api_client.post("/api/v1/seller/fee-audit", json={"demo": True, "schedules": "nope"}).status_code == 400
    assert api_client.post("/api/v1/seller/fee-audit", json={"demo": True, "format": "xml"}).status_code == 400
    assert len(COUNTERS) == 20


def test_api_seller_portfolio_demo_base_eliminations_verify_and_errors(api_client: TestClient):
    """POST /api/v1/seller/portfolio consolidates multi-currency shops, verifies Merkle root, supports eliminations & 400s."""
    from omni_one.packs.portfolio_consolidator import make_demo_portfolio

    # 1) Demo portfolio in EUR with verification enabled
    r_eur = api_client.post(
        "/api/v1/seller/portfolio",
        json={
            "demo": True,
            "seed": 42,
            "base_currency": "EUR",
            "portfolio_name": "Euro Holding Co",
            "verify": True,
        },
    )
    assert r_eur.status_code == 200, r_eur.text
    eur = r_eur.json()
    assert eur["schema_version"] == "portfolio-1.0"
    assert eur["portfolio_name"] == "Euro Holding Co"
    assert eur["base_currency"] == "EUR"
    assert eur["shop_count"] == 3
    assert eur["identity_verified"] is True
    assert len(eur["portfolio_merkle_root"]) == 64
    assert eur["consolidated_ledger"]["balanced"] is True
    assert eur["verification"]["verified"] is True

    # 2) Explicit shops + symmetric intercompany elimination (zero profit impact) + include_ledger=False
    shops = make_demo_portfolio(seed=42)
    r_elim = api_client.post(
        "/api/v1/seller/portfolio",
        json={
            "shops": shops,
            "base_currency": "USD",
            "intercompany_eliminations": [
                {
                    "from_shop": "Northstar Goods US",
                    "to_shop": "Atelier Berlin EU",
                    "amount": "500.00",
                    "currency": "USD",
                    "memo": "Inter-brand wholesale transfer",
                }
            ],
            "include_ledger": False,
            "verify": True,
        },
    )
    assert r_elim.status_code == 200, r_elim.text
    el = r_elim.json()
    assert el["identity_verified"] is True
    assert el["consolidated_ledger"] is None
    assert el["intercompany_eliminations"]["count"] == 1
    assert el["intercompany_eliminations"]["net_profit_impact_minor"] == 0
    assert el["gross_kpis"]["minor_units"]["true_profit"] == el["consolidated_kpis"]["minor_units"]["true_profit"]
    assert el["verification"]["verified"] is True

    # 3) Markdown and terminal formats
    r_md = api_client.post("/api/v1/seller/portfolio", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200 and "text/plain" in r_md.headers["content-type"]
    assert "## Omni-One Multi-Shop Portfolio Consolidation" in r_md.text

    r_term = api_client.post("/api/v1/seller/portfolio", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200 and "text/plain" in r_term.headers["content-type"]
    assert "OMNI-ONE MULTI-SHOP PORTFOLIO CONSOLIDATION" in r_term.text

    # 4) Validation errors -> HTTP 400
    assert api_client.post("/api/v1/seller/portfolio", json={"demo": True, "base_currency": "INVALID"}).status_code == 400
    assert api_client.post("/api/v1/seller/portfolio", json={"demo": False}).status_code == 400
    assert api_client.post("/api/v1/seller/portfolio", json={"shops": "not-a-list"}).status_code == 400
    assert api_client.post("/api/v1/seller/portfolio", json={"demo": True, "rates": {"EUR": -1}}).status_code == 400
    assert api_client.post("/api/v1/seller/portfolio", json={"demo": True, "format": "xml"}).status_code == 400
    assert len(COUNTERS) == 20


def test_sdk_v25_fee_audit_and_portfolio_local_and_http_parity(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """OmniOneClient fee_audit and consolidate_portfolio achieve exact local + HTTP parity."""
    local_sdk = OmniOneClient.local()
    http_sdk = OmniOneClient("http://testserver")

    def _http_post(path: str, payload: dict) -> dict:
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()

    monkeypatch.setattr(http_sdk, "_post", _http_post)

    # Fee Audit parity (demo + period_days + custom schedule)
    fa_local = local_sdk.fee_audit(demo=True, seed=42, shop="Parity Fee Shop", period_days=7)
    fa_http = http_sdk.fee_audit(demo=True, seed=42, shop="Parity Fee Shop", period_days=7)
    assert fa_local == fa_http
    assert fa_local["status"] == "OVERCHARGED"
    assert fa_local["total_overcharge_usd"] > 0

    custom_sched = {"stripe": {"rate_pct": "5.50", "fixed_usd": "0.30"}}
    fa_s_local = local_sdk.fee_audit(demo=True, seed=42, schedules=custom_sched)
    fa_s_http = http_sdk.fee_audit(demo=True, seed=42, schedules=custom_sched)
    assert fa_s_local == fa_s_http
    assert "stripe" not in fa_s_local["dispute_tickets"]

    # Portfolio Consolidation parity (USD, EUR, verify=True, eliminations)
    elims = [
        {
            "from_shop": "Northstar Goods US",
            "to_shop": "Atelier Berlin EU",
            "amount": "250.00",
            "currency": "USD",
            "memo": "SDK parity elim",
        }
    ]
    for base_ccy in ("USD", "EUR"):
        pf_local = local_sdk.consolidate_portfolio(
            demo=True,
            seed=42,
            base_currency=base_ccy,
            intercompany_eliminations=elims,
            portfolio_name="SDK Parity Portfolio",
            verify=True,
        )
        pf_http = http_sdk.consolidate_portfolio(
            demo=True,
            seed=42,
            base_currency=base_ccy,
            intercompany_eliminations=elims,
            portfolio_name="SDK Parity Portfolio",
            verify=True,
        )
        assert pf_local == pf_http, f"portfolio parity mismatch on base_currency={base_ccy}"
        assert pf_local["identity_verified"] is True
        assert pf_local["verification"]["verified"] is True
        assert len(pf_local["portfolio_merkle_root"]) == 64


def test_api_seller_runway_demo_terms_close_folder_formats_and_errors(
    api_client: TestClient, tmp_path: Path
):
    """POST /api/v1/seller/runway supports demo squeeze/terms lift, explicit close, folder, formats & 400 errors."""
    from omni_one.packs.seller_os import make_seller_demo_folder

    # 1) Default demo -> SQUEEZE_RISK under NET0, positive lift under SPLIT_50_50 / NET15 / NET30
    r_net0 = api_client.post(
        "/api/v1/seller/runway",
        json={"demo": True, "seed": 42, "shop": "Runway API Shop"},
    )
    assert r_net0.status_code == 200, r_net0.text
    d0 = r_net0.json()
    assert d0["schema_version"] == "runway-1.0"
    assert d0["shop"] == "Runway API Shop"
    assert d0["conservation_verified"] is True
    assert d0["supplier_terms"] == "NET0"
    assert d0["status"] == "SQUEEZE_RISK"
    assert d0["trough_balance_usd"] < 0
    assert d0["what_if_terms"]["SPLIT_50_50"]["trough_lift_vs_net0_usd"] > 0
    assert d0["what_if_terms"]["NET15"]["status"] == "COMFORTABLE"
    assert len(d0["daily_ledger"]) == 30

    # 2) Demo overridden to NET15 -> flips COMFORTABLE with positive max_safe_owner_draw_today_usd
    r_net15 = api_client.post(
        "/api/v1/seller/runway",
        json={"demo": True, "supplier_terms": "NET15", "horizon_days": 45, "quarterly_tax_day": None},
    )
    assert r_net15.status_code == 200, r_net15.text
    d15 = r_net15.json()
    assert d15["conservation_verified"] is True
    assert d15["horizon_days"] == 45
    assert d15["status"] == "COMFORTABLE"
    assert d15["max_safe_owner_draw_today_usd"] > 0
    assert d15["totals"]["total_tax_outflows_usd"] == 0.0

    # 3) Explicit close dict + fixed bills
    close_data = api_client.post("/api/v1/seller/close", json={"demo": True, "shop": "Close Runway Shop"}).json()
    r_close = api_client.post(
        "/api/v1/seller/runway",
        json={
            "close": close_data,
            "opening_cash_usd": 1800.0,
            "payout_lag_days": 7,
            "fixed_bills": [{"name": "Warehouse", "amount_usd": 400.0, "day": 4}],
        },
    )
    assert r_close.status_code == 200, r_close.text
    rc = r_close.json()
    assert rc["shop"] == "Close Runway Shop"
    assert rc["conservation_verified"] is True
    assert rc["payout_lag_days"] == 7
    assert rc["totals"]["total_bills_outflows_usd"] == 400.0

    # 4) Safe folder inside /tmp works; disallowed folder returns 400
    demo_dir = make_seller_demo_folder(tmp_path / "runway_shop", seed=42)
    r_folder = api_client.post("/api/v1/seller/runway", json={"folder": str(demo_dir), "demo": False})
    assert r_folder.status_code == 200, r_folder.text
    assert r_folder.json()["conservation_verified"] is True
    assert api_client.post("/api/v1/seller/runway", json={"folder": "/etc", "demo": False}).status_code == 400

    # 5) Markdown and terminal formats
    r_md = api_client.post("/api/v1/seller/runway", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200 and "text/plain" in r_md.headers["content-type"]
    assert "## Omni-One Working-Capital Cash Runway" in r_md.text

    r_term = api_client.post("/api/v1/seller/runway", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200 and "text/plain" in r_term.headers["content-type"]
    assert "OMNI-ONE WORKING-CAPITAL CASH RUNWAY" in r_term.text

    # 6) Validation errors -> HTTP 400
    assert api_client.post("/api/v1/seller/runway", json={"demo": False}).status_code == 400
    assert api_client.post("/api/v1/seller/runway", json={"demo": True, "supplier_terms": "NET99"}).status_code == 400
    assert api_client.post("/api/v1/seller/runway", json={"demo": True, "horizon_days": 0}).status_code == 400
    assert api_client.post("/api/v1/seller/runway", json={"demo": True, "horizon_days": 500}).status_code == 400
    assert api_client.post("/api/v1/seller/runway", json={"demo": True, "payout_lag_days": -1}).status_code == 400
    assert api_client.post("/api/v1/seller/runway", json={"demo": True, "safety_buffer_usd": -10}).status_code == 400
    assert api_client.post("/api/v1/seller/runway", json={"demo": True, "format": "xml"}).status_code == 400
    assert len(COUNTERS) == 20


def test_api_seller_cohorts_demo_events_pii_folder_formats_and_errors(
    api_client: TestClient, tmp_path: Path
):
    """POST /api/v1/seller/cohorts enforces zero-PII pseudonymization, supports events/folder/formats & 400 errors."""
    from omni_one.packs.seller_os import make_seller_demo_folder

    # 1) Demo stream -> 36 customers, 75 orders, 6 RFM segments, zero PII leakage
    r_demo = api_client.post(
        "/api/v1/seller/cohorts",
        json={"demo": True, "seed": 42, "shop": "Cohort API Shop", "cac_usd": 18.0},
    )
    assert r_demo.status_code == 200, r_demo.text
    assert "@example.com" not in r_demo.text
    d = r_demo.json()
    assert d["schema_version"] == "cohort-ltv-1.0"
    assert d["shop"] == "Cohort API Shop"
    assert d["pii_redacted"] is True
    assert d["total_customers"] == 36
    assert d["total_orders"] == 75
    assert len(d["cohorts"]) == 4
    assert len(d["segments"]) == 6
    assert d["ltv_to_cac_ratio"] > 0
    assert d["total_winback_opportunity_usd"] > 0
    assert all(t["customer_hash"].startswith("cust_") for t in d["winback_targets"])

    # 2) Explicit raw events containing sensitive emails -> zero raw email anywhere in response
    raw_events = [
        {
            "timestamp": "2026-08-05T10:00:00Z",
            "source": "orders",
            "value": 95.0,
            "metadata": {
                "customer_email": "secret.vip.buyer@private.org",
                "product": "Ceramic Mug",
                "gmv": 95.0,
                "fees": 3.0,
                "shipping": 4.0,
                "citation": "[orders.csv:2]",
            },
        },
        {
            "timestamp": "2026-08-20T10:00:00Z",
            "source": "orders",
            "value": 105.0,
            "metadata": {
                "customer_email": "secret.vip.buyer@private.org",
                "product": "Ceramic Mug",
                "gmv": 105.0,
                "fees": 3.5,
                "shipping": 4.0,
                "citation": "[orders.csv:3]",
            },
        },
    ]
    r_ev = api_client.post(
        "/api/v1/seller/cohorts",
        json={
            "events": raw_events,
            "cac_usd": 20.0,
            "reference_date": "2026-10-30",
            "cogs_fallback_pct": 25.0,
            "shop": "Privacy Shop",
        },
    )
    assert r_ev.status_code == 200, r_ev.text
    assert "secret.vip.buyer@private.org" not in r_ev.text
    ev_res = r_ev.json()
    assert ev_res["pii_redacted"] is True
    assert ev_res["total_customers"] == 1
    assert ev_res["repeat_customers"] == 1
    assert ev_res["reference_date"] == "2026-10-30"
    assert ev_res["winback_targets"][0]["citation"] == "[orders.csv:3]"

    # 3) Safe folder inside /tmp works; disallowed folder returns 400
    demo_dir = make_seller_demo_folder(tmp_path / "cohort_shop", seed=42)
    r_folder = api_client.post("/api/v1/seller/cohorts", json={"folder": str(demo_dir), "demo": False})
    assert r_folder.status_code == 200, r_folder.text
    assert r_folder.json()["pii_redacted"] is True
    assert r_folder.json()["total_orders"] > 0
    assert api_client.post("/api/v1/seller/cohorts", json={"folder": "/etc", "demo": False}).status_code == 400

    # 4) Markdown and terminal formats
    r_md = api_client.post("/api/v1/seller/cohorts", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200 and "text/plain" in r_md.headers["content-type"]
    assert "## Omni-One Cohort Retention & RFM/LTV Report" in r_md.text
    assert "@example.com" not in r_md.text

    r_term = api_client.post("/api/v1/seller/cohorts", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200 and "text/plain" in r_term.headers["content-type"]
    assert "OMNI-ONE COHORT RETENTION & RFM/LTV ENGINE" in r_term.text
    assert "@example.com" not in r_term.text

    # 5) Validation errors -> HTTP 400
    assert api_client.post("/api/v1/seller/cohorts", json={"demo": False}).status_code == 400
    assert api_client.post("/api/v1/seller/cohorts", json={"events": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/cohorts", json={"demo": True, "cac_usd": -5}).status_code == 400
    assert api_client.post("/api/v1/seller/cohorts", json={"demo": True, "cogs_fallback_pct": 120}).status_code == 400
    assert api_client.post("/api/v1/seller/cohorts", json={"demo": True, "format": "csv"}).status_code == 400
    assert len(COUNTERS) == 20


def test_sdk_v26_runway_and_cohorts_local_and_http_parity(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """OmniOneClient simulate_cash_runway and analyze_cohorts achieve exact local + HTTP parity."""
    local_sdk = OmniOneClient.local()
    http_sdk = OmniOneClient("http://testserver")

    def _http_post(path: str, payload: dict) -> dict:
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()

    monkeypatch.setattr(http_sdk, "_post", _http_post)

    # Cash Runway parity (demo default, NET15 override, quarterly_tax_day=None)
    for term in ("NET0", "SPLIT_50_50", "NET15", "NET30"):
        rw_local = local_sdk.simulate_cash_runway(
            demo=True,
            seed=42,
            shop="SDK Runway Shop",
            supplier_terms=term,
            horizon_days=30,
        )
        rw_http = http_sdk.simulate_cash_runway(
            demo=True,
            seed=42,
            shop="SDK Runway Shop",
            supplier_terms=term,
            horizon_days=30,
        )
        assert rw_local == rw_http, f"runway parity mismatch on terms={term}"
        assert rw_local["conservation_verified"] is True

    rw_notax_local = local_sdk.simulate_cash_runway(demo=True, quarterly_tax_day=None)
    rw_notax_http = http_sdk.simulate_cash_runway(demo=True, quarterly_tax_day=None)
    assert rw_notax_local == rw_notax_http
    assert rw_notax_local["totals"]["total_tax_outflows_usd"] == 0.0

    # Customer Cohorts parity (demo + custom cac/cogs_fallback_pct/reference_date)
    ch_local = local_sdk.analyze_cohorts(
        demo=True,
        seed=42,
        shop="SDK Cohort Shop",
        cac_usd=22.5,
        cogs_fallback_pct=28.0,
        reference_date="2026-10-31",
    )
    ch_http = http_sdk.analyze_cohorts(
        demo=True,
        seed=42,
        shop="SDK Cohort Shop",
        cac_usd=22.5,
        cogs_fallback_pct=28.0,
        reference_date="2026-10-31",
    )
    assert ch_local == ch_http
    assert ch_local["pii_redacted"] is True
    assert ch_local["total_customers"] == 36
    assert ch_local["total_orders"] == 75


def test_api_seller_tax_season_demo_overrides_closes_formats_and_errors(
    api_client: TestClient, tmp_path: Path
):
    """POST /api/v1/seller/tax-season supports demo, CP2000 overrides, explicit closes/folder, CSV/markdown/terminal, and 400s."""
    from omni_one.packs.seller_os import make_seller_demo_folder

    # 1) Default demo -> 12 closes, reconciliation_verified=True, exact 4-quarter vouchers
    r_demo = api_client.post(
        "/api/v1/seller/tax-season",
        json={"demo": True, "seed": 42, "shop": "Tax API Shop"},
    )
    assert r_demo.status_code == 200, r_demo.text
    d = r_demo.json()
    assert d["schema_version"] == "tax-season-1.0"
    assert d["shop"] == "Tax API Shop"
    assert d["closes_count"] == 12
    assert d["reconciliation_verified"] is True
    assert d["residual_cents"] == 0
    assert d["variance_status"] == "MATCHED"
    assert len(d["quarterly_vouchers"]) == 4
    assert sum(v["amount_cents"] for v in d["quarterly_vouchers"]) == d["tax_estimate"]["total_estimated_tax_cents"]
    assert d["deductions_tax_savings_usd"] > 0

    # 2) Overreported 1099-K override -> CP2000 review status & custom home office / vault balance
    r_over = api_client.post(
        "/api/v1/seller/tax-season",
        json={
            "demo": True,
            "seed": 42,
            "tax_year": 2027,
            "form_1099k_gross_usd": 250000.0,
            "home_office_usd": 2000.0,
            "federal_marginal_pct": 24.0,
            "state_tax_pct": 6.0,
            "tax_vault_balance_usd": 50000.0,
        },
    )
    assert r_over.status_code == 200, r_over.text
    ov = r_over.json()
    assert ov["tax_year"] == 2027
    assert ov["reconciliation_verified"] is True
    assert ov["variance_status"] == "OVERREPORTED_1099K_REVIEW"
    assert ov["status"] == "REVIEW_1099K_VARIANCE"
    assert ov["schedule_c"]["line_30_home_office_usd"] == 2000.0

    # 3) Explicit close dict + other_deductions
    close_data = api_client.post("/api/v1/seller/close", json={"demo": True, "shop": "Single Close Tax"}).json()
    r_cls = api_client.post(
        "/api/v1/seller/tax-season",
        json={
            "close": close_data,
            "other_deductions": [{"name": "Packaging", "amount_usd": 15.0, "citation": "[receipts.csv:2]"}],
            "sales_tax_passthrough_usd": 20.0,
            "returns_allowances_usd": 10.0,
        },
    )
    assert r_cls.status_code == 200, r_cls.text
    rc = r_cls.json()
    assert rc["shop"] == "Single Close Tax"
    assert rc["closes_count"] == 1
    assert rc["reconciliation_verified"] is True
    assert "[receipts.csv:2]" in rc["citations"]

    # 4) Safe folder inside /tmp works; disallowed folder returns 400
    demo_dir = make_seller_demo_folder(tmp_path / "tax_api_shop", seed=42)
    r_folder = api_client.post("/api/v1/seller/tax-season", json={"folder": str(demo_dir), "demo": False})
    assert r_folder.status_code == 200, r_folder.text
    assert r_folder.json()["reconciliation_verified"] is True
    assert api_client.post("/api/v1/seller/tax-season", json={"folder": "/etc", "demo": False}).status_code == 400

    # 5) CSV PlainTextResponse + Markdown / Terminal rendered dicts
    r_csv = api_client.post("/api/v1/seller/tax-season", json={"demo": True, "format": "csv"})
    assert r_csv.status_code == 200, r_csv.text
    assert "text/csv" in r_csv.headers["content-type"]
    assert "Section,Form,Line,Description,AmountUSD" in r_csv.text
    assert "Line 31" in r_csv.text

    r_md = api_client.post("/api/v1/seller/tax-season", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200, r_md.text
    md_obj = r_md.json()
    assert md_obj["format"] == "markdown"
    assert "## Omni-One Tax-Season Packet" in md_obj["rendered"]

    r_term = api_client.post("/api/v1/seller/tax-season", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200, r_term.text
    term_obj = r_term.json()
    assert term_obj["format"] == "terminal"
    assert "OMNI-ONE TAX-SEASON ENGINE" in term_obj["rendered"]

    # 6) Validation errors -> HTTP 400
    assert api_client.post("/api/v1/seller/tax-season", json={"demo": False}).status_code == 400
    assert api_client.post("/api/v1/seller/tax-season", json={"closes": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/tax-season", json={"demo": True, "tax_year": 1990}).status_code == 400
    assert api_client.post("/api/v1/seller/tax-season", json={"demo": True, "federal_marginal_pct": 85}).status_code == 400
    assert api_client.post("/api/v1/seller/tax-season", json={"demo": True, "state_tax_pct": -1}).status_code == 400
    assert api_client.post("/api/v1/seller/tax-season", json={"demo": True, "format": "xml"}).status_code == 400
    assert len(COUNTERS) == 20


def test_api_seller_pricing_demo_close_elasticity_folder_formats_and_errors(
    api_client: TestClient, tmp_path: Path
):
    """POST /api/v1/seller/pricing supports demo, underwater SKU rescue, elasticity overrides, folder, formats & 400s."""
    from omni_one.packs.seller_os import make_seller_demo_folder

    # 1) Default demo -> 4+ SKUs, non-negative 30d profit lift, 2-pack/3-pack bundle economics
    r_demo = api_client.post(
        "/api/v1/seller/pricing",
        json={"demo": True, "seed": 42, "shop": "Pricing API Shop"},
    )
    assert r_demo.status_code == 200, r_demo.text
    d = r_demo.json()
    assert d["schema_version"] == "pricing-1.0"
    assert d["shop"] == "Pricing API Shop"
    assert d["sku_count"] >= 4
    assert d["projected_30d_profit_lift_usd"] >= 0
    assert len(d["top_bundle_opportunities"]) >= 1
    assert d["skus"][0]["bundle_2pack"]["pack_size"] == 2
    assert d["skus"][0]["bundle_3pack"]["pack_size"] == 3

    # 2) Explicit close with underwater SKU + per-SKU elasticity override
    underwater_close = {
        "shop": "Underwater Shop",
        "date": "2026-10-15",
        "sku_pnl": [
            {
                "sku_norm": "heavy_candle",
                "product": "Heavy Glass Candle",
                "units_sold": 5,
                "gmv": 60.0,
                "fees": 6.0,
                "shipping": 30.0,
                "cogs": 40.0,
                "citation": "[orders.csv:9]",
            }
        ],
    }
    r_uw = api_client.post(
        "/api/v1/seller/pricing",
        json={
            "close": underwater_close,
            "elasticity_by_sku": {"heavy_candle": -1.5},
            "bundle_2pack_discount_pct": 10.0,
            "bundle_3pack_discount_pct": 15.0,
        },
    )
    assert r_uw.status_code == 200, r_uw.text
    uw = r_uw.json()
    assert uw["shop"] == "Underwater Shop"
    assert uw["underwater_count"] == 1
    sku = uw["skus"][0]
    assert sku["recommended_action"] == "FIX_UNDERWATER"
    assert sku["optimal_price_usd"] > sku["break_even_price_usd"]
    assert sku["citation"] == "[orders.csv:9]"
    assert sku["bundle_2pack"]["discount_pct"] == 10.0
    assert sku["bundle_3pack"]["discount_pct"] == 15.0

    # 3) Safe folder inside /tmp works; disallowed folder returns 400
    demo_dir = make_seller_demo_folder(tmp_path / "pricing_api_shop", seed=42)
    r_folder = api_client.post("/api/v1/seller/pricing", json={"folder": str(demo_dir), "demo": False})
    assert r_folder.status_code == 200, r_folder.text
    assert r_folder.json()["sku_count"] >= 4
    assert api_client.post("/api/v1/seller/pricing", json={"folder": "/etc", "demo": False}).status_code == 400

    # 4) Markdown and terminal formats
    r_md = api_client.post("/api/v1/seller/pricing", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200, r_md.text
    assert r_md.json()["format"] == "markdown"
    assert "## Omni-One Unit-Economics Pricing & Bundle Optimizer" in r_md.json()["rendered"]

    r_term = api_client.post("/api/v1/seller/pricing", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200, r_term.text
    assert r_term.json()["format"] == "terminal"
    assert "OMNI-ONE UNIT-ECONOMICS PRICING & BUNDLE OPTIMIZER" in r_term.json()["rendered"]

    # 5) Validation errors -> HTTP 400
    assert api_client.post("/api/v1/seller/pricing", json={"demo": False}).status_code == 400
    assert api_client.post("/api/v1/seller/pricing", json={"close": "not-a-dict"}).status_code == 400
    assert api_client.post("/api/v1/seller/pricing", json={"demo": True, "default_elasticity": -0.5}).status_code == 400
    assert api_client.post("/api/v1/seller/pricing", json={"demo": True, "target_margin_pct": 99.0}).status_code == 400
    assert api_client.post("/api/v1/seller/pricing", json={"demo": True, "min_margin_floor_pct": -5.0}).status_code == 400
    assert api_client.post("/api/v1/seller/pricing", json={"demo": True, "format": "csv"}).status_code == 400
    assert len(COUNTERS) == 20


def test_sdk_v27_tax_season_and_pricing_local_and_http_parity(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """OmniOneClient reconcile_tax_season and optimize_pricing achieve exact local + HTTP parity."""
    local_sdk = OmniOneClient.local()
    http_sdk = OmniOneClient("http://testserver")

    def _http_post(path: str, payload: dict) -> dict:
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()

    def _http_post_text(path: str, payload: dict) -> str:
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.text

    monkeypatch.setattr(http_sdk, "_post", _http_post)
    monkeypatch.setattr(http_sdk, "_post_text", _http_post_text)

    # Tax-Season parity (JSON, overrides, CSV, markdown)
    ts_local = local_sdk.reconcile_tax_season(
        demo=True,
        seed=42,
        shop="SDK Tax Shop",
        tax_year=2026,
        federal_marginal_pct=24.0,
        state_tax_pct=5.5,
    )
    ts_http = http_sdk.reconcile_tax_season(
        demo=True,
        seed=42,
        shop="SDK Tax Shop",
        tax_year=2026,
        federal_marginal_pct=24.0,
        state_tax_pct=5.5,
    )
    assert isinstance(ts_local, dict) and isinstance(ts_http, dict)
    assert ts_local == ts_http
    assert ts_local["reconciliation_verified"] is True

    csv_local = local_sdk.reconcile_tax_season(demo=True, seed=42, format="csv")
    csv_http = http_sdk.reconcile_tax_season(demo=True, seed=42, format="csv")
    assert isinstance(csv_local, str) and isinstance(csv_http, str)
    assert csv_local == csv_http
    assert "Line 31" in csv_local

    md_local = local_sdk.reconcile_tax_season(demo=True, seed=42, format="markdown")
    md_http = http_sdk.reconcile_tax_season(demo=True, seed=42, format="markdown")
    assert md_local == md_http
    assert isinstance(md_local, dict) and "## Omni-One Tax-Season Packet" in md_local["rendered"]

    # Pricing Optimizer parity (JSON, custom parameters, markdown)
    pr_local = local_sdk.optimize_pricing(
        demo=True,
        seed=42,
        shop="SDK Pricing Shop",
        target_margin_pct=60.0,
        min_margin_floor_pct=30.0,
        default_elasticity=-1.4,
        bundle_2pack_discount_pct=10.0,
        bundle_3pack_discount_pct=14.0,
    )
    pr_http = http_sdk.optimize_pricing(
        demo=True,
        seed=42,
        shop="SDK Pricing Shop",
        target_margin_pct=60.0,
        min_margin_floor_pct=30.0,
        default_elasticity=-1.4,
        bundle_2pack_discount_pct=10.0,
        bundle_3pack_discount_pct=14.0,
    )
    assert pr_local == pr_http
    assert pr_local["sku_count"] >= 4
    assert pr_local["projected_30d_profit_lift_usd"] >= 0

    pr_md_local = local_sdk.optimize_pricing(demo=True, seed=42, format="markdown")
    pr_md_http = http_sdk.optimize_pricing(demo=True, seed=42, format="markdown")
    assert pr_md_local == pr_md_http
    assert "## Omni-One Unit-Economics Pricing & Bundle Optimizer" in pr_md_local["rendered"]


def test_api_seller_landed_cost_demo_bases_items_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/landed-cost supports demo, all 4 bases, custom items, tariff shocks, formats & 400s."""
    # 1) Default demo -> 4 SKUs, Hamilton exact-cent apportionment (0c residual), tariff shocks & cost_catalog_patch
    r_demo = api_client.post(
        "/api/v1/seller/landed-cost",
        json={"demo": True, "seed": 42, "shop": "Landed API Shop"},
    )
    assert r_demo.status_code == 200, r_demo.text
    d = r_demo.json()
    assert d["schema_version"] == "landed-cost-1.0"
    assert d["shop"] == "Landed API Shop"
    assert d["allocation_basis"] == "value"
    assert d["item_count"] == 4
    assert d["apportionment_verified"] is True
    assert d["apportionment_residual_cents"] == 0
    assert d["allocated_shared_costs_cents"] == d["total_shared_costs_cents"] > 0
    assert d["portfolio_margin_illusion_bps"] > 0
    assert len(d["tariff_stress_tests"]) == 4
    assert len(d["cost_catalog_patch"]) == 4

    # 2) All 4 allocation bases hold exact 0c residual
    for basis in ("value", "weight", "units", "volume"):
        r_b = api_client.post(
            "/api/v1/seller/landed-cost",
            json={"demo": True, "allocation_basis": basis, "freight_usd": 511.11, "brokerage_usd": 173.33},
        )
        assert r_b.status_code == 200, r_b.text
        b_obj = r_b.json()
        assert b_obj["allocation_basis"] == basis
        assert b_obj["apportionment_verified"] is True
        assert b_obj["apportionment_residual_cents"] == 0
        assert sum(it["allocated_shared_cents"] for it in b_obj["items"]) == b_obj["total_shared_costs_cents"]

    # 3) Explicit items + custom tariff shock list & shipment_id
    custom_items = [
        {
            "sku": "BAG-99",
            "product": "Leather Satchel",
            "units": 25,
            "factory_unit_cost_usd": 18.0,
            "retail_price_usd": 85.0,
            "category": "leather_bags",
            "weight_kg": 0.8,
            "citation": "[supplier_po.pdf:7]",
        },
        {
            "sku": "MUG-12",
            "product": "Glazed Mug",
            "units": 50,
            "factory_unit_cost_usd": 4.2,
            "retail_price_usd": 22.0,
            "category": "ceramics",
            "weight_kg": 0.4,
            "citation": "[supplier_po.pdf:8]",
        },
    ]
    r_custom = api_client.post(
        "/api/v1/seller/landed-cost",
        json={
            "items": custom_items,
            "freight_usd": 300.0,
            "insurance_usd": 45.0,
            "brokerage_usd": 120.0,
            "allocation_basis": "weight",
            "tariff_shock_pcts": [0.0, 20.0, 40.0],
            "shipment_id": "SHIP-CUSTOM-01",
            "shop": "Custom Import Shop",
        },
    )
    assert r_custom.status_code == 200, r_custom.text
    c_obj = r_custom.json()
    assert c_obj["shipment_id"] == "SHIP-CUSTOM-01"
    assert c_obj["shop"] == "Custom Import Shop"
    assert c_obj["apportionment_verified"] is True
    assert c_obj["apportionment_residual_cents"] == 0
    assert len(c_obj["tariff_stress_tests"]) == 3
    assert c_obj["items"][0]["citation"] == "[supplier_po.pdf:7]"
    assert "[landed:SHIP-CUSTOM-01:BAG-99]" in c_obj["cost_catalog_patch"]["leather satchel"]["citation"]

    # 4) Markdown and terminal formats
    r_md = api_client.post("/api/v1/seller/landed-cost", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200, r_md.text
    assert r_md.json()["format"] == "markdown"
    assert "## Omni-One Landed-Cost & Tariff Margin Shield" in r_md.json()["rendered"]

    r_term = api_client.post("/api/v1/seller/landed-cost", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200, r_term.text
    assert r_term.json()["format"] == "terminal"
    assert "OMNI-ONE LANDED-COST & TARIFF MARGIN SHIELD" in r_term.json()["rendered"]

    # 5) Validation errors -> HTTP 400
    assert api_client.post("/api/v1/seller/landed-cost", json={"demo": False}).status_code == 400
    assert api_client.post("/api/v1/seller/landed-cost", json={"items": "not-a-list"}).status_code == 400
    assert api_client.post("/api/v1/seller/landed-cost", json={"demo": True, "allocation_basis": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/landed-cost", json={"demo": True, "freight_usd": -10}).status_code == 400
    assert api_client.post("/api/v1/seller/landed-cost", json={"demo": True, "target_margin_pct": 95}).status_code == 400
    assert api_client.post("/api/v1/seller/landed-cost", json={"demo": True, "fee_rate_pct": 60}).status_code == 400
    assert api_client.post("/api/v1/seller/landed-cost", json={"demo": True, "format": "csv"}).status_code == 400
    assert len(COUNTERS) == 20


def test_api_seller_dead_stock_demo_items_close_folder_formats_and_errors(
    api_client: TestClient, tmp_path: Path
):
    """POST /api/v1/seller/dead-stock supports demo, inventory_items/items, close, folder, formats & 400s."""
    from omni_one.packs.seller_os import make_seller_demo_folder

    # 1) Default demo -> 6 SKUs across 5 classifications, capital conservation verified, positive cash freed
    r_demo = api_client.post(
        "/api/v1/seller/dead-stock",
        json={"demo": True, "seed": 42, "shop": "DeadStock API Shop"},
    )
    assert r_demo.status_code == 200, r_demo.text
    d = r_demo.json()
    assert d["schema_version"] == "dead-stock-1.0"
    assert d["shop"] == "DeadStock API Shop"
    assert d["sku_count"] == 6
    assert d["capital_conservation_verified"] is True
    assert d["dead_and_slow_capital_usd"] > 0
    assert d["monthly_carrying_bleed_usd"] > 0
    assert d["projected_cash_freed_usd"] > 0
    assert len(d["liquidation_candidates"]) >= 2

    # 2) Explicit inventory_items preserving verbatim citations
    inv_items = [
        {
            "sku": "DEAD-01",
            "product": "Last Winter Parka",
            "on_hand": 100,
            "daily_velocity": 0.0,
            "unit_cogs_usd": 20.0,
            "retail_price_usd": 65.0,
            "citation": "[inventory.csv:11]",
        },
        {
            "sku": "FAST-02",
            "product": "Daily Tote",
            "on_hand": 15,
            "daily_velocity": 2.0,
            "unit_cogs_usd": 5.0,
            "retail_price_usd": 28.0,
            "citation": "[inventory.csv:12]",
        },
    ]
    r_items = api_client.post(
        "/api/v1/seller/dead-stock",
        json={
            "inventory_items": inv_items,
            "monthly_carrying_cost_pct": 3.0,
            "holding_horizon_months": 9,
            "markdown_tiers_pct": [0.0, 20.0, 40.0, 55.0],
            "shop": "Custom Inventory Shop",
        },
    )
    assert r_items.status_code == 200, r_items.text
    ri = r_items.json()
    assert ri["shop"] == "Custom Inventory Shop"
    assert ri["capital_conservation_verified"] is True
    assert ri["total_trapped_capital_usd"] == 2075.0
    assert ri["by_classification"]["DEAD_STOCK"]["sku_count"] == 1
    assert ri["by_classification"]["FAST_MOVER"]["sku_count"] == 1
    assert ri["skus"][0]["citation"] == "[inventory.csv:11]"

    # 3) Explicit close dict + safe folder inside /tmp; /etc blocked
    close_data = api_client.post("/api/v1/seller/close", json={"demo": True, "shop": "Close Inv Shop"}).json()
    r_close = api_client.post("/api/v1/seller/dead-stock", json={"close": close_data})
    assert r_close.status_code == 200, r_close.text
    assert r_close.json()["capital_conservation_verified"] is True
    assert r_close.json()["sku_count"] >= 1

    demo_dir = make_seller_demo_folder(tmp_path / "dead_stock_api_shop", seed=42)
    r_folder = api_client.post("/api/v1/seller/dead-stock", json={"folder": str(demo_dir), "demo": False})
    assert r_folder.status_code == 200, r_folder.text
    assert r_folder.json()["capital_conservation_verified"] is True
    assert api_client.post("/api/v1/seller/dead-stock", json={"folder": "/etc", "demo": False}).status_code == 400

    # 4) Markdown and terminal formats
    r_md = api_client.post("/api/v1/seller/dead-stock", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200, r_md.text
    assert r_md.json()["format"] == "markdown"
    assert "## Omni-One Dead-Stock, Carrying-Cost & Liquidation Planner" in r_md.json()["rendered"]

    r_term = api_client.post("/api/v1/seller/dead-stock", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200, r_term.text
    assert r_term.json()["format"] == "terminal"
    assert "OMNI-ONE DEAD-STOCK, CARRYING-COST & LIQUIDATION PLANNER" in r_term.json()["rendered"]

    # 5) Validation errors -> HTTP 400
    assert api_client.post("/api/v1/seller/dead-stock", json={"demo": False}).status_code == 400
    assert api_client.post("/api/v1/seller/dead-stock", json={"inventory_items": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/dead-stock", json={"close": "not-a-dict"}).status_code == 400
    assert api_client.post("/api/v1/seller/dead-stock", json={"demo": True, "monthly_carrying_cost_pct": 40}).status_code == 400
    assert api_client.post("/api/v1/seller/dead-stock", json={"demo": True, "holding_horizon_months": 0}).status_code == 400
    assert api_client.post("/api/v1/seller/dead-stock", json={"demo": True, "shipping_per_unit_usd": -2}).status_code == 400
    assert api_client.post("/api/v1/seller/dead-stock", json={"demo": True, "format": "csv"}).status_code == 400
    assert len(COUNTERS) == 20


def test_sdk_v28_landed_cost_and_dead_stock_local_and_http_parity(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """OmniOneClient compute_landed_costs and analyze_dead_stock achieve exact local + HTTP parity."""
    local_sdk = OmniOneClient.local()
    http_sdk = OmniOneClient("http://testserver")

    def _http_post(path: str, payload: dict) -> dict:
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()

    monkeypatch.setattr(http_sdk, "_post", _http_post)

    # Landed-Cost parity across all allocation bases + overrides + markdown
    for basis in ("value", "weight", "units", "volume"):
        lc_local = local_sdk.compute_landed_costs(
            demo=True,
            seed=42,
            shop="SDK Landed Shop",
            allocation_basis=basis,
            freight_usd=480.0,
            brokerage_usd=160.0,
            target_margin_pct=52.0,
        )
        lc_http = http_sdk.compute_landed_costs(
            demo=True,
            seed=42,
            shop="SDK Landed Shop",
            allocation_basis=basis,
            freight_usd=480.0,
            brokerage_usd=160.0,
            target_margin_pct=52.0,
        )
        assert lc_local == lc_http, f"landed-cost parity mismatch on basis={basis}"
        assert lc_local["apportionment_verified"] is True
        assert lc_local["apportionment_residual_cents"] == 0

    lc_md_local = local_sdk.compute_landed_costs(demo=True, seed=42, format="markdown")
    lc_md_http = http_sdk.compute_landed_costs(demo=True, seed=42, format="markdown")
    assert lc_md_local == lc_md_http
    assert "## Omni-One Landed-Cost & Tariff Margin Shield" in lc_md_local["rendered"]

    # Dead-Stock parity (demo + custom parameters + markdown)
    ds_local = local_sdk.analyze_dead_stock(
        demo=True,
        seed=42,
        shop="SDK DeadStock Shop",
        monthly_carrying_cost_pct=2.5,
        fee_rate_pct=9.0,
        shipping_per_unit_usd=5.0,
        holding_horizon_months=9,
        markdown_tiers_pct=[0.0, 15.0, 30.0, 50.0],
    )
    ds_http = http_sdk.analyze_dead_stock(
        demo=True,
        seed=42,
        shop="SDK DeadStock Shop",
        monthly_carrying_cost_pct=2.5,
        fee_rate_pct=9.0,
        shipping_per_unit_usd=5.0,
        holding_horizon_months=9,
        markdown_tiers_pct=[0.0, 15.0, 30.0, 50.0],
    )
    assert ds_local == ds_http
    assert ds_local["capital_conservation_verified"] is True
    assert ds_local["dead_and_slow_capital_usd"] > 0

    ds_md_local = local_sdk.analyze_dead_stock(demo=True, seed=42, format="markdown")
    ds_md_http = http_sdk.analyze_dead_stock(demo=True, seed=42, format="markdown")
    assert ds_md_local == ds_md_http
    assert "## Omni-One Dead-Stock, Carrying-Cost & Liquidation Planner" in ds_md_local["rendered"]


def test_api_seller_ad_roas_demo_campaigns_close_folder_formats_and_errors(
    api_client: TestClient, tmp_path: Path
):
    """POST /api/v1/seller/ad-roas supports demo, custom campaigns, close/folder margin derivation, formats & 400s."""
    from omni_one.packs.seller_os import make_seller_demo_folder

    # 1) Default demo -> 6 campaigns across all 4 verdicts, budget conservation verified, positive 30d profit lift
    r_demo = api_client.post(
        "/api/v1/seller/ad-roas",
        json={"demo": True, "seed": 42, "shop": "AdRoas API Shop"},
    )
    assert r_demo.status_code == 200, r_demo.text
    d = r_demo.json()
    assert d["schema_version"] == "ad-roas-1.0"
    assert d["shop"] == "AdRoas API Shop"
    assert d["campaign_count"] == 6
    assert d["budget_conservation_verified"] is True
    assert d["reallocation_plan"]["mode"] == "zero_sum_reallocation"
    assert d["projected_30d_profit_lift_usd"] > 0
    assert {c["verdict"] for c in d["campaigns"]} == {
        "SCALE",
        "OPTIMIZE",
        "CAP_BUDGET",
        "PAUSE_IMMEDIATELY",
    }

    # 2) Explicit campaigns + explicit contribution margin & period_days preserving citations
    custom_campaigns = [
        {
            "campaign_id": "SCALE-01",
            "channel": "google",
            "name": "Brand Exact",
            "spend_usd": 200.0,
            "attributed_revenue_usd": 1000.0,
            "orders": 20,
            "clicks": 250,
            "citation": "[google_ads.csv:2]",
        },
        {
            "campaign_id": "BLEED-02",
            "channel": "tiktok_ads",
            "name": "Broad Cold",
            "spend_usd": 300.0,
            "attributed_revenue_usd": 240.0,
            "orders": 6,
            "clicks": 900,
            "citation": "[tiktok_ads.csv:5]",
        },
    ]
    r_custom = api_client.post(
        "/api/v1/seller/ad-roas",
        json={
            "campaigns": custom_campaigns,
            "contribution_margin_pct": 50.0,
            "target_profit_margin_pct": 10.0,
            "period_days": 14,
            "shop": "Custom Ad Shop",
        },
    )
    assert r_custom.status_code == 200, r_custom.text
    rc = r_custom.json()
    assert rc["shop"] == "Custom Ad Shop"
    assert rc["contribution_margin_source"] == "explicit"
    assert rc["contribution_margin_pct"] == 50.0
    assert rc["break_even_roas"] == 2.0
    assert rc["period_days"] == 14
    assert rc["budget_conservation_verified"] is True
    assert rc["campaigns"][0]["citation"] == "[google_ads.csv:2]"
    assert rc["campaigns"][1]["verdict"] == "PAUSE_IMMEDIATELY"

    # 3) Derive contribution margin directly from a Daily Close dict & path-guarded folder
    close_data = api_client.post("/api/v1/seller/close", json={"demo": True, "shop": "Close Margin Shop"}).json()
    r_close = api_client.post("/api/v1/seller/ad-roas", json={"demo": True, "close": close_data})
    assert r_close.status_code == 200, r_close.text
    assert r_close.json()["contribution_margin_source"] == "daily_close"
    assert r_close.json()["contribution_margin_pct"] == 61.71
    assert r_close.json()["budget_conservation_verified"] is True

    demo_dir = make_seller_demo_folder(tmp_path / "ad_roas_api_shop", seed=42)
    r_folder = api_client.post("/api/v1/seller/ad-roas", json={"demo": True, "folder": str(demo_dir)})
    assert r_folder.status_code == 200, r_folder.text
    assert r_folder.json()["contribution_margin_source"] == "daily_close"
    assert api_client.post("/api/v1/seller/ad-roas", json={"demo": True, "folder": "/etc"}).status_code == 400

    # 4) Markdown and terminal formats
    r_md = api_client.post("/api/v1/seller/ad-roas", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200, r_md.text
    assert r_md.json()["format"] == "markdown"
    assert "## Omni-One Ad-Spend POAS & Stop-Loss Reallocator" in r_md.json()["rendered"]

    r_term = api_client.post("/api/v1/seller/ad-roas", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200, r_term.text
    assert r_term.json()["format"] == "terminal"
    assert "OMNI-ONE AD-SPEND POAS & STOP-LOSS REALLOCATOR" in r_term.json()["rendered"]

    # 5) Validation errors -> HTTP 400
    assert api_client.post("/api/v1/seller/ad-roas", json={"demo": False}).status_code == 400
    assert api_client.post("/api/v1/seller/ad-roas", json={"campaigns": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/ad-roas", json={"demo": True, "close": "not-a-dict"}).status_code == 400
    assert api_client.post("/api/v1/seller/ad-roas", json={"demo": True, "contribution_margin_pct": 0}).status_code == 400
    assert api_client.post("/api/v1/seller/ad-roas", json={"demo": True, "period_days": 0}).status_code == 400
    assert api_client.post("/api/v1/seller/ad-roas", json={"demo": True, "format": "csv"}).status_code == 400
    assert len(COUNTERS) == 20


def test_api_seller_cfo_demo_close_verify_html_csp_formats_and_errors(
    api_client: TestClient, tmp_path: Path
):
    """POST /api/v1/seller/cfo orchestrates 10 engines, verifies Merkle root, returns strict-CSP HTML & 400s."""
    from omni_one.packs.cfo_orchestrator import CFO_HTML_CSP, verify_cfo_brief
    from omni_one.packs.seller_os import make_seller_demo_folder

    # 1) Default demo with verify=True & include_html=True
    r_demo = api_client.post(
        "/api/v1/seller/cfo",
        json={
            "demo": True,
            "seed": 42,
            "shop": "CFO API Shop",
            "opening_cash_usd": 900.0,
            "income_tax_rate_pct": 24.0,
            "include_html": True,
            "verify": True,
        },
    )
    assert r_demo.status_code == 200, r_demo.text
    d = r_demo.json()
    assert d["schema_version"] == "cfo-brief-1.0"
    assert d["shop"] == "CFO API Shop"
    assert d["engine_count"] == 10
    assert d["impact_conservation_verified"] is True
    assert len(d["cfo_brief_merkle_root"]) == 64
    assert d["verification"]["verified"] is True
    assert verify_cfo_brief(d)["verified"] is True
    assert "<!DOCTYPE html>" in d["html_brief"]

    # 2) format="html" returns HTMLResponse with strict Content-Security-Policy header
    r_html = api_client.post(
        "/api/v1/seller/cfo",
        json={"demo": True, "shop": "Board Pack Shop", "format": "html"},
    )
    assert r_html.status_code == 200, r_html.text
    assert "text/html" in r_html.headers["content-type"]
    assert r_html.headers.get("content-security-policy") == CFO_HTML_CSP
    assert "Board Pack Shop" in r_html.text
    assert "<svg" in r_html.text
    assert "https://" not in r_html.text and "http://" not in r_html.text

    # 3) Explicit close + proof & path-guarded folder inside /tmp (/etc -> 400)
    close_data = api_client.post(
        "/api/v1/seller/close",
        json={"demo": True, "shop": "Close CFO Shop", "include_full_proof": True},
    ).json()
    r_close = api_client.post(
        "/api/v1/seller/cfo",
        json={
            "close": close_data,
            "proof": close_data["full_proof"],
            "verify": True,
        },
    )
    assert r_close.status_code == 200, r_close.text
    rc = r_close.json()
    assert rc["shop"] == "Close CFO Shop"
    assert rc["engine_count"] == 10
    assert rc["impact_conservation_verified"] is True
    assert rc["verification"]["verified"] is True

    demo_dir = make_seller_demo_folder(tmp_path / "cfo_api_shop", seed=42)
    r_folder = api_client.post(
        "/api/v1/seller/cfo",
        json={"folder": str(demo_dir), "demo": False, "verify": True},
    )
    assert r_folder.status_code == 200, r_folder.text
    assert r_folder.json()["verification"]["verified"] is True
    assert api_client.post("/api/v1/seller/cfo", json={"folder": "/etc", "demo": False}).status_code == 400

    # 4) Markdown and terminal formats
    r_md = api_client.post("/api/v1/seller/cfo", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200, r_md.text
    assert r_md.json()["format"] == "markdown"
    assert "## Omni-One Autonomous CFO Decision Brief" in r_md.json()["rendered"]

    r_term = api_client.post("/api/v1/seller/cfo", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200, r_term.text
    assert r_term.json()["format"] == "terminal"
    assert "OMNI-ONE AUTONOMOUS CFO DECISION BRIEF" in r_term.json()["rendered"]

    # 5) Validation errors -> HTTP 400
    assert api_client.post("/api/v1/seller/cfo", json={"demo": False}).status_code == 400
    assert api_client.post("/api/v1/seller/cfo", json={"close": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/cfo", json={"demo": True, "proof": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/cfo", json={"demo": True, "opening_cash_usd": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/cfo", json={"demo": True, "seed": True}).status_code == 400
    assert api_client.post("/api/v1/seller/cfo", json={"demo": True, "format": "xml"}).status_code == 400
    assert len(COUNTERS) == 20


def test_sdk_v30_ad_roas_and_cfo_brief_local_and_http_parity(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """OmniOneClient analyze_ad_roas and cfo_brief achieve exact local + HTTP parity."""
    local_sdk = OmniOneClient.local()
    http_sdk = OmniOneClient("http://testserver")

    def _http_post(path: str, payload: dict) -> dict:
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()

    def _http_post_text(path: str, payload: dict) -> str:
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.text

    monkeypatch.setattr(http_sdk, "_post", _http_post)
    monkeypatch.setattr(http_sdk, "_post_text", _http_post_text)

    # Ad-ROAS parity (demo + overrides + markdown + terminal)
    ar_local = local_sdk.analyze_ad_roas(
        demo=True,
        seed=42,
        shop="SDK AdRoas Shop",
        contribution_margin_pct=58.0,
        target_profit_margin_pct=12.0,
        period_days=14,
    )
    ar_http = http_sdk.analyze_ad_roas(
        demo=True,
        seed=42,
        shop="SDK AdRoas Shop",
        contribution_margin_pct=58.0,
        target_profit_margin_pct=12.0,
        period_days=14,
    )
    assert ar_local == ar_http
    assert ar_local["budget_conservation_verified"] is True
    assert ar_local["projected_30d_profit_lift_usd"] > 0

    for fmt, marker in (
        ("markdown", "## Omni-One Ad-Spend POAS & Stop-Loss Reallocator"),
        ("terminal", "OMNI-ONE AD-SPEND POAS & STOP-LOSS REALLOCATOR"),
    ):
        r_loc = local_sdk.analyze_ad_roas(demo=True, seed=42, format=fmt)
        r_htt = http_sdk.analyze_ad_roas(demo=True, seed=42, format=fmt)
        assert r_loc == r_htt
        assert marker in r_loc["rendered"]

    # CFO Brief parity (JSON + verify=True + include_html + HTML text + markdown + terminal)
    cfo_local = local_sdk.cfo_brief(
        demo=True,
        seed=42,
        shop="SDK CFO Shop",
        opening_cash_usd=1050.0,
        income_tax_rate_pct=22.0,
        verify=True,
    )
    cfo_http = http_sdk.cfo_brief(
        demo=True,
        seed=42,
        shop="SDK CFO Shop",
        opening_cash_usd=1050.0,
        income_tax_rate_pct=22.0,
        verify=True,
    )
    assert isinstance(cfo_local, dict) and isinstance(cfo_http, dict)
    assert cfo_local == cfo_http
    assert cfo_local["engine_count"] == 10
    assert cfo_local["impact_conservation_verified"] is True
    assert cfo_local["verification"]["verified"] is True

    html_local = local_sdk.cfo_brief(demo=True, seed=42, shop="SDK CFO Shop", format="html")
    html_http = http_sdk.cfo_brief(demo=True, seed=42, shop="SDK CFO Shop", format="html")
    assert isinstance(html_local, str) and isinstance(html_http, str)
    assert html_local == html_http
    assert "<!DOCTYPE html>" in html_local
    assert "SDK CFO Shop" in html_local

    md_local = local_sdk.cfo_brief(demo=True, seed=42, format="markdown")
    md_http = http_sdk.cfo_brief(demo=True, seed=42, format="markdown")
    assert isinstance(md_local, dict) and isinstance(md_http, dict)
    assert md_local == md_http
    assert "## Omni-One Autonomous CFO Decision Brief" in md_local["rendered"]


def test_api_seller_subscriptions_demo_records_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/subscriptions supports demo, custom records, gross_margin/period overrides, formats & 400 errors."""
    # 1) Default demo -> 15 accounts, exact MRR conservation, 3 dunning accounts
    r_demo = api_client.post(
        "/api/v1/seller/subscriptions",
        json={
            "demo": True,
            "seed": 42,
            "gross_margin_pct": 65.0,
            "period_label": "2026-11",
            "shop": "Subs API Shop",
        },
    )
    assert r_demo.status_code == 200, r_demo.text
    d = r_demo.json()
    assert d["schema_version"] == "subscriptions-1.0"
    assert d["shop"] == "Subs API Shop"
    assert d["period_label"] == "2026-11"
    assert d["status"] == "HYPERGROWTH"
    assert d["record_count"] == 15
    assert d["starting_mrr_usd"] == 858.0
    assert d["ending_mrr_usd"] == 1066.0
    assert d["arr_usd"] == 12792.0
    assert d["mrr_conservation_verified"] is True
    assert d["grr_pct"] <= d["nrr_pct"]
    assert len(d["dunning_recovery_queue"]) == 3
    assert d["dunning_at_risk_mrr_usd"] == 237.0

    # 2) Explicit custom records with gross_margin_pct & period_label override
    custom_records = [
        {
            "subscriber_id": "S-1",
            "plan": "Pro ($100/mo)",
            "status": "EXPANDED",
            "prev_mrr_usd": 50.0,
            "curr_mrr_usd": 100.0,
            "citation": "[subs.csv:2]",
        },
        {
            "subscriber_id": "S-2",
            "plan": "Starter ($50/mo)",
            "status": "DUNNING",
            "prev_mrr_usd": 50.0,
            "curr_mrr_usd": 50.0,
            "failed_payment_attempts": 3,
            "days_past_due": 12,
            "citation": "[subs.csv:3]",
        },
    ]
    r_custom = api_client.post(
        "/api/v1/seller/subscriptions",
        json={
            "records": custom_records,
            "gross_margin_pct": 70.0,
            "period_label": "2026-12",
            "shop": "Custom Subs Shop",
        },
    )
    assert r_custom.status_code == 200, r_custom.text
    rc = r_custom.json()
    assert rc["shop"] == "Custom Subs Shop"
    assert rc["period_label"] == "2026-12"
    assert rc["gross_margin_pct"] == 70.0
    assert rc["starting_mrr_usd"] == 100.0
    assert rc["ending_mrr_usd"] == 150.0
    assert rc["mrr_conservation_verified"] is True
    assert rc["dunning_recovery_queue"][0]["citation"] == "[subs.csv:3]"

    # 3) Markdown and terminal formats
    r_md = api_client.post("/api/v1/seller/subscriptions", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200, r_md.text
    assert r_md.json()["format"] == "markdown"
    assert "## Omni-One Subscription & Recurring Revenue Engine" in r_md.json()["rendered"]

    r_term = api_client.post("/api/v1/seller/subscriptions", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200, r_term.text
    assert r_term.json()["format"] == "terminal"
    assert "OMNI-ONE SUBSCRIPTION & RECURRING REVENUE ENGINE" in r_term.json()["rendered"]

    # 4) Validation errors -> HTTP 400
    assert api_client.post("/api/v1/seller/subscriptions", json={"demo": False}).status_code == 400
    assert api_client.post("/api/v1/seller/subscriptions", json={"records": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/subscriptions", json={"records": [123]}).status_code == 400
    assert api_client.post("/api/v1/seller/subscriptions", json={"demo": True, "gross_margin_pct": 0}).status_code == 400
    assert api_client.post("/api/v1/seller/subscriptions", json={"demo": True, "gross_margin_pct": 120}).status_code == 400
    assert api_client.post("/api/v1/seller/subscriptions", json={"demo": True, "seed": True}).status_code == 400
    assert api_client.post("/api/v1/seller/subscriptions", json={"demo": True, "format": "csv"}).status_code == 400
    assert len(COUNTERS) == 20


def test_api_seller_nexus_demo_orders_registered_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/nexus supports demo, custom orders, registered_states, approaching_pct, formats & 400 errors."""
    # 1) Default demo -> 51 jurisdictions, FL/GA triggered, WA/PA approaching, OR exempt
    r_demo = api_client.post(
        "/api/v1/seller/nexus",
        json={"demo": True, "seed": 42, "shop": "Nexus API Shop"},
    )
    assert r_demo.status_code == 200, r_demo.text
    d = r_demo.json()
    assert d["schema_version"] == "nexus-1.0"
    assert d["shop"] == "Nexus API Shop"
    assert d["jurisdiction_count"] == 51
    assert d["active_state_count"] == 9
    assert d["overall_status"] == "ACTION_REQUIRED"
    assert d["triggered_states"] == ["FL", "GA"]
    assert d["approaching_states"] == ["WA", "PA"]
    assert d["exempt_states"] == ["OR"]
    assert d["sales_conservation_verified"] is True
    assert d["total_estimated_exposure_usd"] > 0

    # 2) Registered states suppress exposure for FL/GA and mark NY registered
    r_reg = api_client.post(
        "/api/v1/seller/nexus",
        json={
            "demo": True,
            "registered_states": ["FL", "GA", "NY"],
            "approaching_pct": 85.0,
            "shop": "Registered Nexus Shop",
        },
    )
    assert r_reg.status_code == 200, r_reg.text
    rr = r_reg.json()
    assert rr["triggered_states"] == []
    assert rr["total_estimated_exposure_usd"] == 0.0
    assert set(rr["registered_states"]) == {"FL", "GA", "NY"}
    assert rr["approaching_states"] == ["WA"]
    assert rr["overall_status"] == "APPROACHING_THRESHOLD"

    # 3) Explicit custom orders (NY SALES_AND_TXNS + OR NOMAD)
    custom_orders = [
        {"order_id": "NY-1", "state": "NY", "gross_sales_usd": 520000.0, "order_count": 120, "citation": "[orders.csv:2]"},
        {"order_id": "OR-1", "state": "OR", "gross_sales_usd": 150000.0, "order_count": 300, "citation": "[orders.csv:3]"},
    ]
    r_custom = api_client.post(
        "/api/v1/seller/nexus",
        json={"orders": custom_orders, "shop": "Custom Nexus Shop"},
    )
    assert r_custom.status_code == 200, r_custom.text
    rc = r_custom.json()
    assert rc["sales_conservation_verified"] is True
    assert rc["triggered_states"] == ["NY"]
    assert rc["exempt_states"] == ["OR"]
    assert rc["registration_queue"][0]["citation"] == "[nexus:NY]"

    # 4) Markdown and terminal formats
    r_md = api_client.post("/api/v1/seller/nexus", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200, r_md.text
    assert r_md.json()["format"] == "markdown"
    assert "## Omni-One US 50-State (+DC) Economic Nexus Monitor" in r_md.json()["rendered"]

    r_term = api_client.post("/api/v1/seller/nexus", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200, r_term.text
    assert r_term.json()["format"] == "terminal"
    assert "OMNI-ONE US 50-STATE (+DC) ECONOMIC NEXUS MONITOR" in r_term.json()["rendered"]

    # 5) Validation errors -> HTTP 400
    assert api_client.post("/api/v1/seller/nexus", json={"demo": False}).status_code == 400
    assert api_client.post("/api/v1/seller/nexus", json={"orders": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/nexus", json={"orders": [123]}).status_code == 400
    assert api_client.post("/api/v1/seller/nexus", json={"demo": True, "approaching_pct": 0}).status_code == 400
    assert api_client.post("/api/v1/seller/nexus", json={"demo": True, "approaching_pct": 100}).status_code == 400
    assert api_client.post("/api/v1/seller/nexus", json={"demo": True, "registered_states": "NY"}).status_code == 400
    assert api_client.post("/api/v1/seller/nexus", json={"demo": True, "seed": True}).status_code == 400
    assert api_client.post("/api/v1/seller/nexus", json={"demo": True, "format": "csv"}).status_code == 400
    assert len(COUNTERS) == 20


def test_sdk_v31_subscriptions_and_nexus_local_and_http_parity(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """OmniOneClient analyze_subscriptions and audit_nexus achieve exact local + HTTP parity."""
    local_sdk = OmniOneClient.local()
    http_sdk = OmniOneClient("http://testserver")

    def _http_post(path: str, payload: dict) -> dict:
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()

    monkeypatch.setattr(http_sdk, "_post", _http_post)

    # Subscriptions parity (demo + overrides + markdown + terminal)
    sub_local = local_sdk.analyze_subscriptions(
        demo=True,
        seed=42,
        gross_margin_pct=70.0,
        period_label="2026-12",
        shop="SDK Subs Shop",
    )
    sub_http = http_sdk.analyze_subscriptions(
        demo=True,
        seed=42,
        gross_margin_pct=70.0,
        period_label="2026-12",
        shop="SDK Subs Shop",
    )
    assert sub_local == sub_http
    assert sub_local["mrr_conservation_verified"] is True
    assert sub_local["ending_mrr_usd"] == 1066.0

    for fmt, marker in (
        ("markdown", "## Omni-One Subscription & Recurring Revenue Engine"),
        ("terminal", "OMNI-ONE SUBSCRIPTION & RECURRING REVENUE ENGINE"),
    ):
        s_loc = local_sdk.analyze_subscriptions(demo=True, seed=42, format=fmt)
        s_htt = http_sdk.analyze_subscriptions(demo=True, seed=42, format=fmt)
        assert s_loc == s_htt
        assert marker in s_loc["rendered"]

    # Nexus parity (demo + registered_states + approaching_pct + markdown + terminal)
    nx_local = local_sdk.audit_nexus(
        demo=True,
        seed=42,
        registered_states=["NY", "CA"],
        approaching_pct=75.0,
        shop="SDK Nexus Shop",
    )
    nx_http = http_sdk.audit_nexus(
        demo=True,
        seed=42,
        registered_states=["NY", "CA"],
        approaching_pct=75.0,
        shop="SDK Nexus Shop",
    )
    assert nx_local == nx_http
    assert nx_local["jurisdiction_count"] == 51
    assert nx_local["sales_conservation_verified"] is True
    assert set(nx_local["registered_states"]) == {"CA", "NY"}

    for fmt, marker in (
        ("markdown", "## Omni-One US 50-State (+DC) Economic Nexus Monitor"),
        ("terminal", "OMNI-ONE US 50-STATE (+DC) ECONOMIC NEXUS MONITOR"),
    ):
        n_loc = local_sdk.audit_nexus(demo=True, seed=42, format=fmt)
        n_htt = http_sdk.audit_nexus(demo=True, seed=42, format=fmt)
        assert n_loc == n_htt
        assert marker in n_loc["rendered"]


def test_api_seller_payouts_demo_custom_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/payouts supports demo, custom batches+deposits, formats & 400 validation."""
    # 1) Default demo -> 5 batches, 5 deposits, 0c conservation, balanced clearing journal
    r_demo = api_client.post(
        "/api/v1/seller/payouts",
        json={"demo": True, "seed": 42, "shop": "Payouts API Shop"},
    )
    assert r_demo.status_code == 200, r_demo.text
    d = r_demo.json()
    assert d["schema_version"] == "payouts-1.0"
    assert d["shop"] == "Payouts API Shop"
    assert d["status"] == "DISCREPANCY_FOUND"
    assert d["batch_count"] == 5
    assert d["deposit_count"] == 5
    assert d["matched_count"] == 3
    assert d["short_paid_count"] == 1
    assert d["in_transit_count"] == 1
    assert d["unmatched_deposit_count"] == 1
    assert d["total_expected_payout_usd"] == 19595.56
    assert d["total_bank_deposited_usd"] == 16551.91
    assert d["net_variance_usd"] == -3043.65
    assert d["reconciliation_conservation_verified"] is True
    assert d["clearing_journal_balanced"] is True
    assert d["clearing_journal"]["debits_cents"] == d["clearing_journal"]["credits_cents"]

    # 2) Custom batches + bank_deposits -> exact RECONCILED
    r_custom = api_client.post(
        "/api/v1/seller/payouts",
        json={
            "batches": [
                {
                    "payout_id": "PAY-101",
                    "processor": "stripe",
                    "settlement_date": "2026-11-24",
                    "order_count": 12,
                    "gross_sales_usd": 1000.00,
                    "refunds_usd": 50.00,
                    "processor_fees_usd": 32.00,
                    "citation": "[payouts.csv:2]",
                },
            ],
            "bank_deposits": [
                {
                    "deposit_id": "DEP-101",
                    "payout_id": "PAY-101",
                    "processor": "stripe",
                    "deposit_date": "2026-11-25",
                    "amount_usd": 918.00,
                    "citation": "[bank.csv:2]",
                },
            ],
            "shop": "Custom Payouts Shop",
        },
    )
    assert r_custom.status_code == 200, r_custom.text
    rc = r_custom.json()
    assert rc["shop"] == "Custom Payouts Shop"
    assert rc["status"] == "RECONCILED"
    assert rc["net_variance_cents"] == 0
    assert rc["reconciliation_conservation_verified"] is True
    assert rc["clearing_journal_balanced"] is True
    assert rc["batches"][0]["citation"] == "[payouts.csv:2]"

    # 3) Markdown & terminal formats
    r_md = api_client.post("/api/v1/seller/payouts", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200, r_md.text
    assert r_md.json()["format"] == "markdown"
    assert "## Omni-One Multi-Processor Payout & Bank Settlement Reconciler" in r_md.json()["rendered"]

    r_term = api_client.post("/api/v1/seller/payouts", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200, r_term.text
    assert r_term.json()["format"] == "terminal"
    assert "OMNI-ONE MULTI-PROCESSOR PAYOUT & BANK SETTLEMENT RECONCILER" in r_term.json()["rendered"]

    # 4) Validation errors -> HTTP 400
    assert api_client.post("/api/v1/seller/payouts", json={"demo": False}).status_code == 400
    assert api_client.post("/api/v1/seller/payouts", json={"batches": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/payouts", json={"batches": [123]}).status_code == 400
    assert api_client.post("/api/v1/seller/payouts", json={"bank_deposits": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/payouts", json={"batches": [{"gross_sales_usd": -10}]}).status_code == 400
    assert api_client.post("/api/v1/seller/payouts", json={"demo": True, "seed": True}).status_code == 400
    assert api_client.post("/api/v1/seller/payouts", json={"demo": True, "format": "xml"}).status_code == 400
    assert len(COUNTERS) == 20


def test_api_seller_chargebacks_demo_custom_pii_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/chargebacks supports demo, custom events, dispute_fee_usd/salt, zero-PII, formats & 400 errors."""
    # 1) Default demo -> Visa VAMP & Mastercard ECP breach, PII redacted, exact loss conservation
    r_demo = api_client.post(
        "/api/v1/seller/chargebacks",
        json={"demo": True, "seed": 42, "shop": "Chargebacks API Shop"},
    )
    assert r_demo.status_code == 200, r_demo.text
    d = r_demo.json()
    assert d["schema_version"] == "chargeback-1.0"
    assert d["shop"] == "Chargebacks API Shop"
    assert d["overall_status"] == "NETWORK_BREACH"
    assert d["visa_vamp_status"] == "BREACH"
    assert d["mastercard_ecp_status"] == "BREACH"
    assert d["total_orders"] == 350
    assert d["chargeback_count"] == 4
    assert d["dispute_rate_bps"] == 114
    assert d["loss_conservation_verified"] is True
    assert d["pii_redacted"] is True
    assert d["flagged_customer_count"] == 1
    assert d["defect_alert_sku_count"] == 1
    assert len(d["representment_queue"]) == 3
    assert "serial.buyer@example.com" not in r_demo.text

    # 2) Custom events with custom dispute_fee_usd & salt (zero PII leakage)
    r_custom = api_client.post(
        "/api/v1/seller/chargebacks",
        json={
            "events": [
                {"event_id": "O-1", "event_type": "ORDER", "order_count": 200, "amount_usd": 10000.0, "sku": "SKU-A"},
                {
                    "event_id": "CB-1",
                    "event_type": "CHARGEBACK",
                    "amount_usd": 120.0,
                    "sku": "SKU-A",
                    "customer_email": "secret.customer@private.test",
                    "reason_code": "fraudulent",
                    "dispute_status": "OPEN",
                    "has_avs_match": True,
                    "has_delivery_proof": True,
                    "citation": "[disputes.csv:2]",
                },
            ],
            "dispute_fee_usd": 25.0,
            "salt": "custom-api-salt",
            "shop": "Custom Shield Shop",
        },
    )
    assert r_custom.status_code == 200, r_custom.text
    rc = r_custom.json()
    assert rc["shop"] == "Custom Shield Shop"
    assert rc["visa_vamp_status"] == "COMPLIANT"
    assert rc["mastercard_ecp_status"] == "COMPLIANT"
    assert rc["dispute_fee_usd"] == 25.0
    assert rc["recoverable_open_usd"] == 145.0
    assert rc["loss_conservation_verified"] is True
    assert rc["pii_redacted"] is True
    assert rc["representment_queue"][0]["citation"] == "[disputes.csv:2]"
    assert rc["representment_queue"][0]["customer_hash"].startswith("cust_")
    assert "secret.customer@private.test" not in r_custom.text

    # 3) Markdown & terminal formats
    r_md = api_client.post("/api/v1/seller/chargebacks", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200, r_md.text
    assert r_md.json()["format"] == "markdown"
    assert "## Omni-One Chargeback VAMP/ECP & Return-Fraud Defense Shield" in r_md.json()["rendered"]
    assert "serial.buyer@example.com" not in r_md.json()["rendered"]

    r_term = api_client.post("/api/v1/seller/chargebacks", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200, r_term.text
    assert r_term.json()["format"] == "terminal"
    assert "OMNI-ONE CHARGEBACK VAMP/ECP & RETURN-FRAUD SHIELD" in r_term.json()["rendered"]
    assert "serial.buyer@example.com" not in r_term.json()["rendered"]

    # 4) Validation errors -> HTTP 400
    assert api_client.post("/api/v1/seller/chargebacks", json={"demo": False}).status_code == 400
    assert api_client.post("/api/v1/seller/chargebacks", json={"events": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/chargebacks", json={"events": [123]}).status_code == 400
    assert api_client.post("/api/v1/seller/chargebacks", json={"demo": True, "dispute_fee_usd": -5}).status_code == 400
    assert api_client.post("/api/v1/seller/chargebacks", json={"demo": True, "salt": 123}).status_code == 400
    assert api_client.post("/api/v1/seller/chargebacks", json={"demo": True, "seed": True}).status_code == 400
    assert api_client.post("/api/v1/seller/chargebacks", json={"demo": True, "format": "csv"}).status_code == 400
    assert len(COUNTERS) == 20


def test_sdk_v32_payouts_and_chargebacks_local_and_http_parity(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """OmniOneClient reconcile_payouts and audit_chargebacks achieve exact local + HTTP parity."""
    local_sdk = OmniOneClient.local()
    http_sdk = OmniOneClient("http://testserver")

    def _http_post(path: str, payload: dict) -> dict:
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()

    monkeypatch.setattr(http_sdk, "_post", _http_post)

    # Payouts parity (demo + custom + markdown + terminal)
    po_local = local_sdk.reconcile_payouts(demo=True, seed=42, shop="SDK Payouts Shop")
    po_http = http_sdk.reconcile_payouts(demo=True, seed=42, shop="SDK Payouts Shop")
    assert po_local == po_http
    assert po_local["reconciliation_conservation_verified"] is True
    assert po_local["clearing_journal_balanced"] is True
    assert po_local["batch_count"] == 5

    custom_batches = [
        {"payout_id": "P-1", "processor": "stripe", "gross_sales_usd": 500.0, "processor_fees_usd": 15.0}
    ]
    custom_deposits = [
        {"deposit_id": "D-1", "payout_id": "P-1", "processor": "stripe", "amount_usd": 485.0}
    ]
    assert local_sdk.reconcile_payouts(
        batches=custom_batches, bank_deposits=custom_deposits, demo=False, shop="Custom SDK"
    ) == http_sdk.reconcile_payouts(
        batches=custom_batches, bank_deposits=custom_deposits, demo=False, shop="Custom SDK"
    )

    for fmt, marker in (
        ("markdown", "## Omni-One Multi-Processor Payout & Bank Settlement Reconciler"),
        ("terminal", "OMNI-ONE MULTI-PROCESSOR PAYOUT & BANK SETTLEMENT RECONCILER"),
    ):
        p_loc = local_sdk.reconcile_payouts(demo=True, seed=42, format=fmt)
        p_htt = http_sdk.reconcile_payouts(demo=True, seed=42, format=fmt)
        assert p_loc == p_htt
        assert marker in p_loc["rendered"]

    # Chargebacks parity (demo + overrides + markdown + terminal)
    cb_local = local_sdk.audit_chargebacks(
        demo=True,
        seed=42,
        dispute_fee_usd=20.0,
        salt="sdk-parity-salt",
        shop="SDK Chargebacks Shop",
    )
    cb_http = http_sdk.audit_chargebacks(
        demo=True,
        seed=42,
        dispute_fee_usd=20.0,
        salt="sdk-parity-salt",
        shop="SDK Chargebacks Shop",
    )
    assert cb_local == cb_http
    assert cb_local["loss_conservation_verified"] is True
    assert cb_local["pii_redacted"] is True
    assert cb_local["dispute_fee_usd"] == 20.0
    assert cb_local["visa_vamp_status"] == "BREACH"

    for fmt, marker in (
        ("markdown", "## Omni-One Chargeback VAMP/ECP & Return-Fraud Defense Shield"),
        ("terminal", "OMNI-ONE CHARGEBACK VAMP/ECP & RETURN-FRAUD SHIELD"),
    ):
        c_loc = local_sdk.audit_chargebacks(demo=True, seed=42, format=fmt)
        c_htt = http_sdk.audit_chargebacks(demo=True, seed=42, format=fmt)
        assert c_loc == c_htt
        assert marker in c_loc["rendered"]


def test_api_seller_statements_demo_custom_html_csp_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/statements supports demo, custom period_data, strict-CSP HTML lender pack, formats & 400 errors."""
    # 1) Demo JSON
    r_demo = api_client.post(
        "/api/v1/seller/statements",
        json={"demo": True, "seed": 42, "shop": "API Statements Shop"},
    )
    assert r_demo.status_code == 200, r_demo.text
    st = r_demo.json()
    assert st["schema_version"] == "statements-1.0"
    assert st["shop"] == "API Statements Shop"
    assert st["period_label"] == "2026-Q3"
    assert st["as_of_date"] == "2026-09-30"
    assert st["balance_sheet_balanced"] is True
    assert st["retained_earnings_reconciled"] is True
    assert st["cash_flow_reconciled"] is True
    assert st["three_statement_tied_out"] is True
    assert st["income_statement"]["net_revenue_usd"] == 460750.0
    assert st["income_statement"]["net_income_usd"] == 56627.6
    assert st["balance_sheet"]["total_assets_usd"] == 467360.0
    assert st["cash_flow_statement"]["ending_cash_usd"] == 168360.0
    assert "html_report" not in st

    # 2) format="html" -> strict-CSP HTMLResponse matching POST /api/v1/seller/cfo
    r_html = api_client.post(
        "/api/v1/seller/statements",
        json={"demo": True, "seed": 42, "shop": "Lender Pack Brand", "format": "html"},
    )
    assert r_html.status_code == 200, r_html.text[:300]
    assert "text/html" in r_html.headers.get("content-type", "")
    assert (
        r_html.headers.get("content-security-policy")
        == "default-src 'none'; style-src 'unsafe-inline'; img-src data:;"
    )
    assert "<!DOCTYPE html>" in r_html.text
    assert "Lender Pack Brand" in r_html.text
    assert "<script" not in r_html.text.lower()
    assert "https://" not in r_html.text

    # 3) include_html=True attaches html_report in JSON
    r_inc = api_client.post(
        "/api/v1/seller/statements",
        json={"demo": True, "seed": 42, "include_html": True},
    )
    assert r_inc.status_code == 200, r_inc.text
    assert "<!DOCTYPE html>" in r_inc.json()["html_report"]

    # 4) Custom balanced period_data (preserving custom period_data["shop"])
    custom_period = {
        "shop": "Custom GAAP Co",
        "period_label": "2026-Q4",
        "as_of_date": "2026-12-31",
        "opening_balance_sheet": {
            "cash_usd": 50000.0,
            "inventory_usd": 20000.0,
            "accounts_payable_usd": 10000.0,
            "contributed_capital_usd": 40000.0,
            "retained_earnings_usd": 20000.0,
        },
        "income_activity": {
            "gross_revenue_usd": 100000.0,
            "cogs_usd": 40000.0,
            "payroll_and_ops_usd": 20000.0,
            "income_tax_rate_pct": 25.0,
        },
        "working_capital_ending": {
            "inventory_usd": 22000.0,
            "accounts_payable_usd": 12000.0,
            "tax_payable_usd": 5000.0,
        },
        "capital_and_financing": {
            "owner_draws_usd": 5000.0,
        },
    }
    r_custom = api_client.post(
        "/api/v1/seller/statements",
        json={"period_data": custom_period},
    )
    assert r_custom.status_code == 200, r_custom.text
    rc = r_custom.json()
    assert rc["shop"] == "Custom GAAP Co"
    assert rc["period_label"] == "2026-Q4"
    assert rc["income_statement"]["net_income_usd"] == 30000.0
    assert rc["three_statement_tied_out"] is True

    # 5) Markdown & terminal formats
    r_md = api_client.post("/api/v1/seller/statements", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200
    assert r_md.json()["format"] == "markdown"
    assert "## Omni-One GAAP 3-Statement Financial Package" in r_md.json()["rendered"]

    r_term = api_client.post("/api/v1/seller/statements", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200
    assert r_term.json()["format"] == "terminal"
    assert "OMNI-ONE GAAP 3-STATEMENT FINANCIAL PACKAGE" in r_term.json()["rendered"]

    # 6) Validation errors -> HTTP 400 (including unbalanced opening balance sheet)
    unbalanced_period = {
        "opening_balance_sheet": {
            "cash_usd": 50000.0,
            "contributed_capital_usd": 40000.0,
        },
        "income_activity": {"gross_revenue_usd": 1000.0},
    }
    r_unbal = api_client.post("/api/v1/seller/statements", json={"period_data": unbalanced_period})
    assert r_unbal.status_code == 400
    assert "unbalanced" in r_unbal.json()["detail"].lower()
    assert api_client.post("/api/v1/seller/statements", json={"demo": False}).status_code == 400
    assert api_client.post("/api/v1/seller/statements", json={"period_data": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/statements", json={"demo": True, "seed": True}).status_code == 400
    assert api_client.post("/api/v1/seller/statements", json={"demo": True, "format": "xml"}).status_code == 400
    assert len(COUNTERS) == 20


def test_api_seller_rebalance_demo_custom_params_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/rebalance supports demo, custom nodes+lanes / network_data, tuning params, formats & 400 errors."""
    # 1) Demo JSON
    r_demo = api_client.post(
        "/api/v1/seller/rebalance",
        json={"demo": True, "seed": 42, "shop": "API Rebalance Shop"},
    )
    assert r_demo.status_code == 200, r_demo.text
    rb = r_demo.json()
    assert rb["schema_version"] == "rebalance-1.0"
    assert rb["shop"] == "API Rebalance Shop"
    assert rb["node_count"] == 4
    assert rb["sku_count"] == 4
    assert rb["transfer_count"] == 5
    assert rb["total_units_transferred"] == 1350
    assert rb["after_critical_stockout_count"] == 0
    assert rb["unit_conservation_verified"] is True
    assert rb["financial_conservation_verified"] is True
    assert rb["status"] == "REBALANCE_RECOMMENDED"

    # 2) Explicit nodes + lanes + custom tuning parameters
    r_custom = api_client.post(
        "/api/v1/seller/rebalance",
        json={
            "nodes": [
                {
                    "node_id": "WH-WEST",
                    "sku": "SKU-A",
                    "on_hand": 500,
                    "daily_demand": 5.0,
                    "daily_std_dev": 1.0,
                    "lead_time_days": 7,
                    "unit_price_usd": 40.0,
                    "unit_cost_usd": 12.0,
                    "citation": "[inv:1]",
                },
                {
                    "node_id": "WH-EAST",
                    "sku": "SKU-A",
                    "on_hand": 10,
                    "daily_demand": 10.0,
                    "daily_std_dev": 2.0,
                    "lead_time_days": 7,
                    "unit_price_usd": 40.0,
                    "unit_cost_usd": 12.0,
                    "citation": "[inv:2]",
                },
            ],
            "lanes": [
                {
                    "from_node": "WH-WEST",
                    "to_node": "WH-EAST",
                    "unit_transfer_cost_usd": 1.50,
                    "transit_days": 3,
                }
            ],
            "service_level": 0.99,
            "target_cover_days": 25,
            "min_donor_cover_days": 30,
            "default_lane_cost_usd": 3.0,
            "shop": "Custom Network Shop",
        },
    )
    assert r_custom.status_code == 200, r_custom.text
    rc = r_custom.json()
    assert rc["shop"] == "Custom Network Shop"
    assert rc["service_level"] == 0.99
    assert rc["z_score"] == 2.33
    assert rc["target_cover_days"] == 25
    assert rc["min_donor_cover_days"] == 30
    assert rc["unit_conservation_verified"] is True
    assert rc["financial_conservation_verified"] is True
    assert rc["transfer_count"] == 1
    assert rc["transfer_orders"][0]["from_node"] == "WH-WEST"
    assert rc["transfer_orders"][0]["to_node"] == "WH-EAST"

    # 3) Markdown & terminal formats
    r_md = api_client.post("/api/v1/seller/rebalance", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200
    assert r_md.json()["format"] == "markdown"
    assert "## Omni-One Multi-Warehouse Inventory Rebalancer" in r_md.json()["rendered"]

    r_term = api_client.post("/api/v1/seller/rebalance", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200
    assert r_term.json()["format"] == "terminal"
    assert "OMNI-ONE MULTI-WAREHOUSE INVENTORY REBALANCER" in r_term.json()["rendered"]

    # 4) Validation errors -> HTTP 400
    assert api_client.post("/api/v1/seller/rebalance", json={"demo": False}).status_code == 400
    assert api_client.post("/api/v1/seller/rebalance", json={"nodes": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/rebalance", json={"nodes": [123]}).status_code == 400
    assert api_client.post("/api/v1/seller/rebalance", json={"lanes": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/rebalance", json={"demo": True, "service_level": 1.2}).status_code == 400
    assert api_client.post(
        "/api/v1/seller/rebalance",
        json={"demo": True, "target_cover_days": 40, "min_donor_cover_days": 30},
    ).status_code == 400
    assert api_client.post("/api/v1/seller/rebalance", json={"demo": True, "seed": True}).status_code == 400
    assert api_client.post("/api/v1/seller/rebalance", json={"demo": True, "format": "csv"}).status_code == 400
    assert len(COUNTERS) == 20


def test_sdk_v33_statements_and_rebalance_local_and_http_parity(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """OmniOneClient build_financial_statements and plan_warehouse_rebalance achieve exact local + HTTP parity."""
    local_sdk = OmniOneClient.local()
    http_sdk = OmniOneClient("http://testserver")

    def _http_post(path: str, payload: dict) -> dict:
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()

    def _http_post_text(path: str, payload: dict) -> str:
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.text

    monkeypatch.setattr(http_sdk, "_post", _http_post)
    monkeypatch.setattr(http_sdk, "_post_text", _http_post_text)

    # Statements parity (demo JSON, include_html, format="html", markdown, terminal, custom period_data)
    st_local = local_sdk.build_financial_statements(demo=True, seed=42, shop="SDK Statements Shop")
    st_http = http_sdk.build_financial_statements(demo=True, seed=42, shop="SDK Statements Shop")
    assert st_local == st_http
    assert isinstance(st_local, dict)
    assert st_local["three_statement_tied_out"] is True
    assert st_local["income_statement"]["net_income_usd"] == 56627.6

    st_inc_local = local_sdk.build_financial_statements(demo=True, seed=42, include_html=True)
    st_inc_http = http_sdk.build_financial_statements(demo=True, seed=42, include_html=True)
    assert st_inc_local == st_inc_http
    assert isinstance(st_inc_local, dict) and "<!DOCTYPE html>" in st_inc_local["html_report"]

    html_local = local_sdk.build_financial_statements(demo=True, seed=42, format="html")
    html_http = http_sdk.build_financial_statements(demo=True, seed=42, format="html")
    assert isinstance(html_local, str) and html_local == html_http
    assert "default-src 'none'" in html_local

    custom_period = {
        "shop": "Custom SDK GAAP",
        "period_label": "2026-Q4",
        "as_of_date": "2026-12-31",
        "opening_balance_sheet": {
            "cash_usd": 25000.0,
            "contributed_capital_usd": 25000.0,
        },
        "income_activity": {
            "gross_revenue_usd": 10000.0,
            "cogs_usd": 4000.0,
            "income_tax_rate_pct": 20.0,
        },
    }
    assert local_sdk.build_financial_statements(
        period_data=custom_period, demo=False
    ) == http_sdk.build_financial_statements(period_data=custom_period, demo=False)

    for fmt, marker in (
        ("markdown", "## Omni-One GAAP 3-Statement Financial Package"),
        ("terminal", "OMNI-ONE GAAP 3-STATEMENT FINANCIAL PACKAGE"),
    ):
        s_loc = local_sdk.build_financial_statements(demo=True, seed=42, format=fmt)
        s_htt = http_sdk.build_financial_statements(demo=True, seed=42, format=fmt)
        assert s_loc == s_htt
        assert isinstance(s_loc, dict) and marker in s_loc["rendered"]

    # Rebalance parity (demo + tuning params + custom nodes/lanes + markdown + terminal)
    rb_local = local_sdk.plan_warehouse_rebalance(
        demo=True,
        seed=42,
        service_level=0.98,
        target_cover_days=28,
        min_donor_cover_days=35,
        default_lane_cost_usd=2.25,
        shop="SDK Rebalance Shop",
    )
    rb_http = http_sdk.plan_warehouse_rebalance(
        demo=True,
        seed=42,
        service_level=0.98,
        target_cover_days=28,
        min_donor_cover_days=35,
        default_lane_cost_usd=2.25,
        shop="SDK Rebalance Shop",
    )
    assert rb_local == rb_http
    assert rb_local["unit_conservation_verified"] is True
    assert rb_local["financial_conservation_verified"] is True
    assert rb_local["z_score"] == 2.05

    custom_nodes = [
        {
            "node_id": "N1",
            "sku": "SKU-1",
            "on_hand": 400,
            "daily_demand": 4.0,
            "daily_std_dev": 1.0,
            "lead_time_days": 5,
            "unit_price_usd": 30.0,
            "unit_cost_usd": 10.0,
        },
        {
            "node_id": "N2",
            "sku": "SKU-1",
            "on_hand": 10,
            "daily_demand": 8.0,
            "daily_std_dev": 2.0,
            "lead_time_days": 5,
            "unit_price_usd": 30.0,
            "unit_cost_usd": 10.0,
        },
    ]
    custom_lanes = [{"from_node": "N1", "to_node": "N2", "unit_transfer_cost_usd": 1.25}]
    assert local_sdk.plan_warehouse_rebalance(
        nodes=custom_nodes, lanes=custom_lanes, demo=False, shop="Custom Rebalance SDK"
    ) == http_sdk.plan_warehouse_rebalance(
        nodes=custom_nodes, lanes=custom_lanes, demo=False, shop="Custom Rebalance SDK"
    )

    for fmt, marker in (
        ("markdown", "## Omni-One Multi-Warehouse Inventory Rebalancer"),
        ("terminal", "OMNI-ONE MULTI-WAREHOUSE INVENTORY REBALANCER"),
    ):
        r_loc = local_sdk.plan_warehouse_rebalance(demo=True, seed=42, format=fmt)
        r_htt = http_sdk.plan_warehouse_rebalance(demo=True, seed=42, format=fmt)
        assert r_loc == r_htt
        assert marker in r_loc["rendered"]


def test_api_seller_ar_aging_demo_custom_params_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/ar-aging supports demo, custom ledger_data/invoices+accounts, overrides, formats & 400 errors."""
    # 1) Demo JSON
    r_demo = api_client.post(
        "/api/v1/seller/ar-aging",
        json={"demo": True, "seed": 42, "shop": "API Wholesale Shop"},
    )
    assert r_demo.status_code == 200, r_demo.text
    ar = r_demo.json()
    assert ar["schema_version"] == "ar_aging-1.0"
    assert ar["shop"] == "API Wholesale Shop"
    assert ar["as_of_date"] == "2026-11-15"
    assert ar["status"] == "CREDIT_RISK_ALERT"
    assert ar["account_count"] == 6
    assert ar["open_invoice_count"] == 10
    assert ar["total_open_ar_usd"] == 51800.0
    assert ar["bad_debt_allowance_usd"] == 4852.75
    assert ar["net_realizable_ar_usd"] == 46947.25
    assert ar["dso_days"] == 32.4
    assert ar["blocked_account_count"] == 3
    assert ar["ar_conservation_verified"] is True
    assert ar["allowance_conservation_verified"] is True

    # 2) Explicit invoices + accounts + overrides (as_of_date, period_credit_sales_usd, period_days)
    r_custom = api_client.post(
        "/api/v1/seller/ar-aging",
        json={
            "accounts": [
                {
                    "account_id": "ACC-ACME",
                    "account_name": "Acme Retail Group",
                    "credit_limit_usd": 5000.0,
                    "terms": "NET30",
                },
                {
                    "account_id": "ACC-BAYS",
                    "account_name": "Bayside Market",
                    "credit_limit_usd": 10000.0,
                    "terms": "NET30",
                },
            ],
            "invoices": [
                {
                    "invoice_id": "INV-1",
                    "account_id": "ACC-ACME",
                    "issue_date": "2026-07-01",
                    "due_date": "2026-07-31",
                    "amount_usd": 3200.0,
                    "paid_usd": 200.0,
                    "citation": "[ar:2]",
                },
                {
                    "invoice_id": "INV-2",
                    "account_id": "ACC-BAYS",
                    "issue_date": "2026-11-01",
                    "due_date": "2026-12-01",
                    "amount_usd": 4000.0,
                    "paid_usd": 0.0,
                    "citation": "[ar:3]",
                },
            ],
            "as_of_date": "2026-11-15",
            "period_credit_sales_usd": 14000.0,
            "period_days": 30,
            "shop": "Custom AR API Shop",
        },
    )
    assert r_custom.status_code == 200, r_custom.text
    rc = r_custom.json()
    assert rc["shop"] == "Custom AR API Shop"
    assert rc["total_open_ar_usd"] == 7000.0
    assert rc["dso_days"] == 15.0
    assert rc["blocked_account_count"] == 1
    assert rc["ar_conservation_verified"] is True
    assert rc["allowance_conservation_verified"] is True
    acct_map = {a["account_id"]: a for a in rc["accounts"]}
    assert acct_map["ACC-ACME"]["status"] == "CREDIT_HOLD"
    assert acct_map["ACC-BAYS"]["status"] == "HEALTHY"

    # 3) Markdown & terminal formats
    r_md = api_client.post("/api/v1/seller/ar-aging", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200
    assert r_md.json()["format"] == "markdown"
    assert "## Omni-One B2B Wholesale AR Aging, DSO & CECL Credit Shield" in r_md.json()["rendered"]

    r_term = api_client.post("/api/v1/seller/ar-aging", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200
    assert r_term.json()["format"] == "terminal"
    assert "OMNI-ONE B2B WHOLESALE AR AGING, DSO & CECL CREDIT SHIELD" in r_term.json()["rendered"]

    # 4) Validation errors -> HTTP 400
    assert api_client.post("/api/v1/seller/ar-aging", json={"demo": False}).status_code == 400
    assert api_client.post("/api/v1/seller/ar-aging", json={"invoices": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/ar-aging", json={"invoices": [123]}).status_code == 400
    assert api_client.post("/api/v1/seller/ar-aging", json={"accounts": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/ar-aging", json={"ledger_data": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/ar-aging", json={"demo": True, "as_of_date": "2026-02-30"}).status_code == 400
    assert api_client.post("/api/v1/seller/ar-aging", json={"demo": True, "period_days": 0}).status_code == 400
    assert api_client.post("/api/v1/seller/ar-aging", json={"demo": True, "period_credit_sales_usd": -100}).status_code == 400
    assert api_client.post("/api/v1/seller/ar-aging", json={"demo": True, "seed": True}).status_code == 400
    assert api_client.post("/api/v1/seller/ar-aging", json={"demo": True, "format": "csv"}).status_code == 400
    assert len(COUNTERS) == 20


def test_api_seller_promo_audit_demo_custom_params_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/promo-audit supports demo, custom orders list/wrapper, policy params, formats & 400 errors."""
    # 1) Demo JSON
    r_demo = api_client.post(
        "/api/v1/seller/promo-audit",
        json={"demo": True, "seed": 42, "shop": "API Promo Shop"},
    )
    assert r_demo.status_code == 200, r_demo.text
    pa = r_demo.json()
    assert pa["schema_version"] == "promo-1.0"
    assert pa["shop"] == "API Promo Shop"
    assert pa["status"] == "MARGIN_BLEED_ALERT"
    assert pa["total_orders"] == 19
    assert pa["stacked_order_count"] == 3
    assert pa["negative_margin_order_count"] == 9
    assert pa["discount_conservation_verified"] is True
    assert pa["discount_conservation_residual_cents"] == 0
    assert pa["profit_conservation_verified"] is True
    assert pa["profit_conservation_residual_cents"] == 0
    assert pa["projected_30d_margin_saved_usd"] == 763.93

    # 2) Explicit orders wrapper with restricted_codes + custom policy thresholds
    r_custom = api_client.post(
        "/api/v1/seller/promo-audit",
        json={
            "orders": {
                "shop": "Wrapper Promo Shop",
                "restricted_codes": ["STAFF50"],
                "orders": [
                    {
                        "order_id": "O-1",
                        "gross_price_usd": 100.0,
                        "discount_usd": 50.0,
                        "cogs_usd": 45.0,
                        "shipping_usd": 8.0,
                        "fee_usd": 2.0,
                        "promo_codes": ["STAFF50"],
                        "citation": "[orders:1]",
                    },
                    {
                        "order_id": "O-2",
                        "gross_price_usd": 100.0,
                        "discount_usd": 50.0,
                        "cogs_usd": 45.0,
                        "shipping_usd": 8.0,
                        "fee_usd": 2.0,
                        "promo_codes": ["STAFF50"],
                        "citation": "[orders:2]",
                    },
                    {
                        "order_id": "O-3",
                        "gross_price_usd": 100.0,
                        "discount_usd": 10.0,
                        "cogs_usd": 35.0,
                        "shipping_usd": 8.0,
                        "fee_usd": 3.0,
                        "promo_codes": ["WELCOME10"],
                        "citation": "[orders:3]",
                    },
                ],
            },
            "max_discount_cap_pct": 20.0,
            "min_margin_floor_pct": 12.0,
            "leak_usage_threshold": 2,
            "period_days": 14,
        },
    )
    assert r_custom.status_code == 200, r_custom.text
    rc = r_custom.json()
    assert rc["shop"] == "Wrapper Promo Shop"
    assert rc["period_days"] == 14
    assert rc["max_discount_cap_pct"] == 20.0
    assert rc["min_margin_floor_pct"] == 12.0
    assert rc["leak_usage_threshold"] == 2
    assert rc["discount_conservation_verified"] is True
    assert rc["profit_conservation_verified"] is True
    by_code = {c["code"]: c for c in rc["by_code"]}
    assert "LEAKED_CODE_SPIKE" in by_code["STAFF50"]["flags"]
    assert by_code["WELCOME10"]["verdict"] == "HEALTHY_GROWTH"

    # 3) Markdown & terminal formats
    r_md = api_client.post("/api/v1/seller/promo-audit", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200
    assert r_md.json()["format"] == "markdown"
    assert "## Omni-One Promo, Coupon & Discount-Stacking Margin Auditor" in r_md.json()["rendered"]

    r_term = api_client.post("/api/v1/seller/promo-audit", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200
    assert r_term.json()["format"] == "terminal"
    assert "OMNI-ONE PROMO, COUPON & DISCOUNT-STACKING MARGIN AUDITOR" in r_term.json()["rendered"]

    # 4) Validation errors -> HTTP 400
    assert api_client.post("/api/v1/seller/promo-audit", json={"demo": False}).status_code == 400
    assert api_client.post("/api/v1/seller/promo-audit", json={"orders": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/promo-audit", json={"orders": [123]}).status_code == 400
    assert api_client.post("/api/v1/seller/promo-audit", json={"demo": True, "max_discount_cap_pct": 120}).status_code == 400
    assert api_client.post("/api/v1/seller/promo-audit", json={"demo": True, "min_margin_floor_pct": -5}).status_code == 400
    assert api_client.post("/api/v1/seller/promo-audit", json={"demo": True, "leak_usage_threshold": 0}).status_code == 400
    assert api_client.post("/api/v1/seller/promo-audit", json={"demo": True, "period_days": 0}).status_code == 400
    assert api_client.post("/api/v1/seller/promo-audit", json={"demo": True, "seed": True}).status_code == 400
    assert api_client.post("/api/v1/seller/promo-audit", json={"demo": True, "format": "xml"}).status_code == 400
    assert len(COUNTERS) == 20


def test_sdk_v34_ar_aging_and_promo_audit_local_and_http_parity(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """OmniOneClient audit_ar_aging and audit_promo_margins achieve exact local + HTTP parity."""
    local_sdk = OmniOneClient.local()
    http_sdk = OmniOneClient("http://testserver")

    def _http_post(path: str, payload: dict) -> dict:
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()

    monkeypatch.setattr(http_sdk, "_post", _http_post)

    # 1) AR Aging parity (demo + overrides + custom invoices/accounts + markdown + terminal)
    ar_local = local_sdk.audit_ar_aging(
        demo=True,
        seed=42,
        as_of_date="2026-11-20",
        period_credit_sales_usd=50000.0,
        period_days=30,
        shop="SDK AR Shop",
    )
    ar_http = http_sdk.audit_ar_aging(
        demo=True,
        seed=42,
        as_of_date="2026-11-20",
        period_credit_sales_usd=50000.0,
        period_days=30,
        shop="SDK AR Shop",
    )
    assert ar_local == ar_http
    assert ar_local["ar_conservation_verified"] is True
    assert ar_local["allowance_conservation_verified"] is True
    assert ar_local["as_of_date"] == "2026-11-20"

    custom_accounts = [
        {"account_id": "ACC-1", "account_name": "Alpha Goods", "credit_limit_usd": 8000.0, "terms": "NET30"}
    ]
    custom_invoices = [
        {
            "invoice_id": "INV-100",
            "account_id": "ACC-1",
            "issue_date": "2026-09-01",
            "due_date": "2026-10-01",
            "amount_usd": 4500.0,
            "paid_usd": 500.0,
        }
    ]
    assert local_sdk.audit_ar_aging(
        invoices=custom_invoices,
        accounts=custom_accounts,
        demo=False,
        as_of_date="2026-11-15",
        period_credit_sales_usd=12000.0,
        shop="Custom AR SDK",
    ) == http_sdk.audit_ar_aging(
        invoices=custom_invoices,
        accounts=custom_accounts,
        demo=False,
        as_of_date="2026-11-15",
        period_credit_sales_usd=12000.0,
        shop="Custom AR SDK",
    )

    for fmt, marker in (
        ("markdown", "## Omni-One B2B Wholesale AR Aging, DSO & CECL Credit Shield"),
        ("terminal", "OMNI-ONE B2B WHOLESALE AR AGING, DSO & CECL CREDIT SHIELD"),
    ):
        a_loc = local_sdk.audit_ar_aging(demo=True, seed=42, format=fmt)
        a_htt = http_sdk.audit_ar_aging(demo=True, seed=42, format=fmt)
        assert a_loc == a_htt
        assert marker in a_loc["rendered"]

    # 2) Promo Audit parity (demo + policy overrides + custom orders + markdown + terminal)
    pa_local = local_sdk.audit_promo_margins(
        demo=True,
        seed=42,
        max_discount_cap_pct=20.0,
        min_margin_floor_pct=18.0,
        leak_usage_threshold=4,
        period_days=14,
        shop="SDK Promo Shop",
    )
    pa_http = http_sdk.audit_promo_margins(
        demo=True,
        seed=42,
        max_discount_cap_pct=20.0,
        min_margin_floor_pct=18.0,
        leak_usage_threshold=4,
        period_days=14,
        shop="SDK Promo Shop",
    )
    assert pa_local == pa_http
    assert pa_local["discount_conservation_verified"] is True
    assert pa_local["profit_conservation_verified"] is True
    assert pa_local["max_discount_cap_pct"] == 20.0
    assert pa_local["period_days"] == 14

    custom_orders = [
        {
            "order_id": "P-1",
            "gross_price_usd": 100.0,
            "discount_usd": 35.0,
            "cogs_usd": 55.0,
            "shipping_usd": 8.0,
            "fee_usd": 3.0,
            "promo_codes": ["WELCOME15", "BUNDLE20"],
        }
    ]
    assert local_sdk.audit_promo_margins(
        orders=custom_orders, demo=False, shop="Custom Promo SDK"
    ) == http_sdk.audit_promo_margins(
        orders=custom_orders, demo=False, shop="Custom Promo SDK"
    )

    for fmt, marker in (
        ("markdown", "## Omni-One Promo, Coupon & Discount-Stacking Margin Auditor"),
        ("terminal", "OMNI-ONE PROMO, COUPON & DISCOUNT-STACKING MARGIN AUDITOR"),
    ):
        p_loc = local_sdk.audit_promo_margins(demo=True, seed=42, format=fmt)
        p_htt = http_sdk.audit_promo_margins(demo=True, seed=42, format=fmt)
        assert p_loc == p_htt
        assert marker in p_loc["rendered"]


def test_api_seller_budget_variance_demo_custom_params_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/budget-variance supports demo, custom plan_data/lines+sku_pv, threshold, formats & 400 errors."""
    # 1) Demo JSON
    r_demo = api_client.post(
        "/api/v1/seller/budget-variance",
        json={"demo": True, "seed": 42, "shop": "API FP&A Shop"},
    )
    assert r_demo.status_code == 200, r_demo.text
    bv = r_demo.json()
    assert bv["schema_version"] == "budget-1.0"
    assert bv["shop"] == "API FP&A Shop"
    assert bv["fiscal_year"] == 2026
    assert bv["period_label"] == "2026-YTD-Q3"
    assert bv["status"] == "BUDGET_OVERRUN_ALERT"
    assert bv["line_count"] == 8
    assert bv["sku_count"] == 4
    assert bv["ytd_budget_revenue_usd"] == 1200000.0
    assert bv["ytd_actual_revenue_usd"] == 1264850.0
    assert bv["net_income_variance_usd"] == -15420.4
    assert bv["full_year_reforecast_net_income_usd"] == 154971.6
    assert bv["total_volume_variance_usd"] == 123000.0
    assert bv["total_price_variance_usd"] == -58150.0
    assert bv["variance_conservation_verified"] is True
    assert bv["pv_conservation_verified"] is True
    assert bv["reforecast_conservation_verified"] is True

    # 2) Explicit lines + sku_pv + material_threshold_pct
    r_custom = api_client.post(
        "/api/v1/seller/budget-variance",
        json={
            "lines": [
                {
                    "line_id": "REV-1",
                    "name": "Direct Sales",
                    "kind": "REVENUE",
                    "category": "REVENUE",
                    "ytd_budget_usd": 100000.0,
                    "ytd_actual_usd": 115000.0,
                    "remaining_budget_usd": 30000.0,
                    "citation": "[bva:2]",
                },
                {
                    "line_id": "EXP-1",
                    "name": "COGS",
                    "kind": "EXPENSE",
                    "category": "COGS",
                    "ytd_budget_usd": 40000.0,
                    "ytd_actual_usd": 42000.0,
                    "remaining_budget_usd": 12000.0,
                    "citation": "[bva:3]",
                },
            ],
            "sku_pv": [
                {
                    "sku": "SKU-A",
                    "name": "Flagship Mug",
                    "budget_units": 5000,
                    "actual_units": 5750,
                    "budget_price_usd": 20.0,
                    "actual_price_usd": 20.0,
                    "citation": "[pv:2]",
                },
            ],
            "material_threshold_pct": 10.0,
            "shop": "Custom FP&A Shop",
        },
    )
    assert r_custom.status_code == 200, r_custom.text
    rc = r_custom.json()
    assert rc["shop"] == "Custom FP&A Shop"
    assert rc["status"] == "BEATING_PLAN"
    assert rc["net_income_variance_usd"] == 13000.0
    assert rc["material_threshold_pct"] == 10.0
    assert rc["material_driver_count"] == 1
    assert rc["total_volume_variance_usd"] == 15000.0
    assert rc["total_price_variance_usd"] == 0.0
    assert rc["variance_conservation_verified"] is True
    assert rc["pv_conservation_verified"] is True
    assert rc["reforecast_conservation_verified"] is True

    # 3) plan_data preserves embedded shop when top-level shop omitted
    r_pd = api_client.post(
        "/api/v1/seller/budget-variance",
        json={
            "plan_data": {
                "shop": "Embedded Plan Shop",
                "lines": [
                    {
                        "name": "Net Revenue",
                        "kind": "REVENUE",
                        "ytd_budget_usd": 50000.0,
                        "ytd_actual_usd": 52000.0,
                    }
                ],
            }
        },
    )
    assert r_pd.status_code == 200, r_pd.text
    assert r_pd.json()["shop"] == "Embedded Plan Shop"

    # 4) Markdown & terminal formats
    r_md = api_client.post("/api/v1/seller/budget-variance", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200
    assert r_md.json()["format"] == "markdown"
    assert "## Omni-One FP&A Operating Budget-vs-Actuals & Price/Volume Variance" in r_md.json()["rendered"]

    r_term = api_client.post("/api/v1/seller/budget-variance", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200
    assert r_term.json()["format"] == "terminal"
    assert "OMNI-ONE FP&A BUDGET-VS-ACTUALS & PRICE/VOLUME ENGINE" in r_term.json()["rendered"]

    # 5) Validation errors -> HTTP 400
    assert api_client.post("/api/v1/seller/budget-variance", json={"demo": False}).status_code == 400
    assert api_client.post("/api/v1/seller/budget-variance", json={"plan_data": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/budget-variance", json={"lines": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/budget-variance", json={"lines": [123]}).status_code == 400
    assert api_client.post("/api/v1/seller/budget-variance", json={"sku_pv": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/budget-variance", json={"demo": True, "material_threshold_pct": -1}).status_code == 400
    assert api_client.post("/api/v1/seller/budget-variance", json={"demo": True, "seed": True}).status_code == 400
    assert api_client.post("/api/v1/seller/budget-variance", json={"demo": True, "format": "xml"}).status_code == 400
    assert len(COUNTERS) == 20


def test_api_seller_suppliers_demo_custom_params_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/suppliers supports demo, pos/purchase_orders list/wrapper, guardrails, formats & 400 errors."""
    # 1) Demo JSON
    r_demo = api_client.post(
        "/api/v1/seller/suppliers",
        json={"demo": True, "seed": 42, "shop": "API Procurement Shop"},
    )
    assert r_demo.status_code == 200, r_demo.text
    sp = r_demo.json()
    assert sp["schema_version"] == "supplier-1.0"
    assert sp["shop"] == "API Procurement Shop"
    assert sp["status"] == "SUPPLY_RISK_ALERT"
    assert sp["po_count"] == 14
    assert sp["supplier_count"] == 4
    assert sp["total_contract_spend_usd"] == 47882.0
    assert sp["total_actual_spend_usd"] == 49038.5
    assert sp["total_overcharge_usd"] == 1156.5
    assert sp["total_defect_loss_usd"] == 988.9
    assert sp["total_recoverable_usd"] == 2145.4
    assert sp["creep_conservation_verified"] is True
    assert sp["creep_conservation_residual_cents"] == 0
    assert sp["score_conservation_verified"] is True

    # 2) Explicit purchase_orders alias + custom guardrails
    r_custom = api_client.post(
        "/api/v1/seller/suppliers",
        json={
            "purchase_orders": [
                {
                    "po_id": "PO-C1",
                    "supplier_id": "SUP-GOOD",
                    "supplier_name": "Good Supply Co.",
                    "sku": "SKU-1",
                    "ordered_qty": 100,
                    "received_qty": 100,
                    "defect_qty": 0,
                    "promised_lead_days": 10,
                    "actual_lead_days": 9,
                    "contract_unit_cost_usd": 10.0,
                    "actual_unit_cost_usd": 10.0,
                    "citation": "[po:1]",
                },
                {
                    "po_id": "PO-C2",
                    "supplier_id": "SUP-CREEP",
                    "supplier_name": "Creep Supply Co.",
                    "sku": "SKU-2",
                    "ordered_qty": 200,
                    "received_qty": 200,
                    "defect_qty": 0,
                    "promised_lead_days": 10,
                    "actual_lead_days": 10,
                    "contract_unit_cost_usd": 10.0,
                    "actual_unit_cost_usd": 10.5,
                    "citation": "[po:2]",
                },
            ],
            "creep_alert_bps": 250,
            "otif_floor_pct": 95.0,
            "defect_ceiling_pct": 1.5,
            "shop": "Custom Supplier API",
        },
    )
    assert r_custom.status_code == 200, r_custom.text
    rc = r_custom.json()
    assert rc["shop"] == "Custom Supplier API"
    assert rc["creep_alert_bps"] == 250
    assert rc["otif_floor_pct"] == 95.0
    assert rc["defect_ceiling_pct"] == 1.5
    assert rc["total_overcharge_usd"] == 100.0
    assert rc["creep_conservation_verified"] is True
    assert rc["score_conservation_verified"] is True
    sup_map = {s["supplier_id"]: s for s in rc["suppliers"]}
    assert sup_map["SUP-GOOD"]["verdict"] == "PREFERRED_PARTNER"
    assert sup_map["SUP-CREEP"]["verdict"] == "NEGOTIATE_REBATE"

    # 3) Markdown & terminal formats
    r_md = api_client.post("/api/v1/seller/suppliers", json={"demo": True, "format": "markdown"})
    assert r_md.status_code == 200
    assert r_md.json()["format"] == "markdown"
    assert "## Omni-One Supplier OTIF Scorecard & Cost-Creep Auditor" in r_md.json()["rendered"]

    r_term = api_client.post("/api/v1/seller/suppliers", json={"demo": True, "format": "terminal"})
    assert r_term.status_code == 200
    assert r_term.json()["format"] == "terminal"
    assert "OMNI-ONE SUPPLIER OTIF SCORECARD & UNIT COST-CREEP AUDITOR" in r_term.json()["rendered"]

    # 4) Validation errors -> HTTP 400
    assert api_client.post("/api/v1/seller/suppliers", json={"demo": False}).status_code == 400
    assert api_client.post("/api/v1/seller/suppliers", json={"pos": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/suppliers", json={"pos": [123]}).status_code == 400
    assert api_client.post("/api/v1/seller/suppliers", json={"purchase_orders": "bad"}).status_code == 400
    assert api_client.post("/api/v1/seller/suppliers", json={"demo": True, "creep_alert_bps": -1}).status_code == 400
    assert api_client.post("/api/v1/seller/suppliers", json={"demo": True, "otif_floor_pct": 120}).status_code == 400
    assert api_client.post("/api/v1/seller/suppliers", json={"demo": True, "defect_ceiling_pct": -5}).status_code == 400
    assert api_client.post("/api/v1/seller/suppliers", json={"demo": True, "seed": True}).status_code == 400
    assert api_client.post("/api/v1/seller/suppliers", json={"demo": True, "format": "csv"}).status_code == 400
    assert len(COUNTERS) == 20


def test_sdk_v35_budget_variance_and_suppliers_local_and_http_parity(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """OmniOneClient analyze_budget_variance and audit_suppliers achieve exact local + HTTP parity."""
    local_sdk = OmniOneClient.local()
    http_sdk = OmniOneClient("http://testserver")

    def _http_post(path: str, payload: dict) -> dict:
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()

    monkeypatch.setattr(http_sdk, "_post", _http_post)

    # 1) Budget Variance parity (demo + threshold + custom plan_data + lines/sku_pv + markdown + terminal)
    bv_local = local_sdk.analyze_budget_variance(
        demo=True,
        seed=42,
        material_threshold_pct=8.0,
        shop="SDK FP&A Shop",
    )
    bv_http = http_sdk.analyze_budget_variance(
        demo=True,
        seed=42,
        material_threshold_pct=8.0,
        shop="SDK FP&A Shop",
    )
    assert bv_local == bv_http
    assert bv_local["variance_conservation_verified"] is True
    assert bv_local["pv_conservation_verified"] is True
    assert bv_local["reforecast_conservation_verified"] is True
    assert bv_local["material_threshold_pct"] == 8.0

    custom_plan = {
        "shop": "Embedded SDK FP&A",
        "fiscal_year": 2026,
        "period_label": "2026-Q4",
        "lines": [
            {
                "name": "Net Revenue",
                "kind": "REVENUE",
                "ytd_budget_usd": 80000.0,
                "ytd_actual_usd": 88000.0,
                "remaining_budget_usd": 20000.0,
            },
            {
                "name": "COGS",
                "kind": "EXPENSE",
                "category": "COGS",
                "ytd_budget_usd": 30000.0,
                "ytd_actual_usd": 31000.0,
                "remaining_budget_usd": 7500.0,
            },
        ],
    }
    assert local_sdk.analyze_budget_variance(
        plan_data=custom_plan, demo=False
    ) == http_sdk.analyze_budget_variance(
        plan_data=custom_plan, demo=False
    )

    custom_lines = [
        {"name": "Sales", "kind": "REVENUE", "ytd_budget_usd": 10000.0, "ytd_actual_usd": 12000.0}
    ]
    custom_pv = [
        {
            "sku": "SKU-1",
            "budget_units": 500,
            "actual_units": 600,
            "budget_price_usd": 20.0,
            "actual_price_usd": 20.0,
        }
    ]
    assert local_sdk.analyze_budget_variance(
        lines=custom_lines, sku_pv=custom_pv, demo=False, shop="Lines SDK Shop"
    ) == http_sdk.analyze_budget_variance(
        lines=custom_lines, sku_pv=custom_pv, demo=False, shop="Lines SDK Shop"
    )

    for fmt, marker in (
        ("markdown", "## Omni-One FP&A Operating Budget-vs-Actuals & Price/Volume Variance"),
        ("terminal", "OMNI-ONE FP&A BUDGET-VS-ACTUALS & PRICE/VOLUME ENGINE"),
    ):
        b_loc = local_sdk.analyze_budget_variance(demo=True, seed=42, format=fmt)
        b_htt = http_sdk.analyze_budget_variance(demo=True, seed=42, format=fmt)
        assert b_loc == b_htt
        assert marker in b_loc["rendered"]

    # 2) Suppliers parity (demo + guardrails + custom pos/purchase_orders + markdown + terminal)
    sp_local = local_sdk.audit_suppliers(
        demo=True,
        seed=42,
        creep_alert_bps=250,
        otif_floor_pct=92.0,
        defect_ceiling_pct=1.5,
        shop="SDK Procurement Shop",
    )
    sp_http = http_sdk.audit_suppliers(
        demo=True,
        seed=42,
        creep_alert_bps=250,
        otif_floor_pct=92.0,
        defect_ceiling_pct=1.5,
        shop="SDK Procurement Shop",
    )
    assert sp_local == sp_http
    assert sp_local["creep_conservation_verified"] is True
    assert sp_local["score_conservation_verified"] is True
    assert sp_local["creep_alert_bps"] == 250

    custom_pos = [
        {
            "po_id": "PO-SDK-1",
            "supplier_id": "SUP-SDK",
            "supplier_name": "SDK Vendor",
            "sku": "SKU-9",
            "ordered_qty": 100,
            "received_qty": 95,
            "defect_qty": 2,
            "promised_lead_days": 10,
            "actual_lead_days": 12,
            "contract_unit_cost_usd": 5.0,
            "actual_unit_cost_usd": 5.4,
        }
    ]
    assert local_sdk.audit_suppliers(
        pos=custom_pos, demo=False, shop="Custom SDK Suppliers"
    ) == http_sdk.audit_suppliers(
        pos=custom_pos, demo=False, shop="Custom SDK Suppliers"
    )
    assert local_sdk.audit_suppliers(
        purchase_orders=custom_pos, demo=False, shop="Custom SDK POs"
    ) == http_sdk.audit_suppliers(
        purchase_orders=custom_pos, demo=False, shop="Custom SDK POs"
    )

    for fmt, marker in (
        ("markdown", "## Omni-One Supplier OTIF Scorecard & Cost-Creep Auditor"),
        ("terminal", "OMNI-ONE SUPPLIER OTIF SCORECARD & UNIT COST-CREEP AUDITOR"),
    ):
        s_loc = local_sdk.audit_suppliers(demo=True, seed=42, format=fmt)
        s_htt = http_sdk.audit_suppliers(demo=True, seed=42, format=fmt)
        assert s_loc == s_htt
        assert marker in s_loc["rendered"]


def test_api_seller_payroll_demo_custom_params_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/payroll supports demo, custom roster_data/employees, overrides, formats & 400 errors."""
    # 1) Demo JSON
    r_demo = api_client.post(
        "/api/v1/seller/payroll",
        json={"demo": True, "seed": 42, "shop": "API Payroll Shop"},
    )
    assert r_demo.status_code == 200, r_demo.text
    py = r_demo.json()
    assert py["schema_version"] == "payroll-1.0"
    assert py["shop"] == "API Payroll Shop"
    assert py["period_label"] == "2026-11"
    assert py["status"] == "LABOR_RATIO_ALERT"
    assert py["employee_count"] == 6
    assert py["direct_labor_headcount"] == 2
    assert py["total_fte"] == 5.5
    assert py["total_gross_pay_usd"] == 36552.0
    assert py["total_employer_burden_usd"] == 5991.86
    assert py["total_fully_loaded_usd"] == 42543.86
    assert py["total_net_commission_usd"] == 5500.0
    assert py["total_clawback_saved_commission_usd"] == 440.0
    assert py["payroll_conservation_verified"] is True
    assert py["journal_balanced"] is True
    assert py["accrual_journal"]["balanced"] is True
    assert py["accrual_journal"]["debits_usd"] == 42543.86
    assert py["accrual_journal"]["credits_usd"] == 42543.86

    # 2) Explicit employees + net_revenue_usd & gross_profit_usd overrides
    r_custom = api_client.post(
        "/api/v1/seller/payroll",
        json={
            "employees": [
                {
                    "employee_id": "E-1",
                    "name": "Alex Rivera",
                    "role": "Fulfillment Lead",
                    "department": "FULFILLMENT",
                    "fte": 1.0,
                    "is_direct_labor": True,
                    "base_pay_usd": 4000.0,
                    "overtime_pay_usd": 500.0,
                    "benefits_match_usd": 300.0,
                    "ytd_wages_prior_usd": 20000.0,
                    "citation": "[payroll:2]",
                },
                {
                    "employee_id": "E-2",
                    "name": "Sam Patel",
                    "role": "Account Exec",
                    "department": "SALES",
                    "fte": 1.0,
                    "is_direct_labor": False,
                    "base_pay_usd": 5000.0,
                    "gross_sales_usd": 30000.0,
                    "refund_clawback_usd": 2000.0,
                    "benefits_match_usd": 400.0,
                    "ytd_wages_prior_usd": 50000.0,
                    "citation": "[payroll:3]",
                },
            ],
            "net_revenue_usd": 100000.0,
            "gross_profit_usd": 60000.0,
            "shop": "Custom API Payroll",
        },
    )
    assert r_custom.status_code == 200, r_custom.text
    rc = r_custom.json()
    assert rc["shop"] == "Custom API Payroll"
    assert rc["status"] == "HEALTHY"
    assert rc["employee_count"] == 2
    assert rc["direct_labor_headcount"] == 1
    assert rc["net_revenue_usd"] == 100000.0
    assert rc["gross_profit_usd"] == 60000.0
    assert rc["total_net_commission_usd"] == 1490.0
    assert rc["total_clawback_saved_commission_usd"] == 160.0
    assert rc["payroll_conservation_verified"] is True
    assert rc["journal_balanced"] is True

    # 3) roster_data preserves embedded shop when top-level shop omitted
    r_rd = api_client.post(
        "/api/v1/seller/payroll",
        json={
            "roster_data": {
                "shop": "Embedded Roster Shop",
                "period_label": "2026-12",
                "net_revenue_usd": 50000.0,
                "gross_profit_usd": 30000.0,
                "employees": [
                    {
                        "employee_id": "E-10",
                        "name": "Morgan Lee",
                        "department": "OPS",
                        "base_pay_usd": 5000.0,
                        "ytd_wages_prior_usd": 10000.0,
                    }
                ],
            }
        },
    )
    assert r_rd.status_code == 200, r_rd.text
    rd_obj = r_rd.json()
    assert rd_obj["shop"] == "Embedded Roster Shop"
    assert rd_obj["period_label"] == "2026-12"
    assert rd_obj["payroll_conservation_verified"] is True
    assert rd_obj["journal_balanced"] is True

    # 4) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Employer Payroll Burden, Tiered Commissions & LER Engine"),
        ("terminal", "OMNI-ONE EMPLOYER PAYROLL BURDEN, COMMISSIONS & LER ENGINE"),
    ):
        r_fmt = api_client.post("/api/v1/seller/payroll", json={"demo": True, "format": fmt})
        assert r_fmt.status_code == 200, r_fmt.text
        fobj = r_fmt.json()
        assert fobj["format"] == fmt
        assert marker in fobj["rendered"]

    # 5) Invalid inputs -> HTTP 400
    for bad_payload in (
        {"demo": False},
        {"seed": True},
        {"seed": "not-an-int"},
        {"demo": True, "format": "xml"},
        {"roster_data": "not-a-dict-or-list"},
        {"roster_data": [123]},
        {"employees": "not-a-list"},
        {"employees": [123]},
        {"demo": True, "net_revenue_usd": -100.0},
        {"demo": True, "gross_profit_usd": True},
        {"employees": [{"name": "Bad", "base_pay_usd": -1.0}]},
    ):
        r_bad = api_client.post("/api/v1/seller/payroll", json=bad_payload)
        assert r_bad.status_code == 400, (bad_payload, r_bad.status_code, r_bad.text)


def test_api_seller_shipping_audit_demo_custom_params_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/shipping-audit supports demo, shipments/invoices, dim_divisor, formats & 400 errors."""
    # 1) Demo JSON
    r_demo = api_client.post(
        "/api/v1/seller/shipping-audit",
        json={"demo": True, "seed": 42, "shop": "API Shipping Shop"},
    )
    assert r_demo.status_code == 200, r_demo.text
    sa = r_demo.json()
    assert sa["schema_version"] == "shipping-1.0"
    assert sa["shop"] == "API Shipping Shop"
    assert sa["status"] == "RECOVERY_ALERT"
    assert sa["dim_divisor"] == 139
    assert sa["shipment_count"] == 16
    assert sa["carrier_count"] == 4
    assert sa["total_billed_usd"] == 537.0
    assert sa["total_claimable_refund_usd"] == 149.6
    assert sa["total_optimization_savings_usd"] == 55.5
    assert sa["total_recoverable_usd"] == 205.1
    assert sa["net_optimized_spend_usd"] == 331.9
    assert sa["claim_ticket_count"] == 5
    assert sa["packaging_rate_action_count"] == 5
    assert sa["shipping_conservation_verified"] is True
    assert sa["shipping_conservation_residual_cents"] == 0

    # 2) Explicit invoices alias + custom dim_divisor
    r_custom = api_client.post(
        "/api/v1/seller/shipping-audit",
        json={
            "invoices": [
                {
                    "shipment_id": "SHP-API-1",
                    "tracking_number": "1ZAPI0001",
                    "carrier": "UPS",
                    "service": "UPS Next Day Air",
                    "actual_weight_lbs": 2.0,
                    "length_in": 12,
                    "width_in": 10,
                    "height_in": 6,
                    "billed_usd": 45.0,
                    "is_guaranteed_service": True,
                    "delivered_late_minutes": 60,
                    "citation": "[ship:1]",
                },
                {
                    "shipment_id": "SHP-API-2",
                    "tracking_number": "1ZAPI0002",
                    "carrier": "FedEx",
                    "service": "FedEx Ground",
                    "actual_weight_lbs": 2.0,
                    "length_in": 18,
                    "width_in": 14,
                    "height_in": 6,
                    "billed_usd": 20.0,
                    "rightsized_cost_usd": 11.0,
                    "citation": "[ship:2]",
                },
            ],
            "dim_divisor": 166,
            "shop": "Custom API Shipping",
        },
    )
    assert r_custom.status_code == 200, r_custom.text
    rc = r_custom.json()
    assert rc["shop"] == "Custom API Shipping"
    assert rc["dim_divisor"] == 166
    assert rc["shipment_count"] == 2
    assert rc["total_billed_usd"] == 65.0
    assert rc["total_claimable_refund_usd"] == 45.0
    assert rc["total_optimization_savings_usd"] == 9.0
    assert rc["total_recoverable_usd"] == 54.0
    assert rc["shipping_conservation_verified"] is True
    assert rc["shipping_conservation_residual_cents"] == 0

    # 3) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Shipping Carrier Invoice, DIM-Weight & GSR Auditor"),
        ("terminal", "OMNI-ONE SHIPPING CARRIER, DIM-WEIGHT & GSR AUDITOR"),
    ):
        r_fmt = api_client.post(
            "/api/v1/seller/shipping-audit",
            json={"demo": True, "format": fmt},
        )
        assert r_fmt.status_code == 200, r_fmt.text
        fobj = r_fmt.json()
        assert fobj["format"] == fmt
        assert marker in fobj["rendered"]

    # 4) Invalid inputs -> HTTP 400
    for bad_payload in (
        {"demo": False},
        {"seed": True},
        {"seed": "bad"},
        {"demo": True, "format": "xml"},
        {"shipments": "not-a-list"},
        {"shipments": [123]},
        {"invoices": "not-a-list"},
        {"invoices": [123]},
        {"demo": True, "dim_divisor": 0},
        {"demo": True, "dim_divisor": -10},
        {"demo": True, "dim_divisor": True},
        {"shipments": [{"carrier": "UPS", "billed_usd": -5.0}]},
    ):
        r_bad = api_client.post("/api/v1/seller/shipping-audit", json=bad_payload)
        assert r_bad.status_code == 400, (bad_payload, r_bad.status_code, r_bad.text)


def test_sdk_v36_payroll_and_shipping_audit_local_and_http_parity(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """OmniOneClient audit_payroll_burden and audit_shipping_invoices achieve exact local + HTTP parity."""
    local_sdk = OmniOneClient.local()
    http_sdk = OmniOneClient(base_url="http://testserver")

    def _http_post(path: str, payload: dict):
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()

    monkeypatch.setattr(http_sdk, "_post", _http_post)

    # 1) Payroll burden parity (demo + overrides + embedded roster_data + employees + markdown + terminal)
    py_local = local_sdk.audit_payroll_burden(
        demo=True,
        seed=42,
        net_revenue_usd=160000.0,
        gross_profit_usd=100000.0,
        shop="SDK Payroll Shop",
    )
    py_http = http_sdk.audit_payroll_burden(
        demo=True,
        seed=42,
        net_revenue_usd=160000.0,
        gross_profit_usd=100000.0,
        shop="SDK Payroll Shop",
    )
    assert py_local == py_http
    assert py_local["payroll_conservation_verified"] is True
    assert py_local["journal_balanced"] is True
    assert py_local["net_revenue_usd"] == 160000.0
    assert py_local["gross_profit_usd"] == 100000.0

    custom_roster = {
        "shop": "Embedded SDK Payroll",
        "period_label": "2026-12",
        "net_revenue_usd": 80000.0,
        "gross_profit_usd": 50000.0,
        "employees": [
            {
                "employee_id": "EMP-S1",
                "name": "Taylor Swift",
                "department": "FULFILLMENT",
                "is_direct_labor": True,
                "base_pay_usd": 4200.0,
                "overtime_pay_usd": 300.0,
                "benefits_match_usd": 250.0,
                "ytd_wages_prior_usd": 30000.0,
            }
        ],
    }
    assert local_sdk.audit_payroll_burden(
        roster_data=custom_roster, demo=False
    ) == http_sdk.audit_payroll_burden(
        roster_data=custom_roster, demo=False
    )

    custom_emps = [
        {
            "employee_id": "EMP-S2",
            "name": "Casey Jones",
            "department": "SALES",
            "base_pay_usd": 4500.0,
            "gross_sales_usd": 40000.0,
            "refund_clawback_usd": 5000.0,
            "ytd_wages_prior_usd": 60000.0,
        }
    ]
    assert local_sdk.audit_payroll_burden(
        employees=custom_emps,
        demo=False,
        net_revenue_usd=90000.0,
        gross_profit_usd=55000.0,
        shop="Employees SDK Shop",
    ) == http_sdk.audit_payroll_burden(
        employees=custom_emps,
        demo=False,
        net_revenue_usd=90000.0,
        gross_profit_usd=55000.0,
        shop="Employees SDK Shop",
    )

    for fmt, marker in (
        ("markdown", "## Omni-One Employer Payroll Burden, Tiered Commissions & LER Engine"),
        ("terminal", "OMNI-ONE EMPLOYER PAYROLL BURDEN, COMMISSIONS & LER ENGINE"),
    ):
        p_loc = local_sdk.audit_payroll_burden(demo=True, seed=42, format=fmt)
        p_htt = http_sdk.audit_payroll_burden(demo=True, seed=42, format=fmt)
        assert p_loc == p_htt
        assert marker in p_loc["rendered"]

    # 2) Shipping audit parity (demo + dim_divisor + shipments + invoices + markdown + terminal)
    sa_local = local_sdk.audit_shipping_invoices(
        demo=True,
        seed=42,
        dim_divisor=166,
        shop="SDK Shipping Shop",
    )
    sa_http = http_sdk.audit_shipping_invoices(
        demo=True,
        seed=42,
        dim_divisor=166,
        shop="SDK Shipping Shop",
    )
    assert sa_local == sa_http
    assert sa_local["shipping_conservation_verified"] is True
    assert sa_local["shipping_conservation_residual_cents"] == 0
    assert sa_local["dim_divisor"] == 166

    custom_ships = [
        {
            "shipment_id": "SHP-SDK-1",
            "tracking_number": "1ZSDK001",
            "carrier": "UPS",
            "service": "UPS Ground",
            "actual_weight_lbs": 1.5,
            "length_in": 18,
            "width_in": 12,
            "height_in": 6,
            "billed_usd": 18.5,
            "rightsized_cost_usd": 9.75,
        }
    ]
    assert local_sdk.audit_shipping_invoices(
        shipments=custom_ships, demo=False, shop="Custom SDK Shipping"
    ) == http_sdk.audit_shipping_invoices(
        shipments=custom_ships, demo=False, shop="Custom SDK Shipping"
    )
    assert local_sdk.audit_shipping_invoices(
        invoices=custom_ships, demo=False, shop="Custom SDK Invoices"
    ) == http_sdk.audit_shipping_invoices(
        invoices=custom_ships, demo=False, shop="Custom SDK Invoices"
    )

    for fmt, marker in (
        ("markdown", "## Omni-One Shipping Carrier Invoice, DIM-Weight & GSR Auditor"),
        ("terminal", "OMNI-ONE SHIPPING CARRIER, DIM-WEIGHT & GSR AUDITOR"),
    ):
        sh_loc = local_sdk.audit_shipping_invoices(demo=True, seed=42, format=fmt)
        sh_htt = http_sdk.audit_shipping_invoices(demo=True, seed=42, format=fmt)
        assert sh_loc == sh_htt
        assert marker in sh_loc["rendered"]


def test_api_seller_cap_table_demo_custom_params_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/cap-table supports demo, round overrides, custom payloads, formats, 400/422 errors & counter invariant."""
    from omni_one.packs.cap_table import demo_cap_table_payload

    # 1) Demo JSON
    r_demo = api_client.post(
        "/api/v1/seller/cap-table",
        json={"demo": True, "seed": 42, "shop_name": "API Startup Inc.", "round_name": "Series A"},
    )
    assert r_demo.status_code == 200, r_demo.text
    ct = r_demo.json()
    assert ct["schema_version"] == "captable-1.0"
    assert ct["shop_name"] == "API Startup Inc."
    assert ct["round_name"] == "Series A"
    assert ct["status"] == "CONTROL_ALERT"
    assert ct["share_conservation_verified"] is True
    assert ct["ownership_conservation_verified"] is True
    assert ct["exit_conservation_verified"] is True
    assert len(ct["cap_table_merkle_root"]) == 64
    rt = ct["round_terms"]
    assert rt["pre_money_valuation_usd"] == 12_000_000.0
    assert rt["new_money_usd"] == 3_000_000.0
    assert rt["post_money_valuation_usd"] == 15_000_000.0
    assert rt["total_fully_diluted_shares"] == 17_014_513
    assert rt["option_pool_top_up_shares"] == 901_451
    assert rt["founder_pre_pct"] == 85.0
    assert rt["founder_post_pct"] == 49.96
    assert sum(h["ownership_bps"] for h in ct["post_round_holders"]) == 10_000
    assert len(ct["exit_waterfall"]) == 4

    # 2) Round parameter overrides (participating preferred + 2x multiple + custom exits + pool)
    r_ov = api_client.post(
        "/api/v1/seller/cap-table",
        json={
            "demo": True,
            "pre_money_valuation_usd": 20_000_000.0,
            "new_money_usd": 5_000_000.0,
            "target_option_pool_pct": 12.0,
            "liquidation_preference_multiple": 2.0,
            "participating_preferred": True,
            "exit_valuations_usd": [10_000_000.0, 50_000_000.0],
        },
    )
    assert r_ov.status_code == 200, r_ov.text
    ov = r_ov.json()
    assert ov["share_conservation_verified"] is True
    assert ov["ownership_conservation_verified"] is True
    assert ov["exit_conservation_verified"] is True
    assert ov["round_terms"]["post_money_valuation_usd"] == 25_000_000.0
    assert ov["round_terms"]["participating_preferred"] is True
    assert ov["round_terms"]["liquidation_preference_multiple"] == 2.0
    assert len(ov["exit_waterfall"]) == 2

    # 3) Custom cap_table_payload preserves embedded shop_name & round_name
    custom_payload = demo_cap_table_payload()
    custom_payload["shop_name"] = "Embedded CapTable Co"
    custom_payload["round_name"] = "Series Seed"
    custom_payload["safes"] = []
    custom_payload["convertible_notes"] = []
    custom_payload["round_terms"]["pre_money_valuation_usd"] = 8_000_000.0
    custom_payload["round_terms"]["new_money_usd"] = 2_000_000.0
    custom_payload["new_investors"] = [
        {"holder_id": "INV-SEED", "name": "Seed Fund", "investment_usd": 2_000_000.0}
    ]
    r_custom = api_client.post(
        "/api/v1/seller/cap-table",
        json={"cap_table_payload": custom_payload},
    )
    assert r_custom.status_code == 200, r_custom.text
    rc = r_custom.json()
    assert rc["shop_name"] == "Embedded CapTable Co"
    assert rc["round_name"] == "Series Seed"
    assert rc["instrument_conversions"] == []
    assert rc["round_terms"]["post_money_valuation_usd"] == 10_000_000.0
    assert rc["share_conservation_verified"] is True
    assert rc["ownership_conservation_verified"] is True
    assert rc["exit_conservation_verified"] is True

    # 4) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Cap Table, SAFE/Note Dilution & Exit Waterfall"),
        ("terminal", "OMNI-ONE CAP TABLE, SAFE/NOTE DILUTION & EXIT WATERFALL"),
    ):
        r_fmt = api_client.post(
            "/api/v1/seller/cap-table",
            json={"demo": True, "format": fmt},
        )
        assert r_fmt.status_code == 200, r_fmt.text
        fobj = r_fmt.json()
        assert fobj["format"] == fmt
        assert marker in fobj["rendered"]

    # 5) Invalid inputs -> HTTP 400 / 422 and COUNTERS untouched
    for bad_payload in (
        {"demo": False},
        {"demo": "yes"},
        {"seed": True},
        {"seed": "bad"},
        {"demo": True, "format": "xml"},
        {"demo": True, "shop_name": 123},
        {"demo": True, "round_name": True},
        {"cap_table_payload": "not-a-dict"},
        {"demo": True, "pre_money_valuation_usd": -100.0},
        {"demo": True, "new_money_usd": -50.0},
        {"demo": True, "target_option_pool_pct": 100.0},
        {"demo": True, "participating_preferred": "yes"},
        {"demo": True, "exit_valuations_usd": "not-a-list"},
        {"demo": True, "exit_valuations_usd": [-1.0]},
    ):
        r_bad = api_client.post("/api/v1/seller/cap-table", json=bad_payload)
        assert r_bad.status_code == 400, (bad_payload, r_bad.status_code, r_bad.text)

    r_422 = api_client.post("/api/v1/seller/cap-table", json=["not-a-dict"])
    assert r_422.status_code == 422
    assert len(COUNTERS) == 20


def test_api_seller_intercompany_demo_custom_params_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/intercompany supports demo, overrides, custom payloads, formats, 400/422 errors & counter invariant."""
    from omni_one.packs.intercompany_consolidation import demo_intercompany_payload

    # 1) Demo JSON
    r_demo = api_client.post(
        "/api/v1/seller/intercompany",
        json={"demo": True, "seed": 42, "group_name": "API Holdings Group", "period": "2026-Q4"},
    )
    assert r_demo.status_code == 200, r_demo.text
    ic = r_demo.json()
    assert ic["schema_version"] == "interco-1.0"
    assert ic["group_name"] == "API Holdings Group"
    assert ic["reporting_currency"] == "USD"
    assert ic["period"] == "2026-Q4"
    assert ic["status"] == "RECONCILIATION_ACTION_NEEDED"
    assert ic["entity_count"] == 3
    assert ic["all_entities_balanced"] is True
    assert ic["eliminations_balanced"] is True
    assert ic["consolidated_balanced"] is True
    assert ic["consolidation_conservation_verified"] is True
    assert ic["cta_conservation_verified"] is True
    assert ic["total_eliminations_usd"] == 129_550.0
    assert ic["unrealized_inventory_profit_usd"] == 4_200.0
    assert ic["total_cta_usd"] == 7_400.0
    assert ic["total_mismatch_usd"] == 350.0
    assert ic["consolidated_income_statement"]["total_revenue_usd"] == 503_800.0
    assert ic["consolidated_income_statement"]["net_income_usd"] == 129_360.0
    assert ic["consolidated_balance_sheet"]["total_assets_usd"] == 762_800.0
    assert ic["consolidated_balance_sheet"]["imbalance_cents"] == 0
    assert len(ic["consolidation_merkle_root"]) == 64

    # 2) Custom clean consolidation_payload (no mismatches -> CONSOLIDATED_CLEAN, preserves embedded group_name)
    clean_payload = demo_intercompany_payload()
    clean_payload["group_name"] = "Clean Embedded Holdings"
    clean_payload["period"] = "2027-Q1"
    # Fix IC-03 mismatch so buyer matches seller ($12,350 / 1.30 = 9500 GBP)
    clean_payload["intercompany_pairs"][2]["buyer_amount_local"] = 9500.0
    r_clean = api_client.post(
        "/api/v1/seller/intercompany",
        json={"consolidation_payload": clean_payload},
    )
    assert r_clean.status_code == 200, r_clean.text
    cl = r_clean.json()
    assert cl["group_name"] == "Clean Embedded Holdings"
    assert cl["period"] == "2027-Q1"
    assert cl["status"] == "CONSOLIDATED_CLEAN"
    assert cl["mismatches"] == []
    assert cl["all_entities_balanced"] is True
    assert cl["eliminations_balanced"] is True
    assert cl["consolidated_balanced"] is True
    assert cl["consolidation_conservation_verified"] is True
    assert cl["cta_conservation_verified"] is True

    # 3) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Multi-Entity Intercompany Consolidation"),
        ("terminal", "OMNI-ONE MULTI-ENTITY INTERCOMPANY & ASC 830 FX CONSOLIDATION"),
    ):
        r_fmt = api_client.post(
            "/api/v1/seller/intercompany",
            json={"demo": True, "format": fmt},
        )
        assert r_fmt.status_code == 200, r_fmt.text
        fobj = r_fmt.json()
        assert fobj["format"] == fmt
        assert marker in fobj["rendered"]

    # 4) Invalid inputs -> HTTP 400 / 422 and COUNTERS untouched
    for bad_payload in (
        {"demo": False},
        {"demo": "yes"},
        {"seed": True},
        {"seed": "bad"},
        {"demo": True, "format": "xml"},
        {"demo": True, "group_name": 123},
        {"demo": True, "reporting_currency": True},
        {"demo": True, "period": 2026},
        {"consolidation_payload": "not-a-dict"},
        {"consolidation_payload": {"entities": []}},
        {
            "consolidation_payload": {
                "entities": [
                    {
                        "entity_id": "BAD-FX",
                        "avg_fx_rate": -1.0,
                        "income_statement": {},
                        "balance_sheet": {},
                    }
                ]
            }
        },
    ):
        r_bad = api_client.post("/api/v1/seller/intercompany", json=bad_payload)
        assert r_bad.status_code == 400, (bad_payload, r_bad.status_code, r_bad.text)

    r_422 = api_client.post("/api/v1/seller/intercompany", json=["not-a-dict"])
    assert r_422.status_code == 422
    assert len(COUNTERS) == 20


def test_sdk_v37_cap_table_and_intercompany_local_and_http_parity(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """OmniOneClient simulate_cap_table and consolidate_intercompany achieve bit-for-bit local + HTTP parity."""
    from omni_one.packs.cap_table import demo_cap_table_payload
    from omni_one.packs.intercompany_consolidation import demo_intercompany_payload

    local_sdk = OmniOneClient.local()
    http_sdk = OmniOneClient(base_url="http://testserver")

    def _http_post(path: str, payload: dict):
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()

    monkeypatch.setattr(http_sdk, "_post", _http_post)

    def _without_ts(obj: dict) -> dict:
        out = dict(obj)
        assert isinstance(out.pop("generated_at", None), str)
        return out

    # 1) Cap Table parity (demo + overrides + custom payload + markdown + terminal)
    ct_local = local_sdk.simulate_cap_table(
        demo=True,
        seed=42,
        shop_name="SDK CapTable Co",
        round_name="Series A",
        pre_money_valuation_usd=16_000_000.0,
        new_money_usd=4_000_000.0,
        target_option_pool_pct=12.0,
        participating_preferred=True,
    )
    ct_http = http_sdk.simulate_cap_table(
        demo=True,
        seed=42,
        shop_name="SDK CapTable Co",
        round_name="Series A",
        pre_money_valuation_usd=16_000_000.0,
        new_money_usd=4_000_000.0,
        target_option_pool_pct=12.0,
        participating_preferred=True,
    )
    assert _without_ts(ct_local) == _without_ts(ct_http)
    assert ct_local["cap_table_merkle_root"] == ct_http["cap_table_merkle_root"]
    assert ct_local["share_conservation_verified"] is True
    assert ct_local["ownership_conservation_verified"] is True
    assert ct_local["exit_conservation_verified"] is True

    custom_ct = demo_cap_table_payload()
    custom_ct["shop_name"] = "Custom SDK Equity"
    assert _without_ts(
        local_sdk.simulate_cap_table(cap_table_payload=custom_ct, demo=False)
    ) == _without_ts(
        http_sdk.simulate_cap_table(cap_table_payload=custom_ct, demo=False)
    )

    for fmt, marker in (
        ("markdown", "## Omni-One Cap Table, SAFE/Note Dilution & Exit Waterfall"),
        ("terminal", "OMNI-ONE CAP TABLE, SAFE/NOTE DILUTION & EXIT WATERFALL"),
    ):
        c_loc = local_sdk.simulate_cap_table(demo=True, seed=42, format=fmt)
        c_htt = http_sdk.simulate_cap_table(demo=True, seed=42, format=fmt)
        assert _without_ts(c_loc) == _without_ts(c_htt)
        assert marker in c_loc["rendered"]

    # 2) Intercompany consolidation parity (demo + overrides + custom payload + markdown + terminal)
    ic_local = local_sdk.consolidate_intercompany(
        demo=True,
        seed=42,
        group_name="SDK Global Group",
        reporting_currency="USD",
        period="2026-Q4",
    )
    ic_http = http_sdk.consolidate_intercompany(
        demo=True,
        seed=42,
        group_name="SDK Global Group",
        reporting_currency="USD",
        period="2026-Q4",
    )
    assert _without_ts(ic_local) == _without_ts(ic_http)
    assert ic_local["consolidation_merkle_root"] == ic_http["consolidation_merkle_root"]
    assert ic_local["all_entities_balanced"] is True
    assert ic_local["eliminations_balanced"] is True
    assert ic_local["consolidated_balanced"] is True
    assert ic_local["consolidation_conservation_verified"] is True
    assert ic_local["cta_conservation_verified"] is True

    custom_ic = demo_intercompany_payload()
    custom_ic["group_name"] = "Custom SDK HoldCo"
    assert _without_ts(
        local_sdk.consolidate_intercompany(consolidation_payload=custom_ic, demo=False)
    ) == _without_ts(
        http_sdk.consolidate_intercompany(consolidation_payload=custom_ic, demo=False)
    )

    for fmt, marker in (
        ("markdown", "## Omni-One Multi-Entity Intercompany Consolidation"),
        ("terminal", "OMNI-ONE MULTI-ENTITY INTERCOMPANY & ASC 830 FX CONSOLIDATION"),
    ):
        i_loc = local_sdk.consolidate_intercompany(demo=True, seed=42, format=fmt)
        i_htt = http_sdk.consolidate_intercompany(demo=True, seed=42, format=fmt)
        assert _without_ts(i_loc) == _without_ts(i_htt)
        assert marker in i_loc["rendered"]


def test_api_seller_debt_covenants_demo_custom_params_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/debt-covenants supports demo, SOFR shocks, custom payloads, formats, 400/422 errors & counter invariant."""
    from omni_one.packs.debt_covenants import demo_debt_covenants_payload

    # 1) Demo JSON
    r_demo = api_client.post(
        "/api/v1/seller/debt-covenants",
        json={"demo": True, "seed": 42, "shop_name": "API Treasury Co", "period": "2026-Q4"},
    )
    assert r_demo.status_code == 200, r_demo.text
    dc = r_demo.json()
    assert dc["schema_version"] == "debt-1.0"
    assert dc["shop_name"] == "API Treasury Co"
    assert dc["period"] == "2026-Q4"
    assert dc["sofr_shock_bps"] == 0
    assert dc["status"] == "COVENANT_BREACH"
    assert dc["amortization_conservation_verified"] is True
    assert dc["debt_service_conservation_verified"] is True
    assert dc["journal_balanced"] is True
    assert dc["total_debits_usd"] == dc["total_credits_usd"] == 52_804.83
    assert dc["portfolio_summary"]["facility_count"] == 4
    assert dc["portfolio_summary"]["total_debt_usd"] == 1_180_000.0
    assert dc["portfolio_summary"]["annual_debt_service_usd"] == 486_357.88
    assert dc["portfolio_summary"]["dscr"] == 0.99
    assert dc["portfolio_summary"]["fccr"] == 0.83
    assert dc["portfolio_summary"]["leverage_ratio"] == 2.46
    assert dc["portfolio_summary"]["revolver_availability_usd"] == 110_000.0
    assert len(dc["covenant_results"]) == 5
    assert len(dc["rate_shock_scenarios"]) == 4
    assert len(dc["debt_merkle_root"]) == 64

    # 2) SOFR +200 bps rate shock override
    r_shock = api_client.post(
        "/api/v1/seller/debt-covenants",
        json={"demo": True, "sofr_shock_bps": 200},
    )
    assert r_shock.status_code == 200, r_shock.text
    sh = r_shock.json()
    assert sh["sofr_shock_bps"] == 200
    assert sh["portfolio_summary"]["effective_sofr_pct"] == 6.75
    assert sh["portfolio_summary"]["annual_interest_usd"] == 80_584.08
    assert sh["amortization_conservation_verified"] is True
    assert sh["debt_service_conservation_verified"] is True
    assert sh["journal_balanced"] is True

    # 3) Custom compliant debt_payload preserves embedded shop_name & period (demo=False enforced)
    custom_payload = demo_debt_covenants_payload()
    custom_payload["shop_name"] = "Compliant Borrowers LLC"
    custom_payload["period"] = "2027-Q1"
    custom_payload["financial_metrics"]["ebitda_usd"] = 900_000.0
    custom_payload["facilities"] = [custom_payload["facilities"][0]]
    r_custom = api_client.post(
        "/api/v1/seller/debt-covenants",
        json={"debt_payload": custom_payload},
    )
    assert r_custom.status_code == 200, r_custom.text
    cu = r_custom.json()
    assert cu["shop_name"] == "Compliant Borrowers LLC"
    assert cu["period"] == "2027-Q1"
    assert cu["status"] == "COMPLIANT"
    assert cu["portfolio_summary"]["facility_count"] == 1
    assert cu["portfolio_summary"]["total_debt_usd"] == 600_000.0
    assert cu["amortization_conservation_verified"] is True
    assert cu["debt_service_conservation_verified"] is True
    assert cu["journal_balanced"] is True

    # 4) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Debt Schedule, Credit Facilities & Bank Covenants"),
        ("terminal", "OMNI-ONE DEBT SCHEDULE, CREDIT FACILITIES & BANK COVENANTS"),
    ):
        r_fmt = api_client.post(
            "/api/v1/seller/debt-covenants",
            json={"demo": True, "format": fmt},
        )
        assert r_fmt.status_code == 200, r_fmt.text
        fobj = r_fmt.json()
        assert fobj["format"] == fmt
        assert marker in fobj["rendered"]

    # 5) Invalid inputs -> HTTP 400 / 422 and COUNTERS untouched
    for bad_payload in (
        {"demo": False},
        {"demo": "yes"},
        {"seed": True},
        {"seed": "bad"},
        {"demo": True, "format": "xml"},
        {"demo": True, "shop_name": 123},
        {"demo": True, "period": 2026},
        {"demo": True, "sofr_shock_bps": True},
        {"demo": True, "sofr_shock_bps": 12.5},
        {"demo": True, "sofr_shock_bps": "not-an-int"},
        {"demo": True, "sofr_shock_bps": 50_000},
        {"debt_payload": "not-a-dict"},
        {"debt_payload": {"facilities": [{"facility_type": "BOGUS"}]}},
    ):
        r_bad = api_client.post("/api/v1/seller/debt-covenants", json=bad_payload)
        assert r_bad.status_code == 400, (bad_payload, r_bad.status_code, r_bad.text)

    r_422 = api_client.post("/api/v1/seller/debt-covenants", json=["not-a-dict"])
    assert r_422.status_code == 422
    assert len(COUNTERS) == 20


def test_api_seller_rev_rec_demo_custom_params_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/rev-rec supports demo, report_period overrides, custom payloads, formats, 400/422 errors & counter invariant."""
    from omni_one.packs.rev_rec import demo_rev_rec_payload

    # 1) Demo JSON
    r_demo = api_client.post(
        "/api/v1/seller/rev-rec",
        json={"demo": True, "seed": 42, "shop_name": "API SaaS Co", "report_period": "2026-12"},
    )
    assert r_demo.status_code == 200, r_demo.text
    rr = r_demo.json()
    assert rr["schema_version"] == "revrec-1.0"
    assert rr["shop_name"] == "API SaaS Co"
    assert rr["report_period"] == "2026-12"
    assert rr["status"] == "AUDIT_READY"
    assert rr["ssp_conservation_verified"] is True
    assert rr["recognition_conservation_verified"] is True
    assert rr["rollforward_conservation_verified"] is True
    assert rr["liability_split_verified"] is True
    assert rr["journal_balanced"] is True
    assert rr["total_debits_usd"] == rr["total_credits_usd"] == 31_100.0
    ps = rr["period_summary"]
    assert ps["contract_count"] == 4
    assert ps["beginning_deferred_usd"] == 74_500.0
    assert ps["period_billings_usd"] == 18_500.0
    assert ps["period_credit_memos_usd"] == 500.0
    assert ps["period_recognized_usd"] == 12_100.0
    assert ps["ending_deferred_usd"] == 80_400.0
    assert ps["short_term_deferred_usd"] == 60_400.0
    assert ps["long_term_deferred_usd"] == 20_000.0
    assert len(rr["revrec_merkle_root"]) == 64

    # 2) Custom rev_rec_payload preserves embedded shop_name & report_period (demo=False enforced)
    custom_payload = demo_rev_rec_payload()
    custom_payload["shop_name"] = "Custom ASC 606 Entity"
    custom_payload["report_period"] = "2027-01"
    custom_payload["contracts"] = [custom_payload["contracts"][0]]
    r_custom = api_client.post(
        "/api/v1/seller/rev-rec",
        json={"rev_rec_payload": custom_payload},
    )
    assert r_custom.status_code == 200, r_custom.text
    cu = r_custom.json()
    assert cu["shop_name"] == "Custom ASC 606 Entity"
    assert cu["report_period"] == "2027-01"
    assert cu["period_summary"]["contract_count"] == 1
    assert cu["ssp_conservation_verified"] is True
    assert cu["recognition_conservation_verified"] is True
    assert cu["rollforward_conservation_verified"] is True
    assert cu["liability_split_verified"] is True
    assert cu["journal_balanced"] is True

    # 3) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One ASC 606 Deferred Revenue Waterfall & Contract Recognition"),
        ("terminal", "OMNI-ONE ASC 606 DEFERRED REVENUE WATERFALL"),
    ):
        r_fmt = api_client.post(
            "/api/v1/seller/rev-rec",
            json={"demo": True, "format": fmt},
        )
        assert r_fmt.status_code == 200, r_fmt.text
        fobj = r_fmt.json()
        assert fobj["format"] == fmt
        assert marker in fobj["rendered"]

    # 4) Invalid inputs -> HTTP 400 / 422 and COUNTERS untouched
    for bad_payload in (
        {"demo": False},
        {"demo": "yes"},
        {"seed": True},
        {"seed": "bad"},
        {"demo": True, "format": "xml"},
        {"demo": True, "shop_name": 123},
        {"demo": True, "report_period": 202612},
        {"demo": True, "report_period": "2026-13"},
        {"rev_rec_payload": "not-a-dict"},
        {"rev_rec_payload": {"contracts": "not-a-list"}},
    ):
        r_bad = api_client.post("/api/v1/seller/rev-rec", json=bad_payload)
        assert r_bad.status_code == 400, (bad_payload, r_bad.status_code, r_bad.text)

    r_422 = api_client.post("/api/v1/seller/rev-rec", json=["not-a-dict"])
    assert r_422.status_code == 422
    assert len(COUNTERS) == 20


def test_sdk_v38_debt_covenants_and_rev_rec_local_and_http_parity(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """OmniOneClient audit_debt_covenants and run_rev_rec_waterfall achieve bit-for-bit local + HTTP parity."""
    from omni_one.packs.debt_covenants import demo_debt_covenants_payload
    from omni_one.packs.rev_rec import demo_rev_rec_payload

    local_sdk = OmniOneClient.local()
    http_sdk = OmniOneClient(base_url="http://testserver")

    def _http_post(path: str, payload: dict):
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()

    monkeypatch.setattr(http_sdk, "_post", _http_post)

    def _without_ts(obj: dict) -> dict:
        out = dict(obj)
        assert isinstance(out.pop("generated_at", None), str)
        return out

    # 1) Debt Covenants parity (demo + SOFR shock + custom payload + markdown + terminal)
    dc_local = local_sdk.audit_debt_covenants(
        demo=True,
        seed=42,
        shop_name="SDK Treasury Co",
        period="2026-Q4",
        sofr_shock_bps=200,
    )
    dc_http = http_sdk.audit_debt_covenants(
        demo=True,
        seed=42,
        shop_name="SDK Treasury Co",
        period="2026-Q4",
        sofr_shock_bps=200,
    )
    assert _without_ts(dc_local) == _without_ts(dc_http)
    assert dc_local["debt_merkle_root"] == dc_http["debt_merkle_root"]
    assert dc_local["amortization_conservation_verified"] is True
    assert dc_local["debt_service_conservation_verified"] is True
    assert dc_local["journal_balanced"] is True

    custom_dc = demo_debt_covenants_payload()
    custom_dc["shop_name"] = "Custom SDK Debt"
    assert _without_ts(
        local_sdk.audit_debt_covenants(debt_payload=custom_dc, demo=False)
    ) == _without_ts(
        http_sdk.audit_debt_covenants(debt_payload=custom_dc, demo=False)
    )

    for fmt, marker in (
        ("markdown", "## Omni-One Debt Schedule, Credit Facilities & Bank Covenants"),
        ("terminal", "OMNI-ONE DEBT SCHEDULE, CREDIT FACILITIES & BANK COVENANTS"),
    ):
        d_loc = local_sdk.audit_debt_covenants(demo=True, seed=42, format=fmt)
        d_htt = http_sdk.audit_debt_covenants(demo=True, seed=42, format=fmt)
        assert _without_ts(d_loc) == _without_ts(d_htt)
        assert marker in d_loc["rendered"]

    # 2) ASC 606 Revenue Recognition parity (demo + report_period + custom payload + markdown + terminal)
    rr_local = local_sdk.run_rev_rec_waterfall(
        demo=True,
        seed=42,
        shop_name="SDK SaaS Co",
        report_period="2026-12",
    )
    rr_http = http_sdk.run_rev_rec_waterfall(
        demo=True,
        seed=42,
        shop_name="SDK SaaS Co",
        report_period="2026-12",
    )
    assert _without_ts(rr_local) == _without_ts(rr_http)
    assert rr_local["revrec_merkle_root"] == rr_http["revrec_merkle_root"]
    assert rr_local["ssp_conservation_verified"] is True
    assert rr_local["recognition_conservation_verified"] is True
    assert rr_local["rollforward_conservation_verified"] is True
    assert rr_local["liability_split_verified"] is True
    assert rr_local["journal_balanced"] is True

    custom_rr = demo_rev_rec_payload()
    custom_rr["shop_name"] = "Custom SDK RevRec"
    custom_rr["report_period"] = "2027-01"
    assert _without_ts(
        local_sdk.run_rev_rec_waterfall(rev_rec_payload=custom_rr, demo=False)
    ) == _without_ts(
        http_sdk.run_rev_rec_waterfall(rev_rec_payload=custom_rr, demo=False)
    )

    for fmt, marker in (
        ("markdown", "## Omni-One ASC 606 Deferred Revenue Waterfall & Contract Recognition"),
        ("terminal", "OMNI-ONE ASC 606 DEFERRED REVENUE WATERFALL"),
    ):
        r_loc = local_sdk.run_rev_rec_waterfall(demo=True, seed=42, format=fmt)
        r_htt = http_sdk.run_rev_rec_waterfall(demo=True, seed=42, format=fmt)
        assert _without_ts(r_loc) == _without_ts(r_htt)
        assert marker in r_loc["rendered"]


def test_api_seller_treasury_sweep_demo_custom_params_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/treasury-sweep supports demo, tax overrides, custom payloads, formats, 400/422 errors & counter invariant."""
    from omni_one.packs.treasury_sweep import demo_treasury_sweep_payload

    # 1) Default demo
    r = api_client.post(
        "/api/v1/seller/treasury-sweep",
        json={"demo": True, "seed": 42, "shop_name": "API Treasury Co", "as_of_date": "2026-12-07"},
    )
    assert r.status_code == 200, r.text
    tr = r.json()
    assert tr["schema_version"] == "treasury-1.0"
    assert tr["shop_name"] == "API Treasury Co"
    assert tr["as_of_date"] == "2026-12-07"
    assert tr["status"] == "FDIC_RISK_CRITICAL"
    assert tr["sweep_conservation_verified"] is True
    assert tr["transfer_conservation_verified"] is True
    assert tr["fdic_compliance_verified"] is True
    assert tr["liquidity_floor_verified"] is True
    assert tr["journal_balanced"] is True
    assert tr["pre_sweep_summary"]["total_cash_usd"] == 1_450_000.0
    assert tr["pre_sweep_summary"]["uninsured_exposure_usd"] == 800_000.0
    assert tr["post_sweep_summary"]["uninsured_exposure_usd"] == 0.0
    assert tr["post_sweep_summary"]["incremental_gross_yield_usd"] == 53_114.92
    assert tr["post_sweep_summary"]["state_tax_saved_usd"] == 5_421.9
    assert tr["total_debits_usd"] == tr["total_credits_usd"] == 1_250_000.0
    assert len(tr["treasury_merkle_root"]) == 64

    # 2) Tax rate overrides (0% state tax -> state_tax_saved_usd == 0)
    r_tx = api_client.post(
        "/api/v1/seller/treasury-sweep",
        json={"demo": True, "state_tax_rate_pct": 0.0, "federal_tax_rate_pct": 21.0},
    )
    assert r_tx.status_code == 200, r_tx.text
    tx = r_tx.json()
    assert tx["policy"]["state_tax_rate_pct"] == 0.0
    assert tx["policy"]["federal_tax_rate_pct"] == 21.0
    assert tx["post_sweep_summary"]["state_tax_saved_usd"] == 0.0
    assert tx["sweep_conservation_verified"] is True

    # 3) Custom treasury_payload enforces demo=False and preserves embedded metadata
    custom_payload = demo_treasury_sweep_payload()
    custom_payload["shop_name"] = "Custom API Treasury"
    custom_payload["as_of_date"] = "2027-01-15"
    custom_payload["accounts"] = [custom_payload["accounts"][2]]  # $150k insured
    r_custom = api_client.post(
        "/api/v1/seller/treasury-sweep",
        json={"treasury_payload": custom_payload},
    )
    assert r_custom.status_code == 200, r_custom.text
    cu = r_custom.json()
    assert cu["shop_name"] == "Custom API Treasury"
    assert cu["as_of_date"] == "2027-01-15"
    assert cu["pre_sweep_summary"]["total_cash_usd"] == 150_000.0
    assert cu["pre_sweep_summary"]["uninsured_exposure_usd"] == 0.0
    assert cu["sweep_conservation_verified"] is True
    assert cu["fdic_compliance_verified"] is True
    assert cu["journal_balanced"] is True

    # 4) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Corporate Treasury, FDIC Sweep & T-Bill Yield Ladder"),
        ("terminal", "OMNI-ONE CORPORATE TREASURY, FDIC SWEEP & T-BILL LADDER"),
    ):
        rf = api_client.post(
            "/api/v1/seller/treasury-sweep",
            json={"demo": True, "format": fmt},
        )
        assert rf.status_code == 200, rf.text
        df = rf.json()
        assert df["format"] == fmt and marker in df["rendered"]

    # 5) Strict 400/422 validation + 20-counter invariant
    for bad_payload in (
        {"demo": False},
        {"demo": "yes"},
        {"demo": True, "seed": True},
        {"demo": True, "shop_name": 123},
        {"demo": True, "as_of_date": "2026-13-45"},
        {"demo": True, "state_tax_rate_pct": True},
        {"demo": True, "state_tax_rate_pct": -1.0},
        {"demo": True, "federal_tax_rate_pct": 99.0},
        {"demo": True, "format": "xml"},
        {"treasury_payload": "not-a-dict"},
        {"treasury_payload": {"accounts": "not-a-list"}},
    ):
        r_bad = api_client.post("/api/v1/seller/treasury-sweep", json=bad_payload)
        assert r_bad.status_code == 400, (bad_payload, r_bad.status_code, r_bad.text)

    r_422 = api_client.post("/api/v1/seller/treasury-sweep", json=["not-a-dict"])
    assert r_422.status_code == 422
    assert len(COUNTERS) == 20


def test_api_seller_inventory_costing_demo_custom_params_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/inventory-costing supports demo, reporting_method/tax overrides, custom payloads, formats, 400/422 errors & counter invariant."""
    from omni_one.packs.inventory_costing import demo_inventory_costing_payload

    # 1) Default demo (FIFO)
    r = api_client.post(
        "/api/v1/seller/inventory-costing",
        json={"demo": True, "seed": 42, "shop_name": "API Coffee Co", "period": "2026-Q4"},
    )
    assert r.status_code == 200, r.text
    iv = r.json()
    assert iv["schema_version"] == "invcost-1.0"
    assert iv["shop_name"] == "API Coffee Co"
    assert iv["period"] == "2026-Q4"
    assert iv["reporting_method"] == "FIFO"
    assert iv["status"] == "WRITEDOWN_ACTION_REQUIRED"
    assert iv["gafs_conservation_verified"] is True
    assert iv["unit_conservation_verified"] is True
    assert iv["lifo_reserve_verified"] is True
    assert iv["lcnrv_conservation_verified"] is True
    assert iv["journal_balanced"] is True
    assert iv["reporting_summary"]["gafs_usd"] == 40_060.0
    assert iv["reporting_summary"]["cogs_usd"] == 23_700.0
    assert iv["reporting_summary"]["lcnrv_writedown_usd"] == 1_200.0
    assert iv["reporting_summary"]["net_ending_inventory_usd"] == 15_160.0
    assert iv["lifo_reserve_usd"] == 1_895.0
    assert iv["lifo_tax_shield_usd"] == 473.75
    assert iv["total_debits_usd"] == iv["total_credits_usd"] == 24_900.0
    assert len(iv["invcost_merkle_root"]) == 64

    # 2) LIFO and WEIGHTED_AVERAGE overrides
    r_lifo = api_client.post(
        "/api/v1/seller/inventory-costing",
        json={"demo": True, "reporting_method": "LIFO", "marginal_tax_rate_pct": 30.0},
    )
    assert r_lifo.status_code == 200, r_lifo.text
    lv = r_lifo.json()
    assert lv["reporting_method"] == "LIFO"
    assert lv["reporting_summary"]["cogs_usd"] == 25_595.0
    assert lv["reporting_summary"]["lcnrv_writedown_usd"] == 800.0
    assert lv["lifo_tax_shield_usd"] == 568.5

    r_wac = api_client.post(
        "/api/v1/seller/inventory-costing",
        json={"demo": True, "reporting_method": "WEIGHTED_AVERAGE"},
    )
    assert r_wac.status_code == 200, r_wac.text
    wv = r_wac.json()
    assert wv["reporting_method"] == "WEIGHTED_AVERAGE"
    assert wv["reporting_summary"]["cogs_usd"] == 24_607.37
    assert wv["gafs_conservation_verified"] is True

    # 3) Custom costing_payload enforces demo=False & preserves embedded metadata
    custom_payload = demo_inventory_costing_payload()
    custom_payload["shop_name"] = "Custom API Costing"
    custom_payload["period"] = "2027-Q1"
    custom_payload["skus"] = [custom_payload["skus"][0]]
    r_custom = api_client.post(
        "/api/v1/seller/inventory-costing",
        json={"costing_payload": custom_payload},
    )
    assert r_custom.status_code == 200, r_custom.text
    cu = r_custom.json()
    assert cu["shop_name"] == "Custom API Costing"
    assert cu["period"] == "2027-Q1"
    assert cu["status"] == "AUDIT_READY"
    assert cu["reporting_summary"]["sku_count"] == 1
    assert cu["gafs_conservation_verified"] is True
    assert cu["unit_conservation_verified"] is True
    assert cu["lifo_reserve_verified"] is True
    assert cu["lcnrv_conservation_verified"] is True
    assert cu["journal_balanced"] is True

    # 4) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One ASC 330 Inventory Valuation & COGS Cost-Flow Audit"),
        ("terminal", "OMNI-ONE ASC 330 INVENTORY VALUATION & COGS AUDIT"),
    ):
        rf = api_client.post(
            "/api/v1/seller/inventory-costing",
            json={"demo": True, "format": fmt},
        )
        assert rf.status_code == 200, rf.text
        df = rf.json()
        assert df["format"] == fmt and marker in df["rendered"]

    # 5) Strict 400/422 validation + 20-counter invariant
    for bad_payload in (
        {"demo": False},
        {"demo": "yes"},
        {"demo": True, "seed": True},
        {"demo": True, "shop_name": 123},
        {"demo": True, "period": 2026},
        {"demo": True, "reporting_method": "BOGUS"},
        {"demo": True, "marginal_tax_rate_pct": True},
        {"demo": True, "marginal_tax_rate_pct": 150.0},
        {"demo": True, "format": "xml"},
        {"costing_payload": "not-a-dict"},
        {"costing_payload": {"skus": "not-a-list"}},
    ):
        r_bad = api_client.post("/api/v1/seller/inventory-costing", json=bad_payload)
        assert r_bad.status_code == 400, (bad_payload, r_bad.status_code, r_bad.text)

    r_422 = api_client.post("/api/v1/seller/inventory-costing", json=["not-a-dict"])
    assert r_422.status_code == 422
    assert len(COUNTERS) == 20


def test_sdk_v39_treasury_sweep_and_inventory_costing_local_and_http_parity(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """OmniOneClient optimize_treasury_sweep and audit_inventory_costing achieve bit-for-bit local + HTTP parity."""
    from omni_one.packs.inventory_costing import demo_inventory_costing_payload
    from omni_one.packs.treasury_sweep import demo_treasury_sweep_payload

    local_sdk = OmniOneClient.local()
    http_sdk = OmniOneClient(base_url="http://testserver")

    def _http_post(path: str, payload: dict):
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()

    monkeypatch.setattr(http_sdk, "_post", _http_post)

    def _without_ts(obj: dict) -> dict:
        out = dict(obj)
        assert isinstance(out.pop("generated_at", None), str)
        return out

    # 1) Treasury Sweep parity (demo + tax overrides + custom payload + markdown + terminal)
    tr_local = local_sdk.optimize_treasury_sweep(
        demo=True,
        seed=42,
        shop_name="SDK Treasury Co",
        as_of_date="2026-12-07",
        state_tax_rate_pct=9.3,
        federal_tax_rate_pct=24.0,
    )
    tr_http = http_sdk.optimize_treasury_sweep(
        demo=True,
        seed=42,
        shop_name="SDK Treasury Co",
        as_of_date="2026-12-07",
        state_tax_rate_pct=9.3,
        federal_tax_rate_pct=24.0,
    )
    assert _without_ts(tr_local) == _without_ts(tr_http)
    assert tr_local["treasury_merkle_root"] == tr_http["treasury_merkle_root"]
    assert tr_local["sweep_conservation_verified"] is True
    assert tr_local["transfer_conservation_verified"] is True
    assert tr_local["fdic_compliance_verified"] is True
    assert tr_local["liquidity_floor_verified"] is True
    assert tr_local["journal_balanced"] is True

    custom_tr = demo_treasury_sweep_payload()
    custom_tr["shop_name"] = "Custom SDK Treasury"
    assert _without_ts(
        local_sdk.optimize_treasury_sweep(treasury_payload=custom_tr, demo=False)
    ) == _without_ts(
        http_sdk.optimize_treasury_sweep(treasury_payload=custom_tr, demo=False)
    )

    for fmt, marker in (
        ("markdown", "## Omni-One Corporate Treasury, FDIC Sweep & T-Bill Yield Ladder"),
        ("terminal", "OMNI-ONE CORPORATE TREASURY, FDIC SWEEP & T-BILL LADDER"),
    ):
        t_loc = local_sdk.optimize_treasury_sweep(demo=True, seed=42, format=fmt)
        t_htt = http_sdk.optimize_treasury_sweep(demo=True, seed=42, format=fmt)
        assert _without_ts(t_loc) == _without_ts(t_htt)
        assert marker in t_loc["rendered"]

    # 2) Inventory Costing parity (demo + reporting_method + tax + custom payload + markdown + terminal)
    iv_local = local_sdk.audit_inventory_costing(
        demo=True,
        seed=42,
        shop_name="SDK Coffee Co",
        period="2026-Q4",
        reporting_method="WEIGHTED_AVERAGE",
        marginal_tax_rate_pct=25.0,
    )
    iv_http = http_sdk.audit_inventory_costing(
        demo=True,
        seed=42,
        shop_name="SDK Coffee Co",
        period="2026-Q4",
        reporting_method="WEIGHTED_AVERAGE",
        marginal_tax_rate_pct=25.0,
    )
    assert _without_ts(iv_local) == _without_ts(iv_http)
    assert iv_local["invcost_merkle_root"] == iv_http["invcost_merkle_root"]
    assert iv_local["gafs_conservation_verified"] is True
    assert iv_local["unit_conservation_verified"] is True
    assert iv_local["lifo_reserve_verified"] is True
    assert iv_local["lcnrv_conservation_verified"] is True
    assert iv_local["journal_balanced"] is True

    custom_iv = demo_inventory_costing_payload()
    custom_iv["shop_name"] = "Custom SDK Costing"
    custom_iv["period"] = "2027-Q1"
    assert _without_ts(
        local_sdk.audit_inventory_costing(costing_payload=custom_iv, demo=False)
    ) == _without_ts(
        http_sdk.audit_inventory_costing(costing_payload=custom_iv, demo=False)
    )

    for fmt, marker in (
        ("markdown", "## Omni-One ASC 330 Inventory Valuation & COGS Cost-Flow Audit"),
        ("terminal", "OMNI-ONE ASC 330 INVENTORY VALUATION & COGS AUDIT"),
    ):
        i_loc = local_sdk.audit_inventory_costing(demo=True, seed=42, format=fmt)
        i_htt = http_sdk.audit_inventory_costing(demo=True, seed=42, format=fmt)
        assert _without_ts(i_loc) == _without_ts(i_htt)
        assert marker in i_loc["rendered"]


def test_api_seller_tax_provision_demo_custom_params_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/tax-provision supports demo, rate overrides, custom payloads, shorthand, formats, 400/422 errors & counter invariant."""
    from omni_one.api.routes.seller_sidecars import TaxProvisionRequest
    from omni_one.packs.tax_provision import demo_tax_provision_payload

    assert hasattr(TaxProvisionRequest, "from_payload")

    # 1) Default demo
    r = api_client.post(
        "/api/v1/seller/tax-provision",
        json={"demo": True, "seed": 42, "shop_name": "API Tax Corp", "tax_year": 2026},
    )
    assert r.status_code == 200, r.text
    tp = r.json()
    assert tp["schema_version"] == "taxprov-1.0"
    assert tp["shop_name"] == "API Tax Corp"
    assert tp["tax_year"] == 2026
    assert tp["status"] == "ESTIMATED_PAYMENT_DUE"
    assert tp["m1_bridge_verified"] is True
    assert tp["provision_conservation_verified"] is True
    assert tp["etr_reconciliation_verified"] is True
    assert tp["quarterly_schedule_verified"] is True
    assert tp["journal_balanced"] is True
    assert tp["provision_summary"]["pre_tax_book_income_usd"] == 850_000.0
    assert tp["provision_summary"]["taxable_income_usd"] == 840_000.0
    assert tp["provision_summary"]["federal_taxable_income_usd"] == 785_400.0
    assert tp["provision_summary"]["total_tax_provision_usd"] == 188_267.75
    assert tp["provision_summary"]["effective_tax_rate_pct"] == 22.15
    assert tp["rd_credit_detail"]["gross_credit_usd"] == 37_800.0
    assert tp["total_debits_usd"] == tp["total_credits_usd"] == 213_096.0
    assert len(tp["taxprov_merkle_root"]) == 64

    # 2) Explicit federal & state statutory rate overrides
    r_ov = api_client.post(
        "/api/v1/seller/tax-provision",
        json={"demo": True, "federal_rate_pct": 21.0, "state_rate_pct": 0.0},
    )
    assert r_ov.status_code == 200, r_ov.text
    ov = r_ov.json()
    assert ov["provision_summary"]["blended_state_rate_pct"] == 0.0
    assert ov["provision_summary"]["current_state_tax_usd"] == 0.0
    assert ov["etr_reconciliation_verified"] is True
    assert ov["journal_balanced"] is True

    # 3) Custom tax_payload enforces demo=False & preserves embedded metadata
    custom_payload = demo_tax_provision_payload()
    custom_payload["shop_name"] = "Custom API Tax Corp"
    custom_payload["tax_year"] = 2027
    custom_payload["pre_tax_book_income_usd"] = 500_000.0
    r_custom = api_client.post(
        "/api/v1/seller/tax-provision",
        json={"tax_payload": custom_payload, "demo": True},
    )
    assert r_custom.status_code == 200, r_custom.text
    cu = r_custom.json()
    assert cu["shop_name"] == "Custom API Tax Corp"
    assert cu["tax_year"] == 2027
    assert cu["provision_summary"]["pre_tax_book_income_usd"] == 500_000.0
    assert cu["m1_bridge_verified"] is True
    assert cu["provision_conservation_verified"] is True
    assert cu["etr_reconciliation_verified"] is True
    assert cu["quarterly_schedule_verified"] is True
    assert cu["journal_balanced"] is True

    # 4) Top-level pre_tax_book_income_usd shorthand enforces demo=False
    r_short = api_client.post(
        "/api/v1/seller/tax-provision",
        json={
            "shop_name": "Shorthand API Tax",
            "tax_year": 2027,
            "pre_tax_book_income_usd": 300_000.0,
            "state_rate_pct": 5.0,
        },
    )
    assert r_short.status_code == 200, r_short.text
    sh = r_short.json()
    assert sh["shop_name"] == "Shorthand API Tax"
    assert sh["provision_summary"]["pre_tax_book_income_usd"] == 300_000.0
    assert sh["m1_bridge_verified"] is True
    assert sh["journal_balanced"] is True

    # 5) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One ASC 740 Corporate Tax Provision"),
        ("terminal", "OMNI-ONE ASC 740 CORPORATE TAX PROVISION & R&D CREDIT"),
    ):
        rf = api_client.post(
            "/api/v1/seller/tax-provision",
            json={"demo": True, "format": fmt},
        )
        assert rf.status_code == 200, rf.text
        df = rf.json()
        assert df["format"] == fmt and marker in df["rendered"]

    # 6) Strict 400/422 validation + 20-counter invariant
    for bad_payload in (
        {"demo": False},
        {"demo": "yes"},
        {"demo": True, "seed": True},
        {"demo": True, "shop_name": 123},
        {"demo": True, "tax_year": True},
        {"demo": True, "tax_year": "2026"},
        {"demo": True, "tax_year": 1800},
        {"demo": True, "federal_rate_pct": True},
        {"demo": True, "federal_rate_pct": 120.0},
        {"demo": True, "state_rate_pct": -1.0},
        {"demo": True, "format": "xml"},
        {"tax_payload": "not-a-dict"},
        {"tax_payload": {"pre_tax_book_income_usd": "bad"}},
    ):
        r_bad = api_client.post("/api/v1/seller/tax-provision", json=bad_payload)
        assert r_bad.status_code == 400, (bad_payload, r_bad.status_code, r_bad.text)

    r_422 = api_client.post("/api/v1/seller/tax-provision", json=["not-a-dict"])
    assert r_422.status_code == 422
    assert len(COUNTERS) == 20


def test_api_seller_board_pack_demo_custom_params_html_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/board-pack supports demo, include_html, custom payloads, html/markdown/terminal formats, strict CSP, 400/422 errors & counter invariant."""
    from omni_one.api.routes.seller_sidecars import BoardPackRequest
    from omni_one.packs.board_pack import (
        demo_board_pack_payload,
        verify_board_pack_merkle_chain,
    )

    assert hasattr(BoardPackRequest, "from_payload")

    # 1) Default demo (include_html=True)
    r = api_client.post(
        "/api/v1/seller/board-pack",
        json={
            "demo": True,
            "seed": 42,
            "company_name": "API Holdings Inc.",
            "quarter": "2026-Q4",
            "prepared_for": "Board & Audit Committee",
            "include_html": True,
        },
    )
    assert r.status_code == 200, r.text
    bp = r.json()
    assert bp["schema_version"] == "boardpack-1.0"
    assert bp["company_name"] == "API Holdings Inc."
    assert bp["quarter"] == "2026-Q4"
    assert bp["prepared_for"] == "Board & Audit Committee"
    assert bp["pillar_count"] == 8
    assert bp["governance_score"] == 63
    assert bp["governance_grade"] == "D"
    assert bp["all_subengines_verified"] is True
    assert bp["merkle_chain_verified"] is True
    assert bp["governance_score_valid"] is True
    assert bp["strict_csp_html_verified"] is True
    assert "default-src 'none'" in bp["rendered_html"]
    assert len(bp["board_pack_merkle_root"]) == 64
    assert verify_board_pack_merkle_chain(bp)["verified"] is True

    # 2) include_html=False omits HTML
    r_nohtml = api_client.post(
        "/api/v1/seller/board-pack",
        json={"demo": True, "include_html": False},
    )
    assert r_nohtml.status_code == 200, r_nohtml.text
    nh = r_nohtml.json()
    assert nh["rendered_html"] == ""
    assert nh["merkle_chain_verified"] is True

    # 3) Custom board_payload enforces demo=False & preserves embedded metadata
    custom_payload = demo_board_pack_payload()
    custom_payload["company_name"] = "Custom API Board Corp"
    custom_payload["quarter"] = "2027-Q1"
    custom_payload["engine_inputs"]["treasury_sweep"]["accounts"] = [
        custom_payload["engine_inputs"]["treasury_sweep"]["accounts"][2]
    ]
    r_custom = api_client.post(
        "/api/v1/seller/board-pack",
        json={"board_payload": custom_payload, "demo": True, "include_html": False},
    )
    assert r_custom.status_code == 200, r_custom.text
    cu = r_custom.json()
    assert cu["company_name"] == "Custom API Board Corp"
    assert cu["quarter"] == "2027-Q1"
    assert cu["executive_kpis"]["treasury_total_cash_usd"] == 150_000.0
    assert cu["all_subengines_verified"] is True
    assert cu["merkle_chain_verified"] is True

    # 4) Top-level engine_inputs shorthand enforces demo=False
    r_short = api_client.post(
        "/api/v1/seller/board-pack",
        json={
            "company_name": "Shorthand API Board",
            "quarter": "2027-Q2",
            "engine_inputs": {"treasury_sweep": custom_payload["engine_inputs"]["treasury_sweep"]},
            "include_html": False,
        },
    )
    assert r_short.status_code == 200, r_short.text
    sh = r_short.json()
    assert sh["company_name"] == "Shorthand API Board"
    assert sh["executive_kpis"]["treasury_total_cash_usd"] == 150_000.0
    assert sh["merkle_chain_verified"] is True

    # 5) HTML response enforces strict CSP + X-Board-Pack-Merkle-Root
    r_html = api_client.post(
        "/api/v1/seller/board-pack",
        json={"demo": True, "format": "html"},
    )
    assert r_html.status_code == 200
    assert "text/html" in r_html.headers.get("content-type", "")
    assert "default-src 'none'" in r_html.headers.get("content-security-policy", "")
    assert len(r_html.headers.get("x-board-pack-merkle-root", "")) == 64
    assert "<!DOCTYPE html>" in r_html.text

    # 6) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Executive Board Pack"),
        ("terminal", "OMNI-ONE 8-ENGINE BOARD PACK & MERKLE-OF-MERKLES GOVERNANCE"),
    ):
        rf = api_client.post(
            "/api/v1/seller/board-pack",
            json={"demo": True, "format": fmt, "include_html": False},
        )
        assert rf.status_code == 200, rf.text
        df = rf.json()
        assert df["format"] == fmt and marker in df["rendered"]

    # 7) Strict 400/422 validation + 20-counter invariant
    for bad_payload in (
        {"demo": False},
        {"demo": "yes"},
        {"demo": True, "seed": True},
        {"demo": True, "company_name": 123},
        {"demo": True, "quarter": "   "},
        {"demo": True, "prepared_for": 999},
        {"demo": True, "include_html": "yes"},
        {"demo": True, "format": "xml"},
        {"board_payload": "not-a-dict"},
        {"engine_inputs": "not-a-dict"},
        {"engine_inputs": {"unknown_engine": {}}},
    ):
        r_bad = api_client.post("/api/v1/seller/board-pack", json=bad_payload)
        assert r_bad.status_code == 400, (bad_payload, r_bad.status_code, r_bad.text)

    r_422 = api_client.post("/api/v1/seller/board-pack", json=["not-a-dict"])
    assert r_422.status_code == 422
    assert len(COUNTERS) == 20


def test_sdk_v40_tax_provision_and_board_pack_local_and_http_parity(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """OmniOneClient compute_tax_provision and generate_board_pack achieve bit-for-bit local + HTTP parity."""
    from omni_one.packs.board_pack import demo_board_pack_payload
    from omni_one.packs.tax_provision import demo_tax_provision_payload

    local_sdk = OmniOneClient.local()
    http_sdk = OmniOneClient(base_url="http://testserver")

    def _http_post(path: str, payload: dict):
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()

    def _http_post_text(path: str, payload: dict) -> str:
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.text

    monkeypatch.setattr(http_sdk, "_post", _http_post)
    monkeypatch.setattr(http_sdk, "_post_text", _http_post_text)

    def _without_ts(obj: dict) -> dict:
        out = dict(obj)
        assert isinstance(out.pop("generated_at", None), str)
        return out

    # 1) Tax Provision parity (demo + rate overrides + custom payload + markdown + terminal)
    tp_local = local_sdk.compute_tax_provision(
        demo=True,
        seed=42,
        shop_name="SDK Tax Corp",
        tax_year=2026,
        federal_rate_pct=21.0,
        state_rate_pct=6.5,
    )
    tp_http = http_sdk.compute_tax_provision(
        demo=True,
        seed=42,
        shop_name="SDK Tax Corp",
        tax_year=2026,
        federal_rate_pct=21.0,
        state_rate_pct=6.5,
    )
    assert _without_ts(tp_local) == _without_ts(tp_http)
    assert tp_local["taxprov_merkle_root"] == tp_http["taxprov_merkle_root"]
    assert tp_local["m1_bridge_verified"] is True
    assert tp_local["provision_conservation_verified"] is True
    assert tp_local["etr_reconciliation_verified"] is True
    assert tp_local["quarterly_schedule_verified"] is True
    assert tp_local["journal_balanced"] is True

    custom_tp = demo_tax_provision_payload()
    custom_tp["shop_name"] = "Custom SDK Tax Corp"
    custom_tp["tax_year"] = 2027
    assert _without_ts(
        local_sdk.compute_tax_provision(tax_payload=custom_tp, demo=False)
    ) == _without_ts(
        http_sdk.compute_tax_provision(tax_payload=custom_tp, demo=False)
    )

    for fmt, marker in (
        ("markdown", "## Omni-One ASC 740 Corporate Tax Provision"),
        ("terminal", "OMNI-ONE ASC 740 CORPORATE TAX PROVISION & R&D CREDIT"),
    ):
        t_loc = local_sdk.compute_tax_provision(demo=True, seed=42, format=fmt)
        t_htt = http_sdk.compute_tax_provision(demo=True, seed=42, format=fmt)
        assert _without_ts(t_loc) == _without_ts(t_htt)
        assert marker in t_loc["rendered"]

    # 2) Board Pack parity (demo + include_html + custom payload + markdown + terminal + html)
    bp_local = local_sdk.generate_board_pack(
        demo=True,
        seed=42,
        company_name="SDK Holdings Inc.",
        quarter="2026-Q4",
        prepared_for="Board of Directors",
        include_html=True,
    )
    bp_http = http_sdk.generate_board_pack(
        demo=True,
        seed=42,
        company_name="SDK Holdings Inc.",
        quarter="2026-Q4",
        prepared_for="Board of Directors",
        include_html=True,
    )
    assert isinstance(bp_local, dict) and isinstance(bp_http, dict)
    assert _without_ts(bp_local) == _without_ts(bp_http)
    assert bp_local["board_pack_merkle_root"] == bp_http["board_pack_merkle_root"]
    assert bp_local["all_subengines_verified"] is True
    assert bp_local["merkle_chain_verified"] is True
    assert bp_local["governance_score_valid"] is True
    assert bp_local["strict_csp_html_verified"] is True

    custom_bp = demo_board_pack_payload()
    custom_bp["company_name"] = "Custom SDK Board Corp"
    custom_bp["quarter"] = "2027-Q1"
    cbp_loc = local_sdk.generate_board_pack(board_payload=custom_bp, demo=False, include_html=False)
    cbp_htt = http_sdk.generate_board_pack(board_payload=custom_bp, demo=False, include_html=False)
    assert isinstance(cbp_loc, dict) and isinstance(cbp_htt, dict)
    assert _without_ts(cbp_loc) == _without_ts(cbp_htt)

    for fmt, marker in (
        ("markdown", "## Omni-One Executive Board Pack"),
        ("terminal", "OMNI-ONE 8-ENGINE BOARD PACK & MERKLE-OF-MERKLES GOVERNANCE"),
    ):
        b_loc = local_sdk.generate_board_pack(demo=True, seed=42, include_html=False, format=fmt)
        b_htt = http_sdk.generate_board_pack(demo=True, seed=42, include_html=False, format=fmt)
        assert isinstance(b_loc, dict) and isinstance(b_htt, dict)
        assert _without_ts(b_loc) == _without_ts(b_htt)
        assert marker in b_loc["rendered"]

    html_loc = local_sdk.generate_board_pack(demo=True, seed=42, format="html")
    html_htt = http_sdk.generate_board_pack(demo=True, seed=42, format="html")
    assert isinstance(html_loc, str) and isinstance(html_htt, str)
    assert html_loc == html_htt
    assert "default-src 'none'" in html_loc


def test_api_seller_lease_accounting_demo_custom_params_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/lease-accounting supports demo, report_month_index, custom payload, leases shorthand, formats, 400/422 errors & counter invariant."""
    from omni_one.api.routes.seller_sidecars import LeaseAccountingRequest
    from omni_one.packs.lease_accounting import demo_lease_accounting_payload

    assert hasattr(LeaseAccountingRequest, "from_payload")

    # 1) Default demo
    r = api_client.post(
        "/api/v1/seller/lease-accounting",
        json={
            "demo": True,
            "seed": 42,
            "shop_name": "API Lease Corp",
            "as_of_period": "2026-12",
            "report_month_index": 1,
        },
    )
    assert r.status_code == 200, r.text
    la = r.json()
    assert la["schema_version"] == "lease842-1.0"
    assert la["shop_name"] == "API Lease Corp"
    assert la["as_of_period"] == "2026-12"
    assert la["report_month_index"] == 1
    assert la["status"] == "ASC842_COMPLIANT"
    assert la["liability_conservation_verified"] is True
    assert la["rou_conservation_verified"] is True
    assert la["straight_line_verified"] is True
    assert la["maturity_tieout_verified"] is True
    assert la["liability_split_verified"] is True
    assert la["journal_balanced"] is True
    ps = la["portfolio_summary"]
    assert ps["lease_count"] == 3
    assert ps["total_initial_lease_liability_usd"] == 673_584.19
    assert ps["total_initial_rou_asset_usd"] == 677_584.19
    assert ps["short_term_liability_usd"] == 222_291.41
    assert ps["long_term_liability_usd"] == 451_292.78
    assert ps["total_undiscounted_payments_usd"] == 740_289.6
    assert ps["total_imputed_interest_usd"] == 66_705.41
    assert la["total_debits_usd"] == la["total_credits_usd"] == 709_449.81
    assert len(la["lease842_merkle_root"]) == 64

    # 2) Active report_month_index override (month 13 hits 3% escalation step-up)
    r_m13 = api_client.post(
        "/api/v1/seller/lease-accounting",
        json={"demo": True, "report_month_index": 13},
    )
    assert r_m13.status_code == 200, r_m13.text
    m13 = r_m13.json()
    assert m13["report_month_index"] == 13
    assert m13["liability_conservation_verified"] is True
    assert m13["rou_conservation_verified"] is True
    assert m13["journal_balanced"] is True

    # 3) Custom lease_payload enforces demo=False & preserves embedded metadata
    custom_payload = demo_lease_accounting_payload()
    custom_payload["shop_name"] = "Custom API Lease Co"
    custom_payload["as_of_period"] = "2027-03"
    custom_payload["leases"] = [custom_payload["leases"][2]]
    r_custom = api_client.post(
        "/api/v1/seller/lease-accounting",
        json={"lease_payload": custom_payload, "demo": True},
    )
    assert r_custom.status_code == 200, r_custom.text
    cu = r_custom.json()
    assert cu["shop_name"] == "Custom API Lease Co"
    assert cu["as_of_period"] == "2027-03"
    assert cu["portfolio_summary"]["lease_count"] == 1
    assert cu["portfolio_summary"]["finance_lease_count"] == 1
    assert cu["portfolio_summary"]["total_initial_lease_liability_usd"] == 103_330.4
    assert cu["liability_conservation_verified"] is True
    assert cu["rou_conservation_verified"] is True
    assert cu["journal_balanced"] is True

    # 4) Top-level leases shorthand enforces demo=False
    r_short = api_client.post(
        "/api/v1/seller/lease-accounting",
        json={
            "demo": True,
            "shop_name": "Shorthand API Lease",
            "as_of_period": "2027-06",
            "leases": [custom_payload["leases"][0]],
        },
    )
    assert r_short.status_code == 200, r_short.text
    sh = r_short.json()
    assert sh["shop_name"] == "Shorthand API Lease"
    assert sh["as_of_period"] == "2027-06"
    assert sh["portfolio_summary"]["lease_count"] == 1
    assert sh["journal_balanced"] is True

    # 5) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One ASC 842 / IFRS 16 Lease Accounting"),
        ("terminal", "OMNI-ONE ASC 842 / IFRS 16 LEASE ACCOUNTING & FOOTNOTE AUDIT"),
    ):
        rf = api_client.post(
            "/api/v1/seller/lease-accounting",
            json={"demo": True, "format": fmt},
        )
        assert rf.status_code == 200, rf.text
        df = rf.json()
        assert df["format"] == fmt and marker in df["rendered"]

    # 6) Strict 400/422 validation + 20-counter invariant
    for bad_payload in (
        {"demo": False},
        {"demo": "yes"},
        {"demo": True, "seed": True},
        {"demo": True, "shop_name": 123},
        {"demo": True, "as_of_period": 202612},
        {"demo": True, "report_month_index": True},
        {"demo": True, "report_month_index": "1"},
        {"demo": True, "report_month_index": 0},
        {"demo": True, "report_month_index": 99},
        {"demo": True, "format": "xml"},
        {"lease_payload": "not-a-dict"},
        {"leases": "not-a-list"},
        {"lease_payload": {"leases": [{"classification": "BOGUS", "term_months": 12, "base_monthly_rent_usd": 1000, "ibr_annual_pct": 5}]}},
    ):
        r_bad = api_client.post("/api/v1/seller/lease-accounting", json=bad_payload)
        assert r_bad.status_code == 400, (bad_payload, r_bad.status_code, r_bad.text)

    r_422 = api_client.post("/api/v1/seller/lease-accounting", json=["not-a-dict"])
    assert r_422.status_code == 422
    assert len(COUNTERS) == 20


def test_api_seller_valuation_demo_custom_params_formats_and_errors(api_client: TestClient):
    """POST /api/v1/seller/valuation supports demo, WACC/growth/exit overrides, custom payload, projections shorthand, formats, 400/422 errors & counter invariant."""
    from omni_one.api.routes.seller_sidecars import ValuationRequest
    from omni_one.packs.valuation_engine import demo_valuation_payload

    assert hasattr(ValuationRequest, "from_payload")

    # 1) Default demo
    r = api_client.post(
        "/api/v1/seller/valuation",
        json={
            "demo": True,
            "seed": 42,
            "company_name": "API Val Holdings",
            "valuation_date": "2026-12-31",
        },
    )
    assert r.status_code == 200, r.text
    vl = r.json()
    assert vl["schema_version"] == "valuation-1.0"
    assert vl["company_name"] == "API Val Holdings"
    assert vl["valuation_date"] == "2026-12-31"
    assert vl["status"] == "TERMINAL_VALUE_HEAVY"
    assert vl["ufcf_conservation_verified"] is True
    assert vl["dcf_conservation_verified"] is True
    assert vl["ev_bridge_verified"] is True
    assert vl["sensitivity_monotonicity_verified"] is True
    ds = vl["dcf_summary"]
    assert ds["pv_explicit_ufcf_usd"] == 5_824_426.34
    assert ds["ev_gordon_usd"] == 22_239_234.44
    assert ds["ev_exit_mult_usd"] == 26_915_641.18
    assert ds["blended_ev_usd"] == 24_577_437.81
    assert ds["blended_equity_value_usd"] == 24_847_437.81
    assert ds["implied_share_price_usd"] == 1.4604
    assert ds["rule_of_40_score_pct"] == 50.0
    assert len(vl["football_field"]) == 5
    assert len(vl["valuation_merkle_root"]) == 64

    # 2) Explicit WACC, terminal_growth_pct & exit_ebitda_multiple overrides
    r_ov = api_client.post(
        "/api/v1/seller/valuation",
        json={
            "demo": True,
            "wacc_override_pct": 14.0,
            "terminal_growth_pct": 2.5,
            "exit_ebitda_multiple": 8.0,
        },
    )
    assert r_ov.status_code == 200, r_ov.text
    ov = r_ov.json()
    assert ov["wacc_breakdown"]["wacc_override_applied"] is True
    assert ov["wacc_breakdown"]["wacc_pct"] == 14.0
    assert ov["dcf_summary"]["terminal_growth_pct"] == 2.5
    assert ov["dcf_summary"]["exit_ebitda_multiple"] == 8.0
    assert ov["dcf_summary"]["blended_ev_usd"] < ds["blended_ev_usd"]
    assert ov["ufcf_conservation_verified"] is True
    assert ov["dcf_conservation_verified"] is True
    assert ov["ev_bridge_verified"] is True
    assert ov["sensitivity_monotonicity_verified"] is True

    # 3) Custom valuation_payload enforces demo=False & preserves embedded metadata
    custom_payload = demo_valuation_payload()
    custom_payload["company_name"] = "Custom API Val Corp"
    custom_payload["valuation_date"] = "2027-06-30"
    custom_payload["ev_bridge"]["total_debt_usd"] = 0.0
    r_custom = api_client.post(
        "/api/v1/seller/valuation",
        json={"valuation_payload": custom_payload, "demo": True},
    )
    assert r_custom.status_code == 200, r_custom.text
    cu = r_custom.json()
    assert cu["company_name"] == "Custom API Val Corp"
    assert cu["valuation_date"] == "2027-06-30"
    assert cu["dcf_summary"]["total_debt_usd"] == 0.0
    assert cu["ev_bridge_verified"] is True
    assert cu["sensitivity_monotonicity_verified"] is True

    # 4) Top-level projections shorthand enforces demo=False
    r_short = api_client.post(
        "/api/v1/seller/valuation",
        json={
            "demo": True,
            "company_name": "Shorthand API Val",
            "valuation_date": "2027-03-31",
            "ltm_revenue_usd": custom_payload["ltm_revenue_usd"],
            "ltm_ebitda_usd": custom_payload["ltm_ebitda_usd"],
            "ltm_sde_usd": custom_payload["ltm_sde_usd"],
            "projections": custom_payload["projections"],
            "wacc_inputs": custom_payload["wacc_inputs"],
            "terminal_value_inputs": custom_payload["terminal_value_inputs"],
            "ev_bridge": custom_payload["ev_bridge"],
        },
    )
    assert r_short.status_code == 200, r_short.text
    sh = r_short.json()
    assert sh["company_name"] == "Shorthand API Val"
    assert sh["valuation_date"] == "2027-03-31"
    assert sh["ev_bridge_verified"] is True
    assert sh["dcf_conservation_verified"] is True

    # 5) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One M&A & Fundraising Valuation Report"),
        ("terminal", "OMNI-ONE 5-YEAR CAPM/WACC DCF & COMPS VALUATION ENGINE"),
    ):
        rf = api_client.post(
            "/api/v1/seller/valuation",
            json={"demo": True, "format": fmt},
        )
        assert rf.status_code == 200, rf.text
        df = rf.json()
        assert df["format"] == fmt and marker in df["rendered"]

    # 6) Strict 400/422 validation + 20-counter invariant
    for bad_payload in (
        {"demo": False},
        {"demo": "yes"},
        {"demo": True, "seed": True},
        {"demo": True, "company_name": 123},
        {"demo": True, "valuation_date": "not-a-date"},
        {"demo": True, "wacc_override_pct": True},
        {"demo": True, "wacc_override_pct": 2.0, "terminal_growth_pct": 3.0},
        {"demo": True, "terminal_growth_pct": -1.0},
        {"demo": True, "exit_ebitda_multiple": -2.0},
        {"demo": True, "format": "xml"},
        {"valuation_payload": "not-a-dict"},
        {"projections": "not-a-list"},
    ):
        r_bad = api_client.post("/api/v1/seller/valuation", json=bad_payload)
        assert r_bad.status_code == 400, (bad_payload, r_bad.status_code, r_bad.text)

    r_422 = api_client.post("/api/v1/seller/valuation", json=["not-a-dict"])
    assert r_422.status_code == 422
    assert len(COUNTERS) == 20


def test_sdk_v41_lease_accounting_and_valuation_local_and_http_parity(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    """OmniOneClient audit_leases and run_valuation achieve bit-for-bit local + HTTP parity."""
    from omni_one.packs.lease_accounting import demo_lease_accounting_payload
    from omni_one.packs.valuation_engine import demo_valuation_payload

    local_sdk = OmniOneClient.local()
    http_sdk = OmniOneClient(base_url="http://testserver")

    def _http_post(path: str, payload: dict):
        resp = api_client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()

    monkeypatch.setattr(http_sdk, "_post", _http_post)

    def _without_ts(obj: dict) -> dict:
        out = dict(obj)
        assert isinstance(out.pop("generated_at", None), str)
        return out

    # 1) Lease Accounting parity (demo + report_month_index + custom payload + markdown + terminal)
    la_local = local_sdk.audit_leases(
        demo=True,
        seed=42,
        shop_name="SDK Lease Corp",
        as_of_period="2026-12",
        report_month_index=13,
    )
    la_http = http_sdk.audit_leases(
        demo=True,
        seed=42,
        shop_name="SDK Lease Corp",
        as_of_period="2026-12",
        report_month_index=13,
    )
    assert _without_ts(la_local) == _without_ts(la_http)
    assert la_local["lease842_merkle_root"] == la_http["lease842_merkle_root"]
    assert la_local["liability_conservation_verified"] is True
    assert la_local["rou_conservation_verified"] is True
    assert la_local["straight_line_verified"] is True
    assert la_local["maturity_tieout_verified"] is True
    assert la_local["liability_split_verified"] is True
    assert la_local["journal_balanced"] is True

    custom_la = demo_lease_accounting_payload()
    custom_la["shop_name"] = "Custom SDK Lease Corp"
    custom_la["as_of_period"] = "2027-01"
    assert _without_ts(
        local_sdk.audit_leases(lease_payload=custom_la, demo=False)
    ) == _without_ts(
        http_sdk.audit_leases(lease_payload=custom_la, demo=False)
    )

    for fmt, marker in (
        ("markdown", "## Omni-One ASC 842 / IFRS 16 Lease Accounting"),
        ("terminal", "OMNI-ONE ASC 842 / IFRS 16 LEASE ACCOUNTING & FOOTNOTE AUDIT"),
    ):
        l_loc = local_sdk.audit_leases(demo=True, seed=42, format=fmt)
        l_htt = http_sdk.audit_leases(demo=True, seed=42, format=fmt)
        assert _without_ts(l_loc) == _without_ts(l_htt)
        assert marker in l_loc["rendered"]

    # 2) Valuation Engine parity (demo + overrides + custom payload + markdown + terminal)
    vl_local = local_sdk.run_valuation(
        demo=True,
        seed=42,
        company_name="SDK Val Holdings",
        valuation_date="2026-12-31",
        wacc_override_pct=13.5,
        terminal_growth_pct=2.75,
        exit_ebitda_multiple=9.5,
    )
    vl_http = http_sdk.run_valuation(
        demo=True,
        seed=42,
        company_name="SDK Val Holdings",
        valuation_date="2026-12-31",
        wacc_override_pct=13.5,
        terminal_growth_pct=2.75,
        exit_ebitda_multiple=9.5,
    )
    assert _without_ts(vl_local) == _without_ts(vl_http)
    assert vl_local["valuation_merkle_root"] == vl_http["valuation_merkle_root"]
    assert vl_local["ufcf_conservation_verified"] is True
    assert vl_local["dcf_conservation_verified"] is True
    assert vl_local["ev_bridge_verified"] is True
    assert vl_local["sensitivity_monotonicity_verified"] is True

    custom_vl = demo_valuation_payload()
    custom_vl["company_name"] = "Custom SDK Val Corp"
    custom_vl["valuation_date"] = "2027-06-30"
    assert _without_ts(
        local_sdk.run_valuation(valuation_payload=custom_vl, demo=False)
    ) == _without_ts(
        http_sdk.run_valuation(valuation_payload=custom_vl, demo=False)
    )

    for fmt, marker in (
        ("markdown", "## Omni-One M&A & Fundraising Valuation Report"),
        ("terminal", "OMNI-ONE 5-YEAR CAPM/WACC DCF & COMPS VALUATION ENGINE"),
    ):
        v_loc = local_sdk.run_valuation(demo=True, seed=42, format=fmt)
        v_htt = http_sdk.run_valuation(demo=True, seed=42, format=fmt)
        assert _without_ts(v_loc) == _without_ts(v_htt)
        assert marker in v_loc["rendered"]

    # 3) SDK client-side input validation errors
    with pytest.raises(ValueError):
        local_sdk.audit_leases(demo=False)
    bad_lease_kwargs: dict[str, object] = {"demo": True, "report_month_index": True}
    with pytest.raises(ValueError):
        local_sdk.audit_leases(**bad_lease_kwargs)  # noqa: B017
    with pytest.raises(ValueError):
        local_sdk.run_valuation(demo=False)
    with pytest.raises(ValueError):
        local_sdk.run_valuation(demo=True, wacc_override_pct=float("nan"))





