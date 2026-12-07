"""
US 50-State (+ DC) Economic Sales-Tax Nexus Monitor (South Dakota v. Wayfair Shield).
=====================================================================================
Deterministic, offline, $0 economic nexus compliance engine for growing US e-commerce
sellers. Aggregates trailing-12-month multi-state order volumes in exact `decimal.Decimal`
integer cents (`ROUND_HALF_UP`), evaluates every active state against statutory
*South Dakota v. Wayfair* revenue and transaction thresholds across all 51 US
jurisdictions (50 states + District of Columbia), estimates conservative back-tax
exposure for unregistered triggered jurisdictions, and emits a prioritized state
registration queue.

Why this exists:
  Since *South Dakota v. Wayfair, Inc.* (2018), remote US e-commerce sellers acquire
  sales-tax collection obligations ("economic nexus") the moment trailing-12-month sales
  or transaction counts cross a state's statutory threshold — even without a warehouse,
  employee, or physical footprint in that state. Missing a threshold silently accrues
  uncollected sales tax, interest, and penalties out of seller margin.

Design guarantees:
- Complete deterministic registry of all 51 US jurisdictions (50 states + DC) covering
  all four statutory rule families: `NO_STATE_SALES_TAX` (NOMAD states), `SALES_ONLY`,
  `SALES_OR_TXNS`, and `SALES_AND_TXNS` (NY $500k AND 100 transactions).
- 100% exact `decimal.Decimal` integer-cent accounting (`ROUND_HALF_UP`): zero IEEE-754
  floating-point drift on state rollups, threshold percentages, or exposure estimates.
- Exact mathematical conservation verified on every run (`sales_conservation_verified: True`):
    `sum(s["gross_sales_cents"] for s in states) + unmapped_sales_cents == total_gross_sales_cents`
    `sum(s["order_count"] for s in states) + unmapped_order_count == total_orders`
- Pure sidecar: NEVER mutates caller `orders`, `registered_states`, or rendered `report`.
- Zero third-party dependencies (Python stdlib only), zero LLM arithmetic, offline, $0,
  Python 3.10+ compatible.
"""
from __future__ import annotations

import math
import random
import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

NEXUS_SCHEMA_VERSION = "nexus-1.0"

NEXUS_DISCLAIMER = (
    "Deterministic economic nexus estimate prepared from seller order records and statutory "
    "Wayfair thresholds for CPA or sales-tax advisor review; not tax, legal, or accounting advice."
)

SUPPORTED_NEXUS_RULES: tuple[str, ...] = (
    "NO_STATE_SALES_TAX",
    "SALES_ONLY",
    "SALES_OR_TXNS",
    "SALES_AND_TXNS",
)

STATE_NEXUS_THRESHOLDS: dict[str, dict[str, Any]] = {
    "AK": {
        "name": "Alaska",
        "rule": "NO_STATE_SALES_TAX",
        "sales_threshold_usd": None,
        "txn_threshold": None,
        "avg_combined_rate_pct": 0.0,
    },
    "AL": {
        "name": "Alabama",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 250000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 9.29,
    },
    "AR": {
        "name": "Arkansas",
        "rule": "SALES_OR_TXNS",
        "sales_threshold_usd": 100000,
        "txn_threshold": 200,
        "avg_combined_rate_pct": 9.45,
    },
    "AZ": {
        "name": "Arizona",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 8.38,
    },
    "CA": {
        "name": "California",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 500000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 8.85,
    },
    "CO": {
        "name": "Colorado",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 7.81,
    },
    "CT": {
        "name": "Connecticut",
        "rule": "SALES_OR_TXNS",
        "sales_threshold_usd": 100000,
        "txn_threshold": 200,
        "avg_combined_rate_pct": 6.35,
    },
    "DC": {
        "name": "District of Columbia",
        "rule": "SALES_OR_TXNS",
        "sales_threshold_usd": 100000,
        "txn_threshold": 200,
        "avg_combined_rate_pct": 6.00,
    },
    "DE": {
        "name": "Delaware",
        "rule": "NO_STATE_SALES_TAX",
        "sales_threshold_usd": None,
        "txn_threshold": None,
        "avg_combined_rate_pct": 0.0,
    },
    "FL": {
        "name": "Florida",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 7.02,
    },
    "GA": {
        "name": "Georgia",
        "rule": "SALES_OR_TXNS",
        "sales_threshold_usd": 100000,
        "txn_threshold": 200,
        "avg_combined_rate_pct": 7.38,
    },
    "HI": {
        "name": "Hawaii",
        "rule": "SALES_OR_TXNS",
        "sales_threshold_usd": 100000,
        "txn_threshold": 200,
        "avg_combined_rate_pct": 4.50,
    },
    "IA": {
        "name": "Iowa",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 6.94,
    },
    "ID": {
        "name": "Idaho",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 6.03,
    },
    "IL": {
        "name": "Illinois",
        "rule": "SALES_OR_TXNS",
        "sales_threshold_usd": 100000,
        "txn_threshold": 200,
        "avg_combined_rate_pct": 8.86,
    },
    "IN": {
        "name": "Indiana",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 7.00,
    },
    "KS": {
        "name": "Kansas",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 8.65,
    },
    "KY": {
        "name": "Kentucky",
        "rule": "SALES_OR_TXNS",
        "sales_threshold_usd": 100000,
        "txn_threshold": 200,
        "avg_combined_rate_pct": 6.00,
    },
    "LA": {
        "name": "Louisiana",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 9.56,
    },
    "MA": {
        "name": "Massachusetts",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 6.25,
    },
    "MD": {
        "name": "Maryland",
        "rule": "SALES_OR_TXNS",
        "sales_threshold_usd": 100000,
        "txn_threshold": 200,
        "avg_combined_rate_pct": 6.00,
    },
    "ME": {
        "name": "Maine",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 5.50,
    },
    "MI": {
        "name": "Michigan",
        "rule": "SALES_OR_TXNS",
        "sales_threshold_usd": 100000,
        "txn_threshold": 200,
        "avg_combined_rate_pct": 6.00,
    },
    "MN": {
        "name": "Minnesota",
        "rule": "SALES_OR_TXNS",
        "sales_threshold_usd": 100000,
        "txn_threshold": 200,
        "avg_combined_rate_pct": 8.04,
    },
    "MO": {
        "name": "Missouri",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 8.39,
    },
    "MS": {
        "name": "Mississippi",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 250000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 7.07,
    },
    "MT": {
        "name": "Montana",
        "rule": "NO_STATE_SALES_TAX",
        "sales_threshold_usd": None,
        "txn_threshold": None,
        "avg_combined_rate_pct": 0.0,
    },
    "NC": {
        "name": "North Carolina",
        "rule": "SALES_OR_TXNS",
        "sales_threshold_usd": 100000,
        "txn_threshold": 200,
        "avg_combined_rate_pct": 7.00,
    },
    "ND": {
        "name": "North Dakota",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 7.04,
    },
    "NE": {
        "name": "Nebraska",
        "rule": "SALES_OR_TXNS",
        "sales_threshold_usd": 100000,
        "txn_threshold": 200,
        "avg_combined_rate_pct": 6.97,
    },
    "NH": {
        "name": "New Hampshire",
        "rule": "NO_STATE_SALES_TAX",
        "sales_threshold_usd": None,
        "txn_threshold": None,
        "avg_combined_rate_pct": 0.0,
    },
    "NJ": {
        "name": "New Jersey",
        "rule": "SALES_OR_TXNS",
        "sales_threshold_usd": 100000,
        "txn_threshold": 200,
        "avg_combined_rate_pct": 6.60,
    },
    "NM": {
        "name": "New Mexico",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 7.62,
    },
    "NV": {
        "name": "Nevada",
        "rule": "SALES_OR_TXNS",
        "sales_threshold_usd": 100000,
        "txn_threshold": 200,
        "avg_combined_rate_pct": 8.24,
    },
    "NY": {
        "name": "New York",
        "rule": "SALES_AND_TXNS",
        "sales_threshold_usd": 500000,
        "txn_threshold": 100,
        "avg_combined_rate_pct": 8.53,
    },
    "OH": {
        "name": "Ohio",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 7.24,
    },
    "OK": {
        "name": "Oklahoma",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 8.99,
    },
    "OR": {
        "name": "Oregon",
        "rule": "NO_STATE_SALES_TAX",
        "sales_threshold_usd": None,
        "txn_threshold": None,
        "avg_combined_rate_pct": 0.0,
    },
    "PA": {
        "name": "Pennsylvania",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 6.34,
    },
    "RI": {
        "name": "Rhode Island",
        "rule": "SALES_OR_TXNS",
        "sales_threshold_usd": 100000,
        "txn_threshold": 200,
        "avg_combined_rate_pct": 7.00,
    },
    "SC": {
        "name": "South Carolina",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 7.50,
    },
    "SD": {
        "name": "South Dakota",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 6.11,
    },
    "TN": {
        "name": "Tennessee",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 9.55,
    },
    "TX": {
        "name": "Texas",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 500000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 8.20,
    },
    "UT": {
        "name": "Utah",
        "rule": "SALES_OR_TXNS",
        "sales_threshold_usd": 100000,
        "txn_threshold": 200,
        "avg_combined_rate_pct": 7.25,
    },
    "VA": {
        "name": "Virginia",
        "rule": "SALES_OR_TXNS",
        "sales_threshold_usd": 100000,
        "txn_threshold": 200,
        "avg_combined_rate_pct": 5.77,
    },
    "VT": {
        "name": "Vermont",
        "rule": "SALES_OR_TXNS",
        "sales_threshold_usd": 100000,
        "txn_threshold": 200,
        "avg_combined_rate_pct": 6.36,
    },
    "WA": {
        "name": "Washington",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 9.38,
    },
    "WI": {
        "name": "Wisconsin",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 5.70,
    },
    "WV": {
        "name": "West Virginia",
        "rule": "SALES_OR_TXNS",
        "sales_threshold_usd": 100000,
        "txn_threshold": 200,
        "avg_combined_rate_pct": 6.57,
    },
    "WY": {
        "name": "Wyoming",
        "rule": "SALES_ONLY",
        "sales_threshold_usd": 100000,
        "txn_threshold": None,
        "avg_combined_rate_pct": 5.44,
    },
}

_ZERO = Decimal(0)
_ONE = Decimal(1)
_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)
_MONITOR_FLOOR_PCT = Decimal("50.0")

_STATUS_PRIORITY: dict[str, int] = {
    "TRIGGERED": 0,
    "APPROACHING": 1,
    "MONITOR": 2,
    "REGISTERED": 3,
    "SAFE": 4,
    "EXEMPT_NO_SALES_TAX": 5,
}

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def _build_state_lookup() -> dict[str, str]:
    lookup: dict[str, str] = {}
    for code, meta in STATE_NEXUS_THRESHOLDS.items():
        lookup[code.lower()] = code
        name_norm = _NON_ALNUM_RE.sub(" ", str(meta["name"]).lower()).strip()
        lookup[name_norm] = code
    # Common District of Columbia aliases
    for dc_alias in ("d c", "washington dc", "washington d c"):
        lookup[dc_alias] = "DC"
    return lookup


_STATE_LOOKUP: dict[str, str] = _build_state_lookup()


# ---------------------------------------------------------------------------
# Exact Decimal, Integer-Cent & Text Sanitization Helpers
# ---------------------------------------------------------------------------


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _slug_id(text: Any) -> str:
    slug = _NON_ALNUM_RE.sub("-", str(text or "").strip().lower()).strip("-")
    return slug or "shop"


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
    if dec.is_nan() or dec.is_infinite():
        raise ValueError(f"{name} must be finite, got {value!r}")
    return dec


def _parse_strict_nonneg_int(value: Any, name: str) -> int:
    """Strictly parse a finite non-negative integer count, rejecting bool/NaN/Inf/fractional."""
    dec = _parse_strict_decimal(value, name)
    if dec < _ZERO:
        raise ValueError(f"{name} must be >= 0, got {value!r}")
    if dec != dec.to_integral_value():
        raise ValueError(f"{name} must be a whole integer >= 0, got {value!r}")
    return int(dec)


def _to_cents(dec: Decimal) -> int:
    """Convert an exact dollar `Decimal` to integer cents using `ROUND_HALF_UP`."""
    quantized = dec.quantize(_CENT, rounding=ROUND_HALF_UP)
    return int(quantized * _HUNDRED)


def _round_cents(dec: Decimal) -> int:
    """Round an exact cent-denominated `Decimal` to integer cents using `ROUND_HALF_UP`."""
    if dec.is_nan() or dec.is_infinite():
        return 0
    return int(dec.quantize(_ONE, rounding=ROUND_HALF_UP))


def _cents_to_usd(cents: int) -> float:
    if cents == 0:
        return 0.0
    return float(Decimal(cents) / _HUNDRED)


def _dec_to_float_2dp(dec: Decimal) -> float:
    q = dec.quantize(_CENT, rounding=ROUND_HALF_UP)
    return 0.0 if q == _ZERO else float(q)


def _fmt_usd(cents: int, *, signed: bool = False) -> str:
    abs_val = abs(Decimal(cents)) / _HUNDRED
    if signed:
        prefix = "+" if cents >= 0 else "-"
        return f"{prefix}${abs_val:,.2f}"
    prefix = "-" if cents < 0 else ""
    return f"{prefix}${abs_val:,.2f}"


def _cents_field(mapping: dict[str, Any], cents_key: str, usd_key: str) -> int:
    raw_cents = mapping.get(cents_key)
    if isinstance(raw_cents, int) and not isinstance(raw_cents, bool):
        return raw_cents
    raw_usd = mapping.get(usd_key, 0.0)
    try:
        return _to_cents(_parse_strict_decimal(raw_usd, usd_key))
    except ValueError:
        return 0


def _resolve_state_code(raw_state: Any) -> str | None:
    """Resolve 2-letter US postal code or full state name to canonical 2-letter code."""
    if raw_state is None or isinstance(raw_state, bool):
        return None
    cleaned = _clean_single_line(raw_state)
    if not cleaned:
        return None
    norm = _NON_ALNUM_RE.sub(" ", cleaned.lower()).strip()
    if not norm:
        return None
    if norm in _STATE_LOOKUP:
        return _STATE_LOOKUP[norm]
    if norm.startswith("us "):
        suffix = norm[3:].strip()
        if suffix in _STATE_LOOKUP:
            return _STATE_LOOKUP[suffix]
    return None


def _normalize_orders_input(
    orders: list[dict[str, Any]] | dict[str, Any],
) -> tuple[list[dict[str, Any]], str]:
    """Validate and extract order records without mutating caller inputs.

    Accepts:
      - `list[dict]` of individual orders or state-level rollups
      - `dict` with `"orders": list[dict]`
      - `dict` with `"states": list[dict]` or `"states": dict[state_code, dict]`
      - single order `dict` containing a state field
      - empty `{}` (treated as empty orders)
    """
    inferred_shop = ""
    if isinstance(orders, list):
        records: list[dict[str, Any]] = []
        for idx, item in enumerate(orders):
            if not isinstance(item, dict):
                raise ValueError(f"orders[{idx}] must be a dict, got {type(item).__name__}")
            records.append(item)
        return records, inferred_shop

    if isinstance(orders, dict):
        if isinstance(orders.get("shop"), str):
            inferred_shop = _clean_single_line(orders.get("shop"))
        if "orders" in orders:
            raw_list = orders["orders"]
            if not isinstance(raw_list, list):
                raise ValueError(
                    f"orders['orders'] must be a list of dicts, got {type(raw_list).__name__}"
                )
            records = []
            for idx, item in enumerate(raw_list):
                if not isinstance(item, dict):
                    raise ValueError(
                        f"orders['orders'][{idx}] must be a dict, got {type(item).__name__}"
                    )
                records.append(item)
            return records, inferred_shop

        if "states" in orders:
            raw_states = orders["states"]
            if isinstance(raw_states, list):
                records = []
                for idx, item in enumerate(raw_states):
                    if not isinstance(item, dict):
                        raise ValueError(
                            f"orders['states'][{idx}] must be a dict, got {type(item).__name__}"
                        )
                    records.append(item)
                return records, inferred_shop
            if isinstance(raw_states, dict):
                records = []
                for state_key, state_val in raw_states.items():
                    if not isinstance(state_val, dict):
                        raise ValueError(
                            f"orders['states'][{state_key!r}] must be a dict, "
                            f"got {type(state_val).__name__}"
                        )
                    # Build a shallow non-mutating view with the mapping key as fallback state.
                    merged = dict(state_val)
                    if "state" not in merged and "state_code" not in merged:
                        merged["state"] = state_key
                    records.append(merged)
                return records, inferred_shop
            raise ValueError(
                f"orders['states'] must be a list or dict, got {type(raw_states).__name__}"
            )

        if not orders:
            return [], inferred_shop

        state_keys = ("state", "state_code", "destination_state", "ship_to_state", "region", "jurisdiction")
        if any(k in orders for k in state_keys):
            return [orders], inferred_shop

        raise ValueError(
            "orders dict must contain 'orders', 'states', or a single order record with a state field"
        )

    raise ValueError(f"orders must be a list of dicts or a dict, got {type(orders).__name__}")


def _normalize_registered_states(registered_states: list[str] | None) -> set[str]:
    """Normalize caller-supplied registered state codes/names without mutating input."""
    if registered_states is None:
        return set()
    if not isinstance(registered_states, (list, tuple, set)):
        raise ValueError(
            f"registered_states must be a list of state codes/names or None, "
            f"got {type(registered_states).__name__}"
        )
    resolved: set[str] = set()
    for idx, entry in enumerate(registered_states):
        if not isinstance(entry, str):
            raise ValueError(
                f"registered_states[{idx}] must be a string, got {type(entry).__name__}"
            )
        code = _resolve_state_code(entry)
        if code is not None:
            resolved.add(code)
    return resolved


def _extract_state_value(record: dict[str, Any]) -> Any:
    for key in ("state", "state_code", "destination_state", "ship_to_state", "region", "jurisdiction"):
        if key in record and record[key] is not None and str(record[key]).strip():
            return record[key]
    return None


def _extract_record_cents(record: dict[str, Any], idx: int) -> tuple[int, int]:
    """Extract exact non-negative `(gross_sales_cents, taxable_sales_cents)` from a record."""
    gross_key: str | None = None
    gross_is_cents = False
    if "gross_sales_usd" in record:
        gross_key = "gross_sales_usd"
    elif "gross_sales_cents" in record:
        gross_key = "gross_sales_cents"
        gross_is_cents = True
    else:
        for alt in ("gross_sales", "sales_usd", "amount_usd", "total_usd", "revenue_usd", "amount"):
            if alt in record:
                gross_key = alt
                break

    taxable_key: str | None = None
    taxable_is_cents = False
    if "taxable_sales_usd" in record:
        taxable_key = "taxable_sales_usd"
    elif "taxable_sales_cents" in record:
        taxable_key = "taxable_sales_cents"
        taxable_is_cents = True
    elif "taxable_sales" in record:
        taxable_key = "taxable_sales"

    gross_cents: int | None = None
    if gross_key is not None:
        if gross_is_cents:
            gross_cents = _parse_strict_nonneg_int(record[gross_key], f"orders[{idx}].{gross_key}")
        else:
            dec = _parse_strict_decimal(record[gross_key], f"orders[{idx}].{gross_key}")
            if dec < _ZERO:
                raise ValueError(f"orders[{idx}].{gross_key} must be >= 0, got {record[gross_key]!r}")
            gross_cents = _to_cents(dec)

    taxable_cents: int | None = None
    if taxable_key is not None:
        if taxable_is_cents:
            taxable_cents = _parse_strict_nonneg_int(record[taxable_key], f"orders[{idx}].{taxable_key}")
        else:
            dec = _parse_strict_decimal(record[taxable_key], f"orders[{idx}].{taxable_key}")
            if dec < _ZERO:
                raise ValueError(f"orders[{idx}].{taxable_key} must be >= 0, got {record[taxable_key]!r}")
            taxable_cents = _to_cents(dec)

    if gross_cents is None and taxable_cents is None:
        return 0, 0
    if gross_cents is None and taxable_cents is not None:
        return taxable_cents, taxable_cents
    if gross_cents is not None and taxable_cents is None:
        return gross_cents, gross_cents
    assert gross_cents is not None and taxable_cents is not None
    return gross_cents, taxable_cents


def _extract_order_count(record: dict[str, Any], idx: int) -> int:
    for key in ("order_count", "orders", "txn_count", "txns", "transactions"):
        if key in record:
            return _parse_strict_nonneg_int(record[key], f"orders[{idx}].{key}")
    return 1


def _format_headroom(
    *,
    rule: str,
    remaining_sales_cents: int | None,
    remaining_txns: int | None,
) -> str:
    if rule == "NO_STATE_SALES_TAX":
        return "No state sales tax"
    parts: list[str] = []
    if remaining_sales_cents is not None:
        parts.append(f"{_fmt_usd(remaining_sales_cents)} sales")
    if remaining_txns is not None:
        parts.append(f"{remaining_txns:,} txns")
    if not parts:
        return "n/a"
    joiner = " and " if rule == "SALES_AND_TXNS" else " or "
    return joiner.join(parts)


def _format_threshold_spec(meta: dict[str, Any]) -> str:
    rule = str(meta["rule"])
    sales_usd = meta["sales_threshold_usd"]
    txn_thr = meta["txn_threshold"]
    if rule == "NO_STATE_SALES_TAX":
        return "Exempt (NOMAD)"
    sales_lbl = f"${int(sales_usd):,}" if sales_usd is not None else "n/a"
    if rule == "SALES_ONLY":
        return sales_lbl
    if rule == "SALES_OR_TXNS":
        return f"{sales_lbl} OR {int(txn_thr):,} txns"
    return f"{sales_lbl} AND {int(txn_thr):,} txns"


# ---------------------------------------------------------------------------
# Public Engine: US 50-State (+ DC) Economic Sales-Tax Nexus Audit
# ---------------------------------------------------------------------------


def audit_economic_nexus(
    orders: list[dict[str, Any]] | dict[str, Any],
    *,
    registered_states: list[str] | None = None,
    approaching_pct: float = 80.0,
    shop: str = "our shop",
) -> dict[str, Any]:
    """Audit trailing-12-month US multi-state orders for Wayfair economic sales-tax nexus.

    Pure sidecar: never mutates `orders` or `registered_states`.
    All monetary accounting uses exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`).
    """
    # 1. Strict parameter & input validation
    approaching_dec = _parse_strict_decimal(approaching_pct, "approaching_pct")
    if not (_ZERO < approaching_dec < _HUNDRED):
        raise ValueError(
            f"approaching_pct must satisfy 0 < approaching_pct < 100, got {approaching_pct!r}"
        )
    approaching_pct_out = _dec_to_float_2dp(approaching_dec)

    records, inferred_shop = _normalize_orders_input(orders)
    registered_set = _normalize_registered_states(registered_states)

    cleaned_shop = _clean_single_line(shop)
    if cleaned_shop and cleaned_shop != "our shop":
        resolved_shop = cleaned_shop
    elif inferred_shop:
        resolved_shop = inferred_shop
    else:
        resolved_shop = "our shop"

    jurisdiction_count = len(STATE_NEXUS_THRESHOLDS)

    # 2. Aggregate exact integer cents & order counts per state (plus unmapped bucket)
    buckets: dict[str, dict[str, Any]] = {}
    total_gross_sales_cents = 0
    total_taxable_sales_cents = 0
    total_orders = 0

    unmapped_sales_cents = 0
    unmapped_taxable_sales_cents = 0
    unmapped_order_count = 0
    unmapped_labels: list[str] = []
    unmapped_seen: set[str] = set()
    unmapped_citations: list[str] = []

    for idx, rec in enumerate(records):
        gross_c, taxable_c = _extract_record_cents(rec, idx)
        order_cnt = _extract_order_count(rec, idx)

        raw_cite = _clean_single_line(rec.get("citation") or "")
        if not raw_cite:
            raw_oid = _clean_single_line(rec.get("order_id") or "")
            raw_cite = f"[orders:{raw_oid}]" if raw_oid else f"[orders:row_{idx + 1}]"

        total_gross_sales_cents += gross_c
        total_taxable_sales_cents += taxable_c
        total_orders += order_cnt

        raw_state = _extract_state_value(rec)
        code = _resolve_state_code(raw_state)

        if code is None:
            unmapped_sales_cents += gross_c
            unmapped_taxable_sales_cents += taxable_c
            unmapped_order_count += order_cnt
            label = _clean_single_line(raw_state) if raw_state is not None else "UNKNOWN"
            if not label:
                label = "UNKNOWN"
            if label not in unmapped_seen:
                unmapped_seen.add(label)
                unmapped_labels.append(label)
            if raw_cite and raw_cite not in unmapped_citations:
                unmapped_citations.append(raw_cite)
            continue

        if code not in buckets:
            buckets[code] = {
                "gross_sales_cents": 0,
                "taxable_sales_cents": 0,
                "order_count": 0,
                "citations": [],
                "citations_seen": set(),
            }
        bucket = buckets[code]
        bucket["gross_sales_cents"] += gross_c
        bucket["taxable_sales_cents"] += taxable_c
        bucket["order_count"] += order_cnt
        if raw_cite and raw_cite not in bucket["citations_seen"]:
            bucket["citations_seen"].add(raw_cite)
            bucket["citations"].append(raw_cite)

    # 3. Evaluate Wayfair threshold status & conservative back-tax exposure per active state
    state_reports: list[dict[str, Any]] = []
    for code, bucket in buckets.items():
        meta = STATE_NEXUS_THRESHOLDS[code]
        rule = str(meta["rule"])
        state_name = str(meta["name"])
        sales_thr_usd: int | None = (
            int(meta["sales_threshold_usd"]) if meta["sales_threshold_usd"] is not None else None
        )
        sales_thr_cents: int | None = sales_thr_usd * 100 if sales_thr_usd is not None else None
        txn_thr: int | None = int(meta["txn_threshold"]) if meta["txn_threshold"] is not None else None
        avg_rate_float = float(meta["avg_combined_rate_pct"])
        avg_rate_dec = Decimal(str(avg_rate_float))

        gross_c = int(bucket["gross_sales_cents"])
        taxable_c = int(bucket["taxable_sales_cents"])
        order_cnt = int(bucket["order_count"])
        state_citations: list[str] = list(bucket["citations"])
        is_registered = code in registered_set

        sales_pct_exact: Decimal | None = None
        sales_pct_out: float | None = None
        remaining_sales_cents: int | None = None
        remaining_sales_usd: float | None = None
        if sales_thr_cents is not None and sales_thr_cents > 0:
            sales_pct_exact = (Decimal(gross_c) * _HUNDRED) / Decimal(sales_thr_cents)
            sales_pct_out = _dec_to_float_2dp(sales_pct_exact)
            remaining_sales_cents = max(0, sales_thr_cents - gross_c)
            remaining_sales_usd = _cents_to_usd(remaining_sales_cents)

        txn_pct_exact: Decimal | None = None
        txn_pct_out: float | None = None
        remaining_txns: int | None = None
        if txn_thr is not None and txn_thr > 0:
            txn_pct_exact = (Decimal(order_cnt) * _HUNDRED) / Decimal(txn_thr)
            txn_pct_out = _dec_to_float_2dp(txn_pct_exact)
            remaining_txns = max(0, txn_thr - order_cnt)

        # Evaluate rule-specific progress, trigger condition, and approaching/monitor status
        if rule == "NO_STATE_SALES_TAX":
            max_pct_exact = _ZERO
            effective_pct_exact = _ZERO
            threshold_exceeded = False
            is_approaching = False
            is_monitor = False
        elif rule == "SALES_ONLY":
            assert sales_thr_cents is not None and sales_pct_exact is not None
            max_pct_exact = sales_pct_exact
            effective_pct_exact = sales_pct_exact
            threshold_exceeded = gross_c >= sales_thr_cents
            is_approaching = sales_pct_exact >= approaching_dec
            is_monitor = sales_pct_exact >= _MONITOR_FLOOR_PCT
        elif rule == "SALES_OR_TXNS":
            assert (
                sales_thr_cents is not None
                and txn_thr is not None
                and sales_pct_exact is not None
                and txn_pct_exact is not None
            )
            max_pct_exact = max(sales_pct_exact, txn_pct_exact)
            effective_pct_exact = max_pct_exact
            threshold_exceeded = gross_c >= sales_thr_cents or order_cnt >= txn_thr
            is_approaching = sales_pct_exact >= approaching_dec or txn_pct_exact >= approaching_dec
            is_monitor = (
                sales_pct_exact >= _MONITOR_FLOOR_PCT or txn_pct_exact >= _MONITOR_FLOOR_PCT
            )
        else:  # "SALES_AND_TXNS" (e.g. NY: $500k AND 100 transactions)
            assert (
                sales_thr_cents is not None
                and txn_thr is not None
                and sales_pct_exact is not None
                and txn_pct_exact is not None
            )
            max_pct_exact = max(sales_pct_exact, txn_pct_exact)
            effective_pct_exact = min(sales_pct_exact, txn_pct_exact)
            threshold_exceeded = gross_c >= sales_thr_cents and order_cnt >= txn_thr
            is_approaching = sales_pct_exact >= approaching_dec and txn_pct_exact >= approaching_dec
            is_monitor = (
                sales_pct_exact >= _MONITOR_FLOOR_PCT and txn_pct_exact >= _MONITOR_FLOOR_PCT
            )

        max_threshold_pct_out = _dec_to_float_2dp(max_pct_exact)
        effective_threshold_pct_out = _dec_to_float_2dp(effective_pct_exact)

        if rule == "NO_STATE_SALES_TAX":
            status = "EXEMPT_NO_SALES_TAX"
            trigger_reason = "No statewide sales tax (NOMAD jurisdiction)"
        elif is_registered:
            status = "REGISTERED"
            trigger_reason = (
                "Registered to collect & remit (threshold crossed; compliant)"
                if threshold_exceeded
                else "Registered to collect & remit sales tax"
            )
        elif threshold_exceeded:
            status = "TRIGGERED"
            if rule == "SALES_ONLY":
                assert sales_thr_cents is not None
                trigger_reason = (
                    f"Gross sales {_fmt_usd(gross_c)} >= {_fmt_usd(sales_thr_cents)} threshold"
                )
            elif rule == "SALES_OR_TXNS":
                assert sales_thr_cents is not None and txn_thr is not None
                sales_hit = gross_c >= sales_thr_cents
                txn_hit = order_cnt >= txn_thr
                if sales_hit and txn_hit:
                    trigger_reason = (
                        f"Sales {_fmt_usd(gross_c)} >= {_fmt_usd(sales_thr_cents)} "
                        f"and {order_cnt:,} >= {txn_thr:,} txns"
                    )
                elif sales_hit:
                    trigger_reason = (
                        f"Gross sales {_fmt_usd(gross_c)} >= {_fmt_usd(sales_thr_cents)} threshold"
                    )
                else:
                    trigger_reason = (
                        f"Order count {order_cnt:,} >= {txn_thr:,} txns threshold"
                    )
            else:
                assert sales_thr_cents is not None and txn_thr is not None
                trigger_reason = (
                    f"Sales {_fmt_usd(gross_c)} >= {_fmt_usd(sales_thr_cents)} "
                    f"AND {order_cnt:,} >= {txn_thr:,} txns"
                )
        elif is_approaching:
            status = "APPROACHING"
            trigger_reason = (
                f"At {effective_threshold_pct_out:.2f}% of nexus threshold "
                f"(>= {approaching_pct_out:.1f}% alert)"
            )
        elif is_monitor:
            status = "MONITOR"
            trigger_reason = (
                f"At {effective_threshold_pct_out:.2f}% of nexus threshold (50%+ watch band)"
            )
        else:
            status = "SAFE"
            trigger_reason = f"Below threshold ({effective_threshold_pct_out:.2f}% effective progress)"

        # Conservative back-tax exposure ONLY for unregistered TRIGGERED jurisdictions
        if status == "TRIGGERED":
            exposure_cents = _round_cents(Decimal(taxable_c) * avg_rate_dec / _HUNDRED)
        else:
            exposure_cents = 0

        state_reports.append(
            {
                "state": code,
                "state_name": state_name,
                "rule": rule,
                "threshold_spec": _format_threshold_spec(meta),
                "sales_threshold_usd": sales_thr_usd,
                "sales_threshold_cents": sales_thr_cents,
                "txn_threshold": txn_thr,
                "avg_combined_rate_pct": avg_rate_float,
                "registered": is_registered,
                "gross_sales_cents": gross_c,
                "gross_sales_usd": _cents_to_usd(gross_c),
                "taxable_sales_cents": taxable_c,
                "taxable_sales_usd": _cents_to_usd(taxable_c),
                "order_count": order_cnt,
                "sales_pct_of_threshold": sales_pct_out,
                "txn_pct_of_threshold": txn_pct_out,
                "max_threshold_pct": max_threshold_pct_out,
                "effective_threshold_pct": effective_threshold_pct_out,
                "remaining_sales_cents": remaining_sales_cents,
                "remaining_sales_usd": remaining_sales_usd,
                "remaining_txns": remaining_txns,
                "threshold_exceeded": threshold_exceeded,
                "status": status,
                "trigger_reason": trigger_reason,
                "estimated_exposure_cents": exposure_cents,
                "estimated_exposure_usd": _cents_to_usd(exposure_cents),
                "citations": state_citations,
                "citation": f"[nexus:{code}]",
            }
        )

    # 4. Deterministic sorting: severity priority -> descending max_threshold_pct -> state code
    state_reports.sort(
        key=lambda s: (
            _STATUS_PRIORITY[str(s["status"])],
            -Decimal(str(s["max_threshold_pct"])),
            str(s["state"]),
        )
    )

    # 5. Exact Mathematical Conservation Verification (zero-cent & zero-order drift)
    mapped_gross_sales_cents = sum(int(s["gross_sales_cents"]) for s in state_reports)
    mapped_taxable_sales_cents = sum(int(s["taxable_sales_cents"]) for s in state_reports)
    mapped_order_count = sum(int(s["order_count"]) for s in state_reports)

    sales_residual_cents = total_gross_sales_cents - (mapped_gross_sales_cents + unmapped_sales_cents)
    taxable_residual_cents = total_taxable_sales_cents - (
        mapped_taxable_sales_cents + unmapped_taxable_sales_cents
    )
    orders_residual = total_orders - (mapped_order_count + unmapped_order_count)
    sales_conservation_verified = (
        sales_residual_cents == 0 and taxable_residual_cents == 0 and orders_residual == 0
    )

    # 6. Status Buckets, Exposure Totals & Prioritized Registration Queue
    triggered_states = [str(s["state"]) for s in state_reports if s["status"] == "TRIGGERED"]
    approaching_states = [str(s["state"]) for s in state_reports if s["status"] == "APPROACHING"]
    monitor_states = [str(s["state"]) for s in state_reports if s["status"] == "MONITOR"]
    active_registered_states = [str(s["state"]) for s in state_reports if s["status"] == "REGISTERED"]
    exempt_states = [str(s["state"]) for s in state_reports if s["status"] == "EXEMPT_NO_SALES_TAX"]
    safe_states = [str(s["state"]) for s in state_reports if s["status"] == "SAFE"]

    triggered_count = len(triggered_states)
    approaching_count = len(approaching_states)
    total_estimated_exposure_cents = sum(int(s["estimated_exposure_cents"]) for s in state_reports)

    registration_queue: list[dict[str, Any]] = []
    for s in state_reports:
        st_status = str(s["status"])
        if st_status not in ("TRIGGERED", "APPROACHING"):
            continue
        priority_num = len(registration_queue) + 1
        headroom_str = _format_headroom(
            rule=str(s["rule"]),
            remaining_sales_cents=s["remaining_sales_cents"],
            remaining_txns=s["remaining_txns"],
        )
        if st_status == "TRIGGERED":
            urgency = "IMMEDIATE"
            action = (
                f"Register for {s['state_name']} ({s['state']}) sales tax permit immediately; "
                f"review {_fmt_usd(int(s['estimated_exposure_cents']))} est. exposure "
                f"(@ {s['avg_combined_rate_pct']:.2f}% avg combined rate) with CPA"
            )
        else:
            urgency = "PROACTIVE"
            action = (
                f"Prepare {s['state_name']} ({s['state']}) sales tax registration before crossing "
                f"Wayfair threshold ({headroom_str} headroom remaining)"
            )
        registration_queue.append(
            {
                "priority": priority_num,
                "urgency": urgency,
                "state": s["state"],
                "state_name": s["state_name"],
                "status": st_status,
                "rule": s["rule"],
                "threshold_spec": s["threshold_spec"],
                "action": action,
                "gross_sales_cents": s["gross_sales_cents"],
                "gross_sales_usd": s["gross_sales_usd"],
                "taxable_sales_cents": s["taxable_sales_cents"],
                "taxable_sales_usd": s["taxable_sales_usd"],
                "order_count": s["order_count"],
                "max_threshold_pct": s["max_threshold_pct"],
                "estimated_exposure_cents": s["estimated_exposure_cents"],
                "estimated_exposure_usd": s["estimated_exposure_usd"],
                "remaining_sales_cents": s["remaining_sales_cents"],
                "remaining_sales_usd": s["remaining_sales_usd"],
                "remaining_txns": s["remaining_txns"],
                "headroom": headroom_str,
                "trigger_reason": s["trigger_reason"],
                "citations": list(s["citations"]),
                "citation": s["citation"],
            }
        )

    # 7. Overall Status, Citations & Executive Summary
    active_state_count = len(state_reports)
    if len(records) == 0:
        overall_status = "NO_DATA"
    elif triggered_count > 0:
        overall_status = "ACTION_REQUIRED"
    elif approaching_count > 0:
        overall_status = "APPROACHING_THRESHOLD"
    else:
        overall_status = "COMPLIANT"

    if overall_status == "NO_DATA":
        summary = (
            f"{resolved_shop}: No order records provided — 0/{jurisdiction_count} US jurisdictions "
            "active (NO_DATA)."
        )
    else:
        trig_list = ", ".join(triggered_states) if triggered_states else "none"
        appr_list = ", ".join(approaching_states) if approaching_states else "none"
        unmapped_suffix = (
            f" | Unmapped {_fmt_usd(unmapped_sales_cents)} ({unmapped_order_count:,} orders)"
            if unmapped_sales_cents > 0 or unmapped_order_count > 0
            else ""
        )
        summary = (
            f"{resolved_shop}: {active_state_count}/{jurisdiction_count} US jurisdictions active | "
            f"Gross {_fmt_usd(total_gross_sales_cents)} ({total_orders:,} orders) | "
            f"{triggered_count} TRIGGERED ({trig_list}), "
            f"{approaching_count} APPROACHING ({appr_list}) | "
            f"Est. Exposure {_fmt_usd(total_estimated_exposure_cents)}{unmapped_suffix} | "
            f"Status: {overall_status}"
        )

    all_citations: list[str] = []
    seen_cites: set[str] = set()
    for s in state_reports:
        for cite in (s["citation"], *s["citations"]):
            c_str = str(cite)
            if c_str and c_str not in seen_cites:
                seen_cites.add(c_str)
                all_citations.append(c_str)
    for cite in unmapped_citations:
        if cite not in seen_cites:
            seen_cites.add(cite)
            all_citations.append(cite)

    return {
        "schema_version": NEXUS_SCHEMA_VERSION,
        "shop": resolved_shop,
        "jurisdiction_count": jurisdiction_count,
        "active_state_count": active_state_count,
        "approaching_pct": approaching_pct_out,
        "total_gross_sales_cents": total_gross_sales_cents,
        "total_gross_sales_usd": _cents_to_usd(total_gross_sales_cents),
        "total_taxable_sales_cents": total_taxable_sales_cents,
        "total_taxable_sales_usd": _cents_to_usd(total_taxable_sales_cents),
        "total_orders": total_orders,
        "mapped_gross_sales_cents": mapped_gross_sales_cents,
        "mapped_gross_sales_usd": _cents_to_usd(mapped_gross_sales_cents),
        "mapped_taxable_sales_cents": mapped_taxable_sales_cents,
        "mapped_taxable_sales_usd": _cents_to_usd(mapped_taxable_sales_cents),
        "mapped_order_count": mapped_order_count,
        "unmapped_sales_cents": unmapped_sales_cents,
        "unmapped_sales_usd": _cents_to_usd(unmapped_sales_cents),
        "unmapped_taxable_sales_cents": unmapped_taxable_sales_cents,
        "unmapped_taxable_sales_usd": _cents_to_usd(unmapped_taxable_sales_cents),
        "unmapped_order_count": unmapped_order_count,
        "unmapped_destinations": sorted(unmapped_labels),
        "sales_conservation_verified": sales_conservation_verified,
        "sales_residual_cents": sales_residual_cents,
        "triggered_states": triggered_states,
        "approaching_states": approaching_states,
        "monitor_states": monitor_states,
        "registered_states": active_registered_states,
        "configured_registered_states": sorted(registered_set),
        "exempt_states": exempt_states,
        "safe_states": safe_states,
        "triggered_count": triggered_count,
        "approaching_count": approaching_count,
        "monitor_count": len(monitor_states),
        "registered_count": len(active_registered_states),
        "exempt_count": len(exempt_states),
        "safe_count": len(safe_states),
        "total_estimated_exposure_cents": total_estimated_exposure_cents,
        "total_estimated_exposure_usd": _cents_to_usd(total_estimated_exposure_cents),
        "states": state_reports,
        "registration_queue": registration_queue,
        "overall_status": overall_status,
        "summary": summary,
        "citations": all_citations,
        "disclaimer": NEXUS_DISCLAIMER,
        "deterministic": True,
        "offline": True,
        "free": True,
    }


# ---------------------------------------------------------------------------
# Deterministic Golden Demo Multi-State Dataset Generator
# ---------------------------------------------------------------------------


def make_demo_nexus_orders(
    seed: int = 42,
    shop: str = "our shop",
) -> list[dict[str, Any]]:
    """Build a deterministic trailing-12-month multi-state US order dataset.

    Designed so `audit_economic_nexus(orders)` (and `registered_states=["NY"]`) yields:
      - 2 `TRIGGERED` unregistered states:
        * `FL` (sales-only > $100k)
        * `GA` (sales < $100k, triggered by >= 200 orders under `SALES_OR_TXNS`)
      - 2 `APPROACHING` (>= 80%) states: `WA` (~86.4%), `PA` (~82.2%)
      - 1 `MONITOR` (50%-79.9%) state: `CO` (~62.3%)
      - 1 `REGISTERED` home state (`NY`, when passed via `registered_states=["NY"]`;
        under `$500k` sales with `> 100` orders, showcasing NY's `SALES_AND_TXNS` rule)
      - 2+ `SAFE` states: `CA` (~28.6% of $500k), `TX` (~24.9% of $500k)
      - 1 `EXEMPT_NO_SALES_TAX` NOMAD state: `OR` ($0 exposure)
    """
    resolved_shop = _clean_single_line(shop) or "our shop"
    shop_slug = _slug_id(resolved_shop)
    rng = random.Random(seed)

    # Canonical baseline (seed=42); bounded deterministic jitter on other seeds preserves buckets.
    if seed == 42:
        state_specs: list[tuple[str, int, int, int]] = [
            # (code, total_gross_cents, total_taxable_cents, total_order_count)
            ("FL", 11_845_000, 11_420_000, 264),  # TRIGGERED ($118,450 > $100k SALES_ONLY)
            ("GA", 9_462_000, 9_180_000, 236),    # TRIGGERED (236 >= 200 txns SALES_OR_TXNS)
            ("WA", 8_642_000, 8_350_000, 192),    # APPROACHING (86.42% of $100k)
            ("PA", 8_215_000, 7_940_000, 184),    # APPROACHING (82.15% of $100k)
            ("CO", 6_234_000, 6_010_000, 138),    # MONITOR (62.34% of $100k)
            ("NY", 18_520_000, 17_960_000, 412),  # REGISTERED home state (or SAFE under SALES_AND_TXNS)
            ("CA", 14_280_000, 13_850_000, 310),  # SAFE (28.56% of $500k)
            ("TX", 12_450_000, 12_080_000, 278),  # SAFE (24.90% of $500k)
            ("OR", 4_892_000, 4_892_000, 112),    # EXEMPT_NO_SALES_TAX (NOMAD)
        ]
    else:
        fl_gross = 11_845_000 + rng.randint(-900_000, 1_400_000)
        ga_gross = 9_200_000 + rng.randint(-600_000, 500_000)
        ga_orders = 236 + rng.randint(-20, 32)
        wa_gross = 8_642_000 + rng.randint(-300_000, 550_000)
        pa_gross = 8_215_000 + rng.randint(-150_000, 350_000)
        co_gross = 6_234_000 + rng.randint(-600_000, 750_000)
        ny_gross = 18_520_000 + rng.randint(-1_800_000, 2_200_000)
        ca_gross = 14_280_000 + rng.randint(-1_500_000, 2_000_000)
        tx_gross = 12_450_000 + rng.randint(-1_400_000, 1_800_000)
        or_gross = 4_892_000 + rng.randint(-700_000, 900_000)

        def _taxable_of(gross_c: int, ratio_str: str) -> int:
            return _round_cents(Decimal(gross_c) * Decimal(ratio_str))

        state_specs = [
            ("FL", fl_gross, _taxable_of(fl_gross, "0.964"), max(120, fl_gross // 45_000)),
            ("GA", ga_gross, _taxable_of(ga_gross, "0.970"), ga_orders),
            ("WA", wa_gross, _taxable_of(wa_gross, "0.966"), max(90, wa_gross // 45_000)),
            ("PA", pa_gross, _taxable_of(pa_gross, "0.967"), max(85, pa_gross // 44_600)),
            ("CO", co_gross, _taxable_of(co_gross, "0.964"), max(70, co_gross // 45_200)),
            ("NY", ny_gross, _taxable_of(ny_gross, "0.970"), max(220, ny_gross // 44_900)),
            ("CA", ca_gross, _taxable_of(ca_gross, "0.970"), max(160, ca_gross // 46_000)),
            ("TX", tx_gross, _taxable_of(tx_gross, "0.970"), max(140, tx_gross // 44_800)),
            ("OR", or_gross, or_gross, max(50, or_gross // 43_700)),
        ]

    # Split each state into two trailing-12-month batches (H1 & H2) to exercise exact rollup.
    orders: list[dict[str, Any]] = []
    for code, gross_total_c, taxable_total_c, total_cnt in state_specs:
        h1_gross_c = _round_cents(Decimal(gross_total_c) * Decimal("0.46"))
        h2_gross_c = gross_total_c - h1_gross_c

        h1_taxable_c = _round_cents(Decimal(taxable_total_c) * Decimal("0.46"))
        h2_taxable_c = taxable_total_c - h1_taxable_c

        h1_cnt = total_cnt // 2
        h2_cnt = total_cnt - h1_cnt

        orders.append(
            {
                "order_id": f"TTM-{code}-H1",
                "state": code,
                "period": "H1 (Trailing 12M)",
                "channel": "shopify",
                "gross_sales_usd": _cents_to_usd(h1_gross_c),
                "taxable_sales_usd": _cents_to_usd(h1_taxable_c),
                "order_count": h1_cnt,
                "shop": resolved_shop,
                "citation": f"[orders:{shop_slug}:{code.lower()}:h1]",
            }
        )
        orders.append(
            {
                "order_id": f"TTM-{code}-H2",
                "state": code,
                "period": "H2 (Trailing 12M)",
                "channel": "direct_web",
                "gross_sales_usd": _cents_to_usd(h2_gross_c),
                "taxable_sales_usd": _cents_to_usd(h2_taxable_c),
                "order_count": h2_cnt,
                "shop": resolved_shop,
                "citation": f"[orders:{shop_slug}:{code.lower()}:h2]",
            }
        )

    return orders


# ---------------------------------------------------------------------------
# Terminal & Markdown Renderers
# ---------------------------------------------------------------------------


def _fmt_opt_pct(value: Any) -> str:
    if value is None:
        return "n/a"
    try:
        dec = _parse_strict_decimal(value, "pct")
    except ValueError:
        return "n/a"
    return f"{dec.quantize(Decimal('0.1'), rounding=ROUND_HALF_UP):.1f}%"


def render_nexus_terminal(report: dict[str, Any]) -> str:
    """Render a crisp monospace terminal dashboard for US 50-State (+DC) Economic Nexus."""
    rep = _as_dict(report)
    shop = _clean_single_line(rep.get("shop") or "our shop")
    schema = _clean_single_line(rep.get("schema_version") or NEXUS_SCHEMA_VERSION)
    overall_status = _clean_single_line(rep.get("overall_status") or "UNKNOWN")
    summary = _clean_single_line(rep.get("summary") or "")
    disclaimer = _clean_single_line(rep.get("disclaimer") or NEXUS_DISCLAIMER)

    jurisdiction_count = int(rep.get("jurisdiction_count", len(STATE_NEXUS_THRESHOLDS)) or 51)
    states = [s for s in (rep.get("states") or []) if isinstance(s, dict)]
    queue = [q for q in (rep.get("registration_queue") or []) if isinstance(q, dict)]
    active_count = int(rep.get("active_state_count", len(states)) or 0)

    total_gross_c = _cents_field(rep, "total_gross_sales_cents", "total_gross_sales_usd")
    total_taxable_c = _cents_field(rep, "total_taxable_sales_cents", "total_taxable_sales_usd")
    total_orders = int(rep.get("total_orders", 0) or 0)
    unmapped_sales_c = _cents_field(rep, "unmapped_sales_cents", "unmapped_sales_usd")
    unmapped_orders = int(rep.get("unmapped_order_count", 0) or 0)
    exposure_c = _cents_field(rep, "total_estimated_exposure_cents", "total_estimated_exposure_usd")
    verified = bool(rep.get("sales_conservation_verified", False))
    residual_c = int(rep.get("sales_residual_cents", 0) or 0)

    triggered_states = [str(x) for x in (rep.get("triggered_states") or [])]
    approaching_states = [str(x) for x in (rep.get("approaching_states") or [])]
    registered_states = [str(x) for x in (rep.get("registered_states") or [])]
    exempt_states = [str(x) for x in (rep.get("exempt_states") or [])]
    unmapped_dests = [_clean_single_line(d) for d in (rep.get("unmapped_destinations") or []) if str(d).strip()]

    proof_badge = (
        "VERIFIED (0c residual)" if verified and residual_c == 0 else f"RESIDUAL ({residual_c}c)"
    )

    bar = "=" * 112
    sep = "-" * 112
    lines: list[str] = [
        bar,
        f"OMNI-ONE US 50-STATE (+DC) ECONOMIC NEXUS MONITOR (WAYFAIR SHIELD) | {shop} | {overall_status}",
        summary or f"{shop}: {active_count}/{jurisdiction_count} jurisdictions active ({overall_status})",
        bar,
        (
            f"  Schema: {schema} | Active US Jurisdictions: {active_count}/{jurisdiction_count} | "
            f"Sales Conservation: {proof_badge}"
        ),
        (
            f"  Total Gross Sales: {_fmt_usd(total_gross_c)} | "
            f"Taxable Sales: {_fmt_usd(total_taxable_c)} | "
            f"Total Orders: {total_orders:,} | "
            f"Est. Exposure: {_fmt_usd(exposure_c)}"
        ),
        (
            f"  Triggered ({len(triggered_states)}): {', '.join(triggered_states) or 'none'} | "
            f"Approaching ({len(approaching_states)}): {', '.join(approaching_states) or 'none'} | "
            f"Registered ({len(registered_states)}): {', '.join(registered_states) or 'none'} | "
            f"Exempt ({len(exempt_states)}): {', '.join(exempt_states) or 'none'}"
        ),
    ]

    lines.extend(["", "1. STATE-BY-STATE ECONOMIC NEXUS LEDGER", sep])
    if not states:
        lines.append("  No active US jurisdiction sales recorded.")
    else:
        lines.append(
            f"  {'ST':<3} {'Jurisdiction':<16} {'Status':<19} {'Rule':<18} "
            f"{'Gross Sales':>13} {'Orders':>7} {'Sales%':>8} {'Txn%':>7} {'Exposure':>12}"
        )
        lines.append(sep)
        for s in states:
            st = _clean_single_line(s.get("state") or "")[:3]
            st_name = _clean_single_line(s.get("state_name") or "")[:16]
            status_lbl = _clean_single_line(s.get("status") or "")[:19]
            rule_lbl = _clean_single_line(s.get("rule") or "")[:18]
            gross_s = _fmt_usd(_cents_field(s, "gross_sales_cents", "gross_sales_usd"))
            ord_s = f"{int(s.get('order_count', 0) or 0):,}"
            spct = _fmt_opt_pct(s.get("sales_pct_of_threshold"))
            tpct = _fmt_opt_pct(s.get("txn_pct_of_threshold"))
            exp_s = _fmt_usd(_cents_field(s, "estimated_exposure_cents", "estimated_exposure_usd"))
            lines.append(
                f"  {st:<3} {st_name:<16} {status_lbl:<19} {rule_lbl:<18} "
                f"{gross_s:>13} {ord_s:>7} {spct:>8} {tpct:>7} {exp_s:>12}"
            )
            reason = _clean_single_line(s.get("trigger_reason") or "")
            spec = _clean_single_line(s.get("threshold_spec") or "")
            cite = _clean_single_line(s.get("citation") or "")
            lines.append(f"      Rule: {spec} | {reason} | {cite}")

    lines.extend(["", f"2. PRIORITIZED REGISTRATION QUEUE ({len(queue)} ITEM(S))", sep])
    if not queue:
        lines.append("  No immediate or proactive state sales-tax registrations required.")
    else:
        for item in queue:
            prio = int(item.get("priority", 0) or 0)
            urg = _clean_single_line(item.get("urgency") or "")
            st = _clean_single_line(item.get("state") or "")
            st_name = _clean_single_line(item.get("state_name") or "")
            action = _clean_single_line(item.get("action") or "")
            cites = [str(c) for c in (item.get("citations") or []) if str(c).strip()]
            cite_preview = ", ".join(cites[:3])
            if len(cites) > 3:
                cite_preview += f" (+{len(cites) - 3} more)"
            lines.append(f"  #{prio} [{urg}] {st} ({st_name}): {action}")
            if cite_preview:
                lines.append(f"      Evidence: {cite_preview}")

    if unmapped_sales_c > 0 or unmapped_orders > 0:
        dest_str = ", ".join(unmapped_dests) if unmapped_dests else "UNKNOWN"
        lines.extend(
            [
                "",
                "3. UNMAPPED / NON-US DESTINATIONS (EXACT CONSERVATION)",
                sep,
                (
                    f"  Unmapped Gross Sales: {_fmt_usd(unmapped_sales_c)} | "
                    f"Orders: {unmapped_orders:,} | Destinations: {dest_str}"
                ),
            ]
        )

    lines.extend(["", f"  DISCLAIMER: {disclaimer}", bar])
    return "\n".join(lines) + "\n"


def render_nexus_markdown(report: dict[str, Any]) -> str:
    """Render a CPA/Slack/PR-ready Markdown report for US 50-State (+DC) Economic Nexus."""
    rep = _as_dict(report)
    shop = _md_escape(rep.get("shop") or "our shop")
    schema = _md_escape(rep.get("schema_version") or NEXUS_SCHEMA_VERSION)
    overall_status = _md_escape(rep.get("overall_status") or "UNKNOWN")
    summary = _clean_single_line(rep.get("summary") or "")
    disclaimer = _clean_single_line(rep.get("disclaimer") or NEXUS_DISCLAIMER)

    jurisdiction_count = int(rep.get("jurisdiction_count", len(STATE_NEXUS_THRESHOLDS)) or 51)
    states = [s for s in (rep.get("states") or []) if isinstance(s, dict)]
    queue = [q for q in (rep.get("registration_queue") or []) if isinstance(q, dict)]
    active_count = int(rep.get("active_state_count", len(states)) or 0)

    total_gross_c = _cents_field(rep, "total_gross_sales_cents", "total_gross_sales_usd")
    total_taxable_c = _cents_field(rep, "total_taxable_sales_cents", "total_taxable_sales_usd")
    total_orders = int(rep.get("total_orders", 0) or 0)
    unmapped_sales_c = _cents_field(rep, "unmapped_sales_cents", "unmapped_sales_usd")
    unmapped_orders = int(rep.get("unmapped_order_count", 0) or 0)
    exposure_c = _cents_field(rep, "total_estimated_exposure_cents", "total_estimated_exposure_usd")
    verified = bool(rep.get("sales_conservation_verified", False))
    residual_c = int(rep.get("sales_residual_cents", 0) or 0)

    triggered_states = [_md_escape(x) for x in (rep.get("triggered_states") or [])]
    approaching_states = [_md_escape(x) for x in (rep.get("approaching_states") or [])]
    registered_states = [_md_escape(x) for x in (rep.get("registered_states") or [])]
    exempt_states = [_md_escape(x) for x in (rep.get("exempt_states") or [])]
    unmapped_dests = [_md_escape(d) for d in (rep.get("unmapped_destinations") or []) if str(d).strip()]

    proof_badge = (
        "VERIFIED (`0` cents residual)" if verified and residual_c == 0 else f"RESIDUAL (`{residual_c}` cents)"
    )

    lines: list[str] = [
        f"## Omni-One US 50-State (+DC) Economic Nexus Monitor: {shop} (`{overall_status}`)",
        "",
        f"> **{summary or f'{shop}: {active_count}/{jurisdiction_count} jurisdictions active ({overall_status})'}**",
        "",
        (
            f"- **Schema**: `{schema}` | **Active US Jurisdictions**: `{active_count}/{jurisdiction_count}` | "
            f"**Sales Conservation**: {proof_badge}"
        ),
        (
            f"- **Trailing-12M Volume**: Gross `{_fmt_usd(total_gross_c)}` | "
            f"Taxable `{_fmt_usd(total_taxable_c)}` | Orders `{total_orders:,}` | "
            f"**Total Est. Exposure**: **`{_fmt_usd(exposure_c)}`**"
        ),
        (
            f"- **Triggered (`{len(triggered_states)}`)**: {', '.join(f'`{s}`' for s in triggered_states) or '_none_'} | "
            f"**Approaching (`{len(approaching_states)}`)**: {', '.join(f'`{s}`' for s in approaching_states) or '_none_'} | "
            f"**Registered (`{len(registered_states)}`)**: {', '.join(f'`{s}`' for s in registered_states) or '_none_'} | "
            f"**Exempt NOMAD (`{len(exempt_states)}`)**: {', '.join(f'`{s}`' for s in exempt_states) or '_none_'}"
        ),
        "",
        "### 1. State-by-State Economic Nexus Matrix",
        "",
    ]

    if not states:
        lines.append("_No active US jurisdiction sales recorded._")
    else:
        lines.extend(
            [
                (
                    "| State | Jurisdiction | Status | Rule | Threshold | Gross Sales | "
                    "Taxable Sales | Orders | Sales % | Txn % | Est. Exposure | Note |"
                ),
                "| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        for s in states:
            st = _md_escape(s.get("state") or "")
            st_name = _md_escape(s.get("state_name") or "")
            status_lbl = _md_escape(s.get("status") or "")
            rule_lbl = _md_escape(s.get("rule") or "")
            spec = _md_escape(s.get("threshold_spec") or "")
            gross_s = _fmt_usd(_cents_field(s, "gross_sales_cents", "gross_sales_usd"))
            taxable_s = _fmt_usd(_cents_field(s, "taxable_sales_cents", "taxable_sales_usd"))
            ord_s = f"{int(s.get('order_count', 0) or 0):,}"
            spct = _fmt_opt_pct(s.get("sales_pct_of_threshold"))
            tpct = _fmt_opt_pct(s.get("txn_pct_of_threshold"))
            exp_c = _cents_field(s, "estimated_exposure_cents", "estimated_exposure_usd")
            exp_s = f"**{_fmt_usd(exp_c)}**" if exp_c > 0 else _fmt_usd(exp_c)
            reason = _md_escape(s.get("trigger_reason") or "")
            lines.append(
                f"| `{st}` | {st_name} | `{status_lbl}` | `{rule_lbl}` | {spec} | {gross_s} | "
                f"{taxable_s} | {ord_s} | {spct} | {tpct} | {exp_s} | {reason} |"
            )

    lines.extend(["", "### 2. Prioritized Registration Queue", ""])
    if not queue:
        lines.append("_No immediate or proactive state registrations required._")
    else:
        lines.extend(
            [
                "| Priority | Urgency | State | Status | Action | Exposure / Headroom | Citations |",
                "| ---: | --- | --- | --- | --- | --- | --- |",
            ]
        )
        for item in queue:
            prio = int(item.get("priority", 0) or 0)
            urg = _md_escape(item.get("urgency") or "")
            st = _md_escape(item.get("state") or "")
            st_status = _md_escape(item.get("status") or "")
            action = _md_escape(item.get("action") or "")
            exp_c = _cents_field(item, "estimated_exposure_cents", "estimated_exposure_usd")
            if st_status == "TRIGGERED":
                metric_s = f"**{_fmt_usd(exp_c)}** est. exposure"
            else:
                metric_s = f"{_md_escape(item.get('headroom') or 'n/a')} remaining"
            cites = [_md_escape(c) for c in (item.get("citations") or []) if str(c).strip()]
            cite_s = ", ".join(f"`{c}`" for c in cites[:3])
            if len(cites) > 3:
                cite_s += f" (+{len(cites) - 3} more)"
            lines.append(
                f"| {prio} | `{urg}` | `{st}` | `{st_status}` | {action} | {metric_s} | {cite_s or '_none_'} |"
            )

    if unmapped_sales_c > 0 or unmapped_orders > 0:
        dest_str = ", ".join(f"`{d}`" for d in unmapped_dests) if unmapped_dests else "`UNKNOWN`"
        lines.extend(
            [
                "",
                "### 3. Unmapped / Non-US Destinations (Conserved)",
                "",
                (
                    f"- **Unmapped Gross Sales**: `{_fmt_usd(unmapped_sales_c)}` | "
                    f"**Orders**: `{unmapped_orders:,}` | **Destinations**: {dest_str}"
                ),
            ]
        )

    lines.extend(["", f"_{disclaimer}_"])
    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "NEXUS_SCHEMA_VERSION",
    "NEXUS_DISCLAIMER",
    "SUPPORTED_NEXUS_RULES",
    "STATE_NEXUS_THRESHOLDS",
    "make_demo_nexus_orders",
    "audit_economic_nexus",
    "render_nexus_terminal",
    "render_nexus_markdown",
]
