"""
Deterministic Debt Schedule, Credit-Facility & Bank Covenant Compliance Engine (`debt-1.0`).
=============================================================================================
Pure deterministic, stdlib-only, offline, $0 exact-`Decimal` integer-cent corporate treasury,
credit-facility amortization, bank covenant compliance, and interest-rate stress testing engine
for e-commerce brands, SaaS operators, CFOs, and CPAs.

Capabilities:
  1. Multi-Facility Exact Integer-Cent Amortization & Credit Modeling (`0c` residual):
       - `TERM_LOAN`: Fixed or floating level-payment amortizing term debt (e.g., SBA 7(a),
         senior bank term loan) where final payment clears remaining principal to exact `$0.00`.
       - `REVOLVER`: Working-capital revolving credit line with commitment cap, borrowing base,
         borrowing-base headroom / overdraw detection, floating SOFR + spread pricing, and
         exact undrawn commitment fee accrual.
       - `RBF`: Revenue-Based Financing / Merchant Cash Advance (e.g., Shopify Capital) with
         factor-rate total payback cap, GMV percentage monthly remittance schedule clearing
         principal and fixed fee to exact `$0.00`, and exact IRR-based True Effective Annualized
         APR (Reg Z nominal `12 * r_m`) plus compounded EAR (`(1 + r_m)^12 - 1`).
       - `EQUIPMENT_LEASE`: ASC 842 finance/equipment lease liability amortization at implicit
         discount rate clearing remaining liability to exact `$0.00`.
  2. Bank Credit Agreement Covenant Compliance Engine:
       - `DSCR` (`>= 1.25x`): `EBITDA / Annualized Total Debt Service`
       - `FCCR` (`>= 1.15x`): `(EBITDA - CapEx - Cash Taxes) / Annualized Total Debt Service`
       - `LEVERAGE_RATIO` (`<= 3.50x`): `Total Debt / EBITDA`
       - `MIN_LIQUIDITY` (`>= $200,000.00`): `Cash >= Floor`
       - `CURRENT_RATIO` (`>= 1.20x`): `Current Assets / Current Liabilities`
       - Classifies covenants into `PASS`, `WATCH` (tight headroom `< 10%`), or `BREACH`, and
         computes exact dollar **EBITDA Cushion** before breaching `DSCR` or `LEVERAGE_RATIO`.
  3. Automated SOFR Interest-Rate Stress Test Ladder:
       - Evaluates `+0 bps` (Base), `+100 bps`, `+200 bps`, and `+300 bps` SOFR shocks on
         floating-rate facilities (plus any caller-supplied `sofr_shock_bps` applied to the
         primary run), reporting exact stressed DSCR, stressed annual interest delta, EBITDA
         cushion, and whether any covenant flips to `BREACH`.
  4. Balanced Monthly Debt Service & Accrual CPA Journal Entry (`DR == CR`, `0c` drift):
       - `DR 7100` Interest Expense, `DR 7110` RBF Factor & Credit Commitment Fee Expense,
         `DR 2150/2160/2170/2180` Debt & Lease Principal Reduction, `CR 1000` Cash.
  5. Exact Mathematical Conservation Proofs & RFC-6962 SHA-256 Merkle Anchor:
       - `amortization_conservation_verified`: `0c` principal & payment conservation per row
         and exact `$0.00` terminal balance across every amortizing facility.
       - `debt_service_conservation_verified`: exact `0c` tie-out across principal, interest,
         fees, total annual debt service, and total debt balance.
       - `journal_balanced`: exact `0c` double-entry debit/credit balance.
       - `debt_merkle_root`: deterministic 64-char hex RFC-6962 SHA-256 Merkle root
         (`0x00` leaf / `0x01` internal node prefixes over RFC-8785 JCS canonical claims).

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`): zero float drift.
- Pure sidecar: NEVER mutates caller `debt_payload` (`copy.deepcopy`).
- Zero third-party dependencies (Python stdlib only), zero LLM spend, offline, $0,
  Python 3.10-3.12 compatible (`datetime.now(timezone.utc)`).
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from typing import Any

SCHEMA_VERSION = "debt-1.0"

DEBT_COVENANTS_STATUSES: tuple[str, ...] = (
    "COMPLIANT",
    "COVENANT_WATCH",
    "COVENANT_BREACH",
)

FACILITY_TYPES: tuple[str, ...] = (
    "TERM_LOAN",
    "REVOLVER",
    "RBF",
    "EQUIPMENT_LEASE",
)

ALERT_CODES: tuple[str, ...] = (
    "COVENANT_BREACH",
    "COVENANT_HEADROOM_TIGHT",
    "HIGH_EFFECTIVE_APR_RBF",
    "FLOATING_RATE_EXPOSURE",
    "BORROWING_BASE_OVERDRAW",
)

COVENANT_CODES: tuple[str, ...] = (
    "DSCR",
    "FCCR",
    "LEVERAGE_RATIO",
    "MIN_LIQUIDITY",
    "CURRENT_RATIO",
)

DEBT_CHART_OF_ACCOUNTS: dict[str, dict[str, str]] = {
    "1000": {
        "code": "1000",
        "name": "Cash & Cash Equivalents",
        "account_type": "ASSET",
    },
    "2150": {
        "code": "2150",
        "name": "Term Loan Payable — Principal Reduction",
        "account_type": "LIABILITY",
    },
    "2160": {
        "code": "2160",
        "name": "RBF Advance Payable — Principal Reduction",
        "account_type": "LIABILITY",
    },
    "2170": {
        "code": "2170",
        "name": "ASC 842 Equipment Lease Liability — Principal Reduction",
        "account_type": "LIABILITY",
    },
    "2180": {
        "code": "2180",
        "name": "Revolving Credit Facility Payable — Principal Reduction",
        "account_type": "LIABILITY",
    },
    "7100": {
        "code": "7100",
        "name": "Interest Expense — Term, Revolver & Lease",
        "account_type": "EXPENSE",
    },
    "7110": {
        "code": "7110",
        "name": "RBF Factor Fee & Credit Commitment Fee Expense",
        "account_type": "EXPENSE",
    },
}

_ZERO = Decimal(0)
_ONE = Decimal(1)
_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)
_TEN_THOUSAND = Decimal(10_000)
_TWELVE = Decimal(12)

_DEFAULT_SHOP = "our shop"
_DEFAULT_PERIOD = "2026-Q4"

_STANDARD_SHOCK_LADDER_BPS: tuple[int, ...] = (0, 100, 200, 300)
_MIN_SHOCK_BPS = -5_000
_MAX_SHOCK_BPS = 10_000
_MAX_RBF_PAYOFF_MONTHS = 600
_TIGHT_HEADROOM_RATIO = Decimal("0.10")  # < 10% relative headroom triggers WATCH
_HIGH_RBF_APR_PCT = Decimal("20.00")
_FLOATING_EXPOSURE_SHARE_PCT = Decimal("20.00")

_LEAF_PREFIX = b"\x00"
_NODE_PREFIX = b"\x01"
_EMPTY_MERKLE_ROOT = hashlib.sha256(b"OMNI-ONE:DEBT:EMPTY").hexdigest()

_DEFAULT_COVENANT_SPECS: tuple[dict[str, Any], ...] = (
    {
        "code": "DSCR",
        "name": "Debt Service Coverage Ratio (DSCR)",
        "operator": ">=",
        "threshold": Decimal("1.25"),
    },
    {
        "code": "FCCR",
        "name": "Fixed Charge Coverage Ratio (FCCR)",
        "operator": ">=",
        "threshold": Decimal("1.15"),
    },
    {
        "code": "LEVERAGE_RATIO",
        "name": "Total Debt / EBITDA Leverage",
        "operator": "<=",
        "threshold": Decimal("3.50"),
    },
    {
        "code": "MIN_LIQUIDITY",
        "name": "Minimum Unrestricted Cash Liquidity",
        "operator": ">=",
        "threshold": Decimal("200000.00"),
    },
    {
        "code": "CURRENT_RATIO",
        "name": "Current Ratio (Current Assets / Current Liabilities)",
        "operator": ">=",
        "threshold": Decimal("1.20"),
    },
)

_COVENANT_DEFAULTS_BY_CODE: dict[str, dict[str, Any]] = {
    spec["code"]: spec for spec in _DEFAULT_COVENANT_SPECS
}


# ---------------------------------------------------------------------------
# Exact Decimal, Validation & Display Formatting Helpers
# ---------------------------------------------------------------------------


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _parse_strict_bool(value: Any, name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{name} must be a boolean, got {value!r}")
    return value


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


def _parse_strict_int(
    value: Any,
    name: str,
    *,
    min_value: int | None = None,
    max_value: int | None = None,
) -> int:
    """Strictly parse a finite whole integer within optional bounds, rejecting bool/NaN/Inf."""
    dec = _parse_strict_decimal(value, name)
    if dec != dec.to_integral_value():
        raise ValueError(f"{name} must be an integer, got {value!r}")
    val = int(dec)
    if min_value is not None and val < min_value:
        raise ValueError(f"{name} must be >= {min_value}, got {value!r}")
    if max_value is not None and val > max_value:
        raise ValueError(f"{name} must be <= {max_value}, got {value!r}")
    return val


def _quantize_cent(value: Decimal) -> Decimal:
    q = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    return _ZERO if q == _ZERO else q


def _round_int_half_up(value: Decimal) -> int:
    return int(value.quantize(_ONE, rounding=ROUND_HALF_UP))


def _to_cents(value: Decimal) -> int:
    return int(_quantize_cent(value) * _HUNDRED)


def _cents_to_usd(cents: int) -> float:
    if cents == 0:
        return 0.0
    return float(Decimal(cents) / _HUNDRED)


def _dec_to_float_2dp(value: Decimal) -> float:
    q = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    return 0.0 if q == _ZERO else float(q)


def _parse_money_cents(
    row: dict[str, Any],
    *,
    usd_keys: tuple[str, ...],
    cents_keys: tuple[str, ...],
    context: str,
    allow_negative: bool = False,
    allow_zero: bool = True,
    required: bool = False,
    default_cents: int | None = 0,
) -> int | None:
    """Strictly parse a monetary amount from `*_usd` or `*_cents` keys into exact integer cents."""
    for uk in usd_keys:
        if uk in row and row[uk] is not None:
            dec = _parse_strict_decimal(row[uk], f"{context}.{uk}")
            if not allow_negative and dec < _ZERO:
                raise ValueError(f"{context}.{uk} must be >= 0, got {row[uk]!r}")
            if not allow_zero and dec == _ZERO:
                raise ValueError(f"{context}.{uk} must be non-zero, got {row[uk]!r}")
            cents = _to_cents(dec)
            if not allow_negative and cents < 0:
                raise ValueError(f"{context}.{uk} must be >= 0, got {row[uk]!r}")
            if not allow_zero and cents == 0:
                raise ValueError(f"{context}.{uk} must round to non-zero cents, got {row[uk]!r}")
            return cents
    for ck in cents_keys:
        if ck in row and row[ck] is not None:
            min_v = None if allow_negative else (0 if allow_zero else 1)
            cents = _parse_strict_int(row[ck], f"{context}.{ck}", min_value=min_v)
            if not allow_zero and cents == 0:
                raise ValueError(f"{context}.{ck} must be non-zero, got {row[ck]!r}")
            return cents
    if required:
        raise ValueError(f"{context} missing required monetary field {usd_keys[0]}")
    return default_cents


def _distribute_cents_even(total_cents: int, periods: int) -> list[int]:
    """Distribute exact integer cents evenly across `periods` months with `0c` remainder drift."""
    if periods <= 0:
        return []
    if total_cents == 0:
        return [0] * periods
    base, rem = divmod(total_cents, periods)
    return [base + (1 if i < rem else 0) for i in range(periods)]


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


def _fmt_bps(bps: int, *, signed: bool = True) -> str:
    if signed:
        sign = "+" if bps >= 0 else "-"
        return f"{sign}{abs(bps)} bps"
    return f"{bps} bps"


def _cents_field(mapping: dict[str, Any], cents_key: str, usd_key: str) -> int:
    raw_c = mapping.get(cents_key)
    if isinstance(raw_c, int) and not isinstance(raw_c, bool):
        return raw_c
    raw_u = mapping.get(usd_key, 0.0)
    try:
        return _to_cents(_parse_strict_decimal(raw_u, usd_key))
    except ValueError:
        return 0


def _opt_float(mapping: dict[str, Any], key: str) -> float | None:
    val = mapping.get(key)
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float, Decimal)):
        fval = float(val)
        return fval if math.isfinite(fval) else None
    return None


def _safe_int(value: Any, default: int = 0) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if value is None or isinstance(value, bool):
        return default
    try:
        return int(value)
    except (ValueError, TypeError):
        return default


# ---------------------------------------------------------------------------
# RFC-8785 JCS Canonical JSON & RFC-6962 Domain-Separated SHA-256 Merkle Tree
# ---------------------------------------------------------------------------


def _jcs_normalize(obj: Any) -> Any:
    """RFC-8785 (JCS) compatible normalization so Python and JS hash identically."""
    if isinstance(obj, bool) or obj is None:
        return obj
    if isinstance(obj, Decimal):
        if obj == _ZERO:
            return 0
        if obj == obj.to_integral_value() and abs(obj) < Decimal("1e15"):
            return int(obj)
        return float(obj)
    if isinstance(obj, float):
        if obj == 0.0:
            return 0
        if obj.is_integer() and abs(obj) < 1e15:
            return int(obj)
        return obj
    if isinstance(obj, dict):
        return {str(k): _jcs_normalize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jcs_normalize(v) for v in obj]
    return obj


def _jcs_float_to_str(value: float) -> str:
    if not math.isfinite(value):
        raise ValueError(f"RFC 8785 JCS forbids non-finite float: {value!r}")
    if value == 0.0:
        return "0"
    sign = "-" if value < 0.0 else ""
    abs_val = -value if value < 0.0 else value
    rep = repr(abs_val)
    if "e" in rep or "E" in rep:
        mant, exp_s = rep.lower().split("e", 1)
        exp = int(exp_s)
    else:
        mant = rep
        exp = 0
    if "." in mant:
        dot = mant.index(".")
        frac_len = len(mant) - dot - 1
        mant_digits = mant[:dot] + mant[dot + 1:]
    else:
        frac_len = 0
        mant_digits = mant
    exp_total = exp - frac_len
    stripped = mant_digits.lstrip("0")
    if not stripped:
        return "0"
    digits = stripped.rstrip("0")
    trailing = len(stripped) - len(digits)
    exp_total += trailing
    k = len(digits)
    n = exp_total + k
    if k <= n <= 21:
        core = digits + ("0" * (n - k))
    elif 0 < n <= 21:
        core = f"{digits[:n]}.{digits[n:]}"
    elif -6 < n <= 0:
        core = f"0.{'0' * (-n)}{digits}"
    else:
        exp_out = n - 1
        exp_sign = "+" if exp_out >= 0 else ""
        core = f"{digits}e{exp_sign}{exp_out}" if k == 1 else f"{digits[0]}.{digits[1:]}e{exp_sign}{exp_out}"
    return f"{sign}{core}"


def _serialize_jcs(obj: Any) -> str:
    if obj is None:
        return "null"
    if isinstance(obj, bool):
        return "true" if obj else "false"
    if isinstance(obj, Decimal):
        if not obj.is_finite():
            raise ValueError(f"RFC 8785 JCS forbids non-finite Decimal: {obj!r}")
        return _jcs_float_to_str(float(obj))
    if isinstance(obj, int):
        return str(obj)
    if isinstance(obj, float):
        return _jcs_float_to_str(obj)
    if isinstance(obj, str):
        return json.dumps(obj, ensure_ascii=False)
    if isinstance(obj, dict):
        items = sorted(((str(k), v) for k, v in obj.items()), key=lambda kv: kv[0].encode("utf-16-be"))
        return "{" + ",".join(f"{json.dumps(k, ensure_ascii=False)}:{_serialize_jcs(v)}" for k, v in items) + "}"
    if isinstance(obj, (list, tuple)):
        return "[" + ",".join(_serialize_jcs(v) for v in obj) + "]"
    return json.dumps(str(obj), ensure_ascii=False)


def _canonical_json(obj: Any) -> str:
    """Canonical deterministic RFC-8785 JCS JSON string."""
    return _serialize_jcs(obj)


def _hash_leaf(data: bytes | str) -> str:
    """RFC-6962 domain-separated Merkle leaf hash: SHA-256(0x00 || payload)."""
    raw = data.encode("utf-8") if isinstance(data, str) else data
    return hashlib.sha256(_LEAF_PREFIX + raw).hexdigest()


def _hash_node(left_hex: str, right_hex: str) -> str:
    """RFC-6962 domain-separated internal node hash: SHA-256(0x01 || left || right)."""
    return hashlib.sha256(
        _NODE_PREFIX + bytes.fromhex(left_hex) + bytes.fromhex(right_hex)
    ).hexdigest()


def _merkle_root(leaf_hashes: list[str]) -> str:
    """Compute binary RFC-6962 §2.1 Merkle root (largest power-of-two split k < n)."""
    n = len(leaf_hashes)
    if n == 0:
        return _EMPTY_MERKLE_ROOT
    if n == 1:
        return leaf_hashes[0]
    k = 1 << ((n - 1).bit_length() - 1)
    return _hash_node(_merkle_root(leaf_hashes[:k]), _merkle_root(leaf_hashes[k:]))


# ---------------------------------------------------------------------------
# Deterministic Realistic Multi-Facility Demo Payload
# ---------------------------------------------------------------------------


def demo_debt_covenants_payload() -> dict[str, Any]:
    """Return a realistic, deterministic 4-facility commerce/SaaS debt & bank covenant payload.

    Financial Metrics (LTM / annualized):
      - `ebitda_usd`: `$480,000.00`
      - `cash_usd`: `$245,000.00`
      - `current_assets_usd`: `$610,000.00`
      - `current_liabilities_usd`: `$420,000.00`
      - `capex_usd`: `$40,000.00`
      - `cash_taxes_usd`: `$35,000.00`
      - `monthly_gmv_usd`: `$220,000.00`
      - `base_sofr_pct`: `4.75%`

    Debt Facilities (`$1,180,000.00` total outstanding principal):
      1. `TERM-01` (`TERM_LOAN`): SBA 7(a) Senior Term Loan — `$600,000.00` @ `8.50%` fixed, `36` mo
      2. `REV-01` (`REVOLVER`): Working Capital Credit Line — `$500,000.00` commitment,
         `$420,000.00` borrowing base, `$310,000.00` drawn (`$110,000.00` headroom),
         floating `SOFR + 325 bps`, `50 bps` undrawn commitment fee
      3. `RBF-01` (`RBF`): Shopify Capital Revenue-Based Advance — `$150,000.00` advance,
         `1.13x` factor (`$169,500.00` cap / `$19,500.00` fee), `12.0%` monthly GMV remittance
         (`$26,400.00/mo` -> 7-month payoff with ~42.98% effective annualized APR)
      4. `LEASE-01` (`EQUIPMENT_LEASE`): Warehouse Automation ASC 842 Lease — `$120,000.00` @
         `6.00%` implicit rate, `24` mo

    Bank Credit Agreement Covenants:
      - `DSCR >= 1.25x`, `FCCR >= 1.15x`, `LEVERAGE_RATIO <= 3.50x`,
        `MIN_LIQUIDITY >= $200,000.00`, `CURRENT_RATIO >= 1.20x`
    """
    return {
        "shop_name": _DEFAULT_SHOP,
        "period": _DEFAULT_PERIOD,
        "financial_metrics": {
            "ebitda_usd": 480_000.00,
            "cash_usd": 245_000.00,
            "current_assets_usd": 610_000.00,
            "current_liabilities_usd": 420_000.00,
            "capex_usd": 40_000.00,
            "cash_taxes_usd": 35_000.00,
            "monthly_gmv_usd": 220_000.00,
            "base_sofr_pct": 4.75,
        },
        "facilities": [
            {
                "facility_id": "TERM-01",
                "name": "SBA 7(a) Senior Term Loan",
                "lender": "First Commercial Bank",
                "facility_type": "TERM_LOAN",
                "opening_principal_usd": 600_000.00,
                "rate_type": "FIXED",
                "annual_rate_pct": 8.50,
                "remaining_months": 36,
            },
            {
                "facility_id": "REV-01",
                "name": "Working Capital Credit Line",
                "lender": "Pacific Commercial Credit",
                "facility_type": "REVOLVER",
                "commitment_usd": 500_000.00,
                "borrowing_base_usd": 420_000.00,
                "drawn_balance_usd": 310_000.00,
                "rate_type": "FLOATING",
                "spread_bps": 325,
                "undrawn_fee_bps": 50,
            },
            {
                "facility_id": "RBF-01",
                "name": "Shopify Capital Revenue-Based Advance",
                "lender": "Shopify Capital",
                "facility_type": "RBF",
                "opening_principal_usd": 150_000.00,
                "factor_rate": 1.13,
                "remittance_pct_of_gmv": 12.0,
            },
            {
                "facility_id": "LEASE-01",
                "name": "Warehouse Automation ASC 842 Lease",
                "lender": "Apex Robotics Leasing",
                "facility_type": "EQUIPMENT_LEASE",
                "opening_principal_usd": 120_000.00,
                "rate_type": "FIXED",
                "annual_rate_pct": 6.00,
                "remaining_months": 24,
            },
        ],
        "covenants": [
            {
                "code": "DSCR",
                "name": "Debt Service Coverage Ratio (DSCR)",
                "operator": ">=",
                "threshold": 1.25,
            },
            {
                "code": "FCCR",
                "name": "Fixed Charge Coverage Ratio (FCCR)",
                "operator": ">=",
                "threshold": 1.15,
            },
            {
                "code": "LEVERAGE_RATIO",
                "name": "Total Debt / EBITDA Leverage",
                "operator": "<=",
                "threshold": 3.50,
            },
            {
                "code": "MIN_LIQUIDITY",
                "name": "Minimum Unrestricted Cash Liquidity",
                "operator": ">=",
                "threshold": 200_000.00,
            },
            {
                "code": "CURRENT_RATIO",
                "name": "Current Ratio (Current Assets / Current Liabilities)",
                "operator": ">=",
                "threshold": 1.20,
            },
        ],
    }


# ---------------------------------------------------------------------------
# Strict Input Parsing & Normalization
# ---------------------------------------------------------------------------


def _parse_financial_metrics(payload: dict[str, Any]) -> dict[str, Any]:
    raw_metrics = payload.get("financial_metrics")
    if raw_metrics is None:
        raw_metrics = payload.get("metrics")
    if raw_metrics is None:
        raw_metrics = {}
    if not isinstance(raw_metrics, dict):
        raise ValueError(
            f"financial_metrics must be a dict, got {type(raw_metrics).__name__}"
        )

    ebitda_c = _parse_money_cents(
        raw_metrics,
        usd_keys=("ebitda_usd",),
        cents_keys=("ebitda_cents",),
        context="financial_metrics",
        allow_negative=True,
        allow_zero=True,
        default_cents=0,
    )
    cash_c = _parse_money_cents(
        raw_metrics,
        usd_keys=("cash_usd",),
        cents_keys=("cash_cents",),
        context="financial_metrics",
        allow_negative=False,
        allow_zero=True,
        default_cents=0,
    )
    curr_assets_c = _parse_money_cents(
        raw_metrics,
        usd_keys=("current_assets_usd",),
        cents_keys=("current_assets_cents",),
        context="financial_metrics",
        allow_negative=False,
        allow_zero=True,
        default_cents=0,
    )
    curr_liab_c = _parse_money_cents(
        raw_metrics,
        usd_keys=("current_liabilities_usd",),
        cents_keys=("current_liabilities_cents",),
        context="financial_metrics",
        allow_negative=False,
        allow_zero=True,
        default_cents=0,
    )
    capex_c = _parse_money_cents(
        raw_metrics,
        usd_keys=("capex_usd",),
        cents_keys=("capex_cents",),
        context="financial_metrics",
        allow_negative=False,
        allow_zero=True,
        default_cents=0,
    )
    cash_taxes_c = _parse_money_cents(
        raw_metrics,
        usd_keys=("cash_taxes_usd",),
        cents_keys=("cash_taxes_cents",),
        context="financial_metrics",
        allow_negative=False,
        allow_zero=True,
        default_cents=0,
    )
    monthly_gmv_c = _parse_money_cents(
        raw_metrics,
        usd_keys=("monthly_gmv_usd",),
        cents_keys=("monthly_gmv_cents",),
        context="financial_metrics",
        allow_negative=False,
        allow_zero=True,
        default_cents=0,
    )

    raw_sofr = raw_metrics.get("base_sofr_pct", 0)
    if raw_sofr is None:
        raw_sofr = 0
    base_sofr_dec = _parse_strict_decimal(raw_sofr, "financial_metrics.base_sofr_pct")
    if base_sofr_dec < _ZERO or base_sofr_dec > _HUNDRED:
        raise ValueError(
            f"financial_metrics.base_sofr_pct must be in [0, 100], got {raw_sofr!r}"
        )

    assert ebitda_c is not None
    assert cash_c is not None
    assert curr_assets_c is not None
    assert curr_liab_c is not None
    assert capex_c is not None
    assert cash_taxes_c is not None
    assert monthly_gmv_c is not None

    return {
        "ebitda_cents": ebitda_c,
        "cash_cents": cash_c,
        "current_assets_cents": curr_assets_c,
        "current_liabilities_cents": curr_liab_c,
        "capex_cents": capex_c,
        "cash_taxes_cents": cash_taxes_c,
        "monthly_gmv_cents": monthly_gmv_c,
        "base_sofr_pct": base_sofr_dec,
    }


def _parse_facilities(
    payload: dict[str, Any],
    *,
    default_monthly_gmv_cents: int,
) -> list[dict[str, Any]]:
    raw_facs = payload.get("facilities")
    if raw_facs is None:
        raw_facs = []
    if not isinstance(raw_facs, list):
        raise ValueError(f"facilities must be a list, got {type(raw_facs).__name__}")

    parsed: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for idx, entry in enumerate(raw_facs):
        ctx = f"facilities[{idx}]"
        if not isinstance(entry, dict):
            raise ValueError(f"{ctx} must be a dict, got {type(entry).__name__}")

        raw_type = _clean_single_line(entry.get("facility_type") or entry.get("type") or "").upper()
        if raw_type not in FACILITY_TYPES:
            raise ValueError(
                f"{ctx}.facility_type must be one of {FACILITY_TYPES}, got {entry.get('facility_type')!r}"
            )

        raw_id = _clean_single_line(entry.get("facility_id") or entry.get("id") or "")
        fac_id = raw_id or f"FAC-{idx + 1:02d}"
        if fac_id in seen_ids:
            raise ValueError(f"Duplicate facility_id {fac_id!r} at {ctx}")
        seen_ids.add(fac_id)

        name = _clean_single_line(entry.get("name") or fac_id)
        lender = _clean_single_line(entry.get("lender") or "Credit Provider")

        if raw_type in ("TERM_LOAN", "EQUIPMENT_LEASE"):
            princ_c = _parse_money_cents(
                entry,
                usd_keys=("opening_principal_usd", "principal_usd", "opening_lease_liability_usd"),
                cents_keys=("opening_principal_cents", "principal_cents", "opening_lease_liability_cents"),
                context=ctx,
                allow_negative=False,
                allow_zero=True,
                required=True,
            )
            assert princ_c is not None

            raw_months = entry.get("remaining_months")
            if raw_months is None:
                raw_months = entry.get("term_months")
            if raw_months is None:
                raise ValueError(f"{ctx}.remaining_months is required for {raw_type}")
            min_months = 1 if princ_c > 0 else 0
            remaining_months = _parse_strict_int(
                raw_months, f"{ctx}.remaining_months", min_value=min_months, max_value=600
            )

            raw_rate_type = _clean_single_line(entry.get("rate_type") or "").upper()
            if not raw_rate_type:
                raw_rate_type = (
                    "FLOATING"
                    if ("spread_bps" in entry and entry["spread_bps"] is not None and entry.get("annual_rate_pct") is None)
                    else "FIXED"
                )
            if raw_rate_type not in ("FIXED", "FLOATING"):
                raise ValueError(
                    f"{ctx}.rate_type must be 'FIXED' or 'FLOATING' for {raw_type}, got {raw_rate_type!r}"
                )

            annual_rate_dec: Decimal | None = None
            spread_bps: int | None = None
            if raw_rate_type == "FIXED":
                raw_rate = entry.get("annual_rate_pct")
                if raw_rate is None:
                    raw_rate = entry.get("implicit_rate_pct")
                if raw_rate is None:
                    raise ValueError(f"{ctx}.annual_rate_pct is required for FIXED {raw_type}")
                annual_rate_dec = _parse_strict_decimal(raw_rate, f"{ctx}.annual_rate_pct")
                if annual_rate_dec < _ZERO or annual_rate_dec > _HUNDRED:
                    raise ValueError(
                        f"{ctx}.annual_rate_pct must be in [0, 100], got {raw_rate!r}"
                    )
            else:
                raw_spread = entry.get("spread_bps")
                if raw_spread is None:
                    raise ValueError(f"{ctx}.spread_bps is required for FLOATING {raw_type}")
                spread_bps = _parse_strict_int(
                    raw_spread, f"{ctx}.spread_bps", min_value=0, max_value=10_000
                )

            parsed.append(
                {
                    "facility_id": fac_id,
                    "name": name,
                    "lender": lender,
                    "facility_type": raw_type,
                    "rate_type": raw_rate_type,
                    "is_floating": raw_rate_type == "FLOATING",
                    "opening_principal_cents": princ_c,
                    "annual_rate_pct": annual_rate_dec,
                    "spread_bps": spread_bps,
                    "remaining_months": remaining_months,
                }
            )

        elif raw_type == "REVOLVER":
            comm_c = _parse_money_cents(
                entry,
                usd_keys=("commitment_usd", "limit_usd"),
                cents_keys=("commitment_cents", "limit_cents"),
                context=ctx,
                allow_negative=False,
                allow_zero=True,
                required=True,
            )
            assert comm_c is not None

            bb_c = _parse_money_cents(
                entry,
                usd_keys=("borrowing_base_usd",),
                cents_keys=("borrowing_base_cents",),
                context=ctx,
                allow_negative=False,
                allow_zero=True,
                required=False,
                default_cents=comm_c,
            )
            assert bb_c is not None

            drawn_c = _parse_money_cents(
                entry,
                usd_keys=("drawn_balance_usd", "opening_principal_usd", "drawn_usd"),
                cents_keys=("drawn_balance_cents", "opening_principal_cents", "drawn_cents"),
                context=ctx,
                allow_negative=False,
                allow_zero=True,
                required=False,
                default_cents=0,
            )
            assert drawn_c is not None

            raw_rate_type = _clean_single_line(entry.get("rate_type") or "").upper()
            if not raw_rate_type:
                raw_rate_type = (
                    "FIXED"
                    if (entry.get("annual_rate_pct") is not None and entry.get("spread_bps") is None)
                    else "FLOATING"
                )
            if raw_rate_type not in ("FIXED", "FLOATING"):
                raise ValueError(
                    f"{ctx}.rate_type must be 'FIXED' or 'FLOATING' for REVOLVER, got {raw_rate_type!r}"
                )

            annual_rate_dec = None
            spread_bps = None
            if raw_rate_type == "FLOATING":
                raw_spread = entry.get("spread_bps", 0)
                if raw_spread is None:
                    raw_spread = 0
                spread_bps = _parse_strict_int(
                    raw_spread, f"{ctx}.spread_bps", min_value=0, max_value=10_000
                )
            else:
                raw_rate = entry.get("annual_rate_pct")
                if raw_rate is None:
                    raise ValueError(f"{ctx}.annual_rate_pct is required for FIXED REVOLVER")
                annual_rate_dec = _parse_strict_decimal(raw_rate, f"{ctx}.annual_rate_pct")
                if annual_rate_dec < _ZERO or annual_rate_dec > _HUNDRED:
                    raise ValueError(
                        f"{ctx}.annual_rate_pct must be in [0, 100], got {raw_rate!r}"
                    )

            raw_ufee = entry.get("undrawn_fee_bps", 0)
            if raw_ufee is None:
                raw_ufee = 0
            undrawn_fee_bps = _parse_strict_int(
                raw_ufee, f"{ctx}.undrawn_fee_bps", min_value=0, max_value=5_000
            )

            parsed.append(
                {
                    "facility_id": fac_id,
                    "name": name,
                    "lender": lender,
                    "facility_type": "REVOLVER",
                    "rate_type": raw_rate_type,
                    "is_floating": raw_rate_type == "FLOATING",
                    "opening_principal_cents": drawn_c,
                    "commitment_cents": comm_c,
                    "borrowing_base_cents": bb_c,
                    "drawn_balance_cents": drawn_c,
                    "annual_rate_pct": annual_rate_dec,
                    "spread_bps": spread_bps,
                    "undrawn_fee_bps": undrawn_fee_bps,
                }
            )

        else:  # RBF
            adv_c = _parse_money_cents(
                entry,
                usd_keys=("opening_principal_usd", "advance_usd", "principal_usd"),
                cents_keys=("opening_principal_cents", "advance_cents", "principal_cents"),
                context=ctx,
                allow_negative=False,
                allow_zero=True,
                required=True,
            )
            assert adv_c is not None

            raw_factor = entry.get("factor_rate")
            if raw_factor is None:
                raise ValueError(f"{ctx}.factor_rate is required for RBF")
            factor_dec = _parse_strict_decimal(raw_factor, f"{ctx}.factor_rate")
            if factor_dec < _ONE or factor_dec > Decimal("10"):
                raise ValueError(
                    f"{ctx}.factor_rate must be in [1.0, 10.0], got {raw_factor!r}"
                )

            explicit_remit_c = _parse_money_cents(
                entry,
                usd_keys=("monthly_remittance_usd",),
                cents_keys=("monthly_remittance_cents",),
                context=ctx,
                allow_negative=False,
                allow_zero=True,
                required=False,
                default_cents=None,
            )
            fac_gmv_c = _parse_money_cents(
                entry,
                usd_keys=("monthly_gmv_usd",),
                cents_keys=("monthly_gmv_cents",),
                context=ctx,
                allow_negative=False,
                allow_zero=True,
                required=False,
                default_cents=default_monthly_gmv_cents,
            )
            assert fac_gmv_c is not None

            raw_remit_pct = entry.get("remittance_pct_of_gmv")
            if raw_remit_pct is None:
                raw_remit_pct = entry.get("holdback_pct")
            remit_pct_dec: Decimal | None = None
            if raw_remit_pct is not None:
                remit_pct_dec = _parse_strict_decimal(
                    raw_remit_pct, f"{ctx}.remittance_pct_of_gmv"
                )
                if remit_pct_dec <= _ZERO or remit_pct_dec > _HUNDRED:
                    raise ValueError(
                        f"{ctx}.remittance_pct_of_gmv must be in (0, 100], got {raw_remit_pct!r}"
                    )

            if explicit_remit_c is not None:
                monthly_remit_c = explicit_remit_c
            elif remit_pct_dec is not None:
                monthly_remit_c = _round_int_half_up(
                    Decimal(fac_gmv_c) * remit_pct_dec / _HUNDRED
                )
            else:
                if adv_c > 0:
                    raise ValueError(
                        f"{ctx} requires remittance_pct_of_gmv or monthly_remittance_usd for RBF"
                    )
                monthly_remit_c = 0

            if adv_c > 0 and monthly_remit_c <= 0:
                raise ValueError(
                    f"{ctx} RBF monthly remittance must be > 0 when opening principal > 0"
                )

            parsed.append(
                {
                    "facility_id": fac_id,
                    "name": name,
                    "lender": lender,
                    "facility_type": "RBF",
                    "rate_type": "FACTOR",
                    "is_floating": False,
                    "opening_principal_cents": adv_c,
                    "factor_rate": factor_dec,
                    "remittance_pct_of_gmv": remit_pct_dec,
                    "monthly_gmv_cents": fac_gmv_c,
                    "monthly_remittance_cents": monthly_remit_c,
                }
            )

    return parsed


def _parse_covenants(payload: dict[str, Any]) -> list[dict[str, Any]]:
    raw_covs = payload.get("covenants")
    if raw_covs is None:
        return [dict(spec) for spec in _DEFAULT_COVENANT_SPECS]
    if not isinstance(raw_covs, list):
        raise ValueError(f"covenants must be a list, got {type(raw_covs).__name__}")

    parsed: list[dict[str, Any]] = []
    seen_codes: set[str] = set()
    for idx, entry in enumerate(raw_covs):
        ctx = f"covenants[{idx}]"
        if not isinstance(entry, dict):
            raise ValueError(f"{ctx} must be a dict, got {type(entry).__name__}")
        code = _clean_single_line(entry.get("code") or "").upper()
        if code not in COVENANT_CODES:
            raise ValueError(
                f"{ctx}.code must be one of {COVENANT_CODES}, got {entry.get('code')!r}"
            )
        if code in seen_codes:
            raise ValueError(f"Duplicate covenant code {code!r} at {ctx}")
        seen_codes.add(code)

        default_spec = _COVENANT_DEFAULTS_BY_CODE[code]
        name = _clean_single_line(entry.get("name") or default_spec["name"])
        operator = _clean_single_line(entry.get("operator") or default_spec["operator"])
        if operator not in (">=", "<=", ">", "<"):
            raise ValueError(
                f"{ctx}.operator must be one of ('>=', '<=', '>', '<'), got {operator!r}"
            )
        raw_thresh = entry.get("threshold")
        if raw_thresh is None:
            raw_thresh = entry.get("floor_usd")
        if raw_thresh is None:
            raw_thresh = default_spec["threshold"]
        thresh_dec = _parse_strict_decimal(raw_thresh, f"{ctx}.threshold")
        if thresh_dec < _ZERO:
            raise ValueError(f"{ctx}.threshold must be >= 0, got {raw_thresh!r}")

        parsed.append(
            {
                "code": code,
                "name": name,
                "operator": operator,
                "threshold": thresh_dec,
            }
        )
    return parsed


# ---------------------------------------------------------------------------
# Exact Amortization, Revolver & RBF IRR Computation Engines
# ---------------------------------------------------------------------------


def _solve_monthly_irr_decimal(
    opening_principal_cents: int,
    monthly_payments_cents: list[int],
) -> Decimal:
    """Solve exact monthly IRR `r_m >= 0` such that `sum(C_t / (1 + r_m)^t) == P_0`.

    Because every payment `C_t >= 0` and `sum(C_t) >= P_0 > 0`, NPV(r) is strictly
    monotonically decreasing on `[0, +inf)`, guaranteeing unique convergence via bisection
    with zero floating-point drift.
    """
    if opening_principal_cents <= 0 or not monthly_payments_cents:
        return _ZERO
    total_paid = sum(monthly_payments_cents)
    if total_paid <= opening_principal_cents:
        return _ZERO

    target = Decimal(opening_principal_cents)
    payments = [Decimal(c) for c in monthly_payments_cents]

    with localcontext() as ctx:
        ctx.prec = 50

        def _npv(rate: Decimal) -> Decimal:
            one_plus_r = _ONE + rate
            factor = _ONE
            acc = _ZERO
            for pmt in payments:
                factor *= one_plus_r
                acc += pmt / factor
            return acc - target

        low = _ZERO
        high = Decimal("0.50")
        while _npv(high) > _ZERO:
            high *= Decimal(2)
            if high > Decimal("10000"):
                break

        for _ in range(120):
            mid = (low + high) / Decimal(2)
            val = _npv(mid)
            if val == _ZERO:
                return mid
            if val > _ZERO:
                low = mid
            else:
                high = mid
        return (low + high) / Decimal(2)


def _build_amortizing_schedule(
    opening_principal_cents: int,
    effective_annual_rate_pct: Decimal,
    remaining_months: int,
) -> list[dict[str, Any]]:
    """Build an exact level-payment monthly amortization schedule clearing principal to `0c`."""
    if opening_principal_cents == 0 or remaining_months == 0:
        return []

    with localcontext() as ctx:
        ctx.prec = 50
        monthly_rate = effective_annual_rate_pct / _HUNDRED / _TWELVE
        p0_dec = Decimal(opening_principal_cents)
        if monthly_rate == _ZERO:
            level_pmt_cents = _round_int_half_up(p0_dec / Decimal(remaining_months))
        else:
            growth = (_ONE + monthly_rate) ** remaining_months
            pmt_exact = p0_dec * (monthly_rate * growth) / (growth - _ONE)
            level_pmt_cents = _round_int_half_up(pmt_exact)

    schedule: list[dict[str, Any]] = []
    balance_c = opening_principal_cents

    with localcontext() as ctx:
        ctx.prec = 50
        monthly_rate = effective_annual_rate_pct / _HUNDRED / _TWELVE
        for m in range(1, remaining_months + 1):
            opening_c = balance_c
            interest_c = _round_int_half_up(Decimal(opening_c) * monthly_rate)
            if m == remaining_months:
                principal_c = opening_c
                payment_c = principal_c + interest_c
            else:
                principal_c = level_pmt_cents - interest_c
                if principal_c > opening_c:
                    principal_c = opening_c
                elif principal_c < 0:
                    principal_c = 0
                payment_c = principal_c + interest_c
            ending_c = opening_c - principal_c
            schedule.append(
                {
                    "period": m,
                    "opening_balance_cents": opening_c,
                    "opening_balance_usd": _cents_to_usd(opening_c),
                    "payment_cents": payment_c,
                    "payment_usd": _cents_to_usd(payment_c),
                    "principal_cents": principal_c,
                    "principal_usd": _cents_to_usd(principal_c),
                    "interest_cents": interest_c,
                    "interest_usd": _cents_to_usd(interest_c),
                    "fee_cents": 0,
                    "fee_usd": 0.0,
                    "interest_or_fee_cents": interest_c,
                    "interest_or_fee_usd": _cents_to_usd(interest_c),
                    "ending_balance_cents": ending_c,
                    "ending_balance_usd": _cents_to_usd(ending_c),
                }
            )
            balance_c = ending_c

    return schedule


def _build_rbf_schedule(
    opening_principal_cents: int,
    factor_rate: Decimal,
    monthly_remittance_cents: int,
) -> tuple[list[dict[str, Any]], int, int]:
    """Build an exact month-by-month RBF payoff schedule with `0c` residual.

    Returns `(schedule, total_payback_cents, total_fee_cents)`.
    """
    if opening_principal_cents == 0:
        return [], 0, 0

    total_payback_c = _round_int_half_up(Decimal(opening_principal_cents) * factor_rate)
    if total_payback_c < opening_principal_cents:
        total_payback_c = opening_principal_cents
    total_fee_c = total_payback_c - opening_principal_cents

    schedule: list[dict[str, Any]] = []
    rem_principal_c = opening_principal_cents
    rem_fee_c = total_fee_c
    period = 0

    with localcontext() as ctx:
        ctx.prec = 50
        princ_total_dec = Decimal(opening_principal_cents)
        payback_total_dec = Decimal(total_payback_c)

        while rem_principal_c + rem_fee_c > 0:
            period += 1
            if period > _MAX_RBF_PAYOFF_MONTHS:
                raise ValueError(
                    f"RBF payoff exceeds {_MAX_RBF_PAYOFF_MONTHS} months; increase monthly remittance"
                )
            opening_c = rem_principal_c
            rem_payback_c = rem_principal_c + rem_fee_c
            if monthly_remittance_cents >= rem_payback_c:
                # Final cleanup payment clears both remaining principal and remaining fee to exact 0c
                principal_c = rem_principal_c
                fee_c = rem_fee_c
                payment_c = principal_c + fee_c
            else:
                payment_c = monthly_remittance_cents
                principal_c = _round_int_half_up(
                    Decimal(payment_c) * princ_total_dec / payback_total_dec
                )
                if principal_c > rem_principal_c:
                    principal_c = rem_principal_c
                elif principal_c < 0:
                    principal_c = 0
                fee_c = payment_c - principal_c
                if fee_c > rem_fee_c:
                    fee_c = rem_fee_c
                    principal_c = payment_c - fee_c
                elif fee_c < 0:
                    fee_c = 0
                    principal_c = payment_c

            ending_c = opening_c - principal_c
            schedule.append(
                {
                    "period": period,
                    "opening_balance_cents": opening_c,
                    "opening_balance_usd": _cents_to_usd(opening_c),
                    "payment_cents": payment_c,
                    "payment_usd": _cents_to_usd(payment_c),
                    "principal_cents": principal_c,
                    "principal_usd": _cents_to_usd(principal_c),
                    "interest_cents": 0,
                    "interest_usd": 0.0,
                    "fee_cents": fee_c,
                    "fee_usd": _cents_to_usd(fee_c),
                    "interest_or_fee_cents": fee_c,
                    "interest_or_fee_usd": _cents_to_usd(fee_c),
                    "ending_balance_cents": ending_c,
                    "ending_balance_usd": _cents_to_usd(ending_c),
                }
            )
            rem_principal_c = ending_c
            rem_fee_c -= fee_c

    return schedule, total_payback_c, total_fee_c


def _evaluate_facility(
    spec: dict[str, Any],
    *,
    base_sofr_pct: Decimal,
    sofr_shock_bps: int,
) -> dict[str, Any]:
    """Compute exact schedule, annual debt service, APR, and conservation proof for one facility."""
    ftype = str(spec["facility_type"])
    opening_c = int(spec["opening_principal_cents"])
    is_floating = bool(spec["is_floating"])

    if ftype in ("TERM_LOAN", "EQUIPMENT_LEASE"):
        if is_floating:
            spread_bps = int(spec["spread_bps"])
            eff_rate_dec = max(
                _ZERO,
                base_sofr_pct
                + (Decimal(spread_bps) / _HUNDRED)
                + (Decimal(sofr_shock_bps) / _HUNDRED),
            )
        else:
            spread_bps = None
            eff_rate_dec = spec["annual_rate_pct"]

        remaining_months = int(spec["remaining_months"])
        schedule = _build_amortizing_schedule(opening_c, eff_rate_dec, remaining_months)

        # Verify exact 0c amortization conservation
        row_checks_ok = all(
            (r["opening_balance_cents"] - r["principal_cents"] == r["ending_balance_cents"])
            and (r["payment_cents"] == r["principal_cents"] + r["interest_or_fee_cents"])
            and (r["interest_or_fee_cents"] == r["interest_cents"] + r["fee_cents"])
            for r in schedule
        )
        chain_ok = all(
            schedule[i]["opening_balance_cents"] == schedule[i - 1]["ending_balance_cents"]
            for i in range(1, len(schedule))
        )
        sum_princ_c = sum(int(r["principal_cents"]) for r in schedule)
        terminal_zero_ok = (len(schedule) == 0 and opening_c == 0) or (
            len(schedule) > 0 and schedule[-1]["ending_balance_cents"] == 0
        )
        sched_ok = row_checks_ok and chain_ok and (sum_princ_c == opening_c) and terminal_zero_ok

        first_12 = schedule[:12]
        ann_princ_c = sum(int(r["principal_cents"]) for r in first_12)
        ann_int_c = sum(int(r["interest_cents"]) for r in first_12)
        ann_fee_c = sum(int(r["fee_cents"]) for r in first_12)
        ann_ds_c = ann_princ_c + ann_int_c + ann_fee_c

        tot_payback_c = sum(int(r["payment_cents"]) for r in schedule)
        tot_int_c = sum(int(r["interest_cents"]) for r in schedule)
        tot_fee_c = 0
        end_12m_c = first_12[-1]["ending_balance_cents"] if first_12 else 0
        m1_pmt_c = schedule[0]["payment_cents"] if schedule else 0

        eff_apr_pct = _dec_to_float_2dp(eff_rate_dec)
        with localcontext() as ctx:
            ctx.prec = 30
            m_rate = eff_rate_dec / _HUNDRED / _TWELVE
            eff_ear_dec = ((_ONE + m_rate) ** 12 - _ONE) * _HUNDRED
        eff_ear_pct = _dec_to_float_2dp(eff_ear_dec)

        return {
            "facility_id": spec["facility_id"],
            "name": spec["name"],
            "lender": spec["lender"],
            "facility_type": ftype,
            "rate_type": spec["rate_type"],
            "is_floating": is_floating,
            "opening_principal_cents": opening_c,
            "opening_principal_usd": _cents_to_usd(opening_c),
            "ending_12m_balance_cents": end_12m_c,
            "ending_12m_balance_usd": _cents_to_usd(end_12m_c),
            "stated_rate_pct": eff_apr_pct,
            "effective_apr_pct": eff_apr_pct,
            "effective_ear_pct": eff_ear_pct,
            "spread_bps": spread_bps,
            "undrawn_fee_bps": None,
            "commitment_cents": None,
            "commitment_usd": None,
            "borrowing_base_cents": None,
            "borrowing_base_usd": None,
            "drawn_balance_cents": None,
            "drawn_balance_usd": None,
            "availability_cents": None,
            "availability_usd": None,
            "overdraw_cents": 0,
            "overdraw_usd": 0.0,
            "factor_rate": None,
            "remittance_pct_of_gmv": None,
            "total_payback_cents": tot_payback_c,
            "total_payback_usd": _cents_to_usd(tot_payback_c),
            "total_interest_cents": tot_int_c,
            "total_interest_usd": _cents_to_usd(tot_int_c),
            "total_fee_cents": tot_fee_c,
            "total_fee_usd": _cents_to_usd(tot_fee_c),
            "remaining_months": remaining_months,
            "payoff_months": len(schedule) if opening_c > 0 else 0,
            "monthly_payment_cents": m1_pmt_c,
            "monthly_payment_usd": _cents_to_usd(m1_pmt_c),
            "annual_principal_cents": ann_princ_c,
            "annual_principal_usd": _cents_to_usd(ann_princ_c),
            "annual_interest_cents": ann_int_c,
            "annual_interest_usd": _cents_to_usd(ann_int_c),
            "annual_fees_cents": ann_fee_c,
            "annual_fees_usd": _cents_to_usd(ann_fee_c),
            "annual_debt_service_cents": ann_ds_c,
            "annual_debt_service_usd": _cents_to_usd(ann_ds_c),
            "schedule_conservation_verified": sched_ok,
            "amortization_schedule": schedule,
        }

    if ftype == "REVOLVER":
        comm_c = int(spec["commitment_cents"])
        bb_c = int(spec["borrowing_base_cents"])
        drawn_c = int(spec["drawn_balance_cents"])
        undrawn_fee_bps = int(spec["undrawn_fee_bps"])

        effective_limit_c = min(comm_c, bb_c)
        raw_headroom_c = effective_limit_c - drawn_c
        availability_c = max(0, raw_headroom_c)
        overdraw_c = max(0, drawn_c - effective_limit_c)
        undrawn_comm_c = max(0, comm_c - drawn_c)

        if is_floating:
            spread_bps = int(spec["spread_bps"])
            eff_rate_dec = max(
                _ZERO,
                base_sofr_pct
                + (Decimal(spread_bps) / _HUNDRED)
                + (Decimal(sofr_shock_bps) / _HUNDRED),
            )
        else:
            spread_bps = None
            eff_rate_dec = spec["annual_rate_pct"]

        ann_int_c = _round_int_half_up(Decimal(drawn_c) * eff_rate_dec / _HUNDRED)
        ann_fee_c = _round_int_half_up(
            Decimal(undrawn_comm_c) * Decimal(undrawn_fee_bps) / _TEN_THOUSAND
        )
        ann_princ_c = 0
        ann_ds_c = ann_int_c + ann_fee_c

        monthly_ints = _distribute_cents_even(ann_int_c, 12)
        monthly_fees = _distribute_cents_even(ann_fee_c, 12)

        schedule = []
        for m in range(1, 13):
            mi = monthly_ints[m - 1]
            mf = monthly_fees[m - 1]
            pmt_c = mi + mf
            schedule.append(
                {
                    "period": m,
                    "opening_balance_cents": drawn_c,
                    "opening_balance_usd": _cents_to_usd(drawn_c),
                    "payment_cents": pmt_c,
                    "payment_usd": _cents_to_usd(pmt_c),
                    "principal_cents": 0,
                    "principal_usd": 0.0,
                    "interest_cents": mi,
                    "interest_usd": _cents_to_usd(mi),
                    "fee_cents": mf,
                    "fee_usd": _cents_to_usd(mf),
                    "interest_or_fee_cents": pmt_c,
                    "interest_or_fee_usd": _cents_to_usd(pmt_c),
                    "ending_balance_cents": drawn_c,
                    "ending_balance_usd": _cents_to_usd(drawn_c),
                }
            )

        sched_ok = (
            sum(int(r["interest_cents"]) for r in schedule) == ann_int_c
            and sum(int(r["fee_cents"]) for r in schedule) == ann_fee_c
            and all(
                (r["opening_balance_cents"] - r["principal_cents"] == r["ending_balance_cents"])
                and (r["payment_cents"] == r["principal_cents"] + r["interest_or_fee_cents"])
                for r in schedule
            )
        )

        stated_rate_pct = _dec_to_float_2dp(eff_rate_dec)
        if drawn_c > 0:
            all_in_apr_dec = (Decimal(ann_int_c + ann_fee_c) * _HUNDRED) / Decimal(drawn_c)
            eff_apr_pct = _dec_to_float_2dp(all_in_apr_dec)
            with localcontext() as ctx:
                ctx.prec = 30
                eff_ear_dec = ((_ONE + all_in_apr_dec / _HUNDRED / _TWELVE) ** 12 - _ONE) * _HUNDRED
            eff_ear_pct = _dec_to_float_2dp(eff_ear_dec)
        else:
            eff_apr_pct = stated_rate_pct
            eff_ear_pct = stated_rate_pct

        m1_pmt_c = schedule[0]["payment_cents"] if schedule else 0

        return {
            "facility_id": spec["facility_id"],
            "name": spec["name"],
            "lender": spec["lender"],
            "facility_type": "REVOLVER",
            "rate_type": spec["rate_type"],
            "is_floating": is_floating,
            "opening_principal_cents": drawn_c,
            "opening_principal_usd": _cents_to_usd(drawn_c),
            "ending_12m_balance_cents": drawn_c,
            "ending_12m_balance_usd": _cents_to_usd(drawn_c),
            "stated_rate_pct": stated_rate_pct,
            "effective_apr_pct": eff_apr_pct,
            "effective_ear_pct": eff_ear_pct,
            "spread_bps": spread_bps,
            "undrawn_fee_bps": undrawn_fee_bps,
            "commitment_cents": comm_c,
            "commitment_usd": _cents_to_usd(comm_c),
            "borrowing_base_cents": bb_c,
            "borrowing_base_usd": _cents_to_usd(bb_c),
            "drawn_balance_cents": drawn_c,
            "drawn_balance_usd": _cents_to_usd(drawn_c),
            "availability_cents": availability_c,
            "availability_usd": _cents_to_usd(availability_c),
            "overdraw_cents": overdraw_c,
            "overdraw_usd": _cents_to_usd(overdraw_c),
            "factor_rate": None,
            "remittance_pct_of_gmv": None,
            "total_payback_cents": ann_ds_c,
            "total_payback_usd": _cents_to_usd(ann_ds_c),
            "total_interest_cents": ann_int_c,
            "total_interest_usd": _cents_to_usd(ann_int_c),
            "total_fee_cents": ann_fee_c,
            "total_fee_usd": _cents_to_usd(ann_fee_c),
            "remaining_months": 12,
            "payoff_months": None,
            "monthly_payment_cents": m1_pmt_c,
            "monthly_payment_usd": _cents_to_usd(m1_pmt_c),
            "annual_principal_cents": ann_princ_c,
            "annual_principal_usd": _cents_to_usd(ann_princ_c),
            "annual_interest_cents": ann_int_c,
            "annual_interest_usd": _cents_to_usd(ann_int_c),
            "annual_fees_cents": ann_fee_c,
            "annual_fees_usd": _cents_to_usd(ann_fee_c),
            "annual_debt_service_cents": ann_ds_c,
            "annual_debt_service_usd": _cents_to_usd(ann_ds_c),
            "schedule_conservation_verified": sched_ok,
            "amortization_schedule": schedule,
        }

    # RBF
    factor_dec: Decimal = spec["factor_rate"]
    monthly_remit_c = int(spec["monthly_remittance_cents"])
    schedule, total_payback_c, total_fee_c = _build_rbf_schedule(
        opening_c, factor_dec, monthly_remit_c
    )

    row_checks_ok = all(
        (r["opening_balance_cents"] - r["principal_cents"] == r["ending_balance_cents"])
        and (r["payment_cents"] == r["principal_cents"] + r["interest_or_fee_cents"])
        and (r["interest_or_fee_cents"] == r["interest_cents"] + r["fee_cents"])
        for r in schedule
    )
    chain_ok = all(
        schedule[i]["opening_balance_cents"] == schedule[i - 1]["ending_balance_cents"]
        for i in range(1, len(schedule))
    )
    sum_princ_c = sum(int(r["principal_cents"]) for r in schedule)
    sum_fee_c = sum(int(r["fee_cents"]) for r in schedule)
    sum_pmt_c = sum(int(r["payment_cents"]) for r in schedule)
    terminal_zero_ok = (len(schedule) == 0 and opening_c == 0) or (
        len(schedule) > 0 and schedule[-1]["ending_balance_cents"] == 0
    )
    sched_ok = (
        row_checks_ok
        and chain_ok
        and (sum_princ_c == opening_c)
        and (sum_fee_c == total_fee_c)
        and (sum_pmt_c == total_payback_c)
        and terminal_zero_ok
    )

    # Exact Truth-in-Lending nominal IRR APR (12 * r_m) & Compounded EAR ((1 + r_m)^12 - 1)
    pmt_list = [int(r["payment_cents"]) for r in schedule]
    monthly_irr = _solve_monthly_irr_decimal(opening_c, pmt_list)
    with localcontext() as ctx:
        ctx.prec = 30
        eff_apr_dec = monthly_irr * _TWELVE * _HUNDRED
        eff_ear_dec = ((_ONE + monthly_irr) ** 12 - _ONE) * _HUNDRED
    eff_apr_pct = _dec_to_float_2dp(eff_apr_dec)
    eff_ear_pct = _dec_to_float_2dp(eff_ear_dec)

    first_12 = schedule[:12]
    ann_princ_c = sum(int(r["principal_cents"]) for r in first_12)
    ann_int_c = 0
    ann_fee_c = sum(int(r["fee_cents"]) for r in first_12)
    ann_ds_c = ann_princ_c + ann_int_c + ann_fee_c
    end_12m_c = first_12[-1]["ending_balance_cents"] if first_12 else 0
    m1_pmt_c = schedule[0]["payment_cents"] if schedule else 0

    remit_pct_val = (
        _dec_to_float_2dp(spec["remittance_pct_of_gmv"])
        if spec["remittance_pct_of_gmv"] is not None
        else None
    )

    return {
        "facility_id": spec["facility_id"],
        "name": spec["name"],
        "lender": spec["lender"],
        "facility_type": "RBF",
        "rate_type": "FACTOR",
        "is_floating": False,
        "opening_principal_cents": opening_c,
        "opening_principal_usd": _cents_to_usd(opening_c),
        "ending_12m_balance_cents": end_12m_c,
        "ending_12m_balance_usd": _cents_to_usd(end_12m_c),
        "stated_rate_pct": None,
        "effective_apr_pct": eff_apr_pct,
        "effective_ear_pct": eff_ear_pct,
        "spread_bps": None,
        "undrawn_fee_bps": None,
        "commitment_cents": None,
        "commitment_usd": None,
        "borrowing_base_cents": None,
        "borrowing_base_usd": None,
        "drawn_balance_cents": None,
        "drawn_balance_usd": None,
        "availability_cents": None,
        "availability_usd": None,
        "overdraw_cents": 0,
        "overdraw_usd": 0.0,
        "factor_rate": float(factor_dec),
        "remittance_pct_of_gmv": remit_pct_val,
        "total_payback_cents": total_payback_c,
        "total_payback_usd": _cents_to_usd(total_payback_c),
        "total_interest_cents": 0,
        "total_interest_usd": 0.0,
        "total_fee_cents": total_fee_c,
        "total_fee_usd": _cents_to_usd(total_fee_c),
        "remaining_months": len(schedule),
        "payoff_months": len(schedule),
        "monthly_payment_cents": m1_pmt_c,
        "monthly_payment_usd": _cents_to_usd(m1_pmt_c),
        "annual_principal_cents": ann_princ_c,
        "annual_principal_usd": _cents_to_usd(ann_princ_c),
        "annual_interest_cents": ann_int_c,
        "annual_interest_usd": _cents_to_usd(ann_int_c),
        "annual_fees_cents": ann_fee_c,
        "annual_fees_usd": _cents_to_usd(ann_fee_c),
        "annual_debt_service_cents": ann_ds_c,
        "annual_debt_service_usd": _cents_to_usd(ann_ds_c),
        "schedule_conservation_verified": sched_ok,
        "amortization_schedule": schedule,
    }


# ---------------------------------------------------------------------------
# Covenant Evaluation, EBITDA Cushion & Portfolio Aggregation
# ---------------------------------------------------------------------------


def _compare_covenant(actual: Decimal, operator: str, threshold: Decimal) -> bool:
    if operator == ">=":
        return actual >= threshold
    if operator == "<=":
        return actual <= threshold
    if operator == ">":
        return actual > threshold
    return actual < threshold


def _evaluate_covenants(
    covenant_specs: list[dict[str, Any]],
    *,
    ebitda_cents: int,
    fixed_charge_ebitda_cents: int,
    total_debt_cents: int,
    annual_debt_service_cents: int,
    cash_cents: int,
    current_assets_cents: int,
    current_liabilities_cents: int,
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []

    for spec in covenant_specs:
        code = str(spec["code"])
        name = str(spec["name"])
        operator = str(spec["operator"])
        threshold_dec: Decimal = spec["threshold"]

        unit = "usd" if code == "MIN_LIQUIDITY" else "x"
        actual_dec: Decimal | None = None
        passed = True

        if code == "DSCR":
            if annual_debt_service_cents > 0:
                actual_dec = Decimal(ebitda_cents) / Decimal(annual_debt_service_cents)
                passed = _compare_covenant(actual_dec, operator, threshold_dec)
            else:
                actual_dec = None
                passed = ebitda_cents >= 0 if operator in (">=", ">") else True

        elif code == "FCCR":
            if annual_debt_service_cents > 0:
                actual_dec = Decimal(fixed_charge_ebitda_cents) / Decimal(
                    annual_debt_service_cents
                )
                passed = _compare_covenant(actual_dec, operator, threshold_dec)
            else:
                actual_dec = None
                passed = fixed_charge_ebitda_cents >= 0 if operator in (">=", ">") else True

        elif code == "LEVERAGE_RATIO":
            if total_debt_cents == 0:
                actual_dec = _ZERO
                passed = _compare_covenant(actual_dec, operator, threshold_dec)
            elif ebitda_cents <= 0:
                actual_dec = None
                passed = False
            else:
                actual_dec = Decimal(total_debt_cents) / Decimal(ebitda_cents)
                passed = _compare_covenant(actual_dec, operator, threshold_dec)

        elif code == "MIN_LIQUIDITY":
            actual_dec = Decimal(cash_cents) / _HUNDRED
            passed = _compare_covenant(actual_dec, operator, threshold_dec)

        else:  # CURRENT_RATIO
            if current_liabilities_cents > 0:
                actual_dec = Decimal(current_assets_cents) / Decimal(current_liabilities_cents)
                passed = _compare_covenant(actual_dec, operator, threshold_dec)
            else:
                actual_dec = None
                passed = current_assets_cents >= 0 if operator in (">=", ">") else True

        headroom_dec: Decimal | None = None
        headroom_pct_dec: Decimal | None = None
        if actual_dec is not None:
            if operator in (">=", ">"):
                headroom_dec = actual_dec - threshold_dec
            else:
                headroom_dec = threshold_dec - actual_dec
            if threshold_dec > _ZERO:
                headroom_pct_dec = (headroom_dec / threshold_dec) * _HUNDRED

        if not passed:
            cov_status = "BREACH"
        elif (
            headroom_dec is not None
            and threshold_dec > _ZERO
            and (headroom_dec / threshold_dec) < _TIGHT_HEADROOM_RATIO
        ):
            cov_status = "WATCH"
        else:
            cov_status = "PASS"

        results.append(
            {
                "code": code,
                "name": name,
                "operator": operator,
                "unit": unit,
                "actual": _dec_to_float_2dp(actual_dec) if actual_dec is not None else None,
                "threshold": _dec_to_float_2dp(threshold_dec),
                "headroom": _dec_to_float_2dp(headroom_dec) if headroom_dec is not None else None,
                "headroom_pct": (
                    _dec_to_float_2dp(headroom_pct_dec) if headroom_pct_dec is not None else None
                ),
                "status": cov_status,
            }
        )

    return results


def _compute_ebitda_cushion(
    covenant_specs: list[dict[str, Any]],
    *,
    ebitda_cents: int,
    capex_cents: int,
    cash_taxes_cents: int,
    total_debt_cents: int,
    annual_debt_service_cents: int,
) -> dict[str, Any]:
    """Compute exact integer-cent EBITDA buffer before breaching DSCR or LEVERAGE_RATIO."""
    specs_by_code = {str(c["code"]): c for c in covenant_specs}

    dscr_cushion_c: int | None = None
    if "DSCR" in specs_by_code and specs_by_code["DSCR"]["operator"] in (">=", ">"):
        dscr_thresh: Decimal = specs_by_code["DSCR"]["threshold"]
        min_ebitda_dscr_c = _round_int_half_up(dscr_thresh * Decimal(annual_debt_service_cents))
        dscr_cushion_c = ebitda_cents - min_ebitda_dscr_c

    lev_cushion_c: int | None = None
    if "LEVERAGE_RATIO" in specs_by_code and specs_by_code["LEVERAGE_RATIO"]["operator"] in ("<=", "<"):
        lev_thresh: Decimal = specs_by_code["LEVERAGE_RATIO"]["threshold"]
        if total_debt_cents == 0:
            min_ebitda_lev_c = 0
        elif lev_thresh > _ZERO:
            min_ebitda_lev_c = _round_int_half_up(Decimal(total_debt_cents) / lev_thresh)
        else:
            min_ebitda_lev_c = total_debt_cents
        lev_cushion_c = ebitda_cents - min_ebitda_lev_c

    fccr_cushion_c: int | None = None
    if "FCCR" in specs_by_code and specs_by_code["FCCR"]["operator"] in (">=", ">"):
        fccr_thresh: Decimal = specs_by_code["FCCR"]["threshold"]
        min_ebitda_fccr_c = (
            _round_int_half_up(fccr_thresh * Decimal(annual_debt_service_cents))
            + capex_cents
            + cash_taxes_cents
        )
        fccr_cushion_c = ebitda_cents - min_ebitda_fccr_c

    # Primary EBITDA cushion is the binding buffer between DSCR and LEVERAGE_RATIO covenants
    candidates: list[tuple[int, str]] = []
    if dscr_cushion_c is not None:
        candidates.append((dscr_cushion_c, "DSCR"))
    if lev_cushion_c is not None:
        candidates.append((lev_cushion_c, "LEVERAGE_RATIO"))

    if candidates:
        candidates.sort(key=lambda pair: (pair[0], pair[1]))
        binding_cushion_c, binding_code = candidates[0]
    else:
        binding_cushion_c = ebitda_cents
        binding_code = "NONE"

    cushion_pct: float | None = None
    if ebitda_cents > 0:
        cushion_pct = _dec_to_float_2dp(
            (Decimal(binding_cushion_c) * _HUNDRED) / Decimal(ebitda_cents)
        )

    return {
        "ebitda_cushion_cents": binding_cushion_c,
        "ebitda_cushion_usd": _cents_to_usd(binding_cushion_c),
        "ebitda_cushion_pct": cushion_pct,
        "dscr_ebitda_cushion_cents": dscr_cushion_c,
        "dscr_ebitda_cushion_usd": (
            _cents_to_usd(dscr_cushion_c) if dscr_cushion_c is not None else None
        ),
        "leverage_ebitda_cushion_cents": lev_cushion_c,
        "leverage_ebitda_cushion_usd": (
            _cents_to_usd(lev_cushion_c) if lev_cushion_c is not None else None
        ),
        "fccr_ebitda_cushion_cents": fccr_cushion_c,
        "fccr_ebitda_cushion_usd": (
            _cents_to_usd(fccr_cushion_c) if fccr_cushion_c is not None else None
        ),
        "binding_ebitda_covenant": binding_code,
    }


def _evaluate_portfolio_at_shock(
    facility_specs: list[dict[str, Any]],
    covenant_specs: list[dict[str, Any]],
    metrics: dict[str, Any],
    *,
    sofr_shock_bps: int,
) -> dict[str, Any]:
    """Run complete facility evaluation, ratio aggregation, and covenant test at a given SOFR shock."""
    base_sofr_dec: Decimal = metrics["base_sofr_pct"]
    eff_sofr_dec = max(_ZERO, base_sofr_dec + (Decimal(sofr_shock_bps) / _HUNDRED))

    facilities_out = [
        _evaluate_facility(spec, base_sofr_pct=base_sofr_dec, sofr_shock_bps=sofr_shock_bps)
        for spec in facility_specs
    ]

    total_debt_c = sum(int(f["opening_principal_cents"]) for f in facilities_out)
    floating_debt_c = sum(
        int(f["opening_principal_cents"]) for f in facilities_out if bool(f["is_floating"])
    )
    fixed_debt_c = total_debt_c - floating_debt_c
    floating_share_pct = (
        _dec_to_float_2dp((Decimal(floating_debt_c) * _HUNDRED) / Decimal(total_debt_c))
        if total_debt_c > 0
        else 0.0
    )

    ann_princ_c = sum(int(f["annual_principal_cents"]) for f in facilities_out)
    ann_int_c = sum(int(f["annual_interest_cents"]) for f in facilities_out)
    ann_fee_c = sum(int(f["annual_fees_cents"]) for f in facilities_out)
    ann_ds_c = sum(int(f["annual_debt_service_cents"]) for f in facilities_out)
    m1_ds_c = sum(int(f["monthly_payment_cents"]) for f in facilities_out)

    rev_comm_c = sum(
        int(f["commitment_cents"] or 0) for f in facilities_out if f["facility_type"] == "REVOLVER"
    )
    rev_drawn_c = sum(
        int(f["drawn_balance_cents"] or 0)
        for f in facilities_out
        if f["facility_type"] == "REVOLVER"
    )
    rev_avail_c = sum(
        int(f["availability_cents"] or 0)
        for f in facilities_out
        if f["facility_type"] == "REVOLVER"
    )
    rev_overdraw_c = sum(
        int(f["overdraw_cents"] or 0) for f in facilities_out if f["facility_type"] == "REVOLVER"
    )

    # Balance-weighted effective APR across all outstanding debt principal
    if total_debt_c > 0:
        weighted_num = sum(
            (
                Decimal(int(f["opening_principal_cents"])) * Decimal(str(f["effective_apr_pct"]))
                for f in facilities_out
            ),
            _ZERO,
        )
        weighted_avg_rate_pct = _dec_to_float_2dp(weighted_num / Decimal(total_debt_c))
    else:
        weighted_avg_rate_pct = 0.0

    ebitda_c = int(metrics["ebitda_cents"])
    capex_c = int(metrics["capex_cents"])
    cash_taxes_c = int(metrics["cash_taxes_cents"])
    fixed_charge_ebitda_c = ebitda_c - capex_c - cash_taxes_c
    cash_c = int(metrics["cash_cents"])
    curr_assets_c = int(metrics["current_assets_cents"])
    curr_liab_c = int(metrics["current_liabilities_cents"])
    monthly_gmv_c = int(metrics["monthly_gmv_cents"])

    dscr_val: float | None = (
        _dec_to_float_2dp(Decimal(ebitda_c) / Decimal(ann_ds_c)) if ann_ds_c > 0 else None
    )
    fccr_val: float | None = (
        _dec_to_float_2dp(Decimal(fixed_charge_ebitda_c) / Decimal(ann_ds_c))
        if ann_ds_c > 0
        else None
    )
    leverage_val: float | None
    if total_debt_c == 0:
        leverage_val = 0.0
    elif ebitda_c > 0:
        leverage_val = _dec_to_float_2dp(Decimal(total_debt_c) / Decimal(ebitda_c))
    else:
        leverage_val = None

    current_ratio_val: float | None = (
        _dec_to_float_2dp(Decimal(curr_assets_c) / Decimal(curr_liab_c))
        if curr_liab_c > 0
        else None
    )

    covenant_results = _evaluate_covenants(
        covenant_specs,
        ebitda_cents=ebitda_c,
        fixed_charge_ebitda_cents=fixed_charge_ebitda_c,
        total_debt_cents=total_debt_c,
        annual_debt_service_cents=ann_ds_c,
        cash_cents=cash_c,
        current_assets_cents=curr_assets_c,
        current_liabilities_cents=curr_liab_c,
    )

    cushion = _compute_ebitda_cushion(
        covenant_specs,
        ebitda_cents=ebitda_c,
        capex_cents=capex_c,
        cash_taxes_cents=cash_taxes_c,
        total_debt_cents=total_debt_c,
        annual_debt_service_cents=ann_ds_c,
    )

    any_cov_breach = any(c["status"] == "BREACH" for c in covenant_results)
    any_cov_watch = any(c["status"] == "WATCH" for c in covenant_results)
    if any_cov_breach or rev_overdraw_c > 0:
        status = "COVENANT_BREACH"
    elif any_cov_watch:
        status = "COVENANT_WATCH"
    else:
        status = "COMPLIANT"

    portfolio_summary: dict[str, Any] = {
        "facility_count": len(facilities_out),
        "total_debt_cents": total_debt_c,
        "total_debt_usd": _cents_to_usd(total_debt_c),
        "floating_debt_cents": floating_debt_c,
        "floating_debt_usd": _cents_to_usd(floating_debt_c),
        "floating_debt_share_pct": floating_share_pct,
        "fixed_debt_cents": fixed_debt_c,
        "fixed_debt_usd": _cents_to_usd(fixed_debt_c),
        "weighted_avg_rate_pct": weighted_avg_rate_pct,
        "base_sofr_pct": _dec_to_float_2dp(base_sofr_dec),
        "effective_sofr_pct": _dec_to_float_2dp(eff_sofr_dec),
        "annual_principal_cents": ann_princ_c,
        "annual_principal_usd": _cents_to_usd(ann_princ_c),
        "annual_interest_cents": ann_int_c,
        "annual_interest_usd": _cents_to_usd(ann_int_c),
        "annual_fees_cents": ann_fee_c,
        "annual_fees_usd": _cents_to_usd(ann_fee_c),
        "annual_debt_service_cents": ann_ds_c,
        "annual_debt_service_usd": _cents_to_usd(ann_ds_c),
        "monthly_debt_service_cents": m1_ds_c,
        "monthly_debt_service_usd": _cents_to_usd(m1_ds_c),
        "revolver_commitment_cents": rev_comm_c,
        "revolver_commitment_usd": _cents_to_usd(rev_comm_c),
        "revolver_drawn_cents": rev_drawn_c,
        "revolver_drawn_usd": _cents_to_usd(rev_drawn_c),
        "revolver_availability_cents": rev_avail_c,
        "revolver_availability_usd": _cents_to_usd(rev_avail_c),
        "revolver_overdraw_cents": rev_overdraw_c,
        "revolver_overdraw_usd": _cents_to_usd(rev_overdraw_c),
        "ebitda_cents": ebitda_c,
        "ebitda_usd": _cents_to_usd(ebitda_c),
        "capex_cents": capex_c,
        "capex_usd": _cents_to_usd(capex_c),
        "cash_taxes_cents": cash_taxes_c,
        "cash_taxes_usd": _cents_to_usd(cash_taxes_c),
        "fixed_charge_ebitda_cents": fixed_charge_ebitda_c,
        "fixed_charge_ebitda_usd": _cents_to_usd(fixed_charge_ebitda_c),
        "ebitda_cushion_cents": cushion["ebitda_cushion_cents"],
        "ebitda_cushion_usd": cushion["ebitda_cushion_usd"],
        "ebitda_cushion_pct": cushion["ebitda_cushion_pct"],
        "dscr_ebitda_cushion_cents": cushion["dscr_ebitda_cushion_cents"],
        "dscr_ebitda_cushion_usd": cushion["dscr_ebitda_cushion_usd"],
        "leverage_ebitda_cushion_cents": cushion["leverage_ebitda_cushion_cents"],
        "leverage_ebitda_cushion_usd": cushion["leverage_ebitda_cushion_usd"],
        "fccr_ebitda_cushion_cents": cushion["fccr_ebitda_cushion_cents"],
        "fccr_ebitda_cushion_usd": cushion["fccr_ebitda_cushion_usd"],
        "binding_ebitda_covenant": cushion["binding_ebitda_covenant"],
        "dscr": dscr_val,
        "fccr": fccr_val,
        "leverage_ratio": leverage_val,
        "current_ratio": current_ratio_val,
        "cash_cents": cash_c,
        "cash_usd": _cents_to_usd(cash_c),
        "current_assets_cents": curr_assets_c,
        "current_assets_usd": _cents_to_usd(curr_assets_c),
        "current_liabilities_cents": curr_liab_c,
        "current_liabilities_usd": _cents_to_usd(curr_liab_c),
        "monthly_gmv_cents": monthly_gmv_c,
        "monthly_gmv_usd": _cents_to_usd(monthly_gmv_c),
    }

    return {
        "facilities": facilities_out,
        "portfolio_summary": portfolio_summary,
        "covenant_results": covenant_results,
        "status": status,
    }


# ---------------------------------------------------------------------------
# Balanced Monthly Debt Service & Accrual CPA Journal Builder
# ---------------------------------------------------------------------------


def _make_journal_line(
    account_code: str,
    *,
    debit_cents: int = 0,
    credit_cents: int = 0,
    memo: str,
    citation: str,
) -> dict[str, Any]:
    acct = DEBT_CHART_OF_ACCOUNTS[account_code]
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


def _build_monthly_debt_journal(
    facilities: list[dict[str, Any]],
    *,
    period: str,
) -> tuple[list[dict[str, Any]], int, int, bool]:
    """Build and prove a balanced Period-1 monthly debt service & accrual CPA journal."""
    interest_c = 0
    fee_c = 0
    term_princ_c = 0
    rbf_princ_c = 0
    lease_princ_c = 0
    rev_princ_c = 0
    cash_credit_c = 0

    for fac in facilities:
        sched = fac["amortization_schedule"]
        if not sched:
            continue
        m1 = sched[0]
        interest_c += int(m1["interest_cents"])
        fee_c += int(m1["fee_cents"])
        princ_c = int(m1["principal_cents"])
        ftype = fac["facility_type"]
        if ftype == "TERM_LOAN":
            term_princ_c += princ_c
        elif ftype == "RBF":
            rbf_princ_c += princ_c
        elif ftype == "EQUIPMENT_LEASE":
            lease_princ_c += princ_c
        else:
            rev_princ_c += princ_c
        cash_credit_c += int(m1["payment_cents"])

    entries: list[dict[str, Any]] = []
    if interest_c > 0:
        entries.append(
            _make_journal_line(
                "7100",
                debit_cents=interest_c,
                memo=f"Monthly contractual interest accrued & paid across debt & lease facilities ({period})",
                citation="[debt:monthly_interest]",
            )
        )
    if fee_c > 0:
        entries.append(
            _make_journal_line(
                "7110",
                debit_cents=fee_c,
                memo=f"Monthly RBF factor fee amortization & revolver undrawn commitment fee ({period})",
                citation="[debt:monthly_fees]",
            )
        )
    if term_princ_c > 0:
        entries.append(
            _make_journal_line(
                "2150",
                debit_cents=term_princ_c,
                memo=f"Monthly scheduled term loan principal amortization ({period})",
                citation="[debt:term_principal]",
            )
        )
    if rbf_princ_c > 0:
        entries.append(
            _make_journal_line(
                "2160",
                debit_cents=rbf_princ_c,
                memo=f"Monthly revenue-based advance principal remittance reduction ({period})",
                citation="[debt:rbf_principal]",
            )
        )
    if lease_princ_c > 0:
        entries.append(
            _make_journal_line(
                "2170",
                debit_cents=lease_princ_c,
                memo=f"Monthly ASC 842 equipment lease liability principal reduction ({period})",
                citation="[debt:lease_principal]",
            )
        )
    if rev_princ_c > 0:
        entries.append(
            _make_journal_line(
                "2180",
                debit_cents=rev_princ_c,
                memo=f"Monthly revolving credit line principal paydown ({period})",
                citation="[debt:revolver_principal]",
            )
        )
    if cash_credit_c > 0:
        entries.append(
            _make_journal_line(
                "1000",
                credit_cents=cash_credit_c,
                memo=f"Total monthly cash debt service disbursement (principal + interest + fees, {period})",
                citation="[debt:cash_disbursement]",
            )
        )

    total_dr_c = sum(int(e["debit_cents"]) for e in entries)
    total_cr_c = sum(int(e["credit_cents"]) for e in entries)
    balanced = total_dr_c == total_cr_c
    return entries, total_dr_c, total_cr_c, balanced


# ---------------------------------------------------------------------------
# Alerts Engine
# ---------------------------------------------------------------------------


def _build_alerts(
    *,
    facilities: list[dict[str, Any]],
    covenant_results: list[dict[str, Any]],
    portfolio_summary: dict[str, Any],
    rate_shock_scenarios: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []

    # 1. Covenant Breach & Tight Headroom alerts
    for cov in covenant_results:
        code = str(cov["code"])
        name = str(cov["name"])
        op = str(cov["operator"])
        unit = str(cov["unit"])
        actual = cov["actual"]
        threshold = cov["threshold"]
        headroom = cov["headroom"]

        if unit == "usd":
            act_str = _fmt_usd(_to_cents(Decimal(str(actual)))) if actual is not None else "N/A"
            thr_str = _fmt_usd(_to_cents(Decimal(str(threshold))))
            hd_str = (
                _fmt_usd(_to_cents(Decimal(str(headroom))), signed=True)
                if headroom is not None
                else "N/A"
            )
        else:
            act_str = _fmt_ratio(actual)
            thr_str = _fmt_ratio(threshold)
            hd_str = f"{headroom:+.2f}x" if headroom is not None else "N/A"

        if cov["status"] == "BREACH":
            alerts.append(
                {
                    "code": "COVENANT_BREACH",
                    "severity": "CRITICAL",
                    "facility_id": None,
                    "covenant_code": code,
                    "title": f"{code} Bank Covenant Breach",
                    "message": (
                        f"{name} breached credit agreement threshold: actual {act_str} vs "
                        f"required {op} {thr_str} (headroom {hd_str}). Notify lender or prepare cure plan."
                    ),
                }
            )
        elif cov["status"] == "WATCH":
            hpct_str = (
                f"{cov['headroom_pct']:.2f}%"
                if cov["headroom_pct"] is not None
                else "N/A"
            )
            alerts.append(
                {
                    "code": "COVENANT_HEADROOM_TIGHT",
                    "severity": "HIGH",
                    "facility_id": None,
                    "covenant_code": code,
                    "title": f"{code} Headroom Tight (<10%)",
                    "message": (
                        f"{name} is passing with tight headroom: actual {act_str} vs "
                        f"required {op} {thr_str} (headroom {hd_str}, {hpct_str} buffer)."
                    ),
                }
            )

    # 2. Revolver Borrowing Base Overdraw alerts
    for fac in facilities:
        if fac["facility_type"] == "REVOLVER" and int(fac["overdraw_cents"]) > 0:
            over_c = int(fac["overdraw_cents"])
            eff_lim_c = min(int(fac["commitment_cents"]), int(fac["borrowing_base_cents"]))
            alerts.append(
                {
                    "code": "BORROWING_BASE_OVERDRAW",
                    "severity": "CRITICAL",
                    "facility_id": fac["facility_id"],
                    "covenant_code": None,
                    "title": f"{fac['facility_id']} Borrowing Base Overdraw",
                    "message": (
                        f"{fac['name']} drawn balance ({_fmt_usd(int(fac['drawn_balance_cents']))}) "
                        f"exceeds effective borrowing limit ({_fmt_usd(eff_lim_c)}) by "
                        f"{_fmt_usd(over_c)}; mandatory prepayment required."
                    ),
                }
            )

    # 3. High Effective APR RBF alerts
    for fac in facilities:
        if fac["facility_type"] == "RBF" and Decimal(str(fac["effective_apr_pct"])) >= _HIGH_RBF_APR_PCT:
            alerts.append(
                {
                    "code": "HIGH_EFFECTIVE_APR_RBF",
                    "severity": "HIGH",
                    "facility_id": fac["facility_id"],
                    "covenant_code": None,
                    "title": f"{fac['facility_id']} High Effective RBF APR ({fac['effective_apr_pct']:.2f}%)",
                    "message": (
                        f"{fac['name']} carries a {fac['factor_rate']:.2f}x factor rate "
                        f"({_fmt_usd(int(fac['total_fee_cents']))} fee over {fac['payoff_months']} months), "
                        f"which equates to {fac['effective_apr_pct']:.2f}% nominal APR "
                        f"({fac['effective_ear_pct']:.2f}% compounded EAR). Consider refinancing into lower-cost bank debt."
                    ),
                }
            )

    # 4. Floating-Rate Exposure alert
    floating_debt_c = int(portfolio_summary["floating_debt_cents"])
    floating_share = Decimal(str(portfolio_summary["floating_debt_share_pct"]))
    any_shock_flip = any(bool(sc["flips_to_breach"]) for sc in rate_shock_scenarios)
    if floating_debt_c > 0 and (floating_share >= _FLOATING_EXPOSURE_SHARE_PCT or any_shock_flip):
        shock_300 = next(
            (sc for sc in rate_shock_scenarios if int(sc["shock_bps"]) == 300),
            rate_shock_scenarios[-1] if rate_shock_scenarios else None,
        )
        delta_300_str = (
            _fmt_usd(int(shock_300["annual_interest_delta_cents"]), signed=True)
            if shock_300 is not None
            else "$0.00"
        )
        flip_note = (
            " Rate stress flips at least one covenant to BREACH."
            if any_shock_flip
            else ""
        )
        alerts.append(
            {
                "code": "FLOATING_RATE_EXPOSURE",
                "severity": "HIGH" if any_shock_flip else "MEDIUM",
                "facility_id": None,
                "covenant_code": None,
                "title": f"Floating-Rate SOFR Exposure ({portfolio_summary['floating_debt_share_pct']:.2f}% of Debt)",
                "message": (
                    f"{_fmt_usd(floating_debt_c)} ({portfolio_summary['floating_debt_share_pct']:.2f}% "
                    f"of total debt) carries floating SOFR pricing; a +300 bps SOFR shock adds "
                    f"{delta_300_str}/yr in interest expense.{flip_note}"
                ),
            }
        )

    return alerts


# ---------------------------------------------------------------------------
# Main Public Audit Entrypoint
# ---------------------------------------------------------------------------


def audit_debt_covenants(
    debt_payload: dict[str, Any] | None = None,
    *,
    demo: bool = False,
    shop_name: str = _DEFAULT_SHOP,
    period: str = _DEFAULT_PERIOD,
    sofr_shock_bps: int = 0,
) -> dict[str, Any]:
    """Run deterministic multi-facility debt amortization, bank covenant compliance & SOFR stress test.

    Pure sidecar: deep-copies `debt_payload` immediately and NEVER mutates caller inputs.
    Performs exact `Decimal` integer-cent arithmetic (`ROUND_HALF_UP`), proves exact `0c`
    amortization, debt-service, and CPA journal conservation invariants, and anchors all
    deterministic claims under an RFC-6962 SHA-256 Merkle root (`debt_merkle_root`).
    """
    _parse_strict_bool(demo, "demo")
    shock_bps = _parse_strict_int(
        sofr_shock_bps,
        "sofr_shock_bps",
        min_value=_MIN_SHOCK_BPS,
        max_value=_MAX_SHOCK_BPS,
    )

    if debt_payload is None:
        if demo:
            working = copy.deepcopy(demo_debt_covenants_payload())
        else:
            raise ValueError("debt_payload is required when demo=False")
    else:
        if not isinstance(debt_payload, dict):
            raise ValueError(
                f"debt_payload must be a dict or None, got {type(debt_payload).__name__}"
            )
        working = copy.deepcopy(debt_payload)

    resolved_shop = (
        _clean_single_line(
            shop_name if shop_name != _DEFAULT_SHOP else (working.get("shop_name") or shop_name)
        )
        or _DEFAULT_SHOP
    )
    resolved_period = (
        _clean_single_line(
            period if period != _DEFAULT_PERIOD else (working.get("period") or period)
        )
        or _DEFAULT_PERIOD
    )

    # 1. Strictly parse financial metrics, debt facilities, and covenants
    metrics = _parse_financial_metrics(working)
    facility_specs = _parse_facilities(
        working, default_monthly_gmv_cents=int(metrics["monthly_gmv_cents"])
    )
    covenant_specs = _parse_covenants(working)

    # 2. Evaluate Primary Run (with caller-supplied `sofr_shock_bps`)
    primary = _evaluate_portfolio_at_shock(
        facility_specs, covenant_specs, metrics, sofr_shock_bps=shock_bps
    )
    facilities_out: list[dict[str, Any]] = primary["facilities"]
    portfolio_summary: dict[str, Any] = primary["portfolio_summary"]
    covenant_results: list[dict[str, Any]] = primary["covenant_results"]
    status: str = primary["status"]

    # 3. Evaluate SOFR Interest-Rate Stress Test Ladder (+0, +100, +200, +300 bps + custom shock)
    ladder_bps_list = list(_STANDARD_SHOCK_LADDER_BPS)
    if shock_bps not in ladder_bps_list:
        ladder_bps_list.append(shock_bps)
        ladder_bps_list.sort()

    scenario_evals: dict[int, dict[str, Any]] = {}
    for s_bps in ladder_bps_list:
        if s_bps == shock_bps:
            scenario_evals[s_bps] = primary
        else:
            scenario_evals[s_bps] = _evaluate_portfolio_at_shock(
                facility_specs, covenant_specs, metrics, sofr_shock_bps=s_bps
            )

    base_eval = scenario_evals[0]
    base_ann_int_c = int(base_eval["portfolio_summary"]["annual_interest_cents"])
    base_breached_set = {
        str(c["code"]) for c in base_eval["covenant_results"] if c["status"] == "BREACH"
    }

    rate_shock_scenarios: list[dict[str, Any]] = []
    for s_bps in ladder_bps_list:
        ev = scenario_evals[s_bps]
        ps = ev["portfolio_summary"]
        s_ann_int_c = int(ps["annual_interest_cents"])
        delta_int_c = s_ann_int_c - base_ann_int_c
        breached_codes = sorted(
            str(c["code"]) for c in ev["covenant_results"] if c["status"] == "BREACH"
        )
        new_breaches = [code for code in breached_codes if code not in base_breached_set]
        label = "Base (+0 bps)" if s_bps == 0 else _fmt_bps(s_bps, signed=True)
        rate_shock_scenarios.append(
            {
                "shock_bps": s_bps,
                "label": label,
                "effective_sofr_pct": ps["effective_sofr_pct"],
                "is_active_scenario": s_bps == shock_bps,
                "annual_interest_cents": s_ann_int_c,
                "annual_interest_usd": _cents_to_usd(s_ann_int_c),
                "annual_interest_delta_cents": delta_int_c,
                "annual_interest_delta_usd": _cents_to_usd(delta_int_c),
                "annual_debt_service_cents": int(ps["annual_debt_service_cents"]),
                "annual_debt_service_usd": ps["annual_debt_service_usd"],
                "dscr": ps["dscr"],
                "fccr": ps["fccr"],
                "ebitda_cushion_cents": int(ps["ebitda_cushion_cents"]),
                "ebitda_cushion_usd": ps["ebitda_cushion_usd"],
                "status": ev["status"],
                "breached_covenants": breached_codes,
                "new_breach_covenants": new_breaches,
                "flips_to_breach": len(new_breaches) > 0,
                "any_breach": ev["status"] == "COVENANT_BREACH",
            }
        )

    # 4. Balanced Monthly Debt Service & Accrual CPA Journal Entry
    journal_entries, total_dr_c, total_cr_c, journal_balanced = _build_monthly_debt_journal(
        facilities_out, period=resolved_period
    )

    # 5. Strict Mathematical Conservation Invariant Verification (0c tolerance)
    amortization_conservation_verified = all(
        bool(f["schedule_conservation_verified"]) for f in facilities_out
    )
    for f in facilities_out:
        if f["facility_type"] in ("TERM_LOAN", "RBF", "EQUIPMENT_LEASE"):
            sched = f["amortization_schedule"]
            open_c = int(f["opening_principal_cents"])
            if sum(int(r["principal_cents"]) for r in sched) != open_c:
                amortization_conservation_verified = False
            if open_c > 0 and (not sched or int(sched[-1]["ending_balance_cents"]) != 0):
                amortization_conservation_verified = False
            for r in sched:
                if int(r["opening_balance_cents"]) - int(r["principal_cents"]) != int(
                    r["ending_balance_cents"]
                ):
                    amortization_conservation_verified = False
                if int(r["payment_cents"]) != int(r["principal_cents"]) + int(
                    r["interest_or_fee_cents"]
                ):
                    amortization_conservation_verified = False

    sum_total_debt_c = sum(int(f["opening_principal_cents"]) for f in facilities_out)
    debt_service_conservation_verified = (
        int(portfolio_summary["total_debt_cents"]) == sum_total_debt_c
        and int(portfolio_summary["annual_debt_service_cents"])
        == (
            int(portfolio_summary["annual_principal_cents"])
            + int(portfolio_summary["annual_interest_cents"])
            + int(portfolio_summary["annual_fees_cents"])
        )
        and int(portfolio_summary["annual_debt_service_cents"])
        == sum(int(f["annual_debt_service_cents"]) for f in facilities_out)
    )

    if not amortization_conservation_verified:
        raise AssertionError("Facility amortization 0c conservation invariant violated")
    if not debt_service_conservation_verified:
        raise AssertionError("Portfolio debt service 0c conservation invariant violated")
    if not journal_balanced:
        raise AssertionError(
            f"Monthly debt service journal out of balance: DR {total_dr_c} != CR {total_cr_c}"
        )

    # 6. Risk Alerts
    alerts = _build_alerts(
        facilities=facilities_out,
        covenant_results=covenant_results,
        portfolio_summary=portfolio_summary,
        rate_shock_scenarios=rate_shock_scenarios,
    )

    # 7. Deterministic RFC-6962 SHA-256 Merkle Root (excludes volatile `generated_at`)
    merkle_claims: list[dict[str, Any]] = [
        {
            "claim_type": "debt_header",
            "schema_version": SCHEMA_VERSION,
            "shop_name": resolved_shop,
            "period": resolved_period,
            "sofr_shock_bps": shock_bps,
            "status": status,
            "amortization_conservation_verified": amortization_conservation_verified,
            "debt_service_conservation_verified": debt_service_conservation_verified,
            "journal_balanced": journal_balanced,
            "portfolio_summary": portfolio_summary,
        }
    ]
    for fac in sorted(facilities_out, key=lambda x: str(x["facility_id"])):
        merkle_claims.append({"claim_type": "facility", "data": fac})
    for cov in sorted(covenant_results, key=lambda x: str(x["code"])):
        merkle_claims.append({"claim_type": "covenant", "data": cov})
    for sc in sorted(rate_shock_scenarios, key=lambda x: int(x["shock_bps"])):
        merkle_claims.append({"claim_type": "rate_shock", "data": sc})
    merkle_claims.append(
        {
            "claim_type": "monthly_cpa_journal",
            "total_debits_cents": total_dr_c,
            "total_credits_cents": total_cr_c,
            "journal_balanced": journal_balanced,
            "entries": journal_entries,
        }
    )
    merkle_claims.append(
        {
            "claim_type": "alerts",
            "alerts": sorted(
                alerts,
                key=lambda a: (
                    str(a["code"]),
                    str(a.get("facility_id") or ""),
                    str(a.get("covenant_code") or ""),
                ),
            ),
        }
    )

    leaf_hashes = [_hash_leaf(_canonical_json(claim)) for claim in merkle_claims]
    debt_merkle_root = _merkle_root(leaf_hashes)

    # 8. Executive Summary
    breach_count = sum(1 for c in covenant_results if c["status"] == "BREACH")
    watch_count = sum(1 for c in covenant_results if c["status"] == "WATCH")
    pass_count = sum(1 for c in covenant_results if c["status"] == "PASS")

    summary = (
        f"{resolved_shop} ({resolved_period}, SOFR {_fmt_bps(shock_bps)}) [{status}]: "
        f"Total Debt {_fmt_usd(int(portfolio_summary['total_debt_cents']))} across "
        f"{len(facilities_out)} facilit{'y' if len(facilities_out) == 1 else 'ies'} "
        f"(Wtd APR {portfolio_summary['weighted_avg_rate_pct']:.2f}%) | "
        f"NTM Debt Service {_fmt_usd(int(portfolio_summary['annual_debt_service_cents']))} | "
        f"DSCR {_fmt_ratio(portfolio_summary['dscr'])} | "
        f"FCCR {_fmt_ratio(portfolio_summary['fccr'])} | "
        f"Leverage {_fmt_ratio(portfolio_summary['leverage_ratio'])} | "
        f"EBITDA Cushion {_fmt_usd(int(portfolio_summary['ebitda_cushion_cents']), signed=True)}"
    )
    summary_text = (
        f"{summary}. Covenants: {pass_count} PASS, {watch_count} WATCH, {breach_count} BREACH | "
        f"Revolver Availability: {_fmt_usd(int(portfolio_summary['revolver_availability_cents']))} | "
        f"Monthly CPA Journal DR == CR: {_fmt_usd(total_dr_c)} | "
        f"Alerts: {len(alerts)}."
    )

    generated_at = datetime.now(timezone.utc).isoformat()

    result: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "shop_name": resolved_shop,
        "period": resolved_period,
        "generated_at": generated_at,
        "sofr_shock_bps": shock_bps,
        "status": status,
        "summary": summary,
        "summary_text": summary_text,
        "portfolio_summary": portfolio_summary,
        "facilities": facilities_out,
        "covenant_results": covenant_results,
        "rate_shock_scenarios": rate_shock_scenarios,
        "journal_entries": journal_entries,
        "total_debits_cents": total_dr_c,
        "total_credits_cents": total_cr_c,
        "total_debits_usd": _cents_to_usd(total_dr_c),
        "total_credits_usd": _cents_to_usd(total_cr_c),
        "alerts": alerts,
        "amortization_conservation_verified": amortization_conservation_verified,
        "debt_service_conservation_verified": debt_service_conservation_verified,
        "journal_balanced": journal_balanced,
        "merkle_leaf_count": len(leaf_hashes),
        "debt_merkle_root": debt_merkle_root,
        "deterministic": True,
        "offline": True,
        "free": True,
    }
    result["rendered_markdown"] = format_debt_covenants_markdown(result)
    return result


# ---------------------------------------------------------------------------
# Pipe-Safe GitHub-Flavored Markdown Executive & Bank-Compliance Renderer
# ---------------------------------------------------------------------------


def format_debt_covenants_markdown(result: dict[str, Any]) -> str:
    """Render an institutional CFO/lender/CPA-ready pipe-safe GitHub-flavored Markdown report."""
    rep = _as_dict(result)
    shop = _md_escape(rep.get("shop_name") or _DEFAULT_SHOP)
    period = _md_escape(rep.get("period") or _DEFAULT_PERIOD)
    schema = _md_escape(rep.get("schema_version") or SCHEMA_VERSION)
    status = _md_escape(rep.get("status") or "COMPLIANT")
    summary = _clean_single_line(rep.get("summary") or rep.get("summary_text") or "")
    merkle = _md_escape(rep.get("debt_merkle_root") or "")
    shock_bps = _safe_int(rep.get("sofr_shock_bps"), 0)

    ps = _as_dict(rep.get("portfolio_summary"))
    facilities = [f for f in (rep.get("facilities") or []) if isinstance(f, dict)]
    covenants = [c for c in (rep.get("covenant_results") or []) if isinstance(c, dict)]
    shocks = [s for s in (rep.get("rate_shock_scenarios") or []) if isinstance(s, dict)]
    journal_entries = [j for j in (rep.get("journal_entries") or []) if isinstance(j, dict)]
    alerts = [a for a in (rep.get("alerts") or []) if isinstance(a, dict)]

    total_debt_c = _cents_field(ps, "total_debt_cents", "total_debt_usd")
    ann_ds_c = _cents_field(ps, "annual_debt_service_cents", "annual_debt_service_usd")
    ann_princ_c = _cents_field(ps, "annual_principal_cents", "annual_principal_usd")
    ann_int_c = _cents_field(ps, "annual_interest_cents", "annual_interest_usd")
    ann_fee_c = _cents_field(ps, "annual_fees_cents", "annual_fees_usd")
    rev_avail_c = _cents_field(ps, "revolver_availability_cents", "revolver_availability_usd")
    ebitda_c = _cents_field(ps, "ebitda_cents", "ebitda_usd")
    cushion_c = _cents_field(ps, "ebitda_cushion_cents", "ebitda_cushion_usd")
    cash_c = _cents_field(ps, "cash_cents", "cash_usd")
    wtd_rate = _opt_float(ps, "weighted_avg_rate_pct")
    dscr_val = _opt_float(ps, "dscr")
    fccr_val = _opt_float(ps, "fccr")
    lev_val = _opt_float(ps, "leverage_ratio")
    curr_val = _opt_float(ps, "current_ratio")

    def _badge(flag: bool) -> str:
        return "PASS (`0c`)" if flag else "FAIL"

    lines: list[str] = [
        f"## Omni-One Debt Schedule, Credit Facilities & Bank Covenants: {shop}",
        "",
        f"> **{summary or f'Debt schedule & covenant compliance report ({status})'}**",
        "",
        (
            f"- **Status**: `{status}` | **Period**: `{period}` | "
            f"**SOFR Shock**: `{_fmt_bps(shock_bps)}` | **Facilities**: `{len(facilities)}` | "
            f"**Schema**: `{schema}`"
        ),
        (
            f"- **Debt Portfolio**: Total Debt **`{_fmt_usd(total_debt_c)}`** | "
            f"Weighted Avg APR **`{_fmt_pct(wtd_rate)}`** | "
            f"NTM Debt Service **`{_fmt_usd(ann_ds_c)}`** "
            f"(Principal `{_fmt_usd(ann_princ_c)}` + Interest `{_fmt_usd(ann_int_c)}` + Fees `{_fmt_usd(ann_fee_c)}`)"
        ),
        (
            f"- **Coverage & Liquidity**: DSCR **`{_fmt_ratio(dscr_val)}`** | "
            f"FCCR **`{_fmt_ratio(fccr_val)}`** | "
            f"Leverage **`{_fmt_ratio(lev_val)}`** | "
            f"Current Ratio **`{_fmt_ratio(curr_val)}`** | "
            f"Cash **`{_fmt_usd(cash_c)}`** | "
            f"Revolver Availability **`{_fmt_usd(rev_avail_c)}`**"
        ),
        (
            f"- **EBITDA & Cushion**: LTM EBITDA **`{_fmt_usd(ebitda_c)}`** | "
            f"Binding Covenant EBITDA Cushion **`{_fmt_usd(cushion_c, signed=True)}`** "
            f"(`{_md_escape(ps.get('binding_ebitda_covenant') or 'NONE')}`)"
        ),
        (
            f"- **3-Way Exact-Cent Proofs**: Amortization {_badge(bool(rep.get('amortization_conservation_verified')))} | "
            f"Debt Service {_badge(bool(rep.get('debt_service_conservation_verified')))} | "
            f"CPA Journal {_badge(bool(rep.get('journal_balanced')))}"
        ),
        f"- **RFC-6962 Debt Merkle Root**: `{merkle}`",
    ]

    # Section 1: Credit Facilities Schedule
    lines.extend(["", f"### 1. Credit Facilities & Effective Cost of Capital (`{len(facilities)}`)", ""])
    if not facilities:
        lines.append("_No active debt facilities (debt-free balance sheet)._")
    else:
        lines.extend(
            [
                "| ID | Facility | Type | Rate | Opening Principal | Effective APR | Payoff / Term | Month-1 Payment | NTM Debt Service | Availability |",
                "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for fac in facilities:
            fid = _md_escape(fac.get("facility_id") or "")
            fname = _md_escape(fac.get("name") or "")
            ftype = _md_escape(fac.get("facility_type") or "")
            rtype = _md_escape(fac.get("rate_type") or "")
            open_c = _cents_field(fac, "opening_principal_cents", "opening_principal_usd")
            e_apr = _fmt_pct(_opt_float(fac, "effective_apr_pct"))
            if ftype == "REVOLVER":
                rate_str = f"{rtype} (`{_fmt_pct(_opt_float(fac, 'stated_rate_pct'))}`)"
                term_str = "Revolving"
                avail_str = _fmt_usd(_cents_field(fac, "availability_cents", "availability_usd"))
            elif ftype == "RBF":
                fr = _opt_float(fac, "factor_rate")
                rate_str = f"{fr:.2f}x Factor" if fr is not None else "Factor"
                term_str = f"{_safe_int(fac.get('payoff_months'), 0)} mo"
                avail_str = "-"
            else:
                rate_str = f"{rtype} (`{_fmt_pct(_opt_float(fac, 'stated_rate_pct'))}`)"
                term_str = f"{_safe_int(fac.get('remaining_months'), 0)} mo"
                avail_str = "-"
            m1_c = _cents_field(fac, "monthly_payment_cents", "monthly_payment_usd")
            ntm_c = _cents_field(fac, "annual_debt_service_cents", "annual_debt_service_usd")
            lines.append(
                f"| `{fid}` | {fname} | `{ftype}` | {rate_str} | **{_fmt_usd(open_c)}** | "
                f"**{e_apr}** | {term_str} | {_fmt_usd(m1_c)} | {_fmt_usd(ntm_c)} | {avail_str} |"
            )

    # Section 2: Bank Covenant Compliance Scorecard
    lines.extend(["", f"### 2. Bank Covenant Compliance Scorecard (`{len(covenants)}`)", ""])
    if not covenants:
        lines.append("_No bank covenants configured._")
    else:
        lines.extend(
            [
                "| Code | Covenant | Requirement | Actual | Headroom | Status |",
                "| --- | --- | ---: | ---: | ---: | --- |",
            ]
        )
        for cov in covenants:
            ccode = _md_escape(cov.get("code") or "")
            cname = _md_escape(cov.get("name") or "")
            op = _md_escape(cov.get("operator") or "")
            unit = str(cov.get("unit") or "x")
            act = _opt_float(cov, "actual")
            thr = _opt_float(cov, "threshold")
            hd = _opt_float(cov, "headroom")
            cst = _md_escape(cov.get("status") or "")
            if unit == "usd":
                req_s = f"{op} {_fmt_usd(_to_cents(Decimal(str(thr)))) if thr is not None else 'N/A'}"
                act_s = _fmt_usd(_to_cents(Decimal(str(act)))) if act is not None else "N/A"
                hd_s = (
                    _fmt_usd(_to_cents(Decimal(str(hd))), signed=True) if hd is not None else "N/A"
                )
            else:
                req_s = f"{op} {_fmt_ratio(thr)}"
                act_s = _fmt_ratio(act)
                hd_s = f"{hd:+.2f}x" if hd is not None else "N/A"
            lines.append(f"| `{ccode}` | {cname} | {req_s} | **{act_s}** | {hd_s} | `{cst}` |")

    # Section 3: SOFR Rate Stress Test Ladder
    lines.extend(["", "### 3. SOFR Interest-Rate Stress Test Ladder", ""])
    if not shocks:
        lines.append("_No interest-rate stress scenarios evaluated._")
    else:
        lines.extend(
            [
                "| Scenario | Effective SOFR | Annual Interest | Interest Delta | NTM Debt Service | DSCR | FCCR | EBITDA Cushion | Status | Flips to Breach |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |",
            ]
        )
        for sc in shocks:
            lbl = _md_escape(sc.get("label") or "")
            if bool(sc.get("is_active_scenario")):
                lbl = f"**{lbl} (Active)**"
            sofr_s = _fmt_pct(_opt_float(sc, "effective_sofr_pct"))
            int_c = _cents_field(sc, "annual_interest_cents", "annual_interest_usd")
            dint_c = _cents_field(sc, "annual_interest_delta_cents", "annual_interest_delta_usd")
            ds_c = _cents_field(sc, "annual_debt_service_cents", "annual_debt_service_usd")
            dscr_s = _fmt_ratio(_opt_float(sc, "dscr"))
            fccr_s = _fmt_ratio(_opt_float(sc, "fccr"))
            cush_c = _cents_field(sc, "ebitda_cushion_cents", "ebitda_cushion_usd")
            st = _md_escape(sc.get("status") or "")
            flips = "YES" if bool(sc.get("flips_to_breach")) else "NO"
            lines.append(
                f"| {lbl} | {sofr_s} | {_fmt_usd(int_c)} | {_fmt_usd(dint_c, signed=True)} | "
                f"{_fmt_usd(ds_c)} | {dscr_s} | {fccr_s} | {_fmt_usd(cush_c, signed=True)} | "
                f"`{st}` | `{flips}` |"
            )

    # Section 4: Amortization Conservation Tie-Out
    lines.extend(["", "### 4. Facility Amortization & Payoff Conservation Tie-Out", ""])
    if not facilities:
        lines.append("_No amortization schedules generated._")
    else:
        lines.extend(
            [
                "| Facility ID | Periods | Opening Principal | Total Scheduled Payments | Total Interest | Total Fees | Ending Balance | Conservation |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        for fac in facilities:
            fid = _md_escape(fac.get("facility_id") or "")
            sched = [r for r in (fac.get("amortization_schedule") or []) if isinstance(r, dict)]
            open_c = _cents_field(fac, "opening_principal_cents", "opening_principal_usd")
            pay_c = _cents_field(fac, "total_payback_cents", "total_payback_usd")
            tint_c = _cents_field(fac, "total_interest_cents", "total_interest_usd")
            tfee_c = _cents_field(fac, "total_fee_cents", "total_fee_usd")
            term_end_c = (
                _cents_field(sched[-1], "ending_balance_cents", "ending_balance_usd")
                if sched
                else 0
            )
            ok_s = "VERIFIED (`0c`)" if bool(fac.get("schedule_conservation_verified")) else "FAIL"
            lines.append(
                f"| `{fid}` | {len(sched)} | {_fmt_usd(open_c)} | {_fmt_usd(pay_c)} | "
                f"{_fmt_usd(tint_c)} | {_fmt_usd(tfee_c)} | {_fmt_usd(term_end_c)} | {ok_s} |"
            )

    # Section 5: Balanced Monthly Debt Service CPA Journal
    lines.extend(["", "### 5. Balanced Monthly Debt Service & Accrual CPA Journal", ""])
    if not journal_entries:
        lines.append("_No monthly debt service journal entries posted._")
    else:
        lines.extend(
            [
                "| Account | Account Name | Type | Debit | Credit | Memo |",
                "| --- | --- | --- | ---: | ---: | --- |",
            ]
        )
        sum_dr_c = 0
        sum_cr_c = 0
        for entry in journal_entries:
            acode = _md_escape(entry.get("account_code") or "")
            aname = _md_escape(entry.get("account_name") or "")
            atype = _md_escape(entry.get("account_type") or "")
            dr_c = _cents_field(entry, "debit_cents", "debit_usd")
            cr_c = _cents_field(entry, "credit_cents", "credit_usd")
            sum_dr_c += dr_c
            sum_cr_c += cr_c
            dr_s = _fmt_usd(dr_c) if dr_c > 0 else ""
            cr_s = _fmt_usd(cr_c) if cr_c > 0 else ""
            memo = _md_escape(entry.get("memo") or "")
            lines.append(f"| `{acode}` | {aname} | `{atype}` | {dr_s} | {cr_s} | {memo} |")
        lines.append(
            f"| **TOTAL** | **Balanced Double-Entry Tie-Out (`0c` drift)** | | "
            f"**{_fmt_usd(sum_dr_c)}** | **{_fmt_usd(sum_cr_c)}** | |"
        )

    # Section 6: Credit & Covenant Alerts
    lines.extend(["", f"### 6. Credit & Covenant Risk Alerts (`{len(alerts)}`)", ""])
    if not alerts:
        lines.append("_No covenant, rate-exposure, or borrowing-base alerts raised._")
    else:
        lines.extend(
            [
                "| Severity | Code | Scope | Title | Detail |",
                "| --- | --- | --- | --- | --- |",
            ]
        )
        for alert in alerts:
            sev = _md_escape(alert.get("severity") or "INFO")
            code = _md_escape(alert.get("code") or "")
            scope = _md_escape(
                alert.get("facility_id") or alert.get("covenant_code") or "PORTFOLIO"
            )
            title = _md_escape(alert.get("title") or "")
            msg = _md_escape(alert.get("message") or "")
            lines.append(f"| `{sev}` | `{code}` | `{scope}` | **{title}** | {msg} |")

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "SCHEMA_VERSION",
    "DEBT_COVENANTS_STATUSES",
    "FACILITY_TYPES",
    "ALERT_CODES",
    "COVENANT_CODES",
    "DEBT_CHART_OF_ACCOUNTS",
    "demo_debt_covenants_payload",
    "audit_debt_covenants",
    "format_debt_covenants_markdown",
]
