"""
Webhook & Digest Notification Payload Builders (Slack, Discord, MS Teams, Email).
=================================================================================
100% deterministic, zero-network, stdlib-only, offline, $0 payload formatters so
shop owners and ops teams can pipe any Omni-One Daily Close straight into Slack,
Discord, Microsoft Teams, or Email (`curl`, `n8n`, Zapier, cron, GitHub Actions)
without SaaS middleware — while preserving verbatim `[file:line]` citations and
Verifiable Close Protocol (VCP) cryptographic anchors.

Design Guarantees:
- Pure sidecar: NEVER mutates `close`, `tax_reserve`, `proof`, or `sentinel`.
- Zero third-party dependencies, zero network I/O, Python 3.10+ stdlib only.
- Strict platform contract limits:
  - Slack Block Kit: header <= 150 chars, section text <= 3000 chars,
    field text <= 2000 chars (max 10 fields), blocks <= 50, mrkdwn `&<>` escaped.
  - Discord Embeds: title <= 256 chars, description <= 4096 chars,
    fields <= 25 (name <= 256, value <= 1024), footer <= 2048, total <= 6000.
  - MS Teams Incoming Webhook: AdaptiveCard v1.4 schema with `TextBlock` header,
    `FactSet` KPIs, urgent action items with citations, and VCP proof anchor.
  - Email Digest: inline-CSS table markup, zero `<script>` / `<link>` / external
    `http://` or `https://` assets, 100% `html.escape(..., quote=True)` XSS safety,
    and CR/LF-stripped headers.
"""
from __future__ import annotations

import html
import math
import re
from dataclasses import dataclass
from typing import Any

NOTIFY_SCHEMA_VERSION = "notify-1.0"
SUPPORTED_CHANNELS: tuple[str, ...] = ("slack", "discord", "teams", "email")

# Discord & visual health palette
_COLOR_HEALTHY = 0x059669
_COLOR_WATCH = 0xD97706
_COLOR_CRITICAL = 0xDC2626

_HEX_HEALTHY = "#059669"
_HEX_WATCH = "#D97706"
_HEX_CRITICAL = "#DC2626"

# Slack Block Kit API limits
_SLACK_HEADER_MAX = 150
_SLACK_SECTION_TEXT_MAX = 3000
_SLACK_FIELD_TEXT_MAX = 2000
_SLACK_CONTEXT_TEXT_MAX = 3000
_SLACK_CONTENT_TEXT_MAX = 3000
_SLACK_MAX_FIELDS = 10
_SLACK_MAX_BLOCKS = 50

# Discord Webhook Embed API limits
_DISCORD_CONTENT_MAX = 2000
_DISCORD_TITLE_MAX = 256
_DISCORD_DESC_MAX = 4096
_DISCORD_FIELD_NAME_MAX = 256
_DISCORD_FIELD_VALUE_MAX = 1024
_DISCORD_FOOTER_MAX = 2048
_DISCORD_MAX_FIELDS = 25
_DISCORD_EMBED_TOTAL_MAX = 6000

# Teams Adaptive Card v1.4 constants
_TEAMS_CONTENT_TYPE = "application/vnd.microsoft.card.adaptive"
_TEAMS_ADAPTIVE_SCHEMA = "http://adaptivecards.io/schemas/adaptive-card.json"
_TEAMS_ADAPTIVE_VERSION = "1.4"

# Formatting constants
_VCP_PREFIX_LEN = 16
_MAX_REORDER_ITEMS = 5
_MAX_REPLY_ITEMS = 5
_MAX_LEAK_ITEMS = 3
_MAX_SENTINEL_ITEMS = 5

_WHITESPACE_RE = re.compile(r"\s+")
_CITATION_TOKEN_RE = re.compile(r"\[[^\[\]:]+:[^\[\]]+\]")
_CRITICAL_TOKENS = frozenset({"critical", "crit", "error", "severe", "high", "p0", "red", "fail", "breach"})
_WARNING_TOKENS = frozenset({"warning", "warn", "medium", "moderate", "p1", "amber", "watch", "alert"})


@dataclass(frozen=True)
class _AlertItem:
    severity: str
    code: str
    title: str
    detail: str
    product: str
    citation: str
    estimated_30d_impact_usd: float | None = None


@dataclass(frozen=True)
class _ReorderItem:
    product: str
    on_hand: int
    days_left: str
    reorder_qty: int
    supplier: str
    urgency: str
    citation: str


@dataclass(frozen=True)
class _ReplyItem:
    priority: str
    channel: str
    customer: str
    summary: str
    citation: str


@dataclass(frozen=True)
class _LeakItem:
    leak: str
    amount_usd: float | None
    note: str
    evidence: str


@dataclass(frozen=True)
class _TaxSummary:
    safe_to_spend_usd: float
    total_tax_reserve_usd: float
    safe_after_risk_usd: float
    urgent_reorder_reserve_usd: float
    status: str
    daily_transfer_note: str
    next_irs_due_date: str
    days_until_quarterly_due: int


@dataclass(frozen=True)
class _NormalizedContext:
    shop: str
    date: str
    headline: str
    gmv: float
    true_profit: float
    margin_pct: float
    orders: int
    aov: float
    money_at_risk_usd: float
    health_score: int | None
    health_grade: str
    health_level: str  # "healthy" | "watch" | "critical"
    reorders: tuple[_ReorderItem, ...]
    total_reorder_count: int
    urgent_today_count: int
    replies: tuple[_ReplyItem, ...]
    total_reply_count: int
    leaks: tuple[_LeakItem, ...]
    total_leak_count: int
    tax: _TaxSummary | None
    sentinel_alerts: tuple[_AlertItem, ...]
    total_sentinel_count: int
    sentinel_severity: str  # "ok" | "warning" | "critical"
    sentinel_summary: str
    close_digest: str
    evidence_root: str
    chain_hash: str


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _safe_float(value: Any, default: float = 0.0) -> float:
    if value is None or isinstance(value, bool):
        return default
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(num) or math.isinf(num):
        return default
    return num


def _safe_optional_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(num) or math.isinf(num):
        return None
    return num


def _safe_int(value: Any, default: int = 0) -> int:
    if value is None or isinstance(value, bool):
        return default
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(num) or math.isinf(num):
        return default
    return int(round(num))


def _single_line(value: Any) -> str:
    return _WHITESPACE_RE.sub(" ", "" if value is None else str(value)).strip()


def _fmt_usd(value: Any) -> str:
    n = _safe_float(value, 0.0)
    return f"-${abs(n):,.2f}" if n < 0 else f"${n:,.2f}"


def _fmt_pct(value: Any) -> str:
    return f"{_safe_float(value, 0.0):.1f}%"


def _truncate(text: str, limit: int) -> str:
    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text
    if limit == 1:
        return "…"
    return text[: limit - 1].rstrip() + "…"


def _escape_slack_mrkdwn(value: Any) -> str:
    """Escape Slack mrkdwn special characters (`&`, `<`, `>`)."""
    raw = "" if value is None else str(value)
    return raw.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _cap_slack_mrkdwn(escaped: str, limit: int) -> str:
    """Cap an already Slack-mrkdwn-escaped string to `limit` without splitting `&amp;`/`&lt;`/`&gt;`."""
    if limit <= 0:
        return ""
    if len(escaped) <= limit:
        return escaped
    if limit == 1:
        return "…"
    cut = escaped[: limit - 1]
    amp = cut.rfind("&")
    if amp != -1 and ";" not in cut[amp:]:
        cut = cut[:amp]
    return cut.rstrip() + "…"


def _esc_html(value: Any) -> str:
    """HTML-escape text & attributes and neutralize Unicode line/paragraph separators."""
    return (
        html.escape("" if value is None else str(value), quote=True)
        .replace("\u2028", "&#8232;")
        .replace("\u2029", "&#8233;")
    )


def _format_citation(raw: Any, max_len: int = 140) -> str:
    """Normalize a citation string while preserving any `[file:line]` token verbatim."""
    if isinstance(raw, list):
        raw = next((item for item in raw if item is not None and str(item).strip()), "")
    text = _single_line(raw)
    if not text or len(text) <= max_len:
        return text
    match = _CITATION_TOKEN_RE.search(text)
    if match is None:
        return _truncate(text, max_len)
    token = match.group(0)
    if match.start() == 0:
        return _truncate(text, max(max_len, len(token)))
    remaining = max_len - len(token) - 1
    if remaining <= 4:
        return token
    return f"{token} {_truncate(text, remaining)}"


def _normalize_severity(raw: Any) -> str:
    tok = _single_line(raw).lower()
    if tok in _CRITICAL_TOKENS:
        return "critical"
    if tok in _WARNING_TOKENS:
        return "warning"
    if tok in ("info", "low", "ok", "pass", "healthy", "green"):
        return "info"
    return "warning"


def _extract_sentinel(
    sentinel: dict[str, Any] | None,
) -> tuple[tuple[_AlertItem, ...], int, str, str]:
    sdict = _as_dict(sentinel)
    if not sdict:
        return (), 0, "ok", ""

    raw_alerts: list[Any] = []
    for key in ("alerts", "breaches", "findings", "warnings"):
        candidate = sdict.get(key)
        if isinstance(candidate, list):
            raw_alerts = candidate
            break

    items: list[_AlertItem] = []
    for entry in raw_alerts:
        if isinstance(entry, dict):
            sev = _normalize_severity(
                entry.get("severity") or entry.get("level") or entry.get("priority") or "warning"
            )
            code = _single_line(
                entry.get("code")
                or entry.get("rule")
                or entry.get("type")
                or entry.get("category")
                or entry.get("metric")
                or ""
            )
            title = _single_line(
                entry.get("title")
                or entry.get("message")
                or entry.get("summary")
                or entry.get("detail")
                or entry.get("description")
                or code
                or "Margin alert"
            )
            detail = _single_line(
                entry.get("detail") or entry.get("description") or entry.get("message") or ""
            )
            if detail == title:
                detail = ""
            product = _single_line(entry.get("product") or entry.get("sku") or "")
            cite = _format_citation(entry.get("citation") or entry.get("evidence") or "")
            impact_30d = _safe_optional_float(entry.get("estimated_30d_impact_usd"))
            items.append(
                _AlertItem(
                    severity=sev,
                    code=code,
                    title=title,
                    detail=detail,
                    product=product,
                    citation=cite,
                    estimated_30d_impact_usd=impact_30d,
                )
            )
        elif isinstance(entry, str) and entry.strip():
            items.append(
                _AlertItem(
                    severity="warning",
                    code="",
                    title=_single_line(entry),
                    detail="",
                    product="",
                    citation="",
                )
            )

    sev_rank = {"critical": 0, "warning": 1, "info": 2}
    ordered = sorted(items, key=lambda a: sev_rank.get(a.severity, 1))
    summary = _single_line(sdict.get("summary") or sdict.get("headline") or sdict.get("message") or "")

    top_status = _single_line(
        sdict.get("status") or sdict.get("severity") or sdict.get("max_severity") or ""
    ).lower()
    if any(a.severity == "critical" for a in ordered) or (
        ordered and top_status in _CRITICAL_TOKENS
    ):
        overall = "critical"
    elif ordered:
        overall = "warning"
    else:
        overall = "ok"

    return tuple(ordered[:_MAX_SENTINEL_ITEMS]), len(ordered), overall, summary


def _extract_reorders(close: dict[str, Any]) -> tuple[tuple[_ReorderItem, ...], int, int]:
    raw_rows = [r for r in _as_list(close.get("reorder_sheet")) if isinstance(r, dict)]
    parsed: list[tuple[int, float, _ReorderItem]] = []
    urgent_today_count = 0
    for row in raw_rows:
        urgency = _single_line(row.get("urgency") or "watch")
        urg_upper = urgency.upper()
        if urg_upper == "ORDER TODAY":
            urgent_today_count += 1
            rank = 0
        elif urg_upper == "THIS WEEK":
            rank = 1
        else:
            rank = 2

        raw_days = row.get("days_left")
        days_num = _safe_float(raw_days, 999.0)
        days_str = f"{days_num:.1f}" if raw_days is not None and str(raw_days).strip() != "" else "?"
        item = _ReorderItem(
            product=_single_line(row.get("product") or "SKU"),
            on_hand=_safe_int(row.get("on_hand"), 0),
            days_left=days_str,
            reorder_qty=_safe_int(row.get("reorder_qty"), 0),
            supplier=_single_line(row.get("supplier") or ""),
            urgency=urgency,
            citation=_format_citation(row.get("citation") or ""),
        )
        parsed.append((rank, days_num, item))

    parsed.sort(key=lambda t: (t[0], t[1]))
    top = tuple(item for _, _, item in parsed[:_MAX_REORDER_ITEMS])
    return top, len(parsed), urgent_today_count


def _extract_replies(close: dict[str, Any]) -> tuple[tuple[_ReplyItem, ...], int]:
    raw_rows = [q for q in _as_list(close.get("reply_queue")) if isinstance(q, dict)]
    parsed: list[tuple[int, _ReplyItem]] = []
    for row in raw_rows:
        priority = _single_line(row.get("priority") or "P1-today")
        rank = 0 if priority.upper().startswith("P0") else 1
        item = _ReplyItem(
            priority=priority,
            channel=_single_line(row.get("channel") or "dm"),
            customer=_single_line(row.get("customer") or "Customer"),
            summary=_truncate(_single_line(row.get("summary") or ""), 120),
            citation=_format_citation(row.get("citation") or ""),
        )
        parsed.append((rank, item))

    parsed.sort(key=lambda t: t[0])
    top = tuple(item for _, item in parsed[:_MAX_REPLY_ITEMS])
    return top, len(parsed)


def _extract_leaks(close: dict[str, Any]) -> tuple[tuple[_LeakItem, ...], int]:
    raw_rows = [lk for lk in _as_list(close.get("money_leaks")) if isinstance(lk, dict)]
    parsed: list[_LeakItem] = []
    for row in raw_rows:
        parsed.append(
            _LeakItem(
                leak=_single_line(row.get("leak") or "leak"),
                amount_usd=_safe_optional_float(row.get("amount_usd")),
                note=_truncate(_single_line(row.get("note") or ""), 140),
                evidence=_format_citation(row.get("evidence") or ""),
            )
        )
    return tuple(parsed[:_MAX_LEAK_ITEMS]), len(parsed)


def _extract_tax(tax_reserve: dict[str, Any] | None) -> _TaxSummary | None:
    tdict = _as_dict(tax_reserve)
    if not tdict:
        return None
    return _TaxSummary(
        safe_to_spend_usd=_safe_float(tdict.get("safe_to_spend_from_period_usd"), 0.0),
        total_tax_reserve_usd=_safe_float(tdict.get("total_tax_reserve_usd"), 0.0),
        safe_after_risk_usd=_safe_float(tdict.get("safe_after_risk_usd"), 0.0),
        urgent_reorder_reserve_usd=_safe_float(tdict.get("urgent_reorder_reserve_usd"), 0.0),
        status=_single_line(tdict.get("status") or "HEALTHY").upper(),
        daily_transfer_note=_single_line(tdict.get("daily_transfer_note") or ""),
        next_irs_due_date=_single_line(tdict.get("next_irs_due_date") or ""),
        days_until_quarterly_due=_safe_int(tdict.get("days_until_quarterly_due"), 0),
    )


def _classify_health_level(
    *,
    true_profit: float,
    money_at_risk_usd: float,
    health_score: int | None,
    urgent_today_count: int,
    total_reply_count: int,
    total_leak_count: int,
    tax: _TaxSummary | None,
    sentinel_severity: str,
) -> str:
    if (
        sentinel_severity == "critical"
        or true_profit < 0.0
        or (health_score is not None and health_score < 50)
        or (tax is not None and tax.status == "CASH_SQUEEZE")
        or (money_at_risk_usd > 0.0 and (true_profit <= 0.0 or money_at_risk_usd >= true_profit))
        or urgent_today_count >= 3
    ):
        return "critical"
    if (
        sentinel_severity == "warning"
        or (health_score is not None and health_score < 80)
        or (tax is not None and tax.status == "TIGHT")
        or urgent_today_count > 0
        or total_reply_count > 0
        or money_at_risk_usd > 0.0
        or total_leak_count > 0
    ):
        return "watch"
    return "healthy"


def _extract_context(
    close: dict[str, Any],
    *,
    tax_reserve: dict[str, Any] | None = None,
    proof: dict[str, Any] | None = None,
    sentinel: dict[str, Any] | None = None,
    shop: str | None = None,
) -> _NormalizedContext:
    cdict = _as_dict(close)
    kpis = _as_dict(cdict.get("kpis"))
    health = _as_dict(cdict.get("health_score"))

    shop_name = _single_line(shop) if shop is not None and _single_line(shop) else _single_line(cdict.get("shop"))
    if not shop_name:
        shop_name = "our shop"

    close_date = _single_line(cdict.get("date"))
    headline = _single_line(cdict.get("headline"))

    gmv = _safe_float(kpis.get("gmv"), 0.0)
    true_profit = _safe_float(kpis.get("true_profit"), 0.0)
    margin_pct = _safe_float(kpis.get("margin_pct"), 0.0)
    orders = _safe_int(kpis.get("orders"), 0)
    aov = _safe_float(kpis.get("aov"), 0.0)
    money_at_risk_usd = _safe_float(kpis.get("money_at_risk_usd"), 0.0)

    health_score: int | None = None
    if "score" in health and health.get("score") is not None:
        health_score = max(0, min(100, _safe_int(health.get("score"), 0)))
    health_grade = _single_line(health.get("grade") or "")

    reorders, total_reorders, urgent_today_count = _extract_reorders(cdict)
    replies, total_replies = _extract_replies(cdict)
    leaks, total_leaks = _extract_leaks(cdict)
    tax = _extract_tax(tax_reserve)
    sentinel_alerts, total_sentinel, sentinel_severity, sentinel_summary = _extract_sentinel(sentinel)

    p_info = _as_dict(proof) or _as_dict(cdict.get("proof"))
    close_digest = _single_line(p_info.get("close_digest") or "")
    evidence_root = _single_line(p_info.get("evidence_root") or "")
    chain_hash = _single_line(p_info.get("chain_hash") or "")

    health_level = _classify_health_level(
        true_profit=true_profit,
        money_at_risk_usd=money_at_risk_usd,
        health_score=health_score,
        urgent_today_count=urgent_today_count,
        total_reply_count=total_replies,
        total_leak_count=total_leaks,
        tax=tax,
        sentinel_severity=sentinel_severity,
    )

    return _NormalizedContext(
        shop=shop_name,
        date=close_date,
        headline=headline,
        gmv=gmv,
        true_profit=true_profit,
        margin_pct=margin_pct,
        orders=orders,
        aov=aov,
        money_at_risk_usd=money_at_risk_usd,
        health_score=health_score,
        health_grade=health_grade,
        health_level=health_level,
        reorders=reorders,
        total_reorder_count=total_reorders,
        urgent_today_count=urgent_today_count,
        replies=replies,
        total_reply_count=total_replies,
        leaks=leaks,
        total_leak_count=total_leaks,
        tax=tax,
        sentinel_alerts=sentinel_alerts,
        total_sentinel_count=total_sentinel,
        sentinel_severity=sentinel_severity,
        sentinel_summary=sentinel_summary,
        close_digest=close_digest,
        evidence_root=evidence_root,
        chain_hash=chain_hash,
    )


def _health_badge_text(ctx: _NormalizedContext) -> str:
    label = {"healthy": "HEALTHY", "watch": "WATCH", "critical": "CRITICAL"}[ctx.health_level]
    if ctx.health_score is not None:
        grade_part = f" Grade {ctx.health_grade}" if ctx.health_grade else ""
        return f"{label} ({ctx.health_score}/100{grade_part})"
    return label


def _title_plain(ctx: _NormalizedContext) -> str:
    if ctx.date:
        return f"Daily Close · {ctx.shop} ({ctx.date})"
    return f"Daily Close · {ctx.shop}"


def _vcp_prefix_line(ctx: _NormalizedContext, *, full_hashes: bool = False) -> str:
    if ctx.close_digest or ctx.evidence_root:
        cd = ctx.close_digest if full_hashes else ctx.close_digest[:_VCP_PREFIX_LEN]
        er = ctx.evidence_root if full_hashes else ctx.evidence_root[:_VCP_PREFIX_LEN]
        parts = ["VCP v1"]
        if cd:
            parts.append(f"close_digest: {cd}")
        if er:
            parts.append(f"evidence_root: {er}")
        parts.append("Offline · $0")
        return " · ".join(parts)
    return "Omni-One Daily Close · Deterministic · Offline · $0"


def _format_alert_plain(alert: _AlertItem) -> str:
    prefix = f"[{alert.severity.upper()}]"
    code_part = f" {alert.code}:" if alert.code and alert.code.lower() not in alert.title.lower() else ""
    prod_part = f" ({alert.product})" if alert.product and alert.product.lower() not in alert.title.lower() else ""
    impact_part = (
        f" (est. {_fmt_usd(alert.estimated_30d_impact_usd)}/30d)"
        if alert.estimated_30d_impact_usd is not None and alert.estimated_30d_impact_usd > 0.0
        else ""
    )
    detail_part = f" — {alert.detail}" if alert.detail else ""
    cite_part = f" | {alert.citation}" if alert.citation else ""
    return f"{prefix}{code_part} {alert.title}{prod_part}{impact_part}{detail_part}{cite_part}"


def _format_reorder_plain(item: _ReorderItem) -> str:
    sup = f", supplier: {item.supplier}" if item.supplier else ""
    cite = f" | {item.citation}" if item.citation else ""
    return (
        f"[{item.urgency}] {item.product} — order {item.reorder_qty} "
        f"(on hand {item.on_hand}, {item.days_left}d left{sup}){cite}"
    )


def _format_reply_plain(item: _ReplyItem) -> str:
    summary = f" — {item.summary}" if item.summary else ""
    cite = f" | {item.citation}" if item.citation else ""
    return f"[{item.priority}] ({item.channel}) {item.customer}{summary}{cite}"


def _format_leak_plain(item: _LeakItem) -> str:
    amt = f" ({_fmt_usd(item.amount_usd)})" if item.amount_usd is not None else ""
    note = f" — {item.note}" if item.note else ""
    cite = f" | {item.evidence}" if item.evidence else ""
    return f"{item.leak}{amt}{note}{cite}"


# ---------------------------------------------------------------------------
# 1. Slack Incoming Webhook Block Kit Builder
# ---------------------------------------------------------------------------


def _slack_section(mrkdwn_text: str) -> dict[str, Any]:
    return {
        "type": "section",
        "text": {
            "type": "mrkdwn",
            "text": _cap_slack_mrkdwn(mrkdwn_text, _SLACK_SECTION_TEXT_MAX),
        },
    }


def _slack_field(label: str, value_mrkdwn: str) -> dict[str, str]:
    raw = f"*{_escape_slack_mrkdwn(label)}*\n{value_mrkdwn}"
    return {
        "type": "mrkdwn",
        "text": _cap_slack_mrkdwn(raw, _SLACK_FIELD_TEXT_MAX),
    }


def build_slack_blocks(
    close: dict[str, Any],
    *,
    tax_reserve: dict[str, Any] | None = None,
    proof: dict[str, Any] | None = None,
    sentinel: dict[str, Any] | None = None,
    shop: str | None = None,
) -> dict[str, Any]:
    """Build a Slack Incoming Webhook Block Kit payload with verbatim `[file:line]` citations."""
    ctx = _extract_context(close, tax_reserve=tax_reserve, proof=proof, sentinel=sentinel, shop=shop)

    # Plain-text fallback (escaped for Slack notification mrkdwn)
    fallback_parts = [
        f"Daily Close · {_escape_slack_mrkdwn(ctx.shop)}"
        + (f" ({_escape_slack_mrkdwn(ctx.date)})" if ctx.date else ""),
        f"GMV {_fmt_usd(ctx.gmv)}",
        f"True Profit {_fmt_usd(ctx.true_profit)} ({_fmt_pct(ctx.margin_pct)})",
        f"At Risk {_fmt_usd(ctx.money_at_risk_usd)}",
    ]
    if ctx.tax is not None:
        fallback_parts.append(f"Safe-to-Spend {_fmt_usd(ctx.tax.safe_to_spend_usd)}")
        fallback_parts.append(f"Tax Vault {_fmt_usd(ctx.tax.total_tax_reserve_usd)}")
    if ctx.sentinel_alerts:
        fallback_parts.insert(
            0,
            f"[SENTINEL {ctx.sentinel_severity.upper()}: {ctx.total_sentinel_count} alert(s)]",
        )
    fallback_text = _cap_slack_mrkdwn(" | ".join(fallback_parts), _SLACK_CONTENT_TEXT_MAX)

    blocks: list[dict[str, Any]] = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": _truncate(_title_plain(ctx), _SLACK_HEADER_MAX),
                "emoji": True,
            },
        }
    ]

    # Optional Margin Sentinel alert banner
    if ctx.sentinel_alerts:
        icon = ":rotating_light:" if ctx.sentinel_severity == "critical" else ":warning:"
        banner_head = (
            f"{icon} *Margin Sentinel {ctx.sentinel_severity.upper()}* "
            f"({ctx.total_sentinel_count} alert{'s' if ctx.total_sentinel_count != 1 else ''})"
        )
        lines = [banner_head]
        if ctx.sentinel_summary:
            lines.append(_escape_slack_mrkdwn(ctx.sentinel_summary))
        for alert in ctx.sentinel_alerts:
            lines.append(f"• {_escape_slack_mrkdwn(_format_alert_plain(alert))}")
        if ctx.total_sentinel_count > len(ctx.sentinel_alerts):
            extra = ctx.total_sentinel_count - len(ctx.sentinel_alerts)
            lines.append(f"_…and {extra} more sentinel alert(s)_")
        blocks.append(_slack_section("\n".join(lines)))

    # Summary / headline section
    summary_lines = [
        f"*Shop:* {_escape_slack_mrkdwn(ctx.shop)} · *Status:* {_escape_slack_mrkdwn(_health_badge_text(ctx))}"
    ]
    if ctx.headline:
        summary_lines.append(_escape_slack_mrkdwn(ctx.headline))
    blocks.append(_slack_section("\n".join(summary_lines)))
    blocks.append({"type": "divider"})

    # KPI fields section (max 10 fields)
    gmv_val = f"{_fmt_usd(ctx.gmv)}" + (f" ({ctx.orders} orders)" if ctx.orders else "")
    fields: list[dict[str, str]] = [
        _slack_field("GMV", _escape_slack_mrkdwn(gmv_val)),
        _slack_field("True Profit", _escape_slack_mrkdwn(_fmt_usd(ctx.true_profit))),
        _slack_field("Margin", _escape_slack_mrkdwn(_fmt_pct(ctx.margin_pct))),
        _slack_field("Money at Risk", _escape_slack_mrkdwn(_fmt_usd(ctx.money_at_risk_usd))),
    ]
    if ctx.tax is not None:
        safe_val = f"{_fmt_usd(ctx.tax.safe_to_spend_usd)} ({ctx.tax.status})"
        fields.append(_slack_field("Safe-to-Spend", _escape_slack_mrkdwn(safe_val)))
        fields.append(_slack_field("Tax Vault", _escape_slack_mrkdwn(_fmt_usd(ctx.tax.total_tax_reserve_usd))))
    blocks.append({"type": "section", "fields": fields[:_SLACK_MAX_FIELDS]})

    # Urgent reorders (ORDER TODAY prioritized)
    if ctx.reorders:
        blocks.append({"type": "divider"})
        r_lines = ["*Urgent Reorders*"]
        for r in ctx.reorders:
            r_lines.append(f"• {_escape_slack_mrkdwn(_format_reorder_plain(r))}")
        if ctx.total_reorder_count > len(ctx.reorders):
            r_lines.append(f"_…and {ctx.total_reorder_count - len(ctx.reorders)} more reorder(s)_")
        blocks.append(_slack_section("\n".join(r_lines)))

    # Priority customer replies (P0 prioritized)
    if ctx.replies:
        blocks.append({"type": "divider"})
        q_lines = ["*Priority Replies*"]
        for q in ctx.replies:
            q_lines.append(f"• {_escape_slack_mrkdwn(_format_reply_plain(q))}")
        if ctx.total_reply_count > len(ctx.replies):
            q_lines.append(f"_…and {ctx.total_reply_count - len(ctx.replies)} more message(s)_")
        blocks.append(_slack_section("\n".join(q_lines)))

    # Money leaks (optional)
    if ctx.leaks:
        blocks.append({"type": "divider"})
        l_lines = ["*Money Leaks*"]
        for lk in ctx.leaks:
            l_lines.append(f"• {_escape_slack_mrkdwn(_format_leak_plain(lk))}")
        if ctx.total_leak_count > len(ctx.leaks):
            l_lines.append(f"_…and {ctx.total_leak_count - len(ctx.leaks)} more leak(s)_")
        blocks.append(_slack_section("\n".join(l_lines)))

    # VCP cryptographic proof context block
    ctx_parts: list[str] = []
    if ctx.close_digest or ctx.evidence_root:
        ctx_parts.append("*VCP v1*")
        if ctx.close_digest:
            ctx_parts.append(f"close_digest: `{_escape_slack_mrkdwn(ctx.close_digest[:_VCP_PREFIX_LEN])}`")
        if ctx.evidence_root:
            ctx_parts.append(f"evidence_root: `{_escape_slack_mrkdwn(ctx.evidence_root[:_VCP_PREFIX_LEN])}`")
        ctx_parts.append("Offline · $0")
    else:
        ctx_parts.append("Omni-One Daily Close · Deterministic · Offline · $0")
    if ctx.tax is not None and ctx.tax.daily_transfer_note:
        ctx_parts.append(_escape_slack_mrkdwn(ctx.tax.daily_transfer_note))

    context_block: dict[str, Any] = {
        "type": "context",
        "elements": [
            {
                "type": "mrkdwn",
                "text": _cap_slack_mrkdwn(" · ".join(ctx_parts), _SLACK_CONTEXT_TEXT_MAX),
            }
        ],
    }

    # Guarantee total blocks <= 50 while always retaining header and VCP context block
    if len(blocks) >= _SLACK_MAX_BLOCKS:
        blocks = blocks[: _SLACK_MAX_BLOCKS - 1]
    blocks.append(context_block)

    return {
        "channel": "slack",
        "schema_version": NOTIFY_SCHEMA_VERSION,
        "text": fallback_text,
        "blocks": blocks,
    }


# ---------------------------------------------------------------------------
# 2. Discord Webhook Embed Builder
# ---------------------------------------------------------------------------


def _discord_embed_char_count(embed: dict[str, Any]) -> int:
    total = len(str(embed.get("title") or ""))
    total += len(str(embed.get("description") or ""))
    footer = embed.get("footer")
    if isinstance(footer, dict):
        total += len(str(footer.get("text") or ""))
    author = embed.get("author")
    if isinstance(author, dict):
        total += len(str(author.get("name") or ""))
    for field in embed.get("fields") or []:
        if isinstance(field, dict):
            total += len(str(field.get("name") or ""))
            total += len(str(field.get("value") or ""))
    return total


def _enforce_discord_embed_limits(embed: dict[str, Any]) -> dict[str, Any]:
    """Enforce every Discord Embed API character and count limit unconditionally."""
    title = _truncate(str(embed.get("title") or "Daily Close"), _DISCORD_TITLE_MAX)
    description = _truncate(str(embed.get("description") or ""), _DISCORD_DESC_MAX)

    raw_footer = embed.get("footer")
    footer_text = (
        _truncate(str(raw_footer.get("text") or ""), _DISCORD_FOOTER_MAX)
        if isinstance(raw_footer, dict)
        else ""
    )

    fields: list[dict[str, Any]] = []
    for raw_f in (embed.get("fields") or [])[:_DISCORD_MAX_FIELDS]:
        if not isinstance(raw_f, dict):
            continue
        name = _truncate(str(raw_f.get("name") or "Field").strip() or "Field", _DISCORD_FIELD_NAME_MAX)
        val = _truncate(str(raw_f.get("value") or "—").strip() or "—", _DISCORD_FIELD_VALUE_MAX)
        fields.append({"name": name, "value": val, "inline": bool(raw_f.get("inline", False))})

    result: dict[str, Any] = {
        "title": title,
        "description": description,
        "color": int(embed.get("color", _COLOR_HEALTHY)),
        "fields": fields,
        "footer": {"text": footer_text},
    }

    # Trim progressively if total characters exceed Discord's 6000-char embed ceiling
    overflow = _discord_embed_char_count(result) - _DISCORD_EMBED_TOTAL_MAX
    if overflow > 0 and len(result["description"]) > 120:
        target_desc = max(120, len(result["description"]) - overflow)
        result["description"] = _truncate(result["description"], target_desc)

    overflow = _discord_embed_char_count(result) - _DISCORD_EMBED_TOTAL_MAX
    if overflow > 0 and result["fields"]:
        for idx in range(len(result["fields"]) - 1, -1, -1):
            if overflow <= 0:
                break
            val_str = str(result["fields"][idx]["value"])
            if len(val_str) > 32:
                reducible = len(val_str) - 32
                cut = min(reducible, overflow)
                result["fields"][idx]["value"] = _truncate(val_str, len(val_str) - cut)
                overflow = _discord_embed_char_count(result) - _DISCORD_EMBED_TOTAL_MAX

    while _discord_embed_char_count(result) > _DISCORD_EMBED_TOTAL_MAX and len(result["fields"]) > 1:
        result["fields"].pop()

    overflow = _discord_embed_char_count(result) - _DISCORD_EMBED_TOTAL_MAX
    if overflow > 0 and len(result["footer"]["text"]) > 32:
        result["footer"]["text"] = _truncate(
            result["footer"]["text"], max(32, len(result["footer"]["text"]) - overflow)
        )

    overflow = _discord_embed_char_count(result) - _DISCORD_EMBED_TOTAL_MAX
    if overflow > 0:
        result["description"] = _truncate(
            result["description"], max(0, len(result["description"]) - overflow)
        )

    overflow = _discord_embed_char_count(result) - _DISCORD_EMBED_TOTAL_MAX
    if overflow > 0:
        result["title"] = _truncate(result["title"], max(1, len(result["title"]) - overflow))

    return result


def build_discord_embed(
    close: dict[str, Any],
    *,
    tax_reserve: dict[str, Any] | None = None,
    proof: dict[str, Any] | None = None,
    sentinel: dict[str, Any] | None = None,
    shop: str | None = None,
) -> dict[str, Any]:
    """Build a Discord Webhook Embed payload with health color-coding and API limit enforcement."""
    ctx = _extract_context(close, tax_reserve=tax_reserve, proof=proof, sentinel=sentinel, shop=shop)

    color = {
        "healthy": _COLOR_HEALTHY,
        "watch": _COLOR_WATCH,
        "critical": _COLOR_CRITICAL,
    }[ctx.health_level]

    content_prefix = (
        f"[SENTINEL {ctx.sentinel_severity.upper()}] " if ctx.sentinel_alerts else ""
    )
    content = _truncate(
        f"{content_prefix}{_title_plain(ctx)} — Profit {_fmt_usd(ctx.true_profit)} "
        f"({_fmt_pct(ctx.margin_pct)}) · At Risk {_fmt_usd(ctx.money_at_risk_usd)}",
        _DISCORD_CONTENT_MAX,
    )

    desc_parts = [f"Status: **{_health_badge_text(ctx)}**"]
    if ctx.headline:
        desc_parts.append(ctx.headline)
    if ctx.tax is not None and ctx.tax.daily_transfer_note:
        desc_parts.append(ctx.tax.daily_transfer_note)
    description = "\n".join(desc_parts)

    gmv_val = f"{_fmt_usd(ctx.gmv)}" + (f" ({ctx.orders} orders)" if ctx.orders else "")
    fields: list[dict[str, Any]] = [
        {"name": "GMV", "value": gmv_val, "inline": True},
        {"name": "True Profit", "value": _fmt_usd(ctx.true_profit), "inline": True},
        {"name": "Margin", "value": _fmt_pct(ctx.margin_pct), "inline": True},
        {"name": "Money at Risk", "value": _fmt_usd(ctx.money_at_risk_usd), "inline": True},
    ]

    if ctx.tax is not None:
        fields.append(
            {
                "name": "Safe-to-Spend",
                "value": f"{_fmt_usd(ctx.tax.safe_to_spend_usd)} ({ctx.tax.status})",
                "inline": True,
            }
        )
        fields.append(
            {
                "name": "Tax Vault",
                "value": _fmt_usd(ctx.tax.total_tax_reserve_usd),
                "inline": True,
            }
        )

    if ctx.sentinel_alerts:
        s_lines: list[str] = []
        if ctx.sentinel_summary:
            s_lines.append(ctx.sentinel_summary)
        for alert in ctx.sentinel_alerts:
            s_lines.append(f"• {_format_alert_plain(alert)}")
        if ctx.total_sentinel_count > len(ctx.sentinel_alerts):
            s_lines.append(f"…and {ctx.total_sentinel_count - len(ctx.sentinel_alerts)} more")
        fields.append(
            {
                "name": f"Margin Sentinel ({ctx.sentinel_severity.upper()})",
                "value": _truncate("\n".join(s_lines), _DISCORD_FIELD_VALUE_MAX),
                "inline": False,
            }
        )

    if ctx.reorders:
        r_lines = [f"• {_format_reorder_plain(r)}" for r in ctx.reorders]
        if ctx.total_reorder_count > len(ctx.reorders):
            r_lines.append(f"…and {ctx.total_reorder_count - len(ctx.reorders)} more")
        fields.append(
            {
                "name": "Urgent Reorders",
                "value": _truncate("\n".join(r_lines), _DISCORD_FIELD_VALUE_MAX),
                "inline": False,
            }
        )

    if ctx.replies:
        q_lines = [f"• {_format_reply_plain(q)}" for q in ctx.replies]
        if ctx.total_reply_count > len(ctx.replies):
            q_lines.append(f"…and {ctx.total_reply_count - len(ctx.replies)} more")
        fields.append(
            {
                "name": "Priority Replies",
                "value": _truncate("\n".join(q_lines), _DISCORD_FIELD_VALUE_MAX),
                "inline": False,
            }
        )

    if ctx.leaks:
        l_lines = [f"• {_format_leak_plain(lk)}" for lk in ctx.leaks]
        if ctx.total_leak_count > len(ctx.leaks):
            l_lines.append(f"…and {ctx.total_leak_count - len(ctx.leaks)} more")
        fields.append(
            {
                "name": "Money Leaks",
                "value": _truncate("\n".join(l_lines), _DISCORD_FIELD_VALUE_MAX),
                "inline": False,
            }
        )

    embed = _enforce_discord_embed_limits(
        {
            "title": _title_plain(ctx),
            "description": description,
            "color": color,
            "fields": fields,
            "footer": {"text": _vcp_prefix_line(ctx)},
        }
    )

    return {
        "channel": "discord",
        "schema_version": NOTIFY_SCHEMA_VERSION,
        "content": content,
        "embeds": [embed],
    }


# ---------------------------------------------------------------------------
# 3. Microsoft Teams AdaptiveCard v1.4 Builder
# ---------------------------------------------------------------------------


def build_teams_adaptive_card(
    close: dict[str, Any],
    *,
    tax_reserve: dict[str, Any] | None = None,
    proof: dict[str, Any] | None = None,
    sentinel: dict[str, Any] | None = None,
    shop: str | None = None,
) -> dict[str, Any]:
    """Build a Microsoft Teams Incoming Webhook AdaptiveCard v1.4 payload."""
    ctx = _extract_context(close, tax_reserve=tax_reserve, proof=proof, sentinel=sentinel, shop=shop)

    status_color = {
        "healthy": "Good",
        "watch": "Warning",
        "critical": "Attention",
    }[ctx.health_level]

    body: list[dict[str, Any]] = [
        {
            "type": "TextBlock",
            "text": _title_plain(ctx),
            "weight": "Bolder",
            "size": "Large",
            "wrap": True,
        },
        {
            "type": "TextBlock",
            "text": f"Status: {_health_badge_text(ctx)}"
            + (f" — {ctx.headline}" if ctx.headline else ""),
            "color": status_color,
            "spacing": "Small",
            "wrap": True,
        },
    ]

    # Optional Margin Sentinel alert container
    if ctx.sentinel_alerts:
        alert_items: list[dict[str, Any]] = [
            {
                "type": "TextBlock",
                "text": (
                    f"Margin Sentinel {ctx.sentinel_severity.upper()} "
                    f"({ctx.total_sentinel_count} alert{'s' if ctx.total_sentinel_count != 1 else ''})"
                ),
                "weight": "Bolder",
                "color": "Attention" if ctx.sentinel_severity == "critical" else "Warning",
                "wrap": True,
            }
        ]
        if ctx.sentinel_summary:
            alert_items.append(
                {"type": "TextBlock", "text": ctx.sentinel_summary, "spacing": "Small", "wrap": True}
            )
        for alert in ctx.sentinel_alerts:
            alert_items.append(
                {
                    "type": "TextBlock",
                    "text": f"- {_format_alert_plain(alert)}",
                    "spacing": "Small",
                    "wrap": True,
                }
            )
        body.append(
            {
                "type": "Container",
                "style": "attention" if ctx.sentinel_severity == "critical" else "warning",
                "bleed": True,
                "separator": True,
                "items": alert_items,
            }
        )

    # KPI FactSet
    gmv_val = f"{_fmt_usd(ctx.gmv)}" + (f" ({ctx.orders} orders)" if ctx.orders else "")
    facts: list[dict[str, str]] = [
        {"title": "GMV", "value": gmv_val},
        {"title": "True Profit", "value": _fmt_usd(ctx.true_profit)},
        {"title": "Margin", "value": _fmt_pct(ctx.margin_pct)},
        {"title": "Money at Risk", "value": _fmt_usd(ctx.money_at_risk_usd)},
    ]
    if ctx.tax is not None:
        facts.append(
            {"title": "Safe-to-Spend", "value": f"{_fmt_usd(ctx.tax.safe_to_spend_usd)} ({ctx.tax.status})"}
        )
        facts.append({"title": "Tax Vault", "value": _fmt_usd(ctx.tax.total_tax_reserve_usd)})
        if ctx.tax.daily_transfer_note:
            facts.append({"title": "Tax Transfer", "value": ctx.tax.daily_transfer_note})

    body.append({"type": "FactSet", "separator": True, "facts": facts})

    # Urgent Reorders
    if ctx.reorders:
        body.append(
            {
                "type": "TextBlock",
                "text": "Urgent Reorders",
                "weight": "Bolder",
                "separator": True,
                "wrap": True,
            }
        )
        for r in ctx.reorders:
            body.append(
                {
                    "type": "TextBlock",
                    "text": f"- {_format_reorder_plain(r)}",
                    "spacing": "Small",
                    "wrap": True,
                }
            )

    # Priority Replies
    if ctx.replies:
        body.append(
            {
                "type": "TextBlock",
                "text": "Priority Customer Replies",
                "weight": "Bolder",
                "separator": True,
                "wrap": True,
            }
        )
        for q in ctx.replies:
            body.append(
                {
                    "type": "TextBlock",
                    "text": f"- {_format_reply_plain(q)}",
                    "spacing": "Small",
                    "wrap": True,
                }
            )

    # Money Leaks
    if ctx.leaks:
        body.append(
            {
                "type": "TextBlock",
                "text": "Money Leaks",
                "weight": "Bolder",
                "separator": True,
                "wrap": True,
            }
        )
        for lk in ctx.leaks:
            body.append(
                {
                    "type": "TextBlock",
                    "text": f"- {_format_leak_plain(lk)}",
                    "spacing": "Small",
                    "wrap": True,
                }
            )

    # VCP Proof anchor
    body.append(
        {
            "type": "TextBlock",
            "text": _vcp_prefix_line(ctx),
            "size": "Small",
            "isSubtle": True,
            "separator": True,
            "wrap": True,
        }
    )

    return {
        "channel": "teams",
        "schema_version": NOTIFY_SCHEMA_VERSION,
        "type": "message",
        "attachments": [
            {
                "contentType": _TEAMS_CONTENT_TYPE,
                "contentUrl": None,
                "content": {
                    "$schema": _TEAMS_ADAPTIVE_SCHEMA,
                    "type": "AdaptiveCard",
                    "version": _TEAMS_ADAPTIVE_VERSION,
                    "body": body,
                },
            }
        ],
    }


# ---------------------------------------------------------------------------
# 4. Email Digest Builder (Plain Text + Inline-CSS Email-Safe HTML)
# ---------------------------------------------------------------------------


def build_email_digest(
    close: dict[str, Any],
    *,
    tax_reserve: dict[str, Any] | None = None,
    proof: dict[str, Any] | None = None,
    sentinel: dict[str, Any] | None = None,
    shop: str | None = None,
) -> dict[str, Any]:
    """Build a zero-external-asset, XSS-escaped Email Digest (subject, preheader, text & HTML)."""
    ctx = _extract_context(close, tax_reserve=tax_reserve, proof=proof, sentinel=sentinel, shop=shop)

    accent = {
        "healthy": _HEX_HEALTHY,
        "watch": _HEX_WATCH,
        "critical": _HEX_CRITICAL,
    }[ctx.health_level]

    alert_prefix = "[ALERT] " if ctx.sentinel_severity == "critical" else (
        "[WATCH] " if ctx.sentinel_alerts else ""
    )
    subject = _single_line(
        f"{alert_prefix}{_title_plain(ctx)} — Profit {_fmt_usd(ctx.true_profit)} ({_fmt_pct(ctx.margin_pct)})"
    )

    preheader_parts = [
        f"GMV {_fmt_usd(ctx.gmv)}",
        f"True Profit {_fmt_usd(ctx.true_profit)} ({_fmt_pct(ctx.margin_pct)})",
        f"At Risk {_fmt_usd(ctx.money_at_risk_usd)}",
    ]
    if ctx.tax is not None:
        preheader_parts.append(f"Safe-to-Spend {_fmt_usd(ctx.tax.safe_to_spend_usd)}")
    if ctx.urgent_today_count:
        preheader_parts.append(f"{ctx.urgent_today_count} ORDER TODAY")
    preheader = _truncate(" · ".join(preheader_parts), 160)

    # --- Plain text body ---
    text_lines: list[str] = [
        _title_plain(ctx),
        "=" * 64,
        f"Status: {_health_badge_text(ctx)}",
    ]
    if ctx.headline:
        text_lines.append(ctx.headline)
    text_lines.append("")

    if ctx.sentinel_alerts:
        text_lines.append(
            f"MARGIN SENTINEL {ctx.sentinel_severity.upper()} ({ctx.total_sentinel_count} alert(s))"
        )
        text_lines.append("-" * 64)
        if ctx.sentinel_summary:
            text_lines.append(ctx.sentinel_summary)
        for alert in ctx.sentinel_alerts:
            text_lines.append(f"  * {_format_alert_plain(alert)}")
        text_lines.append("")

    text_lines.extend(
        [
            "KEY METRICS",
            "-" * 64,
            f"  GMV:           {_fmt_usd(ctx.gmv)}"
            + (f" ({ctx.orders} orders, AOV {_fmt_usd(ctx.aov)})" if ctx.orders else ""),
            f"  True Profit:   {_fmt_usd(ctx.true_profit)}",
            f"  Margin:        {_fmt_pct(ctx.margin_pct)}",
            f"  Money at Risk: {_fmt_usd(ctx.money_at_risk_usd)}",
        ]
    )
    if ctx.tax is not None:
        text_lines.extend(
            [
                f"  Safe-to-Spend: {_fmt_usd(ctx.tax.safe_to_spend_usd)} ({ctx.tax.status})",
                f"  Tax Vault:     {_fmt_usd(ctx.tax.total_tax_reserve_usd)}",
            ]
        )
        if ctx.tax.daily_transfer_note:
            text_lines.append(f"  Tax Action:    {ctx.tax.daily_transfer_note}")
    text_lines.append("")

    text_lines.append("URGENT REORDERS")
    text_lines.append("-" * 64)
    if ctx.reorders:
        for r in ctx.reorders:
            text_lines.append(f"  * {_format_reorder_plain(r)}")
    else:
        text_lines.append("  Stock healthy — no urgent reorders today.")
    text_lines.append("")

    text_lines.append("PRIORITY CUSTOMER REPLIES")
    text_lines.append("-" * 64)
    if ctx.replies:
        for q in ctx.replies:
            text_lines.append(f"  * {_format_reply_plain(q)}")
    else:
        text_lines.append("  Zero urgent customer messages waiting.")
    text_lines.append("")

    if ctx.leaks:
        text_lines.append("MONEY LEAKS")
        text_lines.append("-" * 64)
        for lk in ctx.leaks:
            text_lines.append(f"  * {_format_leak_plain(lk)}")
        text_lines.append("")

    text_lines.extend(
        [
            "VERIFIABLE CLOSE PROTOCOL (VCP)",
            "-" * 64,
            f"  {_vcp_prefix_line(ctx, full_hashes=True)}",
        ]
    )
    text_body = "\n".join(text_lines)

    # --- Email-safe inline-CSS HTML body (zero scripts, zero links, zero external URLs) ---
    kpi_rows: list[tuple[str, str]] = [
        (
            "GMV",
            f"{_fmt_usd(ctx.gmv)}" + (f" ({ctx.orders} orders)" if ctx.orders else ""),
        ),
        ("True Profit", _fmt_usd(ctx.true_profit)),
        ("Margin", _fmt_pct(ctx.margin_pct)),
        ("Money at Risk", _fmt_usd(ctx.money_at_risk_usd)),
    ]
    if ctx.tax is not None:
        kpi_rows.append(
            ("Safe-to-Spend", f"{_fmt_usd(ctx.tax.safe_to_spend_usd)} ({ctx.tax.status})")
        )
        kpi_rows.append(("Tax Vault", _fmt_usd(ctx.tax.total_tax_reserve_usd)))

    kpi_html_rows: list[str] = []
    for idx in range(0, len(kpi_rows), 2):
        left_lbl, left_val = kpi_rows[idx]
        if idx + 1 < len(kpi_rows):
            right_lbl, right_val = kpi_rows[idx + 1]
            right_cell = (
                '<td width="50%" style="padding:10px 12px;border:1px solid #e2e8f0;background-color:#f8fafc;">'
                f'<div style="font-size:11px;text-transform:uppercase;color:#475569;">{_esc_html(right_lbl)}</div>'
                f'<div style="font-size:18px;font-weight:700;color:#0f172a;margin-top:4px;">{_esc_html(right_val)}</div>'
                "</td>"
            )
        else:
            right_cell = '<td width="50%" style="padding:10px 12px;border:1px solid #e2e8f0;background-color:#f8fafc;">&nbsp;</td>'
        kpi_html_rows.append(
            "<tr>"
            '<td width="50%" style="padding:10px 12px;border:1px solid #e2e8f0;background-color:#f8fafc;">'
            f'<div style="font-size:11px;text-transform:uppercase;color:#475569;">{_esc_html(left_lbl)}</div>'
            f'<div style="font-size:18px;font-weight:700;color:#0f172a;margin-top:4px;">{_esc_html(left_val)}</div>'
            "</td>"
            f"{right_cell}"
            "</tr>"
        )

    sentinel_html = ""
    if ctx.sentinel_alerts:
        s_border = _HEX_CRITICAL if ctx.sentinel_severity == "critical" else _HEX_WATCH
        s_bg = "#fef2f2" if ctx.sentinel_severity == "critical" else "#fffbeb"
        s_items = "".join(
            f'<li style="margin:4px 0;color:#0f172a;">{_esc_html(_format_alert_plain(a))}</li>'
            for a in ctx.sentinel_alerts
        )
        s_summary_html = (
            f'<p style="margin:4px 0 6px 0;color:#334155;">{_esc_html(ctx.sentinel_summary)}</p>'
            if ctx.sentinel_summary
            else ""
        )
        sentinel_html = (
            '<tr><td style="padding:0 20px 16px 20px;">'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
            f'style="background-color:{s_bg};border-left:4px solid {s_border};border-radius:4px;">'
            '<tr><td style="padding:12px 14px;">'
            f'<div style="font-weight:700;color:{s_border};font-size:13px;text-transform:uppercase;">'
            f"Margin Sentinel {_esc_html(ctx.sentinel_severity.upper())} "
            f"({ctx.total_sentinel_count} alert{'s' if ctx.total_sentinel_count != 1 else ''})</div>"
            f"{s_summary_html}"
            f'<ul style="margin:6px 0 0 18px;padding:0;font-size:13px;">{s_items}</ul>'
            "</td></tr></table>"
            "</td></tr>"
        )

    tax_note_html = ""
    if ctx.tax is not None and ctx.tax.daily_transfer_note:
        tax_note_html = (
            '<tr><td style="padding:0 20px 16px 20px;">'
            '<div style="padding:10px 12px;background-color:#eff6ff;border-left:4px solid #2563eb;'
            f'font-size:13px;font-weight:700;color:#1e3a8a;">{_esc_html(ctx.tax.daily_transfer_note)}</div>'
            "</td></tr>"
        )

    if ctx.reorders:
        reorder_trs = "".join(
            "<tr>"
            f'<td style="padding:8px;border-bottom:1px solid #e2e8f0;font-weight:700;color:#0f172a;">{_esc_html(r.product)}'
            f'<div style="font-size:11px;font-family:monospace;color:#475569;margin-top:2px;">{_esc_html(r.citation)}</div></td>'
            f'<td style="padding:8px;border-bottom:1px solid #e2e8f0;font-weight:700;color:{_HEX_CRITICAL if r.urgency.upper() == "ORDER TODAY" else _HEX_WATCH};">{_esc_html(r.urgency)}</td>'
            f'<td style="padding:8px;border-bottom:1px solid #e2e8f0;color:#0f172a;">{r.on_hand} ({_esc_html(r.days_left)}d)</td>'
            f'<td style="padding:8px;border-bottom:1px solid #e2e8f0;font-weight:700;color:#0f172a;">{r.reorder_qty}</td>'
            f'<td style="padding:8px;border-bottom:1px solid #e2e8f0;color:#334155;">{_esc_html(r.supplier)}</td>'
            "</tr>"
            for r in ctx.reorders
        )
        reorders_html = (
            '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
            'style="border-collapse:collapse;font-size:13px;">'
            '<tr style="background-color:#f1f5f9;">'
            '<th align="left" style="padding:8px;font-size:11px;text-transform:uppercase;color:#475569;">Product</th>'
            '<th align="left" style="padding:8px;font-size:11px;text-transform:uppercase;color:#475569;">Urgency</th>'
            '<th align="left" style="padding:8px;font-size:11px;text-transform:uppercase;color:#475569;">On Hand</th>'
            '<th align="left" style="padding:8px;font-size:11px;text-transform:uppercase;color:#475569;">Order Qty</th>'
            '<th align="left" style="padding:8px;font-size:11px;text-transform:uppercase;color:#475569;">Supplier</th>'
            f"</tr>{reorder_trs}</table>"
        )
    else:
        reorders_html = '<p style="margin:0;color:#059669;font-size:13px;">Stock healthy — no urgent reorders today.</p>'

    if ctx.replies:
        reply_trs = "".join(
            "<tr>"
            '<td style="padding:8px 0;border-bottom:1px solid #e2e8f0;">'
            f'<span style="display:inline-block;padding:2px 6px;border-radius:3px;font-size:11px;font-weight:700;'
            f'background-color:{"#fee2e2" if q.priority.upper().startswith("P0") else "#fef3c7"};'
            f'color:{_HEX_CRITICAL if q.priority.upper().startswith("P0") else _HEX_WATCH};">{_esc_html(q.priority)}</span> '
            f'<strong style="color:#0f172a;">{_esc_html(q.customer)}</strong> '
            f'<span style="color:#64748b;font-size:12px;">({_esc_html(q.channel)})</span>'
            f'<div style="margin:4px 0;color:#334155;font-size:13px;">{_esc_html(q.summary)}</div>'
            f'<div style="font-size:11px;font-family:monospace;color:#475569;">{_esc_html(q.citation)}</div>'
            "</td></tr>"
            for q in ctx.replies
        )
        replies_html = (
            '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
            f'style="border-collapse:collapse;">{reply_trs}</table>'
        )
    else:
        replies_html = '<p style="margin:0;color:#059669;font-size:13px;">Zero urgent customer messages waiting.</p>'

    leaks_section_html = ""
    if ctx.leaks:
        leak_lis = "".join(
            f'<li style="margin:4px 0;color:#0f172a;">{_esc_html(_format_leak_plain(lk))}</li>'
            for lk in ctx.leaks
        )
        leaks_section_html = (
            '<tr><td style="padding:0 20px 16px 20px;">'
            '<div style="font-size:12px;font-weight:700;text-transform:uppercase;color:#475569;margin-bottom:6px;">'
            "Money Leaks</div>"
            f'<ul style="margin:0 0 0 18px;padding:0;font-size:13px;">{leak_lis}</ul>'
            "</td></tr>"
        )

    headline_html = (
        f'<p style="margin:6px 0 0 0;font-size:13px;color:#334155;">{_esc_html(ctx.headline)}</p>'
        if ctx.headline
        else ""
    )

    html_body = (
        "<!DOCTYPE html>"
        '<html lang="en">'
        '<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{_esc_html(subject)}</title></head>"
        '<body style="margin:0;padding:16px;background-color:#f8fafc;'
        'font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,Helvetica,Arial,sans-serif;color:#0f172a;">'
        f'<div style="display:none;max-height:0;overflow:hidden;opacity:0;">{_esc_html(preheader)}</div>'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:640px;margin:0 auto;'
        'background-color:#ffffff;border:1px solid #e2e8f0;border-radius:8px;overflow:hidden;">'
        f'<tr><td style="height:6px;background-color:{accent};font-size:0;line-height:0;">&nbsp;</td></tr>'
        '<tr><td style="padding:20px 20px 14px 20px;border-bottom:1px solid #e2e8f0;">'
        f'<div style="font-size:20px;font-weight:800;color:#0f172a;">{_esc_html(_title_plain(ctx))}</div>'
        f'<div style="font-size:12px;font-weight:700;color:{accent};margin-top:4px;">'
        f"Status: {_esc_html(_health_badge_text(ctx))}</div>"
        f"{headline_html}"
        "</td></tr>"
        f"{sentinel_html}"
        '<tr><td style="padding:16px 20px;">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;">'
        f"{''.join(kpi_html_rows)}"
        "</table></td></tr>"
        f"{tax_note_html}"
        '<tr><td style="padding:0 20px 16px 20px;">'
        '<div style="font-size:12px;font-weight:700;text-transform:uppercase;color:#475569;margin-bottom:8px;">'
        "Urgent Reorders</div>"
        f"{reorders_html}"
        "</td></tr>"
        '<tr><td style="padding:0 20px 16px 20px;">'
        '<div style="font-size:12px;font-weight:700;text-transform:uppercase;color:#475569;margin-bottom:8px;">'
        "Priority Customer Replies</div>"
        f"{replies_html}"
        "</td></tr>"
        f"{leaks_section_html}"
        '<tr><td style="padding:14px 20px;background-color:#f8fafc;border-top:1px solid #e2e8f0;'
        'font-size:11px;font-family:monospace;color:#475569;word-break:break-all;">'
        f"{_esc_html(_vcp_prefix_line(ctx, full_hashes=True))}"
        "</td></tr>"
        "</table></body></html>"
    )

    return {
        "channel": "email",
        "schema_version": NOTIFY_SCHEMA_VERSION,
        "subject": subject,
        "preheader": preheader,
        "text_body": text_body,
        "html_body": html_body,
    }


# ---------------------------------------------------------------------------
# 5. Unified Case-Insensitive Channel Dispatcher
# ---------------------------------------------------------------------------


def build_notification_payload(
    close: dict[str, Any],
    channel: str = "slack",
    *,
    tax_reserve: dict[str, Any] | None = None,
    proof: dict[str, Any] | None = None,
    sentinel: dict[str, Any] | None = None,
    shop: str | None = None,
) -> dict[str, Any]:
    """Dispatch a Daily Close to the requested notification channel (`slack`, `discord`, `teams`, `email`)."""
    normalized = str(channel or "").strip().lower()
    if normalized == "slack":
        return build_slack_blocks(
            close, tax_reserve=tax_reserve, proof=proof, sentinel=sentinel, shop=shop
        )
    if normalized == "discord":
        return build_discord_embed(
            close, tax_reserve=tax_reserve, proof=proof, sentinel=sentinel, shop=shop
        )
    if normalized == "teams":
        return build_teams_adaptive_card(
            close, tax_reserve=tax_reserve, proof=proof, sentinel=sentinel, shop=shop
        )
    if normalized == "email":
        return build_email_digest(
            close, tax_reserve=tax_reserve, proof=proof, sentinel=sentinel, shop=shop
        )
    supported = ", ".join(SUPPORTED_CHANNELS)
    raise ValueError(f"Unsupported notification channel {channel!r}. Supported channels: {supported}")


__all__ = [
    "NOTIFY_SCHEMA_VERSION",
    "SUPPORTED_CHANNELS",
    "build_discord_embed",
    "build_email_digest",
    "build_notification_payload",
    "build_slack_blocks",
    "build_teams_adaptive_card",
]
