"""
Deterministic Corporate Treasury, FDIC Sweep & T-Bill Yield Ladder Optimizer (`treasury-1.0`).
==============================================================================================
Pure deterministic, stdlib-only, offline, $0 exact-`Decimal` / exact-`Fraction` corporate
treasury, FDIC charter-exposure auditing, insured sweep routing, US Treasury Bill ACT/360
yield-ladder optimization, and state-tax-equivalent yield engine for CFOs, controllers,
commerce operators, and CPAs.

Capabilities:
  1. Multi-Bank Pre-Sweep Cash & FDIC Charter Exposure Audit:
       - Aggregates depository balances per FDIC-insured bank charter against the statutory
         `$250,000.00` per-charter cap (`FDIC_INSURANCE_CAP_USD`), quantifying exact
         `uninsured_exposure_cents`, single-bank concentration share, and pre-sweep gross &
         after-tax annualized yield.
  2. Deterministic Operating Liquidity & Zero-Uninsured-Exposure Sweep Engine:
       - Preserves `min(max(operating_cash_floor, upcoming_30d_obligations), total_cash)` in
         immediately liquid `T+0` accounts while strictly enforcing `<= fdic_cap_per_charter`
         at every depository bank charter (spilling excess operating liquidity into `T+0`
         `GOV_MMF` or `FDIC_SWEEP_NETWORK` destinations).
       - Deploys excess cash across a `T+0` Treasury liquidity buffer plus a maturity-laddered
         US Treasury Bill sleeve (`4W` / `13W` / `26W`) via exact rational (`fractions.Fraction`)
         Hamilton Largest-Remainder apportionment (`0c` conservation drift).
  3. Institutional ACT/360 US Treasury Bill Pricing & State-Tax Exemption Math:
       - Computes exact ACT/360 discount price per `$100` par (`100 * (1 - r * d / 360)`),
         implied par maturity face value, maturity discount earned (`face - cost`), and
         ACT/365 Bond Equivalent Yield (BEY).
       - Models US Treasury & 100%-Treasury Government MMF exemption from state & local
         income taxes, reporting exact **After-Tax Annual Yield**, **State-Tax-Equivalent
         Yield (TEY = yield / (1 - state_tax_rate))**, **State Tax Saved**, and **Incremental
         Annual Cash Earned** (gross and after-tax).
  4. Exact Transfer Matching & Balanced CPA Treasury Transfer Journal (`DR == CR`, `0c` drift):
       - Emits deterministic source-to-destination transfer instructions (`XFER-001`, ...)
         verified by exact balance simulation (`pre + inflows - outflows == post`, `0c` drift).
       - Generates a balanced CPA double-entry General Ledger transfer journal
         (`DR Destination Treasury/Sweep GL`, `CR Source Checking/Savings GL`).
  5. 5-Way Exact-Cent Mathematical Invariants & RFC-6962 SHA-256 Merkle Anchor:
       - `sweep_conservation_verified` (`sum(post_cents) == sum(pre_cents) == total_cash_cents`)
       - `transfer_conservation_verified` (`sum(out) == sum(in)` and exact simulated post-state)
       - `fdic_compliance_verified` (every depository charter `<= fdic_cap` & `uninsured == 0`)
       - `liquidity_floor_verified` (`post_t0_liquid >= min(required_liquid, total_cash)`)
       - `journal_balanced` (`total_debits_cents == total_credits_cents`)
       - `treasury_merkle_root`: 64-char hex RFC-6962 SHA-256 Merkle root (`0x00` leaf /
         `0x01` internal node over RFC-8785 JCS canonical claims, excluding `generated_at`).

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent arithmetic (`ROUND_HALF_UP`) & exact `Fraction`
  Hamilton Largest-Remainder apportionment: zero floating-point drift.
- Pure sidecar: NEVER mutates caller `treasury_payload` (`copy.deepcopy`).
- Zero third-party dependencies (Python stdlib only), zero LLM spend, offline, $0,
  Python 3.10-3.12 compatible (`datetime.now(timezone.utc)`).
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from collections.abc import Sequence
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from fractions import Fraction
from typing import Any

SCHEMA_VERSION = "treasury-1.0"
TREASURY_SCHEMA_VERSION = SCHEMA_VERSION

FDIC_INSURANCE_CAP_USD = 250000.0
FDIC_INSURANCE_CAP_CENTS = 25_000_000

TREASURY_STATUSES: tuple[str, ...] = (
    "OPTIMIZED",
    "SWEEP_ACTION_RECOMMENDED",
    "FDIC_RISK_CRITICAL",
)

DEPOSITORY_ACCOUNT_TYPES: tuple[str, ...] = (
    "DEPOSITORY_CHECKING",
    "DEPOSITORY_SAVINGS",
)

DESTINATION_TYPES: tuple[str, ...] = (
    "FDIC_SWEEP_NETWORK",
    "GOV_MMF",
    "US_TBILL",
)

ACCOUNT_TYPES: tuple[str, ...] = DEPOSITORY_ACCOUNT_TYPES + DESTINATION_TYPES

ALERT_CODES: tuple[str, ...] = (
    "UNINSURED_DEPOSIT_RISK",
    "IDLE_CASH_YIELD_DRAG",
    "STATE_TAX_EXEMPT_TREASURY_UPSIDE",
    "CONCENTRATION_SINGLE_BANK",
)

ALERT_SEVERITIES: tuple[str, ...] = (
    "CRITICAL",
    "HIGH",
    "MEDIUM",
    "INFO",
)

TREASURY_CHART_OF_ACCOUNTS: dict[str, dict[str, str]] = {
    "1010": {
        "code": "1010",
        "name": "Operating Checking Cash",
        "account_type": "ASSET",
    },
    "1015": {
        "code": "1015",
        "name": "Payroll Clearing Cash",
        "account_type": "ASSET",
    },
    "1020": {
        "code": "1020",
        "name": "Bank Reserve Savings",
        "account_type": "ASSET",
    },
    "1030": {
        "code": "1030",
        "name": "FDIC Insured Cash Sweep Network",
        "account_type": "ASSET",
    },
    "1040": {
        "code": "1040",
        "name": "US Government Money Market Fund (T+0)",
        "account_type": "ASSET",
    },
    "1050": {
        "code": "1050",
        "name": "Short-Term US Treasury Bills (4W / 13W / 26W)",
        "account_type": "ASSET",
    },
}

_ZERO = Decimal(0)
_ONE = Decimal(1)
_CENT = Decimal("0.01")
_PRICE_6DP = Decimal("0.000001")
_HUNDRED = Decimal(100)
_DAYS_360 = Decimal(360)
_DAYS_365 = Decimal(365)

_DEFAULT_SHOP = "our shop"
_DEFAULT_AS_OF_DATE = "2026-12-07"
_DEFAULT_LIQUIDITY_TRANCHE_PCT = Decimal("20.00")

# Alert & status calibration thresholds
_CRITICAL_UNINSURED_SHARE_PCT = Decimal("25.00")
_CRITICAL_UNINSURED_CENTS = 25_000_000  # $250,000.00
_CONCENTRATION_HIGH_PCT = Decimal("50.00")
_CONCENTRATION_CRITICAL_PCT = Decimal("80.00")
_IDLE_YIELD_DRAG_MIN_BPS = 50
_IDLE_YIELD_DRAG_MIN_CENTS = 100_000  # $1,000.00/yr
_IDLE_YIELD_DRAG_HIGH_CENTS = 1_000_000  # $10,000.00/yr
_IDLE_YIELD_DRAG_HIGH_BPS = 200

_ISO_DATE_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$")

_LEAF_PREFIX = b"\x00"
_NODE_PREFIX = b"\x01"
_EMPTY_MERKLE_ROOT = hashlib.sha256(b"OMNI-ONE:TREASURY:EMPTY").hexdigest()


# ---------------------------------------------------------------------------
# Exact Decimal, Fraction, Date, Validation & Display Formatting Helpers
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


def _parse_iso_date(value: Any, name: str) -> date:
    """Strictly validate and parse a `YYYY-MM-DD` calendar date string."""
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a 'YYYY-MM-DD' string, got {value!r}")
    cleaned = value.strip()
    if not _ISO_DATE_RE.match(cleaned):
        raise ValueError(f"{name} must match 'YYYY-MM-DD', got {value!r}")
    try:
        parsed = date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValueError(f"{name} is not a valid calendar date: {value!r}") from exc
    if parsed.year < 1900 or parsed.year > 2999:
        raise ValueError(f"{name} year out of supported range [1900, 2999], got {value!r}")
    return parsed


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


def _dec_to_float_6dp(value: Decimal) -> float:
    q = value.quantize(_PRICE_6DP, rounding=ROUND_HALF_UP)
    return 0.0 if q == _ZERO else float(q)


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
    """Strictly parse a non-negative monetary amount from `*_usd` or `*_cents` keys into integer cents."""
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
            return _parse_strict_int(row[ck], f"{context}.{ck}", min_value=min_v)
    if required:
        raise ValueError(f"{context} missing required monetary field {usd_keys[0]}")
    return default_cents


def _parse_rate_pct(
    value: Any,
    name: str,
    *,
    min_pct: Decimal = _ZERO,
    max_pct: Decimal = _HUNDRED,
    strict_upper: bool = False,
) -> Decimal:
    """Strictly parse a percentage scalar in `[min_pct, max_pct]` (or `[min_pct, max_pct)`)."""
    dec = _parse_strict_decimal(value, name)
    if dec < min_pct:
        raise ValueError(f"{name} must be >= {min_pct}, got {value!r}")
    if strict_upper:
        if dec >= max_pct:
            raise ValueError(f"{name} must be < {max_pct}, got {value!r}")
    else:
        if dec > max_pct:
            raise ValueError(f"{name} must be <= {max_pct}, got {value!r}")
    return dec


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


def _fmt_bps(bps: int, *, signed: bool = True) -> str:
    if signed:
        sign = "+" if bps >= 0 else "-"
        return f"{sign}{abs(bps)} bps"
    return f"{bps} bps"


def _cents_field(mapping: dict[str, Any], cents_key: str, usd_key: str) -> int:
    """Lenient cent extractor used exclusively by Markdown display renderers."""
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


def _apportion_hamilton_capped(
    total_units: int,
    weights: Sequence[Decimal],
    capacities: Sequence[int | None],
) -> tuple[list[int], int]:
    """Apportion `total_units` via iterative capacity-constrained Hamilton Largest-Remainder.

    Guarantees `0 <= allocated[i] <= capacities[i]` (when capped) and
    `sum(allocated) + unallocated == total_units` with exact `0c` drift.
    """
    n = len(weights)
    if n != len(capacities):
        raise ValueError("weights and capacities must have identical length")
    if n == 0 or total_units <= 0:
        return [0] * n, max(0, total_units)

    allocated = [0] * n
    remaining = total_units
    active = [i for i, cap_i in enumerate(capacities) if cap_i is None or cap_i > 0]

    while remaining > 0 and active:
        active_weights = [weights[i] for i in active]
        proposed = _apportion_hamilton(remaining, active_weights)
        overflow_indices: list[int] = []

        for idx_in_active, pos in enumerate(active):
            cap = capacities[pos]
            if cap is not None:
                room = cap - allocated[pos]
                if proposed[idx_in_active] > room:
                    overflow_indices.append(pos)

        if not overflow_indices:
            for idx_in_active, pos in enumerate(active):
                allocated[pos] += proposed[idx_in_active]
            remaining = 0
            break

        for pos in overflow_indices:
            cap = capacities[pos]
            assert cap is not None
            room = cap - allocated[pos]
            allocated[pos] += room
            remaining -= room

        overflow_set = set(overflow_indices)
        active = [pos for pos in active if pos not in overflow_set]

    return allocated, remaining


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
    """RFC-6962 domain-separated Merkle internal node hash: SHA-256(0x01 || left || right)."""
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
# Deterministic Realistic Multi-Bank Corporate Treasury Demo Payload
# ---------------------------------------------------------------------------


def demo_treasury_sweep_payload() -> dict[str, Any]:
    """Return a realistic, deterministic multi-bank corporate cash & Treasury ladder demo payload.

    Policy & Tax Benchmark:
      - `operating_cash_floor_usd`: `$200,000.00` (1.5 months payroll + AP reserve, T+0)
      - `upcoming_30d_obligations_usd`: `$120,000.00`
      - `state_tax_rate_pct`: `9.30%` (California corp/pass-through benchmark; US Treasuries exempt)
      - `federal_tax_rate_pct`: `24.00%`
      - `fdic_cap_per_charter_usd`: `$250,000.00`

    Pre-Sweep Bank Accounts (`$1,450,000.00` total cash, `$800,000.00` / `55.17%` UNINSURED,
    `0.37%` blended APY / `$5,360.00/yr` gross yield):
      1. `CHK-01`: Primary Operating Checking (`Mercury / Choice Financial`, `$920,000.00` @ `0.05%`
         -> `$670,000.00` UNINSURED)
      2. `SAV-01`: Reserve Savings (`Regional Bank NA`, `$380,000.00` @ `1.25%`
         -> `$130,000.00` UNINSURED)
      3. `CHK-02`: Payroll Clearing (`First Citizens NA`, `$150,000.00` @ `0.10%`
         -> `$0.00` uninsured)

    Available Sweep Destinations:
      1. `SWEEP-ICS`: Insured Bank Sweep Network (`FDIC_SWEEP_NETWORK`, `4` partner bank charters =
         `$1,000,000.00` FDIC capacity, `4.10%` APY, `T+0`, state-taxable)
      2. `MMF-GOV`: US Government Money Market Fund (`GOV_MMF`, SIPC/Treasury custody unlimited,
         `4.45%` APY, `T+0`, state-tax-exempt)
      3. `TBILL-4W`: 4-Week US Treasury Bill (`US_TBILL`, `28` days ACT/360, `4.65%`, state-tax-exempt)
      4. `TBILL-13W`: 13-Week US Treasury Bill (`US_TBILL`, `91` days ACT/360, `4.80%`, state-tax-exempt)
      5. `TBILL-26W`: 26-Week US Treasury Bill (`US_TBILL`, `182` days ACT/360, `4.70%`, state-tax-exempt)
    """
    return {
        "shop_name": _DEFAULT_SHOP,
        "as_of_date": _DEFAULT_AS_OF_DATE,
        "policy": {
            "operating_cash_floor_usd": 200_000.00,
            "upcoming_30d_obligations_usd": 120_000.00,
            "state_tax_rate_pct": 9.30,
            "federal_tax_rate_pct": 24.00,
            "fdic_cap_per_charter_usd": FDIC_INSURANCE_CAP_USD,
            "liquidity_tranche_pct": 20.00,
        },
        "accounts": [
            {
                "account_id": "CHK-01",
                "name": "Primary Operating Checking",
                "institution": "Mercury / Choice Financial",
                "bank_charter": "Choice Financial Group",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": 920_000.00,
                "apy_pct": 0.05,
                "fdic_insured": True,
                "liquidity": "T+0",
                "state_tax_exempt": False,
                "gl_account_code": "1010",
            },
            {
                "account_id": "SAV-01",
                "name": "Reserve Savings",
                "institution": "Regional Bank NA",
                "bank_charter": "Regional Bank NA",
                "account_type": "DEPOSITORY_SAVINGS",
                "balance_usd": 380_000.00,
                "apy_pct": 1.25,
                "fdic_insured": True,
                "liquidity": "T+0",
                "state_tax_exempt": False,
                "gl_account_code": "1020",
            },
            {
                "account_id": "CHK-02",
                "name": "Payroll Clearing",
                "institution": "First Citizens NA",
                "bank_charter": "First Citizens NA",
                "account_type": "DEPOSITORY_CHECKING",
                "balance_usd": 150_000.00,
                "apy_pct": 0.10,
                "fdic_insured": True,
                "liquidity": "T+0",
                "state_tax_exempt": False,
                "gl_account_code": "1015",
            },
        ],
        "destinations": [
            {
                "destination_id": "SWEEP-ICS",
                "name": "Insured Bank Sweep Network",
                "institution": "IntraFi ICS Network (4 Partner Charters)",
                "account_type": "FDIC_SWEEP_NETWORK",
                "partner_bank_charters": 4,
                "apy_pct": 4.10,
                "liquidity": "T+0",
                "state_taxable": True,
                "state_tax_exempt": False,
                "gl_account_code": "1030",
            },
            {
                "destination_id": "MMF-GOV",
                "name": "US Government Money Market Fund",
                "institution": "100% US Treasury Money Market Custody",
                "account_type": "GOV_MMF",
                "apy_pct": 4.45,
                "liquidity": "T+0",
                "state_tax_exempt": True,
                "gl_account_code": "1040",
            },
            {
                "destination_id": "TBILL-4W",
                "name": "4-Week US Treasury Bill",
                "institution": "US Department of the Treasury",
                "account_type": "US_TBILL",
                "maturity_days": 28,
                "apy_pct": 4.65,
                "liquidity": "28D",
                "state_tax_exempt": True,
                "gl_account_code": "1050",
            },
            {
                "destination_id": "TBILL-13W",
                "name": "13-Week US Treasury Bill",
                "institution": "US Department of the Treasury",
                "account_type": "US_TBILL",
                "maturity_days": 91,
                "apy_pct": 4.80,
                "liquidity": "91D",
                "state_tax_exempt": True,
                "gl_account_code": "1050",
            },
            {
                "destination_id": "TBILL-26W",
                "name": "26-Week US Treasury Bill",
                "institution": "US Department of the Treasury",
                "account_type": "US_TBILL",
                "maturity_days": 182,
                "apy_pct": 4.70,
                "liquidity": "182D",
                "state_tax_exempt": True,
                "gl_account_code": "1050",
            },
        ],
    }


# ---------------------------------------------------------------------------
# Strict Input Parsing & Normalization
# ---------------------------------------------------------------------------


def _default_gl_for_account_type(account_type: str, account_id: str, name: str) -> tuple[str, str]:
    if account_type == "DEPOSITORY_CHECKING":
        if "PAYROLL" in account_id.upper() or "PAYROLL" in name.upper():
            meta = TREASURY_CHART_OF_ACCOUNTS["1015"]
            return meta["code"], meta["name"]
        meta = TREASURY_CHART_OF_ACCOUNTS["1010"]
        return meta["code"], meta["name"]
    if account_type == "DEPOSITORY_SAVINGS":
        meta = TREASURY_CHART_OF_ACCOUNTS["1020"]
        return meta["code"], meta["name"]
    if account_type == "FDIC_SWEEP_NETWORK":
        meta = TREASURY_CHART_OF_ACCOUNTS["1030"]
        return meta["code"], meta["name"]
    if account_type == "GOV_MMF":
        meta = TREASURY_CHART_OF_ACCOUNTS["1040"]
        return meta["code"], meta["name"]
    meta = TREASURY_CHART_OF_ACCOUNTS["1050"]
    return meta["code"], meta["name"]


def _resolve_gl_account(entry: dict[str, Any], account_type: str, account_id: str, name: str) -> tuple[str, str]:
    default_code, default_name = _default_gl_for_account_type(account_type, account_id, name)
    raw_code = _clean_single_line(entry.get("gl_account_code") or "")
    code = raw_code or default_code
    raw_name = _clean_single_line(entry.get("gl_account_name") or "")
    if raw_name:
        return code, raw_name
    if code in TREASURY_CHART_OF_ACCOUNTS:
        return code, TREASURY_CHART_OF_ACCOUNTS[code]["name"]
    return code, default_name


def _parse_state_tax_exempt(entry: dict[str, Any], account_type: str, context: str) -> bool:
    default_exempt = account_type in ("GOV_MMF", "US_TBILL")
    has_exempt = "state_tax_exempt" in entry and entry["state_tax_exempt"] is not None
    has_taxable = "state_taxable" in entry and entry["state_taxable"] is not None

    if has_exempt and has_taxable:
        ex = _parse_strict_bool(entry["state_tax_exempt"], f"{context}.state_tax_exempt")
        tx = _parse_strict_bool(entry["state_taxable"], f"{context}.state_taxable")
        if ex == tx:
            raise ValueError(
                f"{context} has contradictory state_tax_exempt={ex!r} and state_taxable={tx!r}"
            )
        return ex
    if has_exempt:
        return _parse_strict_bool(entry["state_tax_exempt"], f"{context}.state_tax_exempt")
    if has_taxable:
        return not _parse_strict_bool(entry["state_taxable"], f"{context}.state_taxable")
    return default_exempt


def _is_t0_liquidity_label(liquidity: str, account_type: str) -> bool:
    norm = liquidity.strip().upper()
    if account_type == "US_TBILL":
        return False
    if norm in ("T+0", "SAME_DAY", "IMMEDIATE", "INTRADAY", "INSTANT"):
        return True
    return bool(
        not norm
        and account_type in ("DEPOSITORY_CHECKING", "DEPOSITORY_SAVINGS", "FDIC_SWEEP_NETWORK", "GOV_MMF")
    )


def _parse_policy(
    payload: dict[str, Any],
    *,
    override_state_tax_rate_pct: float | Decimal | None,
    override_federal_tax_rate_pct: float | Decimal | None,
) -> dict[str, Any]:
    raw_policy = payload.get("policy")
    if raw_policy is None:
        raw_policy = {}
    if not isinstance(raw_policy, dict):
        raise ValueError(f"policy must be a dict, got {type(raw_policy).__name__}")

    floor_c = _parse_money_cents(
        raw_policy,
        usd_keys=("operating_cash_floor_usd",),
        cents_keys=("operating_cash_floor_cents",),
        context="policy",
        allow_zero=True,
        default_cents=0,
    )
    oblig_c = _parse_money_cents(
        raw_policy,
        usd_keys=("upcoming_30d_obligations_usd",),
        cents_keys=("upcoming_30d_obligations_cents",),
        context="policy",
        allow_zero=True,
        default_cents=0,
    )
    fdic_cap_c = _parse_money_cents(
        raw_policy,
        usd_keys=("fdic_cap_per_charter_usd",),
        cents_keys=("fdic_cap_per_charter_cents",),
        context="policy",
        allow_zero=True,
        default_cents=FDIC_INSURANCE_CAP_CENTS,
    )
    assert floor_c is not None
    assert oblig_c is not None
    assert fdic_cap_c is not None

    if override_state_tax_rate_pct is not None:
        state_rate = _parse_rate_pct(
            override_state_tax_rate_pct,
            "state_tax_rate_pct",
            min_pct=_ZERO,
            max_pct=_HUNDRED,
            strict_upper=True,
        )
    else:
        raw_st = raw_policy.get("state_tax_rate_pct", 0)
        state_rate = _parse_rate_pct(
            0 if raw_st is None else raw_st,
            "policy.state_tax_rate_pct",
            min_pct=_ZERO,
            max_pct=_HUNDRED,
            strict_upper=True,
        )

    if override_federal_tax_rate_pct is not None:
        fed_rate = _parse_rate_pct(
            override_federal_tax_rate_pct,
            "federal_tax_rate_pct",
            min_pct=_ZERO,
            max_pct=_HUNDRED,
            strict_upper=True,
        )
    else:
        raw_fed = raw_policy.get("federal_tax_rate_pct", 0)
        fed_rate = _parse_rate_pct(
            0 if raw_fed is None else raw_fed,
            "policy.federal_tax_rate_pct",
            min_pct=_ZERO,
            max_pct=_HUNDRED,
            strict_upper=True,
        )

    if fed_rate + state_rate >= _HUNDRED:
        raise ValueError(
            f"Combined federal_tax_rate_pct ({fed_rate}%) + state_tax_rate_pct ({state_rate}%) "
            "must be < 100%"
        )

    raw_tranche = raw_policy.get("liquidity_tranche_pct")
    if raw_tranche is None:
        liquidity_tranche_pct = _DEFAULT_LIQUIDITY_TRANCHE_PCT
    else:
        liquidity_tranche_pct = _parse_rate_pct(
            raw_tranche,
            "policy.liquidity_tranche_pct",
            min_pct=_ZERO,
            max_pct=_HUNDRED,
            strict_upper=False,
        )

    required_liquid_c = max(floor_c, oblig_c)

    return {
        "operating_cash_floor_cents": floor_c,
        "operating_cash_floor_usd": _cents_to_usd(floor_c),
        "upcoming_30d_obligations_cents": oblig_c,
        "upcoming_30d_obligations_usd": _cents_to_usd(oblig_c),
        "required_liquid_cash_cents": required_liquid_c,
        "required_liquid_cash_usd": _cents_to_usd(required_liquid_c),
        "fdic_cap_per_charter_cents": fdic_cap_c,
        "fdic_cap_per_charter_usd": _cents_to_usd(fdic_cap_c),
        "state_tax_rate_pct_dec": state_rate,
        "federal_tax_rate_pct_dec": fed_rate,
        "state_tax_rate_pct": _dec_to_float_2dp(state_rate),
        "federal_tax_rate_pct": _dec_to_float_2dp(fed_rate),
        "combined_taxable_rate_pct": _dec_to_float_2dp(fed_rate + state_rate),
        "liquidity_tranche_pct_dec": liquidity_tranche_pct,
        "liquidity_tranche_pct": _dec_to_float_2dp(liquidity_tranche_pct),
    }


def _parse_accounts(
    payload: dict[str, Any],
    *,
    fdic_cap_per_charter_cents: int,
) -> list[dict[str, Any]]:
    raw_accounts = payload.get("accounts")
    if raw_accounts is None:
        raw_accounts = []
    if not isinstance(raw_accounts, list):
        raise ValueError(f"accounts must be a list, got {type(raw_accounts).__name__}")

    parsed: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for idx, entry in enumerate(raw_accounts):
        ctx = f"accounts[{idx}]"
        if not isinstance(entry, dict):
            raise ValueError(f"{ctx} must be a dict, got {type(entry).__name__}")

        raw_type = _clean_single_line(entry.get("account_type") or entry.get("type") or "").upper()
        if raw_type not in ACCOUNT_TYPES:
            raise ValueError(
                f"{ctx}.account_type must be one of {ACCOUNT_TYPES}, got {entry.get('account_type')!r}"
            )

        raw_id = _clean_single_line(entry.get("account_id") or entry.get("id") or "")
        acct_id = raw_id or f"ACCT-{idx + 1:02d}"
        if acct_id in seen_ids:
            raise ValueError(f"Duplicate account_id {acct_id!r} at {ctx}")
        seen_ids.add(acct_id)

        name = _clean_single_line(entry.get("name") or acct_id)
        institution = _clean_single_line(entry.get("institution") or entry.get("bank") or "Depository Bank")
        bank_charter = _clean_single_line(entry.get("bank_charter") or institution)

        bal_c = _parse_money_cents(
            entry,
            usd_keys=("balance_usd",),
            cents_keys=("balance_cents",),
            context=ctx,
            allow_zero=True,
            required=True,
        )
        assert bal_c is not None

        raw_apy = entry.get("apy_pct", 0)
        apy_dec = _parse_rate_pct(
            0 if raw_apy is None else raw_apy,
            f"{ctx}.apy_pct",
            min_pct=_ZERO,
            max_pct=_HUNDRED,
            strict_upper=False,
        )

        if "fdic_insured" in entry and entry["fdic_insured"] is not None:
            fdic_insured = _parse_strict_bool(entry["fdic_insured"], f"{ctx}.fdic_insured")
        else:
            fdic_insured = raw_type in ("DEPOSITORY_CHECKING", "DEPOSITORY_SAVINGS", "FDIC_SWEEP_NETWORK")

        state_tax_exempt = _parse_state_tax_exempt(entry, raw_type, ctx)

        maturity_days: int | None = None
        if raw_type == "US_TBILL":
            raw_days = entry.get("maturity_days")
            if raw_days is None:
                raise ValueError(f"{ctx}.maturity_days is required for US_TBILL")
            maturity_days = _parse_strict_int(raw_days, f"{ctx}.maturity_days", min_value=1, max_value=364)
            if (apy_dec / _HUNDRED) * (Decimal(maturity_days) / _DAYS_360) >= _ONE:
                raise ValueError(f"{ctx} T-Bill discount factor must remain positive")

        partner_charters: int | None = None
        if raw_type == "FDIC_SWEEP_NETWORK":
            raw_ch = entry.get("partner_bank_charters")
            partner_charters = (
                _parse_strict_int(raw_ch, f"{ctx}.partner_bank_charters", min_value=1, max_value=10_000)
                if raw_ch is not None
                else 1
            )

        explicit_cap_c = _parse_money_cents(
            entry,
            usd_keys=("max_capacity_usd",),
            cents_keys=("max_capacity_cents",),
            context=ctx,
            allow_zero=True,
            required=False,
            default_cents=None,
        )

        fdic_cap_c: int | None
        if raw_type in DEPOSITORY_ACCOUNT_TYPES:
            fdic_cap_c = fdic_cap_per_charter_cents if fdic_insured else 0
        elif raw_type == "FDIC_SWEEP_NETWORK":
            assert partner_charters is not None
            charter_cap = partner_charters * fdic_cap_per_charter_cents if fdic_insured else 0
            fdic_cap_c = min(charter_cap, explicit_cap_c) if explicit_cap_c is not None else charter_cap
        else:
            fdic_cap_c = explicit_cap_c  # None => unlimited Treasury/MMF custody

        default_liq = f"{maturity_days}D" if raw_type == "US_TBILL" and maturity_days else "T+0"
        liquidity = _clean_single_line(entry.get("liquidity") or default_liq) or default_liq
        is_t0 = _is_t0_liquidity_label(liquidity, raw_type)

        gl_code, gl_name = _resolve_gl_account(entry, raw_type, acct_id, name)

        parsed.append(
            {
                "account_id": acct_id,
                "name": name,
                "institution": institution,
                "bank_charter": bank_charter,
                "account_type": raw_type,
                "balance_cents": bal_c,
                "apy_pct_dec": apy_dec,
                "fdic_insured": fdic_insured,
                "fdic_cap_cents": fdic_cap_c,
                "partner_bank_charters": partner_charters,
                "maturity_days": maturity_days,
                "liquidity": liquidity,
                "is_t0_liquid": is_t0,
                "state_tax_exempt": state_tax_exempt,
                "gl_account_code": gl_code,
                "gl_account_name": gl_name,
            }
        )

    return parsed


def _parse_destinations(
    payload: dict[str, Any],
    *,
    fdic_cap_per_charter_cents: int,
) -> list[dict[str, Any]]:
    raw_dests = payload.get("destinations")
    if raw_dests is None:
        raw_dests = []
    if not isinstance(raw_dests, list):
        raise ValueError(f"destinations must be a list, got {type(raw_dests).__name__}")

    parsed: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for idx, entry in enumerate(raw_dests):
        ctx = f"destinations[{idx}]"
        if not isinstance(entry, dict):
            raise ValueError(f"{ctx} must be a dict, got {type(entry).__name__}")

        raw_type = _clean_single_line(entry.get("account_type") or entry.get("type") or "").upper()
        if raw_type not in DESTINATION_TYPES:
            raise ValueError(
                f"{ctx}.account_type must be one of {DESTINATION_TYPES}, got {entry.get('account_type')!r}"
            )

        raw_id = _clean_single_line(
            entry.get("destination_id") or entry.get("account_id") or entry.get("id") or ""
        )
        dest_id = raw_id or f"DEST-{idx + 1:02d}"
        if dest_id in seen_ids:
            raise ValueError(f"Duplicate destination_id {dest_id!r} at {ctx}")
        seen_ids.add(dest_id)

        name = _clean_single_line(entry.get("name") or dest_id)
        default_inst = (
            "US Department of the Treasury"
            if raw_type == "US_TBILL"
            else ("US Government Money Market Custody" if raw_type == "GOV_MMF" else "FDIC Sweep Network")
        )
        institution = _clean_single_line(entry.get("institution") or default_inst)
        bank_charter = _clean_single_line(entry.get("bank_charter") or institution)

        raw_apy = entry.get("apy_pct")
        if raw_apy is None:
            raise ValueError(f"{ctx}.apy_pct is required")
        apy_dec = _parse_rate_pct(
            raw_apy,
            f"{ctx}.apy_pct",
            min_pct=_ZERO,
            max_pct=_HUNDRED,
            strict_upper=False,
        )

        state_tax_exempt = _parse_state_tax_exempt(entry, raw_type, ctx)

        maturity_days: int | None = None
        if raw_type == "US_TBILL":
            raw_days = entry.get("maturity_days")
            if raw_days is None:
                raise ValueError(f"{ctx}.maturity_days is required for US_TBILL")
            maturity_days = _parse_strict_int(raw_days, f"{ctx}.maturity_days", min_value=1, max_value=364)
            if (apy_dec / _HUNDRED) * (Decimal(maturity_days) / _DAYS_360) >= _ONE:
                raise ValueError(f"{ctx} T-Bill discount factor must remain positive")

        partner_charters: int | None = None
        explicit_cap_c = _parse_money_cents(
            entry,
            usd_keys=("max_capacity_usd",),
            cents_keys=("max_capacity_cents",),
            context=ctx,
            allow_zero=True,
            required=False,
            default_cents=None,
        )

        max_capacity_c: int | None
        if raw_type == "FDIC_SWEEP_NETWORK":
            raw_ch = entry.get("partner_bank_charters")
            if raw_ch is not None:
                partner_charters = _parse_strict_int(
                    raw_ch, f"{ctx}.partner_bank_charters", min_value=1, max_value=10_000
                )
                charter_cap = partner_charters * fdic_cap_per_charter_cents
                max_capacity_c = (
                    min(charter_cap, explicit_cap_c) if explicit_cap_c is not None else charter_cap
                )
            elif explicit_cap_c is not None:
                max_capacity_c = explicit_cap_c
            else:
                partner_charters = 1
                max_capacity_c = fdic_cap_per_charter_cents
        else:
            max_capacity_c = explicit_cap_c  # None => unlimited Treasury/MMF custody

        target_weight: Decimal | None = None
        raw_wt = entry.get("target_weight")
        if raw_wt is None:
            raw_wt = entry.get("weight")
        if raw_wt is not None:
            target_weight = _parse_strict_decimal(raw_wt, f"{ctx}.target_weight")
            if target_weight < _ZERO:
                raise ValueError(f"{ctx}.target_weight must be >= 0, got {raw_wt!r}")

        default_liq = f"{maturity_days}D" if raw_type == "US_TBILL" and maturity_days else "T+0"
        liquidity = _clean_single_line(entry.get("liquidity") or default_liq) or default_liq
        is_t0 = _is_t0_liquidity_label(liquidity, raw_type)

        gl_code, gl_name = _resolve_gl_account(entry, raw_type, dest_id, name)

        parsed.append(
            {
                "account_id": dest_id,
                "name": name,
                "institution": institution,
                "bank_charter": bank_charter,
                "account_type": raw_type,
                "apy_pct_dec": apy_dec,
                "fdic_insured": raw_type == "FDIC_SWEEP_NETWORK",
                "fdic_cap_cents": max_capacity_c,
                "max_capacity_cents": max_capacity_c,
                "partner_bank_charters": partner_charters,
                "maturity_days": maturity_days,
                "liquidity": liquidity,
                "is_t0_liquid": is_t0,
                "state_tax_exempt": state_tax_exempt,
                "target_weight": target_weight,
                "gl_account_code": gl_code,
                "gl_account_name": gl_name,
            }
        )

    return parsed


# ---------------------------------------------------------------------------
# Exact Yield, Tax-Equivalent Yield (TEY) & ACT/360 T-Bill Pricing Math
# ---------------------------------------------------------------------------


def _compute_tax_equivalent_apy(apy_pct: Decimal, *, state_tax_exempt: bool, state_tax_rate_pct: Decimal) -> Decimal:
    """Compute State-Tax-Equivalent Yield: `apy / (1 - state_tax_rate)` for state-tax-exempt Treasury assets."""
    if not state_tax_exempt or state_tax_rate_pct == _ZERO:
        return apy_pct
    denom = _ONE - (state_tax_rate_pct / _HUNDRED)
    return apy_pct / denom


def _compute_after_tax_apy(
    apy_pct: Decimal,
    *,
    state_tax_exempt: bool,
    federal_tax_rate_pct: Decimal,
    state_tax_rate_pct: Decimal,
) -> Decimal:
    """Compute exact after-tax annualized yield percentage."""
    eff_tax_pct = federal_tax_rate_pct if state_tax_exempt else (federal_tax_rate_pct + state_tax_rate_pct)
    return apy_pct * (_ONE - eff_tax_pct / _HUNDRED)


def _compute_annual_yield_breakdown(
    balance_cents: int,
    apy_pct: Decimal,
    *,
    state_tax_exempt: bool,
    federal_tax_rate_pct: Decimal,
    state_tax_rate_pct: Decimal,
) -> dict[str, int]:
    """Compute exact integer-cent annual gross yield, taxes, after-tax yield, and state tax saved.

    Guarantees exact `0c` identity:
      `annual_gross_yield_cents == annual_federal_tax_cents + annual_state_tax_cents + annual_after_tax_yield_cents`.
    """
    if balance_cents <= 0 or apy_pct <= _ZERO:
        return {
            "annual_gross_yield_cents": 0,
            "annual_federal_tax_cents": 0,
            "annual_state_tax_cents": 0,
            "annual_after_tax_yield_cents": 0,
            "state_tax_saved_cents": 0,
        }

    gross_c = _round_int_half_up((Decimal(balance_cents) * apy_pct) / _HUNDRED)
    fed_tax_c = _round_int_half_up((Decimal(gross_c) * federal_tax_rate_pct) / _HUNDRED)
    if state_tax_exempt:
        state_tax_c = 0
        state_tax_saved_c = _round_int_half_up((Decimal(gross_c) * state_tax_rate_pct) / _HUNDRED)
    else:
        state_tax_c = _round_int_half_up((Decimal(gross_c) * state_tax_rate_pct) / _HUNDRED)
        state_tax_saved_c = 0

    after_tax_c = gross_c - fed_tax_c - state_tax_c
    return {
        "annual_gross_yield_cents": gross_c,
        "annual_federal_tax_cents": fed_tax_c,
        "annual_state_tax_cents": state_tax_c,
        "annual_after_tax_yield_cents": after_tax_c,
        "state_tax_saved_cents": state_tax_saved_c,
    }


def _compute_tbill_act360_metrics(
    *,
    purchase_cost_cents: int,
    discount_rate_pct: Decimal,
    maturity_days: int,
    as_of_dt: date,
) -> dict[str, Any]:
    """Compute exact US Treasury Bill ACT/360 discount price, maturity par face value & ACT/365 BEY.

    Per 31 CFR Part 356 Appendix B:
      - `P_100 = 100 * (1 - r * d / 360)`
      - `BEY = ((100 - P_100) / P_100) * (365 / d) * 100 = (r * 365) / (360 - r * d) * 100`
      - `face_value_cents = round_half_up(purchase_cost_cents / (1 - r * d / 360))`
      - `discount_earned_cents = face_value_cents - purchase_cost_cents`
    """
    r = discount_rate_pct / _HUNDRED
    d = Decimal(maturity_days)
    discount_factor = _ONE - (r * d / _DAYS_360)
    price_per_100 = _HUNDRED * discount_factor

    if discount_rate_pct == _ZERO:
        bey_pct = _ZERO
    else:
        bey_pct = ((_HUNDRED - price_per_100) / price_per_100) * (_DAYS_365 / d) * _HUNDRED

    if purchase_cost_cents > 0:
        face_c = _round_int_half_up(Decimal(purchase_cost_cents) / discount_factor)
        disc_c = face_c - purchase_cost_cents
    else:
        face_c = 0
        disc_c = 0

    maturity_date = (as_of_dt + timedelta(days=maturity_days)).isoformat()
    return {
        "maturity_days": maturity_days,
        "maturity_date": maturity_date,
        "day_count_convention": "ACT/360",
        "tbill_discount_price_per_100": _dec_to_float_6dp(price_per_100),
        "tbill_bond_equivalent_yield_pct": _dec_to_float_2dp(bey_pct),
        "tbill_maturity_face_value_cents": face_c,
        "tbill_maturity_face_value_usd": _cents_to_usd(face_c),
        "tbill_maturity_discount_cents": disc_c,
        "tbill_maturity_discount_usd": _cents_to_usd(disc_c),
    }


# ---------------------------------------------------------------------------
# FDIC Charter Exposure Audit (Pre-Sweep & Post-Sweep)
# ---------------------------------------------------------------------------


def _audit_fdic_exposure(
    positions: list[dict[str, Any]],
    *,
    balance_key: str,
    fdic_cap_per_charter_cents: int,
) -> dict[str, tuple[int, int]]:
    """Compute exact `(insured_or_protected_cents, uninsured_cents)` per `account_id`.

    Depository accounts sharing the same `bank_charter` share ONE statutory
    `fdic_cap_per_charter_cents` cap, allocated deterministically by
    `(checking_before_savings, account_id)` so results are 100% input-order invariant.
    """
    result: dict[str, tuple[int, int]] = {}

    # Group FDIC-insured depository accounts by canonical bank charter
    by_charter: dict[str, list[dict[str, Any]]] = {}
    for pos in positions:
        aid = str(pos["account_id"])
        bal = int(pos[balance_key])
        atype = str(pos["account_type"])

        if atype in DEPOSITORY_ACCOUNT_TYPES:
            if bool(pos["fdic_insured"]):
                charter = str(pos["bank_charter"])
                by_charter.setdefault(charter, []).append(pos)
            else:
                result[aid] = (0, bal)
        elif atype == "FDIC_SWEEP_NETWORK":
            cap = pos["fdic_cap_cents"]
            if cap is None:
                result[aid] = (bal, 0)
            else:
                ins = min(bal, int(cap))
                result[aid] = (ins, bal - ins)
        else:
            # GOV_MMF & US_TBILL are US Treasury / SIPC custody backed (0 uninsured bank deposit risk)
            result[aid] = (bal, 0)

    for _charter, accts in sorted(by_charter.items()):
        remaining_cap = fdic_cap_per_charter_cents
        accts_sorted = sorted(
            accts,
            key=lambda a: (0 if a["account_type"] == "DEPOSITORY_CHECKING" else 1, str(a["account_id"])),
        )
        for acct in accts_sorted:
            aid = str(acct["account_id"])
            bal = int(acct[balance_key])
            ins = min(bal, remaining_cap)
            remaining_cap -= ins
            result[aid] = (ins, bal - ins)

    return result


# ---------------------------------------------------------------------------
# Deterministic Optimal Sweep Engine
# ---------------------------------------------------------------------------


def _run_optimal_sweep_allocation(
    positions: list[dict[str, Any]],
    *,
    policy: dict[str, Any],
) -> dict[str, int]:
    """Compute exact optimal post-sweep integer-cent balances for every position.

    Algorithm:
      1. Retain required operating checking liquidity (`min(required_liquid, total_cash)`)
         across FDIC-insured `DEPOSITORY_CHECKING` accounts (ordered deterministically by
         highest after-tax APY, then `account_id`), strictly capped at BOTH each account's
         pre-sweep balance AND remaining per-bank-charter FDIC capacity.
      2. If `required_liquid` still has a shortfall (e.g. single checking account exceeded
         `$250k` FDIC cap, or cash sat in savings), route the liquidity spillover into `T+0`
         destinations (`GOV_MMF` / `FDIC_SWEEP_NETWORK`, highest after-tax APY first, within
         capacity). If no `T+0` destination capacity remains, retain from insured savings or
         checking so operating liquidity is never locked in fixed-term T-Bills.
      3. Deploy remaining excess cash across available destinations:
         - If caller supplied explicit `target_weight` values on destinations, allocate via
           exact capacity-constrained Hamilton Largest-Remainder using those weights.
         - Otherwise, when both `T+0` destinations and `US_TBILL` rungs exist, allocate
           `liquidity_tranche_pct` (default `20%`) to the highest after-tax `T+0` destinations
           and `80%` across the `US_TBILL` ladder weighted proportionally by after-tax APY via
           exact Hamilton Largest-Remainder.
      4. If all sweep destinations are absent or exhausted at capacity, rebalance remaining
         excess cash across remaining FDIC-insured depository charter headroom (highest
         after-tax APY first); only if total cash exceeds ALL insured/Treasury capacity does
         the unavoidable overflow sit in the highest after-tax depository account.
    """
    fed_rate: Decimal = policy["federal_tax_rate_pct_dec"]
    state_rate: Decimal = policy["state_tax_rate_pct_dec"]
    fdic_cap_c = int(policy["fdic_cap_per_charter_cents"])
    required_liquid_c = int(policy["required_liquid_cash_cents"])
    liquidity_tranche_pct: Decimal = policy["liquidity_tranche_pct_dec"]

    total_cash_c = sum(int(p["pre_balance_cents"]) for p in positions)
    post: dict[str, int] = {str(p["account_id"]): 0 for p in positions}
    if total_cash_c == 0:
        return post

    # Pre-compute after-tax APY for deterministic ranking
    at_apy: dict[str, Decimal] = {
        str(p["account_id"]): _compute_after_tax_apy(
            p["apy_pct_dec"],
            state_tax_exempt=bool(p["state_tax_exempt"]),
            federal_tax_rate_pct=fed_rate,
            state_tax_rate_pct=state_rate,
        )
        for p in positions
    }

    charter_used: dict[str, int] = {}

    def _charter_room(pos: dict[str, Any]) -> int:
        if not bool(pos["fdic_insured"]):
            return 0
        ch = str(pos["bank_charter"])
        return max(0, fdic_cap_c - charter_used.get(ch, 0))

    def _dest_room(pos: dict[str, Any]) -> int | None:
        cap = pos.get("max_capacity_cents")
        if cap is None:
            return None
        return max(0, int(cap) - post[str(pos["account_id"])])

    def _assign_depository(pos: dict[str, Any], amt: int) -> None:
        if amt <= 0:
            return
        aid = str(pos["account_id"])
        post[aid] += amt
        if bool(pos["fdic_insured"]):
            ch = str(pos["bank_charter"])
            charter_used[ch] = charter_used.get(ch, 0) + amt

    # Partition positions cleanly
    checking_accts = sorted(
        [p for p in positions if p["account_type"] == "DEPOSITORY_CHECKING"],
        key=lambda p: (-at_apy[str(p["account_id"])], -p["apy_pct_dec"], str(p["account_id"])),
    )
    savings_accts = sorted(
        [p for p in positions if p["account_type"] == "DEPOSITORY_SAVINGS"],
        key=lambda p: (-at_apy[str(p["account_id"])], -p["apy_pct_dec"], str(p["account_id"])),
    )
    t0_dests = sorted(
        [
            p
            for p in positions
            if p["account_type"] in ("GOV_MMF", "FDIC_SWEEP_NETWORK") and bool(p["is_t0_liquid"])
        ],
        key=lambda p: (-at_apy[str(p["account_id"])], -p["apy_pct_dec"], str(p["account_id"])),
    )
    tbill_dests = sorted(
        [p for p in positions if p["account_type"] == "US_TBILL"],
        key=lambda p: (int(p["maturity_days"] or 0), str(p["account_id"])),
    )
    all_dests = sorted(
        [p for p in positions if p["account_type"] in DESTINATION_TYPES],
        key=lambda p: (str(p["account_id"]),),
    )

    remaining_cash_c = total_cash_c
    target_liquid_c = min(required_liquid_c, total_cash_c)
    liquid_assigned_c = 0

    # --- Step 2a: Retain operating liquidity in FDIC-insured DEPOSITORY_CHECKING accounts ---
    # First pass: retain up to each checking account's pre-sweep balance (avoids unnecessary transfers)
    for chk in checking_accts:
        if liquid_assigned_c >= target_liquid_c or remaining_cash_c <= 0:
            break
        need = target_liquid_c - liquid_assigned_c
        keep = min(need, remaining_cash_c, int(chk["pre_balance_cents"]), _charter_room(chk))
        if keep > 0:
            _assign_depository(chk, keep)
            remaining_cash_c -= keep
            liquid_assigned_c += keep

    # --- Step 2b: Spill any remaining operating liquidity need into T+0 Sweep / Gov MMF ---
    # (Spilling into high-yield T+0 GOV_MMF / FDIC_SWEEP keeps 100% T+0 liquidity & $0 uninsured)
    if liquid_assigned_c < target_liquid_c and remaining_cash_c > 0:
        for dst in t0_dests:
            if liquid_assigned_c >= target_liquid_c or remaining_cash_c <= 0:
                break
            need = min(target_liquid_c - liquid_assigned_c, remaining_cash_c)
            room = _dest_room(dst)
            put = need if room is None else min(need, room)
            if put > 0:
                post[str(dst["account_id"])] += put
                remaining_cash_c -= put
                liquid_assigned_c += put

    # --- Step 2c: If still short on T+0 liquidity (no T+0 sweep destinations available),
    # use remaining FDIC-insured depository capacity across checking & savings ---
    if liquid_assigned_c < target_liquid_c and remaining_cash_c > 0:
        for dep in sorted(
            checking_accts + savings_accts,
            key=lambda p: (-at_apy[str(p["account_id"])], -p["apy_pct_dec"], str(p["account_id"])),
        ):
            if liquid_assigned_c >= target_liquid_c or remaining_cash_c <= 0:
                break
            need = min(target_liquid_c - liquid_assigned_c, remaining_cash_c)
            keep = min(need, _charter_room(dep))
            if keep > 0:
                _assign_depository(dep, keep)
                remaining_cash_c -= keep
                liquid_assigned_c += keep

    # --- Step 2d: Degenerate fallback if operating floor exceeds ALL insured T+0 capacity ---
    # Keep payroll/operating cash liquid in checking/savings rather than locking it in T-Bills.
    if liquid_assigned_c < target_liquid_c and remaining_cash_c > 0:
        fallback_t0 = sorted(
            checking_accts + savings_accts,
            key=lambda p: (
                0 if p["account_type"] == "DEPOSITORY_CHECKING" else 1,
                -at_apy[str(p["account_id"])],
                str(p["account_id"]),
            ),
        )
        if fallback_t0:
            need = min(target_liquid_c - liquid_assigned_c, remaining_cash_c)
            _assign_depository(fallback_t0[0], need)
            remaining_cash_c -= need
            liquid_assigned_c += need

    # --- Step 3: Deploy remaining excess cash across Treasury yield ladder & sweep destinations ---
    if remaining_cash_c > 0 and all_dests:
        explicit_weighted = [d for d in all_dests if d.get("target_weight") is not None and d["target_weight"] > _ZERO]

        if explicit_weighted:
            # Caller-specified explicit weights via capacity-constrained Hamilton Largest-Remainder
            ew_weights = [Decimal(d["target_weight"]) for d in explicit_weighted]
            ew_caps = [_dest_room(d) for d in explicit_weighted]
            allocs, leftover = _apportion_hamilton_capped(remaining_cash_c, ew_weights, ew_caps)
            for d, amt in zip(explicit_weighted, allocs, strict=True):
                post[str(d["account_id"])] += amt
            remaining_cash_c = leftover
        else:
            # Automatic institutional optimal Treasury Ladder
            avail_t0 = [d for d in t0_dests if _dest_room(d) is None or (_dest_room(d) or 0) > 0]
            avail_tbills = [d for d in tbill_dests if _dest_room(d) is None or (_dest_room(d) or 0) > 0]

            # Never sweep already-insured depository cash into a strictly lower after-tax destination
            avail_any = avail_t0 + avail_tbills
            if avail_any:
                best_dest_at = max(at_apy[str(d["account_id"])] for d in avail_any)
                for dep in sorted(
                    checking_accts + savings_accts,
                    key=lambda p: (-at_apy[str(p["account_id"])], -p["apy_pct_dec"], str(p["account_id"])),
                ):
                    if remaining_cash_c <= 0:
                        break
                    aid = str(dep["account_id"])
                    if at_apy[aid] >= best_dest_at:
                        unretained_pre = max(0, int(dep["pre_balance_cents"]) - post[aid])
                        keep = min(remaining_cash_c, unretained_pre, _charter_room(dep))
                        if keep > 0:
                            _assign_depository(dep, keep)
                            remaining_cash_c -= keep

            if remaining_cash_c > 0 and avail_t0 and avail_tbills:
                t0_target_c = _round_int_half_up(
                    (Decimal(remaining_cash_c) * liquidity_tranche_pct) / _HUNDRED
                )
                t0_target_c = min(remaining_cash_c, max(0, t0_target_c))
                tbill_target_c = remaining_cash_c - t0_target_c

                # Allocate T+0 liquidity tranche starting with highest after-tax APY T+0 destination
                t0_left = t0_target_c
                for dst in avail_t0:
                    if t0_left <= 0:
                        break
                    room = _dest_room(dst)
                    put = t0_left if room is None else min(t0_left, room)
                    if put > 0:
                        post[str(dst["account_id"])] += put
                        t0_left -= put

                # Any T+0 capacity overflow shifts cleanly into the T-Bill ladder
                tbill_pool_c = tbill_target_c + t0_left
                tbill_weights = [
                    at_apy[str(d["account_id"])] if at_apy[str(d["account_id"])] > _ZERO else _ONE
                    for d in avail_tbills
                ]
                tbill_caps = [_dest_room(d) for d in avail_tbills]
                tbill_allocs, tbill_left = _apportion_hamilton_capped(
                    tbill_pool_c, tbill_weights, tbill_caps
                )
                for d, amt in zip(avail_tbills, tbill_allocs, strict=True):
                    post[str(d["account_id"])] += amt
                remaining_cash_c = tbill_left

                # If T-Bills were capacity-capped, spill back to any remaining T+0 capacity
                if remaining_cash_c > 0:
                    for dst in avail_t0:
                        if remaining_cash_c <= 0:
                            break
                        room = _dest_room(dst)
                        put = remaining_cash_c if room is None else min(remaining_cash_c, room)
                        if put > 0:
                            post[str(dst["account_id"])] += put
                            remaining_cash_c -= put

            elif remaining_cash_c > 0 and avail_tbills:
                tbill_weights = [
                    at_apy[str(d["account_id"])] if at_apy[str(d["account_id"])] > _ZERO else _ONE
                    for d in avail_tbills
                ]
                tbill_caps = [_dest_room(d) for d in avail_tbills]
                tbill_allocs, leftover = _apportion_hamilton_capped(
                    remaining_cash_c, tbill_weights, tbill_caps
                )
                for d, amt in zip(avail_tbills, tbill_allocs, strict=True):
                    post[str(d["account_id"])] += amt
                remaining_cash_c = leftover

            elif remaining_cash_c > 0 and avail_t0:
                for dst in avail_t0:
                    if remaining_cash_c <= 0:
                        break
                    room = _dest_room(dst)
                    put = remaining_cash_c if room is None else min(remaining_cash_c, room)
                    if put > 0:
                        post[str(dst["account_id"])] += put
                        remaining_cash_c -= put

    # --- Step 4: If excess cash still remains (no destinations or all capped), fill FDIC depository
    # headroom across bank charters first, then residual to highest after-tax depository account ---
    if remaining_cash_c > 0:
        dep_ranked = sorted(
            checking_accts + savings_accts,
            key=lambda p: (-at_apy[str(p["account_id"])], -p["apy_pct_dec"], str(p["account_id"])),
        )
        for dep in dep_ranked:
            if remaining_cash_c <= 0:
                break
            keep = min(remaining_cash_c, _charter_room(dep))
            if keep > 0:
                _assign_depository(dep, keep)
                remaining_cash_c -= keep

        if remaining_cash_c > 0 and dep_ranked:
            # Unavoidable overflow beyond total available FDIC + Treasury capacity
            _assign_depository(dep_ranked[0], remaining_cash_c)
            remaining_cash_c = 0

    if remaining_cash_c != 0 or sum(post.values()) != total_cash_c:
        raise AssertionError(
            f"Sweep conservation failed: sum(post)={sum(post.values())} != total={total_cash_c}"
        )

    return post


# ---------------------------------------------------------------------------
# Deterministic Transfer Instructions & Balanced CPA Transfer Journal
# ---------------------------------------------------------------------------


def _build_transfers_and_verify(
    positions: list[dict[str, Any]],
    post_balances: dict[str, int],
) -> tuple[list[dict[str, Any]], bool]:
    """Generate exact source->destination transfer instructions and verify 0c simulation parity."""
    by_id = {str(p["account_id"]): p for p in positions}

    sources: list[list[Any]] = []
    recipients: list[list[Any]] = []
    for aid in sorted(by_id.keys()):
        pre_c = int(by_id[aid]["pre_balance_cents"])
        post_c = int(post_balances[aid])
        if pre_c > post_c:
            sources.append([aid, pre_c - post_c])
        elif post_c > pre_c:
            recipients.append([aid, post_c - pre_c])

    transfers: list[dict[str, Any]] = []
    s_idx = 0
    r_idx = 0
    seq = 0

    while s_idx < len(sources) and r_idx < len(recipients):
        src_id, src_rem = sources[s_idx]
        dst_id, dst_rem = recipients[r_idx]
        amt = min(int(src_rem), int(dst_rem))
        if amt > 0:
            seq += 1
            src_pos = by_id[str(src_id)]
            dst_pos = by_id[str(dst_id)]
            dst_type = str(dst_pos["account_type"])
            if dst_type == "US_TBILL":
                rail = "FEDWIRE / TREASURY_CUSTODY"
                purpose = f"Deploy excess corporate cash into {dst_pos['name']} (state-tax-exempt yield ladder)"
            elif dst_type == "GOV_MMF":
                rail = "FEDWIRE / SAME_DAY_SWEEP"
                purpose = f"Sweep excess cash into T+0 {dst_pos['name']} (100% Treasury custody)"
            elif dst_type == "FDIC_SWEEP_NETWORK":
                rail = "INTRAFI_ICS / SAME_DAY_SWEEP"
                purpose = f"Sweep cash into {dst_pos['name']} for multi-charter FDIC protection"
            else:
                rail = "ACH / BANK_REBALANCE"
                purpose = f"Rebalance depository cash to {dst_pos['name']} within FDIC charter cap"

            transfers.append(
                {
                    "transfer_id": f"XFER-{seq:03d}",
                    "from_account_id": str(src_id),
                    "from_account_name": str(src_pos["name"]),
                    "from_institution": str(src_pos["institution"]),
                    "from_account_type": str(src_pos["account_type"]),
                    "from_gl_account_code": str(src_pos["gl_account_code"]),
                    "to_account_id": str(dst_id),
                    "to_account_name": str(dst_pos["name"]),
                    "to_institution": str(dst_pos["institution"]),
                    "to_account_type": dst_type,
                    "to_gl_account_code": str(dst_pos["gl_account_code"]),
                    "amount_cents": amt,
                    "amount_usd": _cents_to_usd(amt),
                    "settlement_rail": rail,
                    "settlement_timing": str(dst_pos["liquidity"]),
                    "purpose": purpose,
                }
            )
            sources[s_idx][1] = int(src_rem) - amt
            recipients[r_idx][1] = int(dst_rem) - amt
        if int(sources[s_idx][1]) == 0:
            s_idx += 1
        if int(recipients[r_idx][1]) == 0:
            r_idx += 1

    # Exact simulation proof: applying transfers to pre-sweep balances reproduces post-sweep exact to 0c
    sim: dict[str, int] = {aid: int(by_id[aid]["pre_balance_cents"]) for aid in by_id}
    total_out_c = 0
    total_in_c = 0
    for xfer in transfers:
        amt = int(xfer["amount_cents"])
        sim[str(xfer["from_account_id"])] -= amt
        sim[str(xfer["to_account_id"])] += amt
        total_out_c += amt
        total_in_c += amt

    expected_out_c = sum(
        max(0, int(by_id[aid]["pre_balance_cents"]) - int(post_balances[aid])) for aid in by_id
    )
    expected_in_c = sum(
        max(0, int(post_balances[aid]) - int(by_id[aid]["pre_balance_cents"])) for aid in by_id
    )
    verified = (
        total_out_c == total_in_c == expected_out_c == expected_in_c
        and all(sim[aid] == int(post_balances[aid]) for aid in by_id)
    )
    return transfers, verified


def _build_treasury_journal(
    positions: list[dict[str, Any]],
    transfers: list[dict[str, Any]],
    *,
    as_of_date: str,
) -> tuple[list[dict[str, Any]], int, int, bool]:
    """Build and prove a balanced CPA Treasury Transfer Journal Entry (`DR == CR`, exact `0c`)."""
    if not transfers:
        return [], 0, 0, True

    by_id = {str(p["account_id"]): p for p in positions}
    dr_by_gl: dict[str, int] = {}
    dr_accts_by_gl: dict[str, set[str]] = {}
    dr_name_by_gl: dict[str, str] = {}

    cr_by_gl: dict[str, int] = {}
    cr_accts_by_gl: dict[str, set[str]] = {}
    cr_name_by_gl: dict[str, str] = {}

    for xfer in transfers:
        amt = int(xfer["amount_cents"])
        src = by_id[str(xfer["from_account_id"])]
        dst = by_id[str(xfer["to_account_id"])]

        d_gl = str(dst["gl_account_code"])
        dr_by_gl[d_gl] = dr_by_gl.get(d_gl, 0) + amt
        dr_accts_by_gl.setdefault(d_gl, set()).add(str(dst["account_id"]))
        dr_name_by_gl[d_gl] = str(dst["gl_account_name"])

        s_gl = str(src["gl_account_code"])
        cr_by_gl[s_gl] = cr_by_gl.get(s_gl, 0) + amt
        cr_accts_by_gl.setdefault(s_gl, set()).add(str(src["account_id"]))
        cr_name_by_gl[s_gl] = str(src["gl_account_name"])

    entries: list[dict[str, Any]] = []
    for gl_code in sorted(dr_by_gl.keys()):
        amt = dr_by_gl[gl_code]
        acct_list = ", ".join(sorted(dr_accts_by_gl[gl_code]))
        entries.append(
            {
                "entry_date": as_of_date,
                "account_code": gl_code,
                "account_name": dr_name_by_gl[gl_code],
                "account_type": "ASSET",
                "debit_cents": amt,
                "debit_usd": _cents_to_usd(amt),
                "credit_cents": 0,
                "credit_usd": 0.0,
                "memo": f"Treasury sweep transfer into {dr_name_by_gl[gl_code]} ({acct_list}) as of {as_of_date}",
                "citation": f"[treasury:sweep_dr:{gl_code}]",
            }
        )

    for gl_code in sorted(cr_by_gl.keys()):
        amt = cr_by_gl[gl_code]
        acct_list = ", ".join(sorted(cr_accts_by_gl[gl_code]))
        entries.append(
            {
                "entry_date": as_of_date,
                "account_code": gl_code,
                "account_name": cr_name_by_gl[gl_code],
                "account_type": "ASSET",
                "debit_cents": 0,
                "debit_usd": 0.0,
                "credit_cents": amt,
                "credit_usd": _cents_to_usd(amt),
                "memo": f"Treasury sweep transfer out of {cr_name_by_gl[gl_code]} ({acct_list}) as of {as_of_date}",
                "citation": f"[treasury:sweep_cr:{gl_code}]",
            }
        )

    total_dr_c = sum(int(e["debit_cents"]) for e in entries)
    total_cr_c = sum(int(e["credit_cents"]) for e in entries)
    balanced = total_dr_c == total_cr_c
    return entries, total_dr_c, total_cr_c, balanced


# ---------------------------------------------------------------------------
# Alerts & Executive Status Classification
# ---------------------------------------------------------------------------


def _build_alerts(
    *,
    policy: dict[str, Any],
    pre_summary: dict[str, Any],
    post_summary: dict[str, Any],
    pre_accounts: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []

    total_cash_c = int(pre_summary["total_cash_cents"])
    pre_unins_c = int(pre_summary["uninsured_exposure_cents"])
    post_unins_c = int(post_summary["uninsured_exposure_cents"])
    pre_unins_pct = Decimal(str(pre_summary["uninsured_pct"]))
    fdic_cap_c = int(policy["fdic_cap_per_charter_cents"])

    # 1. UNINSURED_DEPOSIT_RISK
    if pre_unins_c > 0:
        exposed_ids = sorted(str(a["account_id"]) for a in pre_accounts if int(a["uninsured_cents"]) > 0)
        severity = (
            "CRITICAL"
            if (
                post_unins_c > 0
                or pre_unins_pct >= _CRITICAL_UNINSURED_SHARE_PCT
                or pre_unins_c >= _CRITICAL_UNINSURED_CENTS
            )
            else "HIGH"
        )
        remediation = (
            "Recommended sweep eliminates 100% of uninsured exposure to $0.00."
            if post_unins_c == 0
            else f"Residual uninsured exposure of {_fmt_usd(post_unins_c)} remains; add additional FDIC sweep charters or Treasury custody."
        )
        alerts.append(
            {
                "code": "UNINSURED_DEPOSIT_RISK",
                "severity": severity,
                "scope": ", ".join(exposed_ids) if exposed_ids else "PORTFOLIO",
                "amount_cents": pre_unins_c,
                "amount_usd": _cents_to_usd(pre_unins_c),
                "title": f"Uninsured Bank Deposit Exposure ({_fmt_usd(pre_unins_c)} / {pre_summary['uninsured_pct']:.2f}%)",
                "message": (
                    f"{_fmt_usd(pre_unins_c)} ({pre_summary['uninsured_pct']:.2f}% of total cash) "
                    f"exceeds the {_fmt_usd(fdic_cap_c)} per-charter FDIC insurance cap across "
                    f"{', '.join(exposed_ids)}. {remediation}"
                ),
            }
        )

    # 2. CONCENTRATION_SINGLE_BANK
    max_charter = str(pre_summary["max_single_bank_charter"] or "")
    max_charter_c = int(pre_summary["max_single_bank_cents"])
    max_charter_pct = Decimal(str(pre_summary["max_single_bank_pct"]))
    if (
        total_cash_c > 0
        and max_charter
        and max_charter_c > fdic_cap_c
        and max_charter_pct >= _CONCENTRATION_HIGH_PCT
    ):
        sev = "CRITICAL" if max_charter_pct >= _CONCENTRATION_CRITICAL_PCT else "HIGH"
        alerts.append(
            {
                "code": "CONCENTRATION_SINGLE_BANK",
                "severity": sev,
                "scope": max_charter,
                "amount_cents": max_charter_c,
                "amount_usd": _cents_to_usd(max_charter_c),
                "title": f"Single-Bank Counterparty Concentration ({max_charter}: {pre_summary['max_single_bank_pct']:.2f}%)",
                "message": (
                    f"{_fmt_usd(max_charter_c)} ({pre_summary['max_single_bank_pct']:.2f}% of corporate cash) "
                    f"is concentrated at a single depository charter ({max_charter}), exceeding the "
                    f"{_fmt_usd(fdic_cap_c)} FDIC limit. Diversify across Treasury custody and insured sweep charters."
                ),
            }
        )

    # 3. IDLE_CASH_YIELD_DRAG
    inc_gross_c = int(post_summary["incremental_gross_yield_cents"])
    inc_at_c = int(post_summary["incremental_after_tax_yield_cents"])
    pickup_bps = int(post_summary["yield_pickup_bps"])
    if inc_gross_c > 0 and (
        pickup_bps >= _IDLE_YIELD_DRAG_MIN_BPS or inc_gross_c >= _IDLE_YIELD_DRAG_MIN_CENTS
    ):
        sev = (
            "HIGH"
            if (inc_gross_c >= _IDLE_YIELD_DRAG_HIGH_CENTS or pickup_bps >= _IDLE_YIELD_DRAG_HIGH_BPS)
            else "MEDIUM"
        )
        alerts.append(
            {
                "code": "IDLE_CASH_YIELD_DRAG",
                "severity": sev,
                "scope": "PORTFOLIO",
                "amount_cents": inc_gross_c,
                "amount_usd": _cents_to_usd(inc_gross_c),
                "title": f"Idle Cash Yield Drag ({_fmt_usd(inc_gross_c, signed=True)}/yr Gross Opportunity)",
                "message": (
                    f"Pre-sweep blended APY is {pre_summary['blended_apy_pct']:.2f}% "
                    f"({_fmt_usd(int(pre_summary['annual_gross_yield_cents']))}/yr). "
                    f"Executing the Treasury sweep & T-Bill ladder lifts blended APY to "
                    f"{post_summary['blended_apy_pct']:.2f}% ({_fmt_bps(pickup_bps)}), capturing "
                    f"{_fmt_usd(inc_gross_c, signed=True)}/yr gross ({_fmt_usd(inc_at_c, signed=True)}/yr after-tax)."
                ),
            }
        )

    # 4. STATE_TAX_EXEMPT_TREASURY_UPSIDE
    state_rate = Decimal(str(policy["state_tax_rate_pct"]))
    state_saved_c = int(post_summary["state_tax_saved_cents"])
    if state_rate > _ZERO and state_saved_c > 0:
        alerts.append(
            {
                "code": "STATE_TAX_EXEMPT_TREASURY_UPSIDE",
                "severity": "INFO",
                "scope": "US_TREASURY",
                "amount_cents": state_saved_c,
                "amount_usd": _cents_to_usd(state_saved_c),
                "title": f"US Treasury State-Tax Exemption Saves {_fmt_usd(state_saved_c)}/yr",
                "message": (
                    f"At a {policy['state_tax_rate_pct']:.2f}% state tax rate, allocating excess cash into "
                    f"state-tax-exempt US Treasury Bills & 100%-Treasury Gov MMF eliminates "
                    f"{_fmt_usd(state_saved_c)}/yr in state income tax and lifts State-Tax-Equivalent APY "
                    f"to {post_summary['tax_equivalent_apy_pct']:.2f}%."
                ),
            }
        )

    return alerts


def _classify_status(
    *,
    pre_summary: dict[str, Any],
    post_summary: dict[str, Any],
    transfers: list[dict[str, Any]],
    fdic_compliance_verified: bool,
) -> str:
    pre_unins_c = int(pre_summary["uninsured_exposure_cents"])
    post_unins_c = int(post_summary["uninsured_exposure_cents"])
    pre_unins_pct = Decimal(str(pre_summary["uninsured_pct"]))

    if (
        post_unins_c > 0
        or not fdic_compliance_verified
        or pre_unins_pct >= _CRITICAL_UNINSURED_SHARE_PCT
        or pre_unins_c >= _CRITICAL_UNINSURED_CENTS
    ):
        return "FDIC_RISK_CRITICAL"

    if pre_unins_c > 0 or len(transfers) > 0:
        return "SWEEP_ACTION_RECOMMENDED"

    return "OPTIMIZED"


# ---------------------------------------------------------------------------
# Main Public Optimizer Entrypoint
# ---------------------------------------------------------------------------


def optimize_treasury_sweep(
    treasury_payload: dict[str, Any] | None = None,
    *,
    demo: bool = False,
    shop_name: str = _DEFAULT_SHOP,
    as_of_date: str = _DEFAULT_AS_OF_DATE,
    state_tax_rate_pct: float | Decimal | None = None,
    federal_tax_rate_pct: float | Decimal | None = None,
) -> dict[str, Any]:
    """Run deterministic Corporate Treasury, FDIC Sweep & US T-Bill Yield Ladder optimization.

    Pure sidecar: deep-copies `treasury_payload` immediately and NEVER mutates caller inputs.
    Performs exact `Decimal` integer-cent math (`ROUND_HALF_UP`) and exact `Fraction` Hamilton
    Largest-Remainder allocation, verifies 5 mathematical invariants (`0c` drift), and anchors
    all deterministic claims under an RFC-6962 SHA-256 Merkle root (`treasury_merkle_root`).
    """
    _parse_strict_bool(demo, "demo")

    if treasury_payload is None:
        if demo:
            working = copy.deepcopy(demo_treasury_sweep_payload())
        else:
            raise ValueError("treasury_payload is required when demo=False")
    else:
        if not isinstance(treasury_payload, dict):
            raise ValueError(
                f"treasury_payload must be a dict or None, got {type(treasury_payload).__name__}"
            )
        working = copy.deepcopy(treasury_payload)

    resolved_shop = (
        _clean_single_line(
            shop_name if shop_name != _DEFAULT_SHOP else (working.get("shop_name") or shop_name)
        )
        or _DEFAULT_SHOP
    )
    raw_as_of = (
        as_of_date if as_of_date != _DEFAULT_AS_OF_DATE else (working.get("as_of_date") or as_of_date)
    )
    as_of_dt = _parse_iso_date(raw_as_of, "as_of_date")
    resolved_as_of = as_of_dt.isoformat()

    # 1. Strictly parse policy, current accounts, and sweep destinations
    policy = _parse_policy(
        working,
        override_state_tax_rate_pct=state_tax_rate_pct,
        override_federal_tax_rate_pct=federal_tax_rate_pct,
    )
    fdic_cap_c = int(policy["fdic_cap_per_charter_cents"])
    fed_rate: Decimal = policy["federal_tax_rate_pct_dec"]
    state_rate: Decimal = policy["state_tax_rate_pct_dec"]

    parsed_accounts = _parse_accounts(working, fdic_cap_per_charter_cents=fdic_cap_c)
    parsed_destinations = _parse_destinations(working, fdic_cap_per_charter_cents=fdic_cap_c)

    # Merge existing accounts and sweep destinations into one canonical position universe.
    # If an existing account_id also appears in destinations (e.g., idempotent re-run on an
    # already-swept portfolio), preserve its pre_balance_cents while honoring destination metadata.
    positions_by_id: dict[str, dict[str, Any]] = {}
    for acct in parsed_accounts:
        aid = str(acct["account_id"])
        pos = dict(acct)
        pos["pre_balance_cents"] = int(acct["balance_cents"])
        pos["max_capacity_cents"] = acct["fdic_cap_cents"]
        pos["target_weight"] = None
        pos["is_pre_existing"] = True
        positions_by_id[aid] = pos

    for dest in parsed_destinations:
        did = str(dest["account_id"])
        if did in positions_by_id:
            existing = positions_by_id[did]
            if existing["account_type"] != dest["account_type"]:
                raise ValueError(
                    f"Account/destination id collision {did!r} with mismatched account_type "
                    f"{existing['account_type']!r} vs {dest['account_type']!r}"
                )
            existing["max_capacity_cents"] = dest["max_capacity_cents"]
            existing["fdic_cap_cents"] = dest["fdic_cap_cents"]
            existing["target_weight"] = dest["target_weight"]
            existing["apy_pct_dec"] = dest["apy_pct_dec"]
            existing["state_tax_exempt"] = dest["state_tax_exempt"]
        else:
            pos = dict(dest)
            pos["pre_balance_cents"] = 0
            pos["is_pre_existing"] = False
            positions_by_id[did] = pos

    positions = [positions_by_id[aid] for aid in sorted(positions_by_id.keys())]
    total_cash_c = sum(int(p["pre_balance_cents"]) for p in positions)

    # --- Step 1: Pre-Sweep Audit ---
    pre_positions = [p for p in positions if bool(p["is_pre_existing"])]
    pre_fdic_map = _audit_fdic_exposure(
        pre_positions, balance_key="pre_balance_cents", fdic_cap_per_charter_cents=fdic_cap_c
    )

    pre_sweep_accounts: list[dict[str, Any]] = []
    pre_charter_totals: dict[str, int] = {}
    pre_weighted_apy_num = _ZERO
    pre_weighted_tey_num = _ZERO

    for acct in sorted(pre_positions, key=lambda x: str(x["account_id"])):
        aid = str(acct["account_id"])
        bal_c = int(acct["pre_balance_cents"])
        apy_dec: Decimal = acct["apy_pct_dec"]
        exempt = bool(acct["state_tax_exempt"])
        tey_dec = _compute_tax_equivalent_apy(
            apy_dec, state_tax_exempt=exempt, state_tax_rate_pct=state_rate
        )
        at_dec = _compute_after_tax_apy(
            apy_dec,
            state_tax_exempt=exempt,
            federal_tax_rate_pct=fed_rate,
            state_tax_rate_pct=state_rate,
        )
        yld = _compute_annual_yield_breakdown(
            bal_c,
            apy_dec,
            state_tax_exempt=exempt,
            federal_tax_rate_pct=fed_rate,
            state_tax_rate_pct=state_rate,
        )
        ins_c, unins_c = pre_fdic_map[aid]
        share_pct = (
            _dec_to_float_2dp((Decimal(bal_c) * _HUNDRED) / Decimal(total_cash_c))
            if total_cash_c > 0
            else 0.0
        )

        if acct["account_type"] in DEPOSITORY_ACCOUNT_TYPES:
            ch = str(acct["bank_charter"])
            pre_charter_totals[ch] = pre_charter_totals.get(ch, 0) + bal_c

        pre_weighted_apy_num += Decimal(bal_c) * apy_dec
        pre_weighted_tey_num += Decimal(bal_c) * tey_dec

        cap_c = acct["fdic_cap_cents"]
        pre_sweep_accounts.append(
            {
                "account_id": aid,
                "name": str(acct["name"]),
                "institution": str(acct["institution"]),
                "bank_charter": str(acct["bank_charter"]),
                "account_type": str(acct["account_type"]),
                "gl_account_code": str(acct["gl_account_code"]),
                "gl_account_name": str(acct["gl_account_name"]),
                "balance_cents": bal_c,
                "balance_usd": _cents_to_usd(bal_c),
                "share_pct": share_pct,
                "apy_pct": _dec_to_float_2dp(apy_dec),
                "tax_equivalent_apy_pct": _dec_to_float_2dp(tey_dec),
                "after_tax_apy_pct": _dec_to_float_2dp(at_dec),
                "fdic_insured": bool(acct["fdic_insured"]),
                "fdic_cap_cents": int(cap_c) if cap_c is not None else None,
                "fdic_cap_usd": _cents_to_usd(int(cap_c)) if cap_c is not None else None,
                "insured_cents": ins_c,
                "insured_usd": _cents_to_usd(ins_c),
                "uninsured_cents": unins_c,
                "uninsured_usd": _cents_to_usd(unins_c),
                "liquidity": str(acct["liquidity"]),
                "is_t0_liquid": bool(acct["is_t0_liquid"]),
                "state_tax_exempt": exempt,
                "annual_gross_yield_cents": yld["annual_gross_yield_cents"],
                "annual_gross_yield_usd": _cents_to_usd(yld["annual_gross_yield_cents"]),
                "annual_federal_tax_cents": yld["annual_federal_tax_cents"],
                "annual_federal_tax_usd": _cents_to_usd(yld["annual_federal_tax_cents"]),
                "annual_state_tax_cents": yld["annual_state_tax_cents"],
                "annual_state_tax_usd": _cents_to_usd(yld["annual_state_tax_cents"]),
                "annual_after_tax_yield_cents": yld["annual_after_tax_yield_cents"],
                "annual_after_tax_yield_usd": _cents_to_usd(yld["annual_after_tax_yield_cents"]),
                "state_tax_saved_cents": yld["state_tax_saved_cents"],
                "state_tax_saved_usd": _cents_to_usd(yld["state_tax_saved_cents"]),
            }
        )

    pre_unins_c = sum(int(a["uninsured_cents"]) for a in pre_sweep_accounts)
    pre_protected_c = sum(int(a["insured_cents"]) for a in pre_sweep_accounts)
    pre_fdic_ins_c = sum(
        int(a["insured_cents"])
        for a in pre_sweep_accounts
        if a["account_type"] in (*DEPOSITORY_ACCOUNT_TYPES, "FDIC_SWEEP_NETWORK")
    )
    pre_gross_c = sum(int(a["annual_gross_yield_cents"]) for a in pre_sweep_accounts)
    pre_fed_tax_c = sum(int(a["annual_federal_tax_cents"]) for a in pre_sweep_accounts)
    pre_state_tax_c = sum(int(a["annual_state_tax_cents"]) for a in pre_sweep_accounts)
    pre_after_tax_c = sum(int(a["annual_after_tax_yield_cents"]) for a in pre_sweep_accounts)
    pre_t0_c = sum(int(a["balance_cents"]) for a in pre_sweep_accounts if bool(a["is_t0_liquid"]))

    if total_cash_c > 0:
        pre_unins_pct_dec = (Decimal(pre_unins_c) * _HUNDRED) / Decimal(total_cash_c)
        pre_blended_apy_dec = pre_weighted_apy_num / Decimal(total_cash_c)
        pre_tey_dec = pre_weighted_tey_num / Decimal(total_cash_c)
    else:
        pre_unins_pct_dec = _ZERO
        pre_blended_apy_dec = _ZERO
        pre_tey_dec = _ZERO

    if pre_charter_totals:
        max_charter_name, max_charter_c = sorted(
            pre_charter_totals.items(), key=lambda kv: (-kv[1], kv[0])
        )[0]
        max_charter_pct = (
            _dec_to_float_2dp((Decimal(max_charter_c) * _HUNDRED) / Decimal(total_cash_c))
            if total_cash_c > 0
            else 0.0
        )
    else:
        max_charter_name = ""
        max_charter_c = 0
        max_charter_pct = 0.0

    pre_sweep_summary: dict[str, Any] = {
        "total_cash_cents": total_cash_c,
        "total_cash_usd": _cents_to_usd(total_cash_c),
        "fdic_insured_cents": pre_fdic_ins_c,
        "fdic_insured_usd": _cents_to_usd(pre_fdic_ins_c),
        "protected_cash_cents": pre_protected_c,
        "protected_cash_usd": _cents_to_usd(pre_protected_c),
        "uninsured_exposure_cents": pre_unins_c,
        "uninsured_exposure_usd": _cents_to_usd(pre_unins_c),
        "uninsured_pct": _dec_to_float_2dp(pre_unins_pct_dec),
        "blended_apy_pct": _dec_to_float_2dp(pre_blended_apy_dec),
        "tax_equivalent_apy_pct": _dec_to_float_2dp(pre_tey_dec),
        "annual_gross_yield_cents": pre_gross_c,
        "annual_gross_yield_usd": _cents_to_usd(pre_gross_c),
        "annual_federal_tax_cents": pre_fed_tax_c,
        "annual_federal_tax_usd": _cents_to_usd(pre_fed_tax_c),
        "annual_state_tax_cents": pre_state_tax_c,
        "annual_state_tax_usd": _cents_to_usd(pre_state_tax_c),
        "annual_after_tax_yield_cents": pre_after_tax_c,
        "annual_after_tax_yield_usd": _cents_to_usd(pre_after_tax_c),
        "t0_liquid_cash_cents": pre_t0_c,
        "t0_liquid_cash_usd": _cents_to_usd(pre_t0_c),
        "max_single_bank_charter": max_charter_name or None,
        "max_single_bank_cents": max_charter_c,
        "max_single_bank_usd": _cents_to_usd(max_charter_c),
        "max_single_bank_pct": max_charter_pct,
        "account_count": len(pre_sweep_accounts),
    }

    # --- Steps 2 & 3: Deterministic Optimal Sweep & Treasury Yield Ladder ---
    post_balances = _run_optimal_sweep_allocation(positions, policy=policy)
    for pos in positions:
        pos["post_balance_cents"] = int(post_balances[str(pos["account_id"])])

    post_fdic_map = _audit_fdic_exposure(
        positions, balance_key="post_balance_cents", fdic_cap_per_charter_cents=fdic_cap_c
    )

    # --- Step 4: Post-Sweep Yield, TEY, Tax Savings & ACT/360 T-Bill Metrics ---
    post_sweep_allocations: list[dict[str, Any]] = []
    post_weighted_apy_num = _ZERO
    post_weighted_tey_num = _ZERO
    post_weighted_mat_num = _ZERO

    for pos in sorted(
        positions,
        key=lambda p: (
            0
            if p["account_type"] == "DEPOSITORY_CHECKING"
            else (
                1
                if p["account_type"] == "DEPOSITORY_SAVINGS"
                else (
                    2
                    if p["account_type"] == "FDIC_SWEEP_NETWORK"
                    else (3 if p["account_type"] == "GOV_MMF" else 4)
                )
            ),
            int(p["maturity_days"] or 0),
            str(p["account_id"]),
        ),
    ):
        aid = str(pos["account_id"])
        pre_c = int(pos["pre_balance_cents"])
        bal_c = int(pos["post_balance_cents"])
        delta_c = bal_c - pre_c
        atype = str(pos["account_type"])
        apy_dec = pos["apy_pct_dec"]
        exempt = bool(pos["state_tax_exempt"])

        tey_dec = _compute_tax_equivalent_apy(
            apy_dec, state_tax_exempt=exempt, state_tax_rate_pct=state_rate
        )
        at_dec = _compute_after_tax_apy(
            apy_dec,
            state_tax_exempt=exempt,
            federal_tax_rate_pct=fed_rate,
            state_tax_rate_pct=state_rate,
        )
        yld = _compute_annual_yield_breakdown(
            bal_c,
            apy_dec,
            state_tax_exempt=exempt,
            federal_tax_rate_pct=fed_rate,
            state_tax_rate_pct=state_rate,
        )
        ins_c, unins_c = post_fdic_map[aid]
        share_pct = (
            _dec_to_float_2dp((Decimal(bal_c) * _HUNDRED) / Decimal(total_cash_c))
            if total_cash_c > 0
            else 0.0
        )

        post_weighted_apy_num += Decimal(bal_c) * apy_dec
        post_weighted_tey_num += Decimal(bal_c) * tey_dec

        if atype == "US_TBILL" and pos["maturity_days"] is not None:
            mat_days = int(pos["maturity_days"])
            post_weighted_mat_num += Decimal(bal_c) * Decimal(mat_days)
            tbill_info = _compute_tbill_act360_metrics(
                purchase_cost_cents=bal_c,
                discount_rate_pct=apy_dec,
                maturity_days=mat_days,
                as_of_dt=as_of_dt,
            )
        else:
            tbill_info = {
                "maturity_days": 0 if bool(pos["is_t0_liquid"]) else None,
                "maturity_date": None,
                "day_count_convention": "ACT/365",
                "tbill_discount_price_per_100": None,
                "tbill_bond_equivalent_yield_pct": None,
                "tbill_maturity_face_value_cents": None,
                "tbill_maturity_face_value_usd": None,
                "tbill_maturity_discount_cents": None,
                "tbill_maturity_discount_usd": None,
            }

        if bal_c == 0:
            role = "AVAILABLE_UNUSED"
        elif atype in DEPOSITORY_ACCOUNT_TYPES:
            role = "OPERATING_DEPOSITORY"
        elif atype in ("FDIC_SWEEP_NETWORK", "GOV_MMF"):
            role = "SWEEP_LIQUIDITY"
        else:
            role = "TREASURY_LADDER"

        cap_c = pos["fdic_cap_cents"]
        post_sweep_allocations.append(
            {
                "account_id": aid,
                "name": str(pos["name"]),
                "institution": str(pos["institution"]),
                "bank_charter": str(pos["bank_charter"]),
                "account_type": atype,
                "role": role,
                "gl_account_code": str(pos["gl_account_code"]),
                "gl_account_name": str(pos["gl_account_name"]),
                "pre_balance_cents": pre_c,
                "pre_balance_usd": _cents_to_usd(pre_c),
                "balance_cents": bal_c,
                "balance_usd": _cents_to_usd(bal_c),
                "net_change_cents": delta_c,
                "net_change_usd": _cents_to_usd(delta_c),
                "share_pct": share_pct,
                "apy_pct": _dec_to_float_2dp(apy_dec),
                "tax_equivalent_apy_pct": _dec_to_float_2dp(tey_dec),
                "after_tax_apy_pct": _dec_to_float_2dp(at_dec),
                "liquidity": str(pos["liquidity"]),
                "is_t0_liquid": bool(pos["is_t0_liquid"]),
                "state_tax_exempt": exempt,
                "fdic_insured": bool(pos["fdic_insured"]),
                "fdic_cap_cents": int(cap_c) if cap_c is not None else None,
                "fdic_cap_usd": _cents_to_usd(int(cap_c)) if cap_c is not None else None,
                "insured_cents": ins_c,
                "insured_usd": _cents_to_usd(ins_c),
                "uninsured_cents": unins_c,
                "uninsured_usd": _cents_to_usd(unins_c),
                "annual_gross_yield_cents": yld["annual_gross_yield_cents"],
                "annual_gross_yield_usd": _cents_to_usd(yld["annual_gross_yield_cents"]),
                "annual_federal_tax_cents": yld["annual_federal_tax_cents"],
                "annual_federal_tax_usd": _cents_to_usd(yld["annual_federal_tax_cents"]),
                "annual_state_tax_cents": yld["annual_state_tax_cents"],
                "annual_state_tax_usd": _cents_to_usd(yld["annual_state_tax_cents"]),
                "annual_after_tax_yield_cents": yld["annual_after_tax_yield_cents"],
                "annual_after_tax_yield_usd": _cents_to_usd(yld["annual_after_tax_yield_cents"]),
                "state_tax_saved_cents": yld["state_tax_saved_cents"],
                "state_tax_saved_usd": _cents_to_usd(yld["state_tax_saved_cents"]),
                **tbill_info,
            }
        )

    post_total_c = sum(int(a["balance_cents"]) for a in post_sweep_allocations)
    post_unins_c = sum(int(a["uninsured_cents"]) for a in post_sweep_allocations)
    post_fdic_ins_c = sum(
        int(a["insured_cents"])
        for a in post_sweep_allocations
        if a["account_type"] in (*DEPOSITORY_ACCOUNT_TYPES, "FDIC_SWEEP_NETWORK")
    )
    post_treasury_backed_c = sum(
        int(a["balance_cents"])
        for a in post_sweep_allocations
        if a["account_type"] in ("GOV_MMF", "US_TBILL")
    )
    post_protected_c = post_fdic_ins_c + post_treasury_backed_c
    post_gross_c = sum(int(a["annual_gross_yield_cents"]) for a in post_sweep_allocations)
    post_fed_tax_c = sum(int(a["annual_federal_tax_cents"]) for a in post_sweep_allocations)
    post_state_tax_c = sum(int(a["annual_state_tax_cents"]) for a in post_sweep_allocations)
    post_after_tax_c = sum(int(a["annual_after_tax_yield_cents"]) for a in post_sweep_allocations)
    post_state_saved_c = sum(int(a["state_tax_saved_cents"]) for a in post_sweep_allocations)
    post_t0_c = sum(int(a["balance_cents"]) for a in post_sweep_allocations if bool(a["is_t0_liquid"]))
    tbill_total_c = sum(
        int(a["balance_cents"]) for a in post_sweep_allocations if a["account_type"] == "US_TBILL"
    )

    inc_gross_c = post_gross_c - pre_gross_c
    inc_after_tax_c = post_after_tax_c - pre_after_tax_c
    unins_reduction_c = pre_unins_c - post_unins_c

    if total_cash_c > 0:
        post_unins_pct_dec = (Decimal(post_unins_c) * _HUNDRED) / Decimal(total_cash_c)
        post_blended_apy_dec = post_weighted_apy_num / Decimal(total_cash_c)
        post_tey_dec = post_weighted_tey_num / Decimal(total_cash_c)
        post_t0_pct_dec = (Decimal(post_t0_c) * _HUNDRED) / Decimal(total_cash_c)
        wam_days_dec = post_weighted_mat_num / Decimal(total_cash_c)
    else:
        post_unins_pct_dec = _ZERO
        post_blended_apy_dec = _ZERO
        post_tey_dec = _ZERO
        post_t0_pct_dec = _ZERO
        wam_days_dec = _ZERO

    yield_pickup_bps = _round_int_half_up((post_blended_apy_dec - pre_blended_apy_dec) * _HUNDRED)

    # --- Step 5: Exact Transfer Matching & Balanced CPA Treasury Journal ---
    transfers, transfer_conservation_verified = _build_transfers_and_verify(positions, post_balances)
    total_transferred_c = sum(int(t["amount_cents"]) for t in transfers)

    journal_entries, total_dr_c, total_cr_c, journal_balanced = _build_treasury_journal(
        positions, transfers, as_of_date=resolved_as_of
    )

    post_sweep_summary: dict[str, Any] = {
        "total_cash_cents": post_total_c,
        "total_cash_usd": _cents_to_usd(post_total_c),
        "fdic_insured_cents": post_fdic_ins_c,
        "fdic_insured_usd": _cents_to_usd(post_fdic_ins_c),
        "treasury_backed_cents": post_treasury_backed_c,
        "treasury_backed_usd": _cents_to_usd(post_treasury_backed_c),
        "protected_cash_cents": post_protected_c,
        "protected_cash_usd": _cents_to_usd(post_protected_c),
        "uninsured_exposure_cents": post_unins_c,
        "uninsured_exposure_usd": _cents_to_usd(post_unins_c),
        "uninsured_pct": _dec_to_float_2dp(post_unins_pct_dec),
        "uninsured_reduction_cents": unins_reduction_c,
        "uninsured_reduction_usd": _cents_to_usd(unins_reduction_c),
        "blended_apy_pct": _dec_to_float_2dp(post_blended_apy_dec),
        "yield_pickup_bps": yield_pickup_bps,
        "tax_equivalent_apy_pct": _dec_to_float_2dp(post_tey_dec),
        "annual_gross_yield_cents": post_gross_c,
        "annual_gross_yield_usd": _cents_to_usd(post_gross_c),
        "annual_federal_tax_cents": post_fed_tax_c,
        "annual_federal_tax_usd": _cents_to_usd(post_fed_tax_c),
        "annual_state_tax_cents": post_state_tax_c,
        "annual_state_tax_usd": _cents_to_usd(post_state_tax_c),
        "annual_after_tax_yield_cents": post_after_tax_c,
        "annual_after_tax_yield_usd": _cents_to_usd(post_after_tax_c),
        "incremental_gross_yield_cents": inc_gross_c,
        "incremental_gross_yield_usd": _cents_to_usd(inc_gross_c),
        "incremental_after_tax_yield_cents": inc_after_tax_c,
        "incremental_after_tax_yield_usd": _cents_to_usd(inc_after_tax_c),
        "state_tax_saved_cents": post_state_saved_c,
        "state_tax_saved_usd": _cents_to_usd(post_state_saved_c),
        "t0_liquid_cash_cents": post_t0_c,
        "t0_liquid_cash_usd": _cents_to_usd(post_t0_c),
        "t0_liquid_pct": _dec_to_float_2dp(post_t0_pct_dec),
        "tbill_ladder_total_cents": tbill_total_c,
        "tbill_ladder_total_usd": _cents_to_usd(tbill_total_c),
        "weighted_avg_maturity_days": _dec_to_float_2dp(wam_days_dec),
        "total_transferred_cents": total_transferred_c,
        "total_transferred_usd": _cents_to_usd(total_transferred_c),
        "transfer_count": len(transfers),
    }

    # --- 5-Way Exact-Cent Mathematical Invariant Proofs ---
    sweep_conservation_verified = (
        post_total_c == total_cash_c
        and sum(int(a["balance_cents"]) for a in pre_sweep_accounts) == total_cash_c
        and post_protected_c + post_unins_c == total_cash_c
    )

    # Check every depository charter sum <= fdic_cap_per_charter_cents AND post_unins_c == 0
    post_charter_sums: dict[str, int] = {}
    for alloc in post_sweep_allocations:
        if alloc["account_type"] in DEPOSITORY_ACCOUNT_TYPES:
            ch = str(alloc["bank_charter"])
            post_charter_sums[ch] = post_charter_sums.get(ch, 0) + int(alloc["balance_cents"])
    depository_within_cap = all(bal <= fdic_cap_c for bal in post_charter_sums.values())
    sweep_within_cap = all(
        (alloc["fdic_cap_cents"] is None or int(alloc["balance_cents"]) <= int(alloc["fdic_cap_cents"]))
        for alloc in post_sweep_allocations
        if alloc["account_type"] == "FDIC_SWEEP_NETWORK"
    )
    fdic_compliance_verified = (post_unins_c == 0) and depository_within_cap and sweep_within_cap

    effective_liquidity_floor_c = min(int(policy["required_liquid_cash_cents"]), total_cash_c)
    liquidity_floor_verified = post_t0_c >= effective_liquidity_floor_c

    if not sweep_conservation_verified:
        raise AssertionError("Treasury sweep 0c cash conservation invariant violated")
    if not transfer_conservation_verified:
        raise AssertionError("Treasury transfer 0c conservation/simulation invariant violated")
    if not journal_balanced:
        raise AssertionError(
            f"Treasury CPA journal out of balance: DR {total_dr_c} != CR {total_cr_c}"
        )

    policy_out: dict[str, Any] = {
        "operating_cash_floor_cents": policy["operating_cash_floor_cents"],
        "operating_cash_floor_usd": policy["operating_cash_floor_usd"],
        "upcoming_30d_obligations_cents": policy["upcoming_30d_obligations_cents"],
        "upcoming_30d_obligations_usd": policy["upcoming_30d_obligations_usd"],
        "required_liquid_cash_cents": policy["required_liquid_cash_cents"],
        "required_liquid_cash_usd": policy["required_liquid_cash_usd"],
        "effective_liquidity_floor_cents": effective_liquidity_floor_c,
        "effective_liquidity_floor_usd": _cents_to_usd(effective_liquidity_floor_c),
        "state_tax_rate_pct": policy["state_tax_rate_pct"],
        "federal_tax_rate_pct": policy["federal_tax_rate_pct"],
        "combined_taxable_rate_pct": policy["combined_taxable_rate_pct"],
        "fdic_cap_per_charter_cents": fdic_cap_c,
        "fdic_cap_per_charter_usd": policy["fdic_cap_per_charter_usd"],
        "liquidity_tranche_pct": policy["liquidity_tranche_pct"],
    }

    # --- Alerts & Executive Status ---
    alerts = _build_alerts(
        policy=policy_out,
        pre_summary=pre_sweep_summary,
        post_summary=post_sweep_summary,
        pre_accounts=pre_sweep_accounts,
    )
    status = _classify_status(
        pre_summary=pre_sweep_summary,
        post_summary=post_sweep_summary,
        transfers=transfers,
        fdic_compliance_verified=fdic_compliance_verified,
    )

    # --- Deterministic RFC-6962 SHA-256 Merkle Root (excludes volatile generated_at & markdown) ---
    merkle_claims: list[dict[str, Any]] = [
        {
            "claim_type": "treasury_header",
            "schema_version": SCHEMA_VERSION,
            "shop_name": resolved_shop,
            "as_of_date": resolved_as_of,
            "status": status,
            "policy": policy_out,
            "pre_sweep_summary": pre_sweep_summary,
            "post_sweep_summary": post_sweep_summary,
            "sweep_conservation_verified": sweep_conservation_verified,
            "transfer_conservation_verified": transfer_conservation_verified,
            "fdic_compliance_verified": fdic_compliance_verified,
            "liquidity_floor_verified": liquidity_floor_verified,
            "journal_balanced": journal_balanced,
            "total_debits_cents": total_dr_c,
            "total_credits_cents": total_cr_c,
        }
    ]
    for acct in sorted(pre_sweep_accounts, key=lambda x: str(x["account_id"])):
        merkle_claims.append({"claim_type": "pre_sweep_account", "data": acct})
    for alloc in sorted(post_sweep_allocations, key=lambda x: str(x["account_id"])):
        merkle_claims.append({"claim_type": "post_sweep_allocation", "data": alloc})
    for xfer in sorted(
        transfers,
        key=lambda x: (str(x["from_account_id"]), str(x["to_account_id"]), int(x["amount_cents"])),
    ):
        merkle_claims.append({"claim_type": "transfer", "data": xfer})
    merkle_claims.append(
        {
            "claim_type": "treasury_cpa_journal",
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
                key=lambda a: (str(a["code"]), str(a["severity"]), str(a["scope"])),
            ),
        }
    )

    leaf_hashes = [_hash_leaf(_canonical_json(claim)) for claim in merkle_claims]
    treasury_merkle_root = _merkle_root(leaf_hashes)

    # --- Executive Summary Strings ---
    summary = (
        f"{resolved_shop} Treasury Sweep ({resolved_as_of}) [{status}]: "
        f"Total Cash {_fmt_usd(total_cash_c)} | "
        f"Uninsured {_fmt_usd(pre_unins_c)} ({pre_sweep_summary['uninsured_pct']:.2f}%) -> "
        f"{_fmt_usd(post_unins_c)} ({post_sweep_summary['uninsured_pct']:.2f}%) | "
        f"Blended APY {pre_sweep_summary['blended_apy_pct']:.2f}% -> "
        f"{post_sweep_summary['blended_apy_pct']:.2f}% (TEY {post_sweep_summary['tax_equivalent_apy_pct']:.2f}%) | "
        f"Incremental Yield {_fmt_usd(inc_gross_c, signed=True)}/yr gross "
        f"({_fmt_usd(inc_after_tax_c, signed=True)}/yr after-tax)"
    )
    summary_text = (
        f"{summary}. State tax saved ({policy_out['state_tax_rate_pct']:.2f}%): "
        f"{_fmt_usd(post_state_saved_c)}/yr | "
        f"T+0 Liquid Cash: {_fmt_usd(post_t0_c)} (floor {_fmt_usd(effective_liquidity_floor_c)}) | "
        f"Transfers: {len(transfers)} ({_fmt_usd(total_transferred_c)}) | "
        f"CPA Journal DR == CR: {_fmt_usd(total_dr_c)} | "
        f"Alerts: {len(alerts)}."
    )

    generated_at = datetime.now(timezone.utc).isoformat()

    result: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "shop_name": resolved_shop,
        "as_of_date": resolved_as_of,
        "generated_at": generated_at,
        "status": status,
        "summary": summary,
        "summary_text": summary_text,
        "policy": policy_out,
        "pre_sweep_summary": pre_sweep_summary,
        "post_sweep_summary": post_sweep_summary,
        "pre_sweep_accounts": pre_sweep_accounts,
        "post_sweep_allocations": post_sweep_allocations,
        "transfers": transfers,
        "journal_entries": journal_entries,
        "total_debits_cents": total_dr_c,
        "total_credits_cents": total_cr_c,
        "total_debits_usd": _cents_to_usd(total_dr_c),
        "total_credits_usd": _cents_to_usd(total_cr_c),
        "alerts": alerts,
        "sweep_conservation_verified": sweep_conservation_verified,
        "transfer_conservation_verified": transfer_conservation_verified,
        "fdic_compliance_verified": fdic_compliance_verified,
        "liquidity_floor_verified": liquidity_floor_verified,
        "journal_balanced": journal_balanced,
        "merkle_leaf_count": len(leaf_hashes),
        "treasury_merkle_root": treasury_merkle_root,
        "deterministic": True,
        "offline": True,
        "free": True,
    }
    result["rendered_markdown"] = format_treasury_sweep_markdown(result)
    return result


# ---------------------------------------------------------------------------
# Pipe-Safe GitHub-Flavored Markdown CFO / Treasury / CPA Renderer
# ---------------------------------------------------------------------------


def format_treasury_sweep_markdown(result: dict[str, Any]) -> str:
    """Render an institutional CFO/treasury/CPA-ready pipe-safe GitHub-flavored Markdown report."""
    rep = _as_dict(result)
    shop = _md_escape(rep.get("shop_name") or _DEFAULT_SHOP)
    as_of = _md_escape(rep.get("as_of_date") or _DEFAULT_AS_OF_DATE)
    schema = _md_escape(rep.get("schema_version") or SCHEMA_VERSION)
    status = _md_escape(rep.get("status") or "OPTIMIZED")
    summary = _clean_single_line(rep.get("summary") or rep.get("summary_text") or "")
    merkle = _md_escape(rep.get("treasury_merkle_root") or "")

    pol = _as_dict(rep.get("policy"))
    pre = _as_dict(rep.get("pre_sweep_summary"))
    post = _as_dict(rep.get("post_sweep_summary"))
    pre_accts = [a for a in (rep.get("pre_sweep_accounts") or []) if isinstance(a, dict)]
    post_allocs = [a for a in (rep.get("post_sweep_allocations") or []) if isinstance(a, dict)]
    transfers = [t for t in (rep.get("transfers") or []) if isinstance(t, dict)]
    journal_entries = [j for j in (rep.get("journal_entries") or []) if isinstance(j, dict)]
    alerts = [a for a in (rep.get("alerts") or []) if isinstance(a, dict)]

    total_cash_c = _cents_field(pre, "total_cash_cents", "total_cash_usd")
    pre_unins_c = _cents_field(pre, "uninsured_exposure_cents", "uninsured_exposure_usd")
    post_unins_c = _cents_field(post, "uninsured_exposure_cents", "uninsured_exposure_usd")
    pre_gross_c = _cents_field(pre, "annual_gross_yield_cents", "annual_gross_yield_usd")
    post_gross_c = _cents_field(post, "annual_gross_yield_cents", "annual_gross_yield_usd")
    inc_gross_c = _cents_field(post, "incremental_gross_yield_cents", "incremental_gross_yield_usd")
    inc_at_c = _cents_field(post, "incremental_after_tax_yield_cents", "incremental_after_tax_yield_usd")
    state_saved_c = _cents_field(post, "state_tax_saved_cents", "state_tax_saved_usd")
    post_t0_c = _cents_field(post, "t0_liquid_cash_cents", "t0_liquid_cash_usd")
    req_liq_c = _cents_field(pol, "effective_liquidity_floor_cents", "effective_liquidity_floor_usd")
    fdic_cap_c = _cents_field(pol, "fdic_cap_per_charter_cents", "fdic_cap_per_charter_usd")

    pre_unins_pct = _opt_float(pre, "uninsured_pct")
    post_unins_pct = _opt_float(post, "uninsured_pct")
    pre_apy = _opt_float(pre, "blended_apy_pct")
    post_apy = _opt_float(post, "blended_apy_pct")
    post_tey = _opt_float(post, "tax_equivalent_apy_pct")
    fed_tax_pct = _opt_float(pol, "federal_tax_rate_pct")
    state_tax_pct = _opt_float(pol, "state_tax_rate_pct")
    pickup_bps = _safe_int(post.get("yield_pickup_bps"), 0)

    def _badge(flag: bool) -> str:
        return "PASS (`0c`)" if flag else "FAIL"

    lines: list[str] = [
        f"## Omni-One Corporate Treasury, FDIC Sweep & T-Bill Yield Ladder: {shop}",
        "",
        f"> **{summary or f'Corporate treasury & FDIC sweep report ({status})'}**",
        "",
        (
            f"- **Status**: `{status}` | **As-Of Date**: `{as_of}` | "
            f"**Total Cash**: **`{_fmt_usd(total_cash_c)}`** | "
            f"**FDIC Cap / Charter**: `{_fmt_usd(fdic_cap_c)}` | **Schema**: `{schema}`"
        ),
        (
            f"- **FDIC Risk Elimination**: Uninsured Exposure **`{_fmt_usd(pre_unins_c)}`** "
            f"(`{_fmt_pct(pre_unins_pct)}`) -> **`{_fmt_usd(post_unins_c)}`** "
            f"(`{_fmt_pct(post_unins_pct)}`) | "
            f"Post-Sweep T+0 Liquid Cash **`{_fmt_usd(post_t0_c)}`** (Floor `{_fmt_usd(req_liq_c)}`)"
        ),
        (
            f"- **Yield & State-Tax Optimization** (Fed `{_fmt_pct(fed_tax_pct)}` / State `{_fmt_pct(state_tax_pct)}`): "
            f"Blended APY **`{_fmt_pct(pre_apy)}`** -> **`{_fmt_pct(post_apy)}`** (`{_fmt_bps(pickup_bps)}`) | "
            f"State-Tax-Equivalent APY (TEY) **`{_fmt_pct(post_tey)}`** | "
            f"Gross Yield `{_fmt_usd(pre_gross_c)}` -> `{_fmt_usd(post_gross_c)}/yr` "
            f"(**`{_fmt_usd(inc_gross_c, signed=True)}/yr`** gross / "
            f"**`{_fmt_usd(inc_at_c, signed=True)}/yr`** after-tax; State Tax Saved **`{_fmt_usd(state_saved_c)}/yr`**)"
        ),
        (
            f"- **5-Way Exact-Cent Treasury Proofs**: "
            f"Sweep Conservation {_badge(bool(rep.get('sweep_conservation_verified')))} | "
            f"Transfer Conservation {_badge(bool(rep.get('transfer_conservation_verified')))} | "
            f"FDIC Compliance {'PASS' if bool(rep.get('fdic_compliance_verified')) else 'FAIL'} | "
            f"Liquidity Floor {'PASS' if bool(rep.get('liquidity_floor_verified')) else 'FAIL'} | "
            f"CPA Journal {_badge(bool(rep.get('journal_balanced')))}"
        ),
        f"- **RFC-6962 Treasury Merkle Root**: `{merkle}`",
    ]

    # Section 1: Pre-Sweep Bank Cash & FDIC Exposure Audit
    lines.extend(["", f"### 1. Pre-Sweep Bank Cash & FDIC Charter Exposure Audit (`{len(pre_accts)}`)", ""])
    if not pre_accts:
        lines.append("_No bank accounts reported._")
    else:
        lines.extend(
            [
                "| Account | Institution / Charter | Type | Balance | Share | APY | FDIC Cap | Insured | Uninsured | Gross Yield / Yr | After-Tax / Yr |",
                "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for acct in pre_accts:
            aid = _md_escape(acct.get("account_id") or "")
            aname = _md_escape(acct.get("name") or "")
            inst = _md_escape(acct.get("institution") or "")
            atype = _md_escape(acct.get("account_type") or "")
            bal_c = _cents_field(acct, "balance_cents", "balance_usd")
            ins_c = _cents_field(acct, "insured_cents", "insured_usd")
            unins_c = _cents_field(acct, "uninsured_cents", "uninsured_usd")
            gy_c = _cents_field(acct, "annual_gross_yield_cents", "annual_gross_yield_usd")
            aty_c = _cents_field(acct, "annual_after_tax_yield_cents", "annual_after_tax_yield_usd")
            cap_raw = acct.get("fdic_cap_cents")
            cap_str = _fmt_usd(int(cap_raw)) if isinstance(cap_raw, int) and not isinstance(cap_raw, bool) else "Unlimited"
            unins_str = f"**{_fmt_usd(unins_c)}**" if unins_c > 0 else _fmt_usd(unins_c)
            lines.append(
                f"| `{aid}` {aname} | {inst} | `{atype}` | **{_fmt_usd(bal_c)}** | "
                f"{_fmt_pct(_opt_float(acct, 'share_pct'))} | {_fmt_pct(_opt_float(acct, 'apy_pct'))} | "
                f"{cap_str} | {_fmt_usd(ins_c)} | {unins_str} | {_fmt_usd(gy_c)} | {_fmt_usd(aty_c)} |"
            )

    # Section 2: Post-Sweep Optimal Allocation & US T-Bill Yield Ladder
    lines.extend(["", f"### 2. Post-Sweep Optimal Allocation & T-Bill Yield Ladder (`{len(post_allocs)}`)", ""])
    if not post_allocs:
        lines.append("_No post-sweep allocations generated._")
    else:
        lines.extend(
            [
                "| Account / Tranche | Type | Role | Post Balance | Delta | Share | APY | State TEY | Liquidity | ACT/360 Price | Uninsured | Gross / Yr | After-Tax / Yr |",
                "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: |",
            ]
        )
        for alloc in post_allocs:
            aid = _md_escape(alloc.get("account_id") or "")
            aname = _md_escape(alloc.get("name") or "")
            atype = _md_escape(alloc.get("account_type") or "")
            role = _md_escape(alloc.get("role") or "")
            bal_c = _cents_field(alloc, "balance_cents", "balance_usd")
            chg_c = _cents_field(alloc, "net_change_cents", "net_change_usd")
            unins_c = _cents_field(alloc, "uninsured_cents", "uninsured_usd")
            gy_c = _cents_field(alloc, "annual_gross_yield_cents", "annual_gross_yield_usd")
            aty_c = _cents_field(alloc, "annual_after_tax_yield_cents", "annual_after_tax_yield_usd")
            liq = _md_escape(alloc.get("liquidity") or "")
            price_val = _opt_float(alloc, "tbill_discount_price_per_100")
            price_str = f"{price_val:.6f}" if price_val is not None else "-"
            lines.append(
                f"| `{aid}` {aname} | `{atype}` | `{role}` | **{_fmt_usd(bal_c)}** | "
                f"{_fmt_usd(chg_c, signed=True)} | {_fmt_pct(_opt_float(alloc, 'share_pct'))} | "
                f"{_fmt_pct(_opt_float(alloc, 'apy_pct'))} | **{_fmt_pct(_opt_float(alloc, 'tax_equivalent_apy_pct'))}** | "
                f"`{liq}` | {price_str} | {_fmt_usd(unins_c)} | {_fmt_usd(gy_c)} | {_fmt_usd(aty_c)} |"
            )

    # Section 3: Deterministic Treasury Transfer Instructions
    lines.extend(["", f"### 3. Deterministic Treasury Transfer Instructions (`{len(transfers)}`)", ""])
    if not transfers:
        lines.append("_No sweep transfers required (portfolio already satisfies FDIC & liquidity policy)._")
    else:
        lines.extend(
            [
                "| Transfer ID | From Account | To Destination | Rail | Timing | Amount | Purpose |",
                "| --- | --- | --- | --- | --- | ---: | --- |",
            ]
        )
        sum_xfer_c = 0
        for xfer in transfers:
            xid = _md_escape(xfer.get("transfer_id") or "")
            frm = f"`{_md_escape(xfer.get('from_account_id') or '')}` {_md_escape(xfer.get('from_account_name') or '')}"
            to = f"`{_md_escape(xfer.get('to_account_id') or '')}` {_md_escape(xfer.get('to_account_name') or '')}"
            rail = _md_escape(xfer.get("settlement_rail") or "")
            timing = _md_escape(xfer.get("settlement_timing") or "")
            amt_c = _cents_field(xfer, "amount_cents", "amount_usd")
            sum_xfer_c += amt_c
            purpose = _md_escape(xfer.get("purpose") or "")
            lines.append(
                f"| `{xid}` | {frm} | {to} | `{rail}` | `{timing}` | **{_fmt_usd(amt_c)}** | {purpose} |"
            )
        lines.append(
            f"| **TOTAL** | | **Exact Transfer Conservation (`0c` drift)** | | | **{_fmt_usd(sum_xfer_c)}** | |"
        )

    # Section 4: Balanced CPA Treasury Transfer Journal Entry
    lines.extend(["", f"### 4. Balanced CPA Treasury Transfer Journal (`{as_of}`)", ""])
    if not journal_entries:
        lines.append("_No treasury transfer journal entries required (`$0.00` DR == `$0.00` CR)._")
    else:
        lines.extend(
            [
                "| GL Account | Account Name | Type | Debit | Credit | Memo |",
                "| --- | --- | --- | ---: | ---: | --- |",
            ]
        )
        sum_dr_c = 0
        sum_cr_c = 0
        for entry in journal_entries:
            acode = _md_escape(entry.get("account_code") or "")
            aname = _md_escape(entry.get("account_name") or "")
            atype = _md_escape(entry.get("account_type") or "ASSET")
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

    # Section 5: Treasury Risk, Concentration & Tax Alerts
    lines.extend(["", f"### 5. Treasury Risk, Concentration & Tax Alerts (`{len(alerts)}`)", ""])
    if not alerts:
        lines.append("_No uninsured deposit, concentration, or yield-drag alerts raised._")
    else:
        lines.extend(
            [
                "| Severity | Code | Scope | Amount | Title | Detail |",
                "| --- | --- | --- | ---: | --- | --- |",
            ]
        )
        for alert in alerts:
            sev = _md_escape(alert.get("severity") or "INFO").upper()
            code = _md_escape(alert.get("code") or "")
            scope = _md_escape(alert.get("scope") or "PORTFOLIO")
            amt_c = _cents_field(alert, "amount_cents", "amount_usd")
            title = _md_escape(alert.get("title") or "")
            msg = _md_escape(alert.get("message") or "")
            lines.append(
                f"| `{sev}` | `{code}` | `{scope}` | {_fmt_usd(amt_c)} | **{title}** | {msg} |"
            )

    # Section 6: Cryptographic Integrity Anchor
    lines.extend(
        [
            "",
            "### 6. Cryptographic Integrity Anchor (RFC-6962 SHA-256)",
            "",
            f"- **Treasury Merkle Root**: `{merkle}`",
            (
                f"- **Invariants**: "
                f"Sweep {_badge(bool(rep.get('sweep_conservation_verified')))} | "
                f"Transfers {_badge(bool(rep.get('transfer_conservation_verified')))} | "
                f"FDIC {'PASS' if bool(rep.get('fdic_compliance_verified')) else 'FAIL'} | "
                f"Liquidity {'PASS' if bool(rep.get('liquidity_floor_verified')) else 'FAIL'} | "
                f"CPA Journal {_badge(bool(rep.get('journal_balanced')))}"
            ),
        ]
    )

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "SCHEMA_VERSION",
    "TREASURY_SCHEMA_VERSION",
    "FDIC_INSURANCE_CAP_USD",
    "FDIC_INSURANCE_CAP_CENTS",
    "TREASURY_STATUSES",
    "DEPOSITORY_ACCOUNT_TYPES",
    "DESTINATION_TYPES",
    "ACCOUNT_TYPES",
    "ALERT_CODES",
    "ALERT_SEVERITIES",
    "TREASURY_CHART_OF_ACCOUNTS",
    "demo_treasury_sweep_payload",
    "optimize_treasury_sweep",
    "format_treasury_sweep_markdown",
]
