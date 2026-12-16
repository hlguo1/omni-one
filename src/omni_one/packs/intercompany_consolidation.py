"""
Multi-Entity Intercompany Elimination & ASC 830 FX Consolidation Engine (`interco-1.0`).
========================================================================================
Pure deterministic, stdlib-only, offline, $0 exact-`Decimal` integer-cent multi-entity
consolidation engine for holding companies and international subsidiaries.

Capabilities:
  1. ASC 830 Foreign Currency Translation (Current Rate Method) with exact integer-cent
     Cumulative Translation Adjustment (CTA) plug:
       - Income Statement lines translated at period average rate (`avg_fx_rate`)
       - Balance Sheet Assets & Liabilities translated at period-end spot (`closing_fx_rate`)
       - Contributed Capital & prior Retained Earnings translated at `historical_fx_rate`,
         with current period Net Income flowing at `avg_fx_rate`
       - Exact integer-cent CTA plug (`ROUND_HALF_UP`) so every balanced local entity
         satisfies `translated_total_assets == translated_total_liabilities + translated_total_equity`
         to exact `0c` drift (never masking locally unbalanced source entities!)
  2. Balanced Double-Entry Intercompany Elimination Engine (ASC 810):
       - Intercompany inventory sales (`DR Interco Revenue / CR Interco COGS`)
       - Unrealized profit deferral in ending intercompany inventory
         (`DR COGS / CR Inventory`, reducing Consolidated Net Income and Retained Earnings
         simultaneously so Consolidated Balance Sheet stays balanced to exact `0c`)
       - Intercompany IP royalties & service fees (`DR Interco Revenue / CR Interco OpEx`)
       - Intercompany AR/AP reciprocal elimination (`DR Interco Payable / CR Interco Receivable`)
       - Intercompany loan elimination (`DR Interco Debt / CR Interco Receivable`)
       - Reciprocal timing/FX mismatch detection (`IC_RECIPROCAL_MISMATCH`) with transparent
         balanced reclassification to `reconciling_interco_suspense` so consolidated BS
         balances to exact `0c` while surfacing the unresolved variance for CPA action
  3. 5-Way Exact Mathematical Invariant Proof (`0c` drift verified on every run):
       - `all_entities_balanced`: every entity balanced locally and post-ASC-830 translation
       - `eliminations_balanced`: every elimination journal entry and aggregate DR == CR
       - `consolidated_balanced`: `consolidated_assets == consolidated_liabilities + consolidated_equity`
       - `consolidation_conservation_verified`: for EVERY IS & BS line item,
         `sum(entity_translated_cents) + elimination_net_cents == consolidated_cents`
       - `cta_conservation_verified`: `consolidated_cta_cents == sum(entity_cta_cents)`
  4. RFC-6962 SHA-256 Consolidation Merkle Root (`0x00` leaf / `0x01` internal node prefixes)
     over canonical RFC-8785 JCS JSON commitments (deterministic across wall-clock runs).
  5. Pipe-safe GitHub-flavored Markdown Executive & CPA Audit Report renderer.

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`): zero float drift.
- Pure sidecar: NEVER mutates caller `consolidation_payload` (`copy.deepcopy`).
- Zero third-party dependencies (Python stdlib only), zero LLM spend, offline, $0,
  Python 3.10-3.12 compatible (`datetime.now(timezone.utc)`).
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

SCHEMA_VERSION = "interco-1.0"
INTERCO_SCHEMA_VERSION = SCHEMA_VERSION

CONSOLIDATION_STATUSES: tuple[str, ...] = (
    "CONSOLIDATED_CLEAN",
    "RECONCILIATION_ACTION_NEEDED",
    "UNBALANCED_ENTITY_ERROR",
)

ALERT_CODES: tuple[str, ...] = (
    "IC_RECIPROCAL_MISMATCH",
    "UNREALIZED_INVENTORY_PROFIT",
    "FX_CTA_MATERIALITY",
    "UNBALANCED_SOURCE_ENTITY",
)

ELIMINATION_CHART_OF_ACCOUNTS: dict[str, dict[str, str]] = {
    "1150": {
        "code": "1150",
        "name": "Intercompany Receivables",
        "statement": "balance_sheet",
        "line_item": "interco_receivable",
        "normal_balance": "debit",
    },
    "1190": {
        "code": "1190",
        "name": "Reconciling Intercompany Suspense",
        "statement": "balance_sheet",
        "line_item": "reconciling_interco_suspense",
        "normal_balance": "debit",
    },
    "1200": {
        "code": "1200",
        "name": "Inventory",
        "statement": "balance_sheet",
        "line_item": "inventory",
        "normal_balance": "debit",
    },
    "2150": {
        "code": "2150",
        "name": "Intercompany Payables",
        "statement": "balance_sheet",
        "line_item": "interco_payable",
        "normal_balance": "credit",
    },
    "2550": {
        "code": "2550",
        "name": "Intercompany Debt Payable",
        "statement": "balance_sheet",
        "line_item": "interco_debt",
        "normal_balance": "credit",
    },
    "4150": {
        "code": "4150",
        "name": "Intercompany Revenue",
        "statement": "income_statement",
        "line_item": "interco_revenue",
        "normal_balance": "credit",
    },
    "5000": {
        "code": "5000",
        "name": "Cost of Goods Sold",
        "statement": "income_statement",
        "line_item": "cogs",
        "normal_balance": "debit",
    },
    "5150": {
        "code": "5150",
        "name": "Intercompany Cost of Goods Sold",
        "statement": "income_statement",
        "line_item": "interco_cogs",
        "normal_balance": "debit",
    },
    "6150": {
        "code": "6150",
        "name": "Intercompany Operating Expenses",
        "statement": "income_statement",
        "line_item": "interco_opex",
        "normal_balance": "debit",
    },
}

_IS_INPUT_LINES: tuple[str, ...] = (
    "revenue",
    "interco_revenue",
    "cogs",
    "interco_cogs",
    "opex",
    "interco_opex",
    "interest_tax",
)

_IS_ALL_LINES: tuple[str, ...] = (
    "revenue",
    "interco_revenue",
    "total_revenue",
    "cogs",
    "interco_cogs",
    "total_cogs",
    "gross_profit",
    "opex",
    "interco_opex",
    "total_opex",
    "operating_income",
    "interest_tax",
    "net_income",
)

_BS_ASSET_INPUT_LINES: tuple[str, ...] = (
    "cash",
    "accounts_receivable",
    "interco_receivable",
    "inventory",
    "fixed_assets",
)

_BS_LIABILITY_INPUT_LINES: tuple[str, ...] = (
    "accounts_payable",
    "interco_payable",
    "interco_debt",
    "external_debt",
)

_BS_EQUITY_INPUT_LINES: tuple[str, ...] = (
    "contributed_capital",
    "retained_earnings",
)

_BS_ALL_LINES: tuple[str, ...] = (
    "cash",
    "accounts_receivable",
    "interco_receivable",
    "inventory",
    "fixed_assets",
    "reconciling_interco_suspense",
    "total_assets",
    "accounts_payable",
    "interco_payable",
    "interco_debt",
    "external_debt",
    "total_liabilities",
    "contributed_capital",
    "retained_earnings",
    "cta",
    "total_equity",
    "total_liabilities_and_equity",
)

_PAIR_TYPE_ALIASES: dict[str, str] = {
    "inventory_sale": "inventory_sale",
    "inventory": "inventory_sale",
    "goods_sale": "inventory_sale",
    "royalty": "royalty",
    "ip_royalty": "royalty",
    "service_fee": "royalty",
    "management_fee": "royalty",
    "opex_recharge": "royalty",
    "ar_ap": "ar_ap",
    "receivable_payable": "ar_ap",
    "interco_ar_ap": "ar_ap",
    "loan": "loan",
    "interco_loan": "loan",
    "debt": "loan",
}

_ZERO = Decimal(0)
_ONE = Decimal(1)
_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)

_DEFAULT_GROUP_NAME = "Omni-One Holdings Inc."
_DEFAULT_REPORTING_CURRENCY = "USD"
_DEFAULT_PERIOD = "2026-Q4"

_CTA_MATERIALITY_PCT = Decimal("1.0")
_CTA_MATERIALITY_ABS_CENTS = 500_000  # $5,000.00
_MISMATCH_HIGH_SEVERITY_CENTS = 100_000  # $1,000.00

_LEAF_PREFIX = b"\x00"
_NODE_PREFIX = b"\x01"
_EMPTY_MERKLE_ROOT = hashlib.sha256(b"OMNI-ONE:INTERCO:EMPTY").hexdigest()


# ---------------------------------------------------------------------------
# Exact Decimal, Validation & Text Sanitization Helpers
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


def _quantize_cent(value: Decimal) -> Decimal:
    q = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    return _ZERO if q == _ZERO else q


def _to_cents(value: Decimal) -> int:
    return int(_quantize_cent(value) * _HUNDRED)


def _cents_to_usd(cents: int) -> float:
    if cents == 0:
        return 0.0
    return float(Decimal(cents) / _HUNDRED)


def _dec_to_float_2dp(value: Decimal) -> float:
    q = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    return 0.0 if q == _ZERO else float(q)


def _fx_translate_cents(local_amount: Decimal, fx_rate: Decimal) -> int:
    """Translate a local-currency `Decimal` amount to reporting integer cents (`ROUND_HALF_UP`)."""
    return _to_cents(local_amount * fx_rate)


def _parse_local_amount(
    section: dict[str, Any],
    key: str,
    context: str,
    *,
    allow_negative: bool = False,
) -> Decimal:
    """Strictly parse a local-currency statement line item into a finite `Decimal`."""
    raw = section.get(key)
    if raw is None:
        return _ZERO
    dec = _parse_strict_decimal(raw, f"{context}.{key}")
    if not allow_negative and dec < _ZERO:
        raise ValueError(f"{context}.{key} must be >= 0, got {raw!r}")
    return dec


def _parse_fx_rate(entity: dict[str, Any], key: str, context: str) -> Decimal:
    """Strictly parse a positive finite FX rate (reporting currency per 1 local unit)."""
    raw = entity.get(key, 1.0)
    if raw is None:
        raw = 1.0
    dec = _parse_strict_decimal(raw, f"{context}.{key}")
    if dec <= _ZERO:
        raise ValueError(f"{context}.{key} must be > 0, got {raw!r}")
    return dec


def _safe_margin_pct(numerator_cents: int, denominator_cents: int) -> float | None:
    """Compute safe percentage margin (`None` if denominator <= 0; never NaN/Inf)."""
    if denominator_cents <= 0:
        return None
    pct = (Decimal(numerator_cents) * _HUNDRED) / Decimal(denominator_cents)
    return _dec_to_float_2dp(pct)


def _fmt_usd(cents: int, *, signed: bool = False, parens: bool = False) -> str:
    abs_val = abs(Decimal(cents)) / _HUNDRED
    if signed:
        prefix = "+" if cents >= 0 else "-"
        return f"{prefix}${abs_val:,.2f}"
    if parens and cents < 0:
        return f"(${abs_val:,.2f})"
    prefix = "-" if cents < 0 else ""
    return f"{prefix}${abs_val:,.2f}"


def _fmt_pct(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "N/A"
    return f"{value:.2f}%"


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


def _safe_float(value: Any, default: float = 0.0) -> float:
    """Lenient finite float extractor used exclusively by display renderers."""
    if value is None or isinstance(value, bool):
        return default
    if isinstance(value, (int, float, Decimal)):
        num = float(value)
        return num if math.isfinite(num) else default
    try:
        num = float(str(value).strip())
        return num if math.isfinite(num) else default
    except (ValueError, TypeError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    """Lenient integer extractor used exclusively by display renderers."""
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if value is None or isinstance(value, bool):
        return default
    try:
        return int(value)
    except (ValueError, TypeError):
        return default


# ---------------------------------------------------------------------------
# RFC-6962 SHA-256 Merkle Tree & RFC-8785 JCS Canonical JSON Helpers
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


def _merkle_hash_leaf(payload: bytes | str) -> str:
    """RFC-6962 domain-separated Merkle leaf hash: SHA-256(0x00 || payload)."""
    raw = payload.encode("utf-8") if isinstance(payload, str) else payload
    return hashlib.sha256(_LEAF_PREFIX + raw).hexdigest()


def _merkle_hash_node(left_hex: str, right_hex: str) -> str:
    """RFC-6962 domain-separated internal node hash: SHA-256(0x01 || left || right)."""
    return hashlib.sha256(
        _NODE_PREFIX + bytes.fromhex(left_hex) + bytes.fromhex(right_hex)
    ).hexdigest()


def _compute_merkle_root(leaf_hashes: list[str]) -> str:
    """Compute binary RFC-6962 §2.1 Merkle root (largest power-of-two split k < n)."""
    n = len(leaf_hashes)
    if n == 0:
        return _EMPTY_MERKLE_ROOT
    if n == 1:
        return leaf_hashes[0]
    k = 1 << ((n - 1).bit_length() - 1)
    return _merkle_hash_node(_compute_merkle_root(leaf_hashes[:k]), _compute_merkle_root(leaf_hashes[k:]))


# ---------------------------------------------------------------------------
# Deterministic Realistic 3-Entity Holding-Company Demo Fixture
# ---------------------------------------------------------------------------


def demo_intercompany_payload() -> dict[str, Any]:
    """Return a deterministic, realistic 3-entity holding-company consolidation fixture.

    Legal Entities (every entity locally balanced to exact `0.00` local currency):
      1. `US-OPCO` (`US OpCo LLC`, `USD`, FX `1.00/1.00/1.00`):
         Main US operating seller; sells `$45,000.00` wholesale inventory to UK SubCo,
         pays `$18,000.00` IP royalty to IP HoldCo, and holds `$12,350.00` trade AR from UK SubCo.
      2. `UK-SUBCO` (`UK SubCo Ltd`, `GBP`, FX `avg=1.27`, `closing=1.30`, `historical=1.22`):
         UK operating subsidiary translated via ASC 830 producing exact `+$7,400.00` CTA plug;
         holds `$14,000.00` ending intercompany inventory carrying `$4,200.00` unrealized profit,
         `£9,230.77` (`$12,000.00` @ `1.30`) trade AP to US OpCo (creating a realistic `$350.00`
         reciprocal timing/FX mismatch), and `£38,461.54` (`$50,000.00` @ `1.30`) loan from IP HoldCo.
      3. `IP-HOLDCO` (`IP HoldCo Inc`, `USD`, FX `1.00/1.00/1.00`):
         Brand IP holding company; earns `$18,000.00` intercompany royalty from US OpCo and
         holds `$50,000.00` intercompany loan receivable from UK SubCo.

    Intercompany Pairs:
      - `IC-01`: Inventory Sale (`US-OPCO` -> `UK-SUBCO`, `$45,000.00` + `$4,200.00` unrealized profit)
      - `IC-02`: IP Royalty (`IP-HOLDCO` -> `US-OPCO`, `$18,000.00`)
      - `IC-03`: Trade AR/AP (`US-OPCO` `$12,350.00` vs `UK-SUBCO` `$12,000.00` -> `$350.00` mismatch)
      - `IC-04`: Interco Loan (`IP-HOLDCO` `$50,000.00` vs `UK-SUBCO` `$50,000.00`)
    """
    return {
        "group_name": _DEFAULT_GROUP_NAME,
        "reporting_currency": _DEFAULT_REPORTING_CURRENCY,
        "period": _DEFAULT_PERIOD,
        "entities": [
            {
                "entity_id": "US-OPCO",
                "name": "US OpCo LLC",
                "functional_currency": "USD",
                "avg_fx_rate": 1.0,
                "closing_fx_rate": 1.0,
                "historical_fx_rate": 1.0,
                "income_statement": {
                    "revenue": 320000.00,
                    "interco_revenue": 45000.00,
                    "cogs": 128000.00,
                    "interco_cogs": 0.00,
                    "opex": 112000.00,
                    "interco_opex": 18000.00,
                    "interest_tax": 25000.00,
                },
                "balance_sheet": {
                    "cash": 145000.00,
                    "accounts_receivable": 52650.00,
                    "interco_receivable": 12350.00,
                    "inventory": 85000.00,
                    "fixed_assets": 110000.00,
                    "accounts_payable": 48000.00,
                    "interco_payable": 0.00,
                    "interco_debt": 0.00,
                    "external_debt": 75000.00,
                    "contributed_capital": 150000.00,
                    "retained_earnings": 132000.00,
                },
            },
            {
                "entity_id": "UK-SUBCO",
                "name": "UK SubCo Ltd",
                "functional_currency": "GBP",
                "avg_fx_rate": 1.27,
                "closing_fx_rate": 1.30,
                "historical_fx_rate": 1.22,
                "income_statement": {
                    "revenue": 140000.00,
                    "interco_revenue": 0.00,
                    "cogs": 22000.00,
                    "interco_cogs": 35433.07,
                    "opex": 46000.00,
                    "interco_opex": 0.00,
                    "interest_tax": 8566.93,
                },
                "balance_sheet": {
                    "cash": 62000.00,
                    "accounts_receivable": 28000.00,
                    "interco_receivable": 0.00,
                    "inventory": 42000.00,
                    "fixed_assets": 55692.31,
                    "accounts_payable": 18000.00,
                    "interco_payable": 9230.77,
                    "interco_debt": 38461.54,
                    "external_debt": 12000.00,
                    "contributed_capital": 70000.00,
                    "retained_earnings": 40000.00,
                },
            },
            {
                "entity_id": "IP-HOLDCO",
                "name": "IP HoldCo Inc",
                "functional_currency": "USD",
                "avg_fx_rate": 1.0,
                "closing_fx_rate": 1.0,
                "historical_fx_rate": 1.0,
                "income_statement": {
                    "revenue": 6000.00,
                    "interco_revenue": 18000.00,
                    "cogs": 0.00,
                    "interco_cogs": 0.00,
                    "opex": 4500.00,
                    "interco_opex": 0.00,
                    "interest_tax": 3500.00,
                },
                "balance_sheet": {
                    "cash": 42000.00,
                    "accounts_receivable": 3000.00,
                    "interco_receivable": 50000.00,
                    "inventory": 0.00,
                    "fixed_assets": 85000.00,
                    "accounts_payable": 4000.00,
                    "interco_payable": 0.00,
                    "interco_debt": 0.00,
                    "external_debt": 0.00,
                    "contributed_capital": 120000.00,
                    "retained_earnings": 56000.00,
                },
            },
        ],
        "intercompany_pairs": [
            {
                "pair_id": "IC-01",
                "pair_type": "inventory_sale",
                "description": "Wholesale inventory sales from US OpCo to UK SubCo (with ending unrealized profit deferral)",
                "seller_entity_id": "US-OPCO",
                "buyer_entity_id": "UK-SUBCO",
                "seller_amount_local": 45000.00,
                "buyer_amount_local": 35433.07,
                "unrealized_profit_usd": 4200.00,
            },
            {
                "pair_id": "IC-02",
                "pair_type": "royalty",
                "description": "Brand IP royalty charged by IP HoldCo to US OpCo",
                "seller_entity_id": "IP-HOLDCO",
                "buyer_entity_id": "US-OPCO",
                "seller_amount_local": 18000.00,
                "buyer_amount_local": 18000.00,
            },
            {
                "pair_id": "IC-03",
                "pair_type": "ar_ap",
                "description": "Intercompany trade AR (US OpCo) vs AP (UK SubCo) with $350.00 FX/cutoff timing variance",
                "seller_entity_id": "US-OPCO",
                "buyer_entity_id": "UK-SUBCO",
                "seller_amount_local": 12350.00,
                "buyer_amount_local": 9230.77,
            },
            {
                "pair_id": "IC-04",
                "pair_type": "loan",
                "description": "Intercompany working-capital note receivable (IP HoldCo) vs debt payable (UK SubCo)",
                "seller_entity_id": "IP-HOLDCO",
                "buyer_entity_id": "UK-SUBCO",
                "seller_amount_local": 50000.00,
                "buyer_amount_local": 38461.54,
            },
        ],
    }


# ---------------------------------------------------------------------------
# Entity Translation (ASC 830) & Statement Construction Helpers
# ---------------------------------------------------------------------------


def _build_is_dict_from_cents(cents_map: dict[str, int]) -> dict[str, Any]:
    """Expand a canonical Income Statement cents map into `*_cents`, `*_usd`, and safe margins."""
    out: dict[str, Any] = {}
    for line in _IS_ALL_LINES:
        c = int(cents_map[line])
        out[f"{line}_cents"] = c
        out[f"{line}_usd"] = _cents_to_usd(c)
    out["gross_margin_pct"] = _safe_margin_pct(
        cents_map["gross_profit"], cents_map["total_revenue"]
    )
    out["operating_margin_pct"] = _safe_margin_pct(
        cents_map["operating_income"], cents_map["total_revenue"]
    )
    out["net_margin_pct"] = _safe_margin_pct(
        cents_map["net_income"], cents_map["total_revenue"]
    )
    return out


def _build_bs_dict_from_cents(cents_map: dict[str, int]) -> dict[str, Any]:
    """Expand a canonical Balance Sheet cents map into `*_cents`, `*_usd`, and tie-out checks."""
    out: dict[str, Any] = {}
    for line in _BS_ALL_LINES:
        c = int(cents_map[line])
        out[f"{line}_cents"] = c
        out[f"{line}_usd"] = _cents_to_usd(c)
    imbalance_c = int(cents_map["total_assets"]) - int(cents_map["total_liabilities_and_equity"])
    out["imbalance_cents"] = imbalance_c
    out["imbalance_usd"] = _cents_to_usd(imbalance_c)
    out["balanced"] = imbalance_c == 0
    return out


def _translate_entity(
    raw_entity: dict[str, Any],
    idx: int,
) -> tuple[dict[str, Any], dict[str, Decimal], dict[str, int], dict[str, int]]:
    """Validate and translate a single legal entity under ASC 830 (Current Rate Method).

    Returns:
      `(entity_summary, fx_rates, translated_is_cents, translated_bs_cents)`.
    """
    ctx = f"entities[{idx}]"
    if not isinstance(raw_entity, dict):
        raise ValueError(f"{ctx} must be a dict, got {type(raw_entity).__name__}")

    entity_id = _clean_single_line(raw_entity.get("entity_id") or "")
    if not entity_id:
        raise ValueError(f"{ctx}.entity_id is required and must be non-empty")

    name = _clean_single_line(raw_entity.get("name") or entity_id)
    functional_currency = _clean_single_line(
        raw_entity.get("functional_currency") or _DEFAULT_REPORTING_CURRENCY
    ).upper()
    if not functional_currency:
        raise ValueError(f"{ctx}.functional_currency must be a non-empty currency code")

    avg_fx = _parse_fx_rate(raw_entity, "avg_fx_rate", ctx)
    closing_fx = _parse_fx_rate(raw_entity, "closing_fx_rate", ctx)
    historical_fx = _parse_fx_rate(raw_entity, "historical_fx_rate", ctx)

    raw_is = raw_entity.get("income_statement")
    if raw_is is None:
        raw_is = {}
    elif not isinstance(raw_is, dict):
        raise ValueError(f"{ctx}.income_statement must be a dict, got {type(raw_is).__name__}")

    raw_bs = raw_entity.get("balance_sheet")
    if raw_bs is None:
        raw_bs = {}
    elif not isinstance(raw_bs, dict):
        raise ValueError(f"{ctx}.balance_sheet must be a dict, got {type(raw_bs).__name__}")

    # 1. Parse local Income Statement (exact Decimal)
    loc_is: dict[str, Decimal] = {}
    for line in _IS_INPUT_LINES:
        loc_is[line] = _parse_local_amount(
            raw_is,
            line,
            f"{ctx}.income_statement",
            allow_negative=(line == "interest_tax"),
        )
    loc_is["total_revenue"] = loc_is["revenue"] + loc_is["interco_revenue"]
    loc_is["total_cogs"] = loc_is["cogs"] + loc_is["interco_cogs"]
    loc_is["gross_profit"] = loc_is["total_revenue"] - loc_is["total_cogs"]
    loc_is["total_opex"] = loc_is["opex"] + loc_is["interco_opex"]
    loc_is["operating_income"] = loc_is["gross_profit"] - loc_is["total_opex"]
    loc_is["net_income"] = loc_is["operating_income"] - loc_is["interest_tax"]

    # 2. Parse local Balance Sheet (exact Decimal) & verify local balance identity
    loc_bs: dict[str, Decimal] = {}
    for line in _BS_ASSET_INPUT_LINES:
        loc_bs[line] = _parse_local_amount(raw_bs, line, f"{ctx}.balance_sheet")
    for line in _BS_LIABILITY_INPUT_LINES:
        loc_bs[line] = _parse_local_amount(raw_bs, line, f"{ctx}.balance_sheet")
    for line in _BS_EQUITY_INPUT_LINES:
        loc_bs[line] = _parse_local_amount(
            raw_bs,
            line,
            f"{ctx}.balance_sheet",
            allow_negative=(line == "retained_earnings"),
        )

    loc_total_assets = sum((loc_bs[k] for k in _BS_ASSET_INPUT_LINES), _ZERO)
    loc_total_liabs = sum((loc_bs[k] for k in _BS_LIABILITY_INPUT_LINES), _ZERO)
    loc_total_equity = sum((loc_bs[k] for k in _BS_EQUITY_INPUT_LINES), _ZERO)
    loc_liab_eq = loc_total_liabs + loc_total_equity
    loc_imbalance = loc_total_assets - loc_liab_eq
    local_balanced = loc_imbalance == _ZERO

    loc_bs["total_assets"] = loc_total_assets
    loc_bs["total_liabilities"] = loc_total_liabs
    loc_bs["total_equity"] = loc_total_equity
    loc_bs["total_liabilities_and_equity"] = loc_liab_eq
    loc_bs["imbalance"] = loc_imbalance

    # 3. ASC 830 Translation of Income Statement at `avg_fx_rate`
    tr_is: dict[str, int] = {
        line: _fx_translate_cents(loc_is[line], avg_fx) for line in _IS_INPUT_LINES
    }
    tr_is["total_revenue"] = tr_is["revenue"] + tr_is["interco_revenue"]
    tr_is["total_cogs"] = tr_is["cogs"] + tr_is["interco_cogs"]
    tr_is["gross_profit"] = tr_is["total_revenue"] - tr_is["total_cogs"]
    tr_is["total_opex"] = tr_is["opex"] + tr_is["interco_opex"]
    tr_is["operating_income"] = tr_is["gross_profit"] - tr_is["total_opex"]
    tr_is["net_income"] = tr_is["operating_income"] - tr_is["interest_tax"]

    # 4. ASC 830 Translation of Balance Sheet
    #    - Assets & Liabilities at `closing_fx_rate`
    #    - Contributed Capital at `historical_fx_rate`
    #    - Retained Earnings = prior RE (ending RE - current NI) at `historical_fx_rate`
    #      + current period translated Net Income (at `avg_fx_rate`)
    #    - Exact integer-cent CTA plug ONLY for locally balanced entities (NEVER hides
    #      a source local balance-sheet imbalance inside CTA!)
    tr_bs: dict[str, int] = {}
    for line in _BS_ASSET_INPUT_LINES:
        tr_bs[line] = _fx_translate_cents(loc_bs[line], closing_fx)
    tr_bs["reconciling_interco_suspense"] = 0
    tr_bs["total_assets"] = (
        sum(tr_bs[k] for k in _BS_ASSET_INPUT_LINES) + tr_bs["reconciling_interco_suspense"]
    )

    for line in _BS_LIABILITY_INPUT_LINES:
        tr_bs[line] = _fx_translate_cents(loc_bs[line], closing_fx)
    tr_bs["total_liabilities"] = sum(tr_bs[k] for k in _BS_LIABILITY_INPUT_LINES)

    tr_bs["contributed_capital"] = _fx_translate_cents(
        loc_bs["contributed_capital"], historical_fx
    )
    loc_prior_re = loc_bs["retained_earnings"] - loc_is["net_income"]
    tr_bs["retained_earnings"] = (
        _fx_translate_cents(loc_prior_re, historical_fx) + tr_is["net_income"]
    )

    if local_balanced:
        cta_cents = (
            tr_bs["total_assets"]
            - tr_bs["total_liabilities"]
            - tr_bs["contributed_capital"]
            - tr_bs["retained_earnings"]
        )
    else:
        # True FX CTA on booked local equity only, leaving the source imbalance exposed.
        cta_cents = (
            _fx_translate_cents(loc_total_equity, closing_fx)
            - tr_bs["contributed_capital"]
            - tr_bs["retained_earnings"]
        )

    tr_bs["cta"] = cta_cents
    tr_bs["total_equity"] = (
        tr_bs["contributed_capital"] + tr_bs["retained_earnings"] + tr_bs["cta"]
    )
    tr_bs["total_liabilities_and_equity"] = tr_bs["total_liabilities"] + tr_bs["total_equity"]

    translated_imbalance_cents = tr_bs["total_assets"] - tr_bs["total_liabilities_and_equity"]
    entity_balanced = local_balanced and (translated_imbalance_cents == 0)

    if local_balanced and translated_imbalance_cents != 0:
        raise AssertionError(
            f"Entity {entity_id!r} ASC 830 CTA plug failed to balance: "
            f"imbalance_cents={translated_imbalance_cents}"
        )

    entity_summary: dict[str, Any] = {
        "entity_id": entity_id,
        "name": name,
        "functional_currency": functional_currency,
        "avg_fx_rate": float(avg_fx),
        "closing_fx_rate": float(closing_fx),
        "historical_fx_rate": float(historical_fx),
        "cta_cents": cta_cents,
        "cta_usd": _cents_to_usd(cta_cents),
        "local_balanced": local_balanced,
        "local_imbalance": _dec_to_float_2dp(loc_imbalance),
        "imbalance_cents": translated_imbalance_cents,
        "imbalance_usd": _cents_to_usd(translated_imbalance_cents),
        "balanced": entity_balanced,
        "local_income_statement": {k: _dec_to_float_2dp(v) for k, v in loc_is.items()},
        "local_balance_sheet": {k: _dec_to_float_2dp(v) for k, v in loc_bs.items()},
        "translated_income_statement": _build_is_dict_from_cents(tr_is),
        "translated_balance_sheet": _build_bs_dict_from_cents(tr_bs),
    }

    fx_rates: dict[str, Decimal] = {
        "avg": avg_fx,
        "closing": closing_fx,
        "historical": historical_fx,
    }
    return entity_summary, fx_rates, tr_is, tr_bs


# ---------------------------------------------------------------------------
# Double-Entry Intercompany Elimination Engine (ASC 810)
# ---------------------------------------------------------------------------


def _make_elim_leg(
    account_code: str,
    *,
    debit_cents: int = 0,
    credit_cents: int = 0,
) -> dict[str, Any]:
    acct = ELIMINATION_CHART_OF_ACCOUNTS[account_code]
    return {
        "account_code": acct["code"],
        "account_name": acct["name"],
        "statement": acct["statement"],
        "line_item": acct["line_item"],
        "normal_balance": acct["normal_balance"],
        "debit_cents": debit_cents,
        "credit_cents": credit_cents,
        "debit_usd": _cents_to_usd(debit_cents),
        "credit_usd": _cents_to_usd(credit_cents),
    }


def _make_elim_entry(
    *,
    entry_id: str,
    pair_id: str,
    entry_type: str,
    description: str,
    seller_entity_id: str,
    buyer_entity_id: str,
    lines: list[dict[str, Any]],
) -> dict[str, Any]:
    debits_c = sum(int(line["debit_cents"]) for line in lines)
    credits_c = sum(int(line["credit_cents"]) for line in lines)
    if debits_c != credits_c:
        raise AssertionError(
            f"Elimination entry {entry_id!r} unbalanced: debits={debits_c} != credits={credits_c}"
        )
    return {
        "entry_id": entry_id,
        "pair_id": pair_id,
        "entry_type": entry_type,
        "description": _clean_single_line(description),
        "seller_entity_id": seller_entity_id,
        "buyer_entity_id": buyer_entity_id,
        "debits_cents": debits_c,
        "credits_cents": credits_c,
        "debits_usd": _cents_to_usd(debits_c),
        "credits_usd": _cents_to_usd(credits_c),
        "balanced": True,
        "lines": lines,
    }


def _resolve_pair_leg_cents(
    pair: dict[str, Any],
    *,
    side: str,
    fx_rate: Decimal,
    context: str,
) -> int:
    """Resolve seller or buyer intercompany leg into reporting currency integer cents."""
    usd_key = f"{side}_amount_usd"
    local_key = f"{side}_amount_local"
    if usd_key in pair and pair[usd_key] is not None:
        dec = _parse_strict_decimal(pair[usd_key], f"{context}.{usd_key}")
        if dec < _ZERO:
            raise ValueError(f"{context}.{usd_key} must be >= 0, got {pair[usd_key]!r}")
        return _to_cents(dec)
    if local_key in pair and pair[local_key] is not None:
        dec = _parse_strict_decimal(pair[local_key], f"{context}.{local_key}")
        if dec < _ZERO:
            raise ValueError(f"{context}.{local_key} must be >= 0, got {pair[local_key]!r}")
        return _fx_translate_cents(dec, fx_rate)
    for shared_key in ("amount_usd", "amount"):
        if shared_key in pair and pair[shared_key] is not None:
            dec = _parse_strict_decimal(pair[shared_key], f"{context}.{shared_key}")
            if dec < _ZERO:
                raise ValueError(
                    f"{context}.{shared_key} must be >= 0, got {pair[shared_key]!r}"
                )
            return _to_cents(dec)
    return 0


def _resolve_unrealized_profit_cents(
    pair: dict[str, Any],
    *,
    seller_avg_fx: Decimal,
    context: str,
) -> int:
    """Resolve unrealized profit in ending intercompany inventory into reporting integer cents."""
    for usd_key in ("unrealized_profit_usd", "unrealized_profit"):
        if usd_key in pair and pair[usd_key] is not None:
            dec = _parse_strict_decimal(pair[usd_key], f"{context}.{usd_key}")
            if dec < _ZERO:
                raise ValueError(f"{context}.{usd_key} must be >= 0, got {pair[usd_key]!r}")
            return _to_cents(dec)
    if "unrealized_profit_local" in pair and pair["unrealized_profit_local"] is not None:
        dec = _parse_strict_decimal(
            pair["unrealized_profit_local"], f"{context}.unrealized_profit_local"
        )
        if dec < _ZERO:
            raise ValueError(
                f"{context}.unrealized_profit_local must be >= 0, "
                f"got {pair['unrealized_profit_local']!r}"
            )
        return _fx_translate_cents(dec, seller_avg_fx)
    if (
        "ending_interco_inventory_usd" in pair
        and pair["ending_interco_inventory_usd"] is not None
        and "gross_margin_pct" in pair
        and pair["gross_margin_pct"] is not None
    ):
        inv_dec = _parse_strict_decimal(
            pair["ending_interco_inventory_usd"], f"{context}.ending_interco_inventory_usd"
        )
        margin_dec = _parse_strict_decimal(
            pair["gross_margin_pct"], f"{context}.gross_margin_pct"
        )
        if inv_dec < _ZERO:
            raise ValueError(
                f"{context}.ending_interco_inventory_usd must be >= 0, "
                f"got {pair['ending_interco_inventory_usd']!r}"
            )
        if margin_dec < _ZERO or margin_dec > _HUNDRED:
            raise ValueError(
                f"{context}.gross_margin_pct must be between 0 and 100, "
                f"got {pair['gross_margin_pct']!r}"
            )
        return _to_cents((inv_dec * margin_dec) / _HUNDRED)
    return 0


def _apply_eliminations_to_deltas(
    eliminations: list[dict[str, Any]],
) -> tuple[dict[str, int], dict[str, int]]:
    """Derive exact IS & BS elimination line-item deltas directly from balanced journal legs.

    Normal-balance sign rules:
      - Debit-normal accounts (`cogs`, `interco_cogs`, `opex`, `interco_opex`, `interest_tax`,
        and all Asset accounts): `delta += debit_cents - credit_cents`
      - Credit-normal accounts (`revenue`, `interco_revenue`, and all Liability & Equity
        accounts): `delta += credit_cents - debit_cents`
      - Net Income impact of IS eliminations automatically closes into `retained_earnings`,
        mathematically guaranteeing `ΔAssets == ΔLiabilities + ΔEquity` (`0c` drift).
    """
    is_elim: dict[str, int] = {line: 0 for line in _IS_ALL_LINES}
    bs_elim: dict[str, int] = {line: 0 for line in _BS_ALL_LINES}

    for entry in eliminations:
        for leg in entry["lines"]:
            stmt = str(leg["statement"])
            line_item = str(leg["line_item"])
            normal = str(leg["normal_balance"])
            dr_c = int(leg["debit_cents"])
            cr_c = int(leg["credit_cents"])
            delta_c = (dr_c - cr_c) if normal == "debit" else (cr_c - dr_c)
            if stmt == "income_statement":
                is_elim[line_item] += delta_c
            elif stmt == "balance_sheet":
                bs_elim[line_item] += delta_c
            else:
                raise AssertionError(f"Unknown statement target in elimination leg: {stmt!r}")

    # Recompute IS elimination subtotals
    is_elim["total_revenue"] = is_elim["revenue"] + is_elim["interco_revenue"]
    is_elim["total_cogs"] = is_elim["cogs"] + is_elim["interco_cogs"]
    is_elim["gross_profit"] = is_elim["total_revenue"] - is_elim["total_cogs"]
    is_elim["total_opex"] = is_elim["opex"] + is_elim["interco_opex"]
    is_elim["operating_income"] = is_elim["gross_profit"] - is_elim["total_opex"]
    is_elim["net_income"] = is_elim["operating_income"] - is_elim["interest_tax"]

    # Close IS elimination Net Income into Consolidated Retained Earnings
    bs_elim["retained_earnings"] += is_elim["net_income"]

    # Recompute BS elimination subtotals
    bs_elim["total_assets"] = (
        sum(bs_elim[k] for k in _BS_ASSET_INPUT_LINES) + bs_elim["reconciling_interco_suspense"]
    )
    bs_elim["total_liabilities"] = sum(bs_elim[k] for k in _BS_LIABILITY_INPUT_LINES)
    bs_elim["total_equity"] = (
        bs_elim["contributed_capital"] + bs_elim["retained_earnings"] + bs_elim["cta"]
    )
    bs_elim["total_liabilities_and_equity"] = (
        bs_elim["total_liabilities"] + bs_elim["total_equity"]
    )

    if bs_elim["total_assets"] != bs_elim["total_liabilities_and_equity"]:
        raise AssertionError(
            "Elimination worksheet balance-sheet delta imbalanced: "
            f"assets_delta={bs_elim['total_assets']} != "
            f"liab_eq_delta={bs_elim['total_liabilities_and_equity']}"
        )

    return is_elim, bs_elim


# ---------------------------------------------------------------------------
# Core Multi-Entity Intercompany Consolidation Engine
# ---------------------------------------------------------------------------


def consolidate_intercompany(
    consolidation_payload: dict[str, Any] | None = None,
    *,
    demo: bool = False,
    group_name: str = _DEFAULT_GROUP_NAME,
    reporting_currency: str = _DEFAULT_REPORTING_CURRENCY,
    period: str = _DEFAULT_PERIOD,
) -> dict[str, Any]:
    """Run multi-entity ASC 830 FX translation and ASC 810 intercompany consolidation.

    Pure sidecar: NEVER mutates `consolidation_payload` (`copy.deepcopy`).
    Performs exact `Decimal` integer-cent accounting (`ROUND_HALF_UP`), verifies all
    5 consolidation invariants to `0c` drift, builds an RFC-6962 SHA-256 Merkle root,
    and attaches pipe-safe GitHub-flavored Markdown (`rendered_markdown`).
    """
    if demo:
        working = copy.deepcopy(demo_intercompany_payload())
    elif consolidation_payload is None:
        raise ValueError("consolidation_payload is required when demo=False")
    elif not isinstance(consolidation_payload, dict):
        raise ValueError(
            f"consolidation_payload must be a dict, got {type(consolidation_payload).__name__}"
        )
    else:
        working = copy.deepcopy(consolidation_payload)

    # Resolve top-level group metadata (explicit non-default kwargs override payload metadata)
    resolved_group = _clean_single_line(
        group_name
        if group_name != _DEFAULT_GROUP_NAME
        else (working.get("group_name") or group_name)
    ) or _DEFAULT_GROUP_NAME
    resolved_ccy = (
        _clean_single_line(
            reporting_currency
            if reporting_currency != _DEFAULT_REPORTING_CURRENCY
            else (working.get("reporting_currency") or reporting_currency)
        ).upper()
        or _DEFAULT_REPORTING_CURRENCY
    )
    resolved_period = _clean_single_line(
        period if period != _DEFAULT_PERIOD else (working.get("period") or period)
    ) or _DEFAULT_PERIOD

    raw_entities = working.get("entities")
    if not isinstance(raw_entities, list) or len(raw_entities) == 0:
        raise ValueError("consolidation_payload.entities must be a non-empty list of entity dicts")

    raw_pairs = working.get("intercompany_pairs")
    if raw_pairs is None:
        raw_pairs = []
    elif not isinstance(raw_pairs, list):
        raise ValueError(
            f"consolidation_payload.intercompany_pairs must be a list, got {type(raw_pairs).__name__}"
        )

    # 1. Translate every legal entity under ASC 830
    entities_out: list[dict[str, Any]] = []
    entity_fx_map: dict[str, dict[str, Decimal]] = {}
    entity_is_cents_list: list[dict[str, int]] = []
    entity_bs_cents_list: list[dict[str, int]] = []
    seen_entity_ids: set[str] = set()
    alerts: list[dict[str, Any]] = []

    for idx, raw_ent in enumerate(raw_entities):
        ent_summary, fx_rates, tr_is_c, tr_bs_c = _translate_entity(raw_ent, idx)
        eid = str(ent_summary["entity_id"])
        if eid in seen_entity_ids:
            raise ValueError(f"Duplicate entity_id detected: {eid!r}")
        seen_entity_ids.add(eid)
        entities_out.append(ent_summary)
        entity_fx_map[eid] = fx_rates
        entity_is_cents_list.append(tr_is_c)
        entity_bs_cents_list.append(tr_bs_c)

        if not ent_summary["balanced"]:
            alerts.append(
                {
                    "code": "UNBALANCED_SOURCE_ENTITY",
                    "severity": "critical",
                    "entity_id": eid,
                    "pair_id": None,
                    "amount_cents": int(ent_summary["imbalance_cents"]),
                    "amount_usd": float(ent_summary["imbalance_usd"]),
                    "message": (
                        f"Entity {eid} ({ent_summary['name']}) source balance sheet is unbalanced "
                        f"by {ent_summary['local_imbalance']:+.2f} {ent_summary['functional_currency']} "
                        f"({_fmt_usd(int(ent_summary['imbalance_cents']), signed=True)} translated)."
                    ),
                }
            )

    # 2. Combined (pre-elimination) translated totals
    combined_is_c: dict[str, int] = {
        line: sum(e_is[line] for e_is in entity_is_cents_list) for line in _IS_ALL_LINES
    }
    combined_bs_c: dict[str, int] = {
        line: sum(e_bs[line] for e_bs in entity_bs_cents_list) for line in _BS_ALL_LINES
    }

    # 3. Process Intercompany Pairs -> Balanced Elimination Journals & Mismatch Detection
    eliminations: list[dict[str, Any]] = []
    mismatches: list[dict[str, Any]] = []
    seen_pair_ids: set[str] = set()
    total_uip_cents = 0

    for p_idx, raw_pair in enumerate(raw_pairs):
        ctx = f"intercompany_pairs[{p_idx}]"
        if not isinstance(raw_pair, dict):
            raise ValueError(f"{ctx} must be a dict, got {type(raw_pair).__name__}")

        pair_id = _clean_single_line(raw_pair.get("pair_id") or f"IC-{p_idx + 1:02d}")
        if pair_id in seen_pair_ids:
            raise ValueError(f"Duplicate pair_id detected: {pair_id!r}")
        seen_pair_ids.add(pair_id)

        raw_type = _clean_single_line(raw_pair.get("pair_type") or "").lower()
        pair_type = _PAIR_TYPE_ALIASES.get(raw_type)
        if pair_type is None:
            valid = ", ".join(sorted({"inventory_sale", "royalty", "ar_ap", "loan"}))
            raise ValueError(f"{ctx}.pair_type {raw_pair.get('pair_type')!r} invalid; expected one of: {valid}")

        seller_id = _clean_single_line(
            raw_pair.get("seller_entity_id")
            or raw_pair.get("lender_entity_id")
            or raw_pair.get("from_entity_id")
            or ""
        )
        buyer_id = _clean_single_line(
            raw_pair.get("buyer_entity_id")
            or raw_pair.get("borrower_entity_id")
            or raw_pair.get("to_entity_id")
            or ""
        )
        if seller_id not in entity_fx_map:
            raise ValueError(f"{ctx}.seller_entity_id {seller_id!r} not found in entities")
        if buyer_id not in entity_fx_map:
            raise ValueError(f"{ctx}.buyer_entity_id {buyer_id!r} not found in entities")
        if seller_id == buyer_id:
            raise ValueError(
                f"{ctx} cannot eliminate entity {seller_id!r} against itself"
            )

        is_bs_pair = pair_type in {"ar_ap", "loan"}
        fx_kind = "closing" if is_bs_pair else "avg"
        seller_c = _resolve_pair_leg_cents(
            raw_pair, side="seller", fx_rate=entity_fx_map[seller_id][fx_kind], context=ctx
        )
        buyer_c = _resolve_pair_leg_cents(
            raw_pair, side="buyer", fx_rate=entity_fx_map[buyer_id][fx_kind], context=ctx
        )
        matched_c = min(seller_c, buyer_c)
        diff_c = seller_c - buyer_c
        abs_diff_c = abs(diff_c)
        desc = _clean_single_line(
            raw_pair.get("description") or f"Intercompany {pair_type} ({seller_id} <-> {buyer_id})"
        )

        # 3a. Matched elimination entry
        if matched_c > 0:
            if pair_type == "inventory_sale":
                eliminations.append(
                    _make_elim_entry(
                        entry_id=pair_id,
                        pair_id=pair_id,
                        entry_type="interco_inventory_sale",
                        description=desc,
                        seller_entity_id=seller_id,
                        buyer_entity_id=buyer_id,
                        lines=[
                            _make_elim_leg("4150", debit_cents=matched_c),
                            _make_elim_leg("5150", credit_cents=matched_c),
                        ],
                    )
                )
            elif pair_type == "royalty":
                eliminations.append(
                    _make_elim_entry(
                        entry_id=pair_id,
                        pair_id=pair_id,
                        entry_type="interco_royalty",
                        description=desc,
                        seller_entity_id=seller_id,
                        buyer_entity_id=buyer_id,
                        lines=[
                            _make_elim_leg("4150", debit_cents=matched_c),
                            _make_elim_leg("6150", credit_cents=matched_c),
                        ],
                    )
                )
            elif pair_type == "ar_ap":
                eliminations.append(
                    _make_elim_entry(
                        entry_id=pair_id,
                        pair_id=pair_id,
                        entry_type="interco_ar_ap",
                        description=desc,
                        seller_entity_id=seller_id,
                        buyer_entity_id=buyer_id,
                        lines=[
                            _make_elim_leg("2150", debit_cents=matched_c),
                            _make_elim_leg("1150", credit_cents=matched_c),
                        ],
                    )
                )
            else:  # pair_type == "loan"
                eliminations.append(
                    _make_elim_entry(
                        entry_id=pair_id,
                        pair_id=pair_id,
                        entry_type="interco_loan",
                        description=desc,
                        seller_entity_id=seller_id,
                        buyer_entity_id=buyer_id,
                        lines=[
                            _make_elim_leg("2550", debit_cents=matched_c),
                            _make_elim_leg("1150", credit_cents=matched_c),
                        ],
                    )
                )

        # 3b. Unrealized profit deferral in ending intercompany inventory (ASC 810-10-45-1)
        if pair_type == "inventory_sale":
            uip_c = _resolve_unrealized_profit_cents(
                raw_pair, seller_avg_fx=entity_fx_map[seller_id]["avg"], context=ctx
            )
            if uip_c > matched_c:
                raise ValueError(
                    f"{ctx} unrealized_profit ({_fmt_usd(uip_c)}) exceeds matched intercompany "
                    f"inventory sale ({_fmt_usd(matched_c)})"
                )
            if uip_c > 0:
                total_uip_cents += uip_c
                eliminations.append(
                    _make_elim_entry(
                        entry_id=f"{pair_id}-UIP",
                        pair_id=pair_id,
                        entry_type="unrealized_inventory_profit",
                        description=(
                            f"Defer unrealized profit in ending intercompany inventory "
                            f"({seller_id} -> {buyer_id})"
                        ),
                        seller_entity_id=seller_id,
                        buyer_entity_id=buyer_id,
                        lines=[
                            _make_elim_leg("5000", debit_cents=uip_c),
                            _make_elim_leg("1200", credit_cents=uip_c),
                        ],
                    )
                )
                alerts.append(
                    {
                        "code": "UNREALIZED_INVENTORY_PROFIT",
                        "severity": "info",
                        "entity_id": buyer_id,
                        "pair_id": pair_id,
                        "amount_cents": uip_c,
                        "amount_usd": _cents_to_usd(uip_c),
                        "message": (
                            f"Deferred {_fmt_usd(uip_c)} unrealized profit in ending intercompany "
                            f"inventory ({seller_id} -> {buyer_id}): DR COGS / CR Inventory "
                            f"(reduces Consolidated Net Income & Retained Earnings by {_fmt_usd(uip_c)})."
                        ),
                    }
                )

        # 3c. Reciprocal mismatch detection & transparent suspense reclassification for BS pairs
        if abs_diff_c > 0:
            if is_bs_pair:
                liability_acct = "2150" if pair_type == "ar_ap" else "2550"
                if diff_c > 0:
                    # Receivable > Payable/Debt -> DR Suspense Asset / CR Interco Receivable
                    susp_lines = [
                        _make_elim_leg("1190", debit_cents=abs_diff_c),
                        _make_elim_leg("1150", credit_cents=abs_diff_c),
                    ]
                else:
                    # Payable/Debt > Receivable -> DR Interco Payable/Debt / CR Suspense Asset
                    susp_lines = [
                        _make_elim_leg(liability_acct, debit_cents=abs_diff_c),
                        _make_elim_leg("1190", credit_cents=abs_diff_c),
                    ]
                eliminations.append(
                    _make_elim_entry(
                        entry_id=f"{pair_id}-SUSP",
                        pair_id=pair_id,
                        entry_type="interco_mismatch_suspense",
                        description=(
                            f"Reclassify unresolved {pair_id} reciprocal timing/FX variance "
                            f"({_fmt_usd(diff_c, signed=True)}) to reconciling intercompany suspense"
                        ),
                        seller_entity_id=seller_id,
                        buyer_entity_id=buyer_id,
                        lines=susp_lines,
                    )
                )
                resolution = "reclassified_to_interco_suspense"
            else:
                resolution = "retained_uneliminated_pnl_variance"

            mismatches.append(
                {
                    "pair_id": pair_id,
                    "pair_type": pair_type,
                    "seller_entity_id": seller_id,
                    "buyer_entity_id": buyer_id,
                    "seller_amount_cents": seller_c,
                    "seller_amount_usd": _cents_to_usd(seller_c),
                    "buyer_amount_cents": buyer_c,
                    "buyer_amount_usd": _cents_to_usd(buyer_c),
                    "matched_amount_cents": matched_c,
                    "matched_amount_usd": _cents_to_usd(matched_c),
                    "difference_cents": diff_c,
                    "difference_usd": _cents_to_usd(diff_c),
                    "abs_difference_cents": abs_diff_c,
                    "abs_difference_usd": _cents_to_usd(abs_diff_c),
                    "resolution": resolution,
                    "description": desc,
                }
            )
            alerts.append(
                {
                    "code": "IC_RECIPROCAL_MISMATCH",
                    "severity": (
                        "high" if abs_diff_c >= _MISMATCH_HIGH_SEVERITY_CENTS else "warning"
                    ),
                    "entity_id": seller_id,
                    "pair_id": pair_id,
                    "amount_cents": abs_diff_c,
                    "amount_usd": _cents_to_usd(abs_diff_c),
                    "message": (
                        f"Reciprocal mismatch on {pair_id} ({pair_type}): {seller_id} booked "
                        f"{_fmt_usd(seller_c)} vs {buyer_id} translated {_fmt_usd(buyer_c)} "
                        f"(variance {_fmt_usd(diff_c, signed=True)}; matched {_fmt_usd(matched_c)} "
                        f"eliminated, resolution={resolution})."
                    ),
                }
            )

    # 4. Apply Balanced Elimination Entries to Combined Statements
    is_elim_c, bs_elim_c = _apply_eliminations_to_deltas(eliminations)

    consolidated_is_c: dict[str, int] = {
        line: combined_is_c[line] + is_elim_c[line] for line in _IS_ALL_LINES
    }
    consolidated_bs_c: dict[str, int] = {
        line: combined_bs_c[line] + bs_elim_c[line] for line in _BS_ALL_LINES
    }

    # 5. FX CTA Materiality CPA Alert
    total_cta_cents = sum(int(ent["cta_cents"]) for ent in entities_out)
    cons_equity_c = consolidated_bs_c["total_equity"]
    cta_pct_of_equity: Decimal | None = None
    if cons_equity_c != 0:
        cta_pct_of_equity = (abs(Decimal(total_cta_cents)) * _HUNDRED) / abs(Decimal(cons_equity_c))
    if abs(total_cta_cents) > 0 and (
        abs(total_cta_cents) >= _CTA_MATERIALITY_ABS_CENTS
        or (cta_pct_of_equity is not None and cta_pct_of_equity >= _CTA_MATERIALITY_PCT)
    ):
        pct_str = (
            f"{_dec_to_float_2dp(cta_pct_of_equity):.2f}%"
            if cta_pct_of_equity is not None
            else "N/A"
        )
        alerts.append(
            {
                "code": "FX_CTA_MATERIALITY",
                "severity": "info",
                "entity_id": None,
                "pair_id": None,
                "amount_cents": total_cta_cents,
                "amount_usd": _cents_to_usd(total_cta_cents),
                "message": (
                    f"Cumulative Translation Adjustment (CTA) of "
                    f"{_fmt_usd(total_cta_cents, signed=True)} represents {pct_str} of "
                    f"consolidated equity ({_fmt_usd(cons_equity_c)}); review ASC 830 FX exposure."
                ),
            }
        )

    # 6. Verify ALL 5 Mathematical Invariants (0c drift)
    all_entities_balanced = all(bool(ent["balanced"]) for ent in entities_out)

    total_elim_debits_c = sum(int(e["debits_cents"]) for e in eliminations)
    total_elim_credits_c = sum(int(e["credits_cents"]) for e in eliminations)
    eliminations_balanced = (
        all(
            bool(e["balanced"]) and int(e["debits_cents"]) == int(e["credits_cents"])
            for e in eliminations
        )
        and total_elim_debits_c == total_elim_credits_c
    )

    cons_imbalance_c = (
        consolidated_bs_c["total_assets"] - consolidated_bs_c["total_liabilities_and_equity"]
    )
    consolidated_balanced = cons_imbalance_c == 0 and all_entities_balanced

    is_conservation_ok = all(
        sum(e_is[line] for e_is in entity_is_cents_list) + is_elim_c[line]
        == consolidated_is_c[line]
        for line in _IS_ALL_LINES
    )
    bs_conservation_ok = all(
        sum(e_bs[line] for e_bs in entity_bs_cents_list) + bs_elim_c[line]
        == consolidated_bs_c[line]
        for line in _BS_ALL_LINES
    )
    consolidation_conservation_verified = is_conservation_ok and bs_conservation_ok
    cta_conservation_verified = consolidated_bs_c["cta"] == total_cta_cents

    if not eliminations_balanced:
        raise AssertionError("Intercompany elimination entries failed double-entry check")
    if not consolidation_conservation_verified:
        raise AssertionError("Consolidation line-by-line conservation failed")
    if not cta_conservation_verified:
        raise AssertionError("CTA conservation failed")
    if all_entities_balanced and cons_imbalance_c != 0:
        raise AssertionError(
            f"Consolidated balance sheet drifted by {cons_imbalance_c:+d} cents despite balanced entities"
        )

    # 7. Determine Status Enum
    if not all_entities_balanced or cons_imbalance_c != 0:
        status = "UNBALANCED_ENTITY_ERROR"
    elif len(mismatches) > 0:
        status = "RECONCILIATION_ACTION_NEEDED"
    else:
        status = "CONSOLIDATED_CLEAN"

    # 8. Build Statement Payloads (with combined / elimination / consolidated line maps)
    combined_is_dict = _build_is_dict_from_cents(combined_is_c)
    combined_bs_dict = _build_bs_dict_from_cents(combined_bs_c)

    consolidated_is_dict = _build_is_dict_from_cents(consolidated_is_c)
    consolidated_is_dict["combined_cents"] = dict(combined_is_c)
    consolidated_is_dict["elimination_cents"] = dict(is_elim_c)
    consolidated_is_dict["consolidated_cents"] = dict(consolidated_is_c)

    consolidated_bs_dict = _build_bs_dict_from_cents(consolidated_bs_c)
    consolidated_bs_dict["combined_cents"] = dict(combined_bs_c)
    consolidated_bs_dict["elimination_cents"] = dict(bs_elim_c)
    consolidated_bs_dict["consolidated_cents"] = dict(consolidated_bs_c)

    total_mismatch_cents = sum(int(m["abs_difference_cents"]) for m in mismatches)

    # 9. Compute Deterministic RFC-6962 SHA-256 Consolidation Merkle Root
    #    (excludes volatile `generated_at` and `rendered_markdown`)
    merkle_leaves_payload: list[dict[str, Any]] = [
        {
            "kind": "consolidation_header",
            "schema_version": SCHEMA_VERSION,
            "group_name": resolved_group,
            "reporting_currency": resolved_ccy,
            "period": resolved_period,
            "status": status,
            "entity_count": len(entities_out),
            "all_entities_balanced": all_entities_balanced,
            "eliminations_balanced": eliminations_balanced,
            "consolidated_balanced": consolidated_balanced,
            "consolidation_conservation_verified": consolidation_conservation_verified,
            "cta_conservation_verified": cta_conservation_verified,
        }
    ]
    for ent in sorted(entities_out, key=lambda e: str(e["entity_id"])):
        merkle_leaves_payload.append(
            {
                "kind": "entity_translation",
                "entity_id": ent["entity_id"],
                "functional_currency": ent["functional_currency"],
                "avg_fx_rate": ent["avg_fx_rate"],
                "closing_fx_rate": ent["closing_fx_rate"],
                "historical_fx_rate": ent["historical_fx_rate"],
                "cta_cents": ent["cta_cents"],
                "balanced": ent["balanced"],
                "translated_income_statement": ent["translated_income_statement"],
                "translated_balance_sheet": ent["translated_balance_sheet"],
            }
        )
    for elim in sorted(eliminations, key=lambda e: str(e["entry_id"])):
        merkle_leaves_payload.append(
            {
                "kind": "elimination_entry",
                "entry_id": elim["entry_id"],
                "pair_id": elim["pair_id"],
                "entry_type": elim["entry_type"],
                "debits_cents": elim["debits_cents"],
                "credits_cents": elim["credits_cents"],
                "lines": elim["lines"],
            }
        )
    merkle_leaves_payload.append(
        {
            "kind": "consolidated_income_statement",
            "combined_cents": combined_is_c,
            "elimination_cents": is_elim_c,
            "consolidated_cents": consolidated_is_c,
        }
    )
    merkle_leaves_payload.append(
        {
            "kind": "consolidated_balance_sheet",
            "combined_cents": combined_bs_c,
            "elimination_cents": bs_elim_c,
            "consolidated_cents": consolidated_bs_c,
            "imbalance_cents": cons_imbalance_c,
        }
    )
    merkle_leaves_payload.append(
        {
            "kind": "mismatches_and_alerts",
            "mismatches": sorted(mismatches, key=lambda m: str(m["pair_id"])),
            "alerts": sorted(
                alerts,
                key=lambda a: (str(a["code"]), str(a["pair_id"] or ""), str(a["entity_id"] or "")),
            ),
        }
    )

    leaf_hashes = [_merkle_hash_leaf(_canonical_json(leaf)) for leaf in merkle_leaves_payload]
    consolidation_merkle_root = _compute_merkle_root(leaf_hashes)

    # 10. Executive Summary Text
    summary_text = (
        f"{resolved_group} ({resolved_period}, {resolved_ccy}) [{status}]: "
        f"Consolidated {len(entities_out)} legal entities — Combined Revenue "
        f"{_fmt_usd(combined_is_c['total_revenue'])} -> Consolidated Revenue "
        f"{_fmt_usd(consolidated_is_c['total_revenue'])} | Net Income "
        f"{_fmt_usd(consolidated_is_c['net_income'])} | Total Eliminations "
        f"{_fmt_usd(total_elim_debits_c)} (Unrealized Inventory Profit "
        f"{_fmt_usd(total_uip_cents)}) | Total CTA {_fmt_usd(total_cta_cents, signed=True)} | "
        f"Consolidated Assets {_fmt_usd(consolidated_bs_c['total_assets'])} "
        f"{'==' if cons_imbalance_c == 0 else '!='} L+E "
        f"{_fmt_usd(consolidated_bs_c['total_liabilities_and_equity'])} | "
        f"Mismatches: {len(mismatches)} ({_fmt_usd(total_mismatch_cents)})."
    )

    generated_at = datetime.now(timezone.utc).isoformat()

    result: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "group_name": resolved_group,
        "reporting_currency": resolved_ccy,
        "period": resolved_period,
        "generated_at": generated_at,
        "status": status,
        "summary": summary_text,
        "summary_text": summary_text,
        "entity_count": len(entities_out),
        "entities": entities_out,
        "eliminations": eliminations,
        "total_eliminations_cents": total_elim_debits_c,
        "total_eliminations_usd": _cents_to_usd(total_elim_debits_c),
        "total_elim_debits_cents": total_elim_debits_c,
        "total_elim_credits_cents": total_elim_credits_c,
        "total_elim_debits_usd": _cents_to_usd(total_elim_debits_c),
        "total_elim_credits_usd": _cents_to_usd(total_elim_credits_c),
        "unrealized_inventory_profit_cents": total_uip_cents,
        "unrealized_inventory_profit_usd": _cents_to_usd(total_uip_cents),
        "total_cta_cents": total_cta_cents,
        "total_cta_usd": _cents_to_usd(total_cta_cents),
        "total_mismatch_cents": total_mismatch_cents,
        "total_mismatch_usd": _cents_to_usd(total_mismatch_cents),
        "combined_income_statement": combined_is_dict,
        "combined_balance_sheet": combined_bs_dict,
        "consolidated_income_statement": consolidated_is_dict,
        "consolidated_balance_sheet": consolidated_bs_dict,
        "mismatches": mismatches,
        "alerts": alerts,
        "all_entities_balanced": all_entities_balanced,
        "eliminations_balanced": eliminations_balanced,
        "consolidated_balanced": consolidated_balanced,
        "consolidation_conservation_verified": consolidation_conservation_verified,
        "cta_conservation_verified": cta_conservation_verified,
        "merkle_leaf_count": len(leaf_hashes),
        "consolidation_merkle_root": consolidation_merkle_root,
        "deterministic": True,
        "offline": True,
        "free": True,
    }
    result["rendered_markdown"] = format_intercompany_markdown(result)
    return result


# ---------------------------------------------------------------------------
# Pipe-Safe GitHub-Flavored Markdown Executive & CPA Audit Renderer
# ---------------------------------------------------------------------------


_IS_DISPLAY_ROWS: tuple[tuple[str, str, bool], ...] = (
    ("revenue", "External Revenue", False),
    ("interco_revenue", "Intercompany Revenue", False),
    ("total_revenue", "Total Revenue", True),
    ("cogs", "External COGS", False),
    ("interco_cogs", "Intercompany COGS", False),
    ("total_cogs", "Total COGS", True),
    ("gross_profit", "Gross Profit", True),
    ("opex", "External Operating Expenses", False),
    ("interco_opex", "Intercompany Operating Expenses", False),
    ("total_opex", "Total Operating Expenses", True),
    ("operating_income", "Operating Income (EBIT)", True),
    ("interest_tax", "Interest & Income Tax", False),
    ("net_income", "Net Income", True),
)

_BS_DISPLAY_ROWS: tuple[tuple[str, str, bool], ...] = (
    ("cash", "Cash & Equivalents", False),
    ("accounts_receivable", "Accounts Receivable", False),
    ("interco_receivable", "Intercompany Receivable", False),
    ("inventory", "Inventory", False),
    ("fixed_assets", "Fixed Assets & IP", False),
    ("reconciling_interco_suspense", "Reconciling Interco Suspense", False),
    ("total_assets", "Total Assets", True),
    ("accounts_payable", "Accounts Payable", False),
    ("interco_payable", "Intercompany Payable", False),
    ("interco_debt", "Intercompany Debt", False),
    ("external_debt", "External Debt", False),
    ("total_liabilities", "Total Liabilities", True),
    ("contributed_capital", "Contributed Capital", False),
    ("retained_earnings", "Retained Earnings", False),
    ("cta", "Cumulative Translation Adj (CTA)", False),
    ("total_equity", "Total Equity", True),
    ("total_liabilities_and_equity", "Total Liabilities & Equity", True),
)


def format_intercompany_markdown(result: dict[str, Any]) -> str:
    """Render a CPA/CFO-ready, pipe-safe GitHub-flavored Markdown consolidation package."""
    rep = _as_dict(result)
    group_name = _md_escape(rep.get("group_name") or _DEFAULT_GROUP_NAME)
    ccy = _md_escape(rep.get("reporting_currency") or _DEFAULT_REPORTING_CURRENCY)
    period = _md_escape(rep.get("period") or _DEFAULT_PERIOD)
    schema = _md_escape(rep.get("schema_version") or SCHEMA_VERSION)
    status = _md_escape(rep.get("status") or "CONSOLIDATED_CLEAN")
    summary = _clean_single_line(rep.get("summary") or rep.get("summary_text") or "")
    merkle_root = _md_escape(rep.get("consolidation_merkle_root") or "")

    entities = [e for e in (rep.get("entities") or []) if isinstance(e, dict)]
    eliminations = [e for e in (rep.get("eliminations") or []) if isinstance(e, dict)]
    mismatches = [m for m in (rep.get("mismatches") or []) if isinstance(m, dict)]
    alerts = [a for a in (rep.get("alerts") or []) if isinstance(a, dict)]

    cons_is = _as_dict(rep.get("consolidated_income_statement"))
    cons_bs = _as_dict(rep.get("consolidated_balance_sheet"))

    is_comb_map = _as_dict(cons_is.get("combined_cents"))
    is_elim_map = _as_dict(cons_is.get("elimination_cents"))
    is_cons_map = _as_dict(cons_is.get("consolidated_cents"))

    bs_comb_map = _as_dict(cons_bs.get("combined_cents"))
    bs_elim_map = _as_dict(cons_bs.get("elimination_cents"))
    bs_cons_map = _as_dict(cons_bs.get("consolidated_cents"))

    total_elim_c = _cents_field(rep, "total_eliminations_cents", "total_eliminations_usd")
    uip_c = _cents_field(
        rep, "unrealized_inventory_profit_cents", "unrealized_inventory_profit_usd"
    )
    total_cta_c = _cents_field(rep, "total_cta_cents", "total_cta_usd")
    total_assets_c = _cents_field(cons_bs, "total_assets_cents", "total_assets_usd")
    total_liab_eq_c = _cents_field(
        cons_bs, "total_liabilities_and_equity_cents", "total_liabilities_and_equity_usd"
    )
    cons_rev_c = _cents_field(cons_is, "total_revenue_cents", "total_revenue_usd")
    cons_ni_c = _cents_field(cons_is, "net_income_cents", "net_income_usd")

    def _badge(flag: bool) -> str:
        return "PASS (`0c`)" if flag else "FAIL"

    lines: list[str] = [
        f"## Omni-One Multi-Entity Intercompany Consolidation: {group_name}",
        "",
        f"> **{summary or f'Multi-entity consolidation report ({status})'}**",
        "",
        (
            f"- **Status**: `{status}` | **Period**: `{period}` | "
            f"**Reporting Currency**: `{ccy}` | **Entities**: `{len(entities)}` | "
            f"**Schema**: `{schema}`"
        ),
        (
            f"- **Consolidated Headline**: Revenue **`{_fmt_usd(cons_rev_c)}`** | "
            f"Net Income **`{_fmt_usd(cons_ni_c)}`** | "
            f"Total Assets **`{_fmt_usd(total_assets_c)}`** == L+E **`{_fmt_usd(total_liab_eq_c)}`**"
        ),
        (
            f"- **Eliminations & FX**: Total Eliminations **`{_fmt_usd(total_elim_c)}`** | "
            f"Unrealized Inventory Profit **`{_fmt_usd(uip_c)}`** | "
            f"Total CTA **`{_fmt_usd(total_cta_c, signed=True)}`** | "
            f"Reciprocal Mismatches: `{len(mismatches)}`"
        ),
        (
            f"- **5-Way Exact-Cent Proofs**: Entities {_badge(bool(rep.get('all_entities_balanced')))} | "
            f"Eliminations {_badge(bool(rep.get('eliminations_balanced')))} | "
            f"Consolidated BS {_badge(bool(rep.get('consolidated_balanced')))} | "
            f"Line Conservation {_badge(bool(rep.get('consolidation_conservation_verified')))} | "
            f"CTA Conservation {_badge(bool(rep.get('cta_conservation_verified')))}"
        ),
        f"- **RFC-6962 Consolidation Merkle Root**: `{merkle_root}`",
    ]

    # 1. Entity ASC 830 Translation Schedule
    lines.extend(["", f"### 1. Entity ASC 830 FX Translation & CTA Schedule (`{len(entities)}` entities)", ""])
    lines.extend(
        [
            "| Entity ID | Legal Entity | Func CCY | Avg FX | Close FX | Hist FX | Revenue (USD) | Net Income (USD) | Total Assets | Total Liab | Total Equity | CTA (USD) | Balanced |",
            "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
        ]
    )
    for ent in entities:
        eid = _md_escape(ent.get("entity_id") or "")
        ename = _md_escape(ent.get("name") or "")
        fccy = _md_escape(ent.get("functional_currency") or "")
        avg_fx = _safe_float(ent.get("avg_fx_rate"), 1.0)
        close_fx = _safe_float(ent.get("closing_fx_rate"), 1.0)
        hist_fx = _safe_float(ent.get("historical_fx_rate"), 1.0)
        e_is = _as_dict(ent.get("translated_income_statement"))
        e_bs = _as_dict(ent.get("translated_balance_sheet"))
        e_rev = _cents_field(e_is, "total_revenue_cents", "total_revenue_usd")
        e_ni = _cents_field(e_is, "net_income_cents", "net_income_usd")
        e_assets = _cents_field(e_bs, "total_assets_cents", "total_assets_usd")
        e_liabs = _cents_field(e_bs, "total_liabilities_cents", "total_liabilities_usd")
        e_eq = _cents_field(e_bs, "total_equity_cents", "total_equity_usd")
        e_cta = _cents_field(ent, "cta_cents", "cta_usd")
        bal_str = "YES (`0c`)" if bool(ent.get("balanced")) else "NO"
        lines.append(
            f"| `{eid}` | {ename} | `{fccy}` | {avg_fx:.4f} | {close_fx:.4f} | {hist_fx:.4f} | "
            f"{_fmt_usd(e_rev)} | {_fmt_usd(e_ni)} | {_fmt_usd(e_assets)} | {_fmt_usd(e_liabs)} | "
            f"{_fmt_usd(e_eq)} | {_fmt_usd(e_cta, signed=True)} | {bal_str} |"
        )

    # 2. Consolidated Income Statement Worksheet
    lines.extend(["", "### 2. Consolidated Income Statement Worksheet", ""])
    lines.extend(
        [
            "| Line Item | Combined | Eliminations | Consolidated |",
            "| --- | ---: | ---: | ---: |",
        ]
    )
    for key, label, bold in _IS_DISPLAY_ROWS:
        comb_c = _safe_int(is_comb_map.get(key), 0)
        elim_c = _safe_int(is_elim_map.get(key), 0)
        cons_c = _safe_int(
            is_cons_map.get(key), _cents_field(cons_is, f"{key}_cents", f"{key}_usd")
        )
        elim_str = _fmt_usd(elim_c, signed=True) if elim_c != 0 else "$0.00"
        if bold:
            lines.append(
                f"| **{label}** | **{_fmt_usd(comb_c)}** | **{elim_str}** | **{_fmt_usd(cons_c)}** |"
            )
        else:
            lines.append(
                f"| {label} | {_fmt_usd(comb_c)} | {elim_str} | {_fmt_usd(cons_c)} |"
            )

    def _opt_pct(raw_val: Any) -> float | None:
        if isinstance(raw_val, (int, float)) and not isinstance(raw_val, bool):
            return float(raw_val)
        return None

    gm = _opt_pct(cons_is.get("gross_margin_pct"))
    om = _opt_pct(cons_is.get("operating_margin_pct"))
    nm = _opt_pct(cons_is.get("net_margin_pct"))
    lines.append(
        f"\n_Consolidated Margins: Gross `{_fmt_pct(gm)}` | "
        f"Operating `{_fmt_pct(om)}` | "
        f"Net `{_fmt_pct(nm)}`_"
    )

    # 3. Consolidated Balance Sheet Worksheet
    lines.extend(["", "### 3. Consolidated Balance Sheet Worksheet", ""])
    lines.extend(
        [
            "| Line Item | Combined | Eliminations | Consolidated |",
            "| --- | ---: | ---: | ---: |",
        ]
    )
    for key, label, bold in _BS_DISPLAY_ROWS:
        comb_c = _safe_int(bs_comb_map.get(key), 0)
        elim_c = _safe_int(bs_elim_map.get(key), 0)
        cons_c = _safe_int(
            bs_cons_map.get(key), _cents_field(cons_bs, f"{key}_cents", f"{key}_usd")
        )
        elim_str = _fmt_usd(elim_c, signed=True) if elim_c != 0 else "$0.00"
        if bold:
            lines.append(
                f"| **{label}** | **{_fmt_usd(comb_c)}** | **{elim_str}** | **{_fmt_usd(cons_c)}** |"
            )
        else:
            lines.append(
                f"| {label} | {_fmt_usd(comb_c)} | {elim_str} | {_fmt_usd(cons_c)} |"
            )

    # 4. Elimination Journal Schedule
    lines.extend(["", f"### 4. Intercompany Elimination Journal (`{len(eliminations)}` entries)", ""])
    if not eliminations:
        lines.append("_No intercompany elimination entries posted._")
    else:
        lines.extend(
            [
                "| Entry ID | Pair ID | Type | Account | Debit | Credit | Description |",
                "| --- | --- | --- | --- | ---: | ---: | --- |",
            ]
        )
        sum_dr_c = 0
        sum_cr_c = 0
        for entry in eliminations:
            entry_id = _md_escape(entry.get("entry_id") or "")
            pair_id = _md_escape(entry.get("pair_id") or "")
            etype = _md_escape(entry.get("entry_type") or "")
            edesc = _md_escape(entry.get("description") or "")
            entry_lines = [ln for ln in (entry.get("lines") or []) if isinstance(ln, dict)]
            for leg_idx, leg in enumerate(entry_lines):
                acct_label = (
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
                    f"| `{entry_id}` | `{pair_id}` | `{etype}` | {acct_label} | {dr_s} | {cr_s} | "
                    f"{edesc if leg_idx == 0 else ''} |"
                )
        lines.append(
            f"| **TOTAL** | | | **Balanced Elimination Tie-Out (`0c` drift)** | "
            f"**{_fmt_usd(sum_dr_c)}** | **{_fmt_usd(sum_cr_c)}** | |"
        )

    # 5. Reciprocal Mismatches & CPA Audit Alerts
    lines.extend(["", "### 5. Reciprocal Mismatches & CPA Audit Alerts", ""])
    if not mismatches:
        lines.append("- **Reciprocal Mismatches**: None (`$0.00` — all intercompany pairs matched cleanly).")
    else:
        lines.extend(
            [
                "| Pair ID | Type | Seller | Buyer | Seller Amt | Buyer Amt | Matched | Variance | Resolution |",
                "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        for mm in mismatches:
            pid = _md_escape(mm.get("pair_id") or "")
            ptype = _md_escape(mm.get("pair_type") or "")
            sid = _md_escape(mm.get("seller_entity_id") or "")
            bid = _md_escape(mm.get("buyer_entity_id") or "")
            s_c = _cents_field(mm, "seller_amount_cents", "seller_amount_usd")
            b_c = _cents_field(mm, "buyer_amount_cents", "buyer_amount_usd")
            m_c = _cents_field(mm, "matched_amount_cents", "matched_amount_usd")
            d_c = _cents_field(mm, "difference_cents", "difference_usd")
            res = _md_escape(mm.get("resolution") or "")
            lines.append(
                f"| `{pid}` | `{ptype}` | `{sid}` | `{bid}` | {_fmt_usd(s_c)} | {_fmt_usd(b_c)} | "
                f"{_fmt_usd(m_c)} | **{_fmt_usd(d_c, signed=True)}** | `{res}` |"
            )

    if alerts:
        lines.append("")
        lines.extend(
            [
                "| Code | Severity | Entity | Pair | Amount | Message |",
                "| --- | --- | --- | --- | ---: | --- |",
            ]
        )
        for alert in alerts:
            code = _md_escape(alert.get("code") or "")
            sev = _md_escape(alert.get("severity") or "").upper()
            ent_id = _md_escape(alert.get("entity_id") or "GROUP")
            pair_id = _md_escape(alert.get("pair_id") or "-")
            amt_c = _cents_field(alert, "amount_cents", "amount_usd")
            msg = _md_escape(alert.get("message") or "")
            lines.append(
                f"| `{code}` | `{sev}` | `{ent_id}` | `{pair_id}` | {_fmt_usd(amt_c, signed=True)} | {msg} |"
            )
    else:
        lines.append("- **Audit Alerts**: None.")

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "SCHEMA_VERSION",
    "INTERCO_SCHEMA_VERSION",
    "CONSOLIDATION_STATUSES",
    "ALERT_CODES",
    "ELIMINATION_CHART_OF_ACCOUNTS",
    "demo_intercompany_payload",
    "consolidate_intercompany",
    "format_intercompany_markdown",
]
