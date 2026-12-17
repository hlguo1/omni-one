"""PayPal connector -> canonical events."""
from __future__ import annotations

import contextlib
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
        is_negative_amount_raw,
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
        is_negative_amount_raw,
        is_refund,
        parse_date,
        parse_money_abs,
        parse_money_signed,
        parse_qty,
    )

CHANNEL = "paypal"
FEE_RATE = 0.0349
FEE_FIXED = 0.49

HEADER_ALIASES: dict[str, str] = {
    "Transaction ID": "order_id",
    "TransactionID": "order_id",
    "Invoice Number": "invoice_id",
    "Invoice ID": "invoice_id",
    "Receipt": "receipt_id",
    "Receipt ID": "receipt_id",
    "Order": "order_id",
    "Order ID": "order_id",
    "PayPal ID": "order_id",
    "Reference Txn ID": "reference_txn_id",
    "Date": "date",
    "Time": "time_col",
    "Timestamp": "date",
    "Order Date": "date",
    "Payment Date": "date",
    "Created": "date",
    "TimeZone": "timezone",
    "Time Zone": "timezone",
    "Item Title": "product",
    "Item": "product",
    "Product": "product",
    "Title": "product",
    "Description": "product",
    "Subject": "subject",
    "Item ID": "sku",
    "SKU": "sku",
    "Listing": "product",
    "Name": "customer",
    "Quantity": "qty",
    "Qty": "qty",
    "Units": "qty",
    "Gross": "gmv",
    "Amount": "gmv",
    "Total": "gmv",
    "Order Total": "gmv",
    "Sales": "gmv",
    "Payment Gross": "gmv",
    "Unit Price": "gmv_unit",
    "Price": "gmv_unit",
    "Fee": "fees",
    "Fees": "fees",
    "PayPal Fee": "fees",
    "Transaction Fee": "fees",
    "Commission": "fees",
    "Net": "net_col",
    "Sales Tax": "sales_tax",
    "Tax": "sales_tax",
    "Taxes": "sales_tax",
    "Tax Amount": "sales_tax",
    "Shipping": "shipping",
    "Postage": "shipping",
    "Delivery": "shipping",
    "Shipping Amount": "shipping",
    "Shipping and Handling Amount": "shipping",
    "From Email": "customer",
    "From Email Address": "customer",
    "To Email": "to_email",
    "To Email Address": "to_email",
    "Buyer": "customer",
    "Customer": "customer",
    "Recipient": "customer",
    "Email": "customer",
    "Status": "status",
    "State": "status",
    "Payment Status": "status",
    "Type": "type",
    "Payment Type": "type",
    "Payment Method": "type",
    "Balance Impact": "balance_impact",
    "Currency": "currency",
}

_SKIP_STATUSES = {"pending", "denied", "failed", "expired", "created", "unclaimed", "held"}
_SKIP_TYPE_TOKENS = (
    "withdrawal",
    "withdraw funds",
    "bank deposit",
    "transfer",
    "currency conversion",
    "hold",
    "reserve",
    "auto-sweep",
    "sweep",
    "settlement",
    "balance adjustment",
)
_REFUND_TYPE_TOKENS = ("refund", "revers", "chargeback", "dispute", "return", "cancel")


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
    out: list[int] = []
    acc = 0
    for i, w in enumerate(weights):
        if i == n - 1:
            part = total_cents - acc
        else:
            part = int(round(total_cents * (max(w, 0.0) / w_sum)))
            acc += part
        out.append(part)
    return [round(c / 100.0, 2) for c in out]


def _canon_row(
    row: dict[str, Any],
    fmap: dict[str, str],
    prio_map: dict[str, int] | None = None,
) -> dict[str, str]:
    return canon_row_by_priority(row, fmap, HEADER_ALIASES, prio_map)


def _should_skip_row(norm: dict[str, str]) -> bool:
    status_low = (norm.get("status") or "").strip().lower()
    if status_low in _SKIP_STATUSES:
        return True
    type_low = (norm.get("type") or "").strip().lower()
    impact_low = (norm.get("balance_impact") or "").strip().lower()
    if impact_low == "memo" and "shopping cart item" not in type_low:
        return True
    if any(tok in type_low for tok in _SKIP_TYPE_TOKENS):
        return True
    # Outgoing vendor/purchase payment with negative Gross and NO refund/reversal status or type
    gmv_raw = norm.get("gmv") or norm.get("amount") or norm.get("total") or ""
    if is_negative_amount_raw(gmv_raw):
        has_ref_tok = any(tok in type_low or tok in status_low for tok in _REFUND_TYPE_TOKENS)
        if not has_ref_tok and (impact_low == "debit" or type_low):
            return True
    return False


def parse_rows(rows: list[dict[str, Any]], source_file: str = "paypal.csv") -> list[dict[str, Any]]:
    try:
        if not rows:
            return []
        fieldnames = list(rows[0].keys())
        fmap = canonicalize_headers(fieldnames, HEADER_ALIASES)
        if not has_known_fields(fmap):
            vals = set(fmap.values())
            if not (vals & {"order_id", "invoice_id", "gmv", "balance_impact"}):
                return []

        prio_map = header_priority_map(fieldnames, HEADER_ALIASES)
        canon_rows: list[tuple[int, dict[str, Any], dict[str, str]]] = []
        cart_children: OrderedDict[str, list[tuple[int, dict[str, Any], dict[str, str]]]] = OrderedDict()

        for idx, row in enumerate(rows, 2):
            n = _canon_row(row, fmap, prio_map)
            type_low = (n.get("type") or "").strip().lower()
            ref_id = (n.get("reference_txn_id") or "").strip()
            if "shopping cart item" in type_low:
                if ref_id:
                    cart_children.setdefault(ref_id, []).append((idx, row, n))
                continue
            canon_rows.append((idx, row, n))

        events: list[dict[str, Any]] = []
        for idx, row, norm in canon_rows:
            try:
                if _should_skip_row(norm):
                    continue

                order_id = (
                    norm.get("order_id")
                    or norm.get("invoice_id")
                    or norm.get("receipt_id")
                    or ""
                ).strip()
                invoice_id = (norm.get("invoice_id") or "").strip()
                ref_txn_id = (norm.get("reference_txn_id") or "").strip()
                date_raw = (norm.get("date") or "").strip()
                time_raw = (norm.get("time_col") or "").strip()
                if date_raw and time_raw and " " not in date_raw and "T" not in date_raw:
                    date_raw = f"{date_raw} {time_raw}"

                product = (
                    norm.get("product")
                    or norm.get("item")
                    or norm.get("subject")
                    or norm.get("sku")
                    or ""
                ).strip()
                sku = (norm.get("sku") or "").strip()
                qty_raw = norm.get("qty") or ""
                gmv_raw = (
                    norm.get("gmv")
                    or norm.get("amount")
                    or norm.get("total")
                    or norm.get("gross")
                    or ""
                )
                unit_raw = norm.get("gmv_unit") or norm.get("price") or ""
                fees_raw = norm.get("fees") or ""
                ship_raw = norm.get("shipping") or ""
                tax_raw = norm.get("sales_tax") or ""
                customer = (norm.get("customer") or norm.get("to_email") or "").strip()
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

                # Classify refunds ONLY by Type, Status, or negative qty — NEVER raw negative Gross alone
                refund = is_refund(
                    type_raw,
                    status_raw,
                    qty_raw,
                    gmv_raw,
                    qty,
                    treat_negative_gmv_as_refund=False,
                )

                fees_abs = parse_money_abs(fees_raw)
                fees_est = False
                if fees_abs == 0 and not (fees_raw.strip()):
                    fees_abs = _estimate_fee(raw_gmv_abs)
                    fees_est = fees_abs > 0

                if refund and is_negative_amount_raw(gmv_raw) and fees_raw.strip():
                    signed_fee = parse_money_signed(fees_raw)
                    # PayPal signed CSV shows fee return as positive (>0) on a negative refund row
                    fees_val = round(-signed_fee, 2)
                else:
                    fees_val = fees_abs

                ship_abs = 0.0 if refund else parse_money_abs(ship_raw)
                row_text = " ".join(str(v or "") for v in row.values())
                currency = detect_currency_code(gmv_raw, fees_raw, ship_raw, currency_raw, row_text)
                ts = parse_date(date_raw)

                # If Shopping Cart Payment has child Shopping Cart Item rows, split into line items without double counting
                children = cart_children.get(order_id, []) if order_id else []
                if children and not refund:
                    weights: list[float] = []
                    for _, _, cn in children:
                        cg = parse_money_abs(cn.get("gmv") or cn.get("gmv_unit") or "")
                        cq = abs(parse_qty(cn.get("qty"), default=1))
                        weights.append(cg if cg > 0 else float(cq))
                    alloc_gmvs = _allocate_cents(gmv_abs, weights)
                    for pos, (c_line, _c_raw, cn) in enumerate(children):
                        c_prod = (cn.get("product") or cn.get("item") or cn.get("sku") or product or f"order:{order_id}").strip()
                        c_sku = (cn.get("sku") or sku or "").strip()
                        c_qty = abs(parse_qty(cn.get("qty"), default=1))
                        extra_c: dict[str, Any] = {}
                        if order_id:
                            extra_c["paypal_txn_id"] = order_id
                        if ref_txn_id:
                            extra_c["reference_txn_id"] = ref_txn_id
                        events.append(build_event(
                            CHANNEL, source_file, c_line, ts, invoice_id or order_id,
                            c_prod, c_qty, alloc_gmvs[pos],
                            fees_val if pos == 0 else 0.0,
                            ship_abs if pos == 0 else 0.0,
                            customer, status_raw or type_raw, "order_gmv", currency,
                            fees_estimated=fees_est if pos == 0 else False,
                            is_completed_sale=(pos == 0),
                            sku=c_sku,
                            extra_meta=extra_c or None,
                        ))
                    continue

                if not product or product.lower() in ("unknown", "none", ""):
                    product = f"order:{order_id or idx}"

                if refund:
                    qty_out = -abs(qty if qty != 0 else 1)
                    gmv_out = -abs(gmv_abs)
                    signal = "order_refund"
                    completed = False
                else:
                    qty_out = abs(qty if qty != 0 else 1)
                    gmv_out = abs(gmv_abs)
                    signal = "order_gmv"
                    completed = True

                extra_row: dict[str, Any] = {}
                if order_id:
                    extra_row["paypal_txn_id"] = order_id
                if ref_txn_id:
                    extra_row["reference_txn_id"] = ref_txn_id

                events.append(build_event(
                    CHANNEL, source_file, idx, ts, invoice_id or order_id,
                    product, qty_out, gmv_out, fees_val, ship_abs,
                    customer, status_raw or type_raw, signal, currency,
                    fees_estimated=fees_est,
                    is_completed_sale=completed,
                    sku=sku,
                    extra_meta=extra_row or None,
                ))
            except Exception:
                continue
        return events
    except Exception:
        return []
