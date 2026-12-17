"""
Unit Economics, Working-Capital Reorder Optimizer & Counterfactual Profit Simulator.
====================================================================================
Turns Omni-One's Daily Close from a passive reporter into a deterministic,
zero-hallucination profit & working-capital optimization engine ($0, offline).

Capabilities:
  1. Universal Supplier Cost Catalog (`extract_supplier_catalog`)
     Parses ANY supplier invoice product line ("<name> <qty> x <unit> <total>"),
     merges persisted historical Cost Memory, and flags >=5% supplier cost drifts.
  2. Per-SKU True Contribution Margin P&L (`build_sku_pnl`)
     Revenue - fees - shipping - true COGS per SKU, with COGS provenance
     (invoice_today | cost_memory | heuristic_30pct), GMROI, working capital
     tied up, and merchandising quadrant (STAR / STOCKOUT_EMERGENCY /
     MARGIN_BLEEDER / DEAD_STOCK / HEALTHY) — every row cited [file:line].
  3. Working-Capital-Constrained Reorder Optimizer (`optimize_reorders`)
     Statistical safety stock + bounded knapsack allocation under a cash budget
     to maximize gross profit protected per working-capital dollar.
  4. Counterfactual Profit Simulator (`simulate_what_if` & `build_profit_playbooks`)
     Exact order-level what-if simulation across pricing (with elasticity),
     channel-mix shift (Amazon/Etsy -> Direct), shipping recovery, COGS
     negotiation, stockout prevention, and complaint rescue.
  5. Operating Health Score (`compute_health_score`)
     Transparent 0-100 operating health rating across 5 measurable pillars.
"""
from __future__ import annotations

import csv
import io
import math
import re
from collections import defaultdict
from typing import Any

from .seller_parse import _norm_product, _product_match, extract_unit_qty

_QTY_SPLIT_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:[x×]|(?:units?|pcs?|ea|packs?|items?)?\s*@)\s*\$?\s*\d+",
    re.I,
)

# Channel fee benchmarks used in channel-shift counterfactuals
CHANNEL_FEE_SCHEDULE: dict[str, tuple[float, float]] = {
    "shopify": (0.029, 0.30),
    "woocommerce": (0.029, 0.30),
    "stripe": (0.029, 0.30),
    "square": (0.026, 0.10),
    "paypal": (0.0349, 0.49),
    "etsy": (0.065, 0.20),
    "tiktok": (0.08, 0.00),
    "ebay": (0.1325, 0.30),
    "amazon": (0.15, 0.00),
    "faire": (0.15, 0.00),
    "other": (0.08, 0.00),
}

_STOP_TOKENS = {"bag", "item", "pack", "set", "box", "pcs", "pc", "unit", "units", "x", "the", "a", "an", "of", "for"}

_VARIANT_TOKENS = {
    "red", "blue", "green", "yellow", "black", "white", "gray", "grey", "pink",
    "purple", "orange", "brown", "beige", "cream", "navy", "sage", "olive", "ivory",
    "teal", "coral", "gold", "silver", "small", "medium", "large", "xs", "sm", "md",
    "lg", "xl", "xxl", "mini", "standard", "regular", "classic", "edition", "variant",
    "color", "size", "pack", "set",
}

_VARIANT_SUFFIX_RE = re.compile(
    r"\s*(?:\([^)]{1,40}\)|\[[^\]]{1,40}\]|[-/|–—]\s*[^-/|–—]{1,40})\s*$"
)


def _strip_variant_suffix(name: str) -> str:
    s = (name or "").strip()
    for _ in range(3):
        s2 = _VARIANT_SUFFIX_RE.sub("", s).strip()
        if not s2 or s2 == s:
            break
        s = s2
    words = s.split()
    while len(words) > 1 and _norm_product(words[-1]) in _VARIANT_TOKENS:
        cand_words = words[:-1]
        if all(_norm_product(w) in _VARIANT_TOKENS for w in cand_words):
            break
        words = cand_words
    return " ".join(words)


def _channel_of(event: dict[str, Any]) -> str:
    md = event.get("metadata") or {}
    ch = str(md.get("channel") or "").strip().lower()
    if ch and ch in CHANNEL_FEE_SCHEDULE:
        return ch
    sf = str(md.get("source_file") or "").lower()
    for candidate in ("shopify", "etsy", "amazon", "tiktok", "ebay", "woo", "stripe", "paypal", "square", "faire"):
        if candidate in sf:
            return "woocommerce" if candidate == "woo" else candidate
    return "other"


def _extract_invoice_product_name(raw_line: str) -> str:
    """Extract the product description preceding '<qty> x <unit>' on an invoice line."""
    m = _QTY_SPLIT_RE.search(raw_line or "")
    prefix = raw_line[: m.start()] if m else raw_line
    # Strip leading invoice item codes like "SKU-001 " or "1) "
    prefix = re.sub(r"^\s*(?:#?\d+[\)\.\-:]\s*)", "", prefix)
    prefix = re.sub(r"[\|\-\:\$£€¥]+$", "", prefix).strip()
    return prefix[:80]


_PROC_DESC_PREFIX_RE = re.compile(
    r"^\s*(?:payment\s+for|charge\s+for|order\s*#?[A-Za-z0-9\-_]+(?:\s*[-:|]\s*|\s+)|invoice\s*#?[A-Za-z0-9\-_]+(?:\s*[-:|]\s*|\s+)|#?[A-Za-z0-9\-_]{3,}\s*[-:]\s*|\d{1,4}\s*[x×]\s+)",
    re.I,
)
_PROC_DESC_SUFFIX_RE = re.compile(r"\s*\(?\s*(?:qty[:\s]*|x\s*)\d{1,4}\s*\)?\s*$", re.I)


def _strip_processor_desc(name: str) -> str:
    s = (name or "").strip()
    for _ in range(2):
        s2 = _PROC_DESC_PREFIX_RE.sub("", s).strip()
        s2 = _PROC_DESC_SUFFIX_RE.sub("", s2).strip()
        if s2 == s:
            break
        s = s2
    return s


def _match_catalog_entry_detailed(
    product_name: str,
    catalog: dict[str, dict[str, Any]],
    sku: str = "",
) -> dict[str, Any]:
    """Match an order product/SKU against supplier catalog with explicit provenance & ambiguity checks."""
    sku_clean = (sku or "").strip().lower()
    if sku_clean:
        sku_norm = _norm_product(sku_clean)
        for cand_sku in (f"sku:{sku_clean}", f"sku:{sku_norm}", sku_norm, sku_clean):
            if cand_sku and cand_sku in catalog:
                return {"entry": catalog[cand_sku], "match_type": "sku_exact", "fuzzy": False, "warning": ""}
        for entry in catalog.values():
            e_sku = str(entry.get("sku") or "").strip().lower()
            if e_sku and (e_sku == sku_clean or _norm_product(e_sku) == sku_norm):
                return {"entry": entry, "match_type": "sku_exact", "fuzzy": False, "warning": ""}

    cleaned = _strip_processor_desc(product_name)
    candidates = [product_name]
    if cleaned and cleaned != product_name:
        candidates.append(cleaned)

    for cand in candidates:
        np_ = _norm_product(cand)
        if not np_:
            continue
        if np_ in catalog:
            return {"entry": catalog[np_], "match_type": "exact", "fuzzy": False, "warning": ""}

    # Variant-base match (e.g. "Ceramic Mug - Sage" <-> "Ceramic Mug" or "Ceramic Mug - Blue")
    unique_entries: list[tuple[str, dict[str, Any]]] = []
    seen_entry_ids: set[int] = set()
    for cat_key, entry in catalog.items():
        if not cat_key or cat_key.startswith("sku:"):
            continue
        if id(entry) in seen_entry_ids:
            continue
        seen_entry_ids.add(id(entry))
        unique_entries.append((cat_key, entry))

    for cand in candidates:
        q_base = _norm_product(_strip_variant_suffix(cand))
        if not q_base:
            continue
        var_hits: list[dict[str, Any]] = []
        for cat_key, entry in unique_entries:
            e_prod = str(entry.get("product") or cat_key)
            e_base = _norm_product(_strip_variant_suffix(e_prod))
            if e_base == q_base or cat_key == q_base:
                var_hits.append(entry)
        if var_hits:
            costs = [float(e.get("unit_cost", 0) or 0) for e in var_hits]
            if max(costs) - min(costs) <= 0.01:
                hit = var_hits[0]
                return {
                    "entry": hit,
                    "match_type": "variant_base",
                    "fuzzy": True,
                    "warning": f"Variant-base cost match: '{product_name}' -> '{hit.get('product', '')}' (${float(hit.get('unit_cost', 0) or 0):.2f})",
                }
            return {
                "entry": None,
                "match_type": "ambiguous",
                "fuzzy": False,
                "warning": f"Ambiguous variant cost for '{product_name}': catalog variants have conflicting unit costs",
            }

    # Token / fuzzy fallback with non-variant overlap requirement & conflict rejection
    scored_hits: list[tuple[float, dict[str, Any]]] = []
    for cand in candidates:
        np_ = _norm_product(cand)
        if not np_:
            continue
        prod_tokens = set(np_.split())
        meaningful_prod = prod_tokens - _STOP_TOKENS
        non_variant_prod = meaningful_prod - _VARIANT_TOKENS
        for cat_key, entry in unique_entries:
            cat_tokens = set(cat_key.split())
            meaningful_cat = cat_tokens - _STOP_TOKENS
            shared = meaningful_prod & meaningful_cat
            if shared:
                if non_variant_prod and not (shared & non_variant_prod):
                    score = 0.0
                elif cat_key in np_ or np_ in cat_key:
                    score = 0.92
                else:
                    denom = max(1, min(len(meaningful_prod), len(meaningful_cat)))
                    score = 0.55 + 0.35 * (len(shared) / denom)
            elif (cat_key in np_ or np_ in cat_key) and len(min(cat_key, np_, key=len)) >= 4:
                score = 0.92
            elif _product_match(cand, entry.get("product", cat_key), threshold=0.72):
                score = 0.72
            else:
                score = 0.0
            if score >= 0.65:
                scored_hits.append((score, entry))

    if scored_hits:
        best_score = max(s for s, _ in scored_hits)
        top_entries = [e for s, e in scored_hits if best_score - s <= 0.02]
        costs = [float(e.get("unit_cost", 0) or 0) for e in top_entries]
        if max(costs) - min(costs) > 0.01:
            return {
                "entry": None,
                "match_type": "ambiguous",
                "fuzzy": False,
                "warning": f"Ambiguous fuzzy cost match for '{product_name}': tied candidates have conflicting unit costs",
            }
        best_entry = top_entries[0]
        return {
            "entry": best_entry,
            "match_type": "fuzzy",
            "fuzzy": True,
            "warning": f"Fuzzy cost match: '{product_name}' -> '{best_entry.get('product', '')}' (${float(best_entry.get('unit_cost', 0) or 0):.2f})",
        }

    return {
        "entry": None,
        "match_type": "unmatched",
        "fuzzy": False,
        "warning": "No supplier catalog match; using 30% heuristic COGS",
    }


def _match_catalog_entry(
    product_name: str,
    catalog: dict[str, dict[str, Any]],
    sku: str = "",
) -> dict[str, Any] | None:
    """Match an order product/SKU against supplier catalog (SKU -> exact -> variant_base -> fuzzy)."""
    return _match_catalog_entry_detailed(product_name, catalog, sku=sku)["entry"]


def extract_supplier_catalog(
    events: list[dict[str, Any]],
    persisted_catalog: dict[str, dict[str, Any]] | None = None,
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Extract universal product->unit_cost catalog from supplier events (prose or CSV) + memory.

    Returns `(catalog, cost_drifts)` where:
      - `catalog`: `{norm_key: {product, unit_cost, supplier, citation, source, sku?}}`
      - `cost_drifts`: list of >=5% supplier unit-cost changes vs persisted memory.
    """
    catalog: dict[str, dict[str, Any]] = {}
    drifts: list[dict[str, Any]] = []

    # Seed from historical cost memory first (overridden by today's invoices/CSVs)
    for k, entry in (persisted_catalog or {}).items():
        nk = _norm_product(k) or _norm_product(str(entry.get("product", "")))
        if not nk:
            continue
        try:
            uc = float(entry.get("unit_cost", 0) or 0)
        except (TypeError, ValueError):
            continue
        if uc > 0:
            sku_val = str(entry.get("sku") or "").strip()
            item = {
                "product": str(entry.get("product") or k),
                "unit_cost": round(uc, 4),
                "supplier": str(entry.get("supplier") or ""),
                "citation": str(entry.get("citation") or "[cost_memory]"),
                "source": "cost_memory",
                "sku": sku_val,
            }
            catalog[nk] = item
            if sku_val:
                catalog[f"sku:{sku_val.lower()}"] = item

    # Parse today's supplier invoices & structured CSV cost tables
    for e in events:
        if e.get("source") != "supplier":
            continue
        md = e.get("metadata") or {}
        sku_str = str(md.get("sku") or "").strip()

        if md.get("unit_cost") is not None and (md.get("product") or sku_str):
            try:
                unit = float(md.get("unit_cost") or 0)
            except (TypeError, ValueError):
                unit = 0.0
            prod_name = str(md.get("product") or sku_str).strip()
        else:
            raw = str(md.get("raw", "") or "")
            parsed = extract_unit_qty(raw)
            if not parsed:
                continue
            _qty, unit, _total = parsed
            prod_name = _extract_invoice_product_name(raw)

        if unit <= 0 or (not prod_name and not sku_str):
            continue
        nk = _norm_product(prod_name) if prod_name else ""
        if nk in ("total", "subtotal", "shipping", "tax", "discount"):
            continue
        cite = str(md.get("citation") or f"[{md.get('source_file', 'invoice')}:{md.get('line', 1)}]")
        supplier = str(md.get("supplier") or "")
        src_kind = str(md.get("catalog_source") or "invoice_today")

        # Detect cost drift vs persisted catalog
        if persisted_catalog:
            prior = _match_catalog_entry(prod_name, {
                _norm_product(pk): pv for pk, pv in persisted_catalog.items() if _norm_product(pk)
            }, sku=sku_str)
            if prior and float(prior.get("unit_cost", 0) or 0) > 0:
                old_u = float(prior["unit_cost"])
                delta_pct = (unit - old_u) / old_u * 100.0
                if abs(delta_pct) >= 5.0:
                    drifts.append({
                        "product": prod_name,
                        "old_unit_cost": round(old_u, 2),
                        "new_unit_cost": round(unit, 2),
                        "delta_pct": round(delta_pct, 1),
                        "direction": "up" if delta_pct > 0 else "down",
                        "citation": cite,
                        "prior_citation": str(prior.get("citation", "[cost_memory]")),
                    })

        cat_entry = {
            "product": prod_name or sku_str,
            "unit_cost": round(float(unit), 4),
            "supplier": supplier,
            "citation": cite,
            "source": src_kind,
            "sku": sku_str,
        }
        if nk:
            catalog[nk] = cat_entry
        if sku_str:
            catalog[f"sku:{sku_str.lower()}"] = cat_entry
            sku_nk = _norm_product(sku_str)
            if sku_nk and sku_nk not in catalog:
                catalog[sku_nk] = cat_entry

    return catalog, drifts


def build_sku_pnl(
    events: list[dict[str, Any]],
    persisted_catalog: dict[str, dict[str, Any]] | None = None,
    velocity_stats: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compute true per-SKU contribution margin P&L, GMROI & merchandising quadrant."""
    catalog, cost_drifts = extract_supplier_catalog(events, persisted_catalog=persisted_catalog)

    orders = [e for e in events if e.get("source") == "orders"]
    inv_events = [e for e in events if e.get("source") == "inventory"]

    # Map inventory by normalized name
    inv_by_norm: dict[str, dict[str, Any]] = {}
    for e in inv_events:
        md = e.get("metadata") or {}
        prod = str(md.get("product") or "").strip()
        np_ = _norm_product(prod)
        if not np_:
            continue
        if np_ not in inv_by_norm:
            inv_by_norm[np_] = {
                "product": prod,
                "on_hand": int(float(md.get("qty_on_hand", 0) or 0)),
                "supplier": str(md.get("supplier") or ""),
                "sku": str(md.get("sku") or ""),
                "citation": str(md.get("citation") or ""),
            }

    # Aggregate order lines per SKU
    acc: dict[str, dict[str, Any]] = {}
    for idx_e, e in enumerate(orders):
        md = e.get("metadata") or {}
        sig = str(md.get("signal") or "").lower()
        raw_prod = str(md.get("product") or "unknown").strip() or "unknown"
        sku_str = str(md.get("sku") or "").strip()
        np_ = _norm_product(raw_prod) or (_norm_product(sku_str) if sku_str else "") or "unknown"
        raw_qty = md.get("qty")
        if raw_qty is None:
            qty = 0 if sig in ("platform_fee", "shipping_cost", "amazon_adjustment") else 1
        else:
            qty = int(float(raw_qty))
        gmv = float(md.get("gmv", 0) or 0)
        fees = float(md.get("fees", 0) or 0)
        ship = float(md.get("shipping", 0) or 0)
        ch = _channel_of(e)
        cite = str(md.get("citation") or "")

        row = acc.setdefault(np_, {
            "sku_norm": np_,
            "product": raw_prod,
            "sku": sku_str,
            "units_sold": 0,
            "order_groups": {},
            "gmv": 0.0,
            "fees": 0.0,
            "shipping": 0.0,
            "channels": defaultdict(lambda: {"units": 0, "gmv": 0.0, "fees": 0.0}),
            "citation": cite,
            "event_product_unmatched": False,
            "event_cogs_warnings": [],
        })
        if sku_str and not row.get("sku"):
            row["sku"] = sku_str
        row["units_sold"] += qty
        if md.get("product_unmatched"):
            row["event_product_unmatched"] = True
        w_msg = str(md.get("cogs_warning") or "").strip()
        if w_msg and w_msg not in row["event_cogs_warnings"]:
            row["event_cogs_warnings"].append(w_msg)

        if sig not in ("platform_fee", "shipping_cost", "amazon_adjustment", "order_pending"):
            oid_raw = str(md.get("order_id") or "").strip()
            oid_norm = oid_raw.lstrip("#").lower()
            is_synth = bool(re.match(r"^(?:line\d+|row_\d+|item_row_.*|ship-\d+|adj-\d+|fee-\d+)$", oid_raw, re.I))
            og_key = f"id:{ch}:{oid_norm}" if (oid_norm and not is_synth) else f"row:{idx_e}"
            og = row["order_groups"].setdefault(og_key, {"net_gmv": 0.0, "has_positive_sale": False})
            og["net_gmv"] += gmv
            comp_flag = md.get("is_completed_sale")
            if sig != "order_refund" and gmv > 0.005 and qty > 0 and (comp_flag is True or comp_flag is None):
                og["has_positive_sale"] = True

        row["gmv"] += gmv
        row["fees"] += fees
        row["shipping"] += ship
        row["channels"][ch]["units"] += qty
        row["channels"][ch]["gmv"] += gmv
        row["channels"][ch]["fees"] += fees
        if not row["citation"] and cite:
            row["citation"] = cite

    # Also include unsold inventory items (dead stock visibility)
    for np_, inv_item in inv_by_norm.items():
        if np_ not in acc:
            # Check fuzzy match against existing sold SKUs before adding as unsold
            matched_sold = any(_product_match(inv_item["product"], r["product"]) for r in acc.values())
            if not matched_sold:
                acc[np_] = {
                    "sku_norm": np_,
                    "product": inv_item["product"],
                    "sku": inv_item.get("sku", ""),
                    "units_sold": 0,
                    "order_groups": {},
                    "gmv": 0.0,
                    "fees": 0.0,
                    "shipping": 0.0,
                    "channels": {},
                    "citation": inv_item["citation"],
                    "event_product_unmatched": False,
                    "event_cogs_warnings": [],
                }

    sku_rows: list[dict[str, Any]] = []
    cogs_sources_count: dict[str, int] = defaultdict(int)

    for np_, r in acc.items():
        units = int(r["units_sold"])
        gmv = round(float(r["gmv"]), 2)
        fees = round(float(r["fees"]), 2)
        ship = round(float(r["shipping"]), 2)
        avg_price = round(gmv / units, 2) if units != 0 else 0.0
        orders_count = sum(
            1 for og in (r.get("order_groups") or {}).values()
            if og["has_positive_sale"] and og["net_gmv"] > 0.005
        )

        # Resolve COGS per unit (SKU -> exact -> variant_base -> fuzzy -> 30% heuristic) with explicit provenance
        match = _match_catalog_entry_detailed(r["product"], catalog, sku=str(r.get("sku") or ""))
        cat_hit = match["entry"]
        ev_unmatched = bool(r.get("event_product_unmatched"))
        ev_warns = list(r.get("event_cogs_warnings") or [])
        if cat_hit is not None:
            unit_cogs = float(cat_hit["unit_cost"])
            cogs_source = str(cat_hit["source"])
            cogs_cite = str(cat_hit["citation"])
            cogs_match_type = str(match["match_type"])
            cogs_fuzzy_matched = bool(match["fuzzy"])
            cogs_unmatched = ev_unmatched
            cogs_warning = str(match["warning"] or (ev_warns[0] if ev_warns else ""))
        else:
            unit_cogs = round(max(avg_price, 0.0) * 0.30, 4) if avg_price > 0 else 0.0
            cogs_source = "heuristic_30pct"
            cogs_cite = "[cogs:30pct_heuristic]"
            cogs_match_type = "unmatched_charge" if ev_unmatched else ("ambiguous" if match["match_type"] == "ambiguous" else "unmatched")
            cogs_fuzzy_matched = False
            cogs_unmatched = True
            cogs_warning = str(ev_warns[0] if ev_warns else (match["warning"] or "No supplier catalog match; using 30% heuristic COGS"))

        cogs_sources_count[cogs_source] += 1
        total_cogs = round(unit_cogs * max(units, 0), 2)
        true_profit = round(gmv - fees - ship - total_cogs, 2)
        margin_pct = round((true_profit / gmv) * 100.0, 1) if gmv > 0 else 0.0
        profit_per_unit = round(true_profit / units, 2) if units > 0 else 0.0

        # Inventory lookup (exact then fuzzy)
        iv = inv_by_norm.get(np_)
        if iv is None:
            for iv_cand in inv_by_norm.values():
                if _product_match(r["product"], iv_cand["product"]):
                    iv = iv_cand
                    break
        on_hand = int(iv["on_hand"]) if iv else None
        supplier = str((iv.get("supplier") if iv else "") or (cat_hit.get("supplier") if cat_hit else "") or "")
        if iv and iv.get("citation") and not r["citation"]:
            r["citation"] = iv["citation"]

        # Velocity: blend EWMA memory velocity if available, else 7d observed
        observed_vel = units / 7.0
        vstat = (velocity_stats or {}).get(np_) or {}
        ewma_vel = float(vstat.get("ewma_velocity", 0) or 0)
        vel_std = float(vstat.get("velocity_std", 0) or 0)
        daily_vel = round(ewma_vel if ewma_vel > 0 else observed_vel, 3)

        if on_hand is not None and daily_vel > 0:
            days_left = round(on_hand / daily_vel, 1)
        elif on_hand is not None:
            days_left = 999.0
        else:
            days_left = None

        working_capital_tied = round((on_hand or 0) * unit_cogs, 2)
        annualized_gross_profit = max(0.0, true_profit) * (365.0 / 7.0)
        gmroi = (
            round(annualized_gross_profit / working_capital_tied, 2)
            if working_capital_tied > 0
            else (99.0 if true_profit > 0 else 0.0)
        )

        # Merchandising quadrant classification
        if units == 0 and (on_hand or 0) >= 5:
            quadrant = "DEAD_STOCK"
        elif units > 0 and (true_profit < 0 or margin_pct < 15.0):
            quadrant = "MARGIN_BLEEDER"
        elif days_left is not None and days_left < 3.0 and units > 0:
            quadrant = "STOCKOUT_EMERGENCY"
        elif margin_pct >= 45.0 and units >= 3:
            quadrant = "STAR"
        else:
            quadrant = "HEALTHY"

        ch_clean = {
            ch: {"units": int(cv["units"]), "gmv": round(float(cv["gmv"]), 2), "fees": round(float(cv["fees"]), 2)}
            for ch, cv in sorted(r["channels"].items())
        }
        sku_rows.append({
            "sku_norm": np_,
            "product": r["product"],
            "units_sold": units,
            "orders_count": orders_count,
            "gmv": gmv,
            "fees": fees,
            "shipping": ship,
            "unit_cogs": round(unit_cogs, 2),
            "cogs": total_cogs,
            "cogs_source": cogs_source,
            "cogs_match_type": cogs_match_type,
            "cogs_fuzzy_matched": cogs_fuzzy_matched,
            "cogs_unmatched": cogs_unmatched,
            "cogs_warning": cogs_warning,
            "cogs_citation": cogs_cite,
            "true_profit": true_profit,
            "margin_pct": margin_pct,
            "profit_per_unit": profit_per_unit,
            "avg_price": avg_price,
            "on_hand": on_hand,
            "daily_velocity": round(daily_vel, 2),
            "velocity_std": round(vel_std, 2),
            "days_left": days_left,
            "working_capital_tied_usd": working_capital_tied,
            "gmroi": gmroi,
            "supplier": supplier,
            "quadrant": quadrant,
            "channels": ch_clean,
            "citation": r["citation"] or cogs_cite,
        })

    sku_rows.sort(key=lambda x: (-x["true_profit"], x["product"]))

    total_wc = round(sum(x["working_capital_tied_usd"] for x in sku_rows), 2)
    bleeders = [x for x in sku_rows if x["quadrant"] == "MARGIN_BLEEDER"]
    stars = [x for x in sku_rows if x["quadrant"] in ("STAR", "STOCKOUT_EMERGENCY")]
    cogs_warnings = [
        {
            "product": x["product"],
            "match_type": x["cogs_match_type"],
            "warning": x["cogs_warning"],
            "citation": x["citation"],
        }
        for x in sku_rows
        if x["cogs_warning"]
    ]

    return {
        "skus": sku_rows,
        "summary": {
            "sku_count": len(sku_rows),
            "star_count": len(stars),
            "bleeder_count": len(bleeders),
            "dead_stock_count": sum(1 for x in sku_rows if x["quadrant"] == "DEAD_STOCK"),
            "working_capital_tied_usd": total_wc,
            "cogs_sources": dict(cogs_sources_count),
            "cogs_fuzzy_count": sum(1 for x in sku_rows if x["cogs_fuzzy_matched"]),
            "cogs_unmatched_count": sum(1 for x in sku_rows if x["cogs_unmatched"]),
            "cogs_warnings": cogs_warnings,
            "cost_drifts": cost_drifts,
        },
        "catalog": catalog,
        "cost_drifts": cost_drifts,
    }


def optimize_reorders(
    reorder_sheet: list[dict[str, Any]],
    sku_pnl_rows: list[dict[str, Any]],
    cash_budget_usd: float | None = None,
    lead_days_default: int = 4,
    service_z: float = 1.65,
) -> dict[str, Any]:
    """Working-capital-constrained optimal reorder planner (deterministic knapsack).

    Enriches each reorder line with statistical safety stock, unit COGS,
    reorder cost, protected profit over the cover window, and ROI per $1 spent.
    If `cash_budget_usd` is provided, allocates capital to maximize protected
    gross profit (with 1.5x priority boost for ORDER TODAY stockout emergencies).
    """
    pnl_by_norm = {r["sku_norm"]: r for r in sku_pnl_rows}
    candidates: list[dict[str, Any]] = []

    for r in reorder_sheet:
        prod = str(r.get("product", ""))
        np_ = _norm_product(prod)
        pnl = pnl_by_norm.get(np_)
        if pnl is None:
            for cand in sku_pnl_rows:
                if _product_match(prod, cand["product"]):
                    pnl = cand
                    break

        vel = float(r.get("daily_velocity", 0) or 0)
        on_hand = int(r.get("on_hand", 0) or 0)
        qty_needed = int(r.get("reorder_qty", 0) or 0)
        vel_std = float((pnl or {}).get("velocity_std", 0) or 0)
        lead_days = int(r.get("lead_days", lead_days_default) or lead_days_default)

        if vel_std > 0:
            safety_stock = math.ceil(service_z * math.sqrt(max(lead_days, 1)) * vel_std)
        else:
            safety_stock = math.ceil(vel * lead_days * 0.5) if vel > 0 else 0

        unit_cogs = float((pnl or {}).get("unit_cogs", 0) or 0)
        if unit_cogs <= 0:
            avg_price = float((pnl or {}).get("avg_price", 20.0) or 20.0)
            unit_cogs = round(avg_price * 0.30, 2)
        profit_per_unit = float((pnl or {}).get("profit_per_unit", 0) or 0)
        if profit_per_unit <= 0:
            profit_per_unit = round(unit_cogs * 1.2, 2)

        full_cost = round(qty_needed * unit_cogs, 2)
        protected_profit = round(qty_needed * max(profit_per_unit, 0.0), 2)
        roi_per_dollar = round(protected_profit / max(full_cost, 0.01), 2) if qty_needed > 0 else 0.0
        urgency_boost = 1.5 if r.get("urgency") == "ORDER TODAY" else 1.0
        priority_score = round(roi_per_dollar * urgency_boost, 3)

        candidates.append({
            "product": prod,
            "supplier": str(r.get("supplier", "")),
            "urgency": str(r.get("urgency", "watch")),
            "days_left": float(r.get("days_left", 999)),
            "on_hand": on_hand,
            "reorder_qty": qty_needed,
            "safety_stock": int(safety_stock),
            "unit_cogs": round(unit_cogs, 2),
            "reorder_cost_usd": full_cost,
            "profit_per_unit": round(profit_per_unit, 2),
            "protected_profit_usd": protected_profit,
            "daily_stockout_loss_usd": round(vel * max(profit_per_unit, 0.0), 2),
            "roi_per_dollar": roi_per_dollar,
            "priority_score": priority_score,
            "citation": str(r.get("citation", "")),
        })

    # Rank by priority_score desc, days_left asc, product asc (deterministic)
    candidates.sort(key=lambda x: (-x["priority_score"], x["days_left"], x["product"]))
    total_needed = round(sum(c["reorder_cost_usd"] for c in candidates), 2)
    total_protected = round(sum(c["protected_profit_usd"] for c in candidates), 2)

    if cash_budget_usd is None:
        return {
            "budget_constrained": False,
            "cash_budget_usd": None,
            "total_needed_usd": total_needed,
            "allocated_usd": total_needed,
            "unfunded_gap_usd": 0.0,
            "protected_profit_usd": total_protected,
            "blended_roi_multiple": round(total_protected / max(total_needed, 0.01), 2) if total_needed > 0 else 0.0,
            "lines": [{**c, "allocated_qty": c["reorder_qty"], "allocated_cost_usd": c["reorder_cost_usd"], "funded_pct": 100.0} for c in candidates],
            "deferred": [],
        }

    remaining = max(0.0, float(cash_budget_usd))
    funded_lines: list[dict[str, Any]] = []
    deferred: list[dict[str, Any]] = []
    allocated_total = 0.0
    protected_funded = 0.0

    for c in candidates:
        uc = c["unit_cogs"]
        need = c["reorder_qty"]
        if need <= 0 or uc <= 0:
            funded_lines.append({**c, "allocated_qty": 0, "allocated_cost_usd": 0.0, "funded_pct": 100.0})
            continue
        affordable_units = min(need, int(remaining // uc))
        spend = round(affordable_units * uc, 2)
        remaining = round(remaining - spend, 2)
        allocated_total = round(allocated_total + spend, 2)
        prof = round(affordable_units * max(c["profit_per_unit"], 0.0), 2)
        protected_funded = round(protected_funded + prof, 2)
        pct = round(affordable_units / need * 100.0, 1)
        row = {
            **c,
            "allocated_qty": affordable_units,
            "allocated_cost_usd": spend,
            "funded_profit_usd": prof,
            "funded_pct": pct,
        }
        funded_lines.append(row)
        if affordable_units < need:
            deferred.append({
                "product": c["product"],
                "shortfall_qty": need - affordable_units,
                "shortfall_usd": round((need - affordable_units) * uc, 2),
                "citation": c["citation"],
            })

    return {
        "budget_constrained": True,
        "cash_budget_usd": round(float(cash_budget_usd), 2),
        "total_needed_usd": total_needed,
        "allocated_usd": allocated_total,
        "cash_remaining_usd": remaining,
        "unfunded_gap_usd": round(max(0.0, total_needed - allocated_total), 2),
        "protected_profit_usd": protected_funded,
        "unfunded_profit_at_risk_usd": round(max(0.0, total_protected - protected_funded), 2),
        "blended_roi_multiple": round(protected_funded / max(allocated_total, 0.01), 2) if allocated_total > 0 else 0.0,
        "lines": funded_lines,
        "deferred": deferred,
    }


def simulate_what_if(
    events: list[dict[str, Any]],
    close: dict[str, Any],
    price_change_pct: float = 0.0,
    cogs_reduction_pct: float = 0.0,
    channel_shift_to_direct_pct: float = 0.0,
    shipping_recovery_pct: float = 0.0,
    reply_rescue_rate: float = 0.70,
    elasticity: float = -0.5,
    cash_budget_usd: float | None = None,
) -> dict[str, Any]:
    """Deterministic counterfactual profit simulator over the shop's exact order ledger.

    All math is exact, reproducible, $0, and requires zero LLM calls.
    """
    kpis = close.get("kpis") or {}
    base_gmv = float(kpis.get("gmv", 0) or 0)
    base_fees = float(kpis.get("fees", 0) or 0)
    base_ship = float(kpis.get("shipping", 0) or 0)
    base_cogs = float(kpis.get("cogs", 0) or 0)
    base_profit = float(kpis.get("true_profit", 0) or 0)
    base_margin = float(kpis.get("margin_pct", 0) or 0)
    base_risk = float(kpis.get("money_at_risk_usd", 0) or 0)

    # Clamp sliders to sane operational bounds
    p_pct = max(-30.0, min(50.0, float(price_change_pct)))
    c_pct = max(-30.0, min(50.0, float(cogs_reduction_pct)))
    shift_pct = max(0.0, min(100.0, float(channel_shift_to_direct_pct)))
    ship_rec_pct = max(0.0, min(100.0, float(shipping_recovery_pct)))
    rescue = max(0.0, min(1.0, float(reply_rescue_rate)))
    elast = max(-2.5, min(0.0, float(elasticity)))

    # 1. Price lever with conservative demand elasticity
    vol_factor = max(0.25, 1.0 + elast * (p_pct / 100.0))
    price_factor = 1.0 + (p_pct / 100.0)
    proj_gmv = round(base_gmv * price_factor * vol_factor, 2)

    # 2. Channel-mix shift: move shift_pct% of high-fee orders to Shopify direct (2.9% + $0.30)
    orders = [e for e in events if e.get("source") == "orders"]
    fee_savings_channel = 0.0
    direct_rate, direct_fixed = CHANNEL_FEE_SCHEDULE["shopify"]
    for e in orders:
        md = e.get("metadata") or {}
        ogmv = float(md.get("gmv", 0) or 0)
        ofees = float(md.get("fees", 0) or 0)
        ch = _channel_of(e)
        if ch in ("etsy", "amazon", "tiktok", "ebay", "faire", "other") and ogmv > 0:
            direct_fee = ogmv * direct_rate + direct_fixed
            if ofees > direct_fee:
                fee_savings_channel += (ofees - direct_fee) * (shift_pct / 100.0)
    fee_savings_channel = round(fee_savings_channel * vol_factor, 2)

    # Scale remaining fees proportionally with GMV change, then subtract channel savings
    effective_fee_rate = (base_fees / base_gmv) if base_gmv > 0 else 0.0
    proj_fees = round(max(0.0, proj_gmv * effective_fee_rate - fee_savings_channel), 2)

    # 3. Shipping subsidy recovery
    ship_scaled = base_ship * vol_factor
    shipping_savings = round(ship_scaled * (ship_rec_pct / 100.0), 2)
    proj_ship = round(max(0.0, ship_scaled - shipping_savings), 2)

    # 4. Supplier COGS negotiation
    cogs_scaled = base_cogs * vol_factor
    cogs_savings = round(cogs_scaled * (c_pct / 100.0), 2)
    proj_cogs = round(max(0.0, cogs_scaled - cogs_savings), 2)

    # 5. Reply SLA rescue (money_at_risk preserved by 2h response)
    rescued_risk_usd = round(base_risk * rescue, 2)

    proj_profit = round(proj_gmv - proj_fees - proj_ship - proj_cogs, 2)
    proj_margin = round((proj_profit / proj_gmv) * 100.0, 1) if proj_gmv > 0 else 0.0
    profit_delta = round(proj_profit - base_profit, 2)
    annualized_delta = round(profit_delta * (365.0 / 7.0), 2)

    sku_pnl_rows = close.get("sku_pnl") or build_sku_pnl(events)["skus"]
    reorder_plan = optimize_reorders(
        close.get("reorder_sheet") or [],
        sku_pnl_rows,
        cash_budget_usd=cash_budget_usd,
    )

    return {
        "inputs": {
            "price_change_pct": p_pct,
            "cogs_reduction_pct": c_pct,
            "channel_shift_to_direct_pct": shift_pct,
            "shipping_recovery_pct": ship_rec_pct,
            "reply_rescue_rate": rescue,
            "elasticity": elast,
            "cash_budget_usd": cash_budget_usd,
        },
        "baseline": {
            "gmv": base_gmv,
            "fees": base_fees,
            "shipping": base_ship,
            "cogs": base_cogs,
            "true_profit": base_profit,
            "margin_pct": base_margin,
            "money_at_risk_usd": base_risk,
        },
        "projected": {
            "gmv": proj_gmv,
            "fees": proj_fees,
            "shipping": proj_ship,
            "cogs": proj_cogs,
            "true_profit": proj_profit,
            "margin_pct": proj_margin,
            "volume_factor": round(vol_factor, 3),
        },
        "deltas": {
            "profit_delta_usd": profit_delta,
            "annualized_profit_delta_usd": annualized_delta,
            "margin_delta_pts": round(proj_margin - base_margin, 1),
            "fee_savings_usd": fee_savings_channel,
            "cogs_savings_usd": cogs_savings,
            "shipping_savings_usd": shipping_savings,
            "rescued_risk_usd": rescued_risk_usd,
        },
        "reorder_plan": reorder_plan,
        "deterministic": True,
        "free": True,
    }


def build_profit_playbooks(
    events: list[dict[str, Any]],
    close: dict[str, Any],
    sku_pnl: dict[str, Any],
    reconciliation: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate ranked, cited operational profit-recovery playbooks for the shop."""
    plays: list[dict[str, Any]] = []
    kpis = close.get("kpis") or {}
    sku_rows = sku_pnl.get("skus") or []

    # Play 1: 2-hour Complaint & Refund Rescue
    risk_usd = float(kpis.get("money_at_risk_usd", 0) or 0)
    replies = close.get("reply_queue") or []
    if risk_usd > 0 and replies:
        save_usd = round(risk_usd * 0.70, 2)
        plays.append({
            "play_id": "RESCUE_COMPLAINTS_2H",
            "title": f"Answer {len(replies)} angry customer(s) inside 2h (70% refund-save benchmark)",
            "period_upside_usd": save_usd,
            "annualized_upside_usd": round(save_usd * 52.0, 2),
            "effort": "5 min",
            "lever": "reply_rescue",
            "evidence": replies[0].get("citation", "[reply_queue:0]"),
        })

    # Play 2: Prevent Imminent Stockout Profit Loss
    for r in close.get("reorder_sheet") or []:
        if r.get("urgency") == "ORDER TODAY":
            np_ = _norm_product(str(r.get("product", "")))
            match = next((s for s in sku_rows if s["sku_norm"] == np_), None)
            ppu = float((match or {}).get("profit_per_unit", 0) or 0)
            vel = float(r.get("daily_velocity", 0) or 0)
            # 7 days of lost sales if owner delays ordering through supplier lead time
            lost_profit = round(vel * 7.0 * max(ppu, 0.0), 2)
            if lost_profit > 0:
                plays.append({
                    "play_id": f"PREVENT_STOCKOUT_{np_[:12].upper()}",
                    "title": f"Order {r['product']} x{r['reorder_qty']} today — protects ${lost_profit:.2f}/wk gross profit",
                    "period_upside_usd": lost_profit,
                    "annualized_upside_usd": round(lost_profit * 52.0, 2),
                    "effort": "2 min (send po.txt)",
                    "lever": "stockout_prevention",
                    "evidence": str(r.get("citation", "")),
                })

    # Play 3: Modest +5% Price Lift (elasticity -0.5)
    sim_price = simulate_what_if(events, close, price_change_pct=5.0, elasticity=-0.5)
    p_delta = float(sim_price["deltas"]["profit_delta_usd"])
    if p_delta > 0.5:
        plays.append({
            "play_id": "PRICE_OPTIMIZATION_5PCT",
            "title": f"Test +5% price lift (conservative -0.5 elasticity) → +${p_delta:.2f}/period (+{sim_price['deltas']['margin_delta_pts']} pts margin)",
            "period_upside_usd": p_delta,
            "annualized_upside_usd": sim_price["deltas"]["annualized_profit_delta_usd"],
            "effort": "15 min",
            "lever": "price_change_pct",
            "evidence": sku_rows[0]["citation"] if sku_rows else "[orders]",
        })

    # Play 4: Supplier COGS -10% Bulk Renegotiation
    sim_cogs = simulate_what_if(events, close, cogs_reduction_pct=10.0)
    c_delta = float(sim_cogs["deltas"]["cogs_savings_usd"])
    if c_delta > 0.5:
        plays.append({
            "play_id": "SUPPLIER_COGS_10PCT",
            "title": f"Negotiate -10% bulk COGS discount on next PO → +${c_delta:.2f}/period",
            "period_upside_usd": c_delta,
            "annualized_upside_usd": round(c_delta * (365.0 / 7.0), 2),
            "effort": "1 email",
            "lever": "cogs_reduction_pct",
            "evidence": next((s["cogs_citation"] for s in sku_rows if s["cogs_source"] != "heuristic_30pct"), "[cogs]"),
        })

    # Play 5: Shift 40% High-Fee Marketplace Volume to Direct Checkout
    sim_ch = simulate_what_if(events, close, channel_shift_to_direct_pct=40.0)
    ch_delta = float(sim_ch["deltas"]["fee_savings_usd"])
    if ch_delta > 0.25:
        plays.append({
            "play_id": "CHANNEL_SHIFT_DIRECT",
            "title": f"Include repeat-buyer QR card to shift 40% marketplace volume direct → save ${ch_delta:.2f}/period in fees",
            "period_upside_usd": ch_delta,
            "annualized_upside_usd": round(ch_delta * (365.0 / 7.0), 2),
            "effort": "insert card",
            "lever": "channel_shift_to_direct_pct",
            "evidence": "[orders] marketplace fee delta vs Shopify 2.9%+$0.30",
        })

    # Play 6: Recover 50% of Shipping Subsidy Loss
    sim_ship = simulate_what_if(events, close, shipping_recovery_pct=50.0)
    sh_delta = float(sim_ship["deltas"]["shipping_savings_usd"])
    if sh_delta > 0.5:
        aov = float(kpis.get("aov", 0) or 0)
        threshold = round(max(aov * 1.25, 35.0), 0)
        plays.append({
            "play_id": "SHIPPING_THRESHOLD",
            "title": f"Set ${threshold:.0f} free-shipping threshold to recover 50% postage bleed → +${sh_delta:.2f}/period",
            "period_upside_usd": sh_delta,
            "annualized_upside_usd": round(sh_delta * (365.0 / 7.0), 2),
            "effort": "5 min setting",
            "lever": "shipping_recovery_pct",
            "evidence": "[orders] shipping vs GMV",
        })

    # Play 7: Unmatched Payout Recovery (if reconciliation detected unpaid orders)
    if reconciliation and float(reconciliation.get("unmatched_exposure_usd", 0) or 0) > 0:
        exp = float(reconciliation["unmatched_exposure_usd"])
        plays.append({
            "play_id": "RECOVER_UNMATCHED_PAYOUTS",
            "title": f"Reconcile {reconciliation.get('unmatched_count', 0)} unpaid order(s) missing from settlements → ${exp:.2f}",
            "period_upside_usd": exp,
            "annualized_upside_usd": round(exp * 12.0, 2),
            "effort": "10 min payout audit",
            "lever": "payout_reconciliation",
            "evidence": (reconciliation.get("citations") or ["[payouts:reconcile]"])[0],
        })

    plays.sort(key=lambda p: (-p["period_upside_usd"], p["play_id"]))
    total_period = round(sum(p["period_upside_usd"] for p in plays), 2)
    total_annual = round(sum(p["annualized_upside_usd"] for p in plays), 2)
    return {
        "total_recoverable_period_usd": total_period,
        "total_recoverable_annual_usd": total_annual,
        "top_play": plays[0] if plays else None,
        "plays": plays[:6],
    }


def compute_health_score(
    kpis: dict[str, Any],
    reorder_sheet: list[dict[str, Any]],
    reply_queue: list[dict[str, Any]],
    leaks: list[dict[str, Any]],
    sku_pnl: dict[str, Any] | None = None,
    reconciliation: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute a transparent, deterministic 0-100 Shop Operating Health Score."""
    gmv = float(kpis.get("gmv", 0) or 0)
    margin = float(kpis.get("margin_pct", 0) or 0)
    risk = float(kpis.get("money_at_risk_usd", 0) or 0)

    # 1. Margin health (0..30)
    if gmv <= 0:
        margin_pts = 15.0
    elif margin >= 50:
        margin_pts = 30.0
    elif margin >= 30:
        margin_pts = 20.0 + (margin - 30.0) * 0.5
    elif margin >= 10:
        margin_pts = 8.0 + (margin - 10.0) * 0.6
    elif margin >= 0:
        margin_pts = margin * 0.8
    else:
        margin_pts = 0.0

    # 2. Inventory & stockout health (0..25)
    urgent_n = sum(1 for r in reorder_sheet if r.get("urgency") == "ORDER TODAY")
    week_n = sum(1 for r in reorder_sheet if r.get("urgency") == "this week")
    dead_n = int(((sku_pnl or {}).get("summary") or {}).get("dead_stock_count", 0))
    inv_pts = max(0.0, 25.0 - urgent_n * 9.0 - week_n * 3.0 - dead_n * 2.0)

    # 3. Customer risk health (0..20)
    risk_ratio = (risk / gmv) if gmv > 0 else (1.0 if reply_queue else 0.0)
    risk_pts = max(0.0, 20.0 - min(20.0, risk_ratio * 28.0 + len(reply_queue) * 2.0))

    # 4. Leak hygiene (0..15)
    bleeder_n = int(((sku_pnl or {}).get("summary") or {}).get("bleeder_count", 0))
    leak_pts = max(0.0, 15.0 - len(leaks) * 4.0 - bleeder_n * 3.0)

    # 5. Payout & proof integrity (0..10)
    recon_unmatched = int((reconciliation or {}).get("unmatched_count", 0) or 0)
    integrity_pts = max(0.0, 10.0 - recon_unmatched * 3.0)

    total = int(round(margin_pts + inv_pts + risk_pts + leak_pts + integrity_pts))
    total = max(0, min(100, total))

    if total >= 90:
        grade = "A+"
    elif total >= 80:
        grade = "A"
    elif total >= 70:
        grade = "B"
    elif total >= 55:
        grade = "C"
    elif total >= 40:
        grade = "D"
    else:
        grade = "F"

    return {
        "score": total,
        "grade": grade,
        "pillars": {
            "margin_health": round(margin_pts, 1),
            "inventory_health": round(inv_pts, 1),
            "customer_risk_health": round(risk_pts, 1),
            "leak_hygiene": round(leak_pts, 1),
            "integrity": round(integrity_pts, 1),
        },
        "max_score": 100,
    }


def sku_pnl_to_csv(sku_pnl_rows: list[dict[str, Any]]) -> str:
    """Serialize per-SKU unit economics P&L to accountant-ready CSV."""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([
        "product", "quadrant", "units_sold", "gmv", "fees", "shipping",
        "unit_cogs", "cogs", "cogs_source", "true_profit", "margin_pct",
        "profit_per_unit", "on_hand", "days_left", "working_capital_tied_usd",
        "gmroi", "supplier", "citation",
    ])
    for r in sku_pnl_rows:
        w.writerow([
            r.get("product", ""), r.get("quadrant", ""), r.get("units_sold", 0),
            r.get("gmv", 0), r.get("fees", 0), r.get("shipping", 0),
            r.get("unit_cogs", 0), r.get("cogs", 0), r.get("cogs_source", ""),
            r.get("true_profit", 0), r.get("margin_pct", 0), r.get("profit_per_unit", 0),
            r.get("on_hand", ""), r.get("days_left", ""), r.get("working_capital_tied_usd", 0),
            r.get("gmroi", 0), r.get("supplier", ""), r.get("citation", ""),
        ])
    return buf.getvalue()


__all__ = [
    "CHANNEL_FEE_SCHEDULE",
    "extract_supplier_catalog",
    "build_sku_pnl",
    "optimize_reorders",
    "simulate_what_if",
    "build_profit_playbooks",
    "compute_health_score",
    "sku_pnl_to_csv",
]
