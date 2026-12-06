"""
Safe-to-Spend Cash & Tax / Restock Reserve Vault (Pure Deterministic Sidecar).
==============================================================================
Answers the single question micro-sellers get blindsided by every April:
  "My bank shows profit — how much is ACTUALLY safe to spend vs owed to
   sales tax, quarterly income tax, urgent restocks, and pending disputes?"

Design:
- 100% deterministic pure consumer of a Daily Close dict (`close`).
- Zero third-party deps, zero LLM arithmetic, offline, $0.
- Clamps user-supplied tax rates to safe bounds and cites close sources.
"""
from __future__ import annotations

from datetime import date
from typing import Any

DISCLAIMER = "Deterministic reserve estimate from user-supplied rates; not tax or legal advice."

_IRS_QUARTERLY_MONTH_DAYS: tuple[tuple[int, int], ...] = (
    (1, 15),
    (4, 15),
    (6, 15),
    (9, 15),
)


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(value)))


def _next_irs_quarterly_due(ref: date) -> tuple[date, int]:
    """Return `(next_due_date, days_until)` among Jan 15, Apr 15, Jun 15, Sep 15."""
    candidates = [date(ref.year, m, d) for m, d in _IRS_QUARTERLY_MONTH_DAYS]
    candidates.append(date(ref.year + 1, 1, 15))
    for due in sorted(candidates):
        if due >= ref:
            return due, (due - ref).days
    fallback = date(ref.year + 1, 1, 15)
    return fallback, (fallback - ref).days


def _compute_urgent_reorder_reserve(close: dict[str, Any]) -> tuple[float, list[str]]:
    """Compute cash needed for urgent / planned reorders from `reorder_plan`."""
    plan = close.get("reorder_plan")
    cites: list[str] = []
    if not isinstance(plan, dict):
        return 0.0, cites

    lines = plan.get("lines")
    if isinstance(lines, list) and lines:
        urgent_lines = [
            ln
            for ln in lines
            if isinstance(ln, dict)
            and str(ln.get("urgency", "")).strip().upper() in ("ORDER TODAY", "THIS WEEK", "")
        ]
        total = 0.0
        for ln in urgent_lines:
            raw_cost = ln.get("allocated_cost_usd")
            if raw_cost is None:
                raw_cost = ln.get("reorder_cost_usd", 0.0)
            cost = max(0.0, float(raw_cost or 0.0))
            total += cost
            cite = str(ln.get("citation") or "").strip()
            if cite and cite not in cites:
                cites.append(cite)
        return round(total, 2), cites

    val = plan.get("allocated_usd")
    if val is None:
        val = plan.get("total_needed_usd", 0.0)
    return round(max(0.0, float(val or 0.0)), 2), cites


def compute_tax_cash_reserve(
    close: dict[str, Any],
    *,
    sales_tax_rate_pct: float = 0.0,
    income_tax_rate_pct: float = 25.0,
    cash_on_hand_usd: float | None = None,
    upcoming_bills_usd: float = 0.0,
    period_days: int = 7,
    today: date | None = None,
) -> dict[str, Any]:
    """Compute deterministic tax escrow, restock reserve, and Safe-to-Spend cash."""
    kpis = close.get("kpis") or {}
    gmv = float(kpis.get("gmv", 0.0) or 0.0)
    true_profit = float(kpis.get("true_profit", 0.0) or 0.0)
    money_at_risk_usd = max(0.0, float(kpis.get("money_at_risk_usd", 0.0) or 0.0))

    recon = close.get("payout_reconciliation") or {}
    unmatched_exposure_usd = max(0.0, float(recon.get("unmatched_exposure_usd", 0.0) or 0.0))

    sales_rate = _clamp(sales_tax_rate_pct, 0.0, 25.0)
    income_rate = _clamp(income_tax_rate_pct, 0.0, 60.0)
    p_days = max(1, int(period_days or 1))
    bills = max(0.0, float(upcoming_bills_usd or 0.0))
    ref_date = today or date.today()

    sales_tax_escrow_usd = round(max(0.0, gmv) * sales_rate / 100.0, 2)
    income_tax_reserve_usd = round(max(0.0, true_profit) * income_rate / 100.0, 2)
    total_tax_reserve_usd = round(sales_tax_escrow_usd + income_tax_reserve_usd, 2)
    quarterly_tax_projection_usd = round(income_tax_reserve_usd * (91.25 / p_days), 2)

    next_due, days_until = _next_irs_quarterly_due(ref_date)
    urgent_reorder_reserve_usd, reorder_cites = _compute_urgent_reorder_reserve(close)
    dispute_buffer_usd = round(money_at_risk_usd + unmatched_exposure_usd, 2)

    safe_to_spend_from_period_usd = round(
        true_profit - total_tax_reserve_usd - urgent_reorder_reserve_usd,
        2,
    )
    safe_after_risk_usd = round(safe_to_spend_from_period_usd - dispute_buffer_usd, 2)

    owner_draw_from_cash_usd: float | None = None
    cash_shortfall_usd = 0.0
    cash_clean: float | None = None
    if cash_on_hand_usd is not None:
        cash_clean = round(float(cash_on_hand_usd), 2)
        obligations = total_tax_reserve_usd + urgent_reorder_reserve_usd + bills
        owner_draw_from_cash_usd = round(max(0.0, cash_clean - obligations), 2)
        cash_shortfall_usd = round(max(0.0, obligations - cash_clean), 2)

    if safe_to_spend_from_period_usd < 0 or cash_shortfall_usd > 0:
        status = "CASH_SQUEEZE"
    elif safe_after_risk_usd < 0:
        status = "TIGHT"
    else:
        status = "HEALTHY"

    if total_tax_reserve_usd > 0:
        daily_transfer_note = f"Move ${total_tax_reserve_usd:.2f} to Tax Sub-Account today"
    else:
        daily_transfer_note = "No tax transfer needed today ($0.00 reserve)"

    citations: list[str] = ["[close:kpis]"]
    for c in reorder_cites:
        if c not in citations:
            citations.append(c)
    for c in recon.get("citations") or []:
        cs = str(c).strip()
        if cs and cs not in citations:
            citations.append(cs)

    return {
        "shop": str(close.get("shop") or "our shop"),
        "date": str(close.get("date") or ref_date.isoformat()),
        "inputs": {
            "sales_tax_rate_pct": round(sales_rate, 3),
            "income_tax_rate_pct": round(income_rate, 3),
            "cash_on_hand_usd": cash_clean,
            "upcoming_bills_usd": round(bills, 2),
            "period_days": p_days,
            "today": ref_date.isoformat(),
        },
        "gmv_usd": round(gmv, 2),
        "true_profit_usd": round(true_profit, 2),
        "sales_tax_escrow_usd": sales_tax_escrow_usd,
        "income_tax_reserve_usd": income_tax_reserve_usd,
        "total_tax_reserve_usd": total_tax_reserve_usd,
        "quarterly_tax_projection_usd": quarterly_tax_projection_usd,
        "next_irs_due_date": next_due.isoformat(),
        "days_until_quarterly_due": days_until,
        "urgent_reorder_reserve_usd": urgent_reorder_reserve_usd,
        "dispute_buffer_usd": dispute_buffer_usd,
        "money_at_risk_usd": round(money_at_risk_usd, 2),
        "unmatched_exposure_usd": round(unmatched_exposure_usd, 2),
        "upcoming_bills_usd": round(bills, 2),
        "safe_to_spend_from_period_usd": safe_to_spend_from_period_usd,
        "safe_after_risk_usd": safe_after_risk_usd,
        "owner_draw_from_cash_usd": owner_draw_from_cash_usd,
        "cash_shortfall_usd": cash_shortfall_usd,
        "status": status,
        "daily_transfer_note": daily_transfer_note,
        "citations": citations,
        "disclaimer": DISCLAIMER,
        "deterministic": True,
        "free": True,
        "offline": True,
    }


__all__ = ["DISCLAIMER", "compute_tax_cash_reserve"]
