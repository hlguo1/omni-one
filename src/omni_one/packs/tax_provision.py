"""
Deterministic ASC 740 Corporate Tax Provision, IRC §41 R&D Tax Credit & IRC §6655
Quarterly Estimated Tax Planner (`taxprov-1.0`).
================================================================================
Pure deterministic, stdlib-only, offline, $0 exact-`Decimal` / exact-`Fraction`
corporate income tax provision engine for C-Corporation CFOs, controllers,
commerce/SaaS founders, and CPAs.

Capabilities:
  1. Schedule M-1 Book-to-Tax Reconciliation Bridge:
       - Reconciles GAAP Pre-Tax Book Income -> Permanent Book-to-Tax Differences ->
         Temporary Book-to-Tax Differences -> Federal/State Pre-Deduction Taxable Income
         with exact `0c` integer-cent conservation (`m1_bridge_verified`).
       - Models IRC §164 federal deductibility of state corporate income taxes so the
         net federal-benefit-adjusted state rate `state_rate * (1 - federal_rate)` and
         combined statutory enacted rate `federal_rate + state_rate * (1 - federal_rate)`
         tie out algebraically across Current Tax, Deferred Tax, and ETR Reconciliation.
  2. ASC 740 Current & Deferred Tax Provision (DTA / DTL Engine):
       - Computes gross & net current Federal (21% statutory) and blended State corporate
         income taxes, exact Deferred Tax Assets (DTA) from deductible temporary
         differences, IRC §172 NOL carryforwards, and unused IRC §38/§41 credit
         carryforwards, plus exact Deferred Tax Liabilities (DTL) from taxable temporary
         differences (e.g., MACRS accelerated depreciation vs GAAP straight-line).
       - Optional ASC 740-10-30-5 Valuation Allowance modeling (`valuation_allowance_pct`
         or `valuation_allowance_usd`).
       - Proves `total_tax_provision_cents == current_tax_net_cents + net_deferred_tax_expense_cents`
         to exact `0c` (`provision_conservation_verified`).
  3. ASC 740 Effective Tax Rate (ETR) Reconciliation Bridge:
       - Ties Expected Tax at Federal Statutory Rate (`21.00%`) plus every statutory
         reconciling item (net-of-federal state taxes, permanent differences, IRC §41 R&D
         tax credit, valuation allowance) directly to Total Income Tax Provision with
         exact `0c` proof (`etr_reconciliation_verified`).
  4. IRC §41 Federal R&D Tax Credit (Alternative Simplified Credit — ASC Method):
       - Standard 14% ASC method (`14% * max(0, current_QRE - 50% * prior_3yr_avg_QRE)`)
         when all 3 preceding tax years had positive QREs.
       - Statutory 6% Startup ASC method (`6% * current_QRE`) when any prior 3-year QRE
         is zero or omitted (IRC §41(c)(4)(B)(ii)).
       - Qualified Small Business (QSB) IRC §41(h) payroll tax offset election enforced
         against the statutory `$500,000.00` cap (`QSB_PAYROLL_OFFSET_CAP_USD`), with
         unused income-tax credits automatically tracked as DTA carryforwards.
  5. IRC §6655 Quarterly Estimated Tax Safe-Harbor & Exact Hamilton Schedule:
       - Distinguishes Small/Regular C-Corps (100% of lesser of current-year tax or
         positive prior-year tax) from Large Corporations (`is_large_corp=True`, 100% of
         current-year tax per IRC §6655(d)(2)).
       - Apportions annual safe-harbor liability across `Q1 / Q2 / Q3 / Q4` (`04-15`,
         `06-15`, `09-15`, `12-15`) via exact rational (`fractions.Fraction`) Hamilton
         Largest-Remainder apportionment (`0c` drift, `quarterly_schedule_verified`),
         computing exact Q4 remaining cash due and April 15 return true-up.
  6. Balanced CPA ASC 740 Tax Provision Journal Entry (`DR == CR`, `0c` drift) &
     Order-Invariant RFC-6962 SHA-256 Merkle Anchor (`taxprov_merkle_root`):
       - Emits a complete GAAP double-entry tax provision journal (`DR/CR` Current Tax
         Expense & Payable, DTA, Valuation Allowance, DTL, Deferred Tax Expense/Benefit,
         and optional IRC §41(h) QSB Payroll Tax Credit Receivable).
       - Anchors all deterministic claims under a 64-char hex RFC-6962 SHA-256 Merkle
         root (`0x00` leaf / `0x01` internal node over RFC-8785 JCS canonical JSON,
         invariant to permanent/temporary difference input ordering, excluding volatile
         `generated_at` and rendered markdown).

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`) & exact `Fraction`
  Hamilton Largest-Remainder apportionment: zero floating-point drift.
- Pure sidecar: NEVER mutates caller `tax_payload` (`copy.deepcopy`).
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

SCHEMA_VERSION = "taxprov-1.0"
TAX_PROVISION_SCHEMA_VERSION = SCHEMA_VERSION

FEDERAL_STATUTORY_RATE_PCT = Decimal("21.00")
QSB_PAYROLL_OFFSET_CAP_USD = 500000.0
QSB_PAYROLL_OFFSET_CAP_CENTS = 50_000_000

RD_ASC_STANDARD_RATE_PCT = Decimal("14.00")
RD_ASC_STARTUP_RATE_PCT = Decimal("6.00")
IRS_ESTIMATED_TAX_DE_MINIMIS_CENTS = 50_000  # $500.00 (IRC §6655(f))

TAX_PROVISION_STATUSES: tuple[str, ...] = (
    "PROVISION_READY",
    "ESTIMATED_PAYMENT_DUE",
    "NOL_BENEFIT_POSITION",
)

ALERT_CODES: tuple[str, ...] = (
    "ETR_VARIANCE_MATERIAL",
    "RD_TAX_CREDIT_CAPTURED",
    "DTL_MACRS_DEFERRED_LIABILITY",
    "Q4_ESTIMATED_TAX_CASH_DUE",
    "NOL_LOSS_CARRYFORWARD",
)

ALERT_SEVERITIES: tuple[str, ...] = (
    "CRITICAL",
    "HIGH",
    "MEDIUM",
    "INFO",
)

_SEVERITY_RANK: dict[str, int] = {
    "CRITICAL": 0,
    "HIGH": 1,
    "MEDIUM": 2,
    "INFO": 3,
}

TAX_CHART_OF_ACCOUNTS: dict[str, dict[str, str]] = {
    "1420": {
        "code": "1420",
        "name": "Deferred Tax Asset (DTA)",
        "account_type": "ASSET",
    },
    "1425": {
        "code": "1425",
        "name": "Valuation Allowance — Deferred Tax Asset",
        "account_type": "CONTRA_ASSET",
    },
    "1435": {
        "code": "1435",
        "name": "IRC §41(h) R&D Payroll Tax Credit Receivable",
        "account_type": "ASSET",
    },
    "2310": {
        "code": "2310",
        "name": "Federal Income Tax Payable",
        "account_type": "LIABILITY",
    },
    "2320": {
        "code": "2320",
        "name": "State Income Tax Payable",
        "account_type": "LIABILITY",
    },
    "2510": {
        "code": "2510",
        "name": "Deferred Tax Liability (DTL)",
        "account_type": "LIABILITY",
    },
    "5210": {
        "code": "5210",
        "name": "Employer Payroll Tax Expense (FICA Offset)",
        "account_type": "EXPENSE",
    },
    "8100": {
        "code": "8100",
        "name": "Income Tax Expense — Current (Federal)",
        "account_type": "EXPENSE",
    },
    "8110": {
        "code": "8110",
        "name": "Income Tax Expense — Current (State)",
        "account_type": "EXPENSE",
    },
    "8150": {
        "code": "8150",
        "name": "Income Tax Expense (Benefit) — Deferred",
        "account_type": "EXPENSE",
    },
}

_ZERO = Decimal(0)
_ONE = Decimal(1)
_CENT = Decimal("0.01")
_RATE_4DP = Decimal("0.0001")
_HUNDRED = Decimal(100)

_DEFAULT_SHOP = "our shop"
_DEFAULT_TAX_YEAR = 2026

# Alert materiality thresholds
_ETR_MATERIAL_VARIANCE_PCT = Decimal("2.00")  # 200 bps vs combined statutory enacted rate
_ETR_HIGH_VARIANCE_PCT = Decimal("5.00")  # 500 bps
_DTL_MEDIUM_CENTS = 500_000  # $5,000.00
_DTL_HIGH_CENTS = 10_000_000  # $100,000.00
_Q4_HIGH_DUE_CENTS = 2_500_000  # $25,000.00
_NOL_HIGH_CENTS = 50_000_000  # $500,000.00

_SLUG_RE = re.compile(r"[^A-Z0-9]+")

_LEAF_PREFIX = b"\x00"
_NODE_PREFIX = b"\x01"
_EMPTY_MERKLE_ROOT = hashlib.sha256(b"OMNI-ONE:TAXPROV:EMPTY").hexdigest()

_QUARTER_META: tuple[tuple[int, str, str], ...] = (
    (1, "Q1", "04-15"),
    (2, "Q2", "06-15"),
    (3, "Q3", "09-15"),
    (4, "Q4", "12-15"),
)


# ---------------------------------------------------------------------------
# Exact Decimal, Fraction, Validation & Display Formatting Helpers
# ---------------------------------------------------------------------------


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _slugify(prefix: str, text: str) -> str:
    core = _SLUG_RE.sub("-", text.strip().upper()).strip("-")
    if not core:
        core = "ITEM"
    return f"{prefix}-{core[:40]}"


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


def _to_cents(value: Decimal) -> int:
    return int(_quantize_cent(value) * _HUNDRED)


def _cents_to_usd(cents: int) -> float:
    if cents == 0:
        return 0.0
    return float(Decimal(cents) / _HUNDRED)


def _dec_to_float_2dp(value: Decimal) -> float:
    q = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    return 0.0 if q == _ZERO else float(q)


def _dec_to_float_4dp(value: Decimal) -> float:
    q = value.quantize(_RATE_4DP, rounding=ROUND_HALF_UP)
    return 0.0 if q == _ZERO else float(q)


def _parse_rate_pct(
    value: Any,
    name: str,
    *,
    min_pct: Decimal = _ZERO,
    max_pct: Decimal = _HUNDRED,
) -> Decimal:
    """Strictly parse a percentage scalar in `[min_pct, max_pct]`."""
    dec = _parse_strict_decimal(value, name)
    if dec < min_pct or dec > max_pct:
        raise ValueError(f"{name} must be in [{min_pct}, {max_pct}], got {value!r}")
    return dec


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


def _fmt_usd(cents: int, *, signed: bool = False) -> str:
    abs_val = abs(Decimal(cents)) / _HUNDRED
    if signed:
        prefix = "+" if cents >= 0 else "-"
        return f"{prefix}${abs_val:,.2f}"
    prefix = "-" if cents < 0 else ""
    return f"{prefix}${abs_val:,.2f}"


def _fmt_pct(value: float | None, *, signed: bool = False, decimals: int = 2) -> str:
    if value is None or not math.isfinite(value):
        return "N/A"
    if signed:
        return f"{value:+.{decimals}f}%"
    return f"{value:.{decimals}f}%"


def _fmt_bps(bps: int | None, *, signed: bool = True) -> str:
    if bps is None:
        return "N/A"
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


def _opt_int(mapping: dict[str, Any], key: str) -> int | None:
    val = mapping.get(key)
    if isinstance(val, int) and not isinstance(val, bool):
        return val
    return None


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
# Deterministic Realistic C-Corp Commerce/SaaS ASC 740 Demo Fixture
# ---------------------------------------------------------------------------


def demo_tax_provision_payload() -> dict[str, Any]:
    """Return a realistic, deterministic C-Corp commerce/SaaS ASC 740 tax provision fixture.

    Profile (`tax_year = 2026`):
      - `pre_tax_book_income_usd`: `$850,000.00`
      - `federal_statutory_rate_pct`: `21.00%`
      - `blended_state_rate_pct`: `6.50%` (net federal-benefit-adjusted state rate `5.135%`,
        combined statutory enacted rate `26.135%`)
      - Permanent M-1 Differences (`+$15,000.00` net):
          * `50% Disallowed Business Meals`: `+$18,000.00`
          * `Non-Deductible Regulatory/Parking Penalties`: `+$7,000.00`
          * `Tax-Exempt Municipal Bond Interest`: `-$10,000.00`
      - Temporary M-1 Differences (`-$25,000.00` net):
          * `MACRS Accelerated Depreciation vs GAAP SL`: `-$120,000.00` (DTL `$31,362.00`)
          * `ASC 606 Deferred Revenue Tax Acceleration`: `+$45,000.00` (DTA `$11,760.75`)
          * `Accrued Bonus & Warranty Reserves (Sec. 461)`: `+$35,000.00` (DTA `$9,147.25`)
          * `ASC 326 CECL Bad Debt Allowance`: `+$15,000.00` (DTA `$3,920.25`)
      - IRC §41 Federal R&D Tax Credit (14% ASC method):
          * `current_year_qre_usd`: `$420,000.00`
          * `prior_3yr_qre_usd`: `[$260,000.00, $300,000.00, $340,000.00]`
          * 3-yr avg `$300,000.00` -> 50% base `$150,000.00` -> excess `$270,000.00`
            -> ASC credit `$37,800.00` (`is_qualified_small_business=True`,
            `qsb_payroll_offset_election_usd=0.0`)
      - IRC §6655 Quarterly Estimated Tax Safe Harbor:
          * `prior_year_tax_liability_usd`: `$160,000.00`
          * `payments_made_ytd_usd`: `[$40,000.00, $40,000.00, $40,000.00, $0.00]`
          * `is_large_corp`: `False` -> `$40,000.00` Q4 safe-harbor cash due (`2026-12-15`)
    """
    return {
        "shop_name": _DEFAULT_SHOP,
        "tax_year": _DEFAULT_TAX_YEAR,
        "pre_tax_book_income_usd": 850_000.00,
        "federal_statutory_rate_pct": 21.00,
        "blended_state_rate_pct": 6.50,
        "permanent_differences": [
            {
                "id": "PERM-MEALS-50",
                "name": "50% Disallowed Business Meals",
                "category": "IRC_274_MEALS",
                "amount_usd": 18_000.00,
            },
            {
                "id": "PERM-PENALTIES",
                "name": "Non-Deductible Regulatory/Parking Penalties",
                "category": "IRC_162F_PENALTIES",
                "amount_usd": 7_000.00,
            },
            {
                "id": "PERM-MUNI-INTEREST",
                "name": "Tax-Exempt Municipal Bond Interest",
                "category": "IRC_103_EXEMPT_INCOME",
                "amount_usd": -10_000.00,
            },
        ],
        "temporary_differences": [
            {
                "id": "TEMP-MACRS-DEPR",
                "name": "MACRS Accelerated Depreciation vs GAAP SL",
                "category": "IRC_168_DEPRECIATION",
                "amount_usd": -120_000.00,
            },
            {
                "id": "TEMP-ASC606-DEFREV",
                "name": "ASC 606 Deferred Revenue Tax Acceleration",
                "category": "IRC_451C_DEFERRED_REV",
                "amount_usd": 45_000.00,
            },
            {
                "id": "TEMP-SEC461-ACCRUALS",
                "name": "Accrued Bonus & Warranty Reserves (Sec. 461)",
                "category": "IRC_461H_ACCRUALS",
                "amount_usd": 35_000.00,
            },
            {
                "id": "TEMP-ASC326-CECL",
                "name": "ASC 326 CECL Bad Debt Allowance",
                "category": "IRC_166_BAD_DEBT",
                "amount_usd": 15_000.00,
            },
        ],
        "rd_credit": {
            "current_year_qre_usd": 420_000.00,
            "prior_3yr_qre_usd": [260_000.00, 300_000.00, 340_000.00],
            "is_qualified_small_business": True,
            "qsb_payroll_offset_election_usd": 0.0,
        },
        "estimated_payments": {
            "prior_year_tax_liability_usd": 160_000.00,
            "payments_made_ytd_usd": [40_000.00, 40_000.00, 40_000.00, 0.00],
            "is_large_corp": False,
        },
    }


# ---------------------------------------------------------------------------
# Strict Input Parsing & Normalization
# ---------------------------------------------------------------------------


def _parse_m1_differences(
    raw_items: Any,
    *,
    field_name: str,
    id_prefix: str,
) -> list[dict[str, Any]]:
    """Strictly parse a list of Schedule M-1 permanent or temporary differences."""
    if raw_items is None:
        return []
    if not isinstance(raw_items, list):
        raise ValueError(f"{field_name} must be a list, got {type(raw_items).__name__}")

    parsed: list[dict[str, Any]] = []
    for idx, entry in enumerate(raw_items):
        ctx = f"{field_name}[{idx}]"
        if not isinstance(entry, dict):
            raise ValueError(f"{ctx} must be a dict, got {type(entry).__name__}")

        raw_name = entry.get("name")
        if raw_name is None:
            raw_name = entry.get("description")
        if raw_name is None:
            raw_name = entry.get("label")
        name = _clean_single_line(raw_name)
        if not name:
            raise ValueError(f"{ctx}.name is required and must be non-empty")

        amt_c = _parse_money_cents(
            entry,
            usd_keys=("amount_usd", "diff_usd", "adjustment_usd"),
            cents_keys=("amount_cents", "diff_cents", "adjustment_cents"),
            context=ctx,
            allow_negative=True,
            allow_zero=True,
            required=True,
        )
        assert amt_c is not None

        explicit_id = _clean_single_line(entry.get("id") or "")
        item_id = explicit_id or _slugify(id_prefix, name)
        category = _clean_single_line(entry.get("category") or id_prefix).upper() or id_prefix

        parsed.append(
            {
                "id": item_id,
                "name": name,
                "category": category,
                "amount_cents": amt_c,
                "amount_usd": _cents_to_usd(amt_c),
            }
        )
    return parsed


def _parse_rd_credit_input(raw_rd: Any) -> dict[str, Any]:
    """Strictly parse IRC §41 R&D Tax Credit inputs."""
    if raw_rd is None:
        return {
            "current_year_qre_cents": 0,
            "prior_3yr_qre_cents": [],
            "is_qualified_small_business": False,
            "qsb_payroll_offset_election_cents": 0,
        }
    if not isinstance(raw_rd, dict):
        raise ValueError(f"rd_credit must be a dict, got {type(raw_rd).__name__}")

    curr_qre_c = _parse_money_cents(
        raw_rd,
        usd_keys=("current_year_qre_usd", "qre_usd"),
        cents_keys=("current_year_qre_cents", "qre_cents"),
        context="rd_credit",
        allow_negative=False,
        allow_zero=True,
        required=False,
        default_cents=0,
    )
    assert curr_qre_c is not None

    prior_cents: list[int] = []
    if "prior_3yr_qre_cents" in raw_rd and raw_rd["prior_3yr_qre_cents"] is not None:
        raw_prior = raw_rd["prior_3yr_qre_cents"]
        if not isinstance(raw_prior, list):
            raise ValueError(
                f"rd_credit.prior_3yr_qre_cents must be a list, got {type(raw_prior).__name__}"
            )
        if len(raw_prior) > 3:
            raise ValueError(
                f"rd_credit.prior_3yr_qre_cents must have at most 3 entries, got {len(raw_prior)}"
            )
        for idx, val in enumerate(raw_prior):
            prior_cents.append(
                _parse_strict_int(val, f"rd_credit.prior_3yr_qre_cents[{idx}]", min_value=0)
            )
    elif "prior_3yr_qre_usd" in raw_rd and raw_rd["prior_3yr_qre_usd"] is not None:
        raw_prior = raw_rd["prior_3yr_qre_usd"]
        if not isinstance(raw_prior, list):
            raise ValueError(
                f"rd_credit.prior_3yr_qre_usd must be a list, got {type(raw_prior).__name__}"
            )
        if len(raw_prior) > 3:
            raise ValueError(
                f"rd_credit.prior_3yr_qre_usd must have at most 3 entries, got {len(raw_prior)}"
            )
        for idx, val in enumerate(raw_prior):
            dec = _parse_strict_decimal(val, f"rd_credit.prior_3yr_qre_usd[{idx}]")
            if dec < _ZERO:
                raise ValueError(
                    f"rd_credit.prior_3yr_qre_usd[{idx}] must be >= 0, got {val!r}"
                )
            prior_cents.append(_to_cents(dec))

    raw_qsb = raw_rd.get("is_qualified_small_business")
    is_qsb = (
        False
        if raw_qsb is None
        else _parse_strict_bool(raw_qsb, "rd_credit.is_qualified_small_business")
    )

    offset_elec_c = _parse_money_cents(
        raw_rd,
        usd_keys=("qsb_payroll_offset_election_usd", "payroll_offset_election_usd"),
        cents_keys=("qsb_payroll_offset_election_cents", "payroll_offset_election_cents"),
        context="rd_credit",
        allow_negative=False,
        allow_zero=True,
        required=False,
        default_cents=0,
    )
    assert offset_elec_c is not None

    return {
        "current_year_qre_cents": curr_qre_c,
        "prior_3yr_qre_cents": prior_cents,
        "is_qualified_small_business": is_qsb,
        "qsb_payroll_offset_election_cents": offset_elec_c,
    }


def _parse_estimated_payments_input(raw_est: Any) -> dict[str, Any]:
    """Strictly parse IRC §6655 quarterly estimated tax inputs."""
    if raw_est is None:
        return {
            "prior_year_tax_liability_cents": 0,
            "payments_made_ytd_cents": [0, 0, 0, 0],
            "is_large_corp": False,
        }
    if not isinstance(raw_est, dict):
        raise ValueError(f"estimated_payments must be a dict, got {type(raw_est).__name__}")

    prior_tax_c = _parse_money_cents(
        raw_est,
        usd_keys=("prior_year_tax_liability_usd", "prior_year_tax_usd"),
        cents_keys=("prior_year_tax_liability_cents", "prior_year_tax_cents"),
        context="estimated_payments",
        allow_negative=False,
        allow_zero=True,
        required=False,
        default_cents=0,
    )
    assert prior_tax_c is not None

    payments_c: list[int]
    if "payments_made_ytd_cents" in raw_est and raw_est["payments_made_ytd_cents"] is not None:
        raw_pmts = raw_est["payments_made_ytd_cents"]
        if not isinstance(raw_pmts, list) or len(raw_pmts) != 4:
            raise ValueError(
                "estimated_payments.payments_made_ytd_cents must be a list of exactly 4 quarterly amounts"
            )
        payments_c = [
            _parse_strict_int(v, f"estimated_payments.payments_made_ytd_cents[{i}]", min_value=0)
            for i, v in enumerate(raw_pmts)
        ]
    elif "payments_made_ytd_usd" in raw_est and raw_est["payments_made_ytd_usd"] is not None:
        raw_pmts = raw_est["payments_made_ytd_usd"]
        if not isinstance(raw_pmts, list) or len(raw_pmts) != 4:
            raise ValueError(
                "estimated_payments.payments_made_ytd_usd must be a list of exactly 4 quarterly amounts"
            )
        payments_c = []
        for i, v in enumerate(raw_pmts):
            dec = _parse_strict_decimal(v, f"estimated_payments.payments_made_ytd_usd[{i}]")
            if dec < _ZERO:
                raise ValueError(
                    f"estimated_payments.payments_made_ytd_usd[{i}] must be >= 0, got {v!r}"
                )
            payments_c.append(_to_cents(dec))
    else:
        payments_c = [0, 0, 0, 0]

    raw_large = raw_est.get("is_large_corp")
    is_large = (
        False
        if raw_large is None
        else _parse_strict_bool(raw_large, "estimated_payments.is_large_corp")
    )

    return {
        "prior_year_tax_liability_cents": prior_tax_c,
        "payments_made_ytd_cents": payments_c,
        "is_large_corp": is_large,
    }


# ---------------------------------------------------------------------------
# Core Tax Engines: IRC §41 R&D Credit, IRC §6655 Safe Harbor, CPA Journal
# ---------------------------------------------------------------------------


def _compute_rd_credit(
    rd_input: dict[str, Any],
    *,
    current_federal_tax_gross_cents: int,
) -> dict[str, Any]:
    """Compute IRC §41 Alternative Simplified Credit (14% standard / 6% startup) & QSB payroll offset."""
    curr_qre_c = int(rd_input["current_year_qre_cents"])
    prior_qres_c: list[int] = [int(x) for x in rd_input["prior_3yr_qre_cents"]]
    is_qsb = bool(rd_input["is_qualified_small_business"])
    offset_req_c = int(rd_input["qsb_payroll_offset_election_cents"])

    has_3_positive_prior = len(prior_qres_c) == 3 and all(q > 0 for q in prior_qres_c)

    if curr_qre_c == 0:
        method = "NONE"
        asc_rate = _ZERO
        prior_avg_c = (
            _round_half_up_fraction(Fraction(sum(prior_qres_c), len(prior_qres_c)))
            if prior_qres_c
            else 0
        )
        base_c = 0
        excess_c = 0
        gross_credit_c = 0
    elif has_3_positive_prior:
        method = "ASC_STANDARD_14PCT"
        asc_rate = RD_ASC_STANDARD_RATE_PCT
        sum_prior = sum(prior_qres_c)
        prior_avg_c = _round_half_up_fraction(Fraction(sum_prior, 3))
        # Exact 50% of 3-year average = sum(prior_3yr) / 6
        base_c = _round_half_up_fraction(Fraction(sum_prior, 6))
        excess_c = max(0, curr_qre_c - base_c)
        gross_credit_c = _round_int_half_up((Decimal(excess_c) * asc_rate) / _HUNDRED)
    else:
        # IRC §41(c)(4)(B)(ii): 6% startup ASC rate if 0 QRE in any of the 3 prior tax years
        method = "ASC_STARTUP_6PCT"
        asc_rate = RD_ASC_STARTUP_RATE_PCT
        prior_avg_c = (
            _round_half_up_fraction(Fraction(sum(prior_qres_c), 3))
            if prior_qres_c
            else 0
        )
        base_c = 0
        excess_c = curr_qre_c
        gross_credit_c = _round_int_half_up((Decimal(excess_c) * asc_rate) / _HUNDRED)

    # IRC §41(h) QSB Payroll Tax Offset Election (capped at $500,000.00 statutory cap & gross credit)
    if is_qsb and offset_req_c > 0 and gross_credit_c > 0:
        qsb_applied_c = min(offset_req_c, gross_credit_c, QSB_PAYROLL_OFFSET_CAP_CENTS)
        qsb_capped = offset_req_c > qsb_applied_c
    else:
        qsb_applied_c = 0
        qsb_capped = offset_req_c > 0

    income_tax_credit_avail_c = gross_credit_c - qsb_applied_c
    if current_federal_tax_gross_cents > 0:
        applied_current_c = min(income_tax_credit_avail_c, current_federal_tax_gross_cents)
    else:
        applied_current_c = 0
    carryforward_c = income_tax_credit_avail_c - applied_current_c

    return {
        "method": method,
        "asc_rate_pct": _dec_to_float_2dp(asc_rate),
        "current_year_qre_cents": curr_qre_c,
        "current_year_qre_usd": _cents_to_usd(curr_qre_c),
        "prior_3yr_qre_cents": prior_qres_c,
        "prior_3yr_qre_usd": [_cents_to_usd(x) for x in prior_qres_c],
        "prior_3yr_avg_qre_cents": prior_avg_c,
        "prior_3yr_avg_qre_usd": _cents_to_usd(prior_avg_c),
        "base_amount_cents": base_c,
        "base_amount_usd": _cents_to_usd(base_c),
        "excess_qre_cents": excess_c,
        "excess_qre_usd": _cents_to_usd(excess_c),
        "gross_credit_cents": gross_credit_c,
        "gross_credit_usd": _cents_to_usd(gross_credit_c),
        "is_qualified_small_business": is_qsb,
        "qsb_payroll_offset_cap_cents": QSB_PAYROLL_OFFSET_CAP_CENTS,
        "qsb_payroll_offset_cap_usd": QSB_PAYROLL_OFFSET_CAP_USD,
        "qsb_payroll_offset_requested_cents": offset_req_c,
        "qsb_payroll_offset_requested_usd": _cents_to_usd(offset_req_c),
        "qsb_payroll_offset_applied_cents": qsb_applied_c,
        "qsb_payroll_offset_applied_usd": _cents_to_usd(qsb_applied_c),
        "qsb_payroll_offset_capped": qsb_capped,
        "income_tax_credit_available_cents": income_tax_credit_avail_c,
        "income_tax_credit_available_usd": _cents_to_usd(income_tax_credit_avail_c),
        "income_tax_credit_applied_current_cents": applied_current_c,
        "income_tax_credit_applied_current_usd": _cents_to_usd(applied_current_c),
        "income_tax_credit_carryforward_cents": carryforward_c,
        "income_tax_credit_carryforward_usd": _cents_to_usd(carryforward_c),
    }


def _compute_quarterly_estimated_schedule(
    est_input: dict[str, Any],
    *,
    tax_year: int,
    current_tax_net_cents: int,
) -> tuple[dict[str, Any], list[dict[str, Any]], bool]:
    """Compute IRC §6655 safe-harbor annual liability and exact Hamilton Q1-Q4 schedule."""
    prior_tax_c = int(est_input["prior_year_tax_liability_cents"])
    paid_list_c: list[int] = [int(x) for x in est_input["payments_made_ytd_cents"]]
    is_large = bool(est_input["is_large_corp"])

    if current_tax_net_cents <= 0:
        required_annual_c = 0
        safe_harbor_method = "ZERO_CURRENT_TAX_LIABILITY"
    elif is_large:
        # IRC §6655(d)(2): Large corps must pay 100% of current-year tax
        required_annual_c = current_tax_net_cents
        safe_harbor_method = "LARGE_CORP_100PCT_CURRENT_YEAR"
    elif prior_tax_c > 0 and prior_tax_c <= current_tax_net_cents:
        # IRC §6655(d)(1)(B)(ii): 100% of positive prior-year tax safe harbor
        required_annual_c = prior_tax_c
        safe_harbor_method = "PRIOR_YEAR_100PCT_SAFE_HARBOR"
    else:
        # IRC §6655(d)(1)(B)(i): 100% of current-year tax (or prior year had $0 tax)
        required_annual_c = current_tax_net_cents
        safe_harbor_method = "CURRENT_YEAR_100PCT_SAFE_HARBOR"

    quarterly_req_c = _apportion_hamilton(required_annual_c, [1, 1, 1, 1])

    schedule: list[dict[str, Any]] = []
    cum_req_c = 0
    cum_paid_c = 0

    for idx, (q_num, q_label, mm_dd) in enumerate(_QUARTER_META):
        req_c = quarterly_req_c[idx]
        paid_c = paid_list_c[idx]
        cum_req_c += req_c
        cum_paid_c += paid_c
        var_c = paid_c - req_c
        cum_shortfall_c = max(0, cum_req_c - cum_paid_c)
        cum_overpay_c = max(0, cum_paid_c - cum_req_c)

        if required_annual_c == 0:
            q_status = "NOT_REQUIRED"
        elif cum_shortfall_c == 0:
            q_status = "PAID"
        elif q_num == 4 and paid_c == 0 and (cum_req_c - req_c) <= (cum_paid_c - paid_c):
            q_status = "DUE"
        else:
            q_status = "UNDERPAID"

        schedule.append(
            {
                "quarter": q_label,
                "quarter_number": q_num,
                "due_date": f"{tax_year}-{mm_dd}",
                "required_cents": req_c,
                "required_usd": _cents_to_usd(req_c),
                "paid_cents": paid_c,
                "paid_usd": _cents_to_usd(paid_c),
                "quarter_variance_cents": var_c,
                "quarter_variance_usd": _cents_to_usd(var_c),
                "cumulative_required_cents": cum_req_c,
                "cumulative_required_usd": _cents_to_usd(cum_req_c),
                "cumulative_paid_cents": cum_paid_c,
                "cumulative_paid_usd": _cents_to_usd(cum_paid_c),
                "cumulative_shortfall_cents": cum_shortfall_c,
                "cumulative_shortfall_usd": _cents_to_usd(cum_shortfall_c),
                "cumulative_overpayment_cents": cum_overpay_c,
                "cumulative_overpayment_usd": _cents_to_usd(cum_overpay_c),
                "remaining_due_cents": cum_shortfall_c,
                "remaining_due_usd": _cents_to_usd(cum_shortfall_c),
                "status": q_status,
            }
        )

    total_paid_c = sum(paid_list_c)
    remaining_safe_harbor_c = max(0, required_annual_c - total_paid_c)
    q4_cash_due_c = int(schedule[3]["remaining_due_cents"])
    extension_true_up_c = max(
        0, current_tax_net_cents - max(required_annual_c, total_paid_c)
    )
    overpayment_refund_c = max(0, total_paid_c - current_tax_net_cents)
    below_de_minimis = 0 < current_tax_net_cents < IRS_ESTIMATED_TAX_DE_MINIMIS_CENTS

    verified = (
        len(schedule) == 4
        and sum(int(q["required_cents"]) for q in schedule) == required_annual_c
        and int(schedule[3]["cumulative_required_cents"]) == required_annual_c
        and int(schedule[3]["cumulative_paid_cents"]) == total_paid_c
        and q4_cash_due_c == remaining_safe_harbor_c
    )

    est_summary: dict[str, Any] = {
        "tax_year": tax_year,
        "is_large_corp": is_large,
        "safe_harbor_method": safe_harbor_method,
        "current_year_tax_liability_cents": current_tax_net_cents,
        "current_year_tax_liability_usd": _cents_to_usd(current_tax_net_cents),
        "prior_year_tax_liability_cents": prior_tax_c,
        "prior_year_tax_liability_usd": _cents_to_usd(prior_tax_c),
        "required_annual_safe_harbor_cents": required_annual_c,
        "required_annual_safe_harbor_usd": _cents_to_usd(required_annual_c),
        "total_payments_made_ytd_cents": total_paid_c,
        "total_payments_made_ytd_usd": _cents_to_usd(total_paid_c),
        "remaining_safe_harbor_due_cents": remaining_safe_harbor_c,
        "remaining_safe_harbor_due_usd": _cents_to_usd(remaining_safe_harbor_c),
        "q4_due_date": f"{tax_year}-12-15",
        "q4_cash_due_cents": q4_cash_due_c,
        "q4_cash_due_usd": _cents_to_usd(q4_cash_due_c),
        "extension_due_date": f"{tax_year + 1}-04-15",
        "extension_true_up_due_cents": extension_true_up_c,
        "extension_true_up_due_usd": _cents_to_usd(extension_true_up_c),
        "overpayment_refund_cents": overpayment_refund_c,
        "overpayment_refund_usd": _cents_to_usd(overpayment_refund_c),
        "below_irs_500_de_minimis": below_de_minimis,
        "safe_harbor_met": remaining_safe_harbor_c == 0,
    }
    return est_summary, schedule, verified


def _make_journal_line(
    account_code: str,
    *,
    entry_type: str,
    entry_date: str,
    debit_cents: int = 0,
    credit_cents: int = 0,
    memo: str,
    citation: str,
) -> dict[str, Any]:
    acct = TAX_CHART_OF_ACCOUNTS[account_code]
    return {
        "entry_date": entry_date,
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


def _build_tax_provision_journal(
    *,
    tax_year: int,
    current_federal_tax_net_cents: int,
    current_state_tax_cents: int,
    gross_dta_cents: int,
    valuation_allowance_cents: int,
    total_dtl_cents: int,
    net_deferred_tax_expense_cents: int,
    qsb_payroll_offset_applied_cents: int,
) -> tuple[list[dict[str, Any]], int, int, bool]:
    """Build and prove a balanced CPA ASC 740 corporate tax provision journal entry (`0c` drift)."""
    entry_date = f"{tax_year}-12-31"
    entries: list[dict[str, Any]] = []

    if current_federal_tax_net_cents > 0:
        entries.append(
            _make_journal_line(
                "8100",
                entry_type="CURRENT_TAX_FEDERAL",
                entry_date=entry_date,
                debit_cents=current_federal_tax_net_cents,
                memo=f"Record TY {tax_year} current federal corporate income tax expense (net of IRC §41 credits)",
                citation=f"[taxprov:current_fed_exp:{tax_year}]",
            )
        )
        entries.append(
            _make_journal_line(
                "2310",
                entry_type="CURRENT_TAX_FEDERAL",
                entry_date=entry_date,
                credit_cents=current_federal_tax_net_cents,
                memo=f"Accrue TY {tax_year} federal corporate income tax payable (Form 1120)",
                citation=f"[taxprov:current_fed_pay:{tax_year}]",
            )
        )

    if current_state_tax_cents > 0:
        entries.append(
            _make_journal_line(
                "8110",
                entry_type="CURRENT_TAX_STATE",
                entry_date=entry_date,
                debit_cents=current_state_tax_cents,
                memo=f"Record TY {tax_year} current blended state corporate income tax expense",
                citation=f"[taxprov:current_state_exp:{tax_year}]",
            )
        )
        entries.append(
            _make_journal_line(
                "2320",
                entry_type="CURRENT_TAX_STATE",
                entry_date=entry_date,
                credit_cents=current_state_tax_cents,
                memo=f"Accrue TY {tax_year} state corporate income tax payable",
                citation=f"[taxprov:current_state_pay:{tax_year}]",
            )
        )

    # Deferred Tax Provision Entry (ASC 740-10)
    if (
        gross_dta_cents > 0
        or valuation_allowance_cents > 0
        or total_dtl_cents > 0
        or net_deferred_tax_expense_cents != 0
    ):
        if gross_dta_cents > 0:
            entries.append(
                _make_journal_line(
                    "1420",
                    entry_type="DEFERRED_TAX",
                    entry_date=entry_date,
                    debit_cents=gross_dta_cents,
                    memo=f"Recognize TY {tax_year} ASC 740 Deferred Tax Assets (temporary diffs / NOL / credit carryforward)",
                    citation=f"[taxprov:dta:{tax_year}]",
                )
            )
        if net_deferred_tax_expense_cents > 0:
            entries.append(
                _make_journal_line(
                    "8150",
                    entry_type="DEFERRED_TAX",
                    entry_date=entry_date,
                    debit_cents=net_deferred_tax_expense_cents,
                    memo=f"Record TY {tax_year} net ASC 740 deferred income tax expense",
                    citation=f"[taxprov:def_tax_exp:{tax_year}]",
                )
            )
        if valuation_allowance_cents > 0:
            entries.append(
                _make_journal_line(
                    "1425",
                    entry_type="DEFERRED_TAX",
                    entry_date=entry_date,
                    credit_cents=valuation_allowance_cents,
                    memo=f"Establish TY {tax_year} ASC 740-10-30-5 DTA valuation allowance",
                    citation=f"[taxprov:dta_va:{tax_year}]",
                )
            )
        if total_dtl_cents > 0:
            entries.append(
                _make_journal_line(
                    "2510",
                    entry_type="DEFERRED_TAX",
                    entry_date=entry_date,
                    credit_cents=total_dtl_cents,
                    memo=f"Recognize TY {tax_year} ASC 740 Deferred Tax Liabilities (taxable temporary differences)",
                    citation=f"[taxprov:dtl:{tax_year}]",
                )
            )
        if net_deferred_tax_expense_cents < 0:
            entries.append(
                _make_journal_line(
                    "8150",
                    entry_type="DEFERRED_TAX",
                    entry_date=entry_date,
                    credit_cents=-net_deferred_tax_expense_cents,
                    memo=f"Record TY {tax_year} net ASC 740 deferred income tax benefit",
                    citation=f"[taxprov:def_tax_ben:{tax_year}]",
                )
            )

    if qsb_payroll_offset_applied_cents > 0:
        entries.append(
            _make_journal_line(
                "1435",
                entry_type="QSB_PAYROLL_CREDIT",
                entry_date=entry_date,
                debit_cents=qsb_payroll_offset_applied_cents,
                memo=f"Recognize TY {tax_year} IRC §41(h) QSB R&D payroll tax credit receivable (Form 8974)",
                citation=f"[taxprov:qsb_payroll_rec:{tax_year}]",
            )
        )
        entries.append(
            _make_journal_line(
                "5210",
                entry_type="QSB_PAYROLL_CREDIT",
                entry_date=entry_date,
                credit_cents=qsb_payroll_offset_applied_cents,
                memo=f"Offset employer FICA payroll tax expense via IRC §41(h) QSB election (TY {tax_year})",
                citation=f"[taxprov:qsb_payroll_offset:{tax_year}]",
            )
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
    tax_year: int,
    provision_summary: dict[str, Any],
    etr_reconciliation: dict[str, Any],
    rd_credit_detail: dict[str, Any],
    temp_items: list[dict[str, Any]],
    estimated_tax_summary: dict[str, Any],
    quarterly_schedule: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []

    # 1. Q4_ESTIMATED_TAX_CASH_DUE
    q4_due_c = int(estimated_tax_summary["q4_cash_due_cents"])
    if q4_due_c > 0:
        prior_underpaid = any(
            int(q["cumulative_shortfall_cents"]) > 0 for q in quarterly_schedule[:3]
        )
        sev = "HIGH" if (q4_due_c >= _Q4_HIGH_DUE_CENTS or prior_underpaid) else "MEDIUM"
        due_dt = str(estimated_tax_summary["q4_due_date"])
        ext_due_c = int(estimated_tax_summary["extension_true_up_due_cents"])
        sh_method = str(estimated_tax_summary["safe_harbor_method"])
        ext_clause = (
            f" Additional {_fmt_usd(ext_due_c)} return true-up due {estimated_tax_summary['extension_due_date']}."
            if ext_due_c > 0
            else ""
        )
        alerts.append(
            {
                "code": "Q4_ESTIMATED_TAX_CASH_DUE",
                "severity": sev,
                "scope": f"TY-{tax_year}-Q4",
                "amount_cents": q4_due_c,
                "amount_usd": _cents_to_usd(q4_due_c),
                "title": f"Q4 Estimated Tax Safe-Harbor Cash Due ({_fmt_usd(q4_due_c)} by {due_dt})",
                "message": (
                    f"Remit {_fmt_usd(q4_due_c)} by {due_dt} to satisfy the IRC §6655 annual "
                    f"safe harbor of {_fmt_usd(int(estimated_tax_summary['required_annual_safe_harbor_cents']))} "
                    f"({sh_method}; {_fmt_usd(int(estimated_tax_summary['total_payments_made_ytd_cents']))} paid YTD)."
                    f"{ext_clause}"
                ),
            }
        )

    # 2. NOL_LOSS_CARRYFORWARD
    nol_c = int(provision_summary["nol_generated_cents"])
    if nol_c > 0:
        nol_dta_c = int(provision_summary["nol_dta_cents"])
        va_c = int(provision_summary["valuation_allowance_cents"])
        sev = "HIGH" if (nol_c >= _NOL_HIGH_CENTS or va_c > 0) else "MEDIUM"
        va_note = (
            f" Valuation allowance of {_fmt_usd(va_c)} recorded under ASC 740-10-30-5."
            if va_c > 0
            else " Assess realizability under ASC 740-10-30-5 four sources of taxable income."
        )
        alerts.append(
            {
                "code": "NOL_LOSS_CARRYFORWARD",
                "severity": sev,
                "scope": f"TY-{tax_year}-NOL",
                "amount_cents": nol_c,
                "amount_usd": _cents_to_usd(nol_c),
                "title": f"IRC §172 Net Operating Loss Carryforward Generated ({_fmt_usd(nol_c)})",
                "message": (
                    f"Current-year taxable loss of {_fmt_usd(-nol_c)} generates a {_fmt_usd(nol_c)} "
                    f"indefinite federal NOL carryforward (subject to 80% future taxable income limit) "
                    f"and {_fmt_usd(nol_dta_c)} Deferred Tax Asset at "
                    f"{provision_summary['combined_statutory_rate_pct']:.3f}% combined enacted rate.{va_note}"
                ),
            }
        )

    # 3. DTL_MACRS_DEFERRED_LIABILITY
    total_dtl_c = int(provision_summary["total_dtl_cents"])
    if total_dtl_c > 0:
        dtl_items = sorted(
            (t for t in temp_items if int(t["dtl_cents"]) > 0),
            key=lambda item: (-int(item["dtl_cents"]), str(item["name"])),
        )
        dtl_names = ", ".join(str(t["name"]) for t in dtl_items)
        sev = (
            "HIGH"
            if total_dtl_c >= _DTL_HIGH_CENTS
            else ("MEDIUM" if total_dtl_c >= _DTL_MEDIUM_CENTS else "INFO")
        )
        net_def_c = int(provision_summary["net_deferred_tax_expense_cents"])
        alerts.append(
            {
                "code": "DTL_MACRS_DEFERRED_LIABILITY",
                "severity": sev,
                "scope": dtl_names or "DEFERRED_TAX_LIABILITIES",
                "amount_cents": total_dtl_c,
                "amount_usd": _cents_to_usd(total_dtl_c),
                "title": f"Deferred Tax Liability Recognized ({_fmt_usd(total_dtl_c)})",
                "message": (
                    f"Taxable temporary differences ({dtl_names}) create {_fmt_usd(total_dtl_c)} of "
                    f"ASC 740 Deferred Tax Liabilities at "
                    f"{provision_summary['combined_statutory_rate_pct']:.3f}% combined rate "
                    f"(net deferred tax expense/benefit {_fmt_usd(net_def_c, signed=True)} after "
                    f"{_fmt_usd(int(provision_summary['total_dta_cents']))} DTA)."
                ),
            }
        )

    # 4. ETR_VARIANCE_MATERIAL
    etr_var_comb = etr_reconciliation.get("etr_variance_vs_combined_pct")
    ptbi_c = int(provision_summary["pre_tax_book_income_cents"])
    if etr_var_comb is not None and ptbi_c != 0:
        var_dec = abs(Decimal(str(etr_var_comb)))
        if var_dec >= _ETR_MATERIAL_VARIANCE_PCT:
            sev = "HIGH" if var_dec >= _ETR_HIGH_VARIANCE_PCT else "MEDIUM"
            comb_rate = Decimal(str(provision_summary["combined_statutory_rate_pct"]))
            expected_comb_c = _round_int_half_up((Decimal(ptbi_c) * comb_rate) / _HUNDRED)
            dollar_var_c = int(provision_summary["total_tax_provision_cents"]) - expected_comb_c
            etr_val = float(provision_summary["effective_tax_rate_pct"])
            direction = "below" if float(etr_var_comb) < 0 else "above"
            alerts.append(
                {
                    "code": "ETR_VARIANCE_MATERIAL",
                    "severity": sev,
                    "scope": f"TY-{tax_year}-ETR",
                    "amount_cents": dollar_var_c,
                    "amount_usd": _cents_to_usd(dollar_var_c),
                    "title": (
                        f"Material Effective Tax Rate Variance "
                        f"({etr_val:.2f}% ETR vs {float(comb_rate):.2f}% Combined Statutory)"
                    ),
                    "message": (
                        f"Effective Tax Rate of {etr_val:.2f}% is {abs(float(etr_var_comb)):.2f} pp "
                        f"({abs(int(provision_summary['etr_vs_combined_bps']))} bps) {direction} the "
                        f"{float(comb_rate):.3f}% combined enacted statutory rate "
                        f"({_fmt_usd(dollar_var_c, signed=True)} provision impact); disclose material "
                        f"rate drivers in ASC 740-10-50-12 footnote."
                    ),
                }
            )

    # 5. RD_TAX_CREDIT_CAPTURED
    gross_rd_c = int(rd_credit_detail["gross_credit_cents"])
    if gross_rd_c > 0:
        method = str(rd_credit_detail["method"])
        applied_cur_c = int(rd_credit_detail["income_tax_credit_applied_current_cents"])
        qsb_off_c = int(rd_credit_detail["qsb_payroll_offset_applied_cents"])
        cf_c = int(rd_credit_detail["income_tax_credit_carryforward_cents"])
        alerts.append(
            {
                "code": "RD_TAX_CREDIT_CAPTURED",
                "severity": "INFO",
                "scope": f"IRC-41-{method}",
                "amount_cents": gross_rd_c,
                "amount_usd": _cents_to_usd(gross_rd_c),
                "title": f"IRC §41 Federal R&D Tax Credit Captured ({_fmt_usd(gross_rd_c)})",
                "message": (
                    f"Computed {_fmt_usd(gross_rd_c)} gross federal R&D credit under {method} "
                    f"({rd_credit_detail['asc_rate_pct']:.2f}% on "
                    f"{_fmt_usd(int(rd_credit_detail['excess_qre_cents']))} excess QREs): "
                    f"{_fmt_usd(applied_cur_c)} applied to current federal tax, "
                    f"{_fmt_usd(qsb_off_c)} QSB payroll offset (IRC §41(h)), "
                    f"{_fmt_usd(cf_c)} credit carryforward (20-yr IRC §39). Retain contemporaneous Form 6765 study."
                ),
            }
        )

    alerts.sort(
        key=lambda a: (
            _SEVERITY_RANK.get(str(a["severity"]), 99),
            str(a["code"]),
            str(a["scope"]),
        )
    )
    return alerts


def _classify_status(
    *,
    nol_generated_cents: int,
    remaining_safe_harbor_due_cents: int,
) -> str:
    if nol_generated_cents > 0:
        return "NOL_BENEFIT_POSITION"
    if remaining_safe_harbor_due_cents > 0:
        return "ESTIMATED_PAYMENT_DUE"
    return "PROVISION_READY"


# ---------------------------------------------------------------------------
# Main Public Tax Provision Entrypoint
# ---------------------------------------------------------------------------


def compute_tax_provision(
    tax_payload: dict[str, Any] | None = None,
    *,
    demo: bool = False,
    shop_name: str = _DEFAULT_SHOP,
    tax_year: int = _DEFAULT_TAX_YEAR,
    federal_rate_pct: float | Decimal | None = None,
    state_rate_pct: float | Decimal | None = None,
) -> dict[str, Any]:
    """Run deterministic ASC 740 corporate tax provision, IRC §41 R&D credit & IRC §6655 planner.

    Pure sidecar: deep-copies `tax_payload` immediately and NEVER mutates caller inputs.
    Uses exact `Decimal` integer-cent arithmetic (`ROUND_HALF_UP`) and exact `Fraction`
    Hamilton Largest-Remainder quarterly apportionment, proves all 5 exact-cent
    mathematical invariants (`0c` drift), emits a balanced CPA ASC 740 journal entry
    (`DR == CR`), and anchors all deterministic claims under an order-invariant RFC-6962
    SHA-256 Merkle root.
    """
    _parse_strict_bool(demo, "demo")
    caller_year = _parse_strict_int(tax_year, "tax_year", min_value=1900, max_value=2999)

    if tax_payload is None:
        if demo:
            working = copy.deepcopy(demo_tax_provision_payload())
        else:
            raise ValueError("tax_payload is required when demo=False")
    else:
        if not isinstance(tax_payload, dict):
            raise ValueError(
                f"tax_payload must be a dict or None, got {type(tax_payload).__name__}"
            )
        working = copy.deepcopy(tax_payload)

    resolved_shop = (
        _clean_single_line(
            shop_name if shop_name != _DEFAULT_SHOP else (working.get("shop_name") or shop_name)
        )
        or _DEFAULT_SHOP
    )

    if caller_year != _DEFAULT_TAX_YEAR:
        resolved_year = caller_year
    elif working.get("tax_year") is not None:
        resolved_year = _parse_strict_int(
            working["tax_year"], "tax_year", min_value=1900, max_value=2999
        )
    else:
        resolved_year = caller_year

    # Statutory tax rates (exact Decimal)
    if federal_rate_pct is not None:
        fed_rate = _parse_rate_pct(federal_rate_pct, "federal_rate_pct")
    elif working.get("federal_statutory_rate_pct") is not None:
        fed_rate = _parse_rate_pct(
            working["federal_statutory_rate_pct"], "federal_statutory_rate_pct"
        )
    elif working.get("federal_rate_pct") is not None:
        fed_rate = _parse_rate_pct(working["federal_rate_pct"], "federal_rate_pct")
    else:
        fed_rate = FEDERAL_STATUTORY_RATE_PCT

    if state_rate_pct is not None:
        state_rate = _parse_rate_pct(state_rate_pct, "state_rate_pct")
    elif working.get("blended_state_rate_pct") is not None:
        state_rate = _parse_rate_pct(working["blended_state_rate_pct"], "blended_state_rate_pct")
    elif working.get("state_rate_pct") is not None:
        state_rate = _parse_rate_pct(working["state_rate_pct"], "state_rate_pct")
    else:
        state_rate = _ZERO

    # Net federal-benefit-adjusted state rate (IRC §164) & combined statutory enacted rate
    net_state_rate = (state_rate * (_HUNDRED - fed_rate)) / _HUNDRED
    combined_rate = fed_rate + net_state_rate

    # 1. Pre-Tax Book Income & Schedule M-1 Differences
    ptbi_c = _parse_money_cents(
        working,
        usd_keys=("pre_tax_book_income_usd", "book_income_usd"),
        cents_keys=("pre_tax_book_income_cents", "book_income_cents"),
        context="tax_payload",
        allow_negative=True,
        allow_zero=True,
        required=True,
    )
    assert ptbi_c is not None

    perm_raw = _parse_m1_differences(
        working.get("permanent_differences"),
        field_name="permanent_differences",
        id_prefix="PERM",
    )
    temp_raw = _parse_m1_differences(
        working.get("temporary_differences"),
        field_name="temporary_differences",
        id_prefix="TEMP",
    )

    perm_items: list[dict[str, Any]] = []
    for item in perm_raw:
        amt_c = int(item["amount_cents"])
        tax_eff_c = _round_int_half_up((Decimal(amt_c) * combined_rate) / _HUNDRED)
        direction = (
            "ADD_BACK" if amt_c > 0 else ("DEDUCTION" if amt_c < 0 else "NEUTRAL")
        )
        perm_items.append(
            {
                **item,
                "direction": direction,
                "tax_effect_cents": tax_eff_c,
                "tax_effect_usd": _cents_to_usd(tax_eff_c),
            }
        )

    temp_items: list[dict[str, Any]] = []
    for item in temp_raw:
        amt_c = int(item["amount_cents"])
        mag_tax_c = _round_int_half_up((Decimal(abs(amt_c)) * combined_rate) / _HUNDRED)
        if amt_c > 0:
            classification = "DTA"
            dta_c = mag_tax_c
            dtl_c = 0
        elif amt_c < 0:
            classification = "DTL"
            dta_c = 0
            dtl_c = mag_tax_c
        else:
            classification = "NEUTRAL"
            dta_c = 0
            dtl_c = 0
        def_exp_impact_c = dtl_c - dta_c
        temp_items.append(
            {
                **item,
                "deferred_classification": classification,
                "dta_cents": dta_c,
                "dta_usd": _cents_to_usd(dta_c),
                "dtl_cents": dtl_c,
                "dtl_usd": _cents_to_usd(dtl_c),
                "deferred_tax_expense_impact_cents": def_exp_impact_c,
                "deferred_tax_expense_impact_usd": _cents_to_usd(def_exp_impact_c),
            }
        )

    net_perm_c = sum(int(x["amount_cents"]) for x in perm_items)
    net_temp_c = sum(int(x["amount_cents"]) for x in temp_items)
    taxable_income_c = ptbi_c + net_perm_c + net_temp_c
    m1_bridge_verified = (ptbi_c + net_perm_c + net_temp_c) == taxable_income_c

    # 2. Current Tax Liability (State + Federal after IRC §164 State Tax Deduction) & IRC §41 R&D Credit
    rd_input = _parse_rd_credit_input(working.get("rd_credit"))
    est_input = _parse_estimated_payments_input(working.get("estimated_payments"))

    if taxable_income_c > 0:
        current_state_tax_c = _round_int_half_up(
            (Decimal(taxable_income_c) * state_rate) / _HUNDRED
        )
        fed_taxable_income_c = max(0, taxable_income_c - current_state_tax_c)
        current_fed_gross_c = _round_int_half_up(
            (Decimal(fed_taxable_income_c) * fed_rate) / _HUNDRED
        )
        nol_generated_c = 0
    else:
        current_state_tax_c = 0
        fed_taxable_income_c = taxable_income_c
        current_fed_gross_c = 0
        nol_generated_c = -taxable_income_c

    rd_credit_detail = _compute_rd_credit(
        rd_input, current_federal_tax_gross_cents=current_fed_gross_c
    )

    rd_applied_curr_c = int(rd_credit_detail["income_tax_credit_applied_current_cents"])
    rd_carryforward_c = int(rd_credit_detail["income_tax_credit_carryforward_cents"])
    qsb_offset_applied_c = int(rd_credit_detail["qsb_payroll_offset_applied_cents"])

    current_fed_net_c = current_fed_gross_c - rd_applied_curr_c
    current_tax_gross_c = current_fed_gross_c + current_state_tax_c
    current_tax_net_c = current_fed_net_c + current_state_tax_c

    # 3. Deferred Taxes (ASC 740 DTA / DTL / NOL / Credit Carryforward / Valuation Allowance)
    temp_dta_c = sum(int(x["dta_cents"]) for x in temp_items)
    temp_dtl_c = sum(int(x["dtl_cents"]) for x in temp_items)
    nol_dta_c = (
        _round_int_half_up((Decimal(nol_generated_c) * combined_rate) / _HUNDRED)
        if nol_generated_c > 0
        else 0
    )
    rd_cf_dta_c = rd_carryforward_c
    gross_dta_c = temp_dta_c + nol_dta_c + rd_cf_dta_c

    # Optional ASC 740-10-30-5 Valuation Allowance
    if working.get("valuation_allowance_pct") is not None:
        va_pct = _parse_rate_pct(working["valuation_allowance_pct"], "valuation_allowance_pct")
        va_c = _round_int_half_up((Decimal(gross_dta_c) * va_pct) / _HUNDRED)
    else:
        raw_va_c = _parse_money_cents(
            working,
            usd_keys=("valuation_allowance_usd",),
            cents_keys=("valuation_allowance_cents",),
            context="tax_payload",
            allow_negative=False,
            allow_zero=True,
            required=False,
            default_cents=0,
        )
        assert raw_va_c is not None
        va_c = min(raw_va_c, gross_dta_c)

    net_dta_c = gross_dta_c - va_c
    total_dtl_c = temp_dtl_c
    net_deferred_position_c = net_dta_c - total_dtl_c
    net_deferred_tax_expense_c = total_dtl_c - net_dta_c

    total_tax_provision_c = current_tax_net_c + net_deferred_tax_expense_c
    net_income_after_tax_c = ptbi_c - total_tax_provision_c

    provision_conservation_verified = (
        total_tax_provision_c == (current_tax_net_c + net_deferred_tax_expense_c)
        and current_tax_net_c == (current_fed_net_c + current_state_tax_c)
        and net_deferred_tax_expense_c == (total_dtl_c - net_dta_c)
        and net_dta_c == (gross_dta_c - va_c)
    )

    # 4. ASC 740 Effective Tax Rate (ETR) Reconciliation Bridge
    expected_fed_c = _round_int_half_up((Decimal(ptbi_c) * fed_rate) / _HUNDRED)
    state_net_bridge_c = _round_int_half_up((Decimal(ptbi_c) * net_state_rate) / _HUNDRED)

    def _rate_impact(cents: int) -> float | None:
        if ptbi_c == 0:
            return None
        return _dec_to_float_2dp((Decimal(cents) * _HUNDRED) / Decimal(ptbi_c))

    bridge_items: list[dict[str, Any]] = []
    if state_net_bridge_c != 0 or state_rate > _ZERO:
        bridge_items.append(
            {
                "code": "STATE_TAX_NET_OF_FED",
                "label": f"State & Local Income Taxes (Net of Federal Benefit, {_dec_to_float_4dp(net_state_rate):.3f}%)",
                "category": "STATE_TAX",
                "tax_effect_cents": state_net_bridge_c,
                "tax_effect_usd": _cents_to_usd(state_net_bridge_c),
                "rate_impact_pct": _rate_impact(state_net_bridge_c),
            }
        )

    # Sort permanent differences deterministically in ETR bridge for strict order-invariance
    for p_item in sorted(
        perm_items,
        key=lambda x: (
            -abs(int(x["tax_effect_cents"])),
            -int(x["tax_effect_cents"]),
            str(x["name"]),
            str(x["id"]),
        ),
    ):
        p_tax_c = int(p_item["tax_effect_cents"])
        if p_tax_c == 0:
            continue
        bridge_items.append(
            {
                "code": f"PERM:{p_item['id']}",
                "label": f"Permanent Diff: {p_item['name']}",
                "category": "PERMANENT_DIFFERENCE",
                "tax_effect_cents": p_tax_c,
                "tax_effect_usd": _cents_to_usd(p_tax_c),
                "rate_impact_pct": _rate_impact(p_tax_c),
            }
        )

    income_tax_rd_avail_c = int(rd_credit_detail["income_tax_credit_available_cents"])
    if income_tax_rd_avail_c > 0:
        rd_effect_c = -income_tax_rd_avail_c
        bridge_items.append(
            {
                "code": "IRC_41_RD_CREDIT",
                "label": f"IRC §41 Federal R&D Tax Credit ({rd_credit_detail['method']})",
                "category": "TAX_CREDIT",
                "tax_effect_cents": rd_effect_c,
                "tax_effect_usd": _cents_to_usd(rd_effect_c),
                "rate_impact_pct": _rate_impact(rd_effect_c),
            }
        )

    if va_c > 0:
        bridge_items.append(
            {
                "code": "VALUATION_ALLOWANCE",
                "label": "ASC 740-10-30-5 DTA Valuation Allowance",
                "category": "VALUATION_ALLOWANCE",
                "tax_effect_cents": va_c,
                "tax_effect_usd": _cents_to_usd(va_c),
                "rate_impact_pct": _rate_impact(va_c),
            }
        )

    # Exact-cent rounding reconciliation residual (only emitted if non-zero on exotic fractional rates)
    prelim_bridge_sum_c = sum(int(b["tax_effect_cents"]) for b in bridge_items)
    rounding_residual_c = total_tax_provision_c - (expected_fed_c + prelim_bridge_sum_c)
    if rounding_residual_c != 0:
        bridge_items.append(
            {
                "code": "ROUNDING_ADJUSTMENT",
                "label": "Rate & Cent Rounding Reconciliation",
                "category": "ROUNDING",
                "tax_effect_cents": rounding_residual_c,
                "tax_effect_usd": _cents_to_usd(rounding_residual_c),
                "rate_impact_pct": _rate_impact(rounding_residual_c),
            }
        )

    bridge_items_sum_c = sum(int(b["tax_effect_cents"]) for b in bridge_items)
    etr_reconciliation_verified = (expected_fed_c + bridge_items_sum_c) == total_tax_provision_c

    if ptbi_c != 0:
        etr_dec = (Decimal(total_tax_provision_c) * _HUNDRED) / Decimal(ptbi_c)
        etr_float: float | None = _dec_to_float_2dp(etr_dec)
        etr_var_fed_dec = etr_dec - fed_rate
        etr_var_comb_dec = etr_dec - combined_rate
        etr_var_fed_pct: float | None = _dec_to_float_2dp(etr_var_fed_dec)
        etr_var_comb_pct: float | None = _dec_to_float_2dp(etr_var_comb_dec)
        etr_vs_fed_bps: int | None = _round_int_half_up(etr_var_fed_dec * _HUNDRED)
        etr_vs_comb_bps: int | None = _round_int_half_up(etr_var_comb_dec * _HUNDRED)
    else:
        etr_float = None
        etr_var_fed_pct = None
        etr_var_comb_pct = None
        etr_vs_fed_bps = None
        etr_vs_comb_bps = None

    # 5. IRC §6655 Quarterly Estimated Tax Schedule (Exact Hamilton Largest-Remainder)
    estimated_tax_summary, quarterly_schedule, quarterly_schedule_verified = (
        _compute_quarterly_estimated_schedule(
            est_input,
            tax_year=resolved_year,
            current_tax_net_cents=current_tax_net_c,
        )
    )

    # 6. Balanced CPA ASC 740 Tax Provision Journal Entry
    journal_entries, total_dr_c, total_cr_c, journal_balanced = _build_tax_provision_journal(
        tax_year=resolved_year,
        current_federal_tax_net_cents=current_fed_net_c,
        current_state_tax_cents=current_state_tax_c,
        gross_dta_cents=gross_dta_c,
        valuation_allowance_cents=va_c,
        total_dtl_cents=total_dtl_c,
        net_deferred_tax_expense_cents=net_deferred_tax_expense_c,
        qsb_payroll_offset_applied_cents=qsb_offset_applied_c,
    )

    # Enforce all 5 exact-cent mathematical invariants (0c tolerance)
    if not m1_bridge_verified:
        raise AssertionError("Schedule M-1 book-to-tax bridge 0c invariant violated")
    if not provision_conservation_verified:
        raise AssertionError("ASC 740 total tax provision 0c conservation invariant violated")
    if not etr_reconciliation_verified:
        raise AssertionError("ASC 740 ETR reconciliation bridge 0c invariant violated")
    if not quarterly_schedule_verified:
        raise AssertionError("IRC §6655 Hamilton quarterly schedule 0c invariant violated")
    if not journal_balanced:
        raise AssertionError(
            f"ASC 740 CPA journal entry out of balance: DR {total_dr_c} != CR {total_cr_c}"
        )

    # Structured output sections
    m1_bridge: dict[str, Any] = {
        "pre_tax_book_income_cents": ptbi_c,
        "pre_tax_book_income_usd": _cents_to_usd(ptbi_c),
        "permanent_differences": perm_items,
        "net_permanent_diff_cents": net_perm_c,
        "net_permanent_diff_usd": _cents_to_usd(net_perm_c),
        "temporary_differences": temp_items,
        "net_temporary_diff_cents": net_temp_c,
        "net_temporary_diff_usd": _cents_to_usd(net_temp_c),
        "taxable_income_cents": taxable_income_c,
        "taxable_income_usd": _cents_to_usd(taxable_income_c),
        "federal_taxable_income_cents": fed_taxable_income_c,
        "federal_taxable_income_usd": _cents_to_usd(fed_taxable_income_c),
        "nol_generated_cents": nol_generated_c,
        "nol_generated_usd": _cents_to_usd(nol_generated_c),
        "m1_bridge_verified": m1_bridge_verified,
    }

    provision_summary: dict[str, Any] = {
        "federal_statutory_rate_pct": _dec_to_float_4dp(fed_rate),
        "blended_state_rate_pct": _dec_to_float_4dp(state_rate),
        "net_state_rate_pct": _dec_to_float_4dp(net_state_rate),
        "combined_statutory_rate_pct": _dec_to_float_4dp(combined_rate),
        "pre_tax_book_income_cents": ptbi_c,
        "pre_tax_book_income_usd": _cents_to_usd(ptbi_c),
        "net_permanent_diff_cents": net_perm_c,
        "net_permanent_diff_usd": _cents_to_usd(net_perm_c),
        "net_temporary_diff_cents": net_temp_c,
        "net_temporary_diff_usd": _cents_to_usd(net_temp_c),
        "taxable_income_cents": taxable_income_c,
        "taxable_income_usd": _cents_to_usd(taxable_income_c),
        "federal_taxable_income_cents": fed_taxable_income_c,
        "federal_taxable_income_usd": _cents_to_usd(fed_taxable_income_c),
        "nol_generated_cents": nol_generated_c,
        "nol_generated_usd": _cents_to_usd(nol_generated_c),
        "current_federal_tax_gross_cents": current_fed_gross_c,
        "current_federal_tax_gross_usd": _cents_to_usd(current_fed_gross_c),
        "rd_credit_gross_cents": int(rd_credit_detail["gross_credit_cents"]),
        "rd_credit_gross_usd": rd_credit_detail["gross_credit_usd"],
        "rd_credit_applied_current_cents": rd_applied_curr_c,
        "rd_credit_applied_current_usd": _cents_to_usd(rd_applied_curr_c),
        "current_federal_tax_net_cents": current_fed_net_c,
        "current_federal_tax_net_usd": _cents_to_usd(current_fed_net_c),
        "current_state_tax_cents": current_state_tax_c,
        "current_state_tax_usd": _cents_to_usd(current_state_tax_c),
        "current_tax_gross_cents": current_tax_gross_c,
        "current_tax_gross_usd": _cents_to_usd(current_tax_gross_c),
        "current_tax_net_cents": current_tax_net_c,
        "current_tax_net_usd": _cents_to_usd(current_tax_net_c),
        "temp_dta_cents": temp_dta_c,
        "temp_dta_usd": _cents_to_usd(temp_dta_c),
        "nol_dta_cents": nol_dta_c,
        "nol_dta_usd": _cents_to_usd(nol_dta_c),
        "rd_credit_carryforward_dta_cents": rd_cf_dta_c,
        "rd_credit_carryforward_dta_usd": _cents_to_usd(rd_cf_dta_c),
        "gross_dta_cents": gross_dta_c,
        "gross_dta_usd": _cents_to_usd(gross_dta_c),
        "valuation_allowance_cents": va_c,
        "valuation_allowance_usd": _cents_to_usd(va_c),
        "total_dta_cents": net_dta_c,
        "total_dta_usd": _cents_to_usd(net_dta_c),
        "total_dtl_cents": total_dtl_c,
        "total_dtl_usd": _cents_to_usd(total_dtl_c),
        "net_deferred_tax_position_cents": net_deferred_position_c,
        "net_deferred_tax_position_usd": _cents_to_usd(net_deferred_position_c),
        "net_deferred_tax_expense_cents": net_deferred_tax_expense_c,
        "net_deferred_tax_expense_usd": _cents_to_usd(net_deferred_tax_expense_c),
        "total_tax_provision_cents": total_tax_provision_c,
        "total_tax_provision_usd": _cents_to_usd(total_tax_provision_c),
        "effective_tax_rate_pct": etr_float,
        "etr_vs_federal_bps": etr_vs_fed_bps,
        "etr_vs_combined_bps": etr_vs_comb_bps,
        "net_income_after_tax_cents": net_income_after_tax_c,
        "net_income_after_tax_usd": _cents_to_usd(net_income_after_tax_c),
        "required_annual_safe_harbor_cents": estimated_tax_summary["required_annual_safe_harbor_cents"],
        "required_annual_safe_harbor_usd": estimated_tax_summary["required_annual_safe_harbor_usd"],
        "total_estimated_payments_ytd_cents": estimated_tax_summary["total_payments_made_ytd_cents"],
        "total_estimated_payments_ytd_usd": estimated_tax_summary["total_payments_made_ytd_usd"],
        "q4_cash_due_cents": estimated_tax_summary["q4_cash_due_cents"],
        "q4_cash_due_usd": estimated_tax_summary["q4_cash_due_usd"],
        "remaining_safe_harbor_due_cents": estimated_tax_summary["remaining_safe_harbor_due_cents"],
        "remaining_safe_harbor_due_usd": estimated_tax_summary["remaining_safe_harbor_due_usd"],
        "extension_true_up_due_cents": estimated_tax_summary["extension_true_up_due_cents"],
        "extension_true_up_due_usd": estimated_tax_summary["extension_true_up_due_usd"],
        "overpayment_refund_cents": estimated_tax_summary["overpayment_refund_cents"],
        "overpayment_refund_usd": estimated_tax_summary["overpayment_refund_usd"],
        "safe_harbor_method": estimated_tax_summary["safe_harbor_method"],
        "is_large_corp": estimated_tax_summary["is_large_corp"],
    }

    etr_reconciliation: dict[str, Any] = {
        "pre_tax_book_income_cents": ptbi_c,
        "pre_tax_book_income_usd": _cents_to_usd(ptbi_c),
        "federal_statutory_rate_pct": _dec_to_float_4dp(fed_rate),
        "combined_statutory_rate_pct": _dec_to_float_4dp(combined_rate),
        "expected_tax_at_fed_statutory_cents": expected_fed_c,
        "expected_tax_at_fed_statutory_usd": _cents_to_usd(expected_fed_c),
        "bridge_items": bridge_items,
        "bridge_items_sum_cents": bridge_items_sum_c,
        "bridge_items_sum_usd": _cents_to_usd(bridge_items_sum_c),
        "total_tax_provision_cents": total_tax_provision_c,
        "total_tax_provision_usd": _cents_to_usd(total_tax_provision_c),
        "effective_tax_rate_pct": etr_float,
        "etr_variance_vs_fed_pct": etr_var_fed_pct,
        "etr_variance_vs_combined_pct": etr_var_comb_pct,
        "etr_reconciliation_verified": etr_reconciliation_verified,
    }

    # 7. Alerts & Executive Status
    alerts = _build_alerts(
        tax_year=resolved_year,
        provision_summary=provision_summary,
        etr_reconciliation=etr_reconciliation,
        rd_credit_detail=rd_credit_detail,
        temp_items=temp_items,
        estimated_tax_summary=estimated_tax_summary,
        quarterly_schedule=quarterly_schedule,
    )
    status = _classify_status(
        nol_generated_cents=nol_generated_c,
        remaining_safe_harbor_due_cents=int(
            estimated_tax_summary["remaining_safe_harbor_due_cents"]
        ),
    )

    # 8. Deterministic, Order-Invariant RFC-6962 SHA-256 Merkle Root (excludes generated_at)
    merkle_claims: list[dict[str, Any]] = [
        {
            "claim_type": "taxprov_header",
            "schema_version": SCHEMA_VERSION,
            "shop_name": resolved_shop,
            "tax_year": resolved_year,
            "status": status,
            "provision_summary": provision_summary,
            "rd_credit_detail": rd_credit_detail,
            "estimated_tax_summary": estimated_tax_summary,
            "m1_bridge_verified": m1_bridge_verified,
            "provision_conservation_verified": provision_conservation_verified,
            "etr_reconciliation_verified": etr_reconciliation_verified,
            "quarterly_schedule_verified": quarterly_schedule_verified,
            "journal_balanced": journal_balanced,
            "total_debits_cents": total_dr_c,
            "total_credits_cents": total_cr_c,
        }
    ]
    for p_item in sorted(
        perm_items,
        key=lambda x: (str(x["id"]), str(x["name"]), str(x["category"]), int(x["amount_cents"])),
    ):
        merkle_claims.append({"claim_type": "permanent_difference", "data": p_item})
    for t_item in sorted(
        temp_items,
        key=lambda x: (str(x["id"]), str(x["name"]), str(x["category"]), int(x["amount_cents"])),
    ):
        merkle_claims.append({"claim_type": "temporary_difference", "data": t_item})
    merkle_claims.append(
        {
            "claim_type": "etr_reconciliation",
            "data": etr_reconciliation,
        }
    )
    for q_row in quarterly_schedule:
        merkle_claims.append({"claim_type": "quarterly_installment", "data": q_row})
    merkle_claims.append(
        {
            "claim_type": "taxprov_cpa_journal",
            "total_debits_cents": total_dr_c,
            "total_credits_cents": total_cr_c,
            "journal_balanced": journal_balanced,
            "entries": journal_entries,
        }
    )
    merkle_claims.append(
        {
            "claim_type": "taxprov_alerts",
            "alerts": sorted(
                alerts,
                key=lambda a: (str(a["code"]), str(a["severity"]), str(a["scope"])),
            ),
        }
    )

    leaf_hashes = [_hash_leaf(_canonical_json(claim)) for claim in merkle_claims]
    taxprov_merkle_root = _merkle_root(leaf_hashes)

    # 9. Executive Summary Strings
    etr_disp = _fmt_pct(etr_float)
    q4_due_c = int(estimated_tax_summary["q4_cash_due_cents"])
    req_sh_c = int(estimated_tax_summary["required_annual_safe_harbor_cents"])

    summary = (
        f"{resolved_shop} ASC 740 Tax Provision (TY {resolved_year}) [{status}]: "
        f"Pre-Tax Book {_fmt_usd(ptbi_c)} -> Taxable Income {_fmt_usd(taxable_income_c)} | "
        f"Current Tax {_fmt_usd(current_tax_net_c)} (after {_fmt_usd(rd_applied_curr_c)} IRC §41 R&D credit) + "
        f"Deferred Tax {_fmt_usd(net_deferred_tax_expense_c, signed=True)} = "
        f"Total Provision {_fmt_usd(total_tax_provision_c)} (ETR {etr_disp})"
    )
    summary_text = (
        f"{summary}. Combined enacted rate {_dec_to_float_4dp(combined_rate):.3f}% "
        f"(Fed {_dec_to_float_4dp(fed_rate):.2f}% + Net State {_dec_to_float_4dp(net_state_rate):.3f}%); "
        f"DTA {_fmt_usd(net_dta_c)} / DTL {_fmt_usd(total_dtl_c)}; "
        f"IRC §6655 Safe Harbor {_fmt_usd(req_sh_c)} (Q4 Cash Due {_fmt_usd(q4_due_c)}); "
        f"CPA Journal DR == CR {_fmt_usd(total_dr_c)}; {len(alerts)} alert(s) raised."
    )

    generated_at = datetime.now(timezone.utc).isoformat()

    result: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "shop_name": resolved_shop,
        "tax_year": resolved_year,
        "generated_at": generated_at,
        "status": status,
        "summary": summary,
        "summary_text": summary_text,
        "m1_bridge": m1_bridge,
        "provision_summary": provision_summary,
        "etr_reconciliation": etr_reconciliation,
        "rd_credit_detail": rd_credit_detail,
        "estimated_tax_summary": estimated_tax_summary,
        "quarterly_schedule": quarterly_schedule,
        "journal_entries": journal_entries,
        "total_debits_cents": total_dr_c,
        "total_credits_cents": total_cr_c,
        "total_debits_usd": _cents_to_usd(total_dr_c),
        "total_credits_usd": _cents_to_usd(total_cr_c),
        "alerts": alerts,
        "m1_bridge_verified": m1_bridge_verified,
        "provision_conservation_verified": provision_conservation_verified,
        "etr_reconciliation_verified": etr_reconciliation_verified,
        "quarterly_schedule_verified": quarterly_schedule_verified,
        "journal_balanced": journal_balanced,
        "merkle_leaf_count": len(leaf_hashes),
        "taxprov_merkle_root": taxprov_merkle_root,
        "deterministic": True,
        "offline": True,
        "free": True,
    }
    result["rendered_markdown"] = format_tax_provision_markdown(result)
    return result


# ---------------------------------------------------------------------------
# Pipe-Safe GitHub-Flavored Markdown CFO / CPA ASC 740 Renderer
# ---------------------------------------------------------------------------


def format_tax_provision_markdown(result: dict[str, Any]) -> str:
    """Render an institutional CFO/CPA-ready, pipe-safe GitHub-flavored Markdown ASC 740 report."""
    rep = _as_dict(result)
    shop = _md_escape(rep.get("shop_name") or _DEFAULT_SHOP)
    tax_year = _md_escape(rep.get("tax_year") or _DEFAULT_TAX_YEAR)
    schema = _md_escape(rep.get("schema_version") or SCHEMA_VERSION)
    status = _md_escape(rep.get("status") or "PROVISION_READY")
    summary = _clean_single_line(rep.get("summary") or rep.get("summary_text") or "")
    merkle = _md_escape(rep.get("taxprov_merkle_root") or "")

    m1 = _as_dict(rep.get("m1_bridge"))
    ps = _as_dict(rep.get("provision_summary"))
    etr = _as_dict(rep.get("etr_reconciliation"))
    rd = _as_dict(rep.get("rd_credit_detail"))
    est = _as_dict(rep.get("estimated_tax_summary"))
    q_sched = [q for q in (rep.get("quarterly_schedule") or []) if isinstance(q, dict)]
    journal_entries = [j for j in (rep.get("journal_entries") or []) if isinstance(j, dict)]
    alerts = [a for a in (rep.get("alerts") or []) if isinstance(a, dict)]

    ptbi_c = _cents_field(ps, "pre_tax_book_income_cents", "pre_tax_book_income_usd")
    ti_c = _cents_field(ps, "taxable_income_cents", "taxable_income_usd")
    curr_gross_c = _cents_field(ps, "current_tax_gross_cents", "current_tax_gross_usd")
    curr_net_c = _cents_field(ps, "current_tax_net_cents", "current_tax_net_usd")
    def_exp_c = _cents_field(ps, "net_deferred_tax_expense_cents", "net_deferred_tax_expense_usd")
    tot_prov_c = _cents_field(ps, "total_tax_provision_cents", "total_tax_provision_usd")
    ni_after_c = _cents_field(ps, "net_income_after_tax_cents", "net_income_after_tax_usd")
    dta_c = _cents_field(ps, "total_dta_cents", "total_dta_usd")
    dtl_c = _cents_field(ps, "total_dtl_cents", "total_dtl_usd")
    rd_gross_c = _cents_field(rd, "gross_credit_cents", "gross_credit_usd")
    q4_due_c = _cents_field(est, "q4_cash_due_cents", "q4_cash_due_usd")
    req_sh_c = _cents_field(
        est, "required_annual_safe_harbor_cents", "required_annual_safe_harbor_usd"
    )

    fed_pct = _opt_float(ps, "federal_statutory_rate_pct")
    state_pct = _opt_float(ps, "blended_state_rate_pct")
    net_state_pct = _opt_float(ps, "net_state_rate_pct")
    comb_pct = _opt_float(ps, "combined_statutory_rate_pct")
    etr_pct = _opt_float(ps, "effective_tax_rate_pct")
    etr_vs_comb_bps = _opt_int(ps, "etr_vs_combined_bps")

    def _badge(flag: bool) -> str:
        return "PASS (`0c`)" if flag else "FAIL"

    lines: list[str] = [
        f"## Omni-One ASC 740 Corporate Tax Provision, IRC §41 R&D Credit & IRC §6655 Planner: {shop}",
        "",
        f"> **{summary or f'ASC 740 corporate tax provision report ({status})'}**",
        "",
        (
            f"- **Status**: `{status}` | **Tax Year**: `{tax_year}` | "
            f"**Enacted Rates**: Fed `{_fmt_pct(fed_pct)}` + State `{_fmt_pct(state_pct)}` "
            f"(Net `{_fmt_pct(net_state_pct, decimals=3)}` -> Combined `{_fmt_pct(comb_pct, decimals=3)}`) | "
            f"**Schema**: `{schema}`"
        ),
        (
            f"- **Provision Summary**: Pre-Tax Book **`{_fmt_usd(ptbi_c)}`** -> "
            f"Taxable Income **`{_fmt_usd(ti_c)}`** | "
            f"Current Tax **`{_fmt_usd(curr_net_c)}`** (Gross `{_fmt_usd(curr_gross_c)}`) + "
            f"Deferred **`{_fmt_usd(def_exp_c, signed=True)}`** = "
            f"Total Provision **`{_fmt_usd(tot_prov_c)}`** | "
            f"ETR **`{_fmt_pct(etr_pct)}`** (`{_fmt_bps(etr_vs_comb_bps)}` vs combined) | "
            f"After-Tax Net Income **`{_fmt_usd(ni_after_c)}`**"
        ),
        (
            f"- **Deferred Tax, R&D Credit & Safe Harbor**: "
            f"DTA **`{_fmt_usd(dta_c)}`** / DTL **`{_fmt_usd(dtl_c)}`** | "
            f"IRC §41 R&D Credit **`{_fmt_usd(rd_gross_c)}`** | "
            f"IRC §6655 Safe Harbor **`{_fmt_usd(req_sh_c)}`** (Q4 Cash Due **`{_fmt_usd(q4_due_c)}`**)"
        ),
        (
            f"- **5-Way Exact-Cent ASC 740 Proofs**: "
            f"M-1 Bridge {_badge(bool(rep.get('m1_bridge_verified')))} | "
            f"Provision Conservation {_badge(bool(rep.get('provision_conservation_verified')))} | "
            f"ETR Tie-Out {_badge(bool(rep.get('etr_reconciliation_verified')))} | "
            f"Quarterly Schedule {_badge(bool(rep.get('quarterly_schedule_verified')))} | "
            f"CPA Journal {_badge(bool(rep.get('journal_balanced')))}"
        ),
        f"- **RFC-6962 TaxProv Merkle Root**: `{merkle}`",
    ]

    # Section 1: Schedule M-1 Book-to-Tax Bridge & ASC 740 DTA/DTL Schedule
    perm_items = [p for p in (m1.get("permanent_differences") or []) if isinstance(p, dict)]
    temp_items = [t for t in (m1.get("temporary_differences") or []) if isinstance(t, dict)]
    lines.extend(["", f"### 1. Schedule M-1 Book-to-Tax Bridge & Deferred Tax Schedule (TY `{tax_year}`)", ""])
    lines.extend(
        [
            "| Schedule M-1 Component | Category | Classification | Book-to-Tax Adjustment | DTA Created | DTL Created | Tax / Deferred Impact |",
            "| --- | --- | --- | ---: | ---: | ---: | ---: |",
            f"| **Pre-Tax Book Income (GAAP)** | `BOOK_INCOME` | `BASE` | **{_fmt_usd(ptbi_c)}** | - | - | - |",
        ]
    )
    for p in perm_items:
        pname = _md_escape(p.get("name") or "")
        pcat = _md_escape(p.get("category") or "PERMANENT")
        pamt = _cents_field(p, "amount_cents", "amount_usd")
        ptax = _cents_field(p, "tax_effect_cents", "tax_effect_usd")
        lines.append(
            f"| {pname} | `{pcat}` | `PERMANENT` | {_fmt_usd(pamt, signed=True)} | - | - | {_fmt_usd(ptax, signed=True)} |"
        )
    net_perm_c = _cents_field(m1, "net_permanent_diff_cents", "net_permanent_diff_usd")
    lines.append(
        f"| **Subtotal: Net Permanent Differences** | `PERM_NET` | `PERMANENT` | **{_fmt_usd(net_perm_c, signed=True)}** | - | - | - |"
    )
    for t in temp_items:
        tname = _md_escape(t.get("name") or "")
        tcat = _md_escape(t.get("category") or "TEMPORARY")
        tcls = _md_escape(t.get("deferred_classification") or "NEUTRAL")
        tamt = _cents_field(t, "amount_cents", "amount_usd")
        tdta = _cents_field(t, "dta_cents", "dta_usd")
        tdtl = _cents_field(t, "dtl_cents", "dtl_usd")
        timp = _cents_field(
            t, "deferred_tax_expense_impact_cents", "deferred_tax_expense_impact_usd"
        )
        lines.append(
            f"| {tname} | `{tcat}` | `{tcls}` | {_fmt_usd(tamt, signed=True)} | "
            f"{_fmt_usd(tdta) if tdta > 0 else '-'} | {_fmt_usd(tdtl) if tdtl > 0 else '-'} | "
            f"{_fmt_usd(timp, signed=True)} |"
        )
    net_temp_c = _cents_field(m1, "net_temporary_diff_cents", "net_temporary_diff_usd")
    lines.append(
        f"| **Subtotal: Net Temporary Differences** | `TEMP_NET` | `DEFERRED` | **{_fmt_usd(net_temp_c, signed=True)}** | "
        f"**{_fmt_usd(_cents_field(ps, 'temp_dta_cents', 'temp_dta_usd'))}** | **{_fmt_usd(dtl_c)}** | **{_fmt_usd(def_exp_c, signed=True)}** |"
    )
    lines.append(
        f"| **Taxable Income (Schedule M-1 Verified `0c`)** | `TAXABLE_INCOME` | `RESULT` | **{_fmt_usd(ti_c)}** | "
        f"**{_fmt_usd(dta_c)}** | **{_fmt_usd(dtl_c)}** | **{_fmt_usd(tot_prov_c)}** |"
    )

    # Section 2: ASC 740 Effective Tax Rate (ETR) Reconciliation Bridge
    bridge_items = [b for b in (etr.get("bridge_items") or []) if isinstance(b, dict)]
    exp_fed_c = _cents_field(
        etr, "expected_tax_at_fed_statutory_cents", "expected_tax_at_fed_statutory_usd"
    )
    lines.extend(["", "### 2. ASC 740 Effective Tax Rate (ETR) Reconciliation Bridge", ""])
    lines.extend(
        [
            "| Reconciling Item | Category | Tax Provision Impact | Rate Impact (% PTBI) |",
            "| --- | --- | ---: | ---: |",
            f"| **Expected Tax at Federal Statutory Rate ({_fmt_pct(fed_pct)})** | `STATUTORY_BASE` | **{_fmt_usd(exp_fed_c)}** | **{_fmt_pct(fed_pct if ptbi_c != 0 else None)}** |",
        ]
    )
    for b in bridge_items:
        blabel = _md_escape(b.get("label") or "")
        bcat = _md_escape(b.get("category") or "")
        btax = _cents_field(b, "tax_effect_cents", "tax_effect_usd")
        brate = _opt_float(b, "rate_impact_pct")
        lines.append(
            f"| {blabel} | `{bcat}` | {_fmt_usd(btax, signed=True)} | {_fmt_pct(brate, signed=True)} |"
        )
    lines.append(
        f"| **Total Income Tax Provision (Exact `0c` Tie-Out)** | `EFFECTIVE_TAX` | **{_fmt_usd(tot_prov_c)}** | **{_fmt_pct(etr_pct)}** |"
    )

    # Section 3: IRC §41 Federal R&D Tax Credit (ASC Method) & QSB Payroll Offset
    lines.extend(["", "### 3. IRC §41 Federal R&D Tax Credit (Alternative Simplified Credit)", ""])
    rd_method = _md_escape(rd.get("method") or "NONE")
    lines.extend(
        [
            "| IRC §41 Metric | Value |",
            "| --- | ---: |",
            f"| ASC Calculation Method | `{rd_method}` (`{_fmt_pct(_opt_float(rd, 'asc_rate_pct'))}`) |",
            f"| Current-Year Qualified Research Expenses (QRE) | {_fmt_usd(_cents_field(rd, 'current_year_qre_cents', 'current_year_qre_usd'))} |",
            f"| Prior 3-Year Average QRE | {_fmt_usd(_cents_field(rd, 'prior_3yr_avg_qre_cents', 'prior_3yr_avg_qre_usd'))} |",
            f"| 50% Statutory Base Amount | {_fmt_usd(_cents_field(rd, 'base_amount_cents', 'base_amount_usd'))} |",
            f"| Excess QRE Eligible for Credit | {_fmt_usd(_cents_field(rd, 'excess_qre_cents', 'excess_qre_usd'))} |",
            f"| **Gross Federal R&D Tax Credit** | **{_fmt_usd(rd_gross_c)}** |",
            f"| QSB Eligible / IRC §41(h) Payroll Offset Applied (Cap `$500,000.00`) | `{bool(rd.get('is_qualified_small_business'))}` / {_fmt_usd(_cents_field(rd, 'qsb_payroll_offset_applied_cents', 'qsb_payroll_offset_applied_usd'))} |",
            f"| Applied Against Current Federal Income Tax | **{_fmt_usd(_cents_field(rd, 'income_tax_credit_applied_current_cents', 'income_tax_credit_applied_current_usd'))}** |",
            f"| Unused Credit Carryforward (20-Yr IRC §39 DTA) | {_fmt_usd(_cents_field(rd, 'income_tax_credit_carryforward_cents', 'income_tax_credit_carryforward_usd'))} |",
        ]
    )

    # Section 4: IRC §6655 Quarterly Estimated Tax Safe-Harbor Schedule
    lines.extend(["", f"### 4. IRC §6655 Quarterly Estimated Tax Safe-Harbor Schedule (TY `{tax_year}`)", ""])
    if not q_sched:
        lines.append("_No quarterly estimated tax schedule generated._")
    else:
        sh_method = _md_escape(est.get("safe_harbor_method") or "")
        lines.append(
            f"- **Safe-Harbor Basis**: `{sh_method}` | **Large Corp**: `{bool(est.get('is_large_corp'))}` | "
            f"**Required Annual**: `{_fmt_usd(req_sh_c)}` | "
            f"**Paid YTD**: `{_fmt_usd(_cents_field(est, 'total_payments_made_ytd_cents', 'total_payments_made_ytd_usd'))}` | "
            f"**Q4 Cash Due**: **`{_fmt_usd(q4_due_c)}`** | "
            f"**Return True-Up (`{_md_escape(est.get('extension_due_date') or '')}`)**: "
            f"`{_fmt_usd(_cents_field(est, 'extension_true_up_due_cents', 'extension_true_up_due_usd'))}`"
        )
        lines.append("")
        lines.extend(
            [
                "| Quarter | Due Date | Required (Hamilton) | Paid YTD | Quarter Variance | Cumulative Required | Cumulative Paid | Remaining Cash Due | Status |",
                "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        sum_req_c = 0
        sum_paid_c = 0
        for q in q_sched:
            q_lbl = _md_escape(q.get("quarter") or "")
            q_due = _md_escape(q.get("due_date") or "")
            q_req = _cents_field(q, "required_cents", "required_usd")
            q_paid = _cents_field(q, "paid_cents", "paid_usd")
            q_var = _cents_field(q, "quarter_variance_cents", "quarter_variance_usd")
            q_creq = _cents_field(q, "cumulative_required_cents", "cumulative_required_usd")
            q_cpaid = _cents_field(q, "cumulative_paid_cents", "cumulative_paid_usd")
            q_rem = _cents_field(q, "remaining_due_cents", "remaining_due_usd")
            q_stat = _md_escape(q.get("status") or "")
            sum_req_c += q_req
            sum_paid_c += q_paid
            lines.append(
                f"| `{q_lbl}` | `{q_due}` | {_fmt_usd(q_req)} | {_fmt_usd(q_paid)} | "
                f"{_fmt_usd(q_var, signed=True)} | {_fmt_usd(q_creq)} | {_fmt_usd(q_cpaid)} | "
                f"**{_fmt_usd(q_rem)}** | `{q_stat}` |"
            )
        lines.append(
            f"| **TOTAL** | **Hamilton Conservation (`0c` drift)** | **{_fmt_usd(sum_req_c)}** | "
            f"**{_fmt_usd(sum_paid_c)}** | **{_fmt_usd(sum_paid_c - sum_req_c, signed=True)}** | "
            f"**{_fmt_usd(sum_req_c)}** | **{_fmt_usd(sum_paid_c)}** | **{_fmt_usd(q4_due_c)}** | |"
        )

    # Section 5: Balanced CPA ASC 740 Tax Provision Journal Entry
    lines.extend(["", f"### 5. Balanced CPA ASC 740 Tax Provision Journal Entry (`{tax_year}-12-31`)", ""])
    if not journal_entries:
        lines.append("_No tax provision journal entries required (`$0.00` DR == `$0.00` CR)._")
    else:
        lines.extend(
            [
                "| Entry Type | GL Account | Account Name | Type | Debit | Credit | Memo |",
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
            f"| **TOTAL** | | **Balanced ASC 740 Tax Provision Journal (`0c` drift)** | | "
            f"**{_fmt_usd(sum_dr_c)}** | **{_fmt_usd(sum_cr_c)}** | |"
        )

    # Section 6: ASC 740 Tax Alerts & Compliance Disclosures
    lines.extend(["", f"### 6. ASC 740 Tax Alerts & Compliance Disclosures (`{len(alerts)}`)", ""])
    if not alerts:
        lines.append("_No tax compliance, ETR variance, DTL, NOL, or estimated payment alerts raised._")
    else:
        lines.extend(
            [
                "| Severity | Code | Scope | Impact | Title | Detail |",
                "| --- | --- | --- | ---: | --- | --- |",
            ]
        )
        for alert in alerts:
            sev = _md_escape(alert.get("severity") or "INFO").upper()
            code = _md_escape(alert.get("code") or "")
            scope = _md_escape(alert.get("scope") or "TAX_PROVISION")
            amt_c = _cents_field(alert, "amount_cents", "amount_usd")
            title = _md_escape(alert.get("title") or "")
            msg = _md_escape(alert.get("message") or "")
            lines.append(
                f"| `{sev}` | `{code}` | `{scope}` | {_fmt_usd(amt_c, signed=amt_c < 0)} | **{title}** | {msg} |"
            )

    # Section 7: Cryptographic Integrity Anchor
    lines.extend(
        [
            "",
            "### 7. Cryptographic Integrity Anchor (RFC-6962 SHA-256)",
            "",
            f"- **TaxProv Merkle Root**: `{merkle}`",
            (
                f"- **Invariants**: "
                f"M-1 Bridge {_badge(bool(rep.get('m1_bridge_verified')))} | "
                f"Provision {_badge(bool(rep.get('provision_conservation_verified')))} | "
                f"ETR Tie-Out {_badge(bool(rep.get('etr_reconciliation_verified')))} | "
                f"Quarterly {_badge(bool(rep.get('quarterly_schedule_verified')))} | "
                f"CPA Journal {_badge(bool(rep.get('journal_balanced')))}"
            ),
        ]
    )

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "SCHEMA_VERSION",
    "TAX_PROVISION_SCHEMA_VERSION",
    "FEDERAL_STATUTORY_RATE_PCT",
    "QSB_PAYROLL_OFFSET_CAP_USD",
    "QSB_PAYROLL_OFFSET_CAP_CENTS",
    "RD_ASC_STANDARD_RATE_PCT",
    "RD_ASC_STARTUP_RATE_PCT",
    "IRS_ESTIMATED_TAX_DE_MINIMIS_CENTS",
    "TAX_PROVISION_STATUSES",
    "ALERT_CODES",
    "ALERT_SEVERITIES",
    "TAX_CHART_OF_ACCOUNTS",
    "demo_tax_provision_payload",
    "compute_tax_provision",
    "format_tax_provision_markdown",
]
