"""Payout reconciliation: match payout rows to order GMVs."""
from __future__ import annotations

from typing import Any

try:
    from ._common import norm_header, parse_money_abs
except Exception:
    from omni_one.connectors._common import norm_header, parse_money_abs  # type: ignore


def _order_id_of(ev: dict[str, Any]) -> str:
    try:
        md = ev.get("metadata") or {}
        oid = str(md.get("order_id") or "").strip()
        if oid and oid != "line1":
            return oid
        eid = str(ev.get("entity_id") or "")
        # entity_id format order:{channel}:{oid}:{line}
        parts = eid.split(":")
        if len(parts) >= 3:
            # join middle parts (oid may contain -)
            return ":".join(parts[2:-1]) if len(parts) > 3 else parts[2]
        return eid
    except Exception:
        return ""


def _gmv_of(ev: dict[str, Any]) -> float:
    try:
        if "metadata" in ev and isinstance(ev.get("metadata"), dict):
            md = ev["metadata"]
            for k in ("gmv", "net"):
                if k in md and isinstance(md[k], (int, float)):
                    return float(md[k])
            v = ev.get("value")
            if isinstance(v, (int, float)):
                return float(v)
            return parse_money_abs(str(v or ""))
        # raw payout row
        norm = {norm_header(str(k)): ("" if v is None else str(v)) for k, v in ev.items()}
        for k in ("gmv", "net", "amount", "total", "gross", "price"):
            if k in norm and norm[k].strip():
                val = parse_money_abs(norm[k])
                if val:
                    return val
        # fallback: largest money in row
        best = 0.0
        for v in ev.values():
            m = parse_money_abs(str(v or ""))
            if m > best:
                best = m
        return best
    except Exception:
        return 0.0


def _fees_of(ev: dict[str, Any]) -> float:
    try:
        if "metadata" in ev and isinstance(ev.get("metadata"), dict):
            f = ev["metadata"].get("fees", 0)
            if isinstance(f, (int, float)):
                return float(f)
            return parse_money_abs(str(f or ""))
        norm = {norm_header(str(k)): ("" if v is None else str(v)) for k, v in ev.items()}
        for k in ("fees", "fee", "commission"):
            if k in norm and norm[k].strip():
                return parse_money_abs(norm[k])
        return 0.0
    except Exception:
        return 0.0


def _payout_id_of(row: dict[str, Any]) -> str:
    try:
        if "metadata" in row and isinstance(row.get("metadata"), dict):
            return _order_id_of(row)
        norm = {norm_header(str(k)): ("" if v is None else str(v)).strip() for k, v in row.items()}
        for k in ("order_id",):
            if k in norm and norm[k]:
                return norm[k]
        # try keys containing order/id
        for raw, v in row.items():
            low = str(raw).lower()
            if "order" in low and v and str(v).strip():
                return str(v).strip()
            if "transaction" in low and v and str(v).strip():
                return str(v).strip()
            if low.strip() in ("id", "charge id", "invoice id") and v and str(v).strip():
                return str(v).strip()
        return ""
    except Exception:
        return ""


def _is_non_order_adjustment(ev: Any) -> bool:
    if not isinstance(ev, dict):
        return False
    md = ev.get("metadata")
    if isinstance(md, dict):
        sig = str(md.get("signal") or "").lower()
        return sig in ("platform_fee", "shipping_cost", "amazon_adjustment")
    return False


def _candidate_ids(ev: dict[str, Any]) -> list[str]:
    ids: list[str] = []
    raw_md = ev.get("metadata")
    md: dict[str, Any] = raw_md if isinstance(raw_md, dict) else {}
    for raw in (
        _payout_id_of(ev),
        str(md.get("referenced_order_id") or "").strip(),
        str(md.get("paypal_txn_id") or "").strip(),
    ):
        if raw:
            ids.append(raw)
            stripped = raw.lstrip("#")
            if stripped and stripped != raw:
                ids.append(stripped)
            low = stripped.lower()
            if low and low not in ids:
                ids.append(low)
    return ids


def reconcile(orders: list[dict[str, Any]], payouts: list[dict[str, Any]]) -> dict[str, Any]:
    """Match payout rows to order GMVs (grouping multi-line orders by order_id).

    orders: canonical order events (with metadata gmv/fees/order_id)
    payouts: canonical events OR raw row dicts (with order ref + amount/net/fees)
    Returns {matched, unmatched, fee_delta, ...} deterministically. Never raises.
    """
    try:
        orders = list(orders or [])
        payouts = list(payouts or [])

        # Index payouts by all normalized candidate IDs & collect non-adjustment payout amounts
        payout_by_id: dict[str, dict[str, Any]] = {}
        payout_amounts: list[float] = []
        payout_total = 0.0
        payout_fees = 0.0
        for p in payouts:
            try:
                if not isinstance(p, dict):
                    continue
                payout_fees += _fees_of(p)
                if _is_non_order_adjustment(p):
                    continue
                g_p = _gmv_of(p)
                payout_total += g_p
                payout_amounts.append(g_p)
                for cid in _candidate_ids(p):
                    payout_by_id.setdefault(cid, p)
            except Exception:
                continue

        # Aggregate payout totals per matched group key too (e.g. charge + refund for same ref order)
        payout_sum_by_id: dict[str, float] = {}
        for p in payouts:
            if not isinstance(p, dict) or _is_non_order_adjustment(p):
                continue
            g_p = _gmv_of(p)
            for cid in _candidate_ids(p):
                payout_sum_by_id[cid] = payout_sum_by_id.get(cid, 0.0) + g_p

        # Group multi-line orders by normalized order_id while preserving unique unkeyed rows
        order_groups: list[tuple[str, float, float, list[str]]] = []
        group_index: dict[str, int] = {}
        non_order_fees = 0.0

        for idx, o in enumerate(orders):
            try:
                if not isinstance(o, dict):
                    continue
                if _is_non_order_adjustment(o):
                    non_order_fees += _fees_of(o)
                    continue
                oid = _order_id_of(o)
                gmv = _gmv_of(o)
                fees = _fees_of(o)
                cands = _candidate_ids(o)
                key = oid.lstrip("#").lower() if oid else f"__row_{idx}"
                if oid and key in group_index:
                    gi = group_index[key]
                    disp, g_acc, f_acc, cid_list = order_groups[gi]
                    for cid in cands:
                        if cid not in cid_list:
                            cid_list.append(cid)
                    order_groups[gi] = (disp, g_acc + gmv, f_acc + fees, cid_list)
                else:
                    group_index[key] = len(order_groups)
                    order_groups.append((oid, gmv, fees, cands))
            except Exception:
                continue

        matched: list[str] = []
        unmatched: list[str] = []
        order_total = 0.0
        order_fees = non_order_fees
        for oid, gmv, fees, cands in order_groups:
            order_total += gmv
            order_fees += fees
            hit = False
            for cid in cands:
                if cid in payout_by_id:
                    hit = True
                    break
            if not hit:
                # amount match within 1 cent (abs comparison for refunds / grouped payout totals)
                for pa in payout_amounts:
                    try:
                        if abs(abs(gmv) - abs(pa)) < 0.011 and abs(gmv) > 0:
                            hit = True
                            break
                    except Exception:
                        continue
            label = oid or str(round(gmv, 2))
            if hit:
                matched.append(label)
            else:
                unmatched.append(label)

        fee_delta = round(order_fees - payout_fees, 2)
        return {
            "matched": sorted(matched),
            "unmatched": sorted(unmatched),
            "fee_delta": fee_delta,
            "order_total": round(order_total, 2),
            "payout_total": round(payout_total, 2),
            "order_fees": round(order_fees, 2),
            "payout_fees": round(payout_fees, 2),
            "matched_count": len(matched),
            "unmatched_count": len(unmatched),
        }
    except Exception:
        return {"matched": [], "unmatched": [], "fee_delta": 0.0,
                "order_total": 0.0, "payout_total": 0.0,
                "order_fees": 0.0, "payout_fees": 0.0,
                "matched_count": 0, "unmatched_count": 0}
