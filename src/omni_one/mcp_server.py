"""
Omni-One MCP server v4.1 — backward-compatible facade over `omni_one.mcp` (62 Tools · 5,000+ Proofs).

Exposes Seller OS, FASB ASC 842 / IFRS 16 Lease Accounting & Footnote Disclosure Engine
(exact 0c present-value lease liability & ROU asset amortization, free-rent abatement
accretion & annual escalations with Hamilton straight-line operating lease cost conservation,
ASC 842-20-50-6 maturity footnote PV tie-out, Short-Term <=12m / Long-Term >12m split,
balanced CPA ASC 842 journal & RFC-6962 lease842_merkle_root), 5-Year CAPM/WACC Discounted
Cash Flow (DCF) & Comparable Company Valuation Engine (CAPM Ke/WACC derivation, exact 0c
5-year UFCF waterfall, dual Gordon Growth & Exit EBITDA Multiple EV, exact EV-to-Equity
bridge, Rule-of-40 diagnostics, strictly monotonic 5x5 WACC x Terminal Growth sensitivity
matrix, 5-method Valuation Football Field & RFC-6962 valuation_merkle_root), ASC 740 Corporate
Tax Provision, Schedule M-1, IRC §41 R&D Tax Credit & IRC §6655 Quarterly Safe-Harbor Planner
(exact 0c Schedule M-1 bridge, IRC §164 state deductibility, exact 0c current+deferred
provision conservation, ASC 740-10-50-12 ETR reconciliation, 14%/6% ASC R&D credit & $500k
QSB payroll-offset cap, Hamilton quarterly installments, balanced CPA ASC 740 journal &
RFC-6962 taxprov_merkle_root), 8-Engine Executive Board Pack & Merkle-of-Merkles Governance
Orchestrator (live composition of 8 corporate-finance engines, transparent 100-pt governance
rubric & letter grade, ranked board resolutions with verbatim citations, depth-3 RFC-6962
Merkle-of-Merkles chain with O(log 8) inclusion proofs, zero-CDN strict-CSP printable HTML
packet & board_pack_merkle_root), Corporate Treasury FDIC Sweep & US T-Bill Yield Ladder
Optimizer (0c sweep & transfer conservation, $250k per-charter FDIC compliance, T+0 operating
liquidity floor, 31 U.S.C. § 3124 state-tax-exempt US Treasury TEY, 31 CFR Part 356
Appendix B ACT/360 T-Bill pricing, balanced CPA treasury transfer journal & RFC-6962
treasury_merkle_root), ASC 330 Perpetual Inventory Costing (FIFO / LIFO / Weighted-Average)
& LCNRV Auditor (exact 0c GAFS & unit conservation across all 3 methods, exact LIFO Reserve
duality & tax shield, ASC 330-10-35 LCNRV write-downs, balanced CPA inventory journal &
RFC-6962 invcost_merkle_root), Debt Schedule, Credit-Facility Amortization, Bank Covenant
Compliance & SOFR Rate-Shock Stress Engine (penny-exact 0c final-payment amortization across Term
Loan, Revolver, RBF & Equipment Lease, hidden RBF effective APR/EAR exposure, 5-covenant
monitoring with dollar EBITDA cushion, +0/+100/+200/+300 bps SOFR stress ladder, balanced
CPA debt-service journal & RFC-6962 debt_merkle_root), ASC 606 Deferred Revenue Waterfall
& Multi-Element Contract Recognition Engine (Step 4 Hamilton Largest-Remainder SSP
allocation, exact 0c ratable/point-in-time/milestone/gift-card breakage schedules,
Beg + Bill - CM - Rec == End rollforward conservation, Short-Term/Long-Term liability
split, balanced CPA ASC 606 journal & RFC-6962 revrec_merkle_root), Startup Cap Table,
Post-Money SAFE / Convertible Note Dilution & Rational Exit Waterfall Engine (coupled
exact-Fraction SAFE/note conversion & pre-closing option-pool shuffle, exact integer share
conservation, Hamilton 10000 bps ownership conservation, iterative Nash 0c exit waterfalls
& RFC-6962 cap_table_merkle_root), Multi-Entity Intercompany Elimination & ASC 830 FX
Consolidation Engine (avg/closing/historical multi-rate FX translation + exact CTA plug,
balanced ASC 810 double-entry eliminations including unrealized inventory profit on both
IS & BS, reciprocal mismatch 1190 suspense isolation, 5-way 0c line conservation &
RFC-6962 consolidation_merkle_root), Employer Payroll Burden, Tiered Marginal Commissions
& Labor Efficiency Ratio Engine (exact wage-capped FICA SS/FUTA employer taxes, zero-cliff
marginal brackets, refund clawback netting, LER & balanced double-entry accrual journal
with 0c conservation), Parcel Carrier Invoice, Dimensional-Weight (DIM) & Guaranteed
Service Refund (GSR) Auditor (exact ROUND_CEILING DIM math, non-double-counted recovery
bounds, 0c conservation & ready-to-file UPS/FedEx/USPS/DHL claim tickets), FP&A Operating
Budget-vs-Actuals, Price/Volume Variance & Full-Year Reforecast Engine (exact 3-way 0c
conservation across line-item variance, SKU price/volume decomposition & FY reforecast
bridge), Supplier Performance Scorecard (OTIF, Fill Rate, Defects) & Unit Cost-Creep
Auditor (100-pt weighted scorecard, exact 0c cost-creep/defect conservation & prioritized
procurement queue), B2B Wholesale AR Aging, DSO & ASC 326 CECL Credit Shield (exact
integer-cent bucket & account conservation, automated credit holds & prioritized
collections queue), Promo, Coupon & Discount-Stacking Margin-Erosion Auditor (exact
rational Hamilton Largest-Remainder multi-code apportionment, leaked VIP/staff code
detection & negative-margin bleed recovery), GAAP-Style 3-Statement Financial Package
Engine (exact integer-cent Income Statement, ASC 230 Indirect Cash Flow Statement,
Comparative Balance Sheet, 4-way 0c tie-out proof, lender ratios & zero-CDN strict-CSP
HTML lender pack), Multi-Warehouse Inventory Rebalancer & Statistical Safety-Stock
Engine (exact Decimal.sqrt safety stock, strict per-SKU unit conservation & ROI-gated
transfers), Multi-Processor Payout & Bank-Settlement Reconciliation Engine (exact
integer-cent penny conservation, balanced CPA clearing-account journal & prioritized
exception queue), Visa VAMP / Mastercard ECP Chargeback & Privacy-Safe Return-Fraud
Defense Shield (salted SHA-256 zero-PII clustering, SKU defect radar & open
representment queue), Subscription & Recurring Revenue (exact integer-cent MRR/ARR
waterfall, NRR/GRR, Quick Ratio & prioritized dunning recovery), US 50-State (+ DC)
Economic Sales-Tax Nexus Monitor (South Dakota v. Wayfair shield with 51-jurisdiction
registry & back-tax exposure), Unified Autonomous CFO Decision Brief Orchestrator
(10-engine RFC-6962 Merkle-sealed executive plan), Multi-Channel Ad-Spend POAS &
Stop-Loss Hamilton Budget Reallocator, Landed-Cost & Tariff Margin Shield (Hamilton
largest-remainder exact-cent shipment apportionment), Dead-Stock Carrying-Cost &
Liquidation Markdown Planner, IRS 1099-K <-> Schedule C Tax-Season Reconciliation &
1040-ES Engine, Unit-Economics SKU Pricing & Bundle Optimizer, Working-Capital Cash
Runway & Supplier Payment-Terms Planner, Privacy-Safe Customer Cohort Retention &
RFM/LTV Engine, Marketplace Fee Schedule Auditor & Dispute Generator, Multi-Shop
Multi-Currency Portfolio Consolidation (RFC-6962 Merkle roll-up), Margin Sentinel
Longitudinal Drift Early Warning, Webhook & Digest Notification Payloads
(Slack/Discord/Teams/Email), Self-Verifying CPA & SBA-Lender Audit Packets,
Multi-Currency FX Normalization, VCP Selective-Disclosure Proofs, Tax & Cash Reserve
Vault, Double-Entry General Ledger & CPA Exports, Cryptographic Close Diff, Morning
Brief HTML Digest, Action Checklist, What-If Simulator, Longitudinal Memory, and all
12 Closes to Claude Desktop / Claude Code / Cursor / Windsurf.

Protocol support (stdio, zero extra dependencies):
  1. Standard MCP JSON-RPC 2.0 (protocolVersion 2024-11-05 default; 2025-03-26 negotiated):
       - initialize
       - notifications/initialized
       - ping
       - tools/list               (62 tools, full JSON Schema per tool)
       - tools/call               (standard content:[{type:"text",text:...}] + structuredContent)
       - resources/list           (39 concrete omni:// resources)
       - resources/templates/list (2 parameterized omni:// URI templates)
       - resources/read           (JSON + Markdown payloads, -32002 on unknown URI)
       - prompts/list             (4 grounded seller prompts)
       - prompts/get              (embeds Zero-LLM-Arithmetic Grounding Rule, -32602 on unknown)
  2. Legacy Omni-One line protocol (100% backward compatible):
       {"id":1,"tool":"seller_close","args":{"demo":true}}
       -> {"id":1,"ok":true,"result":{...}}

Quick setup:
  omni-one mcp install --client claude
  omni-one mcp inspect
"""
from __future__ import annotations

import sys

from omni_one.mcp.common import (
    _URI_CLAIM_RE,
    _URI_HISTORY_RE,
    _VCP_SPEC_FALLBACK,
    MCP_PROTOCOL_VERSION,
    SERVER_INFO,
    SUPPORTED_PROTOCOL_VERSIONS,
    ZERO_LLM_ARITHMETIC_RULE,
    _build_demo_close_and_proof,
    _load_close_from_path,
    _load_or_build_close_and_proof,
    _resolve_safe_out_dir,
    _resolve_safe_out_path,
    _resolve_safe_verify_target,
    _strip_binary_blobs,
    _trim,
)
from omni_one.mcp.prompts import (
    MCP_PROMPTS,
    PROMPTS,
    get_mcp_prompt,
    list_mcp_prompts,
)
from omni_one.mcp.protocol import handle_message, serve_stdio
from omni_one.mcp.resources import (
    MCP_RESOURCE_TEMPLATES,
    MCP_RESOURCES,
    RESOURCE_TEMPLATES,
    RESOURCES,
    list_mcp_resource_templates,
    list_mcp_resources,
    read_mcp_resource,
)
from omni_one.mcp.tools import (
    TOOL_SCHEMAS,
    TOOLS,
    list_mcp_tools,
    tool_accounting_ledger,
    tool_action_checklist,
    tool_ad_roas,
    tool_ar_aging,
    tool_audit_packet,
    tool_auto,
    tool_board_pack,
    tool_budget_variance,
    tool_cap_table,
    tool_cash_runway,
    tool_cashflow_close,
    tool_cfo_brief,
    tool_chargebacks,
    tool_close_history,
    tool_cohort_ltv,
    tool_dead_stock,
    tool_debt_covenants,
    tool_diff_closes,
    tool_fee_audit,
    tool_forecast_close,
    tool_fx_normalize,
    tool_intercompany,
    tool_inventory_costing,
    tool_landed_cost,
    tool_lease_accounting,
    tool_margin_sentinel,
    tool_micro_close,
    tool_morning_digest,
    tool_nexus,
    tool_notify_payload,
    tool_ops_close,
    tool_payouts,
    tool_payroll,
    tool_pipeline_analyze,
    tool_pipeline_close,
    tool_portfolio_consolidate,
    tool_pricing_optimizer,
    tool_promo_audit,
    tool_prove_claim,
    tool_rebalance,
    tool_reputation_close,
    tool_returns_close,
    tool_rev_rec,
    tool_revops_close,
    tool_rollup_close,
    tool_seller_briefing,
    tool_seller_close,
    tool_seller_operations,
    tool_seller_scenarios,
    tool_shipping_audit,
    tool_simulate_profit,
    tool_statements,
    tool_subscriptions,
    tool_suppliers,
    tool_tax_cash_reserve,
    tool_tax_provision,
    tool_tax_season,
    tool_treasury_sweep,
    tool_valuation,
    tool_verify_close,
    tool_vision_analyze,
    tool_vision_close,
)

__all__ = [
    "MCP_PROMPTS",
    "MCP_PROTOCOL_VERSION",
    "MCP_RESOURCES",
    "MCP_RESOURCE_TEMPLATES",
    "PROMPTS",
    "RESOURCES",
    "RESOURCE_TEMPLATES",
    "SERVER_INFO",
    "SUPPORTED_PROTOCOL_VERSIONS",
    "TOOLS",
    "TOOL_SCHEMAS",
    "ZERO_LLM_ARITHMETIC_RULE",
    "_URI_CLAIM_RE",
    "_URI_HISTORY_RE",
    "_VCP_SPEC_FALLBACK",
    "_build_demo_close_and_proof",
    "_load_close_from_path",
    "_load_or_build_close_and_proof",
    "_resolve_safe_out_dir",
    "_resolve_safe_out_path",
    "_resolve_safe_verify_target",
    "_strip_binary_blobs",
    "_trim",
    "get_mcp_prompt",
    "handle_message",
    "list_mcp_prompts",
    "list_mcp_resource_templates",
    "list_mcp_resources",
    "list_mcp_tools",
    "read_mcp_resource",
    "serve_stdio",
    "sys",
    "tool_accounting_ledger",
    "tool_action_checklist",
    "tool_ad_roas",
    "tool_ar_aging",
    "tool_audit_packet",
    "tool_auto",
    "tool_board_pack",
    "tool_budget_variance",
    "tool_cap_table",
    "tool_cash_runway",
    "tool_cashflow_close",
    "tool_cfo_brief",
    "tool_chargebacks",
    "tool_close_history",
    "tool_cohort_ltv",
    "tool_dead_stock",
    "tool_debt_covenants",
    "tool_diff_closes",
    "tool_fee_audit",
    "tool_forecast_close",
    "tool_fx_normalize",
    "tool_intercompany",
    "tool_inventory_costing",
    "tool_landed_cost",
    "tool_lease_accounting",
    "tool_margin_sentinel",
    "tool_micro_close",
    "tool_morning_digest",
    "tool_nexus",
    "tool_notify_payload",
    "tool_ops_close",
    "tool_payouts",
    "tool_payroll",
    "tool_pipeline_analyze",
    "tool_pipeline_close",
    "tool_portfolio_consolidate",
    "tool_pricing_optimizer",
    "tool_promo_audit",
    "tool_prove_claim",
    "tool_rebalance",
    "tool_reputation_close",
    "tool_returns_close",
    "tool_rev_rec",
    "tool_revops_close",
    "tool_rollup_close",
    "tool_seller_briefing",
    "tool_seller_close",
    "tool_seller_operations",
    "tool_seller_scenarios",
    "tool_shipping_audit",
    "tool_simulate_profit",
    "tool_statements",
    "tool_subscriptions",
    "tool_suppliers",
    "tool_tax_cash_reserve",
    "tool_tax_provision",
    "tool_tax_season",
    "tool_treasury_sweep",
    "tool_valuation",
    "tool_verify_close",
    "tool_vision_analyze",
    "tool_vision_close",
]


if __name__ == "__main__":
    serve_stdio()
