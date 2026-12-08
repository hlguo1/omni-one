"""Institutional GAAP, corporate finance & valuation MCP tools (cap_table, intercompany, debt_covenants, rev_rec, treasury_sweep, inventory_costing, tax_provision, board_pack, lease_accounting, valuation)."""
from __future__ import annotations

import hashlib
import math
from collections.abc import Callable
from typing import Any

from omni_one.mcp.common import _resolve_safe_out_path
from omni_one.mcp.tool_modules.common import (
    _format_report_output,
    _require_dict_arg,
    _validate_demo_flag,
    _validate_format,
    _validate_opt_bool,
    _validate_opt_finite_float,
    _validate_opt_int,
    _validate_seed,
    _validate_str_field,
)


def tool_cap_table(args: dict[str, Any]) -> dict[str, Any]:
    """Simulate priced equity financing rounds, YC Post-Money SAFEs, convertible notes, option-pool shuffle & exit waterfalls."""
    from omni_one.packs.cap_table import (
        format_cap_table_markdown,
        simulate_cap_table,
    )
    from omni_one.sdk.renderers import _render_cap_table_terminal

    _validate_seed(args)
    fmt = _validate_format(args, "cap_table")
    demo_flag = _validate_demo_flag(args)
    shop_name = _validate_str_field(args, "shop_name", "our shop", fallback_key="shop")
    round_name = _validate_str_field(args, "round_name", "Series A")
    raw_part = _validate_opt_bool(args, "participating_preferred")

    raw_exits = args.get("exit_valuations_usd")
    if raw_exits is not None and not isinstance(raw_exits, list):
        raise ValueError("exit_valuations_usd must be a list of numbers")

    payload_obj: dict[str, Any] | None
    use_demo: bool
    if "cap_table_payload" in args and args["cap_table_payload"] is not None:
        payload_obj = _require_dict_arg(args, "cap_table_payload")
        use_demo = False
    elif any(
        k in args and args[k] is not None
        for k in ("pre_round_holders", "existing_holders", "holders")
    ):
        payload_obj = {
            k: args[k]
            for k in (
                "shop_name",
                "round_name",
                "pre_round_holders",
                "existing_holders",
                "holders",
                "safes",
                "convertible_notes",
                "round_terms",
                "new_investors",
                "exit_valuations_usd",
            )
            if k in args and args[k] is not None
        }
        use_demo = False
    elif demo_flag:
        payload_obj = None
        use_demo = True
    else:
        raise ValueError("Provide cap_table_payload or set demo=True.")

    report = simulate_cap_table(
        payload_obj,
        demo=use_demo,
        shop_name=shop_name,
        round_name=round_name,
        pre_money_valuation_usd=args.get("pre_money_valuation_usd"),
        new_money_usd=args.get("new_money_usd"),
        target_option_pool_pct=args.get("target_option_pool_pct"),
        exit_valuations_usd=raw_exits,
        liquidation_preference_multiple=args.get("liquidation_preference_multiple"),
        participating_preferred=raw_part,
    )
    return _format_report_output(report, fmt, format_cap_table_markdown, _render_cap_table_terminal)


def tool_intercompany(args: dict[str, Any]) -> dict[str, Any]:
    """Consolidate multi-entity group financials under ASC 830 FX translation & ASC 810 intercompany eliminations."""
    from omni_one.packs.intercompany_consolidation import (
        consolidate_intercompany,
        format_intercompany_markdown,
    )
    from omni_one.sdk.renderers import _render_intercompany_terminal

    _validate_seed(args)
    fmt = _validate_format(args, "intercompany")
    demo_flag = _validate_demo_flag(args)
    group_name = _validate_str_field(args, "group_name", "Omni-One Holdings Inc.")
    reporting_currency = _validate_str_field(args, "reporting_currency", "USD", fallback_key="currency")
    period = _validate_str_field(args, "period", "2026-Q4")

    payload_obj: dict[str, Any] | None
    use_demo: bool
    if "consolidation_payload" in args and args["consolidation_payload"] is not None:
        payload_obj = _require_dict_arg(args, "consolidation_payload")
        use_demo = False
    elif "entities" in args and args["entities"] is not None:
        payload_obj = {
            k: args[k]
            for k in (
                "group_name",
                "reporting_currency",
                "period",
                "entities",
                "intercompany_pairs",
            )
            if k in args and args[k] is not None
        }
        use_demo = False
    elif demo_flag:
        payload_obj = None
        use_demo = True
    else:
        raise ValueError("Provide consolidation_payload or set demo=True.")

    report = consolidate_intercompany(
        payload_obj,
        demo=use_demo,
        group_name=group_name,
        reporting_currency=reporting_currency,
        period=period,
    )
    return _format_report_output(report, fmt, format_intercompany_markdown, _render_intercompany_terminal)


def tool_debt_covenants(args: dict[str, Any]) -> dict[str, Any]:
    """Audit multi-facility debt amortization, bank covenants, hidden RBF effective APR & SOFR rate shocks."""
    from omni_one.packs.debt_covenants import (
        audit_debt_covenants,
        format_debt_covenants_markdown,
    )
    from omni_one.sdk.renderers import _render_debt_covenants_terminal

    _validate_seed(args)
    fmt = _validate_format(args, "debt_covenants")
    demo_flag = _validate_demo_flag(args)
    shop_name = _validate_str_field(args, "shop_name", "our shop", fallback_key="shop")
    period = _validate_str_field(args, "period", "2026-Q4")

    raw_shock = args.get("sofr_shock_bps", 0)
    if isinstance(raw_shock, bool):
        raise ValueError("sofr_shock_bps must be an integer")
    if raw_shock is None:
        sofr_shock_bps = 0
    elif isinstance(raw_shock, int):
        sofr_shock_bps = raw_shock
    elif isinstance(raw_shock, float):
        if not math.isfinite(raw_shock) or not raw_shock.is_integer():
            raise ValueError(f"sofr_shock_bps must be an integer, got {raw_shock!r}")
        sofr_shock_bps = int(raw_shock)
    else:
        sofr_shock_bps = int(raw_shock)

    payload_obj: dict[str, Any] | None
    use_demo: bool
    if "debt_payload" in args and args["debt_payload"] is not None:
        payload_obj = _require_dict_arg(args, "debt_payload")
        use_demo = False
    elif "facilities" in args and args["facilities"] is not None:
        payload_obj = {
            k: args[k]
            for k in (
                "shop_name",
                "period",
                "financial_metrics",
                "metrics",
                "facilities",
                "covenants",
            )
            if k in args and args[k] is not None
        }
        use_demo = False
    elif demo_flag:
        payload_obj = None
        use_demo = True
    else:
        raise ValueError("Provide debt_payload or set demo=True.")

    report = audit_debt_covenants(
        payload_obj,
        demo=use_demo,
        shop_name=shop_name,
        period=period,
        sofr_shock_bps=sofr_shock_bps,
    )
    return _format_report_output(report, fmt, format_debt_covenants_markdown, _render_debt_covenants_terminal)


def tool_rev_rec(args: dict[str, Any]) -> dict[str, Any]:
    """Run ASC 606 multi-element revenue recognition, Hamilton SSP allocation & deferred revenue waterfall."""
    from omni_one.packs.rev_rec import (
        format_rev_rec_markdown,
        run_rev_rec_waterfall,
    )
    from omni_one.sdk.renderers import _render_rev_rec_terminal

    _validate_seed(args)
    fmt = _validate_format(args, "rev_rec")
    demo_flag = _validate_demo_flag(args)
    shop_name = _validate_str_field(args, "shop_name", "our shop", fallback_key="shop")
    report_period = _validate_str_field(args, "report_period", "2026-12", fallback_key="period")

    payload_obj: dict[str, Any] | None
    use_demo: bool
    if "rev_rec_payload" in args and args["rev_rec_payload"] is not None:
        payload_obj = _require_dict_arg(args, "rev_rec_payload")
        use_demo = False
    elif "contracts" in args and args["contracts"] is not None:
        payload_obj = {
            k: args[k]
            for k in (
                "shop_name",
                "report_period",
                "horizon_start",
                "horizon_end",
                "contracts",
            )
            if k in args and args[k] is not None
        }
        use_demo = False
    elif demo_flag:
        payload_obj = None
        use_demo = True
    else:
        raise ValueError("Provide rev_rec_payload or set demo=True.")

    report = run_rev_rec_waterfall(
        payload_obj,
        demo=use_demo,
        shop_name=shop_name,
        report_period=report_period,
    )
    return _format_report_output(report, fmt, format_rev_rec_markdown, _render_rev_rec_terminal)


def tool_treasury_sweep(args: dict[str, Any]) -> dict[str, Any]:
    """Optimize corporate treasury FDIC $250k per-charter sweep, T+0 liquidity floor & US T-Bill yield ladder."""
    from omni_one.packs.treasury_sweep import (
        format_treasury_sweep_markdown,
        optimize_treasury_sweep,
    )
    from omni_one.sdk.renderers import _render_treasury_sweep_terminal

    _validate_seed(args)
    fmt = _validate_format(args, "treasury_sweep")
    demo_flag = _validate_demo_flag(args)
    shop_name = _validate_str_field(args, "shop_name", "our shop", fallback_key="shop")
    as_of_date = _validate_str_field(args, "as_of_date", "2026-12-07")
    state_tax_rate_pct = _validate_opt_finite_float(args, "state_tax_rate_pct")
    federal_tax_rate_pct = _validate_opt_finite_float(args, "federal_tax_rate_pct")

    payload_obj: dict[str, Any] | None
    use_demo: bool
    if "treasury_payload" in args and args["treasury_payload"] is not None:
        payload_obj = _require_dict_arg(args, "treasury_payload")
        use_demo = False
    elif "accounts" in args and args["accounts"] is not None:
        payload_obj = {
            k: args[k]
            for k in (
                "shop_name",
                "as_of_date",
                "policy",
                "accounts",
                "destinations",
            )
            if k in args and args[k] is not None
        }
        use_demo = False
    elif demo_flag:
        payload_obj = None
        use_demo = True
    else:
        raise ValueError("Provide treasury_payload or set demo=True.")

    report = optimize_treasury_sweep(
        payload_obj,
        demo=use_demo,
        shop_name=shop_name,
        as_of_date=as_of_date,
        state_tax_rate_pct=state_tax_rate_pct,
        federal_tax_rate_pct=federal_tax_rate_pct,
    )
    return _format_report_output(report, fmt, format_treasury_sweep_markdown, _render_treasury_sweep_terminal)


def tool_inventory_costing(args: dict[str, Any]) -> dict[str, Any]:
    """Audit ASC 330 perpetual FIFO/LIFO/WAC inventory valuation, LIFO Reserve duality & LCNRV write-downs."""
    from omni_one.packs.inventory_costing import (
        audit_inventory_costing,
        format_inventory_costing_markdown,
    )
    from omni_one.sdk.renderers import _render_inventory_costing_terminal

    _validate_seed(args)
    fmt = _validate_format(args, "inventory_costing")
    demo_flag = _validate_demo_flag(args)
    shop_name = _validate_str_field(args, "shop_name", "our shop", fallback_key="shop")
    period = _validate_str_field(args, "period", "2026-Q4")
    reporting_method = _validate_str_field(args, "reporting_method", "FIFO", fallback_key="method")
    marginal_tax_rate_pct = _validate_opt_finite_float(
        args, "marginal_tax_rate_pct", fallback_key="tax_rate_pct"
    )

    payload_obj: dict[str, Any] | None
    use_demo: bool
    if "costing_payload" in args and args["costing_payload"] is not None:
        payload_obj = _require_dict_arg(args, "costing_payload")
        use_demo = False
    elif "skus" in args and args["skus"] is not None:
        payload_obj = {
            k: args[k]
            for k in (
                "shop_name",
                "period",
                "reporting_method",
                "marginal_tax_rate_pct",
                "skus",
            )
            if k in args and args[k] is not None
        }
        use_demo = False
    elif demo_flag:
        payload_obj = None
        use_demo = True
    else:
        raise ValueError("Provide costing_payload or set demo=True.")

    report = audit_inventory_costing(
        payload_obj,
        demo=use_demo,
        shop_name=shop_name,
        period=period,
        reporting_method=reporting_method,
        marginal_tax_rate_pct=marginal_tax_rate_pct,
    )
    return _format_report_output(report, fmt, format_inventory_costing_markdown, _render_inventory_costing_terminal)


def tool_tax_provision(args: dict[str, Any]) -> dict[str, Any]:
    """Compute ASC 740 corporate tax provision, Schedule M-1, IRC §41 R&D credit & IRC §6655 safe harbor."""
    from omni_one.packs.tax_provision import (
        compute_tax_provision,
        format_tax_provision_markdown,
    )
    from omni_one.sdk.renderers import _render_tax_provision_terminal

    _validate_seed(args)
    fmt = _validate_format(args, "tax_provision")
    demo_flag = _validate_demo_flag(args)
    shop_name = _validate_str_field(args, "shop_name", "our shop", fallback_key="shop")
    tax_year = _validate_opt_int(args, "tax_year", 2026)
    federal_rate_pct = _validate_opt_finite_float(args, "federal_rate_pct")
    state_rate_pct = _validate_opt_finite_float(args, "state_rate_pct")

    payload_obj: dict[str, Any] | None
    use_demo: bool
    if "tax_payload" in args and args["tax_payload"] is not None:
        payload_obj = _require_dict_arg(args, "tax_payload")
        use_demo = False
    elif any(
        k in args and args[k] is not None
        for k in (
            "pre_tax_book_income_usd",
            "pre_tax_book_income_cents",
            "book_income_usd",
            "book_income_cents",
        )
    ):
        payload_obj = {
            k: args[k]
            for k in (
                "shop_name",
                "tax_year",
                "pre_tax_book_income_usd",
                "pre_tax_book_income_cents",
                "book_income_usd",
                "book_income_cents",
                "federal_statutory_rate_pct",
                "federal_rate_pct",
                "blended_state_rate_pct",
                "state_rate_pct",
                "permanent_differences",
                "temporary_differences",
                "rd_credit",
                "estimated_payments",
                "valuation_allowance_pct",
                "valuation_allowance_usd",
                "valuation_allowance_cents",
            )
            if k in args and args[k] is not None
        }
        use_demo = False
    elif demo_flag:
        payload_obj = None
        use_demo = True
    else:
        raise ValueError("Provide tax_payload or set demo=True.")

    report = compute_tax_provision(
        payload_obj,
        demo=use_demo,
        shop_name=shop_name,
        tax_year=tax_year,
        federal_rate_pct=federal_rate_pct,
        state_rate_pct=state_rate_pct,
    )
    return _format_report_output(report, fmt, format_tax_provision_markdown, _render_tax_provision_terminal)


def tool_board_pack(args: dict[str, Any]) -> dict[str, Any]:
    """Orchestrate 8 canonical corporate-finance engines into a Merkle-of-Merkles Board Pack."""
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.board_pack import (
        format_board_pack_markdown,
        generate_board_pack,
        render_board_pack_html,
    )
    from omni_one.sdk.renderers import _render_board_pack_terminal

    _validate_seed(args)
    fmt = _validate_format(args, "board_pack", allowed=("json", "markdown", "terminal", "html"))
    demo_flag = _validate_demo_flag(args)
    company_name = _validate_str_field(args, "company_name", "Omni-One Holdings Inc.")
    quarter = _validate_str_field(args, "quarter", "2026-Q4")
    prepared_for = _validate_str_field(
        args, "prepared_for", "Board of Directors & Institutional Investors"
    )
    raw_include_html = _validate_opt_bool(args, "include_html")
    include_html = True if raw_include_html is None else raw_include_html

    payload_obj: dict[str, Any] | None
    use_demo: bool
    if "board_payload" in args and args["board_payload"] is not None:
        payload_obj = _require_dict_arg(args, "board_payload")
        use_demo = False
    elif "engine_inputs" in args and args["engine_inputs"] is not None:
        _require_dict_arg(args, "engine_inputs")
        payload_obj = {
            k: args[k]
            for k in ("company_name", "quarter", "prepared_for", "engine_inputs")
            if k in args and args[k] is not None
        }
        use_demo = False
    elif demo_flag:
        payload_obj = None
        use_demo = True
    else:
        raise ValueError("Provide board_payload or set demo=True.")

    report = generate_board_pack(
        payload_obj,
        demo=use_demo,
        company_name=company_name,
        quarter=quarter,
        prepared_for=prepared_for,
        include_html=include_html or (fmt == "html"),
    )

    out: dict[str, Any] = dict(report)
    raw_html_out = args.get("html_out")
    if raw_html_out:
        safe_out = _resolve_safe_out_path(str(raw_html_out), default_filename="board_pack.html")
        html_doc = str(report.get("rendered_html") or render_board_pack_html(report))
        written_path = atomic_write_text(safe_out, html_doc)
        raw_bytes = html_doc.encode("utf-8")
        out["html_out"] = written_path
        out["html_bytes"] = len(raw_bytes)
        out["html_sha256"] = hashlib.sha256(raw_bytes).hexdigest()

    if fmt == "json":
        return out
    if fmt == "markdown":
        rendered = str(report.get("rendered_markdown") or format_board_pack_markdown(report))
    elif fmt == "terminal":
        rendered = _render_board_pack_terminal(report)
    else:
        rendered = str(report.get("rendered_html") or render_board_pack_html(report))
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


def tool_lease_accounting(args: dict[str, Any]) -> dict[str, Any]:
    """Run deterministic FASB ASC 842 / IFRS 16 lease accounting, schedules, maturity footnote & CPA journal."""
    from omni_one.packs.lease_accounting import (
        audit_leases,
        format_lease_accounting_markdown,
    )
    from omni_one.sdk.renderers import _render_lease_accounting_terminal

    _validate_seed(args)
    fmt = _validate_format(args, "lease_accounting")
    demo_flag = _validate_demo_flag(args)
    shop_name = _validate_str_field(args, "shop_name", "our shop", fallback_key="shop")
    as_of_period = _validate_str_field(args, "as_of_period", "2026-12")
    report_month_index = _validate_opt_int(args, "report_month_index", 1)

    payload_obj: dict[str, Any] | None
    use_demo: bool
    if "lease_payload" in args and args["lease_payload"] is not None:
        payload_obj = _require_dict_arg(args, "lease_payload")
        use_demo = False
    elif "leases" in args and args["leases"] is not None:
        if not isinstance(args["leases"], list):
            raise ValueError("leases must be a list")
        payload_obj = {
            k: args[k]
            for k in ("shop_name", "as_of_period", "leases")
            if k in args and args[k] is not None
        }
        use_demo = False
    elif demo_flag:
        payload_obj = None
        use_demo = True
    else:
        raise ValueError("Provide lease_payload (or leases) or set demo=True.")

    report = audit_leases(
        payload_obj,
        demo=use_demo,
        shop_name=shop_name,
        as_of_period=as_of_period,
        report_month_index=report_month_index,
    )
    return _format_report_output(report, fmt, format_lease_accounting_markdown, _render_lease_accounting_terminal)


def tool_valuation(args: dict[str, Any]) -> dict[str, Any]:
    """Run deterministic 5-year CAPM/WACC DCF, 5x5 sensitivity matrix & Comps Football Field valuation."""
    from omni_one.packs.valuation_engine import (
        format_valuation_markdown,
        run_valuation,
    )
    from omni_one.sdk.renderers import _render_valuation_terminal

    _validate_seed(args)
    fmt = _validate_format(args, "valuation")
    demo_flag = _validate_demo_flag(args)
    company_name = _validate_str_field(args, "company_name", "Omni-One Holdings Inc.")
    valuation_date = _validate_str_field(args, "valuation_date", "2026-12-31")
    wacc_override_pct = _validate_opt_finite_float(args, "wacc_override_pct")
    terminal_growth_pct = _validate_opt_finite_float(args, "terminal_growth_pct")
    exit_ebitda_multiple = _validate_opt_finite_float(args, "exit_ebitda_multiple")

    payload_obj: dict[str, Any] | None
    use_demo: bool
    if "valuation_payload" in args and args["valuation_payload"] is not None:
        payload_obj = _require_dict_arg(args, "valuation_payload")
        use_demo = False
    elif "projections" in args and args["projections"] is not None:
        if not isinstance(args["projections"], list):
            raise ValueError("projections must be a list")
        payload_obj = {
            k: args[k]
            for k in (
                "company_name",
                "shop_name",
                "valuation_date",
                "ltm_revenue_usd",
                "ltm_revenue_cents",
                "ltm_ebitda_usd",
                "ltm_ebitda_cents",
                "ltm_sde_usd",
                "ltm_sde_cents",
                "ltm_metrics",
                "projections",
                "wacc_inputs",
                "terminal_value_inputs",
                "ev_bridge",
                "comps_benchmarks",
            )
            if k in args and args[k] is not None
        }
        use_demo = False
    elif demo_flag:
        payload_obj = None
        use_demo = True
    else:
        raise ValueError("Provide valuation_payload (or projections) or set demo=True.")

    report = run_valuation(
        payload_obj,
        demo=use_demo,
        company_name=company_name,
        valuation_date=valuation_date,
        wacc_override_pct=wacc_override_pct,
        terminal_growth_pct=terminal_growth_pct,
        exit_ebitda_multiple=exit_ebitda_multiple,
    )
    return _format_report_output(report, fmt, format_valuation_markdown, _render_valuation_terminal)


INSTITUTIONAL_TOOLS: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "cap_table": tool_cap_table,
    "intercompany": tool_intercompany,
    "debt_covenants": tool_debt_covenants,
    "rev_rec": tool_rev_rec,
    "treasury_sweep": tool_treasury_sweep,
    "inventory_costing": tool_inventory_costing,
    "tax_provision": tool_tax_provision,
    "board_pack": tool_board_pack,
    "lease_accounting": tool_lease_accounting,
    "valuation": tool_valuation,
}

INSTITUTIONAL_TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "cap_table": {
        "description": "Simulate a priced equity financing round with coupled YC Post-Money SAFEs, convertible notes (exact simple accrued interest), pre-closing option-pool shuffle, and iterative rational Nash convert-vs-preference liquidation waterfalls (captable-1.0), asserting exact integer share conservation (share_conservation_verified), Hamilton 10000 bps ownership conservation (ownership_conservation_verified), 0c exit proceeds conservation across all exit scenarios (exit_conservation_verified), and an RFC-6962 SHA-256 cap_table_merkle_root.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "cap_table_payload": {
                    "type": "object",
                    "description": "Optional structured cap table payload dict ({shop_name?, round_name?, pre_round_holders: [...], safes?: [...], convertible_notes?: [...], round_terms: {...}, new_investors?: [...], exit_valuations_usd?: [...]})",
                },
                "shop_name": {"type": "string", "default": "our shop"},
                "round_name": {"type": "string", "default": "Series A"},
                "pre_money_valuation_usd": {
                    "type": "number",
                    "description": "Optional override for pre-money valuation in USD (> 0)",
                },
                "new_money_usd": {
                    "type": "number",
                    "description": "Optional override for new priced-round investment in USD (>= 0)",
                },
                "target_option_pool_pct": {
                    "type": "number",
                    "description": "Optional override for target post-closing unallocated option pool percentage (0 <= pct < 100)",
                },
                "exit_valuations_usd": {
                    "type": "array",
                    "items": {"type": "number"},
                    "description": "Optional list of exit valuations in USD (>= 0) for liquidation waterfall simulation",
                },
                "liquidation_preference_multiple": {
                    "type": "number",
                    "description": "Optional override for liquidation preference multiple (>= 0, e.g. 1.0 or 2.0)",
                },
                "participating_preferred": {
                    "type": "boolean",
                    "description": "Optional override enabling participating preferred (double-dip) liquidation preference",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "intercompany": {
        "description": "Consolidate multi-entity holding-group financials under ASC 830 Current Rate Method FX translation (avg IS, closing BS A/L, historical equity + exact CTA plug without masking locally unbalanced entities) and balanced ASC 810 double-entry intercompany eliminations (sales, royalties, unrealized inventory profit on both IS & BS, AR/AP, loans, and transparent 1190 suspense mismatch isolation), asserting 5-way 0c conservation (all_entities_balanced, eliminations_balanced, consolidated_balanced, consolidation_conservation_verified, cta_conservation_verified) and an RFC-6962 SHA-256 consolidation_merkle_root.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "consolidation_payload": {
                    "type": "object",
                    "description": "Optional structured multi-entity consolidation payload dict ({group_name?, reporting_currency?, period?, entities: [...], intercompany_pairs?: [...]})",
                },
                "group_name": {"type": "string", "default": "Omni-One Holdings Inc."},
                "reporting_currency": {"type": "string", "default": "USD"},
                "period": {"type": "string", "default": "2026-Q4"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "debt_covenants": {
        "description": "Audit multi-facility corporate debt schedules (TERM_LOAN, REVOLVER, RBF, EQUIPMENT_LEASE), bank credit-agreement covenants (DSCR, FCCR, LEVERAGE_RATIO, MIN_LIQUIDITY, CURRENT_RATIO) with exact dollar EBITDA cushion, hidden RBF factor-fee effective APR/EAR, and +0/+100/+200/+300 bps SOFR interest-rate stress ladders (debt-1.0), asserting penny-exact 0c amortization payoff (amortization_conservation_verified), exact debt-service conservation (debt_service_conservation_verified), balanced monthly CPA debt-service journal (journal_balanced), and an RFC-6962 SHA-256 debt_merkle_root.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "debt_payload": {
                    "type": "object",
                    "description": "Optional structured debt & covenants payload dict ({shop_name?, period?, financial_metrics: {...}, facilities: [...], covenants?: [...]})",
                },
                "shop_name": {"type": "string", "default": "our shop"},
                "period": {"type": "string", "default": "2026-Q4"},
                "sofr_shock_bps": {
                    "type": "integer",
                    "default": 0,
                    "description": "SOFR rate shock in basis points applied to floating-rate facilities (e.g. 0, 100, 200, 300)",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "rev_rec": {
        "description": "Run deterministic ASC 606 multi-element revenue recognition and deferred revenue waterfalls (revrec-1.0) with Step 4 Hamilton Largest-Remainder Standalone Selling Price (SSP) allocation, exact 0c POINT_IN_TIME / MILESTONE / RATABLE_MONTHLY / GIFT_CARD_BREAKAGE schedules, monthly Beg + Bill - CM - Rec == End rollforward conservation, Short-Term (<=12m) vs Long-Term (>12m) balance sheet liability split, balanced CPA ASC 606 journal entries, 5-way 0c conservation proofs (ssp_conservation_verified, recognition_conservation_verified, rollforward_conservation_verified, liability_split_verified, journal_balanced), and an RFC-6962 SHA-256 revrec_merkle_root.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "rev_rec_payload": {
                    "type": "object",
                    "description": "Optional structured ASC 606 rev-rec payload dict ({shop_name?, report_period?, horizon_start?, horizon_end?, contracts: [...]})",
                },
                "shop_name": {"type": "string", "default": "our shop"},
                "report_period": {
                    "type": "string",
                    "default": "2026-12",
                    "description": "Reporting month in YYYY-MM format (default '2026-12')",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "treasury_sweep": {
        "description": "Optimize multi-bank corporate cash FDIC $250k per-charter sweeps, T+0 operating liquidity floors, 31 U.S.C. § 3124 state-tax-exempt US Treasury Tax-Equivalent Yield (TEY), and 31 CFR Part 356 Appendix B ACT/360 US T-Bill yield ladders (treasury-1.0), asserting 5-way 0c conservation proofs (sweep_conservation_verified, transfer_conservation_verified, fdic_compliance_verified, liquidity_floor_verified, journal_balanced), balanced CPA treasury transfer GL entries, and an RFC-6962 SHA-256 treasury_merkle_root.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "treasury_payload": {
                    "type": "object",
                    "description": "Optional structured treasury payload dict ({shop_name?, as_of_date?, policy?: {...}, accounts: [...], destinations?: [...]})",
                },
                "shop_name": {"type": "string", "default": "our shop"},
                "as_of_date": {
                    "type": "string",
                    "default": "2026-12-07",
                    "description": "Valuation and transfer settlement date in YYYY-MM-DD format (default '2026-12-07')",
                },
                "state_tax_rate_pct": {
                    "type": "number",
                    "description": "Optional marginal state/local income tax rate override in percent (0-50) for US Treasury state-tax-exemption TEY math",
                },
                "federal_tax_rate_pct": {
                    "type": "number",
                    "description": "Optional marginal federal income tax rate override in percent (0-60)",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "inventory_costing": {
        "description": "Audit ASC 330 perpetual inventory valuation and COGS cost-flow simultaneously across FIFO, LIFO, and Moving Weighted-Average Cost (WEIGHTED_AVERAGE) with ASC 330-10-35 Lower of Cost or Net Realizable Value (LCNRV) write-down testing and LIFO Reserve tax-shield disclosure (invcost-1.0), asserting 5-way 0c conservation proofs (gafs_conservation_verified, unit_conservation_verified, lifo_reserve_verified, lcnrv_conservation_verified, journal_balanced), balanced CPA inventory GL entries, and an RFC-6962 SHA-256 invcost_merkle_root.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "costing_payload": {
                    "type": "object",
                    "description": "Optional structured ASC 330 inventory costing payload dict ({shop_name?, period?, reporting_method?, marginal_tax_rate_pct?, skus: [...]})",
                },
                "shop_name": {"type": "string", "default": "our shop"},
                "period": {
                    "type": "string",
                    "default": "2026-Q4",
                    "description": "Reporting period label (default '2026-Q4')",
                },
                "reporting_method": {
                    "type": "string",
                    "enum": ["FIFO", "LIFO", "WEIGHTED_AVERAGE"],
                    "default": "FIFO",
                    "description": "Active reporting cost-flow method (all 3 methods are always evaluated side-by-side)",
                },
                "marginal_tax_rate_pct": {
                    "type": "number",
                    "description": "Optional marginal tax rate override in percent (0-100) for LIFO Reserve tax-shield computation",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "tax_provision": {
        "description": "Compute ASC 740 corporate income tax provision, Schedule M-1 book-to-tax reconciliation, IRC §164 state tax deductibility (combined enacted rate), DTA/DTL & valuation allowance, ASC 740-10-50-12 ETR reconciliation bridge, IRC §41 Alternative Simplified R&D Credit (14%/6% ASC & $500k QSB payroll-tax offset cap), and IRC §6655 Hamilton Largest-Remainder quarterly safe-harbor schedule (taxprov-1.0), asserting 5-way 0c proofs (m1_bridge_verified, provision_conservation_verified, etr_reconciliation_verified, quarterly_schedule_verified, journal_balanced), balanced CPA ASC 740 journal entries, and an RFC-6962 SHA-256 taxprov_merkle_root.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "tax_payload": {
                    "type": "object",
                    "description": "Optional structured ASC 740 tax provision payload dict ({shop_name?, tax_year?, pre_tax_book_income_usd, federal_statutory_rate_pct?, blended_state_rate_pct?, permanent_differences?, temporary_differences?, rd_credit?, estimated_payments?, valuation_allowance_pct?})",
                },
                "pre_tax_book_income_usd": {
                    "type": "number",
                    "description": "Optional top-level GAAP pre-tax book income in USD (shorthand; automatically enforces demo=False)",
                },
                "shop_name": {"type": "string", "default": "our shop"},
                "tax_year": {
                    "type": "integer",
                    "default": 2026,
                    "description": "Corporate tax year (1900-2999, default 2026)",
                },
                "federal_rate_pct": {
                    "type": "number",
                    "description": "Optional federal statutory corporate income tax rate override in percent (0-100, default 21.0)",
                },
                "state_rate_pct": {
                    "type": "number",
                    "description": "Optional blended state/local corporate income tax rate override in percent (0-100)",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "board_pack": {
        "description": "Orchestrate 8 canonical deterministic Omni-One corporate-finance engines live (GAAP 3-Statements, Recurring Revenue Subscriptions, Cash Runway, Cap Table, Debt Covenants, Corporate Treasury FDIC Sweep, ASC 606 RevRec, Multi-Entity ASC 830 Intercompany Consolidation) into a cryptographically sealed Board Pack & Governance Packet (boardpack-1.0), computing a transparent 100-point Board Readiness rubric & grade, ranked dollar-quantified board resolutions with verbatim citations, a depth-3 RFC-6962 Merkle-of-Merkles provenance chain with O(log 8) inclusion proofs (board_pack_merkle_root), and an optional zero-CDN strict-CSP printable HTML executive packet.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "board_payload": {
                    "type": "object",
                    "description": "Optional structured Board Pack payload dict ({company_name?, quarter?, prepared_for?, engine_inputs?: {...}})",
                },
                "engine_inputs": {
                    "type": "object",
                    "description": "Optional per-pillar engine override map shorthand (automatically enforces demo=False)",
                },
                "company_name": {"type": "string", "default": "Omni-One Holdings Inc."},
                "quarter": {
                    "type": "string",
                    "default": "2026-Q4",
                    "description": "Board reporting quarter label (default '2026-Q4')",
                },
                "prepared_for": {
                    "type": "string",
                    "default": "Board of Directors & Institutional Investors",
                    "description": "Board packet recipient header",
                },
                "include_html": {
                    "type": "boolean",
                    "default": True,
                    "description": "Attach zero-CDN strict-CSP printable HTML executive packet in rendered_html (default true)",
                },
                "html_out": {
                    "type": "string",
                    "description": "Optional output HTML file path inside allowed roots to write board_pack.html",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal", "html"],
                    "default": "json",
                },
            },
        },
    },
    "lease_accounting": {
        "description": "Audit operating and finance lease portfolios under FASB ASC 842 / IFRS 16 (lease842-1.0), computing exact integer-cent present-value Lease Liabilities, Right-of-Use (ROU) Assets, free-rent abatement accretion and annual rent escalations with exact Hamilton straight-line operating lease cost conservation, ASC 842-20-50-6 undiscounted maturity footnotes with PV tie-out, Short-Term (<=12m) vs Long-Term (>12m) balance-sheet split, and balanced CPA ASC 842 journal entries, asserting 6 exact 0c proofs (liability_conservation_verified, rou_conservation_verified, straight_line_verified, maturity_tieout_verified, liability_split_verified, journal_balanced) and an RFC-6962 SHA-256 lease842_merkle_root.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "lease_payload": {
                    "type": "object",
                    "description": "Optional structured ASC 842 lease portfolio payload dict ({shop_name?, as_of_period?, leases: [...]}); automatically enforces demo=False",
                },
                "leases": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional top-level list of lease contract dicts shorthand (automatically enforces demo=False)",
                },
                "shop_name": {"type": "string", "default": "our shop"},
                "as_of_period": {
                    "type": "string",
                    "default": "2026-12",
                    "description": "Reporting period label (default '2026-12')",
                },
                "report_month_index": {
                    "type": "integer",
                    "default": 1,
                    "description": "1-indexed active lease month for period expense, journal & ending balance-sheet snapshot (default 1)",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "valuation": {
        "description": "Run an institutional 5-year CAPM/WACC Discounted Cash Flow (DCF) and Comparable Company Valuation Engine (valuation-1.0), deriving CAPM Cost of Equity and after-tax WACC, exact 0c 5-year Unlevered Free Cash Flow (UFCF) waterfalls, dual-method Terminal Value (Gordon Growth & Exit EBITDA Multiple), exact Enterprise-to-Equity Value bridge & implied share price, Rule-of-40 diagnostics, a strictly monotonic 5x5 WACC x Terminal Growth sensitivity matrix, and a 5-method Valuation Football Field, asserting 4 institutional proofs (ufcf_conservation_verified, dcf_conservation_verified, ev_bridge_verified, sensitivity_monotonicity_verified) and an RFC-6962 SHA-256 valuation_merkle_root.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "valuation_payload": {
                    "type": "object",
                    "description": "Optional structured M&A / DCF valuation payload dict ({company_name?, valuation_date?, ltm_revenue_usd, ltm_ebitda_usd, ltm_sde_usd?, projections: [...], wacc_inputs?: {...}, terminal_value_inputs?: {...}, ev_bridge?: {...}, comps_benchmarks?: {...}}); automatically enforces demo=False",
                },
                "projections": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional top-level explicit forecast year list shorthand (automatically enforces demo=False)",
                },
                "company_name": {"type": "string", "default": "Omni-One Holdings Inc."},
                "valuation_date": {
                    "type": "string",
                    "default": "2026-12-31",
                    "description": "ISO YYYY-MM-DD valuation date (default '2026-12-31')",
                },
                "wacc_override_pct": {
                    "type": "number",
                    "description": "Optional explicit WACC override in percent (0 < wacc <= 100, strictly > terminal_growth_pct)",
                },
                "terminal_growth_pct": {
                    "type": "number",
                    "description": "Optional Gordon Growth perpetuity rate override in percent (>= 0, strictly < WACC)",
                },
                "exit_ebitda_multiple": {
                    "type": "number",
                    "description": "Optional Year-5 Exit EBITDA multiple override (e.g. 9.0)",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
}

__all__ = [
    "INSTITUTIONAL_TOOLS",
    "INSTITUTIONAL_TOOL_SCHEMAS",
    "tool_board_pack",
    "tool_cap_table",
    "tool_debt_covenants",
    "tool_intercompany",
    "tool_inventory_costing",
    "tool_lease_accounting",
    "tool_rev_rec",
    "tool_tax_provision",
    "tool_treasury_sweep",
    "tool_valuation",
]
