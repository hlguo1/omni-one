"""
Omni-One REST API meta routes — Prometheus metrics, CSV export, and OpenAPI tag catalog.

Owns the process-wide singleton `COUNTERS` (exact 20 keys), canonical `OPENAPI_TAGS`
(9 tags), `DOMAIN_CLOSES` (12 close domains), `bump()`, `render_metrics()` /
`prometheus_text()`, and `mount_meta_routes(app)`.
$0, offline-first.
"""
from __future__ import annotations

import contextlib
import tempfile
from collections import Counter
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import PlainTextResponse, Response

COUNTERS: Counter[str] = Counter({
    "briefings_total": 0,
    "scenarios_runs_total": 0,
    "operations_total": 0,
    "vision_total": 0,
    "analyzes_total": 0,
    "closes_total": 0,
    "close_uploads_total": 0,
    "close_verifies_total": 0,
    "simulations_total": 0,
    "pipeline_closes_total": 0,
    "vision_closes_total": 0,
    "micro_closes_total": 0,
    "revops_closes_total": 0,
    "ops_closes_total": 0,
    "returns_closes_total": 0,
    "cashflow_closes_total": 0,
    "reputation_closes_total": 0,
    "forecast_closes_total": 0,
    "rollup_closes_total": 0,
    "auto_runs_total": 0,
})

OPENAPI_TAGS: list[str] = [
    "Health",
    "AI",
    "Data",
    "Analytics",
    "Seller OS",
    "Vision",
    "Verticals",
    "Admin",
    "Ops",
]

DOMAIN_CLOSES: list[str] = [
    "seller",
    "pipeline",
    "vision",
    "micro",
    "revenue",
    "ops",
    "returns",
    "cashflow",
    "reputation",
    "forecast",
    "rollup",
    "auto",
]


def bump(key: str, n: int = 1) -> None:
    """Increment an operational counter in the shared `COUNTERS` singleton."""
    with contextlib.suppress(Exception):
        COUNTERS[key] += n


def render_metrics() -> str:
    """Render Prometheus exposition text for `COUNTERS` and process liveness."""
    lines = ["# HELP omni_one_requests Total Omni-One ops requests", "# TYPE omni_one_requests counter"]
    for k, v in COUNTERS.items():
        lines.append(f'omni_one_requests{{op="{k}"}} {int(v)}')
    lines.append("# HELP omni_one_up 1 if process alive")
    lines.append("# TYPE omni_one_up gauge")
    lines.append("omni_one_up 1")
    return "\n".join(lines) + "\n"


prometheus_text = render_metrics


def mount_meta_routes(app: FastAPI) -> None:
    """Register `/metrics`, `/api/v1/seller/export.csv`, and `/api/v1/openapi-tags`."""

    @app.get("/metrics", tags=["Ops"], response_class=PlainTextResponse, summary="Prometheus metrics ($0)")
    async def metrics() -> PlainTextResponse:
        return PlainTextResponse(render_metrics(), media_type="text/plain; version=0.0.4")

    @app.get("/api/v1/seller/export.csv", tags=["Seller OS"], summary="Briefing KPIs + actions as CSV")
    async def seller_export_csv(demo: bool = True, seed: int = 42):
        from omni_one.packs.seller_export import briefing_to_csv
        from omni_one.packs.seller_os import (
            build_seller_briefing,
            ingest_seller_folder,
            make_seller_demo_folder,
        )

        with tempfile.TemporaryDirectory() as tmp:
            d = make_seller_demo_folder(Path(tmp) / "d", seed=seed)
            events, _ = ingest_seller_folder(d)
            b = build_seller_briefing(events)
            bump("briefings_total")
            csv_text = briefing_to_csv(b)
        return Response(
            content=csv_text,
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=briefing.csv"},
        )

    @app.get("/api/v1/openapi-tags", tags=["Ops"], summary="Tag catalog for integrators")
    async def tags() -> dict:
        from omni_one import mcp_server as _mcp

        return {
            "tags": list(OPENAPI_TAGS),
            "closes": list(DOMAIN_CLOSES),
            "v2_capabilities": [
                "verifiable_close_protocol_v1",
                "omnichannel_10_connectors",
                "payout_reconciliation",
                "sku_unit_economics",
                "working_capital_reorder_optimizer",
                "counterfactual_what_if_simulator",
                "longitudinal_close_memory",
                "multipart_browser_upload_close",
                "mcp_jsonrpc_2_0",
            ],
            "v2_1_capabilities": [
                "selective_disclosure_proof_certificates",
                "tax_and_cash_reserve_vault",
                "morning_brief_html_digest",
                "persistent_action_checklist",
                "folder_watcher_auto_close",
                "mcp_resources_and_prompts",
            ],
            "v2_2_capabilities": [
                "double_entry_general_ledger",
                "cpa_exports_qbo_xero_beancount",
                "cryptographic_close_diff",
                "reproducible_benchmarks",
            ],
            "v2_3_capabilities": [
                "self_verifying_cpa_audit_packet",
                "standalone_offline_verify_py",
                "multi_currency_fx_normalization",
                "cross_border_fx_sensitivity",
            ],
            "v2_4_capabilities": [
                "margin_sentinel_early_warning",
                "webhook_notification_payloads_slack_discord_teams_email",
                "typescript_sdk_v2_4_full_sidecar_parity",
                "accountant_pwa_v2_4_audit_fx_export",
            ],
            "v2_5_capabilities": [
                "marketplace_fee_schedule_auditor_and_dispute_tickets",
                "multi_shop_multi_currency_portfolio_merkle_consolidation",
                "dynamic_shell_completions_bash_zsh_fish",
                "cli_dx_version_and_doctor_json",
            ],
            "v2_6_capabilities": [
                "working_capital_cash_runway_and_supplier_terms_planner",
                "privacy_safe_customer_cohort_retention_and_rfm_ltv",
                "modular_cli_commands_facade_architecture",
                "typescript_sdk_v2_6_runway_and_cohorts_parity",
            ],
            "v2_7_capabilities": [
                "irs_1099k_schedule_c_tax_season_reconciliation_and_1040es",
                "unit_economics_sku_pricing_and_bundle_optimizer",
                "modular_rest_api_routes_facade_architecture",
                "typescript_sdk_v2_7_tax_season_and_pricing_parity",
            ],
            "v2_8_capabilities": [
                "landed_cost_hamilton_apportionment_and_tariff_margin_shield",
                "dead_stock_carrying_bleed_gmroi_and_markdown_liquidation_ladder",
                "modular_mcp_package_facade_architecture",
                "typescript_sdk_v2_8_landed_cost_and_dead_stock_parity",
            ],
            "v3_0_capabilities": [
                "unified_autonomous_cfo_decision_brief_10_engine_merkle_orchestrator",
                "multi_channel_ad_spend_poas_stop_loss_hamilton_reallocator",
                "modular_python_sdk_quad_facade_architecture",
                "typescript_sdk_v3_0_cfo_and_ad_roas_parity",
            ],
            "v3_1_capabilities": [
                "subscription_recurring_revenue_mrr_arr_waterfall_and_dunning_recovery",
                "us_51_jurisdiction_wayfair_economic_sales_tax_nexus_monitor",
                "browser_cfo_studio_v3_1_interactive_workbench",
                "typescript_sdk_v3_1_subscriptions_and_nexus_parity",
            ],
            "v3_2_capabilities": [
                "multi_processor_payout_reconciliation_and_clearing_journal",
                "visa_vamp_mastercard_ecp_chargeback_and_return_fraud_shield",
                "browser_ad_poas_stop_loss_reallocator_studio_v3_2",
                "typescript_sdk_v3_2_payouts_and_chargebacks_parity",
            ],
            "v3_3_capabilities": [
                "gaap_three_statement_financial_package_and_4_way_exact_cent_tie_out",
                "multi_warehouse_inventory_rebalancer_and_statistical_safety_stock",
                "accountant_pwa_v3_3_gaap_three_statement_lender_pack_studio",
                "typescript_sdk_v3_3_statements_and_rebalance_parity",
            ],
            "v3_4_capabilities": [
                "b2b_wholesale_ar_aging_dso_cecl_and_credit_shield",
                "promo_coupon_and_discount_stacking_margin_erosion_auditor",
                "oss_contributor_architecture_and_security_governance_v3_4",
                "typescript_sdk_v3_4_ar_aging_and_promo_audit_parity",
            ],
            "v3_5_capabilities": [
                "fpa_operating_budget_vs_actuals_price_volume_and_fy_reforecast",
                "supplier_otif_scorecard_and_unit_cost_creep_auditor",
                "accountant_pwa_v3_5_us_51_state_economic_nexus_studio",
                "mcp_50_tools_milestone_and_typescript_sdk_v3_5_parity",
            ],
            "v3_6_capabilities": [
                "employer_payroll_burden_tiered_commissions_ler_and_accrual_journal",
                "parcel_shipping_carrier_dim_weight_and_gsr_refund_auditor",
                "accountant_pwa_v3_6_verifiable_close_protocol_proof_studio",
                "mcp_52_tools_and_typescript_sdk_v3_6_parity",
            ],
            "v3_7_capabilities": [
                "startup_cap_table_post_money_safe_option_pool_shuffle_and_exit_waterfall",
                "multi_entity_asc830_fx_intercompany_consolidation_and_eliminations",
                "accountant_pwa_v3_7_live_cap_table_safe_and_exit_waterfall_studio",
                "mcp_54_tools_and_typescript_sdk_v3_7_parity",
            ],
            "v3_8_capabilities": [
                "debt_schedule_bank_covenant_compliance_and_sofr_rate_shock_stress",
                "asc606_multi_element_revenue_recognition_and_deferred_revenue_waterfall",
                "accountant_pwa_v3_8_live_debt_covenant_and_sofr_rate_shock_studio",
                "mcp_56_tools_and_typescript_sdk_v3_8_parity",
            ],
            "v3_9_capabilities": [
                "corporate_treasury_fdic_sweep_and_us_tbill_yield_ladder_optimizer",
                "asc330_perpetual_inventory_costing_fifo_lifo_wac_and_lcnrv_auditor",
                "accountant_pwa_v3_9_live_treasury_fdic_sweep_and_tbill_ladder_studio",
                "mcp_58_tools_and_typescript_sdk_v3_9_parity",
            ],
            "v4_0_capabilities": [
                "asc740_corporate_tax_provision_irc41_rd_credit_and_irc6655_safe_harbor",
                "eight_engine_board_pack_orchestrator_and_merkle_of_merkles_governance",
                "accountant_pwa_v4_0_live_board_pack_and_merkle_of_merkles_studio",
                "mcp_60_tools_milestone_and_typescript_sdk_v4_0_parity",
            ],
            "v4_1_capabilities": [
                "asc842_ifrs16_lease_accounting_rou_amortization_and_maturity_tieout",
                "five_year_capm_wacc_dcf_sensitivity_matrix_and_comps_football_field",
                "accountant_pwa_v4_1_live_dcf_wacc_and_comps_valuation_studio",
                "mcp_62_tools_5000_proofs_milestone_and_typescript_sdk_v4_1_parity",
            ],
            "mcp": {
                "server": "src/omni_one/mcp_server.py",
                "version": str(_mcp.SERVER_INFO["version"]),
                "tools": len(_mcp.TOOLS),
                "resources": len(_mcp.RESOURCES) + len(_mcp.RESOURCE_TEMPLATES),
                "prompts": len(_mcp.PROMPTS),
                "protocol": _mcp.MCP_PROTOCOL_VERSION,
            },
            "free": True,
        }


__all__ = [
    "COUNTERS",
    "DOMAIN_CLOSES",
    "OPENAPI_TAGS",
    "bump",
    "mount_meta_routes",
    "prometheus_text",
    "render_metrics",
]
