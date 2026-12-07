"""
Employer Payroll Burden, Tiered Marginal Commissions & Labor Efficiency Ratio Engine (`payroll-1.0`).
=====================================================================================================
Pure deterministic, stdlib-only, offline, $0 exact-`Decimal` integer-cent payroll burden,
marginal-bracket sales commission, refund clawback, and Labor Efficiency Ratio (`LER`) engine
for DTC / wholesale operators and CFOs.

Computes exact `decimal.Decimal` integer-cent (`ROUND_HALF_UP`) employer payroll accounting:
  1. Exact marginal-bracket sales commissions (zero cliff bugs) with refund clawback netting:
       - `net_commissionable_sales_cents = max(0, gross_sales_cents - refund_clawback_cents)`
       - Default marginal brackets: `$0-$25k @ 5.0%`, `$25k-$75k @ 8.0%`, `$75k+ @ 12.0%`
       - `clawback_saved_commission_cents = commission(gross_sales) - commission(net_commissionable)`
       - `gross_pay_cents = base_pay_cents + overtime_pay_cents + net_commission_cents`
  2. Exact wage-capped employer payroll taxes (`ROUND_HALF_UP` to the exact integer cent):
       - FICA Social Security (`6.2%` up to `$168,600.00` annual wage cap):
           `ss_taxable = max(0, min(gross_pay_cents, max(0, 16_860_000 - ytd_wages_prior_cents)))`
       - FICA Medicare (`1.45%`, uncapped)
       - FUTA + SUTA (`3.4%` up to `$7,000.00` annual wage cap):
           `futa_taxable = max(0, min(gross_pay_cents, max(0, 700_000 - ytd_wages_prior_cents)))`
       - Workers' Compensation (`1.2%`, uncapped on gross pay)
       - `employer_burden_cents = fica_ss + fica_medicare + futa_suta + workers_comp + benefits_match`
       - `fully_loaded_cents = gross_pay_cents + employer_burden_cents`
  3. Exact penny conservation verified and asserted before return (`0c` drift):
       - `sum(e["gross_pay_cents"]) == total_gross_pay_cents`
       - `sum(e["employer_burden_cents"]) == total_employer_burden_cents`
       - `sum(e["fully_loaded_cents"]) == total_fully_loaded_cents == total_gross_pay_cents + total_employer_burden_cents`
       - `direct_labor_cents + indirect_labor_cents == total_fully_loaded_cents`
       - `sum(d["fully_loaded_cents"] for d in by_department) == total_fully_loaded_cents`
       -> `payroll_conservation_verified: True`
  4. Balanced Double-Entry Payroll Accrual Journal (`accrual_journal`, `journal_balanced: True`):
       - Debits:
           `6100` Wages & Overtime (`total_base_pay + total_overtime_pay`)
           `6110` Sales Commissions (`total_net_commission`)
           `6120` Employer Payroll Taxes & Benefits (`total_employer_burden`)
       - Credits:
           `2100` Accrued Payroll Payable (`total_gross_pay`)
           `2110` Employer Tax & Benefits Payable (`total_employer_burden`)
       - Asserts `debits_cents == credits_cents == total_fully_loaded_cents` (`0c` imbalance)
  5. Executive Labor Efficiency Metrics (`LER`, `payroll_pct_of_revenue`, `effective_burden_pct`,
     `revenue_per_fte_usd`, `by_department`, `tax_cap_events`), plus crisp monospace Terminal and
     pipe-safe GitHub-flavored Markdown renderers.

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`): zero float drift.
- Pure sidecar: NEVER mutates caller `roster_data`, employee dicts, or report objects.
- Strict input validation: rejects `NaN`, `Inf`, `bool`, negative wages/FTE/sales/clawbacks/
  benefits/revenue/prior-YTD wages, invalid `is_direct_labor`, and malformed container types.
- Zero third-party dependencies (Python stdlib only), zero LLM arithmetic, offline, $0,
  Python 3.10-3.12 compatible.
"""
from __future__ import annotations

import math
import random
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

PAYROLL_SCHEMA_VERSION = "payroll-1.0"

_DEFAULT_FICA_SS_RATE_PCT = Decimal("6.2")
_DEFAULT_FICA_SS_WAGE_CAP_CENTS = 16_860_000
_DEFAULT_FICA_MEDICARE_RATE_PCT = Decimal("1.45")
_DEFAULT_FUTA_SUTA_RATE_PCT = Decimal("3.4")
_DEFAULT_FUTA_SUTA_WAGE_CAP_CENTS = 700_000
_DEFAULT_WORKERS_COMP_RATE_PCT = Decimal("1.2")

EMPLOYER_TAX_DEFAULTS: dict[str, Decimal | int] = {
    "fica_ss_rate_pct": _DEFAULT_FICA_SS_RATE_PCT,
    "fica_ss_wage_cap_cents": _DEFAULT_FICA_SS_WAGE_CAP_CENTS,
    "fica_medicare_rate_pct": _DEFAULT_FICA_MEDICARE_RATE_PCT,
    "futa_suta_rate_pct": _DEFAULT_FUTA_SUTA_RATE_PCT,
    "futa_suta_wage_cap_cents": _DEFAULT_FUTA_SUTA_WAGE_CAP_CENTS,
    "workers_comp_rate_pct": _DEFAULT_WORKERS_COMP_RATE_PCT,
}

# Exact marginal commission brackets in integer cents:
#   $0.00      - $25,000.00  @ 5.0%
#   $25,000.00 - $75,000.00  @ 8.0%
#   $75,000.00+              @ 12.0%
DEFAULT_COMMISSION_TIERS: tuple[tuple[int, int | None, Decimal], ...] = (
    (0, 2_500_000, Decimal("5.0")),
    (2_500_000, 7_500_000, Decimal("8.0")),
    (7_500_000, None, Decimal("12.0")),
)

PAYROLL_STATUSES: tuple[str, ...] = (
    "NO_DATA",
    "LABOR_RATIO_ALERT",
    "WATCH",
    "HEALTHY",
)

PAYROLL_CHART_OF_ACCOUNTS: dict[str, dict[str, str]] = {
    "6100": {
        "code": "6100",
        "name": "Wages & Overtime",
        "account_type": "Expense",
        "normal_balance": "debit",
    },
    "6110": {
        "code": "6110",
        "name": "Sales Commissions",
        "account_type": "Expense",
        "normal_balance": "debit",
    },
    "6120": {
        "code": "6120",
        "name": "Employer Payroll Taxes & Benefits",
        "account_type": "Expense",
        "normal_balance": "debit",
    },
    "2100": {
        "code": "2100",
        "name": "Accrued Payroll Payable",
        "account_type": "Liability",
        "normal_balance": "credit",
    },
    "2110": {
        "code": "2110",
        "name": "Employer Tax & Benefits Payable",
        "account_type": "Liability",
        "normal_balance": "credit",
    },
}

_ZERO = Decimal(0)
_ONE = Decimal(1)
_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)
_DEFAULT_SHOP = "our shop"
_DEFAULT_DEPARTMENT = "GENERAL"


# ---------------------------------------------------------------------------
# Exact Decimal, Validation & Text Sanitization Helpers
# ---------------------------------------------------------------------------


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _normalize_department(value: Any) -> str:
    cleaned = _clean_single_line(value).upper()
    return cleaned or _DEFAULT_DEPARTMENT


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


def _parse_signed_int(value: Any, name: str) -> int:
    """Strictly parse a finite signed whole integer, rejecting bool/NaN/Inf/fractional."""
    dec = _parse_strict_decimal(value, name)
    if dec != dec.to_integral_value():
        raise ValueError(f"{name} must be an integer, got {value!r}")
    return int(dec)


def _quantize_cent(value: Decimal) -> Decimal:
    q = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    return _ZERO if q == _ZERO else q


def _to_cents(value: Decimal) -> int:
    return int(_quantize_cent(value) * _HUNDRED)


def _cents_to_usd(cents: int) -> float:
    if cents == 0:
        return 0.0
    return float(Decimal(cents) / _HUNDRED)


def _dec_to_float_2dp(value: Decimal) -> float:
    q = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    return 0.0 if q == _ZERO else float(q)


def _pct_of_cents(amount_cents: int, rate_pct: Decimal) -> int:
    """Compute `round(amount_cents * rate_pct / 100)` using exact `Decimal` `ROUND_HALF_UP`."""
    if amount_cents == 0 or rate_pct == _ZERO:
        return 0
    return int(((Decimal(amount_cents) * rate_pct) / _HUNDRED).quantize(_ONE, rounding=ROUND_HALF_UP))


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


def _fmt_ratio(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "N/A"
    return f"{value:.2f}x"


def _fmt_opt_usd(cents: int | None) -> str:
    if cents is None:
        return "N/A"
    return _fmt_usd(cents)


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


def _opt_cents_field(mapping: dict[str, Any], cents_key: str, usd_key: str) -> int | None:
    """Lenient optional cent extractor used exclusively by display renderers."""
    raw_cents = mapping.get(cents_key)
    if isinstance(raw_cents, int) and not isinstance(raw_cents, bool):
        return raw_cents
    raw_usd = mapping.get(usd_key)
    if raw_usd is None or isinstance(raw_usd, bool):
        return None
    try:
        return _to_cents(_parse_strict_decimal(raw_usd, usd_key))
    except ValueError:
        return None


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
    default_cents: int = 0,
) -> int:
    """Strictly parse a non-negative monetary field into exact integer cents."""
    if usd_key in row and row[usd_key] is not None:
        dec = _parse_strict_decimal(row[usd_key], f"{context}.{usd_key}")
        if dec < _ZERO:
            raise ValueError(f"{context}.{usd_key} must be >= 0, got {row[usd_key]!r}")
        return _to_cents(dec)
    if cents_key in row and row[cents_key] is not None:
        return _parse_nonneg_int(row[cents_key], f"{context}.{cents_key}", min_value=0)
    return default_cents


def _parse_signed_money_cents(
    row: dict[str, Any],
    *,
    usd_key: str,
    cents_key: str,
    context: str,
    default_cents: int = 0,
) -> int:
    """Strictly parse a signed finite monetary field into exact integer cents."""
    if usd_key in row and row[usd_key] is not None:
        dec = _parse_strict_decimal(row[usd_key], f"{context}.{usd_key}")
        return _to_cents(dec)
    if cents_key in row and row[cents_key] is not None:
        return _parse_signed_int(row[cents_key], f"{context}.{cents_key}")
    return default_cents


def _validate_commission_tiers(
    tiers: tuple[tuple[int, int | None, Decimal], ...],
) -> tuple[tuple[int, int | None, Decimal], ...]:
    """Validate contiguous non-overlapping marginal commission brackets."""
    if not isinstance(tiers, (tuple, list)) or len(tiers) == 0:
        raise ValueError("commission_tiers must be a non-empty sequence of (floor, ceiling, rate_pct)")
    validated: list[tuple[int, int | None, Decimal]] = []
    expected_floor = 0
    for idx, entry in enumerate(tiers):
        if not isinstance(entry, (tuple, list)) or len(entry) != 3:
            raise ValueError(f"commission_tiers[{idx}] must be a 3-tuple (floor, ceiling, rate_pct)")
        raw_floor, raw_ceiling, raw_rate = entry
        floor_c = _parse_nonneg_int(raw_floor, f"commission_tiers[{idx}].floor_cents", min_value=0)
        if floor_c != expected_floor:
            raise ValueError(
                f"commission_tiers[{idx}] must be contiguous starting at {expected_floor}, got {floor_c}"
            )
        if raw_ceiling is None:
            ceil_c: int | None = None
            if idx != len(tiers) - 1:
                raise ValueError(
                    f"commission_tiers[{idx}] has unbounded ceiling None before final tier"
                )
        else:
            ceil_c = _parse_nonneg_int(
                raw_ceiling, f"commission_tiers[{idx}].ceiling_cents", min_value=floor_c + 1
            )
            expected_floor = ceil_c
        rate_dec = _parse_strict_decimal(raw_rate, f"commission_tiers[{idx}].rate_pct")
        if rate_dec < _ZERO or rate_dec > _HUNDRED:
            raise ValueError(
                f"commission_tiers[{idx}].rate_pct must be between 0 and 100, got {raw_rate!r}"
            )
        validated.append((floor_c, ceil_c, rate_dec))
    return tuple(validated)


def _resolve_tax_config(
    tax_defaults: dict[str, Decimal | int] | None,
) -> tuple[Decimal, int, Decimal, Decimal, int, Decimal]:
    """Validate and resolve employer tax rate/cap parameters."""
    if tax_defaults is None:
        return (
            _DEFAULT_FICA_SS_RATE_PCT,
            _DEFAULT_FICA_SS_WAGE_CAP_CENTS,
            _DEFAULT_FICA_MEDICARE_RATE_PCT,
            _DEFAULT_FUTA_SUTA_RATE_PCT,
            _DEFAULT_FUTA_SUTA_WAGE_CAP_CENTS,
            _DEFAULT_WORKERS_COMP_RATE_PCT,
        )
    if not isinstance(tax_defaults, dict):
        raise ValueError(f"tax_defaults must be a dict or None, got {type(tax_defaults).__name__}")

    def _rate(key: str, default: Decimal) -> Decimal:
        val = tax_defaults.get(key)
        if val is None:
            return default
        dec = _parse_strict_decimal(val, f"tax_defaults.{key}")
        if dec < _ZERO or dec > _HUNDRED:
            raise ValueError(f"tax_defaults.{key} must be between 0 and 100, got {val!r}")
        return dec

    def _cap(key: str, default: int) -> int:
        val = tax_defaults.get(key)
        if val is None:
            return default
        return _parse_nonneg_int(val, f"tax_defaults.{key}", min_value=0)

    return (
        _rate("fica_ss_rate_pct", _DEFAULT_FICA_SS_RATE_PCT),
        _cap("fica_ss_wage_cap_cents", _DEFAULT_FICA_SS_WAGE_CAP_CENTS),
        _rate("fica_medicare_rate_pct", _DEFAULT_FICA_MEDICARE_RATE_PCT),
        _rate("futa_suta_rate_pct", _DEFAULT_FUTA_SUTA_RATE_PCT),
        _cap("futa_suta_wage_cap_cents", _DEFAULT_FUTA_SUTA_WAGE_CAP_CENTS),
        _rate("workers_comp_rate_pct", _DEFAULT_WORKERS_COMP_RATE_PCT),
    )


# ---------------------------------------------------------------------------
# Marginal-Bracket Commission Calculator (Zero Cliff Bugs)
# ---------------------------------------------------------------------------


def calculate_marginal_commission_cents(
    sales_cents: int,
    tiers: tuple[tuple[int, int | None, Decimal], ...] = DEFAULT_COMMISSION_TIERS,
) -> int:
    """Compute exact marginal-bracket commission in integer cents (`ROUND_HALF_UP`).

    Marginal brackets apply each tier's rate strictly to the slice of `sales_cents`
    falling inside `[floor_cents, ceiling_cents)` — eliminating cliff discontinuities
    at tier boundaries (`$25,000.00`, `$75,000.00`).
    """
    validated_sales = _parse_nonneg_int(sales_cents, "sales_cents", min_value=0)
    validated_tiers = _validate_commission_tiers(tiers)
    if validated_sales == 0:
        return 0
    total_exact_cents = _ZERO
    for floor_c, ceil_c, rate_pct in validated_tiers:
        if validated_sales <= floor_c:
            break
        upper_c = validated_sales if ceil_c is None else min(validated_sales, ceil_c)
        slice_c = max(0, upper_c - floor_c)
        if slice_c > 0:
            total_exact_cents += (Decimal(slice_c) * rate_pct) / _HUNDRED
    return int(total_exact_cents.quantize(_ONE, rounding=ROUND_HALF_UP))


def _commission_bracket_breakdown(
    sales_cents: int,
    tiers: tuple[tuple[int, int | None, Decimal], ...],
) -> tuple[int, list[dict[str, Any]]]:
    """Compute marginal commission total and per-tier breakdown for auditability."""
    total_exact_cents = _ZERO
    breakdown: list[dict[str, Any]] = []
    for idx, (floor_c, ceil_c, rate_pct) in enumerate(tiers, start=1):
        if sales_cents <= floor_c:
            slice_c = 0
        else:
            upper_c = sales_cents if ceil_c is None else min(sales_cents, ceil_c)
            slice_c = max(0, upper_c - floor_c)
        exact_slice_comm = (Decimal(slice_c) * rate_pct) / _HUNDRED
        total_exact_cents += exact_slice_comm
        slice_comm_c = int(exact_slice_comm.quantize(_ONE, rounding=ROUND_HALF_UP))
        breakdown.append(
            {
                "tier_index": idx,
                "floor_cents": floor_c,
                "floor_usd": _cents_to_usd(floor_c),
                "ceiling_cents": ceil_c,
                "ceiling_usd": _cents_to_usd(ceil_c) if ceil_c is not None else None,
                "rate_pct": float(rate_pct),
                "taxable_sales_cents": slice_c,
                "taxable_sales_usd": _cents_to_usd(slice_c),
                "commission_cents": slice_comm_c,
                "commission_usd": _cents_to_usd(slice_comm_c),
            }
        )
    total_comm_c = int(total_exact_cents.quantize(_ONE, rounding=ROUND_HALF_UP))
    return total_comm_c, breakdown


# ---------------------------------------------------------------------------
# Balanced Double-Entry Payroll Accrual Journal Builder
# ---------------------------------------------------------------------------


def _make_journal_line(
    account_code: str,
    *,
    debit_cents: int = 0,
    credit_cents: int = 0,
    memo: str,
    citation: str,
) -> dict[str, Any]:
    acct = PAYROLL_CHART_OF_ACCOUNTS[account_code]
    return {
        "account_code": acct["code"],
        "account_name": acct["name"],
        "account_type": acct["account_type"],
        "debit_cents": debit_cents,
        "credit_cents": credit_cents,
        "debit_usd": _cents_to_usd(debit_cents),
        "credit_usd": _cents_to_usd(credit_cents),
        "memo": _clean_single_line(memo),
        "citation": _clean_single_line(citation),
    }


def _build_accrual_journal(
    *,
    total_base_pay_cents: int,
    total_overtime_pay_cents: int,
    total_net_commission_cents: int,
    total_gross_pay_cents: int,
    total_employer_burden_cents: int,
    total_fully_loaded_cents: int,
    period_label: str,
) -> dict[str, Any]:
    """Build and strictly verify a balanced double-entry payroll accrual journal.

    Debits:
      - `6100` Wages & Overtime (`total_base_pay_cents + total_overtime_pay_cents`)
      - `6110` Sales Commissions (`total_net_commission_cents`)
      - `6120` Employer Payroll Taxes & Benefits (`total_employer_burden_cents`)
    Credits:
      - `2100` Accrued Payroll Payable (`total_gross_pay_cents`)
      - `2110` Employer Tax & Benefits Payable (`total_employer_burden_cents`)

    Algebraic conservation proof:
      `(base + overtime) + net_commission + employer_burden`
      `== gross_pay + employer_burden == fully_loaded`.
    """
    entries: list[dict[str, Any]] = []
    wages_and_overtime_c = total_base_pay_cents + total_overtime_pay_cents

    if wages_and_overtime_c > 0:
        entries.append(
            _make_journal_line(
                "6100",
                debit_cents=wages_and_overtime_c,
                credit_cents=0,
                memo=f"Base wages and overtime expense accrued for {period_label}",
                citation="[payroll:wages_overtime]",
            )
        )
    if total_net_commission_cents > 0:
        entries.append(
            _make_journal_line(
                "6110",
                debit_cents=total_net_commission_cents,
                credit_cents=0,
                memo=f"Net marginal-bracket sales commissions accrued (post-clawback) for {period_label}",
                citation="[payroll:commissions]",
            )
        )
    if total_employer_burden_cents > 0:
        entries.append(
            _make_journal_line(
                "6120",
                debit_cents=total_employer_burden_cents,
                credit_cents=0,
                memo=f"Employer FICA, FUTA/SUTA, workers comp, and benefits match for {period_label}",
                citation="[payroll:employer_burden]",
            )
        )
    if total_gross_pay_cents > 0:
        entries.append(
            _make_journal_line(
                "2100",
                debit_cents=0,
                credit_cents=total_gross_pay_cents,
                memo=f"Accrued employee gross payroll payable (wages, OT, commissions) for {period_label}",
                citation="[payroll:accrued_payroll]",
            )
        )
    if total_employer_burden_cents > 0:
        entries.append(
            _make_journal_line(
                "2110",
                debit_cents=0,
                credit_cents=total_employer_burden_cents,
                memo=f"Accrued employer payroll tax and benefits payable for {period_label}",
                citation="[payroll:tax_benefits_payable]",
            )
        )

    debits_cents = sum(int(e["debit_cents"]) for e in entries)
    credits_cents = sum(int(e["credit_cents"]) for e in entries)
    if debits_cents != credits_cents or debits_cents != total_fully_loaded_cents:
        raise AssertionError(
            "Payroll accrual journal double-entry imbalance detected: "
            f"debits_cents={debits_cents}, credits_cents={credits_cents}, "
            f"total_fully_loaded_cents={total_fully_loaded_cents}"
        )

    return {
        "balanced": True,
        "debits_cents": debits_cents,
        "credits_cents": credits_cents,
        "debits_usd": _cents_to_usd(debits_cents),
        "credits_usd": _cents_to_usd(credits_cents),
        "total_debits_cents": debits_cents,
        "total_credits_cents": credits_cents,
        "total_debits_usd": _cents_to_usd(debits_cents),
        "total_credits_usd": _cents_to_usd(credits_cents),
        "imbalance_cents": 0,
        "entry_count": len(entries),
        "entries": entries,
    }


# ---------------------------------------------------------------------------
# Deterministic Golden Demo Payroll Roster Generator
# ---------------------------------------------------------------------------


def make_demo_payroll_roster(
    seed: int = 42,
    shop: str = "our shop",
) -> dict[str, Any]:
    """Build a deterministic 6-employee DTC/wholesale monthly payroll roster (`2026-11`).

    Exercises every real-world payroll burden, commission, and wage-cap mechanic:
      - `EMP-001` Operations Lead (`OPERATIONS`, `1.0` FTE): salaried, prior YTD `$164,000`
        crossing the `$168,600` FICA Social Security cap mid-period (partial SS cap!)
      - `EMP-002` Wholesale Account Exec (`SALES`, `1.0` FTE): base + `$62,000` gross sales
        minus `$4,500` refund clawback (`$57,500` net spanning 2 marginal brackets!)
      - `EMP-003` DTC Growth & Affiliate Lead (`MARKETING`, `1.0` FTE): base + `$31,000`
        gross sales minus `$1,000` clawback (`$30,000` net spanning 2 marginal brackets!)
      - `EMP-004` & `EMP-005` Fulfillment Warehouse Packers (`FULFILLMENT`, `1.0` FTE each,
        `is_direct_labor=True`): hourly base + overtime pay driving direct labor & LER
      - `EMP-006` Part-Time CX Specialist (`SUPPORT`, `0.5` FTE): prior YTD `$5,800`
        below the `$7,000` FUTA/SUTA wage cap (partial FUTA/SUTA cap!)

    Alternate integer seeds apply bounded deterministic jitter while preserving every
    scenario, cap crossing, marginal bracket span, and exact cent integrity.
    """
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError(f"seed must be an integer, got {seed!r}")

    resolved_shop = _clean_single_line(shop) or _DEFAULT_SHOP

    if seed == 42:
        net_rev_c = 14_800_000
        gross_profit_c = 9_250_000

        ops_base_c, ops_ben_c, ops_ytd_c = 950_000, 85_000, 16_400_000
        ae_base_c, ae_sales_c, ae_claw_c, ae_ben_c, ae_ytd_c = (
            520_000,
            6_200_000,
            450_000,
            62_000,
            8_800_000,
        )
        mkt_base_c, mkt_sales_c, mkt_claw_c, mkt_ben_c, mkt_ytd_c = (
            580_000,
            3_100_000,
            100_000,
            58_000,
            7_200_000,
        )
        p1_base_c, p1_ot_c, p1_ben_c, p1_ytd_c = 368_000, 69_000, 42_000, 4_100_000
        p2_base_c, p2_ot_c, p2_ben_c, p2_ytd_c = 352_000, 46_200, 40_000, 3_650_000
        cx_base_c, cx_ben_c, cx_ytd_c = 220_000, 15_000, 580_000
    else:
        rng = random.Random(seed)
        net_rev_c = 14_800_000 + rng.randint(-1_200_000, 1_500_000)
        gross_profit_c = _pct_of_cents(net_rev_c, Decimal("62.5")) + rng.randint(-150_000, 150_000)

        # Keep Ops Lead partially crossing $168,600 FICA SS cap
        ops_base_c = 950_000 + rng.randint(-70_000, 80_000)
        ops_ben_c = 85_000 + rng.randint(-5_000, 10_000)
        ops_ytd_c = 16_400_000 + rng.randint(-150_000, 180_000)

        # Keep Wholesale AE spanning 2 brackets ($25k-$75k) with real clawback
        ae_base_c = 520_000 + rng.randint(-30_000, 40_000)
        ae_sales_c = 6_200_000 + rng.randint(-450_000, 550_000)
        ae_claw_c = 450_000 + rng.randint(-100_000, 150_000)
        ae_ben_c = 62_000 + rng.randint(-4_000, 8_000)
        ae_ytd_c = 8_800_000 + rng.randint(-600_000, 600_000)

        # Keep DTC Growth Lead spanning 2 brackets ($25k-$75k) with real clawback
        mkt_base_c = 580_000 + rng.randint(-35_000, 45_000)
        mkt_sales_c = 3_100_000 + rng.randint(-200_000, 450_000)
        mkt_claw_c = 100_000 + rng.randint(-25_000, 50_000)
        mkt_ben_c = 58_000 + rng.randint(-4_000, 8_000)
        mkt_ytd_c = 7_200_000 + rng.randint(-500_000, 500_000)

        # Keep both Fulfillment Packers direct labor with base + OT
        p1_base_c = 368_000 + rng.randint(-25_000, 35_000)
        p1_ot_c = 69_000 + rng.randint(-15_000, 25_000)
        p1_ben_c = 42_000 + rng.randint(-3_000, 5_000)
        p1_ytd_c = 4_100_000 + rng.randint(-300_000, 300_000)

        p2_base_c = 352_000 + rng.randint(-25_000, 35_000)
        p2_ot_c = 46_200 + rng.randint(-12_000, 20_000)
        p2_ben_c = 40_000 + rng.randint(-3_000, 5_000)
        p2_ytd_c = 3_650_000 + rng.randint(-250_000, 250_000)

        # Keep PT CX Specialist (0.5 FTE) crossing $7,000 FUTA/SUTA cap partially
        cx_base_c = 220_000 + rng.randint(-20_000, 25_000)
        cx_ben_c = 15_000 + rng.randint(-2_000, 4_000)
        cx_ytd_c = 580_000 + rng.randint(-40_000, 50_000)

    employees: list[dict[str, Any]] = [
        {
            "employee_id": "EMP-001",
            "name": "Elena Vance",
            "role": "Operations Lead",
            "department": "OPERATIONS",
            "fte": 1.0,
            "is_direct_labor": False,
            "base_pay_usd": _cents_to_usd(ops_base_c),
            "overtime_pay_usd": 0.0,
            "gross_sales_usd": 0.0,
            "refund_clawback_usd": 0.0,
            "benefits_match_usd": _cents_to_usd(ops_ben_c),
            "ytd_wages_prior_usd": _cents_to_usd(ops_ytd_c),
            "citation": "[payroll:2]",
        },
        {
            "employee_id": "EMP-002",
            "name": "Marcus Chen",
            "role": "Wholesale Account Exec",
            "department": "SALES",
            "fte": 1.0,
            "is_direct_labor": False,
            "base_pay_usd": _cents_to_usd(ae_base_c),
            "overtime_pay_usd": 0.0,
            "gross_sales_usd": _cents_to_usd(ae_sales_c),
            "refund_clawback_usd": _cents_to_usd(ae_claw_c),
            "benefits_match_usd": _cents_to_usd(ae_ben_c),
            "ytd_wages_prior_usd": _cents_to_usd(ae_ytd_c),
            "citation": "[payroll:3]",
        },
        {
            "employee_id": "EMP-003",
            "name": "Priya Nair",
            "role": "DTC Growth & Affiliate Lead",
            "department": "MARKETING",
            "fte": 1.0,
            "is_direct_labor": False,
            "base_pay_usd": _cents_to_usd(mkt_base_c),
            "overtime_pay_usd": 0.0,
            "gross_sales_usd": _cents_to_usd(mkt_sales_c),
            "refund_clawback_usd": _cents_to_usd(mkt_claw_c),
            "benefits_match_usd": _cents_to_usd(mkt_ben_c),
            "ytd_wages_prior_usd": _cents_to_usd(mkt_ytd_c),
            "citation": "[payroll:4]",
        },
        {
            "employee_id": "EMP-004",
            "name": "Devon Brooks",
            "role": "Fulfillment Warehouse Packer",
            "department": "FULFILLMENT",
            "fte": 1.0,
            "is_direct_labor": True,
            "base_pay_usd": _cents_to_usd(p1_base_c),
            "overtime_pay_usd": _cents_to_usd(p1_ot_c),
            "gross_sales_usd": 0.0,
            "refund_clawback_usd": 0.0,
            "benefits_match_usd": _cents_to_usd(p1_ben_c),
            "ytd_wages_prior_usd": _cents_to_usd(p1_ytd_c),
            "citation": "[payroll:5]",
        },
        {
            "employee_id": "EMP-005",
            "name": "Sofia Morales",
            "role": "Fulfillment Warehouse Packer",
            "department": "FULFILLMENT",
            "fte": 1.0,
            "is_direct_labor": True,
            "base_pay_usd": _cents_to_usd(p2_base_c),
            "overtime_pay_usd": _cents_to_usd(p2_ot_c),
            "gross_sales_usd": 0.0,
            "refund_clawback_usd": 0.0,
            "benefits_match_usd": _cents_to_usd(p2_ben_c),
            "ytd_wages_prior_usd": _cents_to_usd(p2_ytd_c),
            "citation": "[payroll:6]",
        },
        {
            "employee_id": "EMP-006",
            "name": "Jordan Kim",
            "role": "Part-Time CX Specialist",
            "department": "SUPPORT",
            "fte": 0.5,
            "is_direct_labor": False,
            "base_pay_usd": _cents_to_usd(cx_base_c),
            "overtime_pay_usd": 0.0,
            "gross_sales_usd": 0.0,
            "refund_clawback_usd": 0.0,
            "benefits_match_usd": _cents_to_usd(cx_ben_c),
            "ytd_wages_prior_usd": _cents_to_usd(cx_ytd_c),
            "citation": "[payroll:7]",
        },
    ]

    return {
        "shop": resolved_shop,
        "period_label": "2026-11",
        "net_revenue_usd": _cents_to_usd(net_rev_c),
        "gross_profit_usd": _cents_to_usd(gross_profit_c),
        "employees": employees,
    }


# ---------------------------------------------------------------------------
# Input Extraction & Core Payroll Burden / Commission / LER Engine
# ---------------------------------------------------------------------------


def _extract_roster_inputs(
    roster_data: dict[str, Any] | list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Validate and extract `(employee_rows, meta)` without mutating caller inputs."""
    if isinstance(roster_data, dict):
        if "employees" in roster_data and roster_data["employees"] is not None:
            raw_employees = roster_data["employees"]
        elif "roster" in roster_data and roster_data["roster"] is not None:
            raw_employees = roster_data["roster"]
        else:
            raw_employees = []
        if not isinstance(raw_employees, (list, tuple)):
            raise ValueError(
                "roster_data.employees must be a list of employee dicts, "
                f"got {type(raw_employees).__name__}"
            )
        meta = roster_data
    elif isinstance(roster_data, (list, tuple)):
        raw_employees = roster_data
        meta = {}
    else:
        raise ValueError(
            "roster_data must be a dict containing 'employees' or a flat list of employee dicts, "
            f"got {type(roster_data).__name__}"
        )

    employee_rows: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_employees):
        if not isinstance(item, dict):
            raise ValueError(f"employees[{idx}] must be a dict, got {type(item).__name__}")
        employee_rows.append(item)

    return employee_rows, meta


def audit_payroll_burden(
    roster_data: dict[str, Any] | list[dict[str, Any]],
    *,
    net_revenue_usd: float | None = None,
    gross_profit_usd: float | None = None,
    shop: str | None = None,
    commission_tiers: tuple[tuple[int, int | None, Decimal], ...] | None = None,
    tax_defaults: dict[str, Decimal | int] | None = None,
) -> dict[str, Any]:
    """Audit fully-loaded employer payroll burden, marginal commissions, LER & accrual journal.

    Pure sidecar: accepts either a structured roster dict
    `{"employees": [...], "net_revenue_usd": ..., "gross_profit_usd": ...}` or a flat
    `list[dict]` of employees, and NEVER mutates caller inputs.
    """
    employee_rows, meta = _extract_roster_inputs(roster_data)
    active_tiers = (
        DEFAULT_COMMISSION_TIERS
        if commission_tiers is None
        else _validate_commission_tiers(commission_tiers)
    )
    (
        fica_ss_rate_pct,
        fica_ss_wage_cap_cents,
        fica_medicare_rate_pct,
        futa_suta_rate_pct,
        futa_suta_wage_cap_cents,
        workers_comp_rate_pct,
    ) = _resolve_tax_config(tax_defaults)

    # 1. Resolve shop, period_label, net_revenue_cents, and gross_profit_cents
    inferred_shop = _clean_single_line(meta.get("shop")) if isinstance(meta.get("shop"), str) else ""
    if not inferred_shop and employee_rows and isinstance(employee_rows[0].get("shop"), str):
        inferred_shop = _clean_single_line(employee_rows[0].get("shop"))
    clean_shop_arg = _clean_single_line(shop) if shop is not None else ""
    if clean_shop_arg:
        resolved_shop = clean_shop_arg
    elif inferred_shop:
        resolved_shop = inferred_shop
    else:
        resolved_shop = _DEFAULT_SHOP

    raw_period = meta.get("period_label")
    if isinstance(raw_period, str) and _clean_single_line(raw_period):
        period_label = _clean_single_line(raw_period)
    else:
        period_label = datetime.now(timezone.utc).strftime("%Y-%m")

    if net_revenue_usd is not None:
        rev_dec = _parse_strict_decimal(net_revenue_usd, "net_revenue_usd")
        if rev_dec < _ZERO:
            raise ValueError(f"net_revenue_usd must be >= 0, got {net_revenue_usd!r}")
        net_revenue_c = _to_cents(rev_dec)
    elif meta:
        net_revenue_c = _parse_nonneg_money_cents(
            meta,
            usd_key="net_revenue_usd",
            cents_key="net_revenue_cents",
            context="roster_data",
            default_cents=0,
        )
    else:
        net_revenue_c = 0

    if gross_profit_usd is not None:
        gp_dec = _parse_strict_decimal(gross_profit_usd, "gross_profit_usd")
        gross_profit_c = _to_cents(gp_dec)
    elif meta:
        gross_profit_c = _parse_signed_money_cents(
            meta,
            usd_key="gross_profit_usd",
            cents_key="gross_profit_cents",
            context="roster_data",
            default_cents=0,
        )
    else:
        gross_profit_c = 0

    # 2. Evaluate each employee with exact integer-cent math
    audited_employees: list[dict[str, Any]] = []
    dept_acc: dict[str, dict[str, Any]] = {}
    tax_cap_events: list[dict[str, Any]] = []

    total_fte_dec = _ZERO
    direct_labor_fte_dec = _ZERO
    direct_labor_headcount = 0
    commissioned_headcount = 0

    total_base_pay_c = 0
    total_overtime_pay_c = 0
    total_gross_sales_c = 0
    total_refund_clawback_c = 0
    total_net_comm_sales_c = 0
    total_gross_comm_c = 0
    total_net_comm_c = 0
    total_clawback_saved_c = 0
    total_gross_pay_c = 0

    total_fica_ss_c = 0
    total_fica_medicare_c = 0
    total_futa_suta_c = 0
    total_workers_comp_c = 0
    total_employer_taxes_c = 0
    total_benefits_match_c = 0
    total_employer_burden_c = 0
    total_fully_loaded_c = 0

    direct_labor_c = 0
    indirect_labor_c = 0

    for idx, row in enumerate(employee_rows):
        ctx = f"employees[{idx}]"
        employee_id = _clean_single_line(row.get("employee_id") or "") or f"EMP-{idx + 1:03d}"
        name = _clean_single_line(row.get("name") or "") or employee_id
        role = _clean_single_line(row.get("role") or "") or "Staff"
        department = _normalize_department(row.get("department"))
        citation = _clean_single_line(row.get("citation") or "") or f"[payroll:{idx + 2}]"

        raw_fte = row.get("fte", 1.0)
        if raw_fte is None:
            fte_dec = _ONE
        else:
            fte_dec = _parse_strict_decimal(raw_fte, f"{ctx}.fte")
            if fte_dec < _ZERO:
                raise ValueError(f"{ctx}.fte must be >= 0, got {raw_fte!r}")

        raw_direct = row.get("is_direct_labor", False)
        if raw_direct is None:
            is_direct_labor = False
        elif isinstance(raw_direct, bool):
            is_direct_labor = raw_direct
        else:
            raise ValueError(f"{ctx}.is_direct_labor must be a bool, got {raw_direct!r}")

        base_pay_c = _parse_nonneg_money_cents(
            row, usd_key="base_pay_usd", cents_key="base_pay_cents", context=ctx
        )
        overtime_pay_c = _parse_nonneg_money_cents(
            row, usd_key="overtime_pay_usd", cents_key="overtime_pay_cents", context=ctx
        )
        gross_sales_c = _parse_nonneg_money_cents(
            row, usd_key="gross_sales_usd", cents_key="gross_sales_cents", context=ctx
        )
        refund_clawback_c = _parse_nonneg_money_cents(
            row, usd_key="refund_clawback_usd", cents_key="refund_clawback_cents", context=ctx
        )
        benefits_match_c = _parse_nonneg_money_cents(
            row, usd_key="benefits_match_usd", cents_key="benefits_match_cents", context=ctx
        )
        ytd_wages_prior_c = _parse_nonneg_money_cents(
            row, usd_key="ytd_wages_prior_usd", cents_key="ytd_wages_prior_cents", context=ctx
        )

        # Marginal-bracket commission + refund clawback reduction
        net_comm_sales_c = max(0, gross_sales_c - refund_clawback_c)
        gross_comm_c = calculate_marginal_commission_cents(gross_sales_c, active_tiers)
        net_comm_c, comm_breakdown = _commission_bracket_breakdown(net_comm_sales_c, active_tiers)
        clawback_saved_c = gross_comm_c - net_comm_c
        if clawback_saved_c < 0:
            raise AssertionError(
                f"Marginal commission monotonicity violated for {employee_id}: "
                f"gross_comm_c={gross_comm_c} < net_comm_c={net_comm_c}"
            )
        if gross_sales_c > 0 or net_comm_c > 0:
            commissioned_headcount += 1

        effective_comm_rate_pct = (
            _dec_to_float_2dp((Decimal(net_comm_c) * _HUNDRED) / Decimal(net_comm_sales_c))
            if net_comm_sales_c > 0
            else 0.0
        )

        gross_pay_c = base_pay_c + overtime_pay_c + net_comm_c

        # Exact wage-capped employer payroll taxes
        ss_remaining_cap_c = max(0, fica_ss_wage_cap_cents - ytd_wages_prior_c)
        ss_taxable_c = max(0, min(gross_pay_c, ss_remaining_cap_c))
        fica_ss_c = _pct_of_cents(ss_taxable_c, fica_ss_rate_pct)
        fica_ss_capped = gross_pay_c > ss_taxable_c

        fica_medicare_c = _pct_of_cents(gross_pay_c, fica_medicare_rate_pct)

        futa_remaining_cap_c = max(0, futa_suta_wage_cap_cents - ytd_wages_prior_c)
        futa_taxable_c = max(0, min(gross_pay_c, futa_remaining_cap_c))
        futa_suta_c = _pct_of_cents(futa_taxable_c, futa_suta_rate_pct)
        futa_suta_capped = gross_pay_c > futa_taxable_c

        workers_comp_c = _pct_of_cents(gross_pay_c, workers_comp_rate_pct)

        employer_taxes_c = fica_ss_c + fica_medicare_c + futa_suta_c + workers_comp_c
        employer_burden_c = employer_taxes_c + benefits_match_c
        fully_loaded_c = gross_pay_c + employer_burden_c
        ytd_wages_after_c = ytd_wages_prior_c + gross_pay_c

        emp_burden_pct = (
            _dec_to_float_2dp((Decimal(employer_burden_c) * _HUNDRED) / Decimal(gross_pay_c))
            if gross_pay_c > 0
            else 0.0
        )

        # Record wage-cap events for CFO/payroll audit trail
        if fica_ss_capped:
            ss_uncapped_c = _pct_of_cents(gross_pay_c, fica_ss_rate_pct)
            tax_cap_events.append(
                {
                    "employee_id": employee_id,
                    "name": name,
                    "tax": "FICA_SS",
                    "cap_status": "PARTIAL_CAP" if ss_taxable_c > 0 else "FULLY_EXEMPT_OVER_CAP",
                    "annual_cap_cents": fica_ss_wage_cap_cents,
                    "annual_cap_usd": _cents_to_usd(fica_ss_wage_cap_cents),
                    "ytd_wages_prior_cents": ytd_wages_prior_c,
                    "ytd_wages_prior_usd": _cents_to_usd(ytd_wages_prior_c),
                    "taxable_wages_cents": ss_taxable_c,
                    "taxable_wages_usd": _cents_to_usd(ss_taxable_c),
                    "cap_exempt_wages_cents": gross_pay_c - ss_taxable_c,
                    "cap_exempt_wages_usd": _cents_to_usd(gross_pay_c - ss_taxable_c),
                    "tax_cents": fica_ss_c,
                    "tax_usd": _cents_to_usd(fica_ss_c),
                    "cap_tax_savings_cents": max(0, ss_uncapped_c - fica_ss_c),
                    "cap_tax_savings_usd": _cents_to_usd(max(0, ss_uncapped_c - fica_ss_c)),
                    "citation": citation,
                }
            )
        if futa_suta_capped:
            futa_uncapped_c = _pct_of_cents(gross_pay_c, futa_suta_rate_pct)
            tax_cap_events.append(
                {
                    "employee_id": employee_id,
                    "name": name,
                    "tax": "FUTA_SUTA",
                    "cap_status": "PARTIAL_CAP" if futa_taxable_c > 0 else "FULLY_EXEMPT_OVER_CAP",
                    "annual_cap_cents": futa_suta_wage_cap_cents,
                    "annual_cap_usd": _cents_to_usd(futa_suta_wage_cap_cents),
                    "ytd_wages_prior_cents": ytd_wages_prior_c,
                    "ytd_wages_prior_usd": _cents_to_usd(ytd_wages_prior_c),
                    "taxable_wages_cents": futa_taxable_c,
                    "taxable_wages_usd": _cents_to_usd(futa_taxable_c),
                    "cap_exempt_wages_cents": gross_pay_c - futa_taxable_c,
                    "cap_exempt_wages_usd": _cents_to_usd(gross_pay_c - futa_taxable_c),
                    "tax_cents": futa_suta_c,
                    "tax_usd": _cents_to_usd(futa_suta_c),
                    "cap_tax_savings_cents": max(0, futa_uncapped_c - futa_suta_c),
                    "cap_tax_savings_usd": _cents_to_usd(max(0, futa_uncapped_c - futa_suta_c)),
                    "citation": citation,
                }
            )

        audited_employees.append(
            {
                "employee_id": employee_id,
                "name": name,
                "role": role,
                "department": department,
                "fte": float(fte_dec),
                "is_direct_labor": is_direct_labor,
                "base_pay_cents": base_pay_c,
                "base_pay_usd": _cents_to_usd(base_pay_c),
                "overtime_pay_cents": overtime_pay_c,
                "overtime_pay_usd": _cents_to_usd(overtime_pay_c),
                "gross_sales_cents": gross_sales_c,
                "gross_sales_usd": _cents_to_usd(gross_sales_c),
                "refund_clawback_cents": refund_clawback_c,
                "refund_clawback_usd": _cents_to_usd(refund_clawback_c),
                "net_commissionable_sales_cents": net_comm_sales_c,
                "net_commissionable_sales_usd": _cents_to_usd(net_comm_sales_c),
                "gross_commission_cents": gross_comm_c,
                "gross_commission_usd": _cents_to_usd(gross_comm_c),
                "net_commission_cents": net_comm_c,
                "net_commission_usd": _cents_to_usd(net_comm_c),
                "clawback_saved_commission_cents": clawback_saved_c,
                "clawback_saved_commission_usd": _cents_to_usd(clawback_saved_c),
                "effective_commission_rate_pct": effective_comm_rate_pct,
                "commission_brackets": comm_breakdown,
                "gross_pay_cents": gross_pay_c,
                "gross_pay_usd": _cents_to_usd(gross_pay_c),
                "ytd_wages_prior_cents": ytd_wages_prior_c,
                "ytd_wages_prior_usd": _cents_to_usd(ytd_wages_prior_c),
                "ytd_wages_after_cents": ytd_wages_after_c,
                "ytd_wages_after_usd": _cents_to_usd(ytd_wages_after_c),
                "fica_ss_taxable_cents": ss_taxable_c,
                "fica_ss_taxable_usd": _cents_to_usd(ss_taxable_c),
                "fica_ss_cents": fica_ss_c,
                "fica_ss_usd": _cents_to_usd(fica_ss_c),
                "fica_ss_capped": fica_ss_capped,
                "fica_medicare_cents": fica_medicare_c,
                "fica_medicare_usd": _cents_to_usd(fica_medicare_c),
                "futa_suta_taxable_cents": futa_taxable_c,
                "futa_suta_taxable_usd": _cents_to_usd(futa_taxable_c),
                "futa_suta_cents": futa_suta_c,
                "futa_suta_usd": _cents_to_usd(futa_suta_c),
                "futa_suta_capped": futa_suta_capped,
                "workers_comp_cents": workers_comp_c,
                "workers_comp_usd": _cents_to_usd(workers_comp_c),
                "employer_taxes_cents": employer_taxes_c,
                "employer_taxes_usd": _cents_to_usd(employer_taxes_c),
                "benefits_match_cents": benefits_match_c,
                "benefits_match_usd": _cents_to_usd(benefits_match_c),
                "employer_burden_cents": employer_burden_c,
                "employer_burden_usd": _cents_to_usd(employer_burden_c),
                "effective_burden_pct": emp_burden_pct,
                "fully_loaded_cents": fully_loaded_c,
                "fully_loaded_usd": _cents_to_usd(fully_loaded_c),
                "citation": citation,
            }
        )

        # Accumulate global totals
        total_fte_dec += fte_dec
        if is_direct_labor:
            direct_labor_headcount += 1
            direct_labor_fte_dec += fte_dec
            direct_labor_c += fully_loaded_c
        else:
            indirect_labor_c += fully_loaded_c

        total_base_pay_c += base_pay_c
        total_overtime_pay_c += overtime_pay_c
        total_gross_sales_c += gross_sales_c
        total_refund_clawback_c += refund_clawback_c
        total_net_comm_sales_c += net_comm_sales_c
        total_gross_comm_c += gross_comm_c
        total_net_comm_c += net_comm_c
        total_clawback_saved_c += clawback_saved_c
        total_gross_pay_c += gross_pay_c

        total_fica_ss_c += fica_ss_c
        total_fica_medicare_c += fica_medicare_c
        total_futa_suta_c += futa_suta_c
        total_workers_comp_c += workers_comp_c
        total_employer_taxes_c += employer_taxes_c
        total_benefits_match_c += benefits_match_c
        total_employer_burden_c += employer_burden_c
        total_fully_loaded_c += fully_loaded_c

        # Accumulate per-department rollup
        if department not in dept_acc:
            dept_acc[department] = {
                "employee_count": 0,
                "direct_labor_headcount": 0,
                "fte_dec": _ZERO,
                "base_pay_cents": 0,
                "overtime_pay_cents": 0,
                "net_commission_cents": 0,
                "clawback_saved_commission_cents": 0,
                "gross_pay_cents": 0,
                "employer_taxes_cents": 0,
                "benefits_match_cents": 0,
                "employer_burden_cents": 0,
                "fully_loaded_cents": 0,
            }
        d_entry = dept_acc[department]
        d_entry["employee_count"] += 1
        if is_direct_labor:
            d_entry["direct_labor_headcount"] += 1
        d_entry["fte_dec"] += fte_dec
        d_entry["base_pay_cents"] += base_pay_c
        d_entry["overtime_pay_cents"] += overtime_pay_c
        d_entry["net_commission_cents"] += net_comm_c
        d_entry["clawback_saved_commission_cents"] += clawback_saved_c
        d_entry["gross_pay_cents"] += gross_pay_c
        d_entry["employer_taxes_cents"] += employer_taxes_c
        d_entry["benefits_match_cents"] += benefits_match_c
        d_entry["employer_burden_cents"] += employer_burden_c
        d_entry["fully_loaded_cents"] += fully_loaded_c

    # 3. Build deterministically sorted department rollups (`by_department`)
    by_department: list[dict[str, Any]] = []
    for dept_name in sorted(
        dept_acc.keys(),
        key=lambda d: (-int(dept_acc[d]["fully_loaded_cents"]), d),
    ):
        acc = dept_acc[dept_name]
        d_gross_c = int(acc["gross_pay_cents"])
        d_burden_c = int(acc["employer_burden_cents"])
        d_loaded_c = int(acc["fully_loaded_cents"])
        d_share_pct = (
            _dec_to_float_2dp((Decimal(d_loaded_c) * _HUNDRED) / Decimal(total_fully_loaded_c))
            if total_fully_loaded_c > 0
            else 0.0
        )
        d_burden_pct = (
            _dec_to_float_2dp((Decimal(d_burden_c) * _HUNDRED) / Decimal(d_gross_c))
            if d_gross_c > 0
            else 0.0
        )
        by_department.append(
            {
                "department": dept_name,
                "employee_count": int(acc["employee_count"]),
                "direct_labor_headcount": int(acc["direct_labor_headcount"]),
                "fte": float(acc["fte_dec"]),
                "base_pay_cents": int(acc["base_pay_cents"]),
                "base_pay_usd": _cents_to_usd(int(acc["base_pay_cents"])),
                "overtime_pay_cents": int(acc["overtime_pay_cents"]),
                "overtime_pay_usd": _cents_to_usd(int(acc["overtime_pay_cents"])),
                "net_commission_cents": int(acc["net_commission_cents"]),
                "net_commission_usd": _cents_to_usd(int(acc["net_commission_cents"])),
                "clawback_saved_commission_cents": int(acc["clawback_saved_commission_cents"]),
                "clawback_saved_commission_usd": _cents_to_usd(
                    int(acc["clawback_saved_commission_cents"])
                ),
                "gross_pay_cents": d_gross_c,
                "gross_pay_usd": _cents_to_usd(d_gross_c),
                "employer_taxes_cents": int(acc["employer_taxes_cents"]),
                "employer_taxes_usd": _cents_to_usd(int(acc["employer_taxes_cents"])),
                "benefits_match_cents": int(acc["benefits_match_cents"]),
                "benefits_match_usd": _cents_to_usd(int(acc["benefits_match_cents"])),
                "employer_burden_cents": d_burden_c,
                "employer_burden_usd": _cents_to_usd(d_burden_c),
                "effective_burden_pct": d_burden_pct,
                "fully_loaded_cents": d_loaded_c,
                "fully_loaded_usd": _cents_to_usd(d_loaded_c),
                "share_of_payroll_pct": d_share_pct,
            }
        )

    # 4. STRICT MATHEMATICAL CONSERVATION ASSERTIONS (0c tolerance)
    employee_count = len(audited_employees)
    sum_emp_gross_c = sum(int(e["gross_pay_cents"]) for e in audited_employees)
    sum_emp_burden_c = sum(int(e["employer_burden_cents"]) for e in audited_employees)
    sum_emp_loaded_c = sum(int(e["fully_loaded_cents"]) for e in audited_employees)
    sum_dept_gross_c = sum(int(d["gross_pay_cents"]) for d in by_department)
    sum_dept_burden_c = sum(int(d["employer_burden_cents"]) for d in by_department)
    sum_dept_loaded_c = sum(int(d["fully_loaded_cents"]) for d in by_department)
    sum_dept_headcount = sum(int(d["employee_count"]) for d in by_department)

    if sum_emp_gross_c != total_gross_pay_c:
        raise AssertionError(
            f"Gross pay conservation violated: {sum_emp_gross_c} != {total_gross_pay_c}"
        )
    if total_base_pay_c + total_overtime_pay_c + total_net_comm_c != total_gross_pay_c:
        raise AssertionError(
            "Gross pay component conservation violated: "
            f"{total_base_pay_c} + {total_overtime_pay_c} + {total_net_comm_c} != {total_gross_pay_c}"
        )
    if sum_emp_burden_c != total_employer_burden_c:
        raise AssertionError(
            f"Employer burden conservation violated: {sum_emp_burden_c} != {total_employer_burden_c}"
        )
    if (
        total_fica_ss_c
        + total_fica_medicare_c
        + total_futa_suta_c
        + total_workers_comp_c
        + total_benefits_match_c
        != total_employer_burden_c
    ):
        raise AssertionError("Employer burden tax/benefits component conservation violated")
    if (
        sum_emp_loaded_c != total_fully_loaded_c
        or total_fully_loaded_c != total_gross_pay_c + total_employer_burden_c
    ):
        raise AssertionError(
            f"Fully loaded payroll conservation violated: sum={sum_emp_loaded_c}, "
            f"total={total_fully_loaded_c}, gross+burden={total_gross_pay_c + total_employer_burden_c}"
        )
    if direct_labor_c + indirect_labor_c != total_fully_loaded_c:
        raise AssertionError(
            f"Direct/indirect labor conservation violated: "
            f"{direct_labor_c} + {indirect_labor_c} != {total_fully_loaded_c}"
        )
    if (
        sum_dept_gross_c != total_gross_pay_c
        or sum_dept_burden_c != total_employer_burden_c
        or sum_dept_loaded_c != total_fully_loaded_c
        or sum_dept_headcount != employee_count
    ):
        raise AssertionError(
            "Department rollup conservation violated: "
            f"loaded={sum_dept_loaded_c} vs {total_fully_loaded_c}"
        )

    payroll_conservation_verified = True

    # 5. Balanced Double-Entry Payroll Accrual Journal
    accrual_journal = _build_accrual_journal(
        total_base_pay_cents=total_base_pay_c,
        total_overtime_pay_cents=total_overtime_pay_c,
        total_net_commission_cents=total_net_comm_c,
        total_gross_pay_cents=total_gross_pay_c,
        total_employer_burden_cents=total_employer_burden_c,
        total_fully_loaded_cents=total_fully_loaded_c,
        period_label=period_label,
    )
    journal_balanced = bool(accrual_journal["balanced"])

    # 6. Executive Labor Efficiency Metrics (safe None on zero denominators)
    total_fte = float(total_fte_dec)
    direct_labor_fte = float(direct_labor_fte_dec)

    effective_burden_pct = (
        _dec_to_float_2dp((Decimal(total_employer_burden_c) * _HUNDRED) / Decimal(total_gross_pay_c))
        if total_gross_pay_c > 0
        else 0.0
    )

    payroll_pct_of_revenue: float | None
    if net_revenue_c > 0:
        payroll_pct_of_revenue = _dec_to_float_2dp(
            (Decimal(total_fully_loaded_c) * _HUNDRED) / Decimal(net_revenue_c)
        )
    else:
        payroll_pct_of_revenue = None

    labor_efficiency_ratio: float | None
    if direct_labor_c > 0:
        labor_efficiency_ratio = _dec_to_float_2dp(
            Decimal(gross_profit_c) / Decimal(direct_labor_c)
        )
    else:
        labor_efficiency_ratio = None

    revenue_per_fte_c: int | None
    revenue_per_fte_usd: float | None
    payroll_cost_per_fte_c: int | None
    payroll_cost_per_fte_usd: float | None
    if total_fte_dec > _ZERO:
        revenue_per_fte_c = int(
            (Decimal(net_revenue_c) / total_fte_dec).quantize(_ONE, rounding=ROUND_HALF_UP)
        )
        revenue_per_fte_usd = _cents_to_usd(revenue_per_fte_c)
        payroll_cost_per_fte_c = int(
            (Decimal(total_fully_loaded_c) / total_fte_dec).quantize(_ONE, rounding=ROUND_HALF_UP)
        )
        payroll_cost_per_fte_usd = _cents_to_usd(payroll_cost_per_fte_c)
    else:
        revenue_per_fte_c = None
        revenue_per_fte_usd = None
        payroll_cost_per_fte_c = None
        payroll_cost_per_fte_usd = None

    # 7. Status classification & single-line executive summary
    if employee_count == 0:
        status = "NO_DATA"
    elif net_revenue_c > 0 and total_fully_loaded_c * 100 > net_revenue_c * 25:
        status = "LABOR_RATIO_ALERT"
    elif net_revenue_c > 0 and total_fully_loaded_c * 100 > net_revenue_c * 20:
        status = "WATCH"
    else:
        status = "HEALTHY"

    if status == "NO_DATA":
        summary = (
            f"No payroll roster employees provided for {resolved_shop} ({period_label}): "
            "Gross Pay $0.00 | Employer Burden $0.00 | Fully Loaded $0.00 | "
            "Accrual Journal BALANCED ($0.00)"
        )
    else:
        summary = (
            f"{resolved_shop} ({status}, {period_label}): "
            f"{employee_count} employees ({total_fte:.2f} FTE) | "
            f"Gross {_fmt_usd(total_gross_pay_c)} + Burden {_fmt_usd(total_employer_burden_c)} "
            f"({effective_burden_pct:.2f}%) = Fully Loaded {_fmt_usd(total_fully_loaded_c)} | "
            f"Payroll % Rev {_fmt_pct(payroll_pct_of_revenue)} | "
            f"LER {_fmt_ratio(labor_efficiency_ratio)} | "
            f"Commissions {_fmt_usd(total_net_comm_c)} (Clawback Saved {_fmt_usd(total_clawback_saved_c)})"
        )

    commission_summary: dict[str, Any] = {
        "commissioned_headcount": commissioned_headcount,
        "total_gross_sales_cents": total_gross_sales_c,
        "total_gross_sales_usd": _cents_to_usd(total_gross_sales_c),
        "total_refund_clawback_cents": total_refund_clawback_c,
        "total_refund_clawback_usd": _cents_to_usd(total_refund_clawback_c),
        "total_net_commissionable_sales_cents": total_net_comm_sales_c,
        "total_net_commissionable_sales_usd": _cents_to_usd(total_net_comm_sales_c),
        "total_gross_commission_cents": total_gross_comm_c,
        "total_gross_commission_usd": _cents_to_usd(total_gross_comm_c),
        "total_net_commission_cents": total_net_comm_c,
        "total_net_commission_usd": _cents_to_usd(total_net_comm_c),
        "total_clawback_saved_commission_cents": total_clawback_saved_c,
        "total_clawback_saved_commission_usd": _cents_to_usd(total_clawback_saved_c),
        "tiers": [
            {
                "floor_cents": floor_c,
                "floor_usd": _cents_to_usd(floor_c),
                "ceiling_cents": ceil_c,
                "ceiling_usd": _cents_to_usd(ceil_c) if ceil_c is not None else None,
                "rate_pct": float(rate_pct),
            }
            for floor_c, ceil_c, rate_pct in active_tiers
        ],
    }

    return {
        "schema_version": PAYROLL_SCHEMA_VERSION,
        "shop": resolved_shop,
        "period_label": period_label,
        "status": status,
        "employee_count": employee_count,
        "direct_labor_headcount": direct_labor_headcount,
        "total_fte": total_fte,
        "direct_labor_fte": direct_labor_fte,
        "net_revenue_cents": net_revenue_c,
        "net_revenue_usd": _cents_to_usd(net_revenue_c),
        "gross_profit_cents": gross_profit_c,
        "gross_profit_usd": _cents_to_usd(gross_profit_c),
        "total_base_pay_cents": total_base_pay_c,
        "total_base_pay_usd": _cents_to_usd(total_base_pay_c),
        "total_overtime_pay_cents": total_overtime_pay_c,
        "total_overtime_pay_usd": _cents_to_usd(total_overtime_pay_c),
        "total_gross_sales_cents": total_gross_sales_c,
        "total_gross_sales_usd": _cents_to_usd(total_gross_sales_c),
        "total_refund_clawback_cents": total_refund_clawback_c,
        "total_refund_clawback_usd": _cents_to_usd(total_refund_clawback_c),
        "total_net_commissionable_sales_cents": total_net_comm_sales_c,
        "total_net_commissionable_sales_usd": _cents_to_usd(total_net_comm_sales_c),
        "total_gross_commission_cents": total_gross_comm_c,
        "total_gross_commission_usd": _cents_to_usd(total_gross_comm_c),
        "total_net_commission_cents": total_net_comm_c,
        "total_net_commission_usd": _cents_to_usd(total_net_comm_c),
        "total_clawback_saved_commission_cents": total_clawback_saved_c,
        "total_clawback_saved_commission_usd": _cents_to_usd(total_clawback_saved_c),
        "total_gross_pay_cents": total_gross_pay_c,
        "total_gross_pay_usd": _cents_to_usd(total_gross_pay_c),
        "total_fica_ss_cents": total_fica_ss_c,
        "total_fica_ss_usd": _cents_to_usd(total_fica_ss_c),
        "total_fica_medicare_cents": total_fica_medicare_c,
        "total_fica_medicare_usd": _cents_to_usd(total_fica_medicare_c),
        "total_futa_suta_cents": total_futa_suta_c,
        "total_futa_suta_usd": _cents_to_usd(total_futa_suta_c),
        "total_workers_comp_cents": total_workers_comp_c,
        "total_workers_comp_usd": _cents_to_usd(total_workers_comp_c),
        "total_employer_taxes_cents": total_employer_taxes_c,
        "total_employer_taxes_usd": _cents_to_usd(total_employer_taxes_c),
        "total_benefits_match_cents": total_benefits_match_c,
        "total_benefits_match_usd": _cents_to_usd(total_benefits_match_c),
        "total_employer_burden_cents": total_employer_burden_c,
        "total_employer_burden_usd": _cents_to_usd(total_employer_burden_c),
        "total_fully_loaded_cents": total_fully_loaded_c,
        "total_fully_loaded_usd": _cents_to_usd(total_fully_loaded_c),
        "direct_labor_cents": direct_labor_c,
        "direct_labor_usd": _cents_to_usd(direct_labor_c),
        "indirect_labor_cents": indirect_labor_c,
        "indirect_labor_usd": _cents_to_usd(indirect_labor_c),
        "effective_burden_pct": effective_burden_pct,
        "payroll_pct_of_revenue": payroll_pct_of_revenue,
        "labor_efficiency_ratio": labor_efficiency_ratio,
        "revenue_per_fte_cents": revenue_per_fte_c,
        "revenue_per_fte_usd": revenue_per_fte_usd,
        "payroll_cost_per_fte_cents": payroll_cost_per_fte_c,
        "payroll_cost_per_fte_usd": payroll_cost_per_fte_usd,
        "payroll_conservation_verified": payroll_conservation_verified,
        "journal_balanced": journal_balanced,
        "employees": audited_employees,
        "by_department": by_department,
        "commission_summary": commission_summary,
        "tax_cap_events": tax_cap_events,
        "accrual_journal": accrual_journal,
        "summary": summary,
        "deterministic": True,
        "offline": True,
        "free": True,
    }


# ---------------------------------------------------------------------------
# Terminal & Markdown Renderers
# ---------------------------------------------------------------------------


def render_payroll_terminal(report: dict[str, Any]) -> str:
    """Render a crisp monospace terminal dashboard for Payroll Burden, Commissions & LER."""
    rep = _as_dict(report)
    shop = _clean_single_line(rep.get("shop") or _DEFAULT_SHOP)
    period = _clean_single_line(rep.get("period_label") or "")
    schema = _clean_single_line(rep.get("schema_version") or PAYROLL_SCHEMA_VERSION)
    status = _clean_single_line(rep.get("status") or "NO_DATA")
    summary = _clean_single_line(rep.get("summary") or "")

    employees = [e for e in (rep.get("employees") or []) if isinstance(e, dict)]
    by_dept = [d for d in (rep.get("by_department") or []) if isinstance(d, dict)]
    journal = _as_dict(rep.get("accrual_journal"))
    journal_entries = [e for e in (journal.get("entries") or []) if isinstance(e, dict)]

    emp_count = int(rep.get("employee_count", len(employees)) or 0)
    total_fte = _float_field(rep, "total_fte") or 0.0
    net_rev_c = _cents_field(rep, "net_revenue_cents", "net_revenue_usd")
    gp_c = _cents_field(rep, "gross_profit_cents", "gross_profit_usd")
    gross_c = _cents_field(rep, "total_gross_pay_cents", "total_gross_pay_usd")
    burden_c = _cents_field(rep, "total_employer_burden_cents", "total_employer_burden_usd")
    loaded_c = _cents_field(rep, "total_fully_loaded_cents", "total_fully_loaded_usd")
    comm_c = _cents_field(rep, "total_net_commission_cents", "total_net_commission_usd")
    claw_saved_c = _cents_field(
        rep, "total_clawback_saved_commission_cents", "total_clawback_saved_commission_usd"
    )
    direct_c = _cents_field(rep, "direct_labor_cents", "direct_labor_usd")
    rev_per_fte_c = _opt_cents_field(rep, "revenue_per_fte_cents", "revenue_per_fte_usd")

    eff_burden_pct = _float_field(rep, "effective_burden_pct")
    payroll_rev_pct = _float_field(rep, "payroll_pct_of_revenue")
    ler = _float_field(rep, "labor_efficiency_ratio")

    j_dr_c = _cents_field(journal, "debits_cents", "debits_usd")
    j_cr_c = _cents_field(journal, "credits_cents", "credits_usd")

    cons_badge = (
        "VERIFIED (0c drift)" if bool(rep.get("payroll_conservation_verified")) else "UNVERIFIED"
    )
    j_badge = (
        f"BALANCED ({_fmt_usd(j_dr_c)})"
        if bool(rep.get("journal_balanced")) and j_dr_c == j_cr_c
        else "UNBALANCED"
    )

    bar = "=" * 124
    sep = "-" * 124
    lines: list[str] = [
        bar,
        f"OMNI-ONE EMPLOYER PAYROLL BURDEN, COMMISSIONS & LER ENGINE | {shop} | {status} | {period} | {schema}",
        summary or f"Payroll burden audit report ({status})",
        bar,
        (
            f"  Headcount: {emp_count} ({total_fte:.2f} FTE) | Gross Pay: {_fmt_usd(gross_c)} | "
            f"Employer Burden: {_fmt_usd(burden_c)} ({_fmt_pct(eff_burden_pct)}) | "
            f"Fully Loaded: {_fmt_usd(loaded_c)}"
        ),
        (
            f"  Net Revenue: {_fmt_usd(net_rev_c)} | Gross Profit: {_fmt_usd(gp_c)} | "
            f"Payroll % Rev: {_fmt_pct(payroll_rev_pct)} | Direct Labor: {_fmt_usd(direct_c)} | "
            f"LER: {_fmt_ratio(ler)} | Rev/FTE: {_fmt_opt_usd(rev_per_fte_c)}"
        ),
        (
            f"  Net Commissions: {_fmt_usd(comm_c)} | Clawback Saved: {_fmt_usd(claw_saved_c)} | "
            f"Conservation: {cons_badge} | Accrual Journal: {j_badge}"
        ),
    ]

    if status == "NO_DATA" and not employees and not journal_entries:
        lines.extend(["", "  No payroll roster employees provided.", bar])
        return "\n".join(lines) + "\n"

    # 1. Employee Payroll Register & Fully-Loaded Burden
    lines.extend(["", f"1. EMPLOYEE PAYROLL BURDEN REGISTER ({len(employees)} EMPLOYEE(S))", sep])
    lines.append(
        f"  {'ID':<8} {'Name':<16} {'Dept':<12} {'FTE':>4} {'Base+OT':>11} {'Net Comm':>10} "
        f"{'Gross Pay':>11} {'Emp Tax':>10} {'Benefits':>10} {'Burden':>10} {'Loaded':>12}"
    )
    lines.append(sep)
    for emp in employees:
        eid = _clean_single_line(emp.get("employee_id") or "")[:8]
        ename = _clean_single_line(emp.get("name") or "")[:16]
        dept = _clean_single_line(emp.get("department") or "")[:12]
        fte_val = _float_field(emp, "fte") or 0.0
        base_ot_c = _cents_field(emp, "base_pay_cents", "base_pay_usd") + _cents_field(
            emp, "overtime_pay_cents", "overtime_pay_usd"
        )
        e_comm_c = _cents_field(emp, "net_commission_cents", "net_commission_usd")
        e_gross_c = _cents_field(emp, "gross_pay_cents", "gross_pay_usd")
        e_tax_c = _cents_field(emp, "employer_taxes_cents", "employer_taxes_usd")
        e_ben_c = _cents_field(emp, "benefits_match_cents", "benefits_match_usd")
        e_burd_c = _cents_field(emp, "employer_burden_cents", "employer_burden_usd")
        e_load_c = _cents_field(emp, "fully_loaded_cents", "fully_loaded_usd")
        lines.append(
            f"  {eid:<8} {ename:<16} {dept:<12} {fte_val:>4.1f} {_fmt_usd(base_ot_c):>11} "
            f"{_fmt_usd(e_comm_c):>10} {_fmt_usd(e_gross_c):>11} {_fmt_usd(e_tax_c):>10} "
            f"{_fmt_usd(e_ben_c):>10} {_fmt_usd(e_burd_c):>10} {_fmt_usd(e_load_c):>12}"
        )
        cite = _clean_single_line(emp.get("citation") or "")
        ss_c = _cents_field(emp, "fica_ss_cents", "fica_ss_usd")
        med_c = _cents_field(emp, "fica_medicare_cents", "fica_medicare_usd")
        futa_c = _cents_field(emp, "futa_suta_cents", "futa_suta_usd")
        wc_c = _cents_field(emp, "workers_comp_cents", "workers_comp_usd")
        flags: list[str] = []
        if bool(emp.get("is_direct_labor")):
            flags.append("DIRECT_LABOR")
        if bool(emp.get("fica_ss_capped")):
            flags.append("SS_CAP_HIT")
        if bool(emp.get("futa_suta_capped")):
            flags.append("FUTA_CAP_HIT")
        flag_str = f" | Flags: {', '.join(flags)}" if flags else ""
        lines.append(
            f"      Taxes: SS {_fmt_usd(ss_c)}, Med {_fmt_usd(med_c)}, "
            f"FUTA/SUTA {_fmt_usd(futa_c)}, WC {_fmt_usd(wc_c)}{flag_str} | {cite}"
        )
    lines.append(sep)
    total_base_ot_c = _cents_field(rep, "total_base_pay_cents", "total_base_pay_usd") + _cents_field(
        rep, "total_overtime_pay_cents", "total_overtime_pay_usd"
    )
    total_tax_c = _cents_field(rep, "total_employer_taxes_cents", "total_employer_taxes_usd")
    total_ben_c = _cents_field(rep, "total_benefits_match_cents", "total_benefits_match_usd")
    lines.append(
        f"  {'TOTAL':<8} {'0c Conservation':<16} {'ALL DEPTS':<12} {total_fte:>4.1f} "
        f"{_fmt_usd(total_base_ot_c):>11} {_fmt_usd(comm_c):>10} {_fmt_usd(gross_c):>11} "
        f"{_fmt_usd(total_tax_c):>10} {_fmt_usd(total_ben_c):>10} {_fmt_usd(burden_c):>10} "
        f"{_fmt_usd(loaded_c):>12}"
    )

    # 2. Marginal Commissions & Refund Clawback Savings
    commissioned_emps = [
        e
        for e in employees
        if _cents_field(e, "gross_sales_cents", "gross_sales_usd") > 0
        or _cents_field(e, "net_commission_cents", "net_commission_usd") > 0
    ]
    if commissioned_emps:
        lines.extend(["", f"2. MARGINAL COMMISSIONS & REFUND CLAWBACKS ({len(commissioned_emps)} REP(S))", sep])
        lines.append(
            f"  {'ID':<8} {'Name':<18} {'Gross Sales':>13} {'Clawback':>12} {'Net Sales':>13} "
            f"{'Gross Comm':>12} {'Net Comm':>12} {'Saved':>11} {'Eff %':>7}"
        )
        lines.append(sep)
        for emp in commissioned_emps:
            eid = _clean_single_line(emp.get("employee_id") or "")[:8]
            ename = _clean_single_line(emp.get("name") or "")[:18]
            gs_c = _cents_field(emp, "gross_sales_cents", "gross_sales_usd")
            cb_c = _cents_field(emp, "refund_clawback_cents", "refund_clawback_usd")
            ns_c = _cents_field(
                emp, "net_commissionable_sales_cents", "net_commissionable_sales_usd"
            )
            gc_c = _cents_field(emp, "gross_commission_cents", "gross_commission_usd")
            nc_c = _cents_field(emp, "net_commission_cents", "net_commission_usd")
            sv_c = _cents_field(
                emp, "clawback_saved_commission_cents", "clawback_saved_commission_usd"
            )
            er = _float_field(emp, "effective_commission_rate_pct")
            lines.append(
                f"  {eid:<8} {ename:<18} {_fmt_usd(gs_c):>13} {_fmt_usd(cb_c):>12} "
                f"{_fmt_usd(ns_c):>13} {_fmt_usd(gc_c):>12} {_fmt_usd(nc_c):>12} "
                f"{_fmt_usd(sv_c):>11} {_fmt_pct(er):>7}"
            )

    # 3. Department Payroll Rollup
    lines.extend(["", f"3. DEPARTMENT PAYROLL ROLLUP ({len(by_dept)} DEPARTMENT(S))", sep])
    if not by_dept:
        lines.append("  No departments recorded.")
    else:
        lines.append(
            f"  {'Department':<16} {'HC':>4} {'FTE':>5} {'Gross Pay':>13} {'Emp Burden':>13} "
            f"{'Burden %':>9} {'Fully Loaded':>14} {'Share %':>9}"
        )
        lines.append(sep)
        for dept_row in by_dept:
            dname = _clean_single_line(dept_row.get("department") or "")[:16]
            dhc = int(dept_row.get("employee_count", 0) or 0)
            dfte = _float_field(dept_row, "fte") or 0.0
            dg = _cents_field(dept_row, "gross_pay_cents", "gross_pay_usd")
            db = _cents_field(dept_row, "employer_burden_cents", "employer_burden_usd")
            dbp = _float_field(dept_row, "effective_burden_pct")
            dl = _cents_field(dept_row, "fully_loaded_cents", "fully_loaded_usd")
            dsp = _float_field(dept_row, "share_of_payroll_pct")
            lines.append(
                f"  {dname:<16} {dhc:>4} {dfte:>5.1f} {_fmt_usd(dg):>13} {_fmt_usd(db):>13} "
                f"{_fmt_pct(dbp):>9} {_fmt_usd(dl):>14} {_fmt_pct(dsp):>9}"
            )

    # 4. Balanced Double-Entry Payroll Accrual Journal
    lines.extend(["", f"4. BALANCED DOUBLE-ENTRY PAYROLL ACCRUAL JOURNAL ({j_badge})", sep])
    if not journal_entries:
        lines.append("  No journal entries posted.")
    else:
        lines.append(
            f"  {'Acct':<6} {'Account Name':<36} {'Debit':>14} {'Credit':>14} {'Citation':<26}"
        )
        lines.append(sep)
        for entry in journal_entries:
            code = _clean_single_line(entry.get("account_code") or "")[:6]
            aname = _clean_single_line(entry.get("account_name") or "")[:36]
            dr_c = _cents_field(entry, "debit_cents", "debit_usd")
            cr_c = _cents_field(entry, "credit_cents", "credit_usd")
            cite = _clean_single_line(entry.get("citation") or "")
            dr_s = _fmt_usd(dr_c) if dr_c > 0 else ""
            cr_s = _fmt_usd(cr_c) if cr_c > 0 else ""
            lines.append(f"  {code:<6} {aname:<36} {dr_s:>14} {cr_s:>14} {cite}")
        lines.append(sep)
        lines.append(
            f"  {'TOTAL':<6} {'Double-Entry Tie-Out (0c imbalance)':<36} "
            f"{_fmt_usd(j_dr_c):>14} {_fmt_usd(j_cr_c):>14}"
        )

    lines.append(bar)
    return "\n".join(lines) + "\n"


def render_payroll_markdown(report: dict[str, Any]) -> str:
    """Render a CFO/CPA/PR-ready Markdown report for Payroll Burden, Commissions & LER."""
    rep = _as_dict(report)
    shop = _md_escape(rep.get("shop") or _DEFAULT_SHOP)
    period = _md_escape(rep.get("period_label") or "")
    schema = _md_escape(rep.get("schema_version") or PAYROLL_SCHEMA_VERSION)
    status = _md_escape(rep.get("status") or "NO_DATA")
    summary = _clean_single_line(rep.get("summary") or "")

    employees = [e for e in (rep.get("employees") or []) if isinstance(e, dict)]
    by_dept = [d for d in (rep.get("by_department") or []) if isinstance(d, dict)]
    journal = _as_dict(rep.get("accrual_journal"))
    journal_entries = [e for e in (journal.get("entries") or []) if isinstance(e, dict)]

    emp_count = int(rep.get("employee_count", len(employees)) or 0)
    total_fte = _float_field(rep, "total_fte") or 0.0
    net_rev_c = _cents_field(rep, "net_revenue_cents", "net_revenue_usd")
    gp_c = _cents_field(rep, "gross_profit_cents", "gross_profit_usd")
    gross_c = _cents_field(rep, "total_gross_pay_cents", "total_gross_pay_usd")
    burden_c = _cents_field(rep, "total_employer_burden_cents", "total_employer_burden_usd")
    loaded_c = _cents_field(rep, "total_fully_loaded_cents", "total_fully_loaded_usd")
    comm_c = _cents_field(rep, "total_net_commission_cents", "total_net_commission_usd")
    claw_saved_c = _cents_field(
        rep, "total_clawback_saved_commission_cents", "total_clawback_saved_commission_usd"
    )
    direct_c = _cents_field(rep, "direct_labor_cents", "direct_labor_usd")
    rev_per_fte_c = _opt_cents_field(rep, "revenue_per_fte_cents", "revenue_per_fte_usd")

    eff_burden_pct = _float_field(rep, "effective_burden_pct")
    payroll_rev_pct = _float_field(rep, "payroll_pct_of_revenue")
    ler = _float_field(rep, "labor_efficiency_ratio")

    j_dr_c = _cents_field(journal, "debits_cents", "debits_usd")
    j_cr_c = _cents_field(journal, "credits_cents", "credits_usd")

    cons_badge = (
        "VERIFIED (`0` cents drift)"
        if bool(rep.get("payroll_conservation_verified"))
        else "UNVERIFIED"
    )
    j_badge = (
        f"BALANCED (`{_fmt_usd(j_dr_c)}` == `{_fmt_usd(j_cr_c)}`)"
        if bool(rep.get("journal_balanced")) and j_dr_c == j_cr_c
        else "UNBALANCED"
    )

    lines: list[str] = [
        f"## Omni-One Employer Payroll Burden, Tiered Commissions & LER Engine: {shop}",
        "",
        f"> **{summary or f'Payroll burden audit report ({status})'}**",
        "",
        (
            f"- **Status**: `{status}` | **Period**: `{period}` | **Schema**: `{schema}` | "
            f"**Conservation**: {cons_badge} | **Accrual Journal**: {j_badge}"
        ),
        (
            f"- **Fully-Loaded Payroll**: Headcount `{emp_count}` (`{total_fte:.2f}` FTE) | "
            f"Gross Pay **`{_fmt_usd(gross_c)}`** + Employer Burden **`{_fmt_usd(burden_c)}`** "
            f"(`{_fmt_pct(eff_burden_pct)}`) = Fully Loaded **`{_fmt_usd(loaded_c)}`**"
        ),
        (
            f"- **Labor Efficiency & Commissions**: Net Revenue `{_fmt_usd(net_rev_c)}` | "
            f"Gross Profit `{_fmt_usd(gp_c)}` | Payroll % of Revenue **`{_fmt_pct(payroll_rev_pct)}`** | "
            f"Direct Labor `{_fmt_usd(direct_c)}` | LER **`{_fmt_ratio(ler)}`** | "
            f"Rev/FTE `{_fmt_opt_usd(rev_per_fte_c)}` | "
            f"Net Commissions `{_fmt_usd(comm_c)}` (Clawback Saved `{_fmt_usd(claw_saved_c)}`)"
        ),
    ]

    if status == "NO_DATA" and not employees and not journal_entries:
        lines.extend(["", "_No payroll roster employees provided._"])
        return "\n".join(lines).rstrip() + "\n"

    # 1. Employee Payroll Register table
    lines.extend(["", f"### 1. Employee Payroll Burden Register (`{len(employees)}` employee(s))", ""])
    lines.extend(
        [
            (
                "| Employee ID | Name | Role | Dept | FTE | Base + OT | Net Comm | "
                "Gross Pay | FICA SS | Medicare | FUTA/SUTA | WC | Benefits | Burden | Fully Loaded | Citation |"
            ),
            "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
        ]
    )
    for emp in employees:
        eid = _md_escape(emp.get("employee_id") or "")
        ename = _md_escape(emp.get("name") or "")
        erole = _md_escape(emp.get("role") or "")
        dept = _md_escape(emp.get("department") or "")
        fte_val = _float_field(emp, "fte") or 0.0
        base_ot_c = _cents_field(emp, "base_pay_cents", "base_pay_usd") + _cents_field(
            emp, "overtime_pay_cents", "overtime_pay_usd"
        )
        e_comm_c = _cents_field(emp, "net_commission_cents", "net_commission_usd")
        e_gross_c = _cents_field(emp, "gross_pay_cents", "gross_pay_usd")
        e_ss_c = _cents_field(emp, "fica_ss_cents", "fica_ss_usd")
        e_med_c = _cents_field(emp, "fica_medicare_cents", "fica_medicare_usd")
        e_futa_c = _cents_field(emp, "futa_suta_cents", "futa_suta_usd")
        e_wc_c = _cents_field(emp, "workers_comp_cents", "workers_comp_usd")
        e_ben_c = _cents_field(emp, "benefits_match_cents", "benefits_match_usd")
        e_burd_c = _cents_field(emp, "employer_burden_cents", "employer_burden_usd")
        e_load_c = _cents_field(emp, "fully_loaded_cents", "fully_loaded_usd")
        cite = _md_escape(emp.get("citation") or "")
        lines.append(
            f"| `{eid}` | {ename} | {erole} | `{dept}` | {fte_val:.1f} | {_fmt_usd(base_ot_c)} | "
            f"{_fmt_usd(e_comm_c)} | **{_fmt_usd(e_gross_c)}** | {_fmt_usd(e_ss_c)} | "
            f"{_fmt_usd(e_med_c)} | {_fmt_usd(e_futa_c)} | {_fmt_usd(e_wc_c)} | "
            f"{_fmt_usd(e_ben_c)} | {_fmt_usd(e_burd_c)} | **{_fmt_usd(e_load_c)}** | `{cite}` |"
        )
    total_base_ot_c = _cents_field(rep, "total_base_pay_cents", "total_base_pay_usd") + _cents_field(
        rep, "total_overtime_pay_cents", "total_overtime_pay_usd"
    )
    total_ss_c = _cents_field(rep, "total_fica_ss_cents", "total_fica_ss_usd")
    total_med_c = _cents_field(rep, "total_fica_medicare_cents", "total_fica_medicare_usd")
    total_futa_c = _cents_field(rep, "total_futa_suta_cents", "total_futa_suta_usd")
    total_wc_c = _cents_field(rep, "total_workers_comp_cents", "total_workers_comp_usd")
    total_ben_c = _cents_field(rep, "total_benefits_match_cents", "total_benefits_match_usd")
    lines.append(
        f"| **TOTAL** | **Exact `0c` Conservation** | | | **{total_fte:.1f}** | "
        f"**{_fmt_usd(total_base_ot_c)}** | **{_fmt_usd(comm_c)}** | **{_fmt_usd(gross_c)}** | "
        f"**{_fmt_usd(total_ss_c)}** | **{_fmt_usd(total_med_c)}** | **{_fmt_usd(total_futa_c)}** | "
        f"**{_fmt_usd(total_wc_c)}** | **{_fmt_usd(total_ben_c)}** | **{_fmt_usd(burden_c)}** | "
        f"**{_fmt_usd(loaded_c)}** | |"
    )

    # 2. Marginal Commissions & Refund Clawbacks table
    commissioned_emps = [
        e
        for e in employees
        if _cents_field(e, "gross_sales_cents", "gross_sales_usd") > 0
        or _cents_field(e, "net_commission_cents", "net_commission_usd") > 0
    ]
    if commissioned_emps:
        lines.extend(
            ["", f"### 2. Marginal Commissions & Refund Clawbacks (`{len(commissioned_emps)}` rep(s))", ""]
        )
        lines.extend(
            [
                "| Employee ID | Name | Gross Sales | Refund Clawback | Net Commissionable | Gross Commission | Net Commission | Clawback Saved | Effective Rate |",
                "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for emp in commissioned_emps:
            eid = _md_escape(emp.get("employee_id") or "")
            ename = _md_escape(emp.get("name") or "")
            gs_c = _cents_field(emp, "gross_sales_cents", "gross_sales_usd")
            cb_c = _cents_field(emp, "refund_clawback_cents", "refund_clawback_usd")
            ns_c = _cents_field(
                emp, "net_commissionable_sales_cents", "net_commissionable_sales_usd"
            )
            gc_c = _cents_field(emp, "gross_commission_cents", "gross_commission_usd")
            nc_c = _cents_field(emp, "net_commission_cents", "net_commission_usd")
            sv_c = _cents_field(
                emp, "clawback_saved_commission_cents", "clawback_saved_commission_usd"
            )
            er = _float_field(emp, "effective_commission_rate_pct")
            lines.append(
                f"| `{eid}` | {ename} | {_fmt_usd(gs_c)} | {_fmt_usd(cb_c)} | "
                f"**{_fmt_usd(ns_c)}** | {_fmt_usd(gc_c)} | **{_fmt_usd(nc_c)}** | "
                f"{_fmt_usd(sv_c)} | {_fmt_pct(er)} |"
            )

    # 3. Department Payroll Rollup table
    lines.extend(["", f"### 3. Department Payroll Rollup (`{len(by_dept)}` department(s))", ""])
    if not by_dept:
        lines.append("_No departments recorded._")
    else:
        lines.extend(
            [
                "| Department | Headcount | FTE | Gross Pay | Employer Burden | Burden % | Fully Loaded | Share of Payroll |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for dept_row in by_dept:
            dname = _md_escape(dept_row.get("department") or "")
            dhc = int(dept_row.get("employee_count", 0) or 0)
            dfte = _float_field(dept_row, "fte") or 0.0
            dg = _cents_field(dept_row, "gross_pay_cents", "gross_pay_usd")
            db = _cents_field(dept_row, "employer_burden_cents", "employer_burden_usd")
            dbp = _float_field(dept_row, "effective_burden_pct")
            dl = _cents_field(dept_row, "fully_loaded_cents", "fully_loaded_usd")
            dsp = _float_field(dept_row, "share_of_payroll_pct")
            lines.append(
                f"| `{dname}` | {dhc} | {dfte:.1f} | {_fmt_usd(dg)} | {_fmt_usd(db)} | "
                f"{_fmt_pct(dbp)} | **{_fmt_usd(dl)}** | {_fmt_pct(dsp)} |"
            )

    # 4. Balanced Double-Entry Payroll Accrual Journal table
    lines.extend(["", "### 4. Balanced Double-Entry Payroll Accrual Journal", ""])
    if not journal_entries:
        lines.append("_No journal entries posted._")
    else:
        lines.extend(
            [
                "| Account | Account Name | Debit | Credit | Memo | Citation |",
                "| --- | --- | ---: | ---: | --- | --- |",
            ]
        )
        for entry in journal_entries:
            code = _md_escape(entry.get("account_code") or "")
            aname = _md_escape(entry.get("account_name") or "")
            dr_c = _cents_field(entry, "debit_cents", "debit_usd")
            cr_c = _cents_field(entry, "credit_cents", "credit_usd")
            memo = _md_escape(entry.get("memo") or "")
            cite = _md_escape(entry.get("citation") or "")
            dr_s = _fmt_usd(dr_c) if dr_c > 0 else ""
            cr_s = _fmt_usd(cr_c) if cr_c > 0 else ""
            lines.append(f"| `{code}` | {aname} | {dr_s} | {cr_s} | {memo} | `{cite}` |")
        lines.append(
            f"| **TOTAL** | **Balanced Double-Entry Tie-Out (`0c` imbalance)** | "
            f"**{_fmt_usd(j_dr_c)}** | **{_fmt_usd(j_cr_c)}** | | |"
        )

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "PAYROLL_SCHEMA_VERSION",
    "EMPLOYER_TAX_DEFAULTS",
    "DEFAULT_COMMISSION_TIERS",
    "PAYROLL_STATUSES",
    "PAYROLL_CHART_OF_ACCOUNTS",
    "calculate_marginal_commission_cents",
    "make_demo_payroll_roster",
    "audit_payroll_burden",
    "render_payroll_terminal",
    "render_payroll_markdown",
]
