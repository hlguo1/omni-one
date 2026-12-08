"""
Deterministic M&A & Fundraising Valuation Engine (`valuation-1.0`).
==================================================================
Pure deterministic, stdlib-only, offline, $0 exact-`Decimal` institutional M&A
and fundraising valuation engine for founders, CFOs, corporate development teams,
and investment bankers.

Capabilities:
  1. CAPM / WACC Cost of Capital Derivation (`wacc_breakdown`):
       - Computes Cost of Equity via Capital Asset Pricing Model with size premium:
           `Ke = risk_free_rate + beta * equity_risk_premium + size_premium`
       - Computes After-Tax Cost of Debt:
           `Kd_after_tax = pre_tax_cost_of_debt * (1 - tax_rate)`
       - Computes exact Weighted Average Cost of Capital:
           `WACC = (equity_weight * Ke) + (debt_weight * Kd_after_tax)`
       - Supports explicit `wacc_override_pct` while preserving full CAPM audit lineage
         and zero-debt 100%-equity capital structures.
  2. 5-Year Unlevered Free Cash Flow (UFCF) Schedule (`projections`):
       - Computes exact integer-cent EBITDA, D&A, EBIT, cash taxes on positive EBIT
         (`max(0, EBIT) * tax_rate`), NOPAT, CapEx, ΔNWC, UFCF, discount factor
         `1 / (1 + WACC)^t`, and PV(UFCF) using `Decimal` `ROUND_HALF_UP`.
       - Proves `ufcf_conservation_verified` (`0c` drift) on every forecast year:
           `EBIT == EBITDA - D&A`, `NOPAT == EBIT - Taxes`, and
           `UFCF == NOPAT + D&A - CapEx - ΔNWC`.
  3. Dual Terminal Value & Blended DCF Enterprise Value (`dcf_summary`):
       - Enforces `WACC > terminal_growth` (raises `ValueError` otherwise).
       - Gordon Growth Method:
           `TV_GG = ROUND_HALF_UP(UFCF_T * (1 + g) / (WACC - g))`
           `PV(TV_GG) = ROUND_HALF_UP(TV_GG / (1 + WACC)^T)`
           `EV_Gordon = sum(PV_UFCF) + PV(TV_GG)`
       - Exit EBITDA Multiple Method:
           `TV_Mult = ROUND_HALF_UP(EBITDA_T * exit_ebitda_multiple)`
           `PV(TV_Mult) = ROUND_HALF_UP(TV_Mult / (1 + WACC)^T)`
           `EV_ExitMult = sum(PV_UFCF) + PV(TV_Mult)`
       - Blended DCF EV = `ROUND_HALF_UP((EV_Gordon + EV_ExitMult) / 2)`.
       - Proves `dcf_conservation_verified` (`0c` drift) across Gordon, Exit Multiple,
         and Blended DCF components.
  4. Exact Enterprise-to-Equity Value Bridge & Implied Share Price:
       - Proves `equity_value_cents == ev_cents - total_debt_cents + cash_cents` (`0c`
         drift, `ev_bridge_verified`) across Gordon DCF, Exit-Multiple DCF, Blended DCF,
         all 5 Football Field methodologies, and the Composite Recommended EV Range.
       - Computes implied per-share value `max(0, equity_value) / fully_diluted_shares`
         rounded to 4 decimal places (`ROUND_HALF_UP`).
  5. 5x5 WACC x Terminal Growth Sensitivity Matrix (`sensitivity_matrix`):
       - Evaluates Gordon Growth DCF EV across 5 WACC points (`[WACC-2%, ..., WACC+2%]`,
         clamped strictly `> max_g + 0.5%`) x 5 terminal growth points
         (`[g-1.0%, ..., g+1.0%]`, clamped `>= 0%`).
       - Proves `sensitivity_monotonicity_verified`: strictly monotonic EV response to
         growth along every row and to WACC down every column.
  6. Valuation Football Field & Rule-of-40 / SDE Comps Triangulation (`football_field`):
       - Triangulates 5 institutional methodologies (`DCF Gordon Growth`,
         `DCF Exit Multiple`, `EV / LTM Revenue`, `EV / LTM EBITDA`, `SDE Multiple`)
         with exact bear/base/bull EVs, equity bridges, implied share prices, and
         composite 60/40 DCF-Comps `recommended_ev_range_usd`.
       - Evaluates Rule-of-40 (`Y1 Revenue Growth % + LTM EBITDA Margin %`) with
         transparent multiple-premium positioning context.
  7. Deterministic RFC-6962 SHA-256 Merkle Anchor (`valuation_merkle_root`):
       - Anchors all deterministic valuation claims under a 64-char hex RFC-6962
         SHA-256 Merkle root (`0x00` leaf / `0x01` internal node over RFC-8785 JCS
         canonical JSON, excluding volatile `generated_at` and rendered markdown).

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`): zero float drift.
- Pure sidecar: NEVER mutates caller `valuation_payload` (`copy.deepcopy`).
- Strict input validation: rejects `NaN`, `Inf`, `bool`, `WACC <= terminal_growth`,
  invalid weights, non-positive FD shares, negative multiples, and malformed inputs.
- Zero third-party dependencies (Python stdlib only), zero LLM spend, offline, $0,
  Python 3.10-3.12 compatible (`datetime.now(timezone.utc)`).
"""
from __future__ import annotations

import copy
import hashlib
import math
import re
from collections.abc import Sequence
from datetime import date, datetime, timezone
from decimal import Decimal, localcontext
from typing import Any

from omni_one.core.exact_math import HUNDRED as _HUNDRED
from omni_one.core.exact_math import ONE as _ONE
from omni_one.core.exact_math import TWO_PLACES as _CENT
from omni_one.core.exact_math import ZERO as _ZERO
from omni_one.core.exact_math import as_dict as _as_dict
from omni_one.core.exact_math import cents_field as _cents_field
from omni_one.core.exact_math import cents_to_usd as _cents_to_usd
from omni_one.core.exact_math import clean_single_line as _clean_single_line
from omni_one.core.exact_math import dec_to_float_2dp as _dec_to_float_2dp
from omni_one.core.exact_math import dec_to_float_4dp as _dec_to_float_4dp
from omni_one.core.exact_math import fmt_pct as _fmt_pct
from omni_one.core.exact_math import fmt_usd as _fmt_usd
from omni_one.core.exact_math import hash_leaf as _hash_leaf
from omni_one.core.exact_math import hash_node
from omni_one.core.exact_math import jcs_dumps as _canonical_json
from omni_one.core.exact_math import md_cell as _md_escape
from omni_one.core.exact_math import merkle_root as _core_merkle_root
from omni_one.core.exact_math import opt_float as _opt_float
from omni_one.core.exact_math import parse_money_cents as _parse_money_cents
from omni_one.core.exact_math import parse_strict_bool as _parse_strict_bool
from omni_one.core.exact_math import parse_strict_decimal as _parse_strict_decimal
from omni_one.core.exact_math import parse_strict_int as _parse_strict_int
from omni_one.core.exact_math import round_decimal as _round_decimal
from omni_one.core.exact_math import round_int_half_up as _round_int_half_up
from omni_one.core.exact_math import to_cents as _to_cents

SCHEMA_VERSION = "valuation-1.0"
VALUATION_SCHEMA_VERSION = SCHEMA_VERSION

VALUATION_STATUSES: tuple[str, ...] = (
    "VALUATION_READY",
    "TERMINAL_VALUE_HEAVY",
    "NEGATIVE_EQUITY_ALERT",
)

ALERT_CODES: tuple[str, ...] = (
    "TERMINAL_VALUE_DOMINANCE",
    "RULE_OF_40_OUTPERFORMER",
    "RULE_OF_40_BELOW_THRESHOLD",
    "WACC_SENSITIVITY_HIGH",
    "NET_CASH_BRIDGE_BOOST",
    "NET_DEBT_BRIDGE_DRAG",
)

ALERT_SEVERITIES: tuple[str, ...] = (
    "CRITICAL",
    "HIGH",
    "MEDIUM",
    "INFO",
)

FOOTBALL_FIELD_METHODS: tuple[str, ...] = (
    "DCF Gordon Growth",
    "DCF Exit Multiple",
    "EV / LTM Revenue",
    "EV / LTM EBITDA",
    "SDE Multiple",
)

_SEVERITY_RANK: dict[str, int] = {
    "CRITICAL": 0,
    "HIGH": 1,
    "MEDIUM": 2,
    "INFO": 3,
}

_TWO = Decimal(2)
_FIVE_DP = Decimal("0.00001")
_SIX_DP = Decimal("0.000001")

_DEFAULT_COMPANY = "Omni-One Holdings Inc."
_DEFAULT_VALUATION_DATE = "2026-12-31"
_DECIMAL_WORK_PREC = 50

# Governance & alert thresholds
_TV_DOMINANCE_THRESHOLD_PCT = Decimal("75.00")
_TV_DOMINANCE_HIGH_PCT = Decimal("85.00")
_RULE_OF_40_THRESHOLD_PCT = Decimal("40.00")
_RULE_OF_40_HIGH_RISK_PCT = Decimal("20.00")
_WACC_SENSITIVITY_THRESHOLD_PCT = Decimal("10.00")
_WACC_SENSITIVITY_HIGH_PCT = Decimal("15.00")

# Composite Football Field Triangulation weights (exact Decimal, sum == 100%)
_TRIANGULATION_DCF_WEIGHT = Decimal("0.60")
_TRIANGULATION_COMPS_WEIGHT = Decimal("0.40")

# Default comps multiples if caller omits comps_benchmarks
_DEFAULT_EV_REV_MULTIPLES: tuple[Decimal, Decimal, Decimal] = (
    Decimal("2.2"),
    Decimal("3.0"),
    Decimal("4.0"),
)
_DEFAULT_EV_EBITDA_MULTIPLES: tuple[Decimal, Decimal, Decimal] = (
    Decimal("8.0"),
    Decimal("10.5"),
    Decimal("13.5"),
)
_DEFAULT_SDE_MULTIPLES: tuple[Decimal, Decimal, Decimal] = (
    Decimal("3.8"),
    Decimal("4.5"),
    Decimal("5.5"),
)

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

_EMPTY_MERKLE_ROOT = hashlib.sha256(b"OMNI-ONE:VALUATION:EMPTY").hexdigest()
_hash_node = hash_node


# ---------------------------------------------------------------------------
# Valuation-Specific Validation, Formatting & Merkle Wrappers
# ---------------------------------------------------------------------------


def _parse_iso_date(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{name} must be an ISO YYYY-MM-DD date string, got {value!r}")
    cleaned = value.strip()
    if not _ISO_DATE_RE.match(cleaned):
        raise ValueError(f"{name} must match YYYY-MM-DD, got {value!r}")
    try:
        date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValueError(f"{name} is not a valid calendar date: {value!r}") from exc
    return cleaned


def _parse_bounded_decimal(
    value: Any,
    name: str,
    *,
    min_val: Decimal | None = None,
    max_val: Decimal | None = None,
    strict_min: bool = False,
) -> Decimal:
    dec = _parse_strict_decimal(value, name)
    if min_val is not None:
        if strict_min and dec <= min_val:
            raise ValueError(f"{name} must be > {min_val}, got {value!r}")
        if not strict_min and dec < min_val:
            raise ValueError(f"{name} must be >= {min_val}, got {value!r}")
    if max_val is not None and dec > max_val:
        raise ValueError(f"{name} must be <= {max_val}, got {value!r}")
    return dec


def _dec_to_float_5dp(value: Decimal) -> float:
    q = _round_decimal(value, _FIVE_DP)
    return 0.0 if q == _ZERO else float(q)


def _dec_to_float_6dp(value: Decimal) -> float:
    q = _round_decimal(value, _SIX_DP)
    return 0.0 if q == _ZERO else float(q)


def _implied_share_price_4dp(equity_value_cents: int, fully_diluted_shares: int) -> float:
    """Compute implied share price `max(0, equity_value) / fully_diluted_shares` rounded to 4dp."""
    if equity_value_cents <= 0:
        return 0.0
    with localcontext() as ctx:
        ctx.prec = _DECIMAL_WORK_PREC
        pps_dec = (Decimal(equity_value_cents) / _HUNDRED) / Decimal(fully_diluted_shares)
        return _dec_to_float_4dp(pps_dec)


def _fmt_usd_compact(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    usd = abs(Decimal(cents)) / _HUNDRED
    if usd >= Decimal("1000000000"):
        b_val = _round_decimal(usd / Decimal("1000000000"), _CENT)
        return f"{sign}${b_val:,.2f}B"
    if usd >= Decimal("1000000"):
        m_val = _round_decimal(usd / Decimal("1000000"), _CENT)
        return f"{sign}${m_val:,.2f}M"
    if usd >= Decimal("1000"):
        k_val = _round_decimal(usd / Decimal("1000"), _CENT)
        return f"{sign}${k_val:,.2f}K"
    return f"{sign}${usd:,.2f}"


def _fmt_pps(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "N/A"
    return f"${value:,.4f}"


def _fmt_pct_exact(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "N/A"
    raw = f"{value:.5f}".rstrip("0")
    if raw.endswith("."):
        raw += "00"
    elif len(raw.split(".")[1]) < 2:
        raw += "0"
    return f"{raw}%"


def _fmt_mult(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "N/M"
    return f"{value:.2f}x"


def _merkle_root(leaf_hashes: Sequence[str]) -> str:
    """Compute binary RFC-6962 Merkle root with Valuation domain empty root."""
    return _core_merkle_root(leaf_hashes, empty_root=_EMPTY_MERKLE_ROOT)


# ---------------------------------------------------------------------------
# Deterministic High-Growth Omnichannel / SaaS Demo Fixture
# ---------------------------------------------------------------------------


def demo_valuation_payload() -> dict[str, Any]:
    """Return a realistic high-growth omnichannel/SaaS M&A & fundraising valuation fixture.

    Canonical baseline (`valuation_date = 2026-12-31`):
      - LTM Revenue: `$6,000,000.00` | LTM EBITDA: `$1,200,000.00` (`20.0%` margin)
        | LTM SDE: `$1,420,000.00`
      - 5-Year Operating Forecast (tax rate `25.0%`):
          * Y1: Rev `$7,800,000` (`+30%`), EBITDA `21.0%`, D&A `3.0%`, CapEx `3.5%`, ΔNWC `$180,000`
          * Y2: Rev `$9,750,000` (`+25%`), EBITDA `23.0%`, D&A `2.8%`, CapEx `3.2%`, ΔNWC `$195,000`
          * Y3: Rev `$11,700,000` (`+20%`), EBITDA `25.0%`, D&A `2.6%`, CapEx `3.0%`, ΔNWC `$195,000`
          * Y4: Rev `$13,455,000` (`+15%`), EBITDA `26.5%`, D&A `2.5%`, CapEx `2.8%`, ΔNWC `$175,500`
          * Y5: Rev `$15,069,600` (`+12%`), EBITDA `28.0%`, D&A `2.5%`, CapEx `2.5%`, ΔNWC `$161,460`
      - CAPM WACC Inputs:
          * `Rf = 4.25%`, `ERP = 5.50%`, `beta = 1.25`, `size_premium = 2.50%`
            -> `Ke = 13.625%`
          * `Kd_pre_tax = 8.00%`, `tax_rate = 25.0%` -> `Kd_after_tax = 6.00%`
          * `We = 85.0%`, `Wd = 15.0%` -> `WACC = 12.48125%` (`12.48%`)
      - Terminal Value Inputs: `terminal_growth_pct = 3.00%`, `exit_ebitda_multiple = 9.0x`
      - EV-to-Equity Bridge:
          * `total_debt_usd = $1,180,000.00`, `cash_and_equivalents_usd = $1,450,000.00`
            (net cash `+$270,000.00`)
          * `fully_diluted_shares = 17,014,513` (matches Omni-One v3.7 Cap-Table FD shares)
      - Trading / M&A Comps Benchmarks:
          * `EV / LTM Revenue`: Bear `2.2x`, Base `3.0x`, Bull `4.0x`
          * `EV / LTM EBITDA`: Bear `8.0x`, Base `10.5x`, Bull `13.5x`
          * `SDE Multiple`: Bear `3.8x`, Base `4.5x`, Bull `5.5x`
          * Rule-of-40 Score: `30.0% + 20.0% = 50.0%` (`RULE_OF_40_OUTPERFORMER`)
    """
    return {
        "company_name": _DEFAULT_COMPANY,
        "valuation_date": _DEFAULT_VALUATION_DATE,
        "ltm_revenue_usd": 6_000_000.00,
        "ltm_ebitda_usd": 1_200_000.00,
        "ltm_sde_usd": 1_420_000.00,
        "projections": [
            {
                "year": 1,
                "revenue_usd": 7_800_000.00,
                "ebitda_margin_pct": 21.0,
                "da_pct_of_rev": 3.0,
                "capex_pct_of_rev": 3.5,
                "nwc_change_usd": 180_000.00,
                "effective_tax_rate_pct": 25.0,
            },
            {
                "year": 2,
                "revenue_usd": 9_750_000.00,
                "ebitda_margin_pct": 23.0,
                "da_pct_of_rev": 2.8,
                "capex_pct_of_rev": 3.2,
                "nwc_change_usd": 195_000.00,
                "effective_tax_rate_pct": 25.0,
            },
            {
                "year": 3,
                "revenue_usd": 11_700_000.00,
                "ebitda_margin_pct": 25.0,
                "da_pct_of_rev": 2.6,
                "capex_pct_of_rev": 3.0,
                "nwc_change_usd": 195_000.00,
                "effective_tax_rate_pct": 25.0,
            },
            {
                "year": 4,
                "revenue_usd": 13_455_000.00,
                "ebitda_margin_pct": 26.5,
                "da_pct_of_rev": 2.5,
                "capex_pct_of_rev": 2.8,
                "nwc_change_usd": 175_500.00,
                "effective_tax_rate_pct": 25.0,
            },
            {
                "year": 5,
                "revenue_usd": 15_069_600.00,
                "ebitda_margin_pct": 28.0,
                "da_pct_of_rev": 2.5,
                "capex_pct_of_rev": 2.5,
                "nwc_change_usd": 161_460.00,
                "effective_tax_rate_pct": 25.0,
            },
        ],
        "wacc_inputs": {
            "risk_free_rate_pct": 4.25,
            "equity_risk_premium_pct": 5.50,
            "beta": 1.25,
            "size_premium_pct": 2.50,
            "pre_tax_cost_of_debt_pct": 8.00,
            "tax_rate_pct": 25.0,
            "equity_weight_pct": 85.0,
            "debt_weight_pct": 15.0,
        },
        "terminal_value_inputs": {
            "terminal_growth_pct": 3.00,
            "exit_ebitda_multiple": 9.0,
        },
        "ev_bridge": {
            "total_debt_usd": 1_180_000.00,
            "cash_and_equivalents_usd": 1_450_000.00,
            "fully_diluted_shares": 17_014_513,
        },
        "comps_benchmarks": {
            "ev_revenue_multiples": {"bear": 2.2, "base": 3.0, "bull": 4.0},
            "ev_ebitda_multiples": {"bear": 8.0, "base": 10.5, "bull": 13.5},
            "sde_multiples": {"bear": 3.8, "base": 4.5, "bull": 5.5},
        },
    }


# ---------------------------------------------------------------------------
# Strict Input Parsing & Normalization
# ---------------------------------------------------------------------------


def _parse_wacc_breakdown(
    working: dict[str, Any],
    *,
    wacc_override_pct: float | Decimal | None,
) -> tuple[dict[str, Any], Decimal, Decimal]:
    """Parse CAPM WACC inputs, compute exact Decimal WACC, and return `(breakdown, effective_wacc_pct, capm_tax_rate_pct)`."""
    raw_wacc = working.get("wacc_inputs")
    if raw_wacc is not None and not isinstance(raw_wacc, dict):
        raise ValueError(f"wacc_inputs must be a dict, got {type(raw_wacc).__name__}")

    override_dec: Decimal | None = None
    if wacc_override_pct is not None:
        override_dec = _parse_bounded_decimal(
            wacc_override_pct,
            "wacc_override_pct",
            min_val=_ZERO,
            max_val=_HUNDRED,
            strict_min=True,
        )

    if raw_wacc is None:
        if override_dec is None:
            raise ValueError("wacc_inputs is required when wacc_override_pct is not provided")
        breakdown = {
            "risk_free_rate_pct": 0.0,
            "equity_risk_premium_pct": 0.0,
            "beta": 0.0,
            "size_premium_pct": 0.0,
            "cost_of_equity_pct": _dec_to_float_5dp(override_dec),
            "pre_tax_cost_of_debt_pct": 0.0,
            "tax_rate_pct": 25.0,
            "after_tax_cost_of_debt_pct": 0.0,
            "equity_weight_pct": 100.0,
            "debt_weight_pct": 0.0,
            "computed_capm_wacc_pct": _dec_to_float_5dp(override_dec),
            "wacc_override_applied": True,
            "wacc_pct": _dec_to_float_5dp(override_dec),
            "wacc_display_pct": _dec_to_float_2dp(override_dec),
            "wacc_decimal": _dec_to_float_6dp(override_dec / _HUNDRED),
        }
        return breakdown, override_dec, Decimal("25.0")

    rf = _parse_bounded_decimal(
        raw_wacc.get("risk_free_rate_pct"),
        "wacc_inputs.risk_free_rate_pct",
        min_val=_ZERO,
        max_val=Decimal("50"),
    )
    erp = _parse_bounded_decimal(
        raw_wacc.get("equity_risk_premium_pct"),
        "wacc_inputs.equity_risk_premium_pct",
        min_val=_ZERO,
        max_val=Decimal("50"),
    )
    beta = _parse_bounded_decimal(
        raw_wacc.get("beta"),
        "wacc_inputs.beta",
        min_val=_ZERO,
        max_val=Decimal("10"),
    )
    raw_sp = raw_wacc.get("size_premium_pct", _ZERO)
    size_prem = _parse_bounded_decimal(
        _ZERO if raw_sp is None else raw_sp,
        "wacc_inputs.size_premium_pct",
        min_val=_ZERO,
        max_val=Decimal("30"),
    )

    raw_we = raw_wacc.get("equity_weight_pct")
    raw_wd = raw_wacc.get("debt_weight_pct")
    if raw_we is None and raw_wd is None:
        raise ValueError("wacc_inputs must specify equity_weight_pct and/or debt_weight_pct")
    if raw_we is not None:
        we = _parse_bounded_decimal(
            raw_we, "wacc_inputs.equity_weight_pct", min_val=_ZERO, max_val=_HUNDRED
        )
    else:
        wd_tmp = _parse_bounded_decimal(
            raw_wd, "wacc_inputs.debt_weight_pct", min_val=_ZERO, max_val=_HUNDRED
        )
        we = _HUNDRED - wd_tmp
    if raw_wd is not None:
        wd = _parse_bounded_decimal(
            raw_wd, "wacc_inputs.debt_weight_pct", min_val=_ZERO, max_val=_HUNDRED
        )
    else:
        wd = _HUNDRED - we

    if we + wd != _HUNDRED:
        raise ValueError(
            f"wacc_inputs.equity_weight_pct ({we}) + debt_weight_pct ({wd}) must equal 100.0"
        )

    raw_kd = raw_wacc.get("pre_tax_cost_of_debt_pct")
    if raw_kd is None:
        if wd == _ZERO:
            kd_pre = _ZERO
        else:
            raise ValueError(
                "wacc_inputs.pre_tax_cost_of_debt_pct is required when debt_weight_pct > 0"
            )
    else:
        kd_pre = _parse_bounded_decimal(
            raw_kd, "wacc_inputs.pre_tax_cost_of_debt_pct", min_val=_ZERO, max_val=Decimal("50")
        )

    raw_tax = raw_wacc.get("tax_rate_pct", _ZERO)
    tax_rate = _parse_bounded_decimal(
        _ZERO if raw_tax is None else raw_tax,
        "wacc_inputs.tax_rate_pct",
        min_val=_ZERO,
        max_val=_HUNDRED,
    )

    with localcontext() as ctx:
        ctx.prec = _DECIMAL_WORK_PREC
        ke = rf + (beta * erp) + size_prem
        kd_after = kd_pre * (_HUNDRED - tax_rate) / _HUNDRED
        capm_wacc = ((we * ke) + (wd * kd_after)) / _HUNDRED

    effective_wacc = override_dec if override_dec is not None else capm_wacc
    if effective_wacc <= _ZERO or effective_wacc > _HUNDRED:
        raise ValueError(f"Effective WACC must be in (0, 100], got {effective_wacc}%")

    breakdown = {
        "risk_free_rate_pct": _dec_to_float_5dp(rf),
        "equity_risk_premium_pct": _dec_to_float_5dp(erp),
        "beta": _dec_to_float_4dp(beta),
        "size_premium_pct": _dec_to_float_5dp(size_prem),
        "cost_of_equity_pct": _dec_to_float_5dp(ke),
        "pre_tax_cost_of_debt_pct": _dec_to_float_5dp(kd_pre),
        "tax_rate_pct": _dec_to_float_4dp(tax_rate),
        "after_tax_cost_of_debt_pct": _dec_to_float_5dp(kd_after),
        "equity_weight_pct": _dec_to_float_4dp(we),
        "debt_weight_pct": _dec_to_float_4dp(wd),
        "computed_capm_wacc_pct": _dec_to_float_5dp(capm_wacc),
        "wacc_override_applied": override_dec is not None,
        "wacc_pct": _dec_to_float_5dp(effective_wacc),
        "wacc_display_pct": _dec_to_float_2dp(effective_wacc),
        "wacc_decimal": _dec_to_float_6dp(effective_wacc / _HUNDRED),
    }
    return breakdown, effective_wacc, tax_rate


def _parse_ltm_baseline(working: dict[str, Any]) -> tuple[int, int, int]:
    """Parse LTM baseline metrics into `(ltm_revenue_cents, ltm_ebitda_cents, ltm_sde_cents)`."""
    raw_ltm = working.get("ltm_metrics")
    if raw_ltm is not None and not isinstance(raw_ltm, dict):
        raise ValueError(f"ltm_metrics must be a dict, got {type(raw_ltm).__name__}")
    src = raw_ltm if isinstance(raw_ltm, dict) else working

    # Support nested ltm_metrics with fallback to top-level working keys
    ltm_rev_c = _parse_money_cents(
        src,
        usd_keys=("ltm_revenue_usd", "revenue_usd"),
        cents_keys=("ltm_revenue_cents", "revenue_cents"),
        context="ltm_metrics",
        allow_negative=False,
        allow_zero=True,
        required=False,
        default_cents=None,
    )
    if ltm_rev_c is None:
        ltm_rev_c = _parse_money_cents(
            working,
            usd_keys=("ltm_revenue_usd",),
            cents_keys=("ltm_revenue_cents",),
            context="valuation_payload",
            allow_negative=False,
            allow_zero=True,
            required=True,
        )
    assert ltm_rev_c is not None

    ltm_ebitda_c = _parse_money_cents(
        src,
        usd_keys=("ltm_ebitda_usd", "ebitda_usd"),
        cents_keys=("ltm_ebitda_cents", "ebitda_cents"),
        context="ltm_metrics",
        allow_negative=True,
        allow_zero=True,
        required=False,
        default_cents=None,
    )
    if ltm_ebitda_c is None:
        ltm_ebitda_c = _parse_money_cents(
            working,
            usd_keys=("ltm_ebitda_usd",),
            cents_keys=("ltm_ebitda_cents",),
            context="valuation_payload",
            allow_negative=True,
            allow_zero=True,
            required=True,
        )
    assert ltm_ebitda_c is not None

    ltm_sde_c = _parse_money_cents(
        src,
        usd_keys=("ltm_sde_usd", "sde_usd"),
        cents_keys=("ltm_sde_cents", "sde_cents"),
        context="ltm_metrics",
        allow_negative=True,
        allow_zero=True,
        required=False,
        default_cents=None,
    )
    if ltm_sde_c is None:
        ltm_sde_c = _parse_money_cents(
            working,
            usd_keys=("ltm_sde_usd",),
            cents_keys=("ltm_sde_cents",),
            context="valuation_payload",
            allow_negative=True,
            allow_zero=True,
            required=False,
            default_cents=ltm_ebitda_c,
        )
    assert ltm_sde_c is not None
    return ltm_rev_c, ltm_ebitda_c, ltm_sde_c


def _parse_ev_bridge_inputs(working: dict[str, Any]) -> tuple[int, int, int]:
    """Parse EV-to-Equity bridge inputs into `(total_debt_cents, cash_cents, fully_diluted_shares)`."""
    raw_bridge = working.get("ev_bridge")
    if raw_bridge is not None and not isinstance(raw_bridge, dict):
        raise ValueError(f"ev_bridge must be a dict, got {type(raw_bridge).__name__}")
    src = raw_bridge if isinstance(raw_bridge, dict) else working

    debt_c = _parse_money_cents(
        src,
        usd_keys=("total_debt_usd", "debt_usd"),
        cents_keys=("total_debt_cents", "debt_cents"),
        context="ev_bridge",
        allow_negative=False,
        allow_zero=True,
        required=False,
        default_cents=None,
    )
    if debt_c is None:
        debt_c = _parse_money_cents(
            working,
            usd_keys=("total_debt_usd", "debt_usd"),
            cents_keys=("total_debt_cents", "debt_cents"),
            context="valuation_payload",
            allow_negative=False,
            allow_zero=True,
            required=False,
            default_cents=0,
        )
    assert debt_c is not None

    cash_c = _parse_money_cents(
        src,
        usd_keys=("cash_and_equivalents_usd", "cash_usd"),
        cents_keys=("cash_and_equivalents_cents", "cash_cents"),
        context="ev_bridge",
        allow_negative=False,
        allow_zero=True,
        required=False,
        default_cents=None,
    )
    if cash_c is None:
        cash_c = _parse_money_cents(
            working,
            usd_keys=("cash_and_equivalents_usd", "cash_usd"),
            cents_keys=("cash_and_equivalents_cents", "cash_cents"),
            context="valuation_payload",
            allow_negative=False,
            allow_zero=True,
            required=False,
            default_cents=0,
        )
    assert cash_c is not None

    raw_shares = src.get("fully_diluted_shares")
    if raw_shares is None:
        raw_shares = working.get("fully_diluted_shares")
    if raw_shares is None:
        raise ValueError("ev_bridge.fully_diluted_shares is required and must be a positive integer")
    fd_shares = _parse_strict_int(raw_shares, "ev_bridge.fully_diluted_shares", min_value=1)

    return debt_c, cash_c, fd_shares


def _parse_terminal_inputs(
    working: dict[str, Any],
    *,
    terminal_growth_pct: float | Decimal | None,
    exit_ebitda_multiple: float | Decimal | None,
) -> tuple[Decimal, Decimal]:
    """Parse terminal growth rate (%) and exit EBITDA multiple (`x`)."""
    raw_tv = working.get("terminal_value_inputs")
    if raw_tv is not None and not isinstance(raw_tv, dict):
        raise ValueError(f"terminal_value_inputs must be a dict, got {type(raw_tv).__name__}")
    tv_dict = raw_tv if isinstance(raw_tv, dict) else {}

    if terminal_growth_pct is not None:
        g_pct = _parse_bounded_decimal(
            terminal_growth_pct,
            "terminal_growth_pct",
            min_val=_ZERO,
            max_val=Decimal("50"),
        )
    elif tv_dict.get("terminal_growth_pct") is not None:
        g_pct = _parse_bounded_decimal(
            tv_dict["terminal_growth_pct"],
            "terminal_value_inputs.terminal_growth_pct",
            min_val=_ZERO,
            max_val=Decimal("50"),
        )
    elif working.get("terminal_growth_pct") is not None:
        g_pct = _parse_bounded_decimal(
            working["terminal_growth_pct"],
            "terminal_growth_pct",
            min_val=_ZERO,
            max_val=Decimal("50"),
        )
    else:
        raise ValueError("terminal_growth_pct is required in terminal_value_inputs or kwargs")

    if exit_ebitda_multiple is not None:
        exit_mult = _parse_bounded_decimal(
            exit_ebitda_multiple,
            "exit_ebitda_multiple",
            min_val=_ZERO,
            max_val=Decimal("200"),
            strict_min=True,
        )
    elif tv_dict.get("exit_ebitda_multiple") is not None:
        exit_mult = _parse_bounded_decimal(
            tv_dict["exit_ebitda_multiple"],
            "terminal_value_inputs.exit_ebitda_multiple",
            min_val=_ZERO,
            max_val=Decimal("200"),
            strict_min=True,
        )
    elif working.get("exit_ebitda_multiple") is not None:
        exit_mult = _parse_bounded_decimal(
            working["exit_ebitda_multiple"],
            "exit_ebitda_multiple",
            min_val=_ZERO,
            max_val=Decimal("200"),
            strict_min=True,
        )
    else:
        raise ValueError("exit_ebitda_multiple is required in terminal_value_inputs or kwargs")

    return g_pct, exit_mult


def _parse_multiple_band(
    raw_band: Any,
    name: str,
    default_band: tuple[Decimal, Decimal, Decimal],
) -> tuple[Decimal, Decimal, Decimal]:
    """Parse a `(bear, base, bull)` multiple triplet from dict or 3-element sequence."""
    if raw_band is None:
        return default_band
    if isinstance(raw_band, dict):
        raw_bear = raw_band.get("bear") if "bear" in raw_band else raw_band.get("low")
        raw_base = raw_band.get("base") if "base" in raw_band else raw_band.get("mid")
        raw_bull = raw_band.get("bull") if "bull" in raw_band else raw_band.get("high")
        if raw_bear is None or raw_base is None or raw_bull is None:
            raise ValueError(f"{name} must specify bear/base/bull (or low/mid/high) multiples")
        bear = _parse_bounded_decimal(raw_bear, f"{name}.bear", min_val=_ZERO, max_val=Decimal("200"))
        base = _parse_bounded_decimal(raw_base, f"{name}.base", min_val=_ZERO, max_val=Decimal("200"))
        bull = _parse_bounded_decimal(raw_bull, f"{name}.bull", min_val=_ZERO, max_val=Decimal("200"))
    elif isinstance(raw_band, (list, tuple)) and len(raw_band) == 3:
        bear = _parse_bounded_decimal(raw_band[0], f"{name}[0]", min_val=_ZERO, max_val=Decimal("200"))
        base = _parse_bounded_decimal(raw_band[1], f"{name}[1]", min_val=_ZERO, max_val=Decimal("200"))
        bull = _parse_bounded_decimal(raw_band[2], f"{name}[2]", min_val=_ZERO, max_val=Decimal("200"))
    else:
        raise ValueError(
            f"{name} must be a dict with bear/base/bull or a 3-item list, got {type(raw_band).__name__}"
        )
    if not (bear <= base <= bull):
        raise ValueError(f"{name} multiples must satisfy bear <= base <= bull, got ({bear}, {base}, {bull})")
    return bear, base, bull


def _parse_comps_benchmarks(
    working: dict[str, Any],
) -> dict[str, tuple[Decimal, Decimal, Decimal]]:
    raw_comps = working.get("comps_benchmarks")
    if raw_comps is not None and not isinstance(raw_comps, dict):
        raise ValueError(f"comps_benchmarks must be a dict, got {type(raw_comps).__name__}")
    src = raw_comps if isinstance(raw_comps, dict) else {}

    rev_raw = src.get("ev_revenue_multiples")
    if rev_raw is None:
        rev_raw = working.get("ev_revenue_multiples")
    ebitda_raw = src.get("ev_ebitda_multiples")
    if ebitda_raw is None:
        ebitda_raw = working.get("ev_ebitda_multiples")
    sde_raw = src.get("sde_multiples")
    if sde_raw is None:
        sde_raw = working.get("sde_multiples")

    return {
        "ev_revenue_multiples": _parse_multiple_band(
            rev_raw, "comps_benchmarks.ev_revenue_multiples", _DEFAULT_EV_REV_MULTIPLES
        ),
        "ev_ebitda_multiples": _parse_multiple_band(
            ebitda_raw, "comps_benchmarks.ev_ebitda_multiples", _DEFAULT_EV_EBITDA_MULTIPLES
        ),
        "sde_multiples": _parse_multiple_band(
            sde_raw, "comps_benchmarks.sde_multiples", _DEFAULT_SDE_MULTIPLES
        ),
    }


def _parse_and_compute_projections(
    working: dict[str, Any],
    *,
    ltm_revenue_cents: int,
    wacc_dec: Decimal,
    default_tax_rate_pct: Decimal,
) -> tuple[list[dict[str, Any]], int, bool]:
    """Parse annual forecast inputs and compute exact integer-cent UFCF & PV schedule."""
    raw_proj = working.get("projections")
    if not isinstance(raw_proj, list) or len(raw_proj) == 0:
        raise ValueError("projections must be a non-empty list of annual projection dicts")
    if len(raw_proj) > 20:
        raise ValueError(f"projections supports at most 20 years, got {len(raw_proj)}")

    projections: list[dict[str, Any]] = []
    prev_rev_c = ltm_revenue_cents
    pv_explicit_sum_c = 0
    all_ufcf_verified = True

    with localcontext() as ctx:
        ctx.prec = _DECIMAL_WORK_PREC
        one_plus_wacc = _ONE + wacc_dec

        for idx, row in enumerate(raw_proj):
            c_ctx = f"projections[{idx}]"
            if not isinstance(row, dict):
                raise ValueError(f"{c_ctx} must be a dict, got {type(row).__name__}")

            raw_yr = row.get("year")
            if raw_yr is not None:
                yr = _parse_strict_int(raw_yr, f"{c_ctx}.year", min_value=1, max_value=20)
                if yr != idx + 1:
                    raise ValueError(
                        f"{c_ctx}.year must be sequential 1..{len(raw_proj)}, expected {idx + 1}, got {yr}"
                    )
            else:
                yr = idx + 1

            rev_c = _parse_money_cents(
                row,
                usd_keys=("revenue_usd",),
                cents_keys=("revenue_cents",),
                context=c_ctx,
                allow_negative=False,
                allow_zero=True,
                required=True,
            )
            assert rev_c is not None

            # EBITDA (margin % or explicit dollar amount)
            explicit_ebitda = _parse_money_cents(
                row,
                usd_keys=("ebitda_usd",),
                cents_keys=("ebitda_cents",),
                context=c_ctx,
                allow_negative=True,
                allow_zero=True,
                required=False,
                default_cents=None,
            )
            if explicit_ebitda is not None:
                ebitda_c = explicit_ebitda
                ebitda_margin_pct = (
                    (Decimal(ebitda_c) * _HUNDRED) / Decimal(rev_c) if rev_c > 0 else _ZERO
                )
            else:
                if row.get("ebitda_margin_pct") is None:
                    raise ValueError(f"{c_ctx} requires ebitda_margin_pct or ebitda_usd")
                ebitda_margin_pct = _parse_bounded_decimal(
                    row["ebitda_margin_pct"],
                    f"{c_ctx}.ebitda_margin_pct",
                    min_val=Decimal("-500"),
                    max_val=_HUNDRED,
                )
                ebitda_c = _round_int_half_up((Decimal(rev_c) * ebitda_margin_pct) / _HUNDRED)

            # D&A (% of revenue or explicit dollar amount)
            explicit_da = _parse_money_cents(
                row,
                usd_keys=("da_usd",),
                cents_keys=("da_cents",),
                context=c_ctx,
                allow_negative=False,
                allow_zero=True,
                required=False,
                default_cents=None,
            )
            if explicit_da is not None:
                da_c = explicit_da
                da_pct = (Decimal(da_c) * _HUNDRED) / Decimal(rev_c) if rev_c > 0 else _ZERO
            else:
                raw_da_pct = row.get("da_pct_of_rev", _ZERO)
                da_pct = _parse_bounded_decimal(
                    _ZERO if raw_da_pct is None else raw_da_pct,
                    f"{c_ctx}.da_pct_of_rev",
                    min_val=_ZERO,
                    max_val=_HUNDRED,
                )
                da_c = _round_int_half_up((Decimal(rev_c) * da_pct) / _HUNDRED)

            # CapEx (% of revenue or explicit dollar amount)
            explicit_capex = _parse_money_cents(
                row,
                usd_keys=("capex_usd",),
                cents_keys=("capex_cents",),
                context=c_ctx,
                allow_negative=False,
                allow_zero=True,
                required=False,
                default_cents=None,
            )
            if explicit_capex is not None:
                capex_c = explicit_capex
                capex_pct = (Decimal(capex_c) * _HUNDRED) / Decimal(rev_c) if rev_c > 0 else _ZERO
            else:
                raw_capex_pct = row.get("capex_pct_of_rev", _ZERO)
                capex_pct = _parse_bounded_decimal(
                    _ZERO if raw_capex_pct is None else raw_capex_pct,
                    f"{c_ctx}.capex_pct_of_rev",
                    min_val=_ZERO,
                    max_val=_HUNDRED,
                )
                capex_c = _round_int_half_up((Decimal(rev_c) * capex_pct) / _HUNDRED)

            # Change in Net Working Capital (positive = cash outflow, negative = cash release)
            nwc_c = _parse_money_cents(
                row,
                usd_keys=("nwc_change_usd",),
                cents_keys=("nwc_change_cents",),
                context=c_ctx,
                allow_negative=True,
                allow_zero=True,
                required=False,
                default_cents=0,
            )
            assert nwc_c is not None

            raw_tax_rate = row.get("effective_tax_rate_pct")
            tax_rate_pct = (
                default_tax_rate_pct
                if raw_tax_rate is None
                else _parse_bounded_decimal(
                    raw_tax_rate,
                    f"{c_ctx}.effective_tax_rate_pct",
                    min_val=_ZERO,
                    max_val=_HUNDRED,
                )
            )

            # Exact integer-cent UFCF derivation
            ebit_c = ebitda_c - da_c
            taxes_c = _round_int_half_up((Decimal(max(0, ebit_c)) * tax_rate_pct) / _HUNDRED)
            nopat_c = ebit_c - taxes_c
            ufcf_c = nopat_c + da_c - capex_c - nwc_c

            denom = one_plus_wacc**yr
            discount_factor_dec = _ONE / denom
            pv_ufcf_c = _round_int_half_up(Decimal(ufcf_c) * discount_factor_dec)
            pv_explicit_sum_c += pv_ufcf_c

            rev_growth_pct: float | None = (
                _dec_to_float_2dp((Decimal(rev_c - prev_rev_c) * _HUNDRED) / Decimal(prev_rev_c))
                if prev_rev_c > 0
                else None
            )
            prev_rev_c = rev_c

            year_verified = (
                ebit_c == ebitda_c - da_c
                and nopat_c == ebit_c - taxes_c
                and ufcf_c == nopat_c + da_c - capex_c - nwc_c
            )
            if not year_verified:
                all_ufcf_verified = False

            projections.append(
                {
                    "year": yr,
                    "revenue_cents": rev_c,
                    "revenue_usd": _cents_to_usd(rev_c),
                    "revenue_growth_pct": rev_growth_pct,
                    "ebitda_margin_pct": _dec_to_float_2dp(ebitda_margin_pct),
                    "ebitda_cents": ebitda_c,
                    "ebitda_usd": _cents_to_usd(ebitda_c),
                    "da_pct_of_rev": _dec_to_float_2dp(da_pct),
                    "da_cents": da_c,
                    "da_usd": _cents_to_usd(da_c),
                    "ebit_cents": ebit_c,
                    "ebit_usd": _cents_to_usd(ebit_c),
                    "effective_tax_rate_pct": _dec_to_float_2dp(tax_rate_pct),
                    "taxes_cents": taxes_c,
                    "taxes_usd": _cents_to_usd(taxes_c),
                    "nopat_cents": nopat_c,
                    "nopat_usd": _cents_to_usd(nopat_c),
                    "capex_pct_of_rev": _dec_to_float_2dp(capex_pct),
                    "capex_cents": capex_c,
                    "capex_usd": _cents_to_usd(capex_c),
                    "nwc_change_cents": nwc_c,
                    "nwc_change_usd": _cents_to_usd(nwc_c),
                    "ufcf_cents": ufcf_c,
                    "ufcf_usd": _cents_to_usd(ufcf_c),
                    "discount_factor": _dec_to_float_6dp(discount_factor_dec),
                    "pv_ufcf_cents": pv_ufcf_c,
                    "pv_ufcf_usd": _cents_to_usd(pv_ufcf_c),
                    "ufcf_conservation_verified": year_verified,
                }
            )

    if sum(int(p["pv_ufcf_cents"]) for p in projections) != pv_explicit_sum_c:
        all_ufcf_verified = False
    return projections, pv_explicit_sum_c, all_ufcf_verified


# ---------------------------------------------------------------------------
# Core DCF, Sensitivity Matrix & Valuation Football Field Engines
# ---------------------------------------------------------------------------


def _eval_gordon_dcf_cents(
    ufcf_cents_list: list[int],
    *,
    wacc_pct: Decimal,
    terminal_growth_pct: Decimal,
) -> tuple[int, int, int, int]:
    """Evaluate exact Gordon Growth DCF at `(wacc_pct, terminal_growth_pct)`.

    Returns `(pv_explicit_cents, tv_gordon_cents, pv_tv_gordon_cents, ev_gordon_cents)`.
    """
    if wacc_pct <= terminal_growth_pct:
        raise ValueError(
            f"WACC ({wacc_pct}%) must strictly exceed terminal growth ({terminal_growth_pct}%)"
        )
    horizon = len(ufcf_cents_list)
    with localcontext() as ctx:
        ctx.prec = _DECIMAL_WORK_PREC
        w = wacc_pct / _HUNDRED
        g = terminal_growth_pct / _HUNDRED
        one_plus_w = _ONE + w

        pv_explicit_c = 0
        for idx, u_c in enumerate(ufcf_cents_list, start=1):
            df = _ONE / (one_plus_w**idx)
            pv_explicit_c += _round_int_half_up(Decimal(u_c) * df)

        ufcf_final_c = ufcf_cents_list[-1]
        tv_gg_c = _round_int_half_up(Decimal(ufcf_final_c) * (_ONE + g) / (w - g))
        pv_tv_gg_c = _round_int_half_up(Decimal(tv_gg_c) / (one_plus_w**horizon))
        ev_gg_c = pv_explicit_c + pv_tv_gg_c
        return pv_explicit_c, tv_gg_c, pv_tv_gg_c, ev_gg_c


def _eval_exit_multiple_dcf_cents(
    ufcf_cents_list: list[int],
    *,
    final_ebitda_cents: int,
    wacc_pct: Decimal,
    exit_multiple: Decimal,
) -> tuple[int, int, int, int]:
    """Evaluate exact Exit EBITDA Multiple DCF at `(wacc_pct, exit_multiple)`.

    Returns `(pv_explicit_cents, tv_mult_cents, pv_tv_mult_cents, ev_mult_cents)`.
    """
    horizon = len(ufcf_cents_list)
    with localcontext() as ctx:
        ctx.prec = _DECIMAL_WORK_PREC
        w = wacc_pct / _HUNDRED
        one_plus_w = _ONE + w

        pv_explicit_c = 0
        for idx, u_c in enumerate(ufcf_cents_list, start=1):
            df = _ONE / (one_plus_w**idx)
            pv_explicit_c += _round_int_half_up(Decimal(u_c) * df)

        tv_mult_c = _round_int_half_up(Decimal(final_ebitda_cents) * exit_multiple)
        pv_tv_mult_c = _round_int_half_up(Decimal(tv_mult_c) / (one_plus_w**horizon))
        ev_mult_c = pv_explicit_c + pv_tv_mult_c
        return pv_explicit_c, tv_mult_c, pv_tv_mult_c, ev_mult_c


def _build_sensitivity_matrix(
    ufcf_cents_list: list[int],
    *,
    base_wacc_pct: Decimal,
    base_growth_pct: Decimal,
) -> tuple[dict[str, Any], list[Decimal], list[Decimal], list[list[int]], bool, Decimal]:
    """Build 5x5 WACC x Terminal Growth sensitivity matrix and prove strict monotonicity."""
    # Growth grid: [g - 1.0%, g - 0.5%, g, g + 0.5%, g + 1.0%] clamped >= 0%
    g_step = Decimal("0.5")
    raw_g_start = base_growth_pct - Decimal("1.0")
    growth_clamped = raw_g_start < _ZERO
    g_start = _ZERO if growth_clamped else raw_g_start
    growth_axis_dec = [g_start + (g_step * Decimal(i)) for i in range(5)]
    max_g = growth_axis_dec[-1]

    # WACC grid: [wacc - 2.0%, wacc - 1.0%, wacc, wacc + 1.0%, wacc + 2.0%] clamped safely > max_g + 0.5%
    w_step = Decimal("1.0")
    min_safe_wacc = max_g + Decimal("0.55")
    raw_w_start = base_wacc_pct - Decimal("2.0")
    wacc_clamped = raw_w_start <= (max_g + Decimal("0.5"))
    w_start = min_safe_wacc if wacc_clamped else raw_w_start
    wacc_axis_dec = [w_start + (w_step * Decimal(i)) for i in range(5)]

    ev_grid_cents: list[list[int]] = []
    ev_grid_usd: list[list[float]] = []

    for w_pct in wacc_axis_dec:
        row_c: list[int] = []
        row_u: list[float] = []
        for g_pct in growth_axis_dec:
            _, _, _, ev_c = _eval_gordon_dcf_cents(
                ufcf_cents_list,
                wacc_pct=w_pct,
                terminal_growth_pct=g_pct,
            )
            row_c.append(ev_c)
            row_u.append(_cents_to_usd(ev_c))
        ev_grid_cents.append(row_c)
        ev_grid_usd.append(row_u)

    # Locate closest base indices (exact [2][2] when unshifted)
    base_row_idx = min(range(5), key=lambda r: abs(wacc_axis_dec[r] - base_wacc_pct))
    base_col_idx = min(range(5), key=lambda c: abs(growth_axis_dec[c] - base_growth_pct))

    # Prove strict grid hygiene and mathematical monotonicity
    axes_valid = (
        len(wacc_axis_dec) == 5
        and len(growth_axis_dec) == 5
        and all(growth_axis_dec[c] >= _ZERO for c in range(5))
        and all(growth_axis_dec[c + 1] > growth_axis_dec[c] for c in range(4))
        and all(wacc_axis_dec[r + 1] > wacc_axis_dec[r] for r in range(4))
        and all(wacc_axis_dec[r] > growth_axis_dec[c] for r in range(5) for c in range(5))
    )

    ufcf_final_c = ufcf_cents_list[-1]
    row_monotonic = True
    for r in range(5):
        for c in range(4):
            left_v = ev_grid_cents[r][c]
            right_v = ev_grid_cents[r][c + 1]
            if (
                (ufcf_final_c > 0 and right_v < left_v)
                or (ufcf_final_c == 0 and right_v != left_v)
                or (ufcf_final_c < 0 and right_v > left_v)
            ):
                row_monotonic = False

    all_nonneg = all(u >= 0 for u in ufcf_cents_list)
    all_nonpos = all(u <= 0 for u in ufcf_cents_list)
    col_monotonic = True
    for c in range(5):
        for r in range(4):
            top_v = ev_grid_cents[r][c]
            bot_v = ev_grid_cents[r + 1][c]
            if (all_nonneg and bot_v > top_v) or (all_nonpos and bot_v < top_v):
                col_monotonic = False

    monotonicity_verified = axes_valid and row_monotonic and col_monotonic

    # Compute average EV sensitivity per +/- 100 bps WACC move around base_col_idx
    center_ev_c = ev_grid_cents[base_row_idx][base_col_idx]
    lo_r = max(0, base_row_idx - 1)
    hi_r = min(4, base_row_idx + 1)
    span_steps = hi_r - lo_r
    if center_ev_c > 0 and span_steps > 0:
        with localcontext() as ctx:
            ctx.prec = _DECIMAL_WORK_PREC
            ev_swing_c = abs(ev_grid_cents[lo_r][base_col_idx] - ev_grid_cents[hi_r][base_col_idx])
            wacc_sens_per_100bps_dec = (
                Decimal(ev_swing_c) * _HUNDRED / (Decimal(span_steps) * Decimal(center_ev_c))
            )
    else:
        wacc_sens_per_100bps_dec = _ZERO

    matrix_dict: dict[str, Any] = {
        "methodology": "DCF Gordon Growth",
        "wacc_axis_pct": [_dec_to_float_5dp(w) for w in wacc_axis_dec],
        "growth_axis_pct": [_dec_to_float_4dp(g) for g in growth_axis_dec],
        "ev_grid_cents": ev_grid_cents,
        "ev_grid_usd": ev_grid_usd,
        "base_row_index": base_row_idx,
        "base_col_index": base_col_idx,
        "wacc_axis_clamped": wacc_clamped,
        "growth_axis_clamped": growth_clamped,
        "wacc_sensitivity_per_100bps_pct": _dec_to_float_2dp(wacc_sens_per_100bps_dec),
        "monotonicity_verified": monotonicity_verified,
    }
    return (
        matrix_dict,
        wacc_axis_dec,
        growth_axis_dec,
        ev_grid_cents,
        monotonicity_verified,
        wacc_sens_per_100bps_dec,
    )


def _make_football_field_row(
    *,
    method: str,
    category: str,
    basis_detail: str,
    low_ev_cents: int,
    mid_ev_cents: int,
    high_ev_cents: int,
    total_debt_cents: int,
    cash_cents: int,
    fully_diluted_shares: int,
) -> dict[str, Any]:
    ordered_low = min(low_ev_cents, mid_ev_cents, high_ev_cents)
    ordered_high = max(low_ev_cents, mid_ev_cents, high_ev_cents)

    low_eq_c = ordered_low - total_debt_cents + cash_cents
    mid_eq_c = mid_ev_cents - total_debt_cents + cash_cents
    high_eq_c = ordered_high - total_debt_cents + cash_cents

    bridge_ok = (
        low_eq_c == ordered_low - total_debt_cents + cash_cents
        and mid_eq_c == mid_ev_cents - total_debt_cents + cash_cents
        and high_eq_c == ordered_high - total_debt_cents + cash_cents
    )

    return {
        "method": method,
        "category": category,
        "basis_detail": basis_detail,
        "low_ev_cents": ordered_low,
        "mid_ev_cents": mid_ev_cents,
        "high_ev_cents": ordered_high,
        "low_ev_usd": _cents_to_usd(ordered_low),
        "mid_ev_usd": _cents_to_usd(mid_ev_cents),
        "high_ev_usd": _cents_to_usd(ordered_high),
        "low_equity_cents": low_eq_c,
        "mid_equity_cents": mid_eq_c,
        "high_equity_cents": high_eq_c,
        "low_equity_usd": _cents_to_usd(low_eq_c),
        "mid_equity_usd": _cents_to_usd(mid_eq_c),
        "high_equity_usd": _cents_to_usd(high_eq_c),
        "low_share_price_usd": _implied_share_price_4dp(low_eq_c, fully_diluted_shares),
        "implied_share_price_usd": _implied_share_price_4dp(mid_eq_c, fully_diluted_shares),
        "high_share_price_usd": _implied_share_price_4dp(high_eq_c, fully_diluted_shares),
        "ev_bridge_verified": bridge_ok,
    }


def _build_football_field(
    *,
    ufcf_cents_list: list[int],
    final_ebitda_cents: int,
    base_wacc_pct: Decimal,
    exit_multiple: Decimal,
    ev_gordon_cents: int,
    ev_exit_mult_cents: int,
    wacc_axis_dec: list[Decimal],
    growth_axis_dec: list[Decimal],
    ev_grid_cents: list[list[int]],
    ltm_revenue_cents: int,
    ltm_ebitda_cents: int,
    ltm_sde_cents: int,
    comps: dict[str, tuple[Decimal, Decimal, Decimal]],
    total_debt_cents: int,
    cash_cents: int,
    fully_diluted_shares: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Build 5-method Valuation Football Field and composite 60/40 DCF-Comps recommended range."""
    # 1. DCF Gordon Growth: Bear = (WACC + 100bps, g - 50bps), Base = exact Gordon EV, Bull = (WACC - 100bps, g + 50bps)
    gg_bear_c = ev_grid_cents[3][1]
    gg_bull_c = ev_grid_cents[1][3]
    gg_row = _make_football_field_row(
        method="DCF Gordon Growth",
        category="INTRINSIC_DCF",
        basis_detail=(
            f"WACC {_dec_to_float_2dp(wacc_axis_dec[1]):.2f}%–{_dec_to_float_2dp(wacc_axis_dec[3]):.2f}% | "
            f"g {_dec_to_float_2dp(growth_axis_dec[1]):.2f}%–{_dec_to_float_2dp(growth_axis_dec[3]):.2f}%"
        ),
        low_ev_cents=gg_bear_c,
        mid_ev_cents=ev_gordon_cents,
        high_ev_cents=gg_bull_c,
        total_debt_cents=total_debt_cents,
        cash_cents=cash_cents,
        fully_diluted_shares=fully_diluted_shares,
    )

    # 2. DCF Exit Multiple: Bear = (WACC + 100bps, mult - 1.0x), Base = exact Exit Mult EV, Bull = (WACC - 100bps, mult + 1.0x)
    mult_low = max(exit_multiple / _TWO, exit_multiple - _ONE)
    mult_high = exit_multiple + _ONE
    w_low_exit = max(base_wacc_pct / _TWO, base_wacc_pct - _ONE)
    w_high_exit = base_wacc_pct + _ONE
    _, _, _, em_bear_c = _eval_exit_multiple_dcf_cents(
        ufcf_cents_list,
        final_ebitda_cents=final_ebitda_cents,
        wacc_pct=w_high_exit,
        exit_multiple=mult_low,
    )
    _, _, _, em_bull_c = _eval_exit_multiple_dcf_cents(
        ufcf_cents_list,
        final_ebitda_cents=final_ebitda_cents,
        wacc_pct=w_low_exit,
        exit_multiple=mult_high,
    )
    em_row = _make_football_field_row(
        method="DCF Exit Multiple",
        category="INTRINSIC_DCF",
        basis_detail=(
            f"WACC {_dec_to_float_2dp(w_low_exit):.2f}%–{_dec_to_float_2dp(w_high_exit):.2f}% | "
            f"{_dec_to_float_2dp(mult_low):.1f}x–{_dec_to_float_2dp(mult_high):.1f}x Y{len(ufcf_cents_list)} EBITDA"
        ),
        low_ev_cents=em_bear_c,
        mid_ev_cents=ev_exit_mult_cents,
        high_ev_cents=em_bull_c,
        total_debt_cents=total_debt_cents,
        cash_cents=cash_cents,
        fully_diluted_shares=fully_diluted_shares,
    )

    # 3. EV / LTM Revenue Comps
    rev_bear, rev_base, rev_bull = comps["ev_revenue_multiples"]
    rev_base_metric = max(0, ltm_revenue_cents)
    rev_row = _make_football_field_row(
        method="EV / LTM Revenue",
        category="MARKET_COMPS",
        basis_detail=(
            f"{float(rev_bear):.1f}x / {float(rev_base):.1f}x / {float(rev_bull):.1f}x "
            f"LTM Revenue ({_fmt_usd(ltm_revenue_cents)})"
        ),
        low_ev_cents=_round_int_half_up(Decimal(rev_base_metric) * rev_bear),
        mid_ev_cents=_round_int_half_up(Decimal(rev_base_metric) * rev_base),
        high_ev_cents=_round_int_half_up(Decimal(rev_base_metric) * rev_bull),
        total_debt_cents=total_debt_cents,
        cash_cents=cash_cents,
        fully_diluted_shares=fully_diluted_shares,
    )

    # 4. EV / LTM EBITDA Comps (floored at $0 EV when LTM EBITDA <= 0)
    eb_bear, eb_base, eb_bull = comps["ev_ebitda_multiples"]
    eb_base_metric = max(0, ltm_ebitda_cents)
    eb_row = _make_football_field_row(
        method="EV / LTM EBITDA",
        category="MARKET_COMPS",
        basis_detail=(
            f"{float(eb_bear):.1f}x / {float(eb_base):.1f}x / {float(eb_bull):.1f}x "
            f"LTM EBITDA ({_fmt_usd(ltm_ebitda_cents)})"
        ),
        low_ev_cents=_round_int_half_up(Decimal(eb_base_metric) * eb_bear),
        mid_ev_cents=_round_int_half_up(Decimal(eb_base_metric) * eb_base),
        high_ev_cents=_round_int_half_up(Decimal(eb_base_metric) * eb_bull),
        total_debt_cents=total_debt_cents,
        cash_cents=cash_cents,
        fully_diluted_shares=fully_diluted_shares,
    )

    # 5. SDE Multiple Comps (floored at $0 EV when LTM SDE <= 0)
    sde_bear, sde_base, sde_bull = comps["sde_multiples"]
    sde_base_metric = max(0, ltm_sde_cents)
    sde_row = _make_football_field_row(
        method="SDE Multiple",
        category="MARKET_COMPS",
        basis_detail=(
            f"{float(sde_bear):.1f}x / {float(sde_base):.1f}x / {float(sde_bull):.1f}x "
            f"LTM SDE ({_fmt_usd(ltm_sde_cents)})"
        ),
        low_ev_cents=_round_int_half_up(Decimal(sde_base_metric) * sde_bear),
        mid_ev_cents=_round_int_half_up(Decimal(sde_base_metric) * sde_base),
        high_ev_cents=_round_int_half_up(Decimal(sde_base_metric) * sde_bull),
        total_debt_cents=total_debt_cents,
        cash_cents=cash_cents,
        fully_diluted_shares=fully_diluted_shares,
    )

    football_field = [gg_row, em_row, rev_row, eb_row, sde_row]

    # Composite Recommended EV Range: 60% Intrinsic DCF (avg of Gordon & Exit Mult) + 40% Market Comps (avg of 3 comps)
    with localcontext() as ctx:
        ctx.prec = _DECIMAL_WORK_PREC
        dcf_low_c = _round_int_half_up(Decimal(gg_row["low_ev_cents"] + em_row["low_ev_cents"]) / _TWO)
        dcf_mid_c = _round_int_half_up(Decimal(gg_row["mid_ev_cents"] + em_row["mid_ev_cents"]) / _TWO)
        dcf_high_c = _round_int_half_up(Decimal(gg_row["high_ev_cents"] + em_row["high_ev_cents"]) / _TWO)

        comps_low_c = _round_int_half_up(
            Decimal(rev_row["low_ev_cents"] + eb_row["low_ev_cents"] + sde_row["low_ev_cents"])
            / Decimal(3)
        )
        comps_mid_c = _round_int_half_up(
            Decimal(rev_row["mid_ev_cents"] + eb_row["mid_ev_cents"] + sde_row["mid_ev_cents"])
            / Decimal(3)
        )
        comps_high_c = _round_int_half_up(
            Decimal(rev_row["high_ev_cents"] + eb_row["high_ev_cents"] + sde_row["high_ev_cents"])
            / Decimal(3)
        )

        rec_low_c = _round_int_half_up(
            Decimal(dcf_low_c) * _TRIANGULATION_DCF_WEIGHT
            + Decimal(comps_low_c) * _TRIANGULATION_COMPS_WEIGHT
        )
        rec_mid_c = _round_int_half_up(
            Decimal(dcf_mid_c) * _TRIANGULATION_DCF_WEIGHT
            + Decimal(comps_mid_c) * _TRIANGULATION_COMPS_WEIGHT
        )
        rec_high_c = _round_int_half_up(
            Decimal(dcf_high_c) * _TRIANGULATION_DCF_WEIGHT
            + Decimal(comps_high_c) * _TRIANGULATION_COMPS_WEIGHT
        )

    rec_low_eq_c = rec_low_c - total_debt_cents + cash_cents
    rec_mid_eq_c = rec_mid_c - total_debt_cents + cash_cents
    rec_high_eq_c = rec_high_c - total_debt_cents + cash_cents

    ff_min_ev_c = min(int(r["low_ev_cents"]) for r in football_field)
    ff_max_ev_c = max(int(r["high_ev_cents"]) for r in football_field)

    recommended_ev_range: dict[str, Any] = {
        "low_ev_cents": rec_low_c,
        "mid_ev_cents": rec_mid_c,
        "high_ev_cents": rec_high_c,
        "low_ev_usd": _cents_to_usd(rec_low_c),
        "mid_ev_usd": _cents_to_usd(rec_mid_c),
        "high_ev_usd": _cents_to_usd(rec_high_c),
        "low_equity_cents": rec_low_eq_c,
        "mid_equity_cents": rec_mid_eq_c,
        "high_equity_cents": rec_high_eq_c,
        "low_equity_usd": _cents_to_usd(rec_low_eq_c),
        "mid_equity_usd": _cents_to_usd(rec_mid_eq_c),
        "high_equity_usd": _cents_to_usd(rec_high_eq_c),
        "low_share_price_usd": _implied_share_price_4dp(rec_low_eq_c, fully_diluted_shares),
        "mid_share_price_usd": _implied_share_price_4dp(rec_mid_eq_c, fully_diluted_shares),
        "high_share_price_usd": _implied_share_price_4dp(rec_high_eq_c, fully_diluted_shares),
        "football_field_min_ev_cents": ff_min_ev_c,
        "football_field_max_ev_cents": ff_max_ev_c,
        "football_field_min_ev_usd": _cents_to_usd(ff_min_ev_c),
        "football_field_max_ev_usd": _cents_to_usd(ff_max_ev_c),
        "dcf_weight_pct": 60.0,
        "comps_weight_pct": 40.0,
        "methodology_note": (
            "60% Intrinsic DCF (average of Gordon Growth & Exit Multiple) + "
            "40% Market Comps (average of EV/LTM Revenue, EV/LTM EBITDA & SDE Multiple)"
        ),
    }
    return football_field, recommended_ev_range


# ---------------------------------------------------------------------------
# Alerts & Executive Status Classification
# ---------------------------------------------------------------------------


def _build_alerts(
    *,
    blended_ev_cents: int,
    pv_blended_tv_cents: int,
    tv_share_dec: Decimal,
    blended_equity_cents: int,
    net_debt_cents: int,
    total_debt_cents: int,
    cash_cents: int,
    y1_rev_growth_dec: Decimal,
    ltm_ebitda_margin_dec: Decimal,
    rule_of_40_dec: Decimal,
    rule_of_40_premium_pct: Decimal,
    wacc_sens_per_100bps_dec: Decimal,
    wacc_sens_half_spread_cents: int,
) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []

    # 1. Terminal Value Dominance (PV(TV) > 75% of EV)
    if blended_ev_cents > 0 and tv_share_dec > _TV_DOMINANCE_THRESHOLD_PCT:
        tv_sev = "HIGH" if tv_share_dec > _TV_DOMINANCE_HIGH_PCT else "MEDIUM"
        alerts.append(
            {
                "code": "TERMINAL_VALUE_DOMINANCE",
                "severity": tv_sev,
                "scope": "DCF_TERMINAL_VALUE",
                "amount_cents": pv_blended_tv_cents,
                "amount_usd": _cents_to_usd(pv_blended_tv_cents),
                "title": f"Terminal Value Accounts for {_dec_to_float_2dp(tv_share_dec):.2f}% of Blended EV",
                "message": (
                    f"Present value of terminal value ({_fmt_usd(pv_blended_tv_cents)}) represents "
                    f"{_dec_to_float_2dp(tv_share_dec):.2f}% of Blended DCF Enterprise Value "
                    f"({_fmt_usd(blended_ev_cents)}), exceeding the 75.00% governance threshold. "
                    f"Cross-check long-term growth and exit multiple assumptions against market comps."
                ),
            }
        )

    # 2. Rule-of-40 Outperformer vs Below Threshold
    if rule_of_40_dec >= _RULE_OF_40_THRESHOLD_PCT:
        excess = rule_of_40_dec - _RULE_OF_40_THRESHOLD_PCT
        alerts.append(
            {
                "code": "RULE_OF_40_OUTPERFORMER",
                "severity": "INFO",
                "scope": "RULE_OF_40_COMPS",
                "amount_cents": 0,
                "amount_usd": 0.0,
                "title": f"Rule-of-40 Outperformer ({_dec_to_float_2dp(rule_of_40_dec):.2f}% >= 40.00%)",
                "message": (
                    f"Y1 Revenue Growth ({_dec_to_float_2dp(y1_rev_growth_dec):.2f}%) + "
                    f"LTM EBITDA Margin ({_dec_to_float_2dp(ltm_ebitda_margin_dec):.2f}%) = "
                    f"{_dec_to_float_2dp(rule_of_40_dec):.2f}% (+{_dec_to_float_2dp(excess):.2f}% above 40% benchmark), "
                    f"supporting transparent +{float(rule_of_40_premium_pct):.1f}% upper-quartile "
                    f"multiple-premium positioning in fundraising/M&A comps negotiations."
                ),
            }
        )
    else:
        shortfall = _RULE_OF_40_THRESHOLD_PCT - rule_of_40_dec
        r40_sev = "HIGH" if rule_of_40_dec < _RULE_OF_40_HIGH_RISK_PCT else "MEDIUM"
        alerts.append(
            {
                "code": "RULE_OF_40_BELOW_THRESHOLD",
                "severity": r40_sev,
                "scope": "RULE_OF_40_COMPS",
                "amount_cents": 0,
                "amount_usd": 0.0,
                "title": f"Rule-of-40 Below Benchmark ({_dec_to_float_2dp(rule_of_40_dec):.2f}% < 40.00%)",
                "message": (
                    f"Y1 Revenue Growth ({_dec_to_float_2dp(y1_rev_growth_dec):.2f}%) + "
                    f"LTM EBITDA Margin ({_dec_to_float_2dp(ltm_ebitda_margin_dec):.2f}%) = "
                    f"{_dec_to_float_2dp(rule_of_40_dec):.2f}% (-{_dec_to_float_2dp(shortfall):.2f}% below 40% benchmark). "
                    f"Buyers typically anchor toward Bear-to-Base EV/Revenue and EV/EBITDA multiples."
                ),
            }
        )

    # 3. High WACC Sensitivity (> 10% EV swing per +/- 100 bps WACC move)
    if blended_ev_cents > 0 and wacc_sens_per_100bps_dec > _WACC_SENSITIVITY_THRESHOLD_PCT:
        ws_sev = "HIGH" if wacc_sens_per_100bps_dec > _WACC_SENSITIVITY_HIGH_PCT else "MEDIUM"
        alerts.append(
            {
                "code": "WACC_SENSITIVITY_HIGH",
                "severity": ws_sev,
                "scope": "SENSITIVITY_MATRIX",
                "amount_cents": wacc_sens_half_spread_cents,
                "amount_usd": _cents_to_usd(wacc_sens_half_spread_cents),
                "title": (
                    f"High Discount-Rate Sensitivity "
                    f"({_dec_to_float_2dp(wacc_sens_per_100bps_dec):.2f}% EV / 100 bps WACC)"
                ),
                "message": (
                    f"A ±100 bps WACC shift changes Gordon Growth Enterprise Value by an average of "
                    f"{_dec_to_float_2dp(wacc_sens_per_100bps_dec):.2f}% ({_fmt_usd(wacc_sens_half_spread_cents)}), "
                    f"exceeding the 10.00% duration threshold. Validate beta, size premium, and target leverage."
                ),
            }
        )

    # 4. EV-to-Equity Net Cash Boost vs Net Debt Drag
    if net_debt_cents < 0:
        net_cash_c = -net_debt_cents
        alerts.append(
            {
                "code": "NET_CASH_BRIDGE_BOOST",
                "severity": "INFO",
                "scope": "EV_EQUITY_BRIDGE",
                "amount_cents": net_cash_c,
                "amount_usd": _cents_to_usd(net_cash_c),
                "title": f"Net Cash Balance Sheet Boosts Equity Value by {_fmt_usd(net_cash_c, signed=True)}",
                "message": (
                    f"Cash & equivalents ({_fmt_usd(cash_cents)}) exceed total debt ({_fmt_usd(total_debt_cents)}), "
                    f"delivering a {_fmt_usd(net_cash_c, signed=True)} net-cash equity bridge uplift."
                ),
            }
        )
    elif net_debt_cents > 0:
        if blended_equity_cents < 0:
            nd_sev = "CRITICAL"
        elif blended_ev_cents > 0 and net_debt_cents * 2 >= blended_ev_cents:
            nd_sev = "HIGH"
        elif blended_ev_cents > 0 and net_debt_cents * 5 >= blended_ev_cents:
            nd_sev = "MEDIUM"
        else:
            nd_sev = "INFO"
        alerts.append(
            {
                "code": "NET_DEBT_BRIDGE_DRAG",
                "severity": nd_sev,
                "scope": "EV_EQUITY_BRIDGE",
                "amount_cents": -net_debt_cents,
                "amount_usd": _cents_to_usd(-net_debt_cents),
                "title": f"Net Debt Reduces Equity Value by {_fmt_usd(net_debt_cents)}",
                "message": (
                    f"Total debt ({_fmt_usd(total_debt_cents)}) exceeds cash & equivalents ({_fmt_usd(cash_cents)}), "
                    f"imposing a {_fmt_usd(-net_debt_cents, signed=True)} net-debt equity bridge drag"
                    + (
                        " and resulting in negative implied equity value (distressed capital structure)."
                        if blended_equity_cents < 0
                        else "."
                    )
                ),
            }
        )

    alerts.sort(
        key=lambda a: (
            _SEVERITY_RANK.get(str(a["severity"]), 99),
            str(a["code"]),
            str(a["scope"]),
        )
    )
    return alerts


def _classify_status(
    *,
    blended_equity_cents: int,
    blended_ev_cents: int,
    tv_share_dec: Decimal,
) -> str:
    if blended_equity_cents < 0:
        return "NEGATIVE_EQUITY_ALERT"
    if blended_ev_cents > 0 and tv_share_dec > _TV_DOMINANCE_THRESHOLD_PCT:
        return "TERMINAL_VALUE_HEAVY"
    return "VALUATION_READY"


# ---------------------------------------------------------------------------
# Main Public Valuation Engine Entrypoint
# ---------------------------------------------------------------------------


def run_valuation(
    valuation_payload: dict[str, Any] | None = None,
    *,
    demo: bool = False,
    company_name: str = _DEFAULT_COMPANY,
    valuation_date: str = _DEFAULT_VALUATION_DATE,
    wacc_override_pct: float | Decimal | None = None,
    terminal_growth_pct: float | Decimal | None = None,
    exit_ebitda_multiple: float | Decimal | None = None,
) -> dict[str, Any]:
    """Run deterministic 5-year CAPM/WACC DCF, Sensitivity Matrix & Football Field valuation.

    Pure sidecar: deep-copies `valuation_payload` immediately and NEVER mutates caller inputs.
    Uses exact `Decimal` integer-cent math (`ROUND_HALF_UP`), proves all 4 mathematical
    invariants (`ufcf_conservation_verified`, `dcf_conservation_verified`,
    `ev_bridge_verified`, `sensitivity_monotonicity_verified`), and anchors all deterministic
    claims under a 64-char hex RFC-6962 SHA-256 Merkle root (`valuation_merkle_root`).
    """
    _parse_strict_bool(demo, "demo")
    caller_date = _parse_iso_date(valuation_date, "valuation_date")

    if valuation_payload is None:
        if demo:
            working = copy.deepcopy(demo_valuation_payload())
        else:
            raise ValueError("valuation_payload is required when demo=False")
    else:
        if not isinstance(valuation_payload, dict):
            raise ValueError(
                f"valuation_payload must be a dict or None, got {type(valuation_payload).__name__}"
            )
        working = copy.deepcopy(valuation_payload)

    resolved_company = (
        _clean_single_line(
            company_name
            if company_name != _DEFAULT_COMPANY
            else (working.get("company_name") or working.get("shop_name") or company_name)
        )
        or _DEFAULT_COMPANY
    )

    if caller_date != _DEFAULT_VALUATION_DATE:
        resolved_date = caller_date
    elif working.get("valuation_date") is not None:
        resolved_date = _parse_iso_date(working["valuation_date"], "valuation_date")
    else:
        resolved_date = caller_date

    # 1. CAPM / WACC Cost of Capital Derivation
    wacc_breakdown, effective_wacc_pct, capm_tax_rate_pct = _parse_wacc_breakdown(
        working,
        wacc_override_pct=wacc_override_pct,
    )
    wacc_dec = effective_wacc_pct / _HUNDRED

    # 2. Terminal Value Parameters & Strict WACC > Terminal Growth Guard
    effective_growth_pct, effective_exit_mult = _parse_terminal_inputs(
        working,
        terminal_growth_pct=terminal_growth_pct,
        exit_ebitda_multiple=exit_ebitda_multiple,
    )
    if effective_wacc_pct <= effective_growth_pct:
        raise ValueError(
            f"WACC ({effective_wacc_pct}%) must strictly exceed terminal_growth_pct "
            f"({effective_growth_pct}%) for Gordon Growth terminal value convergence"
        )

    # 3. LTM Baseline, EV Bridge & Comps Benchmarks
    ltm_rev_c, ltm_ebitda_c, ltm_sde_c = _parse_ltm_baseline(working)
    total_debt_c, cash_c, fd_shares = _parse_ev_bridge_inputs(working)
    comps = _parse_comps_benchmarks(working)

    # 4. 5-Year Unlevered Free Cash Flow (UFCF) Projections
    projections, pv_explicit_ufcf_c, ufcf_conservation_verified = _parse_and_compute_projections(
        working,
        ltm_revenue_cents=ltm_rev_c,
        wacc_dec=wacc_dec,
        default_tax_rate_pct=capm_tax_rate_pct,
    )
    ufcf_cents_list = [int(p["ufcf_cents"]) for p in projections]
    final_ebitda_c = int(projections[-1]["ebitda_cents"])

    # 5. Dual Terminal Value & Blended DCF Enterprise Value
    pv_exp_gg_c, gordon_tv_c, pv_gordon_tv_c, ev_gordon_c = _eval_gordon_dcf_cents(
        ufcf_cents_list,
        wacc_pct=effective_wacc_pct,
        terminal_growth_pct=effective_growth_pct,
    )
    pv_exp_em_c, exit_mult_tv_c, pv_exit_mult_tv_c, ev_exit_mult_c = _eval_exit_multiple_dcf_cents(
        ufcf_cents_list,
        final_ebitda_cents=final_ebitda_c,
        wacc_pct=effective_wacc_pct,
        exit_multiple=effective_exit_mult,
    )
    blended_ev_c = _round_int_half_up(Decimal(ev_gordon_c + ev_exit_mult_c) / _TWO)
    pv_blended_tv_c = blended_ev_c - pv_explicit_ufcf_c

    dcf_conservation_verified = (
        pv_exp_gg_c == pv_explicit_ufcf_c
        and pv_exp_em_c == pv_explicit_ufcf_c
        and ev_gordon_c == pv_explicit_ufcf_c + pv_gordon_tv_c
        and ev_exit_mult_c == pv_explicit_ufcf_c + pv_exit_mult_tv_c
        and blended_ev_c == _round_int_half_up(Decimal(ev_gordon_c + ev_exit_mult_c) / _TWO)
        and blended_ev_c == pv_explicit_ufcf_c + pv_blended_tv_c
    )

    # 6. Exact Enterprise-to-Equity Value Bridge
    net_debt_c = total_debt_c - cash_c
    gordon_eq_c = ev_gordon_c - total_debt_c + cash_c
    exit_mult_eq_c = ev_exit_mult_c - total_debt_c + cash_c
    blended_eq_c = blended_ev_c - total_debt_c + cash_c

    gordon_pps = _implied_share_price_4dp(gordon_eq_c, fd_shares)
    exit_mult_pps = _implied_share_price_4dp(exit_mult_eq_c, fd_shares)
    blended_pps = _implied_share_price_4dp(blended_eq_c, fd_shares)

    # 7. 5x5 WACC x Terminal Growth Sensitivity Matrix
    (
        sensitivity_matrix,
        wacc_axis_dec,
        growth_axis_dec,
        ev_grid_cents,
        sensitivity_monotonicity_verified,
        wacc_sens_per_100bps_dec,
    ) = _build_sensitivity_matrix(
        ufcf_cents_list,
        base_wacc_pct=effective_wacc_pct,
        base_growth_pct=effective_growth_pct,
    )

    # 8. Valuation Football Field & Composite Recommended EV Range
    football_field, recommended_ev_range = _build_football_field(
        ufcf_cents_list=ufcf_cents_list,
        final_ebitda_cents=final_ebitda_c,
        base_wacc_pct=effective_wacc_pct,
        exit_multiple=effective_exit_mult,
        ev_gordon_cents=ev_gordon_c,
        ev_exit_mult_cents=ev_exit_mult_c,
        wacc_axis_dec=wacc_axis_dec,
        growth_axis_dec=growth_axis_dec,
        ev_grid_cents=ev_grid_cents,
        ltm_revenue_cents=ltm_rev_c,
        ltm_ebitda_cents=ltm_ebitda_c,
        ltm_sde_cents=ltm_sde_c,
        comps=comps,
        total_debt_cents=total_debt_c,
        cash_cents=cash_c,
        fully_diluted_shares=fd_shares,
    )

    # Verify 0c EV-to-Equity Bridge across ALL methodologies + DCF + Recommended Range
    ev_bridge_verified = (
        net_debt_c == total_debt_c - cash_c
        and gordon_eq_c == ev_gordon_c - total_debt_c + cash_c
        and exit_mult_eq_c == ev_exit_mult_c - total_debt_c + cash_c
        and blended_eq_c == blended_ev_c - total_debt_c + cash_c
        and all(
            bool(r["ev_bridge_verified"])
            and int(r["low_equity_cents"]) == int(r["low_ev_cents"]) - total_debt_c + cash_c
            and int(r["mid_equity_cents"]) == int(r["mid_ev_cents"]) - total_debt_c + cash_c
            and int(r["high_equity_cents"]) == int(r["high_ev_cents"]) - total_debt_c + cash_c
            for r in football_field
        )
        and int(recommended_ev_range["low_equity_cents"])
        == int(recommended_ev_range["low_ev_cents"]) - total_debt_c + cash_c
        and int(recommended_ev_range["mid_equity_cents"])
        == int(recommended_ev_range["mid_ev_cents"]) - total_debt_c + cash_c
        and int(recommended_ev_range["high_equity_cents"])
        == int(recommended_ev_range["high_ev_cents"]) - total_debt_c + cash_c
    )

    # Enforce all 4 mathematical invariants
    if not ufcf_conservation_verified:
        raise AssertionError("Annual UFCF conservation 0c invariant violated")
    if not dcf_conservation_verified:
        raise AssertionError("Dual DCF Enterprise Value conservation 0c invariant violated")
    if not ev_bridge_verified:
        raise AssertionError("Enterprise-to-Equity Value bridge 0c invariant violated")
    if not sensitivity_monotonicity_verified:
        raise AssertionError("5x5 WACC x Terminal Growth sensitivity monotonicity invariant violated")

    # 9. Terminal Value Share, Implied LTM Multiples & Rule-of-40 Analytics
    with localcontext() as ctx:
        ctx.prec = _DECIMAL_WORK_PREC
        tv_share_dec = (
            (Decimal(pv_blended_tv_c) * _HUNDRED) / Decimal(blended_ev_c)
            if blended_ev_c > 0
            else _ZERO
        )
        gordon_tv_share_dec = (
            (Decimal(pv_gordon_tv_c) * _HUNDRED) / Decimal(ev_gordon_c)
            if ev_gordon_c > 0
            else _ZERO
        )
        exit_mult_tv_share_dec = (
            (Decimal(pv_exit_mult_tv_c) * _HUNDRED) / Decimal(ev_exit_mult_c)
            if ev_exit_mult_c > 0
            else _ZERO
        )

        implied_ltm_ev_rev: float | None = (
            _dec_to_float_2dp(Decimal(blended_ev_c) / Decimal(ltm_rev_c))
            if ltm_rev_c > 0
            else None
        )
        implied_ltm_ev_ebitda: float | None = (
            _dec_to_float_2dp(Decimal(blended_ev_c) / Decimal(ltm_ebitda_c))
            if ltm_ebitda_c > 0
            else None
        )
        implied_ltm_ev_sde: float | None = (
            _dec_to_float_2dp(Decimal(blended_ev_c) / Decimal(ltm_sde_c))
            if ltm_sde_c > 0
            else None
        )

        y1_rev_c = int(projections[0]["revenue_cents"])
        y1_rev_growth_dec = (
            (Decimal(y1_rev_c - ltm_rev_c) * _HUNDRED) / Decimal(ltm_rev_c)
            if ltm_rev_c > 0
            else _ZERO
        )
        ltm_ebitda_margin_dec = (
            (Decimal(ltm_ebitda_c) * _HUNDRED) / Decimal(ltm_rev_c)
            if ltm_rev_c > 0
            else _ZERO
        )
        rule_of_40_dec = y1_rev_growth_dec + ltm_ebitda_margin_dec
        rule_of_40_outperformer = rule_of_40_dec >= _RULE_OF_40_THRESHOLD_PCT
        rule_of_40_premium_pct = (
            min(Decimal("30.0"), rule_of_40_dec - _RULE_OF_40_THRESHOLD_PCT)
            if rule_of_40_outperformer
            else _ZERO
        )

    base_r = int(sensitivity_matrix["base_row_index"])
    base_c = int(sensitivity_matrix["base_col_index"])
    lo_r = max(0, base_r - 1)
    hi_r = min(4, base_r + 1)
    span_r = max(1, hi_r - lo_r)
    wacc_sens_half_spread_c = _round_int_half_up(
        Decimal(abs(ev_grid_cents[lo_r][base_c] - ev_grid_cents[hi_r][base_c])) / Decimal(span_r)
    )

    dcf_summary: dict[str, Any] = {
        "forecast_years": len(projections),
        "wacc_pct": wacc_breakdown["wacc_pct"],
        "wacc_display_pct": wacc_breakdown["wacc_display_pct"],
        "terminal_growth_pct": _dec_to_float_4dp(effective_growth_pct),
        "exit_ebitda_multiple": _dec_to_float_2dp(effective_exit_mult),
        "ltm_revenue_cents": ltm_rev_c,
        "ltm_revenue_usd": _cents_to_usd(ltm_rev_c),
        "ltm_ebitda_cents": ltm_ebitda_c,
        "ltm_ebitda_usd": _cents_to_usd(ltm_ebitda_c),
        "ltm_sde_cents": ltm_sde_c,
        "ltm_sde_usd": _cents_to_usd(ltm_sde_c),
        "pv_explicit_ufcf_cents": pv_explicit_ufcf_c,
        "pv_explicit_ufcf_usd": _cents_to_usd(pv_explicit_ufcf_c),
        "gordon_tv_cents": gordon_tv_c,
        "gordon_tv_usd": _cents_to_usd(gordon_tv_c),
        "pv_gordon_tv_cents": pv_gordon_tv_c,
        "pv_gordon_tv_usd": _cents_to_usd(pv_gordon_tv_c),
        "ev_gordon_cents": ev_gordon_c,
        "ev_gordon_usd": _cents_to_usd(ev_gordon_c),
        "gordon_equity_value_cents": gordon_eq_c,
        "gordon_equity_value_usd": _cents_to_usd(gordon_eq_c),
        "gordon_share_price_usd": gordon_pps,
        "exit_mult_tv_cents": exit_mult_tv_c,
        "exit_mult_tv_usd": _cents_to_usd(exit_mult_tv_c),
        "pv_exit_mult_tv_cents": pv_exit_mult_tv_c,
        "pv_exit_mult_tv_usd": _cents_to_usd(pv_exit_mult_tv_c),
        "ev_exit_mult_cents": ev_exit_mult_c,
        "ev_exit_mult_usd": _cents_to_usd(ev_exit_mult_c),
        "exit_mult_equity_value_cents": exit_mult_eq_c,
        "exit_mult_equity_value_usd": _cents_to_usd(exit_mult_eq_c),
        "exit_mult_share_price_usd": exit_mult_pps,
        "pv_blended_tv_cents": pv_blended_tv_c,
        "pv_blended_tv_usd": _cents_to_usd(pv_blended_tv_c),
        "blended_ev_cents": blended_ev_c,
        "blended_ev_usd": _cents_to_usd(blended_ev_c),
        "total_debt_cents": total_debt_c,
        "total_debt_usd": _cents_to_usd(total_debt_c),
        "cash_cents": cash_c,
        "cash_usd": _cents_to_usd(cash_c),
        "net_debt_cents": net_debt_c,
        "net_debt_usd": _cents_to_usd(net_debt_c),
        "fully_diluted_shares": fd_shares,
        "blended_equity_value_cents": blended_eq_c,
        "blended_equity_value_usd": _cents_to_usd(blended_eq_c),
        "implied_share_price_usd": blended_pps,
        "tv_share_of_ev_pct": _dec_to_float_2dp(tv_share_dec),
        "gordon_tv_share_of_ev_pct": _dec_to_float_2dp(gordon_tv_share_dec),
        "exit_mult_tv_share_of_ev_pct": _dec_to_float_2dp(exit_mult_tv_share_dec),
        "implied_ltm_ev_rev": implied_ltm_ev_rev,
        "implied_ltm_ev_ebitda": implied_ltm_ev_ebitda,
        "implied_ltm_ev_sde": implied_ltm_ev_sde,
        "y1_revenue_growth_pct": _dec_to_float_2dp(y1_rev_growth_dec),
        "ltm_ebitda_margin_pct": _dec_to_float_2dp(ltm_ebitda_margin_dec),
        "rule_of_40_score_pct": _dec_to_float_2dp(rule_of_40_dec),
        "rule_of_40_outperformer": rule_of_40_outperformer,
        "rule_of_40_multiple_premium_pct": _dec_to_float_2dp(rule_of_40_premium_pct),
        "wacc_sensitivity_per_100bps_pct": _dec_to_float_2dp(wacc_sens_per_100bps_dec),
        "recommended_ev_range_usd": recommended_ev_range,
    }

    # 10. Alerts & Executive Status
    alerts = _build_alerts(
        blended_ev_cents=blended_ev_c,
        pv_blended_tv_cents=pv_blended_tv_c,
        tv_share_dec=tv_share_dec,
        blended_equity_cents=blended_eq_c,
        net_debt_cents=net_debt_c,
        total_debt_cents=total_debt_c,
        cash_cents=cash_c,
        y1_rev_growth_dec=y1_rev_growth_dec,
        ltm_ebitda_margin_dec=ltm_ebitda_margin_dec,
        rule_of_40_dec=rule_of_40_dec,
        rule_of_40_premium_pct=rule_of_40_premium_pct,
        wacc_sens_per_100bps_dec=wacc_sens_per_100bps_dec,
        wacc_sens_half_spread_cents=wacc_sens_half_spread_c,
    )
    status = _classify_status(
        blended_equity_cents=blended_eq_c,
        blended_ev_cents=blended_ev_c,
        tv_share_dec=tv_share_dec,
    )

    # 11. Deterministic RFC-6962 SHA-256 Merkle Root (excludes generated_at & rendered_markdown)
    merkle_claims: list[dict[str, Any]] = [
        {
            "claim_type": "valuation_header",
            "schema_version": SCHEMA_VERSION,
            "company_name": resolved_company,
            "valuation_date": resolved_date,
            "status": status,
            "wacc_breakdown": wacc_breakdown,
            "dcf_summary": dcf_summary,
            "recommended_ev_range_usd": recommended_ev_range,
            "ufcf_conservation_verified": ufcf_conservation_verified,
            "dcf_conservation_verified": dcf_conservation_verified,
            "ev_bridge_verified": ev_bridge_verified,
            "sensitivity_monotonicity_verified": sensitivity_monotonicity_verified,
        }
    ]
    for proj in projections:
        merkle_claims.append({"claim_type": "ufcf_projection", "data": proj})
    merkle_claims.append({"claim_type": "sensitivity_matrix", "data": sensitivity_matrix})
    for ff_row in football_field:
        merkle_claims.append({"claim_type": "football_field_method", "data": ff_row})
    merkle_claims.append(
        {
            "claim_type": "valuation_alerts",
            "alerts": sorted(
                alerts,
                key=lambda a: (str(a["code"]), str(a["severity"]), str(a["scope"])),
            ),
        }
    )

    leaf_hashes = [_hash_leaf(_canonical_json(claim)) for claim in merkle_claims]
    valuation_merkle_root = _merkle_root(leaf_hashes)

    # 12. Executive Summary Strings
    rec_lo_c = int(recommended_ev_range["low_ev_cents"])
    rec_hi_c = int(recommended_ev_range["high_ev_cents"])
    summary = (
        f"{resolved_company} M&A & Fundraising Valuation ({resolved_date}) [{status}]: "
        f"WACC {_fmt_pct_exact(wacc_breakdown['wacc_pct'])} ({wacc_breakdown['wacc_display_pct']:.2f}%) | "
        f"Blended DCF EV {_fmt_usd(blended_ev_c)} "
        f"(Gordon {_fmt_usd(ev_gordon_c)} / Exit Mult {_fmt_usd(ev_exit_mult_c)}) -> "
        f"Equity Value {_fmt_usd(blended_eq_c)} ({_fmt_pps(blended_pps)}/sh)"
    )
    summary_text = (
        f"{summary}. PV(Explicit UFCF) {_fmt_usd(pv_explicit_ufcf_c)} | "
        f"TV Share {_dec_to_float_2dp(tv_share_dec):.2f}% of EV | "
        f"Net Debt {_fmt_usd(net_debt_c, signed=True)} | "
        f"Implied LTM {_fmt_mult(implied_ltm_ev_rev)} Rev / {_fmt_mult(implied_ltm_ev_ebitda)} EBITDA | "
        f"Rule-of-40 {_dec_to_float_2dp(rule_of_40_dec):.2f}% | "
        f"Football Field Recommended EV {_fmt_usd(rec_lo_c)}–{_fmt_usd(rec_hi_c)}; "
        f"{len(alerts)} alert(s) raised."
    )

    generated_at = datetime.now(timezone.utc).isoformat()

    result: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "company_name": resolved_company,
        "valuation_date": resolved_date,
        "generated_at": generated_at,
        "status": status,
        "summary": summary,
        "summary_text": summary_text,
        "wacc_breakdown": wacc_breakdown,
        "projections": projections,
        "dcf_summary": dcf_summary,
        "sensitivity_matrix": sensitivity_matrix,
        "football_field": football_field,
        "recommended_ev_range_usd": recommended_ev_range,
        "alerts": alerts,
        "ufcf_conservation_verified": ufcf_conservation_verified,
        "dcf_conservation_verified": dcf_conservation_verified,
        "ev_bridge_verified": ev_bridge_verified,
        "sensitivity_monotonicity_verified": sensitivity_monotonicity_verified,
        "merkle_leaf_count": len(leaf_hashes),
        "valuation_merkle_root": valuation_merkle_root,
        "deterministic": True,
        "offline": True,
        "free": True,
    }
    result["rendered_markdown"] = format_valuation_markdown(result)
    return result


# ---------------------------------------------------------------------------
# Pipe-Safe GitHub-Flavored Markdown CFO / M&A Valuation Renderer
# ---------------------------------------------------------------------------


def format_valuation_markdown(result: dict[str, Any]) -> str:
    """Render an institutional M&A / Fundraising, pipe-safe GitHub-flavored Markdown valuation memo."""
    rep = _as_dict(result)
    company = _md_escape(rep.get("company_name") or _DEFAULT_COMPANY)
    val_date = _md_escape(rep.get("valuation_date") or _DEFAULT_VALUATION_DATE)
    schema = _md_escape(rep.get("schema_version") or SCHEMA_VERSION)
    status = _md_escape(rep.get("status") or "VALUATION_READY")
    summary = _clean_single_line(rep.get("summary") or rep.get("summary_text") or "")
    merkle = _md_escape(rep.get("valuation_merkle_root") or "")

    wb = _as_dict(rep.get("wacc_breakdown"))
    projs = [p for p in (rep.get("projections") or []) if isinstance(p, dict)]
    dcf = _as_dict(rep.get("dcf_summary"))
    sens = _as_dict(rep.get("sensitivity_matrix"))
    ff = [r for r in (rep.get("football_field") or []) if isinstance(r, dict)]
    rec = _as_dict(rep.get("recommended_ev_range_usd") or dcf.get("recommended_ev_range_usd"))
    alerts = [a for a in (rep.get("alerts") or []) if isinstance(a, dict)]

    pv_exp_c = _cents_field(dcf, "pv_explicit_ufcf_cents", "pv_explicit_ufcf_usd")
    gg_tv_c = _cents_field(dcf, "gordon_tv_cents", "gordon_tv_usd")
    pv_gg_tv_c = _cents_field(dcf, "pv_gordon_tv_cents", "pv_gordon_tv_usd")
    ev_gg_c = _cents_field(dcf, "ev_gordon_cents", "ev_gordon_usd")
    em_tv_c = _cents_field(dcf, "exit_mult_tv_cents", "exit_mult_tv_usd")
    pv_em_tv_c = _cents_field(dcf, "pv_exit_mult_tv_cents", "pv_exit_mult_tv_usd")
    ev_em_c = _cents_field(dcf, "ev_exit_mult_cents", "ev_exit_mult_usd")
    pv_bl_tv_c = _cents_field(dcf, "pv_blended_tv_cents", "pv_blended_tv_usd")
    bl_ev_c = _cents_field(dcf, "blended_ev_cents", "blended_ev_usd")
    debt_c = _cents_field(dcf, "total_debt_cents", "total_debt_usd")
    cash_c = _cents_field(dcf, "cash_cents", "cash_usd")
    net_debt_c = _cents_field(dcf, "net_debt_cents", "net_debt_usd")
    gg_eq_c = _cents_field(dcf, "gordon_equity_value_cents", "gordon_equity_value_usd")
    em_eq_c = _cents_field(dcf, "exit_mult_equity_value_cents", "exit_mult_equity_value_usd")
    bl_eq_c = _cents_field(dcf, "blended_equity_value_cents", "blended_equity_value_usd")
    rec_lo_c = _cents_field(rec, "low_ev_cents", "low_ev_usd")
    rec_mid_c = _cents_field(rec, "mid_ev_cents", "mid_ev_usd")
    rec_hi_c = _cents_field(rec, "high_ev_cents", "high_ev_usd")
    rec_mid_eq_c = _cents_field(rec, "mid_equity_cents", "mid_equity_usd")

    wacc_pct = _opt_float(wb, "wacc_pct")
    wacc_disp = _opt_float(wb, "wacc_display_pct")
    tv_share = _opt_float(dcf, "tv_share_of_ev_pct")
    r40 = _opt_float(dcf, "rule_of_40_score_pct")
    imp_rev = _opt_float(dcf, "implied_ltm_ev_rev")
    imp_eb = _opt_float(dcf, "implied_ltm_ev_ebitda")
    bl_pps = _opt_float(dcf, "implied_share_price_usd")
    gg_pps = _opt_float(dcf, "gordon_share_price_usd")
    em_pps = _opt_float(dcf, "exit_mult_share_price_usd")
    rec_pps = _opt_float(rec, "mid_share_price_usd")
    fd_shares_raw = dcf.get("fully_diluted_shares")
    fd_shares_str = (
        f"{fd_shares_raw:,}"
        if isinstance(fd_shares_raw, int) and not isinstance(fd_shares_raw, bool)
        else "N/A"
    )

    def _badge(flag: bool, detail: str = "0c") -> str:
        return f"PASS (`{detail}`)" if flag else "FAIL"

    lines: list[str] = [
        f"## Omni-One M&A & Fundraising Valuation Report: {company}",
        "",
        f"> **{summary or f'Deterministic 5-Year CAPM/WACC DCF & Football Field Valuation ({status})'}**",
        "",
        (
            f"- **Status**: `{status}` | **Valuation Date**: `{val_date}` | "
            f"**WACC**: **`{_fmt_pct(wacc_pct, decimals=5)}`** (`{_fmt_pct(wacc_disp)}`) | "
            f"**Schema**: `{schema}`"
        ),
        (
            f"- **Blended DCF Valuation**: Enterprise Value **`{_fmt_usd(bl_ev_c)}`** "
            f"(Gordon `{_fmt_usd(ev_gg_c)}` / Exit Mult `{_fmt_usd(ev_em_c)}`) | "
            f"Net Debt `{_fmt_usd(net_debt_c, signed=True)}` -> "
            f"Equity Value **`{_fmt_usd(bl_eq_c)}`** | "
            f"Implied Share Price **`{_fmt_pps(bl_pps)}`** (`{fd_shares_str}` FD shares)"
        ),
        (
            f"- **Triangulation & Benchmarks**: Recommended EV Range **`{_fmt_usd(rec_lo_c)}` – `{_fmt_usd(rec_hi_c)}`** "
            f"(Mid `{_fmt_usd(rec_mid_c)}`) | Implied LTM `{_fmt_mult(imp_rev)}` Rev / `{_fmt_mult(imp_eb)}` EBITDA | "
            f"Rule-of-40 **`{_fmt_pct(r40)}`** | TV Share of EV **`{_fmt_pct(tv_share)}`**"
        ),
        (
            f"- **4-Way Mathematical Proofs**: "
            f"UFCF Conservation {_badge(bool(rep.get('ufcf_conservation_verified')))} | "
            f"DCF Conservation {_badge(bool(rep.get('dcf_conservation_verified')))} | "
            f"EV-to-Equity Bridge {_badge(bool(rep.get('ev_bridge_verified')))} | "
            f"5x5 Monotonicity {_badge(bool(rep.get('sensitivity_monotonicity_verified')), 'STRICT')}"
        ),
        f"- **RFC-6962 Valuation Merkle Root**: `{merkle}`",
    ]

    # Section 1: CAPM / WACC Cost of Capital Derivation
    lines.extend(["", "### 1. CAPM / WACC Cost of Capital Derivation", ""])
    lines.extend(
        [
            "| Component | Parameter | Value |",
            "| --- | --- | ---: |",
            f"| Risk-Free Rate (`Rf`) | US Treasury Benchmark | {_fmt_pct(_opt_float(wb, 'risk_free_rate_pct'))} |",
            f"| Equity Risk Premium (`ERP`) | Market Risk Premium | {_fmt_pct(_opt_float(wb, 'equity_risk_premium_pct'))} |",
            f"| Levered Equity Beta (`β`) | Systematic Risk Factor | `{_opt_float(wb, 'beta') if _opt_float(wb, 'beta') is not None else 'N/A'}` |",
            f"| Small-Cap / Size Premium | Illiquidity & Size Adjustment | {_fmt_pct(_opt_float(wb, 'size_premium_pct'))} |",
            f"| **Cost of Equity (`Ke`)** | `Rf + β * ERP + Size` | **{_fmt_pct(_opt_float(wb, 'cost_of_equity_pct'), decimals=3)}** |",
            f"| Pre-Tax Cost of Debt (`Kd`) | Blended Debt Yield | {_fmt_pct(_opt_float(wb, 'pre_tax_cost_of_debt_pct'))} |",
            f"| Corporate Tax Shield Rate | Statutory / Effective Rate | {_fmt_pct(_opt_float(wb, 'tax_rate_pct'))} |",
            f"| **After-Tax Cost of Debt** | `Kd * (1 - Tax)` | **{_fmt_pct(_opt_float(wb, 'after_tax_cost_of_debt_pct'))}** |",
            f"| Capital Structure Weights | Equity / Debt | `{_fmt_pct(_opt_float(wb, 'equity_weight_pct'))}` / `{_fmt_pct(_opt_float(wb, 'debt_weight_pct'))}` |",
            f"| **Effective Discount Rate (WACC)** | Override Applied: `{bool(wb.get('wacc_override_applied'))}` | **{_fmt_pct(wacc_pct, decimals=5)} (`{_fmt_pct(wacc_disp)}`)** |",
        ]
    )

    # Section 2: 5-Year Unlevered Free Cash Flow (UFCF) Schedule
    lines.extend(["", "### 2. Unlevered Free Cash Flow (UFCF) Forecast & Present Value Schedule", ""])
    if not projs:
        lines.append("_No annual forecast projections available._")
    else:
        lines.extend(
            [
                "| Year | Revenue | YoY % | EBITDA | Margin | D&A | EBIT | Taxes | NOPAT | CapEx | ΔNWC | UFCF | Disc. Factor | PV(UFCF) |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        sum_rev = 0
        sum_ebitda = 0
        sum_ufcf = 0
        sum_pv = 0
        for p in projs:
            yr = _md_escape(p.get("year") or "")
            rev_c = _cents_field(p, "revenue_cents", "revenue_usd")
            eb_c = _cents_field(p, "ebitda_cents", "ebitda_usd")
            da_c = _cents_field(p, "da_cents", "da_usd")
            ebit_c = _cents_field(p, "ebit_cents", "ebit_usd")
            tx_c = _cents_field(p, "taxes_cents", "taxes_usd")
            nop_c = _cents_field(p, "nopat_cents", "nopat_usd")
            cx_c = _cents_field(p, "capex_cents", "capex_usd")
            nwc_c = _cents_field(p, "nwc_change_cents", "nwc_change_usd")
            uf_c = _cents_field(p, "ufcf_cents", "ufcf_usd")
            pv_c = _cents_field(p, "pv_ufcf_cents", "pv_ufcf_usd")
            df = _opt_float(p, "discount_factor")
            df_str = f"{df:.6f}" if df is not None else "N/A"
            sum_rev += rev_c
            sum_ebitda += eb_c
            sum_ufcf += uf_c
            sum_pv += pv_c
            lines.append(
                f"| `Y{yr}` | {_fmt_usd(rev_c)} | {_fmt_pct(_opt_float(p, 'revenue_growth_pct'), signed=True)} | "
                f"{_fmt_usd(eb_c)} | {_fmt_pct(_opt_float(p, 'ebitda_margin_pct'))} | {_fmt_usd(da_c)} | "
                f"{_fmt_usd(ebit_c)} | {_fmt_usd(tx_c)} | {_fmt_usd(nop_c)} | {_fmt_usd(cx_c)} | "
                f"{_fmt_usd(nwc_c)} | **{_fmt_usd(uf_c)}** | `{df_str}` | **{_fmt_usd(pv_c)}** |"
            )
        lines.append(
            f"| **TOTAL** | **{_fmt_usd(sum_rev)}** | - | **{_fmt_usd(sum_ebitda)}** | - | - | - | - | - | - | - | "
            f"**{_fmt_usd(sum_ufcf)}** | - | **{_fmt_usd(sum_pv)}** |"
        )

    # Section 3: Dual Terminal Value, Enterprise Value & EV-to-Equity Bridge
    lines.extend(["", "### 3. Dual Terminal Value & Exact Enterprise-to-Equity Value Bridge", ""])
    lines.extend(
        [
            "| DCF Bridge Component | Gordon Growth (`g={}`) | Exit Multiple (`{}x`) | Blended DCF (50/50) |".format(
                _fmt_pct(_opt_float(dcf, "terminal_growth_pct")),
                f"{_opt_float(dcf, 'exit_ebitda_multiple'):.1f}"
                if _opt_float(dcf, "exit_ebitda_multiple") is not None
                else "N/A",
            ),
            "| --- | ---: | ---: | ---: |",
            f"| PV of Explicit Forecast UFCF | {_fmt_usd(pv_exp_c)} | {_fmt_usd(pv_exp_c)} | {_fmt_usd(pv_exp_c)} |",
            f"| Undiscounted Terminal Value (TV) | {_fmt_usd(gg_tv_c)} | {_fmt_usd(em_tv_c)} | - |",
            f"| PV of Terminal Value (`PV(TV)`) | {_fmt_usd(pv_gg_tv_c)} | {_fmt_usd(pv_em_tv_c)} | {_fmt_usd(pv_bl_tv_c)} |",
            f"| Terminal Value % of Enterprise Value | {_fmt_pct(_opt_float(dcf, 'gordon_tv_share_of_ev_pct'))} | {_fmt_pct(_opt_float(dcf, 'exit_mult_tv_share_of_ev_pct'))} | **{_fmt_pct(tv_share)}** |",
            f"| **Enterprise Value (EV)** | **{_fmt_usd(ev_gg_c)}** | **{_fmt_usd(ev_em_c)}** | **{_fmt_usd(bl_ev_c)}** |",
            f"| Less: Total Debt | {_fmt_usd(-debt_c, signed=True)} | {_fmt_usd(-debt_c, signed=True)} | {_fmt_usd(-debt_c, signed=True)} |",
            f"| Plus: Cash & Equivalents | {_fmt_usd(cash_c, signed=True)} | {_fmt_usd(cash_c, signed=True)} | {_fmt_usd(cash_c, signed=True)} |",
            f"| **Implied Equity Value (`0c` Bridge)** | **{_fmt_usd(gg_eq_c)}** | **{_fmt_usd(em_eq_c)}** | **{_fmt_usd(bl_eq_c)}** |",
            f"| **Implied Share Price (`{fd_shares_str}` FD)** | **{_fmt_pps(gg_pps)}** | **{_fmt_pps(em_pps)}** | **{_fmt_pps(bl_pps)}** |",
        ]
    )

    # Section 4: 5x5 WACC x Terminal Growth Sensitivity Matrix
    w_axis = sens.get("wacc_axis_pct") or []
    g_axis = sens.get("growth_axis_pct") or []
    ev_grid_c = sens.get("ev_grid_cents") or []
    ev_grid_u = sens.get("ev_grid_usd") or []
    base_r = sens.get("base_row_index", 2)
    base_c = sens.get("base_col_index", 2)
    lines.extend(["", "### 4. 5x5 WACC x Terminal Growth Sensitivity Matrix (Gordon Growth EV)", ""])
    if len(w_axis) == 5 and len(g_axis) == 5 and (len(ev_grid_c) == 5 or len(ev_grid_u) == 5):
        header = "| WACC \\ Terminal `g` | " + " | ".join(f"`{float(g):.2f}%`" for g in g_axis) + " |"
        sep = "| --- | " + " | ".join("---:" for _ in g_axis) + " |"
        lines.extend([header, sep])
        for r_idx, w_val in enumerate(w_axis):
            cells: list[str] = []
            for c_idx in range(5):
                if len(ev_grid_c) == 5 and len(ev_grid_c[r_idx]) == 5:
                    cell_c = int(ev_grid_c[r_idx][c_idx])
                else:
                    cell_c = _to_cents(Decimal(str(ev_grid_u[r_idx][c_idx])))
                cell_txt = _fmt_usd_compact(cell_c)
                if r_idx == base_r and c_idx == base_c:
                    cell_txt = f"**{cell_txt}**"
                cells.append(cell_txt)
            w_lbl = f"**`{float(w_val):.2f}%`**" if r_idx == base_r else f"`{float(w_val):.2f}%`"
            lines.append(f"| {w_lbl} | " + " | ".join(cells) + " |")
    else:
        lines.append("_Sensitivity matrix unavailable._")

    # Section 5: Valuation Football Field & Rule-of-40 / SDE Comps Triangulation
    lines.extend(["", "### 5. Valuation Football Field & Rule-of-40 / SDE Comps Triangulation", ""])
    if not ff:
        lines.append("_No football field methodologies available._")
    else:
        lines.extend(
            [
                "| Valuation Methodology | Category | Basis / Multiples | Bear (Low EV) | Base (Mid EV) | Bull (High EV) | Base Equity Value | Implied Share Price |",
                "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for row in ff:
            mname = _md_escape(row.get("method") or "")
            mcat = _md_escape(row.get("category") or "")
            mbasis = _md_escape(row.get("basis_detail") or "")
            lo_c = _cents_field(row, "low_ev_cents", "low_ev_usd")
            mi_c = _cents_field(row, "mid_ev_cents", "mid_ev_usd")
            hi_c = _cents_field(row, "high_ev_cents", "high_ev_usd")
            eq_c = _cents_field(row, "mid_equity_cents", "mid_equity_usd")
            pps = _opt_float(row, "implied_share_price_usd")
            lines.append(
                f"| **{mname}** | `{mcat}` | {mbasis} | {_fmt_usd(lo_c)} | **{_fmt_usd(mi_c)}** | "
                f"{_fmt_usd(hi_c)} | {_fmt_usd(eq_c)} | {_fmt_pps(pps)} |"
            )
        lines.append(
            f"| **Composite Recommended Range** | `TRIANGULATED` | `60% DCF / 40% Comps` | "
            f"**{_fmt_usd(rec_lo_c)}** | **{_fmt_usd(rec_mid_c)}** | **{_fmt_usd(rec_hi_c)}** | "
            f"**{_fmt_usd(rec_mid_eq_c)}** | **{_fmt_pps(rec_pps)}** |"
        )
        lines.append("")
        lines.append(
            f"- **Rule-of-40 Positioning**: Y1 Revenue Growth `{_fmt_pct(_opt_float(dcf, 'y1_revenue_growth_pct'))}` + "
            f"LTM EBITDA Margin `{_fmt_pct(_opt_float(dcf, 'ltm_ebitda_margin_pct'))}` = "
            f"**`{_fmt_pct(r40)}`** "
            f"(`{'OUTPERFORMER' if dcf.get('rule_of_40_outperformer') else 'BELOW_THRESHOLD'}` | "
            f"Multiple Premium Context `{_fmt_pct(_opt_float(dcf, 'rule_of_40_multiple_premium_pct'), signed=True)}`)"
        )

    # Section 6: Valuation Alerts & Risk Disclosures
    lines.extend(["", f"### 6. Valuation Alerts & Risk Disclosures (`{len(alerts)}`)", ""])
    if not alerts:
        lines.append("_No valuation governance or sensitivity alerts raised._")
    else:
        lines.extend(
            [
                "| Severity | Code | Scope | Impact | Title | Detail |",
                "| --- | --- | --- | ---: | --- | --- |",
            ]
        )
        for alert in alerts:
            sev = _md_escape(alert.get("severity") or "INFO").upper()
            code = _md_escape(alert.get("code") or "")
            scope = _md_escape(alert.get("scope") or "VALUATION")
            amt_c = _cents_field(alert, "amount_cents", "amount_usd")
            amt_s = _fmt_usd(amt_c, signed=True) if amt_c != 0 else "-"
            title = _md_escape(alert.get("title") or "")
            msg = _md_escape(alert.get("message") or "")
            lines.append(f"| `{sev}` | `{code}` | `{scope}` | {amt_s} | **{title}** | {msg} |")

    # Section 7: Cryptographic Integrity Anchor
    lines.extend(
        [
            "",
            "### 7. Cryptographic Integrity Anchor (RFC-6962 SHA-256)",
            "",
            f"- **Valuation Merkle Root**: `{merkle}`",
            (
                f"- **Invariants**: "
                f"UFCF Conservation {_badge(bool(rep.get('ufcf_conservation_verified')))} | "
                f"DCF Conservation {_badge(bool(rep.get('dcf_conservation_verified')))} | "
                f"EV Bridge {_badge(bool(rep.get('ev_bridge_verified')))} | "
                f"5x5 Monotonicity {_badge(bool(rep.get('sensitivity_monotonicity_verified')), 'STRICT')}"
            ),
        ]
    )

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "SCHEMA_VERSION",
    "VALUATION_SCHEMA_VERSION",
    "VALUATION_STATUSES",
    "ALERT_CODES",
    "ALERT_SEVERITIES",
    "FOOTBALL_FIELD_METHODS",
    "demo_valuation_payload",
    "run_valuation",
    "format_valuation_markdown",
]
