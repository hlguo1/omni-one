"""
Privacy-Safe Customer Cohort Retention & RFM/LTV Engine (Pure Deterministic Sidecar).
=====================================================================================
100% deterministic, privacy-by-design, exact-`Decimal`, stdlib-only, offline, $0
customer cohort retention, repeat-purchase, RFM segmentation, LTV:CAC unit economics,
and win-back prioritization engine for Omni-One Seller OS.

Design guarantees:
- **Privacy-by-Design (`pii_redacted: True`)**:
  Every raw customer identifier (name, email, buyer handle, or customer ID) is
  immediately pseudonymized via `pseudonymize_customer(raw_id) -> cust_<sha256[:12]>`.
  No raw customer names or email addresses ever appear anywhere in the returned
  report, terminal output, or Markdown report, while verbatim `[file:line]` order
  evidence citations (e.g. `[shopify_orders.csv:14]`) are preserved.
- **Exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`)**:
  Zero IEEE-754 float accumulation drift across GMV, fees, shipping, COGS, LTV,
  cohorts, RFM segments, and win-back opportunity sums.
- **Exact conservation invariants**:
  - `sum(segment.customer_count) == total_customers`
  - `sum(segment.gmv_cents) == total_gmv_cents`
  - `sum(cohort.cohort_size) == total_customers`
  - `sum(cohort.total_orders) == total_orders`
  - `first_order_gmv_cents + repeat_gmv_cents == total_gmv_cents`
  - `total_winback_opportunity_cents == sum(target.estimated_winback_cents)`
- **Pure sidecar**: NEVER mutates caller `events`.
- **Zero third-party dependencies, zero LLM arithmetic, offline, $0, Python 3.10+**.
"""
from __future__ import annotations

import hashlib
import math
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

COHORT_SCHEMA_VERSION = "cohort-ltv-1.0"

RFM_SEGMENTS: tuple[str, ...] = (
    "CHAMPIONS",
    "LOYAL",
    "AT_RISK_WHALE",
    "NEW_PROMISING",
    "ONE_TIME_BUYER",
    "HIBERNATING",
)

_ORDER_SOURCES: frozenset[str] = frozenset(
    {"orders", "order", "shopify", "etsy", "amazon", "payout"}
)

_CUSTOMER_ID_KEYS: tuple[str, ...] = (
    "customer_id",
    "customer_email",
    "email",
    "buyer_email",
    "customer",
    "customer_name",
    "buyer",
    "buyer_name",
    "recipient",
    "client",
)

_CENT = Decimal("0.01")
_ONE = Decimal(1)
_TWO = Decimal(2)
_HUNDRED = Decimal(100)

_ISO_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
_CITATION_ANCHOR_RE = re.compile(r"\[([^\[\]\r\n]+:\d+)\]")
_GENERIC_BRACKET_RE = re.compile(r"\[([^\[\]\r\n]+)\]")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")

_SEGMENT_LABELS: dict[str, str] = {
    "CHAMPIONS": "Champions (3+ orders, <=30d, >=median spend)",
    "LOYAL": "Loyal (2+ orders, <=45d)",
    "AT_RISK_WHALE": "At-Risk Whale (2+ orders, >45d, >=median spend)",
    "NEW_PROMISING": "New & Promising (1 order, <=30d)",
    "ONE_TIME_BUYER": "One-Time Buyer (1 order, 31-60d)",
    "HIBERNATING": "Hibernating (dormant >60d or low-spend >45d)",
}

_WINBACK_SEGMENTS: frozenset[str] = frozenset({"AT_RISK_WHALE", "HIBERNATING"})


# ---------------------------------------------------------------------------
# Exact Decimal & parsing helpers
# ---------------------------------------------------------------------------


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _to_decimal(value: Any, default: Decimal = Decimal(0)) -> Decimal:
    """Safely convert any scalar to exact `Decimal`, rejecting `bool`/`NaN`/`Inf`."""
    if value is None or isinstance(value, bool):
        return default
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return default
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
            return default
        try:
            dec = Decimal(raw)
        except (InvalidOperation, ValueError):
            return default
    if dec.is_nan() or dec.is_infinite():
        return default
    return dec


def _decimal_to_cents(dec: Decimal) -> int:
    if dec.is_nan() or dec.is_infinite():
        return 0
    quantized = dec.quantize(_CENT, rounding=ROUND_HALF_UP)
    return int(quantized * _HUNDRED)


def _to_cents(value: Any) -> int:
    """Convert a monetary amount to exact integer cents using `ROUND_HALF_UP`."""
    return _decimal_to_cents(_to_decimal(value))


def _round_int_half_up(dec: Decimal) -> int:
    if dec.is_nan() or dec.is_infinite():
        return 0
    return int(dec.quantize(_ONE, rounding=ROUND_HALF_UP))


def _cents_to_usd(cents: int) -> float:
    return float(Decimal(cents) / _HUNDRED)


def _cents_to_str(cents: int) -> str:
    return f"{Decimal(cents) / _HUNDRED:.2f}"


def _cents_to_money_str(cents: int) -> str:
    return f"${Decimal(cents) / _HUNDRED:,.2f}"


def _ratio_2dp(numerator: Decimal | int, denominator: Decimal | int) -> float:
    num = Decimal(numerator) if isinstance(numerator, int) else numerator
    den = Decimal(denominator) if isinstance(denominator, int) else denominator
    if den <= 0:
        return 0.0
    val = (num / den).quantize(_CENT, rounding=ROUND_HALF_UP)
    return float(val)


def _pct_2dp(numerator: Decimal | int, denominator: Decimal | int) -> float:
    num = Decimal(numerator) if isinstance(numerator, int) else numerator
    den = Decimal(denominator) if isinstance(denominator, int) else denominator
    if den <= 0:
        return 0.0
    val = (num * _HUNDRED / den).quantize(_CENT, rounding=ROUND_HALF_UP)
    return float(val)


def _to_positive_int(value: Any, default: int = 1) -> int:
    if value is None or isinstance(value, bool):
        return default
    try:
        dec = _to_decimal(value, Decimal(default))
        ival = int(dec)
        return ival if ival >= 1 else default
    except (ValueError, OverflowError):
        return default


def _parse_date(candidate: Any) -> tuple[date, str] | None:
    """Parse a date/timestamp candidate into `(date, sortable_iso_key)`."""
    if candidate is None or isinstance(candidate, bool):
        return None
    if isinstance(candidate, datetime):
        d = candidate.date()
        return d, candidate.replace(tzinfo=None).isoformat()
    if isinstance(candidate, date):
        return candidate, f"{candidate.isoformat()}T00:00:00"
    if isinstance(candidate, str):
        raw = candidate.strip()
        if not raw:
            return None
        # Try full ISO datetime first for sub-day ordering precision.
        iso_candidate = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
        try:
            dt = datetime.fromisoformat(iso_candidate)
            return dt.date(), dt.replace(tzinfo=None).isoformat()
        except ValueError:
            pass
        m = _ISO_DATE_RE.search(raw)
        if m:
            try:
                d = date.fromisoformat(m.group(0))
                return d, f"{d.isoformat()}T00:00:00"
            except ValueError:
                pass
        for fmt in ("%Y/%m/%d", "%m/%d/%Y", "%d/%m/%Y", "%m/%d/%y"):
            try:
                dt = datetime.strptime(raw[:10], fmt)
                return dt.date(), dt.isoformat()
            except ValueError:
                continue
    return None


def _month_key(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def _month_offset(cohort_ym: tuple[int, int], order_ym: tuple[int, int]) -> int:
    return (order_ym[0] - cohort_ym[0]) * 12 + (order_ym[1] - cohort_ym[1])


# ---------------------------------------------------------------------------
# Privacy-by-Design Pseudonymization & PII Scrubbing
# ---------------------------------------------------------------------------


def pseudonymize_customer(raw_identifier: str) -> str:
    """Pseudonymize a raw customer identifier (name/email/customer_id).

    Normalizes case and whitespace (`UTF-8`) and returns an irreversible
    `cust_<sha256[:12]>` token so the same buyer resolves deterministically
    across channels without exposing PII.
    """
    normalized = " ".join(str(raw_identifier or "").strip().lower().split())
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:12]
    return f"cust_{digest}"


def _scrub_pii_text(text: str, raw_pii_tokens: tuple[str, ...]) -> str:
    """Remove any email addresses or raw customer identifier strings from text."""
    cleaned = _clean_single_line(text)
    if not cleaned:
        return ""
    cleaned = _EMAIL_RE.sub("[redacted]", cleaned)
    for token in sorted(raw_pii_tokens, key=len, reverse=True):
        tok = token.strip()
        if len(tok) < 3:
            continue
        pattern = re.compile(re.escape(tok), re.IGNORECASE)
        cleaned = pattern.sub("[redacted]", cleaned)
    return _clean_single_line(cleaned)


def _extract_citation_anchor(
    md: dict[str, Any],
    source: str,
    raw_pii_tokens: tuple[str, ...],
) -> str:
    """Extract a verbatim `[file:line]` anchor while guaranteeing zero PII leakage."""
    raw_cite = str(md.get("citation") or "")
    anchor = ""
    m = _CITATION_ANCHOR_RE.search(raw_cite)
    if m:
        anchor = f"[{m.group(1).strip()}]"
    else:
        source_file = _clean_single_line(md.get("source_file") or "")
        line_val = md.get("line")
        if source_file:
            line_no = _to_positive_int(line_val, default=1)
            anchor = f"[{source_file}:{line_no}]"
        else:
            m_any = _GENERIC_BRACKET_RE.search(raw_cite)
            if m_any:
                anchor = f"[{m_any.group(1).strip()}]"
            else:
                line_no = _to_positive_int(line_val, default=1)
                src_label = _clean_single_line(source) or "orders"
                anchor = f"[{src_label}:{line_no}]"

    # Preserve [file:line] verbatim unless the filename itself embeds PII/email.
    if _EMAIL_RE.search(anchor) or any(
        len(tok.strip()) >= 3 and tok.strip().lower() in anchor.lower()
        for tok in raw_pii_tokens
    ):
        anchor = _scrub_pii_text(anchor, raw_pii_tokens)
    return anchor


def _extract_customer_identity(
    event: dict[str, Any],
    md: dict[str, Any],
) -> tuple[str, tuple[str, ...]]:
    """Return `(primary_raw_identifier, all_pii_tokens_seen_on_event)` without mutating input."""
    primary = ""
    seen_tokens: list[str] = []
    seen_lower: set[str] = set()

    for container in (md, event):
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
                seen_tokens.append(s)

    return primary, tuple(seen_tokens)


# ---------------------------------------------------------------------------
# Normalized internal records
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _ParsedOrder:
    customer_hash: str
    order_date: date
    sort_ts: str
    event_index: int
    gmv_cents: int
    fees_cents: int
    shipping_cents: int
    cogs_cents: int
    gross_profit_cents: int
    product: str
    citation: str


@dataclass(frozen=True)
class _CustomerSummary:
    customer_hash: str
    cohort_month: str
    cohort_ym: tuple[int, int]
    order_count: int
    first_order_date: date
    last_order_date: date
    recency_days: int
    total_gmv_cents: int
    first_order_gmv_cents: int
    repeat_gmv_cents: int
    total_fees_cents: int
    total_shipping_cents: int
    total_cogs_cents: int
    total_gross_profit_cents: int
    avg_order_value_cents: int
    favorite_product: str
    last_citation: str
    active_month_offsets: frozenset[int]
    segment: str


def _classify_rfm(
    *,
    frequency: int,
    recency_days: int,
    monetary_cents: int,
    median_spend_cents: Decimal,
) -> str:
    """Deterministic rule-based RFM classification partitioning all customers into 6 segments."""
    monetary_dec = Decimal(monetary_cents)
    if frequency >= 3 and recency_days <= 30 and monetary_dec >= median_spend_cents:
        return "CHAMPIONS"
    if frequency >= 2 and recency_days > 45 and monetary_dec >= median_spend_cents:
        return "AT_RISK_WHALE"
    if frequency >= 2 and recency_days <= 45:
        return "LOYAL"
    if frequency == 1 and recency_days <= 30:
        return "NEW_PROMISING"
    if frequency == 1 and recency_days > 60:
        return "HIBERNATING"
    if frequency == 1:
        return "ONE_TIME_BUYER"
    # Dormant multi-order buyer with spend below median -> HIBERNATING (zero partition gaps).
    return "HIBERNATING"


def _compute_median_cents(values: list[int]) -> Decimal:
    if not values:
        return Decimal(0)
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2 == 1:
        return Decimal(ordered[mid])
    return (Decimal(ordered[mid - 1]) + Decimal(ordered[mid])) / _TWO


def _extract_orders(
    events: list[dict[str, Any]],
    *,
    cogs_fallback_dec: Decimal,
    fallback_date: date | None,
) -> tuple[list[_ParsedOrder], int, set[str]]:
    """Extract positive-GMV order records without mutating input `events`."""
    parsed: list[_ParsedOrder] = []
    skipped = 0
    all_raw_pii: set[str] = set()

    # Pre-scan for any explicit date on order-like events so undated orders remain deterministic.
    inferred_fallback_date = fallback_date
    if inferred_fallback_date is None:
        for ev in events:
            if not isinstance(ev, dict):
                continue
            src_scan = str(ev.get("source") or "").strip().lower()
            md_scan = _as_dict(ev.get("metadata"))
            if src_scan not in _ORDER_SOURCES and "gmv" not in md_scan:
                continue
            for cand in (
                ev.get("timestamp"),
                md_scan.get("date"),
                md_scan.get("order_date"),
                md_scan.get("created_at"),
            ):
                res = _parse_date(cand)
                if res is not None:
                    if inferred_fallback_date is None or res[0] > inferred_fallback_date:
                        inferred_fallback_date = res[0]
                    break

    for idx, ev in enumerate(events):
        if not isinstance(ev, dict):
            skipped += 1
            continue

        source_raw = str(ev.get("source") or "").strip().lower()
        md = _as_dict(ev.get("metadata"))
        raw_cust, pii_tokens = _extract_customer_identity(ev, md)
        for tok in pii_tokens:
            if len(tok) >= 3:
                all_raw_pii.add(tok)

        is_known_order_source = source_raw in _ORDER_SOURCES
        has_meta_gmv = "gmv" in md and md.get("gmv") is not None and str(md.get("gmv")).strip() != ""

        if is_known_order_source:
            raw_gmv = md.get("gmv") if has_meta_gmv else ev.get("value")
        elif has_meta_gmv and raw_cust:
            raw_gmv = md.get("gmv")
        else:
            skipped += 1
            continue

        gmv_cents = _to_cents(raw_gmv)
        if gmv_cents <= 0:
            skipped += 1
            continue

        # Pseudonymize customer identity immediately (privacy-by-design).
        if raw_cust:
            customer_hash = pseudonymize_customer(raw_cust)
        else:
            # Order from known order source lacking a customer column -> isolated guest hash.
            anon_anchor = (
                _clean_single_line(md.get("order_id") or "")
                or _clean_single_line(ev.get("entity_id") or "")
                or f"{_clean_single_line(md.get('source_file') or source_raw)}:{md.get('line', idx + 1)}"
            )
            customer_hash = pseudonymize_customer(f"guest:{anon_anchor}")

        # Parse chronological date/timestamp.
        parsed_dt: tuple[date, str] | None = None
        for cand in (
            ev.get("timestamp"),
            md.get("date"),
            md.get("order_date"),
            md.get("created_at"),
        ):
            parsed_dt = _parse_date(cand)
            if parsed_dt is not None:
                break
        if parsed_dt is None:
            d_fb = inferred_fallback_date or date(1970, 1, 1)
            parsed_dt = (d_fb, f"{d_fb.isoformat()}T00:00:00")
        order_date, sort_ts = parsed_dt

        fees_cents = _to_cents(md.get("fees", 0))
        shipping_cents = _to_cents(md.get("shipping", 0))

        # Exact Decimal COGS: line COGS -> unit_cost * qty -> cogs_fallback_pct of GMV.
        has_line_cogs = (
            "cogs" in md and md.get("cogs") is not None and str(md.get("cogs")).strip() != ""
        )
        has_unit_cost = (
            "unit_cost" in md
            and md.get("unit_cost") is not None
            and str(md.get("unit_cost")).strip() != ""
        )
        if has_line_cogs:
            cogs_cents = _to_cents(md.get("cogs"))
        elif has_unit_cost:
            qty = _to_positive_int(md.get("qty", 1), default=1)
            cogs_cents = _decimal_to_cents(_to_decimal(md.get("unit_cost")) * Decimal(qty))
        else:
            cogs_cents = _round_int_half_up(Decimal(gmv_cents) * cogs_fallback_dec / _HUNDRED)

        gross_profit_cents = gmv_cents - fees_cents - shipping_cents - cogs_cents

        raw_product = _clean_single_line(md.get("product") or md.get("item") or "General Item")
        safe_product = _scrub_pii_text(raw_product, pii_tokens) or "General Item"
        citation = _extract_citation_anchor(md, source_raw or "orders", pii_tokens)

        parsed.append(
            _ParsedOrder(
                customer_hash=customer_hash,
                order_date=order_date,
                sort_ts=sort_ts,
                event_index=idx,
                gmv_cents=gmv_cents,
                fees_cents=fees_cents,
                shipping_cents=shipping_cents,
                cogs_cents=cogs_cents,
                gross_profit_cents=gross_profit_cents,
                product=safe_product,
                citation=citation,
            )
        )

    return parsed, skipped, all_raw_pii


# ---------------------------------------------------------------------------
# Main Cohort Retention & RFM/LTV Analyzer
# ---------------------------------------------------------------------------


def analyze_customer_cohorts(
    events: list[dict[str, Any]],
    *,
    cac_usd: float = 18.0,
    reference_date: str | None = None,
    cogs_fallback_pct: float = 30.0,
    shop: str = "our shop",
) -> dict[str, Any]:
    """Run deterministic, privacy-safe customer cohort retention & RFM/LTV analysis.

    Pure sidecar: NEVER mutates `events`. All customer identifiers are pseudonymized
    via `pseudonymize_customer` (`cust_<sha256[:12]>`), guaranteeing zero PII in
    the returned report while preserving verbatim `[file:line]` order citations.
    """
    resolved_shop = _clean_single_line(shop) or "our shop"
    cac_cents = max(0, _to_cents(cac_usd))
    cogs_fallback_dec = max(Decimal(0), _to_decimal(cogs_fallback_pct, Decimal("30")))
    if cogs_fallback_dec > _HUNDRED:
        cogs_fallback_dec = _HUNDRED

    explicit_ref: date | None = None
    if reference_date is not None and str(reference_date).strip():
        parsed_ref = _parse_date(reference_date)
        if parsed_ref is not None:
            explicit_ref = parsed_ref[0]

    safe_events = list(events) if isinstance(events, list) else []
    orders, skipped_events, all_raw_pii = _extract_orders(
        safe_events,
        cogs_fallback_dec=cogs_fallback_dec,
        fallback_date=explicit_ref,
    )

    # Empty / zero-order graceful report (zero divide-by-zero).
    if not orders:
        empty_segments: dict[str, dict[str, Any]] = {
            seg: {
                "segment": seg,
                "label": _SEGMENT_LABELS[seg],
                "customer_count": 0,
                "customer_share_pct": 0.0,
                "total_orders": 0,
                "gmv_usd": 0.0,
                "gmv_cents": 0,
                "gmv_share_pct": 0.0,
                "avg_orders": 0.0,
                "avg_spend_usd": 0.0,
                "avg_recency_days": 0.0,
            }
            for seg in RFM_SEGMENTS
        }
        ref_str = explicit_ref.isoformat() if explicit_ref is not None else ""
        return {
            "schema_version": COHORT_SCHEMA_VERSION,
            "shop": resolved_shop,
            "reference_date": ref_str,
            "pii_redacted": True,
            "deterministic": True,
            "free": True,
            "offline": True,
            "total_orders": 0,
            "skipped_events": skipped_events,
            "total_customers": 0,
            "repeat_customers": 0,
            "repeat_orders": 0,
            "repeat_purchase_rate_pct": 0.0,
            "orders_per_customer": 0.0,
            "total_gmv_usd": 0.0,
            "first_order_gmv_usd": 0.0,
            "repeat_gmv_usd": 0.0,
            "revenue_from_repeat_pct": 0.0,
            "avg_order_value_usd": 0.0,
            "total_fees_usd": 0.0,
            "total_shipping_usd": 0.0,
            "total_cogs_usd": 0.0,
            "total_gross_profit_usd": 0.0,
            "gross_margin_pct": 0.0,
            "cogs_fallback_pct": float(cogs_fallback_dec.quantize(_CENT, rounding=ROUND_HALF_UP)),
            "median_customer_spend_usd": 0.0,
            "avg_ltv_revenue_usd": 0.0,
            "avg_ltv_gross_profit_usd": 0.0,
            "cac_usd": _cents_to_usd(cac_cents),
            "ltv_to_cac_ratio": 0.0,
            "revenue_ltv_to_cac_ratio": 0.0,
            "payback_orders": 0.0,
            "cohorts": [],
            "segments": empty_segments,
            "segments_ranked": [dict(empty_segments[seg]) for seg in RFM_SEGMENTS],
            "winback_targets": [],
            "total_winback_opportunity_usd": 0.0,
            "summary": (
                f"{resolved_shop}: No positive-GMV customer orders found; "
                "cohort retention and RFM analysis is empty (PII redacted)."
            ),
        }

    # Resolve reference date (explicit parameter or max order date).
    max_order_date = max(o.order_date for o in orders)
    ref_date = explicit_ref if explicit_ref is not None else max_order_date
    ref_date_str = ref_date.isoformat()

    # Cross-event PII token tuple for defense-in-depth scrubbing of product/citation strings.
    global_pii_tokens = tuple(sorted(all_raw_pii, key=len, reverse=True))

    # Group orders by customer_hash, ordered chronologically.
    by_customer: dict[str, list[_ParsedOrder]] = defaultdict(list)
    for order in orders:
        by_customer[order.customer_hash].append(order)

    # First pass: per-customer spend for exact median calculation.
    customer_orders_sorted: dict[str, list[_ParsedOrder]] = {}
    customer_spend_list: list[int] = []
    for chash in sorted(by_customer.keys()):
        clist = sorted(
            by_customer[chash],
            key=lambda o: (o.order_date, o.sort_ts, o.event_index),
        )
        customer_orders_sorted[chash] = clist
        customer_spend_list.append(sum(o.gmv_cents for o in clist))

    median_spend_cents = _compute_median_cents(customer_spend_list)
    median_spend_display_cents = _round_int_half_up(median_spend_cents)

    # Second pass: build complete customer summaries & RFM classifications.
    customers: list[_CustomerSummary] = []
    for chash, clist in customer_orders_sorted.items():
        first_date = clist[0].order_date
        last_date = clist[-1].order_date
        cohort_ym = (first_date.year, first_date.month)
        cohort_month = _month_key(first_date)
        order_count = len(clist)
        recency_days = max(0, (ref_date - last_date).days)

        cust_gmv_cents = sum(o.gmv_cents for o in clist)
        cust_first_gmv_cents = clist[0].gmv_cents
        cust_repeat_gmv_cents = cust_gmv_cents - cust_first_gmv_cents
        cust_fees_cents = sum(o.fees_cents for o in clist)
        cust_ship_cents = sum(o.shipping_cents for o in clist)
        cust_cogs_cents = sum(o.cogs_cents for o in clist)
        cust_gp_cents = sum(o.gross_profit_cents for o in clist)
        cust_aov_cents = _round_int_half_up(Decimal(cust_gmv_cents) / Decimal(order_count))

        # Favorite product: most frequent, tie-broken by highest spend, then alphabetical.
        prod_counts: Counter[str] = Counter()
        prod_spend: dict[str, int] = defaultdict(int)
        for o in clist:
            prod_counts[o.product] += 1
            prod_spend[o.product] += o.gmv_cents
        fav_product = sorted(
            prod_counts.keys(),
            key=lambda p: (-prod_counts[p], -prod_spend[p], p),
        )[0]
        if global_pii_tokens:
            fav_product = _scrub_pii_text(fav_product, global_pii_tokens) or "General Item"

        last_cite = clist[-1].citation
        if global_pii_tokens and (
            _EMAIL_RE.search(last_cite)
            or any(tok.lower() in last_cite.lower() for tok in global_pii_tokens)
        ):
            last_cite = _scrub_pii_text(last_cite, global_pii_tokens)

        offsets = frozenset(
            max(0, _month_offset(cohort_ym, (o.order_date.year, o.order_date.month)))
            for o in clist
        )

        segment = _classify_rfm(
            frequency=order_count,
            recency_days=recency_days,
            monetary_cents=cust_gmv_cents,
            median_spend_cents=median_spend_cents,
        )

        customers.append(
            _CustomerSummary(
                customer_hash=chash,
                cohort_month=cohort_month,
                cohort_ym=cohort_ym,
                order_count=order_count,
                first_order_date=first_date,
                last_order_date=last_date,
                recency_days=recency_days,
                total_gmv_cents=cust_gmv_cents,
                first_order_gmv_cents=cust_first_gmv_cents,
                repeat_gmv_cents=cust_repeat_gmv_cents,
                total_fees_cents=cust_fees_cents,
                total_shipping_cents=cust_ship_cents,
                total_cogs_cents=cust_cogs_cents,
                total_gross_profit_cents=cust_gp_cents,
                avg_order_value_cents=cust_aov_cents,
                favorite_product=fav_product,
                last_citation=last_cite,
                active_month_offsets=offsets,
                segment=segment,
            )
        )

    # Aggregate exact integer-cent KPIs.
    total_orders = len(orders)
    total_customers = len(customers)
    repeat_customers = sum(1 for c in customers if c.order_count >= 2)
    repeat_orders = total_orders - total_customers
    repeat_purchase_rate_pct = _pct_2dp(repeat_customers, total_customers)
    orders_per_customer = _ratio_2dp(total_orders, total_customers)

    total_gmv_cents = sum(c.total_gmv_cents for c in customers)
    first_order_gmv_cents = sum(c.first_order_gmv_cents for c in customers)
    repeat_gmv_cents = sum(c.repeat_gmv_cents for c in customers)
    total_fees_cents = sum(c.total_fees_cents for c in customers)
    total_shipping_cents = sum(c.total_shipping_cents for c in customers)
    total_cogs_cents = sum(c.total_cogs_cents for c in customers)
    total_gp_cents = sum(c.total_gross_profit_cents for c in customers)

    revenue_from_repeat_pct = _pct_2dp(repeat_gmv_cents, total_gmv_cents)
    gross_margin_pct = _pct_2dp(total_gp_cents, total_gmv_cents)
    aov_cents = _round_int_half_up(Decimal(total_gmv_cents) / Decimal(total_orders))
    avg_ltv_rev_cents = _round_int_half_up(Decimal(total_gmv_cents) / Decimal(total_customers))
    avg_ltv_gp_cents = _round_int_half_up(Decimal(total_gp_cents) / Decimal(total_customers))

    if cac_cents > 0 and total_customers > 0:
        avg_ltv_gp_dec = Decimal(total_gp_cents) / Decimal(total_customers)
        avg_ltv_rev_dec = Decimal(total_gmv_cents) / Decimal(total_customers)
        ltv_to_cac_ratio = float(
            (avg_ltv_gp_dec / Decimal(cac_cents)).quantize(_CENT, rounding=ROUND_HALF_UP)
        )
        revenue_ltv_to_cac_ratio = float(
            (avg_ltv_rev_dec / Decimal(cac_cents)).quantize(_CENT, rounding=ROUND_HALF_UP)
        )
    else:
        ltv_to_cac_ratio = 0.0
        revenue_ltv_to_cac_ratio = 0.0

    if cac_cents > 0 and total_orders > 0 and total_gp_cents > 0:
        avg_gp_per_order_dec = Decimal(total_gp_cents) / Decimal(total_orders)
        payback_orders = float(
            (Decimal(cac_cents) / avg_gp_per_order_dec).quantize(_CENT, rounding=ROUND_HALF_UP)
        )
    else:
        payback_orders = 0.0

    # ------------------------------------------------------------------
    # Monthly Acquisition Cohorts
    # ------------------------------------------------------------------
    horizon_date = max(max_order_date, ref_date)
    horizon_ym = (horizon_date.year, horizon_date.month)

    cohorts_grouped: dict[str, list[_CustomerSummary]] = defaultdict(list)
    for c in customers:
        cohorts_grouped[c.cohort_month].append(c)

    cohorts: list[dict[str, Any]] = []
    for cohort_month in sorted(cohorts_grouped.keys()):
        members = cohorts_grouped[cohort_month]
        cohort_size = len(members)
        cohort_orders = sum(c.order_count for c in members)
        cohort_gmv_cents = sum(c.total_gmv_cents for c in members)
        cohort_gp_cents = sum(c.total_gross_profit_cents for c in members)
        cohort_repeat_cust = sum(1 for c in members if c.order_count >= 2)
        cohort_avg_ltv_cents = _round_int_half_up(
            Decimal(cohort_gmv_cents) / Decimal(cohort_size)
        )
        cohort_avg_gp_ltv_cents = _round_int_half_up(
            Decimal(cohort_gp_cents) / Decimal(cohort_size)
        )

        cohort_ym = members[0].cohort_ym
        elapsed_max = max(0, _month_offset(cohort_ym, horizon_ym))
        observed_max = max((max(c.active_month_offsets) for c in members), default=0)
        max_k = max(elapsed_max, observed_max)

        if max_k <= 24:
            offset_keys = list(range(max_k + 1))
        else:
            observed_offsets = sorted({off for c in members for off in c.active_month_offsets})
            offset_keys = sorted(set(range(13)) | set(observed_offsets))

        retention_by_offset: dict[str, float] = {}
        for k in offset_keys:
            active_count = sum(1 for c in members if k in c.active_month_offsets)
            retention_by_offset[f"m{k}"] = _pct_2dp(active_count, cohort_size)

        cohorts.append(
            {
                "cohort_month": cohort_month,
                "cohort_size": cohort_size,
                "total_orders": cohort_orders,
                "repeat_customers": cohort_repeat_cust,
                "total_gmv_usd": _cents_to_usd(cohort_gmv_cents),
                "total_gmv_cents": cohort_gmv_cents,
                "avg_ltv_usd": _cents_to_usd(cohort_avg_ltv_cents),
                "avg_ltv_gross_profit_usd": _cents_to_usd(cohort_avg_gp_ltv_cents),
                "repeat_rate_pct": _pct_2dp(cohort_repeat_cust, cohort_size),
                "retention_by_month_offset": retention_by_offset,
            }
        )

    # ------------------------------------------------------------------
    # RFM Segmentation (all 6 segments guaranteed present)
    # ------------------------------------------------------------------
    seg_grouped: dict[str, list[_CustomerSummary]] = {seg: [] for seg in RFM_SEGMENTS}
    for c in customers:
        seg_grouped[c.segment].append(c)

    segments_dict: dict[str, dict[str, Any]] = {}
    for seg in RFM_SEGMENTS:
        members = seg_grouped[seg]
        cnt = len(members)
        seg_orders = sum(c.order_count for c in members)
        seg_gmv_cents = sum(c.total_gmv_cents for c in members)
        seg_recency_sum = sum(c.recency_days for c in members)
        avg_spend_cents = (
            _round_int_half_up(Decimal(seg_gmv_cents) / Decimal(cnt)) if cnt > 0 else 0
        )
        segments_dict[seg] = {
            "segment": seg,
            "label": _SEGMENT_LABELS[seg],
            "customer_count": cnt,
            "customer_share_pct": _pct_2dp(cnt, total_customers),
            "total_orders": seg_orders,
            "gmv_usd": _cents_to_usd(seg_gmv_cents),
            "gmv_cents": seg_gmv_cents,
            "gmv_share_pct": _pct_2dp(seg_gmv_cents, total_gmv_cents),
            "avg_orders": _ratio_2dp(seg_orders, cnt),
            "avg_spend_usd": _cents_to_usd(avg_spend_cents),
            "avg_recency_days": _ratio_2dp(seg_recency_sum, cnt),
        }

    seg_order_idx = {seg: idx for idx, seg in enumerate(RFM_SEGMENTS)}
    segments_ranked = [
        dict(segments_dict[seg])
        for seg in sorted(
            RFM_SEGMENTS,
            key=lambda s: (
                -int(segments_dict[s]["gmv_cents"]),
                -int(segments_dict[s]["customer_count"]),
                seg_order_idx[s],
            ),
        )
    ]

    # ------------------------------------------------------------------
    # Win-Back Priority Queue (AT_RISK_WHALE & HIBERNATING by spend desc)
    # ------------------------------------------------------------------
    winback_candidates = [c for c in customers if c.segment in _WINBACK_SEGMENTS]
    winback_candidates.sort(
        key=lambda c: (
            -c.total_gmv_cents,
            0 if c.segment == "AT_RISK_WHALE" else 1,
            -c.order_count,
            c.recency_days,
            c.customer_hash,
        )
    )

    winback_targets: list[dict[str, Any]] = []
    total_winback_opportunity_cents = 0
    for c in winback_candidates:
        # Conservative win-back estimate: 1 additional order at the customer's historical AOV.
        est_cents = c.avg_order_value_cents
        total_winback_opportunity_cents += est_cents
        winback_targets.append(
            {
                "customer_hash": c.customer_hash,
                "segment": c.segment,
                "order_count": c.order_count,
                "historical_gmv_usd": _cents_to_usd(c.total_gmv_cents),
                "days_since_last_order": c.recency_days,
                "favorite_product": c.favorite_product,
                "estimated_winback_usd": _cents_to_usd(est_cents),
                "citation": c.last_citation,
            }
        )

    at_risk_whales_cnt = int(segments_dict["AT_RISK_WHALE"]["customer_count"])
    summary = (
        f"{resolved_shop}: {total_orders} orders across {total_customers} pseudonymized customers "
        f"({_cents_to_money_str(total_gmv_cents)} GMV, {repeat_purchase_rate_pct:.1f}% repeat rate, "
        f"LTV:CAC {ltv_to_cac_ratio:.2f}x at {_cents_to_money_str(cac_cents)} CAC); "
        f"{len(winback_targets)} win-back targets ({at_risk_whales_cnt} at-risk whales, "
        f"{_cents_to_money_str(total_winback_opportunity_cents)} est. recovery)."
    )

    return {
        "schema_version": COHORT_SCHEMA_VERSION,
        "shop": resolved_shop,
        "reference_date": ref_date_str,
        "pii_redacted": True,
        "deterministic": True,
        "free": True,
        "offline": True,
        "total_orders": total_orders,
        "skipped_events": skipped_events,
        "total_customers": total_customers,
        "repeat_customers": repeat_customers,
        "repeat_orders": repeat_orders,
        "repeat_purchase_rate_pct": repeat_purchase_rate_pct,
        "orders_per_customer": orders_per_customer,
        "total_gmv_usd": _cents_to_usd(total_gmv_cents),
        "first_order_gmv_usd": _cents_to_usd(first_order_gmv_cents),
        "repeat_gmv_usd": _cents_to_usd(repeat_gmv_cents),
        "revenue_from_repeat_pct": revenue_from_repeat_pct,
        "avg_order_value_usd": _cents_to_usd(aov_cents),
        "total_fees_usd": _cents_to_usd(total_fees_cents),
        "total_shipping_usd": _cents_to_usd(total_shipping_cents),
        "total_cogs_usd": _cents_to_usd(total_cogs_cents),
        "total_gross_profit_usd": _cents_to_usd(total_gp_cents),
        "gross_margin_pct": gross_margin_pct,
        "cogs_fallback_pct": float(cogs_fallback_dec.quantize(_CENT, rounding=ROUND_HALF_UP)),
        "median_customer_spend_usd": _cents_to_usd(median_spend_display_cents),
        "avg_ltv_revenue_usd": _cents_to_usd(avg_ltv_rev_cents),
        "avg_ltv_gross_profit_usd": _cents_to_usd(avg_ltv_gp_cents),
        "cac_usd": _cents_to_usd(cac_cents),
        "ltv_to_cac_ratio": ltv_to_cac_ratio,
        "revenue_ltv_to_cac_ratio": revenue_ltv_to_cac_ratio,
        "payback_orders": payback_orders,
        "cohorts": cohorts,
        "segments": segments_dict,
        "segments_ranked": segments_ranked,
        "winback_targets": winback_targets,
        "total_winback_opportunity_usd": _cents_to_usd(total_winback_opportunity_cents),
        "summary": summary,
    }


# ---------------------------------------------------------------------------
# Deterministic 4-Month Multi-Channel Demo Cohort Generator
# ---------------------------------------------------------------------------


def make_demo_cohort_events(
    seed: int = 42,
    *,
    shop: str = "our shop",
) -> list[dict[str, Any]]:
    """Generate a deterministic 4-month multi-channel order history for cohort & RFM demos.

    Produces 36 distinct customers and 75 orders across 4 monthly acquisition cohorts
    (`2026-07` through `2026-10`) spanning Shopify and Etsy with realistic
    `[shopify_orders.csv:N]` and `[etsy_orders.csv:N]` citations, covering all 6 RFM
    segments (`CHAMPIONS`, `LOYAL`, `AT_RISK_WHALE`, `NEW_PROMISING`, `ONE_TIME_BUYER`,
    and `HIBERNATING`).
    """
    rng = random.Random(seed)
    shop_name = _clean_single_line(shop) or "our shop"

    # (customer_email, channel, order_specs: list[(date_str, product, qty, base_gmv_usd)])
    # Reference max date = 2026-10-28.
    # Cohort 2026-07 (10 customers, 27 orders): 3 CHAMPIONS, 3 AT_RISK_WHALE, 1 LOYAL, 3 HIBERNATING
    # Cohort 2026-08 (10 customers, 21 orders): 2 CHAMPIONS, 2 AT_RISK_WHALE, 3 LOYAL, 3 HIBERNATING
    # Cohort 2026-09 (8 customers, 14 orders):  1 CHAMPIONS, 3 LOYAL, 4 ONE_TIME_BUYER
    # Cohort 2026-10 (8 customers, 13 orders):  1 CHAMPIONS, 2 LOYAL, 5 NEW_PROMISING
    # Total: 36 distinct customers, 75 orders.
    customer_blueprints: list[tuple[str, str, list[tuple[str, str, int, int]]]] = [
        # --- Cohort 2026-07 (10 customers) ---
        # CHAMPIONS (3)
        (
            "maya.lin@example.com",
            "shopify",
            [
                ("2026-07-04", "Handwoven Linen Throw", 1, 88),
                ("2026-07-21", "Handmade Ceramic Mug", 1, 38),
                ("2026-08-09", "Stoneware Matcha Bowl", 2, 76),
                ("2026-09-14", "Botanical Linen Apron", 1, 64),
                ("2026-10-22", "Handwoven Linen Throw", 1, 92),
            ],
        ),
        (
            "daniel.brooks@example.com",
            "shopify",
            [
                ("2026-07-07", "Organic Beeswax Candle Set", 2, 68),
                ("2026-08-12", "Handmade Ceramic Mug", 2, 58),
                ("2026-09-18", "Artisan Olive Wood Board", 1, 74),
                ("2026-10-25", "Organic Beeswax Candle Set", 2, 72),
            ],
        ),
        (
            "priya.patel@example.com",
            "etsy",
            [
                ("2026-07-11", "Brass Wall Hook Set", 2, 76),
                ("2026-08-15", "Stoneware Pour-Over Dripper", 1, 62),
                ("2026-09-20", "Handwoven Linen Throw", 1, 88),
                ("2026-10-20", "Brass Wall Hook Set", 2, 80),
            ],
        ),
        # AT_RISK_WHALE (3) — freq >= 2, last order > 45d before 2026-10-28, spend >= median
        (
            "eleanor.vance@example.com",
            "shopify",
            [
                ("2026-07-05", "Handwoven Linen Throw", 2, 168),
                ("2026-08-03", "Artisan Olive Wood Board", 1, 82),
                ("2026-08-29", "Stoneware Matcha Bowl", 2, 84),
            ],
        ),
        (
            "marcus.reed@example.com",
            "etsy",
            [
                ("2026-07-12", "Custom Brass Wall Hook Set", 2, 96),
                ("2026-08-19", "Handwoven Linen Throw", 1, 94),
                ("2026-09-06", "Botanical Linen Apron", 2, 112),
            ],
        ),
        (
            "sofia.morales@example.com",
            "shopify",
            [
                ("2026-07-16", "Heirloom Ceramic Pitcher", 1, 98),
                ("2026-08-25", "Stoneware Pour-Over Dripper", 2, 114),
            ],
        ),
        # LOYAL (1) — freq >= 2, last order <= 45d
        (
            "noah.kim@example.com",
            "etsy",
            [
                ("2026-07-18", "Handmade Ceramic Mug", 1, 34),
                ("2026-09-25", "Organic Beeswax Candle Set", 1, 42),
                ("2026-10-12", "Botanical Linen Napkin Set", 1, 44),
            ],
        ),
        # HIBERNATING (3) — freq == 1, last order > 60d
        ("chloe.bennett@example.com", "shopify", [("2026-07-08", "Handmade Ceramic Mug", 1, 36)]),
        ("owen.harper@example.com", "etsy", [("2026-07-19", "Botanical Tea Towel", 1, 32)]),
        ("zoe.carter@example.com", "shopify", [("2026-07-24", "Beeswax Pillar Candle", 1, 38)]),
        # --- Cohort 2026-08 (10 customers) ---
        # CHAMPIONS (2)
        (
            "liam.oconnor@example.com",
            "shopify",
            [
                ("2026-08-04", "Artisan Olive Wood Board", 1, 78),
                ("2026-09-08", "Handwoven Linen Throw", 1, 90),
                ("2026-10-03", "Stoneware Matcha Bowl", 2, 78),
                ("2026-10-26", "Heirloom Ceramic Pitcher", 1, 94),
            ],
        ),
        (
            "hannah.cho@example.com",
            "etsy",
            [
                ("2026-08-06", "Botanical Linen Apron", 2, 108),
                ("2026-09-12", "Handmade Ceramic Mug", 2, 64),
                ("2026-10-21", "Stoneware Pour-Over Dripper", 1, 68),
            ],
        ),
        # AT_RISK_WHALE (2) — freq >= 2, recency > 45d, high spend
        (
            "julian.grant@example.com",
            "shopify",
            [
                ("2026-08-02", "Heirloom Ceramic Pitcher", 2, 176),
                ("2026-08-28", "Handwoven Linen Throw", 1, 96),
            ],
        ),
        (
            "claire.dubois@example.com",
            "etsy",
            [
                ("2026-08-08", "Artisan Olive Wood Board", 2, 148),
                ("2026-09-02", "Brass Wall Hook Set", 2, 86),
            ],
        ),
        # LOYAL (3)
        (
            "ethan.ross@example.com",
            "shopify",
            [
                ("2026-08-11", "Handmade Ceramic Mug", 1, 38),
                ("2026-09-29", "Stoneware Matcha Bowl", 1, 46),
            ],
        ),
        (
            "amelia.foster@example.com",
            "etsy",
            [
                ("2026-08-14", "Botanical Linen Napkin Set", 1, 44),
                ("2026-10-06", "Botanical Linen Apron", 1, 56),
            ],
        ),
        (
            "lucas.silva@example.com",
            "shopify",
            [
                ("2026-08-20", "Organic Beeswax Candle Set", 1, 42),
                ("2026-09-24", "Beeswax Pillar Candle", 1, 38),
                ("2026-10-11", "Handmade Ceramic Mug", 1, 36),
            ],
        ),
        # HIBERNATING (3) — freq == 1, recency > 60d (before 2026-08-29)
        ("grace.henderson@example.com", "etsy", [("2026-08-05", "Botanical Tea Towel", 1, 34)]),
        ("caleb.nguyen@example.com", "shopify", [("2026-08-13", "Handmade Ceramic Mug", 1, 36)]),
        ("ruby.sullivan@example.com", "etsy", [("2026-08-21", "Beeswax Pillar Candle", 1, 40)]),
        # --- Cohort 2026-09 (8 customers) ---
        # CHAMPIONS (1)
        (
            "mateo.alvarez@example.com",
            "shopify",
            [
                ("2026-09-03", "Handwoven Linen Throw", 1, 90),
                ("2026-09-19", "Artisan Olive Wood Board", 1, 78),
                ("2026-10-24", "Heirloom Ceramic Pitcher", 1, 96),
            ],
        ),
        # LOYAL (3)
        (
            "aria.bennett@example.com",
            "etsy",
            [
                ("2026-09-07", "Botanical Linen Apron", 1, 56),
                ("2026-10-10", "Botanical Linen Napkin Set", 1, 44),
                ("2026-10-23", "Stoneware Matcha Bowl", 1, 48),
            ],
        ),
        (
            "leo.martinez@example.com",
            "shopify",
            [
                ("2026-09-11", "Stoneware Pour-Over Dripper", 1, 58),
                ("2026-10-15", "Handmade Ceramic Mug", 1, 38),
            ],
        ),
        (
            "nora.wallace@example.com",
            "etsy",
            [
                ("2026-09-15", "Organic Beeswax Candle Set", 1, 46),
                ("2026-10-18", "Brass Wall Hook Set", 1, 52),
            ],
        ),
        # ONE_TIME_BUYER (4) — freq == 1, 31d <= recency <= 60d (2026-08-30 .. 2026-09-27)
        ("sam.cooper@example.com", "shopify", [("2026-09-04", "Handmade Ceramic Mug", 1, 38)]),
        ("mila.jensen@example.com", "etsy", [("2026-09-10", "Botanical Tea Towel", 1, 34)]),
        ("eli.ward@example.com", "shopify", [("2026-09-17", "Beeswax Pillar Candle", 1, 42)]),
        ("ivy.price@example.com", "etsy", [("2026-09-23", "Stoneware Matcha Bowl", 1, 48)]),
        # --- Cohort 2026-10 (8 customers) ---
        # CHAMPIONS (1)
        (
            "sienna.cole@example.com",
            "shopify",
            [
                ("2026-10-02", "Handwoven Linen Throw", 1, 92),
                ("2026-10-14", "Heirloom Ceramic Pitcher", 1, 96),
                ("2026-10-27", "Artisan Olive Wood Board", 1, 82),
            ],
        ),
        # LOYAL (2)
        (
            "jack.turner@example.com",
            "etsy",
            [
                ("2026-10-04", "Botanical Linen Apron", 1, 56),
                ("2026-10-19", "Handmade Ceramic Mug", 2, 64),
            ],
        ),
        (
            "elena.popov@example.com",
            "shopify",
            [
                ("2026-10-07", "Organic Beeswax Candle Set", 1, 48),
                ("2026-10-21", "Botanical Linen Napkin Set", 1, 44),
                ("2026-10-28", "Beeswax Pillar Candle", 1, 38),
            ],
        ),
        # NEW_PROMISING (5) — freq == 1, recency <= 30d
        ("devon.clark@example.com", "shopify", [("2026-10-05", "Handmade Ceramic Mug", 1, 38)]),
        ("tessa.wright@example.com", "etsy", [("2026-10-09", "Botanical Tea Towel", 1, 36)]),
        ("miles.graham@example.com", "shopify", [("2026-10-16", "Stoneware Matcha Bowl", 1, 48)]),
        ("layla.brooks@example.com", "etsy", [("2026-10-22", "Botanical Linen Apron", 1, 58)]),
        ("finn.murphy@example.com", "shopify", [("2026-10-28", "Stoneware Pour-Over Dripper", 1, 62)]),
    ]

    # Flatten into chronological order rows per channel to assign authentic CSV line numbers.
    raw_rows: list[dict[str, Any]] = []
    for email, channel, cust_orders in customer_blueprints:
        for date_str, product, qty, base_gmv in cust_orders:
            jitter = Decimal(0) if seed == 42 else Decimal(rng.randint(0, 4))
            gmv_dec = Decimal(base_gmv) + jitter
            gmv_cents = _decimal_to_cents(gmv_dec)
            if channel == "shopify":
                fees_cents = _decimal_to_cents(gmv_dec * Decimal("0.029") + Decimal("0.30"))
                ship_cents = _decimal_to_cents(Decimal("4.50"))
                src_file = "shopify_orders.csv"
            else:
                fees_cents = _decimal_to_cents(gmv_dec * Decimal("0.095") + Decimal("0.45"))
                ship_cents = _decimal_to_cents(Decimal("4.00"))
                src_file = "etsy_orders.csv"
            net_cents = gmv_cents - fees_cents - ship_cents
            raw_rows.append(
                {
                    "date": date_str,
                    "channel": channel,
                    "source_file": src_file,
                    "customer": email,
                    "product": product,
                    "qty": qty,
                    "gmv_cents": gmv_cents,
                    "fees_cents": fees_cents,
                    "ship_cents": ship_cents,
                    "net_cents": net_cents,
                }
            )

    raw_rows.sort(key=lambda r: (r["date"], r["source_file"], r["customer"], r["product"]))

    line_counters: dict[str, int] = {"shopify_orders.csv": 1, "etsy_orders.csv": 1}
    order_seq = {"shopify": 1000, "etsy": 2000}
    events: list[dict[str, Any]] = []

    for row in raw_rows:
        sf = str(row["source_file"])
        ch = str(row["channel"])
        line_counters[sf] += 1
        line_no = line_counters[sf]
        order_seq[ch] += 1
        oid = f"SH-{order_seq[ch]}" if ch == "shopify" else f"ET-{order_seq[ch]}"

        gmv_cents = int(row["gmv_cents"])
        fees_cents = int(row["fees_cents"])
        ship_cents = int(row["ship_cents"])
        net_cents = int(row["net_cents"])
        product = str(row["product"])
        qty = int(row["qty"])
        date_str = str(row["date"])

        citation = (
            f"[{sf}:{line_no}] {product} qty{qty} "
            f"gmv${_cents_to_str(gmv_cents)} fees${_cents_to_str(fees_cents)} "
            f"net${_cents_to_str(net_cents)}"
        )

        events.append(
            {
                "timestamp": f"{date_str}T12:00:00Z",
                "source": "orders",
                "entity_id": f"order:{ch}:{oid}",
                "value": _cents_to_usd(gmv_cents),
                "metadata": {
                    "channel": ch,
                    "order_id": oid,
                    "date": date_str,
                    "product": product,
                    "qty": qty,
                    "gmv": _cents_to_usd(gmv_cents),
                    "fees": _cents_to_usd(fees_cents),
                    "shipping": _cents_to_usd(ship_cents),
                    "net": _cents_to_usd(net_cents),
                    "customer": str(row["customer"]),
                    "status": "paid",
                    "source_file": sf,
                    "line": line_no,
                    "shop": shop_name,
                    "citation": citation,
                },
            }
        )

    return events


# ---------------------------------------------------------------------------
# Terminal & Markdown Renderers (100% PII-Free)
# ---------------------------------------------------------------------------


def _collect_cohort_offset_keys(cohorts: list[dict[str, Any]]) -> list[str]:
    offsets: set[int] = set()
    for row in cohorts:
        ret = _as_dict(row.get("retention_by_month_offset"))
        for k in ret:
            if k.startswith("m") and k[1:].isdigit():
                offsets.add(int(k[1:]))
    if not offsets:
        return ["m0"]
    return [f"m{i}" for i in sorted(offsets)]


def render_cohort_terminal(report: dict[str, Any]) -> str:
    """Render a crisp ASCII/UTF-8 terminal report for Cohort Retention & RFM/LTV."""
    shop = _clean_single_line(report.get("shop") or "our shop")
    ref_date = _clean_single_line(report.get("reference_date") or "N/A")
    summary = _clean_single_line(report.get("summary") or "")
    pii_flag = "PII REDACTED" if report.get("pii_redacted", True) else "UNVERIFIED"

    total_orders = int(report.get("total_orders", 0) or 0)
    total_customers = int(report.get("total_customers", 0) or 0)
    repeat_customers = int(report.get("repeat_customers", 0) or 0)
    repeat_rate = float(report.get("repeat_purchase_rate_pct", 0.0) or 0.0)
    orders_per_cust = float(report.get("orders_per_customer", 0.0) or 0.0)
    total_gmv = float(report.get("total_gmv_usd", 0.0) or 0.0)
    repeat_gmv = float(report.get("repeat_gmv_usd", 0.0) or 0.0)
    rev_repeat_pct = float(report.get("revenue_from_repeat_pct", 0.0) or 0.0)
    aov = float(report.get("avg_order_value_usd", 0.0) or 0.0)
    ltv_rev = float(report.get("avg_ltv_revenue_usd", 0.0) or 0.0)
    ltv_gp = float(report.get("avg_ltv_gross_profit_usd", 0.0) or 0.0)
    cac = float(report.get("cac_usd", 0.0) or 0.0)
    ltv_cac = float(report.get("ltv_to_cac_ratio", 0.0) or 0.0)
    payback = float(report.get("payback_orders", 0.0) or 0.0)
    winback_total = float(report.get("total_winback_opportunity_usd", 0.0) or 0.0)

    cohorts = [c for c in (report.get("cohorts") or []) if isinstance(c, dict)]
    seg_rows = [s for s in (report.get("segments_ranked") or []) if isinstance(s, dict)]
    if not seg_rows:
        seg_map = _as_dict(report.get("segments"))
        seg_rows = [_as_dict(seg_map.get(s)) for s in RFM_SEGMENTS if s in seg_map]
    winbacks = [w for w in (report.get("winback_targets") or []) if isinstance(w, dict)]

    bar = "=" * 92
    sep = "-" * 92
    lines: list[str] = [
        bar,
        f"OMNI-ONE COHORT RETENTION & RFM/LTV ENGINE | {shop} | {pii_flag}",
        summary,
        bar,
        (
            f"  Ref Date: {ref_date} | Orders: {total_orders} | Customers: {total_customers} "
            f"| Repeat: {repeat_customers} ({repeat_rate:.2f}%) | Orders/Cust: {orders_per_cust:.2f}"
        ),
        (
            f"  Total GMV: ${total_gmv:,.2f} | Repeat GMV: ${repeat_gmv:,.2f} ({rev_repeat_pct:.2f}%) "
            f"| AOV: ${aov:,.2f}"
        ),
        (
            f"  LTV (Rev): ${ltv_rev:,.2f} | LTV (Gross Profit): ${ltv_gp:,.2f} "
            f"| CAC: ${cac:,.2f} | LTV:CAC: {ltv_cac:.2f}x | Payback: {payback:.2f} orders"
        ),
        "",
        "MONTHLY ACQUISITION COHORTS",
        sep,
    ]

    if cohorts:
        m_keys = _collect_cohort_offset_keys(cohorts)[:6]
        m_hdr = " ".join(f"{k:>7}" for k in m_keys)
        lines.append(
            f"  {'Cohort':<8} {'Size':>5} {'Orders':>6} {'GMV':>11} {'Avg LTV':>9} {'Repeat%':>8}  {m_hdr}"
        )
        lines.append(sep)
        for row in cohorts:
            ret = _as_dict(row.get("retention_by_month_offset"))
            m_vals = " ".join(
                f"{float(ret[k]):>6.1f}%" if k in ret else f"{'--':>7}" for k in m_keys
            )
            lines.append(
                f"  {str(row.get('cohort_month') or ''):<8} "
                f"{int(row.get('cohort_size', 0) or 0):>5} "
                f"{int(row.get('total_orders', 0) or 0):>6} "
                f"${float(row.get('total_gmv_usd', 0.0) or 0.0):>10,.2f} "
                f"${float(row.get('avg_ltv_usd', 0.0) or 0.0):>8,.2f} "
                f"{float(row.get('repeat_rate_pct', 0.0) or 0.0):>7.1f}%  "
                f"{m_vals}"
            )
    else:
        lines.append("  No cohort activity found.")

    lines.extend(["", "RFM CUSTOMER SEGMENTATION", sep])
    lines.append(
        f"  {'Segment':<16} {'Cust':>5} {'Orders':>7} {'GMV':>11} {'Share%':>8} {'AvgOrd':>7} {'AvgSpend':>10}"
    )
    lines.append(sep)
    for seg in seg_rows:
        lines.append(
            f"  {str(seg.get('segment') or ''):<16} "
            f"{int(seg.get('customer_count', 0) or 0):>5} "
            f"{int(seg.get('total_orders', 0) or 0):>7} "
            f"${float(seg.get('gmv_usd', 0.0) or 0.0):>10,.2f} "
            f"{float(seg.get('gmv_share_pct', 0.0) or 0.0):>7.1f}% "
            f"{float(seg.get('avg_orders', 0.0) or 0.0):>7.2f} "
            f"${float(seg.get('avg_spend_usd', 0.0) or 0.0):>9,.2f}"
        )

    lines.extend(
        [
            "",
            f"WIN-BACK PRIORITY QUEUE ({len(winbacks)} targets | Est. Recovery: ${winback_total:,.2f})",
            sep,
        ]
    )
    if winbacks:
        lines.append(
            f"  {'Customer Hash':<18} {'Segment':<14} {'Ord':>3} {'Hist GMV':>10} "
            f"{'Idle':>5} {'EstWin':>9}  {'Cite'}"
        )
        lines.append(sep)
        for item in winbacks[:15]:
            lines.append(
                f"  {str(item.get('customer_hash') or ''):<18} "
                f"{str(item.get('segment') or ''):<14} "
                f"{int(item.get('order_count', 0) or 0):>3} "
                f"${float(item.get('historical_gmv_usd', 0.0) or 0.0):>9,.2f} "
                f"{int(item.get('days_since_last_order', 0) or 0):>4}d "
                f"${float(item.get('estimated_winback_usd', 0.0) or 0.0):>8,.2f}  "
                f"{str(item.get('citation') or '')}"
            )
            prod = _clean_single_line(item.get("favorite_product") or "")
            if prod:
                lines.append(f"    Favorite: {prod}")
        if len(winbacks) > 15:
            lines.append(f"  ... and {len(winbacks) - 15} more win-back targets.")
    else:
        lines.append("  No dormant win-back targets identified.")

    lines.append(bar)
    return "\n".join(lines) + "\n"


def render_cohort_markdown(report: dict[str, Any]) -> str:
    """Render a digest/PR/Slack-ready Markdown Cohort Retention & RFM/LTV report."""
    shop = _md_escape(report.get("shop") or "our shop")
    schema = _md_escape(report.get("schema_version") or COHORT_SCHEMA_VERSION)
    ref_date = _md_escape(report.get("reference_date") or "N/A")
    summary = _clean_single_line(report.get("summary") or "")
    pii_redacted = bool(report.get("pii_redacted", True))

    total_orders = int(report.get("total_orders", 0) or 0)
    total_customers = int(report.get("total_customers", 0) or 0)
    repeat_customers = int(report.get("repeat_customers", 0) or 0)
    repeat_rate = float(report.get("repeat_purchase_rate_pct", 0.0) or 0.0)
    orders_per_cust = float(report.get("orders_per_customer", 0.0) or 0.0)
    total_gmv = float(report.get("total_gmv_usd", 0.0) or 0.0)
    repeat_gmv = float(report.get("repeat_gmv_usd", 0.0) or 0.0)
    rev_repeat_pct = float(report.get("revenue_from_repeat_pct", 0.0) or 0.0)
    aov = float(report.get("avg_order_value_usd", 0.0) or 0.0)
    ltv_rev = float(report.get("avg_ltv_revenue_usd", 0.0) or 0.0)
    ltv_gp = float(report.get("avg_ltv_gross_profit_usd", 0.0) or 0.0)
    cac = float(report.get("cac_usd", 0.0) or 0.0)
    ltv_cac = float(report.get("ltv_to_cac_ratio", 0.0) or 0.0)
    payback = float(report.get("payback_orders", 0.0) or 0.0)
    winback_total = float(report.get("total_winback_opportunity_usd", 0.0) or 0.0)

    cohorts = [c for c in (report.get("cohorts") or []) if isinstance(c, dict)]
    seg_rows = [s for s in (report.get("segments_ranked") or []) if isinstance(s, dict)]
    if not seg_rows:
        seg_map = _as_dict(report.get("segments"))
        seg_rows = [_as_dict(seg_map.get(s)) for s in RFM_SEGMENTS if s in seg_map]
    winbacks = [w for w in (report.get("winback_targets") or []) if isinstance(w, dict)]

    lines: list[str] = [
        f"## Omni-One Cohort Retention & RFM/LTV Report: {shop}",
        "",
        f"> **{summary}**",
        "",
        (
            f"- **Schema**: `{schema}` | **Reference Date**: `{ref_date}` | "
            f"**PII Redacted**: `{pii_redacted}`"
        ),
        (
            f"- **Orders**: `{total_orders}` | **Customers**: `{total_customers}` | "
            f"**Repeat Customers**: `{repeat_customers}` (`{repeat_rate:.2f}%`) | "
            f"**Orders/Customer**: `{orders_per_cust:.2f}`"
        ),
        (
            f"- **Total GMV**: `${total_gmv:,.2f}` | **Repeat GMV**: `${repeat_gmv:,.2f}` "
            f"(`{rev_repeat_pct:.2f}%`) | **AOV**: `${aov:,.2f}`"
        ),
        (
            f"- **Avg LTV (Revenue)**: `${ltv_rev:,.2f}` | **Avg LTV (Gross Profit)**: `${ltv_gp:,.2f}` | "
            f"**CAC**: `${cac:,.2f}` | **LTV:CAC**: `{ltv_cac:.2f}x` | **Payback**: `{payback:.2f} orders`"
        ),
        (
            f"- **Win-Back Opportunity**: `${winback_total:,.2f}` across "
            f"`{len(winbacks)}` pseudonymized targets"
        ),
        "",
        "### Monthly Acquisition Cohorts",
        "",
    ]

    if cohorts:
        m_keys = _collect_cohort_offset_keys(cohorts)[:6]
        hdr_cols = " | ".join(m_keys)
        align_cols = " | ".join("---:" for _ in m_keys)
        lines.extend(
            [
                f"| Cohort | Size | Orders | Total GMV | Avg LTV | Repeat Rate | {hdr_cols} |",
                f"| --- | ---: | ---: | ---: | ---: | ---: | {align_cols} |",
            ]
        )
        for row in cohorts:
            ret = _as_dict(row.get("retention_by_month_offset"))
            m_cells = " | ".join(
                f"{float(ret[k]):.1f}%" if k in ret else "—" for k in m_keys
            )
            lines.append(
                f"| `{_md_escape(row.get('cohort_month'))}` "
                f"| {int(row.get('cohort_size', 0) or 0)} "
                f"| {int(row.get('total_orders', 0) or 0)} "
                f"| ${float(row.get('total_gmv_usd', 0.0) or 0.0):,.2f} "
                f"| ${float(row.get('avg_ltv_usd', 0.0) or 0.0):,.2f} "
                f"| {float(row.get('repeat_rate_pct', 0.0) or 0.0):.1f}% "
                f"| {m_cells} |"
            )
    else:
        lines.append("_No cohort activity found._")

    lines.extend(["", "### RFM Customer Segmentation", ""])
    lines.extend(
        [
            "| Segment | Customers | Orders | GMV | GMV Share | Avg Orders | Avg Spend |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for seg in seg_rows:
        lines.append(
            f"| `{_md_escape(seg.get('segment'))}` "
            f"| {int(seg.get('customer_count', 0) or 0)} "
            f"| {int(seg.get('total_orders', 0) or 0)} "
            f"| ${float(seg.get('gmv_usd', 0.0) or 0.0):,.2f} "
            f"| {float(seg.get('gmv_share_pct', 0.0) or 0.0):.2f}% "
            f"| {float(seg.get('avg_orders', 0.0) or 0.0):.2f} "
            f"| ${float(seg.get('avg_spend_usd', 0.0) or 0.0):,.2f} |"
        )

    lines.extend(["", "### Win-Back Priority Queue", ""])
    if winbacks:
        lines.extend(
            [
                "| Customer Hash | Segment | Orders | Historical GMV | Days Idle | Est. Win-Back | Favorite Product | Citation |",
                "| --- | --- | ---: | ---: | ---: | ---: | --- | --- |",
            ]
        )
        for item in winbacks[:15]:
            lines.append(
                f"| `{_md_escape(item.get('customer_hash'))}` "
                f"| `{_md_escape(item.get('segment'))}` "
                f"| {int(item.get('order_count', 0) or 0)} "
                f"| ${float(item.get('historical_gmv_usd', 0.0) or 0.0):,.2f} "
                f"| {int(item.get('days_since_last_order', 0) or 0)}d "
                f"| ${float(item.get('estimated_winback_usd', 0.0) or 0.0):,.2f} "
                f"| {_md_escape(item.get('favorite_product'))} "
                f"| `{_md_escape(item.get('citation'))}` |"
            )
        if len(winbacks) > 15:
            lines.append("")
            lines.append(f"_Showing top 15 of {len(winbacks)} win-back targets._")
    else:
        lines.append("_No dormant win-back targets identified._")

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "COHORT_SCHEMA_VERSION",
    "RFM_SEGMENTS",
    "pseudonymize_customer",
    "analyze_customer_cohorts",
    "make_demo_cohort_events",
    "render_cohort_terminal",
    "render_cohort_markdown",
]
