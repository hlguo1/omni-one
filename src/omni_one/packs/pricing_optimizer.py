"""
Unit-Economics SKU Pricing & Shipping-Amortized Bundle Optimizer (Pure Deterministic Sidecar).
==============================================================================================
Translates an Omni-One Daily Close (or standalone SKU unit-economics P&L) into an
exact, elasticity-adjusted SKU pricing strategy and shipping-amortized 2-pack / 3-pack
bundle catalog.

Answers the core pricing & margin questions every e-commerce seller faces:
  1. What is the exact break-even price (`break_even_price_usd`), minimum margin floor
     price (`min_floor_price_usd`), and target-margin price (`target_margin_price_usd`)
     for every SKU after COGS, outbound shipping, percentage platform fees, and per-order
     fixed transaction fees?
  2. Which SKUs are currently underwater (`FIX_UNDERWATER`), underpriced (`RAISE_PRICE`),
     overpriced relative to demand elasticity (`TRIM_FOR_VOLUME`), or already near-optimal
     (`HOLD_OPTIMAL`)?
  3. Within safe price-change guardrails (`-max_price_cut_pct` to `+max_price_increase_pct`)
     and clean retail charm prices (`.99`, `.95`, `.00`), which exact price maximizes daily
     contribution profit under constant-elasticity demand `Q(P) = Q0 * (P / P0)^e`?
  4. How much outbound shipping + fixed transaction fee is saved when converting single-unit
     orders into 2-pack or 3-pack bundles shipped in a single parcel?

Design guarantees:
- 100% exact `decimal.Decimal` arithmetic (`ROUND_HALF_UP`): zero IEEE-754 float drift
  across break-even formulas, Lerner optima, constant-elasticity demand projections,
  bundle economics, and portfolio cent totals.
- Non-regression guarantee: for every non-underwater SKU, `projected_daily_profit_usd >=
  current_daily_profit_usd` holds mathematically; for underwater SKUs, recommended price
  is strictly raised above `break_even_price_usd`.
- Pure sidecar: NEVER mutates caller `close` or `elasticity_by_sku`.
- Verbatim `[file:line]` citation preservation (with `[pricing:<sku>]` fallback).
- Zero third-party dependencies, zero LLM arithmetic, offline, $0, Python 3.10+.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, Overflow, localcontext
from typing import Any

PRICING_SCHEMA_VERSION = "pricing-1.0"

_ZERO = Decimal(0)
_ONE = Decimal(1)
_TWO = Decimal(2)
_CENT = Decimal("0.01")
_RATE_QUANT = Decimal("0.0001")
_UNIT_QUANT = Decimal("0.001")
_HUNDRED = Decimal(100)
_MAX_VARIABLE_FEE_RATE = Decimal("0.4999")
_MIN_MARGIN_DENOM = Decimal("0.05")
_ACTION_BAND_PCT = Decimal("0.02")
_CHARM_SUFFIXES: tuple[Decimal, ...] = (
    Decimal("0.00"),
    Decimal("0.95"),
    Decimal("0.99"),
)
_ACTION_PRIORITY: dict[str, int] = {
    "FIX_UNDERWATER": 0,
    "RAISE_PRICE": 1,
    "TRIM_FOR_VOLUME": 2,
    "HOLD_OPTIMAL": 3,
}
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SLUG_RE = re.compile(r"[^a-z0-9]+")


# ---------------------------------------------------------------------------
# Exact Decimal & formatting helpers
# ---------------------------------------------------------------------------


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _slugify(text: str) -> str:
    slug = _SLUG_RE.sub("_", str(text or "").strip().lower()).strip("_")
    return slug or "sku"


def _norm_lookup_key(text: Any) -> str:
    return _SLUG_RE.sub(" ", str(text or "").strip().lower()).strip()


def _normalize_date(raw_date: Any) -> str:
    candidate = str(raw_date or "").strip()
    if _ISO_DATE_RE.match(candidate):
        return candidate
    if len(candidate) >= 10 and _ISO_DATE_RE.match(candidate[:10]):
        return candidate[:10]
    return ""


def _to_decimal(value: Any, default: Decimal = _ZERO) -> Decimal:
    """Safely convert any scalar to a finite `Decimal`, rejecting bool/NaN/Inf."""
    if value is None or isinstance(value, bool):
        return default
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return default
        dec = Decimal(str(value))
    else:
        raw = str(value).strip().replace(",", "")
        if not raw:
            return default
        try:
            dec = Decimal(raw)
        except (InvalidOperation, ValueError):
            return default
    if dec.is_nan() or dec.is_infinite():
        return default
    return dec


def _parse_strict_decimal(value: Any, name: str) -> Decimal:
    """Strictly parse a required numeric parameter into a finite `Decimal`."""
    if value is None or isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            raise ValueError(f"{name} must be finite, got {value!r}")
        dec = Decimal(str(value))
    else:
        try:
            dec = Decimal(str(value).strip())
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"{name} must be a finite number, got {value!r}") from exc
    if dec.is_nan() or dec.is_infinite():
        raise ValueError(f"{name} must be finite, got {value!r}")
    return dec


def _quantize_cent(value: Decimal) -> Decimal:
    q = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    return _ZERO if q == _ZERO else q


def _to_cents(value: Decimal) -> int:
    return int(_quantize_cent(value) * _HUNDRED)


def _cents_to_usd(cents: int) -> float:
    if cents == 0:
        return 0.0
    return float(Decimal(cents) / _HUNDRED)


def _dec_to_float(value: Decimal, quant: Decimal = _CENT) -> float:
    q = value.quantize(quant, rounding=ROUND_HALF_UP)
    return 0.0 if q == _ZERO else float(q)


def _fmt_usd(value: Decimal | float | int, *, signed: bool = False) -> str:
    cents = _to_cents(_to_decimal(value))
    abs_val = abs(Decimal(cents)) / _HUNDRED
    if signed:
        prefix = "+" if cents >= 0 else "-"
        return f"{prefix}${abs_val:,.2f}"
    prefix = "-" if cents < 0 else ""
    return f"{prefix}${abs_val:,.2f}"


def _fmt_pct(value: Decimal | float | int, *, signed: bool = False) -> str:
    dec = _to_decimal(value).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    if dec == _ZERO:
        dec = Decimal("0.0")
    if signed:
        prefix = "+" if dec >= _ZERO else "-"
        return f"{prefix}{abs(dec):.1f}%"
    return f"{dec:.1f}%"


def _is_charm_price(price: Decimal) -> bool:
    cents_part = price - Decimal(int(price))
    return cents_part in _CHARM_SUFFIXES


# ---------------------------------------------------------------------------
# SKU row extraction & elasticity lookup
# ---------------------------------------------------------------------------


def _extract_sku_rows(close: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    """Read SKU rows from `unit_economics.sku_pnl`, `sku_pnl`, or synthesize from `kpis`."""
    explicit_empty = False

    ue = close.get("unit_economics")
    if isinstance(ue, dict):
        if "sku_pnl" in ue and isinstance(ue["sku_pnl"], list):
            rows = [r for r in ue["sku_pnl"] if isinstance(r, dict)]
            if rows:
                return "unit_economics.sku_pnl", rows
            explicit_empty = True
        if "skus" in ue and isinstance(ue["skus"], list):
            rows = [r for r in ue["skus"] if isinstance(r, dict)]
            if rows:
                return "unit_economics.skus", rows
            explicit_empty = True
    elif isinstance(ue, list):
        rows = [r for r in ue if isinstance(r, dict)]
        if rows:
            return "unit_economics", rows
        explicit_empty = True

    top_sku = close.get("sku_pnl")
    if isinstance(top_sku, list):
        rows = [r for r in top_sku if isinstance(r, dict)]
        if rows:
            return "sku_pnl", rows
        explicit_empty = True

    if explicit_empty:
        return "empty", []

    # Synthesize a blended catalog row from close["kpis"] if no SKU table was provided.
    kpis = _as_dict(close.get("kpis"))
    gmv = _to_decimal(kpis.get("gmv"))
    if gmv > _ZERO:
        raw_units = (
            kpis.get("units_sold")
            if kpis.get("units_sold") is not None
            else kpis.get("units")
            if kpis.get("units") is not None
            else kpis.get("orders")
        )
        units = _to_decimal(raw_units, _ONE)
        if units <= _ZERO:
            units = _ONE
        synth_row: dict[str, Any] = {
            "sku_norm": "catalog_blended",
            "product": "Blended Catalog (KPIs)",
            "units_sold": units,
            "daily_velocity": units,
            "gmv": gmv,
            "fees": _to_decimal(kpis.get("fees")),
            "shipping": _to_decimal(kpis.get("shipping")),
            "cogs": _to_decimal(kpis.get("cogs")),
            "citation": "[close:kpis]",
        }
        return "kpis_synthesized", [synth_row]

    return "empty", []


def _prepare_elasticity_map(
    elasticity_by_sku: dict[str, float] | None,
) -> tuple[dict[str, Decimal], dict[str, Decimal]]:
    """Validate and index `elasticity_by_sku` without mutating the caller mapping."""
    exact_map: dict[str, Decimal] = {}
    norm_map: dict[str, Decimal] = {}
    if elasticity_by_sku is None:
        return exact_map, norm_map
    if not isinstance(elasticity_by_sku, dict):
        raise ValueError("elasticity_by_sku must be a dict mapping SKU to elasticity or None")
    for raw_key, raw_val in elasticity_by_sku.items():
        e_dec = _parse_strict_decimal(raw_val, f"elasticity_by_sku[{raw_key!r}]")
        if e_dec >= -_ONE:
            raise ValueError(
                f"elasticity_by_sku[{raw_key!r}] must be strictly < -1.0 for finite profit optimum, "
                f"got {raw_val!r}"
            )
        k_str = str(raw_key).strip()
        if not k_str:
            continue
        exact_map[k_str] = e_dec
        exact_map[k_str.lower()] = e_dec
        norm_k = _norm_lookup_key(k_str)
        if norm_k:
            norm_map[norm_k] = e_dec
    return exact_map, norm_map


def _lookup_sku_elasticity(
    *,
    sku: str,
    product: str,
    sku_norm: str,
    exact_map: dict[str, Decimal],
    norm_map: dict[str, Decimal],
    default_elasticity: Decimal,
) -> Decimal:
    for candidate in (sku, product, sku_norm, sku.lower(), product.lower(), sku_norm.lower()):
        if candidate and candidate in exact_map:
            return exact_map[candidate]
    for candidate in (sku, product, sku_norm):
        nk = _norm_lookup_key(candidate)
        if nk and nk in norm_map:
            return norm_map[nk]
    return default_elasticity


# ---------------------------------------------------------------------------
# Core exact-Decimal pricing & bundle optimization
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _PriceEval:
    price: Decimal
    unit_profit: Decimal
    daily_units: Decimal
    daily_profit: Decimal


def _evaluate_price(
    *,
    price: Decimal,
    current_price: Decimal,
    daily_units: Decimal,
    elasticity: Decimal,
    variable_fee_rate: Decimal,
    fixed_tx_fee: Decimal,
    unit_cogs: Decimal,
    unit_shipping: Decimal,
) -> _PriceEval:
    """Evaluate exact constant-elasticity demand `Q(P)` and daily profit at `price`."""
    unit_profit = price * (_ONE - variable_fee_rate) - fixed_tx_fee - unit_cogs - unit_shipping
    if price == current_price:
        proj_units = daily_units
    else:
        with localcontext() as ctx:
            ctx.prec = 28
            ratio = price / current_price
            try:
                demand_mult = ratio**elasticity
            except (Overflow, InvalidOperation):
                demand_mult = _ZERO
            proj_units = daily_units * demand_mult
    daily_profit = proj_units * unit_profit
    return _PriceEval(
        price=price,
        unit_profit=unit_profit,
        daily_units=proj_units,
        daily_profit=daily_profit,
    )


def _generate_candidate_prices(
    *,
    band_low: Decimal,
    band_high: Decimal,
    anchors: list[Decimal],
    include_current: Decimal | None,
) -> list[Decimal]:
    """Generate deterministic candidate prices across `[band_low, band_high]` including charm prices."""
    candidates: set[Decimal] = set()

    def _add_if_in_band(val: Decimal) -> None:
        q = _quantize_cent(val)
        if q >= _CENT and band_low <= q <= band_high:
            candidates.add(q)

    _add_if_in_band(band_low)
    _add_if_in_band(band_high)

    for anchor in anchors:
        if anchor > _ZERO:
            _add_if_in_band(anchor)
            clamped = max(band_low, min(band_high, anchor))
            _add_if_in_band(clamped)
            base_dollar = int(clamped)
            for offset in (-1, 0, 1):
                dollar = base_dollar + offset
                if dollar < 0:
                    continue
                for suffix in _CHARM_SUFFIXES:
                    _add_if_in_band(Decimal(dollar) + suffix)

    # Full charm sweep for typical retail bands (<= $50 wide); otherwise anchor + 20-step grid.
    span = band_high - band_low
    if span > _ZERO:
        if span <= Decimal(50):
            start_dollar = max(0, int(band_low) - 1)
            end_dollar = int(band_high) + 1
            for dollar in range(start_dollar, end_dollar + 1):
                for suffix in _CHARM_SUFFIXES:
                    _add_if_in_band(Decimal(dollar) + suffix)
        else:
            steps = 24
            for i in range(1, steps):
                pt = band_low + (span * Decimal(i) / Decimal(steps))
                _add_if_in_band(pt)
                base_dollar = int(pt)
                for suffix in _CHARM_SUFFIXES:
                    _add_if_in_band(Decimal(base_dollar) + suffix)

    if include_current is not None and include_current >= _CENT:
        candidates.add(_quantize_cent(include_current))

    if not candidates:
        candidates.add(max(_CENT, _quantize_cent(band_low)))

    return sorted(candidates)


def _compute_bundle_economics(
    *,
    pack_size: int,
    base_unit_price: Decimal,
    discount_pct: Decimal,
    unit_cogs: Decimal,
    unit_shipping: Decimal,
    variable_fee_rate: Decimal,
    fixed_tx_fee: Decimal,
    single_order_profit_cents: int,
) -> dict[str, Any]:
    """Compute exact shipping-amortized multi-pack bundle economics.

    Single shipment pays 1 outbound label (`unit_shipping`) + 1 fixed transaction
    fee (`fixed_tx_fee`) instead of `pack_size` separate shipments/transactions.
    """
    pack_dec = Decimal(pack_size)
    discount_factor = _ONE - (discount_pct / _HUNDRED)
    bundle_price = _quantize_cent(base_unit_price * pack_dec * discount_factor)
    saved = _quantize_cent(Decimal(pack_size - 1) * (unit_shipping + fixed_tx_fee))

    bundle_profit_dec = (
        bundle_price * (_ONE - variable_fee_rate)
        - fixed_tx_fee
        - (pack_dec * unit_cogs)
        - unit_shipping
    )
    bundle_profit_cents = _to_cents(bundle_profit_dec)
    bundle_margin_pct = (
        (bundle_profit_dec / bundle_price) * _HUNDRED if bundle_price > _ZERO else _ZERO
    )
    profit_lift_cents = bundle_profit_cents - single_order_profit_cents

    return {
        "pack_size": pack_size,
        "base_unit_price_usd": _dec_to_float(base_unit_price),
        "bundle_price_usd": _dec_to_float(bundle_price),
        "discount_pct": _dec_to_float(discount_pct, Decimal("0.1")),
        "shipping_and_fee_saved_usd": _dec_to_float(saved),
        "bundle_profit_usd": _cents_to_usd(bundle_profit_cents),
        "bundle_margin_pct": _dec_to_float(bundle_margin_pct, Decimal("0.1")),
        "profit_lift_vs_single_order_usd": _cents_to_usd(profit_lift_cents),
    }


def _optimize_single_sku(
    row: dict[str, Any],
    *,
    row_index: int,
    target_margin_pct: Decimal,
    min_margin_floor_pct: Decimal,
    default_elasticity: Decimal,
    exact_e_map: dict[str, Decimal],
    norm_e_map: dict[str, Decimal],
    max_price_increase_pct: Decimal,
    max_price_cut_pct: Decimal,
    fixed_tx_fee: Decimal,
    bundle_2pack_discount_pct: Decimal,
    bundle_3pack_discount_pct: Decimal,
) -> tuple[dict[str, Any], int, int, int] | None:
    """Analyze a single SKU row; return `(entry, cur_daily_cents, proj_daily_cents, lift_cents)` or None."""
    raw_units = (
        row.get("units_sold")
        if row.get("units_sold") is not None
        else row.get("units")
        if row.get("units") is not None
        else row.get("qty")
        if row.get("qty") is not None
        else row.get("orders_count")
    )
    units = _to_decimal(raw_units)
    if units <= _ZERO:
        return None

    gmv = _to_decimal(row.get("gmv") if row.get("gmv") is not None else row.get("revenue"))
    explicit_price = _to_decimal(
        row.get("current_price_usd")
        if row.get("current_price_usd") is not None
        else row.get("avg_price")
        if row.get("avg_price") is not None
        else row.get("price")
    )
    if gmv > _ZERO:
        current_price = _quantize_cent(gmv / units)
    elif explicit_price > _ZERO:
        current_price = _quantize_cent(explicit_price)
        gmv = current_price * units
    else:
        return None

    if current_price <= _ZERO:
        return None

    raw_product = _clean_single_line(
        row.get("product") or row.get("name") or row.get("sku") or row.get("sku_norm") or ""
    )
    raw_sku_norm = _clean_single_line(row.get("sku_norm") or row.get("sku") or "")
    product = raw_product or raw_sku_norm or f"SKU {row_index}"
    sku_slug = _slugify(raw_sku_norm or product)
    sku_key = raw_sku_norm or sku_slug

    # Unit COGS
    raw_unit_cogs = (
        row.get("unit_cogs_usd") if row.get("unit_cogs_usd") is not None else row.get("unit_cogs")
    )
    if raw_unit_cogs is not None:
        unit_cogs = max(_ZERO, _quantize_cent(_to_decimal(raw_unit_cogs)))
    elif row.get("cogs") is not None:
        unit_cogs = max(_ZERO, _quantize_cent(_to_decimal(row.get("cogs")) / units))
    else:
        unit_cogs = _ZERO

    # Unit shipping
    raw_unit_ship = (
        row.get("unit_shipping_usd")
        if row.get("unit_shipping_usd") is not None
        else row.get("unit_shipping")
    )
    if raw_unit_ship is not None:
        unit_shipping = max(_ZERO, _quantize_cent(_to_decimal(raw_unit_ship)))
    elif row.get("shipping") is not None:
        unit_shipping = max(_ZERO, _quantize_cent(_to_decimal(row.get("shipping")) / units))
    else:
        unit_shipping = _ZERO

    # Variable fee rate (fees / gmv, bounded safely < 0.5)
    if row.get("variable_fee_rate") is not None:
        raw_fee_rate = _to_decimal(row.get("variable_fee_rate"))
    elif gmv > _ZERO and row.get("fees") is not None:
        raw_fee_rate = _to_decimal(row.get("fees")) / gmv
    else:
        raw_fee_rate = _ZERO
    variable_fee_rate = min(
        _MAX_VARIABLE_FEE_RATE,
        max(_ZERO, raw_fee_rate.quantize(_RATE_QUANT, rounding=ROUND_HALF_UP)),
    )

    # Daily units (velocity or units fallback)
    raw_daily = (
        row.get("daily_units")
        if row.get("daily_units") is not None
        else row.get("daily_velocity")
        if row.get("daily_velocity") is not None
        else row.get("velocity")
    )
    daily_units = _to_decimal(raw_daily)
    if daily_units <= _ZERO:
        daily_units = units

    elasticity = _lookup_sku_elasticity(
        sku=sku_key,
        product=product,
        sku_norm=raw_sku_norm or sku_slug,
        exact_map=exact_e_map,
        norm_map=norm_e_map,
        default_elasticity=default_elasticity,
    )

    # Break-even, minimum floor, and target-margin prices
    per_unit_cost = unit_cogs + unit_shipping + fixed_tx_fee
    net_rev_mult = _ONE - variable_fee_rate  # strictly > 0.5 since variable_fee_rate <= 0.4999
    break_even_price = _quantize_cent(per_unit_cost / net_rev_mult)

    min_floor_denom = net_rev_mult - (min_margin_floor_pct / _HUNDRED)
    min_floor_price: Decimal | None = (
        _quantize_cent(per_unit_cost / min_floor_denom)
        if min_floor_denom > _MIN_MARGIN_DENOM
        else None
    )

    target_denom = net_rev_mult - (target_margin_pct / _HUNDRED)
    target_margin_price: Decimal | None = (
        _quantize_cent(per_unit_cost / target_denom) if target_denom > _MIN_MARGIN_DENOM else None
    )

    # Evaluate current state
    current_eval = _evaluate_price(
        price=current_price,
        current_price=current_price,
        daily_units=daily_units,
        elasticity=elasticity,
        variable_fee_rate=variable_fee_rate,
        fixed_tx_fee=fixed_tx_fee,
        unit_cogs=unit_cogs,
        unit_shipping=unit_shipping,
    )
    current_margin_pct = (current_eval.unit_profit / current_price) * _HUNDRED
    is_underwater = (current_price < break_even_price) or (current_eval.unit_profit < _ZERO)

    # Unconstrained Lerner optima (both without and with fixed_tx_fee)
    lerner_factor = elasticity / (_ONE + elasticity)  # > 1 since elasticity < -1
    lerner_no_tx = _quantize_cent(lerner_factor * (unit_cogs + unit_shipping) / net_rev_mult)
    lerner_with_tx = _quantize_cent(lerner_factor * per_unit_cost / net_rev_mult)

    # Guardrail band [max(min_floor_price, current*(1 - max_cut)), current*(1 + max_inc)]
    cut_floor = max(
        _CENT,
        _quantize_cent(current_price * (_ONE - max_price_cut_pct / _HUNDRED)),
    )
    inc_ceiling = max(
        _CENT,
        _quantize_cent(current_price * (_ONE + max_price_increase_pct / _HUNDRED)),
    )

    if is_underwater:
        # Must escape underwater status: price strictly above break-even (and >= min_floor if achievable).
        escape_floor = max(
            break_even_price + _CENT,
            min_floor_price if min_floor_price is not None else break_even_price + _CENT,
        )
        band_low = escape_floor
        band_high = max(inc_ceiling, band_low)
        include_current: Decimal | None = None
    else:
        floor_anchor = min_floor_price if min_floor_price is not None else break_even_price
        raw_low = max(floor_anchor, cut_floor)
        band_high = inc_ceiling
        band_low = min(raw_low, band_high)
        include_current = current_price

    anchors: list[Decimal] = [
        current_price,
        break_even_price,
        lerner_no_tx,
        lerner_with_tx,
    ]
    if min_floor_price is not None:
        anchors.append(min_floor_price)
    if target_margin_price is not None:
        anchors.append(target_margin_price)

    candidates = _generate_candidate_prices(
        band_low=band_low,
        band_high=band_high,
        anchors=anchors,
        include_current=include_current,
    )

    evals = [
        _evaluate_price(
            price=cand,
            current_price=current_price,
            daily_units=daily_units,
            elasticity=elasticity,
            variable_fee_rate=variable_fee_rate,
            fixed_tx_fee=fixed_tx_fee,
            unit_cogs=unit_cogs,
            unit_shipping=unit_shipping,
        )
        for cand in candidates
    ]

    # Select exact maximizer of daily contribution profit (deterministic tie-break).
    def _rank_key(ev: _PriceEval) -> tuple[Decimal, int, int, Decimal, Decimal]:
        return (
            ev.daily_profit,
            1 if ev.price == current_price else 0,
            1 if _is_charm_price(ev.price) else 0,
            -abs(ev.price - current_price),
            -ev.price,
        )

    best_eval = max(evals, key=_rank_key)

    # Non-regression safeguard for non-underwater SKUs (belt-and-suspenders)
    if not is_underwater and best_eval.daily_profit < current_eval.daily_profit:
        best_eval = current_eval

    optimal_price = best_eval.price
    optimal_margin_pct = (best_eval.unit_profit / optimal_price) * _HUNDRED
    price_delta = optimal_price - current_price
    price_change_pct = (price_delta / current_price) * _HUNDRED

    if is_underwater:
        action = "FIX_UNDERWATER"
    elif optimal_price > current_price * (_ONE + _ACTION_BAND_PCT):
        action = "RAISE_PRICE"
    elif optimal_price < current_price * (_ONE - _ACTION_BAND_PCT):
        action = "TRIM_FOR_VOLUME"
    else:
        action = "HOLD_OPTIMAL"

    cur_daily_cents = _to_cents(current_eval.daily_profit)
    proj_daily_cents = _to_cents(best_eval.daily_profit)
    daily_lift_cents = proj_daily_cents - cur_daily_cents
    lift_30d_cents = daily_lift_cents * 30

    opt_unit_profit_cents = _to_cents(best_eval.unit_profit)
    bundle_2pack = _compute_bundle_economics(
        pack_size=2,
        base_unit_price=optimal_price,
        discount_pct=bundle_2pack_discount_pct,
        unit_cogs=unit_cogs,
        unit_shipping=unit_shipping,
        variable_fee_rate=variable_fee_rate,
        fixed_tx_fee=fixed_tx_fee,
        single_order_profit_cents=opt_unit_profit_cents,
    )
    bundle_3pack = _compute_bundle_economics(
        pack_size=3,
        base_unit_price=optimal_price,
        discount_pct=bundle_3pack_discount_pct,
        unit_cogs=unit_cogs,
        unit_shipping=unit_shipping,
        variable_fee_rate=variable_fee_rate,
        fixed_tx_fee=fixed_tx_fee,
        single_order_profit_cents=opt_unit_profit_cents,
    )

    raw_citation = _clean_single_line(row.get("citation") or "")
    citation = raw_citation if raw_citation else f"[pricing:{sku_slug}]"

    entry: dict[str, Any] = {
        "sku": sku_key,
        "product": product,
        "current_price_usd": _dec_to_float(current_price),
        "unit_cogs_usd": _dec_to_float(unit_cogs),
        "unit_shipping_usd": _dec_to_float(unit_shipping),
        "variable_fee_rate": _dec_to_float(variable_fee_rate, _RATE_QUANT),
        "fixed_tx_fee_usd": _dec_to_float(fixed_tx_fee),
        "daily_units": _dec_to_float(daily_units, _UNIT_QUANT),
        "elasticity": _dec_to_float(elasticity, Decimal("0.01")),
        "break_even_price_usd": _dec_to_float(break_even_price),
        "min_floor_price_usd": (
            _dec_to_float(min_floor_price) if min_floor_price is not None else None
        ),
        "target_margin_price_usd": (
            _dec_to_float(target_margin_price) if target_margin_price is not None else None
        ),
        "optimal_price_usd": _dec_to_float(optimal_price),
        "price_delta_usd": _dec_to_float(price_delta),
        "price_change_pct": _dec_to_float(price_change_pct, Decimal("0.1")),
        "current_unit_profit_usd": _cents_to_usd(_to_cents(current_eval.unit_profit)),
        "current_margin_pct": _dec_to_float(current_margin_pct, Decimal("0.1")),
        "optimal_unit_profit_usd": _cents_to_usd(opt_unit_profit_cents),
        "optimal_margin_pct": _dec_to_float(optimal_margin_pct, Decimal("0.1")),
        "projected_daily_units": _dec_to_float(best_eval.daily_units, _UNIT_QUANT),
        "current_daily_profit_usd": _cents_to_usd(cur_daily_cents),
        "projected_daily_profit_usd": _cents_to_usd(proj_daily_cents),
        "daily_profit_lift_usd": _cents_to_usd(daily_lift_cents),
        "projected_30d_profit_lift_usd": _cents_to_usd(lift_30d_cents),
        "recommended_action": action,
        "guardrail_band": {
            "min_price_usd": _dec_to_float(band_low),
            "max_price_usd": _dec_to_float(band_high),
            "lerner_unconstrained_usd": _dec_to_float(lerner_no_tx),
        },
        "bundle_2pack": bundle_2pack,
        "bundle_3pack": bundle_3pack,
        "citation": citation,
    }
    return entry, cur_daily_cents, proj_daily_cents, daily_lift_cents


# ---------------------------------------------------------------------------
# Public API: optimize_sku_pricing
# ---------------------------------------------------------------------------


def optimize_sku_pricing(
    close: dict[str, Any],
    *,
    target_margin_pct: float = 55.0,
    min_margin_floor_pct: float = 25.0,
    default_elasticity: float = -1.35,
    elasticity_by_sku: dict[str, float] | None = None,
    max_price_increase_pct: float = 20.0,
    max_price_cut_pct: float = 15.0,
    fixed_tx_fee_usd: float = 0.30,
    bundle_2pack_discount_pct: float = 8.0,
    bundle_3pack_discount_pct: float = 12.0,
    shop: str | None = None,
) -> dict[str, Any]:
    """Run deterministic exact-Decimal SKU pricing and shipping-amortized bundle optimization.

    Pure sidecar: never mutates `close` or `elasticity_by_sku`.
    """
    # Validate numeric hyperparameters strictly
    e_default = _parse_strict_decimal(default_elasticity, "default_elasticity")
    if e_default >= -_ONE:
        raise ValueError(
            f"default_elasticity must be strictly < -1.0 (elastic demand required for finite optimum), "
            f"got {default_elasticity!r}"
        )

    min_floor = _parse_strict_decimal(min_margin_floor_pct, "min_margin_floor_pct")
    if not (_ZERO <= min_floor < Decimal(95)):
        raise ValueError(
            f"min_margin_floor_pct must satisfy 0 <= min_margin_floor_pct < 95, got {min_margin_floor_pct!r}"
        )

    target_margin = _parse_strict_decimal(target_margin_pct, "target_margin_pct")
    if not (_ZERO < target_margin < Decimal(95)):
        raise ValueError(
            f"target_margin_pct must satisfy 0 < target_margin_pct < 95, got {target_margin_pct!r}"
        )

    max_inc = _parse_strict_decimal(max_price_increase_pct, "max_price_increase_pct")
    if max_inc < _ZERO:
        raise ValueError(
            f"max_price_increase_pct must be >= 0, got {max_price_increase_pct!r}"
        )

    max_cut = _parse_strict_decimal(max_price_cut_pct, "max_price_cut_pct")
    if not (_ZERO <= max_cut < Decimal(90)):
        raise ValueError(
            f"max_price_cut_pct must satisfy 0 <= max_price_cut_pct < 90, got {max_price_cut_pct!r}"
        )

    fixed_fee = _parse_strict_decimal(fixed_tx_fee_usd, "fixed_tx_fee_usd")
    if fixed_fee < _ZERO:
        raise ValueError(f"fixed_tx_fee_usd must be >= 0, got {fixed_tx_fee_usd!r}")
    fixed_fee = _quantize_cent(fixed_fee)

    b2_disc = _parse_strict_decimal(bundle_2pack_discount_pct, "bundle_2pack_discount_pct")
    if not (_ZERO <= b2_disc < Decimal(90)):
        raise ValueError(
            f"bundle_2pack_discount_pct must satisfy 0 <= discount < 90, got {bundle_2pack_discount_pct!r}"
        )

    b3_disc = _parse_strict_decimal(bundle_3pack_discount_pct, "bundle_3pack_discount_pct")
    if not (_ZERO <= b3_disc < Decimal(90)):
        raise ValueError(
            f"bundle_3pack_discount_pct must satisfy 0 <= discount < 90, got {bundle_3pack_discount_pct!r}"
        )

    exact_e_map, norm_e_map = _prepare_elasticity_map(elasticity_by_sku)

    close_dict = _as_dict(close)
    resolved_shop = (
        _clean_single_line(shop)
        if shop is not None and _clean_single_line(shop)
        else _clean_single_line(close_dict.get("shop") or "our shop") or "our shop"
    )
    as_of_date = _normalize_date(close_dict.get("date"))

    source_mode, raw_rows = _extract_sku_rows(close_dict)

    analyzed: list[tuple[dict[str, Any], int, int, int]] = []
    skipped_sku_count = 0

    for idx, row in enumerate(raw_rows, 1):
        res = _optimize_single_sku(
            row,
            row_index=idx,
            target_margin_pct=target_margin,
            min_margin_floor_pct=min_floor,
            default_elasticity=e_default,
            exact_e_map=exact_e_map,
            norm_e_map=norm_e_map,
            max_price_increase_pct=max_inc,
            max_price_cut_pct=max_cut,
            fixed_tx_fee=fixed_fee,
            bundle_2pack_discount_pct=b2_disc,
            bundle_3pack_discount_pct=b3_disc,
        )
        if res is None:
            skipped_sku_count += 1
        else:
            analyzed.append(res)

    # Sort deterministically: underwater first, then highest daily profit lift, then product/sku
    analyzed.sort(
        key=lambda item: (
            0 if item[0]["recommended_action"] == "FIX_UNDERWATER" else 1,
            -item[3],
            _ACTION_PRIORITY.get(item[0]["recommended_action"], 9),
            item[0]["product"].lower(),
            item[0]["sku"].lower(),
        )
    )

    skus = [item[0] for item in analyzed]
    total_cur_daily_cents = sum(item[1] for item in analyzed)
    total_proj_daily_cents = sum(item[2] for item in analyzed)
    total_daily_lift_cents = total_proj_daily_cents - total_cur_daily_cents
    total_30d_lift_cents = total_daily_lift_cents * 30
    total_annual_lift_cents = total_daily_lift_cents * 365

    underwater_count = sum(1 for s in skus if s["recommended_action"] == "FIX_UNDERWATER")
    raise_candidates = sum(1 for s in skus if s["recommended_action"] == "RAISE_PRICE")
    trim_candidates = sum(1 for s in skus if s["recommended_action"] == "TRIM_FOR_VOLUME")
    hold_optimal_count = sum(1 for s in skus if s["recommended_action"] == "HOLD_OPTIMAL")

    # Build ranked top bundle opportunities (one best pack per profit-accretive SKU)
    bundle_opps: list[dict[str, Any]] = []
    for s in skus:
        b2 = s["bundle_2pack"]
        b3 = s["bundle_3pack"]
        best_pack_name, best_b = (
            ("3-pack", b3)
            if (b3["profit_lift_vs_single_order_usd"], b3["shipping_and_fee_saved_usd"])
            >= (b2["profit_lift_vs_single_order_usd"], b2["shipping_and_fee_saved_usd"])
            else ("2-pack", b2)
        )
        if best_b["bundle_profit_usd"] > 0.0 and best_b["profit_lift_vs_single_order_usd"] > 0.0:
            bundle_opps.append(
                {
                    "sku": s["sku"],
                    "product": s["product"],
                    "recommended_pack": best_pack_name,
                    "pack_size": best_b["pack_size"],
                    "bundle_price_usd": best_b["bundle_price_usd"],
                    "discount_pct": best_b["discount_pct"],
                    "shipping_and_fee_saved_usd": best_b["shipping_and_fee_saved_usd"],
                    "bundle_profit_usd": best_b["bundle_profit_usd"],
                    "bundle_margin_pct": best_b["bundle_margin_pct"],
                    "profit_lift_vs_single_order_usd": best_b["profit_lift_vs_single_order_usd"],
                    "citation": s["citation"],
                }
            )

    bundle_opps.sort(
        key=lambda o: (
            -_to_cents(_to_decimal(o["profit_lift_vs_single_order_usd"])),
            -_to_cents(_to_decimal(o["shipping_and_fee_saved_usd"])),
            o["product"].lower(),
            o["sku"].lower(),
        )
    )
    top_bundle_opportunities = bundle_opps[:5]

    if not skus:
        summary = (
            f"No active SKUs with positive units and price for {resolved_shop} — "
            "nothing to reprice."
        )
    else:
        summary = (
            f"Analyzed {len(skus)} SKU(s) for {resolved_shop}: "
            f"{underwater_count} underwater, {raise_candidates} raise, "
            f"{trim_candidates} trim, {hold_optimal_count} hold · "
            f"daily profit {_fmt_usd(_cents_to_usd(total_cur_daily_cents))} -> "
            f"{_fmt_usd(_cents_to_usd(total_proj_daily_cents))} "
            f"({_fmt_usd(_cents_to_usd(total_30d_lift_cents), signed=True)}/30d, "
            f"{_fmt_usd(_cents_to_usd(total_annual_lift_cents), signed=True)}/yr)"
        )

    return {
        "schema_version": PRICING_SCHEMA_VERSION,
        "shop": resolved_shop,
        "as_of_date": as_of_date,
        "source_mode": source_mode,
        "parameters": {
            "target_margin_pct": _dec_to_float(target_margin, Decimal("0.1")),
            "min_margin_floor_pct": _dec_to_float(min_floor, Decimal("0.1")),
            "default_elasticity": _dec_to_float(e_default, Decimal("0.01")),
            "max_price_increase_pct": _dec_to_float(max_inc, Decimal("0.1")),
            "max_price_cut_pct": _dec_to_float(max_cut, Decimal("0.1")),
            "fixed_tx_fee_usd": _dec_to_float(fixed_fee),
            "bundle_2pack_discount_pct": _dec_to_float(b2_disc, Decimal("0.1")),
            "bundle_3pack_discount_pct": _dec_to_float(b3_disc, Decimal("0.1")),
        },
        "sku_count": len(skus),
        "skipped_sku_count": skipped_sku_count,
        "underwater_count": underwater_count,
        "raise_candidates": raise_candidates,
        "trim_candidates": trim_candidates,
        "hold_optimal_count": hold_optimal_count,
        "current_daily_profit_usd": _cents_to_usd(total_cur_daily_cents),
        "projected_daily_profit_usd": _cents_to_usd(total_proj_daily_cents),
        "daily_profit_lift_usd": _cents_to_usd(total_daily_lift_cents),
        "projected_30d_profit_lift_usd": _cents_to_usd(total_30d_lift_cents),
        "projected_annual_profit_lift_usd": _cents_to_usd(total_annual_lift_cents),
        "skus": skus,
        "top_bundle_opportunities": top_bundle_opportunities,
        "summary": summary,
        "deterministic": True,
        "free": True,
        "offline": True,
    }


# ---------------------------------------------------------------------------
# Terminal & Markdown renderers
# ---------------------------------------------------------------------------


def render_pricing_terminal(report: dict[str, Any]) -> str:
    """Render a crisp, monospace terminal report for SKU pricing & bundle optimization."""
    rep = _as_dict(report)
    shop = _clean_single_line(rep.get("shop") or "our shop")
    schema = _clean_single_line(rep.get("schema_version") or PRICING_SCHEMA_VERSION)
    as_of = _clean_single_line(rep.get("as_of_date") or "n/a")
    summary = _clean_single_line(rep.get("summary") or "")
    params = _as_dict(rep.get("parameters"))
    skus = [s for s in (rep.get("skus") or []) if isinstance(s, dict)]
    top_bundles = [b for b in (rep.get("top_bundle_opportunities") or []) if isinstance(b, dict)]

    sku_count = int(rep.get("sku_count", len(skus)) or 0)
    underwater = int(rep.get("underwater_count", 0) or 0)
    raises = int(rep.get("raise_candidates", 0) or 0)
    trims = int(rep.get("trim_candidates", 0) or 0)
    holds = int(rep.get("hold_optimal_count", 0) or 0)

    cur_daily = _to_decimal(rep.get("current_daily_profit_usd"))
    proj_daily = _to_decimal(rep.get("projected_daily_profit_usd"))
    lift_daily = _to_decimal(rep.get("daily_profit_lift_usd", proj_daily - cur_daily))
    lift_30d = _to_decimal(rep.get("projected_30d_profit_lift_usd"))
    lift_annual = _to_decimal(rep.get("projected_annual_profit_lift_usd"))

    bar = "=" * 96
    sep = "-" * 96
    lines: list[str] = [
        bar,
        f"OMNI-ONE UNIT-ECONOMICS PRICING & BUNDLE OPTIMIZER | {shop} | {schema}",
        summary or f"Analyzed {sku_count} SKU(s) for {shop}",
        bar,
        (
            f"  As Of: {as_of} | SKUs: {sku_count} "
            f"(Underwater: {underwater} | Raise: {raises} | Trim: {trims} | Hold: {holds})"
        ),
        (
            f"  Daily Profit: {_fmt_usd(cur_daily)} -> {_fmt_usd(proj_daily)} "
            f"({_fmt_usd(lift_daily, signed=True)}/day | "
            f"{_fmt_usd(lift_30d, signed=True)}/30d | "
            f"{_fmt_usd(lift_annual, signed=True)}/yr)"
        ),
    ]

    if params:
        lines.append(
            f"  Guardrails: Floor {_fmt_pct(params.get('min_margin_floor_pct', 25.0))} | "
            f"Target {_fmt_pct(params.get('target_margin_pct', 55.0))} | "
            f"Elasticity {params.get('default_elasticity', -1.35)} | "
            f"Band -{_fmt_pct(params.get('max_price_cut_pct', 15.0))}..+"
            f"{_fmt_pct(params.get('max_price_increase_pct', 20.0))} | "
            f"Tx Fee {_fmt_usd(params.get('fixed_tx_fee_usd', 0.30))}"
        )

    lines.extend(["", "SKU PRICING RECOMMENDATIONS", sep])
    if not skus:
        lines.append("  No active SKUs with positive units and price to optimize.")
    else:
        lines.append(
            f"  {'Product':<22} {'Action':<15} {'Curr':>8} {'B/E':>8} "
            f"{'Floor':>8} {'Opt':>8} {'Delta':>7} {'Lift/d':>9}"
        )
        lines.append(sep)
        for s in skus:
            prod = _clean_single_line(s.get("product") or s.get("sku") or "")[:22]
            act = str(s.get("recommended_action") or "HOLD_OPTIMAL")[:15]
            curr = _fmt_usd(s.get("current_price_usd", 0.0))
            be = _fmt_usd(s.get("break_even_price_usd", 0.0))
            fl_raw = s.get("min_floor_price_usd")
            fl = _fmt_usd(fl_raw) if fl_raw is not None else "n/a"
            opt = _fmt_usd(s.get("optimal_price_usd", 0.0))
            chg = _fmt_pct(s.get("price_change_pct", 0.0), signed=True)
            d_lift = _fmt_usd(s.get("daily_profit_lift_usd", 0.0), signed=True)
            cite = _clean_single_line(s.get("citation") or "")
            lines.append(
                f"  {prod:<22} {act:<15} {curr:>8} {be:>8} {fl:>8} {opt:>8} {chg:>7} {d_lift:>9}"
            )
            if cite:
                lines.append(f"    Evidence: {cite}")

        lines.extend(
            [
                "",
                "SHIPPING-AMORTIZED BUNDLE ECONOMICS (1 LABEL + 1 TX FEE PER PACK)",
                sep,
                (
                    f"  {'Product':<22} {'2-Pk $':>8} {'2-Pk Sav':>9} {'2-Pk Mgn':>9} "
                    f"{'2-Pk Lift':>10} {'3-Pk $':>8} {'3-Pk Sav':>9} {'3-Pk Mgn':>9} {'3-Pk Lift':>10}"
                ),
                sep,
            ]
        )
        for s in skus:
            prod = _clean_single_line(s.get("product") or s.get("sku") or "")[:22]
            b2 = _as_dict(s.get("bundle_2pack"))
            b3 = _as_dict(s.get("bundle_3pack"))
            lines.append(
                f"  {prod:<22} "
                f"{_fmt_usd(b2.get('bundle_price_usd', 0.0)):>8} "
                f"{_fmt_usd(b2.get('shipping_and_fee_saved_usd', 0.0)):>9} "
                f"{_fmt_pct(b2.get('bundle_margin_pct', 0.0)):>9} "
                f"{_fmt_usd(b2.get('profit_lift_vs_single_order_usd', 0.0), signed=True):>10} "
                f"{_fmt_usd(b3.get('bundle_price_usd', 0.0)):>8} "
                f"{_fmt_usd(b3.get('shipping_and_fee_saved_usd', 0.0)):>9} "
                f"{_fmt_pct(b3.get('bundle_margin_pct', 0.0)):>9} "
                f"{_fmt_usd(b3.get('profit_lift_vs_single_order_usd', 0.0), signed=True):>10}"
            )

    if top_bundles:
        lines.extend(["", f"TOP BUNDLE OPPORTUNITIES ({len(top_bundles)})", sep])
        for idx, opp in enumerate(top_bundles, 1):
            prod = _clean_single_line(opp.get("product") or opp.get("sku") or "")
            pack = _clean_single_line(opp.get("recommended_pack") or f"{opp.get('pack_size', 2)}-pack")
            price = _fmt_usd(opp.get("bundle_price_usd", 0.0))
            saved = _fmt_usd(opp.get("shipping_and_fee_saved_usd", 0.0))
            lift = _fmt_usd(opp.get("profit_lift_vs_single_order_usd", 0.0), signed=True)
            mgn = _fmt_pct(opp.get("bundle_margin_pct", 0.0))
            cite = _clean_single_line(opp.get("citation") or "")
            lines.append(
                f"  {idx}. {prod} ({pack} @ {price}) — saves {saved} ship+fee, "
                f"margin {mgn}, {lift} profit vs 1x order  {cite}"
            )

    lines.append(bar)
    return "\n".join(lines) + "\n"


def render_pricing_markdown(report: dict[str, Any]) -> str:
    """Render a PR/Slack/digest-ready Markdown report for SKU pricing & bundle optimization."""
    rep = _as_dict(report)
    shop = _md_escape(rep.get("shop") or "our shop")
    schema = _md_escape(rep.get("schema_version") or PRICING_SCHEMA_VERSION)
    as_of = _md_escape(rep.get("as_of_date") or "n/a")
    summary = _clean_single_line(rep.get("summary") or "")
    params = _as_dict(rep.get("parameters"))
    skus = [s for s in (rep.get("skus") or []) if isinstance(s, dict)]
    top_bundles = [b for b in (rep.get("top_bundle_opportunities") or []) if isinstance(b, dict)]

    sku_count = int(rep.get("sku_count", len(skus)) or 0)
    underwater = int(rep.get("underwater_count", 0) or 0)
    raises = int(rep.get("raise_candidates", 0) or 0)
    trims = int(rep.get("trim_candidates", 0) or 0)
    holds = int(rep.get("hold_optimal_count", 0) or 0)

    cur_daily = _to_decimal(rep.get("current_daily_profit_usd"))
    proj_daily = _to_decimal(rep.get("projected_daily_profit_usd"))
    lift_daily = _to_decimal(rep.get("daily_profit_lift_usd", proj_daily - cur_daily))
    lift_30d = _to_decimal(rep.get("projected_30d_profit_lift_usd"))
    lift_annual = _to_decimal(rep.get("projected_annual_profit_lift_usd"))

    lines: list[str] = [
        f"## Omni-One Unit-Economics Pricing & Bundle Optimizer: {shop}",
        "",
        f"> **{summary or f'Analyzed {sku_count} SKU(s) for {shop}'}**",
        "",
        (
            f"- **Schema**: `{schema}` | **As Of**: `{as_of}` | **SKUs Analyzed**: `{sku_count}` "
            f"(`{underwater}` underwater, `{raises}` raise, `{trims}` trim, `{holds}` hold)"
        ),
        (
            f"- **Daily Contribution Profit**: `{_fmt_usd(cur_daily)}` -> `{_fmt_usd(proj_daily)}` "
            f"(`{_fmt_usd(lift_daily, signed=True)}/day` | "
            f"`{_fmt_usd(lift_30d, signed=True)}/30d` | "
            f"`{_fmt_usd(lift_annual, signed=True)}/yr`)"
        ),
    ]

    if params:
        lines.append(
            f"- **Policy Guardrails**: Floor `{_fmt_pct(params.get('min_margin_floor_pct', 25.0))}` | "
            f"Target `{_fmt_pct(params.get('target_margin_pct', 55.0))}` | "
            f"Elasticity `{params.get('default_elasticity', -1.35)}` | "
            f"Band `-{_fmt_pct(params.get('max_price_cut_pct', 15.0))}..+"
            f"{_fmt_pct(params.get('max_price_increase_pct', 20.0))}` | "
            f"Tx Fee `{_fmt_usd(params.get('fixed_tx_fee_usd', 0.30))}`"
        )

    lines.extend(["", "### SKU Pricing Recommendations", ""])
    if not skus:
        lines.append("_No active SKUs with positive units and price to optimize._")
    else:
        lines.extend(
            [
                (
                    "| SKU | Action | Current | Break-Even | Floor | Target | "
                    "Optimal | Change | Daily Profit | Citation |"
                ),
                "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        for s in skus:
            prod = _md_escape(s.get("product") or s.get("sku") or "")
            act = _md_escape(s.get("recommended_action") or "HOLD_OPTIMAL")
            curr = _fmt_usd(s.get("current_price_usd", 0.0))
            be = _fmt_usd(s.get("break_even_price_usd", 0.0))
            fl_raw = s.get("min_floor_price_usd")
            fl = _fmt_usd(fl_raw) if fl_raw is not None else "n/a"
            tg_raw = s.get("target_margin_price_usd")
            tg = _fmt_usd(tg_raw) if tg_raw is not None else "n/a"
            opt = _fmt_usd(s.get("optimal_price_usd", 0.0))
            chg = _fmt_pct(s.get("price_change_pct", 0.0), signed=True)
            dp_now = _fmt_usd(s.get("current_daily_profit_usd", 0.0))
            dp_opt = _fmt_usd(s.get("projected_daily_profit_usd", 0.0))
            cite = _md_escape(s.get("citation") or "")
            lines.append(
                f"| {prod} | `{act}` | {curr} | {be} | {fl} | {tg} | "
                f"**{opt}** | {chg} | {dp_now} -> {dp_opt} | `{cite}` |"
            )

        lines.extend(
            [
                "",
                "### Shipping-Amortized Bundle Economics",
                "",
                (
                    "| SKU | 2-Pack Price | 2-Pack Ship+Fee Saved | 2-Pack Profit (Margin) | "
                    "2-Pack Lift vs 1x | 3-Pack Price | 3-Pack Ship+Fee Saved | "
                    "3-Pack Profit (Margin) | 3-Pack Lift vs 1x |"
                ),
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for s in skus:
            prod = _md_escape(s.get("product") or s.get("sku") or "")
            b2 = _as_dict(s.get("bundle_2pack"))
            b3 = _as_dict(s.get("bundle_3pack"))
            lines.append(
                f"| {prod} "
                f"| {_fmt_usd(b2.get('bundle_price_usd', 0.0))} ({_fmt_pct(b2.get('discount_pct', 0.0))} off) "
                f"| {_fmt_usd(b2.get('shipping_and_fee_saved_usd', 0.0))} "
                f"| {_fmt_usd(b2.get('bundle_profit_usd', 0.0))} ({_fmt_pct(b2.get('bundle_margin_pct', 0.0))}) "
                f"| {_fmt_usd(b2.get('profit_lift_vs_single_order_usd', 0.0), signed=True)} "
                f"| {_fmt_usd(b3.get('bundle_price_usd', 0.0))} ({_fmt_pct(b3.get('discount_pct', 0.0))} off) "
                f"| {_fmt_usd(b3.get('shipping_and_fee_saved_usd', 0.0))} "
                f"| {_fmt_usd(b3.get('bundle_profit_usd', 0.0))} ({_fmt_pct(b3.get('bundle_margin_pct', 0.0))}) "
                f"| {_fmt_usd(b3.get('profit_lift_vs_single_order_usd', 0.0), signed=True)} |"
            )

    if top_bundles:
        lines.extend(
            [
                "",
                "### Top Bundle Opportunities",
                "",
                "| Rank | SKU | Pack | Bundle Price | Ship+Fee Saved | Margin | Lift vs 1x Order | Citation |",
                "| ---: | --- | --- | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        for idx, opp in enumerate(top_bundles, 1):
            prod = _md_escape(opp.get("product") or opp.get("sku") or "")
            pack = _md_escape(opp.get("recommended_pack") or f"{opp.get('pack_size', 2)}-pack")
            price = _fmt_usd(opp.get("bundle_price_usd", 0.0))
            saved = _fmt_usd(opp.get("shipping_and_fee_saved_usd", 0.0))
            mgn = _fmt_pct(opp.get("bundle_margin_pct", 0.0))
            lift = _fmt_usd(opp.get("profit_lift_vs_single_order_usd", 0.0), signed=True)
            cite = _md_escape(opp.get("citation") or "")
            lines.append(
                f"| {idx} | {prod} | `{pack}` | {price} | {saved} | {mgn} | **{lift}** | `{cite}` |"
            )

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "PRICING_SCHEMA_VERSION",
    "optimize_sku_pricing",
    "render_pricing_terminal",
    "render_pricing_markdown",
]
