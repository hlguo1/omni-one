"""Etsy connector: Etsy sales/settlement & orders+items exports -> canonical events."""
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
        read_csv_rows_with_lines,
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
        read_csv_rows_with_lines,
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
    "Date Shipped": "date_shipped",
    "Date Posted": "date_posted",
    "Item Name": "product",
    "Listing Title": "product",
    "Listing": "product",
    "Product": "product",
    "Title": "product",
    "Description": "product",
    "Item": "product",
    "Listing ID": "listing_id",
    "Listings Type": "listings_type",
    "Listing Type": "listings_type",
    "Order Type": "order_type",
    "Number of Items": "number_of_items",
    "SKU": "sku",
    "Transaction ID": "transaction_id",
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
    "Tax": "sales_tax",
    "Taxes": "sales_tax",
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
    "InPerson Discount": "inperson_discount",
    "InPerson Location": "inperson_location",
    "VAT Paid by Buyer": "vat_paid",
    "Coupon Code": "coupon_code",
    "Coupon Details": "coupon_details",
    "Buyer": "customer",
    "Full Name": "customer",
    "Ship Name": "customer",
    "Customer": "customer",
    "Recipient": "customer",
    "Buyer Name": "customer",
    "Buyer User ID": "buyer_user_id",
    "First Name": "first_name",
    "Last Name": "last_name",
    "Street 1": "street_1",
    "Street 2": "street_2",
    "Delivery City": "delivery_city",
    "Delivery State": "delivery_state",
    "Delivery Zipcode": "delivery_zipcode",
    "Delivery Country": "delivery_country",
    "Ship Address1": "ship_address1",
    "Ship Address2": "ship_address2",
    "Ship City": "ship_city",
    "Ship State": "ship_state",
    "Ship Zipcode": "ship_zipcode",
    "Ship Country": "ship_country",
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
    has_id = bool(low & {"order id", "receipt", "receipt id"})
    has_orders_cols = bool(low & {
        "card processing fees", "order value", "adjusted order total",
        "order net", "adjusted net order amount", "number of items", "order total",
    })
    has_items_only_cols = bool(low & {
        "item name", "listing title", "item total", "listing id", "listings type",
    })
    return has_id and has_orders_cols and not has_items_only_cols


def is_etsy_items_headers(fieldnames: list[str]) -> bool:
    """Return True if headers look like EtsySoldOrderItems line-item export."""
    low = {str(h).strip().lower() for h in (fieldnames or [])}
    has_id = bool(low & {"order id", "receipt", "receipt id"})
    has_item_name = "item name" in low or "listing title" in low
    has_item_meta = bool(low & {
        "item total", "listing id", "transaction id", "variations",
        "order shipping", "order sales tax", "listings type", "date shipped", "price",
    })
    has_orders_cols = bool(low & {
        "card processing fees", "order value", "adjusted order total",
        "order net", "adjusted net order amount", "number of items",
    })
    return has_id and has_item_name and has_item_meta and not has_orders_cols


def _canon_row(
    row: dict[str, Any],
    fmap: dict[str, str],
    prio_map: dict[str, int] | None = None,
) -> dict[str, str]:
    return canon_row_by_priority(row, fmap, HEADER_ALIASES, prio_map)


def _pick(norm: dict[str, str], keys: tuple[str, ...]) -> str:
    for k in keys:
        v = (norm.get(k) or "").strip()
        if v:
            return v
    return ""


def _parse_group(
    order_id: str,
    group_rows: list[tuple[str, int, dict[str, Any], dict[str, str]]],
    *,
    legacy_price_is_row_gmv: bool,
    override_order: tuple[str, int, dict[str, Any], dict[str, str]] | None = None,
) -> list[dict[str, Any]]:
    """Build canonical event(s) for one Etsy order_id (paired or standalone) with exact per-row file:line citations."""
    ord_src, _ord_line, ord_raw, ord_norm = override_order if override_order is not None else group_rows[0]

    date_raw = _pick(ord_norm, ("date",))
    if not date_raw:
        for _, _, _, n in group_rows:
            date_raw = _pick(n, ("date",))
            if date_raw:
                break

    customer = _pick(ord_norm, ("customer", "buyer_user_id"))
    if not customer:
        for _, _, _, n in group_rows:
            customer = _pick(n, ("customer", "buyer_user_id"))
            if customer:
                break

    status_raw = _pick(ord_norm, ("status",))
    if not status_raw:
        for _, _, _, n in group_rows:
            status_raw = _pick(n, ("status",))
            if status_raw:
                break
    type_raw = _pick(ord_norm, ("type",))
    currency_raw = _pick(ord_norm, ("currency",)) or _pick(group_rows[0][3], ("currency",))

    status_low = status_raw.strip().lower()
    if status_low in _PENDING_STATUSES:
        return []

    adj_tot_raw = (ord_norm.get("adjusted_order_total") or "").strip()
    ord_tot_raw = _pick(ord_norm, ("order_total", "total", "gross", "sales", "amount"))
    ord_val_raw = _pick(ord_norm, ("order_value",))
    item_tot_first_raw = _pick(ord_norm, ("item_total",))

    if (
        override_order is not None
        and adj_tot_raw
        and parse_money_abs(adj_tot_raw) < 0.005
        and any(tok in status_low for tok in _CANCEL_STATUS_TOKENS)
    ):
        return []

    # Extract line items carrying each row's exact (source_file, phys_line_no)
    line_items: list[dict[str, Any]] = []
    for row_src, line_no, raw_row, n in group_rows:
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
            "source_file": row_src,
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

    # Authoritative shipping (strictly NOT Shipping Discount)
    ship_raw = _pick(ord_norm, ("shipping",))
    if not ship_raw:
        for _, _, _, n in group_rows:
            ship_raw = _pick(n, ("shipping",))
            if ship_raw:
                break
    ship_abs = parse_money_abs(ship_raw)

    # Authoritative sales tax
    tax_raw = _pick(ord_norm, ("sales_tax",))
    if not tax_raw:
        for _, _, _, n in group_rows:
            tax_raw = _pick(n, ("sales_tax",))
            if tax_raw:
                break
    tax_abs = parse_money_abs(tax_raw)

    # Authoritative order GMV (excluding sales tax when sourced from tax-inclusive order total)
    order_gmv_abs = 0.0
    gmv_is_tax_inclusive = False
    if adj_tot_raw and parse_money_abs(adj_tot_raw) >= 0.005:
        order_gmv_abs = parse_money_abs(adj_tot_raw)
        gmv_is_tax_inclusive = True
    elif ord_tot_raw and parse_money_abs(ord_tot_raw) >= 0.005:
        order_gmv_abs = parse_money_abs(ord_tot_raw)
        gmv_is_tax_inclusive = True
    elif ord_val_raw and parse_money_abs(ord_val_raw) >= 0.005:
        disc_abs = parse_money_abs(ord_norm.get("discount_amount") or "")
        order_gmv_abs = round(max(parse_money_abs(ord_val_raw) - disc_abs, 0.0) + ship_abs, 2)
    elif item_tot_first_raw and len(line_items) == 1:
        order_gmv_abs = parse_money_abs(item_tot_first_raw)
    if order_gmv_abs < 0.005:
        order_gmv_abs = round(sum(li["line_val"] for li in line_items), 2)
    if order_gmv_abs < 0.005:
        return []

    raw_gmv_for_fees = order_gmv_abs
    if gmv_is_tax_inclusive and tax_abs >= 0.005 and order_gmv_abs > tax_abs:
        order_gmv_abs = round(order_gmv_abs - tax_abs, 2)

    gmv_indicator_raw = adj_tot_raw or ord_tot_raw or ord_val_raw or line_items[0]["item_gmv_raw"]
    refund_flag = is_refund(type_raw, status_raw, line_items[0]["qty_raw"], gmv_indicator_raw, line_items[0]["qty"])
    if not refund_flag and any(tok in status_low for tok in _CANCEL_STATUS_TOKENS):
        refund_flag = True

    fees_raw = _pick(ord_norm, ("adjusted_fees", "fees"))
    if not fees_raw:
        for _, _, _, n in group_rows:
            fees_raw = _pick(n, ("adjusted_fees", "fees"))
            if fees_raw:
                break
    fees_abs = parse_money_abs(fees_raw)
    fees_est = False
    if fees_abs == 0:
        fees_abs = _estimate_fee(raw_gmv_for_fees)
        fees_est = fees_abs > 0

    all_text = " ".join(str(v or "") for _, _, raw_r, _ in group_rows for v in raw_r.values())
    if override_order is not None:
        all_text += " " + " ".join(str(v or "") for v in ord_raw.values())
    currency = detect_currency_code(ord_tot_raw or ord_val_raw, fees_raw, ship_raw, currency_raw, all_text)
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
            ship_out = 0.0
        else:
            qty_out = q_abs
            gmv_out = line_gmvs[pos]
            signal = "order_gmv"
            completed = (pos == 0)
            ship_out = ship_abs if pos == 0 else 0.0
        events.append(build_event(
            CHANNEL, li["source_file"], li["line_no"], ts, order_id,
            li["product"], qty_out, gmv_out,
            fees_abs if pos == 0 else 0.0,
            ship_out,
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

    ord_fns = list(orders_rows[0].keys())
    itm_fns = list(items_rows[0].keys())
    ord_fmap = canonicalize_headers(ord_fns, HEADER_ALIASES)
    itm_fmap = canonicalize_headers(itm_fns, HEADER_ALIASES)
    ord_prio = header_priority_map(ord_fns, HEADER_ALIASES)
    itm_prio = header_priority_map(itm_fns, HEADER_ALIASES)
    legacy_itm = _is_legacy_settlement_schema(itm_fns)

    items_by_oid: OrderedDict[str, list[tuple[str, int, dict[str, Any], dict[str, str]]]] = OrderedDict()
    for idx, row in enumerate(items_rows, 2):
        n = _canon_row(row, itm_fmap, itm_prio)
        oid = (n.get("order_id") or "").strip()
        key = oid or f"item_row_{idx}"
        items_by_oid.setdefault(key, []).append((items_file, idx, row, n))

    events: list[dict[str, Any]] = []
    consumed_oids: set[str] = set()

    for idx, row in enumerate(orders_rows, 2):
        n = _canon_row(row, ord_fmap, ord_prio)
        oid = (n.get("order_id") or "").strip()
        ord_tuple = (orders_file, idx, row, n)
        if oid and oid in items_by_oid:
            consumed_oids.add(oid)
            events.extend(_parse_group(
                oid, items_by_oid[oid],
                legacy_price_is_row_gmv=legacy_itm,
                override_order=ord_tuple,
            ))
        else:
            events.extend(_parse_group(
                oid, [ord_tuple],
                legacy_price_is_row_gmv=False,
                override_order=ord_tuple,
            ))

    for key, grp in items_by_oid.items():
        if key in consumed_oids:
            continue
        oid = (grp[0][3].get("order_id") or "").strip()
        events.extend(_parse_group(
            oid, grp,
            legacy_price_is_row_gmv=legacy_itm,
        ))
    return events


def parse_orders_and_items_files(
    orders_paths: list[Any],
    items_paths: list[Any],
    folder: Any = None,
) -> list[dict[str, Any]]:
    """Join multi-file EtsySoldOrders + EtsySoldOrderItems with physical line numbers and overlap dedup."""
    from pathlib import Path

    base = Path(str(folder)) if folder is not None else None

    def _rel_name(p_obj: Path) -> str:
        if base is not None:
            try:
                return p_obj.name if p_obj.parent == base else p_obj.relative_to(base).as_posix()
            except Exception:
                return p_obj.name
        return p_obj.name

    # Collect & deduplicate order records across overlapping Etsy order exports by order_id
    orders_by_oid: OrderedDict[str, tuple[str, int, dict[str, Any], dict[str, str]]] = OrderedDict()
    unkeyed_orders: list[tuple[str, int, dict[str, Any], dict[str, str]]] = []
    for raw_p in orders_paths or []:
        p = Path(str(raw_p))
        fns, line_rows = read_csv_rows_with_lines(p)
        if not fns or not line_rows:
            continue
        fmap = canonicalize_headers(fns, HEADER_ALIASES)
        prio = header_priority_map(fns, HEADER_ALIASES)
        src_label = _rel_name(p)
        for phys_ln, row in line_rows:
            n = _canon_row(row, fmap, prio)
            oid = (n.get("order_id") or "").strip()
            entry = (src_label, phys_ln, row, n)
            if oid:
                if oid not in orders_by_oid:
                    orders_by_oid[oid] = entry
                else:
                    # Prefer canceled/refunded or adjusted snapshot when two overlapping exports differ
                    _, _, _, prev_n = orders_by_oid[oid]
                    prev_adj = (prev_n.get("adjusted_order_total") or "").strip()
                    cur_adj = (n.get("adjusted_order_total") or "").strip()
                    if cur_adj and not prev_adj:
                        orders_by_oid[oid] = entry
            else:
                unkeyed_orders.append(entry)

    # Collect & deduplicate item records across DIFFERENT item exports (preserving multi-line items within one file)
    items_by_oid: OrderedDict[str, list[tuple[str, int, dict[str, Any], dict[str, str]]]] = OrderedDict()
    seen_item_sigs: set[tuple[str, ...]] = set()
    legacy_itm = False
    for raw_p in items_paths or []:
        p = Path(str(raw_p))
        fns, line_rows = read_csv_rows_with_lines(p)
        if not fns or not line_rows:
            continue
        if _is_legacy_settlement_schema(fns):
            legacy_itm = True
        fmap = canonicalize_headers(fns, HEADER_ALIASES)
        prio = header_priority_map(fns, HEADER_ALIASES)
        src_label = _rel_name(p)
        file_item_sigs: list[tuple[str, ...]] = []
        for phys_ln, row in line_rows:
            n = _canon_row(row, fmap, prio)
            oid = (n.get("order_id") or "").strip()
            txn_id = (n.get("transaction_id") or "").strip()
            if oid and txn_id:
                sig: tuple[str, ...] = ("txn", oid, txn_id)
            elif oid:
                prod_k = (n.get("listing_id") or n.get("sku") or n.get("product") or "").strip().lower()
                sig = (
                    "item",
                    oid,
                    prod_k,
                    (n.get("qty") or "").strip(),
                    (n.get("item_total") or n.get("gmv_unit") or "").strip(),
                )
            else:
                sig = ("anon", src_label, str(phys_ln))
            if oid and sig in seen_item_sigs:
                continue
            file_item_sigs.append(sig)
            key = oid or f"item_row_{src_label}_{phys_ln}"
            items_by_oid.setdefault(key, []).append((src_label, phys_ln, row, n))
        seen_item_sigs.update(file_item_sigs)

    events: list[dict[str, Any]] = []
    consumed_oids: set[str] = set()
    all_order_entries = list(orders_by_oid.values()) + unkeyed_orders

    for ord_tuple in all_order_entries:
        oid = (ord_tuple[3].get("order_id") or "").strip()
        if oid and oid in items_by_oid:
            consumed_oids.add(oid)
            events.extend(_parse_group(
                oid,
                items_by_oid[oid],
                legacy_price_is_row_gmv=legacy_itm,
                override_order=ord_tuple,
            ))
        else:
            events.extend(_parse_group(
                oid,
                [ord_tuple],
                legacy_price_is_row_gmv=False,
                override_order=ord_tuple,
            ))

    for key, grp in items_by_oid.items():
        if key in consumed_oids:
            continue
        oid = (grp[0][3].get("order_id") or "").strip()
        events.extend(_parse_group(
            oid,
            grp,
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

        prio_map = header_priority_map(fieldnames, HEADER_ALIASES)
        legacy_mode = _is_legacy_settlement_schema(fieldnames)

        groups: OrderedDict[str, list[tuple[str, int, dict[str, Any], dict[str, str]]]] = OrderedDict()
        for idx, row in enumerate(rows, 2):
            n = _canon_row(row, fmap, prio_map)
            oid = (n.get("order_id") or "").strip()
            key = f"id:{oid}" if oid else f"row:{idx}"
            groups.setdefault(key, []).append((source_file, idx, row, n))

        events: list[dict[str, Any]] = []
        for _, grp in groups.items():
            try:
                oid = (grp[0][3].get("order_id") or "").strip()
                events.extend(_parse_group(
                    oid, grp,
                    legacy_price_is_row_gmv=legacy_mode,
                ))
            except Exception:
                continue
        return events
    except Exception:
        return []
