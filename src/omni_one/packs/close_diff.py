"""
Cryptographic Close Diff & Profit Variance Bridge (`git diff` for Financial Closes).
====================================================================================
Pure deterministic sidecar that compares any two Omni-One close bundles
(`close_a` -> `close_b`) without mutating either input:

  1. Exact Profit Variance Bridge (exact `Decimal` integer-cent math):
     Decomposes `true_profit_delta_usd` into GMV change, platform/payment fee
     impact, outbound shipping impact, COGS impact, and any unexplained
     `bridge_residual_usd` (always `<= $0.01` on consistent closes), plus
     margin variance in basis points (`margin_delta_bps`), orders, AOV, and
     money-at-risk deltas.
  2. Per-SKU Profit & Margin Movers:
     Compares `sku_pnl` / `unit_economics` across closes into sorted
     `top_gainers`, `top_decliners`, `added_skus`, and `removed_skus`.
  3. Reorder & Operational Deltas:
     Tracks `newly_urgent_reorders`, `resolved_reorders`, `reply_queue_delta`,
     and `leaks_delta`.
  4. VCP Cryptographic Chain Audit:
     Verifies `proof_a.chain_hash` vs `proof_b.chain_prev` to classify
     `CHAIN_INTACT`, `CHAIN_BROKEN`, or `UNLINKED` alongside Merkle roots and
     close digests.

Zero third-party deps, zero LLM arithmetic, offline, $0.
"""
from __future__ import annotations

import math
import re
import shutil
import tempfile
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from omni_one.core.proof import GENESIS_CHAIN

_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)
_TEN_THOUSAND = Decimal(10000)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def _to_cents(value: Any) -> int:
    """Convert numeric input to exact integer cents using `ROUND_HALF_UP`."""
    if value is None or isinstance(value, bool):
        return 0
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return 0
        dec = Decimal(str(value))
    else:
        raw = str(value).strip().replace(",", "")
        if not raw:
            return 0
        try:
            dec = Decimal(raw)
        except (InvalidOperation, ValueError):
            return 0
    if dec.is_nan() or dec.is_infinite():
        return 0
    return int(dec.quantize(_CENT, rounding=ROUND_HALF_UP) * _HUNDRED)


def _cents_to_usd(cents: int) -> float:
    return float(Decimal(cents) / _HUNDRED)


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _norm_key(name: Any) -> str:
    cleaned = _NON_ALNUM_RE.sub(" ", str(name or "").strip().lower())
    return " ".join(cleaned.split())


def _safe_int(value: Any) -> int:
    if value is None or isinstance(value, bool):
        return 0
    try:
        fval = float(value)
        if math.isnan(fval) or math.isinf(fval):
            return 0
        return int(round(fval))
    except (TypeError, ValueError):
        return 0


def _margin_bps(kpis: dict[str, Any], gmv_c: int, profit_c: int) -> Decimal:
    """Return profit margin in exact basis points (1% == 100 bps)."""
    if gmv_c > 0:
        return (Decimal(profit_c) * _TEN_THOUSAND) / Decimal(gmv_c)
    raw = kpis.get("margin_pct")
    if raw is not None and not isinstance(raw, bool):
        try:
            if isinstance(raw, float) and (math.isnan(raw) or math.isinf(raw)):
                return Decimal(0)
            return Decimal(str(raw)) * _HUNDRED
        except (InvalidOperation, ValueError):
            return Decimal(0)
    return Decimal(0)


def _aov_cents(kpis: dict[str, Any], gmv_c: int, orders: int) -> int:
    raw = kpis.get("aov")
    if raw is not None and not isinstance(raw, bool):
        return _to_cents(raw)
    if orders > 0:
        return _to_cents(Decimal(gmv_c) / (Decimal(orders) * _HUNDRED))
    return 0


def _extract_sku_rows(close: dict[str, Any]) -> list[dict[str, Any]]:
    raw = close.get("sku_pnl")
    if isinstance(raw, list) and raw:
        return [r for r in raw if isinstance(r, dict)]
    ue = close.get("unit_economics")
    if isinstance(ue, list):
        return [r for r in ue if isinstance(r, dict)]
    if isinstance(ue, dict):
        nested = ue.get("skus")
        if isinstance(nested, list):
            return [r for r in nested if isinstance(r, dict)]
    return []


def _build_sku_map(close: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Aggregate SKU P&L rows keyed by normalized product name."""
    out: dict[str, dict[str, Any]] = {}
    for row in _extract_sku_rows(close):
        raw_name = str(row.get("product") or row.get("name") or row.get("sku_norm") or "").strip()
        key = _norm_key(row.get("sku_norm") or raw_name)
        if not key:
            continue
        display_name = raw_name or key
        gmv_c = _to_cents(row.get("gmv", 0))
        profit_raw = row.get("true_profit")
        if profit_raw is None:
            profit_raw = row.get("profit", 0)
        profit_c = _to_cents(profit_raw)
        units = _safe_int(row.get("units_sold", row.get("units", 0)))
        margin_raw = row.get("margin_pct")

        if key in out:
            cur = out[key]
            cur["gmv_c"] += gmv_c
            cur["profit_c"] += profit_c
            cur["units"] += units
            cur["has_explicit_margin"] = False
        else:
            explicit_margin: float | None = None
            if margin_raw is not None and not isinstance(margin_raw, bool):
                try:
                    mf = float(margin_raw)
                    if not (math.isnan(mf) or math.isinf(mf)):
                        explicit_margin = round(mf, 1)
                except (TypeError, ValueError):
                    explicit_margin = None
            out[key] = {
                "product": display_name,
                "sku_norm": key,
                "gmv_c": gmv_c,
                "profit_c": profit_c,
                "units": units,
                "explicit_margin": explicit_margin,
                "has_explicit_margin": explicit_margin is not None,
            }

    for entry in out.values():
        if entry["has_explicit_margin"] and entry["explicit_margin"] is not None:
            entry["margin_pct"] = float(entry["explicit_margin"])
        elif entry["gmv_c"] > 0:
            pct = (Decimal(entry["profit_c"]) * _HUNDRED) / Decimal(entry["gmv_c"])
            entry["margin_pct"] = float(pct.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
        else:
            entry["margin_pct"] = 0.0
    return out


def _extract_urgent_reorders(close: dict[str, Any]) -> dict[str, str]:
    """Return `{norm_key: product_name}` for `ORDER TODAY` urgent reorders."""
    rows: list[dict[str, Any]] = []
    sheet = close.get("reorder_sheet")
    if isinstance(sheet, list) and sheet:
        rows = [r for r in sheet if isinstance(r, dict)]
    else:
        plan = close.get("reorder_plan")
        if isinstance(plan, dict) and isinstance(plan.get("lines"), list):
            rows = [r for r in plan["lines"] if isinstance(r, dict)]

    urgent: dict[str, str] = {}
    for row in rows:
        if str(row.get("urgency") or "").strip().upper() != "ORDER TODAY":
            continue
        prod = str(row.get("product") or row.get("name") or "").strip()
        key = _norm_key(prod)
        if key and key not in urgent:
            urgent[key] = prod
    return urgent


def _count_list_field(close: dict[str, Any], *keys: str) -> int:
    for key in keys:
        val = close.get(key)
        if isinstance(val, list):
            return len(val)
    return 0


def _audit_vcp_chain(close_a: dict[str, Any], close_b: dict[str, Any]) -> dict[str, Any]:
    """Compare `proof_a.chain_hash` vs `proof_b.chain_prev` for VCP chain continuity."""
    proof_a = _as_dict(close_a.get("proof"))
    proof_b = _as_dict(close_b.get("proof"))

    chain_hash_a = str(proof_a.get("chain_hash") or "").strip()
    chain_prev_b = str(proof_b.get("chain_prev") or "").strip()
    chain_hash_b = str(proof_b.get("chain_hash") or "").strip()
    root_a = str(proof_a.get("evidence_root") or "").strip()
    root_b = str(proof_b.get("evidence_root") or "").strip()
    digest_a = str(proof_a.get("close_digest") or "").strip()
    digest_b = str(proof_b.get("close_digest") or "").strip()

    if not chain_hash_a or not chain_prev_b or chain_prev_b == GENESIS_CHAIN:
        chain_status = "UNLINKED"
        chain_intact = False
        if not chain_hash_a and not chain_prev_b:
            detail = "Neither close includes VCP hash-chain linkage metadata."
        elif chain_prev_b == GENESIS_CHAIN:
            detail = "Close B starts a standalone GENESIS chain and is not chained to Close A."
        else:
            detail = "Missing proof_a.chain_hash or proof_b.chain_prev; closes are unlinked."
    elif chain_prev_b == chain_hash_a:
        chain_status = "CHAIN_INTACT"
        chain_intact = True
        detail = f"Verified unbroken link: proof_b.chain_prev == proof_a.chain_hash ({chain_hash_a[:12]})."
    else:
        chain_status = "CHAIN_BROKEN"
        chain_intact = False
        detail = (
            f"Chain mismatch: proof_a.chain_hash={chain_hash_a[:12]} != "
            f"proof_b.chain_prev={chain_prev_b[:12]}."
        )

    return {
        "chain_status": chain_status,
        "chain_intact": chain_intact,
        "root_a": root_a,
        "root_b": root_b,
        "digest_a": digest_a,
        "digest_b": digest_b,
        "chain_hash_a": chain_hash_a,
        "chain_prev_b": chain_prev_b,
        "chain_hash_b": chain_hash_b,
        "detail": detail,
    }


def _fmt_signed_usd(val: float) -> str:
    sign = "+" if val >= 0 else "-"
    return f"{sign}${abs(val):,.2f}"


def _fmt_signed_int(val: int) -> str:
    sign = "+" if val >= 0 else ""
    return f"{sign}{val}"


def diff_closes(
    close_a: dict[str, Any],
    close_b: dict[str, Any],
    *,
    label_a: str = "",
    label_b: str = "",
) -> dict[str, Any]:
    """Compare two close bundles (`close_a` -> `close_b`) and compute an exact variance bridge.

    Pure sidecar: never mutates `close_a` or `close_b`.
    """
    date_a = str(close_a.get("date") or "").strip()
    date_b = str(close_b.get("date") or "").strip()
    shop_a = str(close_a.get("shop") or "").strip()
    shop_b = str(close_b.get("shop") or "").strip()
    lbl_a = str(label_a or date_a or "close_a").strip()
    lbl_b = str(label_b or date_b or "close_b").strip()

    kpis_a = _as_dict(close_a.get("kpis"))
    kpis_b = _as_dict(close_b.get("kpis"))

    # ---- 1. Exact Profit Variance Bridge (integer-cent Decimal math) ----
    gmv_a_c = _to_cents(kpis_a.get("gmv", 0))
    gmv_b_c = _to_cents(kpis_b.get("gmv", 0))
    fees_a_c = _to_cents(kpis_a.get("fees", 0))
    fees_b_c = _to_cents(kpis_b.get("fees", 0))
    ship_a_c = _to_cents(kpis_a.get("shipping", 0))
    ship_b_c = _to_cents(kpis_b.get("shipping", 0))
    cogs_a_c = _to_cents(kpis_a.get("cogs", 0))
    cogs_b_c = _to_cents(kpis_b.get("cogs", 0))

    tp_a_c = (
        _to_cents(kpis_a["true_profit"])
        if ("true_profit" in kpis_a and kpis_a["true_profit"] is not None)
        else (gmv_a_c - fees_a_c - ship_a_c - cogs_a_c)
    )
    tp_b_c = (
        _to_cents(kpis_b["true_profit"])
        if ("true_profit" in kpis_b and kpis_b["true_profit"] is not None)
        else (gmv_b_c - fees_b_c - ship_b_c - cogs_b_c)
    )

    gmv_delta_c = gmv_b_c - gmv_a_c
    fees_impact_c = -(fees_b_c - fees_a_c)
    ship_impact_c = -(ship_b_c - ship_a_c)
    cogs_impact_c = -(cogs_b_c - cogs_a_c)
    tp_delta_c = tp_b_c - tp_a_c
    bridge_residual_c = tp_delta_c - (gmv_delta_c + fees_impact_c + ship_impact_c + cogs_impact_c)

    margin_a_bps = _margin_bps(kpis_a, gmv_a_c, tp_a_c)
    margin_b_bps = _margin_bps(kpis_b, gmv_b_c, tp_b_c)
    margin_delta_bps = int((margin_b_bps - margin_a_bps).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    margin_a_pct = float((margin_a_bps / _HUNDRED).quantize(_CENT, rounding=ROUND_HALF_UP))
    margin_b_pct = float((margin_b_bps / _HUNDRED).quantize(_CENT, rounding=ROUND_HALF_UP))
    margin_delta_pct = float(((margin_b_bps - margin_a_bps) / _HUNDRED).quantize(_CENT, rounding=ROUND_HALF_UP))

    orders_a = _safe_int(kpis_a.get("orders", 0))
    orders_b = _safe_int(kpis_b.get("orders", 0))
    orders_delta = orders_b - orders_a

    aov_a_c = _aov_cents(kpis_a, gmv_a_c, orders_a)
    aov_b_c = _aov_cents(kpis_b, gmv_b_c, orders_b)
    aov_delta_c = aov_b_c - aov_a_c

    risk_a_c = _to_cents(kpis_a.get("money_at_risk_usd", 0))
    risk_b_c = _to_cents(kpis_b.get("money_at_risk_usd", 0))
    risk_delta_c = risk_b_c - risk_a_c

    profit_bridge: dict[str, Any] = {
        "gmv_a_usd": _cents_to_usd(gmv_a_c),
        "gmv_b_usd": _cents_to_usd(gmv_b_c),
        "gmv_delta_usd": _cents_to_usd(gmv_delta_c),
        "fees_a_usd": _cents_to_usd(fees_a_c),
        "fees_b_usd": _cents_to_usd(fees_b_c),
        "fees_impact_usd": _cents_to_usd(fees_impact_c),
        "shipping_a_usd": _cents_to_usd(ship_a_c),
        "shipping_b_usd": _cents_to_usd(ship_b_c),
        "shipping_impact_usd": _cents_to_usd(ship_impact_c),
        "cogs_a_usd": _cents_to_usd(cogs_a_c),
        "cogs_b_usd": _cents_to_usd(cogs_b_c),
        "cogs_impact_usd": _cents_to_usd(cogs_impact_c),
        "true_profit_a_usd": _cents_to_usd(tp_a_c),
        "true_profit_b_usd": _cents_to_usd(tp_b_c),
        "true_profit_delta_usd": _cents_to_usd(tp_delta_c),
        "bridge_residual_usd": _cents_to_usd(bridge_residual_c),
        "margin_a_pct": margin_a_pct,
        "margin_b_pct": margin_b_pct,
        "margin_delta_pct": margin_delta_pct,
        "margin_delta_bps": margin_delta_bps,
        "orders_a": orders_a,
        "orders_b": orders_b,
        "orders_delta": orders_delta,
        "aov_a_usd": _cents_to_usd(aov_a_c),
        "aov_b_usd": _cents_to_usd(aov_b_c),
        "aov_delta_usd": _cents_to_usd(aov_delta_c),
        "money_at_risk_a_usd": _cents_to_usd(risk_a_c),
        "money_at_risk_b_usd": _cents_to_usd(risk_b_c),
        "money_at_risk_delta_usd": _cents_to_usd(risk_delta_c),
    }

    # ---- 2. SKU Movers ----
    skus_a = _build_sku_map(close_a)
    skus_b = _build_sku_map(close_b)
    all_keys = sorted(set(skus_a) | set(skus_b))

    sku_rows: list[dict[str, Any]] = []
    added_skus: list[str] = []
    removed_skus: list[str] = []

    for key in all_keys:
        sa = skus_a.get(key)
        sb = skus_b.get(key)
        product = str((sb or sa or {}).get("product") or key)

        gmv_a_sku = int(sa["gmv_c"]) if sa else 0
        gmv_b_sku = int(sb["gmv_c"]) if sb else 0
        prof_a_sku = int(sa["profit_c"]) if sa else 0
        prof_b_sku = int(sb["profit_c"]) if sb else 0
        margin_a_sku = float(sa["margin_pct"]) if sa else 0.0
        margin_b_sku = float(sb["margin_pct"]) if sb else 0.0
        units_a_sku = int(sa["units"]) if sa else 0
        units_b_sku = int(sb["units"]) if sb else 0

        profit_delta_sku = _cents_to_usd(prof_b_sku - prof_a_sku)
        gmv_delta_sku = _cents_to_usd(gmv_b_sku - gmv_a_sku)
        margin_delta_sku = round(margin_b_sku - margin_a_sku, 1)

        if sa is None:
            status = "added"
            added_skus.append(product)
        elif sb is None:
            status = "removed"
            removed_skus.append(product)
        elif profit_delta_sku > 0:
            status = "gained"
        elif profit_delta_sku < 0:
            status = "declined"
        else:
            status = "unchanged"

        sku_rows.append(
            {
                "product": product,
                "sku_norm": key,
                "gmv_a_usd": _cents_to_usd(gmv_a_sku),
                "gmv_b_usd": _cents_to_usd(gmv_b_sku),
                "gmv_delta_usd": gmv_delta_sku,
                "profit_a_usd": _cents_to_usd(prof_a_sku),
                "profit_b_usd": _cents_to_usd(prof_b_sku),
                "profit_delta_usd": profit_delta_sku,
                "margin_a_pct": margin_a_sku,
                "margin_b_pct": margin_b_sku,
                "margin_delta_pct": margin_delta_sku,
                "units_a": units_a_sku,
                "units_b": units_b_sku,
                "units_delta": units_b_sku - units_a_sku,
                "status": status,
            }
        )

    top_gainers = sorted(
        (r for r in sku_rows if r["profit_delta_usd"] > 0),
        key=lambda r: (-float(r["profit_delta_usd"]), -float(r["gmv_delta_usd"]), str(r["product"])),
    )
    top_decliners = sorted(
        (r for r in sku_rows if r["profit_delta_usd"] < 0),
        key=lambda r: (float(r["profit_delta_usd"]), float(r["gmv_delta_usd"]), str(r["product"])),
    )
    sku_all = sorted(
        sku_rows,
        key=lambda r: (-abs(float(r["profit_delta_usd"])), str(r["product"])),
    )

    sku_movers: dict[str, Any] = {
        "top_gainers": top_gainers,
        "top_decliners": top_decliners,
        "all": sku_all,
        "added_skus": sorted(added_skus),
        "removed_skus": sorted(removed_skus),
    }

    # ---- 3. Reorder & Operational Deltas ----
    urgent_a = _extract_urgent_reorders(close_a)
    urgent_b = _extract_urgent_reorders(close_b)
    newly_urgent_reorders = sorted(urgent_b[k] for k in set(urgent_b) - set(urgent_a))
    resolved_reorders = sorted(urgent_a[k] for k in set(urgent_a) - set(urgent_b))

    reply_queue_a = _count_list_field(close_a, "reply_queue")
    reply_queue_b = _count_list_field(close_b, "reply_queue")
    reply_queue_delta = reply_queue_b - reply_queue_a

    leaks_a = _count_list_field(close_a, "money_leaks", "leaks")
    leaks_b = _count_list_field(close_b, "money_leaks", "leaks")
    leaks_delta = leaks_b - leaks_a

    operations: dict[str, Any] = {
        "newly_urgent_reorders": newly_urgent_reorders,
        "resolved_reorders": resolved_reorders,
        "urgent_reorders_a": sorted(urgent_a.values()),
        "urgent_reorders_b": sorted(urgent_b.values()),
        "reply_queue_a": reply_queue_a,
        "reply_queue_b": reply_queue_b,
        "reply_queue_delta": reply_queue_delta,
        "leaks_a": leaks_a,
        "leaks_b": leaks_b,
        "leaks_delta": leaks_delta,
    }

    # ---- 4. VCP Cryptographic Chain Audit ----
    vcp_chain = _audit_vcp_chain(close_a, close_b)

    # ---- 5. Concise 1-line Executive Headline ----
    profit_str = _fmt_signed_usd(profit_bridge["true_profit_delta_usd"])
    gmv_str = _fmt_signed_usd(profit_bridge["gmv_delta_usd"])
    bps_str = f"{_fmt_signed_int(margin_delta_bps)} bps"
    n_urgent = len(newly_urgent_reorders)
    reorder_word = "reorder" if n_urgent == 1 else "reorders"
    headline = (
        f"{lbl_a} -> {lbl_b}: Profit {profit_str} ({bps_str}) · "
        f"GMV {gmv_str} · {n_urgent} newly urgent {reorder_word} · "
        f"{vcp_chain['chain_status']}"
    )

    return {
        "label_a": lbl_a,
        "label_b": lbl_b,
        "shop_a": shop_a,
        "shop_b": shop_b,
        "date_a": date_a,
        "date_b": date_b,
        "headline": headline,
        "profit_bridge": profit_bridge,
        "sku_movers": sku_movers,
        "operations": operations,
        "vcp_chain": vcp_chain,
        "deterministic": True,
        "free": True,
        "offline": True,
    }


def make_demo_diff_pair() -> tuple[dict[str, Any], dict[str, Any]]:
    """Build a deterministic 2-day demo close pair where Day 2 is VCP hash-chained to Day 1.

    Demonstrates realistic GMV growth, fee & shipping movements, supplier COGS drift,
    gaining vs declining SKUs, resolved vs newly urgent stockouts, and verified
    `CHAIN_INTACT` cryptographic linkage.
    """
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_os import (
        build_seller_briefing,
        ingest_seller_folder,
        make_seller_demo_folder,
    )
    from omni_one.packs.seller_scenarios import run_all_scenarios

    shop = "Maya Craft Studio"

    with tempfile.TemporaryDirectory(prefix="omni_demo_diff_") as tmp:
        root = Path(tmp)
        day1_dir = root / "day1"
        day2_dir = root / "day2"

        make_seller_demo_folder(day1_dir, seed=42)
        ev1, _ = ingest_seller_folder(day1_dir)
        day1 = build_daily_close(
            ev1,
            build_seller_briefing(ev1),
            run_all_scenarios(ev1),
            date_str="2026-10-10",
            shop=shop,
            source_folder=day1_dir,
            chain_prev=GENESIS_CHAIN,
        )

        shutil.copytree(day1_dir, day2_dir)

        # Day 2 Shopify surge: Ceramic Mug +5 units and Tote Bag Handmade +2 units.
        shopify_csv = day2_dir / "shopify_orders.csv"
        shopify_extra = (
            "#1006,2024-09-13,Ceramic Mug,3,22.00,66.00,,5.00,Hannah\n"
            "#1007,2024-09-13,Ceramic Mug,2,22.00,44.00,,4.00,Ian\n"
            "#1008,2024-09-13,Tote Bag Handmade,2,28.00,56.00,,4.00,Julia\n"
        )
        shopify_csv.write_text(
            shopify_csv.read_text(encoding="utf-8").rstrip("\n") + "\n" + shopify_extra,
            encoding="utf-8",
        )

        # Day 2 Etsy: Knitted Scarf clearance discount + higher fee/shipping -> clear decliner SKU.
        etsy_csv = day2_dir / "etsy_settlement.csv"
        etsy_csv.write_text(
            "order_id,order_date,product,qty,price,fees,shipping,buyer\n"
            "E2001,2024-09-10,Knitted Scarf,1,28.00,4.85,6.50,Eve\n"
            "E2002,2024-09-11,Tote Bag Handmade,2,28.00,3.84,0.00,Frank\n"
            "E2003,2024-09-12,Ceramic Mug,2,22.00,3.06,3.00,Grace\n",
            encoding="utf-8",
        )

        # Day 2 supplier invoice: Canvas tote unit COGS drifts $4.00 -> $4.75 (+18.8%).
        inv_txt = day2_dir / "supplier_invoice_2024-09-10.txt"
        inv_txt.write_text(
            "Acme Textiles\nTote Bag Canvas 50 x 4.75 237.50\nShipping 15.00\nTotal $252.50\n",
            encoding="utf-8",
        )
        inv_ocr = day2_dir / "supplier_invoice_2024-09-10.jpg.txt"
        inv_ocr.write_text(
            "Acme Textiles\nTote Bag Canvas 50 x 4.75 237.50\nTotal $252.50\n",
            encoding="utf-8",
        )

        # Day 2 inventory: Tote Bag restocked (resolved!), Ceramic Mug depleted to 2 (newly urgent!).
        inv_csv = day2_dir / "inventory.csv"
        inv_csv.write_text(
            "sku,product,stock,supplier\n"
            "TB001,Tote Bag Handmade,32,Acme Textiles\n"
            "CM002,Ceramic Mug,2,Clay Co\n"
            "PR003,Print - Botanical,40,Paper Co\n"
            "KS004,Knitted Scarf,8,Wool Co\n",
            encoding="utf-8",
        )

        # Day 2 DMs: Charlie's tracking complaint resolved.
        dm_txt = day2_dir / "instagram_dm.txt"
        dm_txt.write_text(
            "Alice: Hi! My tote bag hasn't arrived yet, ordered 5 days ago. Worried.\n"
            "Shop: Hi Alice, checking tracking — will update in 1h\n"
            "Bob: Amazing mug! Will order again.\n",
            encoding="utf-8",
        )

        ev2, _ = ingest_seller_folder(day2_dir)
        day1_chain_hash = str((day1.get("proof") or {}).get("chain_hash") or GENESIS_CHAIN)
        day2 = build_daily_close(
            ev2,
            build_seller_briefing(ev2),
            run_all_scenarios(ev2),
            date_str="2026-10-11",
            shop=shop,
            source_folder=day2_dir,
            chain_prev=day1_chain_hash,
        )

    return day1, day2


def render_diff_terminal(diff: dict[str, Any]) -> str:
    """Render a crisp ASCII/UTF-8 terminal diff with `+`/`-` profit variance bridge."""
    lbl_a = str(diff.get("label_a") or "close_a")
    lbl_b = str(diff.get("label_b") or "close_b")
    headline = str(diff.get("headline") or "")
    bridge = _as_dict(diff.get("profit_bridge"))
    movers = _as_dict(diff.get("sku_movers"))
    ops = _as_dict(diff.get("operations"))
    vcp = _as_dict(diff.get("vcp_chain"))

    def _marker(val: float) -> str:
        if val > 0:
            return "+"
        if val < 0:
            return "-"
        return " "

    gmv_d = float(bridge.get("gmv_delta_usd", 0.0) or 0.0)
    fees_i = float(bridge.get("fees_impact_usd", 0.0) or 0.0)
    ship_i = float(bridge.get("shipping_impact_usd", 0.0) or 0.0)
    cogs_i = float(bridge.get("cogs_impact_usd", 0.0) or 0.0)
    resid = float(bridge.get("bridge_residual_usd", 0.0) or 0.0)
    tp_a = float(bridge.get("true_profit_a_usd", 0.0) or 0.0)
    tp_b = float(bridge.get("true_profit_b_usd", 0.0) or 0.0)
    tp_d = float(bridge.get("true_profit_delta_usd", 0.0) or 0.0)
    bps = int(bridge.get("margin_delta_bps", 0) or 0)
    ord_b = int(bridge.get("orders_b", 0) or 0)
    ord_d = int(bridge.get("orders_delta", 0) or 0)
    aov_b = float(bridge.get("aov_b_usd", 0.0) or 0.0)
    aov_d = float(bridge.get("aov_delta_usd", 0.0) or 0.0)
    risk_b = float(bridge.get("money_at_risk_b_usd", 0.0) or 0.0)
    risk_d = float(bridge.get("money_at_risk_delta_usd", 0.0) or 0.0)

    bar = "=" * 72
    sep = "-" * 72
    lines: list[str] = [
        bar,
        f"OMNI-ONE CLOSE DIFF | {lbl_a} -> {lbl_b}",
        headline,
        bar,
        "",
        "PROFIT VARIANCE BRIDGE",
        sep,
        f"    {'Starting True Profit (' + lbl_a + ')':<38} ${tp_a:>11,.2f}",
        f"  {_marker(gmv_d)} {'GMV Change':<38} {_fmt_signed_usd(gmv_d):>12}",
        f"  {_marker(fees_i)} {'Platform & Payment Fees Impact':<38} {_fmt_signed_usd(fees_i):>12}",
        f"  {_marker(ship_i)} {'Outbound Shipping Impact':<38} {_fmt_signed_usd(ship_i):>12}",
        f"  {_marker(cogs_i)} {'Cost of Goods Sold Impact':<38} {_fmt_signed_usd(cogs_i):>12}",
    ]
    if abs(resid) > 0.0:
        lines.append(f"  ~ {'Bridge Residual':<38} {_fmt_signed_usd(resid):>12}")
    lines.extend(
        [
            sep,
            f"  = {'Ending True Profit (' + lbl_b + ')':<38} ${tp_b:>11,.2f}  ({_fmt_signed_usd(tp_d)}, {_fmt_signed_int(bps)} bps)",
            "",
            (
                f"KPIs: Orders {ord_b} ({_fmt_signed_int(ord_d)}) | "
                f"AOV ${aov_b:,.2f} ({_fmt_signed_usd(aov_d)}) | "
                f"At Risk ${risk_b:,.2f} ({_fmt_signed_usd(risk_d)})"
            ),
        ]
    )

    gainers = list(movers.get("top_gainers") or [])[:5]
    decliners = list(movers.get("top_decliners") or [])[:5]
    if gainers or decliners:
        lines.extend(["", "SKU MOVERS", sep])
        for g in gainers:
            lines.append(
                f"  + {str(g.get('product', '')):<28} "
                f"Profit {_fmt_signed_usd(float(g.get('profit_delta_usd', 0) or 0)):>10} | "
                f"GMV {_fmt_signed_usd(float(g.get('gmv_delta_usd', 0) or 0)):>10} | "
                f"Margin {float(g.get('margin_delta_pct', 0) or 0):+.1f} pts"
            )
        for d in decliners:
            lines.append(
                f"  - {str(d.get('product', '')):<28} "
                f"Profit {_fmt_signed_usd(float(d.get('profit_delta_usd', 0) or 0)):>10} | "
                f"GMV {_fmt_signed_usd(float(d.get('gmv_delta_usd', 0) or 0)):>10} | "
                f"Margin {float(d.get('margin_delta_pct', 0) or 0):+.1f} pts"
            )

    newly_urgent = list(ops.get("newly_urgent_reorders") or [])
    resolved = list(ops.get("resolved_reorders") or [])
    reply_d = int(ops.get("reply_queue_delta", 0) or 0)
    leaks_d = int(ops.get("leaks_delta", 0) or 0)
    lines.extend(
        [
            "",
            "OPERATIONS & REORDERS",
            sep,
            f"  + Newly Urgent Reorders: {', '.join(newly_urgent) if newly_urgent else 'none'}",
            f"  - Resolved Reorders:     {', '.join(resolved) if resolved else 'none'}",
            f"    Reply Queue Delta: {_fmt_signed_int(reply_d)} | Money Leaks Delta: {_fmt_signed_int(leaks_d)}",
        ]
    )

    status = str(vcp.get("chain_status") or "UNLINKED")
    root_a = str(vcp.get("root_a") or "")[:16] or "(none)"
    root_b = str(vcp.get("root_b") or "")[:16] or "(none)"
    dig_a = str(vcp.get("digest_a") or "")[:16] or "(none)"
    dig_b = str(vcp.get("digest_b") or "")[:16] or "(none)"
    lines.extend(
        [
            "",
            "VCP CRYPTOGRAPHIC CHAIN AUDIT",
            sep,
            f"  Status:   {status} (intact={bool(vcp.get('chain_intact'))})",
            f"  Roots:    {root_a} -> {root_b}",
            f"  Digests:  {dig_a} -> {dig_b}",
            bar,
        ]
    )
    return "\n".join(lines) + "\n"


def render_diff_markdown(diff: dict[str, Any]) -> str:
    """Render a PR/Slack-ready Markdown report with variance bridge & SKU tables."""
    lbl_a = str(diff.get("label_a") or "close_a")
    lbl_b = str(diff.get("label_b") or "close_b")
    headline = str(diff.get("headline") or "")
    bridge = _as_dict(diff.get("profit_bridge"))
    movers = _as_dict(diff.get("sku_movers"))
    ops = _as_dict(diff.get("operations"))
    vcp = _as_dict(diff.get("vcp_chain"))

    lines: list[str] = [
        f"## Omni-One Close Diff: `{lbl_a}` -> `{lbl_b}`",
        "",
        f"> **{headline}**",
        "",
        "### Profit Variance Bridge",
        "",
        f"| Driver | {lbl_a} | {lbl_b} | Profit Impact |",
        "| --- | ---: | ---: | ---: |",
        (
            f"| GMV | ${float(bridge.get('gmv_a_usd', 0) or 0):,.2f} | "
            f"${float(bridge.get('gmv_b_usd', 0) or 0):,.2f} | "
            f"{_fmt_signed_usd(float(bridge.get('gmv_delta_usd', 0) or 0))} |"
        ),
        (
            f"| Platform & Payment Fees | ${float(bridge.get('fees_a_usd', 0) or 0):,.2f} | "
            f"${float(bridge.get('fees_b_usd', 0) or 0):,.2f} | "
            f"{_fmt_signed_usd(float(bridge.get('fees_impact_usd', 0) or 0))} |"
        ),
        (
            f"| Outbound Shipping | ${float(bridge.get('shipping_a_usd', 0) or 0):,.2f} | "
            f"${float(bridge.get('shipping_b_usd', 0) or 0):,.2f} | "
            f"{_fmt_signed_usd(float(bridge.get('shipping_impact_usd', 0) or 0))} |"
        ),
        (
            f"| Cost of Goods Sold (COGS) | ${float(bridge.get('cogs_a_usd', 0) or 0):,.2f} | "
            f"${float(bridge.get('cogs_b_usd', 0) or 0):,.2f} | "
            f"{_fmt_signed_usd(float(bridge.get('cogs_impact_usd', 0) or 0))} |"
        ),
        (
            f"| **True Profit** | **${float(bridge.get('true_profit_a_usd', 0) or 0):,.2f}** | "
            f"**${float(bridge.get('true_profit_b_usd', 0) or 0):,.2f}** | "
            f"**{_fmt_signed_usd(float(bridge.get('true_profit_delta_usd', 0) or 0))}** |"
        ),
        (
            f"| Margin | {float(bridge.get('margin_a_pct', 0) or 0):.2f}% | "
            f"{float(bridge.get('margin_b_pct', 0) or 0):.2f}% | "
            f"{_fmt_signed_int(int(bridge.get('margin_delta_bps', 0) or 0))} bps |"
        ),
        (
            f"| Orders | {int(bridge.get('orders_a', 0) or 0)} | "
            f"{int(bridge.get('orders_b', 0) or 0)} | "
            f"{_fmt_signed_int(int(bridge.get('orders_delta', 0) or 0))} |"
        ),
        (
            f"| AOV | ${float(bridge.get('aov_a_usd', 0) or 0):,.2f} | "
            f"${float(bridge.get('aov_b_usd', 0) or 0):,.2f} | "
            f"{_fmt_signed_usd(float(bridge.get('aov_delta_usd', 0) or 0))} |"
        ),
        (
            f"| Money at Risk | ${float(bridge.get('money_at_risk_a_usd', 0) or 0):,.2f} | "
            f"${float(bridge.get('money_at_risk_b_usd', 0) or 0):,.2f} | "
            f"{_fmt_signed_usd(float(bridge.get('money_at_risk_delta_usd', 0) or 0))} |"
        ),
        f"| Bridge Residual | — | — | {_fmt_signed_usd(float(bridge.get('bridge_residual_usd', 0) or 0))} |",
    ]

    gainers = list(movers.get("top_gainers") or [])[:5]
    decliners = list(movers.get("top_decliners") or [])[:5]
    if gainers or decliners:
        lines.extend(
            [
                "",
                "### SKU Movers",
                "",
                "| Direction | Product | Profit Delta | GMV Delta | Margin Delta |",
                "| --- | --- | ---: | ---: | ---: |",
            ]
        )
        for g in gainers:
            lines.append(
                f"| + Gainer | {g.get('product', '')} | "
                f"{_fmt_signed_usd(float(g.get('profit_delta_usd', 0) or 0))} | "
                f"{_fmt_signed_usd(float(g.get('gmv_delta_usd', 0) or 0))} | "
                f"{float(g.get('margin_delta_pct', 0) or 0):+.1f} pts |"
            )
        for d in decliners:
            lines.append(
                f"| - Decliner | {d.get('product', '')} | "
                f"{_fmt_signed_usd(float(d.get('profit_delta_usd', 0) or 0))} | "
                f"{_fmt_signed_usd(float(d.get('gmv_delta_usd', 0) or 0))} | "
                f"{float(d.get('margin_delta_pct', 0) or 0):+.1f} pts |"
            )

    newly_urgent = list(ops.get("newly_urgent_reorders") or [])
    resolved = list(ops.get("resolved_reorders") or [])
    lines.extend(
        [
            "",
            "### Operations & Reorders",
            "",
            f"- **Newly Urgent Reorders**: {', '.join(newly_urgent) if newly_urgent else 'None'}",
            f"- **Resolved Reorders**: {', '.join(resolved) if resolved else 'None'}",
            f"- **Reply Queue Delta**: `{_fmt_signed_int(int(ops.get('reply_queue_delta', 0) or 0))}`",
            f"- **Money Leaks Delta**: `{_fmt_signed_int(int(ops.get('leaks_delta', 0) or 0))}`",
            "",
            "### VCP Cryptographic Chain Audit",
            "",
            f"- **Chain Status**: `{vcp.get('chain_status', 'UNLINKED')}` (`chain_intact={bool(vcp.get('chain_intact'))}`)",
            f"- **Evidence Roots**: `{str(vcp.get('root_a') or '')[:16] or 'none'}` -> `{str(vcp.get('root_b') or '')[:16] or 'none'}`",
            f"- **Close Digests**: `{str(vcp.get('digest_a') or '')[:16] or 'none'}` -> `{str(vcp.get('digest_b') or '')[:16] or 'none'}`",
        ]
    )
    return "\n".join(lines) + "\n"


__all__ = [
    "diff_closes",
    "make_demo_diff_pair",
    "render_diff_markdown",
    "render_diff_terminal",
]
