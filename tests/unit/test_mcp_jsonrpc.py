"""Unit tests for MCP JSON-RPC 2.0 server and legacy line-protocol compatibility."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from omni_one.mcp_server import MCP_PROTOCOL_VERSION, TOOLS, handle_message, list_mcp_tools
from omni_one.packs.seller_close import build_daily_close, write_close_bundle
from omni_one.packs.seller_os import build_seller_briefing, ingest_seller_folder, make_seller_demo_folder
from omni_one.packs.seller_scenarios import run_all_scenarios


def test_mcp_jsonrpc_handshake_and_tools_list():
    """Standard MCP JSON-RPC 2.0 initialize, notifications/initialized, ping, tools/list."""
    init = handle_message({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {"protocolVersion": MCP_PROTOCOL_VERSION, "clientInfo": {"name": "pytest", "version": "1.0"}},
    })
    assert init is not None
    assert init["jsonrpc"] == "2.0"
    assert init["id"] == 1
    assert init["result"]["protocolVersion"] == MCP_PROTOCOL_VERSION
    assert init["result"]["serverInfo"] == {"name": "omni-one", "version": "4.1.0"}

    # Notifications return None (no response on wire per JSON-RPC 2.0)
    assert handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None

    ping = handle_message({"jsonrpc": "2.0", "id": 2, "method": "ping"})
    assert ping == {"jsonrpc": "2.0", "id": 2, "result": {}}

    tl = handle_message({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
    assert tl is not None
    tools = tl["result"]["tools"]
    assert len(tools) == 62
    assert len(TOOLS) == 62
    names = {t["name"] for t in tools}
    assert {
        "seller_close",
        "verify_close",
        "simulate_profit",
        "close_history",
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
    } <= names
    for t in tools:
        assert "description" in t and t["description"]
        assert "inputSchema" in t and t["inputSchema"].get("type") == "object"
    assert len(list_mcp_tools()) == 62

    rl = handle_message({"jsonrpc": "2.0", "id": 4, "method": "resources/list"})
    rt = handle_message({"jsonrpc": "2.0", "id": 5, "method": "resources/templates/list"})
    assert rl is not None and rt is not None
    assert len(rl["result"]["resources"]) == 39
    assert len(rt["result"]["resourceTemplates"]) == 2
    res_uris = {r["uri"] for r in rl["result"]["resources"]}
    assert "omni://shop/audit-manifest" in res_uris
    assert "omni://shop/sentinel" in res_uris
    assert "omni://shop/fee-audit" in res_uris
    assert "omni://portfolio/consolidated" in res_uris
    assert "omni://shop/runway" in res_uris
    assert "omni://shop/cohorts" in res_uris
    assert "omni://shop/tax-season" in res_uris
    assert "omni://shop/pricing" in res_uris
    assert "omni://shop/landed-cost" in res_uris
    assert "omni://shop/dead-stock" in res_uris
    assert "omni://shop/ad-roas" in res_uris
    assert "omni://shop/cfo-brief" in res_uris
    assert "omni://shop/subscriptions" in res_uris
    assert "omni://shop/nexus" in res_uris
    assert "omni://shop/payouts" in res_uris
    assert "omni://shop/chargebacks" in res_uris
    assert "omni://shop/statements" in res_uris
    assert "omni://shop/rebalance" in res_uris
    assert "omni://shop/ar-aging" in res_uris
    assert "omni://shop/promo-audit" in res_uris
    assert "omni://shop/budget-variance" in res_uris
    assert "omni://shop/suppliers" in res_uris
    assert "omni://shop/payroll" in res_uris
    assert "omni://shop/shipping-audit" in res_uris
    assert "omni://shop/cap-table" in res_uris
    assert "omni://shop/intercompany" in res_uris
    assert "omni://shop/debt-covenants" in res_uris
    assert "omni://shop/rev-rec" in res_uris
    assert "omni://shop/treasury-sweep" in res_uris
    assert "omni://shop/inventory-costing" in res_uris
    assert "omni://shop/tax-provision" in res_uris
    assert "omni://shop/board-pack" in res_uris
    assert "omni://shop/lease-accounting" in res_uris
    assert "omni://shop/valuation" in res_uris


def test_mcp_jsonrpc_tools_call_v2_tools(tmp_path: Path):
    """tools/call executes v2.0–v2.5 tools including fee_audit and portfolio_consolidate."""
    # 1) seller_close
    c_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 10,
        "method": "tools/call",
        "params": {"name": "seller_close", "arguments": {"demo": True, "seed": 42, "cash_budget_usd": 50.0}},
    })
    assert c_resp is not None and c_resp["result"]["isError"] is False
    c_data = c_resp["result"]["structuredContent"]
    assert c_data["kpis"]["true_profit"] == 169.09
    assert c_data["proof"]["vcp_version"] == "vcp-1.0"
    assert c_data["reorder_plan"]["budget_constrained"] is True

    # 2) simulate_profit
    s_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 11,
        "method": "tools/call",
        "params": {
            "name": "simulate_profit",
            "arguments": {"seed": 42, "price_change_pct": 5.0, "cogs_reduction_pct": 10.0, "cash_budget_usd": 60.0},
        },
    })
    assert s_resp is not None and s_resp["result"]["isError"] is False
    s_data = s_resp["result"]["structuredContent"]
    assert s_data["deltas"]["profit_delta_usd"] > 0
    assert s_data["reorder_plan"]["allocated_usd"] <= 60.0

    # 3) verify_close on a real written bundle
    demo = make_seller_demo_folder(tmp_path / "shop", seed=42)
    out = tmp_path / "bundle"
    evs, _ = ingest_seller_folder(demo)
    close = build_daily_close(evs, build_seller_briefing(evs), run_all_scenarios(evs), source_folder=demo)
    write_close_bundle(close, out, events=evs, source_folder=demo)
    v_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 12,
        "method": "tools/call",
        "params": {"name": "verify_close", "arguments": {"close_dir": str(out), "folder": str(demo), "recompute": True}},
    })
    assert v_resp is not None and v_resp["result"]["isError"] is False
    assert v_resp["result"]["structuredContent"]["verified"] is True

    # 4) close_history
    h_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 13,
        "method": "tools/call",
        "params": {"name": "close_history", "arguments": {"shop": "mcp-test-shop-nonexistent"}},
    })
    assert h_resp is not None and h_resp["result"]["isError"] is False
    assert h_resp["result"]["structuredContent"]["total_closes"] == 0

    # 5) audit_packet (build + verify_target) and fx_normalize via JSON-RPC
    pkt_dir = tmp_path / "jsonrpc_audit_pkt"
    ap_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 16,
        "method": "tools/call",
        "params": {
            "name": "audit_packet",
            "arguments": {"folder": str(demo), "out_dir": str(pkt_dir), "write_zip": True},
        },
    })
    assert ap_resp is not None and ap_resp["result"]["isError"] is False
    ap_data = ap_resp["result"]["structuredContent"]
    assert ap_data["file_count"] == 12
    assert len(ap_data["packet_merkle_root"]) == 64
    assert ap_data["zip_sha256"] and len(ap_data["zip_sha256"]) == 64

    ap_ver = handle_message({
        "jsonrpc": "2.0",
        "id": 17,
        "method": "tools/call",
        "params": {"name": "audit_packet", "arguments": {"verify_target": str(pkt_dir)}},
    })
    assert ap_ver is not None and ap_ver["result"]["isError"] is False
    assert ap_ver["result"]["structuredContent"]["verified"] is True

    fx_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 18,
        "method": "tools/call",
        "params": {
            "name": "fx_normalize",
            "arguments": {
                "demo": True,
                "base_currency": "USD",
                "component_currencies": {"gmv": "EUR", "fees": "EUR", "shipping": "GBP", "cogs": "CNY"},
            },
        },
    })
    assert fx_resp is not None and fx_resp["result"]["isError"] is False
    fx_data = fx_resp["result"]["structuredContent"]
    assert fx_data["identity_verified"] is True
    assert fx_data["base_currency"] == "USD"
    assert "kpis_base" in fx_data and len(fx_data["sensitivity_matrix"]) == 5

    # 6) margin_sentinel & notify_payload via JSON-RPC
    snt_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 20,
        "method": "tools/call",
        "params": {"name": "margin_sentinel", "arguments": {"demo": True, "days": 14, "inject_drift": True}},
    })
    assert snt_resp is not None and snt_resp["result"]["isError"] is False
    snt_data = snt_resp["result"]["structuredContent"]
    assert snt_data["schema_version"] == "sentinel-1.0"
    assert snt_data["vcp_chain"]["chain_intact"] is True
    assert len(snt_data["alerts"]) > 0

    ntf_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 21,
        "method": "tools/call",
        "params": {
            "name": "notify_payload",
            "arguments": {"demo": True, "channel": "slack", "sentinel": snt_data},
        },
    })
    assert ntf_resp is not None and ntf_resp["result"]["isError"] is False
    ntf_data = ntf_resp["result"]["structuredContent"]
    assert ntf_data["channel"] == "slack"
    assert ntf_data["schema_version"] == "notify-1.0"
    assert len(ntf_data["blocks"]) >= 3

    # 7) v2.5 fee_audit & portfolio_consolidate via JSON-RPC
    fa_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 23,
        "method": "tools/call",
        "params": {"name": "fee_audit", "arguments": {"demo": True, "seed": 42}},
    })
    assert fa_resp is not None and fa_resp["result"]["isError"] is False
    fa_data = fa_resp["result"]["structuredContent"]
    assert fa_data["schema_version"] == "fee-audit-1.0"
    assert fa_data["status"] == "OVERCHARGED"
    assert fa_data["total_overcharge_usd"] > 0
    assert len(fa_data["dispute_tickets"]) >= 2

    pf_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 24,
        "method": "tools/call",
        "params": {"name": "portfolio_consolidate", "arguments": {"demo": True, "base_currency": "EUR"}},
    })
    assert pf_resp is not None and pf_resp["result"]["isError"] is False
    pf_data = pf_resp["result"]["structuredContent"]
    assert pf_data["schema_version"] == "portfolio-1.0"
    assert pf_data["base_currency"] == "EUR"
    assert pf_data["identity_verified"] is True
    assert len(pf_data["portfolio_merkle_root"]) == 64
    assert pf_data["verification"]["verified"] is True

    # 7b) v2.6 cash_runway & cohort_ltv via JSON-RPC
    rw_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 27,
        "method": "tools/call",
        "params": {"name": "cash_runway", "arguments": {"demo": True, "supplier_terms": "NET0"}},
    })
    assert rw_resp is not None and rw_resp["result"]["isError"] is False
    rw_data = rw_resp["result"]["structuredContent"]
    assert rw_data["schema_version"] == "runway-1.0"
    assert rw_data["conservation_verified"] is True
    assert rw_data["status"] == "SQUEEZE_RISK"
    assert rw_data["what_if_terms"]["NET15"]["trough_lift_vs_net0_usd"] > 0

    ch_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 28,
        "method": "tools/call",
        "params": {"name": "cohort_ltv", "arguments": {"demo": True, "cac_usd": 18.0}},
    })
    assert ch_resp is not None and ch_resp["result"]["isError"] is False
    ch_data = ch_resp["result"]["structuredContent"]
    assert ch_data["schema_version"] == "cohort-ltv-1.0"
    assert ch_data["pii_redacted"] is True
    assert ch_data["total_customers"] == 36
    assert ch_data["total_orders"] == 75
    assert ch_data["ltv_to_cac_ratio"] > 0

    # 7c) v2.7 tax_season & pricing_optimizer via JSON-RPC
    ts_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 31,
        "method": "tools/call",
        "params": {"name": "tax_season", "arguments": {"demo": True, "tax_year": 2026}},
    })
    assert ts_resp is not None and ts_resp["result"]["isError"] is False
    ts_data = ts_resp["result"]["structuredContent"]
    assert ts_data["schema_version"] == "tax-season-1.0"
    assert ts_data["reconciliation_verified"] is True
    assert ts_data["residual_cents"] == 0
    assert len(ts_data["quarterly_vouchers"]) == 4

    pr_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 32,
        "method": "tools/call",
        "params": {"name": "pricing_optimizer", "arguments": {"demo": True, "target_margin_pct": 55.0}},
    })
    assert pr_resp is not None and pr_resp["result"]["isError"] is False
    pr_data = pr_resp["result"]["structuredContent"]
    assert pr_data["schema_version"] == "pricing-1.0"
    assert pr_data["sku_count"] >= 4
    assert pr_data["projected_30d_profit_lift_usd"] >= 0

    # 7d) v2.8 landed_cost & dead_stock via JSON-RPC
    lc_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 35,
        "method": "tools/call",
        "params": {"name": "landed_cost", "arguments": {"demo": True, "allocation_basis": "weight"}},
    })
    assert lc_resp is not None and lc_resp["result"]["isError"] is False
    lc_data = lc_resp["result"]["structuredContent"]
    assert lc_data["schema_version"] == "landed-cost-1.0"
    assert lc_data["allocation_basis"] == "weight"
    assert lc_data["apportionment_verified"] is True
    assert lc_data["apportionment_residual_cents"] == 0
    assert len(lc_data["tariff_stress_tests"]) == 4

    ds_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 36,
        "method": "tools/call",
        "params": {"name": "dead_stock", "arguments": {"demo": True, "monthly_carrying_cost_pct": 2.5}},
    })
    assert ds_resp is not None and ds_resp["result"]["isError"] is False
    ds_data = ds_resp["result"]["structuredContent"]
    assert ds_data["schema_version"] == "dead-stock-1.0"
    assert ds_data["capital_conservation_verified"] is True
    assert ds_data["dead_and_slow_capital_usd"] > 0
    assert ds_data["sku_count"] == 6

    # 7e) v3.0 ad_roas & cfo_brief via JSON-RPC
    ar_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 39,
        "method": "tools/call",
        "params": {"name": "ad_roas", "arguments": {"demo": True, "period_days": 7}},
    })
    assert ar_resp is not None and ar_resp["result"]["isError"] is False
    ar_data = ar_resp["result"]["structuredContent"]
    assert ar_data["schema_version"] == "ad-roas-1.0"
    assert ar_data["budget_conservation_verified"] is True
    assert ar_data["campaign_count"] == 6
    assert ar_data["projected_30d_profit_lift_usd"] > 0

    cfo_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 40,
        "method": "tools/call",
        "params": {"name": "cfo_brief", "arguments": {"demo": True, "verify": True}},
    })
    assert cfo_resp is not None and cfo_resp["result"]["isError"] is False
    cfo_data = cfo_resp["result"]["structuredContent"]
    assert cfo_data["schema_version"] == "cfo-brief-1.0"
    assert cfo_data["engine_count"] == 10
    assert cfo_data["impact_conservation_verified"] is True
    assert len(cfo_data["cfo_brief_merkle_root"]) == 64
    assert cfo_data["verification"]["verified"] is True

    # 7f) v3.1 subscriptions & nexus via JSON-RPC
    sub_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 43,
        "method": "tools/call",
        "params": {"name": "subscriptions", "arguments": {"demo": True, "gross_margin_pct": 65.0}},
    })
    assert sub_resp is not None and sub_resp["result"]["isError"] is False
    sub_data = sub_resp["result"]["structuredContent"]
    assert sub_data["schema_version"] == "subscriptions-1.0"
    assert sub_data["mrr_conservation_verified"] is True
    assert sub_data["ending_mrr_usd"] == 1066.0
    assert sub_data["arr_usd"] == 12792.0
    assert len(sub_data["dunning_recovery_queue"]) == 3

    nx_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 44,
        "method": "tools/call",
        "params": {"name": "nexus", "arguments": {"demo": True, "registered_states": ["NY"]}},
    })
    assert nx_resp is not None and nx_resp["result"]["isError"] is False
    nx_data = nx_resp["result"]["structuredContent"]
    assert nx_data["schema_version"] == "nexus-1.0"
    assert nx_data["jurisdiction_count"] == 51
    assert nx_data["sales_conservation_verified"] is True
    assert nx_data["triggered_states"] == ["FL", "GA"]
    assert nx_data["registered_states"] == ["NY"]

    # 7g) v3.2 payouts & chargebacks via JSON-RPC
    po_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 47,
        "method": "tools/call",
        "params": {"name": "payouts", "arguments": {"demo": True, "shop": "JSON-RPC Payouts"}},
    })
    assert po_resp is not None and po_resp["result"]["isError"] is False
    po_data = po_resp["result"]["structuredContent"]
    assert po_data["schema_version"] == "payouts-1.0"
    assert po_data["reconciliation_conservation_verified"] is True
    assert po_data["clearing_journal_balanced"] is True
    assert po_data["batch_count"] == 5
    assert po_data["total_expected_payout_usd"] == 19595.56

    cb_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 48,
        "method": "tools/call",
        "params": {"name": "chargebacks", "arguments": {"demo": True, "dispute_fee_usd": 15.0}},
    })
    assert cb_resp is not None and cb_resp["result"]["isError"] is False
    cb_data = cb_resp["result"]["structuredContent"]
    assert cb_data["schema_version"] == "chargeback-1.0"
    assert cb_data["loss_conservation_verified"] is True
    assert cb_data["pii_redacted"] is True
    assert cb_data["visa_vamp_status"] == "BREACH"
    assert cb_data["mastercard_ecp_status"] == "BREACH"

    # 7h) v3.3 statements & rebalance via JSON-RPC
    st_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 51,
        "method": "tools/call",
        "params": {"name": "statements", "arguments": {"demo": True, "shop": "JSON-RPC Statements"}},
    })
    assert st_resp is not None and st_resp["result"]["isError"] is False
    st_data = st_resp["result"]["structuredContent"]
    assert st_data["schema_version"] == "statements-1.0"
    assert st_data["shop"] == "JSON-RPC Statements"
    assert st_data["three_statement_tied_out"] is True
    assert st_data["balance_sheet_balanced"] is True
    assert st_data["retained_earnings_reconciled"] is True
    assert st_data["cash_flow_reconciled"] is True
    assert st_data["income_statement"]["net_income_usd"] == 56627.6

    rb_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 52,
        "method": "tools/call",
        "params": {"name": "rebalance", "arguments": {"demo": True, "service_level": 0.95}},
    })
    assert rb_resp is not None and rb_resp["result"]["isError"] is False
    rb_data = rb_resp["result"]["structuredContent"]
    assert rb_data["schema_version"] == "rebalance-1.0"
    assert rb_data["unit_conservation_verified"] is True
    assert rb_data["financial_conservation_verified"] is True
    assert rb_data["transfer_count"] == 5
    assert rb_data["after_critical_stockout_count"] == 0

    # 7i) v3.4 ar_aging & promo_audit via JSON-RPC
    ar_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 55,
        "method": "tools/call",
        "params": {"name": "ar_aging", "arguments": {"demo": True, "shop": "JSON-RPC Wholesale"}},
    })
    assert ar_resp is not None and ar_resp["result"]["isError"] is False
    ar_data = ar_resp["result"]["structuredContent"]
    assert ar_data["schema_version"] == "ar_aging-1.0"
    assert ar_data["shop"] == "JSON-RPC Wholesale"
    assert ar_data["ar_conservation_verified"] is True
    assert ar_data["allowance_conservation_verified"] is True
    assert ar_data["total_open_ar_usd"] == 51800.0
    assert ar_data["bad_debt_allowance_usd"] == 4852.75
    assert ar_data["blocked_account_count"] == 3

    pa_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 56,
        "method": "tools/call",
        "params": {"name": "promo_audit", "arguments": {"demo": True, "shop": "JSON-RPC Promo"}},
    })
    assert pa_resp is not None and pa_resp["result"]["isError"] is False
    pa_data = pa_resp["result"]["structuredContent"]
    assert pa_data["schema_version"] == "promo-1.0"
    assert pa_data["shop"] == "JSON-RPC Promo"
    assert pa_data["discount_conservation_verified"] is True
    assert pa_data["profit_conservation_verified"] is True
    assert pa_data["discount_conservation_residual_cents"] == 0
    assert pa_data["projected_30d_margin_saved_usd"] == 763.93

    # 7j) v3.5 budget_variance & suppliers via JSON-RPC
    bv_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 59,
        "method": "tools/call",
        "params": {"name": "budget_variance", "arguments": {"demo": True, "shop": "JSON-RPC FP&A"}},
    })
    assert bv_resp is not None and bv_resp["result"]["isError"] is False
    bv_data = bv_resp["result"]["structuredContent"]
    assert bv_data["schema_version"] == "budget-1.0"
    assert bv_data["shop"] == "JSON-RPC FP&A"
    assert bv_data["status"] == "BUDGET_OVERRUN_ALERT"
    assert bv_data["variance_conservation_verified"] is True
    assert bv_data["pv_conservation_verified"] is True
    assert bv_data["reforecast_conservation_verified"] is True
    assert bv_data["net_income_variance_usd"] == -15420.4
    assert bv_data["full_year_reforecast_net_income_usd"] == 154971.6

    sp_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 60,
        "method": "tools/call",
        "params": {"name": "suppliers", "arguments": {"demo": True, "shop": "JSON-RPC Procurement"}},
    })
    assert sp_resp is not None and sp_resp["result"]["isError"] is False
    sp_data = sp_resp["result"]["structuredContent"]
    assert sp_data["schema_version"] == "supplier-1.0"
    assert sp_data["shop"] == "JSON-RPC Procurement"
    assert sp_data["status"] == "SUPPLY_RISK_ALERT"
    assert sp_data["creep_conservation_verified"] is True
    assert sp_data["creep_conservation_residual_cents"] == 0
    assert sp_data["score_conservation_verified"] is True
    assert sp_data["po_count"] == 14
    assert sp_data["supplier_count"] == 4
    assert sp_data["total_recoverable_usd"] == 2145.4

    # 7k) v3.6 payroll & shipping_audit via JSON-RPC
    py_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 63,
        "method": "tools/call",
        "params": {"name": "payroll", "arguments": {"demo": True, "shop": "JSON-RPC Payroll"}},
    })
    assert py_resp is not None and py_resp["result"]["isError"] is False
    py_data = py_resp["result"]["structuredContent"]
    assert py_data["schema_version"] == "payroll-1.0"
    assert py_data["shop"] == "JSON-RPC Payroll"
    assert py_data["status"] == "LABOR_RATIO_ALERT"
    assert py_data["payroll_conservation_verified"] is True
    assert py_data["journal_balanced"] is True
    assert py_data["employee_count"] == 6
    assert py_data["total_gross_pay_usd"] == 36552.0
    assert py_data["total_employer_burden_usd"] == 5991.86
    assert py_data["total_fully_loaded_usd"] == 42543.86

    sa_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 64,
        "method": "tools/call",
        "params": {"name": "shipping_audit", "arguments": {"demo": True, "shop": "JSON-RPC Shipping"}},
    })
    assert sa_resp is not None and sa_resp["result"]["isError"] is False
    sa_data = sa_resp["result"]["structuredContent"]
    assert sa_data["schema_version"] == "shipping-1.0"
    assert sa_data["shop"] == "JSON-RPC Shipping"
    assert sa_data["status"] == "RECOVERY_ALERT"
    assert sa_data["shipping_conservation_verified"] is True
    assert sa_data["shipping_conservation_residual_cents"] == 0
    assert sa_data["shipment_count"] == 16
    assert sa_data["carrier_count"] == 4
    assert sa_data["total_billed_usd"] == 537.0
    assert sa_data["total_recoverable_usd"] == 205.1

    # 7l) v3.7 cap_table & intercompany via JSON-RPC
    ct_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 67,
        "method": "tools/call",
        "params": {
            "name": "cap_table",
            "arguments": {"demo": True, "shop_name": "JSON-RPC Startup", "round_name": "Series A"},
        },
    })
    assert ct_resp is not None and ct_resp["result"]["isError"] is False
    ct_data = ct_resp["result"]["structuredContent"]
    assert ct_data["schema_version"] == "captable-1.0"
    assert ct_data["shop_name"] == "JSON-RPC Startup"
    assert ct_data["round_name"] == "Series A"
    assert ct_data["status"] == "CONTROL_ALERT"
    assert ct_data["share_conservation_verified"] is True
    assert ct_data["ownership_conservation_verified"] is True
    assert ct_data["exit_conservation_verified"] is True
    assert ct_data["round_terms"]["total_fully_diluted_shares"] == 17014513
    assert ct_data["round_terms"]["founder_post_pct"] == 49.96
    assert len(ct_data["cap_table_merkle_root"]) == 64

    ic_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 68,
        "method": "tools/call",
        "params": {
            "name": "intercompany",
            "arguments": {"demo": True, "group_name": "JSON-RPC Holdings"},
        },
    })
    assert ic_resp is not None and ic_resp["result"]["isError"] is False
    ic_data = ic_resp["result"]["structuredContent"]
    assert ic_data["schema_version"] == "interco-1.0"
    assert ic_data["group_name"] == "JSON-RPC Holdings"
    assert ic_data["status"] == "RECONCILIATION_ACTION_NEEDED"
    assert ic_data["entity_count"] == 3
    assert ic_data["all_entities_balanced"] is True
    assert ic_data["eliminations_balanced"] is True
    assert ic_data["consolidated_balanced"] is True
    assert ic_data["consolidation_conservation_verified"] is True
    assert ic_data["cta_conservation_verified"] is True
    assert ic_data["consolidated_income_statement"]["total_revenue_usd"] == 503800.0
    assert ic_data["consolidated_balance_sheet"]["total_assets_usd"] == 762800.0
    assert ic_data["total_cta_usd"] == 7400.0
    assert len(ic_data["consolidation_merkle_root"]) == 64

    # 7m) v3.8 debt_covenants & rev_rec via JSON-RPC
    dc_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 71,
        "method": "tools/call",
        "params": {
            "name": "debt_covenants",
            "arguments": {"demo": True, "shop_name": "JSON-RPC Treasury", "sofr_shock_bps": 100},
        },
    })
    assert dc_resp is not None and dc_resp["result"]["isError"] is False
    dc_data = dc_resp["result"]["structuredContent"]
    assert dc_data["schema_version"] == "debt-1.0"
    assert dc_data["shop_name"] == "JSON-RPC Treasury"
    assert dc_data["sofr_shock_bps"] == 100
    assert dc_data["status"] == "COVENANT_BREACH"
    assert dc_data["amortization_conservation_verified"] is True
    assert dc_data["debt_service_conservation_verified"] is True
    assert dc_data["journal_balanced"] is True
    assert dc_data["portfolio_summary"]["total_debt_usd"] == 1_180_000.0
    assert len(dc_data["debt_merkle_root"]) == 64

    rr_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 72,
        "method": "tools/call",
        "params": {
            "name": "rev_rec",
            "arguments": {"demo": True, "shop_name": "JSON-RPC SaaS", "report_period": "2026-12"},
        },
    })
    assert rr_resp is not None and rr_resp["result"]["isError"] is False
    rr_data = rr_resp["result"]["structuredContent"]
    assert rr_data["schema_version"] == "revrec-1.0"
    assert rr_data["shop_name"] == "JSON-RPC SaaS"
    assert rr_data["report_period"] == "2026-12"
    assert rr_data["status"] == "AUDIT_READY"
    assert rr_data["ssp_conservation_verified"] is True
    assert rr_data["recognition_conservation_verified"] is True
    assert rr_data["rollforward_conservation_verified"] is True
    assert rr_data["liability_split_verified"] is True
    assert rr_data["journal_balanced"] is True
    assert rr_data["period_summary"]["ending_deferred_usd"] == 80_400.0
    assert len(rr_data["revrec_merkle_root"]) == 64

    # 7n) v3.9 treasury_sweep & inventory_costing via JSON-RPC
    tr_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 75,
        "method": "tools/call",
        "params": {
            "name": "treasury_sweep",
            "arguments": {"demo": True, "shop_name": "JSON-RPC Treasury Co", "state_tax_rate_pct": 9.3},
        },
    })
    assert tr_resp is not None and tr_resp["result"]["isError"] is False
    tr_data = tr_resp["result"]["structuredContent"]
    assert tr_data["schema_version"] == "treasury-1.0"
    assert tr_data["shop_name"] == "JSON-RPC Treasury Co"
    assert tr_data["status"] == "FDIC_RISK_CRITICAL"
    assert tr_data["sweep_conservation_verified"] is True
    assert tr_data["transfer_conservation_verified"] is True
    assert tr_data["fdic_compliance_verified"] is True
    assert tr_data["liquidity_floor_verified"] is True
    assert tr_data["journal_balanced"] is True
    assert tr_data["pre_sweep_summary"]["total_cash_usd"] == 1_450_000.0
    assert tr_data["post_sweep_summary"]["uninsured_exposure_usd"] == 0.0
    assert len(tr_data["treasury_merkle_root"]) == 64

    icv_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 76,
        "method": "tools/call",
        "params": {
            "name": "inventory_costing",
            "arguments": {
                "demo": True,
                "shop_name": "JSON-RPC Inventory Co",
                "reporting_method": "LIFO",
            },
        },
    })
    assert icv_resp is not None and icv_resp["result"]["isError"] is False
    icv_data = icv_resp["result"]["structuredContent"]
    assert icv_data["schema_version"] == "invcost-1.0"
    assert icv_data["shop_name"] == "JSON-RPC Inventory Co"
    assert icv_data["reporting_method"] == "LIFO"
    assert icv_data["status"] == "WRITEDOWN_ACTION_REQUIRED"
    assert icv_data["gafs_conservation_verified"] is True
    assert icv_data["unit_conservation_verified"] is True
    assert icv_data["lifo_reserve_verified"] is True
    assert icv_data["lcnrv_conservation_verified"] is True
    assert icv_data["journal_balanced"] is True
    assert icv_data["reporting_summary"]["cogs_usd"] == 25_595.0
    assert icv_data["lifo_reserve_usd"] == 1_895.0
    assert len(icv_data["invcost_merkle_root"]) == 64

    # 7o) v4.0 tax_provision & board_pack via JSON-RPC (60-tools milestone)
    tp_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 79,
        "method": "tools/call",
        "params": {
            "name": "tax_provision",
            "arguments": {
                "demo": True,
                "shop_name": "JSON-RPC Tax Corp",
                "tax_year": 2026,
            },
        },
    })
    assert tp_resp is not None and tp_resp["result"]["isError"] is False
    tp_data = tp_resp["result"]["structuredContent"]
    assert tp_data["schema_version"] == "taxprov-1.0"
    assert tp_data["shop_name"] == "JSON-RPC Tax Corp"
    assert tp_data["tax_year"] == 2026
    assert tp_data["status"] == "ESTIMATED_PAYMENT_DUE"
    assert tp_data["m1_bridge_verified"] is True
    assert tp_data["provision_conservation_verified"] is True
    assert tp_data["etr_reconciliation_verified"] is True
    assert tp_data["quarterly_schedule_verified"] is True
    assert tp_data["journal_balanced"] is True
    assert tp_data["provision_summary"]["total_tax_provision_usd"] == 188_267.75
    assert tp_data["provision_summary"]["effective_tax_rate_pct"] == 22.15
    assert len(tp_data["taxprov_merkle_root"]) == 64

    bp_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 80,
        "method": "tools/call",
        "params": {
            "name": "board_pack",
            "arguments": {
                "demo": True,
                "company_name": "JSON-RPC Board Holdings",
                "quarter": "2026-Q4",
                "include_html": True,
            },
        },
    })
    assert bp_resp is not None and bp_resp["result"]["isError"] is False
    bp_data = bp_resp["result"]["structuredContent"]
    assert bp_data["schema_version"] == "boardpack-1.0"
    assert bp_data["company_name"] == "JSON-RPC Board Holdings"
    assert bp_data["quarter"] == "2026-Q4"
    assert bp_data["pillar_count"] == 8
    assert bp_data["governance_score"] == 63
    assert bp_data["governance_grade"] == "D"
    assert bp_data["all_subengines_verified"] is True
    assert bp_data["merkle_chain_verified"] is True
    assert bp_data["governance_score_valid"] is True
    assert bp_data["strict_csp_html_verified"] is True
    assert len(bp_data["board_pack_merkle_root"]) == 64

    # 7p) v4.1 lease_accounting & valuation via JSON-RPC (62 tools · 5,000+ proofs)
    la_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 83,
        "method": "tools/call",
        "params": {
            "name": "lease_accounting",
            "arguments": {
                "demo": True,
                "shop_name": "JSON-RPC Lease Corp",
                "as_of_period": "2026-12",
                "report_month_index": 1,
            },
        },
    })
    assert la_resp is not None and la_resp["result"]["isError"] is False
    la_data = la_resp["result"]["structuredContent"]
    assert la_data["schema_version"] == "lease842-1.0"
    assert la_data["shop_name"] == "JSON-RPC Lease Corp"
    assert la_data["status"] == "ASC842_COMPLIANT"
    assert la_data["liability_conservation_verified"] is True
    assert la_data["rou_conservation_verified"] is True
    assert la_data["straight_line_verified"] is True
    assert la_data["maturity_tieout_verified"] is True
    assert la_data["liability_split_verified"] is True
    assert la_data["journal_balanced"] is True
    assert la_data["portfolio_summary"]["total_initial_lease_liability_usd"] == 673_584.19
    assert len(la_data["lease842_merkle_root"]) == 64

    val_resp = handle_message({
        "jsonrpc": "2.0",
        "id": 84,
        "method": "tools/call",
        "params": {
            "name": "valuation",
            "arguments": {
                "demo": True,
                "company_name": "JSON-RPC Val Holdings",
                "valuation_date": "2026-12-31",
            },
        },
    })
    assert val_resp is not None and val_resp["result"]["isError"] is False
    val_data = val_resp["result"]["structuredContent"]
    assert val_data["schema_version"] == "valuation-1.0"
    assert val_data["company_name"] == "JSON-RPC Val Holdings"
    assert val_data["status"] == "TERMINAL_VALUE_HEAVY"
    assert val_data["ufcf_conservation_verified"] is True
    assert val_data["dcf_conservation_verified"] is True
    assert val_data["ev_bridge_verified"] is True
    assert val_data["sensitivity_monotonicity_verified"] is True
    assert val_data["dcf_summary"]["blended_ev_usd"] == 24_577_437.81
    assert val_data["dcf_summary"]["blended_equity_value_usd"] == 24_847_437.81
    assert len(val_data["valuation_merkle_root"]) == 64

    # 8) resources/read via omni_one.mcp.protocol directly (v2.3–v4.1 resources)
    from omni_one.mcp.protocol import handle_message as pkg_handle_message

    rm = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 19,
        "method": "resources/read",
        "params": {"uri": "omni://shop/audit-manifest"},
    })
    assert rm is not None and "result" in rm
    manifest_payload = json.loads(rm["result"]["contents"][0]["text"])
    assert len(manifest_payload["packet_merkle_root"]) == 64
    assert manifest_payload["ledger_summary"]["balanced"] is True

    rs = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 22,
        "method": "resources/read",
        "params": {"uri": "omni://shop/sentinel"},
    })
    assert rs is not None and "result" in rs
    sentinel_res_payload = json.loads(rs["result"]["contents"][0]["text"])
    assert sentinel_res_payload["schema_version"] == "sentinel-1.0"
    assert sentinel_res_payload["shop"] == "demo"
    assert sentinel_res_payload["vcp_chain"]["chain_intact"] is True
    assert len(sentinel_res_payload["alerts"]) > 0

    rfa = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 25,
        "method": "resources/read",
        "params": {"uri": "omni://shop/fee-audit"},
    })
    assert rfa is not None and "result" in rfa
    fee_res_payload = json.loads(rfa["result"]["contents"][0]["text"])
    assert fee_res_payload["schema_version"] == "fee-audit-1.0"
    assert fee_res_payload["total_overcharge_usd"] > 0

    rpf = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 26,
        "method": "resources/read",
        "params": {"uri": "omni://portfolio/consolidated"},
    })
    assert rpf is not None and "result" in rpf
    port_res_payload = json.loads(rpf["result"]["contents"][0]["text"])
    assert port_res_payload["schema_version"] == "portfolio-1.0"
    assert port_res_payload["identity_verified"] is True
    assert port_res_payload["verification"]["verified"] is True

    rrw = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 29,
        "method": "resources/read",
        "params": {"uri": "omni://shop/runway"},
    })
    assert rrw is not None and "result" in rrw
    runway_res_payload = json.loads(rrw["result"]["contents"][0]["text"])
    assert runway_res_payload["schema_version"] == "runway-1.0"
    assert runway_res_payload["conservation_verified"] is True

    rch = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 30,
        "method": "resources/read",
        "params": {"uri": "omni://shop/cohorts"},
    })
    assert rch is not None and "result" in rch
    cohorts_res_payload = json.loads(rch["result"]["contents"][0]["text"])
    assert cohorts_res_payload["schema_version"] == "cohort-ltv-1.0"
    assert cohorts_res_payload["pii_redacted"] is True
    assert cohorts_res_payload["total_customers"] == 36

    rts = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 33,
        "method": "resources/read",
        "params": {"uri": "omni://shop/tax-season"},
    })
    assert rts is not None and "result" in rts
    ts_res_payload = json.loads(rts["result"]["contents"][0]["text"])
    assert ts_res_payload["schema_version"] == "tax-season-1.0"
    assert ts_res_payload["reconciliation_verified"] is True
    assert len(ts_res_payload["quarterly_vouchers"]) == 4

    rpr = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 34,
        "method": "resources/read",
        "params": {"uri": "omni://shop/pricing"},
    })
    assert rpr is not None and "result" in rpr
    pr_res_payload = json.loads(rpr["result"]["contents"][0]["text"])
    assert pr_res_payload["schema_version"] == "pricing-1.0"
    assert pr_res_payload["sku_count"] >= 4
    assert pr_res_payload["projected_30d_profit_lift_usd"] >= 0

    rlc = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 37,
        "method": "resources/read",
        "params": {"uri": "omni://shop/landed-cost"},
    })
    assert rlc is not None and "result" in rlc
    lc_res_payload = json.loads(rlc["result"]["contents"][0]["text"])
    assert lc_res_payload["schema_version"] == "landed-cost-1.0"
    assert lc_res_payload["apportionment_verified"] is True
    assert lc_res_payload["apportionment_residual_cents"] == 0

    rds = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 38,
        "method": "resources/read",
        "params": {"uri": "omni://shop/dead-stock"},
    })
    assert rds is not None and "result" in rds
    ds_res_payload = json.loads(rds["result"]["contents"][0]["text"])
    assert ds_res_payload["schema_version"] == "dead-stock-1.0"
    assert ds_res_payload["capital_conservation_verified"] is True
    assert ds_res_payload["dead_and_slow_capital_usd"] > 0

    rar = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 41,
        "method": "resources/read",
        "params": {"uri": "omni://shop/ad-roas"},
    })
    assert rar is not None and "result" in rar
    ar_res_payload = json.loads(rar["result"]["contents"][0]["text"])
    assert ar_res_payload["schema_version"] == "ad-roas-1.0"
    assert ar_res_payload["budget_conservation_verified"] is True
    assert ar_res_payload["projected_30d_profit_lift_usd"] > 0

    rcfo = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 42,
        "method": "resources/read",
        "params": {"uri": "omni://shop/cfo-brief"},
    })
    assert rcfo is not None and "result" in rcfo
    cfo_res_payload = json.loads(rcfo["result"]["contents"][0]["text"])
    assert cfo_res_payload["schema_version"] == "cfo-brief-1.0"
    assert cfo_res_payload["engine_count"] == 10
    assert cfo_res_payload["impact_conservation_verified"] is True
    assert len(cfo_res_payload["cfo_brief_merkle_root"]) == 64
    assert cfo_res_payload["verification"]["verified"] is True

    rsub = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 45,
        "method": "resources/read",
        "params": {"uri": "omni://shop/subscriptions"},
    })
    assert rsub is not None and "result" in rsub
    sub_res_payload = json.loads(rsub["result"]["contents"][0]["text"])
    assert sub_res_payload["schema_version"] == "subscriptions-1.0"
    assert sub_res_payload["mrr_conservation_verified"] is True
    assert sub_res_payload["ending_mrr_usd"] == 1066.0

    rnx = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 46,
        "method": "resources/read",
        "params": {"uri": "omni://shop/nexus"},
    })
    assert rnx is not None and "result" in rnx
    nx_res_payload = json.loads(rnx["result"]["contents"][0]["text"])
    assert nx_res_payload["schema_version"] == "nexus-1.0"
    assert nx_res_payload["jurisdiction_count"] == 51
    assert nx_res_payload["sales_conservation_verified"] is True
    assert nx_res_payload["triggered_count"] == 2

    rpo = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 49,
        "method": "resources/read",
        "params": {"uri": "omni://shop/payouts"},
    })
    assert rpo is not None and "result" in rpo
    po_res_payload = json.loads(rpo["result"]["contents"][0]["text"])
    assert po_res_payload["schema_version"] == "payouts-1.0"
    assert po_res_payload["reconciliation_conservation_verified"] is True
    assert po_res_payload["clearing_journal_balanced"] is True
    assert po_res_payload["batch_count"] == 5

    rcb = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 50,
        "method": "resources/read",
        "params": {"uri": "omni://shop/chargebacks"},
    })
    assert rcb is not None and "result" in rcb
    cb_res_payload = json.loads(rcb["result"]["contents"][0]["text"])
    assert cb_res_payload["schema_version"] == "chargeback-1.0"
    assert cb_res_payload["loss_conservation_verified"] is True
    assert cb_res_payload["pii_redacted"] is True
    assert cb_res_payload["visa_vamp_status"] == "BREACH"

    rst = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 53,
        "method": "resources/read",
        "params": {"uri": "omni://shop/statements"},
    })
    assert rst is not None and "result" in rst
    st_res_payload = json.loads(rst["result"]["contents"][0]["text"])
    assert st_res_payload["schema_version"] == "statements-1.0"
    assert st_res_payload["three_statement_tied_out"] is True
    assert st_res_payload["balance_sheet_balanced"] is True
    assert st_res_payload["income_statement"]["net_income_usd"] == 56627.6

    rrb = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 54,
        "method": "resources/read",
        "params": {"uri": "omni://shop/rebalance"},
    })
    assert rrb is not None and "result" in rrb
    rb_res_payload = json.loads(rrb["result"]["contents"][0]["text"])
    assert rb_res_payload["schema_version"] == "rebalance-1.0"
    assert rb_res_payload["unit_conservation_verified"] is True
    assert rb_res_payload["financial_conservation_verified"] is True
    assert rb_res_payload["transfer_count"] == 5
    assert rb_res_payload["after_critical_stockout_count"] == 0

    rara = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 57,
        "method": "resources/read",
        "params": {"uri": "omni://shop/ar-aging"},
    })
    assert rara is not None and "result" in rara
    ara_res_payload = json.loads(rara["result"]["contents"][0]["text"])
    assert ara_res_payload["schema_version"] == "ar_aging-1.0"
    assert ara_res_payload["ar_conservation_verified"] is True
    assert ara_res_payload["allowance_conservation_verified"] is True
    assert ara_res_payload["total_open_ar_usd"] == 51800.0
    assert ara_res_payload["blocked_account_count"] == 3

    rpa = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 58,
        "method": "resources/read",
        "params": {"uri": "omni://shop/promo-audit"},
    })
    assert rpa is not None and "result" in rpa
    pa_res_payload = json.loads(rpa["result"]["contents"][0]["text"])
    assert pa_res_payload["schema_version"] == "promo-1.0"
    assert pa_res_payload["discount_conservation_verified"] is True
    assert pa_res_payload["profit_conservation_verified"] is True
    assert pa_res_payload["projected_30d_margin_saved_usd"] == 763.93

    rbv = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 61,
        "method": "resources/read",
        "params": {"uri": "omni://shop/budget-variance"},
    })
    assert rbv is not None and "result" in rbv
    bv_res_payload = json.loads(rbv["result"]["contents"][0]["text"])
    assert bv_res_payload["schema_version"] == "budget-1.0"
    assert bv_res_payload["variance_conservation_verified"] is True
    assert bv_res_payload["pv_conservation_verified"] is True
    assert bv_res_payload["reforecast_conservation_verified"] is True
    assert bv_res_payload["net_income_variance_usd"] == -15420.4

    rsp = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 62,
        "method": "resources/read",
        "params": {"uri": "omni://shop/suppliers"},
    })
    assert rsp is not None and "result" in rsp
    sp_res_payload = json.loads(rsp["result"]["contents"][0]["text"])
    assert sp_res_payload["schema_version"] == "supplier-1.0"
    assert sp_res_payload["creep_conservation_verified"] is True
    assert sp_res_payload["score_conservation_verified"] is True
    assert sp_res_payload["po_count"] == 14
    assert sp_res_payload["total_recoverable_usd"] == 2145.4

    rpy = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 65,
        "method": "resources/read",
        "params": {"uri": "omni://shop/payroll"},
    })
    assert rpy is not None and "result" in rpy
    py_res_payload = json.loads(rpy["result"]["contents"][0]["text"])
    assert py_res_payload["schema_version"] == "payroll-1.0"
    assert py_res_payload["payroll_conservation_verified"] is True
    assert py_res_payload["journal_balanced"] is True
    assert py_res_payload["employee_count"] == 6
    assert py_res_payload["total_fully_loaded_usd"] == 42543.86

    rsa = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 66,
        "method": "resources/read",
        "params": {"uri": "omni://shop/shipping-audit"},
    })
    assert rsa is not None and "result" in rsa
    sa_res_payload = json.loads(rsa["result"]["contents"][0]["text"])
    assert sa_res_payload["schema_version"] == "shipping-1.0"
    assert sa_res_payload["shipping_conservation_verified"] is True
    assert sa_res_payload["shipping_conservation_residual_cents"] == 0
    assert sa_res_payload["shipment_count"] == 16
    assert sa_res_payload["total_recoverable_usd"] == 205.1

    rct = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 69,
        "method": "resources/read",
        "params": {"uri": "omni://shop/cap-table"},
    })
    assert rct is not None and "result" in rct
    ct_res_payload = json.loads(rct["result"]["contents"][0]["text"])
    assert ct_res_payload["schema_version"] == "captable-1.0"
    assert ct_res_payload["share_conservation_verified"] is True
    assert ct_res_payload["ownership_conservation_verified"] is True
    assert ct_res_payload["exit_conservation_verified"] is True
    assert ct_res_payload["round_terms"]["total_fully_diluted_shares"] == 17014513
    assert len(ct_res_payload["cap_table_merkle_root"]) == 64

    ric = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 70,
        "method": "resources/read",
        "params": {"uri": "omni://shop/intercompany"},
    })
    assert ric is not None and "result" in ric
    ic_res_payload = json.loads(ric["result"]["contents"][0]["text"])
    assert ic_res_payload["schema_version"] == "interco-1.0"
    assert ic_res_payload["all_entities_balanced"] is True
    assert ic_res_payload["eliminations_balanced"] is True
    assert ic_res_payload["consolidated_balanced"] is True
    assert ic_res_payload["consolidation_conservation_verified"] is True
    assert ic_res_payload["cta_conservation_verified"] is True
    assert ic_res_payload["consolidated_balance_sheet"]["total_assets_usd"] == 762800.0
    assert len(ic_res_payload["consolidation_merkle_root"]) == 64

    rdc = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 73,
        "method": "resources/read",
        "params": {"uri": "omni://shop/debt-covenants"},
    })
    assert rdc is not None and "result" in rdc
    dc_res_payload = json.loads(rdc["result"]["contents"][0]["text"])
    assert dc_res_payload["schema_version"] == "debt-1.0"
    assert dc_res_payload["amortization_conservation_verified"] is True
    assert dc_res_payload["debt_service_conservation_verified"] is True
    assert dc_res_payload["journal_balanced"] is True
    assert dc_res_payload["portfolio_summary"]["total_debt_usd"] == 1_180_000.0
    assert len(dc_res_payload["debt_merkle_root"]) == 64

    rrr = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 74,
        "method": "resources/read",
        "params": {"uri": "omni://shop/rev-rec"},
    })
    assert rrr is not None and "result" in rrr
    rr_res_payload = json.loads(rrr["result"]["contents"][0]["text"])
    assert rr_res_payload["schema_version"] == "revrec-1.0"
    assert rr_res_payload["ssp_conservation_verified"] is True
    assert rr_res_payload["recognition_conservation_verified"] is True
    assert rr_res_payload["rollforward_conservation_verified"] is True
    assert rr_res_payload["liability_split_verified"] is True
    assert rr_res_payload["journal_balanced"] is True
    assert rr_res_payload["period_summary"]["ending_deferred_usd"] == 80_400.0
    assert len(rr_res_payload["revrec_merkle_root"]) == 64

    rtr = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 77,
        "method": "resources/read",
        "params": {"uri": "omni://shop/treasury-sweep"},
    })
    assert rtr is not None and "result" in rtr
    tr_res_payload = json.loads(rtr["result"]["contents"][0]["text"])
    assert tr_res_payload["schema_version"] == "treasury-1.0"
    assert tr_res_payload["sweep_conservation_verified"] is True
    assert tr_res_payload["transfer_conservation_verified"] is True
    assert tr_res_payload["fdic_compliance_verified"] is True
    assert tr_res_payload["liquidity_floor_verified"] is True
    assert tr_res_payload["journal_balanced"] is True
    assert tr_res_payload["pre_sweep_summary"]["total_cash_usd"] == 1_450_000.0
    assert tr_res_payload["post_sweep_summary"]["uninsured_exposure_usd"] == 0.0
    assert len(tr_res_payload["treasury_merkle_root"]) == 64

    riv = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 78,
        "method": "resources/read",
        "params": {"uri": "omni://shop/inventory-costing"},
    })
    assert riv is not None and "result" in riv
    iv_res_payload = json.loads(riv["result"]["contents"][0]["text"])
    assert iv_res_payload["schema_version"] == "invcost-1.0"
    assert iv_res_payload["gafs_conservation_verified"] is True
    assert iv_res_payload["unit_conservation_verified"] is True
    assert iv_res_payload["lifo_reserve_verified"] is True
    assert iv_res_payload["lcnrv_conservation_verified"] is True
    assert iv_res_payload["journal_balanced"] is True
    assert iv_res_payload["reporting_summary"]["gafs_usd"] == 40_060.0
    assert iv_res_payload["lifo_reserve_usd"] == 1_895.0
    assert len(iv_res_payload["invcost_merkle_root"]) == 64

    rtp = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 81,
        "method": "resources/read",
        "params": {"uri": "omni://shop/tax-provision"},
    })
    assert rtp is not None and "result" in rtp
    tp_res_payload = json.loads(rtp["result"]["contents"][0]["text"])
    assert tp_res_payload["schema_version"] == "taxprov-1.0"
    assert tp_res_payload["m1_bridge_verified"] is True
    assert tp_res_payload["provision_conservation_verified"] is True
    assert tp_res_payload["etr_reconciliation_verified"] is True
    assert tp_res_payload["quarterly_schedule_verified"] is True
    assert tp_res_payload["journal_balanced"] is True
    assert tp_res_payload["provision_summary"]["total_tax_provision_usd"] == 188_267.75
    assert len(tp_res_payload["taxprov_merkle_root"]) == 64

    rbp = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 82,
        "method": "resources/read",
        "params": {"uri": "omni://shop/board-pack"},
    })
    assert rbp is not None and "result" in rbp
    bp_res_payload = json.loads(rbp["result"]["contents"][0]["text"])
    assert bp_res_payload["schema_version"] == "boardpack-1.0"
    assert bp_res_payload["pillar_count"] == 8
    assert bp_res_payload["governance_score"] == 63
    assert bp_res_payload["all_subengines_verified"] is True
    assert bp_res_payload["merkle_chain_verified"] is True
    assert bp_res_payload["governance_score_valid"] is True
    assert bp_res_payload["strict_csp_html_verified"] is True
    assert len(bp_res_payload["board_pack_merkle_root"]) == 64

    rla = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 85,
        "method": "resources/read",
        "params": {"uri": "omni://shop/lease-accounting"},
    })
    assert rla is not None and "result" in rla
    la_res_payload = json.loads(rla["result"]["contents"][0]["text"])
    assert la_res_payload["schema_version"] == "lease842-1.0"
    assert la_res_payload["status"] == "ASC842_COMPLIANT"
    assert la_res_payload["liability_conservation_verified"] is True
    assert la_res_payload["rou_conservation_verified"] is True
    assert la_res_payload["straight_line_verified"] is True
    assert la_res_payload["maturity_tieout_verified"] is True
    assert la_res_payload["liability_split_verified"] is True
    assert la_res_payload["journal_balanced"] is True
    assert la_res_payload["portfolio_summary"]["total_initial_lease_liability_usd"] == 673_584.19
    assert len(la_res_payload["lease842_merkle_root"]) == 64

    rvl = pkg_handle_message({
        "jsonrpc": "2.0",
        "id": 86,
        "method": "resources/read",
        "params": {"uri": "omni://shop/valuation"},
    })
    assert rvl is not None and "result" in rvl
    vl_res_payload = json.loads(rvl["result"]["contents"][0]["text"])
    assert vl_res_payload["schema_version"] == "valuation-1.0"
    assert vl_res_payload["status"] == "TERMINAL_VALUE_HEAVY"
    assert vl_res_payload["ufcf_conservation_verified"] is True
    assert vl_res_payload["dcf_conservation_verified"] is True
    assert vl_res_payload["ev_bridge_verified"] is True
    assert vl_res_payload["sensitivity_monotonicity_verified"] is True
    assert vl_res_payload["dcf_summary"]["blended_ev_usd"] == 24_577_437.81
    assert vl_res_payload["dcf_summary"]["blended_equity_value_usd"] == 24_847_437.81
    assert len(vl_res_payload["valuation_merkle_root"]) == 64

    # 9) Unknown method & unknown tool error codes
    unk_m = handle_message({"jsonrpc": "2.0", "id": 14, "method": "nope/method"})
    assert unk_m is not None and unk_m["error"]["code"] == -32601
    unk_t = handle_message({"jsonrpc": "2.0", "id": 15, "method": "tools/call", "params": {"name": "does_not_exist"}})
    assert unk_t is not None and unk_t["error"]["code"] == -32602


def test_mcp_legacy_line_protocol_and_stdio_subprocess():
    """Legacy {"id", "tool", "args"} protocol remains 100% backward compatible over stdio."""
    leg = handle_message({"id": 7, "tool": "seller_close", "args": {"demo": True, "seed": 42}})
    assert leg is not None and leg["ok"] is True and leg["id"] == 7
    assert leg["result"]["kpis"]["true_profit"] == 169.09

    # Real stdio subprocess test mixing JSON-RPC initialize + tools/list + legacy call
    stdin_lines = "\n".join([
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
        json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
        json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
        json.dumps({"id": 3, "tool": "simulate_profit", "args": {"seed": 42, "cogs_reduction_pct": 10.0}}),
    ]) + "\n"
    proc = subprocess.run(
        [sys.executable, "-m", "omni_one.mcp_server"],
        input=stdin_lines,
        capture_output=True,
        text=True,
        env={"PYTHONPATH": "src", "SELLER_LLM": "mock", "SELLER_MAX_LLM_USD": "0.0"},
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    lines = [json.loads(ln) for ln in proc.stdout.strip().splitlines() if ln.strip()]
    assert len(lines) == 3  # notification produced no line
    assert lines[0]["result"]["protocolVersion"] == MCP_PROTOCOL_VERSION
    assert lines[0]["result"]["serverInfo"]["version"] == "4.1.0"
    assert len(lines[1]["result"]["tools"]) == 62
    assert lines[2]["ok"] is True and lines[2]["result"]["deltas"]["cogs_savings_usd"] > 0
