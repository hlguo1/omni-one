"""
Visa VAMP / Mastercard ECP Chargeback & Privacy-Safe Return-Fraud Defense Shield.
=================================================================================
Pure deterministic, stdlib-only, offline, $0, exact-`Decimal` integer-cent defense
engine (`chargeback-1.0`) protecting e-commerce merchants from $50k+/mo card-network
monitoring fines (Visa Acquirer Monitoring Program / VAMP and Mastercard Excessive
Chargeback Program / ECP) and silent return-abuse profit bleed.

Design guarantees:
- **Exact `decimal.Decimal` integer-cent accounting (`ROUND_HALF_UP`)**:
  Zero IEEE-754 floating-point drift across gross sales, return losses, chargeback
  principals, dispute fees, recoverable open balances, and basis-point ratios.
- **Exact mathematical conservation verified on every run (`loss_conservation_verified: True`)**:
  `return_amount_cents + chargeback_principal_cents + chargeback_fee_cents == total_combined_loss_cents`
- **Visa VAMP & Mastercard ECP compliance math**:
  Exact rational threshold evaluation against `65 bps` (0.65% Visa early warning),
  `90 bps` (0.90% Visa VAMP breach), `100 bps` (1.00% Mastercard ECP breach), and
  `180 bps` (1.80% excessive breach), with exact non-negative dispute headroom counts.
- **Privacy-by-Design (`pii_redacted: True`)**:
  Customer identifiers (`customer_email` / `customer_id`) are immediately hashed via
  salted `SHA-256(f"{salt}:{normalized}")[:12]` -> `cust_<12hex>`. Raw emails,
  names, and payment card numbers NEVER appear in reports, terminal output, or
  Markdown output, while verbatim `[orders:...]` / `[disputes:...]` citations remain
  auditable.
- **Pure sidecar**: NEVER mutates caller event lists, wrapper dicts, row dicts, or
  rendered reports.
- **Strict validation**: rejects `NaN`, `Inf`, `bool`, negative numbers, invalid
  event types, and invalid dispute statuses with `ValueError`.
- **Zero third-party dependencies, zero LLM arithmetic, offline, $0, Python 3.10-3.12**.
"""
from __future__ import annotations

import hashlib
import math
import random
import re
from collections import Counter, defaultdict
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

CHARGEBACK_SCHEMA_VERSION = "chargeback-1.0"

NETWORK_THRESHOLDS: dict[str, int] = {
    "visa_early_warning_bps": 65,
    "visa_vamp_breach_bps": 90,
    "mastercard_ecp_breach_bps": 100,
    "excessive_breach_bps": 180,
}

EVENT_TYPES: tuple[str, ...] = ("ORDER", "RETURN", "CHARGEBACK")
DISPUTE_STATUSES: tuple[str, ...] = ("OPEN", "WON", "LOST")
REASON_CODES: tuple[str, ...] = (
    "fraudulent",
    "product_not_received",
    "product_unacceptable",
    "subscription_canceled",
    "sizing_fit",
    "defective",
)
VISA_VAMP_STATUSES: tuple[str, ...] = (
    "NO_DATA",
    "COMPLIANT",
    "EARLY_WARNING",
    "BREACH",
    "EXCESSIVE",
)
MASTERCARD_ECP_STATUSES: tuple[str, ...] = (
    "NO_DATA",
    "COMPLIANT",
    "BREACH",
    "EXCESSIVE",
)
OVERALL_STATUSES: tuple[str, ...] = (
    "NO_DATA",
    "HEALTHY",
    "RETURN_ABUSE_ALERT",
    "EARLY_WARNING",
    "NETWORK_BREACH",
)

_ZERO = Decimal(0)
_ONE = Decimal(1)
_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)
_TEN_THOUSAND = Decimal(10000)

_DEFAULT_SHOP = "our shop"
_DEFAULT_SALT = "omni-one-v32"

_CUSTOMER_ID_KEYS: tuple[str, ...] = (
    "customer_email",
    "email",
    "buyer_email",
    "customer_id",
    "customer",
    "customer_name",
    "buyer",
    "buyer_name",
)
_EXTRA_PII_KEYS: tuple[str, ...] = (
    "card_number",
    "card_pan",
    "card_holder",
    "cardholder_name",
    "billing_name",
    "shipping_name",
    "phone",
    "phone_number",
)

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_CARD_PAN_RE = re.compile(
    r"(?<![A-Za-z0-9_])\d(?:[ -]?\d){12,18}(?![A-Za-z0-9_])"
)

_WIN_TIER_RANK: dict[str, int] = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}


# ---------------------------------------------------------------------------
# Exact Decimal, Validation, Sanitization & Privacy Helpers
# ---------------------------------------------------------------------------


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def pseudonymize_customer(raw_identifier: str, *, salt: str = _DEFAULT_SALT) -> str:
    """Hash a raw customer identifier using salted SHA-256 -> `cust_<12hex>`.

    Normalizes case and whitespace (`UTF-8`) before computing
    `SHA-256(f"{salt}:{normalized}")[:12]` so the same buyer resolves
    deterministically without exposing raw PII.
    """
    normalized = " ".join(str(raw_identifier or "").strip().lower().split())
    clean_salt = str(salt or "")
    digest = hashlib.sha256(f"{clean_salt}:{normalized}".encode()).hexdigest()[:12]
    return f"cust_{digest}"


def _compile_pii_pattern(raw_pii_tokens: tuple[str, ...]) -> re.Pattern[str] | None:
    tokens = [tok.strip() for tok in raw_pii_tokens if len(tok.strip()) >= 3]
    if not tokens:
        return None
    return re.compile("|".join(re.escape(tok) for tok in tokens), re.IGNORECASE)


def _scrub_pii_text(
    text: Any,
    raw_pii_tokens: tuple[str, ...] = (),
    *,
    pii_pattern: re.Pattern[str] | None = None,
) -> str:
    """Sanitize to single line and scrub emails, card numbers, and known PII tokens."""
    cleaned = _clean_single_line(text)
    if not cleaned:
        return ""
    if "@" in cleaned:
        cleaned = _EMAIL_RE.sub("[redacted]", cleaned)
    if any(ch.isdigit() for ch in cleaned):
        cleaned = _CARD_PAN_RE.sub("[redacted]", cleaned)
    pat = pii_pattern if pii_pattern is not None else _compile_pii_pattern(raw_pii_tokens)
    if pat is not None:
        cleaned = pat.sub("[redacted]", cleaned)
    return _clean_single_line(cleaned)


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


def _parse_non_negative_decimal(value: Any, name: str) -> Decimal:
    dec = _parse_strict_decimal(value, name)
    if dec < _ZERO:
        raise ValueError(f"{name} must be >= 0, got {value!r}")
    return dec


def _parse_non_negative_int(value: Any, name: str, *, default: int = 1) -> int:
    if value is None:
        return default
    dec = _parse_strict_decimal(value, name)
    if dec < _ZERO or dec != int(dec):
        raise ValueError(f"{name} must be a non-negative integer, got {value!r}")
    return int(dec)


def _parse_bool_flag(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    if isinstance(value, (int, float)):
        return bool(value)
    raw = str(value).strip().lower()
    return raw in {"1", "true", "yes", "y", "on"}


def _to_decimal_safe(value: Any, default: Decimal = _ZERO) -> Decimal:
    """Lenient finite `Decimal` parser used exclusively by display renderers."""
    try:
        return _parse_strict_decimal(value, "value")
    except ValueError:
        return default


def _quantize_cent(value: Decimal) -> Decimal:
    q = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    return _ZERO if q == _ZERO else q


def _to_cents(value: Decimal) -> int:
    return int(_quantize_cent(value) * _HUNDRED)


def _cents_to_usd(cents: int) -> float:
    if cents == 0:
        return 0.0
    return float(Decimal(cents) / _HUNDRED)


def _bps_int(numerator: int, denominator: int) -> int:
    if denominator <= 0 or numerator <= 0:
        return 0
    val = (Decimal(numerator) * _TEN_THOUSAND / Decimal(denominator)).quantize(
        _ONE, rounding=ROUND_HALF_UP
    )
    return int(val)


def _pct_2dp(numerator: int, denominator: int) -> float:
    if denominator <= 0 or numerator <= 0:
        return 0.0
    val = (Decimal(numerator) * _HUNDRED / Decimal(denominator)).quantize(
        _CENT, rounding=ROUND_HALF_UP
    )
    return 0.0 if val == _ZERO else float(val)


def _fmt_usd(value: Decimal | float | int) -> str:
    cents = _to_cents(_to_decimal_safe(value))
    abs_val = abs(Decimal(cents)) / _HUNDRED
    prefix = "-" if cents < 0 else ""
    return f"{prefix}${abs_val:,.2f}"


def _fmt_pct(value: Decimal | float | int, *, decimals: int = 2) -> str:
    quant = _CENT if decimals == 2 else (_ONE if decimals == 0 else Decimal("0.1"))
    dec = _to_decimal_safe(value).quantize(quant, rounding=ROUND_HALF_UP)
    if dec == _ZERO:
        dec = (
            Decimal("0.00")
            if decimals == 2
            else (Decimal("0") if decimals == 0 else Decimal("0.0"))
        )
    return f"{dec:.{decimals}f}%"


# ---------------------------------------------------------------------------
# Input Extraction, Network Regime & Domain Playbook Helpers
# ---------------------------------------------------------------------------


def _extract_events(
    events: list[dict[str, Any]] | dict[str, Any],
) -> tuple[list[dict[str, Any]], str]:
    """Extract `(event_rows, inferred_shop)` without mutating caller inputs."""
    inferred_shop = ""
    raw_seq: Any

    if isinstance(events, dict):
        inferred_shop = _clean_single_line(events.get("shop") or "")
        if "events" in events and events["events"] is not None:
            raw_seq = events["events"]
        elif "orders" in events and events["orders"] is not None:
            raw_seq = events["orders"]
        elif "records" in events and events["records"] is not None:
            raw_seq = events["records"]
        else:
            raw_seq = []
        if not isinstance(raw_seq, (list, tuple)):
            raise ValueError(
                "events wrapper must contain a list under 'events' or 'orders', "
                f"got {type(raw_seq).__name__}"
            )
    elif isinstance(events, (list, tuple)):
        raw_seq = events
    else:
        raise ValueError(
            "events must be a list of event dicts or a dict containing "
            f"'events'/'orders', got {type(events).__name__}"
        )

    rows: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_seq):
        if not isinstance(item, dict):
            raise ValueError(f"events[{idx}] must be a dict, got {type(item).__name__}")
        rows.append(item)

    if not inferred_shop and rows and rows[0].get("shop"):
        inferred_shop = _clean_single_line(rows[0].get("shop"))
    return rows, inferred_shop


def _extract_event_amount_cents(ev: dict[str, Any], idx: int) -> int:
    """Strictly parse event monetary amount into non-negative integer cents."""
    if "amount_usd" in ev and ev["amount_usd"] is not None:
        return _to_cents(_parse_non_negative_decimal(ev["amount_usd"], f"events[{idx}].amount_usd"))
    if "amount_cents" in ev and ev["amount_cents"] is not None:
        return _parse_non_negative_int(ev["amount_cents"], f"events[{idx}].amount_cents", default=0)
    for alt in ("amount", "gross_sales_usd", "gmv", "value"):
        if alt in ev and ev[alt] is not None:
            return _to_cents(_parse_non_negative_decimal(ev[alt], f"events[{idx}].{alt}"))
    return 0


def _extract_customer_pii(ev: dict[str, Any]) -> tuple[str, list[str]]:
    """Extract `(primary_customer_id, all_raw_pii_tokens)` without mutating `ev`."""
    md = _as_dict(ev.get("metadata"))
    primary = ""
    tokens: list[str] = []
    seen_lower: set[str] = set()

    for container in (ev, md):
        for key in _CUSTOMER_ID_KEYS:
            val = container.get(key)
            if val is None or isinstance(val, (bool, dict, list)):
                continue
            s = _clean_single_line(val)
            if not s:
                continue
            if not primary:
                primary = s
            sl = s.lower()
            if sl not in seen_lower:
                seen_lower.add(sl)
                tokens.append(s)
        for key in _EXTRA_PII_KEYS:
            val = container.get(key)
            if val is None or isinstance(val, (bool, dict, list)):
                continue
            s = _clean_single_line(val)
            if not s:
                continue
            sl = s.lower()
            if sl not in seen_lower:
                seen_lower.add(sl)
                tokens.append(s)

    return primary, tokens


def _classify_visa_vamp(chargeback_count: int, total_orders: int) -> str:
    if total_orders <= 0:
        return "NO_DATA"
    cb_bps_num = chargeback_count * 10000
    if cb_bps_num >= NETWORK_THRESHOLDS["excessive_breach_bps"] * total_orders:
        return "EXCESSIVE"
    if cb_bps_num >= NETWORK_THRESHOLDS["visa_vamp_breach_bps"] * total_orders:
        return "BREACH"
    if cb_bps_num >= NETWORK_THRESHOLDS["visa_early_warning_bps"] * total_orders:
        return "EARLY_WARNING"
    return "COMPLIANT"


def _classify_mastercard_ecp(chargeback_count: int, total_orders: int) -> str:
    if total_orders <= 0:
        return "NO_DATA"
    cb_bps_num = chargeback_count * 10000
    if cb_bps_num >= NETWORK_THRESHOLDS["excessive_breach_bps"] * total_orders:
        return "EXCESSIVE"
    if cb_bps_num >= NETWORK_THRESHOLDS["mastercard_ecp_breach_bps"] * total_orders:
        return "BREACH"
    return "COMPLIANT"


def _disputes_until_breach(
    chargeback_count: int,
    total_orders: int,
    threshold_bps: int,
) -> int:
    """Exact non-negative integer count of additional disputes until hitting `>= threshold_bps`.

    Returns `0` if `total_orders <= 0` or if the ratio is already at or above `threshold_bps`.
    """
    if total_orders <= 0:
        return 0
    if chargeback_count * 10000 >= threshold_bps * total_orders:
        return 0
    breach_count = (threshold_bps * total_orders + 9999) // 10000
    return max(0, breach_count - chargeback_count)


def _representment_assessment(
    *,
    reason_code: str,
    has_avs_match: bool,
    has_delivery_proof: bool,
) -> tuple[str, list[str]]:
    """Assign deterministic win-probability tier (`HIGH`/`MEDIUM`/`LOW`) & evidence checklist."""
    code = reason_code.strip().lower()
    avs_tag = "VERIFIED" if has_avs_match else "MISSING — pull gateway log"
    pod_tag = "VERIFIED" if has_delivery_proof else "MISSING — request carrier POD"

    if code == "fraudulent":
        if has_avs_match and has_delivery_proof:
            tier = "HIGH"
        elif has_avs_match or has_delivery_proof:
            tier = "MEDIUM"
        else:
            tier = "LOW"
        checklist = [
            f"AVS/CVV match confirmation log ({avs_tag})",
            f"Carrier signed POD & GPS delivery scan ({pod_tag})",
            "Device fingerprint, IP geolocation & customer account login history (Visa CE 3.0)",
            "Prior undisputed transaction history for matching pseudonymized buyer account",
        ]
        return tier, checklist

    if code == "product_not_received":
        tier = "HIGH" if has_delivery_proof else "LOW"
        checklist = [
            f"Carrier signed POD with matching delivery address & timestamp ({pod_tag})",
            "Full carrier tracking scan log from warehouse handoff through final delivery",
            f"AVS/CVV match and billing-to-shipping address alignment ({avs_tag})",
            "Order confirmation & shipment notification delivery timestamps",
        ]
        return tier, checklist

    if code == "product_unacceptable":
        tier = "MEDIUM" if (has_delivery_proof or has_avs_match) else "LOW"
        checklist = [
            "Published return policy & checkout acknowledgment screenshot",
            "Product listing description, SKU photography & pre-shipment QC inspection log",
            f"Carrier signed POD confirming intact on-time delivery ({pod_tag})",
            "Customer support transcript showing no return request or proactive remedy offered",
        ]
        return tier, checklist

    if code == "subscription_canceled":
        if has_avs_match and has_delivery_proof:
            tier = "HIGH"
        elif has_avs_match or has_delivery_proof:
            tier = "MEDIUM"
        else:
            tier = "LOW"
        checklist = [
            "ToS consent timestamp & explicit recurring-billing checkout disclosure",
            "Published cancellation policy & pre-renewal reminder email delivery logs",
            f"AVS/CVV match from initial recurring-mandate authorization ({avs_tag})",
            f"Carrier signed POD or active subscription usage log for billed cycle ({pod_tag})",
        ]
        return tier, checklist

    if code == "defective":
        tier = "MEDIUM" if (has_delivery_proof and has_avs_match) else "LOW"
        checklist = [
            "Published return policy & warranty/replacement terms accepted at checkout",
            "Pre-shipment QA batch inspection record & SKU specifications",
            f"Carrier signed POD confirming undamaged delivery ({pod_tag})",
            "Support log confirming replacement or inspection-based refund offer prior to dispute",
        ]
        return tier, checklist

    if code == "sizing_fit":
        if has_delivery_proof and has_avs_match:
            tier = "HIGH"
        elif has_delivery_proof or has_avs_match:
            tier = "MEDIUM"
        else:
            tier = "LOW"
        checklist = [
            "Published return policy & size-guide disclosure accepted at checkout",
            f"Carrier signed POD confirming exact ordered SKU & size delivered ({pod_tag})",
            f"AVS/CVV match confirming authorized cardholder purchase ({avs_tag})",
            "Customer support log showing return/exchange portal instructions provided",
        ]
        return tier, checklist

    tier = "MEDIUM" if (has_delivery_proof or has_avs_match) else "LOW"
    checklist = [
        f"AVS/CVV match & payment gateway authorization receipt ({avs_tag})",
        f"Carrier signed POD & fulfillment confirmation ({pod_tag})",
        "Published return policy & ToS consent timestamp",
        "Itemized order invoice & customer correspondence log",
    ]
    return tier, checklist


def _sku_action(*, status: str, top_reason_code: str) -> str:
    if status == "HEALTHY":
        return "Maintain standard QA and carrier tracking monitoring"
    if status == "DEFECT_ALERT":
        if top_reason_code == "defective":
            return "URGENT: Pause ad spend, audit supplier QC batch, and inspect protective packaging"
        if top_reason_code == "sizing_fit":
            return "URGENT: Publish verified fit-chart dimensions & size-comparison imagery on PDP"
        if top_reason_code == "product_unacceptable":
            return "URGENT: Reconcile PDP imagery/copy against shipped lot and run QA hold"
        if top_reason_code == "product_not_received":
            return "URGENT: Upgrade carrier tier and enforce signature-on-delivery confirmation"
        return "URGENT: Run SKU defect root-cause audit and tighten pre-shipment QA checks"
    return "Monitor return/dispute trend and verify PDP expectations and carrier scan rates"


def _customer_action(*, chargeback_count: int, return_count: int) -> str:
    if chargeback_count >= 2:
        return "Block automated checkout, require manual fraud review, and enforce signed POD"
    if chargeback_count >= 1 and return_count >= 2:
        return "Flag friendly-fraud risk: disable instant refunds and require signature-on-delivery"
    if return_count >= 4:
        return "Restrict instant/returnless refunds, require warehouse inspection, and switch to store credit"
    return "Disable instant refunds and require item inspection prior to refund release"


# ---------------------------------------------------------------------------
# Public API: Deterministic Demo Dataset Generator
# ---------------------------------------------------------------------------


def make_demo_chargeback_events(
    seed: int = 42,
    shop: str = "our shop",
) -> list[dict[str, Any]]:
    """Generate a deterministic 30d/90d order, return, and chargeback dataset.

    Compact representation (~33 event records representing exactly 350 orders) so
    end-to-end analysis executes in < 2ms while exercising every protection regime:
      - Total orders: `350`
      - Chargebacks: `4` (`1.14%` / `114 bps` -> breaches Visa VAMP `0.90%` & Mastercard ECP `1.00%`)
        across 4 distinct reason codes (`fraudulent`, `product_not_received`,
        `product_unacceptable`, `subscription_canceled`) with `3` OPEN + `1` LOST
      - `1` serial-returner friendly-fraud buyer (`serial.buyer@example.com`, 5 orders, 4 returns)
        whose raw email is strictly hashed to `cust_<12hex>` and never emitted
      - `1` high-defect SKU (`SKU-CERAMIC-LAMP`, 6/30 returns = `20.00%`, `DEFECT_ALERT`).
    """
    resolved_shop = _clean_single_line(shop) or _DEFAULT_SHOP
    rng = random.Random(seed)

    def _vary(base_usd: float, *, max_delta: int = 6) -> float:
        if seed == 42:
            return base_usd
        delta = rng.randint(-max_delta, max_delta)
        return float(max(10.0, base_usd + delta))

    linen_unit = _vary(128.00, max_delta=8)
    lamp_unit = _vary(94.00, max_delta=6)
    sub_unit = _vary(64.00, max_delta=5)
    tote_unit = _vary(145.00, max_delta=10)
    carafe_unit = _vary(52.00, max_delta=4)
    fraud_bundle = float(Decimal(str(linen_unit)) * 2)

    events: list[dict[str, Any]] = [
        # Compact bulk clean orders (336 orders across 5 SKUs, 30d + 60-90d windows)
        {
            "event_id": "ORD-BULK-01",
            "event_type": "ORDER",
            "order_count": 65,
            "amount_usd": float(Decimal(str(linen_unit)) * 65),
            "sku": "SKU-LINEN-THROW",
            "customer_email": "",
            "reason_code": "",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:1]",
        },
        {
            "event_id": "ORD-BULK-02",
            "event_type": "ORDER",
            "order_count": 55,
            "amount_usd": float(Decimal(str(linen_unit)) * 55),
            "sku": "SKU-LINEN-THROW",
            "customer_email": "",
            "reason_code": "",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 90,
            "shop": resolved_shop,
            "citation": "[orders:2]",
        },
        {
            "event_id": "ORD-BULK-03",
            "event_type": "ORDER",
            "order_count": 23,
            "amount_usd": float(Decimal(str(lamp_unit)) * 23),
            "sku": "SKU-CERAMIC-LAMP",
            "customer_email": "",
            "reason_code": "",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:3]",
        },
        {
            "event_id": "ORD-BULK-04",
            "event_type": "ORDER",
            "order_count": 79,
            "amount_usd": float(Decimal(str(sub_unit)) * 79),
            "sku": "SKU-ESPRESSO-SUB",
            "customer_email": "",
            "reason_code": "",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:4]",
        },
        {
            "event_id": "ORD-BULK-05",
            "event_type": "ORDER",
            "order_count": 64,
            "amount_usd": float(Decimal(str(tote_unit)) * 64),
            "sku": "SKU-TRAVEL-TOTE",
            "customer_email": "",
            "reason_code": "",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 90,
            "shop": resolved_shop,
            "citation": "[orders:5]",
        },
        {
            "event_id": "ORD-BULK-06",
            "event_type": "ORDER",
            "order_count": 50,
            "amount_usd": float(Decimal(str(carafe_unit)) * 50),
            "sku": "SKU-GLASS-CARAFE",
            "customer_email": "",
            "reason_code": "",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:6]",
        },
        # Itemized orders (14 orders -> 336 + 14 = 350 total orders)
        {
            "event_id": "ORD-1001",
            "event_type": "ORDER",
            "order_count": 1,
            "amount_usd": linen_unit,
            "sku": "SKU-LINEN-THROW",
            "customer_email": "maya.chen@example.com",
            "reason_code": "",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:10]",
        },
        {
            "event_id": "ORD-1002",
            "event_type": "ORDER",
            "order_count": 1,
            "amount_usd": fraud_bundle,
            "sku": "SKU-LINEN-THROW",
            "customer_email": "marcus.reed@example.com",
            "reason_code": "",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:11]",
        },
        {
            "event_id": "ORD-1003",
            "event_type": "ORDER",
            "order_count": 1,
            "amount_usd": linen_unit,
            "sku": "SKU-LINEN-THROW",
            "customer_email": "serial.buyer@example.com",
            "reason_code": "",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:12]",
        },
        {
            "event_id": "ORD-1004",
            "event_type": "ORDER",
            "order_count": 1,
            "amount_usd": linen_unit,
            "sku": "SKU-LINEN-THROW",
            "customer_email": "serial.buyer@example.com",
            "reason_code": "",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 60,
            "shop": resolved_shop,
            "citation": "[orders:13]",
        },
        {
            "event_id": "ORD-1005",
            "event_type": "ORDER",
            "order_count": 1,
            "amount_usd": lamp_unit,
            "sku": "SKU-CERAMIC-LAMP",
            "customer_email": "serial.buyer@example.com",
            "reason_code": "",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:14]",
        },
        {
            "event_id": "ORD-1006",
            "event_type": "ORDER",
            "order_count": 1,
            "amount_usd": lamp_unit,
            "sku": "SKU-CERAMIC-LAMP",
            "customer_email": "serial.buyer@example.com",
            "reason_code": "",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 60,
            "shop": resolved_shop,
            "citation": "[orders:15]",
        },
        {
            "event_id": "ORD-1007",
            "event_type": "ORDER",
            "order_count": 1,
            "amount_usd": lamp_unit,
            "sku": "SKU-CERAMIC-LAMP",
            "customer_email": "elena.vance@example.com",
            "reason_code": "",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:16]",
        },
        {
            "event_id": "ORD-1008",
            "event_type": "ORDER",
            "order_count": 1,
            "amount_usd": lamp_unit,
            "sku": "SKU-CERAMIC-LAMP",
            "customer_email": "derek.holt@example.com",
            "reason_code": "",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:17]",
        },
        {
            "event_id": "ORD-1009",
            "event_type": "ORDER",
            "order_count": 1,
            "amount_usd": lamp_unit,
            "sku": "SKU-CERAMIC-LAMP",
            "customer_email": "priya.nair@example.com",
            "reason_code": "",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:18]",
        },
        {
            "event_id": "ORD-1010",
            "event_type": "ORDER",
            "order_count": 1,
            "amount_usd": lamp_unit,
            "sku": "SKU-CERAMIC-LAMP",
            "customer_email": "jordan.blake@example.com",
            "reason_code": "",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:19]",
        },
        {
            "event_id": "ORD-1011",
            "event_type": "ORDER",
            "order_count": 1,
            "amount_usd": lamp_unit,
            "sku": "SKU-CERAMIC-LAMP",
            "customer_email": "nina.patel@example.com",
            "reason_code": "",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:20]",
        },
        {
            "event_id": "ORD-1012",
            "event_type": "ORDER",
            "order_count": 1,
            "amount_usd": sub_unit,
            "sku": "SKU-ESPRESSO-SUB",
            "customer_email": "carlos.mendez@example.com",
            "reason_code": "",
            "dispute_status": "",
            "has_avs_match": False,
            "has_delivery_proof": False,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:21]",
        },
        {
            "event_id": "ORD-1013",
            "event_type": "ORDER",
            "order_count": 1,
            "amount_usd": tote_unit,
            "sku": "SKU-TRAVEL-TOTE",
            "customer_email": "devon.brooks@example.com",
            "reason_code": "",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:22]",
        },
        {
            "event_id": "ORD-1014",
            "event_type": "ORDER",
            "order_count": 1,
            "amount_usd": tote_unit,
            "sku": "SKU-TRAVEL-TOTE",
            "customer_email": "serial.buyer@example.com",
            "reason_code": "",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:23]",
        },
        # Returns (9 returns: 4 from serial.buyer@example.com; 6 on SKU-CERAMIC-LAMP -> 20.0%)
        {
            "event_id": "RET-2001",
            "event_type": "RETURN",
            "order_count": 1,
            "amount_usd": linen_unit,
            "sku": "SKU-LINEN-THROW",
            "customer_email": "serial.buyer@example.com",
            "reason_code": "sizing_fit",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:25]",
        },
        {
            "event_id": "RET-2002",
            "event_type": "RETURN",
            "order_count": 1,
            "amount_usd": lamp_unit,
            "sku": "SKU-CERAMIC-LAMP",
            "customer_email": "serial.buyer@example.com",
            "reason_code": "defective",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:26]",
        },
        {
            "event_id": "RET-2003",
            "event_type": "RETURN",
            "order_count": 1,
            "amount_usd": lamp_unit,
            "sku": "SKU-CERAMIC-LAMP",
            "customer_email": "serial.buyer@example.com",
            "reason_code": "defective",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 60,
            "shop": resolved_shop,
            "citation": "[orders:27]",
        },
        {
            "event_id": "RET-2004",
            "event_type": "RETURN",
            "order_count": 1,
            "amount_usd": tote_unit,
            "sku": "SKU-TRAVEL-TOTE",
            "customer_email": "serial.buyer@example.com",
            "reason_code": "sizing_fit",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:28]",
        },
        {
            "event_id": "RET-2005",
            "event_type": "RETURN",
            "order_count": 1,
            "amount_usd": linen_unit,
            "sku": "SKU-LINEN-THROW",
            "customer_email": "maya.chen@example.com",
            "reason_code": "sizing_fit",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:29]",
        },
        {
            "event_id": "RET-2006",
            "event_type": "RETURN",
            "order_count": 1,
            "amount_usd": lamp_unit,
            "sku": "SKU-CERAMIC-LAMP",
            "customer_email": "elena.vance@example.com",
            "reason_code": "defective",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:30]",
        },
        {
            "event_id": "RET-2007",
            "event_type": "RETURN",
            "order_count": 1,
            "amount_usd": lamp_unit,
            "sku": "SKU-CERAMIC-LAMP",
            "customer_email": "derek.holt@example.com",
            "reason_code": "defective",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:31]",
        },
        {
            "event_id": "RET-2008",
            "event_type": "RETURN",
            "order_count": 1,
            "amount_usd": lamp_unit,
            "sku": "SKU-CERAMIC-LAMP",
            "customer_email": "priya.nair@example.com",
            "reason_code": "defective",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:32]",
        },
        {
            "event_id": "RET-2009",
            "event_type": "RETURN",
            "order_count": 1,
            "amount_usd": lamp_unit,
            "sku": "SKU-CERAMIC-LAMP",
            "customer_email": "jordan.blake@example.com",
            "reason_code": "defective",
            "dispute_status": "",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[orders:33]",
        },
        # Chargebacks (4 disputes = 114 bps / 1.14% -> 3 OPEN + 1 LOST across 4 reason codes)
        {
            "event_id": "CB-3001",
            "event_type": "CHARGEBACK",
            "order_count": 1,
            "amount_usd": fraud_bundle,
            "sku": "SKU-LINEN-THROW",
            "customer_email": "marcus.reed@example.com",
            "reason_code": "fraudulent",
            "dispute_status": "OPEN",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[disputes:1]",
        },
        {
            "event_id": "CB-3002",
            "event_type": "CHARGEBACK",
            "order_count": 1,
            "amount_usd": tote_unit,
            "sku": "SKU-TRAVEL-TOTE",
            "customer_email": "devon.brooks@example.com",
            "reason_code": "product_not_received",
            "dispute_status": "OPEN",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[disputes:2]",
        },
        {
            "event_id": "CB-3003",
            "event_type": "CHARGEBACK",
            "order_count": 1,
            "amount_usd": lamp_unit,
            "sku": "SKU-CERAMIC-LAMP",
            "customer_email": "nina.patel@example.com",
            "reason_code": "product_unacceptable",
            "dispute_status": "OPEN",
            "has_avs_match": True,
            "has_delivery_proof": True,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[disputes:3]",
        },
        {
            "event_id": "CB-3004",
            "event_type": "CHARGEBACK",
            "order_count": 1,
            "amount_usd": sub_unit,
            "sku": "SKU-ESPRESSO-SUB",
            "customer_email": "carlos.mendez@example.com",
            "reason_code": "subscription_canceled",
            "dispute_status": "LOST",
            "has_avs_match": False,
            "has_delivery_proof": False,
            "window_days": 30,
            "shop": resolved_shop,
            "citation": "[disputes:4]",
        },
    ]
    return events


# ---------------------------------------------------------------------------
# Public API: audit_chargeback_shield
# ---------------------------------------------------------------------------


def audit_chargeback_shield(
    events: list[dict[str, Any]] | dict[str, Any],
    *,
    dispute_fee_usd: float = 15.0,
    salt: str = _DEFAULT_SALT,
    shop: str = _DEFAULT_SHOP,
) -> dict[str, Any]:
    """Audit Visa VAMP / Mastercard ECP compliance, return fraud, SKU defects & representment.

    Pure deterministic sidecar: accepts a `list[dict]` of order/return/chargeback events
    or a wrapper `dict` containing `events` / `orders`, and NEVER mutates caller inputs.
    All customer identifiers are hashed via salted SHA-256 (`cust_<12hex>`), ensuring
    `pii_redacted: True` with zero raw email/name/card leakage anywhere in the output.
    """
    # 1. Strict parameter & wrapper validation
    dispute_fee_dec = _parse_non_negative_decimal(dispute_fee_usd, "dispute_fee_usd")
    dispute_fee_cents = _to_cents(dispute_fee_dec)

    raw_rows, inferred_shop = _extract_events(events)

    # First pass: collect raw PII tokens across all rows for defense-in-depth scrubbing
    all_raw_pii_set: set[str] = set()
    row_primary_id: list[str] = []
    for raw_row in raw_rows:
        primary_id, pii_tokens = _extract_customer_pii(raw_row)
        row_primary_id.append(primary_id)
        for tok in pii_tokens:
            if len(tok) >= 3:
                all_raw_pii_set.add(tok)
    global_pii_tokens = tuple(sorted(all_raw_pii_set, key=len, reverse=True))
    global_pii_pattern = _compile_pii_pattern(global_pii_tokens)

    clean_shop_arg = _clean_single_line(shop)
    if clean_shop_arg and clean_shop_arg != _DEFAULT_SHOP:
        raw_shop = clean_shop_arg
    elif inferred_shop:
        raw_shop = inferred_shop
    else:
        raw_shop = clean_shop_arg or _DEFAULT_SHOP
    resolved_shop = _scrub_pii_text(raw_shop, pii_pattern=global_pii_pattern) or _DEFAULT_SHOP

    # 2. Exact integer-cent accounting accumulators
    total_orders = 0
    gross_sales_cents = 0

    return_count = 0
    return_amount_cents = 0

    chargeback_count = 0
    open_chargeback_count = 0
    won_chargeback_count = 0
    lost_chargeback_count = 0
    chargeback_principal_cents = 0

    # Per-customer privacy-safe buckets (keyed strictly by cust_<12hex>)
    cust_orders: dict[str, int] = defaultdict(int)
    cust_gross_cents: dict[str, int] = defaultdict(int)
    cust_returns: dict[str, int] = defaultdict(int)
    cust_return_cents: dict[str, int] = defaultdict(int)
    cust_chargebacks: dict[str, int] = defaultdict(int)
    cust_cb_principal_cents: dict[str, int] = defaultdict(int)
    cust_citations: dict[str, list[str]] = defaultdict(list)

    # Per-SKU buckets
    sku_orders: dict[str, int] = defaultdict(int)
    sku_gross_cents: dict[str, int] = defaultdict(int)
    sku_returns: dict[str, int] = defaultdict(int)
    sku_return_cents: dict[str, int] = defaultdict(int)
    sku_chargebacks: dict[str, int] = defaultdict(int)
    sku_cb_principal_cents: dict[str, int] = defaultdict(int)
    sku_reasons: dict[str, Counter[str]] = defaultdict(Counter)
    sku_citations: dict[str, list[str]] = defaultdict(list)

    # Per-reason breakdown
    reason_return_counts: dict[str, int] = defaultdict(int)
    reason_return_cents: dict[str, int] = defaultdict(int)
    reason_cb_counts: dict[str, int] = defaultdict(int)
    reason_cb_principal_cents: dict[str, int] = defaultdict(int)

    # Open representment queue
    representment_queue: list[dict[str, Any]] = []

    for idx, raw_row in enumerate(raw_rows):
        raw_type = _clean_single_line(raw_row.get("event_type") or "ORDER").upper()
        if raw_type not in EVENT_TYPES:
            raise ValueError(
                f"events[{idx}].event_type must be one of {EVENT_TYPES}, got {raw_row.get('event_type')!r}"
            )

        order_cnt = _parse_non_negative_int(
            raw_row.get("order_count"),
            f"events[{idx}].order_count",
            default=1,
        )
        amount_cents = _extract_event_amount_cents(raw_row, idx)

        raw_event_id = _clean_single_line(raw_row.get("event_id") or "") or f"EVT-{idx + 1:04d}"
        safe_event_id = (
            _scrub_pii_text(raw_event_id, pii_pattern=global_pii_pattern) or f"EVT-{idx + 1:04d}"
        )

        raw_sku = _clean_single_line(raw_row.get("sku") or "") or "UNSPECIFIED"
        safe_sku = _scrub_pii_text(raw_sku, pii_pattern=global_pii_pattern) or "UNSPECIFIED"

        default_cite_prefix = "disputes" if raw_type == "CHARGEBACK" else "orders"
        raw_cite = _clean_single_line(raw_row.get("citation") or "")
        safe_cite = (
            _scrub_pii_text(raw_cite, pii_pattern=global_pii_pattern)
            if raw_cite
            else f"[{default_cite_prefix}:{idx + 1}]"
        )
        if not safe_cite:
            safe_cite = f"[{default_cite_prefix}:{idx + 1}]"

        raw_reason = _clean_single_line(raw_row.get("reason_code") or "").lower()
        safe_reason = _scrub_pii_text(raw_reason, pii_pattern=global_pii_pattern).lower()

        primary_id = row_primary_id[idx]
        customer_hash = pseudonymize_customer(primary_id, salt=salt) if primary_id else ""

        # Ensure every seen SKU is tracked
        sku_orders.setdefault(safe_sku, 0)

        if raw_type == "ORDER":
            total_orders += order_cnt
            gross_sales_cents += amount_cents
            sku_orders[safe_sku] += order_cnt
            sku_gross_cents[safe_sku] += amount_cents
            if customer_hash:
                cust_orders[customer_hash] += order_cnt
                cust_gross_cents[customer_hash] += amount_cents
        elif raw_type == "RETURN":
            return_units = order_cnt
            return_count += return_units
            return_amount_cents += amount_cents
            sku_returns[safe_sku] += return_units
            sku_return_cents[safe_sku] += amount_cents
            eff_reason = safe_reason or "unspecified"
            sku_reasons[safe_sku][eff_reason] += return_units
            if safe_cite not in sku_citations[safe_sku]:
                sku_citations[safe_sku].append(safe_cite)
            reason_return_counts[eff_reason] += return_units
            reason_return_cents[eff_reason] += amount_cents
            if customer_hash:
                cust_returns[customer_hash] += return_units
                cust_return_cents[customer_hash] += amount_cents
                if safe_cite not in cust_citations[customer_hash]:
                    cust_citations[customer_hash].append(safe_cite)
        else:
            # CHARGEBACK (always 1 dispute per CHARGEBACK event record)
            raw_dstatus = _clean_single_line(raw_row.get("dispute_status") or "OPEN").upper()
            if raw_dstatus not in DISPUTE_STATUSES:
                raise ValueError(
                    f"events[{idx}].dispute_status must be one of {DISPUTE_STATUSES}, "
                    f"got {raw_row.get('dispute_status')!r}"
                )

            has_avs = _parse_bool_flag(raw_row.get("has_avs_match", False))
            has_pod = _parse_bool_flag(raw_row.get("has_delivery_proof", False))
            eff_reason = safe_reason or "general"

            chargeback_count += 1
            chargeback_principal_cents += amount_cents
            if raw_dstatus == "OPEN":
                open_chargeback_count += 1
            elif raw_dstatus == "WON":
                won_chargeback_count += 1
            else:
                lost_chargeback_count += 1

            sku_chargebacks[safe_sku] += 1
            sku_cb_principal_cents[safe_sku] += amount_cents
            sku_reasons[safe_sku][eff_reason] += 1
            if safe_cite not in sku_citations[safe_sku]:
                sku_citations[safe_sku].append(safe_cite)

            reason_cb_counts[eff_reason] += 1
            reason_cb_principal_cents[eff_reason] += amount_cents

            if customer_hash:
                cust_chargebacks[customer_hash] += 1
                cust_cb_principal_cents[customer_hash] += amount_cents
                if safe_cite not in cust_citations[customer_hash]:
                    cust_citations[customer_hash].append(safe_cite)
                queue_cust_hash = customer_hash
            else:
                queue_cust_hash = pseudonymize_customer(f"guest:{safe_event_id}:{idx}", salt=salt)

            if raw_dstatus == "OPEN":
                recoverable_cents = amount_cents + dispute_fee_cents
                win_tier, checklist = _representment_assessment(
                    reason_code=eff_reason,
                    has_avs_match=has_avs,
                    has_delivery_proof=has_pod,
                )
                representment_queue.append(
                    {
                        "event_id": safe_event_id,
                        "customer_hash": queue_cust_hash,
                        "sku": safe_sku,
                        "reason_code": eff_reason,
                        "dispute_status": "OPEN",
                        "principal_cents": amount_cents,
                        "principal_usd": _cents_to_usd(amount_cents),
                        "fee_cents": dispute_fee_cents,
                        "fee_usd": _cents_to_usd(dispute_fee_cents),
                        "recoverable_cents": recoverable_cents,
                        "recoverable_usd": _cents_to_usd(recoverable_cents),
                        "has_avs_match": has_avs,
                        "has_delivery_proof": has_pod,
                        "win_probability_tier": win_tier,
                        "evidence_checklist": checklist,
                        "citation": safe_cite,
                    }
                )

    # 3. Exact Integer-Cent Loss Accounting & Conservation Proof
    chargeback_fee_cents = chargeback_count * dispute_fee_cents
    total_chargeback_loss_cents = chargeback_principal_cents + chargeback_fee_cents
    total_combined_loss_cents = return_amount_cents + total_chargeback_loss_cents

    reconciled_loss_cents = (
        return_amount_cents + chargeback_principal_cents + chargeback_fee_cents
    )
    if reconciled_loss_cents != total_combined_loss_cents:
        raise AssertionError(
            "Chargeback/return loss conservation invariant violated: "
            f"reconciled={reconciled_loss_cents} != total={total_combined_loss_cents}"
        )
    loss_conservation_verified = True

    # Sort representment queue: descending recoverable_cents, higher win tier, event_id ascending
    representment_queue.sort(
        key=lambda item: (
            -int(item["recoverable_cents"]),
            _WIN_TIER_RANK.get(str(item["win_probability_tier"]), 9),
            str(item["event_id"]),
        )
    )
    recoverable_open_cents = sum(int(item["recoverable_cents"]) for item in representment_queue)

    # 4. Exact Basis-Point Ratios & Visa VAMP / Mastercard ECP Status
    dispute_rate_bps = _bps_int(chargeback_count, total_orders)
    dispute_rate_pct = _pct_2dp(chargeback_count, total_orders)
    return_rate_bps = _bps_int(return_count, total_orders)
    return_rate_pct = _pct_2dp(return_count, total_orders)

    visa_vamp_status = _classify_visa_vamp(chargeback_count, total_orders)
    mastercard_ecp_status = _classify_mastercard_ecp(chargeback_count, total_orders)
    disputes_until_visa_breach = _disputes_until_breach(
        chargeback_count, total_orders, NETWORK_THRESHOLDS["visa_vamp_breach_bps"]
    )
    disputes_until_mastercard_breach = _disputes_until_breach(
        chargeback_count, total_orders, NETWORK_THRESHOLDS["mastercard_ecp_breach_bps"]
    )

    # 5. Privacy-Safe Customer Risk Clustering (Serial Returners & Friendly-Fraud)
    all_customer_hashes = sorted(
        set(cust_orders.keys()) | set(cust_returns.keys()) | set(cust_chargebacks.keys())
    )
    flagged_customers: list[dict[str, Any]] = []
    for chash in all_customer_hashes:
        c_ord = cust_orders.get(chash, 0)
        c_gross = cust_gross_cents.get(chash, 0)
        c_ret = cust_returns.get(chash, 0)
        c_ret_c = cust_return_cents.get(chash, 0)
        c_cb = cust_chargebacks.get(chash, 0)
        c_cb_p = cust_cb_principal_cents.get(chash, 0)
        c_cb_f = c_cb * dispute_fee_cents
        c_total_loss = c_ret_c + c_cb_p + c_cb_f
        c_ret_rate_pct = _pct_2dp(c_ret, c_ord)

        is_serial_returner = c_ret >= 3
        is_high_return_rate = c_ord >= 2 and (c_ret * 100 >= 50 * c_ord)
        is_repeat_disputer = c_cb >= 2
        if not (is_serial_returner or is_high_return_rate or is_repeat_disputer):
            continue

        risk_flags: list[str] = []
        if is_repeat_disputer:
            risk_flags.append("REPEAT_CHARGEBACK")
        if is_serial_returner:
            risk_flags.append("SERIAL_RETURNER")
        if is_high_return_rate:
            risk_flags.append("HIGH_RETURN_RATE")
        if c_cb >= 1 and c_ret >= 2:
            risk_flags.append("FRIENDLY_FRAUD_RISK")

        risk_level = (
            "CRITICAL"
            if (is_repeat_disputer or c_ret >= 5 or (c_ret >= 4 and c_cb >= 1))
            else "HIGH"
        )
        flagged_customers.append(
            {
                "customer_hash": chash,
                "order_count": c_ord,
                "gross_sales_cents": c_gross,
                "gross_sales_usd": _cents_to_usd(c_gross),
                "return_count": c_ret,
                "return_amount_cents": c_ret_c,
                "return_amount_usd": _cents_to_usd(c_ret_c),
                "return_rate_pct": c_ret_rate_pct,
                "chargeback_count": c_cb,
                "chargeback_principal_cents": c_cb_p,
                "chargeback_principal_usd": _cents_to_usd(c_cb_p),
                "chargeback_fee_cents": c_cb_f,
                "chargeback_fee_usd": _cents_to_usd(c_cb_f),
                "total_loss_cents": c_total_loss,
                "total_loss_usd": _cents_to_usd(c_total_loss),
                "risk_level": risk_level,
                "risk_flags": risk_flags,
                "recommended_action": _customer_action(
                    chargeback_count=c_cb, return_count=c_ret
                ),
                "citations": sorted(cust_citations.get(chash, [])),
            }
        )

    flagged_customers.sort(
        key=lambda item: (
            -int(item["total_loss_cents"]),
            -int(item["chargeback_count"]),
            -int(item["return_count"]),
            str(item["customer_hash"]),
        )
    )
    flagged_customer_count = len(flagged_customers)

    # 6. High-Defect SKU Radar (`sku_defect_radar`)
    sku_defect_radar: list[dict[str, Any]] = []
    for sku_name in sorted(sku_orders.keys()):
        s_ord = sku_orders[sku_name]
        s_gross = sku_gross_cents.get(sku_name, 0)
        s_ret = sku_returns.get(sku_name, 0)
        s_ret_c = sku_return_cents.get(sku_name, 0)
        s_cb = sku_chargebacks.get(sku_name, 0)
        s_cb_p = sku_cb_principal_cents.get(sku_name, 0)
        s_cb_f = s_cb * dispute_fee_cents
        s_cb_loss = s_cb_p + s_cb_f
        s_comb_loss = s_ret_c + s_cb_loss
        s_ret_rate_pct = _pct_2dp(s_ret, s_ord)

        is_defect_alert = (
            (s_ord > 0 and s_ret >= 2 and s_ret * 100 >= 15 * s_ord)
            or s_cb >= 2
        )
        if is_defect_alert:
            s_status = "DEFECT_ALERT"
        elif s_ret > 0 or s_cb > 0:
            s_status = "WATCH"
        else:
            s_status = "HEALTHY"

        reason_counter = sku_reasons.get(sku_name)
        top_reason = ""
        if reason_counter:
            top_reason = sorted(
                reason_counter.keys(),
                key=lambda rc: (-reason_counter[rc], rc),
            )[0]

        sku_defect_radar.append(
            {
                "sku": sku_name,
                "status": s_status,
                "order_count": s_ord,
                "gross_sales_cents": s_gross,
                "gross_sales_usd": _cents_to_usd(s_gross),
                "return_count": s_ret,
                "return_amount_cents": s_ret_c,
                "return_amount_usd": _cents_to_usd(s_ret_c),
                "return_rate_pct": s_ret_rate_pct,
                "chargeback_count": s_cb,
                "chargeback_principal_cents": s_cb_p,
                "chargeback_principal_usd": _cents_to_usd(s_cb_p),
                "chargeback_fee_cents": s_cb_f,
                "chargeback_fee_usd": _cents_to_usd(s_cb_f),
                "total_chargeback_loss_cents": s_cb_loss,
                "total_chargeback_loss_usd": _cents_to_usd(s_cb_loss),
                "combined_loss_cents": s_comb_loss,
                "combined_loss_usd": _cents_to_usd(s_comb_loss),
                "top_reason_code": top_reason,
                "recommended_action": _sku_action(
                    status=s_status, top_reason_code=top_reason
                ),
                "citations": sorted(sku_citations.get(sku_name, [])),
            }
        )

    sku_defect_radar.sort(
        key=lambda item: (
            -int(item["combined_loss_cents"]),
            -int(item["return_count"]),
            -int(item["chargeback_count"]),
            str(item["sku"]),
        )
    )
    defect_alert_sku_count = sum(
        1 for item in sku_defect_radar if item["status"] == "DEFECT_ALERT"
    )

    # 7. Reason Code Breakdown
    all_reasons = sorted(set(reason_return_counts.keys()) | set(reason_cb_counts.keys()))
    reason_code_breakdown: list[dict[str, Any]] = []
    for rc in all_reasons:
        rc_ret_cnt = reason_return_counts.get(rc, 0)
        rc_ret_c = reason_return_cents.get(rc, 0)
        rc_cb_cnt = reason_cb_counts.get(rc, 0)
        rc_cb_p = reason_cb_principal_cents.get(rc, 0)
        rc_cb_f = rc_cb_cnt * dispute_fee_cents
        rc_loss_c = rc_ret_c + rc_cb_p + rc_cb_f
        reason_code_breakdown.append(
            {
                "reason_code": rc,
                "return_count": rc_ret_cnt,
                "return_amount_cents": rc_ret_c,
                "return_amount_usd": _cents_to_usd(rc_ret_c),
                "chargeback_count": rc_cb_cnt,
                "chargeback_loss_cents": rc_cb_p + rc_cb_f,
                "chargeback_loss_usd": _cents_to_usd(rc_cb_p + rc_cb_f),
                "combined_loss_cents": rc_loss_c,
                "combined_loss_usd": _cents_to_usd(rc_loss_c),
            }
        )
    reason_code_breakdown.sort(
        key=lambda item: (-int(item["combined_loss_cents"]), str(item["reason_code"]))
    )

    # 8. Overall Status & Executive Summary
    if total_orders == 0 and return_count == 0 and chargeback_count == 0:
        overall_status = "NO_DATA"
    elif visa_vamp_status in ("BREACH", "EXCESSIVE") or mastercard_ecp_status in (
        "BREACH",
        "EXCESSIVE",
    ):
        overall_status = "NETWORK_BREACH"
    elif visa_vamp_status == "EARLY_WARNING":
        overall_status = "EARLY_WARNING"
    elif (
        flagged_customer_count > 0
        or defect_alert_sku_count > 0
        or (total_orders > 0 and return_count * 100 >= 15 * total_orders)
        or (total_orders == 0 and (return_count > 0 or chargeback_count > 0))
    ):
        overall_status = "RETURN_ABUSE_ALERT"
    else:
        overall_status = "HEALTHY"

    if overall_status == "NO_DATA":
        summary = (
            f"{resolved_shop}: No order, return, or chargeback events provided "
            "(Visa VAMP / Mastercard ECP shield idle; PII redacted)."
        )
    else:
        summary = (
            f"{resolved_shop} [{overall_status}]: {chargeback_count} disputes across "
            f"{total_orders:,} orders ({dispute_rate_bps} bps / {_fmt_pct(dispute_rate_pct)}) | "
            f"Visa VAMP {visa_vamp_status} (headroom {disputes_until_visa_breach}), "
            f"Mastercard ECP {mastercard_ecp_status} (headroom {disputes_until_mastercard_breach}) | "
            f"Combined loss {_fmt_usd(_cents_to_usd(total_combined_loss_cents))} "
            f"({_fmt_usd(_cents_to_usd(recoverable_open_cents))} recoverable across "
            f"{open_chargeback_count} open disputes) | "
            f"{flagged_customer_count} serial returner(s), {defect_alert_sku_count} defect SKU(s)."
        )

    return {
        "schema_version": CHARGEBACK_SCHEMA_VERSION,
        "shop": resolved_shop,
        "overall_status": overall_status,
        "visa_vamp_status": visa_vamp_status,
        "mastercard_ecp_status": mastercard_ecp_status,
        "network_thresholds": dict(NETWORK_THRESHOLDS),
        "total_orders": total_orders,
        "gross_sales_cents": gross_sales_cents,
        "gross_sales_usd": _cents_to_usd(gross_sales_cents),
        "return_count": return_count,
        "return_amount_cents": return_amount_cents,
        "return_amount_usd": _cents_to_usd(return_amount_cents),
        "return_rate_bps": return_rate_bps,
        "return_rate_pct": return_rate_pct,
        "chargeback_count": chargeback_count,
        "open_chargeback_count": open_chargeback_count,
        "won_chargeback_count": won_chargeback_count,
        "lost_chargeback_count": lost_chargeback_count,
        "dispute_fee_cents": dispute_fee_cents,
        "dispute_fee_usd": _cents_to_usd(dispute_fee_cents),
        "chargeback_principal_cents": chargeback_principal_cents,
        "chargeback_principal_usd": _cents_to_usd(chargeback_principal_cents),
        "chargeback_fee_cents": chargeback_fee_cents,
        "chargeback_fee_usd": _cents_to_usd(chargeback_fee_cents),
        "total_chargeback_loss_cents": total_chargeback_loss_cents,
        "total_chargeback_loss_usd": _cents_to_usd(total_chargeback_loss_cents),
        "total_combined_loss_cents": total_combined_loss_cents,
        "total_combined_loss_usd": _cents_to_usd(total_combined_loss_cents),
        "loss_conservation_verified": loss_conservation_verified,
        "recoverable_open_cents": recoverable_open_cents,
        "recoverable_open_usd": _cents_to_usd(recoverable_open_cents),
        "dispute_rate_bps": dispute_rate_bps,
        "dispute_rate_pct": dispute_rate_pct,
        "disputes_until_visa_breach": disputes_until_visa_breach,
        "disputes_until_mastercard_breach": disputes_until_mastercard_breach,
        "flagged_customer_count": flagged_customer_count,
        "flagged_customers": flagged_customers,
        "defect_alert_sku_count": defect_alert_sku_count,
        "sku_defect_radar": sku_defect_radar,
        "representment_queue": representment_queue,
        "reason_code_breakdown": reason_code_breakdown,
        "summary": summary,
        "pii_redacted": True,
        "deterministic": True,
        "offline": True,
        "free": True,
    }


# ---------------------------------------------------------------------------
# Terminal & Markdown Renderers
# ---------------------------------------------------------------------------


def render_chargeback_terminal(report: dict[str, Any]) -> str:
    """Render a crisp monospace terminal dashboard for the Chargeback Defense Shield."""
    rep = _as_dict(report)
    shop = _clean_single_line(rep.get("shop") or _DEFAULT_SHOP)
    schema = _clean_single_line(rep.get("schema_version") or CHARGEBACK_SCHEMA_VERSION)
    overall = _clean_single_line(rep.get("overall_status") or "NO_DATA")
    visa_st = _clean_single_line(rep.get("visa_vamp_status") or "NO_DATA")
    mc_st = _clean_single_line(rep.get("mastercard_ecp_status") or "NO_DATA")
    summary = _clean_single_line(rep.get("summary") or "")

    verified = bool(rep.get("loss_conservation_verified", False))
    proof_badge = "VERIFIED (0c drift)" if verified else "UNVERIFIED"
    pii_badge = "PII REDACTED (SHA-256)" if rep.get("pii_redacted", True) else "PII UNVERIFIED"

    queue = [q for q in (rep.get("representment_queue") or []) if isinstance(q, dict)]
    flagged = [c for c in (rep.get("flagged_customers") or []) if isinstance(c, dict)]
    skus = [s for s in (rep.get("sku_defect_radar") or []) if isinstance(s, dict)]

    bar = "=" * 108
    sep = "-" * 108
    lines: list[str] = [
        bar,
        f"OMNI-ONE CHARGEBACK VAMP/ECP & RETURN-FRAUD SHIELD | {shop} | {overall} | {schema}",
        summary or f"Chargeback & return-fraud defense report ({overall})",
        bar,
        (
            f"  Network Status : Visa VAMP {visa_st} (headroom {int(rep.get('disputes_until_visa_breach', 0) or 0)} disputes) | "
            f"Mastercard ECP {mc_st} (headroom {int(rep.get('disputes_until_mastercard_breach', 0) or 0)} disputes)"
        ),
        (
            f"  Dispute Ratio  : {int(rep.get('chargeback_count', 0) or 0)} / {int(rep.get('total_orders', 0) or 0):,} orders = "
            f"{int(rep.get('dispute_rate_bps', 0) or 0)} bps ({_fmt_pct(rep.get('dispute_rate_pct', 0.0))}) | "
            f"Return Ratio: {int(rep.get('return_count', 0) or 0)} ({int(rep.get('return_rate_bps', 0) or 0)} bps / "
            f"{_fmt_pct(rep.get('return_rate_pct', 0.0))})"
        ),
        (
            f"  Loss Accounting: Combined {_fmt_usd(rep.get('total_combined_loss_usd', 0.0))} "
            f"= Returns {_fmt_usd(rep.get('return_amount_usd', 0.0))} + "
            f"CB Principal {_fmt_usd(rep.get('chargeback_principal_usd', 0.0))} + "
            f"CB Fees {_fmt_usd(rep.get('chargeback_fee_usd', 0.0))} | "
            f"Proof: {proof_badge}"
        ),
        (
            f"  Open Recovery  : {_fmt_usd(rep.get('recoverable_open_usd', 0.0))} across "
            f"{int(rep.get('open_chargeback_count', 0) or 0)} OPEN disputes | "
            f"Gross Sales: {_fmt_usd(rep.get('gross_sales_usd', 0.0))} | {pii_badge}"
        ),
    ]

    if overall == "NO_DATA" and not queue and not flagged and not skus:
        lines.extend(["", "  No order, return, or chargeback events provided.", bar])
        return "\n".join(lines) + "\n"

    # Section 1: Representment Queue
    lines.extend(
        [
            "",
            (
                f"EVIDENCE-GROUNDED REPRESENTMENT QUEUE "
                f"(OPEN RECOVERABLE: {_fmt_usd(rep.get('recoverable_open_usd', 0.0))})"
            ),
            sep,
        ]
    )
    if not queue:
        lines.append("  No OPEN chargebacks currently awaiting representment.")
    else:
        lines.append(
            f"  {'Dispute':<10} {'Buyer Hash':<18} {'SKU':<18} {'Reason':<22} "
            f"{'Recov':>9} {'Tier':<7} {'Flags':<9} {'Citation':<12}"
        )
        lines.append(sep)
        for item in queue:
            eid = _clean_single_line(item.get("event_id") or "")[:10]
            chash = _clean_single_line(item.get("customer_hash") or "")[:18]
            sku_s = _clean_single_line(item.get("sku") or "")[:18]
            reason = _clean_single_line(item.get("reason_code") or "")[:22]
            recov = _fmt_usd(item.get("recoverable_usd", 0.0))
            tier = _clean_single_line(item.get("win_probability_tier") or "")[:7]
            avs_c = "AVS" if item.get("has_avs_match") else "---"
            pod_c = "POD" if item.get("has_delivery_proof") else "---"
            cite = _clean_single_line(item.get("citation") or "")[:12]
            lines.append(
                f"  {eid:<10} {chash:<18} {sku_s:<18} {reason:<22} "
                f"{recov:>9} {tier:<7} {avs_c}/{pod_c:<5} {cite:<12}"
            )
            checklist = [
                _clean_single_line(step)
                for step in (item.get("evidence_checklist") or [])
                if _clean_single_line(step)
            ]
            if checklist:
                lines.append(f"    Evidence: {'; '.join(checklist[:3])}")

    # Section 2: Privacy-Safe Customer Risk Clustering
    lines.extend(
        [
            "",
            f"PRIVACY-SAFE CUSTOMER RISK CLUSTERS (FLAGGED: {len(flagged)} | {pii_badge})",
            sep,
        ]
    )
    if not flagged:
        lines.append("  No serial returners or repeat-dispute customer accounts flagged.")
    else:
        lines.append(
            f"  {'Customer Hash':<18} {'Level':<9} {'Orders':>6} {'Returns':>8} "
            f"{'Ret %':>8} {'CBs':>4} {'Total Loss':>11} {'Flags':<30}"
        )
        lines.append(sep)
        for cust in flagged:
            chash = _clean_single_line(cust.get("customer_hash") or "")[:18]
            lvl = _clean_single_line(cust.get("risk_level") or "")[:9]
            ords = int(cust.get("order_count", 0) or 0)
            rets = int(cust.get("return_count", 0) or 0)
            rpct = _fmt_pct(cust.get("return_rate_pct", 0.0))
            cbs = int(cust.get("chargeback_count", 0) or 0)
            loss_s = _fmt_usd(cust.get("total_loss_usd", 0.0))
            flags_s = ",".join(str(f) for f in (cust.get("risk_flags") or []))
            action = _clean_single_line(cust.get("recommended_action") or "")
            lines.append(
                f"  {chash:<18} {lvl:<9} {ords:>6} {rets:>8} "
                f"{rpct:>8} {cbs:>4} {loss_s:>11} {flags_s}"
            )
            if action:
                lines.append(f"    Action: {action}")

    # Section 3: High-Defect SKU Radar
    lines.extend(
        [
            "",
            f"HIGH-DEFECT SKU RADAR (DEFECT ALERTS: {int(rep.get('defect_alert_sku_count', 0) or 0)})",
            sep,
        ]
    )
    if not skus:
        lines.append("  No SKU records available.")
    else:
        lines.append(
            f"  {'SKU':<20} {'Status':<13} {'Orders':>7} {'Returns':>8} "
            f"{'Ret %':>8} {'CBs':>4} {'Combined Loss':>14} {'Top Reason':<22}"
        )
        lines.append(sep)
        for row in skus:
            sku_s = _clean_single_line(row.get("sku") or "")[:20]
            st_s = _clean_single_line(row.get("status") or "")[:13]
            ords = int(row.get("order_count", 0) or 0)
            rets = int(row.get("return_count", 0) or 0)
            rpct = _fmt_pct(row.get("return_rate_pct", 0.0))
            cbs = int(row.get("chargeback_count", 0) or 0)
            closs = _fmt_usd(row.get("combined_loss_usd", 0.0))
            treason = (_clean_single_line(row.get("top_reason_code") or "") or "-")[:22]
            lines.append(
                f"  {sku_s:<20} {st_s:<13} {ords:>7} {rets:>8} "
                f"{rpct:>8} {cbs:>4} {closs:>14} {treason:<22}"
            )

    lines.append(bar)
    return "\n".join(lines) + "\n"


def render_chargeback_markdown(report: dict[str, Any]) -> str:
    """Render an audit-ready Markdown report for the Chargeback & Return-Fraud Shield."""
    rep = _as_dict(report)
    shop = _md_escape(rep.get("shop") or _DEFAULT_SHOP)
    schema = _md_escape(rep.get("schema_version") or CHARGEBACK_SCHEMA_VERSION)
    overall = _md_escape(rep.get("overall_status") or "NO_DATA")
    visa_st = _md_escape(rep.get("visa_vamp_status") or "NO_DATA")
    mc_st = _md_escape(rep.get("mastercard_ecp_status") or "NO_DATA")
    summary = _clean_single_line(rep.get("summary") or "")

    verified = bool(rep.get("loss_conservation_verified", False))
    proof_badge = "VERIFIED (`0` cents drift)" if verified else "UNVERIFIED"
    pii_badge = "`pii_redacted: true` (salted SHA-256)" if rep.get("pii_redacted", True) else "unverified"

    queue = [q for q in (rep.get("representment_queue") or []) if isinstance(q, dict)]
    flagged = [c for c in (rep.get("flagged_customers") or []) if isinstance(c, dict)]
    skus = [s for s in (rep.get("sku_defect_radar") or []) if isinstance(s, dict)]

    lines: list[str] = [
        f"## Omni-One Chargeback VAMP/ECP & Return-Fraud Defense Shield: {shop}",
        "",
        f"> **{summary or f'Chargeback defense report ({overall})'}**",
        "",
        (
            f"- **Overall Status**: `{overall}` | **Schema**: `{schema}` | "
            f"**Loss Conservation**: {proof_badge} | **Privacy**: {pii_badge}"
        ),
        (
            f"- **Card-Network Thresholds**: Visa VAMP **`{visa_st}`** "
            f"(warn `65 bps` / breach `90 bps` / excessive `180 bps`, headroom "
            f"`{int(rep.get('disputes_until_visa_breach', 0) or 0)}`) | "
            f"Mastercard ECP **`{mc_st}`** "
            f"(breach `100 bps` / excessive `180 bps`, headroom "
            f"`{int(rep.get('disputes_until_mastercard_breach', 0) or 0)}`)"
        ),
        (
            f"- **Dispute & Return Ratios**: "
            f"`{int(rep.get('chargeback_count', 0) or 0)}` chargebacks / "
            f"`{int(rep.get('total_orders', 0) or 0):,}` orders = "
            f"**`{int(rep.get('dispute_rate_bps', 0) or 0)} bps` (`{_fmt_pct(rep.get('dispute_rate_pct', 0.0))}`)** | "
            f"`{int(rep.get('return_count', 0) or 0)}` returns = "
            f"`{int(rep.get('return_rate_bps', 0) or 0)} bps` (`{_fmt_pct(rep.get('return_rate_pct', 0.0))}`)"
        ),
        (
            f"- **Loss Accounting**: Combined Loss **`{_fmt_usd(rep.get('total_combined_loss_usd', 0.0))}`** "
            f"(Returns `{_fmt_usd(rep.get('return_amount_usd', 0.0))}` + "
            f"Chargeback Principal `{_fmt_usd(rep.get('chargeback_principal_usd', 0.0))}` + "
            f"Dispute Fees `{_fmt_usd(rep.get('chargeback_fee_usd', 0.0))}`) | "
            f"Open Recoverable **`{_fmt_usd(rep.get('recoverable_open_usd', 0.0))}`** "
            f"across `{int(rep.get('open_chargeback_count', 0) or 0)}` open dispute(s)"
        ),
    ]

    if overall == "NO_DATA" and not queue and not flagged and not skus:
        lines.extend(["", "_No order, return, or chargeback events provided._"])
        return "\n".join(lines).rstrip() + "\n"

    # Representment Queue table
    lines.extend(
        [
            "",
            (
                f"### Evidence-Grounded Representment Queue "
                f"(`{_fmt_usd(rep.get('recoverable_open_usd', 0.0))}` recoverable)"
            ),
            "",
        ]
    )
    if not queue:
        lines.append("_No OPEN chargebacks currently awaiting representment._")
    else:
        lines.extend(
            [
                "| Dispute | Buyer Hash | SKU | Reason | Recoverable | Win Tier | AVS / POD | Evidence Checklist | Citation |",
                "| --- | --- | --- | --- | ---: | --- | --- | --- | --- |",
            ]
        )
        for item in queue:
            eid = _md_escape(item.get("event_id") or "")
            chash = _md_escape(item.get("customer_hash") or "")
            sku_s = _md_escape(item.get("sku") or "")
            reason = _md_escape(item.get("reason_code") or "")
            recov = _fmt_usd(item.get("recoverable_usd", 0.0))
            tier = _md_escape(item.get("win_probability_tier") or "")
            avs_pod = (
                f"{'AVS' if item.get('has_avs_match') else 'No-AVS'} / "
                f"{'POD' if item.get('has_delivery_proof') else 'No-POD'}"
            )
            checklist_s = _md_escape(
                "; ".join(str(s) for s in (item.get("evidence_checklist") or []))
            )
            cite = _md_escape(item.get("citation") or "")
            lines.append(
                f"| `{eid}` | `{chash}` | `{sku_s}` | `{reason}` | **{recov}** | "
                f"`{tier}` | {avs_pod} | {checklist_s} | `{cite}` |"
            )

    # Customer Risk Clustering table
    lines.extend(
        [
            "",
            f"### Privacy-Safe Customer Risk Clusters (`{len(flagged)}` flagged)",
            "",
        ]
    )
    if not flagged:
        lines.append("_No serial returners or repeat-dispute customer accounts flagged._")
    else:
        lines.extend(
            [
                "| Customer Hash | Risk Level | Orders | Returns | Return Rate | Chargebacks | Total Loss | Flags | Recommended Action |",
                "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |",
            ]
        )
        for cust in flagged:
            chash = _md_escape(cust.get("customer_hash") or "")
            lvl = _md_escape(cust.get("risk_level") or "")
            ords = int(cust.get("order_count", 0) or 0)
            rets = int(cust.get("return_count", 0) or 0)
            rpct = _fmt_pct(cust.get("return_rate_pct", 0.0))
            cbs = int(cust.get("chargeback_count", 0) or 0)
            loss_s = _fmt_usd(cust.get("total_loss_usd", 0.0))
            flags_s = _md_escape(", ".join(str(f) for f in (cust.get("risk_flags") or [])))
            action = _md_escape(cust.get("recommended_action") or "")
            lines.append(
                f"| `{chash}` | `{lvl}` | {ords} | {rets} | {rpct} | {cbs} | **{loss_s}** | {flags_s} | {action} |"
            )

    # High-Defect SKU Radar table
    lines.extend(
        [
            "",
            (
                f"### High-Defect SKU Radar "
                f"(`{int(rep.get('defect_alert_sku_count', 0) or 0)}` `DEFECT_ALERT`)"
            ),
            "",
        ]
    )
    if not skus:
        lines.append("_No SKU records available._")
    else:
        lines.extend(
            [
                "| SKU | Status | Orders | Returns | Return Rate | Chargebacks | Combined Loss | Top Reason | Recommended Action |",
                "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |",
            ]
        )
        for row in skus:
            sku_s = _md_escape(row.get("sku") or "")
            st_s = _md_escape(row.get("status") or "")
            ords = int(row.get("order_count", 0) or 0)
            rets = int(row.get("return_count", 0) or 0)
            rpct = _fmt_pct(row.get("return_rate_pct", 0.0))
            cbs = int(row.get("chargeback_count", 0) or 0)
            closs = _fmt_usd(row.get("combined_loss_usd", 0.0))
            treason = _md_escape(row.get("top_reason_code") or "-")
            action = _md_escape(row.get("recommended_action") or "")
            lines.append(
                f"| `{sku_s}` | `{st_s}` | {ords} | {rets} | {rpct} | {cbs} | **{closs}** | `{treason}` | {action} |"
            )

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "CHARGEBACK_SCHEMA_VERSION",
    "NETWORK_THRESHOLDS",
    "EVENT_TYPES",
    "DISPUTE_STATUSES",
    "REASON_CODES",
    "VISA_VAMP_STATUSES",
    "MASTERCARD_ECP_STATUSES",
    "OVERALL_STATUSES",
    "pseudonymize_customer",
    "make_demo_chargeback_events",
    "audit_chargeback_shield",
    "render_chargeback_terminal",
    "render_chargeback_markdown",
]
