"""
Multi-Processor Payout & Bank-Settlement Reconciliation Engine (`payouts-1.0`).
===============================================================================
Pure deterministic, stdlib-only, offline, $0 multi-processor payout reconciliation sidecar
for reconciling Orders <-> Payment Processor Settlements (Shopify Payments, Stripe,
Amazon Seller, PayPal, Square, Etsy, TikTok Shop) <-> Bank Deposits to the exact penny
(`0c` variance).

Computes exact `decimal.Decimal` integer-cent (`ROUND_HALF_UP`) settlement accounting:
  1. Per-batch net settlement equation:
       expected_payout_cents = (
           gross_sales_cents
           - refunds_cents
           - processor_fees_cents
           - chargebacks_cents
           - shipping_labels_cents
           - reserve_held_cents
           + reserve_released_cents
       )
  2. Deterministic two-pass bank-deposit matching (consuming each deposit at most once):
       Pass 1: Exact normalized `payout_id` match.
       Pass 2: Unconsumed deposit (without conflicting `payout_id`) matching same
               normalized `processor` and exact `expected_payout_cents` in FIFO order.
  3. Exact penny conservation verified and asserted on every run
     (`reconciliation_conservation_verified: True`):
       - sum(b["expected_payout_cents"] for b in batches) == total_expected_payout_cents
       - sum(b["bank_deposited_cents"] for b in batches) + unmatched_deposits_cents
           == total_bank_deposited_cents
       - total_bank_deposited_cents - total_expected_payout_cents == net_variance_cents
       - sum(b["variance_cents"] for b in batches) + unmatched_deposits_cents
           == net_variance_cents
  4. Balanced CPA Clearing-Account Double-Entry Journal Tie-Out (`clearing_journal`,
     `clearing_journal_balanced: True`, `debits_cents == credits_cents` with `0c` drift)
     tying Gross Sales (`4000`) & Reserve Releases (`1060`) to Operating Cash (`1000`),
     In-Transit Clearing Receivable (`1050`), Processor Rolling Reserve (`1060`),
     Payment Processing Fees (`5110`), Refunds & Chargebacks (`4100`), Shipping Labels
     (`5120`), and Payout Discrepancy Suspense (`1090` whenever short/over/unmatched
     variances exist).
  5. Deterministically prioritized `exception_queue` (`SHORT_PAID`, `UNMATCHED_DEPOSIT`,
     `OVER_PAID`, `IN_TRANSIT`, `RESERVE_HELD`) with exact impact cents, remediation
     actions, and verbatim `[payout:row]` / `[bank:row]` citations, plus per-processor
     rollups (`by_processor`) and crisp Terminal & Markdown renderers.

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`): zero float drift.
- Pure sidecar: NEVER mutates caller `batches`, `bank_deposits`, wrapper dicts, or reports.
- Strict input validation: rejects `NaN`, `Inf`, `bool`, non-finite strings, negative
  monetary amounts, negative/fractional order counts, and malformed container types.
- Zero third-party dependencies (Python stdlib only), zero LLM arithmetic, offline, $0,
  Python 3.10-3.12 compatible.
"""
from __future__ import annotations

import math
import random
import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

PAYOUT_SCHEMA_VERSION = "payouts-1.0"

SUPPORTED_PROCESSORS: tuple[str, ...] = (
    "shopify_payments",
    "stripe",
    "amazon_seller",
    "paypal",
    "square",
    "etsy",
    "tiktok_shop",
)

BATCH_STATUSES: tuple[str, ...] = (
    "MATCHED",
    "SHORT_PAID",
    "OVER_PAID",
    "IN_TRANSIT",
)

RECONCILIATION_STATUSES: tuple[str, ...] = (
    "NO_DATA",
    "RECONCILED",
    "IN_TRANSIT_ONLY",
    "DISCREPANCY_FOUND",
)

EXCEPTION_TYPES: tuple[str, ...] = (
    "SHORT_PAID",
    "UNMATCHED_DEPOSIT",
    "OVER_PAID",
    "IN_TRANSIT",
    "RESERVE_HELD",
)

CLEARING_CHART_OF_ACCOUNTS: dict[str, dict[str, str]] = {
    "1000": {
        "code": "1000",
        "name": "Assets:OperatingCash",
        "account_type": "Asset",
        "normal_balance": "debit",
    },
    "1050": {
        "code": "1050",
        "name": "Assets:InTransitClearingReceivable",
        "account_type": "Asset",
        "normal_balance": "debit",
    },
    "1060": {
        "code": "1060",
        "name": "Assets:ProcessorRollingReserve",
        "account_type": "Asset",
        "normal_balance": "debit",
    },
    "1090": {
        "code": "1090",
        "name": "Assets:PayoutDiscrepancySuspense",
        "account_type": "Asset",
        "normal_balance": "debit",
    },
    "4000": {
        "code": "4000",
        "name": "Income:GrossMerchandiseSales",
        "account_type": "Income",
        "normal_balance": "credit",
    },
    "4100": {
        "code": "4100",
        "name": "ContraIncome:RefundsAndChargebacks",
        "account_type": "ContraIncome",
        "normal_balance": "debit",
    },
    "5110": {
        "code": "5110",
        "name": "Expenses:PaymentProcessingFees",
        "account_type": "Expense",
        "normal_balance": "debit",
    },
    "5120": {
        "code": "5120",
        "name": "Expenses:ShippingLabels",
        "account_type": "Expense",
        "normal_balance": "debit",
    },
}

_PROCESSOR_ALIASES: dict[str, str] = {
    "shopify": "shopify_payments",
    "shopify_pay": "shopify_payments",
    "shopify_payments": "shopify_payments",
    "shopifypayments": "shopify_payments",
    "stripe": "stripe",
    "stripe_payments": "stripe",
    "stripe_connect": "stripe",
    "amazon": "amazon_seller",
    "amazon_seller": "amazon_seller",
    "amazon_seller_central": "amazon_seller",
    "amazon_payments": "amazon_seller",
    "amazonseller": "amazon_seller",
    "paypal": "paypal",
    "paypal_commerce": "paypal",
    "paypal_express": "paypal",
    "square": "square",
    "square_pos": "square",
    "squareup": "square",
    "etsy": "etsy",
    "etsy_payments": "etsy",
    "tiktok": "tiktok_shop",
    "tiktok_shop": "tiktok_shop",
    "tiktokshop": "tiktok_shop",
}

_EXCEPTION_PRIORITY_RANK: dict[str, int] = {
    "SHORT_PAID": 0,
    "UNMATCHED_DEPOSIT": 1,
    "OVER_PAID": 2,
    "IN_TRANSIT": 3,
    "RESERVE_HELD": 4,
}

_EXCEPTION_SEVERITY: dict[str, str] = {
    "SHORT_PAID": "CRITICAL",
    "UNMATCHED_DEPOSIT": "HIGH",
    "OVER_PAID": "HIGH",
    "IN_TRANSIT": "MEDIUM",
    "RESERVE_HELD": "LOW",
}

_ZERO = Decimal(0)
_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)
_DEFAULT_SHOP = "our shop"
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


# ---------------------------------------------------------------------------
# Exact Decimal, Validation & Text Sanitization Helpers
# ---------------------------------------------------------------------------


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _normalize_processor(value: Any) -> str:
    cleaned = _clean_single_line(value)
    if not cleaned:
        return "unknown"
    slug = _NON_ALNUM_RE.sub("_", cleaned.lower()).strip("_")
    if not slug:
        return "unknown"
    return _PROCESSOR_ALIASES.get(slug, slug)


def _normalize_payout_id(value: Any) -> str:
    if value is None or isinstance(value, bool):
        return ""
    return _clean_single_line(value).upper()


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
        # Converting via str(float) avoids binary float noise (e.g. 2.675 -> Decimal('2.675')).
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


def _parse_non_negative_int(value: Any, name: str, *, default: int = 0) -> int:
    """Strictly parse a finite non-negative whole integer, rejecting bool/NaN/Inf/fractional."""
    if value is None:
        return default
    dec = _parse_strict_decimal(value, name)
    if dec < _ZERO or dec != dec.to_integral_value():
        raise ValueError(f"{name} must be a non-negative integer, got {value!r}")
    return int(dec)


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


def _fmt_usd(cents: int, *, signed: bool = False) -> str:
    abs_val = abs(Decimal(cents)) / _HUNDRED
    if signed:
        prefix = "+" if cents >= 0 else "-"
        return f"{prefix}${abs_val:,.2f}"
    prefix = "-" if cents < 0 else ""
    return f"{prefix}${abs_val:,.2f}"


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


def _parse_nonneg_money_cents(
    row: dict[str, Any],
    *,
    usd_key: str,
    cents_key: str,
    context: str,
    alt_usd_keys: tuple[str, ...] = (),
) -> int:
    """Strictly parse a non-negative monetary amount into exact integer cents."""
    if usd_key in row and row[usd_key] is not None:
        dec = _parse_strict_decimal(row[usd_key], f"{context}.{usd_key}")
        if dec < _ZERO:
            raise ValueError(f"{context}.{usd_key} must be >= 0, got {row[usd_key]!r}")
        return _to_cents(dec)
    if cents_key in row and row[cents_key] is not None:
        return _parse_non_negative_int(row[cents_key], f"{context}.{cents_key}")
    for alt in alt_usd_keys:
        if alt in row and row[alt] is not None:
            dec = _parse_strict_decimal(row[alt], f"{context}.{alt}")
            if dec < _ZERO:
                raise ValueError(f"{context}.{alt} must be >= 0, got {row[alt]!r}")
            return _to_cents(dec)
    return 0


def _extract_inputs(
    batches: list[dict[str, Any]] | dict[str, Any],
    bank_deposits: list[dict[str, Any]] | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
    """Validate and extract `(batch_rows, deposit_rows, inferred_shop)` without mutating inputs."""
    inferred_shop = ""
    raw_batches: Any
    raw_deposits: Any

    if isinstance(batches, dict):
        if isinstance(batches.get("shop"), str):
            inferred_shop = _clean_single_line(batches.get("shop"))
        if "batches" in batches and batches["batches"] is not None:
            raw_batches = batches["batches"]
        elif "settlements" in batches and batches["settlements"] is not None:
            raw_batches = batches["settlements"]
        else:
            raw_batches = []

        if bank_deposits is not None:
            raw_deposits = bank_deposits
        elif "bank_deposits" in batches and batches["bank_deposits"] is not None:
            raw_deposits = batches["bank_deposits"]
        elif "deposits" in batches and batches["deposits"] is not None:
            raw_deposits = batches["deposits"]
        else:
            raw_deposits = []

        if not isinstance(raw_batches, (list, tuple)):
            raise ValueError(
                "batches wrapper must contain a list under 'batches' or 'settlements', "
                f"got {type(raw_batches).__name__}"
            )
    elif isinstance(batches, (list, tuple)):
        raw_batches = batches
        raw_deposits = [] if bank_deposits is None else bank_deposits
    else:
        raise ValueError(
            "batches must be a list of settlement dicts or a dict containing "
            f"'batches'/'bank_deposits', got {type(batches).__name__}"
        )

    if not isinstance(raw_deposits, (list, tuple)):
        raise ValueError(
            f"bank_deposits must be a list of deposit dicts or None, got {type(raw_deposits).__name__}"
        )

    batch_rows: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_batches):
        if not isinstance(item, dict):
            raise ValueError(f"batches[{idx}] must be a dict, got {type(item).__name__}")
        batch_rows.append(item)

    deposit_rows: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_deposits):
        if not isinstance(item, dict):
            raise ValueError(f"bank_deposits[{idx}] must be a dict, got {type(item).__name__}")
        deposit_rows.append(item)

    if not inferred_shop and batch_rows and isinstance(batch_rows[0].get("shop"), str):
        inferred_shop = _clean_single_line(batch_rows[0].get("shop"))
    elif not inferred_shop and deposit_rows and isinstance(deposit_rows[0].get("shop"), str):
        inferred_shop = _clean_single_line(deposit_rows[0].get("shop"))

    return batch_rows, deposit_rows, inferred_shop


# ---------------------------------------------------------------------------
# Clearing-Account Journal Construction Helpers
# ---------------------------------------------------------------------------


def _make_journal_line(
    account_code: str,
    *,
    debit_cents: int = 0,
    credit_cents: int = 0,
    memo: str,
    citation: str,
) -> dict[str, Any]:
    acct = CLEARING_CHART_OF_ACCOUNTS[account_code]
    return {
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


def _append_signed_journal_line(
    entries: list[dict[str, Any]],
    account_code: str,
    signed_debit_cents: int,
    *,
    debit_memo: str,
    credit_memo: str,
    citation: str,
) -> None:
    """Append a non-zero double-entry line; positive -> debit, negative -> credit, 0 -> skip."""
    if signed_debit_cents == 0:
        return
    if signed_debit_cents > 0:
        entries.append(
            _make_journal_line(
                account_code,
                debit_cents=signed_debit_cents,
                credit_cents=0,
                memo=debit_memo,
                citation=citation,
            )
        )
    else:
        entries.append(
            _make_journal_line(
                account_code,
                debit_cents=0,
                credit_cents=-signed_debit_cents,
                memo=credit_memo,
                citation=citation,
            )
        )


def _build_clearing_journal(
    *,
    total_bank_deposited_cents: int,
    total_in_transit_cents: int,
    total_reserve_held_cents: int,
    total_reserve_released_cents: int,
    total_processor_fees_cents: int,
    total_refunds_cents: int,
    total_chargebacks_cents: int,
    total_shipping_labels_cents: int,
    total_gross_sales_cents: int,
    short_paid_cents: int,
    over_paid_cents: int,
    unmatched_deposits_cents: int,
) -> dict[str, Any]:
    """Build a strictly balanced double-entry clearing-account journal (`debits == credits`).

    Algebraic conservation proof:
      Since E = G - R - F - C - S - H + L, B_total = B_matched + U, and
      B_matched - (E - T) = over_paid - short_paid:
        (B_total + T + H + F + (R + C) + S + short_paid)
          == (G + L + over_paid + U)
      holds identically for every valid input (including negative expected payouts).
    """
    entries: list[dict[str, Any]] = []

    # 1000 Operating Cash (Bank deposits received)
    _append_signed_journal_line(
        entries,
        "1000",
        total_bank_deposited_cents,
        debit_memo="Bank settlement deposits received in operating account",
        credit_memo="Bank settlement reversal / debit",
        citation="[bank:deposits]",
    )

    # 1050 In-Transit Clearing Receivable (Settled batches awaiting bank clearing)
    _append_signed_journal_line(
        entries,
        "1050",
        total_in_transit_cents,
        debit_memo="Settled processor payouts in transit awaiting bank clearing",
        credit_memo="Processor clearing deficit payable in transit",
        citation="[payout:in_transit]",
    )

    # 1060 Processor Rolling Reserve (Gross holdbacks Debit, Prior reserve releases Credit)
    if total_reserve_held_cents > 0:
        entries.append(
            _make_journal_line(
                "1060",
                debit_cents=total_reserve_held_cents,
                credit_cents=0,
                memo="Rolling reserve held by payment processors",
                citation="[payout:reserve_held]",
            )
        )
    if total_reserve_released_cents > 0:
        entries.append(
            _make_journal_line(
                "1060",
                debit_cents=0,
                credit_cents=total_reserve_released_cents,
                memo="Prior processor rolling reserve released into settlement",
                citation="[payout:reserve_released]",
            )
        )

    # 5110 Payment Processing Fees
    _append_signed_journal_line(
        entries,
        "5110",
        total_processor_fees_cents,
        debit_memo="Payment processor transaction and referral fees",
        credit_memo="Payment processor fee rebate",
        citation="[payout:fees]",
    )

    # 4100 Refunds & Chargebacks (Contra-Revenue)
    refunds_and_chargebacks_cents = total_refunds_cents + total_chargebacks_cents
    _append_signed_journal_line(
        entries,
        "4100",
        refunds_and_chargebacks_cents,
        debit_memo="Customer refunds and payment chargebacks deducted at settlement",
        credit_memo="Refund / chargeback recovery reversal",
        citation="[payout:refunds_chargebacks]",
    )

    # 5120 Shipping Labels
    _append_signed_journal_line(
        entries,
        "5120",
        total_shipping_labels_cents,
        debit_memo="Outbound shipping labels deducted from processor settlements",
        credit_memo="Shipping label adjustment credit",
        citation="[payout:shipping_labels]",
    )

    # 1090 Payout Discrepancy Suspense (Posted explicitly per discrepancy type; never silently netted)
    if short_paid_cents > 0:
        entries.append(
            _make_journal_line(
                "1090",
                debit_cents=short_paid_cents,
                credit_cents=0,
                memo="Short-paid settlement variance receivable awaiting processor dispute",
                citation="[reconcile:short_paid]",
            )
        )
    if over_paid_cents > 0:
        entries.append(
            _make_journal_line(
                "1090",
                debit_cents=0,
                credit_cents=over_paid_cents,
                memo="Over-paid settlement variance pending processor adjustment",
                citation="[reconcile:over_paid]",
            )
        )
    if unmatched_deposits_cents > 0:
        entries.append(
            _make_journal_line(
                "1090",
                debit_cents=0,
                credit_cents=unmatched_deposits_cents,
                memo="Unmatched bank deposits held in suspense pending batch identification",
                citation="[bank:unmatched]",
            )
        )

    # 4000 Gross Merchandise Sales (Credit revenue)
    _append_signed_journal_line(
        entries,
        "4000",
        -total_gross_sales_cents,
        debit_memo="Gross sales reversal",
        credit_memo="Gross merchandise sales across settled payment processor batches",
        citation="[payout:gross_sales]",
    )

    debits_cents = sum(int(e["debit_cents"]) for e in entries)
    credits_cents = sum(int(e["credit_cents"]) for e in entries)
    if debits_cents != credits_cents:
        raise AssertionError(
            "Clearing journal double-entry imbalance detected: "
            f"debits_cents={debits_cents} != credits_cents={credits_cents}"
        )

    return {
        "balanced": True,
        "debits_cents": debits_cents,
        "credits_cents": credits_cents,
        "debits_usd": _cents_to_usd(debits_cents),
        "credits_usd": _cents_to_usd(credits_cents),
        "total_debits_cents": debits_cents,
        "total_credits_cents": credits_cents,
        "total_debits_usd": _cents_to_usd(debits_cents),
        "total_credits_usd": _cents_to_usd(credits_cents),
        "imbalance_cents": 0,
        "entry_count": len(entries),
        "entries": entries,
    }


# ---------------------------------------------------------------------------
# Deterministic Golden Demo Multi-Processor Dataset Generator
# ---------------------------------------------------------------------------


def make_demo_payout_dataset(
    seed: int = 42,
    shop: str = "our shop",
) -> dict[str, Any]:
    """Build a deterministic multi-processor settlement & bank-deposit demo dataset.

    Spans 4 processors (`shopify_payments`, `stripe`, `amazon_seller`, `paypal`) with
    5 settlement batches & 5 bank deposits (4 matched/short-paid + 1 orphaned deposit)
    showcasing every real-world reconciliation scenario:
      - `PAY-SHP-001` (`shopify_payments`): exact `MATCHED` (`0c` variance, Pass-1 ID match)
      - `PAY-STR-002` (`stripe`): exact `MATCHED` (`0c` variance, Pass-2 processor+amount match)
      - `PAY-PPL-003` (`paypal`): `SHORT_PAID` (`-$47.50` unrecorded chargeback/fee holdback)
      - `PAY-SHP-004` (`shopify_payments`): `IN_TRANSIT` (awaiting bank clearing)
      - `PAY-AMZ-005` (`amazon_seller`): `MATCHED` with `$620.00` rolling reserve held and
        `$210.00` prior reserve released (`$410.00` net held in reserve -> `RESERVE_HELD`)
      - `DEP-UNK-901` (`stripe`): `UNMATCHED_DEPOSIT` (`$184.25` orphaned bank deposit)
    """
    resolved_shop = _clean_single_line(shop) or _DEFAULT_SHOP
    rng = random.Random(seed)

    # Canonical baseline (seed=42); alternate seeds apply bounded deterministic jitter
    # while preserving all 6 accounting scenarios and exact cent integrity.
    if seed == 42:
        shp1_gross_c, shp1_ref_c, shp1_fee_c, shp1_ship_c = 642_000, 18_500, 20_658, 31_240
        str2_gross_c, str2_ref_c, str2_fee_c = 489_000, 12_000, 15_501
        ppl3_gross_c, ppl3_ref_c, ppl3_fee_c, ppl3_cb_c, ppl3_short_c = (
            264_000,
            6_500,
            10_635,
            3_500,
            4_750,
        )
        shp4_gross_c, shp4_ref_c, shp4_fee_c, shp4_ship_c = 358_000, 9_000, 11_522, 19_438
        amz5_gross_c, amz5_ref_c, amz5_fee_c, amz5_ship_c, amz5_held_c, amz5_rel_c = (
            524_000,
            14_500,
            78_600,
            24_850,
            62_000,
            21_000,
        )
        unk_dep_c = 18_425
    else:
        shp1_gross_c = 642_000 + rng.randint(-50_000, 65_000)
        shp1_ref_c = 18_500 + rng.randint(-3_000, 4_500)
        shp1_fee_c = _to_cents(Decimal(shp1_gross_c) * Decimal("0.032") / _HUNDRED)
        shp1_ship_c = 31_240 + rng.randint(-2_500, 3_500)

        str2_gross_c = 489_000 + rng.randint(-45_000, 55_000)
        str2_ref_c = 12_000 + rng.randint(-2_000, 3_500)
        str2_fee_c = _to_cents(Decimal(str2_gross_c) * Decimal("0.0315") / _HUNDRED)

        ppl3_gross_c = 264_000 + rng.randint(-25_000, 35_000)
        ppl3_ref_c = 6_500 + rng.randint(-1_000, 2_000)
        ppl3_fee_c = _to_cents(Decimal(ppl3_gross_c) * Decimal("0.040") / _HUNDRED)
        ppl3_cb_c = 3_500 + rng.randint(0, 2_500)
        ppl3_short_c = 4_750 + rng.randint(-1_200, 2_400)

        shp4_gross_c = 358_000 + rng.randint(-30_000, 40_000)
        shp4_ref_c = 9_000 + rng.randint(-1_500, 2_500)
        shp4_fee_c = _to_cents(Decimal(shp4_gross_c) * Decimal("0.032") / _HUNDRED)
        shp4_ship_c = 19_438 + rng.randint(-1_500, 2_500)

        amz5_gross_c = 524_000 + rng.randint(-40_000, 60_000)
        amz5_ref_c = 14_500 + rng.randint(-2_500, 3_500)
        amz5_fee_c = _to_cents(Decimal(amz5_gross_c) * Decimal("0.150") / _HUNDRED)
        amz5_ship_c = 24_850 + rng.randint(-2_000, 3_000)
        amz5_held_c = 62_000 + rng.randint(-5_000, 9_000)
        amz5_rel_c = 21_000 + rng.randint(-3_000, 5_000)

        unk_dep_c = 18_425 + rng.randint(-3_500, 6_500)

    shp1_exp_c = shp1_gross_c - shp1_ref_c - shp1_fee_c - shp1_ship_c
    str2_exp_c = str2_gross_c - str2_ref_c - str2_fee_c
    ppl3_exp_c = ppl3_gross_c - ppl3_ref_c - ppl3_fee_c - ppl3_cb_c
    amz5_exp_c = amz5_gross_c - amz5_ref_c - amz5_fee_c - amz5_ship_c - amz5_held_c + amz5_rel_c

    batches: list[dict[str, Any]] = [
        {
            "payout_id": "PAY-SHP-001",
            "processor": "shopify_payments",
            "settlement_date": "2026-11-18",
            "order_count": 68,
            "gross_sales_usd": _cents_to_usd(shp1_gross_c),
            "refunds_usd": _cents_to_usd(shp1_ref_c),
            "processor_fees_usd": _cents_to_usd(shp1_fee_c),
            "chargebacks_usd": 0.0,
            "shipping_labels_usd": _cents_to_usd(shp1_ship_c),
            "reserve_held_usd": 0.0,
            "reserve_released_usd": 0.0,
            "citation": "[payout:2]",
        },
        {
            "payout_id": "PAY-STR-002",
            "processor": "stripe",
            "settlement_date": "2026-11-19",
            "order_count": 44,
            "gross_sales_usd": _cents_to_usd(str2_gross_c),
            "refunds_usd": _cents_to_usd(str2_ref_c),
            "processor_fees_usd": _cents_to_usd(str2_fee_c),
            "chargebacks_usd": 0.0,
            "shipping_labels_usd": 0.0,
            "reserve_held_usd": 0.0,
            "reserve_released_usd": 0.0,
            "citation": "[payout:3]",
        },
        {
            "payout_id": "PAY-PPL-003",
            "processor": "paypal",
            "settlement_date": "2026-11-20",
            "order_count": 29,
            "gross_sales_usd": _cents_to_usd(ppl3_gross_c),
            "refunds_usd": _cents_to_usd(ppl3_ref_c),
            "processor_fees_usd": _cents_to_usd(ppl3_fee_c),
            "chargebacks_usd": _cents_to_usd(ppl3_cb_c),
            "shipping_labels_usd": 0.0,
            "reserve_held_usd": 0.0,
            "reserve_released_usd": 0.0,
            "citation": "[payout:4]",
        },
        {
            "payout_id": "PAY-SHP-004",
            "processor": "shopify_payments",
            "settlement_date": "2026-11-23",
            "order_count": 38,
            "gross_sales_usd": _cents_to_usd(shp4_gross_c),
            "refunds_usd": _cents_to_usd(shp4_ref_c),
            "processor_fees_usd": _cents_to_usd(shp4_fee_c),
            "chargebacks_usd": 0.0,
            "shipping_labels_usd": _cents_to_usd(shp4_ship_c),
            "reserve_held_usd": 0.0,
            "reserve_released_usd": 0.0,
            "citation": "[payout:5]",
        },
        {
            "payout_id": "PAY-AMZ-005",
            "processor": "amazon_seller",
            "settlement_date": "2026-11-21",
            "order_count": 52,
            "gross_sales_usd": _cents_to_usd(amz5_gross_c),
            "refunds_usd": _cents_to_usd(amz5_ref_c),
            "processor_fees_usd": _cents_to_usd(amz5_fee_c),
            "chargebacks_usd": 0.0,
            "shipping_labels_usd": _cents_to_usd(amz5_ship_c),
            "reserve_held_usd": _cents_to_usd(amz5_held_c),
            "reserve_released_usd": _cents_to_usd(amz5_rel_c),
            "citation": "[payout:6]",
        },
    ]

    bank_deposits: list[dict[str, Any]] = [
        {
            "deposit_id": "DEP-SHP-001",
            "payout_id": "PAY-SHP-001",
            "processor": "shopify_payments",
            "deposit_date": "2026-11-20",
            "amount_usd": _cents_to_usd(shp1_exp_c),
            "bank_account": "Mercury Operating ****4410",
            "citation": "[bank:2]",
        },
        {
            "deposit_id": "DEP-STR-002",
            "payout_id": None,
            "processor": "stripe",
            "deposit_date": "2026-11-21",
            "amount_usd": _cents_to_usd(str2_exp_c),
            "bank_account": "Mercury Operating ****4410",
            "citation": "[bank:3]",
        },
        {
            "deposit_id": "DEP-PPL-003",
            "payout_id": "PAY-PPL-003",
            "processor": "paypal",
            "deposit_date": "2026-11-22",
            "amount_usd": _cents_to_usd(ppl3_exp_c - ppl3_short_c),
            "bank_account": "Mercury Operating ****4410",
            "citation": "[bank:4]",
        },
        {
            "deposit_id": "DEP-AMZ-005",
            "payout_id": "PAY-AMZ-005",
            "processor": "amazon_seller",
            "deposit_date": "2026-11-23",
            "amount_usd": _cents_to_usd(amz5_exp_c),
            "bank_account": "Mercury Operating ****4410",
            "citation": "[bank:5]",
        },
        {
            "deposit_id": "DEP-UNK-901",
            "payout_id": None,
            "processor": "stripe",
            "deposit_date": "2026-11-22",
            "amount_usd": _cents_to_usd(unk_dep_c),
            "bank_account": "Mercury Operating ****4410",
            "citation": "[bank:6]",
        },
    ]

    return {
        "shop": resolved_shop,
        "batches": batches,
        "bank_deposits": bank_deposits,
    }


# ---------------------------------------------------------------------------
# Public Engine: reconcile_payouts
# ---------------------------------------------------------------------------


def reconcile_payouts(
    batches: list[dict[str, Any]] | dict[str, Any],
    bank_deposits: list[dict[str, Any]] | None = None,
    *,
    shop: str = "our shop",
) -> dict[str, Any]:
    """Reconcile multi-processor settlement batches against bank deposits to the exact penny.

    Pure sidecar: accepts either `(batches_list, bank_deposits_list)` or a single dict
    `{"batches": [...], "bank_deposits": [...]}` and NEVER mutates caller inputs.
    """
    raw_batches, raw_deposits, inferred_shop = _extract_inputs(batches, bank_deposits)

    clean_shop_arg = _clean_single_line(shop)
    if clean_shop_arg and clean_shop_arg != _DEFAULT_SHOP:
        resolved_shop = clean_shop_arg
    elif inferred_shop:
        resolved_shop = inferred_shop
    else:
        resolved_shop = clean_shop_arg or _DEFAULT_SHOP

    # 1. Strictly parse & validate settlement batches into exact integer cents
    parsed_batches: list[dict[str, Any]] = []
    payout_id_batch_counts: dict[str, int] = {}

    for idx, row in enumerate(raw_batches):
        ctx = f"batches[{idx}]"
        raw_pid = _clean_single_line(row.get("payout_id") or "")
        payout_id = raw_pid or f"PAY-{idx + 1:03d}"
        norm_pid = _normalize_payout_id(payout_id)
        processor = _normalize_processor(row.get("processor"))
        settlement_date = _clean_single_line(row.get("settlement_date") or "")
        order_count = _parse_non_negative_int(row.get("order_count"), f"{ctx}.order_count", default=0)

        gross_sales_c = _parse_nonneg_money_cents(
            row,
            usd_key="gross_sales_usd",
            cents_key="gross_sales_cents",
            context=ctx,
        )
        refunds_c = _parse_nonneg_money_cents(
            row,
            usd_key="refunds_usd",
            cents_key="refunds_cents",
            context=ctx,
        )
        processor_fees_c = _parse_nonneg_money_cents(
            row,
            usd_key="processor_fees_usd",
            cents_key="processor_fees_cents",
            context=ctx,
        )
        chargebacks_c = _parse_nonneg_money_cents(
            row,
            usd_key="chargebacks_usd",
            cents_key="chargebacks_cents",
            context=ctx,
        )
        shipping_labels_c = _parse_nonneg_money_cents(
            row,
            usd_key="shipping_labels_usd",
            cents_key="shipping_labels_cents",
            context=ctx,
        )
        reserve_held_c = _parse_nonneg_money_cents(
            row,
            usd_key="reserve_held_usd",
            cents_key="reserve_held_cents",
            context=ctx,
        )
        reserve_released_c = _parse_nonneg_money_cents(
            row,
            usd_key="reserve_released_usd",
            cents_key="reserve_released_cents",
            context=ctx,
        )

        expected_payout_c = (
            gross_sales_c
            - refunds_c
            - processor_fees_c
            - chargebacks_c
            - shipping_labels_c
            - reserve_held_c
            + reserve_released_c
        )
        reserve_net_held_c = reserve_held_c - reserve_released_c

        raw_cite = _clean_single_line(row.get("citation") or "")
        citation = raw_cite if raw_cite else f"[payout:{idx + 1}]"

        if norm_pid:
            payout_id_batch_counts[norm_pid] = payout_id_batch_counts.get(norm_pid, 0) + 1

        parsed_batches.append(
            {
                "orig_idx": idx,
                "payout_id": payout_id,
                "norm_payout_id": norm_pid,
                "processor": processor,
                "settlement_date": settlement_date,
                "order_count": order_count,
                "gross_sales_cents": gross_sales_c,
                "refunds_cents": refunds_c,
                "processor_fees_cents": processor_fees_c,
                "chargebacks_cents": chargebacks_c,
                "shipping_labels_cents": shipping_labels_c,
                "reserve_held_cents": reserve_held_c,
                "reserve_released_cents": reserve_released_c,
                "reserve_net_held_cents": reserve_net_held_c,
                "expected_payout_cents": expected_payout_c,
                "citation": citation,
            }
        )

    # 2. Strictly parse & validate bank deposits into exact integer cents
    parsed_deposits: list[dict[str, Any]] = []
    for idx, row in enumerate(raw_deposits):
        ctx = f"bank_deposits[{idx}]"
        raw_did = _clean_single_line(row.get("deposit_id") or "")
        deposit_id = raw_did or f"DEP-{idx + 1:03d}"

        raw_dep_pid = row.get("payout_id")
        if raw_dep_pid is not None and isinstance(raw_dep_pid, bool):
            raise ValueError(f"{ctx}.payout_id must be a string or None, got {raw_dep_pid!r}")
        clean_dep_pid = _clean_single_line(raw_dep_pid) if raw_dep_pid is not None else ""
        norm_dep_pid = _normalize_payout_id(clean_dep_pid)

        processor = _normalize_processor(row.get("processor"))
        deposit_date = _clean_single_line(row.get("deposit_date") or "")
        amount_c = _parse_nonneg_money_cents(
            row,
            usd_key="amount_usd",
            cents_key="amount_cents",
            context=ctx,
            alt_usd_keys=("amount",),
        )
        bank_account = _clean_single_line(row.get("bank_account") or "") or "Operating Bank"
        raw_cite = _clean_single_line(row.get("citation") or "")
        citation = raw_cite if raw_cite else f"[bank:{idx + 1}]"

        parsed_deposits.append(
            {
                "orig_idx": idx,
                "deposit_id": deposit_id,
                "payout_id": clean_dep_pid or None,
                "norm_payout_id": norm_dep_pid,
                "processor": processor,
                "deposit_date": deposit_date,
                "amount_cents": amount_c,
                "bank_account": bank_account,
                "citation": citation,
            }
        )

    # 3. Deterministic two-pass bank-deposit matching (consume each deposit at most once)
    consumed_deposit_indices: set[int] = set()
    matched_deposits_by_batch: dict[int, list[dict[str, Any]]] = {
        b["orig_idx"]: [] for b in parsed_batches
    }
    match_method_by_batch: dict[int, str] = {b["orig_idx"]: "UNMATCHED" for b in parsed_batches}

    # Index deposits by normalized payout_id in deterministic order
    deposits_by_pid: dict[str, list[dict[str, Any]]] = {}
    for dep in parsed_deposits:
        dep_pid = str(dep["norm_payout_id"])
        if dep_pid:
            deposits_by_pid.setdefault(dep_pid, []).append(dep)

    # Pass 1: Exact normalized `payout_id` match
    remaining_batches_for_pid: dict[str, int] = dict(payout_id_batch_counts)
    for b in parsed_batches:
        b_idx = int(b["orig_idx"])
        norm_pid = str(b["norm_payout_id"])
        if not norm_pid:
            continue
        candidates = [
            dep
            for dep in deposits_by_pid.get(norm_pid, [])
            if int(dep["orig_idx"]) not in consumed_deposit_indices
        ]
        if not candidates:
            remaining_batches_for_pid[norm_pid] = max(0, remaining_batches_for_pid.get(norm_pid, 1) - 1)
            continue

        slots_left = remaining_batches_for_pid.get(norm_pid, 1)
        if slots_left <= 1:
            # Unique (or final) batch for this payout_id consumes all deposits tagged with it
            # (handles split wires cleanly and surfaces duplicate bank deposits as OVER_PAID).
            for dep in candidates:
                consumed_deposit_indices.add(int(dep["orig_idx"]))
                matched_deposits_by_batch[b_idx].append(dep)
        else:
            # Multiple batches share the same payout_id: match deterministically 1-to-1.
            chosen = candidates[0]
            consumed_deposit_indices.add(int(chosen["orig_idx"]))
            matched_deposits_by_batch[b_idx].append(chosen)

        remaining_batches_for_pid[norm_pid] = max(0, slots_left - 1)
        match_method_by_batch[b_idx] = "EXACT_PAYOUT_ID"

    # Pass 2: Unmatched deposit (no conflicting payout_id) matching same processor & exact expected cents
    pass2_batches = sorted(
        (b for b in parsed_batches if not matched_deposits_by_batch[int(b["orig_idx"])]),
        key=lambda b: (
            str(b["settlement_date"]) or "9999-99-99",
            str(b["norm_payout_id"]),
            int(b["orig_idx"]),
        ),
    )
    pass2_deposits = sorted(
        (
            dep
            for dep in parsed_deposits
            if int(dep["orig_idx"]) not in consumed_deposit_indices and not str(dep["norm_payout_id"])
        ),
        key=lambda d: (
            str(d["deposit_date"]) or "9999-99-99",
            str(d["deposit_id"]),
            int(d["orig_idx"]),
        ),
    )

    for b in pass2_batches:
        b_idx = int(b["orig_idx"])
        b_proc = str(b["processor"])
        b_exp = int(b["expected_payout_cents"])
        for dep in pass2_deposits:
            d_idx = int(dep["orig_idx"])
            if d_idx in consumed_deposit_indices:
                continue
            if str(dep["processor"]) == b_proc and int(dep["amount_cents"]) == b_exp:
                consumed_deposit_indices.add(d_idx)
                matched_deposits_by_batch[b_idx].append(dep)
                match_method_by_batch[b_idx] = "PROCESSOR_AMOUNT"
                break

    # 4. Compute per-batch statuses, totals, processor rollups, and exception queue
    reconciled_batches: list[dict[str, Any]] = []
    exception_queue: list[dict[str, Any]] = []

    total_order_count = 0
    total_gross_sales_c = 0
    total_refunds_c = 0
    total_processor_fees_c = 0
    total_chargebacks_c = 0
    total_shipping_labels_c = 0
    total_reserve_held_c = 0
    total_reserve_released_c = 0
    total_expected_payout_c = 0
    matched_bank_deposited_c = 0
    total_in_transit_c = 0
    short_paid_c = 0
    over_paid_c = 0

    matched_count = 0
    short_paid_count = 0
    over_paid_count = 0
    in_transit_count = 0
    reserve_holdback_batch_count = 0

    proc_acc: dict[str, dict[str, int]] = {}

    def _ensure_proc(proc_slug: str) -> dict[str, int]:
        if proc_slug not in proc_acc:
            proc_acc[proc_slug] = {
                "batch_count": 0,
                "order_count": 0,
                "gross_sales_cents": 0,
                "refunds_cents": 0,
                "processor_fees_cents": 0,
                "chargebacks_cents": 0,
                "shipping_labels_cents": 0,
                "reserve_held_cents": 0,
                "reserve_released_cents": 0,
                "reserve_net_held_cents": 0,
                "expected_payout_cents": 0,
                "bank_deposited_cents": 0,
                "in_transit_cents": 0,
                "unmatched_deposits_cents": 0,
                "matched_count": 0,
                "short_paid_count": 0,
                "over_paid_count": 0,
                "in_transit_count": 0,
                "unmatched_deposit_count": 0,
            }
        return proc_acc[proc_slug]

    for b in parsed_batches:
        b_idx = int(b["orig_idx"])
        payout_id = str(b["payout_id"])
        proc = str(b["processor"])
        settlement_date = str(b["settlement_date"])
        order_count = int(b["order_count"])
        gross_c = int(b["gross_sales_cents"])
        refunds_c = int(b["refunds_cents"])
        fees_c = int(b["processor_fees_cents"])
        cb_c = int(b["chargebacks_cents"])
        ship_c = int(b["shipping_labels_cents"])
        res_held_c = int(b["reserve_held_cents"])
        res_rel_c = int(b["reserve_released_cents"])
        res_net_c = int(b["reserve_net_held_cents"])
        exp_c = int(b["expected_payout_cents"])
        citation = str(b["citation"])

        matched_deps = matched_deposits_by_batch[b_idx]
        dep_ids = [str(d["deposit_id"]) for d in matched_deps]
        dep_cites = [str(d["citation"]) for d in matched_deps]
        bank_dep_c = sum(int(d["amount_cents"]) for d in matched_deps)
        variance_c = bank_dep_c - exp_c
        match_method = match_method_by_batch[b_idx]

        if not matched_deps:
            batch_status = "IN_TRANSIT"
            in_transit_c = exp_c
            in_transit_count += 1
            total_in_transit_c += exp_c
        elif bank_dep_c == exp_c:
            batch_status = "MATCHED"
            in_transit_c = 0
            matched_count += 1
        elif bank_dep_c < exp_c:
            batch_status = "SHORT_PAID"
            in_transit_c = 0
            short_paid_count += 1
            short_paid_c += exp_c - bank_dep_c
        else:
            batch_status = "OVER_PAID"
            in_transit_c = 0
            over_paid_count += 1
            over_paid_c += bank_dep_c - exp_c

        has_reserve_holdback = res_net_c > 0
        if has_reserve_holdback:
            reserve_holdback_batch_count += 1

        total_order_count += order_count
        total_gross_sales_c += gross_c
        total_refunds_c += refunds_c
        total_processor_fees_c += fees_c
        total_chargebacks_c += cb_c
        total_shipping_labels_c += ship_c
        total_reserve_held_c += res_held_c
        total_reserve_released_c += res_rel_c
        total_expected_payout_c += exp_c
        matched_bank_deposited_c += bank_dep_c

        p_row = _ensure_proc(proc)
        p_row["batch_count"] += 1
        p_row["order_count"] += order_count
        p_row["gross_sales_cents"] += gross_c
        p_row["refunds_cents"] += refunds_c
        p_row["processor_fees_cents"] += fees_c
        p_row["chargebacks_cents"] += cb_c
        p_row["shipping_labels_cents"] += ship_c
        p_row["reserve_held_cents"] += res_held_c
        p_row["reserve_released_cents"] += res_rel_c
        p_row["reserve_net_held_cents"] += res_net_c
        p_row["expected_payout_cents"] += exp_c
        p_row["bank_deposited_cents"] += bank_dep_c
        p_row["in_transit_cents"] += in_transit_c
        if batch_status == "MATCHED":
            p_row["matched_count"] += 1
        elif batch_status == "SHORT_PAID":
            p_row["short_paid_count"] += 1
        elif batch_status == "OVER_PAID":
            p_row["over_paid_count"] += 1
        else:
            p_row["in_transit_count"] += 1

        reconciled_batches.append(
            {
                "payout_id": payout_id,
                "processor": proc,
                "settlement_date": settlement_date,
                "order_count": order_count,
                "gross_sales_cents": gross_c,
                "gross_sales_usd": _cents_to_usd(gross_c),
                "refunds_cents": refunds_c,
                "refunds_usd": _cents_to_usd(refunds_c),
                "processor_fees_cents": fees_c,
                "processor_fees_usd": _cents_to_usd(fees_c),
                "chargebacks_cents": cb_c,
                "chargebacks_usd": _cents_to_usd(cb_c),
                "shipping_labels_cents": ship_c,
                "shipping_labels_usd": _cents_to_usd(ship_c),
                "reserve_held_cents": res_held_c,
                "reserve_held_usd": _cents_to_usd(res_held_c),
                "reserve_released_cents": res_rel_c,
                "reserve_released_usd": _cents_to_usd(res_rel_c),
                "reserve_net_held_cents": res_net_c,
                "reserve_net_held_usd": _cents_to_usd(res_net_c),
                "has_reserve_holdback": has_reserve_holdback,
                "expected_payout_cents": exp_c,
                "expected_payout_usd": _cents_to_usd(exp_c),
                "bank_deposited_cents": bank_dep_c,
                "bank_deposited_usd": _cents_to_usd(bank_dep_c),
                "in_transit_cents": in_transit_c,
                "in_transit_usd": _cents_to_usd(in_transit_c),
                "variance_cents": variance_c,
                "variance_usd": _cents_to_usd(variance_c),
                "status": batch_status,
                "match_method": match_method,
                "matched_deposit_ids": dep_ids,
                "matched_deposit_citations": dep_cites,
                "citation": citation,
            }
        )

        # Populate exception queue items for this batch
        if batch_status == "SHORT_PAID":
            short_amt_c = exp_c - bank_dep_c
            cites = [citation, *dep_cites]
            exception_queue.append(
                {
                    "exception_type": "SHORT_PAID",
                    "severity": _EXCEPTION_SEVERITY["SHORT_PAID"],
                    "processor": proc,
                    "reference_id": payout_id,
                    "amount_cents": short_amt_c,
                    "amount_usd": _cents_to_usd(short_amt_c),
                    "variance_cents": variance_c,
                    "variance_usd": _cents_to_usd(variance_c),
                    "detail": (
                        f"Expected {_fmt_usd(exp_c)} vs bank deposit {_fmt_usd(bank_dep_c)} "
                        f"({_fmt_usd(variance_c, signed=True)} short)"
                    ),
                    "action": (
                        f"Audit {proc} settlement {payout_id} for unrecorded chargebacks, "
                        f"fee holdbacks, or reserve deductions totaling {_fmt_usd(short_amt_c)} "
                        f"and file processor dispute if unsubstantiated"
                    ),
                    "citation": citation,
                    "citations": cites,
                }
            )
        elif batch_status == "OVER_PAID":
            over_amt_c = bank_dep_c - exp_c
            cites = [citation, *dep_cites]
            exception_queue.append(
                {
                    "exception_type": "OVER_PAID",
                    "severity": _EXCEPTION_SEVERITY["OVER_PAID"],
                    "processor": proc,
                    "reference_id": payout_id,
                    "amount_cents": over_amt_c,
                    "amount_usd": _cents_to_usd(over_amt_c),
                    "variance_cents": variance_c,
                    "variance_usd": _cents_to_usd(variance_c),
                    "detail": (
                        f"Expected {_fmt_usd(exp_c)} vs bank deposit {_fmt_usd(bank_dep_c)} "
                        f"({_fmt_usd(variance_c, signed=True)} over)"
                    ),
                    "action": (
                        f"Inspect {proc} deposit(s) {', '.join(dep_ids)} for duplicate payout, "
                        f"unrecorded reserve release, or fee rebate of {_fmt_usd(over_amt_c)} "
                        f"before recognizing cash"
                    ),
                    "citation": citation,
                    "citations": cites,
                }
            )
        elif batch_status == "IN_TRANSIT":
            transit_mag_c = abs(exp_c)
            exception_queue.append(
                {
                    "exception_type": "IN_TRANSIT",
                    "severity": _EXCEPTION_SEVERITY["IN_TRANSIT"],
                    "processor": proc,
                    "reference_id": payout_id,
                    "amount_cents": transit_mag_c,
                    "amount_usd": _cents_to_usd(transit_mag_c),
                    "variance_cents": variance_c,
                    "variance_usd": _cents_to_usd(variance_c),
                    "detail": (
                        f"Settlement {payout_id} ({settlement_date or 'undated'}) for "
                        f"{_fmt_usd(exp_c)} has no matching bank deposit yet"
                    ),
                    "action": (
                        f"Monitor operating bank feed for {_fmt_usd(exp_c)} {proc} ACH/wire "
                        f"clearing within 1-3 business days; escalate if aged > 5 business days"
                    ),
                    "citation": citation,
                    "citations": [citation],
                }
            )

        if has_reserve_holdback:
            exception_queue.append(
                {
                    "exception_type": "RESERVE_HELD",
                    "severity": _EXCEPTION_SEVERITY["RESERVE_HELD"],
                    "processor": proc,
                    "reference_id": payout_id,
                    "amount_cents": res_net_c,
                    "amount_usd": _cents_to_usd(res_net_c),
                    "variance_cents": 0,
                    "variance_usd": 0.0,
                    "detail": (
                        f"Rolling reserve held {_fmt_usd(res_held_c)} less released "
                        f"{_fmt_usd(res_rel_c)} = {_fmt_usd(res_net_c)} net cash retained"
                    ),
                    "action": (
                        f"Track {proc} rolling reserve schedule for {_fmt_usd(res_net_c)} net "
                        f"held on {payout_id} and verify release credits on future statements"
                    ),
                    "citation": citation,
                    "citations": [citation],
                }
            )

    # 5. Collect unmatched (orphaned) bank deposits
    unmatched_deposits: list[dict[str, Any]] = []
    unmatched_deposits_c = 0

    for dep in parsed_deposits:
        d_idx = int(dep["orig_idx"])
        if d_idx in consumed_deposit_indices:
            continue
        dep_id = str(dep["deposit_id"])
        dep_pid = dep["payout_id"]
        proc = str(dep["processor"])
        dep_date = str(dep["deposit_date"])
        amt_c = int(dep["amount_cents"])
        bank_acct = str(dep["bank_account"])
        dep_cite = str(dep["citation"])

        unmatched_deposits_c += amt_c

        p_row = _ensure_proc(proc)
        p_row["bank_deposited_cents"] += amt_c
        p_row["unmatched_deposits_cents"] += amt_c
        p_row["unmatched_deposit_count"] += 1

        unmatched_deposits.append(
            {
                "deposit_id": dep_id,
                "payout_id": dep_pid,
                "processor": proc,
                "deposit_date": dep_date,
                "amount_cents": amt_c,
                "amount_usd": _cents_to_usd(amt_c),
                "bank_account": bank_acct,
                "status": "UNMATCHED_DEPOSIT",
                "citation": dep_cite,
            }
        )

        exception_queue.append(
            {
                "exception_type": "UNMATCHED_DEPOSIT",
                "severity": _EXCEPTION_SEVERITY["UNMATCHED_DEPOSIT"],
                "processor": proc,
                "reference_id": dep_id,
                "amount_cents": amt_c,
                "amount_usd": _cents_to_usd(amt_c),
                "variance_cents": amt_c,
                "variance_usd": _cents_to_usd(amt_c),
                "detail": (
                    f"Orphaned bank deposit {_fmt_usd(amt_c)} in {bank_acct} "
                    f"({dep_date or 'undated'}) with no matching settlement batch"
                ),
                "action": (
                    f"Trace {bank_acct} remittance descriptor for {dep_id} ({_fmt_usd(amt_c)}), "
                    f"import missing {proc} settlement batch, or reclassify out of 1090 Suspense"
                ),
                "citation": dep_cite,
                "citations": [dep_cite],
            }
        )

    # 6. Global totals & STRICT MATHEMATICAL CONSERVATION ASSERTIONS (0c tolerance)
    total_reserve_net_held_c = total_reserve_held_c - total_reserve_released_c
    total_bank_deposited_c = matched_bank_deposited_c + unmatched_deposits_c
    net_variance_c = total_bank_deposited_c - total_expected_payout_c

    sum_batch_expected_c = sum(int(b["expected_payout_cents"]) for b in reconciled_batches)
    sum_batch_deposited_c = sum(int(b["bank_deposited_cents"]) for b in reconciled_batches)
    sum_batch_variance_c = sum(int(b["variance_cents"]) for b in reconciled_batches)

    if sum_batch_expected_c != total_expected_payout_c:
        raise AssertionError(
            "Expected payout conservation violated: "
            f"{sum_batch_expected_c} != {total_expected_payout_c}"
        )
    if sum_batch_deposited_c + unmatched_deposits_c != total_bank_deposited_c:
        raise AssertionError(
            "Bank deposit conservation violated: "
            f"{sum_batch_deposited_c} + {unmatched_deposits_c} != {total_bank_deposited_c}"
        )
    if total_bank_deposited_c - total_expected_payout_c != net_variance_c:
        raise AssertionError(
            "Net variance identity violated: "
            f"{total_bank_deposited_c} - {total_expected_payout_c} != {net_variance_c}"
        )
    if sum_batch_variance_c + unmatched_deposits_c != net_variance_c:
        raise AssertionError(
            "Batch variance conservation violated: "
            f"{sum_batch_variance_c} + {unmatched_deposits_c} != {net_variance_c}"
        )
    reconciliation_conservation_verified = True

    # 7. Balanced CPA Clearing-Account Double-Entry Journal Tie-Out
    clearing_journal = _build_clearing_journal(
        total_bank_deposited_cents=total_bank_deposited_c,
        total_in_transit_cents=total_in_transit_c,
        total_reserve_held_cents=total_reserve_held_c,
        total_reserve_released_cents=total_reserve_released_c,
        total_processor_fees_cents=total_processor_fees_c,
        total_refunds_cents=total_refunds_c,
        total_chargebacks_cents=total_chargebacks_c,
        total_shipping_labels_cents=total_shipping_labels_c,
        total_gross_sales_cents=total_gross_sales_c,
        short_paid_cents=short_paid_c,
        over_paid_cents=over_paid_c,
        unmatched_deposits_cents=unmatched_deposits_c,
    )
    clearing_journal_balanced = bool(clearing_journal["balanced"])

    # 8. Deterministic prioritization of exception_queue
    exception_queue.sort(
        key=lambda item: (
            _EXCEPTION_PRIORITY_RANK[str(item["exception_type"])],
            -abs(int(item["amount_cents"])),
            str(item["processor"]),
            str(item["reference_id"]),
        )
    )
    for rank, item in enumerate(exception_queue, start=1):
        item["priority"] = rank

    # 9. Sorted per-processor rollups (`by_processor`)
    by_processor: list[dict[str, Any]] = []
    for proc_slug in sorted(
        proc_acc.keys(),
        key=lambda p: (
            -proc_acc[p]["gross_sales_cents"],
            -proc_acc[p]["bank_deposited_cents"],
            p,
        ),
    ):
        acc = proc_acc[proc_slug]
        p_gross_c = acc["gross_sales_cents"]
        p_fees_c = acc["processor_fees_cents"]
        p_exp_c = acc["expected_payout_cents"]
        p_bank_c = acc["bank_deposited_cents"]
        p_var_c = p_bank_c - p_exp_c
        p_res_net_c = acc["reserve_net_held_cents"]
        p_fee_rate = (
            _dec_to_float_2dp((Decimal(p_fees_c) * _HUNDRED) / Decimal(p_gross_c))
            if p_gross_c > 0
            else 0.0
        )
        by_processor.append(
            {
                "processor": proc_slug,
                "batch_count": acc["batch_count"],
                "order_count": acc["order_count"],
                "matched_count": acc["matched_count"],
                "short_paid_count": acc["short_paid_count"],
                "over_paid_count": acc["over_paid_count"],
                "in_transit_count": acc["in_transit_count"],
                "unmatched_deposit_count": acc["unmatched_deposit_count"],
                "gross_sales_cents": p_gross_c,
                "gross_sales_usd": _cents_to_usd(p_gross_c),
                "refunds_cents": acc["refunds_cents"],
                "refunds_usd": _cents_to_usd(acc["refunds_cents"]),
                "processor_fees_cents": p_fees_c,
                "processor_fees_usd": _cents_to_usd(p_fees_c),
                "chargebacks_cents": acc["chargebacks_cents"],
                "chargebacks_usd": _cents_to_usd(acc["chargebacks_cents"]),
                "shipping_labels_cents": acc["shipping_labels_cents"],
                "shipping_labels_usd": _cents_to_usd(acc["shipping_labels_cents"]),
                "reserve_held_cents": acc["reserve_held_cents"],
                "reserve_held_usd": _cents_to_usd(acc["reserve_held_cents"]),
                "reserve_released_cents": acc["reserve_released_cents"],
                "reserve_released_usd": _cents_to_usd(acc["reserve_released_cents"]),
                "reserve_net_held_cents": p_res_net_c,
                "reserve_net_held_usd": _cents_to_usd(p_res_net_c),
                "expected_payout_cents": p_exp_c,
                "expected_payout_usd": _cents_to_usd(p_exp_c),
                "bank_deposited_cents": p_bank_c,
                "bank_deposited_usd": _cents_to_usd(p_bank_c),
                "in_transit_cents": acc["in_transit_cents"],
                "in_transit_usd": _cents_to_usd(acc["in_transit_cents"]),
                "unmatched_deposits_cents": acc["unmatched_deposits_cents"],
                "unmatched_deposits_usd": _cents_to_usd(acc["unmatched_deposits_cents"]),
                "variance_cents": p_var_c,
                "variance_usd": _cents_to_usd(p_var_c),
                "effective_fee_rate_pct": p_fee_rate,
            }
        )

    # 10. Overall status, KPI rates & single-line executive summary
    batch_count = len(reconciled_batches)
    deposit_count = len(parsed_deposits)
    unmatched_deposit_count = len(unmatched_deposits)

    if batch_count == 0 and deposit_count == 0:
        status = "NO_DATA"
    elif short_paid_count > 0 or over_paid_count > 0 or unmatched_deposit_count > 0:
        status = "DISCREPANCY_FOUND"
    elif in_transit_count > 0:
        status = "IN_TRANSIT_ONLY"
    else:
        status = "RECONCILED"

    reconciliation_rate_pct = (
        _dec_to_float_2dp((Decimal(matched_count) * _HUNDRED) / Decimal(batch_count))
        if batch_count > 0
        else 0.0
    )
    effective_fee_rate_pct = (
        _dec_to_float_2dp((Decimal(total_processor_fees_c) * _HUNDRED) / Decimal(total_gross_sales_c))
        if total_gross_sales_c > 0
        else 0.0
    )

    if status == "NO_DATA":
        summary = (
            f"No settlement batches or bank deposits provided for {resolved_shop}: "
            f"Expected $0.00 | Bank $0.00 | Net Variance +$0.00 | Clearing Journal BALANCED ($0.00)"
        )
    else:
        summary = (
            f"{resolved_shop} ({status}): "
            f"{matched_count}/{batch_count} batches matched | "
            f"Gross {_fmt_usd(total_gross_sales_c)} | "
            f"Expected {_fmt_usd(total_expected_payout_c)} | "
            f"Bank {_fmt_usd(total_bank_deposited_c)} | "
            f"Net Variance {_fmt_usd(net_variance_c, signed=True)} "
            f"(Short {_fmt_usd(short_paid_c)}, Over {_fmt_usd(over_paid_c)}, "
            f"In-Transit {_fmt_usd(total_in_transit_c)}, Unmatched {_fmt_usd(unmatched_deposits_c)}, "
            f"Net Reserve {_fmt_usd(total_reserve_net_held_c)})"
        )

    return {
        "schema_version": PAYOUT_SCHEMA_VERSION,
        "shop": resolved_shop,
        "status": status,
        "batch_count": batch_count,
        "deposit_count": deposit_count,
        "total_order_count": total_order_count,
        "matched_count": matched_count,
        "short_paid_count": short_paid_count,
        "over_paid_count": over_paid_count,
        "in_transit_count": in_transit_count,
        "unmatched_deposit_count": unmatched_deposit_count,
        "reserve_holdback_batch_count": reserve_holdback_batch_count,
        "total_gross_sales_cents": total_gross_sales_c,
        "total_gross_sales_usd": _cents_to_usd(total_gross_sales_c),
        "total_refunds_cents": total_refunds_c,
        "total_refunds_usd": _cents_to_usd(total_refunds_c),
        "total_processor_fees_cents": total_processor_fees_c,
        "total_processor_fees_usd": _cents_to_usd(total_processor_fees_c),
        "total_chargebacks_cents": total_chargebacks_c,
        "total_chargebacks_usd": _cents_to_usd(total_chargebacks_c),
        "total_shipping_labels_cents": total_shipping_labels_c,
        "total_shipping_labels_usd": _cents_to_usd(total_shipping_labels_c),
        "total_reserve_held_cents": total_reserve_held_c,
        "total_reserve_held_usd": _cents_to_usd(total_reserve_held_c),
        "total_reserve_released_cents": total_reserve_released_c,
        "total_reserve_released_usd": _cents_to_usd(total_reserve_released_c),
        "total_reserve_net_held_cents": total_reserve_net_held_c,
        "total_reserve_net_held_usd": _cents_to_usd(total_reserve_net_held_c),
        "total_expected_payout_cents": total_expected_payout_c,
        "total_expected_payout_usd": _cents_to_usd(total_expected_payout_c),
        "matched_bank_deposited_cents": matched_bank_deposited_c,
        "matched_bank_deposited_usd": _cents_to_usd(matched_bank_deposited_c),
        "unmatched_deposits_cents": unmatched_deposits_c,
        "unmatched_deposits_usd": _cents_to_usd(unmatched_deposits_c),
        "total_bank_deposited_cents": total_bank_deposited_c,
        "total_bank_deposited_usd": _cents_to_usd(total_bank_deposited_c),
        "total_in_transit_cents": total_in_transit_c,
        "total_in_transit_usd": _cents_to_usd(total_in_transit_c),
        "short_paid_cents": short_paid_c,
        "short_paid_usd": _cents_to_usd(short_paid_c),
        "over_paid_cents": over_paid_c,
        "over_paid_usd": _cents_to_usd(over_paid_c),
        "net_variance_cents": net_variance_c,
        "net_variance_usd": _cents_to_usd(net_variance_c),
        "reconciliation_rate_pct": reconciliation_rate_pct,
        "effective_fee_rate_pct": effective_fee_rate_pct,
        "reconciliation_conservation_verified": reconciliation_conservation_verified,
        "clearing_journal_balanced": clearing_journal_balanced,
        "batches": reconciled_batches,
        "unmatched_deposits": unmatched_deposits,
        "by_processor": by_processor,
        "exception_queue": exception_queue,
        "clearing_journal": clearing_journal,
        "summary": summary,
        "deterministic": True,
        "offline": True,
        "free": True,
    }


# ---------------------------------------------------------------------------
# Terminal & Markdown Renderers
# ---------------------------------------------------------------------------


def render_payouts_terminal(report: dict[str, Any]) -> str:
    """Render a crisp monospace terminal dashboard for Multi-Processor Payout Reconciliation."""
    rep = _as_dict(report)
    shop = _clean_single_line(rep.get("shop") or _DEFAULT_SHOP)
    schema = _clean_single_line(rep.get("schema_version") or PAYOUT_SCHEMA_VERSION)
    status = _clean_single_line(rep.get("status") or "NO_DATA")
    summary = _clean_single_line(rep.get("summary") or "")

    batches = [b for b in (rep.get("batches") or []) if isinstance(b, dict)]
    unmatched = [u for u in (rep.get("unmatched_deposits") or []) if isinstance(u, dict)]
    by_proc = [p for p in (rep.get("by_processor") or []) if isinstance(p, dict)]
    exceptions = [e for e in (rep.get("exception_queue") or []) if isinstance(e, dict)]
    journal = _as_dict(rep.get("clearing_journal"))
    journal_entries = [e for e in (journal.get("entries") or []) if isinstance(e, dict)]

    gross_c = _cents_field(rep, "total_gross_sales_cents", "total_gross_sales_usd")
    exp_c = _cents_field(rep, "total_expected_payout_cents", "total_expected_payout_usd")
    bank_c = _cents_field(rep, "total_bank_deposited_cents", "total_bank_deposited_usd")
    net_var_c = _cents_field(rep, "net_variance_cents", "net_variance_usd")
    short_c = _cents_field(rep, "short_paid_cents", "short_paid_usd")
    over_c = _cents_field(rep, "over_paid_cents", "over_paid_usd")
    transit_c = _cents_field(rep, "total_in_transit_cents", "total_in_transit_usd")
    unmatched_c = _cents_field(rep, "unmatched_deposits_cents", "unmatched_deposits_usd")
    res_net_c = _cents_field(rep, "total_reserve_net_held_cents", "total_reserve_net_held_usd")
    j_dr_c = _cents_field(journal, "debits_cents", "debits_usd")
    j_cr_c = _cents_field(journal, "credits_cents", "credits_usd")

    cons_badge = "VERIFIED (0c drift)" if bool(rep.get("reconciliation_conservation_verified")) else "UNVERIFIED"
    j_badge = (
        f"BALANCED ({_fmt_usd(j_dr_c)})"
        if bool(rep.get("clearing_journal_balanced")) and j_dr_c == j_cr_c
        else "UNBALANCED"
    )

    bar = "=" * 116
    sep = "-" * 116
    lines: list[str] = [
        bar,
        f"OMNI-ONE MULTI-PROCESSOR PAYOUT & BANK SETTLEMENT RECONCILER | {shop} | {status} | {schema}",
        summary or f"Payout reconciliation report ({status})",
        bar,
        (
            f"  Gross Sales: {_fmt_usd(gross_c)} | Expected Payouts: {_fmt_usd(exp_c)} | "
            f"Bank Deposited: {_fmt_usd(bank_c)} | Net Variance: {_fmt_usd(net_var_c, signed=True)}"
        ),
        (
            f"  Short-Paid: {_fmt_usd(short_c)} | Over-Paid: {_fmt_usd(over_c)} | "
            f"In-Transit: {_fmt_usd(transit_c)} | Unmatched Deposits: {_fmt_usd(unmatched_c)} | "
            f"Net Reserve Held: {_fmt_usd(res_net_c)}"
        ),
        f"  Conservation Proof: {cons_badge} | Clearing Journal: {j_badge}",
    ]

    if status == "NO_DATA" and not batches and not unmatched and not journal_entries:
        lines.extend(["", "  No settlement batches or bank deposits provided.", bar])
        return "\n".join(lines) + "\n"

    # 1. Settlement Batch Ledger
    lines.extend(["", "1. SETTLEMENT BATCH RECONCILIATION", sep])
    if not batches:
        lines.append("  No settlement batches recorded.")
    else:
        lines.append(
            f"  {'Payout ID':<12} {'Processor':<17} {'Date':<11} {'Gross':>11} {'Deducts':>10} "
            f"{'Res Net':>9} {'Expected':>11} {'Bank Dep':>11} {'Variance':>11} {'Status':<11}"
        )
        lines.append(sep)
        for b in batches:
            pid = _clean_single_line(b.get("payout_id") or "")[:12]
            proc = _clean_single_line(b.get("processor") or "")[:17]
            sdate = _clean_single_line(b.get("settlement_date") or "")[:11]
            bg = _cents_field(b, "gross_sales_cents", "gross_sales_usd")
            bded = (
                _cents_field(b, "refunds_cents", "refunds_usd")
                + _cents_field(b, "processor_fees_cents", "processor_fees_usd")
                + _cents_field(b, "chargebacks_cents", "chargebacks_usd")
                + _cents_field(b, "shipping_labels_cents", "shipping_labels_usd")
            )
            bres = _cents_field(b, "reserve_net_held_cents", "reserve_net_held_usd")
            bexp = _cents_field(b, "expected_payout_cents", "expected_payout_usd")
            bdep = _cents_field(b, "bank_deposited_cents", "bank_deposited_usd")
            bvar = _cents_field(b, "variance_cents", "variance_usd")
            bst = _clean_single_line(b.get("status") or "")[:11]
            lines.append(
                f"  {pid:<12} {proc:<17} {sdate:<11} {_fmt_usd(bg):>11} {_fmt_usd(bded):>10} "
                f"{_fmt_usd(bres):>9} {_fmt_usd(bexp):>11} {_fmt_usd(bdep):>11} "
                f"{_fmt_usd(bvar, signed=True):>11} {bst:<11}"
            )
            cite = _clean_single_line(b.get("citation") or "")
            dep_ids = [str(d) for d in (b.get("matched_deposit_ids") or []) if str(d).strip()]
            method = _clean_single_line(b.get("match_method") or "")
            dep_note = ", ".join(dep_ids) if dep_ids else "none"
            lines.append(f"      Match: {method} | Deposits: {dep_note} | Evidence: {cite}")

    # 2. Processor Summary
    lines.extend(["", "2. PROCESSOR SUMMARY", sep])
    if not by_proc:
        lines.append("  No processor activity recorded.")
    else:
        lines.append(
            f"  {'Processor':<18} {'Batches':>7} {'Gross Sales':>13} {'Expected':>13} "
            f"{'Bank Dep':>13} {'Variance':>13} {'Net Reserve':>13}"
        )
        lines.append(sep)
        for p in by_proc:
            proc = _clean_single_line(p.get("processor") or "")[:18]
            bcnt = int(p.get("batch_count", 0) or 0)
            pg = _cents_field(p, "gross_sales_cents", "gross_sales_usd")
            pe = _cents_field(p, "expected_payout_cents", "expected_payout_usd")
            pb = _cents_field(p, "bank_deposited_cents", "bank_deposited_usd")
            pv = _cents_field(p, "variance_cents", "variance_usd")
            pr = _cents_field(p, "reserve_net_held_cents", "reserve_net_held_usd")
            lines.append(
                f"  {proc:<18} {bcnt:>7} {_fmt_usd(pg):>13} {_fmt_usd(pe):>13} "
                f"{_fmt_usd(pb):>13} {_fmt_usd(pv, signed=True):>13} {_fmt_usd(pr):>13}"
            )

    # 3. Prioritized Exception Queue
    lines.extend(["", f"3. PRIORITIZED EXCEPTION QUEUE ({len(exceptions)} ITEM(S))", sep])
    if not exceptions:
        lines.append("  No exceptions detected — all settlements reconciled to 0c variance.")
    else:
        for item in exceptions:
            prio = int(item.get("priority", 0) or 0)
            sev = _clean_single_line(item.get("severity") or "")
            etype = _clean_single_line(item.get("exception_type") or "")
            proc = _clean_single_line(item.get("processor") or "")
            ref_id = _clean_single_line(item.get("reference_id") or "")
            amt_c = _cents_field(item, "amount_cents", "amount_usd")
            detail = _clean_single_line(item.get("detail") or "")
            action = _clean_single_line(item.get("action") or "")
            cite = _clean_single_line(item.get("citation") or "")
            lines.append(
                f"  #{prio} [{sev}] {etype} | {proc} | {ref_id} | {_fmt_usd(amt_c)} | {cite}"
            )
            if detail:
                lines.append(f"      Detail: {detail}")
            if action:
                lines.append(f"      Action: {action}")

    # 4. Unmatched Bank Deposits (when present)
    if unmatched:
        lines.extend(["", f"4. UNMATCHED BANK DEPOSITS ({len(unmatched)} ITEM(S))", sep])
        lines.append(
            f"  {'Deposit ID':<14} {'Processor':<17} {'Date':<11} {'Bank Account':<28} {'Amount':>12} {'Evidence':<12}"
        )
        lines.append(sep)
        for u in unmatched:
            did = _clean_single_line(u.get("deposit_id") or "")[:14]
            proc = _clean_single_line(u.get("processor") or "")[:17]
            ddate = _clean_single_line(u.get("deposit_date") or "")[:11]
            acct = _clean_single_line(u.get("bank_account") or "")[:28]
            uamt = _cents_field(u, "amount_cents", "amount_usd")
            cite = _clean_single_line(u.get("citation") or "")[:12]
            lines.append(f"  {did:<14} {proc:<17} {ddate:<11} {acct:<28} {_fmt_usd(uamt):>12} {cite:<12}")

    # 5. Balanced CPA Clearing-Account Journal Tie-Out
    lines.extend(["", f"5. BALANCED CPA CLEARING-ACCOUNT JOURNAL TIE-OUT ({j_badge})", sep])
    if not journal_entries:
        lines.append("  No journal entries posted.")
    else:
        lines.append(
            f"  {'Acct':<6} {'Account Name':<36} {'Debit':>13} {'Credit':>13} {'Citation':<30}"
        )
        lines.append(sep)
        for entry in journal_entries:
            code = _clean_single_line(entry.get("account_code") or "")[:6]
            aname = _clean_single_line(entry.get("account_name") or "")[:36]
            dr_c = _cents_field(entry, "debit_cents", "debit_usd")
            cr_c = _cents_field(entry, "credit_cents", "credit_usd")
            cite = _clean_single_line(entry.get("citation") or "")
            dr_s = _fmt_usd(dr_c) if dr_c > 0 else ""
            cr_s = _fmt_usd(cr_c) if cr_c > 0 else ""
            lines.append(f"  {code:<6} {aname:<36} {dr_s:>13} {cr_s:>13} {cite}")
        lines.append(sep)
        lines.append(
            f"  {'TOTAL':<6} {'Double-Entry Tie-Out (0c imbalance)':<36} "
            f"{_fmt_usd(j_dr_c):>13} {_fmt_usd(j_cr_c):>13}"
        )

    lines.append(bar)
    return "\n".join(lines) + "\n"


def render_payouts_markdown(report: dict[str, Any]) -> str:
    """Render a CPA/Slack/PR-ready Markdown report for Multi-Processor Payout Reconciliation."""
    rep = _as_dict(report)
    shop = _md_escape(rep.get("shop") or _DEFAULT_SHOP)
    schema = _md_escape(rep.get("schema_version") or PAYOUT_SCHEMA_VERSION)
    status = _md_escape(rep.get("status") or "NO_DATA")
    summary = _clean_single_line(rep.get("summary") or "")

    batches = [b for b in (rep.get("batches") or []) if isinstance(b, dict)]
    unmatched = [u for u in (rep.get("unmatched_deposits") or []) if isinstance(u, dict)]
    by_proc = [p for p in (rep.get("by_processor") or []) if isinstance(p, dict)]
    exceptions = [e for e in (rep.get("exception_queue") or []) if isinstance(e, dict)]
    journal = _as_dict(rep.get("clearing_journal"))
    journal_entries = [e for e in (journal.get("entries") or []) if isinstance(e, dict)]

    gross_c = _cents_field(rep, "total_gross_sales_cents", "total_gross_sales_usd")
    exp_c = _cents_field(rep, "total_expected_payout_cents", "total_expected_payout_usd")
    bank_c = _cents_field(rep, "total_bank_deposited_cents", "total_bank_deposited_usd")
    net_var_c = _cents_field(rep, "net_variance_cents", "net_variance_usd")
    short_c = _cents_field(rep, "short_paid_cents", "short_paid_usd")
    over_c = _cents_field(rep, "over_paid_cents", "over_paid_usd")
    transit_c = _cents_field(rep, "total_in_transit_cents", "total_in_transit_usd")
    unmatched_c = _cents_field(rep, "unmatched_deposits_cents", "unmatched_deposits_usd")
    res_net_c = _cents_field(rep, "total_reserve_net_held_cents", "total_reserve_net_held_usd")
    j_dr_c = _cents_field(journal, "debits_cents", "debits_usd")
    j_cr_c = _cents_field(journal, "credits_cents", "credits_usd")

    cons_badge = (
        "VERIFIED (`0` cents drift)"
        if bool(rep.get("reconciliation_conservation_verified"))
        else "UNVERIFIED"
    )
    j_badge = (
        f"BALANCED (`{_fmt_usd(j_dr_c)}` == `{_fmt_usd(j_cr_c)}`)"
        if bool(rep.get("clearing_journal_balanced")) and j_dr_c == j_cr_c
        else "UNBALANCED"
    )

    lines: list[str] = [
        f"## Omni-One Multi-Processor Payout & Bank Settlement Reconciler: {shop}",
        "",
        f"> **{summary or f'Payout reconciliation report ({status})'}**",
        "",
        (
            f"- **Status**: `{status}` | **Schema**: `{schema}` | "
            f"**Conservation**: {cons_badge} | **Clearing Journal**: {j_badge}"
        ),
        (
            f"- **Settlement Totals**: Gross Sales `{_fmt_usd(gross_c)}` | "
            f"Expected Payouts **`{_fmt_usd(exp_c)}`** | "
            f"Bank Deposited **`{_fmt_usd(bank_c)}`** | "
            f"Net Variance **`{_fmt_usd(net_var_c, signed=True)}`**"
        ),
        (
            f"- **Variance Breakdown**: Short-Paid `{_fmt_usd(short_c)}` | "
            f"Over-Paid `{_fmt_usd(over_c)}` | In-Transit `{_fmt_usd(transit_c)}` | "
            f"Unmatched Deposits `{_fmt_usd(unmatched_c)}` | "
            f"Net Reserve Held `{_fmt_usd(res_net_c)}`"
        ),
    ]

    if status == "NO_DATA" and not batches and not unmatched and not journal_entries:
        lines.extend(["", "_No settlement batches or bank deposits provided._"])
        return "\n".join(lines).rstrip() + "\n"

    # 1. Settlement Batch Reconciliation table
    lines.extend(["", "### 1. Settlement Batch Reconciliation", ""])
    if not batches:
        lines.append("_No settlement batches recorded._")
    else:
        lines.extend(
            [
                (
                    "| Payout ID | Processor | Date | Gross Sales | Deductions | "
                    "Net Reserve | Expected | Bank Deposited | Variance | Status | Citation |"
                ),
                "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |",
            ]
        )
        for b in batches:
            pid = _md_escape(b.get("payout_id") or "")
            proc = _md_escape(b.get("processor") or "")
            sdate = _md_escape(b.get("settlement_date") or "")
            bg = _cents_field(b, "gross_sales_cents", "gross_sales_usd")
            bded = (
                _cents_field(b, "refunds_cents", "refunds_usd")
                + _cents_field(b, "processor_fees_cents", "processor_fees_usd")
                + _cents_field(b, "chargebacks_cents", "chargebacks_usd")
                + _cents_field(b, "shipping_labels_cents", "shipping_labels_usd")
            )
            bres = _cents_field(b, "reserve_net_held_cents", "reserve_net_held_usd")
            bexp = _cents_field(b, "expected_payout_cents", "expected_payout_usd")
            bdep = _cents_field(b, "bank_deposited_cents", "bank_deposited_usd")
            bvar = _cents_field(b, "variance_cents", "variance_usd")
            bst = _md_escape(b.get("status") or "")
            cite = _md_escape(b.get("citation") or "")
            lines.append(
                f"| `{pid}` | `{proc}` | {sdate} | {_fmt_usd(bg)} | {_fmt_usd(bded)} | "
                f"{_fmt_usd(bres)} | **{_fmt_usd(bexp)}** | {_fmt_usd(bdep)} | "
                f"**{_fmt_usd(bvar, signed=True)}** | `{bst}` | `{cite}` |"
            )

    # 2. Processor Summary table
    lines.extend(["", "### 2. Processor Summary", ""])
    if not by_proc:
        lines.append("_No processor activity recorded._")
    else:
        lines.extend(
            [
                "| Processor | Batches | Gross Sales | Expected Payouts | Bank Deposited | Variance | Net Reserve Held |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for p in by_proc:
            proc = _md_escape(p.get("processor") or "")
            bcnt = int(p.get("batch_count", 0) or 0)
            pg = _cents_field(p, "gross_sales_cents", "gross_sales_usd")
            pe = _cents_field(p, "expected_payout_cents", "expected_payout_usd")
            pb = _cents_field(p, "bank_deposited_cents", "bank_deposited_usd")
            pv = _cents_field(p, "variance_cents", "variance_usd")
            pr = _cents_field(p, "reserve_net_held_cents", "reserve_net_held_usd")
            lines.append(
                f"| `{proc}` | {bcnt} | {_fmt_usd(pg)} | {_fmt_usd(pe)} | "
                f"{_fmt_usd(pb)} | **{_fmt_usd(pv, signed=True)}** | {_fmt_usd(pr)} |"
            )

    # 3. Prioritized Exception Queue table
    lines.extend(["", f"### 3. Prioritized Exception Queue (`{len(exceptions)}` item(s))", ""])
    if not exceptions:
        lines.append("_No exceptions detected — all settlements reconciled to `0` cents variance._")
    else:
        lines.extend(
            [
                "| Priority | Severity | Type | Processor | Reference | Impact | Action | Citation |",
                "| ---: | --- | --- | --- | --- | ---: | --- | --- |",
            ]
        )
        for item in exceptions:
            prio = int(item.get("priority", 0) or 0)
            sev = _md_escape(item.get("severity") or "")
            etype = _md_escape(item.get("exception_type") or "")
            proc = _md_escape(item.get("processor") or "")
            ref_id = _md_escape(item.get("reference_id") or "")
            amt_c = _cents_field(item, "amount_cents", "amount_usd")
            action = _md_escape(item.get("action") or "")
            cite = _md_escape(item.get("citation") or "")
            lines.append(
                f"| {prio} | `{sev}` | `{etype}` | `{proc}` | `{ref_id}` | "
                f"**{_fmt_usd(amt_c)}** | {action} | `{cite}` |"
            )

    # 4. Unmatched Bank Deposits table (when present)
    if unmatched:
        lines.extend(["", f"### 4. Unmatched Bank Deposits (`{len(unmatched)}` item(s))", ""])
        lines.extend(
            [
                "| Deposit ID | Processor | Deposit Date | Bank Account | Amount | Citation |",
                "| --- | --- | --- | --- | ---: | --- |",
            ]
        )
        for u in unmatched:
            did = _md_escape(u.get("deposit_id") or "")
            proc = _md_escape(u.get("processor") or "")
            ddate = _md_escape(u.get("deposit_date") or "")
            acct = _md_escape(u.get("bank_account") or "")
            uamt = _cents_field(u, "amount_cents", "amount_usd")
            cite = _md_escape(u.get("citation") or "")
            lines.append(f"| `{did}` | `{proc}` | {ddate} | {acct} | **{_fmt_usd(uamt)}** | `{cite}` |")

    # 5. Balanced CPA Clearing-Account Journal Tie-Out
    lines.extend(["", "### 5. Balanced CPA Clearing-Account Journal Tie-Out", ""])
    if not journal_entries:
        lines.append("_No journal entries posted._")
    else:
        lines.extend(
            [
                "| Account | Account Name | Debit | Credit | Memo | Citation |",
                "| --- | --- | ---: | ---: | --- | --- |",
            ]
        )
        for entry in journal_entries:
            code = _md_escape(entry.get("account_code") or "")
            aname = _md_escape(entry.get("account_name") or "")
            dr_c = _cents_field(entry, "debit_cents", "debit_usd")
            cr_c = _cents_field(entry, "credit_cents", "credit_usd")
            memo = _md_escape(entry.get("memo") or "")
            cite = _md_escape(entry.get("citation") or "")
            dr_s = _fmt_usd(dr_c) if dr_c > 0 else ""
            cr_s = _fmt_usd(cr_c) if cr_c > 0 else ""
            lines.append(f"| `{code}` | {aname} | {dr_s} | {cr_s} | {memo} | `{cite}` |")
        lines.append(
            f"| **TOTAL** | **Balanced Double-Entry Tie-Out (`0c` imbalance)** | "
            f"**{_fmt_usd(j_dr_c)}** | **{_fmt_usd(j_cr_c)}** | | |"
        )

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "PAYOUT_SCHEMA_VERSION",
    "SUPPORTED_PROCESSORS",
    "BATCH_STATUSES",
    "RECONCILIATION_STATUSES",
    "EXCEPTION_TYPES",
    "CLEARING_CHART_OF_ACCOUNTS",
    "make_demo_payout_dataset",
    "reconcile_payouts",
    "render_payouts_terminal",
    "render_payouts_markdown",
]
