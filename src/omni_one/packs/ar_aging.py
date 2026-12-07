"""
B2B Wholesale Accounts Receivable Aging, DSO & ASC 326 CECL Credit Shield (`ar_aging-1.0`).
===========================================================================================
Pure deterministic, stdlib-only, offline, $0 exact-`Decimal` integer-cent B2B wholesale
AR aging, Days Sales Outstanding (DSO), ASC 326 CECL bad-debt allowance, and automated
credit-hold shield for DTC brands expanding into wholesale / retail accounts (`NET30`/`NET60`).

Computes exact `decimal.Decimal` integer-cent (`ROUND_HALF_UP`) receivable accounting:
  1. Exact per-invoice open balance & GAAP aging bucket classification:
       open_cents = max(0, amount_cents - paid_cents)
       days_past_due = (as_of_date - due_date).days
       - <= 0       -> CURRENT
       - 1..30      -> DAYS_1_30
       - 31..60     -> DAYS_31_60
       - 61..90     -> DAYS_61_90
       - > 90       -> DAYS_OVER_90
     Fully paid invoices (`open_cents == 0`) are cleanly excluded from open AR while
     preserving `paid_invoice_count`.
  2. Exact ASC 326 / CECL allowance per aging bucket (`ROUND_HALF_UP`):
       allowance_cents = round(bucket_ar_cents * rate_pct / 100)
     with standard B2B reserve curve (`0.5%`, `2.0%`, `8.0%`, `25.0%`, `65.0%`).
  3. Strict 0c mathematical conservation verified and asserted on every run:
       - sum(b["amount_cents"] for b in buckets) == total_open_ar_cents
       - sum(a["open_ar_cents"] for a in accounts) == total_open_ar_cents
         (`ar_conservation_verified: True`, `0c` drift)
       - sum(b["cecl_allowance_cents"] for b in buckets) == bad_debt_allowance_cents
       - net_realizable_ar_cents == total_open_ar_cents - bad_debt_allowance_cents
         (`allowance_conservation_verified: True`, `0c` drift)
  4. Working-capital KPIs & automated B2B Credit Shield:
       - DSO (`(total_open_ar_cents * period_days) / period_credit_sales_cents`, 1dp,
         safe `None` when `period_credit_sales_cents == 0`)
       - Past-due AR (`cents`, `usd`, `%`), weighted average days past due (1dp), and
         `2/10 NET 30` annualized discount benchmark (`36.73% APR`)
       - Per-account credit enforcement (`CREDIT_HOLD`, `OVER_LIMIT`, `PAST_DUE_STOP`,
         `WATCH`, `HEALTHY`), utilization %, and `max_days_past_due`
       - Prioritized `collections_queue` (`FINAL_DEMAND_HOLD` >90d, `FIRM_NOTICE` 31-90d,
         `FRIENDLY_REMINDER` 1-30d) with actionable draft outreach and `[ar:row]` citations
  5. Crisp monospace Terminal & pipe-safe GitHub-flavored Markdown renderers.

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`): zero float drift.
- Pure sidecar: NEVER mutates caller `ledger_data`, `accounts`, `invoices`, or `report`.
- Strict input validation: rejects `NaN`, `Inf`, `bool`, negative amounts, invalid dates,
  non-positive `period_days`, and malformed container types.
- Zero third-party dependencies (Python stdlib only), zero LLM arithmetic, offline, $0,
  Python 3.10-3.12 compatible.
"""
from __future__ import annotations

import math
import random
import re
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

AR_AGING_SCHEMA_VERSION = "ar_aging-1.0"

AGING_BUCKETS: tuple[str, ...] = (
    "CURRENT",
    "DAYS_1_30",
    "DAYS_31_60",
    "DAYS_61_90",
    "DAYS_OVER_90",
)

CECL_RESERVE_RATES_PCT: dict[str, Decimal] = {
    "CURRENT": Decimal("0.5"),
    "DAYS_1_30": Decimal("2.0"),
    "DAYS_31_60": Decimal("8.0"),
    "DAYS_61_90": Decimal("25.0"),
    "DAYS_OVER_90": Decimal("65.0"),
}

ACCOUNT_STATUSES: tuple[str, ...] = (
    "CREDIT_HOLD",
    "OVER_LIMIT",
    "PAST_DUE_STOP",
    "WATCH",
    "HEALTHY",
)

REPORT_STATUSES: tuple[str, ...] = (
    "NO_DATA",
    "CREDIT_RISK_ALERT",
    "COLLECTIONS_WATCH",
    "HEALTHY",
)

COLLECTION_STAGES: tuple[str, ...] = (
    "FINAL_DEMAND_HOLD",
    "FIRM_NOTICE",
    "FRIENDLY_REMINDER",
)

_ZERO = Decimal(0)
_ONE = Decimal(1)
_TENTH = Decimal("0.1")
_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)
_DEFAULT_SHOP = "our shop"
_DEFAULT_TERMS = "NET30"
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_NET_TERMS_RE = re.compile(r"NET[\s_-]*(\d+)", re.IGNORECASE)

# Exact annualized implied financing cost of offering 2/10 NET 30 early-pay terms:
# (2 / 98) * (360 / 20) * 100 = 36.7346938775... -> 36.73%
EARLY_PAY_2_10_NET_30_APR_PCT: float = float(
    ((Decimal("2") / Decimal("98")) * (Decimal("360") / Decimal("20")) * _HUNDRED).quantize(
        _CENT, rounding=ROUND_HALF_UP
    )
)

_BUCKET_LABELS: dict[str, str] = {
    "CURRENT": "Current (<= 0d)",
    "DAYS_1_30": "1-30 Days Past Due",
    "DAYS_31_60": "31-60 Days Past Due",
    "DAYS_61_90": "61-90 Days Past Due",
    "DAYS_OVER_90": "90+ Days Past Due",
}

_ACCOUNT_STATUS_RANK: dict[str, int] = {
    "CREDIT_HOLD": 0,
    "OVER_LIMIT": 1,
    "PAST_DUE_STOP": 2,
    "WATCH": 3,
    "HEALTHY": 4,
}

_BLOCKED_ACCOUNT_STATUSES: frozenset[str] = frozenset(
    {"CREDIT_HOLD", "OVER_LIMIT", "PAST_DUE_STOP"}
)


# ---------------------------------------------------------------------------
# Exact Decimal, Date, Validation & Text Sanitization Helpers
# ---------------------------------------------------------------------------


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _normalize_account_key(value: Any) -> str:
    return _clean_single_line(value).upper()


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
        dec = Decimal(str(value))
    else:
        raw = str(value).strip().replace(",", "")
        if raw.startswith("$"):
            raw = raw[1:].strip()
        elif raw.startswith("-$"):
            raw = "-" + raw[2:].strip()
        elif raw.startswith("+$"):
            raw = raw[2:].strip()
        if not raw:
            raise ValueError(f"{name} must be a finite number, got {value!r}")
        try:
            dec = Decimal(raw)
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"{name} must be a finite number, got {value!r}") from exc
    if not dec.is_finite():
        raise ValueError(f"{name} must be finite, got {value!r}")
    return dec


def _parse_nonneg_int(value: Any, name: str, *, min_value: int = 0) -> int:
    """Strictly parse a finite whole integer >= `min_value`, rejecting bool/NaN/Inf/fractional."""
    dec = _parse_strict_decimal(value, name)
    if dec != dec.to_integral_value():
        raise ValueError(f"{name} must be an integer, got {value!r}")
    val = int(dec)
    if val < min_value:
        raise ValueError(f"{name} must be >= {min_value}, got {value!r}")
    return val


def _quantize_cent(value: Decimal) -> Decimal:
    q = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    return _ZERO if q == _ZERO else q


def _to_cents(value: Decimal) -> int:
    return int(_quantize_cent(value) * _HUNDRED)


def _cents_to_usd(cents: int) -> float:
    if cents == 0:
        return 0.0
    return float(Decimal(cents) / _HUNDRED)


def _dec_to_float_1dp(value: Decimal) -> float:
    q = value.quantize(_TENTH, rounding=ROUND_HALF_UP)
    return 0.0 if q == _ZERO else float(q)


def _dec_to_float_2dp(value: Decimal) -> float:
    q = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    return 0.0 if q == _ZERO else float(q)


def _fmt_usd(cents: int, *, signed: bool = False) -> str:
    abs_val = abs(Decimal(cents)) / _HUNDRED
    if signed:
        prefix = "+" if cents >= 0 else "-"
        return f"{prefix}${abs_val:,.2f}"
    prefix = "-" if cents < 0 else ""
    return f"{prefix}${abs_val:,.2f}"


def _fmt_pct(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "N/A"
    return f"{value:.2f}%"


def _fmt_days(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "N/A"
    return f"{value:.1f}d"


def _cents_field(mapping: dict[str, Any], cents_key: str, usd_key: str) -> int:
    """Lenient cent extractor used exclusively by display renderers."""
    raw_cents = mapping.get(cents_key)
    if isinstance(raw_cents, int) and not isinstance(raw_cents, bool):
        return raw_cents
    raw_usd = mapping.get(usd_key, 0.0)
    try:
        return _to_cents(_parse_strict_decimal(raw_usd, usd_key))
    except ValueError:
        return 0


def _float_field(mapping: dict[str, Any], key: str) -> float | None:
    """Lenient finite float extractor used exclusively by display renderers."""
    raw = mapping.get(key)
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float, Decimal)):
        num = float(raw)
        return num if math.isfinite(num) else None
    return None


def _parse_nonneg_money_cents(
    row: dict[str, Any],
    *,
    usd_key: str,
    cents_key: str,
    context: str,
    required: bool = False,
    default_cents: int = 0,
) -> int:
    """Strictly parse a non-negative monetary amount into exact integer cents."""
    if usd_key in row and row[usd_key] is not None:
        dec = _parse_strict_decimal(row[usd_key], f"{context}.{usd_key}")
        if dec < _ZERO:
            raise ValueError(f"{context}.{usd_key} must be >= 0, got {row[usd_key]!r}")
        return _to_cents(dec)
    if cents_key in row and row[cents_key] is not None:
        return _parse_nonneg_int(row[cents_key], f"{context}.{cents_key}", min_value=0)
    if required:
        raise ValueError(f"{context} requires '{usd_key}' or '{cents_key}'")
    return default_cents


def _parse_iso_date(value: Any, name: str) -> date:
    """Strictly parse a calendar ISO date `'YYYY-MM-DD'`, rejecting malformed/impossible dates."""
    if value is None or isinstance(value, bool):
        raise ValueError(f"{name} must be an ISO date string 'YYYY-MM-DD', got {value!r}")
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise ValueError(f"{name} must be an ISO date string 'YYYY-MM-DD', got {value!r}")
    raw = value.strip()
    if not _ISO_DATE_RE.match(raw):
        raise ValueError(f"{name} must be a valid ISO date 'YYYY-MM-DD', got {value!r}")
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be a valid calendar date 'YYYY-MM-DD', got {value!r}") from exc


def _parse_terms_days(terms: str) -> int | None:
    cleaned = _clean_single_line(terms).upper()
    if not cleaned:
        return None
    if cleaned in {"DUE ON RECEIPT", "DUE_ON_RECEIPT", "COD", "CIA", "PREPAID"}:
        return 0
    match = _NET_TERMS_RE.search(cleaned)
    if match:
        return int(match.group(1))
    return None


def _classify_aging_bucket(days_past_due: int) -> str:
    """Classify an open invoice into its exact GAAP AR aging bucket."""
    if days_past_due <= 0:
        return "CURRENT"
    if days_past_due <= 30:
        return "DAYS_1_30"
    if days_past_due <= 60:
        return "DAYS_31_60"
    if days_past_due <= 90:
        return "DAYS_61_90"
    return "DAYS_OVER_90"


def _classify_collection_stage(days_past_due: int) -> str:
    """Map past-due days (`> 0`) to collections escalation stage."""
    if days_past_due > 90:
        return "FINAL_DEMAND_HOLD"
    if days_past_due >= 31:
        return "FIRM_NOTICE"
    return "FRIENDLY_REMINDER"


def _build_draft_action(
    *,
    stage: str,
    invoice_id: str,
    account_id: str,
    account_name: str,
    account_status: str,
    open_cents: int,
    days_past_due: int,
) -> str:
    bal_str = _fmt_usd(open_cents)
    if stage == "FINAL_DEMAND_HOLD":
        return _clean_single_line(
            f"Enforce CREDIT_HOLD on {account_id} ({account_name}); issue 7-day final demand "
            f"for {invoice_id} ({bal_str}, {days_past_due}d past due) and prep third-party collections."
        )
    if stage == "FIRM_NOTICE":
        hold_note = (
            " while holding new shipments until remittance clears"
            if account_status in _BLOCKED_ACCOUNT_STATUSES
            else " and require ACH/wire ETA before next PO release"
        )
        return _clean_single_line(
            f"Send firm past-due notice to {account_name} AP lead for {invoice_id} "
            f"({bal_str}, {days_past_due}d past due){hold_note}."
        )
    limit_note = (
        f" (account {account_status}: require paydown below limit prior to releasing new orders)"
        if account_status == "OVER_LIMIT"
        else ""
    )
    return _clean_single_line(
        f"Send friendly payment reminder with PDF invoice {invoice_id} ({bal_str}, "
        f"{days_past_due}d past due) and ACH instructions to {account_name} AP{limit_note}."
    )


def _classify_account_status(
    *,
    open_ar_cents: int,
    credit_limit_cents: int,
    max_days_past_due: int,
    manual_credit_hold: bool,
) -> tuple[str, str | None, str]:
    """Classify per-account credit shield status, hold reason, and recommended action."""
    is_over_limit = credit_limit_cents > 0 and open_ar_cents > credit_limit_cents
    is_watch_util = credit_limit_cents > 0 and (open_ar_cents * 100 >= credit_limit_cents * 80)

    if manual_credit_hold or max_days_past_due > 90 or (is_over_limit and max_days_past_due > 60):
        reasons: list[str] = []
        if manual_credit_hold:
            reasons.append("manual credit hold active")
        if max_days_past_due > 90:
            reasons.append(f"invoice {max_days_past_due}d past due (>90d threshold)")
        if is_over_limit:
            over_c = open_ar_cents - credit_limit_cents
            reasons.append(f"over credit limit by {_fmt_usd(over_c)}")
        reason_str = "; ".join(reasons)
        action = (
            f"Block all new wholesale shipments immediately ({reason_str}); "
            "require full past-due cure and CFO sign-off before reopening credit terms."
        )
        return "CREDIT_HOLD", reason_str, action

    if is_over_limit:
        over_c = open_ar_cents - credit_limit_cents
        util_pct = _dec_to_float_2dp(
            (Decimal(open_ar_cents) * _HUNDRED) / Decimal(credit_limit_cents)
        )
        reason_str = (
            f"open AR {_fmt_usd(open_ar_cents)} exceeds {_fmt_usd(credit_limit_cents)} "
            f"credit limit by {_fmt_usd(over_c)} ({util_pct:.2f}% utilization)"
        )
        action = (
            f"Hold pending POs until account pays down at least {_fmt_usd(over_c)} "
            "or approves a documented credit-limit review."
        )
        return "OVER_LIMIT", reason_str, action

    if max_days_past_due > 60:
        reason_str = f"oldest open invoice is {max_days_past_due}d past due (61-90d stop band)"
        action = (
            "Pause new fulfillment shipments; escalate to buyer AP manager for confirmed "
            "ACH/wire settlement within 5 business days."
        )
        return "PAST_DUE_STOP", reason_str, action

    if max_days_past_due > 30 or is_watch_util:
        watch_reasons: list[str] = []
        if max_days_past_due > 30:
            watch_reasons.append(f"{max_days_past_due}d past due (31-60d band)")
        if is_watch_util:
            util_pct = _dec_to_float_2dp(
                (Decimal(open_ar_cents) * _HUNDRED) / Decimal(credit_limit_cents)
            )
            watch_reasons.append(f"{util_pct:.2f}% credit utilization (>=80%)")
        reason_str = "; ".join(watch_reasons)
        action = (
            f"Place on collections watch ({reason_str}); confirm upcoming payment date "
            "prior to approving large replenishment orders."
        )
        return "WATCH", reason_str, action

    if max_days_past_due > 0:
        action = (
            f"Keep credit line open; send routine reminder for {max_days_past_due}d past-due balance."
        )
    else:
        action = "Credit line in good standing; auto-approve orders within available limit."
    return "HEALTHY", None, action


# ---------------------------------------------------------------------------
# Deterministic Golden Demo B2B Wholesale AR Ledger Generator
# ---------------------------------------------------------------------------


def make_demo_ar_ledger(
    seed: int = 42,
    shop: str = "our shop",
) -> dict[str, Any]:
    """Build a deterministic B2B wholesale AR ledger across 6 accounts & 10 open invoices.

    As of `2026-11-15` (`period_credit_sales_usd = $48,000.00`, `period_days = 30`),
    spans all 5 GAAP aging buckets (`CURRENT`, `DAYS_1_30`, `DAYS_31_60`, `DAYS_61_90`,
    `DAYS_OVER_90`) and all 5 account credit states:
      - `ACC-NORTHSTAR` (`Northstar Mercantile`, `$20,000` limit): `HEALTHY` (2 current invoices)
      - `ACC-COASTAL` (`Coastal Boutique Group`, `$15,000` limit): `HEALTHY` (1 current invoice)
      - `ACC-HARBOR` (`Harbor & Pine Goods`, `$12,000` limit): `OVER_LIMIT` (`115.00%` utilization)
      - `ACC-CEDAR` (`Cedar Grove Home`, `$10,000` limit): `WATCH` (`45d` past due, `83.50%` util)
      - `ACC-SUMMIT` (`Summit Outdoor Supply`, `$14,000` limit): `PAST_DUE_STOP` (`75d` past due)
      - `ACC-METRO` (`Metro Market Collective`, `$10,000` limit): `CREDIT_HOLD` (`108d` past due)

    Alternate integer seeds apply bounded deterministic jitter while preserving every
    aging bucket and credit-shield scenario.
    """
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError(f"seed must be an integer, got {seed!r}")

    resolved_shop = _clean_single_line(shop) or _DEFAULT_SHOP

    if seed == 42:
        period_sales_c = 4_800_000
        # 10 open invoices (cents: amount, paid)
        inv101_amt_c, inv101_paid_c = 640_000, 0
        inv102_amt_c, inv102_paid_c = 485_000, 0
        inv103_amt_c, inv103_paid_c = 540_000, 0
        inv104_amt_c, inv104_paid_c = 860_000, 0
        inv105_amt_c, inv105_paid_c = 520_000, 0
        inv106_amt_c, inv106_paid_c = 410_000, 0
        inv107_amt_c, inv107_paid_c = 475_000, 50_000
        inv108_amt_c, inv108_paid_c = 360_000, 0
        inv109_amt_c, inv109_paid_c = 520_000, 40_000
        inv110_amt_c, inv110_paid_c = 460_000, 0
    else:
        rng = random.Random(seed)
        period_sales_c = 4_800_000 + rng.randint(-600_000, 900_000)

        # Keep Northstar (<80% of $20k) and Coastal (<80% of $15k) cleanly HEALTHY
        inv101_amt_c, inv101_paid_c = 640_000 + rng.randint(-80_000, 120_000), 0
        inv102_amt_c, inv102_paid_c = 485_000 + rng.randint(-60_000, 90_000), 0
        inv103_amt_c, inv103_paid_c = 540_000 + rng.randint(-90_000, 150_000), 0

        # Keep Harbor > $12,000 limit -> OVER_LIMIT
        inv104_amt_c, inv104_paid_c = 860_000 + rng.randint(-40_000, 120_000), 0
        inv105_amt_c, inv105_paid_c = 520_000 + rng.randint(-30_000, 90_000), 0

        # Keep Cedar between $8,000 and $10,000 open -> WATCH (31-60d + >=80% util)
        inv106_amt_c, inv106_paid_c = 410_000 + rng.randint(-20_000, 40_000), 0
        inv107_amt_c = 475_000 + rng.randint(-20_000, 50_000)
        inv107_paid_c = 50_000 + rng.randint(-10_000, 15_000)

        # Keep Summit <= $14,000 limit -> PAST_DUE_STOP (61-90d)
        inv108_amt_c, inv108_paid_c = 360_000 + rng.randint(-50_000, 80_000), 0
        inv109_amt_c = 520_000 + rng.randint(-60_000, 100_000)
        inv109_paid_c = 40_000 + rng.randint(-10_000, 20_000)

        # Keep Metro <= $10,000 limit -> CREDIT_HOLD (>90d)
        inv110_amt_c, inv110_paid_c = 460_000 + rng.randint(-70_000, 120_000), 0

    accounts: list[dict[str, Any]] = [
        {
            "account_id": "ACC-NORTHSTAR",
            "account_name": "Northstar Mercantile",
            "credit_limit_usd": 20000.0,
            "terms": "NET30",
        },
        {
            "account_id": "ACC-HARBOR",
            "account_name": "Harbor & Pine Goods",
            "credit_limit_usd": 12000.0,
            "terms": "NET30",
        },
        {
            "account_id": "ACC-SUMMIT",
            "account_name": "Summit Outdoor Supply",
            "credit_limit_usd": 14000.0,
            "terms": "NET60",
        },
        {
            "account_id": "ACC-CEDAR",
            "account_name": "Cedar Grove Home",
            "credit_limit_usd": 10000.0,
            "terms": "NET30",
        },
        {
            "account_id": "ACC-METRO",
            "account_name": "Metro Market Collective",
            "credit_limit_usd": 10000.0,
            "terms": "NET60",
        },
        {
            "account_id": "ACC-COASTAL",
            "account_name": "Coastal Boutique Group",
            "credit_limit_usd": 15000.0,
            "terms": "NET30",
        },
    ]

    invoices: list[dict[str, Any]] = [
        {
            "invoice_id": "INV-2026-101",
            "account_id": "ACC-NORTHSTAR",
            "account_name": "Northstar Mercantile",
            "issue_date": "2026-11-05",
            "due_date": "2026-12-05",
            "terms": "NET30",
            "amount_usd": _cents_to_usd(inv101_amt_c),
            "paid_usd": _cents_to_usd(inv101_paid_c),
            "citation": "[ar:2]",
        },
        {
            "invoice_id": "INV-2026-102",
            "account_id": "ACC-NORTHSTAR",
            "account_name": "Northstar Mercantile",
            "issue_date": "2026-10-29",
            "due_date": "2026-11-28",
            "terms": "NET30",
            "amount_usd": _cents_to_usd(inv102_amt_c),
            "paid_usd": _cents_to_usd(inv102_paid_c),
            "citation": "[ar:3]",
        },
        {
            "invoice_id": "INV-2026-103",
            "account_id": "ACC-COASTAL",
            "account_name": "Coastal Boutique Group",
            "issue_date": "2026-11-10",
            "due_date": "2026-12-10",
            "terms": "NET30",
            "amount_usd": _cents_to_usd(inv103_amt_c),
            "paid_usd": _cents_to_usd(inv103_paid_c),
            "citation": "[ar:4]",
        },
        {
            "invoice_id": "INV-2026-104",
            "account_id": "ACC-HARBOR",
            "account_name": "Harbor & Pine Goods",
            "issue_date": "2026-10-31",
            "due_date": "2026-11-30",
            "terms": "NET30",
            "amount_usd": _cents_to_usd(inv104_amt_c),
            "paid_usd": _cents_to_usd(inv104_paid_c),
            "citation": "[ar:5]",
        },
        {
            "invoice_id": "INV-2026-105",
            "account_id": "ACC-HARBOR",
            "account_name": "Harbor & Pine Goods",
            "issue_date": "2026-09-28",
            "due_date": "2026-10-28",
            "terms": "NET30",
            "amount_usd": _cents_to_usd(inv105_amt_c),
            "paid_usd": _cents_to_usd(inv105_paid_c),
            "citation": "[ar:6]",
        },
        {
            "invoice_id": "INV-2026-106",
            "account_id": "ACC-CEDAR",
            "account_name": "Cedar Grove Home",
            "issue_date": "2026-11-02",
            "due_date": "2026-12-02",
            "terms": "NET30",
            "amount_usd": _cents_to_usd(inv106_amt_c),
            "paid_usd": _cents_to_usd(inv106_paid_c),
            "citation": "[ar:7]",
        },
        {
            "invoice_id": "INV-2026-107",
            "account_id": "ACC-CEDAR",
            "account_name": "Cedar Grove Home",
            "issue_date": "2026-09-01",
            "due_date": "2026-10-01",
            "terms": "NET30",
            "amount_usd": _cents_to_usd(inv107_amt_c),
            "paid_usd": _cents_to_usd(inv107_paid_c),
            "citation": "[ar:8]",
        },
        {
            "invoice_id": "INV-2026-108",
            "account_id": "ACC-SUMMIT",
            "account_name": "Summit Outdoor Supply",
            "issue_date": "2026-09-04",
            "due_date": "2026-11-03",
            "terms": "NET60",
            "amount_usd": _cents_to_usd(inv108_amt_c),
            "paid_usd": _cents_to_usd(inv108_paid_c),
            "citation": "[ar:9]",
        },
        {
            "invoice_id": "INV-2026-109",
            "account_id": "ACC-SUMMIT",
            "account_name": "Summit Outdoor Supply",
            "issue_date": "2026-07-03",
            "due_date": "2026-09-01",
            "terms": "NET60",
            "amount_usd": _cents_to_usd(inv109_amt_c),
            "paid_usd": _cents_to_usd(inv109_paid_c),
            "citation": "[ar:10]",
        },
        {
            "invoice_id": "INV-2026-110",
            "account_id": "ACC-METRO",
            "account_name": "Metro Market Collective",
            "issue_date": "2026-05-31",
            "due_date": "2026-07-30",
            "terms": "NET60",
            "amount_usd": _cents_to_usd(inv110_amt_c),
            "paid_usd": _cents_to_usd(inv110_paid_c),
            "citation": "[ar:11]",
        },
    ]

    return {
        "shop": resolved_shop,
        "as_of_date": "2026-11-15",
        "period_credit_sales_usd": _cents_to_usd(period_sales_c),
        "period_days": 30,
        "accounts": accounts,
        "invoices": invoices,
    }


# ---------------------------------------------------------------------------
# Input Extraction & Core B2B AR Aging / CECL / Credit Shield Engine
# ---------------------------------------------------------------------------


def _extract_ledger_inputs(
    ledger_data: dict[str, Any] | list[dict[str, Any]],
) -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    dict[str, Any],
]:
    """Validate and extract `(account_rows, invoice_rows, meta)` without mutating inputs."""
    if isinstance(ledger_data, dict):
        raw_accounts = ledger_data.get("accounts")
        if raw_accounts is None:
            account_seq: list[Any] = []
        elif isinstance(raw_accounts, (list, tuple)):
            account_seq = list(raw_accounts)
        else:
            raise ValueError(
                f"ledger_data.accounts must be a list of account dicts, got {type(raw_accounts).__name__}"
            )

        raw_invoices = ledger_data.get("invoices")
        if raw_invoices is None:
            invoice_seq: list[Any] = []
        elif isinstance(raw_invoices, (list, tuple)):
            invoice_seq = list(raw_invoices)
        else:
            raise ValueError(
                f"ledger_data.invoices must be a list of invoice dicts, got {type(raw_invoices).__name__}"
            )
        meta = ledger_data
    elif isinstance(ledger_data, (list, tuple)):
        account_seq = []
        invoice_seq = list(ledger_data)
        meta = {}
    else:
        raise ValueError(
            "ledger_data must be a dict containing 'invoices'/'accounts' or a flat list of invoice dicts, "
            f"got {type(ledger_data).__name__}"
        )

    account_rows: list[dict[str, Any]] = []
    for idx, item in enumerate(account_seq):
        if not isinstance(item, dict):
            raise ValueError(f"accounts[{idx}] must be a dict, got {type(item).__name__}")
        account_rows.append(item)

    invoice_rows: list[dict[str, Any]] = []
    for idx, item in enumerate(invoice_seq):
        if not isinstance(item, dict):
            raise ValueError(f"invoices[{idx}] must be a dict, got {type(item).__name__}")
        invoice_rows.append(item)

    return account_rows, invoice_rows, meta


def audit_ar_aging(
    ledger_data: dict[str, Any] | list[dict[str, Any]],
    *,
    as_of_date: str | None = None,
    period_credit_sales_usd: float | None = None,
    period_days: int = 30,
    shop: str = "our shop",
) -> dict[str, Any]:
    """Audit B2B wholesale AR aging, DSO, ASC 326 CECL allowance, and credit holds.

    Pure sidecar: accepts either a structured ledger dict
    `{"as_of_date": ..., "accounts": [...], "invoices": [...]}` or a flat `list[dict]`
    of invoices, and NEVER mutates caller inputs.
    """
    account_rows, invoice_rows, meta = _extract_ledger_inputs(ledger_data)

    # 1. Resolve shop, as_of_date, period_days, and period_credit_sales_cents
    inferred_shop = _clean_single_line(meta.get("shop")) if isinstance(meta.get("shop"), str) else ""
    if not inferred_shop and invoice_rows and isinstance(invoice_rows[0].get("shop"), str):
        inferred_shop = _clean_single_line(invoice_rows[0].get("shop"))
    clean_shop_arg = _clean_single_line(shop)
    if clean_shop_arg and clean_shop_arg != _DEFAULT_SHOP:
        resolved_shop = clean_shop_arg
    elif inferred_shop:
        resolved_shop = inferred_shop
    else:
        resolved_shop = clean_shop_arg or _DEFAULT_SHOP

    if as_of_date is not None:
        as_of = _parse_iso_date(as_of_date, "as_of_date")
    elif "as_of_date" in meta and meta["as_of_date"] is not None:
        as_of = _parse_iso_date(meta["as_of_date"], "ledger_data.as_of_date")
    else:
        as_of = datetime.now(timezone.utc).date()

    validated_arg_period_days = _parse_nonneg_int(period_days, "period_days", min_value=1)
    if "period_days" in meta and meta["period_days"] is not None:
        validated_meta_period_days = _parse_nonneg_int(
            meta["period_days"], "ledger_data.period_days", min_value=1
        )
        resolved_period_days = (
            validated_arg_period_days
            if validated_arg_period_days != 30
            else validated_meta_period_days
        )
    else:
        resolved_period_days = validated_arg_period_days

    if period_credit_sales_usd is not None:
        sales_dec = _parse_strict_decimal(period_credit_sales_usd, "period_credit_sales_usd")
        if sales_dec < _ZERO:
            raise ValueError(
                f"period_credit_sales_usd must be >= 0, got {period_credit_sales_usd!r}"
            )
        period_credit_sales_c = _to_cents(sales_dec)
    elif meta:
        period_credit_sales_c = _parse_nonneg_money_cents(
            meta,
            usd_key="period_credit_sales_usd",
            cents_key="period_credit_sales_cents",
            context="ledger_data",
            required=False,
            default_cents=0,
        )
    else:
        period_credit_sales_c = 0

    # 2. Register accounts (preserving exact master data, checking duplicates)
    acct_registry: dict[str, dict[str, Any]] = {}
    for idx, row in enumerate(account_rows):
        ctx = f"accounts[{idx}]"
        raw_id = _clean_single_line(row.get("account_id") or "")
        account_id = raw_id or f"ACC-{idx + 1:03d}"
        acct_key = _normalize_account_key(account_id)
        if acct_key in acct_registry:
            raise ValueError(f"Duplicate account_id in accounts: {account_id!r}")
        account_name = _clean_single_line(row.get("account_name") or "") or account_id
        terms = _clean_single_line(row.get("terms") or "") or _DEFAULT_TERMS
        credit_limit_c = _parse_nonneg_money_cents(
            row,
            usd_key="credit_limit_usd",
            cents_key="credit_limit_cents",
            context=ctx,
            required=False,
            default_cents=0,
        )
        raw_hold = row.get("credit_hold", False)
        if raw_hold is None:
            manual_hold = False
        elif isinstance(raw_hold, bool):
            manual_hold = raw_hold
        else:
            raise ValueError(f"{ctx}.credit_hold must be a bool, got {raw_hold!r}")

        acct_registry[acct_key] = {
            "account_id": account_id,
            "account_name": account_name,
            "terms": terms,
            "credit_limit_cents": credit_limit_c,
            "manual_credit_hold": manual_hold,
            "open_ar_cents": 0,
            "current_ar_cents": 0,
            "past_due_cents": 0,
            "open_invoice_count": 0,
            "paid_invoice_count": 0,
            "max_days_past_due": 0,
            "aging_buckets_cents": {b: 0 for b in AGING_BUCKETS},
        }

    # 3. Parse, validate, and bucket all invoices
    bucket_ar_cents: dict[str, int] = {b: 0 for b in AGING_BUCKETS}
    bucket_invoice_counts: dict[str, int] = {b: 0 for b in AGING_BUCKETS}
    open_invoices: list[dict[str, Any]] = []
    paid_invoice_count = 0
    total_invoice_count = len(invoice_rows)

    for idx, row in enumerate(invoice_rows):
        ctx = f"invoices[{idx}]"
        invoice_id = _clean_single_line(row.get("invoice_id") or "") or f"INV-{idx + 1:03d}"
        raw_acct_id = _clean_single_line(row.get("account_id") or "")
        raw_acct_name = _clean_single_line(row.get("account_name") or "")
        account_id = raw_acct_id or raw_acct_name or f"ACC-{idx + 1:03d}"
        acct_key = _normalize_account_key(account_id)

        if acct_key not in acct_registry:
            inv_limit_c = _parse_nonneg_money_cents(
                row,
                usd_key="credit_limit_usd",
                cents_key="credit_limit_cents",
                context=ctx,
                required=False,
                default_cents=0,
            )
            raw_inv_hold = row.get("credit_hold", False)
            if raw_inv_hold is None:
                inv_manual_hold = False
            elif isinstance(raw_inv_hold, bool):
                inv_manual_hold = raw_inv_hold
            else:
                raise ValueError(f"{ctx}.credit_hold must be a bool, got {raw_inv_hold!r}")
            acct_registry[acct_key] = {
                "account_id": account_id,
                "account_name": raw_acct_name or account_id,
                "terms": _clean_single_line(row.get("terms") or "") or _DEFAULT_TERMS,
                "credit_limit_cents": inv_limit_c,
                "manual_credit_hold": inv_manual_hold,
                "open_ar_cents": 0,
                "current_ar_cents": 0,
                "past_due_cents": 0,
                "open_invoice_count": 0,
                "paid_invoice_count": 0,
                "max_days_past_due": 0,
                "aging_buckets_cents": {b: 0 for b in AGING_BUCKETS},
            }
        else:
            # Allow flat-list style credit_limit on invoice if account registry had none set
            if acct_registry[acct_key]["credit_limit_cents"] == 0 and (
                row.get("credit_limit_usd") is not None or row.get("credit_limit_cents") is not None
            ):
                acct_registry[acct_key]["credit_limit_cents"] = _parse_nonneg_money_cents(
                    row,
                    usd_key="credit_limit_usd",
                    cents_key="credit_limit_cents",
                    context=ctx,
                    required=False,
                    default_cents=0,
                )

        acct_entry = acct_registry[acct_key]
        resolved_acct_id = str(acct_entry["account_id"])
        resolved_acct_name = raw_acct_name or str(acct_entry["account_name"])
        terms = _clean_single_line(row.get("terms") or "") or str(acct_entry["terms"])

        issue_dt: date | None = None
        if "issue_date" in row and row["issue_date"] is not None:
            raw_issue = row["issue_date"]
            if not (isinstance(raw_issue, str) and not raw_issue.strip()):
                issue_dt = _parse_iso_date(raw_issue, f"{ctx}.issue_date")

        if "due_date" in row and row["due_date"] is not None:
            due_dt = _parse_iso_date(row["due_date"], f"{ctx}.due_date")
        elif issue_dt is not None:
            net_days = _parse_terms_days(terms)
            if net_days is None:
                raise ValueError(
                    f"{ctx}.due_date is required when terms ({terms!r}) do not specify net days"
                )
            due_dt = issue_dt + timedelta(days=net_days)
        else:
            raise ValueError(f"{ctx}.due_date is required")

        amount_c = _parse_nonneg_money_cents(
            row,
            usd_key="amount_usd",
            cents_key="amount_cents",
            context=ctx,
            required=True,
        )
        paid_c = _parse_nonneg_money_cents(
            row,
            usd_key="paid_usd",
            cents_key="paid_cents",
            context=ctx,
            required=False,
            default_cents=0,
        )
        open_c = max(0, amount_c - paid_c)
        citation = _clean_single_line(row.get("citation") or "") or f"[ar:{idx + 2}]"

        if open_c == 0:
            paid_invoice_count += 1
            acct_entry["paid_invoice_count"] += 1
            continue

        days_past_due = (as_of - due_dt).days
        bucket = _classify_aging_bucket(days_past_due)
        is_past_due = days_past_due > 0

        bucket_ar_cents[bucket] += open_c
        bucket_invoice_counts[bucket] += 1

        acct_entry["open_ar_cents"] += open_c
        acct_entry["open_invoice_count"] += 1
        acct_entry["aging_buckets_cents"][bucket] += open_c
        if is_past_due:
            acct_entry["past_due_cents"] += open_c
            if days_past_due > acct_entry["max_days_past_due"]:
                acct_entry["max_days_past_due"] = days_past_due
        else:
            acct_entry["current_ar_cents"] += open_c

        open_invoices.append(
            {
                "invoice_id": invoice_id,
                "account_id": resolved_acct_id,
                "account_name": resolved_acct_name,
                "issue_date": issue_dt.isoformat() if issue_dt is not None else "",
                "due_date": due_dt.isoformat(),
                "terms": terms,
                "amount_cents": amount_c,
                "amount_usd": _cents_to_usd(amount_c),
                "paid_cents": paid_c,
                "paid_usd": _cents_to_usd(paid_c),
                "open_cents": open_c,
                "open_usd": _cents_to_usd(open_c),
                "days_past_due": days_past_due,
                "aging_bucket": bucket,
                "is_past_due": is_past_due,
                "citation": citation,
            }
        )

    # Deterministic invoice ordering: oldest past-due first, then largest balance
    open_invoices.sort(
        key=lambda inv: (
            -int(inv["days_past_due"]),
            -int(inv["open_cents"]),
            str(inv["invoice_id"]),
            str(inv["account_id"]),
        )
    )

    # 4. Aggregate totals & exact ASC 326 CECL allowance per bucket
    open_invoice_count = len(open_invoices)
    total_open_ar_c = sum(int(inv["open_cents"]) for inv in open_invoices)
    current_ar_c = bucket_ar_cents["CURRENT"]
    past_due_c = total_open_ar_c - current_ar_c

    bucket_rows: list[dict[str, Any]] = []
    for bucket_key in AGING_BUCKETS:
        b_ar_c = bucket_ar_cents[bucket_key]
        b_cnt = bucket_invoice_counts[bucket_key]
        rate_pct = CECL_RESERVE_RATES_PCT[bucket_key]
        allowance_c = int(
            ((Decimal(b_ar_c) * rate_pct) / _HUNDRED).quantize(_ONE, rounding=ROUND_HALF_UP)
        )
        net_c = b_ar_c - allowance_c
        share_pct = (
            _dec_to_float_2dp((Decimal(b_ar_c) * _HUNDRED) / Decimal(total_open_ar_c))
            if total_open_ar_c > 0
            else 0.0
        )
        bucket_rows.append(
            {
                "bucket": bucket_key,
                "label": _BUCKET_LABELS[bucket_key],
                "invoice_count": b_cnt,
                "amount_cents": b_ar_c,
                "amount_usd": _cents_to_usd(b_ar_c),
                "share_of_ar_pct": share_pct,
                "cecl_rate_pct": float(rate_pct),
                "cecl_allowance_cents": allowance_c,
                "cecl_allowance_usd": _cents_to_usd(allowance_c),
                "net_realizable_cents": net_c,
                "net_realizable_usd": _cents_to_usd(net_c),
            }
        )

    bad_debt_allowance_c = sum(int(b["cecl_allowance_cents"]) for b in bucket_rows)
    net_realizable_ar_c = total_open_ar_c - bad_debt_allowance_c

    # 5. Per-account credit shield evaluation
    account_rollups: list[dict[str, Any]] = []
    acct_status_by_key: dict[str, str] = {}

    for acct_key, entry in acct_registry.items():
        open_ar_c = int(entry["open_ar_cents"])
        limit_c = int(entry["credit_limit_cents"])
        max_dpd = int(entry["max_days_past_due"])
        manual_hold = bool(entry["manual_credit_hold"])

        acct_status, hold_reason, rec_action = _classify_account_status(
            open_ar_cents=open_ar_c,
            credit_limit_cents=limit_c,
            max_days_past_due=max_dpd,
            manual_credit_hold=manual_hold,
        )
        acct_status_by_key[acct_key] = acct_status

        util_pct: float | None
        avail_c: int | None
        avail_usd: float | None
        over_limit_c: int
        if limit_c > 0:
            util_pct = _dec_to_float_2dp((Decimal(open_ar_c) * _HUNDRED) / Decimal(limit_c))
            avail_c = limit_c - open_ar_c
            avail_usd = _cents_to_usd(avail_c)
            over_limit_c = max(0, open_ar_c - limit_c)
        else:
            util_pct = None
            avail_c = None
            avail_usd = None
            over_limit_c = 0

        shield_hold = acct_status in _BLOCKED_ACCOUNT_STATUSES
        account_rollups.append(
            {
                "account_id": str(entry["account_id"]),
                "account_name": str(entry["account_name"]),
                "terms": str(entry["terms"]),
                "status": acct_status,
                "credit_shield_hold": shield_hold,
                "manual_credit_hold": manual_hold,
                "credit_limit_cents": limit_c,
                "credit_limit_usd": _cents_to_usd(limit_c),
                "open_ar_cents": open_ar_c,
                "open_ar_usd": _cents_to_usd(open_ar_c),
                "available_credit_cents": avail_c,
                "available_credit_usd": avail_usd,
                "over_limit_cents": over_limit_c,
                "over_limit_usd": _cents_to_usd(over_limit_c),
                "credit_utilization_pct": util_pct,
                "current_ar_cents": int(entry["current_ar_cents"]),
                "current_ar_usd": _cents_to_usd(int(entry["current_ar_cents"])),
                "past_due_cents": int(entry["past_due_cents"]),
                "past_due_usd": _cents_to_usd(int(entry["past_due_cents"])),
                "open_invoice_count": int(entry["open_invoice_count"]),
                "paid_invoice_count": int(entry["paid_invoice_count"]),
                "max_days_past_due": max_dpd,
                "aging_buckets_cents": dict(entry["aging_buckets_cents"]),
                "hold_reason": hold_reason,
                "recommended_action": _clean_single_line(rec_action),
            }
        )

    account_rollups.sort(
        key=lambda a: (
            _ACCOUNT_STATUS_RANK[str(a["status"])],
            -int(a["open_ar_cents"]),
            str(a["account_id"]),
        )
    )

    credit_holds: list[dict[str, Any]] = [
        {
            "account_id": a["account_id"],
            "account_name": a["account_name"],
            "status": a["status"],
            "open_ar_cents": a["open_ar_cents"],
            "open_ar_usd": a["open_ar_usd"],
            "credit_limit_cents": a["credit_limit_cents"],
            "credit_limit_usd": a["credit_limit_usd"],
            "credit_utilization_pct": a["credit_utilization_pct"],
            "max_days_past_due": a["max_days_past_due"],
            "reason": a["hold_reason"] or "",
            "action": a["recommended_action"],
        }
        for a in account_rollups
        if bool(a["credit_shield_hold"])
    ]

    # 6. Prioritized collections queue (past-due invoices sorted by descending DPD, open_cents)
    past_due_invoices = [inv for inv in open_invoices if bool(inv["is_past_due"])]
    past_due_invoices.sort(
        key=lambda inv: (
            -int(inv["days_past_due"]),
            -int(inv["open_cents"]),
            str(inv["invoice_id"]),
            str(inv["account_id"]),
        )
    )

    collections_queue: list[dict[str, Any]] = []
    for rank, inv in enumerate(past_due_invoices, start=1):
        dpd = int(inv["days_past_due"])
        open_c = int(inv["open_cents"])
        stage = _classify_collection_stage(dpd)
        acct_status = acct_status_by_key.get(_normalize_account_key(inv["account_id"]), "HEALTHY")
        draft_action = _build_draft_action(
            stage=stage,
            invoice_id=str(inv["invoice_id"]),
            account_id=str(inv["account_id"]),
            account_name=str(inv["account_name"]),
            account_status=acct_status,
            open_cents=open_c,
            days_past_due=dpd,
        )
        collections_queue.append(
            {
                "priority": rank,
                "invoice_id": inv["invoice_id"],
                "account_id": inv["account_id"],
                "account_name": inv["account_name"],
                "account_status": acct_status,
                "issue_date": inv["issue_date"],
                "due_date": inv["due_date"],
                "terms": inv["terms"],
                "days_past_due": dpd,
                "aging_bucket": inv["aging_bucket"],
                "stage": stage,
                "open_cents": open_c,
                "open_usd": _cents_to_usd(open_c),
                "draft_action": draft_action,
                "citation": inv["citation"],
            }
        )

    # 7. STRICT MATHEMATICAL CONSERVATION ASSERTIONS (0c tolerance)
    sum_bucket_ar_c = sum(int(b["amount_cents"]) for b in bucket_rows)
    sum_account_ar_c = sum(int(a["open_ar_cents"]) for a in account_rollups)
    sum_bucket_cecl_c = sum(int(b["cecl_allowance_cents"]) for b in bucket_rows)
    sum_queue_past_due_c = sum(int(c["open_cents"]) for c in collections_queue)
    sum_account_past_due_c = sum(int(a["past_due_cents"]) for a in account_rollups)

    if sum_bucket_ar_c != total_open_ar_c:
        raise AssertionError(
            f"Bucket AR conservation violated: {sum_bucket_ar_c} != {total_open_ar_c}"
        )
    if sum_account_ar_c != total_open_ar_c:
        raise AssertionError(
            f"Account AR conservation violated: {sum_account_ar_c} != {total_open_ar_c}"
        )
    if sum_queue_past_due_c != past_due_c or sum_account_past_due_c != past_due_c:
        raise AssertionError(
            "Past-due AR conservation violated: "
            f"queue={sum_queue_past_due_c}, accounts={sum_account_past_due_c}, total={past_due_c}"
        )
    if sum_bucket_cecl_c != bad_debt_allowance_c:
        raise AssertionError(
            f"CECL allowance conservation violated: {sum_bucket_cecl_c} != {bad_debt_allowance_c}"
        )
    if net_realizable_ar_c != total_open_ar_c - bad_debt_allowance_c:
        raise AssertionError(
            "Net realizable AR conservation violated: "
            f"{net_realizable_ar_c} != {total_open_ar_c} - {bad_debt_allowance_c}"
        )

    ar_conservation_verified = True
    allowance_conservation_verified = True

    # 8. Working-capital KPIs: DSO, Past-Due %, Effective CECL %, Weighted Avg Days Past Due
    dso_days: float | None
    if period_credit_sales_c > 0:
        dso_dec = (Decimal(total_open_ar_c) * Decimal(resolved_period_days)) / Decimal(
            period_credit_sales_c
        )
        dso_days = _dec_to_float_1dp(dso_dec)
    else:
        dso_days = None

    past_due_pct = (
        _dec_to_float_2dp((Decimal(past_due_c) * _HUNDRED) / Decimal(total_open_ar_c))
        if total_open_ar_c > 0
        else 0.0
    )
    effective_cecl_rate_pct = (
        _dec_to_float_2dp((Decimal(bad_debt_allowance_c) * _HUNDRED) / Decimal(total_open_ar_c))
        if total_open_ar_c > 0
        else 0.0
    )

    if total_open_ar_c > 0:
        weighted_dpd_num = sum(
            Decimal(int(inv["open_cents"])) * Decimal(max(0, int(inv["days_past_due"])))
            for inv in open_invoices
        )
        weighted_avg_days_past_due = _dec_to_float_1dp(
            weighted_dpd_num / Decimal(total_open_ar_c)
        )
    else:
        weighted_avg_days_past_due = 0.0

    # 9. Account status counts, overall portfolio status & single-line summary
    credit_hold_count = sum(1 for a in account_rollups if a["status"] == "CREDIT_HOLD")
    over_limit_count = sum(1 for a in account_rollups if a["status"] == "OVER_LIMIT")
    past_due_stop_count = sum(1 for a in account_rollups if a["status"] == "PAST_DUE_STOP")
    watch_count = sum(1 for a in account_rollups if a["status"] == "WATCH")
    healthy_count = sum(1 for a in account_rollups if a["status"] == "HEALTHY")
    blocked_account_count = credit_hold_count + over_limit_count + past_due_stop_count

    if total_invoice_count == 0:
        status = "NO_DATA"
    elif blocked_account_count > 0:
        status = "CREDIT_RISK_ALERT"
    elif watch_count > 0 or past_due_c > 0:
        status = "COLLECTIONS_WATCH"
    else:
        status = "HEALTHY"

    wholesale_terms_benchmark_note = (
        f"Offering 2/10 NET 30 early-pay discounts implies {EARLY_PAY_2_10_NET_30_APR_PCT:.2f}% "
        "annualized APR ((2/98) x (360/20)); reserve for chronic slow-payers or when working-capital cost exceeds 36.73%."
    )

    dso_label = _fmt_days(dso_days)
    if status == "NO_DATA":
        summary = (
            f"No wholesale AR invoices provided for {resolved_shop} (as of {as_of.isoformat()}): "
            "Open AR $0.00 | CECL Allowance $0.00 | Net Realizable AR $0.00 | DSO N/A"
        )
    else:
        summary = (
            f"{resolved_shop} ({status}, as of {as_of.isoformat()}): "
            f"Open AR {_fmt_usd(total_open_ar_c)} across {open_invoice_count} open invoice(s) | "
            f"Past Due {_fmt_usd(past_due_c)} ({past_due_pct:.2f}%) | "
            f"CECL Allowance {_fmt_usd(bad_debt_allowance_c)} ({effective_cecl_rate_pct:.2f}%) | "
            f"Net Realizable AR {_fmt_usd(net_realizable_ar_c)} | "
            f"DSO {dso_label} | Credit Shield Holds: {blocked_account_count}"
        )

    return {
        "schema_version": AR_AGING_SCHEMA_VERSION,
        "shop": resolved_shop,
        "as_of_date": as_of.isoformat(),
        "status": status,
        "period_days": resolved_period_days,
        "period_credit_sales_cents": period_credit_sales_c,
        "period_credit_sales_usd": _cents_to_usd(period_credit_sales_c),
        "account_count": len(account_rollups),
        "total_invoice_count": total_invoice_count,
        "open_invoice_count": open_invoice_count,
        "paid_invoice_count": paid_invoice_count,
        "past_due_invoice_count": len(collections_queue),
        "total_open_ar_cents": total_open_ar_c,
        "total_open_ar_usd": _cents_to_usd(total_open_ar_c),
        "current_ar_cents": current_ar_c,
        "current_ar_usd": _cents_to_usd(current_ar_c),
        "past_due_cents": past_due_c,
        "past_due_usd": _cents_to_usd(past_due_c),
        "past_due_pct": past_due_pct,
        "bad_debt_allowance_cents": bad_debt_allowance_c,
        "bad_debt_allowance_usd": _cents_to_usd(bad_debt_allowance_c),
        "effective_cecl_rate_pct": effective_cecl_rate_pct,
        "net_realizable_ar_cents": net_realizable_ar_c,
        "net_realizable_ar_usd": _cents_to_usd(net_realizable_ar_c),
        "dso_days": dso_days,
        "weighted_avg_days_past_due": weighted_avg_days_past_due,
        "early_pay_2_10_net_30_apr_pct": EARLY_PAY_2_10_NET_30_APR_PCT,
        "wholesale_terms_benchmark_note": wholesale_terms_benchmark_note,
        "credit_hold_count": credit_hold_count,
        "over_limit_count": over_limit_count,
        "past_due_stop_count": past_due_stop_count,
        "watch_count": watch_count,
        "healthy_count": healthy_count,
        "blocked_account_count": blocked_account_count,
        "ar_conservation_verified": ar_conservation_verified,
        "allowance_conservation_verified": allowance_conservation_verified,
        "buckets": bucket_rows,
        "accounts": account_rollups,
        "credit_holds": credit_holds,
        "invoices": open_invoices,
        "collections_queue": collections_queue,
        "summary": summary,
        "deterministic": True,
        "offline": True,
        "free": True,
    }


# ---------------------------------------------------------------------------
# Terminal & Markdown Renderers
# ---------------------------------------------------------------------------


def render_ar_aging_terminal(report: dict[str, Any]) -> str:
    """Render a crisp monospace terminal dashboard for B2B Wholesale AR Aging & CECL Shield."""
    rep = _as_dict(report)
    shop = _clean_single_line(rep.get("shop") or _DEFAULT_SHOP)
    as_of = _clean_single_line(rep.get("as_of_date") or "")
    schema = _clean_single_line(rep.get("schema_version") or AR_AGING_SCHEMA_VERSION)
    status = _clean_single_line(rep.get("status") or "NO_DATA")
    summary = _clean_single_line(rep.get("summary") or "")

    buckets = [b for b in (rep.get("buckets") or []) if isinstance(b, dict)]
    accounts = [a for a in (rep.get("accounts") or []) if isinstance(a, dict)]
    queue = [c for c in (rep.get("collections_queue") or []) if isinstance(c, dict)]

    open_ar_c = _cents_field(rep, "total_open_ar_cents", "total_open_ar_usd")
    curr_ar_c = _cents_field(rep, "current_ar_cents", "current_ar_usd")
    past_due_c = _cents_field(rep, "past_due_cents", "past_due_usd")
    cecl_c = _cents_field(rep, "bad_debt_allowance_cents", "bad_debt_allowance_usd")
    nrv_c = _cents_field(rep, "net_realizable_ar_cents", "net_realizable_ar_usd")
    sales_c = _cents_field(rep, "period_credit_sales_cents", "period_credit_sales_usd")

    past_due_pct = _float_field(rep, "past_due_pct")
    eff_cecl_pct = _float_field(rep, "effective_cecl_rate_pct")
    dso_days = _float_field(rep, "dso_days")
    wadpd = _float_field(rep, "weighted_avg_days_past_due")
    apr_pct = _float_field(rep, "early_pay_2_10_net_30_apr_pct")
    apr_display = f"{apr_pct:.2f}%" if apr_pct is not None else f"{EARLY_PAY_2_10_NET_30_APR_PCT:.2f}%"

    open_inv_cnt = int(rep.get("open_invoice_count", 0) or 0)
    paid_inv_cnt = int(rep.get("paid_invoice_count", 0) or 0)
    blocked_cnt = int(rep.get("blocked_account_count", 0) or 0)

    ar_badge = "VERIFIED (0c drift)" if bool(rep.get("ar_conservation_verified")) else "UNVERIFIED"
    cecl_badge = (
        "VERIFIED (0c drift)" if bool(rep.get("allowance_conservation_verified")) else "UNVERIFIED"
    )

    bar = "=" * 116
    sep = "-" * 116
    lines: list[str] = [
        bar,
        f"OMNI-ONE B2B WHOLESALE AR AGING, DSO & CECL CREDIT SHIELD | {shop} | {status} | {as_of} | {schema}",
        summary or f"B2B AR Aging & CECL report ({status})",
        bar,
        (
            f"  Total Open AR: {_fmt_usd(open_ar_c)} ({open_inv_cnt} open, {paid_inv_cnt} paid) | "
            f"Current: {_fmt_usd(curr_ar_c)} | Past Due: {_fmt_usd(past_due_c)} ({_fmt_pct(past_due_pct)})"
        ),
        (
            f"  CECL Allowance: {_fmt_usd(cecl_c)} ({_fmt_pct(eff_cecl_pct)}) | "
            f"Net Realizable AR: {_fmt_usd(nrv_c)} | Credit Sales: {_fmt_usd(sales_c)}"
        ),
        (
            f"  DSO: {_fmt_days(dso_days)} | Weighted Avg DPD: {_fmt_days(wadpd)} | "
            f"Credit Shield Holds: {blocked_cnt} | 2/10 NET 30 Benchmark: {apr_display} APR"
        ),
        f"  Conservation Proof: AR {ar_badge} | CECL Allowance {cecl_badge}",
    ]

    if status == "NO_DATA" and not accounts and not queue:
        lines.extend(["", "  No wholesale AR invoices provided.", bar])
        return "\n".join(lines) + "\n"

    # 1. GAAP Aging Buckets & ASC 326 CECL Allowance
    lines.extend(["", "1. GAAP AGING BUCKETS & ASC 326 CECL ALLOWANCE", sep])
    lines.append(
        f"  {'Bucket':<14} {'Label':<22} {'Invs':>5} {'Open AR':>13} {'AR Share':>9} "
        f"{'CECL %':>8} {'Allowance':>13} {'Net Realizable':>15}"
    )
    lines.append(sep)
    for b in buckets:
        bkey = _clean_single_line(b.get("bucket") or "")[:14]
        blabel = _clean_single_line(b.get("label") or "")[:22]
        bcnt = int(b.get("invoice_count", 0) or 0)
        bamt = _cents_field(b, "amount_cents", "amount_usd")
        bshare = _float_field(b, "share_of_ar_pct")
        brate = _float_field(b, "cecl_rate_pct")
        ballow = _cents_field(b, "cecl_allowance_cents", "cecl_allowance_usd")
        bnet = _cents_field(b, "net_realizable_cents", "net_realizable_usd")
        lines.append(
            f"  {bkey:<14} {blabel:<22} {bcnt:>5} {_fmt_usd(bamt):>13} {_fmt_pct(bshare):>9} "
            f"{_fmt_pct(brate):>8} {_fmt_usd(ballow):>13} {_fmt_usd(bnet):>15}"
        )
    lines.append(sep)
    lines.append(
        f"  {'TOTAL':<14} {'Portfolio Conservation':<22} {open_inv_cnt:>5} {_fmt_usd(open_ar_c):>13} "
        f"{'100.00%' if open_ar_c > 0 else '0.00%':>9} {_fmt_pct(eff_cecl_pct):>8} "
        f"{_fmt_usd(cecl_c):>13} {_fmt_usd(nrv_c):>15}"
    )

    # 2. Wholesale Account Credit Shield
    lines.extend(["", f"2. WHOLESALE ACCOUNT CREDIT SHIELD ({len(accounts)} ACCOUNT(S))", sep])
    if not accounts:
        lines.append("  No wholesale accounts recorded.")
    else:
        lines.append(
            f"  {'Account ID':<15} {'Account Name':<24} {'Status':<14} {'Limit':>11} "
            f"{'Open AR':>11} {'Util %':>8} {'Past Due':>11} {'Max DPD':>7}"
        )
        lines.append(sep)
        for a in accounts:
            aid = _clean_single_line(a.get("account_id") or "")[:15]
            aname = _clean_single_line(a.get("account_name") or "")[:24]
            ast = _clean_single_line(a.get("status") or "")[:14]
            alim = _cents_field(a, "credit_limit_cents", "credit_limit_usd")
            aopen = _cents_field(a, "open_ar_cents", "open_ar_usd")
            autil = _float_field(a, "credit_utilization_pct")
            apd = _cents_field(a, "past_due_cents", "past_due_usd")
            adpd = int(a.get("max_days_past_due", 0) or 0)
            lim_str = _fmt_usd(alim) if alim > 0 else "Unset"
            lines.append(
                f"  {aid:<15} {aname:<24} {ast:<14} {lim_str:>11} "
                f"{_fmt_usd(aopen):>11} {_fmt_pct(autil):>8} {_fmt_usd(apd):>11} {f'{adpd}d':>7}"
            )
            action = _clean_single_line(a.get("recommended_action") or "")
            if action and bool(a.get("credit_shield_hold")):
                lines.append(f"      SHIELD ACTION: {action}")

    # 3. Prioritized Collections Queue
    lines.extend(["", f"3. PRIORITIZED COLLECTIONS QUEUE ({len(queue)} PAST-DUE INVOICE(S))", sep])
    if not queue:
        lines.append("  No past-due invoices — all open receivables are current.")
    else:
        for item in queue:
            prio = int(item.get("priority", 0) or 0)
            stage = _clean_single_line(item.get("stage") or "")
            inv_id = _clean_single_line(item.get("invoice_id") or "")
            aid = _clean_single_line(item.get("account_id") or "")
            aname = _clean_single_line(item.get("account_name") or "")
            due = _clean_single_line(item.get("due_date") or "")
            dpd = int(item.get("days_past_due", 0) or 0)
            amt_c = _cents_field(item, "open_cents", "open_usd")
            cite = _clean_single_line(item.get("citation") or "")
            action = _clean_single_line(item.get("draft_action") or "")
            lines.append(
                f"  #{prio} [{stage}] {inv_id} | {aid} ({aname}) | Due {due} ({dpd}d past due) | "
                f"{_fmt_usd(amt_c)} | {cite}"
            )
            if action:
                lines.append(f"      Draft Action: {action}")

    lines.append(bar)
    return "\n".join(lines) + "\n"


def render_ar_aging_markdown(report: dict[str, Any]) -> str:
    """Render a CFO/CPA/PR-ready Markdown report for B2B Wholesale AR Aging & CECL Shield."""
    rep = _as_dict(report)
    shop = _md_escape(rep.get("shop") or _DEFAULT_SHOP)
    as_of = _md_escape(rep.get("as_of_date") or "")
    schema = _md_escape(rep.get("schema_version") or AR_AGING_SCHEMA_VERSION)
    status = _md_escape(rep.get("status") or "NO_DATA")
    summary = _clean_single_line(rep.get("summary") or "")

    buckets = [b for b in (rep.get("buckets") or []) if isinstance(b, dict)]
    accounts = [a for a in (rep.get("accounts") or []) if isinstance(a, dict)]
    queue = [c for c in (rep.get("collections_queue") or []) if isinstance(c, dict)]

    open_ar_c = _cents_field(rep, "total_open_ar_cents", "total_open_ar_usd")
    curr_ar_c = _cents_field(rep, "current_ar_cents", "current_ar_usd")
    past_due_c = _cents_field(rep, "past_due_cents", "past_due_usd")
    cecl_c = _cents_field(rep, "bad_debt_allowance_cents", "bad_debt_allowance_usd")
    nrv_c = _cents_field(rep, "net_realizable_ar_cents", "net_realizable_ar_usd")

    past_due_pct = _float_field(rep, "past_due_pct")
    eff_cecl_pct = _float_field(rep, "effective_cecl_rate_pct")
    dso_days = _float_field(rep, "dso_days")
    wadpd = _float_field(rep, "weighted_avg_days_past_due")
    apr_pct = _float_field(rep, "early_pay_2_10_net_30_apr_pct")
    apr_display = f"{apr_pct:.2f}%" if apr_pct is not None else f"{EARLY_PAY_2_10_NET_30_APR_PCT:.2f}%"

    open_inv_cnt = int(rep.get("open_invoice_count", 0) or 0)
    paid_inv_cnt = int(rep.get("paid_invoice_count", 0) or 0)
    blocked_cnt = int(rep.get("blocked_account_count", 0) or 0)

    ar_badge = (
        "VERIFIED (`0` cents drift)" if bool(rep.get("ar_conservation_verified")) else "UNVERIFIED"
    )
    cecl_badge = (
        "VERIFIED (`0` cents drift)"
        if bool(rep.get("allowance_conservation_verified"))
        else "UNVERIFIED"
    )

    lines: list[str] = [
        f"## Omni-One B2B Wholesale AR Aging, DSO & CECL Credit Shield: {shop}",
        "",
        f"> **{summary or f'B2B AR Aging & CECL report ({status})'}**",
        "",
        (
            f"- **Status**: `{status}` | **As Of**: `{as_of}` | **Schema**: `{schema}` | "
            f"**AR Conservation**: {ar_badge} | **CECL Conservation**: {cecl_badge}"
        ),
        (
            f"- **AR Valuation**: Total Open AR **`{_fmt_usd(open_ar_c)}`** "
            f"(`{open_inv_cnt}` open, `{paid_inv_cnt}` paid) | "
            f"Current `{_fmt_usd(curr_ar_c)}` | "
            f"Past Due **`{_fmt_usd(past_due_c)}`** (`{_fmt_pct(past_due_pct)}`) | "
            f"CECL Allowance **`{_fmt_usd(cecl_c)}`** (`{_fmt_pct(eff_cecl_pct)}`) | "
            f"Net Realizable AR **`{_fmt_usd(nrv_c)}`**"
        ),
        (
            f"- **Working-Capital & Terms**: DSO **`{_fmt_days(dso_days)}`** | "
            f"Weighted Avg DPD `{_fmt_days(wadpd)}` | "
            f"Credit Shield Holds **`{blocked_cnt}`** | "
            f"`2/10 NET 30` Early-Pay Benchmark: **`{apr_display} APR`**"
        ),
    ]

    if status == "NO_DATA" and not accounts and not queue:
        lines.extend(["", "_No wholesale AR invoices provided._"])
        return "\n".join(lines).rstrip() + "\n"

    # 1. GAAP Aging Buckets & ASC 326 CECL Allowance table
    lines.extend(["", "### 1. GAAP Aging Buckets & ASC 326 CECL Allowance", ""])
    lines.extend(
        [
            "| Bucket | Aging Band | Invoices | Open AR | Share of AR | CECL Rate | CECL Allowance | Net Realizable AR |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for b in buckets:
        bkey = _md_escape(b.get("bucket") or "")
        blabel = _md_escape(b.get("label") or "")
        bcnt = int(b.get("invoice_count", 0) or 0)
        bamt = _cents_field(b, "amount_cents", "amount_usd")
        bshare = _float_field(b, "share_of_ar_pct")
        brate = _float_field(b, "cecl_rate_pct")
        ballow = _cents_field(b, "cecl_allowance_cents", "cecl_allowance_usd")
        bnet = _cents_field(b, "net_realizable_cents", "net_realizable_usd")
        lines.append(
            f"| `{bkey}` | {blabel} | {bcnt} | {_fmt_usd(bamt)} | {_fmt_pct(bshare)} | "
            f"{_fmt_pct(brate)} | {_fmt_usd(ballow)} | {_fmt_usd(bnet)} |"
        )
    lines.append(
        f"| **TOTAL** | **Exact 0c Conservation** | **{open_inv_cnt}** | "
        f"**{_fmt_usd(open_ar_c)}** | **{'100.00%' if open_ar_c > 0 else '0.00%'}** | "
        f"**{_fmt_pct(eff_cecl_pct)}** | **{_fmt_usd(cecl_c)}** | **{_fmt_usd(nrv_c)}** |"
    )

    # 2. Wholesale Account Credit Shield table
    lines.extend(["", f"### 2. Wholesale Account Credit Shield (`{len(accounts)}` account(s))", ""])
    if not accounts:
        lines.append("_No wholesale accounts recorded._")
    else:
        lines.extend(
            [
                "| Account ID | Account Name | Status | Credit Limit | Open AR | Utilization | Past Due | Max DPD | Recommended Action |",
                "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        for a in accounts:
            aid = _md_escape(a.get("account_id") or "")
            aname = _md_escape(a.get("account_name") or "")
            ast = _md_escape(a.get("status") or "")
            alim = _cents_field(a, "credit_limit_cents", "credit_limit_usd")
            aopen = _cents_field(a, "open_ar_cents", "open_ar_usd")
            autil = _float_field(a, "credit_utilization_pct")
            apd = _cents_field(a, "past_due_cents", "past_due_usd")
            adpd = int(a.get("max_days_past_due", 0) or 0)
            action = _md_escape(a.get("recommended_action") or "")
            lim_str = _fmt_usd(alim) if alim > 0 else "Unset"
            lines.append(
                f"| `{aid}` | {aname} | `{ast}` | {lim_str} | **{_fmt_usd(aopen)}** | "
                f"{_fmt_pct(autil)} | {_fmt_usd(apd)} | {adpd}d | {action} |"
            )

    # 3. Prioritized Collections Queue table
    lines.extend(
        ["", f"### 3. Prioritized Collections Queue (`{len(queue)}` past-due invoice(s))", ""]
    )
    if not queue:
        lines.append("_No past-due invoices — all open receivables are current._")
    else:
        lines.extend(
            [
                "| Priority | Stage | Invoice ID | Account | Due Date | Days Past Due | Open Balance | Draft Action | Citation |",
                "| ---: | --- | --- | --- | --- | ---: | ---: | --- | --- |",
            ]
        )
        for item in queue:
            prio = int(item.get("priority", 0) or 0)
            stage = _md_escape(item.get("stage") or "")
            inv_id = _md_escape(item.get("invoice_id") or "")
            aid = _md_escape(item.get("account_id") or "")
            aname = _md_escape(item.get("account_name") or "")
            due = _md_escape(item.get("due_date") or "")
            dpd = int(item.get("days_past_due", 0) or 0)
            amt_c = _cents_field(item, "open_cents", "open_usd")
            action = _md_escape(item.get("draft_action") or "")
            cite = _md_escape(item.get("citation") or "")
            lines.append(
                f"| {prio} | `{stage}` | `{inv_id}` | `{aid}` ({aname}) | {due} | "
                f"{dpd}d | **{_fmt_usd(amt_c)}** | {action} | `{cite}` |"
            )

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "AR_AGING_SCHEMA_VERSION",
    "AGING_BUCKETS",
    "CECL_RESERVE_RATES_PCT",
    "ACCOUNT_STATUSES",
    "REPORT_STATUSES",
    "COLLECTION_STAGES",
    "EARLY_PAY_2_10_NET_30_APR_PCT",
    "make_demo_ar_ledger",
    "audit_ar_aging",
    "render_ar_aging_terminal",
    "render_ar_aging_markdown",
]
