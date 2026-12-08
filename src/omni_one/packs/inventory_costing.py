"""
Deterministic ASC 330 Inventory Valuation & COGS Cost-Flow Auditor (`invcost-1.0`).
===================================================================================
Pure deterministic, stdlib-only, offline, $0 exact-`Decimal` / exact-`Fraction` ASC 330
inventory valuation, perpetual cost-flow comparison (FIFO vs LIFO vs Moving Weighted-Average),
Lower of Cost or Net Realizable Value (LCNRV), LIFO Reserve & tax-shield analytics, and
balanced CPA journal entry engine for commerce operators, CFOs, and auditors.

Capabilities:
  1. Simultaneous 3-Method Perpetual Cost-Flow Engine (runs ALL THREE methods on every SKU):
       - `FIFO` (First-In, First-Out): consumes oldest inventory layers first with exact
         integer-cent lot layer tracking.
       - `LIFO` (Last-In, First-Out): consumes newest available inventory layers first with
         exact integer-cent lot layer tracking.
       - `WEIGHTED_AVERAGE` (Perpetual Moving Weighted-Average): computes exact rational
         `ROUND_HALF_UP(sold_units * running_value_cents / running_units)` at every sale event,
         with final-unit exhaustion clearing `running_value_cents` to exact `$0.00` (`0c` dust).
  2. ASC 330-10-35 Lower of Cost or Net Realizable Value (LCNRV) Valuation Test:
       - `nrv_per_unit_cents = max(0, est_selling_price_cents - selling_disposal_cost_cents)`
       - `total_nrv_cents = ending_units * nrv_per_unit_cents`
       - `lcnrv_writedown_cents = max(0, gross_ending_inventory_cents - total_nrv_cents)`
       - `net_ending_inventory_cents = gross_ending_inventory_cents - lcnrv_writedown_cents`
       - Evaluated across ALL THREE cost-flow methods AND reported for the active
         `reporting_method` (default `"FIFO"`).
  3. LIFO Reserve, Exact Accounting Duality & Tax-Shield Analytics:
       - `lifo_reserve_cents = fifo_gross_ending_cents - lifo_gross_ending_cents`
       - Exact duality proof: `lifo_cogs_cents - fifo_cogs_cents == lifo_reserve_cents` (`0c`).
       - `lifo_tax_shield_cents = ROUND_HALF_UP(lifo_reserve_cents * marginal_tax_rate_pct / 100)`.
  4. Balanced Period CPA Journal Entry (`DR == CR`, `0c` drift) for active `reporting_method`:
       - `DR 5000` Cost of Goods Sold / `CR 1200` Merchandise Inventory
       - When `lcnrv_writedown_cents > 0`:
         `DR 5150` Loss on Inventory Write-Down (LCNRV) /
         `CR 1210` Allowance to Reduce Inventory to NRV
  5. 5-Way Exact-Cent Mathematical Invariants & RFC-6962 SHA-256 Merkle Anchor:
       - `gafs_conservation_verified`: `Opening + Purchases == COGS + Gross Ending` (`0c` across
         every SKU and all 3 methods).
       - `unit_conservation_verified`: `Opening + Purchased == Sold + Ending` and `Ending >= 0`.
       - `lifo_reserve_verified`: `FIFO_End - LIFO_End == LIFO_COGS - FIFO_COGS` (`0c`).
       - `lcnrv_conservation_verified`: `Net Ending == Gross Ending - LCNRV Write-Down` (`0c`).
       - `journal_balanced`: `total_debits_cents == total_credits_cents` (`0c`).
       - `invcost_merkle_root`: 64-char hex RFC-6962 SHA-256 Merkle root (`0x00` leaf / `0x01`
         internal node over RFC-8785 JCS canonical claims, SKU-order-invariant, excluding
         volatile `generated_at`).

Design guarantees:
- 100% exact `Decimal` integer-cent math (`ROUND_HALF_UP`) & exact `Fraction` moving average:
  zero floating-point drift.
- Pure sidecar: NEVER mutates caller `costing_payload` (`copy.deepcopy`).
- Zero third-party dependencies (Python stdlib only), zero LLM spend, offline, $0,
  Python 3.10-3.12 compatible (`datetime.now(timezone.utc)`).
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from fractions import Fraction
from typing import Any

SCHEMA_VERSION = "invcost-1.0"

COSTING_METHODS: tuple[str, ...] = (
    "FIFO",
    "LIFO",
    "WEIGHTED_AVERAGE",
)

_METHOD_ALIASES: dict[str, str] = {
    "FIFO": "FIFO",
    "LIFO": "LIFO",
    "WEIGHTED_AVERAGE": "WEIGHTED_AVERAGE",
    "WAC": "WEIGHTED_AVERAGE",
    "WEIGHTED-AVERAGE": "WEIGHTED_AVERAGE",
    "MOVING_AVERAGE": "WEIGHTED_AVERAGE",
}

TRANSACTION_TYPES: tuple[str, ...] = (
    "OPENING",
    "PURCHASE",
    "SALE",
)

_TX_TYPE_PRIORITY: dict[str, int] = {
    "OPENING": 0,
    "PURCHASE": 1,
    "SALE": 2,
}

INVENTORY_COSTING_STATUSES: tuple[str, ...] = (
    "AUDIT_READY",
    "WRITEDOWN_ACTION_REQUIRED",
)

ALERT_CODES: tuple[str, ...] = (
    "LCNRV_WRITEDOWN_REQUIRED",
    "LIFO_RESERVE_MATERIAL",
    "UNIT_COST_INFLATION_SPIKE",
    "ZERO_ENDING_STOCK",
)

ALERT_SEVERITIES: tuple[str, ...] = (
    "CRITICAL",
    "HIGH",
    "MEDIUM",
    "INFO",
)

INVENTORY_CHART_OF_ACCOUNTS: dict[str, dict[str, str]] = {
    "1200": {
        "code": "1200",
        "name": "Merchandise Inventory",
        "account_type": "ASSET",
    },
    "1210": {
        "code": "1210",
        "name": "Allowance to Reduce Inventory to NRV",
        "account_type": "CONTRA_ASSET",
    },
    "5000": {
        "code": "5000",
        "name": "Cost of Goods Sold",
        "account_type": "EXPENSE",
    },
    "5150": {
        "code": "5150",
        "name": "Loss on Inventory Write-Down (LCNRV)",
        "account_type": "EXPENSE",
    },
}

_ZERO = Decimal(0)
_ONE = Decimal(1)
_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)

_DEFAULT_SHOP = "our shop"
_DEFAULT_PERIOD = "2026-Q4"
_DEFAULT_REPORTING_METHOD = "FIFO"
_DEFAULT_TAX_RATE_PCT = Decimal("25.0")

# Alert Thresholds
_LCNRV_CRITICAL_SHARE_PCT = Decimal("25.0")
_LIFO_RESERVE_MATERIAL_SHARE_PCT = Decimal("5.0")
_LIFO_RESERVE_HIGH_SHARE_PCT = Decimal("15.0")
_LIFO_RESERVE_MATERIAL_ABS_CENTS = 100_000  # $1,000.00
_INFLATION_SPIKE_MEDIUM_PCT = Decimal("15.0")
_INFLATION_SPIKE_HIGH_PCT = Decimal("25.0")

_ISO_DATE_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$")

_LEAF_PREFIX = b"\x00"
_NODE_PREFIX = b"\x01"
_EMPTY_MERKLE_ROOT = hashlib.sha256(b"OMNI-ONE:INVCOST:EMPTY").hexdigest()


# ---------------------------------------------------------------------------
# Exact Decimal, Fraction, Validation & Display Formatting Helpers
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


def _round_half_up_fraction(frac: Fraction) -> int:
    """Exact integer `ROUND_HALF_UP` (half away from zero) of a rational `Fraction`."""
    if frac < 0:
        return -_round_half_up_fraction(-frac)
    quotient, remainder = divmod(frac.numerator, frac.denominator)
    if 2 * remainder >= frac.denominator:
        return quotient + 1
    return quotient


def _fraction_to_float_2dp(frac: Fraction) -> float:
    """Convert an exact `Fraction` to a finite float quantized to 2dp (`ROUND_HALF_UP`)."""
    scaled = _round_half_up_fraction(frac * 100)
    if scaled == 0:
        return 0.0
    return float(Decimal(scaled) / _HUNDRED)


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


def _parse_iso_date(value: Any, name: str) -> str:
    """Strictly validate an ISO `YYYY-MM-DD` calendar date string."""
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a 'YYYY-MM-DD' date string, got {value!r}")
    cleaned = value.strip()
    if not _ISO_DATE_RE.match(cleaned):
        raise ValueError(f"{name} must match 'YYYY-MM-DD', got {value!r}")
    try:
        parsed = datetime.strptime(cleaned, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError(f"{name} is not a valid calendar date: {value!r}") from exc
    return parsed.strftime("%Y-%m-%d")


def _parse_reporting_method(value: Any, name: str = "reporting_method") -> str:
    """Strictly validate and normalize a cost-flow reporting method."""
    if not isinstance(value, str):
        raise ValueError(
            f"{name} must be one of {COSTING_METHODS}, got {value!r}"
        )
    key = _clean_single_line(value).upper()
    canonical = _METHOD_ALIASES.get(key)
    if canonical is None:
        raise ValueError(
            f"{name} must be one of {COSTING_METHODS}, got {value!r}"
        )
    return canonical


def _parse_tax_rate_pct(value: Any, name: str = "marginal_tax_rate_pct") -> Decimal:
    """Strictly parse marginal tax rate percentage in `[0, 100]`."""
    dec = _parse_strict_decimal(value, name)
    if dec < _ZERO or dec > _HUNDRED:
        raise ValueError(f"{name} must be in [0, 100], got {value!r}")
    return dec


def _fmt_usd(cents: int, *, signed: bool = False) -> str:
    abs_val = abs(Decimal(cents)) / _HUNDRED
    if signed:
        prefix = "+" if cents >= 0 else "-"
        return f"{prefix}${abs_val:,.2f}"
    prefix = "-" if cents < 0 else ""
    return f"{prefix}${abs_val:,.2f}"


def _fmt_pct(value: float | None, *, signed: bool = False) -> str:
    if value is None or not math.isfinite(value):
        return "N/A"
    if signed:
        return f"{value:+.2f}%"
    return f"{value:.2f}%"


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


def _canonical_json(obj: Any) -> str:
    """Canonical deterministic RFC-8785 JCS JSON string."""
    return json.dumps(
        _jcs_normalize(obj),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )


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
    """Compute binary RFC-6962 Merkle root from an ordered list of hex leaf hashes."""
    if not leaf_hashes:
        return _EMPTY_MERKLE_ROOT
    level = list(leaf_hashes)
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        next_level: list[str] = []
        for i in range(0, len(level), 2):
            next_level.append(_hash_node(level[i], level[i + 1]))
        level = next_level
    return level[0]


# ---------------------------------------------------------------------------
# Deterministic Realistic 3-SKU ASC 330 Demo Fixture
# ---------------------------------------------------------------------------


def demo_inventory_costing_payload() -> dict[str, Any]:
    """Return a realistic, deterministic 3-SKU ASC 330 inventory & COGS fixture (`2026-Q4`).

    Parameters:
      - `marginal_tax_rate_pct`: `25.0%`
      - `reporting_method`: `"FIFO"`

    SKUs (`$11,040.00` opening + `$29,020.00` purchases = `$40,060.00` GAFS across `940` units):
      1. `SKU-ESPRESSO-PRO` (Rising-cost flagship hardware — classic inflationary LIFO reserve):
           - Opening (`2026-10-01`): `40` units @ `$110.00` (`$4,400.00`)
           - Purchase 1 (`2026-10-18`): `60` units @ `$125.00` (`$7,500.00`)
           - Sale 1 (`2026-11-02`): `55` units
           - Purchase 2 (`2026-11-20`): `50` units @ `$140.00` (`$7,000.00`)
           - Sale 2 (`2026-12-10`): `45` units (`50` ending units)
           - Market NRV: Est selling price `$220.00` - disposal `$20.00` = `$200.00/unit`
             (`$0.00` LCNRV write-down)
      2. `SKU-CERAMIC-MUG` (Seasonal SKU with steep year-end markdown -> triggers ASC 330-10-35
         LCNRV write-down across all 3 methods):
           - Opening (`2026-10-01`): `200` units @ `$14.00` (`$2,800.00`)
           - Purchase 1 (`2026-11-05`): `300` units @ `$16.00` (`$4,800.00`)
           - Sale 1 (`2026-12-01`): `260` units (`240` ending units)
           - Market NRV: Clearance selling price `$13.50` - selling/shipping `$2.50` =
             `$11.00/unit` (`$2,640.00` total NRV -> `$1,200.00` FIFO / `$800.00` LIFO /
             `$1,008.00` WAC write-down)
      3. `SKU-GRINDER-MINI` (Volatile supplier pricing with cost dip & recovery):
           - Opening (`2026-10-01`): `80` units @ `$48.00` (`$3,840.00`)
           - Purchase 1 (`2026-10-25`): `120` units @ `$42.00` (`$5,040.00`)
           - Sale 1 (`2026-11-12`): `110` units
           - Purchase 2 (`2026-12-01`): `90` units @ `$52.00` (`$4,680.00`)
           - Sale 2 (`2026-12-18`): `70` units (`110` ending units)
           - Market NRV: Est selling price `$85.00` - disposal `$10.00` = `$75.00/unit`
             (`$0.00` LCNRV write-down)
    """
    return {
        "shop_name": _DEFAULT_SHOP,
        "period": _DEFAULT_PERIOD,
        "reporting_method": _DEFAULT_REPORTING_METHOD,
        "marginal_tax_rate_pct": 25.0,
        "skus": [
            {
                "sku": "SKU-ESPRESSO-PRO",
                "name": "Prosumer Dual-Boiler Espresso Machine",
                "category": "Flagship Hardware",
                "est_selling_price_usd": 220.00,
                "selling_disposal_cost_usd": 20.00,
                "transactions": [
                    {
                        "date": "2026-10-01",
                        "type": "OPENING",
                        "lot_id": "LOT-ESP-OPEN",
                        "units": 40,
                        "unit_cost_usd": 110.00,
                    },
                    {
                        "date": "2026-10-18",
                        "type": "PURCHASE",
                        "lot_id": "LOT-ESP-P1",
                        "units": 60,
                        "unit_cost_usd": 125.00,
                    },
                    {
                        "date": "2026-11-02",
                        "type": "SALE",
                        "lot_id": "SALE-ESP-1",
                        "units": 55,
                    },
                    {
                        "date": "2026-11-20",
                        "type": "PURCHASE",
                        "lot_id": "LOT-ESP-P2",
                        "units": 50,
                        "unit_cost_usd": 140.00,
                    },
                    {
                        "date": "2026-12-10",
                        "type": "SALE",
                        "lot_id": "SALE-ESP-2",
                        "units": 45,
                    },
                ],
            },
            {
                "sku": "SKU-CERAMIC-MUG",
                "name": "Holiday Glazed Ceramic Mug (Seasonal Edition)",
                "category": "Seasonal Drinkware",
                "est_selling_price_usd": 13.50,
                "selling_disposal_cost_usd": 2.50,
                "transactions": [
                    {
                        "date": "2026-10-01",
                        "type": "OPENING",
                        "lot_id": "LOT-MUG-OPEN",
                        "units": 200,
                        "unit_cost_usd": 14.00,
                    },
                    {
                        "date": "2026-11-05",
                        "type": "PURCHASE",
                        "lot_id": "LOT-MUG-P1",
                        "units": 300,
                        "unit_cost_usd": 16.00,
                    },
                    {
                        "date": "2026-12-01",
                        "type": "SALE",
                        "lot_id": "SALE-MUG-1",
                        "units": 260,
                    },
                ],
            },
            {
                "sku": "SKU-GRINDER-MINI",
                "name": "Precision Burr Grinder Mini",
                "category": "Accessories",
                "est_selling_price_usd": 85.00,
                "selling_disposal_cost_usd": 10.00,
                "transactions": [
                    {
                        "date": "2026-10-01",
                        "type": "OPENING",
                        "lot_id": "LOT-GRD-OPEN",
                        "units": 80,
                        "unit_cost_usd": 48.00,
                    },
                    {
                        "date": "2026-10-25",
                        "type": "PURCHASE",
                        "lot_id": "LOT-GRD-P1",
                        "units": 120,
                        "unit_cost_usd": 42.00,
                    },
                    {
                        "date": "2026-11-12",
                        "type": "SALE",
                        "lot_id": "SALE-GRD-1",
                        "units": 110,
                    },
                    {
                        "date": "2026-12-01",
                        "type": "PURCHASE",
                        "lot_id": "LOT-GRD-P2",
                        "units": 90,
                        "unit_cost_usd": 52.00,
                    },
                    {
                        "date": "2026-12-18",
                        "type": "SALE",
                        "lot_id": "SALE-GRD-2",
                        "units": 70,
                    },
                ],
            },
        ],
    }


# ---------------------------------------------------------------------------
# Strict Input Parsing & Normalization
# ---------------------------------------------------------------------------


def _parse_sku_nrv(raw_sku: dict[str, Any], context: str) -> dict[str, Any]:
    """Parse optional ASC 330-10-35 Net Realizable Value parameters for one SKU."""
    nrv_block = raw_sku.get("market_nrv")
    if nrv_block is not None and not isinstance(nrv_block, dict):
        raise ValueError(f"{context}.market_nrv must be a dict, got {type(nrv_block).__name__}")
    source = dict(nrv_block) if isinstance(nrv_block, dict) else {}
    # Top-level SKU keys take precedence over nested `market_nrv` if both exist
    for key in (
        "est_selling_price_usd",
        "est_selling_price_cents",
        "estimated_selling_price_usd",
        "estimated_selling_price_cents",
        "selling_price_usd",
        "selling_price_cents",
        "selling_disposal_cost_usd",
        "selling_disposal_cost_cents",
        "disposal_cost_usd",
        "disposal_cost_cents",
        "selling_cost_usd",
        "selling_cost_cents",
        "nrv_per_unit_usd",
        "nrv_per_unit_cents",
        "market_nrv_usd",
        "market_nrv_cents",
    ):
        if key in raw_sku and raw_sku[key] is not None:
            source[key] = raw_sku[key]

    est_price_c = _parse_money_cents(
        source,
        usd_keys=("est_selling_price_usd", "estimated_selling_price_usd", "selling_price_usd"),
        cents_keys=("est_selling_price_cents", "estimated_selling_price_cents", "selling_price_cents"),
        context=context,
        allow_negative=False,
        allow_zero=True,
        required=False,
        default_cents=None,
    )
    disposal_c = _parse_money_cents(
        source,
        usd_keys=("selling_disposal_cost_usd", "disposal_cost_usd", "selling_cost_usd"),
        cents_keys=("selling_disposal_cost_cents", "disposal_cost_cents", "selling_cost_cents"),
        context=context,
        allow_negative=False,
        allow_zero=True,
        required=False,
        default_cents=None,
    )
    direct_nrv_c = _parse_money_cents(
        source,
        usd_keys=("nrv_per_unit_usd", "market_nrv_usd"),
        cents_keys=("nrv_per_unit_cents", "market_nrv_cents"),
        context=context,
        allow_negative=False,
        allow_zero=True,
        required=False,
        default_cents=None,
    )

    if est_price_c is not None:
        disp_resolved = disposal_c if disposal_c is not None else 0
        nrv_unit_c = max(0, est_price_c - disp_resolved)
        return {
            "nrv_provided": True,
            "est_selling_price_cents": est_price_c,
            "selling_disposal_cost_cents": disp_resolved,
            "nrv_per_unit_cents": nrv_unit_c,
        }
    if direct_nrv_c is not None:
        return {
            "nrv_provided": True,
            "est_selling_price_cents": direct_nrv_c,
            "selling_disposal_cost_cents": 0,
            "nrv_per_unit_cents": direct_nrv_c,
        }
    if disposal_c is not None:
        raise ValueError(
            f"{context} specifies selling_disposal_cost without est_selling_price_usd"
        )
    return {
        "nrv_provided": False,
        "est_selling_price_cents": None,
        "selling_disposal_cost_cents": None,
        "nrv_per_unit_cents": None,
    }


def _parse_sku_transactions(
    raw_sku: dict[str, Any],
    *,
    sku_code: str,
    context: str,
) -> list[dict[str, Any]]:
    """Strictly parse and chronologically sort perpetual inventory transactions for one SKU."""
    raw_txs = raw_sku.get("transactions")
    if raw_txs is None:
        raw_txs = []
    if not isinstance(raw_txs, list):
        raise ValueError(f"{context}.transactions must be a list, got {type(raw_txs).__name__}")

    parsed: list[dict[str, Any]] = []
    dated_count = 0
    undated_count = 0

    for idx, entry in enumerate(raw_txs):
        tx_ctx = f"{context}.transactions[{idx}]"
        if not isinstance(entry, dict):
            raise ValueError(f"{tx_ctx} must be a dict, got {type(entry).__name__}")

        raw_type_val = entry.get("type")
        if raw_type_val is None:
            raw_type_val = entry.get("tx_type")
        if raw_type_val is None:
            raw_type_val = entry.get("event_type")
        if not isinstance(raw_type_val, str):
            raise ValueError(
                f"{tx_ctx}.type must be one of {TRANSACTION_TYPES}, got {raw_type_val!r}"
            )
        tx_type = _clean_single_line(raw_type_val).upper()
        if tx_type not in TRANSACTION_TYPES:
            raise ValueError(
                f"{tx_ctx}.type must be one of {TRANSACTION_TYPES}, got {raw_type_val!r}"
            )

        raw_date = entry.get("date")
        tx_date: str | None
        if raw_date is None or (isinstance(raw_date, str) and not raw_date.strip()):
            tx_date = None
            undated_count += 1
        else:
            tx_date = _parse_iso_date(raw_date, f"{tx_ctx}.date")
            dated_count += 1

        raw_units = entry.get("units")
        if raw_units is None:
            raw_units = entry.get("quantity")
        if raw_units is None:
            raw_units = entry.get("qty")
        if raw_units is None:
            raise ValueError(f"{tx_ctx}.units is required")
        units = _parse_strict_int(raw_units, f"{tx_ctx}.units", min_value=0)

        lot_id = _clean_single_line(entry.get("lot_id") or entry.get("id") or "")
        if not lot_id:
            lot_id = f"{sku_code}-{tx_type[:4]}-{idx + 1:02d}"

        unit_cost_c: int | None = None
        total_cost_c: int | None = None

        if tx_type in ("OPENING", "PURCHASE"):
            unit_cost_c = _parse_money_cents(
                entry,
                usd_keys=("unit_cost_usd", "cost_per_unit_usd"),
                cents_keys=("unit_cost_cents", "cost_per_unit_cents"),
                context=tx_ctx,
                allow_negative=False,
                allow_zero=True,
                required=False,
                default_cents=None,
            )
            total_cost_c = _parse_money_cents(
                entry,
                usd_keys=("total_cost_usd", "extended_cost_usd"),
                cents_keys=("total_cost_cents", "extended_cost_cents"),
                context=tx_ctx,
                allow_negative=False,
                allow_zero=True,
                required=False,
                default_cents=None,
            )
            if units == 0:
                unit_cost_c = 0 if unit_cost_c is None else unit_cost_c
                total_cost_c = 0 if total_cost_c is None else total_cost_c
            else:
                if unit_cost_c is None and total_cost_c is None:
                    raise ValueError(
                        f"{tx_ctx} ({tx_type}) with units={units} requires unit_cost_usd or total_cost_usd"
                    )
                if unit_cost_c is not None and total_cost_c is None:
                    total_cost_c = units * unit_cost_c
                elif total_cost_c is not None and unit_cost_c is None:
                    unit_cost_c = _round_half_up_fraction(Fraction(total_cost_c, units))
                else:
                    assert unit_cost_c is not None and total_cost_c is not None
                    expected_total = units * unit_cost_c
                    if total_cost_c != expected_total:
                        raise ValueError(
                            f"{tx_ctx} total_cost_cents ({total_cost_c}) != units * unit_cost_cents ({expected_total})"
                        )
        else:
            # SALE event: validate that any stray cost fields aren't malformed negative numbers
            if "unit_cost_usd" in entry and entry["unit_cost_usd"] is not None:
                _parse_money_cents(
                    entry,
                    usd_keys=("unit_cost_usd",),
                    cents_keys=(),
                    context=tx_ctx,
                    allow_negative=False,
                    allow_zero=True,
                )

        parsed.append(
            {
                "date": tx_date or "",
                "type": tx_type,
                "lot_id": lot_id,
                "units": units,
                "unit_cost_cents": unit_cost_c,
                "total_cost_cents": total_cost_c,
                "_orig_idx": idx,
            }
        )

    if dated_count > 0 and undated_count > 0:
        raise ValueError(
            f"{context}.transactions cannot mix dated and undated events"
        )

    if dated_count > 0:
        parsed.sort(
            key=lambda t: (
                str(t["date"]),
                _TX_TYPE_PRIORITY[str(t["type"])],
                int(t["_orig_idx"]),
            )
        )

    return parsed


def _parse_skus(payload: dict[str, Any]) -> list[dict[str, Any]]:
    raw_skus = payload.get("skus")
    if raw_skus is None:
        raw_skus = payload.get("items")
    if raw_skus is None:
        raw_skus = []
    if not isinstance(raw_skus, list):
        raise ValueError(f"skus must be a list, got {type(raw_skus).__name__}")

    parsed_skus: list[dict[str, Any]] = []
    seen_codes: set[str] = set()

    for idx, entry in enumerate(raw_skus):
        ctx = f"skus[{idx}]"
        if not isinstance(entry, dict):
            raise ValueError(f"{ctx} must be a dict, got {type(entry).__name__}")

        raw_code = entry.get("sku")
        if raw_code is None:
            raw_code = entry.get("sku_id")
        if raw_code is None:
            raw_code = entry.get("id")
        sku_code = _clean_single_line(raw_code or "")
        if not sku_code:
            raise ValueError(f"{ctx}.sku must be a non-empty string")
        if sku_code in seen_codes:
            raise ValueError(f"Duplicate sku {sku_code!r} at {ctx}")
        seen_codes.add(sku_code)

        name = _clean_single_line(entry.get("name") or sku_code)
        category = _clean_single_line(entry.get("category") or "General")
        nrv_info = _parse_sku_nrv(entry, ctx)
        transactions = _parse_sku_transactions(entry, sku_code=sku_code, context=ctx)

        parsed_skus.append(
            {
                "sku": sku_code,
                "name": name,
                "category": category,
                "nrv_info": nrv_info,
                "transactions": transactions,
            }
        )

    return parsed_skus


# ---------------------------------------------------------------------------
# Simultaneous 3-Method Perpetual Cost-Flow & ASC 330-10-35 LCNRV Engine
# ---------------------------------------------------------------------------


def _consume_layers(
    layers: list[dict[str, Any]],
    *,
    units_to_sell: int,
    from_end: bool,
) -> int:
    """Consume `units_to_sell` from FIFO (head) or LIFO (tail) lot layers with `0c` drift."""
    remaining = units_to_sell
    sale_cogs_cents = 0

    while remaining > 0:
        layer_idx = len(layers) - 1 if from_end else 0
        layer = layers[layer_idx]
        avail = int(layer["remaining_units"])
        layer_val = int(layer["remaining_value_cents"])
        take = min(remaining, avail)

        if take == avail:
            consumed_c = layer_val
            layers.pop(layer_idx)
        else:
            unit_c = int(layer["unit_cost_cents"])
            if layer_val == avail * unit_c:
                consumed_c = take * unit_c
            else:
                consumed_c = _round_half_up_fraction(Fraction(take * layer_val, avail))
                consumed_c = max(0, min(consumed_c, layer_val))
            layer["remaining_units"] = avail - take
            layer["remaining_value_cents"] = layer_val - consumed_c

        sale_cogs_cents += consumed_c
        remaining -= take

    return sale_cogs_cents


def _serialize_layers(layers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for layer in layers:
        rem_u = int(layer["remaining_units"])
        rem_v = int(layer["remaining_value_cents"])
        unit_c = int(layer["unit_cost_cents"])
        avg_unit_usd = (
            _fraction_to_float_2dp(Fraction(rem_v, rem_u * 100))
            if rem_u > 0
            else 0.0
        )
        out.append(
            {
                "lot_id": str(layer["lot_id"]),
                "date": str(layer["date"]),
                "source_type": str(layer["source_type"]),
                "remaining_units": rem_u,
                "unit_cost_cents": unit_c,
                "unit_cost_usd": _cents_to_usd(unit_c) if rem_v == rem_u * unit_c else avg_unit_usd,
                "remaining_value_cents": rem_v,
                "remaining_value_usd": _cents_to_usd(rem_v),
            }
        )
    return out


def _evaluate_sku(
    sku_spec: dict[str, Any],
    *,
    reporting_method: str,
) -> dict[str, Any]:
    """Run FIFO, LIFO, and Perpetual Moving Weighted-Average simultaneously on one SKU."""
    sku_code = str(sku_spec["sku"])
    name = str(sku_spec["name"])
    category = str(sku_spec["category"])
    nrv_info: dict[str, Any] = sku_spec["nrv_info"]
    transactions: list[dict[str, Any]] = sku_spec["transactions"]

    opening_units = 0
    purchased_units = 0
    sold_units = 0
    opening_inventory_c = 0
    purchases_c = 0

    fifo_layers: list[dict[str, Any]] = []
    lifo_layers: list[dict[str, Any]] = []
    fifo_cogs_c = 0
    lifo_cogs_c = 0

    wac_units = 0
    wac_value_c = 0
    wac_cogs_c = 0

    lot_unit_costs_c: list[int] = []

    for tx in transactions:
        tx_type = str(tx["type"])
        tx_date = str(tx["date"])
        lot_id = str(tx["lot_id"])
        units = int(tx["units"])

        if tx_type in ("OPENING", "PURCHASE"):
            unit_c = int(tx["unit_cost_cents"])
            total_c = int(tx["total_cost_cents"])
            if tx_type == "OPENING":
                opening_units += units
                opening_inventory_c += total_c
            else:
                purchased_units += units
                purchases_c += total_c

            if units > 0:
                lot_unit_costs_c.append(unit_c)
                base_layer = {
                    "lot_id": lot_id,
                    "date": tx_date,
                    "source_type": tx_type,
                    "remaining_units": units,
                    "unit_cost_cents": unit_c,
                    "remaining_value_cents": total_c,
                }
                fifo_layers.append(dict(base_layer))
                lifo_layers.append(dict(base_layer))
                wac_units += units
                wac_value_c += total_c
        else:
            # SALE event — validate perpetual availability before consuming
            if units > wac_units:
                date_label = f" on {tx_date}" if tx_date else ""
                raise ValueError(
                    f"Oversale detected for SKU {sku_code!r}{date_label} ({lot_id}): "
                    f"attempted to sell {units} units with only {wac_units} units available"
                )
            sold_units += units
            if units > 0:
                fifo_cogs_c += _consume_layers(fifo_layers, units_to_sell=units, from_end=False)
                lifo_cogs_c += _consume_layers(lifo_layers, units_to_sell=units, from_end=True)

                if units == wac_units:
                    # Final-unit exhaustion takes exact remaining value -> 0c penny dust
                    sale_wac_c = wac_value_c
                    wac_units = 0
                    wac_value_c = 0
                else:
                    sale_wac_c = _round_half_up_fraction(
                        Fraction(units * wac_value_c, wac_units)
                    )
                    sale_wac_c = max(0, min(sale_wac_c, wac_value_c))
                    wac_units -= units
                    wac_value_c -= sale_wac_c
                wac_cogs_c += sale_wac_c

    gafs_units = opening_units + purchased_units
    ending_units = gafs_units - sold_units
    gafs_c = opening_inventory_c + purchases_c

    fifo_gross_end_c = sum(int(layer["remaining_value_cents"]) for layer in fifo_layers)
    lifo_gross_end_c = sum(int(layer["remaining_value_cents"]) for layer in lifo_layers)
    wac_gross_end_c = wac_value_c

    fifo_end_units = sum(int(layer["remaining_units"]) for layer in fifo_layers)
    lifo_end_units = sum(int(layer["remaining_units"]) for layer in lifo_layers)
    unit_ok = (
        opening_units + purchased_units == sold_units + ending_units
        and ending_units >= 0
        and fifo_end_units == ending_units
        and lifo_end_units == ending_units
        and wac_units == ending_units
    )

    nrv_provided = bool(nrv_info["nrv_provided"])
    est_price_c: int | None = nrv_info["est_selling_price_cents"]
    disposal_c: int | None = nrv_info["selling_disposal_cost_cents"]
    nrv_unit_c: int | None = nrv_info["nrv_per_unit_cents"]
    total_nrv_c: int | None = (
        ending_units * nrv_unit_c if (nrv_provided and nrv_unit_c is not None) else None
    )

    wac_ending_layers: list[dict[str, Any]] = []
    if ending_units > 0:
        wac_avg_unit_c = _round_half_up_fraction(Fraction(wac_gross_end_c, ending_units))
        wac_ending_layers.append(
            {
                "lot_id": f"{sku_code}-WAC-POOL",
                "date": transactions[-1]["date"] if transactions else "",
                "source_type": "WEIGHTED_AVERAGE_POOL",
                "remaining_units": ending_units,
                "unit_cost_cents": wac_avg_unit_c,
                "unit_cost_usd": _fraction_to_float_2dp(Fraction(wac_gross_end_c, ending_units * 100)),
                "remaining_value_cents": wac_gross_end_c,
                "remaining_value_usd": _cents_to_usd(wac_gross_end_c),
            }
        )

    def _build_method_summary(
        method_name: str,
        cogs_c: int,
        gross_end_c: int,
        ending_layers_serialized: list[dict[str, Any]],
    ) -> dict[str, Any]:
        writedown_c = max(0, gross_end_c - total_nrv_c) if total_nrv_c is not None else 0
        net_end_c = gross_end_c - writedown_c
        gafs_ok = (opening_inventory_c + purchases_c) == (cogs_c + gross_end_c)
        lcnrv_ok = net_end_c == (gross_end_c - writedown_c) and writedown_c >= 0 and net_end_c >= 0
        end_unit_usd = (
            _fraction_to_float_2dp(Fraction(gross_end_c, ending_units * 100))
            if ending_units > 0
            else None
        )
        return {
            "method": method_name,
            "cogs_cents": cogs_c,
            "cogs_usd": _cents_to_usd(cogs_c),
            "gross_ending_inventory_cents": gross_end_c,
            "gross_ending_inventory_usd": _cents_to_usd(gross_end_c),
            "lcnrv_writedown_cents": writedown_c,
            "lcnrv_writedown_usd": _cents_to_usd(writedown_c),
            "net_ending_inventory_cents": net_end_c,
            "net_ending_inventory_usd": _cents_to_usd(net_end_c),
            "ending_unit_cost_usd": end_unit_usd,
            "ending_layer_count": len(ending_layers_serialized),
            "ending_layers": ending_layers_serialized,
            "gafs_conservation_verified": gafs_ok,
            "lcnrv_conservation_verified": lcnrv_ok,
        }

    methods_map: dict[str, dict[str, Any]] = {
        "FIFO": _build_method_summary(
            "FIFO", fifo_cogs_c, fifo_gross_end_c, _serialize_layers(fifo_layers)
        ),
        "LIFO": _build_method_summary(
            "LIFO", lifo_cogs_c, lifo_gross_end_c, _serialize_layers(lifo_layers)
        ),
        "WEIGHTED_AVERAGE": _build_method_summary(
            "WEIGHTED_AVERAGE", wac_cogs_c, wac_gross_end_c, wac_ending_layers
        ),
    }

    sku_lifo_reserve_c = fifo_gross_end_c - lifo_gross_end_c
    sku_lifo_ok = sku_lifo_reserve_c == (lifo_cogs_c - fifo_cogs_c)
    sku_gafs_ok = all(bool(m["gafs_conservation_verified"]) for m in methods_map.values())
    sku_lcnrv_ok = all(bool(m["lcnrv_conservation_verified"]) for m in methods_map.values())

    first_lot_c: int | None = lot_unit_costs_c[0] if lot_unit_costs_c else None
    latest_lot_c: int | None = lot_unit_costs_c[-1] if lot_unit_costs_c else None
    inflation_pct: float | None = None
    if len(lot_unit_costs_c) >= 2 and first_lot_c is not None and latest_lot_c is not None and first_lot_c > 0:
        inflation_pct = _fraction_to_float_2dp(
            Fraction((latest_lot_c - first_lot_c) * 100, first_lot_c)
        )

    active = methods_map[reporting_method]

    return {
        "sku": sku_code,
        "name": name,
        "category": category,
        "reporting_method": reporting_method,
        "transaction_count": len(transactions),
        "opening_units": opening_units,
        "purchased_units": purchased_units,
        "gafs_units": gafs_units,
        "sold_units": sold_units,
        "ending_units": ending_units,
        "opening_inventory_cents": opening_inventory_c,
        "opening_inventory_usd": _cents_to_usd(opening_inventory_c),
        "purchases_cents": purchases_c,
        "purchases_usd": _cents_to_usd(purchases_c),
        "gafs_cents": gafs_c,
        "gafs_usd": _cents_to_usd(gafs_c),
        "nrv_provided": nrv_provided,
        "est_selling_price_cents": est_price_c,
        "est_selling_price_usd": _cents_to_usd(est_price_c) if est_price_c is not None else None,
        "selling_disposal_cost_cents": disposal_c,
        "selling_disposal_cost_usd": _cents_to_usd(disposal_c) if disposal_c is not None else None,
        "nrv_per_unit_cents": nrv_unit_c,
        "nrv_per_unit_usd": _cents_to_usd(nrv_unit_c) if nrv_unit_c is not None else None,
        "total_nrv_cents": total_nrv_c,
        "total_nrv_usd": _cents_to_usd(total_nrv_c) if total_nrv_c is not None else None,
        "first_lot_unit_cost_cents": first_lot_c,
        "first_lot_unit_cost_usd": _cents_to_usd(first_lot_c) if first_lot_c is not None else None,
        "latest_lot_unit_cost_cents": latest_lot_c,
        "latest_lot_unit_cost_usd": _cents_to_usd(latest_lot_c) if latest_lot_c is not None else None,
        "unit_cost_inflation_pct": inflation_pct,
        "lifo_reserve_cents": sku_lifo_reserve_c,
        "lifo_reserve_usd": _cents_to_usd(sku_lifo_reserve_c),
        "cogs_cents": int(active["cogs_cents"]),
        "cogs_usd": active["cogs_usd"],
        "gross_ending_inventory_cents": int(active["gross_ending_inventory_cents"]),
        "gross_ending_inventory_usd": active["gross_ending_inventory_usd"],
        "lcnrv_writedown_cents": int(active["lcnrv_writedown_cents"]),
        "lcnrv_writedown_usd": active["lcnrv_writedown_usd"],
        "net_ending_inventory_cents": int(active["net_ending_inventory_cents"]),
        "net_ending_inventory_usd": active["net_ending_inventory_usd"],
        "ending_unit_cost_usd": active["ending_unit_cost_usd"],
        "ending_layers": active["ending_layers"],
        "methods": methods_map,
        "gafs_conservation_verified": sku_gafs_ok,
        "unit_conservation_verified": unit_ok,
        "lifo_reserve_verified": sku_lifo_ok,
        "lcnrv_conservation_verified": sku_lcnrv_ok,
    }


# ---------------------------------------------------------------------------
# Balanced Period CPA Journal Entry Builder
# ---------------------------------------------------------------------------


def _make_journal_line(
    account_code: str,
    *,
    entry_type: str,
    debit_cents: int = 0,
    credit_cents: int = 0,
    memo: str,
    citation: str,
) -> dict[str, Any]:
    acct = INVENTORY_CHART_OF_ACCOUNTS[account_code]
    return {
        "entry_type": entry_type,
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


def _build_period_journal(
    *,
    period: str,
    reporting_method: str,
    cogs_cents: int,
    lcnrv_writedown_cents: int,
) -> tuple[list[dict[str, Any]], int, int, bool]:
    """Build and verify a balanced period ASC 330 COGS & LCNRV CPA journal entry."""
    entries: list[dict[str, Any]] = []

    if cogs_cents > 0:
        entries.append(
            _make_journal_line(
                "5000",
                entry_type="COGS_RECOGNITION",
                debit_cents=cogs_cents,
                memo=f"Recognize {period} Cost of Goods Sold under perpetual {reporting_method}",
                citation=f"[invcost:cogs:{reporting_method.lower()}]",
            )
        )
        entries.append(
            _make_journal_line(
                "1200",
                entry_type="COGS_RECOGNITION",
                credit_cents=cogs_cents,
                memo=f"Relieve Merchandise Inventory for {period} units sold ({reporting_method})",
                citation=f"[invcost:inventory_relief:{reporting_method.lower()}]",
            )
        )

    if lcnrv_writedown_cents > 0:
        entries.append(
            _make_journal_line(
                "5150",
                entry_type="LCNRV_WRITEDOWN",
                debit_cents=lcnrv_writedown_cents,
                memo=f"ASC 330-10-35 Lower of Cost or NRV inventory write-down ({period}, {reporting_method})",
                citation=f"[invcost:lcnrv_loss:{reporting_method.lower()}]",
            )
        )
        entries.append(
            _make_journal_line(
                "1210",
                entry_type="LCNRV_WRITEDOWN",
                credit_cents=lcnrv_writedown_cents,
                memo=f"Establish contra-asset allowance to reduce ending inventory to NRV ({period})",
                citation=f"[invcost:lcnrv_allowance:{reporting_method.lower()}]",
            )
        )

    total_dr_c = sum(int(e["debit_cents"]) for e in entries)
    total_cr_c = sum(int(e["credit_cents"]) for e in entries)
    balanced = total_dr_c == total_cr_c
    return entries, total_dr_c, total_cr_c, balanced


# ---------------------------------------------------------------------------
# Audit Alerts Engine
# ---------------------------------------------------------------------------


def _build_alerts(
    *,
    skus_out: list[dict[str, Any]],
    reporting_method: str,
    fifo_gross_ending_cents: int,
    lifo_reserve_cents: int,
    lifo_tax_shield_cents: int,
    marginal_tax_rate_pct: float,
) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []

    # 1. Per-SKU alerts (LCNRV write-down, unit cost inflation spike, zero ending stock)
    for sku_row in skus_out:
        sku_code = str(sku_row["sku"])
        sku_name = str(sku_row["name"])
        wd_c = int(sku_row["lcnrv_writedown_cents"])
        gross_c = int(sku_row["gross_ending_inventory_cents"])
        net_c = int(sku_row["net_ending_inventory_cents"])

        if wd_c > 0:
            wd_share = (
                (Decimal(wd_c) * _HUNDRED) / Decimal(gross_c) if gross_c > 0 else _HUNDRED
            )
            sev = "CRITICAL" if wd_share >= _LCNRV_CRITICAL_SHARE_PCT else "HIGH"
            nrv_u = sku_row["nrv_per_unit_cents"]
            nrv_str = _fmt_usd(int(nrv_u)) if nrv_u is not None else "N/A"
            alerts.append(
                {
                    "code": "LCNRV_WRITEDOWN_REQUIRED",
                    "severity": sev,
                    "sku": sku_code,
                    "amount_cents": wd_c,
                    "amount_usd": _cents_to_usd(wd_c),
                    "title": f"{sku_code} ASC 330-10-35 LCNRV Write-Down ({_fmt_usd(wd_c)})",
                    "message": (
                        f"{sku_name} ({reporting_method}) carrying cost {_fmt_usd(gross_c)} exceeds "
                        f"total NRV {_fmt_usd(net_c)} ({sku_row['ending_units']} units @ {nrv_str} NRV/unit). "
                        f"Record {_fmt_usd(wd_c)} LCNRV write-down ({_dec_to_float_2dp(wd_share):.2f}% impairment)."
                    ),
                }
            )

        infl = sku_row.get("unit_cost_inflation_pct")
        if infl is not None and Decimal(str(infl)) >= _INFLATION_SPIKE_MEDIUM_PCT:
            sev = "HIGH" if Decimal(str(infl)) >= _INFLATION_SPIKE_HIGH_PCT else "MEDIUM"
            first_c = int(sku_row["first_lot_unit_cost_cents"])
            latest_c = int(sku_row["latest_lot_unit_cost_cents"])
            delta_c = latest_c - first_c
            alerts.append(
                {
                    "code": "UNIT_COST_INFLATION_SPIKE",
                    "severity": sev,
                    "sku": sku_code,
                    "amount_cents": delta_c,
                    "amount_usd": _cents_to_usd(delta_c),
                    "title": f"{sku_code} Supplier Unit Cost Inflation ({infl:+.2f}%)",
                    "message": (
                        f"{sku_name} supplier lot cost rose from {_fmt_usd(first_c)} to "
                        f"{_fmt_usd(latest_c)} ({infl:+.2f}%), widening the FIFO-vs-LIFO valuation gap "
                        f"by {_fmt_usd(int(sku_row['lifo_reserve_cents']), signed=True)}."
                    ),
                }
            )

        if int(sku_row["gafs_units"]) > 0 and int(sku_row["ending_units"]) == 0:
            alerts.append(
                {
                    "code": "ZERO_ENDING_STOCK",
                    "severity": "MEDIUM",
                    "sku": sku_code,
                    "amount_cents": 0,
                    "amount_usd": 0.0,
                    "title": f"{sku_code} Zero Ending Inventory (Full Stockout)",
                    "message": (
                        f"{sku_name} sold through all {sku_row['gafs_units']} available units "
                        f"(0 units / $0.00 ending balance); review replenishment lead times."
                    ),
                }
            )

    # 2. Portfolio-level LIFO Reserve materiality alert
    abs_res_c = abs(lifo_reserve_cents)
    if abs_res_c > 0:
        res_share = (
            (Decimal(abs_res_c) * _HUNDRED) / Decimal(fifo_gross_ending_cents)
            if fifo_gross_ending_cents > 0
            else _ZERO
        )
        if (
            res_share >= _LIFO_RESERVE_MATERIAL_SHARE_PCT
            or abs_res_c >= _LIFO_RESERVE_MATERIAL_ABS_CENTS
        ):
            sev = "HIGH" if res_share >= _LIFO_RESERVE_HIGH_SHARE_PCT else "MEDIUM"
            direction = "an inflationary" if lifo_reserve_cents > 0 else "a deflationary"
            alerts.append(
                {
                    "code": "LIFO_RESERVE_MATERIAL",
                    "severity": sev,
                    "sku": None,
                    "amount_cents": lifo_reserve_cents,
                    "amount_usd": _cents_to_usd(lifo_reserve_cents),
                    "title": f"Material LIFO Reserve ({_fmt_usd(lifo_reserve_cents, signed=True)})",
                    "message": (
                        f"Portfolio exhibits {direction} LIFO reserve of "
                        f"{_fmt_usd(lifo_reserve_cents, signed=True)} "
                        f"({_dec_to_float_2dp(res_share):.2f}% of FIFO gross ending inventory), "
                        f"implying a {_fmt_usd(lifo_tax_shield_cents, signed=True)} tax shield "
                        f"at {marginal_tax_rate_pct:.2f}% marginal tax rate (ASC 330 footnote disclosure)."
                    ),
                }
            )

    return alerts


# ---------------------------------------------------------------------------
# Main Public Audit Entrypoint
# ---------------------------------------------------------------------------


def audit_inventory_costing(
    costing_payload: dict[str, Any] | None = None,
    *,
    demo: bool = False,
    shop_name: str = _DEFAULT_SHOP,
    period: str = _DEFAULT_PERIOD,
    reporting_method: str = _DEFAULT_REPORTING_METHOD,
    marginal_tax_rate_pct: float | Decimal | None = None,
) -> dict[str, Any]:
    """Run deterministic ASC 330 inventory valuation, 3-method COGS comparison & LCNRV audit.

    Pure sidecar: deep-copies `costing_payload` immediately and NEVER mutates caller inputs.
    Simultaneously evaluates Perpetual FIFO, Perpetual LIFO, and Perpetual Moving
    Weighted-Average (`WEIGHTED_AVERAGE`) across every SKU using exact `Decimal` integer-cent
    and rational `Fraction` math (`ROUND_HALF_UP`), proves all 5 exact-cent mathematical
    invariants (`0c` drift), builds a balanced CPA period journal entry (`DR == CR`), and
    anchors all deterministic claims under an RFC-6962 SHA-256 Merkle root.
    """
    _parse_strict_bool(demo, "demo")

    if costing_payload is None:
        if demo:
            working = copy.deepcopy(demo_inventory_costing_payload())
        else:
            raise ValueError("costing_payload is required when demo=False")
    else:
        if not isinstance(costing_payload, dict):
            raise ValueError(
                f"costing_payload must be a dict or None, got {type(costing_payload).__name__}"
            )
        working = copy.deepcopy(costing_payload)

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

    raw_method = (
        reporting_method
        if reporting_method != _DEFAULT_REPORTING_METHOD
        else (
            working.get("reporting_method")
            if working.get("reporting_method") is not None
            else reporting_method
        )
    )
    resolved_method = _parse_reporting_method(raw_method, "reporting_method")

    if marginal_tax_rate_pct is not None:
        tax_rate_dec = _parse_tax_rate_pct(marginal_tax_rate_pct, "marginal_tax_rate_pct")
    elif working.get("marginal_tax_rate_pct") is not None:
        tax_rate_dec = _parse_tax_rate_pct(
            working["marginal_tax_rate_pct"], "marginal_tax_rate_pct"
        )
    else:
        tax_rate_dec = _DEFAULT_TAX_RATE_PCT
    tax_rate_float = _dec_to_float_2dp(tax_rate_dec)

    # 1. Strictly parse & validate SKUs and perpetual transactions
    sku_specs = _parse_skus(working)

    # 2. Evaluate ALL 3 cost-flow methods & ASC 330-10-35 LCNRV on every SKU
    skus_out: list[dict[str, Any]] = [
        _evaluate_sku(spec, reporting_method=resolved_method) for spec in sku_specs
    ]

    # 3. Aggregate Side-by-Side 3-Method Portfolio Comparison
    total_open_units = sum(int(s["opening_units"]) for s in skus_out)
    total_purch_units = sum(int(s["purchased_units"]) for s in skus_out)
    total_gafs_units = sum(int(s["gafs_units"]) for s in skus_out)
    total_sold_units = sum(int(s["sold_units"]) for s in skus_out)
    total_end_units = sum(int(s["ending_units"]) for s in skus_out)

    total_open_c = sum(int(s["opening_inventory_cents"]) for s in skus_out)
    total_purch_c = sum(int(s["purchases_cents"]) for s in skus_out)
    total_gafs_c = total_open_c + total_purch_c

    method_comparison: dict[str, dict[str, Any]] = {}
    for m_name in COSTING_METHODS:
        m_cogs_c = sum(int(s["methods"][m_name]["cogs_cents"]) for s in skus_out)
        m_gross_c = sum(
            int(s["methods"][m_name]["gross_ending_inventory_cents"]) for s in skus_out
        )
        m_wd_c = sum(int(s["methods"][m_name]["lcnrv_writedown_cents"]) for s in skus_out)
        m_net_c = sum(int(s["methods"][m_name]["net_ending_inventory_cents"]) for s in skus_out)
        m_gafs_ok = (total_open_c + total_purch_c) == (m_cogs_c + m_gross_c)
        m_lcnrv_ok = m_net_c == (m_gross_c - m_wd_c) and m_wd_c >= 0 and m_net_c >= 0
        method_comparison[m_name] = {
            "method": m_name,
            "opening_units": total_open_units,
            "purchased_units": total_purch_units,
            "gafs_units": total_gafs_units,
            "sold_units": total_sold_units,
            "ending_units": total_end_units,
            "opening_inventory_cents": total_open_c,
            "opening_inventory_usd": _cents_to_usd(total_open_c),
            "purchases_cents": total_purch_c,
            "purchases_usd": _cents_to_usd(total_purch_c),
            "gafs_cents": total_gafs_c,
            "gafs_usd": _cents_to_usd(total_gafs_c),
            "cogs_cents": m_cogs_c,
            "cogs_usd": _cents_to_usd(m_cogs_c),
            "gross_ending_inventory_cents": m_gross_c,
            "gross_ending_inventory_usd": _cents_to_usd(m_gross_c),
            "lcnrv_writedown_cents": m_wd_c,
            "lcnrv_writedown_usd": _cents_to_usd(m_wd_c),
            "net_ending_inventory_cents": m_net_c,
            "net_ending_inventory_usd": _cents_to_usd(m_net_c),
            "gafs_conservation_verified": m_gafs_ok,
            "lcnrv_conservation_verified": m_lcnrv_ok,
        }

    # 4. LIFO Reserve & Tax Shield
    fifo_tot = method_comparison["FIFO"]
    lifo_tot = method_comparison["LIFO"]
    lifo_reserve_c = int(fifo_tot["gross_ending_inventory_cents"]) - int(
        lifo_tot["gross_ending_inventory_cents"]
    )
    lifo_tax_shield_c = _round_int_half_up((Decimal(lifo_reserve_c) * tax_rate_dec) / _HUNDRED)

    # 5. Active Reporting Method Summary
    active_tot = method_comparison[resolved_method]
    writedown_sku_count = sum(1 for s in skus_out if int(s["lcnrv_writedown_cents"]) > 0)
    stockout_sku_count = sum(
        1 for s in skus_out if int(s["gafs_units"]) > 0 and int(s["ending_units"]) == 0
    )
    reporting_summary: dict[str, Any] = {
        **active_tot,
        "sku_count": len(skus_out),
        "writedown_sku_count": writedown_sku_count,
        "stockout_sku_count": stockout_sku_count,
        "lifo_reserve_cents": lifo_reserve_c,
        "lifo_reserve_usd": _cents_to_usd(lifo_reserve_c),
        "lifo_tax_shield_cents": lifo_tax_shield_c,
        "lifo_tax_shield_usd": _cents_to_usd(lifo_tax_shield_c),
        "marginal_tax_rate_pct": tax_rate_float,
    }

    # 6. Balanced Period CPA Journal Entry (for active reporting_method)
    journal_entries, total_dr_c, total_cr_c, journal_balanced = _build_period_journal(
        period=resolved_period,
        reporting_method=resolved_method,
        cogs_cents=int(active_tot["cogs_cents"]),
        lcnrv_writedown_cents=int(active_tot["lcnrv_writedown_cents"]),
    )

    # 7. Strict 5-Way Mathematical Conservation Proofs (0c tolerance)
    gafs_conservation_verified = (
        all(bool(s["gafs_conservation_verified"]) for s in skus_out)
        and all(bool(m["gafs_conservation_verified"]) for m in method_comparison.values())
        and all(
            int(s["opening_inventory_cents"]) + int(s["purchases_cents"])
            == int(s["methods"][m_name]["cogs_cents"])
            + int(s["methods"][m_name]["gross_ending_inventory_cents"])
            for s in skus_out
            for m_name in COSTING_METHODS
        )
    )
    unit_conservation_verified = (
        all(bool(s["unit_conservation_verified"]) for s in skus_out)
        and (total_open_units + total_purch_units == total_sold_units + total_end_units)
        and total_end_units >= 0
    )
    lifo_reserve_verified = (
        all(bool(s["lifo_reserve_verified"]) for s in skus_out)
        and lifo_reserve_c
        == (int(fifo_tot["gross_ending_inventory_cents"]) - int(lifo_tot["gross_ending_inventory_cents"]))
        and (int(lifo_tot["cogs_cents"]) - int(fifo_tot["cogs_cents"])) == lifo_reserve_c
        and sum(int(s["lifo_reserve_cents"]) for s in skus_out) == lifo_reserve_c
    )
    lcnrv_conservation_verified = (
        all(bool(s["lcnrv_conservation_verified"]) for s in skus_out)
        and all(bool(m["lcnrv_conservation_verified"]) for m in method_comparison.values())
        and all(
            int(s["methods"][m_name]["net_ending_inventory_cents"])
            == int(s["methods"][m_name]["gross_ending_inventory_cents"])
            - int(s["methods"][m_name]["lcnrv_writedown_cents"])
            for s in skus_out
            for m_name in COSTING_METHODS
        )
    )

    if not gafs_conservation_verified:
        raise AssertionError("ASC 330 GAFS conservation invariant violated")
    if not unit_conservation_verified:
        raise AssertionError("Inventory unit conservation invariant violated")
    if not lifo_reserve_verified:
        raise AssertionError("LIFO Reserve accounting duality invariant violated")
    if not lcnrv_conservation_verified:
        raise AssertionError("ASC 330-10-35 LCNRV conservation invariant violated")
    if not journal_balanced:
        raise AssertionError(
            f"Inventory CPA journal out of balance: DR {total_dr_c} != CR {total_cr_c}"
        )

    # 8. Status Classification & Audit Alerts
    active_wd_c = int(active_tot["lcnrv_writedown_cents"])
    status = "WRITEDOWN_ACTION_REQUIRED" if active_wd_c > 0 else "AUDIT_READY"

    alerts = _build_alerts(
        skus_out=skus_out,
        reporting_method=resolved_method,
        fifo_gross_ending_cents=int(fifo_tot["gross_ending_inventory_cents"]),
        lifo_reserve_cents=lifo_reserve_c,
        lifo_tax_shield_cents=lifo_tax_shield_c,
        marginal_tax_rate_pct=tax_rate_float,
    )

    # 9. Deterministic, SKU-Order-Invariant RFC-6962 SHA-256 Merkle Root (excludes generated_at)
    merkle_claims: list[dict[str, Any]] = [
        {
            "claim_type": "invcost_header",
            "schema_version": SCHEMA_VERSION,
            "shop_name": resolved_shop,
            "period": resolved_period,
            "reporting_method": resolved_method,
            "marginal_tax_rate_pct": tax_rate_float,
            "status": status,
            "lifo_reserve_cents": lifo_reserve_c,
            "lifo_tax_shield_cents": lifo_tax_shield_c,
            "gafs_conservation_verified": gafs_conservation_verified,
            "unit_conservation_verified": unit_conservation_verified,
            "lifo_reserve_verified": lifo_reserve_verified,
            "lcnrv_conservation_verified": lcnrv_conservation_verified,
            "journal_balanced": journal_balanced,
            "method_comparison": method_comparison,
            "reporting_summary": reporting_summary,
        }
    ]
    for s in sorted(skus_out, key=lambda item: str(item["sku"])):
        merkle_claims.append({"claim_type": "sku", "data": s})
    merkle_claims.append(
        {
            "claim_type": "invcost_journal",
            "total_debits_cents": total_dr_c,
            "total_credits_cents": total_cr_c,
            "journal_balanced": journal_balanced,
            "entries": journal_entries,
        }
    )
    merkle_claims.append(
        {
            "claim_type": "invcost_alerts",
            "alerts": sorted(
                alerts,
                key=lambda a: (
                    str(a["code"]),
                    str(a.get("sku") or ""),
                    str(a["severity"]),
                ),
            ),
        }
    )

    leaf_hashes = [_hash_leaf(_canonical_json(claim)) for claim in merkle_claims]
    invcost_merkle_root = _merkle_root(leaf_hashes)

    # 10. Executive Summary Strings
    active_cogs_c = int(active_tot["cogs_cents"])
    active_gross_c = int(active_tot["gross_ending_inventory_cents"])
    active_net_c = int(active_tot["net_ending_inventory_cents"])

    summary = (
        f"{resolved_shop} ASC 330 Inventory Audit ({resolved_period}, {resolved_method}) [{status}]: "
        f"{len(skus_out)} SKU(s) | GAFS {_fmt_usd(total_gafs_c)} ({total_gafs_units} units) | "
        f"COGS {_fmt_usd(active_cogs_c)} | Gross Ending {_fmt_usd(active_gross_c)} | "
        f"LCNRV Write-Down {_fmt_usd(active_wd_c)} | Net Ending {_fmt_usd(active_net_c)} | "
        f"LIFO Reserve {_fmt_usd(lifo_reserve_c, signed=True)} "
        f"(Tax Shield {_fmt_usd(lifo_tax_shield_c, signed=True)} @ {tax_rate_float:.2f}%)"
    )
    summary_text = (
        f"{summary}. Side-by-side COGS: FIFO {_fmt_usd(int(fifo_tot['cogs_cents']))} vs "
        f"LIFO {_fmt_usd(int(lifo_tot['cogs_cents']))} vs "
        f"WAC {_fmt_usd(int(method_comparison['WEIGHTED_AVERAGE']['cogs_cents']))}; "
        f"CPA Journal balanced at DR {_fmt_usd(total_dr_c)} == CR {_fmt_usd(total_cr_c)}; "
        f"{len(alerts)} audit alert(s) raised."
    )

    generated_at = datetime.now(timezone.utc).isoformat()

    result: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "shop_name": resolved_shop,
        "period": resolved_period,
        "reporting_method": resolved_method,
        "marginal_tax_rate_pct": tax_rate_float,
        "generated_at": generated_at,
        "status": status,
        "summary": summary,
        "summary_text": summary_text,
        "method_comparison": method_comparison,
        "lifo_reserve_usd": _cents_to_usd(lifo_reserve_c),
        "lifo_reserve_cents": lifo_reserve_c,
        "lifo_tax_shield_usd": _cents_to_usd(lifo_tax_shield_c),
        "lifo_tax_shield_cents": lifo_tax_shield_c,
        "reporting_summary": reporting_summary,
        "skus": skus_out,
        "journal_entries": journal_entries,
        "total_debits_cents": total_dr_c,
        "total_credits_cents": total_cr_c,
        "total_debits_usd": _cents_to_usd(total_dr_c),
        "total_credits_usd": _cents_to_usd(total_cr_c),
        "alerts": alerts,
        "gafs_conservation_verified": gafs_conservation_verified,
        "unit_conservation_verified": unit_conservation_verified,
        "lifo_reserve_verified": lifo_reserve_verified,
        "lcnrv_conservation_verified": lcnrv_conservation_verified,
        "journal_balanced": journal_balanced,
        "merkle_leaf_count": len(leaf_hashes),
        "invcost_merkle_root": invcost_merkle_root,
        "deterministic": True,
        "offline": True,
        "free": True,
    }
    result["rendered_markdown"] = format_inventory_costing_markdown(result)
    return result


# ---------------------------------------------------------------------------
# Pipe-Safe GitHub-Flavored Markdown Executive & CPA Audit Renderer
# ---------------------------------------------------------------------------


def format_inventory_costing_markdown(result: dict[str, Any]) -> str:
    """Render a CPA/CFO-ready, pipe-safe GitHub-flavored Markdown ASC 330 audit package."""
    rep = _as_dict(result)
    shop = _md_escape(rep.get("shop_name") or _DEFAULT_SHOP)
    period = _md_escape(rep.get("period") or _DEFAULT_PERIOD)
    schema = _md_escape(rep.get("schema_version") or SCHEMA_VERSION)
    method = _md_escape(rep.get("reporting_method") or _DEFAULT_REPORTING_METHOD)
    status = _md_escape(rep.get("status") or "AUDIT_READY")
    summary = _clean_single_line(rep.get("summary") or rep.get("summary_text") or "")
    merkle = _md_escape(rep.get("invcost_merkle_root") or "")
    tax_rate = _opt_float(rep, "marginal_tax_rate_pct")

    rs = _as_dict(rep.get("reporting_summary"))
    comp = _as_dict(rep.get("method_comparison"))
    skus = [s for s in (rep.get("skus") or []) if isinstance(s, dict)]
    journal_entries = [j for j in (rep.get("journal_entries") or []) if isinstance(j, dict)]
    alerts = [a for a in (rep.get("alerts") or []) if isinstance(a, dict)]

    open_c = _cents_field(rs, "opening_inventory_cents", "opening_inventory_usd")
    purch_c = _cents_field(rs, "purchases_cents", "purchases_usd")
    gafs_c = _cents_field(rs, "gafs_cents", "gafs_usd")
    cogs_c = _cents_field(rs, "cogs_cents", "cogs_usd")
    gross_c = _cents_field(rs, "gross_ending_inventory_cents", "gross_ending_inventory_usd")
    wd_c = _cents_field(rs, "lcnrv_writedown_cents", "lcnrv_writedown_usd")
    net_c = _cents_field(rs, "net_ending_inventory_cents", "net_ending_inventory_usd")
    lifo_res_c = _cents_field(rep, "lifo_reserve_cents", "lifo_reserve_usd")
    lifo_shield_c = _cents_field(rep, "lifo_tax_shield_cents", "lifo_tax_shield_usd")

    def _badge(flag: bool) -> str:
        return "PASS (`0c`)" if flag else "FAIL"

    def _unit_badge(flag: bool) -> str:
        return "PASS (`0`)" if flag else "FAIL"

    lines: list[str] = [
        f"## Omni-One ASC 330 Inventory Valuation & COGS Cost-Flow Audit: {shop}",
        "",
        f"> **{summary or f'ASC 330 inventory costing audit ({status})'}**",
        "",
        (
            f"- **Status**: `{status}` | **Period**: `{period}` | "
            f"**Reporting Method**: `{method}` | **SKUs**: `{len(skus)}` | "
            f"**Tax Rate**: `{_fmt_pct(tax_rate)}` | **Schema**: `{schema}`"
        ),
        (
            f"- **GAFS Rollforward (`{method}`)**: Opening **`{_fmt_usd(open_c)}`** + "
            f"Purchases **`{_fmt_usd(purch_c)}`** = GAFS **`{_fmt_usd(gafs_c)}`** -> "
            f"COGS **`{_fmt_usd(cogs_c)}`** + Gross Ending **`{_fmt_usd(gross_c)}`**"
        ),
        (
            f"- **ASC 330-10-35 LCNRV & LIFO Reserve**: LCNRV Write-Down **`{_fmt_usd(wd_c)}`** -> "
            f"Net Ending Inventory **`{_fmt_usd(net_c)}`** | "
            f"LIFO Reserve **`{_fmt_usd(lifo_res_c, signed=True)}`** | "
            f"LIFO Tax Shield **`{_fmt_usd(lifo_shield_c, signed=True)}`**"
        ),
        (
            f"- **5-Way Exact-Cent ASC 330 Proofs**: "
            f"GAFS {_badge(bool(rep.get('gafs_conservation_verified')))} | "
            f"Units {_unit_badge(bool(rep.get('unit_conservation_verified')))} | "
            f"LIFO Duality {_badge(bool(rep.get('lifo_reserve_verified')))} | "
            f"LCNRV {_badge(bool(rep.get('lcnrv_conservation_verified')))} | "
            f"CPA Journal {_badge(bool(rep.get('journal_balanced')))}"
        ),
        f"- **RFC-6962 InvCost Merkle Root**: `{merkle}`",
    ]

    # Section 1: Side-by-Side 3-Method Cost-Flow Comparison
    lines.extend(["", "### 1. Side-by-Side 3-Method Cost-Flow Comparison (`FIFO` vs `LIFO` vs `WEIGHTED_AVERAGE`)", ""])
    if not comp:
        lines.append("_No cost-flow method comparison data available._")
    else:
        lines.extend(
            [
                "| Cost-Flow Method | Opening | Purchases | GAFS | Period COGS | Gross Ending | LCNRV Write-Down | Net Ending | GAFS Tie-Out |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        for m_name in COSTING_METHODS:
            mrow = _as_dict(comp.get(m_name))
            if not mrow:
                continue
            m_lbl = f"**`{m_name}`** *(active)*" if m_name == method else f"`{m_name}`"
            mo_c = _cents_field(mrow, "opening_inventory_cents", "opening_inventory_usd")
            mp_c = _cents_field(mrow, "purchases_cents", "purchases_usd")
            mg_c = _cents_field(mrow, "gafs_cents", "gafs_usd")
            mc_c = _cents_field(mrow, "cogs_cents", "cogs_usd")
            mge_c = _cents_field(mrow, "gross_ending_inventory_cents", "gross_ending_inventory_usd")
            mwd_c = _cents_field(mrow, "lcnrv_writedown_cents", "lcnrv_writedown_usd")
            mne_c = _cents_field(mrow, "net_ending_inventory_cents", "net_ending_inventory_usd")
            ok_s = _badge(bool(mrow.get("gafs_conservation_verified")))
            lines.append(
                f"| {m_lbl} | {_fmt_usd(mo_c)} | {_fmt_usd(mp_c)} | {_fmt_usd(mg_c)} | "
                f"**{_fmt_usd(mc_c)}** | {_fmt_usd(mge_c)} | {_fmt_usd(mwd_c)} | "
                f"**{_fmt_usd(mne_c)}** | {ok_s} |"
            )

    # Section 2: Per-SKU Inventory Valuation & LCNRV Schedule
    lines.extend(["", f"### 2. Per-SKU Inventory Valuation & ASC 330-10-35 LCNRV Schedule (`{len(skus)}` SKU(s))", ""])
    if not skus:
        lines.append("_No SKUs in this inventory costing period._")
    else:
        lines.extend(
            [
                "| SKU | Name | Units (O/P/S/E) | GAFS | FIFO COGS | LIFO COGS | WAC COGS | NRV/Unit | Active Gross End | Active Write-Down | Active Net End | LIFO Reserve |",
                "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for s in skus:
            scode = _md_escape(s.get("sku") or "")
            sname = _md_escape(s.get("name") or "")
            u_str = (
                f"{_safe_int(s.get('opening_units'))}/"
                f"{_safe_int(s.get('purchased_units'))}/"
                f"{_safe_int(s.get('sold_units'))}/"
                f"**{_safe_int(s.get('ending_units'))}**"
            )
            sgafs_c = _cents_field(s, "gafs_cents", "gafs_usd")
            sm = _as_dict(s.get("methods"))
            sf_cogs = _cents_field(_as_dict(sm.get("FIFO")), "cogs_cents", "cogs_usd")
            sl_cogs = _cents_field(_as_dict(sm.get("LIFO")), "cogs_cents", "cogs_usd")
            sw_cogs = _cents_field(_as_dict(sm.get("WEIGHTED_AVERAGE")), "cogs_cents", "cogs_usd")
            nrv_raw = s.get("nrv_per_unit_cents")
            nrv_str = _fmt_usd(int(nrv_raw)) if isinstance(nrv_raw, int) and not isinstance(nrv_raw, bool) else "N/A"
            sgross_c = _cents_field(s, "gross_ending_inventory_cents", "gross_ending_inventory_usd")
            swd_c = _cents_field(s, "lcnrv_writedown_cents", "lcnrv_writedown_usd")
            snet_c = _cents_field(s, "net_ending_inventory_cents", "net_ending_inventory_usd")
            sres_c = _cents_field(s, "lifo_reserve_cents", "lifo_reserve_usd")
            lines.append(
                f"| `{scode}` | {sname} | {u_str} | {_fmt_usd(sgafs_c)} | "
                f"{_fmt_usd(sf_cogs)} | {_fmt_usd(sl_cogs)} | {_fmt_usd(sw_cogs)} | "
                f"{nrv_str} | {_fmt_usd(sgross_c)} | {_fmt_usd(swd_c)} | "
                f"**{_fmt_usd(snet_c)}** | {_fmt_usd(sres_c, signed=True)} |"
            )

    # Section 3: Ending Lot Layers (Active Method)
    lines.extend(["", f"### 3. Ending Inventory Lot Layers (`{method}`)", ""])
    has_layers = any(bool(s.get("ending_layers")) for s in skus)
    if not has_layers:
        lines.append("_No remaining ending inventory layers._")
    else:
        lines.extend(
            [
                "| SKU | Lot ID | Date | Source | Remaining Units | Unit Cost | Carrying Value |",
                "| --- | --- | --- | --- | ---: | ---: | ---: |",
            ]
        )
        for s in skus:
            scode = _md_escape(s.get("sku") or "")
            layers = [ln for ln in (s.get("ending_layers") or []) if isinstance(ln, dict)]
            for ln in layers:
                lid = _md_escape(ln.get("lot_id") or "")
                ldate = _md_escape(ln.get("date") or "-")
                lsrc = _md_escape(ln.get("source_type") or "")
                lunits = _safe_int(ln.get("remaining_units"))
                luc = _opt_float(ln, "unit_cost_usd")
                luc_str = f"${luc:,.2f}" if luc is not None else "$0.00"
                lval_c = _cents_field(ln, "remaining_value_cents", "remaining_value_usd")
                lines.append(
                    f"| `{scode}` | `{lid}` | `{ldate}` | `{lsrc}` | {lunits} | {luc_str} | **{_fmt_usd(lval_c)}** |"
                )

    # Section 4: Balanced Period CPA Journal Entry
    lines.extend(["", f"### 4. Balanced Period CPA Journal Entry (`{period}`, `{method}`)", ""])
    if not journal_entries:
        lines.append(f"_No COGS or LCNRV write-down journal entries posted for `{period}` (`$0.00` DR == `$0.00` CR)._")
    else:
        lines.extend(
            [
                "| Entry Type | Account | Account Name | Type | Debit | Credit | Memo |",
                "| --- | --- | --- | --- | ---: | ---: | --- |",
            ]
        )
        sum_dr_c = 0
        sum_cr_c = 0
        for entry in journal_entries:
            etype = _md_escape(entry.get("entry_type") or "")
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
            lines.append(
                f"| `{etype}` | `{acode}` | {aname} | `{atype}` | {dr_s} | {cr_s} | {memo} |"
            )
        lines.append(
            f"| **TOTAL** | | **Balanced ASC 330 Period Journal (`0c` drift)** | | "
            f"**{_fmt_usd(sum_dr_c)}** | **{_fmt_usd(sum_cr_c)}** | |"
        )

    # Section 5: ASC 330 Audit Alerts & Disclosures
    lines.extend(["", f"### 5. ASC 330 Audit Alerts & Disclosures (`{len(alerts)}`)", ""])
    if not alerts:
        lines.append("_No inventory valuation, inflation, or stockout alerts raised._")
    else:
        lines.extend(
            [
                "| Severity | Code | SKU | Impact | Title | Detail |",
                "| --- | --- | --- | ---: | --- | --- |",
            ]
        )
        for alert in alerts:
            sev = _md_escape(alert.get("severity") or "INFO").upper()
            code = _md_escape(alert.get("code") or "")
            sku_lbl = _md_escape(alert.get("sku") or "PORTFOLIO")
            amt_c = _cents_field(alert, "amount_cents", "amount_usd")
            title = _md_escape(alert.get("title") or "")
            msg = _md_escape(alert.get("message") or "")
            lines.append(
                f"| `{sev}` | `{code}` | `{sku_lbl}` | {_fmt_usd(amt_c, signed=amt_c < 0)} | **{title}** | {msg} |"
            )

    # Section 6: Cryptographic Integrity Anchor
    lines.extend(
        [
            "",
            "### 6. Cryptographic Integrity Anchor (RFC-6962 SHA-256)",
            "",
            f"- **InvCost Merkle Root**: `{merkle}`",
            (
                f"- **Conservation Proofs**: "
                f"GAFS {_badge(bool(rep.get('gafs_conservation_verified')))} | "
                f"Units {_unit_badge(bool(rep.get('unit_conservation_verified')))} | "
                f"LIFO Duality {_badge(bool(rep.get('lifo_reserve_verified')))} | "
                f"LCNRV {_badge(bool(rep.get('lcnrv_conservation_verified')))} | "
                f"Journal {_badge(bool(rep.get('journal_balanced')))}"
            ),
        ]
    )

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "SCHEMA_VERSION",
    "COSTING_METHODS",
    "TRANSACTION_TYPES",
    "INVENTORY_COSTING_STATUSES",
    "ALERT_CODES",
    "ALERT_SEVERITIES",
    "INVENTORY_CHART_OF_ACCOUNTS",
    "demo_inventory_costing_payload",
    "audit_inventory_costing",
    "format_inventory_costing_markdown",
]
