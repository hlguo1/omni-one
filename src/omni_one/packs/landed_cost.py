"""
Landed-Cost Allocation & Customs/Tariff Margin Shield Engine (Pure Deterministic Sidecar).
==========================================================================================
Translates a multi-SKU supplier import shipment (factory invoice values + freight, marine
insurance, customs brokerage, packaging, and 3PL receiving) into penny-exact per-SKU true
landed unit costs, hidden-cost markup diagnostics, naive-vs-true margin illusion (bps),
customs/tariff shock stress tests with exact margin-defending retail prices, and a
ready-to-import `cost_catalog_patch` for Omni-One CloseMemory / Unit Economics.

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent arithmetic (`ROUND_HALF_UP`) + exact rational
  Hamilton Largest-Remainder apportionment (`apportion_cents`):
    `sum(allocated_shared_cents) == total_shared_cents` (`apportionment_residual_cents == 0`)
  holds mathematically on every non-empty shipment across all four allocation bases
  (`value`, `weight`, `units`, `volume`).
- Pure sidecar: NEVER mutates caller `items`, `tariff_shock_pcts`, or rendered `report`.
- Full audit provenance: emits `[landed:<shipment_id>:<sku>]` citations in
  `cost_catalog_patch` and preserves caller `[file:line]` citations on line items.
- Zero third-party dependencies (Python stdlib only), zero LLM arithmetic, offline, $0,
  Python 3.10+ compatible.
"""
from __future__ import annotations

import math
import random
import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from fractions import Fraction
from typing import Any

LANDED_COST_SCHEMA_VERSION = "landed-cost-1.0"

SUPPORTED_ALLOCATION_BASES: tuple[str, ...] = ("value", "weight", "units", "volume")

DEFAULT_TARIFF_SCHEDULES: dict[str, dict[str, Any]] = {
    "textiles": {
        "label": "Textiles & Apparel",
        "tariff_pct": 12.0,
        "hs_chapter": "Ch. 61-63",
    },
    "ceramics": {
        "label": "Ceramics & Pottery",
        "tariff_pct": 8.5,
        "hs_chapter": "Ch. 69",
    },
    "leather_bags": {
        "label": "Leather Goods, Totes & Bags",
        "tariff_pct": 16.0,
        "hs_chapter": "Ch. 42",
    },
    "electronics": {
        "label": "Consumer Electronics & Accessories",
        "tariff_pct": 3.5,
        "hs_chapter": "Ch. 85",
    },
    "prints_paper": {
        "label": "Art Prints & Paper Goods",
        "tariff_pct": 0.0,
        "hs_chapter": "Ch. 49",
    },
    "jewelry": {
        "label": "Jewelry & Accessories",
        "tariff_pct": 5.5,
        "hs_chapter": "Ch. 71",
    },
    "cosmetics": {
        "label": "Cosmetics & Personal Care",
        "tariff_pct": 4.0,
        "hs_chapter": "Ch. 33",
    },
    "general": {
        "label": "General Merchandise",
        "tariff_pct": 6.5,
        "hs_chapter": "Ch. 96",
    },
}

_ZERO = Decimal(0)
_ONE = Decimal(1)
_CENT = Decimal("0.01")
_TENTH = Decimal("0.1")
_HUNDRED = Decimal(100)
_DEFAULT_WEIGHT_KG = Decimal("0.5")
_DEFAULT_VOLUME_CBM = Decimal("0.005")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


# ---------------------------------------------------------------------------
# Exact Decimal & Formatting Helpers
# ---------------------------------------------------------------------------


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _norm_sku_key(text: Any) -> str:
    return _NON_ALNUM_RE.sub(" ", str(text or "").strip().lower()).strip()


def _slug_code(text: Any) -> str:
    slug = _NON_ALNUM_RE.sub("-", str(text or "").strip().upper()).strip("-")
    return slug or "SKU"


def _parse_strict_decimal(value: Any, name: str) -> Decimal:
    """Strictly parse a numeric scalar into a finite `Decimal`, rejecting bool/NaN/Inf."""
    if value is None or isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            raise ValueError(f"{name} must be finite, got {value!r}")
        # Converting via str(float) avoids IEEE-754 binary noise (e.g. 2.675 -> 2.674999...).
        dec = Decimal(str(value))
    else:
        raw = str(value).strip().replace(",", "")
        if not raw:
            raise ValueError(f"{name} must be a finite number, got {value!r}")
        try:
            dec = Decimal(raw)
        except (InvalidOperation, ValueError) as exc:
            raise ValueError(f"{name} must be a finite number, got {value!r}") from exc
    if dec.is_nan() or dec.is_infinite():
        raise ValueError(f"{name} must be finite, got {value!r}")
    return dec


def _to_decimal_safe(value: Any, default: Decimal = _ZERO) -> Decimal:
    """Lenient finite `Decimal` parser used by renderers."""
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


def _fmt_pct(value: Decimal | float | int, *, signed: bool = False, decimals: int = 1) -> str:
    quant = Decimal("0.01") if decimals == 2 else _TENTH
    dec = _to_decimal_safe(value).quantize(quant, rounding=ROUND_HALF_UP)
    if dec == _ZERO:
        dec = Decimal("0.00") if decimals == 2 else Decimal("0.0")
    fmt = f"{{:.{decimals}f}}%"
    if signed:
        prefix = "+" if dec >= _ZERO else "-"
        return f"{prefix}{fmt.format(abs(dec))}"
    return fmt.format(dec)


# ---------------------------------------------------------------------------
# Exact Hamilton Largest-Remainder Integer-Cent Apportionment
# ---------------------------------------------------------------------------


def apportion_cents(total_cents: int, weights: list[Decimal]) -> list[int]:
    """Apportion `total_cents` across `weights` via exact Hamilton largest-remainder method.

    Computes exact rational quotas `q_i = total_cents * weight_i / sum(weights)` from the
    exact `Decimal` weights, assigns `floor(q_i)` to each bucket, and distributes the
    remaining `total_cents - sum(floors)` pennies deterministically to the largest exact
    remainders `r_i = q_i - floor(q_i)` with index tie-breaking (lowest index wins).

    If all weights are zero and `weights` is non-empty, falls back to equal weights so
    `sum(allocated) == total_cents` (`apportionment_residual_cents == 0`) holds
    mathematically on every valid input.

    Raises:
        ValueError: if `total_cents` is not a non-negative `int`, `weights` contains
            negative/non-finite entries, or `total_cents > 0` with empty `weights`.
    """
    if isinstance(total_cents, bool) or not isinstance(total_cents, int):
        raise ValueError(f"total_cents must be a non-negative int, got {total_cents!r}")
    if total_cents < 0:
        raise ValueError(f"total_cents must be >= 0, got {total_cents!r}")
    if not isinstance(weights, (list, tuple)):
        raise ValueError(f"weights must be a list of Decimal values, got {type(weights).__name__}")

    n = len(weights)
    if n == 0:
        if total_cents == 0:
            return []
        raise ValueError("Cannot apportion positive total_cents across an empty weights list")

    parsed_weights: list[Decimal] = []
    for idx, raw_w in enumerate(weights):
        w_dec = _parse_strict_decimal(raw_w, f"weights[{idx}]")
        if w_dec < _ZERO:
            raise ValueError(f"weights[{idx}] must be >= 0, got {raw_w!r}")
        parsed_weights.append(w_dec)

    if total_cents == 0:
        return [0] * n

    # Convert exact finite Decimal weights to exact Fractions so quota floor and remainder
    # comparisons suffer zero precision truncation even for repeating or extreme ratios.
    frac_weights = [Fraction(w) for w in parsed_weights]
    total_weight = sum(frac_weights, Fraction(0))
    if total_weight == 0:
        frac_weights = [Fraction(1)] * n
        total_weight = Fraction(n)

    floors: list[int] = []
    remainders: list[tuple[Fraction, int]] = []
    total_frac = Fraction(total_cents)

    for idx, fw in enumerate(frac_weights):
        quota = (total_frac * fw) / total_weight
        floor_i = quota.numerator // quota.denominator
        rem_i = quota - floor_i
        floors.append(floor_i)
        remainders.append((rem_i, idx))

    leftover = total_cents - sum(floors)
    # Deterministic largest-remainder order: highest remainder first, lowest index breaks ties.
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


# ---------------------------------------------------------------------------
# Margin & Tariff Stress Helpers
# ---------------------------------------------------------------------------


def _compute_margin_bps(
    *,
    retail_price: Decimal,
    unit_cost: Decimal,
    fee_rate_frac: Decimal,
) -> tuple[int, Decimal]:
    """Return `(margin_bps, exact_margin_pct)` for a unit sold at `retail_price`."""
    if retail_price <= _ZERO:
        return 0, _ZERO
    net_after_fees = retail_price * (_ONE - fee_rate_frac)
    margin_pct_exact = ((net_after_fees - unit_cost) / retail_price) * _HUNDRED
    margin_bps = _round_int(margin_pct_exact * _HUNDRED)
    return margin_bps, margin_pct_exact


def _compute_defend_price(
    *,
    unit_cost: Decimal,
    defend_denom: Decimal,
) -> Decimal | None:
    """Compute exact retail price required to maintain `target_margin_pct` after fees."""
    if defend_denom <= _ZERO:
        return None
    if unit_cost <= _ZERO:
        return _ZERO
    return _quantize_cent(unit_cost / defend_denom)


def _format_shock_label(shock_pct: Decimal) -> str:
    val = _dec_to_float(shock_pct, _TENTH)
    if shock_pct == _ZERO:
        return "+0.0% (Baseline)"
    sign = "+" if shock_pct > _ZERO else ""
    return f"{sign}{val:.1f}% Tariff Shock"


# ---------------------------------------------------------------------------
# Public API: compute_landed_costs
# ---------------------------------------------------------------------------


def compute_landed_costs(
    items: list[dict[str, Any]],
    *,
    freight_usd: float = 0.0,
    insurance_usd: float = 0.0,
    brokerage_usd: float = 0.0,
    packaging_usd: float = 0.0,
    receiving_3pl_usd: float = 0.0,
    allocation_basis: str = "value",
    tariff_shock_pcts: tuple[float, ...] | list[float] = (0.0, 10.0, 25.0, 50.0),
    target_margin_pct: float = 50.0,
    fee_rate_pct: float = 8.5,
    shipment_id: str = "SHIP-001",
    shop: str = "our shop",
) -> dict[str, Any]:
    """Compute penny-exact landed costs, margin illusion (bps), and tariff stress tests.

    Pure sidecar: never mutates `items` or `tariff_shock_pcts`.
    """
    # --- Strict input validation ---
    if not isinstance(allocation_basis, str):
        raise ValueError(
            f"allocation_basis must be one of {SUPPORTED_ALLOCATION_BASES}, got {allocation_basis!r}"
        )
    basis = allocation_basis.strip().lower()
    if basis not in SUPPORTED_ALLOCATION_BASES:
        raise ValueError(
            f"Unsupported allocation_basis {allocation_basis!r}; "
            f"expected one of {SUPPORTED_ALLOCATION_BASES}"
        )

    cost_inputs: dict[str, Decimal] = {}
    for cost_name, raw_cost in (
        ("freight_usd", freight_usd),
        ("insurance_usd", insurance_usd),
        ("brokerage_usd", brokerage_usd),
        ("packaging_usd", packaging_usd),
        ("receiving_3pl_usd", receiving_3pl_usd),
    ):
        dec_val = _parse_strict_decimal(raw_cost, cost_name)
        if dec_val < _ZERO:
            raise ValueError(f"{cost_name} must be >= 0, got {raw_cost!r}")
        cost_inputs[cost_name] = dec_val

    target_margin = _parse_strict_decimal(target_margin_pct, "target_margin_pct")
    if not (_ZERO < target_margin < Decimal(90)):
        raise ValueError(
            f"target_margin_pct must satisfy 0 < target_margin_pct < 90, got {target_margin_pct!r}"
        )

    fee_rate = _parse_strict_decimal(fee_rate_pct, "fee_rate_pct")
    if not (_ZERO <= fee_rate < Decimal(50)):
        raise ValueError(f"fee_rate_pct must satisfy 0 <= fee_rate_pct < 50, got {fee_rate_pct!r}")

    if not isinstance(tariff_shock_pcts, (list, tuple)):
        raise ValueError(
            f"tariff_shock_pcts must be a list or tuple of numbers, got {type(tariff_shock_pcts).__name__}"
        )
    shocks: list[Decimal] = [
        _parse_strict_decimal(raw_shock, f"tariff_shock_pcts[{idx}]")
        for idx, raw_shock in enumerate(tariff_shock_pcts)
    ]

    if not isinstance(items, (list, tuple)):
        raise ValueError(f"items must be a list of dicts, got {type(items).__name__}")

    resolved_shipment_id = _clean_single_line(shipment_id) or "SHIP-001"
    resolved_shop = _clean_single_line(shop) or "our shop"

    freight_cents = _to_cents(cost_inputs["freight_usd"])
    insurance_cents = _to_cents(cost_inputs["insurance_usd"])
    brokerage_cents = _to_cents(cost_inputs["brokerage_usd"])
    packaging_cents = _to_cents(cost_inputs["packaging_usd"])
    receiving_3pl_cents = _to_cents(cost_inputs["receiving_3pl_usd"])
    total_shared_cents = (
        freight_cents
        + insurance_cents
        + brokerage_cents
        + packaging_cents
        + receiving_3pl_cents
    )

    fee_rate_frac = fee_rate / _HUNDRED
    target_margin_frac = target_margin / _HUNDRED
    defend_denom = _ONE - fee_rate_frac - target_margin_frac

    shared_cost_breakdown: dict[str, Any] = {
        "freight_usd": _cents_to_usd(freight_cents),
        "freight_cents": freight_cents,
        "insurance_usd": _cents_to_usd(insurance_cents),
        "insurance_cents": insurance_cents,
        "brokerage_usd": _cents_to_usd(brokerage_cents),
        "brokerage_cents": brokerage_cents,
        "packaging_usd": _cents_to_usd(packaging_cents),
        "packaging_cents": packaging_cents,
        "receiving_3pl_usd": _cents_to_usd(receiving_3pl_cents),
        "receiving_3pl_cents": receiving_3pl_cents,
        "total_shared_costs_usd": _cents_to_usd(total_shared_cents),
        "total_shared_costs_cents": total_shared_cents,
    }
    parameters: dict[str, Any] = {
        "freight_usd": _cents_to_usd(freight_cents),
        "insurance_usd": _cents_to_usd(insurance_cents),
        "brokerage_usd": _cents_to_usd(brokerage_cents),
        "packaging_usd": _cents_to_usd(packaging_cents),
        "receiving_3pl_usd": _cents_to_usd(receiving_3pl_cents),
        "allocation_basis": basis,
        "tariff_shock_pcts": [_dec_to_float(s, _TENTH) for s in shocks],
        "target_margin_pct": _dec_to_float(target_margin, _TENTH),
        "fee_rate_pct": _dec_to_float(fee_rate, _TENTH),
    }

    # --- Graceful empty-items handling ---
    if len(items) == 0:
        empty_residual = total_shared_cents
        empty_verified = empty_residual == 0
        empty_stress: list[dict[str, Any]] = [
            {
                "tariff_shock_pct": _dec_to_float(s, _TENTH),
                "label": _format_shock_label(s),
                "total_factory_usd": 0.0,
                "total_shared_costs_usd": _cents_to_usd(total_shared_cents),
                "total_duty_usd": 0.0,
                "total_duty_cents": 0,
                "incremental_duty_usd": 0.0,
                "incremental_duty_cents": 0,
                "total_landed_usd": 0.0,
                "total_landed_cents": 0,
                "weighted_avg_landed_unit_cost_usd": 0.0,
                "overall_hidden_markup_pct": 0.0,
                "portfolio_margin_pct": 0.0,
                "margin_drop_bps": 0,
                "skus_below_target_margin": 0,
                "skus_underwater": 0,
                "items": [],
            }
            for s in shocks
        ]
        empty_summary = (
            f"No shipment items provided for {resolved_shipment_id} ({resolved_shop}) — "
            "nothing to allocate."
        )
        return {
            "schema_version": LANDED_COST_SCHEMA_VERSION,
            "shipment_id": resolved_shipment_id,
            "shop": resolved_shop,
            "allocation_basis": basis,
            "parameters": parameters,
            "shared_cost_breakdown": shared_cost_breakdown,
            "item_count": 0,
            "total_units": 0,
            "total_factory_usd": 0.0,
            "total_factory_cents": 0,
            "total_shared_costs_usd": _cents_to_usd(total_shared_cents),
            "total_shared_costs_cents": total_shared_cents,
            "allocated_shared_costs_cents": 0,
            "total_duty_usd": 0.0,
            "total_duty_cents": 0,
            "total_landed_usd": 0.0,
            "total_landed_cents": 0,
            "total_retail_value_usd": 0.0,
            "total_retail_value_cents": 0,
            "overall_hidden_markup_pct": 0.0,
            "portfolio_naive_margin_pct": 0.0,
            "portfolio_true_landed_margin_pct": 0.0,
            "portfolio_margin_illusion_bps": 0,
            "apportionment_verified": empty_verified,
            "apportionment_residual_cents": empty_residual,
            "items": [],
            "tariff_stress_tests": empty_stress,
            "cost_catalog_patch": {},
            "summary": empty_summary,
            "deterministic": True,
            "free": True,
            "offline": True,
        }

    # --- Parse & validate all line items without mutating caller dicts ---
    parsed_items: list[dict[str, Any]] = []
    weights: list[Decimal] = []

    for idx, raw_item in enumerate(items):
        if not isinstance(raw_item, dict):
            raise ValueError(f"items[{idx}] must be a dict, got {type(raw_item).__name__}")

        units_dec = _parse_strict_decimal(raw_item.get("units"), f"items[{idx}].units")
        if units_dec <= _ZERO:
            raise ValueError(f"items[{idx}].units must be > 0, got {raw_item.get('units')!r}")

        factory_unit = _parse_strict_decimal(
            raw_item.get("factory_unit_cost_usd"), f"items[{idx}].factory_unit_cost_usd"
        )
        if factory_unit < _ZERO:
            raise ValueError(
                f"items[{idx}].factory_unit_cost_usd must be >= 0, "
                f"got {raw_item.get('factory_unit_cost_usd')!r}"
            )

        retail_price = _parse_strict_decimal(
            raw_item.get("retail_price_usd"), f"items[{idx}].retail_price_usd"
        )
        if retail_price < _ZERO:
            raise ValueError(
                f"items[{idx}].retail_price_usd must be >= 0, "
                f"got {raw_item.get('retail_price_usd')!r}"
            )

        raw_weight = raw_item.get("weight_kg")
        weight_kg = (
            _DEFAULT_WEIGHT_KG
            if raw_weight is None
            else _parse_strict_decimal(raw_weight, f"items[{idx}].weight_kg")
        )
        if weight_kg < _ZERO:
            raise ValueError(f"items[{idx}].weight_kg must be >= 0, got {raw_weight!r}")

        raw_vol = raw_item.get("volume_cbm")
        volume_cbm = (
            _DEFAULT_VOLUME_CBM
            if raw_vol is None
            else _parse_strict_decimal(raw_vol, f"items[{idx}].volume_cbm")
        )
        if volume_cbm < _ZERO:
            raise ValueError(f"items[{idx}].volume_cbm must be >= 0, got {raw_vol!r}")

        raw_cat = _clean_single_line(raw_item.get("category") or "general").lower()
        resolved_cat = raw_cat if raw_cat in DEFAULT_TARIFF_SCHEDULES else "general"
        schedule = DEFAULT_TARIFF_SCHEDULES[resolved_cat]

        raw_tariff = raw_item.get("tariff_pct")
        if raw_tariff is not None:
            base_tariff_pct = _parse_strict_decimal(raw_tariff, f"items[{idx}].tariff_pct")
            if base_tariff_pct < _ZERO:
                raise ValueError(f"items[{idx}].tariff_pct must be >= 0, got {raw_tariff!r}")
            tariff_overridden = True
        else:
            base_tariff_pct = Decimal(str(schedule["tariff_pct"]))
            tariff_overridden = False

        raw_product = _clean_single_line(raw_item.get("product") or "")
        raw_sku = _clean_single_line(raw_item.get("sku") or "")
        product = raw_product or raw_sku or f"Item {idx + 1}"
        sku = raw_sku or _slug_code(product)
        landed_citation = f"[landed:{resolved_shipment_id}:{sku}]"
        raw_cite = _clean_single_line(raw_item.get("citation") or "")
        item_citation = raw_cite if raw_cite else landed_citation

        factory_total_cents = _to_cents(factory_unit * units_dec)
        retail_total_dec = retail_price * units_dec
        total_weight_kg = weight_kg * units_dec
        total_volume_cbm = volume_cbm * units_dec

        if basis == "value":
            w_i = Decimal(factory_total_cents)
        elif basis == "weight":
            w_i = total_weight_kg
        elif basis == "units":
            w_i = units_dec
        else:  # "volume"
            w_i = total_volume_cbm

        weights.append(w_i)
        parsed_items.append(
            {
                "index": idx,
                "sku": sku,
                "product": product,
                "category": resolved_cat,
                "category_label": str(schedule["label"]),
                "hs_chapter": str(schedule["hs_chapter"]),
                "units_dec": units_dec,
                "weight_kg": weight_kg,
                "total_weight_kg": total_weight_kg,
                "volume_cbm": volume_cbm,
                "total_volume_cbm": total_volume_cbm,
                "factory_unit": factory_unit,
                "factory_total_cents": factory_total_cents,
                "retail_price": retail_price,
                "retail_total_dec": retail_total_dec,
                "base_tariff_pct": base_tariff_pct,
                "tariff_overridden": tariff_overridden,
                "citation": item_citation,
                "landed_citation": landed_citation,
                "weight_value": w_i,
            }
        )

    # --- Exact Hamilton largest-remainder apportionment of total shared costs ---
    allocated_shared_list = apportion_cents(total_shared_cents, weights)
    sum_allocated_shared_cents = sum(allocated_shared_list)
    apportionment_residual_cents = total_shared_cents - sum_allocated_shared_cents
    apportionment_verified = apportionment_residual_cents == 0

    total_weight_sum = sum(weights, _ZERO)
    item_count = len(parsed_items)

    # --- Baseline per-SKU landed costs, margins, illusion (bps) & cost_catalog_patch ---
    analyzed_items: list[dict[str, Any]] = []
    cost_catalog_patch: dict[str, dict[str, Any]] = {}

    total_factory_cents = 0
    total_duty_cents = 0
    total_landed_cents = 0
    total_retail_dec = _ZERO
    total_units_dec = _ZERO

    for p, alloc_shared_cents in zip(parsed_items, allocated_shared_list, strict=True):
        units_dec = p["units_dec"]
        factory_total_cents = int(p["factory_total_cents"])
        base_tariff_pct = p["base_tariff_pct"]

        duty_cents = _round_int(Decimal(factory_total_cents) * base_tariff_pct / _HUNDRED)
        line_landed_cents = factory_total_cents + alloc_shared_cents + duty_cents
        hidden_cost_cents = alloc_shared_cents + duty_cents

        true_landed_unit_exact = (Decimal(line_landed_cents) / _HUNDRED) / units_dec
        true_landed_unit_usd = _dec_to_float(true_landed_unit_exact, _CENT)
        alloc_shared_unit_exact = (Decimal(alloc_shared_cents) / _HUNDRED) / units_dec
        duty_unit_exact = (Decimal(duty_cents) / _HUNDRED) / units_dec

        if factory_total_cents > 0:
            hidden_markup_exact = (
                Decimal(hidden_cost_cents) / Decimal(factory_total_cents)
            ) * _HUNDRED
            hidden_markup_pct = _dec_to_float(hidden_markup_exact, _CENT)
        else:
            hidden_markup_pct = 0.0

        if total_weight_sum > _ZERO:
            alloc_share_pct = (p["weight_value"] / total_weight_sum) * _HUNDRED
        else:
            alloc_share_pct = _HUNDRED / Decimal(item_count)

        naive_bps, _ = _compute_margin_bps(
            retail_price=p["retail_price"],
            unit_cost=p["factory_unit"],
            fee_rate_frac=fee_rate_frac,
        )
        true_bps, true_margin_exact = _compute_margin_bps(
            retail_price=p["retail_price"],
            unit_cost=true_landed_unit_exact,
            fee_rate_frac=fee_rate_frac,
        )
        margin_illusion_bps = naive_bps - true_bps
        naive_margin_pct = float(Decimal(naive_bps) / _HUNDRED)
        true_landed_margin_pct = float(Decimal(true_bps) / _HUNDRED)

        base_defend_dec = _compute_defend_price(
            unit_cost=true_landed_unit_exact,
            defend_denom=defend_denom,
        )
        base_defend_usd = _dec_to_float(base_defend_dec, _CENT) if base_defend_dec is not None else None

        # Normalized catalog key matching Omni-One CloseMemory / Unit Economics convention.
        base_norm = _norm_sku_key(p["product"]) or _norm_sku_key(p["sku"]) or f"item {p['index'] + 1}"
        sku_norm = base_norm
        if sku_norm in cost_catalog_patch:
            sku_suffix = _norm_sku_key(p["sku"])
            candidate = f"{base_norm} {sku_suffix}".strip() if sku_suffix else f"{base_norm} {p['index'] + 1}"
            sku_norm = candidate if candidate not in cost_catalog_patch else f"{base_norm} {p['index'] + 1}"

        units_out: int | float = int(units_dec) if units_dec == int(units_dec) else float(units_dec)
        factory_unit_usd = _dec_to_float(p["factory_unit"], _CENT)

        cost_catalog_patch[sku_norm] = {
            "product": p["product"],
            "sku": p["sku"],
            "unit_cost": true_landed_unit_usd,
            "factory_unit_cost": factory_unit_usd,
            "shipment_id": resolved_shipment_id,
            "citation": p["landed_citation"],
        }

        item_record: dict[str, Any] = {
            "sku": p["sku"],
            "sku_norm": sku_norm,
            "product": p["product"],
            "category": p["category"],
            "category_label": p["category_label"],
            "hs_chapter": p["hs_chapter"],
            "units": units_out,
            "weight_kg": _dec_to_float(p["weight_kg"], Decimal("0.001")),
            "total_weight_kg": _dec_to_float(p["total_weight_kg"], Decimal("0.001")),
            "volume_cbm": _dec_to_float(p["volume_cbm"], Decimal("0.0001")),
            "total_volume_cbm": _dec_to_float(p["total_volume_cbm"], Decimal("0.0001")),
            "allocation_share_pct": _dec_to_float(alloc_share_pct, _CENT),
            "factory_unit_cost_usd": factory_unit_usd,
            "factory_total_usd": _cents_to_usd(factory_total_cents),
            "factory_total_cents": factory_total_cents,
            "allocated_shared_usd": _cents_to_usd(alloc_shared_cents),
            "allocated_shared_cents": alloc_shared_cents,
            "allocated_shared_unit_usd": _dec_to_float(alloc_shared_unit_exact, _CENT),
            "tariff_pct": _dec_to_float(base_tariff_pct, _CENT),
            "tariff_overridden": bool(p["tariff_overridden"]),
            "duty_usd": _cents_to_usd(duty_cents),
            "duty_cents": duty_cents,
            "duty_unit_usd": _dec_to_float(duty_unit_exact, _CENT),
            "total_landed_usd": _cents_to_usd(line_landed_cents),
            "total_landed_cents": line_landed_cents,
            "true_landed_unit_cost_usd": true_landed_unit_usd,
            "hidden_cost_usd": _cents_to_usd(hidden_cost_cents),
            "hidden_cost_cents": hidden_cost_cents,
            "hidden_cost_markup_pct": hidden_markup_pct,
            "retail_price_usd": _dec_to_float(p["retail_price"], _CENT),
            "naive_margin_pct": naive_margin_pct,
            "true_landed_margin_pct": true_landed_margin_pct,
            "margin_illusion_bps": margin_illusion_bps,
            "below_target_margin": true_margin_exact < target_margin,
            "underwater": true_margin_exact < _ZERO,
            "price_required_to_defend_margin_usd": base_defend_usd,
            "tariff_stress_tests": [],
            "citation": p["citation"],
            "landed_citation": p["landed_citation"],
            "_base_true_bps": true_bps,
        }
        analyzed_items.append(item_record)

        total_factory_cents += factory_total_cents
        total_duty_cents += duty_cents
        total_landed_cents += line_landed_cents
        total_retail_dec += p["retail_total_dec"]
        total_units_dec += units_dec

    total_retail_cents = _to_cents(total_retail_dec)
    total_units_out: int | float = (
        int(total_units_dec) if total_units_dec == int(total_units_dec) else float(total_units_dec)
    )

    if total_factory_cents > 0:
        overall_hidden_markup_pct = _dec_to_float(
            (Decimal(total_landed_cents - total_factory_cents) / Decimal(total_factory_cents)) * _HUNDRED,
            _CENT,
        )
    else:
        overall_hidden_markup_pct = 0.0

    if total_retail_dec > _ZERO:
        net_retail_after_fees = total_retail_dec * (_ONE - fee_rate_frac)
        port_naive_exact = (
            (net_retail_after_fees - (Decimal(total_factory_cents) / _HUNDRED)) / total_retail_dec
        ) * _HUNDRED
        port_true_exact = (
            (net_retail_after_fees - (Decimal(total_landed_cents) / _HUNDRED)) / total_retail_dec
        ) * _HUNDRED
        port_naive_bps = _round_int(port_naive_exact * _HUNDRED)
        port_true_bps = _round_int(port_true_exact * _HUNDRED)
        portfolio_margin_illusion_bps = port_naive_bps - port_true_bps
        portfolio_naive_margin_pct = float(Decimal(port_naive_bps) / _HUNDRED)
        portfolio_true_margin_pct = float(Decimal(port_true_bps) / _HUNDRED)
    else:
        net_retail_after_fees = _ZERO
        port_true_bps = 0
        portfolio_margin_illusion_bps = 0
        portfolio_naive_margin_pct = 0.0
        portfolio_true_margin_pct = 0.0

    # --- Tariff Margin Shield Stress Tests across every shock in tariff_shock_pcts ---
    tariff_stress_tests: list[dict[str, Any]] = []
    for shock_dec in shocks:
        shock_float = _dec_to_float(shock_dec, _TENTH)
        shock_total_duty_cents = 0
        shock_total_landed_cents = 0
        shock_below_target = 0
        shock_underwater = 0
        shock_items: list[dict[str, Any]] = []

        for p, item_rec in zip(parsed_items, analyzed_items, strict=True):
            units_dec = p["units_dec"]
            factory_total_cents = int(p["factory_total_cents"])
            alloc_shared_cents = int(item_rec["allocated_shared_cents"])
            base_tariff_pct = p["base_tariff_pct"]
            eff_tariff_pct = max(_ZERO, base_tariff_pct + shock_dec)

            s_duty_cents = _round_int(Decimal(factory_total_cents) * eff_tariff_pct / _HUNDRED)
            s_landed_cents = factory_total_cents + alloc_shared_cents + s_duty_cents
            s_unit_cost_exact = (Decimal(s_landed_cents) / _HUNDRED) / units_dec

            s_margin_bps, s_margin_exact = _compute_margin_bps(
                retail_price=p["retail_price"],
                unit_cost=s_unit_cost_exact,
                fee_rate_frac=fee_rate_frac,
            )
            base_item_bps = int(item_rec["_base_true_bps"])
            s_margin_drop_bps = base_item_bps - s_margin_bps
            s_margin_pct = float(Decimal(s_margin_bps) / _HUNDRED)

            s_defend_dec = _compute_defend_price(
                unit_cost=s_unit_cost_exact,
                defend_denom=defend_denom,
            )
            if s_defend_dec is not None:
                s_defend_usd: float | None = _dec_to_float(s_defend_dec, _CENT)
                req_inc_dec = max(_ZERO, s_defend_dec - p["retail_price"])
                s_inc_usd: float | None = _dec_to_float(req_inc_dec, _CENT)
                s_inc_pct: float | None = (
                    _dec_to_float((req_inc_dec / p["retail_price"]) * _HUNDRED, _TENTH)
                    if p["retail_price"] > _ZERO
                    else None
                )
            else:
                s_defend_usd = None
                s_inc_usd = None
                s_inc_pct = None

            is_below = s_margin_exact < target_margin
            is_underwater = s_margin_exact < _ZERO
            if is_below:
                shock_below_target += 1
            if is_underwater:
                shock_underwater += 1

            shock_item_row: dict[str, Any] = {
                "tariff_shock_pct": shock_float,
                "sku": p["sku"],
                "product": p["product"],
                "base_tariff_pct": _dec_to_float(base_tariff_pct, _CENT),
                "effective_tariff_pct": _dec_to_float(eff_tariff_pct, _CENT),
                "duty_usd": _cents_to_usd(s_duty_cents),
                "duty_cents": s_duty_cents,
                "total_landed_usd": _cents_to_usd(s_landed_cents),
                "total_landed_cents": s_landed_cents,
                "true_landed_unit_cost_usd": _dec_to_float(s_unit_cost_exact, _CENT),
                "true_landed_margin_pct": s_margin_pct,
                "margin_drop_bps": s_margin_drop_bps,
                "current_retail_price_usd": _dec_to_float(p["retail_price"], _CENT),
                "price_required_to_defend_margin_usd": s_defend_usd,
                "price_increase_required_usd": s_inc_usd,
                "price_increase_required_pct": s_inc_pct,
                "below_target_margin": is_below,
                "underwater": is_underwater,
            }
            shock_items.append(shock_item_row)
            item_rec["tariff_stress_tests"].append(dict(shock_item_row))

            shock_total_duty_cents += s_duty_cents
            shock_total_landed_cents += s_landed_cents

        shock_avg_unit_cost = (Decimal(shock_total_landed_cents) / _HUNDRED) / total_units_dec
        if total_factory_cents > 0:
            shock_hidden_markup = _dec_to_float(
                (Decimal(shock_total_landed_cents - total_factory_cents) / Decimal(total_factory_cents))
                * _HUNDRED,
                _CENT,
            )
        else:
            shock_hidden_markup = 0.0

        if total_retail_dec > _ZERO:
            shock_port_exact = (
                (net_retail_after_fees - (Decimal(shock_total_landed_cents) / _HUNDRED))
                / total_retail_dec
            ) * _HUNDRED
            shock_port_bps = _round_int(shock_port_exact * _HUNDRED)
            shock_port_margin_pct = float(Decimal(shock_port_bps) / _HUNDRED)
            shock_port_drop_bps = port_true_bps - shock_port_bps
        else:
            shock_port_margin_pct = 0.0
            shock_port_drop_bps = 0

        tariff_stress_tests.append(
            {
                "tariff_shock_pct": shock_float,
                "label": _format_shock_label(shock_dec),
                "total_factory_usd": _cents_to_usd(total_factory_cents),
                "total_shared_costs_usd": _cents_to_usd(total_shared_cents),
                "total_duty_usd": _cents_to_usd(shock_total_duty_cents),
                "total_duty_cents": shock_total_duty_cents,
                "incremental_duty_usd": _cents_to_usd(shock_total_duty_cents - total_duty_cents),
                "incremental_duty_cents": shock_total_duty_cents - total_duty_cents,
                "total_landed_usd": _cents_to_usd(shock_total_landed_cents),
                "total_landed_cents": shock_total_landed_cents,
                "weighted_avg_landed_unit_cost_usd": _dec_to_float(shock_avg_unit_cost, _CENT),
                "overall_hidden_markup_pct": shock_hidden_markup,
                "portfolio_margin_pct": shock_port_margin_pct,
                "margin_drop_bps": shock_port_drop_bps,
                "skus_below_target_margin": shock_below_target,
                "skus_underwater": shock_underwater,
                "items": shock_items,
            }
        )

    # Strip internal scratch key from emitted item dicts.
    for item_rec in analyzed_items:
        item_rec.pop("_base_true_bps", None)

    worst_shock = max(tariff_stress_tests, key=lambda s: s["tariff_shock_pct"]) if tariff_stress_tests else None
    shock_snippet = (
        f" · +{worst_shock['tariff_shock_pct']:.0f}% tariff shock -> "
        f"landed {_fmt_usd(worst_shock['total_landed_usd'])}, "
        f"margin {_fmt_pct(worst_shock['portfolio_margin_pct'], decimals=2)} "
        f"(-{worst_shock['margin_drop_bps']} bps)"
        if worst_shock is not None and worst_shock["tariff_shock_pct"] > 0
        else ""
    )

    summary = (
        f"{resolved_shipment_id} ({resolved_shop}, basis={basis}): "
        f"factory {_fmt_usd(_cents_to_usd(total_factory_cents))} + "
        f"shared {_fmt_usd(_cents_to_usd(total_shared_cents))} + "
        f"duty {_fmt_usd(_cents_to_usd(total_duty_cents))} = "
        f"landed {_fmt_usd(_cents_to_usd(total_landed_cents))} "
        f"(+{overall_hidden_markup_pct:.2f}% hidden markup; "
        f"margin {portfolio_naive_margin_pct:.2f}% naive -> "
        f"{portfolio_true_margin_pct:.2f}% true, "
        f"{portfolio_margin_illusion_bps} bps illusion; "
        f"0c apportionment residual){shock_snippet}"
    )

    return {
        "schema_version": LANDED_COST_SCHEMA_VERSION,
        "shipment_id": resolved_shipment_id,
        "shop": resolved_shop,
        "allocation_basis": basis,
        "parameters": parameters,
        "shared_cost_breakdown": shared_cost_breakdown,
        "item_count": item_count,
        "total_units": total_units_out,
        "total_factory_usd": _cents_to_usd(total_factory_cents),
        "total_factory_cents": total_factory_cents,
        "total_shared_costs_usd": _cents_to_usd(total_shared_cents),
        "total_shared_costs_cents": total_shared_cents,
        "allocated_shared_costs_cents": sum_allocated_shared_cents,
        "total_duty_usd": _cents_to_usd(total_duty_cents),
        "total_duty_cents": total_duty_cents,
        "total_landed_usd": _cents_to_usd(total_landed_cents),
        "total_landed_cents": total_landed_cents,
        "total_retail_value_usd": _cents_to_usd(total_retail_cents),
        "total_retail_value_cents": total_retail_cents,
        "overall_hidden_markup_pct": overall_hidden_markup_pct,
        "portfolio_naive_margin_pct": portfolio_naive_margin_pct,
        "portfolio_true_landed_margin_pct": portfolio_true_margin_pct,
        "portfolio_margin_illusion_bps": portfolio_margin_illusion_bps,
        "apportionment_verified": apportionment_verified,
        "apportionment_residual_cents": apportionment_residual_cents,
        "items": analyzed_items,
        "tariff_stress_tests": tariff_stress_tests,
        "cost_catalog_patch": cost_catalog_patch,
        "summary": summary,
        "deterministic": True,
        "free": True,
        "offline": True,
    }


# ---------------------------------------------------------------------------
# Deterministic Golden Demo Shipment Builder
# ---------------------------------------------------------------------------


def make_demo_landed_shipment(
    seed: int = 42,
    *,
    shop: str = "our shop",
) -> dict[str, Any]:
    """Build deterministic demo inputs unpackable directly into `compute_landed_costs(**demo)`.

    Mirrors Omni-One's 4 golden demo SKUs (`Tote Bag Canvas`, `Ceramic Mug`,
    `Knitted Scarf`, `Botanical Print`) across 4 distinct HTS tariff categories
    (`leather_bags`, `ceramics`, `textiles`, `prints_paper`) with realistic ocean/air
    freight ($420), insurance ($65), customs brokerage ($145), packaging ($110),
    and 3PL receiving ($90).
    """
    resolved_shop = _clean_single_line(shop) or "our shop"
    rng = random.Random(seed)

    # Canonical baseline quantities on seed=42; bounded deterministic variation on other seeds.
    if seed == 42:
        qty_tote, qty_mug, qty_scarf, qty_print = 80, 60, 40, 100
    else:
        qty_tote = 80 + rng.randint(-12, 16)
        qty_mug = 60 + rng.randint(-10, 12)
        qty_scarf = 40 + rng.randint(-6, 10)
        qty_print = 100 + rng.randint(-15, 20)

    seed_tag = f"{seed:03d}" if seed >= 0 else f"N{abs(seed)}"
    shipment_id = f"SHIP-DEMO-{seed_tag}"

    return {
        "items": [
            {
                "sku": "TB001",
                "product": "Tote Bag Canvas",
                "units": qty_tote,
                "factory_unit_cost_usd": 4.00,
                "retail_price_usd": 28.00,
                "category": "leather_bags",
                "weight_kg": 0.35,
                "volume_cbm": 0.004,
                "citation": "[supplier_invoice_2024-09-10.txt:2]",
            },
            {
                "sku": "CM002",
                "product": "Ceramic Mug",
                "units": qty_mug,
                "factory_unit_cost_usd": 5.50,
                "retail_price_usd": 22.00,
                "category": "ceramics",
                "weight_kg": 0.45,
                "volume_cbm": 0.005,
                "citation": "[clay_co_po_104.pdf:4]",
            },
            {
                "sku": "KS004",
                "product": "Knitted Scarf",
                "units": qty_scarf,
                "factory_unit_cost_usd": 12.50,
                "retail_price_usd": 45.00,
                "category": "textiles",
                "weight_kg": 0.28,
                "volume_cbm": 0.0035,
                "citation": "[wool_co_invoice_88.pdf:3]",
            },
            {
                "sku": "PR003",
                "product": "Botanical Print",
                "units": qty_print,
                "factory_unit_cost_usd": 2.25,
                "retail_price_usd": 15.00,
                "category": "prints_paper",
                "weight_kg": 0.10,
                "volume_cbm": 0.0015,
                "citation": "[paper_co_manifest.csv:6]",
            },
        ],
        "freight_usd": 420.0,
        "insurance_usd": 65.0,
        "brokerage_usd": 145.0,
        "packaging_usd": 110.0,
        "receiving_3pl_usd": 90.0,
        "allocation_basis": "value",
        "tariff_shock_pcts": (0.0, 10.0, 25.0, 50.0),
        "target_margin_pct": 50.0,
        "fee_rate_pct": 8.5,
        "shipment_id": shipment_id,
        "shop": resolved_shop,
    }


# ---------------------------------------------------------------------------
# Terminal & Markdown Renderers
# ---------------------------------------------------------------------------


def render_landed_cost_terminal(report: dict[str, Any]) -> str:
    """Render a crisp monospace terminal report for landed-cost allocation & tariff shield."""
    rep = _as_dict(report)
    shop = _clean_single_line(rep.get("shop") or "our shop")
    shipment_id = _clean_single_line(rep.get("shipment_id") or "SHIP-001")
    schema = _clean_single_line(rep.get("schema_version") or LANDED_COST_SCHEMA_VERSION)
    basis = _clean_single_line(rep.get("allocation_basis") or "value")
    summary = _clean_single_line(rep.get("summary") or "")
    shared = _as_dict(rep.get("shared_cost_breakdown"))
    params = _as_dict(rep.get("parameters"))
    items = [it for it in (rep.get("items") or []) if isinstance(it, dict)]
    stress_tests = [st for st in (rep.get("tariff_stress_tests") or []) if isinstance(st, dict)]
    patch = _as_dict(rep.get("cost_catalog_patch"))

    verified = bool(rep.get("apportionment_verified", False))
    residual_cents = int(rep.get("apportionment_residual_cents", 0) or 0)
    proof_badge = (
        "VERIFIED (0c residual)" if verified and residual_cents == 0 else f"RESIDUAL ({residual_cents}c)"
    )

    bar = "=" * 102
    sep = "-" * 102
    lines: list[str] = [
        bar,
        f"OMNI-ONE LANDED-COST & TARIFF MARGIN SHIELD | {shop} | {shipment_id} | {schema}",
        summary or f"Shipment {shipment_id} ({len(items)} SKU(s), basis={basis})",
        bar,
        (
            f"  Basis: {basis.upper()} | SKUs: {int(rep.get('item_count', len(items)) or 0)} | "
            f"Units: {rep.get('total_units', 0)} | Apportionment: {proof_badge}"
        ),
        (
            f"  Factory: {_fmt_usd(rep.get('total_factory_usd', 0.0))} | "
            f"Shared: {_fmt_usd(rep.get('total_shared_costs_usd', 0.0))} | "
            f"Duty: {_fmt_usd(rep.get('total_duty_usd', 0.0))} | "
            f"Landed: {_fmt_usd(rep.get('total_landed_usd', 0.0))} "
            f"(+{_fmt_pct(rep.get('overall_hidden_markup_pct', 0.0), decimals=2)} hidden)"
        ),
        (
            f"  Portfolio Margin: {_fmt_pct(rep.get('portfolio_naive_margin_pct', 0.0), decimals=2)} naive -> "
            f"{_fmt_pct(rep.get('portfolio_true_landed_margin_pct', 0.0), decimals=2)} true "
            f"({int(rep.get('portfolio_margin_illusion_bps', 0) or 0)} bps illusion) | "
            f"Target: {_fmt_pct(params.get('target_margin_pct', 50.0))} | "
            f"Fee: {_fmt_pct(params.get('fee_rate_pct', 8.5))}"
        ),
    ]

    if shared:
        lines.append(
            f"  Shared Costs: Freight {_fmt_usd(shared.get('freight_usd', 0.0))} | "
            f"Insurance {_fmt_usd(shared.get('insurance_usd', 0.0))} | "
            f"Brokerage {_fmt_usd(shared.get('brokerage_usd', 0.0))} | "
            f"Packaging {_fmt_usd(shared.get('packaging_usd', 0.0))} | "
            f"3PL {_fmt_usd(shared.get('receiving_3pl_usd', 0.0))}"
        )

    lines.extend(["", "PER-SKU LANDED COST & MARGIN ILLUSION", sep])
    if not items:
        lines.append("  No shipment items provided.")
    else:
        lines.append(
            f"  {'SKU':<8} {'Product':<18} {'Qty':>5} {'Fact/u':>8} {'Land/u':>8} "
            f"{'Mkup%':>8} {'Naive%':>8} {'True%':>8} {'Illus':>8} {'Defend$':>9}"
        )
        lines.append(sep)
        for it in items:
            sku = _clean_single_line(it.get("sku") or "")[:8]
            prod = _clean_single_line(it.get("product") or "")[:18]
            qty = str(it.get("units", 0))
            fact_u = _fmt_usd(it.get("factory_unit_cost_usd", 0.0))
            land_u = _fmt_usd(it.get("true_landed_unit_cost_usd", 0.0))
            mkup = _fmt_pct(it.get("hidden_cost_markup_pct", 0.0), decimals=1)
            naive = _fmt_pct(it.get("naive_margin_pct", 0.0), decimals=2)
            true_m = _fmt_pct(it.get("true_landed_margin_pct", 0.0), decimals=2)
            illus = f"{int(it.get('margin_illusion_bps', 0) or 0)}bp"
            def_raw = it.get("price_required_to_defend_margin_usd")
            def_str = _fmt_usd(def_raw) if def_raw is not None else "n/a"
            lines.append(
                f"  {sku:<8} {prod:<18} {qty:>5} {fact_u:>8} {land_u:>8} "
                f"{mkup:>8} {naive:>8} {true_m:>8} {illus:>8} {def_str:>9}"
            )
            cite = _clean_single_line(it.get("citation") or "")
            cat = _clean_single_line(it.get("category") or "general")
            hs = _clean_single_line(it.get("hs_chapter") or "")
            tariff_s = _fmt_pct(it.get("tariff_pct", 0.0), decimals=1)
            lines.append(
                f"    Cat: {cat} ({hs}, {tariff_s} duty) | "
                f"Shared {_fmt_usd(it.get('allocated_shared_usd', 0.0))} | "
                f"Duty {_fmt_usd(it.get('duty_usd', 0.0))} | Evidence: {cite}"
            )

    if stress_tests:
        lines.extend(
            [
                "",
                "TARIFF MARGIN SHIELD STRESS TESTS",
                sep,
                (
                    f"  {'Scenario':<22} {'Duty $':>10} {'+Duty':>10} {'Landed $':>11} "
                    f"{'Markup%':>9} {'Margin%':>9} {'Drop':>8} {'<Tgt':>5} {'<0%':>4}"
                ),
                sep,
            ]
        )
        for st in stress_tests:
            lbl = _clean_single_line(st.get("label") or f"+{st.get('tariff_shock_pct', 0.0)}%")[:22]
            duty = _fmt_usd(st.get("total_duty_usd", 0.0))
            inc_duty = _fmt_usd(st.get("incremental_duty_usd", 0.0), signed=True)
            landed = _fmt_usd(st.get("total_landed_usd", 0.0))
            mkup = _fmt_pct(st.get("overall_hidden_markup_pct", 0.0), decimals=1)
            mgn = _fmt_pct(st.get("portfolio_margin_pct", 0.0), decimals=2)
            drop_val = int(st.get("margin_drop_bps", 0) or 0)
            drop = f"-{drop_val}bp" if drop_val > 0 else (f"+{abs(drop_val)}bp" if drop_val < 0 else "0bp")
            below = str(int(st.get("skus_below_target_margin", 0) or 0))
            under = str(int(st.get("skus_underwater", 0) or 0))
            lines.append(
                f"  {lbl:<22} {duty:>10} {inc_duty:>10} {landed:>11} "
                f"{mkup:>9} {mgn:>9} {drop:>8} {below:>5} {under:>4}"
            )

    if patch:
        lines.extend(["", f"COST CATALOG PATCH ({len(patch)} SKU(s) READY TO IMPORT)", sep])
        for norm_k, entry in patch.items():
            ent = _as_dict(entry)
            lines.append(
                f"  {norm_k:<24} factory {_fmt_usd(ent.get('factory_unit_cost', 0.0))} -> "
                f"landed {_fmt_usd(ent.get('unit_cost', 0.0))}  {_clean_single_line(ent.get('citation') or '')}"
            )

    lines.append(bar)
    return "\n".join(lines) + "\n"


def render_landed_cost_markdown(report: dict[str, Any]) -> str:
    """Render a PR/Slack/digest-ready Markdown report for landed-cost & tariff stress analysis."""
    rep = _as_dict(report)
    shop = _md_escape(rep.get("shop") or "our shop")
    shipment_id = _md_escape(rep.get("shipment_id") or "SHIP-001")
    schema = _md_escape(rep.get("schema_version") or LANDED_COST_SCHEMA_VERSION)
    basis = _md_escape(rep.get("allocation_basis") or "value")
    summary = _clean_single_line(rep.get("summary") or "")
    shared = _as_dict(rep.get("shared_cost_breakdown"))
    params = _as_dict(rep.get("parameters"))
    items = [it for it in (rep.get("items") or []) if isinstance(it, dict)]
    stress_tests = [st for st in (rep.get("tariff_stress_tests") or []) if isinstance(st, dict)]
    patch = _as_dict(rep.get("cost_catalog_patch"))

    verified = bool(rep.get("apportionment_verified", False))
    residual_cents = int(rep.get("apportionment_residual_cents", 0) or 0)
    proof_badge = (
        "VERIFIED (`0` cents residual)" if verified and residual_cents == 0 else f"RESIDUAL (`{residual_cents}` cents)"
    )

    lines: list[str] = [
        f"## Omni-One Landed-Cost & Tariff Margin Shield: {shop} (`{shipment_id}`)",
        "",
        f"> **{summary or f'Shipment {shipment_id} ({len(items)} SKU(s), basis={basis})'}**",
        "",
        (
            f"- **Schema**: `{schema}` | **Allocation Basis**: `{basis}` | "
            f"**Apportionment Proof**: {proof_badge}"
        ),
        (
            f"- **Shipment Totals**: Factory `{_fmt_usd(rep.get('total_factory_usd', 0.0))}` + "
            f"Shared `{_fmt_usd(rep.get('total_shared_costs_usd', 0.0))}` + "
            f"Duty `{_fmt_usd(rep.get('total_duty_usd', 0.0))}` = "
            f"**`{_fmt_usd(rep.get('total_landed_usd', 0.0))}`** "
            f"(`+{_fmt_pct(rep.get('overall_hidden_markup_pct', 0.0), decimals=2)}` hidden markup)"
        ),
        (
            f"- **Portfolio Margin Illusion**: `{_fmt_pct(rep.get('portfolio_naive_margin_pct', 0.0), decimals=2)}` naive -> "
            f"**`{_fmt_pct(rep.get('portfolio_true_landed_margin_pct', 0.0), decimals=2)}`** true landed "
            f"(`{int(rep.get('portfolio_margin_illusion_bps', 0) or 0)} bps` illusory margin; "
            f"target `{_fmt_pct(params.get('target_margin_pct', 50.0))}`, fee `{_fmt_pct(params.get('fee_rate_pct', 8.5))}`)"
        ),
    ]

    if shared:
        lines.append(
            f"- **Shared Cost Pool**: Freight `{_fmt_usd(shared.get('freight_usd', 0.0))}` | "
            f"Insurance `{_fmt_usd(shared.get('insurance_usd', 0.0))}` | "
            f"Brokerage `{_fmt_usd(shared.get('brokerage_usd', 0.0))}` | "
            f"Packaging `{_fmt_usd(shared.get('packaging_usd', 0.0))}` | "
            f"3PL Receiving `{_fmt_usd(shared.get('receiving_3pl_usd', 0.0))}`"
        )

    lines.extend(["", "### Per-SKU Landed Cost & Margin Illusion", ""])
    if not items:
        lines.append("_No shipment items provided._")
    else:
        lines.extend(
            [
                (
                    "| SKU | Product | Category (HS) | Qty | Factory/u | Shared | Duty | "
                    "Landed/u | Hidden Markup | Naive Margin | True Margin | Illusion (bps) | "
                    "Defend Price | Citation |"
                ),
                "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        for it in items:
            sku = _md_escape(it.get("sku") or "")
            prod = _md_escape(it.get("product") or "")
            cat = _md_escape(it.get("category") or "general")
            hs = _md_escape(it.get("hs_chapter") or "")
            qty = it.get("units", 0)
            fact_u = _fmt_usd(it.get("factory_unit_cost_usd", 0.0))
            sh_usd = _fmt_usd(it.get("allocated_shared_usd", 0.0))
            duty_usd = _fmt_usd(it.get("duty_usd", 0.0))
            land_u = _fmt_usd(it.get("true_landed_unit_cost_usd", 0.0))
            mkup = _fmt_pct(it.get("hidden_cost_markup_pct", 0.0), decimals=2)
            naive = _fmt_pct(it.get("naive_margin_pct", 0.0), decimals=2)
            true_m = _fmt_pct(it.get("true_landed_margin_pct", 0.0), decimals=2)
            illus = int(it.get("margin_illusion_bps", 0) or 0)
            def_raw = it.get("price_required_to_defend_margin_usd")
            def_str = _fmt_usd(def_raw) if def_raw is not None else "n/a"
            cite = _md_escape(it.get("citation") or "")
            lines.append(
                f"| `{sku}` | {prod} | `{cat}` ({hs}) | {qty} | {fact_u} | {sh_usd} | {duty_usd} | "
                f"**{land_u}** | +{mkup} | {naive} | **{true_m}** | `{illus}` | {def_str} | `{cite}` |"
            )

    if stress_tests:
        lines.extend(
            [
                "",
                "### Tariff Margin Shield Stress Tests",
                "",
                (
                    "| Scenario | Total Duty | Incremental Duty | Total Landed | Hidden Markup | "
                    "Portfolio Margin | Margin Drop (bps) | SKUs < Target | Underwater |"
                ),
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for st in stress_tests:
            lbl = _md_escape(st.get("label") or f"+{st.get('tariff_shock_pct', 0.0)}%")
            duty = _fmt_usd(st.get("total_duty_usd", 0.0))
            inc_duty = _fmt_usd(st.get("incremental_duty_usd", 0.0), signed=True)
            landed = _fmt_usd(st.get("total_landed_usd", 0.0))
            mkup = _fmt_pct(st.get("overall_hidden_markup_pct", 0.0), decimals=2)
            mgn = _fmt_pct(st.get("portfolio_margin_pct", 0.0), decimals=2)
            drop = int(st.get("margin_drop_bps", 0) or 0)
            drop_s = f"-{drop}" if drop > 0 else (f"+{abs(drop)}" if drop < 0 else "0")
            below = int(st.get("skus_below_target_margin", 0) or 0)
            under = int(st.get("skus_underwater", 0) or 0)
            lines.append(
                f"| {lbl} | {duty} | {inc_duty} | **{landed}** | +{mkup} | {mgn} | `{drop_s}` | {below} | {under} |"
            )

        # Show defended retail prices under the highest shock scenario when items exist.
        worst = max(stress_tests, key=lambda s: float(s.get("tariff_shock_pct", 0.0) or 0.0))
        worst_items = [wi for wi in (worst.get("items") or []) if isinstance(wi, dict)]
        if worst_items:
            worst_lbl = _md_escape(worst.get("label") or f"+{worst.get('tariff_shock_pct', 0.0)}%")
            lines.extend(
                [
                    "",
                    f"#### Price Defense Plan ({worst_lbl})",
                    "",
                    "| SKU | Product | Eff. Tariff | Shock Landed/u | Current Retail | Shock Margin | Price to Defend Target | Required Increase |",
                    "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
                ]
            )
            for wi in worst_items:
                sku = _md_escape(wi.get("sku") or "")
                prod = _md_escape(wi.get("product") or "")
                eff_t = _fmt_pct(wi.get("effective_tariff_pct", 0.0), decimals=1)
                land_u = _fmt_usd(wi.get("true_landed_unit_cost_usd", 0.0))
                curr_p = _fmt_usd(wi.get("current_retail_price_usd", 0.0))
                s_mgn = _fmt_pct(wi.get("true_landed_margin_pct", 0.0), decimals=2)
                def_raw = wi.get("price_required_to_defend_margin_usd")
                def_s = _fmt_usd(def_raw) if def_raw is not None else "n/a"
                inc_raw = wi.get("price_increase_required_usd")
                inc_pct = wi.get("price_increase_required_pct")
                if inc_raw is not None and inc_pct is not None:
                    inc_s = f"{_fmt_usd(inc_raw, signed=True)} ({_fmt_pct(inc_pct, signed=True)})"
                elif inc_raw is not None:
                    inc_s = _fmt_usd(inc_raw, signed=True)
                else:
                    inc_s = "n/a"
                lines.append(
                    f"| `{sku}` | {prod} | {eff_t} | {land_u} | {curr_p} | {s_mgn} | **{def_s}** | {inc_s} |"
                )

    if patch:
        lines.extend(
            [
                "",
                "### Ready-to-Import Cost Catalog Patch",
                "",
                "| Normalized Key | Factory Unit Cost | True Landed Unit Cost | Shipment | Citation |",
                "| --- | ---: | ---: | --- | --- |",
            ]
        )
        for norm_k, entry in patch.items():
            ent = _as_dict(entry)
            lines.append(
                f"| `{_md_escape(norm_k)}` | {_fmt_usd(ent.get('factory_unit_cost', 0.0))} | "
                f"**{_fmt_usd(ent.get('unit_cost', 0.0))}** | "
                f"`{_md_escape(ent.get('shipment_id') or shipment_id)}` | "
                f"`{_md_escape(ent.get('citation') or '')}` |"
            )

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "LANDED_COST_SCHEMA_VERSION",
    "SUPPORTED_ALLOCATION_BASES",
    "DEFAULT_TARIFF_SCHEDULES",
    "apportion_cents",
    "compute_landed_costs",
    "make_demo_landed_shipment",
    "render_landed_cost_terminal",
    "render_landed_cost_markdown",
]
