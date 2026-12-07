"""Unit tests for IRS Form 1099-K & Schedule C Tax-Season Engine (tax_season.py)."""
from __future__ import annotations

import copy
import csv
import io
import random
from decimal import Decimal
from pathlib import Path

import pytest

from omni_one.core.proof import compute_close_digest
from omni_one.packs.seller_close import build_daily_close
from omni_one.packs.seller_os import (
    build_seller_briefing,
    ingest_seller_folder,
    make_seller_demo_folder,
)
from omni_one.packs.seller_scenarios import run_all_scenarios
from omni_one.packs.tax_season import (
    QUARTERLY_DUE_DATES,
    SE_TAX_NET_EARNINGS_FACTOR,
    SE_TAX_RATE,
    TAX_DISCLAIMER,
    TAX_SEASON_SCHEMA_VERSION,
    make_demo_tax_season_inputs,
    reconcile_1099k_schedule_c,
    render_tax_season_markdown,
    render_tax_season_terminal,
    schedule_c_to_csv,
)


def _make_close(
    *,
    gmv: float,
    fees: float = 0.0,
    shipping: float = 0.0,
    cogs: float = 0.0,
    orders: int = 10,
    date_str: str = "2026-06-30",
    shop: str = "Test Studio",
) -> dict:
    net = round(gmv - fees - shipping, 2)
    true_profit = round(net - cogs, 2)
    return {
        "date": date_str,
        "shop": shop,
        "kpis": {
            "gmv": gmv,
            "fees": fees,
            "shipping": shipping,
            "net": net,
            "cogs": cogs,
            "true_profit": true_profit,
            "orders": orders,
        },
    }


def test_public_constants_and_quarterly_schedule_spec():
    assert TAX_SEASON_SCHEMA_VERSION == "tax-season-1.0"
    assert isinstance(SE_TAX_NET_EARNINGS_FACTOR, Decimal)
    assert str(SE_TAX_NET_EARNINGS_FACTOR) == "0.9235"
    assert isinstance(SE_TAX_RATE, Decimal)
    assert str(SE_TAX_RATE) == "0.153"
    assert len(QUARTERLY_DUE_DATES) == 4
    assert [(q["quarter"], q["month"], q["day"], q["year_offset"]) for q in QUARTERLY_DUE_DATES] == [
        ("Q1", 4, 15, 0),
        ("Q2", 6, 15, 0),
        ("Q3", 9, 15, 0),
        ("Q4", 1, 15, 1),
    ]
    disc_lower = TAX_DISCLAIMER.lower()
    assert "cpa" in disc_lower
    assert "not tax" in disc_lower or "not legal" in disc_lower
    assert "deterministic" in disc_lower


def test_demo_reconciliation_conservation_vouchers_savings_and_disclaimer():
    inputs = make_demo_tax_season_inputs(seed=42, shop="Maya Craft Studio")
    assert len(inputs["closes"]) == 12
    assert len(inputs["other_deductions"]) == 3

    report = reconcile_1099k_schedule_c(**inputs)

    assert report["schema_version"] == TAX_SEASON_SCHEMA_VERSION
    assert report["shop"] == "Maya Craft Studio"
    assert report["tax_year"] == 2026
    assert report["closes_count"] == 12
    assert report["deterministic"] is True
    assert report["free"] is True
    assert report["offline"] is True
    assert report["disclaimer"] == TAX_DISCLAIMER

    # Exact algebraic reconciliation verified to 0 cents
    assert report["reconciliation_verified"] is True
    assert report["residual_cents"] == 0
    sched_c = report["schedule_c"]
    assert sched_c["reconciliation_verified"] is True
    assert sched_c["residual_cents"] == 0
    recomputed_line_31 = (
        sched_c["line_1_gross_receipts_cents"]
        - sched_c["line_2_returns_allowances_cents"]
        - sched_c["sales_tax_passthrough_cents"]
        - sched_c["line_4_cogs_cents"]
        - sched_c["line_10_commissions_fees_cents"]
        - sched_c["line_27a_shipping_postage_cents"]
        - sched_c["line_27b_other_deductions_cents"]
        - sched_c["line_30_home_office_cents"]
    )
    assert recomputed_line_31 == sched_c["line_31_net_profit_cents"]
    assert sched_c["line_31_net_profit_cents"] > 0

    # 1099-K matched on demo
    assert report["variance_status"] == "MATCHED"
    assert report["form_1099k_bridge"]["unexplained_variance_cents"] == 0

    # Exact penny-equal 4-quarter Form 1040-ES split
    vouchers = report["quarterly_vouchers"]
    assert len(vouchers) == 4
    assert [v["quarter"] for v in vouchers] == ["Q1", "Q2", "Q3", "Q4"]
    assert [v["due_date"] for v in vouchers] == [
        "2026-04-15",
        "2026-06-15",
        "2026-09-15",
        "2027-01-15",
    ]
    assert sum(v["amount_cents"] for v in vouchers) == report["tax_estimate"]["total_estimated_tax_cents"]
    voucher_usd_sum = sum(Decimal(str(v["amount_usd"])) for v in vouchers)
    assert voucher_usd_sum == Decimal(str(report["total_estimated_tax_usd"]))

    # Positive tax savings from reconciling 1099-K gross vs net profit
    assert report["naive_gross_tax_usd"] > report["reconciled_tax_usd"] > 0
    assert report["deductions_tax_savings_usd"] > 0
    assert (
        report["tax_estimate"]["naive_gross_tax_cents"] - report["tax_estimate"]["reconciled_tax_cents"]
        == report["tax_estimate"]["deductions_tax_savings_cents"]
    )

    # Partial Tax Reserve Vault funding gap on demo
    assert 0.0 < report["vault_coverage_pct"] < 100.0
    assert report["vault_funding_gap_usd"] > 0.0
    assert report["vault"]["vault_status"] == "PARTIALLY_FUNDED"
    assert report["status"] == "ACTION_REQUIRED"

    # VCP digests and citations anchored
    assert len(report["close_digests"]) == 12
    assert all(len(d) == 64 for d in report["close_digests"])
    for expected_cite in (
        "[tax:1099k:box_1a]",
        "[tax:schedule_c:line_1]",
        "[tax:schedule_c:line_2]",
        "[tax:schedule_c:line_4]",
        "[tax:schedule_c:line_10]",
        "[tax:schedule_c:line_23]",
        "[tax:schedule_c:line_27a]",
        "[tax:schedule_c:line_27b]",
        "[tax:schedule_c:line_30]",
        "[tax:schedule_c:line_31]",
        "[tax:1040es:q1]",
        "[tax:1040es:q2]",
        "[tax:1040es:q3]",
        "[tax:1040es:q4]",
    ):
        assert expected_cite in report["citations"]
    assert any(c.startswith("[vcp:close:") for c in report["citations"])

    # Determinism: same seed yields bit-identical output
    report_repeat = reconcile_1099k_schedule_c(**make_demo_tax_season_inputs(seed=42, shop="Maya Craft Studio"))
    assert report == report_repeat


def test_exact_hand_verified_tax_math_and_quarterly_penny_remainder():
    # Choose exact profit = $10,000.00 (1,000,000 cents)
    # Line 1 = $12,000.00 (GMV $11,000 + sales tax $750 + returns $250)
    # Deduct: returns $250, sales tax $750, COGS $400, fees $300, shipping $200, other $75, home office $25
    # => Line 31 Net Profit = $10,000.00 (1,000,000 cents)
    close = _make_close(gmv=11000.00, fees=300.00, shipping=200.00, cogs=400.00)
    report = reconcile_1099k_schedule_c(
        close,
        form_1099k_gross_usd=12000.00,
        tax_year=2026,
        sales_tax_passthrough_usd=750.00,
        returns_allowances_usd=250.00,
        other_deductions=[{"name": "Packaging", "amount_usd": 75.00}],
        home_office_usd=25.00,
        federal_marginal_pct=22.0,
        state_tax_pct=5.0,
        tax_vault_balance_usd=2000.00,
    )

    assert report["reconciliation_verified"] is True
    assert report["residual_cents"] == 0
    assert report["schedule_c"]["line_31_net_profit_cents"] == 1_000_000

    # Hand-computed exact integer-cent math:
    # se_taxable = round_half_up(1_000_000 * 0.9235) = 923_500 ($9,235.00)
    # se_tax = round_half_up(923_500 * 0.153) = round_half_up(141295.5) = 141_296 ($1,412.96)
    # half_se = 141_296 // 2 = 70_648 ($706.48)
    # taxable_income = 1_000_000 - 70_648 = 929_352 ($9,293.52)
    # fed = round_half_up(929_352 * 0.22) = round_half_up(204457.44) = 204_457 ($2,044.57)
    # state = round_half_up(929_352 * 0.05) = round_half_up(46467.60) = 46_468 ($464.68)
    # total = 141_296 + 204_457 + 46_468 = 392_221 ($3,922.21) -> remainder 1 mod 4!
    te = report["tax_estimate"]
    assert te["se_taxable_earnings_cents"] == 923_500
    assert te["self_employment_tax_cents"] == 141_296
    assert te["half_se_deduction_cents"] == 70_648
    assert te["taxable_income_cents"] == 929_352
    assert te["federal_income_tax_cents"] == 204_457
    assert te["state_income_tax_cents"] == 46_468
    assert te["total_estimated_tax_cents"] == 392_221
    assert report["total_estimated_tax_usd"] == 3922.21

    # 392_221 = 4 * 98_055 + 1 => Q1 gets extra cent, Q2..Q4 get 98_055
    v_cents = [v["amount_cents"] for v in report["quarterly_vouchers"]]
    assert v_cents == [98_056, 98_055, 98_055, 98_055]
    assert sum(v_cents) == 392_221

    # Vault gap: 392_221 - 200_000 = 192_221 ($1,922.21)
    assert report["vault"]["vault_funding_gap_cents"] == 192_221
    assert report["vault_funding_gap_usd"] == 1922.21


def test_1099k_variance_detection_thresholds():
    # Expected 1099-K = 1000.00 + 80.00 + 20.00 = 1100.00
    close = _make_close(gmv=1000.00, fees=90.00, shipping=50.00, cogs=300.00)

    # 1. Exact match (0 variance)
    r_exact = reconcile_1099k_schedule_c(
        close,
        form_1099k_gross_usd=1100.00,
        sales_tax_passthrough_usd=80.00,
        returns_allowances_usd=20.00,
    )
    assert r_exact["variance_status"] == "MATCHED"
    assert r_exact["form_1099k_bridge"]["unexplained_variance_cents"] == 0

    # 2. Boundary within +/- $1.00 tolerance (exactly +100 and -100 cents -> MATCHED)
    r_plus_100 = reconcile_1099k_schedule_c(
        close,
        form_1099k_gross_usd=1101.00,
        sales_tax_passthrough_usd=80.00,
        returns_allowances_usd=20.00,
    )
    assert r_plus_100["variance_status"] == "MATCHED"
    assert r_plus_100["form_1099k_bridge"]["unexplained_variance_cents"] == 100

    r_minus_100 = reconcile_1099k_schedule_c(
        close,
        form_1099k_gross_usd=1099.00,
        sales_tax_passthrough_usd=80.00,
        returns_allowances_usd=20.00,
    )
    assert r_minus_100["variance_status"] == "MATCHED"
    assert r_minus_100["form_1099k_bridge"]["unexplained_variance_cents"] == -100

    # 3. Overreported 1099-K (> +$1.00 -> OVERREPORTED_1099K_REVIEW)
    r_over = reconcile_1099k_schedule_c(
        close,
        form_1099k_gross_usd=1101.01,
        sales_tax_passthrough_usd=80.00,
        returns_allowances_usd=20.00,
    )
    assert r_over["variance_status"] == "OVERREPORTED_1099K_REVIEW"
    assert r_over["status"] == "REVIEW_1099K_VARIANCE"
    assert r_over["form_1099k_bridge"]["unexplained_variance_cents"] == 101
    assert r_over["reconciliation_verified"] is True
    assert r_over["residual_cents"] == 0

    # 4. Underreported 1099-K (< -$1.00 -> UNDERREPORTED_1099K)
    r_under = reconcile_1099k_schedule_c(
        close,
        form_1099k_gross_usd=1098.99,
        sales_tax_passthrough_usd=80.00,
        returns_allowances_usd=20.00,
    )
    assert r_under["variance_status"] == "UNDERREPORTED_1099K"
    assert r_under["status"] == "REVIEW_1099K_VARIANCE"
    assert r_under["form_1099k_bridge"]["unexplained_variance_cents"] == -101
    assert r_under["reconciliation_verified"] is True
    assert r_under["residual_cents"] == 0

    # 5. None supplied -> uses expected 1099-K -> MATCHED
    r_default = reconcile_1099k_schedule_c(
        close,
        form_1099k_gross_usd=None,
        sales_tax_passthrough_usd=80.00,
        returns_allowances_usd=20.00,
    )
    assert r_default["variance_status"] == "MATCHED"
    assert r_default["form_1099k_bridge"]["form_1099k_supplied"] is False
    assert r_default["form_1099k_bridge"]["reported_1099k_gross_cents"] == 110_000


def test_net_loss_and_breakeven_produce_zero_tax_and_zero_vouchers():
    # Net loss: GMV $500, COGS $400, Fees $80, Shipping $70, Home Office $100 -> Line 31 = -$150
    loss_close = _make_close(gmv=500.00, fees=80.00, shipping=70.00, cogs=400.00)
    report = reconcile_1099k_schedule_c(
        loss_close,
        sales_tax_passthrough_usd=40.00,
        returns_allowances_usd=25.00,
        home_office_usd=100.00,
        tax_vault_balance_usd=0.0,
    )

    assert report["reconciliation_verified"] is True
    assert report["residual_cents"] == 0
    assert report["line_31_net_profit_usd"] == -150.0
    assert report["status"] == "NET_LOSS_NO_TAX_DUE"
    assert report["total_estimated_tax_usd"] == 0.0
    assert report["reconciled_tax_usd"] == 0.0
    assert report["tax_estimate"]["se_taxable_earnings_cents"] == 0
    assert report["tax_estimate"]["self_employment_tax_cents"] == 0
    assert report["tax_estimate"]["half_se_deduction_cents"] == 0
    assert report["tax_estimate"]["taxable_income_cents"] == 0
    assert report["tax_estimate"]["federal_income_tax_cents"] == 0
    assert report["tax_estimate"]["state_income_tax_cents"] == 0
    assert all(v["amount_cents"] == 0 and v["amount_usd"] == 0.0 for v in report["quarterly_vouchers"])
    assert report["vault_funding_gap_usd"] == 0.0
    assert report["vault_coverage_pct"] == 100.0
    assert report["vault"]["vault_status"] == "NO_TAX_DUE"
    # Naive gross tax on $565 raw 1099-K is positive, so reconciliation saves the entire naive amount
    assert report["naive_gross_tax_usd"] > 0.0
    assert report["deductions_tax_savings_usd"] == report["naive_gross_tax_usd"]

    # Exact break-even ($0.00 Line 31)
    even_close = _make_close(gmv=1000.00, fees=200.00, shipping=300.00, cogs=500.00)
    even_report = reconcile_1099k_schedule_c(even_close)
    assert even_report["line_31_net_profit_usd"] == 0.0
    assert even_report["total_estimated_tax_usd"] == 0.0
    assert all(v["amount_usd"] == 0.0 for v in even_report["quarterly_vouchers"])

    # Empty closes list
    empty_report = reconcile_1099k_schedule_c([])
    assert empty_report["closes_count"] == 0
    assert empty_report["reconciliation_verified"] is True
    assert empty_report["total_estimated_tax_usd"] == 0.0


def test_single_close_and_multi_close_aggregation_and_real_daily_close(tmp_path: Path):
    c1 = _make_close(gmv=1250.33, fees=112.53, shipping=84.10, cogs=400.00, date_str="2026-01-31", shop="Birch Goods")
    c2 = _make_close(gmv=2349.67, fees=211.47, shipping=115.90, cogs=700.00, date_str="2026-02-28", shop="Birch Goods")

    r_single_dict = reconcile_1099k_schedule_c(c1)
    r_single_list = reconcile_1099k_schedule_c([c1])
    assert r_single_dict == r_single_list
    assert r_single_dict["shop"] == "Birch Goods"
    assert r_single_dict["close_digests"] == [compute_close_digest(c1)]

    r_multi = reconcile_1099k_schedule_c([c1, c2])
    assert r_multi["closes_count"] == 2
    assert r_multi["recorded_totals"]["recorded_gmv_cents"] == 360_000  # $3,600.00 exact
    assert r_multi["recorded_totals"]["fees_cents"] == 32_400  # $324.00 exact
    assert r_multi["recorded_totals"]["shipping_cents"] == 20_000  # $200.00 exact
    assert r_multi["recorded_totals"]["cogs_cents"] == 110_000  # $1,100.00 exact
    assert r_multi["date_range"] == {"start_date": "2026-01-31", "end_date": "2026-02-28"}
    assert r_multi["close_digests"] == [compute_close_digest(c1), compute_close_digest(c2)]
    assert r_multi["reconciliation_verified"] is True

    # End-to-end integration with real build_daily_close()
    demo_dir = make_seller_demo_folder(tmp_path / "shop", seed=42)
    evs, _ = ingest_seller_folder(demo_dir)
    real_close = build_daily_close(
        evs,
        build_seller_briefing(evs),
        run_all_scenarios(evs),
        date_str="2026-10-10",
        shop="Maya Craft Studio",
        source_folder=demo_dir,
    )
    r_real = reconcile_1099k_schedule_c(real_close, sales_tax_passthrough_usd=22.61)
    assert r_real["reconciliation_verified"] is True
    assert r_real["residual_cents"] == 0
    assert r_real["close_digests"] == [real_close["proof"]["close_digest"]]
    assert r_real["vcp_anchors"][0]["evidence_root"] == real_close["proof"]["evidence_root"]


def test_vault_fully_funded_and_overfunded_status():
    close = _make_close(gmv=5000.00, fees=450.00, shipping=250.00, cogs=1500.00)
    base = reconcile_1099k_schedule_c(close, tax_vault_balance_usd=0.0)
    assert base["vault"]["vault_status"] == "UNFUNDED"
    assert base["vault_coverage_pct"] == 0.0
    assert base["vault_funding_gap_usd"] == base["total_estimated_tax_usd"]

    funded = reconcile_1099k_schedule_c(
        close,
        tax_vault_balance_usd=base["total_estimated_tax_usd"] + 250.00,
    )
    assert funded["vault"]["vault_status"] == "FULLY_FUNDED"
    assert funded["vault_funding_gap_usd"] == 0.0
    assert funded["vault"]["vault_surplus_usd"] == 250.0
    assert funded["vault_coverage_pct"] > 100.0
    assert funded["status"] == "READY_FOR_CPA"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"tax_year": 1999},
        {"tax_year": 0},
        {"tax_year": True},
        {"tax_year": "2026"},
        {"federal_marginal_pct": -0.1},
        {"federal_marginal_pct": 60.1},
        {"federal_marginal_pct": float("nan")},
        {"federal_marginal_pct": True},
        {"state_tax_pct": -1.0},
        {"state_tax_pct": 25.1},
        {"state_tax_pct": float("inf")},
        {"sales_tax_passthrough_usd": -0.01},
        {"returns_allowances_usd": -5.0},
        {"home_office_usd": -100.0},
        {"form_1099k_gross_usd": -1.0},
        {"tax_vault_balance_usd": -10.0},
        {"other_deductions": [{"name": "Bad", "amount_usd": -1.0}]},
        {"other_deductions": "not-a-list"},
    ],
)
def test_validation_rejects_invalid_inputs_with_value_error(kwargs: dict):
    close = _make_close(gmv=1000.00)
    with pytest.raises(ValueError):
        reconcile_1099k_schedule_c(close, **kwargs)


def test_validation_rejects_invalid_closes_container():
    with pytest.raises(ValueError):
        reconcile_1099k_schedule_c("not-a-close")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        reconcile_1099k_schedule_c([{"kpis": {}}, "bad-item"])  # type: ignore[list-item]


def test_pure_sidecar_never_mutates_inputs_or_report():
    inputs = make_demo_tax_season_inputs(seed=7, shop="Pure Studio")
    closes_before = copy.deepcopy(inputs["closes"])
    deductions_before = copy.deepcopy(inputs["other_deductions"])

    report = reconcile_1099k_schedule_c(**inputs)
    assert inputs["closes"] == closes_before
    assert inputs["other_deductions"] == deductions_before

    report_before = copy.deepcopy(report)
    _ = schedule_c_to_csv(report)
    _ = render_tax_season_terminal(report)
    _ = render_tax_season_markdown(report)
    assert report == report_before


def test_schedule_c_to_csv_format_and_exact_totals():
    inputs = make_demo_tax_season_inputs(seed=42, shop="Maya Craft Studio")
    report = reconcile_1099k_schedule_c(**inputs)
    csv_text = schedule_c_to_csv(report)

    rows = list(csv.DictReader(io.StringIO(csv_text)))
    assert len(rows) >= 20
    assert list(rows[0].keys()) == [
        "Section",
        "Form",
        "Line",
        "Description",
        "AmountUSD",
        "DueDate",
        "Citation",
        "Notes",
    ]

    # Schedule C rows present with exact Line 1 & Line 31
    sched_rows = {r["Line"]: r for r in rows if r["Section"] == "Schedule C"}
    for line_name in ("Line 1", "Line 2", "Line 4", "Line 10", "Line 23", "Line 27a", "Line 27b", "Line 30", "Line 31"):
        assert line_name in sched_rows
    assert Decimal(sched_rows["Line 1"]["AmountUSD"]) == Decimal(
        f"{report['schedule_c']['line_1_gross_receipts_usd']:.2f}"
    )
    assert Decimal(sched_rows["Line 31"]["AmountUSD"]) == Decimal(
        f"{report['schedule_c']['line_31_net_profit_usd']:.2f}"
    )

    # Itemized Line 27b detail rows present and sum to Line 27b
    detail_rows = [r for r in rows if r["Section"] == "Schedule C Detail"]
    assert len(detail_rows) == 3
    assert sum(Decimal(r["AmountUSD"]) for r in detail_rows) == Decimal(sched_rows["Line 27b"]["AmountUSD"])

    # Quarterly 1040-ES voucher rows present, dated, and sum exactly to total estimated tax
    q_rows = [r for r in rows if r["Section"] == "Quarterly 1040-ES"]
    assert [r["Line"] for r in q_rows] == ["Q1", "Q2", "Q3", "Q4"]
    assert [r["DueDate"] for r in q_rows] == ["2026-04-15", "2026-06-15", "2026-09-15", "2027-01-15"]
    assert sum(Decimal(r["AmountUSD"]) for r in q_rows) == Decimal(f"{report['total_estimated_tax_usd']:.2f}")


def test_terminal_and_markdown_renderers_include_key_sections_and_disclaimer():
    inputs = make_demo_tax_season_inputs(seed=42, shop="Maya | Craft Studio")
    report = reconcile_1099k_schedule_c(**inputs)

    term = render_tax_season_terminal(report)
    assert "OMNI-ONE TAX-SEASON ENGINE" in term
    assert "Maya | Craft Studio" in term
    assert "FORM 1099-K BOX 1A" in term
    assert "IRS SCHEDULE C (FORM 1040)" in term
    assert "Line 1" in term
    assert "Line 31" in term
    assert "QUARTERLY FORM 1040-ES VOUCHER SCHEDULE" in term
    assert "2026-04-15" in term
    assert "2027-01-15" in term
    assert "TAX RESERVE VAULT READINESS" in term
    assert TAX_DISCLAIMER in term

    md = render_tax_season_markdown(report)
    assert "## Omni-One Tax-Season Packet" in md
    assert r"Maya \| Craft Studio" in md
    assert "### 1. Form 1099-K Box 1a vs Recorded GMV Bridge" in md
    assert "### 2. IRS Schedule C (Form 1040) Line-Item Bridge" in md
    assert "### 3. Self-Employment & Estimated Income Tax" in md
    assert "### 4. Form 1040-ES Quarterly Estimated Tax Vouchers" in md
    assert "### 5. Tax Reserve Vault Readiness" in md
    assert "`2026-04-15`" in md
    assert "`2027-01-15`" in md
    assert TAX_DISCLAIMER in md


def test_randomized_invariants_exact_conservation_and_penny_voucher_sum():
    rng = random.Random(2026)
    seen_remainders: set[int] = set()

    for i in range(60):
        n_closes = rng.randint(1, 5)
        closes = [
            _make_close(
                gmv=round(rng.uniform(0.0, 25000.0), 3),
                fees=round(rng.uniform(0.0, 3000.0), 3),
                shipping=round(rng.uniform(0.0, 2000.0), 3),
                cogs=round(rng.uniform(0.0, 12000.0), 3),
                date_str=f"2026-0{rng.randint(1, 9)}-15",
            )
            for _ in range(n_closes)
        ]
        sales_tax = round(rng.uniform(0.0, 2500.0), 3)
        returns = round(rng.uniform(0.0, 1500.0), 3)
        home_office = round(rng.uniform(0.0, 1500.0), 2)
        other = [{"name": f"Exp {j}", "amount_usd": round(rng.uniform(0.0, 800.0), 3)} for j in range(rng.randint(0, 4))]
        form_1099k = None if i % 4 == 0 else round(rng.uniform(0.0, 90000.0), 2)

        report = reconcile_1099k_schedule_c(
            closes,
            form_1099k_gross_usd=form_1099k,
            tax_year=2025 + (i % 4),
            sales_tax_passthrough_usd=sales_tax,
            returns_allowances_usd=returns,
            other_deductions=other,
            home_office_usd=home_office,
            federal_marginal_pct=round(rng.uniform(0.0, 37.0), 2),
            state_tax_pct=round(rng.uniform(0.0, 13.3), 2),
            tax_vault_balance_usd=round(rng.uniform(0.0, 15000.0), 2),
        )

        assert report["reconciliation_verified"] is True
        assert report["residual_cents"] == 0

        total_tax_c = report["tax_estimate"]["total_estimated_tax_cents"]
        if total_tax_c > 0:
            seen_remainders.add(total_tax_c % 4)
        vouchers = report["quarterly_vouchers"]
        assert sum(v["amount_cents"] for v in vouchers) == total_tax_c
        assert sum(Decimal(str(v["amount_usd"])) for v in vouchers) == Decimal(str(report["total_estimated_tax_usd"]))
        # Max spread between any two quarterly vouchers is at most 1 cent
        v_cents = [v["amount_cents"] for v in vouchers]
        assert max(v_cents) - min(v_cents) <= 1

    # Confirm all four remainder classes (0, 1, 2, 3 mod 4) were exercised
    assert seen_remainders == {0, 1, 2, 3}
