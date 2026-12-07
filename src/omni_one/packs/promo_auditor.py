"""
Promo, Coupon & Discount-Stacking Margin-Erosion Auditor (`promo-1.0`).
=======================================================================
Pure deterministic, stdlib-only, offline, $0, exact-`Decimal` integer-cent
margin-erosion auditor protecting DTC brands from Black Friday / influencer
code leaks, browser-extension coupon scraping (e.g., Honey), and unguarded
multi-code stacking that quietly turn orders negative-margin.

Computes exact `decimal.Decimal` integer-cent (`ROUND_HALF_UP`) unit economics
and exact rational (`fractions.Fraction`) Hamilton Largest-Remainder multi-code
apportionment:
  1. Per-order economics:
       net_revenue_cents      = gross_price_cents - discount_cents
       net_profit_cents       = net_revenue_cents - cogs_cents - shipping_cents - fee_cents
       effective_discount_pct = discount_cents / gross_price_cents * 100 (0 when gross == 0)
       cap_discount_cents     = round(gross_price_cents * max_discount_cap_pct / 100)
       excess_discount_cents  = max(0, discount_cents - cap_discount_cents)
  2. Exact Hamilton Largest-Remainder apportionment across stacked codes
     (`len(codes) > 1`) for `gross_price_cents`, `discount_cents`,
     `net_revenue_cents`, `net_profit_cents` (signed-exact),
     `excess_discount_cents`, `negative_margin_bleed_cents`, and
     `recoverable_savings_cents` so every sum reconciles to `0c` residual.
  3. Exact mathematical conservation asserted before return:
       - `sum(c["discount_cents"] for c in by_code) == total_promo_discount_cents == total_discount_cents`
         (`discount_conservation_verified: True`, `0c` drift)
       - `sum(o["net_profit_cents"] for o in audited_orders) == total_net_profit_cents`
         (`profit_conservation_verified: True`, `0c` drift)
  4. Per-code primary verdicts & secondary flags:
       - `NEGATIVE_MARGIN_BLEED` if `net_profit_cents < 0`
       - `LEAKED_CODE_SPIKE`     if `is_restricted` and `order_count >= leak_usage_threshold`
       - `STACKING_ABUSE`        if `stacked_order_count > 0` and `excess_discount_cents > 0`
       - `BELOW_MARGIN_FLOOR`    if `net_margin_pct < min_margin_floor_pct`
       - `HEALTHY_GROWTH`        otherwise
  5. Prioritized `action_queue` (`REVOKE_LEAKED_CODE`, `KILL_NEGATIVE_PROMO`,
     `DISABLE_STACKING`, `CAP_DISCOUNT`) sorted by descending
     `projected_30d_savings_cents` with verbatim `[orders:...]` citations.
  6. Crisp monospace terminal and GitHub-flavored Markdown renderers.

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`) + exact
  `fractions.Fraction` Hamilton Largest-Remainder apportionment (`0c` drift).
- Pure sidecar: NEVER mutates caller `orders` lists, wrapper dicts, row dicts,
  nested `promo_codes` lists, or rendered `report` dicts.
- Strict input validation: rejects `NaN`, `Inf`, `bool`, negative numbers,
  `discount > gross_price`, out-of-range caps/floors, and malformed types.
- Zero third-party dependencies (Python stdlib only), zero LLM arithmetic,
  offline, $0, Python 3.10-3.12 compatible.
"""
from __future__ import annotations

import math
import random
import re
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal, InvalidOperation
from fractions import Fraction
from typing import Any

PROMO_SCHEMA_VERSION = "promo-1.0"

PROMO_VERDICTS: tuple[str, ...] = (
    "NEGATIVE_MARGIN_BLEED",
    "LEAKED_CODE_SPIKE",
    "STACKING_ABUSE",
    "BELOW_MARGIN_FLOOR",
    "HEALTHY_GROWTH",
)

PROMO_ACTION_TYPES: tuple[str, ...] = (
    "REVOKE_LEAKED_CODE",
    "KILL_NEGATIVE_PROMO",
    "DISABLE_STACKING",
    "CAP_DISCOUNT",
)

PROMO_AUDIT_STATUSES: tuple[str, ...] = (
    "NO_DATA",
    "MARGIN_BLEED_ALERT",
    "STACKING_WARNING",
    "HEALTHY",
)

_UNATTRIBUTED_AUTO_CODE = "AUTO_DISCOUNT"

_ZERO = Decimal(0)
_ONE = Decimal(1)
_CENT = Decimal("0.01")
_TENTH = Decimal("0.1")
_HUNDRED = Decimal(100)
_DAYS_30 = Decimal(30)

_CODE_SPLIT_RE = re.compile(r"[,;]+")

_VERDICT_PRIORITY: dict[str, int] = {
    "NEGATIVE_MARGIN_BLEED": 0,
    "LEAKED_CODE_SPIKE": 1,
    "STACKING_ABUSE": 2,
    "BELOW_MARGIN_FLOOR": 3,
    "HEALTHY_GROWTH": 4,
}

_ACTION_PRIORITY: dict[str, int] = {
    "REVOKE_LEAKED_CODE": 0,
    "KILL_NEGATIVE_PROMO": 1,
    "DISABLE_STACKING": 2,
    "CAP_DISCOUNT": 3,
}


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
        # Converting via str(float) avoids IEEE-754 binary noise (e.g. 2.675 -> 2.674999...).
        dec = Decimal(str(value))
    elif isinstance(value, str):
        raw = value.strip().replace(",", "")
        if not raw:
            raise ValueError(f"{name} must be a finite number, got {value!r}")
        try:
            dec = Decimal(raw)
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"{name} must be a finite number, got {value!r}") from exc
    else:
        raise ValueError(f"{name} must be a finite number, got {value!r}")

    if dec.is_nan() or dec.is_infinite():
        raise ValueError(f"{name} must be finite, got {value!r}")
    return dec


def _parse_positive_int(value: Any, name: str) -> int:
    """Strictly parse an integer >= 1, rejecting bools and floats."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be an integer >= 1, got {value!r}")
    return value


def _to_decimal_safe(value: Any, default: Decimal = _ZERO) -> Decimal:
    """Lenient finite `Decimal` parser used exclusively by renderers."""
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


def _ceil_int(value: Decimal) -> int:
    return int(value.quantize(_ONE, rounding=ROUND_CEILING))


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


def _fmt_pct(value: Decimal | float | int, *, signed: bool = False, decimals: int = 1) -> str:
    quant = _CENT if decimals == 2 else (_ONE if decimals == 0 else _TENTH)
    dec = _to_decimal_safe(value).quantize(quant, rounding=ROUND_HALF_UP)
    if dec == _ZERO:
        dec = (
            Decimal("0.00")
            if decimals == 2
            else (Decimal("0") if decimals == 0 else Decimal("0.0"))
        )
    fmt = f"{{:.{decimals}f}}%"
    if signed:
        prefix = "+" if dec >= _ZERO else "-"
        return f"{prefix}{fmt.format(abs(dec))}"
    return fmt.format(dec)


# ---------------------------------------------------------------------------
# Exact Rational Hamilton Largest-Remainder Apportionment (Signed-Exact)
# ---------------------------------------------------------------------------


def _apportion_non_negative_cents(total_cents: int, count: int) -> list[int]:
    """Apportion non-negative `total_cents` evenly across `count` buckets via exact Hamilton method.

    Uses exact `fractions.Fraction` quotas `q_i = total_cents / count` so
    `sum(allocated) == total_cents` holds identically with zero precision drift.
    Equal-remainder ties break deterministically by lowest index.
    """
    if isinstance(total_cents, bool) or not isinstance(total_cents, int) or total_cents < 0:
        raise ValueError(f"total_cents must be a non-negative int, got {total_cents!r}")
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        raise ValueError(f"count must be a non-negative int, got {count!r}")
    if count == 0:
        if total_cents == 0:
            return []
        raise ValueError("Cannot apportion positive total_cents across zero buckets")
    if total_cents == 0:
        return [0] * count

    total_frac = Fraction(total_cents)
    denom = Fraction(count)
    floors: list[int] = []
    remainders: list[tuple[Fraction, int]] = []

    for idx in range(count):
        quota = total_frac / denom
        floor_i = quota.numerator // quota.denominator
        rem_i = quota - floor_i
        floors.append(floor_i)
        remainders.append((rem_i, idx))

    leftover = total_cents - sum(floors)
    remainders.sort(key=lambda pair: (-pair[0], pair[1]))

    allocated = list(floors)
    for k in range(leftover):
        _, target_idx = remainders[k]
        allocated[target_idx] += 1

    if sum(allocated) != total_cents:
        raise AssertionError(
            f"Hamilton apportionment invariant violated: {sum(allocated)} != {total_cents}"
        )
    return allocated


def _apportion_signed_cents(total_cents: int, count: int) -> list[int]:
    """Sign-symmetric exact Hamilton Largest-Remainder apportionment for any integer `total_cents`."""
    if isinstance(total_cents, bool) or not isinstance(total_cents, int):
        raise ValueError(f"total_cents must be an int, got {total_cents!r}")
    if total_cents >= 0:
        return _apportion_non_negative_cents(total_cents, count)
    magnitude = _apportion_non_negative_cents(-total_cents, count)
    result = [-v for v in magnitude]
    if sum(result) != total_cents:
        raise AssertionError(
            f"Signed Hamilton apportionment invariant violated: {sum(result)} != {total_cents}"
        )
    return result


# ---------------------------------------------------------------------------
# Input Extraction & Order Normalization Helpers
# ---------------------------------------------------------------------------


def _extract_orders_container(
    orders: list[dict[str, Any]] | tuple[dict[str, Any], ...] | dict[str, Any],
) -> tuple[str, list[Any], set[str]]:
    """Extract `(inferred_shop, raw_orders_list, wrapper_restricted_codes)` without mutating input."""
    if isinstance(orders, dict):
        inferred_shop = _clean_single_line(orders.get("shop") or "")
        raw_orders_obj = orders.get("orders")
        if raw_orders_obj is None:
            raw_orders_list: list[Any] = []
        elif isinstance(raw_orders_obj, (list, tuple)):
            raw_orders_list = list(raw_orders_obj)
        else:
            raise ValueError(
                f"orders['orders'] must be a list of dicts, got {type(raw_orders_obj).__name__}"
            )

        wrapper_restricted: set[str] = set()
        raw_restricted = orders.get("restricted_codes")
        if raw_restricted is not None:
            if not isinstance(raw_restricted, (list, tuple, set, frozenset)):
                raise ValueError(
                    "orders['restricted_codes'] must be a list or set of strings, "
                    f"got {type(raw_restricted).__name__}"
                )
            for item in raw_restricted:
                if not isinstance(item, str):
                    raise ValueError(
                        f"orders['restricted_codes'] entries must be strings, got {item!r}"
                    )
                cleaned = _clean_single_line(item).upper()
                if cleaned:
                    wrapper_restricted.add(cleaned)
        return inferred_shop, raw_orders_list, wrapper_restricted

    if isinstance(orders, (list, tuple)):
        raw_orders_list = list(orders)
        inferred_shop = (
            _clean_single_line(raw_orders_list[0].get("shop") or "")
            if raw_orders_list and isinstance(raw_orders_list[0], dict)
            else ""
        )
        return inferred_shop, raw_orders_list, set()

    raise ValueError(
        "orders must be a list of order dicts or a wrapper dict with 'orders', "
        f"got {type(orders).__name__}"
    )


def _parse_promo_codes(raw_codes: Any, idx: int) -> list[str]:
    """Normalize `promo_codes` (list/tuple of strings, single string, or None) into unique uppercase codes."""
    if raw_codes is None:
        return []

    tokens: list[str] = []
    if isinstance(raw_codes, str):
        stripped = _clean_single_line(raw_codes)
        if not stripped:
            return []
        for part in _CODE_SPLIT_RE.split(stripped):
            cleaned = _clean_single_line(part).upper()
            if cleaned:
                tokens.append(cleaned)
    elif isinstance(raw_codes, (list, tuple)):
        for c_idx, elem in enumerate(raw_codes):
            if not isinstance(elem, str):
                raise ValueError(
                    f"orders[{idx}].promo_codes[{c_idx}] must be a string, got {elem!r}"
                )
            cleaned = _clean_single_line(elem).upper()
            if cleaned:
                tokens.append(cleaned)
    else:
        raise ValueError(
            f"orders[{idx}].promo_codes must be a list of strings or a string, "
            f"got {type(raw_codes).__name__}"
        )

    # Deduplicate case-insensitively while preserving caller order.
    deduped: list[str] = []
    seen: set[str] = set()
    for code in tokens:
        if code not in seen:
            seen.add(code)
            deduped.append(code)
    return deduped


def _compute_net_margin_exact(net_profit_cents: int, net_revenue_cents: int) -> Decimal:
    """Compute exact `net_profit / net_revenue * 100` without ZeroDivisionError."""
    if net_revenue_cents > 0:
        return (Decimal(net_profit_cents) * _HUNDRED) / Decimal(net_revenue_cents)
    if net_profit_cents < 0:
        return Decimal("-100.0")
    return _ZERO


def _compute_floor_gap_cents(
    *,
    discount_cents: int,
    net_revenue_cents: int,
    costs_cents: int,
    min_margin_floor_dec: Decimal,
) -> int:
    """Compute the exact discount reduction (cents) needed to reach `min_margin_floor_pct`."""
    if discount_cents <= 0 or min_margin_floor_dec <= _ZERO:
        return 0
    if min_margin_floor_dec >= _HUNDRED:
        return discount_cents
    one_minus_floor = _ONE - (min_margin_floor_dec / _HUNDRED)
    required_net_rev_cents = _ceil_int(Decimal(costs_cents) / one_minus_floor)
    needed_cents = max(0, required_net_rev_cents - net_revenue_cents)
    return min(discount_cents, needed_cents)


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for item in items:
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out


# ---------------------------------------------------------------------------
# Public API: audit_promo_margins
# ---------------------------------------------------------------------------


def audit_promo_margins(
    orders: list[dict[str, Any]] | dict[str, Any],
    *,
    max_discount_cap_pct: float = 25.0,
    min_margin_floor_pct: float = 15.0,
    leak_usage_threshold: int = 5,
    period_days: int = 7,
    shop: str = "our shop",
) -> dict[str, Any]:
    """Audit promo codes, coupon leaks, and discount-stacking margin erosion with 0c drift.

    Pure deterministic sidecar: NEVER mutates `orders` or any nested dicts/lists.
    """
    # 1. Strict scalar parameter validation
    max_cap_dec = _parse_strict_decimal(max_discount_cap_pct, "max_discount_cap_pct")
    if not (_ZERO <= max_cap_dec <= _HUNDRED):
        raise ValueError(
            "max_discount_cap_pct must satisfy 0 <= max_discount_cap_pct <= 100, "
            f"got {max_discount_cap_pct!r}"
        )

    min_floor_dec = _parse_strict_decimal(min_margin_floor_pct, "min_margin_floor_pct")
    if not (_ZERO <= min_floor_dec <= _HUNDRED):
        raise ValueError(
            "min_margin_floor_pct must satisfy 0 <= min_margin_floor_pct <= 100, "
            f"got {min_margin_floor_pct!r}"
        )

    leak_threshold = _parse_positive_int(leak_usage_threshold, "leak_usage_threshold")
    resolved_period_days = _parse_positive_int(period_days, "period_days")

    inferred_shop, raw_orders, wrapper_restricted = _extract_orders_container(orders)

    clean_shop_arg = _clean_single_line(shop)
    if clean_shop_arg and clean_shop_arg != "our shop":
        resolved_shop = clean_shop_arg
    elif inferred_shop:
        resolved_shop = inferred_shop
    else:
        resolved_shop = clean_shop_arg or "our shop"

    parameters: dict[str, Any] = {
        "max_discount_cap_pct": _dec_to_float(max_cap_dec, _CENT),
        "min_margin_floor_pct": _dec_to_float(min_floor_dec, _CENT),
        "leak_usage_threshold": leak_threshold,
        "period_days": resolved_period_days,
    }

    # 2. Graceful NO_DATA handling when no orders exist
    if len(raw_orders) == 0:
        empty_by_verdict: dict[str, dict[str, Any]] = {
            v: {
                "code_count": 0,
                "order_count": 0,
                "discount_cents": 0,
                "discount_usd": 0.0,
                "net_revenue_cents": 0,
                "net_revenue_usd": 0.0,
                "net_profit_cents": 0,
                "net_profit_usd": 0.0,
                "excess_discount_cents": 0,
                "excess_discount_usd": 0.0,
            }
            for v in PROMO_VERDICTS
        }
        empty_summary = (
            f"No orders provided for {resolved_shop} ({resolved_period_days}d) — "
            f"promo policy cap <= {parameters['max_discount_cap_pct']:.1f}%, "
            f"margin floor >= {parameters['min_margin_floor_pct']:.1f}%, "
            f"leak threshold >= {leak_threshold} orders."
        )
        return {
            "schema_version": PROMO_SCHEMA_VERSION,
            "shop": resolved_shop,
            "status": "NO_DATA",
            "period_days": resolved_period_days,
            "max_discount_cap_pct": parameters["max_discount_cap_pct"],
            "min_margin_floor_pct": parameters["min_margin_floor_pct"],
            "leak_usage_threshold": leak_threshold,
            "parameters": parameters,
            "total_orders": 0,
            "promo_order_count": 0,
            "full_price_order_count": 0,
            "stacked_order_count": 0,
            "negative_margin_order_count": 0,
            "cap_breach_order_count": 0,
            "promo_penetration_pct": 0.0,
            "total_gross_price_cents": 0,
            "total_gross_price_usd": 0.0,
            "total_discount_cents": 0,
            "total_discount_usd": 0.0,
            "total_promo_discount_cents": 0,
            "total_promo_discount_usd": 0.0,
            "total_net_revenue_cents": 0,
            "total_net_revenue_usd": 0.0,
            "total_cogs_cents": 0,
            "total_cogs_usd": 0.0,
            "total_shipping_cents": 0,
            "total_shipping_usd": 0.0,
            "total_fee_cents": 0,
            "total_fee_usd": 0.0,
            "total_net_profit_cents": 0,
            "total_net_profit_usd": 0.0,
            "effective_promo_discount_pct": 0.0,
            "blended_discount_pct": 0.0,
            "blended_net_margin_pct": 0.0,
            "full_price_net_margin_pct": 0.0,
            "promo_net_margin_pct": 0.0,
            "negative_margin_bleed_cents": 0,
            "negative_margin_bleed_usd": 0.0,
            "excess_discount_above_cap_cents": 0,
            "excess_discount_above_cap_usd": 0.0,
            "recoverable_period_savings_cents": 0,
            "recoverable_period_savings_usd": 0.0,
            "projected_30d_margin_saved_cents": 0,
            "projected_30d_margin_saved_usd": 0.0,
            "discount_conservation_verified": True,
            "discount_conservation_residual_cents": 0,
            "profit_conservation_verified": True,
            "profit_conservation_residual_cents": 0,
            "by_code": [],
            "stacked_combinations": [],
            "by_verdict": empty_by_verdict,
            "audited_orders": [],
            "action_queue": [],
            "summary": empty_summary,
            "deterministic": True,
            "offline": True,
            "free": True,
        }

    # 3. Parse, validate & audit every order using exact integer-cent math
    audited_orders: list[dict[str, Any]] = []
    code_accum: dict[str, dict[str, Any]] = {}
    combo_accum: dict[tuple[str, ...], dict[str, Any]] = {}

    total_gross_price_cents = 0
    total_discount_cents = 0
    total_net_revenue_cents = 0
    total_cogs_cents = 0
    total_shipping_cents = 0
    total_fee_cents = 0
    total_net_profit_cents = 0

    promo_order_count = 0
    full_price_order_count = 0
    stacked_order_count = 0
    negative_margin_order_count = 0
    cap_breach_order_count = 0

    promo_gross_price_cents = 0
    total_promo_discount_cents = 0
    promo_net_revenue_cents = 0
    promo_net_profit_cents = 0
    full_price_net_revenue_cents = 0
    full_price_net_profit_cents = 0

    negative_margin_bleed_cents = 0
    excess_discount_above_cap_cents = 0
    recoverable_period_savings_cents = 0

    for idx, raw_order in enumerate(raw_orders):
        if not isinstance(raw_order, dict):
            raise ValueError(f"orders[{idx}] must be a dict, got {type(raw_order).__name__}")

        raw_oid = _clean_single_line(raw_order.get("order_id") or "")
        order_id = raw_oid or f"ORD-{idx + 1:04d}"

        gross_dec = _parse_strict_decimal(
            raw_order.get("gross_price_usd"), f"orders[{idx}].gross_price_usd"
        )
        if gross_dec < _ZERO:
            raise ValueError(
                f"orders[{idx}].gross_price_usd must be >= 0, got {raw_order.get('gross_price_usd')!r}"
            )

        discount_raw = raw_order.get("discount_usd", 0.0)
        discount_dec = _parse_strict_decimal(discount_raw, f"orders[{idx}].discount_usd")
        if discount_dec < _ZERO:
            raise ValueError(f"orders[{idx}].discount_usd must be >= 0, got {discount_raw!r}")

        cogs_raw = raw_order.get("cogs_usd", 0.0)
        cogs_dec = _parse_strict_decimal(cogs_raw, f"orders[{idx}].cogs_usd")
        if cogs_dec < _ZERO:
            raise ValueError(f"orders[{idx}].cogs_usd must be >= 0, got {cogs_raw!r}")

        shipping_raw = raw_order.get("shipping_usd", 0.0)
        shipping_dec = _parse_strict_decimal(shipping_raw, f"orders[{idx}].shipping_usd")
        if shipping_dec < _ZERO:
            raise ValueError(f"orders[{idx}].shipping_usd must be >= 0, got {shipping_raw!r}")

        fee_raw = raw_order.get("fee_usd", 0.0)
        fee_dec = _parse_strict_decimal(fee_raw, f"orders[{idx}].fee_usd")
        if fee_dec < _ZERO:
            raise ValueError(f"orders[{idx}].fee_usd must be >= 0, got {fee_raw!r}")

        gross_price_cents = _to_cents(gross_dec)
        discount_cents = _to_cents(discount_dec)
        if discount_dec > gross_dec or discount_cents > gross_price_cents:
            raise ValueError(
                f"orders[{idx}].discount_usd ({discount_dec}) cannot exceed "
                f"gross_price_usd ({gross_dec})"
            )

        cogs_cents = _to_cents(cogs_dec)
        shipping_cents = _to_cents(shipping_dec)
        fee_cents = _to_cents(fee_dec)

        codes = _parse_promo_codes(raw_order.get("promo_codes"), idx)

        raw_restricted = raw_order.get("is_restricted")
        if raw_restricted is None:
            order_is_restricted = False
        elif isinstance(raw_restricted, bool):
            order_is_restricted = raw_restricted
        else:
            raise ValueError(
                f"orders[{idx}].is_restricted must be a bool, got {raw_restricted!r}"
            )
        if not order_is_restricted and any(c in wrapper_restricted for c in codes):
            order_is_restricted = True

        raw_cite = _clean_single_line(raw_order.get("citation") or "")
        citation = raw_cite if raw_cite else f"[orders:{idx + 1}]"

        # Exact integer-cent order economics
        net_revenue_cents = gross_price_cents - discount_cents
        costs_cents = cogs_cents + shipping_cents + fee_cents
        net_profit_cents = net_revenue_cents - costs_cents

        if gross_price_cents > 0:
            eff_discount_exact = (
                Decimal(discount_cents) / Decimal(gross_price_cents)
            ) * _HUNDRED
        else:
            eff_discount_exact = _ZERO

        net_margin_exact = _compute_net_margin_exact(net_profit_cents, net_revenue_cents)

        cap_discount_cents = _round_int(
            (Decimal(gross_price_cents) * max_cap_dec) / _HUNDRED
        )
        excess_discount_cents = max(0, discount_cents - cap_discount_cents)
        exceeds_discount_cap = excess_discount_cents > 0

        is_negative_margin = net_profit_cents < 0
        order_bleed_cents = -net_profit_cents if is_negative_margin else 0

        # Effective promo attribution: explicit promo codes, or synthetic bucket when an
        # uncoded automatic cart discount (> 0c) was applied so 0c discount conservation holds.
        if codes:
            attribution_codes = sorted(codes)
            is_promo_order = True
        elif discount_cents > 0:
            attribution_codes = [_UNATTRIBUTED_AUTO_CODE]
            is_promo_order = True
        else:
            attribution_codes = []
            is_promo_order = False

        is_stacked = len(codes) > 1
        order_recoverable_cents = (
            max(order_bleed_cents, excess_discount_cents) if is_promo_order else 0
        )
        order_floor_gap_cents = (
            _compute_floor_gap_cents(
                discount_cents=discount_cents,
                net_revenue_cents=net_revenue_cents,
                costs_cents=costs_cents,
                min_margin_floor_dec=min_floor_dec,
            )
            if is_promo_order and net_profit_cents >= 0 and net_margin_exact < min_floor_dec
            else 0
        )

        # Accumulate portfolio totals
        total_gross_price_cents += gross_price_cents
        total_discount_cents += discount_cents
        total_net_revenue_cents += net_revenue_cents
        total_cogs_cents += cogs_cents
        total_shipping_cents += shipping_cents
        total_fee_cents += fee_cents
        total_net_profit_cents += net_profit_cents

        if is_negative_margin:
            negative_margin_order_count += 1
            negative_margin_bleed_cents += order_bleed_cents
        if exceeds_discount_cap:
            cap_breach_order_count += 1
            excess_discount_above_cap_cents += excess_discount_cents

        if is_promo_order:
            promo_order_count += 1
            promo_gross_price_cents += gross_price_cents
            total_promo_discount_cents += discount_cents
            promo_net_revenue_cents += net_revenue_cents
            promo_net_profit_cents += net_profit_cents
            recoverable_period_savings_cents += order_recoverable_cents
        else:
            full_price_order_count += 1
            full_price_net_revenue_cents += net_revenue_cents
            full_price_net_profit_cents += net_profit_cents

        if is_stacked:
            stacked_order_count += 1
            combo_key = tuple(attribution_codes)
            combo_entry = combo_accum.get(combo_key)
            if combo_entry is None:
                combo_entry = {
                    "codes": list(combo_key),
                    "combo_key": "+".join(combo_key),
                    "order_count": 0,
                    "negative_margin_order_count": 0,
                    "cap_breach_order_count": 0,
                    "gross_price_cents": 0,
                    "discount_cents": 0,
                    "net_revenue_cents": 0,
                    "net_profit_cents": 0,
                    "excess_discount_cents": 0,
                    "negative_margin_bleed_cents": 0,
                    "recoverable_savings_cents": 0,
                    "order_ids": [],
                    "citations": [],
                }
                combo_accum[combo_key] = combo_entry
            combo_entry["order_count"] += 1
            if is_negative_margin:
                combo_entry["negative_margin_order_count"] += 1
            if exceeds_discount_cap:
                combo_entry["cap_breach_order_count"] += 1
            combo_entry["gross_price_cents"] += gross_price_cents
            combo_entry["discount_cents"] += discount_cents
            combo_entry["net_revenue_cents"] += net_revenue_cents
            combo_entry["net_profit_cents"] += net_profit_cents
            combo_entry["excess_discount_cents"] += excess_discount_cents
            combo_entry["negative_margin_bleed_cents"] += order_bleed_cents
            combo_entry["recoverable_savings_cents"] += order_recoverable_cents
            combo_entry["order_ids"].append(order_id)
            combo_entry["citations"].append(citation)

        # Apportion promo order metrics across attributed codes via exact Hamilton Largest-Remainder
        per_code_shares: dict[str, dict[str, int]] = {}
        if attribution_codes:
            n_codes = len(attribution_codes)
            gross_parts = _apportion_non_negative_cents(gross_price_cents, n_codes)
            discount_parts = _apportion_non_negative_cents(discount_cents, n_codes)
            # Because gross_price_cents >= discount_cents and both use identical equal-weight
            # Hamilton remainders, gross_parts[i] - discount_parts[i] is always >= 0, varies by
            # at most 1c across buckets, sums identically to net_revenue_cents, AND preserves
            # row-wise accounting identity `gross_price_cents - discount_cents == net_revenue_cents`.
            net_rev_parts = [
                g - d for g, d in zip(gross_parts, discount_parts, strict=True)
            ]
            net_profit_parts = _apportion_signed_cents(net_profit_cents, n_codes)
            excess_parts = _apportion_non_negative_cents(excess_discount_cents, n_codes)
            bleed_parts = _apportion_non_negative_cents(order_bleed_cents, n_codes)
            recov_parts = _apportion_non_negative_cents(order_recoverable_cents, n_codes)
            floor_gap_parts = _apportion_non_negative_cents(order_floor_gap_cents, n_codes)

            for (
                code,
                g_c,
                d_c,
                nr_c,
                np_c,
                ex_c,
                bl_c,
                rc_c,
                fg_c,
            ) in zip(
                attribution_codes,
                gross_parts,
                discount_parts,
                net_rev_parts,
                net_profit_parts,
                excess_parts,
                bleed_parts,
                recov_parts,
                floor_gap_parts,
                strict=True,
            ):
                per_code_shares[code] = {
                    "gross_price_cents": g_c,
                    "discount_cents": d_c,
                    "net_revenue_cents": nr_c,
                    "net_profit_cents": np_c,
                    "excess_discount_cents": ex_c,
                }
                acc = code_accum.get(code)
                if acc is None:
                    acc = {
                        "code": code,
                        "is_restricted": False,
                        "order_count": 0,
                        "stacked_order_count": 0,
                        "unstacked_order_count": 0,
                        "negative_margin_order_count": 0,
                        "unstacked_negative_margin_order_count": 0,
                        "cap_breach_order_count": 0,
                        "unstacked_cap_breach_order_count": 0,
                        "gross_price_cents": 0,
                        "discount_cents": 0,
                        "net_revenue_cents": 0,
                        "net_profit_cents": 0,
                        "excess_discount_cents": 0,
                        "negative_margin_bleed_cents": 0,
                        "recoverable_savings_cents": 0,
                        "unstacked_recoverable_savings_cents": 0,
                        "floor_gap_savings_cents": 0,
                        "stacked_with": set(),
                        "order_ids": [],
                        "unstacked_order_ids": [],
                        "citations": [],
                        "unstacked_citations": [],
                    }
                    code_accum[code] = acc

                if order_is_restricted or code in wrapper_restricted:
                    acc["is_restricted"] = True
                acc["order_count"] += 1
                if is_stacked:
                    acc["stacked_order_count"] += 1
                    for peer in attribution_codes:
                        if peer != code:
                            acc["stacked_with"].add(peer)
                else:
                    acc["unstacked_order_count"] += 1
                    acc["unstacked_recoverable_savings_cents"] += rc_c
                    acc["unstacked_order_ids"].append(order_id)
                    acc["unstacked_citations"].append(citation)
                    if is_negative_margin:
                        acc["unstacked_negative_margin_order_count"] += 1
                    if exceeds_discount_cap:
                        acc["unstacked_cap_breach_order_count"] += 1

                if is_negative_margin:
                    acc["negative_margin_order_count"] += 1
                if exceeds_discount_cap:
                    acc["cap_breach_order_count"] += 1

                acc["gross_price_cents"] += g_c
                acc["discount_cents"] += d_c
                acc["net_revenue_cents"] += nr_c
                acc["net_profit_cents"] += np_c
                acc["excess_discount_cents"] += ex_c
                acc["negative_margin_bleed_cents"] += bl_c
                acc["recoverable_savings_cents"] += rc_c
                acc["floor_gap_savings_cents"] += fg_c
                acc["order_ids"].append(order_id)
                acc["citations"].append(citation)

        audited_orders.append(
            {
                "order_id": order_id,
                "promo_codes": list(codes),
                "attributed_codes": list(attribution_codes),
                "is_promo_order": is_promo_order,
                "is_stacked": is_stacked,
                "is_restricted": order_is_restricted,
                "is_negative_margin": is_negative_margin,
                "exceeds_discount_cap": exceeds_discount_cap,
                "gross_price_cents": gross_price_cents,
                "gross_price_usd": _cents_to_usd(gross_price_cents),
                "discount_cents": discount_cents,
                "discount_usd": _cents_to_usd(discount_cents),
                "cap_discount_cents": cap_discount_cents,
                "cap_discount_usd": _cents_to_usd(cap_discount_cents),
                "excess_discount_cents": excess_discount_cents,
                "excess_discount_usd": _cents_to_usd(excess_discount_cents),
                "net_revenue_cents": net_revenue_cents,
                "net_revenue_usd": _cents_to_usd(net_revenue_cents),
                "cogs_cents": cogs_cents,
                "cogs_usd": _cents_to_usd(cogs_cents),
                "shipping_cents": shipping_cents,
                "shipping_usd": _cents_to_usd(shipping_cents),
                "fee_cents": fee_cents,
                "fee_usd": _cents_to_usd(fee_cents),
                "net_profit_cents": net_profit_cents,
                "net_profit_usd": _cents_to_usd(net_profit_cents),
                "effective_discount_pct": _dec_to_float(eff_discount_exact, _CENT),
                "net_margin_pct": _dec_to_float(net_margin_exact, _CENT),
                "negative_margin_bleed_cents": order_bleed_cents,
                "negative_margin_bleed_usd": _cents_to_usd(order_bleed_cents),
                "recoverable_savings_cents": order_recoverable_cents,
                "recoverable_savings_usd": _cents_to_usd(order_recoverable_cents),
                "code_apportionment": per_code_shares,
                "citation": citation,
            }
        )

    # 4. Classify every promo code (`by_code`) with primary verdict & secondary flags
    by_code: list[dict[str, Any]] = []
    for code, acc in code_accum.items():
        c_gross = int(acc["gross_price_cents"])
        c_disc = int(acc["discount_cents"])
        c_net_rev = int(acc["net_revenue_cents"])
        c_net_prof = int(acc["net_profit_cents"])
        c_excess = int(acc["excess_discount_cents"])
        c_bleed = int(acc["negative_margin_bleed_cents"])
        c_recov = int(acc["recoverable_savings_cents"])
        c_orders = int(acc["order_count"])
        c_stacked = int(acc["stacked_order_count"])
        c_restricted = bool(acc["is_restricted"])

        c_eff_disc_exact = (
            (Decimal(c_disc) / Decimal(c_gross)) * _HUNDRED if c_gross > 0 else _ZERO
        )
        c_net_margin_exact = _compute_net_margin_exact(c_net_prof, c_net_rev)

        flags: list[str] = []
        if c_net_prof < 0:
            flags.append("NEGATIVE_MARGIN_BLEED")
        if c_restricted and c_orders >= leak_threshold:
            flags.append("LEAKED_CODE_SPIKE")
        if c_stacked > 0 and c_excess > 0:
            flags.append("STACKING_ABUSE")
        if c_net_prof >= 0 and c_net_rev > 0 and c_net_margin_exact < min_floor_dec:
            flags.append("BELOW_MARGIN_FLOOR")

        verdict = flags[0] if flags else "HEALTHY_GROWTH"
        citations = _dedupe_preserve_order(list(acc["citations"]))

        by_code.append(
            {
                "code": code,
                "verdict": verdict,
                "flags": flags,
                "is_restricted": c_restricted,
                "order_count": c_orders,
                "stacked_order_count": c_stacked,
                "negative_margin_order_count": int(acc["negative_margin_order_count"]),
                "cap_breach_order_count": int(acc["cap_breach_order_count"]),
                "gross_price_cents": c_gross,
                "gross_price_usd": _cents_to_usd(c_gross),
                "discount_cents": c_disc,
                "discount_usd": _cents_to_usd(c_disc),
                "net_revenue_cents": c_net_rev,
                "net_revenue_usd": _cents_to_usd(c_net_rev),
                "net_profit_cents": c_net_prof,
                "net_profit_usd": _cents_to_usd(c_net_prof),
                "excess_discount_cents": c_excess,
                "excess_discount_usd": _cents_to_usd(c_excess),
                "negative_margin_bleed_cents": c_bleed,
                "negative_margin_bleed_usd": _cents_to_usd(c_bleed),
                "recoverable_savings_cents": c_recov,
                "recoverable_savings_usd": _cents_to_usd(c_recov),
                "effective_discount_pct": _dec_to_float(c_eff_disc_exact, _CENT),
                "net_margin_pct": _dec_to_float(c_net_margin_exact, _CENT),
                "stacked_with": sorted(acc["stacked_with"]),
                "order_ids": list(acc["order_ids"]),
                "citations": citations,
                "citation": citations[0] if citations else "",
            }
        )

    by_code.sort(
        key=lambda r: (
            _VERDICT_PRIORITY[str(r["verdict"])],
            int(r["net_profit_cents"]),
            -int(r["excess_discount_cents"]),
            -int(r["discount_cents"]),
            str(r["code"]),
        )
    )

    # 5. Build stacked combinations summary
    stacked_combinations: list[dict[str, Any]] = []
    for combo_entry in combo_accum.values():
        cb_gross = int(combo_entry["gross_price_cents"])
        cb_disc = int(combo_entry["discount_cents"])
        cb_net_rev = int(combo_entry["net_revenue_cents"])
        cb_net_prof = int(combo_entry["net_profit_cents"])
        cb_excess = int(combo_entry["excess_discount_cents"])
        cb_bleed = int(combo_entry["negative_margin_bleed_cents"])
        cb_recov = int(combo_entry["recoverable_savings_cents"])
        cb_eff_disc = (
            _dec_to_float((Decimal(cb_disc) / Decimal(cb_gross)) * _HUNDRED, _CENT)
            if cb_gross > 0
            else 0.0
        )
        cb_margin = _dec_to_float(_compute_net_margin_exact(cb_net_prof, cb_net_rev), _CENT)
        cb_cites = _dedupe_preserve_order(list(combo_entry["citations"]))
        stacked_combinations.append(
            {
                "combo_key": str(combo_entry["combo_key"]),
                "codes": list(combo_entry["codes"]),
                "order_count": int(combo_entry["order_count"]),
                "negative_margin_order_count": int(combo_entry["negative_margin_order_count"]),
                "cap_breach_order_count": int(combo_entry["cap_breach_order_count"]),
                "gross_price_cents": cb_gross,
                "gross_price_usd": _cents_to_usd(cb_gross),
                "discount_cents": cb_disc,
                "discount_usd": _cents_to_usd(cb_disc),
                "net_revenue_cents": cb_net_rev,
                "net_revenue_usd": _cents_to_usd(cb_net_rev),
                "net_profit_cents": cb_net_prof,
                "net_profit_usd": _cents_to_usd(cb_net_prof),
                "excess_discount_cents": cb_excess,
                "excess_discount_usd": _cents_to_usd(cb_excess),
                "negative_margin_bleed_cents": cb_bleed,
                "negative_margin_bleed_usd": _cents_to_usd(cb_bleed),
                "recoverable_savings_cents": cb_recov,
                "recoverable_savings_usd": _cents_to_usd(cb_recov),
                "effective_discount_pct": cb_eff_disc,
                "net_margin_pct": cb_margin,
                "order_ids": list(combo_entry["order_ids"]),
                "citations": cb_cites,
                "citation": cb_cites[0] if cb_cites else "",
            }
        )
    stacked_combinations.sort(
        key=lambda cb: (
            -int(cb["recoverable_savings_cents"]),
            int(cb["net_profit_cents"]),
            str(cb["combo_key"]),
        )
    )

    # 6. Exact Mathematical Conservation Assertions (0c drift)
    sum_by_code_discount_cents = sum(int(c["discount_cents"]) for c in by_code)
    discount_residual_cents = total_discount_cents - sum_by_code_discount_cents
    discount_conservation_verified = (
        sum_by_code_discount_cents == total_promo_discount_cents == total_discount_cents
        and discount_residual_cents == 0
    )
    if not discount_conservation_verified:
        raise AssertionError(
            "Discount conservation invariant violated: "
            f"sum(by_code)={sum_by_code_discount_cents}, "
            f"total_promo={total_promo_discount_cents}, total={total_discount_cents}"
        )

    sum_orders_net_profit_cents = sum(int(o["net_profit_cents"]) for o in audited_orders)
    sum_by_code_net_profit_cents = sum(int(c["net_profit_cents"]) for c in by_code)
    profit_residual_cents = total_net_profit_cents - sum_orders_net_profit_cents
    profit_conservation_verified = (
        sum_orders_net_profit_cents == total_net_profit_cents
        and sum_by_code_net_profit_cents == promo_net_profit_cents
        and profit_residual_cents == 0
    )
    if not profit_conservation_verified:
        raise AssertionError(
            "Profit conservation invariant violated: "
            f"sum(orders)={sum_orders_net_profit_cents} vs total={total_net_profit_cents}; "
            f"sum(by_code)={sum_by_code_net_profit_cents} vs promo={promo_net_profit_cents}"
        )

    # 7. Prioritized Action Queue sorted by descending projected_30d_savings_cents
    action_queue: list[dict[str, Any]] = []

    def _project_30d(period_cents: int) -> int:
        return _round_int((Decimal(period_cents) * _DAYS_30) / Decimal(resolved_period_days))

    # 7a. Stacked-combination remediation actions (`DISABLE_STACKING`)
    for combo in stacked_combinations:
        if int(combo["excess_discount_cents"]) > 0 or int(combo["net_profit_cents"]) < 0:
            cb_period_cents = int(combo["recoverable_savings_cents"])
            cb_30d_cents = _project_30d(cb_period_cents)
            cb_verdict = (
                "NEGATIVE_MARGIN_BLEED"
                if int(combo["net_profit_cents"]) < 0
                else "STACKING_ABUSE"
            )
            cb_key = str(combo["combo_key"])
            cb_cites = list(combo["citations"])
            action_queue.append(
                {
                    "priority": 0,
                    "action_type": "DISABLE_STACKING",
                    "code": cb_key,
                    "codes": list(combo["codes"]),
                    "verdict": cb_verdict,
                    "affected_order_count": int(combo["order_count"]),
                    "affected_order_ids": list(combo["order_ids"]),
                    "period_savings_cents": cb_period_cents,
                    "period_savings_usd": _cents_to_usd(cb_period_cents),
                    "projected_30d_savings_cents": cb_30d_cents,
                    "projected_30d_savings_usd": _cents_to_usd(cb_30d_cents),
                    "recommended_action": (
                        f"Disable multi-code checkout stacking on {cb_key} "
                        f"({combo['order_count']} stacked order(s), "
                        f"{combo['effective_discount_pct']:.1f}% eff. discount > "
                        f"{parameters['max_discount_cap_pct']:.1f}% cap, "
                        f"net P/L {_fmt_usd(combo['net_profit_usd'], signed=True)})"
                    ),
                    "citations": cb_cites,
                    "citation": cb_cites[0] if cb_cites else "",
                }
            )

    # 7b. Per-code remediation actions (`REVOKE_LEAKED_CODE`, `KILL_NEGATIVE_PROMO`, `CAP_DISCOUNT`)
    for crow in by_code:
        code = str(crow["code"])
        flags = list(crow["flags"])
        acc = code_accum[code]
        cites = list(crow["citations"])

        if "LEAKED_CODE_SPIKE" in flags:
            recov_c = int(crow["recoverable_savings_cents"])
            period_c = recov_c if recov_c > 0 else int(crow["discount_cents"])
            sav_30d_c = _project_30d(period_c)
            action_queue.append(
                {
                    "priority": 0,
                    "action_type": "REVOKE_LEAKED_CODE",
                    "code": code,
                    "codes": [code],
                    "verdict": str(crow["verdict"]),
                    "affected_order_count": int(crow["order_count"]),
                    "affected_order_ids": list(crow["order_ids"]),
                    "period_savings_cents": period_c,
                    "period_savings_usd": _cents_to_usd(period_c),
                    "projected_30d_savings_cents": sav_30d_c,
                    "projected_30d_savings_usd": _cents_to_usd(sav_30d_c),
                    "recommended_action": (
                        f"Revoke & rotate restricted code {code} immediately "
                        f"({crow['order_count']} uses >= {leak_threshold} leak threshold, "
                        f"{crow['effective_discount_pct']:.1f}% off, "
                        f"net P/L {_fmt_usd(crow['net_profit_usd'], signed=True)})"
                    ),
                    "citations": cites,
                    "citation": cites[0] if cites else "",
                }
            )
        elif "NEGATIVE_MARGIN_BLEED" in flags:
            # Skip duplicate code-level kill if all bleeding/excess orders are exclusively
            # handled by a combo-level DISABLE_STACKING rule above.
            unstacked_neg = int(acc["unstacked_negative_margin_order_count"])
            unstacked_breach = int(acc["unstacked_cap_breach_order_count"])
            if int(crow["stacked_order_count"]) > 0 and unstacked_neg == 0 and unstacked_breach == 0:
                continue
            use_unstacked = int(crow["stacked_order_count"]) > 0
            period_c = (
                int(acc["unstacked_recoverable_savings_cents"])
                if use_unstacked
                else int(crow["recoverable_savings_cents"])
            )
            eff_orders = (
                list(acc["unstacked_order_ids"])
                if use_unstacked
                else list(crow["order_ids"])
            )
            eff_cites = (
                _dedupe_preserve_order(list(acc["unstacked_citations"]))
                if use_unstacked
                else cites
            )
            sav_30d_c = _project_30d(period_c)
            action_queue.append(
                {
                    "priority": 0,
                    "action_type": "KILL_NEGATIVE_PROMO",
                    "code": code,
                    "codes": [code],
                    "verdict": "NEGATIVE_MARGIN_BLEED",
                    "affected_order_count": len(eff_orders),
                    "affected_order_ids": eff_orders,
                    "period_savings_cents": period_c,
                    "period_savings_usd": _cents_to_usd(period_c),
                    "projected_30d_savings_cents": sav_30d_c,
                    "projected_30d_savings_usd": _cents_to_usd(sav_30d_c),
                    "recommended_action": (
                        f"Deactivate negative-margin promo {code} "
                        f"(bleeding {_fmt_usd(crow['negative_margin_bleed_usd'])} across "
                        f"{crow['negative_margin_order_count']} order(s), "
                        f"margin {crow['net_margin_pct']:.1f}%)"
                    ),
                    "citations": eff_cites,
                    "citation": eff_cites[0] if eff_cites else "",
                }
            )
        elif "STACKING_ABUSE" in flags:
            # Already remediated via DISABLE_STACKING above.
            continue
        elif "BELOW_MARGIN_FLOOR" in flags or int(crow["excess_discount_cents"]) > 0:
            floor_gap_c = int(acc["floor_gap_savings_cents"])
            recov_c = int(crow["recoverable_savings_cents"])
            period_c = max(recov_c, floor_gap_c)
            sav_30d_c = _project_30d(period_c)
            cap_reason = (
                f"margin {crow['net_margin_pct']:.1f}% < {parameters['min_margin_floor_pct']:.1f}% floor"
                if "BELOW_MARGIN_FLOOR" in flags
                else (
                    f"{crow['effective_discount_pct']:.1f}% eff. discount > "
                    f"{parameters['max_discount_cap_pct']:.1f}% cap"
                )
            )
            action_queue.append(
                {
                    "priority": 0,
                    "action_type": "CAP_DISCOUNT",
                    "code": code,
                    "codes": [code],
                    "verdict": str(crow["verdict"]),
                    "affected_order_count": int(crow["order_count"]),
                    "affected_order_ids": list(crow["order_ids"]),
                    "period_savings_cents": period_c,
                    "period_savings_usd": _cents_to_usd(period_c),
                    "projected_30d_savings_cents": sav_30d_c,
                    "projected_30d_savings_usd": _cents_to_usd(sav_30d_c),
                    "recommended_action": (
                        f"Cap discount or add minimum order value on {code} "
                        f"({cap_reason}; {crow['order_count']} order(s))"
                    ),
                    "citations": cites,
                    "citation": cites[0] if cites else "",
                }
            )

    action_queue.sort(
        key=lambda a: (
            -int(a["projected_30d_savings_cents"]),
            _ACTION_PRIORITY[str(a["action_type"])],
            str(a["code"]),
        )
    )
    for rank, item in enumerate(action_queue, start=1):
        item["priority"] = rank

    # 8. Portfolio KPIs, Verdict Rollups, Overall Status & Executive Summary
    total_orders = len(audited_orders)
    promo_penetration_pct = _dec_to_float(
        (Decimal(promo_order_count) / Decimal(total_orders)) * _HUNDRED, _CENT
    )

    effective_promo_discount_pct = (
        _dec_to_float(
            (Decimal(total_promo_discount_cents) / Decimal(promo_gross_price_cents)) * _HUNDRED,
            _CENT,
        )
        if promo_gross_price_cents > 0
        else 0.0
    )
    blended_discount_pct = (
        _dec_to_float(
            (Decimal(total_discount_cents) / Decimal(total_gross_price_cents)) * _HUNDRED,
            _CENT,
        )
        if total_gross_price_cents > 0
        else 0.0
    )

    blended_net_margin_pct = _dec_to_float(
        _compute_net_margin_exact(total_net_profit_cents, total_net_revenue_cents), _CENT
    )
    full_price_net_margin_pct = (
        _dec_to_float(
            _compute_net_margin_exact(full_price_net_profit_cents, full_price_net_revenue_cents),
            _CENT,
        )
        if full_price_order_count > 0
        else 0.0
    )
    promo_net_margin_pct = (
        _dec_to_float(
            _compute_net_margin_exact(promo_net_profit_cents, promo_net_revenue_cents), _CENT
        )
        if promo_order_count > 0
        else 0.0
    )

    projected_30d_margin_saved_cents = _project_30d(recoverable_period_savings_cents)

    by_verdict: dict[str, dict[str, Any]] = {}
    for verdict in PROMO_VERDICTS:
        v_rows = [c for c in by_code if c["verdict"] == verdict]
        v_disc = sum(int(c["discount_cents"]) for c in v_rows)
        v_rev = sum(int(c["net_revenue_cents"]) for c in v_rows)
        v_prof = sum(int(c["net_profit_cents"]) for c in v_rows)
        v_exc = sum(int(c["excess_discount_cents"]) for c in v_rows)
        by_verdict[verdict] = {
            "code_count": len(v_rows),
            "order_count": sum(int(c["order_count"]) for c in v_rows),
            "discount_cents": v_disc,
            "discount_usd": _cents_to_usd(v_disc),
            "net_revenue_cents": v_rev,
            "net_revenue_usd": _cents_to_usd(v_rev),
            "net_profit_cents": v_prof,
            "net_profit_usd": _cents_to_usd(v_prof),
            "excess_discount_cents": v_exc,
            "excess_discount_usd": _cents_to_usd(v_exc),
        }

    has_bleed_or_leak = (
        negative_margin_order_count > 0
        or any(
            "NEGATIVE_MARGIN_BLEED" in c["flags"] or "LEAKED_CODE_SPIKE" in c["flags"]
            for c in by_code
        )
    )
    has_stack_or_floor_warning = (
        stacked_order_count > 0
        or excess_discount_above_cap_cents > 0
        or any(
            "STACKING_ABUSE" in c["flags"] or "BELOW_MARGIN_FLOOR" in c["flags"]
            for c in by_code
        )
    )
    if has_bleed_or_leak:
        status = "MARGIN_BLEED_ALERT"
    elif has_stack_or_floor_warning:
        status = "STACKING_WARNING"
    else:
        status = "HEALTHY"

    flagged_codes = [str(c["code"]) for c in by_code if c["verdict"] != "HEALTHY_GROWTH"]
    flagged_clause = (
        f"flagged codes [{', '.join(flagged_codes)}]"
        if flagged_codes
        else "0 flagged codes"
    )
    summary = (
        f"{resolved_shop} ({resolved_period_days}d, {total_orders} orders, "
        f"{promo_order_count} promo / {stacked_order_count} stacked): "
        f"discounts {_fmt_usd(_cents_to_usd(total_discount_cents))} "
        f"({effective_promo_discount_pct:.1f}% eff. promo) | "
        f"net profit {_fmt_usd(_cents_to_usd(total_net_profit_cents), signed=True)} "
        f"({blended_net_margin_pct:.1f}% margin) | "
        f"neg-margin bleed {_fmt_usd(_cents_to_usd(negative_margin_bleed_cents))} "
        f"({negative_margin_order_count} orders) | "
        f"excess > cap {_fmt_usd(_cents_to_usd(excess_discount_above_cap_cents))} | "
        f"proj. 30d saved {_fmt_usd(_cents_to_usd(projected_30d_margin_saved_cents))} | "
        f"{flagged_clause} [{status}]"
    )

    return {
        "schema_version": PROMO_SCHEMA_VERSION,
        "shop": resolved_shop,
        "status": status,
        "period_days": resolved_period_days,
        "max_discount_cap_pct": parameters["max_discount_cap_pct"],
        "min_margin_floor_pct": parameters["min_margin_floor_pct"],
        "leak_usage_threshold": leak_threshold,
        "parameters": parameters,
        "total_orders": total_orders,
        "promo_order_count": promo_order_count,
        "full_price_order_count": full_price_order_count,
        "stacked_order_count": stacked_order_count,
        "negative_margin_order_count": negative_margin_order_count,
        "cap_breach_order_count": cap_breach_order_count,
        "promo_penetration_pct": promo_penetration_pct,
        "total_gross_price_cents": total_gross_price_cents,
        "total_gross_price_usd": _cents_to_usd(total_gross_price_cents),
        "total_discount_cents": total_discount_cents,
        "total_discount_usd": _cents_to_usd(total_discount_cents),
        "total_promo_discount_cents": total_promo_discount_cents,
        "total_promo_discount_usd": _cents_to_usd(total_promo_discount_cents),
        "total_net_revenue_cents": total_net_revenue_cents,
        "total_net_revenue_usd": _cents_to_usd(total_net_revenue_cents),
        "total_cogs_cents": total_cogs_cents,
        "total_cogs_usd": _cents_to_usd(total_cogs_cents),
        "total_shipping_cents": total_shipping_cents,
        "total_shipping_usd": _cents_to_usd(total_shipping_cents),
        "total_fee_cents": total_fee_cents,
        "total_fee_usd": _cents_to_usd(total_fee_cents),
        "total_net_profit_cents": total_net_profit_cents,
        "total_net_profit_usd": _cents_to_usd(total_net_profit_cents),
        "effective_promo_discount_pct": effective_promo_discount_pct,
        "blended_discount_pct": blended_discount_pct,
        "blended_net_margin_pct": blended_net_margin_pct,
        "full_price_net_margin_pct": full_price_net_margin_pct,
        "promo_net_margin_pct": promo_net_margin_pct,
        "negative_margin_bleed_cents": negative_margin_bleed_cents,
        "negative_margin_bleed_usd": _cents_to_usd(negative_margin_bleed_cents),
        "excess_discount_above_cap_cents": excess_discount_above_cap_cents,
        "excess_discount_above_cap_usd": _cents_to_usd(excess_discount_above_cap_cents),
        "recoverable_period_savings_cents": recoverable_period_savings_cents,
        "recoverable_period_savings_usd": _cents_to_usd(recoverable_period_savings_cents),
        "projected_30d_margin_saved_cents": projected_30d_margin_saved_cents,
        "projected_30d_margin_saved_usd": _cents_to_usd(projected_30d_margin_saved_cents),
        "discount_conservation_verified": discount_conservation_verified,
        "discount_conservation_residual_cents": discount_residual_cents,
        "profit_conservation_verified": profit_conservation_verified,
        "profit_conservation_residual_cents": profit_residual_cents,
        "by_code": by_code,
        "stacked_combinations": stacked_combinations,
        "by_verdict": by_verdict,
        "audited_orders": audited_orders,
        "action_queue": action_queue,
        "summary": summary,
        "deterministic": True,
        "offline": True,
        "free": True,
    }


# ---------------------------------------------------------------------------
# Deterministic Golden Demo Promo Order Stream
# ---------------------------------------------------------------------------


def make_demo_promo_orders(
    seed: int = 42,
    shop: str = "our shop",
) -> list[dict[str, Any]]:
    """Build 19 deterministic Q4 DTC promo orders spanning healthy, thin-margin, stacked, and leaked codes.

    Covers:
    - 4 full-price baseline orders (`promo_codes: []`)
    - 3 healthy `FALL10` orders (10% off -> `HEALTHY_GROWTH`)
    - 3 thin-margin `SAVE20` orders (20% off, positive profit < 15% floor -> `BELOW_MARGIN_FLOOR`)
    - 3 unguarded stacked `["WELCOME15", "BUNDLE20"]` orders (35% off > 25% cap -> `STACKING_ABUSE` &
      `NEGATIVE_MARGIN_BLEED` with exact odd-cent Hamilton apportionment)
    - 6 leaked restricted `VIP40` orders (`is_restricted: True`, 40% off -> `LEAKED_CODE_SPIKE` +
      `NEGATIVE_MARGIN_BLEED`)
    """
    resolved_shop = _clean_single_line(shop) or "our shop"
    rng = random.Random(seed)

    # (order_id, gross, discount, cogs, ship, fee, promo_codes, is_restricted, citation)
    specs: list[
        tuple[str, Decimal, Decimal, Decimal, Decimal, Decimal, list[str], bool, str]
    ] = [
        # --- 4 Full-price baseline orders ---
        (
            "ORD-Q4-1001",
            Decimal("120.00"),
            Decimal("0.00"),
            Decimal("42.00"),
            Decimal("8.50"),
            Decimal("3.78"),
            [],
            False,
            "[orders:2]",
        ),
        (
            "ORD-Q4-1002",
            Decimal("85.00"),
            Decimal("0.00"),
            Decimal("29.00"),
            Decimal("7.50"),
            Decimal("2.77"),
            [],
            False,
            "[orders:3]",
        ),
        (
            "ORD-Q4-1003",
            Decimal("150.00"),
            Decimal("0.00"),
            Decimal("54.00"),
            Decimal("9.50"),
            Decimal("4.65"),
            [],
            False,
            "[orders:4]",
        ),
        (
            "ORD-Q4-1004",
            Decimal("95.00"),
            Decimal("0.00"),
            Decimal("34.00"),
            Decimal("7.50"),
            Decimal("3.06"),
            [],
            False,
            "[orders:5]",
        ),
        # --- 3 Healthy FALL10 single-code campaign orders (10% off) ---
        (
            "ORD-Q4-1005",
            Decimal("110.00"),
            Decimal("11.00"),
            Decimal("40.00"),
            Decimal("8.50"),
            Decimal("3.17"),
            ["FALL10"],
            False,
            "[orders:6]",
        ),
        (
            "ORD-Q4-1006",
            Decimal("140.00"),
            Decimal("14.00"),
            Decimal("52.00"),
            Decimal("9.00"),
            Decimal("3.95"),
            ["FALL10"],
            False,
            "[orders:7]",
        ),
        (
            "ORD-Q4-1007",
            Decimal("90.00"),
            Decimal("9.00"),
            Decimal("33.00"),
            Decimal("7.50"),
            Decimal("2.65"),
            ["FALL10"],
            False,
            "[orders:8]",
        ),
        # --- 3 Thin-margin SAVE20 orders (20% off, positive profit < 15% floor) ---
        (
            "ORD-Q4-1008",
            Decimal("100.00"),
            Decimal("20.00"),
            Decimal("59.00"),
            Decimal("9.50"),
            Decimal("2.62"),
            ["SAVE20"],
            False,
            "[orders:9]",
        ),
        (
            "ORD-Q4-1009",
            Decimal("125.00"),
            Decimal("25.00"),
            Decimal("75.00"),
            Decimal("10.50"),
            Decimal("3.20"),
            ["SAVE20"],
            False,
            "[orders:10]",
        ),
        (
            "ORD-Q4-1010",
            Decimal("80.00"),
            Decimal("16.00"),
            Decimal("47.00"),
            Decimal("8.50"),
            Decimal("2.16"),
            ["SAVE20"],
            False,
            "[orders:11]",
        ),
        # --- 3 Unguarded stacked ["WELCOME15", "BUNDLE20"] orders (35% off -> negative profit!) ---
        (
            "ORD-Q4-1011",
            Decimal("119.00"),
            Decimal("41.65"),
            Decimal("72.00"),
            Decimal("11.00"),
            Decimal("2.54"),
            ["WELCOME15", "BUNDLE20"],
            False,
            "[orders:12]",
        ),
        (
            "ORD-Q4-1012",
            Decimal("145.00"),
            Decimal("50.75"),
            Decimal("88.00"),
            Decimal("12.50"),
            Decimal("3.03"),
            ["WELCOME15", "BUNDLE20"],
            False,
            "[orders:13]",
        ),
        (
            "ORD-Q4-1013",
            Decimal("101.00"),
            Decimal("35.35"),
            Decimal("61.00"),
            Decimal("10.50"),
            Decimal("2.20"),
            ["WELCOME15", "BUNDLE20"],
            False,
            "[orders:14]",
        ),
        # --- 6 Leaked restricted VIP40 orders (40% off, is_restricted=True -> leak + bleed!) ---
        (
            "ORD-Q4-1014",
            Decimal("160.00"),
            Decimal("64.00"),
            Decimal("96.00"),
            Decimal("12.00"),
            Decimal("3.08"),
            ["VIP40"],
            True,
            "[orders:15]",
        ),
        (
            "ORD-Q4-1015",
            Decimal("130.00"),
            Decimal("52.00"),
            Decimal("78.00"),
            Decimal("10.50"),
            Decimal("2.56"),
            ["VIP40"],
            True,
            "[orders:16]",
        ),
        (
            "ORD-Q4-1016",
            Decimal("210.00"),
            Decimal("84.00"),
            Decimal("126.00"),
            Decimal("14.00"),
            Decimal("3.95"),
            ["VIP40"],
            True,
            "[orders:17]",
        ),
        (
            "ORD-Q4-1017",
            Decimal("115.00"),
            Decimal("46.00"),
            Decimal("69.00"),
            Decimal("9.50"),
            Decimal("2.30"),
            ["VIP40"],
            True,
            "[orders:18]",
        ),
        (
            "ORD-Q4-1018",
            Decimal("185.00"),
            Decimal("74.00"),
            Decimal("111.00"),
            Decimal("13.00"),
            Decimal("3.52"),
            ["VIP40"],
            True,
            "[orders:19]",
        ),
        (
            "ORD-Q4-1019",
            Decimal("145.00"),
            Decimal("58.00"),
            Decimal("87.00"),
            Decimal("11.00"),
            Decimal("2.82"),
            ["VIP40"],
            True,
            "[orders:20]",
        ),
    ]

    rows: list[dict[str, Any]] = []
    for oid, gross, disc, cogs, ship, fee, codes, is_restricted, cite in specs:
        if seed == 42:
            adj_gross, adj_disc, adj_cogs, adj_ship, adj_fee = gross, disc, cogs, ship, fee
        else:
            factor = Decimal(str(rng.randint(90, 112))) / _HUNDRED
            adj_gross = _quantize_cent(gross * factor)
            adj_disc = min(adj_gross, _quantize_cent(disc * factor))
            adj_cogs = _quantize_cent(cogs * factor)
            adj_ship = _quantize_cent(ship * factor)
            adj_fee = _quantize_cent(fee * factor)

        rows.append(
            {
                "order_id": oid,
                "gross_price_usd": float(adj_gross),
                "discount_usd": float(adj_disc),
                "cogs_usd": float(adj_cogs),
                "shipping_usd": float(adj_ship),
                "fee_usd": float(adj_fee),
                "promo_codes": list(codes),
                "is_restricted": is_restricted,
                "shop": resolved_shop,
                "citation": cite,
            }
        )
    return rows


# ---------------------------------------------------------------------------
# Terminal & Markdown Renderers
# ---------------------------------------------------------------------------


def render_promo_terminal(report: dict[str, Any]) -> str:
    """Render a crisp monospace terminal report for the Promo & Discount-Stacking Auditor."""
    rep = _as_dict(report)
    shop = _clean_single_line(rep.get("shop") or "our shop")
    schema = _clean_single_line(rep.get("schema_version") or PROMO_SCHEMA_VERSION)
    status = _clean_single_line(rep.get("status") or "NO_DATA")
    period_days = int(rep.get("period_days", 7) or 7)
    summary = _clean_single_line(rep.get("summary") or "")
    by_code = [c for c in (rep.get("by_code") or []) if isinstance(c, dict)]
    combos = [c for c in (rep.get("stacked_combinations") or []) if isinstance(c, dict)]
    actions = [a for a in (rep.get("action_queue") or []) if isinstance(a, dict)]

    disc_ok = bool(rep.get("discount_conservation_verified", False))
    prof_ok = bool(rep.get("profit_conservation_verified", False))
    disc_badge = "VERIFIED (0c drift)" if disc_ok else "UNVERIFIED"
    prof_badge = "VERIFIED (0c drift)" if prof_ok else "UNVERIFIED"

    bar = "=" * 112
    sep = "-" * 112
    lines: list[str] = [
        bar,
        f"OMNI-ONE PROMO, COUPON & DISCOUNT-STACKING MARGIN AUDITOR | {shop} | {period_days}d | {schema} | {status}",
        summary or f"{int(rep.get('total_orders', 0) or 0)} order(s) audited over {period_days}d",
        bar,
        (
            f"  Orders: {int(rep.get('total_orders', 0) or 0)} total "
            f"({int(rep.get('promo_order_count', 0) or 0)} promo / "
            f"{int(rep.get('full_price_order_count', 0) or 0)} full-price / "
            f"{int(rep.get('stacked_order_count', 0) or 0)} stacked / "
            f"{int(rep.get('negative_margin_order_count', 0) or 0)} neg-margin) | "
            f"Policy: Cap <= {_fmt_pct(rep.get('max_discount_cap_pct', 25.0))} | "
            f"Floor >= {_fmt_pct(rep.get('min_margin_floor_pct', 15.0))} | "
            f"Leak >= {int(rep.get('leak_usage_threshold', 5) or 5)}x"
        ),
        (
            f"  Gross: {_fmt_usd(rep.get('total_gross_price_usd', 0.0))} | "
            f"Discounts: {_fmt_usd(rep.get('total_discount_usd', 0.0))} "
            f"({_fmt_pct(rep.get('effective_promo_discount_pct', 0.0))} eff. promo) | "
            f"Net Rev: {_fmt_usd(rep.get('total_net_revenue_usd', 0.0))} | "
            f"Net P/L: {_fmt_usd(rep.get('total_net_profit_usd', 0.0), signed=True)} "
            f"({_fmt_pct(rep.get('blended_net_margin_pct', 0.0))})"
        ),
        (
            f"  Neg-Margin Bleed: {_fmt_usd(rep.get('negative_margin_bleed_usd', 0.0))} | "
            f"Excess > Cap: {_fmt_usd(rep.get('excess_discount_above_cap_usd', 0.0))} | "
            f"Recoverable: {_fmt_usd(rep.get('recoverable_period_savings_usd', 0.0))}/{period_days}d "
            f"({_fmt_usd(rep.get('projected_30d_margin_saved_usd', 0.0))}/30d)"
        ),
        f"  Conservation Proof: Discount {disc_badge} | Profit {prof_badge}",
    ]

    lines.extend(["", "PROMO CODE MARGIN & ABUSE SCOREBOARD", sep])
    if not by_code:
        lines.append("  No promo codes observed in the audited order stream.")
    else:
        lines.append(
            f"  {'Code':<14} {'Ord':>4} {'Stk':>4} {'Gross':>10} {'Discount':>10} "
            f"{'Eff%':>7} {'Net P/L':>10} {'Mgn%':>7} {'Excess':>9} {'Verdict':<22}"
        )
        lines.append(sep)
        for c in by_code:
            code = _clean_single_line(c.get("code") or "")[:14]
            ord_c = int(c.get("order_count", 0) or 0)
            stk_c = int(c.get("stacked_order_count", 0) or 0)
            gross_s = _fmt_usd(c.get("gross_price_usd", 0.0))
            disc_s = _fmt_usd(c.get("discount_usd", 0.0))
            eff_s = _fmt_pct(c.get("effective_discount_pct", 0.0))
            net_s = _fmt_usd(c.get("net_profit_usd", 0.0), signed=True)
            mgn_s = _fmt_pct(c.get("net_margin_pct", 0.0))
            exc_s = _fmt_usd(c.get("excess_discount_usd", 0.0))
            verdict = _clean_single_line(c.get("verdict") or "")[:22]
            lines.append(
                f"  {code:<14} {ord_c:>4} {stk_c:>4} {gross_s:>10} {disc_s:>10} "
                f"{eff_s:>7} {net_s:>10} {mgn_s:>7} {exc_s:>9} {verdict:<22}"
            )
            flags = [str(f) for f in (c.get("flags") or [])]
            flags_str = ", ".join(flags) if flags else "NONE"
            restr_str = "RESTRICTED" if c.get("is_restricted") else "public"
            cites = [str(x) for x in (c.get("citations") or [])]
            cite_preview = ", ".join(cites[:4]) + (" ..." if len(cites) > 4 else "")
            lines.append(
                f"    Scope: {restr_str} | Flags: {flags_str} | Evidence: {cite_preview or 'n/a'}"
            )

    if combos:
        lines.extend(
            [
                "",
                "STACKED COUPON COMBINATIONS",
                sep,
                (
                    f"  {'Combination':<28} {'Orders':>6} {'Eff%':>7} {'Discount':>10} "
                    f"{'Excess':>10} {'Net P/L':>10} {'Margin%':>8}"
                ),
                sep,
            ]
        )
        for cb in combos:
            ckey = _clean_single_line(cb.get("combo_key") or "")[:28]
            lines.append(
                f"  {ckey:<28} {int(cb.get('order_count', 0) or 0):>6} "
                f"{_fmt_pct(cb.get('effective_discount_pct', 0.0)):>7} "
                f"{_fmt_usd(cb.get('discount_usd', 0.0)):>10} "
                f"{_fmt_usd(cb.get('excess_discount_usd', 0.0)):>10} "
                f"{_fmt_usd(cb.get('net_profit_usd', 0.0), signed=True):>10} "
                f"{_fmt_pct(cb.get('net_margin_pct', 0.0)):>8}"
            )

    lines.extend(["", "PRIORITIZED REMEDIATION ACTION QUEUE", sep])
    if not actions:
        lines.append("  No promo remediations required — all active discounts respect margin guardrails.")
    else:
        for a in actions:
            prio = int(a.get("priority", 0) or 0)
            atype = _clean_single_line(a.get("action_type") or "")
            code = _clean_single_line(a.get("code") or "")
            p_sav = _fmt_usd(a.get("period_savings_usd", 0.0))
            m_sav = _fmt_usd(a.get("projected_30d_savings_usd", 0.0))
            rec = _clean_single_line(a.get("recommended_action") or "")
            cites = [str(x) for x in (a.get("citations") or [])]
            cite_str = ", ".join(cites[:4]) + (" ..." if len(cites) > 4 else "")
            lines.append(
                f"  #{prio} [{atype}] {code} — Save {p_sav}/{period_days}d ({m_sav}/30d)"
            )
            lines.append(f"      {rec} | Evidence: {cite_str or 'n/a'}")

    lines.append(bar)
    return "\n".join(lines) + "\n"


def render_promo_markdown(report: dict[str, Any]) -> str:
    """Render a PR/Slack/digest-ready Markdown report for the Promo & Discount-Stacking Auditor."""
    rep = _as_dict(report)
    shop = _md_escape(rep.get("shop") or "our shop")
    schema = _md_escape(rep.get("schema_version") or PROMO_SCHEMA_VERSION)
    status = _md_escape(rep.get("status") or "NO_DATA")
    period_days = int(rep.get("period_days", 7) or 7)
    summary = _clean_single_line(rep.get("summary") or "")
    by_code = [c for c in (rep.get("by_code") or []) if isinstance(c, dict)]
    combos = [c for c in (rep.get("stacked_combinations") or []) if isinstance(c, dict)]
    actions = [a for a in (rep.get("action_queue") or []) if isinstance(a, dict)]

    disc_ok = bool(rep.get("discount_conservation_verified", False))
    prof_ok = bool(rep.get("profit_conservation_verified", False))
    disc_badge = "VERIFIED (`0` cents drift)" if disc_ok else "UNVERIFIED"
    prof_badge = "VERIFIED (`0` cents drift)" if prof_ok else "UNVERIFIED"

    total_orders_val = int(rep.get("total_orders", 0) or 0)
    fallback_summary = f"{total_orders_val} order(s) audited over {period_days}d"

    lines: list[str] = [
        f"## Omni-One Promo, Coupon & Discount-Stacking Margin Auditor: {shop} ({period_days}d)",
        "",
        f"> **{summary or fallback_summary}**",
        "",
        (
            f"- **Schema**: `{schema}` | **Status**: `{status}` | **Period**: `{period_days}d` | "
            f"**Policy**: Cap `<= {_fmt_pct(rep.get('max_discount_cap_pct', 25.0))}`, "
            f"Margin Floor `>= {_fmt_pct(rep.get('min_margin_floor_pct', 15.0))}`, "
            f"Leak Threshold `>= {int(rep.get('leak_usage_threshold', 5) or 5)}` uses"
        ),
        (
            f"- **Order Mix**: `{int(rep.get('total_orders', 0) or 0)}` total | "
            f"`{int(rep.get('promo_order_count', 0) or 0)}` promo "
            f"(`{_fmt_pct(rep.get('promo_penetration_pct', 0.0))}`) | "
            f"`{int(rep.get('full_price_order_count', 0) or 0)}` full-price | "
            f"`{int(rep.get('stacked_order_count', 0) or 0)}` stacked | "
            f"**`{int(rep.get('negative_margin_order_count', 0) or 0)}`** negative-margin"
        ),
        (
            f"- **Economics**: Gross `{_fmt_usd(rep.get('total_gross_price_usd', 0.0))}` | "
            f"Discounts `{_fmt_usd(rep.get('total_discount_usd', 0.0))}` "
            f"(`{_fmt_pct(rep.get('effective_promo_discount_pct', 0.0))}` eff. promo) | "
            f"Net Revenue `{_fmt_usd(rep.get('total_net_revenue_usd', 0.0))}` | "
            f"Net Profit **`{_fmt_usd(rep.get('total_net_profit_usd', 0.0), signed=True)}`** "
            f"(`{_fmt_pct(rep.get('blended_net_margin_pct', 0.0))}`)"
        ),
        (
            f"- **Margin Bleed & Savings**: Negative-Margin Bleed "
            f"**`{_fmt_usd(rep.get('negative_margin_bleed_usd', 0.0))}`** | "
            f"Excess Discount > Cap `{_fmt_usd(rep.get('excess_discount_above_cap_usd', 0.0))}` | "
            f"Recoverable `{_fmt_usd(rep.get('recoverable_period_savings_usd', 0.0))}` / {period_days}d | "
            f"Projected 30d Saved **`{_fmt_usd(rep.get('projected_30d_margin_saved_usd', 0.0))}`**"
        ),
        (
            f"- **Conservation Proofs**: Discount Conservation {disc_badge} | "
            f"Profit Conservation {prof_badge}"
        ),
    ]

    lines.extend(["", "### Promo Code Margin & Abuse Scoreboard", ""])
    if not by_code:
        lines.append("_No promo codes observed in the audited order stream._")
    else:
        lines.extend(
            [
                (
                    "| Code | Restricted | Orders | Stacked | Gross | Discount | Eff. Disc % | "
                    "Net Rev | Net Profit | Margin % | Excess > Cap | Verdict | Flags | Citations |"
                ),
                (
                    "| --- | --- | ---: | ---: | ---: | ---: | ---: | "
                    "---: | ---: | ---: | ---: | --- | --- | --- |"
                ),
            ]
        )
        for c in by_code:
            code = _md_escape(c.get("code") or "")
            restr = "Yes" if c.get("is_restricted") else "No"
            ord_c = int(c.get("order_count", 0) or 0)
            stk_c = int(c.get("stacked_order_count", 0) or 0)
            gross_s = _fmt_usd(c.get("gross_price_usd", 0.0))
            disc_s = _fmt_usd(c.get("discount_usd", 0.0))
            eff_s = _fmt_pct(c.get("effective_discount_pct", 0.0))
            rev_s = _fmt_usd(c.get("net_revenue_usd", 0.0))
            net_s = _fmt_usd(c.get("net_profit_usd", 0.0), signed=True)
            mgn_s = _fmt_pct(c.get("net_margin_pct", 0.0))
            exc_s = _fmt_usd(c.get("excess_discount_usd", 0.0))
            verdict = _md_escape(c.get("verdict") or "")
            flags = [str(f) for f in (c.get("flags") or [])]
            flags_s = ", ".join(f"`{_md_escape(f)}`" for f in flags) if flags else "_none_"
            cites = [str(x) for x in (c.get("citations") or [])]
            cite_s = ", ".join(f"`{_md_escape(x)}`" for x in cites[:4])
            if len(cites) > 4:
                cite_s += f" (+{len(cites) - 4})"
            lines.append(
                f"| `{code}` | {restr} | {ord_c} | {stk_c} | {gross_s} | {disc_s} | {eff_s} | "
                f"{rev_s} | **{net_s}** | {mgn_s} | {exc_s} | `{verdict}` | {flags_s} | "
                f"{cite_s or '_n/a_'} |"
            )

    if combos:
        lines.extend(
            [
                "",
                "### Stacked Coupon Combinations",
                "",
                (
                    "| Combination | Orders | Eff. Disc % | Discount | Excess > Cap | "
                    "Net Profit | Net Margin % | Citations |"
                ),
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        for cb in combos:
            ckey = _md_escape(cb.get("combo_key") or "")
            cites = [str(x) for x in (cb.get("citations") or [])]
            cite_s = ", ".join(f"`{_md_escape(x)}`" for x in cites[:4])
            lines.append(
                f"| `{ckey}` | {int(cb.get('order_count', 0) or 0)} | "
                f"{_fmt_pct(cb.get('effective_discount_pct', 0.0))} | "
                f"{_fmt_usd(cb.get('discount_usd', 0.0))} | "
                f"{_fmt_usd(cb.get('excess_discount_usd', 0.0))} | "
                f"**{_fmt_usd(cb.get('net_profit_usd', 0.0), signed=True)}** | "
                f"{_fmt_pct(cb.get('net_margin_pct', 0.0))} | {cite_s or '_n/a_'} |"
            )

    lines.extend(["", "### Prioritized Remediation Action Queue", ""])
    if not actions:
        lines.append("_No promo remediations required — all active discounts respect margin guardrails._")
    else:
        lines.extend(
            [
                (
                    f"| Priority | Action | Code(s) | Verdict | Orders | "
                    f"Save / {period_days}d | Proj. 30d Saved | Recommendation | Citations |"
                ),
                "| ---: | --- | --- | --- | ---: | ---: | ---: | --- | --- |",
            ]
        )
        for a in actions:
            prio = int(a.get("priority", 0) or 0)
            atype = _md_escape(a.get("action_type") or "")
            code = _md_escape(a.get("code") or "")
            verdict = _md_escape(a.get("verdict") or "")
            ord_c = int(a.get("affected_order_count", 0) or 0)
            p_sav = _fmt_usd(a.get("period_savings_usd", 0.0))
            m_sav = _fmt_usd(a.get("projected_30d_savings_usd", 0.0))
            rec = _md_escape(a.get("recommended_action") or "")
            cites = [str(x) for x in (a.get("citations") or [])]
            cite_s = ", ".join(f"`{_md_escape(x)}`" for x in cites[:4])
            if len(cites) > 4:
                cite_s += f" (+{len(cites) - 4})"
            lines.append(
                f"| {prio} | `{atype}` | `{code}` | `{verdict}` | {ord_c} | "
                f"{p_sav} | **{m_sav}** | {rec} | {cite_s or '_n/a_'} |"
            )

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "PROMO_SCHEMA_VERSION",
    "PROMO_VERDICTS",
    "PROMO_ACTION_TYPES",
    "PROMO_AUDIT_STATUSES",
    "make_demo_promo_orders",
    "audit_promo_margins",
    "render_promo_terminal",
    "render_promo_markdown",
]
