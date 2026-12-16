"""Stripe connector: Stripe charges & itemized balance report export -> canonical events."""
from __future__ import annotations

import contextlib
import re
from typing import Any

try:
    from ._common import (
        build_event,
        canonicalize_headers,
        detect_currency_code,
        has_known_fields,
        is_negative_amount_raw,
        is_refund,
        norm_header,
        parse_date,
        parse_money_abs,
        parse_money_signed,
        parse_qty,
    )
except Exception:
    from omni_one.connectors._common import (  # type: ignore
        build_event,
        canonicalize_headers,
        detect_currency_code,
        has_known_fields,
        is_negative_amount_raw,
        is_refund,
        norm_header,
        parse_date,
        parse_money_abs,
        parse_money_signed,
        parse_qty,
    )

CHANNEL = "stripe"
FEE_RATE = 0.029
FEE_FIXED = 0.30

HEADER_ALIASES: dict[str, str] = {
    "id": "order_id",
    "ID": "order_id",
    "Charge ID": "order_id",
    "ChargeID": "order_id",
    "charge_id": "order_id",
    "Payment ID": "order_id",
    "payment_intent_id": "payment_intent_id",
    "Transaction ID": "order_id",
    "Balance Transaction": "order_id",
    "balance_transaction_id": "order_id",
    "source_id": "source_id",
    "Invoice ID": "invoice_id",
    "invoice_id": "invoice_id",
    "metadata[order_id]": "meta_order_id",
    "metadata.order_id": "meta_order_id",
    "Order": "meta_order_id",
    "Order ID": "meta_order_id",
    "Created (UTC)": "date",
    "created_utc": "date",
    "Created": "date",
    "created": "date",
    "Date": "date",
    "Timestamp": "date",
    "Available On": "available_on",
    "available_on_utc": "available_on",
    "Created At": "date",
    "Description": "product",
    "description": "product",
    "metadata[product]": "meta_product",
    "metadata.product": "meta_product",
    "Product": "product",
    "Item": "product",
    "Title": "product",
    "Statement Descriptor": "statement_descriptor",
    "Listing": "product",
    "SKU": "sku",
    "sku": "sku",
    "metadata[sku]": "sku",
    "metadata.sku": "sku",
    "Quantity": "qty",
    "Qty": "qty",
    "Units": "qty",
    "metadata[qty]": "qty",
    "metadata.qty": "qty",
    "Amount": "gmv",
    "amount": "gmv",
    "Gross": "gmv",
    "gross": "gmv",
    "Total": "gmv",
    "Charge Amount": "gmv",
    "Order Total": "gmv",
    "Sales": "gmv",
    "customer_facing_amount": "customer_facing_amount",
    "customer_facing_currency": "customer_facing_currency",
    "Unit Price": "gmv_unit",
    "Price": "gmv_unit",
    "Fee": "fees",
    "fee": "fees",
    "Fees": "fees",
    "Stripe Fee": "fees",
    "Processing Fee": "fees",
    "Commission": "fees",
    "Net": "net_col",
    "net": "net_col",
    "Shipping": "shipping",
    "Postage": "shipping",
    "Customer": "customer",
    "Customer Email": "customer",
    "customer_email": "customer",
    "Buyer": "customer",
    "Email": "customer",
    "Recipient": "customer",
    "Status": "status",
    "State": "status",
    "Charge Status": "status",
    "Type": "type",
    "type": "type",
    "reporting_category": "reporting_category",
    "Payment Method": "payment_method",
    "Card": "payment_method",
    "Source": "source_col",
    "Currency": "currency",
    "currency": "currency",
    "automatic_payout_id": "automatic_payout_id",
}

_SKIP_CATEGORIES = {
    "payout",
    "payout_reversal",
    "payout_failure",
    "transfer",
    "transfer_reversal",
    "topup",
    "reserve",
    "reserve_transaction",
    "advance",
    "advance_funding",
    "issuing_authorization_hold",
    "issuing_transaction",
    "charge_failure",
    "refund_failure",
}
_FEE_ONLY_CATEGORIES = {"stripe_fee", "tax", "network_cost", "billing_fee"}
_SKIP_STATUSES = {"failed", "canceled", "cancelled", "pending"}

_QTY_PREFIX_RE = re.compile(r"^\s*(\d{1,4})\s*[x×]\s+(.+?)\s*$", re.I)
_QTY_SUFFIX_RE = re.compile(r"^(.+?)\s*\(?\s*(?:qty[:\s]*|x\s*)(\d{1,4})\s*\)?\s*$", re.I)
_ORDER_REF_RE = re.compile(
    r"(?:Order\s*#?\s*|Invoice\s*#?\s*|#|\b)(\d{3}-\d{7}-\d{7}|(?:ORD|INV|E)[-_]?[A-Za-z0-9]{2,}|[0-9]{3,})\b",
    re.I,
)


def _estimate_fee(gmv_abs: float) -> float:
    if gmv_abs <= 0:
        return 0.0
    return round(gmv_abs * FEE_RATE + FEE_FIXED, 2)


def _extract_qty_and_desc(raw_desc: str, explicit_qty_raw: str) -> tuple[int, str]:
    desc = (raw_desc or "").strip()
    if explicit_qty_raw.strip():
        return parse_qty(explicit_qty_raw, default=1), desc
    m = _QTY_PREFIX_RE.match(desc)
    if m:
        q = int(m.group(1))
        if q > 0:
            return q, m.group(2).strip()
    m2 = _QTY_SUFFIX_RE.match(desc)
    if m2:
        q = int(m2.group(2))
        if q > 0:
            return q, m2.group(1).strip()
    return 1, desc


def _extract_order_ref(text: str) -> str:
    if not text:
        return ""
    m = re.search(r"\b(\d{3}-\d{7}-\d{7})\b", text)
    if m:
        return m.group(1)
    m2 = re.search(r"(?:#|Order\s*#?\s*|Invoice\s*#?\s*)([A-Za-z0-9][-_A-Za-z0-9]{2,})", text, re.I)
    if m2:
        return m2.group(1).lstrip("#")
    return ""


def parse_rows(rows: list[dict[str, Any]], source_file: str = "stripe.csv") -> list[dict[str, Any]]:
    try:
        if not rows:
            return []
        fieldnames = list(rows[0].keys())
        fmap = canonicalize_headers(fieldnames, HEADER_ALIASES)
        if not has_known_fields(fmap):
            vals = set(fmap.values())
            if not (vals & {"order_id", "reporting_category", "gmv", "source_id"}):
                return []

        has_fees_col = any(v == "fees" for v in fmap.values())
        events: list[dict[str, Any]] = []

        for idx, row in enumerate(rows, 2):
            try:
                norm: dict[str, str] = {}
                for raw, val in row.items():
                    canon = fmap.get(str(raw), norm_header(str(raw)))
                    s = "" if val is None else str(val).strip()
                    if canon not in norm or not norm[canon]:
                        norm[canon] = s

                rep_cat = (norm.get("reporting_category") or "").strip().lower()
                type_raw = (norm.get("type") or "").strip()
                type_low = type_raw.lower()
                status_raw = (norm.get("status") or "").strip()
                status_low = status_raw.lower()

                cat_or_type = rep_cat or type_low
                if cat_or_type in _SKIP_CATEGORIES or status_low in _SKIP_STATUSES:
                    continue

                btx_id = (norm.get("order_id") or "").strip()
                source_id = (norm.get("source_id") or "").strip()
                invoice_id = (norm.get("invoice_id") or "").strip()
                meta_order_id = (norm.get("meta_order_id") or "").strip()
                date_raw = (norm.get("date") or norm.get("available_on") or "").strip()
                sku = (norm.get("sku") or "").strip()

                raw_desc = (
                    norm.get("meta_product")
                    or norm.get("product")
                    or norm.get("item")
                    or norm.get("statement_descriptor")
                    or ""
                ).strip()
                qty_raw = norm.get("qty") or ""
                qty_extracted, product = _extract_qty_and_desc(raw_desc, qty_raw)

                ref_oid = meta_order_id or invoice_id or _extract_order_ref(raw_desc)
                primary_oid = meta_order_id or invoice_id or btx_id or source_id

                gmv_raw = (norm.get("gmv") or norm.get("amount") or norm.get("total")
                           or norm.get("gross") or "")
                unit_raw = norm.get("gmv_unit") or norm.get("price") or ""
                fees_raw = norm.get("fees") or ""
                net_raw = norm.get("net_col") or ""
                customer = (norm.get("customer") or "").strip()
                currency_raw = norm.get("currency") or ""
                payout_id = (norm.get("automatic_payout_id") or "").strip()

                row_text = " ".join(str(v or "") for v in row.values())
                currency = detect_currency_code(gmv_raw, fees_raw, currency_raw, row_text)
                ts = parse_date(date_raw)

                # Platform / billing fees row in Stripe itemized report (e.g. reporting_category == 'stripe_fee')
                if cat_or_type in _FEE_ONLY_CATEGORIES:
                    signed_net = parse_money_signed(net_raw)
                    signed_gross = parse_money_signed(gmv_raw)
                    signed_fee = parse_money_signed(fees_raw)
                    fee_amt = round(-signed_net, 2) if net_raw.strip() else round(signed_fee - signed_gross, 2)
                    if abs(fee_amt) < 0.005:
                        continue
                    events.append(build_event(
                        CHANNEL, source_file, idx, ts, primary_oid or f"stripe-fee-{idx}",
                        product or rep_cat or "Stripe Platform Fee", 0, 0.0, fee_amt, 0.0,
                        customer, status_raw or cat_or_type, "platform_fee", currency,
                        fees_estimated=False,
                        is_completed_sale=False,
                        sku=sku,
                        extra_meta={
                            k: v for k, v in (
                                ("balance_transaction_id", btx_id),
                                ("automatic_payout_id", payout_id),
                                ("reporting_category", rep_cat),
                            ) if v
                        },
                    ))
                    continue

                gmv_abs = parse_money_abs(gmv_raw)
                if gmv_abs == 0 and unit_raw:
                    with contextlib.suppress(Exception):
                        gmv_abs = round(parse_money_abs(unit_raw) * abs(qty_extracted), 2)
                if gmv_abs < 0.005:
                    continue

                # Refund / dispute detection via reporting_category, type, status, or negative gross
                refund = is_refund(rep_cat or type_raw, status_raw, qty_raw, gmv_raw, qty_extracted)

                fees_est = False
                if fees_raw.strip():
                    if refund and is_negative_amount_raw(gmv_raw) and parse_money_signed(fees_raw) < 0:
                        fees_val = round(parse_money_signed(fees_raw), 2)
                    else:
                        fees_val = parse_money_abs(fees_raw)
                elif has_fees_col and refund:
                    fees_val = 0.0
                else:
                    fees_val = _estimate_fee(gmv_abs)
                    fees_est = fees_val > 0

                ship_abs = 0.0
                if norm.get("shipping") and any(
                    k.strip().lower() in ("shipping", "postage", "delivery") for k in fieldnames
                ):
                    ship_abs = parse_money_abs(norm.get("shipping") or "")

                if not product or product.lower() in ("unknown", "none", ""):
                    product = sku or f"order:{primary_oid or idx}"

                if refund:
                    qty_out = -abs(qty_extracted if qty_extracted != 0 else 1)
                    gmv_out = -abs(gmv_abs)
                    signal = "order_refund"
                    completed = False
                else:
                    qty_out = abs(qty_extracted if qty_extracted != 0 else 1)
                    gmv_out = abs(gmv_abs)
                    signal = "order_gmv"
                    completed = True

                extra: dict[str, Any] = {}
                if btx_id:
                    extra["balance_transaction_id"] = btx_id
                if source_id:
                    extra["source_id"] = source_id
                if payout_id:
                    extra["automatic_payout_id"] = payout_id
                if rep_cat:
                    extra["reporting_category"] = rep_cat
                if ref_oid:
                    extra["referenced_order_id"] = ref_oid

                events.append(build_event(
                    CHANNEL, source_file, idx, ts, primary_oid,
                    product, qty_out, gmv_out, fees_val, ship_abs,
                    customer, status_raw or cat_or_type, signal, currency,
                    fees_estimated=fees_est,
                    is_completed_sale=completed,
                    sku=sku,
                    extra_meta=extra or None,
                ))
            except Exception:
                continue
        return events
    except Exception:
        return []
