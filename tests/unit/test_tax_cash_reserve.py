"""Unit tests for Safe-to-Spend Cash & Tax/Restock Reserve Vault (tax_cash_reserve.py)."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from omni_one.packs.seller_close import build_daily_close
from omni_one.packs.seller_os import build_seller_briefing, ingest_seller_folder, make_seller_demo_folder
from omni_one.packs.seller_scenarios import run_all_scenarios
from omni_one.packs.tax_cash_reserve import DISCLAIMER, compute_tax_cash_reserve


def _demo_close(tmp_path: Path) -> dict:
    d = make_seller_demo_folder(tmp_path / "shop", seed=42)
    evs, _ = ingest_seller_folder(d)
    return build_daily_close(evs, build_seller_briefing(evs), run_all_scenarios(evs), source_folder=d)


def test_demo_golden_tax_reserve_and_safe_to_spend(tmp_path: Path):
    """Exact deterministic arithmetic on golden seed=42 close ($274 GMV, $169.09 profit, $40 reorder, $102.75 risk)."""
    close = _demo_close(tmp_path)
    res = compute_tax_cash_reserve(close, today=date(2026, 4, 1))

    assert res["gmv_usd"] == 274.0
    assert res["true_profit_usd"] == 169.09
    assert res["sales_tax_escrow_usd"] == 0.0
    assert res["income_tax_reserve_usd"] == 42.27  # round(169.09 * 0.25, 2)
    assert res["total_tax_reserve_usd"] == 42.27
    assert res["quarterly_tax_projection_usd"] == round(42.27 * (91.25 / 7), 2)
    assert res["next_irs_due_date"] == "2026-04-15"
    assert res["days_until_quarterly_due"] == 14
    assert res["urgent_reorder_reserve_usd"] == 40.0
    assert res["dispute_buffer_usd"] == 102.75
    assert res["safe_to_spend_from_period_usd"] == 86.82  # 169.09 - 42.27 - 40.00
    assert res["safe_after_risk_usd"] == -15.93  # 86.82 - 102.75
    assert res["owner_draw_from_cash_usd"] is None
    assert res["cash_shortfall_usd"] == 0.0
    assert res["status"] == "TIGHT"
    assert res["daily_transfer_note"] == "Move $42.27 to Tax Sub-Account today"
    assert res["disclaimer"] == DISCLAIMER
    assert res["deterministic"] is True
    assert res["free"] is True
    assert res["offline"] is True
    assert "[close:kpis]" in res["citations"]
    assert any("inventory.csv" in c for c in res["citations"])


@pytest.mark.parametrize(
    ("today_val", "expected_due", "expected_days"),
    [
        (date(2026, 1, 1), "2026-01-15", 14),
        (date(2026, 1, 15), "2026-01-15", 0),
        (date(2026, 1, 16), "2026-04-15", 89),
        (date(2026, 4, 15), "2026-04-15", 0),
        (date(2026, 4, 16), "2026-06-15", 60),
        (date(2026, 6, 16), "2026-09-15", 91),
        (date(2026, 9, 16), "2027-01-15", 121),
        (date(2026, 12, 31), "2027-01-15", 15),
    ],
)
def test_irs_quarterly_due_date_rollover(today_val: date, expected_due: str, expected_days: int):
    close = {"kpis": {"gmv": 100.0, "true_profit": 50.0, "money_at_risk_usd": 0.0}}
    res = compute_tax_cash_reserve(close, today=today_val)
    assert res["next_irs_due_date"] == expected_due
    assert res["days_until_quarterly_due"] == expected_days


def test_sales_tax_clamping_cash_on_hand_and_statuses():
    close = {
        "shop": "Craft Studio",
        "kpis": {"gmv": 1000.0, "true_profit": 400.0, "money_at_risk_usd": 20.0},
        "reorder_plan": {"allocated_usd": 100.0, "total_needed_usd": 120.0},
        "payout_reconciliation": {
            "unmatched_exposure_usd": 30.0,
            "citations": ["[payouts.csv:4]"],
        },
    }

    # Rates clamped: sales_tax > 25 -> 25%, income_tax > 60 -> 60%
    clamped = compute_tax_cash_reserve(
        close,
        sales_tax_rate_pct=99.0,
        income_tax_rate_pct=95.0,
        period_days=0,  # clamped to >= 1
        today=date(2026, 5, 1),
    )
    assert clamped["inputs"]["sales_tax_rate_pct"] == 25.0
    assert clamped["inputs"]["income_tax_rate_pct"] == 60.0
    assert clamped["inputs"]["period_days"] == 1
    assert clamped["sales_tax_escrow_usd"] == 250.0
    assert clamped["income_tax_reserve_usd"] == 240.0
    assert clamped["total_tax_reserve_usd"] == 490.0
    assert clamped["dispute_buffer_usd"] == 50.0
    assert clamped["safe_to_spend_from_period_usd"] == -190.0  # 400 - 490 - 100
    assert clamped["status"] == "CASH_SQUEEZE"
    assert "[payouts.csv:4]" in clamped["citations"]

    # Negative rates clamped to 0, healthy cash on hand
    healthy = compute_tax_cash_reserve(
        close,
        sales_tax_rate_pct=-5.0,
        income_tax_rate_pct=20.0,
        cash_on_hand_usd=500.0,
        upcoming_bills_usd=75.0,
        today=date(2026, 5, 1),
    )
    assert healthy["sales_tax_escrow_usd"] == 0.0
    assert healthy["income_tax_reserve_usd"] == 80.0
    assert healthy["safe_to_spend_from_period_usd"] == 220.0  # 400 - 80 - 100
    assert healthy["safe_after_risk_usd"] == 170.0  # 220 - 50
    assert healthy["owner_draw_from_cash_usd"] == 245.0  # 500 - 80 - 100 - 75
    assert healthy["cash_shortfall_usd"] == 0.0
    assert healthy["status"] == "HEALTHY"

    # Cash shortfall triggers CASH_SQUEEZE even when period profit is positive
    squeeze = compute_tax_cash_reserve(
        close,
        sales_tax_rate_pct=8.0,
        income_tax_rate_pct=20.0,
        cash_on_hand_usd=150.0,
        upcoming_bills_usd=100.0,
        today=date(2026, 5, 1),
    )
    # obligations = 80 (sales) + 80 (income) + 100 (reorder) + 100 (bills) = 360
    assert squeeze["owner_draw_from_cash_usd"] == 0.0
    assert squeeze["cash_shortfall_usd"] == 210.0
    assert squeeze["status"] == "CASH_SQUEEZE"


def test_negative_profit_zero_income_tax_and_watch_only_reorders():
    close = {
        "kpis": {"gmv": 200.0, "true_profit": -40.0, "money_at_risk_usd": 0.0},
        "reorder_plan": {
            "total_needed_usd": 80.0,
            "lines": [
                {"product": "Slow Item", "urgency": "watch", "reorder_cost_usd": 80.0},
            ],
        },
    }
    res = compute_tax_cash_reserve(close, sales_tax_rate_pct=0.0, income_tax_rate_pct=25.0)
    assert res["income_tax_reserve_usd"] == 0.0
    assert res["total_tax_reserve_usd"] == 0.0
    assert res["urgent_reorder_reserve_usd"] == 0.0
    assert res["safe_to_spend_from_period_usd"] == -40.0
    assert res["status"] == "CASH_SQUEEZE"
    assert "$0.00" in res["daily_transfer_note"]
