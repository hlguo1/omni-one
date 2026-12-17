"""
Seller parse — shared deterministic parsers (free, no LLM).
============================================================
Extracted from seller_os + micro_biz duplicates so both packs share:
money, product normalize/match, headers, currency.

$0, stdlib only. Tested in tests/unit/test_seller_robustness.py.
"""
from __future__ import annotations

import re

_CURRENCY_SYMBOLS = {"$": "USD", "£": "GBP", "€": "EUR", "¥": "JPY"}

# Words that look like money but aren't (avoid qty prefix false totals)
_STOPWORDS_MONEY: set[str] = set()


def _strip_dates(text: str) -> str:
    text = re.sub(r"\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b", " ", text)
    text = re.sub(r"\b\d{1,2}[-/]\d{1,2}[-/]\d{2,4}\b", " ", text)
    return text


def normalize_currency(s: str) -> str:
    """Map £/€/¥ to $ numeric value as-is (no FX — shops price in one currency per file)."""
    if not s:
        return ""
    # Keep digits, dot, minus; drop currency symbols/commas/spaces for parsing
    t = str(s)
    for sym in ("£", "€", "¥", "$", "USD", "GBP", "EUR"):
        t = t.replace(sym, " ")
    return t


def _money_all(s: str) -> list[float]:
    """All money-like numbers, robust. Ignores dates. Handles £€, commas, qty prefix safe via _money_last."""
    if not s:
        return []
    text = _strip_dates(str(s))
    text = normalize_currency(text).replace(",", "")
    vals: list[float] = []
    for m in re.finditer(r"(\d+(?:\.\d{1,2})?)", text):
        try:
            vals.append(float(m.group(1)))
        except Exception:
            continue
    return vals


def _money(s: str) -> float | None:
    vals = _money_all(s)
    return vals[0] if vals else None


def _money_last(s: str) -> float | None:
    """Last money (line totals). Robust vs '50 x 4.00 200.00' -> 200.00."""
    vals = _money_all(s)
    return vals[-1] if vals else None


def detect_currency(s: str) -> str:
    for sym, code in _CURRENCY_SYMBOLS.items():
        if sym in str(s or ""):
            return code
    return "USD"


def extract_unit_qty(line: str) -> tuple[float, float, float] | None:
    """Parse '50 x 4.00 200.00' or '50 units @ $4.00 = $200.00' -> (qty, unit, total)."""
    m = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:[x×]|(?:units?|pcs?|ea|packs?|items?)?\s*@)\s*\$?\s*(\d+(?:[.,]\d+)?)",
        str(line),
        re.I,
    )
    if not m:
        return None
    try:
        qty = float(m.group(1).replace(",", ""))
        unit = float(m.group(2).replace(",", ""))
        total = _money_last(line) or (qty * unit)
        return (qty, unit, float(total))
    except Exception:
        return None


def _norm_product(s: str) -> str:
    s = (s or "").lower().strip()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _token_jaccard(a: str, b: str) -> float:
    sa, sb = set(_norm_product(a).split()), set(_norm_product(b).split())
    if not sa and not sb:
        return 1.0
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def _product_match(a: str, b: str, threshold: float = 0.72) -> bool:
    """Fuzzy product match: exact → substring → token-Jaccard → SequenceMatcher."""
    from difflib import SequenceMatcher as _SM
    na, nb = _norm_product(a), _norm_product(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    if na in nb or nb in na:
        return True
    # Token overlap pre-pass (cheap, reduces false positives like Tote vs Tote Bag Handmade ok, Mug vs Tote no)
    try:
        if _token_jaccard(a, b) >= 0.5:
            return True
    except Exception:
        pass
    try:
        return _SM(None, na, nb).ratio() >= threshold
    except Exception:
        return False


def _norm_header(h: str) -> str:
    h_low = (h or "").lstrip("\ufeff").strip().lower()
    h_clean = re.sub(r"[^a-z0-9]+", "_", h_low).strip("_")
    h_norm = h_clean or h_low.replace(" ", "_")

    # Exact non-colliding fields that must NOT collapse onto monetary/status/id buckets
    exact_preserve = {
        "shipping_method", "shipping_city", "shipping_state", "shipping_province",
        "shipping_province_name", "shipping_zip", "shipping_postal", "shipping_country",
        "shipping_street", "shipping_address1", "shipping_address2", "shipping_name",
        "shipping_phone", "shipping_company", "shipping_discount", "shipping_credits",
        "shipping_credit", "shipping_credits_tax", "shipping_credit_tax", "shipping_tax",
        "shipping_label", "shipping_service", "shipping_and_handling_amount",
        "billing_method", "billing_city", "billing_state", "billing_province",
        "billing_province_name", "billing_zip", "billing_postal", "billing_country",
        "billing_street", "billing_address1", "billing_address2", "billing_name",
        "billing_phone", "billing_company",
        "delivery_city", "delivery_state", "delivery_zipcode", "delivery_country",
        "ship_address1", "ship_address2", "ship_city", "ship_state", "ship_zipcode", "ship_country",
        "order_city", "order_state", "order_postal", "order_country", "order_notes",
        "order_type", "order_net", "order_value", "adjusted_order_total",
        "adjusted_card_processing_fees", "adjusted_net_order_amount", "number_of_items",
        "listings_type", "listing_type", "sales_channel", "payment_type", "payment_method",
        "date_shipped", "date_posted", "inperson_discount", "inperson_location",
        "vat_paid_by_buyer", "marketplace", "account_type", "tax_collection_model",
        "promotional_rebate", "promotional_rebates", "promotional_rebate_tax",
        "promotional_rebates_tax", "marketplace_withheld_tax", "giftwrap_credits",
        "gift_wrap_credits", "giftwrap_credits_tax", "gift_wrap_credits_tax",
        "regulatory_fee", "tax_on_regulatory_fee", "ship_promotion_discount",
        "item_promotion_discount",
        "financial_status", "fulfillment_status", "refunded_amount",
        "lineitem_compare_at_price", "compare_at_price", "lineitem_sku",
        "lineitem_requires_shipping", "lineitem_taxable", "lineitem_fulfillment_status",
        "lineitem_discount", "discount_amount", "discount_code", "coupon_code",
        "subtotal", "taxes", "tax", "sales_tax", "order_sales_tax", "tax_total",
        "tax_amount", "insurance_amount", "cancelled_at", "paid_at", "fulfilled_at",
        "listing_id", "variation", "variations", "card_processing_fees",
        "reporting_category", "balance_impact", "reference_txn_id",
        "invoice_number", "invoice_id", "custom_number", "subject", "item_id",
        "automatic_payout_id", "customer_facing_amount", "customer_facing_currency",
        "balance_transaction_id", "source_id", "payment_intent_id", "charge_id",
        "transaction_id", "first_name", "last_name", "street_1", "street_2",
    }
    if h_norm in exact_preserve:
        return h_norm

    tokens = set(h_clean.split("_")) if h_clean else set()

    # Address / geographic / tax / discount modifiers never turn columns into shipping/gmv/status
    geo_or_meta_tokens = {
        "method", "city", "state", "province", "zip", "zipcode", "postal", "country",
        "street", "address", "address1", "address2", "phone", "company",
        "discount", "tax", "taxes", "credit", "credits", "compare",
        "requires", "taxable", "code", "notes", "note", "timezone",
        "rebate", "rebates", "withheld", "vat", "collection", "model",
    }

    exact_map = {
        "order_id": "order_id",
        "order_number": "order_id",
        "order_no": "order_id",
        "order_name": "order_id",
        "receipt": "order_id",
        "receipt_id": "order_id",
        "sale_id": "order_id",
        "order_date": "date",
        "sale_date": "date",
        "purchase_date": "date",
        "created_at": "date",
        "created": "date",
        "settled": "date",
        "settled_at": "date",
        "timestamp": "date",
        "date": "date",
        "date_time": "date",
        "quantity": "qty",
        "lineitem_quantity": "qty",
        "qty": "qty",
        "units": "qty",
        "lineitem_price": "gmv",
        "order_total": "gmv",
        "order_value": "gmv",
        "item_total": "gmv",
        "gross": "gmv",
        "sales": "gmv",
        "price": "gmv",
        "total": "gmv",
        "etsy_fee": "fees",
        "shopify_fee": "fees",
        "amazon_fee": "fees",
        "fees": "fees",
        "fee": "fees",
        "commission": "fees",
        "shipping": "shipping",
        "shipping_amount": "shipping",
        "shipping_paid": "shipping",
        "shipping_cost": "shipping",
        "postage": "shipping",
        "delivery": "shipping",
        "lineitem_name": "product",
        "product": "product",
        "listing": "product",
        "listing_title": "product",
        "sku": "product",
        "title": "product",
        "description": "product",
        "item": "product",
        "item_name": "product",
        "customer": "customer",
        "customer_name": "customer",
        "buyer": "customer",
        "recipient": "customer",
        "fulfillment": "status",
        "status": "status",
        "state": "status",
    }
    if h_norm in exact_map:
        return exact_map[h_norm]

    # Token-guarded fallback for noisy fuzz variants like "Total ($)" or "Shipping Amt"
    mapping_ordered = [
        ("order_id", ["order_id", "order_number", "order_name", "receipt", "sale_id"]),
        ("date", ["order_date", "purchase_date", "sale_date", "created", "settled", "timestamp"]),
        ("qty", ["quantity", "lineitem_quantity", "qty", "units"]),
        ("gmv", ["lineitem_price", "order_total", "order_value", "item_total", "gross", "sales"]),
        ("fees", ["etsy_fee", "shopify_fee", "amazon_fee", "fees", "fee", "commission"]),
        ("shipping", ["shipping", "postage", "delivery"]),
        ("product", ["lineitem_name", "product", "listing", "sku", "title", "description"]),
        ("customer", ["customer", "buyer", "recipient"]),
        ("status", ["fulfillment", "status"]),
        ("product", ["item"]),
        ("gmv", ["price", "total"]),
        ("date", ["date"]),
        ("order_id", ["order"]),
    ]
    _order_block = {"type", "source", "channel", "status", "value", "net", "total", "date", "shipping", "tax", "city", "state", "postal", "country", "notes"}
    _prod_block = {"type", "id", "number", "count", "weight", "total", "price", "tax", "discount", "sku", "status", "requires", "taxable", "fulfillment", "compare"}
    _sales_block = {"channel", "tax", "rep", "person", "type"}
    _date_block = {"shipped", "posted", "paid", "updated", "available"}

    for norm, variants in mapping_ordered:
        if norm in ("shipping", "gmv", "status", "order_id") and (tokens & geo_or_meta_tokens):
            continue
        if norm == "shipping" and ("label" in tokens or "carrier" in tokens or "tracking" in tokens):
            continue
        for v in variants:
            if norm == "order_id" and v == "order" and (tokens & _order_block):
                continue
            if norm == "product" and v in ("listing", "item") and (tokens & _prod_block):
                continue
            if norm == "gmv" and v == "sales" and (tokens & _sales_block):
                continue
            if norm == "date" and v == "date" and (tokens & _date_block):
                continue
            if v in h_norm or v.replace("_", " ") in h_low:
                return norm
    return h_norm or h_low.replace(" ", "_")


__all__ = [
    "_money_all", "_money", "_money_last", "detect_currency", "extract_unit_qty",
    "normalize_currency", "_norm_product", "_token_jaccard", "_product_match", "_norm_header",
]
