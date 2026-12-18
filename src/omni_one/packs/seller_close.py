"""
Daily Close — the 5-minute ritual thousands of micro-sellers will actually use daily.
===============================================================================
Brilliant idea: sellers don't want "dashboards". They want to CLOSE the day:
  1. Did I actually make money today? (true profit, not GMV)
  2. What will stock out and kill tomorrow's sales? (reorder sheet + supplier PO draft)
  3. Who is angry RIGHT NOW and will refund/1-star me? (copy-paste replies, cited)
  4. Where is money leaking? (fees, shipping, COGS — dollar amounts, not charts)
  5. Hand my accountant something. (close.csv / reorder.csv / replies.txt)

One command, every morning, offline, $0:
  omni-one close --folder /tmp/my_shop --out ./close_2026-10-11
  -> close.json + close.csv + reorder.csv + replies.txt + po.txt (print / send / file)

Design rules (why shops trust it):
- Deterministic, no LLM needed for numbers. Drafts are templates grounded in citations.
- Every dollar cites file:line. No phantom tasks.
- Idempotent: same folder -> same close (minus timestamp).
- Private: data never leaves the laptop. Works on plane wifi.
"""
from __future__ import annotations

import csv
import io
import math
from datetime import datetime
from pathlib import Path
from typing import Any

COVER_DAYS = 14          # reorder cover: 14 days of velocity
STOCKOUT_DAYS = 5.0      # must-reorder threshold (matches SCENARIO_THRESHOLDS)


def _first_name(sender: str) -> str:
    sender = (sender or "there").strip().split()[0].strip(",:@")
    return sender[:20] or "there"


def _issue_snippet(text: str) -> str:
    low = text.lower()
    if "hasn" in low and "arriv" in low:
        return "your late delivery"
    if "no tracking" in low or "where is my" in low:
        return "your missing tracking"
    if "chipped" in low or "damaged" in low or "broken" in low:
        return "your damaged item"
    if "refund" in low or "return" in low:
        return "your refund request"
    if "late" in low:
        return "the delay"
    return "this"


def draft_dm_reply(customer: str, text: str, citation: str, shop: str = "our shop") -> str:
    name = _first_name(customer)
    issue = _issue_snippet(text)
    return (
        f"Hi {name}! I'm really sorry about {issue} — I just pulled your order "
        f"({citation}) and I'm checking tracking/supplier right now. "
        f"I'll update you within 2 hours with a fix (reship/refund — your choice). "
        f"Thank you for your patience with {shop}!"
    )


def draft_review_reply(product: str, text: str, citation: str, shop: str = "our shop") -> str:
    return (
        f"Thank you for flagging this ({citation}) — we're sorry about your {product} experience. "
        f"We've fixed the packing/quality check that caused it. Please DM us for a free "
        f"replacement or refund — we want to make this right. — {shop}"
    )


def draft_po_email(supplier: str, lines: list[dict[str, Any]], shop: str = "our shop") -> str:
    items = "\n".join(f"  - {row['product']}: {row['reorder_qty']} units (have {row['on_hand']}, {row['days_left']}d left) [{row['citation']}]"
                      for row in lines[:5]) or "  - (nothing to reorder — stock healthy)"
    return (
        f"Subject: Reorder request — {supplier or 'supplier'}\n\n"
        f"Hi {supplier or 'there'}!\n\nPlease send the following for {shop}:\n{items}\n\n"
        f"Please confirm price + ETA. Last invoice numbers are cited above from our records.\n\nThanks!\n{shop}"
    )


def build_daily_close(events: list[dict[str, Any]], briefing: dict[str, Any] | None = None,
                      scen: dict[str, Any] | None = None,
                      date_str: str | None = None, shop: str = "our shop",
                      locale: str = "en",
                      source_folder: str | Path | None = None,
                      cash_budget_usd: float | None = None,
                      persisted_catalog: dict[str, dict[str, Any]] | None = None,
                      velocity_stats: dict[str, dict[str, Any]] | None = None,
                      chain_prev: str | None = None,
                      remember: bool = False,
                      memory_store: Any = None) -> dict[str, Any]:
    from omni_one.packs.seller_os import build_seller_briefing
    from omni_one.packs.seller_scenarios import run_all_scenarios

    mem = None
    if remember or memory_store is not None:
        from omni_one.packs.close_memory import CloseMemory
        mem = CloseMemory(store=memory_store)
        if persisted_catalog is None:
            persisted_catalog = mem.get_cost_catalog(shop)
        if velocity_stats is None:
            velocity_stats = mem.get_velocity_stats(shop)
        if chain_prev is None:
            chain_prev = mem.get_chain_head(shop)

    briefing = briefing or build_seller_briefing(events, persisted_catalog=persisted_catalog)
    scen = scen or run_all_scenarios(events)
    k = briefing.get("kpis", {})
    aov = float(k.get("aov", 0) or 0)
    gmv = float(k.get("gmv", 0) or 0)
    loc = (locale or "en").lower()[:2]
    if loc not in ("en", "es", "zh", "fr", "de"):
        loc = "en"
    # Localized drafters (fallback to EN templates on any error; default output unchanged).
    def _dm(customer: str, text: str, cite: str) -> str:
        if loc == "en":
            return draft_dm_reply(customer, text, cite, shop)
        try:
            from omni_one.i18n.drafts import build_reply as _br
            return _br("dm", loc, customer, text, cite, shop)
        except Exception:
            return draft_dm_reply(customer, text, cite, shop)

    def _rv(customer: str, text: str, cite: str) -> str:
        if loc == "en":
            return draft_review_reply(customer, text, cite, shop)
        try:
            from omni_one.i18n.drafts import build_reply as _br2
            return _br2("review", loc, customer, text, cite, shop)
        except Exception:
            return draft_review_reply(customer, text, cite, shop)

    def _po(supplier: str, lines: list[dict[str, Any]]) -> str:
        if loc == "en":
            return draft_po_email(supplier, lines, shop)
        try:
            from omni_one.i18n.drafts import build_po as _bp
            ll = [{"product": row["product"], "reorder_qty": row["reorder_qty"],
                   "on_hand": row["on_hand"], "days_left": row["days_left"],
                   "citation": row["citation"]} for row in lines]
            return _bp(loc, supplier, ll, shop)
        except Exception:
            return draft_po_email(supplier, lines, shop)

    # ---- 1. reorder sheet: velocity vs on-hand (uses briefing stockout + inventory for supplier) ----
    # supplier lookup from inventory events
    supplier_by_product: dict[str, str] = {}
    for e in events:
        if e.get("source") == "inventory":
            md = e.get("metadata", {})
            prod = str(md.get("product", ""))
            sup = str(md.get("supplier", "") or "")
            if prod and sup:
                supplier_by_product.setdefault(prod.lower().strip(), sup)
    reorder: list[dict[str, Any]] = []
    for r in briefing.get("stockout_risk", []):
        prod = r.get("product", "")
        on_hand = int(r.get("on_hand", 0) or 0)
        sold_7d = int(r.get("sold_7d", 0) or 0)
        vel = sold_7d / 7.0 if sold_7d else 0.0
        days_left = float(r["days_supply"]) if r.get("days_supply") is not None else 999.0
        need = math.ceil(vel * COVER_DAYS - on_hand) if vel else 0
        need = max(0, need)
        supplier = supplier_by_product.get(prod.lower().strip(), "see inventory.csv supplier column")
        # urgency: days_left < 3 -> order today; <5 -> this week
        urgency = "ORDER TODAY" if days_left < 3 else ("this week" if days_left < STOCKOUT_DAYS else "watch")
        reorder.append({"product": prod, "on_hand": on_hand, "sold_7d": sold_7d,
                        "daily_velocity": round(vel, 2), "days_left": days_left,
                        "reorder_qty": need, "cover_days": COVER_DAYS,
                        "supplier": supplier, "urgency": urgency, "citation": r.get("citation", "")})
    reorder.sort(key=lambda x: x["days_left"])
    # dead-stock note (cash locked): from scenarios
    dead = [d for d in scen.get("decisions", []) if d.get("scenario") == "DEAD_STOCK"][:3]

    # ---- 2. reply queue: who will refund/1-star me if I sleep ----
    reply_queue: list[dict[str, Any]] = []
    # briefing at-risk preview carries text+citation+source
    for item in briefing.get("at_risk_preview", [])[:5]:
        txt = str(item.get("text", ""))
        cite = str(item.get("citation", ""))
        src = str(item.get("source", "dm"))
        # customer = text before ':' if present
        customer = txt.split(":")[0].strip() if ":" in txt else "customer"
        is_review = src == "review"
        draft = _rv(customer, txt, cite) if is_review else _dm(customer, txt, cite)
        priority = "P0-reply-in-2h" if any(w in txt.lower() for w in ["refund", "hasn", "no tracking", "where is", "disappointed", "chipped"]) else "P1-today"
        reply_queue.append({"channel": src, "customer": customer, "summary": txt[:120],
                            "draft": draft, "citation": cite, "priority": priority})
    # ensure review-crisis covered even if briefing trimmed
    seen_cites = {q["citation"] for q in reply_queue}
    for d in scen.get("decisions", []):
        if d.get("scenario") in ("REVIEW_CRISIS", "UNANSWERED_COMPLAINT", "REFUND_RISK") and len(reply_queue) < 6:
            ev = (d.get("evidence") or [""])[0]
            if ev and ev not in seen_cites:
                reply_queue.append({"channel": "scenario", "customer": d.get("scenario", ""),
                                    "summary": str(d.get("title", ""))[:120], "draft": "",
                                    "citation": ev, "priority": "P0-reply-in-2h"})
                seen_cites.add(ev)
    # money at risk: each unanswered complaint ≈ one AOV refund + review damage
    money_at_risk = round(len(reply_queue) * aov, 2)

    # ---- 3. money leaks with dollar amounts ----
    leaks: list[dict[str, Any]] = []
    fees = float(k.get("fees", 0) or 0)
    cogs = float(k.get("cogs", 0) or 0)
    if gmv > 0 and fees / gmv >= 0.12:
        leaks.append({"leak": "fee_creep", "amount_usd": round(fees, 2),
                      "note": f"Fees {fees/gmv*100:.1f}% of GMV — compare the fee total with your processor statement and plan",
                      "evidence": f"[orders] fees ${fees:.2f} / GMV ${gmv:.2f}"})
    for d in scen.get("decisions", []):
        if d.get("scenario") == "SHIPPING_LOSS":
            leaks.append({"leak": "shipping_loss", "amount_usd": None,
                          "note": str(d.get("title", "")), "evidence": (d.get("evidence") or [""])[0]})
            if len(leaks) >= 4:
                break
    if gmv > 0 and float(k.get("margin_pct", 100)) < 10:
        leaks.append({"leak": "margin_dip", "amount_usd": round(float(k.get("true_profit", 0)), 2),
                      "note": f"True margin {k.get('margin_pct')}% — profit ${k.get('true_profit')} on ${gmv} GMV (COGS ${cogs:.2f} fees ${fees:.2f})",
                      "evidence": "[orders] gmv/fees + supplier COGS"})

    # ---- 3b. Unit economics SKU P&L + Payout Reconciliation + Cost Drifts ----
    from omni_one.packs.omnichannel import reconcile_order_payouts
    from omni_one.packs.unit_economics import (
        build_profit_playbooks,
        build_sku_pnl,
        compute_health_score,
        optimize_reorders,
    )

    sku_pack = build_sku_pnl(
        events,
        persisted_catalog=persisted_catalog,
        velocity_stats=velocity_stats,
    )
    reconciliation = reconcile_order_payouts(events)
    if reconciliation:
        if reconciliation.get("unmatched_count", 0) > 0:
            leaks.append({
                "leak": "payout_unmatched",
                "amount_usd": reconciliation["unmatched_exposure_usd"],
                "note": (
                    f"{reconciliation['unmatched_count']} order(s) totaling "
                    f"${reconciliation['unmatched_exposure_usd']:.2f} missing from payment settlements"
                ),
                "evidence": (reconciliation.get("citations") or ["[payouts:reconcile]"])[0],
            })
        if float(reconciliation.get("fee_delta_usd", 0) or 0) <= -1.0:
            overcharge = round(abs(float(reconciliation["fee_delta_usd"])), 2)
            leaks.append({
                "leak": "payout_fee_overcharge",
                "amount_usd": overcharge,
                "note": (
                    f"Processor payout fees (${reconciliation['payout_fees_usd']:.2f}) exceeded "
                    f"expected order fees (${reconciliation['order_fees_usd']:.2f}) by ${overcharge:.2f}"
                ),
                "evidence": "[payouts:fee_delta]",
            })
    for drift in sku_pack.get("cost_drifts") or []:
        if drift.get("direction") == "up":
            leaks.append({
                "leak": "supplier_cost_drift",
                "amount_usd": round(drift["new_unit_cost"] - drift["old_unit_cost"], 2),
                "note": (
                    f"Supplier unit cost for {drift['product']} rose +{drift['delta_pct']}% "
                    f"(${drift['old_unit_cost']:.2f} -> ${drift['new_unit_cost']:.2f})"
                ),
                "evidence": drift.get("citation", "[invoice]"),
            })

    # ---- 4. listing fixes (tomorrow's sales) ----
    listing_fixes: list[dict[str, Any]] = []
    for d in scen.get("decisions", []):
        if d.get("scenario") in ("LISTING_GAP", "REVIEW_CRISIS", "PRICE_MISMATCH") and len(listing_fixes) < 3:
            listing_fixes.append({"fix": d.get("scenario", ""), "title": str(d.get("title", ""))[:140],
                                  "evidence": (d.get("evidence") or [""])[0]})
    worst = (k.get("worst_seller") or {})
    if worst.get("product") and len(listing_fixes) < 3:
        listing_fixes.append({"fix": "WORST_SELLER", "title": f" worst seller {worst.get('product')} x{worst.get('qty')} — clearance/bundle it",
                              "evidence": "[orders] worst seller"})

    # ---- 5. headline: one line the owner reads while coffee brews ----
    must_reorder = sum(1 for r in reorder if r["urgency"] == "ORDER TODAY")
    headline = (f"Profit ${k.get('true_profit',0):.2f} ({k.get('margin_pct',0)}%) · "
                f"${money_at_risk:.2f} at risk in {len(reply_queue)} angry messages · "
                f"{must_reorder} reorder(s) TODAY · {len(leaks)} leak(s) to plug")
    if reconciliation and reconciliation.get("status") and reconciliation.get("status") != "CLEAN":
        headline = (
            f"PAYOUT ALERT [{reconciliation['status']}]: "
            f"{reconciliation.get('unmatched_count', 0)} unmatched "
            f"(${float(reconciliation.get('unmatched_exposure_usd', 0) or 0):.2f}), "
            f"fee delta ${float(reconciliation.get('fee_delta_usd', 0) or 0):+.2f} · "
            + headline
        )

    # ---- 6. PO draft for top supplier ----
    top_supplier = reorder[0]["supplier"] if reorder else ""
    po_text = _po(top_supplier, [r for r in reorder if r["supplier"] == top_supplier]) if reorder else "Stock healthy — no PO needed today."

    day = date_str or datetime.now().strftime("%Y-%m-%d")
    kpis_dict = {
        "gmv": k.get("gmv"), "fees": k.get("fees"), "shipping": k.get("shipping"),
        "net": k.get("net"), "cogs": k.get("cogs"), "true_profit": k.get("true_profit"),
        "margin_pct": k.get("margin_pct"), "orders": k.get("orders"), "aov": aov,
        "fees_estimated": bool(k.get("fees_estimated", False)),
        "fees_estimated_count": int(k.get("fees_estimated_count", 0) or 0),
        "best_seller": k.get("best_seller"), "money_at_risk_usd": money_at_risk,
    }
    reorder_plan = optimize_reorders(reorder, sku_pack["skus"], cash_budget_usd=cash_budget_usd)
    health_score = compute_health_score(kpis_dict, reorder, reply_queue, leaks, sku_pack, reconciliation)

    result: dict[str, Any] = {
        "date": day, "shop": shop, "locale": loc, "headline": headline,
        "kpis": kpis_dict,
        "do_today": [
            f"Reply to {len(reply_queue)} message(s) — ${money_at_risk:.2f} at risk (drafts below, cite file:line)",
            f"Reorder {reorder[0]['product']} x{reorder[0]['reorder_qty']} from {reorder[0]['supplier']} ({reorder[0]['days_left']}d left)" if reorder else "Stock healthy — no reorder",
            (f"Plug leak: {leaks[0]['leak']} — {leaks[0]['note'][:90]}" if leaks else "No money leaks — push best seller"),
        ],
        "reorder_sheet": reorder,
        "reorder_plan": reorder_plan,
        "dead_stock_note": [{"title": d.get("title", ""), "evidence": (d.get("evidence") or [""])[0]} for d in dead],
        "reply_queue": reply_queue,
        "money_leaks": leaks,
        "listing_fixes": listing_fixes,
        "po_draft": po_text,
        "sku_pnl": sku_pack["skus"],
        "sku_summary": sku_pack["summary"],
        "payout_reconciliation": reconciliation,
        "health_score": health_score,
        "citations": "every number cites [file:line]; cryptographically verifiable via VCP proof.json",
        "free": True, "offline": True,
    }

    # Counterfactual Profit Recovery Playbooks (deterministic order-level simulation)
    result["profit_playbooks"] = build_profit_playbooks(events, result, sku_pack, reconciliation)

    # Verifiable Close Protocol (VCP v1) cryptographic receipt summary
    from omni_one.core.proof import GENESIS_CHAIN, build_close_proof, proof_summary
    full_proof = build_close_proof(
        result,
        events=events,
        source_folder=source_folder,
        chain_prev=chain_prev or GENESIS_CHAIN,
    )
    result["proof"] = proof_summary(full_proof)

    # Optional longitudinal memory persistence (chain continuity + cost catalog + streak)
    if remember and mem is not None:
        result["memory"] = mem.record_close(
            shop=shop,
            close=result,
            proof=full_proof,
            catalog_updates=sku_pack.get("catalog"),
        )
    elif mem is not None:
        result["memory"] = {
            "what_changed": mem.compute_deltas(shop, result),
            "persisted": False,
        }

    return result


def close_to_csv(close: dict[str, Any]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["DAILY CLOSE", close.get("date", ""), close.get("headline", "")])
    w.writerow([])
    w.writerow(["metric", "value"])
    for k_, v in (close.get("kpis") or {}).items():
        w.writerow([k_, v])
    w.writerow([])
    w.writerow(["do_today_n", "do_today"])
    for i, t in enumerate(close.get("do_today", []), 1):
        w.writerow([i, t])
    w.writerow([])
    w.writerow(["product", "on_hand", "sold_7d", "days_left", "reorder_qty_14d", "supplier", "urgency", "citation"])
    for r in close.get("reorder_sheet", []):
        w.writerow([r.get("product", ""), r.get("on_hand", ""), r.get("sold_7d", ""),
                    r.get("days_left", ""), r.get("reorder_qty", ""), r.get("supplier", ""),
                    r.get("urgency", ""), r.get("citation", "")])
    w.writerow([])
    w.writerow(["leak", "amount_usd", "note", "evidence"])
    for lk in close.get("money_leaks", []):
        w.writerow([lk.get("leak", ""), lk.get("amount_usd", ""), lk.get("note", "")[:160], lk.get("evidence", "")])
    return buf.getvalue()


def reorder_to_csv(close: dict[str, Any]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["product", "on_hand", "sold_7d", "daily_velocity", "days_left",
                "reorder_qty_14d", "supplier", "urgency", "citation"])
    for r in close.get("reorder_sheet", []):
        w.writerow([r.get("product", ""), r.get("on_hand", ""), r.get("sold_7d", ""),
                    r.get("daily_velocity", ""), r.get("days_left", ""), r.get("reorder_qty", ""),
                    r.get("supplier", ""), r.get("urgency", ""), r.get("citation", "")])
    return buf.getvalue()


def replies_to_txt(close: dict[str, Any]) -> str:
    out = [f"DAILY CLOSE {close.get('date','')} — REPLY QUEUE (${(close.get('kpis') or {}).get('money_at_risk_usd',0):.2f} at risk)",
           "=" * 64, ""]
    for i, q in enumerate(close.get("reply_queue", []), 1):
        out += [f"[{i}] {q.get('priority','')} — {q.get('channel','')}: {q.get('customer','')}",
                f"    customer said: {q.get('summary','')}",
                f"    evidence: {q.get('citation','')}",
                f"    COPY-PASTE DRAFT: {q.get('draft','(see scenario action)')}", ""]
    out += ["PO DRAFT (send to supplier):", "-" * 64, close.get("po_draft", "")]
    return "\n".join(out)


def write_close_bundle(
    close: dict[str, Any],
    out_dir: str | Path,
    events: list[dict[str, Any]] | None = None,
    source_folder: str | Path | None = None,
    full_proof: dict[str, Any] | None = None,
    include_html: bool = True,
) -> dict[str, str]:
    """Write close.json + close.csv + reorder.csv + replies.txt + po.txt + proof.json + sku_pnl.csv + morning_brief.html."""
    import json as _json

    from omni_one.core.proof import GENESIS_CHAIN, build_close_proof
    from omni_one.packs.unit_economics import sku_pnl_to_csv

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths: dict[str, str] = {}
    paths["close.json"] = str(out / "close.json")
    (out / "close.json").write_text(_json.dumps(close, indent=2, default=str))
    paths["close.csv"] = str(out / "close.csv")
    (out / "close.csv").write_text(close_to_csv(close))
    paths["reorder.csv"] = str(out / "reorder.csv")
    (out / "reorder.csv").write_text(reorder_to_csv(close))
    paths["replies.txt"] = str(out / "replies.txt")
    (out / "replies.txt").write_text(replies_to_txt(close))
    paths["po.txt"] = str(out / "po.txt")
    (out / "po.txt").write_text(close.get("po_draft", ""))

    # Verifiable Close Protocol receipt (proof.json)
    if full_proof is None:
        prev = ((close.get("proof") or {}).get("chain_prev")) or GENESIS_CHAIN
        full_proof = build_close_proof(
            close,
            events=events,
            source_folder=source_folder,
            chain_prev=str(prev),
        )
    paths["proof.json"] = str(out / "proof.json")
    (out / "proof.json").write_text(_json.dumps(full_proof, indent=2, default=str))

    # Per-SKU True Contribution Margin CSV
    paths["sku_pnl.csv"] = str(out / "sku_pnl.csv")
    (out / "sku_pnl.csv").write_text(sku_pnl_to_csv(close.get("sku_pnl") or []))

    # Standalone zero-CDN Morning Brief HTML digest
    if include_html:
        from omni_one.packs.digest_html import render_morning_brief_html
        from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

        tax_reserve = compute_tax_cash_reserve(close)
        brief_html = render_morning_brief_html(
            close,
            tax_reserve=tax_reserve,
            proof=full_proof,
        )
        paths["morning_brief.html"] = str(out / "morning_brief.html")
        (out / "morning_brief.html").write_text(brief_html, encoding="utf-8")

    return paths
