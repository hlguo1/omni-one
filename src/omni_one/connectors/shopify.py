"""Shopify connector: Shopify orders export -> canonical events."""
from __future__ import annotations

from collections import OrderedDict
from typing import Any

try:
    from ._common import (
        build_event,
        canon_row_by_priority,
        canonicalize_headers,
        detect_currency_code,
        has_known_fields,
        header_priority_map,
        is_refund,
        parse_date,
        parse_money_abs,
        parse_qty,
    )
except Exception:
    from omni_one.connectors._common import (  # type: ignore
        build_event,
        canon_row_by_priority,
        canonicalize_headers,
        detect_currency_code,
        has_known_fields,
        header_priority_map,
        is_refund,
        parse_date,
        parse_money_abs,
        parse_qty,
    )

CHANNEL = "shopify"
FEE_RATE = 0.029
FEE_FIXED = 0.30

# Priority-ordered exact headers (prevents column-order dependence and cross-column overwrites)
HEADER_ALIASES: dict[str, str] = {
    "Name": "order_id",
    "Order Name": "order_id",
    "Order Number": "order_id",
    "Order #": "order_id",
    "Order ID": "order_id",
    "Receipt": "order_id",
    "Sale ID": "order_id",
    "Order": "order_id",
    "Created at": "date",
    "Created At": "date",
    "Paid at": "paid_at",
    "Paid At": "paid_at",
    "Order Date": "date",
    "Date": "date",
    "Timestamp": "date",
    "Settled": "date",
    "Cancelled at": "cancelled_at",
    "Cancelled At": "cancelled_at",
    "Canceled at": "cancelled_at",
    "Lineitem name": "product",
    "Line Item Name": "product",
    "Lineitem Name": "product",
    "Product Title": "product",
    "Product": "product",
    "Listing": "product",
    "Title": "product",
    "Description": "product",
    "Item": "product",
    "Lineitem sku": "sku",
    "Line Item SKU": "sku",
    "Lineitem SKU": "sku",
    "SKU": "sku",
    "Lineitem quantity": "qty",
    "Line Item Quantity": "qty",
    "Quantity": "qty",
    "Qty": "qty",
    "Units": "qty",
    "Lineitem price": "gmv_unit",
    "Line Item Price": "gmv_unit",
    "Unit Price": "gmv_unit",
    "Price": "gmv_unit",
    "Lineitem compare at price": "compare_at_price",
    "Lineitem discount": "lineitem_discount",
    "Line Item Discount": "lineitem_discount",
    "Total": "total",
    "Line Total": "total",
    "Order Total": "total",
    "Subtotal": "subtotal",
    "Taxes": "taxes",
    "Tax": "taxes",
    "Sales Tax": "taxes",
    "Tax Amount": "taxes",
    "Order Tax": "taxes",
    "Total Tax": "taxes",
    "Discount Amount": "discount_amount",
    "Gross": "gross",
    "Sales": "sales",
    "Amount": "amount",
    "Refunded Amount": "refunded_amount",
    "Fees": "fees",
    "Fee": "fees",
    "Shopify Fee": "fees",
    "Transaction Fee": "fees",
    "Commission": "fees",
    "Shipping": "shipping",
    "Shipping Cost": "shipping",
    "Postage": "shipping",
    "Delivery": "shipping",
    "Shipping Method": "shipping_method",
    "Customer": "customer",
    "Buyer": "customer",
    "Buyer Name": "customer",
    "Recipient": "customer",
    "Email": "email",
    "Financial Status": "financial_status",
    "Fulfillment Status": "fulfillment_status",
    "Fulfillment": "fulfillment_status",
    "Status": "status",
    "State": "status",
    "Type": "type",
    "Currency": "currency",
}

_PENDING_STATUSES = {"pending", "authorized", "voided", "expired"}


def _estimate_fee(gmv_abs: float) -> float:
    if gmv_abs <= 0:
        return 0.0
    return round(gmv_abs * FEE_RATE + FEE_FIXED, 2)


def _allocate_cents(total_amount: float, weights: list[float]) -> list[float]:
    """Allocate total_amount across items using exact integer-cent arithmetic."""
    total_cents = int(round(total_amount * 100))
    n = len(weights)
    if n <= 0:
        return []
    if n == 1:
        return [round(total_cents / 100.0, 2)]
    w_sum = sum(max(w, 0.0) for w in weights)
    if w_sum <= 0.0:
        weights = [1.0] * n
        w_sum = float(n)
    alloc_cents: list[int] = []
    allocated = 0
    for i, w in enumerate(weights):
        if i == n - 1:
            part = total_cents - allocated
        else:
            part = int(round(total_cents * (max(w, 0.0) / w_sum)))
            allocated += part
        alloc_cents.append(part)
    return [round(c / 100.0, 2) for c in alloc_cents]


def _pick_first_present(row: dict[str, str], keys: tuple[str, ...]) -> str:
    for k in keys:
        val = (row.get(k) or "").strip()
        if val:
            return val
    return ""


def _is_legacy_settlement_schema(fieldnames: list[str]) -> bool:
    """Detect synthetic `order_id;order_date;product;qty;price;fees;shipping;buyer` CSV where `price` is row GMV."""
    low = {str(h).strip().lower() for h in (fieldnames or [])}
    real_tokens = {
        "total", "line total", "order total", "subtotal", "lineitem price",
        "line item price", "unit price", "gross", "sales", "amount",
        "lineitem name", "lineitem quantity", "financial status", "refunded amount",
    }
    return "price" in low and not bool(low & real_tokens)


def parse_rows(rows: list[dict[str, Any]], source_file: str = "shopify.csv") -> list[dict[str, Any]]:
    try:
        if not rows:
            return []
        fieldnames = list(rows[0].keys())
        fmap = canonicalize_headers(fieldnames, HEADER_ALIASES)
        if not has_known_fields(fmap):
            # also accept when canonical keys include subtotal/total/shipping/qty/sku
            vals = set(fmap.values())
            if not (vals & {"total", "subtotal", "gmv_unit", "order_id", "sku"}):
                return []

        prio_map = header_priority_map(fieldnames, HEADER_ALIASES)
        has_refunded_col = any(v == "refunded_amount" for v in fmap.values())
        legacy_price_is_row_gmv = _is_legacy_settlement_schema(fieldnames)

        # Canonicalize rows strictly without column-order dependence
        parsed_rows: list[tuple[int, dict[str, Any], dict[str, str]]] = []
        for idx, row in enumerate(rows, 2):
            norm = canon_row_by_priority(row, fmap, HEADER_ALIASES, prio_map)
            parsed_rows.append((idx, row, norm))

        # Group line rows by order_id (preserving order of first appearance)
        groups: OrderedDict[str, list[tuple[int, dict[str, Any], dict[str, str]]]] = OrderedDict()
        for entry_idx, (line_no, raw_row, norm) in enumerate(parsed_rows):
            oid = (norm.get("order_id") or "").strip()
            key = f"id:{oid}" if oid else f"row:{entry_idx}"
            groups.setdefault(key, []).append((line_no, raw_row, norm))

        events: list[dict[str, Any]] = []
        for _group_key, items in groups.items():
            try:
                # Aggregate order-level attributes deterministically regardless of column order
                first_line, first_raw, first_norm = items[0]
                order_id = (first_norm.get("order_id") or "").strip()

                date_raw = ""
                cancelled_raw = ""
                customer = ""
                fin_status = ""
                fallback_status = ""
                fulfill_status = ""
                type_raw = ""
                currency_raw = ""
                total_raw = ""
                subtotal_raw = ""
                taxes_raw = ""
                fees_raw = ""
                ship_raw = ""
                refunded_raw = ""

                for _, _, n in items:
                    if not date_raw:
                        date_raw = _pick_first_present(n, ("date", "paid_at"))
                    if not cancelled_raw:
                        cancelled_raw = n.get("cancelled_at") or ""
                    if not customer:
                        customer = _pick_first_present(n, ("customer", "email"))
                    if not fin_status:
                        fin_status = n.get("financial_status") or ""
                    if not fallback_status:
                        fallback_status = n.get("status") or ""
                    if not fulfill_status:
                        fulfill_status = n.get("fulfillment_status") or ""
                    if not type_raw:
                        type_raw = n.get("type") or ""
                    if not currency_raw:
                        currency_raw = n.get("currency") or ""
                    if not total_raw:
                        total_raw = _pick_first_present(n, ("total", "gmv", "gross", "sales", "amount"))
                    if not subtotal_raw:
                        subtotal_raw = n.get("subtotal") or ""
                    if not taxes_raw:
                        taxes_raw = n.get("taxes") or ""
                    if not fees_raw:
                        fees_raw = n.get("fees") or ""
                    if not ship_raw:
                        ship_raw = n.get("shipping") or ""
                    if not refunded_raw:
                        refunded_raw = n.get("refunded_amount") or ""

                status_raw = fin_status or fallback_status or fulfill_status
                fin_low = (fin_status or fallback_status).strip().lower()

                # Skip unpaid / pending / voided / cancelled-before-capture orders
                if fin_low in _PENDING_STATUSES:
                    continue
                if cancelled_raw.strip() and fin_low not in ("refunded", "partially_refunded") and not refunded_raw.strip():
                    continue

                # Line item metrics
                line_entries: list[dict[str, Any]] = []
                for line_no, raw_row, n in items:
                    product = (n.get("product") or n.get("item") or n.get("sku") or "").strip()
                    sku = (n.get("sku") or "").strip()
                    if not product or product.lower() in ("unknown", "none", ""):
                        product = sku or f"order:{order_id or line_no}"
                    qty_raw = n.get("qty") or ""
                    qty = parse_qty(qty_raw, default=1)
                    unit_raw = n.get("gmv_unit") or n.get("price") or ""
                    line_disc = parse_money_abs(n.get("lineitem_discount") or "")
                    if unit_raw:
                        if legacy_price_is_row_gmv:
                            line_val = round(max(parse_money_abs(unit_raw) - line_disc, 0.0), 2)
                        else:
                            line_val = round(max(parse_money_abs(unit_raw) * abs(qty if qty != 0 else 1) - line_disc, 0.0), 2)
                    else:
                        line_val = parse_money_abs(_pick_first_present(n, ("total", "gmv", "subtotal", "amount")))
                    line_entries.append({
                        "line_no": line_no,
                        "raw_row": raw_row,
                        "norm": n,
                        "product": product,
                        "sku": sku,
                        "qty": qty,
                        "qty_raw": qty_raw,
                        "line_val": line_val,
                    })

                ship_abs = parse_money_abs(ship_raw)
                taxes_abs = parse_money_abs(taxes_raw)
                raw_total_abs = parse_money_abs(total_raw)
                subtotal_abs = parse_money_abs(subtotal_raw)

                if raw_total_abs >= 0.005:
                    if taxes_abs >= 0.005 and raw_total_abs > taxes_abs:
                        order_total_abs = round(raw_total_abs - taxes_abs, 2)
                    else:
                        order_total_abs = raw_total_abs
                elif subtotal_abs >= 0.005:
                    order_total_abs = round(subtotal_abs + ship_abs, 2)
                else:
                    order_total_abs = round(sum(le["line_val"] for le in line_entries), 2)
                if order_total_abs < 0.005:
                    continue

                fees_abs = parse_money_abs(fees_raw)
                fees_est = False
                if fees_abs == 0:
                    fee_basis = raw_total_abs if raw_total_abs >= 0.005 else order_total_abs
                    fees_abs = _estimate_fee(fee_basis)
                    fees_est = fees_abs > 0

                refunded_abs = parse_money_abs(refunded_raw)
                row_text = " ".join(str(v or "") for _, raw_row, _ in items for v in raw_row.values())
                currency = detect_currency_code(total_raw, subtotal_raw, fees_raw, ship_raw, refunded_raw, currency_raw, row_text)
                ts = parse_date(date_raw)

                # Classify full refund vs partial refund vs completed sale
                weights = [le["line_val"] for le in line_entries]
                line_gmvs = _allocate_cents(order_total_abs, weights)

                if has_refunded_col:
                    full_threshold = (raw_total_abs if raw_total_abs >= 0.005 else order_total_abs) - 0.01
                    if fin_low == "refunded" or refunded_abs >= full_threshold:
                        eff_refund = order_total_abs
                        # Record gross charge lines (not completed sale) + offsetting refund so net = 0 and shipping = 0 on full refunds
                        for pos, le in enumerate(line_entries):
                            q = abs(le["qty"] if le["qty"] != 0 else 1)
                            events.append(build_event(
                                CHANNEL, source_file, le["line_no"], ts, order_id,
                                le["product"], q, line_gmvs[pos],
                                fees_abs if pos == 0 else 0.0,
                                0.0,
                                customer, status_raw, "order_gmv", currency,
                                fees_estimated=fees_est if pos == 0 else False,
                                is_completed_sale=False,
                                sku=le["sku"],
                            ))
                        total_qty_returned = sum(abs(le["qty"] if le["qty"] != 0 else 1) for le in line_entries)
                        events.append(build_event(
                            CHANNEL, source_file, first_line, ts, order_id,
                            line_entries[0]["product"], -total_qty_returned, -round(eff_refund, 2),
                            0.0, 0.0, customer, status_raw or "refunded", "order_refund", currency,
                            fees_estimated=False,
                            is_completed_sale=False,
                            sku=line_entries[0]["sku"],
                        ))
                        continue

                    if fin_low == "partially_refunded" or refunded_abs > 0.005:
                        eff_partial = min(refunded_abs, order_total_abs)
                        for pos, le in enumerate(line_entries):
                            q = abs(le["qty"] if le["qty"] != 0 else 1)
                            events.append(build_event(
                                CHANNEL, source_file, le["line_no"], ts, order_id,
                                le["product"], q, line_gmvs[pos],
                                fees_abs if pos == 0 else 0.0,
                                ship_abs if pos == 0 else 0.0,
                                customer, status_raw, "order_gmv", currency,
                                fees_estimated=fees_est if pos == 0 else False,
                                is_completed_sale=(pos == 0),
                                sku=le["sku"],
                            ))
                        events.append(build_event(
                            CHANNEL, source_file, first_line, ts, order_id,
                            line_entries[0]["product"], 0, -round(eff_partial, 2),
                            0.0, 0.0, customer, status_raw or "partially_refunded", "order_refund", currency,
                            fees_estimated=False,
                            is_completed_sale=False,
                            sku=line_entries[0]["sku"],
                        ))
                        continue

                # Legacy single-row / no-Refunded-Amount-column refund check
                refund_flag = is_refund(type_raw, fin_low or status_raw, line_entries[0]["qty_raw"], total_raw, line_entries[0]["qty"])
                if refund_flag:
                    for pos, le in enumerate(line_entries):
                        q = -abs(le["qty"] if le["qty"] != 0 else 1)
                        events.append(build_event(
                            CHANNEL, source_file, le["line_no"], ts, order_id,
                            le["product"], q, -line_gmvs[pos],
                            fees_abs if pos == 0 else 0.0,
                            0.0,
                            customer, status_raw, "order_refund", currency,
                            fees_estimated=fees_est if pos == 0 else False,
                            is_completed_sale=False,
                            sku=le["sku"],
                        ))
                    continue

                # Completed order: emit each line item; order count & shipping/fees attach once (pos == 0)
                for pos, le in enumerate(line_entries):
                    q = abs(le["qty"] if le["qty"] != 0 else 1)
                    events.append(build_event(
                        CHANNEL, source_file, le["line_no"], ts, order_id,
                        le["product"], q, line_gmvs[pos],
                        fees_abs if pos == 0 else 0.0,
                        ship_abs if pos == 0 else 0.0,
                        customer, status_raw, "order_gmv", currency,
                        fees_estimated=fees_est if pos == 0 else False,
                        is_completed_sale=(pos == 0),
                        sku=le["sku"],
                    ))
            except Exception:
                continue
        return events
    except Exception:
        return []
