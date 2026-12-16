"""
Canonical Exact-Math, Hamilton Apportionment, RFC-8785 JCS & RFC-6962 Merkle Kernel.
=====================================================================================
Pure Python stdlib-only, zero-dependency, offline, $0 exact arithmetic and cryptographic
commitment kernel shared across Omni-One's deterministic financial packs.

Design guarantees:
- Pure Python standard library only (`hashlib`, `json`, `math`, `decimal`, `fractions`, `typing`),
  strictly typed without type-suppression comments, Python 3.10–3.12 compatible, and zero side effects on import.
- Exact integer-cent `Decimal` (`ROUND_HALF_UP`) and exact rational `Fraction` arithmetic
  with zero floating-point rounding drift.
- Bit-for-bit parity with `omni_one.core.proof` for RFC-8785 JCS canonicalization and
  RFC-6962 domain-separated SHA-256 Merkle trees (`0x00` leaf / `0x01` internal node).
"""
from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from fractions import Fraction
from typing import Any

ZERO = Decimal(0)
ONE = Decimal(1)
HUNDRED = Decimal(100)
TWO_PLACES = Decimal("0.01")
FOUR_PLACES = Decimal("0.0001")
_TEN_THOUSAND = Decimal(10_000)

LEAF_PREFIX = b"\x00"
NODE_PREFIX = b"\x01"
EMPTY_MERKLE_ROOT = hashlib.sha256(b"").hexdigest()
_HEX_LOWER_CHARS = frozenset("0123456789abcdef")


# ---------------------------------------------------------------------------
# Sanitization, Validation & Exact Decimal / Integer-Cent Money Helpers
# ---------------------------------------------------------------------------


def as_dict(value: Any) -> dict[str, Any]:
    """Return `value` if it is a `dict`, otherwise an empty `dict`."""
    return value if isinstance(value, dict) else {}


def clean_single_line(text: Any) -> str:
    """Collapse newlines and repeated whitespace into a single clean line."""
    raw = "" if text is None else str(text)
    return " ".join(raw.replace("\r", " ").replace("\n", " ").split())


def md_cell(text: Any) -> str:
    """Sanitize a value for safe single-line GitHub-Flavored Markdown table cells."""
    return clean_single_line(text).replace("|", "\\|")


def is_hex64(value: Any) -> bool:
    """Return True iff `value` is a 64-character lowercase hexadecimal SHA-256 digest."""
    return isinstance(value, str) and len(value) == 64 and all(ch in _HEX_LOWER_CHARS for ch in value)


def to_decimal(value: Any, default: Decimal = ZERO) -> Decimal:
    """Leniently convert a scalar (`int`, finite `float`, `Decimal`, `Fraction`, or `$`-formatted str) to a finite `Decimal`."""
    if value is None or isinstance(value, bool):
        return default
    if isinstance(value, Decimal):
        return value if value.is_finite() else default
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            return default
        return Decimal(str(value))
    if isinstance(value, Fraction):
        if value.denominator == 1:
            return Decimal(value.numerator)
        return Decimal(value.numerator) / Decimal(value.denominator)
    raw = str(value).strip().replace(",", "")
    if raw.startswith("$"):
        raw = raw[1:].strip()
    elif raw.startswith("-$"):
        raw = "-" + raw[2:].strip()
    elif raw.startswith("+$"):
        raw = raw[2:].strip()
    if not raw:
        return default
    try:
        dec = Decimal(raw)
    except (InvalidOperation, ValueError):
        return default
    return dec if dec.is_finite() else default


def round_decimal(value: Any, places: Decimal = TWO_PLACES) -> Decimal:
    """Quantize `value` to `places` using `ROUND_HALF_UP`, normalizing `-0` to positive zero."""
    dec = value if isinstance(value, Decimal) and value.is_finite() else to_decimal(value)
    q = dec.quantize(places, rounding=ROUND_HALF_UP)
    return ZERO.quantize(places) if q == ZERO else q


def round_int_half_up(value: Decimal) -> int:
    """Round a finite `Decimal` to the nearest integer using `ROUND_HALF_UP`."""
    return int(value.quantize(ONE, rounding=ROUND_HALF_UP))


def round_half_up_fraction(frac: Fraction) -> int:
    """Exact integer `ROUND_HALF_UP` (half away from zero) of a rational `Fraction`."""
    if frac < 0:
        return -round_half_up_fraction(-frac)
    quotient, remainder = divmod(frac.numerator, frac.denominator)
    if 2 * remainder >= frac.denominator:
        return quotient + 1
    return quotient


def to_cents(value: Any) -> int:
    """Convert any numeric or currency scalar to exact integer cents (`ROUND_HALF_UP`)."""
    dec = value if isinstance(value, Decimal) and value.is_finite() else to_decimal(value)
    return int(dec.quantize(TWO_PLACES, rounding=ROUND_HALF_UP) * HUNDRED)


def cents_to_usd(cents: int) -> float:
    """Convert integer cents to a `float` USD amount, guaranteeing `+0.0` for zero."""
    if cents == 0:
        return 0.0
    return float(Decimal(cents) / HUNDRED)


def dec_to_float_2dp(value: Decimal) -> float:
    """Quantize a `Decimal` to 2 decimal places (`ROUND_HALF_UP`) and return a clean `float`."""
    q = value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    return 0.0 if q == ZERO else float(q)


def dec_to_float_4dp(value: Decimal) -> float:
    """Quantize a `Decimal` to 4 decimal places (`ROUND_HALF_UP`) and return a clean `float`."""
    q = value.quantize(FOUR_PLACES, rounding=ROUND_HALF_UP)
    return 0.0 if q == ZERO else float(q)


def ratio_bps(
    numerator: int | float | Decimal | Fraction,
    denominator: int | float | Decimal | Fraction,
) -> int:
    """Compute exact ratio in integer basis points (`ROUND_HALF_UP`), returning `0` on zero denominator."""
    num_dec = numerator if isinstance(numerator, Decimal) and numerator.is_finite() else to_decimal(numerator)
    den_dec = denominator if isinstance(denominator, Decimal) and denominator.is_finite() else to_decimal(denominator)
    if den_dec == ZERO:
        return 0
    return int(((num_dec * _TEN_THOUSAND) / den_dec).quantize(ONE, rounding=ROUND_HALF_UP))


def fmt_usd(cents: int, *, signed: bool = False) -> str:
    """Format integer cents as a comma-grouped USD string (optionally explicitly signed)."""
    abs_val = abs(Decimal(cents)) / HUNDRED
    if signed:
        prefix = "+" if cents >= 0 else "-"
        return f"{prefix}${abs_val:,.2f}"
    prefix = "-" if cents < 0 else ""
    return f"{prefix}${abs_val:,.2f}"


def fmt_pct(value: float | None, *, signed: bool = False, decimals: int = 2) -> str:
    """Format a finite percentage float, or `'N/A'` if `None`/non-finite."""
    if value is None or not math.isfinite(value):
        return "N/A"
    if signed:
        return f"{value:+.{decimals}f}%"
    return f"{value:.{decimals}f}%"


def parse_strict_bool(value: Any, name: str) -> bool:
    """Strictly parse a boolean scalar, raising `ValueError` for non-bool inputs."""
    if not isinstance(value, bool):
        raise ValueError(f"{name} must be a boolean, got {value!r}")
    return value


def parse_strict_decimal(value: Any, name: str) -> Decimal:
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


def parse_strict_int(
    value: Any,
    name: str,
    *,
    min_value: int | None = None,
    max_value: int | None = None,
) -> int:
    """Strictly parse a finite whole integer within optional bounds, rejecting bool/NaN/Inf."""
    dec = parse_strict_decimal(value, name)
    if dec != dec.to_integral_value():
        raise ValueError(f"{name} must be an integer, got {value!r}")
    val = int(dec)
    if min_value is not None and val < min_value:
        raise ValueError(f"{name} must be >= {min_value}, got {value!r}")
    if max_value is not None and val > max_value:
        raise ValueError(f"{name} must be <= {max_value}, got {value!r}")
    return val


def parse_money_cents(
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
            dec = parse_strict_decimal(row[uk], f"{context}.{uk}")
            if not allow_negative and dec < ZERO:
                raise ValueError(f"{context}.{uk} must be >= 0, got {row[uk]!r}")
            if not allow_zero and dec == ZERO:
                raise ValueError(f"{context}.{uk} must be non-zero, got {row[uk]!r}")
            cents = to_cents(dec)
            if not allow_negative and cents < 0:
                raise ValueError(f"{context}.{uk} must be >= 0, got {row[uk]!r}")
            if not allow_zero and cents == 0:
                raise ValueError(f"{context}.{uk} must round to non-zero cents, got {row[uk]!r}")
            return cents
    for ck in cents_keys:
        if ck in row and row[ck] is not None:
            min_v = None if allow_negative else (0 if allow_zero else 1)
            cents = parse_strict_int(row[ck], f"{context}.{ck}", min_value=min_v)
            if not allow_zero and cents == 0:
                raise ValueError(f"{context}.{ck} must be non-zero, got {row[ck]!r}")
            return cents
    if required:
        raise ValueError(f"{context} missing required monetary field {usd_keys[0]}")
    return default_cents


def cents_field(mapping: dict[str, Any], cents_key: str, usd_key: str) -> int:
    """Lenient cent extractor used by Markdown/HTML display renderers."""
    raw_c = mapping.get(cents_key)
    if isinstance(raw_c, int) and not isinstance(raw_c, bool):
        return raw_c
    raw_u = mapping.get(usd_key, 0.0)
    try:
        return to_cents(parse_strict_decimal(raw_u, usd_key))
    except ValueError:
        return 0


def opt_float(mapping: dict[str, Any], key: str) -> float | None:
    """Return finite float value from `mapping[key]`, or `None` if absent/invalid."""
    val = mapping.get(key)
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float, Decimal)):
        fval = float(val)
        return fval if math.isfinite(fval) else None
    return None


def safe_int(value: Any, default: int = 0) -> int:
    """Leniently coerce `value` to `int` (rejecting `bool`), falling back to `default`."""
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


def hamilton_apportion(
    total: int,
    weights: Sequence[int | Decimal | Fraction],
    *,
    allow_negative_total: bool = True,
    equal_fallback_on_zero_weights: bool = False,
) -> list[int]:
    """Apportion integer `total` across `weights` via exact `Fraction` Hamilton Largest-Remainder.

    Uses exact rational `fractions.Fraction` quotas so floor and remainder comparisons suffer
    zero floating-point or Decimal truncation drift. Equal remainders break deterministically
    by lowest index. Guarantees exact conservation (`sum(result) == total`).
    """
    if isinstance(total, bool) or not isinstance(total, int):
        raise ValueError(f"total must be an int, got {total!r}")
    if total < 0 and not allow_negative_total:
        raise ValueError(f"total must be a non-negative int, got {total!r}")

    n = len(weights)
    if n == 0:
        if total == 0:
            return []
        raise ValueError("Cannot apportion non-zero total across empty weights")

    frac_weights: list[Fraction] = []
    for idx, w in enumerate(weights):
        if isinstance(w, bool):
            raise ValueError(f"weights[{idx}] must be numeric, got {w!r}")
        if isinstance(w, Decimal):
            if not w.is_finite():
                raise ValueError(f"weights[{idx}] must be finite, got {w!r}")
            fw = Fraction(w)
        elif isinstance(w, (int, Fraction)):
            fw = Fraction(w)
        elif isinstance(w, float):
            if not math.isfinite(w):
                raise ValueError(f"weights[{idx}] must be finite, got {w!r}")
            fw = Fraction(Decimal(str(w)))
        else:
            raise ValueError(f"weights[{idx}] must be numeric, got {w!r}")
        if fw < 0:
            raise ValueError(f"weights[{idx}] must be >= 0, got {w!r}")
        frac_weights.append(fw)

    if total == 0:
        return [0] * n

    total_weight = sum(frac_weights, Fraction(0))
    if total_weight <= 0:
        if equal_fallback_on_zero_weights:
            frac_weights = [Fraction(1)] * n
            total_weight = Fraction(n)
        else:
            raise ValueError("sum(weights) must be > 0 when total != 0")

    if total < 0:
        positive_alloc = hamilton_apportion(
            -total,
            frac_weights,
            allow_negative_total=False,
            equal_fallback_on_zero_weights=equal_fallback_on_zero_weights,
        )
        return [-x for x in positive_alloc]

    floors: list[int] = []
    remainders: list[tuple[Fraction, int]] = []
    total_frac = Fraction(total)

    for idx, fw in enumerate(frac_weights):
        quota = (total_frac * fw) / total_weight
        floor_i = quota.numerator // quota.denominator
        rem_i = quota - floor_i
        floors.append(floor_i)
        remainders.append((rem_i, idx))

    leftover = total - sum(floors)
    remainders.sort(key=lambda pair: (-pair[0], pair[1]))
    for k in range(leftover):
        _, target_idx = remainders[k]
        floors[target_idx] += 1

    if sum(floors) != total:
        raise AssertionError(f"Hamilton apportionment violated: {sum(floors)} != {total}")
    return floors


# ---------------------------------------------------------------------------
# RFC-8785 JCS Canonical JSON & RFC-6962 Domain-Separated SHA-256 Merkle Tree
# ---------------------------------------------------------------------------


def jcs_normalize(obj: Any) -> Any:
    """RFC-8785 (JCS) compatible normalization so Python and JS hash identically."""
    if isinstance(obj, bool) or obj is None:
        return obj
    if isinstance(obj, Decimal):
        if obj == ZERO:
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
        return {str(k): jcs_normalize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [jcs_normalize(v) for v in obj]
    return obj


def _jcs_float_to_str(value: float) -> str:
    """Format finite IEEE-754 double per RFC 8785 §3.2.2.3 / ECMAScript Number::toString."""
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
        parts = [f"{json.dumps(k, ensure_ascii=False)}:{_serialize_jcs(v)}" for k, v in items]
        return "{" + ",".join(parts) + "}"
    if isinstance(obj, (list, tuple)):
        return "[" + ",".join(_serialize_jcs(v) for v in obj) + "]"
    return json.dumps(str(obj), ensure_ascii=False)


def jcs_dumps(obj: Any) -> str:
    """Canonical deterministic JSON string compliant with RFC-8785 (JCS)."""
    return _serialize_jcs(obj)


def hash_leaf(data: bytes | str) -> str:
    """RFC-6962 domain-separated Merkle leaf hash: SHA-256(0x00 || payload)."""
    raw = data.encode("utf-8") if isinstance(data, str) else data
    return hashlib.sha256(LEAF_PREFIX + raw).hexdigest()


def hash_node(left_hex: str, right_hex: str) -> str:
    """RFC-6962 domain-separated Merkle internal node hash: SHA-256(0x01 || left || right)."""
    return hashlib.sha256(
        NODE_PREFIX + bytes.fromhex(left_hex) + bytes.fromhex(right_hex)
    ).hexdigest()


def merkle_root(leaf_hashes: Sequence[str], *, empty_root: str | None = None) -> str:
    """Compute binary RFC-6962 §2.1 Merkle root using largest power-of-two split k < n."""
    n = len(leaf_hashes)
    if n == 0:
        return EMPTY_MERKLE_ROOT if empty_root is None else empty_root
    if n == 1:
        return leaf_hashes[0]
    k = 1 << ((n - 1).bit_length() - 1)
    return hash_node(merkle_root(leaf_hashes[:k], empty_root=empty_root), merkle_root(leaf_hashes[k:], empty_root=empty_root))


def merkle_inclusion_proof(leaf_hashes: Sequence[str], index: int) -> list[dict[str, str]]:
    """Build O(log N) bottom-up RFC-6962 §2.1 Merkle inclusion proof path for leaf at `index`."""
    n = len(leaf_hashes)
    if not leaf_hashes or index < 0 or index >= n:
        raise IndexError(f"leaf index {index} out of range (n={n})")
    if n == 1:
        return []
    k = 1 << ((n - 1).bit_length() - 1)
    if index < k:
        path = merkle_inclusion_proof(leaf_hashes[:k], index)
        path.append({"side": "right", "hash": merkle_root(leaf_hashes[k:])})
        return path
    path = merkle_inclusion_proof(leaf_hashes[k:], index - k)
    path.append({"side": "left", "hash": merkle_root(leaf_hashes[:k])})
    return path


def verify_merkle_inclusion_proof(
    leaf_hash: str,
    proof: Sequence[dict[str, str]],
    root: str,
) -> bool:
    """Verify an RFC-6962 Merkle inclusion proof against `root`."""
    if not is_hex64(leaf_hash) or not is_hex64(root):
        return False
    if isinstance(proof, (str, bytes)):
        return False
    cur = leaf_hash
    try:
        for step in proof:
            if not isinstance(step, dict):
                return False
            side = step.get("side")
            sib = step.get("hash")
            if not is_hex64(sib):
                return False
            sib_hex = str(sib)
            if side == "right":
                cur = hash_node(cur, sib_hex)
            elif side == "left":
                cur = hash_node(sib_hex, cur)
            else:
                return False
    except (TypeError, ValueError):
        return False
    return cur == root


__all__ = [
    "ZERO",
    "ONE",
    "HUNDRED",
    "TWO_PLACES",
    "FOUR_PLACES",
    "LEAF_PREFIX",
    "NODE_PREFIX",
    "EMPTY_MERKLE_ROOT",
    "as_dict",
    "clean_single_line",
    "md_cell",
    "is_hex64",
    "to_decimal",
    "round_decimal",
    "round_int_half_up",
    "round_half_up_fraction",
    "to_cents",
    "cents_to_usd",
    "dec_to_float_2dp",
    "dec_to_float_4dp",
    "ratio_bps",
    "fmt_usd",
    "fmt_pct",
    "parse_strict_bool",
    "parse_strict_decimal",
    "parse_strict_int",
    "parse_money_cents",
    "cents_field",
    "opt_float",
    "safe_int",
    "hamilton_apportion",
    "jcs_normalize",
    "jcs_dumps",
    "hash_leaf",
    "hash_node",
    "merkle_root",
    "merkle_inclusion_proof",
    "verify_merkle_inclusion_proof",
]
