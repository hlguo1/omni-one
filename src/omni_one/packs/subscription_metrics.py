"""
Subscription & Recurring Revenue (MRR/ARR Waterfall, NRR/GRR & Dunning Recovery) Engine.
========================================================================================
Pure deterministic, stdlib-only, offline, $0 recurring-revenue analytics sidecar built for
DTC subscription box operators (Recharge, Skio, Loop, Shopify Subscriptions) and Stripe
Billing SaaS businesses.

Computes penny-exact integer-cent recurring revenue metrics:
  1. Exact MRR Waterfall (`starting + new + expansion + reactivation - contraction - churn == ending`)
     verified to 0-cent integer drift (`mrr_conservation_verified: True`).
  2. Annualized Run Rate (`ARR = ending_mrr * 12`), Net Revenue Retention (`NRR%`),
     Gross Revenue Retention (`GRR%`, bounded to `[0, 100]` and guaranteed `GRR <= NRR`),
     Logo Churn %, Revenue Churn %, and SaaS/DTC Quick Ratio (`None` when zero churn/contraction).
  3. Unit Economics: exact ARPU and Gross-Margin Implied LTV (with 1.0% monthly churn floor so
     LTV stays realistic and finite even under zero churn).
  4. Prioritized Dunning Recovery Queue ranked by MRR at risk with annualized value, days past due,
     failed payment attempts, tailored recovery playbooks, and verbatim `[subs:row]` citations.
  5. Plan-level recurring revenue breakdown (`by_plan`) and executive health status classification
     (`NO_DATA`, `HYPERGROWTH`, `HEALTHY`, `STABLE`, `CHURN_ALERT`, `CONTRACTION_RISK`).

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent arithmetic (`ROUND_HALF_UP`): zero IEEE-754 float drift.
- Pure sidecar: NEVER mutates caller input lists, wrapper dicts, row dicts, or rendered reports.
- Strict input validation: rejects `NaN`, `Inf`, `bool`, negative MRR, negative counts, and
  out-of-range `gross_margin_pct` outside `(0, 100]`.
- Zero third-party dependencies (Python stdlib only), zero LLM arithmetic, offline, $0,
  Python 3.10-3.12 compatible.
"""
from __future__ import annotations

import math
import random
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

SUBSCRIPTION_SCHEMA_VERSION = "subscriptions-1.0"

SUBSCRIPTION_STATUSES: tuple[str, ...] = (
    "ACTIVE",
    "NEW",
    "EXPANDED",
    "CONTRACTED",
    "REACTIVATED",
    "CHURNED",
    "DUNNING",
    "PAUSED",
)

HEALTH_STATUSES: tuple[str, ...] = (
    "NO_DATA",
    "HYPERGROWTH",
    "HEALTHY",
    "STABLE",
    "CHURN_ALERT",
    "CONTRACTION_RISK",
)

_ZERO = Decimal(0)
_ONE = Decimal(1)
_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)
_TWELVE = 12
_DEFAULT_PERIOD_LABEL = "2026-11"
_DEFAULT_SHOP = "our shop"

_CHURN_ALERT_GRR_FLOOR = Decimal("85.00")
_CHURN_ALERT_REV_CHURN_CEILING = Decimal("15.00")
_CONTRACTION_NRR_FLOOR = Decimal("95.00")
_HEALTHY_GRR_FLOOR = Decimal("90.00")
_HYPERGROWTH_NRR_FLOOR = Decimal("105.00")
_HYPERGROWTH_QR_FLOOR = Decimal("4.00")
_HEALTHY_QR_FLOOR = Decimal("2.00")


# ---------------------------------------------------------------------------
# Exact Decimal, Validation & Formatting Helpers
# ---------------------------------------------------------------------------


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _parse_strict_decimal(value: Any, name: str) -> Decimal:
    """Strictly parse a numeric scalar into a finite `Decimal`, rejecting bool/NaN/Inf."""
    if value is None or isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{name} must be finite, got {value!r}")
        # str(float) avoids binary float noise (e.g. 29.99 -> Decimal('29.99')).
        dec = Decimal(str(value))
    else:
        raw = str(value).strip().replace(",", "")
        if not raw:
            raise ValueError(f"{name} must be a finite number, got {value!r}")
        try:
            dec = Decimal(raw)
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"{name} must be a finite number, got {value!r}") from exc
    if not dec.is_finite():
        raise ValueError(f"{name} must be finite, got {value!r}")
    return dec


def _parse_non_negative_int(value: Any, name: str, *, default: int = 0) -> int:
    """Strictly parse a non-negative integer count (accepts integral floats like `3.0`)."""
    if value is None:
        return default
    dec = _parse_strict_decimal(value, name)
    if dec < _ZERO or dec != int(dec):
        raise ValueError(f"{name} must be a non-negative integer, got {value!r}")
    return int(dec)


def _to_decimal_safe(value: Any, default: Decimal = _ZERO) -> Decimal:
    """Lenient finite `Decimal` parser used exclusively by display renderers."""
    try:
        return _parse_strict_decimal(value, "value")
    except ValueError:
        return default


def _quantize_cent(value: Decimal) -> Decimal:
    q = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    return _ZERO if q == _ZERO else q


def _to_cents(value: Decimal) -> int:
    return int(_quantize_cent(value) * _HUNDRED)


def _round_int(value: Decimal) -> int:
    return int(value.quantize(_ONE, rounding=ROUND_HALF_UP))


def _cents_to_usd(cents: int) -> float:
    if cents == 0:
        return 0.0
    return float(Decimal(cents) / _HUNDRED)


def _dec_to_float(value: Decimal, quant: Decimal = _CENT) -> float:
    q = value.quantize(quant, rounding=ROUND_HALF_UP)
    return 0.0 if q == _ZERO else float(q)


def _fmt_usd(value: Decimal | float | int, *, signed: bool = False) -> str:
    cents = _to_cents(_to_decimal_safe(value))
    abs_val = abs(Decimal(cents)) / _HUNDRED
    if signed:
        prefix = "+" if cents >= 0 else "-"
        return f"{prefix}${abs_val:,.2f}"
    prefix = "-" if cents < 0 else ""
    return f"{prefix}${abs_val:,.2f}"


def _fmt_pct(value: Decimal | float | int, *, signed: bool = False, decimals: int = 2) -> str:
    quant = _CENT if decimals == 2 else (_ONE if decimals == 0 else Decimal("0.1"))
    dec = _to_decimal_safe(value).quantize(quant, rounding=ROUND_HALF_UP)
    if dec == _ZERO:
        dec = Decimal("0.00") if decimals == 2 else (Decimal("0") if decimals == 0 else Decimal("0.0"))
    fmt = f"{{:.{decimals}f}}%"
    if signed:
        prefix = "+" if dec >= _ZERO else "-"
        return f"{prefix}{fmt.format(abs(dec))}"
    return fmt.format(dec)


def _fmt_quick_ratio(value: Any) -> str:
    if value is None:
        return "N/A (0 churn)"
    dec = _to_decimal_safe(value).quantize(_CENT, rounding=ROUND_HALF_UP)
    if dec == _ZERO:
        dec = Decimal("0.00")
    return f"{dec:.2f}x"


# ---------------------------------------------------------------------------
# Internal Parsing, Dunning Action & Health Status Helpers
# ---------------------------------------------------------------------------


def _parse_mrr_cents(row: dict[str, Any], idx: int, prefix: str) -> int:
    """Strictly parse `{prefix}_mrr_usd` (or `{prefix}_mrr_cents`) into non-negative cents."""
    usd_key = f"{prefix}_mrr_usd"
    cents_key = f"{prefix}_mrr_cents"
    if usd_key in row and row[usd_key] is not None:
        dec = _parse_strict_decimal(row[usd_key], f"records[{idx}].{usd_key}")
        if dec < _ZERO:
            raise ValueError(f"records[{idx}].{usd_key} must be >= 0, got {row[usd_key]!r}")
        return _to_cents(dec)
    if cents_key in row and row[cents_key] is not None:
        return _parse_non_negative_int(row[cents_key], f"records[{idx}].{cents_key}")
    return 0


def _infer_status(prev_cents: int, curr_cents: int, days_past_due: int) -> str:
    if prev_cents == 0 and curr_cents > 0:
        return "NEW"
    if prev_cents > 0 and curr_cents == 0:
        return "CHURNED"
    if prev_cents > 0 and curr_cents > prev_cents:
        return "EXPANDED"
    if prev_cents > 0 and 0 < curr_cents < prev_cents:
        return "CONTRACTED"
    if curr_cents > 0 and days_past_due > 0:
        return "DUNNING"
    if curr_cents > 0:
        return "ACTIVE"
    return "PAUSED"


def _dunning_action(*, days_past_due: int, failed_payment_attempts: int) -> str:
    if days_past_due >= 10 or failed_payment_attempts >= 3:
        return "URGENT: Personal outreach + SMS one-click card update link before involuntary cancel"
    if days_past_due >= 5 or failed_payment_attempts >= 2:
        return "HIGH: Trigger smart payment retry + SMS/email card update sequence"
    return "STANDARD: Automated smart retry + branded payment update email"


def _classify_health_status(
    *,
    record_count: int,
    starting_mrr_cents: int,
    ending_mrr_cents: int,
    net_new_mrr_cents: int,
    nrr_dec: Decimal,
    grr_dec: Decimal,
    revenue_churn_dec: Decimal,
    quick_ratio_dec: Decimal | None,
) -> str:
    """Assign deterministic recurring-revenue health status."""
    if record_count == 0 or (starting_mrr_cents == 0 and ending_mrr_cents == 0):
        return "NO_DATA"
    if grr_dec < _CHURN_ALERT_GRR_FLOOR or revenue_churn_dec >= _CHURN_ALERT_REV_CHURN_CEILING:
        return "CHURN_ALERT"
    if net_new_mrr_cents < 0 or nrr_dec < _CONTRACTION_NRR_FLOOR:
        return "CONTRACTION_RISK"
    if net_new_mrr_cents > 0 and grr_dec >= _HEALTHY_GRR_FLOOR:
        if (
            (
                nrr_dec >= _HYPERGROWTH_NRR_FLOOR
                and (quick_ratio_dec is None or quick_ratio_dec >= _HYPERGROWTH_QR_FLOOR)
            )
            or (
                quick_ratio_dec is not None
                and quick_ratio_dec >= _HYPERGROWTH_QR_FLOOR
                and nrr_dec >= _HUNDRED
            )
            or (starting_mrr_cents == 0 and ending_mrr_cents > 0)
        ):
            return "HYPERGROWTH"
        if quick_ratio_dec is None or quick_ratio_dec >= _HEALTHY_QR_FLOOR:
            return "HEALTHY"
    return "STABLE"


def _extract_records(
    records: list[dict[str, Any]] | dict[str, Any],
) -> tuple[list[dict[str, Any]], str, str]:
    """Extract `(row_list, inferred_shop, inferred_period)` without mutating caller inputs."""
    inferred_shop = ""
    inferred_period = ""

    if isinstance(records, dict):
        inferred_shop = _clean_single_line(records.get("shop") or "")
        inferred_period = _clean_single_line(records.get("period_label") or "")
        if "subscriptions" in records and records["subscriptions"] is not None:
            raw_seq = records["subscriptions"]
        elif "records" in records and records["records"] is not None:
            raw_seq = records["records"]
        else:
            raw_seq = []
        if not isinstance(raw_seq, (list, tuple)):
            raise ValueError(
                "records wrapper must contain a list under 'subscriptions' or 'records', "
                f"got {type(raw_seq).__name__}"
            )
    elif isinstance(records, (list, tuple)):
        raw_seq = records
    else:
        raise ValueError(
            "records must be a list of subscription dicts or a dict containing "
            f"'subscriptions'/'records', got {type(records).__name__}"
        )

    rows: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_seq):
        if not isinstance(item, dict):
            raise ValueError(f"records[{idx}] must be a dict, got {type(item).__name__}")
        rows.append(item)

    if not inferred_shop and rows and rows[0].get("shop"):
        inferred_shop = _clean_single_line(rows[0].get("shop"))
    return rows, inferred_shop, inferred_period


# ---------------------------------------------------------------------------
# Deterministic Golden Demo Ledger Generator
# ---------------------------------------------------------------------------


def make_demo_subscription_ledger(
    seed: int = 42,
    shop: str = "our shop",
) -> list[dict[str, Any]]:
    """Build a deterministic 15-account DTC subscription ledger across 3 plan tiers.

    Spans `Starter Box ($29/mo)`, `Roaster Reserve ($59/mo)`, and `Studio Wholesale ($149/mo)`
    covering retained `ACTIVE` accounts, `NEW` signups, tier `EXPANDED` upgrades,
    `REACTIVATED` win-backs, `CONTRACTED` downgrades, voluntary `CHURNED` cancels, and
    3 failed-payment `DUNNING` accounts at risk across urgent/high/standard recovery tiers.
    """
    resolved_shop = _clean_single_line(shop) or _DEFAULT_SHOP
    rng = random.Random(seed)

    base_specs: list[tuple[str, str, str, float, float, int, int, int, str]] = [
        # (subscriber_id, plan, status, prev_mrr, curr_mrr, failed_attempts, days_past_due, months_active, citation)
        ("SUB-1001", "Studio Wholesale ($149/mo)", "ACTIVE", 149.00, 149.00, 0, 0, 14, "[subs:2]"),
        ("SUB-1002", "Studio Wholesale ($149/mo)", "ACTIVE", 149.00, 149.00, 0, 0, 9, "[subs:3]"),
        ("SUB-1003", "Roaster Reserve ($59/mo)", "ACTIVE", 59.00, 59.00, 0, 0, 11, "[subs:4]"),
        ("SUB-1004", "Roaster Reserve ($59/mo)", "ACTIVE", 59.00, 59.00, 0, 0, 7, "[subs:5]"),
        ("SUB-1005", "Starter Box ($29/mo)", "ACTIVE", 29.00, 29.00, 0, 0, 6, "[subs:6]"),
        ("SUB-1006", "Studio Wholesale ($149/mo)", "EXPANDED", 59.00, 149.00, 0, 0, 8, "[subs:7]"),
        ("SUB-1007", "Roaster Reserve ($59/mo)", "EXPANDED", 29.00, 59.00, 0, 0, 5, "[subs:8]"),
        ("SUB-1008", "Roaster Reserve ($59/mo)", "NEW", 0.00, 59.00, 0, 0, 1, "[subs:9]"),
        ("SUB-1009", "Starter Box ($29/mo)", "NEW", 0.00, 29.00, 0, 0, 1, "[subs:10]"),
        ("SUB-1010", "Roaster Reserve ($59/mo)", "REACTIVATED", 0.00, 59.00, 0, 0, 4, "[subs:11]"),
        ("SUB-1011", "Starter Box ($29/mo)", "CONTRACTED", 59.00, 29.00, 0, 0, 10, "[subs:12]"),
        ("SUB-1012", "Starter Box ($29/mo)", "CHURNED", 29.00, 0.00, 0, 0, 3, "[subs:13]"),
        ("SUB-1013", "Studio Wholesale ($149/mo)", "DUNNING", 149.00, 149.00, 3, 11, 12, "[subs:14]"),
        ("SUB-1014", "Roaster Reserve ($59/mo)", "DUNNING", 59.00, 59.00, 2, 6, 6, "[subs:15]"),
        ("SUB-1015", "Starter Box ($29/mo)", "DUNNING", 29.00, 29.00, 1, 3, 4, "[subs:16]"),
    ]

    tier_choices: tuple[tuple[str, float], ...] = (
        ("Starter Box ($29/mo)", 29.00),
        ("Roaster Reserve ($59/mo)", 59.00),
        ("Studio Wholesale ($149/mo)", 149.00),
    )

    rows: list[dict[str, Any]] = []
    for idx, (sub_id, plan, status, prev_mrr, curr_mrr, attempts, past_due, months, cite) in enumerate(
        base_specs
    ):
        adj_plan = plan
        adj_prev = prev_mrr
        adj_curr = curr_mrr
        adj_attempts = attempts
        adj_past_due = past_due
        adj_months = months

        if seed != 42:
            if status == "ACTIVE" and idx in (2, 4):
                alt_plan, alt_price = rng.choice(tier_choices)
                adj_plan = alt_plan
                adj_prev = alt_price
                adj_curr = alt_price
            elif status == "NEW" and idx == 8:
                alt_plan, alt_price = rng.choice(tier_choices[:2])
                adj_plan = alt_plan
                adj_curr = alt_price
            elif status == "DUNNING":
                adj_past_due = max(1, past_due + rng.randint(-1, 3))
                adj_attempts = max(1, attempts + rng.randint(0, 1))
            adj_months = max(1, months + rng.randint(-1, 3)) if status != "NEW" else 1

        rows.append(
            {
                "subscriber_id": sub_id,
                "plan": adj_plan,
                "status": status,
                "prev_mrr_usd": adj_prev,
                "curr_mrr_usd": adj_curr,
                "failed_payment_attempts": adj_attempts,
                "days_past_due": adj_past_due,
                "months_active": adj_months,
                "shop": resolved_shop,
                "citation": cite,
            }
        )
    return rows


# ---------------------------------------------------------------------------
# Public API: analyze_subscriptions
# ---------------------------------------------------------------------------


def analyze_subscriptions(
    records: list[dict[str, Any]] | dict[str, Any],
    *,
    gross_margin_pct: float = 65.0,
    period_label: str = "2026-11",
    shop: str = "our shop",
) -> dict[str, Any]:
    """Analyze recurring revenue MRR/ARR waterfall, NRR/GRR, churn, LTV & dunning recovery.

    Pure deterministic sidecar: accepts either a `list[dict]` of subscriber rows or a wrapper
    `dict` containing `subscriptions` / `records`, and NEVER mutates any caller inputs.
    """
    # 1. Strict parameter validation
    gm_pct_dec = _parse_strict_decimal(gross_margin_pct, "gross_margin_pct")
    if not (_ZERO < gm_pct_dec <= _HUNDRED):
        raise ValueError(
            f"gross_margin_pct must satisfy 0 < gross_margin_pct <= 100, got {gross_margin_pct!r}"
        )

    raw_rows, inferred_shop, inferred_period = _extract_records(records)

    clean_shop_arg = _clean_single_line(shop)
    if clean_shop_arg and clean_shop_arg != _DEFAULT_SHOP:
        resolved_shop = clean_shop_arg
    elif inferred_shop:
        resolved_shop = inferred_shop
    else:
        resolved_shop = clean_shop_arg or _DEFAULT_SHOP

    clean_period_arg = _clean_single_line(period_label)
    if clean_period_arg and clean_period_arg != _DEFAULT_PERIOD_LABEL:
        resolved_period = clean_period_arg
    elif inferred_period:
        resolved_period = inferred_period
    else:
        resolved_period = clean_period_arg or _DEFAULT_PERIOD_LABEL

    # 2. Exact integer-cent MRR waterfall classification per subscriber
    starting_mrr_cents = 0
    ending_mrr_cents = 0
    new_mrr_cents = 0
    expansion_mrr_cents = 0
    reactivation_mrr_cents = 0
    contraction_mrr_cents = 0
    churned_mrr_cents = 0

    starting_subscribers = 0
    active_subscribers = 0
    new_subscribers = 0
    reactivated_subscribers = 0
    expanded_subscribers = 0
    contracted_subscribers = 0
    churned_subscribers = 0
    dunning_subscribers = 0

    dunning_at_risk_mrr_cents = 0
    dunning_recovery_queue: list[dict[str, Any]] = []
    analyzed_rows: list[dict[str, Any]] = []

    plan_mrr_cents: dict[str, int] = {}
    plan_active_counts: dict[str, int] = {}
    plan_dunning_counts: dict[str, int] = {}

    for idx, raw_row in enumerate(raw_rows):
        sub_id = _clean_single_line(raw_row.get("subscriber_id") or "") or f"SUB-{idx + 1:03d}"
        plan = _clean_single_line(raw_row.get("plan") or "") or "Standard Plan"

        prev_cents = _parse_mrr_cents(raw_row, idx, "prev")
        parsed_curr_cents = _parse_mrr_cents(raw_row, idx, "curr")
        failed_attempts = _parse_non_negative_int(
            raw_row.get("failed_payment_attempts"),
            f"records[{idx}].failed_payment_attempts",
            default=0,
        )
        days_past_due = _parse_non_negative_int(
            raw_row.get("days_past_due"),
            f"records[{idx}].days_past_due",
            default=0,
        )
        months_active = _parse_non_negative_int(
            raw_row.get("months_active"),
            f"records[{idx}].months_active",
            default=0,
        )

        raw_status = _clean_single_line(raw_row.get("status") or "").upper()
        status = raw_status or _infer_status(prev_cents, parsed_curr_cents, days_past_due)

        # For CHURNED accounts, ending MRR contribution is strictly 0 cents.
        curr_cents = 0 if status == "CHURNED" else parsed_curr_cents

        raw_cite = _clean_single_line(raw_row.get("citation") or "")
        citation = raw_cite if raw_cite else f"[subs:{idx + 1}]"

        # Register plan in breakdown map even if 0 active accounts
        plan_mrr_cents.setdefault(plan, 0)
        plan_active_counts.setdefault(plan, 0)
        plan_dunning_counts.setdefault(plan, 0)

        starting_mrr_cents += prev_cents
        ending_mrr_cents += curr_cents

        if prev_cents > 0:
            starting_subscribers += 1
        if curr_cents > 0:
            active_subscribers += 1
            plan_mrr_cents[plan] += curr_cents
            plan_active_counts[plan] += 1

        # Mutually exclusive waterfall bucket assignment
        delta_cents = curr_cents - prev_cents
        if prev_cents == 0 and curr_cents > 0:
            if status == "REACTIVATED":
                waterfall_bucket = "REACTIVATION"
                reactivation_mrr_cents += curr_cents
                reactivated_subscribers += 1
            else:
                waterfall_bucket = "NEW"
                new_mrr_cents += curr_cents
                new_subscribers += 1
        elif prev_cents > 0 and curr_cents == 0:
            waterfall_bucket = "CHURN"
            churned_mrr_cents += prev_cents
            churned_subscribers += 1
        elif prev_cents > 0 and curr_cents > prev_cents:
            waterfall_bucket = "EXPANSION"
            expansion_mrr_cents += curr_cents - prev_cents
            expanded_subscribers += 1
        elif prev_cents > 0 and 0 < curr_cents < prev_cents:
            waterfall_bucket = "CONTRACTION"
            contraction_mrr_cents += prev_cents - curr_cents
            contracted_subscribers += 1
        else:
            waterfall_bucket = "RETAINED" if curr_cents > 0 else "INACTIVE"

        is_dunning = status == "DUNNING" or (
            status != "CHURNED" and curr_cents > 0 and days_past_due > 0
        )
        if is_dunning:
            at_risk_cents = curr_cents if curr_cents > 0 else prev_cents
            dunning_subscribers += 1
            dunning_at_risk_mrr_cents += at_risk_cents
            plan_dunning_counts[plan] += 1
            annual_val_cents = at_risk_cents * _TWELVE
            dunning_recovery_queue.append(
                {
                    "subscriber_id": sub_id,
                    "plan": plan,
                    "mrr_cents": at_risk_cents,
                    "mrr_usd": _cents_to_usd(at_risk_cents),
                    "annual_value_cents": annual_val_cents,
                    "annual_value_usd": _cents_to_usd(annual_val_cents),
                    "days_past_due": days_past_due,
                    "failed_payment_attempts": failed_attempts,
                    "action": _dunning_action(
                        days_past_due=days_past_due,
                        failed_payment_attempts=failed_attempts,
                    ),
                    "citation": citation,
                }
            )

        analyzed_rows.append(
            {
                "subscriber_id": sub_id,
                "plan": plan,
                "status": status,
                "waterfall_bucket": waterfall_bucket,
                "prev_mrr_cents": prev_cents,
                "prev_mrr_usd": _cents_to_usd(prev_cents),
                "curr_mrr_cents": curr_cents,
                "curr_mrr_usd": _cents_to_usd(curr_cents),
                "mrr_delta_cents": delta_cents,
                "mrr_delta_usd": _cents_to_usd(delta_cents),
                "failed_payment_attempts": failed_attempts,
                "days_past_due": days_past_due,
                "months_active": months_active,
                "at_risk_dunning": is_dunning,
                "citation": citation,
            }
        )

    # 3. Exact MRR conservation assertion (0-cent tolerance)
    waterfall_reconciled_ending_cents = (
        starting_mrr_cents
        + new_mrr_cents
        + expansion_mrr_cents
        + reactivation_mrr_cents
        - contraction_mrr_cents
        - churned_mrr_cents
    )
    if waterfall_reconciled_ending_cents != ending_mrr_cents:
        raise AssertionError(
            "MRR waterfall conservation invariant violated: "
            f"reconciled={waterfall_reconciled_ending_cents} != ending={ending_mrr_cents}"
        )
    mrr_conservation_verified = True

    net_new_mrr_cents = ending_mrr_cents - starting_mrr_cents
    arr_cents = ending_mrr_cents * _TWELVE
    dunning_at_risk_arr_cents = dunning_at_risk_mrr_cents * _TWELVE

    # Sort dunning recovery queue: highest MRR at risk first, then subscriber_id ascending
    dunning_recovery_queue.sort(
        key=lambda item: (-int(item["mrr_cents"]), str(item["subscriber_id"]))
    )

    # 4. Exact retention, churn, Quick Ratio & unit-economics KPIs
    if starting_mrr_cents > 0:
        starting_dec = Decimal(starting_mrr_cents)
        retained_gross_cents = starting_mrr_cents - contraction_mrr_cents - churned_mrr_cents
        retained_net_cents = (
            starting_mrr_cents
            + expansion_mrr_cents
            + reactivation_mrr_cents
            - contraction_mrr_cents
            - churned_mrr_cents
        )
        raw_grr_dec = (Decimal(retained_gross_cents) * _HUNDRED) / starting_dec
        grr_dec = min(_HUNDRED, max(_ZERO, raw_grr_dec.quantize(_CENT, rounding=ROUND_HALF_UP)))
        nrr_dec = ((Decimal(retained_net_cents) * _HUNDRED) / starting_dec).quantize(
            _CENT, rounding=ROUND_HALF_UP
        )
        revenue_churn_dec = (
            (Decimal(contraction_mrr_cents + churned_mrr_cents) * _HUNDRED) / starting_dec
        ).quantize(_CENT, rounding=ROUND_HALF_UP)
        mrr_growth_dec = ((Decimal(net_new_mrr_cents) * _HUNDRED) / starting_dec).quantize(
            _CENT, rounding=ROUND_HALF_UP
        )
    else:
        grr_dec = _HUNDRED.quantize(_CENT, rounding=ROUND_HALF_UP)
        nrr_dec = _HUNDRED.quantize(_CENT, rounding=ROUND_HALF_UP)
        revenue_churn_dec = _ZERO.quantize(_CENT, rounding=ROUND_HALF_UP)
        mrr_growth_dec = _ZERO.quantize(_CENT, rounding=ROUND_HALF_UP)

    grr_pct = _dec_to_float(grr_dec, _CENT)
    nrr_pct = _dec_to_float(nrr_dec, _CENT)
    revenue_churn_pct = _dec_to_float(revenue_churn_dec, _CENT)
    mrr_growth_pct = _dec_to_float(mrr_growth_dec, _CENT)

    if starting_subscribers > 0:
        logo_churn_dec = (
            (Decimal(churned_subscribers) * _HUNDRED) / Decimal(starting_subscribers)
        ).quantize(_CENT, rounding=ROUND_HALF_UP)
        logo_churn_pct = _dec_to_float(logo_churn_dec, _CENT)
    else:
        logo_churn_pct = 0.0

    gross_adds_cents = new_mrr_cents + expansion_mrr_cents + reactivation_mrr_cents
    gross_losses_cents = contraction_mrr_cents + churned_mrr_cents
    quick_ratio_dec: Decimal | None
    quick_ratio: float | None
    if gross_losses_cents == 0:
        quick_ratio_dec = None
        quick_ratio = None
    else:
        quick_ratio_dec = (Decimal(gross_adds_cents) / Decimal(gross_losses_cents)).quantize(
            _CENT, rounding=ROUND_HALF_UP
        )
        quick_ratio = _dec_to_float(quick_ratio_dec, _CENT)

    if active_subscribers > 0:
        arpu_cents = _round_int(Decimal(ending_mrr_cents) / Decimal(active_subscribers))
        # Floor monthly revenue churn at 1.0% so implied LTV stays realistic and finite
        ltv_churn_floor_pct = max(revenue_churn_dec, _ONE)
        implied_ltv_cents = _round_int((Decimal(arpu_cents) * gm_pct_dec) / ltv_churn_floor_pct)
    else:
        arpu_cents = 0
        implied_ltv_cents = 0

    # 5. Plan-level recurring revenue breakdown
    by_plan: list[dict[str, Any]] = []
    for plan_name in sorted(
        plan_mrr_cents.keys(),
        key=lambda p: (-plan_mrr_cents[p], -plan_active_counts[p], p.lower()),
    ):
        p_mrr_c = plan_mrr_cents[plan_name]
        p_active = plan_active_counts[plan_name]
        p_share = (
            _dec_to_float((Decimal(p_mrr_c) * _HUNDRED) / Decimal(ending_mrr_cents), _CENT)
            if ending_mrr_cents > 0
            else 0.0
        )
        by_plan.append(
            {
                "plan": plan_name,
                "active_count": p_active,
                "dunning_count": plan_dunning_counts[plan_name],
                "mrr_cents": p_mrr_c,
                "mrr_usd": _cents_to_usd(p_mrr_c),
                "arr_cents": p_mrr_c * _TWELVE,
                "arr_usd": _cents_to_usd(p_mrr_c * _TWELVE),
                "share_pct": p_share,
            }
        )

    # 6. Health status & crisp single-line executive summary
    health_status = _classify_health_status(
        record_count=len(analyzed_rows),
        starting_mrr_cents=starting_mrr_cents,
        ending_mrr_cents=ending_mrr_cents,
        net_new_mrr_cents=net_new_mrr_cents,
        nrr_dec=nrr_dec,
        grr_dec=grr_dec,
        revenue_churn_dec=revenue_churn_dec,
        quick_ratio_dec=quick_ratio_dec,
    )

    qr_display = _fmt_quick_ratio(quick_ratio)
    if health_status == "NO_DATA":
        summary = (
            f"No active subscription data for {resolved_shop} ({resolved_period}): "
            f"MRR $0.00 | ARR $0.00 | NRR {nrr_pct:.2f}% | GRR {grr_pct:.2f}% | "
            f"Quick Ratio {qr_display} | Dunning at risk $0.00/mo"
        )
    else:
        acct_word = "acct" if dunning_subscribers == 1 else "accts"
        summary = (
            f"{resolved_shop} ({resolved_period}, {health_status}): "
            f"MRR {_fmt_usd(_cents_to_usd(ending_mrr_cents))} "
            f"({_fmt_usd(_cents_to_usd(net_new_mrr_cents), signed=True)} net new) | "
            f"ARR {_fmt_usd(_cents_to_usd(arr_cents))} | "
            f"NRR {nrr_pct:.2f}% | GRR {grr_pct:.2f}% | "
            f"Quick Ratio {qr_display} | "
            f"Dunning recovery {_fmt_usd(_cents_to_usd(dunning_at_risk_mrr_cents))}/mo "
            f"({dunning_subscribers} {acct_word})"
        )

    waterfall: dict[str, Any] = {
        "starting_mrr_cents": starting_mrr_cents,
        "starting_mrr_usd": _cents_to_usd(starting_mrr_cents),
        "new_mrr_cents": new_mrr_cents,
        "new_mrr_usd": _cents_to_usd(new_mrr_cents),
        "expansion_mrr_cents": expansion_mrr_cents,
        "expansion_mrr_usd": _cents_to_usd(expansion_mrr_cents),
        "reactivation_mrr_cents": reactivation_mrr_cents,
        "reactivation_mrr_usd": _cents_to_usd(reactivation_mrr_cents),
        "contraction_mrr_cents": contraction_mrr_cents,
        "contraction_mrr_usd": _cents_to_usd(contraction_mrr_cents),
        "churned_mrr_cents": churned_mrr_cents,
        "churned_mrr_usd": _cents_to_usd(churned_mrr_cents),
        "net_new_mrr_cents": net_new_mrr_cents,
        "net_new_mrr_usd": _cents_to_usd(net_new_mrr_cents),
        "ending_mrr_cents": ending_mrr_cents,
        "ending_mrr_usd": _cents_to_usd(ending_mrr_cents),
        "mrr_conservation_verified": mrr_conservation_verified,
    }

    return {
        "schema_version": SUBSCRIPTION_SCHEMA_VERSION,
        "shop": resolved_shop,
        "period_label": resolved_period,
        "status": health_status,
        "gross_margin_pct": _dec_to_float(gm_pct_dec, _CENT),
        "record_count": len(analyzed_rows),
        "starting_mrr_cents": starting_mrr_cents,
        "starting_mrr_usd": _cents_to_usd(starting_mrr_cents),
        "new_mrr_cents": new_mrr_cents,
        "new_mrr_usd": _cents_to_usd(new_mrr_cents),
        "expansion_mrr_cents": expansion_mrr_cents,
        "expansion_mrr_usd": _cents_to_usd(expansion_mrr_cents),
        "reactivation_mrr_cents": reactivation_mrr_cents,
        "reactivation_mrr_usd": _cents_to_usd(reactivation_mrr_cents),
        "contraction_mrr_cents": contraction_mrr_cents,
        "contraction_mrr_usd": _cents_to_usd(contraction_mrr_cents),
        "churned_mrr_cents": churned_mrr_cents,
        "churned_mrr_usd": _cents_to_usd(churned_mrr_cents),
        "net_new_mrr_cents": net_new_mrr_cents,
        "net_new_mrr_usd": _cents_to_usd(net_new_mrr_cents),
        "ending_mrr_cents": ending_mrr_cents,
        "ending_mrr_usd": _cents_to_usd(ending_mrr_cents),
        "arr_cents": arr_cents,
        "arr_usd": _cents_to_usd(arr_cents),
        "mrr_growth_pct": mrr_growth_pct,
        "mrr_conservation_verified": mrr_conservation_verified,
        "grr_pct": grr_pct,
        "nrr_pct": nrr_pct,
        "logo_churn_pct": logo_churn_pct,
        "revenue_churn_pct": revenue_churn_pct,
        "quick_ratio": quick_ratio,
        "starting_subscribers": starting_subscribers,
        "active_subscribers": active_subscribers,
        "new_subscribers": new_subscribers,
        "reactivated_subscribers": reactivated_subscribers,
        "expanded_subscribers": expanded_subscribers,
        "contracted_subscribers": contracted_subscribers,
        "churned_subscribers": churned_subscribers,
        "dunning_subscribers": dunning_subscribers,
        "arpu_cents": arpu_cents,
        "arpu_usd": _cents_to_usd(arpu_cents),
        "implied_ltv_cents": implied_ltv_cents,
        "implied_ltv_usd": _cents_to_usd(implied_ltv_cents),
        "dunning_at_risk_mrr_cents": dunning_at_risk_mrr_cents,
        "dunning_at_risk_mrr_usd": _cents_to_usd(dunning_at_risk_mrr_cents),
        "dunning_at_risk_arr_cents": dunning_at_risk_arr_cents,
        "dunning_at_risk_arr_usd": _cents_to_usd(dunning_at_risk_arr_cents),
        "dunning_recovery_queue": dunning_recovery_queue,
        "waterfall": waterfall,
        "by_plan": by_plan,
        "subscribers": analyzed_rows,
        "summary": summary,
        "deterministic": True,
        "offline": True,
        "free": True,
    }


# ---------------------------------------------------------------------------
# Terminal & Markdown Renderers
# ---------------------------------------------------------------------------


def render_subscriptions_terminal(report: dict[str, Any]) -> str:
    """Render a crisp monospace terminal report for Subscription & Recurring Revenue analytics."""
    rep = _as_dict(report)
    shop = _clean_single_line(rep.get("shop") or _DEFAULT_SHOP)
    period = _clean_single_line(rep.get("period_label") or _DEFAULT_PERIOD_LABEL)
    schema = _clean_single_line(rep.get("schema_version") or SUBSCRIPTION_SCHEMA_VERSION)
    status = _clean_single_line(rep.get("status") or "NO_DATA")
    summary = _clean_single_line(rep.get("summary") or "")
    by_plan = [p for p in (rep.get("by_plan") or []) if isinstance(p, dict)]
    dunning_queue = [d for d in (rep.get("dunning_recovery_queue") or []) if isinstance(d, dict)]

    verified = bool(rep.get("mrr_conservation_verified", False))
    proof_badge = "VERIFIED (0c drift)" if verified else "UNVERIFIED"

    bar = "=" * 104
    sep = "-" * 104
    lines: list[str] = [
        bar,
        f"OMNI-ONE SUBSCRIPTION & RECURRING REVENUE ENGINE | {shop} | {period} | {status} | {schema}",
        summary or f"Subscription ledger report ({status})",
        bar,
        (
            f"  Ending MRR: {_fmt_usd(rep.get('ending_mrr_usd', 0.0))} "
            f"({_fmt_usd(rep.get('net_new_mrr_usd', 0.0), signed=True)} net new) | "
            f"ARR: {_fmt_usd(rep.get('arr_usd', 0.0))} | "
            f"Waterfall Proof: {proof_badge}"
        ),
        (
            f"  NRR: {_fmt_pct(rep.get('nrr_pct', 100.0))} | "
            f"GRR: {_fmt_pct(rep.get('grr_pct', 100.0))} | "
            f"Quick Ratio: {_fmt_quick_ratio(rep.get('quick_ratio'))} | "
            f"Logo Churn: {_fmt_pct(rep.get('logo_churn_pct', 0.0))} | "
            f"Rev Churn: {_fmt_pct(rep.get('revenue_churn_pct', 0.0))}"
        ),
        (
            f"  Subscribers: {int(rep.get('active_subscribers', 0) or 0)} active "
            f"(start {int(rep.get('starting_subscribers', 0) or 0)}, "
            f"+{int(rep.get('new_subscribers', 0) or 0)} new, "
            f"-{int(rep.get('churned_subscribers', 0) or 0)} churned, "
            f"{int(rep.get('dunning_subscribers', 0) or 0)} dunning) | "
            f"ARPU: {_fmt_usd(rep.get('arpu_usd', 0.0))} | "
            f"Implied LTV: {_fmt_usd(rep.get('implied_ltv_usd', 0.0))} "
            f"(@ {_fmt_pct(rep.get('gross_margin_pct', 65.0), decimals=1)} GM)"
        ),
    ]

    if status == "NO_DATA" and not by_plan and not dunning_queue:
        lines.extend(["", "  No subscription records provided.", bar])
        return "\n".join(lines) + "\n"

    # MRR Waterfall section
    lines.extend(
        [
            "",
            "MRR WATERFALL (EXACT INTEGER-CENT RECONCILIATION)",
            sep,
            f"  {'Component':<28} {'MRR (USD)':>14} {'Annualized (ARR)':>18}",
            sep,
            f"  {'Starting MRR':<28} {_fmt_usd(rep.get('starting_mrr_usd', 0.0)):>14} {_fmt_usd(_to_decimal_safe(rep.get('starting_mrr_usd', 0.0)) * _TWELVE):>18}",
            f"  {'  + New MRR':<28} {_fmt_usd(rep.get('new_mrr_usd', 0.0), signed=True):>14} {_fmt_usd(_to_decimal_safe(rep.get('new_mrr_usd', 0.0)) * _TWELVE, signed=True):>18}",
            f"  {'  + Expansion MRR':<28} {_fmt_usd(rep.get('expansion_mrr_usd', 0.0), signed=True):>14} {_fmt_usd(_to_decimal_safe(rep.get('expansion_mrr_usd', 0.0)) * _TWELVE, signed=True):>18}",
            f"  {'  + Reactivation MRR':<28} {_fmt_usd(rep.get('reactivation_mrr_usd', 0.0), signed=True):>14} {_fmt_usd(_to_decimal_safe(rep.get('reactivation_mrr_usd', 0.0)) * _TWELVE, signed=True):>18}",
            f"  {'  - Contraction MRR':<28} {_fmt_usd(-_to_decimal_safe(rep.get('contraction_mrr_usd', 0.0)), signed=True):>14} {_fmt_usd(-_to_decimal_safe(rep.get('contraction_mrr_usd', 0.0)) * _TWELVE, signed=True):>18}",
            f"  {'  - Churned MRR':<28} {_fmt_usd(-_to_decimal_safe(rep.get('churned_mrr_usd', 0.0)), signed=True):>14} {_fmt_usd(-_to_decimal_safe(rep.get('churned_mrr_usd', 0.0)) * _TWELVE, signed=True):>18}",
            sep,
            f"  {'= Ending MRR / ARR':<28} {_fmt_usd(rep.get('ending_mrr_usd', 0.0)):>14} {_fmt_usd(rep.get('arr_usd', 0.0)):>18}",
            f"  {'  Net New MRR':<28} {_fmt_usd(rep.get('net_new_mrr_usd', 0.0), signed=True):>14} {_fmt_usd(_to_decimal_safe(rep.get('net_new_mrr_usd', 0.0)) * _TWELVE, signed=True):>18}",
        ]
    )

    # Plan breakdown section
    lines.extend(["", "REVENUE BY PLAN", sep])
    if not by_plan:
        lines.append("  No active plans recorded.")
    else:
        lines.append(
            f"  {'Plan':<34} {'Active':>8} {'MRR':>12} {'ARR':>14} {'MRR Share':>11}"
        )
        lines.append(sep)
        for p in by_plan:
            pname = _clean_single_line(p.get("plan") or "")[:34]
            cnt = int(p.get("active_count", 0) or 0)
            mrr_s = _fmt_usd(p.get("mrr_usd", 0.0))
            arr_s = _fmt_usd(_to_decimal_safe(p.get("mrr_usd", 0.0)) * _TWELVE)
            share_s = _fmt_pct(p.get("share_pct", 0.0))
            lines.append(f"  {pname:<34} {cnt:>8} {mrr_s:>12} {arr_s:>14} {share_s:>11}")

    # Dunning recovery queue section
    at_risk_mrr_s = _fmt_usd(rep.get("dunning_at_risk_mrr_usd", 0.0))
    at_risk_arr_s = _fmt_usd(_to_decimal_safe(rep.get("dunning_at_risk_mrr_usd", 0.0)) * _TWELVE)
    lines.extend(
        [
            "",
            f"DUNNING RECOVERY QUEUE (AT RISK: {at_risk_mrr_s}/mo | {at_risk_arr_s}/yr)",
            sep,
        ]
    )
    if not dunning_queue:
        lines.append("  No failed-payment accounts currently in dunning.")
    else:
        lines.append(
            f"  {'Subscriber':<12} {'Plan':<28} {'MRR':>10} {'Annual':>11} {'Past Due':>9} {'Tries':>6} {'Evidence':<12}"
        )
        lines.append(sep)
        for item in dunning_queue:
            sid = _clean_single_line(item.get("subscriber_id") or "")[:12]
            pname = _clean_single_line(item.get("plan") or "")[:28]
            mrr_s = _fmt_usd(item.get("mrr_usd", 0.0))
            ann_s = _fmt_usd(item.get("annual_value_usd", 0.0))
            dpd = f"{int(item.get('days_past_due', 0) or 0)}d"
            tries = int(item.get("failed_payment_attempts", 0) or 0)
            cite = _clean_single_line(item.get("citation") or "")[:12]
            action = _clean_single_line(item.get("action") or "")
            lines.append(
                f"  {sid:<12} {pname:<28} {mrr_s:>10} {ann_s:>11} {dpd:>9} {tries:>6} {cite:<12}"
            )
            lines.append(f"    Action: {action}")

    lines.append(bar)
    return "\n".join(lines) + "\n"


def render_subscriptions_markdown(report: dict[str, Any]) -> str:
    """Render a PR/Slack/digest-ready Markdown report for Subscription & Recurring Revenue."""
    rep = _as_dict(report)
    shop = _md_escape(rep.get("shop") or _DEFAULT_SHOP)
    period = _md_escape(rep.get("period_label") or _DEFAULT_PERIOD_LABEL)
    schema = _md_escape(rep.get("schema_version") or SUBSCRIPTION_SCHEMA_VERSION)
    status = _md_escape(rep.get("status") or "NO_DATA")
    summary = _clean_single_line(rep.get("summary") or "")
    by_plan = [p for p in (rep.get("by_plan") or []) if isinstance(p, dict)]
    dunning_queue = [d for d in (rep.get("dunning_recovery_queue") or []) if isinstance(d, dict)]

    verified = bool(rep.get("mrr_conservation_verified", False))
    proof_badge = "VERIFIED (`0` cents drift)" if verified else "UNVERIFIED"

    lines: list[str] = [
        f"## Omni-One Subscription & Recurring Revenue Engine: {shop} ({period})",
        "",
        f"> **{summary or f'Subscription ledger report ({status})'}**",
        "",
        (
            f"- **Status**: `{status}` | **Schema**: `{schema}` | "
            f"**MRR Conservation**: {proof_badge}"
        ),
        (
            f"- **Recurring Revenue**: Ending MRR **`{_fmt_usd(rep.get('ending_mrr_usd', 0.0))}`** "
            f"(`{_fmt_usd(rep.get('net_new_mrr_usd', 0.0), signed=True)}` net new) | "
            f"ARR **`{_fmt_usd(rep.get('arr_usd', 0.0))}`** | "
            f"Starting MRR `{_fmt_usd(rep.get('starting_mrr_usd', 0.0))}`"
        ),
        (
            f"- **Retention & Efficiency**: NRR **`{_fmt_pct(rep.get('nrr_pct', 100.0))}`** | "
            f"GRR **`{_fmt_pct(rep.get('grr_pct', 100.0))}`** | "
            f"Quick Ratio **`{_fmt_quick_ratio(rep.get('quick_ratio'))}`** | "
            f"Logo Churn `{_fmt_pct(rep.get('logo_churn_pct', 0.0))}` | "
            f"Revenue Churn `{_fmt_pct(rep.get('revenue_churn_pct', 0.0))}`"
        ),
        (
            f"- **Subscribers & Unit Economics**: "
            f"`{int(rep.get('active_subscribers', 0) or 0)}` active "
            f"(start `{int(rep.get('starting_subscribers', 0) or 0)}`, "
            f"+`{int(rep.get('new_subscribers', 0) or 0)}` new, "
            f"-`{int(rep.get('churned_subscribers', 0) or 0)}` churned, "
            f"`{int(rep.get('dunning_subscribers', 0) or 0)}` dunning) | "
            f"ARPU `{_fmt_usd(rep.get('arpu_usd', 0.0))}` | "
            f"Implied LTV **`{_fmt_usd(rep.get('implied_ltv_usd', 0.0))}`** "
            f"(`{_fmt_pct(rep.get('gross_margin_pct', 65.0), decimals=1)}` GM)"
        ),
    ]

    if status == "NO_DATA" and not by_plan and not dunning_queue:
        lines.extend(["", "_No subscription records provided._"])
        return "\n".join(lines).rstrip() + "\n"

    # MRR Waterfall table
    lines.extend(
        [
            "",
            "### MRR Waterfall",
            "",
            "| Component | MRR (USD) | Annualized (ARR) |",
            "| --- | ---: | ---: |",
            f"| Starting MRR | {_fmt_usd(rep.get('starting_mrr_usd', 0.0))} | {_fmt_usd(_to_decimal_safe(rep.get('starting_mrr_usd', 0.0)) * _TWELVE)} |",
            f"| + New MRR | {_fmt_usd(rep.get('new_mrr_usd', 0.0), signed=True)} | {_fmt_usd(_to_decimal_safe(rep.get('new_mrr_usd', 0.0)) * _TWELVE, signed=True)} |",
            f"| + Expansion MRR | {_fmt_usd(rep.get('expansion_mrr_usd', 0.0), signed=True)} | {_fmt_usd(_to_decimal_safe(rep.get('expansion_mrr_usd', 0.0)) * _TWELVE, signed=True)} |",
            f"| + Reactivation MRR | {_fmt_usd(rep.get('reactivation_mrr_usd', 0.0), signed=True)} | {_fmt_usd(_to_decimal_safe(rep.get('reactivation_mrr_usd', 0.0)) * _TWELVE, signed=True)} |",
            f"| - Contraction MRR | {_fmt_usd(-_to_decimal_safe(rep.get('contraction_mrr_usd', 0.0)), signed=True)} | {_fmt_usd(-_to_decimal_safe(rep.get('contraction_mrr_usd', 0.0)) * _TWELVE, signed=True)} |",
            f"| - Churned MRR | {_fmt_usd(-_to_decimal_safe(rep.get('churned_mrr_usd', 0.0)), signed=True)} | {_fmt_usd(-_to_decimal_safe(rep.get('churned_mrr_usd', 0.0)) * _TWELVE, signed=True)} |",
            f"| **Ending MRR / ARR** | **{_fmt_usd(rep.get('ending_mrr_usd', 0.0))}** | **{_fmt_usd(rep.get('arr_usd', 0.0))}** |",
            f"| Net New MRR | **{_fmt_usd(rep.get('net_new_mrr_usd', 0.0), signed=True)}** | **{_fmt_usd(_to_decimal_safe(rep.get('net_new_mrr_usd', 0.0)) * _TWELVE, signed=True)}** |",
        ]
    )

    # Plan Breakdown table
    lines.extend(["", "### Revenue by Plan", ""])
    if not by_plan:
        lines.append("_No active plans recorded._")
    else:
        lines.extend(
            [
                "| Plan | Active Subscribers | MRR | ARR | MRR Share |",
                "| --- | ---: | ---: | ---: | ---: |",
            ]
        )
        for p in by_plan:
            pname = _md_escape(p.get("plan") or "")
            cnt = int(p.get("active_count", 0) or 0)
            mrr_s = _fmt_usd(p.get("mrr_usd", 0.0))
            arr_s = _fmt_usd(_to_decimal_safe(p.get("mrr_usd", 0.0)) * _TWELVE)
            share_s = _fmt_pct(p.get("share_pct", 0.0))
            lines.append(f"| {pname} | {cnt} | **{mrr_s}** | {arr_s} | {share_s} |")

    # Dunning Recovery Queue table
    at_risk_mrr_s = _fmt_usd(rep.get("dunning_at_risk_mrr_usd", 0.0))
    at_risk_arr_s = _fmt_usd(_to_decimal_safe(rep.get("dunning_at_risk_mrr_usd", 0.0)) * _TWELVE)
    lines.extend(
        [
            "",
            f"### Dunning Recovery Queue (`{at_risk_mrr_s}`/mo | `{at_risk_arr_s}`/yr at risk)",
            "",
        ]
    )
    if not dunning_queue:
        lines.append("_No failed-payment accounts currently in dunning._")
    else:
        lines.extend(
            [
                "| Subscriber | Plan | MRR | Annual Value | Past Due | Attempts | Recovery Action | Citation |",
                "| --- | --- | ---: | ---: | ---: | ---: | --- | --- |",
            ]
        )
        for item in dunning_queue:
            sid = _md_escape(item.get("subscriber_id") or "")
            pname = _md_escape(item.get("plan") or "")
            mrr_s = _fmt_usd(item.get("mrr_usd", 0.0))
            ann_s = _fmt_usd(item.get("annual_value_usd", 0.0))
            dpd = f"{int(item.get('days_past_due', 0) or 0)}d"
            tries = int(item.get("failed_payment_attempts", 0) or 0)
            action = _md_escape(item.get("action") or "")
            cite = _md_escape(item.get("citation") or "")
            lines.append(
                f"| `{sid}` | {pname} | **{mrr_s}** | {ann_s} | {dpd} | {tries} | {action} | `{cite}` |"
            )

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "SUBSCRIPTION_SCHEMA_VERSION",
    "SUBSCRIPTION_STATUSES",
    "HEALTH_STATUSES",
    "make_demo_subscription_ledger",
    "analyze_subscriptions",
    "render_subscriptions_terminal",
    "render_subscriptions_markdown",
]
