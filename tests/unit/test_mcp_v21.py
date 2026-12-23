"""Comprehensive unit tests for Omni-One MCP Server v2.1–v3.7."""
from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

import omni_one.infra.store as store_mod
import omni_one.mcp_server as mcp


@pytest.fixture(autouse=True)
def _isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Isolate LocalStore / ActionChecklist / CloseMemory state per test."""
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


def test_mcp_62_tools_and_explicit_schemas():
    """All 62 tools are registered and every single one has an explicit valid inputSchema."""
    assert len(mcp.TOOLS) == 62
    assert set(mcp.TOOLS) == set(mcp.TOOL_SCHEMAS)

    resp = mcp.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert resp is not None
    tools = resp["result"]["tools"]
    assert len(tools) == 62
    expected_new = {
        "prove_claim",
        "tax_cash_reserve",
        "morning_digest",
        "action_checklist",
        "accounting_ledger",
        "diff_closes",
        "audit_packet",
        "fx_normalize",
        "margin_sentinel",
        "notify_payload",
        "fee_audit",
        "portfolio_consolidate",
        "cash_runway",
        "cohort_ltv",
        "tax_season",
        "pricing_optimizer",
        "landed_cost",
        "dead_stock",
        "ad_roas",
        "cfo_brief",
        "subscriptions",
        "nexus",
        "payouts",
        "chargebacks",
        "statements",
        "rebalance",
        "ar_aging",
        "promo_audit",
        "budget_variance",
        "suppliers",
        "payroll",
        "shipping_audit",
        "cap_table",
        "intercompany",
        "debt_covenants",
        "rev_rec",
        "treasury_sweep",
        "inventory_costing",
        "tax_provision",
        "board_pack",
        "lease_accounting",
        "valuation",
    }
    assert expected_new <= {t["name"] for t in tools}

    for tool in tools:
        assert isinstance(tool["description"], str) and len(tool["description"]) >= 12
        schema = tool["inputSchema"]
        assert isinstance(schema, dict)
        assert schema.get("type") == "object"
        assert isinstance(schema.get("properties"), dict)


def test_mcp_initialize_protocol_version_negotiation():
    """Default protocolVersion is 2024-11-05; 2025-03-26 is echoed only when explicitly requested."""
    # Omitted protocolVersion -> default 2024-11-05
    r_default = mcp.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert r_default is not None
    res = r_default["result"]
    assert res["protocolVersion"] == "2024-11-05"
    assert res["serverInfo"] == {"name": "omni-one", "version": "4.1.0"}
    assert res["capabilities"] == {
        "tools": {"listChanged": False},
        "resources": {"subscribe": False, "listChanged": False},
        "prompts": {"listChanged": False},
    }

    # Explicit 2025-03-26 -> echoed
    r_2025 = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "initialize",
            "params": {"protocolVersion": "2025-03-26"},
        }
    )
    assert r_2025 is not None
    assert r_2025["result"]["protocolVersion"] == "2025-03-26"

    # Unsupported version -> fallback to 2024-11-05
    r_unknown = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "initialize",
            "params": {"protocolVersion": "1999-01-01"},
        }
    )
    assert r_unknown is not None
    assert r_unknown["result"]["protocolVersion"] == "2024-11-05"


def test_mcp_seller_close_to_verify_close_digest_parity():
    """Piping seller_close(include_full_proof=True) -> verify_close MUST verify cleanly (po_draft preserved)."""
    c_resp = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 10,
            "method": "tools/call",
            "params": {
                "name": "seller_close",
                "arguments": {"demo": True, "seed": 42, "include_full_proof": True},
            },
        }
    )
    assert c_resp is not None and c_resp["result"]["isError"] is False
    close_data = c_resp["result"]["structuredContent"]
    assert "po_draft" in close_data and len(close_data["po_draft"]) > 10
    assert "full_proof" in close_data and isinstance(close_data["full_proof"].get("claims"), list)

    v_resp = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 11,
            "method": "tools/call",
            "params": {
                "name": "verify_close",
                "arguments": {"close": close_data, "proof": close_data["full_proof"]},
            },
        }
    )
    assert v_resp is not None and v_resp["result"]["isError"] is False
    ver = v_resp["result"]["structuredContent"]
    assert ver["verified"] is True, ver
    checks = {ch["name"]: ch["ok"] for ch in ver["checks"]}
    assert checks["close_digest"] is True
    assert checks["evidence_merkle_root"] is True
    assert checks["chain_hash"] is True


def test_mcp_v21_four_new_tools_via_tools_call(tmp_path: Path):
    """prove_claim, tax_cash_reserve, morning_digest, and action_checklist work via MCP tools/call."""
    # 1) prove_claim: list_claims + single claim + HTML cert
    r_list = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 20,
            "method": "tools/call",
            "params": {"name": "prove_claim", "arguments": {"demo": True, "list_claims": True}},
        }
    )
    assert r_list is not None and r_list["result"]["isError"] is False
    listed = r_list["result"]["structuredContent"]
    assert listed["claim_count"] >= 5
    assert any(c["claim_id"] == "kpi:true_profit" for c in listed["claims"])

    r_prove = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 21,
            "method": "tools/call",
            "params": {
                "name": "prove_claim",
                "arguments": {
                    "claim_id": "kpi:true_profit",
                    "demo": True,
                    "recipient": "Community Bank",
                    "include_html": True,
                },
            },
        }
    )
    assert r_prove is not None and r_prove["result"]["isError"] is False
    disc = r_prove["result"]["structuredContent"]
    assert disc["verified"] is True
    assert disc["claim"]["claim_id"] == "kpi:true_profit"
    assert disc["claim"]["value"] == 169.09
    assert disc["recipient"] == "Community Bank"
    assert "OmniProofVerifier" in disc["html"]

    # 2) tax_cash_reserve
    r_tax = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 22,
            "method": "tools/call",
            "params": {
                "name": "tax_cash_reserve",
                "arguments": {
                    "demo": True,
                    "sales_tax_rate_pct": 8.0,
                    "income_tax_rate_pct": 25.0,
                    "cash_on_hand_usd": 500.0,
                },
            },
        }
    )
    assert r_tax is not None and r_tax["result"]["isError"] is False
    tax = r_tax["result"]["structuredContent"]
    assert tax["sales_tax_escrow_usd"] == round(274.0 * 0.08, 2)
    assert tax["income_tax_reserve_usd"] == round(169.09 * 0.25, 2)
    assert tax["owner_draw_from_cash_usd"] is not None

    # 3) morning_digest (metadata only, include_html=True, out_path allowed + traversal rejected)
    out_file = Path("/tmp") / f"mcp_digest_{tmp_path.name}.html"
    try:
        r_dig = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 23,
                "method": "tools/call",
                "params": {
                    "name": "morning_digest",
                    "arguments": {"demo": True, "out_path": str(out_file), "include_html": False},
                },
            }
        )
        assert r_dig is not None and r_dig["result"]["isError"] is False
        dig = r_dig["result"]["structuredContent"]
        assert dig["bytes"] > 1000
        assert len(dig["sha256"]) == 64
        assert "html" not in dig
        assert dig["out_path"] == str(out_file.resolve())
        assert out_file.exists() and "Omni-One Morning Brief" in out_file.read_text(encoding="utf-8")
    finally:
        out_file.unlink(missing_ok=True)

    r_dig_html = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 24,
            "method": "tools/call",
            "params": {"name": "morning_digest", "arguments": {"demo": True, "include_html": True}},
        }
    )
    assert r_dig_html is not None and r_dig_html["result"]["isError"] is False
    assert "<!DOCTYPE html>" in r_dig_html["result"]["structuredContent"]["html"]

    r_dig_bad = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 25,
            "method": "tools/call",
            "params": {"name": "morning_digest", "arguments": {"demo": True, "out_path": "/etc/evil.html"}},
        }
    )
    assert r_dig_bad is not None and r_dig_bad["result"]["isError"] is True

    # 4) action_checklist lifecycle
    shop = "mcp-ck-shop"
    r_sync = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 26,
            "method": "tools/call",
            "params": {"name": "action_checklist", "arguments": {"action": "sync_from_close", "shop": shop, "demo": True}},
        }
    )
    assert r_sync is not None and r_sync["result"]["isError"] is False
    synced = r_sync["result"]["structuredContent"]
    assert synced["open_count"] >= 2
    first_id = synced["items"][0]["item_id"]

    r_done = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 27,
            "method": "tools/call",
            "params": {
                "name": "action_checklist",
                "arguments": {"action": "mark_done", "shop": shop, "item_id": first_id, "note": "handled"},
            },
        }
    )
    assert r_done is not None and r_done["result"]["isError"] is False
    assert r_done["result"]["structuredContent"]["done_count"] == 1

    r_open = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 28,
            "method": "tools/call",
            "params": {"name": "action_checklist", "arguments": {"action": "mark_open", "shop": shop, "item_id": first_id}},
        }
    )
    assert r_open is not None and r_open["result"]["isError"] is False
    assert r_open["result"]["structuredContent"]["done_count"] == 0

    r_clear = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 29,
            "method": "tools/call",
            "params": {"name": "action_checklist", "arguments": {"action": "clear", "shop": shop}},
        }
    )
    assert r_clear is not None and r_clear["result"]["isError"] is False
    assert r_clear["result"]["structuredContent"]["open_count"] == 0


def test_mcp_resources_list_templates_and_read():
    """resources/list (39), resources/templates/list (2), resources/read for all 41 + -32002 unknown URI."""
    rl = mcp.handle_message({"jsonrpc": "2.0", "id": 30, "method": "resources/list"})
    assert rl is not None
    resources = rl["result"]["resources"]
    assert len(resources) == 39
    uris = [r["uri"] for r in resources]
    assert uris == [
        "omni://shop/latest",
        "omni://shop/checklist",
        "omni://shop/tax-reserve",
        "omni://shop/ledger",
        "omni://shop/audit-manifest",
        "omni://shop/sentinel",
        "omni://shop/fee-audit",
        "omni://portfolio/consolidated",
        "omni://shop/runway",
        "omni://shop/cohorts",
        "omni://shop/tax-season",
        "omni://shop/pricing",
        "omni://shop/landed-cost",
        "omni://shop/dead-stock",
        "omni://shop/ad-roas",
        "omni://shop/cfo-brief",
        "omni://shop/subscriptions",
        "omni://shop/nexus",
        "omni://shop/payouts",
        "omni://shop/chargebacks",
        "omni://shop/statements",
        "omni://shop/rebalance",
        "omni://shop/ar-aging",
        "omni://shop/promo-audit",
        "omni://shop/budget-variance",
        "omni://shop/suppliers",
        "omni://shop/payroll",
        "omni://shop/shipping-audit",
        "omni://shop/cap-table",
        "omni://shop/intercompany",
        "omni://shop/debt-covenants",
        "omni://shop/rev-rec",
        "omni://shop/treasury-sweep",
        "omni://shop/inventory-costing",
        "omni://shop/tax-provision",
        "omni://shop/board-pack",
        "omni://shop/lease-accounting",
        "omni://shop/valuation",
        "omni://vcp/spec",
    ]

    rt = mcp.handle_message({"jsonrpc": "2.0", "id": 31, "method": "resources/templates/list"})
    assert rt is not None
    templates = rt["result"]["resourceTemplates"]
    assert len(templates) == 2
    assert len(resources) + len(templates) == 41
    assert {t["uriTemplate"] for t in templates} == {
        "omni://shop/{shop}/history",
        "omni://shop/{shop}/claim/{claim_id}",
    }

    # Read all 37 concrete resources
    r_latest = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 32, "method": "resources/read", "params": {"uri": "omni://shop/latest"}}
    )
    assert r_latest is not None
    latest_obj = json.loads(r_latest["result"]["contents"][0]["text"])
    assert latest_obj["source"] == "demo_fallback"
    assert latest_obj["kpis"]["true_profit"] == 169.09

    r_ck = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 33, "method": "resources/read", "params": {"uri": "omni://shop/checklist"}}
    )
    assert r_ck is not None
    assert "items" in json.loads(r_ck["result"]["contents"][0]["text"])

    r_tax = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 34, "method": "resources/read", "params": {"uri": "omni://shop/tax-reserve"}}
    )
    assert r_tax is not None
    assert "safe_to_spend_from_period_usd" in json.loads(r_tax["result"]["contents"][0]["text"])

    r_ledger = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 340, "method": "resources/read", "params": {"uri": "omni://shop/ledger"}}
    )
    assert r_ledger is not None
    ledger_obj = json.loads(r_ledger["result"]["contents"][0]["text"])
    assert ledger_obj["source"] == "demo_fallback"
    assert ledger_obj["balanced"] is True
    assert ledger_obj["total_debits_cents"] == ledger_obj["total_credits_cents"] > 0
    assert ledger_obj["tax_entries_included"] is True

    # Read omni://shop/audit-manifest (deterministic CPA & SBA-lender Audit Packet manifest)
    r_audit = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 342, "method": "resources/read", "params": {"uri": "omni://shop/audit-manifest"}}
    )
    assert r_audit is not None
    audit_content = r_audit["result"]["contents"][0]
    assert audit_content["mimeType"] == "application/json"
    audit_obj = json.loads(audit_content["text"])
    assert audit_obj["packet_version"] == "omni-audit-packet-1.0"
    assert len(audit_obj["packet_merkle_root"]) == 64
    assert audit_obj["file_count"] == 12
    assert len(audit_obj["files"]) == 12
    assert audit_obj["ledger_summary"]["balanced"] is True
    assert audit_obj["ledger_summary"]["total_debits_cents"] == audit_obj["ledger_summary"]["total_credits_cents"] > 0
    assert audit_obj["manifest"]["packet_merkle_root"] == audit_obj["packet_merkle_root"]
    assert len(audit_obj["vcp"]["close_digest"]) == 64
    assert len(audit_obj["vcp"]["evidence_root"]) == 64

    # Read omni://shop/sentinel (longitudinal Margin Sentinel early warning)
    r_sentinel = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 343, "method": "resources/read", "params": {"uri": "omni://shop/sentinel"}}
    )
    assert r_sentinel is not None
    sentinel_content = r_sentinel["result"]["contents"][0]
    assert sentinel_content["mimeType"] == "application/json"
    sentinel_obj = json.loads(sentinel_content["text"])
    assert sentinel_obj["schema_version"] == "sentinel-1.0"
    assert sentinel_obj["shop"] == "demo"
    assert sentinel_obj["observations"] == 14
    assert sentinel_obj["status"] in {"ALERT", "CRITICAL"}
    assert sentinel_obj["vcp_chain"]["chain_intact"] is True
    assert len(sentinel_obj["alerts"]) >= 2

    # Read omni://shop/fee-audit (8-platform deterministic fee schedule audit)
    r_fee = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 344, "method": "resources/read", "params": {"uri": "omni://shop/fee-audit"}}
    )
    assert r_fee is not None
    fee_content = r_fee["result"]["contents"][0]
    assert fee_content["mimeType"] == "application/json"
    fee_obj = json.loads(fee_content["text"])
    assert fee_obj["schema_version"] == "fee-audit-1.0"
    assert fee_obj["status"] == "OVERCHARGED"
    assert fee_obj["total_overcharge_usd"] > 0
    assert len(fee_obj["dispute_tickets"]) >= 2

    # Read omni://portfolio/consolidated (multi-currency cross-border portfolio)
    r_port = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 345, "method": "resources/read", "params": {"uri": "omni://portfolio/consolidated"}}
    )
    assert r_port is not None
    port_content = r_port["result"]["contents"][0]
    assert port_content["mimeType"] == "application/json"
    port_obj = json.loads(port_content["text"])
    assert port_obj["schema_version"] == "portfolio-1.0"
    assert port_obj["shop_count"] == 3
    assert port_obj["identity_verified"] is True
    assert len(port_obj["portfolio_merkle_root"]) == 64
    assert port_obj["consolidated_ledger"]["balanced"] is True
    assert port_obj["verification"]["verified"] is True

    # Read omni://shop/runway (30-day working-capital cash runway)
    r_runway = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 346, "method": "resources/read", "params": {"uri": "omni://shop/runway"}}
    )
    assert r_runway is not None
    runway_content = r_runway["result"]["contents"][0]
    assert runway_content["mimeType"] == "application/json"
    runway_obj = json.loads(runway_content["text"])
    assert runway_obj["schema_version"] == "runway-1.0"
    assert runway_obj["conservation_verified"] is True
    assert runway_obj["status"] == "SQUEEZE_RISK"
    assert set(runway_obj["what_if_terms"]) == {"NET0", "SPLIT_50_50", "NET15", "NET30"}

    # Read omni://shop/cohorts (privacy-safe zero-PII customer cohorts & LTV)
    r_cohorts = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 347, "method": "resources/read", "params": {"uri": "omni://shop/cohorts"}}
    )
    assert r_cohorts is not None
    cohorts_content = r_cohorts["result"]["contents"][0]
    assert cohorts_content["mimeType"] == "application/json"
    assert "@example.com" not in cohorts_content["text"]
    cohorts_obj = json.loads(cohorts_content["text"])
    assert cohorts_obj["schema_version"] == "cohort-ltv-1.0"
    assert cohorts_obj["pii_redacted"] is True
    assert cohorts_obj["total_customers"] == 36
    assert cohorts_obj["total_orders"] == 75
    assert len(cohorts_obj["segments"]) == 6

    # Read omni://shop/tax-season (IRS 1099-K & Schedule C reconciliation)
    r_tax_season = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 348, "method": "resources/read", "params": {"uri": "omni://shop/tax-season"}}
    )
    assert r_tax_season is not None
    ts_content = r_tax_season["result"]["contents"][0]
    assert ts_content["mimeType"] == "application/json"
    ts_obj = json.loads(ts_content["text"])
    assert ts_obj["schema_version"] == "tax-season-1.0"
    assert ts_obj["reconciliation_verified"] is True
    assert ts_obj["residual_cents"] == 0
    assert ts_obj["closes_count"] == 12
    assert len(ts_obj["quarterly_vouchers"]) == 4

    # Read omni://shop/pricing (SKU pricing & bundle elasticity plan)
    r_pricing = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 349, "method": "resources/read", "params": {"uri": "omni://shop/pricing"}}
    )
    assert r_pricing is not None
    pr_content = r_pricing["result"]["contents"][0]
    assert pr_content["mimeType"] == "application/json"
    pr_obj = json.loads(pr_content["text"])
    assert pr_obj["schema_version"] == "pricing-1.0"
    assert pr_obj["source"] == "demo_fallback"
    assert pr_obj["sku_count"] >= 4
    assert pr_obj["projected_30d_profit_lift_usd"] >= 0

    # Read omni://shop/landed-cost (Landed-Cost & Tariff Margin Shield)
    r_landed = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 350, "method": "resources/read", "params": {"uri": "omni://shop/landed-cost"}}
    )
    assert r_landed is not None
    lc_content = r_landed["result"]["contents"][0]
    assert lc_content["mimeType"] == "application/json"
    lc_obj = json.loads(lc_content["text"])
    assert lc_obj["schema_version"] == "landed-cost-1.0"
    assert lc_obj["apportionment_verified"] is True
    assert lc_obj["apportionment_residual_cents"] == 0
    assert lc_obj["item_count"] == 4
    assert len(lc_obj["tariff_stress_tests"]) == 4
    assert len(lc_obj["cost_catalog_patch"]) == 4

    # Read omni://shop/dead-stock (Dead-Stock & Liquidation Markdown Plan)
    r_dead = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 351, "method": "resources/read", "params": {"uri": "omni://shop/dead-stock"}}
    )
    assert r_dead is not None
    ds_content = r_dead["result"]["contents"][0]
    assert ds_content["mimeType"] == "application/json"
    ds_obj = json.loads(ds_content["text"])
    assert ds_obj["schema_version"] == "dead-stock-1.0"
    assert ds_obj["capital_conservation_verified"] is True
    assert ds_obj["sku_count"] == 6
    assert ds_obj["dead_and_slow_capital_usd"] > 0
    assert len(ds_obj["liquidation_candidates"]) >= 2

    # Read omni://shop/ad-roas (Ad-Spend POAS & Stop-Loss Reallocation)
    r_ad = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 352, "method": "resources/read", "params": {"uri": "omni://shop/ad-roas"}}
    )
    assert r_ad is not None
    ad_content = r_ad["result"]["contents"][0]
    assert ad_content["mimeType"] == "application/json"
    ad_obj = json.loads(ad_content["text"])
    assert ad_obj["schema_version"] == "ad-roas-1.0"
    assert ad_obj["budget_conservation_verified"] is True
    assert ad_obj["campaign_count"] == 6
    assert ad_obj["projected_30d_profit_lift_usd"] > 0

    # Read omni://shop/cfo-brief (Autonomous CFO Executive Brief)
    r_cfo = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 353, "method": "resources/read", "params": {"uri": "omni://shop/cfo-brief"}}
    )
    assert r_cfo is not None
    cfo_content = r_cfo["result"]["contents"][0]
    assert cfo_content["mimeType"] == "application/json"
    cfo_obj = json.loads(cfo_content["text"])
    assert cfo_obj["schema_version"] == "cfo-brief-1.0"
    assert cfo_obj["engine_count"] == 10
    assert cfo_obj["impact_conservation_verified"] is True
    assert len(cfo_obj["cfo_brief_merkle_root"]) == 64
    assert cfo_obj["verification"]["verified"] is True

    # Read omni://shop/subscriptions (Subscription & Recurring Revenue Ledger)
    r_subs = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 354, "method": "resources/read", "params": {"uri": "omni://shop/subscriptions"}}
    )
    assert r_subs is not None
    subs_content = r_subs["result"]["contents"][0]
    assert subs_content["mimeType"] == "application/json"
    subs_obj = json.loads(subs_content["text"])
    assert subs_obj["schema_version"] == "subscriptions-1.0"
    assert subs_obj["mrr_conservation_verified"] is True
    assert subs_obj["ending_mrr_usd"] == 1066.0
    assert subs_obj["arr_usd"] == 12792.0
    assert len(subs_obj["dunning_recovery_queue"]) == 3

    # Read omni://shop/nexus (US 50-State Economic Sales-Tax Nexus Monitor)
    r_nexus = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 355, "method": "resources/read", "params": {"uri": "omni://shop/nexus"}}
    )
    assert r_nexus is not None
    nexus_content = r_nexus["result"]["contents"][0]
    assert nexus_content["mimeType"] == "application/json"
    nexus_obj = json.loads(nexus_content["text"])
    assert nexus_obj["schema_version"] == "nexus-1.0"
    assert nexus_obj["jurisdiction_count"] == 51
    assert nexus_obj["sales_conservation_verified"] is True
    assert nexus_obj["triggered_states"] == ["FL", "GA"]
    assert nexus_obj["approaching_states"] == ["WA", "PA"]

    # Read omni://shop/payouts (Multi-Processor Payout Reconciliation)
    r_payouts = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 356, "method": "resources/read", "params": {"uri": "omni://shop/payouts"}}
    )
    assert r_payouts is not None
    payouts_content = r_payouts["result"]["contents"][0]
    assert payouts_content["mimeType"] == "application/json"
    payouts_obj = json.loads(payouts_content["text"])
    assert payouts_obj["schema_version"] == "payouts-1.0"
    assert payouts_obj["reconciliation_conservation_verified"] is True
    assert payouts_obj["clearing_journal_balanced"] is True
    assert payouts_obj["batch_count"] == 5
    assert payouts_obj["total_expected_payout_usd"] == 19595.56

    # Read omni://shop/chargebacks (Chargeback VAMP/ECP & Return-Fraud Shield)
    r_cb = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 357, "method": "resources/read", "params": {"uri": "omni://shop/chargebacks"}}
    )
    assert r_cb is not None
    cb_content = r_cb["result"]["contents"][0]
    assert cb_content["mimeType"] == "application/json"
    cb_obj = json.loads(cb_content["text"])
    assert cb_obj["schema_version"] == "chargeback-1.0"
    assert cb_obj["loss_conservation_verified"] is True
    assert cb_obj["pii_redacted"] is True
    assert cb_obj["visa_vamp_status"] == "BREACH"
    assert cb_obj["mastercard_ecp_status"] == "BREACH"
    assert "serial.buyer@example.com" not in cb_content["text"]

    # Read omni://shop/statements (GAAP 3-Statement Financial Package)
    r_stmt = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 358, "method": "resources/read", "params": {"uri": "omni://shop/statements"}}
    )
    assert r_stmt is not None
    stmt_content = r_stmt["result"]["contents"][0]
    assert stmt_content["mimeType"] == "application/json"
    stmt_obj = json.loads(stmt_content["text"])
    assert stmt_obj["schema_version"] == "statements-1.0"
    assert stmt_obj["three_statement_tied_out"] is True
    assert stmt_obj["balance_sheet_balanced"] is True
    assert stmt_obj["retained_earnings_reconciled"] is True
    assert stmt_obj["cash_flow_reconciled"] is True
    assert stmt_obj["income_statement"]["net_income_usd"] == 56627.6
    assert stmt_obj["balance_sheet"]["total_assets_usd"] == 467360.0

    # Read omni://shop/rebalance (Multi-Warehouse Inventory Rebalance Plan)
    r_reb = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 359, "method": "resources/read", "params": {"uri": "omni://shop/rebalance"}}
    )
    assert r_reb is not None
    reb_content = r_reb["result"]["contents"][0]
    assert reb_content["mimeType"] == "application/json"
    reb_obj = json.loads(reb_content["text"])
    assert reb_obj["schema_version"] == "rebalance-1.0"
    assert reb_obj["unit_conservation_verified"] is True
    assert reb_obj["financial_conservation_verified"] is True
    assert reb_obj["node_count"] == 4
    assert reb_obj["transfer_count"] == 5
    assert reb_obj["after_critical_stockout_count"] == 0

    # Read omni://shop/ar-aging (B2B Wholesale AR Aging & CECL Credit Shield)
    r_ar = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 360, "method": "resources/read", "params": {"uri": "omni://shop/ar-aging"}}
    )
    assert r_ar is not None
    ar_content = r_ar["result"]["contents"][0]
    assert ar_content["mimeType"] == "application/json"
    ar_obj = json.loads(ar_content["text"])
    assert ar_obj["schema_version"] == "ar_aging-1.0"
    assert ar_obj["ar_conservation_verified"] is True
    assert ar_obj["allowance_conservation_verified"] is True
    assert ar_obj["account_count"] == 6
    assert ar_obj["open_invoice_count"] == 10
    assert ar_obj["total_open_ar_usd"] == 51800.0
    assert ar_obj["blocked_account_count"] == 3

    # Read omni://shop/promo-audit (Promo, Coupon & Discount-Stacking Margin Audit)
    r_pa = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 361, "method": "resources/read", "params": {"uri": "omni://shop/promo-audit"}}
    )
    assert r_pa is not None
    pa_content = r_pa["result"]["contents"][0]
    assert pa_content["mimeType"] == "application/json"
    pa_obj = json.loads(pa_content["text"])
    assert pa_obj["schema_version"] == "promo-1.0"
    assert pa_obj["discount_conservation_verified"] is True
    assert pa_obj["discount_conservation_residual_cents"] == 0
    assert pa_obj["profit_conservation_verified"] is True
    assert pa_obj["profit_conservation_residual_cents"] == 0
    assert pa_obj["total_orders"] == 19
    assert pa_obj["projected_30d_margin_saved_usd"] == 763.93

    # Read omni://shop/budget-variance (FP&A Operating Budget-vs-Actuals & Price/Volume Variance)
    r_bv = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 362, "method": "resources/read", "params": {"uri": "omni://shop/budget-variance"}}
    )
    assert r_bv is not None
    bv_content = r_bv["result"]["contents"][0]
    assert bv_content["mimeType"] == "application/json"
    bv_obj = json.loads(bv_content["text"])
    assert bv_obj["schema_version"] == "budget-1.0"
    assert bv_obj["variance_conservation_verified"] is True
    assert bv_obj["pv_conservation_verified"] is True
    assert bv_obj["reforecast_conservation_verified"] is True
    assert bv_obj["line_count"] == 8
    assert bv_obj["sku_count"] == 4
    assert bv_obj["net_income_variance_usd"] == -15420.4
    assert bv_obj["full_year_reforecast_net_income_usd"] == 154971.6

    # Read omni://shop/suppliers (Supplier OTIF Scorecard & Unit Cost-Creep Audit)
    r_sp = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 363, "method": "resources/read", "params": {"uri": "omni://shop/suppliers"}}
    )
    assert r_sp is not None
    sp_content = r_sp["result"]["contents"][0]
    assert sp_content["mimeType"] == "application/json"
    sp_obj = json.loads(sp_content["text"])
    assert sp_obj["schema_version"] == "supplier-1.0"
    assert sp_obj["creep_conservation_verified"] is True
    assert sp_obj["creep_conservation_residual_cents"] == 0
    assert sp_obj["score_conservation_verified"] is True
    assert sp_obj["po_count"] == 14
    assert sp_obj["supplier_count"] == 4
    assert sp_obj["total_recoverable_usd"] == 2145.4

    # Read omni://shop/payroll (Employer Payroll Burden, Tiered Commissions & LER Audit)
    r_py = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 364, "method": "resources/read", "params": {"uri": "omni://shop/payroll"}}
    )
    assert r_py is not None
    py_content = r_py["result"]["contents"][0]
    assert py_content["mimeType"] == "application/json"
    py_obj = json.loads(py_content["text"])
    assert py_obj["schema_version"] == "payroll-1.0"
    assert py_obj["payroll_conservation_verified"] is True
    assert py_obj["journal_balanced"] is True
    assert py_obj["employee_count"] == 6
    assert py_obj["total_gross_pay_usd"] == 36552.0
    assert py_obj["total_employer_burden_usd"] == 5991.86
    assert py_obj["total_fully_loaded_usd"] == 42543.86

    # Read omni://shop/shipping-audit (Parcel Shipping Carrier DIM-Weight & GSR Refund Audit)
    r_sa = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 365, "method": "resources/read", "params": {"uri": "omni://shop/shipping-audit"}}
    )
    assert r_sa is not None
    sa_content = r_sa["result"]["contents"][0]
    assert sa_content["mimeType"] == "application/json"
    sa_obj = json.loads(sa_content["text"])
    assert sa_obj["schema_version"] == "shipping-1.0"
    assert sa_obj["shipping_conservation_verified"] is True
    assert sa_obj["shipping_conservation_residual_cents"] == 0
    assert sa_obj["shipment_count"] == 16
    assert sa_obj["carrier_count"] == 4
    assert sa_obj["total_billed_usd"] == 537.0
    assert sa_obj["total_recoverable_usd"] == 205.1

    # Read omni://shop/cap-table (Startup Cap Table, SAFE/Note Dilution & Exit Waterfall)
    r_ct = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 366, "method": "resources/read", "params": {"uri": "omni://shop/cap-table"}}
    )
    assert r_ct is not None
    ct_content = r_ct["result"]["contents"][0]
    assert ct_content["mimeType"] == "application/json"
    ct_obj = json.loads(ct_content["text"])
    assert ct_obj["schema_version"] == "captable-1.0"
    assert ct_obj["status"] == "CONTROL_ALERT"
    assert ct_obj["share_conservation_verified"] is True
    assert ct_obj["ownership_conservation_verified"] is True
    assert ct_obj["exit_conservation_verified"] is True
    assert ct_obj["round_terms"]["total_fully_diluted_shares"] == 17_014_513
    assert len(ct_obj["cap_table_merkle_root"]) == 64

    # Read omni://shop/intercompany (Multi-Entity Intercompany & ASC 830 FX Consolidation)
    r_ic = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 367, "method": "resources/read", "params": {"uri": "omni://shop/intercompany"}}
    )
    assert r_ic is not None
    ic_content = r_ic["result"]["contents"][0]
    assert ic_content["mimeType"] == "application/json"
    ic_obj = json.loads(ic_content["text"])
    assert ic_obj["schema_version"] == "interco-1.0"
    assert ic_obj["status"] == "RECONCILIATION_ACTION_NEEDED"
    assert ic_obj["entity_count"] == 3
    assert ic_obj["all_entities_balanced"] is True
    assert ic_obj["eliminations_balanced"] is True
    assert ic_obj["consolidated_balanced"] is True
    assert ic_obj["consolidation_conservation_verified"] is True
    assert ic_obj["cta_conservation_verified"] is True
    assert ic_obj["consolidated_balance_sheet"]["total_assets_usd"] == 762_800.0
    assert len(ic_obj["consolidation_merkle_root"]) == 64

    # Read omni://shop/debt-covenants (Debt Schedule, Credit Facilities & Bank Covenants)
    r_dc = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 368, "method": "resources/read", "params": {"uri": "omni://shop/debt-covenants"}}
    )
    assert r_dc is not None
    dc_content = r_dc["result"]["contents"][0]
    assert dc_content["mimeType"] == "application/json"
    dc_obj = json.loads(dc_content["text"])
    assert dc_obj["schema_version"] == "debt-1.0"
    assert dc_obj["status"] == "COVENANT_BREACH"
    assert dc_obj["amortization_conservation_verified"] is True
    assert dc_obj["debt_service_conservation_verified"] is True
    assert dc_obj["journal_balanced"] is True
    assert dc_obj["portfolio_summary"]["total_debt_usd"] == 1_180_000.0
    assert len(dc_obj["debt_merkle_root"]) == 64

    # Read omni://shop/rev-rec (ASC 606 Deferred Revenue Waterfall & Contract Recognition)
    r_rr = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 369, "method": "resources/read", "params": {"uri": "omni://shop/rev-rec"}}
    )
    assert r_rr is not None
    rr_content = r_rr["result"]["contents"][0]
    assert rr_content["mimeType"] == "application/json"
    rr_obj = json.loads(rr_content["text"])
    assert rr_obj["schema_version"] == "revrec-1.0"
    assert rr_obj["status"] == "AUDIT_READY"
    assert rr_obj["ssp_conservation_verified"] is True
    assert rr_obj["recognition_conservation_verified"] is True
    assert rr_obj["rollforward_conservation_verified"] is True
    assert rr_obj["liability_split_verified"] is True
    assert rr_obj["journal_balanced"] is True
    assert rr_obj["period_summary"]["ending_deferred_usd"] == 80_400.0
    assert len(rr_obj["revrec_merkle_root"]) == 64

    # Read omni://shop/treasury-sweep (Corporate Treasury FDIC Sweep & US T-Bill Yield Ladder)
    r_tr = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 370, "method": "resources/read", "params": {"uri": "omni://shop/treasury-sweep"}}
    )
    assert r_tr is not None
    tr_content = r_tr["result"]["contents"][0]
    assert tr_content["mimeType"] == "application/json"
    tr_obj = json.loads(tr_content["text"])
    assert tr_obj["schema_version"] == "treasury-1.0"
    assert tr_obj["status"] == "FDIC_RISK_CRITICAL"
    assert tr_obj["sweep_conservation_verified"] is True
    assert tr_obj["transfer_conservation_verified"] is True
    assert tr_obj["fdic_compliance_verified"] is True
    assert tr_obj["liquidity_floor_verified"] is True
    assert tr_obj["journal_balanced"] is True
    assert tr_obj["pre_sweep_summary"]["total_cash_usd"] == 1_450_000.0
    assert tr_obj["post_sweep_summary"]["uninsured_exposure_usd"] == 0.0
    assert len(tr_obj["treasury_merkle_root"]) == 64

    # Read omni://shop/inventory-costing (ASC 330 Perpetual Inventory Costing & LCNRV Audit)
    r_iv = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 371, "method": "resources/read", "params": {"uri": "omni://shop/inventory-costing"}}
    )
    assert r_iv is not None
    iv_content = r_iv["result"]["contents"][0]
    assert iv_content["mimeType"] == "application/json"
    iv_obj = json.loads(iv_content["text"])
    assert iv_obj["schema_version"] == "invcost-1.0"
    assert iv_obj["status"] == "WRITEDOWN_ACTION_REQUIRED"
    assert iv_obj["gafs_conservation_verified"] is True
    assert iv_obj["unit_conservation_verified"] is True
    assert iv_obj["lifo_reserve_verified"] is True
    assert iv_obj["lcnrv_conservation_verified"] is True
    assert iv_obj["journal_balanced"] is True
    assert iv_obj["reporting_summary"]["gafs_usd"] == 40_060.0
    assert iv_obj["lifo_reserve_usd"] == 1_895.0
    assert len(iv_obj["invcost_merkle_root"]) == 64

    # Read omni://shop/tax-provision (ASC 740 Corporate Tax Provision & IRC §41 R&D Credit)
    r_tp = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 372, "method": "resources/read", "params": {"uri": "omni://shop/tax-provision"}}
    )
    assert r_tp is not None
    tp_content = r_tp["result"]["contents"][0]
    assert tp_content["mimeType"] == "application/json"
    tp_obj = json.loads(tp_content["text"])
    assert tp_obj["schema_version"] == "taxprov-1.0"
    assert tp_obj["status"] == "ESTIMATED_PAYMENT_DUE"
    assert tp_obj["m1_bridge_verified"] is True
    assert tp_obj["provision_conservation_verified"] is True
    assert tp_obj["etr_reconciliation_verified"] is True
    assert tp_obj["quarterly_schedule_verified"] is True
    assert tp_obj["journal_balanced"] is True
    assert tp_obj["provision_summary"]["total_tax_provision_usd"] == 188_267.75
    assert len(tp_obj["taxprov_merkle_root"]) == 64

    # Read omni://shop/board-pack (8-Engine Board Pack & Merkle-of-Merkles Governance)
    r_bp = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 373, "method": "resources/read", "params": {"uri": "omni://shop/board-pack"}}
    )
    assert r_bp is not None
    bp_content = r_bp["result"]["contents"][0]
    assert bp_content["mimeType"] == "application/json"
    bp_obj = json.loads(bp_content["text"])
    assert bp_obj["schema_version"] == "boardpack-1.0"
    assert bp_obj["pillar_count"] == 8
    assert bp_obj["governance_score"] == 63
    assert bp_obj["governance_grade"] == "D"
    assert bp_obj["all_subengines_verified"] is True
    assert bp_obj["merkle_chain_verified"] is True
    assert bp_obj["governance_score_valid"] is True
    assert bp_obj["strict_csp_html_verified"] is True
    assert len(bp_obj["board_pack_merkle_root"]) == 64

    # Read omni://shop/lease-accounting (ASC 842 / IFRS 16 Lease Accounting)
    r_la = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 374, "method": "resources/read", "params": {"uri": "omni://shop/lease-accounting"}}
    )
    assert r_la is not None
    la_content = r_la["result"]["contents"][0]
    assert la_content["mimeType"] == "application/json"
    la_obj = json.loads(la_content["text"])
    assert la_obj["schema_version"] == "lease842-1.0"
    assert la_obj["status"] == "ASC842_COMPLIANT"
    assert la_obj["liability_conservation_verified"] is True
    assert la_obj["rou_conservation_verified"] is True
    assert la_obj["straight_line_verified"] is True
    assert la_obj["maturity_tieout_verified"] is True
    assert la_obj["liability_split_verified"] is True
    assert la_obj["journal_balanced"] is True
    assert la_obj["portfolio_summary"]["total_initial_lease_liability_usd"] == 673_584.19
    assert len(la_obj["lease842_merkle_root"]) == 64

    # Read omni://shop/valuation (5-Year CAPM/WACC DCF & Comps Valuation Engine)
    r_vl = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 375, "method": "resources/read", "params": {"uri": "omni://shop/valuation"}}
    )
    assert r_vl is not None
    vl_content = r_vl["result"]["contents"][0]
    assert vl_content["mimeType"] == "application/json"
    vl_obj = json.loads(vl_content["text"])
    assert vl_obj["schema_version"] == "valuation-1.0"
    assert vl_obj["status"] == "TERMINAL_VALUE_HEAVY"
    assert vl_obj["ufcf_conservation_verified"] is True
    assert vl_obj["dcf_conservation_verified"] is True
    assert vl_obj["ev_bridge_verified"] is True
    assert vl_obj["sensitivity_monotonicity_verified"] is True
    assert vl_obj["dcf_summary"]["blended_ev_usd"] == 24_577_437.81
    assert vl_obj["dcf_summary"]["blended_equity_value_usd"] == 24_847_437.81
    assert len(vl_obj["valuation_merkle_root"]) == 64

    # Persist a snapshot and confirm omni://shop/ledger reads from local_store
    snap_close = {
        "shop": "our shop",
        "date": "2026-10-15",
        "kpis": {"gmv": 100.0, "fees": 5.0, "shipping": 5.0, "cogs": 20.0, "true_profit": 70.0},
    }
    store_mod.LocalStore().save_latest_close("our shop", snap_close)
    r_ledger_saved = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 341, "method": "resources/read", "params": {"uri": "omni://shop/ledger"}}
    )
    assert r_ledger_saved is not None
    ledger_saved = json.loads(r_ledger_saved["result"]["contents"][0]["text"])
    assert ledger_saved["source"] == "local_store"
    assert ledger_saved["balanced"] is True
    assert ledger_saved["date"] == "2026-10-15"

    r_spec = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 35, "method": "resources/read", "params": {"uri": "omni://vcp/spec"}}
    )
    assert r_spec is not None
    spec_content = r_spec["result"]["contents"][0]
    assert spec_content["mimeType"] == "text/markdown"
    assert "Verifiable Close Protocol" in spec_content["text"]

    # Read both templated resources
    r_hist = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 36, "method": "resources/read", "params": {"uri": "omni://shop/My%20Shop/history"}}
    )
    assert r_hist is not None
    hist_obj = json.loads(r_hist["result"]["contents"][0]["text"])
    assert hist_obj["shop"] == "My Shop"

    r_claim = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 37,
            "method": "resources/read",
            "params": {"uri": "omni://shop/our%20shop/claim/kpi:true_profit"},
        }
    )
    assert r_claim is not None
    claim_obj = json.loads(r_claim["result"]["contents"][0]["text"])
    assert claim_obj["verified"] is True
    assert claim_obj["claim"]["claim_id"] == "kpi:true_profit"

    # Unknown URI -> -32002
    r_bad = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 38, "method": "resources/read", "params": {"uri": "omni://does/not/exist"}}
    )
    assert r_bad is not None
    assert r_bad["error"]["code"] == -32002


def test_mcp_v22_accounting_ledger_and_diff_closes_tools(tmp_path: Path):
    """accounting_ledger and diff_closes MCP tools support JSON/text formats, files, and path guards."""
    # 1) accounting_ledger JSON (with and without tax entries)
    r_ldg = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 220,
            "method": "tools/call",
            "params": {
                "name": "accounting_ledger",
                "arguments": {"demo": True, "income_tax_rate_pct": 25.0, "sales_tax_rate_pct": 8.0},
            },
        }
    )
    assert r_ldg is not None and r_ldg["result"]["isError"] is False
    ldg = r_ldg["result"]["structuredContent"]
    assert ldg["balanced"] is True
    assert ldg["tax_entries_included"] is True
    assert ldg["total_debits_cents"] == ldg["total_credits_cents"] > 0

    for fmt, marker in (
        ("qbo", "JournalNo,JournalDate,AccountName,Debits,Credits,Description,Name"),
        ("xero", "*Narration,*Date,Description,*AccountCode,*TaxRate,*Amount"),
        ("beancount", "open Assets:MarketplaceClearing USD"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 221,
                "method": "tools/call",
                "params": {"name": "accounting_ledger", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and sc["balanced"] is True
        assert marker in sc["content"]

    r_notax = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 222,
            "method": "tools/call",
            "params": {
                "name": "accounting_ledger",
                "arguments": {"demo": True, "include_tax_entries": False, "format": "json"},
            },
        }
    )
    assert r_notax is not None and r_notax["result"]["isError"] is False
    assert r_notax["result"]["structuredContent"]["tax_entries_included"] is False

    # close_path inside /tmp allowed; /etc rejected
    close_file = tmp_path / "close.json"
    c_demo, _ = mcp._build_demo_close_and_proof(seed=42, shop="Path Shop")
    close_file.write_text(json.dumps(c_demo), encoding="utf-8")
    r_path = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 223,
            "method": "tools/call",
            "params": {"name": "accounting_ledger", "arguments": {"close_path": str(close_file)}},
        }
    )
    assert r_path is not None and r_path["result"]["isError"] is False
    assert r_path["result"]["structuredContent"]["shop"] == "Path Shop"

    r_ldg_bad = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 224,
            "method": "tools/call",
            "params": {"name": "accounting_ledger", "arguments": {"close_path": "/etc/passwd"}},
        }
    )
    assert r_ldg_bad is not None and r_ldg_bad["result"]["isError"] is True

    # 2) diff_closes JSON, markdown, terminal, path pair, and path guard
    r_diff = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 225,
            "method": "tools/call",
            "params": {"name": "diff_closes", "arguments": {"demo": True}},
        }
    )
    assert r_diff is not None and r_diff["result"]["isError"] is False
    diff_obj = r_diff["result"]["structuredContent"]
    assert diff_obj["vcp_chain"]["chain_intact"] is True
    assert diff_obj["profit_bridge"]["bridge_residual_usd"] == 0.0

    for fmt, marker in (("markdown", "## Omni-One Close Diff"), ("terminal", "PROFIT VARIANCE BRIDGE")):
        r_dfmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 226,
                "method": "tools/call",
                "params": {"name": "diff_closes", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_dfmt is not None and r_dfmt["result"]["isError"] is False
        sc = r_dfmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"]

    from omni_one.packs.close_diff import make_demo_diff_pair

    d1, d2 = make_demo_diff_pair()
    pa = tmp_path / "d1.json"
    pb = tmp_path / "d2.json"
    pa.write_text(json.dumps(d1), encoding="utf-8")
    pb.write_text(json.dumps(d2), encoding="utf-8")
    r_dpair = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 227,
            "method": "tools/call",
            "params": {"name": "diff_closes", "arguments": {"path_a": str(pa), "path_b": str(pb)}},
        }
    )
    assert r_dpair is not None and r_dpair["result"]["isError"] is False
    assert r_dpair["result"]["structuredContent"]["vcp_chain"]["chain_status"] == "CHAIN_INTACT"

    r_diff_bad = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 228,
            "method": "tools/call",
            "params": {"name": "diff_closes", "arguments": {"path_a": "/etc", "path_b": str(pb)}},
        }
    )
    assert r_diff_bad is not None and r_diff_bad["result"]["isError"] is True



def test_mcp_prompts_list_and_get_zero_llm_arithmetic():
    """prompts/list (4), prompts/get embeds Zero-LLM-Arithmetic rule in all 4, unknown -> -32602."""
    pl = mcp.handle_message({"jsonrpc": "2.0", "id": 40, "method": "prompts/list"})
    assert pl is not None
    prompts = pl["result"]["prompts"]
    assert len(prompts) == 4
    expected_names = [
        "morning_close_briefing",
        "draft_customer_replies",
        "draft_supplier_po",
        "audit_and_prove_claim",
    ]
    assert [p["name"] for p in prompts] == expected_names

    for idx, pname in enumerate(expected_names, start=41):
        pg = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": idx,
                "method": "prompts/get",
                "params": {"name": pname, "arguments": {"shop": "Maya's Shop", "claim_id": "kpi:gmv"}},
            }
        )
        assert pg is not None and "result" in pg
        msgs = pg["result"]["messages"]
        assert len(msgs) == 1 and msgs[0]["role"] == "user"
        text = msgs[0]["content"]["text"]
        assert "ZERO-LLM-ARITHMETIC" in text

    r_unk = mcp.handle_message(
        {"jsonrpc": "2.0", "id": 49, "method": "prompts/get", "params": {"name": "no_such_prompt"}}
    )
    assert r_unk is not None
    assert r_unk["error"]["code"] == -32602


def test_mcp_serve_stdio_stdout_isolation_and_parse_error(monkeypatch: pytest.MonkeyPatch):
    """serve_stdio redirects accidental prints to stderr and returns -32700 on invalid JSON."""

    def _noisy_tool(args: dict) -> dict:
        print("ACCIDENTAL_STDOUT_NOISE")
        return {"clean": True, "echo": args.get("v")}

    monkeypatch.setitem(mcp.TOOLS, "_test_noisy", _noisy_tool)

    fake_in = io.StringIO(
        "{not-valid-json\n"
        + json.dumps({"jsonrpc": "2.0", "id": 99, "method": "tools/call", "params": {"name": "_test_noisy", "arguments": {"v": 7}}})
        + "\n"
    )
    fake_out = io.StringIO()
    fake_err = io.StringIO()

    monkeypatch.setattr(mcp.sys, "stdin", fake_in)
    monkeypatch.setattr(mcp.sys, "stdout", fake_out)
    monkeypatch.setattr(mcp.sys, "stderr", fake_err)

    mcp.serve_stdio()

    out_lines = [json.loads(line) for line in fake_out.getvalue().strip().splitlines()]
    assert len(out_lines) == 2
    # Line 1: JSON-RPC Parse Error -32700
    assert out_lines[0]["jsonrpc"] == "2.0"
    assert out_lines[0]["error"]["code"] == -32700
    # Line 2: Clean JSON-RPC result with ZERO stray stdout noise
    assert out_lines[1]["id"] == 99
    assert out_lines[1]["result"]["isError"] is False
    assert out_lines[1]["result"]["structuredContent"] == {"clean": True, "echo": 7}
    # Accidental print went safely to stderr
    assert "ACCIDENTAL_STDOUT_NOISE" in fake_err.getvalue()


def test_mcp_v23_audit_packet_tool(tmp_path: Path):
    """audit_packet MCP tool supports demo build, folder build, zip, verify_target, and path guards."""
    from omni_one.packs.audit_packet import PACKET_VERSION
    from omni_one.packs.seller_os import make_seller_demo_folder

    # 1) Pure demo build (in-memory summary)
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 230,
            "method": "tools/call",
            "params": {"name": "audit_packet", "arguments": {"demo": True}},
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    pkt_demo = r_demo["result"]["structuredContent"]
    assert pkt_demo["packet_version"] == PACKET_VERSION
    assert len(pkt_demo["packet_merkle_root"]) == 64
    assert pkt_demo["file_count"] == 12
    assert len(pkt_demo["files"]) == 12
    assert pkt_demo["ledger_summary"]["balanced"] is True
    assert pkt_demo["out_dir"] is None
    assert pkt_demo["zip_path"] is None
    assert pkt_demo["zip_sha256"] is None
    assert len(pkt_demo["vcp"]["close_digest"]) == 64

    # 2) Folder build -> write out_dir + deterministic .zip with tax reserve entries
    shop_dir = make_seller_demo_folder(tmp_path / "demo_shop_src", seed=42)
    packet_dir = tmp_path / "out_packet"
    zip_file = tmp_path / "out_packet.zip"
    r_build = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 231,
            "method": "tools/call",
            "params": {
                "name": "audit_packet",
                "arguments": {
                    "folder": str(shop_dir),
                    "shop": "Maya Studio",
                    "include_tax_entries": True,
                    "sales_tax_rate_pct": 8.0,
                    "out_dir": str(packet_dir),
                    "write_zip": True,
                    "zip_path": str(zip_file),
                },
            },
        }
    )
    assert r_build is not None and r_build["result"]["isError"] is False
    built = r_build["result"]["structuredContent"]
    assert built["packet_version"] == PACKET_VERSION
    assert built["shop"] == "Maya Studio"
    assert built["file_count"] == 12
    assert built["out_dir"] == str(packet_dir.resolve())
    assert built["zip_path"] == str(zip_file.resolve())
    assert isinstance(built["zip_sha256"], str) and len(built["zip_sha256"]) == 64
    assert built["ledger_summary"]["balanced"] is True
    assert built["ledger_summary"]["entry_count"] == 10
    assert (packet_dir / "manifest.json").is_file()
    assert (packet_dir / "verify.py").is_file()
    assert zip_file.is_file()

    # 3) Verify written folder via verify_target
    r_ver_dir = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 232,
            "method": "tools/call",
            "params": {"name": "audit_packet", "arguments": {"verify_target": str(packet_dir)}},
        }
    )
    assert r_ver_dir is not None and r_ver_dir["result"]["isError"] is False
    ver_dir = r_ver_dir["result"]["structuredContent"]
    assert ver_dir["verified"] is True
    assert ver_dir["target_kind"] == "directory"
    assert ver_dir["packet_merkle_root"] == built["packet_merkle_root"]
    assert ver_dir["tampered_files"] == []

    # 4) Verify written .zip via verify_target
    r_ver_zip = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 233,
            "method": "tools/call",
            "params": {"name": "audit_packet", "arguments": {"verify_target": str(zip_file)}},
        }
    )
    assert r_ver_zip is not None and r_ver_zip["result"]["isError"] is False
    ver_zip = r_ver_zip["result"]["structuredContent"]
    assert ver_zip["verified"] is True
    assert ver_zip["target_kind"] == "zip"
    assert ver_zip["packet_merkle_root"] == built["packet_merkle_root"]

    # 5) Tamper detection via verify_target
    (packet_dir / "close.json").write_text('{"tampered": true}\n', encoding="utf-8")
    r_tamper = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 234,
            "method": "tools/call",
            "params": {"name": "audit_packet", "arguments": {"verify_target": str(packet_dir)}},
        }
    )
    assert r_tamper is not None and r_tamper["result"]["isError"] is False
    tamper_res = r_tamper["result"]["structuredContent"]
    assert tamper_res["verified"] is False
    assert "close.json" in tamper_res["tampered_files"]

    # 6) Path-traversal / disallowed-root rejections
    for bad_id, bad_args in (
        (235, {"demo": True, "out_dir": "/etc/omni_evil_packet"}),
        (236, {"demo": True, "zip_path": "/etc/omni_evil_packet.zip"}),
        (237, {"verify_target": "/etc"}),
        (238, {"verify_target": "/etc/passwd"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "audit_packet", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v23_fx_normalize_tool():
    """fx_normalize MCP tool handles uniform conversion, JPY zero-decimal, and mixed cross-border components."""
    # 1) Uniform USD -> EUR conversion
    r_uni = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 240,
            "method": "tools/call",
            "params": {
                "name": "fx_normalize",
                "arguments": {"demo": True, "source_currency": "USD", "base_currency": "EUR"},
            },
        }
    )
    assert r_uni is not None and r_uni["result"]["isError"] is False
    uni = r_uni["result"]["structuredContent"]
    assert uni["base_currency"] == "EUR"
    assert uni["source_currency"] == "USD"
    assert uni["mode"] == "uniform"
    assert uni["identity_verified"] is True
    assert uni["kpis_base"] == uni["normalized_kpis"]
    assert uni["kpis_base"]["currency"] == "EUR"
    mu = uni["kpis_base"]["minor_units"]
    assert mu["true_profit"] == mu["gmv"] - mu["fees"] - mu["shipping"] - mu["cogs"]
    assert uni["exposure"]["has_fx_exposure"] is True
    assert len(uni["sensitivity_matrix"]) == 5
    assert any(c.startswith("[fx:USD->EUR@") for c in uni["citations"])

    # 2) Zero-decimal JPY target
    r_jpy = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 241,
            "method": "tools/call",
            "params": {
                "name": "fx_normalize",
                "arguments": {"demo": True, "source_currency": "USD", "base_currency": "JPY"},
            },
        }
    )
    assert r_jpy is not None and r_jpy["result"]["isError"] is False
    jpy = r_jpy["result"]["structuredContent"]
    assert jpy["identity_verified"] is True
    assert jpy["kpis_base"]["decimals"] == 0
    assert "." not in jpy["kpis_base"]["formatted"]["true_profit"]

    # 3) Mixed cross-border component_currencies (EUR sales, GBP shipping, CNY COGS -> USD) with custom rates
    r_mix = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 242,
            "method": "tools/call",
            "params": {
                "name": "fx_normalize",
                "arguments": {
                    "demo": True,
                    "base_currency": "USD",
                    "component_currencies": {
                        "gmv": "EUR",
                        "fees": "EUR",
                        "shipping": "GBP",
                        "cogs": "CNY",
                    },
                    "rates": {"EUR": "1.10", "GBP": "1.30", "CNY": "0.14"},
                },
            },
        }
    )
    assert r_mix is not None and r_mix["result"]["isError"] is False
    mix = r_mix["result"]["structuredContent"]
    assert mix["base_currency"] == "USD"
    assert mix["mode"] == "mixed_cross_border"
    assert mix["identity_verified"] is True
    assert mix["exposure"]["has_fx_exposure"] is True
    assert set(mix["exposure"]["non_base_currencies"]) == {"CNY", "EUR", "GBP"}
    assert len(mix["sensitivity_matrix"]) == 5
    assert any(c.startswith("[fx:EUR->USD@1.10000000]") for c in mix["citations"])
    assert any(c.startswith("[fx:GBP->USD@1.30000000]") for c in mix["citations"])
    assert any(c.startswith("[fx:CNY->USD@0.14000000]") for c in mix["citations"])

    # 4) Markdown & terminal formats
    for fmt, marker in (("markdown", "## Omni-One Multi-Currency FX Normalization"), ("terminal", "NORMALIZED P&L")):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 243,
                "method": "tools/call",
                "params": {
                    "name": "fx_normalize",
                    "arguments": {"demo": True, "base_currency": "EUR", "format": fmt},
                },
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"]
        assert sc["identity_verified"] is True

    # 5) Unsupported currency -> tool error
    r_bad = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 244,
            "method": "tools/call",
            "params": {"name": "fx_normalize", "arguments": {"demo": True, "base_currency": "XYZ"}},
        }
    )
    assert r_bad is not None and r_bad["result"]["isError"] is True


def test_mcp_modular_package_and_facade_parity():
    """Direct imports from omni_one.mcp.* submodules match omni_one.mcp_server facade verbatim."""
    import omni_one.mcp as mcp_pkg
    from omni_one.mcp import common as mcp_common
    from omni_one.mcp import prompts as mcp_prompts
    from omni_one.mcp import protocol as mcp_protocol
    from omni_one.mcp import resources as mcp_resources
    from omni_one.mcp import tools as mcp_tools

    assert mcp_common.SERVER_INFO == {"name": "omni-one", "version": "4.1.0"}
    assert mcp.SERVER_INFO is mcp_common.SERVER_INFO
    assert mcp.MCP_PROTOCOL_VERSION == mcp_common.MCP_PROTOCOL_VERSION
    assert mcp.SUPPORTED_PROTOCOL_VERSIONS == mcp_common.SUPPORTED_PROTOCOL_VERSIONS
    assert mcp.ZERO_LLM_ARITHMETIC_RULE == mcp_common.ZERO_LLM_ARITHMETIC_RULE

    assert mcp.TOOLS is mcp_tools.TOOLS
    assert mcp.TOOL_SCHEMAS is mcp_tools.TOOL_SCHEMAS
    assert mcp.tool_audit_packet is mcp_tools.tool_audit_packet
    assert mcp.tool_fx_normalize is mcp_tools.tool_fx_normalize
    assert mcp.tool_margin_sentinel is mcp_tools.tool_margin_sentinel
    assert mcp.tool_notify_payload is mcp_tools.tool_notify_payload
    assert mcp.tool_fee_audit is mcp_tools.tool_fee_audit
    assert mcp.tool_portfolio_consolidate is mcp_tools.tool_portfolio_consolidate
    assert mcp.tool_cash_runway is mcp_tools.tool_cash_runway
    assert mcp.tool_cohort_ltv is mcp_tools.tool_cohort_ltv
    assert mcp.tool_tax_season is mcp_tools.tool_tax_season
    assert mcp.tool_pricing_optimizer is mcp_tools.tool_pricing_optimizer
    assert mcp.tool_landed_cost is mcp_tools.tool_landed_cost
    assert mcp.tool_dead_stock is mcp_tools.tool_dead_stock
    assert mcp.tool_ad_roas is mcp_tools.tool_ad_roas
    assert mcp.tool_cfo_brief is mcp_tools.tool_cfo_brief
    assert mcp.tool_subscriptions is mcp_tools.tool_subscriptions
    assert mcp.tool_nexus is mcp_tools.tool_nexus
    assert mcp.tool_payouts is mcp_tools.tool_payouts
    assert mcp.tool_chargebacks is mcp_tools.tool_chargebacks
    assert mcp.tool_statements is mcp_tools.tool_statements
    assert mcp.tool_rebalance is mcp_tools.tool_rebalance
    assert mcp.tool_ar_aging is mcp_tools.tool_ar_aging
    assert mcp.tool_promo_audit is mcp_tools.tool_promo_audit
    assert mcp.tool_budget_variance is mcp_tools.tool_budget_variance
    assert mcp.tool_suppliers is mcp_tools.tool_suppliers
    assert mcp.tool_payroll is mcp_tools.tool_payroll
    assert mcp.tool_shipping_audit is mcp_tools.tool_shipping_audit
    assert mcp.tool_cap_table is mcp_tools.tool_cap_table
    assert mcp.tool_intercompany is mcp_tools.tool_intercompany
    assert mcp.tool_debt_covenants is mcp_tools.tool_debt_covenants
    assert mcp.tool_rev_rec is mcp_tools.tool_rev_rec
    assert mcp.tool_treasury_sweep is mcp_tools.tool_treasury_sweep
    assert mcp.tool_inventory_costing is mcp_tools.tool_inventory_costing
    assert mcp.tool_tax_provision is mcp_tools.tool_tax_provision
    assert mcp.tool_board_pack is mcp_tools.tool_board_pack
    assert mcp.tool_lease_accounting is mcp_tools.tool_lease_accounting
    assert mcp.tool_valuation is mcp_tools.tool_valuation
    assert mcp_pkg.tool_margin_sentinel is mcp_tools.tool_margin_sentinel
    assert mcp_pkg.tool_notify_payload is mcp_tools.tool_notify_payload
    assert mcp_pkg.tool_fee_audit is mcp_tools.tool_fee_audit
    assert mcp_pkg.tool_portfolio_consolidate is mcp_tools.tool_portfolio_consolidate
    assert mcp_pkg.tool_cash_runway is mcp_tools.tool_cash_runway
    assert mcp_pkg.tool_cohort_ltv is mcp_tools.tool_cohort_ltv
    assert mcp_pkg.tool_tax_season is mcp_tools.tool_tax_season
    assert mcp_pkg.tool_pricing_optimizer is mcp_tools.tool_pricing_optimizer
    assert mcp_pkg.tool_landed_cost is mcp_tools.tool_landed_cost
    assert mcp_pkg.tool_dead_stock is mcp_tools.tool_dead_stock
    assert mcp_pkg.tool_ad_roas is mcp_tools.tool_ad_roas
    assert mcp_pkg.tool_cfo_brief is mcp_tools.tool_cfo_brief
    assert mcp_pkg.tool_subscriptions is mcp_tools.tool_subscriptions
    assert mcp_pkg.tool_nexus is mcp_tools.tool_nexus
    assert mcp_pkg.tool_payouts is mcp_tools.tool_payouts
    assert mcp_pkg.tool_chargebacks is mcp_tools.tool_chargebacks
    assert mcp_pkg.tool_statements is mcp_tools.tool_statements
    assert mcp_pkg.tool_rebalance is mcp_tools.tool_rebalance
    assert mcp_pkg.tool_ar_aging is mcp_tools.tool_ar_aging
    assert mcp_pkg.tool_promo_audit is mcp_tools.tool_promo_audit
    assert mcp_pkg.tool_budget_variance is mcp_tools.tool_budget_variance
    assert mcp_pkg.tool_suppliers is mcp_tools.tool_suppliers
    assert mcp_pkg.tool_payroll is mcp_tools.tool_payroll
    assert mcp_pkg.tool_shipping_audit is mcp_tools.tool_shipping_audit
    assert mcp_pkg.tool_cap_table is mcp_tools.tool_cap_table
    assert mcp_pkg.tool_intercompany is mcp_tools.tool_intercompany
    assert mcp_pkg.tool_debt_covenants is mcp_tools.tool_debt_covenants
    assert mcp_pkg.tool_rev_rec is mcp_tools.tool_rev_rec
    assert mcp_pkg.tool_treasury_sweep is mcp_tools.tool_treasury_sweep
    assert mcp_pkg.tool_inventory_costing is mcp_tools.tool_inventory_costing
    assert mcp_pkg.tool_tax_provision is mcp_tools.tool_tax_provision
    assert mcp_pkg.tool_board_pack is mcp_tools.tool_board_pack
    assert mcp_pkg.tool_lease_accounting is mcp_tools.tool_lease_accounting
    assert mcp_pkg.tool_valuation is mcp_tools.tool_valuation
    assert len(mcp_tools.list_mcp_tools()) == 62

    assert mcp.MCP_RESOURCES is mcp_resources.MCP_RESOURCES
    assert mcp.RESOURCES is mcp_resources.MCP_RESOURCES
    assert mcp.MCP_RESOURCE_TEMPLATES is mcp_resources.MCP_RESOURCE_TEMPLATES
    assert mcp.RESOURCE_TEMPLATES is mcp_resources.MCP_RESOURCE_TEMPLATES
    assert len(mcp_resources.list_mcp_resources()) == 39
    assert len(mcp_resources.list_mcp_resource_templates()) == 2

    assert mcp.MCP_PROMPTS is mcp_prompts.MCP_PROMPTS
    assert mcp.PROMPTS is mcp_prompts.MCP_PROMPTS
    assert len(mcp_prompts.list_mcp_prompts()) == 4

    assert mcp.handle_message is mcp_protocol.handle_message
    assert mcp.serve_stdio is mcp_protocol.serve_stdio
    assert mcp._resolve_safe_out_path is mcp_common._resolve_safe_out_path
    assert mcp._trim is mcp_common._trim
    assert mcp._strip_binary_blobs is mcp_common._strip_binary_blobs
    assert mcp_pkg.handle_message is mcp_protocol.handle_message
    assert mcp_pkg.TOOLS is mcp_tools.TOOLS


def test_mcp_v24_margin_sentinel_tool():
    """margin_sentinel MCP tool supports demo drift/healthy, custom series, CloseMemory history, formats, and errors."""
    from omni_one.packs.margin_sentinel import make_demo_sentinel_series

    # 1) Demo with drift
    r_drift = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 250,
            "method": "tools/call",
            "params": {
                "name": "margin_sentinel",
                "arguments": {"demo": True, "seed": 42, "days": 14, "shop": "MCP Sentinel Shop", "inject_drift": True},
            },
        }
    )
    assert r_drift is not None and r_drift["result"]["isError"] is False
    drift = r_drift["result"]["structuredContent"]
    assert drift["schema_version"] == "sentinel-1.0"
    assert drift["shop"] == "MCP Sentinel Shop"
    assert drift["observations"] == 14
    assert drift["status"] in {"ALERT", "CRITICAL"}
    assert drift["total_estimated_30d_impact_usd"] > 0
    assert drift["vcp_chain"]["chain_intact"] is True
    assert len(drift["alerts"]) >= 2

    # 2) Demo healthy (inject_drift=False)
    r_ok = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 251,
            "method": "tools/call",
            "params": {
                "name": "margin_sentinel",
                "arguments": {"demo": True, "seed": 42, "days": 12, "inject_drift": False},
            },
        }
    )
    assert r_ok is not None and r_ok["result"]["isError"] is False
    ok = r_ok["result"]["structuredContent"]
    assert ok["status"] == "HEALTHY"
    assert ok["alerts"] == []

    # 3) Explicit series + markdown / terminal formats
    custom = make_demo_sentinel_series(seed=5, days=6, shop="Custom Series Shop", inject_drift=True)
    for fmt, marker in (
        ("markdown", "## Omni-One Margin Sentinel: Custom Series Shop"),
        ("terminal", "OMNI-ONE MARGIN SENTINEL | Custom Series Shop"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 252,
                "method": "tools/call",
                "params": {
                    "name": "margin_sentinel",
                    "arguments": {"series": custom, "shop": "Custom Series Shop", "format": fmt},
                },
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"]
        assert sc["observations"] == 6

    # 4) CloseMemory history (demo=False when empty -> INSUFFICIENT_DATA; populated -> reads history)
    r_empty = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 253,
            "method": "tools/call",
            "params": {"name": "margin_sentinel", "arguments": {"demo": False, "shop": "NoHistoryShop"}},
        }
    )
    assert r_empty is not None and r_empty["result"]["isError"] is False
    assert r_empty["result"]["structuredContent"]["status"] == "INSUFFICIENT_DATA"

    # Record 3 closes into CloseMemory and analyze with demo omitted (prefers persisted history!)
    for seed_val in (42, 43, 44):
        mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 254,
                "method": "tools/call",
                "params": {
                    "name": "seller_close",
                    "arguments": {"demo": True, "seed": seed_val, "shop": "PersistedShop", "remember": True},
                },
            }
        )
    r_hist = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 255,
            "method": "tools/call",
            "params": {"name": "margin_sentinel", "arguments": {"shop": "PersistedShop"}},
        }
    )
    assert r_hist is not None and r_hist["result"]["isError"] is False
    hist_res = r_hist["result"]["structuredContent"]
    assert hist_res["observations"] == 3
    assert hist_res["sufficient_history"] is True

    # 5) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (256, {"demo": True, "days": 0}),
        (257, {"series": "not-a-list"}),
        (258, {"demo": True, "format": "csv"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "margin_sentinel", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v24_notify_payload_tool():
    """notify_payload MCP tool builds Slack, Discord, Teams, and Email payloads with tax reserve, sentinel, and errors."""
    # 1) All 4 supported channels
    for idx, ch in enumerate(("slack", "discord", "teams", "email"), start=260):
        r_ch = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": idx,
                "method": "tools/call",
                "params": {
                    "name": "notify_payload",
                    "arguments": {"demo": True, "channel": ch, "shop": "MCP Notify Shop", "include_sentinel": True},
                },
            }
        )
        assert r_ch is not None and r_ch["result"]["isError"] is False, ch
        data = r_ch["result"]["structuredContent"]
        assert data["channel"] == ch
        assert data["schema_version"] == "notify-1.0"
        if ch == "slack":
            assert "MCP Notify Shop" in data["text"]
            assert "[SENTINEL" in data["text"]
            assert isinstance(data["blocks"], list) and len(data["blocks"]) >= 4
        elif ch == "discord":
            assert "[SENTINEL" in data["content"]
            assert isinstance(data["embeds"], list) and len(data["embeds"]) == 1
        elif ch == "teams":
            assert data["type"] == "message"
            assert data["attachments"][0]["content"]["type"] == "AdaptiveCard"
        elif ch == "email":
            assert "MCP Notify Shop" in data["subject"]
            assert "<!DOCTYPE html>" in data["html_body"]
            assert "Margin Sentinel" in data["html_body"]

    # 2) Without tax reserve
    r_notax = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 265,
            "method": "tools/call",
            "params": {
                "name": "notify_payload",
                "arguments": {"demo": True, "channel": "slack", "include_tax_reserve": False},
            },
        }
    )
    assert r_notax is not None and r_notax["result"]["isError"] is False
    assert "Safe-to-Spend" not in r_notax["result"]["structuredContent"]["text"]

    # 3) Unsupported channel -> isError=True
    r_bad = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 266,
            "method": "tools/call",
            "params": {"name": "notify_payload", "arguments": {"demo": True, "channel": "carrier_pigeon"}},
        }
    )
    assert r_bad is not None and r_bad["result"]["isError"] is True


def test_mcp_v25_fee_audit_tool(tmp_path: Path):
    """fee_audit MCP tool supports demo, events, close fallback, folder (with path guard), schedules, formats, and errors."""
    from omni_one.packs.fee_auditor import make_demo_fee_audit_events
    from omni_one.packs.seller_os import make_seller_demo_folder

    # 1) Demo stream -> OVERCHARGED with Etsy + Stripe dispute tickets
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 270,
            "method": "tools/call",
            "params": {"name": "fee_audit", "arguments": {"demo": True, "seed": 42, "shop": "MCP Fee Shop", "period_days": 7}},
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    fa = r_demo["result"]["structuredContent"]
    assert fa["schema_version"] == "fee-audit-1.0"
    assert fa["shop"] == "MCP Fee Shop"
    assert fa["status"] == "OVERCHARGED"
    assert fa["period_days"] == 7
    assert fa["total_overcharge_usd"] > 0
    assert {"etsy", "stripe"} <= set(fa["dispute_tickets"])

    # 2) Explicit events + custom schedule override
    events = make_demo_fee_audit_events(seed=42, shop="Events Shop")
    r_ev = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 271,
            "method": "tools/call",
            "params": {
                "name": "fee_audit",
                "arguments": {
                    "events": events,
                    "schedules": {"etsy": {"rate_pct": "24.50", "fixed_usd": "0.45"}},
                },
            },
        }
    )
    assert r_ev is not None and r_ev["result"]["isError"] is False
    assert "etsy" not in r_ev["result"]["structuredContent"]["dispute_tickets"]
    assert "stripe" in r_ev["result"]["structuredContent"]["dispute_tickets"]

    # 3) Close dict fallback
    c_demo, _ = mcp._build_demo_close_and_proof(seed=42, shop="Close Fee Shop")
    r_cls = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 272,
            "method": "tools/call",
            "params": {"name": "fee_audit", "arguments": {"close": c_demo, "shop": "Close Fee Shop"}},
        }
    )
    assert r_cls is not None and r_cls["result"]["isError"] is False
    assert r_cls["result"]["structuredContent"]["orders_audited"] > 0

    # 4) Safe folder inside /tmp works; path traversal rejected
    shop_dir = make_seller_demo_folder(tmp_path / "mcp_fee_shop", seed=42)
    r_dir = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 273,
            "method": "tools/call",
            "params": {"name": "fee_audit", "arguments": {"folder": str(shop_dir), "demo": False}},
        }
    )
    assert r_dir is not None and r_dir["result"]["isError"] is False
    assert r_dir["result"]["structuredContent"]["orders_audited"] > 0

    r_bad_dir = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 274,
            "method": "tools/call",
            "params": {"name": "fee_audit", "arguments": {"folder": "/etc", "demo": False}},
        }
    )
    assert r_bad_dir is not None and r_bad_dir["result"]["isError"] is True

    # 5) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Marketplace Fee Audit"),
        ("terminal", "OMNI-ONE MARKETPLACE FEE AUDITOR"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 275,
                "method": "tools/call",
                "params": {"name": "fee_audit", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"]

    # 6) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (276, {"demo": False}),
        (277, {"events": "not-a-list"}),
        (278, {"demo": True, "period_days": 0}),
        (279, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "fee_audit", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v25_portfolio_consolidate_tool():
    """portfolio_consolidate MCP tool supports demo, custom shops, eliminations, auto-verification, formats, and errors."""
    from omni_one.packs.portfolio_consolidator import make_demo_portfolio

    # 1) Demo portfolio in EUR with auto-attached Merkle verification
    r_eur = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 280,
            "method": "tools/call",
            "params": {
                "name": "portfolio_consolidate",
                "arguments": {"demo": True, "seed": 42, "base_currency": "EUR", "portfolio_name": "MCP Euro HoldCo"},
            },
        }
    )
    assert r_eur is not None and r_eur["result"]["isError"] is False
    pf = r_eur["result"]["structuredContent"]
    assert pf["schema_version"] == "portfolio-1.0"
    assert pf["portfolio_name"] == "MCP Euro HoldCo"
    assert pf["base_currency"] == "EUR"
    assert pf["shop_count"] == 3
    assert pf["identity_verified"] is True
    assert len(pf["portfolio_merkle_root"]) == 64
    assert pf["consolidated_ledger"]["balanced"] is True
    assert pf["verification"]["verified"] is True

    # 2) Explicit shops + intercompany eliminations + include_ledger=False
    shops = make_demo_portfolio(seed=42)
    r_elim = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 281,
            "method": "tools/call",
            "params": {
                "name": "portfolio_consolidate",
                "arguments": {
                    "shops": shops,
                    "base_currency": "USD",
                    "intercompany_eliminations": [
                        {
                            "from_shop": "Northstar Goods US",
                            "to_shop": "Atelier Berlin EU",
                            "amount": "300.00",
                            "currency": "USD",
                            "memo": "Intercompany transfer",
                        }
                    ],
                    "include_ledger": False,
                },
            },
        }
    )
    assert r_elim is not None and r_elim["result"]["isError"] is False
    el = r_elim["result"]["structuredContent"]
    assert el["identity_verified"] is True
    assert el["consolidated_ledger"] is None
    assert el["intercompany_eliminations"]["count"] == 1
    assert el["intercompany_eliminations"]["net_profit_impact_minor"] == 0
    assert el["verification"]["verified"] is True

    # 3) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Multi-Shop Portfolio Consolidation"),
        ("terminal", "OMNI-ONE MULTI-SHOP PORTFOLIO CONSOLIDATION"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 282,
                "method": "tools/call",
                "params": {"name": "portfolio_consolidate", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"]
        assert sc["verification"]["verified"] is True

    # 4) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (283, {"demo": False}),
        (284, {"shops": "not-a-list"}),
        (285, {"demo": True, "base_currency": "NOPE"}),
        (286, {"demo": True, "format": "csv"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "portfolio_consolidate", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v26_cash_runway_tool(tmp_path: Path):
    """cash_runway MCP tool supports demo scenario + overrides, explicit close, folder (with path guard), formats & errors."""
    from omni_one.packs.seller_os import make_seller_demo_folder

    # 1) Default demo -> SQUEEZE_RISK on NET0 with supplier terms lift
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 290,
            "method": "tools/call",
            "params": {"name": "cash_runway", "arguments": {"demo": True, "seed": 42, "shop": "MCP Runway Shop"}},
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    rw = r_demo["result"]["structuredContent"]
    assert rw["schema_version"] == "runway-1.0"
    assert rw["shop"] == "MCP Runway Shop"
    assert rw["conservation_verified"] is True
    assert rw["status"] == "SQUEEZE_RISK"
    assert rw["trough_balance_usd"] < 0
    assert rw["what_if_terms"]["SPLIT_50_50"]["trough_lift_vs_net0_usd"] > 0
    assert rw["what_if_terms"]["NET15"]["status"] == "COMFORTABLE"

    # 2) Demo overridden to NET15 + quarterly_tax_day=None
    r_net15 = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 291,
            "method": "tools/call",
            "params": {
                "name": "cash_runway",
                "arguments": {"demo": True, "supplier_terms": "NET15", "horizon_days": 45, "quarterly_tax_day": None},
            },
        }
    )
    assert r_net15 is not None and r_net15["result"]["isError"] is False
    rw15 = r_net15["result"]["structuredContent"]
    assert rw15["conservation_verified"] is True
    assert rw15["status"] == "COMFORTABLE"
    assert rw15["horizon_days"] == 45
    assert rw15["totals"]["total_tax_outflows_usd"] == 0.0

    # 3) Explicit close dict + fixed bills
    c_demo, _ = mcp._build_demo_close_and_proof(seed=42, shop="Close Runway Shop")
    r_cls = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 292,
            "method": "tools/call",
            "params": {
                "name": "cash_runway",
                "arguments": {
                    "close": c_demo,
                    "opening_cash_usd": 1500.0,
                    "payout_lag_days": 7,
                    "fixed_bills": [{"name": "Rent", "amount_usd": 500.0, "day": 5}],
                },
            },
        }
    )
    assert r_cls is not None and r_cls["result"]["isError"] is False
    rc = r_cls["result"]["structuredContent"]
    assert rc["shop"] == "Close Runway Shop"
    assert rc["conservation_verified"] is True
    assert rc["totals"]["total_bills_outflows_usd"] == 500.0

    # 4) Safe folder inside /tmp works; path traversal rejected
    shop_dir = make_seller_demo_folder(tmp_path / "mcp_runway_shop", seed=42)
    r_dir = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 293,
            "method": "tools/call",
            "params": {"name": "cash_runway", "arguments": {"folder": str(shop_dir), "demo": False}},
        }
    )
    assert r_dir is not None and r_dir["result"]["isError"] is False
    assert r_dir["result"]["structuredContent"]["conservation_verified"] is True

    r_bad_dir = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 294,
            "method": "tools/call",
            "params": {"name": "cash_runway", "arguments": {"folder": "/etc", "demo": False}},
        }
    )
    assert r_bad_dir is not None and r_bad_dir["result"]["isError"] is True

    # 5) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Working-Capital Cash Runway"),
        ("terminal", "OMNI-ONE WORKING-CAPITAL CASH RUNWAY"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 295,
                "method": "tools/call",
                "params": {"name": "cash_runway", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"]

    # 6) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (296, {"demo": False}),
        (297, {"demo": True, "supplier_terms": "NET99"}),
        (298, {"demo": True, "horizon_days": 0}),
        (299, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "cash_runway", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v26_cohort_ltv_tool(tmp_path: Path):
    """cohort_ltv MCP tool enforces zero-PII pseudonymization across demo, events, folder (with path guard), formats & errors."""
    from omni_one.packs.seller_os import make_seller_demo_folder

    # 1) Demo stream -> 36 customers, 75 orders, 6 RFM segments, zero PII leakage
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 300,
            "method": "tools/call",
            "params": {"name": "cohort_ltv", "arguments": {"demo": True, "seed": 42, "shop": "MCP Cohort Shop"}},
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    assert "@example.com" not in r_demo["result"]["content"][0]["text"]
    ch = r_demo["result"]["structuredContent"]
    assert ch["schema_version"] == "cohort-ltv-1.0"
    assert ch["shop"] == "MCP Cohort Shop"
    assert ch["pii_redacted"] is True
    assert ch["total_customers"] == 36
    assert ch["total_orders"] == 75
    assert len(ch["cohorts"]) == 4
    assert len(ch["segments"]) == 6
    assert ch["ltv_to_cac_ratio"] > 0

    # 2) Explicit raw events with sensitive emails -> zero PII in response
    raw_events = [
        {
            "timestamp": "2026-08-01T12:00:00Z",
            "source": "orders",
            "value": 80.0,
            "metadata": {
                "customer_email": "alice.secret@private.example",
                "product": "Linen Throw",
                "gmv": 80.0,
                "fees": 2.5,
                "shipping": 4.0,
                "citation": "[shopify_orders.csv:2]",
            },
        },
        {
            "timestamp": "2026-08-18T12:00:00Z",
            "source": "orders",
            "value": 90.0,
            "metadata": {
                "customer_email": "alice.secret@private.example",
                "product": "Linen Throw",
                "gmv": 90.0,
                "fees": 3.0,
                "shipping": 4.0,
                "citation": "[shopify_orders.csv:3]",
            },
        },
    ]
    r_ev = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 301,
            "method": "tools/call",
            "params": {
                "name": "cohort_ltv",
                "arguments": {
                    "events": raw_events,
                    "cac_usd": 15.0,
                    "reference_date": "2026-10-30",
                    "cogs_fallback_pct": 25.0,
                },
            },
        }
    )
    assert r_ev is not None and r_ev["result"]["isError"] is False
    assert "alice.secret@private.example" not in r_ev["result"]["content"][0]["text"]
    ev_sc = r_ev["result"]["structuredContent"]
    assert ev_sc["pii_redacted"] is True
    assert ev_sc["total_customers"] == 1
    assert ev_sc["repeat_customers"] == 1
    assert ev_sc["winback_targets"][0]["citation"] == "[shopify_orders.csv:3]"

    # 3) Safe folder inside /tmp works; path traversal rejected
    shop_dir = make_seller_demo_folder(tmp_path / "mcp_cohort_shop", seed=42)
    r_dir = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 302,
            "method": "tools/call",
            "params": {"name": "cohort_ltv", "arguments": {"folder": str(shop_dir), "demo": False}},
        }
    )
    assert r_dir is not None and r_dir["result"]["isError"] is False
    assert r_dir["result"]["structuredContent"]["pii_redacted"] is True
    assert r_dir["result"]["structuredContent"]["total_orders"] > 0

    r_bad_dir = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 303,
            "method": "tools/call",
            "params": {"name": "cohort_ltv", "arguments": {"folder": "/etc", "demo": False}},
        }
    )
    assert r_bad_dir is not None and r_bad_dir["result"]["isError"] is True

    # 4) Markdown & terminal formats (zero PII)
    for fmt, marker in (
        ("markdown", "## Omni-One Cohort Retention & RFM/LTV Report"),
        ("terminal", "OMNI-ONE COHORT RETENTION & RFM/LTV ENGINE"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 304,
                "method": "tools/call",
                "params": {"name": "cohort_ltv", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"]
        assert "@example.com" not in sc["content"]

    # 5) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (305, {"demo": False}),
        (306, {"events": "not-a-list"}),
        (307, {"demo": True, "cac_usd": -10}),
        (308, {"demo": True, "cogs_fallback_pct": 150}),
        (309, {"demo": True, "format": "csv"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "cohort_ltv", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v27_tax_season_tool(tmp_path: Path):
    """tax_season MCP tool supports demo + overrides, explicit closes/close, folder (with path guard), formats & errors."""
    from omni_one.packs.seller_os import make_seller_demo_folder

    # 1) Default demo -> 12 closes, exact Schedule C conservation, 4-quarter Form 1040-ES vouchers
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 310,
            "method": "tools/call",
            "params": {"name": "tax_season", "arguments": {"demo": True, "seed": 42, "shop": "MCP Tax Shop"}},
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    ts = r_demo["result"]["structuredContent"]
    assert ts["schema_version"] == "tax-season-1.0"
    assert ts["shop"] == "MCP Tax Shop"
    assert ts["closes_count"] == 12
    assert ts["reconciliation_verified"] is True
    assert ts["residual_cents"] == 0
    assert len(ts["quarterly_vouchers"]) == 4
    assert sum(v["amount_cents"] for v in ts["quarterly_vouchers"]) == ts["tax_estimate"]["total_estimated_tax_cents"]

    # 2) Demo with user overrides (1099-K variance + rates + home office + vault)
    r_ov = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 311,
            "method": "tools/call",
            "params": {
                "name": "tax_season",
                "arguments": {
                    "demo": True,
                    "tax_year": 2027,
                    "form_1099k_gross_usd": 200000.0,
                    "federal_marginal_pct": 24.0,
                    "state_tax_pct": 6.0,
                    "home_office_usd": 1800.0,
                    "tax_vault_balance_usd": 40000.0,
                },
            },
        }
    )
    assert r_ov is not None and r_ov["result"]["isError"] is False
    ov = r_ov["result"]["structuredContent"]
    assert ov["tax_year"] == 2027
    assert ov["reconciliation_verified"] is True
    assert ov["variance_status"] == "OVERREPORTED_1099K_REVIEW"
    assert ov["schedule_c"]["line_30_home_office_usd"] == 1800.0

    # 3) Explicit close + other_deductions
    c_demo, _ = mcp._build_demo_close_and_proof(seed=42, shop="Close Tax Shop")
    r_cls = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 312,
            "method": "tools/call",
            "params": {
                "name": "tax_season",
                "arguments": {
                    "close": c_demo,
                    "sales_tax_passthrough_usd": 20.0,
                    "returns_allowances_usd": 10.0,
                    "other_deductions": [{"name": "Boxes", "amount_usd": 12.5, "citation": "[receipts.csv:4]"}],
                },
            },
        }
    )
    assert r_cls is not None and r_cls["result"]["isError"] is False
    rc = r_cls["result"]["structuredContent"]
    assert rc["shop"] == "Close Tax Shop"
    assert rc["closes_count"] == 1
    assert rc["reconciliation_verified"] is True
    assert "[receipts.csv:4]" in rc["citations"]

    # 4) Safe folder inside /tmp works; path traversal rejected
    shop_dir = make_seller_demo_folder(tmp_path / "mcp_tax_shop", seed=42)
    r_dir = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 313,
            "method": "tools/call",
            "params": {"name": "tax_season", "arguments": {"folder": str(shop_dir), "demo": False}},
        }
    )
    assert r_dir is not None and r_dir["result"]["isError"] is False
    assert r_dir["result"]["structuredContent"]["reconciliation_verified"] is True

    r_bad_dir = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 314,
            "method": "tools/call",
            "params": {"name": "tax_season", "arguments": {"folder": "/etc", "demo": False}},
        }
    )
    assert r_bad_dir is not None and r_bad_dir["result"]["isError"] is True

    # 5) Markdown, terminal & CSV formats
    for fmt, marker in (
        ("markdown", "## Omni-One Tax-Season Packet"),
        ("terminal", "OMNI-ONE TAX-SEASON ENGINE"),
        ("csv", "Section,Form,Line,Description,AmountUSD"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 315,
                "method": "tools/call",
                "params": {"name": "tax_season", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"]
        if fmt == "csv":
            assert marker in sc["schedule_c_csv"]
        else:
            assert marker in sc["rendered"]

    # 6) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (316, {"demo": False}),
        (317, {"closes": "not-a-list"}),
        (318, {"demo": True, "tax_year": 1990}),
        (319, {"demo": True, "federal_marginal_pct": 90}),
        (320, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "tax_season", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v27_pricing_optimizer_tool(tmp_path: Path):
    """pricing_optimizer MCP tool supports demo, underwater SKU + elasticity overrides, folder guard, formats & errors."""
    from omni_one.packs.seller_os import make_seller_demo_folder

    # 1) Default demo -> 4+ SKUs, non-negative 30d lift, 2-pack/3-pack bundle economics
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 330,
            "method": "tools/call",
            "params": {"name": "pricing_optimizer", "arguments": {"demo": True, "seed": 42, "shop": "MCP Pricing Shop"}},
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    pr = r_demo["result"]["structuredContent"]
    assert pr["schema_version"] == "pricing-1.0"
    assert pr["shop"] == "MCP Pricing Shop"
    assert pr["sku_count"] >= 4
    assert pr["projected_30d_profit_lift_usd"] >= 0
    assert len(pr["top_bundle_opportunities"]) >= 1

    # 2) Explicit close with underwater SKU & elasticity_by_sku override
    underwater_close = {
        "shop": "Underwater MCP Shop",
        "date": "2026-10-15",
        "sku_pnl": [
            {
                "sku_norm": "heavy_mug",
                "product": "Heavy Ceramic Mug",
                "units_sold": 4,
                "gmv": 40.0,
                "fees": 4.0,
                "shipping": 24.0,
                "cogs": 28.0,
                "citation": "[orders.csv:5]",
            }
        ],
    }
    r_uw = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 331,
            "method": "tools/call",
            "params": {
                "name": "pricing_optimizer",
                "arguments": {
                    "close": underwater_close,
                    "elasticity_by_sku": {"heavy_mug": -1.5},
                    "bundle_2pack_discount_pct": 10.0,
                    "bundle_3pack_discount_pct": 15.0,
                },
            },
        }
    )
    assert r_uw is not None and r_uw["result"]["isError"] is False
    uw = r_uw["result"]["structuredContent"]
    assert uw["underwater_count"] == 1
    sku = uw["skus"][0]
    assert sku["recommended_action"] == "FIX_UNDERWATER"
    assert sku["optimal_price_usd"] > sku["break_even_price_usd"]
    assert sku["citation"] == "[orders.csv:5]"

    # 3) Safe folder inside /tmp works; path traversal rejected
    shop_dir = make_seller_demo_folder(tmp_path / "mcp_pricing_shop", seed=42)
    r_dir = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 332,
            "method": "tools/call",
            "params": {"name": "pricing_optimizer", "arguments": {"folder": str(shop_dir), "demo": False}},
        }
    )
    assert r_dir is not None and r_dir["result"]["isError"] is False
    assert r_dir["result"]["structuredContent"]["sku_count"] >= 4

    r_bad_dir = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 333,
            "method": "tools/call",
            "params": {"name": "pricing_optimizer", "arguments": {"folder": "/etc", "demo": False}},
        }
    )
    assert r_bad_dir is not None and r_bad_dir["result"]["isError"] is True

    # 4) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Unit-Economics Pricing & Bundle Optimizer"),
        ("terminal", "OMNI-ONE UNIT-ECONOMICS PRICING & BUNDLE OPTIMIZER"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 334,
                "method": "tools/call",
                "params": {"name": "pricing_optimizer", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 5) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (335, {"close": "not-a-dict"}),
        (336, {"demo": True, "default_elasticity": -0.5}),
        (337, {"demo": True, "target_margin_pct": 99.0}),
        (338, {"demo": True, "format": "csv"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "pricing_optimizer", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v28_landed_cost_tool():
    """landed_cost MCP tool supports demo + overrides, all 4 bases, custom items, formats & errors."""
    # 1) Default demo -> 4 SKUs, Hamilton exact-cent apportionment (0c residual), tariff shocks & patch
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 360,
            "method": "tools/call",
            "params": {
                "name": "landed_cost",
                "arguments": {"demo": True, "seed": 42, "shop": "MCP Landed Shop"},
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    lc = r_demo["result"]["structuredContent"]
    assert lc["schema_version"] == "landed-cost-1.0"
    assert lc["shop"] == "MCP Landed Shop"
    assert lc["allocation_basis"] == "value"
    assert lc["item_count"] == 4
    assert lc["apportionment_verified"] is True
    assert lc["apportionment_residual_cents"] == 0
    assert lc["portfolio_margin_illusion_bps"] > 0
    assert len(lc["tariff_stress_tests"]) == 4
    assert len(lc["cost_catalog_patch"]) == 4

    # 2) Demo with shared-cost & allocation_basis overrides across all 4 bases
    for basis in ("value", "weight", "units", "volume"):
        r_ov = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 361,
                "method": "tools/call",
                "params": {
                    "name": "landed_cost",
                    "arguments": {
                        "demo": True,
                        "allocation_basis": basis,
                        "freight_usd": 533.33,
                        "brokerage_usd": 177.77,
                        "insurance_usd": 88.89,
                        "target_margin_pct": 55.0,
                        "fee_rate_pct": 9.0,
                        "tariff_shock_pcts": [0.0, 15.0, 35.0],
                    },
                },
            }
        )
        assert r_ov is not None and r_ov["result"]["isError"] is False
        ov = r_ov["result"]["structuredContent"]
        assert ov["allocation_basis"] == basis
        assert ov["apportionment_verified"] is True
        assert ov["apportionment_residual_cents"] == 0
        assert len(ov["tariff_stress_tests"]) == 3

    # 3) Explicit items + shipment_id
    r_items = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 362,
            "method": "tools/call",
            "params": {
                "name": "landed_cost",
                "arguments": {
                    "items": [
                        {
                            "sku": "TOTE-X",
                            "product": "Waxed Tote",
                            "units": 30,
                            "factory_unit_cost_usd": 9.5,
                            "retail_price_usd": 45.0,
                            "category": "leather_bags",
                            "weight_kg": 0.6,
                            "citation": "[invoice_99.pdf:3]",
                        }
                    ],
                    "freight_usd": 150.0,
                    "shipment_id": "SHIP-MCP-9",
                    "shop": "Custom MCP Ship",
                },
            },
        }
    )
    assert r_items is not None and r_items["result"]["isError"] is False
    ri = r_items["result"]["structuredContent"]
    assert ri["shipment_id"] == "SHIP-MCP-9"
    assert ri["apportionment_verified"] is True
    assert ri["items"][0]["citation"] == "[invoice_99.pdf:3]"
    assert ri["cost_catalog_patch"]["waxed tote"]["citation"] == "[landed:SHIP-MCP-9:TOTE-X]"

    # 4) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Landed-Cost & Tariff Margin Shield"),
        ("terminal", "OMNI-ONE LANDED-COST & TARIFF MARGIN SHIELD"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 363,
                "method": "tools/call",
                "params": {"name": "landed_cost", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 5) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (364, {"demo": False}),
        (365, {"items": "not-a-list"}),
        (366, {"demo": True, "allocation_basis": "invalid"}),
        (367, {"demo": True, "freight_usd": -5}),
        (368, {"demo": True, "target_margin_pct": 95}),
        (369, {"demo": True, "format": "csv"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "landed_cost", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v28_dead_stock_tool(tmp_path: Path):
    """dead_stock MCP tool supports demo, inventory_items/items, close, path-guarded folder, formats & errors."""
    from omni_one.packs.seller_os import make_seller_demo_folder

    # 1) Default demo -> 6 SKUs across 5 buckets, capital conservation verified, positive cash recovery
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 370,
            "method": "tools/call",
            "params": {
                "name": "dead_stock",
                "arguments": {"demo": True, "seed": 42, "shop": "MCP DeadStock Shop"},
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    ds = r_demo["result"]["structuredContent"]
    assert ds["schema_version"] == "dead-stock-1.0"
    assert ds["shop"] == "MCP DeadStock Shop"
    assert ds["sku_count"] == 6
    assert ds["capital_conservation_verified"] is True
    assert ds["dead_and_slow_capital_usd"] > 0
    assert ds["projected_cash_freed_usd"] > 0
    assert len(ds["liquidation_candidates"]) >= 2

    # 2) Explicit inventory_items + overrides
    r_inv = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 371,
            "method": "tools/call",
            "params": {
                "name": "dead_stock",
                "arguments": {
                    "inventory_items": [
                        {
                            "sku": "OLD-01",
                            "product": "Vintage Lantern",
                            "on_hand": 80,
                            "daily_velocity": 0.0,
                            "unit_cogs_usd": 12.0,
                            "retail_price_usd": 42.0,
                            "citation": "[inventory.csv:9]",
                        }
                    ],
                    "monthly_carrying_cost_pct": 3.0,
                    "fee_rate_pct": 10.0,
                    "shipping_per_unit_usd": 5.0,
                    "holding_horizon_months": 8,
                    "markdown_tiers_pct": [0.0, 20.0, 40.0, 60.0],
                    "shop": "Custom MCP Inv",
                },
            },
        }
    )
    assert r_inv is not None and r_inv["result"]["isError"] is False
    ri = r_inv["result"]["structuredContent"]
    assert ri["shop"] == "Custom MCP Inv"
    assert ri["capital_conservation_verified"] is True
    assert ri["total_trapped_capital_usd"] == 960.0
    assert ri["skus"][0]["classification"] == "DEAD_STOCK"
    assert ri["skus"][0]["citation"] == "[inventory.csv:9]"

    # 3) Explicit close dict + path-guarded folder inside /tmp (/etc rejected)
    c_demo, _ = mcp._build_demo_close_and_proof(seed=42, shop="Close DeadStock Shop")
    r_cls = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 372,
            "method": "tools/call",
            "params": {"name": "dead_stock", "arguments": {"close": c_demo}},
        }
    )
    assert r_cls is not None and r_cls["result"]["isError"] is False
    assert r_cls["result"]["structuredContent"]["capital_conservation_verified"] is True

    shop_dir = make_seller_demo_folder(tmp_path / "mcp_dead_stock_shop", seed=42)
    r_dir = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 373,
            "method": "tools/call",
            "params": {"name": "dead_stock", "arguments": {"folder": str(shop_dir), "demo": False}},
        }
    )
    assert r_dir is not None and r_dir["result"]["isError"] is False
    assert r_dir["result"]["structuredContent"]["capital_conservation_verified"] is True

    r_bad_dir = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 374,
            "method": "tools/call",
            "params": {"name": "dead_stock", "arguments": {"folder": "/etc", "demo": False}},
        }
    )
    assert r_bad_dir is not None and r_bad_dir["result"]["isError"] is True

    # 4) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Dead-Stock, Carrying-Cost & Liquidation Planner"),
        ("terminal", "OMNI-ONE DEAD-STOCK, CARRYING-COST & LIQUIDATION PLANNER"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 375,
                "method": "tools/call",
                "params": {"name": "dead_stock", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 5) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (376, {"demo": False}),
        (377, {"inventory_items": "not-a-list"}),
        (378, {"close": "not-a-dict"}),
        (379, {"demo": True, "monthly_carrying_cost_pct": 50}),
        (380, {"demo": True, "holding_horizon_months": 0}),
        (381, {"demo": True, "format": "csv"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "dead_stock", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v30_ad_roas_tool(tmp_path: Path):
    """ad_roas MCP tool supports demo, campaigns, close, path-guarded folder, formats & error guards."""
    from omni_one.packs.seller_os import make_seller_demo_folder

    # 1) Default demo -> 6 campaigns across all 4 verdicts, budget conservation verified
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 390,
            "method": "tools/call",
            "params": {
                "name": "ad_roas",
                "arguments": {"demo": True, "seed": 42, "shop": "MCP AdRoas Shop"},
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    ar = r_demo["result"]["structuredContent"]
    assert ar["schema_version"] == "ad-roas-1.0"
    assert ar["shop"] == "MCP AdRoas Shop"
    assert ar["campaign_count"] == 6
    assert ar["budget_conservation_verified"] is True
    assert ar["projected_30d_profit_lift_usd"] > 0

    # 2) Explicit campaigns + explicit contribution_margin_pct
    r_camp = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 391,
            "method": "tools/call",
            "params": {
                "name": "ad_roas",
                "arguments": {
                    "campaigns": [
                        {
                            "campaign_id": "G-01",
                            "channel": "google",
                            "name": "High Intent",
                            "spend_usd": 150.0,
                            "attributed_revenue_usd": 750.0,
                            "orders": 15,
                            "clicks": 200,
                            "citation": "[ads.csv:2]",
                        },
                        {
                            "campaign_id": "T-02",
                            "channel": "tiktok_ads",
                            "name": "Cold Broad",
                            "spend_usd": 200.0,
                            "attributed_revenue_usd": 140.0,
                            "orders": 3,
                            "clicks": 500,
                            "citation": "[ads.csv:3]",
                        },
                    ],
                    "contribution_margin_pct": 50.0,
                    "target_profit_margin_pct": 10.0,
                    "period_days": 14,
                    "shop": "Custom MCP Ad Shop",
                },
            },
        }
    )
    assert r_camp is not None and r_camp["result"]["isError"] is False
    rc = r_camp["result"]["structuredContent"]
    assert rc["contribution_margin_source"] == "explicit"
    assert rc["break_even_roas"] == 2.0
    assert rc["budget_conservation_verified"] is True
    assert rc["campaigns"][0]["citation"] == "[ads.csv:2]"

    # 3) Derive contribution margin from close & path-guarded folder inside /tmp (/etc rejected)
    c_demo, _ = mcp._build_demo_close_and_proof(seed=42, shop="Close Ad Shop")
    r_cls = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 392,
            "method": "tools/call",
            "params": {"name": "ad_roas", "arguments": {"demo": True, "close": c_demo}},
        }
    )
    assert r_cls is not None and r_cls["result"]["isError"] is False
    assert r_cls["result"]["structuredContent"]["contribution_margin_source"] == "daily_close"
    assert r_cls["result"]["structuredContent"]["contribution_margin_pct"] == 61.71

    shop_dir = make_seller_demo_folder(tmp_path / "mcp_ad_roas_shop", seed=42)
    r_dir = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 393,
            "method": "tools/call",
            "params": {"name": "ad_roas", "arguments": {"demo": True, "folder": str(shop_dir)}},
        }
    )
    assert r_dir is not None and r_dir["result"]["isError"] is False
    assert r_dir["result"]["structuredContent"]["contribution_margin_source"] == "daily_close"

    r_bad_dir = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 394,
            "method": "tools/call",
            "params": {"name": "ad_roas", "arguments": {"demo": True, "folder": "/etc"}},
        }
    )
    assert r_bad_dir is not None and r_bad_dir["result"]["isError"] is True

    # 4) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Ad-Spend POAS & Stop-Loss Reallocator"),
        ("terminal", "OMNI-ONE AD-SPEND POAS & STOP-LOSS REALLOCATOR"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 395,
                "method": "tools/call",
                "params": {"name": "ad_roas", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 5) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (396, {"demo": False}),
        (397, {"campaigns": "not-a-list"}),
        (398, {"demo": True, "close": "not-a-dict"}),
        (399, {"demo": True, "contribution_margin_pct": 0}),
        (400, {"demo": True, "period_days": 0}),
        (401, {"demo": True, "format": "csv"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "ad_roas", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v30_cfo_brief_tool(tmp_path: Path):
    """cfo_brief MCP tool orchestrates 10 engines, verifies by default, path-guards folder & html_out, and renders formats."""
    from omni_one.packs.cfo_orchestrator import CFO_HTML_CSP
    from omni_one.packs.seller_os import make_seller_demo_folder

    # 1) Default demo -> 10 engines, Merkle root, impact conservation, verify=True by default
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 410,
            "method": "tools/call",
            "params": {
                "name": "cfo_brief",
                "arguments": {"demo": True, "seed": 42, "shop": "MCP CFO Shop"},
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    cfo = r_demo["result"]["structuredContent"]
    assert cfo["schema_version"] == "cfo-brief-1.0"
    assert cfo["shop"] == "MCP CFO Shop"
    assert cfo["engine_count"] == 10
    assert cfo["impact_conservation_verified"] is True
    assert len(cfo["cfo_brief_merkle_root"]) == 64
    assert cfo["verification"]["verified"] is True
    assert "html_brief" not in cfo

    # 2) verify=False omits verification; html_out writes zero-CDN strict-CSP HTML inside /tmp (/etc blocked)
    out_html = tmp_path / "mcp_cfo_brief.html"
    r_out = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 411,
            "method": "tools/call",
            "params": {
                "name": "cfo_brief",
                "arguments": {
                    "demo": True,
                    "verify": False,
                    "include_html": True,
                    "html_out": str(out_html),
                },
            },
        }
    )
    assert r_out is not None and r_out["result"]["isError"] is False
    ro = r_out["result"]["structuredContent"]
    assert "verification" not in ro
    assert "<!DOCTYPE html>" in ro["html_brief"]
    assert ro["html_out"] == str(out_html)
    assert ro["html_bytes"] > 1000
    assert len(ro["html_sha256"]) == 64
    assert out_html.is_file()
    html_text = out_html.read_text(encoding="utf-8")
    assert CFO_HTML_CSP in html_text
    assert "https://" not in html_text

    r_bad_out = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 412,
            "method": "tools/call",
            "params": {
                "name": "cfo_brief",
                "arguments": {"demo": True, "html_out": "/etc/evil_cfo.html"},
            },
        }
    )
    assert r_bad_out is not None and r_bad_out["result"]["isError"] is True

    # 3) Explicit close + proof & path-guarded folder (/etc rejected)
    c_demo, p_demo = mcp._build_demo_close_and_proof(seed=42, shop="Explicit CFO Shop")
    r_cls = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 413,
            "method": "tools/call",
            "params": {
                "name": "cfo_brief",
                "arguments": {"close": c_demo, "proof": p_demo},
            },
        }
    )
    assert r_cls is not None and r_cls["result"]["isError"] is False
    rc = r_cls["result"]["structuredContent"]
    assert rc["shop"] == "Explicit CFO Shop"
    assert rc["engine_count"] == 10
    assert rc["verification"]["verified"] is True

    shop_dir = make_seller_demo_folder(tmp_path / "mcp_cfo_shop", seed=42)
    r_dir = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 414,
            "method": "tools/call",
            "params": {"name": "cfo_brief", "arguments": {"folder": str(shop_dir), "demo": False}},
        }
    )
    assert r_dir is not None and r_dir["result"]["isError"] is False
    assert r_dir["result"]["structuredContent"]["verification"]["verified"] is True

    r_bad_dir = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 415,
            "method": "tools/call",
            "params": {"name": "cfo_brief", "arguments": {"folder": "/etc", "demo": False}},
        }
    )
    assert r_bad_dir is not None and r_bad_dir["result"]["isError"] is True

    # 4) Markdown, terminal & html formats
    for fmt, marker in (
        ("markdown", "## Omni-One Autonomous CFO Decision Brief"),
        ("terminal", "OMNI-ONE AUTONOMOUS CFO DECISION BRIEF"),
        ("html", "<!DOCTYPE html>"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 416,
                "method": "tools/call",
                "params": {"name": "cfo_brief", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 5) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (417, {"demo": False}),
        (418, {"close": "not-a-dict"}),
        (419, {"demo": True, "proof": "not-a-dict"}),
        (420, {"demo": True, "opening_cash_usd": "bad"}),
        (421, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "cfo_brief", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v31_subscriptions_tool():
    """subscriptions MCP tool computes MRR/ARR waterfall, NRR/GRR, Quick Ratio, dunning queue, formats & rejects invalid args."""
    # 1) Default demo
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 430,
            "method": "tools/call",
            "params": {
                "name": "subscriptions",
                "arguments": {
                    "demo": True,
                    "seed": 42,
                    "gross_margin_pct": 65.0,
                    "period_label": "2026-11",
                    "shop": "MCP Subs Shop",
                },
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    sub = r_demo["result"]["structuredContent"]
    assert sub["schema_version"] == "subscriptions-1.0"
    assert sub["shop"] == "MCP Subs Shop"
    assert sub["period_label"] == "2026-11"
    assert sub["status"] == "HYPERGROWTH"
    assert sub["record_count"] == 15
    assert sub["ending_mrr_usd"] == 1066.0
    assert sub["arr_usd"] == 12792.0
    assert sub["mrr_conservation_verified"] is True
    assert len(sub["dunning_recovery_queue"]) == 3

    # 2) Explicit custom records
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 431,
            "method": "tools/call",
            "params": {
                "name": "subscriptions",
                "arguments": {
                    "records": [
                        {
                            "subscriber_id": "M-1",
                            "plan": "Studio ($149/mo)",
                            "status": "EXPANDED",
                            "prev_mrr_usd": 59.0,
                            "curr_mrr_usd": 149.0,
                            "citation": "[subs.csv:2]",
                        },
                        {
                            "subscriber_id": "M-2",
                            "plan": "Starter ($29/mo)",
                            "status": "CHURNED",
                            "prev_mrr_usd": 29.0,
                            "curr_mrr_usd": 0.0,
                            "citation": "[subs.csv:3]",
                        },
                    ],
                    "gross_margin_pct": 70.0,
                    "period_label": "2026-12",
                    "shop": "Custom MCP Subs",
                },
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["shop"] == "Custom MCP Subs"
    assert rc["period_label"] == "2026-12"
    assert rc["gross_margin_pct"] == 70.0
    assert rc["mrr_conservation_verified"] is True
    assert rc["ending_mrr_usd"] == 149.0
    assert rc["expansion_mrr_usd"] == 90.0
    assert rc["churned_mrr_usd"] == 29.0

    # 3) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Subscription & Recurring Revenue Engine"),
        ("terminal", "OMNI-ONE SUBSCRIPTION & RECURRING REVENUE ENGINE"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 432,
                "method": "tools/call",
                "params": {"name": "subscriptions", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 4) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (433, {"demo": False}),
        (434, {"records": "not-a-list"}),
        (435, {"records": [123]}),
        (436, {"demo": True, "gross_margin_pct": 0}),
        (437, {"demo": True, "gross_margin_pct": 105}),
        (438, {"demo": True, "seed": True}),
        (439, {"demo": True, "format": "csv"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "subscriptions", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v31_nexus_tool():
    """nexus MCP tool evaluates all 51 US jurisdictions, supports registered_states & approaching_pct, formats & rejects invalid args."""
    # 1) Default demo
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 440,
            "method": "tools/call",
            "params": {
                "name": "nexus",
                "arguments": {"demo": True, "seed": 42, "shop": "MCP Nexus Shop"},
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    nx = r_demo["result"]["structuredContent"]
    assert nx["schema_version"] == "nexus-1.0"
    assert nx["shop"] == "MCP Nexus Shop"
    assert nx["jurisdiction_count"] == 51
    assert nx["sales_conservation_verified"] is True
    assert nx["triggered_states"] == ["FL", "GA"]
    assert nx["approaching_states"] == ["WA", "PA"]
    assert nx["exempt_states"] == ["OR"]

    # 2) Explicit orders + registered_states & approaching_pct
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 441,
            "method": "tools/call",
            "params": {
                "name": "nexus",
                "arguments": {
                    "orders": [
                        {"order_id": "N-1", "state": "NY", "gross_sales_usd": 525000.0, "order_count": 120},
                        {"order_id": "N-2", "state": "FL", "gross_sales_usd": 120000.0, "order_count": 210},
                        {"order_id": "N-3", "state": "WA", "gross_sales_usd": 78000.0, "order_count": 100},
                    ],
                    "registered_states": ["FL"],
                    "approaching_pct": 75.0,
                    "shop": "Custom MCP Nexus",
                },
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["shop"] == "Custom MCP Nexus"
    assert rc["sales_conservation_verified"] is True
    assert rc["triggered_states"] == ["NY"]
    assert rc["registered_states"] == ["FL"]
    assert rc["approaching_states"] == ["WA"]

    # 3) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One US 50-State (+DC) Economic Nexus Monitor"),
        ("terminal", "OMNI-ONE US 50-STATE (+DC) ECONOMIC NEXUS MONITOR"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 442,
                "method": "tools/call",
                "params": {"name": "nexus", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 4) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (443, {"demo": False}),
        (444, {"orders": "not-a-list"}),
        (445, {"orders": [123]}),
        (446, {"demo": True, "approaching_pct": 0}),
        (447, {"demo": True, "approaching_pct": 100}),
        (448, {"demo": True, "registered_states": "NY"}),
        (449, {"demo": True, "seed": True}),
        (450, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "nexus", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v32_payouts_tool():
    """payouts MCP tool reconciles multi-processor batches, verifies 0c conservation & clearing journal, supports formats & rejects invalid args."""
    # 1) Default demo
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 460,
            "method": "tools/call",
            "params": {
                "name": "payouts",
                "arguments": {"demo": True, "seed": 42, "shop": "MCP Payouts Shop"},
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    po = r_demo["result"]["structuredContent"]
    assert po["schema_version"] == "payouts-1.0"
    assert po["shop"] == "MCP Payouts Shop"
    assert po["status"] == "DISCREPANCY_FOUND"
    assert po["batch_count"] == 5
    assert po["deposit_count"] == 5
    assert po["total_expected_payout_usd"] == 19595.56
    assert po["total_bank_deposited_usd"] == 16551.91
    assert po["net_variance_usd"] == -3043.65
    assert po["reconciliation_conservation_verified"] is True
    assert po["clearing_journal_balanced"] is True

    # 2) Explicit batches + bank_deposits
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 461,
            "method": "tools/call",
            "params": {
                "name": "payouts",
                "arguments": {
                    "batches": [
                        {
                            "payout_id": "PAY-MCP-1",
                            "processor": "stripe",
                            "gross_sales_usd": 1000.0,
                            "refunds_usd": 40.0,
                            "processor_fees_usd": 30.0,
                            "citation": "[payout.csv:2]",
                        }
                    ],
                    "bank_deposits": [
                        {
                            "deposit_id": "DEP-MCP-1",
                            "payout_id": "PAY-MCP-1",
                            "processor": "stripe",
                            "amount_usd": 930.0,
                            "citation": "[bank.csv:2]",
                        }
                    ],
                    "shop": "Custom MCP Payouts",
                },
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["shop"] == "Custom MCP Payouts"
    assert rc["status"] == "RECONCILED"
    assert rc["net_variance_cents"] == 0
    assert rc["reconciliation_conservation_verified"] is True
    assert rc["clearing_journal_balanced"] is True

    # 3) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Multi-Processor Payout & Bank Settlement Reconciler"),
        ("terminal", "OMNI-ONE MULTI-PROCESSOR PAYOUT & BANK SETTLEMENT RECONCILER"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 462,
                "method": "tools/call",
                "params": {"name": "payouts", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 4) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (463, {"demo": False}),
        (464, {"batches": "not-a-list"}),
        (465, {"batches": [123]}),
        (466, {"bank_deposits": "bad"}),
        (467, {"batches": [{"gross_sales_usd": -5}]}),
        (468, {"demo": True, "seed": True}),
        (469, {"demo": True, "format": "csv"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "payouts", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v32_chargebacks_tool():
    """chargebacks MCP tool audits Visa VAMP / Mastercard ECP, redacts PII, supports formats & rejects invalid args."""
    # 1) Default demo
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 470,
            "method": "tools/call",
            "params": {
                "name": "chargebacks",
                "arguments": {
                    "demo": True,
                    "seed": 42,
                    "dispute_fee_usd": 15.0,
                    "salt": "omni-one-v32",
                    "shop": "MCP Shield Shop",
                },
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    cb = r_demo["result"]["structuredContent"]
    assert cb["schema_version"] == "chargeback-1.0"
    assert cb["shop"] == "MCP Shield Shop"
    assert cb["overall_status"] == "NETWORK_BREACH"
    assert cb["visa_vamp_status"] == "BREACH"
    assert cb["mastercard_ecp_status"] == "BREACH"
    assert cb["total_orders"] == 350
    assert cb["chargeback_count"] == 4
    assert cb["loss_conservation_verified"] is True
    assert cb["pii_redacted"] is True
    assert "serial.buyer@example.com" not in r_demo["result"]["content"][0]["text"]

    # 2) Explicit events + custom dispute_fee_usd & salt
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 471,
            "method": "tools/call",
            "params": {
                "name": "chargebacks",
                "arguments": {
                    "events": [
                        {"event_id": "O-1", "event_type": "ORDER", "order_count": 200, "amount_usd": 9000.0, "sku": "SKU-X"},
                        {
                            "event_id": "CB-1",
                            "event_type": "CHARGEBACK",
                            "amount_usd": 110.0,
                            "sku": "SKU-X",
                            "customer_email": "mcp.secret@private.example",
                            "reason_code": "fraudulent",
                            "dispute_status": "OPEN",
                            "has_avs_match": True,
                            "has_delivery_proof": True,
                        },
                    ],
                    "dispute_fee_usd": 20.0,
                    "salt": "mcp-custom-salt",
                    "shop": "Custom MCP Shield",
                },
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["shop"] == "Custom MCP Shield"
    assert rc["visa_vamp_status"] == "COMPLIANT"
    assert rc["dispute_fee_usd"] == 20.0
    assert rc["recoverable_open_usd"] == 130.0
    assert rc["loss_conservation_verified"] is True
    assert rc["pii_redacted"] is True
    assert "mcp.secret@private.example" not in r_custom["result"]["content"][0]["text"]

    # 3) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Chargeback VAMP/ECP & Return-Fraud Defense Shield"),
        ("terminal", "OMNI-ONE CHARGEBACK VAMP/ECP & RETURN-FRAUD SHIELD"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 472,
                "method": "tools/call",
                "params": {"name": "chargebacks", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 4) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (473, {"demo": False}),
        (474, {"events": "not-a-list"}),
        (475, {"events": [123]}),
        (476, {"demo": True, "dispute_fee_usd": -1}),
        (477, {"demo": True, "salt": 999}),
        (478, {"demo": True, "seed": True}),
        (479, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "chargebacks", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v33_statements_tool(tmp_path: Path):
    """statements MCP tool builds 4-way exact-cent GAAP 3-statement pack, supports custom period_data, HTML, formats & errors."""
    # 1) Default demo
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 480,
            "method": "tools/call",
            "params": {
                "name": "statements",
                "arguments": {
                    "demo": True,
                    "seed": 42,
                    "shop": "MCP GAAP Brand",
                },
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    st = r_demo["result"]["structuredContent"]
    assert st["schema_version"] == "statements-1.0"
    assert st["shop"] == "MCP GAAP Brand"
    assert st["three_statement_tied_out"] is True
    assert st["balance_sheet_balanced"] is True
    assert st["retained_earnings_reconciled"] is True
    assert st["cash_flow_reconciled"] is True
    assert st["income_statement"]["net_income_usd"] == 56627.6
    assert st["balance_sheet"]["total_assets_usd"] == 467360.0
    assert "html_report" not in st

    # 2) include_html=True + html_out file
    out_html = tmp_path / "mcp_statements.html"
    r_html_out = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 481,
            "method": "tools/call",
            "params": {
                "name": "statements",
                "arguments": {
                    "demo": True,
                    "include_html": True,
                    "html_out": str(out_html),
                },
            },
        }
    )
    assert r_html_out is not None and r_html_out["result"]["isError"] is False
    sc_out = r_html_out["result"]["structuredContent"]
    assert "<!DOCTYPE html>" in sc_out["html_report"]
    assert out_html.exists()
    assert sc_out["html_bytes"] > 1000
    assert len(sc_out["html_sha256"]) == 64

    # 3) Explicit custom period_data
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 482,
            "method": "tools/call",
            "params": {
                "name": "statements",
                "arguments": {
                    "period_data": {
                        "shop": "Custom MCP GAAP",
                        "period_label": "2026-Q4",
                        "as_of_date": "2026-12-31",
                        "opening_balance_sheet": {
                            "cash_usd": 30000.0,
                            "contributed_capital_usd": 30000.0,
                        },
                        "income_activity": {
                            "gross_revenue_usd": 20000.0,
                            "cogs_usd": 8000.0,
                            "income_tax_rate_pct": 25.0,
                        },
                    },
                },
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["shop"] == "Custom MCP GAAP"
    assert rc["income_statement"]["net_income_usd"] == 9000.0
    assert rc["three_statement_tied_out"] is True

    # 4) Markdown, terminal & html formats
    for fmt, marker in (
        ("markdown", "## Omni-One GAAP 3-Statement Financial Package"),
        ("terminal", "OMNI-ONE GAAP 3-STATEMENT FINANCIAL PACKAGE"),
        ("html", "default-src 'none'; style-src 'unsafe-inline'; img-src data:;"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 483,
                "method": "tools/call",
                "params": {"name": "statements", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 5) Invalid arguments -> isError=True (including unbalanced opening balance sheet)
    for bad_id, bad_args in (
        (484, {"demo": False}),
        (485, {"period_data": "not-a-dict"}),
        (
            486,
            {
                "period_data": {
                    "opening_balance_sheet": {"cash_usd": 100.0, "contributed_capital_usd": 50.0},
                }
            },
        ),
        (487, {"demo": True, "seed": True}),
        (488, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "statements", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v33_rebalance_tool():
    """rebalance MCP tool computes safety stock & ROI-positive transfers, supports nodes+lanes, formats & errors."""
    # 1) Default demo
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 490,
            "method": "tools/call",
            "params": {
                "name": "rebalance",
                "arguments": {
                    "demo": True,
                    "seed": 42,
                    "shop": "MCP Rebalance Shop",
                },
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    rb = r_demo["result"]["structuredContent"]
    assert rb["schema_version"] == "rebalance-1.0"
    assert rb["shop"] == "MCP Rebalance Shop"
    assert rb["node_count"] == 4
    assert rb["sku_count"] == 4
    assert rb["transfer_count"] == 5
    assert rb["total_units_transferred"] == 1350
    assert rb["after_critical_stockout_count"] == 0
    assert rb["unit_conservation_verified"] is True
    assert rb["financial_conservation_verified"] is True
    assert rb["status"] == "REBALANCE_RECOMMENDED"

    # 2) Explicit nodes + lanes + custom tuning params
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 491,
            "method": "tools/call",
            "params": {
                "name": "rebalance",
                "arguments": {
                    "nodes": [
                        {
                            "node_id": "WH-1",
                            "sku": "SKU-Z",
                            "on_hand": 450,
                            "daily_demand": 5.0,
                            "daily_std_dev": 1.0,
                            "lead_time_days": 6,
                            "unit_price_usd": 45.0,
                            "unit_cost_usd": 15.0,
                        },
                        {
                            "node_id": "WH-2",
                            "sku": "SKU-Z",
                            "on_hand": 12,
                            "daily_demand": 10.0,
                            "daily_std_dev": 2.0,
                            "lead_time_days": 6,
                            "unit_price_usd": 45.0,
                            "unit_cost_usd": 15.0,
                        },
                    ],
                    "lanes": [
                        {"from_node": "WH-1", "to_node": "WH-2", "unit_transfer_cost_usd": 1.80, "transit_days": 3}
                    ],
                    "service_level": 0.99,
                    "target_cover_days": 25,
                    "min_donor_cover_days": 30,
                    "default_lane_cost_usd": 2.75,
                    "shop": "Custom MCP Rebalance",
                },
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["shop"] == "Custom MCP Rebalance"
    assert rc["service_level"] == 0.99
    assert rc["z_score"] == 2.33
    assert rc["transfer_count"] == 1
    assert rc["unit_conservation_verified"] is True
    assert rc["financial_conservation_verified"] is True

    # 3) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Multi-Warehouse Inventory Rebalancer"),
        ("terminal", "OMNI-ONE MULTI-WAREHOUSE INVENTORY REBALANCER"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 492,
                "method": "tools/call",
                "params": {"name": "rebalance", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 4) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (493, {"demo": False}),
        (494, {"nodes": "not-a-list"}),
        (495, {"nodes": [123]}),
        (496, {"lanes": "not-a-list"}),
        (497, {"demo": True, "service_level": 1.5}),
        (498, {"demo": True, "target_cover_days": 40, "min_donor_cover_days": 30}),
        (499, {"demo": True, "seed": True}),
        (500, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "rebalance", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v34_ar_aging_tool():
    """ar_aging MCP tool computes GAAP aging, DSO & CECL allowance, supports custom invoices+accounts, formats & errors."""
    # 1) Default demo
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 510,
            "method": "tools/call",
            "params": {
                "name": "ar_aging",
                "arguments": {
                    "demo": True,
                    "seed": 42,
                    "shop": "MCP Wholesale Shop",
                },
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    ar = r_demo["result"]["structuredContent"]
    assert ar["schema_version"] == "ar_aging-1.0"
    assert ar["shop"] == "MCP Wholesale Shop"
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

    # 2) Explicit invoices + accounts + overrides
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 511,
            "method": "tools/call",
            "params": {
                "name": "ar_aging",
                "arguments": {
                    "accounts": [
                        {
                            "account_id": "ACC-A",
                            "account_name": "Alpha Wholesale",
                            "credit_limit_usd": 5000.0,
                            "terms": "NET30",
                        },
                    ],
                    "invoices": [
                        {
                            "invoice_id": "INV-A1",
                            "account_id": "ACC-A",
                            "issue_date": "2026-07-01",
                            "due_date": "2026-07-31",
                            "amount_usd": 3500.0,
                            "paid_usd": 500.0,
                            "citation": "[ar:2]",
                        },
                    ],
                    "as_of_date": "2026-11-15",
                    "period_credit_sales_usd": 6000.0,
                    "period_days": 30,
                    "shop": "Custom MCP AR",
                },
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["shop"] == "Custom MCP AR"
    assert rc["total_open_ar_usd"] == 3000.0
    assert rc["dso_days"] == 15.0
    assert rc["blocked_account_count"] == 1
    assert rc["ar_conservation_verified"] is True
    assert rc["allowance_conservation_verified"] is True

    # 3) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One B2B Wholesale AR Aging, DSO & CECL Credit Shield"),
        ("terminal", "OMNI-ONE B2B WHOLESALE AR AGING, DSO & CECL CREDIT SHIELD"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 512,
                "method": "tools/call",
                "params": {"name": "ar_aging", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 4) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (513, {"demo": False}),
        (514, {"invoices": "not-a-list"}),
        (515, {"invoices": [123]}),
        (516, {"accounts": "not-a-list"}),
        (517, {"ledger_data": "bad"}),
        (518, {"demo": True, "as_of_date": "2026-02-30"}),
        (519, {"demo": True, "period_days": 0}),
        (520, {"demo": True, "period_credit_sales_usd": -10}),
        (521, {"demo": True, "seed": True}),
        (522, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "ar_aging", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v34_promo_audit_tool():
    """promo_audit MCP tool detects coupon leaks & discount stacking with 0c conservation, formats & errors."""
    # 1) Default demo
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 530,
            "method": "tools/call",
            "params": {
                "name": "promo_audit",
                "arguments": {
                    "demo": True,
                    "seed": 42,
                    "shop": "MCP Promo Shop",
                },
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    pa = r_demo["result"]["structuredContent"]
    assert pa["schema_version"] == "promo-1.0"
    assert pa["shop"] == "MCP Promo Shop"
    assert pa["status"] == "MARGIN_BLEED_ALERT"
    assert pa["total_orders"] == 19
    assert pa["stacked_order_count"] == 3
    assert pa["negative_margin_order_count"] == 9
    assert pa["discount_conservation_verified"] is True
    assert pa["discount_conservation_residual_cents"] == 0
    assert pa["profit_conservation_verified"] is True
    assert pa["profit_conservation_residual_cents"] == 0
    assert pa["projected_30d_margin_saved_usd"] == 763.93

    # 2) Explicit orders wrapper + policy thresholds
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 531,
            "method": "tools/call",
            "params": {
                "name": "promo_audit",
                "arguments": {
                    "orders": {
                        "shop": "Custom MCP Promo",
                        "restricted_codes": ["VIP50"],
                        "orders": [
                            {
                                "order_id": "M-1",
                                "gross_price_usd": 100.0,
                                "discount_usd": 50.0,
                                "cogs_usd": 45.0,
                                "shipping_usd": 8.0,
                                "fee_usd": 2.0,
                                "promo_codes": ["VIP50"],
                                "citation": "[orders:1]",
                            },
                            {
                                "order_id": "M-2",
                                "gross_price_usd": 100.0,
                                "discount_usd": 50.0,
                                "cogs_usd": 45.0,
                                "shipping_usd": 8.0,
                                "fee_usd": 2.0,
                                "promo_codes": ["VIP50"],
                                "citation": "[orders:2]",
                            },
                        ],
                    },
                    "max_discount_cap_pct": 20.0,
                    "min_margin_floor_pct": 12.0,
                    "leak_usage_threshold": 2,
                    "period_days": 14,
                },
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["shop"] == "Custom MCP Promo"
    assert rc["max_discount_cap_pct"] == 20.0
    assert rc["min_margin_floor_pct"] == 12.0
    assert rc["leak_usage_threshold"] == 2
    assert rc["period_days"] == 14
    assert rc["discount_conservation_verified"] is True
    assert rc["profit_conservation_verified"] is True
    assert "LEAKED_CODE_SPIKE" in rc["by_code"][0]["flags"]

    # 3) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Promo, Coupon & Discount-Stacking Margin Auditor"),
        ("terminal", "OMNI-ONE PROMO, COUPON & DISCOUNT-STACKING MARGIN AUDITOR"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 532,
                "method": "tools/call",
                "params": {"name": "promo_audit", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 4) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (533, {"demo": False}),
        (534, {"orders": "not-a-list"}),
        (535, {"orders": [123]}),
        (536, {"demo": True, "max_discount_cap_pct": 120}),
        (537, {"demo": True, "min_margin_floor_pct": -5}),
        (538, {"demo": True, "leak_usage_threshold": 0}),
        (539, {"demo": True, "period_days": 0}),
        (540, {"demo": True, "seed": True}),
        (541, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "promo_audit", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v35_budget_variance_tool():
    """budget_variance MCP tool computes 3-way 0c conserved BvA, SKU PV & FY reforecast, supports custom inputs, formats & errors."""
    # 1) Default demo
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 550,
            "method": "tools/call",
            "params": {
                "name": "budget_variance",
                "arguments": {
                    "demo": True,
                    "seed": 42,
                    "shop": "MCP FP&A Shop",
                },
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    bv = r_demo["result"]["structuredContent"]
    assert bv["schema_version"] == "budget-1.0"
    assert bv["shop"] == "MCP FP&A Shop"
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
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 551,
            "method": "tools/call",
            "params": {
                "name": "budget_variance",
                "arguments": {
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
                            "sku": "SKU-MUG",
                            "name": "Mug",
                            "budget_units": 5000,
                            "actual_units": 5750,
                            "budget_price_usd": 20.0,
                            "actual_price_usd": 20.0,
                            "citation": "[pv:2]",
                        }
                    ],
                    "material_threshold_pct": 10.0,
                    "shop": "Custom MCP FP&A",
                },
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["shop"] == "Custom MCP FP&A"
    assert rc["status"] == "BEATING_PLAN"
    assert rc["net_income_variance_usd"] == 13000.0
    assert rc["material_threshold_pct"] == 10.0
    assert rc["material_driver_count"] == 1
    assert rc["variance_conservation_verified"] is True
    assert rc["pv_conservation_verified"] is True
    assert rc["reforecast_conservation_verified"] is True

    # 3) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One FP&A Operating Budget-vs-Actuals & Price/Volume Variance"),
        ("terminal", "OMNI-ONE FP&A BUDGET-VS-ACTUALS & PRICE/VOLUME ENGINE"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 552,
                "method": "tools/call",
                "params": {"name": "budget_variance", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 4) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (553, {"demo": False}),
        (554, {"plan_data": "not-a-dict"}),
        (555, {"lines": "not-a-list"}),
        (556, {"lines": [123]}),
        (557, {"sku_pv": "not-a-list"}),
        (558, {"demo": True, "material_threshold_pct": -5}),
        (559, {"demo": True, "seed": True}),
        (560, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "budget_variance", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v35_suppliers_tool():
    """suppliers MCP tool scores supplier OTIF & unit cost creep with 0c conservation, formats & errors."""
    # 1) Default demo
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 570,
            "method": "tools/call",
            "params": {
                "name": "suppliers",
                "arguments": {
                    "demo": True,
                    "seed": 42,
                    "shop": "MCP Procurement Shop",
                },
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    sp = r_demo["result"]["structuredContent"]
    assert sp["schema_version"] == "supplier-1.0"
    assert sp["shop"] == "MCP Procurement Shop"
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

    # 2) Explicit purchase_orders + custom SLA thresholds
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 571,
            "method": "tools/call",
            "params": {
                "name": "suppliers",
                "arguments": {
                    "purchase_orders": {
                        "shop": "Custom MCP Procurement",
                        "pos": [
                            {
                                "po_id": "PO-M1",
                                "supplier_id": "SUP-APEX",
                                "supplier_name": "Apex Factory",
                                "sku": "SKU-MUG",
                                "ordered_qty": 200,
                                "received_qty": 200,
                                "defect_qty": 0,
                                "promised_lead_days": 14,
                                "actual_lead_days": 13,
                                "contract_unit_cost_usd": 10.0,
                                "actual_unit_cost_usd": 10.6,
                                "citation": "[po:1]",
                            }
                        ],
                    },
                    "creep_alert_bps": 250,
                    "otif_floor_pct": 95.0,
                    "defect_ceiling_pct": 1.0,
                },
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["shop"] == "Custom MCP Procurement"
    assert rc["creep_alert_bps"] == 250
    assert rc["otif_floor_pct"] == 95.0
    assert rc["defect_ceiling_pct"] == 1.0
    assert rc["total_overcharge_usd"] == 120.0
    assert rc["suppliers"][0]["verdict"] == "NEGOTIATE_REBATE"
    assert rc["creep_conservation_verified"] is True
    assert rc["score_conservation_verified"] is True

    # 3) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Supplier OTIF Scorecard & Cost-Creep Auditor"),
        ("terminal", "OMNI-ONE SUPPLIER OTIF SCORECARD & UNIT COST-CREEP AUDITOR"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 572,
                "method": "tools/call",
                "params": {"name": "suppliers", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 4) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (573, {"demo": False}),
        (574, {"pos": "not-a-list"}),
        (575, {"pos": [123]}),
        (576, {"purchase_orders": "not-a-list"}),
        (577, {"demo": True, "creep_alert_bps": -1}),
        (578, {"demo": True, "otif_floor_pct": 150}),
        (579, {"demo": True, "defect_ceiling_pct": -1}),
        (580, {"demo": True, "seed": True}),
        (581, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "suppliers", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v36_payroll_tool():
    """payroll MCP tool computes 0c conserved payroll burden, marginal commissions, LER & balanced accrual journal."""
    # 1) Default demo
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 590,
            "method": "tools/call",
            "params": {
                "name": "payroll",
                "arguments": {
                    "demo": True,
                    "seed": 42,
                    "shop": "MCP Payroll Shop",
                },
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    py = r_demo["result"]["structuredContent"]
    assert py["schema_version"] == "payroll-1.0"
    assert py["shop"] == "MCP Payroll Shop"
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

    # 2) Explicit employees + net_revenue_usd & gross_profit_usd
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 591,
            "method": "tools/call",
            "params": {
                "name": "payroll",
                "arguments": {
                    "employees": [
                        {
                            "employee_id": "EMP-M1",
                            "name": "Jordan Park",
                            "department": "FULFILLMENT",
                            "fte": 1.0,
                            "is_direct_labor": True,
                            "base_pay_usd": 4000.0,
                            "overtime_pay_usd": 500.0,
                            "benefits_match_usd": 250.0,
                            "ytd_wages_prior_usd": 20000.0,
                            "citation": "[payroll:2]",
                        },
                        {
                            "employee_id": "EMP-M2",
                            "name": "Avery Cruz",
                            "department": "SALES",
                            "fte": 1.0,
                            "is_direct_labor": False,
                            "base_pay_usd": 5000.0,
                            "gross_sales_usd": 30000.0,
                            "refund_clawback_usd": 2000.0,
                            "benefits_match_usd": 350.0,
                            "ytd_wages_prior_usd": 45000.0,
                            "citation": "[payroll:3]",
                        },
                    ],
                    "net_revenue_usd": 120000.0,
                    "gross_profit_usd": 72000.0,
                    "shop": "Custom MCP Payroll",
                },
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["shop"] == "Custom MCP Payroll"
    assert rc["status"] == "HEALTHY"
    assert rc["employee_count"] == 2
    assert rc["total_net_commission_usd"] == 1490.0
    assert rc["total_clawback_saved_commission_usd"] == 160.0
    assert rc["payroll_conservation_verified"] is True
    assert rc["journal_balanced"] is True

    # 3) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Employer Payroll Burden, Tiered Commissions & LER Engine"),
        ("terminal", "OMNI-ONE EMPLOYER PAYROLL BURDEN, COMMISSIONS & LER ENGINE"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 592,
                "method": "tools/call",
                "params": {"name": "payroll", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 4) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (593, {"demo": False}),
        (594, {"roster_data": "not-a-dict"}),
        (595, {"roster_data": [123]}),
        (596, {"employees": "not-a-list"}),
        (597, {"employees": [123]}),
        (598, {"demo": True, "net_revenue_usd": -10}),
        (599, {"demo": True, "seed": True}),
        (600, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "payroll", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v36_shipping_audit_tool():
    """shipping_audit MCP tool detects GSR/duplicate/surcharge/DIM/rate-shop overcharges with 0c conservation."""
    # 1) Default demo
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 610,
            "method": "tools/call",
            "params": {
                "name": "shipping_audit",
                "arguments": {
                    "demo": True,
                    "seed": 42,
                    "shop": "MCP Shipping Shop",
                },
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    sa = r_demo["result"]["structuredContent"]
    assert sa["schema_version"] == "shipping-1.0"
    assert sa["shop"] == "MCP Shipping Shop"
    assert sa["status"] == "RECOVERY_ALERT"
    assert sa["dim_divisor"] == 139
    assert sa["shipment_count"] == 16
    assert sa["carrier_count"] == 4
    assert sa["total_billed_usd"] == 537.0
    assert sa["total_claimable_refund_usd"] == 149.6
    assert sa["total_optimization_savings_usd"] == 55.5
    assert sa["total_recoverable_usd"] == 205.1
    assert sa["shipping_conservation_verified"] is True
    assert sa["shipping_conservation_residual_cents"] == 0

    # 2) Explicit invoices wrapper + custom dim_divisor
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 611,
            "method": "tools/call",
            "params": {
                "name": "shipping_audit",
                "arguments": {
                    "invoices": {
                        "shop": "Custom MCP Shipping",
                        "shipments": [
                            {
                                "shipment_id": "SHP-M1",
                                "tracking_number": "1ZMCP0001",
                                "carrier": "UPS",
                                "service": "UPS Next Day Air",
                                "actual_weight_lbs": 2.0,
                                "length_in": 12,
                                "width_in": 10,
                                "height_in": 6,
                                "billed_usd": 42.0,
                                "is_guaranteed_service": True,
                                "delivered_late_minutes": 45,
                                "citation": "[ship:1]",
                            },
                            {
                                "shipment_id": "SHP-M2",
                                "tracking_number": "1ZMCP0002",
                                "carrier": "FedEx",
                                "service": "FedEx Ground",
                                "actual_weight_lbs": 2.0,
                                "length_in": 18,
                                "width_in": 14,
                                "height_in": 6,
                                "billed_usd": 20.0,
                                "rightsized_cost_usd": 12.0,
                                "citation": "[ship:2]",
                            },
                        ],
                    },
                    "dim_divisor": 166,
                },
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["shop"] == "Custom MCP Shipping"
    assert rc["dim_divisor"] == 166
    assert rc["shipment_count"] == 2
    assert rc["total_claimable_refund_usd"] == 42.0
    assert rc["total_optimization_savings_usd"] == 8.0
    assert rc["total_recoverable_usd"] == 50.0
    assert rc["shipping_conservation_verified"] is True
    assert rc["shipping_conservation_residual_cents"] == 0

    # 3) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Shipping Carrier Invoice, DIM-Weight & GSR Auditor"),
        ("terminal", "OMNI-ONE SHIPPING CARRIER, DIM-WEIGHT & GSR AUDITOR"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 612,
                "method": "tools/call",
                "params": {"name": "shipping_audit", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 4) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (613, {"demo": False}),
        (614, {"shipments": "not-a-list"}),
        (615, {"shipments": [123]}),
        (616, {"invoices": "not-a-list"}),
        (617, {"demo": True, "dim_divisor": 0}),
        (618, {"demo": True, "dim_divisor": -5}),
        (619, {"demo": True, "dim_divisor": True}),
        (620, {"demo": True, "seed": True}),
        (621, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "shipping_audit", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v37_cap_table_tool():
    """cap_table MCP tool computes exact-Fraction SAFE/note dilution, Hamilton 10000 bps ownership & 0c Nash exit waterfalls."""
    from omni_one.packs.cap_table import demo_cap_table_payload

    # 1) Default demo
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 630,
            "method": "tools/call",
            "params": {
                "name": "cap_table",
                "arguments": {
                    "demo": True,
                    "seed": 42,
                    "shop_name": "MCP Venture Co",
                    "round_name": "Series A",
                },
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    ct = r_demo["result"]["structuredContent"]
    assert ct["schema_version"] == "captable-1.0"
    assert ct["shop_name"] == "MCP Venture Co"
    assert ct["round_name"] == "Series A"
    assert ct["status"] == "CONTROL_ALERT"
    assert ct["share_conservation_verified"] is True
    assert ct["ownership_conservation_verified"] is True
    assert ct["exit_conservation_verified"] is True
    assert len(ct["cap_table_merkle_root"]) == 64
    assert ct["round_terms"]["total_fully_diluted_shares"] == 17_014_513
    assert ct["round_terms"]["option_pool_top_up_shares"] == 901_451
    assert ct["round_terms"]["founder_pre_pct"] == 85.0
    assert ct["round_terms"]["founder_post_pct"] == 49.96
    assert sum(h["ownership_bps"] for h in ct["post_round_holders"]) == 10_000
    assert len(ct["instrument_conversions"]) == 3
    assert len(ct["exit_waterfall"]) == 4

    # 2) Explicit custom cap_table_payload + participating override
    custom = demo_cap_table_payload()
    custom["shop_name"] = "Custom MCP Startup"
    custom["round_name"] = "Series Seed"
    custom["safes"] = []
    custom["convertible_notes"] = []
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 631,
            "method": "tools/call",
            "params": {
                "name": "cap_table",
                "arguments": {
                    "cap_table_payload": custom,
                    "pre_money_valuation_usd": 10_000_000.0,
                    "new_money_usd": 2_500_000.0,
                    "target_option_pool_pct": 10.0,
                    "participating_preferred": True,
                    "exit_valuations_usd": [10_000_000.0, 40_000_000.0],
                },
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["shop_name"] == "Custom MCP Startup"
    assert rc["round_name"] == "Series Seed"
    assert rc["round_terms"]["post_money_valuation_usd"] == 12_500_000.0
    assert rc["round_terms"]["participating_preferred"] is True
    assert rc["instrument_conversions"] == []
    assert len(rc["exit_waterfall"]) == 2
    assert rc["share_conservation_verified"] is True
    assert rc["ownership_conservation_verified"] is True
    assert rc["exit_conservation_verified"] is True

    # 3) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Cap Table, SAFE/Note Dilution & Exit Waterfall"),
        ("terminal", "OMNI-ONE CAP TABLE, SAFE/NOTE DILUTION & EXIT WATERFALL"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 632,
                "method": "tools/call",
                "params": {"name": "cap_table", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 4) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (633, {"demo": False}),
        (634, {"demo": "yes"}),
        (635, {"cap_table_payload": "not-a-dict"}),
        (636, {"demo": True, "pre_money_valuation_usd": -10}),
        (637, {"demo": True, "target_option_pool_pct": 100}),
        (638, {"demo": True, "participating_preferred": "yes"}),
        (639, {"demo": True, "exit_valuations_usd": "not-a-list"}),
        (640, {"demo": True, "seed": True}),
        (641, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "cap_table", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v37_intercompany_tool():
    """intercompany MCP tool runs ASC 830 multi-rate FX translation, ASC 810 eliminations & 5-way 0c proofs."""
    from omni_one.packs.intercompany_consolidation import demo_intercompany_payload

    # 1) Default demo
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 650,
            "method": "tools/call",
            "params": {
                "name": "intercompany",
                "arguments": {
                    "demo": True,
                    "seed": 42,
                    "group_name": "MCP Global Holdings",
                    "period": "2026-Q4",
                },
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    ic = r_demo["result"]["structuredContent"]
    assert ic["schema_version"] == "interco-1.0"
    assert ic["group_name"] == "MCP Global Holdings"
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
    assert ic["consolidated_income_statement"]["total_revenue_usd"] == 503_800.0
    assert ic["consolidated_income_statement"]["net_income_usd"] == 129_360.0
    assert ic["consolidated_balance_sheet"]["total_assets_usd"] == 762_800.0
    assert len(ic["consolidation_merkle_root"]) == 64

    # 2) Explicit clean consolidation_payload preserves embedded group_name & period
    clean = demo_intercompany_payload()
    clean["group_name"] = "Clean MCP Group"
    clean["period"] = "2027-Q1"
    clean["intercompany_pairs"][2]["buyer_amount_local"] = 9500.0
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 651,
            "method": "tools/call",
            "params": {
                "name": "intercompany",
                "arguments": {"consolidation_payload": clean},
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["group_name"] == "Clean MCP Group"
    assert rc["period"] == "2027-Q1"
    assert rc["status"] == "CONSOLIDATED_CLEAN"
    assert rc["mismatches"] == []
    assert rc["all_entities_balanced"] is True
    assert rc["eliminations_balanced"] is True
    assert rc["consolidated_balanced"] is True
    assert rc["consolidation_conservation_verified"] is True
    assert rc["cta_conservation_verified"] is True

    # 3) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Multi-Entity Intercompany Consolidation"),
        ("terminal", "OMNI-ONE MULTI-ENTITY INTERCOMPANY & ASC 830 FX CONSOLIDATION"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 652,
                "method": "tools/call",
                "params": {"name": "intercompany", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 4) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (653, {"demo": False}),
        (654, {"demo": "yes"}),
        (655, {"consolidation_payload": "not-a-dict"}),
        (656, {"consolidation_payload": {"entities": []}}),
        (657, {"demo": True, "group_name": 123}),
        (658, {"demo": True, "reporting_currency": True}),
        (659, {"demo": True, "seed": True}),
        (660, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "intercompany", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v38_debt_covenants_tool():
    """debt_covenants MCP tool audits 0c amortization, bank covenants, hidden RBF APR & SOFR rate shocks."""
    from omni_one.packs.debt_covenants import demo_debt_covenants_payload

    # 1) Default demo with SOFR shock
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 670,
            "method": "tools/call",
            "params": {
                "name": "debt_covenants",
                "arguments": {
                    "demo": True,
                    "seed": 42,
                    "shop_name": "MCP Treasury Co",
                    "period": "2026-Q4",
                    "sofr_shock_bps": 200,
                },
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    dc = r_demo["result"]["structuredContent"]
    assert dc["schema_version"] == "debt-1.0"
    assert dc["shop_name"] == "MCP Treasury Co"
    assert dc["period"] == "2026-Q4"
    assert dc["sofr_shock_bps"] == 200
    assert dc["status"] == "COVENANT_BREACH"
    assert dc["amortization_conservation_verified"] is True
    assert dc["debt_service_conservation_verified"] is True
    assert dc["journal_balanced"] is True
    assert dc["portfolio_summary"]["facility_count"] == 4
    assert dc["portfolio_summary"]["total_debt_usd"] == 1_180_000.0
    assert dc["portfolio_summary"]["effective_sofr_pct"] == 6.75
    assert dc["portfolio_summary"]["annual_interest_usd"] == 80_584.08
    assert len(dc["covenant_results"]) == 5
    assert len(dc["rate_shock_scenarios"]) == 4
    assert len(dc["debt_merkle_root"]) == 64

    # 2) Explicit custom debt_payload enforces demo=False (even if demo=True omitted/set)
    custom = demo_debt_covenants_payload()
    custom["shop_name"] = "Custom MCP Borrower"
    custom["period"] = "2027-Q1"
    custom["financial_metrics"]["ebitda_usd"] = 900_000.0
    custom["facilities"] = [custom["facilities"][0]]
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 671,
            "method": "tools/call",
            "params": {
                "name": "debt_covenants",
                "arguments": {"debt_payload": custom, "demo": True},
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["shop_name"] == "Custom MCP Borrower"
    assert rc["period"] == "2027-Q1"
    assert rc["status"] == "COMPLIANT"
    assert rc["portfolio_summary"]["facility_count"] == 1
    assert rc["portfolio_summary"]["total_debt_usd"] == 600_000.0
    assert rc["amortization_conservation_verified"] is True
    assert rc["debt_service_conservation_verified"] is True
    assert rc["journal_balanced"] is True

    # 3) Top-level facilities shorthand enforces demo=False
    r_short = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 672,
            "method": "tools/call",
            "params": {
                "name": "debt_covenants",
                "arguments": {
                    "shop_name": "Shorthand Debt Co",
                    "financial_metrics": custom["financial_metrics"],
                    "facilities": custom["facilities"],
                },
            },
        }
    )
    assert r_short is not None and r_short["result"]["isError"] is False
    rs = r_short["result"]["structuredContent"]
    assert rs["shop_name"] == "Shorthand Debt Co"
    assert rs["portfolio_summary"]["facility_count"] == 1
    assert rs["status"] == "COMPLIANT"

    # 4) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Debt Schedule, Credit Facilities & Bank Covenants"),
        ("terminal", "OMNI-ONE DEBT SCHEDULE, CREDIT FACILITIES & BANK COVENANTS"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 673,
                "method": "tools/call",
                "params": {"name": "debt_covenants", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 5) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (674, {"demo": False}),
        (675, {"demo": "yes"}),
        (676, {"debt_payload": "not-a-dict"}),
        (677, {"debt_payload": {"facilities": [{"facility_type": "BOGUS"}]}}),
        (678, {"demo": True, "shop_name": 123}),
        (679, {"demo": True, "sofr_shock_bps": True}),
        (680, {"demo": True, "sofr_shock_bps": 12.5}),
        (681, {"demo": True, "sofr_shock_bps": 50_000}),
        (682, {"demo": True, "seed": True}),
        (683, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "debt_covenants", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v38_rev_rec_tool():
    """rev_rec MCP tool runs ASC 606 Hamilton SSP allocation, deferred revenue waterfall & 5-way 0c proofs."""
    from omni_one.packs.rev_rec import demo_rev_rec_payload

    # 1) Default demo
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 690,
            "method": "tools/call",
            "params": {
                "name": "rev_rec",
                "arguments": {
                    "demo": True,
                    "seed": 42,
                    "shop_name": "MCP SaaS Co",
                    "report_period": "2026-12",
                },
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    rr = r_demo["result"]["structuredContent"]
    assert rr["schema_version"] == "revrec-1.0"
    assert rr["shop_name"] == "MCP SaaS Co"
    assert rr["report_period"] == "2026-12"
    assert rr["status"] == "AUDIT_READY"
    assert rr["ssp_conservation_verified"] is True
    assert rr["recognition_conservation_verified"] is True
    assert rr["rollforward_conservation_verified"] is True
    assert rr["liability_split_verified"] is True
    assert rr["journal_balanced"] is True
    assert rr["period_summary"]["contract_count"] == 4
    assert rr["period_summary"]["ending_deferred_usd"] == 80_400.0
    assert rr["period_summary"]["short_term_deferred_usd"] == 60_400.0
    assert rr["period_summary"]["long_term_deferred_usd"] == 20_000.0
    assert len(rr["revrec_merkle_root"]) == 64

    # 2) Explicit custom rev_rec_payload enforces demo=False (even if demo=True passed)
    custom = demo_rev_rec_payload()
    custom["shop_name"] = "Custom MCP RevRec"
    custom["report_period"] = "2027-01"
    custom["contracts"] = [custom["contracts"][0]]
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 691,
            "method": "tools/call",
            "params": {
                "name": "rev_rec",
                "arguments": {"rev_rec_payload": custom, "demo": True},
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["shop_name"] == "Custom MCP RevRec"
    assert rc["report_period"] == "2027-01"
    assert rc["period_summary"]["contract_count"] == 1
    assert rc["ssp_conservation_verified"] is True
    assert rc["recognition_conservation_verified"] is True
    assert rc["rollforward_conservation_verified"] is True
    assert rc["liability_split_verified"] is True
    assert rc["journal_balanced"] is True

    # 3) Top-level contracts shorthand enforces demo=False
    r_short = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 692,
            "method": "tools/call",
            "params": {
                "name": "rev_rec",
                "arguments": {
                    "shop_name": "Shorthand SaaS Co",
                    "report_period": "2027-01",
                    "contracts": custom["contracts"],
                },
            },
        }
    )
    assert r_short is not None and r_short["result"]["isError"] is False
    rs = r_short["result"]["structuredContent"]
    assert rs["shop_name"] == "Shorthand SaaS Co"
    assert rs["report_period"] == "2027-01"
    assert rs["period_summary"]["contract_count"] == 1

    # 4) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One ASC 606 Deferred Revenue Waterfall & Contract Recognition"),
        ("terminal", "OMNI-ONE ASC 606 DEFERRED REVENUE WATERFALL"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 693,
                "method": "tools/call",
                "params": {"name": "rev_rec", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 5) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (694, {"demo": False}),
        (695, {"demo": "yes"}),
        (696, {"rev_rec_payload": "not-a-dict"}),
        (697, {"rev_rec_payload": {"contracts": "not-a-list"}}),
        (698, {"demo": True, "shop_name": 123}),
        (699, {"demo": True, "report_period": "2026-13"}),
        (700, {"demo": True, "seed": True}),
        (701, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "rev_rec", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v39_treasury_sweep_tool():
    """treasury_sweep MCP tool optimizes 0c FDIC $250k sweeps, T+0 liquidity floors, TEY & ACT/360 T-Bill ladders."""
    from omni_one.packs.treasury_sweep import demo_treasury_sweep_payload

    # 1) Default demo
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 710,
            "method": "tools/call",
            "params": {
                "name": "treasury_sweep",
                "arguments": {
                    "demo": True,
                    "seed": 42,
                    "shop_name": "MCP Treasury Co",
                    "as_of_date": "2026-12-07",
                },
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    tr = r_demo["result"]["structuredContent"]
    assert tr["schema_version"] == "treasury-1.0"
    assert tr["shop_name"] == "MCP Treasury Co"
    assert tr["as_of_date"] == "2026-12-07"
    assert tr["status"] == "FDIC_RISK_CRITICAL"
    assert tr["sweep_conservation_verified"] is True
    assert tr["transfer_conservation_verified"] is True
    assert tr["fdic_compliance_verified"] is True
    assert tr["liquidity_floor_verified"] is True
    assert tr["journal_balanced"] is True
    assert tr["pre_sweep_summary"]["total_cash_usd"] == 1_450_000.0
    assert tr["post_sweep_summary"]["uninsured_exposure_usd"] == 0.0
    assert tr["post_sweep_summary"]["incremental_gross_yield_usd"] == 53_114.92
    assert len(tr["treasury_merkle_root"]) == 64

    # 2) Explicit custom treasury_payload enforces demo=False (even if demo=True passed)
    custom = demo_treasury_sweep_payload()
    custom["shop_name"] = "Custom MCP Treasury"
    custom["as_of_date"] = "2027-01-15"
    custom["accounts"] = [custom["accounts"][2]]
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 711,
            "method": "tools/call",
            "params": {
                "name": "treasury_sweep",
                "arguments": {"treasury_payload": custom, "demo": True},
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["shop_name"] == "Custom MCP Treasury"
    assert rc["as_of_date"] == "2027-01-15"
    assert rc["pre_sweep_summary"]["total_cash_usd"] == 150_000.0
    assert rc["sweep_conservation_verified"] is True
    assert rc["fdic_compliance_verified"] is True
    assert rc["journal_balanced"] is True

    # 3) Top-level accounts shorthand enforces demo=False
    r_short = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 712,
            "method": "tools/call",
            "params": {
                "name": "treasury_sweep",
                "arguments": {
                    "shop_name": "Shorthand Treasury Co",
                    "as_of_date": "2027-01-15",
                    "policy": custom["policy"],
                    "accounts": custom["accounts"],
                    "destinations": custom["destinations"],
                },
            },
        }
    )
    assert r_short is not None and r_short["result"]["isError"] is False
    rs = r_short["result"]["structuredContent"]
    assert rs["shop_name"] == "Shorthand Treasury Co"
    assert rs["pre_sweep_summary"]["total_cash_usd"] == 150_000.0

    # 4) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One Corporate Treasury, FDIC Sweep & T-Bill Yield Ladder"),
        ("terminal", "OMNI-ONE CORPORATE TREASURY, FDIC SWEEP & T-BILL LADDER"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 713,
                "method": "tools/call",
                "params": {"name": "treasury_sweep", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 5) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (714, {"demo": False}),
        (715, {"demo": "yes"}),
        (716, {"treasury_payload": "not-a-dict"}),
        (717, {"treasury_payload": {"accounts": "not-a-list"}}),
        (718, {"demo": True, "shop_name": 123}),
        (719, {"demo": True, "as_of_date": "2026-13-45"}),
        (720, {"demo": True, "state_tax_rate_pct": True}),
        (721, {"demo": True, "federal_tax_rate_pct": 99.0}),
        (722, {"demo": True, "seed": True}),
        (723, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "treasury_sweep", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v39_inventory_costing_tool():
    """inventory_costing MCP tool runs ASC 330 FIFO/LIFO/WAC valuation, LIFO Reserve & LCNRV 5-way 0c proofs."""
    from omni_one.packs.inventory_costing import demo_inventory_costing_payload

    # 1) Default demo
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 730,
            "method": "tools/call",
            "params": {
                "name": "inventory_costing",
                "arguments": {
                    "demo": True,
                    "seed": 42,
                    "shop_name": "MCP Coffee Co",
                    "period": "2026-Q4",
                    "reporting_method": "FIFO",
                },
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    iv = r_demo["result"]["structuredContent"]
    assert iv["schema_version"] == "invcost-1.0"
    assert iv["shop_name"] == "MCP Coffee Co"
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
    assert iv["lifo_reserve_usd"] == 1_895.0
    assert len(iv["invcost_merkle_root"]) == 64

    # 2) Explicit custom costing_payload enforces demo=False (even if demo=True passed)
    custom = demo_inventory_costing_payload()
    custom["shop_name"] = "Custom MCP Costing"
    custom["period"] = "2027-Q1"
    custom["skus"] = [custom["skus"][0]]
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 731,
            "method": "tools/call",
            "params": {
                "name": "inventory_costing",
                "arguments": {"costing_payload": custom, "demo": True},
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["shop_name"] == "Custom MCP Costing"
    assert rc["period"] == "2027-Q1"
    assert rc["status"] == "AUDIT_READY"
    assert rc["reporting_summary"]["sku_count"] == 1
    assert rc["gafs_conservation_verified"] is True
    assert rc["unit_conservation_verified"] is True
    assert rc["lifo_reserve_verified"] is True
    assert rc["lcnrv_conservation_verified"] is True
    assert rc["journal_balanced"] is True

    # 3) Top-level skus shorthand enforces demo=False
    r_short = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 732,
            "method": "tools/call",
            "params": {
                "name": "inventory_costing",
                "arguments": {
                    "shop_name": "Shorthand Costing Co",
                    "period": "2027-Q1",
                    "reporting_method": "LIFO",
                    "skus": custom["skus"],
                },
            },
        }
    )
    assert r_short is not None and r_short["result"]["isError"] is False
    rs = r_short["result"]["structuredContent"]
    assert rs["shop_name"] == "Shorthand Costing Co"
    assert rs["reporting_method"] == "LIFO"
    assert rs["reporting_summary"]["sku_count"] == 1

    # 4) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One ASC 330 Inventory Valuation & COGS Cost-Flow Audit"),
        ("terminal", "OMNI-ONE ASC 330 INVENTORY VALUATION & COGS AUDIT"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 733,
                "method": "tools/call",
                "params": {"name": "inventory_costing", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 5) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (734, {"demo": False}),
        (735, {"demo": "yes"}),
        (736, {"costing_payload": "not-a-dict"}),
        (737, {"costing_payload": {"skus": "not-a-list"}}),
        (738, {"demo": True, "shop_name": 123}),
        (739, {"demo": True, "reporting_method": "BOGUS"}),
        (740, {"demo": True, "marginal_tax_rate_pct": True}),
        (741, {"demo": True, "marginal_tax_rate_pct": 150.0}),
        (742, {"demo": True, "seed": True}),
        (743, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "inventory_costing", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v40_tax_provision_tool():
    """tax_provision MCP tool computes ASC 740 Schedule M-1, DTA/DTL, ETR bridge, IRC §41 R&D credit & IRC §6655 safe harbor."""
    from omni_one.packs.tax_provision import demo_tax_provision_payload

    # 1) Default demo
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 750,
            "method": "tools/call",
            "params": {
                "name": "tax_provision",
                "arguments": {
                    "demo": True,
                    "seed": 42,
                    "shop_name": "MCP Tax Corp",
                    "tax_year": 2026,
                },
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    tp = r_demo["result"]["structuredContent"]
    assert tp["schema_version"] == "taxprov-1.0"
    assert tp["shop_name"] == "MCP Tax Corp"
    assert tp["tax_year"] == 2026
    assert tp["status"] == "ESTIMATED_PAYMENT_DUE"
    assert tp["m1_bridge_verified"] is True
    assert tp["provision_conservation_verified"] is True
    assert tp["etr_reconciliation_verified"] is True
    assert tp["quarterly_schedule_verified"] is True
    assert tp["journal_balanced"] is True
    assert tp["provision_summary"]["pre_tax_book_income_usd"] == 850_000.0
    assert tp["provision_summary"]["taxable_income_usd"] == 840_000.0
    assert tp["provision_summary"]["total_tax_provision_usd"] == 188_267.75
    assert tp["provision_summary"]["effective_tax_rate_pct"] == 22.15
    assert tp["rd_credit_detail"]["gross_credit_usd"] == 37_800.0
    assert len(tp["taxprov_merkle_root"]) == 64

    # 2) Explicit custom tax_payload enforces demo=False (even if demo=True passed)
    custom = demo_tax_provision_payload()
    custom["shop_name"] = "Custom MCP Tax Co"
    custom["tax_year"] = 2027
    custom["pre_tax_book_income_usd"] = 500_000.0
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 751,
            "method": "tools/call",
            "params": {
                "name": "tax_provision",
                "arguments": {"tax_payload": custom, "demo": True},
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["shop_name"] == "Custom MCP Tax Co"
    assert rc["tax_year"] == 2027
    assert rc["provision_summary"]["pre_tax_book_income_usd"] == 500_000.0
    assert rc["m1_bridge_verified"] is True
    assert rc["provision_conservation_verified"] is True
    assert rc["etr_reconciliation_verified"] is True
    assert rc["quarterly_schedule_verified"] is True
    assert rc["journal_balanced"] is True

    # 3) Top-level pre_tax_book_income_usd shorthand enforces demo=False (even if demo=True passed)
    r_short = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 752,
            "method": "tools/call",
            "params": {
                "name": "tax_provision",
                "arguments": {
                    "demo": True,
                    "shop_name": "Shorthand Tax Corp",
                    "tax_year": 2027,
                    "pre_tax_book_income_usd": 400_000.0,
                    "federal_rate_pct": 21.0,
                    "state_rate_pct": 5.0,
                },
            },
        }
    )
    assert r_short is not None and r_short["result"]["isError"] is False
    rs = r_short["result"]["structuredContent"]
    assert rs["shop_name"] == "Shorthand Tax Corp"
    assert rs["tax_year"] == 2027
    assert rs["provision_summary"]["pre_tax_book_income_usd"] == 400_000.0
    assert rs["provision_summary"]["blended_state_rate_pct"] == 5.0
    assert rs["m1_bridge_verified"] is True
    assert rs["etr_reconciliation_verified"] is True
    assert rs["journal_balanced"] is True

    # 4) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One ASC 740 Corporate Tax Provision"),
        ("terminal", "OMNI-ONE ASC 740 CORPORATE TAX PROVISION & R&D CREDIT"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 753,
                "method": "tools/call",
                "params": {"name": "tax_provision", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 5) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (754, {"demo": False}),
        (755, {"demo": "yes"}),
        (756, {"tax_payload": "not-a-dict"}),
        (757, {"tax_payload": {"pre_tax_book_income_usd": "bad"}}),
        (758, {"demo": True, "shop_name": 123}),
        (759, {"demo": True, "tax_year": True}),
        (760, {"demo": True, "tax_year": 1800}),
        (761, {"demo": True, "federal_rate_pct": True}),
        (762, {"demo": True, "federal_rate_pct": 120.0}),
        (763, {"demo": True, "state_rate_pct": -2.0}),
        (764, {"demo": True, "seed": True}),
        (765, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "tax_provision", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v40_board_pack_tool(tmp_path: Path):
    """board_pack MCP tool orchestrates 8 engines with 100-pt rubric, Merkle-of-Merkles & strict-CSP HTML."""
    from omni_one.packs.board_pack import (
        demo_board_pack_payload,
        verify_board_pack_merkle_chain,
    )

    # 1) Default demo with include_html=True
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 770,
            "method": "tools/call",
            "params": {
                "name": "board_pack",
                "arguments": {
                    "demo": True,
                    "seed": 42,
                    "company_name": "MCP Holdings Inc.",
                    "quarter": "2026-Q4",
                    "prepared_for": "Audit Committee",
                    "include_html": True,
                },
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    bp = r_demo["result"]["structuredContent"]
    assert bp["schema_version"] == "boardpack-1.0"
    assert bp["company_name"] == "MCP Holdings Inc."
    assert bp["quarter"] == "2026-Q4"
    assert bp["prepared_for"] == "Audit Committee"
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

    # 2) include_html=False omits rendered_html while keeping Merkle & rubric verified
    r_nohtml = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 771,
            "method": "tools/call",
            "params": {
                "name": "board_pack",
                "arguments": {"demo": True, "include_html": False},
            },
        }
    )
    assert r_nohtml is not None and r_nohtml["result"]["isError"] is False
    nh = r_nohtml["result"]["structuredContent"]
    assert nh["rendered_html"] == ""
    assert nh["merkle_chain_verified"] is True
    assert nh["all_subengines_verified"] is True

    # 3) Explicit custom board_payload enforces demo=False (even if demo=True passed)
    custom = demo_board_pack_payload()
    custom["company_name"] = "Custom MCP Board Corp"
    custom["quarter"] = "2027-Q1"
    custom["engine_inputs"]["treasury_sweep"]["accounts"] = [
        custom["engine_inputs"]["treasury_sweep"]["accounts"][2]
    ]
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 772,
            "method": "tools/call",
            "params": {
                "name": "board_pack",
                "arguments": {"board_payload": custom, "demo": True, "include_html": False},
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["company_name"] == "Custom MCP Board Corp"
    assert rc["quarter"] == "2027-Q1"
    assert rc["board_pack_merkle_root"] != bp["board_pack_merkle_root"]
    assert rc["all_subengines_verified"] is True
    assert rc["merkle_chain_verified"] is True

    # 4) Top-level engine_inputs shorthand enforces demo=False
    r_short = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 773,
            "method": "tools/call",
            "params": {
                "name": "board_pack",
                "arguments": {
                    "demo": True,
                    "company_name": "Shorthand Board Corp",
                    "quarter": "2027-Q2",
                    "engine_inputs": {"treasury_sweep": custom["engine_inputs"]["treasury_sweep"]},
                    "include_html": False,
                },
            },
        }
    )
    assert r_short is not None and r_short["result"]["isError"] is False
    rs = r_short["result"]["structuredContent"]
    assert rs["company_name"] == "Shorthand Board Corp"
    assert rs["quarter"] == "2027-Q2"
    assert rs["executive_kpis"]["treasury_total_cash_usd"] == 150_000.0
    assert rs["merkle_chain_verified"] is True

    # 5) Markdown, terminal & html formats + html_out file write
    html_file = tmp_path / "mcp_board_pack.html"
    r_html_out = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 774,
            "method": "tools/call",
            "params": {
                "name": "board_pack",
                "arguments": {"demo": True, "html_out": str(html_file)},
            },
        }
    )
    assert r_html_out is not None and r_html_out["result"]["isError"] is False
    ho = r_html_out["result"]["structuredContent"]
    assert html_file.is_file() and ho["html_bytes"] > 1000 and len(ho["html_sha256"]) == 64

    for fmt, marker in (
        ("markdown", "## Omni-One Executive Board Pack"),
        ("terminal", "OMNI-ONE 8-ENGINE BOARD PACK & MERKLE-OF-MERKLES GOVERNANCE"),
        ("html", "default-src 'none'"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 775,
                "method": "tools/call",
                "params": {"name": "board_pack", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 6) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (776, {"demo": False}),
        (777, {"demo": "yes"}),
        (778, {"board_payload": "not-a-dict"}),
        (779, {"engine_inputs": "not-a-dict"}),
        (780, {"engine_inputs": {"unknown_engine": {}}}),
        (781, {"demo": True, "company_name": 123}),
        (782, {"demo": True, "quarter": ""}),
        (783, {"demo": True, "include_html": "yes"}),
        (784, {"demo": True, "seed": True}),
        (785, {"demo": True, "format": "xml"}),
        (786, {"demo": True, "html_out": "/etc/evil_board_pack.html"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "board_pack", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v41_lease_accounting_tool():
    """lease_accounting MCP tool audits ASC 842 / IFRS 16 leases with 6 exact 0c proofs, custom payloads, shorthand & formats."""
    from omni_one.packs.lease_accounting import demo_lease_accounting_payload

    # 1) Default demo
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 790,
            "method": "tools/call",
            "params": {
                "name": "lease_accounting",
                "arguments": {
                    "demo": True,
                    "seed": 42,
                    "shop_name": "MCP Lease Corp",
                    "as_of_period": "2026-12",
                    "report_month_index": 1,
                },
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    la = r_demo["result"]["structuredContent"]
    assert la["schema_version"] == "lease842-1.0"
    assert la["shop_name"] == "MCP Lease Corp"
    assert la["as_of_period"] == "2026-12"
    assert la["report_month_index"] == 1
    assert la["status"] == "ASC842_COMPLIANT"
    assert la["liability_conservation_verified"] is True
    assert la["rou_conservation_verified"] is True
    assert la["straight_line_verified"] is True
    assert la["maturity_tieout_verified"] is True
    assert la["liability_split_verified"] is True
    assert la["journal_balanced"] is True
    assert la["portfolio_summary"]["total_initial_lease_liability_usd"] == 673_584.19
    assert la["portfolio_summary"]["total_initial_rou_asset_usd"] == 677_584.19
    assert len(la["lease842_merkle_root"]) == 64

    # 2) Explicit custom lease_payload enforces demo=False (even if demo=True passed)
    custom = demo_lease_accounting_payload()
    custom["shop_name"] = "Custom MCP Lease Co"
    custom["as_of_period"] = "2027-03"
    custom["leases"] = [custom["leases"][2]]
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 791,
            "method": "tools/call",
            "params": {
                "name": "lease_accounting",
                "arguments": {"lease_payload": custom, "demo": True},
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["shop_name"] == "Custom MCP Lease Co"
    assert rc["as_of_period"] == "2027-03"
    assert rc["portfolio_summary"]["lease_count"] == 1
    assert rc["portfolio_summary"]["total_initial_lease_liability_usd"] == 103_330.4
    assert rc["lease842_merkle_root"] != la["lease842_merkle_root"]
    assert rc["liability_conservation_verified"] is True
    assert rc["rou_conservation_verified"] is True
    assert rc["journal_balanced"] is True

    # 3) Top-level leases shorthand enforces demo=False (even if demo=True passed)
    r_short = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 792,
            "method": "tools/call",
            "params": {
                "name": "lease_accounting",
                "arguments": {
                    "demo": True,
                    "shop_name": "Shorthand MCP Lease",
                    "as_of_period": "2027-06",
                    "leases": [custom["leases"][0]],
                },
            },
        }
    )
    assert r_short is not None and r_short["result"]["isError"] is False
    rs = r_short["result"]["structuredContent"]
    assert rs["shop_name"] == "Shorthand MCP Lease"
    assert rs["as_of_period"] == "2027-06"
    assert rs["portfolio_summary"]["lease_count"] == 1
    assert rs["journal_balanced"] is True

    # 4) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One ASC 842 / IFRS 16 Lease Accounting"),
        ("terminal", "OMNI-ONE ASC 842 / IFRS 16 LEASE ACCOUNTING & FOOTNOTE AUDIT"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 793,
                "method": "tools/call",
                "params": {"name": "lease_accounting", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 5) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (794, {"demo": False}),
        (795, {"demo": "yes"}),
        (796, {"lease_payload": "not-a-dict"}),
        (797, {"leases": "not-a-list"}),
        (798, {"demo": True, "shop_name": 123}),
        (799, {"demo": True, "as_of_period": 2026}),
        (800, {"demo": True, "report_month_index": True}),
        (801, {"demo": True, "report_month_index": 0}),
        (802, {"demo": True, "report_month_index": 99}),
        (803, {"demo": True, "seed": True}),
        (804, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "lease_accounting", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args


def test_mcp_v41_valuation_tool():
    """valuation MCP tool computes 5-year CAPM/WACC DCF, 5x5 sensitivity & Football Field with 4 proofs, custom payloads, shorthand & formats."""
    from omni_one.packs.valuation_engine import demo_valuation_payload

    # 1) Default demo
    r_demo = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 810,
            "method": "tools/call",
            "params": {
                "name": "valuation",
                "arguments": {
                    "demo": True,
                    "seed": 42,
                    "company_name": "MCP Val Holdings",
                    "valuation_date": "2026-12-31",
                },
            },
        }
    )
    assert r_demo is not None and r_demo["result"]["isError"] is False
    vl = r_demo["result"]["structuredContent"]
    assert vl["schema_version"] == "valuation-1.0"
    assert vl["company_name"] == "MCP Val Holdings"
    assert vl["valuation_date"] == "2026-12-31"
    assert vl["status"] == "TERMINAL_VALUE_HEAVY"
    assert vl["ufcf_conservation_verified"] is True
    assert vl["dcf_conservation_verified"] is True
    assert vl["ev_bridge_verified"] is True
    assert vl["sensitivity_monotonicity_verified"] is True
    assert vl["dcf_summary"]["blended_ev_usd"] == 24_577_437.81
    assert vl["dcf_summary"]["blended_equity_value_usd"] == 24_847_437.81
    assert vl["dcf_summary"]["implied_share_price_usd"] == 1.4604
    assert len(vl["valuation_merkle_root"]) == 64

    # 2) Explicit custom valuation_payload enforces demo=False (even if demo=True passed)
    custom = demo_valuation_payload()
    custom["company_name"] = "Custom MCP Val Corp"
    custom["valuation_date"] = "2027-06-30"
    custom["ev_bridge"]["total_debt_usd"] = 0.0
    r_custom = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 811,
            "method": "tools/call",
            "params": {
                "name": "valuation",
                "arguments": {"valuation_payload": custom, "demo": True},
            },
        }
    )
    assert r_custom is not None and r_custom["result"]["isError"] is False
    rc = r_custom["result"]["structuredContent"]
    assert rc["company_name"] == "Custom MCP Val Corp"
    assert rc["valuation_date"] == "2027-06-30"
    assert rc["dcf_summary"]["total_debt_usd"] == 0.0
    assert rc["valuation_merkle_root"] != vl["valuation_merkle_root"]
    assert rc["ufcf_conservation_verified"] is True
    assert rc["dcf_conservation_verified"] is True
    assert rc["ev_bridge_verified"] is True
    assert rc["sensitivity_monotonicity_verified"] is True

    # 3) Top-level projections shorthand enforces demo=False (even if demo=True passed)
    r_short = mcp.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 812,
            "method": "tools/call",
            "params": {
                "name": "valuation",
                "arguments": {
                    "demo": True,
                    "company_name": "Shorthand MCP Val",
                    "valuation_date": "2027-03-31",
                    "ltm_revenue_usd": custom["ltm_revenue_usd"],
                    "ltm_ebitda_usd": custom["ltm_ebitda_usd"],
                    "ltm_sde_usd": custom["ltm_sde_usd"],
                    "projections": custom["projections"],
                    "wacc_inputs": custom["wacc_inputs"],
                    "terminal_value_inputs": custom["terminal_value_inputs"],
                    "ev_bridge": custom["ev_bridge"],
                    "wacc_override_pct": 13.5,
                    "terminal_growth_pct": 2.5,
                    "exit_ebitda_multiple": 8.5,
                },
            },
        }
    )
    assert r_short is not None and r_short["result"]["isError"] is False
    rs = r_short["result"]["structuredContent"]
    assert rs["company_name"] == "Shorthand MCP Val"
    assert rs["valuation_date"] == "2027-03-31"
    assert rs["wacc_breakdown"]["wacc_override_applied"] is True
    assert rs["wacc_breakdown"]["wacc_pct"] == 13.5
    assert rs["dcf_summary"]["terminal_growth_pct"] == 2.5
    assert rs["dcf_summary"]["exit_ebitda_multiple"] == 8.5
    assert rs["ev_bridge_verified"] is True
    assert rs["sensitivity_monotonicity_verified"] is True

    # 4) Markdown & terminal formats
    for fmt, marker in (
        ("markdown", "## Omni-One M&A & Fundraising Valuation Report"),
        ("terminal", "OMNI-ONE 5-YEAR CAPM/WACC DCF & COMPS VALUATION ENGINE"),
    ):
        r_fmt = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 813,
                "method": "tools/call",
                "params": {"name": "valuation", "arguments": {"demo": True, "format": fmt}},
            }
        )
        assert r_fmt is not None and r_fmt["result"]["isError"] is False
        sc = r_fmt["result"]["structuredContent"]
        assert sc["format"] == fmt and marker in sc["content"] and marker in sc["rendered"]

    # 5) Invalid arguments -> isError=True
    for bad_id, bad_args in (
        (814, {"demo": False}),
        (815, {"demo": "yes"}),
        (816, {"valuation_payload": "not-a-dict"}),
        (817, {"projections": "not-a-list"}),
        (818, {"demo": True, "company_name": 123}),
        (819, {"demo": True, "valuation_date": "not-a-date"}),
        (820, {"demo": True, "wacc_override_pct": True}),
        (821, {"demo": True, "wacc_override_pct": 2.0, "terminal_growth_pct": 3.0}),
        (822, {"demo": True, "terminal_growth_pct": -1.0}),
        (823, {"demo": True, "exit_ebitda_multiple": -2.0}),
        (824, {"demo": True, "seed": True}),
        (825, {"demo": True, "format": "xml"}),
    ):
        r_bad = mcp.handle_message(
            {
                "jsonrpc": "2.0",
                "id": bad_id,
                "method": "tools/call",
                "params": {"name": "valuation", "arguments": bad_args},
            }
        )
        assert r_bad is not None and r_bad["result"]["isError"] is True, bad_args






