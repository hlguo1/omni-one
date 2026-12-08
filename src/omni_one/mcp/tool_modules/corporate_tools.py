"""Corporate finance, treasury, tax & accounting MCP tools (portfolio, cash-runway, tax-season, CFO brief, subscriptions, nexus, payouts, chargebacks, 3-statements, AR aging, budget variance, payroll)."""
from __future__ import annotations

import hashlib
from collections.abc import Callable
from typing import Any

from omni_one.mcp.common import _load_or_build_close_and_proof, _resolve_safe_out_path
from omni_one.mcp.tool_modules.common import (
    _SUPPORTED_CURRENCY_CODES,
    _SUPPORTED_SUPPLIER_TERMS,
)


def tool_portfolio_consolidate(args: dict[str, Any]) -> dict[str, Any]:
    """Consolidate multi-shop, multi-currency daily closes with RFC-6962 Merkle roll-up & verification."""
    from omni_one.packs.portfolio_consolidator import (
        consolidate_portfolio,
        make_demo_portfolio,
        render_portfolio_markdown,
        render_portfolio_terminal,
        verify_portfolio_rollup,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    base_currency = str(args.get("base_currency") or "USD")
    rates = args.get("rates")
    if rates is not None and not isinstance(rates, dict):
        raise ValueError("rates must be a dict mapping currency codes to rates")

    intercompany_eliminations = args.get("intercompany_eliminations")
    include_ledger = bool(args.get("include_ledger", True))
    portfolio_name = str(args.get("portfolio_name") or "Consolidated Portfolio")

    shops: list[dict[str, Any]]
    if "shops" in args and args["shops"] is not None:
        raw_shops = args["shops"]
        if not isinstance(raw_shops, list):
            raise ValueError("shops must be a list of shop entry dicts.")
        shops = raw_shops
    elif args.get("demo", True):
        shops = make_demo_portfolio(seed=seed)
    else:
        raise ValueError("Provide shops list or set demo=True.")

    report = consolidate_portfolio(
        shops,
        base_currency=base_currency,
        rates=rates,
        intercompany_eliminations=intercompany_eliminations,
        include_ledger=include_ledger,
        portfolio_name=portfolio_name,
    )
    out: dict[str, Any] = dict(report)
    out["verification"] = verify_portfolio_rollup(report)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return out
    if fmt == "markdown":
        out["format"] = fmt
        out["content"] = render_portfolio_markdown(report)
        return out
    if fmt == "terminal":
        out["format"] = fmt
        out["content"] = render_portfolio_terminal(report)
        return out
    raise ValueError(f"Unsupported portfolio_consolidate format {fmt!r}. Use json|markdown|terminal.")

def tool_cash_runway(args: dict[str, Any]) -> dict[str, Any]:
    """Simulate working-capital cash runway, payout lags, safe owner draw, and supplier payment-terms what-if lift."""
    from omni_one.packs.cash_runway import (
        make_demo_runway_scenario,
        render_runway_markdown,
        render_runway_terminal,
        simulate_cash_runway,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    shop_override = str(args["shop"]).strip() if args.get("shop") else None
    is_demo_scenario = False
    scenario: dict[str, Any] = {}

    if "close" in args and args["close"] is not None:
        raw_close = args["close"]
        if not isinstance(raw_close, dict):
            raise ValueError("close must be a dict")
        close_obj = raw_close
    elif args.get("folder") or args.get("close_dir"):
        close_obj, _ = _load_or_build_close_and_proof(args)
    elif args.get("demo", True):
        scenario = make_demo_runway_scenario(seed=seed, shop=shop_override or "our shop")
        close_obj = scenario["close"]
        is_demo_scenario = True
    else:
        raise ValueError("Provide close, close_dir, folder, or set demo=True.")

    opening_cash_usd = (
        args["opening_cash_usd"]
        if args.get("opening_cash_usd") is not None
        else (scenario["opening_cash_usd"] if is_demo_scenario else 2500.0)
    )
    horizon_days = args["horizon_days"] if args.get("horizon_days") is not None else 30
    payout_lag_days = (
        args["payout_lag_days"]
        if args.get("payout_lag_days") is not None
        else (scenario["payout_lag_days"] if is_demo_scenario else 2)
    )
    supplier_terms = (
        args["supplier_terms"] if args.get("supplier_terms") is not None else "NET0"
    )
    fixed_bills = (
        args["fixed_bills"]
        if args.get("fixed_bills") is not None
        else (scenario["fixed_bills"] if is_demo_scenario else None)
    )
    tax_reserve = args.get("tax_reserve")
    quarterly_tax_day = args.get("quarterly_tax_day", 15)
    safety_buffer_usd = (
        args["safety_buffer_usd"] if args.get("safety_buffer_usd") is not None else 500.0
    )

    report = simulate_cash_runway(
        close_obj,
        opening_cash_usd=opening_cash_usd,
        horizon_days=horizon_days,
        payout_lag_days=payout_lag_days,
        supplier_terms=supplier_terms,
        fixed_bills=fixed_bills,
        tax_reserve=tax_reserve,
        quarterly_tax_day=quarterly_tax_day,
        safety_buffer_usd=safety_buffer_usd,
        shop=shop_override,
    )

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return report
    if fmt == "markdown":
        out = dict(report)
        out["format"] = fmt
        out["content"] = render_runway_markdown(report)
        return out
    if fmt == "terminal":
        out = dict(report)
        out["format"] = fmt
        out["content"] = render_runway_terminal(report)
        return out
    raise ValueError(f"Unsupported cash_runway format {fmt!r}. Use json|markdown|terminal.")

def tool_tax_season(args: dict[str, Any]) -> dict[str, Any]:
    """Reconcile Form 1099-K Box 1a to IRS Schedule C (Lines 1-31), SE/income taxes, and 4-quarter 1040-ES vouchers."""
    from omni_one.packs.tax_season import (
        make_demo_tax_season_inputs,
        reconcile_1099k_schedule_c,
        render_tax_season_markdown,
        render_tax_season_terminal,
        schedule_c_to_csv,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    shop = str(args.get("shop") or "our shop")
    is_demo = False
    demo_inputs: dict[str, Any] = {}
    closes_data: list[dict[str, Any]] | dict[str, Any]

    if "closes" in args and args["closes"] is not None:
        raw_closes = args["closes"]
        if not isinstance(raw_closes, list) or not all(isinstance(item, dict) for item in raw_closes):
            raise ValueError("closes must be a list of close dicts")
        closes_data = raw_closes
    elif "close" in args and args["close"] is not None:
        raw_close = args["close"]
        if not isinstance(raw_close, dict):
            raise ValueError("close must be a dict")
        closes_data = raw_close
    elif args.get("folder") or args.get("close_dir"):
        close_obj, _ = _load_or_build_close_and_proof(args)
        closes_data = close_obj
    elif args.get("demo", True):
        demo_inputs = make_demo_tax_season_inputs(seed=seed, shop=shop)
        closes_data = demo_inputs["closes"]
        is_demo = True
    else:
        raise ValueError("Provide closes, close, close_dir, folder, or set demo=True.")

    form_1099k_gross_usd = (
        args["form_1099k_gross_usd"]
        if args.get("form_1099k_gross_usd") is not None
        else (demo_inputs["form_1099k_gross_usd"] if is_demo else None)
    )
    tax_year = (
        args["tax_year"]
        if args.get("tax_year") is not None
        else (demo_inputs["tax_year"] if is_demo else 2026)
    )
    sales_tax_passthrough_usd = (
        args["sales_tax_passthrough_usd"]
        if args.get("sales_tax_passthrough_usd") is not None
        else (demo_inputs["sales_tax_passthrough_usd"] if is_demo else 0.0)
    )
    returns_allowances_usd = (
        args["returns_allowances_usd"]
        if args.get("returns_allowances_usd") is not None
        else (demo_inputs["returns_allowances_usd"] if is_demo else 0.0)
    )
    other_deductions = (
        args["other_deductions"]
        if args.get("other_deductions") is not None
        else (demo_inputs["other_deductions"] if is_demo else None)
    )
    home_office_usd = (
        args["home_office_usd"]
        if args.get("home_office_usd") is not None
        else (demo_inputs["home_office_usd"] if is_demo else 0.0)
    )
    federal_marginal_pct = (
        args["federal_marginal_pct"]
        if args.get("federal_marginal_pct") is not None
        else (demo_inputs["federal_marginal_pct"] if is_demo else 22.0)
    )
    state_tax_pct = (
        args["state_tax_pct"]
        if args.get("state_tax_pct") is not None
        else (demo_inputs["state_tax_pct"] if is_demo else 5.0)
    )
    tax_vault_balance_usd = (
        args["tax_vault_balance_usd"]
        if args.get("tax_vault_balance_usd") is not None
        else (demo_inputs["tax_vault_balance_usd"] if is_demo else 0.0)
    )

    report = reconcile_1099k_schedule_c(
        closes_data,
        form_1099k_gross_usd=form_1099k_gross_usd,
        tax_year=tax_year,
        sales_tax_passthrough_usd=sales_tax_passthrough_usd,
        returns_allowances_usd=returns_allowances_usd,
        other_deductions=other_deductions,
        home_office_usd=home_office_usd,
        federal_marginal_pct=federal_marginal_pct,
        state_tax_pct=state_tax_pct,
        tax_vault_balance_usd=tax_vault_balance_usd,
        shop=shop,
    )

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt == "json":
        return report
    if fmt == "markdown":
        out = dict(report)
        rendered = render_tax_season_markdown(report)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    if fmt == "terminal":
        out = dict(report)
        rendered = render_tax_season_terminal(report)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    if fmt == "csv":
        out = dict(report)
        csv_text = schedule_c_to_csv(report)
        out["format"] = fmt
        out["content"] = csv_text
        out["schedule_c_csv"] = csv_text
        return out
    raise ValueError(f"Unsupported tax_season format {fmt!r}. Use json|markdown|terminal|csv.")

def tool_cfo_brief(args: dict[str, Any]) -> dict[str, Any]:
    """Orchestrate 10 deterministic engines into a Merkle-sealed Autonomous CFO Decision Brief."""
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.cfo_orchestrator import (
        build_cfo_brief,
        render_cfo_brief_html,
        render_cfo_brief_markdown,
        render_cfo_brief_terminal,
        verify_cfo_brief,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal", "html"}:
        raise ValueError(f"Unsupported cfo_brief format {fmt!r}. Use json|markdown|terminal|html.")

    shop = str(args.get("shop") or "our shop")
    opening_cash_usd = (
        args["opening_cash_usd"] if args.get("opening_cash_usd") is not None else 850.0
    )
    income_tax_rate_pct = (
        args["income_tax_rate_pct"] if args.get("income_tax_rate_pct") is not None else 25.0
    )
    include_html = bool(args.get("include_html", False))
    verify_flag = True if args.get("verify") is None else bool(args.get("verify"))

    raw_proof = args.get("proof")
    if raw_proof is not None and not isinstance(raw_proof, dict):
        raise ValueError("proof must be a dict")

    close_obj: dict[str, Any] | None = None
    proof_obj: dict[str, Any] | None = raw_proof
    use_demo = bool(args.get("demo", True))

    if "close" in args and args["close"] is not None:
        raw_close = args["close"]
        if not isinstance(raw_close, dict):
            raise ValueError("close must be a dict")
        close_obj = raw_close
        use_demo = False
    elif args.get("folder") or args.get("close_dir"):
        close_obj, loaded_proof = _load_or_build_close_and_proof(args)
        if proof_obj is None:
            proof_obj = loaded_proof
        use_demo = False

    brief = build_cfo_brief(
        close=close_obj,
        proof=proof_obj,
        demo=use_demo,
        seed=seed,
        shop=shop,
        opening_cash_usd=opening_cash_usd,
        income_tax_rate_pct=income_tax_rate_pct,
        include_html=include_html,
    )

    out: dict[str, Any] = dict(brief)
    if verify_flag:
        out["verification"] = verify_cfo_brief(brief)

    raw_html_out = args.get("html_out")
    if raw_html_out:
        safe_out = _resolve_safe_out_path(str(raw_html_out), default_filename="cfo_brief.html")
        html_doc = str(brief.get("html_brief") or render_cfo_brief_html(brief))
        written_path = atomic_write_text(safe_out, html_doc)
        raw_bytes = html_doc.encode("utf-8")
        out["html_out"] = written_path
        out["html_bytes"] = len(raw_bytes)
        out["html_sha256"] = hashlib.sha256(raw_bytes).hexdigest()

    if fmt == "json":
        return out
    if fmt == "markdown":
        rendered = render_cfo_brief_markdown(brief)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    if fmt == "terminal":
        rendered = render_cfo_brief_terminal(brief)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    rendered_html = str(brief.get("html_brief") or render_cfo_brief_html(brief))
    out["format"] = fmt
    out["content"] = rendered_html
    out["rendered"] = rendered_html
    out["html_brief"] = rendered_html
    return out

def tool_subscriptions(args: dict[str, Any]) -> dict[str, Any]:
    """Analyze recurring revenue MRR/ARR waterfall, NRR/GRR, Quick Ratio, implied LTV & dunning recovery."""
    from omni_one.packs.subscription_metrics import (
        analyze_subscriptions,
        make_demo_subscription_ledger,
        render_subscriptions_markdown,
        render_subscriptions_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported subscriptions format {fmt!r}. Use json|markdown|terminal.")

    shop = str(args.get("shop") or "our shop")
    period_label = str(args.get("period_label") or "2026-11")
    gross_margin_pct = (
        args["gross_margin_pct"] if args.get("gross_margin_pct") is not None else 65.0
    )

    records_data: list[dict[str, Any]] | dict[str, Any]
    if "records" in args and args["records"] is not None:
        raw_records = args["records"]
        if isinstance(raw_records, list):
            if not all(isinstance(item, dict) for item in raw_records):
                raise ValueError("records must be a list of subscription dicts")
            records_data = raw_records
        elif isinstance(raw_records, dict):
            records_data = raw_records
        else:
            raise ValueError("records must be a list of subscription dicts or a wrapper dict")
    elif "subscriptions" in args and args["subscriptions"] is not None:
        raw_subs = args["subscriptions"]
        if isinstance(raw_subs, list):
            if not all(isinstance(item, dict) for item in raw_subs):
                raise ValueError("subscriptions must be a list of subscription dicts")
            records_data = raw_subs
        elif isinstance(raw_subs, dict):
            records_data = raw_subs
        else:
            raise ValueError("subscriptions must be a list of subscription dicts or a wrapper dict")
    elif args.get("demo", True):
        records_data = make_demo_subscription_ledger(seed=seed, shop=shop)
    else:
        raise ValueError("Provide records or set demo=True.")

    report = analyze_subscriptions(
        records_data,
        gross_margin_pct=gross_margin_pct,
        period_label=period_label,
        shop=shop,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        render_subscriptions_markdown(report)
        if fmt == "markdown"
        else render_subscriptions_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out

def tool_nexus(args: dict[str, Any]) -> dict[str, Any]:
    """Audit trailing-12-month US multi-state orders across all 51 jurisdictions for Wayfair economic sales-tax nexus."""
    from omni_one.packs.nexus_monitor import (
        audit_economic_nexus,
        make_demo_nexus_orders,
        render_nexus_markdown,
        render_nexus_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported nexus format {fmt!r}. Use json|markdown|terminal.")

    shop = str(args.get("shop") or "our shop")
    registered_states = args.get("registered_states")
    approaching_pct = args["approaching_pct"] if args.get("approaching_pct") is not None else 80.0

    orders_data: list[dict[str, Any]] | dict[str, Any]
    if "orders" in args and args["orders"] is not None:
        raw_orders = args["orders"]
        if isinstance(raw_orders, list):
            if not all(isinstance(item, dict) for item in raw_orders):
                raise ValueError("orders must be a list of order dicts")
            orders_data = raw_orders
        elif isinstance(raw_orders, dict):
            orders_data = raw_orders
        else:
            raise ValueError("orders must be a list of order dicts or a wrapper dict")
    elif "state_sales" in args and args["state_sales"] is not None:
        raw_ss = args["state_sales"]
        if not isinstance(raw_ss, dict):
            raise ValueError("state_sales must be a dict mapping state codes to sales dicts or numbers")
        normalized_states: dict[str, dict[str, Any]] = {}
        for st_key, st_val in raw_ss.items():
            if isinstance(st_val, dict):
                normalized_states[str(st_key)] = dict(st_val)
            else:
                normalized_states[str(st_key)] = {"gross_sales_usd": st_val}
        orders_data = {"states": normalized_states}
    elif args.get("demo", True):
        orders_data = make_demo_nexus_orders(seed=seed, shop=shop)
    else:
        raise ValueError("Provide orders or set demo=True.")

    report = audit_economic_nexus(
        orders_data,
        registered_states=registered_states,
        approaching_pct=approaching_pct,
        shop=shop,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = render_nexus_markdown(report) if fmt == "markdown" else render_nexus_terminal(report)
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out

def tool_payouts(args: dict[str, Any]) -> dict[str, Any]:
    """Reconcile multi-processor settlement batches against bank deposits to the exact penny."""
    from omni_one.packs.payout_reconciler import (
        make_demo_payout_dataset,
        reconcile_payouts,
        render_payouts_markdown,
        render_payouts_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported payouts format {fmt!r}. Use json|markdown|terminal.")

    shop = str(args.get("shop") or "our shop")

    has_deposits = False
    deposits_data: list[dict[str, Any]] | None = None
    for dep_key in ("bank_deposits", "deposits"):
        if dep_key in args and args[dep_key] is not None:
            raw_deps = args[dep_key]
            if not isinstance(raw_deps, list) or not all(isinstance(it, dict) for it in raw_deps):
                raise ValueError(f"{dep_key} must be a list of bank deposit dicts")
            deposits_data = raw_deps
            has_deposits = True
            break

    batches_data: list[dict[str, Any]] | dict[str, Any]
    batch_key_found: str | None = None
    for b_key in ("batches", "payouts", "settlements"):
        if b_key in args and args[b_key] is not None:
            batch_key_found = b_key
            break

    if batch_key_found is not None:
        raw_batches = args[batch_key_found]
        if isinstance(raw_batches, list):
            if not all(isinstance(it, dict) for it in raw_batches):
                raise ValueError(f"{batch_key_found} must be a list of settlement dicts")
            batches_data = raw_batches
        elif isinstance(raw_batches, dict):
            batches_data = raw_batches
        else:
            raise ValueError(
                f"{batch_key_found} must be a list of settlement dicts or a wrapper dict"
            )
    elif has_deposits:
        batches_data = []
    elif args.get("demo", True):
        batches_data = make_demo_payout_dataset(seed=seed, shop=shop)
    else:
        raise ValueError("Provide batches/bank_deposits or set demo=True.")

    report = reconcile_payouts(batches_data, deposits_data, shop=shop)

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        render_payouts_markdown(report) if fmt == "markdown" else render_payouts_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out

def tool_chargebacks(args: dict[str, Any]) -> dict[str, Any]:
    """Audit Visa VAMP / Mastercard ECP chargeback compliance, return fraud, SKU defects & open representment."""
    from omni_one.packs.chargeback_shield import (
        audit_chargeback_shield,
        make_demo_chargeback_events,
        render_chargeback_markdown,
        render_chargeback_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported chargebacks format {fmt!r}. Use json|markdown|terminal.")

    shop = str(args.get("shop") or "our shop")
    dispute_fee_usd = (
        args["dispute_fee_usd"] if args.get("dispute_fee_usd") is not None else 15.0
    )
    raw_salt = args.get("salt")
    if raw_salt is None:
        salt = "omni-one-v32"
    elif isinstance(raw_salt, str):
        salt = raw_salt
    else:
        raise ValueError("salt must be a string")

    events_data: list[dict[str, Any]] | dict[str, Any]
    if "events" in args and args["events"] is not None:
        raw_events = args["events"]
        if isinstance(raw_events, list):
            if not all(isinstance(it, dict) for it in raw_events):
                raise ValueError("events must be a list of event dicts")
            events_data = raw_events
        elif isinstance(raw_events, dict):
            events_data = raw_events
        else:
            raise ValueError("events must be a list of event dicts or a wrapper dict")
    elif "orders" in args and args["orders"] is not None:
        raw_orders = args["orders"]
        if isinstance(raw_orders, list):
            if not all(isinstance(it, dict) for it in raw_orders):
                raise ValueError("orders must be a list of event dicts")
            events_data = raw_orders
        elif isinstance(raw_orders, dict):
            events_data = raw_orders
        else:
            raise ValueError("orders must be a list of event dicts or a wrapper dict")
    elif args.get("demo", True):
        events_data = make_demo_chargeback_events(seed=seed, shop=shop)
    else:
        raise ValueError("Provide events or set demo=True.")

    report = audit_chargeback_shield(
        events_data,
        dispute_fee_usd=dispute_fee_usd,
        salt=salt,
        shop=shop,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        render_chargeback_markdown(report)
        if fmt == "markdown"
        else render_chargeback_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out

def tool_statements(args: dict[str, Any]) -> dict[str, Any]:
    """Build a 4-way reconciled GAAP 3-statement financial package (P&L, Cash Flows, Balance Sheet & ratios)."""
    from omni_one.infra.store import atomic_write_text
    from omni_one.packs.financial_statements import (
        build_financial_statements,
        make_demo_financial_period,
        render_financial_statements_html,
        render_financial_statements_markdown,
        render_financial_statements_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal", "html"}:
        raise ValueError(
            f"Unsupported statements format {fmt!r}. Use json|markdown|terminal|html."
        )

    shop = str(args.get("shop") or "our shop")
    explicit_shop = str(args["shop"]) if args.get("shop") is not None else None
    include_html = bool(args.get("include_html", False))

    period_sections = (
        "opening_balance_sheet",
        "income_activity",
        "working_capital_ending",
        "capital_and_financing",
    )
    period_data: dict[str, Any]
    shop_arg: str | None
    if "period_data" in args and args["period_data"] is not None:
        raw_pd = args["period_data"]
        if not isinstance(raw_pd, dict):
            raise ValueError("period_data must be a dict")
        period_data = raw_pd
        shop_arg = explicit_shop
    elif any(k in args and args[k] is not None for k in period_sections):
        period_data = {}
        for k in ("shop", "period_label", "as_of_date", *period_sections):
            if k in args and args[k] is not None:
                period_data[k] = args[k]
        shop_arg = explicit_shop
    elif args.get("demo", True):
        period_data = make_demo_financial_period(seed=seed, shop=shop)
        shop_arg = shop
    else:
        raise ValueError("Provide period_data or set demo=True.")

    report = build_financial_statements(
        period_data,
        include_html=include_html,
        shop=shop_arg,
    )

    out: dict[str, Any] = dict(report)
    raw_html_out = args.get("html_out")
    if raw_html_out:
        safe_out = _resolve_safe_out_path(str(raw_html_out), default_filename="statements.html")
        html_doc = str(report.get("html_report") or render_financial_statements_html(report))
        written_path = atomic_write_text(safe_out, html_doc)
        raw_bytes = html_doc.encode("utf-8")
        out["html_out"] = written_path
        out["html_bytes"] = len(raw_bytes)
        out["html_sha256"] = hashlib.sha256(raw_bytes).hexdigest()

    if fmt == "json":
        return out
    if fmt == "markdown":
        rendered = render_financial_statements_markdown(report)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    if fmt == "terminal":
        rendered = render_financial_statements_terminal(report)
        out["format"] = fmt
        out["content"] = rendered
        out["rendered"] = rendered
        return out
    rendered_html = str(report.get("html_report") or render_financial_statements_html(report))
    out["format"] = fmt
    out["content"] = rendered_html
    out["rendered"] = rendered_html
    out["html_report"] = rendered_html
    return out

def tool_ar_aging(args: dict[str, Any]) -> dict[str, Any]:
    """Audit B2B wholesale AR aging, DSO, ASC 326 CECL allowance, credit holds & collections queue."""
    from omni_one.packs.ar_aging import (
        audit_ar_aging,
        make_demo_ar_ledger,
        render_ar_aging_markdown,
        render_ar_aging_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported ar_aging format {fmt!r}. Use json|markdown|terminal.")

    shop = str(args.get("shop") or "our shop")
    as_of_date = args.get("as_of_date")
    period_credit_sales_usd = args.get("period_credit_sales_usd")
    period_days = args["period_days"] if args.get("period_days") is not None else 30

    accounts_data: list[dict[str, Any]] | None = None
    if "accounts" in args and args["accounts"] is not None:
        raw_accounts = args["accounts"]
        if not isinstance(raw_accounts, list) or not all(
            isinstance(it, dict) for it in raw_accounts
        ):
            raise ValueError("accounts must be a list of account dicts")
        accounts_data = raw_accounts

    ledger_data: dict[str, Any] | list[dict[str, Any]]
    if "ledger_data" in args and args["ledger_data"] is not None:
        raw_ld = args["ledger_data"]
        if isinstance(raw_ld, list):
            if not all(isinstance(it, dict) for it in raw_ld):
                raise ValueError("ledger_data list must contain invoice dicts")
            ledger_data = (
                {"invoices": raw_ld, "accounts": accounts_data}
                if accounts_data is not None
                else raw_ld
            )
        elif isinstance(raw_ld, dict):
            if accounts_data is not None and "accounts" not in raw_ld:
                ledger_data = {**raw_ld, "accounts": accounts_data}
            else:
                ledger_data = raw_ld
        else:
            raise ValueError("ledger_data must be a dict or a list of invoice dicts")
    elif "invoices" in args and args["invoices"] is not None:
        raw_inv = args["invoices"]
        if not isinstance(raw_inv, list) or not all(isinstance(it, dict) for it in raw_inv):
            raise ValueError("invoices must be a list of invoice dicts")
        ledger_data = {"invoices": raw_inv, "accounts": accounts_data or []}
    elif accounts_data is not None:
        ledger_data = {"invoices": [], "accounts": accounts_data}
    elif args.get("demo", True):
        ledger_data = make_demo_ar_ledger(seed=seed, shop=shop)
    else:
        raise ValueError("Provide ledger_data, invoices, or set demo=True.")

    report = audit_ar_aging(
        ledger_data,
        as_of_date=as_of_date,
        period_credit_sales_usd=period_credit_sales_usd,
        period_days=period_days,
        shop=shop,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = (
        render_ar_aging_markdown(report) if fmt == "markdown" else render_ar_aging_terminal(report)
    )
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out

def tool_budget_variance(args: dict[str, Any]) -> dict[str, Any]:
    """Analyze operating Budget-vs-Actuals, SKU Price/Volume variance, and full-year reforecast with 3-way 0c conservation."""
    from omni_one.packs.budget_variance import (
        analyze_budget_variance,
        make_demo_budget_plan,
        render_budget_markdown,
        render_budget_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(
            f"Unsupported budget_variance format {fmt!r}. Use json|markdown|terminal."
        )

    shop = str(args.get("shop") or "our shop")
    explicit_shop = str(args["shop"]) if args.get("shop") is not None else None
    material_threshold_pct = (
        args["material_threshold_pct"] if args.get("material_threshold_pct") is not None else 5.0
    )

    lines_data: list[dict[str, Any]] | None = None
    if "lines" in args and args["lines"] is not None:
        raw_lines = args["lines"]
        if not isinstance(raw_lines, list) or not all(isinstance(it, dict) for it in raw_lines):
            raise ValueError("lines must be a list of P&L budget line dicts")
        lines_data = raw_lines

    sku_pv_data: list[dict[str, Any]] | None = None
    if "sku_pv" in args and args["sku_pv"] is not None:
        raw_sku_pv = args["sku_pv"]
        if not isinstance(raw_sku_pv, list) or not all(isinstance(it, dict) for it in raw_sku_pv):
            raise ValueError("sku_pv must be a list of SKU price/volume dicts")
        sku_pv_data = raw_sku_pv

    plan_dict: dict[str, Any]
    shop_arg: str | None
    if "plan_data" in args and args["plan_data"] is not None:
        raw_pd = args["plan_data"]
        if not isinstance(raw_pd, dict):
            raise ValueError("plan_data must be a dict")
        plan_dict = dict(raw_pd)
        if lines_data is not None and "lines" not in plan_dict:
            plan_dict["lines"] = lines_data
        if sku_pv_data is not None and "sku_pv" not in plan_dict:
            plan_dict["sku_pv"] = sku_pv_data
        shop_arg = explicit_shop
    elif lines_data is not None or sku_pv_data is not None:
        plan_dict = {}
        for meta_key in ("shop", "fiscal_year", "period_label", "completed_months"):
            if meta_key in args and args[meta_key] is not None:
                plan_dict[meta_key] = args[meta_key]
        if lines_data is not None:
            plan_dict["lines"] = lines_data
        if sku_pv_data is not None:
            plan_dict["sku_pv"] = sku_pv_data
        shop_arg = explicit_shop
    elif args.get("demo", True):
        plan_dict = make_demo_budget_plan(seed=seed, shop=shop)
        shop_arg = shop
    else:
        raise ValueError("Provide plan_data, lines/sku_pv, or set demo=True.")

    report = analyze_budget_variance(
        plan_dict,
        material_threshold_pct=material_threshold_pct,
        shop=shop_arg,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = render_budget_markdown(report) if fmt == "markdown" else render_budget_terminal(report)
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out

def tool_payroll(args: dict[str, Any]) -> dict[str, Any]:
    """Audit employer payroll burden, wage-capped taxes, marginal commissions, LER & balanced accrual journal."""
    from omni_one.packs.payroll_burden import (
        audit_payroll_burden,
        make_demo_payroll_roster,
        render_payroll_markdown,
        render_payroll_terminal,
    )

    raw_seed = args.get("seed", 42)
    if isinstance(raw_seed, bool):
        raise ValueError("seed must be an integer")
    seed = int(raw_seed if raw_seed is not None else 42)

    fmt = str(args.get("format") or "json").strip().lower()
    if fmt not in {"json", "markdown", "terminal"}:
        raise ValueError(f"Unsupported payroll format {fmt!r}. Use json|markdown|terminal.")

    shop = str(args.get("shop") or "our shop")
    explicit_shop = str(args["shop"]) if args.get("shop") is not None else None
    net_revenue_usd = args.get("net_revenue_usd")
    gross_profit_usd = args.get("gross_profit_usd")

    employees_data: list[dict[str, Any]] | None = None
    if "employees" in args and args["employees"] is not None:
        raw_emps = args["employees"]
        if not isinstance(raw_emps, list) or not all(isinstance(it, dict) for it in raw_emps):
            raise ValueError("employees must be a list of employee dicts")
        employees_data = raw_emps

    roster_input: dict[str, Any] | list[dict[str, Any]]
    shop_arg: str | None
    if "roster_data" in args and args["roster_data"] is not None:
        raw_rd = args["roster_data"]
        if isinstance(raw_rd, dict):
            roster_dict = dict(raw_rd)
            if employees_data is not None and "employees" not in roster_dict:
                roster_dict["employees"] = employees_data
            if args.get("period_label") is not None and "period_label" not in roster_dict:
                roster_dict["period_label"] = args["period_label"]
            roster_input = roster_dict
        elif isinstance(raw_rd, list):
            if not all(isinstance(it, dict) for it in raw_rd):
                raise ValueError("roster_data list must contain employee dicts")
            roster_input = raw_rd
        else:
            raise ValueError("roster_data must be a dict or a list of employee dicts")
        shop_arg = explicit_shop
    elif employees_data is not None:
        roster_dict = {"employees": employees_data}
        if args.get("period_label") is not None:
            roster_dict["period_label"] = args["period_label"]
        roster_input = roster_dict
        shop_arg = explicit_shop
    elif args.get("demo", True):
        roster_input = make_demo_payroll_roster(seed=seed, shop=shop)
        shop_arg = shop
    else:
        raise ValueError("Provide roster_data, employees, or set demo=True.")

    report = audit_payroll_burden(
        roster_input,
        net_revenue_usd=net_revenue_usd,
        gross_profit_usd=gross_profit_usd,
        shop=shop_arg,
    )

    if fmt == "json":
        return report
    out = dict(report)
    rendered = render_payroll_markdown(report) if fmt == "markdown" else render_payroll_terminal(report)
    out["format"] = fmt
    out["content"] = rendered
    out["rendered"] = rendered
    return out


CORPORATE_TOOLS: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "portfolio_consolidate": tool_portfolio_consolidate,
    "cash_runway": tool_cash_runway,
    "tax_season": tool_tax_season,
    "cfo_brief": tool_cfo_brief,
    "subscriptions": tool_subscriptions,
    "nexus": tool_nexus,
    "payouts": tool_payouts,
    "chargebacks": tool_chargebacks,
    "statements": tool_statements,
    "ar_aging": tool_ar_aging,
    "budget_variance": tool_budget_variance,
    "payroll": tool_payroll,
}

CORPORATE_TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "portfolio_consolidate": {
        "description": "Consolidate multiple cross-border shop Daily Closes into one base currency with exact Decimal minor-unit arithmetic, symmetric intercompany eliminations, RFC-6962 portfolio_merkle_root + cryptographic verification, capital allocation rankings, and balanced consolidated double-entry ledger.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shops": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of shop entries ({shop, currency, close, proof?, tax_reserve?, component_currencies?})",
                },
                "base_currency": {
                    "type": "string",
                    "enum": _SUPPORTED_CURRENCY_CODES,
                    "default": "USD",
                    "description": "Target reporting currency code (12 supported ISO-4217 currencies)",
                },
                "rates": {
                    "type": "object",
                    "description": "Optional FX rate overrides mapping currency code -> USD per 1 unit",
                },
                "intercompany_eliminations": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional inter-brand transfer eliminations ({from_shop, to_shop, amount, currency?, memo?})",
                },
                "include_ledger": {
                    "type": "boolean",
                    "default": True,
                    "description": "Attach balanced consolidated double-entry ledger + QBO/Xero/Beancount exports",
                },
                "portfolio_name": {
                    "type": "string",
                    "default": "Consolidated Portfolio",
                    "description": "Display name for the consolidated portfolio report",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "cash_runway": {
        "description": "Simulate day-by-day working-capital cash-flow runway (1..365d) in exact Decimal integer cents (conservation_verified on every day) with marketplace payout lags, fixed bills, quarterly tax remittance, max safe owner draw today, ranked [runway:day_N] alerts, and 4-term supplier payment what-if lift (NET0/SPLIT_50_50/NET15/NET30).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "folder": {"type": "string", "description": "Local shop folder inside allowed inbox or /tmp"},
                "close_dir": {"type": "string", "description": "Optional close bundle directory containing close.json"},
                "close": {"type": "object", "description": "Optional in-memory Daily Close dict"},
                "opening_cash_usd": {
                    "type": "number",
                    "description": "Opening bank cash balance in USD (defaults to $850 on demo, $2500 on close/folder)",
                },
                "horizon_days": {
                    "type": "integer",
                    "default": 30,
                    "description": "Forecast horizon in days (1..365)",
                },
                "payout_lag_days": {
                    "type": "integer",
                    "description": "Marketplace payout settlement lag in days (defaults to 3d on demo, 2d on close/folder)",
                },
                "supplier_terms": {
                    "type": "string",
                    "enum": _SUPPORTED_SUPPLIER_TERMS,
                    "default": "NET0",
                    "description": "Active supplier payment terms: NET0 | SPLIT_50_50 | NET15 | NET30",
                },
                "fixed_bills": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional fixed recurring bills list ([{name, amount_usd, day}])",
                },
                "tax_reserve": {
                    "type": "object",
                    "description": "Optional precomputed Tax & Cash Reserve Vault dict",
                },
                "quarterly_tax_day": {
                    "type": ["integer", "null"],
                    "default": 15,
                    "description": "Day within horizon when quarterly tax remittance hits (or null to disable)",
                },
                "safety_buffer_usd": {
                    "type": "number",
                    "default": 500.0,
                    "description": "Minimum operating cash safety floor in USD",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "tax_season": {
        "description": "Reconcile marketplace IRS Form 1099-K Box 1a gross receipts against Omni-One Daily Closes into exact integer-cent IRS Schedule C (Lines 1-31) net profit, CP2000 variance audit, Schedule SE + federal/state tax liability estimate, exact 4-quarter Form 1040-ES vouchers, Tax Reserve Vault funding gap, and CPA-importable CSV export.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "folder": {"type": "string", "description": "Local shop folder inside allowed inbox or /tmp"},
                "close_dir": {"type": "string", "description": "Optional close bundle directory containing close.json"},
                "close": {"type": "object", "description": "Optional single Daily Close dict"},
                "closes": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of Daily Close dicts to aggregate across a tax year",
                },
                "form_1099k_gross_usd": {
                    "type": ["number", "null"],
                    "description": "Reported Form 1099-K Box 1a gross receipts in USD (defaults to expected gross when omitted)",
                },
                "tax_year": {
                    "type": "integer",
                    "default": 2026,
                    "description": "IRS tax year (>= 2000)",
                },
                "sales_tax_passthrough_usd": {
                    "type": "number",
                    "default": 0.0,
                    "description": "Marketplace-collected sales tax included in 1099-K Box 1a (Schedule C Line 23)",
                },
                "returns_allowances_usd": {
                    "type": "number",
                    "default": 0.0,
                    "description": "Refunds, returns, and chargeback allowances (Schedule C Line 2)",
                },
                "other_deductions": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional itemized Schedule C Line 27b business deductions ([{name, amount_usd, category?, citation?}])",
                },
                "home_office_usd": {
                    "type": "number",
                    "default": 0.0,
                    "description": "Schedule C Line 30 home office deduction (Form 8829 / simplified method)",
                },
                "federal_marginal_pct": {
                    "type": "number",
                    "default": 22.0,
                    "description": "Federal marginal income tax rate % (0..60)",
                },
                "state_tax_pct": {
                    "type": "number",
                    "default": 5.0,
                    "description": "State income tax rate % (0..25)",
                },
                "tax_vault_balance_usd": {
                    "type": "number",
                    "default": 0.0,
                    "description": "Current Tax Reserve Vault balance in USD for coverage & funding gap analysis",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal", "csv"],
                    "default": "json",
                },
            },
        },
    },
    "cfo_brief": {
        "description": "Orchestrate 10 deterministic Omni-One financial, treasury, pricing, landed-cost, fee-audit, cohort, and dead-stock engines into a unified Autonomous CFO Decision Brief sealed with an RFC-6962 SHA-256 Merkle root (cfo_brief_merkle_root), 5-pillar CFO Health Score (0-100), exact 30-day dollar impact conservation, independent cryptographic verification, and optional zero-CDN strict-CSP executive HTML board pack.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "shop": {"type": "string", "default": "our shop"},
                "close": {
                    "type": "object",
                    "description": "Optional in-memory Daily Close dict",
                },
                "proof": {
                    "type": "object",
                    "description": "Optional in-memory VCP v1 proof dict matching close",
                },
                "close_dir": {
                    "type": "string",
                    "description": "Optional close bundle directory containing close.json + proof.json inside allowed roots",
                },
                "folder": {
                    "type": "string",
                    "description": "Optional local shop folder inside allowed inbox or /tmp",
                },
                "opening_cash_usd": {
                    "type": "number",
                    "default": 850.0,
                    "description": "Opening operating cash balance in USD for Tax Vault & Cash Runway engines",
                },
                "income_tax_rate_pct": {
                    "type": "number",
                    "default": 25.0,
                    "description": "Estimated income tax reserve rate % (0..60)",
                },
                "include_html": {
                    "type": "boolean",
                    "default": False,
                    "description": "Attach zero-CDN strict-CSP executive board HTML in html_brief",
                },
                "verify": {
                    "type": "boolean",
                    "default": True,
                    "description": "Run independent verify_cfo_brief cryptographic Merkle & conservation verification and attach verification result",
                },
                "html_out": {
                    "type": "string",
                    "description": "Optional output HTML file path inside allowed roots to write cfo_brief.html",
                },
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal", "html"],
                    "default": "json",
                },
            },
        },
    },
    "subscriptions": {
        "description": "Compute penny-exact integer-cent recurring-revenue MRR/ARR waterfall (starting + new + expansion + reactivation - contraction - churned == ending with mrr_conservation_verified), bounded GRR/NRR, Logo & Revenue Churn %, Quick Ratio, ARPU, Gross-Margin Implied LTV, plan breakdown, and prioritized failed-payment dunning recovery queue with verbatim [subs:row] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "records": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of subscriber period records ([{subscriber_id?, plan?, status?, prev_mrr_usd?, curr_mrr_usd?, failed_payment_attempts?, days_past_due?, months_active?, citation?}])",
                },
                "gross_margin_pct": {
                    "type": "number",
                    "default": 65.0,
                    "description": "Gross margin % used for Implied LTV calculation (0 < gross_margin_pct <= 100)",
                },
                "period_label": {
                    "type": "string",
                    "default": "2026-11",
                    "description": "Reporting period label (e.g. '2026-11')",
                },
                "shop": {"type": "string", "default": "our shop"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "nexus": {
        "description": "Audit trailing-12-month US multi-state orders across all 51 jurisdictions (50 states + DC) against statutory South Dakota v. Wayfair economic sales-tax thresholds (SALES_ONLY, SALES_OR_TXNS, NY SALES_AND_TXNS, and AK/DE/MT/NH/OR NO_STATE_SALES_TAX) with exact cross-state gross sales conservation (sales_conservation_verified), conservative unregistered back-tax exposure, and prioritized state registration queue.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "orders": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of multi-state order or rollup dicts ([{order_id?, state, gross_sales_usd, taxable_sales_usd?, order_count?, citation?}])",
                },
                "registered_states": {
                    "type": ["array", "null"],
                    "items": {"type": "string"},
                    "description": "Optional list of US state codes or names where the seller is already registered to collect & remit sales tax (e.g. ['NY', 'CA'])",
                },
                "approaching_pct": {
                    "type": "number",
                    "default": 80.0,
                    "description": "Warning threshold % for APPROACHING status (0 < approaching_pct < 100)",
                },
                "shop": {"type": "string", "default": "our shop"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "payouts": {
        "description": "Reconcile multi-processor payment settlements (Shopify Payments, Stripe, Amazon Seller, PayPal, Square, Etsy, TikTok Shop) against bank deposits to the exact penny (reconciliation_conservation_verified, 0c drift), emit a balanced CPA double-entry clearing-account journal (debits == credits), and prioritize SHORT_PAID, UNMATCHED_DEPOSIT, OVER_PAID, IN_TRANSIT, and RESERVE_HELD exceptions with verbatim [payout:row]/[bank:row] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "batches": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of processor settlement batch dicts ([{payout_id?, processor, settlement_date?, order_count?, gross_sales_usd, refunds_usd?, processor_fees_usd?, chargebacks_usd?, shipping_labels_usd?, reserve_held_usd?, reserve_released_usd?, citation?}])",
                },
                "bank_deposits": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of bank deposit dicts ([{deposit_id?, payout_id?, processor, deposit_date?, amount_usd, bank_account?, citation?}])",
                },
                "shop": {"type": "string", "default": "our shop"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "chargebacks": {
        "description": "Audit e-commerce orders, returns, and chargebacks against Visa VAMP (65 bps warn / 90 bps breach / 180 bps excessive) and Mastercard ECP (100 bps breach / 180 bps excessive) thresholds with exact integer-cent loss conservation (loss_conservation_verified), salted SHA-256 zero-PII customer risk clustering (pii_redacted: true), high-defect SKU radar, and prioritized open representment queue with verbatim [orders:row]/[disputes:row] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "events": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of order/return/chargeback event dicts ([{event_id?, event_type: ORDER|RETURN|CHARGEBACK, order_count?, amount_usd, sku?, customer_email?, reason_code?, dispute_status?: OPEN|WON|LOST, has_avs_match?, has_delivery_proof?, citation?}])",
                },
                "dispute_fee_usd": {
                    "type": "number",
                    "default": 15.0,
                    "description": "Non-refundable card-network dispute fee per chargeback in USD (>= 0)",
                },
                "salt": {
                    "type": "string",
                    "default": "omni-one-v32",
                    "description": "Salt for salted SHA-256 customer PII pseudonymization (cust_<12hex>)",
                },
                "shop": {"type": "string", "default": "our shop"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "statements": {
        "description": "Build a 4-way exact-cent reconciled GAAP 3-statement financial package (Income Statement, ASC 230 Indirect Statement of Cash Flows, Comparative Opening vs. Ending Balance Sheet) asserting 0c drift across Assets == Liabilities + Equity, Retained Earnings rollforward, Cash Flow bridge, and Delta Assets == Delta Liabilities + Delta Equity, plus safe lender/investor ratios and optional zero-CDN strict-CSP printable HTML lender pack.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "period_data": {
                    "type": "object",
                    "description": "Optional accounting period dict ({shop?, period_label?, as_of_date?, opening_balance_sheet, income_activity, working_capital_ending?, capital_and_financing?})",
                },
                "include_html": {
                    "type": "boolean",
                    "default": False,
                    "description": "Attach zero-CDN strict-CSP printable HTML lender pack in html_report",
                },
                "html_out": {
                    "type": "string",
                    "description": "Optional output HTML file path inside allowed roots to write statements.html",
                },
                "shop": {"type": "string", "default": "our shop"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal", "html"],
                    "default": "json",
                },
            },
        },
    },
    "ar_aging": {
        "description": "Audit B2B wholesale accounts receivable aging across 5 GAAP buckets (CURRENT, DAYS_1_30, DAYS_31_60, DAYS_61_90, DAYS_OVER_90), Days Sales Outstanding (DSO), ASC 326 CECL bad-debt allowance with exact 0c integer-cent conservation (ar_conservation_verified, allowance_conservation_verified), automated account credit-shield holds (CREDIT_HOLD/OVER_LIMIT/PAST_DUE_STOP/WATCH/HEALTHY), and a prioritized collections queue preserving verbatim [ar:row] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "ledger_data": {
                    "type": ["object", "array"],
                    "description": "Optional structured B2B AR ledger dict ({shop?, as_of_date?, period_credit_sales_usd?, period_days?, accounts?: [...], invoices: [...]}) or flat array of invoice dicts",
                },
                "invoices": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of B2B wholesale invoice dicts ([{invoice_id?, account_id, account_name?, issue_date?, due_date, terms?, amount_usd, paid_usd?, citation?}])",
                },
                "accounts": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of wholesale buyer account dicts ([{account_id, account_name?, credit_limit_usd?, terms?, credit_hold?}])",
                },
                "as_of_date": {
                    "type": ["string", "null"],
                    "description": "Optional valuation date in ISO format YYYY-MM-DD (overrides ledger_data.as_of_date)",
                },
                "period_credit_sales_usd": {
                    "type": ["number", "null"],
                    "description": "Optional period credit sales in USD (>= 0) for DSO calculation",
                },
                "period_days": {
                    "type": "integer",
                    "default": 30,
                    "description": "DSO measurement window in days (>= 1)",
                },
                "shop": {"type": "string", "default": "our shop"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "budget_variance": {
        "description": "Analyze FP&A operating Budget-vs-Actuals (BvA), exact SKU Price/Volume variance decomposition (volume_variance + price_variance == total_variance), and Full-Year Net Income Reforecast Bridge asserting exact 3-way 0c integer-cent conservation (variance_conservation_verified, pv_conservation_verified, reforecast_conservation_verified) with ranked material variance drivers, CFO action recommendations, and verbatim [bva:row]/[pv:row] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "plan_data": {
                    "type": "object",
                    "description": "Optional structured FP&A operating budget plan dict ({shop?, fiscal_year?, period_label?, completed_months?, lines: [...], sku_pv?: [...]})",
                },
                "lines": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of P&L budget line dicts ([{line_id?, name?, kind: REVENUE|EXPENSE, category?, ytd_budget_usd, ytd_actual_usd, remaining_budget_usd?, citation?}])",
                },
                "sku_pv": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of SKU price/volume dicts ([{sku?, name?, budget_units, actual_units, budget_price_usd, actual_price_usd, citation?}])",
                },
                "material_threshold_pct": {
                    "type": "number",
                    "default": 5.0,
                    "description": "Minimum absolute variance % to flag a P&L line as a material driver (>= 0)",
                },
                "shop": {"type": "string", "default": "our shop"},
                "format": {
                    "type": "string",
                    "enum": ["json", "markdown", "terminal"],
                    "default": "json",
                },
            },
        },
    },
    "payroll": {
        "description": "Audit fully-loaded employer payroll burden, statutory wage-capped employer taxes (FICA Social Security 6.2% up to $168,600 cap, Medicare 1.45%, FUTA/SUTA 3.4% up to $7,000 cap, Workers' Comp 1.2%), zero-cliff marginal-bracket sales commissions with refund clawback netting, Labor Efficiency Ratio (LER), and balanced double-entry payroll accrual journal (6100/6110/6120 DR vs 2100/2110 CR) asserting exact 0c integer-cent conservation (payroll_conservation_verified, journal_balanced) with verbatim [payroll:row] citations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "demo": {"type": "boolean", "default": True},
                "seed": {"type": "integer", "default": 42},
                "roster_data": {
                    "type": ["object", "array"],
                    "description": "Optional structured payroll roster dict ({shop?, period_label?, net_revenue_usd?, gross_profit_usd?, employees: [...]}) or flat list of employee dicts",
                },
                "employees": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "Optional list of employee dicts ([{employee_id?, name?, role?, department?, fte?, is_direct_labor?, base_pay_usd, overtime_pay_usd?, gross_sales_usd?, refund_clawback_usd?, benefits_match_usd?, ytd_wages_prior_usd?, citation?}])",
                },
                "net_revenue_usd": {
                    "type": "number",
                    "description": "Optional period net revenue (USD >= 0) for Payroll % of Revenue and Rev/FTE metrics",
                },
                "gross_profit_usd": {
                    "type": "number",
                    "description": "Optional period gross profit (USD) for Labor Efficiency Ratio (LER = Gross Profit / Direct Labor)",
                },
                "shop": {"type": "string", "default": "our shop"},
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
    "CORPORATE_TOOLS",
    "CORPORATE_TOOL_SCHEMAS",
    "tool_ar_aging",
    "tool_budget_variance",
    "tool_cash_runway",
    "tool_cfo_brief",
    "tool_chargebacks",
    "tool_nexus",
    "tool_payouts",
    "tool_payroll",
    "tool_portfolio_consolidate",
    "tool_statements",
    "tool_subscriptions",
    "tool_tax_season",
]
