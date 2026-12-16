"""
Startup Cap Table, Post-Money SAFE / Convertible Note Dilution & Exit Waterfall Engine (`captable-1.0`).
========================================================================================================
Pure deterministic, stdlib-only, offline, $0 exact-`Decimal` / exact-`Fraction` startup equity
modeling engine built for founders, startup CFOs, and venture investors.

Computes exact institutional-grade priced-round cap table mechanics with zero float drift:
  1. Pre-Round Fully Diluted Cap Table:
       - Exact integer share counts (`total_pre_round_shares == sum(existing holder shares)`).
       - Exact Hamilton Largest-Remainder basis-point ownership (`sum(ownership_bps) == 10000`).
  2. YC Post-Money SAFEs & Convertible Notes Conversion:
       - Convertible Note exact simple accrued interest (`ROUND_HALF_UP` to exact integer cent):
           `accrued_interest_cents = round(principal_cents * (rate_pct / 100) * (days / 365))`
           `converting_balance_cents = principal_cents + accrued_interest_cents`
       - Exact rational (`fractions.Fraction`) simultaneous solution coupling:
           - YC Post-Money SAFE cap price `K_i / (S_0 + S_conv)` (and Pre-Money cap `K_i / S_0`)
           - Discount price `P_series * (1 - discount_pct / 100)`
           - Priced-round share price `P_series = V_pre / (S_0 + T + S_conv)`
           - Effective conversion price `min(cap_price, discount_price, priced_round_price)`
           - Conversion trigger classification: `"VALUATION_CAP"`, `"DISCOUNT"`, `"PRICED_ROUND"`
  3. Option Pool Shuffle (Pre-Closing Pool Top-Up):
       - Solves analytically for non-negative pre-closing option pool top-up `T >= 0` so
         post-closing unallocated pool meets `target_option_pool_pct` of post-closing fully
         diluted shares (with `T = 0` when existing unallocated pool already meets/exceeds target).
  4. Rational Multi-Class Liquidation Preference & Exit Waterfall (`exit_waterfall`):
       - Unallocated option pool cancels at exit (`$0.00` payout; proceeds accrue to issued holders).
       - Non-participating preferred classes solve an exact self-consistent iterative Nash
         conversion equilibrium (`TAKE_PREFERENCE` vs `CONVERT_TO_COMMON`), respecting seniority
         tiers and pari passu pro-rata preference waterfalls.
       - Participating preferred classes take liquidation preference up to available proceeds,
         then participate pro-rata alongside common and converted holders in residual proceeds.
       - Every pro-rata split uses exact Hamilton Largest-Remainder integer-cent apportionment,
         guaranteeing `sum(p["payout_cents"]) == exit_valuation_cents` (`0c` drift) and
         `all(p["payout_cents"] >= 0)` on EVERY exit scenario (including `$0` exit).
  5. Exact 3-Way Mathematical Conservation Proofs & RFC-6962 Merkle Anchor:
       - `share_conservation_verified`: exact integer post-round share conservation.
       - `ownership_conservation_verified`: exact `10000` bps Hamilton ownership conservation.
       - `exit_conservation_verified`: exact `0c` exit proceeds conservation across all scenarios.
       - `cap_table_merkle_root`: deterministic 64-char hex RFC-6962 SHA-256 Merkle root
         (`0x00` leaf / `0x01` internal node prefixes over RFC-8785 JCS canonical claims).

Design guarantees:
- 100% exact `Decimal` / `Fraction` / integer-share / integer-cent math: zero float drift.
- Pure sidecar: NEVER mutates caller `cap_table_payload`, nested dicts, or result objects.
- Strict input validation: rejects `NaN`, `Inf`, `bool`, negative valuations/shares/rates,
  infeasible option pool targets, over-allocated SAFEs/notes, and malformed container types.
- Zero third-party dependencies (Python stdlib only), zero LLM spend, offline, $0,
  Python 3.10-3.12 compatible (`datetime.now(timezone.utc)`).
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from collections.abc import Sequence
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from fractions import Fraction
from typing import Any

SCHEMA_VERSION = "captable-1.0"

CAP_TABLE_STATUSES: tuple[str, ...] = (
    "HEALTHY",
    "DILUTION_WATCH",
    "CONTROL_ALERT",
)

CONVERSION_TRIGGERS: tuple[str, ...] = (
    "VALUATION_CAP",
    "DISCOUNT",
    "PRICED_ROUND",
)

ALERT_SEVERITIES: tuple[str, ...] = (
    "CRITICAL",
    "HIGH",
    "MEDIUM",
    "INFO",
)

_ZERO = Decimal(0)
_ONE = Decimal(1)
_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)
_SIX_DP = Decimal("0.000001")
_TEN_THOUSAND = 10_000
_DAYS_PER_YEAR = 365
_DEFAULT_SHOP = "our shop"
_DEFAULT_ROUND = "Series A"
_DEFAULT_EXIT_VALUATIONS_USD: tuple[Decimal, ...] = (
    Decimal("8000000"),
    Decimal("20000000"),
    Decimal("50000000"),
    Decimal("100000000"),
)

_LEAF_PREFIX = b"\x00"
_NODE_PREFIX = b"\x01"
_EMPTY_MERKLE_ROOT = hashlib.sha256(b"OMNI-ONE:CAPTABLE:EMPTY").hexdigest()


# ---------------------------------------------------------------------------
# Exact Decimal, Fraction, Validation & Text Sanitization Helpers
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


def _parse_strict_bool(value: Any, name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{name} must be a boolean, got {value!r}")
    return value


def _quantize_cent(value: Decimal) -> Decimal:
    q = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    return _ZERO if q == _ZERO else q


def _to_cents(value: Decimal) -> int:
    return int(_quantize_cent(value) * _HUNDRED)


def _cents_to_usd(cents: int) -> float:
    if cents == 0:
        return 0.0
    return float(Decimal(cents) / _HUNDRED)


def _bps_to_pct(bps: int) -> float:
    if bps == 0:
        return 0.0
    return float(Decimal(bps) / _HUNDRED)


def _dec_to_float_2dp(value: Decimal) -> float:
    q = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    return 0.0 if q == _ZERO else float(q)


def _round_half_up_fraction(frac: Fraction) -> int:
    """Exact integer `ROUND_HALF_UP` rounding of a rational `Fraction` with zero float error."""
    if frac < 0:
        return -_round_half_up_fraction(-frac)
    quotient, remainder = divmod(frac.numerator, frac.denominator)
    if 2 * remainder >= frac.denominator:
        return quotient + 1
    return quotient


def _fraction_to_float_6dp(frac: Fraction) -> float:
    """Convert an exact `Fraction` to a finite float quantized to 6 decimal places (`ROUND_HALF_UP`)."""
    scaled = _round_half_up_fraction(frac * 1_000_000)
    if scaled == 0:
        return 0.0
    return float(Decimal(scaled) / Decimal(1_000_000))


def _fraction_to_float_2dp(frac: Fraction) -> float:
    """Convert an exact `Fraction` to a finite float quantized to 2 decimal places (`ROUND_HALF_UP`)."""
    scaled = _round_half_up_fraction(frac * 100)
    if scaled == 0:
        return 0.0
    return float(Decimal(scaled) / _HUNDRED)


def _parse_money_cents(
    row: dict[str, Any],
    *,
    usd_keys: tuple[str, ...],
    cents_keys: tuple[str, ...],
    context: str,
    allow_zero: bool = True,
    required: bool = False,
    default_cents: int | None = 0,
) -> int | None:
    """Strictly parse a non-negative monetary amount into exact integer cents."""
    for uk in usd_keys:
        if uk in row and row[uk] is not None:
            dec = _parse_strict_decimal(row[uk], f"{context}.{uk}")
            if allow_zero:
                if dec < _ZERO:
                    raise ValueError(f"{context}.{uk} must be >= 0, got {row[uk]!r}")
            else:
                if dec <= _ZERO:
                    raise ValueError(f"{context}.{uk} must be > 0, got {row[uk]!r}")
            cents = _to_cents(dec)
            if not allow_zero and cents <= 0:
                raise ValueError(f"{context}.{uk} must round to > 0 cents, got {row[uk]!r}")
            return cents
    for ck in cents_keys:
        if ck in row and row[ck] is not None:
            min_v = 0 if allow_zero else 1
            return _parse_nonneg_int(row[ck], f"{context}.{ck}", min_value=min_v)
    if required:
        raise ValueError(f"{context} missing required monetary field {usd_keys[0]}")
    return default_cents


def _fmt_usd(cents: int, *, signed: bool = False) -> str:
    abs_val = abs(Decimal(cents)) / _HUNDRED
    if signed:
        prefix = "+" if cents >= 0 else "-"
        return f"{prefix}${abs_val:,.2f}"
    prefix = "-" if cents < 0 else ""
    return f"{prefix}${abs_val:,.2f}"


def _fmt_pps(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "N/A"
    return f"${value:,.4f}"


def _fmt_pct(value: float | None, *, signed: bool = False) -> str:
    if value is None or not math.isfinite(value):
        return "N/A"
    if signed:
        prefix = "+" if value > 0 else ("-" if value < 0 else "")
        return f"{prefix}{abs(value):.2f}%"
    return f"{value:.2f}%"


def _fmt_moic(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "-"
    return f"{value:.2f}x"


def _fmt_exit_label(exit_cents: int) -> str:
    if exit_cents == 0:
        return "$0 Exit"
    usd = Decimal(exit_cents) / _HUNDRED
    if usd >= Decimal("1000000000"):
        b_val = (usd / Decimal("1000000000")).quantize(_CENT, rounding=ROUND_HALF_UP)
        return f"${b_val:f}".rstrip("0").rstrip(".") + "B Exit"
    if usd >= Decimal("1000000"):
        m_val = (usd / Decimal("1000000")).quantize(_CENT, rounding=ROUND_HALF_UP)
        return f"${m_val:f}".rstrip("0").rstrip(".") + "M Exit"
    if usd >= Decimal("1000"):
        k_val = (usd / Decimal("1000")).quantize(_CENT, rounding=ROUND_HALF_UP)
        return f"${k_val:f}".rstrip("0").rstrip(".") + "K Exit"
    return f"{_fmt_usd(exit_cents)} Exit"


# ---------------------------------------------------------------------------
# Exact Rational Hamilton Largest-Remainder Apportionment
# ---------------------------------------------------------------------------


def _apportion_hamilton(total_units: int, weights: Sequence[int | Decimal]) -> list[int]:
    """Apportion non-negative integer `total_units` via exact Hamilton Largest-Remainder.

    Uses exact `fractions.Fraction` quotas so floor and remainder comparisons suffer zero
    floating-point or Decimal truncation drift. Equal remainders break deterministically by
    lowest index. Guarantees `sum(allocated) == total_units` and `all(x >= 0)`.
    """
    if isinstance(total_units, bool) or not isinstance(total_units, int) or total_units < 0:
        raise ValueError(f"total_units must be a non-negative int, got {total_units!r}")
    n = len(weights)
    if n == 0:
        if total_units == 0:
            return []
        raise ValueError("Cannot apportion positive total_units across empty weights")
    if total_units == 0:
        return [0] * n

    frac_weights: list[Fraction] = []
    for idx, w in enumerate(weights):
        if isinstance(w, bool):
            raise ValueError(f"weights[{idx}] must be numeric, got {w!r}")
        fw = Fraction(w)
        if fw < 0:
            raise ValueError(f"weights[{idx}] must be >= 0, got {w!r}")
        frac_weights.append(fw)

    total_weight = sum(frac_weights, Fraction(0))
    if total_weight == 0:
        frac_weights = [Fraction(1)] * n
        total_weight = Fraction(n)

    floors: list[int] = []
    remainders: list[tuple[Fraction, int]] = []
    total_frac = Fraction(total_units)

    for idx, fw in enumerate(frac_weights):
        quota = (total_frac * fw) / total_weight
        floor_i = quota.numerator // quota.denominator
        rem_i = quota - floor_i
        floors.append(floor_i)
        remainders.append((rem_i, idx))

    leftover = total_units - sum(floors)
    remainders.sort(key=lambda pair: (-pair[0], pair[1]))
    for k in range(leftover):
        _, target_idx = remainders[k]
        floors[target_idx] += 1

    if sum(floors) != total_units:
        raise AssertionError(f"Hamilton apportionment violated: {sum(floors)} != {total_units}")
    return floors


# ---------------------------------------------------------------------------
# RFC-8785 JCS Canonical JSON & RFC-6962 Domain-Separated SHA-256 Merkle Tree
# ---------------------------------------------------------------------------


def _jcs_normalize(obj: Any) -> Any:
    """RFC-8785 (JCS) compatible normalization so Python and JS hash identically."""
    if isinstance(obj, bool) or obj is None:
        return obj
    if isinstance(obj, float):
        if obj == 0.0:
            return 0
        if obj.is_integer() and abs(obj) < 1e15:
            return int(obj)
        return obj
    if isinstance(obj, Decimal):
        return str(obj)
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
    return _serialize_jcs(obj)


def _hash_leaf(data: bytes | str) -> str:
    """RFC-6962 domain-separated Merkle leaf hash: SHA-256(0x00 || payload)."""
    raw = data.encode("utf-8") if isinstance(data, str) else data
    return hashlib.sha256(_LEAF_PREFIX + raw).hexdigest()


def _hash_node(left_hex: str, right_hex: str) -> str:
    """RFC-6962 domain-separated Merkle internal node hash: SHA-256(0x01 || left || right)."""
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
# Deterministic Realistic Demo Cap Table Fixture
# ---------------------------------------------------------------------------


def demo_cap_table_payload() -> dict[str, Any]:
    """Return a rich, deterministic Series A cap table payload with SAFEs, Note & Option Pool Shuffle.

    Canonical baseline:
      - Pre-round cap table (`10,000,000` shares):
          - Founder CEO: `5,200,000` common (`52.00%`)
          - Founder CTO: `3,300,000` common (`33.00%`)
          - Issued Employee Options: `700,000` (`7.00%`)
          - Unallocated Option Pool: `800,000` (`8.00%`)
      - 2 YC Post-Money SAFEs:
          - Pre-Seed SAFE: `$500,000`, `$5,000,000` valuation cap, `20.0%` discount
          - Seed SAFE: `$750,000`, `$9,000,000` valuation cap, `20.0%` discount
      - 1 Convertible Note:
          - Bridge Convertible Note: `$250,000` principal, `6.0%` simple annual interest,
            `365` days outstanding (`$15,000` accrued interest -> `$265,000` converting balance),
            `$10,000,000` valuation cap, `20.0%` discount
      - Priced Series A Round:
          - `$12,000,000` pre-money valuation, `$3,000,000` new money (Lead VC `$2,500,000` +
            Strategic Co-Investor `$500,000`), `10.0%` target post-closing unallocated option pool,
            `1.0x` non-participating liquidation preference
      - Exit Scenarios: `$8,000,000`, `$20,000,000`, `$50,000,000`, `$100,000,000`
    """
    return {
        "shop_name": _DEFAULT_SHOP,
        "round_name": _DEFAULT_ROUND,
        "pre_round_holders": [
            {
                "holder_id": "H-001",
                "name": "Founder CEO",
                "share_class": "COMMON",
                "category": "FOUNDER",
                "is_founder": True,
                "is_unallocated_pool": False,
                "shares": 5_200_000,
            },
            {
                "holder_id": "H-002",
                "name": "Founder CTO",
                "share_class": "COMMON",
                "category": "FOUNDER",
                "is_founder": True,
                "is_unallocated_pool": False,
                "shares": 3_300_000,
            },
            {
                "holder_id": "H-003",
                "name": "Issued Employee Options",
                "share_class": "OPTIONS_ISSUED",
                "category": "EMPLOYEE",
                "is_founder": False,
                "is_unallocated_pool": False,
                "shares": 700_000,
            },
            {
                "holder_id": "H-004",
                "name": "Unallocated Option Pool",
                "share_class": "OPTION_POOL_UNALLOCATED",
                "category": "OPTION_POOL",
                "is_founder": False,
                "is_unallocated_pool": True,
                "shares": 800_000,
            },
        ],
        "safes": [
            {
                "instrument_id": "SAFE-001",
                "name": "Pre-Seed SAFE (YC Post-Money)",
                "principal_usd": 500_000.0,
                "valuation_cap_usd": 5_000_000.0,
                "discount_pct": 20.0,
                "post_money": True,
                "seniority": 1,
            },
            {
                "instrument_id": "SAFE-002",
                "name": "Seed SAFE (YC Post-Money)",
                "principal_usd": 750_000.0,
                "valuation_cap_usd": 9_000_000.0,
                "discount_pct": 20.0,
                "post_money": True,
                "seniority": 1,
            },
        ],
        "convertible_notes": [
            {
                "instrument_id": "NOTE-001",
                "name": "Bridge Convertible Note",
                "principal_usd": 250_000.0,
                "interest_rate_pct": 6.0,
                "days_outstanding": 365,
                "valuation_cap_usd": 10_000_000.0,
                "discount_pct": 20.0,
                "post_money": False,
                "seniority": 1,
            },
        ],
        "round_terms": {
            "pre_money_valuation_usd": 12_000_000.0,
            "new_money_usd": 3_000_000.0,
            "target_option_pool_pct": 10.0,
            "liquidation_preference_multiple": 1.0,
            "participating_preferred": False,
        },
        "new_investors": [
            {
                "holder_id": "INV-001",
                "name": "Lead VC (Series A)",
                "investment_usd": 2_500_000.0,
                "seniority": 1,
            },
            {
                "holder_id": "INV-002",
                "name": "Strategic Co-Investor (Series A)",
                "investment_usd": 500_000.0,
                "seniority": 1,
            },
        ],
        "exit_valuations_usd": [8_000_000.0, 20_000_000.0, 50_000_000.0, 100_000_000.0],
    }


# ---------------------------------------------------------------------------
# Input Parsing & Normalization
# ---------------------------------------------------------------------------


def _infer_holder_flags(raw: dict[str, Any]) -> tuple[str, str, bool, bool, bool]:
    """Resolve `(share_class, category, is_founder, is_unallocated_pool, is_preferred)` cleanly."""
    name_upper = _clean_single_line(raw.get("name") or "").upper()
    raw_class = _clean_single_line(raw.get("share_class") or "").upper()
    raw_cat = _clean_single_line(raw.get("category") or raw.get("role") or "").upper()

    if "is_unallocated_pool" in raw and raw["is_unallocated_pool"] is not None:
        is_pool = _parse_strict_bool(raw["is_unallocated_pool"], "holder.is_unallocated_pool")
    else:
        is_pool = (
            raw_cat == "OPTION_POOL"
            or "UNALLOCATED" in raw_class
            or ("UNALLOCATED" in name_upper and "POOL" in name_upper)
        )

    if "is_founder" in raw and raw["is_founder"] is not None:
        is_founder = _parse_strict_bool(raw["is_founder"], "holder.is_founder")
    else:
        is_founder = (not is_pool) and (raw_cat == "FOUNDER" or "FOUNDER" in name_upper)

    if "is_preferred" in raw and raw["is_preferred"] is not None:
        is_preferred = _parse_strict_bool(raw["is_preferred"], "holder.is_preferred")
    else:
        is_preferred = (not is_pool) and ("PREFERRED" in raw_class or raw_cat == "PREFERRED_INVESTOR")

    if is_pool:
        share_class = raw_class or "OPTION_POOL_UNALLOCATED"
        category = raw_cat or "OPTION_POOL"
    elif is_founder:
        share_class = raw_class or "COMMON"
        category = raw_cat or "FOUNDER"
    elif is_preferred:
        share_class = raw_class or "PREFERRED"
        category = raw_cat or "EXISTING_INVESTOR"
    else:
        share_class = raw_class or ("OPTIONS_ISSUED" if "OPTION" in name_upper else "COMMON")
        category = raw_cat or ("EMPLOYEE" if "EMPLOYEE" in name_upper or "OPTION" in name_upper else "COMMON_HOLDER")

    if is_pool and (is_founder or is_preferred):
        raise ValueError(
            f"Holder {raw.get('name')!r} cannot simultaneously be unallocated pool and founder/preferred"
        )
    return share_class, category, is_founder, is_pool, is_preferred


def _parse_pre_round_holders(payload: dict[str, Any]) -> list[dict[str, Any]]:
    raw_list = payload.get("pre_round_holders")
    if raw_list is None:
        raw_list = payload.get("existing_holders")
    if raw_list is None:
        raw_list = payload.get("holders")
    if not isinstance(raw_list, list) or len(raw_list) == 0:
        raise ValueError("pre_round_holders must be a non-empty list of holder dicts")

    parsed: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, entry in enumerate(raw_list):
        if not isinstance(entry, dict):
            raise ValueError(f"pre_round_holders[{idx}] must be a dict, got {type(entry).__name__}")
        name = _clean_single_line(entry.get("name"))
        if not name:
            raise ValueError(f"pre_round_holders[{idx}].name must be a non-empty string")
        raw_id = _clean_single_line(entry.get("holder_id")) or f"H-{idx + 1:03d}"
        if raw_id in seen_ids:
            raw_id = f"{raw_id}-{idx + 1}"
        seen_ids.add(raw_id)

        shares = _parse_nonneg_int(entry.get("shares"), f"pre_round_holders[{idx}].shares", min_value=0)
        share_class, category, is_founder, is_pool, is_preferred = _infer_holder_flags(entry)

        invested_c = (
            _parse_money_cents(
                entry,
                usd_keys=("invested_usd", "investment_usd"),
                cents_keys=("invested_cents", "investment_cents"),
                context=f"pre_round_holders[{idx}]",
                allow_zero=True,
                default_cents=0,
            )
            or 0
        )
        raw_mult = entry.get("liquidation_preference_multiple")
        if raw_mult is not None:
            mult_dec = _parse_strict_decimal(
                raw_mult, f"pre_round_holders[{idx}].liquidation_preference_multiple"
            )
            if mult_dec < _ZERO:
                raise ValueError(
                    f"pre_round_holders[{idx}].liquidation_preference_multiple must be >= 0"
                )
        else:
            mult_dec = _ONE if is_preferred else _ZERO

        explicit_lp = _parse_money_cents(
            entry,
            usd_keys=("liquidation_preference_usd",),
            cents_keys=("liquidation_preference_cents",),
            context=f"pre_round_holders[{idx}]",
            allow_zero=True,
            default_cents=None,
        )
        if explicit_lp is not None:
            lp_cents = explicit_lp
        elif is_preferred:
            lp_cents = _round_half_up_fraction(Fraction(invested_c) * Fraction(mult_dec))
        else:
            lp_cents = 0

        raw_part = entry.get("participating")
        if raw_part is not None:
            part_flag = _parse_strict_bool(raw_part, f"pre_round_holders[{idx}].participating")
        else:
            part_flag = False

        raw_sen = entry.get("seniority")
        if raw_sen is not None:
            seniority = _parse_nonneg_int(raw_sen, f"pre_round_holders[{idx}].seniority", min_value=0)
        else:
            seniority = 1 if is_preferred else 0

        parsed.append(
            {
                "holder_id": raw_id,
                "name": name,
                "share_class": share_class,
                "category": category,
                "is_founder": is_founder,
                "is_unallocated_pool": is_pool,
                "is_preferred": is_preferred,
                "shares": shares,
                "invested_cents": invested_c,
                "liquidation_preference_cents": lp_cents,
                "liquidation_preference_multiple": float(mult_dec),
                "participating": part_flag,
                "seniority": seniority,
            }
        )

    total_shares = sum(h["shares"] for h in parsed)
    if total_shares <= 0:
        raise ValueError("Total pre_round_holders shares must be > 0")
    issued_shares = sum(h["shares"] for h in parsed if not h["is_unallocated_pool"])
    if issued_shares <= 0:
        raise ValueError("pre_round_holders must contain at least one issued (non-pool) share")
    return parsed


def _parse_convertible_instruments(
    payload: dict[str, Any],
    *,
    default_liq_mult: Decimal,
    default_participating: bool,
) -> list[dict[str, Any]]:
    raw_safes = payload.get("safes")
    if raw_safes is None:
        raw_safes = []
    if not isinstance(raw_safes, list):
        raise ValueError(f"safes must be a list, got {type(raw_safes).__name__}")

    raw_notes = payload.get("convertible_notes")
    if raw_notes is None:
        raw_notes = []
    if not isinstance(raw_notes, list):
        raise ValueError(f"convertible_notes must be a list, got {type(raw_notes).__name__}")

    instruments: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for idx, entry in enumerate(raw_safes):
        if not isinstance(entry, dict):
            raise ValueError(f"safes[{idx}] must be a dict, got {type(entry).__name__}")
        ctx = f"safes[{idx}]"
        name = _clean_single_line(entry.get("name") or entry.get("holder_name")) or f"SAFE #{idx + 1}"
        inst_id = _clean_single_line(entry.get("instrument_id") or entry.get("id")) or f"SAFE-{idx + 1:03d}"
        if inst_id in seen_ids:
            inst_id = f"{inst_id}-{idx + 1}"
        seen_ids.add(inst_id)

        principal_c = _parse_money_cents(
            entry,
            usd_keys=("principal_usd", "investment_usd", "amount_usd"),
            cents_keys=("principal_cents", "investment_cents", "amount_cents"),
            context=ctx,
            allow_zero=False,
            required=True,
        )
        assert principal_c is not None

        cap_c = _parse_money_cents(
            entry,
            usd_keys=("valuation_cap_usd", "cap_usd"),
            cents_keys=("valuation_cap_cents", "cap_cents"),
            context=ctx,
            allow_zero=False,
            required=False,
            default_cents=None,
        )

        raw_disc = entry.get("discount_pct", 0)
        disc_dec = _parse_strict_decimal(raw_disc if raw_disc is not None else 0, f"{ctx}.discount_pct")
        if disc_dec < _ZERO or disc_dec >= _HUNDRED:
            raise ValueError(f"{ctx}.discount_pct must be in [0, 100), got {raw_disc!r}")

        raw_pm = entry.get("post_money", True)
        post_money = _parse_strict_bool(True if raw_pm is None else raw_pm, f"{ctx}.post_money")

        raw_mult = entry.get("liquidation_preference_multiple")
        if raw_mult is not None:
            mult_dec = _parse_strict_decimal(raw_mult, f"{ctx}.liquidation_preference_multiple")
            if mult_dec < _ZERO:
                raise ValueError(f"{ctx}.liquidation_preference_multiple must be >= 0, got {raw_mult!r}")
        else:
            mult_dec = default_liq_mult

        raw_part = entry.get("participating")
        part_flag = (
            _parse_strict_bool(raw_part, f"{ctx}.participating")
            if raw_part is not None
            else default_participating
        )
        raw_sen = entry.get("seniority", 1)
        seniority = _parse_nonneg_int(1 if raw_sen is None else raw_sen, f"{ctx}.seniority", min_value=1)

        instruments.append(
            {
                "instrument_id": inst_id,
                "instrument_type": "SAFE",
                "name": name,
                "post_money": post_money,
                "principal_cents": principal_c,
                "interest_rate_pct": _ZERO,
                "days_outstanding": 0,
                "accrued_interest_cents": 0,
                "converting_balance_cents": principal_c,
                "valuation_cap_cents": cap_c,
                "discount_pct": disc_dec,
                "liquidation_preference_multiple": mult_dec,
                "participating": part_flag,
                "seniority": seniority,
            }
        )

    for idx, entry in enumerate(raw_notes):
        if not isinstance(entry, dict):
            raise ValueError(f"convertible_notes[{idx}] must be a dict, got {type(entry).__name__}")
        ctx = f"convertible_notes[{idx}]"
        name = _clean_single_line(entry.get("name") or entry.get("holder_name")) or f"Convertible Note #{idx + 1}"
        inst_id = _clean_single_line(entry.get("instrument_id") or entry.get("id")) or f"NOTE-{idx + 1:03d}"
        if inst_id in seen_ids:
            inst_id = f"{inst_id}-{idx + 1}"
        seen_ids.add(inst_id)

        principal_c = _parse_money_cents(
            entry,
            usd_keys=("principal_usd", "investment_usd", "amount_usd"),
            cents_keys=("principal_cents", "investment_cents", "amount_cents"),
            context=ctx,
            allow_zero=False,
            required=True,
        )
        assert principal_c is not None

        raw_rate = entry.get("interest_rate_pct", 0)
        rate_dec = _parse_strict_decimal(raw_rate if raw_rate is not None else 0, f"{ctx}.interest_rate_pct")
        if rate_dec < _ZERO or rate_dec > _HUNDRED:
            raise ValueError(f"{ctx}.interest_rate_pct must be between 0 and 100, got {raw_rate!r}")

        raw_days = entry.get("days_outstanding", 0)
        days = _parse_nonneg_int(0 if raw_days is None else raw_days, f"{ctx}.days_outstanding", min_value=0)

        # Exact simple interest: principal * (rate_pct / 100) * (days_outstanding / 365)
        interest_frac = (
            Fraction(principal_c) * Fraction(rate_dec) * Fraction(days)
        ) / Fraction(100 * _DAYS_PER_YEAR)
        accrued_c = _round_half_up_fraction(interest_frac)
        converting_c = principal_c + accrued_c

        cap_c = _parse_money_cents(
            entry,
            usd_keys=("valuation_cap_usd", "cap_usd"),
            cents_keys=("valuation_cap_cents", "cap_cents"),
            context=ctx,
            allow_zero=False,
            required=False,
            default_cents=None,
        )

        raw_disc = entry.get("discount_pct", 0)
        disc_dec = _parse_strict_decimal(raw_disc if raw_disc is not None else 0, f"{ctx}.discount_pct")
        if disc_dec < _ZERO or disc_dec >= _HUNDRED:
            raise ValueError(f"{ctx}.discount_pct must be in [0, 100), got {raw_disc!r}")

        raw_pm = entry.get("post_money", False)
        post_money = _parse_strict_bool(False if raw_pm is None else raw_pm, f"{ctx}.post_money")

        raw_mult = entry.get("liquidation_preference_multiple")
        if raw_mult is not None:
            mult_dec = _parse_strict_decimal(raw_mult, f"{ctx}.liquidation_preference_multiple")
            if mult_dec < _ZERO:
                raise ValueError(f"{ctx}.liquidation_preference_multiple must be >= 0, got {raw_mult!r}")
        else:
            mult_dec = default_liq_mult

        raw_part = entry.get("participating")
        part_flag = (
            _parse_strict_bool(raw_part, f"{ctx}.participating")
            if raw_part is not None
            else default_participating
        )
        raw_sen = entry.get("seniority", 1)
        seniority = _parse_nonneg_int(1 if raw_sen is None else raw_sen, f"{ctx}.seniority", min_value=1)

        instruments.append(
            {
                "instrument_id": inst_id,
                "instrument_type": "CONVERTIBLE_NOTE",
                "name": name,
                "post_money": post_money,
                "principal_cents": principal_c,
                "interest_rate_pct": rate_dec,
                "days_outstanding": days,
                "accrued_interest_cents": accrued_c,
                "converting_balance_cents": converting_c,
                "valuation_cap_cents": cap_c,
                "discount_pct": disc_dec,
                "liquidation_preference_multiple": mult_dec,
                "participating": part_flag,
                "seniority": seniority,
            }
        )

    return instruments


def _parse_new_investors(
    payload: dict[str, Any],
    *,
    resolved_new_money_cents: int,
    new_money_overridden: bool,
    round_name: str,
    default_liq_mult: Decimal,
    default_participating: bool,
) -> list[dict[str, Any]]:
    raw_invs = payload.get("new_investors")
    if raw_invs is not None and not isinstance(raw_invs, list):
        raise ValueError(f"new_investors must be a list, got {type(raw_invs).__name__}")

    parsed: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, entry in enumerate(raw_invs or []):
        if not isinstance(entry, dict):
            raise ValueError(f"new_investors[{idx}] must be a dict, got {type(entry).__name__}")
        ctx = f"new_investors[{idx}]"
        name = _clean_single_line(entry.get("name")) or f"{round_name} Investor #{idx + 1}"
        inv_id = _clean_single_line(entry.get("holder_id") or entry.get("id")) or f"INV-{idx + 1:03d}"
        if inv_id in seen_ids:
            inv_id = f"{inv_id}-{idx + 1}"
        seen_ids.add(inv_id)

        inv_c = _parse_money_cents(
            entry,
            usd_keys=("investment_usd", "amount_usd", "principal_usd"),
            cents_keys=("investment_cents", "amount_cents", "principal_cents"),
            context=ctx,
            allow_zero=True,
            required=True,
        )
        assert inv_c is not None

        raw_mult = entry.get("liquidation_preference_multiple")
        if raw_mult is not None:
            mult_dec = _parse_strict_decimal(raw_mult, f"{ctx}.liquidation_preference_multiple")
            if mult_dec < _ZERO:
                raise ValueError(f"{ctx}.liquidation_preference_multiple must be >= 0")
        else:
            mult_dec = default_liq_mult

        raw_part = entry.get("participating")
        part_flag = (
            _parse_strict_bool(raw_part, f"{ctx}.participating")
            if raw_part is not None
            else default_participating
        )
        raw_sen = entry.get("seniority", 1)
        seniority = _parse_nonneg_int(1 if raw_sen is None else raw_sen, f"{ctx}.seniority", min_value=1)

        parsed.append(
            {
                "holder_id": inv_id,
                "name": name,
                "investment_cents": inv_c,
                "liquidation_preference_multiple": mult_dec,
                "participating": part_flag,
                "seniority": seniority,
            }
        )

    if resolved_new_money_cents == 0:
        return []

    if not parsed:
        return [
            {
                "holder_id": "INV-001",
                "name": f"{round_name} New Investors",
                "investment_cents": resolved_new_money_cents,
                "liquidation_preference_multiple": default_liq_mult,
                "participating": default_participating,
                "seniority": 1,
            }
        ]

    inv_sum = sum(i["investment_cents"] for i in parsed)
    if inv_sum != resolved_new_money_cents:
        if new_money_overridden or inv_sum > 0:
            # Scale proportionally via exact Hamilton Largest-Remainder so sum matches exact cents.
            weights = [i["investment_cents"] for i in parsed]
            scaled = _apportion_hamilton(resolved_new_money_cents, weights)
            for inv, amt_c in zip(parsed, scaled, strict=True):
                inv["investment_cents"] = amt_c
        else:
            # All entries were $0 despite positive resolved_new_money_cents -> equal split.
            scaled = _apportion_hamilton(resolved_new_money_cents, [1] * len(parsed))
            for inv, amt_c in zip(parsed, scaled, strict=True):
                inv["investment_cents"] = amt_c

    return [inv for inv in parsed if inv["investment_cents"] > 0]


# ---------------------------------------------------------------------------
# Exact Rational Simultaneous Solver: SAFEs + Convertible Notes + Pool Shuffle
# ---------------------------------------------------------------------------


def _evaluate_instrument_prices(
    inst: dict[str, Any],
    *,
    s0: int,
    s_conv: Fraction,
    pps: Fraction,
) -> tuple[Fraction | None, Fraction | None, Fraction, str]:
    """Compute exact rational `(cap_price, disc_price, effective_price, trigger)` in USD/share."""
    cap_c = inst["valuation_cap_cents"]
    disc_pct: Decimal = inst["discount_pct"]

    cap_price: Fraction | None = None
    if cap_c is not None:
        cap_usd = Fraction(cap_c, 100)
        denom = Fraction(s0) + s_conv if inst["post_money"] else Fraction(s0)
        cap_price = cap_usd / denom

    disc_price: Fraction | None = None
    if disc_pct > _ZERO:
        disc_price = pps * (Fraction(1) - Fraction(disc_pct) / Fraction(100))

    # Deterministic priority: strictly lower price wins; on exact tie CAP beats DISCOUNT,
    # and PRICED_ROUND wins if neither CAP nor DISCOUNT is strictly cheaper than PPS.
    if cap_price is not None and cap_price < pps and (disc_price is None or cap_price <= disc_price):
        return cap_price, disc_price, cap_price, "VALUATION_CAP"
    if disc_price is not None and disc_price < pps:
        return cap_price, disc_price, disc_price, "DISCOUNT"
    return cap_price, disc_price, pps, "PRICED_ROUND"


def _solve_linear_regime(
    *,
    s0: int,
    u0: int,
    v_pre_usd: Fraction,
    v_post_usd: Fraction,
    p_pool: Fraction,
    instruments: list[dict[str, Any]],
    triggers: tuple[str, ...],
    pool_active: bool,
) -> tuple[Fraction, Fraction, Fraction, Fraction]:
    """Analytically solve the exact rational `(s_conv, top_up, c_pre, pps)` for a fixed regime."""
    beta = p_pool * v_post_usd / v_pre_usd
    if pool_active and beta >= 1:
        raise ValueError(
            "Infeasible target_option_pool_pct: target pool plus new investor ownership >= 100%"
        )

    a_pm = Fraction(0)  # sum(B_i / K_i) for post-money CAP instruments
    f_pre = Fraction(0)  # sum(B_i / K_i) for pre-money CAP instruments
    d_disc = Fraction(0)  # sum(B_i / (V_pre * (1 - d_i))) for DISCOUNT / PRICED_ROUND instruments

    for inst, trig in zip(instruments, triggers, strict=True):
        bal_usd = Fraction(inst["converting_balance_cents"], 100)
        if trig == "VALUATION_CAP":
            cap_usd = Fraction(inst["valuation_cap_cents"], 100)
            ratio = bal_usd / cap_usd
            if inst["post_money"]:
                a_pm += ratio
            else:
                f_pre += ratio
        elif trig == "DISCOUNT":
            disc_factor = Fraction(1) - Fraction(inst["discount_pct"]) / Fraction(100)
            d_disc += bal_usd / (v_pre_usd * disc_factor)
        else:  # PRICED_ROUND
            d_disc += bal_usd / v_pre_usd

    s0_f = Fraction(s0)
    u0_f = Fraction(u0)

    if pool_active:
        one_minus_beta = Fraction(1) - beta
        d_eff = d_disc / one_minus_beta
        denom = Fraction(1) - a_pm - d_eff
        if denom <= 0:
            raise ValueError(
                "Convertible instruments and option pool target exceed 100% of pre-money capitalization"
            )
        s_conv = ((a_pm + f_pre) * s0_f + d_eff * (s0_f - u0_f)) / denom
        c_pre = ((s0_f - u0_f) + s_conv) / one_minus_beta
        top_up = beta * c_pre - u0_f
    else:
        denom = Fraction(1) - a_pm - d_disc
        if denom <= 0:
            raise ValueError(
                "Convertible instruments exceed 100% of pre-money capitalization"
            )
        s_conv = ((a_pm + d_disc + f_pre) * s0_f) / denom
        top_up = Fraction(0)
        c_pre = s0_f + s_conv

    if c_pre <= 0:
        raise ValueError("Pre-money capitalization must be strictly positive")
    pps = v_pre_usd / c_pre
    return s_conv, top_up, c_pre, pps


def _solve_continuous_damped_fallback(
    *,
    s0: int,
    u0: int,
    v_pre_cents: int,
    v_post_cents: int,
    p_pool: Fraction,
    instruments: list[dict[str, Any]],
) -> tuple[Fraction, Fraction, Fraction, Fraction]:
    """High-precision damped fixed-point solver for knife-edge CAP/DISCOUNT boundary cases."""
    with localcontext() as ctx:
        ctx.prec = 50
        s0_d = Decimal(s0)
        u0_d = Decimal(u0)
        v_pre_d = Decimal(v_pre_cents) / _HUNDRED
        v_post_d = Decimal(v_post_cents) / _HUNDRED
        p_pool_d = Decimal(p_pool.numerator) / Decimal(p_pool.denominator)
        beta_d = p_pool_d * v_post_d / v_pre_d

        s_conv_d = _ZERO
        top_up_d = _ZERO
        damping = Decimal("0.5")
        for _ in range(400):
            c_pre_d = s0_d + top_up_d + s_conv_d
            pps_d = v_pre_d / c_pre_d
            next_s_conv_d = _ZERO
            for inst in instruments:
                bal_d = Decimal(inst["converting_balance_cents"]) / _HUNDRED
                best_p = pps_d
                if inst["valuation_cap_cents"] is not None:
                    cap_d = Decimal(inst["valuation_cap_cents"]) / _HUNDRED
                    denom_d = s0_d + s_conv_d if inst["post_money"] else s0_d
                    cap_p = cap_d / denom_d
                    if cap_p < best_p:
                        best_p = cap_p
                if inst["discount_pct"] > _ZERO:
                    disc_p = pps_d * (_ONE - inst["discount_pct"] / _HUNDRED)
                    if disc_p < best_p:
                        best_p = disc_p
                next_s_conv_d += bal_d / best_p

            next_top_up_d = max(_ZERO, beta_d * (s0_d + top_up_d + next_s_conv_d) - u0_d)
            if abs(next_s_conv_d - s_conv_d) < Decimal("1e-18") and abs(next_top_up_d - top_up_d) < Decimal("1e-18"):
                s_conv_d = next_s_conv_d
                top_up_d = next_top_up_d
                break
            s_conv_d = s_conv_d + damping * (next_s_conv_d - s_conv_d)
            top_up_d = top_up_d + damping * (next_top_up_d - top_up_d)

        s_conv_f = Fraction(s_conv_d)
        top_up_f = Fraction(max(_ZERO, top_up_d))
        c_pre_f = Fraction(s0) + top_up_f + s_conv_f
        pps_f = Fraction(v_pre_cents, 100) / c_pre_f
        return s_conv_f, top_up_f, c_pre_f, pps_f


def _solve_round_equilibrium(
    *,
    s0: int,
    u0: int,
    v_pre_cents: int,
    m_new_cents: int,
    target_pool_pct: Decimal,
    instruments: list[dict[str, Any]],
) -> tuple[Fraction, Fraction, Fraction, Fraction]:
    """Solve the exact coupled VC financing system (SAFEs + Notes + Option Pool Shuffle)."""
    v_pre_usd = Fraction(v_pre_cents, 100)
    v_post_cents = v_pre_cents + m_new_cents
    v_post_usd = Fraction(v_post_cents, 100)
    p_pool = Fraction(target_pool_pct) / Fraction(100)

    # Feasibility check: when existing non-pool shares > 0, target pool + new investor % must be < 100%.
    beta = p_pool * v_post_usd / v_pre_usd
    if p_pool > 0 and beta >= 1:
        raise ValueError(
            "Infeasible target_option_pool_pct: post-closing option pool plus new investor share >= 100%"
        )

    # Initial trigger guess based on headline valuation cap vs discounted pre-money.
    init_triggers: list[str] = []
    for inst in instruments:
        cap_c = inst["valuation_cap_cents"]
        disc_pct = inst["discount_pct"]
        eff_disc_val = Fraction(v_pre_cents) * (Fraction(1) - Fraction(disc_pct) / Fraction(100))
        if cap_c is not None and Fraction(cap_c) < Fraction(v_pre_cents) and (
            disc_pct == _ZERO or Fraction(cap_c) <= eff_disc_val
        ):
            init_triggers.append("VALUATION_CAP")
        elif disc_pct > _ZERO:
            init_triggers.append("DISCOUNT")
        else:
            init_triggers.append("PRICED_ROUND")

    triggers: tuple[str, ...] = tuple(init_triggers)
    pool_active = p_pool > 0 and (Fraction(u0) < beta * Fraction(s0))

    seen_states: set[tuple[tuple[str, ...], bool]] = set()
    for _ in range(32):
        state = (triggers, pool_active)
        if state in seen_states:
            # Rare knife-edge boundary cycle: resolve with high-precision continuous damped solver.
            return _solve_continuous_damped_fallback(
                s0=s0,
                u0=u0,
                v_pre_cents=v_pre_cents,
                v_post_cents=v_post_cents,
                p_pool=p_pool,
                instruments=instruments,
            )
        seen_states.add(state)

        s_conv, top_up, c_pre, pps = _solve_linear_regime(
            s0=s0,
            u0=u0,
            v_pre_usd=v_pre_usd,
            v_post_usd=v_post_usd,
            p_pool=p_pool,
            instruments=instruments,
            triggers=triggers,
            pool_active=pool_active,
        )

        # Check pool-top-up sign consistency.
        next_pool_active = p_pool > 0 and (beta * c_pre > Fraction(u0))
        if pool_active and top_up <= 0:
            next_pool_active = False

        # Re-evaluate exact conversion triggers at solved `(s_conv, pps)`.
        next_triggers_list: list[str] = []
        for inst in instruments:
            _, _, _, trig = _evaluate_instrument_prices(inst, s0=s0, s_conv=s_conv, pps=pps)
            next_triggers_list.append(trig)
        next_triggers = tuple(next_triggers_list)

        if next_triggers == triggers and next_pool_active == pool_active:
            return s_conv, max(Fraction(0), top_up), c_pre, pps

        triggers = next_triggers
        pool_active = next_pool_active

    return _solve_continuous_damped_fallback(
        s0=s0,
        u0=u0,
        v_pre_cents=v_pre_cents,
        v_post_cents=v_post_cents,
        p_pool=p_pool,
        instruments=instruments,
    )


# ---------------------------------------------------------------------------
# Exact Multi-Class Exit Waterfall & Rational Conversion Equilibrium Engine
# ---------------------------------------------------------------------------


def _waterfall_class_key(holder: dict[str, Any]) -> str:
    """Group preferred holders sharing identical economic conversion terms (class/seniority/pref-per-share)."""
    shares = int(holder["shares"])
    lp_c = int(holder["liquidation_preference_cents"])
    sen = int(holder["seniority"])
    # Round cost basis to exact rational ratio key so pari passu co-investors of the same class act together.
    ratio = Fraction(lp_c, shares) if shares > 0 else Fraction(0)
    return f"{holder['share_class']}|S{sen}|{ratio.numerator}/{ratio.denominator}"


def _distribute_exit_proceeds(
    exit_cents: int,
    issued_holders: list[dict[str, Any]],
    taking_pref_classes: set[str],
) -> tuple[dict[str, int], dict[str, int]]:
    """Compute exact `(pref_payouts, residual_payouts)` in integer cents for fixed preferred elections."""
    pref_pay: dict[str, int] = {h["holder_id"]: 0 for h in issued_holders}
    res_pay: dict[str, int] = {h["holder_id"]: 0 for h in issued_holders}

    if exit_cents == 0 or not issued_holders:
        return pref_pay, res_pay

    remaining = exit_cents

    # Step 1: Liquidation preferences by seniority descending (pari passu within each tier).
    pref_takers = [
        h
        for h in issued_holders
        if h["is_preferred"]
        and int(h["liquidation_preference_cents"]) > 0
        and (h["participating"] or _waterfall_class_key(h) in taking_pref_classes)
    ]

    if pref_takers and remaining > 0:
        tiers: dict[int, list[dict[str, Any]]] = {}
        for h in pref_takers:
            tiers.setdefault(int(h["seniority"]), []).append(h)
        for sen in sorted(tiers.keys(), reverse=True):
            if remaining <= 0:
                break
            tier_holders = tiers[sen]
            tier_total_lp = sum(int(h["liquidation_preference_cents"]) for h in tier_holders)
            if tier_total_lp <= 0:
                continue
            if remaining >= tier_total_lp:
                for h in tier_holders:
                    pref_pay[h["holder_id"]] = int(h["liquidation_preference_cents"])
                remaining -= tier_total_lp
            else:
                weights = [int(h["liquidation_preference_cents"]) for h in tier_holders]
                alloc = _apportion_hamilton(remaining, weights)
                for h, amt in zip(tier_holders, alloc, strict=True):
                    pref_pay[h["holder_id"]] = amt
                remaining = 0

    # Step 2: Residual proceeds pro-rata by shares across common + converting non-part + participating pref.
    if remaining > 0:
        residual_pool = [
            h
            for h in issued_holders
            if (not h["is_preferred"])
            or h["participating"]
            or (_waterfall_class_key(h) not in taking_pref_classes)
        ]
        if not residual_pool:
            # Defensive conservation fallback (unreachable in rational equilibrium).
            residual_pool = list(issued_holders)
        share_weights = [int(h["shares"]) for h in residual_pool]
        alloc = _apportion_hamilton(remaining, share_weights)
        for h, amt in zip(residual_pool, alloc, strict=True):
            res_pay[h["holder_id"]] = amt

    return pref_pay, res_pay


def _solve_exit_scenario(
    exit_cents: int,
    post_round_holders: list[dict[str, Any]],
) -> dict[str, Any]:
    """Solve rational multi-class exit waterfall for a single exit valuation with exact `0c` conservation."""
    issued_holders = [
        h
        for h in post_round_holders
        if (not h["is_unallocated_pool"])
        and (int(h["shares"]) > 0 or int(h["liquidation_preference_cents"]) > 0)
    ]

    # Group non-participating preferred holders with positive preference by economic class key.
    non_part_classes: dict[str, list[dict[str, Any]]] = {}
    for h in issued_holders:
        if h["is_preferred"] and (not h["participating"]) and int(h["liquidation_preference_cents"]) > 0:
            non_part_classes.setdefault(_waterfall_class_key(h), []).append(h)

    taking_pref: set[str] = set()

    if exit_cents > 0 and non_part_classes:
        seen_states: set[frozenset[str]] = set()
        # Pass 1: Move converting classes to TAKE_PREFERENCE starting from highest preference-per-share.
        for _ in range(len(non_part_classes) * 3 + 4):
            state_key = frozenset(taking_pref)
            if state_key in seen_states:
                break
            seen_states.add(state_key)

            cur_pref, cur_res = _distribute_exit_proceeds(exit_cents, issued_holders, taking_pref)
            cur_tot = {hid: cur_pref[hid] + cur_res[hid] for hid in cur_pref}

            # Check if any currently converting class strictly gains by taking preference.
            to_take: list[tuple[Fraction, str]] = []
            for ck, members in non_part_classes.items():
                if ck in taking_pref:
                    continue
                cur_sum = sum(cur_tot[h["holder_id"]] for h in members)
                alt_pref, alt_res = _distribute_exit_proceeds(
                    exit_cents, issued_holders, taking_pref | {ck}
                )
                alt_sum = sum(alt_pref[h["holder_id"]] + alt_res[h["holder_id"]] for h in members)
                if alt_sum > cur_sum:
                    pref_per_share = Fraction(
                        sum(int(h["liquidation_preference_cents"]) for h in members),
                        sum(int(h["shares"]) for h in members),
                    )
                    to_take.append((pref_per_share, ck))

            if to_take:
                to_take.sort(key=lambda pair: (-pair[0], pair[1]))
                taking_pref.add(to_take[0][1])
                continue

            # Reverse check (multi-seniority safeguard): does any class in taking_pref strictly gain by converting?
            to_convert: list[tuple[Fraction, str]] = []
            for ck, members in non_part_classes.items():
                if ck not in taking_pref:
                    continue
                cur_sum = sum(cur_tot[h["holder_id"]] for h in members)
                alt_pref, alt_res = _distribute_exit_proceeds(
                    exit_cents, issued_holders, taking_pref - {ck}
                )
                alt_sum = sum(alt_pref[h["holder_id"]] + alt_res[h["holder_id"]] for h in members)
                if alt_sum > cur_sum:
                    pref_per_share = Fraction(
                        sum(int(h["liquidation_preference_cents"]) for h in members),
                        sum(int(h["shares"]) for h in members),
                    )
                    to_convert.append((pref_per_share, ck))

            if to_convert:
                to_convert.sort(key=lambda pair: (pair[0], pair[1]))
                taking_pref.remove(to_convert[0][1])
                continue

            break

    final_pref, final_res = _distribute_exit_proceeds(exit_cents, issued_holders, taking_pref)

    # Assemble payouts aligned 1-to-1 with post_round_holders.
    raw_payout_cents_list: list[int] = []
    payout_rows: list[dict[str, Any]] = []
    pref_taking_count = 0
    pref_converting_count = 0
    pref_participating_count = 0

    for h in post_round_holders:
        hid = h["holder_id"]
        if h["is_unallocated_pool"]:
            p_pref = 0
            p_res = 0
            election = "UNALLOCATED_CANCELED"
        elif exit_cents == 0:
            p_pref = 0
            p_res = 0
            election = "ZERO_PROCEEDS"
        else:
            p_pref = final_pref.get(hid, 0)
            p_res = final_res.get(hid, 0)
            if h["is_preferred"]:
                if h["participating"]:
                    election = "PARTICIPATING"
                    pref_participating_count += 1
                elif _waterfall_class_key(h) in taking_pref:
                    election = "TAKE_PREFERENCE"
                    pref_taking_count += 1
                else:
                    election = "CONVERT_TO_COMMON"
                    pref_converting_count += 1
            else:
                election = "COMMON_PRO_RATA"

        p_total = p_pref + p_res
        raw_payout_cents_list.append(p_total)
        inv_c = int(h["invested_cents"])
        moic = _fraction_to_float_2dp(Fraction(p_total, inv_c)) if inv_c > 0 else None

        payout_rows.append(
            {
                "holder_id": hid,
                "name": h["name"],
                "share_class": h["share_class"],
                "category": h["category"],
                "is_founder": h["is_founder"],
                "is_preferred": h["is_preferred"],
                "shares": int(h["shares"]),
                "election": election,
                "preference_payout_cents": p_pref,
                "preference_payout_usd": _cents_to_usd(p_pref),
                "residual_payout_cents": p_res,
                "residual_payout_usd": _cents_to_usd(p_res),
                "payout_cents": p_total,
                "payout_usd": _cents_to_usd(p_total),
                "payout_bps": 0,  # filled via Hamilton below
                "payout_pct": 0.0,
                "moic": moic,
            }
        )

    payout_bps_list = (
        _apportion_hamilton(_TEN_THOUSAND, raw_payout_cents_list)
        if exit_cents > 0
        else [0] * len(payout_rows)
    )
    for row, bps in zip(payout_rows, payout_bps_list, strict=True):
        row["payout_bps"] = bps
        row["payout_pct"] = _bps_to_pct(bps)

    total_payout_c = sum(p["payout_cents"] for p in payout_rows)
    preferred_payout_c = sum(p["payout_cents"] for p in payout_rows if p["is_preferred"])
    common_payout_c = sum(p["payout_cents"] for p in payout_rows if not p["is_preferred"])
    founder_payout_c = sum(p["payout_cents"] for p in payout_rows if p["is_founder"])
    founder_payout_bps = sum(p["payout_bps"] for p in payout_rows if p["is_founder"])

    conservation_ok = (
        total_payout_c == exit_cents
        and all(p["payout_cents"] >= 0 for p in payout_rows)
        and sum(p["payout_bps"] for p in payout_rows) == (_TEN_THOUSAND if exit_cents > 0 else 0)
    )
    if not conservation_ok:
        raise AssertionError(
            f"Exit waterfall conservation failed at exit_cents={exit_cents}: total_payout={total_payout_c}"
        )

    return {
        "scenario_label": _fmt_exit_label(exit_cents),
        "exit_valuation_cents": exit_cents,
        "exit_valuation_usd": _cents_to_usd(exit_cents),
        "total_payout_cents": total_payout_c,
        "total_payout_usd": _cents_to_usd(total_payout_c),
        "preferred_payout_cents": preferred_payout_c,
        "preferred_payout_usd": _cents_to_usd(preferred_payout_c),
        "common_payout_cents": common_payout_c,
        "common_payout_usd": _cents_to_usd(common_payout_c),
        "founder_payout_cents": founder_payout_c,
        "founder_payout_usd": _cents_to_usd(founder_payout_c),
        "founder_payout_pct": _bps_to_pct(founder_payout_bps),
        "preferred_taking_preference_count": pref_taking_count,
        "preferred_converting_count": pref_converting_count,
        "preferred_participating_count": pref_participating_count,
        "conservation_verified": conservation_ok,
        "payouts": payout_rows,
    }


# ---------------------------------------------------------------------------
# Alerts & Executive Status Classification
# ---------------------------------------------------------------------------


def _build_alerts(
    *,
    round_terms: dict[str, Any],
    instrument_conversions: list[dict[str, Any]],
    post_round_holders: list[dict[str, Any]],
    exit_waterfall: list[dict[str, Any]],
    pps_without_top_up_usd: float,
) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []

    founder_pre_shares = int(round_terms["founder_pre_shares"])
    founder_pre_pct = float(round_terms["founder_pre_pct"])
    founder_post_pct = float(round_terms["founder_post_pct"])
    founder_dilution_pct = float(round_terms["founder_dilution_pct"])

    # 1. FOUNDER_DILUTION_ALERT
    if founder_pre_shares > 0 and (founder_post_pct < 50.0 or founder_dilution_pct >= 25.0):
        if founder_post_pct < 40.0 or founder_dilution_pct >= 45.0:
            sev = "CRITICAL"
        elif founder_post_pct < 50.0 or founder_dilution_pct >= 30.0:
            sev = "HIGH"
        else:
            sev = "MEDIUM"
        control_note = (
            "Founders fall below 50.00% voting majority control."
            if founder_post_pct < 50.0
            else "Founders retain >50% control, but single-round dilution is elevated."
        )
        alerts.append(
            {
                "code": "FOUNDER_DILUTION_ALERT",
                "severity": sev,
                "title": "Founder Ownership Dilution & Control Watch",
                "message": (
                    f"Founder ownership dilutes from {founder_pre_pct:.2f}% to {founder_post_pct:.2f}% "
                    f"(-{founder_dilution_pct:.2f} pp). {control_note}"
                ),
                "metric_value": founder_post_pct,
            }
        )

    # 2. SAFE_CAP_COMPRESSION
    cap_triggered = [c for c in instrument_conversions if c["conversion_trigger"] == "VALUATION_CAP"]
    total_conv_bps = sum(int(c["post_round_ownership_bps"]) for c in instrument_conversions)
    total_conv_pct = _bps_to_pct(total_conv_bps)
    if cap_triggered:
        max_eff_disc = max(float(c["effective_discount_pct"]) for c in cap_triggered)
        total_paper_gain_c = sum(int(c["paper_gain_cents"]) for c in instrument_conversions)
        sev = "HIGH" if (max_eff_disc >= 45.0 or total_conv_pct >= 15.0) else "MEDIUM"
        names = ", ".join(str(c["name"]) for c in cap_triggered)
        alerts.append(
            {
                "code": "SAFE_CAP_COMPRESSION",
                "severity": sev,
                "title": "SAFE / Note Valuation Cap Compression",
                "message": (
                    f"{len(cap_triggered)} instrument(s) ({names}) convert on valuation cap with up to "
                    f"{max_eff_disc:.2f}% effective discount to round PPS; all converting instruments take "
                    f"{total_conv_pct:.2f}% post-round ({_fmt_usd(total_paper_gain_c)} paper value uplift)."
                ),
                "metric_value": max_eff_disc,
            }
        )
    elif instrument_conversions and total_conv_pct >= 10.0:
        alerts.append(
            {
                "code": "SAFE_CAP_COMPRESSION",
                "severity": "INFO",
                "title": "Convertible Instruments Dilution Impact",
                "message": (
                    f"{len(instrument_conversions)} converting instrument(s) absorb {total_conv_pct:.2f}% "
                    f"of post-round fully diluted ownership."
                ),
                "metric_value": total_conv_pct,
            }
        )

    # 3. POOL_SHUFFLE_IMPACT
    top_up = int(round_terms["option_pool_top_up_shares"])
    total_fd = int(round_terms["total_fully_diluted_shares"])
    if top_up > 0 and total_fd > 0:
        top_up_pct = _fraction_to_float_2dp(Fraction(top_up * 100, total_fd))
        pps_actual = float(round_terms["price_per_share_usd"])
        pps_drop_pct = (
            _dec_to_float_2dp(
                ((Decimal(str(pps_without_top_up_usd)) - Decimal(str(pps_actual))) / Decimal(str(pps_without_top_up_usd)))
                * _HUNDRED
            )
            if pps_without_top_up_usd > 0
            else 0.0
        )
        sev = "HIGH" if top_up_pct >= 5.0 else ("MEDIUM" if top_up_pct >= 2.0 else "INFO")
        alerts.append(
            {
                "code": "POOL_SHUFFLE_IMPACT",
                "severity": sev,
                "title": "Pre-Closing Option Pool Shuffle Dilution",
                "message": (
                    f"Option pool top-up adds {top_up:,} shares ({top_up_pct:.2f}% of post-round FD) out of "
                    f"pre-money capitalization to hit {round_terms['actual_unallocated_pool_pct']:.2f}% unallocated pool, "
                    f"reducing round PPS from {_fmt_pps(pps_without_top_up_usd)} to {_fmt_pps(pps_actual)} "
                    f"(-{pps_drop_pct:.2f}%)."
                ),
                "metric_value": top_up_pct,
            }
        )

    # 4. LIQUIDATION_OVERHANG
    liq_mult = float(round_terms["liquidation_preference_multiple"])
    part_pref = bool(round_terms["participating_preferred"])
    total_lp_c = int(round_terms["total_liquidation_preference_cents"])
    positive_exits = [sc for sc in exit_waterfall if int(sc["exit_valuation_cents"]) > 0]
    common_wipeout_exits = [sc for sc in positive_exits if int(sc["common_payout_cents"]) == 0]
    pref_taken_exits = [sc for sc in positive_exits if int(sc["preferred_taking_preference_count"]) > 0]

    has_preferred = any(h["is_preferred"] for h in post_round_holders)
    if has_preferred and (common_wipeout_exits or liq_mult > 1.0 or part_pref or pref_taken_exits):
        if common_wipeout_exits or liq_mult >= 2.0:
            sev = "CRITICAL"
        elif part_pref or liq_mult > 1.0:
            sev = "HIGH"
        else:
            sev = "MEDIUM"

        detail_parts: list[str] = [
            f"Total preferred liquidation preference stack is {_fmt_usd(total_lp_c)} ({liq_mult:.2f}x"
            + (", participating double-dip)." if part_pref else ", non-participating).")
        ]
        if common_wipeout_exits:
            labels = ", ".join(sc["scenario_label"] for sc in common_wipeout_exits)
            detail_parts.append(f"Common receives $0.00 (full wipeout) at: {labels}.")
        elif pref_taken_exits:
            lowest = pref_taken_exits[0]
            pref_share_pct = _fraction_to_float_2dp(
                Fraction(int(lowest["preferred_payout_cents"]) * 100, int(lowest["exit_valuation_cents"]))
            )
            detail_parts.append(
                f"At {lowest['scenario_label']}, {lowest['preferred_taking_preference_count']} preferred "
                f"holder(s) elect TAKE_PREFERENCE, capturing {_fmt_usd(int(lowest['preferred_payout_cents']))} "
                f"({pref_share_pct:.2f}% of exit proceeds)."
            )
        elif part_pref:
            detail_parts.append(
                "Participating preferred captures preference off the top AND pro-rata residual on every exit."
            )

        alerts.append(
            {
                "code": "LIQUIDATION_OVERHANG",
                "severity": sev,
                "title": "Preferred Liquidation Preference Overhang",
                "message": " ".join(detail_parts),
                "metric_value": _cents_to_usd(total_lp_c),
            }
        )

    return alerts


def _classify_status(round_terms: dict[str, Any]) -> str:
    """Determine deterministic governance status (`HEALTHY`, `DILUTION_WATCH`, `CONTROL_ALERT`)."""
    founder_pre_shares = int(round_terms["founder_pre_shares"])
    if founder_pre_shares <= 0:
        return "HEALTHY"
    founder_post_pct = float(round_terms["founder_post_pct"])
    founder_dilution_pct = float(round_terms["founder_dilution_pct"])
    if founder_post_pct < 50.0 or founder_dilution_pct >= 40.0:
        return "CONTROL_ALERT"
    if founder_post_pct < 60.0 or founder_dilution_pct >= 25.0:
        return "DILUTION_WATCH"
    return "HEALTHY"


# ---------------------------------------------------------------------------
# Main Public Simulation Engine
# ---------------------------------------------------------------------------


def simulate_cap_table(
    cap_table_payload: dict[str, Any] | None = None,
    *,
    demo: bool = False,
    shop_name: str = "our shop",
    round_name: str = "Series A",
    pre_money_valuation_usd: float | Decimal | None = None,
    new_money_usd: float | Decimal | None = None,
    target_option_pool_pct: float | Decimal | None = None,
    exit_valuations_usd: list[float | Decimal] | None = None,
    liquidation_preference_multiple: float | Decimal | None = None,
    participating_preferred: bool | None = None,
) -> dict[str, Any]:
    """Simulate a priced equity financing round with SAFEs, Convertible Notes, Option Pool Shuffle & Exit Waterfall.

    Pure deterministic sidecar: deep-copies `cap_table_payload` immediately and NEVER mutates inputs.
    Verifies exact integer share conservation, exact `10000` bps Hamilton ownership conservation,
    exact `0c` exit proceeds conservation across every exit scenario, and anchors all deterministic
    claims under an RFC-6962 SHA-256 Merkle root (`cap_table_merkle_root`).
    """
    _parse_strict_bool(demo, "demo")
    if participating_preferred is not None:
        _parse_strict_bool(participating_preferred, "participating_preferred")

    if cap_table_payload is None:
        if demo:
            payload = demo_cap_table_payload()
        else:
            raise ValueError("cap_table_payload is required when demo=False")
    else:
        if not isinstance(cap_table_payload, dict):
            raise ValueError(
                f"cap_table_payload must be a dict or None, got {type(cap_table_payload).__name__}"
            )
        payload = copy.deepcopy(cap_table_payload)

    # Resolve shop_name and round_name cleanly: explicit non-default kwargs override payload.
    clean_shop_arg = _clean_single_line(shop_name)
    payload_shop = _clean_single_line(payload.get("shop_name") or payload.get("shop"))
    resolved_shop = (
        clean_shop_arg
        if (clean_shop_arg and clean_shop_arg != _DEFAULT_SHOP)
        else (payload_shop or clean_shop_arg or _DEFAULT_SHOP)
    )

    raw_round_terms = payload.get("round_terms")
    if raw_round_terms is not None and not isinstance(raw_round_terms, dict):
        raise ValueError(f"round_terms must be a dict, got {type(raw_round_terms).__name__}")
    rt_in = raw_round_terms or {}

    clean_round_arg = _clean_single_line(round_name)
    payload_round = _clean_single_line(payload.get("round_name") or rt_in.get("round_name"))
    resolved_round = (
        clean_round_arg
        if (clean_round_arg and clean_round_arg != _DEFAULT_ROUND)
        else (payload_round or clean_round_arg or _DEFAULT_ROUND)
    )

    # Parse round terms (kwargs take precedence over payload.round_terms / payload top-level).
    if pre_money_valuation_usd is not None:
        pre_money_dec = _parse_strict_decimal(pre_money_valuation_usd, "pre_money_valuation_usd")
        if pre_money_dec <= _ZERO:
            raise ValueError(f"pre_money_valuation_usd must be > 0, got {pre_money_valuation_usd!r}")
        pre_money_cents = _to_cents(pre_money_dec)
        if pre_money_cents <= 0:
            raise ValueError(f"pre_money_valuation_usd must be > 0 cents, got {pre_money_valuation_usd!r}")
    else:
        pm_c = _parse_money_cents(
            rt_in if "pre_money_valuation_usd" in rt_in or "pre_money_valuation_cents" in rt_in else payload,
            usd_keys=("pre_money_valuation_usd",),
            cents_keys=("pre_money_valuation_cents",),
            context="round_terms",
            allow_zero=False,
            required=True,
        )
        assert pm_c is not None
        pre_money_cents = pm_c

    new_money_overridden = new_money_usd is not None
    if new_money_usd is not None:
        new_money_dec = _parse_strict_decimal(new_money_usd, "new_money_usd")
        if new_money_dec < _ZERO:
            raise ValueError(f"new_money_usd must be >= 0, got {new_money_usd!r}")
        new_money_cents = _to_cents(new_money_dec)
    else:
        nm_source = (
            rt_in
            if ("new_money_usd" in rt_in or "new_money_cents" in rt_in)
            else payload
        )
        nm_explicit = _parse_money_cents(
            nm_source,
            usd_keys=("new_money_usd",),
            cents_keys=("new_money_cents",),
            context="round_terms",
            allow_zero=True,
            required=False,
            default_cents=None,
        )
        if nm_explicit is not None:
            new_money_cents = nm_explicit
        elif isinstance(payload.get("new_investors"), list):
            inv_total = 0
            for idx, inv_row in enumerate(payload["new_investors"]):
                if not isinstance(inv_row, dict):
                    raise ValueError(f"new_investors[{idx}] must be a dict")
                amt = _parse_money_cents(
                    inv_row,
                    usd_keys=("investment_usd", "amount_usd", "principal_usd"),
                    cents_keys=("investment_cents", "amount_cents", "principal_cents"),
                    context=f"new_investors[{idx}]",
                    allow_zero=True,
                    required=True,
                )
                assert amt is not None
                inv_total += amt
            new_money_cents = inv_total
        else:
            new_money_cents = 0

    post_money_cents = pre_money_cents + new_money_cents

    raw_pool_pct = (
        target_option_pool_pct
        if target_option_pool_pct is not None
        else rt_in.get("target_option_pool_pct", payload.get("target_option_pool_pct", 0))
    )
    target_pool_dec = _parse_strict_decimal(
        0 if raw_pool_pct is None else raw_pool_pct, "target_option_pool_pct"
    )
    if target_pool_dec < _ZERO or target_pool_dec >= _HUNDRED:
        raise ValueError(f"target_option_pool_pct must be in [0, 100), got {raw_pool_pct!r}")

    raw_liq_mult = (
        liquidation_preference_multiple
        if liquidation_preference_multiple is not None
        else rt_in.get(
            "liquidation_preference_multiple",
            payload.get("liquidation_preference_multiple", 1.0),
        )
    )
    liq_mult_dec = _parse_strict_decimal(
        1 if raw_liq_mult is None else raw_liq_mult, "liquidation_preference_multiple"
    )
    if liq_mult_dec < _ZERO:
        raise ValueError(f"liquidation_preference_multiple must be >= 0, got {raw_liq_mult!r}")

    if participating_preferred is not None:
        resolved_participating = participating_preferred
    else:
        raw_pp = rt_in.get("participating_preferred", payload.get("participating_preferred", False))
        resolved_participating = _parse_strict_bool(
            False if raw_pp is None else raw_pp, "participating_preferred"
        )

    # Parse exit valuations
    if exit_valuations_usd is not None:
        if not isinstance(exit_valuations_usd, (list, tuple)):
            raise ValueError(
                f"exit_valuations_usd must be a list of numbers, got {type(exit_valuations_usd).__name__}"
            )
        raw_exits: list[Any] = list(exit_valuations_usd)
    else:
        payload_exits = payload.get("exit_valuations_usd")
        if payload_exits is None:
            raw_exits = list(_DEFAULT_EXIT_VALUATIONS_USD)
        elif isinstance(payload_exits, (list, tuple)):
            raw_exits = list(payload_exits)
        else:
            raise ValueError(
                f"exit_valuations_usd must be a list of numbers, got {type(payload_exits).__name__}"
            )

    exit_valuations_cents: list[int] = []
    for idx, raw_ex in enumerate(raw_exits):
        ex_dec = _parse_strict_decimal(raw_ex, f"exit_valuations_usd[{idx}]")
        if ex_dec < _ZERO:
            raise ValueError(f"exit_valuations_usd[{idx}] must be >= 0, got {raw_ex!r}")
        exit_valuations_cents.append(_to_cents(ex_dec))

    # 1. Parse Pre-Round Cap Table
    parsed_pre = _parse_pre_round_holders(payload)
    total_pre_round_shares = sum(h["shares"] for h in parsed_pre)
    existing_unallocated_pool_shares = sum(h["shares"] for h in parsed_pre if h["is_unallocated_pool"])
    founder_pre_shares = sum(h["shares"] for h in parsed_pre if h["is_founder"])

    pre_bps_list = _apportion_hamilton(_TEN_THOUSAND, [h["shares"] for h in parsed_pre])
    pre_round_holders: list[dict[str, Any]] = []
    for h, bps in zip(parsed_pre, pre_bps_list, strict=True):
        pre_round_holders.append(
            {
                "holder_id": h["holder_id"],
                "name": h["name"],
                "share_class": h["share_class"],
                "category": h["category"],
                "is_founder": h["is_founder"],
                "is_unallocated_pool": h["is_unallocated_pool"],
                "shares": h["shares"],
                "ownership_bps": bps,
                "ownership_pct": _bps_to_pct(bps),
            }
        )

    # 2. Parse SAFEs, Convertible Notes & New Investors
    instruments = _parse_convertible_instruments(
        payload,
        default_liq_mult=liq_mult_dec,
        default_participating=resolved_participating,
    )
    new_investors = _parse_new_investors(
        payload,
        resolved_new_money_cents=new_money_cents,
        new_money_overridden=new_money_overridden,
        round_name=resolved_round,
        default_liq_mult=liq_mult_dec,
        default_participating=resolved_participating,
    )

    # 3. Solve Exact Simultaneous Equilibrium (SAFEs + Notes + Option Pool Shuffle)
    s_conv_cont, top_up_cont, _c_pre_cont, pps_cont = _solve_round_equilibrium(
        s0=total_pre_round_shares,
        u0=existing_unallocated_pool_shares,
        v_pre_cents=pre_money_cents,
        m_new_cents=new_money_cents,
        target_pool_pct=target_pool_dec,
        instruments=instruments,
    )

    option_pool_top_up_shares = max(0, _round_half_up_fraction(top_up_cont))

    # Compute exact integer conversion shares for each SAFE and Convertible Note
    safe_conversion_shares = 0
    note_conversion_shares = 0
    inst_results_temp: list[dict[str, Any]] = []

    for inst in instruments:
        cap_p, disc_p, eff_p, trig = _evaluate_instrument_prices(
            inst,
            s0=total_pre_round_shares,
            s_conv=s_conv_cont,
            pps=pps_cont,
        )
        bal_usd = Fraction(inst["converting_balance_cents"], 100)
        shares_issued = _round_half_up_fraction(bal_usd / eff_p)
        if inst["instrument_type"] == "SAFE":
            safe_conversion_shares += shares_issued
        else:
            note_conversion_shares += shares_issued

        inst_results_temp.append(
            {
                "inst": inst,
                "cap_price_frac": cap_p,
                "disc_price_frac": disc_p,
                "eff_price_frac": eff_p,
                "trigger": trig,
                "shares_issued": shares_issued,
            }
        )

    # Final integer pre-money share base & exact Series A PPS
    pre_money_shares_int = (
        total_pre_round_shares
        + option_pool_top_up_shares
        + safe_conversion_shares
        + note_conversion_shares
    )
    pps_final_frac = Fraction(pre_money_cents, 100) / Fraction(pre_money_shares_int)
    pps_final_usd = _fraction_to_float_6dp(pps_final_frac)

    # Counterfactual PPS without option pool top-up (for executive pool shuffle impact alert)
    pre_money_no_topup_int = total_pre_round_shares + safe_conversion_shares + note_conversion_shares
    pps_without_top_up_usd = _fraction_to_float_6dp(
        Fraction(pre_money_cents, 100) / Fraction(pre_money_no_topup_int)
    )

    # Compute exact integer shares for each new priced-round investor
    new_investor_rows_temp: list[tuple[dict[str, Any], int]] = []
    new_investor_shares = 0
    for inv in new_investors:
        inv_usd = Fraction(inv["investment_cents"], 100)
        inv_shares = _round_half_up_fraction(inv_usd / pps_final_frac)
        new_investor_shares += inv_shares
        new_investor_rows_temp.append((inv, inv_shares))

    total_fully_diluted_shares = pre_money_shares_int + new_investor_shares

    # 4. Assemble Post-Round Holders Table
    round_class_token = "".join(ch if ch.isalnum() else "_" for ch in resolved_round.upper()).strip("_") or "PRICED"
    priced_share_class = f"{round_class_token}_PREFERRED"

    post_holders_raw: list[dict[str, Any]] = []
    pool_credited = False
    for h, pre_bps in zip(parsed_pre, pre_bps_list, strict=True):
        added = 0
        if h["is_unallocated_pool"] and (not pool_credited):
            added = option_pool_top_up_shares
            pool_credited = True
        post_holders_raw.append(
            {
                "holder_id": h["holder_id"],
                "name": h["name"],
                "share_class": h["share_class"],
                "category": h["category"],
                "is_founder": h["is_founder"],
                "is_unallocated_pool": h["is_unallocated_pool"],
                "is_preferred": h["is_preferred"],
                "pre_round_shares": h["shares"],
                "new_shares": added,
                "shares": h["shares"] + added,
                "pre_ownership_bps": pre_bps,
                "invested_cents": h["invested_cents"],
                "liquidation_preference_cents": h["liquidation_preference_cents"],
                "liquidation_preference_multiple": h["liquidation_preference_multiple"],
                "participating": h["participating"],
                "seniority": h["seniority"],
            }
        )

    # If caller had no pre-round unallocated pool row but requested a positive pool top-up, create one cleanly.
    if (not pool_credited) and option_pool_top_up_shares > 0:
        post_holders_raw.append(
            {
                "holder_id": "POOL-001",
                "name": "Unallocated Option Pool",
                "share_class": "OPTION_POOL_UNALLOCATED",
                "category": "OPTION_POOL",
                "is_founder": False,
                "is_unallocated_pool": True,
                "is_preferred": False,
                "pre_round_shares": 0,
                "new_shares": option_pool_top_up_shares,
                "shares": option_pool_top_up_shares,
                "pre_ownership_bps": 0,
                "invested_cents": 0,
                "liquidation_preference_cents": 0,
                "liquidation_preference_multiple": 0.0,
                "participating": False,
                "seniority": 0,
            }
        )

    # Add converted SAFEs & Convertible Notes as shadow preferred holders
    inst_holder_indices: list[int] = []
    for item in inst_results_temp:
        inst = item["inst"]
        sh = item["shares_issued"]
        bal_c = inst["converting_balance_cents"]
        mult_dec: Decimal = inst["liquidation_preference_multiple"]
        lp_c = _round_half_up_fraction(Fraction(bal_c) * Fraction(mult_dec))
        is_safe = inst["instrument_type"] == "SAFE"
        inst_holder_indices.append(len(post_holders_raw))
        post_holders_raw.append(
            {
                "holder_id": inst["instrument_id"],
                "name": inst["name"],
                "share_class": "SAFE_PREFERRED" if is_safe else "NOTE_PREFERRED",
                "category": "SAFE_INVESTOR" if is_safe else "NOTE_INVESTOR",
                "is_founder": False,
                "is_unallocated_pool": False,
                "is_preferred": True,
                "pre_round_shares": 0,
                "new_shares": sh,
                "shares": sh,
                "pre_ownership_bps": 0,
                "invested_cents": bal_c,
                "liquidation_preference_cents": lp_c,
                "liquidation_preference_multiple": float(mult_dec),
                "participating": inst["participating"],
                "seniority": inst["seniority"],
            }
        )

    # Add new priced-round investors
    for inv, inv_shares in new_investor_rows_temp:
        inv_c = inv["investment_cents"]
        mult_dec = inv["liquidation_preference_multiple"]
        lp_c = _round_half_up_fraction(Fraction(inv_c) * Fraction(mult_dec))
        post_holders_raw.append(
            {
                "holder_id": inv["holder_id"],
                "name": inv["name"],
                "share_class": priced_share_class,
                "category": "NEW_INVESTOR",
                "is_founder": False,
                "is_unallocated_pool": False,
                "is_preferred": True,
                "pre_round_shares": 0,
                "new_shares": inv_shares,
                "shares": inv_shares,
                "pre_ownership_bps": 0,
                "invested_cents": inv_c,
                "liquidation_preference_cents": lp_c,
                "liquidation_preference_multiple": float(mult_dec),
                "participating": inv["participating"],
                "seniority": inv["seniority"],
            }
        )

    # Exact Hamilton Largest-Remainder ownership basis points & post-money valuation apportionment
    post_shares_list = [int(h["shares"]) for h in post_holders_raw]
    post_bps_list = (
        _apportion_hamilton(_TEN_THOUSAND, post_shares_list)
        if total_fully_diluted_shares > 0
        else [0] * len(post_holders_raw)
    )
    post_value_cents_list = (
        _apportion_hamilton(post_money_cents, post_shares_list)
        if total_fully_diluted_shares > 0
        else [0] * len(post_holders_raw)
    )

    post_round_holders: list[dict[str, Any]] = []
    for h, bps, val_c in zip(post_holders_raw, post_bps_list, post_value_cents_list, strict=True):
        pre_bps = int(h["pre_ownership_bps"])
        dil_bps = bps - pre_bps
        post_round_holders.append(
            {
                "holder_id": h["holder_id"],
                "name": h["name"],
                "share_class": h["share_class"],
                "category": h["category"],
                "is_founder": h["is_founder"],
                "is_unallocated_pool": h["is_unallocated_pool"],
                "is_preferred": h["is_preferred"],
                "pre_round_shares": h["pre_round_shares"],
                "new_shares": h["new_shares"],
                "shares": h["shares"],
                "pre_ownership_bps": pre_bps,
                "pre_ownership_pct": _bps_to_pct(pre_bps),
                "ownership_bps": bps,
                "ownership_pct": _bps_to_pct(bps),
                "dilution_bps": dil_bps,
                "dilution_pct": _bps_to_pct(dil_bps),
                "invested_cents": h["invested_cents"],
                "invested_usd": _cents_to_usd(h["invested_cents"]),
                "liquidation_preference_cents": h["liquidation_preference_cents"],
                "liquidation_preference_usd": _cents_to_usd(h["liquidation_preference_cents"]),
                "liquidation_preference_multiple": h["liquidation_preference_multiple"],
                "participating": h["participating"],
                "seniority": h["seniority"],
                "post_money_value_cents": val_c,
                "post_money_value_usd": _cents_to_usd(val_c),
            }
        )

    # 5. Build Detailed Instrument Conversions Schedule
    instrument_conversions: list[dict[str, Any]] = []
    for item, h_idx in zip(inst_results_temp, inst_holder_indices, strict=True):
        inst = item["inst"]
        holder_row = post_round_holders[h_idx]
        cap_p = item["cap_price_frac"]
        disc_p = item["disc_price_frac"]
        eff_p = item["eff_price_frac"]
        sh = item["shares_issued"]
        bal_c = inst["converting_balance_cents"]

        implied_val_c = _round_half_up_fraction(Fraction(sh) * pps_final_frac * 100)
        paper_gain_c = implied_val_c - bal_c
        eff_disc_frac = (
            (Fraction(1) - (eff_p / pps_final_frac)) * 100
            if pps_final_frac > 0
            else Fraction(0)
        )
        eff_disc_pct = max(0.0, _fraction_to_float_2dp(eff_disc_frac))

        instrument_conversions.append(
            {
                "instrument_id": inst["instrument_id"],
                "instrument_type": inst["instrument_type"],
                "name": inst["name"],
                "post_money": inst["post_money"],
                "principal_cents": inst["principal_cents"],
                "principal_usd": _cents_to_usd(inst["principal_cents"]),
                "interest_rate_pct": _dec_to_float_2dp(inst["interest_rate_pct"]),
                "days_outstanding": inst["days_outstanding"],
                "accrued_interest_cents": inst["accrued_interest_cents"],
                "accrued_interest_usd": _cents_to_usd(inst["accrued_interest_cents"]),
                "converting_balance_cents": bal_c,
                "converting_balance_usd": _cents_to_usd(bal_c),
                "valuation_cap_cents": inst["valuation_cap_cents"],
                "valuation_cap_usd": (
                    _cents_to_usd(inst["valuation_cap_cents"])
                    if inst["valuation_cap_cents"] is not None
                    else None
                ),
                "discount_pct": _dec_to_float_2dp(inst["discount_pct"]),
                "cap_price_usd": _fraction_to_float_6dp(cap_p) if cap_p is not None else None,
                "discount_price_usd": _fraction_to_float_6dp(disc_p) if disc_p is not None else None,
                "priced_round_price_usd": pps_final_usd,
                "effective_price_usd": _fraction_to_float_6dp(eff_p),
                "conversion_trigger": item["trigger"],
                "shares_issued": sh,
                "post_round_ownership_bps": holder_row["ownership_bps"],
                "post_round_ownership_pct": holder_row["ownership_pct"],
                "implied_value_at_round_cents": implied_val_c,
                "implied_value_at_round_usd": _cents_to_usd(implied_val_c),
                "paper_gain_cents": paper_gain_c,
                "paper_gain_usd": _cents_to_usd(paper_gain_c),
                "effective_discount_pct": eff_disc_pct,
            }
        )

    # 6. Round Terms Summary Metrics
    founder_pre_bps = sum(h["ownership_bps"] for h in pre_round_holders if h["is_founder"])
    founder_post_bps = sum(h["ownership_bps"] for h in post_round_holders if h["is_founder"])
    founder_post_shares = sum(h["shares"] for h in post_round_holders if h["is_founder"])
    founder_dilution_bps = founder_pre_bps - founder_post_bps
    founder_rel_dilution_pct = (
        _fraction_to_float_2dp(Fraction(founder_dilution_bps * 100, founder_pre_bps))
        if founder_pre_bps > 0
        else 0.0
    )

    post_unallocated_pool_shares = sum(h["shares"] for h in post_round_holders if h["is_unallocated_pool"])
    actual_pool_bps = sum(h["ownership_bps"] for h in post_round_holders if h["is_unallocated_pool"])
    total_lp_cents = sum(h["liquidation_preference_cents"] for h in post_round_holders)
    total_converting_balance_cents = sum(c["converting_balance_cents"] for c in instrument_conversions)
    total_capital_raised_cents = sum(c["principal_cents"] for c in instrument_conversions) + new_money_cents

    round_terms: dict[str, Any] = {
        "pre_money_valuation_cents": pre_money_cents,
        "pre_money_valuation_usd": _cents_to_usd(pre_money_cents),
        "new_money_cents": new_money_cents,
        "new_money_usd": _cents_to_usd(new_money_cents),
        "post_money_valuation_cents": post_money_cents,
        "post_money_valuation_usd": _cents_to_usd(post_money_cents),
        "price_per_share_usd": pps_final_usd,
        "total_pre_round_shares": total_pre_round_shares,
        "existing_unallocated_pool_shares": existing_unallocated_pool_shares,
        "option_pool_top_up_shares": option_pool_top_up_shares,
        "post_round_unallocated_pool_shares": post_unallocated_pool_shares,
        "safe_conversion_shares": safe_conversion_shares,
        "note_conversion_shares": note_conversion_shares,
        "new_investor_shares": new_investor_shares,
        "total_fully_diluted_shares": total_fully_diluted_shares,
        "founder_pre_shares": founder_pre_shares,
        "founder_post_shares": founder_post_shares,
        "founder_pre_pct": _bps_to_pct(founder_pre_bps),
        "founder_post_pct": _bps_to_pct(founder_post_bps),
        "founder_dilution_pct": _bps_to_pct(founder_dilution_bps),
        "founder_relative_dilution_pct": founder_rel_dilution_pct,
        "target_option_pool_pct": _dec_to_float_2dp(target_pool_dec),
        "actual_unallocated_pool_pct": _bps_to_pct(actual_pool_bps),
        "liquidation_preference_multiple": _dec_to_float_2dp(liq_mult_dec),
        "participating_preferred": resolved_participating,
        "total_liquidation_preference_cents": total_lp_cents,
        "total_liquidation_preference_usd": _cents_to_usd(total_lp_cents),
        "total_converting_balance_cents": total_converting_balance_cents,
        "total_converting_balance_usd": _cents_to_usd(total_converting_balance_cents),
        "total_capital_raised_cents": total_capital_raised_cents,
        "total_capital_raised_usd": _cents_to_usd(total_capital_raised_cents),
    }

    # 7. Exit Waterfall Scenarios
    exit_waterfall: list[dict[str, Any]] = [
        _solve_exit_scenario(ex_c, post_round_holders) for ex_c in exit_valuations_cents
    ]

    # 8. Mathematical Conservation Proofs (asserted before return!)
    share_conservation_verified = (
        sum(h["shares"] for h in pre_round_holders) == total_pre_round_shares
        and sum(h["shares"] for h in post_round_holders) == total_fully_diluted_shares
        and total_fully_diluted_shares
        == (
            total_pre_round_shares
            + option_pool_top_up_shares
            + safe_conversion_shares
            + note_conversion_shares
            + new_investor_shares
        )
    )
    if not share_conservation_verified:
        raise AssertionError("Cap table share conservation invariant violated")

    expected_post_bps = _TEN_THOUSAND if total_fully_diluted_shares > 0 else 0
    expected_pre_bps = _TEN_THOUSAND if total_pre_round_shares > 0 else 0
    ownership_conservation_verified = (
        sum(h["ownership_bps"] for h in pre_round_holders) == expected_pre_bps
        and sum(h["ownership_bps"] for h in post_round_holders) == expected_post_bps
        and all(
            h["ownership_pct"] == round(h["ownership_bps"] / 100, 2) for h in pre_round_holders
        )
        and all(
            h["ownership_pct"] == round(h["ownership_bps"] / 100, 2) for h in post_round_holders
        )
    )
    if not ownership_conservation_verified:
        raise AssertionError("Cap table ownership basis-point conservation invariant violated")

    exit_conservation_verified = all(
        sc["conservation_verified"]
        and sum(p["payout_cents"] for p in sc["payouts"]) == sc["exit_valuation_cents"]
        and all(p["payout_cents"] >= 0 for p in sc["payouts"])
        for sc in exit_waterfall
    )
    if not exit_conservation_verified:
        raise AssertionError("Exit waterfall proceeds conservation invariant violated")

    # 9. Alerts, Executive Status & Summary
    alerts = _build_alerts(
        round_terms=round_terms,
        instrument_conversions=instrument_conversions,
        post_round_holders=post_round_holders,
        exit_waterfall=exit_waterfall,
        pps_without_top_up_usd=pps_without_top_up_usd,
    )
    status = _classify_status(round_terms)

    summary = (
        f"{resolved_shop} {resolved_round} ({status}): "
        f"{_fmt_usd(pre_money_cents)} pre + {_fmt_usd(new_money_cents)} new = "
        f"{_fmt_usd(post_money_cents)} post @ {_fmt_pps(pps_final_usd)}/sh | "
        f"FD Shares: {total_fully_diluted_shares:,} | "
        f"Founders: {round_terms['founder_pre_pct']:.2f}% -> {round_terms['founder_post_pct']:.2f}% "
        f"(-{round_terms['founder_dilution_pct']:.2f} pp) | "
        f"Pool: {round_terms['actual_unallocated_pool_pct']:.2f}% (+{option_pool_top_up_shares:,} top-up)"
    )

    conv_summary = (
        f"{len(instrument_conversions)} convertible instrument(s) convert into "
        f"{safe_conversion_shares + note_conversion_shares:,} shares "
        f"({_fmt_usd(total_converting_balance_cents)} converting balance)"
        if instrument_conversions
        else "No converting SAFEs or notes"
    )
    exit_summary = (
        f"Exit waterfall verified to 0c across {len(exit_waterfall)} scenario(s) "
        f"({exit_waterfall[0]['scenario_label']} to {exit_waterfall[-1]['scenario_label']})"
        if exit_waterfall
        else "No exit scenarios modeled"
    )
    summary_text = (
        f"{summary}. {conv_summary}; new investors receive {new_investor_shares:,} shares. "
        f"{exit_summary}; {len(alerts)} executive alert(s) raised."
    )

    # 10. Deterministic RFC-6962 SHA-256 Merkle Root (excludes volatile generated_at)
    merkle_claims: list[dict[str, Any]] = [
        {
            "claim_type": "round_summary",
            "schema_version": SCHEMA_VERSION,
            "shop_name": resolved_shop,
            "round_name": resolved_round,
            "status": status,
            "round_terms": round_terms,
        }
    ]
    for h in pre_round_holders:
        merkle_claims.append({"claim_type": "pre_round_holder", "data": h})
    for c in instrument_conversions:
        merkle_claims.append({"claim_type": "instrument_conversion", "data": c})
    for h in post_round_holders:
        merkle_claims.append({"claim_type": "post_round_holder", "data": h})
    for sc in exit_waterfall:
        merkle_claims.append({"claim_type": "exit_scenario", "data": sc})
    for a in alerts:
        merkle_claims.append({"claim_type": "alert", "data": a})

    leaf_hashes = [_hash_leaf(_canonical_json(claim)) for claim in merkle_claims]
    cap_table_merkle_root = _merkle_root(leaf_hashes)

    generated_at = datetime.now(timezone.utc).isoformat()

    result: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "shop_name": resolved_shop,
        "round_name": resolved_round,
        "generated_at": generated_at,
        "status": status,
        "summary": summary,
        "summary_text": summary_text,
        "round_terms": round_terms,
        "pre_round_holders": pre_round_holders,
        "instrument_conversions": instrument_conversions,
        "post_round_holders": post_round_holders,
        "exit_waterfall": exit_waterfall,
        "alerts": alerts,
        "share_conservation_verified": share_conservation_verified,
        "ownership_conservation_verified": ownership_conservation_verified,
        "exit_conservation_verified": exit_conservation_verified,
        "cap_table_merkle_root": cap_table_merkle_root,
        "deterministic": True,
        "offline": True,
        "free": True,
    }
    result["rendered_markdown"] = format_cap_table_markdown(result)
    return result


# ---------------------------------------------------------------------------
# CFO / Board-Ready GitHub-Flavored Markdown Renderer
# ---------------------------------------------------------------------------


def _cents_from_row(row: dict[str, Any], cents_key: str, usd_key: str) -> int:
    raw_c = row.get(cents_key)
    if isinstance(raw_c, int) and not isinstance(raw_c, bool):
        return raw_c
    raw_u = row.get(usd_key, 0.0)
    try:
        return _to_cents(_parse_strict_decimal(raw_u, usd_key))
    except ValueError:
        return 0


def _opt_float(row: dict[str, Any], key: str) -> float | None:
    val = row.get(key)
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float, Decimal)):
        fval = float(val)
        return fval if math.isfinite(fval) else None
    return None


def format_cap_table_markdown(result: dict[str, Any]) -> str:
    """Render an institutional CFO/board-ready GitHub-flavored Markdown report for a cap table simulation."""
    rep = _as_dict(result)
    shop = _md_escape(rep.get("shop_name") or _DEFAULT_SHOP)
    rnd = _md_escape(rep.get("round_name") or _DEFAULT_ROUND)
    schema = _md_escape(rep.get("schema_version") or SCHEMA_VERSION)
    status = _md_escape(rep.get("status") or "HEALTHY")
    summary = _clean_single_line(rep.get("summary") or "")
    merkle = _md_escape(rep.get("cap_table_merkle_root") or "")

    rt = _as_dict(rep.get("round_terms"))
    conversions = [c for c in (rep.get("instrument_conversions") or []) if isinstance(c, dict)]
    post_holders = [h for h in (rep.get("post_round_holders") or []) if isinstance(h, dict)]
    waterfall = [sc for sc in (rep.get("exit_waterfall") or []) if isinstance(sc, dict)]
    alerts = [a for a in (rep.get("alerts") or []) if isinstance(a, dict)]

    pre_m_c = _cents_from_row(rt, "pre_money_valuation_cents", "pre_money_valuation_usd")
    new_m_c = _cents_from_row(rt, "new_money_cents", "new_money_usd")
    post_m_c = _cents_from_row(rt, "post_money_valuation_cents", "post_money_valuation_usd")
    pps_val = _opt_float(rt, "price_per_share_usd")
    pre_sh = int(rt.get("total_pre_round_shares", 0) or 0)
    top_up_sh = int(rt.get("option_pool_top_up_shares", 0) or 0)
    safe_sh = int(rt.get("safe_conversion_shares", 0) or 0)
    note_sh = int(rt.get("note_conversion_shares", 0) or 0)
    new_inv_sh = int(rt.get("new_investor_shares", 0) or 0)
    total_fd_sh = int(rt.get("total_fully_diluted_shares", 0) or 0)
    f_pre_pct = _opt_float(rt, "founder_pre_pct")
    f_post_pct = _opt_float(rt, "founder_post_pct")
    f_dil_pct = _opt_float(rt, "founder_dilution_pct")
    t_pool_pct = _opt_float(rt, "target_option_pool_pct")
    a_pool_pct = _opt_float(rt, "actual_unallocated_pool_pct")
    liq_mult = _opt_float(rt, "liquidation_preference_multiple")
    part_flag = bool(rt.get("participating_preferred", False))
    total_lp_c = _cents_from_row(rt, "total_liquidation_preference_cents", "total_liquidation_preference_usd")

    share_badge = "VERIFIED" if bool(rep.get("share_conservation_verified")) else "UNVERIFIED"
    own_badge = "VERIFIED (`10,000` bps)" if bool(rep.get("ownership_conservation_verified")) else "UNVERIFIED"
    exit_badge = "VERIFIED (`0c` drift)" if bool(rep.get("exit_conservation_verified")) else "UNVERIFIED"

    lines: list[str] = [
        f"## Omni-One Cap Table, SAFE/Note Dilution & Exit Waterfall: {shop} — {rnd}",
        "",
        f"> **{summary or f'Cap table simulation report ({status})'}**",
        "",
        (
            f"- **Status**: `{status}` | **Schema**: `{schema}` | "
            f"**Shares**: {share_badge} | **Ownership**: {own_badge} | **Exit Waterfall**: {exit_badge}"
        ),
        (
            f"- **Valuation & Pricing**: Pre-Money **`{_fmt_usd(pre_m_c)}`** + New Money **`{_fmt_usd(new_m_c)}`** = "
            f"Post-Money **`{_fmt_usd(post_m_c)}`** | Round PPS **`{_fmt_pps(pps_val)}`**"
        ),
        (
            f"- **Founder Ownership & Pool**: Founders `{_fmt_pct(f_pre_pct)}` -> **`{_fmt_pct(f_post_pct)}`** "
            f"(Dilution `-{_fmt_pct(f_dil_pct)}`) | Unallocated Pool Target `{_fmt_pct(t_pool_pct)}` -> "
            f"Actual **`{_fmt_pct(a_pool_pct)}`** (`+{top_up_sh:,}` top-up shares)"
        ),
        (
            f"- **Preference Stack**: `{(liq_mult if liq_mult is not None else 1.0):.2f}x` "
            f"{'Participating (Double-Dip)' if part_flag else 'Non-Participating'} Preferred | "
            f"Total Preference Stack **`{_fmt_usd(total_lp_c)}`**"
        ),
    ]

    # Section 1: Round Share Bridge
    lines.extend(["", "### 1. Round Terms & Fully Diluted Share Bridge", ""])
    lines.extend(
        [
            "| Metric | Value |",
            "| --- | ---: |",
            f"| Pre-Money Valuation | {_fmt_usd(pre_m_c)} |",
            f"| New Money Invested | {_fmt_usd(new_m_c)} |",
            f"| Post-Money Valuation | **{_fmt_usd(post_m_c)}** |",
            f"| Priced Round Price Per Share | **{_fmt_pps(pps_val)}** |",
            f"| Pre-Round Existing Shares | {pre_sh:,} |",
            f"| Option Pool Pre-Closing Top-Up | +{top_up_sh:,} |",
            f"| SAFE Conversion Shares | +{safe_sh:,} |",
            f"| Convertible Note Conversion Shares | +{note_sh:,} |",
            f"| New Priced-Round Investor Shares | +{new_inv_sh:,} |",
            f"| **Total Post-Round Fully Diluted Shares** | **{total_fd_sh:,}** |",
        ]
    )

    # Section 2: Convertible Instrument Conversions
    lines.extend(["", f"### 2. Convertible Instrument Conversions (`{len(conversions)}` instrument(s))", ""])
    if not conversions:
        lines.append("_No SAFEs or convertible notes converted in this round._")
    else:
        lines.extend(
            [
                "| ID | Instrument | Type | Principal | Accrued Interest | Converting Balance | Valuation Cap | Discount | Effective PPS | Trigger | Shares Issued | Post % |",
                "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: |",
            ]
        )
        for conv in conversions:
            cid = _md_escape(conv.get("instrument_id") or "")
            cname = _md_escape(conv.get("name") or "")
            ctype = _md_escape(conv.get("instrument_type") or "")
            princ_c = _cents_from_row(conv, "principal_cents", "principal_usd")
            accr_c = _cents_from_row(conv, "accrued_interest_cents", "accrued_interest_usd")
            bal_c = _cents_from_row(conv, "converting_balance_cents", "converting_balance_usd")
            cap_str = (
                _fmt_usd(int(conv["valuation_cap_cents"]))
                if isinstance(conv.get("valuation_cap_cents"), int)
                else "Uncapped"
            )
            disc_str = _fmt_pct(_opt_float(conv, "discount_pct"))
            eff_str = _fmt_pps(_opt_float(conv, "effective_price_usd"))
            trig = _md_escape(conv.get("conversion_trigger") or "")
            sh_i = int(conv.get("shares_issued", 0) or 0)
            post_p = _fmt_pct(_opt_float(conv, "post_round_ownership_pct"))
            lines.append(
                f"| `{cid}` | {cname} | `{ctype}` | {_fmt_usd(princ_c)} | {_fmt_usd(accr_c)} | "
                f"**{_fmt_usd(bal_c)}** | {cap_str} | {disc_str} | {eff_str} | `{trig}` | "
                f"**{sh_i:,}** | {post_p} |"
            )

    # Section 3: Post-Round Fully Diluted Cap Table
    lines.extend(["", f"### 3. Post-Round Fully Diluted Cap Table (`{len(post_holders)}` holder(s))", ""])
    lines.extend(
        [
            "| Holder | Class | Pre Shares | New Shares | Post Shares | Pre % | Post % | Dilution | Invested | Liq Pref | Post-Money Value |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    tot_pre_sh = 0
    tot_new_sh = 0
    tot_post_sh = 0
    tot_bps = 0
    tot_inv_c = 0
    tot_lp_row_c = 0
    tot_val_c = 0
    for h in post_holders:
        hname = _md_escape(h.get("name") or "")
        hcls = _md_escape(h.get("share_class") or "")
        p_sh = int(h.get("pre_round_shares", 0) or 0)
        n_sh = int(h.get("new_shares", 0) or 0)
        s_sh = int(h.get("shares", 0) or 0)
        p_pct = _opt_float(h, "pre_ownership_pct")
        o_bps = int(h.get("ownership_bps", 0) or 0)
        o_pct = _opt_float(h, "ownership_pct")
        d_pct = _opt_float(h, "dilution_pct")
        inv_c = _cents_from_row(h, "invested_cents", "invested_usd")
        lp_c = _cents_from_row(h, "liquidation_preference_cents", "liquidation_preference_usd")
        val_c = _cents_from_row(h, "post_money_value_cents", "post_money_value_usd")

        tot_pre_sh += p_sh
        tot_new_sh += n_sh
        tot_post_sh += s_sh
        tot_bps += o_bps
        tot_inv_c += inv_c
        tot_lp_row_c += lp_c
        tot_val_c += val_c

        lines.append(
            f"| {hname} | `{hcls}` | {p_sh:,} | {n_sh:,} | **{s_sh:,}** | "
            f"{_fmt_pct(p_pct)} | **{_fmt_pct(o_pct)}** | {_fmt_pct(d_pct, signed=True)} | "
            f"{_fmt_usd(inv_c)} | {_fmt_usd(lp_c)} | {_fmt_usd(val_c)} |"
        )
    lines.append(
        f"| **TOTAL** | **Exact Conservation (`{tot_bps}` bps)** | **{tot_pre_sh:,}** | **{tot_new_sh:,}** | "
        f"**{tot_post_sh:,}** | **100.00%** | **{_bps_to_pct(tot_bps):.2f}%** | **0.00%** | "
        f"**{_fmt_usd(tot_inv_c)}** | **{_fmt_usd(tot_lp_row_c)}** | **{_fmt_usd(tot_val_c)}** |"
    )

    # Section 4: Exit Waterfall Scenarios
    lines.extend(["", f"### 4. Exit Waterfall Analysis (`{len(waterfall)}` scenario(s))", ""])
    if not waterfall:
        lines.append("_No exit scenarios modeled._")
    else:
        lines.extend(
            [
                "| Exit Scenario | Exit Valuation | Preferred Payout | Common Payout | Founder Payout | Founder % | Pref Taking Pref | Pref Converting | Pref Participating | Conservation |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        for sc in waterfall:
            lbl = _md_escape(sc.get("scenario_label") or "")
            ex_c = _cents_from_row(sc, "exit_valuation_cents", "exit_valuation_usd")
            pr_c = _cents_from_row(sc, "preferred_payout_cents", "preferred_payout_usd")
            cm_c = _cents_from_row(sc, "common_payout_cents", "common_payout_usd")
            fn_c = _cents_from_row(sc, "founder_payout_cents", "founder_payout_usd")
            fn_pct = _opt_float(sc, "founder_payout_pct")
            tk = int(sc.get("preferred_taking_preference_count", 0) or 0)
            cv = int(sc.get("preferred_converting_count", 0) or 0)
            pt = int(sc.get("preferred_participating_count", 0) or 0)
            ok = "VERIFIED (`0c`)" if bool(sc.get("conservation_verified")) else "FAILED"
            lines.append(
                f"| **{lbl}** | {_fmt_usd(ex_c)} | {_fmt_usd(pr_c)} | {_fmt_usd(cm_c)} | "
                f"**{_fmt_usd(fn_c)}** | {_fmt_pct(fn_pct)} | {tk} | {cv} | {pt} | {ok} |"
            )

        # Detailed holder payout breakdown per exit scenario
        for sc in waterfall:
            lbl = _md_escape(sc.get("scenario_label") or "")
            ex_c = _cents_from_row(sc, "exit_valuation_cents", "exit_valuation_usd")
            payouts = [p for p in (sc.get("payouts") or []) if isinstance(p, dict)]
            lines.extend(["", f"#### Exit Payout Breakdown — {lbl} (`{_fmt_usd(ex_c)}`)", ""])
            lines.extend(
                [
                    "| Holder | Class | Election | Preference Payout | Residual Payout | Total Payout | Share of Exit | MOIC |",
                    "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |",
                ]
            )
            sc_tot_c = 0
            for p in payouts:
                pname = _md_escape(p.get("name") or "")
                pcls = _md_escape(p.get("share_class") or "")
                elec = _md_escape(p.get("election") or "")
                pp_c = _cents_from_row(p, "preference_payout_cents", "preference_payout_usd")
                rp_c = _cents_from_row(p, "residual_payout_cents", "residual_payout_usd")
                tp_c = _cents_from_row(p, "payout_cents", "payout_usd")
                p_pct = _opt_float(p, "payout_pct")
                moic_val = _opt_float(p, "moic")
                sc_tot_c += tp_c
                lines.append(
                    f"| {pname} | `{pcls}` | `{elec}` | {_fmt_usd(pp_c)} | {_fmt_usd(rp_c)} | "
                    f"**{_fmt_usd(tp_c)}** | {_fmt_pct(p_pct)} | {_fmt_moic(moic_val)} |"
                )
            lines.append(
                f"| **TOTAL** | **Exact `0c` Tie-Out** | | | | **{_fmt_usd(sc_tot_c)}** | "
                f"**{'100.00%' if ex_c > 0 else '0.00%'}** | |"
            )

    # Section 5: Executive Alerts
    lines.extend(["", f"### 5. Executive Alerts & Governance Signals (`{len(alerts)}`)", ""])
    if not alerts:
        lines.append("_No governance or dilution alerts raised._")
    else:
        lines.extend(
            [
                "| Severity | Code | Title | Detail |",
                "| --- | --- | --- | --- |",
            ]
        )
        for alert in alerts:
            sev = _md_escape(alert.get("severity") or "INFO")
            code = _md_escape(alert.get("code") or "")
            title = _md_escape(alert.get("title") or "")
            msg = _md_escape(alert.get("message") or "")
            lines.append(f"| `{sev}` | `{code}` | **{title}** | {msg} |")

    # Section 6: Cryptographic Integrity Anchor
    lines.extend(
        [
            "",
            "### 6. Cryptographic Integrity Anchor (RFC-6962 SHA-256)",
            "",
            f"- **Cap Table Merkle Root**: `{merkle}`",
            f"- **Conservation Proofs**: Shares {share_badge} | Ownership {own_badge} | Exit Waterfall {exit_badge}",
        ]
    )

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "SCHEMA_VERSION",
    "CAP_TABLE_STATUSES",
    "CONVERSION_TRIGGERS",
    "ALERT_SEVERITIES",
    "demo_cap_table_payload",
    "simulate_cap_table",
    "format_cap_table_markdown",
]
