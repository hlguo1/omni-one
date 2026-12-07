"""
IRS Form 1099-K <-> Schedule C Reconciliation & Quarterly 1040-ES Engine (Pure Sidecar).
========================================================================================
Translates one or more sealed Omni-One Daily Closes into a CPA-ready IRS Form 1099-K
Box 1a reconciliation bridge, exact Schedule C (Form 1040) line-item summary,
Schedule SE + federal/state tax liability estimate, exact 4-quarter Form 1040-ES
payment voucher schedule, and Tax Reserve Vault coverage gap analysis.

Why this exists:
  Every January, marketplaces (Shopify, Etsy, Amazon, TikTok Shop, Stripe, PayPal)
  issue Form 1099-K reporting **gross** payment volume — including collected sales tax,
  refunded orders, platform fees, and shipping labels before COGS. Sellers who enter
  raw 1099-K gross without reconciling deductions risk overpaying thousands in tax,
  while sellers who report net bank deposits on Schedule C Line 1 risk automated IRS
  CP2000 underreporting notices.

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`): zero IEEE-754
  floating-point drift across multi-close rollups, Schedule C deductions, SE tax,
  and 4-quarter 1040-ES penny allocations.
- Exact algebraic conservation verified on every run (`reconciliation_verified: True`,
  `residual_cents == 0`):
    `line_1 - line_2 - sales_tax_passthrough - line_4_cogs - line_10_fees
     - line_27a_shipping - line_27b_other - line_30_home_office == line_31_net_profit`
- Exact quarterly voucher conservation:
    `sum(v["amount_cents"] for v in quarterly_vouchers) == total_estimated_tax_cents`
- Anchors every aggregated close to its Verifiable Close Protocol (`close_digest`).
- Pure sidecar: NEVER mutates caller `closes` or `other_deductions`.
- Zero third-party dependencies, zero LLM arithmetic, offline, $0, Python 3.10+.
"""
from __future__ import annotations

import csv
import io
import math
import random
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from omni_one.core.proof import GENESIS_CHAIN, build_close_proof, compute_close_digest, proof_summary

TAX_SEASON_SCHEMA_VERSION = "tax-season-1.0"

SE_TAX_NET_EARNINGS_FACTOR = Decimal("0.9235")
SE_TAX_RATE = Decimal("0.153")

QUARTERLY_DUE_DATES: tuple[dict[str, Any], ...] = (
    {
        "quarter": "Q1",
        "period_label": "Jan 1 - Mar 31",
        "month": 4,
        "day": 15,
        "year_offset": 0,
        "due_label": "Apr 15",
    },
    {
        "quarter": "Q2",
        "period_label": "Apr 1 - May 31",
        "month": 6,
        "day": 15,
        "year_offset": 0,
        "due_label": "Jun 15",
    },
    {
        "quarter": "Q3",
        "period_label": "Jun 1 - Aug 31",
        "month": 9,
        "day": 15,
        "year_offset": 0,
        "due_label": "Sep 15",
    },
    {
        "quarter": "Q4",
        "period_label": "Sep 1 - Dec 31",
        "month": 1,
        "day": 15,
        "year_offset": 1,
        "due_label": "Jan 15 (next year)",
    },
)

TAX_DISCLAIMER = (
    "Deterministic bookkeeping estimate prepared from seller records and user-supplied "
    "tax rates for CPA review; not tax, legal, or accounting advice."
)

_CENT = Decimal("0.01")
_ONE = Decimal(1)
_HUNDRED = Decimal(100)
_VARIANCE_TOLERANCE_CENTS = 100  # $1.00 rounding tolerance for 1099-K Box 1a matching

_MONTH_END_DAYS: tuple[tuple[int, int, str], ...] = (
    (1, 31, "0.78"),
    (2, 28, "0.75"),
    (3, 31, "0.88"),
    (4, 30, "0.92"),
    (5, 31, "0.98"),
    (6, 30, "0.95"),
    (7, 31, "0.90"),
    (8, 31, "0.96"),
    (9, 30, "1.02"),
    (10, 31, "1.12"),
    (11, 30, "1.38"),
    (12, 31, "1.46"),
)


# ---------------------------------------------------------------------------
# Exact Decimal & integer-cent utilities (idiomatic to accounting_ledger.py)
# ---------------------------------------------------------------------------


def _to_decimal(value: Any) -> Decimal:
    """Parse any scalar into a finite `Decimal` (invalid/non-finite -> 0)."""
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
        if raw.startswith("$"):
            raw = raw[1:].strip()
        elif raw.startswith("-$"):
            raw = "-" + raw[2:].strip()
        elif raw.startswith("+$"):
            raw = raw[2:].strip()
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


def _round_cents(dec: Decimal) -> int:
    """Round an exact cent-denominated `Decimal` to integer cents (`ROUND_HALF_UP`)."""
    if dec.is_nan() or dec.is_infinite():
        return 0
    return int(dec.quantize(_ONE, rounding=ROUND_HALF_UP))


def _cents_to_usd(cents: int) -> float:
    return float(Decimal(cents) / _HUNDRED)


def _cents_to_str(cents: int) -> str:
    return f"{Decimal(cents) / _HUNDRED:.2f}"


def _fmt_usd(cents: int, *, signed: bool = False) -> str:
    val = abs(Decimal(cents)) / _HUNDRED
    if signed:
        prefix = "+" if cents >= 0 else "-"
        return f"{prefix}${val:,.2f}"
    prefix = "-" if cents < 0 else ""
    return f"{prefix}${val:,.2f}"


def _pct_2dp(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        return 0.0
    val = (Decimal(numerator) * _HUNDRED / Decimal(denominator)).quantize(_CENT, rounding=ROUND_HALF_UP)
    return float(val)


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _validate_finite_number(
    value: Any,
    name: str,
    *,
    min_value: Decimal | None = None,
    max_value: Decimal | None = None,
) -> Decimal:
    """Validate that a caller-supplied numeric argument is finite and within bounds."""
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        raise ValueError(f"{name} must be finite, got {value!r}")
    dec = Decimal(str(value)) if isinstance(value, float) else Decimal(value)
    if dec.is_nan() or dec.is_infinite():
        raise ValueError(f"{name} must be finite, got {value!r}")
    if min_value is not None and dec < min_value:
        raise ValueError(f"{name} must be >= {min_value}, got {value!r}")
    if max_value is not None and dec > max_value:
        raise ValueError(f"{name} must be <= {max_value}, got {value!r}")
    return dec


def _validate_tax_year(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"tax_year must be an integer >= 2000, got {value!r}")
    if value < 2000 or value > 9998:
        raise ValueError(f"tax_year must be between 2000 and 9998, got {value!r}")
    return value


def _safe_int(value: Any) -> int:
    if value is None or isinstance(value, bool):
        return 0
    if isinstance(value, int):
        return value
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return 0
    try:
        return int(_to_decimal(value))
    except (ValueError, OverflowError):
        return 0


def _compute_tax_components_cents(
    net_profit_cents: int,
    federal_marginal_pct: Decimal,
    state_tax_pct: Decimal,
) -> dict[str, int]:
    """Compute exact integer-cent SE, federal, and state taxes on `net_profit_cents`."""
    if net_profit_cents <= 0:
        return {
            "se_taxable_earnings_cents": 0,
            "self_employment_tax_cents": 0,
            "half_se_deduction_cents": 0,
            "taxable_income_cents": 0,
            "federal_income_tax_cents": 0,
            "state_income_tax_cents": 0,
            "total_estimated_tax_cents": 0,
        }

    se_taxable_earnings_cents = _round_cents(Decimal(net_profit_cents) * SE_TAX_NET_EARNINGS_FACTOR)
    self_employment_tax_cents = _round_cents(Decimal(se_taxable_earnings_cents) * SE_TAX_RATE)
    half_se_deduction_cents = self_employment_tax_cents // 2
    taxable_income_cents = max(0, net_profit_cents - half_se_deduction_cents)
    federal_income_tax_cents = _round_cents(Decimal(taxable_income_cents) * federal_marginal_pct / _HUNDRED)
    state_income_tax_cents = _round_cents(Decimal(taxable_income_cents) * state_tax_pct / _HUNDRED)
    total_estimated_tax_cents = (
        self_employment_tax_cents + federal_income_tax_cents + state_income_tax_cents
    )
    return {
        "se_taxable_earnings_cents": se_taxable_earnings_cents,
        "self_employment_tax_cents": self_employment_tax_cents,
        "half_se_deduction_cents": half_se_deduction_cents,
        "taxable_income_cents": taxable_income_cents,
        "federal_income_tax_cents": federal_income_tax_cents,
        "state_income_tax_cents": state_income_tax_cents,
        "total_estimated_tax_cents": total_estimated_tax_cents,
    }


def _normalize_closes(closes: list[dict[str, Any]] | dict[str, Any]) -> list[dict[str, Any]]:
    """Validate and wrap 1 or N close dicts without mutating inputs."""
    if isinstance(closes, dict):
        return [closes]
    if isinstance(closes, list):
        out: list[dict[str, Any]] = []
        for idx, item in enumerate(closes):
            if not isinstance(item, dict):
                raise ValueError(f"closes[{idx}] must be a dict, got {type(item).__name__}")
            out.append(item)
        return out
    raise ValueError(f"closes must be a dict or list of dicts, got {type(closes).__name__}")


def _normalize_other_deductions(
    other_deductions: list[dict[str, Any]] | None,
) -> tuple[list[dict[str, Any]], int]:
    """Validate and normalize itemized Line 27b deductions without mutating caller input."""
    if other_deductions is None:
        return [], 0
    if not isinstance(other_deductions, list):
        raise ValueError(f"other_deductions must be a list of dicts or None, got {type(other_deductions).__name__}")

    normalized: list[dict[str, Any]] = []
    total_cents = 0
    for idx, item in enumerate(other_deductions):
        if not isinstance(item, dict):
            raise ValueError(f"other_deductions[{idx}] must be a dict, got {type(item).__name__}")
        raw_amt = item.get("amount_usd") if "amount_usd" in item else item.get("amount", 0.0)
        amt_dec = _validate_finite_number(
            raw_amt,
            f"other_deductions[{idx}].amount_usd",
            min_value=Decimal(0),
        )
        amt_cents = _to_cents(amt_dec)
        total_cents += amt_cents

        raw_name = item.get("name") or item.get("label") or item.get("description") or f"Other Expense #{idx + 1}"
        name = _clean_single_line(raw_name) or f"Other Expense #{idx + 1}"
        category = _clean_single_line(item.get("category") or "general") or "general"
        line_ref = _clean_single_line(item.get("schedule_c_line") or "27b") or "27b"
        citation = _clean_single_line(item.get("citation") or "") or f"[tax:schedule_c:line_27b:{idx + 1}]"

        normalized.append(
            {
                "index": idx + 1,
                "name": name,
                "category": category,
                "schedule_c_line": line_ref,
                "amount_cents": amt_cents,
                "amount_usd": _cents_to_usd(amt_cents),
                "citation": citation,
            }
        )
    return normalized, total_cents


# ---------------------------------------------------------------------------
# Public Engine: IRS 1099-K <-> Schedule C & Quarterly 1040-ES Reconciliation
# ---------------------------------------------------------------------------


def reconcile_1099k_schedule_c(
    closes: list[dict[str, Any]] | dict[str, Any],
    *,
    form_1099k_gross_usd: float | None = None,
    tax_year: int = 2026,
    sales_tax_passthrough_usd: float = 0.0,
    returns_allowances_usd: float = 0.0,
    other_deductions: list[dict[str, Any]] | None = None,
    home_office_usd: float = 0.0,
    federal_marginal_pct: float = 22.0,
    state_tax_pct: float = 5.0,
    tax_vault_balance_usd: float = 0.0,
    shop: str = "our shop",
) -> dict[str, Any]:
    """Reconcile Omni-One close records against IRS Form 1099-K & Schedule C + Form 1040-ES.

    Pure sidecar: reads `closes` and `other_deductions` without mutating either input.
    All monetary math uses exact `decimal.Decimal` integer-cent arithmetic (`ROUND_HALF_UP`).
    """
    # 1. Strict input validation
    validated_year = _validate_tax_year(tax_year)
    fed_pct = _validate_finite_number(
        federal_marginal_pct,
        "federal_marginal_pct",
        min_value=Decimal(0),
        max_value=Decimal(60),
    )
    state_pct = _validate_finite_number(
        state_tax_pct,
        "state_tax_pct",
        min_value=Decimal(0),
        max_value=Decimal(25),
    )
    sales_tax_dec = _validate_finite_number(
        sales_tax_passthrough_usd,
        "sales_tax_passthrough_usd",
        min_value=Decimal(0),
    )
    returns_dec = _validate_finite_number(
        returns_allowances_usd,
        "returns_allowances_usd",
        min_value=Decimal(0),
    )
    home_office_dec = _validate_finite_number(
        home_office_usd,
        "home_office_usd",
        min_value=Decimal(0),
    )
    vault_balance_dec = _validate_finite_number(
        tax_vault_balance_usd,
        "tax_vault_balance_usd",
        min_value=Decimal(0),
    )
    form_1099k_dec: Decimal | None = None
    if form_1099k_gross_usd is not None:
        form_1099k_dec = _validate_finite_number(
            form_1099k_gross_usd,
            "form_1099k_gross_usd",
            min_value=Decimal(0),
        )

    close_list = _normalize_closes(closes)
    normalized_other_deductions, other_deductions_cents = _normalize_other_deductions(other_deductions)

    sales_tax_passthrough_cents = _to_cents(sales_tax_dec)
    returns_allowances_cents = _to_cents(returns_dec)
    home_office_cents = _to_cents(home_office_dec)
    tax_vault_balance_cents = _to_cents(vault_balance_dec)

    # 2. Aggregate exact integer cents and VCP digest anchors across 1..N closes
    recorded_gmv_cents = 0
    fees_cents = 0
    shipping_cents = 0
    cogs_cents = 0
    total_orders = 0
    close_digests: list[str] = []
    vcp_anchors: list[dict[str, str]] = []
    close_dates: list[str] = []
    inferred_shop = ""

    for c in close_list:
        kpis = _as_dict(c.get("kpis"))
        proof = _as_dict(c.get("proof"))

        recorded_gmv_cents += _to_cents(kpis.get("gmv", 0))
        fees_cents += _to_cents(kpis.get("fees", 0))
        shipping_cents += _to_cents(kpis.get("shipping", 0))
        cogs_cents += _to_cents(kpis.get("cogs", 0))
        total_orders += max(0, _safe_int(kpis.get("orders", 0)))

        digest = str(proof.get("close_digest") or "").strip() or compute_close_digest(c)
        ev_root = str(proof.get("evidence_root") or "").strip()
        c_date = _clean_single_line(c.get("date") or "")
        c_shop = _clean_single_line(c.get("shop") or "")

        if c_date:
            close_dates.append(c_date)
        if not inferred_shop and c_shop:
            inferred_shop = c_shop

        close_digests.append(digest)
        vcp_anchors.append(
            {
                "date": c_date,
                "shop": c_shop or "our shop",
                "close_digest": digest,
                "evidence_root": ev_root,
            }
        )

    cleaned_shop = _clean_single_line(shop)
    if cleaned_shop and cleaned_shop != "our shop":
        resolved_shop = cleaned_shop
    elif inferred_shop:
        resolved_shop = inferred_shop
    else:
        resolved_shop = "our shop"

    sorted_dates = sorted(close_dates)
    start_date = sorted_dates[0] if sorted_dates else ""
    end_date = sorted_dates[-1] if sorted_dates else ""

    # 3. Form 1099-K Box 1a vs Recorded GMV Bridge
    expected_1099k_gross_cents = (
        recorded_gmv_cents + sales_tax_passthrough_cents + returns_allowances_cents
    )
    form_1099k_supplied = form_1099k_dec is not None
    reported_1099k_gross_cents = (
        _to_cents(form_1099k_dec) if form_1099k_dec is not None else expected_1099k_gross_cents
    )
    unexplained_variance_cents = reported_1099k_gross_cents - expected_1099k_gross_cents

    if abs(unexplained_variance_cents) <= _VARIANCE_TOLERANCE_CENTS:
        variance_status = "MATCHED"
        variance_explanation = (
            "Reported Form 1099-K Box 1a matches recorded GMV plus sales tax passthrough "
            "and returns/allowances within the $1.00 rounding tolerance."
            if form_1099k_supplied
            else "No external Form 1099-K Box 1a supplied; projected 1099-K gross from "
            "recorded GMV + sales tax passthrough + returns/allowances."
        )
    elif unexplained_variance_cents < -_VARIANCE_TOLERANCE_CENTS:
        variance_status = "UNDERREPORTED_1099K"
        variance_explanation = (
            f"Form 1099-K Box 1a is {_fmt_usd(abs(unexplained_variance_cents))} BELOW expected "
            "gross receipts (e.g. cash/off-platform orders or processor below threshold). "
            "Review with CPA: all taxable gross receipts must be reported even if omitted from 1099-K."
        )
    else:
        variance_status = "OVERREPORTED_1099K_REVIEW"
        variance_explanation = (
            f"Form 1099-K Box 1a is {_fmt_usd(unexplained_variance_cents)} ABOVE expected "
            "gross receipts (possible duplicate processor reporting, unrecorded refunds, or "
            "untracked sales tax). Line 1 matches 1099-K Box 1a to avoid IRS CP2000 mismatch; "
            "have your CPA document an offsetting adjustment or request a corrected 1099-K."
        )

    # 4. Schedule C (Form 1040) Exact Line-Item Bridge
    line_1_gross_receipts_cents = reported_1099k_gross_cents
    line_2_returns_allowances_cents = returns_allowances_cents
    line_3_subtotal_cents = line_1_gross_receipts_cents - line_2_returns_allowances_cents
    line_4_cogs_cents = cogs_cents
    line_5_gross_profit_cents = line_3_subtotal_cents - line_4_cogs_cents
    line_7_gross_income_cents = line_5_gross_profit_cents

    line_10_commissions_fees_cents = fees_cents
    line_23_sales_tax_passthrough_cents = sales_tax_passthrough_cents
    line_27a_shipping_postage_cents = shipping_cents
    line_27b_other_deductions_cents = other_deductions_cents
    line_28_total_expenses_cents = (
        line_10_commissions_fees_cents
        + line_23_sales_tax_passthrough_cents
        + line_27a_shipping_postage_cents
        + line_27b_other_deductions_cents
    )
    line_29_tentative_profit_cents = line_7_gross_income_cents - line_28_total_expenses_cents
    line_30_home_office_cents = home_office_cents
    line_31_net_profit_cents = line_29_tentative_profit_cents - line_30_home_office_cents

    total_deductions_cents = (
        line_2_returns_allowances_cents
        + line_23_sales_tax_passthrough_cents
        + line_4_cogs_cents
        + line_10_commissions_fees_cents
        + line_27a_shipping_postage_cents
        + line_27b_other_deductions_cents
        + line_30_home_office_cents
    )

    # Mathematical conservation checks (both must hold to exact 0 cents)
    recomputed_net_profit_cents = line_1_gross_receipts_cents - total_deductions_cents
    residual_cents = line_31_net_profit_cents - recomputed_net_profit_cents

    bridge_expected_net_cents = (
        recorded_gmv_cents
        - cogs_cents
        - fees_cents
        - shipping_cents
        - other_deductions_cents
        - home_office_cents
        + unexplained_variance_cents
    )
    bridge_residual_cents = line_31_net_profit_cents - bridge_expected_net_cents
    reconciliation_verified = residual_cents == 0 and bridge_residual_cents == 0

    schedule_c_line_items: list[dict[str, Any]] = [
        {
            "line": "Line 1",
            "label": "Gross receipts or sales (Form 1099-K Box 1a)",
            "amount_cents": line_1_gross_receipts_cents,
            "amount_usd": _cents_to_usd(line_1_gross_receipts_cents),
            "kind": "income",
            "citation": "[tax:schedule_c:line_1]",
        },
        {
            "line": "Line 2",
            "label": "Returns and allowances",
            "amount_cents": line_2_returns_allowances_cents,
            "amount_usd": _cents_to_usd(line_2_returns_allowances_cents),
            "kind": "deduction",
            "citation": "[tax:schedule_c:line_2]",
        },
        {
            "line": "Line 3",
            "label": "Subtract Line 2 from Line 1",
            "amount_cents": line_3_subtotal_cents,
            "amount_usd": _cents_to_usd(line_3_subtotal_cents),
            "kind": "subtotal",
            "citation": "[tax:schedule_c:line_3]",
        },
        {
            "line": "Line 4",
            "label": "Cost of goods sold (Part III)",
            "amount_cents": line_4_cogs_cents,
            "amount_usd": _cents_to_usd(line_4_cogs_cents),
            "kind": "deduction",
            "citation": "[tax:schedule_c:line_4]",
        },
        {
            "line": "Line 5",
            "label": "Gross profit (Line 3 minus Line 4)",
            "amount_cents": line_5_gross_profit_cents,
            "amount_usd": _cents_to_usd(line_5_gross_profit_cents),
            "kind": "subtotal",
            "citation": "[tax:schedule_c:line_5]",
        },
        {
            "line": "Line 10",
            "label": "Commissions & fees (platform & processing)",
            "amount_cents": line_10_commissions_fees_cents,
            "amount_usd": _cents_to_usd(line_10_commissions_fees_cents),
            "kind": "deduction",
            "citation": "[tax:schedule_c:line_10]",
        },
        {
            "line": "Line 23",
            "label": "Taxes & licenses (sales tax passthrough)",
            "amount_cents": line_23_sales_tax_passthrough_cents,
            "amount_usd": _cents_to_usd(line_23_sales_tax_passthrough_cents),
            "kind": "deduction",
            "citation": "[tax:schedule_c:line_23]",
        },
        {
            "line": "Line 27a",
            "label": "Other expenses — Shipping & postage",
            "amount_cents": line_27a_shipping_postage_cents,
            "amount_usd": _cents_to_usd(line_27a_shipping_postage_cents),
            "kind": "deduction",
            "citation": "[tax:schedule_c:line_27a]",
        },
        {
            "line": "Line 27b",
            "label": "Other expenses — Itemized deductions",
            "amount_cents": line_27b_other_deductions_cents,
            "amount_usd": _cents_to_usd(line_27b_other_deductions_cents),
            "kind": "deduction",
            "citation": "[tax:schedule_c:line_27b]",
        },
        {
            "line": "Line 28",
            "label": "Total expenses before business use of home",
            "amount_cents": line_28_total_expenses_cents,
            "amount_usd": _cents_to_usd(line_28_total_expenses_cents),
            "kind": "subtotal",
            "citation": "[tax:schedule_c:line_28]",
        },
        {
            "line": "Line 29",
            "label": "Tentative profit or (loss)",
            "amount_cents": line_29_tentative_profit_cents,
            "amount_usd": _cents_to_usd(line_29_tentative_profit_cents),
            "kind": "subtotal",
            "citation": "[tax:schedule_c:line_29]",
        },
        {
            "line": "Line 30",
            "label": "Expenses for business use of home (Form 8829)",
            "amount_cents": line_30_home_office_cents,
            "amount_usd": _cents_to_usd(line_30_home_office_cents),
            "kind": "deduction",
            "citation": "[tax:schedule_c:line_30]",
        },
        {
            "line": "Line 31",
            "label": "Net profit or (loss)",
            "amount_cents": line_31_net_profit_cents,
            "amount_usd": _cents_to_usd(line_31_net_profit_cents),
            "kind": "total",
            "citation": "[tax:schedule_c:line_31]",
        },
    ]

    # 5. Self-Employment & Estimated Income Tax (Schedule SE + Federal + State)
    reconciled_tax = _compute_tax_components_cents(line_31_net_profit_cents, fed_pct, state_pct)
    naive_gross_tax = _compute_tax_components_cents(line_1_gross_receipts_cents, fed_pct, state_pct)

    total_estimated_tax_cents = reconciled_tax["total_estimated_tax_cents"]
    naive_gross_tax_cents = naive_gross_tax["total_estimated_tax_cents"]
    deductions_tax_savings_cents = max(0, naive_gross_tax_cents - total_estimated_tax_cents)

    effective_tax_rate_on_profit_pct = (
        _pct_2dp(total_estimated_tax_cents, line_31_net_profit_cents)
        if line_31_net_profit_cents > 0
        else 0.0
    )
    effective_tax_rate_on_gross_pct = (
        _pct_2dp(total_estimated_tax_cents, line_1_gross_receipts_cents)
        if line_1_gross_receipts_cents > 0
        else 0.0
    )

    # 6. Exact 4-Quarter Form 1040-ES Voucher Schedule (zero penny drift)
    q_base, q_rem = divmod(total_estimated_tax_cents, 4)
    quarterly_vouchers: list[dict[str, Any]] = []
    for idx, spec in enumerate(QUARTERLY_DUE_DATES):
        amt_cents = q_base + (1 if idx < q_rem else 0)
        due_year = validated_year + int(spec["year_offset"])
        due_iso = date(due_year, int(spec["month"]), int(spec["day"])).isoformat()
        q_code = str(spec["quarter"])
        quarterly_vouchers.append(
            {
                "quarter": q_code,
                "voucher_number": idx + 1,
                "period_label": str(spec["period_label"]),
                "due_date": due_iso,
                "due_label": str(spec["due_label"]),
                "amount_cents": amt_cents,
                "amount_usd": _cents_to_usd(amt_cents),
                "citation": f"[tax:1040es:{q_code.lower()}]",
            }
        )

    vouchers_sum_cents = sum(int(v["amount_cents"]) for v in quarterly_vouchers)
    if vouchers_sum_cents != total_estimated_tax_cents:
        raise AssertionError(
            f"Quarterly voucher sum mismatch: {vouchers_sum_cents} != {total_estimated_tax_cents}"
        )

    # 7. Tax Reserve Vault Coverage & Funding Gap
    vault_funding_gap_cents = max(0, total_estimated_tax_cents - tax_vault_balance_cents)
    vault_surplus_cents = max(0, tax_vault_balance_cents - total_estimated_tax_cents)
    vault_coverage_pct = (
        100.0
        if total_estimated_tax_cents <= 0
        else _pct_2dp(tax_vault_balance_cents, total_estimated_tax_cents)
    )
    if total_estimated_tax_cents <= 0:
        vault_status = "NO_TAX_DUE"
    elif vault_funding_gap_cents == 0:
        vault_status = "FULLY_FUNDED"
    elif tax_vault_balance_cents > 0:
        vault_status = "PARTIALLY_FUNDED"
    else:
        vault_status = "UNFUNDED"

    # 8. CPA Review Notes & Overall Readiness Status
    cpa_notes: list[str] = []
    if variance_status == "OVERREPORTED_1099K_REVIEW":
        cpa_notes.append(
            f"1099-K Box 1a exceeds expected gross by {_fmt_usd(unexplained_variance_cents)} — "
            "verify marketplace statements for duplicate reporting or unlogged refunds before filing."
        )
    elif variance_status == "UNDERREPORTED_1099K":
        cpa_notes.append(
            f"Recorded sales exceed 1099-K Box 1a by {_fmt_usd(abs(unexplained_variance_cents))} — "
            "confirm with CPA whether off-platform/cash receipts must be added to Schedule C Line 1."
        )
    if line_31_net_profit_cents <= 0:
        cpa_notes.append(
            f"Schedule C Line 31 shows a net loss/break-even ({_fmt_usd(line_31_net_profit_cents)}); "
            "$0.00 self-employment and estimated income tax calculated."
        )
    if home_office_cents > 0 and line_29_tentative_profit_cents < home_office_cents:
        cpa_notes.append(
            "Home office deduction (Line 30) exceeds tentative profit (Line 29); verify IRS "
            "Form 8829 gross-income limitation and carryover rules with your CPA."
        )
    if vault_funding_gap_cents > 0:
        cpa_notes.append(
            f"Tax Reserve Vault is {_fmt_usd(vault_funding_gap_cents)} short of estimated "
            f"{validated_year} tax liability ({vault_coverage_pct:.1f}% funded)."
        )
    if not cpa_notes:
        cpa_notes.append(
            "1099-K Box 1a reconciles cleanly to Schedule C Line 31 and Tax Reserve Vault "
            "covers estimated quarterly tax obligations."
        )

    if variance_status != "MATCHED":
        status = "REVIEW_1099K_VARIANCE"
    elif line_31_net_profit_cents <= 0:
        status = "NET_LOSS_NO_TAX_DUE"
    elif vault_funding_gap_cents > 0:
        status = "ACTION_REQUIRED"
    else:
        status = "READY_FOR_CPA"

    summary = (
        f"{resolved_shop} ({validated_year}): 1099-K Box 1a {_fmt_usd(line_1_gross_receipts_cents)} "
        f"-> Schedule C Line 31 Net Profit {_fmt_usd(line_31_net_profit_cents)} | "
        f"Est. Tax {_fmt_usd(total_estimated_tax_cents)} "
        f"(Saved {_fmt_usd(deductions_tax_savings_cents)} vs raw 1099-K) | "
        f"1099-K {variance_status} | Vault Gap {_fmt_usd(vault_funding_gap_cents)}"
    )

    # 9. Explicit Citations & VCP Digest Anchors
    citations: list[str] = [
        "[tax:1099k:box_1a]",
        "[tax:schedule_c:line_1]",
        "[tax:schedule_c:line_2]",
        "[tax:schedule_c:line_3]",
        "[tax:schedule_c:line_4]",
        "[tax:schedule_c:line_5]",
        "[tax:schedule_c:line_10]",
        "[tax:schedule_c:line_23]",
        "[tax:schedule_c:line_27a]",
        "[tax:schedule_c:line_27b]",
        "[tax:schedule_c:line_28]",
        "[tax:schedule_c:line_29]",
        "[tax:schedule_c:line_30]",
        "[tax:schedule_c:line_31]",
        "[tax:1040es:se_tax]",
        "[tax:1040es:q1]",
        "[tax:1040es:q2]",
        "[tax:1040es:q3]",
        "[tax:1040es:q4]",
        "[tax:vault:coverage]",
    ]
    for item in normalized_other_deductions:
        cite = str(item["citation"])
        if cite and cite not in citations:
            citations.append(cite)
    for digest in close_digests:
        vcp_cite = f"[vcp:close:{digest[:12]}]"
        if vcp_cite not in citations:
            citations.append(vcp_cite)

    operating_net_cents = recorded_gmv_cents - fees_cents - shipping_cents - cogs_cents

    return {
        "schema_version": TAX_SEASON_SCHEMA_VERSION,
        "shop": resolved_shop,
        "tax_year": validated_year,
        "closes_count": len(close_list),
        "date_range": {
            "start_date": start_date,
            "end_date": end_date,
        },
        "total_orders": total_orders,
        "status": status,
        "summary": summary,
        "inputs": {
            "tax_year": validated_year,
            "form_1099k_gross_usd": (
                _cents_to_usd(reported_1099k_gross_cents) if form_1099k_supplied else None
            ),
            "sales_tax_passthrough_usd": _cents_to_usd(sales_tax_passthrough_cents),
            "returns_allowances_usd": _cents_to_usd(returns_allowances_cents),
            "home_office_usd": _cents_to_usd(home_office_cents),
            "federal_marginal_pct": float(fed_pct),
            "state_tax_pct": float(state_pct),
            "tax_vault_balance_usd": _cents_to_usd(tax_vault_balance_cents),
            "other_deductions_count": len(normalized_other_deductions),
        },
        "recorded_totals": {
            "recorded_gmv_cents": recorded_gmv_cents,
            "recorded_gmv_usd": _cents_to_usd(recorded_gmv_cents),
            "fees_cents": fees_cents,
            "fees_usd": _cents_to_usd(fees_cents),
            "shipping_cents": shipping_cents,
            "shipping_usd": _cents_to_usd(shipping_cents),
            "cogs_cents": cogs_cents,
            "cogs_usd": _cents_to_usd(cogs_cents),
            "operating_net_before_other_cents": operating_net_cents,
            "operating_net_before_other_usd": _cents_to_usd(operating_net_cents),
        },
        "form_1099k_bridge": {
            "form_1099k_supplied": form_1099k_supplied,
            "recorded_gmv_cents": recorded_gmv_cents,
            "recorded_gmv_usd": _cents_to_usd(recorded_gmv_cents),
            "sales_tax_passthrough_cents": sales_tax_passthrough_cents,
            "sales_tax_passthrough_usd": _cents_to_usd(sales_tax_passthrough_cents),
            "returns_allowances_cents": returns_allowances_cents,
            "returns_allowances_usd": _cents_to_usd(returns_allowances_cents),
            "expected_1099k_gross_cents": expected_1099k_gross_cents,
            "expected_1099k_gross_usd": _cents_to_usd(expected_1099k_gross_cents),
            "reported_1099k_gross_cents": reported_1099k_gross_cents,
            "reported_1099k_gross_usd": _cents_to_usd(reported_1099k_gross_cents),
            "unexplained_variance_cents": unexplained_variance_cents,
            "unexplained_variance_usd": _cents_to_usd(unexplained_variance_cents),
            "variance_status": variance_status,
            "variance_explanation": variance_explanation,
            "citation": "[tax:1099k:box_1a]",
        },
        "schedule_c": {
            "line_1_gross_receipts_cents": line_1_gross_receipts_cents,
            "line_1_gross_receipts_usd": _cents_to_usd(line_1_gross_receipts_cents),
            "line_2_returns_allowances_cents": line_2_returns_allowances_cents,
            "line_2_returns_allowances_usd": _cents_to_usd(line_2_returns_allowances_cents),
            "line_3_subtotal_cents": line_3_subtotal_cents,
            "line_3_subtotal_usd": _cents_to_usd(line_3_subtotal_cents),
            "line_4_cogs_cents": line_4_cogs_cents,
            "line_4_cogs_usd": _cents_to_usd(line_4_cogs_cents),
            "line_5_gross_profit_cents": line_5_gross_profit_cents,
            "line_5_gross_profit_usd": _cents_to_usd(line_5_gross_profit_cents),
            "line_7_gross_income_cents": line_7_gross_income_cents,
            "line_7_gross_income_usd": _cents_to_usd(line_7_gross_income_cents),
            "line_10_commissions_fees_cents": line_10_commissions_fees_cents,
            "line_10_commissions_fees_usd": _cents_to_usd(line_10_commissions_fees_cents),
            "sales_tax_passthrough_cents": line_23_sales_tax_passthrough_cents,
            "sales_tax_passthrough_usd": _cents_to_usd(line_23_sales_tax_passthrough_cents),
            "line_27a_shipping_postage_cents": line_27a_shipping_postage_cents,
            "line_27a_shipping_postage_usd": _cents_to_usd(line_27a_shipping_postage_cents),
            "line_27b_other_deductions_cents": line_27b_other_deductions_cents,
            "line_27b_other_deductions_usd": _cents_to_usd(line_27b_other_deductions_cents),
            "line_28_total_expenses_cents": line_28_total_expenses_cents,
            "line_28_total_expenses_usd": _cents_to_usd(line_28_total_expenses_cents),
            "line_29_tentative_profit_cents": line_29_tentative_profit_cents,
            "line_29_tentative_profit_usd": _cents_to_usd(line_29_tentative_profit_cents),
            "line_30_home_office_cents": line_30_home_office_cents,
            "line_30_home_office_usd": _cents_to_usd(line_30_home_office_cents),
            "line_31_net_profit_cents": line_31_net_profit_cents,
            "line_31_net_profit_usd": _cents_to_usd(line_31_net_profit_cents),
            "total_deductions_cents": total_deductions_cents,
            "total_deductions_usd": _cents_to_usd(total_deductions_cents),
            "other_deductions_breakdown": normalized_other_deductions,
            "line_items": schedule_c_line_items,
            "reconciliation_verified": reconciliation_verified,
            "residual_cents": residual_cents,
        },
        "tax_estimate": {
            "se_net_earnings_factor": float(SE_TAX_NET_EARNINGS_FACTOR),
            "se_tax_rate": float(SE_TAX_RATE),
            "federal_marginal_pct": float(fed_pct),
            "state_tax_pct": float(state_pct),
            "se_taxable_earnings_cents": reconciled_tax["se_taxable_earnings_cents"],
            "se_taxable_earnings_usd": _cents_to_usd(reconciled_tax["se_taxable_earnings_cents"]),
            "self_employment_tax_cents": reconciled_tax["self_employment_tax_cents"],
            "self_employment_tax_usd": _cents_to_usd(reconciled_tax["self_employment_tax_cents"]),
            "half_se_deduction_cents": reconciled_tax["half_se_deduction_cents"],
            "half_se_deduction_usd": _cents_to_usd(reconciled_tax["half_se_deduction_cents"]),
            "taxable_income_cents": reconciled_tax["taxable_income_cents"],
            "taxable_income_usd": _cents_to_usd(reconciled_tax["taxable_income_cents"]),
            "federal_income_tax_cents": reconciled_tax["federal_income_tax_cents"],
            "federal_income_tax_usd": _cents_to_usd(reconciled_tax["federal_income_tax_cents"]),
            "state_income_tax_cents": reconciled_tax["state_income_tax_cents"],
            "state_income_tax_usd": _cents_to_usd(reconciled_tax["state_income_tax_cents"]),
            "total_estimated_tax_cents": total_estimated_tax_cents,
            "total_estimated_tax_usd": _cents_to_usd(total_estimated_tax_cents),
            "naive_gross_tax_cents": naive_gross_tax_cents,
            "naive_gross_tax_usd": _cents_to_usd(naive_gross_tax_cents),
            "reconciled_tax_cents": total_estimated_tax_cents,
            "reconciled_tax_usd": _cents_to_usd(total_estimated_tax_cents),
            "deductions_tax_savings_cents": deductions_tax_savings_cents,
            "deductions_tax_savings_usd": _cents_to_usd(deductions_tax_savings_cents),
            "effective_tax_rate_on_profit_pct": effective_tax_rate_on_profit_pct,
            "effective_tax_rate_on_gross_pct": effective_tax_rate_on_gross_pct,
        },
        "quarterly_vouchers": quarterly_vouchers,
        "quarterly_vouchers_sum_cents": vouchers_sum_cents,
        "quarterly_vouchers_sum_usd": _cents_to_usd(vouchers_sum_cents),
        "vault": {
            "tax_vault_balance_cents": tax_vault_balance_cents,
            "tax_vault_balance_usd": _cents_to_usd(tax_vault_balance_cents),
            "total_estimated_tax_cents": total_estimated_tax_cents,
            "total_estimated_tax_usd": _cents_to_usd(total_estimated_tax_cents),
            "vault_funding_gap_cents": vault_funding_gap_cents,
            "vault_funding_gap_usd": _cents_to_usd(vault_funding_gap_cents),
            "vault_surplus_cents": vault_surplus_cents,
            "vault_surplus_usd": _cents_to_usd(vault_surplus_cents),
            "vault_coverage_pct": vault_coverage_pct,
            "vault_status": vault_status,
        },
        "reconciliation_verified": reconciliation_verified,
        "residual_cents": residual_cents,
        "variance_status": variance_status,
        "line_31_net_profit_usd": _cents_to_usd(line_31_net_profit_cents),
        "total_estimated_tax_usd": _cents_to_usd(total_estimated_tax_cents),
        "naive_gross_tax_usd": _cents_to_usd(naive_gross_tax_cents),
        "reconciled_tax_usd": _cents_to_usd(total_estimated_tax_cents),
        "deductions_tax_savings_usd": _cents_to_usd(deductions_tax_savings_cents),
        "vault_funding_gap_usd": _cents_to_usd(vault_funding_gap_cents),
        "vault_coverage_pct": vault_coverage_pct,
        "cpa_notes": cpa_notes,
        "close_digests": close_digests,
        "vcp_anchors": vcp_anchors,
        "citations": citations,
        "disclaimer": TAX_DISCLAIMER,
        "deterministic": True,
        "free": True,
        "offline": True,
    }


# ---------------------------------------------------------------------------
# CPA-Importable CSV Export
# ---------------------------------------------------------------------------


def _cents_field(mapping: dict[str, Any], cents_key: str, usd_key: str) -> int:
    if cents_key in mapping and mapping[cents_key] is not None:
        return int(mapping[cents_key])
    return _to_cents(mapping.get(usd_key, 0.0))


def schedule_c_to_csv(report: dict[str, Any]) -> str:
    """Serialize Schedule C line items, 1099-K bridge, and quarterly 1040-ES vouchers to CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["Section", "Form", "Line", "Description", "AmountUSD", "DueDate", "Citation", "Notes"])

    shop = _clean_single_line(report.get("shop") or "our shop")
    tax_year = str(report.get("tax_year") or "")
    bridge = _as_dict(report.get("form_1099k_bridge"))
    sched_c = _as_dict(report.get("schedule_c"))
    tax_est = _as_dict(report.get("tax_estimate"))
    vault = _as_dict(report.get("vault"))
    vouchers = [v for v in (report.get("quarterly_vouchers") or []) if isinstance(v, dict)]

    # 1. Form 1099-K Reconciliation Bridge
    if bridge:
        bridge_rows = [
            (
                "Recorded GMV",
                "Recorded GMV across Omni-One closes",
                _cents_field(bridge, "recorded_gmv_cents", "recorded_gmv_usd"),
                "[close:kpis]",
                f"{shop} ({tax_year})",
            ),
            (
                "Sales Tax",
                "Sales tax passthrough collected by marketplaces",
                _cents_field(bridge, "sales_tax_passthrough_cents", "sales_tax_passthrough_usd"),
                "[tax:schedule_c:line_23]",
                "Included in 1099-K Box 1a",
            ),
            (
                "Returns",
                "Returns, refunds, and chargeback allowances",
                _cents_field(bridge, "returns_allowances_cents", "returns_allowances_usd"),
                "[tax:schedule_c:line_2]",
                "Included in 1099-K Box 1a",
            ),
            (
                "Expected 1099-K",
                "Expected Form 1099-K Box 1a gross",
                _cents_field(bridge, "expected_1099k_gross_cents", "expected_1099k_gross_usd"),
                "[tax:1099k:box_1a]",
                "Recorded GMV + Sales Tax + Returns",
            ),
            (
                "Box 1a",
                "Reported Form 1099-K Box 1a gross",
                _cents_field(bridge, "reported_1099k_gross_cents", "reported_1099k_gross_usd"),
                "[tax:1099k:box_1a]",
                "Matched to Schedule C Line 1",
            ),
            (
                "Variance",
                "Unexplained 1099-K variance (Reported - Expected)",
                _cents_field(bridge, "unexplained_variance_cents", "unexplained_variance_usd"),
                "[tax:1099k:box_1a]",
                str(bridge.get("variance_status") or ""),
            ),
        ]
        for line_id, desc, amt_c, cite, notes in bridge_rows:
            writer.writerow(
                ["1099-K Bridge", "Form 1099-K", line_id, desc, _cents_to_str(amt_c), "", cite, notes]
            )

    # 2. Schedule C Line Items
    line_items = [ln for ln in (sched_c.get("line_items") or []) if isinstance(ln, dict)]
    if line_items:
        for ln in line_items:
            amt_c = _cents_field(ln, "amount_cents", "amount_usd")
            writer.writerow(
                [
                    "Schedule C",
                    "Schedule C (Form 1040)",
                    _clean_single_line(ln.get("line") or ""),
                    _clean_single_line(ln.get("label") or ""),
                    _cents_to_str(amt_c),
                    "",
                    _clean_single_line(ln.get("citation") or ""),
                    _clean_single_line(ln.get("kind") or ""),
                ]
            )
    elif sched_c:
        fallback_lines = [
            ("Line 1", "Gross receipts or sales", "line_1_gross_receipts_cents", "line_1_gross_receipts_usd", "[tax:schedule_c:line_1]", "income"),
            ("Line 2", "Returns and allowances", "line_2_returns_allowances_cents", "line_2_returns_allowances_usd", "[tax:schedule_c:line_2]", "deduction"),
            ("Line 4", "Cost of goods sold", "line_4_cogs_cents", "line_4_cogs_usd", "[tax:schedule_c:line_4]", "deduction"),
            ("Line 10", "Commissions and fees", "line_10_commissions_fees_cents", "line_10_commissions_fees_usd", "[tax:schedule_c:line_10]", "deduction"),
            ("Line 23", "Sales tax passthrough", "sales_tax_passthrough_cents", "sales_tax_passthrough_usd", "[tax:schedule_c:line_23]", "deduction"),
            ("Line 27a", "Shipping and postage", "line_27a_shipping_postage_cents", "line_27a_shipping_postage_usd", "[tax:schedule_c:line_27a]", "deduction"),
            ("Line 27b", "Other deductions", "line_27b_other_deductions_cents", "line_27b_other_deductions_usd", "[tax:schedule_c:line_27b]", "deduction"),
            ("Line 30", "Business use of home", "line_30_home_office_cents", "line_30_home_office_usd", "[tax:schedule_c:line_30]", "deduction"),
            ("Line 31", "Net profit or (loss)", "line_31_net_profit_cents", "line_31_net_profit_usd", "[tax:schedule_c:line_31]", "total"),
        ]
        for line_id, desc, c_key, u_key, cite, kind in fallback_lines:
            amt_c = _cents_field(sched_c, c_key, u_key)
            writer.writerow(
                ["Schedule C", "Schedule C (Form 1040)", line_id, desc, _cents_to_str(amt_c), "", cite, kind]
            )

    # 2b. Itemized Line 27b breakdown (memo detail for CPA workpapers)
    for item in sched_c.get("other_deductions_breakdown") or []:
        if not isinstance(item, dict):
            continue
        idx = int(item.get("index", 0) or 0)
        amt_c = _cents_field(item, "amount_cents", "amount_usd")
        writer.writerow(
            [
                "Schedule C Detail",
                "Schedule C Part V",
                f"Line 27b.{idx}",
                _clean_single_line(item.get("name") or ""),
                _cents_to_str(amt_c),
                "",
                _clean_single_line(item.get("citation") or "[tax:schedule_c:line_27b]"),
                f"category={_clean_single_line(item.get('category') or 'general')} (included in Line 27b)",
            ]
        )

    # 3. Estimated Tax Summary & Savings
    if tax_est:
        tax_rows = [
            (
                "SE Line 4a",
                "Net earnings from self-employment (92.35% of Line 31)",
                _cents_field(tax_est, "se_taxable_earnings_cents", "se_taxable_earnings_usd"),
                "[tax:1040es:se_tax]",
                "Schedule SE",
            ),
            (
                "SE Line 12",
                "Self-employment tax (15.3%)",
                _cents_field(tax_est, "self_employment_tax_cents", "self_employment_tax_usd"),
                "[tax:1040es:se_tax]",
                "Schedule SE",
            ),
            (
                "1040 Sch 1",
                "Deductible half of self-employment tax",
                _cents_field(tax_est, "half_se_deduction_cents", "half_se_deduction_usd"),
                "[tax:1040es:se_tax]",
                "Adjustment to income",
            ),
            (
                "Federal Est",
                f"Estimated federal income tax ({tax_est.get('federal_marginal_pct', 0)}% marginal)",
                _cents_field(tax_est, "federal_income_tax_cents", "federal_income_tax_usd"),
                "[tax:1040es:se_tax]",
                "Form 1040-ES",
            ),
            (
                "State Est",
                f"Estimated state income tax ({tax_est.get('state_tax_pct', 0)}% rate)",
                _cents_field(tax_est, "state_income_tax_cents", "state_income_tax_usd"),
                "[tax:1040es:se_tax]",
                "State estimated tax",
            ),
            (
                "Total Tax",
                "Total estimated annual tax (SE + Federal + State)",
                _cents_field(tax_est, "total_estimated_tax_cents", "total_estimated_tax_usd"),
                "[tax:1040es:se_tax]",
                f"Naive raw 1099-K tax: {_cents_to_str(_cents_field(tax_est, 'naive_gross_tax_cents', 'naive_gross_tax_usd'))}",
            ),
            (
                "Tax Savings",
                "Estimated tax saved by reconciling 1099-K deductions",
                _cents_field(tax_est, "deductions_tax_savings_cents", "deductions_tax_savings_usd"),
                "[tax:schedule_c:line_31]",
                "Naive gross tax minus reconciled tax",
            ),
        ]
        for line_id, desc, amt_c, cite, notes in tax_rows:
            writer.writerow(
                ["Tax Estimate", "Schedule SE / 1040-ES", line_id, desc, _cents_to_str(amt_c), "", cite, notes]
            )

    # 4. Quarterly Form 1040-ES Vouchers
    for v in vouchers:
        q_code = _clean_single_line(v.get("quarter") or "")
        due_date = _clean_single_line(v.get("due_date") or "")
        period = _clean_single_line(v.get("period_label") or "")
        amt_c = _cents_field(v, "amount_cents", "amount_usd")
        cite = _clean_single_line(v.get("citation") or f"[tax:1040es:{q_code.lower()}]")
        writer.writerow(
            [
                "Quarterly 1040-ES",
                "Form 1040-ES",
                q_code,
                f"{q_code} Estimated Tax Voucher ({period})",
                _cents_to_str(amt_c),
                due_date,
                cite,
                f"{shop} {tax_year} quarterly installment",
            ]
        )

    # 5. Tax Reserve Vault Readiness
    if vault:
        bal_c = _cents_field(vault, "tax_vault_balance_cents", "tax_vault_balance_usd")
        gap_c = _cents_field(vault, "vault_funding_gap_cents", "vault_funding_gap_usd")
        cov = vault.get("vault_coverage_pct", 0.0)
        writer.writerow(
            [
                "Tax Vault",
                "Reserve Vault",
                "Vault Balance",
                "Current Tax Reserve Vault balance",
                _cents_to_str(bal_c),
                "",
                "[tax:vault:coverage]",
                f"coverage={cov}%",
            ]
        )
        writer.writerow(
            [
                "Tax Vault",
                "Reserve Vault",
                "Funding Gap",
                "Additional cash needed to fund estimated annual tax",
                _cents_to_str(gap_c),
                "",
                "[tax:vault:coverage]",
                str(vault.get("vault_status") or ""),
            ]
        )

    return buf.getvalue()


# ---------------------------------------------------------------------------
# Realistic Deterministic Demo Dataset Generator
# ---------------------------------------------------------------------------


def make_demo_tax_season_inputs(
    seed: int = 42,
    *,
    shop: str = "our shop",
) -> dict[str, Any]:
    """Build a realistic 12-month annualized demo dataset for 1099-K / Schedule C reconciliation.

    Produces:
      - 12 VCP-chained monthly closes for tax year 2026 (~$100k annual recorded GMV)
      - Realistic Form 1099-K Box 1a gross including collected sales tax (~7.5%) and
        refunds/returns (~2.8%)
      - 3 itemized Line 27b business deductions (packaging, software, studio equipment)
      - Simplified home office deduction ($1,500.00)
      - Partial Tax Reserve Vault balance (~68% coverage) showing an exact funding gap

    The returned dict can be unpacked directly into `reconcile_1099k_schedule_c(**inputs)`.
    """
    rng = random.Random(seed)
    resolved_shop = _clean_single_line(shop) or "our shop"
    tax_year = 2026

    base_monthly_gmv_cents = 820_000 + rng.randint(-35_000, 45_000)  # ~$7,850..$8,650 base month
    closes: list[dict[str, Any]] = []
    prev_chain = GENESIS_CHAIN
    total_recorded_gmv_cents = 0
    total_fees_cents = 0
    total_shipping_cents = 0
    total_cogs_cents = 0

    for month_num, last_day, weight_str in _MONTH_END_DAYS:
        weight = Decimal(weight_str)
        jitter = Decimal(rng.randint(96, 104)) / _HUNDRED
        gmv_cents = _round_cents(Decimal(base_monthly_gmv_cents) * weight * jitter)
        fees_cents = _round_cents(Decimal(gmv_cents) * Decimal("0.096"))
        shipping_cents = _round_cents(Decimal(gmv_cents) * Decimal("0.072"))
        net_cents = gmv_cents - fees_cents - shipping_cents
        cogs_cents = _round_cents(Decimal(gmv_cents) * Decimal("0.315"))
        true_profit_cents = net_cents - cogs_cents
        margin_pct = _pct_2dp(true_profit_cents, gmv_cents)
        orders = max(1, gmv_cents // 4200)
        aov_cents = gmv_cents // orders

        close_date = date(tax_year, month_num, last_day).isoformat()
        close_doc: dict[str, Any] = {
            "date": close_date,
            "shop": resolved_shop,
            "locale": "en",
            "headline": (
                f"Month {month_num:02d} Close | GMV {_fmt_usd(gmv_cents)} | "
                f"Profit {_fmt_usd(true_profit_cents)} ({margin_pct:.1f}%)"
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
            "free": True,
            "offline": True,
        }
        full_proof = build_close_proof(close_doc, chain_prev=prev_chain)
        prev_chain = str(full_proof["chain_hash"])
        close_doc["proof"] = proof_summary(full_proof)

        closes.append(close_doc)
        total_recorded_gmv_cents += gmv_cents
        total_fees_cents += fees_cents
        total_shipping_cents += shipping_cents
        total_cogs_cents += cogs_cents

    sales_tax_cents = _round_cents(Decimal(total_recorded_gmv_cents) * Decimal("0.075"))
    returns_cents = _round_cents(Decimal(total_recorded_gmv_cents) * Decimal("0.028"))
    expected_1099k_cents = total_recorded_gmv_cents + sales_tax_cents + returns_cents

    packaging_cents = 192_000 + rng.randint(-12_000, 18_000)  # ~$1,800..$2,100
    software_cents = 154_800 + rng.randint(-6_000, 12_000)  # ~$1,488..$1,668
    equipment_cents = 124_500 + rng.randint(-9_500, 15_500)  # ~$1,150..$1,400

    other_deductions: list[dict[str, Any]] = [
        {
            "name": "Shipping Boxes, Mailers & Packaging Supplies",
            "category": "packaging_supplies",
            "schedule_c_line": "27b",
            "amount_usd": _cents_to_usd(packaging_cents),
            "citation": f"[receipts:packaging:{tax_year}]",
        },
        {
            "name": "Shopify, Shipping Label & Bookkeeping Software",
            "category": "software_subscriptions",
            "schedule_c_line": "27b",
            "amount_usd": _cents_to_usd(software_cents),
            "citation": f"[receipts:software:{tax_year}]",
        },
        {
            "name": "Thermal Label Printer, Scales & Studio Supplies",
            "category": "studio_supplies",
            "schedule_c_line": "27b",
            "amount_usd": _cents_to_usd(equipment_cents),
            "citation": f"[receipts:studio_supplies:{tax_year}]",
        },
    ]

    home_office_cents = 150_000  # $1,500.00 IRS simplified home office (300 sq ft x $5)
    other_total_cents = packaging_cents + software_cents + equipment_cents
    net_profit_cents = (
        total_recorded_gmv_cents
        - total_cogs_cents
        - total_fees_cents
        - total_shipping_cents
        - other_total_cents
        - home_office_cents
    )
    est_tax = _compute_tax_components_cents(net_profit_cents, Decimal("22.0"), Decimal("5.0"))
    # Partial vault funding (~68% of estimated tax) so demo highlights an exact funding gap.
    vault_balance_cents = _round_cents(Decimal(est_tax["total_estimated_tax_cents"]) * Decimal("0.68"))

    return {
        "closes": closes,
        "form_1099k_gross_usd": _cents_to_usd(expected_1099k_cents),
        "tax_year": tax_year,
        "sales_tax_passthrough_usd": _cents_to_usd(sales_tax_cents),
        "returns_allowances_usd": _cents_to_usd(returns_cents),
        "other_deductions": other_deductions,
        "home_office_usd": _cents_to_usd(home_office_cents),
        "federal_marginal_pct": 22.0,
        "state_tax_pct": 5.0,
        "tax_vault_balance_usd": _cents_to_usd(vault_balance_cents),
        "shop": resolved_shop,
    }


# ---------------------------------------------------------------------------
# Terminal & Markdown Renderers
# ---------------------------------------------------------------------------


def _render_progress_bar(pct: float, width: int = 24) -> str:
    clamped = max(0.0, min(100.0, float(pct)))
    filled = int(round((clamped / 100.0) * width))
    return f"[{'#' * filled}{'-' * (width - filled)}]"


def render_tax_season_terminal(report: dict[str, Any]) -> str:
    """Render a crisp ASCII/UTF-8 terminal dashboard for 1099-K & Schedule C tax season."""
    shop = _clean_single_line(report.get("shop") or "our shop")
    tax_year = str(report.get("tax_year") or "")
    status = _clean_single_line(report.get("status") or "UNKNOWN")
    closes_count = int(report.get("closes_count", 0) or 0)
    summary = _clean_single_line(report.get("summary") or "")
    verified = bool(report.get("reconciliation_verified", False))
    residual_c = int(report.get("residual_cents", 0) or 0)

    bridge = _as_dict(report.get("form_1099k_bridge"))
    sched_c = _as_dict(report.get("schedule_c"))
    tax_est = _as_dict(report.get("tax_estimate"))
    vault = _as_dict(report.get("vault"))
    vouchers = [v for v in (report.get("quarterly_vouchers") or []) if isinstance(v, dict)]
    cpa_notes = [str(n) for n in (report.get("cpa_notes") or []) if str(n).strip()]
    digests = [str(d) for d in (report.get("close_digests") or []) if str(d).strip()]
    disclaimer = _clean_single_line(report.get("disclaimer") or TAX_DISCLAIMER)

    bar = "=" * 86
    sep = "-" * 86
    lines: list[str] = [
        bar,
        f"OMNI-ONE TAX-SEASON ENGINE (1099-K <-> SCHEDULE C) | {shop} | TY {tax_year} | {status}",
        summary,
        bar,
        (
            f"  Closes Aggregated: {closes_count} | "
            f"Reconciliation: {'VERIFIED' if verified else 'FAILED'} (residual {_fmt_usd(residual_c)}) | "
            f"1099-K Status: {bridge.get('variance_status', 'UNKNOWN')}"
        ),
        "",
        "1. FORM 1099-K BOX 1A vs RECORDED GMV BRIDGE",
        sep,
        f"  {'Recorded GMV (Omni-One Closes)':<52} {_fmt_usd(_cents_field(bridge, 'recorded_gmv_cents', 'recorded_gmv_usd')):>16}",
        f"  {'+ Sales Tax Passthrough':<52} {_fmt_usd(_cents_field(bridge, 'sales_tax_passthrough_cents', 'sales_tax_passthrough_usd')):>16}",
        f"  {'+ Returns & Allowances':<52} {_fmt_usd(_cents_field(bridge, 'returns_allowances_cents', 'returns_allowances_usd')):>16}",
        sep,
        f"  {'= Expected Form 1099-K Box 1a Gross':<52} {_fmt_usd(_cents_field(bridge, 'expected_1099k_gross_cents', 'expected_1099k_gross_usd')):>16}",
        f"  {'  Reported Form 1099-K Box 1a Gross':<52} {_fmt_usd(_cents_field(bridge, 'reported_1099k_gross_cents', 'reported_1099k_gross_usd')):>16}",
        (
            f"  {'  Unexplained Variance (Reported - Expected)':<52} "
            f"{_fmt_usd(_cents_field(bridge, 'unexplained_variance_cents', 'unexplained_variance_usd'), signed=True):>16}  "
            f"[{bridge.get('variance_status', '')}]"
        ),
        "",
        "2. IRS SCHEDULE C (FORM 1040) LINE-ITEM BRIDGE",
        sep,
        f"  {'Line':<10} {'Description':<46} {'Amount':>14}  {'Citation'}",
        sep,
    ]

    for ln in sched_c.get("line_items") or []:
        if not isinstance(ln, dict):
            continue
        amt_c = _cents_field(ln, "amount_cents", "amount_usd")
        lines.append(
            f"  {str(ln.get('line', '')):<10} {str(ln.get('label', ''))[:46]:<46} "
            f"{_fmt_usd(amt_c):>14}  {ln.get('citation', '')}"
        )

    other_items = [x for x in (sched_c.get("other_deductions_breakdown") or []) if isinstance(x, dict)]
    if other_items:
        lines.extend(["", "  Itemized Line 27b Deductions:"])
        for item in other_items:
            amt_c = _cents_field(item, "amount_cents", "amount_usd")
            lines.append(
                f"    - {str(item.get('name', ''))[:48]:<48} {_fmt_usd(amt_c):>12}  {item.get('citation', '')}"
            )

    fed_tax_label = f"Federal Income Tax ({tax_est.get('federal_marginal_pct', 0)}% marginal)"
    state_tax_label = f"State Income Tax ({tax_est.get('state_tax_pct', 0)}% rate)"

    lines.extend(
        [
            "",
            "3. SELF-EMPLOYMENT & INCOME TAX ESTIMATE (1099-K SAVINGS)",
            sep,
            (
                f"  {'SE Taxable Earnings (92.35% of Line 31)':<52} "
                f"{_fmt_usd(_cents_field(tax_est, 'se_taxable_earnings_cents', 'se_taxable_earnings_usd')):>16}"
            ),
            (
                f"  {'Self-Employment Tax (15.3%)':<52} "
                f"{_fmt_usd(_cents_field(tax_est, 'self_employment_tax_cents', 'self_employment_tax_usd')):>16}"
            ),
            (
                f"  {'Deductible 1/2 Self-Employment Tax':<52} "
                f"{_fmt_usd(_cents_field(tax_est, 'half_se_deduction_cents', 'half_se_deduction_usd')):>16}"
            ),
            (
                f"  {'Taxable Business Income':<52} "
                f"{_fmt_usd(_cents_field(tax_est, 'taxable_income_cents', 'taxable_income_usd')):>16}"
            ),
            (
                f"  {fed_tax_label:<52} "
                f"{_fmt_usd(_cents_field(tax_est, 'federal_income_tax_cents', 'federal_income_tax_usd')):>16}"
            ),
            (
                f"  {state_tax_label:<52} "
                f"{_fmt_usd(_cents_field(tax_est, 'state_income_tax_cents', 'state_income_tax_usd')):>16}"
            ),
            sep,
            (
                f"  {'TOTAL ESTIMATED ANNUAL TAX (Reconciled)':<52} "
                f"{_fmt_usd(_cents_field(tax_est, 'total_estimated_tax_cents', 'total_estimated_tax_usd')):>16}"
            ),
            (
                f"  {'Naive Tax on Raw 1099-K Gross (No Deductions)':<52} "
                f"{_fmt_usd(_cents_field(tax_est, 'naive_gross_tax_cents', 'naive_gross_tax_usd')):>16}"
            ),
            (
                f"  {'ESTIMATED TAX SAVED BY RECONCILING 1099-K':<52} "
                f"{_fmt_usd(_cents_field(tax_est, 'deductions_tax_savings_cents', 'deductions_tax_savings_usd')):>16}"
            ),
            "",
            "4. QUARTERLY FORM 1040-ES VOUCHER SCHEDULE",
            sep,
            f"  {'Quarter':<10} {'Income Period':<20} {'IRS Due Date':<16} {'Voucher Amount':>16}  {'Citation'}",
            sep,
        ]
    )

    for v in vouchers:
        amt_c = _cents_field(v, "amount_cents", "amount_usd")
        lines.append(
            f"  {str(v.get('quarter', '')):<10} {str(v.get('period_label', '')):<20} "
            f"{str(v.get('due_date', '')):<16} {_fmt_usd(amt_c):>16}  {v.get('citation', '')}"
        )
    v_sum_c = int(report.get("quarterly_vouchers_sum_cents", _cents_field(tax_est, "total_estimated_tax_cents", "total_estimated_tax_usd")))
    lines.extend(
        [
            sep,
            f"  {'TOTAL':<48} {_fmt_usd(v_sum_c):>16}",
            "",
            "5. TAX RESERVE VAULT READINESS",
            sep,
        ]
    )

    cov_pct = float(vault.get("vault_coverage_pct", report.get("vault_coverage_pct", 0.0)) or 0.0)
    bar_str = _render_progress_bar(cov_pct)
    bal_c = _cents_field(vault, "tax_vault_balance_cents", "tax_vault_balance_usd")
    gap_c = _cents_field(vault, "vault_funding_gap_cents", "vault_funding_gap_usd")
    surplus_c = _cents_field(vault, "vault_surplus_cents", "vault_surplus_usd")
    lines.extend(
        [
            f"  Coverage: {bar_str} {cov_pct:.1f}% ({vault.get('vault_status', '')})",
            f"  Vault Balance: {_fmt_usd(bal_c)} | Funding Gap: {_fmt_usd(gap_c)} | Surplus: {_fmt_usd(surplus_c)}",
        ]
    )

    if cpa_notes:
        lines.extend(["", "6. CPA REVIEW NOTES", sep])
        for note in cpa_notes:
            lines.append(f"  * {note}")

    if digests:
        preview = ", ".join(d[:12] for d in digests[:4])
        more = f" (+{len(digests) - 4} more)" if len(digests) > 4 else ""
        lines.extend(["", f"  VCP Anchors ({len(digests)} closes): {preview}{more}"])

    lines.extend(["", f"  DISCLAIMER: {disclaimer}", bar])
    return "\n".join(lines) + "\n"


def render_tax_season_markdown(report: dict[str, Any]) -> str:
    """Render a CPA/digest-ready Markdown report for 1099-K <-> Schedule C tax season."""
    shop = _md_escape(report.get("shop") or "our shop")
    tax_year = _md_escape(report.get("tax_year") or "")
    status = _md_escape(report.get("status") or "UNKNOWN")
    schema = _md_escape(report.get("schema_version") or TAX_SEASON_SCHEMA_VERSION)
    closes_count = int(report.get("closes_count", 0) or 0)
    summary = _clean_single_line(report.get("summary") or "")
    verified = bool(report.get("reconciliation_verified", False))
    residual_c = int(report.get("residual_cents", 0) or 0)

    bridge = _as_dict(report.get("form_1099k_bridge"))
    sched_c = _as_dict(report.get("schedule_c"))
    tax_est = _as_dict(report.get("tax_estimate"))
    vault = _as_dict(report.get("vault"))
    vouchers = [v for v in (report.get("quarterly_vouchers") or []) if isinstance(v, dict)]
    cpa_notes = [_clean_single_line(n) for n in (report.get("cpa_notes") or []) if str(n).strip()]
    digests = [str(d) for d in (report.get("close_digests") or []) if str(d).strip()]
    disclaimer = _clean_single_line(report.get("disclaimer") or TAX_DISCLAIMER)

    lines: list[str] = [
        f"## Omni-One Tax-Season Packet (1099-K & Schedule C): {shop} — TY {tax_year} (`{status}`)",
        "",
        f"> **{summary}**",
        "",
        (
            f"- **Schema**: `{schema}` | **Closes Aggregated**: `{closes_count}` | "
            f"**Reconciliation Verified**: `{verified}` (residual `{_fmt_usd(residual_c)}`) | "
            f"**1099-K Status**: `{_md_escape(bridge.get('variance_status', ''))}`"
        ),
        (
            f"- **Schedule C Line 31 Net Profit**: `{_fmt_usd(_cents_field(sched_c, 'line_31_net_profit_cents', 'line_31_net_profit_usd'))}` | "
            f"**Total Estimated Tax**: `{_fmt_usd(_cents_field(tax_est, 'total_estimated_tax_cents', 'total_estimated_tax_usd'))}` | "
            f"**Tax Saved vs Raw 1099-K**: `{_fmt_usd(_cents_field(tax_est, 'deductions_tax_savings_cents', 'deductions_tax_savings_usd'))}`"
        ),
        "",
        "### 1. Form 1099-K Box 1a vs Recorded GMV Bridge",
        "",
        "| Component | Amount | Notes |",
        "| --- | ---: | --- |",
        f"| Recorded GMV (Omni-One Closes) | {_fmt_usd(_cents_field(bridge, 'recorded_gmv_cents', 'recorded_gmv_usd'))} | Aggregated from `{closes_count}` VCP-anchored closes |",
        f"| + Sales Tax Passthrough | {_fmt_usd(_cents_field(bridge, 'sales_tax_passthrough_cents', 'sales_tax_passthrough_usd'))} | Deducted on Schedule C Line 23 |",
        f"| + Returns & Allowances | {_fmt_usd(_cents_field(bridge, 'returns_allowances_cents', 'returns_allowances_usd'))} | Deducted on Schedule C Line 2 |",
        f"| **Expected 1099-K Gross** | **{_fmt_usd(_cents_field(bridge, 'expected_1099k_gross_cents', 'expected_1099k_gross_usd'))}** | Recorded GMV + Sales Tax + Returns |",
        f"| **Reported 1099-K Box 1a** | **{_fmt_usd(_cents_field(bridge, 'reported_1099k_gross_cents', 'reported_1099k_gross_usd'))}** | Carried to Schedule C Line 1 |",
        f"| Unexplained Variance | {_fmt_usd(_cents_field(bridge, 'unexplained_variance_cents', 'unexplained_variance_usd'), signed=True)} | `{_md_escape(bridge.get('variance_status', ''))}` |",
        "",
        "### 2. IRS Schedule C (Form 1040) Line-Item Bridge",
        "",
        "| Line | Description | Amount | Citation |",
        "| --- | --- | ---: | --- |",
    ]

    for ln in sched_c.get("line_items") or []:
        if not isinstance(ln, dict):
            continue
        amt_c = _cents_field(ln, "amount_cents", "amount_usd")
        line_lbl = _md_escape(ln.get("line") or "")
        desc_lbl = _md_escape(ln.get("label") or "")
        cite_lbl = _md_escape(ln.get("citation") or "")
        if ln.get("kind") == "total":
            lines.append(f"| **{line_lbl}** | **{desc_lbl}** | **{_fmt_usd(amt_c)}** | `{cite_lbl}` |")
        else:
            lines.append(f"| {line_lbl} | {desc_lbl} | {_fmt_usd(amt_c)} | `{cite_lbl}` |")

    other_items = [x for x in (sched_c.get("other_deductions_breakdown") or []) if isinstance(x, dict)]
    if other_items:
        lines.extend(
            [
                "",
                "#### Itemized Line 27b Deductions",
                "",
                "| # | Expense | Category | Amount | Citation |",
                "| ---: | --- | --- | ---: | --- |",
            ]
        )
        for item in other_items:
            amt_c = _cents_field(item, "amount_cents", "amount_usd")
            lines.append(
                f"| {int(item.get('index', 0) or 0)} | {_md_escape(item.get('name', ''))} "
                f"| `{_md_escape(item.get('category', 'general'))}` | {_fmt_usd(amt_c)} "
                f"| `{_md_escape(item.get('citation', ''))}` |"
            )

    lines.extend(
        [
            "",
            "### 3. Self-Employment & Estimated Income Tax (Schedule SE + Federal + State)",
            "",
            "| Tax Component | Amount |",
            "| --- | ---: |",
            f"| SE Taxable Earnings (92.35% of Line 31) | {_fmt_usd(_cents_field(tax_est, 'se_taxable_earnings_cents', 'se_taxable_earnings_usd'))} |",
            f"| Self-Employment Tax (15.3%) | {_fmt_usd(_cents_field(tax_est, 'self_employment_tax_cents', 'self_employment_tax_usd'))} |",
            f"| Deductible 1/2 SE Tax | {_fmt_usd(_cents_field(tax_est, 'half_se_deduction_cents', 'half_se_deduction_usd'))} |",
            f"| Taxable Income After 1/2 SE Deduction | {_fmt_usd(_cents_field(tax_est, 'taxable_income_cents', 'taxable_income_usd'))} |",
            f"| Federal Income Tax ({tax_est.get('federal_marginal_pct', 0)}% marginal) | {_fmt_usd(_cents_field(tax_est, 'federal_income_tax_cents', 'federal_income_tax_usd'))} |",
            f"| State Income Tax ({tax_est.get('state_tax_pct', 0)}% rate) | {_fmt_usd(_cents_field(tax_est, 'state_income_tax_cents', 'state_income_tax_usd'))} |",
            f"| **Total Estimated Annual Tax (Reconciled)** | **{_fmt_usd(_cents_field(tax_est, 'total_estimated_tax_cents', 'total_estimated_tax_usd'))}** |",
            f"| Naive Tax on Raw 1099-K Gross | {_fmt_usd(_cents_field(tax_est, 'naive_gross_tax_cents', 'naive_gross_tax_usd'))} |",
            f"| **Deductions Tax Savings** | **{_fmt_usd(_cents_field(tax_est, 'deductions_tax_savings_cents', 'deductions_tax_savings_usd'))}** |",
            "",
            "### 4. Form 1040-ES Quarterly Estimated Tax Vouchers",
            "",
            "| Quarter | Period | IRS Due Date | Voucher Amount | Citation |",
            "| --- | --- | --- | ---: | --- |",
        ]
    )

    for v in vouchers:
        amt_c = _cents_field(v, "amount_cents", "amount_usd")
        lines.append(
            f"| `{_md_escape(v.get('quarter', ''))}` | {_md_escape(v.get('period_label', ''))} "
            f"| `{_md_escape(v.get('due_date', ''))}` | {_fmt_usd(amt_c)} "
            f"| `{_md_escape(v.get('citation', ''))}` |"
        )

    cov_pct = float(vault.get("vault_coverage_pct", report.get("vault_coverage_pct", 0.0)) or 0.0)
    lines.extend(
        [
            "",
            "### 5. Tax Reserve Vault Readiness",
            "",
            "| Metric | Value |",
            "| --- | ---: |",
            f"| Vault Balance | {_fmt_usd(_cents_field(vault, 'tax_vault_balance_cents', 'tax_vault_balance_usd'))} |",
            f"| Estimated Annual Tax | {_fmt_usd(_cents_field(vault, 'total_estimated_tax_cents', 'total_estimated_tax_usd'))} |",
            f"| Vault Funding Gap | {_fmt_usd(_cents_field(vault, 'vault_funding_gap_cents', 'vault_funding_gap_usd'))} |",
            f"| Vault Coverage | `{cov_pct:.1f}%` (`{_md_escape(vault.get('vault_status', ''))}`) |",
        ]
    )

    if cpa_notes:
        lines.extend(["", "### 6. CPA Review Notes", ""])
        for note in cpa_notes:
            lines.append(f"- {note}")

    if digests:
        preview = ", ".join(f"`{d[:12]}`" for d in digests[:6])
        more = f" (+{len(digests) - 6} more)" if len(digests) > 6 else ""
        lines.extend(["", f"**VCP Close Digests ({len(digests)})**: {preview}{more}"])

    lines.extend(["", f"> _{disclaimer}_"])
    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "TAX_SEASON_SCHEMA_VERSION",
    "SE_TAX_NET_EARNINGS_FACTOR",
    "SE_TAX_RATE",
    "QUARTERLY_DUE_DATES",
    "TAX_DISCLAIMER",
    "reconcile_1099k_schedule_c",
    "schedule_c_to_csv",
    "make_demo_tax_season_inputs",
    "render_tax_season_terminal",
    "render_tax_season_markdown",
]
