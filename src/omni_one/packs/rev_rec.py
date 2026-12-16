"""
Deterministic ASC 606 Deferred Revenue Waterfall & Multi-Element Contract Recognition Engine (`revrec-1.0`).
=============================================================================================================
Pure deterministic, stdlib-only, offline, $0 exact-`Decimal` / exact-`Fraction` ASC 606 revenue
recognition engine built for commerce, SaaS, subscription, and multi-element finance teams.

Capabilities:
  1. ASC 606 Step 4 Standalone Selling Price (SSP) Allocation:
       - Allocates each contract's net transaction price (`gross_contract_value - credit_memos`)
         proportionally across its performance obligations using exact rational (`fractions.Fraction`)
         Hamilton Largest-Remainder integer-cent apportionment.
       - Guarantees exact `0c` drift:
         `sum(ob["allocated_price_cents"] for ob in contract["obligations"]) == net_transaction_price_cents`.
  2. Multi-Method ASC 606 Step 5 Performance Obligation Recognition:
       - `POINT_IN_TIME`: recognizes 100% of allocated price upon delivery (`delivery_period`).
       - `MILESTONE`: recognizes 100% upon milestone completion (`milestone_period`, gated by
         `milestone_completed`).
       - `RATABLE_MONTHLY`: spreads allocated price evenly across `term_months` via exact Hamilton
         Largest-Remainder apportionment so even prime month counts (`7`, `11`, `13`, `24`, ...)
         sum to `allocated_price_cents` with exact `0c` residue and `<= 1c` inter-month spread.
       - `GIFT_CARD_BREAKAGE`: recognizes actual redemptions plus exact proportional ASC 606-10-55-48
         breakage `redeemed * (breakage_rate / (1 - breakage_rate))` (`ROUND_HALF_UP`), strictly
         capped at total unredeemed contract liability.
  3. Full-Horizon Deferred Revenue Rollforward Waterfall & Short-Term / Long-Term Split:
       - Period-by-period rollforward satisfying for EVERY period `p`:
           `beginning_deferred_cents + billings_cents - credit_memos_cents - recognized_cents
            == ending_deferred_cents`
         and exact period continuity `period[i].beginning == period[i - 1].ending`.
       - Balance sheet liability split as of `report_period`:
           - Short-Term Deferred Revenue (`<= 12` months after `report_period`, plus on-demand
             unredeemed gift card liabilities and open current obligations)
           - Long-Term Deferred Revenue (`> 12` months after `report_period`)
           - Exact tie-out: `short_term_deferred_cents + long_term_deferred_cents == ending_deferred_cents`.
  4. Balanced CPA ASC 606 Period Journal Entries (`report_period`):
       - Billings (`DR AR/Cash / CR Deferred Revenue`)
       - Credit Memos / Refunds (`DR Deferred Revenue / CR Credit Memos / Refunds Payable`)
       - Revenue Recognition (`DR Deferred Revenue / CR Recognized Revenue`)
       - Gift Card Breakage (`DR Deferred Revenue / CR Gift Card Breakage Revenue`)
       - Exact tie-out: `total_debits_cents == total_credits_cents` (`0c` drift).
  5. 5-Way Exact-Cent Mathematical Invariants & RFC-6962 SHA-256 Merkle Anchor:
       - `ssp_conservation_verified`
       - `recognition_conservation_verified`
       - `rollforward_conservation_verified`
       - `liability_split_verified`
       - `journal_balanced`
       - `revrec_merkle_root`: 64-char hex RFC-6962 SHA-256 Merkle root (`0x00` leaf / `0x01`
         internal node over RFC-8785 JCS canonical claims, excluding volatile `generated_at`).

Design guarantees:
- 100% exact `Decimal` integer-cent arithmetic (`ROUND_HALF_UP`) & exact `Fraction` Hamilton
  Largest-Remainder apportionment: zero floating-point drift.
- Pure sidecar: NEVER mutates caller `rev_rec_payload` (`copy.deepcopy`).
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
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from fractions import Fraction
from typing import Any

SCHEMA_VERSION = "revrec-1.0"
REVREC_SCHEMA_VERSION = SCHEMA_VERSION

REV_REC_STATUSES: tuple[str, ...] = (
    "AUDIT_READY",
    "REVIEW_REQUIRED",
)

RECOGNITION_METHODS: tuple[str, ...] = (
    "POINT_IN_TIME",
    "MILESTONE",
    "RATABLE_MONTHLY",
    "GIFT_CARD_BREAKAGE",
)

ALERT_CODES: tuple[str, ...] = (
    "LONG_TERM_DEFERRED_LIABILITY",
    "BUNDLE_SSP_DISCOUNT_ALLOCATION",
    "GIFT_CARD_BREAKAGE_RECOGNIZED",
    "UNRECOGNIZED_BACKLOG_CONCENTRATION",
)

ALERT_SEVERITIES: tuple[str, ...] = (
    "CRITICAL",
    "HIGH",
    "MEDIUM",
    "INFO",
)

REV_REC_CHART_OF_ACCOUNTS: dict[str, dict[str, str]] = {
    "1200": {
        "code": "1200",
        "name": "Accounts Receivable / Cash",
        "statement": "balance_sheet",
        "normal_balance": "debit",
    },
    "1210": {
        "code": "1210",
        "name": "Credit Memos & Refunds Payable / AR Credit",
        "statement": "balance_sheet",
        "normal_balance": "credit",
    },
    "2400": {
        "code": "2400",
        "name": "Deferred Revenue (Contract Liability)",
        "statement": "balance_sheet",
        "normal_balance": "credit",
    },
    "4000": {
        "code": "4000",
        "name": "Recognized Revenue — Contracts & Subscriptions",
        "statement": "income_statement",
        "normal_balance": "credit",
    },
    "4050": {
        "code": "4050",
        "name": "Recognized Revenue — Gift Card Redemptions",
        "statement": "income_statement",
        "normal_balance": "credit",
    },
    "4060": {
        "code": "4060",
        "name": "Recognized Revenue — Gift Card Breakage (ASC 606)",
        "statement": "income_statement",
        "normal_balance": "credit",
    },
}

_ZERO = Decimal(0)
_ONE = Decimal(1)
_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)
_TEN_THOUSAND = 10_000
_SHORT_TERM_MONTHS_LIMIT = 12

_DEFAULT_SHOP = "our shop"
_DEFAULT_REPORT_PERIOD = "2026-12"

# CPA Audit Alert Thresholds
_HIGH_BUNDLE_DISCOUNT_PCT = Decimal("25.0")
_HIGH_LT_DEFERRED_SHARE_PCT = Decimal("50.0")
_HIGH_BREAKAGE_RATE_PCT = Decimal("15.0")
_BACKLOG_CONCENTRATION_WARN_PCT = Decimal("50.0")
_BACKLOG_CONCENTRATION_HIGH_PCT = Decimal("70.0")

_PERIOD_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")

_LEAF_PREFIX = b"\x00"
_NODE_PREFIX = b"\x01"
_EMPTY_MERKLE_ROOT = hashlib.sha256(b"OMNI-ONE:REVREC:EMPTY").hexdigest()


# ---------------------------------------------------------------------------
# Exact Decimal, Fraction, Period, Validation & Sanitization Helpers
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


def _parse_period(value: Any, name: str) -> str:
    """Validate and normalize a `YYYY-MM` period string."""
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a 'YYYY-MM' string, got {value!r}")
    cleaned = value.strip()
    m = _PERIOD_RE.match(cleaned)
    if not m:
        raise ValueError(f"{name} must match 'YYYY-MM' (month 01-12), got {value!r}")
    year = int(m.group(1))
    month = int(m.group(2))
    if year < 1900 or year > 2999:
        raise ValueError(f"{name} year out of supported range [1900, 2999], got {value!r}")
    return f"{year:04d}-{month:02d}"


def _period_to_index(period: str) -> int:
    year = int(period[:4])
    month = int(period[5:7])
    return year * 12 + (month - 1)


def _index_to_period(index: int) -> str:
    year, month_zero = divmod(index, 12)
    return f"{year:04d}-{month_zero + 1:02d}"


def _add_months(period: str, offset: int) -> str:
    return _index_to_period(_period_to_index(period) + offset)


def _months_after(target_period: str, base_period: str) -> int:
    return _period_to_index(target_period) - _period_to_index(base_period)


def _period_range(start_period: str, end_period: str) -> list[str]:
    start_idx = _period_to_index(start_period)
    end_idx = _period_to_index(end_period)
    if end_idx < start_idx:
        raise ValueError(f"Period range invalid: start {start_period!r} > end {end_period!r}")
    return [_index_to_period(i) for i in range(start_idx, end_idx + 1)]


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
# Deterministic Realistic 4-Contract ASC 606 Demo Fixture
# ---------------------------------------------------------------------------


def demo_rev_rec_payload() -> dict[str, Any]:
    """Return a rich, deterministic 4-contract ASC 606 commerce/SaaS fixture (`report_period = 2026-12`).

    Contracts:
      1. `CTR-001` — Enterprise Multi-Element Bundle (`$36,000.00` billed `2026-10`, total SSP `$40,000.00`,
         `10.0%` bundled discount allocated proportionally via ASC 606 Step 4 Hamilton Largest-Remainder):
           - `POB-1A`: POS Hardware Kit (`POINT_IN_TIME`, delivered `2026-10`, SSP `$8,000.00` -> `$7,200.00`)
           - `POB-1B`: Onboarding & Migration (`MILESTONE`, completed `2026-11`, SSP `$4,000.00` -> `$3,600.00`)
           - `POB-1C`: 12-Month Cloud Commerce SaaS (`RATABLE_MONTHLY`, `2026-10` for `12` mo,
             SSP `$28,000.00` -> `$25,200.00` = `$2,100.00/mo`)
      2. `CTR-002` — 24-Month Multi-Year Prepaid Subscription (`$48,000.00` billed `2026-11`,
         `RATABLE_MONTHLY` for `24` mo = `$2,000.00/mo` -> spans BOTH Short-Term `<= 12 mo`
         (`$24,000.00`) and Long-Term `> 12 mo` (`$20,000.00`) deferred revenue as of `2026-12`).
      3. `CTR-003` — Prepaid Subscription Box Batch with Credit Memo (`$18,500.00` billed `2026-12`,
         `$500.00` credit memo in `2026-12`, net `$18,000.00` recognized `RATABLE_MONTHLY` over
         `6` mo starting `2026-12` = `$3,000.00/mo`).
      4. `CTR-004` — Holiday Gift Cards Sold (`$10,000.00` billed `2026-11`, `GIFT_CARD_BREAKAGE`
         with `8.0%` historical breakage rate, redemptions `$2,300.00` in `2026-11` -> `+$200.00`
         breakage and `$4,600.00` in `2026-12` -> `+$400.00` breakage; `$2,500.00` remaining deferred).
    """
    return {
        "shop_name": _DEFAULT_SHOP,
        "report_period": _DEFAULT_REPORT_PERIOD,
        "contracts": [
            {
                "contract_id": "CTR-001",
                "customer_name": "Northstar Retail Group",
                "description": "Enterprise Multi-Element POS Hardware, Onboarding & 12-Month Cloud SaaS Bundle",
                "billing_period": "2026-10",
                "contract_value_usd": 36_000.00,
                "credit_memos": [],
                "obligations": [
                    {
                        "obligation_id": "POB-1A",
                        "name": "POS Hardware Kit",
                        "recognition_method": "POINT_IN_TIME",
                        "delivery_period": "2026-10",
                        "delivered": True,
                        "ssp_usd": 8_000.00,
                    },
                    {
                        "obligation_id": "POB-1B",
                        "name": "Onboarding & Migration",
                        "recognition_method": "MILESTONE",
                        "milestone_period": "2026-11",
                        "milestone_completed": True,
                        "ssp_usd": 4_000.00,
                    },
                    {
                        "obligation_id": "POB-1C",
                        "name": "12-Month Cloud Commerce SaaS",
                        "recognition_method": "RATABLE_MONTHLY",
                        "start_period": "2026-10",
                        "term_months": 12,
                        "ssp_usd": 28_000.00,
                    },
                ],
            },
            {
                "contract_id": "CTR-002",
                "customer_name": "Meridian Commerce Corp",
                "description": "24-Month Multi-Year Prepaid Enterprise Commerce Subscription",
                "billing_period": "2026-11",
                "contract_value_usd": 48_000.00,
                "credit_memos": [],
                "obligations": [
                    {
                        "obligation_id": "POB-2A",
                        "name": "24-Month Prepaid Commerce SaaS",
                        "recognition_method": "RATABLE_MONTHLY",
                        "start_period": "2026-11",
                        "term_months": 24,
                        "ssp_usd": 48_000.00,
                    },
                ],
            },
            {
                "contract_id": "CTR-003",
                "customer_name": "Artisan Roasters Subscription Batch",
                "description": "6-Month Prepaid Subscription Box Batch with Q4 Partial Cancellation Credit Memo",
                "billing_period": "2026-12",
                "contract_value_usd": 18_500.00,
                "credit_memos": [
                    {
                        "memo_id": "CM-001",
                        "period": "2026-12",
                        "amount_usd": 500.00,
                        "reason": "Partial batch cancellation refund prior to fulfillment",
                    },
                ],
                "obligations": [
                    {
                        "obligation_id": "POB-3A",
                        "name": "6-Month Prepaid Subscription Box Fulfillment",
                        "recognition_method": "RATABLE_MONTHLY",
                        "start_period": "2026-12",
                        "term_months": 6,
                        "ssp_usd": 18_000.00,
                    },
                ],
            },
            {
                "contract_id": "CTR-004",
                "customer_name": "Holiday Gift Card Program (Q4 Cohort)",
                "description": "Holiday Gift Cards Sold with 8.0% Historical ASC 606 Proportional Breakage",
                "billing_period": "2026-11",
                "contract_value_usd": 10_000.00,
                "credit_memos": [],
                "obligations": [
                    {
                        "obligation_id": "POB-4A",
                        "name": "Holiday Gift Card Liability & Breakage Pool",
                        "recognition_method": "GIFT_CARD_BREAKAGE",
                        "breakage_rate_pct": 8.0,
                        "ssp_usd": 10_000.00,
                        "redemptions": [
                            {"period": "2026-11", "amount_usd": 2_300.00},
                            {"period": "2026-12", "amount_usd": 4_600.00},
                        ],
                    },
                ],
            },
        ],
    }


# ---------------------------------------------------------------------------
# Strict Input Parsing & Contract / Obligation Normalization
# ---------------------------------------------------------------------------


def _parse_credit_memos(
    raw_contract: dict[str, Any],
    *,
    billing_period: str,
    context: str,
) -> list[dict[str, Any]]:
    """Parse contract credit memos / refunds into exact integer cents."""
    parsed: list[dict[str, Any]] = []
    raw_cms = raw_contract.get("credit_memos")
    if raw_cms is not None:
        if not isinstance(raw_cms, list):
            raise ValueError(f"{context}.credit_memos must be a list, got {type(raw_cms).__name__}")
        for idx, entry in enumerate(raw_cms):
            if not isinstance(entry, dict):
                raise ValueError(
                    f"{context}.credit_memos[{idx}] must be a dict, got {type(entry).__name__}"
                )
            cm_ctx = f"{context}.credit_memos[{idx}]"
            memo_id = _clean_single_line(entry.get("memo_id") or entry.get("id")) or f"CM-{idx + 1:03d}"
            cm_period = _parse_period(entry.get("period", billing_period), f"{cm_ctx}.period")
            amt_c = _parse_money_cents(
                entry,
                usd_keys=("amount_usd", "credit_usd"),
                cents_keys=("amount_cents", "credit_cents"),
                context=cm_ctx,
                allow_zero=True,
                required=True,
            )
            assert amt_c is not None
            reason = _clean_single_line(entry.get("reason") or entry.get("description") or "Credit memo / refund")
            parsed.append(
                {
                    "memo_id": memo_id,
                    "period": cm_period,
                    "amount_cents": amt_c,
                    "amount_usd": _cents_to_usd(amt_c),
                    "reason": reason,
                }
            )
    else:
        # Optional shorthand `credit_memo_usd` / `credit_memo_cents` on the contract
        shorthand_c = _parse_money_cents(
            raw_contract,
            usd_keys=("credit_memo_usd",),
            cents_keys=("credit_memo_cents",),
            context=context,
            allow_zero=True,
            required=False,
            default_cents=None,
        )
        if shorthand_c is not None and shorthand_c > 0:
            cm_period = _parse_period(
                raw_contract.get("credit_memo_period", billing_period),
                f"{context}.credit_memo_period",
            )
            parsed.append(
                {
                    "memo_id": "CM-001",
                    "period": cm_period,
                    "amount_cents": shorthand_c,
                    "amount_usd": _cents_to_usd(shorthand_c),
                    "reason": _clean_single_line(
                        raw_contract.get("credit_memo_reason") or "Credit memo / refund"
                    ),
                }
            )
    return parsed


def _parse_gift_card_redemptions(raw_ob: dict[str, Any], context: str) -> dict[str, int]:
    """Parse gift card redemptions (list of dicts or period->USD map) into sorted period -> cents."""
    raw_reds = raw_ob.get("redemptions")
    by_period: dict[str, int] = {}
    if raw_reds is None:
        return by_period
    if isinstance(raw_reds, dict):
        for raw_p, raw_amt in raw_reds.items():
            p = _parse_period(raw_p, f"{context}.redemptions[{raw_p!r}]")
            dec = _parse_strict_decimal(raw_amt, f"{context}.redemptions[{raw_p!r}]")
            if dec < _ZERO:
                raise ValueError(f"{context}.redemptions[{raw_p!r}] must be >= 0, got {raw_amt!r}")
            by_period[p] = by_period.get(p, 0) + _to_cents(dec)
        return dict(sorted(by_period.items()))
    if not isinstance(raw_reds, list):
        raise ValueError(
            f"{context}.redemptions must be a list or dict, got {type(raw_reds).__name__}"
        )
    for idx, entry in enumerate(raw_reds):
        if not isinstance(entry, dict):
            raise ValueError(
                f"{context}.redemptions[{idx}] must be a dict, got {type(entry).__name__}"
            )
        r_ctx = f"{context}.redemptions[{idx}]"
        p = _parse_period(entry.get("period"), f"{r_ctx}.period")
        amt_c = _parse_money_cents(
            entry,
            usd_keys=("amount_usd", "redeemed_usd"),
            cents_keys=("amount_cents", "redeemed_cents"),
            context=r_ctx,
            allow_zero=True,
            required=True,
        )
        assert amt_c is not None
        by_period[p] = by_period.get(p, 0) + amt_c
    return dict(sorted(by_period.items()))


def _parse_breakage_rate_pct(raw_ob: dict[str, Any], context: str) -> Decimal:
    """Strictly parse gift card breakage rate percentage in `[0, 100)`."""
    if "breakage_rate_pct" in raw_ob and raw_ob["breakage_rate_pct"] is not None:
        pct = _parse_strict_decimal(raw_ob["breakage_rate_pct"], f"{context}.breakage_rate_pct")
        if pct < _ZERO or pct >= _HUNDRED:
            raise ValueError(
                f"{context}.breakage_rate_pct must be in [0, 100), got {raw_ob['breakage_rate_pct']!r}"
            )
        return pct
    if "breakage_rate" in raw_ob and raw_ob["breakage_rate"] is not None:
        rate = _parse_strict_decimal(raw_ob["breakage_rate"], f"{context}.breakage_rate")
        if rate < _ZERO or rate >= _ONE:
            raise ValueError(
                f"{context}.breakage_rate must be in [0, 1), got {raw_ob['breakage_rate']!r}"
            )
        return rate * _HUNDRED
    return _ZERO


def _parse_obligation(
    raw_ob: dict[str, Any],
    *,
    idx: int,
    contract_id: str,
    billing_period: str,
    single_obligation: bool,
    net_tx_price_cents: int,
    context: str,
) -> dict[str, Any]:
    """Strictly validate and normalize one performance obligation."""
    if not isinstance(raw_ob, dict):
        raise ValueError(f"{context} must be a dict, got {type(raw_ob).__name__}")

    ob_id = _clean_single_line(raw_ob.get("obligation_id") or raw_ob.get("id")) or f"{contract_id}-POB-{idx + 1}"
    ob_name = _clean_single_line(raw_ob.get("name") or raw_ob.get("description")) or f"Performance Obligation #{idx + 1}"

    raw_method = _clean_single_line(raw_ob.get("recognition_method") or raw_ob.get("method") or "").upper()
    if raw_method not in RECOGNITION_METHODS:
        raise ValueError(
            f"{context}.recognition_method must be one of {RECOGNITION_METHODS}, got {raw_ob.get('recognition_method')!r}"
        )

    ssp_c = _parse_money_cents(
        raw_ob,
        usd_keys=("ssp_usd", "standalone_selling_price_usd"),
        cents_keys=("ssp_cents", "standalone_selling_price_cents"),
        context=context,
        allow_zero=True,
        required=False,
        default_cents=None,
    )
    if ssp_c is None:
        if single_obligation:
            ssp_c = net_tx_price_cents
        else:
            raise ValueError(
                f"{context}.ssp_usd is required on multi-obligation contracts for ASC 606 Step 4 allocation"
            )

    out: dict[str, Any] = {
        "obligation_id": ob_id,
        "name": ob_name,
        "recognition_method": raw_method,
        "ssp_cents": ssp_c,
        "start_period": None,
        "term_months": None,
        "milestone_completed": None,
        "delivered": None,
        "breakage_rate_pct_dec": None,
        "redemptions_by_period": {},
    }

    if raw_method == "POINT_IN_TIME":
        raw_deliv_flag = raw_ob.get("delivered", True)
        delivered = _parse_strict_bool(True if raw_deliv_flag is None else raw_deliv_flag, f"{context}.delivered")
        raw_deliv_p = (
            raw_ob.get("delivery_period")
            or raw_ob.get("recognition_period")
            or raw_ob.get("start_period")
        )
        deliv_period = (
            _parse_period(raw_deliv_p, f"{context}.delivery_period")
            if raw_deliv_p is not None
            else (billing_period if delivered else None)
        )
        out["delivered"] = delivered
        out["start_period"] = deliv_period
        out["term_months"] = 1
    elif raw_method == "MILESTONE":
        raw_comp_flag = raw_ob.get("milestone_completed", True)
        completed = _parse_strict_bool(
            True if raw_comp_flag is None else raw_comp_flag, f"{context}.milestone_completed"
        )
        raw_ms_p = (
            raw_ob.get("milestone_period")
            or raw_ob.get("completion_period")
            or raw_ob.get("delivery_period")
            or raw_ob.get("recognition_period")
            or raw_ob.get("start_period")
        )
        ms_period = (
            _parse_period(raw_ms_p, f"{context}.milestone_period")
            if raw_ms_p is not None
            else (billing_period if completed else None)
        )
        out["milestone_completed"] = completed
        out["start_period"] = ms_period
        out["term_months"] = 1
    elif raw_method == "RATABLE_MONTHLY":
        raw_start_p = raw_ob.get("start_period")
        start_period = (
            _parse_period(raw_start_p, f"{context}.start_period")
            if raw_start_p is not None
            else billing_period
        )
        raw_months = raw_ob.get("term_months")
        if raw_months is None:
            raw_months = raw_ob.get("months")
        if raw_months is None:
            raw_months = raw_ob.get("service_months")
        if raw_months is None:
            raise ValueError(f"{context}.term_months is required for RATABLE_MONTHLY obligations")
        term_months = _parse_nonneg_int(raw_months, f"{context}.term_months", min_value=1)
        out["start_period"] = start_period
        out["term_months"] = term_months
    else:  # GIFT_CARD_BREAKAGE
        out["breakage_rate_pct_dec"] = _parse_breakage_rate_pct(raw_ob, context)
        out["redemptions_by_period"] = _parse_gift_card_redemptions(raw_ob, context)
        out["start_period"] = billing_period

    return out


def _parse_contracts(raw_contracts: Any) -> list[dict[str, Any]]:
    """Strictly parse and validate all customer contracts and their performance obligations."""
    if raw_contracts is None:
        return []
    if not isinstance(raw_contracts, list):
        raise ValueError(f"contracts must be a list, got {type(raw_contracts).__name__}")

    parsed_contracts: list[dict[str, Any]] = []
    seen_contract_ids: set[str] = set()

    for c_idx, raw_c in enumerate(raw_contracts):
        ctx = f"contracts[{c_idx}]"
        if not isinstance(raw_c, dict):
            raise ValueError(f"{ctx} must be a dict, got {type(raw_c).__name__}")

        contract_id = _clean_single_line(raw_c.get("contract_id") or raw_c.get("id")) or f"CTR-{c_idx + 1:03d}"
        if contract_id in seen_contract_ids:
            raise ValueError(f"Duplicate contract_id {contract_id!r} at {ctx}")
        seen_contract_ids.add(contract_id)

        customer_name = _clean_single_line(
            raw_c.get("customer_name") or raw_c.get("customer") or contract_id
        )
        description = _clean_single_line(raw_c.get("description") or f"Customer contract {contract_id}")
        billing_period = _parse_period(raw_c.get("billing_period"), f"{ctx}.billing_period")

        gross_c = _parse_money_cents(
            raw_c,
            usd_keys=(
                "contract_value_usd",
                "gross_contract_value_usd",
                "billed_usd",
                "transaction_price_usd",
            ),
            cents_keys=(
                "contract_value_cents",
                "gross_contract_value_cents",
                "billed_cents",
                "transaction_price_cents",
            ),
            context=ctx,
            allow_zero=True,
            required=True,
        )
        assert gross_c is not None

        credit_memos = _parse_credit_memos(raw_c, billing_period=billing_period, context=ctx)
        total_cm_c = sum(int(cm["amount_cents"]) for cm in credit_memos)
        if total_cm_c > gross_c:
            raise ValueError(
                f"{ctx} total credit memos ({_fmt_usd(total_cm_c)}) exceed gross contract value "
                f"({_fmt_usd(gross_c)})"
            )
        net_tx_price_c = gross_c - total_cm_c

        raw_obs = raw_c.get("obligations")
        if raw_obs is None:
            raw_obs = raw_c.get("performance_obligations")
        if not isinstance(raw_obs, list) or len(raw_obs) == 0:
            raise ValueError(f"{ctx}.obligations must be a non-empty list of obligation dicts")

        parsed_obs: list[dict[str, Any]] = []
        seen_ob_ids: set[str] = set()
        single_ob = len(raw_obs) == 1
        for o_idx, raw_ob in enumerate(raw_obs):
            ob = _parse_obligation(
                raw_ob,
                idx=o_idx,
                contract_id=contract_id,
                billing_period=billing_period,
                single_obligation=single_ob,
                net_tx_price_cents=net_tx_price_c,
                context=f"{ctx}.obligations[{o_idx}]",
            )
            if ob["obligation_id"] in seen_ob_ids:
                raise ValueError(
                    f"Duplicate obligation_id {ob['obligation_id']!r} in contract {contract_id!r}"
                )
            seen_ob_ids.add(ob["obligation_id"])
            parsed_obs.append(ob)

        total_ssp_c = sum(int(ob["ssp_cents"]) for ob in parsed_obs)
        if net_tx_price_c > 0 and total_ssp_c <= 0:
            raise ValueError(
                f"{ctx} total SSP must be > 0 when net transaction price is > 0"
            )

        parsed_contracts.append(
            {
                "contract_id": contract_id,
                "customer_name": customer_name,
                "description": description,
                "billing_period": billing_period,
                "gross_contract_value_cents": gross_c,
                "credit_memos": credit_memos,
                "credit_memos_cents": total_cm_c,
                "net_transaction_price_cents": net_tx_price_c,
                "total_ssp_cents": total_ssp_c,
                "obligations": parsed_obs,
            }
        )

    return parsed_contracts


# ---------------------------------------------------------------------------
# ASC 606 Step 5 Recognition Schedule Builders
# ---------------------------------------------------------------------------


def _build_obligation_schedule(
    ob: dict[str, Any],
    allocated_price_cents: int,
) -> tuple[list[dict[str, Any]], int, bool]:
    """Build exact integer-cent period recognition schedule for one performance obligation.

    Returns:
      `(schedule_rows, remaining_unscheduled_cents, breakage_cap_triggered)`
    Guaranteed exact invariant:
      `sum(row["recognized_cents"] for row in schedule_rows) + remaining_unscheduled_cents
       == allocated_price_cents`.
    """
    method = str(ob["recognition_method"])
    schedule: list[dict[str, Any]] = []
    breakage_cap_triggered = False

    if method == "POINT_IN_TIME":
        if bool(ob["delivered"]) and ob["start_period"] is not None:
            p = str(ob["start_period"])
            schedule.append(
                {
                    "period": p,
                    "recognized_cents": allocated_price_cents,
                    "recognized_usd": _cents_to_usd(allocated_price_cents),
                    "redemption_cents": 0,
                    "breakage_cents": 0,
                }
            )
            remaining = 0
        else:
            remaining = allocated_price_cents
        return schedule, remaining, False

    if method == "MILESTONE":
        if bool(ob["milestone_completed"]) and ob["start_period"] is not None:
            p = str(ob["start_period"])
            schedule.append(
                {
                    "period": p,
                    "recognized_cents": allocated_price_cents,
                    "recognized_usd": _cents_to_usd(allocated_price_cents),
                    "redemption_cents": 0,
                    "breakage_cents": 0,
                }
            )
            remaining = 0
        else:
            remaining = allocated_price_cents
        return schedule, remaining, False

    if method == "RATABLE_MONTHLY":
        start_p = str(ob["start_period"])
        term = int(ob["term_months"])
        monthly_cents = _apportion_hamilton(allocated_price_cents, [1] * term)
        for m_offset, rec_c in enumerate(monthly_cents):
            p = _add_months(start_p, m_offset)
            schedule.append(
                {
                    "period": p,
                    "recognized_cents": rec_c,
                    "recognized_usd": _cents_to_usd(rec_c),
                    "redemption_cents": 0,
                    "breakage_cents": 0,
                }
            )
        return schedule, 0, False

    # GIFT_CARD_BREAKAGE (ASC 606-10-55-46 .. 55-49)
    # Proportional breakage: `redeemed * (breakage_rate / (1 - breakage_rate))`,
    # strictly capped at total unredeemed liability.
    breakage_pct_dec = ob["breakage_rate_pct_dec"]
    assert isinstance(breakage_pct_dec, Decimal)
    breakage_frac = Fraction(breakage_pct_dec) / 100
    redemptions_by_period: dict[str, int] = ob["redemptions_by_period"]

    remaining_liability_c = allocated_price_cents
    for p, redeemed_c in sorted(redemptions_by_period.items()):
        if redeemed_c <= 0:
            continue
        if remaining_liability_c <= 0:
            breakage_cap_triggered = True
            schedule.append(
                {
                    "period": p,
                    "recognized_cents": 0,
                    "recognized_usd": 0.0,
                    "redemption_cents": 0,
                    "breakage_cents": 0,
                }
            )
            continue

        if redeemed_c > remaining_liability_c:
            rec_redemption_c = remaining_liability_c
            breakage_cap_triggered = True
        else:
            rec_redemption_c = redeemed_c

        avail_for_breakage_c = remaining_liability_c - rec_redemption_c
        if breakage_frac > 0:
            raw_breakage_c = _round_half_up_fraction(
                Fraction(redeemed_c) * breakage_frac / (Fraction(1) - breakage_frac)
            )
            if raw_breakage_c > avail_for_breakage_c:
                rec_breakage_c = avail_for_breakage_c
                breakage_cap_triggered = True
            else:
                rec_breakage_c = raw_breakage_c
        else:
            rec_breakage_c = 0

        period_rec_c = rec_redemption_c + rec_breakage_c
        remaining_liability_c -= period_rec_c
        schedule.append(
            {
                "period": p,
                "recognized_cents": period_rec_c,
                "recognized_usd": _cents_to_usd(period_rec_c),
                "redemption_cents": rec_redemption_c,
                "breakage_cents": rec_breakage_c,
            }
        )

    return schedule, remaining_liability_c, breakage_cap_triggered


# ---------------------------------------------------------------------------
# Balanced CPA ASC 606 Period Journal Builder
# ---------------------------------------------------------------------------


def _make_journal_leg(
    account_code: str,
    *,
    debit_cents: int = 0,
    credit_cents: int = 0,
) -> dict[str, Any]:
    acct = REV_REC_CHART_OF_ACCOUNTS[account_code]
    return {
        "account_code": acct["code"],
        "account_name": acct["name"],
        "statement": acct["statement"],
        "normal_balance": acct["normal_balance"],
        "debit_cents": debit_cents,
        "debit_usd": _cents_to_usd(debit_cents),
        "credit_cents": credit_cents,
        "credit_usd": _cents_to_usd(credit_cents),
    }


def _make_journal_entry(
    *,
    entry_id: str,
    entry_type: str,
    period: str,
    description: str,
    lines: list[dict[str, Any]],
) -> dict[str, Any]:
    debits_c = sum(int(ln["debit_cents"]) for ln in lines)
    credits_c = sum(int(ln["credit_cents"]) for ln in lines)
    return {
        "entry_id": entry_id,
        "entry_type": entry_type,
        "period": period,
        "description": description,
        "debits_cents": debits_c,
        "debits_usd": _cents_to_usd(debits_c),
        "credits_cents": credits_c,
        "credits_usd": _cents_to_usd(credits_c),
        "balanced": debits_c == credits_c,
        "lines": lines,
    }


def _build_period_journal_entries(
    *,
    report_period: str,
    period_billings_cents: int,
    period_credit_memos_cents: int,
    period_standard_recognized_cents: int,
    period_gift_redemption_recognized_cents: int,
    period_breakage_recognized_cents: int,
) -> list[dict[str, Any]]:
    """Build balanced double-entry CPA ASC 606 journal entries for `report_period`."""
    entries: list[dict[str, Any]] = []
    seq = 1

    if period_billings_cents > 0:
        entries.append(
            _make_journal_entry(
                entry_id=f"JE-REVREC-{seq:02d}",
                entry_type="billing",
                period=report_period,
                description=f"Record customer contract billings to Deferred Revenue for {report_period}",
                lines=[
                    _make_journal_leg("1200", debit_cents=period_billings_cents),
                    _make_journal_leg("2400", credit_cents=period_billings_cents),
                ],
            )
        )
        seq += 1

    if period_credit_memos_cents > 0:
        entries.append(
            _make_journal_entry(
                entry_id=f"JE-REVREC-{seq:02d}",
                entry_type="credit_memo",
                period=report_period,
                description=f"Reduce Deferred Revenue for customer credit memos / refunds in {report_period}",
                lines=[
                    _make_journal_leg("2400", debit_cents=period_credit_memos_cents),
                    _make_journal_leg("1210", credit_cents=period_credit_memos_cents),
                ],
            )
        )
        seq += 1

    core_rec_c = period_standard_recognized_cents + period_gift_redemption_recognized_cents
    if core_rec_c > 0:
        rec_lines: list[dict[str, Any]] = [_make_journal_leg("2400", debit_cents=core_rec_c)]
        if period_standard_recognized_cents > 0:
            rec_lines.append(_make_journal_leg("4000", credit_cents=period_standard_recognized_cents))
        if period_gift_redemption_recognized_cents > 0:
            rec_lines.append(
                _make_journal_leg("4050", credit_cents=period_gift_redemption_recognized_cents)
            )
        entries.append(
            _make_journal_entry(
                entry_id=f"JE-REVREC-{seq:02d}",
                entry_type="revenue_recognition",
                period=report_period,
                description=f"Recognize earned ASC 606 contract & redemption revenue for {report_period}",
                lines=rec_lines,
            )
        )
        seq += 1

    if period_breakage_recognized_cents > 0:
        entries.append(
            _make_journal_entry(
                entry_id=f"JE-REVREC-{seq:02d}",
                entry_type="gift_card_breakage",
                period=report_period,
                description=(
                    f"Recognize proportional ASC 606-10-55-48 gift card breakage revenue for {report_period}"
                ),
                lines=[
                    _make_journal_leg("2400", debit_cents=period_breakage_recognized_cents),
                    _make_journal_leg("4060", credit_cents=period_breakage_recognized_cents),
                ],
            )
        )

    return entries


# ---------------------------------------------------------------------------
# CPA Audit Alerts & Executive Status Classification
# ---------------------------------------------------------------------------


def _build_alerts(
    *,
    report_period: str,
    contracts_out: list[dict[str, Any]],
    ending_deferred_cents: int,
    long_term_deferred_cents: int,
    remaining_backlog_cents: int,
) -> list[dict[str, Any]]:
    """Evaluate deterministic ASC 606 CPA alerts across contracts and balances."""
    alerts: list[dict[str, Any]] = []

    # 1. Long-Term Deferred Revenue Liability (>12 months)
    if long_term_deferred_cents > 0:
        lt_share_dec = (
            (Decimal(long_term_deferred_cents) * _HUNDRED) / Decimal(ending_deferred_cents)
            if ending_deferred_cents > 0
            else _HUNDRED
        )
        lt_share_pct = _dec_to_float_2dp(lt_share_dec)
        sev = "HIGH" if lt_share_dec >= _HIGH_LT_DEFERRED_SHARE_PCT else "MEDIUM"
        alerts.append(
            {
                "code": "LONG_TERM_DEFERRED_LIABILITY",
                "severity": sev,
                "title": "Non-Current Deferred Revenue (>12 Months)",
                "contract_id": None,
                "amount_cents": long_term_deferred_cents,
                "amount_usd": _cents_to_usd(long_term_deferred_cents),
                "message": (
                    f"{_fmt_usd(long_term_deferred_cents)} ({lt_share_pct:.2f}% of "
                    f"{_fmt_usd(ending_deferred_cents)} ending deferred liability as of {report_period}) "
                    f"is scheduled >12 months out; present separately as Non-Current Deferred Revenue "
                    f"under ASC 606-10-45-2 / ASC 210-10."
                ),
            }
        )

    # 2. Multi-Element Bundle SSP Discount / Premium Allocation
    for c in contracts_out:
        obs = c["obligations"]
        disc_c = int(c["bundle_discount_cents"])
        if len(obs) > 1 and disc_c != 0:
            disc_pct_dec = abs(Decimal(str(c["bundle_discount_pct"])))
            sev = "HIGH" if disc_pct_dec >= _HIGH_BUNDLE_DISCOUNT_PCT else "INFO"
            kind_lbl = "discount" if disc_c > 0 else "premium"
            alerts.append(
                {
                    "code": "BUNDLE_SSP_DISCOUNT_ALLOCATION",
                    "severity": sev,
                    "title": f"ASC 606 Step 4 Bundle SSP Allocation ({c['contract_id']})",
                    "contract_id": c["contract_id"],
                    "amount_cents": abs(disc_c),
                    "amount_usd": _cents_to_usd(abs(disc_c)),
                    "message": (
                        f"Contract {c['contract_id']} ({c['customer_name']}) carries a "
                        f"{_fmt_usd(abs(disc_c))} ({abs(float(c['bundle_discount_pct'])):.2f}%) "
                        f"bundled {kind_lbl} vs total SSP {_fmt_usd(int(c['total_ssp_cents']))}, "
                        f"allocated proportionally across {len(obs)} performance obligations via "
                        f"exact Hamilton Largest-Remainder (0c drift)."
                    ),
                }
            )

    # 3. Gift Card Proportional Breakage Recognized
    for c in contracts_out:
        for ob in c["obligations"]:
            if ob["recognition_method"] != "GIFT_CARD_BREAKAGE":
                continue
            cum_brk_c = int(ob["cumulative_breakage_recognized_cents"])
            period_brk_c = int(ob["period_breakage_recognized_cents"])
            cap_hit = bool(ob["breakage_cap_triggered"])
            if cum_brk_c > 0 or (cap_hit and int(ob["cumulative_recognized_cents"]) > 0):
                rate_val = ob["breakage_rate_pct"]
                rate_dec = Decimal(str(rate_val)) if rate_val is not None else _ZERO
                sev = "HIGH" if (rate_dec > _HIGH_BREAKAGE_RATE_PCT or cap_hit) else "INFO"
                cap_note = (
                    " Breakage cap reached (actual redemptions met/exceeded expected redemption ratio)."
                    if cap_hit
                    else ""
                )
                alerts.append(
                    {
                        "code": "GIFT_CARD_BREAKAGE_RECOGNIZED",
                        "severity": sev,
                        "title": f"ASC 606 Gift Card Breakage ({c['contract_id']})",
                        "contract_id": c["contract_id"],
                        "amount_cents": period_brk_c if period_brk_c > 0 else cum_brk_c,
                        "amount_usd": _cents_to_usd(period_brk_c if period_brk_c > 0 else cum_brk_c),
                        "message": (
                            f"Contract {c['contract_id']} ({ob['obligation_id']}) recognized "
                            f"{_fmt_usd(period_brk_c)} gift card breakage in {report_period} "
                            f"({_fmt_usd(cum_brk_c)} cumulative at {float(rate_dec):.2f}% historical "
                            f"breakage rate; retain ASC 606-10-55-48 breakage study).{cap_note}"
                        ),
                    }
                )

    # 4. Unrecognized Backlog (RPO) Concentration
    if len(contracts_out) >= 2 and remaining_backlog_cents > 0:
        ranked = sorted(
            contracts_out,
            key=lambda item: (-int(item["remaining_backlog_cents"]), str(item["contract_id"])),
        )
        top_c = ranked[0]
        top_backlog_c = int(top_c["remaining_backlog_cents"])
        share_dec = (Decimal(top_backlog_c) * _HUNDRED) / Decimal(remaining_backlog_cents)
        if share_dec > _BACKLOG_CONCENTRATION_WARN_PCT:
            share_pct = _dec_to_float_2dp(share_dec)
            sev = "HIGH" if share_dec >= _BACKLOG_CONCENTRATION_HIGH_PCT else "MEDIUM"
            alerts.append(
                {
                    "code": "UNRECOGNIZED_BACKLOG_CONCENTRATION",
                    "severity": sev,
                    "title": f"Unrecognized Backlog Concentration ({top_c['contract_id']})",
                    "contract_id": top_c["contract_id"],
                    "amount_cents": top_backlog_c,
                    "amount_usd": _cents_to_usd(top_backlog_c),
                    "message": (
                        f"Contract {top_c['contract_id']} ({top_c['customer_name']}) accounts for "
                        f"{_fmt_usd(top_backlog_c)} ({share_pct:.2f}%) of total unrecognized backlog "
                        f"({_fmt_usd(remaining_backlog_cents)}); monitor customer retention & "
                        f"modification risk under ASC 606-10-50-13."
                    ),
                }
            )

    return alerts


def _classify_status(
    *,
    all_invariants_ok: bool,
    alerts: list[dict[str, Any]],
    has_negative_deferred: bool,
) -> str:
    """Classify ASC 606 audit readiness status (`AUDIT_READY` | `REVIEW_REQUIRED`)."""
    if not all_invariants_ok or has_negative_deferred:
        return "REVIEW_REQUIRED"
    if any(str(a.get("severity") or "").upper() in {"HIGH", "CRITICAL"} for a in alerts):
        return "REVIEW_REQUIRED"
    return "AUDIT_READY"


# ---------------------------------------------------------------------------
# Main Public Engine: ASC 606 Deferred Revenue Waterfall
# ---------------------------------------------------------------------------


def run_rev_rec_waterfall(
    rev_rec_payload: dict[str, Any] | None = None,
    *,
    demo: bool = False,
    shop_name: str = _DEFAULT_SHOP,
    report_period: str = _DEFAULT_REPORT_PERIOD,
) -> dict[str, Any]:
    """Run the deterministic ASC 606 Deferred Revenue Waterfall & Multi-Element Recognition Engine.

    Pure sidecar: NEVER mutates `rev_rec_payload` (`copy.deepcopy`).
    Executes exact `Decimal` integer-cent math (`ROUND_HALF_UP`) and exact `Fraction` Hamilton
    Largest-Remainder apportionment, asserts all 5 exact-cent mathematical invariants, computes
    an RFC-6962 SHA-256 Merkle root, and renders pipe-safe GitHub-flavored Markdown.
    """
    _parse_strict_bool(demo, "demo")
    if demo:
        working = copy.deepcopy(demo_rev_rec_payload())
    elif rev_rec_payload is None:
        raise ValueError("rev_rec_payload is required when demo=False")
    elif not isinstance(rev_rec_payload, dict):
        raise ValueError(
            f"rev_rec_payload must be a dict, got {type(rev_rec_payload).__name__}"
        )
    else:
        working = copy.deepcopy(rev_rec_payload)

    # Resolve shop_name & report_period (explicit non-default kwargs override payload metadata)
    resolved_shop = (
        _clean_single_line(
            shop_name if shop_name != _DEFAULT_SHOP else (working.get("shop_name") or shop_name)
        )
        or _DEFAULT_SHOP
    )
    raw_report_period = (
        report_period
        if report_period != _DEFAULT_REPORT_PERIOD
        else (working.get("report_period") if working.get("report_period") is not None else report_period)
    )
    resolved_report_period = _parse_period(raw_report_period, "report_period")

    opt_horizon_start = (
        _parse_period(working["horizon_start"], "horizon_start")
        if working.get("horizon_start") is not None
        else None
    )
    opt_horizon_end = (
        _parse_period(working["horizon_end"], "horizon_end")
        if working.get("horizon_end") is not None
        else None
    )
    if (
        opt_horizon_start is not None
        and opt_horizon_end is not None
        and _period_to_index(opt_horizon_start) > _period_to_index(opt_horizon_end)
    ):
        raise ValueError(
            f"horizon_start ({opt_horizon_start}) must be <= horizon_end ({opt_horizon_end})"
        )

    # 1. Parse & validate all contracts and obligations
    parsed_contracts = _parse_contracts(working.get("contracts"))

    # 2. ASC 606 Step 4 (SSP Allocation) & Step 5 (Recognition Schedules)
    contracts_out: list[dict[str, Any]] = []
    all_event_periods: list[str] = [resolved_report_period]
    if opt_horizon_start is not None:
        all_event_periods.append(opt_horizon_start)
    if opt_horizon_end is not None:
        all_event_periods.append(opt_horizon_end)

    billings_by_period: dict[str, int] = {}
    credit_memos_by_period: dict[str, int] = {}
    recognized_by_period: dict[str, int] = {}
    breakage_by_period: dict[str, int] = {}

    period_standard_rec_c = 0
    period_gift_redemption_rec_c = 0
    period_breakage_rec_c = 0

    total_obligation_count = 0
    all_ssp_ok = True
    all_rec_ok = True

    for contract in parsed_contracts:
        c_id = str(contract["contract_id"])
        billing_p = str(contract["billing_period"])
        gross_c = int(contract["gross_contract_value_cents"])
        cm_list: list[dict[str, Any]] = contract["credit_memos"]
        total_cm_c = int(contract["credit_memos_cents"])
        net_tx_c = int(contract["net_transaction_price_cents"])
        total_ssp_c = int(contract["total_ssp_cents"])
        obs: list[dict[str, Any]] = contract["obligations"]

        all_event_periods.append(billing_p)
        billings_by_period[billing_p] = billings_by_period.get(billing_p, 0) + gross_c
        for cm in cm_list:
            cm_p = str(cm["period"])
            all_event_periods.append(cm_p)
            credit_memos_by_period[cm_p] = credit_memos_by_period.get(cm_p, 0) + int(cm["amount_cents"])

        # Step 4: Exact Hamilton Largest-Remainder SSP allocation
        ssp_weights = [int(ob["ssp_cents"]) for ob in obs]
        allocated_cents_list = (
            _apportion_hamilton(net_tx_c, ssp_weights) if net_tx_c > 0 else [0] * len(obs)
        )
        ssp_bps_list = (
            _apportion_hamilton(_TEN_THOUSAND, ssp_weights) if total_ssp_c > 0 else [0] * len(obs)
        )
        contract_ssp_ok = sum(allocated_cents_list) == net_tx_c
        if not contract_ssp_ok:
            all_ssp_ok = False

        # Contract billing & credit memo slices relative to report_period
        billed_le_c = gross_c if _months_after(billing_p, resolved_report_period) <= 0 else 0
        cm_le_c = sum(
            int(cm["amount_cents"])
            for cm in cm_list
            if _months_after(str(cm["period"]), resolved_report_period) <= 0
        )
        cm_gt_st_c = sum(
            int(cm["amount_cents"])
            for cm in cm_list
            if 1 <= _months_after(str(cm["period"]), resolved_report_period) <= _SHORT_TERM_MONTHS_LIMIT
        )
        cm_gt_lt_c = sum(
            int(cm["amount_cents"])
            for cm in cm_list
            if _months_after(str(cm["period"]), resolved_report_period) > _SHORT_TERM_MONTHS_LIMIT
        )

        # Step 5: Build exact recognition schedules for each obligation
        obligations_out: list[dict[str, Any]] = []
        contract_rec_ok = True
        contract_period_rec_c = 0
        contract_cum_rec_c = 0
        contract_ob_st_c = 0
        contract_ob_lt_c = 0

        for ob, alloc_c, ssp_bps in zip(obs, allocated_cents_list, ssp_bps_list, strict=True):
            total_obligation_count += 1
            schedule, remaining_unsched_c, cap_hit = _build_obligation_schedule(ob, alloc_c)
            method = str(ob["recognition_method"])

            total_sched_c = sum(int(item["recognized_cents"]) for item in schedule)
            total_red_c = sum(int(item["redemption_cents"]) for item in schedule)
            total_brk_c = sum(int(item["breakage_cents"]) for item in schedule)

            # Conservation verification per obligation
            finite_active = (
                method == "RATABLE_MONTHLY"
                or (method == "POINT_IN_TIME" and bool(ob["delivered"]))
                or (method == "MILESTONE" and bool(ob["milestone_completed"]))
            )
            ob_conservation_ok = (total_sched_c + remaining_unsched_c == alloc_c) and (
                (total_sched_c == alloc_c and remaining_unsched_c == 0) if finite_active else True
            )
            if not ob_conservation_ok:
                contract_rec_ok = False
                all_rec_ok = False

            ob_period_rec_c = 0
            ob_period_brk_c = 0
            ob_cum_rec_c = 0
            ob_cum_red_c = 0
            ob_cum_brk_c = 0
            ob_rec_st_c = 0
            ob_rec_lt_c = 0

            for item in schedule:
                p = str(item["period"])
                rec_c = int(item["recognized_cents"])
                red_c = int(item["redemption_cents"])
                brk_c = int(item["breakage_cents"])
                all_event_periods.append(p)
                recognized_by_period[p] = recognized_by_period.get(p, 0) + rec_c
                if brk_c > 0:
                    breakage_by_period[p] = breakage_by_period.get(p, 0) + brk_c

                delta_m = _months_after(p, resolved_report_period)
                if delta_m == 0:
                    ob_period_rec_c += rec_c
                    ob_period_brk_c += brk_c
                    if method == "GIFT_CARD_BREAKAGE":
                        period_gift_redemption_rec_c += red_c
                        period_breakage_rec_c += brk_c
                    else:
                        period_standard_rec_c += rec_c
                if delta_m <= 0:
                    ob_cum_rec_c += rec_c
                    ob_cum_red_c += red_c
                    ob_cum_brk_c += brk_c
                elif delta_m <= _SHORT_TERM_MONTHS_LIMIT:
                    ob_rec_st_c += rec_c
                else:
                    ob_rec_lt_c += rec_c

            ob_report_remaining_c = alloc_c - ob_cum_rec_c
            if billed_le_c > 0:
                ob_st_c = ob_rec_st_c + remaining_unsched_c
                ob_lt_c = ob_rec_lt_c
            else:
                ob_st_c = 0
                ob_lt_c = 0

            contract_period_rec_c += ob_period_rec_c
            contract_cum_rec_c += ob_cum_rec_c
            contract_ob_st_c += ob_st_c
            contract_ob_lt_c += ob_lt_c

            end_p = schedule[-1]["period"] if schedule else ob["start_period"]
            brk_pct_float = (
                _dec_to_float_2dp(ob["breakage_rate_pct_dec"])
                if isinstance(ob["breakage_rate_pct_dec"], Decimal)
                else None
            )

            obligations_out.append(
                {
                    "obligation_id": ob["obligation_id"],
                    "name": ob["name"],
                    "recognition_method": method,
                    "ssp_cents": int(ob["ssp_cents"]),
                    "ssp_usd": _cents_to_usd(int(ob["ssp_cents"])),
                    "ssp_share_bps": ssp_bps,
                    "ssp_share_pct": _bps_to_pct(ssp_bps),
                    "allocated_price_cents": alloc_c,
                    "allocated_price_usd": _cents_to_usd(alloc_c),
                    "discount_allocated_cents": int(ob["ssp_cents"]) - alloc_c,
                    "discount_allocated_usd": _cents_to_usd(int(ob["ssp_cents"]) - alloc_c),
                    "start_period": ob["start_period"],
                    "end_period": end_p,
                    "term_months": ob["term_months"],
                    "delivered": ob["delivered"],
                    "milestone_completed": ob["milestone_completed"],
                    "breakage_rate_pct": brk_pct_float,
                    "breakage_cap_triggered": cap_hit,
                    "period_recognized_cents": ob_period_rec_c,
                    "period_recognized_usd": _cents_to_usd(ob_period_rec_c),
                    "period_breakage_recognized_cents": ob_period_brk_c,
                    "period_breakage_recognized_usd": _cents_to_usd(ob_period_brk_c),
                    "cumulative_recognized_cents": ob_cum_rec_c,
                    "cumulative_recognized_usd": _cents_to_usd(ob_cum_rec_c),
                    "cumulative_redemptions_recognized_cents": ob_cum_red_c,
                    "cumulative_redemptions_recognized_usd": _cents_to_usd(ob_cum_red_c),
                    "cumulative_breakage_recognized_cents": ob_cum_brk_c,
                    "cumulative_breakage_recognized_usd": _cents_to_usd(ob_cum_brk_c),
                    "total_scheduled_recognized_cents": total_sched_c,
                    "total_scheduled_recognized_usd": _cents_to_usd(total_sched_c),
                    "total_redemptions_recognized_cents": total_red_c,
                    "total_redemptions_recognized_usd": _cents_to_usd(total_red_c),
                    "total_breakage_recognized_cents": total_brk_c,
                    "total_breakage_recognized_usd": _cents_to_usd(total_brk_c),
                    "remaining_deferred_cents": remaining_unsched_c,
                    "remaining_deferred_usd": _cents_to_usd(remaining_unsched_c),
                    "report_period_remaining_cents": ob_report_remaining_c,
                    "report_period_remaining_usd": _cents_to_usd(ob_report_remaining_c),
                    "short_term_deferred_cents": ob_st_c,
                    "short_term_deferred_usd": _cents_to_usd(ob_st_c),
                    "long_term_deferred_cents": ob_lt_c,
                    "long_term_deferred_usd": _cents_to_usd(ob_lt_c),
                    "conservation_verified": ob_conservation_ok,
                    "schedule": schedule,
                }
            )

        # Contract balance sheet deferred revenue & ST/LT split as of report_period
        contract_ending_def_c = billed_le_c - cm_le_c - contract_cum_rec_c
        if billed_le_c > 0:
            contract_st_def_c = contract_ob_st_c + cm_gt_st_c
            contract_lt_def_c = contract_ob_lt_c + cm_gt_lt_c
        elif contract_ending_def_c == 0:
            contract_st_def_c = 0
            contract_lt_def_c = 0
        else:
            # Unbilled contract asset / credit balance prior to future billing
            contract_st_def_c = contract_ending_def_c
            contract_lt_def_c = 0

        contract_remaining_backlog_c = net_tx_c - contract_cum_rec_c
        bundle_discount_c = total_ssp_c - net_tx_c
        bundle_discount_pct = (
            _dec_to_float_2dp((Decimal(bundle_discount_c) * _HUNDRED) / Decimal(total_ssp_c))
            if total_ssp_c > 0
            else 0.0
        )

        contracts_out.append(
            {
                "contract_id": c_id,
                "customer_name": contract["customer_name"],
                "description": contract["description"],
                "billing_period": billing_p,
                "gross_contract_value_cents": gross_c,
                "gross_contract_value_usd": _cents_to_usd(gross_c),
                "credit_memos_cents": total_cm_c,
                "credit_memos_usd": _cents_to_usd(total_cm_c),
                "credit_memos": cm_list,
                "net_transaction_price_cents": net_tx_c,
                "net_transaction_price_usd": _cents_to_usd(net_tx_c),
                "total_ssp_cents": total_ssp_c,
                "total_ssp_usd": _cents_to_usd(total_ssp_c),
                "bundle_discount_cents": bundle_discount_c,
                "bundle_discount_usd": _cents_to_usd(bundle_discount_c),
                "bundle_discount_pct": bundle_discount_pct,
                "ssp_conservation_verified": contract_ssp_ok,
                "recognition_conservation_verified": contract_rec_ok,
                "period_recognized_cents": contract_period_rec_c,
                "period_recognized_usd": _cents_to_usd(contract_period_rec_c),
                "cumulative_recognized_cents": contract_cum_rec_c,
                "cumulative_recognized_usd": _cents_to_usd(contract_cum_rec_c),
                "ending_deferred_cents": contract_ending_def_c,
                "ending_deferred_usd": _cents_to_usd(contract_ending_def_c),
                "short_term_deferred_cents": contract_st_def_c,
                "short_term_deferred_usd": _cents_to_usd(contract_st_def_c),
                "long_term_deferred_cents": contract_lt_def_c,
                "long_term_deferred_usd": _cents_to_usd(contract_lt_def_c),
                "remaining_backlog_cents": contract_remaining_backlog_c,
                "remaining_backlog_usd": _cents_to_usd(contract_remaining_backlog_c),
                "obligations": obligations_out,
            }
        )

    # 3. Build Full-Horizon Monthly Deferred Revenue Rollforward Waterfall
    horizon_start = min(all_event_periods)
    horizon_end = max(all_event_periods)
    horizon_periods = _period_range(horizon_start, horizon_end)

    monthly_rollforward: list[dict[str, Any]] = []
    running_deferred_c = 0
    report_row: dict[str, Any] | None = None
    has_negative_deferred = False

    for p in horizon_periods:
        beg_c = running_deferred_c
        bill_c = billings_by_period.get(p, 0)
        cm_c = credit_memos_by_period.get(p, 0)
        rec_c = recognized_by_period.get(p, 0)
        brk_c = breakage_by_period.get(p, 0)
        end_c = beg_c + bill_c - cm_c - rec_c
        if end_c < 0:
            has_negative_deferred = True
        row_ok = beg_c + bill_c - cm_c - rec_c == end_c
        row: dict[str, Any] = {
            "period": p,
            "is_report_period": p == resolved_report_period,
            "beginning_deferred_cents": beg_c,
            "beginning_deferred_usd": _cents_to_usd(beg_c),
            "billings_cents": bill_c,
            "billings_usd": _cents_to_usd(bill_c),
            "credit_memos_cents": cm_c,
            "credit_memos_usd": _cents_to_usd(cm_c),
            "net_billings_cents": bill_c - cm_c,
            "net_billings_usd": _cents_to_usd(bill_c - cm_c),
            "recognized_cents": rec_c,
            "recognized_usd": _cents_to_usd(rec_c),
            "breakage_recognized_cents": brk_c,
            "breakage_recognized_usd": _cents_to_usd(brk_c),
            "ending_deferred_cents": end_c,
            "ending_deferred_usd": _cents_to_usd(end_c),
            "rollforward_verified": row_ok,
        }
        monthly_rollforward.append(row)
        if p == resolved_report_period:
            report_row = row
        running_deferred_c = end_c

    assert report_row is not None

    # 4. Aggregate Period Summary & Short-Term vs Long-Term Deferred Liability Split
    short_term_deferred_c = sum(int(c["short_term_deferred_cents"]) for c in contracts_out)
    long_term_deferred_c = sum(int(c["long_term_deferred_cents"]) for c in contracts_out)
    ending_deferred_c = int(report_row["ending_deferred_cents"])
    beginning_deferred_c = int(report_row["beginning_deferred_cents"])
    period_billings_c = int(report_row["billings_cents"])
    period_credit_memos_c = int(report_row["credit_memos_cents"])
    period_net_billings_c = period_billings_c - period_credit_memos_c
    period_recognized_c = int(report_row["recognized_cents"])

    total_gross_contract_c = sum(int(c["gross_contract_value_cents"]) for c in contracts_out)
    total_credit_memos_c = sum(int(c["credit_memos_cents"]) for c in contracts_out)
    total_net_contract_c = sum(int(c["net_transaction_price_cents"]) for c in contracts_out)
    total_ssp_c = sum(int(c["total_ssp_cents"]) for c in contracts_out)
    total_bundle_discount_c = total_ssp_c - total_net_contract_c
    cumulative_recognized_c = sum(int(c["cumulative_recognized_cents"]) for c in contracts_out)
    cumulative_breakage_c = sum(
        int(ob["cumulative_breakage_recognized_cents"])
        for c in contracts_out
        for ob in c["obligations"]
    )
    remaining_backlog_c = total_net_contract_c - cumulative_recognized_c

    book_to_bill_ratio: float | None = (
        _fraction_to_float_2dp(Fraction(period_net_billings_c, period_recognized_c))
        if period_recognized_c > 0
        else None
    )
    if ending_deferred_c > 0:
        st_pct: float | None = _fraction_to_float_2dp(
            Fraction(short_term_deferred_c * 100, ending_deferred_c)
        )
        lt_pct: float | None = _fraction_to_float_2dp(
            Fraction(long_term_deferred_c * 100, ending_deferred_c)
        )
    elif ending_deferred_c == 0:
        st_pct = 0.0
        lt_pct = 0.0
    else:
        st_pct = None
        lt_pct = None

    period_summary: dict[str, Any] = {
        "report_period": resolved_report_period,
        "horizon_start": horizon_start,
        "horizon_end": horizon_end,
        "horizon_months": len(horizon_periods),
        "contract_count": len(contracts_out),
        "obligation_count": total_obligation_count,
        "beginning_deferred_cents": beginning_deferred_c,
        "beginning_deferred_usd": _cents_to_usd(beginning_deferred_c),
        "period_billings_cents": period_billings_c,
        "period_billings_usd": _cents_to_usd(period_billings_c),
        "period_credit_memos_cents": period_credit_memos_c,
        "period_credit_memos_usd": _cents_to_usd(period_credit_memos_c),
        "period_net_billings_cents": period_net_billings_c,
        "period_net_billings_usd": _cents_to_usd(period_net_billings_c),
        "period_recognized_cents": period_recognized_c,
        "period_recognized_usd": _cents_to_usd(period_recognized_c),
        "period_breakage_recognized_cents": period_breakage_rec_c,
        "period_breakage_recognized_usd": _cents_to_usd(period_breakage_rec_c),
        "ending_deferred_cents": ending_deferred_c,
        "ending_deferred_usd": _cents_to_usd(ending_deferred_c),
        "short_term_deferred_cents": short_term_deferred_c,
        "short_term_deferred_usd": _cents_to_usd(short_term_deferred_c),
        "long_term_deferred_cents": long_term_deferred_c,
        "long_term_deferred_usd": _cents_to_usd(long_term_deferred_c),
        "short_term_deferred_pct": st_pct,
        "long_term_deferred_pct": lt_pct,
        "total_gross_contract_value_cents": total_gross_contract_c,
        "total_gross_contract_value_usd": _cents_to_usd(total_gross_contract_c),
        "total_credit_memos_cents": total_credit_memos_c,
        "total_credit_memos_usd": _cents_to_usd(total_credit_memos_c),
        "total_contract_value_cents": total_net_contract_c,
        "total_contract_value_usd": _cents_to_usd(total_net_contract_c),
        "total_ssp_cents": total_ssp_c,
        "total_ssp_usd": _cents_to_usd(total_ssp_c),
        "total_bundle_discount_cents": total_bundle_discount_c,
        "total_bundle_discount_usd": _cents_to_usd(total_bundle_discount_c),
        "cumulative_recognized_cents": cumulative_recognized_c,
        "cumulative_recognized_usd": _cents_to_usd(cumulative_recognized_c),
        "cumulative_breakage_recognized_cents": cumulative_breakage_c,
        "cumulative_breakage_recognized_usd": _cents_to_usd(cumulative_breakage_c),
        "remaining_backlog_cents": remaining_backlog_c,
        "remaining_backlog_usd": _cents_to_usd(remaining_backlog_c),
        "book_to_bill_ratio": book_to_bill_ratio,
    }

    # 5. Balanced CPA ASC 606 Period Journal Entries
    journal_entries = _build_period_journal_entries(
        report_period=resolved_report_period,
        period_billings_cents=period_billings_c,
        period_credit_memos_cents=period_credit_memos_c,
        period_standard_recognized_cents=period_standard_rec_c,
        period_gift_redemption_recognized_cents=period_gift_redemption_rec_c,
        period_breakage_recognized_cents=period_breakage_rec_c,
    )
    total_debits_c = sum(int(e["debits_cents"]) for e in journal_entries)
    total_credits_c = sum(int(e["credits_cents"]) for e in journal_entries)

    # 6. Verify ALL 5 Exact Mathematical Invariants (0c drift)
    ssp_conservation_verified = all_ssp_ok and all(
        sum(int(ob["allocated_price_cents"]) for ob in c["obligations"])
        == int(c["net_transaction_price_cents"])
        for c in contracts_out
    )
    recognition_conservation_verified = all_rec_ok and all(
        sum(int(s["recognized_cents"]) for s in ob["schedule"]) + int(ob["remaining_deferred_cents"])
        == int(ob["allocated_price_cents"])
        for c in contracts_out
        for ob in c["obligations"]
    )
    rollforward_identity_ok = all(
        int(row["beginning_deferred_cents"])
        + int(row["billings_cents"])
        - int(row["credit_memos_cents"])
        - int(row["recognized_cents"])
        == int(row["ending_deferred_cents"])
        for row in monthly_rollforward
    )
    rollforward_continuity_ok = all(
        int(monthly_rollforward[i]["beginning_deferred_cents"])
        == int(monthly_rollforward[i - 1]["ending_deferred_cents"])
        for i in range(1, len(monthly_rollforward))
    )
    rollforward_conservation_verified = (
        len(monthly_rollforward) >= 1
        and int(monthly_rollforward[0]["beginning_deferred_cents"]) == 0
        and rollforward_identity_ok
        and rollforward_continuity_ok
    )
    liability_split_verified = (short_term_deferred_c + long_term_deferred_c) == ending_deferred_c
    journal_balanced = (
        all(
            bool(e["balanced"]) and int(e["debits_cents"]) == int(e["credits_cents"])
            for e in journal_entries
        )
        and total_debits_c == total_credits_c
    )

    if not ssp_conservation_verified:
        raise AssertionError("ASC 606 Step 4 SSP conservation invariant violated")
    if not recognition_conservation_verified:
        raise AssertionError("ASC 606 Step 5 recognition conservation invariant violated")
    if not rollforward_conservation_verified:
        raise AssertionError("Deferred revenue rollforward conservation invariant violated")
    if not liability_split_verified:
        raise AssertionError("Short-Term + Long-Term deferred liability split invariant violated")
    if not journal_balanced:
        raise AssertionError("ASC 606 period journal double-entry invariant violated")

    # 7. Alerts & Executive Status
    alerts = _build_alerts(
        report_period=resolved_report_period,
        contracts_out=contracts_out,
        ending_deferred_cents=ending_deferred_c,
        long_term_deferred_cents=long_term_deferred_c,
        remaining_backlog_cents=remaining_backlog_c,
    )
    all_invariants_ok = (
        ssp_conservation_verified
        and recognition_conservation_verified
        and rollforward_conservation_verified
        and liability_split_verified
        and journal_balanced
    )
    status = _classify_status(
        all_invariants_ok=all_invariants_ok,
        alerts=alerts,
        has_negative_deferred=has_negative_deferred,
    )

    # 8. Deterministic RFC-6962 SHA-256 Merkle Root (excludes volatile generated_at & rendered_markdown)
    merkle_claims: list[dict[str, Any]] = [
        {
            "claim_type": "revrec_header",
            "schema_version": SCHEMA_VERSION,
            "shop_name": resolved_shop,
            "report_period": resolved_report_period,
            "status": status,
            "period_summary": period_summary,
            "ssp_conservation_verified": ssp_conservation_verified,
            "recognition_conservation_verified": recognition_conservation_verified,
            "rollforward_conservation_verified": rollforward_conservation_verified,
            "liability_split_verified": liability_split_verified,
            "journal_balanced": journal_balanced,
            "total_debits_cents": total_debits_c,
            "total_credits_cents": total_credits_c,
        }
    ]
    for c in sorted(contracts_out, key=lambda item: str(item["contract_id"])):
        merkle_claims.append({"claim_type": "contract", "data": c})
    for row in monthly_rollforward:
        merkle_claims.append({"claim_type": "rollforward_period", "data": row})
    for je in journal_entries:
        merkle_claims.append({"claim_type": "journal_entry", "data": je})
    merkle_claims.append(
        {
            "claim_type": "alerts",
            "data": sorted(
                alerts,
                key=lambda a: (str(a["code"]), str(a["contract_id"] or ""), str(a["severity"])),
            ),
        }
    )

    leaf_hashes = [_hash_leaf(_canonical_json(claim)) for claim in merkle_claims]
    revrec_merkle_root = _merkle_root(leaf_hashes)

    # 9. Executive Summary Strings
    btb_str = _fmt_ratio(book_to_bill_ratio)
    summary = (
        f"{resolved_shop} ASC 606 RevRec ({resolved_report_period}) [{status}]: "
        f"{len(contracts_out)} contract(s) ({_fmt_usd(total_net_contract_c)} net TCV) | "
        f"Period Billings {_fmt_usd(period_billings_c)} (-{_fmt_usd(period_credit_memos_c)} CM) | "
        f"Recognized {_fmt_usd(period_recognized_c)} | "
        f"Ending Deferred {_fmt_usd(ending_deferred_c)} "
        f"(ST {_fmt_usd(short_term_deferred_c)} / LT {_fmt_usd(long_term_deferred_c)}) | "
        f"Book-to-Bill {btb_str}"
    )
    summary_text = (
        f"{summary}. Cumulative recognized through {resolved_report_period}: "
        f"{_fmt_usd(cumulative_recognized_c)} (incl. {_fmt_usd(cumulative_breakage_c)} gift card breakage); "
        f"remaining backlog (RPO): {_fmt_usd(remaining_backlog_c)}; "
        f"CPA journal balanced at DR {_fmt_usd(total_debits_c)} == CR {_fmt_usd(total_credits_c)}; "
        f"{len(alerts)} CPA alert(s) raised."
    )

    generated_at = datetime.now(timezone.utc).isoformat()

    result: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "shop_name": resolved_shop,
        "report_period": resolved_report_period,
        "horizon_start": horizon_start,
        "horizon_end": horizon_end,
        "horizon_months": len(horizon_periods),
        "generated_at": generated_at,
        "status": status,
        "summary": summary,
        "summary_text": summary_text,
        "period_summary": period_summary,
        "contracts": contracts_out,
        "monthly_rollforward": monthly_rollforward,
        "journal_entries": journal_entries,
        "total_debits_cents": total_debits_c,
        "total_credits_cents": total_credits_c,
        "total_debits_usd": _cents_to_usd(total_debits_c),
        "total_credits_usd": _cents_to_usd(total_credits_c),
        "alerts": alerts,
        "ssp_conservation_verified": ssp_conservation_verified,
        "recognition_conservation_verified": recognition_conservation_verified,
        "rollforward_conservation_verified": rollforward_conservation_verified,
        "liability_split_verified": liability_split_verified,
        "journal_balanced": journal_balanced,
        "merkle_leaf_count": len(leaf_hashes),
        "revrec_merkle_root": revrec_merkle_root,
        "deterministic": True,
        "offline": True,
        "free": True,
    }
    result["rendered_markdown"] = format_rev_rec_markdown(result)
    return result


# ---------------------------------------------------------------------------
# Pipe-Safe GitHub-Flavored Markdown Executive & CPA Audit Renderer
# ---------------------------------------------------------------------------


def _cents_field(mapping: dict[str, Any], cents_key: str, usd_key: str) -> int:
    """Lenient cent extractor used exclusively by display renderers."""
    raw_cents = mapping.get(cents_key)
    if isinstance(raw_cents, int) and not isinstance(raw_cents, bool):
        return raw_cents
    raw_usd = mapping.get(usd_key, 0.0)
    try:
        return _to_cents(_parse_strict_decimal(raw_usd, usd_key))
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


def format_rev_rec_markdown(result: dict[str, Any]) -> str:
    """Render a CPA/CFO-ready, pipe-safe GitHub-flavored Markdown ASC 606 waterfall package."""
    rep = _as_dict(result)
    shop = _md_escape(rep.get("shop_name") or _DEFAULT_SHOP)
    report_period = _md_escape(rep.get("report_period") or _DEFAULT_REPORT_PERIOD)
    schema = _md_escape(rep.get("schema_version") or SCHEMA_VERSION)
    status = _md_escape(rep.get("status") or "AUDIT_READY")
    summary = _clean_single_line(rep.get("summary") or rep.get("summary_text") or "")
    merkle = _md_escape(rep.get("revrec_merkle_root") or "")

    ps = _as_dict(rep.get("period_summary"))
    contracts = [c for c in (rep.get("contracts") or []) if isinstance(c, dict)]
    rollforward = [r for r in (rep.get("monthly_rollforward") or []) if isinstance(r, dict)]
    journal = [j for j in (rep.get("journal_entries") or []) if isinstance(j, dict)]
    alerts = [a for a in (rep.get("alerts") or []) if isinstance(a, dict)]

    beg_c = _cents_field(ps, "beginning_deferred_cents", "beginning_deferred_usd")
    bill_c = _cents_field(ps, "period_billings_cents", "period_billings_usd")
    cm_c = _cents_field(ps, "period_credit_memos_cents", "period_credit_memos_usd")
    rec_c = _cents_field(ps, "period_recognized_cents", "period_recognized_usd")
    brk_c = _cents_field(ps, "period_breakage_recognized_cents", "period_breakage_recognized_usd")
    end_c = _cents_field(ps, "ending_deferred_cents", "ending_deferred_usd")
    st_c = _cents_field(ps, "short_term_deferred_cents", "short_term_deferred_usd")
    lt_c = _cents_field(ps, "long_term_deferred_cents", "long_term_deferred_usd")
    tcv_c = _cents_field(ps, "total_contract_value_cents", "total_contract_value_usd")
    cum_rec_c = _cents_field(ps, "cumulative_recognized_cents", "cumulative_recognized_usd")
    backlog_c = _cents_field(ps, "remaining_backlog_cents", "remaining_backlog_usd")
    btb = _opt_float(ps, "book_to_bill_ratio")
    h_start = _md_escape(ps.get("horizon_start") or rep.get("horizon_start") or report_period)
    h_end = _md_escape(ps.get("horizon_end") or rep.get("horizon_end") or report_period)

    def _badge(flag: bool) -> str:
        return "PASS (`0c`)" if flag else "FAIL"

    lines: list[str] = [
        f"## Omni-One ASC 606 Deferred Revenue Waterfall & Contract Recognition: {shop}",
        "",
        f"> **{summary or f'ASC 606 deferred revenue waterfall ({status})'}**",
        "",
        (
            f"- **Status**: `{status}` | **Report Period**: `{report_period}` | "
            f"**Horizon**: `{h_start}` -> `{h_end}` ({len(rollforward)} mo) | "
            f"**Contracts**: `{len(contracts)}` | **Schema**: `{schema}`"
        ),
        (
            f"- **Period Rollforward (`{report_period}`)**: Beginning **`{_fmt_usd(beg_c)}`** + "
            f"Billings **`{_fmt_usd(bill_c)}`** - Credit Memos **`{_fmt_usd(cm_c)}`** - "
            f"Recognized **`{_fmt_usd(rec_c)}`** (Breakage `{_fmt_usd(brk_c)}`) = "
            f"Ending Deferred **`{_fmt_usd(end_c)}`**"
        ),
        (
            f"- **Balance Sheet Split (`{report_period}`)**: Short-Term (`<=12m`) **`{_fmt_usd(st_c)}`** + "
            f"Long-Term (`>12m`) **`{_fmt_usd(lt_c)}`** == **`{_fmt_usd(end_c)}`** | "
            f"Net TCV **`{_fmt_usd(tcv_c)}`** | Cum. Recognized **`{_fmt_usd(cum_rec_c)}`** | "
            f"RPO Backlog **`{_fmt_usd(backlog_c)}`** | Book-to-Bill **`{_fmt_ratio(btb)}`**"
        ),
        (
            f"- **5-Way Exact-Cent ASC 606 Proofs**: "
            f"SSP Allocation {_badge(bool(rep.get('ssp_conservation_verified')))} | "
            f"Recognition {_badge(bool(rep.get('recognition_conservation_verified')))} | "
            f"Rollforward {_badge(bool(rep.get('rollforward_conservation_verified')))} | "
            f"ST/LT Split {_badge(bool(rep.get('liability_split_verified')))} | "
            f"CPA Journal {_badge(bool(rep.get('journal_balanced')))}"
        ),
        f"- **RFC-6962 RevRec Merkle Root**: `{merkle}`",
    ]

    # 1. ASC 606 Step 4 Contract & SSP Allocation Summary
    lines.extend(["", f"### 1. Contract Portfolio & ASC 606 Step 4 SSP Allocation (`{len(contracts)}` contract(s))", ""])
    if not contracts:
        lines.append("_No active contracts in this reporting period._")
    else:
        lines.extend(
            [
                "| Contract | Customer | Billed | Gross Value | Credit Memos | Net Price | Total SSP | Bundle Disc | Period Rec | Cum Rec | Ending Deferred | ST (`<=12m`) | LT (`>12m`) |",
                "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for c in contracts:
            cid = _md_escape(c.get("contract_id") or "")
            cust = _md_escape(c.get("customer_name") or "")
            bp = _md_escape(c.get("billing_period") or "")
            gv_c = _cents_field(c, "gross_contract_value_cents", "gross_contract_value_usd")
            ccm_c = _cents_field(c, "credit_memos_cents", "credit_memos_usd")
            np_c = _cents_field(c, "net_transaction_price_cents", "net_transaction_price_usd")
            ssp_c = _cents_field(c, "total_ssp_cents", "total_ssp_usd")
            disc_c = _cents_field(c, "bundle_discount_cents", "bundle_discount_usd")
            prec_c = _cents_field(c, "period_recognized_cents", "period_recognized_usd")
            crec_c = _cents_field(c, "cumulative_recognized_cents", "cumulative_recognized_usd")
            edef_c = _cents_field(c, "ending_deferred_cents", "ending_deferred_usd")
            cst_c = _cents_field(c, "short_term_deferred_cents", "short_term_deferred_usd")
            clt_c = _cents_field(c, "long_term_deferred_cents", "long_term_deferred_usd")
            lines.append(
                f"| `{cid}` | {cust} | `{bp}` | {_fmt_usd(gv_c)} | {_fmt_usd(ccm_c)} | "
                f"**{_fmt_usd(np_c)}** | {_fmt_usd(ssp_c)} | {_fmt_usd(disc_c)} | "
                f"{_fmt_usd(prec_c)} | {_fmt_usd(crec_c)} | **{_fmt_usd(edef_c)}** | "
                f"{_fmt_usd(cst_c)} | {_fmt_usd(clt_c)} |"
            )

        # Performance obligation breakdown
        lines.extend(["", "#### Performance Obligations Breakdown", ""])
        lines.extend(
            [
                "| Contract | Obligation | Name | Method | SSP | SSP % | Allocated Price | Period Rec | Cum Rec | Unscheduled Def | Verified |",
                "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        for c in contracts:
            cid = _md_escape(c.get("contract_id") or "")
            obs = [o for o in (c.get("obligations") or []) if isinstance(o, dict)]
            for ob in obs:
                oid = _md_escape(ob.get("obligation_id") or "")
                oname = _md_escape(ob.get("name") or "")
                meth = _md_escape(ob.get("recognition_method") or "")
                ossp_c = _cents_field(ob, "ssp_cents", "ssp_usd")
                ossp_pct = _opt_float(ob, "ssp_share_pct")
                oalloc_c = _cents_field(ob, "allocated_price_cents", "allocated_price_usd")
                oprec_c = _cents_field(ob, "period_recognized_cents", "period_recognized_usd")
                ocrec_c = _cents_field(ob, "cumulative_recognized_cents", "cumulative_recognized_usd")
                orem_c = _cents_field(ob, "remaining_deferred_cents", "remaining_deferred_usd")
                ok_s = "PASS (`0c`)" if bool(ob.get("conservation_verified")) else "FAIL"
                lines.append(
                    f"| `{cid}` | `{oid}` | {oname} | `{meth}` | {_fmt_usd(ossp_c)} | "
                    f"{_fmt_pct(ossp_pct)} | **{_fmt_usd(oalloc_c)}** | {_fmt_usd(oprec_c)} | "
                    f"{_fmt_usd(ocrec_c)} | {_fmt_usd(orem_c)} | {ok_s} |"
                )

    # 2. Monthly Deferred Revenue Rollforward Waterfall
    lines.extend(["", f"### 2. Monthly Deferred Revenue Rollforward Waterfall (`{len(rollforward)}` period(s))", ""])
    if not rollforward:
        lines.append("_No rollforward periods generated._")
    else:
        lines.extend(
            [
                "| Period | Beginning Deferred | Billings | Credit Memos | Recognized Revenue | Breakage | Ending Deferred | Tie-Out |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        for r in rollforward:
            p = _md_escape(r.get("period") or "")
            is_rep = bool(r.get("is_report_period"))
            p_lbl = f"**`{p}`** *(report)*" if is_rep else f"`{p}`"
            r_beg = _cents_field(r, "beginning_deferred_cents", "beginning_deferred_usd")
            r_bill = _cents_field(r, "billings_cents", "billings_usd")
            r_cm = _cents_field(r, "credit_memos_cents", "credit_memos_usd")
            r_rec = _cents_field(r, "recognized_cents", "recognized_usd")
            r_brk = _cents_field(r, "breakage_recognized_cents", "breakage_recognized_usd")
            r_end = _cents_field(r, "ending_deferred_cents", "ending_deferred_usd")
            ok_s = "PASS (`0c`)" if bool(r.get("rollforward_verified")) else "FAIL"
            lines.append(
                f"| {p_lbl} | {_fmt_usd(r_beg)} | {_fmt_usd(r_bill)} | {_fmt_usd(r_cm)} | "
                f"{_fmt_usd(r_rec)} | {_fmt_usd(r_brk)} | **{_fmt_usd(r_end)}** | {ok_s} |"
            )

    # 3. Balanced CPA ASC 606 Period Journal Entries
    lines.extend(["", f"### 3. Balanced CPA ASC 606 Journal Entries (`{report_period}`, `{len(journal)}` entry/entries)", ""])
    if not journal:
        lines.append(f"_No journal activity in `{report_period}` (`$0.00` DR == `$0.00` CR)._")
    else:
        lines.extend(
            [
                "| Entry ID | Type | Account | Debit | Credit | Description |",
                "| --- | --- | --- | ---: | ---: | --- |",
            ]
        )
        sum_dr_c = 0
        sum_cr_c = 0
        for je in journal:
            je_id = _md_escape(je.get("entry_id") or "")
            je_type = _md_escape(je.get("entry_type") or "")
            je_desc = _md_escape(je.get("description") or "")
            je_lines = [ln for ln in (je.get("lines") or []) if isinstance(ln, dict)]
            for leg_idx, leg in enumerate(je_lines):
                acct_lbl = (
                    f"`{_md_escape(leg.get('account_code') or '')}` "
                    f"{_md_escape(leg.get('account_name') or '')}"
                )
                dr_c = _cents_field(leg, "debit_cents", "debit_usd")
                cr_c = _cents_field(leg, "credit_cents", "credit_usd")
                sum_dr_c += dr_c
                sum_cr_c += cr_c
                dr_s = _fmt_usd(dr_c) if dr_c > 0 else ""
                cr_s = _fmt_usd(cr_c) if cr_c > 0 else ""
                lines.append(
                    f"| `{je_id}` | `{je_type}` | {acct_lbl} | {dr_s} | {cr_s} | "
                    f"{je_desc if leg_idx == 0 else ''} |"
                )
        lines.append(
            f"| **TOTAL** | | **Balanced ASC 606 Period Journal (`0c` drift)** | "
            f"**{_fmt_usd(sum_dr_c)}** | **{_fmt_usd(sum_cr_c)}** | |"
        )

    # 4. CPA Audit Alerts & ASC 606 Disclosures
    lines.extend(["", f"### 4. CPA Audit Alerts & ASC 606 Disclosures (`{len(alerts)}`)", ""])
    if not alerts:
        lines.append("_No CPA audit alerts raised._")
    else:
        lines.extend(
            [
                "| Severity | Code | Contract | Amount | Detail |",
                "| --- | --- | --- | ---: | --- |",
            ]
        )
        for alert in alerts:
            sev = _md_escape(alert.get("severity") or "INFO").upper()
            code = _md_escape(alert.get("code") or "")
            cid = _md_escape(alert.get("contract_id") or "PORTFOLIO")
            amt_c = _cents_field(alert, "amount_cents", "amount_usd")
            msg = _md_escape(alert.get("message") or "")
            lines.append(f"| `{sev}` | `{code}` | `{cid}` | {_fmt_usd(amt_c)} | {msg} |")

    # 5. Cryptographic Integrity Anchor
    lines.extend(
        [
            "",
            "### 5. Cryptographic Integrity Anchor (RFC-6962 SHA-256)",
            "",
            f"- **RevRec Merkle Root**: `{merkle}`",
            (
                f"- **Conservation Proofs**: "
                f"SSP {_badge(bool(rep.get('ssp_conservation_verified')))} | "
                f"Recognition {_badge(bool(rep.get('recognition_conservation_verified')))} | "
                f"Rollforward {_badge(bool(rep.get('rollforward_conservation_verified')))} | "
                f"ST/LT Split {_badge(bool(rep.get('liability_split_verified')))} | "
                f"Journal {_badge(bool(rep.get('journal_balanced')))}"
            ),
        ]
    )

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "SCHEMA_VERSION",
    "REVREC_SCHEMA_VERSION",
    "REV_REC_STATUSES",
    "RECOGNITION_METHODS",
    "ALERT_CODES",
    "ALERT_SEVERITIES",
    "REV_REC_CHART_OF_ACCOUNTS",
    "demo_rev_rec_payload",
    "run_rev_rec_waterfall",
    "format_rev_rec_markdown",
]
