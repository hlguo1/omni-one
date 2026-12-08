#!/usr/bin/env python3
"""Omni-One deterministic performance benchmark suite (v4.1.0 — 44-Engine Platform Benchmarks).

Zero-external-dependency benchmark harness measuring real wall-clock latency
(median, p95, min) and throughput across 44 genuine Omni-One v2.0–v4.1 engines:

   1. ``cold_import_ms`` — subprocess cold ``import omni_one`` latency.
   2. ``omnichannel_ingest_rows_per_sec`` — synthetic Shopify + Etsy + Stripe
      CSV ingestion through ``packs/seller_os.py`` & ``packs/omnichannel.py``.
   3. ``daily_close_with_vcp_ms`` — full ``build_daily_close()`` + VCP v1
      cryptographic proof sealing.
   4. ``vcp_merkle_tree_500_claims_ms`` — RFC-8785 JCS canonicalization +
      RFC-6962 domain-separated Merkle tree construction over 500 claims.
   5. ``vcp_selective_disclosure_verify_per_sec`` — ``prove_claim`` +
      ``verify_merkle_proof`` roundtrips/sec over a 500-claim Merkle tree.
   6. ``morning_brief_html_ms`` — zero-CDN, inline-SVG ``morning_brief.html``
      rendering via ``packs/digest_html.py``.
   7. ``accounting_ledger`` — ``build_double_entry_journal()`` + QBO/Xero/
      Beancount export serialization (exact Decimal cents).
   8. ``close_diff`` — ``diff_closes()`` profit variance bridge + VCP hash-chain
      audit on demo pair.
   9. ``audit_packet_zip`` — ``build_audit_packet_zip_bytes()`` (13-file
      deterministic ZIP + RFC-6962 ``packet_merkle_root``) +
      ``verify_audit_packet()`` roundtrip.
  10. ``fx_normalize`` — ``normalize_close_currency()`` cross-border 4-currency
      (``gmv=EUR, fees=EUR, shipping=GBP, cogs=CNY -> USD``) + 5-point sensitivity.
  11. ``margin_sentinel`` — ``analyze_margin_sentinel()`` on 14-day series
      (Median/MAD/IQR/OLS + 6 detectors + VCP chain check).
  12. ``notify_formats`` — all 4 notification channels (``slack``, ``discord``,
      ``teams``, ``email``) payload generation.
  13. ``fee_auditor`` — ``audit_marketplace_fees()`` on demo multi-channel
      stream + dispute ticket generation.
  14. ``portfolio_consolidator`` — ``consolidate_portfolio()`` on 3-shop
      cross-border (``USD + EUR + GBP -> USD``) + RFC-6962
      ``portfolio_merkle_root`` + ``verify_portfolio_rollup()``.
  15. ``cash_runway`` — ``simulate_cash_runway()`` on demo 30-day
      working-capital squeeze scenario (4-term ``what_if_terms`` sweep +
      per-day exact-cent conservation verification).
  16. ``cohort_ltv`` — ``analyze_customer_cohorts()`` on 36-customer /
      75-order 4-month multi-channel demo history (SHA-256 pseudonymization +
      monthly retention + 6 RFM segments + win-back queue).
  17. ``tax_season`` — ``reconcile_1099k_schedule_c()`` + ``schedule_c_to_csv()``
      on 12-close annual demo inputs (verifying ``reconciliation_verified is True``,
      ``residual_cents == 0``, and exact 4-quarter Form 1040-ES cent conservation).
  18. ``pricing_optimizer`` — ``optimize_sku_pricing()`` on golden demo close
      (4 SKUs, break-even/target-margin floors, constant-elasticity Lerner
      optimization, 2-pack/3-pack shipping-amortized bundle pricing).
  19. ``landed_cost`` — ``compute_landed_costs()`` on demo 4-SKU import shipment
      (verifying ``apportionment_verified is True``, ``apportionment_residual_cents == 0``,
      4-point tariff stress tests, and ``cost_catalog_patch``).
  20. ``dead_stock`` — ``analyze_dead_stock()`` on demo 6-SKU inventory snapshot
      (verifying ``capital_conservation_verified is True``, all 5 classifications,
      carrying-cost bleed, and 5-tier liquidation markdown ladders).
  21. ``ad_roas`` — ``analyze_ad_roas()`` on 6-campaign multi-channel demo fixture
      (verifying ``budget_conservation_verified is True``, all 4 verdicts
      ``SCALE`` / ``OPTIMIZE`` / ``CAP_BUDGET`` / ``PAUSE_IMMEDIATELY``,
      zero-sum Hamilton reallocation, and positive 30-day profit lift).
  22. ``cfo_orchestrator`` — ``build_cfo_brief(demo=True, include_html=True)`` +
      ``verify_cfo_brief()`` verifying all 10 orchestrated engines,
      ``cfo_brief_merkle_root``, 10/10 RFC-6962 inclusion proofs,
      ``impact_conservation_verified is True``, and strict-CSP zero-CDN HTML.
  23. ``subscription_metrics`` — ``make_demo_subscription_ledger(seed=42)`` +
      ``analyze_subscriptions()`` + ``render_subscriptions_terminal()`` verifying
      ``mrr_conservation_verified is True``, ``ending_mrr_cents == 106600``,
      ``arr_cents == 1279200``, NRR/GRR retention bounds, and prioritized dunning queue.
  24. ``nexus_monitor`` — ``make_demo_nexus_orders(seed=42)`` +
      ``audit_economic_nexus()`` + ``render_nexus_terminal()`` verifying
      ``sales_conservation_verified is True``, ``jurisdiction_count == 51``,
      ``triggered_count == 2``, and ``total_estimated_exposure_cents == 1479168``.
  25. ``payout_reconciler`` — ``make_demo_payout_dataset(seed=42, shop="Bench Studio")`` +
      ``reconcile_payouts()`` + ``render_payouts_terminal()`` verifying
      ``reconciliation_conservation_verified is True``, ``clearing_journal_balanced is True``,
      ``total_expected_payout_cents == 1959556``, and ``total_bank_deposited_cents == 1655191``.
  26. ``chargeback_shield`` — ``make_demo_chargeback_events(seed=42, shop="Bench Studio")`` +
      ``audit_chargeback_shield()`` + ``render_chargeback_terminal()`` verifying
      ``loss_conservation_verified is True``, ``pii_redacted is True``,
      ``dispute_rate_bps == 114``, ``total_combined_loss_cents == 158400``,
      and ``visa_vamp_status == "BREACH"``.
  27. ``financial_statements`` — ``make_demo_financial_period(seed=42, shop="Bench Studio")`` +
      ``build_financial_statements(..., include_html=True)`` +
      ``render_financial_statements_terminal()`` verifying
      ``three_statement_tied_out is True``, ``balance_sheet_balanced is True``,
      ``income_statement["net_income_cents"] == 5662760``,
      ``balance_sheet["total_assets_cents"] == 46736000``, and
      ``len(html_report) > 5000`` (strict-CSP zero-CDN HTML lender pack).
  28. ``warehouse_rebalancer`` — ``make_demo_warehouse_network(seed=42, shop="Bench Studio")`` +
      ``plan_warehouse_rebalance()`` + ``render_rebalance_terminal()`` verifying
      ``unit_conservation_verified is True``, ``financial_conservation_verified is True``,
      ``total_units_transferred == 1350``, ``total_net_roi_cents == 3260200``,
      and ``transfer_count == 5``.
  29. ``ar_aging`` — ``make_demo_ar_ledger(seed=42, shop="Bench Studio")`` +
      ``audit_ar_aging()`` + ``render_ar_aging_terminal()`` verifying
      ``ar_conservation_verified is True``, ``allowance_conservation_verified is True``,
      ``total_open_ar_cents == 5180000``, ``bad_debt_allowance_cents == 485275``,
      and ``net_realizable_ar_cents == 4694725``.
  30. ``promo_auditor`` — ``make_demo_promo_orders(seed=42, shop="Bench Studio")`` +
      ``audit_promo_margins()`` + ``render_promo_terminal()`` verifying
      ``discount_conservation_verified is True``, ``profit_conservation_verified is True``,
      ``total_discount_cents == 60075``, ``negative_margin_bleed_cents == 11375``,
      and ``projected_30d_margin_saved_cents == 76393``.
  31. ``budget_variance`` — ``make_demo_budget_plan(seed=42, shop="Bench Studio")`` +
      ``analyze_budget_variance()`` + ``render_budget_terminal()`` verifying
      ``variance_conservation_verified is True``, ``pv_conservation_verified is True``,
      ``reforecast_conservation_verified is True``,
      ``net_income_variance_cents == -1542040``, and
      ``full_year_reforecast_net_income_cents == 15497160``.
  32. ``supplier_scorecard`` — ``make_demo_supplier_pos(seed=42, shop="Bench Studio")`` +
      ``audit_supplier_scorecards()`` + ``render_supplier_terminal()`` verifying
      ``creep_conservation_verified is True``, ``score_conservation_verified is True``,
      ``total_overcharge_cents == 115650``, ``total_defect_loss_cents == 98890``,
      and ``total_recoverable_cents == 214540``.
  33. ``payroll_burden`` — ``make_demo_payroll_roster(seed=42, shop="Bench Studio")`` +
      ``audit_payroll_burden()`` + ``render_payroll_terminal()`` verifying
      ``payroll_conservation_verified is True``, ``journal_balanced is True``,
      ``total_fully_loaded_cents == 4254386``, ``total_gross_pay_cents == 3655200``,
      and ``total_employer_burden_cents == 599186``.
  34. ``shipping_auditor`` — ``make_demo_shipping_invoices(seed=42, shop="Bench Studio")`` +
      ``audit_shipping_invoices()`` + ``render_shipping_terminal()`` verifying
      ``shipping_conservation_verified is True``, ``total_billed_cents == 53700``,
      ``total_claimable_refund_cents == 14960``,
      ``total_optimization_savings_cents == 5550``, and
      ``total_recoverable_cents == 20510``.
  35. ``cap_table`` — ``simulate_cap_table(demo=True)`` verifying
      ``schema_version == "captable-1.0"``, ``share_conservation_verified is True``,
      ``ownership_conservation_verified is True``, ``exit_conservation_verified is True``,
      exact ``10000`` bps Hamilton ownership, 4-scenario 0c Nash exit waterfall,
      RFC-6962 ``cap_table_merkle_root``, and Markdown report rendering.
  36. ``intercompany_consolidation`` — ``consolidate_intercompany(demo=True)`` verifying
      ``schema_version == "interco-1.0"``, ``all_entities_balanced is True``,
      ``eliminations_balanced is True``, ``consolidated_balanced is True``,
      ``consolidation_conservation_verified is True``, ``cta_conservation_verified is True``,
      RFC-6962 ``consolidation_merkle_root``, and Markdown report rendering.
  37. ``debt_covenants`` — ``audit_debt_covenants(demo=True)`` verifying
      ``schema_version == "debt-1.0"``, ``amortization_conservation_verified is True``,
      ``debt_service_conservation_verified is True``, ``journal_balanced is True``,
      golden Total Debt ``$1,180,000.00`` (``118000000`` cents), 5 bank covenants +
      4 SOFR rate-shock scenarios, RFC-6962 ``debt_merkle_root``, and Markdown report rendering.
  38. ``rev_rec`` — ``run_rev_rec_waterfall(demo=True)`` verifying
      ``schema_version == "revrec-1.0"``, ``ssp_conservation_verified is True``,
      ``recognition_conservation_verified is True``, ``rollforward_conservation_verified is True``,
      ``liability_split_verified is True``, ``journal_balanced is True``,
      golden Ending Deferred ``$80,400.00`` (``8040000`` cents), 25-month ASC 606
      rollforward waterfall, RFC-6962 ``revrec_merkle_root``, and Markdown report rendering.
  39. ``treasury_sweep`` — ``optimize_treasury_sweep(demo=True)`` verifying
      ``schema_version == "treasury-1.0"``, ``sweep_conservation_verified is True``,
      ``transfer_conservation_verified is True``, ``fdic_compliance_verified is True``,
      ``liquidity_floor_verified is True``, ``journal_balanced is True``,
      golden Total Cash ``$1,450,000.00`` (``145000000`` cents), Post-Sweep Uninsured
      ``$0.00`` (down from ``$800,000.00``), incremental gross yield ``+$53,114.92/yr``
      (``5311492`` cents), RFC-6962 ``treasury_merkle_root``, and Markdown report rendering.
  40. ``inventory_costing`` — ``audit_inventory_costing(demo=True)`` verifying
      ``schema_version == "invcost-1.0"``, ``gafs_conservation_verified is True``,
      ``unit_conservation_verified is True``, ``lifo_reserve_verified is True``,
      ``lcnrv_conservation_verified is True``, ``journal_balanced is True``,
      golden GAFS ``$40,060.00`` (``4006000`` cents), LIFO Reserve ``$1,895.00``
      (``189500`` cents), LCNRV Write-Down ``$1,200.00`` (``120000`` cents),
      RFC-6962 ``invcost_merkle_root``, and Markdown report rendering.
  41. ``tax_provision`` — ``compute_tax_provision(demo=True)`` verifying
      ``schema_version == "taxprov-1.0"``, ``m1_bridge_verified is True``,
      ``provision_conservation_verified is True``, ``etr_reconciliation_verified is True``,
      ``quarterly_schedule_verified is True``, ``journal_balanced is True``,
      golden Total Tax Provision ``$188,267.75`` (``18826775`` cents, ``ETR 22.15%``),
      IRC §41 R&D Credit ``$37,800.00`` (``3780000`` cents), RFC-6962
      ``taxprov_merkle_root``, and Markdown report rendering.
  42. ``board_pack`` — ``generate_board_pack(demo=True, include_html=True)`` verifying
      ``schema_version == "boardpack-1.0"``, ``pillar_count == 8``,
      ``all_subengines_verified is True``, ``merkle_chain_verified is True``,
      ``governance_score_valid is True``, ``strict_csp_html_verified is True``,
      golden Board Readiness Score ``63/100`` (Grade ``D``), depth-3 RFC-6962
      Merkle-of-Merkles ``board_pack_merkle_root`` (``cb9b0106...``), strict-CSP
      zero-CDN HTML packet (``> 20,000 B``), and Markdown report rendering.
  43. ``lease_accounting`` — ``audit_leases(demo=True)`` verifying
      ``schema_version == "lease842-1.0"``, ``liability_conservation_verified is True``,
      ``rou_conservation_verified is True``, ``straight_line_verified is True``,
      ``maturity_tieout_verified is True``, ``liability_split_verified is True``,
      ``journal_balanced is True``, golden Initial ROU Asset ``$677,584.19``
      (``67758419`` cents), Initial Lease Liability ``$673,584.19`` (``67358419`` cents),
      RFC-6962 ``lease842_merkle_root``, and Markdown report rendering.
  44. ``valuation_engine`` — ``run_valuation(demo=True)`` verifying
      ``schema_version == "valuation-1.0"``, ``ufcf_conservation_verified is True``,
      ``dcf_conservation_verified is True``, ``ev_bridge_verified is True``,
      ``sensitivity_monotonicity_verified is True``, golden Blended DCF EV
      ``$24,577,437.81`` (``2457743781`` cents), Equity Value ``$24,847,437.81``
      (``2484743781`` cents), RFC-6962 ``valuation_merkle_root``, and Markdown report rendering.

Usage:
  PYTHONPATH=src python3 benchmarks/bench_suite.py
  PYTHONPATH=src python3 benchmarks/bench_suite.py --quick
  PYTHONPATH=src python3 benchmarks/bench_suite.py --filter lease_accounting,valuation_engine
  PYTHONPATH=src python3 benchmarks/bench_suite.py --json /tmp/bench.json --markdown docs/BENCHMARKS.md
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import gc
import io
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
import zipfile
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path and SRC_DIR.is_dir():
    sys.path.insert(0, str(SRC_DIR))

BENCHMARK_IDS: tuple[str, ...] = (
    "cold_import_ms",
    "omnichannel_ingest_rows_per_sec",
    "daily_close_with_vcp_ms",
    "vcp_merkle_tree_500_claims_ms",
    "vcp_selective_disclosure_verify_per_sec",
    "morning_brief_html_ms",
    "accounting_ledger",
    "close_diff",
    "audit_packet_zip",
    "fx_normalize",
    "margin_sentinel",
    "notify_formats",
    "fee_auditor",
    "portfolio_consolidator",
    "cash_runway",
    "cohort_ltv",
    "tax_season",
    "pricing_optimizer",
    "landed_cost",
    "dead_stock",
    "ad_roas",
    "cfo_orchestrator",
    "subscription_metrics",
    "nexus_monitor",
    "payout_reconciler",
    "chargeback_shield",
    "financial_statements",
    "warehouse_rebalancer",
    "ar_aging",
    "promo_auditor",
    "budget_variance",
    "supplier_scorecard",
    "payroll_burden",
    "shipping_auditor",
    "cap_table",
    "intercompany_consolidation",
    "debt_covenants",
    "rev_rec",
    "treasury_sweep",
    "inventory_costing",
    "tax_provision",
    "board_pack",
    "lease_accounting",
    "valuation_engine",
)

_SOURCE_MODULES: dict[str, str] = {
    "cold_import_ms": "`src/omni_one/__init__.py` (PEP 562 `__getattr__` lazy imports)",
    "omnichannel_ingest_rows_per_sec": (
        "`src/omni_one/packs/seller_os.py` (`ingest_seller_folder`), "
        "`src/omni_one/packs/omnichannel.py`, `src/omni_one/connectors/`"
    ),
    "daily_close_with_vcp_ms": (
        "`src/omni_one/packs/seller_close.py` (`build_daily_close`), "
        "`src/omni_one/packs/unit_economics.py`, `src/omni_one/core/proof.py`"
    ),
    "vcp_merkle_tree_500_claims_ms": (
        "`src/omni_one/core/proof.py` (`canonical_json`, `hash_leaf`, `merkle_root`)"
    ),
    "vcp_selective_disclosure_verify_per_sec": (
        "`src/omni_one/core/proof.py` (`prove_claim`, `merkle_proof`, `verify_merkle_proof`)"
    ),
    "morning_brief_html_ms": (
        "`src/omni_one/packs/digest_html.py` (`render_morning_brief_html`), "
        "`src/omni_one/packs/tax_cash_reserve.py`"
    ),
    "accounting_ledger": (
        "`src/omni_one/packs/accounting_ledger.py` (`build_double_entry_journal`, "
        "`journal_to_qbo_csv`, `journal_to_xero_csv`, `journal_to_beancount`)"
    ),
    "close_diff": (
        "`src/omni_one/packs/close_diff.py` (`diff_closes`, `make_demo_diff_pair`)"
    ),
    "audit_packet_zip": (
        "`src/omni_one/packs/audit_packet.py` (`build_audit_packet_zip_bytes`, `verify_audit_packet`)"
    ),
    "fx_normalize": (
        "`src/omni_one/packs/fx_normalize.py` (`normalize_close_currency`, `cross_rate`, `convert_money`)"
    ),
    "margin_sentinel": (
        "`src/omni_one/packs/margin_sentinel.py` (`analyze_margin_sentinel`, `make_demo_sentinel_series`)"
    ),
    "notify_formats": (
        "`src/omni_one/packs/notify_formats.py` (`build_notification_payload`, "
        "`build_slack_blocks`, `build_discord_embed`, `build_teams_adaptive_card`, `build_email_digest`)"
    ),
    "fee_auditor": (
        "`src/omni_one/packs/fee_auditor.py` (`audit_marketplace_fees`, `make_demo_fee_audit_events`)"
    ),
    "portfolio_consolidator": (
        "`src/omni_one/packs/portfolio_consolidator.py` (`consolidate_portfolio`, "
        "`make_demo_portfolio`, `verify_portfolio_rollup`)"
    ),
    "cash_runway": (
        "`src/omni_one/packs/cash_runway.py` (`simulate_cash_runway`, "
        "`make_demo_runway_scenario`)"
    ),
    "cohort_ltv": (
        "`src/omni_one/packs/cohort_ltv.py` (`analyze_customer_cohorts`, "
        "`make_demo_cohort_events`, `pseudonymize_customer`)"
    ),
    "tax_season": (
        "`src/omni_one/packs/tax_season.py` (`reconcile_1099k_schedule_c`, "
        "`schedule_c_to_csv`, `make_demo_tax_season_inputs`)"
    ),
    "pricing_optimizer": (
        "`src/omni_one/packs/pricing_optimizer.py` (`optimize_sku_pricing`)"
    ),
    "landed_cost": (
        "`src/omni_one/packs/landed_cost.py` (`compute_landed_costs`, "
        "`apportion_cents`, `make_demo_landed_shipment`)"
    ),
    "dead_stock": (
        "`src/omni_one/packs/dead_stock.py` (`analyze_dead_stock`, "
        "`make_demo_dead_stock_items`)"
    ),
    "ad_roas": (
        "`src/omni_one/packs/ad_roas.py` (`analyze_ad_roas`, "
        "`make_demo_ad_campaigns`)"
    ),
    "cfo_orchestrator": (
        "`src/omni_one/packs/cfo_orchestrator.py` (`build_cfo_brief`, "
        "`verify_cfo_brief`, `render_cfo_brief_html`)"
    ),
    "subscription_metrics": (
        "`src/omni_one/packs/subscription_metrics.py` (`make_demo_subscription_ledger`, "
        "`analyze_subscriptions`, `render_subscriptions_terminal`)"
    ),
    "nexus_monitor": (
        "`src/omni_one/packs/nexus_monitor.py` (`make_demo_nexus_orders`, "
        "`audit_economic_nexus`, `render_nexus_terminal`)"
    ),
    "payout_reconciler": (
        "`src/omni_one/packs/payout_reconciler.py` (`make_demo_payout_dataset`, "
        "`reconcile_payouts`, `render_payouts_terminal`)"
    ),
    "chargeback_shield": (
        "`src/omni_one/packs/chargeback_shield.py` (`make_demo_chargeback_events`, "
        "`audit_chargeback_shield`, `render_chargeback_terminal`)"
    ),
    "financial_statements": (
        "`src/omni_one/packs/financial_statements.py` (`make_demo_financial_period`, "
        "`build_financial_statements`, `render_financial_statements_terminal`)"
    ),
    "warehouse_rebalancer": (
        "`src/omni_one/packs/warehouse_rebalancer.py` (`make_demo_warehouse_network`, "
        "`plan_warehouse_rebalance`, `render_rebalance_terminal`)"
    ),
    "ar_aging": (
        "`src/omni_one/packs/ar_aging.py` (`make_demo_ar_ledger`, "
        "`audit_ar_aging`, `render_ar_aging_terminal`)"
    ),
    "promo_auditor": (
        "`src/omni_one/packs/promo_auditor.py` (`make_demo_promo_orders`, "
        "`audit_promo_margins`, `render_promo_terminal`)"
    ),
    "budget_variance": (
        "`src/omni_one/packs/budget_variance.py` (`make_demo_budget_plan`, "
        "`analyze_budget_variance`, `render_budget_terminal`)"
    ),
    "supplier_scorecard": (
        "`src/omni_one/packs/supplier_scorecard.py` (`make_demo_supplier_pos`, "
        "`audit_supplier_scorecards`, `render_supplier_terminal`)"
    ),
    "payroll_burden": (
        "`src/omni_one/packs/payroll_burden.py` (`make_demo_payroll_roster`, "
        "`audit_payroll_burden`, `render_payroll_terminal`)"
    ),
    "shipping_auditor": (
        "`src/omni_one/packs/shipping_auditor.py` (`make_demo_shipping_invoices`, "
        "`audit_shipping_invoices`, `render_shipping_terminal`)"
    ),
    "cap_table": (
        "`src/omni_one/packs/cap_table.py` (`demo_cap_table_payload`, "
        "`simulate_cap_table`, `format_cap_table_markdown`)"
    ),
    "intercompany_consolidation": (
        "`src/omni_one/packs/intercompany_consolidation.py` (`demo_intercompany_payload`, "
        "`consolidate_intercompany`, `format_intercompany_markdown`)"
    ),
    "debt_covenants": (
        "`src/omni_one/packs/debt_covenants.py` (`demo_debt_covenants_payload`, "
        "`audit_debt_covenants`, `format_debt_covenants_markdown`)"
    ),
    "rev_rec": (
        "`src/omni_one/packs/rev_rec.py` (`demo_rev_rec_payload`, "
        "`run_rev_rec_waterfall`, `format_rev_rec_markdown`)"
    ),
    "treasury_sweep": (
        "`src/omni_one/packs/treasury_sweep.py` (`demo_treasury_sweep_payload`, "
        "`optimize_treasury_sweep`, `format_treasury_sweep_markdown`)"
    ),
    "inventory_costing": (
        "`src/omni_one/packs/inventory_costing.py` (`demo_inventory_costing_payload`, "
        "`audit_inventory_costing`, `format_inventory_costing_markdown`)"
    ),
    "tax_provision": (
        "`src/omni_one/packs/tax_provision.py` (`demo_tax_provision_payload`, "
        "`compute_tax_provision`, `format_tax_provision_markdown`)"
    ),
    "board_pack": (
        "`src/omni_one/packs/board_pack.py` (`demo_board_pack_payload`, "
        "`generate_board_pack`, `verify_board_pack_merkle_chain`, "
        "`format_board_pack_markdown`, `render_board_pack_html`)"
    ),
    "lease_accounting": (
        "`src/omni_one/packs/lease_accounting.py` (`demo_lease_accounting_payload`, "
        "`audit_leases`, `format_lease_accounting_markdown`)"
    ),
    "valuation_engine": (
        "`src/omni_one/packs/valuation_engine.py` (`demo_valuation_payload`, "
        "`run_valuation`, `format_valuation_markdown`)"
    ),
}


@dataclass(frozen=True)
class BenchmarkResult:
    """Measured latency and throughput statistics for a single workload."""

    name: str
    description: str
    primary_metric: str
    median_ms: float
    p95_ms: float
    min_ms: float
    max_ms: float
    throughput: float
    throughput_unit: str
    warmups: int
    rounds: int
    work_units: int
    notes: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class EnvironmentInfo:
    """Host and runtime environment captured alongside benchmark results."""

    os: str
    platform: str
    machine: str
    cpu_count: int
    cpu_model: str
    python_version: str
    python_implementation: str
    omni_one_version: str
    timestamp_utc: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class BenchmarkReport:
    """Complete benchmark suite execution report."""

    suite: str
    mode: str
    environment: EnvironmentInfo
    results: list[BenchmarkResult]
    total_elapsed_s: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "suite": self.suite,
            "mode": self.mode,
            "total_elapsed_s": round(self.total_elapsed_s, 3),
            "environment": self.environment.to_dict(),
            "results": [r.to_dict() for r in self.results],
        }


def _detect_cpu_model() -> str:
    """Best-effort CPU model detection using stdlib only."""
    proc = platform.processor().strip()
    if proc and proc != platform.machine():
        return proc
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        with contextlib.suppress(OSError):
            for line in cpuinfo.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.lower().startswith("model name"):
                    _, _, value = line.partition(":")
                    cleaned = value.strip()
                    if cleaned:
                        return cleaned
    return platform.machine() or "unknown"


def _collect_environment() -> EnvironmentInfo:
    import omni_one

    return EnvironmentInfo(
        os=f"{platform.system()} {platform.release()}",
        platform=platform.platform(),
        machine=platform.machine() or "unknown",
        cpu_count=os.cpu_count() or 1,
        cpu_model=_detect_cpu_model(),
        python_version=platform.python_version(),
        python_implementation=platform.python_implementation(),
        omni_one_version=str(getattr(omni_one, "__version__", "unknown")),
        timestamp_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )


def _percentile(sorted_values: list[float], pct: float) -> float:
    """Linear-interpolated percentile (R-7 / NumPy default) over sorted samples."""
    if not sorted_values:
        raise ValueError("Cannot compute percentile of empty sample list")
    if len(sorted_values) == 1:
        return sorted_values[0]
    rank = (pct / 100.0) * (len(sorted_values) - 1)
    lo = int(rank)
    hi = min(lo + 1, len(sorted_values) - 1)
    frac = rank - lo
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * frac


def _measure_callable(
    fn: Callable[[], None],
    *,
    warmups: int,
    rounds: int,
) -> list[float]:
    """Run isolated warmups then record `rounds` monotonic wall-clock timings in ms."""
    for _ in range(warmups):
        fn()
    samples_ms: list[float] = []
    for _ in range(rounds):
        gc.collect()
        t0 = time.perf_counter()
        fn()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        samples_ms.append(elapsed_ms)
    return samples_ms


def _summarize(
    *,
    name: str,
    description: str,
    primary_metric: str,
    samples_ms: list[float],
    warmups: int,
    rounds: int,
    work_units: int,
    throughput_unit: str,
    notes: str,
) -> BenchmarkResult:
    ordered = sorted(samples_ms)
    median_ms = statistics.median(ordered)
    p95_ms = _percentile(ordered, 95.0)
    min_ms = ordered[0]
    max_ms = ordered[-1]
    throughput = (work_units / (median_ms / 1000.0)) if median_ms > 0.0 else 0.0
    return BenchmarkResult(
        name=name,
        description=description,
        primary_metric=primary_metric,
        median_ms=round(median_ms, 3),
        p95_ms=round(p95_ms, 3),
        min_ms=round(min_ms, 3),
        max_ms=round(max_ms, 3),
        throughput=round(throughput, 1),
        throughput_unit=throughput_unit,
        warmups=warmups,
        rounds=rounds,
        work_units=work_units,
        notes=notes,
    )


@contextlib.contextmanager
def _isolated_omni_env(tmp_dir: Path) -> Iterator[None]:
    """Isolate LocalStore / DuckDB paths and enforce $0 mock LLM mode during benchmarks."""
    import omni_one.infra.store as store_mod

    env_keys = ("OMNI_DATA_DIR", "DUCKDB_PATH", "SELLER_LLM", "SELLER_MAX_LLM_USD")
    prior_env = {k: os.environ.get(k) for k in env_keys}
    prior_store = store_mod._global_store

    data_dir = tmp_dir / "bench_data"
    data_dir.mkdir(parents=True, exist_ok=True)
    os.environ["OMNI_DATA_DIR"] = str(data_dir)
    os.environ["DUCKDB_PATH"] = str(data_dir / "omni.duckdb")
    os.environ["SELLER_LLM"] = "mock"
    os.environ["SELLER_MAX_LLM_USD"] = "0.0"
    store_mod._global_store = None
    try:
        yield
    finally:
        if store_mod._global_store is not None:
            with contextlib.suppress(Exception):
                store_mod._global_store.close()
        store_mod._global_store = prior_store
        for k, val in prior_env.items():
            if val is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = val


# ---------------------------------------------------------------------------
# Synthetic deterministic workload fixtures
# ---------------------------------------------------------------------------


def _write_multichannel_csv_corpus(folder: Path, *, total_rows: int) -> int:
    """Generate deterministic Shopify + Etsy + Stripe CSVs totaling `total_rows` rows."""
    folder.mkdir(parents=True, exist_ok=True)
    shopify_n = int(total_rows * 0.40)
    etsy_n = int(total_rows * 0.30)
    stripe_n = total_rows - shopify_n - etsy_n

    products = [
        ("Tote Bag Handmade", 28.00),
        ("Ceramic Mug", 22.00),
        ("Print - Botanical", 15.00),
        ("Knitted Scarf", 45.00),
        ("Linen Apron", 36.00),
        ("Brass Candle Holder", 32.00),
    ]

    with (folder / "shopify_orders.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "Order Name",
                "Created at",
                "Lineitem name",
                "Lineitem quantity",
                "Lineitem price",
                "Total",
                "Fees",
                "Shipping",
                "Customer",
            ]
        )
        for i in range(shopify_n):
            prod, unit_price = products[i % len(products)]
            qty = (i % 3) + 1
            total = round(unit_price * qty, 2)
            fee = round(total * 0.029 + 0.30, 2)
            ship = 4.00 if total < 50.0 else 0.00
            day = (i % 28) + 1
            w.writerow(
                [
                    f"#SH{10000 + i}",
                    f"2026-10-{day:02d}",
                    prod,
                    qty,
                    f"{unit_price:.2f}",
                    f"{total:.2f}",
                    f"{fee:.2f}",
                    f"{ship:.2f}",
                    f"Customer {i % 90}",
                ]
            )

    with (folder / "etsy_settlement.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["order_id", "order_date", "product", "qty", "price", "fees", "shipping", "buyer"])
        for i in range(etsy_n):
            prod, unit_price = products[(i + 2) % len(products)]
            qty = (i % 2) + 1
            total = round(unit_price * qty, 2)
            fee = round(total * 0.065 + 0.20, 2)
            ship = 3.50
            day = (i % 28) + 1
            w.writerow(
                [
                    f"ET{20000 + i}",
                    f"2026-10-{day:02d}",
                    prod,
                    qty,
                    f"{total:.2f}",
                    f"{fee:.2f}",
                    f"{ship:.2f}",
                    f"Buyer {i % 75}",
                ]
            )

    with (folder / "stripe_payouts.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "Created (UTC)", "Amount", "Fee", "Net", "Status", "Description"])
        for i in range(stripe_n):
            prod, unit_price = products[i % len(products)]
            qty = (i % 3) + 1
            total = round(unit_price * qty, 2)
            fee = round(total * 0.029 + 0.30, 2)
            net = round(total - fee, 2)
            day = (i % 28) + 1
            w.writerow(
                [
                    f"ch_{30000 + i}",
                    f"2026-10-{day:02d}",
                    f"{total:.2f}",
                    f"{fee:.2f}",
                    f"{net:.2f}",
                    "succeeded",
                    f"Order ORD-{10000 + i} {prod}",
                ]
            )

    return shopify_n + etsy_n + stripe_n


def _build_synthetic_claims(count: int = 500) -> list[dict[str, Any]]:
    """Generate `count` deterministic VCP v1 evidence claim payloads."""
    claims: list[dict[str, Any]] = []
    for i in range(count):
        if i < 12:
            claims.append(
                {
                    "claim_id": f"kpi:metric_{i:02d}",
                    "kind": "kpi",
                    "metric": f"metric_{i:02d}",
                    "value": float(100 + i * 17) if i % 2 == 0 else round(142.35 + i * 3.17, 2),
                    "citation": "[close:kpis]",
                    "source_file": "",
                    "line": None,
                }
            )
        else:
            line_no = i - 10
            claims.append(
                {
                    "claim_id": f"event:{i}",
                    "kind": "event:orders",
                    "metric": "order_gmv",
                    "value": round(18.50 + (i % 40) * 2.25, 2),
                    "citation": f"[shopify_orders.csv:{line_no}] SKU-{i % 25:03d} gmv${18.50 + (i % 40) * 2.25:.2f}",
                    "source_file": "shopify_orders.csv",
                    "line": line_no,
                }
            )
    return claims


@dataclass(frozen=True)
class _SharedDemoBundle:
    """Immutable seed-42 demo shop close + proof + tax reserve shared across read-only workloads."""

    demo_dir: Path
    events: list[dict[str, Any]]
    close: dict[str, Any]
    proof: dict[str, Any]
    tax_reserve: dict[str, Any]


def _build_shared_demo_bundle(tmp_dir: Path) -> _SharedDemoBundle:
    """Create the deterministic seed-42 demo shop close, VCP proof, and tax reserve once."""
    from omni_one.core.proof import build_close_proof
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_os import ingest_seller_folder, make_seller_demo_folder
    from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

    demo_dir = make_seller_demo_folder(tmp_dir / "shared_demo_shop", seed=42)
    events, _ = ingest_seller_folder(demo_dir)
    close = build_daily_close(
        events,
        date_str="2026-10-11",
        shop="Bench Studio",
        locale="en",
        source_folder=demo_dir,
    )
    full_proof = build_close_proof(close, events=events, source_folder=demo_dir)
    tax = compute_tax_cash_reserve(close, cash_on_hand_usd=250.0, today=date(2026, 4, 1))
    return _SharedDemoBundle(
        demo_dir=demo_dir,
        events=events,
        close=close,
        proof=full_proof,
        tax_reserve=tax,
    )


# ---------------------------------------------------------------------------
# Forty-four genuine Omni-One v2.0–v4.1 platform benchmarks (44-Engine Suite)
# ---------------------------------------------------------------------------


def _bench_cold_import(*, quick: bool) -> BenchmarkResult:
    """1. Subprocess cold `import omni_one` wall-clock latency."""
    warmups = 1 if quick else 2
    rounds = 3 if quick else 10
    snippet = "import time; t0=time.perf_counter(); import omni_one; print((time.perf_counter()-t0)*1000)"

    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{SRC_DIR}{os.pathsep}{existing_pp}" if existing_pp else str(SRC_DIR)

    def _run_once() -> float:
        proc = subprocess.run(
            [sys.executable, "-c", snippet],
            capture_output=True,
            text=True,
            check=True,
            env=env,
        )
        return float(proc.stdout.strip().splitlines()[-1])

    for _ in range(warmups):
        _run_once()
    samples_ms = [_run_once() for _ in range(rounds)]

    return _summarize(
        name="cold_import_ms",
        description="Subprocess cold `import omni_one` (PEP 562 lazy exports)",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="imports/sec",
        notes="Isolated Python subprocess via `python3 -c`",
    )


def _bench_omnichannel_ingest(tmp_dir: Path, *, quick: bool) -> BenchmarkResult:
    """2. Synthetic multi-channel Shopify/Etsy/Stripe CSV ingestion throughput."""
    from omni_one.packs.omnichannel import detect_connector_channel
    from omni_one.packs.seller_os import ingest_seller_folder

    total_rows = 300 if quick else 1500
    warmups = 1 if quick else 2
    rounds = 3 if quick else 9

    corpus_dir = tmp_dir / "omnichannel_corpus"
    written = _write_multichannel_csv_corpus(corpus_dir, total_rows=total_rows)
    if detect_connector_channel(corpus_dir / "stripe_payouts.csv") != "stripe":
        raise RuntimeError("Stripe payout connector detection failed on synthetic corpus")

    last_count = 0

    def _run_once() -> None:
        nonlocal last_count
        events, _report = ingest_seller_folder(corpus_dir)
        last_count = len(events)
        if last_count != written:
            raise RuntimeError(f"Expected {written} ingested rows, got {last_count}")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="omnichannel_ingest_rows_per_sec",
        description="Multi-channel Shopify + Etsy + Stripe CSV ingest",
        primary_metric="throughput",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=written,
        throughput_unit="rows/sec",
        notes=f"{written:,} CSV rows (40% Shopify, 30% Etsy, 30% Stripe payouts)",
    )


def _bench_daily_close_with_vcp(tmp_dir: Path, *, quick: bool) -> BenchmarkResult:
    """3. Full `build_daily_close()` + VCP v1 cryptographic proof sealing."""
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_os import ingest_seller_folder, make_seller_demo_folder

    warmups = 1 if quick else 2
    rounds = 3 if quick else 12

    demo_dir = make_seller_demo_folder(tmp_dir / "demo_shop", seed=42)
    events, _ = ingest_seller_folder(demo_dir)

    def _run_once() -> None:
        close = build_daily_close(
            events,
            date_str="2026-10-11",
            shop="Bench Studio",
            locale="en",
            source_folder=demo_dir,
        )
        if close["kpis"]["true_profit"] != 169.09:
            raise RuntimeError(f"Unexpected golden true_profit: {close['kpis']['true_profit']}")
        if not close.get("proof", {}).get("close_digest"):
            raise RuntimeError("Missing VCP close_digest")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="daily_close_with_vcp_ms",
        description="Full `build_daily_close()` + VCP v1 proof sealing",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="closes/sec",
        notes="Seed-42 shop: briefing, scenarios, SKU P&L, playbooks, VCP proof",
    )


def _bench_vcp_merkle_tree_500_claims(*, quick: bool) -> BenchmarkResult:
    """4. RFC-8785 JCS + RFC-6962 Merkle root construction over 500 claims."""
    from omni_one.core.proof import canonical_json, hash_leaf, merkle_root

    claim_count = 500
    warmups = 1 if quick else 5
    rounds = 5 if quick else 40
    claims = _build_synthetic_claims(claim_count)

    def _run_once() -> None:
        leaves = [hash_leaf(canonical_json(c)) for c in claims]
        root = merkle_root(leaves)
        if len(root) != 64:
            raise RuntimeError("Invalid SHA-256 Merkle root")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    result = _summarize(
        name="vcp_merkle_tree_500_claims_ms",
        description="RFC-6962 Merkle root over 500 JCS-normalized claims",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="trees/sec",
        notes="500 claims -> 500 leaf hashes + 9-level binary SHA-256 tree",
    )
    return result


def _bench_vcp_selective_disclosure(*, quick: bool) -> BenchmarkResult:
    """5. `prove_claim` + `verify_merkle_proof` roundtrips/sec over 500 claims."""
    from omni_one.core.proof import (
        VCP_VERSION,
        canonical_json,
        hash_leaf,
        merkle_root,
        prove_claim,
        verify_merkle_proof,
    )

    claim_count = 500
    claims = _build_synthetic_claims(claim_count)
    leaves = [hash_leaf(canonical_json(c)) for c in claims]
    evidence_root = merkle_root(leaves)
    proof_obj: dict[str, Any] = {
        "vcp_version": VCP_VERSION,
        "shop": "Bench Studio",
        "date": "2026-10-11",
        "evidence_root": evidence_root,
        "close_digest": "0" * 64,
        "claims": claims,
        "leaf_hashes": leaves,
    }
    target_ids = [claims[i]["claim_id"] for i in (0, 5, 11, 64, 249, 499)]

    warmups = 1 if quick else 3
    rounds = 5 if quick else 30
    batch_roundtrips = 6 if quick else 12
    cursor = 0

    def _run_once() -> None:
        nonlocal cursor
        for _ in range(batch_roundtrips):
            cid = target_ids[cursor % len(target_ids)]
            cursor += 1
            disclosure = prove_claim(proof_obj, cid)
            ok = verify_merkle_proof(
                str(disclosure["leaf_hash"]),
                list(disclosure["merkle_path"]),
                str(disclosure["evidence_root"]),
            )
            if not ok:
                raise RuntimeError(f"Merkle inclusion proof verification failed for {cid}")

    raw_batch_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    per_roundtrip_ms = [ms / batch_roundtrips for ms in raw_batch_ms]

    return _summarize(
        name="vcp_selective_disclosure_verify_per_sec",
        description="`prove_claim` + `verify_merkle_proof` roundtrips/sec",
        primary_metric="throughput",
        samples_ms=per_roundtrip_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="roundtrips/sec",
        notes=f"500-claim tree (depth 9), {batch_roundtrips} roundtrips/sample",
    )


def _bench_morning_brief_html(demo: _SharedDemoBundle, *, quick: bool) -> BenchmarkResult:
    """6. Zero-CDN, inline-SVG `morning_brief.html` rendering via `packs/digest_html.py`."""
    from omni_one.packs.action_checklist import ActionChecklist
    from omni_one.packs.digest_html import render_morning_brief_html

    warmups = 1 if quick else 5
    rounds = 5 if quick else 60

    checklist = {
        "items": ActionChecklist.extract_items(demo.close, tax_reserve=demo.tax_reserve),
        "open_count": 4,
        "done_count": 1,
        "completion_pct": 20.0,
        "retired_impact_usd": 34.25,
    }
    html_bytes = 0

    def _run_once() -> None:
        nonlocal html_bytes
        doc = render_morning_brief_html(
            demo.close,
            tax_reserve=demo.tax_reserve,
            checklist=checklist,
            proof=demo.proof,
        )
        html_bytes = len(doc.encode("utf-8"))
        if html_bytes >= 55_000 or not doc.startswith("<!DOCTYPE html>"):
            raise RuntimeError(f"Morning brief HTML violated contract (bytes={html_bytes})")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="morning_brief_html_ms",
        description="Zero-CDN `morning_brief.html` render (3 inline SVGs)",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="renders/sec",
        notes=f"Single-file HTML ({html_bytes:,} bytes, strict CSP, zero CDN)",
    )


def _bench_accounting_ledger(demo: _SharedDemoBundle, *, quick: bool) -> BenchmarkResult:
    """7. Double-entry Decimal journal + QBO/Xero/Beancount export serialization."""
    from omni_one.packs.accounting_ledger import (
        build_double_entry_journal,
        journal_to_beancount,
        journal_to_qbo_csv,
        journal_to_xero_csv,
    )

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    entry_count = 0
    total_export_bytes = 0

    def _run_once() -> None:
        nonlocal entry_count, total_export_bytes
        journal = build_double_entry_journal(
            demo.close,
            tax_reserve=demo.tax_reserve,
            shop="Bench Studio",
            date_str="2026-10-11",
        )
        if not journal.get("balanced"):
            raise RuntimeError("Double-entry journal is not balanced")
        debits_cents = int(journal.get("total_debits_cents", 0))
        credits_cents = int(journal.get("total_credits_cents", 0))
        if debits_cents != credits_cents or debits_cents <= 0:
            raise RuntimeError(f"Exact cent balance failed: debits={debits_cents} credits={credits_cents}")
        qbo_csv = journal_to_qbo_csv(journal)
        xero_csv = journal_to_xero_csv(journal)
        beancount = journal_to_beancount(journal)
        if not qbo_csv or not xero_csv or not beancount:
            raise RuntimeError("Ledger export serialization returned empty output")
        entry_count = len(journal.get("entries", []))
        total_export_bytes = (
            len(qbo_csv.encode("utf-8"))
            + len(xero_csv.encode("utf-8"))
            + len(beancount.encode("utf-8"))
        )

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="accounting_ledger",
        description="Double-entry Decimal journal + QBO/Xero/Beancount export",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="ledgers/sec",
        notes=f"{entry_count} balanced entries (exact Decimal cents) -> QBO+Xero+Beancount ({total_export_bytes:,} B)",
    )


def _bench_close_diff(*, quick: bool) -> BenchmarkResult:
    """8. Profit variance bridge + VCP hash-chain audit on deterministic demo pair."""
    from omni_one.packs.close_diff import diff_closes, make_demo_diff_pair

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    close_a, close_b = make_demo_diff_pair()
    sku_movers = 0

    def _run_once() -> None:
        nonlocal sku_movers
        diff = diff_closes(close_a, close_b)
        bridge = diff["profit_bridge"]
        if bridge["bridge_residual_usd"] != 0.0:
            raise RuntimeError(f"Non-zero profit bridge residual: {bridge['bridge_residual_usd']}")
        if not diff["vcp_chain"].get("chain_intact"):
            raise RuntimeError(f"Broken VCP chain in demo diff pair: {diff['vcp_chain']}")
        sku_movers = len(diff.get("sku_movers", []))

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="close_diff",
        description="Profit variance bridge + VCP hash-chain audit (`diff_closes`)",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="diffs/sec",
        notes=f"Demo pair bridge ($0.00 residual), {sku_movers} SKU movers, VCP chain verified",
    )


def _bench_audit_packet_zip(
    tmp_dir: Path,
    demo: _SharedDemoBundle,
    *,
    quick: bool,
) -> BenchmarkResult:
    """9. 13-file deterministic audit ZIP + RFC-6962 `packet_merkle_root` + verify roundtrip."""
    from omni_one.packs.audit_packet import build_audit_packet_zip_bytes, verify_audit_packet

    warmups = 1 if quick else 2
    rounds = 3 if quick else 20
    zip_path = tmp_dir / "bench_audit_packet.zip"
    zip_size = 0
    zip_file_count = 0
    checks_passed = 0

    def _run_once() -> None:
        nonlocal zip_size, zip_file_count, checks_passed
        zip_bytes, meta = build_audit_packet_zip_bytes(
            demo.close,
            demo.proof,
            tax_reserve=demo.tax_reserve,
            shop="Bench Studio",
        )
        merkle_root_hex = str(meta.get("packet_merkle_root", ""))
        if len(merkle_root_hex) != 64:
            raise RuntimeError("Invalid 64-hex packet_merkle_root")
        zip_path.write_bytes(zip_bytes)
        verification = verify_audit_packet(zip_path)
        if not verification.get("verified"):
            raise RuntimeError(f"Audit packet verification failed: {verification.get('summary')}")
        if verification.get("packet_merkle_root") != merkle_root_hex:
            raise RuntimeError("Verified packet_merkle_root mismatch")
        zip_size = len(zip_bytes)
        checks_passed = len(verification.get("checks", []))
        if zip_file_count == 0:
            with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
                zip_file_count = len(zf.namelist())
            if zip_file_count != 13:
                raise RuntimeError(f"Expected 13-file deterministic ZIP, got {zip_file_count}")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="audit_packet_zip",
        description="13-file deterministic audit ZIP + RFC-6962 Merkle root + verify",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="packets/sec",
        notes=f"{zip_file_count}-file ZIP ({zip_size:,} B) + packet_merkle_root + {checks_passed}/{checks_passed} verify",
    )


def _bench_fx_normalize(demo: _SharedDemoBundle, *, quick: bool) -> BenchmarkResult:
    """10. Cross-border 4-currency FX normalization + 5-point sensitivity matrix."""
    from omni_one.packs.fx_normalize import normalize_close_currency

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    component_currencies = {
        "gmv": "EUR",
        "fees": "EUR",
        "shipping": "GBP",
        "cogs": "CNY",
    }
    sens_points = 0

    def _run_once() -> None:
        nonlocal sens_points
        fx = normalize_close_currency(
            demo.close,
            base_currency="USD",
            source_currency="EUR",
            component_currencies=component_currencies,
        )
        if fx.get("mode") != "mixed_cross_border":
            raise RuntimeError(f"Unexpected FX mode: {fx.get('mode')}")
        if not fx.get("identity_verified") or fx.get("identity_residual_minor") != 0:
            raise RuntimeError("FX minor-unit P&L identity check failed")
        sens_points = len(fx.get("sensitivity_matrix", []))
        if sens_points != 5:
            raise RuntimeError(f"Expected 5-point sensitivity matrix, got {sens_points}")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="fx_normalize",
        description="Cross-border 4-currency FX normalization + 5-point sensitivity",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="normalizations/sec",
        notes=f"gmv/fees=EUR, ship=GBP, cogs=CNY -> USD; {sens_points}-pt matrix, 0 minor residual",
    )


def _bench_margin_sentinel(*, quick: bool) -> BenchmarkResult:
    """11. 14-day Margin Sentinel (Median/MAD/IQR/OLS + 6 detectors + VCP chain check)."""
    from omni_one.packs.margin_sentinel import analyze_margin_sentinel, make_demo_sentinel_series

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    series = make_demo_sentinel_series(seed=42, days=14, shop="Bench Studio", inject_drift=True)
    detector_count = 0
    alert_count = 0
    links_checked = 0

    def _run_once() -> None:
        nonlocal detector_count, alert_count, links_checked
        report = analyze_margin_sentinel(series, shop="Bench Studio")
        if report.get("observations") != 14:
            raise RuntimeError(f"Expected 14 observations, got {report.get('observations')}")
        detector_count = len(report.get("metrics", {}))
        if detector_count != 6:
            raise RuntimeError(f"Expected 6 sentinel detectors, got {detector_count}")
        vcp_chain = report.get("vcp_chain", {})
        if not vcp_chain.get("chain_intact"):
            raise RuntimeError(f"Sentinel VCP chain verification failed: {vcp_chain}")
        links_checked = int(vcp_chain.get("links_checked", 0))
        alert_count = len(report.get("alerts", []))
        if report.get("status") != "CRITICAL" or alert_count < 1:
            raise RuntimeError(f"Expected CRITICAL drift alert, got status={report.get('status')}")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="margin_sentinel",
        description="14-day Margin Sentinel (Median/MAD/IQR/OLS + 6 detectors + VCP)",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="analyses/sec",
        notes=f"14-day series, {detector_count} detectors, {links_checked} VCP links verified, {alert_count} alerts",
    )


def _bench_notify_formats(demo: _SharedDemoBundle, *, quick: bool) -> BenchmarkResult:
    """12. All 4 notification channels (slack, discord, teams, email) payload generation."""
    from omni_one.packs.margin_sentinel import analyze_margin_sentinel, make_demo_sentinel_series
    from omni_one.packs.notify_formats import SUPPORTED_CHANNELS, build_notification_payload

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    channels = tuple(SUPPORTED_CHANNELS)
    if channels != ("slack", "discord", "teams", "email"):
        raise RuntimeError(f"Unexpected notification channels: {channels}")
    sentinel = analyze_margin_sentinel(
        make_demo_sentinel_series(seed=42, days=14, shop="Bench Studio", inject_drift=True),
        shop="Bench Studio",
    )

    def _run_once() -> None:
        payloads = {
            ch: build_notification_payload(
                demo.close,
                ch,
                tax_reserve=demo.tax_reserve,
                proof=demo.proof,
                sentinel=sentinel,
                shop="Bench Studio",
            )
            for ch in channels
        }
        if not payloads["slack"].get("blocks"):
            raise RuntimeError("Slack Block Kit payload missing blocks")
        if not payloads["discord"].get("embeds"):
            raise RuntimeError("Discord payload missing embeds")
        if not payloads["teams"].get("attachments"):
            raise RuntimeError("Teams Adaptive Card payload missing attachments")
        if not payloads["email"].get("html_body") or not payloads["email"].get("text_body"):
            raise RuntimeError("Email digest payload missing body")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="notify_formats",
        description="All 4 notification channels (`slack`, `discord`, `teams`, `email`)",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=len(channels),
        throughput_unit="payloads/sec",
        notes="4-channel sweep (Slack Block Kit, Discord Embed, Teams Card, Email HTML/Text)",
    )


def _bench_fee_auditor(*, quick: bool) -> BenchmarkResult:
    """13. Marketplace fee overcharge audit on multi-channel stream + dispute tickets."""
    from omni_one.packs.fee_auditor import audit_marketplace_fees, make_demo_fee_audit_events

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    fee_events = make_demo_fee_audit_events(seed=42, shop="Bench Studio")
    orders_audited = 0
    overcharged_orders = 0
    ticket_count = 0

    def _run_once() -> None:
        nonlocal orders_audited, overcharged_orders, ticket_count
        report = audit_marketplace_fees(fee_events, shop="Bench Studio")
        if report.get("status") != "OVERCHARGED":
            raise RuntimeError(f"Unexpected fee audit status: {report.get('status')}")
        orders_audited = int(report.get("orders_audited", 0))
        overcharged_orders = int(report.get("overcharged_orders", 0))
        tickets = report.get("dispute_tickets", {})
        ticket_count = len(tickets)
        if orders_audited != len(fee_events) or overcharged_orders != 4 or ticket_count != 2:
            raise RuntimeError(
                "Unexpected fee audit counts: "
                f"audited={orders_audited} overcharged={overcharged_orders} tickets={ticket_count}"
            )
        if int(report.get("total_overcharge_cents", 0)) != 2940:
            raise RuntimeError(f"Unexpected fee overcharge cents: {report.get('total_overcharge_cents')}")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="fee_auditor",
        description="Marketplace fee overcharge audit + dispute ticket generation",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="audits/sec",
        notes=f"{orders_audited} multi-channel orders (Etsy/Shopify/Stripe), {overcharged_orders} overcharges, {ticket_count} tickets",
    )


def _bench_portfolio_consolidator(*, quick: bool) -> BenchmarkResult:
    """14. 3-shop cross-border consolidation + RFC-6962 `portfolio_merkle_root` + verify."""
    from omni_one.packs.portfolio_consolidator import (
        consolidate_portfolio,
        make_demo_portfolio,
        verify_portfolio_rollup,
    )

    warmups = 1 if quick else 3
    rounds = 4 if quick else 30
    demo_shops = make_demo_portfolio(seed=42)
    checks_passed = 0

    def _run_once() -> None:
        nonlocal checks_passed
        report = consolidate_portfolio(demo_shops, base_currency="USD")
        if report.get("shop_count") != 3:
            raise RuntimeError(f"Expected 3 consolidated shops, got {report.get('shop_count')}")
        if report.get("currencies_present") != ["EUR", "GBP", "USD"]:
            raise RuntimeError(f"Unexpected currencies_present: {report.get('currencies_present')}")
        if len(str(report.get("portfolio_merkle_root", ""))) != 64:
            raise RuntimeError("Invalid 64-hex portfolio_merkle_root")
        if not report.get("identity_verified") or report.get("identity_residual_minor") != 0:
            raise RuntimeError("Consolidated portfolio minor-unit P&L identity failed")
        verification = verify_portfolio_rollup(report)
        if not verification.get("verified") or verification.get("failed_checks"):
            raise RuntimeError(f"Portfolio rollup verification failed: {verification.get('summary')}")
        checks_passed = len(verification.get("checks", []))

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="portfolio_consolidator",
        description="3-shop cross-border consolidation + RFC-6962 Merkle rollup + verify",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="rollups/sec",
        notes=f"3 shops (USD+EUR+GBP -> USD), portfolio_merkle_root, {checks_passed}/{checks_passed} verify",
    )


def _bench_cash_runway(*, quick: bool) -> BenchmarkResult:
    """15. 30-day working-capital cash runway + 4-term supplier what-if + cent conservation."""
    from omni_one.packs.cash_runway import (
        SUPPORTED_SUPPLIER_TERMS,
        make_demo_runway_scenario,
        simulate_cash_runway,
    )

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    scenario = make_demo_runway_scenario(seed=42, shop="Bench Studio")
    expected_terms = set(SUPPORTED_SUPPLIER_TERMS)
    horizon_days = 0
    terms_count = 0
    alert_count = 0

    def _run_once() -> None:
        nonlocal horizon_days, terms_count, alert_count
        report = simulate_cash_runway(**scenario)
        if report.get("status") != "SQUEEZE_RISK":
            raise RuntimeError(f"Expected SQUEEZE_RISK on demo runway, got {report.get('status')}")
        if not report.get("conservation_verified"):
            raise RuntimeError("Cash runway conservation_verified flag was False")
        ledger = report.get("daily_ledger", [])
        horizon_days = len(ledger)
        if horizon_days != 30:
            raise RuntimeError(f"Expected 30-day runway ledger, got {horizon_days}")
        prev_close: int | None = None
        for row in ledger:
            opening = int(row["opening_cents"])
            inflows = int(row["inflows_cents"])
            po_out = int(row["po_outflows_cents"])
            bills_out = int(row["bills_outflows_cents"])
            tax_out = int(row["tax_outflows_cents"])
            closing = int(row["closing_cents"])
            if opening + inflows - po_out - bills_out - tax_out != closing:
                raise RuntimeError(f"Per-day exact-cent conservation failed on day {row.get('day')}")
            if prev_close is not None and opening != prev_close:
                raise RuntimeError(f"Day-to-day continuity failed on day {row.get('day')}")
            prev_close = closing
        what_if = report.get("what_if_terms", {})
        terms_count = len(what_if)
        if set(what_if.keys()) != expected_terms:
            raise RuntimeError(f"Unexpected what_if_terms keys: {sorted(what_if.keys())}")
        if what_if["NET15"].get("status") != "COMFORTABLE" or what_if["NET30"].get("status") != "COMFORTABLE":
            raise RuntimeError("Expected NET15/NET30 what-if relief to reach COMFORTABLE")
        alert_count = len(report.get("alerts", []))
        if alert_count < 1:
            raise RuntimeError("Expected working-capital squeeze alerts on demo runway")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="cash_runway",
        description="30-day working-capital runway + 4-term supplier what-if + cent conservation",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="simulations/sec",
        notes=(
            f"{horizon_days}-day squeeze scenario, {terms_count}-term what-if sweep, "
            f"{horizon_days}/{horizon_days} days conserved, {alert_count} alerts"
        ),
    )


def _bench_cohort_ltv(*, quick: bool) -> BenchmarkResult:
    """16. Privacy-safe cohort retention, 6-segment RFM/LTV & win-back queue."""
    from omni_one.packs.cohort_ltv import (
        RFM_SEGMENTS,
        analyze_customer_cohorts,
        make_demo_cohort_events,
    )

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    events = make_demo_cohort_events(seed=42, shop="Bench Studio")
    expected_segments = set(RFM_SEGMENTS)
    total_customers = 0
    total_orders = 0
    cohort_count = 0
    winback_count = 0

    def _run_once() -> None:
        nonlocal total_customers, total_orders, cohort_count, winback_count
        report = analyze_customer_cohorts(events, shop="Bench Studio")
        if not report.get("pii_redacted"):
            raise RuntimeError("Cohort report did not assert pii_redacted=True")
        total_customers = int(report.get("total_customers", 0))
        total_orders = int(report.get("total_orders", 0))
        if total_customers != 36 or total_orders != 75:
            raise RuntimeError(
                f"Unexpected demo cohort counts: customers={total_customers} orders={total_orders}"
            )
        cohorts = report.get("cohorts", [])
        cohort_count = len(cohorts)
        if cohort_count != 4:
            raise RuntimeError(f"Expected 4 monthly cohorts, got {cohort_count}")
        if sum(int(c["cohort_size"]) for c in cohorts) != total_customers:
            raise RuntimeError("Cohort customer count conservation failed")
        if sum(int(c["total_orders"]) for c in cohorts) != total_orders:
            raise RuntimeError("Cohort order count conservation failed")
        segments = report.get("segments", {})
        if set(segments.keys()) != expected_segments:
            raise RuntimeError(f"Unexpected RFM segment keys: {sorted(segments.keys())}")
        if sum(int(segments[s]["customer_count"]) for s in RFM_SEGMENTS) != total_customers:
            raise RuntimeError("RFM segment customer partition conservation failed")
        if any(int(segments[s]["customer_count"]) <= 0 for s in RFM_SEGMENTS):
            raise RuntimeError("Expected all 6 RFM segments populated on demo history")
        winback_targets = report.get("winback_targets", [])
        winback_count = len(winback_targets)
        if winback_count < 1:
            raise RuntimeError("Expected win-back targets on demo cohort history")
        for target in winback_targets:
            chash = str(target.get("customer_hash", ""))
            if not chash.startswith("cust_") or len(chash) != 17 or "@" in chash:
                raise RuntimeError(f"Invalid pseudonymized customer_hash: {chash!r}")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="cohort_ltv",
        description="Privacy-safe cohort retention, 6-segment RFM/LTV & win-back queue",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="analyses/sec",
        notes=(
            f"{total_customers} customers / {total_orders} orders ({cohort_count} cohorts), "
            f"6 RFM segments, {winback_count} win-back targets, SHA-256 PII redacted"
        ),
    )


def _bench_tax_season(*, quick: bool) -> BenchmarkResult:
    """17. IRS Form 1099-K <-> Schedule C reconciliation + 1040-ES + CSV export."""
    from omni_one.packs.tax_season import (
        make_demo_tax_season_inputs,
        reconcile_1099k_schedule_c,
        schedule_c_to_csv,
    )

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    inputs = make_demo_tax_season_inputs(seed=42, shop="Bench Studio")
    closes_count = 0
    csv_bytes = 0
    csv_rows = 0

    def _run_once() -> None:
        nonlocal closes_count, csv_bytes, csv_rows
        report = reconcile_1099k_schedule_c(**inputs)
        closes_count = int(report.get("closes_count", 0))
        if closes_count != 12:
            raise RuntimeError(f"Expected 12 annual closes, got {closes_count}")
        if report.get("reconciliation_verified") is not True:
            raise RuntimeError("Tax-season reconciliation_verified was not True")
        if int(report.get("residual_cents", -1)) != 0:
            raise RuntimeError(f"Non-zero Schedule C residual_cents: {report.get('residual_cents')}")
        sched_c = report.get("schedule_c", {})
        if sched_c.get("reconciliation_verified") is not True or int(sched_c.get("residual_cents", -1)) != 0:
            raise RuntimeError("Schedule C sub-object failed reconciliation conservation")
        if report.get("variance_status") != "MATCHED":
            raise RuntimeError(f"Unexpected 1099-K variance_status: {report.get('variance_status')}")
        vouchers = report.get("quarterly_vouchers", [])
        if len(vouchers) != 4:
            raise RuntimeError(f"Expected 4 quarterly Form 1040-ES vouchers, got {len(vouchers)}")
        est_tax_cents = int(report.get("tax_estimate", {}).get("total_estimated_tax_cents", 0))
        vouchers_sum_cents = sum(int(v["amount_cents"]) for v in vouchers)
        if est_tax_cents <= 0 or vouchers_sum_cents != est_tax_cents:
            raise RuntimeError(
                "4-quarter Form 1040-ES cent conservation failed: "
                f"sum={vouchers_sum_cents} != tax={est_tax_cents}"
            )
        if int(report.get("quarterly_vouchers_sum_cents", -1)) != est_tax_cents:
            raise RuntimeError("quarterly_vouchers_sum_cents mismatch")
        csv_text = schedule_c_to_csv(report)
        if not csv_text.startswith("Section,Form,Line,Description,AmountUSD,DueDate,Citation,Notes"):
            raise RuntimeError("schedule_c_to_csv() missing expected CSV header")
        if "Line 31" not in csv_text or "Quarterly 1040-ES" not in csv_text:
            raise RuntimeError("schedule_c_to_csv() missing required Schedule C / 1040-ES rows")
        csv_bytes = len(csv_text.encode("utf-8"))
        csv_rows = len(csv_text.strip().splitlines()) - 1

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="tax_season",
        description="IRS Form 1099-K <-> Schedule C reconciliation + 1040-ES + CSV export",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="reconciliations/sec",
        notes=(
            f"{closes_count} annual closes, 0-cent residual, "
            f"4-quarter 1040-ES conserved, CSV ({csv_rows} rows, {csv_bytes:,} B)"
        ),
    )


def _bench_pricing_optimizer(demo: _SharedDemoBundle, *, quick: bool) -> BenchmarkResult:
    """18. Unit-economics SKU pricing, Lerner elasticity & 2-pack/3-pack bundles."""
    from omni_one.packs.pricing_optimizer import optimize_sku_pricing

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    sku_count = 0
    raise_count = 0
    hold_count = 0
    bundle_count = 0

    def _run_once() -> None:
        nonlocal sku_count, raise_count, hold_count, bundle_count
        report = optimize_sku_pricing(demo.close)
        skus = report.get("skus", [])
        sku_count = int(report.get("sku_count", 0))
        if sku_count != 4 or len(skus) != 4:
            raise RuntimeError(f"Expected 4 demo SKUs, got sku_count={sku_count} len={len(skus)}")
        action_total = (
            int(report.get("underwater_count", 0))
            + int(report.get("raise_candidates", 0))
            + int(report.get("trim_candidates", 0))
            + int(report.get("hold_optimal_count", 0))
        )
        if action_total != sku_count:
            raise RuntimeError(f"Pricing action partition mismatch: {action_total} != {sku_count}")
        if float(report.get("projected_daily_profit_usd", 0.0)) < float(
            report.get("current_daily_profit_usd", 0.0)
        ):
            raise RuntimeError("Pricing optimizer regressed total daily profit")
        for sku_item in skus:
            be = float(sku_item["break_even_price_usd"])
            fl = sku_item.get("min_floor_price_usd")
            tg = sku_item.get("target_margin_price_usd")
            if fl is None or tg is None:
                raise RuntimeError(f"Missing floor/target margin prices for {sku_item.get('sku')}")
            fl_val = float(fl)
            tg_val = float(tg)
            opt = float(sku_item["optimal_price_usd"])
            lerner = float(sku_item.get("guardrail_band", {}).get("lerner_unconstrained_usd", 0.0))
            if be <= 0.0 or fl_val <= be or tg_val <= fl_val:
                raise RuntimeError(f"Invalid break-even/floor/target ordering for {sku_item.get('sku')}")
            if opt <= be or lerner <= 0.0:
                raise RuntimeError(
                    f"Invalid optimal/Lerner price for {sku_item.get('sku')}: "
                    f"opt={opt} be={be} lerner={lerner}"
                )
            if sku_item.get("recommended_action") != "FIX_UNDERWATER" and (
                float(sku_item["projected_daily_profit_usd"])
                < float(sku_item["current_daily_profit_usd"])
            ):
                raise RuntimeError(f"Non-regression violated for {sku_item.get('sku')}")
            b2 = sku_item.get("bundle_2pack", {})
            b3 = sku_item.get("bundle_3pack", {})
            if int(b2.get("pack_size", 0)) != 2 or int(b3.get("pack_size", 0)) != 3:
                raise RuntimeError(f"Missing 2-pack/3-pack bundle economics for {sku_item.get('sku')}")
            b2_saved = float(b2.get("shipping_and_fee_saved_usd", 0.0))
            b3_saved = float(b3.get("shipping_and_fee_saved_usd", 0.0))
            if b2_saved <= 0.0 or b3_saved <= b2_saved:
                raise RuntimeError(
                    f"Invalid shipping-amortized bundle savings for {sku_item.get('sku')}: "
                    f"2pk={b2_saved} 3pk={b3_saved}"
                )
        top_bundles = report.get("top_bundle_opportunities", [])
        bundle_count = len(top_bundles)
        if bundle_count < 1:
            raise RuntimeError("Expected at least 1 profit-accretive bundle opportunity on demo close")
        raise_count = int(report.get("raise_candidates", 0))
        hold_count = int(report.get("hold_optimal_count", 0))

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="pricing_optimizer",
        description="Unit-economics SKU pricing, Lerner elasticity & 2-pack/3-pack bundles",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="optimizations/sec",
        notes=(
            f"{sku_count} SKUs ({raise_count} raise, {hold_count} hold), "
            f"break-even/floor/target + Lerner + 2pk/3pk ({bundle_count} bundles)"
        ),
    )


def _bench_landed_cost(*, quick: bool) -> BenchmarkResult:
    """19. Hamilton exact landed-cost apportionment, margin illusion & 4-pt tariff shield."""
    from omni_one.packs.landed_cost import compute_landed_costs, make_demo_landed_shipment

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    demo_shipment = make_demo_landed_shipment(seed=42, shop="Bench Studio")
    item_count = 0
    total_units = 0
    stress_count = 0
    patch_count = 0

    def _run_once() -> None:
        nonlocal item_count, total_units, stress_count, patch_count
        report = compute_landed_costs(**demo_shipment)
        if report.get("apportionment_verified") is not True:
            raise RuntimeError("Landed-cost apportionment_verified was not True")
        if int(report.get("apportionment_residual_cents", -1)) != 0:
            raise RuntimeError(
                f"Non-zero landed-cost apportionment residual: {report.get('apportionment_residual_cents')}"
            )
        items = report.get("items", [])
        item_count = int(report.get("item_count", 0))
        total_units = int(report.get("total_units", 0))
        if item_count != 4 or len(items) != 4 or total_units != 280:
            raise RuntimeError(
                f"Unexpected demo landed-cost shipment counts: items={item_count} units={total_units}"
            )
        shared_cents = int(report.get("total_shared_costs_cents", -1))
        alloc_cents = int(report.get("allocated_shared_costs_cents", -2))
        if shared_cents <= 0 or alloc_cents != shared_cents:
            raise RuntimeError(
                f"Shared cost allocation mismatch: allocated={alloc_cents} != total={shared_cents}"
            )
        if sum(int(it["allocated_shared_cents"]) for it in items) != shared_cents:
            raise RuntimeError("Per-SKU allocated_shared_cents sum did not conserve shared cost pool")
        expected_landed_cents = (
            int(report.get("total_factory_cents", 0))
            + shared_cents
            + int(report.get("total_duty_cents", 0))
        )
        if int(report.get("total_landed_cents", -1)) != expected_landed_cents:
            raise RuntimeError("Landed-cost factory + shared + duty cent identity failed")
        stress_tests = report.get("tariff_stress_tests", [])
        stress_count = len(stress_tests)
        if stress_count != 4:
            raise RuntimeError(f"Expected 4-point tariff stress tests, got {stress_count}")
        shocks = [float(st["tariff_shock_pct"]) for st in stress_tests]
        if shocks != [0.0, 10.0, 25.0, 50.0]:
            raise RuntimeError(f"Unexpected tariff stress shock grid: {shocks}")
        prev_landed = -1
        for st in stress_tests:
            st_landed = int(st["total_landed_cents"])
            if st_landed < prev_landed or len(st.get("items", [])) != item_count:
                raise RuntimeError("Tariff stress test monotonicity or item count check failed")
            prev_landed = st_landed
        patch = report.get("cost_catalog_patch", {})
        patch_count = len(patch)
        if patch_count != item_count:
            raise RuntimeError(f"Expected {item_count}-SKU cost_catalog_patch, got {patch_count}")
        for norm_key, entry in patch.items():
            if float(entry["unit_cost"]) <= float(entry["factory_unit_cost"]):
                raise RuntimeError(f"Landed unit_cost did not exceed factory cost for {norm_key!r}")
            if not str(entry.get("citation", "")).startswith("[landed:"):
                raise RuntimeError(f"Missing landed citation in cost_catalog_patch for {norm_key!r}")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="landed_cost",
        description="Hamilton exact landed-cost apportionment, margin illusion & 4-pt tariff shield",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="shipments/sec",
        notes=(
            f"{item_count} SKUs ({total_units} units), 0c apportionment residual, "
            f"{stress_count}-pt tariff stress, {patch_count}-SKU catalog patch"
        ),
    )


def _bench_dead_stock(*, quick: bool) -> BenchmarkResult:
    """20. Dead-stock aging, carrying-cost bleed & 5-tier markdown liquidation planner."""
    from omni_one.packs.dead_stock import (
        STOCK_CLASSIFICATIONS,
        analyze_dead_stock,
        make_demo_dead_stock_items,
    )

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    demo_items = make_demo_dead_stock_items(seed=42, shop="Bench Studio")
    expected_classes = set(STOCK_CLASSIFICATIONS)
    sku_count = 0
    total_units = 0
    tier_count = 0
    actionable_count = 0

    def _run_once() -> None:
        nonlocal sku_count, total_units, tier_count, actionable_count
        report = analyze_dead_stock(demo_items, shop="Bench Studio")
        if report.get("capital_conservation_verified") is not True:
            raise RuntimeError("Dead-stock capital_conservation_verified was not True")
        skus = report.get("skus", [])
        sku_count = int(report.get("sku_count", 0))
        total_units = int(report.get("total_units_on_hand", 0))
        if sku_count != 6 or len(skus) != 6 or total_units != 658:
            raise RuntimeError(
                f"Unexpected demo dead-stock counts: skus={sku_count} units={total_units}"
            )
        total_trapped_cents = int(report.get("total_trapped_capital_cents", 0))
        if total_trapped_cents <= 0 or sum(int(s["trapped_capital_cents"]) for s in skus) != total_trapped_cents:
            raise RuntimeError("SKU trapped_capital_cents conservation failed")
        by_cls = report.get("by_classification", {})
        if set(by_cls.keys()) != expected_classes:
            raise RuntimeError(f"Unexpected classification buckets: {sorted(by_cls.keys())}")
        if any(int(by_cls[cls]["sku_count"]) < 1 for cls in STOCK_CLASSIFICATIONS):
            raise RuntimeError("Expected all 5 aging classifications populated on demo inventory")
        if (
            sum(int(by_cls[cls]["trapped_capital_cents"]) for cls in STOCK_CLASSIFICATIONS)
            != total_trapped_cents
        ):
            raise RuntimeError("Classification trapped_capital_cents partition conservation failed")
        monthly_bleed = int(report.get("monthly_carrying_bleed_cents", 0))
        annual_bleed = int(report.get("annual_carrying_bleed_cents", 0))
        if monthly_bleed <= 0 or annual_bleed != monthly_bleed * 12:
            raise RuntimeError(
                f"Invalid carrying-cost bleed: monthly={monthly_bleed} annual={annual_bleed}"
            )
        for sku_item in skus:
            ladder = sku_item.get("markdown_ladder", [])
            if len(ladder) != 5:
                raise RuntimeError(
                    f"Expected 5-tier markdown ladder for {sku_item.get('sku')}, got {len(ladder)}"
                )
            discounts = [float(t["discount_pct"]) for t in ladder]
            if discounts != [0.0, 15.0, 25.0, 40.0, 60.0]:
                raise RuntimeError(f"Unexpected markdown tiers for {sku_item.get('sku')}: {discounts}")
        tier_count = len(report.get("parameters", {}).get("markdown_tiers_pct", []))
        actionable_count = len(report.get("liquidation_candidates", []))
        cash_freed = int(report.get("projected_cash_freed_cents", 0))
        carry_avoided = int(report.get("carrying_cost_avoided_cents", 0))
        net_recovery = int(report.get("projected_net_economic_recovery_cents", 0))
        if (
            actionable_count != 4
            or cash_freed <= 0
            or carry_avoided <= 0
            or net_recovery != cash_freed + carry_avoided
        ):
            raise RuntimeError("Liquidation recovery totals failed invariant checks")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="dead_stock",
        description="Dead-stock aging, carrying-cost bleed & 5-tier markdown liquidation planner",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="analyses/sec",
        notes=(
            f"{sku_count} SKUs ({total_units} units), all 5 classes, capital conserved, "
            f"carrying bleed + {tier_count}-tier ladders ({actionable_count} actionable)"
        ),
    )


def _bench_ad_roas(*, quick: bool) -> BenchmarkResult:
    """21. Multi-channel ad-spend POAS, break-even ROAS & zero-sum Hamilton reallocation."""
    from omni_one.packs.ad_roas import (
        AD_VERDICTS,
        analyze_ad_roas,
        make_demo_ad_campaigns,
    )

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    demo_campaigns = make_demo_ad_campaigns(seed=42, shop="Bench Studio")
    expected_verdicts = set(AD_VERDICTS)
    campaign_count = 0
    channel_count = 0
    shifts_out_n = 0
    shifts_in_n = 0
    lift_30d_usd = 0.0

    def _run_once() -> None:
        nonlocal campaign_count, channel_count, shifts_out_n, shifts_in_n, lift_30d_usd
        report = analyze_ad_roas(demo_campaigns, shop="Bench Studio")
        if report.get("budget_conservation_verified") is not True:
            raise RuntimeError("Ad-ROAS budget_conservation_verified was not True")
        campaigns = report.get("campaigns", [])
        campaign_count = int(report.get("campaign_count", 0))
        if campaign_count != 6 or len(campaigns) != 6:
            raise RuntimeError(
                f"Expected 6 demo ad campaigns, got count={campaign_count} len={len(campaigns)}"
            )
        by_verdict = report.get("by_verdict", {})
        if set(by_verdict.keys()) != expected_verdicts:
            raise RuntimeError(f"Unexpected ad-ROAS verdict keys: {sorted(by_verdict.keys())}")
        if any(int(by_verdict[v]["count"]) < 1 for v in AD_VERDICTS):
            raise RuntimeError("Expected all 4 ad-ROAS verdicts populated on demo fixture")
        verdicts_seen = {str(c.get("verdict", "")) for c in campaigns}
        if verdicts_seen != expected_verdicts:
            raise RuntimeError(f"Missing ad-ROAS verdicts in campaign rows: {sorted(verdicts_seen)}")
        if sum(int(by_verdict[v]["count"]) for v in AD_VERDICTS) != campaign_count:
            raise RuntimeError("Ad-ROAS verdict count partition conservation failed")
        plan = report.get("reallocation_plan", {})
        if (
            plan.get("mode") != "zero_sum_reallocation"
            or plan.get("budget_conservation_verified") is not True
        ):
            raise RuntimeError(f"Expected verified zero_sum_reallocation plan, got {plan.get('mode')!r}")
        shifts_out = plan.get("shifts_out", [])
        shifts_in = plan.get("shifts_in", [])
        shifts_out_n = len(shifts_out)
        shifts_in_n = len(shifts_in)
        sum_out = int(plan.get("sum_shifts_out_cents", -1))
        sum_in = int(plan.get("sum_shifts_in_cents", -2))
        reallocated = int(plan.get("reallocated_budget_cents", -3))
        cash_retained = int(plan.get("cash_retained_cents", -1))
        if (
            shifts_out_n < 1
            or shifts_in_n < 1
            or sum_out <= 0
            or sum_in != sum_out
            or reallocated != sum_out
            or cash_retained != 0
        ):
            raise RuntimeError(
                "Zero-sum Hamilton reallocation invariant failed: "
                f"out={sum_out}c in={sum_in}c realloc={reallocated}c retained={cash_retained}c"
            )
        if (
            sum(int(s["shift_cents"]) for s in shifts_out) != sum_out
            or sum(int(s["shift_cents"]) for s in shifts_in) != sum_in
        ):
            raise RuntimeError("Hamilton shift_cents sums diverged from reallocation totals")
        period_lift_cents = int(plan.get("projected_period_profit_lift_cents", 0))
        lift_30d_cents = int(plan.get("projected_30d_profit_lift_cents", 0))
        lift_30d_usd = float(report.get("projected_30d_profit_lift_usd", 0.0))
        if period_lift_cents <= 0 or lift_30d_cents <= 0 or lift_30d_usd <= 0.0:
            raise RuntimeError(
                f"Expected positive 30d ad-ROAS profit lift, got {lift_30d_cents}c / ${lift_30d_usd}"
            )
        channel_count = len(report.get("by_channel", {}))

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="ad_roas",
        description="Multi-channel ad-spend POAS, break-even ROAS & zero-sum Hamilton reallocation",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="analyses/sec",
        notes=(
            f"{campaign_count} campaigns ({channel_count} channels), all 4 verdicts, "
            f"0c Hamilton drift ({shifts_out_n} out -> {shifts_in_n} in), +${lift_30d_usd:,.2f}/30d lift"
        ),
    )


def _bench_cfo_orchestrator(*, quick: bool) -> BenchmarkResult:
    """22. 10-engine Autonomous CFO brief + RFC-6962 Merkle seal + strict-CSP HTML + verify."""
    from omni_one.core.proof import verify_merkle_proof
    from omni_one.packs.cfo_orchestrator import (
        CFO_HTML_CSP,
        build_cfo_brief,
        verify_cfo_brief,
    )

    warmups = 1 if quick else 2
    rounds = 3 if quick else 10
    engine_count = 0
    proofs_verified = 0
    checks_passed = 0
    action_count = 0
    html_bytes = 0

    def _run_once() -> None:
        nonlocal engine_count, proofs_verified, checks_passed, action_count, html_bytes
        brief = build_cfo_brief(demo=True, seed=42, shop="Bench Studio", include_html=True)
        verification = verify_cfo_brief(brief)
        if not verification.get("verified") or verification.get("failed_checks"):
            raise RuntimeError(f"CFO brief verification failed: {verification.get('summary')}")
        engines = brief.get("engines", {})
        commitments = brief.get("engine_commitments", [])
        engine_count = int(brief.get("engine_count", 0))
        if engine_count != 10 or len(engines) != 10 or len(commitments) != 10:
            raise RuntimeError(
                f"Expected 10 orchestrated CFO engines, got count={engine_count} "
                f"engines={len(engines)} commitments={len(commitments)}"
            )
        merkle_root_hex = str(brief.get("cfo_brief_merkle_root", ""))
        if len(merkle_root_hex) != 64 or verification.get("cfo_brief_merkle_root") != merkle_root_hex:
            raise RuntimeError("Invalid or mismatched 64-hex cfo_brief_merkle_root")
        proofs_verified = 0
        for comm in commitments:
            if not verify_merkle_proof(
                str(comm["leaf_hash"]),
                list(comm["merkle_proof"]),
                merkle_root_hex,
            ):
                raise RuntimeError(
                    f"CFO engine Merkle inclusion proof failed for {comm.get('engine')!r}"
                )
            proofs_verified += 1
        if proofs_verified != 10:
            raise RuntimeError(f"Expected 10/10 inclusion proofs verified, got {proofs_verified}")
        if brief.get("impact_conservation_verified") is not True:
            raise RuntimeError("CFO brief impact_conservation_verified was not True")
        actions = brief.get("priority_actions", [])
        action_count = len(actions)
        total_impact_cents = int(brief.get("total_30d_impact_cents", -1))
        if (
            action_count < 1
            or total_impact_cents <= 0
            or sum(int(a["impact_30d_cents"]) for a in actions) != total_impact_cents
        ):
            raise RuntimeError("CFO brief priority_actions cent conservation failed")
        html_doc = str(brief.get("html_brief", ""))
        html_bytes = len(html_doc.encode("utf-8"))
        if (
            not html_doc.startswith("<!DOCTYPE html>")
            or CFO_HTML_CSP not in html_doc
            or "<svg" not in html_doc
            or merkle_root_hex not in html_doc
        ):
            raise RuntimeError(f"CFO brief HTML violated contract (bytes={html_bytes})")
        if "http://" in html_doc or "https://" in html_doc or "<script" in html_doc.lower():
            raise RuntimeError("CFO brief HTML violated zero-CDN / zero-script CSP guarantee")
        checks_passed = len(verification.get("checks", []))

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="cfo_orchestrator",
        description="10-engine Autonomous CFO brief + RFC-6962 Merkle seal + strict-CSP HTML + verify",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="briefs/sec",
        notes=(
            f"{engine_count} engines, cfo_brief_merkle_root ({proofs_verified}/{engine_count} proofs), "
            f"{checks_passed}/{checks_passed} verify, {action_count} actions conserved, "
            f"HTML ({html_bytes:,} B, strict CSP, zero CDN)"
        ),
    )


def _bench_subscription_metrics(*, quick: bool) -> BenchmarkResult:
    """23. Subscription MRR/ARR waterfall, NRR/GRR retention, dunning queue & terminal render."""
    from omni_one.packs.subscription_metrics import (
        analyze_subscriptions,
        make_demo_subscription_ledger,
        render_subscriptions_terminal,
    )

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    record_count = 0
    plan_count = 0
    dunning_count = 0
    nrr_pct = 0.0
    grr_pct = 0.0
    terminal_bytes = 0

    def _run_once() -> None:
        nonlocal record_count, plan_count, dunning_count, nrr_pct, grr_pct, terminal_bytes
        ledger = make_demo_subscription_ledger(seed=42, shop="Bench Studio")
        report = analyze_subscriptions(ledger, shop="Bench Studio")
        if report.get("mrr_conservation_verified") is not True:
            raise RuntimeError("Subscription mrr_conservation_verified was not True")
        ending_mrr_cents = int(report.get("ending_mrr_cents", -1))
        arr_cents = int(report.get("arr_cents", -1))
        if ending_mrr_cents != 106600:
            raise RuntimeError(f"Unexpected ending_mrr_cents: {ending_mrr_cents} != 106600")
        if arr_cents != 1279200:
            raise RuntimeError(f"Unexpected arr_cents: {arr_cents} != 1279200")
        waterfall = report.get("waterfall", {})
        if waterfall.get("mrr_conservation_verified") is not True:
            raise RuntimeError("Subscription waterfall mrr_conservation_verified was not True")
        reconciled_cents = (
            int(report.get("starting_mrr_cents", 0))
            + int(report.get("new_mrr_cents", 0))
            + int(report.get("expansion_mrr_cents", 0))
            + int(report.get("reactivation_mrr_cents", 0))
            - int(report.get("contraction_mrr_cents", 0))
            - int(report.get("churned_mrr_cents", 0))
        )
        if reconciled_cents != ending_mrr_cents:
            raise RuntimeError(
                f"MRR waterfall identity failed: reconciled={reconciled_cents} != ending={ending_mrr_cents}"
            )
        grr_pct = float(report.get("grr_pct", -1.0))
        nrr_pct = float(report.get("nrr_pct", -1.0))
        if not (0.0 <= grr_pct <= 100.0) or grr_pct > nrr_pct:
            raise RuntimeError(f"Invalid retention bounds: GRR={grr_pct} NRR={nrr_pct}")
        record_count = int(report.get("record_count", 0))
        plan_count = len(report.get("by_plan", []))
        dunning_queue = report.get("dunning_recovery_queue", [])
        dunning_count = len(dunning_queue)
        if record_count != 15 or plan_count != 3 or dunning_count != 3:
            raise RuntimeError(
                f"Unexpected subscription demo counts: records={record_count} plans={plan_count} dunning={dunning_count}"
            )
        terminal = render_subscriptions_terminal(report)
        terminal_bytes = len(terminal.encode("utf-8"))
        if (
            "OMNI-ONE SUBSCRIPTION & RECURRING REVENUE ENGINE" not in terminal
            or "VERIFIED (0c drift)" not in terminal
            or "$1,066.00" not in terminal
            or "$12,792.00" not in terminal
        ):
            raise RuntimeError(f"Subscription terminal render violated contract (bytes={terminal_bytes})")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="subscription_metrics",
        description="Subscription MRR/ARR waterfall, NRR/GRR retention & dunning recovery",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="analyses/sec",
        notes=(
            f"{record_count} accounts ({plan_count} plans), 0c MRR drift ($1,066.00 MRR / $12,792.00 ARR), "
            f"NRR {nrr_pct:.2f}% / GRR {grr_pct:.2f}%, {dunning_count} dunning, terminal ({terminal_bytes:,} B)"
        ),
    )


def _bench_nexus_monitor(*, quick: bool) -> BenchmarkResult:
    """24. US 50-state (+DC) Wayfair economic sales-tax nexus audit, exposure & terminal render."""
    from omni_one.packs.nexus_monitor import (
        audit_economic_nexus,
        make_demo_nexus_orders,
        render_nexus_terminal,
    )

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    jurisdiction_count = 0
    active_states = 0
    total_orders = 0
    triggered_count = 0
    approaching_count = 0
    terminal_bytes = 0

    def _run_once() -> None:
        nonlocal jurisdiction_count, active_states, total_orders
        nonlocal triggered_count, approaching_count, terminal_bytes
        orders = make_demo_nexus_orders(seed=42, shop="Bench Studio")
        report = audit_economic_nexus(orders, shop="Bench Studio")
        if report.get("sales_conservation_verified") is not True:
            raise RuntimeError("Nexus sales_conservation_verified was not True")
        if int(report.get("sales_residual_cents", -1)) != 0:
            raise RuntimeError(f"Non-zero nexus sales_residual_cents: {report.get('sales_residual_cents')}")
        jurisdiction_count = int(report.get("jurisdiction_count", 0))
        if jurisdiction_count != 51:
            raise RuntimeError(f"Expected 51 US jurisdictions, got {jurisdiction_count}")
        triggered_count = int(report.get("triggered_count", -1))
        if triggered_count != 2:
            raise RuntimeError(f"Expected 2 triggered nexus states, got {triggered_count}")
        exposure_cents = int(report.get("total_estimated_exposure_cents", -1))
        if exposure_cents != 1479168:
            raise RuntimeError(
                f"Unexpected total_estimated_exposure_cents: {exposure_cents} != 1479168"
            )
        if report.get("overall_status") != "ACTION_REQUIRED":
            raise RuntimeError(f"Unexpected nexus overall_status: {report.get('overall_status')}")
        if report.get("triggered_states") != ["FL", "GA"]:
            raise RuntimeError(f"Unexpected triggered_states: {report.get('triggered_states')}")
        active_states = int(report.get("active_state_count", 0))
        total_orders = int(report.get("total_orders", 0))
        approaching_count = int(report.get("approaching_count", 0))
        states = report.get("states", [])
        mapped_sum = sum(int(s["gross_sales_cents"]) for s in states)
        unmapped_cents = int(report.get("unmapped_sales_cents", 0))
        if mapped_sum + unmapped_cents != int(report.get("total_gross_sales_cents", -1)):
            raise RuntimeError("Nexus per-state gross_sales_cents conservation failed")
        if len(report.get("registration_queue", [])) != triggered_count + approaching_count:
            raise RuntimeError("Nexus registration_queue length mismatch")
        terminal = render_nexus_terminal(report)
        terminal_bytes = len(terminal.encode("utf-8"))
        if (
            "OMNI-ONE US 50-STATE (+DC) ECONOMIC NEXUS MONITOR" not in terminal
            or "VERIFIED (0c residual)" not in terminal
            or "$14,791.68" not in terminal
        ):
            raise RuntimeError(f"Nexus terminal render violated contract (bytes={terminal_bytes})")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="nexus_monitor",
        description="US 50-state (+DC) Wayfair economic sales-tax nexus audit & exposure queue",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="audits/sec",
        notes=(
            f"{jurisdiction_count} jurisdictions ({active_states} active, {total_orders:,} orders), "
            f"0c sales drift, {triggered_count} triggered / {approaching_count} approaching, "
            f"$14,791.68 exposure, terminal ({terminal_bytes:,} B)"
        ),
    )


def _bench_payout_reconciler(*, quick: bool) -> BenchmarkResult:
    """25. Multi-processor payout <-> bank settlement reconciliation, clearing journal & terminal render."""
    from omni_one.packs.payout_reconciler import (
        make_demo_payout_dataset,
        reconcile_payouts,
        render_payouts_terminal,
    )

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    batch_count = 0
    processor_count = 0
    journal_entries = 0
    exception_count = 0
    terminal_bytes = 0

    def _run_once() -> None:
        nonlocal batch_count, processor_count, journal_entries, exception_count, terminal_bytes
        dataset = make_demo_payout_dataset(seed=42, shop="Bench Studio")
        report = reconcile_payouts(dataset, shop="Bench Studio")
        if report.get("reconciliation_conservation_verified") is not True:
            raise RuntimeError("Payout reconciliation_conservation_verified was not True")
        if report.get("clearing_journal_balanced") is not True:
            raise RuntimeError("Payout clearing_journal_balanced was not True")
        expected_cents = int(report.get("total_expected_payout_cents", -1))
        if expected_cents != 1959556:
            raise RuntimeError(f"Unexpected total_expected_payout_cents: {expected_cents} != 1959556")
        deposited_cents = int(report.get("total_bank_deposited_cents", -1))
        if deposited_cents != 1655191:
            raise RuntimeError(f"Unexpected total_bank_deposited_cents: {deposited_cents} != 1655191")
        net_variance_cents = int(report.get("net_variance_cents", 0))
        if net_variance_cents != deposited_cents - expected_cents or net_variance_cents != -304365:
            raise RuntimeError(f"Unexpected net_variance_cents: {net_variance_cents} != -304365")
        if report.get("status") != "DISCREPANCY_FOUND":
            raise RuntimeError(f"Unexpected payout status: {report.get('status')}")
        journal = report.get("clearing_journal", {})
        if (
            journal.get("balanced") is not True
            or int(journal.get("imbalance_cents", -1)) != 0
            or int(journal.get("debits_cents", -1)) != int(journal.get("credits_cents", -2))
        ):
            raise RuntimeError("Payout clearing journal balance invariant failed")
        batch_count = int(report.get("batch_count", 0))
        processor_count = len(report.get("by_processor", []))
        journal_entries = int(journal.get("entry_count", 0))
        exception_count = len(report.get("exception_queue", []))
        if (
            batch_count != 5
            or processor_count != 4
            or int(report.get("matched_count", -1)) != 3
            or int(report.get("short_paid_count", -1)) != 1
            or int(report.get("in_transit_count", -1)) != 1
            or int(report.get("unmatched_deposit_count", -1)) != 1
            or exception_count != 4
        ):
            raise RuntimeError(
                f"Unexpected payout demo counts: batches={batch_count} procs={processor_count} "
                f"exceptions={exception_count}"
            )
        terminal = render_payouts_terminal(report)
        terminal_bytes = len(terminal.encode("utf-8"))
        if (
            "OMNI-ONE MULTI-PROCESSOR PAYOUT & BANK SETTLEMENT RECONCILER" not in terminal
            or "VERIFIED (0c drift)" not in terminal
            or "BALANCED" not in terminal
            or "$19,595.56" not in terminal
            or "$16,551.91" not in terminal
        ):
            raise RuntimeError(f"Payout terminal render violated contract (bytes={terminal_bytes})")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="payout_reconciler",
        description="Multi-processor payout <-> bank settlement reconciliation & balanced clearing journal",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="reconciliations/sec",
        notes=(
            f"{batch_count} batches ({processor_count} processors), 0c drift "
            f"($19,595.56 expected / $16,551.91 bank), balanced journal ({journal_entries} lines), "
            f"{exception_count} exceptions, terminal ({terminal_bytes:,} B)"
        ),
    )


def _bench_chargeback_shield(*, quick: bool) -> BenchmarkResult:
    """26. Visa VAMP / Mastercard ECP chargeback & privacy-safe return-fraud defense + terminal render."""
    from omni_one.packs.chargeback_shield import (
        audit_chargeback_shield,
        make_demo_chargeback_events,
        render_chargeback_terminal,
    )

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    total_orders = 0
    chargeback_count = 0
    return_count = 0
    dispute_rate_bps = 0
    visa_status = ""
    mc_status = ""
    terminal_bytes = 0

    def _run_once() -> None:
        nonlocal total_orders, chargeback_count, return_count
        nonlocal dispute_rate_bps, visa_status, mc_status, terminal_bytes
        events = make_demo_chargeback_events(seed=42, shop="Bench Studio")
        report = audit_chargeback_shield(events, shop="Bench Studio")
        if report.get("loss_conservation_verified") is not True:
            raise RuntimeError("Chargeback loss_conservation_verified was not True")
        if report.get("pii_redacted") is not True:
            raise RuntimeError("Chargeback pii_redacted was not True")
        dispute_rate_bps = int(report.get("dispute_rate_bps", -1))
        if dispute_rate_bps != 114:
            raise RuntimeError(f"Unexpected dispute_rate_bps: {dispute_rate_bps} != 114")
        total_combined_loss_cents = int(report.get("total_combined_loss_cents", -1))
        if total_combined_loss_cents != 158400:
            raise RuntimeError(
                f"Unexpected total_combined_loss_cents: {total_combined_loss_cents} != 158400"
            )
        visa_status = str(report.get("visa_vamp_status", ""))
        if visa_status != "BREACH":
            raise RuntimeError(f"Unexpected visa_vamp_status: {visa_status!r} != 'BREACH'")
        mc_status = str(report.get("mastercard_ecp_status", ""))
        if mc_status != "BREACH" or report.get("overall_status") != "NETWORK_BREACH":
            raise RuntimeError(
                f"Unexpected network statuses: mc={mc_status!r} overall={report.get('overall_status')!r}"
            )
        conserved_cents = (
            int(report.get("return_amount_cents", 0))
            + int(report.get("chargeback_principal_cents", 0))
            + int(report.get("chargeback_fee_cents", 0))
        )
        if conserved_cents != total_combined_loss_cents:
            raise RuntimeError(
                f"Chargeback loss conservation failed: {conserved_cents} != {total_combined_loss_cents}"
            )
        total_orders = int(report.get("total_orders", 0))
        chargeback_count = int(report.get("chargeback_count", 0))
        return_count = int(report.get("return_count", 0))
        if (
            total_orders != 350
            or chargeback_count != 4
            or return_count != 9
            or int(report.get("open_chargeback_count", -1)) != 3
            or int(report.get("recoverable_open_cents", -1)) != 54000
        ):
            raise RuntimeError(
                f"Unexpected chargeback demo counts: orders={total_orders} "
                f"chargebacks={chargeback_count} returns={return_count}"
            )
        terminal = render_chargeback_terminal(report)
        terminal_bytes = len(terminal.encode("utf-8"))
        if (
            "OMNI-ONE CHARGEBACK VAMP/ECP & RETURN-FRAUD SHIELD" not in terminal
            or "VERIFIED (0c drift)" not in terminal
            or "PII REDACTED (SHA-256)" not in terminal
            or "$1,584.00" not in terminal
            or "114 bps" not in terminal
            or "@" in terminal
        ):
            raise RuntimeError(f"Chargeback terminal render violated contract (bytes={terminal_bytes})")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="chargeback_shield",
        description="Visa VAMP / Mastercard ECP chargeback compliance & privacy-safe return-fraud shield",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="audits/sec",
        notes=(
            f"{total_orders} orders / {chargeback_count} disputes ({dispute_rate_bps} bps) / {return_count} returns, "
            f"Visa VAMP {visa_status} / MC ECP {mc_status}, 0c loss drift ($1,584.00), PII redacted, "
            f"terminal ({terminal_bytes:,} B)"
        ),
    )


def _bench_financial_statements(*, quick: bool) -> BenchmarkResult:
    """27. GAAP 3-statement financial package (P&L, BS, ASC 230 CF) + strict-CSP HTML & terminal render."""
    from omni_one.packs.financial_statements import (
        STATEMENTS_HTML_CSP,
        build_financial_statements,
        make_demo_financial_period,
        render_financial_statements_terminal,
    )

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    tie_out_checks = 0
    html_bytes = 0
    terminal_bytes = 0

    def _run_once() -> None:
        nonlocal tie_out_checks, html_bytes, terminal_bytes
        period = make_demo_financial_period(seed=42, shop="Bench Studio")
        report = build_financial_statements(period, include_html=True, shop="Bench Studio")
        if report.get("three_statement_tied_out") is not True:
            raise RuntimeError("Financial statements three_statement_tied_out was not True")
        if report.get("balance_sheet_balanced") is not True:
            raise RuntimeError("Financial statements balance_sheet_balanced was not True")
        if (
            report.get("cash_flow_reconciled") is not True
            or report.get("retained_earnings_reconciled") is not True
        ):
            raise RuntimeError("Financial statements cash-flow or retained-earnings reconciliation failed")
        income_statement = report.get("income_statement", {})
        balance_sheet = report.get("balance_sheet", {})
        cash_flow = report.get("cash_flow_statement", {})
        net_income_cents = int(income_statement.get("net_income_cents", -1))
        if net_income_cents != 5662760:
            raise RuntimeError(f"Unexpected net_income_cents: {net_income_cents} != 5662760")
        total_assets_cents = int(balance_sheet.get("total_assets_cents", -1))
        if total_assets_cents != 46736000:
            raise RuntimeError(f"Unexpected total_assets_cents: {total_assets_cents} != 46736000")
        if int(balance_sheet.get("total_liabilities_and_equity_cents", -1)) != total_assets_cents:
            raise RuntimeError("Balance sheet identity Assets == Liabilities + Equity failed")
        if (
            int(cash_flow.get("ending_cash_cents", -1)) != int(balance_sheet.get("cash_cents", -2))
            or int(cash_flow.get("ending_cash_cents", -1)) != 16836000
        ):
            raise RuntimeError("Cash flow ending cash failed to reconcile to balance sheet cash")
        tie_out = report.get("tie_out", {})
        checks = tie_out.get("checks", [])
        tie_out_checks = len(checks)
        if tie_out_checks != 4 or not all(
            c.get("passed") is True and int(c.get("imbalance_cents", -1)) == 0 for c in checks
        ):
            raise RuntimeError(f"Expected 4/4 0c GAAP tie-out checks, got {tie_out_checks}")
        html_report = str(report.get("html_report", ""))
        if len(html_report) <= 5000:
            raise RuntimeError(f"Expected len(html_report) > 5000, got {len(html_report)}")
        html_bytes = len(html_report.encode("utf-8"))
        if (
            not html_report.startswith("<!DOCTYPE html>")
            or STATEMENTS_HTML_CSP not in html_report
            or "http://" in html_report
            or "https://" in html_report
            or "<script" in html_report.lower()
        ):
            raise RuntimeError(f"Financial statements HTML violated strict-CSP contract (bytes={html_bytes})")
        terminal = render_financial_statements_terminal(report)
        terminal_bytes = len(terminal.encode("utf-8"))
        if (
            "OMNI-ONE GAAP 3-STATEMENT FINANCIAL PACKAGE" not in terminal
            or "4-WAY GAAP TIE-OUT VERIFIED (0c)" not in terminal
            or "$56,627.60" not in terminal
            or "$467,360.00" not in terminal
        ):
            raise RuntimeError(
                f"Financial statements terminal render violated contract (bytes={terminal_bytes})"
            )

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="financial_statements",
        description="GAAP 3-statement package (P&L, BS, ASC 230 CF), 4-way 0c tie-out & strict-CSP HTML lender pack",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="packages/sec",
        notes=(
            f"{tie_out_checks}/{tie_out_checks} 0c GAAP tie-out (NI $56,627.60 / Assets $467,360.00 / Cash $168,360.00), "
            f"HTML ({html_bytes:,} B, strict CSP, zero CDN), terminal ({terminal_bytes:,} B)"
        ),
    )


def _bench_warehouse_rebalancer(*, quick: bool) -> BenchmarkResult:
    """28. Multi-warehouse statistical safety stock, greedy min-cost transfer planner & terminal render."""
    from omni_one.packs.warehouse_rebalancer import (
        make_demo_warehouse_network,
        plan_warehouse_rebalance,
        render_rebalance_terminal,
    )

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    node_count = 0
    sku_count = 0
    cell_count = 0
    transfer_count = 0
    total_units_transferred = 0
    roi_multiple = 0.0
    terminal_bytes = 0

    def _run_once() -> None:
        nonlocal node_count, sku_count, cell_count, transfer_count
        nonlocal total_units_transferred, roi_multiple, terminal_bytes
        network = make_demo_warehouse_network(seed=42, shop="Bench Studio")
        report = plan_warehouse_rebalance(network, shop="Bench Studio")
        if report.get("unit_conservation_verified") is not True:
            raise RuntimeError("Warehouse rebalancer unit_conservation_verified was not True")
        if report.get("financial_conservation_verified") is not True:
            raise RuntimeError("Warehouse rebalancer financial_conservation_verified was not True")
        total_units_transferred = int(report.get("total_units_transferred", -1))
        if total_units_transferred != 1350:
            raise RuntimeError(
                f"Unexpected total_units_transferred: {total_units_transferred} != 1350"
            )
        total_net_roi_cents = int(report.get("total_net_roi_cents", -1))
        if total_net_roi_cents != 3260200:
            raise RuntimeError(
                f"Unexpected total_net_roi_cents: {total_net_roi_cents} != 3260200"
            )
        transfer_count = int(report.get("transfer_count", -1))
        if transfer_count != 5:
            raise RuntimeError(f"Unexpected transfer_count: {transfer_count} != 5")
        if report.get("status") != "REBALANCE_RECOMMENDED":
            raise RuntimeError(f"Unexpected rebalance status: {report.get('status')!r}")
        node_count = int(report.get("node_count", 0))
        sku_count = int(report.get("sku_count", 0))
        cell_count = int(report.get("cell_count", 0))
        if (
            node_count != 4
            or sku_count != 4
            or cell_count != 16
            or int(report.get("critical_stockout_count", -1)) != 4
            or int(report.get("after_critical_stockout_count", -1)) != 0
            or int(report.get("uncovered_deficit_units", -1)) != 0
        ):
            raise RuntimeError(
                f"Unexpected rebalance demo counts: nodes={node_count} skus={sku_count} cells={cell_count}"
            )
        avoided_cents = int(report.get("total_avoided_profit_cents", -1))
        cost_cents = int(report.get("total_transfer_cost_cents", -1))
        if (
            avoided_cents - cost_cents != total_net_roi_cents
            or avoided_cents != 3430000
            or cost_cents != 169800
        ):
            raise RuntimeError(
                f"Rebalance financial conservation mismatch: avoided={avoided_cents} "
                f"cost={cost_cents} net={total_net_roi_cents}"
            )
        transfers = report.get("transfer_orders", [])
        if (
            len(transfers) != transfer_count
            or sum(int(t["qty"]) for t in transfers) != total_units_transferred
        ):
            raise RuntimeError("Transfer orders length or unit sum conservation failed")
        roi_multiple = float(report.get("blended_roi_multiple", 0.0))
        terminal = render_rebalance_terminal(report)
        terminal_bytes = len(terminal.encode("utf-8"))
        if (
            "OMNI-ONE MULTI-WAREHOUSE INVENTORY REBALANCER" not in terminal
            or "Units=VERIFIED (0 drift)" not in terminal
            or "Financials=VERIFIED (0c drift)" not in terminal
            or "1,350 units" not in terminal
            or "$32,602.00" not in terminal
        ):
            raise RuntimeError(
                f"Warehouse rebalancer terminal render violated contract (bytes={terminal_bytes})"
            )

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="warehouse_rebalancer",
        description="Multi-warehouse statistical safety stock, min-cost positive-ROI transfer planner & conservation",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="plans/sec",
        notes=(
            f"{node_count} nodes / {sku_count} SKUs ({cell_count} cells), 4->0 critical stockouts, "
            f"{transfer_count} transfers ({total_units_transferred:,} u, 0 drift), "
            f"$32,602.00 net ROI ({roi_multiple:.2f}x), terminal ({terminal_bytes:,} B)"
        ),
    )


def _bench_ar_aging(*, quick: bool) -> BenchmarkResult:
    """29. B2B wholesale AR aging, DSO, ASC 326 CECL allowance & credit-hold shield + terminal render."""
    from omni_one.packs.ar_aging import (
        audit_ar_aging,
        make_demo_ar_ledger,
        render_ar_aging_terminal,
    )

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    account_count = 0
    open_invoice_count = 0
    past_due_invoice_count = 0
    blocked_account_count = 0
    dso_days = 0.0
    terminal_bytes = 0

    def _run_once() -> None:
        nonlocal account_count, open_invoice_count, past_due_invoice_count
        nonlocal blocked_account_count, dso_days, terminal_bytes
        ledger = make_demo_ar_ledger(seed=42, shop="Bench Studio")
        report = audit_ar_aging(ledger, shop="Bench Studio")
        if report.get("ar_conservation_verified") is not True:
            raise RuntimeError("AR aging ar_conservation_verified was not True")
        if report.get("allowance_conservation_verified") is not True:
            raise RuntimeError("AR aging allowance_conservation_verified was not True")
        total_open_ar_cents = int(report.get("total_open_ar_cents", -1))
        if total_open_ar_cents != 5180000:
            raise RuntimeError(
                f"Unexpected total_open_ar_cents: {total_open_ar_cents} != 5180000"
            )
        bad_debt_allowance_cents = int(report.get("bad_debt_allowance_cents", -1))
        if bad_debt_allowance_cents != 485275:
            raise RuntimeError(
                f"Unexpected bad_debt_allowance_cents: {bad_debt_allowance_cents} != 485275"
            )
        net_realizable_ar_cents = int(report.get("net_realizable_ar_cents", -1))
        if net_realizable_ar_cents != 4694725:
            raise RuntimeError(
                f"Unexpected net_realizable_ar_cents: {net_realizable_ar_cents} != 4694725"
            )
        if total_open_ar_cents - bad_debt_allowance_cents != net_realizable_ar_cents:
            raise RuntimeError(
                f"AR net realizable identity mismatch: {total_open_ar_cents} - "
                f"{bad_debt_allowance_cents} != {net_realizable_ar_cents}"
            )
        if report.get("status") != "CREDIT_RISK_ALERT":
            raise RuntimeError(f"Unexpected AR aging status: {report.get('status')!r}")
        account_count = int(report.get("account_count", 0))
        open_invoice_count = int(report.get("open_invoice_count", 0))
        past_due_invoice_count = int(report.get("past_due_invoice_count", 0))
        blocked_account_count = int(report.get("blocked_account_count", 0))
        buckets = report.get("buckets", [])
        if (
            account_count != 6
            or open_invoice_count != 10
            or past_due_invoice_count != 5
            or blocked_account_count != 3
            or len(buckets) != 5
            or sum(int(b["amount_cents"]) for b in buckets) != total_open_ar_cents
            or sum(int(b["cecl_allowance_cents"]) for b in buckets) != bad_debt_allowance_cents
        ):
            raise RuntimeError(
                f"Unexpected AR aging demo counts: accounts={account_count} "
                f"open_invoices={open_invoice_count} blocked={blocked_account_count}"
            )
        dso_val = report.get("dso_days")
        if dso_val is None:
            raise RuntimeError("Expected numeric dso_days on demo AR ledger")
        dso_days = float(dso_val)
        if abs(dso_days - 32.4) > 1e-6:
            raise RuntimeError(f"Unexpected dso_days: {dso_days} != 32.4")
        terminal = render_ar_aging_terminal(report)
        terminal_bytes = len(terminal.encode("utf-8"))
        if (
            "OMNI-ONE B2B WHOLESALE AR AGING, DSO & CECL CREDIT SHIELD" not in terminal
            or "AR VERIFIED (0c drift)" not in terminal
            or "CECL Allowance VERIFIED (0c drift)" not in terminal
            or "$51,800.00" not in terminal
            or "$4,852.75" not in terminal
            or "$46,947.25" not in terminal
        ):
            raise RuntimeError(
                f"AR aging terminal render violated contract (bytes={terminal_bytes})"
            )

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="ar_aging",
        description="B2B wholesale AR aging, DSO, ASC 326 CECL bad-debt allowance & credit-hold shield",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="audits/sec",
        notes=(
            f"{account_count} accounts / {open_invoice_count} invoices (5 GAAP buckets), "
            f"0c AR/CECL drift ($51,800.00 open / $4,852.75 CECL / $46,947.25 net), "
            f"DSO {dso_days:.1f}d, {blocked_account_count} credit holds, "
            f"{past_due_invoice_count} collections, terminal ({terminal_bytes:,} B)"
        ),
    )


def _bench_promo_auditor(*, quick: bool) -> BenchmarkResult:
    """30. Promo, coupon leak & discount-stacking margin-erosion auditor + terminal render."""
    from omni_one.packs.promo_auditor import (
        audit_promo_margins,
        make_demo_promo_orders,
        render_promo_terminal,
    )

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    total_orders = 0
    promo_order_count = 0
    stacked_order_count = 0
    negative_margin_order_count = 0
    code_count = 0
    action_count = 0
    terminal_bytes = 0

    def _run_once() -> None:
        nonlocal total_orders, promo_order_count, stacked_order_count
        nonlocal negative_margin_order_count, code_count, action_count, terminal_bytes
        orders = make_demo_promo_orders(seed=42, shop="Bench Studio")
        report = audit_promo_margins(orders, shop="Bench Studio")
        if report.get("discount_conservation_verified") is not True:
            raise RuntimeError("Promo auditor discount_conservation_verified was not True")
        if report.get("profit_conservation_verified") is not True:
            raise RuntimeError("Promo auditor profit_conservation_verified was not True")
        total_discount_cents = int(report.get("total_discount_cents", -1))
        if total_discount_cents != 60075:
            raise RuntimeError(
                f"Unexpected total_discount_cents: {total_discount_cents} != 60075"
            )
        negative_margin_bleed_cents = int(report.get("negative_margin_bleed_cents", -1))
        if negative_margin_bleed_cents != 11375:
            raise RuntimeError(
                f"Unexpected negative_margin_bleed_cents: {negative_margin_bleed_cents} != 11375"
            )
        projected_30d_margin_saved_cents = int(
            report.get("projected_30d_margin_saved_cents", -1)
        )
        if projected_30d_margin_saved_cents != 76393:
            raise RuntimeError(
                "Unexpected projected_30d_margin_saved_cents: "
                f"{projected_30d_margin_saved_cents} != 76393"
            )
        if (
            int(report.get("discount_conservation_residual_cents", -1)) != 0
            or int(report.get("profit_conservation_residual_cents", -1)) != 0
        ):
            raise RuntimeError("Promo auditor conservation residuals were non-zero")
        if report.get("status") != "MARGIN_BLEED_ALERT":
            raise RuntimeError(f"Unexpected promo auditor status: {report.get('status')!r}")
        total_orders = int(report.get("total_orders", 0))
        promo_order_count = int(report.get("promo_order_count", 0))
        stacked_order_count = int(report.get("stacked_order_count", 0))
        negative_margin_order_count = int(report.get("negative_margin_order_count", 0))
        by_code = report.get("by_code", [])
        action_queue = report.get("action_queue", [])
        code_count = len(by_code)
        action_count = len(action_queue)
        if (
            total_orders != 19
            or promo_order_count != 15
            or stacked_order_count != 3
            or negative_margin_order_count != 9
            or code_count != 5
            or action_count != 3
            or sum(int(c["discount_cents"]) for c in by_code) != total_discount_cents
        ):
            raise RuntimeError(
                f"Unexpected promo auditor demo counts: orders={total_orders} "
                f"promo={promo_order_count} stacked={stacked_order_count} codes={code_count}"
            )
        terminal = render_promo_terminal(report)
        terminal_bytes = len(terminal.encode("utf-8"))
        if (
            "OMNI-ONE PROMO, COUPON & DISCOUNT-STACKING MARGIN AUDITOR" not in terminal
            or "Discount VERIFIED (0c drift)" not in terminal
            or "Profit VERIFIED (0c drift)" not in terminal
            or "$600.75" not in terminal
            or "$113.75" not in terminal
            or "$763.93" not in terminal
        ):
            raise RuntimeError(
                f"Promo auditor terminal render violated contract (bytes={terminal_bytes})"
            )

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="promo_auditor",
        description="Promo, coupon leak & discount-stacking margin-erosion auditor (Hamilton 0c conservation)",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="audits/sec",
        notes=(
            f"{total_orders} orders ({promo_order_count} promo / {stacked_order_count} stacked / "
            f"{negative_margin_order_count} neg-margin), {code_count} codes, 0c Hamilton drift "
            f"($600.75 disc / $113.75 bleed / $763.93 30d saved), {action_count} actions, "
            f"terminal ({terminal_bytes:,} B)"
        ),
    )


def _bench_budget_variance(*, quick: bool) -> BenchmarkResult:
    """31. FP&A operating Budget-vs-Actuals, SKU price/volume decomposition & FY reforecast + terminal render."""
    from omni_one.packs.budget_variance import (
        analyze_budget_variance,
        make_demo_budget_plan,
        render_budget_terminal,
    )

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    line_count = 0
    sku_count = 0
    material_driver_count = 0
    terminal_bytes = 0

    def _run_once() -> None:
        nonlocal line_count, sku_count, material_driver_count, terminal_bytes
        plan = make_demo_budget_plan(seed=42, shop="Bench Studio")
        report = analyze_budget_variance(plan, shop="Bench Studio")
        if report.get("variance_conservation_verified") is not True:
            raise RuntimeError("Budget variance variance_conservation_verified was not True")
        if report.get("pv_conservation_verified") is not True:
            raise RuntimeError("Budget variance pv_conservation_verified was not True")
        if report.get("reforecast_conservation_verified") is not True:
            raise RuntimeError("Budget variance reforecast_conservation_verified was not True")
        net_income_variance_cents = int(report.get("net_income_variance_cents", 0))
        if net_income_variance_cents != -1542040:
            raise RuntimeError(
                f"Unexpected net_income_variance_cents: {net_income_variance_cents} != -1542040"
            )
        fy_reforecast_ni_cents = int(report.get("full_year_reforecast_net_income_cents", 0))
        if fy_reforecast_ni_cents != 15497160:
            raise RuntimeError(
                "Unexpected full_year_reforecast_net_income_cents: "
                f"{fy_reforecast_ni_cents} != 15497160"
            )
        if report.get("status") != "BUDGET_OVERRUN_ALERT":
            raise RuntimeError(f"Unexpected budget variance status: {report.get('status')!r}")
        line_count = int(report.get("line_count", 0))
        sku_count = int(report.get("sku_count", 0))
        material_driver_count = int(report.get("material_driver_count", 0))
        lines = report.get("lines", [])
        vol_var_cents = int(report.get("total_volume_variance_cents", 0))
        price_var_cents = int(report.get("total_price_variance_cents", 0))
        pv_tot_cents = int(report.get("total_sku_pv_variance_cents", 0))
        if (
            line_count != 8
            or sku_count != 4
            or material_driver_count != 6
            or vol_var_cents != 12300000
            or price_var_cents != -5815000
            or pv_tot_cents != 6485000
            or vol_var_cents + price_var_cents != pv_tot_cents
            or sum(int(line["net_income_impact_cents"]) for line in lines)
            != net_income_variance_cents
        ):
            raise RuntimeError(
                f"Unexpected budget variance demo counts: lines={line_count} "
                f"skus={sku_count} drivers={material_driver_count}"
            )
        terminal = render_budget_terminal(report)
        terminal_bytes = len(terminal.encode("utf-8"))
        if (
            "OMNI-ONE FP&A BUDGET-VS-ACTUALS & PRICE/VOLUME ENGINE" not in terminal
            or "Variance VERIFIED (0c)" not in terminal
            or "Price/Volume VERIFIED (0c)" not in terminal
            or "Reforecast VERIFIED (0c)" not in terminal
            or "-$15,420.40" not in terminal
            or "$154,971.60" not in terminal
        ):
            raise RuntimeError(
                f"Budget variance terminal render violated contract (bytes={terminal_bytes})"
            )

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="budget_variance",
        description="FP&A operating Budget-vs-Actuals, SKU price/volume decomposition & FY reforecast (3-way 0c conservation)",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="analyses/sec",
        notes=(
            f"{line_count} P&L lines / {sku_count} SKUs (FY26 YTD-Q3), 3-way 0c conservation "
            f"(NI var -$15,420.40 / FY reforecast $154,971.60 / PV +$123k vol -$58.15k price), "
            f"{material_driver_count} drivers, terminal ({terminal_bytes:,} B)"
        ),
    )


def _bench_supplier_scorecard(*, quick: bool) -> BenchmarkResult:
    """32. Supplier OTIF/fill/defect 100-point weighted scorecard & unit cost-creep auditor + terminal render."""
    from omni_one.packs.supplier_scorecard import (
        audit_supplier_scorecards,
        make_demo_supplier_pos,
        render_supplier_terminal,
    )

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    po_count = 0
    supplier_count = 0
    otif_po_count = 0
    action_count = 0
    avg_score = 0.0
    terminal_bytes = 0

    def _run_once() -> None:
        nonlocal po_count, supplier_count, otif_po_count, action_count, avg_score, terminal_bytes
        pos = make_demo_supplier_pos(seed=42, shop="Bench Studio")
        report = audit_supplier_scorecards(pos, shop="Bench Studio")
        if report.get("creep_conservation_verified") is not True:
            raise RuntimeError("Supplier scorecard creep_conservation_verified was not True")
        if report.get("score_conservation_verified") is not True:
            raise RuntimeError("Supplier scorecard score_conservation_verified was not True")
        total_overcharge_cents = int(report.get("total_overcharge_cents", -1))
        if total_overcharge_cents != 115650:
            raise RuntimeError(
                f"Unexpected total_overcharge_cents: {total_overcharge_cents} != 115650"
            )
        total_defect_loss_cents = int(report.get("total_defect_loss_cents", -1))
        if total_defect_loss_cents != 98890:
            raise RuntimeError(
                f"Unexpected total_defect_loss_cents: {total_defect_loss_cents} != 98890"
            )
        total_recoverable_cents = int(report.get("total_recoverable_cents", -1))
        if total_recoverable_cents != 214540:
            raise RuntimeError(
                f"Unexpected total_recoverable_cents: {total_recoverable_cents} != 214540"
            )
        if total_overcharge_cents + total_defect_loss_cents != total_recoverable_cents:
            raise RuntimeError(
                f"Supplier recoverable identity mismatch: {total_overcharge_cents} + "
                f"{total_defect_loss_cents} != {total_recoverable_cents}"
            )
        if int(report.get("creep_conservation_residual_cents", -1)) != 0:
            raise RuntimeError("Supplier scorecard creep_conservation_residual_cents was non-zero")
        if report.get("status") != "SUPPLY_RISK_ALERT":
            raise RuntimeError(f"Unexpected supplier scorecard status: {report.get('status')!r}")
        po_count = int(report.get("po_count", 0))
        supplier_count = int(report.get("supplier_count", 0))
        otif_po_count = int(report.get("otif_po_count", 0))
        avg_score = float(report.get("avg_supplier_score", 0.0))
        suppliers = report.get("suppliers", [])
        action_queue = report.get("action_queue", [])
        action_count = len(action_queue)
        if (
            po_count != 14
            or supplier_count != 4
            or otif_po_count != 11
            or action_count != 3
            or sum(int(s["total_overcharge_cents"]) for s in suppliers) != total_overcharge_cents
            or sum(int(s["total_defect_loss_cents"]) for s in suppliers) != total_defect_loss_cents
        ):
            raise RuntimeError(
                f"Unexpected supplier scorecard demo counts: pos={po_count} "
                f"suppliers={supplier_count} otif={otif_po_count} actions={action_count}"
            )
        terminal = render_supplier_terminal(report)
        terminal_bytes = len(terminal.encode("utf-8"))
        if (
            "OMNI-ONE SUPPLIER OTIF SCORECARD & UNIT COST-CREEP AUDITOR" not in terminal
            or "Cost-Creep VERIFIED (0c drift)" not in terminal
            or "Scorecard VERIFIED (100-pt exact)" not in terminal
            or "$1,156.50" not in terminal
            or "$988.90" not in terminal
            or "$2,145.40" not in terminal
        ):
            raise RuntimeError(
                f"Supplier scorecard terminal render violated contract (bytes={terminal_bytes})"
            )

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="supplier_scorecard",
        description="Supplier OTIF/fill/defect 100-point weighted scorecard & unit cost-creep auditor (0c drift)",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="audits/sec",
        notes=(
            f"{po_count} POs / {supplier_count} suppliers ({otif_po_count}/{po_count} OTIF, "
            f"avg {avg_score:.1f}/100), 0c creep & 100-pt conservation "
            f"($1,156.50 overcharge / $988.90 defect / $2,145.40 recoverable), "
            f"{action_count} actions, terminal ({terminal_bytes:,} B)"
        ),
    )


def _bench_payroll_burden(*, quick: bool) -> BenchmarkResult:
    """33. Employer payroll burden, wage-cap FICA/FUTA, marginal commissions, LER & accrual journal + terminal render."""
    from omni_one.packs.payroll_burden import (
        audit_payroll_burden,
        make_demo_payroll_roster,
        render_payroll_terminal,
    )

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    employee_count = 0
    total_fte = 0.0
    dept_count = 0
    journal_entry_count = 0
    ler = 0.0
    terminal_bytes = 0

    def _run_once() -> None:
        nonlocal employee_count, total_fte, dept_count, journal_entry_count, ler, terminal_bytes
        roster = make_demo_payroll_roster(seed=42, shop="Bench Studio")
        report = audit_payroll_burden(roster, shop="Bench Studio")
        if report.get("payroll_conservation_verified") is not True:
            raise RuntimeError("Payroll burden payroll_conservation_verified was not True")
        if report.get("journal_balanced") is not True:
            raise RuntimeError("Payroll burden journal_balanced was not True")
        total_fully_loaded_cents = int(report.get("total_fully_loaded_cents", -1))
        if total_fully_loaded_cents != 4254386:
            raise RuntimeError(
                f"Unexpected total_fully_loaded_cents: {total_fully_loaded_cents} != 4254386"
            )
        total_gross_pay_cents = int(report.get("total_gross_pay_cents", -1))
        if total_gross_pay_cents != 3655200:
            raise RuntimeError(
                f"Unexpected total_gross_pay_cents: {total_gross_pay_cents} != 3655200"
            )
        total_employer_burden_cents = int(report.get("total_employer_burden_cents", -1))
        if total_employer_burden_cents != 599186:
            raise RuntimeError(
                f"Unexpected total_employer_burden_cents: {total_employer_burden_cents} != 599186"
            )
        if total_gross_pay_cents + total_employer_burden_cents != total_fully_loaded_cents:
            raise RuntimeError(
                f"Payroll conservation identity mismatch: {total_gross_pay_cents} + "
                f"{total_employer_burden_cents} != {total_fully_loaded_cents}"
            )
        if (
            int(report.get("direct_labor_cents", -1)) + int(report.get("indirect_labor_cents", -1))
            != total_fully_loaded_cents
        ):
            raise RuntimeError("Payroll direct + indirect labor conservation mismatch")
        if report.get("status") != "LABOR_RATIO_ALERT":
            raise RuntimeError(f"Unexpected payroll burden status: {report.get('status')!r}")
        employee_count = int(report.get("employee_count", 0))
        total_fte = float(report.get("total_fte", 0.0))
        ler_val = report.get("labor_efficiency_ratio")
        if ler_val is None:
            raise RuntimeError("Expected numeric labor_efficiency_ratio on demo payroll roster")
        ler = float(ler_val)
        employees = report.get("employees", [])
        by_department = report.get("by_department", [])
        accrual_journal = report.get("accrual_journal", {})
        dept_count = len(by_department)
        journal_entry_count = int(accrual_journal.get("entry_count", 0))
        if (
            employee_count != 6
            or abs(total_fte - 5.5) > 1e-6
            or dept_count != 5
            or journal_entry_count != 5
            or int(accrual_journal.get("debits_cents", -1)) != total_fully_loaded_cents
            or int(accrual_journal.get("credits_cents", -1)) != total_fully_loaded_cents
            or int(report.get("total_net_commission_cents", -1)) != 550000
            or int(report.get("total_clawback_saved_commission_cents", -1)) != 44000
            or sum(int(e["fully_loaded_cents"]) for e in employees) != total_fully_loaded_cents
            or sum(int(d["fully_loaded_cents"]) for d in by_department) != total_fully_loaded_cents
        ):
            raise RuntimeError(
                f"Unexpected payroll burden demo counts: employees={employee_count} "
                f"fte={total_fte} depts={dept_count} journal_lines={journal_entry_count}"
            )
        terminal = render_payroll_terminal(report)
        terminal_bytes = len(terminal.encode("utf-8"))
        if (
            "OMNI-ONE EMPLOYER PAYROLL BURDEN, COMMISSIONS & LER ENGINE" not in terminal
            or "Conservation: VERIFIED (0c drift)" not in terminal
            or "Accrual Journal: BALANCED ($42,543.86)" not in terminal
            or "$36,552.00" not in terminal
            or "$5,991.86" not in terminal
            or "$42,543.86" not in terminal
        ):
            raise RuntimeError(
                f"Payroll burden terminal render violated contract (bytes={terminal_bytes})"
            )

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="payroll_burden",
        description="Employer payroll burden, wage-cap FICA/FUTA, marginal commissions, LER & balanced accrual journal (0c drift)",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="audits/sec",
        notes=(
            f"{employee_count} employees ({total_fte:.1f} FTE / {dept_count} depts), "
            f"0c conservation & balanced journal ({journal_entry_count} lines, "
            f"$36,552.00 gross / $5,991.86 burden / $42,543.86 loaded), "
            f"LER {ler:.2f}x, terminal ({terminal_bytes:,} B)"
        ),
    )


def _bench_shipping_auditor(*, quick: bool) -> BenchmarkResult:
    """34. Parcel carrier invoice, DIM-weight trap & Guaranteed Service Refund (GSR) auditor + terminal render."""
    from omni_one.packs.shipping_auditor import (
        audit_shipping_invoices,
        make_demo_shipping_invoices,
        render_shipping_terminal,
    )

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    shipment_count = 0
    carrier_count = 0
    dim_trapped_count = 0
    total_dim_penalty_lbs = 0
    claim_ticket_count = 0
    action_count = 0
    terminal_bytes = 0

    def _run_once() -> None:
        nonlocal shipment_count, carrier_count, dim_trapped_count
        nonlocal total_dim_penalty_lbs, claim_ticket_count, action_count, terminal_bytes
        invoices = make_demo_shipping_invoices(seed=42, shop="Bench Studio")
        report = audit_shipping_invoices(invoices, shop="Bench Studio")
        if report.get("shipping_conservation_verified") is not True:
            raise RuntimeError("Shipping auditor shipping_conservation_verified was not True")
        total_billed_cents = int(report.get("total_billed_cents", -1))
        if total_billed_cents != 53700:
            raise RuntimeError(
                f"Unexpected total_billed_cents: {total_billed_cents} != 53700"
            )
        total_claimable_refund_cents = int(report.get("total_claimable_refund_cents", -1))
        if total_claimable_refund_cents != 14960:
            raise RuntimeError(
                f"Unexpected total_claimable_refund_cents: {total_claimable_refund_cents} != 14960"
            )
        total_optimization_savings_cents = int(report.get("total_optimization_savings_cents", -1))
        if total_optimization_savings_cents != 5550:
            raise RuntimeError(
                "Unexpected total_optimization_savings_cents: "
                f"{total_optimization_savings_cents} != 5550"
            )
        total_recoverable_cents = int(report.get("total_recoverable_cents", -1))
        if total_recoverable_cents != 20510:
            raise RuntimeError(
                f"Unexpected total_recoverable_cents: {total_recoverable_cents} != 20510"
            )
        if total_claimable_refund_cents + total_optimization_savings_cents != total_recoverable_cents:
            raise RuntimeError(
                f"Shipping recoverable identity mismatch: {total_claimable_refund_cents} + "
                f"{total_optimization_savings_cents} != {total_recoverable_cents}"
            )
        if int(report.get("shipping_conservation_residual_cents", -1)) != 0:
            raise RuntimeError("Shipping auditor conservation residual was non-zero")
        if int(report.get("net_optimized_spend_cents", -1)) != 33190:
            raise RuntimeError(
                f"Unexpected net_optimized_spend_cents: {report.get('net_optimized_spend_cents')} != 33190"
            )
        if report.get("status") != "RECOVERY_ALERT":
            raise RuntimeError(f"Unexpected shipping auditor status: {report.get('status')!r}")
        shipment_count = int(report.get("shipment_count", 0))
        carrier_count = int(report.get("carrier_count", 0))
        dim_trapped_count = int(report.get("dim_trapped_count", 0))
        total_dim_penalty_lbs = int(report.get("total_dim_penalty_lbs", 0))
        claim_ticket_count = int(report.get("claim_ticket_count", 0))
        action_count = int(report.get("packaging_rate_action_count", 0))
        by_carrier = report.get("by_carrier", [])
        if (
            shipment_count != 16
            or carrier_count != 4
            or dim_trapped_count != 3
            or total_dim_penalty_lbs != 33
            or claim_ticket_count != 5
            or action_count != 5
            or int(report.get("optimal_shipment_count", -1)) != 6
            or sum(int(c["billed_cents"]) for c in by_carrier) != total_billed_cents
            or sum(int(c["recoverable_cents"]) for c in by_carrier) != total_recoverable_cents
        ):
            raise RuntimeError(
                f"Unexpected shipping auditor demo counts: shipments={shipment_count} "
                f"carriers={carrier_count} tickets={claim_ticket_count} actions={action_count}"
            )
        terminal = render_shipping_terminal(report)
        terminal_bytes = len(terminal.encode("utf-8"))
        if (
            "OMNI-ONE SHIPPING CARRIER, DIM-WEIGHT & GSR AUDITOR" not in terminal
            or "Conservation: VERIFIED (0c drift)" not in terminal
            or "$537.00" not in terminal
            or "$149.60" not in terminal
            or "$55.50" not in terminal
            or "$205.10" not in terminal
        ):
            raise RuntimeError(
                f"Shipping auditor terminal render violated contract (bytes={terminal_bytes})"
            )

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="shipping_auditor",
        description="Parcel carrier invoice, DIM-weight trap & Guaranteed Service Refund (GSR) auditor (0c drift)",
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="audits/sec",
        notes=(
            f"{shipment_count} shipments / {carrier_count} carriers ({dim_trapped_count} DIM traps "
            f"+{total_dim_penalty_lbs} lb air), 0c conservation ($537.00 billed / $149.60 refunds / "
            f"$55.50 opt / $205.10 recoverable), {claim_ticket_count} tickets / {action_count} actions, "
            f"terminal ({terminal_bytes:,} B)"
        ),
    )


def _bench_cap_table(*, quick: bool) -> BenchmarkResult:
    """35. Startup cap table, YC Post-Money SAFE/note dilution, option-pool shuffle & Nash exit waterfall."""
    from omni_one.packs.cap_table import simulate_cap_table

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    pre_holder_count = 0
    post_holder_count = 0
    conversion_count = 0
    total_fd_shares = 0
    pool_top_up_shares = 0
    exit_count = 0
    md_bytes = 0

    def _run_once() -> None:
        nonlocal pre_holder_count, post_holder_count, conversion_count
        nonlocal total_fd_shares, pool_top_up_shares, exit_count, md_bytes
        res = simulate_cap_table(demo=True)
        if res.get("schema_version") != "captable-1.0":
            raise RuntimeError(f"Unexpected cap_table schema_version: {res.get('schema_version')!r}")
        if res.get("share_conservation_verified") is not True:
            raise RuntimeError("Cap table share_conservation_verified was not True")
        if res.get("ownership_conservation_verified") is not True:
            raise RuntimeError("Cap table ownership_conservation_verified was not True")
        if res.get("exit_conservation_verified") is not True:
            raise RuntimeError("Cap table exit_conservation_verified was not True")
        if res.get("status") != "CONTROL_ALERT":
            raise RuntimeError(f"Unexpected cap_table status: {res.get('status')!r}")

        round_terms = res.get("round_terms", {})
        total_fd_shares = int(round_terms.get("total_fully_diluted_shares", -1))
        if total_fd_shares != 17014513:
            raise RuntimeError(f"Unexpected total_fully_diluted_shares: {total_fd_shares} != 17014513")
        pool_top_up_shares = int(round_terms.get("option_pool_top_up_shares", -1))
        if pool_top_up_shares != 901451:
            raise RuntimeError(f"Unexpected option_pool_top_up_shares: {pool_top_up_shares} != 901451")

        pre_holders = res.get("pre_round_holders", [])
        post_holders = res.get("post_round_holders", [])
        conversions = res.get("instrument_conversions", [])
        exit_waterfall = res.get("exit_waterfall", [])
        pre_holder_count = len(pre_holders)
        post_holder_count = len(post_holders)
        conversion_count = len(conversions)
        exit_count = len(exit_waterfall)
        if (
            pre_holder_count != 4
            or post_holder_count != 9
            or conversion_count != 3
            or exit_count != 4
            or sum(int(h["shares"]) for h in post_holders) != total_fd_shares
            or sum(int(h["ownership_bps"]) for h in post_holders) != 10000
            or not all(
                sum(int(p["payout_cents"]) for p in sc["payouts"]) == int(sc["exit_valuation_cents"])
                for sc in exit_waterfall
            )
        ):
            raise RuntimeError(
                f"Unexpected cap_table demo counts/conservation: pre={pre_holder_count} "
                f"post={post_holder_count} conv={conversion_count} exits={exit_count}"
            )

        merkle_root = str(res.get("cap_table_merkle_root", ""))
        if len(merkle_root) != 64 or any(ch not in "0123456789abcdef" for ch in merkle_root):
            raise RuntimeError(f"Invalid cap_table_merkle_root: {merkle_root!r}")

        rendered_md = str(res.get("rendered_markdown", ""))
        md_bytes = len(rendered_md.encode("utf-8"))
        if md_bytes < 2000 or "Omni-One Cap Table" not in rendered_md:
            raise RuntimeError(f"Cap table Markdown render violated contract (bytes={md_bytes})")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="cap_table",
        description=(
            "Startup cap table, YC Post-Money SAFE / note dilution, option-pool shuffle "
            "& rational Nash exit waterfall (0c / 10000 bps)"
        ),
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="simulations/sec",
        notes=(
            f"{pre_holder_count}->{post_holder_count} holders / {conversion_count} SAFEs+note "
            f"({total_fd_shares:,} FD shares, +{pool_top_up_shares:,} pool), 3-way verified "
            f"(10000 bps / {exit_count} exits 0c), RFC-6962 root, md ({md_bytes:,} B)"
        ),
    )


def _bench_intercompany_consolidation(*, quick: bool) -> BenchmarkResult:
    """36. Multi-entity ASC 830 FX translation, CTA plug & ASC 810 intercompany elimination consolidation."""
    from omni_one.packs.intercompany_consolidation import consolidate_intercompany

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    entity_count = 0
    elim_count = 0
    mismatch_count = 0
    md_bytes = 0

    def _run_once() -> None:
        nonlocal entity_count, elim_count, mismatch_count, md_bytes
        res = consolidate_intercompany(demo=True)
        if res.get("schema_version") != "interco-1.0":
            raise RuntimeError(
                f"Unexpected intercompany_consolidation schema_version: {res.get('schema_version')!r}"
            )
        if res.get("all_entities_balanced") is not True:
            raise RuntimeError("Intercompany consolidation all_entities_balanced was not True")
        if res.get("eliminations_balanced") is not True:
            raise RuntimeError("Intercompany consolidation eliminations_balanced was not True")
        if res.get("consolidated_balanced") is not True:
            raise RuntimeError("Intercompany consolidation consolidated_balanced was not True")
        if res.get("consolidation_conservation_verified") is not True:
            raise RuntimeError("Intercompany consolidation_conservation_verified was not True")
        if res.get("cta_conservation_verified") is not True:
            raise RuntimeError("Intercompany cta_conservation_verified was not True")
        if res.get("status") != "RECONCILIATION_ACTION_NEEDED":
            raise RuntimeError(f"Unexpected intercompany status: {res.get('status')!r}")

        entity_count = int(res.get("entity_count", 0))
        elim_count = len(res.get("eliminations", []))
        mismatch_count = len(res.get("mismatches", []))
        total_elim_cents = int(res.get("total_eliminations_cents", -1))
        unrealized_cents = int(res.get("unrealized_inventory_profit_cents", -1))
        cta_cents = int(res.get("total_cta_cents", -1))
        mismatch_cents = int(res.get("total_mismatch_cents", -1))
        cis = res.get("consolidated_income_statement", {})
        cbs = res.get("consolidated_balance_sheet", {})
        if (
            entity_count != 3
            or elim_count != 6
            or mismatch_count != 1
            or total_elim_cents != 12955000
            or int(res.get("total_elim_debits_cents", -1)) != total_elim_cents
            or int(res.get("total_elim_credits_cents", -1)) != total_elim_cents
            or unrealized_cents != 420000
            or cta_cents != 740000
            or mismatch_cents != 35000
            or int(cis.get("revenue_cents", -1)) != 50380000
            or int(cis.get("net_income_cents", -1)) != 12936000
            or int(cbs.get("total_assets_cents", -1)) != 76280000
            or int(cbs.get("total_liabilities_and_equity_cents", -1)) != 76280000
            or int(cbs.get("imbalance_cents", -1)) != 0
        ):
            raise RuntimeError(
                f"Unexpected intercompany demo totals: entities={entity_count} elims={elim_count} "
                f"elim_cents={total_elim_cents} assets={cbs.get('total_assets_cents')}"
            )

        merkle_root = str(res.get("consolidation_merkle_root", ""))
        if len(merkle_root) != 64 or any(ch not in "0123456789abcdef" for ch in merkle_root):
            raise RuntimeError(f"Invalid consolidation_merkle_root: {merkle_root!r}")

        rendered_md = str(res.get("rendered_markdown", ""))
        md_bytes = len(rendered_md.encode("utf-8"))
        if md_bytes < 2000 or "Omni-One Multi-Entity Intercompany Consolidation" not in rendered_md:
            raise RuntimeError(f"Intercompany Markdown render violated contract (bytes={md_bytes})")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="intercompany_consolidation",
        description=(
            "Multi-entity ASC 830 FX translation, exact CTA plug & ASC 810 intercompany "
            "elimination consolidation (5-way 0c proof)"
        ),
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="consolidations/sec",
        notes=(
            f"{entity_count} entities (USD+GBP+USD) / {elim_count} elim JEs "
            f"($129,550.00 DR=CR, $4,200.00 unrlzd, +$7,400.00 CTA, {mismatch_count} mismatch $350.00), "
            f"5-way 0c verified (Rev $503,800.00 / Assets $762,800.00), RFC-6962 root, md ({md_bytes:,} B)"
        ),
    )


def _bench_debt_covenants(*, quick: bool) -> BenchmarkResult:
    """37. Multi-facility debt amortization, 5-covenant bank compliance & SOFR rate-shock stress."""
    from omni_one.packs.debt_covenants import audit_debt_covenants

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    facility_count = 0
    covenant_count = 0
    breach_count = 0
    shock_count = 0
    journal_count = 0
    dscr = 0.0
    md_bytes = 0

    def _run_once() -> None:
        nonlocal facility_count, covenant_count, breach_count, shock_count
        nonlocal journal_count, dscr, md_bytes
        res = audit_debt_covenants(demo=True)
        if res.get("schema_version") != "debt-1.0":
            raise RuntimeError(
                f"Unexpected debt_covenants schema_version: {res.get('schema_version')!r}"
            )
        if res.get("amortization_conservation_verified") is not True:
            raise RuntimeError("Debt covenants amortization_conservation_verified was not True")
        if res.get("debt_service_conservation_verified") is not True:
            raise RuntimeError("Debt covenants debt_service_conservation_verified was not True")
        if res.get("journal_balanced") is not True:
            raise RuntimeError("Debt covenants journal_balanced was not True")
        if res.get("status") != "COVENANT_BREACH":
            raise RuntimeError(f"Unexpected debt_covenants status: {res.get('status')!r}")

        ps = res.get("portfolio_summary", {})
        facilities = res.get("facilities", [])
        covenants = res.get("covenant_results", [])
        shocks = res.get("rate_shock_scenarios", [])
        journal_entries = res.get("journal_entries", [])

        facility_count = len(facilities)
        covenant_count = len(covenants)
        breach_count = sum(1 for c in covenants if c.get("status") == "BREACH")
        shock_count = len(shocks)
        journal_count = len(journal_entries)
        dscr_raw = ps.get("dscr")
        if dscr_raw is None:
            raise RuntimeError("Expected numeric dscr on demo debt portfolio")
        dscr = float(dscr_raw)

        total_debt_cents = int(ps.get("total_debt_cents", -1))
        annual_ds_cents = int(ps.get("annual_debt_service_cents", -1))
        total_dr_cents = int(res.get("total_debits_cents", -1))
        total_cr_cents = int(res.get("total_credits_cents", -1))
        if (
            facility_count != 4
            or covenant_count != 5
            or breach_count != 2
            or shock_count != 4
            or journal_count != 6
            or total_debt_cents != 118000000
            or abs(float(ps.get("total_debt_usd", -1.0)) - 1180000.0) > 1e-6
            or sum(int(f["opening_principal_cents"]) for f in facilities) != total_debt_cents
            or annual_ds_cents != 48635788
            or (
                int(ps.get("annual_principal_cents", -1))
                + int(ps.get("annual_interest_cents", -1))
                + int(ps.get("annual_fees_cents", -1))
            )
            != annual_ds_cents
            or int(ps.get("revolver_availability_cents", -1)) != 11000000
            or total_dr_cents != 5280483
            or total_cr_cents != 5280483
        ):
            raise RuntimeError(
                f"Unexpected debt_covenants demo totals: facilities={facility_count} "
                f"debt_cents={total_debt_cents} annual_ds_cents={annual_ds_cents} "
                f"dr={total_dr_cents} cr={total_cr_cents}"
            )

        merkle_root = str(res.get("debt_merkle_root", ""))
        if len(merkle_root) != 64 or any(ch not in "0123456789abcdef" for ch in merkle_root):
            raise RuntimeError(f"Invalid debt_merkle_root: {merkle_root!r}")

        rendered_md = str(res.get("rendered_markdown", ""))
        md_bytes = len(rendered_md.encode("utf-8"))
        if (
            md_bytes < 2000
            or "Omni-One Debt Schedule, Credit Facilities & Bank Covenants" not in rendered_md
            or "$1,180,000.00" not in rendered_md
        ):
            raise RuntimeError(
                f"Debt covenants Markdown render violated contract (bytes={md_bytes})"
            )

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="debt_covenants",
        description=(
            "Multi-facility debt amortization, 5-covenant bank compliance & SOFR "
            "rate-shock stress (3-way 0c proof)"
        ),
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="audits/sec",
        notes=(
            f"{facility_count} facilities ($1,180,000.00 debt, NTM DS $486,357.88, DSCR {dscr:.2f}x) / "
            f"{covenant_count} covenants ({breach_count} breach) / {shock_count} SOFR shocks / "
            f"{journal_count} JE lines ($52,804.83 DR=CR), 3-way 0c verified, RFC-6962 root, "
            f"md ({md_bytes:,} B)"
        ),
    )


def _bench_rev_rec(*, quick: bool) -> BenchmarkResult:
    """38. ASC 606 multi-element Hamilton SSP allocation, deferred revenue rollforward & ST/LT split."""
    from omni_one.packs.rev_rec import run_rev_rec_waterfall

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    contract_count = 0
    obligation_count = 0
    horizon_months = 0
    journal_count = 0
    md_bytes = 0

    def _run_once() -> None:
        nonlocal contract_count, obligation_count, horizon_months, journal_count, md_bytes
        res = run_rev_rec_waterfall(demo=True)
        if res.get("schema_version") != "revrec-1.0":
            raise RuntimeError(
                f"Unexpected rev_rec schema_version: {res.get('schema_version')!r}"
            )
        if res.get("ssp_conservation_verified") is not True:
            raise RuntimeError("RevRec ssp_conservation_verified was not True")
        if res.get("recognition_conservation_verified") is not True:
            raise RuntimeError("RevRec recognition_conservation_verified was not True")
        if res.get("rollforward_conservation_verified") is not True:
            raise RuntimeError("RevRec rollforward_conservation_verified was not True")
        if res.get("liability_split_verified") is not True:
            raise RuntimeError("RevRec liability_split_verified was not True")
        if res.get("journal_balanced") is not True:
            raise RuntimeError("RevRec journal_balanced was not True")
        if res.get("status") != "AUDIT_READY":
            raise RuntimeError(f"Unexpected rev_rec status: {res.get('status')!r}")

        ps = res.get("period_summary", {})
        contracts = res.get("contracts", [])
        rollforward = res.get("monthly_rollforward", [])
        journal_entries = res.get("journal_entries", [])

        contract_count = len(contracts)
        obligation_count = int(ps.get("obligation_count", 0))
        horizon_months = len(rollforward)
        journal_count = len(journal_entries)

        ending_deferred_cents = int(ps.get("ending_deferred_cents", -1))
        st_deferred_cents = int(ps.get("short_term_deferred_cents", -1))
        lt_deferred_cents = int(ps.get("long_term_deferred_cents", -1))
        total_dr_cents = int(res.get("total_debits_cents", -1))
        total_cr_cents = int(res.get("total_credits_cents", -1))
        if (
            contract_count != 4
            or obligation_count != 6
            or horizon_months != 25
            or journal_count != 4
            or ending_deferred_cents != 8040000
            or abs(float(ps.get("ending_deferred_usd", -1.0)) - 80400.0) > 1e-6
            or st_deferred_cents != 6040000
            or lt_deferred_cents != 2000000
            or st_deferred_cents + lt_deferred_cents != ending_deferred_cents
            or int(ps.get("total_contract_value_cents", -1)) != 11200000
            or int(ps.get("period_billings_cents", -1)) != 1850000
            or int(ps.get("period_credit_memos_cents", -1)) != 50000
            or int(ps.get("period_recognized_cents", -1)) != 1210000
            or int(ps.get("cumulative_recognized_cents", -1)) != 3160000
            or int(ps.get("cumulative_breakage_recognized_cents", -1)) != 60000
            or total_dr_cents != 3110000
            or total_cr_cents != 3110000
        ):
            raise RuntimeError(
                f"Unexpected rev_rec demo totals: contracts={contract_count} "
                f"obligations={obligation_count} ending_deferred_cents={ending_deferred_cents} "
                f"st={st_deferred_cents} lt={lt_deferred_cents}"
            )

        merkle_root = str(res.get("revrec_merkle_root", ""))
        if len(merkle_root) != 64 or any(ch not in "0123456789abcdef" for ch in merkle_root):
            raise RuntimeError(f"Invalid revrec_merkle_root: {merkle_root!r}")

        rendered_md = str(res.get("rendered_markdown", ""))
        md_bytes = len(rendered_md.encode("utf-8"))
        if (
            md_bytes < 2000
            or "Omni-One ASC 606 Deferred Revenue Waterfall & Contract Recognition" not in rendered_md
            or "$80,400.00" not in rendered_md
        ):
            raise RuntimeError(f"RevRec Markdown render violated contract (bytes={md_bytes})")

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="rev_rec",
        description=(
            "ASC 606 multi-element Hamilton SSP allocation, 4-method recognition, "
            "deferred rollforward & ST/LT split (5-way 0c proof)"
        ),
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="waterfalls/sec",
        notes=(
            f"{contract_count} contracts / {obligation_count} POBs ({horizon_months} mo, "
            f"$112,000.00 net TCV) / End Def $80,400.00 (ST $60,400.00 / LT $20,000.00) / "
            f"{journal_count} JEs ($31,100.00 DR=CR), 5-way 0c verified, RFC-6962 root, "
            f"md ({md_bytes:,} B)"
        ),
    )


def _bench_treasury_sweep(*, quick: bool) -> BenchmarkResult:
    """39. Corporate treasury FDIC sweep, ACT/360 US T-Bill yield ladder & state-tax-equivalent yield optimizer."""
    from omni_one.packs.treasury_sweep import optimize_treasury_sweep

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    pre_account_count = 0
    post_alloc_count = 0
    transfer_count = 0
    journal_count = 0
    yield_pickup_bps = 0
    md_bytes = 0

    def _run_once() -> None:
        nonlocal pre_account_count, post_alloc_count, transfer_count
        nonlocal journal_count, yield_pickup_bps, md_bytes
        res = optimize_treasury_sweep(demo=True)
        if res.get("schema_version") != "treasury-1.0":
            raise RuntimeError(
                f"Unexpected treasury_sweep schema_version: {res.get('schema_version')!r}"
            )
        if res.get("sweep_conservation_verified") is not True:
            raise RuntimeError("Treasury sweep sweep_conservation_verified was not True")
        if res.get("transfer_conservation_verified") is not True:
            raise RuntimeError("Treasury sweep transfer_conservation_verified was not True")
        if res.get("fdic_compliance_verified") is not True:
            raise RuntimeError("Treasury sweep fdic_compliance_verified was not True")
        if res.get("liquidity_floor_verified") is not True:
            raise RuntimeError("Treasury sweep liquidity_floor_verified was not True")
        if res.get("journal_balanced") is not True:
            raise RuntimeError("Treasury sweep journal_balanced was not True")
        if res.get("status") != "FDIC_RISK_CRITICAL":
            raise RuntimeError(f"Unexpected treasury_sweep status: {res.get('status')!r}")

        pre = res.get("pre_sweep_summary", {})
        post = res.get("post_sweep_summary", {})
        pre_accounts = res.get("pre_sweep_accounts", [])
        post_allocations = res.get("post_sweep_allocations", [])
        transfers = res.get("transfers", [])
        journal_entries = res.get("journal_entries", [])

        pre_account_count = len(pre_accounts)
        post_alloc_count = len(post_allocations)
        transfer_count = len(transfers)
        journal_count = len(journal_entries)
        yield_pickup_bps = int(post.get("yield_pickup_bps", -1))

        total_cash_cents = int(pre.get("total_cash_cents", -1))
        post_uninsured_cents = int(post.get("uninsured_exposure_cents", -1))
        inc_gross_cents = int(post.get("incremental_gross_yield_cents", -1))
        total_dr_cents = int(res.get("total_debits_cents", -1))
        total_cr_cents = int(res.get("total_credits_cents", -1))
        if (
            pre_account_count != 3
            or post_alloc_count != 8
            or transfer_count != 5
            or journal_count != 4
            or total_cash_cents != 145000000
            or abs(float(pre.get("total_cash_usd", -1.0)) - 1450000.0) > 1e-6
            or int(post.get("total_cash_cents", -1)) != total_cash_cents
            or int(pre.get("uninsured_exposure_cents", -1)) != 80000000
            or post_uninsured_cents != 0
            or abs(float(post.get("uninsured_exposure_usd", -1.0))) > 1e-6
            or inc_gross_cents != 5311492
            or abs(float(post.get("incremental_gross_yield_usd", -1.0)) - 53114.92) > 1e-6
            or int(post.get("incremental_after_tax_yield_cents", -1)) != 4084954
            or int(post.get("state_tax_saved_cents", -1)) != 542190
            or int(post.get("tbill_ladder_total_cents", -1)) != 100000000
            or int(post.get("t0_liquid_cash_cents", -1)) != 45000000
            or yield_pickup_bps != 366
            or sum(int(a["balance_cents"]) for a in post_allocations) != total_cash_cents
            or sum(int(t["amount_cents"]) for t in transfers) != 125000000
            or total_dr_cents != 125000000
            or total_cr_cents != 125000000
        ):
            raise RuntimeError(
                f"Unexpected treasury_sweep demo totals: cash={total_cash_cents} "
                f"post_unins={post_uninsured_cents} inc_gross={inc_gross_cents} "
                f"dr={total_dr_cents} cr={total_cr_cents}"
            )

        merkle_root = str(res.get("treasury_merkle_root", ""))
        if len(merkle_root) != 64 or any(ch not in "0123456789abcdef" for ch in merkle_root):
            raise RuntimeError(f"Invalid treasury_merkle_root: {merkle_root!r}")

        rendered_md = str(res.get("rendered_markdown", ""))
        md_bytes = len(rendered_md.encode("utf-8"))
        if (
            md_bytes < 2000
            or "Omni-One Corporate Treasury, FDIC Sweep & T-Bill Yield Ladder" not in rendered_md
            or "$1,450,000.00" not in rendered_md
            or "$0.00" not in rendered_md
            or "+$53,114.92/yr" not in rendered_md
        ):
            raise RuntimeError(
                f"Treasury sweep Markdown render violated contract (bytes={md_bytes})"
            )

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="treasury_sweep",
        description=(
            "Corporate treasury FDIC sweep, ACT/360 US T-Bill yield ladder & "
            "state-tax-equivalent yield optimizer (5-way 0c proof)"
        ),
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="sweeps/sec",
        notes=(
            f"{pre_account_count} banks -> {post_alloc_count} slots ($1,450,000.00 cash, "
            f"$800,000.00->$0.00 uninsured, +$53,114.92/yr gross / +$40,849.54/yr after-tax / "
            f"+{yield_pickup_bps} bps) / {transfer_count} xfers / {journal_count} JEs "
            f"($1,250,000.00 DR=CR), 5-way 0c verified, RFC-6962 root, md ({md_bytes:,} B)"
        ),
    )


def _bench_inventory_costing(*, quick: bool) -> BenchmarkResult:
    """40. ASC 330 3-method perpetual inventory valuation (FIFO/LIFO/WAC), LIFO reserve & LCNRV audit."""
    from omni_one.packs.inventory_costing import audit_inventory_costing

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    sku_count = 0
    gafs_units = 0
    journal_count = 0
    md_bytes = 0

    def _run_once() -> None:
        nonlocal sku_count, gafs_units, journal_count, md_bytes
        res = audit_inventory_costing(demo=True)
        if res.get("schema_version") != "invcost-1.0":
            raise RuntimeError(
                f"Unexpected inventory_costing schema_version: {res.get('schema_version')!r}"
            )
        if res.get("gafs_conservation_verified") is not True:
            raise RuntimeError("Inventory costing gafs_conservation_verified was not True")
        if res.get("unit_conservation_verified") is not True:
            raise RuntimeError("Inventory costing unit_conservation_verified was not True")
        if res.get("lifo_reserve_verified") is not True:
            raise RuntimeError("Inventory costing lifo_reserve_verified was not True")
        if res.get("lcnrv_conservation_verified") is not True:
            raise RuntimeError("Inventory costing lcnrv_conservation_verified was not True")
        if res.get("journal_balanced") is not True:
            raise RuntimeError("Inventory costing journal_balanced was not True")
        if res.get("status") != "WRITEDOWN_ACTION_REQUIRED":
            raise RuntimeError(f"Unexpected inventory_costing status: {res.get('status')!r}")
        if res.get("reporting_method") != "FIFO":
            raise RuntimeError(
                f"Unexpected inventory_costing reporting_method: {res.get('reporting_method')!r}"
            )

        rs = res.get("reporting_summary", {})
        mc = res.get("method_comparison", {})
        skus = res.get("skus", [])
        journal_entries = res.get("journal_entries", [])

        sku_count = len(skus)
        gafs_units = int(rs.get("gafs_units", 0))
        journal_count = len(journal_entries)

        gafs_cents = int(rs.get("gafs_cents", -1))
        lifo_reserve_cents = int(res.get("lifo_reserve_cents", -1))
        lcnrv_writedown_cents = int(rs.get("lcnrv_writedown_cents", -1))
        total_dr_cents = int(res.get("total_debits_cents", -1))
        total_cr_cents = int(res.get("total_credits_cents", -1))
        if (
            sku_count != 3
            or gafs_units != 940
            or int(rs.get("sold_units", -1)) != 540
            or int(rs.get("ending_units", -1)) != 400
            or journal_count != 4
            or gafs_cents != 4006000
            or abs(float(rs.get("gafs_usd", -1.0)) - 40060.0) > 1e-6
            or int(rs.get("opening_inventory_cents", -1)) != 1104000
            or int(rs.get("purchases_cents", -1)) != 2902000
            or int(rs.get("cogs_cents", -1)) != 2370000
            or int(rs.get("gross_ending_inventory_cents", -1)) != 1636000
            or lifo_reserve_cents != 189500
            or abs(float(res.get("lifo_reserve_usd", -1.0)) - 1895.0) > 1e-6
            or int(res.get("lifo_tax_shield_cents", -1)) != 47375
            or lcnrv_writedown_cents != 120000
            or abs(float(rs.get("lcnrv_writedown_usd", -1.0)) - 1200.0) > 1e-6
            or int(rs.get("net_ending_inventory_cents", -1)) != 1516000
            or int(mc.get("FIFO", {}).get("cogs_cents", -1)) != 2370000
            or int(mc.get("LIFO", {}).get("cogs_cents", -1)) != 2559500
            or int(mc.get("WEIGHTED_AVERAGE", {}).get("cogs_cents", -1)) != 2460737
            or total_dr_cents != 2490000
            or total_cr_cents != 2490000
        ):
            raise RuntimeError(
                f"Unexpected inventory_costing demo totals: skus={sku_count} gafs={gafs_cents} "
                f"lifo_res={lifo_reserve_cents} lcnrv={lcnrv_writedown_cents}"
            )

        merkle_root = str(res.get("invcost_merkle_root", ""))
        if len(merkle_root) != 64 or any(ch not in "0123456789abcdef" for ch in merkle_root):
            raise RuntimeError(f"Invalid invcost_merkle_root: {merkle_root!r}")

        rendered_md = str(res.get("rendered_markdown", ""))
        md_bytes = len(rendered_md.encode("utf-8"))
        if (
            md_bytes < 2000
            or "Omni-One ASC 330 Inventory Valuation & COGS Cost-Flow Audit" not in rendered_md
            or "$40,060.00" not in rendered_md
            or "+$1,895.00" not in rendered_md
            or "$1,200.00" not in rendered_md
        ):
            raise RuntimeError(
                f"Inventory costing Markdown render violated contract (bytes={md_bytes})"
            )

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="inventory_costing",
        description=(
            "ASC 330 3-method perpetual inventory valuation (FIFO/LIFO/WAC), "
            "LIFO reserve duality & LCNRV write-down auditor (5-way 0c proof)"
        ),
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="audits/sec",
        notes=(
            f"{sku_count} SKUs ({gafs_units} u, GAFS $40,060.00) / 3 methods "
            f"(FIFO $23,700.00 / LIFO $25,595.00 / WAC $24,607.37) / LIFO Res +$1,895.00 "
            f"($473.75 shield) / LCNRV $1,200.00 / {journal_count} JEs ($24,900.00 DR=CR), "
            f"5-way 0c verified, RFC-6962 root, md ({md_bytes:,} B)"
        ),
    )


def _bench_tax_provision(*, quick: bool) -> BenchmarkResult:
    """41. ASC 740 corporate tax provision, Schedule M-1, DTA/DTL, IRC §41 R&D credit & IRC §6655 safe harbor."""
    from omni_one.packs.tax_provision import compute_tax_provision

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    perm_count = 0
    temp_count = 0
    quarter_count = 0
    journal_count = 0
    alert_count = 0
    md_bytes = 0

    def _run_once() -> None:
        nonlocal perm_count, temp_count, quarter_count, journal_count, alert_count, md_bytes
        res = compute_tax_provision(demo=True)
        if res.get("schema_version") != "taxprov-1.0":
            raise RuntimeError(
                f"Unexpected tax_provision schema_version: {res.get('schema_version')!r}"
            )
        if res.get("m1_bridge_verified") is not True:
            raise RuntimeError("Tax provision m1_bridge_verified was not True")
        if res.get("provision_conservation_verified") is not True:
            raise RuntimeError("Tax provision provision_conservation_verified was not True")
        if res.get("etr_reconciliation_verified") is not True:
            raise RuntimeError("Tax provision etr_reconciliation_verified was not True")
        if res.get("quarterly_schedule_verified") is not True:
            raise RuntimeError("Tax provision quarterly_schedule_verified was not True")
        if res.get("journal_balanced") is not True:
            raise RuntimeError("Tax provision journal_balanced was not True")
        if res.get("status") != "ESTIMATED_PAYMENT_DUE":
            raise RuntimeError(f"Unexpected tax_provision status: {res.get('status')!r}")

        ps = res.get("provision_summary", {})
        m1 = res.get("m1_bridge", {})
        rd = res.get("rd_credit_detail", {})
        est = res.get("estimated_tax_summary", {})
        etr = res.get("etr_reconciliation", {})
        quarterly_schedule = res.get("quarterly_schedule", [])
        journal_entries = res.get("journal_entries", [])
        alerts = res.get("alerts", [])

        perm_count = len(m1.get("permanent_differences", []))
        temp_count = len(m1.get("temporary_differences", []))
        quarter_count = len(quarterly_schedule)
        journal_count = len(journal_entries)
        alert_count = len(alerts)

        total_provision_cents = int(ps.get("total_tax_provision_cents", -1))
        rd_credit_cents = int(rd.get("gross_credit_cents", -1))
        total_dr_cents = int(res.get("total_debits_cents", -1))
        total_cr_cents = int(res.get("total_credits_cents", -1))
        if (
            perm_count != 3
            or temp_count != 4
            or quarter_count != 4
            or journal_count != 7
            or alert_count != 4
            or int(ps.get("pre_tax_book_income_cents", -1)) != 85000000
            or int(ps.get("taxable_income_cents", -1)) != 84000000
            or int(ps.get("federal_taxable_income_cents", -1)) != 78540000
            or int(ps.get("current_tax_net_cents", -1)) != 18173400
            or int(ps.get("net_deferred_tax_expense_cents", -1)) != 653375
            or total_provision_cents != 18826775
            or abs(float(ps.get("total_tax_provision_usd", -1.0)) - 188267.75) > 1e-6
            or abs(float(ps.get("effective_tax_rate_pct", -1.0)) - 22.15) > 1e-6
            or rd_credit_cents != 3780000
            or abs(float(rd.get("gross_credit_usd", -1.0)) - 37800.0) > 1e-6
            or int(ps.get("total_dta_cents", -1)) != 2482825
            or int(ps.get("total_dtl_cents", -1)) != 3136200
            or int(ps.get("net_income_after_tax_cents", -1)) != 66173225
            or int(est.get("required_annual_safe_harbor_cents", -1)) != 16000000
            or int(est.get("q4_cash_due_cents", -1)) != 4000000
            or int(etr.get("expected_tax_at_fed_statutory_cents", -1)) != 17850000
            or int(res.get("merkle_leaf_count", -1)) != 15
            or total_dr_cents != 21309600
            or total_cr_cents != 21309600
        ):
            raise RuntimeError(
                f"Unexpected tax_provision demo totals: total_prov={total_provision_cents} "
                f"etr={ps.get('effective_tax_rate_pct')!r} rd_credit={rd_credit_cents} "
                f"dr={total_dr_cents} cr={total_cr_cents}"
            )

        merkle_root = str(res.get("taxprov_merkle_root", ""))
        if len(merkle_root) != 64 or any(ch not in "0123456789abcdef" for ch in merkle_root):
            raise RuntimeError(f"Invalid taxprov_merkle_root: {merkle_root!r}")

        rendered_md = str(res.get("rendered_markdown", ""))
        md_bytes = len(rendered_md.encode("utf-8"))
        if (
            md_bytes < 2000
            or "Omni-One ASC 740 Corporate Tax Provision" not in rendered_md
            or "$188,267.75" not in rendered_md
            or "22.15%" not in rendered_md
            or "$37,800.00" not in rendered_md
        ):
            raise RuntimeError(
                f"Tax provision Markdown render violated contract (bytes={md_bytes})"
            )

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="tax_provision",
        description=(
            "ASC 740 corporate tax provision, Schedule M-1, DTA/DTL, "
            "IRC §41 R&D credit & IRC §6655 safe harbor (5-way 0c proof)"
        ),
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="provisions/sec",
        notes=(
            f"TY2026 ($850k book -> $840k taxable, {perm_count} perm / {temp_count} temp) / "
            f"Total Prov $188,267.75 (ETR 22.15%) / R&D Credit $37,800.00 / "
            f"{quarter_count}Q safe harbor ($40,000.00 Q4 due) / {journal_count} JEs "
            f"($213,096.00 DR=CR) / {alert_count} alerts, 5-way 0c verified, RFC-6962 root, "
            f"md ({md_bytes:,} B)"
        ),
    )


def _bench_board_pack(*, quick: bool) -> BenchmarkResult:
    """42. 8-engine live Board Pack orchestrator, 100-pt governance rubric, depth-3 Merkle-of-Merkles & strict-CSP HTML."""
    from omni_one.packs.board_pack import (
        BOARD_PACK_HTML_CSP,
        generate_board_pack,
        verify_board_pack_merkle_chain,
    )

    warmups = 1 if quick else 3
    rounds = 3 if quick else 15
    pillar_count = 0
    governance_score = 0
    governance_grade = ""
    resolution_count = 0
    native_roots = 0
    derived_roots = 0
    html_bytes = 0
    md_bytes = 0

    def _run_once() -> None:
        nonlocal pillar_count, governance_score, governance_grade, resolution_count
        nonlocal native_roots, derived_roots, html_bytes, md_bytes
        res = generate_board_pack(demo=True, include_html=True)
        if res.get("schema_version") != "boardpack-1.0":
            raise RuntimeError(
                f"Unexpected board_pack schema_version: {res.get('schema_version')!r}"
            )
        if res.get("all_subengines_verified") is not True:
            raise RuntimeError("Board pack all_subengines_verified was not True")
        if res.get("merkle_chain_verified") is not True:
            raise RuntimeError("Board pack merkle_chain_verified was not True")
        if res.get("governance_score_valid") is not True:
            raise RuntimeError("Board pack governance_score_valid was not True")
        if res.get("strict_csp_html_verified") is not True:
            raise RuntimeError("Board pack strict_csp_html_verified was not True")
        if res.get("status") != "CRITICAL_GOVERNANCE_ALERT":
            raise RuntimeError(f"Unexpected board_pack status: {res.get('status')!r}")

        pillars = res.get("pillars", [])
        rubric = res.get("governance_rubric", [])
        resolutions = res.get("board_resolutions", [])
        chain = res.get("merkle_chain", {})

        pillar_count = int(res.get("pillar_count", 0))
        governance_score = int(res.get("governance_score", -1))
        governance_grade = str(res.get("governance_grade", ""))
        resolution_count = len(resolutions)
        native_roots = int(chain.get("native_root_count", 0))
        derived_roots = int(chain.get("derived_root_count", 0))

        if (
            pillar_count != 8
            or len(pillars) != 8
            or len(rubric) != 8
            or governance_score != 63
            or governance_grade != "D"
            or sum(int(r.get("max_points", 0)) for r in rubric) != 100
            or sum(int(r.get("earned_points", 0)) for r in rubric) != 63
            or resolution_count != 9
            or int(chain.get("leaf_count", 0)) != 8
            or int(chain.get("tree_depth", 0)) != 3
            or native_roots != 5
            or derived_roots != 3
        ):
            raise RuntimeError(
                f"Unexpected board_pack demo invariants: pillars={pillar_count} "
                f"score={governance_score} grade={governance_grade!r} "
                f"resolutions={resolution_count} roots={native_roots}+{derived_roots}"
            )

        merkle_root = str(res.get("board_pack_merkle_root", ""))
        if (
            len(merkle_root) != 64
            or any(ch not in "0123456789abcdef" for ch in merkle_root)
            or not merkle_root.startswith("cb9b0106")
        ):
            raise RuntimeError(f"Invalid or unexpected board_pack_merkle_root: {merkle_root!r}")

        verification = verify_board_pack_merkle_chain(res)
        if (
            verification.get("verified") is not True
            or verification.get("failed_checks")
            or verification.get("recomputed_root") != merkle_root
        ):
            raise RuntimeError(
                f"Board pack Merkle-of-Merkles verification failed: {verification!r}"
            )

        rendered_html = str(res.get("rendered_html", ""))
        html_bytes = len(rendered_html.encode("utf-8"))
        if (
            html_bytes <= 20000
            or not rendered_html.startswith("<!DOCTYPE html>")
            or BOARD_PACK_HTML_CSP not in rendered_html
            or "<svg" not in rendered_html
            or merkle_root not in rendered_html
        ):
            raise RuntimeError(f"Board pack HTML violated contract (bytes={html_bytes})")
        if (
            "http://" in rendered_html
            or "https://" in rendered_html
            or "<script" in rendered_html.lower()
        ):
            raise RuntimeError("Board pack HTML violated zero-CDN / zero-script CSP guarantee")

        rendered_md = str(res.get("rendered_markdown", ""))
        md_bytes = len(rendered_md.encode("utf-8"))
        if (
            md_bytes < 2000
            or "Omni-One Executive Board Pack" not in rendered_md
            or "63/100" not in rendered_md
            or merkle_root not in rendered_md
        ):
            raise RuntimeError(
                f"Board pack Markdown render violated contract (bytes={md_bytes})"
            )

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="board_pack",
        description=(
            "8-engine live Board Pack orchestrator, 100-pt governance rubric, "
            "depth-3 RFC-6962 Merkle-of-Merkles & strict-CSP zero-CDN HTML"
        ),
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="packs/sec",
        notes=(
            f"{pillar_count} live engines (8/8 verified) / Score {governance_score}/100 "
            f"(Grade {governance_grade}) / {resolution_count} resolutions / "
            f"Merkle-of-Merkles ({native_roots} native + {derived_roots} derived, depth 3, "
            f"root cb9b0106..., verified) / HTML ({html_bytes:,} B, strict CSP, zero CDN) / "
            f"md ({md_bytes:,} B)"
        ),
    )


def _bench_lease_accounting(*, quick: bool) -> BenchmarkResult:
    """43. FASB ASC 842 / IFRS 16 lease accounting, ROU amortization, maturity tie-out & CPA journal."""
    from omni_one.packs.lease_accounting import audit_leases

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    lease_count = 0
    op_count = 0
    fin_count = 0
    maturity_rows = 0
    journal_count = 0
    alert_count = 0
    md_bytes = 0

    def _run_once() -> None:
        nonlocal lease_count, op_count, fin_count, maturity_rows, journal_count, alert_count, md_bytes
        res = audit_leases(demo=True)
        if res.get("schema_version") != "lease842-1.0":
            raise RuntimeError(
                f"Unexpected lease_accounting schema_version: {res.get('schema_version')!r}"
            )
        if res.get("liability_conservation_verified") is not True:
            raise RuntimeError("Lease accounting liability_conservation_verified was not True")
        if res.get("rou_conservation_verified") is not True:
            raise RuntimeError("Lease accounting rou_conservation_verified was not True")
        if res.get("straight_line_verified") is not True:
            raise RuntimeError("Lease accounting straight_line_verified was not True")
        if res.get("maturity_tieout_verified") is not True:
            raise RuntimeError("Lease accounting maturity_tieout_verified was not True")
        if res.get("liability_split_verified") is not True:
            raise RuntimeError("Lease accounting liability_split_verified was not True")
        if res.get("journal_balanced") is not True:
            raise RuntimeError("Lease accounting journal_balanced was not True")
        if res.get("status") != "ASC842_COMPLIANT":
            raise RuntimeError(f"Unexpected lease_accounting status: {res.get('status')!r}")

        ps = res.get("portfolio_summary", {})
        leases = res.get("leases", [])
        maturity_schedule = res.get("maturity_schedule", [])
        journal_entries = res.get("journal_entries", [])
        alerts = res.get("alerts", [])

        lease_count = len(leases)
        op_count = int(ps.get("operating_lease_count", -1))
        fin_count = int(ps.get("finance_lease_count", -1))
        maturity_rows = len(maturity_schedule)
        journal_count = len(journal_entries)
        alert_count = len(alerts)

        init_rou_cents = int(ps.get("total_initial_rou_asset_cents", -1))
        init_liab_cents = int(ps.get("total_initial_lease_liability_cents", -1))
        total_dr_cents = int(res.get("total_debits_cents", -1))
        total_cr_cents = int(res.get("total_credits_cents", -1))

        if (
            lease_count != 3
            or op_count != 2
            or fin_count != 1
            or maturity_rows != 9
            or journal_count != 14
            or alert_count != 4
            or init_rou_cents != 67758419
            or abs(float(ps.get("total_initial_rou_asset_usd", -1.0)) - 677584.19) > 1e-6
            or init_liab_cents != 67358419
            or abs(float(ps.get("total_initial_lease_liability_usd", -1.0)) - 673584.19) > 1e-6
            or int(ps.get("short_term_liability_cents", -1)) != 22229141
            or int(ps.get("long_term_liability_cents", -1)) != 45129278
            or int(ps.get("total_undiscounted_payments_cents", -1)) != 74028960
            or int(ps.get("total_imputed_interest_cents", -1)) != 6670541
            or int(ps.get("period_total_lease_expense_cents", -1)) != 2382610
            or int(ps.get("period_cash_outflow_cents", -1)) != 1170000
            or abs(float(ps.get("weighted_avg_remaining_term_months", -1.0)) - 32.58) > 1e-6
            or abs(float(ps.get("weighted_avg_discount_rate_pct", -1.0)) - 6.52) > 1e-6
            or int(res.get("merkle_leaf_count", -1)) != 7
            or total_dr_cents != 70944981
            or total_cr_cents != 70944981
        ):
            raise RuntimeError(
                f"Unexpected lease_accounting demo totals: leases={lease_count} "
                f"rou={init_rou_cents} liab={init_liab_cents} "
                f"dr={total_dr_cents} cr={total_cr_cents}"
            )

        merkle_root = str(res.get("lease842_merkle_root", ""))
        if len(merkle_root) != 64 or any(ch not in "0123456789abcdef" for ch in merkle_root):
            raise RuntimeError(f"Invalid lease842_merkle_root: {merkle_root!r}")

        rendered_md = str(res.get("rendered_markdown", ""))
        md_bytes = len(rendered_md.encode("utf-8"))
        if (
            md_bytes < 2000
            or "Omni-One ASC 842 / IFRS 16 Lease Accounting" not in rendered_md
            or "$677,584.19" not in rendered_md
            or "$673,584.19" not in rendered_md
            or merkle_root not in rendered_md
        ):
            raise RuntimeError(
                f"Lease accounting Markdown render violated contract (bytes={md_bytes})"
            )

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="lease_accounting",
        description=(
            "FASB ASC 842 / IFRS 16 lease accounting, ROU/liability schedules, "
            "footnote maturity PV tie-out & CPA journal (6-way 0c proof)"
        ),
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="audits/sec",
        notes=(
            f"{lease_count} leases ({op_count} Op / {fin_count} Fin) / "
            f"Init ROU $677,584.19 / Init Liab $673,584.19 (ST $222,291.41 + LT $451,292.78) / "
            f"Undisc $740,289.60 ({maturity_rows} mat rows) / {journal_count} JEs ($709,449.81 DR=CR) / "
            f"{alert_count} alerts, 6-way 0c verified, RFC-6962 root, md ({md_bytes:,} B)"
        ),
    )


def _bench_valuation_engine(*, quick: bool) -> BenchmarkResult:
    """44. 5-Year CAPM/WACC DCF, 5x5 sensitivity matrix & Football Field comps valuation engine."""
    from omni_one.packs.valuation_engine import run_valuation

    warmups = 1 if quick else 5
    rounds = 5 if quick else 50
    forecast_years = 0
    method_count = 0
    alert_count = 0
    md_bytes = 0

    def _run_once() -> None:
        nonlocal forecast_years, method_count, alert_count, md_bytes
        res = run_valuation(demo=True)
        if res.get("schema_version") != "valuation-1.0":
            raise RuntimeError(
                f"Unexpected valuation_engine schema_version: {res.get('schema_version')!r}"
            )
        if res.get("ufcf_conservation_verified") is not True:
            raise RuntimeError("Valuation engine ufcf_conservation_verified was not True")
        if res.get("dcf_conservation_verified") is not True:
            raise RuntimeError("Valuation engine dcf_conservation_verified was not True")
        if res.get("ev_bridge_verified") is not True:
            raise RuntimeError("Valuation engine ev_bridge_verified was not True")
        if res.get("sensitivity_monotonicity_verified") is not True:
            raise RuntimeError("Valuation engine sensitivity_monotonicity_verified was not True")
        if res.get("status") != "TERMINAL_VALUE_HEAVY":
            raise RuntimeError(f"Unexpected valuation_engine status: {res.get('status')!r}")

        wb = res.get("wacc_breakdown", {})
        projs = res.get("projections", [])
        dcf = res.get("dcf_summary", {})
        sens = res.get("sensitivity_matrix", {})
        ff = res.get("football_field", [])
        alerts = res.get("alerts", [])

        forecast_years = len(projs)
        method_count = len(ff)
        alert_count = len(alerts)

        blended_ev_cents = int(dcf.get("blended_ev_cents", -1))
        blended_eq_cents = int(dcf.get("blended_equity_value_cents", -1))
        if (
            forecast_years != 5
            or method_count != 5
            or alert_count != 4
            or len(sens.get("wacc_axis_pct", [])) != 5
            or len(sens.get("growth_axis_pct", [])) != 5
            or len(sens.get("ev_grid_cents", [])) != 5
            or abs(float(wb.get("cost_of_equity_pct", -1.0)) - 13.625) > 1e-6
            or abs(float(wb.get("wacc_pct", -1.0)) - 12.48125) > 1e-6
            or int(dcf.get("pv_explicit_ufcf_cents", -1)) != 582442634
            or int(dcf.get("ev_gordon_cents", -1)) != 2223923444
            or int(dcf.get("ev_exit_mult_cents", -1)) != 2691564118
            or blended_ev_cents != 2457743781
            or abs(float(dcf.get("blended_ev_usd", -1.0)) - 24577437.81) > 1e-6
            or blended_eq_cents != 2484743781
            or abs(float(dcf.get("blended_equity_value_usd", -1.0)) - 24847437.81) > 1e-6
            or int(dcf.get("net_debt_cents", 0)) != -27000000
            or int(dcf.get("fully_diluted_shares", -1)) != 17014513
            or abs(float(dcf.get("implied_share_price_usd", -1.0)) - 1.4604) > 1e-6
            or abs(float(dcf.get("rule_of_40_score_pct", -1.0)) - 50.0) > 1e-6
            or dcf.get("rule_of_40_outperformer") is not True
            or int(res.get("merkle_leaf_count", -1)) != 13
        ):
            raise RuntimeError(
                f"Unexpected valuation_engine demo totals: blended_ev={blended_ev_cents} "
                f"blended_eq={blended_eq_cents} wacc={wb.get('wacc_pct')!r}"
            )

        merkle_root = str(res.get("valuation_merkle_root", ""))
        if len(merkle_root) != 64 or any(ch not in "0123456789abcdef" for ch in merkle_root):
            raise RuntimeError(f"Invalid valuation_merkle_root: {merkle_root!r}")

        rendered_md = str(res.get("rendered_markdown", ""))
        md_bytes = len(rendered_md.encode("utf-8"))
        if (
            md_bytes < 2000
            or "Omni-One M&A & Fundraising Valuation Report" not in rendered_md
            or "$24,577,437.81" not in rendered_md
            or "$24,847,437.81" not in rendered_md
            or merkle_root not in rendered_md
        ):
            raise RuntimeError(
                f"Valuation engine Markdown render violated contract (bytes={md_bytes})"
            )

    samples_ms = _measure_callable(_run_once, warmups=warmups, rounds=rounds)
    return _summarize(
        name="valuation_engine",
        description=(
            "5-Year CAPM/WACC DCF, dual terminal value, 5x5 sensitivity grid & "
            "5-method Football Field comps triangulation (4-way proof)"
        ),
        primary_metric="latency_ms",
        samples_ms=samples_ms,
        warmups=warmups,
        rounds=rounds,
        work_units=1,
        throughput_unit="valuations/sec",
        notes=(
            f"{forecast_years}Y DCF (WACC 12.48125% / g 3.00% / 9.0x) / "
            f"Blended EV $24,577,437.81 -> Equity $24,847,437.81 ($1.4604/sh) / "
            f"5x5 grid + {method_count} Football Field methods (Rule-of-40 50.0%) / "
            f"{alert_count} alerts, 4-way verified, RFC-6962 root, md ({md_bytes:,} B)"
        ),
    )


def _select_benchmarks(filter_pattern: str | None) -> tuple[str, ...]:
    """Filter `BENCHMARK_IDS` by optional comma-separated case-insensitive substrings."""
    if not filter_pattern or not filter_pattern.strip():
        return BENCHMARK_IDS
    tokens = [tok.strip().lower() for tok in filter_pattern.split(",") if tok.strip()]
    if not tokens:
        return BENCHMARK_IDS
    selected = tuple(bid for bid in BENCHMARK_IDS if any(tok in bid.lower() for tok in tokens))
    if not selected:
        available = ", ".join(BENCHMARK_IDS)
        raise ValueError(f"No benchmarks matched --filter={filter_pattern!r}. Available IDs: {available}")
    return selected


def run_benchmarks(*, quick: bool = False, filter_pattern: str | None = None) -> BenchmarkReport:
    """Execute Omni-One v4.1.0 platform benchmarks (44-Engine Suite) in an isolated environment."""
    selected = _select_benchmarks(filter_pattern)
    t_start = time.perf_counter()
    env_info = _collect_environment()
    needs_demo = bool(
        set(selected)
        & {
            "morning_brief_html_ms",
            "accounting_ledger",
            "audit_packet_zip",
            "fx_normalize",
            "notify_formats",
            "pricing_optimizer",
        }
    )
    with tempfile.TemporaryDirectory(prefix="omni_one_bench_") as tmp_str:
        tmp_dir = Path(tmp_str)
        with _isolated_omni_env(tmp_dir):
            demo = _build_shared_demo_bundle(tmp_dir) if needs_demo else None
            results: list[BenchmarkResult] = []
            for bid in selected:
                if bid == "cold_import_ms":
                    results.append(_bench_cold_import(quick=quick))
                elif bid == "omnichannel_ingest_rows_per_sec":
                    results.append(_bench_omnichannel_ingest(tmp_dir, quick=quick))
                elif bid == "daily_close_with_vcp_ms":
                    results.append(_bench_daily_close_with_vcp(tmp_dir, quick=quick))
                elif bid == "vcp_merkle_tree_500_claims_ms":
                    results.append(_bench_vcp_merkle_tree_500_claims(quick=quick))
                elif bid == "vcp_selective_disclosure_verify_per_sec":
                    results.append(_bench_vcp_selective_disclosure(quick=quick))
                elif bid == "morning_brief_html_ms":
                    assert demo is not None
                    results.append(_bench_morning_brief_html(demo, quick=quick))
                elif bid == "accounting_ledger":
                    assert demo is not None
                    results.append(_bench_accounting_ledger(demo, quick=quick))
                elif bid == "close_diff":
                    results.append(_bench_close_diff(quick=quick))
                elif bid == "audit_packet_zip":
                    assert demo is not None
                    results.append(_bench_audit_packet_zip(tmp_dir, demo, quick=quick))
                elif bid == "fx_normalize":
                    assert demo is not None
                    results.append(_bench_fx_normalize(demo, quick=quick))
                elif bid == "margin_sentinel":
                    results.append(_bench_margin_sentinel(quick=quick))
                elif bid == "notify_formats":
                    assert demo is not None
                    results.append(_bench_notify_formats(demo, quick=quick))
                elif bid == "fee_auditor":
                    results.append(_bench_fee_auditor(quick=quick))
                elif bid == "portfolio_consolidator":
                    results.append(_bench_portfolio_consolidator(quick=quick))
                elif bid == "cash_runway":
                    results.append(_bench_cash_runway(quick=quick))
                elif bid == "cohort_ltv":
                    results.append(_bench_cohort_ltv(quick=quick))
                elif bid == "tax_season":
                    results.append(_bench_tax_season(quick=quick))
                elif bid == "pricing_optimizer":
                    assert demo is not None
                    results.append(_bench_pricing_optimizer(demo, quick=quick))
                elif bid == "landed_cost":
                    results.append(_bench_landed_cost(quick=quick))
                elif bid == "dead_stock":
                    results.append(_bench_dead_stock(quick=quick))
                elif bid == "ad_roas":
                    results.append(_bench_ad_roas(quick=quick))
                elif bid == "cfo_orchestrator":
                    results.append(_bench_cfo_orchestrator(quick=quick))
                elif bid == "subscription_metrics":
                    results.append(_bench_subscription_metrics(quick=quick))
                elif bid == "nexus_monitor":
                    results.append(_bench_nexus_monitor(quick=quick))
                elif bid == "payout_reconciler":
                    results.append(_bench_payout_reconciler(quick=quick))
                elif bid == "chargeback_shield":
                    results.append(_bench_chargeback_shield(quick=quick))
                elif bid == "financial_statements":
                    results.append(_bench_financial_statements(quick=quick))
                elif bid == "warehouse_rebalancer":
                    results.append(_bench_warehouse_rebalancer(quick=quick))
                elif bid == "ar_aging":
                    results.append(_bench_ar_aging(quick=quick))
                elif bid == "promo_auditor":
                    results.append(_bench_promo_auditor(quick=quick))
                elif bid == "budget_variance":
                    results.append(_bench_budget_variance(quick=quick))
                elif bid == "supplier_scorecard":
                    results.append(_bench_supplier_scorecard(quick=quick))
                elif bid == "payroll_burden":
                    results.append(_bench_payroll_burden(quick=quick))
                elif bid == "shipping_auditor":
                    results.append(_bench_shipping_auditor(quick=quick))
                elif bid == "cap_table":
                    results.append(_bench_cap_table(quick=quick))
                elif bid == "intercompany_consolidation":
                    results.append(_bench_intercompany_consolidation(quick=quick))
                elif bid == "debt_covenants":
                    results.append(_bench_debt_covenants(quick=quick))
                elif bid == "rev_rec":
                    results.append(_bench_rev_rec(quick=quick))
                elif bid == "treasury_sweep":
                    results.append(_bench_treasury_sweep(quick=quick))
                elif bid == "inventory_costing":
                    results.append(_bench_inventory_costing(quick=quick))
                elif bid == "tax_provision":
                    results.append(_bench_tax_provision(quick=quick))
                elif bid == "board_pack":
                    results.append(_bench_board_pack(quick=quick))
                elif bid == "lease_accounting":
                    results.append(_bench_lease_accounting(quick=quick))
                elif bid == "valuation_engine":
                    results.append(_bench_valuation_engine(quick=quick))
                else:  # pragma: no cover
                    raise ValueError(f"Unknown benchmark ID: {bid}")
    elapsed = time.perf_counter() - t_start
    return BenchmarkReport(
        suite="omni-one-core-benchmarks",
        mode="quick" if quick else "full",
        environment=env_info,
        results=results,
        total_elapsed_s=round(elapsed, 3),
    )


# ---------------------------------------------------------------------------
# Formatters (ASCII table, JSON, Markdown)
# ---------------------------------------------------------------------------


def _fmt_ms(val: float) -> str:
    if val >= 100.0:
        return f"{val:,.1f} ms"
    if val >= 1.0:
        return f"{val:,.2f} ms"
    return f"{val:,.3f} ms"


def _fmt_throughput(val: float, unit: str) -> str:
    if val >= 1000.0:
        return f"{val:,.0f} {unit}"
    return f"{val:,.1f} {unit}"


def format_ascii_table(report: BenchmarkReport) -> str:
    """Format benchmark results as a crisp fixed-width ASCII table."""
    env = report.environment
    headers = ["Benchmark", "Median", "p95", "Min", "Throughput", "Rounds"]
    rows: list[list[str]] = []
    for r in report.results:
        rows.append(
            [
                r.name,
                _fmt_ms(r.median_ms),
                _fmt_ms(r.p95_ms),
                _fmt_ms(r.min_ms),
                _fmt_throughput(r.throughput, r.throughput_unit),
                f"{r.warmups}w/{r.rounds}r",
            ]
        )

    widths = [
        max(len(h), *(len(row[i]) for row in rows)) if rows else len(h)
        for i, h in enumerate(headers)
    ]
    right_align = {1, 2, 3, 4, 5}

    def _border(ch: str = "-") -> str:
        return "+" + "+".join(ch * (w + 2) for w in widths) + "+"

    def _row_line(cols: list[str]) -> str:
        cells = [
            f" {col.rjust(widths[i])} " if i in right_align else f" {col.ljust(widths[i])} "
            for i, col in enumerate(cols)
        ]
        return "|" + "|".join(cells) + "|"

    count = len(report.results)
    noun = "workload" if count == 1 else "workloads"
    lines = [
        f"Omni-One Benchmark Suite ({report.mode} mode) — Python {env.python_version} | {env.os} | {env.cpu_count} vCPU",
        _border("-"),
        _row_line(headers),
        _border("="),
        *(_row_line(row) for row in rows),
        _border("-"),
        f"Completed {count} {noun} in {report.total_elapsed_s:.2f}s (offline, $0 LLM spend, zero external deps).",
    ]
    return "\n".join(lines)


def render_json(report: BenchmarkReport) -> str:
    """Serialize a BenchmarkReport to deterministic indented JSON."""
    return json.dumps(report.to_dict(), indent=2) + "\n"


def render_markdown(report: BenchmarkReport) -> str:
    """Render a publication-grade Markdown benchmark report for `docs/BENCHMARKS.md`."""
    env = report.environment
    table_rows = [
        f"| `{r.name}` | {_fmt_ms(r.median_ms)} | {_fmt_ms(r.p95_ms)} | {_fmt_ms(r.min_ms)} | "
        f"**{_fmt_throughput(r.throughput, r.throughput_unit)}** | {r.warmups}w / {r.rounds}r | {r.notes} |"
        for r in report.results
    ]
    workload_bullets = [
        f"- **`{r.name}`** — {r.description}. ({r.notes}; measured median {_fmt_ms(r.median_ms)}, p95 {_fmt_ms(r.p95_ms)}, min {_fmt_ms(r.min_ms)}, throughput {_fmt_throughput(r.throughput, r.throughput_unit)}.)"
        for r in report.results
    ]
    source_rows = [
        f"| `{r.name}` | {_SOURCE_MODULES.get(r.name, '`src/omni_one/`')} |"
        for r in report.results
    ]

    return "\n".join(
        [
            "# Omni-One Performance Benchmarks",
            "",
            "> **Omni-One v4.1.0 — 44-Engine Platform Benchmarks — Measured, reproducible, offline wall-clock benchmarks across all 44 Omni-One v2.0–v4.1 deterministic engines: cold start, omnichannel ingestion, daily close + VCP v1 Merkle proofs, zero-CDN HTML, double-entry ledger, close diff, 13-file self-verifying audit packet ZIP, cross-border FX normalization, Margin Sentinel, multi-channel notifications, fee overcharge auditor, multi-shop portfolio consolidation, working-capital cash runway, privacy-safe cohort retention & RFM/LTV, IRS Form 1099-K / Schedule C tax-season reconciliation, unit-economics SKU pricing & bundle optimization, Hamilton exact landed-cost apportionment & tariff margin shield, inventory dead-stock carrying-bleed & liquidation planner, multi-channel ad-spend POAS & zero-sum Hamilton stop-loss reallocation, 10-engine RFC-6962 Merkle-sealed Autonomous CFO Decision Brief orchestration, recurring-revenue MRR/ARR waterfall & dunning recovery, 51-jurisdiction US Wayfair economic sales-tax nexus monitoring, multi-processor payout & bank-settlement reconciliation, Visa VAMP / Mastercard ECP chargeback & privacy-safe return-fraud defense, GAAP 3-statement financial packages (P&L, comparative Balance Sheet, ASC 230 Cash Flows) with 4-way 0c tie-out & strict-CSP HTML lender packs, multi-warehouse statistical safety-stock & positive-ROI inventory rebalancing, B2B wholesale AR aging / DSO / ASC 326 CECL bad-debt allowance & credit-hold shield, promo/coupon leak & discount-stacking margin-erosion auditing, FP&A operating Budget-vs-Actuals / SKU price-volume decomposition & full-year reforecasting, supplier OTIF/fill/defect 100-point scorecard & unit cost-creep auditing, employer payroll burden / wage-cap FICA & FUTA / marginal commissions / LER & balanced accrual journal auditing, parcel shipping carrier invoice / DIM-weight trap & Guaranteed Service Refund (GSR) auditing, startup cap table / YC Post-Money SAFE & convertible note dilution / option-pool shuffle & rational Nash exit waterfall modeling, multi-entity ASC 830 FX translation & ASC 810 intercompany elimination consolidation, multi-facility debt amortization / 5-covenant bank compliance & SOFR rate-shock stress testing, ASC 606 multi-element Hamilton SSP allocation / deferred revenue rollforward waterfall & ST/LT liability splitting, corporate treasury FDIC charter-cap sweep / ACT/360 US T-Bill yield-ladder & state-tax-equivalent yield optimization, ASC 330 3-method perpetual inventory valuation (FIFO/LIFO/Moving Weighted-Average) / LIFO reserve duality & LCNRV write-down auditing, ASC 740 corporate income tax provision / Schedule M-1 / DTA-DTL / IRC §41 R&D credit & IRC §6655 Hamilton safe-harbor planning, 8-engine live Board Pack orchestration with 100-point governance rubric, depth-3 RFC-6962 Merkle-of-Merkles provenance & strict-CSP zero-CDN printable HTML packets, FASB ASC 842 / IFRS 16 lease accounting / ROU & liability amortization / footnote maturity PV tie-out & balanced CPA journals, and 5-year CAPM/WACC DCF / dual terminal value / 5x5 sensitivity grid & Football Field comps valuation triangulation.**",
            "",
            "All measurements below are captured directly by [`benchmarks/bench_suite.py`](../benchmarks/bench_suite.py) with `SELLER_LLM=mock` and `SELLER_MAX_LLM_USD=0.0` (zero network I/O, zero LLM token spend, zero third-party benchmark libraries).",
            "",
            "---",
            "",
            "## Summary Results",
            "",
            "| Benchmark | Median | p95 | Min | Throughput | Warmup / Rounds | Workload Notes |",
            "|---|---:|---:|---:|---:|---:|---|",
            *table_rows,
            "",
            f"*Total suite wall time: `{report.total_elapsed_s:.2f}s` (`{report.mode}` mode, `{len(report.results)}` workloads, recorded `{env.timestamp_utc}`).*",
            "",
            "---",
            "",
            "## Reference Environment",
            "",
            "| Property | Value |",
            "|---|---|",
            f"| **Operating System** | `{env.os}` (`{env.platform}`) |",
            f"| **CPU Architecture** | `{env.machine}` |",
            f"| **CPU Model** | `{env.cpu_model}` |",
            f"| **Logical CPUs** | `{env.cpu_count}` |",
            f"| **Python Runtime** | `{env.python_implementation} {env.python_version}` |",
            f"| **Omni-One Version** | `{env.omni_one_version}` |",
            f"| **Recorded (UTC)** | `{env.timestamp_utc}` |",
            "",
            "---",
            "",
            "## Workload Breakdown",
            "",
            *workload_bullets,
            "",
            "### Source Modules Under Test",
            "",
            "| Benchmark | Primary Code Paths |",
            "|---|---|",
            *source_rows,
            "",
            "---",
            "",
            "## Methodology",
            "",
            "1. **Monotonic Wall-Clock Timing:** Every measured sample uses `time.perf_counter()` (highest-resolution monotonic clock available on the host OS). For `cold_import_ms`, timing happens inside a fresh Python subprocess so module import caches (`sys.modules`) start completely cold on every sample.",
            "2. **Isolated Warmups & GC Hygiene:** Each in-process workload executes explicit warmup passes before recording timed rounds and invokes `gc.collect()` between measured rounds to avoid cross-sample garbage-collection jitter.",
            "3. **Percentile Calculation:** `Median` is exact `statistics.median`; `p95` uses linear interpolation (`R-7`) across sorted sample latencies. Throughput is computed from the median latency (`work_units / (median_ms / 1000)`).",
            "4. **Deterministic Synthetic Inputs & Sandboxed Storage:** All multi-channel CSVs, demo shop folders, 500-claim VCP trees, 14-day sentinel series, multi-channel fee streams, 3-shop cross-border portfolios, 30-day working-capital runway scenarios, 4-month multi-channel customer cohort histories, 12-close annual 1099-K tax-season inputs, golden 4-SKU unit-economics closes, 4-SKU multi-category import shipments, 6-SKU multi-class inventory aging snapshots, 6-campaign multi-channel ad-spend fixtures, full 10-engine Autonomous CFO brief demo packs, 15-account DTC subscription ledgers, trailing-12-month US multi-state order datasets, multi-processor payout & bank settlement datasets, 350-order Visa VAMP / Mastercard ECP chargeback & return event streams, quarterly GAAP 3-statement financial periods, 4-node / 4-SKU multi-warehouse inventory networks, 6-account / 10-invoice B2B wholesale AR ledgers, 19-order Q4 promo/coupon stacking & leak streams, 8-line / 4-SKU FY2026 YTD-Q3 FP&A operating budget plans, 14-PO / 4-supplier OTIF & unit cost-creep procurement streams, 6-employee (5.5 FTE) monthly employer payroll burden & marginal-commission rosters, 16-shipment / 4-carrier parcel invoice, DIM-weight & GSR batches, Series A startup cap table payloads (2 YC Post-Money SAFEs + 1 convertible note + 10% option-pool shuffle + 4 exit scenarios), 3-entity international holding-group trial balances (`US-OPCO` USD + `UK-SUBCO` GBP + `IP-HOLDCO` USD with 5 intercompany pairs), 4-facility corporate debt portfolios (SBA 7(a) term loan + floating SOFR revolver + Shopify Capital RBF + ASC 842 equipment lease across 5 bank covenants and 4 SOFR rate shocks), 4-contract / 6-obligation ASC 606 multi-element revenue schedules (point-in-time, milestone, 12m/24m/6m ratable, credit memo, and proportional gift-card breakage across a 25-month horizon), 3-bank `$1,450,000.00` corporate treasury portfolios (`$800,000.00` pre-sweep uninsured across 3 charters, 4-charter ICS sweep network, T+0 Treasury MMF, and 4W/13W/26W ACT/360 US T-Bill ladder at 9.30% state / 24.00% federal tax rates), 3-SKU / 940-unit `$40,060.00` GAFS perpetual ASC 330 inventory ledgers (inflationary hardware, seasonal LCNRV markdown drinkware, and volatile-cost accessories), C-Corp TY2026 ASC 740 corporate tax provision fixtures (`$850,000.00` pre-tax book income, 3 permanent / 4 temporary M-1 adjustments, 21.0% federal + 6.5% state -> 26.135% combined enacted rate, `$420,000.00` QRE 14% ASC R&D credit, and `$160,000.00` IRC §6655 safe harbor), 8-engine institutional Board Pack payloads (GAAP 3-Statements, Recurring Revenue Subscriptions, Working-Capital Cash Runway, Cap Table, Debt Covenants, Treasury FDIC Sweep, ASC 606 Rev-Rec, and Multi-Entity ASC 830/810 Intercompany Consolidation), 3-lease ASC 842 / IFRS 16 commerce portfolios (36m Dallas warehouse operating lease with 3% escalation & 2 free-rent months + 24m flagship retail studio operating lease + 36m packaging equipment finance lease), and 5-year high-growth CAPM/WACC DCF + comps valuation models (`$6.0M` LTM revenue, `12.48125%` WACC, `3.00%` terminal growth, `9.0x` exit EBITDA, `17,014,513` FD shares, 5x5 sensitivity grid, and 5-method Football Field) are generated deterministically inside an ephemeral `tempfile.TemporaryDirectory()`. `OMNI_DATA_DIR` and `DUCKDB_PATH` are isolated to the temporary directory and restored on exit so running benchmarks never modifies repository state.",
            "5. **Zero-LLM-Arithmetic Verification:** Every timed call asserts domain invariants (exact ingested row counts, golden `true_profit == 169.09`, 64-hex-char SHA-256 Merkle roots, valid inclusion proofs, `<55 KB` strict-CSP HTML, exact balanced Decimal cent debits/credits, `$0.00` close-diff bridge residual, 13-file deterministic ZIP + 8/8 verification, 0 minor-unit FX/portfolio P&L residuals, intact VCP hash chains, exact fee overcharge cents & dispute tickets, 10/10 portfolio rollup verification, 30/30 per-day exact-cent runway conservation + 4-term supplier what-if sweep, SHA-256 PII-redacted 36-customer/75-order cohort & 6-segment RFM partition conservation, `reconciliation_verified is True` + `0`-cent Schedule C residual + exact 4-quarter Form 1040-ES cent conservation + CPA CSV export, 4-SKU break-even/floor/target ordering + constant-elasticity Lerner non-regression + shipping-amortized 2-pack/3-pack bundle savings, `apportionment_verified is True` + `0`-cent Hamilton apportionment residual + 4-point tariff stress monotonicity + 4-SKU `cost_catalog_patch`, `capital_conservation_verified is True` + all 5 aging classifications + carrying-cost bleed + 5-tier cash-positive liquidation markdown ladders, `budget_conservation_verified is True` + all 4 POAS verdicts + zero-sum Hamilton reallocation + positive 30-day profit lift, 10-engine `cfo_orchestrator` `cfo_brief_merkle_root` + 10/10 RFC-6962 inclusion proofs + `impact_conservation_verified is True` + strict-CSP zero-CDN HTML rendering, `subscription_metrics` `mrr_conservation_verified is True` + `ending_mrr_cents == 106600` + `arr_cents == 1279200` + NRR/GRR bounds + terminal report rendering, `nexus_monitor` `sales_conservation_verified is True` + `jurisdiction_count == 51` + `triggered_count == 2` + `total_estimated_exposure_cents == 1479168` + terminal report rendering, `payout_reconciler` `reconciliation_conservation_verified is True` + `clearing_journal_balanced is True` + `total_expected_payout_cents == 1959556` + `total_bank_deposited_cents == 1655191` + terminal report rendering, `chargeback_shield` `loss_conservation_verified is True` + `pii_redacted is True` + `dispute_rate_bps == 114` + `total_combined_loss_cents == 158400` + `visa_vamp_status == 'BREACH'` + terminal report rendering, `financial_statements` `three_statement_tied_out is True` + `balance_sheet_balanced is True` + `net_income_cents == 5662760` + `total_assets_cents == 46736000` + `len(html_report) > 5000` strict-CSP zero-CDN HTML + terminal report rendering, `warehouse_rebalancer` `unit_conservation_verified is True` + `financial_conservation_verified is True` + `total_units_transferred == 1350` + `total_net_roi_cents == 3260200` + `transfer_count == 5` + terminal report rendering, `ar_aging` `ar_conservation_verified is True` + `allowance_conservation_verified is True` + `total_open_ar_cents == 5180000` + `bad_debt_allowance_cents == 485275` + `net_realizable_ar_cents == 4694725` + terminal report rendering, `promo_auditor` `discount_conservation_verified is True` + `profit_conservation_verified is True` + `total_discount_cents == 60075` + `negative_margin_bleed_cents == 11375` + `projected_30d_margin_saved_cents == 76393` + terminal report rendering, `budget_variance` `variance_conservation_verified is True` + `pv_conservation_verified is True` + `reforecast_conservation_verified is True` + `net_income_variance_cents == -1542040` + `full_year_reforecast_net_income_cents == 15497160` + terminal report rendering, `supplier_scorecard` `creep_conservation_verified is True` + `score_conservation_verified is True` + `total_overcharge_cents == 115650` + `total_defect_loss_cents == 98890` + `total_recoverable_cents == 214540` + terminal report rendering, `payroll_burden` `payroll_conservation_verified is True` + `journal_balanced is True` + `total_fully_loaded_cents == 4254386` + `total_gross_pay_cents == 3655200` + `total_employer_burden_cents == 599186` + terminal report rendering, `shipping_auditor` `shipping_conservation_verified is True` + `total_billed_cents == 53700` + `total_claimable_refund_cents == 14960` + `total_optimization_savings_cents == 5550` + `total_recoverable_cents == 20510` + terminal report rendering, `cap_table` `schema_version == 'captable-1.0'` + `share_conservation_verified is True` + `ownership_conservation_verified is True` + `exit_conservation_verified is True` + `17,014,513` FD shares + `10000` bps Hamilton ownership + 4/4 `0c` exit scenarios + RFC-6962 `cap_table_merkle_root` + Markdown rendering, `intercompany_consolidation` `schema_version == 'interco-1.0'` + `all_entities_balanced is True` + `eliminations_balanced is True` + `consolidated_balanced is True` + `consolidation_conservation_verified is True` + `cta_conservation_verified is True` + RFC-6962 `consolidation_merkle_root` + Markdown rendering, `debt_covenants` `schema_version == 'debt-1.0'` + `amortization_conservation_verified is True` + `debt_service_conservation_verified is True` + `journal_balanced is True` + golden Total Debt `$1,180,000.00` + 5 covenants / 4 SOFR shocks + RFC-6962 `debt_merkle_root` + Markdown rendering, `rev_rec` `schema_version == 'revrec-1.0'` + `ssp_conservation_verified is True` + `recognition_conservation_verified is True` + `rollforward_conservation_verified is True` + `liability_split_verified is True` + `journal_balanced is True` + golden Ending Deferred `$80,400.00` (ST `$60,400.00` / LT `$20,000.00`) + RFC-6962 `revrec_merkle_root` + Markdown rendering, `treasury_sweep` `schema_version == 'treasury-1.0'` + `sweep_conservation_verified is True` + `transfer_conservation_verified is True` + `fdic_compliance_verified is True` + `liquidity_floor_verified is True` + `journal_balanced is True` + golden Total Cash `$1,450,000.00` + Post-Sweep Uninsured `$0.00` + incremental gross yield `+$53,114.92/yr` + RFC-6962 `treasury_merkle_root` + Markdown rendering, `inventory_costing` `schema_version == 'invcost-1.0'` + `gafs_conservation_verified is True` + `unit_conservation_verified is True` + `lifo_reserve_verified is True` + `lcnrv_conservation_verified is True` + `journal_balanced is True` + golden GAFS `$40,060.00` + LIFO Reserve `$1,895.00` + LCNRV Write-Down `$1,200.00` + RFC-6962 `invcost_merkle_root` + Markdown rendering, `tax_provision` `schema_version == 'taxprov-1.0'` + `m1_bridge_verified is True` + `provision_conservation_verified is True` + `etr_reconciliation_verified is True` + `quarterly_schedule_verified is True` + `journal_balanced is True` + golden Total Tax Provision `$188,267.75` (`ETR 22.15%`) + IRC §41 R&D Credit `$37,800.00` + RFC-6962 `taxprov_merkle_root` + Markdown rendering, `board_pack` `schema_version == 'boardpack-1.0'` + `pillar_count == 8` + `all_subengines_verified is True` + `merkle_chain_verified is True` + `governance_score_valid is True` + `strict_csp_html_verified is True` + golden Board Readiness Score `63/100` (`D`) + depth-3 RFC-6962 Merkle-of-Merkles `board_pack_merkle_root` (`cb9b0106...`) + independent `verify_board_pack_merkle_chain()` + strict-CSP zero-CDN HTML (`> 20,000 B`) + Markdown rendering, `lease_accounting` `schema_version == 'lease842-1.0'` + `liability_conservation_verified is True` + `rou_conservation_verified is True` + `straight_line_verified is True` + `maturity_tieout_verified is True` + `liability_split_verified is True` + `journal_balanced is True` + golden Initial ROU `$677,584.19` + Initial Liability `$673,584.19` + RFC-6962 `lease842_merkle_root` + Markdown rendering, and `valuation_engine` `schema_version == 'valuation-1.0'` + `ufcf_conservation_verified is True` + `dcf_conservation_verified is True` + `ev_bridge_verified is True` + `sensitivity_monotonicity_verified is True` + golden Blended EV `$24,577,437.81` + Equity Value `$24,847,437.81` + RFC-6962 `valuation_merkle_root` + Markdown rendering) so fast failures cannot masquerade as fast performance.",
            "",
            "### Design Drivers",
            "",
            "- **Sub-20 ms cold start & Quad-Facade modular architecture:** `src/omni_one/__init__.py` uses PEP 562 `__getattr__` lazy exports paired with thin MCP, CLI, REST API, and Python SDK entrypoint facades ([`ADR-0008`](./adr/0008-modular-cli-and-mcp-facades.md), [`ADR-0009`](./adr/0009-triple-facade-api-modularization.md), [`ADR-0011`](./adr/0011-quad-facade-sdk-and-cfo-orchestration.md)) so importing `omni_one` avoids eagerly loading FastAPI, DuckDB, pandas, or matplotlib.",
            "- **End-to-end daily close, 10-engine Autonomous CFO & 8-engine Board Pack orchestration timing:** `daily_close_with_vcp_ms` measures the complete default close path (4-layer pipeline, matplotlib summary chart, scenario engine, SKU P&L, profit playbooks, and RFC-6962 VCP sealing), `cfo_orchestrator` measures the full fan-out/fan-in orchestration of 10 deterministic Seller OS engines + RFC-6962 `cfo_brief_merkle_root` + 10/10 inclusion proofs + strict-CSP HTML + `verify_cfo_brief()` ([`ADR-0011`](./adr/0011-quad-facade-sdk-and-cfo-orchestration.md)), and `board_pack` measures live composition of all 8 institutional corporate-finance pillars, 100-point governance rubric scoring, depth-3 RFC-6962 Merkle-of-Merkles sealing + `verify_board_pack_merkle_chain()`, and strict-CSP zero-CDN printable board HTML ([`ADR-0021`](./adr/0021-v40-tax-provision-and-board-pack-orchestrator.md)).",
            "- **Omni-One v4.1.0 — 44-Engine Platform Benchmarks — Pure-Python integer/Decimal accounting, Hamilton apportionment & cryptographic verification:** All v2.2–v4.1 sidecar engines (`accounting_ledger`, `close_diff`, `audit_packet_zip`, `fx_normalize`, `margin_sentinel`, `notify_formats`, `fee_auditor`, `portfolio_consolidator`, `cash_runway`, `cohort_ltv`, `tax_season`, `pricing_optimizer`, `landed_cost`, `dead_stock`, `ad_roas`, `cfo_orchestrator`, `subscription_metrics`, `nexus_monitor`, `payout_reconciler`, `chargeback_shield`, `financial_statements`, `warehouse_rebalancer`, `ar_aging`, `promo_auditor`, `budget_variance`, `supplier_scorecard`, `payroll_burden`, `shipping_auditor`, `cap_table`, `intercompany_consolidation`, `debt_covenants`, `rev_rec`, `treasury_sweep`, `inventory_costing`, `tax_provision`, `board_pack`, `lease_accounting`, `valuation_engine`) execute in pure Python stdlib with exact `Decimal` / `Fraction` integer minor-unit arithmetic ([`ADR-0010`](./adr/0010-exact-apportionment-and-zero-penny-drift.md), [`ADR-0012`](./adr/0012-recurring-revenue-and-economic-nexus.md), [`ADR-0013`](./adr/0013-payout-reconciliation-and-chargeback-shield.md), [`ADR-0014`](./adr/0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md), [`ADR-0015`](./adr/0015-b2b-ar-aging-and-promo-margin-auditor.md), [`ADR-0016`](./adr/0016-fpa-budget-variance-and-supplier-scorecard.md), [`ADR-0017`](./adr/0017-payroll-burden-and-shipping-dim-auditor.md), [`ADR-0018`](./adr/0018-cap-table-and-intercompany-consolidation.md), [`ADR-0019`](./adr/0019-debt-covenants-and-asc606-rev-rec.md), [`ADR-0020`](./adr/0020-treasury-sweep-and-inventory-costing.md), [`ADR-0021`](./adr/0021-v40-tax-provision-and-board-pack-orchestrator.md), [`ADR-0022`](./adr/0022-asc842-lease-accounting-and-dcf-valuation.md)) and RFC-6962 / RFC-8785 cryptographic sealing—delivering sub-millisecond to low-millisecond latencies with zero LLM token spend.",
            "- **Related architecture decisions:** See [`docs/adr/README.md`](./adr/README.md) (`ADR-0001`..`ADR-0022`), including [`ADR-0005`](./adr/0005-self-verifying-audit-packets.md), [`ADR-0006`](./adr/0006-robust-mad-iqr-margin-sentinel.md), [`ADR-0007`](./adr/0007-portfolio-merkle-consolidation.md), [`ADR-0008`](./adr/0008-modular-cli-and-mcp-facades.md), [`ADR-0009`](./adr/0009-triple-facade-api-modularization.md), [`ADR-0010`](./adr/0010-exact-apportionment-and-zero-penny-drift.md), [`ADR-0011`](./adr/0011-quad-facade-sdk-and-cfo-orchestration.md), [`ADR-0012`](./adr/0012-recurring-revenue-and-economic-nexus.md), [`ADR-0013`](./adr/0013-payout-reconciliation-and-chargeback-shield.md), [`ADR-0014`](./adr/0014-gaap-three-statement-tie-out-and-warehouse-rebalancing.md), [`ADR-0015`](./adr/0015-b2b-ar-aging-and-promo-margin-auditor.md), [`ADR-0016`](./adr/0016-fpa-budget-variance-and-supplier-scorecard.md), [`ADR-0017`](./adr/0017-payroll-burden-and-shipping-dim-auditor.md), [`ADR-0018`](./adr/0018-cap-table-and-intercompany-consolidation.md), [`ADR-0019`](./adr/0019-debt-covenants-and-asc606-rev-rec.md), [`ADR-0020`](./adr/0020-treasury-sweep-and-inventory-costing.md), [`ADR-0021`](./adr/0021-v40-tax-provision-and-board-pack-orchestrator.md), and [`ADR-0022`](./adr/0022-asc842-lease-accounting-and-dcf-valuation.md).",
            "",
            "---",
            "",
            "## Reproduce Locally",
            "",
            "```bash",
            "# Run the full 44-benchmark suite (Omni-One v4.1.0 — 44-Engine Platform Benchmarks) and print the ASCII summary table",
            "PYTHONPATH=src python3 benchmarks/bench_suite.py",
            "",
            "# Fast CI smoke run (<20s on 2 vCPU across all 44 benchmarks)",
            "PYTHONPATH=src python3 benchmarks/bench_suite.py --quick",
            "",
            "# Run a filtered subset of benchmarks (comma-separated substrings)",
            "PYTHONPATH=src python3 benchmarks/bench_suite.py --quick --filter lease_accounting,valuation_engine",
            "",
            "# List all registered benchmark IDs",
            "PYTHONPATH=src python3 benchmarks/bench_suite.py --list",
            "",
            "# Regenerate this report and export structured JSON telemetry",
            "PYTHONPATH=src python3 benchmarks/bench_suite.py --markdown docs/BENCHMARKS.md --json /tmp/omni_bench.json",
            "",
            "# Run the automated benchmark smoke test",
            "PYTHONPATH=src python3 -m pytest tests/unit/test_benchmarks_smoke.py -v",
            "```",
            "",
        ]
    )


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run Omni-One deterministic performance benchmarks (44 platform workloads — v4.1.0 44-Engine Suite).",
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Run reduced warmups, rounds, and synthetic corpus size for CI smoke testing.",
    )
    parser.add_argument(
        "--filter",
        dest="filter_pattern",
        type=str,
        default=None,
        help="Comma-separated case-insensitive substring filter on benchmark IDs.",
    )
    parser.add_argument(
        "--list",
        dest="list_only",
        action="store_true",
        help="List all 44 registered benchmark IDs and exit.",
    )
    parser.add_argument(
        "--json",
        dest="json_path",
        type=Path,
        default=None,
        help="Write full structured JSON benchmark report to this path.",
    )
    parser.add_argument(
        "--markdown",
        dest="markdown_path",
        type=Path,
        default=None,
        help="Write Markdown benchmark report to this path (e.g. docs/BENCHMARKS.md).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.list_only:
        for bid in BENCHMARK_IDS:
            print(bid)
        return 0

    try:
        if args.filter_pattern:
            report = run_benchmarks(quick=bool(args.quick), filter_pattern=args.filter_pattern)
        else:
            report = run_benchmarks(quick=bool(args.quick))
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(format_ascii_table(report))

    if args.json_path is not None:
        args.json_path.parent.mkdir(parents=True, exist_ok=True)
        args.json_path.write_text(render_json(report), encoding="utf-8")

    if args.markdown_path is not None:
        args.markdown_path.parent.mkdir(parents=True, exist_ok=True)
        args.markdown_path.write_text(render_markdown(report), encoding="utf-8")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
