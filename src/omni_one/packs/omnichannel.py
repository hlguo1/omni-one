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

# Marketplace channels routed through hardened connectors/
ORDER_CHANNELS = {"shopify", "etsy", "amazon", "tiktok", "ebay", "woocommerce", "faire"}
EXTENDED_ORDER_CHANNELS = {"tiktok", "ebay", "woocommerce", "faire"}


def is_shopify_payments_file(path: Path) -> bool:
    """Detect Shopify Payments payout/transaction CSV exports without misclassifying orders exports."""
    try:
        from omni_one.connectors._common import read_csv_rows
        fns, _ = read_csv_rows(path)
    except Exception:
        return False
    if not fns:
        return False
    low = {str(h).strip().lower() for h in fns}
    if any(k in low for k in ("lineitem name", "lineitem quantity", "financial status", "fulfillment status")):
        return False
    has_payout_cols = bool(low & {"payout id", "payout date", "payout status"})
    has_txn_cols = ("type" in low or "transaction type" in low) and "fee" in low and "net" in low and "order" in low
    return has_payout_cols or has_txn_cols


def parse_shopify_payments_payout(path: Path, source_file: str | None = None) -> list[dict[str, Any]]:
    """Parse Shopify Payments payout CSV into canonical `source='payout'` events."""
    src_label = source_file or path.name
    try:
        from omni_one.connectors._common import (
            is_negative_amount_raw,
            parse_date,
            parse_money_abs,
            parse_money_signed,
            read_csv_rows_with_lines,
        )
        _, line_rows = read_csv_rows_with_lines(path)
    except Exception:
        return []
    if not line_rows:
        return []

    out: list[dict[str, Any]] = []
    for idx, row in line_rows:
        try:
            low_map = {str(k).strip().lower(): ("" if v is None else str(v).strip()) for k, v in row.items()}
            rtype = (low_map.get("type") or low_map.get("transaction type") or "").lower()
            if rtype in ("payout", "payout_reversal", "transfer", "payout failure", "payout_failure"):
                continue
            oid = (low_map.get("order") or low_map.get("order id") or low_map.get("order name") or "").lstrip("#").strip()
            if not oid and low_map.get("payout id"):
                oid = low_map["payout id"]
            amt_raw = low_map.get("amount") or low_map.get("gross") or ""
            fee_raw = low_map.get("fee") or low_map.get("fees") or ""
            net_raw = low_map.get("net") or ""
            date_raw = low_map.get("transaction date") or low_map.get("payout date") or low_map.get("date") or ""
            currency = (low_map.get("currency") or "USD").upper()[:3] or "USD"
            ts = parse_date(date_raw)

            amt_signed = parse_money_signed(amt_raw)
            if abs(amt_signed) < 0.005:
                continue
            is_ref = "refund" in rtype or "chargeback" in rtype or is_negative_amount_raw(amt_raw)
            if is_ref:
                gmv = -abs(amt_signed)
                fees = round(parse_money_signed(fee_raw), 2) if (fee_raw and parse_money_signed(fee_raw) < 0) else parse_money_abs(fee_raw)
                qty = -1
                sig = "order_refund"
            else:
                gmv = abs(amt_signed)
                fees = parse_money_abs(fee_raw)
                qty = 1
                sig = "order_gmv"
            net = round(parse_money_signed(net_raw), 2) if net_raw else round(gmv - fees, 2)
            out.append({
                "timestamp": ts,
                "source": "payout",
                "entity_id": f"payout:shopify_payments:{oid or idx}:{idx}",
                "value": gmv,
                "metadata": {
                    "source_file": src_label,
                    "line": idx,
                    "signal": sig,
                    "product": f"Shopify Payout {oid or idx}",
                    "qty": qty,
                    "gmv": round(gmv, 2),
                    "fees": round(fees, 2),
                    "shipping": 0.0,
                    "net": net,
                    "customer": "",
                    "status": rtype or "paid",
                    "citation": f"[{src_label}:{idx}] Shopify Payout {oid or idx} gmv${gmv:.2f} fees${fees:.2f} net${net:.2f}",
                    "currency": currency,
                    "channel": "shopify",
                    "order_id": oid,
                    "fees_estimated": False,
                    "is_completed_sale": False,
                },
            })
        except Exception:
            continue
    return out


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
            if any(k in nl for k in ("stripe", "paypal", "square", "payout", "settlement", "balance_change")):
                return ch
            # Require at least one processor-distinctive header (not just generic "gross")
            try:
                fns, _ = read_csv_rows(path)
                hl = " | ".join(str(x) for x in fns).lower()
            except Exception:
                hl = ""
            distinctive = {
                "paypal": (
                    "from email", "from email address", "time zone", "timezone",
                    "transaction id", "payment status", "balance impact",
                    "reference txn id", "transaction event code",
                ),
                "stripe": (
                    "balance transaction", "balance_transaction_id", "reporting_category",
                    "charge id", "created (utc)", "created_utc", "available_on_utc",
                    "automatic_payout_id", "statement descriptor", "customer_facing_amount", "source_id",
                ),
                "square": ("gross sales", "net sales", "tender", "total collected"),
            }
            if not any(tok in hl for tok in distinctive.get(ch, ())):
                return "unknown"
        return ch
    except Exception:
        return "unknown"


def _extract_payout_ref(text: str) -> str:
    import re
    if not text:
        return ""
    m_amz = re.search(r"\b(\d{3}-\d{7}-\d{7})\b", text)
    if m_amz:
        return m_amz.group(1)
    m_ord = re.search(
        r"(?:(?:Order|Invoice)\s*#?\s*|#)([A-Za-z0-9][-A-Za-z0-9]{1,})|\b((?:ORD|INV)[-_]?[A-Za-z0-9]+)\b",
        text,
        re.I,
    )
    if m_ord:
        return (m_ord.group(1) or m_ord.group(2) or "").lstrip("#")
    return ""


def parse_with_connector(
    path: Path,
    channel: str | None = None,
    as_payout: bool = False,
    source_file: str | None = None,
) -> list[dict[str, Any]]:
    """Parse a channel CSV via `omni_one.connectors` into canonical Seller OS events."""
    src_label = source_file or path.name
    try:
        from omni_one.connectors import parse_file
        raw_events = parse_file(path, source_file=src_label)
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
        md.setdefault("source_file", src_label)
        md.setdefault("line", idx)
        # Preserve exact numeric sign & 0-qty fee/shipping rows
        gmv = float(md.get("gmv", ev.get("value", 0)) or 0)
        fees = float(md.get("fees", 0) or 0)
        ship = float(md.get("shipping", 0) or 0)
        net = float(md.get("net", round(gmv - fees - ship, 2)) or 0)
        sig = str(md.get("signal") or "")
        raw_qty = md.get("qty")
        if raw_qty is None:
            qty = 0 if sig in ("platform_fee", "shipping_cost", "amazon_adjustment") else 1
        else:
            qty = int(float(raw_qty))
        prod = str(md.get("product") or f"order:{md.get('order_id') or md['line']}")
        if as_payout:
            # Extract referenced marketplace order_id from payout description when present (e.g. "Order ORD-1")
            ref_id = str(md.get("referenced_order_id") or "").strip() or _extract_payout_ref(prod)
            if ref_id:
                md["referenced_order_id"] = ref_id
                if not md.get("order_id") or str(md.get("order_id")).startswith(("ch_", "txn_", "line")):
                    md["order_id"] = ref_id
            elif re_oid := _extract_payout_ref(str(md.get("order_id") or "")):
                md["referenced_order_id"] = re_oid
        md.update({
            "gmv": round(gmv, 2),
            "fees": round(fees, 2),
            "shipping": round(ship, 2),
            "net": round(net, 2),
            "qty": qty,
            "product": prod,
        })
        if "fees_estimated" not in md:
            md["fees_estimated"] = False
        if "is_completed_sale" not in md:
            md["is_completed_sale"] = False if as_payout else (sig not in ("order_refund", "platform_fee", "shipping_cost", "amazon_adjustment") and qty > 0)
        elif as_payout:
            md["is_completed_sale"] = False
        if not md.get("citation"):
            md["citation"] = f"[{md['source_file']}:{md['line']}] {prod} qty{qty} gmv${gmv:.2f} fees${fees:.2f} net${net:.2f}"
        out.append({
            "timestamp": ev.get("timestamp"),
            "source": "payout" if as_payout else "orders",
            "entity_id": str(ev.get("entity_id") or f"{'payout' if as_payout else 'order'}:{ch}:{md['line']}"),
            "value": round(gmv, 2),
            "metadata": md,
        })
    return out


def _norm_oid(raw: Any) -> str:
    return str(raw or "").strip().lstrip("#").lower()


def classify_processor_events(
    proc_events: list[dict[str, Any]],
    marketplace_order_ids: set[str],
    *,
    force_payout: bool = False,
) -> list[dict[str, Any]]:
    """Classify Stripe/PayPal/Square events as `payout` vs independent `orders`.

    Events are classified as `source='payout'` ONLY when `force_payout=True` (e.g.
    an explicit `*payout*`/`*settlement*` export alongside marketplace orders) OR when
    their group explicitly references a marketplace order ID. Independent website sales
    that do not match any marketplace order remain `source='orders'`.
    """
    if not proc_events:
        return []
    mkt_ids = {_norm_oid(x) for x in (marketplace_order_ids or set()) if _norm_oid(x)}

    grouped_indices: dict[str, list[int]] = {}
    for idx, ev in enumerate(proc_events):
        md = ev.get("metadata") or {}
        oid_k = _norm_oid(md.get("order_id"))
        key = f"id:{oid_k}" if oid_k else f"__unkeyed_{idx}"
        grouped_indices.setdefault(key, []).append(idx)

    group_is_payout: dict[str, bool] = {}
    for key, idxs in grouped_indices.items():
        if force_payout:
            group_is_payout[key] = True
            continue
        matched = False
        for i in idxs:
            md = proc_events[i].get("metadata") or {}
            cand_refs = (
                _norm_oid(md.get("order_id")),
                _norm_oid(md.get("referenced_order_id")),
                _norm_oid(_extract_payout_ref(str(md.get("product") or ""))),
            )
            if any(ref and ref in mkt_ids for ref in cand_refs):
                matched = True
                break
        group_is_payout[key] = matched

    out: list[dict[str, Any]] = []
    for idx, ev in enumerate(proc_events):
        ev_copy = dict(ev)
        md = dict(ev.get("metadata") or {})
        ev_copy["metadata"] = md
        oid_k = _norm_oid(md.get("order_id"))
        key = f"id:{oid_k}" if oid_k else f"__unkeyed_{idx}"
        is_payout = group_is_payout.get(key, False)
        if is_payout:
            prod = str(md.get("product") or "")
            ref_id = str(md.get("referenced_order_id") or "").strip() or _extract_payout_ref(prod)
            if ref_id:
                md["referenced_order_id"] = ref_id
                if not md.get("order_id") or str(md.get("order_id")).startswith(("ch_", "txn_", "line")):
                    md["order_id"] = ref_id
            elif re_oid := _extract_payout_ref(str(md.get("order_id") or "")):
                md["referenced_order_id"] = re_oid
            ev_copy["source"] = "payout"
            md["is_completed_sale"] = False
            eid = str(ev_copy.get("entity_id") or "")
            if eid.startswith("order:"):
                ev_copy["entity_id"] = "payout:" + eid[len("order:"):]
        else:
            ev_copy["source"] = "orders"
            sig = str(md.get("signal") or "")
            raw_qty = md.get("qty")
            qty = 0 if raw_qty is None else int(float(raw_qty))
            if "is_completed_sale" not in md:
                md["is_completed_sale"] = (
                    sig not in ("order_refund", "platform_fee", "shipping_cost", "amazon_adjustment")
                    and qty > 0
                )
        out.append(ev_copy)
    return out


def _scope_orders_for_payouts(
    orders: list[dict[str, Any]],
    payouts: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    payout_channels = {
        str((p.get("metadata") or {}).get("channel") or "").lower()
        for p in payouts
        if str((p.get("metadata") or {}).get("channel") or "").strip()
    }
    if payout_channels == {"shopify"}:
        scoped = [
            o for o in orders
            if str((o.get("metadata") or {}).get("channel") or "").lower() == "shopify"
        ]
        return scoped or orders
    scoped = [
        o for o in orders
        if str((o.get("metadata") or {}).get("channel") or "").lower() not in PROCESSOR_CHANNELS
    ]
    return scoped or orders


def reconcile_processor_fees(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Replace estimated (`fees_estimated=True`) order fees using matching explicit processor payout rows."""
    all_orders = [e for e in events if e.get("source") == "orders"]
    payouts = [
        e for e in events
        if e.get("source") == "payout"
        and not bool((e.get("metadata") or {}).get("fees_estimated"))
        and str((e.get("metadata") or {}).get("signal") or "") not in ("platform_fee", "shipping_cost", "amazon_adjustment")
    ]
    if not all_orders or not payouts:
        est_n = sum(1 for o in all_orders if bool((o.get("metadata") or {}).get("fees_estimated")))
        return {"replaced_count": 0, "still_estimated_count": est_n, "fees_estimated": est_n > 0}

    orders = _scope_orders_for_payouts(all_orders, payouts)

    # Index payouts by normalized order keys and collect unique-amount candidates
    by_key: dict[str, list[dict[str, Any]]] = {}
    payout_by_amt: list[tuple[float, dict[str, Any]]] = []
    for p in payouts:
        pm = p.get("metadata") or {}
        for k_raw in (pm.get("order_id"), pm.get("referenced_order_id"), pm.get("paypal_txn_id")):
            ks = str(k_raw or "").strip().lstrip("#").lower()
            if ks:
                by_key.setdefault(ks, []).append(p)
        payout_by_amt.append((float(pm.get("gmv", 0) or 0), p))

    # Group order events by normalized order_id so multi-line orders match total GMV
    groups: dict[str, list[dict[str, Any]]] = {}
    for idx, o in enumerate(orders):
        md = o.get("metadata") or {}
        if str(md.get("signal") or "") in ("platform_fee", "shipping_cost", "amazon_adjustment"):
            continue
        oid = str(md.get("order_id") or "").strip().lstrip("#").lower()
        key = oid or f"__row_{idx}"
        groups.setdefault(key, []).append(o)

    replaced = 0
    for key, grp in groups.items():
        if not any(bool((g.get("metadata") or {}).get("fees_estimated")) for g in grp):
            continue
        # Find matching non-refund payout events
        matched_payouts: list[dict[str, Any]] = []
        if not key.startswith("__row_") and key in by_key:
            matched_payouts = by_key[key]
        else:
            grp_gmv = round(sum(float((g.get("metadata") or {}).get("gmv", 0) or 0) for g in grp), 2)
            amt_hits = [p for pa, p in payout_by_amt if abs(grp_gmv - pa) < 0.011 and grp_gmv != 0]
            if len(amt_hits) == 1:
                matched_payouts = amt_hits

        if not matched_payouts:
            continue

        exact_fee = round(sum(float((p.get("metadata") or {}).get("fees", 0) or 0) for p in matched_payouts), 2)
        for pos, o in enumerate(grp):
            md = o.setdefault("metadata", {})
            if md.get("fees_estimated") or pos == 0:
                if pos == 0:
                    md["estimated_fees_original"] = round(float(md.get("fees", 0) or 0), 2)
                    md["fees"] = exact_fee
                    md["fee_source"] = "processor"
                else:
                    md["fees"] = 0.0
                md["fees_estimated"] = False
                gmv_v = float(md.get("gmv", 0) or 0)
                ship_v = float(md.get("shipping", 0) or 0)
                md["net"] = round(gmv_v - float(md["fees"]) - ship_v, 2)
        replaced += 1

    still = sum(1 for o in all_orders if bool((o.get("metadata") or {}).get("fees_estimated")))
    return {"replaced_count": replaced, "still_estimated_count": still, "fees_estimated": still > 0}


def parse_multichannel_dm(path: Path, source_file: str | None = None) -> list[dict[str, Any]]:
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

    src_label = source_file or path.name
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

    raw_lines = txt.splitlines()
    events: list[dict[str, Any]] = []
    if channel == "email":
        # Track actual 1-indexed starting line numbers for mbox / multi-email blocks
        blocks_with_lines: list[tuple[int, str]] = []
        cur_start: int | None = None
        cur_lines: list[str] = []
        for ln_no, ln in enumerate(raw_lines, 1):
            if ln_no > 1 and ln.startswith("From ") and cur_lines:
                blk = "\n".join(cur_lines).strip()
                if blk:
                    blocks_with_lines.append((cur_start or ln_no, blk))
                cur_start = ln_no
                cur_lines = [ln]
            else:
                if cur_start is None and ln.strip():
                    cur_start = ln_no
                if cur_start is not None:
                    cur_lines.append(ln)
        if cur_lines:
            blk = "\n".join(cur_lines).strip()
            if blk:
                blocks_with_lines.append((cur_start or 1, blk))

        for line_no, block in blocks_with_lines[:50]:
            norm = normalize_dm(block, "email")
            sender = norm.get("sender") or "customer"
            body = norm.get("text") or block[:200]
            events.append({
                "timestamp": norm.get("ts") or "",
                "source": "dm",
                "entity_id": f"dm:{path.stem}:{line_no}",
                "value": f"{sender}: {body[:260]}",
                "metadata": {
                    "source_file": src_label,
                    "line": line_no,
                    "sender": sender,
                    "channel": "email",
                    "signal": "dm",
                    "citation": f"[{src_label}:{line_no}] {sender}: {body[:50]}",
                },
            })
        return events

    line_pairs = [(idx, ln.strip()) for idx, ln in enumerate(raw_lines, 1) if ln.strip()][:150]
    for idx, line in line_pairs:
        norm = normalize_dm(line, channel)
        sender = norm.get("sender") or "customer"
        body = norm.get("text") or line
        events.append({
            "timestamp": norm.get("ts") or "",
            "source": "dm",
            "entity_id": f"dm:{path.stem}:{idx}",
            "value": f"{sender}: {body[:260]}",
            "metadata": {
                "source_file": src_label,
                "line": idx,
                "sender": sender,
                "channel": channel,
                "signal": "dm",
                "citation": f"[{src_label}:{idx}] {sender}: {body[:50]}",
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
    all_orders = [e for e in events if e.get("source") == "orders"]
    payouts = [e for e in events if e.get("source") == "payout"]
    if not payouts:
        return None

    orders = _scope_orders_for_payouts(all_orders, payouts)

    try:
        from omni_one.connectors.payouts import reconcile
        rec = reconcile(orders, payouts)
    except Exception:
        return None

    # Group non-adjustment orders by order_id for exact exposure and citations
    unmatched_set = set(rec.get("unmatched") or [])
    grouped_orders: dict[str, dict[str, Any]] = {}
    for idx, o in enumerate(orders):
        md = o.get("metadata") or {}
        if str(md.get("signal") or "").lower() in ("platform_fee", "shipping_cost", "amazon_adjustment"):
            continue
        oid = str(md.get("order_id") or "").strip()
        if not oid:
            eid = str(o.get("entity_id") or "")
            parts = eid.split(":")
            oid = parts[2] if len(parts) >= 3 else (parts[-1] if parts else eid)
        gmv = float(md.get("gmv", 0) or 0)
        cite = str(md.get("citation") or f"[{md.get('source_file', 'orders')}:{md.get('line', 1)}]")
        key = oid.lstrip("#").lower() if oid else f"__row_{idx}"
        if oid and key in grouped_orders:
            grouped_orders[key]["amount_usd"] = round(grouped_orders[key]["amount_usd"] + gmv, 2)
        else:
            grouped_orders[key] = {
                "order_id": oid or str(round(gmv, 2)),
                "product": str(md.get("product", "")),
                "amount_usd": round(gmv, 2),
                "citation": cite,
            }

    unmatched_details: list[dict[str, Any]] = []
    unmatched_exposure = 0.0
    citations: list[str] = []
    for item in grouped_orders.values():
        oid = item["order_id"]
        amt = item["amount_usd"]
        if oid in unmatched_set or oid.lstrip("#") in unmatched_set or str(amt) in unmatched_set:
            unmatched_exposure += abs(amt)
            citations.append(item["citation"])
            unmatched_details.append(item)

    matched_n = int(rec.get("matched_count", 0))
    unmatched_n = int(rec.get("unmatched_count", 0))
    orders_checked_n = matched_n + unmatched_n
    order_total = float(rec.get("order_total", 0) or 0)
    payout_total = float(rec.get("payout_total", 0) or 0)
    fee_delta = float(rec.get("fee_delta", 0) or 0)
    reconciled_pct = round(
        (matched_n / max(orders_checked_n, 1)) * 100.0, 1
    ) if orders_checked_n else 100.0

    status = "CLEAN"
    if unmatched_n > 0:
        status = "UNMATCHED_ORDERS"
    elif abs(fee_delta) >= 1.0:
        status = "FEE_DISCREPANCY"

    return {
        "status": status,
        "orders_checked": orders_checked_n,
        "payouts_checked": len(payouts),
        "matched_count": matched_n,
        "unmatched_count": unmatched_n,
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
    "ORDER_CHANNELS",
    "EXTENDED_ORDER_CHANNELS",
    "is_shopify_payments_file",
    "parse_shopify_payments_payout",
    "detect_connector_channel",
    "parse_with_connector",
    "classify_processor_events",
    "reconcile_processor_fees",
    "parse_multichannel_dm",
    "reconcile_order_payouts",
]
