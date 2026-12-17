"""eBay connector -> canonical events."""
from __future__ import annotations

import contextlib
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

CHANNEL = "ebay"
FEE_RATE = 0.1325
FEE_FIXED = 0.30

HEADER_ALIASES: dict[str, str] = {
    "Order number": "order_id",
    "Order Number": "order_id",
    "Order ID": "order_id",
    "eBay Order ID": "order_id",
    "Receipt": "order_id",
    "Order": "order_id",
    "Sale date": "date",
    "Sale Date": "date",
    "Order Date": "date",
    "Date": "date",
    "Timestamp": "date",
    "Created": "date",
    "Item title": "product",
    "Item Title": "product",
    "Product": "product",
    "Title": "product",
    "Listing": "product",
    "Description": "product",
    "Item": "product",
    "SKU": "sku",
    "Quantity": "qty",
    "Qty": "qty",
    "Units": "qty",
    "Total price": "gmv",
    "Total Price": "gmv",
    "Order Total": "gmv",
    "Total": "gmv",
    "Sold For": "gmv",
    "Sold for": "gmv",
    "Sold price": "gmv_unit",
    "Sold Price": "gmv_unit",
    "Sale Price": "gmv_unit",
    "Price": "gmv_unit",
    "Gross": "gmv",
    "Amount": "gmv",
    "Sales tax": "sales_tax",
    "Sales Tax": "sales_tax",
    "Tax": "sales_tax",
    "Taxes": "sales_tax",
    "Final value fee": "fees",
    "Final Value Fee": "fees",
    "Transaction fee": "fees",
    "Fees": "fees",
    "Fee": "fees",
    "Commission": "fees",
    "eBay Fee": "fees",
    "Shipping": "shipping",
    "Shipping And Handling": "shipping",
    "Shipping and Handling": "shipping",
    "Postage": "shipping",
    "Delivery": "shipping",
    "Buyer": "customer",
    "Customer": "customer",
    "Recipient": "customer",
    "Buyer Username": "customer",
    "Order status": "status",
    "Order Status": "status",
    "Status": "status",
    "State": "status",
    "Type": "type",
    "Payment method": "type",
    "Payment Method": "type",
    "Currency": "currency",
}


def _estimate_fee(gmv_abs: float) -> float:
    if gmv_abs <= 0:
        return 0.0
    return round(gmv_abs * FEE_RATE + FEE_FIXED, 2)


def parse_rows(rows: list[dict[str, Any]], source_file: str = "ebay.csv") -> list[dict[str, Any]]:
    try:
        if not rows:
            return []
        fieldnames = list(rows[0].keys())
        fmap = canonicalize_headers(fieldnames, HEADER_ALIASES)
        if not has_known_fields(fmap):
            return []
        prio_map = header_priority_map(fieldnames, HEADER_ALIASES)
        events: list[dict[str, Any]] = []
        seen_completed_orders: set[str] = set()
        for idx, row in enumerate(rows, 2):
            try:
                norm = canon_row_by_priority(row, fmap, HEADER_ALIASES, prio_map)
                order_id = (norm.get("order_id") or "").strip()
                date_raw = norm.get("date") or ""
                sku = (norm.get("sku") or "").strip()
                product = (norm.get("product") or norm.get("item") or sku or "").strip()
                qty_raw = norm.get("qty") or ""
                gmv_raw = (norm.get("gmv") or norm.get("amount") or norm.get("total")
                           or norm.get("gross") or "")
                unit_raw = norm.get("gmv_unit") or norm.get("price") or ""
                fees_raw = norm.get("fees") or ""
                ship_raw = norm.get("shipping") or ""
                tax_raw = norm.get("sales_tax") or ""
                customer = (norm.get("customer") or "").strip()
                status_raw = norm.get("status") or ""
                type_raw = norm.get("type") or ""
                currency_raw = norm.get("currency") or ""
                qty = parse_qty(qty_raw, default=1)
                raw_gmv_abs = parse_money_abs(gmv_raw)
                if raw_gmv_abs == 0 and unit_raw:
                    with contextlib.suppress(Exception):
                        raw_gmv_abs = round(parse_money_abs(unit_raw) * abs(qty if qty != 0 else 1), 2)
                if raw_gmv_abs < 0.005:
                    continue
                tax_abs = parse_money_abs(tax_raw)
                gmv_abs = round(raw_gmv_abs - tax_abs, 2) if (tax_abs >= 0.005 and raw_gmv_abs > tax_abs) else raw_gmv_abs
                refund = is_refund(type_raw, status_raw, qty_raw, gmv_raw, qty)
                fees_abs = parse_money_abs(fees_raw)
                fees_est = False
                if fees_abs == 0:
                    fees_abs = _estimate_fee(raw_gmv_abs)
                    fees_est = fees_abs > 0
                ship_abs = 0.0 if refund else parse_money_abs(ship_raw)
                currency = detect_currency_code(gmv_raw, fees_raw, ship_raw, currency_raw,
                                                " ".join(str(v or "") for v in row.values()))
                ts = parse_date(date_raw)
                if not product or product.lower() in ("unknown", "none", ""):
                    product = f"order:{order_id or idx}"
                if refund:
                    qty = -abs(qty if qty != 0 else 1)
                    gmv = -abs(gmv_abs)
                    signal = "order_refund"
                    completed = False
                else:
                    qty = abs(qty if qty != 0 else 1)
                    gmv = abs(gmv_abs)
                    signal = "order_gmv"
                    completed = not (order_id and order_id in seen_completed_orders)
                    if order_id:
                        seen_completed_orders.add(order_id)
                events.append(build_event(
                    CHANNEL, source_file, idx, ts, order_id,
                    product, qty, gmv, fees_abs, ship_abs,
                    customer, status_raw, signal, currency,
                    fees_estimated=fees_est, is_completed_sale=completed, sku=sku,
                ))
            except Exception:
                continue
        return events
    except Exception:
        return []
