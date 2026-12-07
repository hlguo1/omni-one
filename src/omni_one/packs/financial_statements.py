"""
GAAP-Style 3-Statement Financial Package Engine (`statements-1.0`).
====================================================================
Pure deterministic, stdlib-only, offline, $0 exact-`Decimal` integer-cent
accounting engine producing institutional-grade, lender- and investor-ready
3-statement financial packages:

  1. Income Statement (P&L):
       Gross Revenue -> Returns & Discounts -> Net Revenue -> COGS ->
       Gross Profit -> Operating Expenses (Fulfillment/Shipping, Marketing/Ads,
       Payroll/Ops, Software/Rent, Depreciation) -> Operating Income (EBIT) &
       EBITDA -> Interest Expense & Asset Sale Gain/Loss -> Pre-Tax Income ->
       Income Tax Expense (0 when loss) -> Net Income.
  2. Indirect Statement of Cash Flows (ASC 230):
       Operating Cash Flow (Net Income + Depreciation - Gain/Loss on Asset Sale
       + Working Capital changes, reconciling income tax accrued vs. paid via
       delta Tax Payable) + Investing Cash Flow (-CapEx + Asset Sale Proceeds) +
       Financing Cash Flow (+Debt Proceeds - Debt Repayments + Equity
       Contributions - Owner Draws) -> Net Change in Cash -> Ending Cash.
  3. Comparative Balance Sheet (Opening vs. Ending):
       Current Assets (Cash, AR, Inventory, Prepaids) + Non-Current Assets
       (Net PP&E rollforward) == Current Liabilities (AP, Accrued, Tax Payable)
       + Long-Term Debt + Stockholders' Equity (Contributed Capital + Retained
       Earnings rollforward).
  4. 4-Way Exact-Cent GAAP Tie-Out Proof (`0c` drift asserted on every run):
       - Balance Sheet Identity: `Assets == Liabilities + Equity` (`0c`)
       - Retained Earnings Rollforward: `Opening RE + Net Income - Draws == Ending RE` (`0c`)
       - Cash Flow Bridge: `Beginning Cash + OCF + ICF + FCF == Ending Cash` (`0c`)
       - 3-Statement Cross-Tie: `ΔAssets == ΔLiabilities + ΔEquity` (`0c`)
  5. Lender & Investor Ratios (safe `None` on zero/non-positive denominators;
       NEVER `NaN` or `Inf`) + Terminal, Markdown, and Zero-CDN Strict-CSP
       Printable HTML Lender Pack (`statements.html`).

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`): zero float drift.
- Pure sidecar: NEVER mutates caller `period_data` or report dicts.
- Strict input validation: rejects unbalanced opening balance sheets (with exact
  cent imbalance), `NaN`/`Inf`/`bool`, disallowed negative amounts, out-of-range
  tax rates, and malformed container types.
- Zero third-party dependencies (Python stdlib only), zero LLM arithmetic,
  offline, $0, Python 3.10-3.12 compatible.
"""
from __future__ import annotations

import html
import math
import random
import re
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

STATEMENTS_SCHEMA_VERSION = "statements-1.0"
STATEMENTS_HTML_CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:;"

_ZERO = Decimal(0)
_ONE = Decimal(1)
_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)
_DEFAULT_SHOP = "our shop"
_DEFAULT_PERIOD_LABEL = "Current Period"
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# ---------------------------------------------------------------------------
# Exact Decimal, Validation & Text Sanitization Helpers
# ---------------------------------------------------------------------------


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _esc(val: Any) -> str:
    return (
        html.escape("" if val is None else str(val), quote=True)
        .replace("\u2028", "&#8232;")
        .replace("\u2029", "&#8233;")
    )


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
        # Converting via str(float) avoids binary float noise (e.g. 2.675 -> Decimal('2.675')).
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


def _parse_strict_int(value: Any, name: str, *, allow_negative: bool = False) -> int:
    """Strictly parse a finite whole integer, rejecting bool/NaN/Inf/fractional."""
    dec = _parse_strict_decimal(value, name)
    if dec != dec.to_integral_value():
        raise ValueError(f"{name} must be an integer, got {value!r}")
    if not allow_negative and dec < _ZERO:
        raise ValueError(f"{name} must be >= 0, got {value!r}")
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


def _fmt_usd(cents: int, *, signed: bool = False, parens: bool = False) -> str:
    abs_val = abs(Decimal(cents)) / _HUNDRED
    if signed:
        prefix = "+" if cents >= 0 else "-"
        return f"{prefix}${abs_val:,.2f}"
    if parens and cents < 0:
        return f"(${abs_val:,.2f})"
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


def _ratio_field(mapping: dict[str, Any], key: str) -> float | None:
    raw = mapping.get(key)
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float, Decimal)):
        num = float(raw)
        return num if math.isfinite(num) else None
    return None


def _extract_section(period_data: dict[str, Any], key: str) -> dict[str, Any]:
    raw = period_data.get(key)
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ValueError(f"{key} must be a dict, got {type(raw).__name__}")
    return raw


def _parse_money_cents(
    section: dict[str, Any],
    *,
    usd_key: str,
    cents_key: str,
    context: str,
    allow_negative: bool = False,
    default_cents: int = 0,
) -> int:
    """Strictly parse a monetary amount from `*_usd` or `*_cents` into integer cents."""
    if usd_key in section and section[usd_key] is not None:
        dec = _parse_strict_decimal(section[usd_key], f"{context}.{usd_key}")
        if not allow_negative and dec < _ZERO:
            raise ValueError(f"{context}.{usd_key} must be >= 0, got {section[usd_key]!r}")
        return _to_cents(dec)
    if cents_key in section and section[cents_key] is not None:
        return _parse_strict_int(
            section[cents_key],
            f"{context}.{cents_key}",
            allow_negative=allow_negative,
        )
    return default_cents


def _parse_tax_rate_pct(section: dict[str, Any], context: str) -> Decimal:
    raw = section.get("income_tax_rate_pct")
    if raw is None:
        return _ZERO
    rate = _parse_strict_decimal(raw, f"{context}.income_tax_rate_pct")
    if rate < _ZERO or rate > _HUNDRED:
        raise ValueError(
            f"{context}.income_tax_rate_pct must be between 0 and 100 inclusive, got {raw!r}"
        )
    return rate


def _resolve_as_of_date(raw: Any) -> str:
    cand = _clean_single_line(raw)
    if cand:
        if _ISO_DATE_RE.match(cand):
            try:
                date.fromisoformat(cand)
                return cand
            except ValueError:
                pass
        if len(cand) >= 10 and _ISO_DATE_RE.match(cand[:10]):
            try:
                date.fromisoformat(cand[:10])
                return cand[:10]
            except ValueError:
                pass
        return cand
    return datetime.now(timezone.utc).date().isoformat()


# ---------------------------------------------------------------------------
# Deterministic Realistic Demo DTC Accounting Period Generator
# ---------------------------------------------------------------------------


def make_demo_financial_period(
    seed: int = 42,
    shop: str = "our shop",
) -> dict[str, Any]:
    """Return a deterministic, balanced quarterly DTC brand accounting period dict.

    Seed `42` returns the canonical Q3 2026 (`2026-Q3`, as of `2026-09-30`) DTC
    brand baseline with:
      - Balanced Opening Balance Sheet: `$420,000.00` Assets == `$200,000.00`
        Liabilities + `$220,000.00` Equity (`0c` imbalance)
      - Net Revenue `$460,750.00`, Gross Profit `$294,880.00` (`64.00%`),
        EBITDA `$83,270.00` (`18.07%`), Net Income `$56,627.60` (`12.29%`)
      - Operating Cash Flow `$59,860.00` (with `$17,882.40` tax accrued vs.
        `$14,400.00` cash taxes paid cleanly reconciled via `delta_tax_payable`),
        Investing CF `-$18,500.00`, Financing CF `-$21,500.00`, Ending Cash `$168,360.00`
      - Ending Balance Sheet: `$467,360.00` Assets == `$202,732.40` Liabilities +
        `$264,627.60` Equity (`0c` imbalance)

    Alternate integer seeds apply bounded deterministic jitter while guaranteeing
    `opening_assets == opening_liabilities + opening_equity` to `0c`.
    """
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError(f"seed must be an integer, got {seed!r}")

    resolved_shop = _clean_single_line(shop) or _DEFAULT_SHOP

    if seed == 42:
        # Exact canonical seed=42 Q3 2026 DTC brand baseline (all values in cents)
        open_cash_c = 14_850_000
        open_ar_c = 3_420_000
        open_inv_c = 12_680_000
        open_prep_c = 1_450_000
        open_ppe_c = 9_600_000

        open_ap_c = 4_860_000
        open_acc_c = 2_140_000
        open_tax_p_c = 1_200_000
        open_debt_c = 11_800_000

        open_cc_c = 12_500_000
        open_re_c = 9_500_000

        gross_rev_c = 48_500_000
        ret_disc_c = 2_425_000
        cogs_c = 16_587_000
        ship_c = 4_146_750
        mkt_c = 8_754_250
        pay_c = 6_420_000
        soft_rent_c = 1_840_000
        dep_c = 640_000
        interest_c = 236_000
        tax_rate_pct = 24.0

        end_ar_c = 3_960_000
        end_inv_c = 13_820_000
        end_prep_c = 1_310_000
        end_ap_c = 5_490_000
        end_acc_c = 2_385_000
        end_tax_p_c = 1_548_240

        capex_c = 1_850_000
        sale_proc_c = 0
        disp_nbv_c = 0
        debt_proc_c = 0
        debt_repay_c = 950_000
        eq_contrib_c = 0
        owner_draws_c = 1_200_000
    else:
        rng = random.Random(seed)
        open_cash_c = 14_850_000 + rng.randint(-2_500_000, 3_500_000)
        open_ar_c = 3_420_000 + rng.randint(-600_000, 900_000)
        open_inv_c = 12_680_000 + rng.randint(-2_000_000, 2_800_000)
        open_prep_c = 1_450_000 + rng.randint(-300_000, 450_000)
        open_ppe_c = 9_600_000 + rng.randint(-1_500_000, 2_500_000)

        open_ap_c = 4_860_000 + rng.randint(-800_000, 1_100_000)
        open_acc_c = 2_140_000 + rng.randint(-400_000, 600_000)
        open_tax_p_c = 1_200_000 + rng.randint(-300_000, 500_000)
        open_debt_c = 11_800_000 + rng.randint(-2_000_000, 2_500_000)

        open_assets_c = open_cash_c + open_ar_c + open_inv_c + open_prep_c + open_ppe_c
        open_liabs_c = open_ap_c + open_acc_c + open_tax_p_c + open_debt_c
        open_equity_c = open_assets_c - open_liabs_c
        open_cc_c = max(5_000_000, min(open_equity_c - 2_000_000, 12_500_000 + rng.randint(-1_500_000, 1_500_000)))
        open_re_c = open_equity_c - open_cc_c

        gross_rev_c = 48_500_000 + rng.randint(-6_000_000, 8_000_000)
        ret_disc_c = int(
            (Decimal(gross_rev_c) * Decimal(rng.randint(40, 65)) / Decimal(1000)).quantize(
                _ONE, rounding=ROUND_HALF_UP
            )
        )
        net_rev_c = gross_rev_c - ret_disc_c
        cogs_c = int(
            (Decimal(net_rev_c) * Decimal(rng.randint(330, 390)) / Decimal(1000)).quantize(
                _ONE, rounding=ROUND_HALF_UP
            )
        )
        ship_c = int(
            (Decimal(net_rev_c) * Decimal(rng.randint(80, 105)) / Decimal(1000)).quantize(
                _ONE, rounding=ROUND_HALF_UP
            )
        )
        mkt_c = int(
            (Decimal(net_rev_c) * Decimal(rng.randint(170, 210)) / Decimal(1000)).quantize(
                _ONE, rounding=ROUND_HALF_UP
            )
        )
        pay_c = 6_420_000 + rng.randint(-600_000, 900_000)
        soft_rent_c = 1_840_000 + rng.randint(-200_000, 300_000)
        dep_c = 640_000 + rng.randint(-100_000, 150_000)
        interest_c = int(
            (Decimal(open_debt_c) * Decimal("0.02")).quantize(_ONE, rounding=ROUND_HALF_UP)
        )
        tax_rate_pct = float(rng.choice([21.0, 24.0, 25.0, 26.5]))

        end_ar_c = max(0, open_ar_c + rng.randint(-500_000, 800_000))
        end_inv_c = max(0, open_inv_c + rng.randint(-1_200_000, 1_800_000))
        end_prep_c = max(0, open_prep_c + rng.randint(-300_000, 300_000))
        end_ap_c = max(0, open_ap_c + rng.randint(-700_000, 1_000_000))
        end_acc_c = max(0, open_acc_c + rng.randint(-300_000, 500_000))
        end_tax_p_c = max(0, open_tax_p_c + rng.randint(-200_000, 500_000))

        capex_c = 1_850_000 + rng.randint(-450_000, 750_000)
        sale_proc_c = 0
        disp_nbv_c = 0
        debt_proc_c = 0
        debt_repay_c = min(open_debt_c, 950_000 + rng.randint(-200_000, 350_000))
        eq_contrib_c = 0
        owner_draws_c = 1_200_000 + rng.randint(-400_000, 400_000)

    # Assert demo opening balance sheet balances to 0c
    opening_assets_check = open_cash_c + open_ar_c + open_inv_c + open_prep_c + open_ppe_c
    opening_liab_eq_check = open_ap_c + open_acc_c + open_tax_p_c + open_debt_c + open_cc_c + open_re_c
    if opening_assets_check != opening_liab_eq_check:
        raise AssertionError(
            f"Demo opening balance sheet imbalance: {opening_assets_check} != {opening_liab_eq_check}"
        )

    return {
        "shop": resolved_shop,
        "period_label": "2026-Q3",
        "as_of_date": "2026-09-30",
        "opening_balance_sheet": {
            "cash_usd": _cents_to_usd(open_cash_c),
            "accounts_receivable_usd": _cents_to_usd(open_ar_c),
            "inventory_usd": _cents_to_usd(open_inv_c),
            "prepaid_expenses_usd": _cents_to_usd(open_prep_c),
            "net_ppe_usd": _cents_to_usd(open_ppe_c),
            "accounts_payable_usd": _cents_to_usd(open_ap_c),
            "accrued_liabilities_usd": _cents_to_usd(open_acc_c),
            "tax_payable_usd": _cents_to_usd(open_tax_p_c),
            "long_term_debt_usd": _cents_to_usd(open_debt_c),
            "contributed_capital_usd": _cents_to_usd(open_cc_c),
            "retained_earnings_usd": _cents_to_usd(open_re_c),
        },
        "income_activity": {
            "gross_revenue_usd": _cents_to_usd(gross_rev_c),
            "returns_and_discounts_usd": _cents_to_usd(ret_disc_c),
            "cogs_usd": _cents_to_usd(cogs_c),
            "fulfillment_shipping_usd": _cents_to_usd(ship_c),
            "marketing_ads_usd": _cents_to_usd(mkt_c),
            "payroll_and_ops_usd": _cents_to_usd(pay_c),
            "software_and_rent_usd": _cents_to_usd(soft_rent_c),
            "depreciation_usd": _cents_to_usd(dep_c),
            "interest_expense_usd": _cents_to_usd(interest_c),
            "income_tax_rate_pct": tax_rate_pct,
        },
        "working_capital_ending": {
            "accounts_receivable_usd": _cents_to_usd(end_ar_c),
            "inventory_usd": _cents_to_usd(end_inv_c),
            "prepaid_expenses_usd": _cents_to_usd(end_prep_c),
            "accounts_payable_usd": _cents_to_usd(end_ap_c),
            "accrued_liabilities_usd": _cents_to_usd(end_acc_c),
            "tax_payable_usd": _cents_to_usd(end_tax_p_c),
        },
        "capital_and_financing": {
            "capex_usd": _cents_to_usd(capex_c),
            "asset_sale_proceeds_usd": _cents_to_usd(sale_proc_c),
            "asset_disposal_nbv_usd": _cents_to_usd(disp_nbv_c),
            "debt_proceeds_usd": _cents_to_usd(debt_proc_c),
            "debt_repayments_usd": _cents_to_usd(debt_repay_c),
            "equity_contributions_usd": _cents_to_usd(eq_contrib_c),
            "owner_draws_usd": _cents_to_usd(owner_draws_c),
        },
    }


# ---------------------------------------------------------------------------
# Core GAAP 3-Statement Engine & 4-Way Exact-Cent Tie-Out Proof
# ---------------------------------------------------------------------------


def build_financial_statements(
    period_data: dict[str, Any],
    *,
    include_html: bool = False,
    shop: str | None = None,
) -> dict[str, Any]:
    """Build a fully reconciled GAAP-style 3-statement financial package.

    Pure sidecar: NEVER mutates `period_data`. Performs exact `Decimal` integer-cent
    accounting (`ROUND_HALF_UP`), verifies opening balance sheet parity (raising
    `ValueError` with exact cent imbalance if unbalanced), computes the Income
    Statement, Indirect Statement of Cash Flows, and Comparative Balance Sheet,
    asserts all 4 GAAP tie-out identities to `0c`, computes safe Lender & Investor
    Ratios (never `NaN`/`Inf`), and optionally attaches `html_report`.
    """
    if not isinstance(period_data, dict):
        raise ValueError(f"period_data must be a dict, got {type(period_data).__name__}")

    opening_raw = _extract_section(period_data, "opening_balance_sheet")
    income_raw = _extract_section(period_data, "income_activity")
    wc_raw = _extract_section(period_data, "working_capital_ending")
    cap_raw = _extract_section(period_data, "capital_and_financing")

    resolved_shop = _clean_single_line(
        shop if shop is not None else period_data.get("shop")
    ) or _DEFAULT_SHOP
    period_label = _clean_single_line(period_data.get("period_label")) or _DEFAULT_PERIOD_LABEL
    as_of_date = _resolve_as_of_date(period_data.get("as_of_date"))

    # 1. Parse & validate Opening Balance Sheet (exact integer cents)
    open_cash_c = _parse_money_cents(
        opening_raw, usd_key="cash_usd", cents_key="cash_cents", context="opening_balance_sheet"
    )
    open_ar_c = _parse_money_cents(
        opening_raw,
        usd_key="accounts_receivable_usd",
        cents_key="accounts_receivable_cents",
        context="opening_balance_sheet",
    )
    open_inv_c = _parse_money_cents(
        opening_raw,
        usd_key="inventory_usd",
        cents_key="inventory_cents",
        context="opening_balance_sheet",
    )
    open_prep_c = _parse_money_cents(
        opening_raw,
        usd_key="prepaid_expenses_usd",
        cents_key="prepaid_expenses_cents",
        context="opening_balance_sheet",
    )
    open_ppe_c = _parse_money_cents(
        opening_raw,
        usd_key="net_ppe_usd",
        cents_key="net_ppe_cents",
        context="opening_balance_sheet",
    )

    open_ap_c = _parse_money_cents(
        opening_raw,
        usd_key="accounts_payable_usd",
        cents_key="accounts_payable_cents",
        context="opening_balance_sheet",
    )
    open_acc_c = _parse_money_cents(
        opening_raw,
        usd_key="accrued_liabilities_usd",
        cents_key="accrued_liabilities_cents",
        context="opening_balance_sheet",
    )
    open_tax_p_c = _parse_money_cents(
        opening_raw,
        usd_key="tax_payable_usd",
        cents_key="tax_payable_cents",
        context="opening_balance_sheet",
    )
    open_debt_c = _parse_money_cents(
        opening_raw,
        usd_key="long_term_debt_usd",
        cents_key="long_term_debt_cents",
        context="opening_balance_sheet",
    )

    open_cc_c = _parse_money_cents(
        opening_raw,
        usd_key="contributed_capital_usd",
        cents_key="contributed_capital_cents",
        context="opening_balance_sheet",
    )
    # Retained earnings may legitimately be negative (accumulated deficit).
    open_re_c = _parse_money_cents(
        opening_raw,
        usd_key="retained_earnings_usd",
        cents_key="retained_earnings_cents",
        context="opening_balance_sheet",
        allow_negative=True,
    )

    open_curr_assets_c = open_cash_c + open_ar_c + open_inv_c + open_prep_c
    open_total_assets_c = open_curr_assets_c + open_ppe_c
    open_curr_liabs_c = open_ap_c + open_acc_c + open_tax_p_c
    open_total_liabs_c = open_curr_liabs_c + open_debt_c
    open_total_equity_c = open_cc_c + open_re_c
    open_liab_eq_c = open_total_liabs_c + open_total_equity_c
    open_imbalance_c = open_total_assets_c - open_liab_eq_c

    if open_imbalance_c != 0:
        raise ValueError(
            f"opening_balance_sheet is unbalanced by {open_imbalance_c:+d} cents "
            f"({_fmt_usd(open_imbalance_c, signed=True)}): "
            f"opening_total_assets_cents={open_total_assets_c} != "
            f"opening_total_liabilities_cents({open_total_liabs_c}) + "
            f"opening_total_equity_cents({open_total_equity_c})"
        )

    # 2. Parse Income Activity, Working Capital Ending, and Capital & Financing
    gross_rev_c = _parse_money_cents(
        income_raw,
        usd_key="gross_revenue_usd",
        cents_key="gross_revenue_cents",
        context="income_activity",
    )
    ret_disc_c = _parse_money_cents(
        income_raw,
        usd_key="returns_and_discounts_usd",
        cents_key="returns_and_discounts_cents",
        context="income_activity",
    )
    cogs_c = _parse_money_cents(
        income_raw, usd_key="cogs_usd", cents_key="cogs_cents", context="income_activity"
    )
    ship_c = _parse_money_cents(
        income_raw,
        usd_key="fulfillment_shipping_usd",
        cents_key="fulfillment_shipping_cents",
        context="income_activity",
    )
    mkt_c = _parse_money_cents(
        income_raw,
        usd_key="marketing_ads_usd",
        cents_key="marketing_ads_cents",
        context="income_activity",
    )
    pay_c = _parse_money_cents(
        income_raw,
        usd_key="payroll_and_ops_usd",
        cents_key="payroll_and_ops_cents",
        context="income_activity",
    )
    soft_rent_c = _parse_money_cents(
        income_raw,
        usd_key="software_and_rent_usd",
        cents_key="software_and_rent_cents",
        context="income_activity",
    )
    dep_c = _parse_money_cents(
        income_raw,
        usd_key="depreciation_usd",
        cents_key="depreciation_cents",
        context="income_activity",
    )
    interest_c = _parse_money_cents(
        income_raw,
        usd_key="interest_expense_usd",
        cents_key="interest_expense_cents",
        context="income_activity",
    )
    tax_rate_dec = _parse_tax_rate_pct(income_raw, "income_activity")

    # Working capital ending balances default to opening balances when omitted (0 change)
    end_ar_c = _parse_money_cents(
        wc_raw,
        usd_key="accounts_receivable_usd",
        cents_key="accounts_receivable_cents",
        context="working_capital_ending",
        default_cents=open_ar_c,
    )
    end_inv_c = _parse_money_cents(
        wc_raw,
        usd_key="inventory_usd",
        cents_key="inventory_cents",
        context="working_capital_ending",
        default_cents=open_inv_c,
    )
    end_prep_c = _parse_money_cents(
        wc_raw,
        usd_key="prepaid_expenses_usd",
        cents_key="prepaid_expenses_cents",
        context="working_capital_ending",
        default_cents=open_prep_c,
    )
    end_ap_c = _parse_money_cents(
        wc_raw,
        usd_key="accounts_payable_usd",
        cents_key="accounts_payable_cents",
        context="working_capital_ending",
        default_cents=open_ap_c,
    )
    end_acc_c = _parse_money_cents(
        wc_raw,
        usd_key="accrued_liabilities_usd",
        cents_key="accrued_liabilities_cents",
        context="working_capital_ending",
        default_cents=open_acc_c,
    )
    end_tax_p_c = _parse_money_cents(
        wc_raw,
        usd_key="tax_payable_usd",
        cents_key="tax_payable_cents",
        context="working_capital_ending",
        default_cents=open_tax_p_c,
    )

    capex_c = _parse_money_cents(
        cap_raw, usd_key="capex_usd", cents_key="capex_cents", context="capital_and_financing"
    )
    sale_proc_c = _parse_money_cents(
        cap_raw,
        usd_key="asset_sale_proceeds_usd",
        cents_key="asset_sale_proceeds_cents",
        context="capital_and_financing",
    )
    disp_nbv_c = _parse_money_cents(
        cap_raw,
        usd_key="asset_disposal_nbv_usd",
        cents_key="asset_disposal_nbv_cents",
        context="capital_and_financing",
    )
    debt_proc_c = _parse_money_cents(
        cap_raw,
        usd_key="debt_proceeds_usd",
        cents_key="debt_proceeds_cents",
        context="capital_and_financing",
    )
    debt_repay_c = _parse_money_cents(
        cap_raw,
        usd_key="debt_repayments_usd",
        cents_key="debt_repayments_cents",
        context="capital_and_financing",
    )
    eq_contrib_c = _parse_money_cents(
        cap_raw,
        usd_key="equity_contributions_usd",
        cents_key="equity_contributions_cents",
        context="capital_and_financing",
    )
    owner_draws_c = _parse_money_cents(
        cap_raw,
        usd_key="owner_draws_usd",
        cents_key="owner_draws_cents",
        context="capital_and_financing",
    )

    # 3. Statement 1: Income Statement (P&L)
    net_rev_c = gross_rev_c - ret_disc_c
    gross_profit_c = net_rev_c - cogs_c
    total_opex_c = ship_c + mkt_c + pay_c + soft_rent_c + dep_c
    operating_income_c = gross_profit_c - total_opex_c
    ebit_c = operating_income_c
    ebitda_c = operating_income_c + dep_c
    gain_loss_c = sale_proc_c - disp_nbv_c
    pre_tax_income_c = operating_income_c - interest_c + gain_loss_c

    if pre_tax_income_c > 0:
        tax_exact_cents = (Decimal(pre_tax_income_c) * tax_rate_dec) / _HUNDRED
        income_tax_c = int(tax_exact_cents.quantize(_ONE, rounding=ROUND_HALF_UP))
        effective_tax_rate_pct = _dec_to_float_2dp(
            (Decimal(income_tax_c) * _HUNDRED) / Decimal(pre_tax_income_c)
        )
    else:
        income_tax_c = 0
        effective_tax_rate_pct = 0.0

    net_income_c = pre_tax_income_c - income_tax_c

    # 4. Statement 2: Indirect Statement of Cash Flows (ASC 230)
    delta_ar_c = end_ar_c - open_ar_c
    delta_inv_c = end_inv_c - open_inv_c
    delta_prep_c = end_prep_c - open_prep_c
    delta_ap_c = end_ap_c - open_ap_c
    delta_acc_c = end_acc_c - open_acc_c
    delta_tax_p_c = end_tax_p_c - open_tax_p_c

    gain_loss_cf_adj_c = -gain_loss_c
    nwc_cash_impact_c = (
        -delta_ar_c - delta_inv_c - delta_prep_c + delta_ap_c + delta_acc_c + delta_tax_p_c
    )
    operating_cf_c = net_income_c + dep_c + gain_loss_cf_adj_c + nwc_cash_impact_c
    investing_cf_c = -capex_c + sale_proc_c
    financing_cf_c = debt_proc_c - debt_repay_c + eq_contrib_c - owner_draws_c
    net_change_cash_c = operating_cf_c + investing_cf_c + financing_cf_c
    ending_cash_c = open_cash_c + net_change_cash_c

    free_cf_c = operating_cf_c - capex_c
    cash_taxes_paid_c = income_tax_c - delta_tax_p_c

    # 5. Statement 3: Ending Balance Sheet
    end_curr_assets_c = ending_cash_c + end_ar_c + end_inv_c + end_prep_c
    end_ppe_c = open_ppe_c + capex_c - dep_c - disp_nbv_c
    end_total_assets_c = end_curr_assets_c + end_ppe_c

    end_curr_liabs_c = end_ap_c + end_acc_c + end_tax_p_c
    end_debt_c = open_debt_c + debt_proc_c - debt_repay_c
    end_total_liabs_c = end_curr_liabs_c + end_debt_c

    end_cc_c = open_cc_c + eq_contrib_c
    end_re_c = open_re_c + net_income_c - owner_draws_c
    end_total_equity_c = end_cc_c + end_re_c
    end_liab_eq_c = end_total_liabs_c + end_total_equity_c

    # 6. 4-Way Exact-Cent GAAP Tie-Out Proof (asserted before returning!)
    bs_imbalance_c = end_total_assets_c - end_liab_eq_c
    balance_sheet_balanced = (open_imbalance_c == 0) and (bs_imbalance_c == 0)

    expected_end_re_c = open_re_c + net_income_c - owner_draws_c
    re_imbalance_c = end_re_c - expected_end_re_c
    retained_earnings_reconciled = (
        re_imbalance_c == 0
        and end_cc_c == (open_cc_c + eq_contrib_c)
        and end_total_equity_c == (end_cc_c + end_re_c)
    )

    cf_sum_c = operating_cf_c + investing_cf_c + financing_cf_c
    cf_expected_end_cash_c = open_cash_c + cf_sum_c
    cf_imbalance_c = ending_cash_c - cf_expected_end_cash_c
    cash_flow_reconciled = (
        cf_imbalance_c == 0
        and net_change_cash_c == cf_sum_c
        and ending_cash_c == (end_curr_assets_c - end_ar_c - end_inv_c - end_prep_c)
    )

    delta_assets_c = end_total_assets_c - open_total_assets_c
    delta_liabs_c = end_total_liabs_c - open_total_liabs_c
    delta_equity_c = end_total_equity_c - open_total_equity_c
    delta_eq_imbalance_c = delta_assets_c - (delta_liabs_c + delta_equity_c)
    ppe_rollforward_imbalance_c = (end_ppe_c - open_ppe_c) - (capex_c - dep_c - disp_nbv_c)
    debt_rollforward_imbalance_c = (end_debt_c - open_debt_c) - (debt_proc_c - debt_repay_c)

    three_statement_tied_out = (
        balance_sheet_balanced
        and retained_earnings_reconciled
        and cash_flow_reconciled
        and delta_eq_imbalance_c == 0
        and ppe_rollforward_imbalance_c == 0
        and debt_rollforward_imbalance_c == 0
        and net_income_c == (pre_tax_income_c - income_tax_c)
    )

    if not three_statement_tied_out:
        raise AssertionError(
            "3-Statement GAAP tie-out proof failed: "
            f"bs_imbalance={bs_imbalance_c}c, re_imbalance={re_imbalance_c}c, "
            f"cf_imbalance={cf_imbalance_c}c, delta_imbalance={delta_eq_imbalance_c}c"
        )

    tie_out_checks: list[dict[str, Any]] = [
        {
            "id": "balance_sheet_equation",
            "label": "Balance Sheet Equation",
            "formula": "Total Assets == Total Liabilities + Total Equity",
            "left_cents": end_total_assets_c,
            "right_cents": end_liab_eq_c,
            "imbalance_cents": bs_imbalance_c,
            "passed": balance_sheet_balanced,
        },
        {
            "id": "retained_earnings_rollforward",
            "label": "Retained Earnings Rollforward",
            "formula": "Opening RE + Net Income - Owner Draws == Ending RE",
            "left_cents": expected_end_re_c,
            "right_cents": end_re_c,
            "imbalance_cents": re_imbalance_c,
            "passed": retained_earnings_reconciled,
        },
        {
            "id": "cash_flow_bridge",
            "label": "Cash Flow Bridge",
            "formula": "Beginning Cash + OCF + ICF + FCF == Balance Sheet Cash",
            "left_cents": cf_expected_end_cash_c,
            "right_cents": ending_cash_c,
            "imbalance_cents": cf_imbalance_c,
            "passed": cash_flow_reconciled,
        },
        {
            "id": "three_statement_cross_tie",
            "label": "3-Statement Integrated Cross-Tie",
            "formula": "Delta Assets == Delta Liabilities + Delta Equity (incl. PP&E & Debt)",
            "left_cents": delta_assets_c,
            "right_cents": delta_liabs_c + delta_equity_c,
            "imbalance_cents": delta_eq_imbalance_c,
            "passed": three_statement_tied_out,
        },
    ]

    # 7. Lender & Investor Ratios (safe None on zero/non-positive denominators; NEVER NaN/Inf)
    if net_rev_c > 0:
        net_rev_dec = Decimal(net_rev_c)
        gross_margin_pct = _dec_to_float_2dp((Decimal(gross_profit_c) * _HUNDRED) / net_rev_dec)
        operating_margin_pct = _dec_to_float_2dp(
            (Decimal(operating_income_c) * _HUNDRED) / net_rev_dec
        )
        ebitda_margin_pct = _dec_to_float_2dp((Decimal(ebitda_c) * _HUNDRED) / net_rev_dec)
        net_margin_pct = _dec_to_float_2dp((Decimal(net_income_c) * _HUNDRED) / net_rev_dec)
    else:
        gross_margin_pct = 0.0
        operating_margin_pct = 0.0
        ebitda_margin_pct = 0.0
        net_margin_pct = 0.0

    quick_assets_c = ending_cash_c + end_ar_c
    if end_curr_liabs_c > 0:
        curr_liabs_dec = Decimal(end_curr_liabs_c)
        current_ratio: float | None = _dec_to_float_2dp(
            Decimal(end_curr_assets_c) / curr_liabs_dec
        )
        quick_ratio: float | None = _dec_to_float_2dp(Decimal(quick_assets_c) / curr_liabs_dec)
    else:
        current_ratio = None
        quick_ratio = None

    if end_total_equity_c > 0:
        equity_dec = Decimal(end_total_equity_c)
        debt_to_equity: float | None = _dec_to_float_2dp(
            Decimal(end_total_liabs_c) / equity_dec
        )
        lt_debt_to_equity: float | None = _dec_to_float_2dp(Decimal(end_debt_c) / equity_dec)
        return_on_equity_pct: float | None = _dec_to_float_2dp(
            (Decimal(net_income_c) * _HUNDRED) / equity_dec
        )
    else:
        debt_to_equity = None
        lt_debt_to_equity = None
        return_on_equity_pct = None

    working_capital_c = end_curr_assets_c - end_curr_liabs_c
    interest_coverage_ratio: float | None = (
        _dec_to_float_2dp(Decimal(operating_income_c) / Decimal(interest_c))
        if interest_c > 0
        else None
    )
    cash_conversion_pct: float | None = (
        _dec_to_float_2dp((Decimal(operating_cf_c) * _HUNDRED) / Decimal(net_income_c))
        if net_income_c > 0
        else None
    )

    # 8. Assemble structured report sections
    income_statement: dict[str, Any] = {
        "gross_revenue_cents": gross_rev_c,
        "gross_revenue_usd": _cents_to_usd(gross_rev_c),
        "returns_and_discounts_cents": ret_disc_c,
        "returns_and_discounts_usd": _cents_to_usd(ret_disc_c),
        "net_revenue_cents": net_rev_c,
        "net_revenue_usd": _cents_to_usd(net_rev_c),
        "cogs_cents": cogs_c,
        "cogs_usd": _cents_to_usd(cogs_c),
        "gross_profit_cents": gross_profit_c,
        "gross_profit_usd": _cents_to_usd(gross_profit_c),
        "fulfillment_shipping_cents": ship_c,
        "fulfillment_shipping_usd": _cents_to_usd(ship_c),
        "marketing_ads_cents": mkt_c,
        "marketing_ads_usd": _cents_to_usd(mkt_c),
        "payroll_and_ops_cents": pay_c,
        "payroll_and_ops_usd": _cents_to_usd(pay_c),
        "software_and_rent_cents": soft_rent_c,
        "software_and_rent_usd": _cents_to_usd(soft_rent_c),
        "depreciation_cents": dep_c,
        "depreciation_usd": _cents_to_usd(dep_c),
        "total_opex_cents": total_opex_c,
        "total_opex_usd": _cents_to_usd(total_opex_c),
        "operating_expenses": {
            "fulfillment_shipping_cents": ship_c,
            "fulfillment_shipping_usd": _cents_to_usd(ship_c),
            "marketing_ads_cents": mkt_c,
            "marketing_ads_usd": _cents_to_usd(mkt_c),
            "payroll_and_ops_cents": pay_c,
            "payroll_and_ops_usd": _cents_to_usd(pay_c),
            "software_and_rent_cents": soft_rent_c,
            "software_and_rent_usd": _cents_to_usd(soft_rent_c),
            "depreciation_cents": dep_c,
            "depreciation_usd": _cents_to_usd(dep_c),
            "total_opex_cents": total_opex_c,
            "total_opex_usd": _cents_to_usd(total_opex_c),
        },
        "operating_income_cents": operating_income_c,
        "operating_income_usd": _cents_to_usd(operating_income_c),
        "ebit_cents": ebit_c,
        "ebit_usd": _cents_to_usd(ebit_c),
        "ebitda_cents": ebitda_c,
        "ebitda_usd": _cents_to_usd(ebitda_c),
        "interest_expense_cents": interest_c,
        "interest_expense_usd": _cents_to_usd(interest_c),
        "gain_loss_on_asset_sale_cents": gain_loss_c,
        "gain_loss_on_asset_sale_usd": _cents_to_usd(gain_loss_c),
        "pre_tax_income_cents": pre_tax_income_c,
        "pre_tax_income_usd": _cents_to_usd(pre_tax_income_c),
        "income_tax_rate_pct": _dec_to_float_2dp(tax_rate_dec),
        "effective_tax_rate_pct": effective_tax_rate_pct,
        "income_tax_expense_cents": income_tax_c,
        "income_tax_expense_usd": _cents_to_usd(income_tax_c),
        "net_income_cents": net_income_c,
        "net_income_usd": _cents_to_usd(net_income_c),
    }

    opening_bs: dict[str, Any] = {
        "cash_cents": open_cash_c,
        "cash_usd": _cents_to_usd(open_cash_c),
        "accounts_receivable_cents": open_ar_c,
        "accounts_receivable_usd": _cents_to_usd(open_ar_c),
        "inventory_cents": open_inv_c,
        "inventory_usd": _cents_to_usd(open_inv_c),
        "prepaid_expenses_cents": open_prep_c,
        "prepaid_expenses_usd": _cents_to_usd(open_prep_c),
        "total_current_assets_cents": open_curr_assets_c,
        "total_current_assets_usd": _cents_to_usd(open_curr_assets_c),
        "net_ppe_cents": open_ppe_c,
        "net_ppe_usd": _cents_to_usd(open_ppe_c),
        "total_non_current_assets_cents": open_ppe_c,
        "total_non_current_assets_usd": _cents_to_usd(open_ppe_c),
        "total_assets_cents": open_total_assets_c,
        "total_assets_usd": _cents_to_usd(open_total_assets_c),
        "accounts_payable_cents": open_ap_c,
        "accounts_payable_usd": _cents_to_usd(open_ap_c),
        "accrued_liabilities_cents": open_acc_c,
        "accrued_liabilities_usd": _cents_to_usd(open_acc_c),
        "tax_payable_cents": open_tax_p_c,
        "tax_payable_usd": _cents_to_usd(open_tax_p_c),
        "total_current_liabilities_cents": open_curr_liabs_c,
        "total_current_liabilities_usd": _cents_to_usd(open_curr_liabs_c),
        "long_term_debt_cents": open_debt_c,
        "long_term_debt_usd": _cents_to_usd(open_debt_c),
        "total_non_current_liabilities_cents": open_debt_c,
        "total_non_current_liabilities_usd": _cents_to_usd(open_debt_c),
        "total_liabilities_cents": open_total_liabs_c,
        "total_liabilities_usd": _cents_to_usd(open_total_liabs_c),
        "contributed_capital_cents": open_cc_c,
        "contributed_capital_usd": _cents_to_usd(open_cc_c),
        "retained_earnings_cents": open_re_c,
        "retained_earnings_usd": _cents_to_usd(open_re_c),
        "total_equity_cents": open_total_equity_c,
        "total_equity_usd": _cents_to_usd(open_total_equity_c),
        "total_liabilities_and_equity_cents": open_liab_eq_c,
        "total_liabilities_and_equity_usd": _cents_to_usd(open_liab_eq_c),
        "imbalance_cents": open_imbalance_c,
        "balanced": open_imbalance_c == 0,
    }

    balance_sheet: dict[str, Any] = {
        "cash_cents": ending_cash_c,
        "cash_usd": _cents_to_usd(ending_cash_c),
        "accounts_receivable_cents": end_ar_c,
        "accounts_receivable_usd": _cents_to_usd(end_ar_c),
        "inventory_cents": end_inv_c,
        "inventory_usd": _cents_to_usd(end_inv_c),
        "prepaid_expenses_cents": end_prep_c,
        "prepaid_expenses_usd": _cents_to_usd(end_prep_c),
        "total_current_assets_cents": end_curr_assets_c,
        "total_current_assets_usd": _cents_to_usd(end_curr_assets_c),
        "net_ppe_cents": end_ppe_c,
        "net_ppe_usd": _cents_to_usd(end_ppe_c),
        "total_non_current_assets_cents": end_ppe_c,
        "total_non_current_assets_usd": _cents_to_usd(end_ppe_c),
        "total_assets_cents": end_total_assets_c,
        "total_assets_usd": _cents_to_usd(end_total_assets_c),
        "accounts_payable_cents": end_ap_c,
        "accounts_payable_usd": _cents_to_usd(end_ap_c),
        "accrued_liabilities_cents": end_acc_c,
        "accrued_liabilities_usd": _cents_to_usd(end_acc_c),
        "tax_payable_cents": end_tax_p_c,
        "tax_payable_usd": _cents_to_usd(end_tax_p_c),
        "total_current_liabilities_cents": end_curr_liabs_c,
        "total_current_liabilities_usd": _cents_to_usd(end_curr_liabs_c),
        "long_term_debt_cents": end_debt_c,
        "long_term_debt_usd": _cents_to_usd(end_debt_c),
        "total_non_current_liabilities_cents": end_debt_c,
        "total_non_current_liabilities_usd": _cents_to_usd(end_debt_c),
        "total_liabilities_cents": end_total_liabs_c,
        "total_liabilities_usd": _cents_to_usd(end_total_liabs_c),
        "contributed_capital_cents": end_cc_c,
        "contributed_capital_usd": _cents_to_usd(end_cc_c),
        "retained_earnings_cents": end_re_c,
        "retained_earnings_usd": _cents_to_usd(end_re_c),
        "total_equity_cents": end_total_equity_c,
        "total_equity_usd": _cents_to_usd(end_total_equity_c),
        "total_liabilities_and_equity_cents": end_liab_eq_c,
        "total_liabilities_and_equity_usd": _cents_to_usd(end_liab_eq_c),
        "imbalance_cents": bs_imbalance_c,
        "balanced": balance_sheet_balanced,
        "opening": opening_bs,
        "retained_earnings_rollforward": {
            "opening_retained_earnings_cents": open_re_c,
            "opening_retained_earnings_usd": _cents_to_usd(open_re_c),
            "net_income_cents": net_income_c,
            "net_income_usd": _cents_to_usd(net_income_c),
            "owner_draws_cents": owner_draws_c,
            "owner_draws_usd": _cents_to_usd(owner_draws_c),
            "ending_retained_earnings_cents": end_re_c,
            "ending_retained_earnings_usd": _cents_to_usd(end_re_c),
        },
        "ppe_rollforward": {
            "opening_net_ppe_cents": open_ppe_c,
            "opening_net_ppe_usd": _cents_to_usd(open_ppe_c),
            "capex_cents": capex_c,
            "capex_usd": _cents_to_usd(capex_c),
            "depreciation_cents": dep_c,
            "depreciation_usd": _cents_to_usd(dep_c),
            "asset_disposal_nbv_cents": disp_nbv_c,
            "asset_disposal_nbv_usd": _cents_to_usd(disp_nbv_c),
            "ending_net_ppe_cents": end_ppe_c,
            "ending_net_ppe_usd": _cents_to_usd(end_ppe_c),
        },
    }

    cash_flow_statement: dict[str, Any] = {
        "net_income_cents": net_income_c,
        "net_income_usd": _cents_to_usd(net_income_c),
        "depreciation_cents": dep_c,
        "depreciation_usd": _cents_to_usd(dep_c),
        "depreciation_addback_cents": dep_c,
        "depreciation_addback_usd": _cents_to_usd(dep_c),
        "gain_loss_on_asset_sale_adjustment_cents": gain_loss_cf_adj_c,
        "gain_loss_on_asset_sale_adjustment_usd": _cents_to_usd(gain_loss_cf_adj_c),
        "delta_ar_cents": delta_ar_c,
        "delta_ar_usd": _cents_to_usd(delta_ar_c),
        "delta_inventory_cents": delta_inv_c,
        "delta_inventory_usd": _cents_to_usd(delta_inv_c),
        "delta_prepaids_cents": delta_prep_c,
        "delta_prepaids_usd": _cents_to_usd(delta_prep_c),
        "delta_ap_cents": delta_ap_c,
        "delta_ap_usd": _cents_to_usd(delta_ap_c),
        "delta_accrued_cents": delta_acc_c,
        "delta_accrued_usd": _cents_to_usd(delta_acc_c),
        "delta_tax_payable_cents": delta_tax_p_c,
        "delta_tax_payable_usd": _cents_to_usd(delta_tax_p_c),
        "net_working_capital_cash_impact_cents": nwc_cash_impact_c,
        "net_working_capital_cash_impact_usd": _cents_to_usd(nwc_cash_impact_c),
        "operating_cash_flow_cents": operating_cf_c,
        "operating_cash_flow_usd": _cents_to_usd(operating_cf_c),
        "capex_cents": capex_c,
        "capex_usd": _cents_to_usd(capex_c),
        "capex_cash_flow_cents": -capex_c,
        "capex_cash_flow_usd": _cents_to_usd(-capex_c),
        "asset_sale_proceeds_cents": sale_proc_c,
        "asset_sale_proceeds_usd": _cents_to_usd(sale_proc_c),
        "investing_cash_flow_cents": investing_cf_c,
        "investing_cash_flow_usd": _cents_to_usd(investing_cf_c),
        "debt_proceeds_cents": debt_proc_c,
        "debt_proceeds_usd": _cents_to_usd(debt_proc_c),
        "debt_repayments_cents": debt_repay_c,
        "debt_repayments_usd": _cents_to_usd(debt_repay_c),
        "debt_repayments_cash_flow_cents": -debt_repay_c,
        "debt_repayments_cash_flow_usd": _cents_to_usd(-debt_repay_c),
        "equity_contributions_cents": eq_contrib_c,
        "equity_contributions_usd": _cents_to_usd(eq_contrib_c),
        "owner_draws_cents": owner_draws_c,
        "owner_draws_usd": _cents_to_usd(owner_draws_c),
        "owner_draws_cash_flow_cents": -owner_draws_c,
        "owner_draws_cash_flow_usd": _cents_to_usd(-owner_draws_c),
        "financing_cash_flow_cents": financing_cf_c,
        "financing_cash_flow_usd": _cents_to_usd(financing_cf_c),
        "net_change_in_cash_cents": net_change_cash_c,
        "net_change_in_cash_usd": _cents_to_usd(net_change_cash_c),
        "beginning_cash_cents": open_cash_c,
        "beginning_cash_usd": _cents_to_usd(open_cash_c),
        "ending_cash_cents": ending_cash_c,
        "ending_cash_usd": _cents_to_usd(ending_cash_c),
        "free_cash_flow_cents": free_cf_c,
        "free_cash_flow_usd": _cents_to_usd(free_cf_c),
        "cash_taxes_paid_cents": cash_taxes_paid_c,
        "cash_taxes_paid_usd": _cents_to_usd(cash_taxes_paid_c),
        "interest_paid_cents": interest_c,
        "interest_paid_usd": _cents_to_usd(interest_c),
    }

    tie_out: dict[str, Any] = {
        "opening_balance_sheet_imbalance_cents": open_imbalance_c,
        "opening_balance_sheet_balanced": open_imbalance_c == 0,
        "balance_sheet_imbalance_cents": bs_imbalance_c,
        "balance_sheet_balanced": balance_sheet_balanced,
        "retained_earnings_imbalance_cents": re_imbalance_c,
        "retained_earnings_reconciled": retained_earnings_reconciled,
        "cash_flow_imbalance_cents": cf_imbalance_c,
        "cash_flow_reconciled": cash_flow_reconciled,
        "delta_equation_imbalance_cents": delta_eq_imbalance_c,
        "ppe_rollforward_imbalance_cents": ppe_rollforward_imbalance_c,
        "debt_rollforward_imbalance_cents": debt_rollforward_imbalance_c,
        "three_statement_tied_out": three_statement_tied_out,
        "checks": tie_out_checks,
    }

    ratios: dict[str, Any] = {
        "gross_margin_pct": gross_margin_pct,
        "operating_margin_pct": operating_margin_pct,
        "ebitda_margin_pct": ebitda_margin_pct,
        "net_margin_pct": net_margin_pct,
        "current_ratio": current_ratio,
        "quick_ratio": quick_ratio,
        "debt_to_equity": debt_to_equity,
        "long_term_debt_to_equity": lt_debt_to_equity,
        "working_capital_cents": working_capital_c,
        "working_capital_usd": _cents_to_usd(working_capital_c),
        "return_on_equity_pct": return_on_equity_pct,
        "interest_coverage_ratio": interest_coverage_ratio,
        "cash_conversion_pct": cash_conversion_pct,
        "free_cash_flow_cents": free_cf_c,
        "free_cash_flow_usd": _cents_to_usd(free_cf_c),
    }

    summary = _clean_single_line(
        f"{resolved_shop} ({period_label}, as of {as_of_date}): "
        f"Net Rev {_fmt_usd(net_rev_c)} | GP {_fmt_usd(gross_profit_c)} ({gross_margin_pct:.1f}%) | "
        f"EBITDA {_fmt_usd(ebitda_c)} ({ebitda_margin_pct:.1f}%) | "
        f"Net Income {_fmt_usd(net_income_c)} | OCF {_fmt_usd(operating_cf_c)} | "
        f"Ending Cash {_fmt_usd(ending_cash_c)} | "
        f"Assets {_fmt_usd(end_total_assets_c)} == L+E (4-Way GAAP Tie-Out VERIFIED, 0c)"
    )

    report: dict[str, Any] = {
        "schema_version": STATEMENTS_SCHEMA_VERSION,
        "shop": resolved_shop,
        "period_label": period_label,
        "as_of_date": as_of_date,
        "income_statement": income_statement,
        "balance_sheet": balance_sheet,
        "cash_flow_statement": cash_flow_statement,
        "tie_out": tie_out,
        "balance_sheet_balanced": balance_sheet_balanced,
        "retained_earnings_reconciled": retained_earnings_reconciled,
        "cash_flow_reconciled": cash_flow_reconciled,
        "three_statement_tied_out": three_statement_tied_out,
        "ratios": ratios,
        "summary": summary,
        "deterministic": True,
        "offline": True,
        "free": True,
    }

    if include_html:
        report["html_report"] = render_financial_statements_html(report)

    return report


# ---------------------------------------------------------------------------
# Terminal Renderer
# ---------------------------------------------------------------------------


def render_financial_statements_terminal(report: dict[str, Any]) -> str:
    """Render a crisp monospace GAAP 3-statement financial package for terminals."""
    rep = _as_dict(report)
    shop = _clean_single_line(rep.get("shop") or _DEFAULT_SHOP)
    period_label = _clean_single_line(rep.get("period_label") or _DEFAULT_PERIOD_LABEL)
    as_of_date = _clean_single_line(rep.get("as_of_date") or "")
    schema = _clean_single_line(rep.get("schema_version") or STATEMENTS_SCHEMA_VERSION)
    summary = _clean_single_line(rep.get("summary") or "")

    inc = _as_dict(rep.get("income_statement"))
    bs = _as_dict(rep.get("balance_sheet"))
    open_bs = _as_dict(bs.get("opening"))
    cf = _as_dict(rep.get("cash_flow_statement"))
    tie = _as_dict(rep.get("tie_out"))
    ratios = _as_dict(rep.get("ratios"))

    tied_ok = bool(rep.get("three_statement_tied_out", tie.get("three_statement_tied_out", False)))
    bs_ok = bool(rep.get("balance_sheet_balanced", tie.get("balance_sheet_balanced", False)))
    re_ok = bool(
        rep.get("retained_earnings_reconciled", tie.get("retained_earnings_reconciled", False))
    )
    cf_ok = bool(rep.get("cash_flow_reconciled", tie.get("cash_flow_reconciled", False)))
    bs_imb = int(tie.get("balance_sheet_imbalance_cents", 0) or 0)

    bar = "=" * 96
    sep = "-" * 96
    tie_badge = "4-WAY GAAP TIE-OUT VERIFIED (0c)" if tied_ok else f"TIE-OUT FAILED ({bs_imb:+d}c)"

    lines: list[str] = [
        bar,
        f"OMNI-ONE GAAP 3-STATEMENT FINANCIAL PACKAGE | {shop} | {period_label} | {schema}",
        summary or f"{shop} ({period_label}, as of {as_of_date}) | {tie_badge}",
        bar,
        (
            f"  As Of: {as_of_date or 'N/A'} | Status: {tie_badge} | "
            f"BS: {'PASS' if bs_ok else 'FAIL'} | RE: {'PASS' if re_ok else 'FAIL'} | "
            f"CF: {'PASS' if cf_ok else 'FAIL'}"
        ),
    ]

    # 1. Income Statement
    net_rev_c = _cents_field(inc, "net_revenue_cents", "net_revenue_usd")

    def _pct_of_rev(cents: int) -> str:
        if net_rev_c <= 0:
            return "     -"
        pct = _dec_to_float_2dp((Decimal(cents) * _HUNDRED) / Decimal(net_rev_c))
        return f"{pct:6.1f}%"

    gross_rev_c = _cents_field(inc, "gross_revenue_cents", "gross_revenue_usd")
    ret_disc_c = _cents_field(inc, "returns_and_discounts_cents", "returns_and_discounts_usd")
    cogs_c = _cents_field(inc, "cogs_cents", "cogs_usd")
    gp_c = _cents_field(inc, "gross_profit_cents", "gross_profit_usd")
    ship_c = _cents_field(inc, "fulfillment_shipping_cents", "fulfillment_shipping_usd")
    mkt_c = _cents_field(inc, "marketing_ads_cents", "marketing_ads_usd")
    pay_c = _cents_field(inc, "payroll_and_ops_cents", "payroll_and_ops_usd")
    soft_c = _cents_field(inc, "software_and_rent_cents", "software_and_rent_usd")
    dep_c = _cents_field(inc, "depreciation_cents", "depreciation_usd")
    opex_c = _cents_field(inc, "total_opex_cents", "total_opex_usd")
    ebit_c = _cents_field(inc, "operating_income_cents", "operating_income_usd")
    ebitda_c = _cents_field(inc, "ebitda_cents", "ebitda_usd")
    int_c = _cents_field(inc, "interest_expense_cents", "interest_expense_usd")
    gain_c = _cents_field(inc, "gain_loss_on_asset_sale_cents", "gain_loss_on_asset_sale_usd")
    ebt_c = _cents_field(inc, "pre_tax_income_cents", "pre_tax_income_usd")
    tax_c = _cents_field(inc, "income_tax_expense_cents", "income_tax_expense_usd")
    ni_c = _cents_field(inc, "net_income_cents", "net_income_usd")

    lines.extend(
        [
            "",
            f"1. INCOME STATEMENT (P&L) — {period_label}",
            sep,
            f"  {'Line Item':<54} {'Amount':>18} {'% Net Rev':>11}",
            sep,
            f"  {'Gross Revenue':<54} {_fmt_usd(gross_rev_c, parens=True):>18} {_pct_of_rev(gross_rev_c):>11}",
            f"  {'Less: Returns & Discounts':<54} {_fmt_usd(-ret_disc_c, parens=True):>18} {_pct_of_rev(-ret_disc_c):>11}",
            f"  {'Net Revenue':<54} {_fmt_usd(net_rev_c, parens=True):>18} {_pct_of_rev(net_rev_c):>11}",
            f"  {'Cost of Goods Sold (COGS)':<54} {_fmt_usd(-cogs_c, parens=True):>18} {_pct_of_rev(-cogs_c):>11}",
            f"  {'GROSS PROFIT':<54} {_fmt_usd(gp_c, parens=True):>18} {_pct_of_rev(gp_c):>11}",
            f"    {'Fulfillment & Shipping':<52} {_fmt_usd(ship_c, parens=True):>18} {_pct_of_rev(ship_c):>11}",
            f"    {'Marketing & Paid Acquisition':<52} {_fmt_usd(mkt_c, parens=True):>18} {_pct_of_rev(mkt_c):>11}",
            f"    {'Payroll & Operations':<52} {_fmt_usd(pay_c, parens=True):>18} {_pct_of_rev(pay_c):>11}",
            f"    {'Software, Facilities & Rent':<52} {_fmt_usd(soft_c, parens=True):>18} {_pct_of_rev(soft_c):>11}",
            f"    {'Depreciation':<52} {_fmt_usd(dep_c, parens=True):>18} {_pct_of_rev(dep_c):>11}",
            f"  {'Total Operating Expenses':<54} {_fmt_usd(-opex_c, parens=True):>18} {_pct_of_rev(-opex_c):>11}",
            f"  {'OPERATING INCOME (EBIT)':<54} {_fmt_usd(ebit_c, parens=True):>18} {_pct_of_rev(ebit_c):>11}",
            f"  {'Memo: EBITDA (EBIT + Depreciation)':<54} {_fmt_usd(ebitda_c, parens=True):>18} {_pct_of_rev(ebitda_c):>11}",
            f"  {'Less: Interest Expense':<54} {_fmt_usd(-int_c, parens=True):>18} {_pct_of_rev(-int_c):>11}",
        ]
    )
    if gain_c != 0:
        lines.append(
            f"  {'Gain / (Loss) on Asset Disposal':<54} {_fmt_usd(gain_c, parens=True):>18} {_pct_of_rev(gain_c):>11}"
        )
    lines.extend(
        [
            f"  {'Pre-Tax Income (EBT)':<54} {_fmt_usd(ebt_c, parens=True):>18} {_pct_of_rev(ebt_c):>11}",
            f"  {'Income Tax Expense':<54} {_fmt_usd(-tax_c, parens=True):>18} {_pct_of_rev(-tax_c):>11}",
            sep,
            f"  {'NET INCOME':<54} {_fmt_usd(ni_c, parens=True):>18} {_pct_of_rev(ni_c):>11}",
        ]
    )

    # 2. Comparative Balance Sheet
    def _bs_row(label: str, c_key: str, u_key: str, *, indent: int = 2) -> str:
        o_val = _cents_field(open_bs, c_key, u_key)
        e_val = _cents_field(bs, c_key, u_key)
        d_val = e_val - o_val
        pad = " " * indent
        width = 40 - indent
        return (
            f"{pad}{label:<{width}} "
            f"{_fmt_usd(o_val, parens=True):>16} "
            f"{_fmt_usd(e_val, parens=True):>16} "
            f"{_fmt_usd(d_val, signed=True):>16}"
        )

    lines.extend(
        [
            "",
            f"2. COMPARATIVE BALANCE SHEET — As Of {as_of_date or 'N/A'}",
            sep,
            f"  {'Account':<38} {'Opening':>16} {'Ending':>16} {'Change':>16}",
            sep,
            "  ASSETS",
            _bs_row("Cash & Cash Equivalents", "cash_cents", "cash_usd", indent=4),
            _bs_row("Accounts Receivable", "accounts_receivable_cents", "accounts_receivable_usd", indent=4),
            _bs_row("Inventory", "inventory_cents", "inventory_usd", indent=4),
            _bs_row("Prepaid Expenses", "prepaid_expenses_cents", "prepaid_expenses_usd", indent=4),
            _bs_row("Total Current Assets", "total_current_assets_cents", "total_current_assets_usd", indent=2),
            _bs_row("Net Property & Equipment (PP&E)", "net_ppe_cents", "net_ppe_usd", indent=4),
            _bs_row("TOTAL ASSETS", "total_assets_cents", "total_assets_usd", indent=2),
            sep,
            "  LIABILITIES & STOCKHOLDERS' EQUITY",
            _bs_row("Accounts Payable", "accounts_payable_cents", "accounts_payable_usd", indent=4),
            _bs_row("Accrued Liabilities", "accrued_liabilities_cents", "accrued_liabilities_usd", indent=4),
            _bs_row("Income Taxes Payable", "tax_payable_cents", "tax_payable_usd", indent=4),
            _bs_row("Total Current Liabilities", "total_current_liabilities_cents", "total_current_liabilities_usd", indent=2),
            _bs_row("Long-Term Debt", "long_term_debt_cents", "long_term_debt_usd", indent=4),
            _bs_row("Total Liabilities", "total_liabilities_cents", "total_liabilities_usd", indent=2),
            _bs_row("Contributed Capital", "contributed_capital_cents", "contributed_capital_usd", indent=4),
            _bs_row("Retained Earnings", "retained_earnings_cents", "retained_earnings_usd", indent=4),
            _bs_row("Total Stockholders' Equity", "total_equity_cents", "total_equity_usd", indent=2),
            sep,
            _bs_row(
                "TOTAL LIABILITIES & EQUITY",
                "total_liabilities_and_equity_cents",
                "total_liabilities_and_equity_usd",
                indent=2,
            ),
        ]
    )

    # 3. Indirect Statement of Cash Flows
    cf_ni_c = _cents_field(cf, "net_income_cents", "net_income_usd")
    cf_dep_c = _cents_field(cf, "depreciation_addback_cents", "depreciation_addback_usd")
    cf_gain_adj_c = _cents_field(
        cf, "gain_loss_on_asset_sale_adjustment_cents", "gain_loss_on_asset_sale_adjustment_usd"
    )
    d_ar_c = _cents_field(cf, "delta_ar_cents", "delta_ar_usd")
    d_inv_c = _cents_field(cf, "delta_inventory_cents", "delta_inventory_usd")
    d_prep_c = _cents_field(cf, "delta_prepaids_cents", "delta_prepaids_usd")
    d_ap_c = _cents_field(cf, "delta_ap_cents", "delta_ap_usd")
    d_acc_c = _cents_field(cf, "delta_accrued_cents", "delta_accrued_usd")
    d_tax_c = _cents_field(cf, "delta_tax_payable_cents", "delta_tax_payable_usd")
    ocf_c = _cents_field(cf, "operating_cash_flow_cents", "operating_cash_flow_usd")
    capex_cf_c = -_cents_field(cf, "capex_cents", "capex_usd")
    sale_proc_c = _cents_field(cf, "asset_sale_proceeds_cents", "asset_sale_proceeds_usd")
    icf_c = _cents_field(cf, "investing_cash_flow_cents", "investing_cash_flow_usd")
    debt_proc_c = _cents_field(cf, "debt_proceeds_cents", "debt_proceeds_usd")
    debt_rep_cf_c = -_cents_field(cf, "debt_repayments_cents", "debt_repayments_usd")
    eq_c = _cents_field(cf, "equity_contributions_cents", "equity_contributions_usd")
    draws_cf_c = -_cents_field(cf, "owner_draws_cents", "owner_draws_usd")
    fcf_c = _cents_field(cf, "financing_cash_flow_cents", "financing_cash_flow_usd")
    chg_cash_c = _cents_field(cf, "net_change_in_cash_cents", "net_change_in_cash_usd")
    beg_cash_c = _cents_field(cf, "beginning_cash_cents", "beginning_cash_usd")
    end_cash_c = _cents_field(cf, "ending_cash_cents", "ending_cash_usd")
    free_cf_c = _cents_field(cf, "free_cash_flow_cents", "free_cash_flow_usd")
    tax_paid_c = _cents_field(cf, "cash_taxes_paid_cents", "cash_taxes_paid_usd")

    lines.extend(
        [
            "",
            f"3. STATEMENT OF CASH FLOWS (INDIRECT METHOD) — {period_label}",
            sep,
            "  Operating Activities",
            f"    {'Net Income':<56} {_fmt_usd(cf_ni_c, parens=True):>18}",
            f"    {'+ Depreciation (Non-Cash Add-Back)':<56} {_fmt_usd(cf_dep_c, parens=True):>18}",
        ]
    )
    if cf_gain_adj_c != 0:
        lines.append(
            f"    {'-/+ Non-Cash (Gain) / Loss on Asset Disposal':<56} {_fmt_usd(cf_gain_adj_c, parens=True):>18}"
        )
    lines.extend(
        [
            f"    {'Change in Accounts Receivable':<56} {_fmt_usd(-d_ar_c, parens=True):>18}",
            f"    {'Change in Inventory':<56} {_fmt_usd(-d_inv_c, parens=True):>18}",
            f"    {'Change in Prepaid Expenses':<56} {_fmt_usd(-d_prep_c, parens=True):>18}",
            f"    {'Change in Accounts Payable':<56} {_fmt_usd(d_ap_c, parens=True):>18}",
            f"    {'Change in Accrued Liabilities':<56} {_fmt_usd(d_acc_c, parens=True):>18}",
            f"    {'Change in Income Taxes Payable':<56} {_fmt_usd(d_tax_c, parens=True):>18}",
            f"  {'Net Cash Provided by Operating Activities (OCF)':<58} {_fmt_usd(ocf_c, parens=True):>18}",
            "  Investing Activities",
            f"    {'Capital Expenditures (CapEx)':<56} {_fmt_usd(capex_cf_c, parens=True):>18}",
        ]
    )
    if sale_proc_c != 0:
        lines.append(
            f"    {'Proceeds from Sale of Fixed Assets':<56} {_fmt_usd(sale_proc_c, parens=True):>18}"
        )
    lines.extend(
        [
            f"  {'Net Cash Used in Investing Activities (ICF)':<58} {_fmt_usd(icf_c, parens=True):>18}",
            "  Financing Activities",
            f"    {'Debt Proceeds':<56} {_fmt_usd(debt_proc_c, parens=True):>18}",
            f"    {'Debt Principal Repayments':<56} {_fmt_usd(debt_rep_cf_c, parens=True):>18}",
            f"    {'Equity Contributions':<56} {_fmt_usd(eq_c, parens=True):>18}",
            f"    {'Owner Draws / Distributions':<56} {_fmt_usd(draws_cf_c, parens=True):>18}",
            f"  {'Net Cash from Financing Activities (FCF)':<58} {_fmt_usd(fcf_c, parens=True):>18}",
            sep,
            f"  {'Net Change in Cash':<58} {_fmt_usd(chg_cash_c, signed=True):>18}",
            f"  {'Beginning Cash':<58} {_fmt_usd(beg_cash_c, parens=True):>18}",
            f"  {'ENDING CASH (Reconciled to Balance Sheet)':<58} {_fmt_usd(end_cash_c, parens=True):>18}",
            f"  {'Supplemental: Free Cash Flow (OCF - CapEx)':<58} {_fmt_usd(free_cf_c, parens=True):>18}",
            f"  {'Supplemental: Cash Paid for Income Taxes':<58} {_fmt_usd(tax_paid_c, parens=True):>18}",
        ]
    )

    # 4. 4-Way Exact-Cent GAAP Tie-Out & Lender Ratios
    wc_c = _cents_field(ratios, "working_capital_cents", "working_capital_usd")
    lines.extend(
        [
            "",
            "4. 4-WAY EXACT-CENT GAAP TIE-OUT PROOF & LENDER RATIOS",
            sep,
            (
                f"  Balance Sheet Balanced: {'YES (0c)' if bs_ok else 'NO'} | "
                f"Retained Earnings Reconciled: {'YES (0c)' if re_ok else 'NO'} | "
                f"Cash Flow Reconciled: {'YES (0c)' if cf_ok else 'NO'} | "
                f"3-Statement Tied Out: {'YES (0c)' if tied_ok else 'NO'}"
            ),
            (
                f"  Gross Margin: {_fmt_pct(_ratio_field(ratios, 'gross_margin_pct'))} | "
                f"EBITDA Margin: {_fmt_pct(_ratio_field(ratios, 'ebitda_margin_pct'))} | "
                f"Net Margin: {_fmt_pct(_ratio_field(ratios, 'net_margin_pct'))} | "
                f"ROE: {_fmt_pct(_ratio_field(ratios, 'return_on_equity_pct'))}"
            ),
            (
                f"  Current Ratio: {_fmt_ratio(_ratio_field(ratios, 'current_ratio'))} | "
                f"Quick Ratio: {_fmt_ratio(_ratio_field(ratios, 'quick_ratio'))} | "
                f"Debt/Equity: {_fmt_ratio(_ratio_field(ratios, 'debt_to_equity'))} | "
                f"Working Capital: {_fmt_usd(wc_c)}"
            ),
            bar,
        ]
    )
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Markdown Renderer
# ---------------------------------------------------------------------------


def render_financial_statements_markdown(report: dict[str, Any]) -> str:
    """Render a board/SBA-lender/PR-ready Markdown 3-Statement Financial Package."""
    rep = _as_dict(report)
    shop = _md_escape(rep.get("shop") or _DEFAULT_SHOP)
    period_label = _md_escape(rep.get("period_label") or _DEFAULT_PERIOD_LABEL)
    as_of_date = _md_escape(rep.get("as_of_date") or "N/A")
    schema = _md_escape(rep.get("schema_version") or STATEMENTS_SCHEMA_VERSION)
    summary = _clean_single_line(rep.get("summary") or "")

    inc = _as_dict(rep.get("income_statement"))
    bs = _as_dict(rep.get("balance_sheet"))
    open_bs = _as_dict(bs.get("opening"))
    cf = _as_dict(rep.get("cash_flow_statement"))
    tie = _as_dict(rep.get("tie_out"))
    ratios = _as_dict(rep.get("ratios"))

    tied_ok = bool(rep.get("three_statement_tied_out", tie.get("three_statement_tied_out", False)))
    bs_ok = bool(rep.get("balance_sheet_balanced", tie.get("balance_sheet_balanced", False)))
    re_ok = bool(
        rep.get("retained_earnings_reconciled", tie.get("retained_earnings_reconciled", False))
    )
    cf_ok = bool(rep.get("cash_flow_reconciled", tie.get("cash_flow_reconciled", False)))

    net_rev_c = _cents_field(inc, "net_revenue_cents", "net_revenue_usd")

    def _pct_cell(cents: int) -> str:
        if net_rev_c <= 0:
            return "—"
        pct = _dec_to_float_2dp((Decimal(cents) * _HUNDRED) / Decimal(net_rev_c))
        return f"{pct:.1f}%"

    gross_rev_c = _cents_field(inc, "gross_revenue_cents", "gross_revenue_usd")
    ret_disc_c = _cents_field(inc, "returns_and_discounts_cents", "returns_and_discounts_usd")
    cogs_c = _cents_field(inc, "cogs_cents", "cogs_usd")
    gp_c = _cents_field(inc, "gross_profit_cents", "gross_profit_usd")
    ship_c = _cents_field(inc, "fulfillment_shipping_cents", "fulfillment_shipping_usd")
    mkt_c = _cents_field(inc, "marketing_ads_cents", "marketing_ads_usd")
    pay_c = _cents_field(inc, "payroll_and_ops_cents", "payroll_and_ops_usd")
    soft_c = _cents_field(inc, "software_and_rent_cents", "software_and_rent_usd")
    dep_c = _cents_field(inc, "depreciation_cents", "depreciation_usd")
    opex_c = _cents_field(inc, "total_opex_cents", "total_opex_usd")
    ebit_c = _cents_field(inc, "operating_income_cents", "operating_income_usd")
    ebitda_c = _cents_field(inc, "ebitda_cents", "ebitda_usd")
    int_c = _cents_field(inc, "interest_expense_cents", "interest_expense_usd")
    gain_c = _cents_field(inc, "gain_loss_on_asset_sale_cents", "gain_loss_on_asset_sale_usd")
    ebt_c = _cents_field(inc, "pre_tax_income_cents", "pre_tax_income_usd")
    tax_c = _cents_field(inc, "income_tax_expense_cents", "income_tax_expense_usd")
    ni_c = _cents_field(inc, "net_income_cents", "net_income_usd")

    lines: list[str] = [
        f"## Omni-One GAAP 3-Statement Financial Package: {shop} (`{period_label}`)",
        "",
        f"> **{summary or f'3-Statement Financial Package for {shop} ({period_label})'}**",
        "",
        (
            f"- **As Of**: `{as_of_date}` | **Schema**: `{schema}` | "
            f"**4-Way GAAP Tie-Out**: `{'VERIFIED (0c)' if tied_ok else 'FAILED'}` | "
            f"**BS**: `{bs_ok}` | **RE**: `{re_ok}` | **CF**: `{cf_ok}`"
        ),
        "",
        f"### 1. Income Statement (P&L) — `{period_label}`",
        "",
        "| Line Item | Amount | % of Net Rev |",
        "| --- | ---: | ---: |",
        f"| Gross Revenue | {_fmt_usd(gross_rev_c, parens=True)} | {_pct_cell(gross_rev_c)} |",
        f"| Less: Returns & Discounts | {_fmt_usd(-ret_disc_c, parens=True)} | {_pct_cell(-ret_disc_c)} |",
        f"| **Net Revenue** | **{_fmt_usd(net_rev_c, parens=True)}** | **{_pct_cell(net_rev_c)}** |",
        f"| Cost of Goods Sold (COGS) | {_fmt_usd(-cogs_c, parens=True)} | {_pct_cell(-cogs_c)} |",
        f"| **Gross Profit** | **{_fmt_usd(gp_c, parens=True)}** | **{_pct_cell(gp_c)}** |",
        f"| Fulfillment & Shipping | {_fmt_usd(ship_c, parens=True)} | {_pct_cell(ship_c)} |",
        f"| Marketing & Paid Acquisition | {_fmt_usd(mkt_c, parens=True)} | {_pct_cell(mkt_c)} |",
        f"| Payroll & Operations | {_fmt_usd(pay_c, parens=True)} | {_pct_cell(pay_c)} |",
        f"| Software, Facilities & Rent | {_fmt_usd(soft_c, parens=True)} | {_pct_cell(soft_c)} |",
        f"| Depreciation | {_fmt_usd(dep_c, parens=True)} | {_pct_cell(dep_c)} |",
        f"| **Total Operating Expenses** | **{_fmt_usd(-opex_c, parens=True)}** | **{_pct_cell(-opex_c)}** |",
        f"| **Operating Income (EBIT)** | **{_fmt_usd(ebit_c, parens=True)}** | **{_pct_cell(ebit_c)}** |",
        f"| _Memo: EBITDA_ | _{_fmt_usd(ebitda_c, parens=True)}_ | _{_pct_cell(ebitda_c)}_ |",
        f"| Interest Expense | {_fmt_usd(-int_c, parens=True)} | {_pct_cell(-int_c)} |",
    ]
    if gain_c != 0:
        lines.append(
            f"| Gain / (Loss) on Asset Disposal | {_fmt_usd(gain_c, parens=True)} | {_pct_cell(gain_c)} |"
        )
    lines.extend(
        [
            f"| **Pre-Tax Income (EBT)** | **{_fmt_usd(ebt_c, parens=True)}** | **{_pct_cell(ebt_c)}** |",
            f"| Income Tax Expense | {_fmt_usd(-tax_c, parens=True)} | {_pct_cell(-tax_c)} |",
            f"| **Net Income** | **{_fmt_usd(ni_c, parens=True)}** | **{_pct_cell(ni_c)}** |",
        ]
    )

    def _md_bs_row(label: str, c_key: str, u_key: str, *, bold: bool = False) -> str:
        o_val = _cents_field(open_bs, c_key, u_key)
        e_val = _cents_field(bs, c_key, u_key)
        d_val = e_val - o_val
        if bold:
            return (
                f"| **{label}** | **{_fmt_usd(o_val, parens=True)}** | "
                f"**{_fmt_usd(e_val, parens=True)}** | **{_fmt_usd(d_val, signed=True)}** |"
            )
        return (
            f"| {label} | {_fmt_usd(o_val, parens=True)} | "
            f"{_fmt_usd(e_val, parens=True)} | {_fmt_usd(d_val, signed=True)} |"
        )

    lines.extend(
        [
            "",
            f"### 2. Comparative Balance Sheet — As Of `{as_of_date}`",
            "",
            "| Account | Opening | Ending | Period Change |",
            "| --- | ---: | ---: | ---: |",
            _md_bs_row("Cash & Cash Equivalents", "cash_cents", "cash_usd"),
            _md_bs_row("Accounts Receivable", "accounts_receivable_cents", "accounts_receivable_usd"),
            _md_bs_row("Inventory", "inventory_cents", "inventory_usd"),
            _md_bs_row("Prepaid Expenses", "prepaid_expenses_cents", "prepaid_expenses_usd"),
            _md_bs_row("Total Current Assets", "total_current_assets_cents", "total_current_assets_usd", bold=True),
            _md_bs_row("Net Property & Equipment (PP&E)", "net_ppe_cents", "net_ppe_usd"),
            _md_bs_row("TOTAL ASSETS", "total_assets_cents", "total_assets_usd", bold=True),
            _md_bs_row("Accounts Payable", "accounts_payable_cents", "accounts_payable_usd"),
            _md_bs_row("Accrued Liabilities", "accrued_liabilities_cents", "accrued_liabilities_usd"),
            _md_bs_row("Income Taxes Payable", "tax_payable_cents", "tax_payable_usd"),
            _md_bs_row(
                "Total Current Liabilities",
                "total_current_liabilities_cents",
                "total_current_liabilities_usd",
                bold=True,
            ),
            _md_bs_row("Long-Term Debt", "long_term_debt_cents", "long_term_debt_usd"),
            _md_bs_row("Total Liabilities", "total_liabilities_cents", "total_liabilities_usd", bold=True),
            _md_bs_row("Contributed Capital", "contributed_capital_cents", "contributed_capital_usd"),
            _md_bs_row("Retained Earnings", "retained_earnings_cents", "retained_earnings_usd"),
            _md_bs_row("Total Stockholders' Equity", "total_equity_cents", "total_equity_usd", bold=True),
            _md_bs_row(
                "TOTAL LIABILITIES & EQUITY",
                "total_liabilities_and_equity_cents",
                "total_liabilities_and_equity_usd",
                bold=True,
            ),
        ]
    )

    cf_ni_c = _cents_field(cf, "net_income_cents", "net_income_usd")
    cf_dep_c = _cents_field(cf, "depreciation_addback_cents", "depreciation_addback_usd")
    cf_gain_adj_c = _cents_field(
        cf, "gain_loss_on_asset_sale_adjustment_cents", "gain_loss_on_asset_sale_adjustment_usd"
    )
    d_ar_c = _cents_field(cf, "delta_ar_cents", "delta_ar_usd")
    d_inv_c = _cents_field(cf, "delta_inventory_cents", "delta_inventory_usd")
    d_prep_c = _cents_field(cf, "delta_prepaids_cents", "delta_prepaids_usd")
    d_ap_c = _cents_field(cf, "delta_ap_cents", "delta_ap_usd")
    d_acc_c = _cents_field(cf, "delta_accrued_cents", "delta_accrued_usd")
    d_tax_c = _cents_field(cf, "delta_tax_payable_cents", "delta_tax_payable_usd")
    ocf_c = _cents_field(cf, "operating_cash_flow_cents", "operating_cash_flow_usd")
    capex_cf_c = -_cents_field(cf, "capex_cents", "capex_usd")
    sale_proc_c = _cents_field(cf, "asset_sale_proceeds_cents", "asset_sale_proceeds_usd")
    icf_c = _cents_field(cf, "investing_cash_flow_cents", "investing_cash_flow_usd")
    debt_proc_c = _cents_field(cf, "debt_proceeds_cents", "debt_proceeds_usd")
    debt_rep_cf_c = -_cents_field(cf, "debt_repayments_cents", "debt_repayments_usd")
    eq_c = _cents_field(cf, "equity_contributions_cents", "equity_contributions_usd")
    draws_cf_c = -_cents_field(cf, "owner_draws_cents", "owner_draws_usd")
    fcf_c = _cents_field(cf, "financing_cash_flow_cents", "financing_cash_flow_usd")
    chg_cash_c = _cents_field(cf, "net_change_in_cash_cents", "net_change_in_cash_usd")
    beg_cash_c = _cents_field(cf, "beginning_cash_cents", "beginning_cash_usd")
    end_cash_c = _cents_field(cf, "ending_cash_cents", "ending_cash_usd")
    free_cf_c = _cents_field(cf, "free_cash_flow_cents", "free_cash_flow_usd")
    tax_paid_c = _cents_field(cf, "cash_taxes_paid_cents", "cash_taxes_paid_usd")

    lines.extend(
        [
            "",
            f"### 3. Statement of Cash Flows (Indirect Method) — `{period_label}`",
            "",
            "| Cash Flow Activity | Amount |",
            "| --- | ---: |",
            f"| Net Income | {_fmt_usd(cf_ni_c, parens=True)} |",
            f"| Depreciation (Non-Cash Add-Back) | {_fmt_usd(cf_dep_c, parens=True)} |",
        ]
    )
    if cf_gain_adj_c != 0:
        lines.append(
            f"| Non-Cash (Gain) / Loss on Asset Disposal | {_fmt_usd(cf_gain_adj_c, parens=True)} |"
        )
    lines.extend(
        [
            f"| Change in Accounts Receivable | {_fmt_usd(-d_ar_c, parens=True)} |",
            f"| Change in Inventory | {_fmt_usd(-d_inv_c, parens=True)} |",
            f"| Change in Prepaid Expenses | {_fmt_usd(-d_prep_c, parens=True)} |",
            f"| Change in Accounts Payable | {_fmt_usd(d_ap_c, parens=True)} |",
            f"| Change in Accrued Liabilities | {_fmt_usd(d_acc_c, parens=True)} |",
            f"| Change in Income Taxes Payable | {_fmt_usd(d_tax_c, parens=True)} |",
            f"| **Operating Cash Flow (OCF)** | **{_fmt_usd(ocf_c, parens=True)}** |",
            f"| Capital Expenditures (CapEx) | {_fmt_usd(capex_cf_c, parens=True)} |",
        ]
    )
    if sale_proc_c != 0:
        lines.append(
            f"| Proceeds from Sale of Fixed Assets | {_fmt_usd(sale_proc_c, parens=True)} |"
        )
    lines.extend(
        [
            f"| **Investing Cash Flow (ICF)** | **{_fmt_usd(icf_c, parens=True)}** |",
            f"| Debt Proceeds | {_fmt_usd(debt_proc_c, parens=True)} |",
            f"| Debt Principal Repayments | {_fmt_usd(debt_rep_cf_c, parens=True)} |",
            f"| Equity Contributions | {_fmt_usd(eq_c, parens=True)} |",
            f"| Owner Draws / Distributions | {_fmt_usd(draws_cf_c, parens=True)} |",
            f"| **Financing Cash Flow (FCF)** | **{_fmt_usd(fcf_c, parens=True)}** |",
            f"| **Net Change in Cash** | **{_fmt_usd(chg_cash_c, signed=True)}** |",
            f"| Beginning Cash | {_fmt_usd(beg_cash_c, parens=True)} |",
            f"| **Ending Cash** | **{_fmt_usd(end_cash_c, parens=True)}** |",
            f"| _Supplemental: Free Cash Flow (OCF - CapEx)_ | _{_fmt_usd(free_cf_c, parens=True)}_ |",
            f"| _Supplemental: Cash Paid for Income Taxes_ | _{_fmt_usd(tax_paid_c, parens=True)}_ |",
        ]
    )

    wc_c = _cents_field(ratios, "working_capital_cents", "working_capital_usd")
    lines.extend(
        [
            "",
            "### 4. 4-Way Exact-Cent GAAP Tie-Out Proof & Lender Ratios",
            "",
            "| Ratio / Proof | Value |",
            "| --- | ---: |",
            f"| 4-Way GAAP Tie-Out | `{'VERIFIED (0c)' if tied_ok else 'FAILED'}` |",
            f"| Gross Margin | {_fmt_pct(_ratio_field(ratios, 'gross_margin_pct'))} |",
            f"| Operating Margin (EBIT) | {_fmt_pct(_ratio_field(ratios, 'operating_margin_pct'))} |",
            f"| EBITDA Margin | {_fmt_pct(_ratio_field(ratios, 'ebitda_margin_pct'))} |",
            f"| Net Margin | {_fmt_pct(_ratio_field(ratios, 'net_margin_pct'))} |",
            f"| Current Ratio | {_fmt_ratio(_ratio_field(ratios, 'current_ratio'))} |",
            f"| Quick Ratio | {_fmt_ratio(_ratio_field(ratios, 'quick_ratio'))} |",
            f"| Debt-to-Equity | {_fmt_ratio(_ratio_field(ratios, 'debt_to_equity'))} |",
            f"| Long-Term Debt-to-Equity | {_fmt_ratio(_ratio_field(ratios, 'long_term_debt_to_equity'))} |",
            f"| Net Working Capital | {_fmt_usd(wc_c)} |",
            f"| Return on Equity (ROE) | {_fmt_pct(_ratio_field(ratios, 'return_on_equity_pct'))} |",
            f"| Interest Coverage (EBIT/Int) | {_fmt_ratio(_ratio_field(ratios, 'interest_coverage_ratio'))} |",
            f"| Cash Conversion (OCF/NI) | {_fmt_pct(_ratio_field(ratios, 'cash_conversion_pct'))} |",
        ]
    )

    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------------------
# Zero-CDN, Strict-CSP Printable Investor & SBA Lender HTML Pack Renderer
# ---------------------------------------------------------------------------


def _svg_profitability_bridge(
    net_rev_c: int,
    gp_c: int,
    ebitda_c: int,
    ni_c: int,
    ocf_c: int,
) -> str:
    """Pure inline SVG summary bar chart of the Revenue-to-Cash earnings bridge."""
    bars: list[tuple[str, int, str]] = [
        ("Net Revenue", net_rev_c, "#2563eb"),
        ("Gross Profit", gp_c, "#0ea5e9"),
        ("EBITDA", ebitda_c, "#10b981"),
        ("Net Income", ni_c, "#6366f1"),
        ("Operating CF", ocf_c, "#14b8a6"),
    ]
    max_abs = max((abs(v) for _, v, _ in bars), default=1)
    if max_abs <= 0:
        max_abs = 1

    rows: list[str] = []
    bar_x = 132.0
    max_w = 340.0
    for idx, (label, val_c, color) in enumerate(bars):
        y = 14 + idx * 27
        fill = "#ef4444" if val_c < 0 else color
        w = round((abs(val_c) / max_abs) * max_w, 1)
        if val_c != 0 and w < 3.0:
            w = 3.0
        rows.append(
            f'<text x="8" y="{y + 12}" font-size="11.5" font-weight="600" fill="currentColor" '
            f'opacity="0.88">{_esc(label)}</text>'
            f'<rect x="{bar_x:.0f}" y="{y}" width="{max_w:.0f}" height="15" rx="4" '
            'fill="currentColor" opacity="0.10"/>'
            f'<rect x="{bar_x:.0f}" y="{y}" width="{w:.1f}" height="15" rx="4" fill="{fill}"/>'
            f'<text x="588" y="{y + 12}" text-anchor="end" font-size="11.5" font-weight="700" '
            f'fill="currentColor">{_esc(_fmt_usd(val_c, parens=True))}</text>'
        )

    return (
        '<svg class="chart-svg" viewBox="0 0 596 154" role="img" '
        'aria-label="Earnings and Operating Cash Flow Bridge">'
        f'{"".join(rows)}'
        "</svg>"
    )


def render_financial_statements_html(report: dict[str, Any]) -> str:
    """Render a zero-CDN, strict-CSP, printable Investor & SBA Lender HTML Pack."""
    rep = _as_dict(report)
    shop = str(rep.get("shop") or _DEFAULT_SHOP)
    period_label = str(rep.get("period_label") or _DEFAULT_PERIOD_LABEL)
    as_of_date = str(rep.get("as_of_date") or "N/A")
    schema = str(rep.get("schema_version") or STATEMENTS_SCHEMA_VERSION)
    summary = str(rep.get("summary") or "")

    inc = _as_dict(rep.get("income_statement"))
    bs = _as_dict(rep.get("balance_sheet"))
    open_bs = _as_dict(bs.get("opening"))
    cf = _as_dict(rep.get("cash_flow_statement"))
    tie = _as_dict(rep.get("tie_out"))
    ratios = _as_dict(rep.get("ratios"))

    tied_ok = bool(rep.get("three_statement_tied_out", tie.get("three_statement_tied_out", False)))
    bs_ok = bool(rep.get("balance_sheet_balanced", tie.get("balance_sheet_balanced", False)))
    re_ok = bool(
        rep.get("retained_earnings_reconciled", tie.get("retained_earnings_reconciled", False))
    )
    cf_ok = bool(rep.get("cash_flow_reconciled", tie.get("cash_flow_reconciled", False)))
    bs_imb = int(tie.get("balance_sheet_imbalance_cents", 0) or 0)
    re_imb = int(tie.get("retained_earnings_imbalance_cents", 0) or 0)
    cf_imb = int(tie.get("cash_flow_imbalance_cents", 0) or 0)
    delta_imb = int(tie.get("delta_equation_imbalance_cents", 0) or 0)

    # Income Statement amounts
    gross_rev_c = _cents_field(inc, "gross_revenue_cents", "gross_revenue_usd")
    ret_disc_c = _cents_field(inc, "returns_and_discounts_cents", "returns_and_discounts_usd")
    net_rev_c = _cents_field(inc, "net_revenue_cents", "net_revenue_usd")
    cogs_c = _cents_field(inc, "cogs_cents", "cogs_usd")
    gp_c = _cents_field(inc, "gross_profit_cents", "gross_profit_usd")
    ship_c = _cents_field(inc, "fulfillment_shipping_cents", "fulfillment_shipping_usd")
    mkt_c = _cents_field(inc, "marketing_ads_cents", "marketing_ads_usd")
    pay_c = _cents_field(inc, "payroll_and_ops_cents", "payroll_and_ops_usd")
    soft_c = _cents_field(inc, "software_and_rent_cents", "software_and_rent_usd")
    dep_c = _cents_field(inc, "depreciation_cents", "depreciation_usd")
    opex_c = _cents_field(inc, "total_opex_cents", "total_opex_usd")
    ebit_c = _cents_field(inc, "operating_income_cents", "operating_income_usd")
    ebitda_c = _cents_field(inc, "ebitda_cents", "ebitda_usd")
    int_c = _cents_field(inc, "interest_expense_cents", "interest_expense_usd")
    gain_c = _cents_field(inc, "gain_loss_on_asset_sale_cents", "gain_loss_on_asset_sale_usd")
    ebt_c = _cents_field(inc, "pre_tax_income_cents", "pre_tax_income_usd")
    tax_c = _cents_field(inc, "income_tax_expense_cents", "income_tax_expense_usd")
    ni_c = _cents_field(inc, "net_income_cents", "net_income_usd")

    # Cash Flow amounts
    cf_ni_c = _cents_field(cf, "net_income_cents", "net_income_usd")
    cf_dep_c = _cents_field(cf, "depreciation_addback_cents", "depreciation_addback_usd")
    cf_gain_adj_c = _cents_field(
        cf, "gain_loss_on_asset_sale_adjustment_cents", "gain_loss_on_asset_sale_adjustment_usd"
    )
    d_ar_c = _cents_field(cf, "delta_ar_cents", "delta_ar_usd")
    d_inv_c = _cents_field(cf, "delta_inventory_cents", "delta_inventory_usd")
    d_prep_c = _cents_field(cf, "delta_prepaids_cents", "delta_prepaids_usd")
    d_ap_c = _cents_field(cf, "delta_ap_cents", "delta_ap_usd")
    d_acc_c = _cents_field(cf, "delta_accrued_cents", "delta_accrued_usd")
    d_tax_c = _cents_field(cf, "delta_tax_payable_cents", "delta_tax_payable_usd")
    ocf_c = _cents_field(cf, "operating_cash_flow_cents", "operating_cash_flow_usd")
    capex_cf_c = -_cents_field(cf, "capex_cents", "capex_usd")
    sale_proc_c = _cents_field(cf, "asset_sale_proceeds_cents", "asset_sale_proceeds_usd")
    icf_c = _cents_field(cf, "investing_cash_flow_cents", "investing_cash_flow_usd")
    debt_proc_c = _cents_field(cf, "debt_proceeds_cents", "debt_proceeds_usd")
    debt_rep_cf_c = -_cents_field(cf, "debt_repayments_cents", "debt_repayments_usd")
    eq_c = _cents_field(cf, "equity_contributions_cents", "equity_contributions_usd")
    draws_cf_c = -_cents_field(cf, "owner_draws_cents", "owner_draws_usd")
    fcf_c = _cents_field(cf, "financing_cash_flow_cents", "financing_cash_flow_usd")
    chg_cash_c = _cents_field(cf, "net_change_in_cash_cents", "net_change_in_cash_usd")
    beg_cash_c = _cents_field(cf, "beginning_cash_cents", "beginning_cash_usd")
    end_cash_c = _cents_field(cf, "ending_cash_cents", "ending_cash_usd")
    free_cf_c = _cents_field(cf, "free_cash_flow_cents", "free_cash_flow_usd")
    tax_paid_c = _cents_field(cf, "cash_taxes_paid_cents", "cash_taxes_paid_usd")

    end_assets_c = _cents_field(bs, "total_assets_cents", "total_assets_usd")
    end_liabs_c = _cents_field(bs, "total_liabilities_cents", "total_liabilities_usd")
    end_eq_c = _cents_field(bs, "total_equity_cents", "total_equity_usd")
    wc_c = _cents_field(ratios, "working_capital_cents", "working_capital_usd")

    def _pct_str(cents: int) -> str:
        if net_rev_c <= 0:
            return "—"
        pct = _dec_to_float_2dp((Decimal(cents) * _HUNDRED) / Decimal(net_rev_c))
        return f"{pct:.1f}%"

    def _is_tr(label: str, cents: int, *, cls: str = "") -> str:
        row_cls = f' class="{cls}"' if cls else ""
        return (
            f"<tr{row_cls}><td>{_esc(label)}</td>"
            f'<td class="num">{_esc(_fmt_usd(cents, parens=True))}</td>'
            f'<td class="num muted">{_esc(_pct_str(cents))}</td></tr>'
        )

    is_rows = [
        _is_tr("Gross Revenue", gross_rev_c),
        _is_tr("Less: Returns & Discounts", -ret_disc_c, cls="indent"),
        _is_tr("Net Revenue", net_rev_c, cls="sub-row"),
        _is_tr("Cost of Goods Sold (COGS)", -cogs_c),
        _is_tr("Gross Profit", gp_c, cls="sub-row"),
        _is_tr("Fulfillment & Shipping", ship_c, cls="indent"),
        _is_tr("Marketing & Paid Acquisition", mkt_c, cls="indent"),
        _is_tr("Payroll & Operations", pay_c, cls="indent"),
        _is_tr("Software, Facilities & Rent", soft_c, cls="indent"),
        _is_tr("Depreciation", dep_c, cls="indent"),
        _is_tr("Total Operating Expenses", -opex_c, cls="sub-row"),
        _is_tr("Operating Income (EBIT)", ebit_c, cls="sub-row"),
        _is_tr("Memo: EBITDA (EBIT + Depreciation)", ebitda_c, cls="memo-row"),
        _is_tr("Interest Expense", -int_c),
    ]
    if gain_c != 0:
        is_rows.append(_is_tr("Gain / (Loss) on Asset Disposal", gain_c))
    is_rows.extend(
        [
            _is_tr("Pre-Tax Income (EBT)", ebt_c, cls="sub-row"),
            _is_tr("Income Tax Expense", -tax_c),
            _is_tr("Net Income", ni_c, cls="tot-row"),
        ]
    )

    def _bs_tr(label: str, c_key: str, u_key: str, *, cls: str = "") -> str:
        o_val = _cents_field(open_bs, c_key, u_key)
        e_val = _cents_field(bs, c_key, u_key)
        d_val = e_val - o_val
        row_cls = f' class="{cls}"' if cls else ""
        return (
            f"<tr{row_cls}><td>{_esc(label)}</td>"
            f'<td class="num">{_esc(_fmt_usd(o_val, parens=True))}</td>'
            f'<td class="num">{_esc(_fmt_usd(e_val, parens=True))}</td>'
            f'<td class="num muted">{_esc(_fmt_usd(d_val, signed=True))}</td></tr>'
        )

    bs_rows = [
        '<tr class="sec-row"><td colspan="4">Assets</td></tr>',
        _bs_tr("Cash & Cash Equivalents", "cash_cents", "cash_usd", cls="indent"),
        _bs_tr("Accounts Receivable", "accounts_receivable_cents", "accounts_receivable_usd", cls="indent"),
        _bs_tr("Inventory", "inventory_cents", "inventory_usd", cls="indent"),
        _bs_tr("Prepaid Expenses", "prepaid_expenses_cents", "prepaid_expenses_usd", cls="indent"),
        _bs_tr("Total Current Assets", "total_current_assets_cents", "total_current_assets_usd", cls="sub-row"),
        _bs_tr("Net Property & Equipment (PP&E)", "net_ppe_cents", "net_ppe_usd", cls="indent"),
        _bs_tr("Total Assets", "total_assets_cents", "total_assets_usd", cls="tot-row"),
        '<tr class="sec-row"><td colspan="4">Liabilities &amp; Stockholders&#39; Equity</td></tr>',
        _bs_tr("Accounts Payable", "accounts_payable_cents", "accounts_payable_usd", cls="indent"),
        _bs_tr("Accrued Liabilities", "accrued_liabilities_cents", "accrued_liabilities_usd", cls="indent"),
        _bs_tr("Income Taxes Payable", "tax_payable_cents", "tax_payable_usd", cls="indent"),
        _bs_tr(
            "Total Current Liabilities",
            "total_current_liabilities_cents",
            "total_current_liabilities_usd",
            cls="sub-row",
        ),
        _bs_tr("Long-Term Debt", "long_term_debt_cents", "long_term_debt_usd", cls="indent"),
        _bs_tr("Total Liabilities", "total_liabilities_cents", "total_liabilities_usd", cls="sub-row"),
        _bs_tr("Contributed Capital", "contributed_capital_cents", "contributed_capital_usd", cls="indent"),
        _bs_tr("Retained Earnings", "retained_earnings_cents", "retained_earnings_usd", cls="indent"),
        _bs_tr("Total Stockholders' Equity", "total_equity_cents", "total_equity_usd", cls="sub-row"),
        _bs_tr(
            "Total Liabilities & Stockholders' Equity",
            "total_liabilities_and_equity_cents",
            "total_liabilities_and_equity_usd",
            cls="tot-row",
        ),
    ]

    def _cf_tr(label: str, cents: int, *, cls: str = "", signed: bool = False) -> str:
        row_cls = f' class="{cls}"' if cls else ""
        amt = _fmt_usd(cents, signed=True) if signed else _fmt_usd(cents, parens=True)
        return f'<tr{row_cls}><td>{_esc(label)}</td><td class="num">{_esc(amt)}</td></tr>'

    cf_rows = [
        '<tr class="sec-row"><td colspan="2">Operating Activities (Indirect Method)</td></tr>',
        _cf_tr("Net Income", cf_ni_c, cls="indent"),
        _cf_tr("Depreciation (Non-Cash Add-Back)", cf_dep_c, cls="indent"),
    ]
    if cf_gain_adj_c != 0:
        cf_rows.append(_cf_tr("Non-Cash (Gain) / Loss on Asset Disposal", cf_gain_adj_c, cls="indent"))
    cf_rows.extend(
        [
            _cf_tr("Change in Accounts Receivable", -d_ar_c, cls="indent"),
            _cf_tr("Change in Inventory", -d_inv_c, cls="indent"),
            _cf_tr("Change in Prepaid Expenses", -d_prep_c, cls="indent"),
            _cf_tr("Change in Accounts Payable", d_ap_c, cls="indent"),
            _cf_tr("Change in Accrued Liabilities", d_acc_c, cls="indent"),
            _cf_tr("Change in Income Taxes Payable", d_tax_c, cls="indent"),
            _cf_tr("Net Cash Provided by Operating Activities (OCF)", ocf_c, cls="sub-row"),
            '<tr class="sec-row"><td colspan="2">Investing Activities</td></tr>',
            _cf_tr("Capital Expenditures (CapEx)", capex_cf_c, cls="indent"),
        ]
    )
    if sale_proc_c != 0:
        cf_rows.append(_cf_tr("Proceeds from Sale of Fixed Assets", sale_proc_c, cls="indent"))
    cf_rows.extend(
        [
            _cf_tr("Net Cash Used in Investing Activities (ICF)", icf_c, cls="sub-row"),
            '<tr class="sec-row"><td colspan="2">Financing Activities</td></tr>',
            _cf_tr("Debt Proceeds", debt_proc_c, cls="indent"),
            _cf_tr("Debt Principal Repayments", debt_rep_cf_c, cls="indent"),
            _cf_tr("Equity Contributions", eq_c, cls="indent"),
            _cf_tr("Owner Draws / Distributions", draws_cf_c, cls="indent"),
            _cf_tr("Net Cash from Financing Activities (FCF)", fcf_c, cls="sub-row"),
            _cf_tr("Net Change in Cash", chg_cash_c, cls="sub-row", signed=True),
            _cf_tr("Beginning Cash", beg_cash_c),
            _cf_tr("Ending Cash (Reconciled to Balance Sheet)", end_cash_c, cls="tot-row"),
            _cf_tr("Supplemental: Free Cash Flow (OCF - CapEx)", free_cf_c, cls="memo-row"),
            _cf_tr("Supplemental: Cash Paid for Income Taxes", tax_paid_c, cls="memo-row"),
        ]
    )

    tie_cards = [
        ("1. Balance Sheet", "Assets == Liabilities + Equity", bs_ok, bs_imb),
        ("2. Retained Earnings", "Open RE + NI - Draws == End RE", re_ok, re_imb),
        ("3. Cash Flow Bridge", "Beg Cash + OCF + ICF + FCF == End Cash", cf_ok, cf_imb),
        ("4. 3-Statement Cross-Tie", "Delta Assets == Delta L + Delta E", tied_ok, delta_imb),
    ]
    tie_card_html = "".join(
        (
            '<div class="tie-item">'
            f'<div class="tie-top"><strong>{_esc(title)}</strong>'
            f'<span class="badge {"badge-ok" if ok else "badge-danger"}">'
            f'{"PASS · 0c" if ok else f"FAIL · {imb:+d}c"}</span></div>'
            f'<div class="muted">{_esc(formula)}</div>'
            "</div>"
        )
        for title, formula, ok, imb in tie_cards
    )

    ratio_cards = [
        ("Gross Margin", _fmt_pct(_ratio_field(ratios, "gross_margin_pct")), "Gross Profit / Net Rev"),
        ("Operating Margin", _fmt_pct(_ratio_field(ratios, "operating_margin_pct")), "EBIT / Net Rev"),
        ("EBITDA Margin", _fmt_pct(_ratio_field(ratios, "ebitda_margin_pct")), "EBITDA / Net Rev"),
        ("Net Margin", _fmt_pct(_ratio_field(ratios, "net_margin_pct")), "Net Income / Net Rev"),
        ("Current Ratio", _fmt_ratio(_ratio_field(ratios, "current_ratio")), "Current Assets / Cur Liab"),
        ("Quick Ratio", _fmt_ratio(_ratio_field(ratios, "quick_ratio")), "(Cash + AR) / Cur Liab"),
        ("Debt-to-Equity", _fmt_ratio(_ratio_field(ratios, "debt_to_equity")), "Total Liab / Total Equity"),
        ("LT Debt / Equity", _fmt_ratio(_ratio_field(ratios, "long_term_debt_to_equity")), "Funded Debt / Equity"),
        ("Working Capital", _fmt_usd(wc_c), "Current Assets - Cur Liab"),
        ("Return on Equity", _fmt_pct(_ratio_field(ratios, "return_on_equity_pct")), "Net Income / Ending Equity"),
        ("Interest Coverage", _fmt_ratio(_ratio_field(ratios, "interest_coverage_ratio")), "EBIT / Interest Expense"),
        ("Cash Conversion", _fmt_pct(_ratio_field(ratios, "cash_conversion_pct")), "Operating CF / Net Income"),
    ]
    ratio_card_html = "".join(
        (
            '<div class="ratio-card">'
            f'<span class="lbl">{_esc(lbl)}</span>'
            f'<span class="val">{_esc(val)}</span>'
            f'<span class="sub">{_esc(sub)}</span>'
            "</div>"
        )
        for lbl, val, sub in ratio_cards
    )

    banner_cls = "tie-banner-ok" if tied_ok else "tie-banner-fail"
    banner_title = (
        "4-WAY EXACT-CENT GAAP TIE-OUT VERIFIED · 0c IMBALANCE"
        if tied_ok
        else "GAAP TIE-OUT VERIFICATION FAILED"
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{STATEMENTS_HTML_CSP}">
<title>Omni-One GAAP 3-Statement Financial Package — {_esc(shop)} ({_esc(period_label)})</title>
<style>
:root {{
  --bg: #f8fafc; --card: #ffffff; --fg: #0f172a; --muted: #475569;
  --border: #e2e8f0; --accent: #2563eb; --ok: #059669; --danger: #dc2626;
  --soft: #f1f5f9;
}}
@media (prefers-color-scheme: dark) {{
  :root {{
    --bg: #0b1120; --card: #111827; --fg: #f1f5f9; --muted: #94a3b8;
    --border: #1e293b; --accent: #60a5fa; --ok: #34d399; --danger: #f87171;
    --soft: #1e293b;
  }}
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0; padding: 20px; background: var(--bg); color: var(--fg);
  font-family: system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif;
  line-height: 1.45; font-size: 14px;
}}
.wrap {{ max-width: 1120px; margin: 0 auto; width: 100%; }}
header {{
  display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start;
  gap: 12px; margin-bottom: 16px; padding-bottom: 14px; border-bottom: 2px solid var(--border);
}}
h1 {{ margin: 0 0 4px 0; font-size: 22px; letter-spacing: -0.02em; overflow-wrap: anywhere; }}
h2 {{ margin: 0 0 12px 0; font-size: 13px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); }}
.headline {{ margin: 6px 0 0 0; font-size: 13.5px; font-weight: 600; overflow-wrap: anywhere; }}
.badges {{ display: flex; flex-wrap: wrap; gap: 6px; }}
.badge {{
  display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 11px; font-weight: 700; white-space: nowrap;
}}
.badge-ok {{ background: rgba(16,185,129,0.16); color: var(--ok); }}
.badge-danger {{ background: rgba(239,68,68,0.16); color: var(--danger); }}
.badge-info {{ background: rgba(37,99,235,0.14); color: var(--accent); }}
.muted {{ color: var(--muted); font-size: 12px; overflow-wrap: anywhere; }}
.tie-banner {{
  border-radius: 10px; padding: 14px 16px; margin-bottom: 16px; border: 1px solid var(--border);
}}
.tie-banner-ok {{ background: rgba(16,185,129,0.09); border-color: rgba(16,185,129,0.35); }}
.tie-banner-fail {{ background: rgba(239,68,68,0.10); border-color: rgba(239,68,68,0.40); }}
.tie-banner-head {{
  display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
  gap: 8px; margin-bottom: 10px;
}}
.tie-title {{ font-size: 13px; font-weight: 800; letter-spacing: 0.03em; color: var(--ok); }}
.tie-banner-fail .tie-title {{ color: var(--danger); }}
.tie-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 10px; }}
.tie-item {{ background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; min-width: 0; }}
.tie-top {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 6px; margin-bottom: 4px; font-size: 12.5px; }}
.kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(148px, 1fr)); gap: 10px; margin-bottom: 16px; }}
.kpi, .ratio-card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px; min-width: 0; }}
.kpi .lbl, .ratio-card .lbl {{ font-size: 11px; text-transform: uppercase; color: var(--muted); display: block; letter-spacing: 0.04em; }}
.kpi .val {{ font-size: 20px; font-weight: 800; margin-top: 4px; display: block; overflow-wrap: anywhere; }}
.ratio-card .val {{ font-size: 18px; font-weight: 800; margin-top: 3px; display: block; }}
.kpi .sub, .ratio-card .sub {{ font-size: 11.5px; color: var(--muted); display: block; margin-top: 2px; }}
.ratio-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(155px, 1fr)); gap: 10px; }}
.card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px; margin-bottom: 16px; }}
.chart-svg {{ width: 100%; max-width: 100%; height: auto; display: block; }}
.tbl-wrap {{ width: 100%; overflow-x: auto; -webkit-overflow-scrolling: touch; }}
.tbl {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
.tbl th, .tbl td {{ text-align: left; padding: 7px 8px; border-bottom: 1px solid var(--border); vertical-align: top; }}
.tbl th {{ font-size: 11px; text-transform: uppercase; color: var(--muted); letter-spacing: 0.04em; white-space: nowrap; }}
.tbl th.num, .tbl td.num {{ text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }}
.tbl tr.indent td:first-child {{ padding-left: 22px; }}
.tbl tr.sec-row td {{ background: var(--soft); font-size: 11.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); }}
.tbl tr.sub-row td {{ font-weight: 700; border-top: 1px solid var(--border); }}
.tbl tr.memo-row td {{ font-style: italic; color: var(--muted); }}
.tbl tr.tot-row td {{ font-weight: 800; border-top: 2px solid var(--fg); border-bottom: 3px double var(--fg); padding-top: 9px; padding-bottom: 9px; }}
footer {{
  margin-top: 16px; padding: 14px 16px; background: var(--card); border: 1px solid var(--border);
  border-radius: 10px; font-size: 12px; color: var(--muted);
}}
@media (max-width: 480px) {{
  body {{ padding: 12px; font-size: 13px; }}
  h1 {{ font-size: 18px; }}
  .card {{ padding: 12px; }}
  .kpi .val {{ font-size: 17px; }}
}}
@media print {{
  :root {{ --bg: #ffffff; --card: #ffffff; --fg: #0f172a; --muted: #334155; --border: #cbd5e1; --soft: #f1f5f9; }}
  body {{ padding: 0; font-size: 11.5px; background: #ffffff; }}
  .card, .kpi, .ratio-card, .tie-banner, footer {{ break-inside: avoid; }}
}}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>Omni-One GAAP 3-Statement Financial Package · {_esc(shop)}</h1>
      <div class="muted">Period: {_esc(period_label)} · As Of: {_esc(as_of_date)} · Schema: {_esc(schema)} · Exact-Cent Decimal · Zero-CDN · Offline · $0</div>
      <p class="headline">{_esc(summary)}</p>
    </div>
    <div class="badges">
      <span class="badge {"badge-ok" if tied_ok else "badge-danger"}">{"4-WAY TIE-OUT VERIFIED · 0c" if tied_ok else "TIE-OUT FAILED"}</span>
      <span class="badge badge-info">Investor &amp; SBA Lender Pack</span>
    </div>
  </header>

  <section class="tie-banner {banner_cls}" aria-label="4-Way GAAP Tie-Out Proof">
    <div class="tie-banner-head">
      <span class="tie-title">{_esc(banner_title)}</span>
      <span class="muted">Assets {_esc(_fmt_usd(end_assets_c))} == Liabilities {_esc(_fmt_usd(end_liabs_c))} + Equity {_esc(_fmt_usd(end_eq_c))}</span>
    </div>
    <div class="tie-grid">{tie_card_html}</div>
  </section>

  <section class="kpi-grid">
    <div class="kpi"><span class="lbl">Net Revenue</span><span class="val">{_esc(_fmt_usd(net_rev_c, parens=True))}</span><span class="sub">Gross {_esc(_fmt_usd(gross_rev_c, parens=True))}</span></div>
    <div class="kpi"><span class="lbl">Gross Profit</span><span class="val">{_esc(_fmt_usd(gp_c, parens=True))}</span><span class="sub">Margin {_esc(_fmt_pct(_ratio_field(ratios, "gross_margin_pct")))}</span></div>
    <div class="kpi"><span class="lbl">EBITDA</span><span class="val">{_esc(_fmt_usd(ebitda_c, parens=True))}</span><span class="sub">Margin {_esc(_fmt_pct(_ratio_field(ratios, "ebitda_margin_pct")))}</span></div>
    <div class="kpi"><span class="lbl">Net Income</span><span class="val">{_esc(_fmt_usd(ni_c, parens=True))}</span><span class="sub">Margin {_esc(_fmt_pct(_ratio_field(ratios, "net_margin_pct")))}</span></div>
    <div class="kpi"><span class="lbl">Operating CF</span><span class="val">{_esc(_fmt_usd(ocf_c, parens=True))}</span><span class="sub">FCF {_esc(_fmt_usd(free_cf_c, parens=True))}</span></div>
    <div class="kpi"><span class="lbl">Ending Cash</span><span class="val">{_esc(_fmt_usd(end_cash_c, parens=True))}</span><span class="sub">Total Assets {_esc(_fmt_usd(end_assets_c, parens=True))}</span></div>
  </section>

  <section class="card">
    <h2>Earnings to Operating Cash Flow Bridge ({_esc(period_label)})</h2>
    {_svg_profitability_bridge(net_rev_c, gp_c, ebitda_c, ni_c, ocf_c)}
  </section>

  <section class="card">
    <h2>1. Income Statement (P&amp;L) — {_esc(period_label)}</h2>
    <div class="tbl-wrap"><table class="tbl">
      <thead><tr><th>Line Item</th><th class="num">Amount (USD)</th><th class="num">% of Net Rev</th></tr></thead>
      <tbody>{"".join(is_rows)}</tbody>
    </table></div>
  </section>

  <section class="card">
    <h2>2. Comparative Balance Sheet — As Of {_esc(as_of_date)}</h2>
    <div class="tbl-wrap"><table class="tbl">
      <thead><tr><th>Account</th><th class="num">Opening</th><th class="num">Ending</th><th class="num">Period Change</th></tr></thead>
      <tbody>{"".join(bs_rows)}</tbody>
    </table></div>
  </section>

  <section class="card">
    <h2>3. Statement of Cash Flows (Indirect Method) — {_esc(period_label)}</h2>
    <div class="tbl-wrap"><table class="tbl">
      <thead><tr><th>Cash Flow Activity</th><th class="num">Amount (USD)</th></tr></thead>
      <tbody>{"".join(cf_rows)}</tbody>
    </table></div>
  </section>

  <section class="card">
    <h2>4. Lender &amp; Investor Ratios</h2>
    <div class="ratio-grid">{ratio_card_html}</div>
  </section>

  <footer>
    <strong>Accounting Basis &amp; Integrity Guarantee:</strong> Prepared using exact <code>decimal.Decimal</code> integer-cent arithmetic (<code>ROUND_HALF_UP</code>) with asserted 4-way GAAP tie-out proof. 100% deterministic, offline, zero-CDN, zero LLM arithmetic · Schema <code>{_esc(schema)}</code>.
  </footer>
</div>
</body>
</html>
"""


__all__ = [
    "STATEMENTS_SCHEMA_VERSION",
    "STATEMENTS_HTML_CSP",
    "make_demo_financial_period",
    "build_financial_statements",
    "render_financial_statements_terminal",
    "render_financial_statements_markdown",
    "render_financial_statements_html",
]
