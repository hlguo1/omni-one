"""Stripe connector: Stripe charges & itemized balance report export -> canonical events."""
from __future__ import annotations

import contextlib
import json
import re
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
    "payment_metadata[order_id]": "meta_order_id",
    "payment_metadata[order]": "meta_order_id",
    "payment_metadata[order_number]": "meta_order_id",
    "charge_metadata[order_id]": "meta_order_id",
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
    "payment_metadata[product]": "meta_product",
    "payment_metadata[product_name]": "meta_product",
    "payment_metadata[item]": "meta_product",
    "payment_metadata[item_name]": "meta_product",
    "payment_metadata[title]": "meta_product",
    "charge_metadata[product]": "meta_product",
    "metadata[product]": "meta_product",
    "metadata.product": "meta_product",
    "Description": "product",
    "description": "product",
    "Product": "product",
    "Item": "product",
    "Title": "product",
    "Statement Descriptor": "statement_descriptor",
    "Listing": "product",
    "payment_metadata[sku]": "sku",
    "payment_metadata[item_sku]": "sku",
    "payment_metadata[product_sku]": "sku",
    "charge_metadata[sku]": "sku",
    "SKU": "sku",
    "sku": "sku",
    "metadata[sku]": "sku",
    "metadata.sku": "sku",
    "payment_metadata[qty]": "qty",
    "payment_metadata[quantity]": "qty",
    "payment_metadata[units]": "qty",
    "charge_metadata[qty]": "qty",
    "charge_metadata[quantity]": "qty",
    "Quantity": "qty",
    "Qty": "qty",
    "Units": "qty",
    "metadata[qty]": "qty",
    "metadata.qty": "qty",
    "payment_metadata[items]": "meta_items",
    "payment_metadata[line_items]": "meta_items",
    "metadata[items]": "meta_items",
    "metadata[line_items]": "meta_items",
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
    "Tax": "sales_tax",
    "Taxes": "sales_tax",
    "Sales Tax": "sales_tax",
    "Tax Amount": "sales_tax",
    "tax": "sales_tax",
    "metadata[tax]": "sales_tax",
    "payment_metadata[tax]": "sales_tax",
    "payment_metadata[sales_tax]": "sales_tax",
    "charge_metadata[tax]": "sales_tax",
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
_GENERIC_DESC_RE = re.compile(
    r"^(?:payment|charge|stripe\s+(?:charge|payment)|order|invoice|checkout|purchase|sale|online\s+order)?\s*(?:for\s+)?(?:(?:order|invoice)\s*#?\s*)?(?:#?[A-Za-z0-9\-_]{3,}|\d+)?\s*$",
    re.I,
)
_META_BRACKET_RE = re.compile(r"^(?:payment_metadata|charge_metadata|metadata)\[([^\]]+)\]$", re.I)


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


def _scan_dynamic_metadata(row: dict[str, Any], norm: dict[str, str]) -> None:
    """Capture any payment_metadata[...]/charge_metadata[...]/metadata[...] variants into norm."""
    for raw_k, raw_v in row.items():
        if raw_k is None or raw_v is None:
            continue
        val = str(raw_v).strip()
        if not val:
            continue
        m = _META_BRACKET_RE.match(str(raw_k).strip())
        if not m:
            continue
        inner = m.group(1).strip().lower()
        if inner in ("sku", "item_sku", "product_sku") and not norm.get("sku"):
            norm["sku"] = val
        elif inner in ("product", "product_name", "item", "item_name", "title") and not norm.get("meta_product"):
            norm["meta_product"] = val
        elif inner in ("order_id", "order", "order_number") and not norm.get("meta_order_id"):
            norm["meta_order_id"] = val
        elif inner in ("qty", "quantity", "units") and not norm.get("qty"):
            norm["qty"] = val
        elif inner in ("items", "line_items") and not norm.get("meta_items"):
            norm["meta_items"] = val
        elif inner in ("tax", "sales_tax", "tax_amount") and not norm.get("sales_tax"):
            norm["sales_tax"] = val


def _parse_meta_items(raw_items: str) -> list[dict[str, Any]]:
    s = (raw_items or "").strip()
    if not s:
        return []
    out: list[dict[str, Any]] = []
    if s.startswith("["):
        with contextlib.suppress(Exception):
            parsed = json.loads(s)
            if isinstance(parsed, list):
                for it in parsed:
                    if isinstance(it, dict):
                        prod = str(it.get("product") or it.get("name") or it.get("title") or it.get("sku") or "").strip()
                        sku = str(it.get("sku") or "").strip()
                        qty = abs(int(float(it.get("qty") or it.get("quantity") or 1)))
                        wt = float(it.get("amount") or it.get("total") or it.get("price") or qty)
                        if prod or sku:
                            out.append({"product": prod or sku, "sku": sku, "qty": max(1, qty), "weight": max(wt, 0.01)})
                    elif isinstance(it, str) and it.strip():
                        q, p = _extract_qty_and_desc(it, "")
                        out.append({"product": p, "sku": "", "qty": max(1, q), "weight": float(max(1, q))})
                return out
    for part in re.split(r"\s*(?:[;|]|,\s*(?=\d{1,4}\s*[x×]\s+))\s*", s):
        part = part.strip()
        if not part:
            continue
        q, p = _extract_qty_and_desc(part, "")
        if p:
            out.append({"product": p, "sku": "", "qty": max(1, q), "weight": float(max(1, q))})
    return out


def _is_generic_or_missing_product(raw_desc: str, cleaned_product: str) -> bool:
    if not cleaned_product or cleaned_product.lower() in ("unknown", "none", "n/a"):
        return True
    s = (raw_desc or cleaned_product).strip()
    if "@" in s and " " not in s:
        return True
    if _GENERIC_DESC_RE.fullmatch(s):
        return True
    # Also flag if removing order refs leaves nothing meaningful
    stripped = re.sub(r"(?:order|invoice)\s*#?\s*[A-Za-z0-9\-_]+", "", s, flags=re.I)
    stripped = re.sub(r"#[A-Za-z0-9\-_]+", "", stripped)
    stripped = re.sub(r"[^a-zA-Z]+", "", stripped).strip().lower()
    return stripped in ("", "payment", "charge", "stripe", "order", "invoice", "purchase", "sale", "for")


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

        prio_map = header_priority_map(fieldnames, HEADER_ALIASES)
        has_fees_col = any(v == "fees" for v in fmap.values())
        events: list[dict[str, Any]] = []

        for idx, row in enumerate(rows, 2):
            try:
                norm = canon_row_by_priority(row, fmap, HEADER_ALIASES, prio_map)
                _scan_dynamic_metadata(row, norm)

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
                payment_intent_id = (norm.get("payment_intent_id") or "").strip()
                invoice_id = (norm.get("invoice_id") or "").strip()
                meta_order_id = (norm.get("meta_order_id") or "").strip()
                meta_items_raw = (norm.get("meta_items") or "").strip()
                date_raw = (norm.get("date") or norm.get("available_on") or "").strip()
                sku = (norm.get("sku") or "").strip()
                meta_prod = (norm.get("meta_product") or "").strip()
                desc_prod = (
                    norm.get("product")
                    or norm.get("item")
                    or norm.get("statement_descriptor")
                    or ""
                ).strip()
                raw_desc = (meta_prod or desc_prod).strip()
                qty_raw = norm.get("qty") or ""
                qty_extracted, product = _extract_qty_and_desc(raw_desc, qty_raw)

                ref_oid = meta_order_id or invoice_id or _extract_order_ref(desc_prod or raw_desc)
                primary_oid = meta_order_id or invoice_id or btx_id or source_id

                gmv_raw = (norm.get("gmv") or norm.get("amount") or norm.get("total")
                           or norm.get("gross") or "")
                unit_raw = norm.get("gmv_unit") or norm.get("price") or ""
                fees_raw = norm.get("fees") or ""
                net_raw = norm.get("net_col") or ""
                tax_raw = norm.get("sales_tax") or ""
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

                raw_gmv_abs = parse_money_abs(gmv_raw)
                if raw_gmv_abs == 0 and unit_raw:
                    with contextlib.suppress(Exception):
                        raw_gmv_abs = round(parse_money_abs(unit_raw) * abs(qty_extracted), 2)
                if raw_gmv_abs < 0.005:
                    continue

                tax_abs = parse_money_abs(tax_raw)
                gmv_abs = round(raw_gmv_abs - tax_abs, 2) if (tax_abs >= 0.005 and raw_gmv_abs > tax_abs) else raw_gmv_abs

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
                    fees_val = _estimate_fee(raw_gmv_abs)
                    fees_est = fees_val > 0

                ship_abs = 0.0
                if not refund and norm.get("shipping") and any(
                    k.strip().lower() in ("shipping", "postage", "delivery") for k in fieldnames
                ):
                    ship_abs = parse_money_abs(norm.get("shipping") or "")

                parsed_items = _parse_meta_items(meta_items_raw) if (meta_items_raw and not refund) else []
                extra: dict[str, Any] = {}
                if btx_id:
                    extra["balance_transaction_id"] = btx_id
                if source_id:
                    extra["source_id"] = source_id
                if payment_intent_id:
                    extra["payment_intent_id"] = payment_intent_id
                if payout_id:
                    extra["automatic_payout_id"] = payout_id
                if rep_cat:
                    extra["reporting_category"] = rep_cat
                if ref_oid:
                    extra["referenced_order_id"] = ref_oid

                if parsed_items:
                    alloc_gmvs = _allocate_cents(gmv_abs, [it["weight"] for it in parsed_items])
                    for pos, it in enumerate(parsed_items):
                        events.append(build_event(
                            CHANNEL, source_file, idx, ts, primary_oid,
                            it["product"], it["qty"], alloc_gmvs[pos],
                            fees_val if pos == 0 else 0.0,
                            ship_abs if pos == 0 else 0.0,
                            customer, status_raw or cat_or_type, "order_gmv", currency,
                            fees_estimated=fees_est if pos == 0 else False,
                            is_completed_sale=(pos == 0),
                            sku=it["sku"] or sku,
                            extra_meta=extra or None,
                        ))
                    continue

                unmatched_prod = (
                    not refund
                    and not meta_prod
                    and not sku
                    and _is_generic_or_missing_product(raw_desc, product)
                )
                if unmatched_prod:
                    extra["product_unmatched"] = True
                    extra["cogs_warning"] = (
                        "Stripe charge has no product or SKU metadata; COGS cannot be matched cleanly"
                    )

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
