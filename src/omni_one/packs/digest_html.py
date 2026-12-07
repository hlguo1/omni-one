"""
Morning Brief HTML Digest Generator (Zero-CDN, CSP-Hardened, Pure SVG).
=======================================================================
Renders a single-file, print-ready, offline HTML briefing (<55 KB) directly
from a Daily Close dict + Tax Cash Reserve + optional Checklist + VCP Proof.

Security & Offline Guarantees:
- Strict CSP: default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:;
- Zero external scripts, stylesheets, fonts, or images (no http:// or https:// assets).
- Every dynamic string & attribute escaped via `html.escape(..., quote=True)`.
- Embedded JSON data islands escape `<`, `>`, `&`, `\\u2028`, `\\u2029`.
- `mailto:` links URL-encoded via `urllib.parse.quote`.
"""
from __future__ import annotations

import html
import json
import math
from typing import Any
from urllib.parse import quote

from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

CSP_POLICY = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:;"

_QUADRANT_COLORS: dict[str, str] = {
    "STAR": "#10b981",
    "STOCKOUT_EMERGENCY": "#f59e0b",
    "MARGIN_BLEEDER": "#ef4444",
    "DEAD_STOCK": "#64748b",
    "HEALTHY": "#3b82f6",
}


def _esc(val: Any) -> str:
    return (
        html.escape("" if val is None else str(val), quote=True)
        .replace("\u2028", "&#8232;")
        .replace("\u2029", "&#8233;")
    )


def _safe_json_for_script(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False, default=str)
    return (
        raw.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _fmt_usd(val: Any) -> str:
    try:
        n = float(val or 0.0)
    except (TypeError, ValueError):
        return "$0.00"
    return f"-${abs(n):,.2f}" if n < 0 else f"${n:,.2f}"


def _trunc(text: str, limit: int = 24) -> str:
    s = str(text or "").strip()
    return s if len(s) <= limit else s[: limit - 1] + "…"


def _svg_health_gauge(health: dict[str, Any]) -> str:
    """Pure inline SVG 180-degree Operating Health Gauge + 5 pillar bars."""
    score = max(0, min(100, int(health.get("score", 0) or 0)))
    grade = str(health.get("grade") or "—")
    pillars = health.get("pillars") or {}

    if score >= 80:
        arc_color = "#10b981"
    elif score >= 60:
        arc_color = "#3b82f6"
    elif score >= 45:
        arc_color = "#f59e0b"
    else:
        arc_color = "#ef4444"

    cx, cy, r = 110.0, 108.0, 74.0
    x0, y0 = cx - r, cy
    x1, y1 = cx + r, cy

    fg_path = ""
    if score > 0:
        if score >= 100:
            fx, fy = x1, y1
        else:
            theta = math.pi * (1.0 - score / 100.0)
            fx = cx + r * math.cos(theta)
            fy = cy - r * math.sin(theta)
        fg_path = (
            f'<path d="M {x0:.1f} {y0:.1f} A {r:.1f} {r:.1f} 0 0 1 {fx:.1f} {fy:.1f}" '
            f'fill="none" stroke="{arc_color}" stroke-width="14" stroke-linecap="round"/>'
        )

    pillar_specs = [
        ("Margin Health", float(pillars.get("margin_health", 0) or 0), 30.0, "#10b981"),
        ("Inventory", float(pillars.get("inventory_health", 0) or 0), 25.0, "#3b82f6"),
        ("Customer Risk", float(pillars.get("customer_risk_health", 0) or 0), 20.0, "#f59e0b"),
        ("Leak Hygiene", float(pillars.get("leak_hygiene", 0) or 0), 15.0, "#8b5cf6"),
        ("Integrity", float(pillars.get("integrity", 0) or 0), 10.0, "#06b6d4"),
    ]
    bar_rows: list[str] = []
    for idx, (label, pts, max_pts, color) in enumerate(pillar_specs):
        y = 18 + idx * 25
        pct = max(0.0, min(1.0, pts / max_pts)) if max_pts > 0 else 0.0
        bw = round(pct * 185.0, 1)
        bar_rows.append(
            f'<text x="235" y="{y + 10}" font-size="11" fill="currentColor" opacity="0.82">{_esc(label)}</text>'
            f'<rect x="330" y="{y}" width="185" height="12" rx="6" fill="currentColor" opacity="0.12"/>'
            f'<rect x="330" y="{y}" width="{bw}" height="12" rx="6" fill="{color}"/>'
            f'<text x="522" y="{y + 10}" font-size="11" font-weight="600" fill="currentColor">'
            f"{pts:.1f}/{int(max_pts)}</text>"
        )

    return (
        '<svg class="chart-svg" viewBox="0 0 575 144" role="img" '
        f'aria-label="Operating Health Score {score} out of 100, Grade {_esc(grade)}">'
        f'<path d="M {x0:.1f} {y0:.1f} A {r:.1f} {r:.1f} 0 0 1 {x1:.1f} {y1:.1f}" '
        'fill="none" stroke="currentColor" stroke-opacity="0.14" stroke-width="14" stroke-linecap="round"/>'
        f"{fg_path}"
        f'<text x="{cx:.0f}" y="86" text-anchor="middle" font-size="30" font-weight="800" fill="currentColor">{score}</text>'
        f'<text x="{cx:.0f}" y="108" text-anchor="middle" font-size="13" font-weight="700" fill="{arc_color}">'
        f"Grade {_esc(grade)}</text>"
        f'<text x="{cx:.0f}" y="126" text-anchor="middle" font-size="10" fill="currentColor" opacity="0.6">'
        "Operating Health / 100</text>"
        f'{"".join(bar_rows)}'
        "</svg>"
    )


def _svg_waterfall(close: dict[str, Any], tax: dict[str, Any]) -> str:
    """Pure inline SVG P&L-to-Safe-to-Spend Waterfall chart."""
    kpis = close.get("kpis") or {}
    gmv = float(kpis.get("gmv", 0) or 0)
    fees = float(kpis.get("fees", 0) or 0)
    ship = float(kpis.get("shipping", 0) or 0)
    cogs = float(kpis.get("cogs", 0) or 0)
    true_profit = float(kpis.get("true_profit", 0) or 0)
    tax_res = float(tax.get("total_tax_reserve_usd", 0) or 0)
    restock = float(tax.get("urgent_reorder_reserve_usd", 0) or 0)
    safe = float(tax.get("safe_to_spend_from_period_usd", 0) or 0)

    after_fees = gmv - fees
    after_ship = after_fees - ship
    after_tax = true_profit - tax_res

    bars = [
        ("GMV", 0.0, gmv, gmv, "#2563eb"),
        ("-Fees", after_fees, gmv, -fees, "#ef4444"),
        ("-Ship", after_ship, after_fees, -ship, "#f97316"),
        ("-COGS", true_profit, after_ship, -cogs, "#e11d48"),
        ("True Profit", 0.0, true_profit, true_profit, "#10b981" if true_profit >= 0 else "#dc2626"),
        ("-Tax Vault", after_tax, true_profit, -tax_res, "#d97706"),
        ("-Restock", safe, after_tax, -restock, "#7c3aed"),
        ("Safe Spend", 0.0, safe, safe, "#059669" if safe >= 0 else "#dc2626"),
    ]

    all_vals = [0.0]
    for _, lo, hi, _, _ in bars:
        all_vals.extend([lo, hi])
    min_v = min(all_vals)
    max_v = max(all_vals)
    span = max(max_v - min_v, 1.0)
    pad_top, pad_bot = 26.0, 34.0
    plot_h = 130.0
    svg_h = int(pad_top + plot_h + pad_bot)

    def _y(v: float) -> float:
        return pad_top + (max_v - v) / span * plot_h

    zero_y = _y(0.0)
    parts: list[str] = [
        f'<line x1="12" y1="{zero_y:.1f}" x2="564" y2="{zero_y:.1f}" '
        'stroke="currentColor" stroke-opacity="0.3" stroke-dasharray="4 3" stroke-width="1"/>'
    ]
    col_w = 544.0 / len(bars)
    bar_w = 44.0
    for idx, (label, v0, v1, disp, color) in enumerate(bars):
        x = 18.0 + idx * col_w + (col_w - bar_w) / 2.0
        y_top = min(_y(v0), _y(v1))
        y_bot = max(_y(v0), _y(v1))
        h = max(2.0, y_bot - y_top)
        lbl_y = max(14.0, y_top - 5.0)
        parts.append(
            f'<rect x="{x:.1f}" y="{y_top:.1f}" width="{bar_w:.1f}" height="{h:.1f}" rx="4" fill="{color}"/>'
            f'<text x="{x + bar_w / 2:.1f}" y="{lbl_y:.1f}" text-anchor="middle" '
            f'font-size="10" font-weight="700" fill="currentColor">{_esc(_fmt_usd(disp))}</text>'
            f'<text x="{x + bar_w / 2:.1f}" y="{svg_h - 10}" text-anchor="middle" '
            f'font-size="10" fill="currentColor" opacity="0.8">{_esc(label)}</text>'
        )

    return (
        f'<svg class="chart-svg" viewBox="0 0 576 {svg_h}" role="img" '
        'aria-label="P&amp;L to Safe-to-Spend Waterfall">'
        f'{"".join(parts)}'
        "</svg>"
    )


def _svg_sku_quadrant(sku_pnl: list[dict[str, Any]]) -> str:
    """Pure inline SVG SKU Margin & Quadrant color-coded bar chart."""
    rows = [r for r in (sku_pnl or []) if isinstance(r, dict)][:8]
    if not rows:
        return (
            '<svg class="chart-svg" viewBox="0 0 576 64" role="img" aria-label="No SKU data">'
            '<text x="288" y="36" text-anchor="middle" font-size="12" fill="currentColor" opacity="0.6">'
            "No SKU P&amp;L rows in this close.</text></svg>"
        )

    row_h = 26
    top_pad = 28
    svg_h = top_pad + len(rows) * row_h + 12
    parts: list[str] = []

    # Quadrant legend
    lx: float = 12
    for q_name, q_col in _QUADRANT_COLORS.items():
        short_q = q_name.replace("_", " ")
        parts.append(
            f'<rect x="{lx}" y="6" width="9" height="9" rx="2" fill="{q_col}"/>'
            f'<text x="{lx + 13}" y="14" font-size="9.5" fill="currentColor" opacity="0.8">{_esc(short_q)}</text>'
        )
        lx += 18 + len(short_q) * 5.6

    bar_x = 180.0
    bar_max_w = 240.0
    for idx, sku in enumerate(rows):
        y = top_pad + idx * row_h
        prod = _trunc(str(sku.get("product") or "SKU"), 24)
        quad = str(sku.get("quadrant") or "HEALTHY")
        color = _QUADRANT_COLORS.get(quad, "#3b82f6")
        margin = float(sku.get("margin_pct", 0.0) or 0.0)
        profit = float(sku.get("true_profit", 0.0) or 0.0)
        clamped_pct = max(0.0, min(100.0, margin))
        bw = max(3.0, round((clamped_pct / 100.0) * bar_max_w, 1))
        parts.append(
            f'<text x="12" y="{y + 14}" font-size="11" fill="currentColor">{_esc(prod)}</text>'
            f'<rect x="{bar_x:.0f}" y="{y + 4}" width="{bar_max_w:.0f}" height="13" rx="4" '
            'fill="currentColor" opacity="0.1"/>'
            f'<rect x="{bar_x:.0f}" y="{y + 4}" width="{bw:.1f}" height="13" rx="4" fill="{color}"/>'
            f'<text x="{bar_x + bar_max_w + 8:.0f}" y="{y + 14}" font-size="10.5" font-weight="600" '
            f'fill="currentColor">{margin:.1f}% · {_esc(_fmt_usd(profit))}</text>'
        )

    return (
        f'<svg class="chart-svg" viewBox="0 0 576 {svg_h}" role="img" '
        'aria-label="SKU Margin and Quadrant Chart">'
        f'{"".join(parts)}'
        "</svg>"
    )


def render_morning_brief_html(
    close: dict[str, Any],
    *,
    tax_reserve: dict[str, Any] | None = None,
    checklist: dict[str, Any] | None = None,
    proof: dict[str, Any] | None = None,
) -> str:
    """Render a zero-CDN, CSP-hardened, print-ready single-file HTML Morning Brief."""
    tax = tax_reserve if tax_reserve is not None else compute_tax_cash_reserve(close)
    kpis = close.get("kpis") or {}
    health = close.get("health_score") or {"score": 0, "grade": "—", "pillars": {}}
    shop = str(close.get("shop") or "our shop")
    day = str(close.get("date") or "")
    headline = str(close.get("headline") or "")
    replies = close.get("reply_queue") or []
    reorder_sheet = close.get("reorder_sheet") or []
    reorder_plan = close.get("reorder_plan") or {}
    leaks = close.get("money_leaks") or []
    playbooks = (close.get("profit_playbooks") or {}).get("plays") or []
    po_draft = str(close.get("po_draft") or "")

    p_info = proof or close.get("proof") or {}
    close_digest = str(p_info.get("close_digest") or "")
    evidence_root = str(p_info.get("evidence_root") or "")
    chain_hash = str(p_info.get("chain_hash") or "")
    verify_cmd = "omni-one verify --dir ."

    # Safe copy bank stored in escaped JSON island (never inline JS string interpolation)
    copy_bank: dict[str, str] = {"po": po_draft, "verify_cmd": verify_cmd, "close_digest": close_digest}

    # --- Reply cards ---
    reply_cards: list[str] = []
    for idx, q in enumerate(replies):
        key = f"reply_{idx}"
        draft_text = str(q.get("draft") or "")
        copy_bank[key] = draft_text
        prio = str(q.get("priority") or "P1")
        prio_cls = "badge-danger" if prio.upper().startswith("P0") else "badge-warn"
        reply_cards.append(
            '<div class="action-item">'
            '<div class="row-head">'
            f'<span class="badge {prio_cls}">{_esc(prio)}</span>'
            f'<strong>{_esc(q.get("customer") or "Customer")}</strong>'
            f'<span class="muted">({_esc(q.get("channel") or "dm")})</span>'
            f'<code class="cite">{_esc(q.get("citation") or "")}</code>'
            "</div>"
            f'<p class="quote">{_esc(q.get("summary") or "")}</p>'
            f'<pre class="draft-box">{_esc(draft_text or "(see scenario action)")}</pre>'
            '<div class="btn-row no-print">'
            f'<button type="button" class="btn" data-copy-key="{_esc(key)}">Copy Reply</button>'
            "</div>"
            "</div>"
        )
    replies_html = (
        "".join(reply_cards)
        if reply_cards
        else '<p class="muted ok-banner">Zero angry customer messages waiting — $0.00 at risk.</p>'
    )

    # --- Reorder + PO card ---
    plan_by_prod = {
        str(ln.get("product") or "").lower(): ln
        for ln in (reorder_plan.get("lines") or [])
        if isinstance(ln, dict)
    }
    reorder_rows: list[str] = []
    for r in reorder_sheet:
        prod = str(r.get("product") or "")
        urg = str(r.get("urgency") or "watch")
        u_cls = "badge-danger" if urg == "ORDER TODAY" else ("badge-warn" if urg == "this week" else "badge-info")
        pl = plan_by_prod.get(prod.lower()) or {}
        cost = pl.get("allocated_cost_usd")
        if cost is None:
            cost = pl.get("reorder_cost_usd", 0.0)
        reorder_rows.append(
            "<tr>"
            f"<td><strong>{_esc(prod)}</strong><br><code class=\"cite\">{_esc(r.get('citation') or '')}</code></td>"
            f"<td><span class=\"badge {u_cls}\">{_esc(urg)}</span></td>"
            f"<td>{_esc(r.get('on_hand', 0))} ({_esc(r.get('days_left', '?'))}d)</td>"
            f"<td><strong>{_esc(r.get('reorder_qty', 0))}</strong></td>"
            f"<td>{_esc(_fmt_usd(cost))}</td>"
            f"<td>{_esc(r.get('supplier') or '')}</td>"
            "</tr>"
        )
    top_supplier = str(reorder_sheet[0].get("supplier") or "Supplier") if reorder_sheet else "Supplier"
    mailto_subject = f"Reorder request - {shop} ({day})"
    mailto_href = f"mailto:?subject={quote(mailto_subject, safe='')}&body={quote(po_draft, safe='')}"
    reorder_table = (
        '<table class="tbl"><thead><tr>'
        "<th>Product</th><th>Urgency</th><th>On Hand</th><th>Order Qty</th><th>Est. Cost</th><th>Supplier</th>"
        f"</tr></thead><tbody>{''.join(reorder_rows)}</tbody></table>"
        if reorder_rows
        else '<p class="muted ok-banner">Inventory healthy — no urgent reorders today.</p>'
    )

    # --- Money Leaks / Supplier Cost Drift ---
    leak_items: list[str] = []
    for lk in leaks:
        l_type = str(lk.get("leak") or "leak")
        amt = lk.get("amount_usd")
        amt_badge = f'<span class="badge badge-danger">{_esc(_fmt_usd(amt))}</span>' if amt is not None else ""
        highlight_cls = " leak-drift" if "drift" in l_type.lower() else ""
        leak_items.append(
            f'<div class="leak-row{highlight_cls}">'
            f'<div class="row-head"><span class="badge badge-warn">{_esc(l_type)}</span>{amt_badge}'
            f'<code class="cite">{_esc(lk.get("evidence") or "")}</code></div>'
            f'<p>{_esc(lk.get("note") or "")}</p>'
            "</div>"
        )
    leaks_html = (
        "".join(leak_items)
        if leak_items
        else '<p class="muted ok-banner">Zero active money leaks or supplier cost drifts flagged.</p>'
    )

    # --- Top Profit Playbooks ---
    play_items: list[str] = []
    for p in playbooks[:5]:
        play_items.append(
            '<div class="play-row">'
            f'<div class="row-head"><strong>{_esc(p.get("title") or "")}</strong>'
            f'<span class="badge badge-ok">+{_esc(_fmt_usd(p.get("period_upside_usd")))}/period</span>'
            f'<span class="badge badge-info">{_esc(p.get("effort") or "")}</span></div>'
            f'<div class="muted">Annualized: +{_esc(_fmt_usd(p.get("annualized_upside_usd")))} · '
            f'<code class="cite">{_esc(p.get("evidence") or "")}</code></div>'
            "</div>"
        )
    playbooks_html = (
        "".join(play_items)
        if play_items
        else '<p class="muted">No additional profit recovery playbooks generated.</p>'
    )

    # --- Optional Action Checklist ---
    checklist_section = ""
    if isinstance(checklist, dict) and (checklist.get("items") is not None):
        ck_items = checklist.get("items") or []
        ck_rows = []
        for it in ck_items[:10]:
            is_done = str(it.get("status", "open")) == "done"
            mark = "✓" if is_done else "☐"
            cls = "ck-done" if is_done else "ck-open"
            ck_rows.append(
                f'<li class="{cls}"><span class="ck-mark">{mark}</span> '
                f'<span class="badge badge-info">{_esc(it.get("priority") or "P1")}</span> '
                f'{_esc(it.get("title") or "")} '
                f'<span class="muted">({_esc(_fmt_usd(it.get("impact_usd")))})</span></li>'
            )
        checklist_section = (
            '<section class="card">'
            "<h2>Action Done-List</h2>"
            f'<p class="muted">{int(checklist.get("done_count", 0))} done · '
            f'{int(checklist.get("open_count", 0))} open · '
            f'{float(checklist.get("completion_pct", 0)):.1f}% complete · '
            f'Retired impact {_esc(_fmt_usd(checklist.get("retired_impact_usd")))}</p>'
            f'<ul class="ck-list">{"".join(ck_rows) if ck_rows else "<li class=muted>No checklist items.</li>"}</ul>'
            "</section>"
        )

    # --- Tax status styling ---
    tax_status = str(tax.get("status") or "HEALTHY")
    tax_badge_cls = (
        "badge-danger"
        if tax_status == "CASH_SQUEEZE"
        else ("badge-warn" if tax_status == "TIGHT" else "badge-ok")
    )

    safe_spend = float(tax.get("safe_to_spend_from_period_usd", 0) or 0)
    safe_after_risk = float(tax.get("safe_after_risk_usd", 0) or 0)

    owner_draw_line = ""
    if tax.get("owner_draw_from_cash_usd") is not None:
        owner_draw_line = (
            f'<div><span class="lbl">Owner Draw From Cash</span><strong>{_esc(_fmt_usd(tax["owner_draw_from_cash_usd"]))}</strong></div>'
            f'<div><span class="lbl">Cash Shortfall</span><strong>{_esc(_fmt_usd(tax.get("cash_shortfall_usd", 0)))}</strong></div>'
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP_POLICY}">
<title>Omni-One Morning Brief — {_esc(shop)} ({_esc(day)})</title>
<style>
:root {{
  --bg: #f8fafc; --card: #ffffff; --fg: #0f172a; --muted: #475569;
  --border: #e2e8f0; --accent: #2563eb; --ok: #059669; --warn: #d97706; --danger: #dc2626;
  --code-bg: #f1f5f9;
}}
@media (prefers-color-scheme: dark) {{
  :root {{
    --bg: #0b1120; --card: #111827; --fg: #f1f5f9; --muted: #94a3b8;
    --border: #1e293b; --accent: #60a5fa; --ok: #34d399; --warn: #fbbf24; --danger: #f87171;
    --code-bg: #1e293b;
  }}
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0; padding: 20px; background: var(--bg); color: var(--fg);
  font-family: system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif;
  line-height: 1.45; font-size: 14px;
}}
.wrap {{ max-width: 1080px; margin: 0 auto; }}
header {{
  display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start;
  gap: 12px; margin-bottom: 18px; padding-bottom: 14px; border-bottom: 1px solid var(--border);
}}
h1 {{ margin: 0 0 4px 0; font-size: 22px; letter-spacing: -0.02em; }}
h2 {{ margin: 0 0 12px 0; font-size: 15px; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); }}
.headline {{ margin: 4px 0 0 0; font-size: 14px; font-weight: 600; }}
.kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin-bottom: 16px; }}
.kpi {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 14px; }}
.kpi .lbl {{ font-size: 11px; text-transform: uppercase; color: var(--muted); display: block; }}
.kpi .val {{ font-size: 24px; font-weight: 800; margin-top: 4px; display: block; }}
.kpi .sub {{ font-size: 12px; color: var(--muted); }}
.grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 14px; margin-bottom: 14px; }}
.card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px; margin-bottom: 14px; }}
.chart-svg {{ width: 100%; height: auto; display: block; }}
.badge {{
  display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700;
}}
.badge-ok {{ background: rgba(16,185,129,0.15); color: var(--ok); }}
.badge-warn {{ background: rgba(245,158,11,0.16); color: var(--warn); }}
.badge-danger {{ background: rgba(239,68,68,0.16); color: var(--danger); }}
.badge-info {{ background: rgba(59,130,246,0.15); color: var(--accent); }}
.muted {{ color: var(--muted); font-size: 12.5px; }}
.cite {{ background: var(--code-bg); padding: 1px 5px; border-radius: 4px; font-size: 11px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
.row-head {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 6px; }}
.action-item, .leak-row, .play-row {{ border-top: 1px solid var(--border); padding: 10px 0; }}
.action-item:first-of-type, .leak-row:first-of-type, .play-row:first-of-type {{ border-top: none; padding-top: 0; }}
.leak-drift {{ border-left: 3px solid var(--danger); padding-left: 10px; }}
.quote {{ margin: 4px 0 8px 0; font-style: italic; color: var(--muted); }}
.draft-box {{
  margin: 0 0 8px 0; padding: 10px; background: var(--code-bg); border-radius: 6px;
  white-space: pre-wrap; word-break: break-word; font-family: inherit; font-size: 13px;
}}
.btn-row {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 6px; }}
.btn {{
  display: inline-block; padding: 6px 12px; border-radius: 6px; border: 1px solid var(--border);
  background: var(--card); color: var(--fg); font-size: 12px; font-weight: 600;
  text-decoration: none; cursor: pointer;
}}
.btn-primary {{ background: var(--accent); color: #ffffff; border-color: var(--accent); }}
.tbl {{ width: 100%; border-collapse: collapse; font-size: 13px; margin-bottom: 10px; }}
.tbl th, .tbl td {{ text-align: left; padding: 7px 6px; border-bottom: 1px solid var(--border); }}
.tbl th {{ font-size: 11px; text-transform: uppercase; color: var(--muted); }}
.tax-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin: 10px 0; }}
.tax-grid .lbl {{ display: block; font-size: 11px; color: var(--muted); }}
.transfer-callout {{
  padding: 10px 12px; border-radius: 8px; background: rgba(37,99,235,0.1);
  border-left: 4px solid var(--accent); font-weight: 700; margin-bottom: 10px;
}}
.ok-banner {{ padding: 8px 10px; border-radius: 6px; background: rgba(16,185,129,0.1); color: var(--ok); font-weight: 600; }}
.ck-list {{ list-style: none; padding: 0; margin: 8px 0 0 0; }}
.ck-list li {{ padding: 5px 0; border-bottom: 1px solid var(--border); }}
.ck-done {{ text-decoration: line-through; opacity: 0.65; }}
footer.vcp {{
  margin-top: 18px; padding: 14px 16px; background: var(--card); border: 1px solid var(--border);
  border-radius: 10px; font-size: 12px;
}}
.hash-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 8px; margin: 8px 0; }}
.hash-val {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11px; word-break: break-all; }}
@media print {{
  :root {{ --bg: #ffffff; --card: #ffffff; --fg: #0f172a; --muted: #334155; --border: #cbd5e1; --code-bg: #f1f5f9; }}
  body {{ padding: 0; font-size: 12px; }}
  .no-print {{ display: none !important; }}
  .card, .kpi, footer.vcp {{ break-inside: avoid; box-shadow: none; }}
}}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>Omni-One Morning Brief · {_esc(shop)}</h1>
      <div class="muted">Close Date: {_esc(day)} · Deterministic · $0 · 100% Offline</div>
      <p class="headline">{_esc(headline)}</p>
    </div>
    <div class="btn-row no-print">
      <button type="button" class="btn btn-primary" id="btnPrint">Print / Save PDF</button>
    </div>
  </header>

  <section class="kpi-grid">
    <div class="kpi"><span class="lbl">GMV</span><span class="val">{_esc(_fmt_usd(kpis.get("gmv")))}</span><span class="sub">{int(kpis.get("orders", 0) or 0)} orders · AOV {_esc(_fmt_usd(kpis.get("aov")))}</span></div>
    <div class="kpi"><span class="lbl">True Profit</span><span class="val">{_esc(_fmt_usd(kpis.get("true_profit")))}</span><span class="sub">Margin {float(kpis.get("margin_pct", 0) or 0):.1f}% · COGS {_esc(_fmt_usd(kpis.get("cogs")))}</span></div>
    <div class="kpi"><span class="lbl">Money at Risk</span><span class="val">{_esc(_fmt_usd(kpis.get("money_at_risk_usd")))}</span><span class="sub">{len(replies)} customer message(s)</span></div>
    <div class="kpi"><span class="lbl">Safe to Spend</span><span class="val">{_esc(_fmt_usd(safe_spend))}</span><span class="sub">After risk buffer: {_esc(_fmt_usd(safe_after_risk))}</span></div>
  </section>

  <div class="grid-2">
    <section class="card">
      <h2>Operating Health Score</h2>
      {_svg_health_gauge(health)}
    </section>
    <section class="card">
      <h2>P&amp;L to Safe-to-Spend Waterfall</h2>
      {_svg_waterfall(close, tax)}
    </section>
  </div>

  <section class="card">
    <h2>SKU Margin &amp; Merchandising Quadrants</h2>
    {_svg_sku_quadrant(close.get("sku_pnl") or [])}
  </section>

  <section class="card">
    <div class="row-head">
      <h2 style="margin:0">Tax &amp; Cash Reserve Vault</h2>
      <span class="badge {tax_badge_cls}">{_esc(tax_status)}</span>
    </div>
    <div class="transfer-callout">{_esc(tax.get("daily_transfer_note") or "")}</div>
    <div class="tax-grid">
      <div><span class="lbl">Sales Tax Escrow</span><strong>{_esc(_fmt_usd(tax.get("sales_tax_escrow_usd")))}</strong></div>
      <div><span class="lbl">Income Tax Reserve</span><strong>{_esc(_fmt_usd(tax.get("income_tax_reserve_usd")))}</strong></div>
      <div><span class="lbl">Total Tax Vault</span><strong>{_esc(_fmt_usd(tax.get("total_tax_reserve_usd")))}</strong></div>
      <div><span class="lbl">Quarterly Projection</span><strong>{_esc(_fmt_usd(tax.get("quarterly_tax_projection_usd")))}</strong></div>
      <div><span class="lbl">Next IRS Due Date</span><strong>{_esc(tax.get("next_irs_due_date") or "")} ({int(tax.get("days_until_quarterly_due", 0) or 0)}d)</strong></div>
      <div><span class="lbl">Urgent Restock Reserve</span><strong>{_esc(_fmt_usd(tax.get("urgent_reorder_reserve_usd")))}</strong></div>
      <div><span class="lbl">Dispute Buffer</span><strong>{_esc(_fmt_usd(tax.get("dispute_buffer_usd")))}</strong></div>
      {owner_draw_line}
    </div>
    <p class="muted" style="margin:6px 0 0 0">{_esc(tax.get("disclaimer") or "")}</p>
  </section>

  <div class="grid-2">
    <section class="card">
      <h2>Priority Reply Queue</h2>
      {replies_html}
    </section>
    <section class="card">
      <h2>Reorder Plan &amp; Supplier PO</h2>
      {reorder_table}
      <pre class="draft-box">{_esc(po_draft)}</pre>
      <div class="btn-row no-print">
        <a class="btn btn-primary" href="{_esc(mailto_href)}">Email PO to {_esc(_trunc(top_supplier, 26))}</a>
        <button type="button" class="btn" data-copy-key="po">Copy PO</button>
      </div>
    </section>
  </div>

  <div class="grid-2">
    <section class="card">
      <h2>Money Leaks &amp; Cost Drift</h2>
      {leaks_html}
    </section>
    <section class="card">
      <h2>Top Profit Playbooks</h2>
      {playbooks_html}
    </section>
  </div>

  {checklist_section}

  <footer class="vcp">
    <div class="row-head">
      <strong>Verifiable Close Protocol (VCP v1) Cryptographic Receipt</strong>
      <span class="badge badge-ok">Deterministic · Zero LLM Arithmetic</span>
    </div>
    <div class="hash-grid">
      <div><span class="muted">close_digest</span><div class="hash-val">{_esc(close_digest or "—")}</div></div>
      <div><span class="muted">evidence_root</span><div class="hash-val">{_esc(evidence_root or "—")}</div></div>
      <div><span class="muted">chain_hash</span><div class="hash-val">{_esc(chain_hash or "—")}</div></div>
    </div>
    <div class="row-head" style="margin-top:8px">
      <span class="muted">Verify offline:</span>
      <code class="cite">{_esc(verify_cmd)}</code>
      <button type="button" class="btn no-print" data-copy-key="verify_cmd">Copy Command</button>
      <button type="button" class="btn no-print" data-copy-key="close_digest">Copy Digest</button>
    </div>
  </footer>
</div>
<script type="application/json" id="omni-copy-bank">{_safe_json_for_script(copy_bank)}</script>
<script>
(function(){{
  var bank = {{}};
  try {{
    var el = document.getElementById("omni-copy-bank");
    if (el) bank = JSON.parse(el.textContent || "{{}}");
  }} catch (e) {{ bank = {{}}; }}

  function copyText(txt, btn) {{
    var done = function() {{
      if (!btn) return;
      var orig = btn.getAttribute("data-orig") || btn.textContent;
      btn.setAttribute("data-orig", orig);
      btn.textContent = "Copied!";
      setTimeout(function(){{ btn.textContent = orig; }}, 1500);
    }};
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      navigator.clipboard.writeText(txt).then(done, function(){{ fallbackCopy(txt, done); }});
    }} else {{
      fallbackCopy(txt, done);
    }}
  }}
  function fallbackCopy(txt, cb) {{
    try {{
      var ta = document.createElement("textarea");
      ta.value = txt;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
      cb();
    }} catch (e) {{}}
  }}
  document.addEventListener("click", function(ev) {{
    var btn = ev.target && ev.target.closest ? ev.target.closest("[data-copy-key]") : null;
    if (btn) {{
      var key = btn.getAttribute("data-copy-key");
      if (Object.prototype.hasOwnProperty.call(bank, key)) {{
        copyText(String(bank[key] || ""), btn);
      }}
    }}
    if (ev.target && ev.target.id === "btnPrint") {{
      window.print();
    }}
  }});
}})();
</script>
</body>
</html>
"""


__all__ = ["CSP_POLICY", "render_morning_brief_html"]
