"""Amazon connector: Amazon seller/settlement export -> canonical events."""
from __future__ import annotations

import contextlib
from typing import Any

try:
    from ._common import (
        build_event,
        canonicalize_headers,
        detect_currency_code,
        has_known_fields,
        is_refund,
        norm_header,
        parse_date,
        parse_money_abs,
        parse_qty,
    )
except Exception:
    from omni_one.connectors._common import (  # type: ignore
        build_event,
        canonicalize_headers,
        detect_currency_code,
        has_known_fields,
        is_refund,
        norm_header,
        parse_date,
        parse_money_abs,
        parse_qty,
    )

CHANNEL = "amazon"
FEE_RATE = 0.15
FBA_GUESS = 3.99

HEADER_ALIASES: dict[str, str] = {
    "order-id": "order_id",
    "Order ID": "order_id",
    "OrderID": "order_id",
    "Amazon Order ID": "order_id",
    "Order Number": "order_id",
    "Receipt": "order_id",
    "Sale ID": "order_id",
    "Order": "order_id",
    "purchase-date": "date",
    "Purchase Date": "date",
    "Order Date": "date",
    "Date": "date",
    "Last Updated Date": "date",
    "Settlement Date": "date",
    "Timestamp": "date",
    "product-name": "product",
    "Product Name": "product",
    "Product": "product",
    "Title": "product",
    "Description": "product",
    "Item": "product",
    "SKU": "product",
    "ASIN": "product",
    "Listing": "product",
    "quantity": "qty",
    "Quantity": "qty",
    "Qty": "qty",
    "Units": "qty",
    "item-price": "gmv",
    "Item Price": "gmv",
    "Order Total": "gmv",
    "Total": "gmv",
    "Gross": "gmv",
    "Amount": "gmv",
    "Sales": "gmv",
    "Unit Price": "gmv_unit",
    "Price": "gmv_unit",
    "Amazon Fee": "fees",
    "Referral Fee": "fees",
    "Fees": "fees",
    "Fee": "fees",
    "Commission": "fees",
    "FBA Fee": "fees",
    "shipping-price": "shipping",
    "Shipping Price": "shipping",
    "Shipping": "shipping",
    "Postage": "shipping",
    "Delivery": "shipping",
    "Fulfillment Channel": "shipping",
    "fulfillment-channel": "type",
    "Fulfilment": "type",
    "Buyer": "customer",
    "Recipient": "customer",
    "Customer": "customer",
    "Ship City": "customer",
    "order-status": "status",
    "Order Status": "status",
    "Status": "status",
    "State": "status",
    "Type": "type",
    "Sales Channel": "type",
    "Currency": "currency",
    "currency": "currency",
}


def _estimate_fee(gmv_abs: float) -> float:
    if gmv_abs <= 0:
        return 0.0
    return round(gmv_abs * FEE_RATE + FBA_GUESS, 2)


def parse_rows(rows: list[dict[str, Any]], source_file: str = "amazon.csv") -> list[dict[str, Any]]:
    try:
        if not rows:
            return []
        fieldnames = list(rows[0].keys())
        fmap = canonicalize_headers(fieldnames, HEADER_ALIASES)
        if not has_known_fields(fmap):
            return []
        events: list[dict[str, Any]] = []
        for idx, row in enumerate(rows, 2):
            try:
                norm: dict[str, str] = {}
                for raw, val in row.items():
                    canon = fmap.get(str(raw), norm_header(str(raw)))
                    s = "" if val is None else str(val).strip()
                    if canon == "gmv" and canon in norm and norm[canon]:
                        try:
                            if parse_money_abs(s) > parse_money_abs(norm[canon]):
                                norm[canon] = s
                        except Exception:
                            pass
                    elif canon not in norm or not norm[canon]:
                        norm[canon] = s
                order_id = (norm.get("order_id") or "").strip()
                date_raw = norm.get("date") or ""
                product = (norm.get("product") or norm.get("item") or norm.get("sku") or "").strip()
                qty_raw = norm.get("qty") or ""
                gmv_raw = (norm.get("gmv") or norm.get("amount") or norm.get("total")
                           or norm.get("gross") or "")
                unit_raw = norm.get("gmv_unit") or norm.get("price") or ""
                fees_raw = norm.get("fees") or ""
                ship_raw = norm.get("shipping") or ""
                customer = (norm.get("customer") or "").strip()
                status_raw = norm.get("status") or ""
                type_raw = norm.get("type") or ""
                currency_raw = norm.get("currency") or ""
                qty = parse_qty(qty_raw, default=1)
                gmv_abs = parse_money_abs(gmv_raw)
                if gmv_abs == 0 and unit_raw:
                    with contextlib.suppress(Exception):
                        gmv_abs = round(parse_money_abs(unit_raw) * abs(qty if qty != 0 else 1), 2)
                if gmv_abs < 0.005:
                    continue
                refund = is_refund(type_raw, status_raw, qty_raw, gmv_raw, qty)
                fees_abs = parse_money_abs(fees_raw)
                if fees_abs == 0:
                    fees_abs = _estimate_fee(gmv_abs)
                ship_abs = parse_money_abs(ship_raw)
                currency = detect_currency_code(gmv_raw, fees_raw, ship_raw, currency_raw,
                                                " ".join(str(v or "") for v in row.values()))
                ts = parse_date(date_raw)
                if not product or product.lower() in ("unknown", "none", ""):
                    product = f"order:{order_id or idx}"
                if refund:
                    qty = -abs(qty if qty != 0 else 1)
                    gmv = -abs(gmv_abs)
                    signal = "order_refund"
                else:
                    qty = abs(qty if qty != 0 else 1)
                    gmv = abs(gmv_abs)
                    signal = "order_gmv"
                events.append(build_event(CHANNEL, source_file, idx, ts, order_id,
                                          product, qty, gmv, fees_abs, ship_abs,
                                          customer, status_raw, signal, currency))
            except Exception:
                continue
        return events
    except Exception:
        return []
