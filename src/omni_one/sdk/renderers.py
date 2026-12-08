"""Deterministic plain-text executive terminal renderers for Omni-One institutional sidecar engines (v3.7-v4.1)."""
from __future__ import annotations

import math
from typing import Any


def _fmt_money_usd(amount: Any, *, signed: bool = False) -> str:
    val = float(amount or 0.0)
    if not math.isfinite(val):
        return "$0.00"
    if signed:
        prefix = "+" if val >= 0 else "-"
        return f"{prefix}${abs(val):,.2f}"
    prefix = "-" if val < 0 else ""
    return f"{prefix}${abs(val):,.2f}"


def _fmt_ratio_opt(value: Any, *, signed: bool = False) -> str:
    if value is None or isinstance(value, bool):
        return "N/A"
    try:
        val = float(value)
    except (TypeError, ValueError):
        return "N/A"
    if not math.isfinite(val):
        return "N/A"
    return f"{val:+.2f}x" if signed else f"{val:.2f}x"


def _fmt_pct_opt(value: Any) -> str:
    if value is None or isinstance(value, bool):
        return "N/A"
    try:
        val = float(value)
    except (TypeError, ValueError):
        return "N/A"
    if not math.isfinite(val):
        return "N/A"
    return f"{val:.2f}%"


def _dict_or_empty(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _render_cap_table_terminal(result: dict[str, Any]) -> str:
    """Render a deterministic plain-text executive terminal summary for a `captable-1.0` result."""
    rt = _dict_or_empty(result.get("round_terms"))
    conversions = [c for c in (result.get("instrument_conversions") or []) if isinstance(c, dict)]
    holders = [h for h in (result.get("post_round_holders") or []) if isinstance(h, dict)]
    exits = [sc for sc in (result.get("exit_waterfall") or []) if isinstance(sc, dict)]
    alerts = [a for a in (result.get("alerts") or []) if isinstance(a, dict)]

    shop = str(result.get("shop_name") or "our shop")
    rnd = str(result.get("round_name") or "Series A")
    status = str(result.get("status") or "HEALTHY")
    schema = str(result.get("schema_version") or "captable-1.0")
    merkle = str(result.get("cap_table_merkle_root") or "")

    share_ok = "VERIFIED" if bool(result.get("share_conservation_verified")) else "FAILED"
    own_ok = "VERIFIED (10000 bps)" if bool(result.get("ownership_conservation_verified")) else "FAILED"
    exit_ok = "VERIFIED (0c)" if bool(result.get("exit_conservation_verified")) else "FAILED"

    lines: list[str] = [
        "==============================================================================",
        f"OMNI-ONE CAP TABLE, SAFE/NOTE DILUTION & EXIT WATERFALL — {shop} ({rnd})",
        "==============================================================================",
        f"Status: {status} | Schema: {schema} | Proofs: Shares={share_ok}, Ownership={own_ok}, Exits={exit_ok}",
        (
            f"Valuation: Pre {_fmt_money_usd(rt.get('pre_money_valuation_usd'))} + "
            f"New {_fmt_money_usd(rt.get('new_money_usd'))} = "
            f"Post {_fmt_money_usd(rt.get('post_money_valuation_usd'))} "
            f"@ ${float(rt.get('price_per_share_usd', 0.0) or 0.0):,.4f}/sh"
        ),
        (
            f"Shares: Pre {int(rt.get('total_pre_round_shares', 0) or 0):,} + "
            f"Pool Top-Up {int(rt.get('option_pool_top_up_shares', 0) or 0):,} + "
            f"SAFEs {int(rt.get('safe_conversion_shares', 0) or 0):,} + "
            f"Notes {int(rt.get('note_conversion_shares', 0) or 0):,} + "
            f"New {int(rt.get('new_investor_shares', 0) or 0):,} = "
            f"{int(rt.get('total_fully_diluted_shares', 0) or 0):,} FD"
        ),
        (
            f"Founders: {float(rt.get('founder_pre_pct', 0.0) or 0.0):.2f}% -> "
            f"{float(rt.get('founder_post_pct', 0.0) or 0.0):.2f}% "
            f"(-{float(rt.get('founder_dilution_pct', 0.0) or 0.0):.2f} pp) | "
            f"Pool: {float(rt.get('actual_unallocated_pool_pct', 0.0) or 0.0):.2f}% "
            f"(target {float(rt.get('target_option_pool_pct', 0.0) or 0.0):.2f}%)"
        ),
        (
            f"Preference: {float(rt.get('liquidation_preference_multiple', 1.0) or 1.0):.2f}x "
            f"{'Participating' if bool(rt.get('participating_preferred', False)) else 'Non-Participating'} | "
            f"Stack {_fmt_money_usd(rt.get('total_liquidation_preference_usd'))}"
        ),
        "",
        f"Convertible Conversions ({len(conversions)}):",
    ]
    for c in conversions:
        lines.append(
            f"  - {c.get('instrument_id')} {c.get('name')} [{c.get('conversion_trigger')}]: "
            f"{_fmt_money_usd(c.get('converting_balance_usd'))} @ "
            f"${float(c.get('effective_price_usd', 0.0) or 0.0):,.4f}/sh -> "
            f"{int(c.get('shares_issued', 0) or 0):,} sh ({float(c.get('post_round_ownership_pct', 0.0) or 0.0):.2f}%)"
        )
    lines.append("")
    lines.append(f"Post-Round Cap Table ({len(holders)} holders):")
    for h in holders:
        lines.append(
            f"  - {h.get('name')} [{h.get('share_class')}]: "
            f"{int(h.get('shares', 0) or 0):,} sh | "
            f"{float(h.get('ownership_pct', 0.0) or 0.0):.2f}% "
            f"({float(h.get('dilution_pct', 0.0) or 0.0):+.2f} pp) | "
            f"Value {_fmt_money_usd(h.get('post_money_value_usd'))}"
        )
    lines.append("")
    lines.append(f"Exit Waterfall ({len(exits)} scenarios):")
    for sc in exits:
        lines.append(
            f"  - {sc.get('scenario_label')} ({_fmt_money_usd(sc.get('exit_valuation_usd'))}): "
            f"Pref {_fmt_money_usd(sc.get('preferred_payout_usd'))} | "
            f"Common {_fmt_money_usd(sc.get('common_payout_usd'))} | "
            f"Founders {_fmt_money_usd(sc.get('founder_payout_usd'))} "
            f"({float(sc.get('founder_payout_pct', 0.0) or 0.0):.2f}%)"
        )
    if alerts:
        lines.append("")
        lines.append(f"Alerts ({len(alerts)}):")
        for a in alerts:
            lines.append(f"  - [{a.get('severity')}] {a.get('code')}: {a.get('title')}")
    lines.append("")
    lines.append(f"Cap Table Merkle Root (RFC-6962): {merkle}")
    return "\n".join(lines) + "\n"


def _render_intercompany_terminal(result: dict[str, Any]) -> str:
    """Render a deterministic plain-text executive terminal summary for an `interco-1.0` result."""
    group = str(result.get("group_name") or "Omni-One Holdings Inc.")
    period = str(result.get("period") or "2026-Q4")
    ccy = str(result.get("reporting_currency") or "USD")
    status = str(result.get("status") or "CONSOLIDATED_CLEAN")
    schema = str(result.get("schema_version") or "interco-1.0")
    merkle = str(result.get("consolidation_merkle_root") or "")

    entities = [e for e in (result.get("entities") or []) if isinstance(e, dict)]
    elims = [e for e in (result.get("eliminations") or []) if isinstance(e, dict)]
    mismatches = [m for m in (result.get("mismatches") or []) if isinstance(m, dict)]
    alerts = [a for a in (result.get("alerts") or []) if isinstance(a, dict)]

    comb_is = _dict_or_empty(result.get("combined_income_statement"))
    cons_is = _dict_or_empty(result.get("consolidated_income_statement"))
    cons_bs = _dict_or_empty(result.get("consolidated_balance_sheet"))

    def _b(flag: Any) -> str:
        return "PASS" if bool(flag) else "FAIL"

    lines: list[str] = [
        "==============================================================================",
        f"OMNI-ONE MULTI-ENTITY INTERCOMPANY & ASC 830 FX CONSOLIDATION — {group}",
        "==============================================================================",
        f"Status: {status} | Period: {period} | Currency: {ccy} | Entities: {len(entities)} | Schema: {schema}",
        (
            f"Income Statement: Combined Rev {_fmt_money_usd(comb_is.get('total_revenue_usd'))} -> "
            f"Consolidated Rev {_fmt_money_usd(cons_is.get('total_revenue_usd'))} | "
            f"Net Income {_fmt_money_usd(cons_is.get('net_income_usd'))}"
        ),
        (
            f"Balance Sheet: Assets {_fmt_money_usd(cons_bs.get('total_assets_usd'))} == "
            f"Liabilities {_fmt_money_usd(cons_bs.get('total_liabilities_usd'))} + "
            f"Equity {_fmt_money_usd(cons_bs.get('total_equity_usd'))} "
            f"(Imbalance {_fmt_money_usd(cons_bs.get('imbalance_usd'))})"
        ),
        (
            f"Eliminations & FX: Total Elim {_fmt_money_usd(result.get('total_eliminations_usd'))} "
            f"({len(elims)} entries) | UIP Deferred {_fmt_money_usd(result.get('unrealized_inventory_profit_usd'))} | "
            f"Total CTA {_fmt_money_usd(result.get('total_cta_usd'), signed=True)} | "
            f"Mismatches: {len(mismatches)} ({_fmt_money_usd(result.get('total_mismatch_usd'))})"
        ),
        (
            f"5-Way 0c Proofs: Entities={_b(result.get('all_entities_balanced'))} | "
            f"Elims={_b(result.get('eliminations_balanced'))} | "
            f"ConsBS={_b(result.get('consolidated_balanced'))} | "
            f"LineCons={_b(result.get('consolidation_conservation_verified'))} | "
            f"CTA={_b(result.get('cta_conservation_verified'))}"
        ),
        "",
        f"Legal Entities ({len(entities)}):",
    ]
    for ent in entities:
        e_is = _dict_or_empty(ent.get("translated_income_statement"))
        e_bs = _dict_or_empty(ent.get("translated_balance_sheet"))
        lines.append(
            f"  - {ent.get('entity_id')} ({ent.get('name')}, {ent.get('functional_currency')}): "
            f"Rev {_fmt_money_usd(e_is.get('total_revenue_usd'))} | "
            f"NI {_fmt_money_usd(e_is.get('net_income_usd'))} | "
            f"Assets {_fmt_money_usd(e_bs.get('total_assets_usd'))} | "
            f"CTA {_fmt_money_usd(ent.get('cta_usd'), signed=True)} | "
            f"Balanced={'YES' if ent.get('balanced') else 'NO'}"
        )
    if mismatches:
        lines.append("")
        lines.append(f"Reciprocal Mismatches ({len(mismatches)}):")
        for mm in mismatches:
            lines.append(
                f"  - {mm.get('pair_id')} ({mm.get('pair_type')}): "
                f"{mm.get('seller_entity_id')} {_fmt_money_usd(mm.get('seller_amount_usd'))} vs "
                f"{mm.get('buyer_entity_id')} {_fmt_money_usd(mm.get('buyer_amount_usd'))} | "
                f"Diff {_fmt_money_usd(mm.get('difference_usd'), signed=True)} ({mm.get('resolution')})"
            )
    if alerts:
        lines.append("")
        lines.append(f"Audit Alerts ({len(alerts)}):")
        for a in alerts:
            lines.append(f"  - [{str(a.get('severity') or '').upper()}] {a.get('code')}: {a.get('message')}")
    lines.append("")
    lines.append(f"Consolidation Merkle Root (RFC-6962): {merkle}")
    return "\n".join(lines) + "\n"


def _render_debt_covenants_terminal(result: dict[str, Any]) -> str:
    """Render a deterministic plain-text executive terminal summary for a `debt-1.0` result."""
    shop = str(result.get("shop_name") or "our shop")
    period = str(result.get("period") or "2026-Q4")
    status = str(result.get("status") or "COMPLIANT")
    schema = str(result.get("schema_version") or "debt-1.0")
    merkle = str(result.get("debt_merkle_root") or "")
    raw_shock = result.get("sofr_shock_bps", 0)
    shock_bps = int(raw_shock) if isinstance(raw_shock, int) and not isinstance(raw_shock, bool) else 0
    shock_str = f"{'+' if shock_bps >= 0 else '-'}{abs(shock_bps)} bps"

    ps = _dict_or_empty(result.get("portfolio_summary"))
    facilities = [f for f in (result.get("facilities") or []) if isinstance(f, dict)]
    covenants = [c for c in (result.get("covenant_results") or []) if isinstance(c, dict)]
    shocks = [s for s in (result.get("rate_shock_scenarios") or []) if isinstance(s, dict)]
    alerts = [a for a in (result.get("alerts") or []) if isinstance(a, dict)]

    def _b(flag: Any) -> str:
        return "VERIFIED" if bool(flag) else "FAILED"

    lines: list[str] = [
        "==============================================================================",
        f"OMNI-ONE DEBT SCHEDULE, CREDIT FACILITIES & BANK COVENANTS — {shop} ({period})",
        "==============================================================================",
        (
            f"Status: {status} | SOFR Shock: {shock_str} | Facilities: {len(facilities)} | "
            f"Schema: {schema}"
        ),
        (
            f"3-Way 0c Proofs: Amort={_b(result.get('amortization_conservation_verified'))} | "
            f"DebtService={_b(result.get('debt_service_conservation_verified'))} | "
            f"CPA Journal={_b(result.get('journal_balanced'))} "
            f"(DR {_fmt_money_usd(result.get('total_debits_usd'))} == CR {_fmt_money_usd(result.get('total_credits_usd'))})"
        ),
        (
            f"Portfolio: Total Debt {_fmt_money_usd(ps.get('total_debt_usd'))} "
            f"(Wtd APR {_fmt_pct_opt(ps.get('weighted_avg_rate_pct'))} | "
            f"Floating {_fmt_money_usd(ps.get('floating_debt_usd'))} [{_fmt_pct_opt(ps.get('floating_debt_share_pct'))}])"
        ),
        (
            f"NTM Debt Service: {_fmt_money_usd(ps.get('annual_debt_service_usd'))} "
            f"(Principal {_fmt_money_usd(ps.get('annual_principal_usd'))} + "
            f"Interest {_fmt_money_usd(ps.get('annual_interest_usd'))} + "
            f"Fees {_fmt_money_usd(ps.get('annual_fees_usd'))})"
        ),
        (
            f"Coverage & Liquidity: DSCR {_fmt_ratio_opt(ps.get('dscr'))} | "
            f"FCCR {_fmt_ratio_opt(ps.get('fccr'))} | "
            f"Leverage {_fmt_ratio_opt(ps.get('leverage_ratio'))} | "
            f"Current {_fmt_ratio_opt(ps.get('current_ratio'))} | "
            f"Cash {_fmt_money_usd(ps.get('cash_usd'))} | "
            f"Revolver Avail {_fmt_money_usd(ps.get('revolver_availability_usd'))}"
        ),
        (
            f"EBITDA Cushion: {_fmt_money_usd(ps.get('ebitda_cushion_usd'), signed=True)} "
            f"(LTM EBITDA {_fmt_money_usd(ps.get('ebitda_usd'))}, "
            f"Binding={ps.get('binding_ebitda_covenant') or 'NONE'})"
        ),
        "",
        f"Credit Facilities ({len(facilities)}):",
    ]
    for fac in facilities:
        lines.append(
            f"  - {fac.get('facility_id')} {fac.get('name')} [{fac.get('facility_type')}]: "
            f"Principal {_fmt_money_usd(fac.get('opening_principal_usd'))} | "
            f"Eff APR {_fmt_pct_opt(fac.get('effective_apr_pct'))} | "
            f"NTM Debt Svc {_fmt_money_usd(fac.get('annual_debt_service_usd'))}"
        )
    lines.append("")
    lines.append(f"Bank Covenants ({len(covenants)}):")
    for cov in covenants:
        unit = str(cov.get("unit") or "x")
        if unit == "usd":
            act_s = _fmt_money_usd(cov.get("actual")) if cov.get("actual") is not None else "N/A"
            thr_s = _fmt_money_usd(cov.get("threshold"))
            hd_s = (
                _fmt_money_usd(cov.get("headroom"), signed=True)
                if cov.get("headroom") is not None
                else "N/A"
            )
        else:
            act_s = _fmt_ratio_opt(cov.get("actual"))
            thr_s = _fmt_ratio_opt(cov.get("threshold"))
            hd_s = _fmt_ratio_opt(cov.get("headroom"), signed=True)
        lines.append(
            f"  - {cov.get('code')} ({cov.get('operator')} {thr_s}): "
            f"Actual {act_s} | Headroom {hd_s} [{cov.get('status')}]"
        )
    if shocks:
        lines.append("")
        lines.append(f"SOFR Rate-Shock Stress Ladder ({len(shocks)} scenarios):")
        for sc in shocks:
            active_tag = " *" if bool(sc.get("is_active_scenario")) else ""
            flip_tag = " [FLIPS TO BREACH]" if bool(sc.get("flips_to_breach")) else ""
            lines.append(
                f"  - {sc.get('label')}{active_tag} (SOFR {_fmt_pct_opt(sc.get('effective_sofr_pct'))}): "
                f"Delta Int {_fmt_money_usd(sc.get('annual_interest_delta_usd'), signed=True)} | "
                f"DSCR {_fmt_ratio_opt(sc.get('dscr'))} | FCCR {_fmt_ratio_opt(sc.get('fccr'))} | "
                f"[{sc.get('status')}]{flip_tag}"
            )
    if alerts:
        lines.append("")
        lines.append(f"Credit & Covenant Alerts ({len(alerts)}):")
        for a in alerts:
            lines.append(f"  - [{a.get('severity')}] {a.get('code')}: {a.get('title')}")
    lines.append("")
    lines.append(f"Debt Merkle Root (RFC-6962): {merkle}")
    return "\n".join(lines) + "\n"


def _render_rev_rec_terminal(result: dict[str, Any]) -> str:
    """Render a deterministic plain-text executive terminal summary for a `revrec-1.0` result."""
    shop = str(result.get("shop_name") or "our shop")
    report_period = str(result.get("report_period") or "2026-12")
    status = str(result.get("status") or "AUDIT_READY")
    schema = str(result.get("schema_version") or "revrec-1.0")
    merkle = str(result.get("revrec_merkle_root") or "")

    ps = _dict_or_empty(result.get("period_summary"))
    contracts = [c for c in (result.get("contracts") or []) if isinstance(c, dict)]
    journal = [j for j in (result.get("journal_entries") or []) if isinstance(j, dict)]
    alerts = [a for a in (result.get("alerts") or []) if isinstance(a, dict)]

    h_start = str(ps.get("horizon_start") or result.get("horizon_start") or report_period)
    h_end = str(ps.get("horizon_end") or result.get("horizon_end") or report_period)
    h_months = int(ps.get("horizon_months") or result.get("horizon_months") or 0)

    def _b(flag: Any) -> str:
        return "VERIFIED" if bool(flag) else "FAILED"

    lines: list[str] = [
        "==============================================================================",
        f"OMNI-ONE ASC 606 DEFERRED REVENUE WATERFALL — {shop} ({report_period})",
        "==============================================================================",
        (
            f"Status: {status} | Period: {report_period} | Horizon: {h_start} -> {h_end} ({h_months} mo) | "
            f"Contracts: {len(contracts)} | Schema: {schema}"
        ),
        (
            f"Rollforward ({report_period}): Beg {_fmt_money_usd(ps.get('beginning_deferred_usd'))} + "
            f"Billings {_fmt_money_usd(ps.get('period_billings_usd'))} - "
            f"CM {_fmt_money_usd(ps.get('period_credit_memos_usd'))} - "
            f"Recognized {_fmt_money_usd(ps.get('period_recognized_usd'))} "
            f"(Breakage {_fmt_money_usd(ps.get('period_breakage_recognized_usd'))}) = "
            f"Ending {_fmt_money_usd(ps.get('ending_deferred_usd'))}"
        ),
        (
            f"Balance Sheet Split: Short-Term (<=12m) {_fmt_money_usd(ps.get('short_term_deferred_usd'))} "
            f"({_fmt_pct_opt(ps.get('short_term_deferred_pct'))}) + "
            f"Long-Term (>12m) {_fmt_money_usd(ps.get('long_term_deferred_usd'))} "
            f"({_fmt_pct_opt(ps.get('long_term_deferred_pct'))}) == "
            f"{_fmt_money_usd(ps.get('ending_deferred_usd'))}"
        ),
        (
            f"Portfolio Metrics: Net TCV {_fmt_money_usd(ps.get('total_contract_value_usd'))} | "
            f"Cum Rec {_fmt_money_usd(ps.get('cumulative_recognized_usd'))} | "
            f"RPO Backlog {_fmt_money_usd(ps.get('remaining_backlog_usd'))} | "
            f"Book-to-Bill {_fmt_ratio_opt(ps.get('book_to_bill_ratio'))}"
        ),
        (
            f"5-Way 0c Proofs: SSP={_b(result.get('ssp_conservation_verified'))} | "
            f"Recog={_b(result.get('recognition_conservation_verified'))} | "
            f"Rollfwd={_b(result.get('rollforward_conservation_verified'))} | "
            f"ST/LT={_b(result.get('liability_split_verified'))} | "
            f"Journal={_b(result.get('journal_balanced'))} "
            f"({len(journal)} entries, DR {_fmt_money_usd(result.get('total_debits_usd'))} == CR {_fmt_money_usd(result.get('total_credits_usd'))})"
        ),
        "",
        f"Contracts ({len(contracts)}):",
    ]
    for c in contracts:
        lines.append(
            f"  - {c.get('contract_id')} ({c.get('customer_name')}, billed {c.get('billing_period')}): "
            f"Net {_fmt_money_usd(c.get('net_transaction_price_usd'))} | "
            f"Period Rec {_fmt_money_usd(c.get('period_recognized_usd'))} | "
            f"End Def {_fmt_money_usd(c.get('ending_deferred_usd'))} "
            f"(ST {_fmt_money_usd(c.get('short_term_deferred_usd'))} / LT {_fmt_money_usd(c.get('long_term_deferred_usd'))})"
        )
    if alerts:
        lines.append("")
        lines.append(f"CPA Audit Alerts ({len(alerts)}):")
        for a in alerts:
            scope = a.get("contract_id") or "PORTFOLIO"
            lines.append(
                f"  - [{str(a.get('severity') or '').upper()}] {a.get('code')} ({scope}): {a.get('message')}"
            )
    lines.append("")
    lines.append(f"RevRec Merkle Root (RFC-6962): {merkle}")
    return "\n".join(lines) + "\n"


def _render_treasury_sweep_terminal(result: dict[str, Any]) -> str:
    """Render a deterministic plain-text executive terminal summary for a `treasury-1.0` result."""
    shop = str(result.get("shop_name") or "our shop")
    as_of = str(result.get("as_of_date") or "2026-12-07")
    status = str(result.get("status") or "OPTIMIZED")
    schema = str(result.get("schema_version") or "treasury-1.0")
    merkle = str(result.get("treasury_merkle_root") or "")

    pol = _dict_or_empty(result.get("policy"))
    pre = _dict_or_empty(result.get("pre_sweep_summary"))
    post = _dict_or_empty(result.get("post_sweep_summary"))
    allocs = [a for a in (result.get("post_sweep_allocations") or []) if isinstance(a, dict)]
    transfers = [t for t in (result.get("transfers") or []) if isinstance(t, dict)]
    journal = [j for j in (result.get("journal_entries") or []) if isinstance(j, dict)]
    alerts = [a for a in (result.get("alerts") or []) if isinstance(a, dict)]

    raw_bps = post.get("yield_pickup_bps", 0)
    pickup_bps = int(raw_bps) if isinstance(raw_bps, int) and not isinstance(raw_bps, bool) else 0
    bps_str = f"{'+' if pickup_bps >= 0 else '-'}{abs(pickup_bps)} bps"

    def _b(flag: Any) -> str:
        return "VERIFIED" if bool(flag) else "FAILED"

    lines: list[str] = [
        "==============================================================================",
        f"OMNI-ONE CORPORATE TREASURY, FDIC SWEEP & T-BILL LADDER — {shop} ({as_of})",
        "==============================================================================",
        (
            f"Status: {status} | As-Of: {as_of} | Total Cash: {_fmt_money_usd(pre.get('total_cash_usd'))} | "
            f"FDIC Cap/Charter: {_fmt_money_usd(pol.get('fdic_cap_per_charter_usd'))} | Schema: {schema}"
        ),
        (
            f"FDIC Exposure: Uninsured {_fmt_money_usd(pre.get('uninsured_exposure_usd'))} "
            f"({_fmt_pct_opt(pre.get('uninsured_pct'))}) -> "
            f"{_fmt_money_usd(post.get('uninsured_exposure_usd'))} "
            f"({_fmt_pct_opt(post.get('uninsured_pct'))}) | "
            f"T+0 Liquid {_fmt_money_usd(post.get('t0_liquid_cash_usd'))} "
            f"(Floor {_fmt_money_usd(pol.get('effective_liquidity_floor_usd'))})"
        ),
        (
            f"Yield & Tax (Fed {_fmt_pct_opt(pol.get('federal_tax_rate_pct'))} / "
            f"State {_fmt_pct_opt(pol.get('state_tax_rate_pct'))}): "
            f"APY {_fmt_pct_opt(pre.get('blended_apy_pct'))} -> {_fmt_pct_opt(post.get('blended_apy_pct'))} "
            f"({bps_str}) | State TEY {_fmt_pct_opt(post.get('tax_equivalent_apy_pct'))}"
        ),
        (
            f"Annual Yield Lift: {_fmt_money_usd(post.get('incremental_gross_yield_usd'), signed=True)}/yr gross "
            f"({_fmt_money_usd(post.get('incremental_after_tax_yield_usd'), signed=True)}/yr after-tax) | "
            f"State Tax Saved {_fmt_money_usd(post.get('state_tax_saved_usd'))}/yr | "
            f"WAM {float(post.get('weighted_avg_maturity_days') or 0.0):.2f}d"
        ),
        (
            f"5-Way 0c Proofs: Sweep={_b(result.get('sweep_conservation_verified'))} | "
            f"Transfers={_b(result.get('transfer_conservation_verified'))} | "
            f"FDIC={_b(result.get('fdic_compliance_verified'))} | "
            f"Liquidity={_b(result.get('liquidity_floor_verified'))} | "
            f"Journal={_b(result.get('journal_balanced'))} "
            f"({len(journal)} entries, DR {_fmt_money_usd(result.get('total_debits_usd'))} == CR {_fmt_money_usd(result.get('total_credits_usd'))})"
        ),
        "",
        f"Post-Sweep Allocations ({len(allocs)}):",
    ]
    for alloc in allocs:
        bal = float(alloc.get("balance_usd") or 0.0)
        if bal <= 0.0 and float(alloc.get("pre_balance_usd") or 0.0) <= 0.0:
            continue
        lines.append(
            f"  - {alloc.get('account_id')} {alloc.get('name')} [{alloc.get('account_type')}]: "
            f"Post {_fmt_money_usd(alloc.get('balance_usd'))} "
            f"(Delta {_fmt_money_usd(alloc.get('net_change_usd'), signed=True)}) | "
            f"APY {_fmt_pct_opt(alloc.get('apy_pct'))} | TEY {_fmt_pct_opt(alloc.get('tax_equivalent_apy_pct'))} | "
            f"Uninsured {_fmt_money_usd(alloc.get('uninsured_usd'))}"
        )
    if transfers:
        lines.append("")
        lines.append(
            f"Sweep Transfers ({len(transfers)}, Total {_fmt_money_usd(post.get('total_transferred_usd'))}):"
        )
        for xf in transfers:
            lines.append(
                f"  - {xf.get('transfer_id')}: {xf.get('from_account_id')} -> {xf.get('to_account_id')} "
                f"{_fmt_money_usd(xf.get('amount_usd'))} [{xf.get('settlement_rail')}, {xf.get('settlement_timing')}]"
            )
    if alerts:
        lines.append("")
        lines.append(f"Treasury Risk & Tax Alerts ({len(alerts)}):")
        for a in alerts:
            lines.append(
                f"  - [{str(a.get('severity') or '').upper()}] {a.get('code')} ({a.get('scope') or 'PORTFOLIO'}): {a.get('title')}"
            )
    lines.append("")
    lines.append(f"Treasury Merkle Root (RFC-6962): {merkle}")
    return "\n".join(lines) + "\n"


def _render_inventory_costing_terminal(result: dict[str, Any]) -> str:
    """Render a deterministic plain-text executive terminal summary for an `invcost-1.0` result."""
    shop = str(result.get("shop_name") or "our shop")
    period = str(result.get("period") or "2026-Q4")
    method = str(result.get("reporting_method") or "FIFO")
    status = str(result.get("status") or "AUDIT_READY")
    schema = str(result.get("schema_version") or "invcost-1.0")
    merkle = str(result.get("invcost_merkle_root") or "")

    rs = _dict_or_empty(result.get("reporting_summary"))
    comp = _dict_or_empty(result.get("method_comparison"))
    skus = [s for s in (result.get("skus") or []) if isinstance(s, dict)]
    journal = [j for j in (result.get("journal_entries") or []) if isinstance(j, dict)]
    alerts = [a for a in (result.get("alerts") or []) if isinstance(a, dict)]

    def _b(flag: Any) -> str:
        return "VERIFIED" if bool(flag) else "FAILED"

    lines: list[str] = [
        "==============================================================================",
        f"OMNI-ONE ASC 330 INVENTORY VALUATION & COGS AUDIT — {shop} ({period})",
        "==============================================================================",
        (
            f"Status: {status} | Period: {period} | Active Method: {method} | "
            f"SKUs: {len(skus)} | Tax Rate: {_fmt_pct_opt(result.get('marginal_tax_rate_pct'))} | Schema: {schema}"
        ),
        (
            f"GAFS Rollforward ({method}): Open {_fmt_money_usd(rs.get('opening_inventory_usd'))} + "
            f"Purch {_fmt_money_usd(rs.get('purchases_usd'))} = GAFS {_fmt_money_usd(rs.get('gafs_usd'))} "
            f"({int(rs.get('gafs_units') or 0)} units) -> COGS {_fmt_money_usd(rs.get('cogs_usd'))} + "
            f"Gross End {_fmt_money_usd(rs.get('gross_ending_inventory_usd'))}"
        ),
        (
            f"LCNRV & LIFO Reserve: Write-Down {_fmt_money_usd(rs.get('lcnrv_writedown_usd'))} -> "
            f"Net Ending {_fmt_money_usd(rs.get('net_ending_inventory_usd'))} | "
            f"LIFO Reserve {_fmt_money_usd(result.get('lifo_reserve_usd'), signed=True)} | "
            f"LIFO Tax Shield {_fmt_money_usd(result.get('lifo_tax_shield_usd'), signed=True)}"
        ),
        (
            f"5-Way 0c Proofs: GAFS={_b(result.get('gafs_conservation_verified'))} | "
            f"Units={_b(result.get('unit_conservation_verified'))} | "
            f"LIFO Duality={_b(result.get('lifo_reserve_verified'))} | "
            f"LCNRV={_b(result.get('lcnrv_conservation_verified'))} | "
            f"Journal={_b(result.get('journal_balanced'))} "
            f"({len(journal)} entries, DR {_fmt_money_usd(result.get('total_debits_usd'))} == CR {_fmt_money_usd(result.get('total_credits_usd'))})"
        ),
        "",
        "3-Method Cost-Flow Comparison (FIFO vs LIFO vs WEIGHTED_AVERAGE):",
    ]
    for m_name in ("FIFO", "LIFO", "WEIGHTED_AVERAGE"):
        mrow = _dict_or_empty(comp.get(m_name))
        if not mrow:
            continue
        active_tag = " [ACTIVE]" if m_name == method else ""
        lines.append(
            f"  - {m_name}{active_tag}: COGS {_fmt_money_usd(mrow.get('cogs_usd'))} | "
            f"Gross End {_fmt_money_usd(mrow.get('gross_ending_inventory_usd'))} | "
            f"LCNRV Write-Down {_fmt_money_usd(mrow.get('lcnrv_writedown_usd'))} | "
            f"Net End {_fmt_money_usd(mrow.get('net_ending_inventory_usd'))}"
        )
    lines.append("")
    lines.append(f"Per-SKU Valuation ({len(skus)} SKU(s)):")
    for s in skus:
        lines.append(
            f"  - {s.get('sku')} ({s.get('name')}): End {int(s.get('ending_units') or 0)}u | "
            f"GAFS {_fmt_money_usd(s.get('gafs_usd'))} | "
            f"Gross End {_fmt_money_usd(s.get('gross_ending_inventory_usd'))} | "
            f"Write-Down {_fmt_money_usd(s.get('lcnrv_writedown_usd'))} | "
            f"Net End {_fmt_money_usd(s.get('net_ending_inventory_usd'))} | "
            f"LIFO Res {_fmt_money_usd(s.get('lifo_reserve_usd'), signed=True)}"
        )
    if alerts:
        lines.append("")
        lines.append(f"ASC 330 Audit Alerts ({len(alerts)}):")
        for a in alerts:
            scope = a.get("sku") or "PORTFOLIO"
            lines.append(
                f"  - [{str(a.get('severity') or '').upper()}] {a.get('code')} ({scope}): {a.get('title')}"
            )
    lines.append("")
    lines.append(f"InvCost Merkle Root (RFC-6962): {merkle}")
    return "\n".join(lines) + "\n"


def _render_tax_provision_terminal(result: dict[str, Any]) -> str:
    """Render a deterministic plain-text executive terminal summary for a `taxprov-1.0` result."""
    shop = str(result.get("shop_name") or "our shop")
    tax_year = int(result.get("tax_year") or 2026)
    status = str(result.get("status") or "PROVISION_READY")
    schema = str(result.get("schema_version") or "taxprov-1.0")
    merkle = str(result.get("taxprov_merkle_root") or "")

    ps = _dict_or_empty(result.get("provision_summary"))
    rd = _dict_or_empty(result.get("rd_credit_detail"))
    est = _dict_or_empty(result.get("estimated_tax_summary"))
    q_sched = [q for q in (result.get("quarterly_schedule") or []) if isinstance(q, dict)]
    journal = [j for j in (result.get("journal_entries") or []) if isinstance(j, dict)]
    alerts = [a for a in (result.get("alerts") or []) if isinstance(a, dict)]

    def _b(flag: Any) -> str:
        return "VERIFIED" if bool(flag) else "FAILED"

    raw_comb_bps = ps.get("etr_vs_combined_bps")
    bps_str = (
        f"{'+' if int(raw_comb_bps) >= 0 else '-'}{abs(int(raw_comb_bps))} bps"
        if isinstance(raw_comb_bps, int) and not isinstance(raw_comb_bps, bool)
        else "N/A"
    )

    lines: list[str] = [
        "==============================================================================",
        f"OMNI-ONE ASC 740 CORPORATE TAX PROVISION & R&D CREDIT — {shop} (TY {tax_year})",
        "==============================================================================",
        (
            f"Status: {status} | Tax Year: {tax_year} | "
            f"Rates: Fed {_fmt_pct_opt(ps.get('federal_statutory_rate_pct'))} + "
            f"State {_fmt_pct_opt(ps.get('blended_state_rate_pct'))} "
            f"(Combined {float(ps.get('combined_statutory_rate_pct') or 0.0):.3f}%) | Schema: {schema}"
        ),
        (
            f"Schedule M-1 Bridge: Pre-Tax Book {_fmt_money_usd(ps.get('pre_tax_book_income_usd'))} | "
            f"Perm {_fmt_money_usd(ps.get('net_permanent_diff_usd'), signed=True)} | "
            f"Temp {_fmt_money_usd(ps.get('net_temporary_diff_usd'), signed=True)} -> "
            f"Taxable {_fmt_money_usd(ps.get('taxable_income_usd'))} "
            f"(Fed Taxable {_fmt_money_usd(ps.get('federal_taxable_income_usd'))})"
        ),
        (
            f"ASC 740 Provision: Current {_fmt_money_usd(ps.get('current_tax_net_usd'))} "
            f"(Gross {_fmt_money_usd(ps.get('current_tax_gross_usd'))}) + "
            f"Deferred {_fmt_money_usd(ps.get('net_deferred_tax_expense_usd'), signed=True)} = "
            f"Total {_fmt_money_usd(ps.get('total_tax_provision_usd'))} | "
            f"ETR {_fmt_pct_opt(ps.get('effective_tax_rate_pct'))} ({bps_str} vs combined) | "
            f"Net Income {_fmt_money_usd(ps.get('net_income_after_tax_usd'))}"
        ),
        (
            f"DTA/DTL & IRC §41 R&D: DTA {_fmt_money_usd(ps.get('total_dta_usd'))} / "
            f"DTL {_fmt_money_usd(ps.get('total_dtl_usd'))} | "
            f"R&D Credit {_fmt_money_usd(rd.get('gross_credit_usd'))} ({rd.get('method') or 'NONE'}, "
            f"Applied {_fmt_money_usd(rd.get('income_tax_credit_applied_current_usd'))}, "
            f"QSB Payroll {_fmt_money_usd(rd.get('qsb_payroll_offset_applied_usd'))})"
        ),
        (
            f"IRC §6655 Safe Harbor ({est.get('safe_harbor_method') or 'NONE'}): "
            f"Required {_fmt_money_usd(est.get('required_annual_safe_harbor_usd'))} | "
            f"Paid YTD {_fmt_money_usd(est.get('total_payments_made_ytd_usd'))} | "
            f"Q4 Cash Due {_fmt_money_usd(est.get('q4_cash_due_usd'))} | "
            f"Extension True-Up {_fmt_money_usd(est.get('extension_true_up_due_usd'))}"
        ),
        (
            f"5-Way 0c Proofs: M1={_b(result.get('m1_bridge_verified'))} | "
            f"Provision={_b(result.get('provision_conservation_verified'))} | "
            f"ETR={_b(result.get('etr_reconciliation_verified'))} | "
            f"Quarterly={_b(result.get('quarterly_schedule_verified'))} | "
            f"Journal={_b(result.get('journal_balanced'))} "
            f"({len(journal)} entries, DR {_fmt_money_usd(result.get('total_debits_usd'))} == CR {_fmt_money_usd(result.get('total_credits_usd'))})"
        ),
    ]
    if q_sched:
        lines.append("")
        lines.append(f"IRC §6655 Quarterly Installment Schedule ({len(q_sched)} quarters):")
        for q in q_sched:
            lines.append(
                f"  - {q.get('quarter')} ({q.get('due_date')}): "
                f"Req {_fmt_money_usd(q.get('required_usd'))} | "
                f"Paid {_fmt_money_usd(q.get('paid_usd'))} | "
                f"Rem Due {_fmt_money_usd(q.get('remaining_due_usd'))} [{q.get('status')}]"
            )
    if alerts:
        lines.append("")
        lines.append(f"ASC 740 Tax Alerts ({len(alerts)}):")
        for a in alerts:
            lines.append(
                f"  - [{str(a.get('severity') or '').upper()}] {a.get('code')} "
                f"({a.get('scope') or 'TAX_PROVISION'}): {a.get('title')}"
            )
    lines.append("")
    lines.append(f"TaxProv Merkle Root (RFC-6962): {merkle}")
    return "\n".join(lines) + "\n"


def _render_board_pack_terminal(result: dict[str, Any]) -> str:
    """Render a deterministic plain-text executive terminal summary for a `boardpack-1.0` result."""
    company = str(result.get("company_name") or "Omni-One Holdings Inc.")
    quarter = str(result.get("quarter") or "2026-Q4")
    prepared_for = str(result.get("prepared_for") or "Board of Directors & Institutional Investors")
    status = str(result.get("status") or "BOARD_READY")
    schema = str(result.get("schema_version") or "boardpack-1.0")
    score = int(result.get("governance_score") or 0)
    grade = str(result.get("governance_grade") or "F")
    merkle = str(result.get("board_pack_merkle_root") or "")

    kpis = _dict_or_empty(result.get("executive_kpis"))
    pillars = [p for p in (result.get("pillars") or []) if isinstance(p, dict)]
    resolutions = [r for r in (result.get("board_resolutions") or []) if isinstance(r, dict)]
    merkle_chain = _dict_or_empty(result.get("merkle_chain"))

    def _b(flag: Any) -> str:
        return "VERIFIED" if bool(flag) else "FAILED"

    csp_label = (
        "VERIFIED"
        if bool(result.get("strict_csp_html_verified"))
        else ("OMITTED" if not result.get("rendered_html") else "FAILED")
    )

    lines: list[str] = [
        "==============================================================================",
        f"OMNI-ONE 8-ENGINE BOARD PACK & MERKLE-OF-MERKLES GOVERNANCE — {company} ({quarter})",
        "==============================================================================",
        (
            f"Status: {status} | Grade: {grade} ({score}/100) | Quarter: {quarter} | "
            f"Prepared For: {prepared_for} | Schema: {schema}"
        ),
        (
            f"Executive KPIs: GAAP Net Rev {_fmt_money_usd(kpis.get('gaap_net_revenue_usd'))} "
            f"(EBITDA {_fmt_money_usd(kpis.get('gaap_ebitda_usd'))}) | "
            f"Consolidated Rev {_fmt_money_usd(kpis.get('consolidated_revenue_usd'))} | "
            f"ARR {_fmt_money_usd(kpis.get('arr_usd'))} (NRR {_fmt_pct_opt(kpis.get('nrr_pct'))})"
        ),
        (
            f"Capital & Risk: Treasury Cash {_fmt_money_usd(kpis.get('treasury_total_cash_usd'))} "
            f"(Pre-Sweep Uninsured {_fmt_money_usd(kpis.get('pre_sweep_uninsured_usd'))}) | "
            f"Total Debt {_fmt_money_usd(kpis.get('total_debt_usd'))} "
            f"(DSCR {_fmt_ratio_opt(kpis.get('dscr'))}) | "
            f"ASC 606 Deferred {_fmt_money_usd(kpis.get('deferred_revenue_ending_usd'))}"
        ),
        (
            f"Master Governance Proofs: SubEngines({len(pillars)}/8)={_b(result.get('all_subengines_verified'))} | "
            f"Rubric(100pt)={_b(result.get('governance_score_valid'))} | "
            f"MerkleChain(depth={int(merkle_chain.get('tree_depth') or 3)})={_b(result.get('merkle_chain_verified'))} | "
            f"StrictCSP-HTML={csp_label}"
        ),
        "",
        f"8-Pillar Governance Scorecard ({score}/100, Grade {grade}):",
    ]
    for p in pillars:
        ep = int(p.get("earned_points") or 0)
        mp = int(p.get("max_points") or 0)
        ac = int(p.get("alert_count") or 0)
        p_root = str(p.get("merkle_root") or "")[:12]
        lines.append(
            f"  - {p.get('pillar_name')} ({p.get('pillar_id')}): "
            f"{ep}/{mp} pts | {p.get('status')} | "
            f"{'PASS' if p.get('verified') else 'FAIL'} | {ac} alert(s) | root {p_root}"
        )
    if resolutions:
        lines.append("")
        lines.append(
            f"Prioritized Board Resolutions ({len(resolutions)}, "
            f"Exposure {_fmt_money_usd(kpis.get('total_resolution_exposure_usd'))}):"
        )
        for idx, res_item in enumerate(resolutions, 1):
            lines.append(
                f"  - #{int(res_item.get('rank') or idx)} [{str(res_item.get('severity') or '').upper()}] "
                f"{res_item.get('resolution_id')} ({res_item.get('pillar_id')}): "
                f"{_fmt_money_usd(res_item.get('impact_usd'))} — {res_item.get('title')} "
                f"{res_item.get('citation') or ''}"
            )
    lines.append("")
    lines.append(f"Board Pack Merkle-of-Merkles Root (RFC-6962): {merkle}")
    return "\n".join(lines) + "\n"


def _render_lease_accounting_terminal(result: dict[str, Any]) -> str:
    """Render a deterministic plain-text executive terminal summary for a `lease842-1.0` result."""
    shop = str(result.get("shop_name") or "our shop")
    period = str(result.get("as_of_period") or "2026-12")
    rm_idx = int(result.get("report_month_index") or 1)
    status = str(result.get("status") or "ASC842_COMPLIANT")
    schema = str(result.get("schema_version") or "lease842-1.0")
    merkle = str(result.get("lease842_merkle_root") or "")

    ps = _dict_or_empty(result.get("portfolio_summary"))
    leases = [x for x in (result.get("leases") or []) if isinstance(x, dict)]
    maturity = [m for m in (result.get("maturity_schedule") or []) if isinstance(m, dict)]
    journal = [j for j in (result.get("journal_entries") or []) if isinstance(j, dict)]
    alerts = [a for a in (result.get("alerts") or []) if isinstance(a, dict)]

    def _b(flag: Any) -> str:
        return "VERIFIED" if bool(flag) else "FAILED"

    lines: list[str] = [
        "==============================================================================",
        f"OMNI-ONE ASC 842 / IFRS 16 LEASE ACCOUNTING & FOOTNOTE AUDIT — {shop} ({period})",
        "==============================================================================",
        (
            f"Status: {status} | Period: {period} | Report Month: {rm_idx} | "
            f"Leases: {int(ps.get('lease_count') or len(leases))} "
            f"(Operating {int(ps.get('operating_lease_count') or 0)}, "
            f"Finance {int(ps.get('finance_lease_count') or 0)}) | Schema: {schema}"
        ),
        (
            f"Commencement Balance Sheet: Initial ROU {_fmt_money_usd(ps.get('total_initial_rou_asset_usd'))} | "
            f"Initial Liability {_fmt_money_usd(ps.get('total_initial_lease_liability_usd'))} "
            f"(ST <=12m {_fmt_money_usd(ps.get('short_term_liability_usd'))} + "
            f"LT >12m {_fmt_money_usd(ps.get('long_term_liability_usd'))})"
        ),
        (
            f"Active Period (Month {rm_idx}): Total Expense {_fmt_money_usd(ps.get('period_total_lease_expense_usd'))} "
            f"(Op {_fmt_money_usd(ps.get('period_operating_lease_expense_usd'))}, "
            f"Fin Int {_fmt_money_usd(ps.get('period_finance_interest_expense_usd'))}, "
            f"Fin Amort {_fmt_money_usd(ps.get('period_finance_rou_amortization_usd'))}) | "
            f"Cash Outflow {_fmt_money_usd(ps.get('period_cash_outflow_usd'))}"
        ),
        (
            f"Period-{rm_idx} Ending Position: Ending ROU {_fmt_money_usd(ps.get('report_month_ending_rou_asset_usd'))} | "
            f"Ending Liability {_fmt_money_usd(ps.get('report_month_ending_liability_usd'))} "
            f"(ST {_fmt_money_usd(ps.get('report_month_short_term_liability_usd'))} / "
            f"LT {_fmt_money_usd(ps.get('report_month_long_term_liability_usd'))})"
        ),
        (
            f"ASC 842-20-50-4(g) Weighted Avg: Term {float(ps.get('weighted_avg_remaining_term_months') or 0.0):.2f} mo "
            f"({float(ps.get('weighted_avg_remaining_term_years') or 0.0):.2f} yr) | "
            f"IBR {_fmt_pct_opt(ps.get('weighted_avg_discount_rate_pct'))} | "
            f"Undiscounted {_fmt_money_usd(ps.get('total_undiscounted_payments_usd'))} - "
            f"Imputed Int {_fmt_money_usd(ps.get('total_imputed_interest_usd'))} = "
            f"PV {_fmt_money_usd(ps.get('total_initial_lease_liability_usd'))}"
        ),
        (
            f"6-Way 0c Proofs: Liability={_b(result.get('liability_conservation_verified'))} | "
            f"ROU={_b(result.get('rou_conservation_verified'))} | "
            f"StraightLine={_b(result.get('straight_line_verified'))} | "
            f"Maturity={_b(result.get('maturity_tieout_verified'))} | "
            f"ST/LT={_b(result.get('liability_split_verified'))} | "
            f"Journal={_b(result.get('journal_balanced'))} "
            f"({len(journal)} entries, DR {_fmt_money_usd(result.get('total_debits_usd'))} == CR {_fmt_money_usd(result.get('total_credits_usd'))})"
        ),
        "",
        f"Lease Portfolio ({len(leases)} contract(s)):",
    ]
    for lease in leases:
        rm_snap = _dict_or_empty(lease.get("report_month_snapshot"))
        lines.append(
            f"  - {lease.get('lease_id')} {lease.get('name')} [{lease.get('classification')}, "
            f"{int(lease.get('term_months') or 0)}m @ {_fmt_pct_opt(lease.get('ibr_annual_pct'))}]: "
            f"PV Liab {_fmt_money_usd(lease.get('initial_lease_liability_usd'))} | "
            f"Init ROU {_fmt_money_usd(lease.get('initial_rou_asset_usd'))} | "
            f"M{rm_idx} Exp {_fmt_money_usd(rm_snap.get('total_expense_usd'))} | "
            f"Accretion {_fmt_money_usd(lease.get('total_accretion_usd'))}"
        )
    if maturity:
        lines.append("")
        lines.append("ASC 842-20-50-6 Footnote Maturity Schedule:")
        for row in maturity:
            if row.get("row_type") == "MATURITY_BUCKET" and int(row.get("total_cents") or 0) == 0:
                continue
            lines.append(
                f"  - {row.get('bucket')}: Op {_fmt_money_usd(row.get('operating_usd'))} | "
                f"Fin {_fmt_money_usd(row.get('finance_usd'))} | "
                f"Total {_fmt_money_usd(row.get('total_usd'))}"
            )
    if alerts:
        lines.append("")
        lines.append(f"ASC 842 Governance & Covenant Alerts ({len(alerts)}):")
        for a in alerts:
            scope = a.get("lease_id") or a.get("scope") or "PORTFOLIO"
            lines.append(
                f"  - [{str(a.get('severity') or '').upper()}] {a.get('code')} ({scope}): {a.get('title')}"
            )
    lines.append("")
    lines.append(f"Lease842 Merkle Root (RFC-6962): {merkle}")
    return "\n".join(lines) + "\n"


def _render_valuation_terminal(result: dict[str, Any]) -> str:
    """Render a deterministic plain-text executive terminal summary for a `valuation-1.0` result."""
    company = str(result.get("company_name") or "Omni-One Holdings Inc.")
    val_date = str(result.get("valuation_date") or "2026-12-31")
    status = str(result.get("status") or "VALUATION_READY")
    schema = str(result.get("schema_version") or "valuation-1.0")
    merkle = str(result.get("valuation_merkle_root") or "")

    wb = _dict_or_empty(result.get("wacc_breakdown"))
    ds = _dict_or_empty(result.get("dcf_summary"))
    rec = _dict_or_empty(ds.get("recommended_ev_range_usd") or result.get("recommended_ev_range_usd"))
    projs = [p for p in (result.get("projections") or []) if isinstance(p, dict)]
    ff = [r for r in (result.get("football_field") or []) if isinstance(r, dict)]
    alerts = [a for a in (result.get("alerts") or []) if isinstance(a, dict)]

    def _b(flag: Any) -> str:
        return "VERIFIED" if bool(flag) else "FAILED"

    wacc_override_tag = " [OVERRIDE]" if bool(wb.get("wacc_override_applied")) else ""
    r40_tag = "OUTPERFORMER" if bool(ds.get("rule_of_40_outperformer")) else "BELOW_40"

    lines: list[str] = [
        "==============================================================================",
        f"OMNI-ONE 5-YEAR CAPM/WACC DCF & COMPS VALUATION ENGINE — {company} ({val_date})",
        "==============================================================================",
        (
            f"Status: {status} | Valuation Date: {val_date} | Forecast: {int(ds.get('forecast_years') or len(projs))}Y | "
            f"WACC: {float(wb.get('wacc_pct') or 0.0):.5g}% ({_fmt_pct_opt(wb.get('wacc_display_pct'))}){wacc_override_tag} | "
            f"g={_fmt_pct_opt(ds.get('terminal_growth_pct'))} | "
            f"Exit={_fmt_ratio_opt(ds.get('exit_ebitda_multiple'))} | Schema: {schema}"
        ),
        (
            f"CAPM WACC: Ke {_fmt_pct_opt(wb.get('cost_of_equity_pct'))} "
            f"(Rf {_fmt_pct_opt(wb.get('risk_free_rate_pct'))}, Beta {float(wb.get('beta') or 0.0):.2f}, "
            f"ERP {_fmt_pct_opt(wb.get('equity_risk_premium_pct'))}, Size {_fmt_pct_opt(wb.get('size_premium_pct'))}) | "
            f"Kd(AT) {_fmt_pct_opt(wb.get('after_tax_cost_of_debt_pct'))} | "
            f"Weights E/D {_fmt_pct_opt(wb.get('equity_weight_pct'))}/{_fmt_pct_opt(wb.get('debt_weight_pct'))}"
        ),
        (
            f"DCF Enterprise Value: PV(UFCF) {_fmt_money_usd(ds.get('pv_explicit_ufcf_usd'))} | "
            f"Gordon EV {_fmt_money_usd(ds.get('ev_gordon_usd'))} | "
            f"Exit Mult EV {_fmt_money_usd(ds.get('ev_exit_mult_usd'))} | "
            f"Blended EV {_fmt_money_usd(ds.get('blended_ev_usd'))} "
            f"(TV Share {_fmt_pct_opt(ds.get('tv_share_of_ev_pct'))})"
        ),
        (
            f"EV-to-Equity Bridge: Blended EV {_fmt_money_usd(ds.get('blended_ev_usd'))} - "
            f"Debt {_fmt_money_usd(ds.get('total_debt_usd'))} + "
            f"Cash {_fmt_money_usd(ds.get('cash_usd'))} = "
            f"Equity {_fmt_money_usd(ds.get('blended_equity_value_usd'))} "
            f"(${float(ds.get('implied_share_price_usd') or 0.0):,.4f}/sh across "
            f"{int(ds.get('fully_diluted_shares') or 0):,} FD sh)"
        ),
        (
            f"Implied Multiples & Rule of 40: LTM EV/Rev {_fmt_ratio_opt(ds.get('implied_ltm_ev_rev'))} | "
            f"EV/EBITDA {_fmt_ratio_opt(ds.get('implied_ltm_ev_ebitda'))} | "
            f"EV/SDE {_fmt_ratio_opt(ds.get('implied_ltm_ev_sde'))} | "
            f"Rule of 40 {_fmt_pct_opt(ds.get('rule_of_40_score_pct'))} [{r40_tag}] | "
            f"WACC Sens {_fmt_pct_opt(ds.get('wacc_sensitivity_per_100bps_pct'))}/100bps"
        ),
        (
            f"4-Way Proofs: UFCF(0c)={_b(result.get('ufcf_conservation_verified'))} | "
            f"DCF(0c)={_b(result.get('dcf_conservation_verified'))} | "
            f"EVBridge(0c)={_b(result.get('ev_bridge_verified'))} | "
            f"5x5Monotonicity={_b(result.get('sensitivity_monotonicity_verified'))}"
        ),
        "",
        f"Explicit UFCF Projections ({len(projs)} year(s)):",
    ]
    for p in projs:
        lines.append(
            f"  - Y{int(p.get('year') or 0)}: Rev {_fmt_money_usd(p.get('revenue_usd'))} "
            f"({_fmt_pct_opt(p.get('revenue_growth_pct'))}) | "
            f"EBITDA {_fmt_money_usd(p.get('ebitda_usd'))} | "
            f"NOPAT {_fmt_money_usd(p.get('nopat_usd'))} | "
            f"UFCF {_fmt_money_usd(p.get('ufcf_usd'))} | "
            f"PV {_fmt_money_usd(p.get('pv_ufcf_usd'))}"
        )
    if ff:
        lines.append("")
        lines.append(f"Valuation Football Field ({len(ff)} methodologies):")
        for row in ff:
            lines.append(
                f"  - {row.get('method')} [{row.get('category')}]: "
                f"Low {_fmt_money_usd(row.get('low_ev_usd'))} | "
                f"Mid {_fmt_money_usd(row.get('mid_ev_usd'))} "
                f"(${float(row.get('implied_share_price_usd') or 0.0):,.4f}/sh) | "
                f"High {_fmt_money_usd(row.get('high_ev_usd'))}"
            )
    if rec:
        lines.append(
            f"  => Recommended EV Range (60% DCF / 40% Comps): "
            f"{_fmt_money_usd(rec.get('low_ev_usd'))} - {_fmt_money_usd(rec.get('high_ev_usd'))} "
            f"(Mid {_fmt_money_usd(rec.get('mid_ev_usd'))}, "
            f"${float(rec.get('mid_share_price_usd') or 0.0):,.4f}/sh)"
        )
    if alerts:
        lines.append("")
        lines.append(f"Valuation Governance Alerts ({len(alerts)}):")
        for a in alerts:
            lines.append(
                f"  - [{str(a.get('severity') or '').upper()}] {a.get('code')} "
                f"({a.get('scope') or 'VALUATION'}): {a.get('title')}"
            )
    lines.append("")
    lines.append(f"Valuation Merkle Root (RFC-6962): {merkle}")
    return "\n".join(lines) + "\n"


__all__ = [
    "_dict_or_empty",
    "_fmt_money_usd",
    "_fmt_pct_opt",
    "_fmt_ratio_opt",
    "_render_board_pack_terminal",
    "_render_cap_table_terminal",
    "_render_debt_covenants_terminal",
    "_render_intercompany_terminal",
    "_render_inventory_costing_terminal",
    "_render_lease_accounting_terminal",
    "_render_rev_rec_terminal",
    "_render_tax_provision_terminal",
    "_render_treasury_sweep_terminal",
    "_render_valuation_terminal",
]
