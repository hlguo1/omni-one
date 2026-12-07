"""
Parcel Carrier Invoice, Dimensional-Weight (DIM) & Guaranteed Service Refund (GSR) Auditor (`shipping-1.0`).
=============================================================================================================
Pure deterministic, stdlib-only, offline, $0, exact-`Decimal` integer-cent parcel
invoice auditor that uncovers silent UPS, FedEx, USPS, and DHL overcharges:
  - Guaranteed Service Refund (GSR) late-delivered Express parcels (100% refundable)
  - Duplicate billed tracking lines (100% refundable)
  - Erroneous accessorial surcharges (e.g., commercial address billed Residential
    Delivery Surcharge, erroneous Address Correction Fees)
  - Oversized carton Dimensional-Weight (DIM) traps (`ceil(L * W * H / dim_divisor)`
    far exceeding `ceil(actual_weight_lbs)`)
  - Carrier rate-shopping overpays (e.g., sub-2 lb parcels shipped via UPS/FedEx
    Ground instead of USPS Ground Advantage)

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent arithmetic (`ROUND_HALF_UP` for currency)
  and exact `ROUND_CEILING` / rational ceiling DIM-weight math (`ceil(L * W * H / dim_divisor)`):
  zero IEEE-754 floating-point drift.
- Non-double-counted recovery bound: for every shipment,
    `claimable_refund_cents <= billed_cents`
    `optimization_savings_cents <= billed_cents - claimable_refund_cents`
    `claimable_refund_cents + optimization_savings_cents <= billed_cents`
  Choosing at most one recurring lever (`max(dim_savings, rate_savings)`) on the
  post-refund net spend ensures total recoverable NEVER exceeds billed shipping.
- Exact mathematical conservation asserted before return (`0c` drift):
    - `sum(s["billed_cents"]) == total_billed_cents`
    - `sum(s["claimable_refund_cents"]) == total_claimable_refund_cents`
    - `sum(s["optimization_savings_cents"]) == total_optimization_savings_cents`
    - `total_recoverable_cents == total_claimable_refund_cents + total_optimization_savings_cents`
    - `sum(c["billed_cents"] for c in by_carrier) == total_billed_cents`
    (`shipping_conservation_verified: True`, `shipping_conservation_residual_cents: 0`)
- Pure sidecar: NEVER mutates caller `shipments` lists, wrapper dicts, shipment row
  dicts, or rendered `report` dicts.
- Strict input validation: rejects `NaN`, `Inf`, `bool`, negative weights/dims/costs/
  late minutes, `dim_divisor <= 0`, and malformed container or row types.
- Zero third-party dependencies (Python stdlib only), zero LLM arithmetic, offline, $0,
  Python 3.10-3.12 compatible.
"""
from __future__ import annotations

import math
import random
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal, InvalidOperation
from fractions import Fraction
from typing import Any

SHIPPING_SCHEMA_VERSION = "shipping-1.0"

DEFAULT_DIM_DIVISOR = 139

SUPPORTED_CARRIERS: tuple[str, ...] = ("UPS", "FedEx", "USPS", "DHL")

SHIPPING_ISSUE_CATEGORIES: tuple[str, ...] = (
    "DUPLICATE_CHARGE",
    "GSR_LATE_DELIVERY",
    "SURCHARGE_DISPUTE",
    "DIM_WEIGHT_TRAP",
    "RATE_SHOP_OVERPAY",
    "OPTIMAL",
)

SHIPPING_AUDIT_STATUSES: tuple[str, ...] = (
    "NO_DATA",
    "RECOVERY_ALERT",
    "OPTIMIZATION_AVAILABLE",
    "OPTIMAL",
)

_CARRIER_CANONICAL_MAP: dict[str, str] = {
    "ups": "UPS",
    "united parcel service": "UPS",
    "fedex": "FedEx",
    "fed ex": "FedEx",
    "federal express": "FedEx",
    "usps": "USPS",
    "united states postal service": "USPS",
    "dhl": "DHL",
    "dhl express": "DHL",
    "dhl ecommerce": "DHL",
}

_CARRIER_CLAIM_WINDOWS: dict[str, dict[str, tuple[int, str]]] = {
    "UPS": {
        "GSR_LATE_DELIVERY": (
            15,
            "File within 15 calendar days of scheduled delivery via UPS Billing Center (Guaranteed Service Refund).",
        ),
        "DUPLICATE_CHARGE": (
            180,
            "File within 180 calendar days of invoice date via UPS Billing Center (Duplicate Invoice Dispute).",
        ),
        "SURCHARGE_DISPUTE": (
            180,
            "File within 180 calendar days of invoice date via UPS Billing Center (Accessorial Charge Dispute).",
        ),
    },
    "FedEx": {
        "GSR_LATE_DELIVERY": (
            15,
            "File within 15 calendar days of invoice date via FedEx Billing Online (Money-Back Guarantee).",
        ),
        "DUPLICATE_CHARGE": (
            60,
            "File within 60 calendar days of invoice date via FedEx Billing Online (Duplicate Billing Adjustment).",
        ),
        "SURCHARGE_DISPUTE": (
            60,
            "File within 60 calendar days of invoice date via FedEx Billing Online (Surcharge Dispute).",
        ),
    },
    "USPS": {
        "GSR_LATE_DELIVERY": (
            30,
            "File within 30 calendar days of mailing date via USPS Priority Mail Express Refund Portal (PS Form 3533).",
        ),
        "DUPLICATE_CHARGE": (
            60,
            "File within 60 calendar days of postage purchase via USPS APV / Postage Refund Request.",
        ),
        "SURCHARGE_DISPUTE": (
            60,
            "File within 60 calendar days of APV adjustment via USPS Automated Package Verification Dispute.",
        ),
    },
    "DHL": {
        "GSR_LATE_DELIVERY": (
            14,
            "File within 14 calendar days of scheduled delivery via DHL MyBill / Express Service Guarantee Claim.",
        ),
        "DUPLICATE_CHARGE": (
            30,
            "File within 30 calendar days of invoice date via DHL MyBill Billing Dispute.",
        ),
        "SURCHARGE_DISPUTE": (
            30,
            "File within 30 calendar days of invoice date via DHL MyBill Surcharge Adjustment.",
        ),
    },
}

_DEFAULT_CLAIM_WINDOWS: dict[str, tuple[int, str]] = {
    "GSR_LATE_DELIVERY": (
        15,
        "File within 15 calendar days of scheduled delivery under carrier Guaranteed Service Refund terms.",
    ),
    "DUPLICATE_CHARGE": (
        60,
        "File within 60 calendar days of invoice date with carrier billing support for duplicate tracking line credit.",
    ),
    "SURCHARGE_DISPUTE": (
        60,
        "File within 60 calendar days of invoice date with carrier billing support for erroneous surcharge credit.",
    ),
}

_ZERO = Decimal(0)
_ONE = Decimal(1)
_CENT = Decimal("0.01")
_TENTH = Decimal("0.1")
_HUNDRED = Decimal(100)


# ---------------------------------------------------------------------------
# Exact Decimal, Validation & Formatting Helpers
# ---------------------------------------------------------------------------


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _int_field(mapping: dict[str, Any], key: str, default: int = 0) -> int:
    raw = mapping.get(key)
    if raw is None or isinstance(raw, bool):
        return default
    try:
        return int(raw)
    except (TypeError, ValueError):
        return default


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _normalize_carrier(raw: Any) -> str:
    cleaned = _clean_single_line(raw)
    if not cleaned:
        return "UNKNOWN"
    return _CARRIER_CANONICAL_MAP.get(cleaned.lower(), cleaned)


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

    if not dec.is_finite():
        raise ValueError(f"{name} must be finite, got {value!r}")
    return dec


def _parse_nonneg_decimal(value: Any, name: str) -> Decimal:
    dec = _parse_strict_decimal(value, name)
    if dec < _ZERO:
        raise ValueError(f"{name} must be >= 0, got {value!r}")
    return dec


def _parse_nonneg_int(value: Any, name: str) -> int:
    dec = _parse_nonneg_decimal(value, name)
    if dec != dec.to_integral_value():
        raise ValueError(f"{name} must be a non-negative integer, got {value!r}")
    return int(dec)


def _parse_strict_positive_int(value: Any, name: str) -> int:
    """Strictly parse a Python `int > 0`, rejecting bools, floats, strings, and <= 0."""
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be an integer > 0, got {value!r}")
    return value


def _parse_strict_bool(value: Any, name: str, *, default: bool = False) -> bool:
    if value is None:
        return default
    if not isinstance(value, bool):
        raise ValueError(f"{name} must be a bool, got {value!r}")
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


def _ceil_decimal(value: Decimal) -> int:
    """Compute exact integer ceiling of a finite non-negative `Decimal` using `ROUND_CEILING`."""
    if value <= _ZERO:
        return 0
    return int(value.to_integral_value(rounding=ROUND_CEILING))


def _ceil_div_exact(numerator: Decimal, divisor: int) -> int:
    """Compute exact `ceil(numerator / divisor)` with infinite rational precision.

    Matches `ROUND_CEILING` on exact `Decimal` quotients without 28-digit truncation drift.
    """
    if numerator <= _ZERO:
        return 0
    frac = Fraction(numerator) / Fraction(divisor)
    return (frac.numerator + frac.denominator - 1) // frac.denominator


def _cents_to_usd(cents: int) -> float:
    if cents == 0:
        return 0.0
    return float(Decimal(cents) / _HUNDRED)


def _dec_to_float(value: Decimal, quant: Decimal = _CENT) -> float:
    q = value.quantize(quant, rounding=ROUND_HALF_UP)
    return 0.0 if q == _ZERO else float(q)


def _pct_from_cents(num_cents: int, denom_cents: int) -> float:
    if denom_cents <= 0:
        return 0.0
    pct = (Decimal(num_cents) * _HUNDRED / Decimal(denom_cents)).quantize(
        _CENT,
        rounding=ROUND_HALF_UP,
    )
    return 0.0 if pct == _ZERO else float(pct)


def _fmt_usd(value: Decimal | float | int, *, signed: bool = False) -> str:
    cents = _to_cents(_to_decimal_safe(value))
    abs_val = abs(Decimal(cents)) / _HUNDRED
    if signed:
        prefix = "+" if cents >= 0 else "-"
        return f"{prefix}${abs_val:,.2f}"
    prefix = "-" if cents < 0 else ""
    return f"{prefix}${abs_val:,.2f}"


def _fmt_pct(value: Decimal | float | int, *, signed: bool = False, decimals: int = 2) -> str:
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


def _fmt_dim_num(value: Decimal) -> str:
    if value == value.to_integral_value():
        return str(int(value))
    norm = value.normalize()
    return format(norm, "f")


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for item in items:
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _claim_window_for(carrier: str, claim_type: str) -> tuple[int, str]:
    carrier_map = _CARRIER_CLAIM_WINDOWS.get(carrier)
    if carrier_map and claim_type in carrier_map:
        return carrier_map[claim_type]
    return _DEFAULT_CLAIM_WINDOWS.get(
        claim_type,
        (30, "File within 30 calendar days of invoice date with carrier billing support."),
    )


def _extract_shipments_container(
    shipments: list[dict[str, Any]] | tuple[dict[str, Any], ...] | dict[str, Any],
) -> tuple[str, list[Any]]:
    """Extract `(inferred_shop, raw_shipment_list)` without mutating caller inputs."""
    if isinstance(shipments, dict):
        inferred_shop = _clean_single_line(shipments.get("shop") or "")
        raw_obj: Any = None
        source_key = "shipments"
        if "shipments" in shipments and shipments.get("shipments") is not None:
            raw_obj = shipments.get("shipments")
            source_key = "shipments"
        elif "invoices" in shipments and shipments.get("invoices") is not None:
            raw_obj = shipments.get("invoices")
            source_key = "invoices"

        if raw_obj is None:
            return inferred_shop, []
        if isinstance(raw_obj, (list, tuple)):
            return inferred_shop, list(raw_obj)
        raise ValueError(
            f"shipments['{source_key}'] must be a list of dicts, got {type(raw_obj).__name__}"
        )

    if isinstance(shipments, (list, tuple)):
        rows = list(shipments)
        inferred_shop = ""
        for item in rows:
            if isinstance(item, dict):
                cand = _clean_single_line(item.get("shop") or "")
                if cand:
                    inferred_shop = cand
                    break
        return inferred_shop, rows

    raise ValueError(
        "shipments must be a list of shipment dicts or a wrapper dict with "
        f"'shipments'/'invoices', got {type(shipments).__name__}"
    )


# ---------------------------------------------------------------------------
# Deterministic Golden Demo Shipping Invoice Generator
# ---------------------------------------------------------------------------


def make_demo_shipping_invoices(
    seed: int = 42,
    shop: str = "our shop",
) -> list[dict[str, Any]]:
    """Build a deterministic 16-shipment carrier invoice batch across UPS, FedEx, USPS, and DHL.

    Showcases all 6 audit categories:
      - 2 late-delivered Guaranteed Express parcels (`GSR_LATE_DELIVERY`, 100% refundable)
      - 1 duplicate billed tracking line (`DUPLICATE_CHARGE`, 100% refundable)
      - 2 erroneous accessorial surcharges (`SURCHARGE_DISPUTE`)
      - 3 oversized box DIM-weight traps (`DIM_WEIGHT_TRAP`, including `18x14x6` = 11 lb DIM vs 2 lb actual)
      - 2 carrier rate-shopping overpays (`RATE_SHOP_OVERPAY`, including <2 lb UPS $11.80 vs USPS $5.40)
      - 6 clean optimal shipments (`OPTIMAL`, including an on-time USPS Priority Mail Express parcel)

    Every row carries a verbatim `[ship:row]` citation.
    """
    resolved_shop = _clean_single_line(shop) or "our shop"
    rng = random.Random(seed)

    base_specs: list[dict[str, Any]] = [
        # --- 2 GSR_LATE_DELIVERY (Guaranteed Express delivered late -> 100% refundable) ---
        {
            "shipment_id": "SHP-1001",
            "tracking_number": "1Z999AA10123456784",
            "carrier": "UPS",
            "service": "UPS Next Day Air",
            "actual_weight_lbs": Decimal("3.2"),
            "length_in": Decimal("12"),
            "width_in": Decimal("9"),
            "height_in": Decimal("5"),
            "billed_usd": Decimal("48.50"),
            "is_guaranteed_service": True,
            "delivered_late_minutes": 95,
            "is_duplicate_charge": False,
            "disputed_surcharge_usd": Decimal("0.00"),
            "disputed_surcharge_reason": "",
            "rightsized_cost_usd": None,
            "optimal_alt_carrier": "",
            "optimal_alt_cost_usd": None,
        },
        {
            "shipment_id": "SHP-1002",
            "tracking_number": "794644790138",
            "carrier": "FedEx",
            "service": "FedEx Priority Overnight",
            "actual_weight_lbs": Decimal("2.5"),
            "length_in": Decimal("10"),
            "width_in": Decimal("8"),
            "height_in": Decimal("5"),
            "billed_usd": Decimal("54.20"),
            "is_guaranteed_service": True,
            "delivered_late_minutes": 142,
            "is_duplicate_charge": False,
            "disputed_surcharge_usd": Decimal("0.00"),
            "disputed_surcharge_reason": "",
            "rightsized_cost_usd": None,
            "optimal_alt_carrier": "",
            "optimal_alt_cost_usd": None,
        },
        # --- 1 DUPLICATE_CHARGE (Duplicate billed tracking line -> 100% refundable) ---
        {
            "shipment_id": "SHP-1003",
            "tracking_number": "1Z999AA10987654321",
            "carrier": "UPS",
            "service": "UPS Ground",
            "actual_weight_lbs": Decimal("6.4"),
            "length_in": Decimal("14"),
            "width_in": Decimal("10"),
            "height_in": Decimal("6"),
            "billed_usd": Decimal("18.75"),
            "is_guaranteed_service": False,
            "delivered_late_minutes": 0,
            "is_duplicate_charge": True,
            "disputed_surcharge_usd": Decimal("0.00"),
            "disputed_surcharge_reason": "",
            "rightsized_cost_usd": None,
            "optimal_alt_carrier": "",
            "optimal_alt_cost_usd": None,
        },
        # --- 2 SURCHARGE_DISPUTE (Erroneous accessorial surcharges) ---
        {
            "shipment_id": "SHP-1004",
            "tracking_number": "1Z999AA10445566772",
            "carrier": "UPS",
            "service": "UPS Ground",
            "actual_weight_lbs": Decimal("8.0"),
            "length_in": Decimal("14"),
            "width_in": Decimal("12"),
            "height_in": Decimal("6"),
            "billed_usd": Decimal("24.60"),
            "is_guaranteed_service": False,
            "delivered_late_minutes": 0,
            "is_duplicate_charge": False,
            "disputed_surcharge_usd": Decimal("5.65"),
            "disputed_surcharge_reason": "Commercial warehouse wrongly billed Residential Delivery Surcharge",
            "rightsized_cost_usd": None,
            "optimal_alt_carrier": "",
            "optimal_alt_cost_usd": None,
        },
        {
            "shipment_id": "SHP-1005",
            "tracking_number": "794644881204",
            "carrier": "FedEx",
            "service": "FedEx Ground",
            "actual_weight_lbs": Decimal("9.5"),
            "length_in": Decimal("15"),
            "width_in": Decimal("11"),
            "height_in": Decimal("8"),
            "billed_usd": Decimal("39.40"),
            "is_guaranteed_service": False,
            "delivered_late_minutes": 0,
            "is_duplicate_charge": False,
            "disputed_surcharge_usd": Decimal("22.50"),
            "disputed_surcharge_reason": "Erroneous Address Correction Fee on CASS-verified commercial address",
            "rightsized_cost_usd": None,
            "optimal_alt_carrier": "",
            "optimal_alt_cost_usd": None,
        },
        # --- 3 DIM_WEIGHT_TRAP (Oversized box DIM weight far exceeding actual weight) ---
        {
            "shipment_id": "SHP-1006",
            "tracking_number": "1Z999AA10556677889",
            "carrier": "UPS",
            "service": "UPS Ground",
            "actual_weight_lbs": Decimal("2.0"),
            "length_in": Decimal("18"),
            "width_in": Decimal("14"),
            "height_in": Decimal("6"),
            "billed_usd": Decimal("19.45"),
            "is_guaranteed_service": False,
            "delivered_late_minutes": 0,
            "is_duplicate_charge": False,
            "disputed_surcharge_usd": Decimal("0.00"),
            "disputed_surcharge_reason": "",
            "rightsized_cost_usd": Decimal("11.20"),
            "optimal_alt_carrier": "",
            "optimal_alt_cost_usd": None,
        },
        {
            "shipment_id": "SHP-1007",
            "tracking_number": "794644992311",
            "carrier": "FedEx",
            "service": "FedEx Home Delivery",
            "actual_weight_lbs": Decimal("1.8"),
            "length_in": Decimal("16"),
            "width_in": Decimal("12"),
            "height_in": Decimal("8"),
            "billed_usd": Decimal("21.90"),
            "is_guaranteed_service": False,
            "delivered_late_minutes": 0,
            "is_duplicate_charge": False,
            "disputed_surcharge_usd": Decimal("0.00"),
            "disputed_surcharge_reason": "",
            "rightsized_cost_usd": Decimal("11.65"),
            "optimal_alt_carrier": "",
            "optimal_alt_cost_usd": None,
        },
        {
            "shipment_id": "SHP-1008",
            "tracking_number": "4829103847",
            "carrier": "DHL",
            "service": "DHL Express Worldwide",
            "actual_weight_lbs": Decimal("3.0"),
            "length_in": Decimal("20"),
            "width_in": Decimal("14"),
            "height_in": Decimal("8"),
            "billed_usd": Decimal("68.00"),
            "is_guaranteed_service": False,
            "delivered_late_minutes": 0,
            "is_duplicate_charge": False,
            "disputed_surcharge_usd": Decimal("0.00"),
            "disputed_surcharge_reason": "",
            "rightsized_cost_usd": Decimal("44.50"),
            "optimal_alt_carrier": "",
            "optimal_alt_cost_usd": None,
        },
        # --- 2 RATE_SHOP_OVERPAY (Sub-2 lb parcels overpaying vs USPS Ground Advantage) ---
        {
            "shipment_id": "SHP-1009",
            "tracking_number": "1Z999AA10667788991",
            "carrier": "UPS",
            "service": "UPS Ground",
            "actual_weight_lbs": Decimal("1.4"),
            "length_in": Decimal("9"),
            "width_in": Decimal("6"),
            "height_in": Decimal("4"),
            "billed_usd": Decimal("11.80"),
            "is_guaranteed_service": False,
            "delivered_late_minutes": 0,
            "is_duplicate_charge": False,
            "disputed_surcharge_usd": Decimal("0.00"),
            "disputed_surcharge_reason": "",
            "rightsized_cost_usd": None,
            "optimal_alt_carrier": "USPS",
            "optimal_alt_cost_usd": Decimal("5.40"),
        },
        {
            "shipment_id": "SHP-1010",
            "tracking_number": "794644771905",
            "carrier": "FedEx",
            "service": "FedEx Home Delivery",
            "actual_weight_lbs": Decimal("1.2"),
            "length_in": Decimal("10"),
            "width_in": Decimal("7"),
            "height_in": Decimal("3"),
            "billed_usd": Decimal("12.95"),
            "is_guaranteed_service": False,
            "delivered_late_minutes": 0,
            "is_duplicate_charge": False,
            "disputed_surcharge_usd": Decimal("0.00"),
            "disputed_surcharge_reason": "",
            "rightsized_cost_usd": None,
            "optimal_alt_carrier": "USPS",
            "optimal_alt_cost_usd": Decimal("5.85"),
        },
        # --- 6 OPTIMAL (Clean, well-packaged, rate-optimal parcels across all 4 carriers) ---
        {
            "shipment_id": "SHP-1011",
            "tracking_number": "9400111899223344556601",
            "carrier": "USPS",
            "service": "USPS Ground Advantage",
            "actual_weight_lbs": Decimal("1.2"),
            "length_in": Decimal("9"),
            "width_in": Decimal("6"),
            "height_in": Decimal("3"),
            "billed_usd": Decimal("5.25"),
            "is_guaranteed_service": False,
            "delivered_late_minutes": 0,
            "is_duplicate_charge": False,
            "disputed_surcharge_usd": Decimal("0.00"),
            "disputed_surcharge_reason": "",
            "rightsized_cost_usd": None,
            "optimal_alt_carrier": "",
            "optimal_alt_cost_usd": None,
        },
        {
            "shipment_id": "SHP-1012",
            "tracking_number": "9405511899223344556602",
            "carrier": "USPS",
            "service": "USPS Priority Mail",
            "actual_weight_lbs": Decimal("4.0"),
            "length_in": Decimal("11"),
            "width_in": Decimal("8.5"),
            "height_in": Decimal("5.5"),
            "billed_usd": Decimal("10.40"),
            "is_guaranteed_service": False,
            "delivered_late_minutes": 0,
            "is_duplicate_charge": False,
            "disputed_surcharge_usd": Decimal("0.00"),
            "disputed_surcharge_reason": "",
            "rightsized_cost_usd": None,
            "optimal_alt_carrier": "",
            "optimal_alt_cost_usd": None,
        },
        {
            "shipment_id": "SHP-1013",
            "tracking_number": "1Z999AA10778899003",
            "carrier": "UPS",
            "service": "UPS Ground",
            "actual_weight_lbs": Decimal("18.5"),
            "length_in": Decimal("16"),
            "width_in": Decimal("12"),
            "height_in": Decimal("12"),
            "billed_usd": Decimal("32.80"),
            "is_guaranteed_service": False,
            "delivered_late_minutes": 0,
            "is_duplicate_charge": False,
            "disputed_surcharge_usd": Decimal("0.00"),
            "disputed_surcharge_reason": "",
            "rightsized_cost_usd": None,
            "optimal_alt_carrier": "",
            "optimal_alt_cost_usd": None,
        },
        {
            "shipment_id": "SHP-1014",
            "tracking_number": "794644660182",
            "carrier": "FedEx",
            "service": "FedEx Ground",
            "actual_weight_lbs": Decimal("24.0"),
            "length_in": Decimal("18"),
            "width_in": Decimal("14"),
            "height_in": Decimal("12"),
            "billed_usd": Decimal("41.50"),
            "is_guaranteed_service": False,
            "delivered_late_minutes": 0,
            "is_duplicate_charge": False,
            "disputed_surcharge_usd": Decimal("0.00"),
            "disputed_surcharge_reason": "",
            "rightsized_cost_usd": None,
            "optimal_alt_carrier": "",
            "optimal_alt_cost_usd": None,
        },
        {
            "shipment_id": "SHP-1015",
            "tracking_number": "4829109921",
            "carrier": "DHL",
            "service": "DHL Express Worldwide",
            "actual_weight_lbs": Decimal("15.0"),
            "length_in": Decimal("16"),
            "width_in": Decimal("12"),
            "height_in": Decimal("10"),
            "billed_usd": Decimal("96.40"),
            "is_guaranteed_service": False,
            "delivered_late_minutes": 0,
            "is_duplicate_charge": False,
            "disputed_surcharge_usd": Decimal("0.00"),
            "disputed_surcharge_reason": "",
            "rightsized_cost_usd": None,
            "optimal_alt_carrier": "",
            "optimal_alt_cost_usd": None,
        },
        {
            "shipment_id": "SHP-1016",
            "tracking_number": "9470111899223344556606",
            "carrier": "USPS",
            "service": "USPS Priority Mail Express",
            "actual_weight_lbs": Decimal("2.0"),
            "length_in": Decimal("9"),
            "width_in": Decimal("7"),
            "height_in": Decimal("4"),
            "billed_usd": Decimal("31.10"),
            "is_guaranteed_service": True,
            "delivered_late_minutes": 0,
            "is_duplicate_charge": False,
            "disputed_surcharge_usd": Decimal("0.00"),
            "disputed_surcharge_reason": "",
            "rightsized_cost_usd": None,
            "optimal_alt_carrier": "",
            "optimal_alt_cost_usd": None,
        },
    ]

    rows: list[dict[str, Any]] = []
    for row_idx, spec in enumerate(base_specs, 1):
        billed_dec: Decimal = spec["billed_usd"]
        surcharge_dec: Decimal = spec["disputed_surcharge_usd"]
        rightsized_dec: Decimal | None = spec["rightsized_cost_usd"]
        alt_cost_dec: Decimal | None = spec["optimal_alt_cost_usd"]
        late_mins = int(spec["delivered_late_minutes"])

        if seed != 42:
            # Deterministic bounded cost variation preserving every shipment's exact category.
            factor = Decimal(rng.randint(92, 108)) / _HUNDRED
            billed_dec = max(Decimal("1.00"), _quantize_cent(billed_dec * factor))
            if surcharge_dec > _ZERO:
                surcharge_dec = min(
                    billed_dec - Decimal("0.50"),
                    max(Decimal("1.00"), _quantize_cent(surcharge_dec * factor)),
                )
            if rightsized_dec is not None:
                rightsized_dec = min(
                    billed_dec - Decimal("1.00"),
                    max(Decimal("1.00"), _quantize_cent(rightsized_dec * factor)),
                )
            if alt_cost_dec is not None:
                alt_cost_dec = min(
                    billed_dec - Decimal("1.00"),
                    max(Decimal("1.00"), _quantize_cent(alt_cost_dec * factor)),
                )
            if late_mins > 0:
                late_mins = max(15, late_mins + rng.randint(-20, 45))

        rows.append(
            {
                "shipment_id": str(spec["shipment_id"]),
                "tracking_number": str(spec["tracking_number"]),
                "carrier": str(spec["carrier"]),
                "service": str(spec["service"]),
                "actual_weight_lbs": float(spec["actual_weight_lbs"]),
                "length_in": float(spec["length_in"]),
                "width_in": float(spec["width_in"]),
                "height_in": float(spec["height_in"]),
                "billed_usd": float(billed_dec),
                "is_guaranteed_service": bool(spec["is_guaranteed_service"]),
                "delivered_late_minutes": late_mins,
                "is_duplicate_charge": bool(spec["is_duplicate_charge"]),
                "disputed_surcharge_usd": float(surcharge_dec),
                "disputed_surcharge_reason": str(spec["disputed_surcharge_reason"]),
                "rightsized_cost_usd": float(rightsized_dec) if rightsized_dec is not None else None,
                "optimal_alt_carrier": str(spec["optimal_alt_carrier"]),
                "optimal_alt_cost_usd": float(alt_cost_dec) if alt_cost_dec is not None else None,
                "shop": resolved_shop,
                "citation": f"[ship:{row_idx}]",
            }
        )
    return rows


# ---------------------------------------------------------------------------
# Public API: audit_shipping_invoices
# ---------------------------------------------------------------------------


def audit_shipping_invoices(
    shipments: list[dict[str, Any]] | dict[str, Any],
    *,
    dim_divisor: int = DEFAULT_DIM_DIVISOR,
    shop: str = "our shop",
) -> dict[str, Any]:
    """Audit parcel carrier invoices for GSR late deliveries, duplicates, surcharges, DIM traps & rate-shop overpays.

    Accepts a `list[dict]` of shipments or a wrapper `dict` with `"shipments"` / `"invoices"`.
    Pure deterministic sidecar: NEVER mutates caller inputs. Asserts exact integer-cent
    conservation (`0c` drift) and non-double-counted recovery bounds (`recoverable <= billed`)
    before returning.
    """
    # 1. Strict parameter validation
    resolved_dim_divisor = _parse_strict_positive_int(dim_divisor, "dim_divisor")
    inferred_shop, raw_shipments = _extract_shipments_container(shipments)

    clean_shop_arg = _clean_single_line(shop)
    if clean_shop_arg and clean_shop_arg != "our shop":
        resolved_shop = clean_shop_arg
    elif inferred_shop:
        resolved_shop = inferred_shop
    else:
        resolved_shop = clean_shop_arg or "our shop"

    parameters: dict[str, Any] = {
        "dim_divisor": resolved_dim_divisor,
    }

    # 2. Graceful NO_DATA handling when no shipments exist
    if len(raw_shipments) == 0:
        empty_by_category: dict[str, dict[str, Any]] = {
            cat: {
                "count": 0,
                "billed_cents": 0,
                "billed_usd": 0.0,
                "claimable_refund_cents": 0,
                "claimable_refund_usd": 0.0,
                "optimization_savings_cents": 0,
                "optimization_savings_usd": 0.0,
                "recoverable_cents": 0,
                "recoverable_usd": 0.0,
            }
            for cat in SHIPPING_ISSUE_CATEGORIES
        }
        empty_summary = (
            f"NO_DATA for {resolved_shop} — 0 parcel shipments provided "
            f"(DIM divisor={resolved_dim_divisor})."
        )
        return {
            "schema_version": SHIPPING_SCHEMA_VERSION,
            "shop": resolved_shop,
            "status": "NO_DATA",
            "dim_divisor": resolved_dim_divisor,
            "parameters": parameters,
            "shipment_count": 0,
            "carrier_count": 0,
            "total_billed_cents": 0,
            "total_billed_usd": 0.0,
            "total_claimable_refund_cents": 0,
            "total_claimable_refund_usd": 0.0,
            "total_optimization_savings_cents": 0,
            "total_optimization_savings_usd": 0.0,
            "total_recoverable_cents": 0,
            "total_recoverable_usd": 0.0,
            "net_optimized_spend_cents": 0,
            "net_optimized_spend_usd": 0.0,
            "effective_recovery_pct": 0.0,
            "claim_ticket_count": 0,
            "packaging_rate_action_count": 0,
            "dim_trapped_count": 0,
            "dim_trap_action_count": 0,
            "rate_shop_action_count": 0,
            "optimal_shipment_count": 0,
            "total_dim_penalty_lbs": 0,
            "shipping_conservation_verified": True,
            "shipping_conservation_residual_cents": 0,
            "by_issue_category": empty_by_category,
            "by_carrier": [],
            "carrier_claim_tickets": [],
            "packaging_rate_actions": [],
            "audited_shipments": [],
            "citations": [],
            "summary": empty_summary,
            "deterministic": True,
            "offline": True,
            "free": True,
        }

    # 3. Parse, validate, and audit every shipment with exact Decimal & integer-cent math
    audited_shipments: list[dict[str, Any]] = []
    carrier_claim_tickets: list[dict[str, Any]] = []
    packaging_rate_actions: list[dict[str, Any]] = []
    carrier_accum: dict[str, dict[str, Any]] = {}
    category_accum: dict[str, dict[str, int]] = {
        cat: {
            "count": 0,
            "billed_cents": 0,
            "claimable_refund_cents": 0,
            "optimization_savings_cents": 0,
            "recoverable_cents": 0,
        }
        for cat in SHIPPING_ISSUE_CATEGORIES
    }

    total_billed_cents = 0
    total_claimable_refund_cents = 0
    total_optimization_savings_cents = 0
    total_recoverable_cents = 0
    total_dim_trapped_count = 0
    total_dim_penalty_lbs = 0
    dim_trap_action_count = 0
    rate_shop_action_count = 0
    optimal_shipment_count = 0

    for idx, raw_ship in enumerate(raw_shipments):
        if not isinstance(raw_ship, dict):
            raise ValueError(f"shipments[{idx}] must be a dict, got {type(raw_ship).__name__}")

        raw_sid = _clean_single_line(raw_ship.get("shipment_id") or "")
        shipment_id = raw_sid or f"SHP-{idx + 1:04d}"

        raw_trk = _clean_single_line(raw_ship.get("tracking_number") or "")
        tracking_number = raw_trk or f"TRK-{idx + 1:06d}"

        carrier = _normalize_carrier(raw_ship.get("carrier"))
        service = _clean_single_line(raw_ship.get("service") or "") or "Standard"

        # Weights & dimensions (non-negative finite Decimals)
        raw_actual_wt = raw_ship.get("actual_weight_lbs")
        actual_weight_dec = (
            _ZERO
            if raw_actual_wt is None
            else _parse_nonneg_decimal(raw_actual_wt, f"shipments[{idx}].actual_weight_lbs")
        )
        raw_len = raw_ship.get("length_in")
        length_dec = (
            _ZERO
            if raw_len is None
            else _parse_nonneg_decimal(raw_len, f"shipments[{idx}].length_in")
        )
        raw_wid = raw_ship.get("width_in")
        width_dec = (
            _ZERO
            if raw_wid is None
            else _parse_nonneg_decimal(raw_wid, f"shipments[{idx}].width_in")
        )
        raw_hgt = raw_ship.get("height_in")
        height_dec = (
            _ZERO
            if raw_hgt is None
            else _parse_nonneg_decimal(raw_hgt, f"shipments[{idx}].height_in")
        )

        # Billed shipping amount (required)
        if "billed_usd" in raw_ship:
            billed_cents = _to_cents(
                _parse_nonneg_decimal(raw_ship.get("billed_usd"), f"shipments[{idx}].billed_usd")
            )
        elif "billed_cents" in raw_ship:
            billed_cents = _parse_nonneg_int(
                raw_ship.get("billed_cents"), f"shipments[{idx}].billed_cents"
            )
        else:
            raise ValueError(f"shipments[{idx}] must specify 'billed_usd' or 'billed_cents'")

        # Flags & claim parameters
        is_guaranteed = _parse_strict_bool(
            raw_ship.get("is_guaranteed_service"),
            f"shipments[{idx}].is_guaranteed_service",
            default=False,
        )
        raw_late = raw_ship.get("delivered_late_minutes")
        delivered_late_dec = (
            _ZERO
            if raw_late is None
            else _parse_nonneg_decimal(raw_late, f"shipments[{idx}].delivered_late_minutes")
        )
        delivered_late_out: int | float = (
            int(delivered_late_dec)
            if delivered_late_dec == delivered_late_dec.to_integral_value()
            else _dec_to_float(delivered_late_dec, _CENT)
        )

        is_duplicate = _parse_strict_bool(
            raw_ship.get("is_duplicate_charge"),
            f"shipments[{idx}].is_duplicate_charge",
            default=False,
        )

        if "disputed_surcharge_usd" in raw_ship and raw_ship.get("disputed_surcharge_usd") is not None:
            disputed_surcharge_cents = _to_cents(
                _parse_nonneg_decimal(
                    raw_ship.get("disputed_surcharge_usd"),
                    f"shipments[{idx}].disputed_surcharge_usd",
                )
            )
        elif "disputed_surcharge_cents" in raw_ship and raw_ship.get("disputed_surcharge_cents") is not None:
            disputed_surcharge_cents = _parse_nonneg_int(
                raw_ship.get("disputed_surcharge_cents"),
                f"shipments[{idx}].disputed_surcharge_cents",
            )
        else:
            disputed_surcharge_cents = 0

        disputed_surcharge_reason = _clean_single_line(
            raw_ship.get("disputed_surcharge_reason") or ""
        )

        # Optional optimization benchmarks
        rightsized_cost_cents: int | None = None
        if "rightsized_cost_usd" in raw_ship and raw_ship.get("rightsized_cost_usd") is not None:
            rightsized_cost_cents = _to_cents(
                _parse_nonneg_decimal(
                    raw_ship.get("rightsized_cost_usd"),
                    f"shipments[{idx}].rightsized_cost_usd",
                )
            )
        elif "rightsized_cost_cents" in raw_ship and raw_ship.get("rightsized_cost_cents") is not None:
            rightsized_cost_cents = _parse_nonneg_int(
                raw_ship.get("rightsized_cost_cents"),
                f"shipments[{idx}].rightsized_cost_cents",
            )

        raw_alt_carrier = _clean_single_line(raw_ship.get("optimal_alt_carrier") or "")
        optimal_alt_carrier = (
            _normalize_carrier(raw_alt_carrier) if raw_alt_carrier else ""
        )

        optimal_alt_cost_cents: int | None = None
        if "optimal_alt_cost_usd" in raw_ship and raw_ship.get("optimal_alt_cost_usd") is not None:
            optimal_alt_cost_cents = _to_cents(
                _parse_nonneg_decimal(
                    raw_ship.get("optimal_alt_cost_usd"),
                    f"shipments[{idx}].optimal_alt_cost_usd",
                )
            )
        elif "optimal_alt_cost_cents" in raw_ship and raw_ship.get("optimal_alt_cost_cents") is not None:
            optimal_alt_cost_cents = _parse_nonneg_int(
                raw_ship.get("optimal_alt_cost_cents"),
                f"shipments[{idx}].optimal_alt_cost_cents",
            )

        raw_cite = _clean_single_line(raw_ship.get("citation") or "")
        citation = raw_cite if raw_cite else f"[ship:{idx + 1}]"

        # Exact DIM-weight math (`ROUND_CEILING`)
        if length_dec == _ZERO or width_dec == _ZERO or height_dec == _ZERO:
            cubic_inches_dec = _ZERO
            dim_weight_lbs = 0
        else:
            cubic_inches_dec = length_dec * width_dec * height_dec
            dim_weight_lbs = _ceil_div_exact(cubic_inches_dec, resolved_dim_divisor)

        actual_weight_ceil_lbs = _ceil_decimal(actual_weight_dec)
        billable_weight_lbs = max(actual_weight_ceil_lbs, dim_weight_lbs)
        dim_penalty_lbs = max(0, dim_weight_lbs - actual_weight_ceil_lbs)
        dim_trapped = dim_penalty_lbs > 0
        dims_str = (
            f"{_fmt_dim_num(length_dec)}x{_fmt_dim_num(width_dec)}x{_fmt_dim_num(height_dec)}"
        )

        # --- Exact non-double-counted integer-cent recovery ---
        # A. Immediate claimable carrier refund (capped at billed_cents)
        refund_issue: str | None = None
        claimable_refund_cents = 0
        claim_reason = ""

        if is_duplicate and billed_cents > 0:
            claimable_refund_cents = billed_cents
            refund_issue = "DUPLICATE_CHARGE"
            claim_reason = (
                f"Duplicate billed tracking line {tracking_number} on {carrier} ({service}) — "
                f"100% refundable."
            )
        elif is_guaranteed and delivered_late_dec > _ZERO and billed_cents > 0:
            claimable_refund_cents = billed_cents
            refund_issue = "GSR_LATE_DELIVERY"
            claim_reason = (
                f"Guaranteed service {service} delivered {delivered_late_out} min past commitment — "
                f"100% GSR refund eligible."
            )
        elif disputed_surcharge_cents > 0 and billed_cents > 0:
            claimable_refund_cents = min(billed_cents, disputed_surcharge_cents)
            refund_issue = "SURCHARGE_DISPUTE"
            claim_reason = (
                disputed_surcharge_reason
                or f"Erroneous accessorial surcharge of {_fmt_usd(_cents_to_usd(claimable_refund_cents))} on {carrier}."
            )

        net_after_refund_cents = billed_cents - claimable_refund_cents

        # B. Recurring optimization savings (ONLY on non-100%-refunded shipments,
        # capped at net_after_refund_cents and choosing max of non-overlapping levers)
        dim_savings_cents = 0
        rate_savings_cents = 0
        optimization_savings_cents = 0
        optimization_lever: str | None = None

        if net_after_refund_cents > 0:
            if dim_penalty_lbs > 0 and rightsized_cost_cents is not None:
                dim_savings_cents = max(0, net_after_refund_cents - rightsized_cost_cents)
            if optimal_alt_cost_cents is not None:
                rate_savings_cents = max(0, net_after_refund_cents - optimal_alt_cost_cents)

            if dim_savings_cents > 0 or rate_savings_cents > 0:
                if dim_savings_cents >= rate_savings_cents:
                    optimization_savings_cents = min(net_after_refund_cents, dim_savings_cents)
                    optimization_lever = "DIM_WEIGHT_TRAP"
                else:
                    optimization_savings_cents = min(net_after_refund_cents, rate_savings_cents)
                    optimization_lever = "RATE_SHOP_OVERPAY"

        shipment_recoverable_cents = claimable_refund_cents + optimization_savings_cents
        if shipment_recoverable_cents > billed_cents:
            raise AssertionError(
                f"Non-double-counting bound violated on {shipment_id}: "
                f"{shipment_recoverable_cents} > {billed_cents}"
            )

        # Primary & secondary issue classification
        secondary_issues: list[str] = []
        if refund_issue is not None:
            primary_issue = refund_issue
            if optimization_lever is not None:
                secondary_issues.append(optimization_lever)
            elif dim_trapped:
                secondary_issues.append("DIM_WEIGHT_TRAP")
        elif optimization_lever is not None:
            primary_issue = optimization_lever
            if optimization_lever == "DIM_WEIGHT_TRAP" and rate_savings_cents > 0:
                secondary_issues.append("RATE_SHOP_OVERPAY")
            elif optimization_lever == "RATE_SHOP_OVERPAY" and dim_savings_cents > 0:
                secondary_issues.append("DIM_WEIGHT_TRAP")
        else:
            primary_issue = "OPTIMAL"

        # Emit carrier claim ticket if immediate refund > 0
        if refund_issue is not None and claimable_refund_cents > 0:
            deadline_days, deadline_guidance = _claim_window_for(carrier, refund_issue)
            dispute_copy = (
                f"[{refund_issue}] {carrier} {service} tracking {tracking_number} ({shipment_id}): "
                f"Claim {_fmt_usd(_cents_to_usd(claimable_refund_cents))} of "
                f"{_fmt_usd(_cents_to_usd(billed_cents))} billed. Reason: {claim_reason} "
                f"Evidence: {citation}"
            )
            carrier_claim_tickets.append(
                {
                    "priority": 0,
                    "claim_type": refund_issue,
                    "shipment_id": shipment_id,
                    "tracking_number": tracking_number,
                    "carrier": carrier,
                    "service": service,
                    "billed_cents": billed_cents,
                    "billed_usd": _cents_to_usd(billed_cents),
                    "claimable_refund_cents": claimable_refund_cents,
                    "claimable_refund_usd": _cents_to_usd(claimable_refund_cents),
                    "delivered_late_minutes": delivered_late_out,
                    "reason": claim_reason,
                    "claim_deadline_days": deadline_days,
                    "claim_deadline_guidance": deadline_guidance,
                    "dispute_copy": dispute_copy,
                    "citation": citation,
                }
            )

        # Emit packaging/rate-shopping action if recurring optimization savings > 0
        if optimization_lever is not None and optimization_savings_cents > 0:
            if optimization_lever == "DIM_WEIGHT_TRAP":
                dim_trap_action_count += 1
                target_cost_c = rightsized_cost_cents if rightsized_cost_cents is not None else 0
                alt_carrier_out = ""
                rec_action = (
                    f"Rightsize carton from {dims_str} in ({dim_weight_lbs} lb DIM vs "
                    f"{_dec_to_float(actual_weight_dec, _CENT)} lb actual, +{dim_penalty_lbs} lb air penalty) "
                    f"to cut {carrier} cost from {_fmt_usd(_cents_to_usd(net_after_refund_cents))} to "
                    f"{_fmt_usd(_cents_to_usd(target_cost_c))} "
                    f"(save {_fmt_usd(_cents_to_usd(optimization_savings_cents))}/parcel)."
                )
            else:
                rate_shop_action_count += 1
                target_cost_c = optimal_alt_cost_cents if optimal_alt_cost_cents is not None else 0
                alt_carrier_out = optimal_alt_carrier or "Alternative Carrier"
                rec_action = (
                    f"Rate-shop switch from {carrier} ({service}, "
                    f"{_fmt_usd(_cents_to_usd(net_after_refund_cents))}) to {alt_carrier_out} "
                    f"({_fmt_usd(_cents_to_usd(target_cost_c))}) for "
                    f"{_dec_to_float(actual_weight_dec, _CENT)} lb parcel "
                    f"(save {_fmt_usd(_cents_to_usd(optimization_savings_cents))}/parcel)."
                )

            packaging_rate_actions.append(
                {
                    "priority": 0,
                    "action_type": optimization_lever,
                    "shipment_id": shipment_id,
                    "tracking_number": tracking_number,
                    "carrier": carrier,
                    "service": service,
                    "billed_cents": billed_cents,
                    "billed_usd": _cents_to_usd(billed_cents),
                    "net_after_refund_cents": net_after_refund_cents,
                    "net_after_refund_usd": _cents_to_usd(net_after_refund_cents),
                    "target_cost_cents": target_cost_c,
                    "target_cost_usd": _cents_to_usd(target_cost_c),
                    "optimization_savings_cents": optimization_savings_cents,
                    "optimization_savings_usd": _cents_to_usd(optimization_savings_cents),
                    "actual_weight_lbs": _dec_to_float(actual_weight_dec, _CENT),
                    "dim_weight_lbs": dim_weight_lbs,
                    "billable_weight_lbs": billable_weight_lbs,
                    "dim_penalty_lbs": dim_penalty_lbs,
                    "dimensions_in": dims_str,
                    "optimal_alt_carrier": alt_carrier_out,
                    "recommended_action": rec_action,
                    "citation": citation,
                }
            )

        # Accumulate portfolio totals
        total_billed_cents += billed_cents
        total_claimable_refund_cents += claimable_refund_cents
        total_optimization_savings_cents += optimization_savings_cents
        total_recoverable_cents += shipment_recoverable_cents
        if dim_trapped:
            total_dim_trapped_count += 1
            total_dim_penalty_lbs += dim_penalty_lbs
        if primary_issue == "OPTIMAL":
            optimal_shipment_count += 1

        # Accumulate category rollup
        cat_bucket = category_accum[primary_issue]
        cat_bucket["count"] += 1
        cat_bucket["billed_cents"] += billed_cents
        cat_bucket["claimable_refund_cents"] += claimable_refund_cents
        cat_bucket["optimization_savings_cents"] += optimization_savings_cents
        cat_bucket["recoverable_cents"] += shipment_recoverable_cents

        # Accumulate carrier rollup
        c_acc = carrier_accum.get(carrier)
        if c_acc is None:
            c_acc = {
                "carrier": carrier,
                "shipment_count": 0,
                "billed_cents": 0,
                "claimable_refund_cents": 0,
                "optimization_savings_cents": 0,
                "recoverable_cents": 0,
                "dim_trapped_count": 0,
                "claim_ticket_count": 0,
                "optimization_action_count": 0,
                "optimal_count": 0,
            }
            carrier_accum[carrier] = c_acc

        c_acc["shipment_count"] += 1
        c_acc["billed_cents"] += billed_cents
        c_acc["claimable_refund_cents"] += claimable_refund_cents
        c_acc["optimization_savings_cents"] += optimization_savings_cents
        c_acc["recoverable_cents"] += shipment_recoverable_cents
        if dim_trapped:
            c_acc["dim_trapped_count"] += 1
        if claimable_refund_cents > 0:
            c_acc["claim_ticket_count"] += 1
        if optimization_savings_cents > 0:
            c_acc["optimization_action_count"] += 1
        if primary_issue == "OPTIMAL":
            c_acc["optimal_count"] += 1

        audited_shipments.append(
            {
                "shipment_id": shipment_id,
                "tracking_number": tracking_number,
                "carrier": carrier,
                "service": service,
                "actual_weight_lbs": _dec_to_float(actual_weight_dec, _CENT),
                "actual_weight_ceil_lbs": actual_weight_ceil_lbs,
                "length_in": _dec_to_float(length_dec, _CENT),
                "width_in": _dec_to_float(width_dec, _CENT),
                "height_in": _dec_to_float(height_dec, _CENT),
                "dimensions_in": dims_str,
                "cubic_inches": _dec_to_float(cubic_inches_dec, _CENT),
                "dim_divisor": resolved_dim_divisor,
                "dim_weight_lbs": dim_weight_lbs,
                "billable_weight_lbs": billable_weight_lbs,
                "dim_penalty_lbs": dim_penalty_lbs,
                "dim_trapped": dim_trapped,
                "billed_cents": billed_cents,
                "billed_usd": _cents_to_usd(billed_cents),
                "is_guaranteed_service": is_guaranteed,
                "delivered_late_minutes": delivered_late_out,
                "is_duplicate_charge": is_duplicate,
                "disputed_surcharge_cents": disputed_surcharge_cents,
                "disputed_surcharge_usd": _cents_to_usd(disputed_surcharge_cents),
                "disputed_surcharge_reason": disputed_surcharge_reason,
                "rightsized_cost_cents": rightsized_cost_cents,
                "rightsized_cost_usd": (
                    _cents_to_usd(rightsized_cost_cents)
                    if rightsized_cost_cents is not None
                    else None
                ),
                "optimal_alt_carrier": optimal_alt_carrier,
                "optimal_alt_cost_cents": optimal_alt_cost_cents,
                "optimal_alt_cost_usd": (
                    _cents_to_usd(optimal_alt_cost_cents)
                    if optimal_alt_cost_cents is not None
                    else None
                ),
                "claimable_refund_cents": claimable_refund_cents,
                "claimable_refund_usd": _cents_to_usd(claimable_refund_cents),
                "net_after_refund_cents": net_after_refund_cents,
                "net_after_refund_usd": _cents_to_usd(net_after_refund_cents),
                "dim_savings_cents": dim_savings_cents,
                "rate_savings_cents": rate_savings_cents,
                "optimization_savings_cents": optimization_savings_cents,
                "optimization_savings_usd": _cents_to_usd(optimization_savings_cents),
                "recoverable_cents": shipment_recoverable_cents,
                "recoverable_usd": _cents_to_usd(shipment_recoverable_cents),
                "primary_issue": primary_issue,
                "optimization_lever": optimization_lever,
                "secondary_issues": secondary_issues,
                "citation": citation,
            }
        )

    # 4. Deterministic sorting of tickets, optimization actions, and carrier summary
    carrier_claim_tickets.sort(
        key=lambda t: (
            -int(t["claimable_refund_cents"]),
            str(t["carrier"]),
            str(t["shipment_id"]),
            str(t["tracking_number"]),
            str(t["citation"]),
        )
    )
    for rank, ticket in enumerate(carrier_claim_tickets, 1):
        ticket["priority"] = rank

    packaging_rate_actions.sort(
        key=lambda a: (
            -int(a["optimization_savings_cents"]),
            str(a["carrier"]),
            str(a["shipment_id"]),
            str(a["tracking_number"]),
            str(a["citation"]),
        )
    )
    for rank, action in enumerate(packaging_rate_actions, 1):
        action["priority"] = rank

    by_carrier: list[dict[str, Any]] = []
    for c_acc in carrier_accum.values():
        c_billed = int(c_acc["billed_cents"])
        c_refund = int(c_acc["claimable_refund_cents"])
        c_opt = int(c_acc["optimization_savings_cents"])
        c_recov = int(c_acc["recoverable_cents"])
        by_carrier.append(
            {
                "carrier": str(c_acc["carrier"]),
                "shipment_count": int(c_acc["shipment_count"]),
                "billed_cents": c_billed,
                "billed_usd": _cents_to_usd(c_billed),
                "claimable_refund_cents": c_refund,
                "claimable_refund_usd": _cents_to_usd(c_refund),
                "optimization_savings_cents": c_opt,
                "optimization_savings_usd": _cents_to_usd(c_opt),
                "recoverable_cents": c_recov,
                "recoverable_usd": _cents_to_usd(c_recov),
                "effective_recovery_pct": _pct_from_cents(c_recov, c_billed),
                "dim_trapped_count": int(c_acc["dim_trapped_count"]),
                "claim_ticket_count": int(c_acc["claim_ticket_count"]),
                "optimization_action_count": int(c_acc["optimization_action_count"]),
                "optimal_count": int(c_acc["optimal_count"]),
            }
        )

    by_carrier.sort(
        key=lambda c: (
            -int(c["recoverable_cents"]),
            -int(c["billed_cents"]),
            str(c["carrier"]),
        )
    )

    by_issue_category: dict[str, dict[str, Any]] = {
        cat: {
            "count": int(category_accum[cat]["count"]),
            "billed_cents": int(category_accum[cat]["billed_cents"]),
            "billed_usd": _cents_to_usd(int(category_accum[cat]["billed_cents"])),
            "claimable_refund_cents": int(category_accum[cat]["claimable_refund_cents"]),
            "claimable_refund_usd": _cents_to_usd(
                int(category_accum[cat]["claimable_refund_cents"])
            ),
            "optimization_savings_cents": int(category_accum[cat]["optimization_savings_cents"]),
            "optimization_savings_usd": _cents_to_usd(
                int(category_accum[cat]["optimization_savings_cents"])
            ),
            "recoverable_cents": int(category_accum[cat]["recoverable_cents"]),
            "recoverable_usd": _cents_to_usd(int(category_accum[cat]["recoverable_cents"])),
        }
        for cat in SHIPPING_ISSUE_CATEGORIES
    }

    # 5. Exact mathematical conservation assertions (0c drift) before return
    sum_ship_billed = sum(int(s["billed_cents"]) for s in audited_shipments)
    sum_ship_refund = sum(int(s["claimable_refund_cents"]) for s in audited_shipments)
    sum_ship_opt = sum(int(s["optimization_savings_cents"]) for s in audited_shipments)
    sum_carrier_billed = sum(int(c["billed_cents"]) for c in by_carrier)
    sum_carrier_refund = sum(int(c["claimable_refund_cents"]) for c in by_carrier)
    sum_carrier_opt = sum(int(c["optimization_savings_cents"]) for c in by_carrier)
    sum_ticket_refund = sum(int(t["claimable_refund_cents"]) for t in carrier_claim_tickets)
    sum_action_opt = sum(int(a["optimization_savings_cents"]) for a in packaging_rate_actions)

    if sum_ship_billed != total_billed_cents:
        raise AssertionError(
            f"Shipping billed conservation violated: {sum_ship_billed} != {total_billed_cents}"
        )
    if sum_ship_refund != total_claimable_refund_cents:
        raise AssertionError(
            f"Shipping refund conservation violated: {sum_ship_refund} != {total_claimable_refund_cents}"
        )
    if sum_ship_opt != total_optimization_savings_cents:
        raise AssertionError(
            f"Shipping optimization conservation violated: {sum_ship_opt} != {total_optimization_savings_cents}"
        )
    if total_recoverable_cents != total_claimable_refund_cents + total_optimization_savings_cents:
        raise AssertionError(
            "Shipping recoverable conservation violated: "
            f"{total_recoverable_cents} != {total_claimable_refund_cents + total_optimization_savings_cents}"
        )
    if total_recoverable_cents > total_billed_cents:
        raise AssertionError(
            f"Shipping recoverable bound violated: {total_recoverable_cents} > {total_billed_cents}"
        )
    if sum_carrier_billed != total_billed_cents:
        raise AssertionError(
            f"Carrier billed conservation violated: {sum_carrier_billed} != {total_billed_cents}"
        )
    if sum_carrier_refund != total_claimable_refund_cents:
        raise AssertionError(
            f"Carrier refund conservation violated: {sum_carrier_refund} != {total_claimable_refund_cents}"
        )
    if sum_carrier_opt != total_optimization_savings_cents:
        raise AssertionError(
            f"Carrier optimization conservation violated: {sum_carrier_opt} != {total_optimization_savings_cents}"
        )
    if sum_ticket_refund != total_claimable_refund_cents:
        raise AssertionError(
            f"Claim ticket conservation violated: {sum_ticket_refund} != {total_claimable_refund_cents}"
        )
    if sum_action_opt != total_optimization_savings_cents:
        raise AssertionError(
            f"Packaging/rate action conservation violated: {sum_action_opt} != {total_optimization_savings_cents}"
        )

    net_optimized_spend_cents = total_billed_cents - total_recoverable_cents
    effective_recovery_pct = _pct_from_cents(total_recoverable_cents, total_billed_cents)

    if total_claimable_refund_cents > 0:
        status = "RECOVERY_ALERT"
    elif total_optimization_savings_cents > 0:
        status = "OPTIMIZATION_AVAILABLE"
    else:
        status = "OPTIMAL"

    citations = _dedupe_preserve_order(
        [str(t["citation"]) for t in carrier_claim_tickets]
        + [str(a["citation"]) for a in packaging_rate_actions]
    )

    shipment_count = len(audited_shipments)
    carrier_count = len(by_carrier)

    if status == "RECOVERY_ALERT":
        summary = (
            f"RECOVERY_ALERT ({resolved_shop}): {shipment_count} shipments across "
            f"{carrier_count} carrier(s) | Billed {_fmt_usd(_cents_to_usd(total_billed_cents))} | "
            f"Claimable Refunds {_fmt_usd(_cents_to_usd(total_claimable_refund_cents))} "
            f"({len(carrier_claim_tickets)} ticket(s)) + "
            f"DIM/Rate Savings {_fmt_usd(_cents_to_usd(total_optimization_savings_cents))} "
            f"({len(packaging_rate_actions)} action(s)) = "
            f"{_fmt_usd(_cents_to_usd(total_recoverable_cents))} recoverable "
            f"({effective_recovery_pct:.2f}%, 0c drift)"
        )
    elif status == "OPTIMIZATION_AVAILABLE":
        summary = (
            f"OPTIMIZATION_AVAILABLE ({resolved_shop}): {shipment_count} shipments across "
            f"{carrier_count} carrier(s) | Billed {_fmt_usd(_cents_to_usd(total_billed_cents))} | "
            f"$0.00 carrier billing refunds · "
            f"{_fmt_usd(_cents_to_usd(total_optimization_savings_cents))} recurring DIM/rate savings "
            f"({len(packaging_rate_actions)} action(s), {effective_recovery_pct:.2f}%, 0c drift)"
        )
    else:
        summary = (
            f"OPTIMAL ({resolved_shop}): {shipment_count} shipments across "
            f"{carrier_count} carrier(s) | Billed {_fmt_usd(_cents_to_usd(total_billed_cents))} | "
            "$0.00 overcharges or optimization gaps detected (0c drift)"
        )

    return {
        "schema_version": SHIPPING_SCHEMA_VERSION,
        "shop": resolved_shop,
        "status": status,
        "dim_divisor": resolved_dim_divisor,
        "parameters": parameters,
        "shipment_count": shipment_count,
        "carrier_count": carrier_count,
        "total_billed_cents": total_billed_cents,
        "total_billed_usd": _cents_to_usd(total_billed_cents),
        "total_claimable_refund_cents": total_claimable_refund_cents,
        "total_claimable_refund_usd": _cents_to_usd(total_claimable_refund_cents),
        "total_optimization_savings_cents": total_optimization_savings_cents,
        "total_optimization_savings_usd": _cents_to_usd(total_optimization_savings_cents),
        "total_recoverable_cents": total_recoverable_cents,
        "total_recoverable_usd": _cents_to_usd(total_recoverable_cents),
        "net_optimized_spend_cents": net_optimized_spend_cents,
        "net_optimized_spend_usd": _cents_to_usd(net_optimized_spend_cents),
        "effective_recovery_pct": effective_recovery_pct,
        "claim_ticket_count": len(carrier_claim_tickets),
        "packaging_rate_action_count": len(packaging_rate_actions),
        "dim_trapped_count": total_dim_trapped_count,
        "dim_trap_action_count": dim_trap_action_count,
        "rate_shop_action_count": rate_shop_action_count,
        "optimal_shipment_count": optimal_shipment_count,
        "total_dim_penalty_lbs": total_dim_penalty_lbs,
        "shipping_conservation_verified": True,
        "shipping_conservation_residual_cents": 0,
        "by_issue_category": by_issue_category,
        "by_carrier": by_carrier,
        "carrier_claim_tickets": carrier_claim_tickets,
        "packaging_rate_actions": packaging_rate_actions,
        "audited_shipments": audited_shipments,
        "citations": citations,
        "summary": summary,
        "deterministic": True,
        "offline": True,
        "free": True,
    }


# ---------------------------------------------------------------------------
# Terminal & Markdown Renderers
# ---------------------------------------------------------------------------


def render_shipping_terminal(report: dict[str, Any]) -> str:
    """Render a crisp monospace terminal report for the Shipping Carrier, DIM & GSR Auditor."""
    rep = _as_dict(report)
    shop = _clean_single_line(rep.get("shop") or "our shop")
    schema = _clean_single_line(rep.get("schema_version") or SHIPPING_SCHEMA_VERSION)
    status = _clean_single_line(rep.get("status") or "NO_DATA")
    summary = _clean_single_line(rep.get("summary") or "")

    ship_count = _int_field(rep, "shipment_count", 0)
    carrier_count = _int_field(rep, "carrier_count", 0)
    dim_div = _int_field(rep, "dim_divisor", DEFAULT_DIM_DIVISOR)
    dim_traps = _int_field(rep, "dim_trapped_count", 0)
    dim_pen_lbs = _int_field(rep, "total_dim_penalty_lbs", 0)
    claim_cnt = _int_field(rep, "claim_ticket_count", 0)
    opt_cnt = _int_field(rep, "packaging_rate_action_count", 0)

    conserved = bool(rep.get("shipping_conservation_verified", False))
    proof_badge = "VERIFIED (0c drift)" if conserved else "UNVERIFIED"

    by_carrier = [c for c in (rep.get("by_carrier") or []) if isinstance(c, dict)]
    tickets = [t for t in (rep.get("carrier_claim_tickets") or []) if isinstance(t, dict)]
    actions = [a for a in (rep.get("packaging_rate_actions") or []) if isinstance(a, dict)]

    bar = "=" * 102
    sep = "-" * 102
    lines: list[str] = [
        bar,
        f"OMNI-ONE SHIPPING CARRIER, DIM-WEIGHT & GSR AUDITOR | {shop} | {schema} | {status}",
        summary or f"{ship_count} parcel shipment(s) across {carrier_count} carrier(s)",
        bar,
        (
            f"  Scope: {ship_count} Shipments | {carrier_count} Carriers | "
            f"DIM Divisor: {dim_div} | DIM-Trapped: {dim_traps} (+{dim_pen_lbs} lb billed air)"
        ),
        (
            f"  Spend: Total Billed {_fmt_usd(rep.get('total_billed_usd', 0.0))} | "
            f"Claimable Refunds {_fmt_usd(rep.get('total_claimable_refund_usd', 0.0))} ({claim_cnt}) + "
            f"Opt Savings {_fmt_usd(rep.get('total_optimization_savings_usd', 0.0))} ({opt_cnt})"
        ),
        (
            f"  Recovery: Total Recoverable {_fmt_usd(rep.get('total_recoverable_usd', 0.0))} "
            f"({_fmt_pct(rep.get('effective_recovery_pct', 0.0), decimals=2)}) | "
            f"Net Optimized Spend {_fmt_usd(rep.get('net_optimized_spend_usd', 0.0))} | "
            f"Conservation: {proof_badge}"
        ),
    ]

    lines.extend(["", "CARRIER SUMMARY", sep])
    if not by_carrier:
        lines.append("  No parcel shipments observed.")
    else:
        lines.append(
            f"  {'Carrier':<12} {'Ships':>5} {'Billed':>11} {'Refunds':>11} "
            f"{'Opt Save':>11} {'Recov':>11} {'Recov%':>8} {'DIM Traps':>9} {'Claims':>6}"
        )
        lines.append(sep)
        for c in by_carrier:
            cname = _clean_single_line(c.get("carrier") or "")[:12]
            c_ships = _int_field(c, "shipment_count", 0)
            c_billed = _fmt_usd(c.get("billed_usd", 0.0))
            c_ref = _fmt_usd(c.get("claimable_refund_usd", 0.0))
            c_opt = _fmt_usd(c.get("optimization_savings_usd", 0.0))
            c_rec = _fmt_usd(c.get("recoverable_usd", 0.0))
            c_pct = _fmt_pct(c.get("effective_recovery_pct", 0.0), decimals=2)
            c_dim = _int_field(c, "dim_trapped_count", 0)
            c_clm = _int_field(c, "claim_ticket_count", 0)
            lines.append(
                f"  {cname:<12} {c_ships:>5} {c_billed:>11} {c_ref:>11} "
                f"{c_opt:>11} {c_rec:>11} {c_pct:>8} {c_dim:>9} {c_clm:>6}"
            )

    lines.extend(["", f"IMMEDIATE CARRIER CLAIM TICKETS ({len(tickets)})", sep])
    if not tickets:
        lines.append("  No claimable carrier billing refunds or GSR late deliveries detected.")
    else:
        for t in tickets:
            prio = _int_field(t, "priority", 0)
            ctype = _clean_single_line(t.get("claim_type") or "")
            cname = _clean_single_line(t.get("carrier") or "")
            sid = _clean_single_line(t.get("shipment_id") or "")
            trk = _clean_single_line(t.get("tracking_number") or "")
            ref_s = _fmt_usd(t.get("claimable_refund_usd", 0.0))
            bil_s = _fmt_usd(t.get("billed_usd", 0.0))
            reason = _clean_single_line(t.get("reason") or "")
            dl = _clean_single_line(t.get("claim_deadline_guidance") or "")
            cite = _clean_single_line(t.get("citation") or "")
            lines.append(
                f"  #{prio} [{ctype}] {cname} {sid} (Tracking {trk}) — "
                f"Claim {ref_s} of {bil_s} | {cite}"
            )
            lines.append(f"      Reason: {reason}")
            lines.append(f"      Deadline: {dl}")

    lines.extend(["", f"PACKAGING RIGHTSIZING & RATE-SHOPPING ACTIONS ({len(actions)})", sep])
    if not actions:
        lines.append("  No packaging DIM-weight or carrier rate-shopping actions required.")
    else:
        for a in actions:
            prio = _int_field(a, "priority", 0)
            atype = _clean_single_line(a.get("action_type") or "")
            cname = _clean_single_line(a.get("carrier") or "")
            sid = _clean_single_line(a.get("shipment_id") or "")
            sav_s = _fmt_usd(a.get("optimization_savings_usd", 0.0))
            rec = _clean_single_line(a.get("recommended_action") or "")
            cite = _clean_single_line(a.get("citation") or "")
            lines.append(f"  #{prio} [{atype}] {cname} {sid} — Save {sav_s}/parcel | {cite}")
            lines.append(f"      {rec}")

    lines.append(bar)
    return "\n".join(lines) + "\n"


def render_shipping_markdown(report: dict[str, Any]) -> str:
    """Render a PR/Slack/digest-ready Markdown report for the Shipping Carrier, DIM & GSR Auditor."""
    rep = _as_dict(report)
    shop = _md_escape(rep.get("shop") or "our shop")
    schema = _md_escape(rep.get("schema_version") or SHIPPING_SCHEMA_VERSION)
    status = _md_escape(rep.get("status") or "NO_DATA")
    summary = _clean_single_line(rep.get("summary") or "")

    ship_count = _int_field(rep, "shipment_count", 0)
    carrier_count = _int_field(rep, "carrier_count", 0)
    dim_div = _int_field(rep, "dim_divisor", DEFAULT_DIM_DIVISOR)
    dim_traps = _int_field(rep, "dim_trapped_count", 0)
    dim_pen_lbs = _int_field(rep, "total_dim_penalty_lbs", 0)
    claim_cnt = _int_field(rep, "claim_ticket_count", 0)
    opt_cnt = _int_field(rep, "packaging_rate_action_count", 0)

    conserved = bool(rep.get("shipping_conservation_verified", False))
    proof_badge = "VERIFIED (`0` cents drift)" if conserved else "UNVERIFIED"

    by_carrier = [c for c in (rep.get("by_carrier") or []) if isinstance(c, dict)]
    tickets = [t for t in (rep.get("carrier_claim_tickets") or []) if isinstance(t, dict)]
    actions = [a for a in (rep.get("packaging_rate_actions") or []) if isinstance(a, dict)]
    by_cat = _as_dict(rep.get("by_issue_category"))

    fallback_summary = f"{ship_count} parcel shipment(s) audited across {carrier_count} carrier(s)"

    lines: list[str] = [
        f"## Omni-One Shipping Carrier Invoice, DIM-Weight & GSR Auditor: {shop}",
        "",
        f"> **{summary or fallback_summary}**",
        "",
        (
            f"- **Schema**: `{schema}` | **Status**: `{status}` | "
            f"**Scope**: `{ship_count}` shipment(s) across `{carrier_count}` carrier(s) | "
            f"**DIM Divisor**: `{dim_div}`"
        ),
        (
            f"- **Spend & Recovery**: Total Billed `{_fmt_usd(rep.get('total_billed_usd', 0.0))}` | "
            f"Claimable Refunds `{_fmt_usd(rep.get('total_claimable_refund_usd', 0.0))}` (`{claim_cnt}` tickets) + "
            f"Optimization Savings `{_fmt_usd(rep.get('total_optimization_savings_usd', 0.0))}` (`{opt_cnt}` actions) = "
            f"**`{_fmt_usd(rep.get('total_recoverable_usd', 0.0))}`** "
            f"(`{_fmt_pct(rep.get('effective_recovery_pct', 0.0), decimals=2)}` recovery)"
        ),
        (
            f"- **DIM Exposure**: `{dim_traps}` DIM-trapped parcel(s) (`+{dim_pen_lbs}` lb billed air) | "
            f"**Net Optimized Spend**: `{_fmt_usd(rep.get('net_optimized_spend_usd', 0.0))}` | "
            f"**Conservation Proof**: {proof_badge}"
        ),
    ]

    lines.extend(["", "### Carrier Summary", ""])
    if not by_carrier:
        lines.append("_No parcel shipments observed._")
    else:
        lines.extend(
            [
                (
                    "| Carrier | Shipments | Billed | Claimable Refunds | Optimization Savings | "
                    "Total Recoverable | Recovery % | DIM Traps | Claim Tickets |"
                ),
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for c in by_carrier:
            cname = _md_escape(c.get("carrier") or "")
            lines.append(
                f"| `{cname}` | {_int_field(c, 'shipment_count', 0)} | "
                f"{_fmt_usd(c.get('billed_usd', 0.0))} | "
                f"{_fmt_usd(c.get('claimable_refund_usd', 0.0))} | "
                f"{_fmt_usd(c.get('optimization_savings_usd', 0.0))} | "
                f"**{_fmt_usd(c.get('recoverable_usd', 0.0))}** | "
                f"{_fmt_pct(c.get('effective_recovery_pct', 0.0), decimals=2)} | "
                f"{_int_field(c, 'dim_trapped_count', 0)} | "
                f"{_int_field(c, 'claim_ticket_count', 0)} |"
            )

    lines.extend(["", "### Immediate Carrier Refund Claim Tickets", ""])
    if not tickets:
        lines.append("_No claimable carrier billing refunds or GSR late deliveries detected._")
    else:
        lines.extend(
            [
                (
                    "| Priority | Claim Type | Carrier | Shipment | Tracking | Billed | "
                    "Claim Refund | Reason | Filing Deadline | Citation |"
                ),
                "| ---: | --- | --- | --- | --- | ---: | ---: | --- | --- | --- |",
            ]
        )
        for t in tickets:
            lines.append(
                f"| {_int_field(t, 'priority', 0)} | `{_md_escape(t.get('claim_type'))}` | "
                f"`{_md_escape(t.get('carrier'))}` | `{_md_escape(t.get('shipment_id'))}` | "
                f"`{_md_escape(t.get('tracking_number'))}` | {_fmt_usd(t.get('billed_usd', 0.0))} | "
                f"**{_fmt_usd(t.get('claimable_refund_usd', 0.0))}** | "
                f"{_md_escape(t.get('reason'))} | {_md_escape(t.get('claim_deadline_guidance'))} | "
                f"`{_md_escape(t.get('citation'))}` |"
            )

    lines.extend(["", "### Packaging Rightsizing & Rate-Shopping Actions", ""])
    if not actions:
        lines.append("_No packaging DIM-weight or carrier rate-shopping actions required._")
    else:
        lines.extend(
            [
                (
                    "| Priority | Action | Carrier | Shipment | Dims (in) | DIM vs Actual | "
                    "Target Cost | Savings | Recommendation | Citation |"
                ),
                "| ---: | --- | --- | --- | --- | --- | ---: | ---: | --- | --- |",
            ]
        )
        for a in actions:
            dim_wt = _int_field(a, "dim_weight_lbs", 0)
            act_wt = float(_to_decimal_safe(a.get("actual_weight_lbs", 0.0)))
            pen = _int_field(a, "dim_penalty_lbs", 0)
            wt_cell = f"{dim_wt} lb vs {act_wt:.1f} lb (+{pen} lb)"
            lines.append(
                f"| {_int_field(a, 'priority', 0)} | `{_md_escape(a.get('action_type'))}` | "
                f"`{_md_escape(a.get('carrier'))}` | `{_md_escape(a.get('shipment_id'))}` | "
                f"`{_md_escape(a.get('dimensions_in'))}` | {wt_cell} | "
                f"{_fmt_usd(a.get('target_cost_usd', 0.0))} | "
                f"**{_fmt_usd(a.get('optimization_savings_usd', 0.0))}** | "
                f"{_md_escape(a.get('recommended_action'))} | "
                f"`{_md_escape(a.get('citation'))}` |"
            )

    if by_cat:
        lines.extend(
            [
                "",
                "### Audit Category Breakdown",
                "",
                "| Category | Shipments | Billed | Claim Refunds | Opt Savings | Total Recoverable |",
                "| --- | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for cat in SHIPPING_ISSUE_CATEGORIES:
            row = _as_dict(by_cat.get(cat))
            if not row:
                continue
            lines.append(
                f"| `{cat}` | {_int_field(row, 'count', 0)} | "
                f"{_fmt_usd(row.get('billed_usd', 0.0))} | "
                f"{_fmt_usd(row.get('claimable_refund_usd', 0.0))} | "
                f"{_fmt_usd(row.get('optimization_savings_usd', 0.0))} | "
                f"**{_fmt_usd(row.get('recoverable_usd', 0.0))}** |"
            )

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "SHIPPING_SCHEMA_VERSION",
    "DEFAULT_DIM_DIVISOR",
    "SUPPORTED_CARRIERS",
    "SHIPPING_ISSUE_CATEGORIES",
    "SHIPPING_AUDIT_STATUSES",
    "make_demo_shipping_invoices",
    "audit_shipping_invoices",
    "render_shipping_terminal",
    "render_shipping_markdown",
]
