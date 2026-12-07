"""
Marketplace & Payment Fee Schedule Auditor & Overcharge Dispute Generator.
==========================================================================
100% deterministic, exact-`Decimal`, stdlib-only, offline, $0 pure sidecar that
audits marketplace orders and payment-processor settlements against published or
custom fee schedules, classifies hidden fee surcharges, quantifies 30-day and
annualized cash recovery, and generates copy-paste platform dispute tickets
anchored to verbatim `[file:line]` citations.

Design guarantees:
- 100% exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`): zero IEEE-754
  floating-point drift on fractional pennies, rate schedules, or totals.
- Pure sidecar: NEVER mutates input events, close dicts, or schedule dicts.
- Dual-input support: audits line-level Seller OS `events` (`source` in
  `("orders", "payout")`) OR falls back gracefully to a sealed Daily Close dict
  (using `close["channels"]` / `close["sku_pnl"]` channel breakdowns or
  `close["kpis"]` when line-level events are unavailable).
- Zero third-party dependencies, zero LLM arithmetic, offline, $0.
"""
from __future__ import annotations

import contextlib
import math
import random
import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

FEE_AUDIT_SCHEMA_VERSION = "fee-audit-1.0"

DEFAULT_FEE_SCHEDULES: dict[str, dict[str, Any]] = {
    "shopify": {
        "rate_pct": "2.90",
        "fixed_usd": "0.30",
        "label": "Shopify Payments (Standard)",
        "notes": "2.9% + $0.30 domestic card",
    },
    "etsy": {
        "rate_pct": "9.50",
        "fixed_usd": "0.45",
        "label": "Etsy Standard (6.5% txn + 3% pay + $0.25 + $0.20)",
        "notes": "Excludes 12-15% Offsite Ads",
    },
    "amazon": {
        "rate_pct": "15.00",
        "fixed_usd": "0.00",
        "label": "Amazon Referral Standard",
        "notes": "15% standard category referral",
    },
    "stripe": {
        "rate_pct": "2.90",
        "fixed_usd": "0.30",
        "label": "Stripe Standard Card",
        "notes": "2.9% + $0.30 domestic",
    },
    "paypal": {
        "rate_pct": "3.49",
        "fixed_usd": "0.49",
        "label": "PayPal Standard Checkout",
        "notes": "3.49% + $0.49 US commercial",
    },
    "square": {
        "rate_pct": "2.60",
        "fixed_usd": "0.10",
        "label": "Square Standard",
        "notes": "2.6% + $0.10",
    },
    "tiktok": {
        "rate_pct": "6.00",
        "fixed_usd": "0.00",
        "label": "TikTok Shop Referral",
        "notes": "6% standard referral",
    },
    "ebay": {
        "rate_pct": "13.25",
        "fixed_usd": "0.30",
        "label": "eBay Final Value Fee",
        "notes": "13.25% + $0.30 per order",
    },
}

_CENT = Decimal("0.01")
_ONE = Decimal(1)
_HUNDRED = Decimal(100)
_TEN_THOUSAND = Decimal(10000)
_DAYS_30 = Decimal(30)
_DAYS_365 = Decimal(365)
_ISO_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")

_CHANNEL_ALIASES: dict[str, str] = {
    "shopify_payments": "shopify",
    "shopify payments": "shopify",
    "shopify_orders": "shopify",
    "etsy_payments": "etsy",
    "etsy payments": "etsy",
    "etsy_settlement": "etsy",
    "amazon_fba": "amazon",
    "amazon_fbm": "amazon",
    "amazon_seller": "amazon",
    "stripe_payments": "stripe",
    "stripe_payouts": "stripe",
    "paypal_checkout": "paypal",
    "square_pos": "square",
    "tiktok_shop": "tiktok",
    "tiktok shop": "tiktok",
    "ebay_managed": "ebay",
}

_ROOT_CAUSE_LABELS: dict[str, str] = {
    "etsy_offsite_ads_surcharge": "Etsy Offsite Ads auto-enrollment surcharge (12-15% extra)",
    "cross_border_or_fx_surcharge": "Cross-border card or FX conversion surcharge (+100 to +300 bps)",
    "category_or_weight_tier_misclassification": "Category referral or weight/dimension tier misclassification",
    "unscheduled_fee_overcharge": "Unscheduled fee overcharge above published rate card",
}

_CHANNEL_DISPLAY_NAMES: dict[str, str] = {
    "shopify": "Shopify",
    "etsy": "Etsy",
    "amazon": "Amazon",
    "stripe": "Stripe",
    "paypal": "PayPal",
    "square": "Square",
    "tiktok": "TikTok Shop",
    "ebay": "eBay",
}


# ---------------------------------------------------------------------------
# Exact Decimal & integer-cent helpers
# ---------------------------------------------------------------------------


def _to_decimal(value: Any) -> Decimal:
    """Convert any numeric or money-string value to exact `Decimal` (0 on invalid/NaN)."""
    if value is None or isinstance(value, bool):
        return Decimal(0)
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return Decimal(0)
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
            return Decimal(0)
        try:
            dec = Decimal(raw)
        except (InvalidOperation, ValueError):
            return Decimal(0)
    if dec.is_nan() or dec.is_infinite():
        return Decimal(0)
    return dec


def _decimal_to_cents(dec: Decimal) -> int:
    """Quantize a `Decimal` dollar amount to exact integer cents using `ROUND_HALF_UP`."""
    if dec.is_nan() or dec.is_infinite():
        return 0
    quantized = dec.quantize(_CENT, rounding=ROUND_HALF_UP)
    return int(quantized * _HUNDRED)


def _to_cents(value: Any) -> int:
    """Convert any numeric value to exact integer cents using `ROUND_HALF_UP`."""
    return _decimal_to_cents(_to_decimal(value))


def _cents_to_usd(cents: int) -> float:
    return float(Decimal(cents) / _HUNDRED)


def _cents_to_str(cents: int) -> str:
    return f"{Decimal(cents) / _HUNDRED:.2f}"


def _round_int_half_up(dec: Decimal) -> int:
    if dec.is_nan() or dec.is_infinite():
        return 0
    return int(dec.quantize(_ONE, rounding=ROUND_HALF_UP))


def _format_decimal_2plus(dec: Decimal) -> str:
    """Format Decimal with at least 2 decimal places without truncating finer precision."""
    if dec == dec.quantize(_CENT):
        return f"{dec.quantize(_CENT):.2f}"
    norm = dec.normalize()
    text = format(norm, "f")
    if "." not in text:
        return f"{text}.00"
    frac = text.split(".", 1)[1]
    if len(frac) < 2:
        return f"{text}{'0' * (2 - len(frac))}"
    return text


def _pct_from_cents(num_cents: int, denom_cents: int) -> float:
    if denom_cents <= 0:
        return 0.0
    pct = (Decimal(num_cents) * _HUNDRED / Decimal(denom_cents)).quantize(
        _CENT,
        rounding=ROUND_HALF_UP,
    )
    return float(pct)


def _bps_from_cents(fee_cents: int, gmv_cents: int) -> int:
    if gmv_cents <= 0:
        return 0
    return _round_int_half_up((Decimal(fee_cents) / Decimal(gmv_cents)) * _TEN_THOUSAND)


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _extract_date_str(raw_date: Any, timestamp: Any = None) -> str:
    for candidate in (raw_date, timestamp):
        if isinstance(candidate, datetime):
            return candidate.date().isoformat()
        if isinstance(candidate, date):
            return candidate.isoformat()
        if isinstance(candidate, str):
            m = _ISO_DATE_RE.search(candidate.strip())
            if m:
                return m.group(0)
    return ""


# ---------------------------------------------------------------------------
# Schedule normalization & channel inference
# ---------------------------------------------------------------------------


def _build_active_schedules(
    overrides: dict[str, dict[str, Any]] | None,
) -> dict[str, dict[str, Any]]:
    """Return a fresh schedule map merging `DEFAULT_FEE_SCHEDULES` with optional overrides.

    Pure helper: never mutates `DEFAULT_FEE_SCHEDULES` or caller `overrides`.
    """
    active: dict[str, dict[str, Any]] = {}
    for ch, raw in DEFAULT_FEE_SCHEDULES.items():
        rate_dec = _to_decimal(raw.get("rate_pct", "0.00"))
        fixed_dec = _to_decimal(raw.get("fixed_usd", "0.00"))
        active[ch] = {
            "channel": ch,
            "rate_pct_dec": rate_dec,
            "fixed_usd_dec": fixed_dec,
            "rate_pct": _format_decimal_2plus(rate_dec),
            "fixed_usd": _format_decimal_2plus(fixed_dec),
            "label": str(raw.get("label") or f"{ch.title()} Standard"),
            "notes": str(raw.get("notes") or ""),
        }

    if isinstance(overrides, dict):
        for raw_ch, raw_spec in overrides.items():
            if not isinstance(raw_spec, dict):
                continue
            ch_key = _normalize_channel_token(str(raw_ch or ""), active_keys=set(active.keys()))
            if not ch_key:
                continue
            base = active.get(ch_key)
            rate_dec = (
                _to_decimal(raw_spec["rate_pct"])
                if "rate_pct" in raw_spec and raw_spec["rate_pct"] is not None
                else (base["rate_pct_dec"] if base is not None else Decimal(0))
            )
            fixed_dec = (
                _to_decimal(raw_spec["fixed_usd"])
                if "fixed_usd" in raw_spec and raw_spec["fixed_usd"] is not None
                else (base["fixed_usd_dec"] if base is not None else Decimal(0))
            )
            label = str(
                raw_spec.get("label")
                or (base["label"] if base is not None else f"{ch_key.title()} Custom Schedule")
            )
            notes = str(
                raw_spec.get("notes")
                or (base["notes"] if base is not None else "Custom fee schedule override")
            )
            active[ch_key] = {
                "channel": ch_key,
                "rate_pct_dec": rate_dec,
                "fixed_usd_dec": fixed_dec,
                "rate_pct": _format_decimal_2plus(rate_dec),
                "fixed_usd": _format_decimal_2plus(fixed_dec),
                "label": label,
                "notes": notes,
            }

    return active


def _normalize_channel_token(raw: str, *, active_keys: set[str]) -> str:
    cleaned = raw.strip().lower()
    if not cleaned:
        return ""
    if cleaned in active_keys:
        return cleaned
    if cleaned in _CHANNEL_ALIASES:
        return _CHANNEL_ALIASES[cleaned]
    compact = re.sub(r"[^a-z0-9]+", "_", cleaned).strip("_")
    if compact in active_keys:
        return compact
    if compact in _CHANNEL_ALIASES:
        return _CHANNEL_ALIASES[compact]
    return compact


def _infer_event_channel(event: dict[str, Any], active_keys: set[str]) -> str:
    """Resolve canonical channel name from metadata, source_file, entity_id, or citation."""
    md = _as_dict(event.get("metadata"))
    explicit_raw = str(md.get("channel") or event.get("channel") or "").strip()
    if explicit_raw:
        norm = _normalize_channel_token(explicit_raw, active_keys=active_keys)
        if norm in active_keys:
            return norm
        # Check prefix/substring match against known schedule keys only for canonical prefixes
        for key in sorted(active_keys, key=len, reverse=True):
            if norm.startswith(f"{key}_") or norm.endswith(f"_{key}"):
                return key
        return norm or "unknown"

    haystacks = [
        str(md.get("source_file") or ""),
        str(event.get("entity_id") or ""),
        str(md.get("citation") or ""),
    ]
    combined = " ".join(haystacks).lower()
    # Sort longer keys first to avoid partial collisions
    for key in sorted(active_keys, key=len, reverse=True):
        if re.search(rf"(?<![a-z0-9]){re.escape(key)}(?![a-z0-9])", combined):
            return key
    for key in sorted(active_keys, key=len, reverse=True):
        if key in combined:
            return key
    return "unknown"


# ---------------------------------------------------------------------------
# Classification & dispute ticket generation
# ---------------------------------------------------------------------------


def _classify_root_cause(channel: str, excess_bps: int) -> str:
    """Deterministically classify the likely root cause of a flagged fee overcharge."""
    if channel == "etsy" and excess_bps >= 1000:
        return "etsy_offsite_ads_surcharge"
    if channel in ("stripe", "paypal", "shopify") and 100 <= excess_bps <= 300:
        return "cross_border_or_fx_surcharge"
    if channel in ("amazon", "ebay") and excess_bps >= 200:
        return "category_or_weight_tier_misclassification"
    return "unscheduled_fee_overcharge"


def _build_dispute_ticket(
    channel: str,
    schedule: dict[str, Any],
    items: list[dict[str, Any]],
    shop: str,
) -> str:
    """Build a copy-paste ready Platform Fee Dispute Ticket for a single channel."""
    display = _CHANNEL_DISPLAY_NAMES.get(channel, channel.title())
    label = str(schedule["label"])
    rate_pct = str(schedule["rate_pct"])
    fixed_usd = str(schedule["fixed_usd"])
    total_cents = sum(int(item["overcharge_cents"]) for item in items)
    total_claim_str = _cents_to_str(total_cents)
    order_count = len(items)

    causes_seen: list[str] = []
    for item in items:
        rc = str(item["root_cause"])
        if rc not in causes_seen:
            causes_seen.append(rc)

    lines: list[str] = [
        (
            f"Subject: Fee Overcharge Dispute & Credit Request — {shop} "
            f"({label}) — Claim ${total_claim_str} ({order_count} order(s))"
        ),
        "",
        f"Hello {display} Seller Support,",
        "",
        (
            f"We audited our {shop} settlement records against the scheduled {label} "
            f"fee schedule ({rate_pct}% + ${fixed_usd} per order) and identified "
            f"{order_count} order(s) with unscheduled fee overcharges totaling ${total_claim_str}."
        ),
        "",
        "Affected Orders:",
    ]

    for idx, item in enumerate(items, 1):
        date_display = str(item.get("date") or "N/A")
        product = _clean_single_line(item.get("product") or f"Order {item['order_id']}")
        gmv_str = _cents_to_str(_to_cents(item["gmv_usd"]))
        actual_str = _cents_to_str(int(item["actual_fee_cents"]))
        expected_str = _cents_to_str(int(item["expected_fee_cents"]))
        delta_str = _cents_to_str(int(item["overcharge_cents"]))
        rc = str(item["root_cause"])
        rc_label = str(item["root_cause_label"])
        cite = str(item["citation"])

        lines.extend(
            [
                f"{idx}. Order {item['order_id']} | Date: {date_display} | Product: {product}",
                (
                    f"   GMV: ${gmv_str} | Actual Fee: ${actual_str} ({item['actual_bps']} bps) | "
                    f"Scheduled Fee: ${expected_str} ({item['scheduled_bps']} bps)"
                ),
                (
                    f"   Overcharge: +${delta_str} (+{item['excess_bps']} bps) | "
                    f"Likely Cause: {rc_label} [{rc}]"
                ),
                f"   Citation: {cite}",
            ]
        )

    cause_summary = "; ".join(_ROOT_CAUSE_LABELS.get(c, c) for c in causes_seen)
    lines.extend(
        [
            "",
            f"Total Claim Amount: ${total_claim_str} ({total_cents} cents across {order_count} order(s))",
            f"Likely Root Cause(s): {cause_summary}",
            "",
            "Requested Resolution:",
            "1. Please provide an itemized fee calculation for every order ID cited above.",
            (
                f"2. Please issue a fee credit of ${total_claim_str} to our {shop} payout balance "
                f"for fees assessed above the {rate_pct}% + ${fixed_usd} schedule."
            ),
        ]
    )

    step = 3
    if "etsy_offsite_ads_surcharge" in causes_seen:
        lines.append(
            f"{step}. Please confirm Offsite Ads attribution details and shop opt-out eligibility."
        )
        step += 1
    if "cross_border_or_fx_surcharge" in causes_seen:
        lines.append(
            f"{step}. Please verify card-issuer country and FX/cross-border surcharge eligibility "
            "for each flagged charge."
        )
        step += 1
    if "category_or_weight_tier_misclassification" in causes_seen:
        lines.append(
            f"{step}. Please re-verify product category referral tier and weight/dimension "
            "measurements and apply retroactive fee adjustments."
        )

    lines.extend(["", "Thank you,", shop])
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Input extractors (events list OR sealed close dict fallback)
# ---------------------------------------------------------------------------


def _allocate_orders_proportionally(
    total_orders: int,
    channel_gmvs: list[tuple[str, int]],
) -> dict[str, int]:
    """Deterministically distribute `total_orders` across channels via largest remainder."""
    positive = [(ch, gmv_c) for ch, gmv_c in channel_gmvs if gmv_c > 0]
    if not positive:
        return {}
    n_ch = len(positive)
    total_ord = max(n_ch, int(total_orders)) if total_orders > 0 else n_ch
    total_gmv = sum(gmv_c for _, gmv_c in positive)
    if total_gmv <= 0:
        return {ch: 1 for ch, _ in positive}

    if total_ord == n_ch:
        return {ch: 1 for ch, _ in positive}

    # Guarantee each active channel receives at least 1 order, distribute remaining proportionally.
    alloc: dict[str, int] = {ch: 1 for ch, _ in positive}
    remaining = total_ord - n_ch
    if remaining <= 0:
        return alloc

    quotas: list[tuple[Decimal, str]] = []
    assigned = 0
    for ch, gmv_c in positive:
        exact = Decimal(remaining) * Decimal(gmv_c) / Decimal(total_gmv)
        whole = int(exact)
        alloc[ch] += whole
        assigned += whole
        quotas.append((exact - Decimal(whole), ch))

    leftover = remaining - assigned
    # Deterministic tie-break: higher fractional remainder, then channel name ascending.
    quotas.sort(key=lambda pair: (-pair[0], pair[1]))
    for i in range(leftover):
        alloc[quotas[i][1]] += 1
    return alloc


def _extract_rows_from_events(
    events: list[dict[str, Any]],
    active_keys: set[str],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for idx, ev in enumerate(events, 1):
        if not isinstance(ev, dict):
            continue
        source = str(ev.get("source") or "").strip().lower()
        if source not in ("orders", "payout"):
            continue
        md = _as_dict(ev.get("metadata"))
        channel = _infer_event_channel(ev, active_keys)

        raw_gmv = (
            md["gmv"]
            if "gmv" in md and md["gmv"] is not None
            else (
                md["gross"]
                if "gross" in md and md["gross"] is not None
                else (
                    ev["gmv"]
                    if "gmv" in ev and ev["gmv"] is not None
                    else ev.get("value", 0)
                )
            )
        )
        raw_fees = (
            md["fees"]
            if "fees" in md and md["fees"] is not None
            else (
                md["fee"]
                if "fee" in md and md["fee"] is not None
                else ev.get("fees", 0)
            )
        )

        gmv_dec = _to_decimal(raw_gmv)
        gmv_cents = _decimal_to_cents(gmv_dec)
        actual_fee_cents = _to_cents(raw_fees)

        order_id = str(md.get("order_id") or "").strip()
        if not order_id:
            eid = str(ev.get("entity_id") or "").strip()
            tail = eid.rsplit(":", 1)[-1].strip() if ":" in eid else eid
            order_id = tail or f"{channel.upper()}-{idx}"

        product = _clean_single_line(
            md.get("product") or md.get("item") or md.get("description") or f"Order {order_id}"
        )
        date_str = _extract_date_str(md.get("date"), ev.get("timestamp"))

        raw_cite = str(md.get("citation") or "").strip()
        if raw_cite:
            citation = raw_cite
        else:
            src_file = str(md.get("source_file") or f"{channel}_{source}.csv").strip()
            line_no = md.get("line", idx)
            citation = (
                f"[{src_file}:{line_no}] {product} "
                f"gmv${_cents_to_str(gmv_cents)} fees${_cents_to_str(actual_fee_cents)}"
            )

        rows.append(
            {
                "channel": channel,
                "order_id": order_id,
                "product": product,
                "date": date_str,
                "gmv_dec": gmv_dec,
                "gmv_cents": gmv_cents,
                "actual_fee_cents": actual_fee_cents,
                "orders_count": 1,
                "citation": citation,
            }
        )
    return rows


def _extract_rows_from_close(
    close: dict[str, Any],
    active_keys: set[str],
) -> tuple[str, list[dict[str, Any]]]:
    """Extract auditable rows from a sealed close dict without mutating it."""
    # 1. Embedded line-level events inside dict wrapper
    embedded_events = close.get("events")
    if isinstance(embedded_events, list) and embedded_events:
        return "events", _extract_rows_from_events(embedded_events, active_keys)

    close_date = _extract_date_str(close.get("date"))

    # 2. Explicit channel breakdown dict (`channels`, `channel_breakdown`, `by_channel`)
    for key in ("channels", "channel_breakdown", "by_channel"):
        raw_ch_map = close.get(key)
        if isinstance(raw_ch_map, dict) and raw_ch_map:
            rows: list[dict[str, Any]] = []
            for raw_ch, stats in sorted(raw_ch_map.items(), key=lambda kv: str(kv[0])):
                if not isinstance(stats, dict):
                    continue
                ch = _normalize_channel_token(str(raw_ch), active_keys=active_keys) or "unknown"
                gmv_raw = stats.get("gmv_usd", stats.get("gmv", 0))
                fees_raw = stats.get("actual_fees_usd", stats.get("fees_usd", stats.get("fees", 0)))
                gmv_dec = _to_decimal(gmv_raw)
                gmv_cents = _decimal_to_cents(gmv_dec)
                actual_fee_cents = _to_cents(fees_raw)
                ord_raw = stats.get("orders_audited", stats.get("orders", stats.get("orders_count", 1)))
                try:
                    ord_count = max(1, int(float(ord_raw or 1)))
                except (TypeError, ValueError):
                    ord_count = 1
                cite = str(stats.get("citation") or f"[close:{key}:{ch}]")
                rows.append(
                    {
                        "channel": ch,
                        "order_id": f"CLOSE-{ch.upper()}",
                        "product": f"{_CHANNEL_DISPLAY_NAMES.get(ch, ch.title())} Close Aggregate ({ord_count} orders)",
                        "date": close_date,
                        "gmv_dec": gmv_dec,
                        "gmv_cents": gmv_cents,
                        "actual_fee_cents": actual_fee_cents,
                        "orders_count": ord_count,
                        "citation": cite,
                    }
                )
            if rows:
                return "close_channel_breakdown", rows

    # 3. Per-SKU channel breakdown from `close["sku_pnl"]` (standard `build_daily_close()` output)
    sku_pnl = close.get("sku_pnl")
    if isinstance(sku_pnl, list) and sku_pnl:
        agg_gmv: dict[str, Decimal] = {}
        agg_fees: dict[str, int] = {}
        agg_orders: dict[str, int] = {}
        agg_cites: dict[str, list[str]] = {}

        for sku in sku_pnl:
            if not isinstance(sku, dict):
                continue
            ch_map = sku.get("channels")
            if not isinstance(ch_map, dict) or not ch_map:
                continue
            try:
                sku_orders = max(1, int(float(sku.get("orders_count", 1) or 1)))
            except (TypeError, ValueError):
                sku_orders = 1
            sku_cite = str(sku.get("citation") or "").strip()

            sku_ch_gmvs: list[tuple[str, int]] = []
            explicit_orders: dict[str, int] = {}
            parsed_entries: list[tuple[str, Decimal, int, int]] = []

            for raw_ch, ch_stats in sorted(ch_map.items(), key=lambda kv: str(kv[0])):
                if not isinstance(ch_stats, dict):
                    continue
                ch = _normalize_channel_token(str(raw_ch), active_keys=active_keys) or "unknown"
                gmv_dec = _to_decimal(ch_stats.get("gmv", 0))
                gmv_cents = _decimal_to_cents(gmv_dec)
                fee_cents = _to_cents(ch_stats.get("fees", 0))
                parsed_entries.append((ch, gmv_dec, gmv_cents, fee_cents))
                if gmv_cents > 0:
                    sku_ch_gmvs.append((ch, gmv_cents))
                if "orders" in ch_stats and ch_stats["orders"] is not None:
                    with contextlib.suppress(TypeError, ValueError):
                        explicit_orders[ch] = max(1, int(float(ch_stats["orders"])))

            inferred_orders = _allocate_orders_proportionally(sku_orders, sku_ch_gmvs)

            for ch, gmv_dec, gmv_cents, fee_cents in parsed_entries:
                agg_gmv[ch] = agg_gmv.get(ch, Decimal(0)) + gmv_dec
                agg_fees[ch] = agg_fees.get(ch, 0) + fee_cents
                if gmv_cents > 0:
                    ord_n = explicit_orders.get(ch, inferred_orders.get(ch, 1))
                    agg_orders[ch] = agg_orders.get(ch, 0) + ord_n
                if sku_cite and ch in sku_cite.lower():
                    c_list = agg_cites.setdefault(ch, [])
                    if sku_cite not in c_list:
                        c_list.append(sku_cite)

        if agg_gmv:
            rows = []
            for ch in sorted(agg_gmv.keys()):
                gmv_dec = agg_gmv[ch]
                gmv_cents = _decimal_to_cents(gmv_dec)
                fee_cents = agg_fees.get(ch, 0)
                ord_n = max(1, agg_orders.get(ch, 1))
                cite = (agg_cites.get(ch) or [f"[close:sku_pnl:{ch}]"])[0]
                rows.append(
                    {
                        "channel": ch,
                        "order_id": f"CLOSE-{ch.upper()}",
                        "product": f"{_CHANNEL_DISPLAY_NAMES.get(ch, ch.title())} Close Aggregate ({ord_n} orders)",
                        "date": close_date,
                        "gmv_dec": gmv_dec,
                        "gmv_cents": gmv_cents,
                        "actual_fee_cents": fee_cents,
                        "orders_count": ord_n,
                        "citation": cite,
                    }
                )
            return "close_channel_breakdown", rows

    # 4. Pure KPI fallback (`close["kpis"]`)
    kpis = _as_dict(close.get("kpis"))
    if not kpis:
        return "close_kpis", []

    gmv_dec = _to_decimal(kpis.get("gmv", 0))
    gmv_cents = _decimal_to_cents(gmv_dec)
    actual_fee_cents = _to_cents(kpis.get("fees", 0))
    try:
        ord_n = max(1, int(float(kpis.get("orders", 1) or 1)))
    except (TypeError, ValueError):
        ord_n = 1

    raw_ch = str(close.get("channel") or kpis.get("channel") or "").strip()
    ch = _normalize_channel_token(raw_ch, active_keys=active_keys) if raw_ch else "blended"

    return "close_kpis", [
        {
            "channel": ch or "blended",
            "order_id": f"CLOSE-{close_date or 'KPIS'}",
            "product": "Daily Close Blended KPIs",
            "date": close_date,
            "gmv_dec": gmv_dec,
            "gmv_cents": gmv_cents,
            "actual_fee_cents": actual_fee_cents,
            "orders_count": ord_n,
            "citation": "[close:kpis]",
        }
    ]


# ---------------------------------------------------------------------------
# Main public audit function
# ---------------------------------------------------------------------------


def audit_marketplace_fees(
    data: list[dict[str, Any]] | dict[str, Any],
    *,
    schedules: dict[str, dict[str, Any]] | None = None,
    tolerance_usd: float = 0.05,
    tolerance_bps: int = 25,
    period_days: int = 1,
    shop: str = "our shop",
) -> dict[str, Any]:
    """Audit marketplace/processor fees against published or custom rate schedules.

    Accepts EITHER a list of Seller OS `events` (`source in ("orders", "payout")`)
    OR a sealed `close` dict (falling back gracefully to channel breakdowns or
    `close["kpis"]`).

    Pure sidecar: NEVER mutates `data`, `schedules`, or `DEFAULT_FEE_SCHEDULES`.
    """
    active_schedules = _build_active_schedules(schedules)
    active_keys = set(active_schedules.keys())

    tol_cents = max(0, _to_cents(tolerance_usd))
    tol_bps = max(0, int(tolerance_bps))
    eff_period_days = max(1, int(period_days))

    inferred_shop = ""
    if isinstance(data, dict):
        inferred_shop = _clean_single_line(data.get("shop") or "")
        audit_mode, rows = _extract_rows_from_close(data, active_keys)
    elif isinstance(data, list):
        audit_mode = "events"
        rows = _extract_rows_from_events(data, active_keys)
        for ev in data:
            if isinstance(ev, dict):
                md = _as_dict(ev.get("metadata"))
                cand = _clean_single_line(md.get("shop") or "")
                if cand:
                    inferred_shop = cand
                    break
    else:
        audit_mode = "events"
        rows = []

    shop_clean = _clean_single_line(shop)
    if shop_clean and shop_clean != "our shop":
        resolved_shop = shop_clean
    else:
        resolved_shop = inferred_shop or shop_clean or "our shop"

    skipped_reasons: dict[str, int] = {
        "negative_or_refund": 0,
        "zero_gmv": 0,
        "unknown_channel": 0,
    }
    unknown_channels_set: set[str] = set()

    # Per-channel accumulators (integer cents for exact accounting)
    ch_acc: dict[str, dict[str, Any]] = {}
    overcharges: list[dict[str, Any]] = []
    watch_items: list[dict[str, Any]] = []

    for row in rows:
        gmv_dec: Decimal = row["gmv_dec"]
        gmv_cents: int = row["gmv_cents"]
        actual_fee_cents: int = row["actual_fee_cents"]
        channel: str = str(row["channel"])
        orders_count: int = max(1, int(row.get("orders_count", 1)))

        # Gracefully skip negative/refund lines and zero-GMV rows
        if gmv_dec < 0 or gmv_cents < 0:
            skipped_reasons["negative_or_refund"] += 1
            continue
        if gmv_dec == 0 or gmv_cents == 0:
            skipped_reasons["zero_gmv"] += 1
            continue

        # Handle unscheduled channels gracefully
        sched = active_schedules.get(channel)
        if sched is None:
            # Special blended fallback for channel-less close["kpis"]:
            # track totals cleanly without false-flagging unless exceeding the
            # highest standard published rate (15.00% + $0.00).
            if audit_mode == "close_kpis" and channel == "blended":
                max_ref_rate = Decimal("15.00")
                ceiling_fee_cents = _decimal_to_cents(gmv_dec * max_ref_rate / _HUNDRED)
                actual_bps = _bps_from_cents(actual_fee_cents, gmv_cents)
                ceiling_bps = _bps_from_cents(ceiling_fee_cents, gmv_cents)
                excess_bps = actual_bps - ceiling_bps
                delta_cents = actual_fee_cents - ceiling_fee_cents

                is_over = delta_cents > tol_cents and excess_bps >= tol_bps
                expected_cents = ceiling_fee_cents if is_over else actual_fee_cents

                bucket = ch_acc.setdefault(
                    "blended",
                    {
                        "label": "Blended Close KPIs (no channel breakdown)",
                        "rate_pct": "15.00",
                        "fixed_usd": "0.00",
                        "orders_audited": 0,
                        "gmv_cents": 0,
                        "expected_fees_cents": 0,
                        "actual_fees_cents": 0,
                        "overcharge_cents": 0,
                        "overcharged_orders": 0,
                    },
                )
                bucket["orders_audited"] += orders_count
                bucket["gmv_cents"] += gmv_cents
                bucket["expected_fees_cents"] += expected_cents
                bucket["actual_fees_cents"] += actual_fee_cents

                if is_over:
                    bucket["overcharge_cents"] += delta_cents
                    bucket["overcharged_orders"] += orders_count
                    rc = "unscheduled_fee_overcharge"
                    overcharges.append(
                        {
                            "order_id": str(row["order_id"]),
                            "channel": "blended",
                            "date": str(row["date"]),
                            "product": str(row["product"]),
                            "gmv_usd": _cents_to_usd(gmv_cents),
                            "expected_fee_usd": _cents_to_usd(expected_cents),
                            "actual_fee_usd": _cents_to_usd(actual_fee_cents),
                            "overcharge_usd": _cents_to_usd(delta_cents),
                            "expected_fee_cents": expected_cents,
                            "actual_fee_cents": actual_fee_cents,
                            "overcharge_cents": delta_cents,
                            "scheduled_bps": ceiling_bps,
                            "actual_bps": actual_bps,
                            "excess_bps": excess_bps,
                            "root_cause": rc,
                            "root_cause_label": _ROOT_CAUSE_LABELS[rc],
                            "citation": str(row["citation"]),
                        }
                    )
                continue

            skipped_reasons["unknown_channel"] += 1
            unknown_channels_set.add(channel or "unknown")
            continue

        # Exact Decimal expected fee calculation (`ROUND_HALF_UP`)
        rate_pct_dec: Decimal = sched["rate_pct_dec"]
        fixed_usd_dec: Decimal = sched["fixed_usd_dec"]
        expected_fee_dec = (
            (gmv_dec * rate_pct_dec / _HUNDRED) + (fixed_usd_dec * Decimal(orders_count))
        )
        expected_fee_cents = _decimal_to_cents(expected_fee_dec)
        delta_cents = actual_fee_cents - expected_fee_cents

        actual_bps = _bps_from_cents(actual_fee_cents, gmv_cents)
        scheduled_bps = _bps_from_cents(expected_fee_cents, gmv_cents)
        excess_bps = actual_bps - scheduled_bps

        bucket = ch_acc.setdefault(
            channel,
            {
                "label": str(sched["label"]),
                "rate_pct": str(sched["rate_pct"]),
                "fixed_usd": str(sched["fixed_usd"]),
                "orders_audited": 0,
                "gmv_cents": 0,
                "expected_fees_cents": 0,
                "actual_fees_cents": 0,
                "overcharge_cents": 0,
                "overcharged_orders": 0,
            },
        )
        bucket["orders_audited"] += orders_count
        bucket["gmv_cents"] += gmv_cents
        bucket["expected_fees_cents"] += expected_fee_cents
        bucket["actual_fees_cents"] += actual_fee_cents

        if delta_cents > tol_cents and excess_bps >= tol_bps:
            bucket["overcharge_cents"] += delta_cents
            bucket["overcharged_orders"] += orders_count
            root_cause = _classify_root_cause(channel, excess_bps)
            overcharges.append(
                {
                    "order_id": str(row["order_id"]),
                    "channel": channel,
                    "date": str(row["date"]),
                    "product": str(row["product"]),
                    "gmv_usd": _cents_to_usd(gmv_cents),
                    "expected_fee_usd": _cents_to_usd(expected_fee_cents),
                    "actual_fee_usd": _cents_to_usd(actual_fee_cents),
                    "overcharge_usd": _cents_to_usd(delta_cents),
                    "expected_fee_cents": expected_fee_cents,
                    "actual_fee_cents": actual_fee_cents,
                    "overcharge_cents": delta_cents,
                    "scheduled_bps": scheduled_bps,
                    "actual_bps": actual_bps,
                    "excess_bps": excess_bps,
                    "root_cause": root_cause,
                    "root_cause_label": _ROOT_CAUSE_LABELS[root_cause],
                    "citation": str(row["citation"]),
                }
            )
        elif delta_cents > 0 and (delta_cents > tol_cents or excess_bps >= tol_bps):
            watch_items.append(
                {
                    "order_id": str(row["order_id"]),
                    "channel": channel,
                    "date": str(row["date"]),
                    "product": str(row["product"]),
                    "gmv_usd": _cents_to_usd(gmv_cents),
                    "expected_fee_usd": _cents_to_usd(expected_fee_cents),
                    "actual_fee_usd": _cents_to_usd(actual_fee_cents),
                    "delta_usd": _cents_to_usd(delta_cents),
                    "delta_cents": delta_cents,
                    "scheduled_bps": scheduled_bps,
                    "actual_bps": actual_bps,
                    "excess_bps": excess_bps,
                    "citation": str(row["citation"]),
                }
            )

    # Deterministic ordering: highest overcharge first, then channel, order_id, citation
    overcharges.sort(
        key=lambda item: (
            -int(item["overcharge_cents"]),
            str(item["channel"]),
            str(item["order_id"]),
            str(item["citation"]),
        )
    )
    watch_items.sort(
        key=lambda item: (
            -int(item["delta_cents"]),
            str(item["channel"]),
            str(item["order_id"]),
            str(item["citation"]),
        )
    )

    # Build final by_channel summary
    by_channel: dict[str, dict[str, Any]] = {}
    schedules_used: dict[str, dict[str, str]] = {}
    total_orders_audited = 0
    total_gmv_cents = 0
    total_expected_cents = 0
    total_actual_cents = 0
    total_overcharge_cents = 0
    total_overcharged_orders = 0

    for ch in sorted(ch_acc.keys()):
        acc = ch_acc[ch]
        gmv_c = int(acc["gmv_cents"])
        exp_c = int(acc["expected_fees_cents"])
        act_c = int(acc["actual_fees_cents"])
        ov_c = int(acc["overcharge_cents"])
        ord_n = int(acc["orders_audited"])
        ov_n = int(acc["overcharged_orders"])

        total_orders_audited += ord_n
        total_gmv_cents += gmv_c
        total_expected_cents += exp_c
        total_actual_cents += act_c
        total_overcharge_cents += ov_c
        total_overcharged_orders += ov_n

        by_channel[ch] = {
            "channel": ch,
            "label": str(acc["label"]),
            "orders_audited": ord_n,
            "gmv_usd": _cents_to_usd(gmv_c),
            "expected_fees_usd": _cents_to_usd(exp_c),
            "actual_fees_usd": _cents_to_usd(act_c),
            "overcharge_usd": _cents_to_usd(ov_c),
            "overcharge_cents": ov_c,
            "overcharged_orders": ov_n,
            "effective_fee_pct": _pct_from_cents(act_c, gmv_c),
            "scheduled_fee_pct": _pct_from_cents(exp_c, gmv_c),
            "schedule_rate_pct": str(acc["rate_pct"]),
            "schedule_fixed_usd": str(acc["fixed_usd"]),
        }
        if ch in active_schedules:
            sc = active_schedules[ch]
            schedules_used[ch] = {
                "rate_pct": str(sc["rate_pct"]),
                "fixed_usd": str(sc["fixed_usd"]),
                "label": str(sc["label"]),
                "notes": str(sc["notes"]),
            }

    # Exact Decimal 30-day & annualized recovery projections
    total_overcharge_dec = Decimal(total_overcharge_cents) / _HUNDRED
    est_30d_cents = _decimal_to_cents(total_overcharge_dec * _DAYS_30 / Decimal(eff_period_days))
    est_annual_cents = _decimal_to_cents(total_overcharge_dec * _DAYS_365 / Decimal(eff_period_days))

    # Root-cause breakdown
    rc_acc: dict[str, dict[str, Any]] = {}
    for item in overcharges:
        rc = str(item["root_cause"])
        entry = rc_acc.setdefault(
            rc,
            {
                "root_cause": rc,
                "label": _ROOT_CAUSE_LABELS.get(rc, rc),
                "count": 0,
                "overcharge_cents": 0,
                "channels": set(),
            },
        )
        entry["count"] += 1
        entry["overcharge_cents"] += int(item["overcharge_cents"])
        entry["channels"].add(str(item["channel"]))

    root_cause_summary: dict[str, dict[str, Any]] = {
        rc: {
            "label": str(entry["label"]),
            "count": int(entry["count"]),
            "overcharge_usd": _cents_to_usd(int(entry["overcharge_cents"])),
            "channels": sorted(entry["channels"]),
        }
        for rc, entry in sorted(
            rc_acc.items(),
            key=lambda kv: (-int(kv[1]["overcharge_cents"]), kv[0]),
        )
    }

    # Generate copy-paste Platform Fee Dispute Tickets per overcharged channel
    overcharges_by_channel: dict[str, list[dict[str, Any]]] = {}
    for item in overcharges:
        overcharges_by_channel.setdefault(str(item["channel"]), []).append(item)

    dispute_tickets: dict[str, str] = {}
    for ch in sorted(overcharges_by_channel.keys()):
        ch_items = overcharges_by_channel[ch]
        ch_sched = active_schedules.get(
            ch,
            {
                "rate_pct": "15.00",
                "fixed_usd": "0.00",
                "label": "Published Standard Benchmark",
            },
        )
        dispute_tickets[ch] = _build_dispute_ticket(ch, ch_sched, ch_items, resolved_shop)

    # Deduplicated verbatim citations in deterministic order
    citations: list[str] = []
    seen_cites: set[str] = set()
    for item in overcharges:
        cite = str(item["citation"])
        if cite and cite not in seen_cites:
            seen_cites.add(cite)
            citations.append(cite)

    # Overall audit status
    if overcharges:
        status = "OVERCHARGED"
    elif watch_items:
        status = "WATCH"
    else:
        status = "CLEAN"

    skipped_orders = sum(skipped_reasons.values())
    unknown_channels = sorted(unknown_channels_set)

    if status == "OVERCHARGED":
        ch_word = "channel" if len(dispute_tickets) == 1 else "channels"
        ov_fmt = f"${Decimal(total_overcharge_cents) / _HUNDRED:,.2f}"
        d30_fmt = f"${Decimal(est_30d_cents) / _HUNDRED:,.2f}"
        yr_fmt = f"${Decimal(est_annual_cents) / _HUNDRED:,.2f}"
        summary = (
            f"OVERCHARGED ({total_overcharged_orders}/{total_orders_audited} orders across "
            f"{len(dispute_tickets)} {ch_word}) · "
            f"{ov_fmt} overcharged · "
            f"Est. {d30_fmt}/30d ({yr_fmt}/yr) recoverable · "
            f"{len(dispute_tickets)} dispute ticket(s) ready"
        )
    elif status == "WATCH":
        summary = (
            f"WATCH ({len(watch_items)} minor fee variance(s) across {total_orders_audited} orders) · "
            f"$0.00 confirmed overcharges above both ${_cents_to_str(tol_cents)} & {tol_bps} bps thresholds"
        )
    else:
        summary = (
            f"CLEAN ({total_orders_audited} orders audited across {len(by_channel)} channel(s)) · "
            f"$0.00 overcharges · all audited fees within schedule"
        )

    return {
        "schema_version": FEE_AUDIT_SCHEMA_VERSION,
        "shop": resolved_shop,
        "audit_mode": audit_mode,
        "status": status,
        "period_days": eff_period_days,
        "tolerance_usd": _cents_to_usd(tol_cents),
        "tolerance_bps": tol_bps,
        "orders_audited": total_orders_audited,
        "overcharged_orders": total_overcharged_orders,
        "skipped_orders": skipped_orders,
        "skipped_reasons": skipped_reasons,
        "unknown_channels": unknown_channels,
        "total_gmv_usd": _cents_to_usd(total_gmv_cents),
        "total_expected_fees_usd": _cents_to_usd(total_expected_cents),
        "total_actual_fees_usd": _cents_to_usd(total_actual_cents),
        "total_overcharge_usd": _cents_to_usd(total_overcharge_cents),
        "total_overcharge_cents": total_overcharge_cents,
        "estimated_30d_recoverable_usd": _cents_to_usd(est_30d_cents),
        "estimated_annual_recoverable_usd": _cents_to_usd(est_annual_cents),
        "by_channel": by_channel,
        "overcharges": overcharges,
        "watch_items": watch_items,
        "root_cause_summary": root_cause_summary,
        "dispute_tickets": dispute_tickets,
        "citations": citations,
        "schedules_used": schedules_used,
        "summary": summary,
        "deterministic": True,
        "free": True,
        "offline": True,
    }


# ---------------------------------------------------------------------------
# Deterministic multi-channel demo event generator
# ---------------------------------------------------------------------------


def make_demo_fee_audit_events(
    seed: int = 42,
    *,
    shop: str = "our shop",
) -> list[dict[str, Any]]:
    """Build a deterministic multi-channel order/payout stream with realistic fee overcharges.

    Includes:
      - 3 clean Shopify orders (exact 2.90% + $0.30 schedule)
      - 2 clean Etsy orders (exact 9.50% + $0.45 schedule)
      - 2 Etsy orders hit with hidden +15% Offsite Ads surcharge (`etsy_offsite_ads_surcharge`)
      - 1 clean Stripe payout (exact 2.90% + $0.30 schedule)
      - 2 Stripe payouts hit with hidden +1.5% / +2.5% cross-border/FX surcharges
        (`cross_border_or_fx_surcharge`)

    Every event carries verbatim `[file:line]` citations and exact Decimal penny math.
    """
    rng = random.Random(seed)
    shop_name = _clean_single_line(shop) or "our shop"
    base_schedules = _build_active_schedules(None)

    specs: list[dict[str, Any]] = [
        # Shopify clean orders (exact 2.90% + $0.30)
        {
            "source": "orders",
            "channel": "shopify",
            "source_file": "shopify_orders.csv",
            "line": 2,
            "order_id": "SHP-1041",
            "date": "2026-10-10",
            "product": "Handmade Ceramic Pour-Over",
            "qty": 1,
            "base_gmv": 48,
            "extra_rate_pct": Decimal("0.00"),
            "shipping": Decimal("5.00"),
        },
        {
            "source": "orders",
            "channel": "shopify",
            "source_file": "shopify_orders.csv",
            "line": 3,
            "order_id": "SHP-1042",
            "date": "2026-10-10",
            "product": "Organic Beeswax Candle Set",
            "qty": 2,
            "base_gmv": 64,
            "extra_rate_pct": Decimal("0.00"),
            "shipping": Decimal("6.00"),
        },
        {
            "source": "orders",
            "channel": "shopify",
            "source_file": "shopify_orders.csv",
            "line": 4,
            "order_id": "SHP-1043",
            "date": "2026-10-10",
            "product": "Canvas Market Tote",
            "qty": 1,
            "base_gmv": 36,
            "extra_rate_pct": Decimal("0.00"),
            "shipping": Decimal("4.00"),
        },
        # Etsy orders: 2 clean + 2 with hidden 15% Offsite Ads surcharge
        {
            "source": "orders",
            "channel": "etsy",
            "source_file": "etsy_settlement.csv",
            "line": 2,
            "order_id": "ETSY-2081",
            "date": "2026-10-10",
            "product": "Botanical Linen Apron",
            "qty": 1,
            "base_gmv": 52,
            "extra_rate_pct": Decimal("0.00"),
            "shipping": Decimal("4.50"),
        },
        {
            "source": "orders",
            "channel": "etsy",
            "source_file": "etsy_settlement.csv",
            "line": 3,
            "order_id": "ETSY-2082",
            "date": "2026-10-10",
            "product": "Stoneware Matcha Bowl",
            "qty": 1,
            "base_gmv": 42,
            "extra_rate_pct": Decimal("0.00"),
            "shipping": Decimal("4.50"),
        },
        {
            "source": "orders",
            "channel": "etsy",
            "source_file": "etsy_settlement.csv",
            "line": 4,
            "order_id": "ETSY-2083",
            "date": "2026-10-10",
            "product": "Handwoven Linen Throw",
            "qty": 1,
            "base_gmv": 84,
            "extra_rate_pct": Decimal("15.00"),
            "shipping": Decimal("6.00"),
        },
        {
            "source": "orders",
            "channel": "etsy",
            "source_file": "etsy_settlement.csv",
            "line": 5,
            "order_id": "ETSY-2084",
            "date": "2026-10-10",
            "product": "Custom Brass Wall Hook Set",
            "qty": 2,
            "base_gmv": 68,
            "extra_rate_pct": Decimal("15.00"),
            "shipping": Decimal("5.00"),
        },
        # Stripe payouts: 1 clean + 2 with hidden cross-border / FX surcharges (+1.5%, +2.5%)
        {
            "source": "payout",
            "channel": "stripe",
            "source_file": "stripe_payouts.csv",
            "line": 2,
            "order_id": "ch_3Q9001",
            "date": "2026-10-10",
            "product": "Wholesale Gift Box Bundle",
            "qty": 1,
            "base_gmv": 120,
            "extra_rate_pct": Decimal("0.00"),
            "shipping": Decimal("0.00"),
        },
        {
            "source": "payout",
            "channel": "stripe",
            "source_file": "stripe_payouts.csv",
            "line": 3,
            "order_id": "ch_3Q9002",
            "date": "2026-10-10",
            "product": "International Gift Set (UK)",
            "qty": 1,
            "base_gmv": 140,
            "extra_rate_pct": Decimal("1.50"),
            "shipping": Decimal("0.00"),
        },
        {
            "source": "payout",
            "channel": "stripe",
            "source_file": "stripe_payouts.csv",
            "line": 4,
            "order_id": "ch_3Q9003",
            "date": "2026-10-10",
            "product": "EU Boutique Sampler Pack",
            "qty": 2,
            "base_gmv": 180,
            "extra_rate_pct": Decimal("2.50"),
            "shipping": Decimal("0.00"),
        },
    ]

    events: list[dict[str, Any]] = []
    for spec in specs:
        jitter = Decimal(0) if seed == 42 else Decimal(rng.randint(0, 6) * 2)
        gmv_dec = Decimal(int(spec["base_gmv"])) + jitter
        gmv_cents = _decimal_to_cents(gmv_dec)

        ch = str(spec["channel"])
        sched = base_schedules[ch]
        expected_dec = (gmv_dec * sched["rate_pct_dec"] / _HUNDRED) + sched["fixed_usd_dec"]
        expected_cents = _decimal_to_cents(expected_dec)

        extra_pct: Decimal = spec["extra_rate_pct"]
        extra_cents = _decimal_to_cents(gmv_dec * extra_pct / _HUNDRED) if extra_pct > 0 else 0
        actual_fee_cents = expected_cents + extra_cents

        ship_cents = _decimal_to_cents(spec["shipping"])
        net_cents = gmv_cents - actual_fee_cents - ship_cents

        src_file = str(spec["source_file"])
        line_no = int(spec["line"])
        order_id = str(spec["order_id"])
        product = str(spec["product"])
        qty = int(spec["qty"])
        date_str = str(spec["date"])

        citation = (
            f"[{src_file}:{line_no}] {product} qty{qty} "
            f"gmv${_cents_to_str(gmv_cents)} fees${_cents_to_str(actual_fee_cents)} "
            f"net${_cents_to_str(net_cents)}"
        )

        events.append(
            {
                "timestamp": f"{date_str}T12:00:00Z",
                "source": str(spec["source"]),
                "entity_id": f"{spec['source']}:{ch}:{order_id}",
                "value": _cents_to_usd(gmv_cents),
                "metadata": {
                    "channel": ch,
                    "order_id": order_id,
                    "product": product,
                    "qty": qty,
                    "date": date_str,
                    "gmv": _cents_to_usd(gmv_cents),
                    "fees": _cents_to_usd(actual_fee_cents),
                    "shipping": _cents_to_usd(ship_cents),
                    "net": _cents_to_usd(net_cents),
                    "source_file": src_file,
                    "line": line_no,
                    "shop": shop_name,
                    "citation": citation,
                },
            }
        )

    return events


# ---------------------------------------------------------------------------
# Terminal & Markdown renderers
# ---------------------------------------------------------------------------


def render_fee_audit_terminal(report: dict[str, Any]) -> str:
    """Render a crisp ASCII/UTF-8 terminal report for a Marketplace Fee Audit."""
    shop = str(report.get("shop") or "our shop")
    status = str(report.get("status") or "CLEAN")
    summary = str(report.get("summary") or "")
    audit_mode = str(report.get("audit_mode") or "events")
    period_days = int(report.get("period_days", 1) or 1)
    orders_audited = int(report.get("orders_audited", 0) or 0)
    overcharged_orders = int(report.get("overcharged_orders", 0) or 0)
    skipped_orders = int(report.get("skipped_orders", 0) or 0)
    total_gmv = float(report.get("total_gmv_usd", 0.0) or 0.0)
    total_expected = float(report.get("total_expected_fees_usd", 0.0) or 0.0)
    total_actual = float(report.get("total_actual_fees_usd", 0.0) or 0.0)
    total_overcharge = float(report.get("total_overcharge_usd", 0.0) or 0.0)
    est_30d = float(report.get("estimated_30d_recoverable_usd", 0.0) or 0.0)
    est_annual = float(report.get("estimated_annual_recoverable_usd", 0.0) or 0.0)

    by_channel = _as_dict(report.get("by_channel"))
    overcharges = [o for o in (report.get("overcharges") or []) if isinstance(o, dict)]
    dispute_tickets = _as_dict(report.get("dispute_tickets"))

    bar = "=" * 84
    sep = "-" * 84
    lines: list[str] = [
        bar,
        f"OMNI-ONE MARKETPLACE FEE AUDITOR | {shop} | {status}",
        summary,
        bar,
        (
            f"  Mode: {audit_mode} | Period: {period_days}d | "
            f"Audited: {orders_audited} | Overcharged: {overcharged_orders} | Skipped: {skipped_orders}"
        ),
        (
            f"  GMV: ${total_gmv:,.2f} | Expected Fees: ${total_expected:,.2f} | "
            f"Actual Fees: ${total_actual:,.2f}"
        ),
        (
            f"  Overcharge: ${total_overcharge:,.2f} | "
            f"Est. 30d Recovery: ${est_30d:,.2f} | Est. Annual: ${est_annual:,.2f}"
        ),
        "",
        "CHANNEL BREAKDOWN",
        sep,
        (
            f"  {'Channel':<12} {'Orders':>6} {'GMV':>10} {'Expected':>10} "
            f"{'Actual':>10} {'Overchg':>10} {'Eff%':>7} {'Sched%':>7}"
        ),
        sep,
    ]

    if by_channel:
        for ch in sorted(by_channel.keys()):
            row = _as_dict(by_channel[ch])
            lines.append(
                f"  {ch:<12} "
                f"{int(row.get('orders_audited', 0) or 0):>6} "
                f"${float(row.get('gmv_usd', 0.0) or 0.0):>9,.2f} "
                f"${float(row.get('expected_fees_usd', 0.0) or 0.0):>9,.2f} "
                f"${float(row.get('actual_fees_usd', 0.0) or 0.0):>9,.2f} "
                f"${float(row.get('overcharge_usd', 0.0) or 0.0):>9,.2f} "
                f"{float(row.get('effective_fee_pct', 0.0) or 0.0):>6.2f}% "
                f"{float(row.get('scheduled_fee_pct', 0.0) or 0.0):>6.2f}%"
            )
    else:
        lines.append("  No auditable channel activity found.")

    lines.extend(["", f"FLAGGED OVERCHARGES ({len(overcharges)})", sep])
    if overcharges:
        for item in overcharges:
            ch = str(item.get("channel") or "")
            oid = str(item.get("order_id") or "")
            prod = _clean_single_line(item.get("product") or "")
            exp_usd = float(item.get("expected_fee_usd", 0.0) or 0.0)
            act_usd = float(item.get("actual_fee_usd", 0.0) or 0.0)
            ov_usd = float(item.get("overcharge_usd", 0.0) or 0.0)
            ex_bps = int(item.get("excess_bps", 0) or 0)
            rc = str(item.get("root_cause") or "")
            cite = str(item.get("citation") or "")
            lines.append(
                f"  [{ch.upper():<7}] {oid:<12} +${ov_usd:,.2f} (+{ex_bps} bps) "
                f"| actual ${act_usd:,.2f} vs sched ${exp_usd:,.2f} | {rc}"
            )
            lines.append(f"            Product: {prod} | Cite: {cite}")
    else:
        lines.append("  No fee overcharges detected above configured tolerance.")

    if dispute_tickets:
        lines.extend(["", f"PLATFORM DISPUTE TICKETS ({len(dispute_tickets)})", sep])
        for ch in sorted(dispute_tickets.keys()):
            lines.append(f"--- [{ch.upper()} DISPUTE TICKET] ---")
            lines.append(str(dispute_tickets[ch]))
            lines.append("")

    lines.append(bar)
    return "\n".join(lines) + "\n"


def render_fee_audit_markdown(report: dict[str, Any]) -> str:
    """Render a PR/Slack/digest-ready Markdown Marketplace Fee Audit report."""
    shop = _md_escape(report.get("shop") or "our shop")
    status = _md_escape(report.get("status") or "CLEAN")
    schema = _md_escape(report.get("schema_version") or FEE_AUDIT_SCHEMA_VERSION)
    audit_mode = _md_escape(report.get("audit_mode") or "events")
    summary = _clean_single_line(report.get("summary") or "")
    period_days = int(report.get("period_days", 1) or 1)
    orders_audited = int(report.get("orders_audited", 0) or 0)
    overcharged_orders = int(report.get("overcharged_orders", 0) or 0)
    skipped_orders = int(report.get("skipped_orders", 0) or 0)
    total_overcharge = float(report.get("total_overcharge_usd", 0.0) or 0.0)
    est_30d = float(report.get("estimated_30d_recoverable_usd", 0.0) or 0.0)
    est_annual = float(report.get("estimated_annual_recoverable_usd", 0.0) or 0.0)

    by_channel = _as_dict(report.get("by_channel"))
    overcharges = [o for o in (report.get("overcharges") or []) if isinstance(o, dict)]
    dispute_tickets = _as_dict(report.get("dispute_tickets"))

    lines: list[str] = [
        f"## Omni-One Marketplace Fee Audit: {shop} — `{status}`",
        "",
        f"> **{summary}**",
        "",
        (
            f"- **Schema**: `{schema}` | **Mode**: `{audit_mode}` | **Period**: `{period_days}d` | "
            f"**Orders Audited**: `{orders_audited}` | **Overcharged**: `{overcharged_orders}` | "
            f"**Skipped**: `{skipped_orders}`"
        ),
        (
            f"- **Total Overcharge**: `${total_overcharge:,.2f}` | "
            f"**Est. 30d Recoverable**: `${est_30d:,.2f}` | "
            f"**Est. Annual Recoverable**: `${est_annual:,.2f}`"
        ),
        "",
        "### Channel Breakdown",
        "",
    ]

    if by_channel:
        lines.extend(
            [
                "| Channel | Orders | GMV | Expected Fees | Actual Fees | Overcharge | Effective % | Scheduled % |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for ch in sorted(by_channel.keys()):
            row = _as_dict(by_channel[ch])
            lines.append(
                f"| `{_md_escape(ch)}` "
                f"| {int(row.get('orders_audited', 0) or 0)} "
                f"| ${float(row.get('gmv_usd', 0.0) or 0.0):,.2f} "
                f"| ${float(row.get('expected_fees_usd', 0.0) or 0.0):,.2f} "
                f"| ${float(row.get('actual_fees_usd', 0.0) or 0.0):,.2f} "
                f"| ${float(row.get('overcharge_usd', 0.0) or 0.0):,.2f} "
                f"| {float(row.get('effective_fee_pct', 0.0) or 0.0):.2f}% "
                f"| {float(row.get('scheduled_fee_pct', 0.0) or 0.0):.2f}% |"
            )
    else:
        lines.append("_No auditable channel activity found._")

    lines.extend(["", "### Flagged Overcharges", ""])
    if overcharges:
        lines.extend(
            [
                "| Channel | Order ID | Product | Actual Fee | Scheduled Fee | Overcharge | Excess bps | Root Cause | Citation |",
                "| --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- |",
            ]
        )
        for item in overcharges:
            lines.append(
                f"| `{_md_escape(item.get('channel'))}` "
                f"| `{_md_escape(item.get('order_id'))}` "
                f"| {_md_escape(item.get('product'))} "
                f"| ${float(item.get('actual_fee_usd', 0.0) or 0.0):,.2f} "
                f"| ${float(item.get('expected_fee_usd', 0.0) or 0.0):,.2f} "
                f"| +${float(item.get('overcharge_usd', 0.0) or 0.0):,.2f} "
                f"| +{int(item.get('excess_bps', 0) or 0)} "
                f"| `{_md_escape(item.get('root_cause'))}` "
                f"| `{_md_escape(item.get('citation'))}` |"
            )
    else:
        lines.append("_No fee overcharges detected above configured tolerance._")

    if dispute_tickets:
        lines.extend(["", "### Platform Dispute Tickets (Copy-Paste Ready)", ""])
        for ch in sorted(dispute_tickets.keys()):
            display = _CHANNEL_DISPLAY_NAMES.get(ch, ch.title())
            lines.append(f"#### {display} (`{ch}`)")
            lines.append("")
            lines.append("```text")
            lines.append(str(dispute_tickets[ch]))
            lines.append("```")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "FEE_AUDIT_SCHEMA_VERSION",
    "DEFAULT_FEE_SCHEDULES",
    "audit_marketplace_fees",
    "make_demo_fee_audit_events",
    "render_fee_audit_terminal",
    "render_fee_audit_markdown",
]
