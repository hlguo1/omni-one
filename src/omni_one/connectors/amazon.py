"""Amazon connector: Amazon order & Date Range transaction reports -> canonical events."""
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
        parse_money_signed,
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
        parse_money_signed,
        parse_qty,
    )

CHANNEL = "amazon"
FEE_RATE = 0.15
FBA_GUESS = 3.99

HEADER_ALIASES: dict[str, str] = {
    "order-id": "order_id",
    "Order ID": "order_id",
    "order id": "order_id",
    "OrderID": "order_id",
    "Amazon Order ID": "order_id",
    "Order Number": "order_id",
    "Receipt": "order_id",
    "Sale ID": "order_id",
    "Order": "order_id",
    "date/time": "date",
    "Date/Time": "date",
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
    "description": "product",
    "Item": "product",
    "SKU": "sku",
    "sku": "sku",
    "ASIN": "asin",
    "asin": "asin",
    "Listing": "product",
    "quantity": "qty",
    "Quantity": "qty",
    "Qty": "qty",
    "Units": "qty",
    "item-price": "gmv",
    "Item Price": "gmv",
    "Order Total": "total_col",
    "Total": "total_col",
    "total": "total_col",
    "Gross": "gmv",
    "Amount": "gmv",
    "Sales": "gmv",
    "Unit Price": "gmv_unit",
    "Price": "gmv_unit",
    "product sales": "product_sales",
    "Product Sales": "product_sales",
    "product sale": "product_sales",
    "Product Sale": "product_sales",
    "product sales tax": "product_sales_tax",
    "shipping credits": "shipping_credits",
    "Shipping Credits": "shipping_credits",
    "shipping credit": "shipping_credits",
    "Shipping Credit": "shipping_credits",
    "Shipping credit": "shipping_credits",
    "postage credits": "shipping_credits",
    "Postage Credits": "shipping_credits",
    "shipping credits tax": "shipping_credits_tax",
    "shipping credit tax": "shipping_credits_tax",
    "gift wrap credits": "gift_wrap_credits",
    "Gift Wrap Credits": "gift_wrap_credits",
    "gift wrap credit": "gift_wrap_credits",
    "Gift Wrap Credit": "gift_wrap_credits",
    "giftwrap credits": "gift_wrap_credits",
    "Giftwrap Credits": "gift_wrap_credits",
    "giftwrap credits tax": "gift_wrap_credits_tax",
    "gift wrap credits tax": "gift_wrap_credits_tax",
    "gift wrap credit tax": "gift_wrap_credits_tax",
    "promotional rebates": "promotional_rebates",
    "Promotional Rebates": "promotional_rebates",
    "promotional rebate": "promotional_rebates",
    "Promotional Rebate": "promotional_rebates",
    "Promotional rebate": "promotional_rebates",
    "item-promotion-discount": "promotional_rebates",
    "promotion-discount": "promotional_rebates",
    "ship-promotion-discount": "ship_promotion_discount",
    "promotional rebates tax": "promotional_rebates_tax",
    "promotional rebate tax": "promotional_rebates_tax",
    "marketplace withheld tax": "marketplace_withheld_tax",
    "Marketplace Withheld Tax": "marketplace_withheld_tax",
    "item-tax": "sales_tax",
    "Item Tax": "sales_tax",
    "Tax": "sales_tax",
    "Sales Tax": "sales_tax",
    "shipping-tax": "shipping_tax",
    "Shipping Tax": "shipping_tax",
    "Amazon Fee": "fees",
    "Referral Fee": "fees",
    "Fees": "fees",
    "Fee": "fees",
    "Commission": "fees",
    "FBA Fee": "fees",
    "selling fees": "selling_fees",
    "Selling Fees": "selling_fees",
    "selling fee": "selling_fees",
    "Selling Fee": "selling_fees",
    "fba fees": "fba_fees",
    "FBA Fees": "fba_fees",
    "fba fee": "fba_fees",
    "FBA Fee Col": "fba_fees",
    "other transaction fees": "other_transaction_fees",
    "Other Transaction Fees": "other_transaction_fees",
    "other transaction fee": "other_transaction_fees",
    "Other Transaction Fee": "other_transaction_fees",
    "regulatory fee": "regulatory_fee",
    "regulatory fees": "regulatory_fee",
    "other": "other",
    "Other": "other",
    "shipping-price": "shipping",
    "Shipping Price": "shipping",
    "Shipping": "shipping",
    "Postage": "shipping",
    "Delivery": "shipping",
    "Fulfillment Channel": "fulfillment_channel",
    "fulfillment-channel": "fulfillment_channel",
    "fulfillment": "fulfillment_channel",
    "Fulfilment": "fulfillment_channel",
    "Buyer": "customer",
    "Recipient": "customer",
    "Customer": "customer",
    "Ship City": "customer",
    "order-status": "status",
    "Order Status": "status",
    "Status": "status",
    "State": "status",
    "Type": "type",
    "type": "type",
    "Sales Channel": "sales_channel",
    "sales-channel": "sales_channel",
    "Currency": "currency",
    "currency": "currency",
    "settlement id": "settlement_id",
}

_SKIP_DATE_RANGE_TYPES = {
    "transfer",
    "payable to amazon",
    "debt",
    "chargeback recovery",
}
_FEE_DATE_RANGE_TYPES = (
    "service fee",
    "fba inventory fee",
    "fba liquidation",
    "subscription",
    "advertising",
    "deal fee",
    "lightning deal",
    "coupon redemption",
)


def _estimate_fee(gmv_abs: float) -> float:
    if gmv_abs <= 0:
        return 0.0
    return round(gmv_abs * FEE_RATE + FBA_GUESS, 2)


def is_date_range_report(fieldnames: list[str]) -> bool:
    """Detect Amazon Seller Central Date Range / Unified Transaction report."""
    low = {str(h).strip().lower() for h in (fieldnames or [])}
    has_sales = "product sales" in low or "product sale" in low
    has_dr_cols = bool(
        low & {
            "selling fees", "selling fee", "fba fees", "fba fee",
            "settlement id", "other transaction fees", "other transaction fee",
            "marketplace withheld tax", "promotional rebates", "promotional rebate",
        }
    )
    return has_sales and has_dr_cols


def _canon_row(
    row: dict[str, Any],
    fmap: dict[str, str],
    prio_map: dict[str, int] | None = None,
) -> dict[str, str]:
    return canon_row_by_priority(row, fmap, HEADER_ALIASES, prio_map)


def _parse_date_range(rows: list[dict[str, Any]], source_file: str, fmap: dict[str, str], prio_map: dict[str, int]) -> list[dict[str, Any]]:
    # First pass: determine whether Shipping Services rows exist (per order or unkeyed) to avoid double-counting shipping
    canon_rows: list[tuple[int, dict[str, Any], dict[str, str]]] = []
    orders_with_ship_services: set[str] = set()
    has_unkeyed_ship_services = False
    for idx, row in enumerate(rows, 2):
        n = _canon_row(row, fmap, prio_map)
        canon_rows.append((idx, row, n))
        rt = (n.get("type") or "").strip().lower()
        if "shipping services" in rt or "delivery services" in rt:
            oid_s = (n.get("order_id") or "").strip()
            if oid_s:
                orders_with_ship_services.add(oid_s)
            else:
                has_unkeyed_ship_services = True

    events: list[dict[str, Any]] = []
    seen_completed_orders: set[str] = set()

    for idx, row, n in canon_rows:
        try:
            rtype = (n.get("type") or "").strip().lower()
            order_id = (n.get("order_id") or "").strip()
            date_raw = n.get("date") or ""
            sku = (n.get("sku") or n.get("asin") or "").strip()
            product = (n.get("product") or sku or "").strip()
            qty_raw = n.get("qty") or ""
            customer = (n.get("customer") or "").strip()
            currency_raw = n.get("currency") or ""
            row_text = " ".join(str(v or "") for v in row.values())
            currency = detect_currency_code(
                n.get("product_sales") or "",
                n.get("total_col") or "",
                currency_raw,
                row_text,
            )
            ts = parse_date(date_raw)

            if not rtype or rtype in _SKIP_DATE_RANGE_TYPES:
                continue

            has_label_expense = bool(
                (order_id and order_id in orders_with_ship_services)
                or (not orders_with_ship_services and has_unkeyed_ship_services)
            )

            if rtype == "order":
                prod_sales = parse_money_signed(n.get("product_sales"))
                ship_credits = parse_money_signed(n.get("shipping_credits"))
                gift_wrap = parse_money_signed(n.get("gift_wrap_credits"))
                promo_rebate = parse_money_signed(n.get("promotional_rebates"))
                gmv = round(prod_sales + ship_credits + gift_wrap - abs(promo_rebate), 2)
                fee_cash = (
                    parse_money_signed(n.get("selling_fees"))
                    + parse_money_signed(n.get("fba_fees"))
                    + parse_money_signed(n.get("other_transaction_fees"))
                    + parse_money_signed(n.get("regulatory_fee"))
                )
                fees = round(-fee_cash, 2)
                if abs(gmv) < 0.005 and abs(fees) < 0.005:
                    continue
                ship_val = 0.0 if has_label_expense else round(max(ship_credits, 0.0), 2)
                qty = abs(parse_qty(qty_raw, default=1))
                completed = bool(gmv > 0 and (not order_id or order_id not in seen_completed_orders))
                if completed and order_id:
                    seen_completed_orders.add(order_id)
                if not product:
                    product = f"order:{order_id or idx}"
                events.append(build_event(
                    CHANNEL, source_file, idx, ts, order_id,
                    product, qty, gmv, fees, ship_val,
                    customer, n.get("type") or "Order", "order_gmv", currency,
                    fees_estimated=False,
                    is_completed_sale=completed,
                    sku=sku,
                ))
                continue

            if rtype in ("refund", "a-to-z guarantee claim", "chargeback") or "refund" in rtype:
                prod_sales = parse_money_signed(n.get("product_sales"))
                ship_credits = parse_money_signed(n.get("shipping_credits"))
                gift_wrap = parse_money_signed(n.get("gift_wrap_credits"))
                promo_rebate = parse_money_signed(n.get("promotional_rebates"))
                # On refund rows, promotional_rebates is positive while product_sales is negative
                gmv = round(prod_sales + ship_credits + gift_wrap + abs(promo_rebate), 2)
                if gmv > 0:
                    gmv = -gmv
                fee_cash = (
                    parse_money_signed(n.get("selling_fees"))
                    + parse_money_signed(n.get("fba_fees"))
                    + parse_money_signed(n.get("other_transaction_fees"))
                    + parse_money_signed(n.get("regulatory_fee"))
                )
                fees = round(-fee_cash, 2)
                ship_val = 0.0 if (has_label_expense or abs(ship_credits) < 0.005) else round(-abs(ship_credits), 2)
                qty = -abs(parse_qty(qty_raw, default=1))
                if not product:
                    product = f"refund:{order_id or idx}"
                events.append(build_event(
                    CHANNEL, source_file, idx, ts, order_id,
                    product, qty, gmv, fees, ship_val,
                    customer, n.get("type") or "Refund", "order_refund", currency,
                    fees_estimated=False,
                    is_completed_sale=False,
                    sku=sku,
                ))
                continue

            if "shipping services" in rtype or "delivery services" in rtype:
                cash = parse_money_signed(n.get("total_col"))
                if cash == 0.0:
                    cash = parse_money_signed(n.get("other"))
                if abs(cash) < 0.005:
                    continue
                ship_expense = round(-cash, 2)
                events.append(build_event(
                    CHANNEL, source_file, idx, ts, order_id or f"ship-{idx}",
                    product or "Amazon Shipping Services", 0, 0.0, 0.0, ship_expense,
                    customer, n.get("type") or "Shipping Services", "shipping_cost", currency,
                    fees_estimated=False,
                    is_completed_sale=False,
                    sku=sku,
                ))
                continue

            if any(tok in rtype for tok in _FEE_DATE_RANGE_TYPES) or rtype == "adjustment":
                # Service Fees / FBA Inventory Fees / Fee adjustments
                cash = parse_money_signed(n.get("total_col"))
                if cash == 0.0:
                    cash = (
                        parse_money_signed(n.get("selling_fees"))
                        + parse_money_signed(n.get("fba_fees"))
                        + parse_money_signed(n.get("other_transaction_fees"))
                        + parse_money_signed(n.get("other"))
                    )
                if abs(cash) < 0.005:
                    continue
                if rtype == "adjustment" and cash > 0:
                    events.append(build_event(
                        CHANNEL, source_file, idx, ts, order_id or f"adj-{idx}",
                        product or "Amazon Inventory Adjustment", 0, round(cash, 2), 0.0, 0.0,
                        customer, n.get("type") or "Adjustment", "amazon_adjustment", currency,
                        fees_estimated=False,
                        is_completed_sale=False,
                        sku=sku,
                    ))
                else:
                    fee_amt = round(-cash, 2)
                    events.append(build_event(
                        CHANNEL, source_file, idx, ts, order_id or f"fee-{idx}",
                        product or n.get("type") or "Amazon Fee", 0, 0.0, fee_amt, 0.0,
                        customer, n.get("type") or "Service Fee", "platform_fee", currency,
                        fees_estimated=False,
                        is_completed_sale=False,
                        sku=sku,
                    ))
                continue
        except Exception:
            continue

    return events


def parse_rows(rows: list[dict[str, Any]], source_file: str = "amazon.csv") -> list[dict[str, Any]]:
    try:
        if not rows:
            return []
        fieldnames = list(rows[0].keys())
        fmap = canonicalize_headers(fieldnames, HEADER_ALIASES)
        prio_map = header_priority_map(fieldnames, HEADER_ALIASES)

        if is_date_range_report(fieldnames):
            return _parse_date_range(rows, source_file, fmap, prio_map)

        if not has_known_fields(fmap):
            vals = set(fmap.values())
            if not (vals & {"total_col", "asin", "sku", "gmv", "order_id"}):
                return []

        events: list[dict[str, Any]] = []
        seen_completed_orders: set[str] = set()

        for idx, row in enumerate(rows, 2):
            try:
                norm = _canon_row(row, fmap, prio_map)
                order_id = (norm.get("order_id") or "").strip()
                date_raw = norm.get("date") or ""
                sku = (norm.get("sku") or norm.get("asin") or "").strip()
                product = (norm.get("product") or norm.get("item") or sku or "").strip()
                qty_raw = norm.get("qty") or ""
                from_total_col = False
                if norm.get("gmv"):
                    gmv_raw = norm["gmv"]
                elif norm.get("total_col"):
                    gmv_raw = norm["total_col"]
                    from_total_col = True
                else:
                    gmv_raw = norm.get("amount") or norm.get("gross") or ""
                unit_raw = norm.get("gmv_unit") or norm.get("price") or ""
                fees_raw = norm.get("fees") or ""
                ship_raw = norm.get("shipping") or norm.get("shipping_credits") or ""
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

                rebates_abs = abs(parse_money_signed(norm.get("promotional_rebates"))) + abs(parse_money_signed(norm.get("ship_promotion_discount")))
                if rebates_abs > 0 and gmv_abs > rebates_abs:
                    gmv_abs = round(gmv_abs - rebates_abs, 2)

                tax_abs = parse_money_abs(norm.get("sales_tax") or "") + parse_money_abs(norm.get("shipping_tax") or "")
                if from_total_col and tax_abs > 0 and gmv_abs > tax_abs:
                    gmv_abs = round(gmv_abs - tax_abs, 2)

                refund = is_refund(type_raw, status_raw, qty_raw, gmv_raw, qty)
                fees_abs = parse_money_abs(fees_raw)
                fees_est = False
                if fees_abs == 0:
                    fees_abs = _estimate_fee(gmv_abs)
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
                    fees_estimated=fees_est,
                    is_completed_sale=completed,
                    sku=sku,
                ))
            except Exception:
                continue
        return events
    except Exception:
        return []
