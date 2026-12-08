"""MCP resource definitions and reader for Omni-One v4.1 (39 concrete resources + 2 URI templates)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib.parse import unquote

from omni_one.mcp.common import (
    _URI_CLAIM_RE,
    _URI_HISTORY_RE,
    _VCP_SPEC_FALLBACK,
    _build_demo_close_and_proof,
)

MCP_RESOURCES: list[dict[str, str]] = [
    {
        "uri": "omni://shop/latest",
        "name": "Latest Daily Close",
        "description": "Latest persisted Daily Close summary for the default shop (or deterministic demo fallback).",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/checklist",
        "name": "Shop Action Checklist",
        "description": "Persistent Done-List of customer replies, urgent reorders, money leaks, and tax transfers.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/tax-reserve",
        "name": "Tax & Cash Reserve Vault",
        "description": "Deterministic sales/income tax escrow, urgent restock reserve, and Safe-to-Spend cash.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/ledger",
        "name": "Double-Entry General Ledger Journal",
        "description": "Balanced double-entry general ledger journal (penny-exact Decimal math + Tax Reserve Vault) for the default shop.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/audit-manifest",
        "name": "Audit Packet Manifest",
        "description": "Deterministic CPA & SBA-lender Audit Packet manifest with RFC-6962 packet_merkle_root, per-file SHA-256 digests, VCP anchors, and balanced double-entry ledger summary.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/sentinel",
        "name": "Margin Sentinel Early Warning",
        "description": "Longitudinal MAD/IQR/OLS margin-drift early-warning analysis with 30-day dollar drag estimates and VCP chain audit.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/fee-audit",
        "name": "Marketplace Fee Schedule Audit",
        "description": "8-platform deterministic fee overcharge audit with recoverable 30d/annual leakage and copy-paste dispute tickets.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://portfolio/consolidated",
        "name": "Consolidated Multi-Shop Portfolio",
        "description": "Multi-currency cross-border portfolio consolidation with RFC-6962 portfolio_merkle_root, shop rankings, and balanced consolidated ledger.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/runway",
        "name": "Working-Capital Cash Runway",
        "description": "30-day integer-cent cash-flow runway simulation with payout lag, supplier payment-terms what-if lift (NET0/SPLIT_50_50/NET15/NET30), trough balance, and max safe owner draw.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/cohorts",
        "name": "Privacy-Safe Customer Cohorts & LTV",
        "description": "Zero-PII SHA-256 pseudonymized monthly retention cohorts, LTV:CAC, 6 RFM segments, and cited win-back priority queue.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/tax-season",
        "name": "IRS 1099-K & Schedule C Reconciliation",
        "description": "Exact integer-cent 1099-K Box 1a to IRS Schedule C Line 1-31 reconciliation, CP2000 variance audit, and 4-quarter Form 1040-ES vouchers.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/pricing",
        "name": "SKU Pricing & Bundle Elasticity Plan",
        "description": "Unit-economics break-even floors, elasticity-optimal charm prices, and shipping-amortized 2-pack/3-pack bundle profit lifts.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/landed-cost",
        "name": "Landed-Cost & Tariff Margin Shield",
        "description": "Hamilton largest-remainder exact-cent shipment cost allocation, margin illusion bps, +10%/+25%/+50% tariff stress tests, and CloseMemory cost_catalog_patch.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/dead-stock",
        "name": "Dead-Stock & Liquidation Markdown Plan",
        "description": "Days-of-supply & GMROI inventory audit, trapped working capital & carrying bleed, and 5-tier cash-positive liquidation markdown ladder.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/ad-roas",
        "name": "Ad-Spend POAS & Stop-Loss Reallocation",
        "description": "Contribution-margin Break-Even ROAS, Profit on Ad Spend (POAS), 4-tier stop-loss verdicts, and zero-sum Hamilton budget reallocation.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/cfo-brief",
        "name": "Autonomous CFO Executive Brief",
        "description": "10-engine orchestrated CFO Executive Action Plan sealed with RFC-6962 cfo_brief_merkle_root, 5-pillar health score, and exact 30-day dollar impact conservation.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/subscriptions",
        "name": "Subscription & Recurring Revenue Ledger",
        "description": "Exact integer-cent MRR/ARR waterfall conservation, NRR/GRR, Quick Ratio, implied LTV, plan breakdown, and prioritized failed-payment dunning recovery queue.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/nexus",
        "name": "US 50-State Economic Sales-Tax Nexus Monitor",
        "description": "51-jurisdiction (50 states + DC) South Dakota v. Wayfair economic sales-tax nexus audit with exact cross-state sales conservation, back-tax exposure, and registration queue.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/payouts",
        "name": "Multi-Processor Payout Reconciliation",
        "description": "Exact integer-cent multi-processor settlement and bank-deposit reconciliation (Shopify Payments, Stripe, Amazon Seller, PayPal) with 0c penny conservation, balanced CPA clearing-account journal, and prioritized exception queue.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/chargebacks",
        "name": "Chargeback VAMP/ECP & Return-Fraud Shield",
        "description": "Visa VAMP (65/90/180 bps) and Mastercard ECP (100/180 bps) chargeback compliance audit with salted SHA-256 zero-PII customer risk clustering (pii_redacted: true), high-defect SKU radar, and open representment queue.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/statements",
        "name": "GAAP 3-Statement Financial Package",
        "description": "Deterministic exact-cent GAAP 3-statement financial package (Income Statement, ASC 230 Indirect Cash Flow Statement, Comparative Balance Sheet) with 4-way 0c tie-out proof and SBA lender underwriting ratios.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/rebalance",
        "name": "Multi-Warehouse Inventory Rebalance Plan",
        "description": "Deterministic 4-warehouse x 4-SKU statistical safety-stock and positive-ROI inter-warehouse rebalancing plan with exact per-SKU unit and integer-cent financial conservation.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/ar-aging",
        "name": "B2B Wholesale AR Aging & CECL Credit Shield",
        "description": "Deterministic 6-account, 10-invoice B2B wholesale AR aging, DSO, ASC 326 CECL bad-debt allowance, automated credit-hold shield, and prioritized collections queue with 0c conservation.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/promo-audit",
        "name": "Promo, Coupon & Discount-Stacking Margin Audit",
        "description": "Deterministic 19-order Q4 DTC promo and discount-stacking margin-erosion audit with exact rational Hamilton Largest-Remainder apportionment, leaked VIP code detection, and 0c conservation.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/budget-variance",
        "name": "FP&A Operating Budget-vs-Actuals & Price/Volume Variance",
        "description": "Deterministic FY 2026 YTD Q3 operating budget-vs-actuals, 4-SKU price/volume variance decomposition, full-year reforecast bridge, and ranked CFO variance drivers with 3-way 0c conservation.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/suppliers",
        "name": "Supplier OTIF Scorecard & Unit Cost-Creep Audit",
        "description": "Deterministic 14-PO, 4-supplier 100-point weighted OTIF/fill-rate/quality/cost-discipline scorecard, unit cost-creep exposure, and prioritized procurement remediation queue with 0c conservation.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/payroll",
        "name": "Employer Payroll Burden, Tiered Commissions & LER Audit",
        "description": "Deterministic 6-employee monthly payroll burden audit with exact wage-capped employer taxes (FICA SS $168.6k / FUTA $7k), zero-cliff marginal sales commissions, refund clawback savings, LER, and balanced double-entry accrual journal with 0c conservation.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/shipping-audit",
        "name": "Parcel Shipping Carrier DIM-Weight & GSR Refund Audit",
        "description": "Deterministic 16-shipment, 4-carrier (UPS/FedEx/USPS/DHL) parcel invoice audit uncovering GSR late deliveries, duplicate charges, erroneous accessorial surcharges, ROUND_CEILING DIM-weight traps, and rate-shopping overpays with 0c conservation.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/cap-table",
        "name": "Cap Table, SAFE/Note Dilution & Exit Waterfall",
        "description": "Deterministic Series A cap table simulation with 2 YC Post-Money SAFEs, Bridge Convertible Note, pre-closing option-pool shuffle, exact integer share conservation, Hamilton 10000 bps ownership conservation, iterative Nash 0c exit waterfalls, and RFC-6962 cap_table_merkle_root.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/intercompany",
        "name": "Multi-Entity Intercompany & ASC 830 FX Consolidation",
        "description": "Deterministic 3-entity holding group consolidation (US OpCo USD, UK SubCo GBP, IP HoldCo USD) under ASC 830 multi-rate FX translation + exact CTA plug, balanced ASC 810 double-entry eliminations including unrealized inventory profit on both IS & BS, reciprocal mismatch 1190 suspense isolation, 5-way 0c conservation, and RFC-6962 consolidation_merkle_root.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/debt-covenants",
        "name": "Debt Schedule, Credit Facilities & Bank Covenants",
        "description": "Deterministic 4-facility corporate debt schedule (SBA 7(a) Term Loan, SOFR Revolver, Shopify Capital RBF exposing hidden effective APR/EAR, ASC 842 Equipment Lease) with penny-exact 0c amortization payoff, 5 bank credit-agreement covenants (DSCR, FCCR, Leverage, Min Liquidity, Current Ratio) + EBITDA cushion, +0/+100/+200/+300 bps SOFR stress ladder, balanced monthly CPA debt-service journal, and RFC-6962 debt_merkle_root.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/rev-rec",
        "name": "ASC 606 Deferred Revenue Waterfall & Contract Recognition",
        "description": "Deterministic 4-contract ASC 606 deferred revenue waterfall with Step 4 Hamilton Largest-Remainder SSP allocation, exact 0c POINT_IN_TIME / MILESTONE / RATABLE_MONTHLY / GIFT_CARD_BREAKAGE schedules, 25-month Beg + Bill - CM - Rec == End rollforward conservation, Short-Term (<=12m) vs Long-Term (>12m) balance sheet liability split, balanced CPA ASC 606 journal, and RFC-6962 revrec_merkle_root.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/treasury-sweep",
        "name": "Corporate Treasury FDIC Sweep & US T-Bill Yield Ladder",
        "description": "Deterministic multi-bank corporate cash & FDIC $250k per-charter sweep optimizer with exact 0c cash & transfer conservation, T+0 operating liquidity floor, 31 U.S.C. § 3124 state-tax-exempt US Treasury TEY, 31 CFR Part 356 Appendix B ACT/360 T-Bill ladder pricing, balanced CPA treasury transfer journal, and RFC-6962 treasury_merkle_root.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/inventory-costing",
        "name": "ASC 330 Perpetual Inventory Costing (FIFO / LIFO / WAC) & LCNRV Audit",
        "description": "Deterministic 3-SKU ASC 330 perpetual inventory valuation comparing FIFO, LIFO, and Moving Weighted-Average Cost simultaneously with exact 0c GAFS & unit conservation, exact LIFO Reserve duality & tax shield, ASC 330-10-35 LCNRV write-down conservation, balanced CPA inventory journal, and RFC-6962 invcost_merkle_root.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/tax-provision",
        "name": "ASC 740 Corporate Tax Provision, IRC §41 R&D Credit & IRC §6655 Safe Harbor",
        "description": "Deterministic C-Corp ASC 740 income tax provision with exact 0c Schedule M-1 book-to-tax bridge, IRC §164 state deductibility (26.135% combined statutory rate), DTA/DTL & valuation allowance, ASC 740-10-50-12 ETR reconciliation, IRC §41 14%/6% ASC R&D credit & $500k QSB payroll-offset cap, IRC §6655 Hamilton quarterly installments, balanced CPA ASC 740 journal, and RFC-6962 taxprov_merkle_root.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/board-pack",
        "name": "8-Engine Executive Board Pack & Merkle-of-Merkles Governance Packet",
        "description": "Deterministic live orchestration of 8 corporate-finance engines (GAAP 3-Statements, Subscriptions, Cash Runway, Cap Table, Debt Covenants, Treasury FDIC Sweep, ASC 606 RevRec, Multi-Entity Intercompany Consolidation) with transparent 100-point Board Readiness rubric & grade, ranked dollar-quantified board resolutions, depth-3 RFC-6962 Merkle-of-Merkles provenance chain with O(log 8) proofs, and zero-CDN strict-CSP printable HTML packet.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/lease-accounting",
        "name": "ASC 842 / IFRS 16 Lease Accounting & ROU Balance-Sheet Footnote",
        "description": "Deterministic 3-lease ASC 842 / IFRS 16 portfolio (Operating & Finance leases with free-rent abatement accretion and 3% annual escalations) with 6-way exact 0c conservation proofs (liability zero-payoff, ROU zero-amortization, Hamilton straight-line operating cost, ASC 842-20-50-6 maturity footnote PV tie-out, Short-Term <=12m / Long-Term >12m split, balanced CPA ASC 842 journal) and RFC-6962 lease842_merkle_root.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://shop/valuation",
        "name": "5-Year CAPM/WACC DCF, 5x5 Sensitivity & Comps Valuation Football Field",
        "description": "Deterministic institutional M&A and fundraising valuation engine with transparent CAPM Cost of Equity & WACC, exact 0c 5-year UFCF waterfall, dual Gordon Growth & Exit EBITDA Multiple EV, exact EV-to-Equity bridge & implied share price, Rule-of-40 diagnostics, strictly monotonic 5x5 WACC x Terminal Growth sensitivity grid, 5-method Valuation Football Field, and RFC-6962 valuation_merkle_root.",
        "mimeType": "application/json",
    },
    {
        "uri": "omni://vcp/spec",
        "name": "Verifiable Close Protocol (VCP v1) Spec",
        "description": "RFC-8785 JCS + RFC-6962 SHA-256 Merkle specification for proof-carrying financial closes.",
        "mimeType": "text/markdown",
    },
]

MCP_RESOURCE_TEMPLATES: list[dict[str, str]] = [
    {
        "uriTemplate": "omni://shop/{shop}/history",
        "name": "Shop Longitudinal Close History",
        "description": "Longitudinal close journal, margin trend, zero-risk streak, and persistent supplier cost catalog for {shop}.",
        "mimeType": "application/json",
    },
    {
        "uriTemplate": "omni://shop/{shop}/claim/{claim_id}",
        "name": "Selective-Disclosure Claim Proof",
        "description": "Zero-PII VCP Merkle inclusion proof for {claim_id} from {shop}'s latest close (or demo fallback).",
        "mimeType": "application/json",
    },
]

# Backward-compatible aliases
RESOURCES = MCP_RESOURCES
RESOURCE_TEMPLATES = MCP_RESOURCE_TEMPLATES


def list_mcp_resources() -> list[dict[str, str]]:
    """Return concrete MCP resources/list descriptors."""
    return [dict(r) for r in MCP_RESOURCES]


def list_mcp_resource_templates() -> list[dict[str, str]]:
    """Return parameterized MCP resources/templates/list descriptors."""
    return [dict(t) for t in MCP_RESOURCE_TEMPLATES]


def read_mcp_resource(uri: str) -> dict[str, Any]:
    """Read a concrete or templated omni:// MCP resource. Raises KeyError if unknown."""
    from omni_one.core.proof import build_close_proof
    from omni_one.infra.store import LocalStore
    from omni_one.packs.action_checklist import ActionChecklist
    from omni_one.packs.close_memory import CloseMemory
    from omni_one.packs.proof_card import build_selective_disclosure
    from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

    clean_uri = (uri or "").strip()

    if clean_uri == "omni://shop/latest":
        latest = LocalStore().load_latest_close("our shop")
        if latest and isinstance(latest.get("close"), dict):
            c = latest["close"]
            payload: dict[str, Any] = {
                "source": "local_store",
                "shop": c.get("shop", "our shop"),
                "date": c.get("date", ""),
                "headline": c.get("headline", ""),
                "kpis": c.get("kpis", {}),
                "health_score": c.get("health_score", {}),
                "do_today": c.get("do_today", []),
                "proof": c.get("proof", {}),
            }
        else:
            c, _ = _build_demo_close_and_proof(seed=42, shop="our shop")
            payload = {
                "source": "demo_fallback",
                "shop": c.get("shop", "our shop"),
                "date": c.get("date", ""),
                "headline": c.get("headline", ""),
                "kpis": c.get("kpis", {}),
                "health_score": c.get("health_score", {}),
                "do_today": c.get("do_today", []),
                "proof": c.get("proof", {}),
            }
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(payload, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/checklist":
        payload = ActionChecklist().list_items("our shop")
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(payload, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/tax-reserve":
        latest = LocalStore().load_latest_close("our shop")
        if latest and isinstance(latest.get("close"), dict):
            c = latest["close"]
            source = "local_store"
        else:
            c, _ = _build_demo_close_and_proof(seed=42, shop="our shop")
            source = "demo_fallback"
        tax = compute_tax_cash_reserve(c)
        tax["source"] = source
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(tax, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/ledger":
        from omni_one.packs.accounting_ledger import build_double_entry_journal

        latest = LocalStore().load_latest_close("our shop")
        if latest and isinstance(latest.get("close"), dict):
            c = latest["close"]
            source = "local_store"
        else:
            c, _ = _build_demo_close_and_proof(seed=42, shop="our shop")
            source = "demo_fallback"
        tax = compute_tax_cash_reserve(c)
        journal = build_double_entry_journal(c, tax_reserve=tax)
        journal["source"] = source
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(journal, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/audit-manifest":
        from omni_one.packs.audit_packet import build_audit_packet

        latest = LocalStore().load_latest_close("our shop")
        if (
            latest
            and isinstance(latest.get("close"), dict)
            and isinstance(latest.get("proof"), dict)
            and latest["proof"].get("claims")
        ):
            c = latest["close"]
            fp = latest["proof"]
            source = "local_store"
        else:
            c, fp = _build_demo_close_and_proof(seed=42, shop="our shop")
            source = "demo_fallback"
        pkt = build_audit_packet(c, fp)
        audit_payload: dict[str, Any] = {
            "source": source,
            "packet_version": pkt["packet_version"],
            "shop": pkt["shop"],
            "date": pkt["date"],
            "packet_merkle_root": pkt["packet_merkle_root"],
            "file_count": pkt["file_count"],
            "vcp": pkt["vcp"],
            "disclosure_claim_id": pkt["disclosure_claim_id"],
            "ledger_summary": pkt["ledger_summary"],
            "files": pkt["files"],
            "manifest_sha256": pkt["manifest_sha256"],
            "manifest": pkt["manifest"],
        }
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(audit_payload, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/sentinel":
        from omni_one.packs.margin_sentinel import (
            analyze_margin_sentinel,
            make_demo_sentinel_series,
        )

        report = analyze_margin_sentinel(
            make_demo_sentinel_series(seed=42, days=14, inject_drift=True),
            shop="demo",
        )
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/fee-audit":
        from omni_one.packs.fee_auditor import (
            audit_marketplace_fees,
            make_demo_fee_audit_events,
        )

        fee_report = audit_marketplace_fees(
            make_demo_fee_audit_events(seed=42, shop="demo"),
            shop="demo",
        )
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(fee_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://portfolio/consolidated":
        from omni_one.packs.portfolio_consolidator import (
            consolidate_portfolio,
            make_demo_portfolio,
            verify_portfolio_rollup,
        )

        portfolio_report = consolidate_portfolio(
            make_demo_portfolio(seed=42),
            base_currency="USD",
            include_ledger=True,
            portfolio_name="Demo Cross-Border Portfolio",
        )
        portfolio_payload: dict[str, Any] = dict(portfolio_report)
        portfolio_payload["verification"] = verify_portfolio_rollup(portfolio_report)
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(portfolio_payload, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/runway":
        from omni_one.packs.cash_runway import (
            make_demo_runway_scenario,
            simulate_cash_runway,
        )

        scenario = make_demo_runway_scenario(seed=42, shop="demo")
        runway_report = simulate_cash_runway(**scenario)
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(runway_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/cohorts":
        from omni_one.packs.cohort_ltv import (
            analyze_customer_cohorts,
            make_demo_cohort_events,
        )

        cohort_report = analyze_customer_cohorts(
            make_demo_cohort_events(seed=42, shop="demo"),
            shop="demo",
        )
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(cohort_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/tax-season":
        from omni_one.packs.tax_season import (
            make_demo_tax_season_inputs,
            reconcile_1099k_schedule_c,
        )

        demo_inputs = make_demo_tax_season_inputs(seed=42, shop="demo")
        tax_season_report = reconcile_1099k_schedule_c(**demo_inputs)
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(tax_season_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/pricing":
        from omni_one.packs.pricing_optimizer import optimize_sku_pricing

        latest = LocalStore().load_latest_close("our shop")
        if latest and isinstance(latest.get("close"), dict):
            c = latest["close"]
            source = "local_store"
        else:
            c, _ = _build_demo_close_and_proof(seed=42, shop="our shop")
            source = "demo_fallback"
        pricing_report = optimize_sku_pricing(c)
        pricing_report["source"] = source
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(pricing_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/landed-cost":
        from omni_one.packs.landed_cost import (
            compute_landed_costs,
            make_demo_landed_shipment,
        )

        demo_shipment = make_demo_landed_shipment(seed=42, shop="demo")
        landed_report = compute_landed_costs(**demo_shipment)
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(landed_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/dead-stock":
        from omni_one.packs.dead_stock import (
            analyze_dead_stock,
            make_demo_dead_stock_items,
        )

        dead_stock_report = analyze_dead_stock(
            make_demo_dead_stock_items(seed=42, shop="demo"),
            shop="demo",
        )
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(dead_stock_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/ad-roas":
        from omni_one.packs.ad_roas import (
            analyze_ad_roas,
            make_demo_ad_campaigns,
        )

        ad_roas_report = analyze_ad_roas(
            make_demo_ad_campaigns(seed=42, shop="demo"),
            shop="demo",
        )
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(ad_roas_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/cfo-brief":
        from omni_one.packs.cfo_orchestrator import (
            build_cfo_brief,
            verify_cfo_brief,
        )

        cfo_brief = build_cfo_brief(demo=True, seed=42, shop="demo")
        cfo_payload: dict[str, Any] = dict(cfo_brief)
        cfo_payload["verification"] = verify_cfo_brief(cfo_brief)
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(cfo_payload, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/subscriptions":
        from omni_one.packs.subscription_metrics import (
            analyze_subscriptions,
            make_demo_subscription_ledger,
        )

        subs_report = analyze_subscriptions(
            make_demo_subscription_ledger(seed=42, shop="demo"),
            shop="demo",
        )
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(subs_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/nexus":
        from omni_one.packs.nexus_monitor import (
            audit_economic_nexus,
            make_demo_nexus_orders,
        )

        nexus_report = audit_economic_nexus(
            make_demo_nexus_orders(seed=42, shop="demo"),
            shop="demo",
        )
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(nexus_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/payouts":
        from omni_one.packs.payout_reconciler import (
            make_demo_payout_dataset,
            reconcile_payouts,
        )

        payouts_report = reconcile_payouts(
            make_demo_payout_dataset(seed=42, shop="demo"),
            shop="demo",
        )
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(payouts_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/chargebacks":
        from omni_one.packs.chargeback_shield import (
            audit_chargeback_shield,
            make_demo_chargeback_events,
        )

        chargebacks_report = audit_chargeback_shield(
            make_demo_chargeback_events(seed=42, shop="demo"),
            shop="demo",
        )
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(chargebacks_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/statements":
        from omni_one.packs.financial_statements import (
            build_financial_statements,
            make_demo_financial_period,
        )

        statements_report = build_financial_statements(
            make_demo_financial_period(seed=42, shop="demo"),
            include_html=False,
            shop="demo",
        )
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(statements_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/rebalance":
        from omni_one.packs.warehouse_rebalancer import (
            make_demo_warehouse_network,
            plan_warehouse_rebalance,
        )

        rebalance_report = plan_warehouse_rebalance(
            make_demo_warehouse_network(seed=42, shop="demo"),
            shop="demo",
        )
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(rebalance_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/ar-aging":
        from omni_one.packs.ar_aging import (
            audit_ar_aging,
            make_demo_ar_ledger,
        )

        ar_report = audit_ar_aging(
            make_demo_ar_ledger(seed=42, shop="demo"),
            shop="demo",
        )
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(ar_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/promo-audit":
        from omni_one.packs.promo_auditor import (
            audit_promo_margins,
            make_demo_promo_orders,
        )

        promo_report = audit_promo_margins(
            make_demo_promo_orders(seed=42, shop="demo"),
            shop="demo",
        )
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(promo_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/budget-variance":
        from omni_one.packs.budget_variance import (
            analyze_budget_variance,
            make_demo_budget_plan,
        )

        budget_report = analyze_budget_variance(
            make_demo_budget_plan(seed=42, shop="demo"),
            shop="demo",
        )
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(budget_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/suppliers":
        from omni_one.packs.supplier_scorecard import (
            audit_supplier_scorecards,
            make_demo_supplier_pos,
        )

        suppliers_report = audit_supplier_scorecards(
            make_demo_supplier_pos(seed=42, shop="demo"),
            shop="demo",
        )
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(suppliers_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/payroll":
        from omni_one.packs.payroll_burden import (
            audit_payroll_burden,
            make_demo_payroll_roster,
        )

        payroll_report = audit_payroll_burden(
            make_demo_payroll_roster(seed=42, shop="demo"),
            shop="demo",
        )
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(payroll_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/shipping-audit":
        from omni_one.packs.shipping_auditor import (
            audit_shipping_invoices,
            make_demo_shipping_invoices,
        )

        shipping_report = audit_shipping_invoices(
            make_demo_shipping_invoices(seed=42, shop="demo"),
            shop="demo",
        )
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(shipping_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/cap-table":
        from omni_one.packs.cap_table import simulate_cap_table

        cap_table_report = simulate_cap_table(demo=True)
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(cap_table_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/intercompany":
        from omni_one.packs.intercompany_consolidation import consolidate_intercompany

        interco_report = consolidate_intercompany(demo=True)
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(interco_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/debt-covenants":
        from omni_one.packs.debt_covenants import audit_debt_covenants

        debt_report = audit_debt_covenants(demo=True)
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(debt_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/rev-rec":
        from omni_one.packs.rev_rec import run_rev_rec_waterfall

        rev_rec_report = run_rev_rec_waterfall(demo=True)
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(rev_rec_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/treasury-sweep":
        from omni_one.packs.treasury_sweep import optimize_treasury_sweep

        treasury_report = optimize_treasury_sweep(demo=True)
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(treasury_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/inventory-costing":
        from omni_one.packs.inventory_costing import audit_inventory_costing

        invcost_report = audit_inventory_costing(demo=True)
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(invcost_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/tax-provision":
        from omni_one.packs.tax_provision import compute_tax_provision

        taxprov_report = compute_tax_provision(demo=True)
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(taxprov_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/board-pack":
        from omni_one.packs.board_pack import generate_board_pack

        board_pack_report = generate_board_pack(demo=True, include_html=True)
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(board_pack_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/lease-accounting":
        from omni_one.packs.lease_accounting import audit_leases

        lease_report = audit_leases(demo=True)
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(lease_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://shop/valuation":
        from omni_one.packs.valuation_engine import run_valuation

        val_report = run_valuation(demo=True)
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(val_report, indent=2, default=str),
                }
            ]
        }

    if clean_uri == "omni://vcp/spec":
        parents = Path(__file__).resolve().parents
        spec_path = parents[3] / "docs" / "VERIFIABLE_CLOSE_PROTOCOL.md" if len(parents) > 3 else None
        text = (
            spec_path.read_text(encoding="utf-8")
            if spec_path is not None and spec_path.exists()
            else _VCP_SPEC_FALLBACK
        )
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "text/markdown",
                    "text": text,
                }
            ]
        }

    m_hist = _URI_HISTORY_RE.match(clean_uri)
    if m_hist:
        shop = unquote(m_hist.group(1))
        hist = CloseMemory().get_history(shop)
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(hist, indent=2, default=str),
                }
            ]
        }

    m_claim = _URI_CLAIM_RE.match(clean_uri)
    if m_claim:
        shop = unquote(m_claim.group(1))
        claim_id = unquote(m_claim.group(2))
        latest = LocalStore().load_latest_close(shop)
        source = "local_store"
        proof_obj: dict[str, Any] | None = None
        if latest:
            if isinstance(latest.get("proof"), dict) and latest["proof"].get("claims"):
                proof_obj = latest["proof"]
            elif isinstance(latest.get("close"), dict):
                proof_obj = build_close_proof(latest["close"])
        if proof_obj is None:
            _, proof_obj = _build_demo_close_and_proof(seed=42, shop=shop)
            source = "demo_fallback"
        disclosure = build_selective_disclosure(proof_obj, claim_id)
        disclosure["source"] = source
        return {
            "contents": [
                {
                    "uri": clean_uri,
                    "mimeType": "application/json",
                    "text": json.dumps(disclosure, indent=2, default=str),
                }
            ]
        }

    raise KeyError(f"Unknown resource URI: {clean_uri}")


__all__ = [
    "MCP_RESOURCES",
    "MCP_RESOURCE_TEMPLATES",
    "RESOURCES",
    "RESOURCE_TEMPLATES",
    "list_mcp_resource_templates",
    "list_mcp_resources",
    "read_mcp_resource",
]
