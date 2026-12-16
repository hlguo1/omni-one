"""Etsy connector: Etsy sales/settlement & orders+items exports -> canonical events."""
from __future__ import annotations

from collections import OrderedDict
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

CHANNEL = "etsy"
FEE_RATE = 0.065
FEE_FIXED = 0.20

HEADER_ALIASES: dict[str, str] = {
    "Order ID": "order_id",
    "OrderID": "order_id",
    "Receipt": "order_id",
    "Receipt ID": "order_id",
    "Sale ID": "order_id",
    "Order Number": "order_id",
    "Order": "order_id",
    "Sale Date": "date",
    "Order Date": "date",
    "Date Paid": "date",
    "Date": "date",
    "Created": "date",
    "Timestamp": "date",
    "Deposit Date": "date",
    "Item Name": "product",
    "Listing Title": "product",
    "Listing": "product",
    "Product": "product",
    "Title": "product",
    "Description": "product",
    "Item": "product",
    "Listing ID": "listing_id",
    "SKU": "sku",
    "Quantity": "qty",
    "Qty": "qty",
    "Units": "qty",
    "Item Total": "item_total",
    "Order Total": "order_total",
    "Adjusted Order Total": "adjusted_order_total",
    "Order Value": "order_value",
    "Order Net": "order_net",
    "Adjusted Net Order Amount": "adjusted_order_net",
    "Sales Tax": "sales_tax",
    "Order Sales Tax": "sales_tax",
    "Gross": "gross",
    "Sales": "sales",
    "Total": "total",
    "Amount": "amount",
    "Price": "gmv_unit",
    "Item Price": "gmv_unit",
    "Unit Price": "gmv_unit",
    "Card Processing Fees": "fees",
    "Adjusted Card Processing Fees": "adjusted_fees",
    "Etsy Fee": "fees",
    "Transaction Fee": "fees",
    "Fees": "fees",
    "Fee": "fees",
    "Commission": "fees",
    "Processing Fee": "fees",
    "Shipping": "shipping",
    "Order Shipping": "shipping",
    "Postage": "shipping",
    "Delivery": "shipping",
    "Shipping Discount": "shipping_discount",
    "Discount Amount": "discount_amount",
    "Coupon Code": "coupon_code",
    "Coupon Details": "coupon_details",
    "Buyer": "customer",
    "Full Name": "customer",
    "Ship Name": "customer",
    "Customer": "customer",
    "Recipient": "customer",
    "Buyer Name": "customer",
    "Buyer User ID": "buyer_user_id",
    "Payment Method": "payment_method",
    "Payment Type": "payment_method",
    "Actions": "status",
    "Status": "status",
    "State": "status",
    "Type": "type",
    "Currency": "currency",
    "Variations": "variations",
}

_PENDING_STATUSES = {"pending", "unpaid", "open", "authorized"}
_CANCEL_STATUS_TOKENS = ("cancel", "refund", "return", "void", "revers")


def _estimate_fee(gmv_abs: float) -> float:
    if gmv_abs <= 0:
        return 0.0
    return round(gmv_abs * FEE_RATE + FEE_FIXED, 2)


def _allocate_cents(total_amount: float, weights: list[float]) -> list[float]:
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
    out_cents: list[int] = []
    allocated = 0
    for i, w in enumerate(weights):
        if i == n - 1:
            part = total_cents - allocated
        else:
            part = int(round(total_cents * (max(w, 0.0) / w_sum)))
            allocated += part
        out_cents.append(part)
    return [round(c / 100.0, 2) for c in out_cents]


def _is_legacy_settlement_schema(fieldnames: list[str]) -> bool:
    """Detect golden legacy `order_id,order_date,product,qty,price,fees,shipping,buyer` CSV where `price` is row GMV."""
    low = {str(h).strip().lower() for h in (fieldnames or [])}
    real_tokens = {
        "item total", "order total", "order value", "adjusted order total",
        "gross", "total", "amount", "sale date", "listing id",
        "transaction id", "card processing fees", "item price",
    }
    return "price" in low and not bool(low & real_tokens)


def is_etsy_orders_headers(fieldnames: list[str]) -> bool:
    """Return True if headers look like EtsySoldOrders export (not EtsySoldOrderItems)."""
    low = {str(h).strip().lower() for h in (fieldnames or [])}
    has_id = "order id" in low or "receipt" in low or "receipt id" in low
    has_orders_cols = bool(low & {
        "card processing fees", "order value", "adjusted order total",
        "order net", "adjusted net order amount", "number of items",
    })
    has_items_only_cols = "listing id" in low and ("item name" in low or "listing title" in low)
    return has_id and has_orders_cols and not has_items_only_cols


def is_etsy_items_headers(fieldnames: list[str]) -> bool:
    """Return True if headers look like EtsySoldOrderItems line-item export."""
    low = {str(h).strip().lower() for h in (fieldnames or [])}
    has_id = "order id" in low or "receipt" in low or "receipt id" in low
    has_item_name = "item name" in low or "listing title" in low
    has_item_meta = bool(low & {"listing id", "transaction id", "variations", "order shipping", "order sales tax"})
    has_orders_cols = bool(low & {"card processing fees", "order value", "adjusted order total"})
    return has_id and has_item_name and has_item_meta and not has_orders_cols


def _canon_row(row: dict[str, Any], fmap: dict[str, str]) -> dict[str, str]:
    norm: dict[str, str] = {}
    for raw, val in row.items():
        canon = fmap.get(str(raw), norm_header(str(raw)))
        s = "" if val is None else str(val).strip()
        if canon not in norm or not norm[canon]:
            norm[canon] = s
    return norm


def _pick(norm: dict[str, str], keys: tuple[str, ...]) -> str:
    for k in keys:
        v = (norm.get(k) or "").strip()
        if v:
            return v
    return ""


def _parse_group(
    order_id: str,
    group_rows: list[tuple[int, dict[str, Any], dict[str, str]]],
    *,
    source_file: str,
    legacy_price_is_row_gmv: bool,
    override_order: tuple[int, dict[str, Any], dict[str, str]] | None = None,
) -> list[dict[str, Any]]:
    """Build canonical event(s) for one Etsy order_id (paired or standalone)."""
    ord_line, ord_raw, ord_norm = override_order if override_order is not None else group_rows[0]

    date_raw = _pick(ord_norm, ("date",))
    if not date_raw:
        for _, _, n in group_rows:
            date_raw = _pick(n, ("date",))
            if date_raw:
                break

    customer = _pick(ord_norm, ("customer", "buyer_user_id"))
    if not customer:
        for _, _, n in group_rows:
            customer = _pick(n, ("customer", "buyer_user_id"))
            if customer:
                break

    status_raw = _pick(ord_norm, ("status",))
    if not status_raw:
        for _, _, n in group_rows:
            status_raw = _pick(n, ("status",))
            if status_raw:
                break
    type_raw = _pick(ord_norm, ("type",))
    currency_raw = _pick(ord_norm, ("currency",)) or _pick(group_rows[0][2], ("currency",))

    status_low = status_raw.strip().lower()
    if status_low in _PENDING_STATUSES:
        return []

    # Check Adjusted Order Total for canceled/fully-refunded Etsy orders (where Adjusted Order Total == 0.00)
    adj_tot_raw = (ord_norm.get("adjusted_order_total") or "").strip()
    ord_tot_raw = _pick(ord_norm, ("order_total", "order_value", "total", "gross", "sales", "amount"))
    item_tot_first_raw = _pick(ord_norm, ("item_total",))

    if (
        override_order is not None
        and adj_tot_raw
        and parse_money_abs(adj_tot_raw) < 0.005
        and any(tok in status_low for tok in _CANCEL_STATUS_TOKENS)
    ):
        return []

    # Extract line items (either from group_rows when items exist, or single order summary)
    line_items: list[dict[str, Any]] = []
    for line_no, raw_row, n in group_rows:
        product = _pick(n, ("product", "item", "sku", "listing_id"))
        sku = (n.get("sku") or "").strip()
        if not product or product.lower() in ("unknown", "none", ""):
            product = sku or f"order:{order_id or line_no}"
        qty_raw = n.get("qty") or ""
        qty = parse_qty(qty_raw, default=1)
        item_total_raw = _pick(n, ("item_total", "total", "gross", "sales", "amount"))
        unit_raw = _pick(n, ("gmv_unit", "price"))
        if legacy_price_is_row_gmv and not item_total_raw and unit_raw:
            line_val = parse_money_abs(unit_raw)
        elif item_total_raw:
            line_val = parse_money_abs(item_total_raw)
        elif unit_raw:
            line_val = round(parse_money_abs(unit_raw) * abs(qty if qty != 0 else 1), 2)
        else:
            line_val = 0.0
        line_items.append({
            "line_no": line_no,
            "raw_row": raw_row,
            "norm": n,
            "product": product,
            "sku": sku,
            "qty": qty,
            "qty_raw": qty_raw,
            "line_val": line_val,
            "item_gmv_raw": item_total_raw or unit_raw,
        })

    # Authoritative order GMV
    order_gmv_abs = 0.0
    if adj_tot_raw and parse_money_abs(adj_tot_raw) >= 0.005:
        order_gmv_abs = parse_money_abs(adj_tot_raw)
    elif ord_tot_raw and parse_money_abs(ord_tot_raw) >= 0.005:
        order_gmv_abs = parse_money_abs(ord_tot_raw)
    elif item_tot_first_raw and len(line_items) == 1:
        order_gmv_abs = parse_money_abs(item_tot_first_raw)
    if order_gmv_abs < 0.005:
        order_gmv_abs = round(sum(li["line_val"] for li in line_items), 2)
    if order_gmv_abs < 0.005:
        return []

    # Check cancellation / refund
    gmv_indicator_raw = adj_tot_raw or ord_tot_raw or line_items[0]["item_gmv_raw"]
    refund_flag = is_refund(type_raw, status_raw, line_items[0]["qty_raw"], gmv_indicator_raw, line_items[0]["qty"])
    # For EtsySoldOrders Canceled with empty Adjusted Order Total, do not book phantom positive GMV
    if not refund_flag and any(tok in status_low for tok in _CANCEL_STATUS_TOKENS):
        refund_flag = True

    # Authoritative shipping (strictly NOT Shipping Discount)
    ship_raw = _pick(ord_norm, ("shipping",))
    if not ship_raw:
        for _, _, n in group_rows:
            ship_raw = _pick(n, ("shipping",))
            if ship_raw:
                break
    ship_abs = parse_money_abs(ship_raw)

    # Authoritative fees (Card Processing Fees / Adjusted Card Processing Fees / Transaction Fee)
    fees_raw = _pick(ord_norm, ("adjusted_fees", "fees"))
    if not fees_raw:
        for _, _, n in group_rows:
            fees_raw = _pick(n, ("adjusted_fees", "fees"))
            if fees_raw:
                break
    fees_abs = parse_money_abs(fees_raw)
    fees_est = False
    if fees_abs == 0:
        fees_abs = _estimate_fee(order_gmv_abs)
        fees_est = fees_abs > 0

    all_text = " ".join(str(v or "") for _, raw_r, _ in group_rows for v in raw_r.values())
    if override_order is not None:
        all_text += " " + " ".join(str(v or "") for v in ord_raw.values())
    currency = detect_currency_code(ord_tot_raw, fees_raw, ship_raw, currency_raw, all_text)
    ts = parse_date(date_raw)

    weights = [li["line_val"] for li in line_items]
    line_gmvs = _allocate_cents(order_gmv_abs, weights)

    events: list[dict[str, Any]] = []
    for pos, li in enumerate(line_items):
        q_abs = abs(li["qty"] if li["qty"] != 0 else 1)
        if refund_flag:
            qty_out = -q_abs
            gmv_out = -line_gmvs[pos]
            signal = "order_refund"
            completed = False
        else:
            qty_out = q_abs
            gmv_out = line_gmvs[pos]
            signal = "order_gmv"
            completed = (pos == 0)
        events.append(build_event(
            CHANNEL, source_file, li["line_no"], ts, order_id,
            li["product"], qty_out, gmv_out,
            fees_abs if pos == 0 else 0.0,
            ship_abs if pos == 0 else 0.0,
            customer, status_raw, signal, currency,
            fees_estimated=fees_est if pos == 0 else False,
            is_completed_sale=completed,
            sku=li["sku"],
        ))
    return events


def parse_orders_and_items(
    orders_rows: list[dict[str, Any]],
    items_rows: list[dict[str, Any]],
    orders_file: str = "etsy_orders.csv",
    items_file: str = "etsy_items.csv",
) -> list[dict[str, Any]]:
    """Join EtsySoldOrders (authoritative totals/fees) with EtsySoldOrderItems (line items) by Order ID."""
    if not orders_rows:
        return parse_rows(items_rows, source_file=items_file)
    if not items_rows:
        return parse_rows(orders_rows, source_file=orders_file)

    ord_fmap = canonicalize_headers(list(orders_rows[0].keys()), HEADER_ALIASES)
    itm_fmap = canonicalize_headers(list(items_rows[0].keys()), HEADER_ALIASES)
    legacy_itm = _is_legacy_settlement_schema(list(items_rows[0].keys()))

    items_by_oid: OrderedDict[str, list[tuple[int, dict[str, Any], dict[str, str]]]] = OrderedDict()
    for idx, row in enumerate(items_rows, 2):
        n = _canon_row(row, itm_fmap)
        oid = (n.get("order_id") or "").strip()
        key = oid or f"item_row_{idx}"
        items_by_oid.setdefault(key, []).append((idx, row, n))

    events: list[dict[str, Any]] = []
    consumed_oids: set[str] = set()

    for idx, row in enumerate(orders_rows, 2):
        n = _canon_row(row, ord_fmap)
        oid = (n.get("order_id") or "").strip()
        ord_tuple = (idx, row, n)
        if oid and oid in items_by_oid:
            consumed_oids.add(oid)
            events.extend(_parse_group(
                oid, items_by_oid[oid],
                source_file=orders_file,
                legacy_price_is_row_gmv=legacy_itm,
                override_order=ord_tuple,
            ))
        else:
            events.extend(_parse_group(
                oid, [ord_tuple],
                source_file=orders_file,
                legacy_price_is_row_gmv=False,
                override_order=ord_tuple,
            ))

    # Any orphan items not present in orders file are parsed grouped by Order ID
    for key, grp in items_by_oid.items():
        if key in consumed_oids:
            continue
        oid = (grp[0][2].get("order_id") or "").strip()
        events.extend(_parse_group(
            oid, grp,
            source_file=items_file,
            legacy_price_is_row_gmv=legacy_itm,
        ))
    return events


def parse_rows(rows: list[dict[str, Any]], source_file: str = "etsy.csv") -> list[dict[str, Any]]:
    try:
        if not rows:
            return []
        fieldnames = list(rows[0].keys())
        fmap = canonicalize_headers(fieldnames, HEADER_ALIASES)
        if not has_known_fields(fmap):
            vals = set(fmap.values())
            if not (vals & {"item_total", "order_total", "order_value", "gmv_unit", "order_id"}):
                return []

        legacy_mode = _is_legacy_settlement_schema(fieldnames)

        groups: OrderedDict[str, list[tuple[int, dict[str, Any], dict[str, str]]]] = OrderedDict()
        for idx, row in enumerate(rows, 2):
            n = _canon_row(row, fmap)
            oid = (n.get("order_id") or "").strip()
            key = f"id:{oid}" if oid else f"row:{idx}"
            groups.setdefault(key, []).append((idx, row, n))

        events: list[dict[str, Any]] = []
        for _, grp in groups.items():
            try:
                oid = (grp[0][2].get("order_id") or "").strip()
                events.extend(_parse_group(
                    oid, grp,
                    source_file=source_file,
                    legacy_price_is_row_gmv=legacy_mode,
                ))
            except Exception:
                continue
        return events
    except Exception:
        return []
