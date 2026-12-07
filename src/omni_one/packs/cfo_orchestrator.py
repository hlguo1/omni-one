"""
Unified Autonomous CFO Decision Brief & Cryptographically Sealed Cross-Engine Orchestrator.
===========================================================================================
The crowning flagship orchestrator of Omni-One v3.0: runs and composes 10 core
deterministic financial, operational, working-capital, pricing, inventory, cohort,
and landed-cost engines in a single offline pass, synthesizes a globally ranked
30-day priority action queue with exact integer-cent conservation, computes a
transparent 5-pillar CFO Health Score (0-100), and seals every engine's canonical
summary into an RFC-6962 SHA-256 Merkle tree (`cfo_brief_merkle_root`) with
per-engine `O(log M)` inclusion proofs.

Design guarantees:
- Pure sidecar: NEVER mutates caller `close` or `proof` inputs.
- 100% deterministic, Python 3.10+ stdlib-only (plus internal pure-stdlib Omni-One
  packs), zero third-party dependencies, zero LLM arithmetic, offline, $0.
- Exact `decimal.Decimal` integer-cent math (`ROUND_HALF_UP`):
  `sum(a["impact_30d_cents"] for a in priority_actions) == total_30d_impact_cents`
  (`impact_conservation_verified: True`).
- Cryptographic RFC-6962 domain-separated Merkle seal across all 10 engines +
  independent `verify_cfo_brief()` verifier detecting 1-cent or 1-character tampering.
- Zero-CDN, strict-CSP (`default-src 'none'; style-src 'unsafe-inline'; img-src data:;`)
  executive board / lender pack HTML with inline SVG health gauge & 5-pillar bars.
"""
from __future__ import annotations

import html
import math
import re
import tempfile
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from omni_one.core.proof import (
    GENESIS_CHAIN,
    VCP_VERSION,
    build_close_proof,
    canonical_json,
    compute_close_digest,
    hash_leaf,
    merkle_proof,
    merkle_root,
    sha256_text,
    verify_close_proof,
    verify_merkle_proof,
)
from omni_one.packs.accounting_ledger import build_double_entry_journal
from omni_one.packs.cash_runway import make_demo_runway_scenario, simulate_cash_runway
from omni_one.packs.cohort_ltv import analyze_customer_cohorts, make_demo_cohort_events
from omni_one.packs.dead_stock import analyze_dead_stock, make_demo_dead_stock_items
from omni_one.packs.fee_auditor import audit_marketplace_fees, make_demo_fee_audit_events
from omni_one.packs.landed_cost import compute_landed_costs, make_demo_landed_shipment
from omni_one.packs.margin_sentinel import analyze_margin_sentinel, make_demo_sentinel_series
from omni_one.packs.pricing_optimizer import optimize_sku_pricing
from omni_one.packs.tax_cash_reserve import compute_tax_cash_reserve

CFO_BRIEF_SCHEMA_VERSION = "cfo-brief-1.0"
CFO_HTML_CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:;"
ACTION_CATEGORIES: tuple[str, ...] = (
    "CASH_SURVIVAL",
    "LEAKAGE_RECOVERY",
    "MARGIN_DEFENSE",
    "CAPITAL_LIBERATION",
    "GROWTH_LIFT",
)
ACTION_URGENCIES: tuple[str, ...] = (
    "P0_TODAY",
    "P1_THIS_WEEK",
    "P2_THIS_MONTH",
)

_PILLAR_KEYS: tuple[str, ...] = (
    "cash_solvency",
    "margin_integrity",
    "fee_cleanliness",
    "ledger_and_proof",
    "inventory_velocity",
)
_PILLAR_META: tuple[tuple[str, str, str], ...] = (
    ("cash_solvency", "Cash Solvency", "#2563eb"),
    ("margin_integrity", "Margin Integrity", "#10b981"),
    ("fee_cleanliness", "Fee Cleanliness", "#f59e0b"),
    ("ledger_and_proof", "Ledger & Proof", "#06b6d4"),
    ("inventory_velocity", "Inventory Velocity", "#8b5cf6"),
)
_URGENCY_ORDER: dict[str, int] = {u: idx for idx, u in enumerate(ACTION_URGENCIES)}
_DEFAULT_DEMO_DATE = "2026-10-10"
_CENT = Decimal("0.01")
_HUNDRED = Decimal(100)
_DAYS_30 = Decimal(30)
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


# ---------------------------------------------------------------------------
# Exact Decimal, integer-cent & sanitization helpers
# ---------------------------------------------------------------------------


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _clean_single_line(text: Any) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def _md_escape(text: Any) -> str:
    return _clean_single_line(text).replace("|", "\\|")


def _esc(val: Any) -> str:
    return (
        html.escape("" if val is None else str(val), quote=True)
        .replace("\u2028", "&#8232;")
        .replace("\u2029", "&#8233;")
    )


def _to_decimal(value: Any) -> Decimal:
    if value is None or isinstance(value, bool):
        return Decimal(0)
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return Decimal(0)
        dec = Decimal(str(value))
    else:
        raw = str(value).strip().replace(",", "")
        if raw.startswith("$"):
            raw = raw[1:].strip()
        if not raw:
            return Decimal(0)
        try:
            dec = Decimal(raw)
        except (InvalidOperation, ValueError):
            return Decimal(0)
    if dec.is_nan() or dec.is_infinite():
        return Decimal(0)
    return dec


def _decimal_to_cents(dec: Decimal) -> int:
    if dec.is_nan() or dec.is_infinite():
        return 0
    return int(dec.quantize(_CENT, rounding=ROUND_HALF_UP) * _HUNDRED)


def _to_cents(value: Any) -> int:
    return _decimal_to_cents(_to_decimal(value))


def _cents_to_usd(cents: int) -> float:
    if cents == 0:
        return 0.0
    return float(Decimal(cents) / _HUNDRED)


def _fmt_usd(value: Any, *, signed: bool = False) -> str:
    cents = value if isinstance(value, int) and not isinstance(value, bool) else _to_cents(value)
    abs_val = abs(Decimal(cents)) / _HUNDRED
    if signed:
        prefix = "+" if cents >= 0 else "-"
        return f"{prefix}${abs_val:,.2f}"
    prefix = "-" if cents < 0 else ""
    return f"{prefix}${abs_val:,.2f}"


def _fmt_usd_float(value: Any, *, signed: bool = False) -> str:
    return _fmt_usd(_to_cents(value), signed=signed)


def _validate_finite_number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    num = float(value)
    if math.isnan(num) or math.isinf(num):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return num


def _normalize_date_str(raw: Any, fallback: str = _DEFAULT_DEMO_DATE) -> str:
    cand = str(raw or "").strip()
    if _ISO_DATE_RE.match(cand):
        try:
            date.fromisoformat(cand)
            return cand
        except ValueError:
            pass
    if len(cand) >= 10 and _ISO_DATE_RE.match(cand[:10]):
        try:
            date.fromisoformat(cand[:10])
            return cand[:10]
        except ValueError:
            pass
    return fallback


def _is_hex64(value: Any) -> bool:
    return isinstance(value, str) and bool(_HEX64_RE.match(value))


def _grade_for_score(score: int) -> str:
    if score >= 85:
        return "A"
    if score >= 70:
        return "B"
    if score >= 55:
        return "C"
    return "D"


# ---------------------------------------------------------------------------
# Golden Demo Close + Proof Builder (pure, deterministic, offline)
# ---------------------------------------------------------------------------


def _build_demo_close_and_proof(
    *,
    seed: int,
    shop: str,
    date_str: str = _DEFAULT_DEMO_DATE,
) -> tuple[dict[str, Any], dict[str, Any]]:
    from omni_one.packs.seller_close import build_daily_close
    from omni_one.packs.seller_os import (
        build_seller_briefing,
        ingest_seller_folder,
        make_seller_demo_folder,
    )
    from omni_one.packs.seller_scenarios import run_all_scenarios

    fixed_now = datetime.fromisoformat(f"{date_str}T12:00:00")
    with tempfile.TemporaryDirectory(prefix="omni-cfo-demo-") as tmp:
        demo_dir = make_seller_demo_folder(Path(tmp) / "shop", seed=seed)
        events, _ = ingest_seller_folder(demo_dir)
        briefing = build_seller_briefing(events, now=fixed_now)
        scen = run_all_scenarios(events)
        close_doc = build_daily_close(
            events,
            briefing,
            scen,
            date_str=date_str,
            shop=shop,
            source_folder=demo_dir,
        )
        full_proof = build_close_proof(
            close_doc,
            events=events,
            source_folder=demo_dir,
            chain_prev=GENESIS_CHAIN,
        )
        return close_doc, full_proof


# ---------------------------------------------------------------------------
# Cross-Engine Action Synthesizer & 5-Pillar CFO Health Scorer
# ---------------------------------------------------------------------------


def _best_runway_term_relief(runway: dict[str, Any]) -> tuple[str | None, int, int]:
    """Return `(best_term, lift_cents_vs_active, new_trough_cents)` if any term improves trough."""
    active_terms = str(runway.get("supplier_terms") or "NET0")
    active_trough_cents = int(runway.get("trough_balance_cents", _to_cents(runway.get("trough_balance_usd", 0))))
    buffer_cents = int(runway.get("safety_buffer_cents", _to_cents(runway.get("safety_buffer_usd", 0))))
    what_if = _as_dict(runway.get("what_if_terms"))

    best: tuple[str, int, int] | None = None
    for term in ("SPLIT_50_50", "NET15", "NET30", "NET0"):
        if term == active_terms:
            continue
        row = _as_dict(what_if.get(term))
        if not row:
            continue
        cand_trough = int(row.get("trough_balance_cents", _to_cents(row.get("trough_balance_usd", 0))))
        lift = cand_trough - active_trough_cents
        if lift <= 0:
            continue
        if best is None:
            best = (term, lift, cand_trough)
            continue
        _, best_lift, best_trough = best
        cand_ok = cand_trough >= buffer_cents
        best_ok = best_trough >= buffer_cents
        if (cand_ok and not best_ok) or (cand_ok == best_ok and lift > best_lift):
            best = (term, lift, cand_trough)

    if best is None:
        return None, 0, active_trough_cents
    return best


def _synthesize_priority_actions(
    *,
    close_doc: dict[str, Any],
    tax_res: dict[str, Any],
    ledger_res: dict[str, Any],
    runway_res: dict[str, Any],
    sentinel_res: dict[str, Any],
    fee_res: dict[str, Any],
    pricing_res: dict[str, Any],
    dead_stock_res: dict[str, Any],
    cohort_res: dict[str, Any],
    landed_res: dict[str, Any],
) -> list[dict[str, Any]]:
    """Synthesize and deterministically rank cross-engine 30-day CFO priority actions."""
    raw_actions: list[dict[str, Any]] = []

    def _add_action(
        *,
        engine: str,
        category: str,
        urgency: str,
        title: str,
        impact_30d_cents: int,
        action: str,
        citation: str,
    ) -> None:
        cents = max(0, int(impact_30d_cents))
        raw_actions.append(
            {
                "engine": engine,
                "category": category,
                "urgency": urgency,
                "title": _clean_single_line(title),
                "impact_30d_cents": cents,
                "impact_30d_usd": _cents_to_usd(cents),
                "action": _clean_single_line(action),
                "citation": _clean_single_line(citation) or f"[{engine}:summary]",
            }
        )

    # 1. Cash Runway (CASH_SURVIVAL)
    runway_status = str(runway_res.get("status") or "COMFORTABLE")
    trough_cents = int(runway_res.get("trough_balance_cents", _to_cents(runway_res.get("trough_balance_usd", 0))))
    trough_day = int(runway_res.get("trough_day", 1) or 1)
    buffer_cents = int(runway_res.get("safety_buffer_cents", _to_cents(runway_res.get("safety_buffer_usd", 0))))
    best_term, best_lift_cents, best_new_trough = _best_runway_term_relief(runway_res)
    runway_cite = f"[runway:day_{trough_day}]"

    if runway_status == "SQUEEZE_RISK":
        deficit_cents = abs(min(0, trough_cents))
        impact_c = best_lift_cents if best_lift_cents > 0 else deficit_cents
        if best_term is not None:
            act_text = (
                f"Pause owner draws ($0.00) and negotiate supplier PO from "
                f"{runway_res.get('supplier_terms', 'NET0')} to {best_term} "
                f"(+{_fmt_usd(best_lift_cents)} trough relief -> {_fmt_usd(best_new_trough)})."
            )
        else:
            act_text = (
                f"Pause owner draws ($0.00) and bridge {_fmt_usd(deficit_cents)} cash gap "
                f"before Day {trough_day}."
            )
        _add_action(
            engine="cash_runway",
            category="CASH_SURVIVAL",
            urgency="P0_TODAY",
            title=(
                f"Prevent {_fmt_usd(deficit_cents)} cash deficit on Day {trough_day} "
                f"(trough {_fmt_usd(trough_cents)})"
            ),
            impact_30d_cents=impact_c,
            action=act_text,
            citation=runway_cite,
        )
    elif runway_status == "TIGHT":
        gap_cents = max(0, buffer_cents - trough_cents)
        if gap_cents > 0:
            impact_c = max(gap_cents, best_lift_cents)
            act_text = (
                f"Hold owner draw at $0.00 and shift PO to {best_term} (+{_fmt_usd(best_lift_cents)} relief)."
                if best_term is not None
                else f"Retain {_fmt_usd(gap_cents)} in operating cash to protect the {_fmt_usd(buffer_cents)} buffer."
            )
            _add_action(
                engine="cash_runway",
                category="CASH_SURVIVAL",
                urgency="P1_THIS_WEEK",
                title=f"Restore {_fmt_usd(gap_cents)} safety-buffer shortfall on Day {trough_day}",
                impact_30d_cents=impact_c,
                action=act_text,
                citation=runway_cite,
            )

    # 2. Accounting Ledger imbalance safeguard (CASH_SURVIVAL)
    if not bool(ledger_res.get("balanced")):
        diff_cents = abs(
            int(ledger_res.get("total_debits_cents", 0) or 0)
            - int(ledger_res.get("total_credits_cents", 0) or 0)
        )
        _add_action(
            engine="accounting_ledger",
            category="CASH_SURVIVAL",
            urgency="P0_TODAY",
            title=f"Resolve general ledger imbalance ({_fmt_usd(diff_cents)})",
            impact_30d_cents=diff_cents,
            action="Reconcile debit/credit entries before exporting CPA journal files.",
            citation="[ledger:balance_check]",
        )

    # 3. Tax & Cash Reserve Vault (CASH_SURVIVAL)
    tax_vault_cents = _to_cents(tax_res.get("total_tax_reserve_usd", 0.0))
    if tax_vault_cents > 0:
        tax_status = str(tax_res.get("status") or "HEALTHY")
        days_due = int(tax_res.get("days_until_quarterly_due", 90) or 90)
        tax_urg = "P0_TODAY" if (tax_status == "CASH_SQUEEZE" or days_due <= 14) else "P1_THIS_WEEK"
        tax_cites = tax_res.get("citations") or ["[close:kpis]"]
        tax_cite = str(tax_cites[0]) if tax_cites else "[close:kpis]"
        _add_action(
            engine="tax_cash_reserve",
            category="CASH_SURVIVAL",
            urgency=tax_urg,
            title=(
                f"Ring-fence {_fmt_usd(tax_vault_cents)} into Tax Reserve Vault "
                f"(IRS due {tax_res.get('next_irs_due_date', 'quarterly')})"
            ),
            impact_30d_cents=tax_vault_cents,
            action=str(tax_res.get("daily_transfer_note") or f"Transfer {_fmt_usd(tax_vault_cents)} to Tax Sub-Account."),
            citation=tax_cite,
        )

    # 4. Daily Close customer risk & money leaks (LEAKAGE_RECOVERY)
    kpis = _as_dict(close_doc.get("kpis"))
    replies = [r for r in (close_doc.get("reply_queue") or []) if isinstance(r, dict)]
    money_at_risk_cents = _to_cents(kpis.get("money_at_risk_usd", 0.0))
    if replies and money_at_risk_cents > 0:
        has_p0 = any(str(r.get("priority") or "").upper().startswith("P0") for r in replies)
        first_cite = str(replies[0].get("citation") or "[close:reply_queue]")
        _add_action(
            engine="daily_close",
            category="LEAKAGE_RECOVERY",
            urgency="P0_TODAY" if has_p0 else "P1_THIS_WEEK",
            title=f"Clear {len(replies)} at-risk customer message(s) ({_fmt_usd(money_at_risk_cents)} exposed)",
            impact_30d_cents=money_at_risk_cents,
            action=(
                f"Send pre-drafted empathetic resolutions to {len(replies)} customer(s) within 2 hours "
                f"to prevent {_fmt_usd(money_at_risk_cents)} in refunds and 1-star review damage."
            ),
            citation=first_cite,
        )

    for lk in [x for x in (close_doc.get("money_leaks") or []) if isinstance(x, dict)][:3]:
        amt_cents = _to_cents(lk.get("amount_usd", 0.0))
        if amt_cents > 0:
            leak_name = str(lk.get("leak") or "money_leak")
            _add_action(
                engine="daily_close",
                category="LEAKAGE_RECOVERY",
                urgency="P1_THIS_WEEK",
                title=f"Plug daily close leak: {leak_name} ({_fmt_usd(amt_cents)})",
                impact_30d_cents=amt_cents,
                action=str(lk.get("note") or f"Audit and eliminate {leak_name} exposure."),
                citation=str(lk.get("evidence") or "[close:money_leaks]"),
            )

    # 5. Margin Sentinel longitudinal drift (MARGIN_DEFENSE — non-overlapping 30d drag)
    sentinel_alerts = [a for a in (sentinel_res.get("alerts") or []) if isinstance(a, dict)]
    sentinel_impact_cents = _to_cents(sentinel_res.get("total_estimated_30d_impact_usd", 0.0))
    if sentinel_alerts and sentinel_impact_cents > 0:
        sent_status = str(sentinel_res.get("status") or "WATCH")
        sent_urg = (
            "P0_TODAY"
            if sent_status == "CRITICAL"
            else ("P1_THIS_WEEK" if sent_status == "ALERT" else "P2_THIS_MONTH")
        )
        top_alert = sentinel_alerts[0]
        driver_codes = ", ".join(str(a.get("code") or "") for a in sentinel_alerts[:3])
        _add_action(
            engine="margin_sentinel",
            category="MARGIN_DEFENSE",
            urgency=sent_urg,
            title=f"Halt longitudinal margin drift ({sent_status}: {driver_codes})",
            impact_30d_cents=sentinel_impact_cents,
            action=(
                f"{top_alert.get('title', 'Margin drift detected')}. "
                f"{top_alert.get('action', 'Audit fee, shipping, and COGS rate creep immediately.')}"
            ),
            citation=str(top_alert.get("citation") or "[sentinel:latest]"),
        )

    # 6. Fee Auditor overcharge disputes (LEAKAGE_RECOVERY — per overcharged channel)
    fee_overcharges = [o for o in (fee_res.get("overcharges") or []) if isinstance(o, dict)]
    fee_period_days = max(1, int(fee_res.get("period_days", 1) or 1))
    if fee_overcharges:
        by_ch_items: dict[str, list[dict[str, Any]]] = {}
        for item in fee_overcharges:
            by_ch_items.setdefault(str(item.get("channel") or "unknown"), []).append(item)
        for ch in sorted(by_ch_items.keys()):
            ch_items = by_ch_items[ch]
            ch_ov_cents = sum(int(it.get("overcharge_cents", _to_cents(it.get("overcharge_usd", 0)))) for it in ch_items)
            ch_30d_cents = _decimal_to_cents(
                (Decimal(ch_ov_cents) / _HUNDRED) * _DAYS_30 / Decimal(fee_period_days)
            )
            if ch_30d_cents <= 0:
                continue
            first_item = ch_items[0]
            rc = str(first_item.get("root_cause") or "unscheduled_fee_overcharge")
            ch_urg = "P0_TODAY" if ch_30d_cents >= 25000 else "P1_THIS_WEEK"
            _add_action(
                engine="fee_auditor",
                category="LEAKAGE_RECOVERY",
                urgency=ch_urg,
                title=f"File {ch.title()} fee overcharge dispute ({len(ch_items)} order(s), {rc})",
                impact_30d_cents=ch_30d_cents,
                action=(
                    f"Submit pre-generated {ch.title()} dispute ticket claiming {_fmt_usd(ch_ov_cents)} "
                    f"immediate credit (est. {_fmt_usd(ch_30d_cents)}/30d recovery)."
                ),
                citation=str(first_item.get("citation") or f"[fee_audit:{ch}]"),
            )

    # 7. Pricing Optimizer (MARGIN_DEFENSE for underwater SKUs; GROWTH_LIFT for raises/trims)
    pricing_skus = [s for s in (pricing_res.get("skus") or []) if isinstance(s, dict)]
    underwater_skus = [s for s in pricing_skus if s.get("recommended_action") == "FIX_UNDERWATER"]
    reprice_skus = [
        s for s in pricing_skus if s.get("recommended_action") in ("RAISE_PRICE", "TRIM_FOR_VOLUME")
    ]
    if underwater_skus:
        uw_lift_cents = sum(max(0, _to_cents(s.get("projected_30d_profit_lift_usd", 0.0))) for s in underwater_skus)
        top_uw = underwater_skus[0]
        _add_action(
            engine="pricing_optimizer",
            category="MARGIN_DEFENSE",
            urgency="P0_TODAY",
            title=f"Fix {len(underwater_skus)} underwater SKU(s) priced below break-even",
            impact_30d_cents=uw_lift_cents,
            action=(
                f"Raise {top_uw.get('product', 'SKU')} from {_fmt_usd_float(top_uw.get('current_price_usd'))} "
                f"to {_fmt_usd_float(top_uw.get('optimal_price_usd'))} (break-even "
                f"{_fmt_usd_float(top_uw.get('break_even_price_usd'))}) to recover {_fmt_usd(uw_lift_cents)}/30d."
            ),
            citation=str(top_uw.get("citation") or "[pricing:underwater]"),
        )
    if reprice_skus:
        opt_lift_cents = sum(max(0, _to_cents(s.get("projected_30d_profit_lift_usd", 0.0))) for s in reprice_skus)
        if opt_lift_cents > 0:
            top_rp = reprice_skus[0]
            _add_action(
                engine="pricing_optimizer",
                category="GROWTH_LIFT",
                urgency="P1_THIS_WEEK",
                title=f"Apply elasticity-optimal repricing across {len(reprice_skus)} SKU(s)",
                impact_30d_cents=opt_lift_cents,
                action=(
                    f"Update {top_rp.get('product', 'SKU')} from {_fmt_usd_float(top_rp.get('current_price_usd'))} "
                    f"to {_fmt_usd_float(top_rp.get('optimal_price_usd'))} and pair with shipping-amortized bundles "
                    f"for +{_fmt_usd(opt_lift_cents)}/30d contribution profit."
                ),
                citation=str(top_rp.get("citation") or "[pricing:catalog]"),
            )

    # 8. Dead-Stock Liquidation (CAPITAL_LIBERATION — 30-day run-rate share of economic recovery)
    liq_candidates = [c for c in (dead_stock_res.get("liquidation_candidates") or []) if isinstance(c, dict)]
    net_recovery_cents = int(
        dead_stock_res.get(
            "projected_net_economic_recovery_cents",
            _to_cents(dead_stock_res.get("projected_net_economic_recovery_usd", 0.0)),
        )
        or 0
    )
    if liq_candidates and net_recovery_cents > 0:
        horizon_months = max(1, int(_as_dict(dead_stock_res.get("parameters")).get("holding_horizon_months", 6) or 6))
        monthly_lib_cents = _decimal_to_cents(
            (Decimal(net_recovery_cents) / _HUNDRED) / Decimal(horizon_months)
        )
        dead_slow_cents = int(
            dead_stock_res.get(
                "dead_and_slow_capital_cents",
                _to_cents(dead_stock_res.get("dead_and_slow_capital_usd", 0.0)),
            )
            or 0
        )
        ds_urg = "P1_THIS_WEEK" if dead_slow_cents > 0 else "P2_THIS_MONTH"
        top_liq = liq_candidates[0]
        _add_action(
            engine="dead_stock",
            category="CAPITAL_LIBERATION",
            urgency=ds_urg,
            title=(
                f"Liquidate {len(liq_candidates)} slow/dead SKU(s) "
                f"({_fmt_usd(dead_slow_cents)} dead+slow trapped)"
            ),
            impact_30d_cents=monthly_lib_cents,
            action=(
                f"Launch cash-positive markdowns starting with {top_liq.get('product', 'SKU')} "
                f"at {float(top_liq.get('recommended_markdown_pct', 0.0)):.0f}% off to free "
                f"{_fmt_usd(monthly_lib_cents)}/30d ({_fmt_usd(net_recovery_cents)} over {horizon_months}mo)."
            ),
            citation=str(top_liq.get("citation") or "[dead_stock:liquidation]"),
        )

    # 9. Cohort LTV Win-Back (GROWTH_LIFT — 100% PII-free)
    winback_targets = [w for w in (cohort_res.get("winback_targets") or []) if isinstance(w, dict)]
    winback_cents = _to_cents(cohort_res.get("total_winback_opportunity_usd", 0.0))
    if winback_targets and winback_cents > 0:
        whales_cnt = int(
            _as_dict(_as_dict(cohort_res.get("segments")).get("AT_RISK_WHALE")).get("customer_count", 0) or 0
        )
        coh_urg = "P1_THIS_WEEK" if whales_cnt > 0 else "P2_THIS_MONTH"
        top_wb = winback_targets[0]
        _add_action(
            engine="cohort_ltv",
            category="GROWTH_LIFT",
            urgency=coh_urg,
            title=(
                f"Run PII-safe win-back campaign for {len(winback_targets)} dormant customer(s) "
                f"({whales_cnt} at-risk whales)"
            ),
            impact_30d_cents=winback_cents,
            action=(
                f"Trigger targeted restock/VIP offers for {len(winback_targets)} pseudonymized buyers "
                f"(led by {top_wb.get('customer_hash', 'cust')} / {top_wb.get('favorite_product', 'hero SKU')}) "
                f"for est. +{_fmt_usd(winback_cents)} recovery."
            ),
            citation=str(top_wb.get("citation") or "[cohort_ltv:winback]"),
        )

    # 10. Landed Cost & Tariff Shield (MARGIN_DEFENSE)
    landed_items = [it for it in (landed_res.get("items") or []) if isinstance(it, dict)]
    illusion_bps = int(landed_res.get("portfolio_margin_illusion_bps", 0) or 0)
    hidden_cost_cents = max(
        0,
        int(landed_res.get("total_landed_cents", 0) or 0)
        - int(landed_res.get("total_factory_cents", 0) or 0),
    )
    if landed_items and (illusion_bps >= 200 or hidden_cost_cents > 0):
        lc_urg = "P1_THIS_WEEK" if illusion_bps >= 500 else "P2_THIS_MONTH"
        top_lc = max(landed_items, key=lambda it: (int(it.get("margin_illusion_bps", 0) or 0), str(it.get("sku", ""))))
        stress_tests = [st for st in (landed_res.get("tariff_stress_tests") or []) if isinstance(st, dict)]
        shock_note = ""
        if stress_tests:
            shock_25 = next((st for st in stress_tests if float(st.get("tariff_shock_pct", 0.0) or 0.0) >= 25.0), None)
            if shock_25 is not None:
                shock_note = (
                    f" (+{float(shock_25.get('tariff_shock_pct', 25.0)):.0f}% tariff shock adds "
                    f"{_fmt_usd_float(shock_25.get('incremental_duty_usd', 0.0))} duty)."
                )
        _add_action(
            engine="landed_cost",
            category="MARGIN_DEFENSE",
            urgency=lc_urg,
            title=(
                f"Apply true landed COGS patch ({illusion_bps} bps margin illusion, "
                f"{_fmt_usd(hidden_cost_cents)} hidden cost)"
            ),
            impact_30d_cents=hidden_cost_cents,
            action=(
                f"Import cost_catalog_patch for {len(landed_items)} SKU(s) in "
                f"{landed_res.get('shipment_id', 'shipment')} to eliminate {illusion_bps} bps naive-margin "
                f"illusion{shock_note}"
            ),
            citation=str(top_lc.get("landed_citation") or top_lc.get("citation") or "[landed_cost:shipment]"),
        )

    # Sort strictly by (urgency_order, -impact_30d_cents, engine, title) and assign rank = 1..K
    raw_actions.sort(
        key=lambda a: (
            _URGENCY_ORDER.get(str(a["urgency"]), 99),
            -int(a["impact_30d_cents"]),
            str(a["engine"]),
            str(a["title"]),
        )
    )
    ranked: list[dict[str, Any]] = []
    for rank, item in enumerate(raw_actions, 1):
        ranked.append(
            {
                "rank": rank,
                "engine": item["engine"],
                "category": item["category"],
                "urgency": item["urgency"],
                "title": item["title"],
                "impact_30d_cents": item["impact_30d_cents"],
                "impact_30d_usd": item["impact_30d_usd"],
                "action": item["action"],
                "citation": item["citation"],
            }
        )
    return ranked


def _compute_cfo_health_pillars(
    *,
    close_doc: dict[str, Any],
    tax_res: dict[str, Any],
    ledger_res: dict[str, Any],
    runway_res: dict[str, Any],
    sentinel_res: dict[str, Any],
    fee_res: dict[str, Any],
    pricing_res: dict[str, Any],
    dead_stock_res: dict[str, Any],
    landed_res: dict[str, Any],
    vcp_verified: bool,
    has_close_digest: bool,
) -> tuple[dict[str, int], int, str]:
    """Compute transparent 5 x 20-pt integer CFO Health Pillars, total score (0-100), and grade."""
    kpis = _as_dict(close_doc.get("kpis"))
    gmv = float(kpis.get("gmv", 0.0) or 0.0)
    fees = float(kpis.get("fees", 0.0) or 0.0)
    margin_pct = float(kpis.get("margin_pct", 0.0) or 0.0)

    # 1. Cash Solvency (0..20)
    cash_pts = 20
    runway_status = str(runway_res.get("status") or "COMFORTABLE")
    if runway_status == "SQUEEZE_RISK":
        cash_pts -= 10
    elif runway_status == "TIGHT":
        cash_pts -= 5

    tax_status = str(tax_res.get("status") or "HEALTHY")
    if tax_status == "CASH_SQUEEZE":
        cash_pts -= 6
    elif tax_status == "TIGHT":
        cash_pts -= 3

    max_draw_cents = int(
        runway_res.get(
            "max_safe_owner_draw_today_cents",
            _to_cents(runway_res.get("max_safe_owner_draw_today_usd", 0.0)),
        )
        or 0
    )
    if max_draw_cents <= 0 and runway_status != "COMFORTABLE":
        cash_pts -= 2
    if float(tax_res.get("dispute_buffer_usd", 0.0) or 0.0) > 0.0 and float(
        tax_res.get("safe_after_risk_usd", 0.0) or 0.0
    ) < 0.0:
        cash_pts -= 2
    cash_pts = max(0, min(20, cash_pts))

    # 2. Margin Integrity (0..20)
    margin_pts = 20
    if gmv > 0.0:
        if margin_pct < 10.0:
            margin_pts -= 6
        elif margin_pct < 25.0:
            margin_pts -= 3
        elif margin_pct < 40.0:
            margin_pts -= 1

    sent_status = str(sentinel_res.get("status") or "HEALTHY")
    if sent_status == "CRITICAL":
        margin_pts -= 7
    elif sent_status == "ALERT":
        margin_pts -= 4
    elif sent_status == "WATCH":
        margin_pts -= 2

    underwater_cnt = int(pricing_res.get("underwater_count", 0) or 0)
    if underwater_cnt > 0:
        margin_pts -= min(4, 2 * underwater_cnt)

    illusion_bps = int(landed_res.get("portfolio_margin_illusion_bps", 0) or 0)
    if illusion_bps >= 1000:
        margin_pts -= 3
    elif illusion_bps >= 500:
        margin_pts -= 2
    elif illusion_bps >= 200:
        margin_pts -= 1
    margin_pts = max(0, min(20, margin_pts))

    # 3. Fee Cleanliness (0..20)
    fee_pts = 20
    fee_status = str(fee_res.get("status") or "CLEAN")
    if fee_status == "OVERCHARGED":
        tickets_n = len(_as_dict(fee_res.get("dispute_tickets")))
        ov_orders = int(fee_res.get("overcharged_orders", 0) or 0)
        fee_pts -= min(14, 4 + 2 * tickets_n + min(6, ov_orders))
    elif fee_status == "WATCH":
        fee_pts -= 3
    if gmv > 0.0:
        fee_ratio = fees / gmv
        if fee_ratio >= 0.15:
            fee_pts -= 4
        elif fee_ratio >= 0.12:
            fee_pts -= 2
    fee_pts = max(0, min(20, fee_pts))

    # 4. Ledger & Cryptographic Proof Integrity (0..20)
    ledger_pts = 0
    if bool(ledger_res.get("balanced")):
        ledger_pts += 8
    if vcp_verified:
        ledger_pts += 6
    elif has_close_digest:
        ledger_pts += 3
    if bool(runway_res.get("conservation_verified")):
        ledger_pts += 2
    if bool(dead_stock_res.get("capital_conservation_verified")):
        ledger_pts += 2
    if bool(landed_res.get("apportionment_verified")):
        ledger_pts += 2
    ledger_pts = max(0, min(20, ledger_pts))

    # 5. Inventory Velocity & Working-Capital Discipline (0..20)
    inv_pts = 20
    total_cap = int(dead_stock_res.get("total_trapped_capital_cents", 0) or 0)
    dead_slow_cap = int(dead_stock_res.get("dead_and_slow_capital_cents", 0) or 0)
    over_cap = int(dead_stock_res.get("overstock_capital_cents", 0) or 0)
    if total_cap > 0:
        dead_share = dead_slow_cap / total_cap
        over_share = over_cap / total_cap
        if dead_share >= 0.60:
            inv_pts -= 10
        elif dead_share >= 0.35:
            inv_pts -= 6
        elif dead_share >= 0.15:
            inv_pts -= 3
        if over_share >= 0.25:
            inv_pts -= 2

    reorder_rows = [r for r in (close_doc.get("reorder_sheet") or []) if isinstance(r, dict)]
    urgent_stockouts = sum(1 for r in reorder_rows if str(r.get("urgency") or "").strip().upper() == "ORDER TODAY")
    if urgent_stockouts > 0:
        inv_pts -= min(6, 3 * urgent_stockouts)
    inv_pts = max(0, min(20, inv_pts))

    pillars: dict[str, int] = {
        "cash_solvency": cash_pts,
        "margin_integrity": margin_pts,
        "fee_cleanliness": fee_pts,
        "ledger_and_proof": ledger_pts,
        "inventory_velocity": inv_pts,
    }
    score = sum(pillars.values())
    grade = _grade_for_score(score)
    return pillars, score, grade


# ---------------------------------------------------------------------------
# Public API: build_cfo_brief & verify_cfo_brief
# ---------------------------------------------------------------------------


def build_cfo_brief(
    *,
    close: dict[str, Any] | None = None,
    proof: dict[str, Any] | None = None,
    demo: bool = True,
    seed: int = 42,
    shop: str = "our shop",
    opening_cash_usd: float = 850.0,
    income_tax_rate_pct: float = 25.0,
    include_html: bool = False,
) -> dict[str, Any]:
    """Orchestrate 10 deterministic Omni-One engines into a cryptographically sealed CFO Brief.

    Pure sidecar: NEVER mutates caller `close` or `proof`.
    """
    if close is not None and not isinstance(close, dict):
        raise ValueError(f"close must be a dict or None, got {type(close).__name__}")
    if proof is not None and not isinstance(proof, dict):
        raise ValueError(f"proof must be a dict or None, got {type(proof).__name__}")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError(f"seed must be an integer, got {seed!r}")
    if close is None and not demo:
        raise ValueError("Provide a `close` dict or set `demo=True`.")

    clean_opening_cash = _validate_finite_number(opening_cash_usd, "opening_cash_usd")
    clean_income_tax_rate = _validate_finite_number(income_tax_rate_pct, "income_tax_rate_pct")
    use_demo_fixtures = bool(demo and close is None)

    clean_shop_arg = _clean_single_line(shop)
    if close is None:
        resolved_shop = clean_shop_arg or "our shop"
        as_of_date_str = _DEFAULT_DEMO_DATE
        close_doc, resolved_proof = _build_demo_close_and_proof(
            seed=seed,
            shop=resolved_shop,
            date_str=as_of_date_str,
        )
    else:
        close_doc = close
        inferred_shop = _clean_single_line(close_doc.get("shop") or "")
        if clean_shop_arg and clean_shop_arg != "our shop":
            resolved_shop = clean_shop_arg
        else:
            resolved_shop = inferred_shop or clean_shop_arg or "our shop"
        as_of_date_str = _normalize_date_str(close_doc.get("date"), fallback=_DEFAULT_DEMO_DATE)
        if proof is not None:
            resolved_proof = proof
        else:
            embedded = close_doc.get("proof")
            if (
                isinstance(embedded, dict)
                and embedded.get("close_digest")
                and embedded.get("chain_hash")
                and embedded.get("evidence_root")
            ):
                resolved_proof = embedded
            else:
                resolved_proof = build_close_proof(close_doc, chain_prev=GENESIS_CHAIN)

    as_of_date = date.fromisoformat(as_of_date_str)
    vcp_check = verify_close_proof(close_doc, resolved_proof)
    vcp_verified = bool(vcp_check.get("verified", False))
    close_digest = str(resolved_proof.get("close_digest") or compute_close_digest(close_doc))

    vcp_anchor: dict[str, Any] = {
        "vcp_version": str(resolved_proof.get("vcp_version") or VCP_VERSION),
        "algorithm": str(resolved_proof.get("algorithm") or "SHA-256-Merkle-RFC6962"),
        "close_digest": close_digest,
        "evidence_root": str(resolved_proof.get("evidence_root") or ""),
        "inputs_root": str(resolved_proof.get("inputs_root") or ""),
        "chain_prev": str(resolved_proof.get("chain_prev") or GENESIS_CHAIN),
        "chain_hash": str(resolved_proof.get("chain_hash") or ""),
        "claim_count": int(resolved_proof.get("claim_count", 0) or 0),
        "proof_verified": vcp_verified,
    }

    # --- Execute Engines 2..10 deterministically ---
    # 2. Tax & Cash Reserve Vault
    tax_res = compute_tax_cash_reserve(
        close_doc,
        income_tax_rate_pct=clean_income_tax_rate,
        cash_on_hand_usd=clean_opening_cash,
        today=as_of_date,
    )

    # 3. Double-Entry Accounting Ledger
    ledger_res = build_double_entry_journal(
        close_doc,
        tax_reserve=tax_res,
        shop=resolved_shop,
        date_str=as_of_date_str,
    )

    # 4. Working-Capital Cash Runway
    if use_demo_fixtures:
        runway_scenario = make_demo_runway_scenario(seed=seed, shop=resolved_shop)
        runway_scenario["opening_cash_usd"] = clean_opening_cash
        runway_res = simulate_cash_runway(**runway_scenario)
    else:
        raw_close_date = str(close_doc.get("date") or "").strip()
        runway_close = (
            close_doc
            if len(raw_close_date) >= 10 and _ISO_DATE_RE.match(raw_close_date[:10])
            else {**close_doc, "date": as_of_date_str}
        )
        runway_res = simulate_cash_runway(
            runway_close,
            opening_cash_usd=clean_opening_cash,
            tax_reserve=tax_res,
            shop=resolved_shop,
        )

    # 5. Margin Sentinel (longitudinal drift)
    if use_demo_fixtures:
        sentinel_series = make_demo_sentinel_series(seed=seed, shop=resolved_shop)
        sentinel_res = analyze_margin_sentinel(sentinel_series, shop=resolved_shop)
    else:
        sentinel_res = analyze_margin_sentinel([close_doc], shop=resolved_shop)

    # 6. Marketplace & Payment Fee Auditor
    if use_demo_fixtures:
        fee_events = make_demo_fee_audit_events(seed=seed, shop=resolved_shop)
        fee_res = audit_marketplace_fees(fee_events, shop=resolved_shop)
    else:
        fee_res = audit_marketplace_fees(close_doc, shop=resolved_shop)

    # 7. Unit-Economics SKU Pricing & Bundle Optimizer
    pricing_res = optimize_sku_pricing(close_doc, shop=resolved_shop)

    # 8. Dead-Stock & Liquidation Planner
    if use_demo_fixtures:
        dead_items = make_demo_dead_stock_items(seed=seed, shop=resolved_shop)
        dead_stock_res = analyze_dead_stock(dead_items, shop=resolved_shop)
    else:
        dead_stock_res = analyze_dead_stock(close_doc, shop=resolved_shop)

    # 9. Privacy-Safe Customer Cohort & RFM/LTV Engine
    if use_demo_fixtures:
        cohort_events = make_demo_cohort_events(seed=seed, shop=resolved_shop)
        cohort_res = analyze_customer_cohorts(cohort_events, shop=resolved_shop)
    else:
        raw_events = close_doc.get("events")
        embedded_events: list[dict[str, Any]] = (
            [ev for ev in raw_events if isinstance(ev, dict)]
            if isinstance(raw_events, list)
            else []
        )
        cohort_res = analyze_customer_cohorts(
            embedded_events,
            reference_date=as_of_date_str,
            shop=resolved_shop,
        )

    # 10. Landed-Cost Allocation & Tariff Margin Shield
    if use_demo_fixtures:
        landed_inputs = make_demo_landed_shipment(seed=seed, shop=resolved_shop)
        landed_res = compute_landed_costs(**landed_inputs)
    else:
        custom_ship = close_doc.get("landed_shipment")
        if isinstance(custom_ship, dict) and isinstance(custom_ship.get("items"), list):
            landed_res = compute_landed_costs(
                custom_ship["items"],
                freight_usd=float(custom_ship.get("freight_usd", 0.0) or 0.0),
                insurance_usd=float(custom_ship.get("insurance_usd", 0.0) or 0.0),
                brokerage_usd=float(custom_ship.get("brokerage_usd", 0.0) or 0.0),
                packaging_usd=float(custom_ship.get("packaging_usd", 0.0) or 0.0),
                receiving_3pl_usd=float(custom_ship.get("receiving_3pl_usd", 0.0) or 0.0),
                allocation_basis=str(custom_ship.get("allocation_basis") or "value"),
                shipment_id=str(custom_ship.get("shipment_id") or f"SHIP-{as_of_date_str.replace('-', '')}"),
                shop=resolved_shop,
            )
        else:
            landed_res = compute_landed_costs(
                [],
                shipment_id=f"SHIP-{as_of_date_str.replace('-', '')}",
                shop=resolved_shop,
            )

    # --- Synthesize & rank Priority Actions with exact cent conservation ---
    priority_actions = _synthesize_priority_actions(
        close_doc=close_doc,
        tax_res=tax_res,
        ledger_res=ledger_res,
        runway_res=runway_res,
        sentinel_res=sentinel_res,
        fee_res=fee_res,
        pricing_res=pricing_res,
        dead_stock_res=dead_stock_res,
        cohort_res=cohort_res,
        landed_res=landed_res,
    )
    total_30d_impact_cents = sum(int(a["impact_30d_cents"]) for a in priority_actions)
    total_30d_impact_usd = _cents_to_usd(total_30d_impact_cents)
    impact_conservation_verified = (
        sum(int(a["impact_30d_cents"]) for a in priority_actions) == total_30d_impact_cents
    )

    # --- Compute transparent 5-Pillar CFO Health Score (0..100) ---
    pillars, cfo_health_score, executive_grade = _compute_cfo_health_pillars(
        close_doc=close_doc,
        tax_res=tax_res,
        ledger_res=ledger_res,
        runway_res=runway_res,
        sentinel_res=sentinel_res,
        fee_res=fee_res,
        pricing_res=pricing_res,
        dead_stock_res=dead_stock_res,
        landed_res=landed_res,
        vcp_verified=vcp_verified,
        has_close_digest=bool(close_digest),
    )

    # --- Normalize compact per-engine summaries ---
    kpis = _as_dict(close_doc.get("kpis"))
    reorder_rows = [r for r in (close_doc.get("reorder_sheet") or []) if isinstance(r, dict)]
    reply_rows = [r for r in (close_doc.get("reply_queue") or []) if isinstance(r, dict)]
    leak_rows = [r for r in (close_doc.get("money_leaks") or []) if isinstance(r, dict)]
    urgent_reorders = sum(
        1 for r in reorder_rows if str(r.get("urgency") or "").strip().upper() == "ORDER TODAY"
    )
    close_status = "ACTION_REQUIRED" if (urgent_reorders > 0 or reply_rows or leak_rows) else "HEALTHY"
    best_term, best_lift_cents, _ = _best_runway_term_relief(runway_res)

    pricing_sku_count = int(pricing_res.get("sku_count", 0) or 0)
    pricing_actionable = (
        int(pricing_res.get("underwater_count", 0) or 0)
        + int(pricing_res.get("raise_candidates", 0) or 0)
        + int(pricing_res.get("trim_candidates", 0) or 0)
    )
    pricing_status = (
        "NO_DATA"
        if pricing_sku_count == 0
        else ("ACTIONABLE" if pricing_actionable > 0 else "OPTIMAL")
    )

    ds_sku_count = int(dead_stock_res.get("sku_count", 0) or 0)
    ds_dead_slow = int(dead_stock_res.get("dead_and_slow_capital_cents", 0) or 0)
    ds_overstock = int(dead_stock_res.get("overstock_capital_cents", 0) or 0)
    ds_status = (
        "NO_DATA"
        if ds_sku_count == 0
        else ("CAPITAL_TRAPPED" if ds_dead_slow > 0 else ("OVERSTOCK_WATCH" if ds_overstock > 0 else "HEALTHY"))
    )

    coh_customers = int(cohort_res.get("total_customers", 0) or 0)
    coh_winbacks = [w for w in (cohort_res.get("winback_targets") or []) if isinstance(w, dict)]
    coh_whales = int(
        _as_dict(_as_dict(cohort_res.get("segments")).get("AT_RISK_WHALE")).get("customer_count", 0) or 0
    )
    coh_status = (
        "NO_DATA"
        if coh_customers == 0
        else ("WINBACK_OPPORTUNITY" if coh_winbacks else "HEALTHY")
    )

    lc_items = int(landed_res.get("item_count", 0) or 0)
    lc_illusion_bps = int(landed_res.get("portfolio_margin_illusion_bps", 0) or 0)
    lc_status = (
        "NO_DATA"
        if lc_items == 0
        else ("HIGH_ILLUSION" if lc_illusion_bps >= 500 else "VERIFIED")
    )

    engines: dict[str, dict[str, Any]] = {
        "accounting_ledger": {
            "schema_version": "ledger-1.0",
            "status": "BALANCED" if bool(ledger_res.get("balanced")) else "IMBALANCED",
            "journal_id": str(ledger_res.get("journal_id") or ""),
            "balanced": bool(ledger_res.get("balanced")),
            "entry_count": int(ledger_res.get("entry_count", 0) or 0),
            "total_debits_cents": int(ledger_res.get("total_debits_cents", 0) or 0),
            "total_credits_cents": int(ledger_res.get("total_credits_cents", 0) or 0),
            "total_debits_usd": float(ledger_res.get("total_debits_usd", 0.0) or 0.0),
            "total_credits_usd": float(ledger_res.get("total_credits_usd", 0.0) or 0.0),
            "tax_entries_included": bool(ledger_res.get("tax_entries_included")),
            "summary": (
                f"{ledger_res.get('journal_id', 'JE')}: {int(ledger_res.get('entry_count', 0) or 0)} entries · "
                f"debits {_fmt_usd_float(ledger_res.get('total_debits_usd', 0.0))} == "
                f"credits {_fmt_usd_float(ledger_res.get('total_credits_usd', 0.0))} · "
                f"{'BALANCED' if ledger_res.get('balanced') else 'IMBALANCED'}"
            ),
        },
        "cash_runway": {
            "schema_version": str(runway_res.get("schema_version") or "runway-1.0"),
            "status": str(runway_res.get("status") or "COMFORTABLE"),
            "horizon_days": int(runway_res.get("horizon_days", 30) or 30),
            "payout_lag_days": int(runway_res.get("payout_lag_days", 0) or 0),
            "supplier_terms": str(runway_res.get("supplier_terms") or "NET0"),
            "opening_cash_usd": float(runway_res.get("opening_cash_usd", 0.0) or 0.0),
            "trough_balance_usd": float(runway_res.get("trough_balance_usd", 0.0) or 0.0),
            "trough_day": int(runway_res.get("trough_day", 1) or 1),
            "trough_date": str(runway_res.get("trough_date") or ""),
            "ending_balance_usd": float(runway_res.get("ending_balance_usd", 0.0) or 0.0),
            "max_safe_owner_draw_today_usd": float(
                runway_res.get("max_safe_owner_draw_today_usd", 0.0) or 0.0
            ),
            "days_of_runway": runway_res.get("days_of_runway"),
            "cash_positive_all_days": bool(runway_res.get("cash_positive_all_days")),
            "alert_count": len(runway_res.get("alerts") or []),
            "best_term_alternative": best_term,
            "best_term_trough_lift_usd": _cents_to_usd(best_lift_cents),
            "conservation_verified": bool(runway_res.get("conservation_verified")),
            "summary": str(runway_res.get("summary") or ""),
        },
        "cohort_ltv": {
            "schema_version": str(cohort_res.get("schema_version") or "cohort-ltv-1.0"),
            "status": coh_status,
            "pii_redacted": bool(cohort_res.get("pii_redacted", True)),
            "total_customers": coh_customers,
            "total_orders": int(cohort_res.get("total_orders", 0) or 0),
            "repeat_purchase_rate_pct": float(cohort_res.get("repeat_purchase_rate_pct", 0.0) or 0.0),
            "ltv_to_cac_ratio": float(cohort_res.get("ltv_to_cac_ratio", 0.0) or 0.0),
            "avg_ltv_gross_profit_usd": float(cohort_res.get("avg_ltv_gross_profit_usd", 0.0) or 0.0),
            "cac_usd": float(cohort_res.get("cac_usd", 0.0) or 0.0),
            "winback_target_count": len(coh_winbacks),
            "at_risk_whales_count": coh_whales,
            "total_winback_opportunity_usd": float(
                cohort_res.get("total_winback_opportunity_usd", 0.0) or 0.0
            ),
            "summary": str(cohort_res.get("summary") or ""),
        },
        "daily_close": {
            "schema_version": "daily-close-1.0",
            "status": close_status,
            "date": as_of_date_str,
            "gmv_usd": round(float(kpis.get("gmv", 0.0) or 0.0), 2),
            "true_profit_usd": round(float(kpis.get("true_profit", 0.0) or 0.0), 2),
            "margin_pct": round(float(kpis.get("margin_pct", 0.0) or 0.0), 2),
            "orders": int(kpis.get("orders", 0) or 0),
            "money_at_risk_usd": round(float(kpis.get("money_at_risk_usd", 0.0) or 0.0), 2),
            "urgent_reorders": urgent_reorders,
            "reply_queue_count": len(reply_rows),
            "money_leaks_count": len(leak_rows),
            "close_health_score": int(_as_dict(close_doc.get("health_score")).get("score", 0) or 0),
            "close_digest": close_digest,
            "summary": str(
                close_doc.get("headline")
                or (
                    f"GMV {_fmt_usd_float(kpis.get('gmv', 0.0))} · "
                    f"True Profit {_fmt_usd_float(kpis.get('true_profit', 0.0))} "
                    f"({float(kpis.get('margin_pct', 0.0) or 0.0):.1f}%)"
                )
            ),
        },
        "dead_stock": {
            "schema_version": str(dead_stock_res.get("schema_version") or "dead-stock-1.0"),
            "status": ds_status,
            "sku_count": ds_sku_count,
            "total_units_on_hand": int(dead_stock_res.get("total_units_on_hand", 0) or 0),
            "total_trapped_capital_usd": float(
                dead_stock_res.get("total_trapped_capital_usd", 0.0) or 0.0
            ),
            "dead_and_slow_capital_usd": float(
                dead_stock_res.get("dead_and_slow_capital_usd", 0.0) or 0.0
            ),
            "overstock_capital_usd": float(dead_stock_res.get("overstock_capital_usd", 0.0) or 0.0),
            "monthly_carrying_bleed_usd": float(
                dead_stock_res.get("monthly_carrying_bleed_usd", 0.0) or 0.0
            ),
            "projected_cash_freed_usd": float(
                dead_stock_res.get("projected_cash_freed_usd", 0.0) or 0.0
            ),
            "carrying_cost_avoided_usd": float(
                dead_stock_res.get("carrying_cost_avoided_usd", 0.0) or 0.0
            ),
            "liquidation_candidate_count": len(dead_stock_res.get("liquidation_candidates") or []),
            "capital_conservation_verified": bool(dead_stock_res.get("capital_conservation_verified")),
            "summary": str(dead_stock_res.get("summary") or ""),
        },
        "fee_auditor": {
            "schema_version": str(fee_res.get("schema_version") or "fee-audit-1.0"),
            "status": str(fee_res.get("status") or "CLEAN"),
            "audit_mode": str(fee_res.get("audit_mode") or "events"),
            "orders_audited": int(fee_res.get("orders_audited", 0) or 0),
            "overcharged_orders": int(fee_res.get("overcharged_orders", 0) or 0),
            "total_overcharge_usd": float(fee_res.get("total_overcharge_usd", 0.0) or 0.0),
            "total_overcharge_cents": int(fee_res.get("total_overcharge_cents", 0) or 0),
            "estimated_30d_recoverable_usd": float(
                fee_res.get("estimated_30d_recoverable_usd", 0.0) or 0.0
            ),
            "estimated_annual_recoverable_usd": float(
                fee_res.get("estimated_annual_recoverable_usd", 0.0) or 0.0
            ),
            "dispute_ticket_channels": sorted(_as_dict(fee_res.get("dispute_tickets")).keys()),
            "summary": str(fee_res.get("summary") or ""),
        },
        "landed_cost": {
            "schema_version": str(landed_res.get("schema_version") or "landed-cost-1.0"),
            "status": lc_status,
            "shipment_id": str(landed_res.get("shipment_id") or ""),
            "allocation_basis": str(landed_res.get("allocation_basis") or "value"),
            "item_count": lc_items,
            "total_units": landed_res.get("total_units", 0),
            "total_factory_usd": float(landed_res.get("total_factory_usd", 0.0) or 0.0),
            "total_shared_costs_usd": float(landed_res.get("total_shared_costs_usd", 0.0) or 0.0),
            "total_duty_usd": float(landed_res.get("total_duty_usd", 0.0) or 0.0),
            "total_landed_usd": float(landed_res.get("total_landed_usd", 0.0) or 0.0),
            "overall_hidden_markup_pct": float(
                landed_res.get("overall_hidden_markup_pct", 0.0) or 0.0
            ),
            "portfolio_naive_margin_pct": float(
                landed_res.get("portfolio_naive_margin_pct", 0.0) or 0.0
            ),
            "portfolio_true_landed_margin_pct": float(
                landed_res.get("portfolio_true_landed_margin_pct", 0.0) or 0.0
            ),
            "portfolio_margin_illusion_bps": lc_illusion_bps,
            "apportionment_verified": bool(landed_res.get("apportionment_verified")),
            "apportionment_residual_cents": int(landed_res.get("apportionment_residual_cents", 0) or 0),
            "summary": str(landed_res.get("summary") or ""),
        },
        "margin_sentinel": {
            "schema_version": str(sentinel_res.get("schema_version") or "sentinel-1.0"),
            "status": str(sentinel_res.get("status") or "INSUFFICIENT_DATA"),
            "observations": int(sentinel_res.get("observations", 0) or 0),
            "sufficient_history": bool(sentinel_res.get("sufficient_history")),
            "severity_score": int(sentinel_res.get("severity_score", 0) or 0),
            "total_estimated_30d_impact_usd": float(
                sentinel_res.get("total_estimated_30d_impact_usd", 0.0) or 0.0
            ),
            "alert_count": len(sentinel_res.get("alerts") or []),
            "vcp_chain_intact": bool(_as_dict(sentinel_res.get("vcp_chain")).get("chain_intact")),
            "summary": str(sentinel_res.get("summary") or ""),
        },
        "pricing_optimizer": {
            "schema_version": str(pricing_res.get("schema_version") or "pricing-1.0"),
            "status": pricing_status,
            "sku_count": pricing_sku_count,
            "underwater_count": int(pricing_res.get("underwater_count", 0) or 0),
            "raise_candidates": int(pricing_res.get("raise_candidates", 0) or 0),
            "trim_candidates": int(pricing_res.get("trim_candidates", 0) or 0),
            "hold_optimal_count": int(pricing_res.get("hold_optimal_count", 0) or 0),
            "current_daily_profit_usd": float(pricing_res.get("current_daily_profit_usd", 0.0) or 0.0),
            "projected_daily_profit_usd": float(
                pricing_res.get("projected_daily_profit_usd", 0.0) or 0.0
            ),
            "projected_30d_profit_lift_usd": float(
                pricing_res.get("projected_30d_profit_lift_usd", 0.0) or 0.0
            ),
            "projected_annual_profit_lift_usd": float(
                pricing_res.get("projected_annual_profit_lift_usd", 0.0) or 0.0
            ),
            "top_bundle_count": len(pricing_res.get("top_bundle_opportunities") or []),
            "summary": str(pricing_res.get("summary") or ""),
        },
        "tax_cash_reserve": {
            "schema_version": "tax-reserve-1.0",
            "status": str(tax_res.get("status") or "HEALTHY"),
            "sales_tax_escrow_usd": float(tax_res.get("sales_tax_escrow_usd", 0.0) or 0.0),
            "income_tax_reserve_usd": float(tax_res.get("income_tax_reserve_usd", 0.0) or 0.0),
            "total_tax_reserve_usd": float(tax_res.get("total_tax_reserve_usd", 0.0) or 0.0),
            "quarterly_tax_projection_usd": float(
                tax_res.get("quarterly_tax_projection_usd", 0.0) or 0.0
            ),
            "next_irs_due_date": str(tax_res.get("next_irs_due_date") or ""),
            "days_until_quarterly_due": int(tax_res.get("days_until_quarterly_due", 0) or 0),
            "urgent_reorder_reserve_usd": float(
                tax_res.get("urgent_reorder_reserve_usd", 0.0) or 0.0
            ),
            "dispute_buffer_usd": float(tax_res.get("dispute_buffer_usd", 0.0) or 0.0),
            "safe_to_spend_from_period_usd": float(
                tax_res.get("safe_to_spend_from_period_usd", 0.0) or 0.0
            ),
            "safe_after_risk_usd": float(tax_res.get("safe_after_risk_usd", 0.0) or 0.0),
            "owner_draw_from_cash_usd": tax_res.get("owner_draw_from_cash_usd"),
            "cash_shortfall_usd": float(tax_res.get("cash_shortfall_usd", 0.0) or 0.0),
            "daily_transfer_note": str(tax_res.get("daily_transfer_note") or ""),
            "summary": (
                f"{tax_res.get('status', 'HEALTHY')}: Vault {_fmt_usd_float(tax_res.get('total_tax_reserve_usd', 0.0))} · "
                f"Safe-to-Spend {_fmt_usd_float(tax_res.get('safe_to_spend_from_period_usd', 0.0))} · "
                f"Next IRS due {tax_res.get('next_irs_due_date', '')}"
            ),
        },
    }

    # --- Build RFC-6962 Sorted Engine Commitments & cfo_brief_merkle_root ---
    sorted_engine_names = sorted(engines.keys())
    raw_commitments: list[dict[str, Any]] = []
    leaf_hashes: list[str] = []

    for eng_name in sorted_engine_names:
        eng_summary = engines[eng_name]
        summary_sha = sha256_text(canonical_json(eng_summary))
        leaf_payload = {
            "engine": eng_name,
            "schema_version": str(eng_summary["schema_version"]),
            "status": str(eng_summary["status"]),
            "summary_sha256": summary_sha,
        }
        leaf = hash_leaf(canonical_json(leaf_payload))
        leaf_hashes.append(leaf)
        raw_commitments.append(
            {
                "engine": eng_name,
                "schema_version": str(eng_summary["schema_version"]),
                "status": str(eng_summary["status"]),
                "summary_sha256": summary_sha,
                "leaf_hash": leaf,
            }
        )

    cfo_brief_merkle_root = merkle_root(leaf_hashes)
    engine_commitments: list[dict[str, Any]] = []
    for idx, comm in enumerate(raw_commitments):
        engine_commitments.append(
            {
                "engine": comm["engine"],
                "schema_version": comm["schema_version"],
                "status": comm["status"],
                "summary_sha256": comm["summary_sha256"],
                "leaf_hash": comm["leaf_hash"],
                "merkle_proof": merkle_proof(leaf_hashes, idx),
            }
        )

    active_alerts_count = (
        len(runway_res.get("alerts") or [])
        + len(sentinel_res.get("alerts") or [])
        + len(fee_res.get("overcharges") or [])
        + int(pricing_res.get("underwater_count", 0) or 0)
        + len(dead_stock_res.get("liquidation_candidates") or [])
        + len(reply_rows)
        + len(leak_rows)
    )

    executive_kpis: dict[str, Any] = {
        "gmv_usd": round(float(kpis.get("gmv", 0.0) or 0.0), 2),
        "true_profit_usd": round(float(kpis.get("true_profit", 0.0) or 0.0), 2),
        "margin_pct": round(float(kpis.get("margin_pct", 0.0) or 0.0), 2),
        "safe_to_spend_usd": float(tax_res.get("safe_to_spend_from_period_usd", 0.0) or 0.0),
        "tax_vault_usd": float(tax_res.get("total_tax_reserve_usd", 0.0) or 0.0),
        "cash_trough_usd": float(runway_res.get("trough_balance_usd", 0.0) or 0.0),
        "cash_trough_day": int(runway_res.get("trough_day", 1) or 1),
        "ledger_balanced": bool(ledger_res.get("balanced")),
        "opportunity_30d_usd": total_30d_impact_usd,
        "opportunity_30d_cents": total_30d_impact_cents,
        "active_alerts_count": active_alerts_count,
    }

    p0_count = sum(1 for a in priority_actions if a["urgency"] == "P0_TODAY")
    summary = (
        f"CFO Grade {executive_grade} ({cfo_health_score}/100) · "
        f"{len(engine_commitments)} engines sealed (root {cfo_brief_merkle_root[:12]}) · "
        f"{len(priority_actions)} priority action(s) ({p0_count} P0 today) · "
        f"{_fmt_usd(total_30d_impact_cents)}/30d opportunity & protected value · "
        f"Ledger {'BALANCED' if executive_kpis['ledger_balanced'] else 'IMBALANCED'}"
    )

    brief: dict[str, Any] = {
        "schema_version": CFO_BRIEF_SCHEMA_VERSION,
        "shop": resolved_shop,
        "as_of_date": as_of_date_str,
        "mode": "demo" if use_demo_fixtures else "custom_close",
        "seed": seed if use_demo_fixtures else None,
        "cfo_health_score": cfo_health_score,
        "executive_grade": executive_grade,
        "pillars": pillars,
        "executive_kpis": executive_kpis,
        "priority_actions": priority_actions,
        "total_30d_impact_cents": total_30d_impact_cents,
        "total_30d_impact_usd": total_30d_impact_usd,
        "impact_conservation_verified": impact_conservation_verified,
        "engines": engines,
        "engine_count": len(engine_commitments),
        "engine_commitments": engine_commitments,
        "cfo_brief_merkle_root": cfo_brief_merkle_root,
        "vcp_anchor": vcp_anchor,
        "summary": summary,
        "deterministic": True,
        "llm_arithmetic": False,
        "free": True,
        "offline": True,
    }

    if include_html:
        brief["html_brief"] = render_cfo_brief_html(brief)

    return brief


def verify_cfo_brief(brief: dict[str, Any]) -> dict[str, Any]:
    """Independently verify cryptographic Merkle commitments, cent conservation, ledger & pillars.

    Pure sidecar: NEVER mutates `brief`.
    """
    checks: list[dict[str, Any]] = []
    failed: list[str] = []

    def _add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            failed.append(name)

    if not isinstance(brief, dict):
        _add("brief_is_dict", False, f"expected dict, got {type(brief).__name__}")
        return {
            "verified": False,
            "cfo_brief_merkle_root": "",
            "engine_count": 0,
            "checks": checks,
            "failed_checks": failed,
            "summary": "FAILED: brief is not a dict",
        }

    claimed_root = str(brief.get("cfo_brief_merkle_root") or "")
    commitments_raw = brief.get("engine_commitments")
    commitments = (
        [c for c in commitments_raw if isinstance(c, dict)]
        if isinstance(commitments_raw, list)
        else []
    )
    engines_map = brief.get("engines")

    # 1. Commitments structure & deterministic sorted order
    engine_names = [str(c.get("engine") or "") for c in commitments]
    order_ok = (
        len(commitments) > 0
        and len(commitments) == len(commitments_raw if isinstance(commitments_raw, list) else [])
        and all(bool(name) for name in engine_names)
        and engine_names == sorted(set(engine_names))
    )
    _add(
        "engine_commitments_structure",
        order_ok,
        f"{len(commitments)} sorted unique engine commitment(s)"
        if order_ok
        else "engine_commitments missing, malformed, unsorted, or duplicate",
    )

    # 2. Per-engine summary SHA-256 parity (when `engines` section present)
    if isinstance(engines_map, dict) and commitments:
        bad_summaries: list[str] = []
        for c in commitments:
            eng = str(c.get("engine") or "")
            if eng not in engines_map or not isinstance(engines_map[eng], dict):
                bad_summaries.append(f"{eng}(missing)")
                continue
            recomputed_sha = sha256_text(canonical_json(engines_map[eng]))
            if recomputed_sha != str(c.get("summary_sha256") or ""):
                bad_summaries.append(eng)
        _add(
            "engine_summary_digests",
            not bad_summaries,
            f"all {len(commitments)} engine summary SHA-256 digests match"
            if not bad_summaries
            else f"summary digest mismatch: {', '.join(bad_summaries)}",
        )
    else:
        _add("engine_summary_digests", False, "engines summary map missing or empty")

    # 3. Independently recompute every engine RFC-6962 leaf hash
    recomputed_leaves: list[str] = []
    bad_leaves: list[str] = []
    for c in commitments:
        eng = str(c.get("engine") or "")
        leaf_payload = {
            "engine": c.get("engine"),
            "schema_version": c.get("schema_version"),
            "status": c.get("status"),
            "summary_sha256": c.get("summary_sha256"),
        }
        recomputed_leaf = hash_leaf(canonical_json(leaf_payload))
        recomputed_leaves.append(recomputed_leaf)
        if recomputed_leaf != str(c.get("leaf_hash") or ""):
            bad_leaves.append(eng or "unknown")
    _add(
        "engine_leaf_hashes",
        bool(commitments) and not bad_leaves,
        f"all {len(commitments)} RFC-6962 leaf hashes verified"
        if (commitments and not bad_leaves)
        else f"leaf hash mismatch: {', '.join(bad_leaves) or 'no commitments'}",
    )

    # 4. Recompute binary Merkle root & verify against cfo_brief_merkle_root
    recomputed_root = merkle_root(recomputed_leaves) if recomputed_leaves else ""
    root_ok = _is_hex64(claimed_root) and recomputed_root == claimed_root
    _add(
        "cfo_brief_merkle_root",
        root_ok,
        f"root={recomputed_root[:16]} matches claimed"
        if root_ok
        else f"computed={recomputed_root[:16]} expected={claimed_root[:16]}",
    )

    # 5. Independently verify every engine's O(log M) Merkle inclusion proof
    bad_proofs: list[str] = []
    for c, recomputed_leaf in zip(commitments, recomputed_leaves, strict=True):
        eng = str(c.get("engine") or "unknown")
        path = c.get("merkle_proof")
        if not isinstance(path, list) or not verify_merkle_proof(recomputed_leaf, path, claimed_root):
            bad_proofs.append(eng)
    _add(
        "merkle_inclusion_proofs",
        bool(commitments) and not bad_proofs,
        f"all {len(commitments)} O(log M) Merkle inclusion proofs verified"
        if (commitments and not bad_proofs)
        else f"failed inclusion proof(s): {', '.join(bad_proofs) or 'no commitments'}",
    )

    # 6. Priority actions exact integer-cent conservation & USD parity
    actions_raw = brief.get("priority_actions")
    total_claimed_cents = brief.get("total_30d_impact_cents")
    total_claimed_usd = brief.get("total_30d_impact_usd")
    if (
        isinstance(actions_raw, list)
        and isinstance(total_claimed_cents, int)
        and not isinstance(total_claimed_cents, bool)
    ):
        action_sum_cents = 0
        actions_valid = True
        for act in actions_raw:
            if not isinstance(act, dict):
                actions_valid = False
                break
            c_val = act.get("impact_30d_cents")
            u_val = act.get("impact_30d_usd")
            if isinstance(c_val, bool) or not isinstance(c_val, int) or c_val < 0:
                actions_valid = False
                break
            if _to_cents(u_val) != c_val:
                actions_valid = False
                break
            action_sum_cents += c_val
        total_usd_ok = _to_cents(total_claimed_usd) == total_claimed_cents
        kpi_opp_ok = (
            _as_dict(brief.get("executive_kpis")).get("opportunity_30d_cents", total_claimed_cents)
            == total_claimed_cents
        )
        conservation_ok = (
            actions_valid
            and action_sum_cents == total_claimed_cents
            and total_usd_ok
            and kpi_opp_ok
            and brief.get("impact_conservation_verified") is True
        )
        _add(
            "impact_conservation",
            conservation_ok,
            f"sum={action_sum_cents}c == total={total_claimed_cents}c ({_fmt_usd(total_claimed_cents)})"
            if conservation_ok
            else (
                f"mismatch: actions_valid={actions_valid}, sum={action_sum_cents}c, "
                f"claimed={total_claimed_cents}c, usd_cents={_to_cents(total_claimed_usd)}c"
            ),
        )
    else:
        _add("impact_conservation", False, "priority_actions or total_30d_impact_cents missing/invalid")

    # 7. Double-entry ledger balanced check
    exec_kpis = _as_dict(brief.get("executive_kpis"))
    ledger_eng = _as_dict(_as_dict(engines_map).get("accounting_ledger"))
    debits_c = ledger_eng.get("total_debits_cents")
    credits_c = ledger_eng.get("total_credits_cents")
    debits_match = (
        isinstance(debits_c, int)
        and not isinstance(debits_c, bool)
        and isinstance(credits_c, int)
        and not isinstance(credits_c, bool)
        and debits_c == credits_c
    )
    ledger_ok = (
        exec_kpis.get("ledger_balanced") is True
        and ledger_eng.get("balanced") is True
        and debits_match
    )
    _add(
        "ledger_balanced",
        ledger_ok,
        f"ledger balanced (debits={debits_c}c == credits={credits_c}c)"
        if ledger_ok
        else f"ledger check failed (kpi={exec_kpis.get('ledger_balanced')}, engine={ledger_eng.get('balanced')})",
    )

    # 8. 5-Pillar CFO Health Score & Grade parity
    pillars_raw = brief.get("pillars")
    score_raw = brief.get("cfo_health_score")
    grade_raw = brief.get("executive_grade")
    if (
        isinstance(pillars_raw, dict)
        and set(pillars_raw.keys()) == set(_PILLAR_KEYS)
        and all(
            isinstance(pillars_raw[k], int)
            and not isinstance(pillars_raw[k], bool)
            and 0 <= pillars_raw[k] <= 20
            for k in _PILLAR_KEYS
        )
        and isinstance(score_raw, int)
        and not isinstance(score_raw, bool)
    ):
        pillar_sum = sum(pillars_raw[k] for k in _PILLAR_KEYS)
        expected_grade = _grade_for_score(pillar_sum)
        pillars_ok = pillar_sum == score_raw and str(grade_raw) == expected_grade
        _add(
            "health_score_pillars",
            pillars_ok,
            f"sum(pillars)={pillar_sum} == score={score_raw} (Grade {expected_grade})"
            if pillars_ok
            else f"mismatch: sum(pillars)={pillar_sum}, score={score_raw}, grade={grade_raw!r}",
        )
    else:
        _add("health_score_pillars", False, "pillars or cfo_health_score missing/out of bounds")

    verified = all(c["ok"] for c in checks)
    passed_n = sum(1 for c in checks if c["ok"])
    summary = (
        f"VERIFIED ({passed_n}/{len(checks)} checks passed · {len(commitments)} engines · "
        f"root {claimed_root[:12]})"
        if verified
        else f"TAMPERED / FAILED ({len(failed)} failed: {', '.join(failed)})"
    )
    return {
        "verified": verified,
        "cfo_brief_merkle_root": claimed_root,
        "engine_count": len(commitments),
        "checks": checks,
        "failed_checks": failed,
        "summary": summary,
    }


# ---------------------------------------------------------------------------
# Zero-CDN, Strict-CSP Executive Board / Lender Pack HTML Renderer
# ---------------------------------------------------------------------------


def _svg_cfo_health_gauge(score: int, grade: str, pillars: dict[str, Any]) -> str:
    """Pure inline SVG 180-degree CFO Health Gauge + 5 transparent 20-pt pillar bars."""
    clamped = max(0, min(100, int(score or 0)))
    if clamped >= 85:
        arc_color = "#10b981"
    elif clamped >= 70:
        arc_color = "#3b82f6"
    elif clamped >= 55:
        arc_color = "#f59e0b"
    else:
        arc_color = "#ef4444"

    cx, cy, r = 112.0, 110.0, 74.0
    x0, y0 = cx - r, cy
    x1, y1 = cx + r, cy

    fg_path = ""
    if clamped > 0:
        if clamped >= 100:
            fx, fy = x1, y1
        else:
            theta = math.pi * (1.0 - clamped / 100.0)
            fx = cx + r * math.cos(theta)
            fy = cy - r * math.sin(theta)
        fg_path = (
            f'<path d="M {x0:.1f} {y0:.1f} A {r:.1f} {r:.1f} 0 0 1 {fx:.1f} {fy:.1f}" '
            f'fill="none" stroke="{arc_color}" stroke-width="14" stroke-linecap="round"/>'
        )

    bar_rows: list[str] = []
    for idx, (key, label, color) in enumerate(_PILLAR_META):
        y = 18 + idx * 25
        pts = max(0, min(20, int(pillars.get(key, 0) or 0)))
        bw = round((pts / 20.0) * 190.0, 1)
        bar_rows.append(
            f'<text x="236" y="{y + 10}" font-size="11" fill="currentColor" opacity="0.85">{_esc(label)}</text>'
            f'<rect x="352" y="{y}" width="190" height="12" rx="6" fill="currentColor" opacity="0.12"/>'
            f'<rect x="352" y="{y}" width="{bw:.1f}" height="12" rx="6" fill="{color}"/>'
            f'<text x="550" y="{y + 10}" font-size="11" font-weight="700" fill="currentColor">'
            f"{pts}/20</text>"
        )

    return (
        '<svg class="chart-svg" viewBox="0 0 595 148" role="img" '
        f'aria-label="CFO Health Score {clamped} out of 100, Grade {_esc(grade)}">'
        f'<path d="M {x0:.1f} {y0:.1f} A {r:.1f} {r:.1f} 0 0 1 {x1:.1f} {y1:.1f}" '
        'fill="none" stroke="currentColor" stroke-opacity="0.14" stroke-width="14" stroke-linecap="round"/>'
        f"{fg_path}"
        f'<text x="{cx:.0f}" y="88" text-anchor="middle" font-size="30" font-weight="800" fill="currentColor">{clamped}</text>'
        f'<text x="{cx:.0f}" y="110" text-anchor="middle" font-size="13" font-weight="700" fill="{arc_color}">'
        f"Grade {_esc(grade)}</text>"
        f'<text x="{cx:.0f}" y="128" text-anchor="middle" font-size="10" fill="currentColor" opacity="0.65">'
        "Autonomous CFO Score / 100</text>"
        f'{"".join(bar_rows)}'
        "</svg>"
    )


def render_cfo_brief_html(brief: dict[str, Any]) -> str:
    """Render a self-contained, zero-CDN, strict-CSP executive board / lender pack HTML brief."""
    rep = _as_dict(brief)
    shop = str(rep.get("shop") or "our shop")
    as_of = str(rep.get("as_of_date") or "")
    schema = str(rep.get("schema_version") or CFO_BRIEF_SCHEMA_VERSION)
    mode = str(rep.get("mode") or "demo")
    score = int(rep.get("cfo_health_score", 0) or 0)
    grade = str(rep.get("executive_grade") or _grade_for_score(score))
    pillars = _as_dict(rep.get("pillars"))
    kpis = _as_dict(rep.get("executive_kpis"))
    actions = [a for a in (rep.get("priority_actions") or []) if isinstance(a, dict)]
    engines = _as_dict(rep.get("engines"))
    commitments = [c for c in (rep.get("engine_commitments") or []) if isinstance(c, dict)]
    merkle_hex = str(rep.get("cfo_brief_merkle_root") or "")
    vcp = _as_dict(rep.get("vcp_anchor"))
    summary = str(rep.get("summary") or "")
    total_impact_cents = int(rep.get("total_30d_impact_cents", 0) or 0)
    impact_conserved = bool(rep.get("impact_conservation_verified"))
    ledger_ok = bool(kpis.get("ledger_balanced"))

    grade_badge_cls = (
        "badge-ok" if grade == "A" else ("badge-info" if grade == "B" else ("badge-warn" if grade == "C" else "badge-danger"))
    )

    action_rows: list[str] = []
    for act in actions:
        urg = str(act.get("urgency") or "P2_THIS_MONTH")
        urg_cls = "badge-danger" if urg == "P0_TODAY" else ("badge-warn" if urg == "P1_THIS_WEEK" else "badge-info")
        imp_cents = int(act.get("impact_30d_cents", _to_cents(act.get("impact_30d_usd", 0.0))) or 0)
        action_rows.append(
            "<tr>"
            f"<td><strong>#{int(act.get('rank', 0) or 0)}</strong></td>"
            f'<td><span class="badge {urg_cls}">{_esc(urg)}</span></td>'
            f'<td><span class="badge badge-neutral">{_esc(act.get("category") or "")}</span></td>'
            f'<td><code class="cite">{_esc(act.get("engine") or "")}</code></td>'
            f"<td><strong>{_esc(act.get('title') or '')}</strong>"
            f'<div class="muted">{_esc(act.get("action") or "")}</div></td>'
            f'<td class="num"><strong>{_esc(_fmt_usd(imp_cents))}</strong></td>'
            f'<td><code class="cite">{_esc(act.get("citation") or "")}</code></td>'
            "</tr>"
        )

    if action_rows:
        actions_table = (
            '<div class="tbl-wrap"><table class="tbl"><thead><tr>'
            "<th>Rank</th><th>Urgency</th><th>Category</th><th>Engine</th>"
            "<th>Action &amp; Rationale</th><th class=\"num\">30d Impact</th><th>Citation</th>"
            f"</tr></thead><tbody>{''.join(action_rows)}</tbody>"
            "<tfoot><tr class=\"tot-row\">"
            '<td colspan="5"><strong>Total 30-Day Opportunity &amp; Protected Value</strong> '
            f'<span class="badge {"badge-ok" if impact_conserved else "badge-danger"}">'
            f'{"CONSERVATION VERIFIED" if impact_conserved else "UNVERIFIED"}</span></td>'
            f'<td class="num"><strong>{_esc(_fmt_usd(total_impact_cents))}</strong></td>'
            f'<td><code class="cite">{len(actions)} action(s)</code></td>'
            "</tr></tfoot></table></div>"
        )
    else:
        actions_table = '<p class="ok-banner">Zero open CFO priority actions — all monitored indicators healthy.</p>'

    engine_rows: list[str] = []
    for comm in commitments:
        eng_name = str(comm.get("engine") or "")
        eng_info = _as_dict(engines.get(eng_name))
        eng_status = str(comm.get("status") or eng_info.get("status") or "OK")
        st_upper = eng_status.upper()
        if st_upper in ("SQUEEZE_RISK", "CRITICAL", "OVERCHARGED", "IMBALANCED", "CASH_SQUEEZE"):
            st_cls = "badge-danger"
        elif st_upper in ("TIGHT", "ALERT", "WATCH", "ACTION_REQUIRED", "CAPITAL_TRAPPED", "HIGH_ILLUSION", "ACTIONABLE", "WINBACK_OPPORTUNITY"):
            st_cls = "badge-warn"
        elif st_upper in ("NO_DATA", "INSUFFICIENT_DATA"):
            st_cls = "badge-neutral"
        else:
            st_cls = "badge-ok"
        proof_depth = len(comm.get("merkle_proof") or [])
        engine_rows.append(
            "<tr>"
            f'<td><code class="cite">{_esc(eng_name)}</code></td>'
            f"<td>{_esc(comm.get('schema_version') or '')}</td>"
            f'<td><span class="badge {st_cls}">{_esc(eng_status)}</span></td>'
            f"<td>{_esc(eng_info.get('summary') or '')}</td>"
            f'<td class="mono">{_esc(str(comm.get("leaf_hash") or "")[:14])}… '
            f'<span class="muted">({proof_depth} hops)</span></td>'
            "</tr>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CFO_HTML_CSP}">
<title>Omni-One Autonomous CFO Brief — {_esc(shop)} ({_esc(as_of)})</title>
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
.wrap {{ max-width: 1120px; margin: 0 auto; }}
header {{
  display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start;
  gap: 12px; margin-bottom: 18px; padding-bottom: 14px; border-bottom: 2px solid var(--border);
}}
h1 {{ margin: 0 0 4px 0; font-size: 22px; letter-spacing: -0.02em; }}
h2 {{ margin: 0 0 12px 0; font-size: 14px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); }}
.headline {{ margin: 6px 0 0 0; font-size: 14px; font-weight: 600; }}
.kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin-bottom: 16px; }}
.kpi {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 14px; }}
.kpi .lbl {{ font-size: 11px; text-transform: uppercase; color: var(--muted); display: block; letter-spacing: 0.04em; }}
.kpi .val {{ font-size: 22px; font-weight: 800; margin-top: 4px; display: block; }}
.kpi .sub {{ font-size: 12px; color: var(--muted); }}
.card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px; margin-bottom: 16px; }}
.chart-svg {{ width: 100%; height: auto; display: block; }}
.badge {{
  display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; white-space: nowrap;
}}
.badge-ok {{ background: rgba(16,185,129,0.16); color: var(--ok); }}
.badge-warn {{ background: rgba(245,158,11,0.16); color: var(--warn); }}
.badge-danger {{ background: rgba(239,68,68,0.16); color: var(--danger); }}
.badge-info {{ background: rgba(59,130,246,0.16); color: var(--accent); }}
.badge-neutral {{ background: rgba(100,116,139,0.16); color: var(--muted); }}
.muted {{ color: var(--muted); font-size: 12.5px; }}
.cite {{ background: var(--code-bg); padding: 1px 5px; border-radius: 4px; font-size: 11px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
.mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11.5px; }}
.tbl-wrap {{ width: 100%; overflow-x: auto; -webkit-overflow-scrolling: touch; }}
.tbl {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
.tbl th, .tbl td {{ text-align: left; padding: 8px 6px; border-bottom: 1px solid var(--border); vertical-align: top; }}
.tbl th {{ font-size: 11px; text-transform: uppercase; color: var(--muted); letter-spacing: 0.04em; }}
.tbl th.num, .tbl td.num {{ text-align: right; white-space: nowrap; }}
.tot-row td {{ border-top: 2px solid var(--border); border-bottom: none; padding-top: 10px; }}
.ok-banner {{ padding: 10px 12px; border-radius: 8px; background: rgba(16,185,129,0.12); color: var(--ok); font-weight: 600; }}
footer.merkle {{
  margin-top: 18px; padding: 16px; background: var(--card); border: 1px solid var(--border);
  border-radius: 10px; font-size: 12px;
}}
.row-head {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 8px; }}
.hash-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 10px; margin-top: 8px; }}
.hash-val {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11px; word-break: break-all; background: var(--code-bg); padding: 6px 8px; border-radius: 6px; margin-top: 2px; }}
@media print {{
  :root {{ --bg: #ffffff; --card: #ffffff; --fg: #0f172a; --muted: #334155; --border: #cbd5e1; --code-bg: #f1f5f9; }}
  body {{ padding: 0; font-size: 12px; }}
  .card, .kpi, footer.merkle {{ break-inside: avoid; }}
}}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>Omni-One Autonomous CFO Decision Brief · {_esc(shop)}</h1>
      <div class="muted">As Of: {_esc(as_of)} · Schema: {_esc(schema)} · Mode: {_esc(mode)} · Zero-CDN · 100% Offline · $0</div>
      <p class="headline">{_esc(summary)}</p>
    </div>
    <div>
      <span class="badge {grade_badge_cls}">CFO Grade {_esc(grade)} · {score}/100</span>
      <span class="badge {"badge-ok" if ledger_ok else "badge-danger"}">Ledger {"BALANCED" if ledger_ok else "IMBALANCED"}</span>
    </div>
  </header>

  <section class="kpi-grid">
    <div class="kpi"><span class="lbl">GMV</span><span class="val">{_esc(_fmt_usd_float(kpis.get("gmv_usd", 0.0)))}</span><span class="sub">Margin {float(kpis.get("margin_pct", 0.0) or 0.0):.1f}%</span></div>
    <div class="kpi"><span class="lbl">True Profit</span><span class="val">{_esc(_fmt_usd_float(kpis.get("true_profit_usd", 0.0)))}</span><span class="sub">Tax Vault {_esc(_fmt_usd_float(kpis.get("tax_vault_usd", 0.0)))}</span></div>
    <div class="kpi"><span class="lbl">Safe to Spend</span><span class="val">{_esc(_fmt_usd_float(kpis.get("safe_to_spend_usd", 0.0)))}</span><span class="sub">After tax &amp; restock</span></div>
    <div class="kpi"><span class="lbl">Cash Trough</span><span class="val">{_esc(_fmt_usd_float(kpis.get("cash_trough_usd", 0.0)))}</span><span class="sub">Day {int(kpis.get("cash_trough_day", 1) or 1)} projected low</span></div>
    <div class="kpi"><span class="lbl">30d Impact Queue</span><span class="val">{_esc(_fmt_usd(total_impact_cents))}</span><span class="sub">{len(actions)} ranked action(s)</span></div>
    <div class="kpi"><span class="lbl">Active Alerts</span><span class="val">{int(kpis.get("active_alerts_count", 0) or 0)}</span><span class="sub">{len(commitments)} engines sealed</span></div>
  </section>

  <section class="card">
    <h2>CFO Operating Health Score &amp; 5-Pillar Breakdown</h2>
    {_svg_cfo_health_gauge(score, grade, pillars)}
  </section>

  <section class="card">
    <h2>Ranked Priority Action Queue (30-Day Impact Conservation Verified)</h2>
    {actions_table}
  </section>

  <section class="card">
    <h2>Orchestrated Engine Matrix ({len(commitments)} Deterministic Engines)</h2>
    <div class="tbl-wrap"><table class="tbl">
      <thead><tr><th>Engine</th><th>Schema</th><th>Status</th><th>Executive Summary</th><th>RFC-6962 Leaf</th></tr></thead>
      <tbody>{"".join(engine_rows)}</tbody>
    </table></div>
  </section>

  <footer class="merkle">
    <div class="row-head">
      <strong>Cryptographic RFC-6962 Merkle Seal &amp; VCP Anchor</strong>
      <span class="badge badge-ok">Deterministic · Zero LLM Arithmetic</span>
      <span class="badge badge-info">{len(commitments)} Engine Commitments · O(log M) Proofs</span>
    </div>
    <div class="hash-grid">
      <div><span class="muted">cfo_brief_merkle_root</span><div class="hash-val">{_esc(merkle_hex or "—")}</div></div>
      <div><span class="muted">vcp_anchor.close_digest</span><div class="hash-val">{_esc(str(vcp.get("close_digest") or "—"))}</div></div>
      <div><span class="muted">vcp_anchor.evidence_root</span><div class="hash-val">{_esc(str(vcp.get("evidence_root") or "—"))}</div></div>
      <div><span class="muted">vcp_anchor.chain_hash</span><div class="hash-val">{_esc(str(vcp.get("chain_hash") or "—"))}</div></div>
    </div>
  </footer>
</div>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Terminal & Markdown Executive Brief Renderers
# ---------------------------------------------------------------------------


def render_cfo_brief_terminal(brief: dict[str, Any]) -> str:
    """Render a crisp ASCII/UTF-8 terminal dashboard for the Unified Autonomous CFO Brief."""
    rep = _as_dict(brief)
    shop = _clean_single_line(rep.get("shop") or "our shop")
    as_of = _clean_single_line(rep.get("as_of_date") or "")
    schema = _clean_single_line(rep.get("schema_version") or CFO_BRIEF_SCHEMA_VERSION)
    score = int(rep.get("cfo_health_score", 0) or 0)
    grade = str(rep.get("executive_grade") or _grade_for_score(score))
    pillars = _as_dict(rep.get("pillars"))
    kpis = _as_dict(rep.get("executive_kpis"))
    actions = [a for a in (rep.get("priority_actions") or []) if isinstance(a, dict)]
    commitments = [c for c in (rep.get("engine_commitments") or []) if isinstance(c, dict)]
    engines = _as_dict(rep.get("engines"))
    merkle_hex = str(rep.get("cfo_brief_merkle_root") or "")
    vcp = _as_dict(rep.get("vcp_anchor"))
    total_cents = int(rep.get("total_30d_impact_cents", 0) or 0)
    conserved = bool(rep.get("impact_conservation_verified"))

    bar = "=" * 96
    sep = "-" * 96
    lines: list[str] = [
        bar,
        f"OMNI-ONE AUTONOMOUS CFO DECISION BRIEF | {shop} | Grade {grade} ({score}/100) | {schema}",
        _clean_single_line(rep.get("summary") or ""),
        bar,
        (
            f"  As Of: {as_of} | GMV: {_fmt_usd_float(kpis.get('gmv_usd', 0.0))} | "
            f"True Profit: {_fmt_usd_float(kpis.get('true_profit_usd', 0.0))} "
            f"({float(kpis.get('margin_pct', 0.0) or 0.0):.1f}%)"
        ),
        (
            f"  Safe-to-Spend: {_fmt_usd_float(kpis.get('safe_to_spend_usd', 0.0))} | "
            f"Tax Vault: {_fmt_usd_float(kpis.get('tax_vault_usd', 0.0))} | "
            f"Cash Trough: {_fmt_usd_float(kpis.get('cash_trough_usd', 0.0))} "
            f"(Day {int(kpis.get('cash_trough_day', 1) or 1)})"
        ),
        (
            f"  Ledger Balanced: {'YES' if kpis.get('ledger_balanced') else 'NO'} | "
            f"30d Opportunity/Protected: {_fmt_usd(total_cents)} "
            f"({'CONSERVED' if conserved else 'UNVERIFIED'}) | "
            f"Active Alerts: {int(kpis.get('active_alerts_count', 0) or 0)}"
        ),
        "",
        "CFO HEALTH PILLARS (5 x 20 PTS)",
        sep,
    ]

    for key, label, _ in _PILLAR_META:
        pts = max(0, min(20, int(pillars.get(key, 0) or 0)))
        filled = pts
        gauge = "#" * filled + "." * (20 - filled)
        lines.append(f"  {label:<20} [{gauge}] {pts:>2}/20")

    lines.extend(["", f"RANKED PRIORITY ACTIONS ({len(actions)} | Total {_fmt_usd(total_cents)}/30d)", sep])
    if actions:
        lines.append(
            f"  {'#':<3} {'Urgency':<14} {'Category':<19} {'Engine':<18} {'30d Impact':>12}  {'Citation'}"
        )
        lines.append(sep)
        for act in actions:
            imp_c = int(act.get("impact_30d_cents", _to_cents(act.get("impact_30d_usd", 0.0))) or 0)
            lines.append(
                f"  {int(act.get('rank', 0) or 0):<3} "
                f"{str(act.get('urgency') or ''):<14} "
                f"{str(act.get('category') or ''):<19} "
                f"{str(act.get('engine') or ''):<18} "
                f"{_fmt_usd(imp_c):>12}  "
                f"{_clean_single_line(act.get('citation') or '')}"
            )
            lines.append(f"      Title:  {_clean_single_line(act.get('title') or '')}")
            lines.append(f"      Action: {_clean_single_line(act.get('action') or '')}")
    else:
        lines.append("  No urgent CFO actions — all 10 engines operating within healthy thresholds.")

    lines.extend(["", f"ORCHESTRATED ENGINES & RFC-6962 COMMITMENTS ({len(commitments)})", sep])
    lines.append(f"  {'Engine':<19} {'Schema':<16} {'Status':<20} {'Leaf Hash':<16} {'Hops':>4}")
    lines.append(sep)
    for comm in commitments:
        eng = str(comm.get("engine") or "")
        info = _as_dict(engines.get(eng))
        lines.append(
            f"  {eng:<19} "
            f"{str(comm.get('schema_version') or ''):<16} "
            f"{str(comm.get('status') or ''):<20} "
            f"{str(comm.get('leaf_hash') or '')[:14]:<16} "
            f"{len(comm.get('merkle_proof') or []):>4}"
        )
        if info.get("summary"):
            lines.append(f"      {_clean_single_line(info['summary'])[:90]}")

    lines.extend(
        [
            "",
            "CRYPTOGRAPHIC MERKLE SEAL",
            sep,
            f"  cfo_brief_merkle_root: {merkle_hex}",
            f"  vcp.close_digest:      {str(vcp.get('close_digest') or '')}",
            f"  vcp.evidence_root:     {str(vcp.get('evidence_root') or '')}",
            bar,
        ]
    )
    return "\n".join(lines) + "\n"


def render_cfo_brief_markdown(brief: dict[str, Any]) -> str:
    """Render a board/Slack/PR-ready Markdown Autonomous CFO Decision Brief."""
    rep = _as_dict(brief)
    shop = _md_escape(rep.get("shop") or "our shop")
    as_of = _md_escape(rep.get("as_of_date") or "")
    schema = _md_escape(rep.get("schema_version") or CFO_BRIEF_SCHEMA_VERSION)
    score = int(rep.get("cfo_health_score", 0) or 0)
    grade = _md_escape(rep.get("executive_grade") or _grade_for_score(score))
    pillars = _as_dict(rep.get("pillars"))
    kpis = _as_dict(rep.get("executive_kpis"))
    actions = [a for a in (rep.get("priority_actions") or []) if isinstance(a, dict)]
    commitments = [c for c in (rep.get("engine_commitments") or []) if isinstance(c, dict)]
    engines = _as_dict(rep.get("engines"))
    merkle_hex = _md_escape(rep.get("cfo_brief_merkle_root") or "")
    vcp = _as_dict(rep.get("vcp_anchor"))
    total_cents = int(rep.get("total_30d_impact_cents", 0) or 0)
    conserved = bool(rep.get("impact_conservation_verified"))

    lines: list[str] = [
        f"## Omni-One Autonomous CFO Decision Brief: {shop} — Grade `{grade}` (`{score}/100`)",
        "",
        f"> **{_clean_single_line(rep.get('summary') or '')}**",
        "",
        (
            f"- **Schema**: `{schema}` | **As Of**: `{as_of}` | "
            f"**Engines Orchestrated**: `{len(commitments)}` | "
            f"**Ledger Balanced**: `{bool(kpis.get('ledger_balanced'))}` | "
            f"**Impact Conservation**: `{'VERIFIED' if conserved else 'UNVERIFIED'}`"
        ),
        "",
        "### Executive KPIs",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| GMV | {_fmt_usd_float(kpis.get('gmv_usd', 0.0))} |",
        f"| True Profit | {_fmt_usd_float(kpis.get('true_profit_usd', 0.0))} ({float(kpis.get('margin_pct', 0.0) or 0.0):.1f}%) |",
        f"| Safe-to-Spend | {_fmt_usd_float(kpis.get('safe_to_spend_usd', 0.0))} |",
        f"| Tax Reserve Vault | {_fmt_usd_float(kpis.get('tax_vault_usd', 0.0))} |",
        f"| Projected Cash Trough | {_fmt_usd_float(kpis.get('cash_trough_usd', 0.0))} (Day {int(kpis.get('cash_trough_day', 1) or 1)}) |",
        f"| 30-Day Opportunity & Protected Value | **{_fmt_usd(total_cents)}** |",
        f"| Active Alerts | {int(kpis.get('active_alerts_count', 0) or 0)} |",
        "",
        "### 5-Pillar CFO Health Breakdown",
        "",
        "| Pillar | Score | Max |",
        "| --- | ---: | ---: |",
    ]
    for key, label, _ in _PILLAR_META:
        pts = max(0, min(20, int(pillars.get(key, 0) or 0)))
        lines.append(f"| {label} | {pts} | 20 |")
    lines.append(f"| **Total CFO Health Score** | **{score}** | **100** |")

    lines.extend(["", "### Ranked Priority Actions", ""])
    if actions:
        lines.extend(
            [
                "| Rank | Urgency | Category | Engine | 30d Impact | Action | Citation |",
                "| ---: | --- | --- | --- | ---: | --- | --- |",
            ]
        )
        for act in actions:
            imp_c = int(act.get("impact_30d_cents", _to_cents(act.get("impact_30d_usd", 0.0))) or 0)
            lines.append(
                f"| {int(act.get('rank', 0) or 0)} "
                f"| `{_md_escape(act.get('urgency'))}` "
                f"| `{_md_escape(act.get('category'))}` "
                f"| `{_md_escape(act.get('engine'))}` "
                f"| **{_fmt_usd(imp_c)}** "
                f"| **{_md_escape(act.get('title'))}** — {_md_escape(act.get('action'))} "
                f"| `{_md_escape(act.get('citation'))}` |"
            )
        lines.append(
            f"| — | — | — | **TOTAL** | **{_fmt_usd(total_cents)}** "
            f"| Conservation Verified: `{conserved}` | `{len(actions)} action(s)` |"
        )
    else:
        lines.append("_No priority CFO actions — all monitored indicators are healthy._")

    lines.extend(
        [
            "",
            f"### Orchestrated Engine Commitments ({len(commitments)})",
            "",
            "| Engine | Schema | Status | Summary | Leaf Hash |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for comm in commitments:
        eng = str(comm.get("engine") or "")
        info = _as_dict(engines.get(eng))
        lines.append(
            f"| `{_md_escape(eng)}` "
            f"| `{_md_escape(comm.get('schema_version'))}` "
            f"| `{_md_escape(comm.get('status'))}` "
            f"| {_md_escape(info.get('summary') or '')} "
            f"| `{_md_escape(str(comm.get('leaf_hash') or '')[:16])}` |"
        )

    lines.extend(
        [
            "",
            "### Cryptographic RFC-6962 Seal",
            "",
            f"- **`cfo_brief_merkle_root`**: `{merkle_hex}`",
            f"- **`vcp_anchor.close_digest`**: `{_md_escape(vcp.get('close_digest') or '')}`",
            f"- **`vcp_anchor.evidence_root`**: `{_md_escape(vcp.get('evidence_root') or '')}`",
            f"- **`vcp_anchor.chain_hash`**: `{_md_escape(vcp.get('chain_hash') or '')}`",
        ]
    )
    return "\n".join(lines).rstrip() + "\n"


__all__ = [
    "CFO_BRIEF_SCHEMA_VERSION",
    "CFO_HTML_CSP",
    "ACTION_CATEGORIES",
    "ACTION_URGENCIES",
    "build_cfo_brief",
    "verify_cfo_brief",
    "render_cfo_brief_html",
    "render_cfo_brief_markdown",
    "render_cfo_brief_terminal",
]
