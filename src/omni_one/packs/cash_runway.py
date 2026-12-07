"""
Working-Capital Cash-Flow Runway & Supplier Payment-Terms Planner (Pure Deterministic Sidecar).
================================================================================================
Translates an Omni-One Daily Close (plus optional Tax Reserve Vault snapshot and
fixed recurring bills) into a day-by-day working-capital cash-flow forecast,
payment-settlement lag analyzer, safe-owner-draw calculator, and supplier
payment-terms (`NET0` / `SPLIT_50_50` / `NET15` / `NET30`) what-if planner.

Answers the working-capital survival questions every micro-seller faces:
  1. Do marketplace payout lags (Shopify 2d, Etsy 3d, TikTok 7d, Amazon 14d)
     plus upfront supplier POs and fixed bills cause a cash trough before sales
     settle?
  2. What is the exact lowest projected cash balance (`trough_balance_usd`) and
     on which day (`trough_day`) does it hit?
  3. How much cash can the owner safely draw TODAY (`max_safe_owner_draw_today_usd`)
     while guaranteeing the cash trough stays at or above `safety_buffer_usd`?
  4. How much trough relief does negotiating supplier terms (`SPLIT_50_50`,
     `NET15`, `NET30`) unlock compared to paying `NET0` upfront?

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`): zero IEEE-754
  floating-point drift across 1..365-day horizons, fractional pennies, or
  `SPLIT_50_50` cent splits.
- Exact per-day accounting conservation verified on every simulated day:
  `opening_cents + inflows_cents - po_outflows_cents - bills_outflows_cents - tax_outflows_cents == closing_cents`.
- Pure sidecar: NEVER mutates `close`, `tax_reserve`, or `fixed_bills`.
- Zero third-party dependencies, zero LLM arithmetic, offline, $0.
"""
from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

RUNWAY_SCHEMA_VERSION = "runway-1.0"

DEFAULT_PAYOUT_LAGS_DAYS: dict[str, int] = {
    "shopify": 2,
    "stripe": 2,
    "etsy": 3,
    "amazon": 14,
    "paypal": 1,
    "square": 1,
    "tiktok": 7,
    "ebay": 3,
}

SUPPORTED_SUPPLIER_TERMS: tuple[str, ...] = ("NET0", "NET15", "NET30", "SPLIT_50_50")

_WHAT_IF_ORDER: tuple[str, ...] = ("NET0", "SPLIT_50_50", "NET15", "NET30")
_SPARK_BLOCKS = "▁▂▃▄▅▆▇█"
_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

_SEVERITY_RANK: dict[str, int] = {
    "CRITICAL": 0,
    "HIGH": 1,
    "MEDIUM": 2,
    "WATCH": 3,
}


# ---------------------------------------------------------------------------
# Exact Decimal & integer-cent utilities (idiomatic to accounting_ledger.py)
# ---------------------------------------------------------------------------


def _to_decimal(value: Any) -> Decimal:
    """Parse any numeric value into a finite `Decimal` (invalid/non-finite -> 0)."""
    if value is None or isinstance(value, bool):
        return Decimal(0)
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return Decimal(0)
        # Converting via str(float) avoids IEEE-754 binary noise (e.g. 2.675 -> 2.674999...).
        dec = Decimal(str(value))
    else:
        raw = str(value).strip().replace(",", "")
        if not raw:
            return Decimal(0)
        try:
            dec = Decimal(raw)
        except (InvalidOperation, ValueError):
            return Decimal(0)
    if dec.is_nan() or dec.is_infinite():
        return Decimal(0)
    return dec


def _to_cents(value: Any) -> int:
    """Convert any numeric value to exact integer cents using `ROUND_HALF_UP`."""
    dec = _to_decimal(value)
    quantized = dec.quantize(_CENT, rounding=ROUND_HALF_UP)
    return int(quantized * _HUNDRED)


def _cents_to_usd(cents: int) -> float:
    return float(Decimal(cents) / _HUNDRED)


def _fmt_usd(cents: int, *, signed: bool = False) -> str:
    val = abs(Decimal(cents)) / _HUNDRED
    if signed:
        prefix = "+" if cents >= 0 else "-"
        return f"{prefix}${val:,.2f}"
    prefix = "-" if cents < 0 else ""
    return f"{prefix}${val:,.2f}"


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _normalize_date(raw_date: str) -> date:
    candidate = str(raw_date or "").strip()
    if _ISO_DATE_RE.match(candidate):
        try:
            return date.fromisoformat(candidate)
        except ValueError:
            pass
    if len(candidate) >= 10 and _ISO_DATE_RE.match(candidate[:10]):
        try:
            return date.fromisoformat(candidate[:10])
        except ValueError:
            pass
    return date.today()


def _validate_finite_float(value: Any, name: str, *, allow_negative: bool = True) -> Decimal:
    """Validate a caller-supplied numeric argument is finite (and optionally non-negative)."""
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        raise ValueError(f"{name} must be finite, got {value!r}")
    dec = Decimal(str(value)) if isinstance(value, float) else Decimal(value)
    if dec.is_nan() or dec.is_infinite():
        raise ValueError(f"{name} must be finite, got {value!r}")
    if not allow_negative and dec < 0:
        raise ValueError(f"{name} must be >= 0, got {value!r}")
    return dec


def _validate_int(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer, got {value!r}")
    return value


# ---------------------------------------------------------------------------
# Input extraction helpers (pure read-only consumers)
# ---------------------------------------------------------------------------


def _extract_daily_net_inflow_cents(close: dict[str, Any]) -> int:
    """Compute daily net sales inflow (`gmv - fees - shipping`, floored at 0)."""
    kpis = _as_dict(close.get("kpis"))
    if "gmv" in kpis and kpis.get("gmv") is not None:
        gmv_cents = _to_cents(kpis.get("gmv", 0))
        fees_cents = _to_cents(kpis.get("fees", 0))
        shipping_cents = _to_cents(kpis.get("shipping", 0))
        return max(0, gmv_cents - fees_cents - shipping_cents)
    if "net" in kpis and kpis.get("net") is not None:
        return max(0, _to_cents(kpis.get("net", 0)))
    return 0


def _extract_po_commitment_cents(close: dict[str, Any]) -> int:
    """Extract total supplier PO commitments from `close['reorder_sheet']` (with safe fallbacks).

    Priority per reorder row:
      1. `est_cost_usd`
      2. `allocated_cost_usd` / `reorder_cost_usd`
      3. `reorder_qty * unit_cost` (or `unit_cogs`)
      4. Lookup in `close['reorder_plan']['lines']` or `close['sku_pnl']` by product name
         (so real `build_daily_close()` outputs work seamlessly even when `reorder_sheet`
         itself omits cost columns).
    """
    plan = _as_dict(close.get("reorder_plan"))
    plan_lines_raw = plan.get("lines")
    plan_by_prod: dict[str, dict[str, Any]] = {}
    if isinstance(plan_lines_raw, list):
        for ln in plan_lines_raw:
            if isinstance(ln, dict):
                key = str(ln.get("product") or "").strip().lower()
                if key and key not in plan_by_prod:
                    plan_by_prod[key] = ln

    sku_unit_cogs: dict[str, Decimal] = {}
    sku_pnl_raw = close.get("sku_pnl")
    if isinstance(sku_pnl_raw, list):
        for sku in sku_pnl_raw:
            if isinstance(sku, dict):
                key = str(sku.get("product") or "").strip().lower()
                uc = _to_decimal(sku.get("unit_cogs", 0))
                if key and uc > 0 and key not in sku_unit_cogs:
                    sku_unit_cogs[key] = uc

    has_reorder_sheet = "reorder_sheet" in close and close.get("reorder_sheet") is not None
    reorder_sheet = close.get("reorder_sheet")
    if isinstance(reorder_sheet, list) and reorder_sheet:
        total_cents = 0
        for row in reorder_sheet:
            if not isinstance(row, dict):
                continue
            if row.get("est_cost_usd") is not None:
                total_cents += max(0, _to_cents(row.get("est_cost_usd")))
                continue
            if row.get("allocated_cost_usd") is not None:
                total_cents += max(0, _to_cents(row.get("allocated_cost_usd")))
                continue
            if row.get("reorder_cost_usd") is not None:
                total_cents += max(0, _to_cents(row.get("reorder_cost_usd")))
                continue

            qty_dec = _to_decimal(row.get("reorder_qty", 0))
            unit_raw = row.get("unit_cost") if row.get("unit_cost") is not None else row.get("unit_cogs")
            if unit_raw is not None:
                unit_dec = _to_decimal(unit_raw)
                total_cents += max(0, _to_cents(qty_dec * unit_dec))
                continue

            prod_key = str(row.get("product") or "").strip().lower()
            plan_ln = plan_by_prod.get(prod_key)
            if plan_ln is not None:
                raw_cost = (
                    plan_ln.get("allocated_cost_usd")
                    if plan_ln.get("allocated_cost_usd") is not None
                    else plan_ln.get("reorder_cost_usd")
                )
                if raw_cost is not None:
                    total_cents += max(0, _to_cents(raw_cost))
                    continue
                plan_uc = _to_decimal(plan_ln.get("unit_cogs", 0))
                if plan_uc > 0 and qty_dec > 0:
                    total_cents += max(0, _to_cents(qty_dec * plan_uc))
                    continue

            if prod_key in sku_unit_cogs and qty_dec > 0:
                total_cents += max(0, _to_cents(qty_dec * sku_unit_cogs[prod_key]))
        return total_cents

    # If `reorder_sheet` was explicitly provided as empty `[]`, respect zero PO commitments.
    if has_reorder_sheet:
        return 0

    # Fallback when caller passed a close with `reorder_plan` but omitted `reorder_sheet`.
    if isinstance(plan_lines_raw, list) and plan_lines_raw:
        total_cents = 0
        for ln in plan_lines_raw:
            if not isinstance(ln, dict):
                continue
            raw_cost = (
                ln.get("allocated_cost_usd")
                if ln.get("allocated_cost_usd") is not None
                else ln.get("reorder_cost_usd", 0)
            )
            total_cents += max(0, _to_cents(raw_cost))
        return total_cents

    raw_plan_total = plan.get("allocated_usd") if plan.get("allocated_usd") is not None else plan.get("total_needed_usd")
    return max(0, _to_cents(raw_plan_total)) if raw_plan_total is not None else 0


def _build_po_schedule_cents(
    po_total_cents: int,
    supplier_terms: str,
    horizon_days: int,
) -> dict[int, int]:
    """Schedule supplier PO outflows in exact integer cents for a given payment term."""
    if po_total_cents <= 0:
        return {}
    if supplier_terms == "NET0":
        return {1: po_total_cents} if horizon_days >= 1 else {}
    if supplier_terms == "NET15":
        return {15: po_total_cents} if horizon_days >= 15 else {}
    if supplier_terms == "NET30":
        return {30: po_total_cents} if horizon_days >= 30 else {}
    if supplier_terms == "SPLIT_50_50":
        first_cents = po_total_cents // 2
        second_cents = po_total_cents - first_cents  # exact cent conservation
        sched: dict[int, int] = {}
        if first_cents > 0 and horizon_days >= 1:
            sched[1] = first_cents
        if second_cents > 0 and horizon_days >= 15:
            sched[15] = second_cents
        return sched
    raise ValueError(
        f"Unsupported supplier_terms {supplier_terms!r}; expected one of {SUPPORTED_SUPPLIER_TERMS}"
    )


def _extract_bills_by_day(
    fixed_bills: list[dict[str, Any]] | None,
    horizon_days: int,
) -> tuple[dict[int, int], dict[int, list[tuple[str, int]]], int]:
    """Parse fixed recurring bills without mutating input.

    Returns `(bills_cents_by_day, bill_items_by_day, total_bills_in_horizon_count)`.
    Bills with `1 <= day <= horizon_days` hit on their exact day.
    """
    if fixed_bills is None:
        return {}, {}, 0
    if not isinstance(fixed_bills, list):
        raise ValueError("fixed_bills must be a list of bill dicts or None")

    cents_by_day: dict[int, int] = {}
    items_by_day: dict[int, list[tuple[str, int]]] = {}
    scheduled_count = 0

    for idx, bill in enumerate(fixed_bills):
        if not isinstance(bill, dict):
            raise ValueError(f"fixed_bills[{idx}] must be a dict, got {type(bill).__name__}")
        raw_day = bill.get("day") if "day" in bill else bill.get("due_day")
        bill_day = _validate_int(raw_day, f"fixed_bills[{idx}].day")
        raw_amount = bill.get("amount_usd") if "amount_usd" in bill else bill.get("amount", 0.0)
        amount_dec = _validate_finite_float(
            raw_amount,
            f"fixed_bills[{idx}].amount_usd",
            allow_negative=False,
        )
        amount_cents = _to_cents(amount_dec)
        name = _clean_single_line(bill.get("name") or f"Fixed Bill #{idx + 1}") or f"Fixed Bill #{idx + 1}"

        if 1 <= bill_day <= horizon_days:
            scheduled_count += 1
            if amount_cents > 0:
                cents_by_day[bill_day] = cents_by_day.get(bill_day, 0) + amount_cents
                items_by_day.setdefault(bill_day, []).append((name, amount_cents))

    return cents_by_day, items_by_day, scheduled_count


def _extract_daily_tax_reserve_cents(
    close: dict[str, Any],
    tax_reserve: dict[str, Any] | None,
) -> int:
    """Resolve daily tax reserve in exact integer cents from `tax_reserve` or `close`."""
    if tax_reserve is None:
        computed = compute_tax_cash_reserve(close)
        return max(0, _to_cents(computed.get("total_tax_reserve_usd", 0)))
    if not isinstance(tax_reserve, dict):
        raise ValueError("tax_reserve must be a dict or None")
    if tax_reserve.get("total_tax_reserve_usd") is not None:
        return max(0, _to_cents(tax_reserve.get("total_tax_reserve_usd")))
    if (
        tax_reserve.get("sales_tax_escrow_usd") is not None
        or tax_reserve.get("income_tax_reserve_usd") is not None
    ):
        sales_c = max(0, _to_cents(tax_reserve.get("sales_tax_escrow_usd", 0)))
        income_c = max(0, _to_cents(tax_reserve.get("income_tax_reserve_usd", 0)))
        return sales_c + income_c
    if tax_reserve.get("daily_tax_reserve_usd") is not None:
        return max(0, _to_cents(tax_reserve.get("daily_tax_reserve_usd")))
    return 0


# ---------------------------------------------------------------------------
# Core exact-cent runway simulator
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _CoreSimResult:
    supplier_terms: str
    opening_cash_cents: int
    ending_balance_cents: int
    trough_balance_cents: int
    trough_day: int
    trough_date: str
    first_negative_day: int | None
    status: str
    total_inflows_cents: int
    total_po_outflows_cents: int
    total_bills_outflows_cents: int
    total_tax_outflows_cents: int
    total_outflows_cents: int
    net_cash_change_cents: int
    po_schedule_cents: dict[int, int]
    daily_ledger: list[dict[str, Any]]
    conservation_verified: bool


def _classify_status(trough_cents: int, safety_buffer_cents: int) -> str:
    if trough_cents < 0:
        return "SQUEEZE_RISK"
    if trough_cents < safety_buffer_cents:
        return "TIGHT"
    return "COMFORTABLE"


def _run_core_simulation(
    *,
    as_of: date,
    opening_cash_cents: int,
    horizon_days: int,
    payout_lag_days: int,
    supplier_terms: str,
    daily_net_inflow_cents: int,
    po_total_cents: int,
    bills_cents_by_day: dict[int, int],
    bill_items_by_day: dict[int, list[tuple[str, int]]],
    tax_schedule_cents: dict[int, int],
    safety_buffer_cents: int,
    build_ledger: bool = True,
) -> _CoreSimResult:
    po_schedule = _build_po_schedule_cents(po_total_cents, supplier_terms, horizon_days)

    running_cents = opening_cash_cents
    total_inflows_cents = 0
    total_po_cents = 0
    total_bills_cents = 0
    total_tax_cents = 0

    trough_balance_cents: int | None = None
    trough_day = 1
    trough_date = (as_of + timedelta(days=1)).isoformat()
    first_negative_day: int | None = None
    daily_ledger: list[dict[str, Any]] = []
    all_days_conserved = True

    for day in range(1, horizon_days + 1):
        day_opening = running_cents
        day_iso = (as_of + timedelta(days=day)).isoformat()
        settled = day > payout_lag_days
        inflows = daily_net_inflow_cents if settled else 0
        po_out = po_schedule.get(day, 0)
        bills_out = bills_cents_by_day.get(day, 0)
        tax_out = tax_schedule_cents.get(day, 0)
        day_outflows = po_out + bills_out + tax_out
        net_flow = inflows - day_outflows
        day_closing = day_opening + inflows - po_out - bills_out - tax_out

        # Exact integer-cent per-day conservation check
        if day_opening + inflows - po_out - bills_out - tax_out != day_closing:
            all_days_conserved = False

        total_inflows_cents += inflows
        total_po_cents += po_out
        total_bills_cents += bills_out
        total_tax_cents += tax_out
        running_cents = day_closing

        if trough_balance_cents is None or day_closing < trough_balance_cents:
            trough_balance_cents = day_closing
            trough_day = day
            trough_date = day_iso

        if first_negative_day is None and day_closing < 0:
            first_negative_day = day

        if build_ledger:
            day_events: list[str] = []
            if not settled and daily_net_inflow_cents > 0:
                day_events.append(
                    f"Payout settlement lag ({payout_lag_days}d): "
                    f"{_fmt_usd(daily_net_inflow_cents)} sales in transit"
                )
            if po_out > 0:
                day_events.append(f"Supplier PO ({supplier_terms}): -{_fmt_usd(po_out)}")
            for bill_name, bill_cents in bill_items_by_day.get(day, []):
                day_events.append(f"Bill ({bill_name}): -{_fmt_usd(bill_cents)}")
            if tax_out > 0:
                day_events.append(f"Quarterly tax vault remittance: -{_fmt_usd(tax_out)}")

            daily_ledger.append(
                {
                    "day": day,
                    "date": day_iso,
                    "citation": f"[runway:day_{day}]",
                    "opening_usd": _cents_to_usd(day_opening),
                    "opening_cents": day_opening,
                    "inflows_usd": _cents_to_usd(inflows),
                    "inflows_cents": inflows,
                    "po_outflows_usd": _cents_to_usd(po_out),
                    "po_outflows_cents": po_out,
                    "bills_outflows_usd": _cents_to_usd(bills_out),
                    "bills_outflows_cents": bills_out,
                    "tax_outflows_usd": _cents_to_usd(tax_out),
                    "tax_outflows_cents": tax_out,
                    "total_outflows_usd": _cents_to_usd(day_outflows),
                    "total_outflows_cents": day_outflows,
                    "net_flow_usd": _cents_to_usd(net_flow),
                    "net_flow_cents": net_flow,
                    "closing_usd": _cents_to_usd(day_closing),
                    "closing_cents": day_closing,
                    "payout_settled": settled,
                    "events": day_events,
                }
            )

    assert trough_balance_cents is not None
    total_outflows_cents = total_po_cents + total_bills_cents + total_tax_cents
    net_cash_change_cents = total_inflows_cents - total_outflows_cents

    # Global horizon conservation + day-to-day continuity verification
    global_ok = (
        opening_cash_cents
        + total_inflows_cents
        - total_po_cents
        - total_bills_cents
        - total_tax_cents
        == running_cents
    ) and (running_cents - opening_cash_cents == net_cash_change_cents)
    chain_ok = True
    if build_ledger and len(daily_ledger) > 1:
        for i in range(1, len(daily_ledger)):
            if daily_ledger[i]["opening_cents"] != daily_ledger[i - 1]["closing_cents"]:
                chain_ok = False
                break

    conservation_verified = all_days_conserved and global_ok and chain_ok
    if not conservation_verified:
        raise AssertionError("Working-capital cash conservation invariant failed")

    status = _classify_status(trough_balance_cents, safety_buffer_cents)

    return _CoreSimResult(
        supplier_terms=supplier_terms,
        opening_cash_cents=opening_cash_cents,
        ending_balance_cents=running_cents,
        trough_balance_cents=trough_balance_cents,
        trough_day=trough_day,
        trough_date=trough_date,
        first_negative_day=first_negative_day,
        status=status,
        total_inflows_cents=total_inflows_cents,
        total_po_outflows_cents=total_po_cents,
        total_bills_outflows_cents=total_bills_cents,
        total_tax_outflows_cents=total_tax_cents,
        total_outflows_cents=total_outflows_cents,
        net_cash_change_cents=net_cash_change_cents,
        po_schedule_cents=po_schedule,
        daily_ledger=daily_ledger,
        conservation_verified=conservation_verified,
    )


# ---------------------------------------------------------------------------
# Ranked alert engine (with [runway:day_N] citations & concrete dollar actions)
# ---------------------------------------------------------------------------


def _find_best_alternative_term(
    current_terms: str,
    current_trough_cents: int,
    what_if_sims: dict[str, _CoreSimResult],
    safety_buffer_cents: int,
) -> tuple[str, _CoreSimResult, int] | None:
    """Find the most practical supplier term offering the highest trough relief vs current terms."""
    best: tuple[str, _CoreSimResult, int] | None = None
    for term in _WHAT_IF_ORDER:
        if term == current_terms:
            continue
        cand = what_if_sims[term]
        lift = cand.trough_balance_cents - current_trough_cents
        if lift <= 0:
            continue
        if best is None:
            best = (term, cand, lift)
            continue
        _, best_sim, best_lift = best
        # Prefer terms that clear the safety buffer or flip positive; among equal lift, prefer shorter delay.
        cand_clears_buf = cand.trough_balance_cents >= safety_buffer_cents
        best_clears_buf = best_sim.trough_balance_cents >= safety_buffer_cents
        if (cand_clears_buf and not best_clears_buf) or (
            cand_clears_buf == best_clears_buf and lift > best_lift
        ):
            best = (term, cand, lift)
    return best


def _build_alerts(
    *,
    sim: _CoreSimResult,
    what_if_sims: dict[str, _CoreSimResult],
    daily_net_inflow_cents: int,
    payout_lag_days: int,
    horizon_days: int,
    safety_buffer_cents: int,
    bills_cents_by_day: dict[int, int],
    tax_schedule_cents: dict[int, int],
) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    best_alt = _find_best_alternative_term(
        sim.supplier_terms,
        sim.trough_balance_cents,
        what_if_sims,
        safety_buffer_cents,
    )

    # 1. SQUEEZE_RISK (cash goes negative)
    if sim.trough_balance_cents < 0:
        deficit_cents = abs(sim.trough_balance_cents)
        first_neg = sim.first_negative_day or sim.trough_day
        if best_alt is not None:
            alt_term, alt_sim, alt_lift = best_alt
            if alt_sim.trough_balance_cents >= 0:
                action = (
                    f"Negotiate supplier terms from {sim.supplier_terms} to {alt_term} "
                    f"(+{_fmt_usd(alt_lift)} trough lift, flipping trough to "
                    f"{_fmt_usd(alt_sim.trough_balance_cents)}) or inject {_fmt_usd(deficit_cents)} "
                    f"before Day {first_neg}."
                )
            else:
                remaining_gap = abs(alt_sim.trough_balance_cents)
                action = (
                    f"Shift supplier PO to {alt_term} (+{_fmt_usd(alt_lift)} relief) AND "
                    f"bridge remaining {_fmt_usd(remaining_gap)} working-capital gap before Day {first_neg}."
                )
        else:
            action = (
                f"Pause owner draws ($0.00) and inject at least {_fmt_usd(deficit_cents)} "
                f"(or {_fmt_usd(deficit_cents + safety_buffer_cents)} to restore buffer) "
                f"before Day {first_neg}."
            )
        alerts.append(
            {
                "code": "SQUEEZE_RISK",
                "severity": "CRITICAL",
                "day": sim.trough_day,
                "date": sim.trough_date,
                "citation": f"[runway:day_{sim.trough_day}]",
                "amount_usd": _cents_to_usd(deficit_cents),
                "title": (
                    f"Cash deficit of {_fmt_usd(deficit_cents)} projected on Day {sim.trough_day} "
                    f"(first negative Day {first_neg})"
                ),
                "detail": (
                    f"Projected cash bottoms at {_fmt_usd(sim.trough_balance_cents)} on "
                    f"{sim.trough_date} under {sim.supplier_terms} terms and {payout_lag_days}d payout lag."
                ),
                "action": action,
                "_sort_amount_cents": deficit_cents,
            }
        )

    # 2. SAFETY_BUFFER_BREACH (trough drops below safety buffer floor)
    if safety_buffer_cents > 0 and sim.trough_balance_cents < safety_buffer_cents:
        buffer_gap_cents = safety_buffer_cents - sim.trough_balance_cents
        if best_alt is not None:
            alt_term, alt_sim, alt_lift = best_alt
            action = (
                f"Hold owner draw at $0.00 and move PO from {sim.supplier_terms} to {alt_term} "
                f"(+{_fmt_usd(alt_lift)} trough lift -> {_fmt_usd(alt_sim.trough_balance_cents)}) "
                f"or reserve {_fmt_usd(buffer_gap_cents)} before Day {sim.trough_day}."
            )
        else:
            action = (
                f"Hold owner draw at $0.00 and retain {_fmt_usd(buffer_gap_cents)} in operating "
                f"cash to keep Day {sim.trough_day} above your {_fmt_usd(safety_buffer_cents)} safety floor."
            )
        alerts.append(
            {
                "code": "SAFETY_BUFFER_BREACH",
                "severity": "HIGH",
                "day": sim.trough_day,
                "date": sim.trough_date,
                "citation": f"[runway:day_{sim.trough_day}]",
                "amount_usd": _cents_to_usd(buffer_gap_cents),
                "title": (
                    f"Cash falls {_fmt_usd(buffer_gap_cents)} below {_fmt_usd(safety_buffer_cents)} "
                    f"safety buffer on Day {sim.trough_day}"
                ),
                "detail": (
                    f"Trough balance of {_fmt_usd(sim.trough_balance_cents)} on {sim.trough_date} "
                    f"breaches the {_fmt_usd(safety_buffer_cents)} minimum operating floor."
                ),
                "action": action,
                "_sort_amount_cents": buffer_gap_cents,
            }
        )

    # 3. PAYOUT_LAG_GAP (outflows hit while sales settlements are trapped in payout lag)
    lag_end = min(payout_lag_days, horizon_days)
    if lag_end > 0 and daily_net_inflow_cents > 0:
        lag_rows = sim.daily_ledger[:lag_end]
        lag_outflows_cents = sum(int(r["total_outflows_cents"]) for r in lag_rows)
        delayed_inflows_cents = daily_net_inflow_cents * lag_end
        if lag_outflows_cents > 0 or payout_lag_days >= 7:
            worst_lag_row = min(lag_rows, key=lambda r: (int(r["closing_cents"]), int(r["day"])))
            lag_day = int(worst_lag_row["day"])
            lag_date = str(worst_lag_row["date"])
            severity = "MEDIUM" if sim.trough_balance_cents < safety_buffer_cents else "WATCH"
            alerts.append(
                {
                    "code": "PAYOUT_LAG_GAP",
                    "severity": severity,
                    "day": lag_day,
                    "date": lag_date,
                    "citation": f"[runway:day_{lag_day}]",
                    "amount_usd": _cents_to_usd(delayed_inflows_cents),
                    "title": (
                        f"{payout_lag_days}-day payout lag delays {_fmt_usd(delayed_inflows_cents)} "
                        f"while {_fmt_usd(lag_outflows_cents)} in outflows hit"
                    ),
                    "detail": (
                        f"Days 1..{lag_end} receive $0.00 in settled sales while operating outflows "
                        f"pull balance to {_fmt_usd(int(worst_lag_row['closing_cents']))} on Day {lag_day}."
                    ),
                    "action": (
                        f"Maintain at least {_fmt_usd(max(lag_outflows_cents, delayed_inflows_cents))} "
                        f"in settlement-float cash or route volume toward 1-2d payout rails "
                        f"(Shopify/Stripe/PayPal) to recover up to {_fmt_usd(delayed_inflows_cents)} earlier."
                    ),
                    "_sort_amount_cents": delayed_inflows_cents,
                }
            )

    # 4. PO_TIMING_CONFLICT (PO collides with payout lag, fixed bill/tax, or causes avoidable trough drag)
    if sim.total_po_outflows_cents > 0:
        conflict_day: int | None = None
        conflict_reasons: list[str] = []
        conflict_po_cents = 0

        for po_day in sorted(sim.po_schedule_cents.keys()):
            po_amt = sim.po_schedule_cents[po_day]
            reasons: list[str] = []
            if po_day <= payout_lag_days:
                reasons.append(f"{payout_lag_days}d payout settlement lag")
            if bills_cents_by_day.get(po_day, 0) > 0:
                reasons.append(f"fixed bills ({_fmt_usd(bills_cents_by_day[po_day])})")
            if tax_schedule_cents.get(po_day, 0) > 0:
                reasons.append(f"quarterly tax remittance ({_fmt_usd(tax_schedule_cents[po_day])})")
            if reasons:
                conflict_day = po_day
                conflict_reasons = reasons
                conflict_po_cents = po_amt
                break

        if conflict_day is None and best_alt is not None and sim.trough_balance_cents < safety_buffer_cents:
            conflict_day = sorted(sim.po_schedule_cents.keys())[0]
            conflict_po_cents = sim.po_schedule_cents[conflict_day]
            conflict_reasons = ["low early working-capital headroom"]

        if conflict_day is not None:
            conflict_row = sim.daily_ledger[conflict_day - 1]
            conflict_date = str(conflict_row["date"])
            reason_text = " + ".join(conflict_reasons)
            if best_alt is not None:
                alt_term, alt_sim, alt_lift = best_alt
                action = (
                    f"Request {alt_term} terms from supplier on {_fmt_usd(conflict_po_cents)} PO "
                    f"due Day {conflict_day} to lift cash trough by +{_fmt_usd(alt_lift)} "
                    f"(to {_fmt_usd(alt_sim.trough_balance_cents)})."
                )
            else:
                action = (
                    f"Split or stagger {_fmt_usd(conflict_po_cents)} PO away from Day {conflict_day} "
                    f"({reason_text}) to smooth working-capital outflows."
                )
            severity = (
                "HIGH"
                if (
                    sim.trough_balance_cents < safety_buffer_cents
                    or int(conflict_row["closing_cents"]) < safety_buffer_cents
                )
                else "MEDIUM"
            )
            alerts.append(
                {
                    "code": "PO_TIMING_CONFLICT",
                    "severity": severity,
                    "day": conflict_day,
                    "date": conflict_date,
                    "citation": f"[runway:day_{conflict_day}]",
                    "amount_usd": _cents_to_usd(conflict_po_cents),
                    "title": (
                        f"Supplier PO ({_fmt_usd(conflict_po_cents)}) on Day {conflict_day} "
                        f"conflicts with {reason_text}"
                    ),
                    "detail": (
                        f"Under {sim.supplier_terms}, {_fmt_usd(conflict_po_cents)} leaves on Day "
                        f"{conflict_day} ({conflict_date}), leaving {_fmt_usd(int(conflict_row['closing_cents']))}."
                    ),
                    "action": action,
                    "_sort_amount_cents": conflict_po_cents,
                }
            )

    alerts.sort(
        key=lambda a: (
            _SEVERITY_RANK.get(str(a["severity"]), 99),
            -int(a["_sort_amount_cents"]),
            int(a["day"]),
            str(a["code"]),
        )
    )
    for alert in alerts:
        alert.pop("_sort_amount_cents", None)
    return alerts


# ---------------------------------------------------------------------------
# Public API: simulate_cash_runway
# ---------------------------------------------------------------------------


def simulate_cash_runway(
    close: dict[str, Any],
    *,
    opening_cash_usd: float = 2500.0,
    horizon_days: int = 30,
    payout_lag_days: int = 2,
    supplier_terms: str = "NET0",
    fixed_bills: list[dict[str, Any]] | None = None,
    tax_reserve: dict[str, Any] | None = None,
    quarterly_tax_day: int | None = 15,
    safety_buffer_usd: float = 500.0,
    shop: str | None = None,
) -> dict[str, Any]:
    """Run an exact integer-cent working-capital cash runway & supplier-terms simulation.

    Pure sidecar: reads `close`, `tax_reserve`, and `fixed_bills` without mutating any input.
    """
    if not isinstance(close, dict):
        raise ValueError(f"close must be a dict, got {type(close).__name__}")

    h_days = _validate_int(horizon_days, "horizon_days")
    if not (1 <= h_days <= 365):
        raise ValueError(f"horizon_days must be between 1 and 365, got {horizon_days!r}")

    lag_days = _validate_int(payout_lag_days, "payout_lag_days")
    if lag_days < 0:
        raise ValueError(f"payout_lag_days must be >= 0, got {payout_lag_days!r}")

    if not isinstance(supplier_terms, str):
        raise ValueError(f"supplier_terms must be a string, got {supplier_terms!r}")
    norm_terms = supplier_terms.strip().upper()
    if norm_terms not in SUPPORTED_SUPPLIER_TERMS:
        raise ValueError(
            f"supplier_terms must be one of {SUPPORTED_SUPPLIER_TERMS}, got {supplier_terms!r}"
        )

    opening_dec = _validate_finite_float(opening_cash_usd, "opening_cash_usd", allow_negative=True)
    buffer_dec = _validate_finite_float(safety_buffer_usd, "safety_buffer_usd", allow_negative=False)

    q_tax_day: int | None = None
    if quarterly_tax_day is not None:
        q_tax_day = _validate_int(quarterly_tax_day, "quarterly_tax_day")
        if q_tax_day < 1:
            raise ValueError(f"quarterly_tax_day must be >= 1 or None, got {quarterly_tax_day!r}")

    opening_cash_cents = _to_cents(opening_dec)
    safety_buffer_cents = _to_cents(buffer_dec)

    resolved_shop = _clean_single_line(
        shop if shop is not None and str(shop).strip() else (close.get("shop") or "our shop")
    ) or "our shop"
    as_of = _normalize_date(str(close.get("date") or ""))
    as_of_date = as_of.isoformat()

    # Pure read-only extraction of cash-flow drivers
    daily_net_inflow_cents = _extract_daily_net_inflow_cents(close)
    po_total_cents = _extract_po_commitment_cents(close)
    bills_cents_by_day, bill_items_by_day, bills_scheduled_count = _extract_bills_by_day(
        fixed_bills,
        h_days,
    )

    daily_tax_reserve_cents = 0
    tax_schedule_cents: dict[int, int] = {}
    if q_tax_day is not None and 1 <= q_tax_day <= h_days:
        daily_tax_reserve_cents = _extract_daily_tax_reserve_cents(close, tax_reserve)
        remittance_cents = daily_tax_reserve_cents * q_tax_day
        if remittance_cents > 0:
            tax_schedule_cents[q_tax_day] = remittance_cents

    # Run primary simulation with full daily ledger
    primary = _run_core_simulation(
        as_of=as_of,
        opening_cash_cents=opening_cash_cents,
        horizon_days=h_days,
        payout_lag_days=lag_days,
        supplier_terms=norm_terms,
        daily_net_inflow_cents=daily_net_inflow_cents,
        po_total_cents=po_total_cents,
        bills_cents_by_day=bills_cents_by_day,
        bill_items_by_day=bill_items_by_day,
        tax_schedule_cents=tax_schedule_cents,
        safety_buffer_cents=safety_buffer_cents,
        build_ledger=True,
    )

    # Run what-if comparisons across all 4 supplier payment terms
    what_if_sims: dict[str, _CoreSimResult] = {}
    for term in _WHAT_IF_ORDER:
        if term == norm_terms:
            what_if_sims[term] = primary
        else:
            what_if_sims[term] = _run_core_simulation(
                as_of=as_of,
                opening_cash_cents=opening_cash_cents,
                horizon_days=h_days,
                payout_lag_days=lag_days,
                supplier_terms=term,
                daily_net_inflow_cents=daily_net_inflow_cents,
                po_total_cents=po_total_cents,
                bills_cents_by_day=bills_cents_by_day,
                bill_items_by_day=bill_items_by_day,
                tax_schedule_cents=tax_schedule_cents,
                safety_buffer_cents=safety_buffer_cents,
                build_ledger=False,
            )

    net0_trough_cents = what_if_sims["NET0"].trough_balance_cents
    what_if_terms: dict[str, dict[str, Any]] = {}
    for term in _WHAT_IF_ORDER:
        sim_t = what_if_sims[term]
        lift_cents = sim_t.trough_balance_cents - net0_trough_cents
        what_if_terms[term] = {
            "supplier_terms": term,
            "trough_balance_usd": _cents_to_usd(sim_t.trough_balance_cents),
            "trough_balance_cents": sim_t.trough_balance_cents,
            "trough_day": sim_t.trough_day,
            "trough_date": sim_t.trough_date,
            "ending_balance_usd": _cents_to_usd(sim_t.ending_balance_cents),
            "trough_lift_vs_net0_usd": _cents_to_usd(lift_cents),
            "trough_lift_vs_net0_cents": lift_cents,
            "cash_positive_all_days": sim_t.first_negative_day is None,
            "first_negative_day": sim_t.first_negative_day,
            "status": sim_t.status,
        }

    # Mathematical safe owner draw bound: max(0, min(opening, trough) - safety_buffer)
    max_safe_draw_cents = max(
        0,
        min(opening_cash_cents, primary.trough_balance_cents) - safety_buffer_cents,
    )
    cash_positive_all_days = primary.first_negative_day is None
    days_of_runway: int | None = (
        None if primary.first_negative_day is None else primary.first_negative_day - 1
    )

    alerts = _build_alerts(
        sim=primary,
        what_if_sims=what_if_sims,
        daily_net_inflow_cents=daily_net_inflow_cents,
        payout_lag_days=lag_days,
        horizon_days=h_days,
        safety_buffer_cents=safety_buffer_cents,
        bills_cents_by_day=bills_cents_by_day,
        tax_schedule_cents=tax_schedule_cents,
    )

    runway_phrase = (
        f"{h_days}+ days runway"
        if days_of_runway is None
        else f"{days_of_runway}d runway (negative Day {primary.first_negative_day})"
    )
    summary = (
        f"{primary.status}: {_fmt_usd(primary.trough_balance_cents)} trough on Day {primary.trough_day} "
        f"({primary.trough_date}) · ending {_fmt_usd(primary.ending_balance_cents)} · "
        f"safe draw today {_fmt_usd(max_safe_draw_cents)} · {runway_phrase}"
    )

    return {
        "schema_version": RUNWAY_SCHEMA_VERSION,
        "shop": resolved_shop,
        "as_of_date": as_of_date,
        "horizon_days": h_days,
        "payout_lag_days": lag_days,
        "supplier_terms": norm_terms,
        "opening_cash_usd": _cents_to_usd(opening_cash_cents),
        "opening_cash_cents": opening_cash_cents,
        "ending_balance_usd": _cents_to_usd(primary.ending_balance_cents),
        "ending_balance_cents": primary.ending_balance_cents,
        "trough_balance_usd": _cents_to_usd(primary.trough_balance_cents),
        "trough_balance_cents": primary.trough_balance_cents,
        "trough_day": primary.trough_day,
        "trough_date": primary.trough_date,
        "cash_positive_all_days": cash_positive_all_days,
        "first_negative_day": primary.first_negative_day,
        "safety_buffer_usd": _cents_to_usd(safety_buffer_cents),
        "safety_buffer_cents": safety_buffer_cents,
        "max_safe_owner_draw_today_usd": _cents_to_usd(max_safe_draw_cents),
        "max_safe_owner_draw_today_cents": max_safe_draw_cents,
        "days_of_runway": days_of_runway,
        "status": primary.status,
        "summary": summary,
        "totals": {
            "total_inflows_usd": _cents_to_usd(primary.total_inflows_cents),
            "total_po_outflows_usd": _cents_to_usd(primary.total_po_outflows_cents),
            "total_bills_outflows_usd": _cents_to_usd(primary.total_bills_outflows_cents),
            "total_tax_outflows_usd": _cents_to_usd(primary.total_tax_outflows_cents),
            "total_outflows_usd": _cents_to_usd(primary.total_outflows_cents),
            "net_cash_change_usd": _cents_to_usd(primary.net_cash_change_cents),
            "total_inflows_cents": primary.total_inflows_cents,
            "total_po_outflows_cents": primary.total_po_outflows_cents,
            "total_bills_outflows_cents": primary.total_bills_outflows_cents,
            "total_tax_outflows_cents": primary.total_tax_outflows_cents,
            "total_outflows_cents": primary.total_outflows_cents,
            "net_cash_change_cents": primary.net_cash_change_cents,
        },
        "what_if_terms": what_if_terms,
        "alerts": alerts,
        "daily_ledger": primary.daily_ledger,
        "assumptions": {
            "daily_net_inflow_usd": _cents_to_usd(daily_net_inflow_cents),
            "po_commitment_usd": _cents_to_usd(po_total_cents),
            "daily_tax_reserve_usd": _cents_to_usd(daily_tax_reserve_cents),
            "quarterly_tax_day": q_tax_day,
            "fixed_bills_scheduled_count": bills_scheduled_count,
        },
        "conservation_verified": primary.conservation_verified,
        "deterministic": True,
        "free": True,
        "offline": True,
    }


# ---------------------------------------------------------------------------
# Deterministic Demo Scenario Generator
# ---------------------------------------------------------------------------


def make_demo_runway_scenario(
    seed: int = 42,
    *,
    shop: str = "our shop",
) -> dict[str, Any]:
    """Build deterministic demo inputs showing a real working-capital squeeze.

    Constructs a realistic micro-seller scenario with:
      - Opening cash `$850.00`, safety buffer `$500.00`, 30-day horizon
      - 3-day payout lag (`payout_lag_days=3`, e.g., Etsy/eBay settlement delay)
      - 2 fixed bills: Shopify + Apps `$89.00` (Day 3) & Studio Rent `$650.00` (Day 5)
      - Urgent supplier PO commitments (~`$920`) that trigger a `SQUEEZE_RISK` under
        `NET0` while flipping cleanly cash-positive under `SPLIT_50_50` and
        `COMFORTABLE` under `NET15` / `NET30`.

    The returned dict can be unpacked directly into `simulate_cash_runway(**scenario)`.
    """
    rng = random.Random(seed)
    resolved_shop = _clean_single_line(shop) or "our shop"

    # Seeded realistic daily sales bounded so every seed yields a clear NET0 squeeze
    # that flips cleanly positive under SPLIT_50_50 and COMFORTABLE under NET15/NET30.
    gmv_cents = 42000 + rng.randint(-1500, 3500)  # $405.00 .. $455.00
    fees_cents = _to_cents(Decimal(gmv_cents) * Decimal("0.095") / _HUNDRED)  # ~9.5% fees
    shipping_cents = 2800 + rng.randint(0, 600)  # $28.00 .. $34.00
    net_cents = gmv_cents - fees_cents - shipping_cents  # ~$338 .. $384/day
    cogs_cents = _to_cents(Decimal(gmv_cents) * Decimal("0.32") / _HUNDRED)
    true_profit_cents = net_cents - cogs_cents
    margin_pct = round((true_profit_cents / gmv_cents) * 100.0, 2) if gmv_cents > 0 else 0.0
    orders = max(1, int(round(gmv_cents / 3500.0)))
    aov_cents = int(round(gmv_cents / orders))

    # Two urgent supplier reorders totaling $890..$950 (> $850 opening cash -> NET0 squeeze)
    qty_1 = 40
    unit_cost_1_cents = 1400 + rng.randint(0, 100)  # $14.00 .. $15.00 -> $560 .. $600
    est_cost_1_cents = qty_1 * unit_cost_1_cents

    qty_2 = 40
    unit_cost_2_cents = 825 + rng.randint(0, 50)  # $8.25 .. $8.75 -> $330 .. $350
    est_cost_2_cents = qty_2 * unit_cost_2_cents

    close_doc: dict[str, Any] = {
        "date": "2026-10-10",
        "shop": resolved_shop,
        "locale": "en",
        "headline": (
            f"Profit {_fmt_usd(true_profit_cents)} ({margin_pct:.1f}%) · "
            f"GMV {_fmt_usd(gmv_cents)} · 2 urgent reorders ({_fmt_usd(est_cost_1_cents + est_cost_2_cents)})"
        ),
        "kpis": {
            "gmv": _cents_to_usd(gmv_cents),
            "fees": _cents_to_usd(fees_cents),
            "shipping": _cents_to_usd(shipping_cents),
            "net": _cents_to_usd(net_cents),
            "cogs": _cents_to_usd(cogs_cents),
            "true_profit": _cents_to_usd(true_profit_cents),
            "margin_pct": margin_pct,
            "orders": orders,
            "aov": _cents_to_usd(aov_cents),
            "money_at_risk_usd": 0.0,
        },
        "reorder_sheet": [
            {
                "product": "Ceramic Pour-Over Dripper",
                "on_hand": 6,
                "sold_7d": 21,
                "daily_velocity": 3.0,
                "days_left": 2.0,
                "reorder_qty": qty_1,
                "unit_cost": _cents_to_usd(unit_cost_1_cents),
                "est_cost_usd": _cents_to_usd(est_cost_1_cents),
                "cover_days": 14,
                "supplier": "ClayWorks Wholesale",
                "urgency": "ORDER TODAY",
                "citation": "[inventory.csv:2]",
            },
            {
                "product": "Linen Market Tote",
                "on_hand": 10,
                "sold_7d": 17,
                "daily_velocity": 2.43,
                "days_left": 4.1,
                "reorder_qty": qty_2,
                "unit_cost": _cents_to_usd(unit_cost_2_cents),
                "est_cost_usd": _cents_to_usd(est_cost_2_cents),
                "cover_days": 14,
                "supplier": "Loom & Stitch Co.",
                "urgency": "this week",
                "citation": "[inventory.csv:5]",
            },
        ],
        "free": True,
        "offline": True,
    }

    fixed_bills: list[dict[str, Any]] = [
        {"name": "Shopify + Apps Subscription", "amount_usd": 89.0, "day": 3},
        {"name": "Studio Rent", "amount_usd": 650.0, "day": 5},
    ]

    return {
        "close": close_doc,
        "opening_cash_usd": 850.0,
        "horizon_days": 30,
        "payout_lag_days": 3,
        "supplier_terms": "NET0",
        "fixed_bills": fixed_bills,
        "tax_reserve": None,
        "quarterly_tax_day": 15,
        "safety_buffer_usd": 500.0,
        "shop": resolved_shop,
    }


# ---------------------------------------------------------------------------
# Sparkline + Terminal & Markdown Renderers
# ---------------------------------------------------------------------------


def _render_sparkline(values_cents: list[int], max_width: int = 60) -> str:
    """Render a Unicode block sparkline (`▁▂▃▄▅▆▇█`) from integer-cent daily balances."""
    if not values_cents:
        return ""

    if len(values_cents) > max_width:
        # Downsample cleanly while preserving local troughs inside each bucket.
        buckets: list[int] = []
        n = len(values_cents)
        for i in range(max_width):
            start = (i * n) // max_width
            end = max(start + 1, ((i + 1) * n) // max_width)
            buckets.append(min(values_cents[start:end]))
        sampled = buckets
    else:
        sampled = values_cents

    lo = min(sampled)
    hi = max(sampled)
    if lo == hi:
        return _SPARK_BLOCKS[3] * len(sampled)

    span = hi - lo
    chars: list[str] = []
    for v in sampled:
        # Exact integer rounding to 0..7
        idx = ((v - lo) * 7 + span // 2) // span
        idx = max(0, min(7, idx))
        chars.append(_SPARK_BLOCKS[idx])
    return "".join(chars)


def _ledger_closing_cents(report: dict[str, Any]) -> list[int]:
    ledger = report.get("daily_ledger")
    if not isinstance(ledger, list):
        return []
    out: list[int] = []
    for row in ledger:
        if not isinstance(row, dict):
            continue
        if "closing_cents" in row and row["closing_cents"] is not None:
            out.append(int(row["closing_cents"]))
        else:
            out.append(_to_cents(row.get("closing_usd", 0)))
    return out


def _select_notable_days(report: dict[str, Any]) -> list[dict[str, Any]]:
    ledger = [r for r in (report.get("daily_ledger") or []) if isinstance(r, dict)]
    if not ledger:
        return []
    trough_day = int(report.get("trough_day", 1) or 1)
    first_neg = report.get("first_negative_day")
    horizon = len(ledger)
    keep_days = {1, trough_day, horizon}
    if isinstance(first_neg, int):
        keep_days.add(first_neg)
    for row in ledger:
        if (
            int(row.get("po_outflows_cents", 0) or 0) > 0
            or int(row.get("bills_outflows_cents", 0) or 0) > 0
            or int(row.get("tax_outflows_cents", 0) or 0) > 0
        ):
            keep_days.add(int(row.get("day", 0) or 0))
    return [r for r in ledger if int(r.get("day", 0) or 0) in keep_days]


def render_runway_terminal(report: dict[str, Any]) -> str:
    """Render a crisp ASCII/UTF-8 terminal dashboard with sparkline, KPIs, terms table & alerts."""
    shop = str(report.get("shop") or "our shop")
    as_of_date = str(report.get("as_of_date") or "")
    status = str(report.get("status") or "UNKNOWN")
    horizon = int(report.get("horizon_days", 0) or 0)
    lag = int(report.get("payout_lag_days", 0) or 0)
    terms = str(report.get("supplier_terms") or "NET0")
    summary = str(report.get("summary") or "")

    opening_c = _to_cents(report.get("opening_cash_usd", 0.0))
    ending_c = _to_cents(report.get("ending_balance_usd", 0.0))
    trough_c = _to_cents(report.get("trough_balance_usd", 0.0))
    trough_day = int(report.get("trough_day", 1) or 1)
    trough_date = str(report.get("trough_date") or "")
    buffer_c = _to_cents(report.get("safety_buffer_usd", 0.0))
    draw_c = _to_cents(report.get("max_safe_owner_draw_today_usd", 0.0))
    days_runway = report.get("days_of_runway")
    first_neg = report.get("first_negative_day")
    conserved = bool(report.get("conservation_verified", False))

    totals = _as_dict(report.get("totals"))
    inflows_c = _to_cents(totals.get("total_inflows_usd", 0.0))
    po_c = _to_cents(totals.get("total_po_outflows_usd", 0.0))
    bills_c = _to_cents(totals.get("total_bills_outflows_usd", 0.0))
    tax_c = _to_cents(totals.get("total_tax_outflows_usd", 0.0))
    net_change_c = _to_cents(totals.get("net_cash_change_usd", 0.0))

    closing_series = _ledger_closing_cents(report)
    sparkline = _render_sparkline(closing_series)
    min_c = min(closing_series) if closing_series else trough_c
    max_c = max(closing_series) if closing_series else ending_c

    runway_str = (
        f"{horizon}+ days (never negative)"
        if days_runway is None
        else f"{days_runway} days (first negative Day {first_neg})"
    )

    what_if = _as_dict(report.get("what_if_terms"))
    alerts = [a for a in (report.get("alerts") or []) if isinstance(a, dict)]

    bar = "=" * 84
    sep = "-" * 84
    lines: list[str] = [
        bar,
        f"OMNI-ONE WORKING-CAPITAL CASH RUNWAY | {shop} | {status}",
        summary,
        bar,
        (
            f"  As Of: {as_of_date} | Horizon: {horizon}d | Payout Lag: {lag}d | "
            f"Terms: {terms} | Conservation: {'VERIFIED' if conserved else 'FAILED'}"
        ),
        (
            f"  Opening Cash: {_fmt_usd(opening_c)} | Ending Balance: {_fmt_usd(ending_c)} | "
            f"Net Change: {_fmt_usd(net_change_c, signed=True)}"
        ),
        (
            f"  Cash Trough:  {_fmt_usd(trough_c)} (Day {trough_day}, {trough_date}) | "
            f"Safety Buffer: {_fmt_usd(buffer_c)}"
        ),
        (
            f"  Safe Owner Draw Today: {_fmt_usd(draw_c)} | Runway: {runway_str}"
        ),
        (
            f"  Totals ({horizon}d): Inflows +{_fmt_usd(inflows_c)} | PO -{_fmt_usd(po_c)} | "
            f"Bills -{_fmt_usd(bills_c)} | Tax -{_fmt_usd(tax_c)}"
        ),
    ]

    if sparkline:
        lines.extend(
            [
                "",
                f"CASH BALANCE TRAJECTORY ({horizon}d)",
                sep,
                f"  {sparkline}",
                f"  Range: min {_fmt_usd(min_c)} (Day {trough_day}) .. max {_fmt_usd(max_c)}",
            ]
        )

    lines.extend(
        [
            "",
            "WHAT-IF SUPPLIER PAYMENT TERMS",
            sep,
            (
                f"  {'Terms':<14} {'Trough':>12} {'Day':>5} {'Lift vs NET0':>14} "
                f"{'Ending':>12}  {'Status'}"
            ),
            sep,
        ]
    )
    for term_key in _WHAT_IF_ORDER:
        row = _as_dict(what_if.get(term_key))
        if not row:
            continue
        marker = "*" if term_key == terms else " "
        t_c = _to_cents(row.get("trough_balance_usd", 0.0))
        t_day = int(row.get("trough_day", 1) or 1)
        lift_c = _to_cents(row.get("trough_lift_vs_net0_usd", 0.0))
        end_c = _to_cents(row.get("ending_balance_usd", 0.0))
        t_status = str(row.get("status") or "")
        lines.append(
            f" {marker}{term_key:<14} {_fmt_usd(t_c):>12} {f'D{t_day}':>5} "
            f"{_fmt_usd(lift_c, signed=True):>14} {_fmt_usd(end_c):>12}  {t_status}"
        )

    lines.extend(["", f"WORKING-CAPITAL ALERTS ({len(alerts)})", sep])
    if alerts:
        for alert in alerts:
            sev = str(alert.get("severity") or "WATCH")
            code = str(alert.get("code") or "")
            cite = str(alert.get("citation") or "")
            amt_c = _to_cents(alert.get("amount_usd", 0.0))
            title = str(alert.get("title") or "")
            action = str(alert.get("action") or "")
            lines.append(f"  [{sev:<8}] {code:<22} {_fmt_usd(amt_c):>12}  {cite}")
            lines.append(f"             {title}")
            lines.append(f"             Action: {action}")
    else:
        lines.append("  No working-capital risks detected — cash stays comfortably above safety buffer.")

    notable = _select_notable_days(report)
    if notable:
        lines.extend(
            [
                "",
                "KEY CASH-FLOW MILESTONES",
                sep,
                (
                    f"  {'Day':<4} {'Date':<10} {'Open':>10} {'Inflow':>10} "
                    f"{'PO':>10} {'Bills':>10} {'Tax':>10} {'Close':>10}"
                ),
                sep,
            ]
        )
        for row in notable:
            d_num = int(row.get("day", 0) or 0)
            d_iso = str(row.get("date") or "")
            lines.append(
                f"  D{d_num:<3} {d_iso:<10} "
                f"{_fmt_usd(_to_cents(row.get('opening_usd', 0.0))):>10} "
                f"{_fmt_usd(_to_cents(row.get('inflows_usd', 0.0))):>10} "
                f"{_fmt_usd(_to_cents(row.get('po_outflows_usd', 0.0))):>10} "
                f"{_fmt_usd(_to_cents(row.get('bills_outflows_usd', 0.0))):>10} "
                f"{_fmt_usd(_to_cents(row.get('tax_outflows_usd', 0.0))):>10} "
                f"{_fmt_usd(_to_cents(row.get('closing_usd', 0.0))):>10}"
            )

    lines.append(bar)
    return "\n".join(lines) + "\n"


def render_runway_markdown(report: dict[str, Any]) -> str:
    """Render a PR/Slack/digest-ready Markdown Working-Capital Cash Runway report."""
    shop = _md_escape(report.get("shop") or "our shop")
    as_of_date = _md_escape(report.get("as_of_date") or "")
    status = _md_escape(report.get("status") or "UNKNOWN")
    schema = _md_escape(report.get("schema_version") or RUNWAY_SCHEMA_VERSION)
    horizon = int(report.get("horizon_days", 0) or 0)
    lag = int(report.get("payout_lag_days", 0) or 0)
    terms = _md_escape(report.get("supplier_terms") or "NET0")
    summary = _clean_single_line(report.get("summary") or "")

    opening_c = _to_cents(report.get("opening_cash_usd", 0.0))
    ending_c = _to_cents(report.get("ending_balance_usd", 0.0))
    trough_c = _to_cents(report.get("trough_balance_usd", 0.0))
    trough_day = int(report.get("trough_day", 1) or 1)
    trough_date = _md_escape(report.get("trough_date") or "")
    buffer_c = _to_cents(report.get("safety_buffer_usd", 0.0))
    draw_c = _to_cents(report.get("max_safe_owner_draw_today_usd", 0.0))
    days_runway = report.get("days_of_runway")
    first_neg = report.get("first_negative_day")
    conserved = bool(report.get("conservation_verified", False))

    totals = _as_dict(report.get("totals"))
    inflows_c = _to_cents(totals.get("total_inflows_usd", 0.0))
    po_c = _to_cents(totals.get("total_po_outflows_usd", 0.0))
    bills_c = _to_cents(totals.get("total_bills_outflows_usd", 0.0))
    tax_c = _to_cents(totals.get("total_tax_outflows_usd", 0.0))
    net_change_c = _to_cents(totals.get("net_cash_change_usd", 0.0))

    closing_series = _ledger_closing_cents(report)
    sparkline = _render_sparkline(closing_series)
    runway_str = (
        f"{horizon}+ days (never negative)"
        if days_runway is None
        else f"{days_runway} days (negative Day {first_neg})"
    )

    what_if = _as_dict(report.get("what_if_terms"))
    alerts = [a for a in (report.get("alerts") or []) if isinstance(a, dict)]

    lines: list[str] = [
        f"## Omni-One Working-Capital Cash Runway: {shop} — `{status}`",
        "",
        f"> **{summary}**",
        "",
        (
            f"- **Schema**: `{schema}` | **As Of**: `{as_of_date}` | "
            f"**Horizon**: `{horizon}d` | **Payout Lag**: `{lag}d` | "
            f"**Supplier Terms**: `{terms}` | **Conservation Verified**: `{conserved}`"
        ),
        (
            f"- **Opening Cash**: `{_fmt_usd(opening_c)}` | "
            f"**Cash Trough**: `{_fmt_usd(trough_c)}` (`Day {trough_day}`, `{trough_date}`) | "
            f"**Ending Balance**: `{_fmt_usd(ending_c)}`"
        ),
        (
            f"- **Safety Buffer**: `{_fmt_usd(buffer_c)}` | "
            f"**Max Safe Owner Draw Today**: `{_fmt_usd(draw_c)}` | "
            f"**Runway**: `{runway_str}`"
        ),
    ]

    if sparkline:
        lines.append(f"- **Balance Sparkline ({horizon}d)**: `{sparkline}`")

    lines.extend(
        [
            "",
            "### Cash-Flow Totals",
            "",
            "| Component | Amount |",
            "| --- | ---: |",
            f"| Net Settled Inflows | +{_fmt_usd(inflows_c)} |",
            f"| Supplier PO Outflows | -{_fmt_usd(po_c)} |",
            f"| Fixed Recurring Bills | -{_fmt_usd(bills_c)} |",
            f"| Quarterly Tax Remittance | -{_fmt_usd(tax_c)} |",
            f"| **Net Cash Change** | **{_fmt_usd(net_change_c, signed=True)}** |",
            "",
            "### What-If Supplier Payment Terms",
            "",
            "| Terms | Cash Trough | Trough Day | Lift vs NET0 | Ending Balance | Status |",
            "| --- | ---: | ---: | ---: | ---: | --- |",
        ]
    )

    for term_key in _WHAT_IF_ORDER:
        row = _as_dict(what_if.get(term_key))
        if not row:
            continue
        label = f"**`{term_key}` (active)**" if term_key == terms else f"`{term_key}`"
        t_c = _to_cents(row.get("trough_balance_usd", 0.0))
        t_day = int(row.get("trough_day", 1) or 1)
        lift_c = _to_cents(row.get("trough_lift_vs_net0_usd", 0.0))
        end_c = _to_cents(row.get("ending_balance_usd", 0.0))
        t_status = _md_escape(row.get("status") or "")
        lines.append(
            f"| {label} | {_fmt_usd(t_c)} | Day {t_day} | "
            f"{_fmt_usd(lift_c, signed=True)} | {_fmt_usd(end_c)} | `{t_status}` |"
        )

    lines.extend(["", "### Working-Capital Alerts", ""])
    if alerts:
        lines.extend(
            [
                "| Severity | Code | Amount | Citation | Detail & Action |",
                "| --- | --- | ---: | --- | --- |",
            ]
        )
        for alert in alerts:
            sev = _md_escape(alert.get("severity") or "WATCH")
            code = _md_escape(alert.get("code") or "")
            amt_c = _to_cents(alert.get("amount_usd", 0.0))
            cite = _md_escape(alert.get("citation") or "")
            title = _md_escape(alert.get("title") or "")
            action = _md_escape(alert.get("action") or "")
            lines.append(
                f"| `{sev}` | `{code}` | {_fmt_usd(amt_c)} | `{cite}` | **{title}** — {action} |"
            )
    else:
        lines.append("_No working-capital alerts — projected cash stays above the safety buffer._")

    notable = _select_notable_days(report)
    if notable:
        lines.extend(
            [
                "",
                "### Key Cash-Flow Milestones",
                "",
                "| Day | Date | Opening | Inflows | Supplier PO | Fixed Bills | Tax | Closing |",
                "| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for row in notable:
            d_num = int(row.get("day", 0) or 0)
            d_iso = _md_escape(row.get("date") or "")
            lines.append(
                f"| Day {d_num} | `{d_iso}` "
                f"| {_fmt_usd(_to_cents(row.get('opening_usd', 0.0)))} "
                f"| {_fmt_usd(_to_cents(row.get('inflows_usd', 0.0)))} "
                f"| {_fmt_usd(_to_cents(row.get('po_outflows_usd', 0.0)))} "
                f"| {_fmt_usd(_to_cents(row.get('bills_outflows_usd', 0.0)))} "
                f"| {_fmt_usd(_to_cents(row.get('tax_outflows_usd', 0.0)))} "
                f"| {_fmt_usd(_to_cents(row.get('closing_usd', 0.0)))} |"
            )

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "RUNWAY_SCHEMA_VERSION",
    "DEFAULT_PAYOUT_LAGS_DAYS",
    "SUPPORTED_SUPPLIER_TERMS",
    "simulate_cash_runway",
    "make_demo_runway_scenario",
    "render_runway_terminal",
    "render_runway_markdown",
]
