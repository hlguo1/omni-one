"""Comprehensive unit tests for GAAP-Style 3-Statement Financial Package Engine (`financial_statements.py`)."""
from __future__ import annotations

import ast
import copy
import math
import random
import re
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from omni_one.packs import financial_statements
from omni_one.packs.financial_statements import (
    STATEMENTS_HTML_CSP,
    STATEMENTS_SCHEMA_VERSION,
    build_financial_statements,
    make_demo_financial_period,
    render_financial_statements_html,
    render_financial_statements_markdown,
    render_financial_statements_terminal,
)


def _assert_all_ratios_finite_or_none(ratios: dict[str, Any]) -> None:
    for key, val in ratios.items():
        if val is None:
            continue
        assert not isinstance(val, bool), f"Ratio {key} must not be bool"
        assert isinstance(val, (int, float)), f"Ratio {key} unexpected type {type(val)}"
        assert math.isfinite(float(val)), f"Ratio {key} is non-finite: {val!r}"


def _assert_four_way_tie_out(report: dict[str, Any]) -> None:
    tie = report["tie_out"]
    bs = report["balance_sheet"]
    open_bs = bs["opening"]
    inc = report["income_statement"]
    cf = report["cash_flow_statement"]

    assert report["balance_sheet_balanced"] is True
    assert report["retained_earnings_reconciled"] is True
    assert report["cash_flow_reconciled"] is True
    assert report["three_statement_tied_out"] is True

    assert tie["opening_balance_sheet_imbalance_cents"] == 0
    assert tie["balance_sheet_imbalance_cents"] == 0
    assert tie["retained_earnings_imbalance_cents"] == 0
    assert tie["cash_flow_imbalance_cents"] == 0
    assert tie["delta_equation_imbalance_cents"] == 0
    assert tie["ppe_rollforward_imbalance_cents"] == 0
    assert tie["debt_rollforward_imbalance_cents"] == 0
    assert len(tie["checks"]) == 4
    assert all(chk["passed"] is True and chk["imbalance_cents"] == 0 for chk in tie["checks"])

    # Independently verify all 4 accounting equations in exact integer cents
    assert bs["total_assets_cents"] == bs["total_liabilities_cents"] + bs["total_equity_cents"]
    assert open_bs["total_assets_cents"] == open_bs["total_liabilities_cents"] + open_bs["total_equity_cents"]
    assert (
        bs["retained_earnings_cents"]
        == open_bs["retained_earnings_cents"] + inc["net_income_cents"] - cf["owner_draws_cents"]
    )
    assert (
        bs["cash_cents"]
        == cf["ending_cash_cents"]
        == cf["beginning_cash_cents"]
        + cf["operating_cash_flow_cents"]
        + cf["investing_cash_flow_cents"]
        + cf["financing_cash_flow_cents"]
    )
    assert (
        bs["total_assets_cents"] - open_bs["total_assets_cents"]
        == (bs["total_liabilities_cents"] - open_bs["total_liabilities_cents"])
        + (bs["total_equity_cents"] - open_bs["total_equity_cents"])
    )


# ---------------------------------------------------------------------------
# 1. Public API, Constants, Pure Stdlib & Code Hygiene Contract
# ---------------------------------------------------------------------------


def test_public_api_constants_stdlib_only_and_zero_type_ignore() -> None:
    assert STATEMENTS_SCHEMA_VERSION == "statements-1.0"
    assert STATEMENTS_HTML_CSP == "default-src 'none'; style-src 'unsafe-inline'; img-src data:;"
    assert {
        "STATEMENTS_SCHEMA_VERSION",
        "STATEMENTS_HTML_CSP",
        "make_demo_financial_period",
        "build_financial_statements",
        "render_financial_statements_terminal",
        "render_financial_statements_markdown",
        "render_financial_statements_html",
    }.issubset(set(financial_statements.__all__))

    src_path = Path(financial_statements.__file__).resolve()
    src_text = src_path.read_text(encoding="utf-8")

    # Zero `# type: ignore` and Python 3.10-3.12 compatibility (no datetime.UTC or utcnow)
    assert "type: ignore" not in src_text
    assert "datetime.UTC" not in src_text
    assert "utcnow" not in src_text

    # Pure Python stdlib only (zero third-party or internal imports)
    tree = ast.parse(src_text)
    stdlib_names = set(sys.stdlib_module_names)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                assert top in stdlib_names, f"Non-stdlib import detected: {alias.name}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            assert top in stdlib_names, f"Non-stdlib from-import detected: {node.module}"


# ---------------------------------------------------------------------------
# 2. Demo Period Determinism, Exact Metrics & 4-Way GAAP Tie-Out Proof
# ---------------------------------------------------------------------------


def test_demo_period_determinism_structure_and_alternate_seeds() -> None:
    demo = make_demo_financial_period(seed=42, shop="Roast & Craft Co")
    assert demo == make_demo_financial_period(seed=42, shop="Roast & Craft Co")
    assert demo == make_demo_financial_period(42, "Roast & Craft Co")

    assert demo["shop"] == "Roast & Craft Co"
    assert demo["period_label"] == "2026-Q3"
    assert demo["as_of_date"] == "2026-09-30"
    assert set(demo["opening_balance_sheet"].keys()) == {
        "cash_usd",
        "accounts_receivable_usd",
        "inventory_usd",
        "prepaid_expenses_usd",
        "net_ppe_usd",
        "accounts_payable_usd",
        "accrued_liabilities_usd",
        "tax_payable_usd",
        "long_term_debt_usd",
        "contributed_capital_usd",
        "retained_earnings_usd",
    }
    assert set(demo["income_activity"].keys()) == {
        "gross_revenue_usd",
        "returns_and_discounts_usd",
        "cogs_usd",
        "fulfillment_shipping_usd",
        "marketing_ads_usd",
        "payroll_and_ops_usd",
        "software_and_rent_usd",
        "depreciation_usd",
        "interest_expense_usd",
        "income_tax_rate_pct",
    }
    assert set(demo["working_capital_ending"].keys()) == {
        "accounts_receivable_usd",
        "inventory_usd",
        "prepaid_expenses_usd",
        "accounts_payable_usd",
        "accrued_liabilities_usd",
        "tax_payable_usd",
    }
    assert set(demo["capital_and_financing"].keys()) == {
        "capex_usd",
        "asset_sale_proceeds_usd",
        "asset_disposal_nbv_usd",
        "debt_proceeds_usd",
        "debt_repayments_usd",
        "equity_contributions_usd",
        "owner_draws_usd",
    }

    # Alternate seeds are deterministic, distinct, balanced, and 4-way tied out
    for alt_seed in (7, 99, 2026):
        alt = make_demo_financial_period(seed=alt_seed, shop="Roast & Craft Co")
        assert alt == make_demo_financial_period(seed=alt_seed, shop="Roast & Craft Co")
        assert alt != demo
        alt_rep = build_financial_statements(alt)
        _assert_four_way_tie_out(alt_rep)
        _assert_all_ratios_finite_or_none(alt_rep["ratios"])


def test_demo_seed_validation_rejects_bool_and_non_int() -> None:
    bad_seeds: list[Any] = [True, False, 3.14, "42", None]
    for bad_seed in bad_seeds:
        with pytest.raises(ValueError, match="seed"):
            make_demo_financial_period(seed=bad_seed)


def test_demo_exact_income_statement_balance_sheet_cash_flow_and_ratios() -> None:
    demo = make_demo_financial_period(seed=42, shop="our shop")
    report = build_financial_statements(demo)
    assert report == build_financial_statements(demo)

    assert report["schema_version"] == STATEMENTS_SCHEMA_VERSION
    assert report["shop"] == "our shop"
    assert report["period_label"] == "2026-Q3"
    assert report["as_of_date"] == "2026-09-30"
    assert report["deterministic"] is True
    assert report["offline"] is True
    assert report["free"] is True
    assert "html_report" not in report

    _assert_four_way_tie_out(report)
    _assert_all_ratios_finite_or_none(report["ratios"])

    inc = report["income_statement"]
    assert inc["gross_revenue_cents"] == 48_500_000
    assert inc["returns_and_discounts_cents"] == 2_425_000
    assert inc["net_revenue_cents"] == 46_075_000
    assert inc["net_revenue_usd"] == 460750.0
    assert inc["cogs_cents"] == 16_587_000
    assert inc["gross_profit_cents"] == 29_488_000
    assert inc["gross_profit_usd"] == 294880.0
    assert inc["total_opex_cents"] == 21_801_000
    assert inc["operating_income_cents"] == inc["ebit_cents"] == 7_687_000
    assert inc["ebitda_cents"] == 8_327_000
    assert inc["ebitda_usd"] == 83270.0
    assert inc["interest_expense_cents"] == 236_000
    assert inc["gain_loss_on_asset_sale_cents"] == 0
    assert inc["pre_tax_income_cents"] == 7_451_000
    assert inc["income_tax_expense_cents"] == 1_788_240
    assert inc["net_income_cents"] == 5_662_760
    assert inc["net_income_usd"] == 56627.60

    cf = report["cash_flow_statement"]
    assert cf["operating_cash_flow_cents"] == 5_986_000
    assert cf["operating_cash_flow_usd"] == 59860.0
    assert cf["investing_cash_flow_cents"] == -1_850_000
    assert cf["financing_cash_flow_cents"] == -2_150_000
    assert cf["net_change_in_cash_cents"] == 1_986_000
    assert cf["beginning_cash_cents"] == 14_850_000
    assert cf["ending_cash_cents"] == 16_836_000
    assert cf["ending_cash_usd"] == 168360.0
    assert cf["free_cash_flow_cents"] == 4_136_000
    assert cf["cash_taxes_paid_cents"] == 1_440_000  # $17,882.40 accrued - $3,482.40 delta tax payable

    bs = report["balance_sheet"]
    assert bs["opening"]["total_assets_cents"] == 42_000_000
    assert bs["opening"]["total_liabilities_cents"] == 20_000_000
    assert bs["opening"]["total_equity_cents"] == 22_000_000
    assert bs["cash_cents"] == 16_836_000
    assert bs["total_current_assets_cents"] == 35_926_000
    assert bs["net_ppe_cents"] == 10_810_000
    assert bs["total_assets_cents"] == 46_736_000
    assert bs["total_assets_usd"] == 467360.0
    assert bs["total_current_liabilities_cents"] == 9_423_240
    assert bs["long_term_debt_cents"] == 10_850_000
    assert bs["total_liabilities_cents"] == 20_273_240
    assert bs["contributed_capital_cents"] == 12_500_000
    assert bs["retained_earnings_cents"] == 13_962_760
    assert bs["total_equity_cents"] == 26_462_760
    assert bs["total_liabilities_and_equity_cents"] == 46_736_000

    ratios = report["ratios"]
    assert ratios["gross_margin_pct"] == 64.0
    assert ratios["operating_margin_pct"] == 16.68
    assert ratios["ebitda_margin_pct"] == 18.07
    assert ratios["net_margin_pct"] == 12.29
    assert ratios["current_ratio"] == 3.81
    assert ratios["quick_ratio"] == 2.21
    assert ratios["debt_to_equity"] == 0.77
    assert ratios["long_term_debt_to_equity"] == 0.41
    assert ratios["working_capital_cents"] == 26_502_760
    assert ratios["working_capital_usd"] == 265027.60
    assert ratios["return_on_equity_pct"] == 21.4
    assert ratios["interest_coverage_ratio"] == 32.57
    assert ratios["cash_conversion_pct"] == 105.71


def test_every_cents_and_usd_pair_has_exact_parity() -> None:
    report = build_financial_statements(make_demo_financial_period(seed=42))

    def _check_mapping(mapping: dict[str, Any]) -> None:
        for key, val in mapping.items():
            if isinstance(val, dict):
                _check_mapping(val)
            elif key.endswith("_cents"):
                usd_key = key[:-6] + "_usd"
                if usd_key in mapping:
                    assert isinstance(val, int) and not isinstance(val, bool)
                    assert Decimal(str(mapping[usd_key])) == Decimal(val) / Decimal(100)

    _check_mapping(report["income_statement"])
    _check_mapping(report["balance_sheet"])
    _check_mapping(report["cash_flow_statement"])
    _check_mapping(report["ratios"])


# ---------------------------------------------------------------------------
# 3. Asset Disposal with Gain, Loss, Fully-Depreciated Sale & Write-Off
# ---------------------------------------------------------------------------


def test_asset_disposal_with_gain_ties_out_all_three_statements_to_zero_cents() -> None:
    period = make_demo_financial_period(seed=42)
    # Sell packaging line with $15,000 NBV for $21,500 cash -> +$6,500 gain on sale
    period["capital_and_financing"]["asset_sale_proceeds_usd"] = 21500.0
    period["capital_and_financing"]["asset_disposal_nbv_usd"] = 15000.0

    rep = build_financial_statements(period, include_html=True)
    _assert_four_way_tie_out(rep)
    _assert_all_ratios_finite_or_none(rep["ratios"])

    inc = rep["income_statement"]
    cf = rep["cash_flow_statement"]
    bs = rep["balance_sheet"]

    assert inc["gain_loss_on_asset_sale_cents"] == 650_000
    assert inc["pre_tax_income_cents"] == 7_451_000 + 650_000  # $81,010.00
    assert inc["income_tax_expense_cents"] == 1_944_240  # 24% of $81,010.00
    assert inc["net_income_cents"] == 6_156_760

    # Non-cash gain backed out of OCF; full sale proceeds reported in ICF
    assert cf["gain_loss_on_asset_sale_adjustment_cents"] == -650_000
    assert cf["asset_sale_proceeds_cents"] == 2_150_000
    assert cf["investing_cash_flow_cents"] == -1_850_000 + 2_150_000  # +$3,000.00
    # Net PP&E drops by disposed NBV ($15,000) relative to baseline $108,100 -> $93,100
    assert bs["net_ppe_cents"] == 9_310_000
    assert bs["ppe_rollforward"]["asset_disposal_nbv_cents"] == 1_500_000

    # Renderers show the non-zero gain/disposal lines cleanly
    assert "Gain / (Loss) on Asset Disposal" in render_financial_statements_terminal(rep)
    assert "Proceeds from Sale of Fixed Assets" in render_financial_statements_markdown(rep)
    assert "Gain / (Loss) on Asset Disposal" in rep["html_report"]


def test_asset_disposal_with_loss_ties_out_all_three_statements_to_zero_cents() -> None:
    period = make_demo_financial_period(seed=42)
    # Sell outdated warehouse scanner with $12,000 NBV for $7,250 cash -> -$4,750 loss on sale
    period["capital_and_financing"]["asset_sale_proceeds_usd"] = 7250.0
    period["capital_and_financing"]["asset_disposal_nbv_usd"] = 12000.0

    rep = build_financial_statements(period)
    _assert_four_way_tie_out(rep)
    _assert_all_ratios_finite_or_none(rep["ratios"])

    inc = rep["income_statement"]
    cf = rep["cash_flow_statement"]
    bs = rep["balance_sheet"]

    assert inc["gain_loss_on_asset_sale_cents"] == -475_000
    assert inc["pre_tax_income_cents"] == 7_451_000 - 475_000  # $69,760.00
    assert inc["income_tax_expense_cents"] == 1_674_240  # 24% of $69,760.00
    assert inc["net_income_cents"] == 5_301_760

    # Non-cash loss added back (+$4,750) in OCF; cash proceeds (+$7,250) in ICF
    assert cf["gain_loss_on_asset_sale_adjustment_cents"] == 475_000
    assert cf["investing_cash_flow_cents"] == -1_850_000 + 725_000
    assert bs["net_ppe_cents"] == 10_810_000 - 1_200_000  # $96,100.00


def test_asset_disposal_fully_depreciated_and_pure_writeoff_tie_out() -> None:
    # Case A: Fully depreciated asset (NBV = 0) sold for $1,200 cash -> 100% gain
    p_full = make_demo_financial_period(seed=42)
    p_full["capital_and_financing"]["asset_sale_proceeds_usd"] = 1200.0
    p_full["capital_and_financing"]["asset_disposal_nbv_usd"] = 0.0
    r_full = build_financial_statements(p_full)
    assert r_full["income_statement"]["gain_loss_on_asset_sale_cents"] == 120_000
    assert r_full["cash_flow_statement"]["gain_loss_on_asset_sale_adjustment_cents"] == -120_000
    _assert_four_way_tie_out(r_full)

    # Case B: Equipment scrapped/written off (proceeds = 0, NBV = $4,500) -> pure non-cash loss
    p_scrap = make_demo_financial_period(seed=42)
    p_scrap["capital_and_financing"]["asset_sale_proceeds_usd"] = 0.0
    p_scrap["capital_and_financing"]["asset_disposal_nbv_usd"] = 4500.0
    r_scrap = build_financial_statements(p_scrap)
    assert r_scrap["income_statement"]["gain_loss_on_asset_sale_cents"] == -450_000
    assert r_scrap["cash_flow_statement"]["gain_loss_on_asset_sale_adjustment_cents"] == 450_000
    _assert_four_way_tie_out(r_scrap)


# ---------------------------------------------------------------------------
# 4. Net Loss, Breakeven, Zero-Debt/Zero-CL, Negative Equity & Empty Periods
# ---------------------------------------------------------------------------


def test_net_loss_period_applies_zero_income_tax_and_ties_out() -> None:
    period = {
        "shop": "Turnaround DTC",
        "period_label": "2026-Q1",
        "as_of_date": "2026-03-31",
        "opening_balance_sheet": {
            "cash_usd": 80000.0,
            "inventory_usd": 30000.0,
            "net_ppe_usd": 40000.0,
            "accounts_payable_usd": 20000.0,
            "long_term_debt_usd": 30000.0,
            "contributed_capital_usd": 100000.0,
            "retained_earnings_usd": 0.0,
        },
        "income_activity": {
            "gross_revenue_usd": 60000.0,
            "returns_and_discounts_usd": 5000.0,
            "cogs_usd": 30000.0,
            "fulfillment_shipping_usd": 8000.0,
            "marketing_ads_usd": 28000.0,
            "payroll_and_ops_usd": 22000.0,
            "software_and_rent_usd": 6000.0,
            "depreciation_usd": 2500.0,
            "interest_expense_usd": 900.0,
            "income_tax_rate_pct": 28.0,
        },
        "working_capital_ending": {
            "inventory_usd": 26000.0,
            "accounts_payable_usd": 24000.0,
        },
        "capital_and_financing": {
            "capex_usd": 1000.0,
            "debt_repayments_usd": 2000.0,
        },
    }
    rep = build_financial_statements(period, include_html=True)
    _assert_four_way_tie_out(rep)
    _assert_all_ratios_finite_or_none(rep["ratios"])

    inc = rep["income_statement"]
    assert inc["pre_tax_income_cents"] < 0
    assert inc["income_tax_expense_cents"] == 0
    assert inc["effective_tax_rate_pct"] == 0.0
    assert inc["net_income_cents"] == inc["pre_tax_income_cents"]
    assert rep["ratios"]["net_margin_pct"] < 0.0
    assert rep["ratios"]["cash_conversion_pct"] is None
    assert rep["balance_sheet"]["retained_earnings_cents"] == inc["net_income_cents"]


def test_breakeven_pre_tax_income_zero_tax() -> None:
    period = {
        "opening_balance_sheet": {"cash_usd": 50000.0, "contributed_capital_usd": 50000.0},
        "income_activity": {
            "gross_revenue_usd": 10000.0,
            "cogs_usd": 4000.0,
            "payroll_and_ops_usd": 6000.0,
            "income_tax_rate_pct": 25.0,
        },
    }
    rep = build_financial_statements(period)
    _assert_four_way_tie_out(rep)
    assert rep["income_statement"]["pre_tax_income_cents"] == 0
    assert rep["income_statement"]["income_tax_expense_cents"] == 0
    assert rep["income_statement"]["net_income_cents"] == 0


def test_zero_debt_and_zero_current_liabilities_produce_safe_none_ratios() -> None:
    period = {
        "shop": "Debt-Free Cash Co",
        "period_label": "2026-Q2",
        "as_of_date": "2026-06-30",
        "opening_balance_sheet": {
            "cash_usd": 120000.0,
            "inventory_usd": 20000.0,
            "contributed_capital_usd": 100000.0,
            "retained_earnings_usd": 40000.0,
        },
        "income_activity": {
            "gross_revenue_usd": 90000.0,
            "cogs_usd": 30000.0,
            "marketing_ads_usd": 15000.0,
            "payroll_and_ops_usd": 10000.0,
            "income_tax_rate_pct": 20.0,
        },
        "working_capital_ending": {
            "inventory_usd": 18000.0,
            "accounts_payable_usd": 0.0,
            "accrued_liabilities_usd": 0.0,
            "tax_payable_usd": 0.0,
        },
    }
    rep = build_financial_statements(period, include_html=True)
    _assert_four_way_tie_out(rep)
    _assert_all_ratios_finite_or_none(rep["ratios"])

    ratios = rep["ratios"]
    assert rep["balance_sheet"]["total_current_liabilities_cents"] == 0
    assert rep["balance_sheet"]["long_term_debt_cents"] == 0
    assert ratios["current_ratio"] is None
    assert ratios["quick_ratio"] is None
    assert ratios["interest_coverage_ratio"] is None
    assert ratios["debt_to_equity"] == 0.0
    assert ratios["long_term_debt_to_equity"] == 0.0
    assert ratios["return_on_equity_pct"] is not None

    # Renderers format None ratios cleanly as N/A without crashing
    assert "Current Ratio: N/A" in render_financial_statements_terminal(rep)
    assert "| Current Ratio | N/A |" in render_financial_statements_markdown(rep)
    assert ">N/A<" in rep["html_report"]


def test_negative_equity_and_accumulated_deficit_produce_safe_none_ratios() -> None:
    # Opening Assets = $50k, Liabilities = $70k, Equity = -$20k (CC $30k + RE -$50k) -> balanced!
    period = {
        "shop": "Deficit Recovery Co",
        "period_label": "2026-Q3",
        "as_of_date": "2026-09-30",
        "opening_balance_sheet": {
            "cash_usd": 50000.0,
            "accounts_payable_usd": 10000.0,
            "long_term_debt_usd": 60000.0,
            "contributed_capital_usd": 30000.0,
            "retained_earnings_usd": -50000.0,
        },
        "income_activity": {
            "gross_revenue_usd": 20000.0,
            "cogs_usd": 12000.0,
            "payroll_and_ops_usd": 5000.0,
            "interest_expense_usd": 1000.0,
            "income_tax_rate_pct": 21.0,
        },
    }
    rep = build_financial_statements(period)
    _assert_four_way_tie_out(rep)
    _assert_all_ratios_finite_or_none(rep["ratios"])

    assert rep["balance_sheet"]["total_equity_cents"] < 0
    assert rep["ratios"]["debt_to_equity"] is None
    assert rep["ratios"]["long_term_debt_to_equity"] is None
    assert rep["ratios"]["return_on_equity_pct"] is None
    assert rep["ratios"]["current_ratio"] is not None


def test_empty_and_zero_revenue_periods_are_safe_and_tied_out() -> None:
    rep = build_financial_statements({"shop": "Day Zero", "as_of_date": "2026-01-01"})
    _assert_four_way_tie_out(rep)
    _assert_all_ratios_finite_or_none(rep["ratios"])

    assert rep["income_statement"]["net_revenue_cents"] == 0
    assert rep["ratios"]["gross_margin_pct"] == 0.0
    assert rep["ratios"]["ebitda_margin_pct"] == 0.0
    assert rep["ratios"]["net_margin_pct"] == 0.0
    assert rep["ratios"]["current_ratio"] is None
    assert rep["ratios"]["quick_ratio"] is None
    assert rep["ratios"]["debt_to_equity"] is None
    assert rep["ratios"]["return_on_equity_pct"] is None


def test_negative_net_revenue_refund_spike_has_safe_margins_and_ties_out() -> None:
    period = {
        "opening_balance_sheet": {"cash_usd": 25000.0, "contributed_capital_usd": 25000.0},
        "income_activity": {
            "gross_revenue_usd": 1000.0,
            "returns_and_discounts_usd": 2500.0,
            "cogs_usd": 500.0,
            "income_tax_rate_pct": 24.0,
        },
    }
    rep = build_financial_statements(period)
    _assert_four_way_tie_out(rep)
    _assert_all_ratios_finite_or_none(rep["ratios"])
    assert rep["income_statement"]["net_revenue_cents"] == -150_000
    assert rep["ratios"]["gross_margin_pct"] == 0.0
    assert rep["ratios"]["ebitda_margin_pct"] == 0.0
    assert rep["ratios"]["net_margin_pct"] == 0.0


# ---------------------------------------------------------------------------
# 5. Working Capital, Tax Payable Reconciliation & Financing Rollforwards
# ---------------------------------------------------------------------------


def test_tax_accrued_vs_paid_reconciliation_via_delta_tax_payable() -> None:
    base = {
        "opening_balance_sheet": {
            "cash_usd": 50000.0,
            "tax_payable_usd": 5000.0,
            "contributed_capital_usd": 45000.0,
        },
        "income_activity": {
            "gross_revenue_usd": 40000.0,
            "cogs_usd": 10000.0,
            "payroll_and_ops_usd": 10000.0,
            "income_tax_rate_pct": 25.0,  # Tax expense = $5,000
        },
    }
    # Case 1: Ending tax payable rises to $7,000 -> delta = +$2,000 -> paid only $3,000 cash tax
    p1 = copy.deepcopy(base)
    p1["working_capital_ending"] = {"tax_payable_usd": 7000.0}
    r1 = build_financial_statements(p1)
    _assert_four_way_tie_out(r1)
    assert r1["income_statement"]["income_tax_expense_cents"] == 500_000
    assert r1["cash_flow_statement"]["delta_tax_payable_cents"] == 200_000
    assert r1["cash_flow_statement"]["cash_taxes_paid_cents"] == 300_000
    assert r1["cash_flow_statement"]["operating_cash_flow_cents"] == 1_500_000 + 200_000

    # Case 2: Paid off prior + current tax -> ending tax payable drops to $1,000 -> paid $9,000 cash tax
    p2 = copy.deepcopy(base)
    p2["working_capital_ending"] = {"tax_payable_usd": 1000.0}
    r2 = build_financial_statements(p2)
    _assert_four_way_tie_out(r2)
    assert r2["cash_flow_statement"]["delta_tax_payable_cents"] == -400_000
    assert r2["cash_flow_statement"]["cash_taxes_paid_cents"] == 900_000
    assert r2["cash_flow_statement"]["operating_cash_flow_cents"] == 1_500_000 - 400_000


def test_working_capital_omitted_keys_carry_forward_opening_balances() -> None:
    period = {
        "opening_balance_sheet": {
            "cash_usd": 10000.0,
            "accounts_receivable_usd": 2000.0,
            "inventory_usd": 8000.0,
            "accounts_payable_usd": 5000.0,
            "contributed_capital_usd": 15000.0,
        },
        "income_activity": {"gross_revenue_usd": 5000.0, "cogs_usd": 2000.0},
        # Omit inventory_usd and accounts_payable_usd; explicitly clear AR to 0.0
        "working_capital_ending": {"accounts_receivable_usd": 0.0},
    }
    rep = build_financial_statements(period)
    _assert_four_way_tie_out(rep)
    assert rep["balance_sheet"]["accounts_receivable_cents"] == 0
    assert rep["balance_sheet"]["inventory_cents"] == 800_000
    assert rep["balance_sheet"]["accounts_payable_cents"] == 500_000
    assert rep["cash_flow_statement"]["delta_ar_cents"] == -200_000
    assert rep["cash_flow_statement"]["delta_inventory_cents"] == 0
    assert rep["cash_flow_statement"]["delta_ap_cents"] == 0


def test_financing_activities_debt_and_equity_rollforwards() -> None:
    period = {
        "opening_balance_sheet": {
            "cash_usd": 30000.0,
            "long_term_debt_usd": 10000.0,
            "contributed_capital_usd": 15000.0,
            "retained_earnings_usd": 5000.0,
        },
        "income_activity": {
            "gross_revenue_usd": 25000.0,
            "cogs_usd": 10000.0,
            "income_tax_rate_pct": 20.0,  # NI = $12,000
        },
        "capital_and_financing": {
            "debt_proceeds_usd": 40000.0,
            "debt_repayments_usd": 5000.0,
            "equity_contributions_usd": 25000.0,
            "owner_draws_usd": 7000.0,
        },
    }
    rep = build_financial_statements(period)
    _assert_four_way_tie_out(rep)
    assert rep["cash_flow_statement"]["financing_cash_flow_cents"] == 5_300_000  # 40k - 5k + 25k - 7k
    assert rep["balance_sheet"]["long_term_debt_cents"] == 4_500_000  # 10k + 40k - 5k
    assert rep["balance_sheet"]["contributed_capital_cents"] == 4_000_000  # 15k + 25k
    assert rep["balance_sheet"]["retained_earnings_cents"] == 1_000_000  # 5k + 12k - 7k


# ---------------------------------------------------------------------------
# 6. Exact Decimal ROUND_HALF_UP, Float Drift Immunity & Strict Validation
# ---------------------------------------------------------------------------


def test_exact_decimal_round_half_up_and_float_drift_immunity() -> None:
    period = {
        "opening_balance_sheet": {
            "cash_usd": "$1,000.005",  # ROUND_HALF_UP -> $1,000.01 (100001c)
            "inventory_usd": 0.1 + 0.2,  # binary float hazard -> 30c
            "contributed_capital_cents": 100_031,  # exact integer cents input
        },
        "income_activity": {
            "gross_revenue_usd": 2.675,  # ROUND_HALF_UP -> $2.68 (268c)
            "cogs_usd": Decimal("1.68"),  # 168c -> Pre-tax = 100c ($1.00)
            "income_tax_rate_pct": 25.5,  # 100 * 25.5% = 25.5c -> ROUND_HALF_UP -> 26c!
        },
    }
    rep = build_financial_statements(period)
    _assert_four_way_tie_out(rep)
    assert rep["balance_sheet"]["opening"]["cash_cents"] == 100_001
    assert rep["balance_sheet"]["opening"]["inventory_cents"] == 30
    assert rep["income_statement"]["gross_revenue_cents"] == 268
    assert rep["income_statement"]["pre_tax_income_cents"] == 100
    assert rep["income_statement"]["income_tax_expense_cents"] == 26
    assert rep["income_statement"]["net_income_cents"] == 74


@pytest.mark.parametrize("delta_usd,expected_cents_token", [(0.01, "+1 cents"), (-0.01, "-1 cents"), (1250.50, "+125050 cents"), (-37.25, "-3725 cents")])
def test_unbalanced_opening_balance_sheet_raises_value_error_with_exact_cent_imbalance(
    delta_usd: float,
    expected_cents_token: str,
) -> None:
    period = make_demo_financial_period(seed=42)
    period["opening_balance_sheet"]["cash_usd"] = round(
        period["opening_balance_sheet"]["cash_usd"] + delta_usd, 2
    )
    with pytest.raises(ValueError, match=re.escape(expected_cents_token)):
        build_financial_statements(period)


@pytest.mark.parametrize(
    "bad_value",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
        "NaN",
        "inf",
        "-inf",
        "not-a-number",
        "",
        True,
        False,
    ],
)
def test_strict_validation_rejects_nan_inf_bool_and_garbage_scalars(bad_value: Any) -> None:
    # Opening balance sheet asset
    p_open = make_demo_financial_period(seed=42)
    p_open["opening_balance_sheet"]["cash_usd"] = bad_value
    with pytest.raises(ValueError):
        build_financial_statements(p_open)

    # Retained earnings (allows negative, still rejects NaN/Inf/bool/garbage)
    p_re = make_demo_financial_period(seed=42)
    p_re["opening_balance_sheet"]["retained_earnings_usd"] = bad_value
    with pytest.raises(ValueError):
        build_financial_statements(p_re)

    # Income activity & tax rate
    p_inc = make_demo_financial_period(seed=42)
    p_inc["income_activity"]["gross_revenue_usd"] = bad_value
    with pytest.raises(ValueError):
        build_financial_statements(p_inc)

    p_tax = make_demo_financial_period(seed=42)
    p_tax["income_activity"]["income_tax_rate_pct"] = bad_value
    with pytest.raises(ValueError):
        build_financial_statements(p_tax)

    # Working capital & CapEx
    p_wc = make_demo_financial_period(seed=42)
    p_wc["working_capital_ending"]["inventory_usd"] = bad_value
    with pytest.raises(ValueError):
        build_financial_statements(p_wc)

    p_cap = make_demo_financial_period(seed=42)
    p_cap["capital_and_financing"]["capex_usd"] = bad_value
    with pytest.raises(ValueError):
        build_financial_statements(p_cap)


@pytest.mark.parametrize(
    "section,field",
    [
        ("opening_balance_sheet", "cash_usd"),
        ("opening_balance_sheet", "accounts_receivable_usd"),
        ("opening_balance_sheet", "inventory_usd"),
        ("opening_balance_sheet", "prepaid_expenses_usd"),
        ("opening_balance_sheet", "net_ppe_usd"),
        ("opening_balance_sheet", "accounts_payable_usd"),
        ("opening_balance_sheet", "accrued_liabilities_usd"),
        ("opening_balance_sheet", "tax_payable_usd"),
        ("opening_balance_sheet", "long_term_debt_usd"),
        ("opening_balance_sheet", "contributed_capital_usd"),
        ("income_activity", "gross_revenue_usd"),
        ("income_activity", "returns_and_discounts_usd"),
        ("income_activity", "cogs_usd"),
        ("income_activity", "fulfillment_shipping_usd"),
        ("income_activity", "marketing_ads_usd"),
        ("income_activity", "payroll_and_ops_usd"),
        ("income_activity", "software_and_rent_usd"),
        ("income_activity", "depreciation_usd"),
        ("income_activity", "interest_expense_usd"),
        ("working_capital_ending", "accounts_receivable_usd"),
        ("working_capital_ending", "inventory_usd"),
        ("working_capital_ending", "prepaid_expenses_usd"),
        ("working_capital_ending", "accounts_payable_usd"),
        ("working_capital_ending", "accrued_liabilities_usd"),
        ("working_capital_ending", "tax_payable_usd"),
        ("capital_and_financing", "capex_usd"),
        ("capital_and_financing", "asset_sale_proceeds_usd"),
        ("capital_and_financing", "asset_disposal_nbv_usd"),
        ("capital_and_financing", "debt_proceeds_usd"),
        ("capital_and_financing", "debt_repayments_usd"),
        ("capital_and_financing", "equity_contributions_usd"),
        ("capital_and_financing", "owner_draws_usd"),
    ],
)
def test_strict_validation_rejects_disallowed_negative_amounts(section: str, field: str) -> None:
    period = make_demo_financial_period(seed=42)
    period[section][field] = -0.01
    with pytest.raises(ValueError, match=">= 0"):
        build_financial_statements(period)


def test_strict_validation_tax_rate_bounds_and_containers() -> None:
    for bad_rate in (-0.01, -10, 100.01, 150):
        p = make_demo_financial_period(seed=42)
        p["income_activity"]["income_tax_rate_pct"] = bad_rate
        with pytest.raises(ValueError, match="income_tax_rate_pct"):
            build_financial_statements(p)

    # Boundary rates 0% and 100% are accepted and tie out
    for ok_rate in (0.0, 100.0):
        p = make_demo_financial_period(seed=42)
        p["income_activity"]["income_tax_rate_pct"] = ok_rate
        rep = build_financial_statements(p)
        _assert_four_way_tie_out(rep)
        if ok_rate == 0.0:
            assert rep["income_statement"]["income_tax_expense_cents"] == 0
        else:
            assert rep["income_statement"]["net_income_cents"] == 0

    # Malformed containers and fractional cents
    bad_root: Any = ["not", "a", "dict"]
    with pytest.raises(ValueError, match="period_data"):
        build_financial_statements(bad_root)

    for sec in ("opening_balance_sheet", "income_activity", "working_capital_ending", "capital_and_financing"):
        with pytest.raises(ValueError, match=sec):
            build_financial_statements({sec: "not-a-dict"})

    with pytest.raises(ValueError, match="integer"):
        build_financial_statements(
            {"opening_balance_sheet": {"cash_cents": 12.5, "contributed_capital_cents": 12}}
        )


# ---------------------------------------------------------------------------
# 7. Non-Mutation, Shop Override, Date Fallback & 50-Trial Fuzz
# ---------------------------------------------------------------------------


def test_pure_sidecar_non_mutation_of_inputs_and_reports() -> None:
    period = make_demo_financial_period(seed=42, shop="Immutable Studio")
    period_snapshot = copy.deepcopy(period)

    report = build_financial_statements(period, include_html=True)
    assert period == period_snapshot

    report_snapshot = copy.deepcopy(report)
    _ = render_financial_statements_terminal(report)
    _ = render_financial_statements_markdown(report)
    _ = render_financial_statements_html(report)
    assert report == report_snapshot


def test_shop_override_sanitization_date_fallback_and_include_html_parity() -> None:
    period = make_demo_financial_period(seed=42, shop="Original Shop")
    del period["as_of_date"]

    rep_no_html = build_financial_statements(period, shop="Override\nLine2\r\tShop", include_html=False)
    rep_with_html = build_financial_statements(period, shop="Override\nLine2\r\tShop", include_html=True)

    assert rep_no_html["shop"] == "Override Line2 Shop"
    assert re.match(r"^\d{4}-\d{2}-\d{2}$", rep_no_html["as_of_date"])
    assert "html_report" not in rep_no_html
    assert rep_with_html["html_report"] == render_financial_statements_html(rep_no_html)


def test_randomized_50_trial_three_statement_tie_out_fuzz() -> None:
    """50-trial deterministic fuzz proving 4-way 0c tie-out across arbitrary periods."""
    for seed in range(1, 51):
        rng = random.Random(seed * 104729)

        # Balanced opening balance sheet (including occasional accumulated deficit)
        open_cash = rng.randint(0, 50_000_000)
        open_ar = rng.randint(0, 10_000_000)
        open_inv = rng.randint(0, 20_000_000)
        open_prep = rng.randint(0, 3_000_000)
        open_ppe = rng.randint(0, 30_000_000)
        open_assets = open_cash + open_ar + open_inv + open_prep + open_ppe

        open_ap = rng.randint(0, 15_000_000)
        open_acc = rng.randint(0, 6_000_000)
        open_tax_p = rng.randint(0, 4_000_000)
        open_debt = rng.randint(0, 35_000_000)
        open_liabs = open_ap + open_acc + open_tax_p + open_debt

        open_equity = open_assets - open_liabs
        open_cc = rng.randint(0, 25_000_000)
        open_re = open_equity - open_cc  # may be negative (accumulated deficit)

        capex = rng.randint(0, 8_000_000)
        max_ppe_pool = open_ppe + capex
        dep = rng.randint(0, min(max_ppe_pool, 3_000_000))
        disp_nbv = rng.randint(0, max(0, max_ppe_pool - dep)) if rng.random() < 0.45 else 0
        sale_proc = (
            rng.randint(0, disp_nbv * 2 + 500_000) if (disp_nbv > 0 or rng.random() < 0.2) else 0
        )

        debt_proc = rng.randint(0, 15_000_000) if rng.random() < 0.4 else 0
        debt_repay = rng.randint(0, open_debt + debt_proc) if (open_debt + debt_proc) > 0 else 0

        period: dict[str, Any] = {
            "shop": f"FuzzBrand-{seed}",
            "period_label": f"2026-Q{(seed % 4) + 1}",
            "as_of_date": f"2026-{(seed % 12) + 1:02d}-28",
            "opening_balance_sheet": {
                "cash_usd": open_cash / 100.0,
                "accounts_receivable_usd": open_ar / 100.0,
                "inventory_usd": open_inv / 100.0,
                "prepaid_expenses_usd": open_prep / 100.0,
                "net_ppe_usd": open_ppe / 100.0,
                "accounts_payable_usd": open_ap / 100.0,
                "accrued_liabilities_usd": open_acc / 100.0,
                "tax_payable_usd": open_tax_p / 100.0,
                "long_term_debt_usd": open_debt / 100.0,
                "contributed_capital_usd": open_cc / 100.0,
                "retained_earnings_usd": open_re / 100.0,
            },
            "income_activity": {
                "gross_revenue_usd": rng.randint(0, 80_000_000) / 100.0,
                "returns_and_discounts_usd": rng.randint(0, 8_000_000) / 100.0,
                "cogs_usd": rng.randint(0, 35_000_000) / 100.0,
                "fulfillment_shipping_usd": rng.randint(0, 7_000_000) / 100.0,
                "marketing_ads_usd": rng.randint(0, 18_000_000) / 100.0,
                "payroll_and_ops_usd": rng.randint(0, 15_000_000) / 100.0,
                "software_and_rent_usd": rng.randint(0, 4_000_000) / 100.0,
                "depreciation_usd": dep / 100.0,
                "interest_expense_usd": rng.randint(0, 1_500_000) / 100.0,
                "income_tax_rate_pct": round(rng.uniform(0.0, 45.0), 2),
            },
            "working_capital_ending": {
                "accounts_receivable_usd": rng.randint(0, 12_000_000) / 100.0,
                "inventory_usd": rng.randint(0, 22_000_000) / 100.0,
                "prepaid_expenses_usd": rng.randint(0, 3_500_000) / 100.0,
                "accounts_payable_usd": rng.randint(0, 16_000_000) / 100.0,
                "accrued_liabilities_usd": rng.randint(0, 7_000_000) / 100.0,
                "tax_payable_usd": rng.randint(0, 5_000_000) / 100.0,
            },
            "capital_and_financing": {
                "capex_usd": capex / 100.0,
                "asset_sale_proceeds_usd": sale_proc / 100.0,
                "asset_disposal_nbv_usd": disp_nbv / 100.0,
                "debt_proceeds_usd": debt_proc / 100.0,
                "debt_repayments_usd": debt_repay / 100.0,
                "equity_contributions_usd": rng.randint(0, 10_000_000) / 100.0 if rng.random() < 0.35 else 0.0,
                "owner_draws_usd": rng.randint(0, 5_000_000) / 100.0 if rng.random() < 0.5 else 0.0,
            },
        }

        snap = copy.deepcopy(period)
        rep = build_financial_statements(period, include_html=True)

        assert period == snap
        _assert_four_way_tie_out(rep)
        _assert_all_ratios_finite_or_none(rep["ratios"])
        assert render_financial_statements_terminal(rep)
        assert render_financial_statements_markdown(rep)
        assert STATEMENTS_HTML_CSP in rep["html_report"]


# ---------------------------------------------------------------------------
# 8. Terminal, Markdown & Zero-CDN Strict-CSP HTML Renderers
# ---------------------------------------------------------------------------


def test_terminal_and_markdown_renderers_demo_sanitization_and_resilience() -> None:
    demo = make_demo_financial_period(seed=42, shop="Pipe | Brand\nLine2")
    rep = build_financial_statements(demo)
    assert rep["shop"] == "Pipe | Brand Line2"

    term = render_financial_statements_terminal(rep)
    md = render_financial_statements_markdown(rep)

    for token in (
        "statements-1.0",
        "2026-Q3",
        "2026-09-30",
        "$460,750.00",
        "$294,880.00",
        "$83,270.00",
        "$56,627.60",
        "$59,860.00",
        "$168,360.00",
        "$467,360.00",
        "$202,732.40",
        "$264,627.60",
        "3.81x",
        "0.77x",
        "VERIFIED",
    ):
        assert token in term, f"Missing {token!r} in terminal output"
        assert token in md, f"Missing {token!r} in markdown output"

    assert r"Pipe \| Brand Line2" in md
    assert "\nLine2" not in md
    assert "\nLine2" not in term

    # Resilient on empty dicts
    assert "statements-1.0" in render_financial_statements_terminal({})
    assert "statements-1.0" in render_financial_statements_markdown({})


def test_html_renderer_enforces_strict_csp_zero_cdn_xss_escaping_and_responsive_layout() -> None:
    xss_shop = '<script>alert("xss")</script> & "Maya\'s Studio"\u2028\u2029'
    period = make_demo_financial_period(seed=42, shop=xss_shop)
    period["period_label"] = '2026-Q3 <img src=x onerror=alert(1)>'
    rep = build_financial_statements(period, include_html=True)
    html_doc = rep["html_report"]

    # Strict CSP and zero external URLs or scripts
    assert f'<meta http-equiv="Content-Security-Policy" content="{STATEMENTS_HTML_CSP}">' in html_doc
    assert "http://" not in html_doc
    assert "https://" not in html_doc
    assert "<script" not in html_doc.lower()
    assert "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;" in html_doc
    assert "&lt;img src=x onerror=alert(1)&gt;" in html_doc
    assert "\u2028" not in html_doc
    assert "\u2029" not in html_doc

    # Responsive & print CSS contracts
    assert ".tbl-wrap { width: 100%; overflow-x: auto;" in html_doc
    assert "@media (prefers-color-scheme: dark)" in html_doc
    assert "@media print" in html_doc
    assert "<svg" in html_doc

    # All 4 sections + tie-out banner present
    assert "4-WAY EXACT-CENT GAAP TIE-OUT VERIFIED" in html_doc
    assert "1. Income Statement" in html_doc
    assert "2. Comparative Balance Sheet" in html_doc
    assert "3. Statement of Cash Flows" in html_doc
    assert "4. Lender &amp; Investor Ratios" in html_doc
    assert "$460,750.00" in html_doc
    assert "$467,360.00" in html_doc
    assert "3.81x" in html_doc
    assert "0.77x" in html_doc

    # Resilient on empty dict
    empty_html = render_financial_statements_html({})
    assert STATEMENTS_HTML_CSP in empty_html
    assert "<!DOCTYPE html>" in empty_html


def test_negative_ending_cash_overdraft_period_still_ties_out_and_renders() -> None:
    period = {
        "shop": "Heavy CapEx Co",
        "period_label": "2026-Q4",
        "as_of_date": "2026-12-31",
        "opening_balance_sheet": {
            "cash_usd": 10000.0,
            "net_ppe_usd": 20000.0,
            "contributed_capital_usd": 30000.0,
        },
        "income_activity": {
            "gross_revenue_usd": 5000.0,
            "cogs_usd": 4000.0,
            "payroll_and_ops_usd": 6000.0,
            "depreciation_usd": 1000.0,
            "income_tax_rate_pct": 24.0,
        },
        "capital_and_financing": {
            "capex_usd": 15000.0,
        },
    }
    rep = build_financial_statements(period, include_html=True)
    _assert_four_way_tie_out(rep)
    _assert_all_ratios_finite_or_none(rep["ratios"])
    assert rep["balance_sheet"]["cash_cents"] < 0
    assert rep["cash_flow_statement"]["ending_cash_cents"] == rep["balance_sheet"]["cash_cents"]
    assert "(" in render_financial_statements_terminal(rep)
    assert "(" in rep["html_report"]


def test_integer_cents_input_keys_work_across_all_sections() -> None:
    period = {
        "shop": "Cents Native Co",
        "period_label": "2026-M09",
        "as_of_date": "2026-09-30",
        "opening_balance_sheet": {
            "cash_cents": 5_000_000,
            "inventory_cents": 2_000_000,
            "accounts_payable_cents": 1_000_000,
            "contributed_capital_cents": 6_000_000,
        },
        "income_activity": {
            "gross_revenue_cents": 3_000_000,
            "returns_and_discounts_cents": 150_000,
            "cogs_cents": 950_000,
            "payroll_and_ops_cents": 800_000,
            "income_tax_rate_pct": 20,
        },
        "working_capital_ending": {
            "inventory_cents": 2_250_000,
            "accounts_payable_cents": 1_300_000,
            "tax_payable_cents": 120_000,
        },
        "capital_and_financing": {
            "capex_cents": 400_000,
            "owner_draws_cents": 250_000,
        },
    }
    rep = build_financial_statements(period)
    _assert_four_way_tie_out(rep)
    assert rep["income_statement"]["net_revenue_cents"] == 2_850_000
    assert rep["income_statement"]["gross_profit_cents"] == 1_900_000
    assert rep["income_statement"]["pre_tax_income_cents"] == 1_100_000
    assert rep["income_statement"]["income_tax_expense_cents"] == 220_000
    assert rep["income_statement"]["net_income_cents"] == 880_000


def test_string_currency_formatting_and_negative_zero_normalization() -> None:
    period = {
        "opening_balance_sheet": {
            "cash_usd": "$12,500.00",
            "inventory_usd": -0.0,
            "contributed_capital_usd": "10,000.00",
            "retained_earnings_usd": "+$2,500.00",
        },
        "income_activity": {
            "gross_revenue_usd": "$4,000.00",
            "cogs_usd": "$1,500.00",
            "income_tax_rate_pct": "20.0",
        },
    }
    rep = build_financial_statements(period)
    _assert_four_way_tie_out(rep)
    assert rep["balance_sheet"]["opening"]["cash_cents"] == 1_250_000
    assert rep["balance_sheet"]["opening"]["inventory_cents"] == 0
    assert rep["income_statement"]["net_income_cents"] == 200_000

