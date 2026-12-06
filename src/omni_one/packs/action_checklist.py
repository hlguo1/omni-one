"""
Persistent Per-Shop Action Done-List (Lock-Free Atomic JSON).
=============================================================
Turns a Daily Close's priority replies, urgent reorders, money leaks, and
tax vault transfers into a persistent checklist that remembers what the
owner already handled across days.

Storage:
  <store.data_root>/checklists/<safe_shop_slug>.json
  Written atomically via `atomic_write_json` — zero DuckDB lock contention.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from omni_one.infra.store import LocalStore, atomic_write_json, get_store, safe_shop_slug, stable_id

_PRIORITY_RANK = {"P0": 0, "P1": 1, "P2": 2}
_CATEGORY_RANK = {"reply": 0, "reorder": 1, "leak": 2, "tax": 3}


def _make_item_id(cat: str, title: str, citation: str) -> str:
    return f"chk_{cat}_{stable_id(cat, title, citation)[:8]}"


class ActionChecklist:
    """Persistent per-shop checklist backed by lock-free atomic JSON files."""

    def __init__(self, store: LocalStore | None = None):
        self.store: LocalStore = store if store is not None else get_store()

    def _shop_path(self, shop: str) -> tuple[str, str, Path]:
        shop_key = (shop or "our shop").strip() or "our shop"
        slug = safe_shop_slug(shop_key)
        base = (self.store.data_root / "checklists").resolve()
        target = (base / f"{slug}.json").resolve()
        if target.parent != base:
            raise ValueError(f"Unsafe checklist path for shop {shop_key!r}")
        return shop_key, slug, target

    def _load_raw(self, shop: str) -> tuple[str, Path, list[dict[str, Any]]]:
        shop_key, _, path = self._shop_path(shop)
        if not path.exists():
            return shop_key, path, []
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            items = payload.get("items") if isinstance(payload, dict) else []
            if isinstance(items, list):
                return shop_key, path, [dict(it) for it in items if isinstance(it, dict)]
        except Exception:
            pass
        return shop_key, path, []

    def _save_raw(self, shop_key: str, path: Path, items: list[dict[str, Any]]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "shop": shop_key,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "items": items,
        }
        atomic_write_json(path, payload)

    @staticmethod
    def extract_items(
        close: dict[str, Any],
        tax_reserve: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Deterministically extract actionable items from a close + optional tax reserve."""
        items: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        kpis = close.get("kpis") or {}
        aov = max(0.0, float(kpis.get("aov", 0.0) or 0.0))

        def _add(
            cat: str,
            priority: str,
            title: str,
            citation: str,
            impact_usd: float,
            detail: str = "",
        ) -> None:
            iid = _make_item_id(cat, title, citation)
            if iid in seen_ids:
                return
            seen_ids.add(iid)
            items.append(
                {
                    "item_id": iid,
                    "category": cat,
                    "priority": priority,
                    "title": title,
                    "detail": detail,
                    "citation": citation,
                    "impact_usd": round(max(0.0, float(impact_usd or 0.0)), 2),
                    "status": "open",
                    "done_at": None,
                    "note": "",
                }
            )

        # 1. P0/P1 customer replies
        for q in close.get("reply_queue") or []:
            raw_prio = str(q.get("priority") or "P1-today").strip()
            prio_upper = raw_prio.upper()
            if prio_upper.startswith("P0"):
                prio = "P0"
            elif prio_upper.startswith("P1") or not prio_upper:
                prio = "P1"
            else:
                continue
            customer = str(q.get("customer") or "customer").strip()
            channel = str(q.get("channel") or "dm").strip()
            citation = str(q.get("citation") or "").strip()
            title = f"Reply to {customer} ({channel})"
            detail = str(q.get("summary") or "")[:160]
            _add("reply", prio, title, citation, aov, detail=detail)

        # 2. ORDER TODAY / this week reorders
        plan_lines = ((close.get("reorder_plan") or {}).get("lines")) or []
        plan_by_prod: dict[str, dict[str, Any]] = {
            str(ln.get("product") or "").strip().lower(): ln
            for ln in plan_lines
            if isinstance(ln, dict)
        }
        for r in close.get("reorder_sheet") or []:
            urg = str(r.get("urgency") or "").strip()
            urg_upper = urg.upper()
            if urg_upper not in ("ORDER TODAY", "THIS WEEK"):
                continue
            prod = str(r.get("product") or "").strip()
            qty = int(r.get("reorder_qty", 0) or 0)
            supplier = str(r.get("supplier") or "").strip()
            citation = str(r.get("citation") or "").strip()
            pl = plan_by_prod.get(prod.lower()) or {}
            impact = float(
                pl.get("protected_profit_usd")
                or pl.get("reorder_cost_usd")
                or pl.get("allocated_cost_usd")
                or 0.0
            )
            prio = "P0" if urg_upper == "ORDER TODAY" else "P1"
            title = f"Reorder {prod} x{qty} from {supplier}" if supplier else f"Reorder {prod} x{qty}"
            detail = (
                f"{r.get('days_left', '?')}d left · on hand {r.get('on_hand', 0)} · {urg}"
            )
            _add("reorder", prio, title, citation, impact, detail=detail)

        # 3. Money leaks
        for lk in close.get("money_leaks") or []:
            leak_name = str(lk.get("leak") or "leak").strip()
            note = str(lk.get("note") or "").strip()
            citation = str(lk.get("evidence") or "").strip()
            impact = abs(float(lk.get("amount_usd") or 0.0))
            title = f"Plug {leak_name}: {note[:80]}" if note else f"Plug {leak_name}"
            _add("leak", "P1", title, citation, impact, detail=note[:200])

        # 4. Tax vault transfer
        if isinstance(tax_reserve, dict):
            tax_amt = float(tax_reserve.get("total_tax_reserve_usd") or 0.0)
            if tax_amt > 0:
                title = str(
                    tax_reserve.get("daily_transfer_note")
                    or f"Move ${tax_amt:.2f} to Tax Sub-Account today"
                )
                due = str(tax_reserve.get("next_irs_due_date") or "")
                days = tax_reserve.get("days_until_quarterly_due")
                detail = f"Next IRS due: {due} ({days}d)" if due else "Tax escrow transfer"
                _add("tax", "P1", title, "[close:kpis]", tax_amt, detail=detail)

        return items

    @staticmethod
    def _sort_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return sorted(
            items,
            key=lambda it: (
                0 if it.get("status") == "open" else 1,
                _PRIORITY_RANK.get(str(it.get("priority", "P1")), 9),
                _CATEGORY_RANK.get(str(it.get("category", "")), 9),
                -float(it.get("impact_usd", 0.0) or 0.0),
                str(it.get("item_id", "")),
            ),
        )

    @classmethod
    def _summarize(
        cls,
        shop_key: str,
        all_items: list[dict[str, Any]],
        status: str | None = None,
    ) -> dict[str, Any]:
        ordered = cls._sort_items(all_items)
        open_items = [it for it in ordered if it.get("status") != "done"]
        done_items = [it for it in ordered if it.get("status") == "done"]
        open_count = len(open_items)
        done_count = len(done_items)
        total = open_count + done_count
        total_impact_open = round(sum(float(it.get("impact_usd", 0.0) or 0.0) for it in open_items), 2)
        retired_impact = round(sum(float(it.get("impact_usd", 0.0) or 0.0) for it in done_items), 2)
        completion_pct = round((done_count / total) * 100.0, 1) if total > 0 else 0.0

        if status is not None:
            st_norm = status.strip().lower()
            visible = [it for it in ordered if str(it.get("status", "open")).lower() == st_norm]
        else:
            visible = ordered

        return {
            "shop": shop_key,
            "items": visible,
            "open_count": open_count,
            "done_count": done_count,
            "total_impact_open_usd": total_impact_open,
            "retired_impact_usd": retired_impact,
            "completion_pct": completion_pct,
        }

    def sync_from_close(
        self,
        shop: str,
        close: dict[str, Any],
        tax_reserve: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Extract actions from `close` and merge with persisted Done items."""
        shop_key, path, existing = self._load_raw(shop)
        now = datetime.now(timezone.utc).isoformat()
        close_date = str(close.get("date") or "")

        existing_by_id = {str(it.get("item_id")): it for it in existing if it.get("item_id")}
        extracted = self.extract_items(close, tax_reserve=tax_reserve)

        merged: list[dict[str, Any]] = []
        extracted_ids: set[str] = set()
        for fresh in extracted:
            iid = str(fresh["item_id"])
            extracted_ids.add(iid)
            prior = existing_by_id.get(iid)
            if prior is not None:
                item = {
                    **fresh,
                    "status": str(prior.get("status") or "open"),
                    "done_at": prior.get("done_at"),
                    "note": str(prior.get("note") or ""),
                    "created_at": prior.get("created_at") or now,
                    "last_seen_date": close_date,
                    "updated_at": now,
                }
            else:
                item = {
                    **fresh,
                    "created_at": now,
                    "last_seen_date": close_date,
                    "updated_at": now,
                }
            merged.append(item)

        # Preserve historical completed items so retired impact & audit trail persist
        historical_done = [
            it
            for iid, it in existing_by_id.items()
            if iid not in extracted_ids and str(it.get("status")) == "done"
        ]
        merged.extend(historical_done[-200:])

        self._save_raw(shop_key, path, merged)
        return self._summarize(shop_key, merged)

    def list_items(self, shop: str, status: str | None = None) -> dict[str, Any]:
        """Return persisted checklist items and progress counters for `shop`."""
        shop_key, _, existing = self._load_raw(shop)
        return self._summarize(shop_key, existing, status=status)

    @staticmethod
    def _find_item(items: list[dict[str, Any]], item_id: str) -> dict[str, Any]:
        query = (item_id or "").strip()
        if not query:
            raise KeyError("Checklist item_id cannot be empty")
        for it in items:
            if str(it.get("item_id")) == query:
                return it
        matches = [it for it in items if str(it.get("item_id", "")).startswith(query)]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            raise ValueError(
                f"Ambiguous checklist item_id prefix {query!r} matched {len(matches)} items"
            )
        raise KeyError(f"Checklist item not found: {query}")

    def mark_done(self, shop: str, item_id: str, note: str = "") -> dict[str, Any]:
        """Mark a checklist item Done by exact `item_id` or unambiguous prefix."""
        shop_key, path, items = self._load_raw(shop)
        target = self._find_item(items, item_id)
        now = datetime.now(timezone.utc).isoformat()
        target["status"] = "done"
        target["done_at"] = now
        target["updated_at"] = now
        if note:
            target["note"] = str(note)
        self._save_raw(shop_key, path, items)
        summary = self._summarize(shop_key, items)
        summary["updated_item"] = dict(target)
        return summary

    def mark_open(self, shop: str, item_id: str) -> dict[str, Any]:
        """Re-open a previously completed checklist item."""
        shop_key, path, items = self._load_raw(shop)
        target = self._find_item(items, item_id)
        now = datetime.now(timezone.utc).isoformat()
        target["status"] = "open"
        target["done_at"] = None
        target["updated_at"] = now
        self._save_raw(shop_key, path, items)
        summary = self._summarize(shop_key, items)
        summary["updated_item"] = dict(target)
        return summary

    def clear(self, shop: str) -> dict[str, Any]:
        """Clear all checklist items for `shop`."""
        shop_key, path, _ = self._load_raw(shop)
        self._save_raw(shop_key, path, [])
        return self._summarize(shop_key, [])


__all__ = ["ActionChecklist"]
