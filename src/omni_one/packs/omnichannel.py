"""
Omnichannel Ingestion & Payout Reconciliation Bridge.
=====================================================
Wires Omni-One's 10 hardened channel connectors (Shopify, Etsy, Amazon,
TikTok, eBay, WooCommerce, Stripe, PayPal, Square, Faire) + multi-channel
i18n DM normalizers (WhatsApp, Email, TikTok, Instagram, Etsy, Amazon) +
automatic Order-vs-Payout reconciliation directly into Seller OS & Daily Close.

Key guarantees:
  - Zero double-counting: when a folder holds BOTH marketplace orders
    (Shopify/Etsy/Amazon/TikTok/eBay/Woo/Faire) AND processor payout exports
    (Stripe/PayPal/Square or *payout* CSVs), processor rows are classified as
    `source="payout"` and reconciled against orders instead of inflating GMV.
  - Processor-only merchants (e.g. Square-only or Stripe-only shop) have their
    processor rows promoted to `source="orders"` automatically.
  - Every reconciled/unmatched dollar preserves verbatim [file:line] citations.
  - Pure deterministic, offline, $0. Never raises on malformed files.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

# Channels whose exports represent payment-processor settlements/payouts
PROCESSOR_CHANNELS = {"stripe", "paypal", "square"}

# Extended marketplace channels routed through hardened connectors/
EXTENDED_ORDER_CHANNELS = {"tiktok", "ebay", "woocommerce", "faire"}


def detect_connector_channel(path: Path) -> str:
    """Detect channel via `omni_one.connectors.detect`. Returns 'unknown' on miss.

    Guards against single-substring header collisions (e.g. a generic `orders.csv`
    with a `gross_usd` column matching PayPal's `gross` hint without PayPal filename
    or secondary PayPal headers).
    """
    try:
        from omni_one.connectors import detect
        from omni_one.connectors._common import read_csv_rows

        ch = str(detect(path) or "unknown")
        if ch in PROCESSOR_CHANNELS:
            nl = path.name.lower()
            if any(k in nl for k in ("stripe", "paypal", "square", "payout", "settlement")):
                return ch
            # Require at least one processor-distinctive header (not just generic "gross")
            try:
                fns, _ = read_csv_rows(path)
                hl = " | ".join(str(x) for x in fns).lower()
            except Exception:
                hl = ""
            distinctive = {
                "paypal": ("from email", "time zone", "timezone", "transaction id"),
                "stripe": ("balance transaction", "charge id", "created (utc)", "statement descriptor"),
                "square": ("gross sales", "net sales", "tender", "total collected"),
            }
            if not any(tok in hl for tok in distinctive.get(ch, ())):
                return "unknown"
        return ch
    except Exception:
        return "unknown"


def parse_with_connector(path: Path, channel: str | None = None, as_payout: bool = False) -> list[dict[str, Any]]:
    """Parse a channel CSV via `omni_one.connectors` into canonical Seller OS events."""
    import re

    try:
        from omni_one.connectors import parse_file
        raw_events = parse_file(path)
    except Exception:
        return []
    if not raw_events:
        return []

    out: list[dict[str, Any]] = []
    for idx, ev in enumerate(raw_events, 2):
        if not isinstance(ev, dict):
            continue
        md = dict(ev.get("metadata") or {})
        ch = str(md.get("channel") or channel or "other").lower()
        md["channel"] = ch
        md.setdefault("source_file", path.name)
        md.setdefault("line", idx)
        # Ensure gmv/fees/shipping/net/qty numeric fields exist
        gmv = float(md.get("gmv", ev.get("value", 0)) or 0)
        fees = float(md.get("fees", 0) or 0)
        ship = float(md.get("shipping", 0) or 0)
        net = float(md.get("net", round(gmv - fees - ship, 2)) or 0)
        qty = max(1, int(float(md.get("qty", 1) or 1)))
        prod = str(md.get("product") or f"order:{md.get('order_id') or idx}")
        if as_payout:
            # Extract referenced marketplace order_id from payout description when present (e.g. "Order ORD-1")
            m_ord = re.search(r"\b(ORD[-_]?[A-Za-z0-9]+|#[0-9]{2,})\b", prod, re.I)
            if m_ord:
                md["order_id"] = m_ord.group(1).lstrip("#")
        md.update({
            "gmv": round(gmv, 2),
            "fees": round(fees, 2),
            "shipping": round(ship, 2),
            "net": round(net, 2),
            "qty": qty,
            "product": prod,
        })
        if not md.get("citation"):
            md["citation"] = f"[{path.name}:{md['line']}] {prod} qty{qty} gmv${gmv:.2f} fees${fees:.2f} net${net:.2f}"
        out.append({
            "timestamp": ev.get("timestamp"),
            "source": "payout" if as_payout else "orders",
            "entity_id": str(ev.get("entity_id") or f"{'payout' if as_payout else 'order'}:{ch}:{idx}"),
            "value": round(gmv, 2),
            "metadata": md,
        })
    return out


def parse_multichannel_dm(path: Path) -> list[dict[str, Any]]:
    """Parse WhatsApp/Email/TikTok/Etsy/Amazon DM files via `omni_one.i18n.channels`."""
    try:
        from omni_one.i18n.channels import normalize_dm
    except Exception:
        return []
    try:
        txt = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return []
    if not txt.strip():
        return []

    name_low = path.name.lower()
    if "whatsapp" in name_low or "chat" in name_low:
        channel = "whatsapp"
    elif "email" in name_low or path.suffix.lower() == ".eml" or "From:" in txt[:300]:
        channel = "email"
    elif "tiktok" in name_low:
        channel = "tiktok"
    elif "etsy" in name_low:
        channel = "etsy"
    elif "amazon" in name_low:
        channel = "amazon"
    else:
        channel = "instagram"

    events: list[dict[str, Any]] = []
    if channel == "email":
        # Support single email or mbox split by blank From lines
        blocks = [b.strip() for b in txt.split("\nFrom ") if b.strip()]
        for i, block in enumerate(blocks[:50], 1):
            norm = normalize_dm(block, "email")
            sender = norm.get("sender") or "customer"
            body = norm.get("text") or block[:200]
            events.append({
                "timestamp": norm.get("ts") or "",
                "source": "dm",
                "entity_id": f"dm:{path.stem}:{i}",
                "value": f"{sender}: {body[:260]}",
                "metadata": {
                    "source_file": path.name,
                    "line": i,
                    "sender": sender,
                    "channel": "email",
                    "signal": "dm",
                    "citation": f"[{path.name}:{i}] {sender}: {body[:50]}",
                },
            })
        return events

    for idx, line in enumerate([ln.strip() for ln in txt.splitlines() if ln.strip()][:150], 1):
        norm = normalize_dm(line, channel)
        sender = norm.get("sender") or "customer"
        body = norm.get("text") or line
        events.append({
            "timestamp": norm.get("ts") or "",
            "source": "dm",
            "entity_id": f"dm:{path.stem}:{idx}",
            "value": f"{sender}: {body[:260]}",
            "metadata": {
                "source_file": path.name,
                "line": idx,
                "sender": sender,
                "channel": channel,
                "signal": "dm",
                "citation": f"[{path.name}:{idx}] {sender}: {body[:50]}",
            },
        })
    return events


def reconcile_order_payouts(events: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Reconcile `source=='orders'` against `source=='payout'` events.

    Returns None when no payout events exist in the folder (keeps non-payout
    closes clean and unchanged). When payout events ARE present, returns a
    structured reconciliation audit with unmatched exposure $, fee delta, and
    verbatim [file:line] citations.
    """
    orders = [e for e in events if e.get("source") == "orders"]
    payouts = [e for e in events if e.get("source") == "payout"]
    if not payouts:
        return None

    try:
        from omni_one.connectors.payouts import reconcile
        rec = reconcile(orders, payouts)
    except Exception:
        return None

    # Compute exact dollar exposure for unmatched orders + collect citations
    unmatched_set = set(rec.get("unmatched") or [])
    unmatched_details: list[dict[str, Any]] = []
    unmatched_exposure = 0.0
    citations: list[str] = []

    for o in orders:
        md = o.get("metadata") or {}
        oid = str(md.get("order_id") or "").strip()
        if not oid:
            eid = str(o.get("entity_id") or "")
            parts = eid.split(":")
            oid = parts[-1] if parts else eid
        gmv = float(md.get("gmv", 0) or 0)
        if oid in unmatched_set or str(gmv) in unmatched_set:
            unmatched_exposure += abs(gmv)
            cite = str(md.get("citation") or f"[{md.get('source_file', 'orders')}:{md.get('line', 1)}]")
            citations.append(cite)
            unmatched_details.append({
                "order_id": oid,
                "product": str(md.get("product", "")),
                "amount_usd": round(gmv, 2),
                "citation": cite,
            })

    order_total = float(rec.get("order_total", 0) or 0)
    payout_total = float(rec.get("payout_total", 0) or 0)
    fee_delta = float(rec.get("fee_delta", 0) or 0)
    reconciled_pct = round(
        (rec.get("matched_count", 0) / max(len(orders), 1)) * 100.0, 1
    ) if orders else 100.0

    status = "CLEAN"
    if rec.get("unmatched_count", 0) > 0:
        status = "UNMATCHED_ORDERS"
    elif abs(fee_delta) >= 1.0:
        status = "FEE_DISCREPANCY"

    return {
        "status": status,
        "orders_checked": len(orders),
        "payouts_checked": len(payouts),
        "matched_count": int(rec.get("matched_count", 0)),
        "unmatched_count": int(rec.get("unmatched_count", 0)),
        "reconciled_pct": reconciled_pct,
        "order_total_usd": round(order_total, 2),
        "payout_total_usd": round(payout_total, 2),
        "unmatched_exposure_usd": round(unmatched_exposure, 2),
        "order_fees_usd": round(float(rec.get("order_fees", 0) or 0), 2),
        "payout_fees_usd": round(float(rec.get("payout_fees", 0) or 0), 2),
        "fee_delta_usd": round(fee_delta, 2),
        "unmatched_orders": unmatched_details[:15],
        "citations": citations[:10],
    }


__all__ = [
    "PROCESSOR_CHANNELS",
    "EXTENDED_ORDER_CHANNELS",
    "detect_connector_channel",
    "parse_with_connector",
    "parse_multichannel_dm",
    "reconcile_order_payouts",
]
